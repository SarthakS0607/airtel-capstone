"""Single source of truth for the E1 extraction contract."""
import json

CONTRACT = {
    "reasoning": {"type": "string", "required": True},
    "customer_name": {"type": ["string", "null"], "required": True},
    "product": {
        "type": ["string", "null"],
        "allowed": ["router", "SIM", "roaming pack", "fibre", None],
        "required": True,
    },
    "issue_type": {
        "type": "string",
        "allowed": ["billing", "technical", "cancellation", "other"],
        "required": True,
    },
    "urgency": {
        "type": "string",
        "allowed": ["urgent", "normal", "low"],
        "required": True,
    },
    "refund_requested": {"type": "boolean", "required": True},
    "amount_inr": {"type": ["number", "null"], "required": True},
}

def clean_for_prompt(text):
    """Remove exclamation marks and collapse all whitespace."""
    return " ".join(str(text).replace("!", "").split())

def build_prompt(text, feedback=""):
    """Build the prompt with customer message as the final line."""
    parts = [
        "Write only valid JSON following this contract.",
        "CONTRACT: " + json.dumps(CONTRACT, ensure_ascii=False, sort_keys=True),
    ]
    if feedback:
        parts.append(feedback)
    parts.append("MESSAGE: " + clean_for_prompt(text))
    return "\n".join(parts)

def parse(raw):
    """Parse strict JSON; never attempt to repair malformed model output."""
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("parse: response is not valid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError("parse: response must be a JSON object")
    return value

def check(result):
    """Return all contract problems found in a parsed object."""
    problems = []
    for key, rule in CONTRACT.items():
        if key not in result:
            problems.append(f"missing key: {key}")
            continue
        value = result[key]
        allowed_types = rule["type"] if isinstance(rule["type"], list) else [rule["type"]]
        type_ok = False
        for kind in allowed_types:
            if kind == "string" and isinstance(value, str):
                type_ok = True
            elif kind == "null" and value is None:
                type_ok = True
            elif kind == "boolean" and isinstance(value, bool):
                type_ok = True
            elif kind == "number" and isinstance(value, (int, float)) and not isinstance(value, bool):
                type_ok = True
        if not type_ok:
            problems.append(f"wrong type: {key}")
            continue
        if "allowed" in rule and value not in rule["allowed"]:
            problems.append(f"value not allowed: {key}={value!r}")
        if rule["type"] == "string" and isinstance(value, str) and not value.strip():
            problems.append(f"empty string: {key}")
    extra = sorted(set(result) - set(CONTRACT))
    if extra:
        problems.append("unexpected keys: " + ", ".join(extra))
    return problems
