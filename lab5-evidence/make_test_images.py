# -*- coding: utf-8 -*-
"""生成细粒度视觉评测图片（小字、小目标、表格），并记录标准答案。"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "qwen3-vl-demo",
    "test_images",
)
os.makedirs(OUT, exist_ok=True)
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def font(size):
    return ImageFont.truetype(FONT, size)


def make_sign():
    img = Image.new("RGB", (1600, 1200), (247, 243, 234))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1600, 210], fill=(32, 78, 121))
    d.text((70, 55), "晨光便利店", font=font(96), fill=(255, 255, 255))
    d.text((1080, 96), "24H", font=font(56), fill=(255, 214, 102))
    d.text((80, 300), "营业时间  07:00 - 23:00", font=font(52), fill=(40, 40, 40))
    d.text((80, 400), "本店支持 现金 / 微信 / 支付宝", font=font(44), fill=(70, 70, 70))
    d.rectangle([80, 520, 1520, 560], fill=(210, 220, 230))
    d.text((80, 620), "今日推荐：现磨豆浆、茶叶蛋、饭团", font=font(40), fill=(60, 60, 60))
    d.text((80, 720), "门店地址：海州市文澜路 88 号一层", font=font(36), fill=(80, 80, 80))
    # 右下角小字（tiny/medium 下容易糊掉）
    d.text((980, 1120), "电话：021-6888 1234", font=font(26), fill=(95, 95, 95))
    d.text((80, 1130), "店长：李敏    投诉电话：021-6888 5678", font=font(20), fill=(130, 130, 130))
    path = os.path.join(OUT, "test_sign.png")
    img.save(path)
    img.convert("RGB").save(os.path.join(OUT, "test_sign.jpg"), quality=92)
    return path


def make_dashboard():
    img = Image.new("RGB", (1600, 1200), (238, 242, 247))
    d = ImageDraw.Draw(img)
    d.text((70, 50), "设备控制面板", font=font(72), fill=(28, 38, 55))
    # 左侧三个大色块，第二个为蓝色
    colors = [((214, 59, 59), "A"), ((47, 111, 237), "B"), ((46, 160, 92), "C")]
    for i, (color, label) in enumerate(colors):
        x = 80 + i * 210
        d.rounded_rectangle([x, 220, x + 170, 390], radius=14, fill=color)
        d.text((x + 70, 280), label, font=font(56), fill=(255, 255, 255))
    d.text((80, 430), "左侧为三个指示灯", font=font(26), fill=(90, 100, 115))
    # 红色小按钮 6 个，灰色干扰按钮 5 个
    d.text((80, 560), "按钮区（统计红色小按钮数量）", font=font(34), fill=(50, 60, 75))
    positions = [
        (110, 660, (214, 59, 59)), (310, 660, (150, 156, 166)),
        (510, 660, (214, 59, 59)), (710, 660, (214, 59, 59)),
        (910, 660, (150, 156, 166)), (1110, 660, (214, 59, 59)),
        (1310, 660, (150, 156, 166)), (210, 830, (150, 156, 166)),
        (410, 830, (214, 59, 59)), (610, 830, (150, 156, 166)),
        (810, 830, (150, 156, 166)), (1010, 830, (214, 59, 59)),
    ]
    for x, y, color in positions:
        d.ellipse([x, y, x + 38, y + 38], fill=color, outline=(255, 255, 255), width=3)
    d.text((80, 1050), "维护提示：红色按钮代表启用，灰色按钮代表停用。", font=font(24), fill=(110, 116, 128))
    d.text((80, 1110), "设备编号：DEV-2026-0451", font=font(22), fill=(130, 136, 148))
    path = os.path.join(OUT, "test_dashboard.png")
    img.save(path)
    img.convert("RGB").save(os.path.join(OUT, "test_dashboard.jpg"), quality=92)
    return path


def make_label():
    img = Image.new("RGB", (1600, 1200), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((70, 50), "产品检测记录表", font=font(72), fill=(24, 34, 50))
    d.text((70, 150), "批次：B2026-1208    检验员：王工", font=font(30), fill=(80, 90, 105))
    rows = [
        ["序号", "检测值", "单位", "结论"],
        ["1", "12.4", "mm", "合格"],
        ["2", "38.9", "mm", "合格"],
        ["3", "47.6", "mm", "合格"],
        ["4", "5.2", "mm", "复检"],
    ]
    x0, y0, w, h = 80, 240, 360, 110
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            x, y = x0 + c * w, y0 + r * h
            d.rectangle([x, y, x + w, y + h], outline=(90, 100, 115), width=2)
            d.text((x + 20, y + 28), value, font=font(36), fill=(30, 40, 55))
    d.text((80, 860), "备注：检测值单位为毫米，超过 50.0 需复检。", font=font(28), fill=(80, 90, 105))
    d.text((80, 930), "检测标准：Q/CM 2026-11", font=font(24), fill=(110, 120, 135))
    d.text((1180, 1120), "签发日期：2026-12-08", font=font(20), fill=(140, 145, 155))
    path = os.path.join(OUT, "test_label.png")
    img.save(path)
    img.convert("RGB").save(os.path.join(OUT, "test_label.jpg"), quality=92)
    return path


if __name__ == "__main__":
    paths = [make_sign(), make_dashboard(), make_label()]
    truth = {
        "questions": [
            {
                "id": 1,
                "image": "test_sign.jpg",
                "question": "图片右下角小字写的是什么？",
                "expected": "电话：021-6888 1234",
            },
            {
                "id": 2,
                "image": "test_dashboard.jpg",
                "question": "图中有几个红色小按钮？",
                "expected": "6",
            },
            {
                "id": 3,
                "image": "test_sign.jpg",
                "question": "招牌上的电话号码是多少？",
                "expected": "021-6888 1234",
            },
            {
                "id": 4,
                "image": "test_dashboard.jpg",
                "question": "左侧第二个物体的颜色？",
                "expected": "蓝色",
            },
            {
                "id": 5,
                "image": "test_label.jpg",
                "question": "表格中序号3那一行的检测值是多少？",
                "expected": "47.6",
            },
        ]
    }
    with open(os.path.join(OUT, "ground_truth.json"), "w", encoding="utf-8") as fh:
        json.dump(truth, fh, ensure_ascii=False, indent=2)
    print("生成完成：")
    for p in paths:
        print(" ", p)
