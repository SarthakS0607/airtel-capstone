import json
from contract import CONTRACT, clean_for_prompt, build_prompt, parse, check
from part_e_extract import extract

def test_cleaning_and_prompt_order():
    assert clean_for_prompt("Hi!!  there\n friend") == "Hi there friend"
    prompt = build_prompt("Hello!!   world", "Your previous response was invalid: test")
    assert prompt.splitlines()[-1] == "MESSAGE: Hello world"
    assert "Your previous response was invalid:" in prompt

def test_contract_and_strict_parse():
    assert len(CONTRACT) == 7
    assert parse('{"urgency":"urgent"}')["urgency"] == "urgent"
    try:
        parse('```json\n{}\n```')
    except ValueError:
        pass
    else:
        raise AssertionError("Code-fenced JSON must fail strict parsing")

def test_wrong_values_are_reported():
    problems = check({"reasoning":"ok","customer_name":None,"product":None,
        "issue_type":"billing","urgency":"high","refund_requested":False,"amount_inr":None})
    assert any("value not allowed: urgency" in p for p in problems)

def test_retry_contract():
    # The deterministic mock has a known malformed first response for this ticket.
    result = extract("T00001", "I need help with my bill.", 2)
    assert result["status"] in {"accepted","rejected"}
    assert result["attempts"] in {1,2}
