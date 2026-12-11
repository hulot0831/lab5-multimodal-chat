# -*- coding: utf-8 -*-
"""步骤 6：细粒度视觉问答对比（普通问答 vs 视觉 Agent）。

普通问答显式传 image_size=medium（手册示例脚本未传，会默认 tiny，不能作为公平对比）。
"""
import csv
import json
import os
import re
import sys
import time
from datetime import datetime

import requests

BASE = os.getenv("AGENT_BASE", "http://localhost:5002")
HERE = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(HERE, "test_images")
RESULT_DIR = os.path.abspath(os.path.join(HERE, "..", "lab5-evidence", "results"))
os.makedirs(RESULT_DIR, exist_ok=True)
PLAIN_SIZE = os.getenv("PLAIN_SIZE", "medium")


def ask(url, image, question, size=None):
    data = {"prompt": question}
    if size:
        data["image_size"] = size
    with open(image, "rb") as fh:
        start = time.time()
        r = requests.post(
            url, data=data, files={"image": fh}, timeout=600
        )
        elapsed = round(time.time() - start, 2)
    try:
        body = r.json()
    except Exception:
        body = {"error": f"HTTP {r.status_code}: {r.text[:200]}"}
    return body, elapsed


def judge(answer, expected):
    text = (answer or "").strip()
    if not text:
        return False
    compact = re.sub(r"\s+", "", text)
    if expected == "6":
        return bool(re.search(r"(?<!\d)6(?!\d)", compact))
    if expected.isdigit():
        return expected in re.sub(r"\D", "", compact)
    if expected.startswith("021-"):
        digits = re.sub(r"\D", "", expected)
        return digits in re.sub(r"\D", "", compact)
    if expected == "蓝色":
        colors = re.findall(r"红色|蓝色|绿色", compact)
        return bool(colors) and colors[-1] == "蓝色"
    return expected.replace(" ", "") in compact


def main():
    with open(os.path.join(IMG_DIR, "ground_truth.json"), encoding="utf-8") as fh:
        cases = json.load(fh)["questions"]

    rows = []
    for case in cases:
        image = os.path.join(IMG_DIR, case["image"])
        print(f"\n[{case['id']}] {case['question']}（标准答案：{case['expected']}）")
        base, t_base = ask(f"{BASE}/api/query", image, case["question"], size=PLAIN_SIZE)
        if "error" in base:
            print("  普通问答错误：", base["error"])
        else:
            print(f"  普通问答（{PLAIN_SIZE}, {t_base}s）：{base.get('response', '')[:160]}")

        agent, t_agent = ask(f"{BASE}/api/agent_query", image, case["question"])
        actions = [s.get("action", {}).get("action") for s in agent.get("trace", [])]
        print(
            f"  Agent（{t_agent}s，{len(actions)} 轮，模型调用 {agent.get('model_calls')} 次）："
            f"{(agent.get('answer') or agent.get('error') or '')[:160]}"
        )
        print("  工具轨迹：", actions, "备注：", agent.get("note", ""))

        base_answer = base.get("response", "")
        agent_answer = agent.get("answer", "")
        rows.append(
            {
                "id": case["id"],
                "image": case["image"],
                "question": case["question"],
                "expected": case["expected"],
                "plain_size": PLAIN_SIZE,
                "plain_answer": base_answer,
                "plain_time": t_base,
                "plain_correct": judge(base_answer, case["expected"]),
                "agent_answer": agent_answer,
                "agent_time": t_agent,
                "agent_steps": len(actions),
                "agent_model_calls": agent.get("model_calls"),
                "agent_actions": json.dumps(actions, ensure_ascii=False),
                "agent_note": agent.get("note", ""),
                "agent_correct": judge(agent_answer, case["expected"]),
                "agent_error": agent.get("error", ""),
            }
        )

    n = len(rows)
    summary = {
        "plain_accuracy": round(sum(r["plain_correct"] for r in rows) / n * 100, 1),
        "agent_accuracy": round(sum(r["agent_correct"] for r in rows) / n * 100, 1),
        "plain_avg_time": round(sum(r["plain_time"] for r in rows) / n, 2),
        "agent_avg_time": round(sum(r["agent_time"] for r in rows) / n, 2),
        "agent_avg_steps": round(sum(r["agent_steps"] for r in rows) / n, 2),
        "agent_failures": sum(1 for r in rows if r["agent_error"]),
        "cases": n,
    }
    print("\n汇总：", json.dumps(summary, ensure_ascii=False, indent=2))

    with open(os.path.join(RESULT_DIR, "agent_compare.json"), "w", encoding="utf-8") as fh:
        json.dump({"summary": summary, "rows": rows}, fh, ensure_ascii=False, indent=2)
    with open(
        os.path.join(RESULT_DIR, "agent_compare.csv"), "w", newline="", encoding="utf-8"
    ) as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) + ["tested_at"])
        writer.writeheader()
        for row in rows:
            row["tested_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            writer.writerow(row)
    print("结果已保存到", RESULT_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
