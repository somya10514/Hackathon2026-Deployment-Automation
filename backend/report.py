"""Deployment closure report (Word document)."""
from docx import Document

from config import REPORTS_DIR


def _checks(doc, checks):
    for c in checks:
        mark = "PASS" if c["passed"] else "FAIL"
        doc.add_paragraph(f"[{mark}] {c['name']}: {c['detail']}", style="List Bullet")


def write_report(dep, events, closure_summary=""):
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    doc = Document()
    doc.add_heading(f"Deployment Report #{dep['id']}", 1)
    doc.add_paragraph(f"{dep['app']} {dep['version']}: {dep['from_env']} -> {dep['to_env']}")
    doc.add_paragraph(f"Status before closure: {dep['status']}")
    doc.add_paragraph(f"Approver: {dep['approver'] or 'n/a'}")

    if closure_summary:
        doc.add_heading("Summary", 2)
        doc.add_paragraph(closure_summary)

    if dep.get("deployment_summary"):
        doc.add_heading("Approval request", 2)
        for line in dep["deployment_summary"].splitlines():
            doc.add_paragraph(line)

    if dep.get("readiness"):
        doc.add_heading("Readiness checks", 2)
        _checks(doc, dep["readiness"]["checks"])

    if dep.get("validation"):
        doc.add_heading("Post-deployment checks", 2)
        _checks(doc, dep["validation"]["checks"])

    doc.add_heading("Timeline", 2)
    for e in events:
        doc.add_paragraph(f"{e['ts']}  {e['status']}  ({e['actor']}): {e['message']}",
                          style="List Bullet")

    path = REPORTS_DIR / f"deployment_{dep['id']}.docx"
    doc.save(path)
    return path
