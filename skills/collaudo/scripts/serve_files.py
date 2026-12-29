#!/usr/bin/env python3
"""Serve i file di prova e gli helper alla pagina dell'app in prova, solo su questo computer.

uso: python3 serve_files.py <cartella dei file di prova> <origine dell'app, es. http://localhost:8080> [porta]

Se l'app è su localhost vale anche per i suoi sottodomini (http://corsia2.localhost:8080): ognuno ha il suo
accesso, quindi ogni agente può lavorare con un account diverso.
"""
import functools
import http.server
import re
import sys
from pathlib import Path

HELPERS = Path(__file__).with_name('browser_helpers.js')
DEFAULT_PORT = 8799
LOCAL_HOSTS = ('127.0.0.1', 'localhost')
SUBDOMAIN = r'[a-z0-9-]+\.'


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

    def allowed_origin(self):
        """L'origine di chi chiede, se è l'app o un suo sottodominio di localhost: quei nomi portano sempre a questo computer."""
        headers = getattr(self, 'headers', None)  # una richiesta malformata riceve l'errore prima di avere le intestazioni
        asking = headers.get('Origin', '') if headers else ''
        scheme, _, host = self.app_origin.partition('://')
        is_lane = re.match(r'localhost(:\d+)?$', host) and re.fullmatch(f'{scheme}://{SUBDOMAIN}{re.escape(host)}', asking)
        return asking if is_lane else self.app_origin

    def end_headers(self):
        # solo la pagina in prova può leggere i file, non qualsiasi sito aperto nel browser
        self.send_header('Access-Control-Allow-Origin', self.allowed_origin())
        self.send_header('Vary', 'Origin')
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
