#!/usr/bin/env python3
"""Controllo del server dei file di prova: python3 test_serve_files.py"""
import functools
import http.client
import http.server
import socket
import tempfile
import threading
from pathlib import Path

from serve_files import Handler

APP_ORIGIN = 'http://localhost:8080'


class QuietHandler(Handler):
    app_origin = APP_ORIGIN

    def log_message(self, *args):
        pass


def request(port, host, path, method='GET', origin=None):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    connection.request(method, path, headers={'Host': host, **({'Origin': origin} if origin else {})})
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

    with socket.create_connection(('127.0.0.1', port), timeout=5) as raw:
        raw.sendall(b'GET\r\n\r\n')
        assert b'400' in raw.recv(1024), 'una richiesta malformata riceve un errore, non una connessione chiusa'

    # DNS rebinding: un sito che punta il suo dominio a 127.0.0.1 si riconosce solo dall'Host
    for host in (f'evil.example:{port}', f'127.0.0.1.evil.example:{port}', ''):
        for method in ('GET', 'HEAD'):
            for path in ('/a.csv', '/', '/helpers.js'):
                response, body = request(port, host, path, method)
                assert response.status == 403 and 'a.csv' not in body, f'{method} {path} con Host «{host}»: {response.status}'

    # le corsie sono sottodomini di localhost sulla stessa porta; ogni altra origine resta fuori
    local = f'127.0.0.1:{port}'
    lane = 'http://corsia2.localhost:8080'
    assert request(port, local, '/a.csv', origin=lane)[0].getheader('Access-Control-Allow-Origin') == lane
    for origin in ('http://evil.example', 'http://localhost.evil.example:8080', 'http://evil.example/.localhost:8080',
                   'http://corsia2.localhost:9090', 'https://corsia2.localhost:8080', 'http://a.b@corsia2.localhost:8080', 'null'):
        allowed = request(port, local, '/a.csv', origin=origin)[0].getheader('Access-Control-Allow-Origin')
        assert allowed == APP_ORIGIN, f'{origin}: {allowed}'
    QuietHandler.app_origin = 'https://staging.example.com'
    response, _ = request(port, local, '/a.csv', origin='https://x.staging.example.com')
    assert response.getheader('Access-Control-Allow-Origin') == 'https://staging.example.com', 'i sottodomini valgono solo su localhost'
    server.shutdown()
print('ok')
