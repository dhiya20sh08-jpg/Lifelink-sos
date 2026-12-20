"""Analytics for the dashboard, computed with Pandas."""
import pandas as pd

from utils import parse_iso

STATUSES = ["Received", "Dispatched", "Reached", "Hospital Ready", "Closed", "False Alarm"]


def build_analytics(conn):
    rows = conn.execute("SELECT * FROM incidents").fetchall()
    by_status = {s: 0 for s in STATUSES}
    by_hour = [0] * 24
    if not rows:
        return {"total": 0, "active": 0, "by_status": by_status, "by_hour": by_hour,
                "avg_minutes_to_reach": None, "merged_reports": 0}

    df = pd.DataFrame([dict(r) for r in rows])
    for status, count in df["status"].value_counts().items():
        by_status[status] = int(count)
    for hour, count in pd.to_datetime(df["created_at"]).dt.hour.value_counts().items():
        by_hour[int(hour)] = int(count)

    # Response time: incident created -> status changed to 'Reached' (from the audit log)
    created = {int(r["id"]): parse_iso(r["created_at"]) for r in rows}
    reached = conn.execute(
        "SELECT incident_id, at FROM audit_log WHERE action = 'status:Reached'"
    ).fetchall()
    minutes = [
        (parse_iso(r["at"]) - created[r["incident_id"]]).total_seconds() / 60
        for r in reached if r["incident_id"] in created
    ]
    avg = round(sum(minutes) / len(minutes), 1) if minutes else None

    active = int((~df["status"].isin(["Closed", "False Alarm"])).sum())
    return {
        "total": int(len(df)),
        "active": active,
        "by_status": by_status,
        "by_hour": by_hour,
        "avg_minutes_to_reach": avg,
        "merged_reports": int((df["report_count"] - 1).sum()),
    }
