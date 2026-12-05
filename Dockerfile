FROM apache/airflow:3.1.5
RUN pip install --no-cache-dir "apache-airflow==3.1.5" "psycopg[binary]==3.3.9"
COPY dags/ /opt/airflow/dags/
COPY pipeline.py load.sql report.sql /opt/olist/

