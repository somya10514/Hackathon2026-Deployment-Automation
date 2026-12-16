const LABELS = {
  'cloudrun-service': 'Cloud Run service',
  'airflow-dag': 'Airflow DAG',
  'dbt-models': 'dbt models',
}

export default function TypeBadge({ type }) {
  if (!type) return null
  return <span className={`type-badge ${type}`}>{LABELS[type] || type}</span>
}
