import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gateway

def prepare(role, effort="low"):
    request = dict(model=gateway.MODEL, tools=[{"function":{"name":"read"}}],
                   messages=[dict(role="system", content="## T3 Code orchestration"),
                             dict(role="user",content="example")], reasoning_effort=effort)
    if role=="tool":
        request["messages"].extend([
            dict(role="assistant",tool_calls=[dict(id="one",function=dict(name="read",arguments="{}"))]),
            dict(role="tool",tool_call_id="one",content="complete")])
    return gateway.policy(request)[0]

for role, limit in [("user",384),("tool",192)]:
    q=prepare(role)
    assert q["thinking_token_budget"]==limit
    assert q["min_p"]==q["temperature"]==0
    assert "## Final checks" in q["messages"][0]["content"]
assert "thinking_token_budget" not in prepare("user","high")
print("OK: T3 policy")
