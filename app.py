"""RayVoice 本地语音工作台。运行 python3 app.py 后在浏览器打开终端中的地址。"""

import argparse
import http.client
import io
import ipaddress
import json
import os
import secrets
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
import wave
from array import array
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

from signal_gate import has_speech

CLIENT = Path(__file__).resolve().parent / "client"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.mjs": ("app.mjs", "text/javascript"),
    "/capture.mjs": ("capture.mjs", "text/javascript"),
    "/pcm-worklet.js": ("pcm-worklet.js", "text/javascript"),
    "/studio.css": ("studio.css", "text/css"),
}
MAX_AUDIO = 24 * 1024 * 1024
MAX_REPLY = 1024 * 1024


@dataclass(frozen=True)
class Service:
    base: Optional[str]
    model: str
    key: str = ""


def asr_base(value):
    url = urllib.parse.urlsplit(value)
    if not url.hostname or url.username is not None or url.password is not None or url.query or url.fragment:
        raise ValueError("服务地址需要包含主机名，凭据请通过环境变量设置。")
    try:
        loopback = ipaddress.ip_address(url.hostname).is_loopback
    except ValueError:
        loopback = url.hostname == "localhost"
    if url.scheme != "https" and not (url.scheme == "http" and loopback):
        raise ValueError("远程服务需使用 HTTPS，本机服务可使用 HTTP。")
    if any(char.isspace() or ord(char) < 32 for char in value):
        raise ValueError("服务地址包含无效字符。")
    # Access port now so malformed ports fail before startup.
    _ = url.port
    return value.rstrip("/")


def validate_audio(data):
    try:
        with wave.open(io.BytesIO(data)) as audio:
            channels = audio.getnchannels()
            rate = audio.getframerate()
            frames = audio.getnframes()
            if (channels not in (1, 2) or audio.getsampwidth() != 2 or
                    not 8000 <= rate <= 192000 or frames < 1 or frames > 300 * rate):
                raise ValueError
            expected = frames * channels * 2
            pcm = audio.readframes(frames) if expected <= MAX_AUDIO else b""
            if len(pcm) != expected:
                raise ValueError
    except (EOFError, wave.Error, ValueError, struct.error):
        raise ValueError("请选择完整的 16 位 PCM WAV（单声道或双声道，最长五分钟）。") from None
    return pcm, channels, rate


def mono_pcm(pcm, channels):
    if channels == 1:
        return pcm
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    mono = array("h", ((samples[i] + samples[i + 1]) // 2 for i in range(0, len(samples), 2)))
    if sys.byteorder != "little":
        mono.byteswap()
    return mono.tobytes()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def transcribe(service, audio):
    boundary = secrets.token_hex(20)
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\n'
            f'{service.model}\r\n--{boundary}\r\nContent-Disposition: form-data; '
            'name="file"; filename="recording.wav"\r\nContent-Type: audio/wav\r\n\r\n'
            ).encode() + audio + f'\r\n--{boundary}--\r\n'.encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}", "Accept": "application/json"}
    if service.key:
        headers["Authorization"] = f"Bearer {service.key}"
    request = urllib.request.Request(service.base + "/audio/transcriptions", data=body, headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=90) as response:
        raw = response.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise ValueError
        result = json.loads(raw)
        if not isinstance(result, dict) or not isinstance(result.get("text"), str):
            raise ValueError
        return result["text"]


class Handler(BaseHTTPRequestHandler):
    server_version = "RayVoice"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(95)

    def log_message(self, *args):
        pass

    def reply(self, status, data, media="application/json; charset=utf-8"):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", media)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; "
                         "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {"error": "请从本机地址打开工作台。"})
        if self.path == "/api/config":
            return self.reply(200, {"service": self.server.service.base, "model": self.server.service.model})
        asset = ASSETS.get(self.path)
        if not asset:
            return self.reply(404, {"error": "资源不存在。"})
        filename, mime = asset
        return self.reply(200, (CLIENT / filename).read_bytes(), mime)

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self.valid_host() or origin != "http://" + self.headers["Host"]:
            return self.reply(403, {"error": "请从本机工作台提交录音。"})
        if self.path not in {"/api/analyze", "/api/transcribe"}:
            return self.reply(404, {"error": "资源不存在。"})
        if self.path == "/api/transcribe" and not self.server.service.base:
            return self.reply(409, {"error": "启动时请通过 --asr-base-url 设置语音服务。"})
        if self.headers.get_content_type() != "audio/wav":
            return self.reply(415, {"error": "只接收 PCM WAV 音频。"})
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 44 <= length <= MAX_AUDIO:
                raise ValueError
        except ValueError:
            return self.reply(413, {"error": "录音长度无效，文件上限为 24 MiB。"})
        audio = self.rfile.read(length)
        try:
            if len(audio) != length:
                raise ValueError("录音传输中断。")
            pcm, channels, rate = validate_audio(audio)
        except ValueError as exc:
            return self.reply(400, {"error": str(exc)})
        if self.path == "/api/analyze":
            return self.reply(200, {"active": has_speech(mono_pcm(pcm, channels), rate),
                                    "seconds": len(pcm) / (rate * channels * 2)})
        try:
            transcript = transcribe(self.server.service, audio)
        except urllib.error.HTTPError as exc:
            exc.close()
            return self.reply(502, {"error": f"语音服务返回 HTTP {exc.code}，请检查地址、密钥和模型名。"})
        except (OSError, ValueError, http.client.HTTPException):
            return self.reply(502, {"error": "服务不可达或响应格式不正确，请检查终端启动参数。"})
        return self.reply(200, {"text": transcript})


def create_server(port, service):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.service = service
    return server


def main():
    parser = argparse.ArgumentParser(description="在本机运行 RayVoice 中文语音工作台")
    parser.add_argument("--port", type=int, default=8765, help="本机监听端口（默认 8765）")
    parser.add_argument("--asr-base-url", type=asr_base, help="兼容服务的 API 根地址，例如 http://127.0.0.1:8000/v1")
    parser.add_argument("--model", default="whisper-1", help="服务端部署的语音识别模型名称")
    options = parser.parse_args()
    if not 1 <= options.port <= 65535 or not options.model.strip() or any(ord(c) < 32 for c in options.model):
        parser.error("请检查端口和模型名。")
    service = Service(options.asr_base_url, options.model, os.environ.get("RAYVOICE_ASR_KEY", "") if options.asr_base_url else "")
    try:
        server = create_server(options.port, service)
    except OSError as exc:
        parser.exit(1, f"工作台无法监听本机端口（{exc.strerror}），可用 --port 指定其他端口。\n")
    with server:
        print(f"RayVoice 中文语音工作台  http://127.0.0.1:{options.port}  按 Ctrl+C 退出。", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
