"""Synthetic contract tests. Only use a fresh, disposable PostgreSQL database."""
import os
from pathlib import Path
from zipfile import ZipFile
import psycopg
from pipeline import HEADERS, load

path = Path("data/olist.zip")


def fixture(case="base"):
    a, b = "a"*32, "b"*32
    rows = {
        "customers": ["x,u,12345,Rio,RJ"],
        "orders": [f"{a},x,delivered,2018-01-01,,,2018-01-05 20:00,2018-01-05"],
        "order_reviews": [f"r,{a},1,,,2018-01-06,2018-01-07",
                          f"s,{a},5,,,2018-01-06,2018-01-08"]
    }
    if case == "increment":
        rows["orders"].append(f"{b},x,delivered,2018-01-02,,,2018-01-10,2018-01-05")
        rows["customers"][0] = "x,u,12345,Santos,SP"
    if case == "duplicate":
        rows["orders"] *= 2
    if case == "invalid":
        rows["order_reviews"][0] = rows["order_reviews"][0].replace(",1,", ",9,")
    if case == "orphan":
        rows["customers"][0] = "z,u,12345,Rio,RJ"
    path.parent.mkdir(exist_ok=True)
    with ZipFile(path, "w") as archive:
        for name, values in rows.items():
            header = HEADERS[name].replace(" ", ",")
            if case == "drift" and name == "orders":
                header = header.replace("order_status", "unexpected")
            archive.writestr(f"olist_{name}_dataset.csv", "\n".join([header]+values)+"\n")


if __name__ == "__main__":
    url = os.environ["DATABASE_URL"]
    if path.exists():
        raise SystemExit("Protecting existing data/olist.zip. Run in a temporary directory.")
    with psycopg.connect(url, autocommit=True) as db:
        if db.execute("select to_regnamespace('olist')").fetchone()[0]:
            raise SystemExit("Fresh test DB required")
        fixture()
        assert load(path, url) == (1, 0, 1)
        assert load(path, url) == (0, 0, 1)
        assert db.execute("select late,score from olist.delivery").fetchone() == (False,5)
        fixture("increment")
        assert load(path, url) == (1, 1, 2)
        assert db.execute("select state,orders,delays,late_n,timely_points,overdue_days from olist.monthly").fetchone() == ("SP",2,1,0,5,5)
        for case, error in [("duplicate", psycopg.errors.UniqueViolation),
                            ("invalid", psycopg.errors.CheckViolation),
                            ("orphan", psycopg.errors.RaiseException), ("drift", ValueError)]:
            fixture(case)
            try:
                load(path, url)
            except error:
                print("Rejected", case)
            else:
                raise AssertionError(case)
            assert db.execute("select count(*) from olist.runs").fetchone()[0] == 3
            assert db.execute("select count(*) from olist.orders where state='SP'").fetchone()[0] == 2
        fixture("increment")
        print("All contract tests passed")
