"""Apply a reviewed incremental payload, with backups and no application startup."""
from contextlib import closing
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import socket
import sqlite3
import subprocess
import sys

BLOCKED = {"private", "whatsapp_sessions", "node_modules", ".venv", ".git", "backups", "__pycache__"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_path(base, name):
    rel = PurePosixPath(name)
    if rel.is_absolute() or not rel.parts or ".." in rel.parts or BLOCKED.intersection(rel.parts) or ":" in name or "\\" in name:
        raise ValueError("Caminho inválido no manifesto.")
    if rel.name.startswith(".env") and rel.name != ".env.voice.example":
        raise ValueError("Credenciais não podem integrar o payload.")
    if rel.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".key", ".pem", ".dpapi", ".pyc"}:
        raise ValueError("Dados privados não podem integrar o payload.")
    result = base.joinpath(*rel.parts)
    for parent in (result, *result.parents):
        if parent == base.parent:
            break
        if parent.is_symlink():
            raise ValueError("Links simbólicos não são aceitos no payload/destino.")
    return result


def check_stopped():
    for port in (8780, 8781):
        with socket.socket() as probe:
            probe.settimeout(.3)
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise ValueError("Pare o painel e a entrada de voz antes de atualizar (portas 8780/8781).")


def update(bundle, project, data, apply=False, stopped_check=check_stopped, runner=subprocess.run):
    bundle, project, data = map(lambda p: Path(p).resolve(), (bundle, project, data))
    if bundle == project or project in bundle.parents or bundle in project.parents:
        raise ValueError("Extraia a atualização em pasta separada da instalação.")
    for name in ("backend/main.py", "frontend/package.json", "requirements.txt"):
        if not (project / name).is_file():
            raise ValueError("A pasta de projeto não contém os arquivos esperados.")
    if not (data / "sdr.sqlite3").is_file() or (data / "sdr.sqlite3").is_symlink():
        raise ValueError("Informe a pasta do banco existente; nenhum banco novo será criado.")
    manifest = json.loads((bundle / "MANIFESTO_INCREMENTAL.json").read_text(encoding="utf-8"))
    entries = manifest["files"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("Manifesto vazio ou inválido.")
    seen = set()
    for entry in entries:
        name = entry["path"]
        if name in seen:
            raise ValueError("Arquivo duplicado no manifesto.")
        seen.add(name)
        source, target = safe_path(bundle / "payload", name), safe_path(project, name)
        if not source.is_file() or sha(source) != entry["sha256"]:
            raise ValueError("Payload ausente ou alterado: " + name)
        generated = name.startswith("frontend/dist/") and entry.get("replace_generated") is True
        if target.exists() and (not target.is_file() or (not generated and sha(target) not in [entry["sha256"], *entry.get("accepted_before", [])])):
            raise ValueError("Alteração local não reconhecida; nada foi sobrescrito: " + name)
    stopped_check()
    if not apply:
        return {"mode": "check_only", "files": len(entries), "message": "Pré-verificação passou. Nenhum arquivo alterado."}
    python = project / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        raise ValueError("Ambiente .venv existente não encontrado; não recriaremos a instalação.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup = data / "backups_atualizacao_voz" / stamp
    backup.mkdir(parents=True, exist_ok=False)
    originals = {}
    for entry in entries:
        target = safe_path(project, entry["path"])
        originals[entry["path"]] = target.is_file()
        if target.is_file():
            saved = backup / "arquivos" / entry["path"]
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved)
    with closing(sqlite3.connect((data / "sdr.sqlite3").as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(backup / "sdr_antes.sqlite3")) as destination:
            source.backup(destination)
    key = data / "private/google.key"
    if key.is_file():
        if key.is_symlink():
            raise ValueError("Chave Google é um link; revisão manual necessária.")
        shutil.copy2(key, backup / "google.key")
    (backup / "RESTAURACAO.json").write_text(json.dumps({"originals": originals,
        "note": "Banco e chave não são restaurados automaticamente. Preserve operações posteriores; consulte o guia."}, indent=2), encoding="utf-8")
    try:
        # Dependency installation is explicit in --apply; stdout may contain package logs, never credentials.
        if manifest.get("install_requirements", True):
            runner([str(python), "-m", "pip", "install", "-r", str(bundle / "payload/requirements.txt")], cwd=project, check=True)
        stopped_check()
        for entry in entries:
            target = safe_path(project, entry["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(safe_path(bundle / "payload", entry["path"]), target)
            if sha(target) != entry["sha256"]:
                raise ValueError("Verificação pós-cópia falhou.")
        environment = {**os.environ, "GF_SDR_DATA_DIR": str(data)}
        code = "import os; from pathlib import Path; from backend.voice.store import VoiceStore; r=VoiceStore(Path(os.environ['GF_SDR_DATA_DIR'])/'sdr.sqlite3'); r.startup(); r.close()"
        runner([str(python), "-c", code], cwd=project, env=environment, check=True)
        # No workers, WhatsApp bridge, external server, calls or sends are started by this updater.
        return {"mode": "applied", "files": len(entries), "backup": str(backup), "message": "Atualização concluída. Operação permanece pausada; consulte o guia antes de iniciar."}
    except Exception:
        raise RuntimeError("Atualização NÃO concluída. Backup preservado em " + str(backup) + ". Não reinicie até revisar/restaurar os arquivos; consulte o guia.") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        result = update(Path(__file__).parent, args.project, args.data_dir, args.apply)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, RuntimeError, KeyError) as error:
        print(str(error))
        raise SystemExit(1)
