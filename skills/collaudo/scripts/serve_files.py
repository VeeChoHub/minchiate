#!/usr/bin/env python3
"""Serve i file di prova e gli helper alla pagina dell'app in prova, solo su questo computer.

uso: python3 serve_files.py <cartella dei file di prova> <origine dell'app, es. http://localhost:8080> [porta]
"""
import functools
import http.server
import sys
from pathlib import Path

HELPERS = Path(__file__).with_name('browser_helpers.js')
DEFAULT_PORT = 8799
LOCAL_HOSTS = ('127.0.0.1', 'localhost')


class Handler(http.server.SimpleHTTPRequestHandler):
    app_origin = ''

    def translate_path(self, path):
        return str(HELPERS) if path.split('?')[0] == '/helpers.js' else super().translate_path(path)

    def send_head(self):
        # DNS rebinding: un sito che punta il suo dominio a 127.0.0.1 passa il controllo CORS, ma non questo
        if self.headers.get('Host', '').split(':')[0] not in LOCAL_HOSTS:
            self.send_error(403)
            return None
        return super().send_head()

    def end_headers(self):
        # solo la pagina in prova può leggere i file, non qualsiasi sito aperto nel browser
        self.send_header('Access-Control-Allow-Origin', self.app_origin)
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    Handler.app_origin = sys.argv[2].rstrip('/')
    port = int(sys.argv[3]) if len(sys.argv) > 3 else DEFAULT_PORT
    server = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(Handler, directory=sys.argv[1]))
    print(f'file di prova su http://127.0.0.1:{port}/ per {Handler.app_origin}', flush=True)
    server.serve_forever()
