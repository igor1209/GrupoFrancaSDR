"""Keep automated runs out of the operator's real diagnostics.

backend.voice.events_log opens the event log at import time. Without this, each test
run appended synthetic sessions to diagnostics/voice_events.log and buried the
measurements from real voice sessions. The variable must be set before that import.
"""
import os
import tempfile

os.environ.setdefault("GF_VOICE_EVENT_LOG",
                      os.path.join(tempfile.mkdtemp(prefix="gf_voice_test_"), "voice_events.log"))

os.environ.setdefault("GF_SECURITY_LOG",
                      os.path.join(tempfile.mkdtemp(prefix="gf_sec_test_"), "security.log"))
