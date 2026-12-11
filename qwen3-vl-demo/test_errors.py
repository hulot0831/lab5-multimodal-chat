# -*- coding: utf-8 -*-
"""步骤 6.2：错误处理测试（不含“关闭服务”类，需人工停进程）。"""
import json
import os
import sys

import requests

BASE = os.getenv("BASE_URL", "http://localhost:5001")
HERE = os.path.dirname(os.path.abspath(__file__))
EVID = os.path.abspath(os.path.join(HERE, "..", "lab5-evidence", "results"))
os.makedirs(EVID, exist_ok=True)


def case(name, expected, func):
    try:
        code, body = func()
    except Exception as exc:
        code, body = -1, {"exception": str(exc)}
    text = json.dumps(body, ensure_ascii=False)
    ok = expected in text
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: HTTP {code} {text[:180]}")
    return {"case": name, "expected": expected, "http": code, "body": text, "pass": ok}


def main():
    results = []
    def empty_request():
        r = requests.post(
            f"{BASE}/api/query", data={"prompt": "", "image_size": "tiny"}
        )
        return r.status_code, r.json()

    results.append(case("无图片+无文本", "请输入文本或上传图片", empty_request))

    txt_path = os.path.join(EVID, "not_image.txt")
    with open(txt_path, "w", encoding="utf-8") as fh:
        fh.write("this is not an image")

    def upload_txt():
        with open(txt_path, "rb") as fh:
            r = requests.post(
                f"{BASE}/api/query",
                data={"prompt": "描述图片", "image_size": "tiny"},
                files={"image": fh},
            )
        return r.status_code, r.json()

    results.append(case("上传非图片文件", "仅支持JPG/PNG格式图片", upload_txt))

    big_path = os.path.join(EVID, "big_11mb.jpg")
    if not os.path.exists(big_path):
        with open(big_path, "wb") as fh:
            fh.write(b"\xff\xd8" + os.urandom(11 * 1024 * 1024) + b"\xff\xd9")

    def upload_big():
        with open(big_path, "rb") as fh:
            r = requests.post(
                f"{BASE}/api/query",
                data={"prompt": "描述图片", "image_size": "tiny"},
                files={"image": fh},
            )
        return r.status_code, r.json()

    results.append(case("图片超过10MB", "图片大小限制10MB", upload_big))

    def bad_size():
        r = requests.post(
            f"{BASE}/api/query", data={"prompt": "你好", "image_size": "huge"}
        )
        return r.status_code, r.json()

    results.append(case("非法尺寸选项", "不支持的图片尺寸", bad_size))

    def no_audio():
        r = requests.post(f"{BASE}/api/voice-to-text")
        return r.status_code, r.json()

    results.append(case("语音接口无音频", "未收到音频数据", no_audio))

    out = os.path.join(EVID, "error_cases.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2)
    print("\n结果保存：", out)
    return 0 if all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
