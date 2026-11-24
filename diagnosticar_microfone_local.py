"""Serve only a local audio probe and record numeric diagnostics; never store audio."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        files={'/':ROOT/'diagnostics'/'audio_probe.html',
               '/voice-capture.js':ROOT/'diagnostics'/'voice-capture.js'}
        path=files.get(self.path)
        if not path or not path.is_file():
            self.send_error(404)
            return
        data=path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8' if self.path=='/' else 'text/javascript; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path!='/report' or self.headers.get('Content-Type')!='application/json':
            self.send_error(404)
            return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=2048: raise ValueError()
            report=json.loads(self.rfile.read(size))
            result={key:report.get(key) for key in ('secure','mediaDevices','trackBefore','trackDuring',
                'trackAfter','contextState','contextAfter','contextSampleRate','sameContext',
                'maximumRms','maximumPcmRms','pcmChunks','error')}
            (ROOT/'diagnostics'/'microfone_resultado.json').write_text(json.dumps(result,ensure_ascii=False))
        except (ValueError,TypeError,KeyError):
            self.send_error(400)
            return
        self.send_response(204)
        self.end_headers()

    def log_message(self, format, *args):
        pass


if __name__=='__main__':
    print('Diagnóstico local em http://127.0.0.1:8791',flush=True)
    HTTPServer(('127.0.0.1',8791),Handler).serve_forever()
