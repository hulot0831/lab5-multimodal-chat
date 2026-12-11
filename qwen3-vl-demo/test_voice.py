# -*- coding: utf-8 -*-
"""步骤 3.3：语音转文字接口测试。

说明：真人麦克风录音需要人工完成，本脚本默认不自动录音。
可用 `python test_voice.py 音频.wav` 对已有音频做接口链路验证。
"""
import os
import sys
import time

import requests

BASE = os.getenv("BASE_URL", "http://localhost:5001")


def transcribe(path):
    with open(path, "rb") as fh:
        start = time.time()
        r = requests.post(f"{BASE}/api/voice-to-text", files={"audio": fh}, timeout=300)
    body = r.json()
    elapsed = round(time.time() - start, 2)
    print("HTTP", r.status_code, f"端到端 {elapsed} 秒，返回：", body)
    return r.status_code, body


def record_with_pyaudio(seconds=3, out="test_voice.wav"):
    """可选：本机安装 pyaudio 时可用（macOS 无 Homebrew 时通常不可用）。"""
    import pyaudio
    import wave

    p = pyaudio.PyAudio()
    stream = p.open(
        format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=1024
    )
    print(f"开始录音（{seconds} 秒）...")
    frames = [stream.read(1024) for _ in range(int(16000 / 1024 * seconds))]
    stream.stop_stream()
    stream.close()
    p.terminate()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(p.get_sample_size(pyaudio.paInt16))
        wf.setframerate(16000)
        wf.writeframes(b"".join(frames))
    print("录音结束：", out)
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        try:
            path = record_with_pyaudio()
        except Exception as exc:
            print("无法自动录音（需要 pyaudio 和麦克风权限）：", exc)
            print("请使用浏览器录音，或执行：python test_voice.py <已有音频文件>")
            sys.exit(2)
    code, body = transcribe(path)
    sys.exit(0 if code == 200 and not body.get("error") else 1)
