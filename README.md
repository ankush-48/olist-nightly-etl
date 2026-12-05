# E-commerce Delivery Analytics & Late-Delivery Prediction

[Open the live dashboard](https://ankush-48.github.io/olist-nightly-etl/) · [Verified Airflow run](https://github.com/ankush-48/olist-nightly-etl/actions/runs/47524429165) · [Power BI project](bi/Delivery.pbip) · [Model results](metrics.json)

**Where should the operations team start?** Rio de Janeiro recorded 1,495 late deliveries. Its 12.11% late rate was almost twice the national 6.77%. Across Brazil, customers who received orders late rated them 2.27 out of 5 on average, compared with 4.29 for on-time orders.

```mermaid
flowchart LR
  A[Olist ZIP] --> B[Airflow / Python COPY]
  B --> C{Schema and quality checks}
  C -->|fail| D[Rollback and retry]
  C -->|pass| E[(PostgreSQL orders)]
  E --> F[State-month SQL mart]
  F --> G[Power BI]
  F --> H[GitHub Pages snapshot]
  E --> I[Time-split model evaluation]
```

## Three ways to explore

* **Engineering** · [Loader](pipeline.py), [delta SQL](load.sql), [contract tests](checks.py) and [Airflow DAG](dags/nightly.py). GitHub Actions executes a real DAG against a synthetic PostgreSQL warehouse. The full Olist run was tested separately on local PostgreSQL.
* **Analytics** · [Reporting SQL](report.sql) computes weighted metrics from additive counts. The browser report uses an exported historical snapshot. Run `python export.py` after a load and publish the changed docs/data.js to update it. Export checks order, late, rating-count and rating-sum totals.
* **Power BI** · Open bi/Delivery.pbip in Desktop with PBIP and enhanced report format enabled. Refresh against localhost:55432, database olist. The imported model uses olist.monthly and five DAX measures. Its report defines late volume, ratings, monthly trend and state detail. Report JSON was schema checked. Desktop rendering and refresh remain unverified.

## How much warning can checkout data provide?

Install `python -m pip install -r requirements-ml.txt` and run `python train.py` with DATABASE_URL set after loading Olist. The script saves confusion counts, thresholds and scores in metrics.json.

| April–August 2018 holdout | Late precision | Late recall | Average precision | False alerts |
|---|---:|---:|---:|---:|
| Logistic regression | 9.21% | 59.82% | 10.26% | 8,384 |
| Boosted trees | 7.91% | 56.86% | 9.07% | 9,409 |

Of 32,150 later orders, 1,421 were late (4.42%). Logistic regression caught 850, missed 571 and generated 9,234 alerts. Its alert group had roughly twice the background late rate. At this threshold, staff would check about eleven alerts per true delay. Use this as a prioritization experiment. Before paying for manual outreach, measure precision at a daily review budget on a new time window.

Only destination state, purchase month, weekday, hour and promised lead time enter the models. This assumes the recorded promise is the original checkout estimate. The dataset does not track promise revisions. Delivery timestamps define labels and eligibility only. Reviews, dispatch and approval data are excluded. Results apply to completed deliveries with known timestamps and cannot predict cancellations.

Training uses 41,197 pre-2018 purchases delivered before January 2018. Validation uses 16,782 January–March purchases delivered before April. Each threshold maximizes validation F1. No test observations enter fitting or threshold selection. The arrival cutoffs prevent future outcomes leaking backwards but can underrepresent slow orders near each cutoff.

## Operations

Check `select * from olist.health` after each scheduled load. A stale flag means the last successful transaction is over 26 hours old. Inspect missing delivery dates and Airflow logs. Restore the complete source archive and retry the failed task. Schema drift, duplicate primary keys, invalid ratings and missing customers are covered by rollback tests. The schedule needs a running Airflow host. GitHub Pages serves the dashboard independently.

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

Source: Brazilian E-Commerce Public Dataset by Olist. State-month aggregates in docs/data.js are adapted under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Raw records are excluded.
