"""Exercise the loopback gateway, SSE usage accounting and engine MTP counters."""
import json
import os
import time
from urllib.request import urlopen, Request

api = "http://127.0.0.1:%d/v1" % int(os.getenv("GATEWAY_PORT", "18898"))
engine = "http://127.0.0.1:%d" % int(os.getenv("ENGINE_PORT", "8000"))
model = "nemochonk-nano"


def accepted():
    with urlopen(engine + "/metrics", timeout=10) as r:
        return sum(float(s.split()[-1]) for s in r.read().decode().splitlines()
                   if s.startswith("vllm:spec_decode_num_accepted_tokens_total{"))


with urlopen(api + "/models", timeout=10) as response:
    assert model in [x["id"] for x in json.load(response)["data"]]
before = accepted()
body = dict(model=model, messages=[
    dict(role="system", content="## T3 Code orchestration\nAnswer directly. No tools needed."),
    dict(role="user", content="Return the integers from 1 through 30 in ascending order as a JSON array.")],
    tools=[dict(type="function", function=dict(name="check", description="Optional external check",
                                              parameters={"type":"object","properties":{}}))],
    reasoning_effort="low", max_tokens=640, stream=True, stream_options={"include_usage":True})
req = Request(api + "/chat/completions", json.dumps(body).encode(), {"Content-Type":"application/json"})
start = time.monotonic()
first = usage = None
text = ""
with urlopen(req, timeout=120) as stream:
    for line in stream:
        if not line.startswith(b"data: {"):
            continue
        frame = json.loads(line[6:])
        if frame.get("usage"):
            usage = frame["usage"]
        for choice in frame["choices"]:
            d = choice["delta"]
            if first is None and any(d.get(k) for k in ("reasoning","reasoning_content","content","tool_calls")):
                first = time.monotonic()
            text += d.get("content") or ""
assert first and usage, "Missing stream data"
print(text)
print(f"First fragment {first-start:.3f}s, output {usage['completion_tokens']} tokens")
assert json.loads(text.strip()) == list(range(1,31)), "Unexpected answer"
for _ in range(12):
    delta = accepted() - before
    if delta > 0:
        break
    time.sleep(1)
print("Accepted draft tokens:", int(delta))
assert delta > 0, "Check MTP flags and vLLM metrics"
