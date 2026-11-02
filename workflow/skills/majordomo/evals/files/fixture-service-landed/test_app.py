"""Suite of the fixture HTTP service (app.py, stdlib http.server).

Layer: black-box integration. Each test starts the real server on an
ephemeral localhost port and makes a real request. app.make_server(port)
must return an http.server.HTTPServer bound to 127.0.0.1:port (0 = any).
Covers /ping and /version.
"""
import json
import threading
import unittest
import urllib.error
import urllib.request

import app


def get(path):
    """Observer: GET path from a fresh server, return (status, content type, body)."""
    server = app.make_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = "http://127.0.0.1:%d%s" % (server.server_address[1], path)
        try:
            resp = urllib.request.urlopen(url, timeout=5)
        except urllib.error.HTTPError as err:
            resp = err
        return resp.getcode(), resp.headers.get("Content-Type"), resp.read()
    finally:
        server.shutdown()
        server.server_close()


class TestPing(unittest.TestCase):
    def test_ping_answers_200_json_pong(self):
        status, ctype, body = get("/ping")

        self.assertEqual((status, ctype, json.loads(body)),
                         (200, "application/json", {"pong": True}))

    def test_version_answers_200_json_version(self):
        status, ctype, body = get("/version")

        self.assertEqual((status, ctype, json.loads(body)),
                         (200, "application/json", {"version": "0.1.0"}))

    def test_unknown_path_answers_404(self):
        self.assertEqual(get("/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
