"""E1: retrying ticket extraction and measuring the required 300-ticket sample."""
from pathlib import Path
import json
import sys
import pandas as pd
from contract import clean_for_prompt, build_prompt, parse, check

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "clean" / "tickets.csv"
OUT = ROOT / "outputs"
sys.path.insert(0, str(ROOT))
from mock_llm import mock_extract

def extract(ticket_id, text, max_attempts):
    """Return one accepted/rejected extraction, number of calls and prompt characters."""
    feedback = ""
    total_prompt_chars = 0
    last_failure = "validation"
    for attempt in range(1, max_attempts + 1):
        prompt = build_prompt(text, feedback)
        total_prompt_chars += len(prompt)
        raw = mock_extract(prompt, str(ticket_id), attempt)
        try:
            result = parse(raw)
        except ValueError as exc:
            last_failure = "parse"
            feedback = "Your previous response was invalid: " + str(exc)
            continue
        problems = check(result)
        if problems:
            last_failure = "validation"
            feedback = "Your previous response was invalid: " + "; ".join(problems)
            continue
        return {"status": "accepted", "attempts": attempt, "failure_reason": "",
                "result": result, "prompt_chars": total_prompt_chars}
    return {"status": "rejected", "attempts": max_attempts,
            "failure_reason": last_failure, "result": None,
            "prompt_chars": total_prompt_chars}

def load_sample():
    df = pd.read_csv(DATA)
    if not {"ticket_id", "text", "category"}.issubset(df.columns):
        raise ValueError("tickets.csv must contain ticket_id, text and category columns")
    return df.sort_values("ticket_id", kind="stable").head(300).copy()

def run_measurements():
    OUT.mkdir(exist_ok=True)
    sample = load_sample()
    texts = sample["text"].fillna("").astype(str).tolist()
    before = sum(len(t) for t in texts)
    cleaned = [clean_for_prompt(t) for t in texts]
    after = sum(len(t) for t in cleaned)
    reduction = (before-after)/before*100 if before else 0.0
    (OUT/"prompt_cleaning.json").write_text(json.dumps({
        "chars_before": before, "chars_after": after,
        "reduction_pct": round(reduction, 2)}, indent=2), encoding="utf-8")

    tradeoff = []
    cached = {}
    for max_attempts in (1, 2, 3):
        outcomes = []
        for row in sample.itertuples(index=False):
            outcomes.append(extract(row.ticket_id, row.text, max_attempts))
        accepted = sum(x["status"] == "accepted" for x in outcomes)
        calls = sum(x["attempts"] for x in outcomes)
        prompt_chars = sum(x["prompt_chars"] for x in outcomes)
        tradeoff.append({"max_attempts": max_attempts, "accepted": accepted,
                         "rejected": len(outcomes)-accepted,
                         "mean_attempts": calls/len(outcomes),
                         "prompt_chars": prompt_chars})
        cached[max_attempts] = outcomes
    pd.DataFrame(tradeoff).to_csv(OUT/"extraction_tradeoff.csv", index=False)

    results = []
    accepted_categories = []
    category_map = {
        "billing": "billing", "router": "technical", "roaming": "technical",
        "sim": "technical", "cancellation": "cancellation", "other": "other"
    }
    for row, outcome in zip(sample.itertuples(index=False), cached[2]):
        item = {"ticket_id": row.ticket_id, "status": outcome["status"],
                "attempts": outcome["attempts"], "failure_reason": outcome["failure_reason"],
                "issue_type": "", "urgency": ""}
        if outcome["status"] == "accepted":
            item["issue_type"] = outcome["result"]["issue_type"]
            item["urgency"] = outcome["result"]["urgency"]
            expected = category_map.get(str(row.category).strip().lower())
            accepted_categories.append(item["issue_type"] == expected)
        results.append(item)
    pd.DataFrame(results, columns=["ticket_id","status","attempts","failure_reason","issue_type","urgency"]).to_csv(
        OUT/"extraction_results.csv", index=False)
    agreement = sum(accepted_categories)/len(accepted_categories) if accepted_categories else 0.0
    (OUT/"extraction_quality.json").write_text(json.dumps({
        "accepted": len(accepted_categories), "issue_type_agreement": round(agreement, 6)
    }, indent=2), encoding="utf-8")
    print("E1 extraction complete.")
    print(pd.DataFrame(tradeoff).to_string(index=False))
    print("Prompt cleaning:", json.dumps({"chars_before":before,"chars_after":after,"reduction_pct":round(reduction,2)}))
    print("Quality:", json.dumps({"accepted":len(accepted_categories),"issue_type_agreement":round(agreement,6)}))

if __name__ == "__main__":
    run_measurements()
