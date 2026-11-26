"""在回环地址复跑合成普通话的真实模型转录，用于核对 local-asr.txt。

准备 ggml-tiny-q5_1.bin（来源 ggerganov/whisper.cpp）和 pywhispercpp==1.5.1。
在 macOS 上可用以下命令合成同一句话，其他系统可传入自行生成的 16 kHz 单声道 WAV。

say -v Tingting -o phrase.aiff '大家好，欢迎使用语音输入。今天的会议安排在下午三点。'
ffmpeg -i phrase.aiff -ar 16000 -ac 1 -c:a pcm_s16le phrase.wav
python docs/evals/artifacts/local_asr_probe.py ggml-tiny-q5_1.bin phrase.wav

模型仅从指定的已有文件加载。输出保留模型原始文本，供人工对照。
"""

import argparse
import hashlib
import http.client
import io
import json
import sys
import threading
import wave
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
from pywhispercpp.model import Model

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from app import Service, create_server


@contextmanager
def listen(server):
    with server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()


class ModelEndpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        if self.path != "/v1/audio/transcriptions" or not 0 < size <= len(self.server.fixture) + 4096:
            return self.send_error(400)
        header = f'Content-Type: {self.headers["Content-Type"]}\r\n\r\n'.encode()
        message = BytesParser(policy=policy.default).parsebytes(header + self.rfile.read(size))
        fields = {part.get_param("name", header="Content-Disposition"): part.get_payload(decode=True)
                  for part in message.iter_parts()}
        if fields.get("file") != self.server.fixture or fields.get("model") != b"tiny-q5_1":
            return self.send_error(400)
        with wave.open(io.BytesIO(fields["file"])) as file:
            pcm = np.frombuffer(file.readframes(file.getnframes()), dtype="<i2").astype(np.float32) / 32768
        text = "".join(segment.text for segment in self.server.recognizer.transcribe(pcm)).strip()
        body = json.dumps({"text": text}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def probe(port, route, data):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=95)
    try:
        connection.request("POST", route, data, {"Content-Type": "audio/wav", "Origin": f"http://127.0.0.1:{port}"})
        response = connection.getresponse()
        result = json.loads(response.read())
        if response.status != 200:
            raise RuntimeError(result["error"])
        return result
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description="复跑单个 WAV 的本机真实模型校验")
    parser.add_argument("model", type=Path, help="本地 ggml-tiny-q5_1.bin 路径")
    parser.add_argument("wav", type=Path, help="合成语音，16 kHz 单声道 16 位 PCM WAV")
    args = parser.parse_args()
    if not args.model.is_file():
        parser.error("找不到模型文件。")
    data = args.wav.read_bytes()
    with wave.open(io.BytesIO(data)) as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, 16000):
            parser.error("请先转换为 16 kHz 单声道 16 位 PCM WAV。")
    backend = HTTPServer(("127.0.0.1", 0), ModelEndpoint)
    backend.fixture = data
    backend.recognizer = Model(str(args.model.resolve()), language="zh", n_threads=2, print_progress=False,
                               print_realtime=False, print_timestamps=False, context_params={"use_gpu": False})
    with listen(backend) as upstream:
        service = Service(f"http://127.0.0.1:{upstream}/v1", "tiny-q5_1")
        with listen(create_server(0, service)) as port:
            result = {
                "wav_sha256": hashlib.sha256(data).hexdigest(),
                "model_sha256": hashlib.sha256(args.model.read_bytes()).hexdigest(),
                "analysis": probe(port, "/api/analyze", data),
                "transcription": probe(port, "/api/transcribe", data),
            }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
