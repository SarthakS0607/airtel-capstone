
from pathlib import Path
import json

import pandas as pd


ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
CLEAN_DATA = ROOT / "data" / "clean"

OUTPUTS.mkdir(exist_ok=True)


def load_data():
    extractions = pd.read_csv(OUTPUTS / "extraction_results.csv")
    tickets = pd.read_csv(CLEAN_DATA / "tickets.csv")
    churn_scores = pd.read_csv(OUTPUTS / "churn_scores.csv")
    subscribers = pd.read_csv(OUTPUTS / "subscriber_features.csv")

    return extractions, tickets, churn_scores, subscribers


def build_queues():
    extractions, tickets, churn_scores, subscribers = load_data()

    # Keep only successfully accepted extractions.
    accepted = extractions[
        extractions["status"].astype(str).str.lower() == "accepted"
    ].copy()

    print(f"Accepted extractions: {len(accepted)}")

    if len(accepted) != 293:
        raise ValueError(
            f"Expected 293 accepted extractions, found {len(accepted)}."
        )

    # Join extraction results with ticket timestamps.
    queue_data = accepted.merge(
        tickets[["ticket_id", "subscriber_id", "created_at"]],
        on="ticket_id",
        how="inner",
        validate="one_to_one"
    )

    # Join each subscriber's churn probability and risk band.
    queue_data = queue_data.merge(
        churn_scores[
            ["subscriber_id", "churn_probability", "risk_band"]
        ],
        on="subscriber_id",
        how="inner",
        validate="many_to_one"
    )

    # Join actual churn labels for evaluation.
    queue_data = queue_data.merge(
        subscribers[["subscriber_id", "churned"]],
        on="subscriber_id",
        how="inner",
        validate="many_to_one"
    )

    if len(queue_data) != len(accepted):
        raise ValueError(
            "Some accepted extractions could not be matched "
            "to tickets, churn scores, or subscriber labels."
        )

    # Prepare sorting columns.
    urgency_order = {
        "urgent": 0,
        "normal": 1,
        "low": 2
    }

    risk_order = {
        "High": 0,
        "Medium": 1,
        "Low": 2
    }

    queue_data["urgency_rank"] = (
        queue_data["urgency"].astype(str).str.lower().map(urgency_order)
    )

    queue_data["risk_rank"] = queue_data["risk_band"].map(risk_order)

    if queue_data[["urgency_rank", "risk_rank"]].isna().any().any():
        raise ValueError("Unexpected urgency or risk-band value found.")

    queue_data["created_at"] = pd.to_datetime(
        queue_data["created_at"],
        errors="raise"
    )

    queue_data["churned"] = pd.to_numeric(
        queue_data["churned"],
        errors="raise"
    ).astype(int)

    # Queue 1: urgency, then oldest ticket, then ticket ID.
    urgency_only = queue_data.sort_values(
        ["urgency_rank", "created_at", "ticket_id"],
        ascending=True,
        kind="stable"
    ).head(25).copy()

    # Queue 2: urgency, risk band, oldest ticket, then ticket ID.
    risk_aware = queue_data.sort_values(
        ["urgency_rank", "risk_rank", "created_at", "ticket_id"],
        ascending=True,
        kind="stable"
    ).head(25).copy()

    return queue_data, urgency_only, risk_aware, subscribers


def evaluate_queue(queue):
    # Count each subscriber only once for churn-rate evaluation.
    unique_subscribers = queue.drop_duplicates("subscriber_id")

    return {
        "ticket_count": int(len(queue)),
        "distinct_subscribers": int(
            unique_subscribers["subscriber_id"].nunique()
        ),
        "churned_subscribers": int(
            unique_subscribers["churned"].sum()
        ),
        "churn_rate": float(unique_subscribers["churned"].mean())
    }


def main():
    all_data, urgency_only, risk_aware, subscribers = build_queues()

    # Export the risk-aware queue using the required columns.
    export_columns = [
        "ticket_id",
        "subscriber_id",
        "urgency",
        "issue_type",
        "risk_band",
        "churn_probability"
    ]

    risk_aware[export_columns].to_csv(
        OUTPUTS / "priority_queue.csv",
        index=False
    )

    # Calculate overall subscriber churn rate.
    base_churn_rate = float(
        pd.to_numeric(subscribers["churned"]).mean()
    )

    urgency_metrics = evaluate_queue(urgency_only)
    risk_metrics = evaluate_queue(risk_aware)

    # Count Low-band tickets in the urgency-only queue.
    low_band_count = int(
        (urgency_only["risk_band"] == "Low").sum()
    )

    lift = (
    risk_metrics["churn_rate"] / base_churn_rate
    if base_churn_rate > 0
    else None
)

    evaluation = {
        "base_churn_rate": base_churn_rate,
        "urgency_only": urgency_metrics,
        "risk_aware": risk_metrics,
        "risk_aware_lift": lift,
        "low_band_tickets_in_urgency_only": low_band_count,
        "risk_aware_urgent_tickets": int(
            (risk_aware["urgency"].str.lower() == "urgent").sum()
        ),
        "risk_aware_first_ticket": {
            "ticket_id": str(risk_aware.iloc[0]["ticket_id"]),
            "subscriber_id": str(risk_aware.iloc[0]["subscriber_id"]),
            "issue_type": str(risk_aware.iloc[0]["issue_type"]),
            "risk_band": str(risk_aware.iloc[0]["risk_band"]),
            "churn_probability": float(
                risk_aware.iloc[0]["churn_probability"]
            )
        }
    }

    with open(OUTPUTS / "queue_evaluation.json", "w") as file:
        json.dump(evaluation, file, indent=4)

    # Generate a short memo to help write the README.
    memo = f"""
Decision Memo — Priority Queue

The urgency-only queue handles tickets based on urgency and waiting
time. It is simple and gives priority to customers with urgent issues,
but it does not consider their likelihood of leaving.

The risk-aware queue also considers churn risk after urgency.
Its churn rate is {risk_metrics['churn_rate']:.4f}, compared with
{urgency_metrics['churn_rate']:.4f} for the urgency-only queue.
This represents a lift of {lift:.2f} times.

The urgency-only queue contains {low_band_count} Low-risk tickets.
The risk-aware approach can therefore help the retention team focus
on customers who are more likely to churn.

However, risk-aware ranking may deprioritize lower-risk customers
even when they have been waiting longer. Urgency-only ranking may
be preferable when fair handling time and service urgency matter
more than retention value.

Recommended approach: use urgency first, then churn risk to decide
which equally urgent tickets should receive retention attention.
""".strip()

    (OUTPUTS / "queue_decision_memo.txt").write_text(
        memo,
        encoding="utf-8"
    )

    print("\nQUEUE EVALUATION")
    print(json.dumps(evaluation, indent=4))
    print("\nFiles created:")
    print("outputs/priority_queue.csv")
    print("outputs/queue_evaluation.json")
    print("outputs/queue_decision_memo.txt")


if __name__ == "__main__":
    main()
