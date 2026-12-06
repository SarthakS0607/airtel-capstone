from pathlib import Path
import json

import pandas as pd
import pytest

from mock_api import MockTicketAPI
from part_a_ingest import fetch_all
from schema_check import SCHEMA, validate_record

ROOT = Path(__file__).resolve().parents[1]


def test_fetch_all_matches_ingestion_acceptance():
    rows, stats = fetch_all(
        MockTicketAPI(path=str(ROOT / "data" / "ticket_store.json")),
        per_page=50,
        sleep=lambda seconds: None,
    )
    assert len(rows) == 3582
    assert stats == {
        "raw_rows_fetched": 3594,
        "unique_tickets": 3582,
        "duplicates_removed": 12,
        "api_calls": 83,
        "pages_with_data": 72,
        "rate_limited_429": 9,
        "timeouts": 1,
        "simulated_wait_seconds": 19,
        "auth_failure_status": None,
        "auth_failure_retried": False,
    }


def test_schema_validator_does_not_normalize():
    valid = {
        "subscriber_id": "S0001",
        "plan_id": "P01",
        "contract": "one-year",
        "tenure_months": "12",
        "monthly_charges_inr": "499",
        "support_calls_30d": "1",
        "autopay": "Yes",
    }
    assert validate_record(valid, SCHEMA) == []
    invalid = dict(valid, contract="One-Year")
    assert ("contract", "allowed") in validate_record(invalid, SCHEMA)


def test_clean_outputs_match_acceptance():
    subscribers = pd.read_csv(ROOT / "data" / "clean" / "subscribers.csv")
    tickets = pd.read_csv(ROOT / "data" / "clean" / "tickets.csv")
    usage = pd.read_csv(ROOT / "data" / "clean" / "monthly_usage.csv")
    rejected = pd.read_csv(ROOT / "outputs" / "rejected_rows.csv")
    report = json.loads((ROOT / "outputs" / "ingest_report.json").read_text())
    log = json.loads((ROOT / "outputs" / "clean_log.json").read_text())

    assert report["raw_rows_fetched"] == 3594
    assert len(subscribers) == 2388
    assert subscribers["churned"].sum() == 331
    assert (subscribers["autopay"] == "Yes").sum() == 1059
    assert subscribers["subscriber_id"].is_unique
    assert subscribers["phone"].is_unique
    assert subscribers["phone"].astype(str).str.fullmatch(r"\d{10}").all()
    assert len(tickets) == 3568
    assert tickets["resolution_hours"].isna().sum() == 76
    assert len(usage) == 14328
    assert len(rejected) == 98
    assert log["sha256_run1"] == log["sha256_run2"]


def test_validation_report_has_expected_raw_and_clean_counts():
    report = pd.read_csv(ROOT / "outputs" / "validation_report.csv")
    raw = report.loc[(report.stage == "raw") & (report.field == "ALL"), "violations"].iloc[0]
    clean = report.loc[(report.stage == "clean") & (report.field == "ALL"), "violations"].iloc[0]
    assert raw == 1255
    assert clean == 0


def test_audit_and_field_validation_match_reference_counts():
    audit = pd.read_csv(ROOT / "outputs" / "audit_report.csv").set_index("check")["value"].to_dict()
    assert audit == {
        "rows": 2450,
        "exact_duplicate_rows": 30,
        "key_duplicate_rows_after_exact": 20,
        "missing_tenure_months": 90,
        "missing_monthly_charges_inr": 60,
        "missing_support_calls_30d": 25,
        "missing_plan_id": 5,
        "contract_distinct_raw": 13,
        "city_distinct_raw": 32,
        "tenure_out_of_range": 6,
        "monthly_charges_not_positive": 8,
        "billing_total_mismatch": 90,
        "unparseable_signup_date": 18,
        "unknown_plan_id": 7,
    }
    validation = pd.read_csv(ROOT / "outputs" / "validation_report.csv")
    observed = {
        (row.stage, row.field, row.rule): int(row.violations)
        for row in validation.itertuples() if row.field != "ALL"
    }
    assert observed == {
        ("raw", "contract", "allowed"): 1136,
        ("raw", "monthly_charges_inr", "min"): 8,
        ("raw", "monthly_charges_inr", "required"): 60,
        ("raw", "plan_id", "allowed"): 7,
        ("raw", "plan_id", "required"): 5,
        ("raw", "support_calls_30d", "required"): 25,
        ("raw", "tenure_months", "max"): 3,
        ("raw", "tenure_months", "min"): 3,
        ("raw", "tenure_months", "required"): 90,
    }
