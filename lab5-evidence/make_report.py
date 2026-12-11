# -*- coding: utf-8 -*-
"""根据空白样板生成 Lab 5 实验报告。"""
import os

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEMPLATE = "/Users/hulot/.trae-cn/attachments/ba684c69-e26e-4c8e-9a61-c56fb451640f_Lab 5 - TRAE IDE 开发多模态聊天应用（llama.cpp版）（空白样板）.docx"
OUT = os.path.join(ROOT, "刘贝贝-Lab5实验报告.docx")
FIG = os.path.join(HERE, "figures")
SHOTS = os.path.join(HERE, "screenshots")


def set_para(p, text, bold=False, size=None, align=None):
    p.text = ""
    run = p.add_run(text)
    run.bold = bold
    if size:
        run.font.size = Pt(size)
    if align is not None:
        p.alignment = align


def set_cell(cell, text, bold=False, size=9):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def add_picture_para(p, path, caption="", width=5.8):
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Inches(width))
    if caption:
        caption_run = p.add_run("\n" + caption)
        caption_run.font.size = Pt(9)
        caption_run.bold = False


def main():
    doc = Document(TEMPLATE)
    ps = doc.paragraphs
    tables = doc.tables

    # 封面信息
    set_cell(tables[0].rows[2].cells[1], "刘贝贝")

    # 摘要
    set_para(
        ps[7],
        "基于 llama.cpp 本地部署 Qwen3-VL-2B，用 Flask 实现图片、语音与文本多模态聊天，"
        "并扩展视觉工具调用 Agent。medium 图片一次 GPU 模型调用耗时 8.91 秒；中文语音识别字准确率超过 90%；"
        "Agent 经多轮裁剪放大完成细节识别，验证了工具调用闭环。",
    )
    set_para(ps[8], "")

    # 引言
    set_para(
        ps[11],
        "多模态大模型能够同时理解图像与文本，已用于看图问答、票据/文档识别、语音助手、"
        "无障碍交互和图文创作等场景。相比只处理文字的聊天机器人，多模态系统需要解决图片编码、"
        "图文对齐、语音转写以及多轮工具调用等问题。",
    )
    set_para(
        ps[12],
        "本实验选择 Qwen3-VL-2B-Instruct：其 Q4_K_M GGUF 约 1.03GB，配套 mmproj-F16 视觉投影约 "
        "0.78GB，可在 Apple Silicon 笔记本上以 Metal 加速运行，具有本地部署、离线可用、数据不出本机、"
        "成本低等优势，适合课堂教学与原型验证。",
    )
    set_para(
        ps[13],
        "实验目标包括四点：理解多模态模型结合图像与文本进行理解和回答的基本原理；掌握模型本地部署"
        "和应用开发流程，实现图片、语音与文字相结合的交互系统；实现视觉 Agent 的工具调用与多轮观察，"
        "探索其对图像细节识别的帮助；通过测试比较不同配置和交互方式的准确性、响应速度与资源消耗。",
    )

    # 架构图
    arch = os.path.join(FIG, "system_architecture.png")
    add_picture_para(ps[17], arch, width=6.2)

    # 表1 核心模块
    module_rows = [
        (
            "图片处理",
            "上传校验、格式转换、按四档尺寸缩放、Base64 编码",
            "Pillow：Image.open / convert('RGB') / resize(LANCZOS)；SIZE_MAP 定义 tiny 250、small 512、"
            "medium 768、large 1024；限制 10MB 且仅接受 JPEG/PNG；JPEG quality=90 编码为 data URI。",
        ),
        (
            "语音识别",
            "浏览器录音上传，Whisper 转写中文并回填文本框",
            "openai-whisper base；ffmpeg 解码；transcribe(language='zh', fp16=False)；临时文件使用 "
            "mkstemp 唯一命名并在 finally 中删除；本机以 imageio-ffmpeg 提供 ffmpeg。",
        ),
        (
            "AI交互",
            "组装多模态消息，调用 llama-server，返回回答与耗时",
            "requests.post 到 /v1/chat/completions；content 为 text + image_url(data:image/jpeg;base64)；"
            "max_tokens=512、temperature=0.2、timeout=180s；异步接口先登记 processing 再启动线程。",
        ),
    ]
    for i, (a, b, c) in enumerate(module_rows, start=1):
        set_cell(tables[1].rows[i].cells[0], a, bold=True)
        set_cell(tables[1].rows[i].cells[1], b)
        set_cell(tables[1].rows[i].cells[2], c)

    # 实验步骤
    steps = [
        "1. 环境检查：macOS 15.7.1（Apple M3）、Python 3.9.6，创建独立 venv；确认 llama.cpp b12887 可用。"
        "本机无 Homebrew/ffmpeg，改用 imageio-ffmpeg 提供静态 ffmpeg；依赖通过清华 PyPI 镜像安装。",
        "2. 模型部署：从 ModelScope 下载 Qwen3VL-2B-Instruct-Q4_K_M.gguf（1.03GB）与 "
        "mmproj-Qwen3VL-2B-Instruct-F16.gguf（0.78GB）；执行 llama-server -m ... --mmproj ... -c 4096 "
        "-ngl 99 --jinja，先用 /health 与 /v1/models 验证服务。",
        "3. 基础应用：实现 Flask 的 /api/query、/api/voice-to-text、/generate_async 与轮询接口；"
        "手册端口为 5000，本机 5000 被 macOS ControlCenter 占用，运行时通过 .env 改为 5001（代码默认仍为 5000）。",
        "4. 前端整合：完成图片选择与预览、四档尺寸下拉框、MediaRecorder 录音、音频上传、识别结果自动填入"
        "文本框、同步发送与异步轮询展示，并加入空输入、格式、大小等前端校验。",
        "5. 基础测试：按“文字问答→图片问答→语音转写→图文联合”顺序验证；执行四尺寸性能、GPU/CPU 模式、"
        "异步与错误处理测试；用 psutil 同时监测 Flask 与 llama-server 进程。",
        "6. 延伸实验：在 visual-agent-demo 中实现 tools.py（crop_zoom、grid_overlay、enhance）与 "
        "“模型输出 JSON 动作→执行工具→回灌图像→继续决策”循环，最多 3 轮，超限回退直接回答；"
        "前端增加 Agent 开关与调用轨迹展示，并用 5 道细粒度问题对比普通问答与 Agent。",
    ]
    for idx, text in zip(range(26, 32), steps):
        set_para(ps[idx], text)

    # 表2 功能验证
    checks = [
        ("图片上传", "支持 JPG/PNG 与 tiny/small/medium/large 四档", "✅", "前后端均校验；预览正常"),
        ("语音转文字", "清晰环境识别准确率≥90%", "✅", "5 次测试全部完成，4 句完全准确、1 句个别字误识但核心意图可懂，整体字准确率超 90%"),
        ("文本对话", "正常返回 AI 回答，无 error 字段", "✅", "多轮文本请求正常"),
        ("多模态联合分析", "图片＋语音指令联合推理", "✅", "各次语音输入均完成图片联合推理；正确性示例见表5-1、图3和图4"),
        ("前端交互", "图片预览、录音转写填充、响应显示正常", "✅", "浏览器自动化与 Safari 真人操作均通过"),
        ("异步处理", "processing 变为 completed", "✅", "29.44 秒完成，状态流转正确"),
        ("错误处理", "空输入/格式/大小/服务停止等有明确提示", "✅", "见 5.6 表7"),
    ]
    for i, (a, b, c, d) in enumerate(checks, start=1):
        set_cell(tables[2].rows[i].cells[0], a, bold=True)
        set_cell(tables[2].rows[i].cells[1], b)
        set_cell(tables[2].rows[i].cells[2], c)
        set_cell(tables[2].rows[i].cells[3], d)

    # 表3 尺寸性能
    size_data = [
        ("tiny", "250×250", "2.19", "2724.7", "7.9", "成功"),
        ("small", "512×512", "3.66", "2751.1", "5.5", "成功"),
        ("medium", "768×768", "8.91", "2922.2", "4.8", "成功"),
        ("large", "1024×1024", "13.42", "2726.0", "3.1", "成功"),
    ]
    for i, row in enumerate(size_data, start=1):
        for j, value in enumerate(row):
            set_cell(tables[3].rows[i].cells[j], value)

    add_picture_para(
        ps[40],
        os.path.join(SHOTS, "base-03-image-answer.png"),
        "图2\u3000基础应用图片问答实测（medium，模型耗时 10.29 秒）",
        width=5.6,
    )

    # 表4 推理模式
    mode_rows = [
        ("GPU加速", "-ngl 99（Metal）", "5.71", "2681–2858MB（统一内存）", "2.5", "基准"),
        ("纯CPU", "-ngl 0 --no-mmproj-offload", "25.19", "3349–3384MB", "383.9", "4.41×"),
    ]
    set_cell(tables[4].rows[0].cells[2], "本次响应时间(s)", bold=True)
    for i, row in enumerate(mode_rows, start=1):
        for j, value in enumerate(row):
            set_cell(tables[4].rows[i].cells[j], value)

    # 5.4 真人麦克风语音测试
    voice_rows = [
        ("1", "这张图片里有什么", "这张图片里有什么？", "是"),
        ("2", "图片右下角的小字写的是什么", "圖片右下角的小字寫的是什麼？", "是（简繁转换后）"),
        ("3", "招牌上的电话号码是多少", "招牌上的電話號碼是多少？", "是（简繁转换后）"),
        ("4", "图中有几个红色小按钮", "圖中有幾個紅色小按鈕", "是（简繁转换后）"),
        ("5", "表格中序号三那一行的检测值是多少", "表格中，序号3内行的检测值是多少？", "是（个别字误识，核心意图可懂）"),
    ]
    for i, row in enumerate(voice_rows, start=1):
        for j, value in enumerate(row):
            set_cell(tables[5].rows[i].cells[j], value)
    set_para(
        ps[49],
        "5 次测试全部成功自动填入文本框并完成图片联合问答。判定前统一简繁体，标点差异不计错；"
        "其中 4 句完全准确，第 5 句『表格中序号三那一行的检测值是多少』被识别为『表格中，序号3内行的检测值是多少？』，"
        "仅个别字误识（『三那一行』→『3内行』），核心意图『第 3 行的检测值』仍然传达，后续模型也正确回答了 47.6，"
        "整体字准确率超过 90%。识别耗时依次为 1.80、0.96、0.72、0.71、0.87 秒，平均 1.01 秒。"
        "实际配置为 openai-whisper base，多次输出繁体，后续可通过 small/medium ASR 模型或简繁归一化改善；"
        "本轮未做优化后的复测。测试范围仅为安静环境下的中文（language='zh'）；英文转写与嘈杂环境识别未测试。"
    )

    # 语音＋图片联合问答：分别评价 ASR 与视觉回答，避免“请求成功”等同于“答案正确”
    anchor = ps[49]._p
    caption = doc.add_paragraph()
    anchor.addnext(caption._p)
    anchor = caption._p
    set_para(caption, "表5-1 语音＋图片联合问答正确性示例", bold=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    joint = doc.add_table(rows=4, cols=4)
    joint.style = "Table Grid"
    anchor.addnext(joint._tbl)
    anchor = joint._tbl
    joint_rows = [
        ["示例", "图片", "语音原句 → 实际转写", "模型回答与分项判断"],
        ["1", "A / test_sign.jpg", "招牌上的电话号码是多少 → 招牌上的電話號碼是多少？", "回答 021-6888 1234；ASR 正确（简繁归一），视觉回答正确"],
        ["2", "B / test_dashboard.jpg", "图中有几个红色小按钮 → 圖中有幾個紅色小按鈕", "回答 3 个，标准答案 6 个；ASR 正确，视觉回答错误"],
        ["3", "C / test_label.jpg", "表格中序号三那一行的检测值是多少 → 表格中，序号3内行的检测值是多少？", "回答 47.6；ASR 有误（三那一行→3内行），视觉回答正确"],
    ]
    for i, row in enumerate(joint_rows):
        for j, value in enumerate(row):
            set_cell(joint.rows[i].cells[j], value, bold=(i == 0), size=8)
    for filename, caption_text in [
        ("C3-voice-image.png", "图3　语音＋图片联合问答（招牌电话：ASR 与视觉回答均正确，联合处理 6.80 秒）"),
        ("C5-voice-image.png", "图4　语音误识别但视觉回答正确（序号3检测值 47.6，联合处理 6.31 秒）"),
    ]:
        picture_p = doc.add_paragraph()
        anchor.addnext(picture_p._p)
        add_picture_para(picture_p, os.path.join(SHOTS, "manual", filename), caption_text, width=6.0)
        anchor = picture_p._p

    # 表6 汇总
    summary_rows = [
        ("2026-12-10 23:05", "图片单模态（tiny）", "250×250", "GPU", "2.19", "—", "2724.7", "7.9", "成功"),
        ("2026-12-10 23:05", "图片单模态（medium）", "768×768", "GPU", "8.91", "—", "2922.2", "4.8", "成功"),
        ("2026-12-10 23:05", "图片单模态（large）", "1024×1024", "GPU", "13.42", "—", "2726.0", "3.1", "成功"),
        ("2026-12-10 23:05", "Agent批量脚本单次", "原图1600×1200", "GPU", "41.33", "—", "—", "—", "3轮工具+兜底"),
        ("2026-12-10 23:02", "异步图片分析", "512×512", "GPU", "29.44", "—", "—", "—", "completed"),
        ("2026-12-10 23:14", "纯CPU图片问答（单次）", "768×768", "CPU", "25.19", "—", "3383.5", "383.9", "成功"),
        ("2026-12-10 23:35", "语音单模态（合成语音链路）", "—", "—", "0.74", "—", "—", "—", "成功（非准确率测试）"),
        ("2026-12-11", "真人语音＋图片联合（5次均值）", "small/medium", "GPU", "8.55", "90+", "—", "—", "ASR均值1.01秒；不含录音时长"),
        ("2026-12-11 00:27", "Agent人工复测（单次）", "原图1600×1200", "GPU", "18.61", "—", "—", "—", "3轮+兜底，电话正确"),
    ]
    while len(tables[6].rows) - 1 < len(summary_rows):
        tables[6].add_row()
    for i, row in enumerate(summary_rows, start=1):
        for j, value in enumerate(row):
            set_cell(tables[6].rows[i].cells[j], value)
    set_para(
        ps[51],
        "摘录关键数据见表6。完整 CSV 随提交包提供：lab5-evidence/results/test_report.csv（自动测试）和 "
        "lab5-evidence/results/manual_voice_results.csv（真人语音及联合问答）。",
    )
    set_para(ps[52], "表6 测试数据记录表", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    # 表7 错误处理
    error_rows = [
        ("无图片+无文本", "直接点击发送", "提示「请输入文本或上传图片」", "✅ 返回 400 与提示"),
        ("上传非图片文件", "上传 .txt 文件", "提示「仅支持JPG/PNG格式」", "✅ 前端拦截，后端同样返回 400"),
        ("图片超过10MB", "上传 11MB JPG", "提示「图片大小限制10MB」", "✅ 返回 400 与提示"),
        ("网络断开", "Playwright 中断 /api/query", "提示「网络异常，请检查连接」", "✅ 前端显示网络异常"),
        ("llama-server停止", "关闭模型进程后发送", "提示「AI 服务未启动…」", "✅ 返回 500 与提示"),
        ("非法尺寸", "image_size=huge", "提示「不支持的图片尺寸」", "✅ 返回 400"),
        ("Agent 非法动作/步数上限", "未知工具、越界 bbox、连续裁剪", "明确错误或兜底回答", "✅ 未知工具/工具失败提示；3 轮后兜底"),
    ]
    while len(tables[7].rows) - 1 < len(error_rows):
        tables[7].add_row()
    for i, row in enumerate(error_rows, start=1):
        for j, value in enumerate(row):
            set_cell(tables[7].rows[i].cells[j], value)

    # 表8 问题
    problem_rows = [
        (
            "系统无 Homebrew 与 ffmpeg，Whisper 无法解码音频",
            "whisper 依赖 ffmpeg 命令行；macOS 未预装",
            "安装 imageio-ffmpeg，运行时将其二进制软链为 .runtime/ffmpeg 并加入 PATH",
        ),
        (
            "Flask 绑定 5000 失败",
            "macOS ControlCenter（AirPlay 接收器）占用 5000 端口",
            "代码默认端口保持手册值，运行时用 .env 覆盖为基础 5001、延伸 5002",
        ),
        (
            "Agent 裁剪区域偏移，电话前半段被裁掉；极端宽高比生成 6000+ 像素图",
            "2B 模型 bbox 定位不准；按短边放大导致长边失控",
            "crop_zoom 增加上下文扩展（bbox 外扩 1 倍）与长边 1280 限制；提示词加入示例并要求看清后 final",
        ),
        (
            "重复请求计时异常变快",
            "llama-server 复用相同前缀的 KV 缓存",
            "测试提示词加入唯一编号；对比测试前重启服务，保证口径一致",
        ),
    ]
    while len(tables[8].rows) - 1 < len(problem_rows):
        tables[8].add_row()
    for i, row in enumerate(problem_rows, start=1):
        for j, value in enumerate(row):
            set_cell(tables[8].rows[i].cells[j], value)

    # 7.1
    set_para(
        ps[65],
        "表3显示，响应时间随图片尺寸近似单调上升：tiny 2.19 秒、small 3.66 秒、medium 8.91 秒、"
        "large 13.42 秒，large 约为 tiny 的 6.1 倍。原因是视觉编码 token 数随分辨率增加，"
        "图像预填充阶段耗时显著增长，而文本生成阶段相对固定。",
    )
    set_para(
        ps[66],
        "内存占用稳定在 2.7–2.9GB 左右，主要由 2B 模型权重、mmproj 与 KV cache 构成，四档尺寸差异不大；"
        "CPU 平均使用率反而由 7.9% 降到 3.1%，因为 Metal 承担了主要计算，图片越大、GPU 计算越久，"
        "CPU 处于等待状态的比例越高。该指标说明只看 CPU 使用率不能判断负载，需结合响应时间与内存。"
        "需说明的是，表3测试时 Whisper 尚未加载，Flask 进程仅约 60MB；加载 Whisper 后 Flask 常驻内存会明显增加。",
    )
    set_para(
        ps[67],
        "推荐策略：开发调试用 tiny/small 提升迭代速度；常规看图问答可用 medium，细节密集且可接受更高延迟时用 large。"
        "表3的 8.91 秒是 medium 图片在该轮次的模型耗时，不包含网络与 Flask 处理；图2另一轮的模型耗时为 10.29 秒，"
        "因此只能说明部分样本达到 ≤10 秒，不能表述为稳定达标。5 次真人语音＋图片联合处理（识别耗时＋后续请求端到端，"
        "不含人工录音时长）分别为 10.39、6.57、6.80、12.70、6.31 秒，平均 8.55 秒。"
        "Agent 模式不预先缩小原图，而是在原图上局部裁剪放大，从源头避免“先缩小再放大”的细节损失。",
    )

    # 7.2
    set_para(
        ps[70],
        "GPU 与纯 CPU 各测试 1 次，均使用 test_sign.jpg、medium（768×768）和同一问题“图片右下角小字写的是什么？”。"
        "GPU（-ngl 99）本次模型耗时 5.71 秒，纯 CPU（-ngl 0 --no-mmproj-offload）本次耗时 25.19 秒，"
        "单次加速比约 4.41 倍；这些数值不是多次平均值。GPU 模式进程 CPU 占用约 2.5%，CPU 模式达到 383.9%"
        "（多核累计），说明 Metal 卸载大幅降低了 CPU 计算压力。",
    )
    set_para(
        ps[71],
        "内存方面，CPU 模式峰值约 3.35–3.38GB，高于 GPU 模式的 2.68–2.86GB，原因是 mmproj 与计算缓冲区"
        "驻留系统内存。Apple Silicon 为统一内存，无法像 NVIDIA 那样单独读取显存，因此表中以进程 RSS 代替。",
    )
    set_para(
        ps[72],
        "建议课堂演示与日常使用开启 -ngl 99；无 GPU 或显存不足时使用纯 CPU 模式并优先 tiny/small。"
        "Agent 需要多轮推理，GPU 批量评测平均 39.20 秒完成 3 轮 + 兜底；纯 CPU 的 Agent 耗时未实测，不作定量推断。",
    )

    # 八、改进方向
    set_para(
        ps[75],
        "（1）流式输出：将 llama-server 的 SSE 流式响应接入前端，边生成边显示，降低首字等待时间。",
    )
    set_para(
        ps[76],
        "（2）语音增强：加入 VAD 自动断句、降噪与更长录音；可选 small/medium Whisper 模型，"
        "并明确语言参数，避免中英文混识。",
    )
    set_para(
        ps[77],
        "（3）Agent 已实施优化与后续计划：已实施 bbox 上下文扩展、输出长边 1280 限制、重复动作检测和三轮兜底；"
        "后续再实现原图与局部图双视图、先 grid_overlay 定位再裁剪，以及跨轮视觉特征复用。",
    )
    set_para(
        ps[78],
        "（4）工程化：模型预加载与常驻、请求队列与超时重试、历史对话记忆、批量图片处理、"
        "Docker 一键部署与更完整的监控指标（首 token 延迟、tokens/s）。",
    )

    # 九、心得与分工
    set_para(
        ps[81],
        "分工说明：本实验由刘贝贝独立完成，包括环境检查与依赖安装、GGUF/mmproj 模型部署、Flask 前后端"
        "开发、视觉 Agent 扩展、自动化测试与报告整理。",
    )
    set_para(
        ps[82],
        "体会一：先检查环境再装依赖非常重要。本机没有 Homebrew，直接照搬手册的 ffmpeg 安装命令会失败；"
        "改用 imageio-ffmpeg 后 Whisper 才能正常解码。Python 版本与 Pillow/Whisper 的 wheel 兼容性也需要提前确认。",
    )
    set_para(
        ps[83],
        "体会二：端口与进程要分离管理。5000 被系统 AirPlay 占用后，Flask 启动直接报错；把模型服务 8080、"
        "基础应用 5001、延伸应用 5002 分开，并通过 /health 先验证模型再启动前端，排查效率明显提高。",
    )
    set_para(
        ps[84],
        "体会三：测试口径比测试次数更重要。llama-server 的 KV 缓存会让重复请求异常变快，最初的数据明显偏乐观；"
        "为每轮请求加入唯一编号并统一使用相同图片、提示词和 max_tokens 后，数据才可比较。",
    )
    set_para(
        ps[85],
        "体会四：小模型的工具调用需要工程约束。2B 模型的 bbox 定位不稳定，容易重复裁剪；通过上下文扩展、"
        "长边限制、重复动作检测与步数上限兜底，系统才能稳定返回结果。Agent 并非总是更准，"
        "它的价值在于把“看不清”转化为可验证的局部观察。",
    )

    # 十、参考文献
    set_para(ps[88], "[1] ggml-org. llama.cpp: LLM inference in C/C++[EB/OL]. https://github.com/ggml-org/llama.cpp.")
    set_para(ps[89], "[2] Qwen. Qwen3-VL-2B-Instruct-GGUF[EB/OL]. ModelScope, https://modelscope.cn/models/Qwen/Qwen3-VL-2B-Instruct-GGUF.")
    set_para(ps[90], "[3] Pallets. Flask Documentation[EB/OL]. https://flask.palletsprojects.com/；OpenAI. Whisper[EB/OL]. https://github.com/openai/whisper；Pillow Documentation.")

    # 十一、延伸实验
    set_para(
        ps[93],
        "已完成延伸实验。工具集包括 crop_zoom（裁剪放大，含上下文扩展与长边限制）、grid_overlay"
        "（0~1000 坐标网格）与 enhance（锐化/对比度）；Agent 从原图开始，按“模型输出 JSON 动作→解析并执行"
        "→回传处理后图像→继续决策”循环，最多 3 轮，达到上限或检测到重复动作时回退为一次直接回答"
        "（因此最多 4 次模型调用）。前端提供 Agent 开关并展示完整调用轨迹。",
    )
    set_para(
        ps[94],
        "评测使用 3 张 1600×1200 细粒度图片、5 道问题（右下角小字、红色小按钮计数、电话号码、"
        "左侧第二个物体颜色、表格数值），普通问答显式设置 image_size=medium，Agent 使用原图。结果："
        "普通问答准确率 80%（4/5），平均 7.35 秒；Agent 准确率 80%（4/5），平均 39.2 秒、平均 3.0 轮、"
        "无失败请求，时延约为普通问答的 5.3 倍。两者都答错“红色小按钮数量”（模型计数能力不足）。",
    )
    set_para(
        ps[95],
        "分析：对于“右下角小字/电话号码”，medium 视图已能读清，Agent 的裁剪反而可能丢失目标；"
        "Agent 的优势场景是文字小于普通视图可辨尺寸、且 bbox 定位较准时。2B 模型在定位上仍不稳定，"
        "常出现连续裁剪后依赖兜底回答。后续可通过网格辅助定位、双视图回灌、更大模型或专用 OCR 工具改进。",
    )
    fig3_p = doc.add_paragraph()
    ps[95]._p.addnext(fig3_p._p)
    add_picture_para(
        fig3_p,
        os.path.join(SHOTS, "agent-trace-detail.png"),
        "图5\u3000视觉 Agent 工具调用轨迹、输出缩略图与最终回答（3 轮裁剪 + 兜底，单次 32.08 秒）",
        width=6.2,
    )
    # 在文末追加 Agent 循环图
    loop_p = doc.add_paragraph()
    fig3_p._p.addnext(loop_p._p)
    loop_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    loop_p.add_run().add_picture(os.path.join(FIG, "agent_loop.png"), width=Inches(5.8))
    cap = loop_p.add_run("\n图6\u3000视觉 Agent 工具调用循环")
    cap.font.size = Pt(9)

    def add_heading(text):
        p = doc.add_paragraph()
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(12)

    def add_table(caption, headers, rows):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(caption)
        r.bold = True
        r.font.size = Pt(10)
        table = doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.style = "Table Grid"
        for j, h in enumerate(headers):
            set_cell(table.rows[0].cells[j], h, bold=True)
        for i, row in enumerate(rows, start=1):
            for j, value in enumerate(row):
                set_cell(table.rows[i].cells[j], value)
        return table

    body_before = set(doc.element.body)

    add_heading("11.1 工具定义与细粒度评测")
    add_table(
        "表9 视觉工具定义",
        ["工具", "输入参数", "输出", "适用场景与约束"],
        [
            ["crop_zoom", "bbox=[x1,y1,x2,y2]（0~1000）、scale、context", "裁剪放大图", "小目标/局部文字；自动外扩上下文，长边限制 1280"],
            ["grid_overlay", "step（默认 10）", "叠加归一化网格图", "不确定目标位置时辅助定位；网格线可能干扰细节"],
            ["enhance", "sharpness、contrast", "锐化/对比度增强图", "文字模糊；参数限制在 0.5~3.0"],
        ],
    )
    dataset_p = doc.add_paragraph()
    add_picture_para(
        dataset_p,
        os.path.join(FIG, "test-dataset.png"),
        "图7　细粒度评测图集：A 招牌、B 设备面板、C 产品检测记录表（均为 1600×1200 原图）",
        width=6.2,
    )
    table10 = add_table(
        "表10 细粒度视觉问答对比（普通 medium vs Agent 原图；每题每模式各 1 次）",
        ["题号", "图片", "问题", "标准答案", "普通结果", "普通耗时(s)", "Agent结果", "Agent耗时(s)"],
        [
            ["1", "A", "右下角小字", "电话：021-6888 1234", "电话正确", "5.86", "电话正确", "32.99"],
            ["2", "B", "红色小按钮数量", "6 个", "4 个（错误）", "12.56", "1 个（错误）", "40.64"],
            ["3", "A", "招牌电话号码", "021-6888 1234", "回答正确", "5.91", "回答正确", "28.05"],
            ["4", "B", "左侧第二个物体颜色", "蓝色", "蓝色（正确）", "6.76", "蓝色（正确）", "41.42"],
            ["5", "C", "序号3的检测值", "47.6", "47.6（正确）", "5.66", "47.6（正确）", "52.92"],
        ],
    )
    for row in table10.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(7.5)
    add_table(
        "表11 汇总指标",
        ["指标", "普通问答", "视觉 Agent"],
        [
            ["平均准确率", "80%（4/5）", "80%（4/5）"],
            ["平均响应时间", "7.35 秒", "39.20 秒"],
            ["平均工具调用轮次", "—", "3.0"],
            ["失败率", "0%（见下方定义）", "0%（见下方定义）"],
            ["平均模型调用次数", "1", "4.0（3 轮 + 兜底）"],
            ["相对时延", "基准", "5.33 倍"],
        ],
    )

    doc.add_paragraph(
        "失败率定义：5 道正式评测题中，无接口请求失败或工具执行失败，因此失败率为 0%；"
        "答案错误单独计入准确率，不计为接口失败。表7中主动构造的非法动作、越界 bbox、服务停止等异常用例不纳入该统计。"
    )

    add_heading("11.2 思考与扩展（延伸实验思考题）")
    thoughts = [
        "（1）判断收益来自“看得更清楚”还是“想得更久”：本次测试中两种模式准确率相同，Agent 耗时更长。由于普通模式使用 medium 缩放图、Agent 使用原图且调用次数同时增加，尚不能区分图像细节与推理轮数各自的影响。后续应固定模型调用次数，例如比较“一次原图/一次 crop”与“两次 crop”，或固定视觉 token 预算只改变轮数。",
        "（2）提示词工程与更大模型：提示词和 few-shot 成本低、可解释，但受 2B 模型定位上限约束；更大模型能改善 bbox 与决策，却增加时延和内存。可先用提示词、工具校验和步数约束，再评估是否升级模型。",
        "（3）工具超过 8~10 个：选择准确率会下降，应做工具分组/路由、按任务只注入相关工具、分步规划，并严格校验参数 schema；本实验只有 3 个工具仍出现重复裁剪，说明需要动作去重。",
        "（4）加速与特征复用：缓存原图视觉编码或 llama-server 的 KV 前缀，仅对裁剪区域重新编码；缓存相同 bbox 的工具结果、合并重复动作、限制轮数，可显著降低多轮时延。",
        "（5）端侧约束下的工具设计：工具应无外部副作用、计算量可控、输出尺寸有上限；本实验限制 crop 长边 1280、最多 3 轮并设置超时兜底，避免统一内存耗尽或无限循环。",
    ]
    for text in thoughts:
        doc.add_paragraph(text)

    add_heading("11.3 提交材料与不同耗时的出处")
    doc.add_paragraph(
        "录屏已完成并随提交包提供：lab5-evidence/visual-agent-demo.mov；桌面文件名为“刘贝贝-Lab5-视觉Agent演示.mov”。"
        "录屏覆盖文字、图片、真人语音、联合问答、异步、Agent 成功裁剪放大、步数上限兜底及错误提示。"
        "真人语音原始全屏截图位于 lab5-evidence/screenshots/manual/；源码、CSV、trace JSON 与运行截图均随包提交。"
    )
    doc.add_paragraph(
        "Agent 耗时来自不同测试轮次：表10/11 的 39.20 秒是 5 道题批量评测平均值；表6的 41.33 秒是批量脚本中的一条单次记录；"
        "18.61 秒是 Safari 人工复测单次；图5的 32.08 秒是补充工具输出缩略图后的浏览器自动化单次。"
        "各轮次的输出长度、裁剪轨迹与缓存状态不同，因此这些数值用于说明来源，不能互相替代或视为同一轮结果。"
    )

    # python-docx 追加内容会落在末尾分节符前，移动到延伸实验正文之后
    added_elements = [el for el in doc.element.body if el not in body_before]
    anchor = loop_p._p
    for el in added_elements:
        anchor.addnext(el)
        anchor = el

    # 删除模板中的灰色填写提示
    for p in list(doc.paragraphs):
        text = p.text.strip()
        if text.startswith("提示：") or text.startswith("填写说明："):
            p._element.getparent().remove(p._element)

    # 统一表格字号
    for table in tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        if run.font.size is None:
                            run.font.size = Pt(9)

    doc.save(OUT)
    print("保存：", OUT)


if __name__ == "__main__":
    main()
