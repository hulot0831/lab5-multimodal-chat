# -*- coding: utf-8 -*-
"""步骤 4.1：图片 + 语音联合流程测试。

默认使用已有音频文件（真人麦克风录音需人工完成）：
  python test_voice_image_flow.py 你的录音.wav test_images/test_sign.jpg
"""
import os
import sys

import requests

BASE = os.getenv("BASE_URL", "http://localhost:5001")
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if len(sys.argv) < 2:
        print("用法：python test_voice_image_flow.py <录音文件> [图片路径]")
        print("说明：浏览器可直接完成“录音→转写→联合问答”，本脚本用于已有音频的自动验证。")
        return 2
    audio = sys.argv[1]
    image = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "test_images", "test_sign.jpg")

    with open(audio, "rb") as fh:
        r = requests.post(f"{BASE}/api/voice-to-text", files={"audio": fh}, timeout=300)
    voice = r.json()
    print("第一步 语音转文字：", voice)
    text = voice.get("text")
    if not text:
        return 1

    with open(image, "rb") as fh:
        r = requests.post(
            f"{BASE}/api/query",
            data={"prompt": text, "image_size": "small"},
            files={"image": fh},
            timeout=300,
        )
    body = r.json()
    print("第三步 多模态联合响应：", body)
    return 0 if "response" in body else 1


if __name__ == "__main__":
    sys.exit(main())
