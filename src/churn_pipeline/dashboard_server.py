"""Private, read-only HTTP access to the last verified dashboard publication."""
import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit

from .releases import digest

ROUTES={'/':'negocio','/negocio.html':'negocio','/data_science.html':'data_science','/warnings.html':'warnings'}


class DashboardHandler(BaseHTTPRequestHandler):
    def __init__(self,*args,root,**kwargs):
        self.root=Path(root).resolve()
        super().__init__(*args,**kwargs)

    def do_HEAD(self):self.serve(head=True)
    def do_GET(self):self.serve()

    def serve(self,head=False):
        page=ROUTES.get(urlsplit(self.path).path)
        if page is None:self.send_error(404);return
        try:
            pointer=json.loads((self.root/'web/current.json').read_text(encoding='utf-8'))
            receipt_path=Path(pointer['receipt']).resolve()
            boundary=self.root/'artifacts/publications'
            if not receipt_path.is_relative_to(boundary) or digest(receipt_path)!=pointer['sha256']:
                raise ValueError('Invalid receipt')
            receipt=json.loads(receipt_path.read_text(encoding='utf-8'))
            entry=receipt['artifacts'][page];path=Path(entry['path']).resolve()
            if not path.is_relative_to(boundary):raise ValueError('Invalid report path')
            payload=path.read_bytes()
            import hashlib
            if hashlib.sha256(payload).hexdigest()!=entry['sha256']:raise ValueError('Invalid report hash')
        except (OSError,ValueError,KeyError,TypeError):
            self.send_error(503,'No verified dashboard available');return
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        if not head:self.wfile.write(payload)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--port',type=int,default=8080)
    args=parser.parse_args()
    if not 1<=args.port<=65535:parser.error('Invalid port')
    server=ThreadingHTTPServer(('127.0.0.1',args.port),partial(DashboardHandler,root=args.root))
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()


if __name__=='__main__':main()
