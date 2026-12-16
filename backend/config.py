"""Shared paths and constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS_DIR = ROOT / "apps"                # one manifest (JSON) per deployable component
COMPONENTS_DIR = ROOT / "components"    # <component>/versions/<version>/... (simulated source)
ENV_DIR = ROOT / "environments"         # <env>/<component>/{current,previous,state.json}
DB_PATH = ROOT / "data" / "deployments.db"
REPORTS_DIR = ROOT / "reports"

ENV_ORDER = ["dev", "qa", "uat", "prod"]
