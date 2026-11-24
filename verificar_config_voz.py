"""Show only presence of local voice variables, including a running process."""
import argparse
import os
from pathlib import Path
import re
import subprocess

from backend.voice.config import configuration_status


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Presença da configuração de voz, sem valores")
    parser.add_argument("--pid", type=int, help="PID do servidor local em execução; por padrão, detecta a porta 8780")
    parser.add_argument("--current", action="store_true", help="Verifica o ambiente deste terminal, antes de iniciar o servidor")
    args = parser.parse_args()
    if args.pid is not None and args.current:
        parser.error("Use somente --pid ou --current.")
    try:
        env = os.environ if args.current else process_environment(args.pid if args.pid is not None else server_pid())
    except FileNotFoundError:
        raise SystemExit("O PID informado não está em execução. Execute sem --pid para localizar a porta 8780.") from None
    except (PermissionError, ValueError, OSError):
        raise SystemExit("Não foi possível ler o ambiente do servidor local.") from None
    for name, status in configuration_status(env).items():
        print(f"{name}: {status}")
