"""Save only the OpenAI browser-voice key locally with restrictive permissions."""
import getpass
import os
from pathlib import Path
import sys

from seguranca_local import load_voice_key


def main():
    if not sys.stdin.isatty():
        raise SystemExit('Abra um terminal interativo local.')
    value = getpass.getpass('Cole a chave OpenAI (entrada oculta): ').strip()
    if not value.startswith('sk-') or not 20 <= len(value) <= 500 or any(c.isspace() for c in value):
        raise SystemExit('Chave inválida ou vazia; nada foi salvo.')
    folder = Path(__file__).resolve().parent / 'private'
    folder.mkdir(mode=0o700, exist_ok=True)
    folder.chmod(0o700)
    target = folder / 'openai.key'
    if target.is_symlink():
        raise SystemExit('Arquivo de chave inseguro; nada foi salvo.')
    temporary = folder / ('.openai.key.' + str(os.getpid()))
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as stream:
            stream.write(value + '\n')
        temporary.replace(target)
        target.chmod(0o600)
    finally:
        temporary.unlink(missing_ok=True)
    # Verify permissions and format without showing the value.
    original = os.environ.pop('GF_VOICE_OPENAI_API_KEY', None)
    try:
        load_voice_key(target)
        print('Chave de voz local: configurada. Reinicie o servidor.')
    finally:
        os.environ.pop('GF_VOICE_OPENAI_API_KEY', None)
        if original is not None:
            os.environ['GF_VOICE_OPENAI_API_KEY'] = original


if __name__ == '__main__':
    main()
