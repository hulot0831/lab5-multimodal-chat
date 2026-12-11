# -*- coding: utf-8 -*-
"""Lab 5 基础实验：Qwen3-VL 多模态聊天应用后端。

前端（图片/录音/文本） -> Flask（Pillow 图片处理 + Whisper 语音识别 + 请求组装）
-> llama.cpp llama-server（OpenAI 兼容多模态接口，默认 8080）。
"""
import base64
import io
import json
import os
import re
import shutil
import tempfile
import time
import uuid
from threading import Lock, Thread

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from PIL import Image

from tools import TOOLS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)

LLAMA_API = os.getenv("LLAMA_API_BASE", "http://127.0.0.1:8080/v1").rstrip("/")
MODEL_NAME = os.getenv("MODEL_NAME", "qwen3-vl-2b")
ASR_LANGUAGE = os.getenv("ASR_LANGUAGE", "zh")  # 示例固定中文；英文改为 en
WHISPER_MODEL_NAME = os.getenv("WHISPER_MODEL", "base")
REQUEST_TIMEOUT = float(os.getenv("LLAMA_TIMEOUT", "180"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "512"))
TEMPERATURE = float(os.getenv("LLAMA_TEMPERATURE", "0.2"))
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_AUDIO_BYTES = 25 * 1024 * 1024
APP_PORT = int(os.getenv("APP_PORT", "5001"))

SIZE_MAP = {
    "tiny": (250, 250),
    "small": (512, 512),
    "medium": (768, 768),
    "large": (1024, 1024),
}

_whisper_model = None
_whisper_lock = Lock()
_ffmpeg_ready = False

# 异步任务表：先登记 processing 再启动线程，避免线程先完成被覆盖
async_tasks = {}
_async_lock = Lock()


class BadRequest(ValueError):
    """参数校验失败，返回 400。"""


def ensure_ffmpeg():
    """Whisper 依赖 ffmpeg。系统未安装时使用 imageio-ffmpeg 自带二进制。"""
    global _ffmpeg_ready
    if _ffmpeg_ready:
        return
    if shutil.which("ffmpeg"):
        _ffmpeg_ready = True
        return
    try:
        import imageio_ffmpeg
    except ImportError as exc:  # pragma: no cover - 环境缺失时给出明确提示
        raise RuntimeError("未找到 ffmpeg，请安装系统 ffmpeg 或 imageio-ffmpeg") from exc
    runtime_dir = os.path.join(BASE_DIR, ".runtime")
    os.makedirs(runtime_dir, exist_ok=True)
    link = os.path.join(runtime_dir, "ffmpeg")
    target = imageio_ffmpeg.get_ffmpeg_exe()
    if not os.path.exists(link):
        os.symlink(target, link)
    os.environ["PATH"] = runtime_dir + os.pathsep + os.environ.get("PATH", "")
    _ffmpeg_ready = True


def get_whisper_model():
    """首次调用时加载 Whisper，避免拖慢 Flask 启动。"""
    global _whisper_model
    if _whisper_model is None:
        with _whisper_lock:
            if _whisper_model is None:
                ensure_ffmpeg()
                import whisper

                _whisper_model = whisper.load_model(WHISPER_MODEL_NAME)
    return _whisper_model


def image_to_base64(img):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def load_upload_image(image_file, image_size):
    """校验并处理上传图片，返回 (base64, 实际分辨率)。"""
    if image_size not in SIZE_MAP:
        raise BadRequest("不支持的图片尺寸，请选择 tiny/small/medium/large")
    raw = image_file.read()
    if len(raw) > MAX_IMAGE_BYTES:
        raise BadRequest("图片大小限制10MB")
    if not raw:
        raise BadRequest("图片内容为空")
    try:
        img = Image.open(io.BytesIO(raw))
        if img.format not in ("JPEG", "PNG"):
            raise BadRequest("仅支持JPG/PNG格式图片")
        img.load()
    except BadRequest:
        raise
    except Exception:
        raise BadRequest("仅支持JPG/PNG格式图片")
    img = img.convert("RGB").resize(SIZE_MAP[image_size], Image.Resampling.LANCZOS)
    return image_to_base64(img), img.size


def call_qwen_vl(prompt, image_base64=None):
    """调用 llama-server 的 OpenAI 兼容多模态接口。"""
    content = [{"type": "text", "text": prompt}]
    if image_base64:
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
            }
        )
    resp = requests.post(
        f"{LLAMA_API}/chat/completions",
        json={
            "model": MODEL_NAME,
            "messages": [{"role": "user", "content": content}],
            "max_tokens": MAX_TOKENS,
            "temperature": TEMPERATURE,
        },
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def api_error(exc):
    """把常见异常转换为清晰的 JSON 错误。"""
    if isinstance(exc, BadRequest):
        return jsonify({"error": str(exc)}), 400
    if isinstance(exc, requests.exceptions.ConnectionError):
        return jsonify({"error": "AI 服务未启动，请先启动llama-server（步骤1.4）"}), 500
    if isinstance(exc, requests.exceptions.Timeout):
        return jsonify({"error": "AI 服务响应超时，请稍后重试或缩短问题"}), 504
    return jsonify({"error": str(exc)}), 500


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    info = {
        "flask": "ok",
        "llama_api": LLAMA_API,
        "llama_server": "unreachable",
        "model": None,
        "asr": "loaded" if _whisper_model is not None else "not_loaded",
        "asr_language": ASR_LANGUAGE,
        "whisper_model": WHISPER_MODEL_NAME,
        "ffmpeg": shutil.which("ffmpeg") or "via_imageio_ffmpeg",
        "image_sizes": list(SIZE_MAP.keys()),
    }
    try:
        r = requests.get(f"{LLAMA_API}/models", timeout=3)
        if r.ok:
            data = r.json().get("data", [])
            info["llama_server"] = "ok"
            info["model"] = data[0].get("id") if data else None
        else:
            info["llama_server"] = f"http_{r.status_code}"
    except Exception as exc:
        info["llama_error"] = str(exc)
    return jsonify(info)


@app.route("/api/query", methods=["POST"])
def query_ai():
    try:
        prompt = request.form.get("prompt", "").strip()
        image_size = request.form.get("image_size", "tiny")
        image_file = request.files.get("image")
        if not prompt and not image_file:
            return jsonify({"error": "请输入文本或上传图片"}), 400
        if image_size not in SIZE_MAP:
            return jsonify({"error": "不支持的图片尺寸，请选择 tiny/small/medium/large"}), 400

        image_base64 = None
        resolution = None
        if image_file:
            image_base64, resolution = load_upload_image(image_file, image_size)
        if not prompt:
            prompt = "请描述这张图片的内容"

        start = time.time()
        answer = call_qwen_vl(prompt, image_base64)
        elapsed = round(time.time() - start, 2)
        return jsonify(
            {
                "response": answer,
                "response_time": elapsed,
                "image_size": image_size,
                "resolution": list(resolution) if resolution else None,
            }
        )
    except Exception as exc:
        return api_error(exc)


@app.route("/api/voice-to-text", methods=["POST"])
def voice_to_text():
    temp_path = None
    try:
        audio_file = request.files.get("audio")
        if not audio_file or not audio_file.filename:
            return jsonify({"error": "未收到音频数据"}), 400
        audio_data = audio_file.read()
        if not audio_data:
            return jsonify({"error": "音频内容为空"}), 400
        if len(audio_data) > MAX_AUDIO_BYTES:
            return jsonify({"error": "音频大小限制25MB"}), 400

        suffix = os.path.splitext(audio_file.filename)[1].lower() or ".wav"
        fd, temp_path = tempfile.mkstemp(prefix="voice_", suffix=suffix)
        with os.fdopen(fd, "wb") as fh:
            fh.write(audio_data)

        start = time.time()
        model = get_whisper_model()
        result = model.transcribe(temp_path, language=ASR_LANGUAGE, fp16=False)
        text = (result.get("text") or "").strip()
        elapsed = round(time.time() - start, 2)
        if not text:
            return jsonify({"error": "未识别到语音内容，请靠近麦克风重新录制"}), 422
        return jsonify({"text": text, "language": ASR_LANGUAGE, "elapsed": elapsed})
    except Exception as exc:
        return api_error(exc)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


# ---------------- 异步处理（步骤 6.1） ----------------
def async_generate(task_id, image_base64, prompt):
    try:
        result = call_qwen_vl(prompt, image_base64)
        with _async_lock:
            async_tasks[task_id] = {"status": "completed", "result": result}
    except Exception as exc:
        with _async_lock:
            async_tasks[task_id] = {"status": "failed", "error": str(exc)}


@app.route("/generate_async", methods=["POST"])
def generate_async():
    try:
        prompt = request.form.get("prompt", "").strip()
        image_size = request.form.get("image_size", "small")
        image_file = request.files.get("image")
        if not prompt and not image_file:
            return jsonify({"error": "请输入文本或上传图片"}), 400

        image_base64 = None
        if image_file:
            image_base64, _ = load_upload_image(image_file, image_size)
        if not prompt:
            prompt = "请详细描述这张图片的内容"

        task_id = str(uuid.uuid4())
        # 先登记状态，再启动线程，避免线程很快完成时状态被 processing 覆盖
        with _async_lock:
            async_tasks[task_id] = {"status": "processing"}
        Thread(
            target=async_generate, args=(task_id, image_base64, prompt), daemon=True
        ).start()
        return jsonify({"task_id": task_id, "status": "processing"})
    except Exception as exc:
        return api_error(exc)


@app.route("/get_async_result/<task_id>", methods=["GET"])
def get_async_result(task_id):
    with _async_lock:
        task = async_tasks.get(task_id)
    if not task:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify(task)


# ============ 延伸实验：视觉工具调用（Visual Agent） ============
AGENT_SYSTEM_PROMPT = (
    "你是一个视觉 Agent。你可以看到一张图片，并可以调用以下工具获取更清晰的视图：\n"
    "1. crop_zoom：裁剪并放大指定区域，参数 bbox=[x1,y1,x2,y2]，坐标为 0~1000 归一化整数。\n"
    "2. grid_overlay：在图片上叠加 0~1000 坐标网格，参数 step 为网格间距（默认 10）。\n"
    "3. enhance：锐化并增强对比度，参数 sharpness、contrast（默认 1.6、1.2），适合看不清文字时使用。\n"
    "请严格按 JSON 输出下一步动作，不要输出多余文字：\n"
    '{"action": "crop_zoom", "bbox": [x1, y1, x2, y2], "reason": "为什么需要"}\n'
    '{"action": "grid_overlay", "step": 10, "reason": "不确定目标位置，先叠加网格"}\n'
    '{"action": "enhance", "sharpness": 1.6, "contrast": 1.2, "reason": "文字模糊"}\n'
    '若已经能回答问题，输出：{"action": "final", "answer": "最终答案"}\n'
    "示例 1：问“右下角小字写的是什么？”，应输出 "
    '{"action": "crop_zoom", "bbox": [650, 800, 1000, 1000], "reason": "放大右下角"}\n'
    "示例 2：问“图中有几个红色小按钮？”，位置不确定时先输出 "
    '{"action": "grid_overlay", "step": 10, "reason": "借助网格定位按钮区域"}\n'
    "注意：坐标必须落在 0~1000 之间，bbox 需覆盖目标物体并留出少量边距；"
    "坐标是相对于你当前看到的这张图的。crop_zoom 后，下一轮看到的图像会变成放大后的局部图，"
    "坐标系也随之改变；如果你已经处在局部图中，直接读取内容并 final，不要再次按原图坐标裁剪。"
    "一次只输出一个动作；通常一轮裁剪足够，看清后立即 final。"
)
MAX_STEPS = int(os.getenv("AGENT_MAX_STEPS", "3"))
AGENT_TIMEOUT = float(os.getenv("AGENT_TIMEOUT", "300"))


def to_base64(img):
    """PIL 图像 -> JPEG base64（与 Lab 5 的 data URI 约定一致）。"""
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def parse_action(text):
    """从模型输出中提取第一个 JSON 动作，容忍代码块包裹与多余文本。"""
    cleaned = re.sub(r"```(?:json)?", "", text).replace("```", "")
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", cleaned):
        try:
            obj, _ = decoder.raw_decode(cleaned[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj
    return {"action": "final", "answer": cleaned.strip()}


def _signature(action):
    return json.dumps(action, ensure_ascii=False, sort_keys=True)


def run_visual_agent(question, image_base64, max_steps=MAX_STEPS):
    """ReAct 循环：模型决策 -> 执行工具 -> 回灌图像 -> 继续推理。"""
    trace = []
    current = image_base64
    last_signature = None
    model_calls = 0
    note = None

    for step in range(max_steps):
        content = [
            {"type": "text", "text": AGENT_SYSTEM_PROMPT},
            {
                "type": "text",
                "text": (
                    f"用户问题：{question}\n"
                    f"当前是第 {step + 1} 轮（最多 {max_steps} 轮）。"
                    "请先判断现有视图是否足够；不够则输出一个工具动作，够了就输出 final。"
                ),
            },
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{current}"},
            },
        ]
        model_calls += 1
        resp = requests.post(
            f"{LLAMA_API}/chat/completions",
            json={
                "model": MODEL_NAME,
                "messages": [{"role": "user", "content": content}],
                "max_tokens": 300,
                "temperature": TEMPERATURE,
            },
            timeout=AGENT_TIMEOUT,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"]
        action = parse_action(raw)
        trace.append(
            {
                "step": step + 1,
                "raw": raw[:200],
                "action": action,
                "image_size": None,
                "tool_ms": None,
            }
        )

        if not isinstance(action, dict):
            action = {"action": "final", "answer": raw.strip()}
            trace[-1]["action"] = action

        if action.get("action") == "final":
            answer = action.get("answer")
            if not isinstance(answer, str) or not answer.strip():
                answer = raw.strip()
            return {
                "answer": answer.strip(),
                "trace": trace,
                "model_calls": model_calls,
                "steps": step + 1,
            }

        tool = TOOLS.get(action.get("action"))
        if tool is None:
            return {
                "answer": f"未知工具：{action.get('action')}",
                "trace": trace,
                "model_calls": model_calls,
                "steps": step + 1,
            }

        signature = _signature(action)
        if signature == last_signature:
            note = "检测到重复动作，已停止循环并回退为直接回答"
            break
        last_signature = signature

        try:
            img = Image.open(io.BytesIO(base64.b64decode(current))).convert("RGB")
            started = time.time()
            if action["action"] == "crop_zoom":
                img = tool(img, action.get("bbox"))
            elif action["action"] == "grid_overlay":
                img = tool(img, action.get("step", 10))
            else:
                img = tool(
                    img,
                    action.get("sharpness", 1.6),
                    action.get("contrast", 1.2),
                )
            current = to_base64(img)
            trace[-1]["image_size"] = [img.width, img.height]
            thumb = img.copy()
            thumb.thumbnail((240, 160))
            trace[-1]["thumbnail"] = "data:image/jpeg;base64," + to_base64(thumb)
            trace[-1]["tool_ms"] = round((time.time() - started) * 1000, 1)
        except Exception as exc:
            return {
                "answer": f"工具执行失败：{exc}",
                "trace": trace,
                "model_calls": model_calls,
                "steps": step + 1,
            }

    # 达到步数上限或重复动作：回退为一次直接回答，避免无限循环
    answer = call_qwen_vl(question, current)
    model_calls += 1
    return {
        "answer": answer,
        "trace": trace,
        "model_calls": model_calls,
        "note": note or "达到最大步数，已回退为直接回答",
    }


@app.route("/api/agent_query", methods=["POST"])
def agent_query():
    try:
        prompt = request.form.get("prompt", "").strip()
        image_file = request.files.get("image")
        if not prompt or not image_file:
            return jsonify({"error": "视觉 Agent 模式需要同时提供图片和问题"}), 400
        image_file.seek(0, os.SEEK_END)
        if image_file.tell() > MAX_IMAGE_BYTES:
            return jsonify({"error": "图片大小限制10MB"}), 400
        image_file.seek(0)
        try:
            img = Image.open(image_file)
            if img.format not in ("JPEG", "PNG"):
                return jsonify({"error": "仅支持JPG/PNG格式图片"}), 400
            img.load()
            img = img.convert("RGB")
        except Exception:
            return jsonify({"error": "仅支持JPG/PNG格式图片"}), 400

        start = time.time()
        result = run_visual_agent(prompt, to_base64(img))
        result["response_time"] = round(time.time() - start, 2)
        result["mode"] = "agent"
        result["original_size"] = [img.width, img.height]
        return jsonify(result)
    except Exception as exc:
        return api_error(exc)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=APP_PORT, debug=False)
