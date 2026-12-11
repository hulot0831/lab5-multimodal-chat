# -*- coding: utf-8 -*-
"""生成实验报告用架构图与 Agent 循环图（PIL，避免外部绘图依赖）。"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def f(size, bold=False):
    # Hiragino Sans GB.ttc 索引 0/1 分别为常规/粗体
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)


def box(draw, xy, title, lines, fill, outline, title_size=26, body_size=20):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=16, fill=fill, outline=outline, width=3)
    draw.text((x1 + 20, y1 + 16), title, font=f(title_size, True), fill=(28, 42, 66))
    y = y1 + 58
    for line in lines:
        draw.text((x1 + 20, y), line, font=f(body_size), fill=(55, 68, 88))
        y += body_size + 14


def arrow(draw, start, end, color=(80, 100, 135), width=4, label=None):
    draw.line([start, end], fill=color, width=width)
    # 箭头
    x1, y1 = start
    x2, y2 = end
    if abs(x2 - x1) >= abs(y2 - y1):
        direction = 1 if x2 > x1 else -1
        pts = [(x2, y2), (x2 - 16 * direction, y2 - 9), (x2 - 16 * direction, y2 + 9)]
    else:
        direction = 1 if y2 > y1 else -1
        pts = [(x2, y2), (x2 - 9, y2 - 16 * direction), (x2 + 9, y2 - 16 * direction)]
    draw.polygon(pts, fill=color)
    if label:
        mx, my = (x1 + x2) // 2, (y1 + y2) // 2
        draw.text((mx - 28, my - 30), label, font=f(16), fill=color)


def architecture():
    img = Image.new("RGB", (1520, 860), (247, 249, 253))
    d = ImageDraw.Draw(img)
    d.text((50, 22), "Qwen3-VL 多模态交互系统架构", font=f(34, True), fill=(24, 38, 62))

    box(
        d,
        (50, 90, 400, 800),
        "浏览器前端",
        [
            "图片选择与预览",
            "（JPG/PNG，≤10MB）",
            "",
            "MediaRecorder 录音",
            "（WebM/MP4）",
            "",
            "文本框与结果展示",
            "图片尺寸：tiny/small/",
            "medium/large",
            "",
            "Agent 模式开关",
            "工具轨迹与缩略图展示",
        ],
        (235, 243, 255),
        (120, 160, 225),
    )

    box(
        d,
        (490, 90, 1010, 470),
        "Flask 后端（基础 :5001）",
        [
            "手册默认端口：5000",
            "/api/query：文本/图片问答",
            "/api/voice-to-text：Whisper 识别",
            "Pillow：校验并缩放图片",
            "（tiny 250 / small 512 /",
            "  medium 768 / large 1024）",
            "requests：组装多模态请求",
            "/generate_async + 轮询接口",
            "错误处理：400/500/504",
        ],
        (238, 250, 242),
        (96, 168, 122),
    )

    box(
        d,
        (490, 510, 1010, 800),
        "Flask 后端（延伸 :5002）",
        [
            "手册默认端口：5001",
            "Agent 循环：模型决策 → 工具",
            "→ 回灌图像 → 再决策",
            "tools.py：crop_zoom /",
            "grid_overlay / enhance",
            "最多 3 轮，超限回退直接回答",
            "返回 answer + trace + model_calls",
        ],
        (255, 248, 232),
        (206, 158, 76),
    )

    box(
        d,
        (1100, 90, 1470, 470),
        "llama.cpp llama-server :8080",
        [
            "OpenAI 兼容接口",
            "/v1/chat/completions",
            "",
            "Qwen3-VL-2B-Instruct",
            "Q4_K_M GGUF（约 1.03GB）",
            "mmproj-F16（约 0.78GB）",
            "",
            "-ngl 99（Metal GPU）",
            "-c 4096  --jinja",
        ],
        (250, 238, 246),
        (152, 116, 178),
    )

    box(
        d,
        (1100, 510, 1470, 800),
        "视觉工具（PIL）",
        [
            "crop_zoom：裁剪+放大",
            "  含上下文扩展与长边限制",
            "grid_overlay：0~1000 网格",
            "enhance：锐化/对比度",
            "",
            "输入输出均为 PIL 图像，",
            "坐标统一 0~1000 归一化",
        ],
        (240, 244, 250),
        (120, 140, 170),
    )

    arrow(d, (400, 250), (490, 250), label="表单")
    arrow(d, (1010, 250), (1100, 250), label="Base64")
    arrow(d, (1100, 330), (1010, 330), color=(150, 120, 175), label="JSON")
    arrow(d, (400, 650), (490, 650), label="请求")
    # 延伸后端同样调用 llama-server，而不只执行本地视觉工具
    d.line([(1010, 560), (1060, 560), (1060, 430)], fill=(150, 120, 175), width=4)
    arrow(d, (1060, 430), (1100, 430), color=(150, 120, 175))
    arrow(d, (1010, 650), (1100, 650), color=(190, 150, 80), label="调用")
    arrow(d, (1100, 720), (1010, 720), color=(190, 150, 80), label="图像")

    path = os.path.join(OUT, "system_architecture.png")
    img.save(path)
    return path


def agent_loop():
    img = Image.new("RGB", (1440, 560), (248, 250, 254))
    d = ImageDraw.Draw(img)
    d.text((50, 24), "视觉 Agent 工具调用循环", font=f(34, True), fill=(24, 38, 62))

    box(d, (50, 120, 330, 420), "1. 原图输入", ["保留原始分辨率", "不预先缩小", "附用户问题"], (235, 243, 255), (120, 160, 225), 24, 19)
    box(d, (410, 120, 720, 420), "2. 模型决策", ["输出 JSON 动作", "crop_zoom", "grid_overlay", "enhance / final"], (250, 238, 246), (152, 116, 178), 24, 19)
    box(d, (800, 120, 1100, 420), "3. 执行工具", ["校验动作名与 bbox", "PIL 裁剪/放大/增强", "返回处理后图像"], (238, 250, 242), (96, 168, 122), 24, 19)
    box(d, (1180, 120, 1390, 420), "4. 回灌图像", ["替换当前视图", "进入下一轮决策"], (255, 248, 232), (206, 158, 76), 24, 19)

    arrow(d, (330, 270), (410, 270))
    arrow(d, (720, 270), (800, 270))
    arrow(d, (1100, 270), (1180, 270))
    # 循环箭头：从回灌回到模型决策
    d.line([(1285, 420), (1285, 490), (565, 490), (565, 420)], fill=(80, 100, 135), width=4)
    d.polygon([(565, 420), (556, 438), (574, 438)], fill=(80, 100, 135))
    d.text((820, 500), "继续决策（最多 3 轮）", font=f(20), fill=(80, 100, 135))

    d.rounded_rectangle((50, 470, 330, 545), radius=10, fill=(253, 236, 236), outline=(200, 110, 110), width=2)
    d.text((70, 486), "达到上限 / 重复动作", font=f(19, True), fill=(150, 40, 40))
    d.text((70, 514), "→ 直接回答（额外 1 次调用）", font=f(18), fill=(150, 40, 40))

    path = os.path.join(OUT, "agent_loop.png")
    img.save(path)
    return path


if __name__ == "__main__":
    print(architecture())
    print(agent_loop())
