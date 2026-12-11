# -*- coding: utf-8 -*-
"""步骤 4.2：四种图片尺寸的性能测试。

资源监测覆盖 Flask 与 llama-server 两个进程（不只是发送请求的测试脚本）。
"""
import csv
import os
import threading
import time
from datetime import datetime

import psutil
import requests

BASE = os.getenv("BASE_URL", "http://localhost:5001")
HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE = os.getenv("TEST_IMAGE", os.path.join(HERE, "test_images", "test_sign.jpg"))
RESULT_DIR = os.path.abspath(os.path.join(HERE, "..", "lab5-evidence", "results"))
os.makedirs(RESULT_DIR, exist_ok=True)
CSV_PATH = os.path.join(RESULT_DIR, "size_options.csv")


def target_processes():
    procs = []
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            cmd = " ".join(p.info["cmdline"] or [])
            name = p.info["name"] or ""
            if name in ("zsh", "bash", "sh", "login"):
                continue
            if "llama-server" in name or "llama-server" in cmd:
                procs.append(("llama", p))
            elif "app.py" in cmd and "python" in cmd.lower() and p.cwd() == HERE:
                procs.append(("flask", p))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return procs


class Monitor(threading.Thread):
    def __init__(self, interval=0.25):
        super().__init__(daemon=True)
        self.interval = interval
        self.stop_event = threading.Event()
        self.peak = {"total": 0.0, "flask": 0.0, "llama": 0.0}
        self.cpu_samples = []

    def run(self):
        procs = target_processes()
        for _, p in procs:
            try:
                p.cpu_percent(None)
            except Exception:
                pass
        while not self.stop_event.is_set():
            total_mem = 0.0
            total_cpu = 0.0
            per_kind = {"flask": 0.0, "llama": 0.0}
            for kind, p in procs:
                try:
                    mem = p.memory_info().rss / 1024 / 1024
                    cpu = p.cpu_percent(None)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                total_mem += mem
                total_cpu += cpu
                per_kind[kind] += mem
            self.peak["total"] = max(self.peak["total"], total_mem)
            self.peak["flask"] = max(self.peak["flask"], per_kind["flask"])
            self.peak["llama"] = max(self.peak["llama"], per_kind["llama"])
            self.cpu_samples.append(total_cpu)
            self.stop_event.wait(self.interval)

    def stop(self):
        self.stop_event.set()
        self.join(timeout=3)

    @property
    def cpu_avg(self):
        return sum(self.cpu_samples) / len(self.cpu_samples) if self.cpu_samples else 0.0

    @property
    def cpu_peak(self):
        return max(self.cpu_samples) if self.cpu_samples else 0.0


def request_size(size, timeout=300):
    with open(IMAGE, "rb") as fh:
        data = {"prompt": "用一句话描述这张图片的主要内容", "image_size": size}
        start = time.time()
        r = requests.post(
            f"{BASE}/api/query", data=data, files={"image": fh}, timeout=timeout
        )
        e2e = round(time.time() - start, 2)
    body = r.json()
    return r.status_code, body, e2e


def run(size, monitor):
    monitor.stop_event.clear()
    monitor.cpu_samples.clear()
    monitor.peak = {"total": 0.0, "flask": 0.0, "llama": 0.0}
    thread = threading.Thread(target=monitor.run, daemon=True)
    thread.start()
    try:
        code, body, e2e = request_size(size)
    finally:
        monitor.stop_event.set()
        thread.join(timeout=3)
    ok = code == 200 and "error" not in body
    answer = body.get("response", body.get("error", ""))
    return {
        "size": size,
        "resolution": "x".join(map(str, body.get("resolution") or [])),
        "response_time": body.get("response_time"),
        "e2e": e2e,
        "answer_chars": len(answer),
        "mem_total_peak": round(monitor.peak["total"], 1),
        "mem_flask_peak": round(monitor.peak["flask"], 1),
        "mem_llama_peak": round(monitor.peak["llama"], 1),
        "cpu_avg": round(monitor.cpu_avg, 1),
        "cpu_peak": round(monitor.cpu_peak, 1),
        "success": ok,
        "answer": answer[:120],
    }


def main():
    print("目标进程：")
    for kind, p in target_processes():
        print(f"  {kind}: pid={p.pid} {p.info['name']}")
    print("预热一次请求（不同提示词，避免 KV 缓存影响首次计时）…")
    try:
        with open(IMAGE, "rb") as fh:
            requests.post(
                f"{BASE}/api/query",
                data={"prompt": "请只回复：预热完成", "image_size": "small"},
                files={"image": fh},
                timeout=300,
            )
    except Exception as exc:
        print("预热失败：", exc)

    results = []
    for size in ["tiny", "small", "medium", "large"]:
        print(f"\n测试 {size} …")
        try:
            res = run(size, Monitor())
        except Exception as exc:
            res = {
                "size": size,
                "resolution": "",
                "response_time": None,
                "e2e": None,
                "answer_chars": 0,
                "mem_total_peak": 0,
                "mem_flask_peak": 0,
                "mem_llama_peak": 0,
                "cpu_avg": 0,
                "cpu_peak": 0,
                "success": False,
                "answer": f"异常：{exc}",
            }
        results.append(res)
        print(
            f"  {size}: {res['response_time']}s 端到端 {res['e2e']}s "
            f"内存峰值 {res['mem_total_peak']}MB CPU均值 {res['cpu_avg']}% "
            f"成功={res['success']}"
        )
        print("  回答：", res["answer"])

    write_header = not os.path.exists(CSV_PATH)
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as fh:
        fields = list(results[0].keys()) + ["tested_at"]
        writer = csv.DictWriter(fh, fieldnames=fields)
        if write_header:
            writer.writeheader()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for res in results:
            res = dict(res)
            res["tested_at"] = now
            writer.writerow(res)
    print("\nCSV 已追加：", CSV_PATH)


if __name__ == "__main__":
    main()
