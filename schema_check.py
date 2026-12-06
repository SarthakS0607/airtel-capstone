"""Schema validation utilities for Airtel capstone Part A."""

SCHEMA = {
    "subscriber_id": {"type": "str", "required": True},
    "plan_id": {
        "type": "str",
        "required": True,
        "allowed": ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"],
    },
    "contract": {
        "type": "str",
        "required": True,
        "allowed": ["month-to-month", "one-year", "two-year"],
    },
    "tenure_months": {"type": "int", "required": True, "min": 1, "max": 72},
    "monthly_charges_inr": {"type": "float", "required": True, "min": 1, "max": 3000},
    "support_calls_30d": {"type": "int", "required": True, "min": 0, "max": 20},
    "autopay": {"type": "str", "required": True, "allowed": ["Yes", "No"]},
}

MISSING_VALUES = {"", "NA", "null", "None"}


def safe_int(value):
    try:
        # Avoid silently accepting a fractional value such as "2.5" as an int.
        number = float(value)
        if not number.is_integer():
            return None
        return int(number)
    except (TypeError, ValueError, OverflowError):
        return None


def safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError, OverflowError):
        return None


def validate_record(record, schema):
    """Return all (field, rule) violations for one record, without normalizing it."""
    violations = []
    converters = {"str": str, "int": safe_int, "float": safe_float}

    for field, rules in schema.items():
        value = record.get(field)
        if value is None or (isinstance(value, str) and value.strip() in MISSING_VALUES):
            if rules.get("required", False):
                violations.append((field, "required"))
            continue

        kind = rules.get("type")
        converter = converters.get(kind)
        converted = converter(value) if converter else value
        if kind in ("int", "float") and converted is None:
            violations.append((field, "type"))
            continue

        if "min" in rules and converted < rules["min"]:
            violations.append((field, "min"))
        if "max" in rules and converted > rules["max"]:
            violations.append((field, "max"))
        if "allowed" in rules and value not in rules["allowed"]:
            violations.append((field, "allowed"))

    return violations
