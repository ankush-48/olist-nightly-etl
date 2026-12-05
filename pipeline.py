"""Load Olist snapshots into PostgreSQL. Run from any working directory."""
import os, csv
from pathlib import Path
from zipfile import ZipFile
import psycopg

HEADERS = {
    "orders": "order_id customer_id order_status order_purchase_timestamp order_approved_at order_delivered_carrier_date order_delivered_customer_date order_estimated_delivery_date",
    "customers": "customer_id customer_unique_id customer_zip_code_prefix customer_city customer_state",
    "order_reviews": "review_id order_id review_score review_comment_title review_comment_message review_creation_date review_answer_timestamp"
}
ROOT = Path(__file__).resolve().parent
SOURCES = {
    "customers": "customer_id text primary key, uid text, zip text, city text, state text not null check(length(state)=2)",
    "orders": """order_id text primary key check(length(order_id)=32), customer_id text not null,
        status text not null, purchased timestamp not null, approved timestamp, shipped timestamp,
        delivered timestamp, promised timestamp not null check(promised::date >= purchased::date)""",
    "order_reviews": """review_id text, order_id text not null, score int not null check(score between 1 and 5),
        title text, body text, created timestamp, answered timestamp"""
}


def load(path, url):
    with psycopg.connect(url, connect_timeout=10) as db, ZipFile(path) as archive:
        db.execute("select pg_advisory_xact_lock(489271)")
        for name, columns in SOURCES.items():
            db.execute(f"create temp table {name} ({columns}) on commit drop")
            with archive.open(f"olist_{name}_dataset.csv") as src, db.cursor() as cur:
                if next(csv.reader([src.readline().decode("utf-8-sig")])) != HEADERS[name].split():
                    raise ValueError(f"Schema drift in {name}")
                with cur.copy(f"copy {name} from stdin with (format csv, header false)") as stream:
                    while chunk := src.read(262144):
                        stream.write(chunk)
            if not db.execute(f"select exists(select from {name})").fetchone()[0]:
                raise ValueError(f"Empty source: {name}")
        db.execute((ROOT / "load.sql").read_text(encoding="utf-8-sig"))
        db.execute((ROOT / "report.sql").read_text(encoding="utf-8-sig"))
        if db.execute("select count(*) from olist.delivery").fetchone()[0] == 0:
            raise ValueError("No usable deliveries")
        result = db.execute("select inserted, updated, total from olist.runs order by run_id desc limit 1").fetchone()
        print(dict(zip(("inserted", "updated", "total"), result)))
        return result


if __name__ == "__main__":
    load(os.getenv("OLIST_ZIP", "olist.zip"), os.environ["DATABASE_URL"])


