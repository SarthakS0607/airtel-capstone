"""Part A: reliable ingestion from the supplied offline ticket API."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

import requests

from mock_api import MockTicketAPI


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"
DATA_DIR = ROOT / "data"


def fetch_all(
    api: Any,
    per_page: int = 50,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[list[dict], dict]:
    """Fetch all ticket pages, retry transient failures and keep first ticket IDs.

    The injected sleep function makes retry timing testable without actually
    waiting. A page is advanced only after a successful non-empty response.
    """
    token = os.environ.get("CARE_API_TOKEN", "demo-key")
    headers = {"Authorization": "Bearer " + token}

    raw_rows: list[dict] = []
    stats = {
        "raw_rows_fetched": 0,
        "unique_tickets": 0,
        "duplicates_removed": 0,
        "api_calls": 0,
        "pages_with_data": 0,
        "rate_limited_429": 0,
        "timeouts": 0,
        "simulated_wait_seconds": 0,
        "auth_failure_status": None,
        "auth_failure_retried": False,
    }

    page = 1
    while True:
        consecutive_failures = 0
        while True:
            stats["api_calls"] += 1
            try:
                response = api.get(page=page, per_page=per_page, headers=headers)
            except requests.exceptions.Timeout:
                stats["timeouts"] += 1
                consecutive_failures += 1
                if consecutive_failures >= 5:
                    raise RuntimeError(
                        f"Page {page} failed {consecutive_failures} consecutive times (timeout)"
                    )
                wait_seconds = 2 ** (consecutive_failures - 1)
                sleep(wait_seconds)
                stats["simulated_wait_seconds"] += wait_seconds
                continue

            status = response.status_code
            if status in (400, 401):
                raise RuntimeError(f"Ticket API request failed with HTTP {status}")

            if status == 429:
                stats["rate_limited_429"] += 1
                consecutive_failures += 1
                if consecutive_failures >= 5:
                    raise RuntimeError(
                        f"Page {page} failed {consecutive_failures} consecutive times (HTTP 429)"
                    )
                retry_after = response.headers.get("Retry-After")
                if retry_after is not None:
                    wait_seconds = float(retry_after)
                else:
                    wait_seconds = 2 ** (consecutive_failures - 1)
                sleep(wait_seconds)
                stats["simulated_wait_seconds"] += wait_seconds
                continue

            if not 200 <= status < 300:
                raise RuntimeError(f"Ticket API request failed with HTTP {status}")

            payload = response.json()
            if not isinstance(payload, list):
                raise RuntimeError(f"Ticket API page {page} returned a non-list JSON payload")
            break

        # A successful page resets the consecutive-failure counter.
        if not payload:
            break

        raw_rows.extend(payload)
        stats["pages_with_data"] += 1
        page += 1

    seen: set[str] = set()
    unique_rows: list[dict] = []
    for row in raw_rows:
        ticket_id = row.get("ticket_id")
        if ticket_id not in seen:
            seen.add(ticket_id)
            unique_rows.append(row)

    stats["raw_rows_fetched"] = len(raw_rows)
    stats["unique_tickets"] = len(unique_rows)
    stats["duplicates_removed"] = len(raw_rows) - len(unique_rows)
    return unique_rows, stats


def check_auth_failure() -> tuple[int | None, bool]:
    """Exercise the required missing-header case once, without retrying."""
    api = MockTicketAPI(path=str(DATA_DIR / "ticket_store.json"))
    retried = False
    response = api.get(page=1, per_page=50, headers={})
    if response.status_code in (400, 401):
        return response.status_code, retried
    raise RuntimeError("The mock API did not reject the missing authorization header")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    api = MockTicketAPI(path=str(DATA_DIR / "ticket_store.json"))
    rows, stats = fetch_all(api, per_page=50, sleep=lambda seconds: None)

    auth_status, auth_retried = check_auth_failure()
    stats["auth_failure_status"] = auth_status
    stats["auth_failure_retried"] = auth_retried

    report_path = OUTPUT_DIR / "ingest_report.json"
    report_path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")

    # Save the de-duplicated ticket payload for the cleaning stage.
    raw_path = DATA_DIR / "tickets_ingested.json"
    raw_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(stats, indent=2))
    print(f"Saved {len(rows)} unique tickets to {raw_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
