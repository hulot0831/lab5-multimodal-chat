# -*- coding: utf-8 -*-
"""视觉 Agent 边界场景的确定性单元测试（不依赖真实模型）。"""
import base64
import io
import os
import sys
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app  # noqa: E402
import tools  # noqa: E402


def tiny_image_b64():
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), (200, 210, 220)).save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode()


class FakeResponse:
    def __init__(self, content):
        self._content = content

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


class SequencePost:
    def __init__(self, contents):
        self.contents = list(contents)
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        content = self.contents.pop(0) if self.contents else "已到达最终回答"
        return FakeResponse(content)


class TestParseAction(unittest.TestCase):
    def test_code_fence(self):
        action = app.parse_action('```json\n{"action": "final", "answer": "42"}\n```')
        self.assertEqual(action["action"], "final")
        self.assertEqual(action["answer"], "42")

    def test_extra_text(self):
        action = app.parse_action('思考一下 {"action": "enhance"} 完毕')
        self.assertEqual(action["action"], "enhance")

    def test_invalid_falls_back_final(self):
        action = app.parse_action("我不会 JSON")
        self.assertEqual(action["action"], "final")


class TestTools(unittest.TestCase):
    def setUp(self):
        self.img = Image.new("RGB", (1000, 800), (255, 255, 255))

    def test_crop_zoom_min_side(self):
        out = tools.crop_zoom(self.img, [100, 100, 200, 200])
        self.assertGreaterEqual(min(out.size), 448)

    def test_invalid_bbox(self):
        with self.assertRaises(ValueError):
            tools.crop_zoom(self.img, [500, 100, 400, 200])

    def test_bbox_too_small(self):
        with self.assertRaises(ValueError):
            tools.crop_zoom(self.img, [100, 100, 101, 101])

    def test_grid_and_enhance_keep_size(self):
        self.assertEqual(tools.grid_overlay(self.img, 20).size, self.img.size)
        self.assertEqual(tools.enhance(self.img).size, self.img.size)


class TestAgentLoop(unittest.TestCase):
    def test_step_limit_fallback(self):
        seq = SequencePost(
            [
                '{"action": "crop_zoom", "bbox": [100, 100, 300, 300], "reason": "看局部"}',
                '{"action": "crop_zoom", "bbox": [300, 300, 500, 500], "reason": "再看"}',
                '{"action": "enhance", "reason": "增强"}',
                "模糊图片的最终回答",
            ]
        )
        with patch.object(app.requests, "post", seq):
            result = app.run_visual_agent("图里写了什么", tiny_image_b64(), max_steps=3)
        self.assertEqual(len(result["trace"]), 3)
        self.assertEqual(result["model_calls"], 4)
        self.assertIn("达到最大步数", result["note"])
        self.assertEqual(result["answer"], "模糊图片的最终回答")

    def test_unknown_tool(self):
        seq = SequencePost(['{"action": "foo", "reason": "编造"}'])
        with patch.object(app.requests, "post", seq):
            result = app.run_visual_agent("问题", tiny_image_b64())
        self.assertEqual(result["answer"], "未知工具：foo")
        self.assertEqual(result["model_calls"], 1)

    def test_invalid_bbox_stops(self):
        seq = SequencePost(['{"action": "crop_zoom", "bbox": [1200, 0, 1300, 100]}'])
        with patch.object(app.requests, "post", seq):
            result = app.run_visual_agent("问题", tiny_image_b64())
        self.assertIn("工具执行失败", result["answer"])
        self.assertIn("bbox", result["answer"])

    def test_duplicate_action_stops(self):
        same = '{"action": "crop_zoom", "bbox": [100, 100, 300, 300], "reason": "重复"}'
        seq = SequencePost([same, same, "兜底回答"])
        with patch.object(app.requests, "post", seq):
            result = app.run_visual_agent("问题", tiny_image_b64())
        self.assertIn("重复动作", result["note"])
        # 第 1 轮裁剪、第 2 轮识别到重复动作后停止，再加一次兜底回答
        self.assertEqual(result["model_calls"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
