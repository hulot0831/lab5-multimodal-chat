# -*- coding: utf-8 -*-
"""步骤 3.2：图片上传 + 文本请求接口测试。"""
import os
import sys

import requests

BASE = os.getenv("BASE_URL", "http://localhost:5001")
IMG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_images")


def post(prompt, image_path=None, size="tiny", timeout=300):
    data = {"prompt": prompt, "image_size": size}
    files = None
    if image_path:
        files = {"image": open(image_path, "rb")}
    try:
        return requests.post(f"{BASE}/api/query", data=data, files=files, timeout=timeout)
    finally:
        if files:
            files["image"].close()


def main():
    failures = []

    r = post("你好，请用一句话介绍你自己", None)
    body = r.json()
    print("文本对话 HTTP", r.status_code, "耗时", body.get("response_time"), "秒")
    print("回答：", (body.get("response") or body.get("error") or "")[:120])
    if r.status_code != 200 or "error" in body:
        failures.append("文本对话失败")

    for name in ["test_sign.jpg", "test_sign.png"]:
        path = os.path.join(IMG_DIR, name)
        r = post("描述这张图片的内容", path, "tiny")
        body = r.json()
        print(f"{name} HTTP", r.status_code, "耗时", body.get("response_time"), "秒")
        print("回答：", (body.get("response") or body.get("error") or "")[:120])
        if r.status_code != 200 or "error" in body:
            failures.append(f"{name} 图片问答失败")

    print("\n结果：", "全部通过" if not failures else "失败 " + "; ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
