import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hmip_adapter import HMIPAdapter, HMIPConfig, HMIPError


class Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class HMIPAdapterTests(unittest.TestCase):
    def setUp(self):
        self.config = HMIPConfig(base_url="http://127.0.0.1:20128")
        os.environ["HERMES_PROVIDER_OMNI_CFB12585_API_KEY"] = "test-only-key"

    def tearDown(self):
        os.environ.pop("HERMES_PROVIDER_OMNI_CFB12585_API_KEY", None)

    def test_health_requires_ok(self):
        adapter = HMIPAdapter(self.config, opener=lambda *args, **kwargs: Response({"status": "ok"}))
        self.assertEqual(adapter.health()["status"], "ok")

    def test_chat_rejects_model_outside_allowlist(self):
        adapter = HMIPAdapter(self.config, opener=lambda *args, **kwargs: Response({}))
        with self.assertRaises(HMIPError):
            adapter.chat([{"role": "user", "content": "test"}], model="paid-model")

    def test_chat_posts_allowed_model(self):
        captured = {}

        def opener(request, **kwargs):
            captured["url"] = request.full_url
            captured["body"] = json.loads(request.data.decode("utf-8"))
            return Response({"choices": []})

        adapter = HMIPAdapter(self.config, opener=opener)
        result = adapter.chat([{"role": "user", "content": "test"}], model="HMIP-FREE-QUALITY")
        self.assertIn("choices", result)
        self.assertEqual(captured["body"]["model"], "HMIP-FREE-QUALITY")
        self.assertNotIn("test-only-key", json.dumps(captured))

    def test_kg_search_requires_existing_paths(self):
        adapter = HMIPAdapter(HMIPConfig(python=r"C:\missing\python.exe", kg_script=r"C:\missing\kg.py"))
        with self.assertRaises(HMIPError):
            adapter.kg_search("BACnet")

    def test_dispatch_rejects_disallowed_profile(self):
        adapter = HMIPAdapter(self.config)
        with self.assertRaises(HMIPError):
            adapter.dispatch("maestro", "test")


if __name__ == "__main__":
    unittest.main()
