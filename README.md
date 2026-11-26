# The Linux Memory Manager 个人学习翻译工程

本项目复用 `../translation` 的 PyMuPDF 提取、Ollama 翻译、断点续传、失败重试、进度统计、章节合并及完整性审计代码，并针对本地 Early Access PDF 调整。仅供个人学习。

本 PDF 实测 **1300 个物理页、14 章**。第一章为物理页 **16–19**（正文在 16–18，第 19 页为空白页）。详细结构见 [PDF 结构报告](reports/pdf-structure.md)。所有命令中的页码都是从 1 开始的 PDF 物理页码。

## 环境

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

历史模型配置：`http://192.168.1.141:11434/api/chat`、`qwen3.8:latest`、`think=false`、`temperature=0.1`、`timeout=600`、`chunk-size=8000`、`workers=1`。执行前先验证当前服务，不应假定历史地址仍可达：

Ollama 后端直接连接所配置的服务地址，不继承 `HTTP_PROXY` 等代理变量；OpenAI 后端仍使用环境中的代理设置。

```bash
python translate.py check-api --backend ollama
```

可通过全局参数 `--base-url`、`--model`、`--timeout` 或环境变量 `TRANSLATOR_BASE_URL`、`TRANSLATOR_MODEL` 覆盖。全局参数须写在子命令之前。

## 第一章试译

可用 `scripts/trial-chapter1.sh` 一次执行依赖检查、API 检查、第一章提取、试译、局部审计和进度查看。

本地试译已完成：`qwen3.8:latest` 的 `/api/chat` 检查成功，`think=false`，未返回推理内容。第一章 16–19 页合为 1 个源块，翻译请求耗时 19.78 秒，输入 1756 tokens、输出 986 tokens，失败和重试均为 0。已对照 PDF 原页核对 4 个页标记、1.1–1.3 节标题、第 1–14 章概览及第 19 页异常标记，并修正术语首现处理和个别译法。自动化测试为 39 项通过。译文见 `output/01-introduction.md`。

```bash
python inspect_book.py
python translate.py inspect
python translate.py extract --pages 16-19
python translate.py translate --chapter 1 --backend ollama --workers 1 --chunk-size 8000
python translate.py audit --pages 16-19 --destination reports/chapter1-audit.md --semantic-destination reports/chapter1-semantic.md
python translate.py status
python -m pytest -q
```

复核译文时逐页对照 `work/pages/page-0016.md` 至 `page-0019.md`、`output/01-introduction.md` 和原 PDF，尤其检查标题 1.1–1.3、跨页段落、术语及第 19 页异常标记。`reports/pdf-structure.md` 是可公开的元数据报告；`inspect_book.py` 会再生成 PyMuPDF 的逐页统计。本项目只自动运行了第一章试译，全书翻译尚未启动。

## 后续全书操作

第一章试译通过后，先执行 `python translate.py extract`，再登记全书源块；当前项目已完成这两步。用以下脚本在 tmux 中从登记断点启动或恢复：

```bash
scripts/start-full-book.sh
```

脚本调用 `scripts/run-full-book.sh`，仅为该翻译进程把 `192.168.1.141` 加入 `NO_PROXY`/`no_proxy`，不修改系统代理。模型参数为 Ollama `qwen3.8:latest`、`think=false`、temperature 0.1、timeout 600 秒、workers 1、chunk-size 8000；结束时生成失败报告、合并译文与全书审计。会话名、进程信息及日志路径保存在 `logs/full-book-session.json`。每块成功后更新章节文件。

日常操作（会话名从 `logs/full-book-session.json` 读取）：

```bash
lmm_session_name="$(.venv/bin/python -c 'import json; print(json.load(open("logs/full-book-session.json"))["session"])')"
python translate.py status
tmux list-sessions
tail -f "logs/${lmm_session_name}.log"
tmux kill-session -t "$lmm_session_name"
scripts/start-full-book.sh
NO_PROXY=192.168.1.141 no_proxy=192.168.1.141 python translate.py --base-url http://192.168.1.141:11434 retry-failed --backend ollama --workers 1 --chunk-size 8000
NO_PROXY=192.168.1.141 no_proxy=192.168.1.141 python translate.py --base-url http://192.168.1.141:11434 repair-failed --backend ollama
python translate.py failed-report
python translate.py merge
python translate.py audit
```

终止 tmux 会话后，正在请求的块会在下一次启动时从断点恢复。`retry-failed` 仅对最终失败块重新请求；`repair-failed` 使用按页、按段落的保护策略补译。完整性审计须在翻译和补译全部结束后运行。

最终失败块可单独在 tmux 中修复，不会请求已经完成的分块：

```bash
scripts/start-failed-repair.sh
.venv/bin/python translate.py status
cat logs/failed-repair-session.json
```

该脚本使用 Ollama `qwen3.8:latest`、`think=false`、temperature 0.1、timeout 600 秒、workers 1 和每次请求最多 2 次重试。任务结束后会生成失败报告、重建章节、合并全书并运行审计。`status.task_state` 分为 `running`、`completed`、`completed_with_failures`、`stopped`；未运行或修复任务运行时不显示全书 ETA。审计发现可证明的引用标签或技术标识符笔误时，可运行以下无需模型推理的定点修正脚本，然后重新合并与审计：

```bash
PYTHONPATH=. .venv/bin/python scripts/fix-cross-reference-labels.py
PYTHONPATH=. .venv/bin/python scripts/fix-audited-identifiers.py
.venv/bin/python translate.py merge
.venv/bin/python translate.py audit
```

底层命令如下，供需要绕开脚本时使用：

```bash
python translate.py translate-all --backend ollama --workers 1 --chunk-size 8000
python translate.py resume --backend ollama --workers 1 --chunk-size 8000
python translate.py retry-failed --backend ollama --workers 1 --chunk-size 8000
python translate.py failed-report
python translate.py status
python translate.py merge
python translate.py audit
```

`translate-all` 会补齐提取并续译未完成页面；`resume` 直接使用已登记源块；`retry-failed` 只重试最终失败块。`work/progress.json` 保存每块的状态、页码、校验值、重试和性能统计。`audit` 是全书审计，试译阶段运行会因其余页面尚未登记而报告覆盖失败。失败块修复和确定性代码恢复可分别用 `repair-failed`、`restore-code-blocks`。

## 文件与质量

- `glossary.yaml` 是 Linux 内核内存管理术语表。C 代码、汇编、符号名、路径和命令必须保留。
- `work/` 保存提取结果、源块、进度和分块译文；`output/` 保存章节译文；`images/` 保存嵌入位图及矢量图页快照；`logs/` 保存错误日志。
- 原文 PDF、提取内容、图片、日志与完整译文都被 `.gitignore` 排除，避免进入公开仓库。
- PDF 的表格、公式、脚注、跨页段落及矢量图需要人工对照。低文本页保留页标记和提取异常标记，不会静默丢弃。
