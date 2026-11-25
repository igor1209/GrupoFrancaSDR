"""Offline installer/configuration regressions, with isolated files and provider doubles."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import configuracao_local as local
from diagnosticar_voz import diagnose


class LocalConfigurationTests(unittest.TestCase):
    def test_explicit_environment_keeps_precedence_over_protected_settings(self):
        with patch.object(local.os, "name", "nt"), patch.object(local, "read_settings", return_value={
                "GF_VOICE_OPENAI_API_KEY": "offline-stored-secret", "GF_VOICE_VOICE": "marin"}), patch.dict(os.environ, {"GF_VOICE_OPENAI_API_KEY": "offline-process-secret"}, clear=True):
            local.load_local_settings()
            self.assertEqual(os.environ["GF_VOICE_OPENAI_API_KEY"], "offline-process-secret")
            self.assertEqual(os.environ["GF_VOICE_VOICE"], "marin")

    def test_protected_file_cannot_inject_arbitrary_environment_variables(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config.dpapi"
            path.write_bytes(b"encrypted-fixture")
            with patch.object(local, "settings_path", return_value=path), patch.object(local, "protect", return_value=b'{"PATH":"bad"}'):
                with self.assertRaisesRegex(ValueError, "Não foi possível ler"):
                    local.read_settings()

    def test_offline_diagnostic_makes_no_network_and_hides_secret_values(self):
        secret = "offline-only-secret-never-print"
        with patch("backend.voice.providers.TwilioPhone") as phone, patch("backend.voice.providers.check_realtime_capacity") as realtime:
            report = diagnose({"GF_VOICE_OPENAI_API_KEY": secret}, False)
            phone.assert_not_called()
            realtime.assert_not_called()
        self.assertEqual(report["calls_created"], 0)
        self.assertNotIn(secret, json.dumps(report))

    def test_online_diagnostic_uses_only_read_requests_and_session_probe(self):
        env = {"GF_VOICE_TWILIO_ACCOUNT_SID": "AC" + "1" * 32, "GF_VOICE_TWILIO_AUTH_TOKEN": "offline-token",
               "GF_VOICE_OPENAI_API_KEY": "offline-key", "GF_VOICE_FROM": "+551130001000", "GF_VOICE_PUBLIC_URL": "https://voice.example.test"}
        with patch("backend.voice.providers.TwilioPhone") as phone, patch("backend.voice.providers.check_realtime_capacity") as realtime, patch("diagnosticar_voz.urlopen", side_effect=HTTPError(env["GF_VOICE_PUBLIC_URL"], 405, "Method", {}, None)):
            client = phone.return_value.client
            client.api.accounts.return_value.fetch.return_value.status = "active"
            client.incoming_phone_numbers.list.return_value = [object()]
            report = diagnose(env, True)
            self.assertTrue(report["twilio_origin_found"])
            self.assertEqual(report["public_https_status"], 405)
            realtime.assert_called_once()
            client.calls.create.assert_not_called()
        self.assertEqual(report["events_created"], 0)
        self.assertNotIn("offline-token", json.dumps(report))
