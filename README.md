# Lab 5 - 多模态聊天应用 + 视觉 Agent 延伸实验

提交内容（不含实验报告）：

```
lab5-submission/
├── 刘贝贝-Lab5-视觉Agent演示.mov          # 录屏（~491MB，需 Git LFS 或单独下载）
├── qwen3-vl-demo/                         # 基础应用源码（Flask + Whisper + llama.cpp）
│   ├── app.py
│   ├── .env / .env.example
│   ├── requirements.txt
│   ├── static/ templates/
│   ├── test_images/                       # 测试图片
│   └── test_*.py                          # 自动化测试脚本
├── visual-agent-demo/                     # 延伸实验源码（视觉工具调用 Agent）
│   ├── app.py
│   ├── tools.py                           # crop_zoom / grid_overlay / enhance
│   ├── requirements.txt
│   ├── static/ templates/
│   ├── test_images/ tests/
│   └── test_*.py
└── lab5-evidence/                         # 测试证据、截图、数据
    ├── figures/                           # 架构图、Agent 循环图、测试图集
    ├── results/                           # CSV/JSON 测试数据
    │   ├── test_report.csv               # 自动测试结果
    │   ├── manual_voice_results.csv      # 真人语音 + 联合问答记录
    │   ├── agent_compare.json           # 延伸实验 Agent 批量评测
    │   ├── async_result.json
    │   ├── error_cases.json
    │   └── model_selection.csv / size_options.csv
    ├── screenshots/                      # 运行截图
    │   ├── agent-*.png                   # Agent 运行截图
    │   ├── base-*.png                    # 基础应用运行截图
    │   └── manual/                       # 真人操作全屏截图
    ├── browser_e2e.py                    # 浏览器 E2E 测试脚本
    ├── make_diagrams.py                  # 生成架构图
    ├── make_report.py                    # 生成实验报告
    └── make_test_images.py               # 生成测试图片
```

## 运行前准备

```bash
# 1. 安装 llama.cpp（含 llama-server）
# 2. 下载模型
#    Qwen3VL-2B-Instruct-Q4_K_M.gguf (~1.03GB)
#    mmproj-Qwen3VL-2B-Instruct-F16.gguf (~0.78GB)
# 3. 启动模型服务
llama-server -m models/Qwen3VL-2B-Instruct-Q4_K_M.gguf \
  --mmproj models/mmproj-Qwen3VL-2B-Instruct-F16.gguf \
  -ngl 99 -c 4096 --jinja -p 8080

# 4. 启动基础应用（端口 5001）
cd qwen3-vl-demo && pip install -r requirements.txt && python app.py

# 5. 启动 Agent 应用（端口 5002）
cd visual-agent-demo && pip install -r requirements.txt && python app.py
```

## 录屏说明

录屏文件较大（~491MB），提交后可单独下载：
- 展示内容：基础应用图片问答 → 语音联合问答 → 异步处理 → Agent 裁剪放大（成功 + 兜底）→ 错误处理
