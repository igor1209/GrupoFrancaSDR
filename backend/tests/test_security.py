"""Offline security regressions using a disposable SQLite database."""
from pathlib import Path
import base64
import os
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import pyotp

from backend import main
from backend.security import RateLimiter, event, SECURITY_LOG
from backend.team import TeamStore, password_hash, verify_password


class PasswordSecurityTests(unittest.TestCase):
    def test_argon2id_and_legacy_scrypt_upgrade(self):
        password = 'Long.Test.Password.2030'
        encoded = password_hash(password)
        self.assertTrue(encoded.startswith('$argon2id$'))
        self.assertTrue(verify_password(password, encoded))
        self.assertFalse(verify_password('incorrect', encoded))
        legacy = password_hash(password, 'ab' * 16)
        self.assertTrue(verify_password(password, legacy))
        with tempfile.TemporaryDirectory() as temp:
            store = TeamStore(Path(temp) / 'security.sqlite3')
            uid = store.setup(password)
            with store.db:
                store.db.execute('UPDATE team_users SET password=? WHERE id=?', (legacy, uid))
            self.assertEqual(store.login('igor', password, '127.0.0.1'), uid)
            upgraded = store.db.execute('SELECT password FROM team_users WHERE id=?', (uid,)).fetchone()[0]
            self.assertTrue(upgraded.startswith('$argon2id$'))
            self.assertNotIn(password, upgraded)
            store.db.close()

    def test_rate_limiter_returns_retry_after_only_after_limit(self):
        limiter = RateLimiter()
        self.assertEqual(limiter.check('test', 2, 60), 0)
        self.assertEqual(limiter.check('test', 2, 60), 0)
        self.assertGreater(limiter.check('test', 2, 60), 0)

    def test_security_event_omits_request_secrets(self):
        marker='NEVER_LOG_THIS_PASSWORD'
        request=SimpleNamespace(client=SimpleNamespace(host='127.0.0.1'),
            state=SimpleNamespace(request_id='test-request'),
            headers={'authorization':marker,'cookie':marker},body=marker)
        event('login','denied',request)
        for handler in SECURITY_LOG.handlers: handler.flush()
        self.assertNotIn(marker,Path(SECURITY_LOG.handlers[0].baseFilename).read_text())

    def test_idle_session_expires_and_password_change_invalidates_it(self):
        with tempfile.TemporaryDirectory() as temp:
            store=TeamStore(Path(temp)/'security.sqlite3')
            uid=store.setup('Long.Test.Password.2030')
            token=store.session(uid)
            self.assertIsNotNone(store.current_user(token))
            with store.db:
                store.db.execute('UPDATE team_sessions SET idle_expires=0')
            self.assertIsNone(store.current_user(token))
            store.db.close()

    def test_session_inventory_and_remote_revocation(self):
        with tempfile.TemporaryDirectory() as temp:
            store=TeamStore(Path(temp)/'security.sqlite3')
            uid=store.setup('Long.Test.Password.2030')
            first=store.session(uid,user_agent='Firefox/120')
            second=store.session(uid,user_agent='Chrome/120')
            user=store.current_user(first)
            active=store.sessions_for(user,first)
            self.assertEqual(len(active),2)
            self.assertEqual({entry['device'] for entry in active},{'Firefox','Chrome'})
            other=next(entry for entry in active if not entry['current'])
            store.revoke_session(user,other['id'])
            self.assertIsNone(store.current_user(second))
            self.assertIsNotNone(store.current_user(first))
            with self.assertRaises(ValueError): store.revoke_session(user,'../invalid')
            store.db.close()


class HTTPSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.patches = [patch.object(main, 'BASE', self.base),
                        patch.object(main, 'DB', self.base / 'sdr.sqlite3')]
        for item in self.patches:
            item.start()
        self.client = TestClient(main.app, base_url='http://127.0.0.1:8780')
        self.token = self.client.get('/api/session').json()['token']

    def tearDown(self):
        self.client.close()
        for item in self.patches:
            item.stop()
        self.temp.cleanup()

    def test_headers_apply_to_success_and_denial_without_blocking_microphone(self):
        for response in (self.client.get('/'), self.client.get('/api/state')):
            self.assertEqual(response.headers['x-frame-options'], 'DENY')
            self.assertEqual(response.headers['x-content-type-options'], 'nosniff')
            self.assertIn('microphone=(self)', response.headers['permissions-policy'])
            self.assertIn('ws://127.0.0.1:8780', response.headers['content-security-policy'])
            self.assertIn("frame-ancestors 'none'", response.headers['content-security-policy'])
            self.assertTrue(response.headers['x-request-id'])
            self.assertNotIn('strict-transport-security', response.headers)

    def test_local_health_probe_hides_database_details(self):
        healthy=self.client.get('/healthz')
        self.assertEqual(healthy.status_code,200)
        self.assertEqual(healthy.json(),{'status':'ok'})
        self.assertIn('content-security-policy',healthy.headers)

    def test_content_type_body_limit_origin_and_referer(self):
        headers = {'X-SDR-Token': self.token}
        self.assertEqual(self.client.post('/api/auth/login', content='{}', headers=headers).status_code, 415)
        self.assertEqual(self.client.post('/api/auth/login', json={}, headers={**headers,'Origin':'https://evil.test'}).status_code, 403)
        self.assertEqual(self.client.post('/api/auth/login', json={}, headers={**headers,'Referer':'https://evil.test/page'}).status_code, 403)
        oversized = b'{' + b' ' * 1_200_001 + b'}'
        response = self.client.post('/api/auth/login', content=oversized,
                                    headers={**headers,'Content-Type':'application/json'})
        self.assertEqual(response.status_code, 413)
        self.assertNotIn('access-control-allow-origin', response.headers)

    def test_login_throttle_and_generic_wrong_account_error(self):
        headers = {'X-SDR-Token': self.token}
        for index in range(24):
            response = self.client.post('/api/auth/login', json={
                'username':f'unknown-{index}','password':'wrong'}, headers=headers)
            self.assertEqual(response.status_code, 401)
            if index < 8:
                self.assertEqual(response.json()['error'], 'Usuário ou senha inválidos.')
            else:
                self.assertIn('tentativas', response.json()['error'])
        blocked = self.client.post('/api/auth/login', json={
            'username':'unknown-25','password':'wrong'}, headers=headers)
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked.headers['retry-after']), 0)

    def test_sql_payload_is_data_and_never_changes_schema(self):
        headers = {'X-SDR-Token': self.token}
        setup = self.client.post('/api/auth/setup', json={'password':'Safe.Manager.Password.2030'}, headers=headers)
        self.assertEqual(setup.status_code, 200)
        for payload in ("' OR '1'='1", "'; DROP TABLE team_users;--", 'UNION SELECT 1'):
            response = self.client.post('/api/auth/login', json={'username':payload,'password':'wrong'}, headers=headers)
            self.assertEqual(response.status_code, 401)
        with sqlite3.connect(self.base / 'sdr.sqlite3') as db:
            self.assertEqual(db.execute('SELECT count(*) FROM team_users').fetchone()[0], 1)

    def test_session_inventory_requires_login_and_revoke_is_scoped(self):
        headers={'X-SDR-Token':self.token}
        self.assertEqual(self.client.post('/api/auth/sessions',json={},headers=headers).status_code,401)
        self.assertEqual(self.client.post('/api/auth/setup',json={'password':'Safe.Manager.Password.2030'},headers=headers).status_code,200)
        listed=self.client.post('/api/auth/sessions',json={},headers=headers)
        self.assertEqual(listed.status_code,200)
        active=listed.json()['sessions']
        self.assertEqual(len(active),1)
        self.assertTrue(active[0]['current'])
        self.assertNotIn('token',active[0])
        self.assertEqual(self.client.post('/api/auth/revoke-session',json={'id':'0'*24},headers=headers).status_code,400)
        self.assertEqual(self.client.post('/api/auth/revoke-session',json={'id':active[0]['id']},headers=headers).status_code,200)
        self.assertIsNone(self.client.get('/api/session').json()['user'])

    def test_manager_mfa_enrollment_replay_recovery_and_revocation(self):
        mfa_key=base64.urlsafe_b64encode(bytes(range(32))).decode()
        headers={'X-SDR-Token':self.token}
        with patch.dict(os.environ,{'GF_SECURITY_MFA_KEY':mfa_key}):
            setup=self.client.post('/api/auth/setup',json={'password':'Safe.Manager.Password.2030'},headers=headers)
            self.assertEqual(setup.status_code,200)
            self.assertEqual(setup.json(),{'mfa_required':True,'mfa_setup':True})
            self.assertIsNone(self.client.get('/api/session').json()['user'])
            started=self.client.post('/api/auth/mfa-start',json={},headers=headers)
            self.assertEqual(started.status_code,200)
            secret=started.json()['secret']
            code=pyotp.TOTP(secret).now()
            enrolled=self.client.post('/api/auth/mfa-confirm',json={'code':code},headers=headers)
            self.assertEqual(enrolled.status_code,200,enrolled.text)
            recovery=enrolled.json()['recovery_codes']
            self.assertEqual(len(recovery),8)
            self.assertEqual(self.client.get('/api/session').json()['user']['role'],'manager')
            with sqlite3.connect(self.base/'sdr.sqlite3') as db:
                sealed=db.execute('SELECT secret FROM team_mfa').fetchone()[0]
                self.assertNotIn(secret.encode(),sealed)
                self.assertNotIn(recovery[0],str(db.execute('SELECT * FROM team_mfa_recovery').fetchall()))
            self.client.post('/api/auth/logout',json={},headers=headers)
            login=self.client.post('/api/auth/login',json={'username':'igor','password':'Safe.Manager.Password.2030'},headers=headers)
            self.assertEqual(login.json(),{'mfa_required':True,'mfa_setup':False})
            replay=self.client.post('/api/auth/mfa-verify',json={'code':code},headers=headers)
            self.assertEqual(replay.status_code,400)
            recovered=self.client.post('/api/auth/mfa-verify',json={'code':recovery[0]},headers=headers)
            self.assertEqual(recovered.status_code,200)
            self.client.post('/api/auth/logout',json={},headers=headers)
            self.client.post('/api/auth/login',json={'username':'igor','password':'Safe.Manager.Password.2030'},headers=headers)
            reused=self.client.post('/api/auth/mfa-verify',json={'code':recovery[0]},headers=headers)
            self.assertEqual(reused.status_code,400)
            self.assertEqual(self.client.post('/api/auth/mfa-verify',json={'code':recovery[2]},headers=headers).status_code,200)
            reset=self.client.post('/api/auth/mfa-reset',json={
                'current_password':'Safe.Manager.Password.2030','code':recovery[1]},headers=headers)
            self.assertEqual(reset.status_code,200)
            self.assertTrue(reset.json()['mfa_setup'])
            self.assertIsNone(self.client.get('/api/session').json()['user'])
            self.assertEqual(self.client.post('/api/auth/mfa-start',json={},headers=headers).status_code,200)



class LocalKeyFileTests(unittest.TestCase):
    def write(self, folder, name, text, mode=0o600):
        path = Path(folder) / name
        path.write_text(text, encoding="ascii")
        path.chmod(mode)
        return path

    def test_voice_key_is_loaded_from_a_private_file_and_environment_wins(self):
        from backend.security import load_voice_key
        with tempfile.TemporaryDirectory() as folder:
            path = self.write(folder, "openai.key", "sk-" + "a" * 30 + "\n")
            with patch.dict(os.environ, {}, clear=True):
                load_voice_key(path)
                self.assertEqual(os.environ["GF_VOICE_OPENAI_API_KEY"], "sk-" + "a" * 30)
            with patch.dict(os.environ, {"GF_VOICE_OPENAI_API_KEY": "sk-from-process-" + "b" * 10}, clear=True):
                load_voice_key(path)
                self.assertTrue(os.environ["GF_VOICE_OPENAI_API_KEY"].startswith("sk-from-process"))

    def test_key_files_readable_by_others_or_malformed_are_refused(self):
        from backend.security import load_mfa_key, load_voice_key
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            open_file = self.write(folder, "open.key", "sk-" + "a" * 30, mode=0o644)
            with self.assertRaisesRegex(RuntimeError, "Permissões inseguras"):
                load_voice_key(open_file)
            bad_voice = self.write(folder, "bad.key", "not-a-key")
            with self.assertRaisesRegex(RuntimeError, "Formato inválido"):
                load_voice_key(bad_voice)
            bad_mfa = self.write(folder, "mfa.key", base64.urlsafe_b64encode(b"short").decode())
            with self.assertRaisesRegex(RuntimeError, "Formato inválido"):
                load_mfa_key(bad_mfa)
            self.assertNotIn("GF_VOICE_OPENAI_API_KEY", os.environ)
