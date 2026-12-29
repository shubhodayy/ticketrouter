import os
import requests
import pandas as pd

from datetime import datetime, timezone
from evidently import Report
from evidently.metrics import ValueDrift

API_URL = os.getenv(
    "TICKETROUTER_API_URL",
    "https://ticketrouter-api-tqmn.onrender.com/api/tickets"
)

REFERENCE_PATH = "/content/ticketrouter/reference_monitoring.csv"
REPORT_DIR = "/content/ticketrouter/reports"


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
    os.makedirs(REPORT_DIR, exist_ok=True)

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
    html_path = f"{REPORT_DIR}/drift_report_{timestamp}.html"
    snapshot.save_html(html_path)

    print("Reference records:", len(reference))
    print("Production records:", len(current))
    print("Monitoring report created:", html_path)
    print("Note: Numerical feature drift only; queue drift is not evaluated.")

    return snapshot


if __name__ == "__main__":
    run_monitoring()
