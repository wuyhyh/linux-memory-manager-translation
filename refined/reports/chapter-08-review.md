# 第八章《操作用户态内存》V2.0 精译检查

范围：PDF 物理页 552–639。译文 `refined/08-manipulating-userland-memory.md`；原文对应表 `refined/source-map/08-manipulating-userland-memory.md`。物理页 639 的章末与页 640 的第九章起始已对照 PDF 核实。

## 结构审计

| 检查项 | 结果 |
|---|---|
| 源单元对应 | 对应表 606 个编号；译文 604 个独立 `src` 标记。`P0552-02`、`P0552-03` 与 `P0552-01` 合并为章节排版标题，其余编号一一对应；无缺失或重复 |
| 物理页标记 | 552–639，共 88 页，连续有序 |
| 代码围栏 | 256 个围栏标记，配成 128 对；跨页清单按物理页续接 |
| 图片引用 | 3 处，原页快照均存在，包括表 8-1、表 8-2 与图 8-1 |
| 变更检查 | `git diff --check` 通过；`output/` 与此前完成的 V2.0 章节未修改 |

## 语义核对

- 页 552–566：uaccess 与 GUP 的不同语义、异常表修复、`access_ok()`、表 8-1 的函数属性、`FOLL_GET` 与 `FOLL_PIN`、长期固定和 17 个 GUP 标志。表 8-1 和图 8-1 对照原页；`GUP_PIN_COUNTING_BIAS` 的 2¹⁰ 已按原页核对。
- 页 567–591：各 GUP 接口的 `pages`、`mm`、`locked` 约束；页迁移、缺页重试、主循环中的 VMA 权限和未映射／无 `struct page` 分支；`follow_page_mask()` 逐级页表遍历。
- 页 592–618：`follow_page_pte()` 的写权限与解除共享条件、`gup_must_unshare()`、PTE 锁、快速 GUP 的 `write_protect_seq` 竞争检查、PMD/PTE 值复查、页簇引用与固定计数。表 8-2 的 17 行对照 PDF 快照。
- 页 619–639：`__mm_populate()` 的 VMA 遍历与 `VM_LOCKONFAULT` 例外，`mlock()`／`mlock2()` 的资源限制和权限，`mremap()` 的移动与保留原映射条件，`madvise()` 各标志的适用范围、VMA 锁类型、范围空隙处理及拆分／合并。章末 PDF 原文段落逐项对照。

以上为结构检查与代表性语义核对；尚未进行独立的全章逐句复校，不能据此宣称出版级质量。源代码保持英文，并按源页分段复制；部分 PDF 文字层将长注释、签名或表达式折行，需以后独立代码校勘。

## 待复核事项

- P0554-04 关于两个复制函数在失败时清零的概称与代码范围疑有差异；P0574-03 关于迁移“不可移动”页簇的说法与代码疑有差异。
- P0596-02 原书称页“不是独占匿名页”，与 `can_follow_write_pte()` 中 `PageAnonExclusive(page)` 条件相反；P0599-02 原书称 `FOLL_DIRTY`，而相邻清单检验 `FOLL_WRITE`。
- P0608-03 原书称“图 8-2”，附近是“表 8-2”；P0608-05 称 `__gup_longterm_locked()`，代码调用 `__gup_longterm_unlocked()`。P0621-09 称 `mlockall()` 锁定“系统中的全部内存”，与进程作用域疑有出入。
- P0628-11 原书称 `MADV_SEQUENTIAL` 设置 `VM_RAND_READ`，而清单 8-74 使用 `VM_SEQ_READ`；P0639-05 的 `Listing ??` 为原书未解析占位符。上述均忠实译出并在对应表记录，未擅改原书观点。
