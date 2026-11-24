"""Offline installer/configuration regressions, with isolated files and provider doubles."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch, Mock
from urllib.error import HTTPError

import atualizar_instalacao as installer
import configuracao_local as local
from diagnosticar_voz import diagnose


class InstallationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.project, self.bundle, self.data = (base / p for p in ("installation", "bundle", "data"))
        for p in (self.project, self.bundle / "payload", self.data): p.mkdir(parents=True)
        for name, text in (("backend/main.py", "old"), ("requirements.txt", ""), ("frontend/package.json", "{}")):
            p = self.project / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        interpreter = self.project / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text("test double")
        with closing(sqlite3.connect(self.data / "sdr.sqlite3")) as connection, connection:
            connection.execute("CREATE TABLE preserved (value TEXT)")
            connection.execute("INSERT INTO preserved VALUES ('existing-user')")
        (self.data / "private").mkdir()
        (self.data / "private/google.key").write_bytes(b"offline-key-fixture")
        (self.data / "whatsapp_sessions").mkdir()
        (self.data / "whatsapp_sessions/session").write_bytes(b"offline-session-fixture")
        entries = []
        for name, text in (("backend/main.py", "new"), ("requirements.txt", "")):
            target = self.bundle / "payload" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            entries.append({"path": name, "sha256": installer.sha(target),
                            "accepted_before": [installer.sha(self.project / name)]})
        (self.bundle / "MANIFESTO_INCREMENTAL.json").write_text(json.dumps({"files": entries}))

    def run_update(self, apply=False, runner=None):
        return installer.update(self.bundle, self.project, self.data, apply, stopped_check=lambda: None,
                                runner=runner or Mock())

    def test_preview_does_not_replace_files_and_rejects_unknown_local_edits(self):
        self.assertEqual(self.run_update()["mode"], "check_only")
        self.assertEqual((self.project / "backend/main.py").read_text(), "old")
        (self.project / "backend/main.py").write_text("user-local-change")
        with self.assertRaisesRegex(ValueError, "Alteração local"):
            self.run_update(True)
        self.assertFalse((self.data / "backups_atualizacao_voz").exists())

    def test_apply_backs_up_files_and_db_preserving_key_users_and_sessions(self):
        runner = Mock()
        result = self.run_update(True, runner)
        backup = Path(result["backup"])
        self.assertEqual(result["mode"], "applied")
        self.assertEqual((backup / "arquivos/backend/main.py").read_text(), "old")
        self.assertEqual((self.project / "backend/main.py").read_text(), "new")
        for db in (self.data / "sdr.sqlite3", backup / "sdr_antes.sqlite3"):
            with closing(sqlite3.connect(db)) as connection, connection:
                self.assertEqual(connection.execute("SELECT value FROM preserved").fetchone()[0], "existing-user")
        self.assertEqual((backup / "google.key").read_bytes(), (self.data / "private/google.key").read_bytes())
        self.assertEqual((self.data / "whatsapp_sessions/session").read_bytes(), b"offline-session-fixture")
        self.assertEqual(runner.call_count, 2)
        self.assertIn("r.startup()", runner.call_args_list[1].args[0][-1])

    def test_dependency_failure_keeps_backup_and_never_reports_success(self):
        with self.assertRaisesRegex(RuntimeError, "NÃO concluída"):
            self.run_update(True, Mock(side_effect=RuntimeError("offline pip failure")))
        self.assertEqual((self.project / "backend/main.py").read_text(), "old")
        self.assertTrue(list((self.data / "backups_atualizacao_voz").glob("*/sdr_antes.sqlite3")))

    def test_payload_tampering_private_paths_and_traversal_are_rejected(self):
        (self.bundle / "payload/backend/main.py").write_text("tampered")
        with self.assertRaisesRegex(ValueError, "Payload"):
            self.run_update(True)
        for path in ("../outside", "private/google.key", ".env", "a.db", "C:/escape", "../x.py"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                installer.safe_path(self.project, path)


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
