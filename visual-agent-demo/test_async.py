# -*- coding: utf-8 -*-
"""步骤 6.1：异步处理测试，验证 processing -> completed。"""
import json
import os
import time

import requests

BASE = os.getenv("BASE_URL", "http://localhost:5001")
HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE = os.path.join(HERE, "test_images", "test_sign.jpg")
EVID = os.path.abspath(os.path.join(HERE, "..", "lab5-evidence", "results"))
os.makedirs(EVID, exist_ok=True)


def main():
    with open(IMAGE, "rb") as fh:
        start = time.time()
        r = requests.post(
            f"{BASE}/generate_async",
            data={"prompt": "详细分析图片的构图和色彩", "image_size": "small"},
            files={"image": fh},
            timeout=30,
        )
    submit = r.json()
    print("提交返回：", submit)
    task_id = submit.get("task_id")
    if not task_id:
        raise SystemExit("未拿到 task_id")

    states = []
    deadline = time.time() + 300
    while time.time() < deadline:
        task = requests.get(f"{BASE}/get_async_result/{task_id}", timeout=10).json()
        state = task.get("status")
        if not states or states[-1] != state:
            states.append(state)
            print(f"  {round(time.time() - start, 2)}s -> {state}")
        if state in ("completed", "failed"):
            break
        time.sleep(0.5)

    print("最终：", json.dumps(task, ensure_ascii=False)[:500])
    result = {
        "task_id": task_id,
        "states": states,
        "final_status": task.get("status"),
        "elapsed": round(time.time() - start, 2),
        "result_chars": len(task.get("result", "")),
        "pass": task.get("status") == "completed" and "processing" in states,
    }
    out = os.path.join(EVID, "async_result.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print("结果：", "PASS" if result["pass"] else "FAIL", "保存：", out)


if __name__ == "__main__":
    main()
