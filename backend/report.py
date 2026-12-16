"""Deployment closure report (Word document)."""
from docx import Document

from config import REPORTS_DIR


def write_report(dep, events, validation=None):
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    doc = Document()
    doc.add_heading(f"Deployment Report #{dep['id']}", 1)
    doc.add_paragraph(f"{dep['app']} {dep['version']}: {dep['from_env']} -> {dep['to_env']}")
    doc.add_paragraph(f"Final status before closure: {dep['status']}")
    doc.add_paragraph(f"Risk: {dep['risk_level']} - {dep['risk_summary']}")
    doc.add_paragraph(f"Approver: {dep['approver'] or 'n/a'}")

    if validation:
        doc.add_heading("Post-deployment checks", 2)
        for c in validation["checks"]:
            mark = "PASS" if c["passed"] else "FAIL"
            doc.add_paragraph(f"[{mark}] {c['name']}: {c['detail']}", style="List Bullet")

    doc.add_heading("Timeline", 2)
    for e in events:
        doc.add_paragraph(f"{e['ts']}  {e['status']}  ({e['actor']}): {e['message']}",
                          style="List Bullet")

    path = REPORTS_DIR / f"deployment_{dep['id']}.docx"
    doc.save(path)
    return path
