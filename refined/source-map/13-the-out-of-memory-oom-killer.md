# 第十三章《内存不足（OOM）杀手》源文对应表

原著 PDF 物理页 1192–1231；译文 `refined/13-the-out-of-memory-oom-killer.md`。PDF 为最终依据，`work/pages/` 仅作提取辅助。

## PDF 物理页 1192

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1192-01 | `13` 章节编号 | 与 P1192-02、03 合并为章节排版标题 |
| P1192-02 | `THE OUT OF MEMORY (OOM)` | 与 P1192-01、03 合并为章节排版标题；辅助提取误断词 |
| P1192-03 | `KILLER` | 与 P1192-01、02 合并为章节排版标题；辅助提取误断词 |
| P1192-04 | `When we are unable to allocate memory` | 同号 `src` |
| P1192-05 | `One of the central tenets` | 同号 `src` |
| P1192-06 | `Ordinarily, a mapping performed` | 同号 `src` |

## PDF 物理页 1193

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1193-01 | `The actual allocation of memory` | 同号 `src` |
| P1193-02 | `On page fault` | 同号 `src`；原文有重复 `is address is`，按可核实句意译出 |
| P1193-03 | `As a result, it becomes entirely possible` | 同号 `src` |
| P1193-04 | `In this situation the kernel` | 同号 `src`；原书 `long-distant memory` 表达生硬，按上下文译为早已发生的映射并记疑 |
| P1193-05 | `NOTE It’s also important` | 同号 `src` |
| P1193-06 | `That something is the Out of Memory` | 同号 `src` |
| P1193-07 | `The selection of a process` | 同号 `src` |
| P1193-08 | `A failed allocation will be retried` | 同号 `src` |
| P1193-09 | `A manual invocation` | 同号 `src` |
| P1193-10 | `13.1 Causes of Out of Memory Conditions` | 同号 `src` |
| P1193-11 | `13.1.1 Memory Allocation` | 同号 `src` |
| P1193-12 | `As described in Chapter 2` | 同号 `src` |

## PDF 物理页 1194

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1194-01 | `These watermarks are maintained` | 同号 `src` |
| P1194-02 | `While this is covered in chapter 2` | 同号 `src` |
| P1194-03 | `NOTE NUMA is an abbreviation` | 同号 `src` |
| P1194-04 | `For file-backed memory` | 同号 `src` |
| P1194-05 | `When physical memory is allocated` | 同号 `src` |
| P1194-06 | `When the low watermark is reached` | 同号 `src` |
| P1194-07 | `If the memory pressure is extreme` | 同号 `src` |
| P1194-08 | `Finally, if the direct reclaim` | 同号 `src` |
| P1194-09 | `The simplest solution to this` | 同号 `src` |
| P1194-10 | `NOTE It’s actually possible` | 同号 `src` |

## PDF 物理页 1195

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1195-01 | `Instead, we invoke the Out Of Memory killer` | 同号 `src` |
| P1195-02 | `It’s worth reflecting on how` | 同号 `src` |
| P1195-03 | `13.1.2 sysrq-f` | 同号 `src` |
| P1195-04 | `The sysrq interface is a means` | 同号 `src` |
| P1195-05 | `This may not even be enabled` | 同号 `src` |
| P1195-06 | `An OOM killer-relevant operation` | 同号 `src` |
| P1195-07 | `This will not result in a kernel panic` | 同号 `src` |
| P1195-08 | `See Section 13.4` | 同号 `src` |
| P1195-09 | `13.2 OOM Killer Score Adjustment` | 同号 `src` |
| P1195-10 | `It is possible to adjust` | 同号 `src` |
| P1195-11 | `The score is standardised` | 同号 `src` |
| P1195-12 | `When the OOM killer considers` | 同号 `src` |

## PDF 物理页 1196

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1196-01 | `NOTE It’s possible to “constrain”` | 同号 `src` |
| P1196-02 | `This calculation is performed` | 同号 `src` |
| P1196-03 | `The adjustment score is expressed` | 同号 `src` |
| P1196-04 | `This score can therefore be seen` | 同号 `src` |
| P1196-05 | `For instance, a process with` | 同号 `src`；原书 -400 示例按原意照录，后文评分比较仍取决于其他进程 |
| P1196-06 | `NOTE A value of -1000` | 同号 `src` |
| P1196-07 | `See Section 13.4` | 同号 `src` |
| P1196-08 | `13.2.1 OOM Score` | 同号 `src` |
| P1196-09 | `It’s possible to read` | 同号 `src` |
| P1196-10 | `This determines the number` | 同号 `src` |
| P1196-11 | `This normalisation is performed` | 同号 `src` |
| P1196-12 | `This scaling by two thirds` | 同号 `src` |

## PDF 物理页 1197

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1197-01 | `13.3 OOM Killer Alternative Behaviours` | 同号 `src` |
| P1197-02 | `It’s possible to adjust` | 同号 `src` |
| P1197-03 | `13.3.1 vm.panic_on_oom` | 同号 `src` |
| P1197-04 | `The vm.panic_on_oom tunable` | 同号 `src` |
| P1197-05 | `This tunable can be tailored` | 同号 `src` |
| P1197-06 | `This might be useful` | 同号 `src` |
| P1197-07 | `13.3.2 vm.oom_kill_allocating_task` | 同号 `src` |
| P1197-08 | `The vm.oom_kill_allocating_task tunable` | 同号 `src` |
| P1197-09 | `NOTE If the process’s oom_score_adj` | 同号 `src` |
| P1197-10 | `This is unlikely to be the kind` | 同号 `src` |
| P1197-11 | `13.4 Kernel Interface` | 同号 `src` |
| P1197-12 | `We examine an overview` | 同号 `src` |

## PDF 物理页 1198

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1198-01 | 图 13-1，`Core allocation path`、`sysrq-f invocation` 及两阶段流程图 | 同号 `src`；引用 PDF 物理页 1198 原页图示 |
| P1198-02 | `Figure 13-1: OOM Killer Kernel Interface` | 同号 `src` |
| P1198-03 | `The OOM killer implementation` | 同号 `src` |
| P1198-04a | 清单 13-1 前段，行 25–42 | 同号 `src`；跨页代码，行 26 物理折行合并 |

## PDF 物理页 1199

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1199-01b | 清单 13-1 后段，行 43–55 | 同号 `src`；续上页代码 |
| P1199-02 | `Listing 13-1` | 同号 `src` |
| P1199-03 | `Before we investigate` | 同号 `src` |
| P1199-04 | `zonelist A struct zonelist` | 同号 `src`；按字段项译写 |
| P1199-05 | `nodemask If a NUMA memory policy` | 同号 `src` |
| P1199-06 | `memcg Out of memory conditions` | 同号 `src` |
| P1199-07a | `gfp_mask The Get Free Pages` | 同号 `src`；跨页字段项 |

## PDF 物理页 1200

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1200-01b | `__GFP_THISNODE is specified` | 同号 `src`；续上页字段项 |
| P1200-02 | `order Indicates the order` | 同号 `src` |
| P1200-03 | `totalpages internal` | 同号 `src`；原文括号未闭合，按句意译 |
| P1200-04 | `chosen internal` | 同号 `src` |
| P1200-05 | `chosen_points internal` | 同号 `src` |
| P1200-06 | `constraints internal` | 同号 `src`；代码字段为单数 `constraint`，正文复数 `constraints` 照录记疑 |
| P1200-07 | `13.4.1 Allocating Memory at Risk of OOM` | 同号 `src` |
| P1200-08 | `As explored in Chapter 2` | 同号 `src` |
| P1200-09 | `Reclaim will, under this circumstance` | 同号 `src` |
| P1200-10 | `If, finally, this fails` | 同号 `src` |
| P1200-11 | `We explore this function` | 同号 `src` |
| P1200-12a | 清单 13-2 前段，行 4380–4392 | 同号 `src`；跨页代码 |

## PDF 物理页 1201

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1201-01b | 清单 13-2 中段，行 4393–4439 | 同号 `src`；续上页代码 |

## PDF 物理页 1202

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1202-01b | 清单 13-2 后段，行 4440–4465 | 同号 `src`；行 4455 物理折行合并 |
| P1202-02 | `Listing 13-2` | 同号 `src` |
| P1202-03 | `The function starts by attempting` | 同号 `src` |
| P1202-04 | `NOTE The __alloc_pages_may_oom()` | 同号 `src` |
| P1202-05 | `We attempt to allocate memory again` | 同号 `src` |
| P1202-06 | `We then handle some edge cases` | 同号 `src` |
| P1202-07a | `Equally higher order folios` | 同号 `src`；跨页段落，辅助提取误作标题 |

## PDF 物理页 1203

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1203-01b | `are unlikely to be helped` | 同号 `src`；续上页段落 |
| P1203-02 | `Equally if the __GFP_RETRY_MAYFAIL` | 同号 `src` |
| P1203-03 | `If the maximum zone` | 同号 `src` |
| P1203-04 | `Finally, if the global gfp_allowed_mask` | 同号 `src` |
| P1203-05 | `Finally, we are ready` | 同号 `src` |
| P1203-06 | `See Chapter 2` | 同号 `src` |
| P1203-07 | `We examine out_of_memory()` | 同号 `src` |
| P1203-08 | `13.4.2 Manual OOM Killer Invocation Via sysrq-f` | 同号 `src` |
| P1203-09 | `When a user invokes` | 同号 `src`；原书此处称 Control 组合键，P1195-04 称 Alt，照录记疑 |
| P1203-10 | 清单 13-3，行 385–400 | 同号 `src` |
| P1203-11 | `Listing 13-3` | 同号 `src` |

## PDF 物理页 1204

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1204-01 | `We configure an struct oom_control` | 同号 `src` |
| P1204-02 | `If the attempt to kill` | 同号 `src`；辅助提取误作标题 |
| P1204-03 | `Within the OOM killer implementation` | 同号 `src` |
| P1204-04 | 清单 13-4，行 152–159 | 同号 `src` |
| P1204-05 | `Listing 13-4` | 同号 `src` |
| P1204-06 | `13.4.3 The Out of Memory Killer` | 同号 `src` |
| P1204-07 | `The key function` | 同号 `src` |
| P1204-08a | 清单 13-5 前段，行 1098–1123 | 同号 `src`；跨页代码 |

## PDF 物理页 1205

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1205-01b | 清单 13-5 中段，行 1124–1176 | 同号 `src`；行 1157 物理折行合并；原代码注释 `___GFP_DIRECT_RECLAIM` 照录 |

## PDF 物理页 1206

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1206-01b | 清单 13-5 后段，行 1177–1178 | 同号 `src` |
| P1206-02 | `Listing 13-5` | 同号 `src` |
| P1206-03 | `We start by checking` | 同号 `src` |
| P1206-04 | `We then invoke the task_will_free_mem()` | 同号 `src` |
| P1206-05 | `We mark a process` | 同号 `src` |
| P1206-06 | `If a GFP mask` | 同号 `src` |
| P1206-07 | `By convention` | 同号 `src` |
| P1206-08 | `We then check to see` | 同号 `src` |
| P1206-09 | 清单 13-6，行 1063–1083 | 同号 `src` |
| P1206-10 | `Listing 13-6` | 同号 `src` |
| P1206-11 | `If the sysctl_panic_on_oom` | 同号 `src` |

## PDF 物理页 1207

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1207-01 | `Returning to out_of_memory()` | 同号 `src` |
| P1207-02 | `We determine whether it is a userland thread` | 同号 `src`；原书对 `mm != NULL` 称“充分但非必要”，与紧随其后的内核线程例外有逻辑疑点，照录 |
| P1207-03 | `We then check to see` | 同号 `src`；`Listing ??` 照录 |
| P1207-04 | `Ultimately oom_kill_process()` | 同号 `src` |
| P1207-05 | `Finally in this instance` | 同号 `src` |
| P1207-06 | `If we cannot select` | 同号 `src` |
| P1207-07 | `Otherwise, if a process` | 同号 `src` |
| P1207-08 | `We return to task_will_free_mem()` | 同号 `src` |
| P1207-09a | 清单 13-7 前段，行 863–878 | 同号 `src`；跨页代码 |

## PDF 物理页 1208

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1208-01b | 清单 13-7 后段，行 879–915 | 同号 `src` |
| P1208-02 | `Listing 13-7` | 同号 `src` |
| P1208-03 | `NOTE Processes in Linux can be confusing` | 同号 `src`；原书称 `for_each_process()` 遍历每个线程，照录待核 |
| P1208-04a | `This function is parameterised` | 同号 `src`；跨页段落 |

## PDF 物理页 1209

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1209-01b | `thus selection of the process` | 同号 `src`；续上页段落 |
| P1209-02 | `This wraps the __task_will_free_mem()` | 同号 `src` |
| P1209-03 | `To start with` | 同号 `src` |
| P1209-04 | `We then invoke` | 同号 `src` |
| P1209-05 | `If so, then we have` | 同号 `src` |
| P1209-06 | `Finally if there is nothing` | 同号 `src` |
| P1209-07 | `If the virtual address space` | 同号 `src` |
| P1209-08 | `This can be achieved via clone()` | 同号 `src`；原文关于未设置 `CLONE_SIGHAND` 却“处理线程组信号”的表述疑有矛盾，译文明确归于原文，未擅修 |
| P1209-09 | `Also, a kernel thread` | 同号 `src` |
| P1209-10 | `To assess this` | 同号 `src`；原书 `(checked via )` 缺检查函数名，译文未补造 |
| P1209-11 | `Finally if we find any` | 同号 `src` |
| P1209-12a | 清单 13-8 前段，行 484–493 | 同号 `src`；跨页代码 |

## PDF 物理页 1210

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1210-01b | 清单 13-8 后段，行 494–500 | 同号 `src` |
| P1210-02 | `Listing 13-8` | 同号 `src` |
| P1210-03 | `The process_shares_mm() function` | 同号 `src` |
| P1210-04 | `This is necessary` | 同号 `src` |
| P1210-05 | 清单 13-9，行 842–861 | 同号 `src` |
| P1210-06 | `Listing 13-9` | 同号 `src` |
| P1210-07 | `The __task_will_free_mem() function` | 同号 `src` |
| P1210-08a | `We then consider the two cases` | 同号 `src`；跨页段落 |

## PDF 物理页 1211

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1211-01b | `(since there is no signal` | 同号 `src`；续上页段落 |
| P1211-02 | `13.4.4 Victim Selection` | 同号 `src` |
| P1211-03 | `We examine the function` | 同号 `src` |
| P1211-04 | 清单 13-10，行 360–379 | 同号 `src` |
| P1211-05 | `Listing 13-10` | 同号 `src` |
| P1211-06 | `The select_bad_process() function accumulates` | 同号 `src` |
| P1211-07 | `The points assigned` | 同号 `src` |
| P1211-08 | `We simply iterate` | 同号 `src` |
| P1211-09 | `If at any stage` | 同号 `src`；原书称返回 `false` 时中止，但清单中返回 1 时中止，照录记疑 |
| P1211-10a | 清单 13-11 前段，行 308–312 | 同号 `src`；跨页代码 |

## PDF 物理页 1212

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1212-01b | 清单 13-11 后段，行 313–358 | 同号 `src`；行 321 物理折行合并 |
| P1212-02 | `Listing 13-11` | 同号 `src` |
| P1212-03 | `We start by evaluating` | 同号 `src`；`Listing ??` 照录 |

## PDF 物理页 1213

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1213-01 | 清单 13-12，行 161–169 | 同号 `src` |
| P1213-02 | `Listing 13-12` | 同号 `src` |
| P1213-03 | `In oom_unkillable_task()` | 同号 `src` |
| P1213-04 | `If neither of these` | 同号 `src` |
| P1213-05 | `Returning to oom_evaluate_task()` | 同号 `src` |
| P1213-06 | `In this instance` | 同号 `src` |
| P1213-07 | `If MMF_OOM_SKIP is set` | 同号 `src` |
| P1213-08 | `When a process is known` | 同号 `src` |
| P1213-09 | `In these instances, set_current_oom_origin()` | 同号 `src`；辅助提取误作代码围栏，PDF 为正文 |
| P1213-10 | `This is set by the ring buffer` | 同号 `src` |
| P1213-11 | `In oom_evaluate_task() we check` | 同号 `src` |
| P1213-12 | `Finally, once all edge cases` | 同号 `src` |
| P1213-13a | 清单 13-13 前段，行 192 | 同号 `src`；跨页代码 |

## PDF 物理页 1214

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1214-01b | 清单 13-13 中段，行 193–237 | 同号 `src`；行 197、227 的物理折行合并 |

## PDF 物理页 1215

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1215-01b | 清单 13-13 后段，行 238–239 | 同号 `src` |
| P1215-02 | `Listing 13-13` | 同号 `src` |
| P1215-03 | `Here we again assert` | 同号 `src`；`Listing ??` 照录 |
| P1215-04 | `Next, we acquire a lock` | 同号 `src` |
| P1215-05 | 清单 13-14，行 127–150 | 同号 `src` |
| P1215-06 | `Listing 13-14` | 同号 `src` |
| P1215-07 | `In find_lock_task_mm()` | 同号 `src` |
| P1215-08 | `This is done as` | 同号 `src` |
| P1215-09 | `Once we have established` | 同号 `src` |

## PDF 物理页 1216

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1216-01 | `Returning to oom_badness()` | 同号 `src` |
| P1216-02 | `We then consider three final edge cases` | 同号 `src` |
| P1216-03 | `The first two of these` | 同号 `src` |
| P1216-04 | `A vfork() operation` | 同号 `src` |
| P1216-05 | `In oom_badness() we check` | 同号 `src` |
| P1216-06 | `With all edge cases considered` | 同号 `src`；原文 `resident memory process` 语法残缺，按可核实句意译出 |
| P1216-07 | `We calculate the “badness” score` | 同号 `src` |
| P1216-08 | `After retrieving the pertinent data` | 同号 `src` |
| P1216-09 | `13.4.5 Victim Killing` | 同号 `src` |
| P1216-10 | `Returning to out_of_memory()` | 同号 `src` |
| P1216-11a | 清单 13-15 前段，行 1014–1023 | 同号 `src`；跨页代码 |

## PDF 物理页 1217

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1217-01b | 清单 13-15 后段，行 1024–1058 | 同号 `src` |
| P1217-02 | `Listing 13-15` | 同号 `src` |
| P1217-03 | `We establish a ratelimit variable` | 同号 `src` |
| P1217-04 | `We acquire a lock` | 同号 `src` |
| P1217-05 | `If so, then the task` | 同号 `src` |
| P1217-06 | `NOTE In oom_evaluate_task()` | 同号 `src` |
| P1217-07 | `We then output details` | 同号 `src` |
| P1217-08a | 清单 13-16 前段，行 452–458 | 同号 `src`；行 454 物理折行合并 |

## PDF 物理页 1218

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1218-01b | 清单 13-16 后段，行 459–472 | 同号 `src` |
| P1218-02 | `Listing 13-16` | 同号 `src` |
| P1218-03 | `The dump_header() function outputs` | 同号 `src` |
| P1218-04 | `See Section 14.4` | 同号 `src`；辅助提取误作标题，按 PDF 正文处理 |
| P1218-05 | `Returning to oom_kill_process()` | 同号 `src` |
| P1218-06a | 清单 13-17 前段，行 917–937 | 同号 `src`；辅助提取将函数声明的右括号断到围栏外，已从 PDF 代码语法恢复；行 925 物理折行合并 |

## PDF 物理页 1219

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1219-01b | 清单 13-17 后段，行 943–957 | 同号 `src`；行 950 的日志格式串物理折行已对 PDF 文字层核对并拼接 |
| P1219-02 | `Listing 13-17` | 同号 `src` |
| P1219-03 | `In __oom_kill_process() we start` | 同号 `src` |
| P1219-04 | `If we are unable to do so` | 同号 `src` |
| P1219-05 | `We then use mmgrab()` | 同号 `src` |
| P1219-06 | `Prior to marking the process` | 同号 `src` |
| P1219-07 | `The process is marked` | 同号 `src` |
| P1219-08 | `The actual killing` | 同号 `src` |
| P1219-09a | 清单 13-18 前段，行 747–751 | 同号 `src`；跨页代码 |

## PDF 物理页 1220

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1220-01b | 清单 13-18 后段，行 752–781 | 同号 `src` |
| P1220-02 | `Listing 13-18` | 同号 `src` |
| P1220-03 | `The mark_oom_victim() function references` | 同号 `src` |
| P1220-04 | `We atomically compare and exchange` | 同号 `src` |
| P1220-05 | `With the victim marked` | 同号 `src` |
| P1220-06a | 清单 13-19 前段，行 917–927 | 同号 `src`；原书摘录行号与上一清单回退，照录；注释物理折行合并 |

## PDF 物理页 1221

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1221-01b | 清单 13-19 后段，行 928–956 | 同号 `src`；行 935、941 物理折行合并 |
| P1221-02 | `Listing 13-19` | 同号 `src` |
| P1221-03 | `In the latter part of __oom_kill_process()` | 同号 `src` |
| P1221-04 | `We iterate through each process` | 同号 `src`；原文 `checked via .` 缺检查函数名，未补造 |
| P1221-05 | `We then consider the unusual case` | 同号 `src` |

## PDF 物理页 1222

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1222-01 | `If the task is a kernel thread` | 同号 `src` |
| P1222-02 | `Finally, ordinary instances` | 同号 `src` |
| P1222-03 | `After considering these edge case tasks` | 同号 `src` |
| P1222-04 | `13.4.6 OOM Reaper` | 同号 `src` |
| P1222-05 | `The actual killing of processes` | 同号 `src` |
| P1222-06 | `The reaper uses the oom_reaper_wait` | 同号 `src` |
| P1222-07 | `NOTE A wait queue` | 同号 `src` |
| P1222-08 | `The OOM reaper is initialised` | 同号 `src` |
| P1222-09 | 清单 13-20，行 732–739 | 同号 `src` |
| P1222-10 | `Listing 13-20` | 同号 `src` |
| P1222-11 | `This starts the oom_reaper kernel thread` | 同号 `src` |

## PDF 物理页 1223

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1223-01 | `The kernel thread runs` | 同号 `src` |
| P1223-02 | 清单 13-21，行 682–701 | 同号 `src`；行 694 物理折行合并 |
| P1223-03 | `Listing 13-21` | 同号 `src` |
| P1223-04 | `Importantly, before being queued` | 同号 `src` |
| P1223-05 | `The struct signal_struct field` | 同号 `src` |
| P1223-06 | `The MMF_OOM_REAP_QUEUED` | 同号 `src` |
| P1223-07 | `Note that by the point` | 同号 `src` |
| P1223-08 | `This therefore renders the reaping` | 同号 `src` |
| P1223-09a | `NOTE The reference count of both` | 同号 `src`；跨页注意段落 |

## PDF 物理页 1224

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1224-01b | `ing 13-11) upon selection` | 同号 `src`；续上页注意段落 |
| P1224-02 | `When the timer expires` | 同号 `src` |
| P1224-03 | 清单 13-22，行 661–680 | 同号 `src` |
| P1224-04 | `Listing 13-22` | 同号 `src` |
| P1224-05 | `The struct mm_struct describing` | 同号 `src` |
| P1224-06 | `This flag is set when` | 同号 `src` |
| P1224-07a | 清单 13-23 前段，行 3074–3087 | 同号 `src`；跨页代码 |

## PDF 物理页 1225

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1225-01b | 清单 13-23 后段，行 3088–3130 | 同号 `src`；注释物理折行合并 |
| P1225-02 | `Listing 13-23` | 同号 `src` |
| P1225-03 | `This means that we definitely know` | 同号 `src` |
| P1225-04 | `Returning to wake_oom_reaper()` | 同号 `src` |
| P1225-05 | `This causes oom_reaper()` | 同号 `src` |
| P1225-06a | 清单 13-24 前段，行 639–652 | 同号 `src`；行 646 物理折行合并 |

## PDF 物理页 1226

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1226-01b | 清单 13-24 后段，行 653–659 | 同号 `src` |
| P1226-02 | `Listing 13-24` | 同号 `src` |
| P1226-03 | `This starts by marking` | 同号 `src` |
| P1226-04 | `Afterwards, we enter` | 同号 `src` |
| P1226-05 | `If so, we acquire` | 同号 `src` |
| P1226-06 | `We then defer` | 同号 `src` |
| P1226-07a | 清单 13-25 前段，行 608–634 | 同号 `src`；行 614 物理折行合并 |

## PDF 物理页 1227

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1227-01b | 清单 13-25 后段，行 635–637 | 同号 `src` |
| P1227-02 | `Listing 13-25` | 同号 `src` |
| P1227-03 | `We attempt to reap up to` | 同号 `src` |
| P1227-04 | `As previously noted` | 同号 `src` |
| P1227-05 | `Each time we attempt` | 同号 `src`；原书称暂停“进程”，代码 `schedule_timeout_idle()` 暂停执行收割的线程，照录记疑 |
| P1227-06 | `This ensures that reaping` | 同号 `src` |
| P1227-07 | `if we succeed` | 同号 `src` |
| P1227-08 | `In either case we clear` | 同号 `src` |
| P1227-09 | `We examine oom_reap_task_mm()` | 同号 `src` |
| P1227-10a | 清单 13-26 前段，行 561–581 | 同号 `src`；跨页代码 |

## PDF 物理页 1228

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1228-01b | 清单 13-26 后段，行 582–605 | 同号 `src`；原书行号 582 后回退至 574，PDF 核对无误；行 594 物理折行合并 |
| P1228-02 | `Listing 13-26` | 同号 `src` |
| P1228-03 | `The oom_reap_task_mm() function` | 同号 `src` |
| P1228-04 | `Once we have acquired` | 同号 `src` |
| P1228-05 | `We repeat this check here` | 同号 `src` |
| P1228-06 | `This ensures that we do not waste time` | 同号 `src`；辅助提取误作标题 |
| P1228-07 | `If it should not be skipped` | 同号 `src` |
| P1228-08 | `We examine __oom_reap_task_mm()` | 同号 `src`；辅助提取误作标题 |
| P1228-09a | 清单 13-27 前段，行 512–516 | 同号 `src`；跨页代码 |

## PDF 物理页 1229

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1229-01b | 清单 13-27 后段，行 517–559 | 同号 `src`；行 552 物理折行合并 |
| P1229-02 | `Listing 13-27` | 同号 `src` |
| P1229-03 | `The function starts by setting` | 同号 `src` |
| P1229-04 | `This flag is checked only` | 同号 `src` |
| P1229-05 | `This is used in do_anonymous_page()` | 同号 `src` |

## PDF 物理页 1230

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1230-01 | `With this flag set` | 同号 `src` |
| P1230-02 | `After this we check` | 同号 `src` |
| P1230-03 | `As the comment indicates` | 同号 `src` |
| P1230-04 | `For each VMA we choose` | 同号 `src` |
| P1230-05 | `See Section 7.1` | 同号 `src` |
| P1230-06 | `We set up the struct mmu_gather` | 同号 `src` |
| P1230-07 | `When complete` | 同号 `src` |

## PDF 物理页 1231

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1231-01 | PDF 原页无正文，仅版权页脚；`work/pages/` 提示提取异常，已用 PDF 文字层核对 | 同号隐藏 `src`；无待译正文 |
