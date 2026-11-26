# The Linux Memory Manager 中文翻译最终交付

生成时间：2026-11-26（北京时间）。原书与译文仅用于个人学习。

## 结果

| 项目 | 结果 |
|---|---:|
| PDF 物理页 | 1300 |
| 正文章节 | 14（另有卷首部分） |
| 登记分块 | 436 |
| 通过分块 | 436 |
| 最终失败分块 | 0 |
| 已完成页 | 1300/1300 |
| 失败块中可由旧候选确定性恢复 | 0（旧失败请求未保存候选全文） |
| 使用 Qwen 补译的原失败分块 | 40 |
| 额外定点模型修正 | 2 处已采用（1 句、1 段）；段落首个候选因漏掉 `init_admin_reserve()` 未采用 |
| 图/表/清单引用标签定点修正 | 80 块、318 处，无整块重译 |
| 标识符及抽样文字定点修正 | 8 块，详见修正记录；另有 1 段抽样重译 |
| 修改前已完成译文 | 396 块，其中 330 块字节未变；其余 66 块只有有记录的定点质量修正，未重新调用模型翻译 |

模型为局域网 Ollama `qwen3.8:latest`，使用 `/api/chat`、`think=false`、temperature `0.1`、timeout `600` 秒、并发 `1`。失败块修复阶段每次请求最多自动重试 `2` 次。修复采用按页和必要时按较小单元翻译；原代码块、标题前缀、数字和技术标识符通过占位符保护并在返回后恢复。40 块中 5 块使用按页策略，35 块使用按页加小单元策略。进度与译文在每块通过校验后持久化。

## 备份与问题分析

- 修改前备份：[state.tar.gz](../backups/pre-repair-20261126T131004Z/state.tar.gz)；SHA-256 文件同目录。
- [失败块逐项分析](failure-analysis.md)与[修改前哈希清单](pre-repair-inventory.json)记录 40 个原始失败块、页码、标题、代码数量和历史校验错误。
- 30 块历史错误为“代码块内容不一致”，10 块为“标题数量或层级不一致”。40 块源文都有页码标记，代码围栏成对，未发现页码标记落在代码围栏内，也没有提取异常标记。由于旧失败请求没有保存候选译文，无法可靠区分每次模型输出究竟改动了代码正文、围栏语言标识，还是标题内容；没有把这些历史错误强行改写为通过。
- 修复时有一块因短片段译文长度比例检查误判；改为对受保护片段之间的较小译文进行合并后评估，同时继续拒绝空译文，并保持整块页码、标题、代码与图片校验。该块重试后通过，复核记录移入 `reports/manual-review/resolved/`。

## 完整性审计

[全书审计报告](audit-report.md)为 **PASS**，17 项检查均通过：436/436 源块及译文、0 失败、1300/1300 页覆盖与页码顺序、标题层级、图片引用与文件、代码围栏及代码逐字内容、图/表/清单引用、Markdown 表格行、占位符全部恢复、技术标识符、推理与提示泄漏、异常重复、明显截断和长段英文遗漏。

合并文档独立核对结果：15 个章节源文件按文件名顺序合并；1300 个页码标记唯一、连续且递增；192 个图片引用均能解析到文件；无遗留 `__KEEP_......__` 占位符。提取后的 Markdown 没有脚注标记或独立展示型 TeX 公式；数学内容主要在原样保留的代码块、正文和少量行内表达式中。源 PDF 中另有 10 页提取异常标记，审计已逐一列出，未静默丢弃。

[语义对照样本](semantic-samples.md)列出 171 页原文与译文，其中包含全部 143 个修复涉及页及每章抽样。人工对照了第 41、82、234、925、1178、1285 页的术语、条件、数字和段落；发现并修正了第 82 页一处重复表述，以及第 1285 页 `admin_reserve_kbytes` 条目语序残缺。第 1285 页原 PDF 本身存在不顺的标点和排版分数 `1/32rd`，定点重译保留了两次 `8 MiB` 提及、该分数及全部函数名；记录在[段落修正记录](semantic-paragraph-correction.json)。自动结构审计和抽样不能证明每句话的语义绝对正确，剩余样本保留供个人复核。

## 交付文件

- [全书合并 Markdown](../output/all-translated.md)
- [分章节 Markdown 目录](../output/)：卷首部分加 14 章，共 15 个文件，可独立阅读。
- [原书图片目录](../images/)：192 个被合并文档引用的资源。
- [专业术语表](../glossary.yaml)
- [翻译进度记录](../work/progress.json)：`task_state=completed`，ETA 为 `null`。
- [最终失败块报告](failed-blocks.md)：0 块。
- [引用修正记录](cross-reference-corrections.json)、[标识符修正记录](identifier-corrections.json)、[短句模型修正记录](targeted-model-correction.json)
- 修复运行日志：`logs/lmm-repair-20261126T131313Z.log` 与 `logs/lmm-repair-20261126T133326Z.log`；会话元数据为 `logs/failed-repair-session.json`。

## 工程改动与验证

修改了 `book_translator/status.py`、`book_translator/repair.py`、`book_translator/audit.py`；新增 `scripts/start-failed-repair.sh`、`scripts/run-failed-repair.sh`、`scripts/fix-cross-reference-labels.py`、`scripts/fix-audited-identifiers.py`；更新 `tests/test_progress.py`、`tests/test_repair.py`、`tests/test_audit.py` 和 `README.md`。状态现在区分 `running`、`completed`、`completed_with_failures`、`stopped`；非运行状态及修复状态不显示误导性的全书 ETA。最终测试：**56 passed**。原有已完成分块的所有实际修改都有修正记录；哈希比对未发现未记录的变动。

## 后续命令

在项目根目录执行：

```bash
.venv/bin/python translate.py status
scripts/start-failed-repair.sh    # 仅在重新出现 failed 分块时启动；只处理 failed
.venv/bin/python translate.py failed-report
PYTHONPATH=. .venv/bin/python scripts/fix-cross-reference-labels.py
PYTHONPATH=. .venv/bin/python scripts/fix-audited-identifiers.py
.venv/bin/python - <<'PY'
from pathlib import Path
from book_translator.pipeline import rebuild_chapter_files
from book_translator.progress import ProgressStore
rebuild_chapter_files(ProgressStore(Path('work/progress.json'), recover_interrupted=False), Path('output'), Path('glossary.yaml'))
PY
.venv/bin/python translate.py merge
.venv/bin/python translate.py audit
```

仅需查看结果时，读取 `reports/audit-report.md` 和 `reports/failed-blocks.md` 即可。PDF、原文分块、图片、日志和完整译文未上传至公开仓库。
