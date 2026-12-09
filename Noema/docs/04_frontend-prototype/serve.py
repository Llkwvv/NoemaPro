"""Loopback-only collaborative prototype preview; no application data is stored here."""
import argparse
import hashlib
import html
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent

def revision():
    digest = hashlib.sha256()
    for path in sorted(ROOT.rglob('*')):
        if path.is_file() and path.suffix in {'.html', '.js', '.css'}:
            digest.update(path.relative_to(ROOT).as_posix().encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:10]

class Preview(SimpleHTTPRequestHandler):
    mode = 'isolated'
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        self.send_header('X-Noema-Preview', revision())
        super().end_headers()
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/__preview':
            body = json.dumps({'mode': self.mode, 'revision': revision(), 'source': str(ROOT),
                               'refresh': '普通刷新；同源浏览器存储保持；草稿及原分析按已有恢复逻辑承接',
                               'acceptance': '持续体验，尚未最终验收'}, ensure_ascii=False, indent=2).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
        if path in {'/', '/index.html', '/history.html'}:
            file = ROOT / ('history.html' if path == '/history.html' else 'index.html')
            body = file.read_text()
            label = '隔离协同草案' if self.mode == 'isolated' else '协同验看'
            body = body.replace('</title>', ' · ' + html.escape(label) + ' ' + revision() + '</title>', 1).encode()
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
        super().do_GET()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=5198)
    parser.add_argument('--mode', choices=['isolated', 'collaborative'], default='isolated')
    args = parser.parse_args(); Preview.mode = args.mode
    ThreadingHTTPServer(('127.0.0.1', args.port), Preview).serve_forever()
