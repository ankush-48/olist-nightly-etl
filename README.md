# E-commerce Delivery Analytics | Nightly ETL Pipeline

Python · PostgreSQL · Apache Airflow · Power BI reporting views

Based on project **#22 [Nightly ETL Pipeline](https://github.com/apache/airflow)** from the project PDF. The reporting layer supports **#21 [Product Analytics Dashboard](https://github.com/PostHog/posthog)**. This repository implements the pipeline using Airflow. It does not require PostHog.

## Run locally

1. Download [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Save the original ZIP as `data/olist.zip`. Keep the three orders, customers and order_reviews CSVs at the archive root.
2. Create a local `.env` file with `PG_PASSWORD=` followed by a long random alphanumeric password.
3. Run `docker compose up --build -d` with Docker Desktop running. Use `docker compose logs airflow` for startup details. Open http://localhost:8080 and trigger **olist_nightly** for the first load. The schedule is 02:00 UTC (07:30 India) while the stack is running. Standalone Airflow is for local demos.
4. Inspect `docker compose exec warehouse psql -U postgres -d olist -c "select * from olist.runs order by run_id desc limit 5"`. Stop with `docker compose down`. The warehouse volume persists.

Olist is historical. Replace the ZIP with a complete newer snapshot before a run to ingest changes. Each run scans the source, stages it with COPY, compares nullable fields and upserts only differences. Missing orders are retained. Reviews must be complete for included orders. The most recently answered review wins. Invalid keys, missing customers, impossible dates, empty inputs and invalid ratings fail the transaction. An advisory lock serializes writers. Airflow logs failures and retries twice.

## Reproduce the test independently

Use Python 3.12 and a fresh disposable PostgreSQL database. Install with `python -m pip install -r requirements.txt`. Set DATABASE_URL to its PostgreSQL connection URI and OLIST_ZIP to the archive path. Run `python verify.py` without optimization. The test refuses a pre-existing olist schema. For a normal load use `python pipeline.py`.

| Verified on PostgreSQL 19 | Inserts | Updates | Unique orders |
|---|---:|---:|---:|
| Initial snapshot | 99,441 | 0 | 99,441 |
| Same snapshot | 0 | 0 | 99,441 |
| Repair one deliberately altered status | 0 | 1 | 99,441 |

## Power BI handoff

Use the PostgreSQL connector with server `localhost:55432`, database `olist`, user `postgres` and the local password. Select **olist.delivery** for order-level filters by purchase month and destination state, or **olist.by_state** for a state summary. Refresh after the load. Never average state percentages. Divide total late orders by total eligible deliveries.

Late means the delivery calendar date exceeded the estimated date. Only delivered orders with known delivery timestamps qualify. Review means exclude missing ratings. Of 96,470 eligible deliveries, 6,534 (6.77%) were late. Mean ratings were 2.27 late and 4.29 on time. This association does not establish causation.

Investigate Rio de Janeiro first. Its 1,495 late deliveries represent 12.11% of local orders, with reviews averaging 1.91 versus 4.24. São Paulo had more late orders (1,820) but a lower rate (4.49%). Compare dispatch and transit times by route before changing delivery promises.

Source credit belongs to Olist. The dataset is not redistributed. The local test covered Python and PostgreSQL, not the Airflow container or Power BI Desktop.
