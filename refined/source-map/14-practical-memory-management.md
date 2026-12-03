# 第十四章《实用内存管理》源文对应表

原著 PDF 物理页 1232–1300；译文 `refined/14-practical-memory-management.md`。PDF 为最终依据，`work/pages/` 仅作提取辅助。

## PDF 物理页 1232

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1232-01 | `14` 章节编号 | 与 P1232-02、03 合并为章节排版标题 |
| P1232-02 | `PRACTICAL MEMORY` | 与 P1232-01、03 合并；辅助提取误断词 |
| P1232-03 | `MANAGEMENT` | 与 P1232-01、02 合并；辅助提取误断词 |
| P1232-04 | `We've explored the detailed internals` | 同号 `src` |
| P1232-05 | `What users interact with` | 同号 `src` |
| P1232-06 | `Userland libc memory allocation functions` | 同号 `src` |
| P1232-07 | `Reading procfs and sysfs interfaces` | 同号 `src` |
| P1232-08 | `Tunables` | 同号 `src` |

## PDF 物理页 1233

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1233-01 | `Crash reports and sysrq` | 同号 `src` |
| P1233-02 | `Memory manipulation via syscalls` | 同号 `src`；原文 `Memory ranges can locked` 缺 `be`，照意译 |
| P1233-03 | `Tracking memory usage` | 同号 `src`；原书重复提及 `soft-dirty`，照录 |
| P1233-04 | `Examining page table metadata` | 同号 `src`；辅助提取误将后半段置入代码围栏，按 PDF 恢复正文 |
| P1233-05 | `Raw access to process memory` | 同号 `src` |
| P1233-06 | `Copying memory` | 同号 `src`；辅助提取误将后半段置入代码围栏，按 PDF 恢复正文 |
| P1233-07 | `Sharing memory` | 同号 `src`；原文 `parent and forked child processes, children` 表述重复，照录 |
| P1233-08 | `userfaultfd` | 同号 `src` |
| P1233-09 | `ptrace()` | 同号 `src` |
| P1233-10 | `mincore()` | 同号 `src` |
| P1233-11 | `Covering each of these` | 同号 `src` |

## PDF 物理页 1234

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1234-01 | `14.1 Measuring free memory` | 同号 `src` |
| P1234-02 | `When trying to determine` | 同号 `src` |
| P1234-03 | `free` 命令输出 | 同号 `src`；按 PDF 保留物理折行 |
| P1234-04 | `Listing 14-1: free example` | 同号 `src` |
| P1234-05 | `By default the output` | 同号 `src` |
| P1234-06 | `free -h` 命令输出 | 同号 `src`；按 PDF 保留物理折行 |
| P1234-07 | `Listing 14-2: free -h example` | 同号 `src` |
| P1234-08 | `There are a number of other options` | 同号 `src` |
| P1234-09 | `In order to determine precisely` | 同号 `src` |
| P1234-10 | `/proc/meminfo` 命令输出 | 同号 `src`；输出完整，下页为图注 |

## PDF 物理页 1235

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1235-01 | `Listing 14-3` | 同号 `src`；接上页清单 |
| P1235-02 | `It is this interface` | 同号 `src` |
| P1235-03 | `total = MemTotal` | 同号 `src` |
| P1235-04 | `used = MemTotal - MemAvailable` | 同号 `src` |
| P1235-05 | `free = MemFree` | 同号 `src` |
| P1235-06 | `shared = Shmem` | 同号 `src` |
| P1235-07 | `buff/cache = Buffers + Cached + SReclaimable` | 同号 `src` |
| P1235-08 | `available = MemAvailable` | 同号 `src` |
| P1235-09 | `NOTE See https://gitlab.com/procps-ng` | 同号 `src`；辅助提取误置代码围栏，按 PDF 注释恢复 |
| P1235-10 | `The most important metric` | 同号 `src` |
| P1235-11 | `The value is heuristic by nature` | 同号 `src` |
| P1235-12 | `The algorithm for determining` | 同号 `src` |

## PDF 物理页 1236

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1236-01 | `Determine the sum of the low water marks` | 同号 `src` |
| P1236-02 | `Initialise available memory` | 同号 `src` |
| P1236-03 | `Calculate the total size of the page cache` | 同号 `src` |
| P1236-04 | `Calculate the sum of reclaimable slab memory` | 同号 `src` |
| P1236-05 | `NOTE An added complication` | 同号 `src` |
| P1236-06 | `So in summary` | 同号 `src` |
| P1236-07 | `14.1.1 Kernel implementation of MemAvailable` | 同号 `src` |
| P1236-08 | `The function which generates the data` | 同号 `src` |
| P1236-09a | 清单 14-4 前段 | 同号 `src`；续 P1237-01b |

## PDF 物理页 1237

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1237-01b | 清单 14-4 后段 | 同号 `src`；续 P1236-09a；按 PDF 拼接物理折行 |
| P1237-02 | `Listing 14-4` | 同号 `src` |
| P1237-03 | `This function utilises global_node_page_state()` | 同号 `src`；原文 `LRU_BASE + NR_LRU_BASE` 照录，虽代码为不同用法 |
| P1237-04 | `The global_node_page_state() function is additionally` | 同号 `src` |

## PDF 物理页 1238

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1238-01 | `The global_zone_page_state() function` | 同号 `src` |
| P1238-02 | `14.1.2 Higher order folios` | 同号 `src` |
| P1238-03 | `It most cases all a user need know` | 同号 `src`；原书 `It most cases` 疑为 `In most cases` |
| P1238-04 | `The concept of page orders` | 同号 `src` |
| P1238-05 | `Folios of higher order` | 同号 `src`；PDF 上标以数学语义恢复 |
| P1238-06 | `The buddy allocator aggregates` | 同号 `src` |
| P1238-07 | `Order-0 pages are therefore` | 同号 `src` |
| P1238-08 | `For higher order folios` | 同号 `src` |
| P1238-09 | `In addition, NUMA systems` | 同号 `src` |
| P1238-10 | `NOTE It may also be the case` | 同号 `src` |
| P1238-11 | `It is therefore useful` | 同号 `src` |
| P1238-12 | `/proc/buddyinfo` 命令输出 | 同号 `src`；保留 PDF 物理折行 |
| P1238-13 | `Listing 14-5` | 同号 `src` |

## PDF 物理页 1239

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1239-01 | `Each column relates to a folio order` | 同号 `src` |
| P1239-02 | `14.1.3 Summary` | 同号 `src` |
| P1239-03 | `Use free or MemAvailable` | 同号 `src` |
| P1239-04 | `If higher order folio fragmentation` | 同号 `src` |
| P1239-05 | `14.2 Measuring the memory usage of a process` | 同号 `src` |
| P1239-06 | `Often a user will want` | 同号 `src` |
| P1239-07 | `The most direct means` | 同号 `src` |
| P1239-08 | `NOTE The /proc/$pid/statm interface` | 同号 `src` |
| P1239-09 | `Here we will focus` | 同号 `src` |
| P1239-10 | `The first port of call` | 同号 `src` |
| P1239-11 | `/proc/$pid/status` 命令输出 | 同号 `src` |
| P1239-12 | `Listing 14-6` | 同号 `src` |
| P1239-13 | `Examining each` | 同号 `src` |
| P1239-14 | `VmHWM` | 同号 `src` |

## PDF 物理页 1240

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1240-01 | `VmRSS` | 同号 `src` |
| P1240-02 | `RssAnon` | 同号 `src` |
| P1240-03 | `RssFile` | 同号 `src` |
| P1240-04 | `RssShmem` | 同号 `src`；原书未解析的 `section ??` 照录 |
| P1240-05 | `These value are derived` | 同号 `src` |
| P1240-06 | `As a result, these values` | 同号 `src` |
| P1240-07 | `It's also worth noting` | 同号 `src` |
| P1240-08 | `If a user wants to determine precise` | 同号 `src` |
| P1240-09a | `/proc/$pid/smaps_rollup` 输出前段 | 同号 `src`；续 P1241-01b |

## PDF 物理页 1241

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1241-01b | `/proc/$pid/smaps_rollup` 输出后段 | 同号 `src`；续 P1240-09a；辅助提取误将清单标题并入代码围栏 |
| P1241-02 | `Listing 14-7` | 同号 `src` |
| P1241-03 | `This walks the process address space's VMAs` | 同号 `src` |
| P1241-04 | `14.2.1 Proportional Set Size` | 同号 `src` |
| P1241-05 | `If multiple processes map a file` | 同号 `src` |
| P1241-06 | `Therefore it is not quite right` | 同号 `src` |
| P1241-07 | `In listing 14-7 we can see` | 同号 `src` |
| P1241-08 | `See below in section 14.5.2` | 同号 `src` |
| P1241-09 | `14.2.2 Summary` | 同号 `src` |
| P1241-10 | `Generally, it's sufficient` | 同号 `src`；原书称 `Rss`，而前列出的 `/proc/$pid/status` 为 `VmRSS`，照录 |
| P1241-11 | `However, if you require absolute precision` | 同号 `src` |
| P1241-12 | `14.3 Memory mapping using mmap()` | 同号 `src` |
| P1241-13 | `The mmap() function is the most direct` | 同号 `src` |

## PDF 物理页 1242

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1242-01 | `However there are circumstances` | 同号 `src` |
| P1242-02 | `See section 5.0.2` | 同号 `src` |
| P1242-03 | `The mmap() command is comprised` | 同号 `src` |
| P1242-04 | `The addr parameter specifies` | 同号 `src` |
| P1242-05 | `The length parameter specifies` | 同号 `src`；原文重复说 `prot and flags` 指定保护位、`flags` 指定映射标志，照录 |
| P1242-06 | `Finally, fd specifies` | 同号 `src` |
| P1242-07 | `Again, see section 5.0.2` | 同号 `src` |
| P1242-08 | `14.3.1 Mapping anonymous memory` | 同号 `src` |
| P1242-09 | `Therefore, a typical invocation` | 同号 `src` |
| P1242-10a | 清单 14-8 前段 | 同号 `src`；辅助提取把第 7 行误作标题，按 PDF 代码恢复 |

## PDF 物理页 1243

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1243-01b | 清单 14-8 后段 | 同号 `src`；续 P1242-10a |
| P1243-02 | `Listing 14-8` | 同号 `src` |
| P1243-03 | `We specify PROT_READ` | 同号 `src` |
| P1243-04 | `We must always check whether mmap()` | 同号 `src`；辅助提取误作标题 |
| P1243-05 | `14.3.2 Mapping a file` | 同号 `src` |
| P1243-06 | `Mapping a file is rather more useful` | 同号 `src`；辅助提取误作标题 |
| P1243-07a | 清单 14-9 前段 | 同号 `src`；辅助提取把第 9 行误作标题，按 PDF 代码恢复 |

## PDF 物理页 1244

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1244-01b | 清单 14-9 后段 | 同号 `src`；续 P1243-07a |
| P1244-02 | `Listing 14-9` | 同号 `src` |
| P1244-03 | `Here we map the file at offset 0` | 同号 `src` |
| P1244-04 | `Note that we do not need to keep the file open` | 同号 `src` |
| P1244-05 | `We synchronise our changes to disk` | 同号 `src`；未解析的 `section ??` 照录 |
| P1244-06 | `This synchronously writes our changes` | 同号 `src`；原文结尾 `it is not necessarily` 语法残缺，按上下文译出 |
| P1244-07 | `Importantly – like anything mapped by mmap()` | 同号 `src` |
| P1244-08 | `In this instance, those writes` | 同号 `src` |
| P1244-09 | `However, what if we map a range larger` | 同号 `src`；原文截断条件措辞略含糊，按页范围谨慎译出 |

## PDF 物理页 1245

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1245-01 | `It is also important to note` | 同号 `src` |
| P1245-02 | `Note that a file being removed` | 同号 `src` |
| P1245-03 | `14.3.3 Private file mapping` | 同号 `src` |
| P1245-04 | `There are instances where the semantics required` | 同号 `src` |
| P1245-05 | `This can be achieved by setting` | 同号 `src` |
| P1245-06 | `However, it is important to remain mindful` | 同号 `src`；原书关于 `MAP_PRIVATE` 映射写入后遇截断的结论照录，待最终验收复核 |
| P1245-07 | `Examining an example` | 同号 `src` |
| P1245-08a | 清单 14-10 前段 | 同号 `src`；下页续接 |

## PDF 物理页 1246

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1246-01b | 清单 14-10 后段 | 同号 `src`；续 P1245-08a；原书条件 `chr == 'z'` 照录 |
| P1246-02 | `Listing 14-10` | 同号 `src` |
| P1246-03 | `This program loops updating` | 同号 `src` |
| P1246-04 | `However, if another process were to write` | 同号 `src`；原书关于私有写时复制页因其他进程写文件而重置的结论照录，待最终验收复核 |

## PDF 物理页 1247

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1247-01 | `14.3.4 Fixed mappings` | 同号 `src` |
| P1247-02 | `It can be useful to establish` | 同号 `src` |
| P1247-03 | `We can achieve this` | 同号 `src` |
| P1247-04 | `It is important, however` | 同号 `src`；原书先建立映射再覆盖的表述照录 |
| P1247-05 | `If you wish to insist` | 同号 `src` |
| P1247-06 | `However, if you wish is not so much` | 同号 `src` |
| P1247-07 | `A PROT_NONE mapping can be as large` | 同号 `src` |
| P1247-08 | `Considering an example` | 同号 `src` |
| P1247-09a | 清单 14-11 前段 | 同号 `src`；下页续接 |

## PDF 物理页 1248

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1248-01b | 清单 14-11 后段 | 同号 `src`；续 P1247-09a |
| P1248-02 | `Listing 14-11` | 同号 `src` |
| P1248-03 | `This maps a giant 4 TiB span` | 同号 `src` |
| P1248-04 | `14.4 Interpreting Out Of Memory reports` | 同号 `src` |
| P1248-05 | `When the Out Of Memory (OOM) killer` | 同号 `src` |
| P1248-06a | 清单 14-12 报告第 1 段 | 同号 `src`；辅助文本确定性复制，物理折行保留 |

## PDF 物理页 1249

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1249-01b | 清单 14-12 报告第 2 段 | 同号 `src`；续 P1248-06a，物理折行保留 |

## PDF 物理页 1250

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1250-01b | 清单 14-12 报告第 3 段 | 同号 `src`；续 P1249-01b，物理折行保留 |

## PDF 物理页 1251

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1251-01b | 清单 14-12 报告第 4 段 | 同号 `src`；续 P1250-01b，物理折行保留；下页图注 |

## PDF 物理页 1252

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1252-01 | `Listing 14-12` | 同号 `src` |
| P1252-02 | `This is rather intimidating` | 同号 `src`；原书 `feels` 重复，译义保留 |
| P1252-03 | `14.4.1 Failed allocation statistics` | 同号 `src` |
| P1252-04 | `The first line in the output` | 同号 `src` |
| P1252-05 | 失败分配日志行 | 同号 `src` |
| P1252-06 | `Listing 14-13` | 同号 `src` |
| P1252-07 | `This identifies the process` | 同号 `src` |
| P1252-08 | `This line, generated by dump_header()` | 同号 `src` |
| P1252-09 | `Invoking process name` | 同号 `src` |
| P1252-10 | `GFP mask` | 同号 `src` |
| P1252-11 | `Requested folio order` | 同号 `src` |
| P1252-12a | `oom_score_adj` 前半 | 同号 `src`；续 P1253-01b |

## PDF 物理页 1253

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1253-01b | `considered for OOM killing` | 同号 `src`；续 P1252-12a；辅助提取误作标题 |
| P1253-02 | `NOTE The out of memory killer` | 同号 `src` |
| P1253-03 | `14.4.2 Stack trace` | 同号 `src` |
| P1253-04 | `Immediately following this` | 同号 `src`；辅助提取误作标题 |
| P1253-05 | OOM 栈跟踪日志 | 同号 `src` |
| P1253-06 | `Listing 14-14` | 同号 `src` |

## PDF 物理页 1254

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1254-01 | `Importantly, the first line` | 同号 `src` |
| P1254-02 | `The header additionally indicates` | 同号 `src` |
| P1254-03 | `Finally, we observe` | 同号 `src` |
| P1254-04 | `We can observe that the page allocation` | 同号 `src` |
| P1254-05 | `14.4.3 Global free page statistics` | 同号 `src` |
| P1254-06 | `Following this information` | 同号 `src` |
| P1254-07 | 全局内存信息日志 | 同号 `src` |
| P1254-08 | `Listing 14-15` | 同号 `src` |
| P1254-09 | `This provides a summary` | 同号 `src` |
| P1254-10 | `All values in this section` | 同号 `src` |
| P1254-11 | `Each of these other than free_pcp` | 同号 `src`；辅助提取误置代码围栏，按 PDF 恢复正文 |
| P1254-12 | `active_anon` | 同号 `src` |
| P1254-13a | `inactive_anon` 前半 | 同号 `src`；续 P1255-01b |

## PDF 物理页 1255

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1255-01b | `which have not been recently used` | 同号 `src`；续 P1254-13a |
| P1255-02 | `isolated_anon` | 同号 `src` |
| P1255-03 | `active_file` | 同号 `src` |
| P1255-04 | `inactive_file` | 同号 `src` |
| P1255-05 | `isolated_file` | 同号 `src` |
| P1255-06 | `unevictable` | 同号 `src`；原书称不可逐出页未维持在链表上，照录 |
| P1255-07 | `dirty` | 同号 `src`；原书未解析 `see ??` 照录 |

## PDF 物理页 1256

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1256-01 | `writeback` | 同号 `src`；未解析 `section ??` 照录 |
| P1256-02 | `slab_reclaimable` | 同号 `src`；未解析 `section ??` 照录 |
| P1256-03 | `slab_unreclaimable` | 同号 `src` |
| P1256-04 | `mapped` | 同号 `src` |
| P1256-05 | `shmem` | 同号 `src` |
| P1256-06 | `pagetables` | 同号 `src` |
| P1256-07 | `bounce` | 同号 `src` |
| P1256-08 | `kernel_misc_reclaimable` | 同号 `src` |
| P1256-09 | `free` | 同号 `src` |
| P1256-10a | `free_pcp` 前半 | 同号 `src`；续 P1257-01b |

## PDF 物理页 1257

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1257-01b | `This value therefore` | 同号 `src`；续 P1256-10a |
| P1257-02 | `free_cma` | 同号 `src` |
| P1257-03 | `14.4.4 Per-node statistics` | 同号 `src` |
| P1257-04 | `Next, statistics are displayed` | 同号 `src` |
| P1257-05 | 每节点统计日志 | 同号 `src` |
| P1257-06 | `Listing 14-16` | 同号 `src` |
| P1257-07 | `These largely provide the same data` | 同号 `src` |
| P1257-08 | `shmem_thp` | 同号 `src` |
| P1257-09 | `shmem_pmdmapped` | 同号 `src` |
| P1257-10 | `anon_thp` | 同号 `src` |
| P1257-11 | `writeback_tmp` | 同号 `src` |
| P1257-12 | `kernel_stack` | 同号 `src` |
| P1257-13a | `all_unreclaimable?` 前半 | 同号 `src`；续 P1258-01b |

## PDF 物理页 1258

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1258-01b | `At this stage, the node` | 同号 `src`；续 P1257-13a |
| P1258-02 | `14.4.5 Zone-specific statistics` | 同号 `src` |
| P1258-03 | `And then zone-specific statistics` | 同号 `src` |
| P1258-04 | 每内存区统计日志 | 同号 `src` |
| P1258-05 | `Listing 14-17` | 同号 `src` |
| P1258-06 | `Importantly, the watermarks` | 同号 `src` |
| P1258-07 | `See section 2.4` | 同号 `src` |
| P1258-08 | `When free memory dips below` | 同号 `src` |
| P1258-09 | `Examining the example watermarks` | 同号 `src` |

## PDF 物理页 1259

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1259-01 | `Table 14-1` | 同号 `src`；按 PDF 原页逐格恢复；DMA32 高水位线在原书表中为异常串 `37,57,628`，照录记疑 |
| P1259-02 | `In the output shown in listing 14-17` | 同号 `src` |
| P1259-03 | `Each of the low reserve statistics` | 同号 `src` |
| P1259-04 | `If we take into account` | 同号 `src` |
| P1259-05 | `Table 14-2` | 同号 `src`；按 PDF 原页逐格恢复，原书 DMA32 低水位线为 `31432`，照录 |
| P1259-06 | `Factoring in the low memory reserve` | 同号 `src`；与表 14-2 的 DMA32 数值（空闲量 44,940 大于最低水位 25,148）矛盾，照录记疑 |
| P1259-07 | `Note that, if any zone` | 同号 `src` |
| P1259-08 | `Each zone within each node` | 同号 `src`；原书称全部以基本页表示，但上述日志为 kB，照录记疑 |
| P1259-09 | `free` | 同号 `src` |
| P1259-10 | `boost` | 同号 `src`；辅助提取整页快照仅用于核表，不作为正文图示 |

## PDF 物理页 1260

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1260-01 | `min` | 同号 `src` |
| P1260-02 | `low` | 同号 `src` |
| P1260-03 | `high` | 同号 `src` |
| P1260-04 | `reserved_highatomic` | 同号 `src` |
| P1260-05 | `active_anon` | 同号 `src` |
| P1260-06 | `inactive_anon` | 同号 `src` |
| P1260-07 | `active_file` | 同号 `src`；原书称活跃 LRU 文件页更可能很快被回收，与通常活跃／非活跃语义相反，照录 |
| P1260-08 | `inactive_file` | 同号 `src`；原书称非活跃 LRU 文件页较不可能很快被回收，照录 |
| P1260-09 | `unevictable` | 同号 `src` |
| P1260-10 | `writepending` | 同号 `src`；未解析 `section ??` 照录 |
| P1260-11 | `present` | 同号 `src` |
| P1260-12 | `managed` | 同号 `src` |

## PDF 物理页 1261

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1261-01 | `mlocked` | 同号 `src` |
| P1261-02 | `bounce` | 同号 `src`；原书误指上文第 14.2 节，照录 |
| P1261-03 | `free_pcp` | 同号 `src` |
| P1261-04 | `local_pcp` | 同号 `src` |
| P1261-05 | `free_cma` | 同号 `src` |
| P1261-06 | `14.4.6 Zone buddy page statistics` | 同号 `src` |
| P1261-07 | `After this each node and zone` | 同号 `src` |
| P1261-08 | 各内存区伙伴页日志 | 同号 `src` |
| P1261-09 | `Listing 14-18` | 同号 `src` |
| P1261-10 | `These list available buddy allocator pages` | 同号 `src`；上标按 PDF 数学语义恢复 |
| P1261-11a | `At the end of the report` 前半 | 同号 `src`；续 P1262-01b |

## PDF 物理页 1262

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1262-01b | `of letters in parentheses` | 同号 `src`；续 P1261-11a |
| P1262-02 | `Migrate types determine` | 同号 `src` |
| P1262-03 | `When memory is freed back` | 同号 `src` |
| P1262-04 | `However, if a single page` | 同号 `src` |
| P1262-05 | `See section 2.5` | 同号 `src` |
| P1262-06 | `U – MIGRATE_UNMOVABLE` | 同号 `src` |
| P1262-07 | `M – MIGRATE_MOVABLE` | 同号 `src` |
| P1262-08 | `E – MIGRATE_RECLAIMABLE` | 同号 `src`；原书标签为 `Movable`，照录 |
| P1262-09 | `H – MIGRATE_HIGHATOMIC` | 同号 `src` |
| P1262-10 | `C – MIGRATE_CMA` | 同号 `src` |
| P1262-11 | `I – MIGRATE_ISOLATE` | 同号 `src` |
| P1262-12 | `If memory of one migrate type` | 同号 `src` |
| P1262-13 | `In the worst case` | 同号 `src` |
| P1262-14 | `Some useful rules of thumb` | 同号 `src` |

## PDF 物理页 1263

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1263-01 | `Migrate types of H, C and I` | 同号 `src` |
| P1263-02 | `Migrate types at pageblock order` | 同号 `src` |
| P1263-03 | `Equally, migrate types at half-pageblock order` | 同号 `src` |
| P1263-04 | `Allocations of unmovable or reclaimable memory` | 同号 `src` |
| P1263-05 | `Generally speaking, these values` | 同号 `src` |
| P1263-06 | `Expanding the buddy statistics` | 同号 `src` |
| P1263-07 | `Table 14-3` | 同号 `src`；按 PDF 原页核表，辅助整页快照不作为正文图示 |
| P1263-08 | `14.4.7 Global statistics` | 同号 `src` |
| P1263-09 | `The 'Show memory' portion` | 同号 `src` |
| P1263-10 | 全局统计日志 | 同号 `src` |
| P1263-11 | `Listing 14-19` | 同号 `src` |
| P1263-12 | `Each statistic here` | 同号 `src` |
| P1263-13 | `Note that all of the above` | 同号 `src`；下页续示例 |

## PDF 物理页 1264

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1264-01 | `echo m | sudo tee /proc/sysrq-trigger` | 同号 `src` |
| P1264-02 | `Listing 14-20` | 同号 `src` |
| P1264-03 | `14.4.8 Out of memory killer report` | 同号 `src` |
| P1264-04 | `Finally, the decision process` | 同号 `src`；辅助提取误作标题 |
| P1264-05a | 清单 14-21 报告前段 | 同号 `src`；辅助文本确定性复制，PDF 页起止核对 |

## PDF 物理页 1265

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1265-01b | 清单 14-21 报告后段 | 同号 `src`；续 P1264-05a，物理折行保留 |
| P1265-02 | `Listing 14-21` | 同号 `src` |
| P1265-03 | `This lists all running processes` | 同号 `src`；未解析 `section ??` 照录 |

## PDF 物理页 1266

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1266-01 | `This output is generated from dump_tasks()` | 同号 `src` |
| P1266-02 | `Therefore, when userland encounters` | 同号 `src` |
| P1266-03 | `The total virtual address space` | 同号 `src` |
| P1266-04 | `Tthe OOM killer displays` | 同号 `src`；原书 `Tthe` 笔误按意译 |
| P1266-05 | `Finally, a summary is shown` | 同号 `src` |
| P1266-06 | `See the out of memory killer chapter` | 同号 `src` |
| P1266-07 | `14.5 procfs memory interfaces` | 同号 `src` |
| P1266-08 | `The procfs file system provides` | 同号 `src` |
| P1266-09 | `There are a number of different` | 同号 `src` |
| P1266-10 | `/proc/vmstat` | 同号 `src` |
| P1266-11 | `/proc/meminfo` | 同号 `src` |
| P1266-12 | `/proc/zoneinfo` | 同号 `src` |
| P1266-13 | `/proc/buddyinfo` | 同号 `src` |

## PDF 物理页 1267

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1267-01 | `/proc/pagetypeinfo` | 同号 `src`；原文 `page back order` 疑为 `page block order`，按本段可核实上下文译“页块阶数” |
| P1267-02 | `/proc/pressure/memory` | 同号 `src` |
| P1267-03 | `/proc/slabinfo` | 同号 `src` |
| P1267-04 | `/proc/vmallocinfo` | 同号 `src` |
| P1267-05 | `/proc/kcore` | 同号 `src` |
| P1267-06 | `/proc/kpagecount, /proc/kpageflags` | 同号 `src` |
| P1267-07a | `/proc/$pid/status, /proc/$pid/stat, /proc/$pid/statm` 前半 | 同号 `src`；续 P1268-01b |

## PDF 物理页 1268

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1268-01b | `the current and high watermark Resident Set Size` | 同号 `src`；续 P1267-07a |
| P1268-02 | `/proc/$pid/maps, /proc/$pid/smaps, /proc/$pid/smaps_rollup` | 同号 `src` |
| P1268-03 | `/proc/$pid/map_files` | 同号 `src` |
| P1268-04 | `/proc/$pid/numa_map` | 同号 `src`；原书文件名用单数，照录 |
| P1268-05 | `/proc/$pid/oom_score, /proc/$pid/oom_adj, /proc/$pid/oom_score_adj` | 同号 `src` |
| P1268-06 | `/proc/$pid/pagemap` | 同号 `src` |

## PDF 物理页 1269

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1269-01 | `/proc/$pid/mem` | 同号 `src` |
| P1269-02 | `These interfaces are largely` | 同号 `src` |
| P1269-03 | `14.5.1 A quick tour: Physical memory` | 同号 `src` |
| P1269-04 | `Let's examine the state` | 同号 `src` |
| P1269-05 | `/proc/meminfo` 三字段输出 | 同号 `src` |
| P1269-06 | `Listing 14-22` | 同号 `src` |
| P1269-07 | `These fields are calculated` | 同号 `src` |
| P1269-08 | `Next, examining /proc/zoneinfo` | 同号 `src` |
| P1269-09a | 清单 14-23 前段 | 同号 `src`；续 P1270-01b |

## PDF 物理页 1270

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1270-01b | 清单 14-23 后段 | 同号 `src`；续 P1269-09a |
| P1270-02 | `Listing 14-23` | 同号 `src` |
| P1270-03 | `The first zone in each node` | 同号 `src` |
| P1270-04 | `Following this are per-zone statistics` | 同号 `src`；辅助提取误作标题，按 PDF 恢复正文 |
| P1270-05a | 清单 14-24 前段 | 同号 `src`；下页续接 |

## PDF 物理页 1271

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1271-01b | 清单 14-24 后段 | 同号 `src`；续 P1270-05a |
| P1271-02 | `Listing 14-24` | 同号 `src` |
| P1271-03 | `All values are expressed in base pages` | 同号 `src` |
| P1271-04 | `free` | 同号 `src` |
| P1271-05 | `boost` | 同号 `src` |
| P1271-06 | `min` | 同号 `src` |
| P1271-07 | `low` | 同号 `src` |
| P1271-08 | `high` | 同号 `src` |
| P1271-09 | `spanned` | 同号 `src` |
| P1271-10 | `present` | 同号 `src` |
| P1271-11 | `managed` | 同号 `src` |

## PDF 物理页 1272

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1272-01 | `protection` | 同号 `src` |
| P1272-02 | `See section 2.4 for more on zones` | 同号 `src` |
| P1272-03 | `count` | 同号 `src` |
| P1272-04 | `high` | 同号 `src` |
| P1272-05 | `batch` | 同号 `src` |
| P1272-06 | `vm stats threshold` | 同号 `src` |
| P1272-07 | `There are separate page sets` | 同号 `src` |
| P1272-08 | `If we wish to examine` | 同号 `src` |
| P1272-09 | `/proc/buddyinfo` 输出 | 同号 `src`；PDF 物理折行保留 |
| P1272-10 | `Listing 14-25` | 同号 `src` |
| P1272-11 | `This very simply outputs` | 同号 `src` |
| P1272-12 | `Table 14-4` | 同号 `src`；按 PDF 原页快照逐格恢复，快照不作为正文图示 |
| P1272-13 | `See section 2.7` | 同号 `src` |

## PDF 物理页 1273

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1273-01 | `/proc/pagetypeinfo` 输出 | 同号 `src`；辅助文本确定性复制 |
| P1273-02 | `Listing 14-26` | 同号 `src` |
| P1273-03 | `Here each individual set of free pages` | 同号 `src` |
| P1273-04 | `The free page output is determined` | 同号 `src` |

## PDF 物理页 1274

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1274-01 | `14.5.2 A quick tour: Virtual memory` | 同号 `src` |
| P1274-02 | `Userland virtual memory` | 同号 `src` |
| P1274-03 | `Other than the data available` | 同号 `src` |
| P1274-04 | `Let's examine these interfaces` | 同号 `src`；辅助提取误作标题 |
| P1274-05 | `/proc/$pid/status` 示例 | 同号 `src` |
| P1274-06 | `Listing 14-27` | 同号 `src` |
| P1274-07 | `This indicates that its current` | 同号 `src` |
| P1274-08 | `Examining the /proc/$pid/maps` | 同号 `src`；辅助提取误作标题 |
| P1274-09a | 清单 14-28 前段 | 同号 `src`；下页续接 |

## PDF 物理页 1275

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1275-01b | 清单 14-28 后段 | 同号 `src`；续 P1274-09a |
| P1275-02 | `Listing 14-28` | 同号 `src` |
| P1275-03 | `This shows virtual address ranges` | 同号 `src` |
| P1275-04 | `After the address range` | 同号 `src` |
| P1275-05 | `If the mapping is file-backed` | 同号 `src` |
| P1275-06 | `If a file-backed mapping` | 同号 `src` |
| P1275-07 | `In addition certain anonymous mappings` / `vDSO` | 同号 `src`；原书对 `VMA->mm` 与 vDSO 的判定照录，待最终验收复核 |
| P1275-08 | `Heap` | 同号 `src` |
| P1275-09 | `Stack` | 同号 `src` |
| P1275-10 | `Each VMA's output` | 同号 `src` |
| P1275-11 | `This provides the basic details` | 同号 `src` |

## PDF 物理页 1276

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1276-01 | `/proc/$pid/smaps` 示例 | 同号 `src` |
| P1276-02 | `Listing 14-29` | 同号 `src` |
| P1276-03 | `After showing a line` | 同号 `src` |
| P1276-04 | `Size` | 同号 `src`；辅助提取误置代码围栏，按 PDF 列表恢复 |
| P1276-05 | `Rss` | 同号 `src` |
| P1276-06a | `Pss` 前半 | 同号 `src`；续 P1277-01b |

## PDF 物理页 1277

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1277-01b | `mapping the shared page cache` | 同号 `src`；续 P1276-06a |
| P1277-02 | `Pss_Dirty` | 同号 `src` |
| P1277-03 | `Shared_Clean` | 同号 `src` |
| P1277-04 | `Shared_Dirty` | 同号 `src` |
| P1277-05 | `Private_Clean` | 同号 `src` |
| P1277-06 | `Private_Dirty` | 同号 `src`；原书称私有内存永不可清理，照录待验收复核 |
| P1277-07a | `Referenced` 前半 | 同号 `src`；续 P1278-01b |

## PDF 物理页 1278

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1278-01b | `If this memory is considered for reclaim` | 同号 `src`；续 P1277-07a |
| P1278-02 | `Anonymous` | 同号 `src` |
| P1278-03 | `LazyFree` | 同号 `src` |
| P1278-04 | `Swap` | 同号 `src` |
| P1278-05 | `SwapPss` | 同号 `src` |
| P1278-06 | `Locked` | 同号 `src` |
| P1278-07 | `VmFlags` | 同号 `src` |
| P1278-08 | `Examining the mapping between VMA flags` | 同号 `src` |

## PDF 物理页 1279

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1279-01 | `Table 14-5` | 同号 `src` |
| P1279-02 | `Mnemonic / VMA flag` 全部 31 行 | 同号 `src`；按 PDF 原页快照逐行核对；辅助整页快照不作为正文图示 |
| P1279-03 | `See section 4.4.1` | 同号 `src` |
| P1279-04 | `Since these values are obtained` | 同号 `src` |
| P1279-05 | `Often the distinction between individual VMA statistics` | 同号 `src` |
| P1279-06a | 清单 14-30 前段 | 同号 `src`；续 P1280-01b |

## PDF 物理页 1280

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1280-01b | 清单 14-30 后段 | 同号 `src`；续 P1279-06a；辅助提取误将图注置入代码围栏 |
| P1280-02 | `Listing 14-30` | 同号 `src` |
| P1280-03 | `This aggregates all of the /proc/$pid/smaps values` | 同号 `src` |
| P1280-04 | `The Pss_Anon value` | 同号 `src`；原书将 `MAP_PRIVATE` 文件后备未写入页称为匿名，但又称映射共享页缓存，照录记疑 |
| P1280-05 | `The Pss_File value` | 同号 `src` |
| P1280-06 | `Finally Pss_Shmem indicates` | 同号 `src` |
| P1280-07 | `14.5.3 A quick tour: Page table introspection` | 同号 `src` |
| P1280-08 | `It is possible, using` | 同号 `src` |
| P1280-09 | `If we offset into the pagemap` | 同号 `src` |
| P1280-10 | `Let's examine a program` | 同号 `src` |

## PDF 物理页 1281

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1281-01 | 清单 14-31 代码 | 同号 `src`；原书第 17 行注释多余单引号照录 |
| P1281-02 | `Listing 14-31` | 同号 `src` |
| P1281-03a | `We start by establishing` 前半 | 同号 `src`；续 P1282-01b；辅助提取误作标题 |

## PDF 物理页 1282

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1282-01b | `trieving a 64-bit value` | 同号 `src`；续 P1281-03a；辅助提取误作标题 |
| P1282-02 | 清单 14-32 代码 | 同号 `src` |
| P1282-03 | `Listing 14-32` | 同号 `src` |
| P1282-04 | `Here we utilise the read_u64()` | 同号 `src`；辅助提取误作标题 |
| P1282-05 | `After this, we implement` | 同号 `src`；辅助提取误作标题 |
| P1282-06a | 清单 14-33 前段 | 同号 `src`；下页续接 |

## PDF 物理页 1283

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1283-01b | 清单 14-33 中段 | 同号 `src`；续 P1282-06a，以下续 P1284-01b；辅助文本确定性复制 |

## PDF 物理页 1284

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1284-01b | 清单 14-33 末段 | 同号 `src`；续 P1283-01b |
| P1284-02 | `Listing 14-33` | 同号 `src` |
| P1284-03 | `We observe that if the page` | 同号 `src` |
| P1284-04 | `These flags are sometimes` | 同号 `src` |
| P1284-05 | `Finally, examining an example program` | 同号 `src`；辅助提取误作标题 |
| P1284-06a | 清单 14-34 前段 | 同号 `src`；续 P1285-01b |

## PDF 物理页 1285

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1285-01b | 清单 14-34 后段 | 同号 `src`；续 P1284-06a |
| P1285-02 | `Listing 14-34` | 同号 `src` |
| P1285-03 | `14.6 Memory tunables` | 同号 `src` |
| P1285-04 | `There are a number of VM tunables` | 同号 `src` |
| P1285-05 | `The procfs documentation` | 同号 `src` |
| P1285-06 | `admin_reserve_kbytes` | 同号 `src`；原书 `the smaller of 8 MiB, and can never exceed 8 MiB. and 1/32` 句法损坏，按可核实的比较关系译出，重复上限句义保留 |
| P1285-07 | `user_reserve_kbytes` | 同号 `src`；分数按 PDF 上标恢复为 1/32 |
| P1285-08a | `compact_memory, compact_unevictable_allowed` 前半 | 同号 `src`；续 P1286-01b；辅助提取误作代码 |

## PDF 物理页 1286

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1286-01b | `function and the state of the latter two` | 同号 `src`；续 P1285-08a；原书 `When the kcompactd kernel thread is running` 为残句，按可核实上下文译出 |
| P1286-02a | `dirty_background_bytes/dirty_background_ratio` 前半 | 同号 `src`；续下页 |

## PDF 物理页 1287

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1287-01b | `dirty_bytes is stored` | 同号 `src`；续 P1286-02a；辅助提取误置代码围栏，按 PDF 恢复正文 |
| P1287-02 | `dirty_expire_centisecs, dirty_writeback_centisecs` | 同号 `src`；原书称 30,000 厘秒等于 30 秒、5,000 厘秒等于 5 秒，与同段单位换算矛盾；数字和作者说明照录，未暗改 |
| P1287-03 | `drop_caches` | 同号 `src` |

## PDF 物理页 1288

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1288-01 | `lowmem_reserve_ratio` | 同号 `src` |
| P1288-02 | `max_map_count` | 同号 `src` |
| P1288-03 | `min_free_kbytes` | 同号 `src`；PDF 原页公式 `4√p` 保留 |
| P1288-04a | `mmap_min_addr` 前半 | 同号 `src`；续 P1289-01b |

## PDF 物理页 1289

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1289-01b | `Update is only permitted` | 同号 `src`；续 P1288-04a |
| P1289-02 | `oom_dump_tasks, oom_kill_allocating_task` | 同号 `src` |
| P1289-03 | `overcommit_memory, overcommit_kbytes/overcommit_ratio` | 同号 `src`；原书中途改称 `overcommit_bytes`，照录记疑 |
| P1289-04 | `page-cluster` | 同号 `src` |
| P1289-05 | `panic_on_oom` | 同号 `src` |
| P1289-06a | `percpu_pagelist_high_fraction` 前半 | 同号 `src`；续 P1290-01b |

## PDF 物理页 1290

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1290-01b | `freeing and allocating pages` | 同号 `src`；续 P1289-06a |
| P1290-02 | `stat_interval/stat_refresh` | 同号 `src`；原书 `per-PCU` 疑为 `per-CPU`，按可核实上下文译 |
| P1290-03 | `swappiness` | 同号 `src` |
| P1290-04a | `watermark_boost_factor, watermark_scale_factor` 前半 | 同号 `src`；下页续接 |

## PDF 物理页 1291

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1291-01b | `The boost factor determines` | 同号 `src`；续 P1290-04a；原书 `avaliable` 拼写有误，按意译 |
| P1291-02 | `zone_reclaim_mode` | 同号 `src` |
| P1291-03 | `14.7 Sharing memory` | 同号 `src` |
| P1291-04 | `The use of virtual memory` | 同号 `src` |
| P1291-05 | `Memory can be shared` | 同号 `src`；未解析 `section ??` 照录 |
| P1291-06 | `Shared memory can be used` | 同号 `src` |
| P1291-07 | `14.7.1 System V shared memory` | 同号 `src` |
| P1291-08 | `The system V shared memory interface` | 同号 `src` |

## PDF 物理页 1292

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1292-01 | `Examining a simple server/client architecture` | 同号 `src`；辅助提取误作标题 |
| P1292-02 | 清单 14-35 代码 | 同号 `src`；辅助文本确定性复制 |
| P1292-03 | `Listing 14-35` | 同号 `src` |
| P1292-04 | `A key is established using shmget()` | 同号 `src` |

## PDF 物理页 1293

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1293-01 | `A pointer to the region` | 同号 `src` |
| P1293-02 | `At this point we have created` | 同号 `src`；辅助提取误作标题 |
| P1293-03 | 清单 14-36 代码 | 同号 `src`；辅助文本确定性复制 |
| P1293-04 | `Listing 14-36` | 同号 `src` |
| P1293-05 | `This largely reflects the server` | 同号 `src` |

## PDF 物理页 1294

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1294-01 | `Note that this is a very brief overview` | 同号 `src` |
| P1294-02 | `This approach heavily abstracts` | 同号 `src` |
| P1294-03 | `This is implemented in the kernel` | 同号 `src` |
| P1294-04 | `14.7.2 POSIX shared memory` | 同号 `src` |
| P1294-05 | `POSIX shared memory is an updated means` | 同号 `src` |
| P1294-06 | `This resembles the system V interface` | 同号 `src` |
| P1294-07a | 清单 14-37 前段 | 同号 `src`；下页续接 |

## PDF 物理页 1295

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1295-01b | 清单 14-37 后段 | 同号 `src`；续 P1294-07a |
| P1295-02 | `Listing 14-37` | 同号 `src` |
| P1295-03 | `Note that, similar to system V shared memory` | 同号 `src` |
| P1295-04 | `The size of the shared file` | 同号 `src` |
| P1295-05 | `Examining the client` | 同号 `src`；辅助提取误作标题 |
| P1295-06a | 清单 14-38 前段 | 同号 `src`；续 P1296-01b |

## PDF 物理页 1296

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1296-01b | 清单 14-38 后段 | 同号 `src`；续 P1295-06a |
| P1296-02 | `Listing 14-38` | 同号 `src` |
| P1296-03 | `This largely mirrors the server` | 同号 `src` |
| P1296-04 | `The implementation relies upon /dev/shm` | 同号 `src` |
| P1296-05 | `14.7.3 Anonymous shared memory across forked processes` | 同号 `src` |
| P1296-06 | `When a process forks a child` | 同号 `src` |
| P1296-07 | `However, through the use of an anonymous shared mapping` | 同号 `src` |
| P1296-08a | 清单 14-39 前段 | 同号 `src`；续 P1297-01b |

## PDF 物理页 1297

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1297-01b | 清单 14-39 中段 | 同号 `src`；续 P1296-08a，以下续 P1298-01b |

## PDF 物理页 1298

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1298-01b | 清单 14-39 末段 | 同号 `src`；续 P1297-01b |
| P1298-02 | `Listing 14-39` | 同号 `src` |
| P1298-03 | `Here we establish a shared, anonymous mapping` | 同号 `src` |
| P1298-04 | `Therefore, when we fork` | 同号 `src` |
| P1298-05 | `14.7.4 Sharing memory via memfd` | 同号 `src` |
| P1298-06 | `Another means of sharing memory` | 同号 `src` |
| P1298-07 | `Examining a simple server` | 同号 `src` |
| P1298-08a | 清单 14-40 前段 | 同号 `src`；下页续接 |

## PDF 物理页 1299

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1299-01b | 清单 14-40 后段 | 同号 `src`；续 P1298-08a |
| P1299-02 | `Listing 14-40` | 同号 `src` |
| P1299-03 | `This establishes a file descriptor via memfd_create()` | 同号 `src` |
| P1299-04 | `We then establish the size` | 同号 `src`；原书正文仅说明 `F_SEAL_GROW`、`F_SEAL_SEAL`，而代码另有 `F_SEAL_SHRINK`；照录记疑 |
| P1299-05 | `Finally we are able to mmap()` | 同号 `src` |

## PDF 物理页 1300

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1300-01 | `Finally we can pass this path` | 同号 `src`；辅助提取误作标题，按 PDF 恢复正文 |
| P1300-02 | 清单 14-41 代码 | 同号 `src`；据 PDF 与辅助文本核对 |
| P1300-03 | `Listing 14-41` | 同号 `src` |
| P1300-04 | `This simply maps the file descriptor` | 同号 `src`；第 14 章最后一段，PDF 物理页 1300 为文件终页 |
