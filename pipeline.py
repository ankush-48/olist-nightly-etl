"""Load Olist snapshots into PostgreSQL. Run from any working directory."""
import os
from pathlib import Path
from zipfile import ZipFile
import psycopg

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
                with cur.copy(f"copy {name} from stdin with (format csv, header true)") as stream:
                    while chunk := src.read(262144):
                        stream.write(chunk)
            if not db.execute(f"select exists(select from {name})").fetchone()[0]:
                raise ValueError(f"Empty source: {name}")
        db.execute((ROOT / "load.sql").read_text(encoding="utf-8-sig"))
        db.execute((ROOT / "report.sql").read_text(encoding="utf-8-sig"))
        result = db.execute("select inserted, updated, total from olist.runs order by run_id desc limit 1").fetchone()
        print(dict(zip(("inserted", "updated", "total"), result)))
        return result


if __name__ == "__main__":
    load(os.getenv("OLIST_ZIP", "olist.zip"), os.environ["DATABASE_URL"])

