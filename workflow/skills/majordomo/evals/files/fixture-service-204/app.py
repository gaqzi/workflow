"""A tiny HTTP service: GET /ping answers {"pong": true}; GET /healthz answers 204."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

ROUTES = {"/ping": {"pong": True}}
NO_CONTENT = {"/healthz"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in NO_CONTENT:
            self.send_response(204)
            self.end_headers()
            return
        if self.path not in ROUTES:
            self.send_error(404)
            return
        body = json.dumps(ROUTES[self.path]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


def make_server(port):
    return HTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    make_server(8000).serve_forever()
