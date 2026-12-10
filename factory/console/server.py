"""Loopback-only HTTP transport, single-use launch token and authenticated media."""
from __future__ import annotations

from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import errno
import hashlib
import io
import json
import mimetypes
from pathlib import Path
import re
import secrets
import threading
from urllib.parse import parse_qs, urlsplit
import webbrowser

from .backend import Backend, CommandError, Refused


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, port=0, backend=None):
        self.backend = backend or Backend()
        self.launch_token = secrets.token_urlsafe(32)
        self.session = secrets.token_urlsafe(32)
        self.csrf = secrets.token_urlsafe(32)
        self.auth_lock = threading.Lock()
        self.launched = False
        super().__init__(('127.0.0.1', port), Handler)
        self.origin = f'http://127.0.0.1:{self.server_port}'
        self.url = self.origin + '/?token=' + self.launch_token


class Handler(BaseHTTPRequestHandler):
    server_version = 'FactoryConsole'

    def log_message(self, *_):
        pass  # Launch URL and token must not land in request logs.

    def headers_common(self, content_type, length):
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'nonce-" + self.server.csrf +
                         "'; style-src 'nonce-" + self.server.csrf + "'; img-src 'self' data:; media-src 'self'; "
                         "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

    def reply(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.headers_common('application/json; charset=utf-8', len(body))
        self.end_headers()
        self.wfile.write(body)

    def trusted_host(self):
        return (self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'
                and self.headers.get('Sec-Fetch-Site', '') not in ('cross-site',))

    def authenticated(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie', ''))
        except Exception:
            return False
        actual = cookie.get('factory_console')
        return bool(self.server.launched and actual and secrets.compare_digest(actual.value, self.server.session))

    def do_GET(self):
        try:
            if not self.trusted_host():
                return self.reply(403, {'error': 'Недопустимый Host или источник'})
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            if url.path == '/' and 'token' in query:
                with self.server.auth_lock:
                    valid = not self.server.launched and secrets.compare_digest(query['token'][0], self.server.launch_token)
                    if valid:
                        self.server.launched = True
                if not valid:
                    return self.reply(403, {'error': 'Одноразовая ссылка уже использована или неверна'})
                self.send_response(303)
                self.headers_common('text/plain; charset=utf-8', 0)
                self.send_header('Set-Cookie', f'factory_console={self.server.session}; HttpOnly; SameSite=Strict; Path=/')
                self.send_header('Location', '/')
                self.end_headers()
                return
            if not self.authenticated():
                return self.reply(403, {'error': 'Откройте одноразовую ссылку из терминала'})
            if url.path == '/':
                body = (Path(__file__).with_name('index.html').read_text(encoding='utf-8')
                        .replace('__NONCE__', self.server.csrf).encode('utf-8'))
                self.send_response(200)
                self.headers_common('text/html; charset=utf-8', len(body))
                self.end_headers()
                self.wfile.write(body)
            elif url.path.startswith('/api/tasks/'):
                self.reply(200, self.server.backend.task(url.path.removeprefix('/api/tasks/')))
            elif url.path == '/media':
                path = self.server.backend.media_path(query.get('path', [''])[0])
                self.send_media(path, query.get('sha256', [None])[0])
            else:
                self.reply(404, {'error': 'Страница не найдена'})
        except (ValueError, OSError) as exc:
            self.reply(400, {'error': str(exc)})

    def send_media(self, path, expected_sha=None):
        # Ordinary gallery files stream; pinned review previews serve an immutable byte snapshot.
        with path.open('rb') as stream:
            if expected_sha is not None:
                # A preview is immutable: hash and serve the very same bytes, even if a file is replaced.
                data = stream.read()
                if not re.fullmatch('[0-9a-f]{64}', expected_sha) or hashlib.sha256(data).hexdigest() != expected_sha:
                    return self.reply(409, {'error': 'образец изменился, обновите просмотр'})
                stream = io.BytesIO(data)
            stream.seek(0, 2)
            size = stream.tell()
            start, end = 0, size - 1
            requested = self.headers.get('Range')
            if requested:
                match = re.fullmatch(r'bytes=(\d*)-(\d*)', requested)
                if not match or not any(match.groups()):
                    return self.reply(416, {'error': 'Некорректный Range'})
                if match[1]:
                    start = int(match[1])
                    end = min(int(match[2]), end) if match[2] else end
                else:
                    start = max(0, size - int(match[2]))
                if start > end or start >= size:
                    return self.reply(416, {'error': 'Range вне файла'})
            self.send_response(206 if requested else 200)
            self.headers_common(mimetypes.guess_type(path.name)[0] or 'application/octet-stream', end - start + 1)
            self.send_header('Accept-Ranges', 'bytes')
            if requested:
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.end_headers()
            stream.seek(start)
            left = end - start + 1
            while left:
                chunk = stream.read(min(left, 128 * 1024))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_POST(self):
        try:
            # Read a bounded, non-chunked body before any early refusal. Closing a socket
            # with unread POST bytes can turn a 403 into a TCP reset on Windows, even
            # when the client sent a valid small JSON request. Nothing is parsed/executed
            # before authorization; oversized/chunked requests are never drained.
            length = int(self.headers.get('Content-Length', '0'))
            body = b''
            if 0 < length <= 65536 and not self.headers.get('Transfer-Encoding'):
                self.connection.settimeout(5)
                try:
                    body = self.rfile.read(length)
                finally:
                    self.connection.settimeout(None)
            if (not self.trusted_host() or not self.authenticated()
                    or not secrets.compare_digest(self.headers.get('X-Console-Token', ''), self.server.csrf)
                    or self.headers.get('Origin', self.server.origin) != self.server.origin):
                return self.reply(403, {'error': 'Нужен токен пульта и тот же источник'})
            if self.path != '/api/command':
                return self.reply(404, {'error': 'Команда не найдена'})
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json' or self.headers.get('Transfer-Encoding'):
                return self.reply(415, {'error': 'Требуется application/json'})
            if not 0 < length <= 65536:
                return self.reply(413, {'error': 'Размер JSON должен быть 1–65536 байт'})
            if len(body) != length:
                return self.reply(400, {'error': 'Тело запроса получено не полностью'})
            payload = json.loads(body.decode('utf-8'))
            self.reply(200, self.server.backend.dispatch(payload))
        except CommandError as exc:
            self.reply(422, dict(error=str(exc), exit_code=exc.result.code, data=exc.result.data))
        except (Refused, ValueError, OSError) as exc:
            self.reply(400, {'error': str(exc)})
        except Exception as exc:
            self.reply(500, {'error': f'{type(exc).__name__}: {exc}'})


def serve(port=8765, no_browser=False):
    if not 0 <= port <= 65535:
        raise SystemExit('--port: 0–65535')
    try:
        server = Server(port)
    except OSError as exc:
        if not port or (exc.errno != errno.EADDRINUSE and getattr(exc, 'winerror', None) != 10048):
            raise
        server = Server(0)
        print(f'Порт {port} занят; выбран свободный порт {server.server_port}.', flush=True)
    print('Пульт контент-завода: ' + server.url, flush=True)
    print('Одноразовая ссылка. Завершение: Ctrl+C.', flush=True)
    if not no_browser:
        webbrowser.open(server.url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
