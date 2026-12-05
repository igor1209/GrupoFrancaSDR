"""Ferramentas locais do projeto (Linux). Uso: python ferramentas.py <comando> [opções]

  chave        salva a chave OpenAI da voz em private/openai.key (entrada oculta)
  config       mostra só a PRESENÇA das variáveis de voz do servidor (--pid, --current)
  diagnostico  diagnóstico somente leitura; --online consulta serviços externos sem criar chamadas
  banco        verifica a consistência do banco sem alterar dados
  microfone    sonda local de microfone em http://127.0.0.1:8791 (não grava áudio)
  testes       testes do backend com conexões externas proibidas

Os módulos de `backend` são importados dentro de cada comando: `testes` precisa definir as
variáveis de log antes de qualquer importação.
"""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


# --- chave -----------------------------------------------------------------------------------
def chave(args):
    import getpass
    from backend.security import PRIVATE_DIR, load_voice_key, valid_voice_key
    if not sys.stdin.isatty():
        raise SystemExit("Abra um terminal interativo local.")
    value = getpass.getpass("Cole a chave OpenAI (entrada oculta): ").strip()
    if not valid_voice_key(value):
        raise SystemExit("Chave inválida ou vazia; nada foi salvo.")
    PRIVATE_DIR.mkdir(mode=0o700, exist_ok=True)
    PRIVATE_DIR.chmod(0o700)
    target = PRIVATE_DIR / "openai.key"
    if target.is_symlink():
        raise SystemExit("Arquivo de chave inseguro; nada foi salvo.")
    temporary = PRIVATE_DIR / (".openai.key." + str(os.getpid()))
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(value + "\n")
        temporary.replace(target)
        target.chmod(0o600)
    finally:
        temporary.unlink(missing_ok=True)
    # Verify permissions and format without showing the value.
    original = os.environ.pop("GF_VOICE_OPENAI_API_KEY", None)
    try:
        load_voice_key(target)
        print("Chave de voz local: configurada. Reinicie o servidor.")
    finally:
        os.environ.pop("GF_VOICE_OPENAI_API_KEY", None)
        if original is not None:
            os.environ["GF_VOICE_OPENAI_API_KEY"] = original


# --- config ----------------------------------------------------------------------------------
def process_environment(pid):
    raw = (Path("/proc") / str(pid) / "environ").read_bytes()
    return {name.decode("ascii", "ignore"): value.decode("utf-8", "ignore")
            for field in raw.split(b"\0") if b"=" in field
            for name, value in [field.split(b"=", 1)]}


def server_pid(port=8780):
    try:
        result = subprocess.run(["ss", "-ltnp", f"sport = :{port}"],
                                capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        raise SystemExit("Não foi possível consultar a porta local do servidor.") from None
    match = re.search(r"\bpid=(\d+)\b", result.stdout)
    if not match:
        raise SystemExit(f"Nenhum processo acessível escuta na porta {port}. Inicie o servidor local primeiro.")
    return int(match.group(1))


def config(args):
    from backend.voice.config import configuration_status
    try:
        env = os.environ if args.current else process_environment(args.pid if args.pid is not None else server_pid())
    except FileNotFoundError:
        raise SystemExit("O PID informado não está em execução. Execute sem --pid para localizar a porta 8780.") from None
    except (PermissionError, ValueError, OSError):
        raise SystemExit("Não foi possível ler o ambiente do servidor local.") from None
    for name, status in configuration_status(env).items():
        print(f"{name}: {status}")


# --- diagnostico -----------------------------------------------------------------------------
def diagnose(env, online=False):
    from backend.voice.config import config_errors, settings
    from backend.voice.policy import Policy
    result = {"mode": "read_only", "calls_created": 0, "messages_sent": 0, "events_created": 0,
              "configuration_errors": config_errors(env), "online_requested": online,
              "voice_calendar_actions": "disabled", "voice_callbacks": "disabled"}
    db = Path(env.get("GF_SDR_DATA_DIR", "")) / "sdr.sqlite3"
    result["database_exists"] = bool(env.get("GF_SDR_DATA_DIR") and db.is_file())
    result["frontend_built"] = (ROOT / "frontend/dist/index.html").is_file()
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


def diagnostico(args):
    try:
        report = diagnose(dict(os.environ), args.online)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        failed = report["configuration_errors"] or not report["database_exists"] or report.get("database_check") is not True or not report["frontend_built"]
        if args.online:
            failed = failed or report.get("twilio_account_active") is not True or report.get("twilio_origin_found") is not True or report.get("realtime_session") != "acknowledged_no_response_requested" or report.get("public_https_status") != 405
        raise SystemExit(1 if failed else 0)
    except (ValueError, OSError):
        print("Diagnóstico não concluído. Confira a configuração local; detalhes sensíveis não serão exibidos.")
        raise SystemExit(1)


# --- banco -----------------------------------------------------------------------------------
STAGES = {"new", "contacted", "qualified", "meeting", "proposal", "won", "lost"}


def verify(path):
    from backend.team import PERMISSIONS
    checks = []

    def add(name, ok, detail="", warning=False):
        checks.append({"check": name, "status": "ok" if ok else ("warning" if warning else "failed"), "detail": detail})
    if not path.is_file():
        add("Banco existente", False, "Inicie a plataforma com a pasta de dados correta antes de verificar.")
        return checks
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("BEGIN")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        expected = {"team_users", "team_assignments", "team_stages", "leads", "meetings", "gf_calendar", "wa_connections"}
        missing = expected - tables
        add("Estrutura da plataforma", not missing, "Tabelas ausentes: " + ", ".join(sorted(missing)) if missing else "")
        if missing:
            return checks
        add("Integridade SQLite", all(r[0] == "ok" for r in db.execute("PRAGMA quick_check")))
        add("Referências entre registros", not db.execute("PRAGMA foreign_key_check").fetchone())
        managers = db.execute("SELECT count(*) FROM team_users WHERE role='manager' AND active=1").fetchone()[0]
        add("Gerente ativo", managers == 1, "Quantidade: " + str(managers))
        sellers = db.execute("SELECT count(*) FROM team_users WHERE role='seller' AND active=1").fetchone()[0]
        add("Vendedores ativos", sellers > 0, "Quantidade: " + str(sellers), warning=True)
        unassigned = db.execute("SELECT count(*) FROM leads l LEFT JOIN team_assignments a ON a.lead_id=l.id WHERE a.lead_id IS NULL").fetchone()[0]
        add("Carteiras atribuídas", unassigned == 0, "Contatos sem responsável: " + str(unassigned))
        inactive = db.execute("SELECT count(*) FROM team_assignments a JOIN team_users u ON u.id=a.user_id WHERE u.active=0").fetchone()[0]
        add("Carteiras de usuários ativos", inactive == 0, "Contatos com responsável inativo: " + str(inactive), warning=True)
        invalid = 0
        for row in db.execute("SELECT permissions FROM team_users"):
            try:
                value = json.loads(row[0])
                if not isinstance(value, list) or any(p not in PERMISSIONS for p in value):
                    invalid += 1
            except (ValueError, TypeError):
                invalid += 1
        add("Permissões reconhecidas", invalid == 0, "Registros inválidos: " + str(invalid))
        invalid_stages = sum(1 for row in db.execute("SELECT stage FROM team_stages") if row[0] not in STAGES)
        add("Etapas comerciais reconhecidas", invalid_stages == 0)
        conflicts = db.execute("""SELECT count(*) FROM meetings a JOIN meetings b ON a.id<b.id
            AND a.active=1 AND b.active=1 AND a.start<b.end AND a.end>b.start""").fetchone()[0]
        add("Reservas sem sobreposição", conflicts == 0, "Conflitos locais: " + str(conflicts))
        return checks
    finally:
        db.close()


def banco(args):
    try:
        checks = verify(args.banco)
    except (sqlite3.Error, OSError):
        print("Não foi possível verificar o banco. Confira o acesso e tente com a plataforma fechada.")
        raise SystemExit(1)
    for item in checks:
        label = {"ok": "OK", "warning": "ATENÇÃO", "failed": "FALHA"}[item["status"]]
        print(f"[{label}] {item['check']}" + (f" — {item['detail']}" if item["detail"] else ""))
    print("\nVerificação interna concluída. O teste não acessa WhatsApp ou Google e não substitui o teste de login de vendedor.")
    raise SystemExit(int(any(item["status"] == "failed" for item in checks)))


# --- microfone -------------------------------------------------------------------------------
class ProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        files = {"/": ROOT / "diagnostics" / "audio_probe.html",
                 "/voice-capture.js": ROOT / "diagnostics" / "voice-capture.js"}
        path = files.get(self.path)
        if not path or not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8" if self.path == "/" else "text/javascript; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/report" or self.headers.get("Content-Type") != "application/json":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2048:
                raise ValueError()
            report = json.loads(self.rfile.read(size))
            result = {key: report.get(key) for key in ("secure", "mediaDevices", "trackBefore", "trackDuring",
                "trackAfter", "contextState", "contextAfter", "contextSampleRate", "sameContext",
                "maximumRms", "maximumPcmRms", "pcmChunks", "error")}
            (ROOT / "diagnostics" / "microfone_resultado.json").write_text(json.dumps(result, ensure_ascii=False))
        except (ValueError, TypeError, KeyError):
            self.send_error(400)
            return
        self.send_response(204)
        self.end_headers()

    def log_message(self, format, *args):
        pass


def microfone(args):
    print("Diagnóstico local em http://127.0.0.1:8791", flush=True)
    HTTPServer(("127.0.0.1", 8791), ProbeHandler).serve_forever()


# --- testes ----------------------------------------------------------------------------------
def testes(args):
    # Keep synthetic test sessions out of the operator's real diagnostics logs.
    os.environ.setdefault("GF_VOICE_EVENT_LOG", os.path.join(tempfile.mkdtemp(prefix="gf_voice_test_"), "voice_events.log"))
    os.environ.setdefault("GF_SECURITY_LOG", os.path.join(tempfile.mkdtemp(prefix="gf_sec_test_"), "security.log"))

    def offline(event, hook_args):
        if event == "socket.connect":
            raise RuntimeError("Conexão externa proibida nos testes offline.")
    sys.addaudithook(offline)
    suite = unittest.defaultTestLoader.discover("backend/tests", pattern=args.padrao)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)


def agente_token(args):
    """Gera (ou substitui) o token de um agente. O token aparece UMA vez; o banco guarda só o hash."""
    from backend import agents
    from backend.team import TeamStore
    scopes = args.escopos.split(",") if args.escopos else list(agents.SCOPES)
    store = TeamStore(args.banco)
    try:
        if args.revogar:
            agents.revoke_key(store.db, args.nome)
            print(f"Token de '{args.nome}' revogado.")
            return
        token = agents.create_key(store.db, args.nome, scopes)
    finally:
        store.db.close()
    if args.arquivo:
        path = Path(args.arquivo)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(token + "\n")
        print(f"Agente: {args.nome}\nEscopos: {', '.join(scopes)}\nToken gravado em {path} (permissão 0600).")
        return
    print(f"Agente: {args.nome}\nEscopos: {', '.join(scopes)}\nToken (guarde agora, não será mostrado de novo):\n{token}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="comando", required=True)
    commands.add_parser("chave", help="salva a chave OpenAI da voz").set_defaults(run=chave)
    sub = commands.add_parser("config", help="presença das variáveis de voz do servidor")
    sub.add_argument("--pid", type=int, help="PID do servidor; por padrão, detecta a porta 8780")
    sub.add_argument("--current", action="store_true", help="verifica o ambiente deste terminal")
    sub.set_defaults(run=config)
    sub = commands.add_parser("diagnostico", help="diagnóstico somente leitura")
    sub.add_argument("--online", action="store_true", help="consulta serviços externos sem criar chamadas")
    sub.set_defaults(run=diagnostico)
    sub = commands.add_parser("banco", help="consistência do banco")
    sub.add_argument("--banco", type=Path,
                     default=Path(os.getenv("GF_SDR_DATA_DIR") or Path.home() / "GrupoFrancaSDR") / "sdr.sqlite3")
    sub.set_defaults(run=banco)
    commands.add_parser("microfone", help="sonda local de microfone").set_defaults(run=microfone)
    sub = commands.add_parser("agente-token", help="gera ou revoga o token de um agente (somente leitura do CRM)")
    sub.add_argument("nome", help="ex.: comercial, classificador")
    sub.add_argument("--escopos", default="", help="separados por vírgula; padrão: todos")
    sub.add_argument("--revogar", action="store_true")
    sub.add_argument("--arquivo", help="grava o token neste arquivo (0600) em vez de imprimir")
    sub.add_argument("--banco", type=Path,
                     default=Path(os.getenv("GF_SDR_DATA_DIR") or Path.home() / "GrupoFrancaSDR") / "sdr.sqlite3")
    sub.set_defaults(run=agente_token)
    sub = commands.add_parser("testes", help="testes do backend sem rede")
    sub.add_argument("padrao", nargs="?", default="test_*.py", help="padrão de arquivos de teste")
    sub.set_defaults(run=testes)
    args = parser.parse_args()
    if args.comando == "config" and args.pid is not None and args.current:
        parser.error("Use somente --pid ou --current.")
    args.run(args)


if __name__ == "__main__":
    main()
