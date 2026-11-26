import http.client
import io
import json
import threading
import unittest
import wave
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import app


def wav(pcm=None, channels=1, rate=16000):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as stream:
        stream.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        stream.writeframes(pcm if pcm is not None else b"\0\0" * 240)
    return buffer.getvalue()


class Provider(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers["Content-Length"])
        self.server.requests.append((self.path, self.headers, self.rfile.read(size)))
        self.send_response(self.server.status)
        self.send_header("Location", "/redirected")
        self.end_headers()
        self.wfile.write(self.server.response)

    def log_message(self, *args):
        pass


@contextmanager
def running(server):
    worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    worker.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        worker.join()
        server.server_close()


def call(port, method, path, body=None, headers=None):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        defaults = {"Origin": f"http://127.0.0.1:{port}", "Content-Type": "audio/wav"}
        client.request(method, path, body=body, headers={**defaults, **(headers or {})})
        response = client.getresponse()
        return response.status, response.read()
    finally:
        client.close()


class WorkbenchTest(unittest.TestCase):
    def test_demo_and_assets_work_without_configuration(self):
        with running(app.create_server(0, app.Service(None, "test"))) as port:
            for path in app.ASSETS:
                self.assertEqual(call(port, "GET", path)[0], 200, path)
            self.assertIsNone(json.loads(call(port, "GET", "/api/config")[1])["service"])
            self.assertEqual(call(port, "POST", "/api/transcribe", wav())[0], 409)
            self.assertEqual(call(port, "GET", "/app.py")[0], 404)

    def test_local_analysis_passes_mono_samples_with_original_rate(self):
        pcm = b"\x02\x00\x08\x00" * 400
        with running(app.create_server(0, app.Service(None, "test"))) as port:
            with patch.object(app, "has_speech", return_value=False) as gate:
                status, reply = call(port, "POST", "/api/analyze", wav(pcm, 2, 44100))
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(reply), {"active": False, "seconds": 400 / 44100})
                gate.assert_called_once_with(b"\x05\x00" * 400, 44100)

    def test_incomplete_or_invalid_wav_is_rejected(self):
        with running(app.create_server(0, app.Service(None, "demo"))) as port:
            for data in (b"raw" * 48, wav()[:-2], wav(b"", 1) + b"\0" * 10):
                self.assertEqual(call(port, "POST", "/api/analyze", data)[0], 400)
            self.assertEqual(call(port, "POST", "/api/analyze", wav(), {"Content-Type": "text/plain"})[0], 415)

    def test_browser_origin_and_host_boundaries(self):
        with running(app.create_server(0, app.Service(None, "demo"))) as port:
            self.assertEqual(call(port, "POST", "/api/analyze", wav(), {"Origin": "https://other.example"})[0], 403)
            self.assertEqual(call(port, "GET", "/", headers={"Host": "other.example"})[0], 403)

    def test_explicit_transcription_preserves_audio_even_when_local_gate_is_quiet(self):
        provider = HTTPServer(("127.0.0.1", 0), Provider)
        provider.requests = []
        provider.response = json.dumps({"text": "测试稿"}).encode()
        provider.status = 200
        with running(provider) as upstream:
            service = app.Service(f"http://127.0.0.1:{upstream}/v1", "fixture-model", "unit-test-only")
            with running(app.create_server(0, service)) as port:
                payload = wav()
                self.assertNotIn(b"unit-test-only", call(port, "GET", "/api/config")[1])
                self.assertFalse(json.loads(call(port, "POST", "/api/analyze", payload)[1])["active"])
                self.assertEqual(provider.requests, [])
                status, body = call(port, "POST", "/api/transcribe", payload)
                self.assertEqual((status, json.loads(body)), (200, {"text": "测试稿"}))
                path, headers, data = provider.requests[0]
                self.assertEqual(path, "/v1/audio/transcriptions")
                self.assertEqual(headers["Authorization"], "Bearer unit-test-only")
                message = BytesParser(policy=policy.default).parsebytes(
                    f'Content-Type: {headers["Content-Type"]}\r\n\r\n'.encode() + data)
                fields = {part.get_param("name", header="Content-Disposition"): part.get_payload(decode=True)
                          for part in message.iter_parts()}
                self.assertEqual(fields, {"model": b"fixture-model", "file": payload})

    def test_failure_and_redirect_return_an_error_without_following(self):
        provider = HTTPServer(("127.0.0.1", 0), Provider)
        provider.requests = []
        provider.response = b"unrelated response"
        with running(provider) as upstream:
            service = app.Service(f"http://127.0.0.1:{upstream}/v1", "fixture-model")
            with running(app.create_server(0, service)) as port:
                for status in [200, 302, 503]:
                    provider.status = status
                    code, reply = call(port, "POST", "/api/transcribe", wav())
                    self.assertEqual(code, 502)
                    self.assertNotIn(provider.response, reply)
                self.assertEqual([item[0] for item in provider.requests], ["/v1/audio/transcriptions"] * 3)

    def test_configuration_accepts_loopback_http_and_remote_https(self):
        for base in ["http://localhost:9001/v1", "http://[::1]:8080/v1", "https://service.example/v1"]:
            self.assertEqual(app.asr_base(base + "/"), base)
        for base in ["http://service.example/v1", "https://name@service.example/v1", "file:///tmp/x", "https://service.example/v1?k=v"]:
            with self.assertRaises(ValueError):
                app.asr_base(base)


if __name__ == "__main__":
    unittest.main()
