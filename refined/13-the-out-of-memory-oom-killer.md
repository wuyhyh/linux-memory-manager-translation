<!-- page: 1192 -->

<!-- src: P1192-01..P1192-03; PDF 章节编号与两行标题合并排版 -->
# 第 13 章 内存不足（OOM）杀手

<!-- src: P1192-04 -->
当内存区跌破最低水位线、内存储备已经耗尽，并且直接回收也告失败，以致无法分配内存时，我们必须采取果断措施，以免系统变得无法使用。此时，内存不足（Out of Memory，OOM）杀手会介入，找出占用内存最多的进程，并杀死该进程及其所有相关线程。本章将探讨这一机制如何实现，以及 OOM 杀手依据什么标准决定消灭哪个进程。

<!-- src: P1192-05 -->
Linux 内存管理子系统的一项核心原则，是虚拟内存映射与其背后的物理内存相分离。

<!-- src: P1192-06 -->
通常，调用 `malloc()` 或 `mmap()` 建立映射时，完全不会分配物理内存。相反，描述进程地址空间的 `struct mm_struct` 对象会被赋予一个新的 `struct vm_area_struct`（虚拟内存区域，Virtual Memory Area，即“VMA”）对象，后者描述映射范围（详见第 3、4 章）。

<!-- page: 1193 -->

<!-- src: P1193-01 -->
因此，实际内存分配只有在进程试图访问映射时才会发生。此时，CPU 硬件会产生异常，内核捕获并将其作为“缺页异常”处理（见第 6 章）。

<!-- src: P1193-02 -->
发生缺页异常时，内核检查触发异常的地址是否位于有效 VMA 范围内。如果是，就按需分配内存；如果不是，就向进程发送段错误信号。

<!-- src: P1193-03 -->
由此完全可能出现这样的情况：进程访问了一个有效映射，使内核尝试分配物理内存，却发现无法分配。

<!-- src: P1193-04 -->
在这种情况下，内核必须采取行动以维持系统稳定，因为内存映射早已发生，现已没有机制向当初建立该映射的进程表明这次分配无法完成。

<!-- src: P1193-05 -->
**注意** 即使能够通过某种方式通知建立映射的进程，该进程很可能也只会终止，因为任意一次分配通常无法任其失败。更何况，造成内存压力的进程很可能与碰巧发生缺页异常的进程不同，终止后者也未必能缓解根本的内存压力。

<!-- src: P1193-06 -->
承担这一任务的就是内存不足（OOM）杀手。它确定哪个进程使用的内存最多（但用户可通过 `/proc/oom_score_adj` 接口手动调整，见第 13.2 节），然后杀死该进程，从而（但愿）释放足够内存以完成原先失败的分配。

<!-- src: P1193-07 -->
选择要杀死的进程（“受害进程”）与实际释放其内存（“收割”）是两个独立事件，发生在不同时刻。OOM 杀手事件一发生，就选出受害进程；随后唤醒负责收割受害进程线程的内核线程，由它实际释放内存。

<!-- src: P1193-08 -->
只要释放内存仍有向前进展，失败的分配就会重试；选出 OOM 受害进程本身就算一种进展，因此杀死进程的实际效果会在启动这一操作之后才显现。详见下文第 13.4 节，以及第 11 章对“向前进展”如何用于内存回收的详细讨论。

<!-- src: P1193-09 -->
也可以通过 `sysrq-f` 操作手动触发 OOM 杀手；详见第 13.1.2 节。

<!-- src: P1193-10 -->
## 13.1 内存不足状态的成因

<!-- src: P1193-11 -->
### 13.1.1 内存分配

<!-- src: P1193-12 -->
如第 2 章所述，为确保系统不至于因内存极度匮乏而使内核自身无法运作，我们必须保有最低限度的储备，并设置水位线；一旦内存降至这些水位线以下，就开始尝试释放内存。

<!-- page: 1194 -->

<!-- src: P1194-01 -->
这些水位线按内存区、按 NUMA 节点（如果启用了 NUMA）维护，并决定何时进行内存回收。回收是内核在不杀死任何进程的情况下释放内存的手段（详见第 11 章）。

<!-- src: P1194-02 -->
第 2 章已介绍过这一点，这里简述：内存区只是一个有名称的物理内存范围。例如，x86-64 机器的前 16 MiB 被指定为 `ZONE_DMA`，因为非常老旧的 DMA 设备只能访问这个物理内存范围。每个 NUMA 节点进一步细分物理内存范围，把 CPU 与其在电子连接上邻近的内存关联起来。一个节点可以跨越多个内存区。

<!-- src: P1194-03 -->
**注意** NUMA 是“非一致性内存访问”（Non-Uniform Memory Access）的缩写，描述内核如何处理并非所有 CPU 都能以相同速度访问内存的体系结构。除节点和内存区的基本概念外，NUMA 的细节不在本书范围内。

<!-- src: P1194-04 -->
对于文件后备内存，回收可以简单到从页缓存中丢弃内存（见第 9 章）；对于匿名内存，即非文件后备内存，则需将内存换出到磁盘。通过 slab 分配器分配的内核内存也可能借助收缩器缩小缓存（slab 分配器不在本书范围内）。

<!-- src: P1194-05 -->
分配的物理内存最终来自某个特定内存区（如何确定该内存区，见第 2 章）。分配时会检查内存区的水位线。核心水位线有三条：`WMARK_MIN`、`WMARK_LOW` 和 `WMARK_HIGH`（另有 `WMARK_PROMO`，但它用于 NUMA 的某些特定目的，此处不讨论）。

<!-- src: P1194-06 -->
达到低水位线时，会以 `kswapd` 内核线程的形式启动间接回收（每个 NUMA 节点有一个这样的进程）。它在后台进行回收，直到至少一个能满足本次分配的内存区达到高水位线，此时便进入睡眠（回收的更多细节仍见第 11 章）。

<!-- src: P1194-07 -->
如果内存压力极大，这可能仍然不够：此时某个内存区可能达到最低水位线，从而触发直接回收；分配进程必须等待这种回收完成，才能继续运行。

<!-- src: P1194-08 -->
最后，如果直接回收也无法释放足够内存，处境就很棘手：我们根本无法处理这次缺页异常，进程因而无法继续执行。

<!-- src: P1194-09 -->
最简单的办法是杀死触发分配的缺页进程，但这并不公平。Linux 中内存映射与物理后备相分离，意味着发生缺页异常的进程可能与过度使用内存的进程毫无关系。

<!-- src: P1194-10 -->
**注意** 实际上，可以通过可调参数 `vm.oom_kill_allocating_task` 让内核杀死发起分配的进程；详见第 13.3 节。

<!-- page: 1195 -->

<!-- src: P1195-01 -->
相应地，我们调用内存不足杀手，选出最适合被杀死、其内存可立即释放的受害进程。即便内存压力极大，也能借此维持系统稳定。

<!-- src: P1195-02 -->
不妨先思考为何会陷入这种处境：进程怎么可能分配比系统可用内存还多的内存？答案是超量提交。默认情况下，内核并不要求内存映射必须装得进可用物理内存；它只禁止单个映射超过可用物理内存与交换空间的总量（详见第 4 章）。

<!-- src: P1195-03 -->
### 13.1.2 `sysrq-f`

<!-- src: P1195-04 -->
`sysrq` 接口让用户能够通过特殊按键组合执行操作（通常是 Alt 键、SysRq／Print Screen 键，再加一个指示要执行何种任务的字母）。

<!-- src: P1195-05 -->
你的内核可能根本没有启用它（可以查看 `kernel.sysrq` 可调参数来判断，该参数会屏蔽若干可用的 `sysrq` 操作）。即使无法从命令行使用，仍可向 procfs 接口 `/proc/sysrq-trigger` 写入内容以触发 `sysrq` 事件。

<!-- src: P1195-06 -->
此接口暴露了一项与 OOM 杀手有关的操作 `sysrq-f`：它无条件调用内存不足杀手，仿佛发生了分配失败一样，杀死资源使用最多的进程。

<!-- src: P1195-07 -->
无论调用 OOM 杀手的结果如何，这都不会引发内核恐慌；它只会执行内核的进程选择逻辑并终止选中的进程。

<!-- src: P1195-08 -->
第 13.4 节将详细分析内核内部如何实现这一操作。

<!-- src: P1195-09 -->
## 13.2 OOM 杀手评分调整

<!-- src: P1195-10 -->
可以通过 OOM 杀手评分调整接口，改变进程被选中终止的可能性。该接口通过 procfs 按进程暴露在 `/proc/$pid/oom_score_adj`（另有 `/proc/$pid/oom_adj` 接口，但它已弃用，只用于计算要写入 `oom_score_adj` 的值，因此这里不予讨论）。

<!-- src: P1195-11 -->
调整分值的标准范围为 -1000 至 1000，默认值为 0。取 0 时，该进程与其他未调整的进程一样可能被 OOM 杀手选中；取 -1000 时，OOM 杀手绝不会杀死它；取 1000 时，它几乎肯定会被选中（除非另一个同样被赋予很高调整分值的进程使用了更多内存）。

<!-- src: P1195-12 -->
OOM 杀手考虑终止某个进程时，会确定它使用了多少常驻内存，并与系统中的其他进程比较，选择常驻内存用量最多的进程。

<!-- page: 1196 -->

<!-- src: P1196-01 -->
**注意** 可以将 OOM 杀手“限制”在特定 cgroup、cpuset 或 NUMA 布局内；但这超出了本书范围，因此这里只考虑“全局”OOM 杀手的情形：检查所有正在运行的进程，并考察各进程的常驻内存总用量占全部可用内存的比例。

<!-- src: P1196-02 -->
这一计算以各进程使用的基本页数量为单位；可以使用按进程设置的 `oom_score_adj` 值调整这个数量。

<!-- src: P1196-03 -->
调整分值的单位是可用内存总量（RAM 与全部交换空间之和）的千分之一，即百分之零点一。它被换算为等价的基本页数，再直接加到候选进程使用的 RAM 与交换空间的基本页数上，从而调整该进程被选中的可能性。

<!-- src: P1196-04 -->
因此，负调整分值可以看成允许进程先使用系统内存的某个百分比，之后才被考虑终止；正调整分值则使进程在检查实际用量之前，被视为已使用了某个百分比的内存。

<!-- src: P1196-05 -->
例如，`oom_score_adj` 为 -400 的进程，可以使用 40% 的内存与交换空间，之后才会被考虑终止（除非其他所有进程也都具有负调整分值）；而 `oom_score_adj` 为 20 的进程，会被视为比实际用量多使用了 2% 的内存与交换空间。

<!-- src: P1196-06 -->
**注意** -1000 是 OOM 评分调整的最小可能值，会受到特殊处理：明确将该进程排除在 OOM 杀手的考虑范围之外。

<!-- src: P1196-07 -->
内核如何实际选出要终止的“坏”进程，详见第 13.4 节。

<!-- src: P1196-08 -->
### 13.2.1 OOM 评分

<!-- src: P1196-09 -->
可以通过 `/proc/$pid/oom_score` 读取进程当前的“评分”；该接口由 `proc_oom_score()` 实现。

<!-- src: P1196-10 -->
它确定进程占用的内存基本页数，其中包括 `/proc/$pid/oom_score_adj` 的调整；然后把结果转换为以 RAM 与交换空间总量的千分之一为单位的整数，再将其“归一化”到 0 至 2000 的范围。

<!-- src: P1196-11 -->
归一化的做法是先给以千分之一为单位的评分加上 1000，使最低可能值映射到 0 而不是 -1000，再将总和乘以三分之二。

<!-- src: P1196-12 -->
乘以三分之二，是为了容纳进程在理论上（实际上不可能）能够占用的绝对最大值：100% 的内存，加上最大可能的 `oom_score_adj`。二者再计入上述偏移后合计为 3000，乘以三分之二便将上限约束为 2000。之所以这样调整，是因为过去该值一直被限制在这一范围内，用户态进程可能依赖它维持不变。

<!-- page: 1197 -->

<!-- src: P1197-01 -->
## 13.3 OOM 杀手的其他行为

<!-- src: P1197-02 -->
还可以通过两个特定的可调参数进一步调整 OOM 杀手的标准行为：`vm.panic_on_oom` 与 `vm.oom_kill_allocating_task`。

<!-- src: P1197-03 -->
### 13.3.1 `vm.panic_on_oom`

<!-- src: P1197-04 -->
`vm.panic_on_oom` 可调参数使 OOM 杀手在发生内存不足时无条件引发内核恐慌；但通过 `sysrq-f` 触发时例外（见第 13.1.2 节）。

<!-- src: P1197-05 -->
也可以将此参数设为只在全局 OOM 杀手调用时引发恐慌，而不适用于受 cgroup、cpuset 或 NUMA 布局约束的调用。不过，这些 OOM 杀手事件不在本书范围内，因此这里不讨论这种工作模式。

<!-- src: P1197-06 -->
在某些情况下，调用 OOM 杀手完全不可接受；一旦调用，就表明系统未能按要求运行，此参数可能有用。

<!-- src: P1197-07 -->
### 13.3.2 `vm.oom_kill_allocating_task`

<!-- src: P1197-08 -->
如果设置了 `vm.oom_kill_allocating_task`，无论发起分配的进程是否使用大量内存，都会终止该进程。

<!-- src: P1197-09 -->
**注意** 如果进程的 `oom_score_adj` 设为最小值 -1000，即使设置了此可调参数，也不会终止它，而会继续执行 OOM 杀手的默认行为。

<!-- src: P1197-10 -->
在实践中，用户大概不会希望这样做，尤其是发生缺页异常的进程本身可能只使用极少内存，而真正造成问题的进程可能在最终被收割之前，连带伤害许多其他发生缺页异常的进程。

<!-- src: P1197-11 -->
## 13.4 内核接口

<!-- src: P1197-12 -->
图 13-1 概览了内核接口。

<!-- page: 1198 -->

<!-- src: P1198-01 -->
![图 13-1：OOM 杀手的内核接口，原页图示](../images/page-1198-vector-snapshot.png)

<!-- src: P1198-02 -->
图 13-1：OOM 杀手的内核接口。

<!-- src: P1198-03 -->
OOM 杀手的实现恰好全部位于 `mm/oom_kill.c` 文件中。它经由 `out_of_memory()` 函数调用，以 `struct oom_control` 对象为参数，如清单 13-1 所示。

<!-- src: P1198-04a -->
```c
25  /*
26   * Details of the page allocation that triggered the oom killer that are used to
27   * determine what should be killed.
28   */
29  struct oom_control {
30          /* Used to determine cpuset */
31          struct zonelist *zonelist;
32
33          /* Used to determine mempolicy */
34          nodemask_t *nodemask;
35
36          /* Memory cgroup in which oom is invoked, or NULL for global oom */
37          struct mem_cgroup *memcg;
38
39          /* Used to determine cpuset and node locality requirement */
40          const gfp_t gfp_mask;
41
42           /*
```

<!-- page: 1199 -->

<!-- src: P1199-01b -->
```c
43           * order == -1 means the oom kill is required by sysrq, otherwise only
44           * for display purposes.
45            */
46          const int order;
47
48          /* Used by oom implementation, do not set */
49          unsigned long totalpages;
50          struct task_struct *chosen;
51          long chosen_points;
52
53          /* Used to print the constraint info. */
54          enum oom_constraint constraint;
55  };
```

<!-- src: P1199-02 -->
清单 13-1：`include/linux/oom.h`：`struct oom_control`。

<!-- src: P1199-03 -->
在考察 OOM 杀手的代码之前，先看这个控制流程的对象有哪些字段。

<!-- src: P1199-04 -->
**`zonelist`** 一个 `struct zonelist` 对象。如果设置了 `__GFP_THISNODE`，它包含当前 NUMA 节点跨越的内存区列表；否则，它包含所有节点跨越的内存区，从当前节点开始，按访问各节点内存的代价排列。更详细地说（另见第 2 章），`struct zonelist` 是一个 `struct zoneref` 对象数组；每个 `struct zoneref` 含一个指向 `struct zone` 对象的链接（该对象描述属于特定节点的内存区部分），以及一个指示内存区类型的 `enum zone_type` 索引，例如 `ZONE_DMA`、`ZONE_DMA32`、`ZONE_NORMAL` 等。对 OOM 杀手而言，`constrained_alloc()` 会引用此字段，判断 cgroup 的 cpuset 功能是否约束了分配（见 cgroup v2 管理指南中的 cpuset 设置）；cgroup 不在本书范围内。

<!-- src: P1199-05 -->
**`nodemask`** 如果某种 NUMA 内存策略限制了本次分配可以使用哪些节点，此参数就非 `NULL`，并指出我们考虑杀死的进程可能位于哪些节点。NUMA 内存策略的详细讨论不在本书范围内。

<!-- src: P1199-06 -->
**`memcg`** 内存不足状态也可能发生在内存 cgroup 控制器（memcg）内。此时，该状态由 `mem_cgroup_out_of_memory()` 触发，并指定已进入内存不足状态的 `memcg`。memcg 的内存不足状态与全局状态的处理方式有所不同，也沿不同代码路径执行；但这一主题超出本书范围。

<!-- src: P1199-07a -->
**`gfp_mask`** 造成内存不足分配失败的那次物理内存分配所指定的 Get Free Pages（GFP）标志。它们为内核分配函数提供参数，改变分配的执行方式。这项信息在几个方面有用：对于 NUMA 情况，如果

<!-- page: 1200 -->

<!-- src: P1200-01b -->
指定了 `__GFP_THISNODE`，就知道不必进一步考虑节点约束。此外，这也是可供报告给用户的信息。

<!-- src: P1200-02 -->
**`order`** 表示正在执行的分配的阶数，仅供信息展示。如果使用 `sysrq-f` 手动触发 OOM 杀手，则设为 -1。

<!-- src: P1200-03 -->
**`totalpages`（内部字段）** 系统整体可用内存的基本页总数，包括物理内存和交换空间。

<!-- src: P1200-04 -->
**`chosen`（内部字段）** 记录被选中终止的进程。

<!-- src: P1200-05 -->
**`chosen_points`（内部字段）** 记录分配给选中进程的“坏度分值”。

<!-- src: P1200-06 -->
**`constraints`（内部字段）** 表示施加在本次内存不足杀手调用上的内存策略、cgroup 等约束。本书不讨论这些约束。

<!-- src: P1200-07 -->
### 13.4.1 面临 OOM 风险的内存分配

<!-- src: P1200-08 -->
如第 2 章所述，我们先尝试通过每 CPU 页（PCP）链表分配内存；若失败，再尝试分配，同时保证不把任何内存区的内存降至低水位线以下。如果仍然失败，就进入分配“慢速路径”，调用 `__alloc_pages_slowpath()`（详见第 11 章第 11.1 节及从清单 11-1 开始的清单）。

<!-- src: P1200-09 -->
在这种情况下，回收机制会尝试从处于最低水位线的内存区分配。如果仍然失败，且分配标志允许，就尝试直接回收，同步腾出内存以满足请求。

<!-- src: P1200-10 -->
如果最后仍无法释放足够内存来满足分配，就调用 `__alloc_pages_may_oom()`，最后再尝试一次分配；如有必要，还会调用 OOM 杀手来释放内存。

<!-- src: P1200-11 -->
清单 13-2 展示了这个函数。

<!-- src: P1200-12a -->
```c
4380 static inline struct page *
4381 __alloc_pages_may_oom(gfp_t gfp_mask, unsigned int order,
4382          const struct alloc_context *ac, unsigned long *did_some_progress)
4383 {
4384          struct oom_control oc = {
4385                  .zonelist = ac->zonelist,
4386                  .nodemask = ac->nodemask,
4387                  .memcg = NULL,
4388                  .gfp_mask = gfp_mask,
4389                  .order = order,
4390           };
4391          struct page *page;
4392
```

<!-- page: 1201 -->

<!-- src: P1201-01b -->
```c
4393          *did_some_progress = 0;
4394
4395           /*
4396           * Acquire the oom lock.  If that fails, somebody else is
4397           * making progress for us.
4398            */
4399          if (!mutex_trylock(&oom_lock)) {
4400                  *did_some_progress = 1;
4401                  schedule_timeout_uninterruptible(1);
4402                  return NULL;
4403           }
4404
4405           /*
4406           * Go through the zonelist yet one more time, keep very high watermark
4407           * here, this is only to catch a parallel oom killing, we must fail if
4408           * we're still under heavy pressure. But make sure that this reclaim
4409           * attempt shall not depend on __GFP_DIRECT_RECLAIM && !__GFP_NORETRY
4410           * allocation which will never fail due to oom_lock already held.
4411            */
4412          page = get_page_from_freelist((gfp_mask | __GFP_HARDWALL) &
4413                                        ~__GFP_DIRECT_RECLAIM, order,
4414                                        ALLOC_WMARK_HIGH|ALLOC_CPUSET, ac);
4415          if (page)
4416                  goto out;
4417
4418          /* Coredumps can quickly deplete all memory reserves */
4419          if (current->flags & PF_DUMPCORE)
4420                  goto out;
4421          /* The OOM killer will not help higher order allocs */
4422          if (order > PAGE_ALLOC_COSTLY_ORDER)
4423                  goto out;
4424           /*
4425           * We have already exhausted all our reclaim opportunities without any
4426           * success so it is time to admit defeat. We will skip the OOM killer
4427           * because it is very likely that the caller has a more reasonable
4428           * fallback than shooting a random task.
4429            *
4430           * The OOM killer may not free memory on a specific node.
4431            */
4432          if (gfp_mask & (__GFP_RETRY_MAYFAIL | __GFP_THISNODE))
4433                  goto out;
4434          /* The OOM killer does not needlessly kill tasks for lowmem */
4435          if (ac->highest_zoneidx < ZONE_NORMAL)
4436                  goto out;
4437          if (pm_suspended_storage())
4438                  goto out;
4439           /*
```

<!-- page: 1202 -->

<!-- src: P1202-01b -->
```c
4440           * XXX: GFP_NOFS allocations should rather fail than rely on
4441           * other request to make a forward progress.
4442           * We are in an unfortunate situation where out_of_memory cannot
4443           * do much for this context but let's try it to at least get
4444           * access to memory reserved if the current task is killed (see
4445           * out_of_memory). Once filesystems are ready to handle allocation
4446           * failures more gracefully we should just bail out here.
4447            */
4448
4449          /* Exhausted what can be done so it's blame time */
4450          if (out_of_memory(&oc) ||
4451              WARN_ON_ONCE_GFP(gfp_mask & __GFP_NOFAIL, gfp_mask)) {
4452                  *did_some_progress = 1;
4453
4454                    /*
4455                   * Help non-failing allocations by giving them access to memory
4456                   * reserves
4457                     */
4458                  if (gfp_mask & __GFP_NOFAIL)
4459                          page = __alloc_pages_cpuset_fallback(gfp_mask, order,
4460                                          ALLOC_NO_WATERMARKS, ac);
4461           }
4462 out:
4463          mutex_unlock(&oom_lock);
4464          return page;
4465 }
```

<!-- src: P1202-02 -->
清单 13-2：`mm/page_alloc.c`：`__alloc_pages_may_oom()`。

<!-- src: P1202-03 -->
函数首先尝试取得全局内存不足锁 `oom_lock`。如果锁被其他方占用，就认为另一个进程正在处理内存不足，并据此认定已有进展。

<!-- src: P1202-04 -->
**注意** `__alloc_pages_may_oom()` 以尽力而为的方式运作：只要取得任何进展，调用它的 `__alloc_pages_slowpath()` 就会重新循环，再尝试一次分配。

<!-- src: P1202-05 -->
我们再次通过 `get_page_from_freelist()` 尝试分配内存，但设置很高的水位线，且禁止直接回收。这是避免杀死进程的最后一次尝试：如果某个进程正并行退出，分配可能成功；此时就可以安全地中止 OOM 操作。

<!-- src: P1202-06 -->
接下来处理一些边界情况：如果当前进程正在生成核心转储，那么允许分配成功可能使全部内存储备迅速耗尽。

<!-- src: P1202-07a -->
同样，回收机制难以提供的高阶页簇（以阶数超过硬编码为 3 的 `PAGE_ALLOC_COSTLY_ORDER` 为判据），

<!-- page: 1203 -->

<!-- src: P1203-01b -->
也不太可能通过释放某个大量占用内存进程的页簇得到帮助，因此这种情况下也让分配失败。

<!-- src: P1203-02 -->
同样，若设置了 `__GFP_RETRY_MAYFAIL`，分配失败是可接受的，无需诉诸 OOM 杀手。若设置了 `__GFP_THISNODE`，我们也无能为力，因为无法将这一操作限制在该节点。

<!-- src: P1203-03 -->
如果本次分配所能使用的最高内存区低于 `ZONE_NORMAL`，同样无法确信杀死进程能在需要的内存区释放内存，因此也中止。

<!-- src: P1203-04 -->
最后，如果全局值 `gfp_allowed_mask` 清除了 `__GFP_IO` 或 `__GFP_FS`（由 `pm_suspended_storage()` 检查），就表示通过 OOM 杀手释放内存无法正常奏效，因此必须中止分配。

<!-- src: P1203-05 -->
至此终于可以通过 `out_of_memory()` 实际调用 OOM 杀手。如果调用成功，或设置了表示不能容忍分配失败的 `__GFP_NOFAIL`，就标记确有进展；若设置了 `__GFP_NOFAIL`，还会尝试不受水位线限制的分配，以便使用全部可用内存储备。

<!-- src: P1203-06 -->
关于 GFP 标志和物理分配，详见第 2 章；关于调用者 `__alloc_pages_slowpath()`，详见第 11 章。

<!-- src: P1203-07 -->
`out_of_memory()` 将在第 13.4.3 节的清单 13-5 中介绍。

<!-- src: P1203-08 -->
### 13.4.2 通过 `sysrq-f` 手动调用 OOM 杀手

<!-- src: P1203-09 -->
当用户按下 `sysrq` 组合键中的 `f` 键（通常为 Control + SysRq／PrintScrn + F），而 `sysrq` 已启用到允许这项操作的级别时（或用户手动向 `/proc/sysrq-trigger` 写入 `f`），就会通过 `sysrq_handle_moom()` 手动运行 OOM 杀手。该函数最终调用清单 13-3 展示的 `moom_callback()`。

<!-- src: P1203-10 -->
```c
385  static void moom_callback(struct work_struct *ignored)
386  {
387          const gfp_t gfp_mask = GFP_KERNEL;
388          struct oom_control oc = {
389                  .zonelist = node_zonelist(first_memory_node, gfp_mask),
390                  .nodemask = NULL,
391                  .memcg = NULL,
392                  .gfp_mask = gfp_mask,
393                  .order = -1,
394           };
395
396          mutex_lock(&oom_lock);
397          if (!out_of_memory(&oc))
398                  pr_info("OOM request ignored. No task eligible\n");
399          mutex_unlock(&oom_lock);
400  }
```

<!-- src: P1203-11 -->
清单 13-3：`drivers/tty/sysrq.c`：`moom_callback()`。

<!-- page: 1204 -->

<!-- src: P1204-01 -->
与分配失败时调用 OOM 杀手的方式一样，我们配置一个 `struct oom_control` 对象并传给 `out_of_memory()`；但这里特别将 `order` 设为 -1，表明这是手动调用。

<!-- src: P1204-02 -->
如果尝试杀死占用大量内存的进程失败，这里就只报告这次尝试失败。

<!-- src: P1204-03 -->
OOM 杀手实现利用手动 `sysrq` 调用时 `order` 为 -1 这一事实识别调用来源，从而避免只与内存不足情形有关的某些行为，例如因 OOM 而引发内核恐慌，以及找不到可终止进程时引发内核恐慌。检查由 `is_sysrq_oom()` 完成，见清单 13-4。

<!-- src: P1204-04 -->
```c
152  /*
153   * order == -1 means the oom kill is required by sysrq, otherwise only
154   * for display purposes.
155   */
156  static inline bool is_sysrq_oom(struct oom_control *oc)
157  {
158          return oc->order == -1;
159  }
```

<!-- src: P1204-05 -->
清单 13-4：`mm/oom_kill.c`：`is_sysrq_oom()`。

<!-- src: P1204-06 -->
### 13.4.3 内存不足杀手

<!-- src: P1204-07 -->
执行内存不足处理的关键函数是 `out_of_memory()`；清单 13-5 展示了它，其中省略了 OOM 杀手通知器及 cgroup／NUMA 约束逻辑。

<!-- src: P1204-08a -->
```c
1098 /**
1099   * out_of_memory - kill the "best" process when we run out of memory
1100   * @oc: pointer to struct oom_control
1101   *
1102   * If we run out of memory, we have the choice between either
1103   * killing a random task (bad), letting the system crash (worse)
1104   * OR try to be smart about which process to kill. Note that we
1105   * don't have to be perfect here, we just have to be good.
1106   */
1107 bool out_of_memory(struct oom_control *oc)
1108 {
1109          unsigned long freed = 0;
1110
1111          if (oom_killer_disabled)
1112                  return false;
...
1121           /*
1122           * If current has a pending SIGKILL or is exiting, then automatically
1123           * select it.  The goal is to allow it to allocate so that it may
```

<!-- page: 1205 -->

<!-- src: P1205-01b -->
```c
1124           * quickly exit and free its memory.
1125            */
1126          if (task_will_free_mem(current)) {
1127                  mark_oom_victim(current);
1128                  queue_oom_reaper(current);
1129                  return true;
1130           }
1131
1132           /*
1133           * The OOM killer does not compensate for IO-less reclaim.
1134           * pagefault_out_of_memory lost its gfp context so we have to
1135           * make sure exclude 0 mask - all other users should have at least
1136           * ___GFP_DIRECT_RECLAIM to get here. But mem_cgroup_oom() has to
1137           * invoke the OOM killer even if it is a GFP_NOFS allocation.
1138            */
1139          if (oc->gfp_mask && !(oc->gfp_mask & __GFP_FS) && !is_memcg_oom(oc))
1140                  return true;
...
1149          check_panic_on_oom(oc);
1150
1151          if (!is_memcg_oom(oc) && sysctl_oom_kill_allocating_task &&
1152              current->mm && !oom_unkillable_task(current) &&
...
1154              current->signal->oom_score_adj != OOM_SCORE_ADJ_MIN) {
1155                  get_task_struct(current);
1156                  oc->chosen = current;
1157                  oom_kill_process(oc, "Out of memory (oom_kill_allocating_task)");
1158                  return true;
1159           }
1160
1161          select_bad_process(oc);
1162          /* Found nothing?!?! */
1163          if (!oc->chosen) {
1164                  dump_header(oc, NULL);
1165                  pr_warn("Out of memory and no killable processes...\n");
1166                    /*
1167                   * If we got here due to an actual allocation at the
1168                   * system level, we cannot survive this and will enter
1169                   * an endless loop in the allocator. Bail out now.
1170                     */
1171                  if (!is_sysrq_oom(oc) && !is_memcg_oom(oc))
1172                          panic("System is deadlocked on memory\n");
1173           }
1174          if (oc->chosen && oc->chosen != (void *)-1UL)
1175                  oom_kill_process(oc, !is_memcg_oom(oc) ? "Out of memory" :
1176                                   "Memory cgroup out of memory");
```

<!-- page: 1206 -->

<!-- src: P1206-01b -->
```c
1177          return !!oc->chosen;
1178 }
```

<!-- src: P1206-02 -->
清单 13-5：`mm/oom_kill.c`：`out_of_memory()`。

<!-- src: P1206-03 -->
首先检查全局变量 `oom_killer_disabled`，看 OOM 杀手是否被完全禁用。发生电源事件或执行 `kexec`（在正在运行的内核中加载新内核的一种方式）时，`freeze_processes()` 中的 `oom_killer_disable()` 会禁用它；之后由 `oom_killer_enable()` 重新启用。

<!-- src: P1206-04 -->
接着对当前进程调用 `task_will_free_mem()`（见清单 13-7），判断它是否正在释放内存（即正在退出并拆除自己的内存）。若是，就应将它标记为目标 OOM 受害进程，立即将其排入收割队列，然后退出并表明 OOM 杀进程操作已启动。

<!-- src: P1206-05 -->
我们通过 `mark_oom_victim()` 将进程标记为 OOM 受害进程（见清单 13-18），通过 `queue_oom_reaper()` 将其排入收割队列（见清单 13-21）。

<!-- src: P1206-06 -->
如果失败分配指定了 GFP 掩码，而其中清除了 `__GFP_FS`，表示不能访问文件系统（例如分配由文件系统发起，并清除此标志以防止无限递归）；杀死进程无法在这种上下文中提供内存，因此 OOM 杀手也无法满足这一条件。

<!-- src: P1206-07 -->
按照惯例，在这种情况下返回 `true`，表示应重新循环，再次尝试分配。

<!-- src: P1206-08 -->
随后通过 `check_panic_on_oom()` 检查 `vm.panic_on_oom` 可调参数是否要求在 OOM 时引发内核恐慌；见清单 13-6，其中省略了本节范围之外、受 NUMA／cgroup 约束的分配检查。

<!-- src: P1206-09 -->
```c
1063
1064 static void check_panic_on_oom(struct oom_control *oc)
1065 {
1066          if (likely(!sysctl_panic_on_oom))
1067                  return;
...
1077          /* Do not panic for oom kills triggered by sysrq */
1078          if (is_sysrq_oom(oc))
1079                  return;
1080          dump_header(oc, NULL);
1081          panic("Out of memory: %s panic_on_oom is enabled\n",
1082                  sysctl_panic_on_oom == 2 ? "compulsory" : "system-wide");
1083 }
```

<!-- src: P1206-10 -->
清单 13-6：`mm/oom_kill.c`：`check_panic_on_oom()`。

<!-- src: P1206-11 -->
如果设置 `vm.panic_on_oom` 可调参数导致全局变量 `sysctl_panic_on_oom` 被设置，那么只有通过 `sysrq-f` 调用 OOM 杀手时才不会引发内核恐慌。

<!-- page: 1207 -->

<!-- src: P1207-01 -->
回到清单 13-5 的 `out_of_memory()`：接下来检查是否设置了 `vm.oom_kill_allocating_task` 可调参数，并首先确认当前线程属于用户态。

<!-- src: P1207-02 -->
判断用户态线程的办法是确认当前线程的 `struct task_struct->mm` 非 `NULL`。该字段指向描述用户态进程虚拟地址空间的 `struct mm_struct`；因此，字段为 `NULL` 表示这是内核线程（注意，内核线程有时也可能将该字段设为非 `NULL`，所以这一条件充分但并非必要）。

<!-- src: P1207-03 -->
随后通过 `oom_unkillable_task()`（见清单 ??）判断当前进程是否“不可杀”。若不是，且它的 `oom_score_adj` 并未设为最小值 `OOM_SCORE_ADJ_MIN`，就选择当前进程，将 `struct oom_control->chosen` 设为它；在此之前先通过 `get_task_struct()` 固定描述当前线程的 `struct task_struct` 对象。

<!-- src: P1207-04 -->
最终调用 `oom_kill_process()` 执行杀进程操作（下文清单 13-15 将介绍）。注意，这与前面考察的 `task_will_free_mem()` 情形大不相同：如果该进程及其相关线程尚未退出，就需要完成更多清理工作。

<!-- src: P1207-05 -->
在此情形下，最后返回，表明 OOM 杀手已成功。至此所有边界情况均已处理，接下来进入核心逻辑：把坏进程的选择交给 `select_bad_process()`，稍后清单 13-10 将介绍它。

<!-- src: P1207-06 -->
若无法以这种方式选出坏进程，就处于危急状态，内核会报告这一点并引发恐慌（除非这是通过 `sysrq-f` 调用 OOM 杀手）。

<!-- src: P1207-07 -->
否则，如果选出了进程，就再次依靠 `oom_kill_process()`（见清单 13-15）实际杀死它。

<!-- src: P1207-08 -->
回到 `task_will_free_mem()`，见清单 13-7。

<!-- src: P1207-09a -->
```c
863  /*
864   * Checks whether the given task is dying or exiting and likely to
865   * release its address space. This means that all threads and processes
866   * sharing the same mm have to be killed or exiting.
867   * Caller has to make sure that task->mm is stable (hold task_lock or
868   * it operates on the current).
869   */
870  static bool task_will_free_mem(struct task_struct *task)
871  {
872          struct mm_struct *mm = task->mm;
873          struct task_struct *p;
874          bool ret = true;
875
876           /*
877           * Skip tasks without mm because it might have passed its exit_mm and
878           * exit_oom_victim. oom_reaper could have rescued that but do not rely
```

<!-- page: 1208 -->

<!-- src: P1208-01b -->
```c
879           * on that for now. We can consider find_lock_task_mm in future.
880            */
881          if (!mm)
882                  return false;
883
884          if (!__task_will_free_mem(task))
885                  return false;
886
887           /*
888           * This task has already been drained by the oom reaper so there are
889           * only small chances it will free some more
890            */
891          if (test_bit(MMF_OOM_SKIP, &mm->flags))
892                  return false;
893
894          if (atomic_read(&mm->mm_users) <= 1)
895                  return true;
896
897           /*
898           * Make sure that all tasks which share the mm with the given tasks
899           * are dying as well to make sure that a) nobody pins its mm and
900           * b) the task is also reapable by the oom reaper.
901            */
902          rcu_read_lock();
903          for_each_process(p) {
904                  if (!process_shares_mm(p, mm))
905                          continue;
906                  if (same_thread_group(task, p))
907                          continue;
908                  ret = __task_will_free_mem(p);
909                  if (!ret)
910                          break;
911           }
912          rcu_read_unlock();
913
914          return ret;
915  }
```

<!-- src: P1208-02 -->
清单 13-7：`mm/oom_kill.c`：`task_will_free_mem()`。

<!-- src: P1208-03 -->
**注意** Linux 中的“进程”概念可能令人困惑：每个 `struct task_struct` 对象代表一个任务，内核把它称为进程，而它映射到一个线程。`for_each_process()` 遍历每个任务，即每个线程。

<!-- src: P1208-04a -->
此函数接收一个表示任务的 `struct task_struct`，用于判断杀死所属进程（更严格地说，是线程组组长），从而连同这个任务一起杀死时，是否即将释放内存（并且

<!-- page: 1209 -->

<!-- src: P1209-01b -->
把该进程选为表面上的受害进程，可以避免无谓地杀死仍在运行的进程）。

<!-- src: P1209-02 -->
该函数封装了 `__task_will_free_mem()`，由后者判断杀死某个进程是否会释放内存；稍后清单 13-9 将介绍它。

<!-- src: P1209-03 -->
首先排除没有 `struct mm_struct` 虚拟地址空间描述符的情形，因为我们无法确定内存是否早已被释放。

<!-- src: P1209-04 -->
随后调用 `__task_will_free_mem()`，判断该任务是否确实会释放内存。如果不会，就直接返回 `false`。

<!-- src: P1209-05 -->
如果会，还需考虑一些边界情况：检查 `struct mm_struct->flags` 中是否设置 `MMF_OOM_SKIP`。若已设置，表明 OOM 收割器已经抽干内存，不会再释放更多内存。

<!-- src: P1209-06 -->
最后，若没有其他对象固定该虚拟地址空间，即 `struct mm_struct->mm_users` 没有增加（`mm_users` 等于一表示只有用户态使用该虚拟映射），就没有理由推翻 `__task_will_free_mem()` 的结果，因此返回 `true`。

<!-- src: P1209-07 -->
如果内核以某种方式使用该虚拟地址空间，就必须考虑一种非常特殊的边界情况：某些任务创建后与其他线程共享虚拟内存地址空间，却不与这些线程共享信号。

<!-- src: P1209-08 -->
这可以通过调用 `clone()` 并设置 `CLONE_VM`（表示共享虚拟地址空间）、但不设置 `CLONE_SIGHAND` 来实现。原文称后者表示它会处理发往线程组的信号（也就是说，共享该地址空间的其他线程会死去，它却不会）。

<!-- src: P1209-09 -->
此外，内核线程可以通过 `kthread_use_mm()` 使用某个用户态虚拟地址空间，相当于将它借作自己的地址空间；同样，这个任务不会与最初建立该虚拟地址空间的用户态线程组一起退出。

<!-- src: P1209-10 -->
为评估这一点，我们通过 `for_each_process()` 遍历所有任务；使用 `process_shares_mm()`（见清单 13-8）跳过不共享该 `struct mm_struct` 的任务，也跳过共享同一信号处理程序的任务，因为我们知道后者必然会与正在检查的任务一起退出（原文此处未给出检查函数名）。

<!-- src: P1209-11 -->
最后，若发现某个任务不属于上述类别，就找到了前述例外；于是针对它单独调用 `__task_will_free_mem()`（见清单 13-9）。如果检查失败，就退出循环并返回 `false`；如果所有检查都通过，则返回 `true`。

<!-- src: P1209-12a -->
```c
484  /*
485   * task->mm can be NULL if the task is the exited group leader.  So to
486   * determine whether the task is using a particular mm, we examine all the
487   * task's threads: if one of those is using this mm then this task was also
488   * using it.
489   */
490  bool process_shares_mm(struct task_struct *p, struct mm_struct *mm)
491  {
492          struct task_struct *t;
493
```

<!-- page: 1210 -->

<!-- src: P1210-01b -->
```c
494          for_each_thread(p, t) {
495                  struct mm_struct *t_mm = READ_ONCE(t->mm);
496                  if (t_mm)
497                          return t_mm == mm;
498           }
499          return false;
500  }
```

<!-- src: P1210-02 -->
清单 13-8：`mm/oom_kill.c`：`process_shares_mm()`。

<!-- src: P1210-03 -->
`process_shares_mm()` 遍历同一线程组中每个线程所对应的任务（即相关用户态进程的各线程），检查其中是否有任何任务与待查询的 `struct mm_struct` 虚拟地址空间对象相匹配。

<!-- src: P1210-04 -->
这样做是必要的，因为各任务可能正在退出，因此不一定还引用着 `struct mm_struct`。只要找到一个匹配者，就说明该进程共享此虚拟地址空间，即便它已部分退出。

<!-- src: P1210-05 -->
```c
842  static inline bool __task_will_free_mem(struct task_struct *task)
843  {
844          struct signal_struct *sig = task->signal;
845
846           /*
847           * A coredumping process may sleep for an extended period in
848           * coredump_task_exit(), so the oom killer cannot assume that
849           * the process will promptly exit and release memory.
850            */
851          if (sig->core_state)
852                  return false;
853
854          if (sig->flags & SIGNAL_GROUP_EXIT)
855                  return true;
856
857          if (thread_group_empty(task) && (task->flags & PF_EXITING))
858                  return true;
859
860          return false;
861  }
```

<!-- src: P1210-06 -->
清单 13-9：`mm/oom_kill.c`：`__task_will_free_mem()`。

<!-- src: P1210-07 -->
`__task_will_free_mem()` 首先处理正在生成核心转储的进程这一边界情况。核心转储耗时较长，因此即使该进程正在退出，也不能及时释放可用的内存；就本函数而言，我们认为它并未释放内存。

<!-- src: P1210-08a -->
随后考虑两种表明进程将会退出的情况：一是设置了 `SIGNAL_GROUP_EXIT` 标志，表示已发出指示进程退出的信号；二是 `struct task_struct->flags` 设置了 `PF_EXITING`，表明任务正在关闭

<!-- page: 1211 -->

<!-- src: P1211-01b -->
（由于没有信号，还必须通过 `thread_group_empty()` 检查线程组是否为空，即该任务是唯一任务）。

<!-- src: P1211-02 -->
### 13.4.4 受害进程选择

<!-- src: P1211-03 -->
清单 13-10 展示选择进程的函数 `select_bad_process()`。

<!-- src: P1211-04 -->
```c
360  /*
361   * Simple selection loop. We choose the process with the highest number of
362   * 'points'. In case scan was aborted, oc->chosen is set to -1.
363   */
364  static void select_bad_process(struct oom_control *oc)
365  {
366          oc->chosen_points = LONG_MIN;
...
371                  struct task_struct *p;
372
373                  rcu_read_lock();
374                  for_each_process(p)
375                          if (oom_evaluate_task(p, oc))
376                                  break;
377                  rcu_read_unlock();
...
379  }
```

<!-- src: P1211-05 -->
清单 13-10：`mm/oom_kill.c`：`select_bad_process()`。

<!-- src: P1211-06 -->
`select_bad_process()` 汇集分配给各进程的“分值”，这些分值对应各进程使用的常驻内存量（表示为有符号 `long` 整数），并从可能的最小值开始。

<!-- src: P1211-07 -->
分值最高的进程所获分值存入 `struct oom_control->chosen_points`，相应进程存入 `struct oom_control->chosen`。

<!-- src: P1211-08 -->
我们遍历各进程，用 `oom_evaluate_task()`（见清单 13-11）逐个评估、计算其分值，并更新 `struct oom_control->chosen_points` 与 `struct oom_control->chosen` 字段。

<!-- src: P1211-09 -->
如果在任何阶段 `oom_evaluate_task()` 返回 `false`，这表示 `struct oom_control->chosen` 已被设为一个表明操作失败的无效值，因此应提前退出循环（注意，这仍表示成功，因为中止意味着 OOM 杀手不必另选新的受害进程）。

<!-- src: P1211-10a -->
```c
308  static int oom_evaluate_task(struct task_struct *task, void *arg)
309  {
310          struct oom_control *oc = arg;
311          long points;
312
```

<!-- page: 1212 -->

<!-- src: P1212-01b -->
```c
313          if (oom_unkillable_task(task))
314                  goto next;
...
320           /*
321           * This task already has access to memory reserves and is being killed.
322           * Don't allow any other task to have access to the reserves unless
323           * the task has MMF_OOM_SKIP because chances that it would release
324           * any memory is quite low.
325            */
326          if (!is_sysrq_oom(oc) && tsk_is_oom_victim(task)) {
327                  if (test_bit(MMF_OOM_SKIP, &task->signal->oom_mm->flags))
328                          goto next;
329                  goto abort;
330           }
331
332           /*
333           * If task is allocating a lot of memory and has been marked to be
334           * killed first if it triggers an oom, then select it.
335            */
336          if (oom_task_origin(task)) {
337                  points = LONG_MAX;
338                  goto select;
339           }
340
341          points = oom_badness(task, oc->totalpages);
342          if (points == LONG_MIN || points < oc->chosen_points)
343                  goto next;
344
345  select:
346          if (oc->chosen)
347                  put_task_struct(oc->chosen);
348          get_task_struct(task);
349          oc->chosen = task;
350          oc->chosen_points = points;
351  next:
352          return 0;
353  abort:
354          if (oc->chosen)
355                  put_task_struct(oc->chosen);
356          oc->chosen = (void *)-1UL;
357          return 1;
358  }
```

<!-- src: P1212-02 -->
清单 13-11：`mm/oom_kill.c`：`oom_evaluate_task()`。

<!-- src: P1212-03 -->
首先通过 `oom_unkillable_task()` 判断正在检查的任务是否不可杀；该函数见清单 ??。

<!-- page: 1213 -->

<!-- src: P1213-01 -->
```c
161  /* return true if the task is not adequate as candidate victim task. */
162  static bool oom_unkillable_task(struct task_struct *p)
163  {
164          if (is_global_init(p))
165                  return true;
166          if (p->flags & PF_KTHREAD)
167                  return true;
168          return false;
169  }
```

<!-- src: P1213-02 -->
清单 13-12：`mm/oom_kill.c`：`oom_unkillable_task()`。

<!-- src: P1213-03 -->
在 `oom_unkillable_task()` 中，我们判断任务是否根本不能被杀死。共有两种情况：一是通过 `is_global_init()` 检查的全局 init 进程（用户态运行的第一个任务）；二是内核线程，通过检查任务是否设置标识内核线程的 `PF_KTHREAD` 标志来判断。

<!-- src: P1213-04 -->
如果两种情况都不符合，该任务就不被视为不可杀。

<!-- src: P1213-05 -->
回到 `oom_evaluate_task()`：确认任务确实可杀后，如果本次调用并非通过 `sysrq-f` 触发（因为这项检查只与严重内存压力下的调用有关），就通过 `tsk_is_oom_victim()` 检查任务是否已被标记为 OOM 受害进程。

<!-- src: P1213-06 -->
此时，如果 OOM 杀手正在杀死的 `struct mm_struct` 未设置 `MMF_OOM_SKIP`，就表明应当中止：一个任务正处于被杀过程中，因而此刻可能还无法使用其内存储备（杀死过程完成后即可使用）。

<!-- src: P1213-07 -->
如果设置了 `MMF_OOM_SKIP`，说明相关 `struct mm_struct` 描述的虚拟地址空间已不值得 OOM 机制继续关注，因此可以转而检查下一个任务。

<!-- src: P1213-08 -->
如果已知某个进程即将分配大量内存，那么一旦 OOM 杀手启动，确保选它作为受害进程就很合理。

<!-- src: P1213-09 -->
在这些情况下，使用 `set_current_oom_origin()` 将当前进程标记为此类进程，之后可由 `clear_current_oom_origin()` 清除标记；`oom_evaluate_task()` 则通过 `oom_task_origin()` 检查该标记。

<!-- src: P1213-10 -->
环形缓冲区代表用户态线程分配内存时、内核共享内存（KSM）在某些情况下（超出本书范围），以及用户调用 `swapoff` 禁用交换文件时的交换文件机制，都会设置这一标记。

<!-- src: P1213-11 -->
在 `oom_evaluate_task()` 中检查到这一条件时，我们把该任务标记为具有最大可能分值，使它几乎肯定被选中。

<!-- src: P1213-12 -->
最后，考虑完所有边界情况，就走适用于大多数进程的常规路径：通过 `oom_badness()` 评估任务的“坏度”，见清单 13-13。

<!-- src: P1213-13a -->
```c
192  /**
```

<!-- page: 1214 -->

<!-- src: P1214-01b -->
```c
193   * oom_badness - heuristic function to determine which candidate task to kill
194   * @p: task struct of which task we should calculate
195   * @totalpages: total present RAM allowed for page allocation
196   *
197   * The heuristic for determining which task to kill is made to be as simple and
198   * predictable as possible.  The goal is to return the highest value for the
199   * task consuming the most memory to avoid subsequent oom failures.
200   */
201  long oom_badness(struct task_struct *p, unsigned long totalpages)
202  {
203          long points;
204          long adj;
205
206          if (oom_unkillable_task(p))
207                  return LONG_MIN;
208
209          p = find_lock_task_mm(p);
210          if (!p)
211                  return LONG_MIN;
212
213           /*
214           * Do not even consider tasks which are explicitly marked oom
215           * unkillable or have been already oom reaped or the are in
216           * the middle of vfork
217            */
218          adj = (long)p->signal->oom_score_adj;
219          if (adj == OOM_SCORE_ADJ_MIN ||
220                          test_bit(MMF_OOM_SKIP, &p->mm->flags) ||
221                          in_vfork(p)) {
222                  task_unlock(p);
223                  return LONG_MIN;
224           }
225
226           /*
227           * The baseline for the badness score is the proportion of RAM that each
228           * task's rss, pagetable and swap space use.
229            */
230          points = get_mm_rss(p->mm) + get_mm_counter(p->mm, MM_SWAPENTS) +
231                  mm_pgtables_bytes(p->mm) / PAGE_SIZE;
232          task_unlock(p);
233
234          /* Normalize to oom_score_adj units */
235          adj *= totalpages / 1000;
236          points += adj;
237
```

<!-- page: 1215 -->

<!-- src: P1215-01b -->
```c
238          return points;
239  }
```

<!-- src: P1215-02 -->
清单 13-13：`mm/oom_kill.c`：`oom_badness()`。

<!-- src: P1215-03 -->
这里再次通过 `oom_unkillable_task()`（见清单 ??）确认任务可杀。若不可杀，就返回 `LONG_MIN`，即有符号 `long` 整数的最小可能值，相当于给它最低分，从而防止选中该任务。

<!-- src: P1215-04 -->
接下来，通过 `find_lock_task_mm()` 给任务加锁，防止它在我们操作期间消失；见清单 13-14。

<!-- src: P1215-05 -->
```c
127  /*
128   * The process p may have detached its own ->mm while exiting or through
129   * kthread_use_mm(), but one or more of its subthreads may still have a valid
130   * pointer.  Return p, or any of its subthreads with a valid ->mm, with
131   * task_lock() held.
132   */
133  struct task_struct *find_lock_task_mm(struct task_struct *p)
134  {
135          struct task_struct *t;
136
137          rcu_read_lock();
138
139          for_each_thread(p, t) {
140                  task_lock(t);
141                  if (likely(t->mm))
142                          goto found;
143                  task_unlock(t);
144           }
145          t = NULL;
146  found:
147          rcu_read_unlock();
148
149          return t;
150  }
```

<!-- src: P1215-06 -->
清单 13-14：`mm/oom_kill.c`：`find_lock_task_mm()`。

<!-- src: P1215-07 -->
`find_lock_task_mm()` 遍历与传入任务同属一个进程的各线程任务，判断是否有任务仍引用它们共享的虚拟地址空间所对应的 `struct mm_struct`。

<!-- src: P1215-08 -->
这是因为进程可能正在销毁，但只要还有至少一个线程引用该虚拟地址空间，就足以满足我们的需要。

<!-- src: P1215-09 -->
一旦锁定任务，就可以确信它不会被移除，因此可安全返回。如果找不到这样的线程，就返回 `NULL`。

<!-- page: 1216 -->

<!-- src: P1216-01 -->
回到清单 13-13 的 `oom_badness()`：如果 `find_lock_task_mm()` 返回 `NULL`，同样把评分设为可能的最低值，表示不应选择这个进程。

<!-- src: P1216-02 -->
随后考虑最后三种边界情况：若进程的 `/proc/$pid/oom_score_adj` 设为最低可能分值 `OOM_SCORE_ADJ_MIN`，或进程设置了 `MMF_OOM_SKIP`（表明即使释放它也不太可能获得大量内存），或正处于 `vfork()` 操作之中，就返回 `LONG_MIN`，表示不应选中该任务；返回之前当然还要解开任务锁。

<!-- src: P1216-03 -->
前两种情况不言自明：都明确表示不应考虑用 OOM 杀手杀死该进程；第三种情况则需要稍加解释。

<!-- src: P1216-04 -->
`vfork()` 操作（也可通过调用 `clone()` 系统调用并指定 `CLONE_VFORK` 实现）与普通 `fork()` 类似，但不会复制页表，而且父进程会一直暂停，直至子进程退出或调用 `execve()`。

<!-- src: P1216-05 -->
在 `oom_badness()` 中，通过 `in_vfork()` 检查任务是否为父进程通过 `vfork()` 创建的子进程。若是，它没有可释放的内存，我们会单独考虑其父进程。

<!-- src: P1216-06 -->
考虑完所有边界情况后，计算进程的“坏度”分值，即与该进程常驻内存量成比例、并计入所有 `/proc/$pid/oom_score_adj` 修正值的指标。

<!-- src: P1216-07 -->
计算“坏度”的方法是将进程使用的常驻基本页、交换条目和页表的数量相加，再加上以基本页数表示的 `oom_score_adj` 修正值（该调整分值以系统可用基本页总数的千分之一为单位）。

<!-- src: P1216-08 -->
从任务取得所需数据后，我们先解除它的锁，再加入调整值并返回结果。

<!-- src: P1216-09 -->
### 13.4.5 杀死受害进程

<!-- src: P1216-10 -->
回到清单 13-5 的 `out_of_memory()`：选出要终止的进程之后，实际杀死进程的工作交给 `oom_kill_process()`。清单 13-15 展示了它，其中省略了本节范围之外的 cgroup 处理。

<!-- src: P1216-11a -->
```c
1014 static void oom_kill_process(struct oom_control *oc, const char *message)
1015 {
1016          struct task_struct *victim = oc->chosen;
...
1018          static DEFINE_RATELIMIT_STATE(oom_rs, DEFAULT_RATELIMIT_INTERVAL,
1019                                                DEFAULT_RATELIMIT_BURST);
1020
1021           /*
1022           * If the task is already exiting, don't alarm the sysadmin or kill
1023           * its children or threads, just give it access to memory reserves
```

<!-- page: 1217 -->

<!-- src: P1217-01b -->
```c
1024           * so it can die quickly
1025            */
1026          task_lock(victim);
1027          if (task_will_free_mem(victim)) {
1028                  mark_oom_victim(victim);
1029                  queue_oom_reaper(victim);
1030                  task_unlock(victim);
1031                  put_task_struct(victim);
1032                  return;
1033           }
1034          task_unlock(victim);
1035
1036          if (__ratelimit(&oom_rs))
1037                  dump_header(oc, victim);
...
1046          __oom_kill_process(victim, message);
...
1058 }
```

<!-- src: P1217-02 -->
清单 13-15：`mm/oom_kill.c`：`oom_kill_process()`。

<!-- src: P1217-03 -->
设置限速变量 `oom_rs`，以限制 OOM 杀手输出重复信息；具体细节不在本书范围内。

<!-- src: P1217-04 -->
给任务加锁后，再次通过 `task_will_free_mem()`（见清单 13-7）评估该进程是否正被杀死、因而自然会释放内存。

<!-- src: P1217-05 -->
如果是，就通过 `mark_oom_victim()`（见清单 13-18）将任务标记为 OOM 受害进程，使其能够使用内存储备来完成内存释放；再通过 `queue_oom_reaper()`（见清单 13-21）把它加入收割队列，随后解锁并减少其引用计数。

<!-- src: P1217-06 -->
**注意** 在 `oom_evaluate_task()`（见清单 13-11）中，我们通过 `get_task_struct()` 增加了选中任务的引用计数，因此可以确信，此时它不会在我们操作期间消失。

<!-- src: P1217-07 -->
随后通过 `dump_header()` 输出所选进程的详细信息；输出受限速控制，以免用大量重复消息淹没内核环形缓冲区。清单 13-16 展示了该函数，省略了本节范围之外的 cgroup 逻辑。

<!-- src: P1217-08a -->
```c
452  static void dump_header(struct oom_control *oc, struct task_struct *p)
453  {
454          pr_warn("%s invoked oom-killer: gfp_mask=%#x(%pGg), order=%d, oom_score_adj=%hd\n",
455                  current->comm, oc->gfp_mask, &oc->gfp_mask, oc->order,
456                            current->signal->oom_score_adj);
457          if (!IS_ENABLED(CONFIG_COMPACTION) && oc->order)
458                  pr_warn("COMPACTION is disabled!!!\n");
```

<!-- page: 1218 -->

<!-- src: P1218-01b -->
```c
459
460          dump_stack();
...
464                  show_mem(SHOW_MEM_FILTER_NODES, oc->nodemask);
465                  if (should_dump_unreclaim_slab())
466                          dump_unreclaimable_slab();
...
468          if (sysctl_oom_dump_tasks)
469                  dump_tasks(oc);
470          if (p)
471                  dump_oom_summary(oc, p);
472  }
```

<!-- src: P1218-02 -->
清单 13-16：`mm/oom_kill.c`：`dump_header()`。

<!-- src: P1218-03 -->
`dump_header()` 输出熟悉的 OOM 杀手头部信息：用 `show_mem()` 显示空闲内存的当前状态，同时提供 slab 信息；如果设置了 `vm.oom_dump_tasks` 可调参数，还会列出各任务及其内存使用量和 `/proc/$pid/oom_score_adj` 值。

<!-- src: P1218-04 -->
实际输出的样子和详细分析，见第 14 章第 14.4 节的示例。

<!-- src: P1218-05 -->
回到清单 13-15 的 `oom_kill_process()`：标记进程将被杀死这一主要工作交给 `__oom_kill_process()`，下文从清单 13-17 开始考察它，省略本节范围之外的 cgroup 和事件逻辑。

<!-- src: P1218-06a -->
```c
917  static void __oom_kill_process(struct task_struct *victim, const char *message)
918  {
919          struct task_struct *p;
920          struct mm_struct *mm;
921          bool can_oom_reap = true;
922
923          p = find_lock_task_mm(victim);
924          if (!p) {
925                  pr_info("%s: OOM victim %d (%s) is already exiting. Skip killing the task\n",
926                          message, task_pid_nr(victim), victim->comm);
927                  put_task_struct(victim);
928                  return;
929          } else if (victim != p) {
930                  get_task_struct(p);
931                  put_task_struct(victim);
932                  victim = p;
933           }
934
935          /* Get a reference to safely compare mm after task_unlock(victim) */
936          mm = victim->mm;
937          mmgrab(mm);
```

<!-- page: 1219 -->

<!-- src: P1219-01b -->
```c
...
943           /*
944           * We should send SIGKILL before granting access to memory reserves
945           * in order to prevent the OOM victim from depleting the memory
946           * reserves from the user space under its control.
947            */
948          do_send_sig_info(SIGKILL, SEND_SIG_PRIV, victim, PIDTYPE_TGID);
949          mark_oom_victim(victim);
950          pr_err("%s: Killed process %d (%s) total-vm:%lukB, anon-rss:%lukB, file-rss:%lukB, shmem-rss:%lukB, UID:%u pgtables:%lukB oom_score_adj:%hd\n",
951                  message, task_pid_nr(victim), victim->comm, K(mm->total_vm),
952                  K(get_mm_counter(mm, MM_ANONPAGES)),
953                  K(get_mm_counter(mm, MM_FILEPAGES)),
954                  K(get_mm_counter(mm, MM_SHMEMPAGES)),
955                  from_kuid(&init_user_ns, task_uid(victim)),
956                  mm_pgtables_bytes(mm) >> 10, victim->signal->oom_score_adj);
957          task_unlock(victim);
```

<!-- src: P1219-02 -->
清单 13-17：`mm/oom_kill.c`：`__oom_kill_process()` 的开头部分。

<!-- src: P1219-03 -->
在 `__oom_kill_process()` 中，首先调用 `find_lock_task_mm()`（见清单 13-14），寻找并锁定一个既与目标受害任务同属一个进程、又仍引用有效 `struct mm_struct` 虚拟地址空间对象的任务。

<!-- src: P1219-04 -->
如果找不到，就记录该进程已经退出，减少引用计数并返回；否则，如果取得的任务不同于目标受害任务，就增加前者的引用计数、减少后者的引用计数，再将二者交换。

<!-- src: P1219-05 -->
随后通过 `mmgrab()` 增加虚拟地址空间所对应的 `struct mm_struct->mm_count`，以防即使所属任务退出，该对象仍被释放。

<!-- src: P1219-06 -->
在把进程标记为受害进程之前，先发送 `SIGKILL` 信号，无条件启动其退出过程；同时激活内存管理代码中针对待处理致命信号的各种检查，防止进程耗尽标记为受害进程之后可供其使用的内存储备。

<!-- src: P1219-07 -->
通过 `mark_oom_victim()` 将进程标记为受害进程（见清单 13-18）。之后输出相关信息，再解除任务锁。

<!-- src: P1219-08 -->
实际杀死进程的工作由 OOM 收割器完成，第 13.4.6 节将讨论它（省略本书范围之外的任务冻结和跟踪逻辑）。

<!-- src: P1219-09a -->
```c
747  /**
748   * mark_oom_victim - mark the given task as OOM victim
749   * @tsk: task to mark
750   *
751   * Has to be called with oom_lock held and never after
```

<!-- page: 1220 -->

<!-- src: P1220-01b -->
```c
752   * oom has been disabled already.
753   *
754   * tsk->mm has to be non NULL and caller has to guarantee it is stable (either
755   * under task_lock or operate on the current).
756   */
757  static void mark_oom_victim(struct task_struct *tsk)
758  {
759          struct mm_struct *mm = tsk->mm;
760
761          WARN_ON(oom_killer_disabled);
...
766          /* oom_mm is bound to the signal struct life time. */
767          if (!cmpxchg(&tsk->signal->oom_mm, NULL, mm)) {
768                  mmgrab(tsk->signal->oom_mm);
769                  set_bit(MMF_OOM_VICTIM, &mm->flags);
770           }
...
779          atomic_inc(&oom_victims);
...
781  }
```

<!-- src: P1220-02 -->
清单 13-18：`mm/oom_kill.c`：`mark_oom_victim()`。

<!-- src: P1220-03 -->
`mark_oom_victim()` 引用 `struct task_struct->signal` 中的 `struct signal_struct->oom_mm` 字段；该字段的类型为 `struct mm_struct`，用于记录需要 OOM 收割的虚拟地址空间。

<!-- src: P1220-04 -->
我们以受害任务的地址空间与此字段进行原子比较交换。如果此前尚无该字段值（若已有值，则表明进程已经处于 OOM 杀进程流程），就调用 `mmgrab()` 增加虚拟地址空间的引用计数，并设置 `MMF_OOM_VICTIM`，将其标记为受害地址空间；然后增加当前 OOM 受害进程的原子计数 `oom_victims`。

<!-- src: P1220-05 -->
标记受害进程后，继续确保覆盖所有共享同一个 `struct mm_struct`、但不在同一线程组的任务，最后完成清单 13-19 所示的清理工作。

<!-- src: P1220-06a -->
```c
917           /*
918           * Kill all user processes sharing victim->mm in other thread groups, if
919           * any.  They don't get access to memory reserves, though, to avoid
920           * depletion of all memory.  This prevents mm->mmap_lock livelock when an
921           * oom killed thread cannot exit because it requires the semaphore and
922           * its contended by another thread trying to allocate memory itself.
923           * That thread will now get access to memory reserves since it has a
924           * pending fatal signal.
925            */
926          rcu_read_lock();
927          for_each_process(p) {
```

<!-- page: 1221 -->

<!-- src: P1221-01b -->
```c
928                  if (!process_shares_mm(p, mm))
929                          continue;
930                  if (same_thread_group(p, victim))
931                          continue;
932                  if (is_global_init(p)) {
933                          can_oom_reap = false;
934                          set_bit(MMF_OOM_SKIP, &mm->flags);
935                          pr_info("oom killer %d (%s) has mm pinned by %d (%s)\n",
936                                          task_pid_nr(victim), victim->comm,
937                                          task_pid_nr(p), p->comm);
938                          continue;
939                    }
940                    /*
941                   * No kthread_use_mm() user needs to read from the userspace so
942                   * we are ok to reap it.
943                     */
944                  if (unlikely(p->flags & PF_KTHREAD))
945                          continue;
946                  do_send_sig_info(SIGKILL, SEND_SIG_PRIV, p, PIDTYPE_TGID);
947           }
948          rcu_read_unlock();
949
950          if (can_oom_reap)
951                  queue_oom_reaper(victim);
952
953          mmdrop(mm);
954          put_task_struct(victim);
955  }
956  #undef K
```

<!-- src: P1221-02 -->
清单 13-19：`mm/oom_kill.c`：`__oom_kill_process()` 的结尾部分。

<!-- src: P1221-03 -->
清单 13-19 所示 `__oom_kill_process()` 的后半部分处理这样一种边界情况：某些任务共享 `struct mm_struct`，却不在同一线程组。调用 `clone()` 时设置 `CLONE_VM` 而不设置 `CLONE_SIGHAND`，或者内核线程通过 `kthread_use_mm()`“借用”虚拟地址空间，都可能造成这种情况。

<!-- src: P1221-04 -->
通过 `for_each_process()` 遍历各进程，忽略经 `process_shares_mm()` 检查不共享该 `struct mm_struct` 的任务，以及共享相同信号处理程序的任务；原文未给出后者的检查函数名。

<!-- src: P1221-05 -->
随后考虑全局初始化进程固定该 `struct mm_struct` 的特殊情况。通过 `is_global_init()` 检查这个不可杀进程；若它固定了地址空间，就禁止收割，并设置 `MMF_OOM_SKIP`，使后续评估跳过该 `struct mm_struct`。

<!-- page: 1222 -->

<!-- src: P1222-01 -->
如果任务是内核线程，就跳过它，因为收割内存是安全的：之后任何读取已收割进程虚拟地址空间的尝试都会得到妥善处理。

<!-- src: P1222-02 -->
最后，对于普通的、共享 `struct mm_struct` 但不属于同一线程组的任务，向它们发送 `SIGKILL`，防止我们收割同一虚拟地址空间时，它们又分配内存而造成问题。

<!-- src: P1222-03 -->
处理完这些边界任务后，通过 `queue_oom_reaper()` 将进程排入收割队列，见清单 13-21。接着放下此前为了在整个操作期间将 `struct mm_struct` 与 `struct task_struct` 对象固定在内存中而增加的引用计数。

<!-- src: P1222-04 -->
### 13.4.6 OOM 收割器

<!-- src: P1222-05 -->
实际杀死进程的工作由 OOM“收割器”完成。它在专用内核线程中运行，该线程由静态变量 `oom_reaper_th` 中的 `struct task_struct` 表示。

<!-- src: P1222-06 -->
收割器使用等待队列 `oom_reaper_wait` 来触发线程唤醒并执行收割。待收割任务链表的头部存于 `oom_reaper_list`；该链表利用 `struct task_struct->oom_reaper_list` 字段串起各任务。对这些字段的操作（以及一般的收割操作）由自旋锁 `oom_reaper_lock` 保护。

<!-- src: P1222-07 -->
**注意** 等待队列是等待某个事件发生的任务链表，是内核的一项重要同步机制。等待中的任务会暂停运行，直至指定条件变为真。这一机制的更深入讨论不在本书范围内。

<!-- src: P1222-08 -->
OOM 收割器在 `oom_init()` 中初始化，见清单 13-20。

<!-- src: P1222-09 -->
```c
732  static int __init oom_init(void)
733  {
734          oom_reaper_th = kthread_run(oom_reaper, NULL, "oom_reaper");
735  #ifdef CONFIG_SYSCTL
736          register_sysctl_init("vm", vm_oom_kill_table);
737  #endif
738          return 0;
739  }
```

<!-- src: P1222-10 -->
清单 13-20：`mm/oom_kill.c`：`oom_init()`。

<!-- src: P1222-11 -->
这会启动运行 `oom_reaper()` 的 `oom_reaper` 内核线程（见清单 13-24），将其 `struct task_struct` 存入 `oom_reaper_th`，并注册 sysctl 处理程序。

<!-- page: 1223 -->

<!-- src: P1223-01 -->
内核线程运行 `oom_reaper()`，清单 13-24 将展示它。在此之前，先看清单 13-21 的 `queue_oom_reaper()`：它负责将任务排入收割队列。

<!-- src: P1223-02 -->
```c
682  /*
683   * Give the OOM victim time to exit naturally before invoking the oom_reaping.
684   * The timers timeout is arbitrary... the longer it is, the longer the worst
685   * case scenario for the OOM can take. If it is too small, the oom_reaper can
686   * get in the way and release resources needed by the process exit path.
687   * e.g. The futex robust list can sit in Anon|Private memory that gets reaped
688   * before the exit path is able to wake the futex waiters.
689   */
690  #define OOM_REAPER_DELAY (2*HZ)
691  static void queue_oom_reaper(struct task_struct *tsk)
692  {
693          /* mm is already queued? */
694          if (test_and_set_bit(MMF_OOM_REAP_QUEUED, &tsk->signal->oom_mm->flags))
695                  return;
696
697          get_task_struct(tsk);
698          timer_setup(&tsk->oom_reaper_timer, wake_oom_reaper, 0);
699          tsk->oom_reaper_timer.expires = jiffies + OOM_REAPER_DELAY;
700          add_timer(&tsk->oom_reaper_timer);
701  }
```

<!-- src: P1223-03 -->
清单 13-21：`mm/oom_kill.c`：`queue_oom_reaper()`。

<!-- src: P1223-04 -->
关键的是，在排入收割队列之前，描述进程虚拟地址空间的 `struct mm_struct` 已由 `mark_oom_victim()` 放入 `struct task_struct->signal->oom_mm`。

<!-- src: P1223-05 -->
`struct task_struct->signal` 这个 `struct signal_struct` 字段，代表线程组中各任务（即进程中的各线程）共享的信号处理程序，因此代表整个线程组或进程；这就是把待收割的 `struct mm_struct` 存在此处的原因。

<!-- src: P1223-06 -->
`struct mm_struct` 标志 `MMF_OOM_REAP_QUEUED` 表示进程已排入 OOM 收割队列，因此 `queue_oom_reaper()` 会检查它是否已经设置：若已设置就退出，否则将其设置。

<!-- src: P1223-07 -->
注意，进程被排入收割队列时，`__oom_kill_process()` 已向它发送 `SIGKILL`（见清单 13-17）。因此，我们推迟开始收割，希望进程通过信号自行退出，并替我们完成内存收割。

<!-- src: P1223-08 -->
这样，收割便成为最后手段，用来掏空无响应的进程、尽可能多地释放内存。唤醒收割器前的延迟由 `OOM_REAPER_DELAY` 指定，硬编码为两秒（正如注释所示，这是依据启发式方法选择的数值）。

<!-- src: P1223-09a -->
**注意** `struct task_struct` 与 `struct mm_struct` 对象的引用计数都受到谨慎维护。任务的引用计数在选中时由 `oom_evaluate_task()`（清单

<!-- page: 1224 -->

<!-- src: P1224-01b -->
13-11）增加，在排入队列时由 `queue_oom_reaper()`（清单 13-21）增加，并在各自使用完毕后递减。`struct mm_struct` 的引用计数在 `__oom_kill_process()` 和 `mark_oom_victim()` 中增加，使用完毕后释放。

<!-- src: P1224-02 -->
定时器到期后，调用 `wake_oom_reaper()` 唤醒收割器线程。清单 13-22 展示了该函数，其中省略了本节范围之外的跟踪钩子。

<!-- src: P1224-03 -->
```c
661  static void wake_oom_reaper(struct timer_list *timer)
662  {
663          struct task_struct *tsk = container_of(timer, struct task_struct,
664                          oom_reaper_timer);
665          struct mm_struct *mm = tsk->signal->oom_mm;
666          unsigned long flags;
667
668          /* The victim managed to terminate on its own - see exit_mmap */
669          if (test_bit(MMF_OOM_SKIP, &mm->flags)) {
670                  put_task_struct(tsk);
671                  return;
672           }
673
674          spin_lock_irqsave(&oom_reaper_lock, flags);
675          tsk->oom_reaper_list = oom_reaper_list;
676          oom_reaper_list = tsk;
677          spin_unlock_irqrestore(&oom_reaper_lock, flags);
...
679          wake_up(&oom_reaper_wait);
680  }
```

<!-- src: P1224-04 -->
清单 13-22：`mm/oom_kill.c`：`wake_oom_reaper()`。

<!-- src: P1224-05 -->
检查描述受害进程虚拟地址空间的 `struct mm_struct` 是否设置了 `MMF_OOM_SKIP`。若已设置，就放下任务引用并退出。

<!-- src: P1224-06 -->
当不应考虑用 OOM 杀手杀死某个进程，并且确定确实如此时，就会设置这个标志。一个重要场景是 `exit_mmap()`：释放进程的全部内存映射时会调用它。清单 13-23 展示了相关部分。

<!-- src: P1224-07a -->
```c
3074 /* Release all mmaps. */
3075 void exit_mmap(struct mm_struct *mm)
3076 {
...
3084          if (unlikely(mm_is_oom_victim(mm))) {
3085                    /*
3086                   * Manually reap the mm to free as much memory as possible.
3087                   * Then, as the oom reaper does, set MMF_OOM_SKIP to disregard
```

<!-- page: 1225 -->

<!-- src: P1225-01b -->
```c
3088                   * this mm from further consideration.  Taking mm->mmap_lock for
3089                   * write after setting MMF_OOM_SKIP will guarantee that the oom
3090                   * reaper will not run on this mm again after mmap_lock is
3091                   * dropped.
3092                     *
3093                   * Nothing can be holding mm->mmap_lock here and the above call
3094                   * to mmu_notifier_release(mm) ensures mmu notifier callbacks in
3095                   * __oom_reap_task_mm() will not block.
3096                     */
3097                  (void)__oom_reap_task_mm(mm);
3098                  set_bit(MMF_OOM_SKIP, &mm->flags);
3099           }
...
3130 }
```

<!-- src: P1225-02 -->
清单 13-23：`mm/mmap.c`：`exit_mmap()` 中的 OOM 杀手逻辑。

<!-- src: P1225-03 -->
这意味着我们可以确定：正在退出的进程会设置 `MMF_OOM_SKIP`。因此，在执行收割前的延迟，让已收到 `SIGKILL` 的进程有机会自行退出，使我们得以在这里跳过它。`exit_mmap()` 还通过 `__oom_reap_task_mm()`（见清单 13-27）手动收割，确保尽可能多地释放内存。

<!-- src: P1225-04 -->
回到清单 13-22 的 `wake_oom_reaper()`：检查 `MMF_OOM_SKIP` 后，取得 `oom_reaper_lock`，将此任务放在 `oom_reaper_list` 表头，再通过等待队列 `oom_reaper_wait` 唤醒收割器线程。

<!-- src: P1225-05 -->
这会唤醒 OOM 收割器内核线程（用户态看到的名称为 `[oom_reaper]`）中的 `oom_reaper()`，见清单 13-24。

<!-- src: P1225-06a -->
```c
639  static int oom_reaper(void *unused)
640  {
641          set_freezable();
642
643          while (true) {
644                  struct task_struct *tsk = NULL;
645
646                  wait_event_freezable(oom_reaper_wait, oom_reaper_list != NULL);
647                  spin_lock_irq(&oom_reaper_lock);
648                  if (oom_reaper_list != NULL) {
649                          tsk = oom_reaper_list;
650                          oom_reaper_list = tsk->oom_reaper_list;
651                    }
652                  spin_unlock_irq(&oom_reaper_lock);
```

<!-- page: 1226 -->

<!-- src: P1226-01b -->
```c
653
654                  if (tsk)
655                          oom_reap_task(tsk);
656           }
657
658          return 0;
659  }
```

<!-- src: P1226-02 -->
清单 13-24：`mm/oom_kill.c`：`oom_reaper()`。

<!-- src: P1226-03 -->
首先通过 `set_freezable()` 将进程标记为“可冻结”，表示在电源挂起事件期间可以冻结它。这方面的细节不在本书范围内。

<!-- src: P1226-04 -->
然后进入无限循环，在等待队列 `oom_reaper_wait` 上等待；只有收到通知，且 `oom_reaper_list` 非空这一条件同时成立，才继续运行。

<!-- src: P1226-05 -->
满足条件后，取得保护 `oom_reaper_list` 的 `oom_reaper_lock`，再次确认链表确实非空，再弹出表头任务。

<!-- src: P1226-06 -->
实际收割交由 `oom_reap_task()`，见清单 13-25。完成后重新循环，再次检查链表。

<!-- src: P1226-07a -->
```c
608  static void oom_reap_task(struct task_struct *tsk)
609  {
610          int attempts = 0;
611          struct mm_struct *mm = tsk->signal->oom_mm;
612
613          /* Retry the mmap_read_trylock(mm) a few times */
614          while (attempts++ < MAX_OOM_REAP_RETRIES && !oom_reap_task_mm(tsk, mm))
615                  schedule_timeout_idle(HZ/10);
616
617          if (attempts <= MAX_OOM_REAP_RETRIES ||
618              test_bit(MMF_OOM_SKIP, &mm->flags))
619                  goto done;
620
621          pr_info("oom_reaper: unable to reap pid:%d (%s)\n",
622                  task_pid_nr(tsk), tsk->comm);
623          sched_show_task(tsk);
624          debug_show_all_locks();
625
626  done:
627          tsk->oom_reaper_list = NULL;
628
629           /*
630           * Hide this mm from OOM killer because it has been either reaped or
631           * somebody can't call mmap_write_unlock(mm).
632            */
633          set_bit(MMF_OOM_SKIP, &mm->flags);
634
```

<!-- page: 1227 -->

<!-- src: P1227-01b -->
```c
635          /* Drop a reference taken by queue_oom_reaper */
636          put_task_struct(tsk);
637  }
```

<!-- src: P1227-02 -->
清单 13-25：`mm/oom_kill.c`：`oom_reap_task()`。

<!-- src: P1227-03 -->
我们最多尝试 `MAX_OOM_REAP_RETRIES` 次收割，为此调用 `oom_reap_task_mm()`（见清单 13-26）。无论成功与否，最终都会在进程的 `struct mm_struct` 中设置 `MMF_OOM_SKIP`。

<!-- src: P1227-04 -->
如前所述，这适用于在 `OOM_REAPER_DELAY`（即两秒）之内未退出的进程，因此通常是无响应的进程。

<!-- src: P1227-05 -->
每次尝试收割进程时，都让进程暂停十分之一秒。收割失败通常是因为无法取得 `struct mm_struct->mmap_lock` 的读锁（这里以非阻塞方式尝试，不等待锁），因此稍候可能让活跃的写锁持有者完成工作。

<!-- src: P1227-06 -->
这既能保证收割不会停滞（因为等待时间有上限），也能避免争抢该锁而阻碍可能正在释放内存的进程继续运行。

<!-- src: P1227-07 -->
如果收割成功，或者进程已被标记为 `MMF_OOM_SKIP`，就完成了。否则，把调试数据输出到内核环形缓冲区。

<!-- src: P1227-08 -->
无论哪种情况，都清除该任务在收割器链表中指向下一任务的字段（即 `struct task_struct->oom_reaper_list`；这个下一任务已被放到 `oom_reaper_list` 的表头），并将进程标记为 `MMF_OOM_SKIP`。

<!-- src: P1227-09 -->
清单 13-26 展示 `oom_reap_task_mm()`，其中省略跟踪钩子。

<!-- src: P1227-10a -->
```c
561  /*
562   * Reaps the address space of the give task.
563   *
564   * Returns true on success and false if none or part of the address space
565   * has been reclaimed and the caller should retry later.
566   */
567  static bool oom_reap_task_mm(struct task_struct *tsk, struct mm_struct *mm)
568  {
569          bool ret = true;
570
571          if (!mmap_read_trylock(mm)) {
...
573                  return false;
574           }
575
576           /*
577           * MMF_OOM_SKIP is set by exit_mmap when the OOM reaper can't
578           * work on the mm anymore. The check for MMF_OOM_SKIP must run
579           * under mmap_lock for reading because it serializes against the
580           * mmap_write_lock();mmap_write_unlock() cycle in exit_mmap().
581            */
```

<!-- page: 1228 -->

<!-- src: P1228-01b -->
```c
582          if (test_bit(MMF_OOM_SKIP, &mm->flags)) {
...
574                  goto out_unlock;
575           }
...
589          /* failed to reap part of the address space. Try again later */
590          ret = __oom_reap_task_mm(mm);
591          if (!ret)
592                  goto out_finish;
593
594          pr_info("oom_reaper: reaped process %d (%s), now anon-rss:%lukB, file-rss:%lukB, shmem-rss:%lukB\n",
595                          task_pid_nr(tsk), tsk->comm,
596                          K(get_mm_counter(mm, MM_ANONPAGES)),
597                          K(get_mm_counter(mm, MM_FILEPAGES)),
598                          K(get_mm_counter(mm, MM_SHMEMPAGES)));
599  out_finish:
...
601  out_unlock:
602          mmap_read_unlock(mm);
603
604          return ret;
605  }
```

<!-- src: P1228-02 -->
清单 13-26：`mm/oom_kill.c`：`oom_reap_task_mm()`。

<!-- src: P1228-03 -->
`oom_reap_task_mm()` 封装了 `__oom_reap_task_mm()`（见清单 13-27）。它通过 `mmap_read_trylock()` 尝试以非阻塞方式取得 `struct mm_struct->mmap_lock` 信号量的读锁；若失败，就返回表示失败的结果。

<!-- src: P1228-04 -->
取得锁后，再次检查 `MMF_OOM_SKIP`，因为进程退出时 `exit_mmap()` 可能设置此标志（见清单 13-23）。

<!-- src: P1228-05 -->
这里在取得锁后重复检查，是因为 `exit_mmap()` 会取得 `struct mm_struct->mmap_lock` 信号量的写锁；我们的读锁因此保证与它串行执行。

<!-- src: P1228-06 -->
这确保进程已经被剥离内存时，我们不会浪费时间再尝试收割。

<!-- src: P1228-07 -->
如果不应跳过，就调用 `__oom_reap_task_mm()`。若它报告成功，就输出收割的详细信息；无论结果如何，都释放 `struct mm_struct->mmap_lock` 的读锁。

<!-- src: P1228-08 -->
清单 13-27 展示了 `__oom_reap_task_mm()`，其中省略了本节范围之外的 MMU 通知器逻辑。

<!-- src: P1228-09a -->
```c
512  bool __oom_reap_task_mm(struct mm_struct *mm)
513  {
514          struct vm_area_struct *vma;
515          bool ret = true;
516
```

<!-- page: 1229 -->

<!-- src: P1229-01b -->
```c
517           /*
518           * Tell all users of get_user/copy_from_user etc... that the content
519           * is no longer stable. No barriers really needed because unmapping
520           * should imply barriers already and the reader would hit a page fault
521           * if it stumbled over a reaped memory.
522            */
523          set_bit(MMF_UNSTABLE, &mm->flags);
524
525          for (vma = mm->mmap ; vma; vma = vma->vm_next) {
526                  if (vma->vm_flags & (VM_HUGETLB|VM_PFNMAP))
527                          continue;
528
529                    /*
530                   * Only anonymous pages have a good chance to be dropped
531                   * without additional steps which we cannot afford as we
532                   * are OOM already.
533                     *
534                   * We do not even care about fs backed pages because all
535                   * which are reclaimable have already been reclaimed and
536                   * we do not want to block exit_mmap by keeping mm ref
537                   * count elevated without a good reason.
538                     */
539                  if (vma_is_anonymous(vma) || !(vma->vm_flags & VM_SHARED)) {
...
541                          struct mmu_gather tlb;
...
546                          tlb_gather_mmu(&tlb, mm);
...
552                          unmap_page_range(&tlb, vma, range.start, range.end, NULL);
...
554                          tlb_finish_mmu(&tlb);
555                    }
556           }
557
558          return ret;
559  }
```

<!-- src: P1229-02 -->
清单 13-27：`mm/oom_kill.c`：`__oom_reap_task_mm()`。

<!-- src: P1229-03 -->
函数首先在描述进程虚拟地址空间的 `struct mm_struct` 中设置 `MMF_UNSTABLE`。

<!-- src: P1229-04 -->
只有辅助函数 `check_stable_address_space()` 会检查该标志；它指示应向进程发送 `SIGBUS` 信号，对应缺页处理结果码 `VM_FAULT_SIGBUS`（关于缺页机制，详见第 6 章）。

<!-- src: P1229-05 -->
`do_anonymous_page()` 和 `finish_fault()` 在缺页处理过程中使用这一检查，因而会指示 `SIGBUS`，而不再解决该缺页异常。

<!-- page: 1230 -->

<!-- src: P1230-01 -->
设置标志后，遍历进程地址空间中的每个 `struct vm_area_struct`（VMA）对象（VMA 详见第 4.4 节），跳过描述 hugetlb 巨页映射的对象（由 VMA 标志 `VM_HUGETLB` 指示），以及映射内核未跟踪的内存的对象（例如直接暴露硬件内存映射或内核映射内存，由 `VM_PFNMAP` 指示）。之所以跳过，是因为前一种内存本来就无法在此释放，后一种也不能释放。

<!-- src: P1230-02 -->
随后检查该内存是否为匿名映射（由 `vma_is_anonymous()` 检查），或者是否不属于共享内存（例如 `MAP_PRIVATE` 映射，由 `VM_SHARED` 标志判定）。

<!-- src: P1230-03 -->
如注释所示，只考虑这些情形，是因为只有它们的内存可以确信立即释放。文件后备内存始终在页缓存中另有一个引用，因此必须经过回收处理，确保所有脏数据写回磁盘；这不适合快速释放内存。

<!-- src: P1230-04 -->
对于每个选定要释放的 VMA，建立一个 `struct mmu_gather` 对象，汇集拟释放的内存范围，以便使快表（Translation Lookaside Buffer，TLB）中的相关条目失效；快表是虚拟地址到物理地址映射的缓存。

<!-- src: P1230-05 -->
关于快表失效、取消映射和释放内存的过程，详见第 7.1 节。

<!-- src: P1230-06 -->
通过 `tlb_gather_mmu()`（见清单 7-54）建立 `struct mmu_gather`；随后调用 `unmap_page_range()`（见清单 7-60）取消该页范围的映射并更新对象中的 TLB 状态，最后由 `tlb_finish_mmu()`（见清单 7-79）结束操作。

<!-- src: P1230-07 -->
操作完成后，所有容易收割的内存都已被剥离，进程此时被视为已收割。由于此前已发送 `SIGKILL`，若进程完全没有响应，就会停留在这一状态；否则最终会被杀死。

<!-- page: 1231 -->

<!-- src: P1231-01 -->
<!-- PDF 原页无正文，仅有版权页脚；已按原始 PDF 核对。 -->
