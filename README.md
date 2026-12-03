# The Linux Memory Manager 中文技术精译

本仓库保存 Lorenzo Stoakes《The Linux Memory Manager》Early Access PDF 的个人学习译本，用于 Linux 内存管理与源码研究。V2.0 是当前稳定阅读版；不作出版级质量认证，也不公开发布译本。

## 阅读入口

- [V2.0 完整 Markdown 译本](refined/The-Linux-Memory-Manager-V2.0.md)：包含卷首内容、原书目录、十四章及章节导航。
- [分章节译文](refined/)：`00-front-matter.md` 和 `01-*.md` 至 `14-*.md`，适合按章阅读和定位勘误。
- [最终验收报告](refined/reports/v2-final-acceptance.md)：覆盖、缺陷处理、抽样方法及已知局限。
- [逐页覆盖清单](refined/reports/v2-page-coverage.csv)、[逐源单元覆盖清单](refined/reports/v2-source-unit-coverage.csv)和[30 单元语义抽查记录](refined/reports/v2-semantic-sample.md)。

完整译本顶部有十四章导航；正文中的 `<!-- page: ... -->` 是 PDF 物理页码，`<!-- src: ... -->` 对应 [源单元映射表](refined/source-map/)。图片使用 `../images/` 相对路径，因此应保留 `refined/` 与 `images/` 的相对位置阅读。

## 内容与质量边界

本地 PDF 共 1300 个物理页。V2.0 覆盖卷首和十四章，登记 10,288 个源单元。章节、页标记、清单／图／表编号及图片路径已完成结构检查；译写原则见 [高保真技术精译规范](TRANSLATION_STANDARD.md)。本次最终语义审计直接对照 PDF 抽查了十四章共 **30 个源单元**，约占 0.29%。这不是全书逐句语义审校，不能据此宣称全文完全准确或达到出版级质量。

最终验收中发现的卷首目录覆盖缺口（P0）、两条清单图注及一条空白页提取说明（P2）均已修复。当前唯一待人工裁定的译法差异是普通名词 `folio`：术语表规定“页簇”，第 2 章部分叙述保留英文，后续章节主要使用“页簇”；代码标识符始终保留英文。具体位置和建议见[验收报告的术语部分](refined/reports/v2-final-acceptance.md#语义抽查与术语)。稳定版暂不作无上下文批量替换。

原书目录列出印刷第 1287 页的索引，但本地 PDF 在印刷第 1285 页、物理页 1300 结束，**索引正文不在源文档中**。这属于源文档局限，不是译文遗漏；本仓库不自行生成原著索引。原著其余疑似笔误、矛盾和占位交叉引用按原文处理，记录在各章[检查报告](refined/reports/)与[源单元映射表](refined/source-map/)中。代码和图表内容没有完成全书逐行或逐项人工复核。

## 文件结构

| 路径 | 用途 |
|---|---|
| `refined/The-Linux-Memory-Manager-V2.0.md` | V2.0 完整阅读版 |
| `refined/00-*.md`、`refined/01-*.md` 至 `refined/14-*.md` | 卷首及十四章分章译文 |
| `refined/source-map/` | 英文源单元与译文编号对应关系 |
| `refined/reports/` | 分章审计、覆盖清单与最终验收报告 |
| `images/` | 译文引用的图片及原页快照 |
| `glossary.yaml` | 技术术语表 |
| `output/` | V1.0 历史译文；V2.0 不覆盖 |
| `work/`、`logs/` | 本地提取与运行材料，不纳入版本提交 |

## 后续勘误

发现问题时，请记录 PDF **物理页码**、`src` 编号、英文原文、现有译文、问题原因和建议改法。可先查对应的分章译文与 `refined/source-map/`，确认后局部修正，并同步更新完整阅读版、相关映射和审计记录。原著自身的疑点请标明“待人工复核”，不要直接替作者改写。V1.0 `output/` 保持不变。

## 版本与提交

原始版权 PDF、`work/`、日志、缓存、备份和临时文件由 `.gitignore` 排除；`refined/`、`images/` 及审计材料属于本地版本管理范围。提交前查看 `git status` 和暂存差异，避免带入无关文件。`v2.0.0` Tag 需人工确认后在本地创建；本项目不自动推送远程仓库，也不公开发布译本。
