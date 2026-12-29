import os
import json
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone
from evidently import Report
from evidently.metrics import ValueDrift

ROOT = Path(__file__).resolve().parent.parent

API_URL = os.getenv(
    "TICKETROUTER_API_URL",
    "https://ticketrouter-api-tqmn.onrender.com/api/tickets"
)

REFERENCE_PATH = ROOT / "reference_monitoring.csv"
REPORT_DIR = ROOT / "reports"


def fetch_production_tickets():
    response = requests.get(API_URL, timeout=60)
    response.raise_for_status()

    tickets = response.json().get("tickets", [])

    if not tickets:
        raise RuntimeError("No production tickets available.")

    rows = []
    for ticket in tickets:
        text = (
            (ticket.get("subject") or "")
            + " "
            + (ticket.get("description") or "")
        )
        rows.append({
            "text_length": float(len(text)),
            "word_count": float(len(text.split())),
            "queue": str(ticket.get("predicted_queue") or "Unknown")
        })

    return pd.DataFrame(rows)


def run_monitoring():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    reference = pd.read_csv(REFERENCE_PATH)
    current = fetch_production_tickets()

    report = Report([
        ValueDrift(column="text_length"),
        ValueDrift(column="word_count")
    ])

    snapshot = report.run(
        current_data=current,
        reference_data=reference
    )

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    html_path = REPORT_DIR / f"drift_report_{timestamp}.html"
    json_path = REPORT_DIR / f"monitoring_status_{timestamp}.json"

    snapshot.save_html(str(html_path))

    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "REPORT GENERATED",
        "reference_records": len(reference),
        "current_records": len(current),
        "monitored_features": ["text_length", "word_count"],
        "html_report": html_path.name,
        "note": "See HTML report for individual drift results."
    }

    with open(json_path, "w") as f:
        json.dump(output, f, indent=2)

    print(json.dumps(output, indent=2))
    print("HTML report:", html_path)
    print("JSON report:", json_path)

    return output


if __name__ == "__main__":
    run_monitoring()
