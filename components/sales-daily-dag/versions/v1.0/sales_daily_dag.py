"""sales_daily DAG (invented example for the hackathon)."""
from airflow import DAG
from airflow.operators.empty import EmptyOperator

with DAG(dag_id="sales_daily", schedule="0 6 * * *", catchup=False, tags=["sales"]) as dag:
    extract = EmptyOperator(task_id="extract")
    transform = EmptyOperator(task_id="transform")
    load = EmptyOperator(task_id="load")

    extract >> transform >> load
