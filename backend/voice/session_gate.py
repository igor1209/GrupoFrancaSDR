"""Who may start a browser voice session, and safe error reporting for it.

The gate is read-only against the production database: it never instantiates TeamStore
or migrates anything.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time

from .. import mfa
from .config import environment

ORIGINS = {"http://127.0.0.1:8780", "http://localhost:8780",
           "http://127.0.0.1:5173", "http://localhost:5173"}


def safe_diagnostic(error):
    """Return a short local diagnostic with credential-like values removed."""
    message = str(error or "Unknown error").replace("\r", " ").replace("\n", " ")
    if "invalid_api_key" in message.lower():
        return ("A OpenAI recusou a chave da API (invalid_api_key). "
                "Configure uma chave da API OpenAI válida no servidor e reinicie o processo local.")
    env = environment()
    secret = env.get("GF_VOICE_OPENAI_API_KEY", "")
    if secret:
        message = message.replace(secret, "[redigido]")
    message = re.sub(r"(?i)\bBearer\s+[^\s,;]+", "Bearer [redigido]", message)
    message = re.sub(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{12,}\b", "[chave redigida]", message)
    message = " ".join(message.split())[:400]
    return f"{type(error).__name__}: {message}"


def snapshot(path, cookie, enforce_idle=True):
    # Read-only connection: never instantiate TeamStore or migrate the production DB.
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=.2)) as db:
        db.row_factory = sqlite3.Row
        user = db.execute("""SELECT u.*,s.mfa_verified FROM team_sessions s JOIN team_users u ON u.id=s.user_id
            WHERE s.token=? AND s.expires>? AND (s.idle_expires>? OR ?=0) AND u.active=1""",
            (hashlib.sha256(cookie.encode()).hexdigest(), time.time(), time.time(), int(enforce_idle))).fetchone()
        if not user or user["must_change"] or (user["role"] != "manager" and
                                               "voice" not in json.loads(user["permissions"])):
            raise ValueError("Entre com uma conta autorizada para voz.")
        if user["role"] == "manager" and mfa.enabled() and not user["mfa_verified"]:
            raise ValueError("Conclua a autenticação adicional antes do teste de voz.")
        control = db.execute("SELECT * FROM voice_control WHERE id=1").fetchone()
        if not control or control["enabled"] or db.execute(
                "SELECT 1 FROM voice_campaigns WHERE status='active'").fetchone() or db.execute(
                "SELECT 1 FROM voice_calls WHERE active=1").fetchone():
            raise ValueError("Mantenha a operação e todas as campanhas pausadas, sem ligações ativas.")
        row = db.execute("SELECT * FROM voice_versions WHERE id=? AND approved_by IS NOT NULL",
                         (control["version_id"],)).fetchone()
        if not row or not row["approved_by"]:
            raise ValueError("O gerente precisa aprovar o roteiro e a base antes do teste.")
        return {"id": user["id"], "version_id": row["id"], "content": json.loads(row["payload"])}
