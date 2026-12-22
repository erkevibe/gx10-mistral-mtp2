"""Offline checks for the public gateway, with a loopback substitute for vLLM."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gateway
from ws4 import guard, pack


def history(calls, user="Check files"):
    messages = [
        dict(role="system", content="## T3 Code orchestration"),
        dict(role="user", content=user),
    ]
    for idx, (path, result) in enumerate(calls):
        fn = dict(name="read", arguments=json.dumps({"path": path}))
        call = dict(id=str(idx), type="function", function=fn)
        messages.append(dict(role="assistant", tool_calls=[call]))
        messages.append(dict(role="tool", tool_call_id=str(idx), content=result))
    return dict(model=gateway.MODEL, messages=messages,
                tools=[dict(type="function", function=dict(name="read"))])


class TestGuard(unittest.TestCase):
    def test_cycles(self):
        for size in range(1, 7):
            block = [(str(i), str(i)) for i in range(size)]
            self.assertEqual(guard.detect(history(block * 2)), 0)
            self.assertEqual(guard.detect(history(block * 3)), size)
            self.assertEqual(guard.detect(history(block * 3, "#allow-repeat")), 0)
            split = history(block * 3)
            split["messages"].insert(-2, dict(role="user", content="check again"))
            self.assertEqual(guard.detect(split), 0)

    def test_progress(self):
        for calls in [[("a", str(i)) for i in range(10)], [(str(i), "x") for i in range(10)]]:
            self.assertEqual(guard.detect(history(calls), rounds=2), 0)
        msg = history([("a", "b")] * 3)
        msg["messages"][-1]["tool_call_id"] = "unknown"
        self.assertEqual(guard.detect(msg), 0)

    def test_warning(self):
        repeated = [("a", "same")] * 2
        body, _ = gateway.policy(history(repeated))
        self.assertIn("Loop warning", body["messages"][0]["content"])
        self.assertEqual(body["thinking_token_budget"], 256)
        disabled, _ = gateway.policy(history(repeated, "#allow-repeat"))
        self.assertNotIn("Loop warning", disabled["messages"][0]["content"])
        self.assertEqual(disabled["thinking_token_budget"], 192)

    def test_pack(self):
        rows = [f"{i}: sensor reading {i % 7} stable" for i in range(800)]
        self.assertEqual(pack.decode(pack.encode(rows, pack.template(rows[0]))), rows)
        rows[408] = "408: special event"
        text = "\n".join(rows)
        def result(path, user):
            body, _ = gateway.policy(history([(path, text)], user))
            return body["messages"][-1]["content"]
        packed = result("log.txt", "Read log")
        self.assertIn(rows[408], packed)
        self.assertLess(len(packed), len(text) // 2)
        self.assertEqual(result("log.txt", "#full"), text)
        self.assertEqual(result("/work/AGENTS.md", "Read instructions"), text)

    def test_controls(self):
        self.assertEqual(guard.detect(history([("same", "data")] * 3, "#full")), 1)
        msg = history([("same", "data")] * 3)
        msg["messages"][0]["content"] = "Other client"
        self.assertEqual(guard.detect(msg), 0)
        msg = history([("a", "b")])
        msg["thinking_token_budget"] = 80
        self.assertEqual(gateway.policy(msg)[0]["thinking_token_budget"], 80)


class TestGateway(unittest.IsolatedAsyncioTestCase):
    async def test_no_upstream_on_stop(self):
        seen = []
        async def fake(request):
            seen.append(await request.json())
            return web.json_response({"accepted": True})

        mock = web.Application()
        mock.router.add_post("/v1/chat/completions", fake)
        async with TestServer(mock) as upstream, TestClient(TestServer(gateway.application())) as client:
            url = "/v1/chat/completions"
            with patch.object(gateway, "ENDPOINT", str(upstream.make_url(url))):
                for stream in (False, True):
                    msg = history([("a", "one"), ("b", "two")] * 3)
                    msg["stream"] = stream
                    response = await client.post(url, json=msg)
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers["X-T3-Loop-Period"], "2")
                    if stream:
                        data = await response.text()
                        self.assertTrue(data.endswith("data: [DONE]\n\n"))
                        item = json.loads(data.splitlines()[0][6:])["choices"][0]["delta"]
                    else:
                        item = (await response.json())["choices"][0]["message"]
                    self.assertIn("Защита T3", item["content"])
                    self.assertNotIn("tool_calls", item)
                self.assertFalse(seen)
                response = await client.post(url, json=history([("a", "ok")]))
                self.assertTrue((await response.json())["accepted"])
                self.assertEqual(seen[0]["thinking_token_budget"], 192)


if __name__ == "__main__":
    unittest.main()
