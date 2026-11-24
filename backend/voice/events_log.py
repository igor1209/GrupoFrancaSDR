"""Metadata-only voice event log (diagnostics/voice_events.log). Never stores speech or secrets."""
import logging
import os
from pathlib import Path

from ..security import PrivateRotatingFileHandler

AUDIO_LOG = logging.getLogger("grupo_franca.voice_events")


def _configure():
    # GF_VOICE_EVENT_LOG lets automated tests write elsewhere: otherwise every
    # test run floods the operator's real diagnostics with synthetic sessions.
    path = Path(os.getenv('GF_VOICE_EVENT_LOG') or
                Path(__file__).resolve().parents[2] / 'diagnostics' / 'voice_events.log')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handler = PrivateRotatingFileHandler(path, maxBytes=2_000_000, backupCount=2, encoding='utf-8')
    path.chmod(0o600)
    handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
    AUDIO_LOG.addHandler(handler)
    AUDIO_LOG.addHandler(logging.StreamHandler())
    AUDIO_LOG.setLevel(logging.INFO)
    AUDIO_LOG.propagate = False


if not AUDIO_LOG.handlers:
    _configure()
