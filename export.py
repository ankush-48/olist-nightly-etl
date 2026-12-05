"""Export only state-month aggregates. No customer or order identifiers."""
import json, os
from pathlib import Path
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"]) as db:
    rows = db.execute("select * from olist.monthly order by 1,2").fetchall()
    totals = db.execute("select count(*),sum(late::int),count(score),sum(score) from olist.delivery").fetchone()
    if tuple(sum(row[i] for row in rows) for i in [2,3]) + (sum(r[4]+r[6] for r in rows),sum(r[5]+r[7] for r in rows)) != totals:
        raise ValueError("Mart reconciliation failed")
    print(totals)
    Path("docs/data.js").write_text("const data="+json.dumps(rows,default=str)+";", encoding="utf8")
