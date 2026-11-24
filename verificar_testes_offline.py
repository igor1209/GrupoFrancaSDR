"""Run backend tests with outbound sockets prohibited, including provider regressions."""
import sys
import os
import socket
import tempfile
import unittest

# Keep synthetic test sessions out of the operator's real diagnostics/voice_events.log.
os.environ.setdefault("GF_VOICE_EVENT_LOG", os.path.join(tempfile.mkdtemp(prefix="gf_voice_test_"), "voice_events.log"))
os.environ.setdefault("GF_SECURITY_LOG", os.path.join(tempfile.mkdtemp(prefix="gf_sec_test_"), "security.log"))


def offline(event, args):
    if event == "socket.connect":
        # Windows implements the private asyncio wakeup socketpair via loopback TCP.
        # Allow only the stdlib socketpair frame, never application HTTP/WS sockets.
        if (os.name == "nt" and sys._getframe(1).f_code is socket.socketpair.__code__
                and args[1][0] in ("127.0.0.1", "::1")):
            return
        raise RuntimeError("Conexão externa proibida nos testes offline.")


if __name__ == "__main__":
    sys.addaudithook(offline)
    suite = unittest.defaultTestLoader.discover("backend/tests", pattern=sys.argv[1] if len(sys.argv) > 1 else "test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
