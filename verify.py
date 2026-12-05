"""Integration test. Requires an empty disposable database."""
import os
from zipfile import ZipFile
import psycopg
from pipeline import load

url = os.environ["DATABASE_URL"]
source = os.environ.get("OLIST_ZIP", "olist.zip")
with psycopg.connect(url, autocommit=True) as db:
    if db.execute("select to_regnamespace('olist')").fetchone()[0]:
        raise SystemExit("Use a fresh test database")
    with ZipFile(source) as z:
        n = sum(1 for _ in z.open("olist_orders_dataset.csv")) - 1
    assert load(source, url) == (n, 0, n)
    assert load(source, url) == (0, 0, n)
    assert db.execute("select count(*),count(distinct order_id) from olist.orders").fetchone() == (n,n)
    key, old = db.execute("select order_id,status from olist.orders limit 1").fetchone()
    db.execute("update olist.orders set status='test' where order_id=%s", (key,))
    assert load(source, url) == (0, 1, n)
    assert db.execute("select status from olist.orders where order_id=%s",(key,)).fetchone()[0] == old
    print("Unique orders:", n)
    print(db.execute("select count(*),sum(late::int),round(avg(score) filter(where late),2),round(avg(score) filter(where not late),2) from olist.delivery").fetchone())
    for row in db.execute("select * from olist.by_state order by late_orders desc limit 5"):
        print(row)
