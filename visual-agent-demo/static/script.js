/* Lab 5 基础实验前端逻辑：图片预览、浏览器录音、语音转写回填、同步/异步请求。 */
const els = {
    status: document.getElementById('service-status'),
    file: document.getElementById('image-upload'),
    fileName: document.getElementById('file-name'),
    preview: document.getElementById('preview'),
    previewHint: document.getElementById('preview-hint'),
    imageSize: document.getElementById('image-size'),
    start: document.getElementById('start-record'),
    stop: document.getElementById('stop-record'),
    recordState: document.getElementById('record-state'),
    voiceText: document.getElementById('voice-text'),
    prompt: document.getElementById('user-prompt'),
    send: document.getElementById('send-btn'),
    asyncBtn: document.getElementById('async-btn'),
    asyncState: document.getElementById('async-state'),
    agent: document.getElementById('agent-mode'),
    trace: document.getElementById('agent-trace'),
    response: document.getElementById('ai-response'),
    error: document.getElementById('error-box'),
    meta: document.getElementById('meta'),
};

const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
let mediaRecorder = null;
let recordedChunks = [];
let recordTimer = null;
let previewUrl = null;

function showError(message) {
    els.error.textContent = message;
    els.error.hidden = false;
}

function clearError() {
    els.error.hidden = true;
    els.error.textContent = '';
}

function setBusy(button, busy, busyText) {
    button.disabled = busy;
    if (busyText) button.textContent = busyText;
}

async function checkHealth() {
    try {
        const res = await fetch('/health');
        const data = await res.json();
        if (data.llama_server === 'ok') {
            els.status.textContent = `服务正常 · ${data.model || 'Qwen3-VL'}`;
            els.status.className = 'status status-ok';
        } else {
            els.status.textContent = 'Flask 正常 · 模型服务不可用';
            els.status.className = 'status status-bad';
        }
    } catch (err) {
        els.status.textContent = 'Flask 服务不可用';
        els.status.className = 'status status-bad';
    }
}

/* ---------------- 图片预览 ---------------- */
els.file.addEventListener('change', () => {
    clearError();
    const file = els.file.files[0];
    if (!file) {
        resetPreview();
        return;
    }
    if (!['image/jpeg', 'image/png'].includes(file.type)) {
        showError('仅支持JPG/PNG格式图片');
        els.file.value = '';
        resetPreview();
        return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
        showError('图片大小限制10MB');
        els.file.value = '';
        resetPreview();
        return;
    }
    els.fileName.textContent = `${file.name}（${(file.size / 1024).toFixed(0)} KB）`;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    els.preview.src = previewUrl;
    els.preview.hidden = false;
    els.previewHint.hidden = true;
});

function resetPreview() {
    els.fileName.textContent = '未选择文件';
    els.preview.hidden = true;
    els.preview.removeAttribute('src');
    els.previewHint.hidden = false;
    if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
        previewUrl = null;
    }
}

/* ---------------- 浏览器录音 ---------------- */
function pickMimeType() {
    const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'];
    return candidates.find((t) => window.MediaRecorder && MediaRecorder.isTypeSupported(t)) || '';
}

els.start.addEventListener('click', async () => {
    clearError();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showError('当前浏览器不支持录音，请使用 Chrome/Edge，并通过 localhost 访问');
        return;
    }
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const mimeType = pickMimeType();
        mediaRecorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
        recordedChunks = [];
        mediaRecorder.ondataavailable = (event) => {
            if (event.data && event.data.size > 0) recordedChunks.push(event.data);
        };
        mediaRecorder.onstop = async () => {
            stream.getTracks().forEach((track) => track.stop());
            await uploadAudio(mimeType);
        };
        mediaRecorder.start();
        els.start.disabled = true;
        els.stop.disabled = false;
        els.recordState.textContent = '录音中… 请清晰说出问题（最长 15 秒）';
        recordTimer = setTimeout(() => {
            if (mediaRecorder && mediaRecorder.state === 'recording') mediaRecorder.stop();
        }, 15000);
    } catch (err) {
        showError(`无法访问麦克风：${err.message}。请检查浏览器权限（非 localhost 的 HTTP 地址会被限制）`);
    }
});

els.stop.addEventListener('click', () => {
    if (mediaRecorder && mediaRecorder.state === 'recording') mediaRecorder.stop();
    els.stop.disabled = true;
    els.recordState.textContent = '正在识别语音…';
    clearTimeout(recordTimer);
});

async function uploadAudio(mimeType) {
    if (!recordedChunks.length) {
        els.recordState.textContent = '未录到音频，请重试';
        els.start.disabled = false;
        return;
    }
    const blob = new Blob(recordedChunks, { type: mimeType || 'audio/webm' });
    const ext = blob.type.includes('mp4') ? 'm4a' : 'webm';
    const form = new FormData();
    form.append('audio', blob, `record.${ext}`);
    try {
        const res = await fetch('/api/voice-to-text', { method: 'POST', body: form });
        const data = await res.json();
        if (!res.ok || data.error) throw new Error(data.error || `HTTP ${res.status}`);
        els.voiceText.textContent = data.text;
        els.prompt.value = data.text;
        els.prompt.focus();
        els.recordState.textContent = `识别完成（${data.elapsed} 秒），已填入文本框`;
    } catch (err) {
        showError(`语音识别失败：${err.message}`);
        els.recordState.textContent = '语音识别失败';
    } finally {
        els.start.disabled = false;
        mediaRecorder = null;
    }
}

/* ---------------- 发送请求 ---------------- */
els.send.addEventListener('click', async () => {
    clearError();
    els.trace.hidden = true;
    els.trace.textContent = '';
    const agentMode = els.agent.checked;
    const prompt = els.prompt.value.trim();
    const file = els.file.files[0];
    if (!prompt && !file) {
        showError('请输入文本或上传图片');
        return;
    }
    if (agentMode && (!prompt || !file)) {
        showError('视觉 Agent 模式需要同时提供图片和问题');
        return;
    }
    if (file && file.size > MAX_IMAGE_BYTES) {
        showError('图片大小限制10MB');
        return;
    }
    const form = new FormData();
    form.append('prompt', prompt);
    form.append('image_size', els.imageSize.value);
    if (file) form.append('image', file);

    const url = agentMode ? '/api/agent_query' : '/api/query';
    setBusy(els.send, true, agentMode ? 'Agent 推理中…' : '推理中…');
    els.response.textContent = '模型推理中，请稍候…';
    els.meta.textContent = '';
    const started = performance.now();
    try {
        const res = await fetch(url, { method: 'POST', body: form });
        const data = await res.json();
        if (!res.ok || data.error) throw new Error(data.error || `HTTP ${res.status}`);
        const total = ((performance.now() - started) / 1000).toFixed(2);
        if (agentMode) {
            els.trace.hidden = false;
            const title = document.createElement('div');
            title.textContent = 'Agent 工具调用轨迹：';
            els.trace.appendChild(title);
            (data.trace || []).forEach((s) => {
                const action = s.action || {};
                let detail = '';
                if (action.bbox) detail += ` bbox=[${action.bbox.join(', ')}]`;
                if (action.action === 'grid_overlay') detail += ` step=${action.step ?? 10}`;
                if (action.action === 'enhance') {
                    detail += ` sharpness=${action.sharpness ?? 1.6} contrast=${action.contrast ?? 1.2}`;
                }
                const size = s.image_size ? ` → ${s.image_size[0]}×${s.image_size[1]}` : '';
                const reason = action.reason ? ` · ${action.reason}` : '';
                const row = document.createElement('div');
                row.className = 'tool-step';
                const text = document.createElement('div');
                text.textContent = `${s.step}. ${action.action || '解析失败'}${detail}${size}${reason}`;
                row.appendChild(text);
                if (s.thumbnail) {
                    const img = new Image();
                    img.src = s.thumbnail;
                    img.alt = `第 ${s.step} 步工具输出缩略图`;
                    img.className = 'tool-thumb';
                    row.appendChild(img);
                }
                els.trace.appendChild(row);
            });
            if (data.note) {
                const note = document.createElement('div');
                note.textContent = `备注：${data.note}`;
                els.trace.appendChild(note);
            }
            els.response.textContent = data.answer;
            els.meta.textContent = `模式：视觉 Agent · 模型调用 ${data.model_calls} 次 · Agent 耗时 ${data.response_time} 秒 · 端到端 ${total} 秒`;
        } else {
            els.response.textContent = data.response;
            const resolution = data.resolution ? `${data.resolution[0]}×${data.resolution[1]}` : '无图片';
            els.meta.textContent = `图片尺寸：${data.image_size}（${resolution}） · 模型耗时：${data.response_time} 秒 · 端到端：${total} 秒`;
        }
    } catch (err) {
        els.response.textContent = '请求失败';
        const message = err instanceof TypeError ? '网络异常，请检查连接（Flask 服务是否已启动）' : err.message;
        showError(message);
    } finally {
        setBusy(els.send, false, '发送请求');
    }
});

/* ---------------- 异步接口演示 ---------------- */
els.asyncBtn.addEventListener('click', async () => {
    clearError();
    const prompt = els.prompt.value.trim();
    const file = els.file.files[0];
    if (!prompt && !file) {
        showError('请输入文本或上传图片');
        return;
    }
    const form = new FormData();
    form.append('prompt', prompt);
    form.append('image_size', els.imageSize.value);
    if (file) form.append('image', file);

    els.asyncBtn.disabled = true;
    els.asyncState.textContent = '提交异步任务…';
    try {
        const res = await fetch('/generate_async', { method: 'POST', body: form });
        const data = await res.json();
        if (!res.ok || data.error) throw new Error(data.error || `HTTP ${res.status}`);
        els.asyncState.textContent = `任务 ${data.task_id.slice(0, 8)}… 状态：${data.status}`;
        const started = Date.now();
        while (Date.now() - started < 300000) {
            await new Promise((r) => setTimeout(r, 1000));
            const poll = await fetch(`/get_async_result/${data.task_id}`);
            const task = await poll.json();
            els.asyncState.textContent = `任务 ${data.task_id.slice(0, 8)}… 状态：${task.status}`;
            if (task.status === 'completed') {
                els.response.textContent = task.result;
                els.meta.textContent = `异步任务完成，总耗时 ${((Date.now() - started) / 1000).toFixed(2)} 秒`;
                return;
            }
            if (task.status === 'failed') throw new Error(task.error || '异步任务失败');
        }
        throw new Error('异步任务轮询超时');
    } catch (err) {
        showError(`异步请求失败：${err.message}`);
        els.asyncState.textContent = '异步请求失败';
    } finally {
        els.asyncBtn.disabled = false;
    }
});

checkHealth();
