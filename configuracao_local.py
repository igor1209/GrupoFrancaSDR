"""Windows CurrentUser DPAPI configuration, kept outside the project and Git."""
import ctypes
from ctypes import wintypes
import getpass
import json
import os
from pathlib import Path
import sys
import tempfile

KEYS = ("GF_SDR_DATA_DIR", "GF_VOICE_TWILIO_ACCOUNT_SID", "GF_VOICE_TWILIO_AUTH_TOKEN",
        "GF_VOICE_FROM", "GF_VOICE_PUBLIC_URL", "GF_VOICE_OPENAI_API_KEY", "GF_VOICE_MODEL",
        "GF_VOICE_TRANSCRIPTION_MODEL", "GF_VOICE_VOICE", "GF_VOICE_TEST_PHONES")
SECRETS = {"GF_VOICE_TWILIO_AUTH_TOKEN", "GF_VOICE_OPENAI_API_KEY"}


def settings_path():
    if os.name != "nt" or not os.getenv("LOCALAPPDATA"):
        raise ValueError("Configuração persistente disponível somente no Windows com LOCALAPPDATA.")
    return Path(os.environ["LOCALAPPDATA"]) / "GrupoFrancaVozLocal" / "config.dpapi"


def protect(data, decrypt=False):
    if os.name != "nt":
        raise ValueError("DPAPI requer Windows; nenhum segredo foi salvo em texto simples.")
    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    if decrypt:
        function = crypt.CryptUnprotectData
        function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    else:
        function = crypt.CryptProtectData
        function.argtypes = [ctypes.POINTER(Blob), wintypes.LPCWSTR, ctypes.c_void_p,
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise ValueError("Falha DPAPI. Use a mesma conta Windows e preserve o perfil original.")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        kernel.LocalFree(output.pbData)


def read_settings():
    path = settings_path()
    if not path.exists():
        return {}
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError("Arquivo de configuração local inválido.")
    try:
        data = json.loads(protect(path.read_bytes(), decrypt=True))
        if not isinstance(data, dict) or any(k not in KEYS or not isinstance(v, str) for k, v in data.items()):
            raise ValueError()
        return data
    except Exception:
        raise ValueError("Não foi possível ler a configuração protegida. Confira a conta Windows; não substitua o arquivo original.") from None


def load_local_settings():
    if os.name != "nt":
        return
    for key, value in read_settings().items():
        os.environ.setdefault(key, value)  # Explicit process variables keep priority.


def configure():
    if not sys.stdin.isatty():
        raise ValueError("Abra um terminal interativo local; segredos não serão lidos de logs ou pipes.")
    path = settings_path()
    data = read_settings()
    print("Configuração local protegida pela conta Windows. Enter preserva valor; '-' remove.")
    print("Nenhuma chamada será feita. Informe a pasta de dados existente, não a pasta do projeto.")
    for key in KEYS:
        prompt = key + (" [já definido]" if data.get(key) else "") + ": "
        value = (getpass.getpass(prompt) if key in SECRETS else input(prompt)).strip()
        if value == "-":
            data.pop(key, None)
        elif value:
            data[key] = value
    base = Path(data.get("GF_SDR_DATA_DIR", ""))
    if not data.get("GF_SDR_DATA_DIR") or not (base / "sdr.sqlite3").is_file():
        raise ValueError("Pasta inválida: informe a pasta que já contém sdr.sqlite3. Nada foi salvo.")
    from backend.voice.config import config_errors, test_phones
    errors = config_errors(data)
    if errors:
        raise ValueError("Configuração incompleta; nada salvo: " + " ".join(errors))
    if not test_phones(data):
        raise ValueError("Defina ao menos um telefone controlado na lista de testes. Nada foi salvo.")
    encrypted = protect(json.dumps(data).encode("utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(encrypted)
        temporary = Path(stream.name)
    if path.exists():
        if path.with_suffix(".dpapi.bak").is_symlink():
            temporary.unlink()
            raise ValueError("Backup de configuração inválido; revisão local necessária.")
        path.with_suffix(".dpapi.bak").write_bytes(path.read_bytes())
    temporary.replace(path)
    print("Configuração salva com DPAPI no perfil Windows. Reinicie os dois processos. Operação não ativada.")


if __name__ == "__main__":
    try:
        configure()
    except ValueError as error:
        print(str(error))
        raise SystemExit(1)
    except (OSError, EOFError, KeyboardInterrupt):
        print("Configuração não concluída. Confira os campos localmente; nenhum segredo será exibido.")
        raise SystemExit(1)
