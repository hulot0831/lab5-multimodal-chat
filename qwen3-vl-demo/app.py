# -*- coding: utf-8 -*-
"""Lab 5 基础实验：Qwen3-VL 多模态聊天应用后端。

前端（图片/录音/文本） -> Flask（Pillow 图片处理 + Whisper 语音识别 + 请求组装）
-> llama.cpp llama-server（OpenAI 兼容多模态接口，默认 8080）。
"""
import base64
import io
import os
import shutil
import tempfile
import time
import uuid
from threading import Lock, Thread

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from PIL import Image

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
APP_PORT = int(os.getenv("APP_PORT", "5000"))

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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=APP_PORT, debug=False)
