"""Part A: subscriber audit, schema validation and repeatable data cleaning."""
from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path

import pandas as pd

from schema_check import SCHEMA, validate_record

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"
CLEAN = DATA / "clean"
MISSING_TOKENS = {"", "NA", "null", "None"}

SUBSCRIBER_COLUMNS = [
    "subscriber_id", "name", "phone", "city", "plan_id", "contract",
    "tenure_months", "monthly_charges_inr", "support_calls_30d", "autopay",
    "signup_date", "cancellation_reason", "retention_offer_declined", "churned",
    "tenure_months_imputed", "monthly_charges_inr_imputed",
    "support_calls_30d_imputed", "billing_mismatch", "signup_date_invalid",
]
TICKET_COLUMNS = [
    "ticket_id", "subscriber_id", "created_at", "category", "channel", "priority",
    "city", "agent_id", "resolution_hours", "text",
]


def is_missing(value) -> bool:
    if pd.isna(value):
        return True
    return str(value).strip() in MISSING_TOKENS


def read_raw_subscribers() -> pd.DataFrame:
    return pd.read_csv(DATA / "raw_subscribers.csv", dtype=str, keep_default_na=False)


def audit_subscribers(raw: pd.DataFrame) -> pd.DataFrame:
    """Create the 14 required raw-data audit checks in the specified order."""
    plans = pd.read_csv(DATA / "plans.csv", dtype=str, keep_default_na=False)
    plan_ids = set(plans["plan_id"].astype(str))
    exact_dedup = raw.drop_duplicates(keep="first")

    tenure = pd.to_numeric(raw["tenure_months"].str.strip(), errors="coerce")
    charges = pd.to_numeric(raw["monthly_charges_inr"].str.strip(), errors="coerce")
    billed = pd.to_numeric(raw["total_billed_inr"].str.strip(), errors="coerce")
    valid_tenure = tenure.between(1, 72, inclusive="both")
    valid_charges = charges.gt(0)
    billing_mismatch = valid_tenure & valid_charges & billed.notna() & (
        billed.ne(tenure * charges)
    )
    signup_dates = pd.to_datetime(raw["signup_date"], errors="coerce")
    nonempty_plan = raw["plan_id"].map(lambda x: not is_missing(x))

    values = [
        ("rows", len(raw)),
        ("exact_duplicate_rows", int(raw.duplicated(keep="first").sum())),
        ("key_duplicate_rows_after_exact", int(exact_dedup["subscriber_id"].duplicated(keep="first").sum())),
        ("missing_tenure_months", int(raw["tenure_months"].map(is_missing).sum())),
        ("missing_monthly_charges_inr", int(raw["monthly_charges_inr"].map(is_missing).sum())),
        ("missing_support_calls_30d", int(raw["support_calls_30d"].map(is_missing).sum())),
        ("missing_plan_id", int(raw["plan_id"].map(is_missing).sum())),
        ("contract_distinct_raw", int(raw["contract"].nunique(dropna=False))),
        ("city_distinct_raw", int(raw["city"].nunique(dropna=False))),
        ("tenure_out_of_range", int((tenure.notna() & ~valid_tenure).sum())),
        ("monthly_charges_not_positive", int((charges.notna() & ~valid_charges).sum())),
        ("billing_total_mismatch", int(billing_mismatch.sum())),
        ("unparseable_signup_date", int(signup_dates.isna().sum())),
        ("unknown_plan_id", int((nonempty_plan & ~raw["plan_id"].isin(plan_ids)).sum())),
    ]
    return pd.DataFrame(values, columns=["check", "value"])


def validation_report(raw: pd.DataFrame, clean: pd.DataFrame) -> pd.DataFrame:
    rows = []
    summary = []
    for stage, frame in (("raw", raw), ("clean", clean)):
        counts: dict[tuple[str, str], int] = {}
        rows_with_violations = 0
        for record in frame.to_dict(orient="records"):
            violations = validate_record(record, SCHEMA)
            if violations:
                rows_with_violations += 1
            for pair in violations:
                counts[pair] = counts.get(pair, 0) + 1
        for (field, rule), count in sorted(counts.items()):
            rows.append({"stage": stage, "field": field, "rule": rule, "violations": count})
        summary.append({
            "stage": stage,
            "field": "ALL",
            "rule": "rows_with_any_violation",
            "violations": rows_with_violations,
        })
    return pd.DataFrame(rows + summary, columns=["stage", "field", "rule", "violations"])


def _normalise_subscribers(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    # Trim every field and collapse repeated inner spaces before interpreting missing values.
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)

    # Empty cancellation_reason means the subscriber did not cancel; other empty placeholders are missing.
    for col in df.columns:
        if col == "cancellation_reason":
            df[col] = df[col].replace({"NA": pd.NA, "null": pd.NA, "None": pd.NA})
        else:
            df[col] = df[col].replace({"": pd.NA, "NA": pd.NA, "null": pd.NA, "None": pd.NA})

    df["name"] = df["name"].astype("string").str.title()
    df["phone"] = df["phone"].astype("string").str.replace(r"\D", "", regex=True).str[-10:]
    df["contract"] = (
        df["contract"].astype("string").str.lower().str.replace(" ", "-", regex=False)
        .replace({"mnth-to-month": "month-to-month"})
    )
    df["city"] = df["city"].astype("string").str.title()
    return df


def _write_rejected(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["entity", "record_id", "reason"])


def _clean_subscriber_frame(raw: pd.DataFrame, rejected: list[dict]) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    df = _normalise_subscribers(raw)

    before_exact = len(df)
    df = df.drop_duplicates(keep="first").copy()
    exact_dropped = before_exact - len(df)

    before_key = len(df)
    df["_file_order"] = range(len(df))
    df["_last_updated_sort"] = pd.to_datetime(df["last_updated"], errors="coerce")
    df = df.sort_values(["_last_updated_sort", "_file_order"], kind="mergesort")
    df = df.drop_duplicates(subset=["subscriber_id"], keep="last").copy()
    stale_dropped = before_key - len(df)
    df = df.drop(columns=["_file_order", "_last_updated_sort"])

    plans = pd.read_csv(DATA / "plans.csv", dtype=str, keep_default_na=False)
    valid_plan_ids = set(plans["plan_id"].astype(str))
    missing_plan = df["plan_id"].isna()
    unknown_plan = df["plan_id"].notna() & ~df["plan_id"].isin(valid_plan_ids)
    for _, row in df[missing_plan].iterrows():
        rejected.append({"entity": "subscriber", "record_id": row["subscriber_id"], "reason": "missing_plan_id"})
    for _, row in df[unknown_plan].iterrows():
        rejected.append({"entity": "subscriber", "record_id": row["subscriber_id"], "reason": "unknown_plan_id"})
    df = df.loc[~(missing_plan | unknown_plan)].copy()

    # Convert numeric values; out-of-range tenure and non-positive charges become missing.
    numeric_cols = ["tenure_months", "monthly_charges_inr", "support_calls_30d", "total_billed_inr",
                    "retention_offer_declined", "churned"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    bad_tenure = ~df["tenure_months"].between(1, 72, inclusive="both")
    df.loc[bad_tenure, "tenure_months"] = pd.NA
    df.loc[df["monthly_charges_inr"] <= 0, "monthly_charges_inr"] = pd.NA

    df["tenure_months_imputed"] = df["tenure_months"].isna()
    df["monthly_charges_inr_imputed"] = df["monthly_charges_inr"].isna()
    df["support_calls_30d_imputed"] = df["support_calls_30d"].isna()

    # Overall medians for tenure and support calls; within-plan median for monthly charges.
    tenure_median = df["tenure_months"].median()
    support_median = df["support_calls_30d"].median()
    df["tenure_months"] = df["tenure_months"].fillna(tenure_median)
    df["support_calls_30d"] = df["support_calls_30d"].fillna(support_median)
    plan_medians = df.groupby("plan_id")["monthly_charges_inr"].transform("median")
    df["monthly_charges_inr"] = df["monthly_charges_inr"].fillna(plan_medians)

    parsed_signup = pd.to_datetime(df["signup_date"], errors="coerce")
    df["signup_date_invalid"] = parsed_signup.isna()
    df["signup_date"] = parsed_signup.dt.strftime("%Y-%m-%d").fillna("")

    expected_billed = df["tenure_months"] * df["monthly_charges_inr"]
    comparable = ~df["tenure_months_imputed"] & ~df["monthly_charges_inr_imputed"]
    df["billing_mismatch"] = comparable & df["total_billed_inr"].notna() & (
        df["total_billed_inr"].ne(expected_billed)
    )

    # The required final output intentionally omits total_billed_inr and last_updated.
    df = df.sort_values("subscriber_id", kind="mergesort").reset_index(drop=True)
    for col in ["tenure_months", "support_calls_30d", "retention_offer_declined", "churned"]:
        df[col] = df[col].round().astype(int)
    df["monthly_charges_inr"] = df["monthly_charges_inr"].astype(float)
    df = df[SUBSCRIBER_COLUMNS]

    log = {
        "exact_duplicates_dropped": int(exact_dropped),
        "stale_key_duplicates_dropped": int(stale_dropped),
        "rejected_subscribers": int(missing_plan.sum() + unknown_plan.sum()),
        "imputed_tenure_months": int(df["tenure_months_imputed"].sum()),
        "imputed_monthly_charges_inr": int(df["monthly_charges_inr_imputed"].sum()),
        "imputed_support_calls_30d": int(df["support_calls_30d_imputed"].sum()),
        "billing_mismatch_flagged": int(df["billing_mismatch"].sum()),
        "signup_date_invalid_flagged": int(df["signup_date_invalid"].sum()),
        "subscribers_out": int(len(df)),
    }
    # Preserve the non-imputed, valid-charge sample frame for the seeded experiment.
    experiment_base = df.loc[~df["monthly_charges_inr_imputed"]].copy()
    return df, log, experiment_base


def _clean_linked_sources(subscribers: pd.DataFrame, rejected: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    valid_ids = set(subscribers["subscriber_id"].astype(str))

    ticket_path = DATA / "tickets_ingested.json"
    with ticket_path.open(encoding="utf-8") as handle:
        tickets = pd.DataFrame(json.load(handle))
    ticket_orphans = ~tickets["subscriber_id"].astype(str).isin(valid_ids)
    for _, row in tickets.loc[ticket_orphans].iterrows():
        rejected.append({"entity": "ticket", "record_id": row["ticket_id"], "reason": "orphan_subscriber"})
    tickets = tickets.loc[~ticket_orphans].copy()
    tickets["created_at"] = pd.to_datetime(tickets["created_at"], errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S")
    tickets["resolution_hours"] = tickets["resolution_hours"].apply(
        lambda value: "" if pd.isna(value) else value
    )
    tickets = tickets.sort_values("ticket_id", kind="mergesort").reset_index(drop=True)
    tickets = tickets[TICKET_COLUMNS]

    usage = pd.read_csv(DATA / "monthly_usage.csv", dtype=str, keep_default_na=False)
    usage_orphans = ~usage["subscriber_id"].astype(str).isin(valid_ids)
    for _, row in usage.loc[usage_orphans].iterrows():
        rejected.append({
            "entity": "monthly_usage",
            "record_id": f"{row['subscriber_id']}|{row['month']}",
            "reason": "orphan_subscriber",
        })
    usage = usage.loc[~usage_orphans].copy()
    usage = usage.sort_values(["subscriber_id", "month"], kind="mergesort").reset_index(drop=True)

    linked_log = {
        "tickets_out": int(len(tickets)),
        "usage_rows_out": int(len(usage)),
        "rejected_tickets": int(ticket_orphans.sum()),
        "rejected_usage_rows": int(usage_orphans.sum()),
    }
    return tickets, usage, linked_log


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _imputation_experiment(raw: pd.DataFrame, clean_subscribers: pd.DataFrame) -> pd.DataFrame:
    """Compare three charge imputers on 200 seeded, originally valid charges."""
    # Recreate the subscriber choice before imputing so only truly observed valid charges qualify.
    normalised = _normalise_subscribers(raw)
    normalised = normalised.drop_duplicates(keep="first").copy()
    normalised["_file_order"] = range(len(normalised))
    normalised["_last_updated_sort"] = pd.to_datetime(normalised["last_updated"], errors="coerce")
    normalised = normalised.sort_values(["_last_updated_sort", "_file_order"], kind="mergesort")
    normalised = normalised.drop_duplicates("subscriber_id", keep="last")
    normalised = normalised.loc[normalised["plan_id"].isin(set(pd.read_csv(DATA / "plans.csv")["plan_id"]))]
    original_charges = pd.to_numeric(normalised["monthly_charges_inr"], errors="coerce")
    valid_original = original_charges.gt(0) & original_charges.notna()
    valid_ids = set(normalised.loc[valid_original, "subscriber_id"].astype(str))

    sample = clean_subscribers.loc[clean_subscribers["subscriber_id"].astype(str).isin(valid_ids)].copy()
    sample = sample.sort_values("subscriber_id", kind="mergesort").reset_index(drop=True)
    n = len(sample)
    selected_indices = random.Random(7).sample(range(n), 200)
    selected = sample.iloc[selected_indices].copy()
    remaining = sample.drop(index=selected_indices)
    actual = selected["monthly_charges_inr"].astype(float)

    global_mean = float(remaining["monthly_charges_inr"].mean())
    global_median = float(remaining["monthly_charges_inr"].median())
    plan_medians = remaining.groupby("plan_id")["monthly_charges_inr"].median()
    plan_predictions = selected["plan_id"].map(plan_medians)

    rows = [
        {"strategy": "global_mean", "mae_inr": float((actual - global_mean).abs().mean())},
        {"strategy": "global_median", "mae_inr": float((actual - global_median).abs().mean())},
        {"strategy": "plan_median", "mae_inr": float((actual - plan_predictions).abs().mean())},
    ]
    return pd.DataFrame(rows, columns=["strategy", "mae_inr"])


def run_cleaning_once(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[dict], dict, pd.DataFrame, pd.DataFrame]:
    rejected: list[dict] = []
    subscribers, subscriber_log, _ = _clean_subscriber_frame(raw, rejected)
    tickets, usage, linked_log = _clean_linked_sources(subscribers, rejected)

    CLEAN.mkdir(parents=True, exist_ok=True)
    subscribers.to_csv(CLEAN / "subscribers.csv", index=False)
    tickets.to_csv(CLEAN / "tickets.csv", index=False)
    usage.to_csv(CLEAN / "monthly_usage.csv", index=False)

    log = {**subscriber_log, **linked_log}
    return subscribers, rejected, log, tickets, usage


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    CLEAN.mkdir(parents=True, exist_ok=True)
    raw = read_raw_subscribers()

    audit_subscribers(raw).to_csv(OUTPUTS / "audit_report.csv", index=False)

    # First full cleaning run.
    subscribers_1, rejected_1, log_1, tickets_1, usage_1 = run_cleaning_once(raw)
    hash_1 = _sha256(CLEAN / "subscribers.csv")

    # Second full run from the same untouched inputs; overwrite outputs deterministically.
    subscribers_2, rejected_2, log_2, tickets_2, usage_2 = run_cleaning_once(raw)
    hash_2 = _sha256(CLEAN / "subscribers.csv")

    # Validation is reported on all raw rows and all final cleaned rows.
    validation_report(raw, subscribers_2).to_csv(OUTPUTS / "validation_report.csv", index=False)
    _write_rejected(rejected_2).to_csv(OUTPUTS / "rejected_rows.csv", index=False)

    clean_log = {
        **log_2,
        "sha256_run1": hash_1,
        "sha256_run2": hash_2,
    }
    (OUTPUTS / "clean_log.json").write_text(json.dumps(clean_log, indent=2) + "\n", encoding="utf-8")

    _imputation_experiment(raw, subscribers_2).to_csv(OUTPUTS / "imputation_experiment.csv", index=False)

    if hash_1 != hash_2:
        raise RuntimeError("Cleaning is not reproducible: subscriber SHA-256 hashes differ")

    print("Part A cleaning complete")
    print("Audit:")
    print(pd.read_csv(OUTPUTS / "audit_report.csv").to_string(index=False))
    print("Validation summary:")
    print(pd.read_csv(OUTPUTS / "validation_report.csv").tail(2).to_string(index=False))
    print("Clean counts:", {
        "subscribers": len(subscribers_2),
        "tickets": len(tickets_2),
        "usage": len(usage_2),
        "rejected": len(rejected_2),
        "sha256_match": hash_1 == hash_2,
    })
    print("Imputation experiment:")
    print(pd.read_csv(OUTPUTS / "imputation_experiment.csv").to_string(index=False))


if __name__ == "__main__":
    main()
