# -*- coding: utf-8 -*-
"""步骤 4.3：推理模式单次测试。

用法（每种模式需先按对应参数重启 llama-server）：
  python test_model_selection.py "GPU加速（-ngl 99）"
  python test_model_selection.py "纯CPU（-ngl 0）"

macOS/Apple Silicon 下 -ngl 99 使用 Metal GPU，-ngl 0 为纯 CPU；
没有 NVIDIA 显卡，因此以进程内存代替显存指标。
"""
import csv
import os
import sys
import time
from datetime import datetime

import psutil
import requests

BASE = os.getenv("BASE_URL", "http://localhost:5001")
HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE = os.path.join(HERE, "test_images", "test_dashboard.jpg")
RESULT_DIR = os.path.abspath(os.path.join(HERE, "..", "lab5-evidence", "results"))
os.makedirs(RESULT_DIR, exist_ok=True)
CSV_PATH = os.path.join(RESULT_DIR, "model_selection.csv")


def llama_mem():
    total = 0.0
    for p in psutil.process_iter(["name", "cmdline"]):
        cmd = " ".join(p.info["cmdline"] or [])
        if "llama-server" in (p.info["name"] or "") or "llama-server" in cmd:
            try:
                total += p.memory_info().rss / 1024 / 1024
            except psutil.Error:
                pass
    return round(total, 1)


def query(prompt="用一句话描述图片的主要内容", size="medium", timeout=600):
    with open(IMAGE, "rb") as fh:
        start = time.time()
        r = requests.post(
            f"{BASE}/api/query",
            data={"prompt": prompt, "image_size": size},
            files={"image": fh},
            timeout=timeout,
        )
        e2e = round(time.time() - start, 2)
    body = r.json()
    return body, e2e


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "未标注模式"
    runs = int(os.getenv("RUNS", "3"))
    print("推理模式：", mode)
    print("预热一次（不计入统计）…")
    try:
        query()
    except Exception as exc:
        print("预热失败：", exc)

    rows = []
    for i in range(runs):
        body, e2e = query()
        ok = "error" not in body
        rows.append(
            {
                "mode": mode,
                "run": i + 1,
                "response_time": body.get("response_time"),
                "e2e": e2e,
                "llama_mem_mb": llama_mem(),
                "cpu_percent": psutil.cpu_percent(interval=0.5),
                "success": ok,
                "answer_chars": len(body.get("response", "")),
                "answer": (body.get("response") or body.get("error") or "")[:100],
            }
        )
        print(f"  第{i + 1}次：{body.get('response_time')}s 端到端 {e2e}s")
        print("  回答：", rows[-1]["answer"])

    write_header = not os.path.exists(CSV_PATH)
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) + ["tested_at"])
        if write_header:
            writer.writeheader()
        for row in rows:
            row["tested_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            writer.writerow(row)

    times = [r["response_time"] for r in rows if r["response_time"]]
    if times:
        print(f"\n{mode} 平均响应时间：{sum(times) / len(times):.2f} 秒（{len(times)} 次）")
    print("CSV 已追加：", CSV_PATH)


if __name__ == "__main__":
    main()
