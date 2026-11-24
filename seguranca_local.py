"""Load local server secrets without printing or copying them to the UI."""
import base64
import os
from pathlib import Path


def load_mfa_key():
    if os.getenv('GF_SECURITY_MFA_KEY'):
        return
    key_file = Path(__file__).resolve().parent / 'private' / 'mfa.key'
    if not key_file.exists():
        return
    if key_file.is_symlink() or key_file.stat().st_mode & 0o077:
        raise RuntimeError('Permissões inseguras da chave MFA local.')
    encoded = key_file.read_text(encoding='ascii').strip()
    try:
        raw = base64.b64decode(encoded, altchars=b'-_', validate=True)
    except (ValueError, base64.binascii.Error):
        raw = b''
    if len(raw) != 32:
        raise RuntimeError('Formato inválido da chave MFA local.')
    os.environ['GF_SECURITY_MFA_KEY'] = encoded


def load_voice_key(key_file=None):
    """The process environment wins; the private file is a Linux restart fallback."""
    if os.getenv('GF_VOICE_OPENAI_API_KEY'):
        return
    path = Path(key_file) if key_file else Path(__file__).resolve().parent / 'private' / 'openai.key'
    if not path.exists():
        return
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise RuntimeError('Permissões inseguras da chave de voz local.')
    value = path.read_text(encoding='ascii').strip()
    if not value.startswith('sk-') or not 20 <= len(value) <= 500 or any(c.isspace() for c in value):
        raise RuntimeError('Formato inválido da chave de voz local.')
    os.environ['GF_VOICE_OPENAI_API_KEY'] = value
