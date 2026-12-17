"""The gateway's optional Mac mini lane (front door on #0): own upstream, own key. No network."""

import unittest
from unittest import mock

from fastapi.testclient import TestClient

from gateway import lanes as gateway_lanes
from gateway import main as gateway_main
from gateway.config import settings

BRIDGE_KEY = "gateway-bridge-key"
RIG1_KEY = "rig1-key"
RIG2_KEY = "rig2-key"
MM_KEY = "macmini-key"
RIG2_URL = "http://rig2.test:9000"
MM_URL = "http://macmini0.test:9000"
RIG2_MODEL = "qwen3.6:35b-a3b"
MM_MODEL = "qwen3.5:4b"


def macmini_settings(**extra):
    values = dict(
        GATEWAY_INBOUND_API_KEY=BRIDGE_KEY,
        RIG1_UPSTREAM_API_KEY=RIG1_KEY,
        RIG2_MODEL_ALIAS=RIG2_MODEL,
        RIG2_UPSTREAM_URL=RIG2_URL,
        RIG2_UPSTREAM_API_KEY=RIG2_KEY,
        MACMINI_MODEL_ALIAS=MM_MODEL,
        MACMINI_UPSTREAM_URL=MM_URL,
        MACMINI_UPSTREAM_API_KEY=MM_KEY,
        MACMINI_INFLIGHT=30,
    )
    return mock.patch.multiple(settings, **(values | extra))


class MacminiLaneTests(unittest.TestCase):
    def test_no_macmini_lane_by_default(self):
        with mock.patch.object(settings, "MACMINI_MODEL_ALIAS", ""):
            self.assertNotIn(MM_MODEL, gateway_lanes._lanes())

    def test_lane_has_its_own_upstream_key_and_inflight(self):
        with macmini_settings():
            lane = gateway_lanes._lanes()[MM_MODEL]
        self.assertEqual((lane.upstream_url, lane.upstream_key, lane.inflight_limit), (MM_URL, MM_KEY, 30))

    def test_key_must_be_set_and_distinct(self):
        with macmini_settings(MACMINI_UPSTREAM_API_KEY=""):
            with self.assertRaisesRegex(RuntimeError, "MACMINI_UPSTREAM_API_KEY"):
                settings.validate_credentials()
        with macmini_settings(MACMINI_UPSTREAM_API_KEY=RIG2_KEY):
            with self.assertRaisesRegex(RuntimeError, "separate credential"):
                settings.validate_credentials()
        with macmini_settings():
            settings.validate_credentials()


class MacminiRoutingTests(unittest.TestCase):
    def setUp(self):
        patcher = macmini_settings()
        patcher.start()
        self.addCleanup(patcher.stop)
        lanes_patch = mock.patch.dict(gateway_main.lanes, gateway_lanes._lanes(), clear=True)
        lanes_patch.start()
        self.addCleanup(lanes_patch.stop)
        self.client = TestClient(gateway_main.app)
        self.auth = {"Authorization": f"Bearer {BRIDGE_KEY}"}

    def test_chat_goes_to_the_front_door_with_its_key(self):
        calls = []

        async def fake_blocking(path, body, api_key, base_url=None):
            calls.append((api_key, base_url))
            return 200, {"ok": True}

        with mock.patch.object(gateway_main, "proxy_blocking", fake_blocking):
            resp = self.client.post("/v1/chat/completions", json={"model": MM_MODEL}, headers=self.auth)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(calls, [(MM_KEY, MM_URL)])

    def _models(self, mm_result):
        async def fake_get(path, api_key, base_url=None):
            if base_url == MM_URL:
                self.assertEqual(api_key, MM_KEY)
                if isinstance(mm_result, Exception):
                    raise mm_result
                return mm_result
            if base_url == RIG2_URL:
                return 200, {"data": [{"id": RIG2_MODEL}]}
            return 200, {"object": "list", "data": [{"id": "inkling2-mini:26b"}]}

        with mock.patch.object(gateway_main, "proxy_get", fake_get):
            resp = self.client.get("/v1/models", headers=self.auth)
        self.assertEqual(resp.status_code, 200)
        return [m["id"] for m in resp.json()["data"]]

    def test_models_lists_the_mac_minis_after_the_rigs(self):
        ids = self._models((200, {"data": [{"id": MM_MODEL}]}))
        self.assertEqual(ids, ["inkling2-mini:26b", RIG2_MODEL, MM_MODEL])

    def test_models_survives_the_mac_minis_down(self):
        self.assertEqual(self._models(OSError("down")), ["inkling2-mini:26b", RIG2_MODEL])


if __name__ == "__main__":
    unittest.main()
