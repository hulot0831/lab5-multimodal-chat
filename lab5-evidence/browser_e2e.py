# -*- coding: utf-8 -*-
"""浏览器端到端验证：图片预览、文本/图片问答、错误提示、异步、Agent trace。"""
import os
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMG = os.path.join(ROOT, "qwen3-vl-demo", "test_images")
SHOTS = os.path.join(HERE, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

BASE = "http://127.0.0.1:5001"
AGENT = "http://127.0.0.1:5002"


def wait_text(page, selector, needle, timeout=180000):
    page.wait_for_function(
        "([sel, text]) => document.querySelector(sel) && document.querySelector(sel).textContent.includes(text)",
        arg=[selector, needle],
        timeout=timeout,
    )


def main():
    results = []
    console_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chrome")
        page = browser.new_page(viewport={"width": 1280, "height": 1100})
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )

        # ---------- 基础应用 ----------
        page.goto(BASE, wait_until="networkidle")
        page.screenshot(path=os.path.join(SHOTS, "base-01-home.png"), full_page=True)
        wait_text(page, "#service-status", "服务正常", timeout=15000)
        results.append(("基础页加载", True, page.inner_text("#service-status")))

        page.set_input_files("#image-upload", os.path.join(IMG, "test_sign.jpg"))
        page.wait_for_selector("#preview:not([hidden])", timeout=10000)
        preview_visible = page.is_visible("#preview")
        results.append(("图片预览", preview_visible, page.inner_text("#file-name")))
        page.select_option("#image-size", "medium")
        page.fill("#user-prompt", "图片右下角小字写的是什么？")
        page.screenshot(path=os.path.join(SHOTS, "base-02-image-selected.png"), full_page=True)
        page.click("#send-btn")
        wait_text(page, "#ai-response", "021", timeout=180000)
        answer = page.inner_text("#ai-response")
        meta = page.inner_text("#meta")
        page.screenshot(path=os.path.join(SHOTS, "base-03-image-answer.png"), full_page=True)
        results.append(("图片问答", "021-6888" in answer.replace(" ", ""), meta))

        # 无输入错误提示
        page.set_input_files("#image-upload", [])
        page.fill("#user-prompt", "")
        page.click("#send-btn")
        wait_text(page, "#error-box", "请输入文本或上传图片", timeout=10000)
        page.screenshot(path=os.path.join(SHOTS, "base-04-empty-error.png"), full_page=True)
        results.append(("空输入提示", page.is_visible("#error-box"), page.inner_text("#error-box")))

        # 非图片文件错误提示
        bad = os.path.join(SHOTS, "not_image.txt")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("not an image")
        page.set_input_files("#image-upload", bad)
        wait_text(page, "#error-box", "仅支持JPG/PNG", timeout=10000)
        results.append(("非图片前端拦截", page.is_visible("#error-box"), page.inner_text("#error-box")))

        # 异步处理
        page.set_input_files("#image-upload", os.path.join(IMG, "test_dashboard.jpg"))
        page.fill("#user-prompt", "用一句话描述这张图片的主要内容")
        page.click("#async-btn")
        wait_text(page, "#async-state", "completed", timeout=300000)
        page.screenshot(path=os.path.join(SHOTS, "base-05-async-completed.png"), full_page=True)
        results.append(("异步 processing→completed", True, page.inner_text("#async-state")))

        # ---------- Agent 应用 ----------
        page.goto(AGENT, wait_until="networkidle")
        page.screenshot(path=os.path.join(SHOTS, "agent-01-home.png"), full_page=True)
        page.set_input_files("#image-upload", os.path.join(IMG, "test_sign.jpg"))
        page.select_option("#image-size", "medium")
        page.check("#agent-mode")
        page.fill("#user-prompt", "图片右下角小字写的是什么？")
        page.click("#send-btn")
        page.wait_for_selector("#agent-trace:not([hidden])", timeout=180000)
        wait_text(page, "#ai-response", "电话", timeout=180000)
        trace = page.inner_text("#agent-trace")
        answer = page.inner_text("#ai-response")
        meta = page.inner_text("#meta")
        page.screenshot(path=os.path.join(SHOTS, "agent-02-trace-answer.png"), full_page=True)
        results.append(("Agent 工具轨迹", "crop_zoom" in trace, trace[:160]))
        results.append(("Agent 电话识别", "021-6888" in answer.replace(" ", ""), meta))

        # Agent 无图错误
        page.set_input_files("#image-upload", [])
        page.click("#send-btn")
        wait_text(page, "#error-box", "视觉 Agent 模式需要同时提供图片和问题", timeout=10000)
        page.screenshot(path=os.path.join(SHOTS, "agent-03-no-image-error.png"), full_page=True)
        results.append(("Agent 无图提示", page.is_visible("#error-box"), page.inner_text("#error-box")))

        browser.close()

    print("\n===== 浏览器验证结果 =====")
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {str(detail)[:180]}")
    if console_errors:
        print("\n控制台错误：")
        for err in console_errors[:10]:
            print(" -", err)
    print("\n截图目录：", SHOTS)
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
