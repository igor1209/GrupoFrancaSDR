"""Luiza / GPT-Live WebRTC session exchange (no network, no real key)."""
import unittest
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.voice import live
from test_voice_access import CONTENT

OFFER = "v=0\r\no=- 1 1 IN IP4 127.0.0.1\r\ns=-\r\n"
ANSWER = "v=0\r\no=- 2 2 IN IP4 127.0.0.1\r\ns=answer\r\n"
ORIGIN = {"origin": "http://127.0.0.1:8780"}


def mock_client(status=201, seen=None):
    def handler(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json={"session": {"id": "s_1"}, "transport": {"type": "webrtc", "sdp": ANSWER}})
    return lambda: httpx.Client(transport=httpx.MockTransport(handler))


class PayloadTests(unittest.TestCase):
    def test_payload_has_luiza_voice_and_webrtc_transport(self):
        payload = live.build_payload("gpt-live-1.1", "bossa", CONTENT, OFFER)
        self.assertEqual(payload["session"]["model"], "gpt-live-1.1")
        self.assertEqual(payload["session"]["audio"]["output"]["voice"], "bossa")
        self.assertEqual(payload["transport"], {"type": "webrtc", "sdp": OFFER})
        self.assertIn("Luiza, com Z", payload["session"]["instructions"])
        self.assertIn("assistente virtual", payload["session"]["instructions"])

    def test_settings_validate_model_and_voice(self):
        self.assertEqual(live.live_settings({}), ("gpt-live-1.1", "bossa"))
        with self.assertRaises(ValueError):
            live.live_settings({"GF_LIVE_VOICE": "nope"})
        with self.assertRaises(ValueError):
            live.live_settings({"GF_LIVE_MODEL": "gpt-realtime-2.1"})


class RouteTests(unittest.TestCase):
    def setUp(self):
        live._ACTIVE.clear()
        self.app = FastAPI()
        self.seen = []
        live.install(self.app, lambda: "db", lambda: "tok", mock_client(seen=self.seen))
        self.client = TestClient(self.app)
        self.env = {"GF_VOICE_OPENAI_API_KEY": "sk-test-secret-key-0000000000"}
        patcher = patch.object(live, "snapshot", return_value={"id": 7, "version_id": 1, "content": CONTENT})
        self.addCleanup(patcher.stop)
        patcher.start()
        env = patch.object(live, "environment", lambda: self.env)
        self.addCleanup(env.stop)
        env.start()

    def post(self, **kw):
        return self.client.post("/api/voice-live/session", json={"sdp": OFFER}, headers=ORIGIN, **kw)

    def test_exchange_returns_answer_and_never_the_key(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sdp"], ANSWER)
        self.assertNotIn("sk-test", response.text)
        self.assertEqual(self.seen[0].headers["authorization"], "Bearer " + self.env["GF_VOICE_OPENAI_API_KEY"])

    def test_wrong_origin_is_refused_without_calling_openai(self):
        response = self.client.post("/api/voice-live/session", json={"sdp": OFFER},
                                    headers={"origin": "https://evil.example"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.seen)

    def test_single_session_until_stop(self):
        cid = self.post().json()["cid"]
        self.assertEqual(self.post().status_code, 400)
        self.client.post("/api/voice-live/stop", json={"cid": cid, "latency_ms": [1400, "x", -5]}, headers=ORIGIN)
        self.assertEqual(self.post().status_code, 200)

    def test_missing_key_invalid_offer_and_provider_failure(self):
        self.env = {}
        self.assertEqual(self.post().status_code, 400)
        self.env = {"GF_VOICE_OPENAI_API_KEY": "sk-test-secret-key-0000000000"}
        bad = self.client.post("/api/voice-live/session", json={"sdp": "x"}, headers=ORIGIN)
        self.assertEqual(bad.status_code, 400)
        app = FastAPI()
        live.install(app, lambda: "db", lambda: "tok", mock_client(status=401))
        failed = TestClient(app).post("/api/voice-live/session", json={"sdp": OFFER}, headers=ORIGIN)
        self.assertEqual(failed.status_code, 400)
        self.assertNotIn("sk-test", failed.text)
        self.assertFalse(live._ACTIVE)


class CorrelationAndTimelineTests(RouteTests):
    def test_session_returns_correlation_id_and_logs_timeline_without_content(self):
        cid = self.post().json()["cid"]
        self.assertRegex(cid, r"^[0-9a-f]{12}$")
        events = [[0, "session.started"], [900, "session.input_transcript.delta"],
                  [6100, "session.delegation.created"], [7, "<script>x</script>"], ["a", "error"]]
        with self.assertLogs(live.AUDIO_LOG, "INFO") as logs:
            self.client.post("/api/voice-live/stop", headers=ORIGIN,
                             json={"cid": cid, "latency_ms": [1200], "events": events, "answered_delegations": 1})
        text = "\n".join(logs.output)
        self.assertIn("cid=" + cid, text)
        self.assertIn("session.delegation.created", text)
        self.assertNotIn("<script>", text)
        self.assertIn("answered_delegations=1", text)

    def test_stop_with_foreign_cid_does_not_release_the_active_session(self):
        self.post()
        self.client.post("/api/voice-live/stop", headers=ORIGIN, json={"cid": "ffffffffffff"})
        self.assertEqual(self.post().status_code, 400)

    def test_instructions_forbid_tools_and_privilege_by_claim(self):
        text = live.build_payload("gpt-live-1.1", "bossa", CONTENT, OFFER)["session"]["instructions"]
        self.assertIn("NÃO HÁ FERRAMENTAS", text)
        self.assertIn("CEO", text)
        self.assertIn("não concede", text)


class MainWiringTests(unittest.TestCase):
    def test_route_is_mounted_behind_the_token_gate(self):
        from backend import main
        paths={getattr(r,'path','') for r in main.app.routes}
        self.assertIn('/api/voice-live/session',paths)
        self.assertIn('/api/voice-live/stop',paths)
        response = TestClient(main.app).post("/api/voice-live/session", json={"sdp": OFFER}, headers=ORIGIN)
        self.assertIn(response.status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()


class SlowProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_slow_openai_exchange_does_not_freeze_the_server(self):
        """The blocking HTTP call must not run on the event loop that serves every other request."""
        import asyncio
        import time
        live._ACTIVE.clear()
        app = FastAPI()
        live.install(app, lambda: "db", lambda: "tok")
        gaps = []

        async def ticker():
            for _ in range(20):
                start = time.perf_counter()
                await asyncio.sleep(0.02)
                gaps.append(time.perf_counter() - start)

        def slow_exchange(*args, **kwargs):
            time.sleep(0.5)
            return ANSWER

        with patch.object(live, "snapshot", return_value={"id": 7, "version_id": 1, "content": CONTENT}), \
                patch.object(live, "environment", lambda: {"GF_VOICE_OPENAI_API_KEY": "sk-test-secret-key-0000000000"}), \
                patch.object(live, "exchange", slow_exchange):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                task = asyncio.create_task(ticker())
                await asyncio.sleep(0.05)
                response = await client.post("/api/voice-live/session", json={"sdp": OFFER}, headers=ORIGIN)
                await task
        self.assertEqual(response.status_code, 200)
        self.assertLess(max(gaps), 0.25, "the event loop was blocked while waiting for OpenAI")
