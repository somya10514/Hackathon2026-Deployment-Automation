"""Shared paths and constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSIONS_DIR = ROOT / "sample-app" / "versions"
APPROVED_DEPS_FILE = ROOT / "sample-app" / "approved_dependencies.json"
ENV_DIR = ROOT / "environments"
DB_PATH = ROOT / "data" / "deployments.db"
REPORTS_DIR = ROOT / "reports"

ENV_ORDER = ["dev", "qa", "uat", "prod"]
