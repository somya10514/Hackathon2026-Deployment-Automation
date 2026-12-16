"""App manifests: one small JSON file per deployable component in apps/.

To onboard a new component: add apps/<name>.json (see the examples) and pick a deploy adapter.
"""
import json

from config import APPS_DIR, COMPONENTS_DIR


def load_all():
    return {m["name"]: m for m in (json.loads(p.read_text(encoding="utf-8"))
                                   for p in sorted(APPS_DIR.glob("*.json")))}


def get(name):
    manifests = load_all()
    if name not in manifests:
        raise KeyError(f"Unknown component '{name}'")
    return manifests[name]


def exists(name):
    return name in load_all()


def versions_for(name):
    vdir = COMPONENTS_DIR / name / "versions"
    return sorted(p.name for p in vdir.iterdir() if p.is_dir()) if vdir.exists() else []


def version_config(name, version):
    p = COMPONENTS_DIR / name / "versions" / version / "config.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
