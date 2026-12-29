#!/usr/bin/env python3
"""Controllo del server dei file di prova: python3 test_serve_files.py"""
import functools
import http.client
import http.server
import tempfile
import threading
from pathlib import Path

from serve_files import Handler

APP_ORIGIN = 'http://localhost:8080'


class QuietHandler(Handler):
    app_origin = APP_ORIGIN

    def log_message(self, *args):
        pass


def request(port, host, path, method='GET'):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    connection.request(method, path, headers={'Host': host})
    response = connection.getresponse()
    body = response.read().decode()
    connection.close()
    return response, body


with tempfile.TemporaryDirectory() as folder:
    Path(folder, 'a.csv').write_text('dato di prova')
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(QuietHandler, directory=folder))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_port

    for host in (f'127.0.0.1:{port}', f'localhost:{port}'):
        response, body = request(port, host, '/a.csv')
        assert (response.status, body) == (200, 'dato di prova'), f'{host}: {response.status}'
        assert response.getheader('Access-Control-Allow-Origin') == APP_ORIGIN
        response, body = request(port, host, '/helpers.js')
        assert response.status == 200 and 'window.qa' in body, f'{host}: helper non serviti'

    # DNS rebinding: un sito che punta il suo dominio a 127.0.0.1 si riconosce solo dall'Host
    for host in (f'evil.example:{port}', f'127.0.0.1.evil.example:{port}', ''):
        for method in ('GET', 'HEAD'):
            for path in ('/a.csv', '/', '/helpers.js'):
                response, body = request(port, host, path, method)
                assert response.status == 403 and 'a.csv' not in body, f'{method} {path} con Host «{host}»: {response.status}'
    server.shutdown()
print('ok')
