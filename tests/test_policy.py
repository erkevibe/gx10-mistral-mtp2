import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gateway

def prepare(role, effort="low"):
    request = dict(model=gateway.MODEL, tools=[{"function":{"name":"read"}}],
                   messages=[dict(role="system", content="## T3 Code orchestration"),
                             dict(role=role,content="example")], reasoning_effort=effort)
    return gateway.policy(request)[0]

for role, limit in [("user",384),("tool",256)]:
    q=prepare(role)
    assert q["thinking_token_budget"]==limit
    assert q["min_p"]==q["temperature"]==0
    assert "## Final checks" in q["messages"][0]["content"]
assert "thinking_token_budget" not in prepare("user","high")
print("OK: T3 policy")
