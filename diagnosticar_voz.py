"""Read-only diagnostics. External checks require --online; never create calls/events."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
from urllib.error import HTTPError
from urllib.request import urlopen

from configuracao_local import load_local_settings


def diagnose(env, online=False):
    from backend.voice.config import config_errors, settings
    from backend.voice.policy import Policy
    result = {"mode": "read_only", "calls_created": 0, "messages_sent": 0, "events_created": 0,
              "configuration_errors": config_errors(env), "online_requested": online,
              "voice_calendar_actions": "disabled", "voice_callbacks": "disabled"}
    base = Path(env.get("GF_SDR_DATA_DIR", ""))
    db = base / "sdr.sqlite3"
    result["database_exists"] = bool(env.get("GF_SDR_DATA_DIR") and db.is_file())
    result["frontend_built"] = (Path(__file__).parent / "frontend/dist/index.html").is_file()
    if result["database_exists"]:
        try:
            with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as connection:
                result["database_check"] = connection.execute("PRAGMA quick_check").fetchone()[0] == "ok"
                result["voice_migration_present"] = bool(connection.execute("SELECT 1 FROM sqlite_master WHERE name='voice_migrations'").fetchone())
        except sqlite3.Error:
            result["database_check"] = False
    if not online:
        result["connectivity"] = "not_checked_use_online_explicitly"
        return result
    if result["configuration_errors"]:
        result["connectivity"] = "blocked_incomplete_configuration"
        return result
    from backend.voice.providers import TwilioPhone, check_realtime_capacity
    from backend.voice.config import AgentVersion
    try:
        client = TwilioPhone(env).client
        account = client.api.accounts(env["GF_VOICE_TWILIO_ACCOUNT_SID"]).fetch()
        result["twilio_account_active"] = account.status == "active"
        numbers = client.incoming_phone_numbers.list(phone_number=env["GF_VOICE_FROM"], limit=1)
        verified = numbers or client.outgoing_caller_ids.list(phone_number=env["GF_VOICE_FROM"], limit=1)
        result["twilio_origin_found"] = bool(verified)
    except Exception:
        result["twilio"] = "authentication_or_network_check_failed"
    try:
        cfg = settings(env)
        check_realtime_capacity({**cfg, "policy": json.dumps(Policy().model_dump())}, AgentVersion().model_dump(), env)
        result["realtime_session"] = "acknowledged_no_response_requested"
    except Exception:
        result["realtime_session"] = "authentication_model_or_network_check_failed"
    try:
        with urlopen(settings(env)["public_url"] + "/twilio/status/diagnostico", timeout=8) as response:
            result["public_https_status"] = response.status
    except HTTPError as error:
        result["public_https_status"] = error.code
    except Exception:
        result["public_https_status"] = "tls_dns_or_network_check_failed"
    result["limitations"] = "GET HTTPS não valida assinatura, handshake WSS, áudio, cobertura, custo ou chamada real. 405 sugere rota POST disponível, não prova integração completa."
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="Consultar serviços externos sem criar chamadas; requer ação explícita do operador.")
    args = parser.parse_args()
    try:
        load_local_settings()
        report = diagnose(dict(os.environ), args.online)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        failed = report["configuration_errors"] or not report["database_exists"] or report.get("database_check") is not True or not report["frontend_built"]
        if args.online:
            failed = failed or report.get("twilio_account_active") is not True or report.get("twilio_origin_found") is not True or report.get("realtime_session") != "acknowledged_no_response_requested" or report.get("public_https_status") != 405
        raise SystemExit(1 if failed else 0)
    except (ValueError, OSError):
        print("Diagnóstico não concluído. Confira a configuração local; detalhes sensíveis não serão exibidos.")
        raise SystemExit(1)
