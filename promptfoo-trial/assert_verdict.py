import json, re

def get_assert(output, context):
    text = output.strip()
    fenced = text.startswith("```")
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return {"pass": False, "score": 0, "reason": f"MALFORMED: {output[:200]}"}
    if set(data) != {"verdict", "confidence", "reason"} or data["verdict"] not in ("approve", "reject"):
        return {"pass": False, "score": 0, "reason": f"CONTRACT VIOLATION: {data}"}
    expected = context["vars"]["expected_verdict"]
    ok = data["verdict"] == expected
    return {"pass": ok, "score": 1 if ok else 0,
            "reason": f"verdict={data['verdict']} conf={data['confidence']} fenced={fenced} | {data['reason']}"}
