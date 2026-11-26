<!-- page: 1192 -->

# 13

## 内存不足（OOM）

## OOM 杀手

当内存区低于其最低水位线、内存预留耗尽且直接回收失败，导致无法分配内存时，我们必须采取果断措施以避免系统变得不可用。在此阶段，OOM 杀手介入，找到占用内存最多的进程，并终止该进程及其所有关联线程。本章将探讨其实现方式，以及 OOM 杀手用于确定要终止哪个进程的标准。

Linux 内存管理子系统的核心原则之一，是虚拟内存映射与其背后的物理内存之间的解耦。

通常，由 malloc() 或 mmap() 执行的映射不会分配任何物理内存。相反，描述进程地址空间的 struct mm_struct 对象会被分配一个新的 struct vm_area_struct（虚拟内存区域，即“VMA”）对象，用于描述映射的范围（有关深入讨论，请参阅第 3 章和第 4 章）。

<!-- page: 1193 -->

因此，内存的实际分配仅在进程尝试访问该内存时才会执行。此时，CPU 硬件会触发一个异常，该异常被内核捕获并作为“缺页异常”进行处理（参见第 6 章）。

发生缺页异常时，会检查引发异常的地址，以确定该地址是否位于有效的 VMA 范围内。如果是，则按需分配内存；如果不是，则向该进程发送段错误信号。

因此，进程完全有可能访问一个有效的映射，导致内核尝试分配物理内存，却发现无法完成分配。

在这种情况下，内核必须采取某种措施以维持系统稳定性，因为该内存映射指向的是远距离内存，而且不存在任何机制来向执行该映射的进程表明分配操作无法完成。

注意 同样重要的是要注意，即使映射进程能够以某种方式获知这一情况，其结果也很可能是该进程直接终止，因为任意分配请求通常很少被允许简单地失败。鉴于 process导致内存压力的进程很可能与发生缺页异常的进程并非同一个，而且这样做也未必能真正缓解底层的内存压力。

这个东西就是 OOM 杀手，它通过确定哪个进程占用的内存最多（可通过 /proc/oom_score_adj 接口进行手动用户调整，参见第 13.2 节）并终止该进程，从而（希望）释放足够的内存以完成失败的分配。

选择要终止的进程（即“受害者”）以及释放其资源（即“收割”）是两个独立的事件，发生在不同的时间点。一旦 OOM 杀手事件发生，就会立即选定受害者，随后唤醒一个专门负责收割受害者线程的内核线程，以执行实际的内存释放操作。

只要内存释放取得了向前进展，失败的分配就会不断重试，而选定 OOM 受害者即构成进展，因此实际结果要等到杀进程操作启动之后才能确定。有关此过程如何发生的详细分析，请参见下文第 13.4 节；有关“向前进展”这一概念在内存回收中如何被利用的详细分析，请参见第 11 章。

也可以通过 sysrq-f 操作手动调用 OOM 杀手，详情请参见第 13.1.2 节。

## 13.1 内存不足状况的成因

### 13.1.1 内存分配

如第 2 章所述，为了确保系统永远不会达到内存极度匮乏、内核可能无法正常运行的状态，我们必须维持最低储备，并建立水位线，当内存低于该水位线时，我们开始尝试释放内存。

<!-- page: 1194 -->

这些水位线按内存区、按 NUMA 节点（如果启用了 NUMA）进行维护，并决定了内存回收发生的时机。内存回收是内核在不终止任何进程的情况下释放内存的手段（有关内存回收的详细探讨，请参见第 11 章）。

虽然这在第 2，但简要来说——内存区只是一个命名的物理内存范围。例如，第一个 16 MiB 的 x86-64 机器被指定 ZONE_DMA，因为这是非常古老的 DMA 设备能够访问的唯一物理内存范围。每个 NUMA 节点进一步细分物理内存范围，将 CPU 与其在电子上本地相连的内存关联起来。节点可以跨越多个内存区。

注 NUMA 是非统一内存访问（Non-Uniform Memory Access）的缩写，用于描述内核处理那些从所有 CPU 访问内存速度不均衡的架构的机制。除了关于节点和内存区的基础知识外，这超出了本书的范围。

对于文件支持的内存，内存回收可以简单地通过丢弃页缓存中的内存来实现（参见第 9 章）；而对于匿名内存（即非文件支持的内存），则需要将内存交换到磁盘。使用 slab 分配器分配的内核内存也可能通过收缩器来减小缓存大小（slab 分配器不在本书讨论范围内）。

当分配物理内存时，它最终来源于某个特定的内存区（有关如何指定该内存区的详细信息，请参阅第 2 章）。在此过程中，会检查该内存区的水位线。共有三个核心水位线——WMARK_MIN、WMARK_LOW 和 WMARK_HIGH（此外还有 WMARK_PROMO，但它用于 NUMA 的某些非常特定的用途，超出了本文的讨论范围）。

当达到低水位线时，会以 kswapd 内核线程的形式启动间接回收（每个 NUMA 节点对应一个进程）。该线程在后台执行内存回收，直到至少一个能够服务于该分配的内存区达到高水位线，随后进入睡眠状态（有关内存回收的更多信息，请参阅第 11 章）。

如果内存压力极为严重，这可能还不够——在这种情况下，某个内存区可能会达到最低水位线，此时将发生直接回收——即进程必须等待回收完成才能继续执行。

最后，如果直接回收无法释放足够的内存，我们就会陷入一种困境：根本无法处理缺页异常，从而导致进程无法继续执行。

最简单的解决方案是终止导致该内存分配的出错进程，但这样做并不公平——在 Linux 中，内存映射与内存后备之间的脱节意味着，出错进程可能与正在过度使用内存的进程毫无关联。

注意 实际上，可以通过 vm.oom_kill_allocating_task 可调参数使内核终止正在分配内存的进程。有关详细信息，请参阅第 13.3 节。

内存不足（OOM）杀手 1179

<!-- page: 1195 -->

相反，我们调用 OOM 杀手来选出最合适的受害者进程并将其终止，以便立即释放其占用的内存。即使在面临极端内存压力的情况下，这也能维持系统的稳定性。

值得思考的是，我们最初是如何陷入这种境地的——一个进程怎么可能分配超过系统可用量的内存？答案是过度承诺（overcommit）——默认情况下，内核不会限制内存映射，使其必须适配可用的物理内存，而是仅仅禁止任何单个映射超过可用的物理内存和交换空间之和（有关此机制的更多细节，请参阅第 4 章）。

### 13.1.2 sysrq-f

sysrq 接口是一种允许用户通过特殊的按键组合（通常是 alt + sysrq/print screen 键 + 一个表示要执行任务的字母）来执行操作的机制。

您的 Linux 内核可能甚至没有启用此功能（您可以通过检查 kernel.sysrq 可调参数来确定这一点，该参数会屏蔽各种可用的 sysrq 操作）。即使无法从命令行访问，也可以通过向 /proc/sysrq-trigger procfs 接口写入来触发 sysrq 事件。

此接口暴露的一个与 OOM 杀手相关的操作是 sysrq-f，它会无条件地调用内存不足杀手，并像分配失败一样杀死使用资源最多的进程。

无论 OOM 杀手调用的结果如何，这都不会导致内核恐慌（kernel panic），它只会执行内核的进程选择逻辑并终止选定的进程。

有关此功能在内核中实际如何实现的详细分析，请参阅第 13.4 节。

## 13.2 OOM 杀手分数调整

可以通过 OOM 杀手分数调整接口来调整进程被选中终止的可能性，该接口通过 procfs 以每进程的形式暴露在 /proc/$pid/oom_score_adj 中（还有一个 /proc/$pid/oom_adj 接口，但它已弃用，仅用于计算要设置给 oom_score_adj 的值，因此我们忽略它）。

分数被标准化为 -1000 到 1000 的范围，默认值为 0。在 0 时，进程被 OOM 杀手选中的可能性与其他任何（未调整的）进程相同。在 -1000 时，进程永远不会被 OOM 杀手杀死；在 1000 时，进程几乎肯定会被选中（除非另一个也被分配了非常高调整分数的进程使用了更多的内存）。

当 OOM 杀手考虑终止某个进程时，它会确定该进程正在使用多少常驻内存，并将其与系统中的所有其他进程进行比较，选择使用最多常驻内存的那个进程。

<!-- page: 1196 -->

**注意** 可以将 OOM 杀手“约束”到特定的 cgroups、cpusets 或 NUMA 配置中，但这超出了本书的范围，因此我们只考虑“全局” OOM 杀手场景，即检查所有运行中的进程，并检查它们的总常驻内存使用量占所有可用内存的比例。

此计算以每个进程使用的基本页（base pages）数量为单位，这是一个我们可以使用每进程的 oom_score_adj 值进行调整的值。

调整分数以总可用内存（结合 RAM 和总交换空间）的百分之十之一为单位表示。这用于计算等效的基本页数量，然后简单地将其加到候选进程正在使用的 RAM 和交换空间的基本页数量上，从而调整该进程被选中的可能性。

因此，这个分数可以被视为允许进程在使用一定百分比的系统内存之前被考虑终止（如果为负值），或者被视为在检查其实际使用情况之前已经使用了特定百分比的内存（如果为正值）。

例如，一个 oom_score_adj 为 -400 的进程可以使用 40% 的内存和交换空间，然后才会被考虑终止（除非所有其他进程都有负调整分数），而一个 oom_score_adj 为 20 的进程将被视为比实际多使用了 2% 的内存和交换空间。

**注意** -1000 的值，即可能的最小 OOM 分数调整，会被特殊处理，并明确将进程排除在 OOM 杀手的考虑范围之外。

有关内核实际如何执行“坏”进程选择以进行终止的详细分析，请参阅第 13.4 节。

### 13.2.1 OOM 分数

可以通过 /proc/$pid/oom_score 读取进程的当前“分数”，该功能由 proc_oom_score() 实现。

这确定了进程占用的内存基本页数量，包括其 /proc/$pid/oom_score_adj 的任何调整，将此转换为以总 RAM 和交换空间的百分之十之一为单位的整数，然后将其“规范化”到 0 到 2000 的范围。

此规范化通过将百分之十之一的分数值偏移 1000（从而将可能的最小值映射为 0 而不是 -1000），并将此总和缩放为三分之二来完成。

这种三分之二的缩放考虑了进程可能（理论上，但非实际上）占据的绝对最大值，即 100% 的内存和可能的最大 oom_score_adj，两者相加等于偏移值 3000，通过缩放为三分之二，将其限制为最大值 2000。之所以进行这种操作，是因为该值过去一直限制在此范围内，并且用户态进程可能依赖于这种情况保持不变。

内存不足（OOM）杀手 1181

<!-- page: 1197 -->

## 13.3 OOM 杀手的替代行为

可以通过两个特定的可调参数——`vm.panic_on_oom` 和 `vm.oom_kill_allocating_task`——进一步调整 OOM 杀手的标准行为。

### 13.3.1 vm.panic_on_oom

`vm.panic_on_oom` 可调参数会导致 OOM 杀手在发生内存不足状况时无条件触发内核恐慌（kernel panic），除非该状况是由 sysrq-f 触发的（参见第 13.1.2 节）。

该可调参数可以定制为仅在全局 OOM 杀手调用时触发恐慌，而不是在受 cgroup、cpusets 或 NUMA 配置约束的调用中触发，但由于这些类型的 OOM 杀手事件超出了本书的范围，因此我们忽略这种操作模式。

在那些 OOM 杀手被调用是完全不可接受的情况中，这可能很有用，因为这种情况表明系统未能按要求正常运行。

### 13.3.2 vm.oom_kill_allocating_task

如果设置了 `vm.oom_kill_allocating_task` 可调参数，则无论该进程是否使用了大量内存，都会终止发起分配的进程。

**注意** 如果进程的 `oom_score_adj` 被设置为最小值，即 -1000，那么即使设置了此可调参数，该进程也不会被终止，而是继续执行默认的 OOM 杀手行为。

在实际操作中，这不太可能是用户真正期望的行为，特别是因为引发故障的进程本身可能只使用了很少的内存，而真正导致问题的进程在被最终回收之前，可能会对其他故障进程造成大量的连带损害。

## 13.4 内核接口

我们在图 13-1 中考察了内核接口的概览。

![Vector illustrations or tables on PDF page 1197](../images/page-1197-vector-snapshot.png)

<!-- page: 1198 -->

核心分配路径 sysrq-f 调用

```text
__alloc_pages_may_oom()                       moom_callback()
out_of_memory()
select_bad_process()                               oom_kill_process()
oom_evaluate_task()                               __oom_kill_process()
oom_badness()              mark_oom_victim()      Send SIGKILL      queue_oom_reaper()
```

2. 如果终止失败，则终止并排队等待回收

1. 评估并选择进程

图 13-1: OOM 杀手内核接口

OOM 杀手的实现方便地完全实现在 `mm/oom_kill.c` 文件中。它通过 `out_of_memory()` 函数调用，并由一个 `struct oom_control` 对象参数化，如清单 13-1 所示。

```text
25  /*
26   * Details of the page allocation that triggered the oom killer that are used
to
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

内存不足（OOM）杀手 1183

![Vector illustrations or tables on PDF page 1198](../images/page-1198-vector-snapshot.png)

<!-- page: 1199 -->

```text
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
Listing 13-1: include/linux/oom.h: struct oom_control
```

在深入研究 OOM 杀手的代码之前，让我们先考察一下控制该进程的这个对象的字段。

**zonelist** 一个 `struct zonelist` 对象（参见第 2 章以获取更多细节，但大致上这是一个 `struct zoneref` 对象的数组，每个对象包含一个指向 `struct zone` 对象的链接（描述属于特定节点的内存区部分）以及一个 `enum zone_type` 索引值，指示这是哪种类型的内存区，例如 `ZONE_DMA`、`ZONE_DMA32`、`ZONE_NORMAL` 等），如果设置了 `__GFP_THISNODE` 标志，则包含由该 NUMA 节点跨越的内存区列表；否则包含由所有节点跨越的内存区，从该节点开始，按访问每个节点内存的开销顺序排列。从 OOM 杀手的角度来看，这在 `constrained_alloc()` 中被引用，以确定 cgroup cpuset 功能是否约束了分配（参见 cgroup v2 管理指南中关于 cpuset 设置的说明）。cgroups 超出了本书的范围。

**nodemask** 如果存在限制哪些节点可用于分配的 NUMA 内存策略，则该参数将非 NULL，并指示我们考虑终止的进程可能位于哪些节点上。关于 NUMA 内存策略的详细讨论超出了本书的范围。

**memcg** 内存不足状况可能发生在内存 cgroup 控制器或 memcg 内部。如果是这样，该状况将由 `mem_cgroup_out_of_memory()` 触发，该函数将指定进入内存不足状况的 memcg。memcg 的内存不足状况的处理方式与全局类型略有不同，并遵循不同的代码路径，但对此主题的讨论超出了本书的范围。

**gfp_mask** 导致内存不足失败的物理分配所指定的获取空闲页（Get Free Pages, GFP）标志。这些参数化内核分配函数，修改这些分配的执行方式。这在几个方面是有用的信息——对于 NUMA 情况，如果

<!-- page: 1200 -->

指定了 `__GFP_THISNODE`，则我们知道不再进一步考虑节点约束。此外，这是信息性的，允许我们将其报告给用户。

**order** 指示正在执行的分配的阶数，仅用于信息目的。如果使用 sysrq-f 手动触发 OOM 杀手，则设置为 -1。

**totalpages** 内部字段。系统中可用的基础页总数（包括物理内存和交换空间）。

**chosen** 内部字段。跟踪被选择终止的进程。

**chosen_points** 内部字段。跟踪分配给所选进程的“坏度分数”（badness points）。

**constraints** 内部字段。指示应用于内存不足杀手调用的内存策略、cgroup 等约束。对这些的讨论超出了本书的范围。

### 13.4.1 冒着 OOM 风险分配内存

正如第 2 章所探讨的，我们首先尝试使用每 CPU 页（Per-CPU-Page, PCP）链表来分配内存；如果失败，则尝试分配内存，使得没有任何内存区的内存低于低水位线（low water mark）。如果这也失败了，我们将进入分配“慢路径”（slow path），并调用 `__alloc_pages_slowpath()`（更多细节请参见第 11 章的 11.1 节以及从 11-1 开始的列表）。

在此情况下，内存回收将尝试从处于最低水位线的内存区分配内存。如果这失败，且分配标志允许，则尝试直接回收，以同步地释放内存来满足请求。

最后，如果这仍然无法释放足够的内存来满足分配请求，则会调用 `__alloc_pages_may_oom()` 进行最后的尝试，必要时调用 OOM 杀手并释放内存以完成分配。

我们在清单 13-2 中探讨此函数。

```text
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

内存不足（Out Of Memory, OOM）杀手 1185

<!-- page: 1201 -->

```text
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

```text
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
4455                   * Help non-failing allocations by giving them access to
memory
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
Listing 13-2: mm/page_alloc.c: __alloc_pages_may_oom()
```

该函数首先尝试获取全局内存不足锁（out of memory lock），即 `oom_lock`。它将锁被竞争视为另一个进程正在执行内存不足处理的指示，并认为这意味着正在取得进展。

**注意** `__alloc_pages_may_oom()` 函数以尽力而为（best effort）的方式运行——如果取得了任何形式的进展，调用者 `__alloc_pages_slowpath()` 函数将循环回来并再次尝试分配。

我们通过 `get_page_from_freelist()` 再次尝试分配内存，仅设置非常高的水位线并禁止直接回收——这是最后一次尝试，看看我们是否可以避免杀死进程，因为如果有一个进程正在并行地被终止，这可能成功，在这种情况下中止操作是安全的。

然后我们处理一些边缘情况——如果当前进程正在执行核心转储（core dump），如果我们允许分配成功，所有内存预留可能会迅速耗尽。

### 同样，对于内存回收难以提供的高阶页簇（由阶数超过 PAGE_ALLOC_COSTLY_ORDER 决定，该值硬编码为 3 阶）

内存不足（OOM）杀手 1187

<!-- page: 1203 -->

释放内存占用大户的页簇不太可能有所帮助，因此在这种情况下，我们也会使分配失败。

同样，如果设置了 __GFP_RETRY_MAYFAIL 标志，那么分配失败是可以接受的，我们不应诉诸于调用 OOM 杀手。此外，如果设置了 __GFP_THISNODE，我们也无能为力，因为我们无法将操作限制在此节点上。

如果可分配的最大内存区低于 ZONE_NORMAL，我们同样无法确定杀死某个进程会在所需的内存区中释放内存，因此在这种情况下我们也会中止。

最后，如果全局 gfp_allowed_mask 值清除了 __GFP_IO 或 __GFP_FS（通过 pm_suspended_storage() 检查），这表明通过 OOM 杀手释放内存不会成功，因此我们必须中止分配。

最后，我们准备实际调用 OOM 杀手，这是通过 out_of_memory() 完成的。如果成功，或者设置了 __GFP_NOFAIL 标志（表明我们不能容忍分配失败），则表明确实取得了进展；如果设置了 __GFP_NOFAIL 标志，我们将尝试在不执行水位线限制的情况下进行分配，以访问所有可用的内存储备。

有关 GFP 标志和物理分配的更多细节，请参阅第 2 章；有关调用 __alloc_pages_slowpath() 函数的更多信息，请参阅第 11 章。

我们在清单 13-5 和第 13.4.3 节中考察 out_of_memory()。

### 13.4.2 通过 sysrq-f 手动调用 OOM 杀手

当用户按下 sysrq 键组合并按下 f 键（通常是 Control + Sysrq/PrintScrn + F），且 sysrq 已启用到允许此操作的级别（或者用户手动向 /proc/sysrq-trigger 传递 f），这将通过 sysrq_handle_moom() 触发 OOM 杀手的手动运行，最终调用 moom_callback()，我们在清单 13-3 中考察该函数。

```text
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
Listing 13-3: drivers/tty/sysrq.c: moom_callback()
```

<!-- page: 1204 -->

我们配置一个 struct oom_control 对象并以与分配时调用 OOM 杀手相同的方式将其传递给 out_of_memory()，但重要的是我们将阶数设置为 -1，以表明这是手动调用。

### 如果尝试杀死内存占用大户失败，我们只是在此报告该努力失败。

在 OOM 杀手的实现中，我们利用手动 sysrq 调用的 OOM 杀手将阶数设置为 -1 这一事实来识别这种情况，并避免某些仅适用于低内存场景的行为，例如 panic-on-oom 以及当找不到可终止的进程时引发 panic。此检查由 is_sysrq_oom() 执行，我们在清单 13-4 中考察该函数。

```text
152  /*
153   * order == -1 means the oom kill is required by sysrq, otherwise only
154   * for display purposes.
155   */
156  static inline bool is_sysrq_oom(struct oom_control *oc)
157  {
158          return oc->order == -1;
159  }
Listing 13-4: mm/oom_kill.c: is_sysrq_oom()
```

### 13.4.3 内存不足杀手

执行内存不足处理的关键函数是 out_of_memory()，我们在清单 13-5 中探索该函数（省略 OOM 杀手通知器和 cgroup/NUMA 约束逻辑）。

```text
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

内存不足（OOM）杀手 1189

<!-- page: 1205 -->

```text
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
1157                  oom_kill_process(oc, "Out of memory (oom_kill_allocating_task)
");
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

```text
1177          return !!oc->chosen;
1178 }
Listing 13-5: mm/oom_kill.c: out_of_memory()
```

我们首先通过全局变量 oom_killer_disabled 检查 OOM 杀手是否被完全禁用。在 freeze_processes() 中，电源事件或 kexec（一种可以在运行中的内核中加载新内核的机制）会通过 oom_killer_disable() 禁用它。OOM 通过 oom_killer_enable() 重新启用。

然后我们对当前进程调用 task_will_free_mem()（我们在清单 13-7 中考察该函数），该函数确定进程是否正在释放内存（即通过退出并拆除其内存），在这种情况下，我们应该将其标记为目标 OOM 受害者，并将其排队以立即被收割，退出并表明 OOM 杀死已启动。

我们通过 mark_oom_victim() 将进程标记为 OOM 受害者（我们在清单 13-18 中考察该函数），并通过 queue_oom_reaper() 将其排队以进行收割（我们在清单 13-21 中考察该函数）。

如果失败的分配指定了 GFP 掩码，并且该掩码中 __GFP_FS 被清除，这表明文件系统无法被访问（例如，该分配是由文件系统发起的，并且为了阻止无限递归而清除了此标志），但这并不是我们可以满足的条件，因为在此上下文中杀死进程无法提供内存。

按照惯例，在这种情况下，我们返回 true，表示我们应该循环回去并再次尝试分配。

然后，我们通过 check_panic_on_oom() 检查是否应当根据 vm.panic_on_oom 可调参数在 OOM 时触发内核恐慌（panic），我们在清单 13-6 中对此进行了检查（省略了超出范围的受约束 NUMA/cgroup 分配检查）。

```text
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
Listing 13-6: mm/oom_kill.c: check_panic_on_oom()
```

如果全局变量 sysctl_panic_on_oom 因 vm.panic_on_oom 可调参数被设置而已被设定，那么只有当 OOM 杀手是通过 sysrq-f 调用时，我们才不会触发恐慌。

内存不足（OOM）杀手 1191

<!-- page: 1207 -->

回到清单 13-5 中的 out_of_memory()，然后我们检查 vm.oom_kill_allocating_task 可调参数是否被设置，首先检查这是否是一个用户态线程。

我们通过断言当前线程的 struct task_struct->mm 值非 NULL 来确定它是否为用户态线程。该字段指向描述用户态进程虚拟地址空间的 struct mm_struct，因此它为 NULL 表明该进程是一个内核线程（注意，内核线程有时可能将此值设置为非 NULL，因此这是充分条件，但非必要条件）。

然后，我们通过 oom_unkillable_task() 检查当前进程是否“不可杀死”（我们在列表 ?? 中对此进行了检查），如果并非如此，且当前进程的 oom_score_adj 未设置为最小值 OOM_SCORE_ADJ_MIN，那么我们就选择当前进程，将 struct oom_control->chosen 设置为当前进程（当前线程的描述对象 struct task_struct 首先通过 get_task_struct() 固定）。

最终调用 oom_kill_process() 来执行杀死操作（我们稍后在清单 13-15 中对此进行检查）。请注意，这与我们上面检查的 task_will_free_mem() 情况非常不同——这是因为如果进程（以及相关的线程）当前并不处于退出过程中，则需要做更多的清理工作。

最后，在这种情况下，我们退出并表明 OOM 杀手已成功。在此之后，我们已排除所有边缘情况，并到达核心逻辑——将不良进程的选择推迟到 select_bad_process()，我们稍后将在清单 13-10 中对此进行检查。

如果我们无法以这种方式选择一个不良进程，那么我们就处于危机状态并如此报告（除非这是通过 sysrq-f 调用的 OOM 杀手），并使内核陷入恐慌。

否则，如果选择了某个进程，我们再次依赖 oom_kill_process()（我们在清单 13-15 中对此进行检查）来执行实际的进程杀死操作。

我们回到 task_will_free_mem()，在清单 13-7 中对其进行检查。

```text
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

```text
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
Listing 13-7: mm/oom_kill.c: task_will_free_mem()
```

注 在 Linux 中，进程的概念可能会令人困惑——每个 struct task_struct 对象代表一个任务，在内核中被称为进程，但映射到线程。for_each_process() 遍历每个任务，即每个线程。

该函数以 struct task_struct 为参数，用于确定杀死其所属进程（或更严格地说，线程组领导者）以及随之杀死自身是否即将释放内存（并且

内存不足（OOM）杀手 1193

<!-- page: 1209 -->

因此，选择该进程作为名义上的受害者可以避免不必要地杀死仍在运行的进程）。

这封装了 __task_will_free_mem() 函数，该函数确定杀死一个进程是否会释放内存。我们稍后将在清单 13-9 中对此进行检查。

首先，我们排除其 struct mm_struct 虚拟地址空间描述符不存在的情况，因为我们无法确定是否已经过了内存已被释放的时间点。

然后，我们调用 __task_will_free_mem() 来确定该任务是否确实会释放内存。如果没有，那么我们简单地返回 false。

如果有，那么我们需要考虑一些边缘情况——我们检查 struct mm_struct->flags 字段，看是否设置了 MMF_OOM_SKIP 标志。如果已设置，这表明内存已经被 OOM 收割者（OOM reaper）排空，因此我们不会看到更多内存被释放。

最后，如果没有东西固定虚拟地址空间，即 struct mm_struct->mm_users 没有增加（mm_users 等于 1 表明仅用户态使用该虚拟映射），那么我们没有理由反驳 __task_will_free_mem() 的结果，并返回 true。

如果虚拟地址空间正以某种方式被内核使用，我们需要考虑一个非常具体的边缘情况——考虑以共享虚拟内存地址空间的方式生成的任务，但不与其他共享同一地址空间的线程共享信号。

这可以通过设置 CLONE_VM（表示应共享虚拟地址空间）但不设置 CLONE_SIGHAND（表示不处理发送到线程组的信号，意味着使用同一虚拟地址空间的其他线程会死亡，但该线程不会）的 clone() 来实现。

此外，内核线程可以通过 kthread_use_mm() 利用用户态虚拟地址空间，并基本上将其适配为自己的地址空间；同样地，该任务也不会随着最初建立该虚拟地址空间的线程组（thread group）一起退出。

为了评估这一点，我们通过 for_each_process() 遍历所有任务，忽略那些不共享 struct mm_struct 的任务（通过 process_shares_mm() 检查，参见清单 13-8），或者那些共享相同信号处理程序的任务（我们知道这些任务肯定会随着被查询的任务一起退出，通过  检查）。

最后，如果我们发现任何不属于此类别的任务，那么我们就找到了上述描述的异常值。然后我们手动将此任务与 __task_will_free_mem()（在清单 13-9 中）进行对比。如果检查失败，则退出循环并返回 false；否则，如果所有检查都通过，则返回 true。

```text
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

```text
494          for_each_thread(p, t) {
495                  struct mm_struct *t_mm = READ_ONCE(t->mm);
496                  if (t_mm)
497                          return t_mm == mm;
498           }
499          return false;
500  }
Listing 13-8: mm/oom_kill.c: process_shares_mm()
```

process_shares_mm() 函数遍历属于同一线程组（即关联的用户态进程的每个线程）的每个任务所关联的每个线程，检查是否有任何一个匹配被查询的 struct mm_struct 虚拟地址空间对象。

这是必要的，因为每个任务可能正在退出，因此可能不再引用 struct mm_struct。如果存在引用，则即使进程部分退出，该进程也共享该虚拟地址空间。

```text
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
Listing 13-9: mm/oom_kill.c: __task_will_free_mem()
```

__task_will_free_mem() 函数首先处理进程正在转储核心（core dumping）的边界情况——这是一个耗时的过程，因此即使进程正在退出，我们也不会看到内存及时释放以变得有用，因此对于该函数的目的而言，我们认为该进程没有释放内存。

然后我们考虑表明进程将退出的两种情况——SIGNAL_GROUP_EXIT 标志已设置，表明已发出指示进程退出的信号；或者 struct task_struct->flags 字段设置了 PF_EXITING 标志，表明任务正在关闭过程中。

内存不足（OOM）杀手 1195

<!-- page: 1211 -->

（由于没有信号，我们还必须检查线程组是否为空，即这是唯一的任务，通过 thread_group_empty() 完成）。

### 13.4.4 受害者选择

我们检查选择进程的函数 select_bad_process()，如清单 13-10 所示。

```text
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
Listing 13-10: mm/oom_kill.c: select_bad_process()
```

select_bad_process() 函数累积分配给每个进程的“点数”，这些点数映射到每个进程使用的常驻内存量（表示为有符号长整数），从可能的最小值开始。

分配给点数最多的进程的点数被赋值给 struct oom_control->chosen_points，同时关联的进程被赋值给 struct oom_control->chosen。

我们简单地遍历每个进程，通过 oom_evaluate_task()（显示在清单 13-11 中）评估每个进程，该函数计算每个进程的分数，并更新 struct oom_control->chosen_points 和 struct oom_control->chosen 字段。

如果在任何阶段 oom_evaluate_task() 函数返回 false，这表明 struct oom_control->chosen 已被设置为无效值，指示操作失败，因此应提前退出循环（注意，这仍然表示成功，因为中止意味着 OOM 杀手无需选择新的受害者）。

```text
308  static int oom_evaluate_task(struct task_struct *task, void *arg)
309  {
310          struct oom_control *oc = arg;
311          long points;
312
```

<!-- page: 1212 -->

```text
313          if (oom_unkillable_task(task))
314                  goto next;
...
320           /*
321           * This task already has access to memory reserves and is being killed
.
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
Listing 13-11: mm/oom_kill.c: oom_evaluate_task()
```

我们首先评估正在检查的任务是否不可杀死，我们通过 oom_unkillable_task() 执行此操作，我们在清单 ?? 中对其进行检查。

内存不足（OOM）杀手 1197

<!-- page: 1213 -->

```text
161  /* return true if the task is not adequate as candidate victim task. */
162  static bool oom_unkillable_task(struct task_struct *p)
163  {
164          if (is_global_init(p))
165                  return true;
166          if (p->flags & PF_KTHREAD)
167                  return true;
168          return false;
169  }
Listing 13-12: mm/oom_kill.c: oom_unkillable_task()
```

在 oom_unkillable_task() 中，我们评估某个任务是否根本无法被杀死。存在两种情况——全局 init 进程，通过 is_global_init() 进行测试（这是在用户态中运行的第一个任务）以及内核线程——我们通过确定该任务是否设置了 PF_KTHREAD 标志来识别它是否属于此类。

如果这两种情况都不符合，则该任务不被视为不可杀死的。

回到 oom_evaluate_task()，在断言该任务确实不是不可杀死的之后，我们接着检查，如果这不是由 sysrq-f 触发的 OOM 杀手调用（因为此测试仅在严重的内存压力下相关），该任务是否已通过 tsk_is_oom_victim() 被标记为 OOM 受害者。

在这种情况下，如果当前正被 OOM 杀手杀死的 struct mm_struct 没有设置 MMF_OOM_SKIP 标志，这表明我们应该中止，因为该任务正处于被杀死的进程中，因此此时可能无法访问任何内存预留（但一旦杀死过程完成，这些预留将变得可访问）。

如果设置了 MMF_OOM_SKIP，这表明由关联的 struct mm_struct 描述的虚拟地址空间对 OOM 没有兴趣，因此我们可以继续检查下一个任务。

当已知某个进程即将分配大量内存时，确保如果调用了 OOM 杀手，该进程被选为受害者是有意义的。

```text
In these instances, set_current_oom_origin() is used to mark the current
process as such, later cleared via clear_current_oom_origin() and tested for in
oom_evaluate_task() via oom_task_origin().
```

当代表用户态线程分配内存时，环形缓冲区会设置此标志；在某些情况下（超出本书范围），内核共享内存（KSM）也会设置此标志；此外，当用户调用 swapoff 以禁用交换文件时，交换文件机制也会设置此标志。

在 oom_evaluate_task() 中，我们检查此条件，如果存在，则将该任务标记为具有最大可能的点数，从而使其几乎肯定被选中。

最后，一旦考虑了所有边缘情况，我们就采取适用于大多数进程的常规路径，通过 oom_badness() 评估任务的“坏度”，我们在清单 13-13 中对此进行了检查。

```text
192  /**
```

<!-- page: 1214 -->

```text
193   * oom_badness - heuristic function to determine which candidate task to kill
194   * @p: task struct of which task we should calculate
195   * @totalpages: total present RAM allowed for page allocation
196   *
197   * The heuristic for determining which task to kill is made to be as simple
and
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
227           * The baseline for the badness score is the proportion of RAM that
each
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

内存不足（OOM）杀手 1199

<!-- page: 1215 -->

```text
238          return points;
239  }
Listing 13-13: mm/oom_kill.c: oom_badness()
```

在这里，我们再次通过 oom_unkillable_task() 断言该任务不是不可杀死的（参见列表 ??），使用 LONG_MIN，即最小的有符号长整数值，以提供实际上最小的分数，从而排除该任务被选中的可能性。

接下来，我们通过 find_lock_task_mm() 获取围绕该任务的锁，以防止它在下方消失，我们在清单 13-14 中对此进行了检查。

```text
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
Listing 13-14: mm/oom_kill.c: find_lock_task_mm()
```

在 find_lock_task_mm() 中，我们遍历代表与传入任务位于同一进程内的每个线程的任务，确定是否有任何线程保持对描述它们之间共享的虚拟地址空间的 struct mm_struct 的引用。

这样做是因为进程可能正处于被销毁的过程中，但至少有一个线程可能仍然保持对虚拟地址空间的引用，这就足以满足我们的需求。

一旦我们对任务建立了锁，就可以确定它不会被移除，因此返回是安全的。如果我们找不到这样的线程，我们返回 NULL。

<!-- page: 1216 -->

回到清单 13-13 中的 oom_badness()，我们注意到，如果 find_lock_task_mm() 再次返回 NULL，我们将分数设置为最小可能值，以表明不应选择该进程。

然后我们考虑最后三个边缘情况——如果进程的 /proc/$pid/oom_score_adj 被设置为最小可能分数（OOM_SCORE_ADJ_MIN），或者如果进程已设置 MMF_OOM_SKIP 标志（表明如果释放该进程，不太可能产生任何显著的内存），或者如果我们正处于 vfork() 操作之中，那么我们通过返回 LONG_MIN 来表明不应选择该任务（当然，在此之前先释放对任务的锁）。

前两种情况不言自明——两者都明确旨在表明不应考虑对该进程进行 OOM 杀死，但第三种情况需要稍作解释。

vfork() 操作（也可以通过指定 CLONE_VFORK 的 clone() 系统调用来实现）类似于普通的 fork()，只是不复制页表，并且父进程被挂起，直到子进程退出或调用 execve()。

在 oom_badness() 中，我们通过 in_vfork() 检查该任务是否是父进程的 vfork 子进程。如果是这种情况，它没有内存可以释放，我们单独考虑其父进程。

在考虑了所有边缘情况后，我们计算进程的“坏度”分数，即与其驻留内存成比例的索引值，同时考虑任何 /proc/$pid/oom_score_adj 修饰符。

我们通过获取进程使用的驻留基础页、交换项和页表的总和，并加上以基础页表示的 oom_score_adj 修饰符（调整分数以系统中可用基础页总数的千分之一表示）来计算“坏度”分数。

在从任务中检索相关数据后，我们在添加调整值并返回之前释放其锁。

### 13.4.5 受害者终止

回到 out_of_memory()（如清单 13-5 所示），我们可以看到，一旦选中了要终止的进程，实际的进程终止操作就被推迟到 oom_kill_process() 中执行，我们将在清单 13-15 中对其进行考察（省略了超出范围的 cgroup 处理）。

```text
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

内存不足 (OOM) 杀手 1201

<!-- page: 1217 -->

```text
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
Listing 13-15: mm/oom_kill.c: oom_kill_process()
```

我们建立了一个速率限制变量 oom_rs，以限制 OOM 杀手输出的重复频率。本书不讨论此细节。

我们获取任务的锁，然后再次通过清单 13-7 中所示的 task_will_free_mem() 评估该进程是否正在被终止，从而会简单地释放内存。

如果是这样，则通过 mark_oom_victim()（参见清单 13-18）将该任务标记为 OOM 受害者（这反过来使进程能够访问内存预留，以服务于其释放内存），并通过 queue_oom_reaper()（参见清单 13-21）将其加入收割队列，然后解锁该任务并减少其引用计数。

**注意** 在 oom_evaluate_task()（如清单 13-11 所示）中，我们通过 get_task_struct() 增加所选任务的引用计数，因此我们可以确信此时该任务不会在我们脚下消失。

然后，我们通过 dump_header() 输出关于所选进程的详细信息（以速率限制的方式，以避免刷屏内核环形缓冲区），我们将在清单 13-16 中对其进行考察（省略了超出范围的 cgroup 逻辑）。

```text
452  static void dump_header(struct oom_control *oc, struct task_struct *p)
453  {
454          pr_warn("%s invoked oom-killer: gfp_mask=%#x(%pGg), order=%d,
oom_score_adj=%hd\n",
455                  current->comm, oc->gfp_mask, &oc->gfp_mask, oc->order,
456                            current->signal->oom_score_adj);
457          if (!IS_ENABLED(CONFIG_COMPACTION) && oc->order)
458                  pr_warn("COMPACTION is disabled!!!\n");
```

<!-- page: 1218 -->

```text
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
Listing 13-16: mm/oom_kill.c: dump_header()
```

dump_header() 函数输出熟悉的 OOM 杀手头部信息，通过 show_mem() 指示当前空闲内存的状态，同时显示 slab 信息；如果设置了 vm.oom_dump_tasks 可调参数，则输出任务列表及其内存使用情况以及 /proc/$pid/oom_score_adj 值。

### 参见第 14 章中的 14.4 节，以详细检查示例输出，了解其在实践中的样子。

回到 oom_kill_process() 和清单 13-15，我们看到我们将标记要终止的进程这一繁重工作推迟到 __oom_kill_process() 中执行，我们从清单 13-17 开始对其进行考察（省略了超出范围的 cgroup 和事件逻辑）。

```text
917  static void __oom_kill_process(struct task_struct *victim, const char *message
```

)

```text
918  {
919          struct task_struct *p;
920          struct mm_struct *mm;
921          bool can_oom_reap = true;
922
923          p = find_lock_task_mm(victim);
924          if (!p) {
925                  pr_info("%s: OOM victim %d (%s) is already exiting. Skip
killing the task\n",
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

内存不足 (OOM) 杀手 1203

<!-- page: 1219 -->

```text
...
943           /*
944           * We should send SIGKILL before granting access to memory reserves
945           * in order to prevent the OOM victim from depleting the memory
946           * reserves from the user space under its control.
947            */
948          do_send_sig_info(SIGKILL, SEND_SIG_PRIV, victim, PIDTYPE_TGID);
949          mark_oom_victim(victim);
950          pr_err("%s: Killed process %d (%s) total-vm:%lukB, anon-rss:%lukB,
file-rss:%lukB, shmem-rss:%lukB, UID:%u pgtables:%lukB oom_score_adj:%hd\
n",
951                  message, task_pid_nr(victim), victim->comm, K(mm->total_vm),
952                  K(get_mm_counter(mm, MM_ANONPAGES)),
953                  K(get_mm_counter(mm, MM_FILEPAGES)),
954                  K(get_mm_counter(mm, MM_SHMEMPAGES)),
955                  from_kuid(&init_user_ns, task_uid(victim)),
956                  mm_pgtables_bytes(mm) >> 10, victim->signal->oom_score_adj);
957          task_unlock(victim);
Listing 13-17: mm/oom_kill.c: __oom_kill_process() Header
```

在 __oom_kill_process() 中，我们首先调用 find_lock_task_mm()（如清单 13-14 所示），以查找并锁定一个属于与目标受害者任务相同进程的任务，并且该任务还引用了描述进程虚拟地址空间的有效 struct mm_struct 对象。

如果我们无法做到这一点，我们会记录该进程正在退出，减少引用计数并退出；否则，如果我们获取的任务与目标受害者任务不同，我们会增加其引用计数，减少受害者的引用计数，并交换它们。

然后，我们使用 mmgrab() 增加与虚拟地址空间关联的 struct mm_struct->mm_count，这保护了该对象即使拥有者任务退出也不会被释放。

在将进程标记为受害者之前，我们发送 SIGKILL 信号以无条件地启动进程的退出，并激活内存管理代码中围绕待处理致命信号的各种检查，以防止耗尽一旦标记受害者状态后就可用的内存预留。

通过 mark_oom_victim() 将进程标记为受害者，我们将在清单 13-18 中对其进行考察。完成此操作后，我们输出相关信息，然后释放任务上的锁。

进程的实际终止由 OOM 收割者执行，我们将在 13.4.6 节中讨论（省略了超出范围的任务冻结和跟踪逻辑）。

```text
747  /**
748   * mark_oom_victim - mark the given task as OOM victim
749   * @tsk: task to mark
750   *
751   * Has to be called with oom_lock held and never after
```

<!-- page: 1220 -->

```text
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
Listing 13-18: mm/oom_kill.c: mark_oom_victim()
```

mark_oom_victim() 函数引用了 struct task_struct->signal 的 struct signal_struct->oom_mm 字段，该字段为 struct mm_struct 类型，用于跟踪受 OOM 收割（OOM reaping）影响的虚拟地址空间。

我们原子地比较并交换该字段与受害任务的字段，如果该字段尚未设置（这表明进程已经处于 OOM 杀手的处理之下），则调用 mmgrab() 以增加虚拟地址空间的引用计数，并使用 MMF_OOM_VICTIM 标志将该地址空间标记为受害者，随后增加当前 OOM 受害者数量的原子计数器 oom_victims。

在标记受害者之后，我们现在继续确保覆盖所有共享 struct mm_struct 但不存在于同一线程组中的任务，然后在清单 13-19 中执行最终的清理任务。

```text
917           /*
918           * Kill all user processes sharing victim->mm in other thread groups,
if
919           * any.  They don't get access to memory reserves, though, to avoid
920           * depletion of all memory.  This prevents mm->mmap_lock livelock when
an
921           * oom killed thread cannot exit because it requires the semaphore and
922           * its contended by another thread trying to allocate memory itself.
923           * That thread will now get access to memory reserves since it has a
924           * pending fatal signal.
925            */
926          rcu_read_lock();
927          for_each_process(p) {
```

内存不足（OOM）杀手 1205

<!-- page: 1221 -->

```text
928                  if (!process_shares_mm(p, mm))
929                          continue;
930                  if (same_thread_group(p, victim))
931                          continue;
932                  if (is_global_init(p)) {
933                          can_oom_reap = false;
934                          set_bit(MMF_OOM_SKIP, &mm->flags);
935                          pr_info("oom killer %d (%s) has mm pinned by %d (%s)\n
",
936                                          task_pid_nr(victim), victim->comm,
937                                          task_pid_nr(p), p->comm);
938                          continue;
939                    }
940                    /*
941                   * No kthread_use_mm() user needs to read from the userspace
so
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
Listing 13-19: mm/oom_kill.c: __oom_kill_process() Footer
```

在清单 13-19 中展示的 __oom_kill_process() 的后半部分，我们处理了共享 struct mm_struct 但不存在于同一线程组中的任务的边缘情况。这种情况可能发生在 clone() 设置了 CLONE_VM 但未设置 CLONE_SIGHAND 时，或者当内核线程通过 kthread_use_mm() “采用”虚拟地址空间时。

我们通过 for_each_process() 遍历每个进程，忽略那些不共享 struct mm_struct 的进程（通过 process_shares_mm() 检查），或者那些共享相同信号处理器的进程（通过 . 检查）。

然后我们考虑全局初始化进程（global initialisation process）固定（pin）struct mm_struct 的特殊情况，该进程是不可杀死的，通过 is_global_init() 进行检查——如果是这种情况，我们禁止收割，并通过 MMF_OOM_SKIP 标志将该 struct mm_struct 标记为在后续评估中跳过。

<!-- page: 1222 -->

如果该任务是内核线程，我们跳过它，因为我们可以安全地收割内存，因为任何尝试从被收割进程的虚拟地址空间读取内存的操作都会被适当处理。

最后，对于非线程组共享的 struct mm_struct 的普通实例，我们设置 SIGKILL 信号。这样做是为了防止这些任务在尝试收割同一虚拟地址空间时，通过分配内存而引发问题。

在考虑了这些边缘情况任务之后，我们通过 queue_oom_reaper() 将该进程加入收割队列，我们将在清单 13-21 中对其进行考察。然后，我们降低 struct mm_struct 和 struct task_struct 的引用计数，这些引用计数之前被提升以在整个操作过程中将这些对象固定在内存中。

### 13.4.6 OOM 回收器 (OOM Reaper)

实际的进程终止工作由 OOM “回收器”（reaper）执行，它运行在一个专用的内核线程中，该线程由静态变量 `oom_reaper_th` 中的 `struct task_struct` 表示。

回收器使用 `oom_reaper_wait` 等待队列来触发线程唤醒并执行回收操作。它将待回收任务列表的头部存储在 `oom_reaper_list` 中（使用 `struct task_struct->oom_reaper_list` 字段将任务串联起来以维护待回收任务的链表），对这些字段的操作（以及一般的回收操作）由 `oom_reaper_lock` 自旋锁保护。

**注** 等待队列（wait queue）是一个等待事件发生的任务列表，是内核中关键的同步机制。等待的任务会挂起其操作，直到指定条件变为真。关于此原语的深入讨论超出了本书的范围。

OOM 回收器在 `oom_init()` 中初始化，我们在清单 13-20 中对其进行考察。

```text
732  static int __init oom_init(void)
733  {
734          oom_reaper_th = kthread_run(oom_reaper, NULL, "oom_reaper");
735  #ifdef CONFIG_SYSCTL
736          register_sysctl_init("vm", vm_oom_kill_table);
737  #endif
738          return 0;
739  }
Listing 13-20: mm/oom_kill.c: oom_init()
```

这启动了 `oom_reaper` 内核线程，该线程运行 `oom_reaper()`（参见清单 13-24），其 `struct task_struct` 存储在 `oom_reaper_th` 中，同时也注册了 sysctl 处理器。

内存不足 (OOM) 杀手 1207

<!-- page: 1223 -->

该内核线程运行 `oom_reaper()` 函数，我们在清单 13-24 中对其进行考察。在考察该函数之前，我们先考察清单 13-21 中的 `queue_oom_reaper()`，这是将任务加入回收队列的函数。

```text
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
694          if (test_and_set_bit(MMF_OOM_REAP_QUEUED, &tsk->signal->oom_mm->flags)
)
695                  return;
696
697          get_task_struct(tsk);
698          timer_setup(&tsk->oom_reaper_timer, wake_oom_reaper, 0);
699          tsk->oom_reaper_timer.expires = jiffies + OOM_REAPER_DELAY;
700          add_timer(&tsk->oom_reaper_timer);
701  }
Listing 13-21: mm/oom_kill.c: queue_oom_reaper()
```

重要的是，在被加入回收队列之前，描述进程虚拟地址空间的 `struct mm_struct` 已经由 `mark_oom_victim()` 放置到了 `struct task_struct->signal->oom_mm` 中。

`struct signal_struct` 字段 `struct task_struct->signal` 代表线程组（即进程中的线程）中任务的共享信号处理器，因此它代表整个线程组或进程，这就是为什么我们将要回收的 `struct mm_struct` 存储在这里的原因。

`struct mm_struct` 标志 `MMF_OOM_REAP_QUEUED` 标记进程已加入 OOM 回收队列，因此 `queue_oom_reaper()` 检查该标志是否已设置，如果已设置则退出，否则将其设置。

请注意，当我们把一个进程加入回收队列时，我们已经在 `__oom_kill_process()` 中向该进程发送了 SIGKILL 信号（如清单 13-17 所示）。因此，我们延迟启动回收，希望进程以这种方式退出时能自行完成回收工作。

因此，回收成为了一种最后的努力，旨在掏空无响应的进程，释放尽可能多的内存。唤醒回收器之前的延迟由 `OOM_REAPER_DELAY` 指定，并硬编码为 2 秒（如注释所示，这是一个启发式确定的值）。

**注** `struct task_struct` 和 `struct mm_struct` 对象的引用计数都被仔细维护——任务的引用计数在 `oom_evaluate_task()`（列表

<!-- page: 1224 -->

13-11）中选定任务时以及 `queue_oom_reaper()`（清单 13-21）中入队时递增，并在各自使用完毕后递减。`struct mm_struct` 的引用计数在 `__oom_kill_process()` 和 `mark_oom_victim()` 中递增，并在使用时释放。

当定时器到期时，调用 `wake_oom_reaper()` 函数以唤醒回收器线程。我们在清单 13-22 中对其进行考察（省略了超出范围的跟踪钩子）。

```text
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
Listing 13-22: mm/oom_kill.c: wake_oom_reaper()
```

检查描述受害进程虚拟地址空间的 `struct mm_struct`，看其是否设置了 `MMF_OOM_SKIP` 标志。如果是，则丢弃任务的引用计数并退出。

当进程不应被视为 OOM 杀死的候选者，且我们确定这种情况时，会设置此标志。设置此标志的一个重要情况是在 `exit_mmap()` 中，该函数在释放进程的所有内存映射时被调用。我们在清单 13-23 中考察相关部分。

```text
3074 /* Release all mmaps. */
3075 void exit_mmap(struct mm_struct *mm)
3076 {
...
3084          if (unlikely(mm_is_oom_victim(mm))) {
3085                    /*
3086                   * Manually reap the mm to free as much memory as possible.
3087                   * Then, as the oom reaper does, set MMF_OOM_SKIP to disregard
```

内存不足 (OOM) 杀手 1209

<!-- page: 1225 -->

```text
3088                   * this mm from further consideration.  Taking mm->mmap_lock
for
3089                   * write after setting MMF_OOM_SKIP will guarantee that the
oom
3090                   * reaper will not run on this mm again after mmap_lock is
3091                   * dropped.
3092                     *
3093                   * Nothing can be holding mm->mmap_lock here and the above
call
3094                   * to mmu_notifier_release(mm) ensures mmu notifier callbacks
in
3095                   * __oom_reap_task_mm() will not block.
3096                     */
3097                  (void)__oom_reap_task_mm(mm);
3098                  set_bit(MMF_OOM_SKIP, &mm->flags);
3099           }
...
3130 }
Listing 13-23: mm/mmap.c: exit_mmap() OOM killer logic
```

这意味着我们肯定知道，对于正在退出的进程，`MMF_OOM_SKIP` 标志将被设置，因此我们执行回收器的延迟给了已收到 SIGKILL 信号的进程一个退出的机会，从而让我们在这里跳过它。它还通过 `__oom_reap_task_mm()`（参见清单 13-27）执行手动回收，以确保我们回收尽可能多的内存。

回到清单 13-22 中的 `wake_oom_reaper()`，在检查 `MMF_OOM_SKIP` 之后，我们在将当前任务放置在 `oom_reaper_list` 顶部之前获取 `oom_reaper_lock`，并使用 `oom_reaper_wait` 等待队列唤醒回收器线程。

这导致 `oom_reaper()` 在 OOM 回收器内核线程中被唤醒（在用户态中列为 `[oom_reaper]`），我们在清单 13-24 中对其进行考察。

```text
639  static int oom_reaper(void *unused)
640  {
641          set_freezable();
642
643          while (true) {
644                  struct task_struct *tsk = NULL;
645
646                  wait_event_freezable(oom_reaper_wait, oom_reaper_list != NULL)
;
647                  spin_lock_irq(&oom_reaper_lock);
648                  if (oom_reaper_list != NULL) {
649                          tsk = oom_reaper_list;
650                          oom_reaper_list = tsk->oom_reaper_list;
651                    }
652                  spin_unlock_irq(&oom_reaper_lock);
```

<!-- page: 1226 -->

```text
653
654                  if (tsk)
655                          oom_reap_task(tsk);
656           }
657
658          return 0;
659  }
Listing 13-24: mm/oom_kill.c: oom_reaper()
```

首先，通过 set_freezable() 将该进程标记为“可冻结”（freezable），表明它在挂起电源事件期间可以被冻结。对此的讨论超出了本书的范围。

随后，我们进入一个无限循环，在 oom_reaper_wait 等待队列上等待，只有当它被通知且 oom_reaper_list 非空的条件得到满足时，才会继续执行。

如果条件满足，我们获取保护 oom_reaper_list 的 oom_reaper_lock，然后从列表顶部弹出一个元素，并检查以确保列表确实非空。

接着，我们将实际的回收工作委托给 oom_reap_task()，我们在清单 13-25 中对其进行考察。完成此操作后，我们再次循环并检查列表。

```text
608  static void oom_reap_task(struct task_struct *tsk)
609  {
610          int attempts = 0;
611          struct mm_struct *mm = tsk->signal->oom_mm;
612
613          /* Retry the mmap_read_trylock(mm) a few times */
614          while (attempts++ < MAX_OOM_REAP_RETRIES && !oom_reap_task_mm(tsk, mm)
)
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

内存不足（OOM）杀手 1211

<!-- page: 1227 -->

```text
635          /* Drop a reference taken by queue_oom_reaper */
636          put_task_struct(tsk);
637  }
Listing 13-25: mm/oom_kill.c: oom_reap_task()
```

我们尝试最多回收 MAX_OOM_REAP_RETRIES 次，如果失败则放弃，调用 oom_reap_task_mm()（参见清单 13-26）来执行此操作。无论成功与否，我们都会在进程的 struct mm_struct 中设置 MMF_OOM_SKIP 标志。

如前所述，这适用于未在 OOM_REAPER_DELAY（即 2 秒）内退出的进程，因此这通常是指处于无响应状态的进程。

每次我们尝试回收一个进程时，都会将该进程挂起 1/10 秒。回收器失败的原因通常是因为无法获取 struct mm_struct->mmap_lock 上的读锁（它尝试乐观地获取此锁，但不会等待），因此等待可能允许任何活跃的写者完成其工作。

这确保了回收不会停滞（我们限制了等待的时间量），并且我们不会在此锁上产生竞争，从而防止可能正在释放内存的进程继续执行。

如果我们成功回收了进程，或者进程已被标记为 MMF_OOM_SKIP，则我们完成。否则，我们将调试数据输出到内核环形缓冲区。

在任何情况下，我们都会清除回收列表中的下一个任务（即 struct task_struct->oom_reaper_list），我们之前已经将其放在 oom_reaper_list 的头部，并标记进程为 MMF_OOM_SKIP。

我们在清单 13-26 中考察 oom_reap_task_mm()，省略了跟踪钩子。

```text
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

```text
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
594          pr_info("oom_reaper: reaped process %d (%s), now anon-rss:%lukB, file-
rss:%lukB, shmem-rss:%lukB\n",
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
Listing 13-26: mm/oom_kill.c: oom_reap_task_mm()
```

oom_reap_task_mm() 函数是 __oom_reap_task_mm()（参见清单 13-27）的封装，通过 mmap_read_trylock() 乐观地尝试获取 struct mm_struct->mmap_lock 信号量上的读锁。如果失败，它退出并指示失败。

一旦我们获取了此锁，我们重复检查 MMF_OOM_SKIP，因为当进程退出时，exit_mmap() 可能会设置此标志（如清单 13-23 所示）。

我们在获取锁后重复此检查，因为 exit_mmap() 会获取 struct mm_struct->mmap_lock 信号量上的写锁，这意味着我们的读锁保证我们与此操作是串行化的。

### 这确保了当进程已经被剥离内存时，我们不会浪费时间尝试收割该进程。

如果不应跳过，则我们调用 __oom_reap_task_mm()。如果这表明成功，我们会输出收割的详细信息；无论哪种情况，我们都会释放 struct mm_struct->mmap_lock 上的读锁。

### 我们在清单 13-27 中检查 __oom_reap_task_mm()，省略了超出范围的 MMU 通知器逻辑。

```text
512  bool __oom_reap_task_mm(struct mm_struct *mm)
513  {
514          struct vm_area_struct *vma;
515          bool ret = true;
516
```

内存不足 (OOM) 杀手 1213

<!-- page: 1229 -->

```text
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
552                          unmap_page_range(&tlb, vma, range.start, range.end,
NULL);
...
554                          tlb_finish_mmu(&tlb);
555                    }
556           }
557
558          return ret;
559  }
Listing 13-27: mm/oom_kill.c: __oom_reap_task_mm()
```

该函数首先设置描述进程虚拟地址空间的 struct mm_struct 中的 MMF_UNSTABLE 标志。

该标志仅由辅助函数 check_stable_address_space() 检查，该函数指示应向进程发送 SIGBUS 信号，由故障代码 VM_FAULT_SIGBUS 指示（有关缺页异常机制的更多详细信息，请参阅第 6 章）。

这在 do_anonymous_page() 和 finish_fault() 期间的故障处理过程中使用，随后将指示 SIGBUS 而不是解决故障。

<!-- page: 1230 -->

设置此标志后，我们遍历进程地址空间中的每个 struct vm_area_struct (VMA) 对象（有关 VMA 的详细信息，请参阅第 4.4 节），跳过那些描述 hugetlb 大页映射（由 VMA 标志 VM_HUGETLB 指示）或映射内核未跟踪的内存（例如直接暴露硬件内存映射或内核映射的内存）的对象，后者由 VM_PFNMAP 指示。我们跳过这些对象，因为首先我们没有能力释放 hugetlb 内存，而在后一种情况下也无法释放内存。

在此之后，我们检查内存是否映射为匿名内存（通过 vma_is_anonymous() 检查）或不描述共享内存（例如 MAP_PRIVATE 映射），后者由 VM_SHARED 标志指示。

正如注释所示，我们只考虑这些情况，因为这是我们唯一有把握立即释放的情况。文件支持的内存始终具有来自页缓存的额外引用，因此必须通过内存回收进行处理，以确保任何脏数据被回写到磁盘，因此这不利于快速释放内存。

对于我们选择释放的每个 VMA，我们建立一个 struct mmu_gather 对象，以便聚合我们打算释放的内存范围，用于使快表 (TLB) 失效，快表是将虚拟地址映射到物理地址的缓存。

有关使 TLB 失效、解除映射和释放内存过程的详细解释，请参阅第 7.1 节。

我们使用 tlb_gather_mmu()（参见清单 7-54）设置 struct mmu_gather，通过 unmap_page_range()（参见清单 7-60）解除页范围映射并更新该对象中的 TLB 状态，然后在 tlb_finish_mmu()（参见清单 7-79）中完成操作。

完成后，我们将剥离所有容易获取的资源，进程现在将被视为已收割。由于此时已经发出了 SIGKILL，如果进程完全无响应，它将保持此状态；否则，它最终会被杀死。

内存不足 (OOM) 杀手 1215

<!-- page: 1231 -->

[原文提取异常，第1231页]
