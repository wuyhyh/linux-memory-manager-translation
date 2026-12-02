<!-- page: 954 -->

<!-- src: P0954-01..P0954-02; chapter number and split title combined from PDF -->
# 第 11 章 内存回收与内存压力

<!-- src: P0954-03 -->
当请求的内存超过当前在不动用内存储备的情况下所能提供的数量时，就会产生内存压力。内存回收是内核缓解内存压力的手段。这一点至关重要，因为 Linux 会大量利用页缓存来缓存文件数据，允许内存超量提交（让用户映射超过实际可用物理内存的内存），也采用按需分页（只在实际使用内存时才分配内存）。因此，内存压力可能随时出现。本章详细探讨内存回收机制。

<!-- src: P0954-04 -->
内存回收有两种形式：间接回收，发生在被请求分配内存的内存区的空闲内存降至低水位线以下时；直接回收，发生在内存区降至最低水位线以下时。

<!-- src: P0954-05a -->
关于节点、内存区及其水位线的详细信息，参见第 2 章第 2.4 节。简而言之，它们是 NUMA 概念：每个节点所包含的内存，在该节点内部具有大致相同的访问时间；内存区则描述连续的物理内存范围，

<!-- page: 955 -->

<!-- src: P0955-01b; continuation of P0954-05a in the PDF -->
之所以将其作为彼此独立的实体来维护，主要是为了顾及那些只能访问特定范围内内存的硬件设备。

<!-- src: P0955-02 -->
内存使用量、水位线与内存回收的执行情况之间的关系，已在第 2 章的图 2-12 中示出；为方便阅读，这里又将其绘于图 11-1。

<!-- src: P0955-03; original figure and labels preserved in PDF snapshot -->
![图 11-1 原书页图：内存区水位线](../images/page-0955-vector-snapshot.png)

<!-- src: P0955-04 -->
图 11-1：内存区水位线

<!-- src: P0955-05 -->
我们分别在第 11.4 节和第 11.3 节考察间接回收与直接回收，之后在第 11.5 节考察内核推进内存回收所共同使用的机制。

<!-- src: P0955-06 -->
正如第 2 章物理内存部分的第 2.8.1 节图 2-13 所示，无论内核通过何种方式发起内存页的物理分配，最终都会走向 `__alloc_pages()`（见清单 2-52 和图 2-14）。

<!-- src: P0955-07 -->
`__alloc_pages()` 首先尝试通过“快速路径”分配内存，即从符合条件、空闲内存达到或高于低水位线的内存区分配；这一过程既不需要间接回收，也不需要直接回收。如果对所有有效内存区的尝试都失败，就转入“慢速路径”，按需调用间接回收或直接回收。

<!-- src: P0955-08 -->
我们在第 11.1 节考察分配的“慢速路径”，因为它是内核整体内存回收过程的入口。

<!-- src: P0955-09 -->
随后，在第 11.2 节考察 LRU 机制。内核利用这一机制跟踪最近最少使用的内存，以决定回收哪些内存；它既用于页缓存占用的内存，也用于匿名内存。

<!-- src: P0955-10 -->
接下来，我们在第 11.4 节考察间接回收的实际运行过程，在第 11.3 节考察直接回收的实际运行过程。

<!-- src: P0955-11 -->
最后，我们考察页簇批次：页簇先存入固定大小的数组，每当一个页簇批次装满，就对其中的页簇进行批量处理。第 11.7 节讨论这一机制。

<!-- page: 956 -->

<!-- src: P0956-01 -->
## 11.1 物理分配慢速路径

<!-- src: P0956-02 -->
通过“快速路径”分配时，即在 `__alloc_pages()` 中从每 CPU 页（Per-CPU-Pages，见第 2.7.3 节）分配，或从水位线达到或高于 `WMARK_LOW` 级别的内存区分配，内核会尽量少做工作来提供内存。

<!-- src: P0956-03 -->
然而，如果所有可供分配的节点和内存区，其空闲页数都低于 `WMARK_LOW` 级别（还要计入储备及会调整这一判定的分配标志，具体由 `__zone_watermark_ok()` 确定，如清单 2-59 和第 2.8.2 节所示），就必须进入 `__alloc_pages_slowpath()` 的“慢速路径”。

<!-- src: P0956-04 -->
图 11-2 展示了这个函数的核心逻辑。

<!-- src: P0956-05a; figure begins on PDF page 956 and continues on 957 -->
![图 11-2 原书流程图上半部分](../images/page-0956-vector-snapshot.png)

<!-- page: 957 -->

<!-- src: P0957-01b; continuation of figure 11-2 -->
![图 11-2 原书流程图下半部分](../images/page-0957-vector-snapshot.png)

<!-- src: P0957-02 -->
图 11-2：`__alloc_pages_slowpath()` 核心逻辑

<!-- page: 958 -->

<!-- src: P0958-01 -->
下面我们从清单 11-1 开始详细考察代码。当 `__alloc_pages_slowpath()` 最初尝试分配内存失败时，会尝试重试，并可能调用 OOM 杀手。图 11-3 展示了这一逻辑。

<!-- src: P0958-02; original figures 11-3 and 11-4 and labels preserved in PDF snapshot -->
![图 11-3 与图 11-4 原书流程图](../images/page-0958-vector-snapshot.png)

<!-- src: P0958-03 -->
图 11-3：`__alloc_pages_slowpath()` 的重试／OOM 逻辑

<!-- src: P0958-04 -->
图 11-4 展示了找不到页时调用的逻辑。

<!-- src: P0958-05 -->
图 11-4：`__alloc_pages_slowpath()` 找不到页时的逻辑

<!-- page: 959 -->

<!-- src: P0959-01 -->
如果执行到了慢速路径分配函数 `__alloc_pages_slowpath()`，就需要进行内存回收，无论是间接回收还是直接回收。

<!-- src: P0959-02 -->
我们从清单 11-1 开始考察 `__alloc_pages_slowpath()`（省略了一些不在本书讨论范围内的内存紧缩逻辑，但保留一般调用以作说明；还省略了范围外的 CMA 逻辑和大部分范围外的 CPU 集逻辑）。

<!-- src: P0959-03 -->
```c
5014 static inline struct page *
5015 __alloc_pages_slowpath(gfp_t gfp_mask, unsigned int order,
5016                                                  struct alloc_context *ac)
5017 {
5018          bool can_direct_reclaim = gfp_mask & __GFP_DIRECT_RECLAIM;
5019          const bool costly_order = order > PAGE_ALLOC_COSTLY_ORDER;
5020          struct page *page = NULL;
5021          unsigned int alloc_flags;
5022          unsigned long did_some_progress;
5023          enum compact_priority compact_priority;
5024          enum compact_result compact_result;
5025          int compaction_retries;
5026          int no_progress_loops;
5027          unsigned int cpuset_mems_cookie;
5028          unsigned int zonelist_iter_cookie;
5029          int reserve_flags;
5030
5031          /*
5032           * We also sanity check to catch abuse of atomic reserves being used by
5033           * callers that are not in atomic context.
5034           */
5035          if (WARN_ON_ONCE((gfp_mask & (__GFP_ATOMIC|__GFP_DIRECT_RECLAIM)) ==
5036                                  (__GFP_ATOMIC|__GFP_DIRECT_RECLAIM)))
5037                  gfp_mask &= ~__GFP_ATOMIC;
```

<!-- src: P0959-04 -->
清单 11-1：`mm/page_alloc.c`：`__alloc_pages_slowpath()` 前置部分

<!-- src: P0959-05 -->
我们在 `can_direct_reclaim` 中记录是否能够执行直接回收。这取决于调用者是否指定 `__GFP_DIRECT_RECLAIM`（GFP 标志的整体详细说明见第 2.6 节）。

<!-- src: P0959-06 -->
我们还在 `costly_order` 中记录分配大小是否超过了“代价高昂”的界限。这由 `PAGE_ALLOC_COSTLY_ORDER` 的值决定（硬编码为阶数 3）；超过这一阶数的分配，在内存回收期间的常规内存压力下，被认为不大可能自然合并得到。

<!-- src: P0959-07 -->
我们执行一项健全性检查，确保请求原子分配时没有同时指定直接回收。原子分配发生在不允许睡眠的上下文，例如中断上下文；直接回收则必然意味着非原子上下文（例如，它会在实时内核中触发自愿上下文切换）。

<!-- page: 960 -->

<!-- src: P0960-01 -->
遇到这种情况时，内核会发出警告，但仍允许在清除原子分配标志后继续分配，因为它假定调用者可能试图滥用为原子分配保留的内存。

<!-- src: P0960-02 -->
执行完这部分初始逻辑后，如果需要，我们就进行间接回收。清单 11-2 展示了这一情况。

<!-- src: P0960-03 -->
```c
5039 restart:
5040          compaction_retries = 0;
5041          no_progress_loops = 0;
5042          compact_priority = DEF_COMPACT_PRIORITY;
...
5046          /*
5047           * The fast path uses conservative alloc_flags to succeed only until
5048           * kswapd needs to be woken up, and to avoid the cost of setting up
5049           * alloc_flags precisely. So we do that now.
5050           */
5051          alloc_flags = gfp_to_alloc_flags(gfp_mask);
5052
5053          /*
5054           * We need to recalculate the starting point for the zonelist iterator
5055           * because we might have used different nodemask in the fast path, or
5056           * there was a cpuset modification and we are retrying - otherwise we
5057           * could end up iterating over non-eligible zones endlessly.
5058           */
5059          ac->preferred_zoneref = first_zones_zonelist(ac->zonelist,
5060                                          ac->highest_zoneidx, ac->nodemask);
5061          if (!ac->preferred_zoneref->zone)
5062                  goto nopage;
...
5077          if (alloc_flags & ALLOC_KSWAPD)
5078                  wake_all_kswapds(order, gfp_mask, ac);
5079
5080          /*
5081           * The adjusted alloc_flags might result in immediate success, so try
5082           * that first
5083           */
5084          page = get_page_from_freelist(gfp_mask, order, alloc_flags, ac);
5085          if (page)
5086                  goto got_pg;
```

<!-- src: P0960-04 -->
清单 11-2：`mm/page_alloc.c`：`__alloc_pages_slowpath()` 间接回收

<!-- src: P0960-05 -->
首先，我们通过 `gfp_to_alloc_flags()` 确定这次分配应使用的正确分配标志。此前设置的是一些保守值，最值得注意的是 `ALLOC_WMARK_LOW`，表示分配必须在低水位线或其上进行。这次则改为设置 `ALLOC_WMARK_MIN`，并在 `gfp_to_alloc_flags()` 中推导其余标志，如清单 11-3 所示（为简洁起见，省略构建期断言，以及范围外的 CMA 和 CPU 集逻辑）。

<!-- page: 961 -->

<!-- src: P0961-01 -->
```c
415  static inline unsigned int
416  gfp_to_alloc_flags(gfp_t gfp_mask)
417  {
418          unsigned int alloc_flags = ALLOC_WMARK_MIN | ALLOC_CPUSET;
...
428          /*
429           * The caller may dip into page reserves a bit more if the caller
430           * cannot run direct reclaim, or if the caller has realtime scheduling
431           * policy or is asking for __GFP_HIGH memory.  GFP_ATOMIC requests will
432           * set both ALLOC_HARDER (__GFP_ATOMIC) and ALLOC_HIGH (__GFP_HIGH).
433           */
434          alloc_flags |= (__force int)
435                  (gfp_mask & (__GFP_HIGH | __GFP_KSWAPD_RECLAIM));
436
437          if (gfp_mask & __GFP_ATOMIC) {
438                  /*
439                   * Not worth trying to allocate harder for __GFP_NOMEMALLOC even
440                   * if it can't schedule.
441                   */
442                  if (!(gfp_mask & __GFP_NOMEMALLOC))
443                          alloc_flags |= ALLOC_HARDER;
...
449          } else if (unlikely(rt_task(current)) && in_task())
450                  alloc_flags |= ALLOC_HARDER;
...
454          return alloc_flags;
455  }
```

<!-- src: P0961-02 -->
清单 11-3：`mm/page_alloc.c`：`gfp_to_alloc_flags()`

<!-- src: P0961-03 -->
这会设置 `ALLOC_WMARK_MIN` 标志，表示发生分配的内存区应处于或高于最低水位线，即 `WMARK_MIN`。它还会设置 `ALLOC_CPUSET`，但这不在本书讨论范围内。

<!-- src: P0961-04 -->
我们根据分配标志确定是否允许动用更多储备。首先，如果设置了 `__GFP_HIGH`，就设置 `ALLOC_HIGH`（这两个值保持一致），后者专门用于 32 位架构。

<!-- src: P0961-05 -->
其次，更重要的是，如果设置了 `__GFP_KSWAPD_RECLAIM`，也会设置 `ALLOC_KSWAPD`，表示可以进行间接回收。

<!-- src: P0961-06 -->
如果指定 `__GFP_ATOMIC` 标志，表示此次分配是原子分配，而且没有明确禁止使用紧急储备（即未设置 `__GFP_NOMEMALLOC`），那么默认通过设置 `ALLOC_HARDER` 标志来动用这些储备。

<!-- src: P0961-07a -->
最后，如果当前线程（由 `current` 宏表示）经 `rt_task()` 检查属于实时任务，且经 `in_task()` 检查处于任务上下文，

<!-- page: 962 -->

<!-- src: P0962-01b -->
也就是说它没有在处理不可屏蔽中断（NMI）、硬中断或软中断，那么这就需要使用紧急储备，因此同样会设置 `ALLOC_HARDER`。

<!-- src: P0962-02 -->
回到调用该函数的 `__alloc_pages_slowpath()` 代码（见清单 11-4），我们使用辅助函数 `first_zones_zonelist()` 重新确定首选内存区，以防它已经改变；如果找不到，则跳转到找不到页时的处理逻辑（见清单 11-9。关于内存区列表的更多信息，见第 2.4 节）。

<!-- src: P0962-03 -->
重要的是，接下来我们检查此时很可能已经设置的 `ALLOC_KSWAPD` 标志；如果它已设置，就通过 `wake_all_kswapds()` 为该节点上的所有内存区启动间接回收。我们将在清单 11-24 和第 11.4 节考察这一函数。

<!-- src: P0962-04 -->
调整这些标志后，内存区的内存可以一直使用到最低水位线，因此现在分配页很可能成功。我们通过 `get_page_from_freelist()` 再次尝试分配（见第 2 章第 2.8.2 节清单 2-55）；如果成功，就返回取得的页。

<!-- src: P0962-05 -->
如果仍然失败，说明内存压力已经很大：即使在最低水位线级别也无法满足请求，因此现在必须直接回收内存才能为请求提供服务。清单 11-4 展示了直接回收逻辑。

<!-- src: P0962-06a -->
```c
5039          /*
5040           * For costly allocations, try direct compaction first, as it's likely
5041           * that we have enough base pages and don't need to reclaim. For non-
5042           * movable high-order allocations, do that as well, as compaction will
5043           * try prevent permanent fragmentation by migrating from blocks of the
5044           * same migratetype.
5045           * Don't try this for allocations that are allowed to ignore
5046           * watermarks, as the ALLOC_NO_WATERMARKS attempt didn't yet happen.
5047           */
5048          if (can_direct_reclaim &&
5049                          (costly_order ||
5050                             (order > 0 && ac->migratetype != MIGRATE_MOVABLE))
5051                          && !gfp_pfmemalloc_allowed(gfp_mask)) {
5052                  page = __alloc_pages_direct_compact(gfp_mask, order,
5053                                                  alloc_flags, ac,
5054                                                  INIT_COMPACT_PRIORITY,
5055                                                       &compact_result);
5056                  if (page)
5057                          goto got_pg;
...
5141          }
5142
5143 retry:
5144          /* Ensure kswapd doesn't accidentally go to sleep as long as we loop */
5145          if (alloc_flags & ALLOC_KSWAPD)
5146                  wake_all_kswapds(order, gfp_mask, ac);
```

<!-- page: 963 -->

<!-- src: P0963-01b -->
```c
5148          reserve_flags = __gfp_pfmemalloc_flags(gfp_mask);
5149          if (reserve_flags)
5150                  alloc_flags = gfp_to_alloc_flags_cma(gfp_mask, reserve_flags);
...
5152          /*
5153           * Reset the nodemask and zonelist iterators if memory policies can be
5154           * ignored. These allocations are high priority and system rather than
5155           * user oriented.
5156           */
5157          if (!(alloc_flags & ALLOC_CPUSET) || reserve_flags) {
5158                  ac->nodemask = NULL;
5159                  ac->preferred_zoneref = first_zones_zonelist(ac->zonelist,
5160                                          ac->highest_zoneidx, ac->nodemask);
5161          }
5162
5163          /* Attempt with potentially adjusted zonelist and alloc_flags */
5164          page = get_page_from_freelist(gfp_mask, order, alloc_flags, ac);
5165          if (page)
5166                  goto got_pg;
5167
5168          /* Caller is not willing to reclaim, we can't balance anything */
5169          if (!can_direct_reclaim)
5170                  goto nopage;
5171
5172          /* Avoid recursion of direct reclaim */
5173          if (current->flags & PF_MEMALLOC)
5174                  goto nopage;
5175
5176          /* Try direct reclaim and then allocating */
5177          page = __alloc_pages_direct_reclaim(gfp_mask, order, alloc_flags, ac,
5178                                                                &did_some_progress);
5179          if (page)
5180                  goto got_pg;
5181
5182          /* Try direct compaction and then allocating */
5183          page = __alloc_pages_direct_compact(gfp_mask, order, alloc_flags, ac,
5184                                          compact_priority, &compact_result);
5185          if (page)
5186                  goto got_pg;
```

<!-- src: P0963-02 -->
清单 11-4：`mm/page_alloc.c`：`__alloc_pages_slowpath()` 直接回收

<!-- src: P0963-03a -->
虽然内存紧缩不在本书讨论范围内，我们仍会指出慢速路径分配过程中可能进行内存紧缩的各处。这里首先尝试直接内存紧缩，即一种会阻塞的内存紧缩形式，但仅当通常允许直接回收，并且分配阶数已达到“代价高昂”的范围，或者所分配的是高阶且不可移动的内存时才这样做

<!-- page: 964 -->

<!-- src: P0964-01b -->
（这可能是在本可合并的内存变得不可移动之前，最后一次移动它的机会）。

<!-- src: P0964-02 -->
在这些情况下，我们调用 `__alloc_pages_direct_compact()`，其细节不在本书讨论范围内。如果直接内存紧缩之后分配成功，就返回该页。

<!-- src: P0964-03 -->
**注意** 内存紧缩是内核迁移可移动页簇，使伙伴块能够合并为高阶页簇的过程。通过这一过程，内核可以避免高阶碎片化导致无法分配内存。

<!-- src: P0964-04 -->
接下来，如果指定了 `ALLOC_KSWAPD`，就通过 `wake_all_kswapds()` 再次唤醒该节点所有内存区的 `kswapd`，确保我们仍在尝试分配期间，间接回收不会进入睡眠。

<!-- src: P0964-05 -->
然后，在调用直接回收本身之前，我们进行一些准备工作。首先，调用 `__gfp_pfmemalloc_flags()` 检查能否使用内存储备。清单 11-5 展示了该函数。

<!-- src: P0964-06 -->
注意，我们通过 `gfp_to_alloc_flags_cma()` 将 `alloc_flags` 设为该函数的结果。CMA 不在本书讨论范围内，但无论是否启用 CMA，它都会返回 `reserve_flags` 参数。

<!-- src: P0964-07 -->
```c
4872 /*
4873  * Distinguish requests which really need access to full memory
4874  * reserves from oom victims which can live with a portion of it
4875  */
4876 static inline int __gfp_pfmemalloc_flags(gfp_t gfp_mask)
4877 {
4878          if (unlikely(gfp_mask & __GFP_NOMEMALLOC))
4879                  return 0;
4880          if (gfp_mask & __GFP_MEMALLOC)
4881                  return ALLOC_NO_WATERMARKS;
4882          if (in_serving_softirq() && (current->flags & PF_MEMALLOC))
4883                  return ALLOC_NO_WATERMARKS;
4884          if (!in_interrupt()) {
4885                  if (current->flags & PF_MEMALLOC)
4886                          return ALLOC_NO_WATERMARKS;
4887                  else if (oom_reserves_allowed(current))
4888                          return ALLOC_OOM;
4889          }
4890
4891          return 0;
4892 }
```

<!-- src: P0964-08 -->
清单 11-5：`mm/page_alloc.c`：`__gfp_pfmemalloc_flags()`

<!-- src: P0964-09a -->
这决定了在什么条件下能够使用紧急内存储备。概括地说，`__GFP_MEMALLOC`（也可以通过在 `struct task_struct->flags` 中设置 `PF_MEMALLOC` 标志，为整个线程指定这一权限）

<!-- page: 965 -->

<!-- src: P0965-01b -->
意味着可以完全忽略水位线，并使用内存区中的全部内存（以 `ALLOC_NO_WATERMARKS` 表示）。

<!-- src: P0965-02 -->
**注意** 线程专属的分配标志通常通过 `xxx_save()` 和 `xxx_restore()` 辅助函数启用和禁用。例如，可分别通过 `memalloc_noreclaim_save()` 和 `memalloc_noreclaim_restore()` 设置或清除 `PF_MEMALLOC`。

<!-- src: P0965-03 -->
在非中断上下文中，使用 `oom_reserves_allowed()` 判断当前线程是否为内存不足（OOM）杀手的受害者。如果是，就允许使用额外的储备，因为我们知道该进程很快会被释放，届时无论如何都会释放它占用的全部内存（以 `ALLOC_OOM` 标志表示）。

<!-- src: P0965-04 -->
如果设置了 `__GFP_NOMEMALLOC`，则完全禁止使用这些储备。

<!-- src: P0965-05 -->
回到清单 11-4，如果可以使用储备，我们就取消节点掩码限制，并通过 `first_zones_zonelist()` 重新确定首先尝试分配的首选内存区。

<!-- src: P0965-06 -->
随后，无论如何都再次通过 `get_page_from_freelist()` 尝试分配新页，以查看标志变化或间接回收是否已使分配能够成功（见第 2 章第 2.8.2 节清单 2-55）。如果成功，就返回页簇。此时，我们已准备好尝试直接回收。如果没有设置 `can_direct_reclaim`，即调用者未指定 `__GFP_DIRECT_RECLAIM`，就进入找不到页时的处理逻辑（见清单 11-9）。同样，如果设置了 `PF_MEMALLOC`，表示不应继续回收（而应使用紧急储备），也进入找不到页时的处理逻辑。

<!-- src: P0965-07 -->
这一点很重要，因为直接回收逻辑本身会设置该标志，而我们要避免回收一再递归调用自身。

<!-- src: P0965-08 -->
最后，我们通过 `__alloc_pages_direct_reclaim()` 真正执行直接回收，将在清单 11-17 和第 11.3 节考察。如果成功，就返回页簇。

<!-- src: P0965-09 -->
如果失败，最后再通过 `__alloc_pages_direct_compact()` 尝试直接内存紧缩；若成功，同样返回得到的页簇。

<!-- src: P0965-10 -->
直接回收的尝试用尽后，我们必须判断重试是否有意义。清单 11-6 展示了这一判断。

<!-- src: P0965-11a -->
```c
5188          /* Do not loop if specifically requested */
5189          if (gfp_mask & __GFP_NORETRY)
5190                  goto nopage;
5191
5192          /*
5193           * Do not retry costly high order allocations unless they are
5194           * __GFP_RETRY_MAYFAIL
5195           */
5196          if (costly_order && !(gfp_mask & __GFP_RETRY_MAYFAIL))
5197                  goto nopage;
```

<!-- page: 966 -->

<!-- src: P0966-01b -->
```c
5198
5199          if (should_reclaim_retry(gfp_mask, order, ac, alloc_flags,
5200                                   did_some_progress > 0, &no_progress_loops))
5201                  goto retry;
5202
5203          /*
5204           * It doesn't make any sense to retry for the compaction if the order-0
5205           * reclaim is not able to make any progress because the current
5206           * implementation of the compaction depends on the sufficient amount
5207           * of free memory (see __compaction_suitable)
5208           */
5209          if (did_some_progress > 0 &&
5210                          should_compact_retry(ac, order, alloc_flags,
5211                                  compact_result, &compact_priority,
5212                                     &compaction_retries))
5213                  goto retry;
```

<!-- src: P0966-02 -->
清单 11-6：`mm/page_alloc.c`：`__alloc_pages_slowpath()` 重试逻辑

<!-- src: P0966-03 -->
这段逻辑的目的，是评估重试是否有意义，并在有意义时进行重试。首先，如果指定了 `__GFP_NORETRY` 标志，它明确提示不应尝试重试，因此我们立即转入找不到页时的处理逻辑（见清单 11-9）。

<!-- src: P0966-04 -->
按定义，代价高昂的分配在直接回收未能立即提供空闲页簇时，不大可能成功。因此，除非调用者通过 `__GFP_RETRY_MAYFAIL` 标志明确要求这种行为，我们在这种情况下也不会继续重试。

<!-- src: P0966-05 -->
最后，我们将决定交给辅助函数 `should_reclaim_retry()`，见清单 11-7。注意，我们传入的参数之一是 `did_some_progress`，这个字段由 `__alloc_pages_direct_reclaim()` 设置（见第 11.3 节清单 11-17）。

<!-- src: P0966-06 -->
它表示直接回收过程中是否取得了向前进展；如果有，重试回收操作可能有用。因此，这也是 `should_reclaim_retry()` 判断条件的一部分。

<!-- src: P0966-07 -->
在考察 `should_reclaim_retry()` 之前，先看清楚调用结果：如果它返回成功，就跳转至 `retry` 标号（清单 11-4）；如果返回失败，但直接回收曾取得向前进展，我们就通过 `should_compact_retry()` 对重试内存紧缩应用同类逻辑。

<!-- src: P0966-08 -->
内存紧缩不在本书讨论范围内，因此不会详细考察它，只需注意它也参与了这里的逻辑。

<!-- src: P0966-09 -->
因此，这里只剩 `should_reclaim_retry()` 需要详细考察，如清单 11-7 所示（省略跟踪钩子和部分工作队列拥塞逻辑）。

<!-- src: P0966-10a -->
```c
4899 /*
4900  * Checks whether it makes sense to retry the reclaim to make a forward progress
4901  * for the given allocation request.
```

<!-- page: 967 -->

<!-- src: P0967-01b -->
```c
4902  *
4903  * We give up when we either have tried MAX_RECLAIM_RETRIES in a row
4904  * without success, or when we couldn't even meet the watermark if we
4905  * reclaimed all remaining pages on the LRU lists.
4906  *
4907  * Returns true if a retry is viable or false to enter the oom path.
4908  */
4909 static inline bool
4910 should_reclaim_retry(gfp_t gfp_mask, unsigned order,
4911                       struct alloc_context *ac, int alloc_flags,
4912                       bool did_some_progress, int *no_progress_loops)
4913 {
4914          struct zone *zone;
4915          struct zoneref *z;
4916          bool ret = false;
4917
4918          /*
4919           * Costly allocations might have made a progress but this doesn't mean
4920           * their order will become available due to high fragmentation so
4921           * always increment the no progress counter for them
4922           */
4923          if (did_some_progress && order <= PAGE_ALLOC_COSTLY_ORDER)
4924                  *no_progress_loops = 0;
4925          else
4926                  (*no_progress_loops)++;
4927
4928          /*
4929           * Make sure we converge to OOM if we cannot make any progress
4930           * several times in the row.
4931           */
4932          if (*no_progress_loops > MAX_RECLAIM_RETRIES) {
4933                  /* Before OOM, exhaust highatomic_reserve */
4934                  return unreserve_highatomic_pageblock(ac, true);
4935          }
4936
4937          /*
4938           * Keep reclaiming pages while there is a chance this will lead
4939           * somewhere. If none of the target zones can satisfy our allocation
4940           * request even if all reclaimable pages are considered then we are
4941           * screwed and have to go OOM.
4942           */
4943          for_each_zone_zonelist_nodemask(zone, z, ac->zonelist,
4944                                  ac->highest_zoneidx, ac->nodemask) {
4945                  unsigned long available;
4946                  unsigned long reclaimable;
4947                  unsigned long min_wmark = min_wmark_pages(zone);
4948                  bool wmark;
```

<!-- page: 968 -->

<!-- src: P0968-01c -->
```c
4949
4950                  available = reclaimable = zone_reclaimable_pages(zone);
4951                  available += zone_page_state_snapshot(zone, NR_FREE_PAGES);
4952
4953                  /*
4954                   * Would the allocation succeed if we reclaimed all
4955                   * reclaimable pages?
4956                   */
4957                  wmark = __zone_watermark_ok(zone, order, min_wmark,
4958                                  ac->highest_zoneidx, alloc_flags, available);
...
4961                  if (wmark) {
4962                          ret = true;
4963                          break;
4964                  }
4965          }
...
4978          return ret;
4979 }
```

<!-- src: P0968-02 -->
清单 11-7：`mm/page_alloc.c`：`should_reclaim_retry()`

<!-- src: P0968-03 -->
传给该函数的是指向 `__alloc_pages_slowpath()` 中 `no_progress_loops` 计数器的指针。此计数器记录重试逻辑连续多少轮未取得进展，使我们最终能够在合理时放弃重试。

<!-- src: P0968-04 -->
首先，只有在取得了一定进展、且此次分配不是代价高昂的阶数时，我们才重置计数器。即使取得了某种进展，也不能保证代价高昂的分配成功，所以在这种情况下我们不认为已有进展。其他情况下，则递增 `no_progress_loops`。

<!-- src: P0968-05 -->
随后检查计数是否超过 `MAX_RECLAIM_RETRIES`（硬编码为允许连续 16 轮无进展）。如果超过，就通过 `unreserve_highatomic_pageblock()` 查看能否使用为高阶原子分配保留的内存。

<!-- src: P0968-06 -->
这部分储备原本供高阶原子分配使用；“原子”意味着线程不能为分配而睡眠，因此无法执行更复杂的回收形式。不过这里允许使用该储备，以避免启动内存不足杀手。

<!-- src: P0968-07 -->
接下来，我们手动遍历每个可能执行分配的内存区，计算其中有多少页簇可以回收（由 `zone_reclaimable_pages()` 确定），据此判断：如果确实回收了所有这些页簇，在最低水位线级别重试分配是否有成功的可能。

<!-- src: P0968-08 -->
如果完全无法回收，就放弃重试；否则，最多允许连续 `MAX_RECLAIM_RETRIES` 轮没有进展的重试。

<!-- src: P0968-09 -->
这样就构成了一套合理机制：即使在极端内存压力下，也尽最大努力满足请求，只有在确有必要时才诉诸内存不足杀手。

<!-- page: 969 -->

<!-- src: P0969-01 -->
最后，如果重试不可行，就需要考虑内存不足的情况，见清单 11-8。

<!-- src: P0969-02 -->
```c
5224          /* Reclaim has failed us, start killing things */
5225          page = __alloc_pages_may_oom(gfp_mask, order, ac, &did_some_progress);
5226          if (page)
5227                  goto got_pg;
5228
5229          /* Avoid allocations with no watermarks from looping endlessly */
5230          if (tsk_is_oom_victim(current) &&
5231              (alloc_flags & ALLOC_OOM ||
5232               (gfp_mask & __GFP_NOMEMALLOC)))
5233                  goto nopage;
5234
5235          /* Retry as long as the OOM killer is making progress */
5236          if (did_some_progress) {
5237                  no_progress_loops = 0;
5238                  goto retry;
5239          }
```

<!-- src: P0969-03 -->
清单 11-8：`mm/page_alloc.c`：`__alloc_pages_slowpath()` OOM

<!-- src: P0969-04 -->
此时，我们通过 `__alloc_pages_may_oom()` 执行实际分配；第 13 章第 13.4.1 节及清单 13-2 将考察这一函数。如果因此立即有页簇可供满足分配，就返回它。否则，检查一个边缘情况：当前运行线程是否为 OOM 受害者（通过 `tsk_is_oom_victim()` 检查），并且是否已动用所有可用储备（由 `ALLOC_OOM` 标志表示），或者是否因设置了 `__GFP_NOMEMALLOC` 而完全无法使用紧急储备。如果是，我们面临一种风险：线程即将被杀死，却仍在循环。因此，此时直接转入找不到页时的处理逻辑。

<!-- src: P0969-05 -->
否则，如果 OOM 杀手取得了一些进展，就重置 `no_progress_loops` 计数器并重试。

<!-- src: P0969-06 -->
如果没有进展，或者触发了这段逻辑中众多跳转至找不到页时的处理逻辑的其他分支之一，就必须处理分配失败；见清单 11-9。

<!-- src: P0969-07a -->
```c
5039 nopage:
5040          /*
5041           * Deal with possible cpuset update races or zonelist updates to avoid
5042           * a unnecessary OOM kill.
5043           */
5044          if (check_retry_cpuset(cpuset_mems_cookie, ac) ||
5045              check_retry_zonelist(zonelist_iter_cookie))
5046                  goto restart;
5047
5048          /*
5049           * Make sure that __GFP_NOFAIL request doesn't leak out and make sure
```

<!-- page: 970 -->

<!-- src: P0970-01b -->
```c
5050           * we always retry
5051           */
5052          if (gfp_mask & __GFP_NOFAIL) {
5053                  /*
5054                   * All existing users of the __GFP_NOFAIL are blockable, so warn
5055                   * of any new users that actually require GFP_NOWAIT
5056                   */
5057                  if (WARN_ON_ONCE_GFP(!can_direct_reclaim, gfp_mask))
5058                          goto fail;
...
5075                  /*
5076                   * Help non-failing allocations by giving them access to memory
5077                   * reserves but do not use ALLOC_NO_WATERMARKS because this
5078                   * could deplete whole memory reserves which would just make
5079                   * the situation worse
5080                   */
5081                  page = __alloc_pages_cpuset_fallback(gfp_mask, order, ALLOC_HARDER, ac);
5082                  if (page)
5083                          goto got_pg;
...
5086                  goto retry;
5087          }
5088 fail:
5089          warn_alloc(gfp_mask, ac->nodemask,
5090                          "page allocation failure: order:%u", order);
5091 got_pg:
5092          return page;
5093 }
```

<!-- src: P0970-02 -->
清单 11-9：`mm/page_alloc.c`：`__alloc_pages_slowpath()` 分配失败

<!-- src: P0970-03 -->
设置 `__GFP_NOFAIL` 标志时会执行上述所有检查：在这种情况下，分配根本不允许失败，因此无论如何都必须不断重试。否则，我们直接让请求失败，并通过 `warn_alloc()` 向内核环形缓冲区写入警告（前提是没有设置 `__GFP_NOWARN` 标志）。

<!-- src: P0970-04 -->
另外，还要检查设置了 `__GFP_NOFAIL` 却未设置 `__GFP_DIRECT_RECLAIM` 的边缘情况；此时假定 `__GFP_NOFAIL` 是误设的，并中止分配。

<!-- src: P0970-05 -->
之后调用 `__alloc_pages_cpuset_fallback()` 作最后一次分配尝试，并设置 `ALLOC_HARDER`，以动用更多紧急内存储备。

<!-- src: P0970-06 -->
如果成功，就返回得到的页簇；否则，直接无条件重试。

<!-- page: 971 -->

<!-- src: P0971-01 -->
## 11.2 LRU 向量

<!-- src: P0971-02 -->
为了尽可能高效地利用系统中安装的内存，内核会尽量多用内存来缓存磁盘数据（确切细节见页缓存一章）。

<!-- src: P0971-03 -->
内核虽然积极地把文件缓存到内存中，但在产生内存压力时，也必须积极地再次释放它们；这个过程称为内存回收。内存压力即内存区达到低水位线或最低水位线的情况（更多信息见物理内存一章）。为此，我们需要为页簇确定优先次序，以确保保留有用的页簇，清除不那么有用的页簇。

<!-- src: P0971-04 -->
内核力求实现最近最少使用（Least Recently Used，LRU）缓存替换策略。从概念上讲，它如名称所示：始终逐出最近最少使用的页簇。理想化的形式如下：

<!-- src: P0971-05; original figure and labels preserved in PDF snapshot -->
![图 11-5 原书图：理想化的 LRU](../images/page-0971-vector-snapshot.png)

<!-- src: P0971-06 -->
图 11-5：理想化的 LRU

<!-- src: P0971-07 -->
之所以说“力求”，是因为遗憾的是，这种做法并不切实可行：若要捕获对每一个页簇的每一次访问，以便在 LRU 链表中移动它，就会带来显著的延迟。因此，内核实现了对这种方法的近似。

<!-- src: P0971-08a -->
内核并不在每次访问时移动 LRU 中的页簇，而是在每次考虑回收时，实质上采样检查该页簇自上次以来是否被访问。这之所以可行，是因为每个基本页被访问时，硬件都会设置页表标志

<!-- page: 972 -->

<!-- src: P0972-01b -->
`_PAGE_ACCESSED`。它也称为“年轻”（young）标志，即 `pte_young()` 所测试的标志。

<!-- src: P0972-02 -->
上述做法特指 x86-64；确定页访问情况的具体方法因架构而异。在 x86-64 上，最终由 `ptep_test_and_clear_young()` 完成这一操作，而该函数依次由 `ptep_clear_flush_young()` 和 `ptep_clear_flush_young_notify()` 调用。

<!-- src: P0972-03 -->
这个标志具有“粘性”：硬件设置它之后，它会一直保持，直到内核清除。因此，在进行回收时，可以检查它以判断页簇自上次检查以来是否活跃，并将它清除以供下次检查使用。这通过 `folio_referenced()` 完成；该函数从页簇出发，沿反向映射遍历映射该页簇的每个 PTE。

<!-- src: P0972-04 -->
如果只维护一条 LRU 链表，就会遇到一个大问题：我们不会在每次访问时于 LRU 中移动页簇，因此链表尾端碰巧出现的页簇（也就是可能被回收的页簇），既可能经常被访问，也可能很少被访问；不检查就无从得知。结果可能耗费大量时间检查那些根本无法回收的页簇，显著拖慢处理速度。

<!-- src: P0972-05 -->
解决办法很简单：分别维护活跃和非活跃 LRU 链表。只尝试从非活跃链表中回收，并把其中发现最近使用过的页簇“提升”到活跃链表，就能显著提高真正回收内存的可能性。

<!-- src: P0972-06 -->
此外，我们可以自行选择何时扫描活跃链表，以判断哪些页簇应降级到非活跃链表：在严重内存压力下，可以集中处理非活跃链表，几乎肯定能释放内存；其他时候，也可以检查活跃链表，以确保两条链表保持适当平衡。

<!-- src: P0972-07 -->
对于文件后备页簇和匿名页簇，“逐出”的含义截然不同：前者如果是干净的（即没有尚待写回磁盘的变更），只需从页缓存中丢弃（如再次需要，可重新读取）；匿名页则需要换出，代价高得多。

<!-- src: P0972-08 -->
因此，分别维护文件后备页簇和匿名页簇的 LRU 是合理的：这样可以精确控制各自的逐出处理方式，也可以分别将相应操作批量执行。

<!-- src: P0972-09 -->
最后，完全不能逐出的页（通常是经 `mlock()` 锁定的内存）不在上述任何链表中维护。这样看起来总共有五条 LRU 链表；不过要注意，实际上不可逐出页并不会被放入任何链表。

<!-- src: P0972-10 -->
我们将在第 11.5 节详细考察底层机制。LRU 链表保存在按 memcg（即内存 cgroup，不过 cgroup 不在本书讨论范围内）、按节点划分的 `struct lruvec` 数据结构中。图 11-6 展示了这种结构。

<!-- page: 973 -->

<!-- src: P0973-01; original figure and labels preserved in PDF snapshot -->
![图 11-6 原书图：LRU 链表](../images/page-0973-vector-snapshot.png)

<!-- src: P0973-02 -->
图 11-6：LRU 链表

<!-- src: P0973-03 -->
这里还需要进一步解释：每当页簇到达非活跃链表的末端附近（并成为正在考虑回收的一批页簇之一）时，我们会检查其底层任一 PTE 的页表访问位是否已设置。要让页簇“激活”，设置该位是必要条件，却并不充分。

<!-- src: P0973-04 -->
清单 11-10 给出了执行这项检查的 `folio_check_references()` 函数的简化版本（完整函数将在清单 11-70 和第 11.5.10 节考察）。

<!-- src: P0973-05a -->
```c
1433 static enum page_references folio_check_references(struct folio *folio,
1434                                                    struct scan_control *sc)
1435 {
1436          int referenced_ptes, referenced_folio;
```

<!-- page: 974 -->

<!-- src: P0974-01b -->
```c
1437          unsigned long vm_flags;
1438
1439          referenced_ptes = folio_referenced(folio, 1, sc->target_mem_cgroup,
1440                                                  &vm_flags);
1441          referenced_folio = folio_test_clear_referenced(folio);
...
1454          if (referenced_ptes) {
1455                  /*
1456                   * All mapped folios start out with page table
1457                   * references from the instantiating fault, so we need
1458                   * to look twice if a mapped file/anon folio is used more
1459                   * than once.
1460                   *
1461                   * Mark it and spare it for another trip around the
1462                   * inactive list. Another page table reference will
1463                   * lead to its activation.
1464                   *
1465                   * Note: the mark is set for activated folios as well
1466                   * so that recently deactivated but used folios are
1467                   * quickly recovered.
1468                   */
1469                  folio_set_referenced(folio);
1470
1471                  if (referenced_folio || referenced_ptes > 1)
1472                          return PAGEREF_ACTIVATE;
...
1480                  return PAGEREF_KEEP;
1481          }
...
1487          return PAGEREF_RECLAIM;
1488 }
```

<!-- src: P0974-02 -->
清单 11-10：`mm/vmscan.c`：简化的 `folio_check_references()`

<!-- src: P0974-03 -->
**注意** 这里省略了一些边缘情况。我们将在第 11.5 节完整考察该函数。

<!-- src: P0974-04 -->
这说明仅针对非活跃 LRU 链表所做的额外“已引用”检查。通过 `shrink_page_list()` 回收该链表时，检查结果决定下一步：`PAGEREF_ACTIVATE` 表示应将页簇放入活跃链表；`PAGEREF_KEEP` 表示应将页簇放到非活跃链表的前端，再绕一轮；`PAGEREF_RECLAIM` 表示应执行回收。

<!-- src: P0974-05 -->
逻辑如下（再次强调，这里略过一些边缘情况；完整分析见第 11.5 节）：

<!-- src: P0974-06 -->
1. 通过 `folio_referenced()` 确定映射此页簇的多少个 PTE（如果是巨页，也可能是更高层的页表项）标记为“年轻”（即 x86-64 上的 `_PAGE_ACCESSED` 已设置），并同时清除这个标志，为下次检查做准备。

<!-- page: 975 -->

<!-- src: P0975-01 -->
2. 检查并清除页簇的 `PG_referenced` 标志。

<!-- src: P0975-02 -->
3. 如果映射该页簇的所有 PTE 自上次检查以来都未被访问，就直接回收。

<!-- src: P0975-03 -->
4. 否则，设置 `PG_referenced` 标志，表明该页簇是年轻的。

<!-- src: P0975-04 -->
5. 如果此前已设置该“已引用”标志，或者有超过一个 PTE 引用该页簇，就激活该页簇。注意，页簇会保留其 `PG_referenced` 标志，因此在降级后，还会额外绕非活跃链表一轮。

<!-- src: P0975-05 -->
6. 否则，就保留该页簇，即将它放在非活跃链表的前端，再绕一轮。

<!-- src: P0975-06 -->
活跃 LRU 的逻辑有所不同：对于匿名页，我们只是让页簇在走完整条链表后降级；对于文件页簇，则额外处理那些为可执行区间提供后备存储的页簇（即含有代码的页簇），如果它们被访问，就将其留在活跃链表中。更多细节见清单 11-56 中的 `shrink_active_list()`。

<!-- src: P0975-07 -->
发生使页簇被访问的事件时，例如读取或写入文件，或者换入页簇，会通过 `folio_mark_accessed()` 手动将其标记为已访问（稍后进一步讨论该函数）。下面考察这些状态的变化：

<!-- src: P0975-08; original figure and labels preserved in PDF snapshot -->
![图 11-7 原书图：页簇的活跃／已引用状态](../images/page-0975-vector-snapshot.png)

<!-- src: P0975-09 -->
图 11-7：页簇的活跃／已引用状态

<!-- src: P0975-10 -->
注意，实线表示页簇提升，虚线表示页簇降级。`folio_mark_accessed()` 会把“非活跃、已引用”提升为“活跃、未引用”，而内存回收会提升为“活跃、已引用”，也就是保留页簇的 `PG_referenced` 标志。此外，从“活跃、未引用”提升为“活跃、已引用”，只会由 `folio_mark_accessed()` 执行。

<!-- src: P0975-11 -->
下面考察 `folio_mark_accessed()`：

<!-- src: P0975-12a -->
```c
431  /*
432   * Mark a page as having seen activity.
433   *
434   * inactive,unreferenced        ->      inactive,referenced
435   * inactive,referenced          ->      active,unreferenced
436   * active,unreferenced          ->      active,referenced
```

<!-- page: 976 -->

<!-- src: P0976-01b -->
```c
437   *
438   * When a newly allocated page is not yet visible, so safe for non-atomic ops,
439   * __SetPageReferenced(page) may be substituted for mark_page_accessed(page).
440   */
441  void folio_mark_accessed(struct folio *folio)
442  {
443          if (!folio_test_referenced(folio)) {
444                  folio_set_referenced(folio);
445          } else if (folio_test_unevictable(folio)) {
446                  /*
447                   * Unevictable pages are on the "LRU_UNEVICTABLE" list. But,
448                   * this list is never rotated or maintained, so marking an
449                   * unevictable page accessed has no effect.
450                   */
451          } else if (!folio_test_active(folio)) {
452                  /*
453                   * If the folio is on the LRU, queue it for activation via
454                   * cpu_fbatches.activate. Otherwise, assume the folio is in a
455                   * folio_batch, mark it active and it'll be moved to the active
456                   * LRU on the next drain.
457                   */
458                  if (folio_test_lru(folio))
459                          folio_activate(folio);
460                  else
461                          __lru_cache_activate_folio(folio);
462                  folio_clear_referenced(folio);
463                  workingset_activation(folio);
464          }
465          if (folio_test_idle(folio))
466                  folio_clear_idle(folio);
467  }
```

<!-- src: P0976-02 -->
清单 11-11：`mm/swap.c`：`folio_mark_accessed()`

<!-- src: P0976-03 -->
这遵循前述逻辑，通过 `folio_activate()` 激活页簇；如果页簇处于一个批次中，则通过 `__lru_cache_activate_folio()` 激活。后者会遍历相应 `lruvec` 的各个条目，尝试找到并激活该页簇（两者都将在第 11.7.6 节讨论）。

<!-- src: P0976-04 -->
最后，记录工作集激活（但这不在本书讨论范围内）；如果页簇被标记为空闲，则清除该标志。

<!-- src: P0976-05 -->
### 11.2.1 `struct lruvec`

<!-- src: P0976-06a -->
封装上述全部机制的数据结构是 `struct lruvec`。可以通过 `folio_lruvec()` 取得页簇的 `lruvec`；它调用 `folio_memcg()` 取得页簇的 memcg（最终取决于 `struct folio` 的 `memcg_data` 字段是否指明特定 memcg；如果没有，则使用全局变量 `root_mem_cgroup`）。随后，调用 `mem_cgroup_lruvec()` 查找该节点专属的 `lruvec`

<!-- page: 977 -->

<!-- src: P0977-01b -->
（节点由 `folio_pgdat()` 取得，后者最终调用 `page_to_nid()`，从页簇的 `flags` 字段中提取节点 ID）。

<!-- src: P0977-02 -->
下面考察这一数据结构：

<!-- src: P0977-03 -->
```c
317  struct lruvec {
318          struct list_head                lists[NR_LRU_LISTS];
319          /* per lruvec lru_lock for memcg */
320          spinlock_t                      lru_lock;
321          /*
322           * These track the cost of reclaiming one LRU - file or anon -
323           * over the other. As the observed cost of reclaiming one LRU
324           * increases, the reclaim scan balance tips toward the other.
325           */
326          unsigned long                   anon_cost;
327          unsigned long                   file_cost;
328          /* Non-resident age, driven by LRU movement */
329          atomic_long_t                   nonresident_age;
330          /* Refaults at the time of last reclaim cycle */
331          unsigned long                   refaults[ANON_AND_FILE];
332          /* Various lruvec state flags (enum lruvec_flags) */
333          unsigned long                   flags;
334  #ifdef CONFIG_MEMCG
335          struct pglist_data *pgdat;
336  #endif
337  };
```

<!-- src: P0977-04 -->
清单 11-12：`include/linux/mmzone.h`：`struct lruvec`

<!-- src: P0977-05 -->
逐个考察各字段：

<!-- src: P0977-06 -->
- `lists[]`：包含前述各条 LRU 链表的表头；数组中的索引由 `enum lru_list` 定义：

  <!-- src: P0977-07 -->
  - `LRU_INACTIVE_ANON`：非活跃匿名页簇 LRU 链表。
  <!-- src: P0977-08 -->
  - `LRU_ACTIVE_ANON`：活跃匿名页簇 LRU 链表。
  <!-- src: P0977-09 -->
  - `LRU_INACTIVE_FILE`：非活跃文件页簇 LRU 链表。
  <!-- src: P0977-10 -->
  - `LRU_ACTIVE_FILE`：活跃文件页簇 LRU 链表。
  <!-- src: P0977-11a -->
  - `LRU_UNEVICTABLE`：不可逐出页簇的占位项；不过实际上没有与之关联的链表。

<!-- page: 978 -->

<!-- src: P0978-01b -->
  其链表头在 `lruvec_init()` 中被设为毒化值，以防止不当访问。

<!-- src: P0978-02 -->
- `lru_lock`：保护 `struct lru_vec` 对象中字段的锁；通常通过 `folio_lruvec_lock_irqsave()` 加锁，通过 `unlock_page_lruvec_irqrestore()` 解锁。

<!-- src: P0978-03 -->
- `anon_cost`：用于跟踪相对于文件 LRU，回收匿名 LRU 的代价，使回收扫描能够在两者之间保持平衡。由 `lru_note_cost()` 和 `lru_note_cost_folio()` 设置。详见第 11.5 节。

<!-- src: P0978-04 -->
- `file_cost`：用于跟踪相对于匿名 LRU，回收文件 LRU 的代价。更多细节同样见第 11.5 节。

<!-- src: P0978-05 -->
- `nonresident_age`：非驻留页簇逐出和激活的计数器，供工作集逻辑使用；该逻辑不在本书讨论范围内。由 `workingset_age_nonresident()` 递增。

<!-- src: P0978-06 -->
- `refaults[]`：记录重新缺页的次数，即页簇被逐出后又发生缺页而重新装入的次数。它是工作集逻辑的一部分。

<!-- src: P0978-07 -->
- `flags`：包含与 `lruvec` 相关、在 `enum lruvec_flags` 中定义的标志。目前只定义了一个标志：`LRUVEC_CONGESTED`。当大量脏文件页簇被认为已造成拥塞时，回收逻辑用它记录这一状态。“脏”是指文件后备页簇已被修改，但尚未写回磁盘。

<!-- src: P0978-08 -->
- `pgdat`：指向该节点 `pg_data_t` 元数据对象的引用。通常通过 `lruvec_pgdat()` 取得。

<!-- src: P0978-09 -->
### 11.2.2 `lruvec` 操作

<!-- src: P0978-10 -->
现在，我们已经了解 `lruvec` 链表是什么，以及页簇如何在其中移动；但页簇如何加入、移出 LRU 链表，又如何在各链表之间移动？

<!-- src: P0978-11 -->
页簇最终通过 `lruvec_add_folio()` 或 `lruvec_add_folio_tail()` 加入一个 `lruvec`，并通过 `lruvec_del_folio()` 移出（内存回收中的 `isolate_lru_pages()` 是一个非常特殊的例外，稍后讨论）：

<!-- src: P0978-12 -->
```c
97  static __always_inline
98  void lruvec_add_folio(struct lruvec *lruvec, struct folio *folio)
99  {
100          enum lru_list lru = folio_lru_list(folio);
101
102          update_lru_size(lruvec, lru, folio_zonenum(folio),
103                          folio_nr_pages(folio));
104          if (lru != LRU_UNEVICTABLE)
105                  list_add(&folio->lru, &lruvec->lists[lru]);
106  }
```

<!-- src: P0978-13 -->
清单 11-13：`include/linux/mm_inline.h`：`lruvec_add_folio()`

<!-- src: P0978-14a -->
```c
114  static __always_inline
115  void lruvec_add_folio_tail(struct lruvec *lruvec, struct folio *folio)
116  {
117          enum lru_list lru = folio_lru_list(folio);
118
119          update_lru_size(lruvec, lru, folio_zonenum(folio),
120                          folio_nr_pages(folio));
121          /* This is not expected to be used on LRU_UNEVICTABLE */
122          list_add_tail(&folio->lru, &lruvec->lists[lru]);
```

<!-- page: 979 -->

<!-- src: P0979-01b -->
```c
123  }
```

<!-- src: P0979-02 -->
清单 11-14：`include/linux/mm_inline.h`：`lruvec_add_folio_tail()`

<!-- src: P0979-03 -->
```c
131  static __always_inline
132  void lruvec_del_folio(struct lruvec *lruvec, struct folio *folio)
133  {
134          enum lru_list lru = folio_lru_list(folio);
135
136          if (lru != LRU_UNEVICTABLE)
137                  list_del(&folio->lru);
138          update_lru_size(lruvec, lru, folio_zonenum(folio),
139                          -folio_nr_pages(folio));
140  }
```

<!-- src: P0979-04 -->
清单 11-15：`include/linux/mm_inline.h`：`lruvec_del_folio()`

<!-- src: P0979-05 -->
上述各函数都通过 `folio_lru_list()` 确定特定页簇应归属哪条 LRU 链表：

<!-- src: P0979-06 -->
```c
74  /**
75   * folio_lru_list - Which LRU list should a folio be on?
76   * @folio: The folio to test.
77   *
78   * Return: The LRU list a folio should be on, as an index
79   * into the array of LRU lists.
80   */
81  static __always_inline enum lru_list folio_lru_list(struct folio *folio)
82  {
83          enum lru_list lru;
84
85          VM_BUG_ON_FOLIO(folio_test_active(folio) && folio_test_unevictable(folio), folio);
86
87          if (folio_test_unevictable(folio))
88                  return LRU_UNEVICTABLE;
89
90          lru = folio_is_file_lru(folio) ? LRU_INACTIVE_FILE : LRU_INACTIVE_ANON;
91          if (folio_test_active(folio))
92                  lru += LRU_ACTIVE;
93
94          return lru;
95  }
```

<!-- src: P0979-07 -->
清单 11-16：`include/linux/mm_inline.h`：`folio_lru_list()`

<!-- src: P0979-08 -->
一切都取决于 `struct folio` 的标志，通过 `folio_test_xxx()` 进行测试（这些函数如何工作的详细信息见第 2 章物理内存部分）：

<!-- page: 980 -->

<!-- src: P0980-01 -->
- `folio_test_active()`：测试 `PG_active` 标志是否已设置。当页簇应被激活（或继续保持激活）时，就设置此标志；若未设置，页簇应处于非活跃链表。如果此标志与 `PG_unevictable` 同时设置，就属于错误。

<!-- src: P0980-02 -->
- `folio_test_unevictable()`：测试 `PG_unevictable` 标志是否已设置。如果处于 LRU 中、由用户映射的页簇不应被逐出，就设置此标志，例如在 `__mlock_page()` 或 `__mlock_new_page()` 中锁定页簇时；又如页簇设置了 `PG_mlocked` 标志，或经 `folio_evictable()` 检查发现其映射被标记为不可逐出时。

<!-- src: P0980-03 -->
- `folio_is_file_lru()`：测试 `PG_swapbacked` 标志是否**未**设置。这个函数决定页簇是否应放入文件 LRU。如果设置了页簇标志 `PG_swapbacked`，表示该页簇有可用的交换后备缓存（因而可以换出），就认为它是匿名页簇；否则认为它是文件映射，应放入文件 LRU。

<!-- src: P0980-04 -->
注意，`enum lru_list` 类型的设计使得只需在其值上加 `LRU_ACTIVE`，就能在非活跃和活跃 LRU 之间切换。

<!-- src: P0980-05 -->
页簇在链表之间移动时，使用上述基础函数将其从一条链表移出、加入另一条链表；特殊情况 `isolate_lru_pages()` 除外，它直接执行移动（更多信息见下文）。

<!-- src: P0980-06 -->
谁会调用这些函数？主要接口是页簇批次（也称 pagevec），它将要加入或移出 LRU 链表的页簇积攒成批。这个主题本身很重要，我们将在下一节详细讨论。

<!-- src: P0980-07 -->
与此同时，先考察与 `lruvec_add_folio()`、`lruvec_add_folio_tail()` 和 `lruvec_del_folio()` 交互、但不使用页簇批次的函数：

<!-- page: 981 -->

<!-- src: P0981-01; original figure and labels preserved in PDF snapshot -->
![图 11-8 原书图：不使用批次的 LRU 函数](../images/page-0981-vector-snapshot.png)

<!-- src: P0981-02 -->
图 11-8：不使用批次的 LRU 函数

<!-- src: P0981-03 -->
注意，`lruvec_add_folio_tail()` 根本不会被不使用批次的方法引用。

<!-- src: P0981-04 -->
有两个遗留的非页簇函数 `add_page_to_lru_list()` 和 `del_page_from_lru_list()`，分别只是对相应页簇函数 `lruvec_add_folio()` 和 `lruvec_del_folio()` 的封装。重要的是，两者都假定已持有 `lru_lock`（不使用批次的 LRU 操作只使用 `lruvec_del_folio()`）。

<!-- src: P0981-05 -->
下面按类型考察各组函数：

<!-- src: P0981-06 -->
- **内存紧缩函数**：`isolate_migratepages_block()` 的工作方式类似隔离函数，但它专门针对一个页块中的页簇，隔离其中所有可迁移的页簇。这里“隔离”的含义见下文对隔离函数的讨论；内存紧缩的一般细节见内存紧缩一章。

<!-- src: P0981-07 -->
- **回收函数**：这组函数中的关键例外是 `isolate_lru_pages()`，因为它直接与 `lruvec` 链表交互。它是内存回收的一条关键热路径，也是将页簇从 `lruvec` 移到内部回收链表的主要函数；后者再用于执行回收操作。`shrink_inactive_list()` 和 `shrink_active_list()` 都会调用它。调用它时，假定 `lruvec` 已被持有。其他与 `lruvec` 交互的回收函数是 `move_pages_to_lru()` 和 `check_move_unevictable_folios()`，两者都使用核心的 `lruvec_*_folio()` 函数执行操作。

<!-- src: P0981-08a -->
- **页簇释放函数**：页簇被物理释放时（其引用计数降至零，由 `put_page_testzero()` 检查），如果它位于 `lruvec` 中，就需要将其移出。

<!-- page: 982 -->

<!-- src: P0982-01b -->
  这通过 `release_pages()` 或 `__page_cache_release()` 完成。这可能发生在页簇批次／pagevec 代码路径上（最终经 `folio_batch_release()` 或 `pagevec_release()` 调用 `release_pages()`），也可能发生在 `folio_put()` 或 `put_page()` 代码路径上（最终调用 `__page_cache_release()`）。更多细节见第 2 章物理内存部分及图 2.24。

<!-- src: P0982-02 -->
- **隔离函数**：操作 `lruvec` 中的页簇时，一种相当常见的做法是先将它们从 `lruvec` 隔离，再执行所需操作。这通过 `folio_isolate_lru()` 或 `isolate_lru_page()` 完成；它们最终调用 `lruvec_del_folio()`，将页簇从所在 `lruvec` 中取出。

<!-- src: P0982-03 -->
注意，上述大部分操作都从 `lruvec` 中移出页簇。回收操作看似将页簇“加入”某条链表时，实际上只是在更新不可逐出页簇的统计数据。隔离和页簇释放都旨在移出页簇；回收如果不直接移出页簇，最多也只是将它从一条链表移到另一条。

<!-- src: P0982-04 -->
将页簇加入 `lruvec` 的大多数操作使用页簇批次完成，第 11.7 节将讨论这一机制。

<!-- src: P0982-05 -->
## 11.3 直接回收

<!-- src: P0982-06 -->
当一次分配可使用的所有内存区都跌破最低水位线时，就会发生直接回收。此时，进程会阻塞，直到回收释放足够多的页，使我们希望分配的内存区不再低于最低水位线。

<!-- src: P0982-07 -->
由于直接回收持续取得进展时 `__alloc_pages_slowpath()` 会循环，我们只需在每次调用 `__alloc_pages_direct_reclaim()` 时尽量取得一些合理的进展即可（见清单 11-17）。

<!-- src: P0982-08 -->
图 11-9 展示了直接回收的调用栈。

<!-- src: P0982-09; original figure and labels preserved in PDF snapshot -->
![图 11-9 原书图：直接回收代码路径](../images/page-0982-vector-snapshot.png)

<!-- src: P0982-10 -->
图 11-9：直接回收代码路径

<!-- page: 983 -->

<!-- src: P0983-01 -->
如图 11-9 所示，直接回收经 `__alloc_pages_direct_reclaim()` 调用；该函数由 `__alloc_pages_slowpath()` 调用，见清单 11-1 和第 11.1 节。

<!-- src: P0983-02 -->
清单 11-17 展示了 `__alloc_pages_direct_reclaim()`（省略范围外的 PSI 内存压力跟踪）。

<!-- src: P0983-03 -->
```c
4761 /* The really slow allocator path where we enter direct reclaim */
4762 static inline struct page *
4763 __alloc_pages_direct_reclaim(gfp_t gfp_mask, unsigned int order,
4764                  unsigned int alloc_flags, const struct alloc_context *ac,
4765                  unsigned long *did_some_progress)
4766 {
4767          struct page *page = NULL;
...
4769          bool drained = false;
...
4772          *did_some_progress = __perform_reclaim(gfp_mask, order, ac);
4773          if (unlikely(!(*did_some_progress)))
4774                  goto out;
4775
4776 retry:
4777          page = get_page_from_freelist(gfp_mask, order, alloc_flags, ac);
4778
4779          /*
4780           * If an allocation failed after direct reclaim, it could be because
4781           * pages are pinned on the per-cpu lists or in high alloc reserves.
4782           * Shrink them and try again
4783           */
4784          if (!page && !drained) {
4785                  unreserve_highatomic_pageblock(ac, false);
4786                  drain_all_pages(NULL);
4787                  drained = true;
4788                  goto retry;
4789          }
4790 out:
...
4793          return page;
4794 }
```

<!-- src: P0983-04 -->
清单 11-17：`mm/page_alloc.c`：`__alloc_pages_direct_reclaim()`

<!-- src: P0983-05 -->
`__alloc_pages_direct_reclaim()` 首先将实际回收交给 `__perform_reclaim()`（见清单 11-18）。后者返回一个表示是否取得进展的值；如果没有进展，我们就直接退出，返回 `NULL`。

<!-- src: P0983-06 -->
否则，我们尝试完成分配；如果成功，就通过 `get_page_from_freelist()` 返回该页（见第 2 章第 2.8.2 节清单 2-55）。

<!-- page: 984 -->

<!-- src: P0984-01 -->
如果失败，就尝试解除为高阶原子分配保留的页块。这是一个页块（即一个物理连续、大小为 `pageblock_order` 的页簇，预留它是为了帮助在原子上下文中进行高阶分配；原子上下文是内核进程不能睡眠的上下文）。

<!-- src: P0984-02 -->
如果需要采取这一步，随后还会调用 `drain_all_pages()`，确保所有每 CPU 页都排空到空闲链表中（更多细节见第 2 章第 2.7.3 节）。

<!-- src: P0984-03 -->
至此，我们已尽力而为，因此只执行上述操作一次，然后重试 `get_page_from_freelist()`。若仍失败，就退出并报告失败。

<!-- src: P0984-04 -->
我们已把操作中最繁重的工作交给 `__perform_reclaim()`，下面在清单 11-18 中考察它（省略范围外的 CPU 集、lockdep 和实时调度器逻辑）。

<!-- src: P0984-05 -->
```c
4735 /* Perform direct synchronous page reclaim */
4736 static unsigned long
4737 __perform_reclaim(gfp_t gfp_mask, unsigned int order,
4738                                          const struct alloc_context *ac)
4739 {
4740          unsigned int noreclaim_flag;
4741          unsigned long progress;
...
4745          /* We now go into synchronous reclaim */
...
4748          noreclaim_flag = memalloc_noreclaim_save();
4749
4750          progress = try_to_free_pages(ac->zonelist, order, gfp_mask,
4751                                                                         ac->nodemask);
4752
4753          memalloc_noreclaim_restore(noreclaim_flag);
...
4758          return progress;
4759 }
```

<!-- src: P0984-06 -->
清单 11-18：`mm/page_alloc.c`：`__perform_reclaim()`

<!-- src: P0984-07 -->
`__perform_reclaim()` 最终是对 `try_to_free_pages()` 的封装；此外，它还调用 `memalloc_noreclaim_save()` 和 `memalloc_noreclaim_restore()`，在当前线程的 `struct task_struct->flags` 字段中设置 `PF_MEMALLOC` 标志（如果此前未设置，则在结束时清除）。

<!-- src: P0984-08 -->
关于内存分配标志的更多信息，见第 2 章第 2.6.7 节。概括地说，这些是按任务（从用户态角度看，即按线程）设置的标志，在清除之前会全局影响该任务的内存分配。

<!-- src: P0984-09 -->
`PF_MEMALLOC` 标志可避免在执行回收所需的内存分配时再次递归进入回收；否则，可能引发竞争或使回收卡住。`__alloc_pages_slowpath()` 和 `__need_reclaim()` 都会检查它。

<!-- src: P0984-10 -->
此外，在提供回收过程自身所需的任何内存分配时，它也会使所有水位线被忽略；这一点由 `__gfp_pfmemalloc_flags()` 检查。

<!-- page: 985 -->

<!-- src: P0985-01 -->
这里封装了 `try_to_free_pages()`，我们将在清单 11-19 中考察它（省略构建期错误检查和跟踪钩子）。

<!-- src: P0985-02 -->
```c
3801 unsigned long try_to_free_pages(struct zonelist *zonelist, int order,
3802                                  gfp_t gfp_mask, nodemask_t *nodemask)
3803 {
3804          unsigned long nr_reclaimed;
3805          struct scan_control sc = {
3806                  .nr_to_reclaim = SWAP_CLUSTER_MAX,
3807                  .gfp_mask = current_gfp_context(gfp_mask),
3808                  .reclaim_idx = gfp_zone(gfp_mask),
3809                  .order = order,
3810                  .nodemask = nodemask,
3811                  .priority = DEF_PRIORITY,
3812                  .may_writepage = !laptop_mode,
3813                  .may_unmap = 1,
3814                  .may_swap = 1,
3815          };
...
3825          /*
3826           * Do not enter reclaim if fatal signal was delivered while throttled.
3827           * 1 is returned so that the page allocator does not OOM kill at this
3828           * point.
3829           */
3830          if (throttle_direct_reclaim(sc.gfp_mask, zonelist, nodemask))
3831                  return 1;
3832
3833          set_task_reclaim_state(current, &sc.reclaim_state);
...
3836          nr_reclaimed = do_try_to_free_pages(zonelist, &sc);
...
3839          set_task_reclaim_state(current, NULL);
3840
3841          return nr_reclaimed;
3842 }
```

<!-- src: P0985-03 -->
清单 11-19：`mm/vmscan.c`：`try_to_free_pages()`

<!-- src: P0985-04 -->
首先建立一个 `struct scan_control` 对象，并在整个回收操作中传递它。我们将在清单 11-36 和第 11.5 节考察这个对象。

<!-- src: P0985-05a -->
这里将要回收的页数设为 `SWAP_CLUSTER_MAX`；它等于写入文件系统交换文件时的一批页的大小，因此也是各项回收操作采用的自然批次大小（交换数据写入磁盘的工作方式见第 12 章第 12.2.3 节）。我们指明回收时可以取消内存映射并进行交换；能否将脏页簇写出到磁盘，则取决于是否启用了“笔记本电脑模式”。在该模式下，回收会尽量避免写入

<!-- page: 986 -->

<!-- src: P0986-01b -->
磁盘，以避免耗电的旋转磁盘启动（在现代 SSD 时代，这一点已不那么重要）。

<!-- src: P0986-02 -->
因此，如果启用笔记本电脑模式，我们倾向于不写磁盘；否则，就不试图减少磁盘写入。

<!-- src: P0986-03 -->
此外，还将操作的“优先级”设为 `DEF_PRIORITY`。这个值决定应检查多少 LRU 向量（见第 11.2 节），以移位数表示，默认值为 12。

<!-- src: P0986-04 -->
**注意** 优先级值规定队列长度应右移多少位。例如，值为 12 时，队列长度右移 12 位，等于除以 4096，即扫描 LRU 向量中 1/4096 的页簇以寻找可释放对象。这个值越小，扫描的链表部分就越多。

<!-- src: P0986-05 -->
我们维护优先级，是为了让回收尽量少做工作；只有在较低的回收强度（即较高的优先级数值，扫描页数较少）无法提供足够回收时，才不得不扫描更多页。

<!-- src: P0986-06 -->
我们通过 `throttle_direct_reclaim()` 判断是否应对直接回收进行限速；清单 11-77 将考察它。如果应限速，就退出并返回 1，表示已经取得向前进展，因此允许 `__alloc_pages_slowpath()` 再次循环尝试分配，必要时重新进入直接回收。

<!-- src: P0986-07 -->
否则，先通过 `set_task_reclaim_state()` 为当前线程指定一个描述回收状态的对象的指针，再通过 `do_try_to_free_pages()` 执行操作；清单 11-20 展示了该函数（省略范围外的延迟统计、cgroup 逻辑、工作集逻辑及一项统计数据更新）。

<!-- src: P0986-08a -->
```c
3567 /*
3568  * This is the main entry point to direct page reclaim.
3569  *
3570  * If a full scan of the inactive list fails to free enough memory then we
3571  * are "out of memory" and something needs to be killed.
3572  *
3573  * If the caller is !__GFP_FS then the probability of a failure is reasonably
3574  * high - the zone may be full of dirty or under-writeback pages, which this
3575  * caller can't do much about. We kick the writeback threads and take explicit
3576  * naps in the hope that some of these pages can be written. But if the
3577  * allocating task holds filesystem locks which prevent writeout this might not
3578  * work, and the allocation attempt will fail.
3579  *
3580  * returns:     0, if no pages reclaimed
3581  *              else, the number of pages reclaimed
3582  */
3583 static unsigned long do_try_to_free_pages(struct zonelist *zonelist,
3584                                            struct scan_control *sc)
```

<!-- page: 987 -->

<!-- src: P0987-01b -->
```c
3585 {
3586          int initial_priority = sc->priority;
...
3588          struct zoneref *z;
3589          struct zone *zone;
3590 retry:
...
3596          do {
...
3600                  sc->nr_scanned = 0;
3601                  shrink_zones(zonelist, sc);
3602
3603                  if (sc->nr_reclaimed >= sc->nr_to_reclaim)
3604                          break;
3605
3606                  if (sc->compaction_ready)
3607                          break;
3608
3609                  /*
3610                   * If we're getting trouble reclaiming, start doing
3611                   * writepage even in laptop mode.
3612                   */
3613                  if (sc->priority < DEF_PRIORITY - 2)
3614                          sc->may_writepage = 1;
3615          } while (--sc->priority >= 0);
3616
3617          last_pgdat = NULL;
3618          for_each_zone_zonelist_nodemask(zone, z, zonelist, sc->reclaim_idx,
3619                                          sc->nodemask) {
3620                  if (zone->zone_pgdat == last_pgdat)
3621                          continue;
3622                  last_pgdat = zone->zone_pgdat;
3623
3624                  snapshot_refaults(sc->target_mem_cgroup, zone->zone_pgdat);
...
3633          }
3634
3635          if (sc->nr_reclaimed)
3636                  return sc->nr_reclaimed;
3637
3638          /* Aborted reclaim to try compaction? don't OOM, then */
3639          if (sc->compaction_ready)
3640                  return 1;
3641
3642          /*
3643           * We make inactive:active ratio decisions based on the node's
3644           * composition of memory, but a restrictive reclaim_idx or a
```

<!-- page: 988 -->

<!-- src: P0988-01c -->
```c
3645           * memory.low cgroup setting can exempt large amounts of
3646           * memory from reclaim. Neither of which are very common, so
3647           * instead of doing costly eligibility calculations of the
3648           * entire cgroup subtree up front, we assume the estimates are
3649           * good, and retry with forcible deactivation if that fails.
3650           */
3651          if (sc->skipped_deactivate) {
3652                  sc->priority = initial_priority;
3653                  sc->force_deactivate = 1;
3654                  sc->skipped_deactivate = 0;
3655                  goto retry;
3656          }
...
3669          return 0;
3670 }
```

<!-- src: P0988-02 -->
清单 11-20：`mm/vmscan.c`：`do_try_to_free_pages()`

<!-- src: P0988-03 -->
在 `do_try_to_free_pages()` 中，我们随着优先级逐级降低，反复尝试释放 `SWAP_CLUSTER_MAX` 个页，每次都交由 `shrink_zones()` 执行实际回收（见清单 11-21）。回收优先级的定义见清单 11-19 附近的讨论。

<!-- src: P0988-04 -->
如果回收的页簇数达到或超过请求的数量（即 `SWAP_CLUSTER_MAX`），回收就成功完成，我们退出循环。

<!-- src: P0988-05 -->
否则，如果 `struct scan_control->compaction_ready` 字段由 `shrink_zones()` 设置，表明应中止回收，尝试内存紧缩。

<!-- src: P0988-06 -->
`struct scan_control` 类型的详细考察见清单 11-36 和第 11.5 节。

<!-- src: P0988-07 -->
内存紧缩不在本书讨论范围内，但概括而言，它通过移动页簇，让相邻的低阶页簇得以合并，从而获得更多高阶页簇。

<!-- src: P0988-08 -->
如果循环次数足以让 `struct scan_control->priority` 比 `DEF_PRIORITY` 低至少三级，说明回收内存遇到困难，因此即使启用了笔记本电脑模式，也应允许回写脏页簇。

<!-- src: P0988-09 -->
循环完成后，我们遍历每个可供分配的节点，分别调用 `snapshot_refaults()`（见清单 11-38），保存该节点当前的“重新缺页”统计数据。其用途见第 11.5.2 节及清单 11-41 附近的讨论。

<!-- src: P0988-10 -->
然后检查是否回收了任何页；只要回收了，就返回回收数量——此时已经尽最大可能进行回收，因此无论成功回收多少页，都只能以此为准。

<!-- src: P0988-11 -->
否则，再次检查内存紧缩状态，以免只是为了尝试内存紧缩而中止回收，却错误地报告回收失败。

<!-- page: 989 -->

<!-- src: P0989-01 -->
之后，还需考虑一种情况：此前跳过了活跃页簇的降级（即将其从活跃 LRU 向量移到非活跃 LRU 向量）。既然回收没有得到任何页，就值得强制执行降级，并据此重试整个操作。

<!-- src: P0989-02 -->
清单 11-21 展示了 `do_try_to_free_pages()` 调用的关键函数 `shrink_zones()`（省略范围外的 cgroup 逻辑及 32 位架构专有逻辑）。

<!-- src: P0989-03a -->
```c
3455 /*
3456  * This is the direct reclaim path, for page-allocating processes. We only
3457  * try to reclaim pages from zones which will satisfy the caller's allocation
3458  * request.
3459  *
3460  * If a zone is deemed to be full of pinned pages then just give it a light
3461  * scan then give up on it.
3462  */
3463 static void shrink_zones(struct zonelist *zonelist, struct scan_control *sc)
3464 {
3465          struct zoneref *z;
3466          struct zone *zone;
3467          unsigned long nr_soft_reclaimed;
3468          unsigned long nr_soft_scanned;
...
3470          pg_data_t *last_pgdat = NULL;
3471          pg_data_t *first_pgdat = NULL;
...
3484          for_each_zone_zonelist_nodemask(zone, z, zonelist,
3485                                          sc->reclaim_idx, sc->nodemask) {
...
3495                  /*
3496                   * If we already have plenty of memory free for
3497                   * compaction in this zone, don't free any more.
3498                   * Even though compaction is invoked for any
3499                   * non-zero order, only frequent costly order
3500                   * reclamation is disruptive enough to become a
3501                   * noticeable problem, like transparent huge
3502                   * page allocations.
3503                   */
3504                  if (IS_ENABLED(CONFIG_COMPACTION) &&
3505                      sc->order > PAGE_ALLOC_COSTLY_ORDER &&
3506                      compaction_ready(zone, sc)) {
3507                          sc->compaction_ready = true;
3508                          continue;
3509                  }
3510
3511                  /*
3512                   * Shrink each node in the zonelist once. If the
```

<!-- page: 990 -->

<!-- src: P0990-01b -->
```c
3513                   * zonelist is ordered by zone (not the default) then a
3514                   * node may be shrunk multiple times but in that case
3515                   * the user prefers lower zones being preserved.
3516                   */
3517                  if (zone->zone_pgdat == last_pgdat)
3518                          continue;
...
3545                  if (!first_pgdat)
3546                          first_pgdat = zone->zone_pgdat;
...
3551                  last_pgdat = zone->zone_pgdat;
3552                  shrink_node(zone->zone_pgdat, sc);
3553          }
...
3555          if (first_pgdat)
3556                  consider_reclaim_throttle(first_pgdat, sc);
...
3553 }
```

<!-- src: P0990-02 -->
清单 11-21：`mm/vmscan.c`：`shrink_zones()`

<!-- src: P0990-03 -->
在 `shrink_zones()` 中，我们遍历每个可供分配的内存区。若正在分配的页簇阶数可能受益于内存紧缩（即大于 `PAGE_ALLOC_COSTLY_ORDER`），便检查能否进行内存紧缩；如能，就设置 `struct scan_control->compaction_ready` 字段，告知调用者应尝试内存紧缩而非回收，并继续检查下一个内存区。

<!-- src: P0990-04 -->
实际回收按节点进行，因此找到符合回收条件的内存区时，只有它所属的节点与上一个不同，才会发起回收。

<!-- src: P0990-05 -->
正如注释所暗示的，内存区列表的排序通常使每个节点只被考察一次。不过，如果改变了内存区列表的排序，也可能让某些节点被缩减多次；而这种改变应符合用户的要求（节点、内存区及内存区列表的更多信息见第 2.4 节）。

<!-- src: P0990-06 -->
最终调用 `shrink_node()` 执行回收。它是直接回收和间接回收共用的核心路径，因此我们将在第 11.5 节和清单 11-40 中考察。

<!-- src: P0990-07 -->
对于每轮遍历遇到的第一个节点，还会通过 `consider_reclaim_throttle()` 判断是否应对回收进行限速；第 11.6 节将讨论这个主题，并在清单 11-74 中考察该函数。

<!-- page: 991 -->

<!-- src: P0991-01 -->
## 11.4 间接回收

<!-- src: P0991-02 -->
间接回收是在后台任务中进行的回收。它由每个节点各自的一个内核线程实现；该线程等待，直到需要时被唤醒，例如在 `__alloc_pages_slowpath()` 中，一次分配使内存区跌破低水位线时（见清单 11-2 所述的该函数部分）。

<!-- src: P0991-03 -->
这些间接回收进程也称为 `kswapd`，名称后缀是所负责回收的节点编号。例如，负责节点 0 的 `kswapd` 线程显示为 `[kswapd0]`。

<!-- src: P0991-04 -->
图 11-10 展示了间接回收的代码路径：它从 `kswapd()` 函数开始（见清单 11-26），该函数在一个内核线程中运行，如第 11.4.2 节所述。

<!-- src: P0991-05 -->
我们将在第 11.4.1 节考察这个内核线程如何初始化和执行。

<!-- src: P0991-06; original figure and labels preserved in PDF snapshot -->
![图 11-10 原书图：间接回收代码路径](../images/page-0991-vector-snapshot.png)

<!-- src: P0991-07 -->
图 11-10：间接回收代码路径

<!-- src: P0991-08 -->
### 11.4.1 初始化

<!-- src: P0991-09 -->
内核线程在 `kswapd_init()` 中初始化，见清单 11-22。

<!-- src: P0991-10 -->
```c
4672 static int __init kswapd_init(void)
4673 {
4674          int nid;
4675
4676          swap_setup();
4677          for_each_node_state(nid, N_MEMORY)
4678                  kswapd_run(nid);
4679          return 0;
4680 }
```

<!-- src: P0991-11 -->
清单 11-22：`mm/vmscan.c`：`kswapd_init()`

<!-- page: 992 -->

<!-- src: P0992-01 -->
`kswapd_init()` 先通过 `swap_setup()` 初始化交换机制（见第 12 章第 12.3.4 节清单 12-46），然后遍历所有附有内存的节点，分别调用 `kswapd_run()`；清单 11-23 展示了这个函数。

<!-- src: P0992-02 -->
```c
4642 void kswapd_run(int nid)
4643 {
4644          pg_data_t *pgdat = NODE_DATA(nid);
4645
4646          if (pgdat->kswapd)
4647                  return;
4648
4649          pgdat->kswapd = kthread_run(kswapd, pgdat, "kswapd%d", nid);
4650          if (IS_ERR(pgdat->kswapd)) {
4651                  /* failure at boot is fatal */
4652                  BUG_ON(system_state < SYSTEM_RUNNING);
4653                  pr_err("Failed to start kswapd on node %d\n", nid);
4654                  pgdat->kswapd = NULL;
4655          }
4656 }
```

<!-- src: P0992-03 -->
清单 11-23：`mm/vmscan.c`：`kswapd_run()`

<!-- src: P0992-04 -->
`kswapd_run()` 使 `kswapd()` 作为内核线程运行，并把该线程的 `struct task_struct` 类型任务对象存入节点的 `struct pglist_data->kswapd` 字段。

<!-- src: P0992-05 -->
如果在引导期间初始化它时失败，就会引发内核 oops，最终导致内核完全无法引导。热插拔操作期间也可能调用此函数，不过这不在本书讨论范围内。

<!-- src: P0992-06 -->
通常，`kswapd` 进程由 `wake_all_kswapds()` 唤醒；当内存区跌破低水位线时，`__alloc_pages_slowpath()` 就调用该函数来唤醒间接回收（见清单 11-2）。清单 11-24 展示了这个函数。

<!-- src: P0992-07a -->
```c
4796 static void wake_all_kswapds(unsigned int order, gfp_t gfp_mask,
4797                               const struct alloc_context *ac)
4798 {
4799          struct zoneref *z;
4800          struct zone *zone;
4801          pg_data_t *last_pgdat = NULL;
4802          enum zone_type highest_zoneidx = ac->highest_zoneidx;
4803
4804          for_each_zone_zonelist_nodemask(zone, z, ac->zonelist, highest_zoneidx,
4805                                          ac->nodemask) {
4806                  if (!managed_zone(zone))
4807                          continue;
4808                  if (last_pgdat != zone->zone_pgdat) {
```

<!-- page: 993 -->

<!-- src: P0993-01b -->
```c
4809                          wakeup_kswapd(zone, gfp_mask, order, highest_zoneidx);
4810                          last_pgdat = zone->zone_pgdat;
4811                  }
4812          }
4813 }
```

<!-- src: P0993-02 -->
清单 11-24：`mm/page_alloc.c`：`wake_all_kswapds()`

<!-- src: P0993-03 -->
我们遍历此次分配可能使用的每个内存区，用 `managed_zone()` 确保该内存区范围内有由伙伴分配器管理的页，并对这些节点分别调用 `wakeup_kswapd()`。清单 11-25 展示了这个函数（省略范围外的 cgroup 逻辑及跟踪钩子）。

<!-- src: P0993-04a -->
```c
4555 void wakeup_kswapd(struct zone *zone, gfp_t gfp_flags, int order,
4556                     enum zone_type highest_zoneidx)
4557 {
4558          pg_data_t *pgdat;
4559          enum zone_type curr_idx;
4560
4561          if (!managed_zone(zone))
4562                  return;
...
4567          pgdat = zone->zone_pgdat;
4568          curr_idx = READ_ONCE(pgdat->kswapd_highest_zoneidx);
4569
4570          if (curr_idx == MAX_NR_ZONES || curr_idx < highest_zoneidx)
4571                  WRITE_ONCE(pgdat->kswapd_highest_zoneidx, highest_zoneidx);
4572
4573          if (READ_ONCE(pgdat->kswapd_order) < order)
4574                  WRITE_ONCE(pgdat->kswapd_order, order);
4575
4576          if (!waitqueue_active(&pgdat->kswapd_wait))
4577                  return;
4578
4579          /* Hopeless node, leave it to direct reclaim if possible */
4580          if (pgdat->kswapd_failures >= MAX_RECLAIM_RETRIES ||
4581              (pgdat_balanced(pgdat, order, highest_zoneidx) &&
4582               !pgdat_watermark_boosted(pgdat, highest_zoneidx))) {
4583                  /*
4584                   * There may be plenty of free memory available, but it's too
4585                   * fragmented for high-order allocations. Wake up kcompactd
4586                   * and rely on compaction_suitable() to determine if it's
4587                   * needed. If it fails, it will defer subsequent attempts to
4588                   * ratelimit its work.
4589                   */
4590                  if (!(gfp_flags & __GFP_DIRECT_RECLAIM))
4591                          wakeup_kcompactd(pgdat, order, highest_zoneidx);
4592                  return;
```

<!-- page: 994 -->

<!-- src: P0994-01b -->
```c
4593          }
...
4597          wake_up_interruptible(&pgdat->kswapd_wait);
4598 }
```

<!-- src: P0994-02 -->
清单 11-25：`mm/vmscan.c`：`wakeup_kswapd()`

<!-- src: P0994-03 -->
`wakeup_kswapd()` 首先再次通过 `managed_zone()` 确认该内存区跨越由伙伴分配器管理的页（关于节点和内存区的更多信息，见第 2 章第 2.4 节）。

<!-- src: P0994-04 -->
然后，它更新描述该节点的 `struct pglist_data` 元数据对象（类型别名为 `pg_data_t`）中的各项统计数据。

<!-- src: P0994-05 -->
我们把提交给间接回收的最高内存区索引存入 `struct pglist_data->kswapd_highest_zoneidx`，并把最高阶数存入 `struct pglist_data->order`。

<!-- src: P0994-06 -->
接下来检查 `struct pglist_data->kswapd_wait` 等待队列当前是否活跃，即 `kswapd` 是否在睡眠，等待被唤醒。如果不是，就没有可唤醒的间接回收线程，因此退出。

<!-- src: P0994-07 -->
等待队列是内核允许线程等待特定事件的一种机制；这里 `kswapd` 等待被唤醒。

<!-- src: P0994-08 -->
随后考虑一个边缘情况：`struct pglist_data->kswapd_failures` 记录了 `kswapd` 回收内存失败的次数。一旦它达到或超过 `MAX_RECLAIM_RETRIES`（硬编码为 16 次尝试），进一步的间接回收就很可能徒劳，因此应让该节点由直接回收处理，而不是继续间接回收。

<!-- src: P0994-09 -->
此外，还要考虑节点已平衡的情况：它已达到或超过高水位线，并且不受内存区水位线提升的影响（关于节点、内存区及水位线提升，见第 2 章第 2.4 节）。

<!-- src: P0994-10 -->
在这种情况下，本不应调用 `kswapd`；若它仍被调用，要么唤醒是多余的，要么间接回收无法解决问题，因此必须中止这次间接回收尝试。

<!-- src: P0994-11 -->
如果此次分配不允许直接回收，亦即所指定的获取空闲页（Get Free Pages，GFP）标志掩码中没有 `__GFP_DIRECT_RECLAIM`（GFP 标志见第 2 章第 2.6 节），就尝试唤醒内存紧缩进程 `kcompactd` 来执行内存紧缩。

<!-- src: P0994-12 -->
内存紧缩是内核移动内存，使低阶页簇能够合并为高阶页簇，从而提供可分配的高阶页簇的过程。这个主题不在本书讨论范围内。

<!-- src: P0994-13 -->
最后，如果没有任何条件阻止间接回收开始，就唤醒它。

<!-- src: P0994-14 -->
### 11.4.2 `kswapd` 线程

<!-- src: P0994-15 -->
`kswapd()` 函数（见清单 11-26）实现间接回收；每个节点的 `kswapd` 内核线程都运行它。图 11-10 展示了它如何触发回收，并最终调用核心回收函数 `shrink_node()`（见第 11.5 节清单 11-40）。

<!-- page: 995 -->

<!-- src: P0995-01 -->
清单 11-26 展示了间接回收内核线程函数 `kswapd()`（省略范围外的任务冻结逻辑和跟踪钩子）。

<!-- src: P0995-02a -->
```c
4456 /*
4457  * The background pageout daemon, started as a kernel thread
4458  * from the init process.
4459  *
4460  * This basically trickles out pages so that we have _some_
4461  * free memory available even if there is no other activity
4462  * that frees anything up. This is needed for things like routing
4463  * etc, where we otherwise might have all activity going on in
4464  * asynchronous contexts that cannot page things out.
4465  *
4466  * If there are applications that are active memory-allocators
4467  * (most normal use), this basically shouldn't matter.
4468  */
4469 static int kswapd(void *p)
4470 {
4471          unsigned int alloc_order, reclaim_order;
4472          unsigned int highest_zoneidx = MAX_NR_ZONES - 1;
4473          pg_data_t *pgdat = (pg_data_t *)p;
4474          struct task_struct *tsk = current;
4475          const struct cpumask *cpumask = cpumask_of_node(pgdat->node_id);
4476
4477          if (!cpumask_empty(cpumask))
4478                  set_cpus_allowed_ptr(tsk, cpumask);
4479
4480          /*
4481           * Tell the memory management that we're a "memory allocator",
4482           * and that if we need more memory we should get access to it
4483           * regardless (see "__alloc_pages()"). "kswapd" should
4484           * never get caught in the normal page freeing logic.
4485           *
4486           * (Kswapd normally doesn't need memory anyway, but sometimes
4487           * you need a small amount of memory in order to be able to
4488           * page out something else, and this flag essentially protects
4489           * us from recursively trying to free more memory as we're
4490           * trying to free the first piece of memory in the first place).
4491           */
4492          tsk->flags |= PF_MEMALLOC | PF_KSWAPD;
...
4495          WRITE_ONCE(pgdat->kswapd_order, 0);
4496          WRITE_ONCE(pgdat->kswapd_highest_zoneidx, MAX_NR_ZONES);
4497          atomic_set(&pgdat->nr_writeback_throttled, 0);
4498          for ( ; ; ) {
4499                  bool ret;
4500
4501                  alloc_order = reclaim_order = READ_ONCE(pgdat->kswapd_order);
```

<!-- page: 996 -->

<!-- src: P0996-01b -->
```c
4502                  highest_zoneidx = kswapd_highest_zoneidx(pgdat,
4503                                                                highest_zoneidx);
4504
4505 kswapd_try_sleep:
4506                  kswapd_try_to_sleep(pgdat, alloc_order, reclaim_order,
4507                                              highest_zoneidx);
4508
4509                  /* Read the new order and highest_zoneidx */
4510                  alloc_order = READ_ONCE(pgdat->kswapd_order);
4511                  highest_zoneidx = kswapd_highest_zoneidx(pgdat,
4512                                                                highest_zoneidx);
4513                  WRITE_ONCE(pgdat->kswapd_order, 0);
4514                  WRITE_ONCE(pgdat->kswapd_highest_zoneidx, MAX_NR_ZONES);
...
4517                  if (kthread_should_stop())
4518                          break;
...
4527                  /*
4528                   * Reclaim begins at the requested order but if a high-order
4529                   * reclaim fails then kswapd falls back to reclaiming for
4530                   * order-0. If that happens, kswapd will consider sleeping
4531                   * for the order it finished reclaiming at (reclaim_order)
4532                   * but kcompactd is woken to compact for the original
4533                   * request (alloc_order).
4534                   */
...
4537                  reclaim_order = balance_pgdat(pgdat, alloc_order,
4538                                                       highest_zoneidx);
4539                  if (reclaim_order < alloc_order)
4540                          goto kswapd_try_sleep;
4541          }
4542
4543          tsk->flags &= ~(PF_MEMALLOC | PF_KSWAPD);
4544
4545          return 0;
4546 }
```

<!-- src: P0996-02 -->
清单 11-26：`mm/vmscan.c`：`kswapd()`

<!-- src: P0996-03 -->
首先设置多个初始局部变量，并将 `kswapd` 线程限制在该节点所允许的 CPU 上（如果存在此类限制）。特别要注意，默认从可能的最高内存区开始分配。

<!-- src: P0996-04 -->
然后设置两个任务专属的内存分配标志：`PF_MEMALLOC` 和 `PF_KSWAPD`。前者防止进入回收，并允许使用全部内存储备；后者将这个进程标记为 `kswapd` 进程，各处可通过 `current_is_kswapd()` 检查。

<!-- page: 997 -->

<!-- src: P0997-01 -->
随后重置节点中与 `kswapd` 有关的多个字段：`struct pglist_data->kswapd_order` 保存触发当前间接回收的分配阶数；`struct pglist_data->kswapd_highest_zoneidx` 保存最高内存区索引（这里将它设为无效值，原因稍后说明）；`struct pglist_data->nr_writeback_throttled` 跟踪回写限速发生了多少次。

<!-- src: P0997-02 -->
然后进入主循环：首先读取上一次触发 `kswapd` 的分配阶数，并通过 `kswapd_highest_zoneidx()` 确定最高内存区索引；清单 11-27 展示了该函数。

<!-- src: P0997-03 -->
```c
4357 /*
4358  * The pgdat->kswapd_highest_zoneidx is used to pass the highest zone index to
4359  * be reclaimed by kswapd from the waker. If the value is MAX_NR_ZONES which is
4360  * not a valid index then either kswapd runs for first time or kswapd couldn't
4361  * sleep after previous reclaim attempt (node is still unbalanced). In that
4362  * case return the zone index of the previous kswapd reclaim cycle.
4363  */
4364 static enum zone_type kswapd_highest_zoneidx(pg_data_t *pgdat,
4365                                             enum zone_type prev_highest_zoneidx)
4366 {
4367          enum zone_type curr_idx = READ_ONCE(pgdat->kswapd_highest_zoneidx);
4368
4369          return curr_idx == MAX_NR_ZONES ? prev_highest_zoneidx : curr_idx;
4370 }
```

<!-- src: P0997-04 -->
清单 11-27：`mm/vmscan.c`：`kswapd_highest_zoneidx()`

<!-- src: P0997-05 -->
`kswapd_highest_zoneidx()` 的关键是：如果 `struct pglist_data->kswapd_highest_zoneidx` 字段等于 `MAX_NR_ZONES`，就改用上一次的最高内存区索引。在 `kswapd()` 首次调用时，该旧值被设为最大有效内存区索引，即 `MAX_NR_ZONES - 1`。

<!-- src: P0997-06 -->
接下来调用 `kswapd_try_to_sleep()`，等待 `kswapd` 被唤醒以执行回收。稍后将在清单 11-28 考察它。

<!-- src: P0997-07 -->
读取这些字段后，我们立即重置它们。然后，通过标准函数 `kthread_should_stop()` 检查内核线程是否应终止，之后再通过 `balance_pgdat()` 执行实际回收；清单 11-32 将考察该函数。

<!-- src: P0997-08 -->
如注释所述，`balance_pgdat()` 返回完成回收时使用的阶数（可能已降为较低的值，例如阶数 0）。如果确实降低，就不直接循环并重置分配阶数，而是跳转至 `kswapd_try_to_sleep()`。这既会使内存紧缩按原始分配阶数执行，也会在上次完成回收时的阶数高于刚设置的阶数时，考虑按较高阶数继续回收（具体判定见 `kswapd_try_to_sleep()` 逻辑及清单 11-28）。

<!-- page: 998 -->

<!-- src: P0998-01 -->
最后，如果循环终止，就清除该任务的 `PF_MEMALLOC` 和 `PF_KSWAPD` 标志，因为这个线程不再用于 `kswapd`，并即将终止。

<!-- src: P0998-02 -->
### 11.4.3 `kswapd` 睡眠

<!-- src: P0998-03 -->
间接回收操作的一个关键环节，是睡眠等待工作。我们通过 `kswapd_try_to_sleep()` 等待；清单 11-28 展示了该函数（省略跟踪钩子）。

<!-- src: P0998-04a -->
```c
4372 static void kswapd_try_to_sleep(pg_data_t *pgdat, int alloc_order, int reclaim_order,
4373                                  unsigned int highest_zoneidx)
4374 {
4375          long remaining = 0;
4376          DEFINE_WAIT(wait);
4377
4378          if (freezing(current) || kthread_should_stop())
4379                  return;
4380
4381          prepare_to_wait(&pgdat->kswapd_wait, &wait, TASK_INTERRUPTIBLE);
4382
4383          /*
4384           * Try to sleep for a short interval. Note that kcompactd will only be
4385           * woken if it is possible to sleep for a short interval. This is
4386           * deliberate on the assumption that if reclaim cannot keep an
4387           * eligible zone balanced that it's also unlikely that compaction will
4388           * succeed.
4389           */
4390          if (prepare_kswapd_sleep(pgdat, reclaim_order, highest_zoneidx)) {
4391                  /*
4392                   * Compaction records what page blocks it recently failed to
4393                   * isolate pages from and skips them in the future scanning.
4394                   * When kswapd is going to sleep, it is reasonable to assume
4395                   * that pages and compaction may succeed so reset the cache.
4396                   */
4397                  reset_isolation_suitable(pgdat);
4398
4399                  /*
4400                   * We have freed the memory, now we should compact it to make
4401                   * allocation of the requested order possible.
4402                   */
4403                  wakeup_kcompactd(pgdat, alloc_order, highest_zoneidx);
4404
4405                  remaining = schedule_timeout(HZ/10);
4406
4407                  /*
4408                   * If woken prematurely then reset kswapd_highest_zoneidx and
```

<!-- page: 999 -->

<!-- src: P0999-01b -->
```c
4409                   * order. The values will either be from a wakeup request or
4410                   * the previous request that slept prematurely.
4411                   */
4412                  if (remaining) {
4413                          WRITE_ONCE(pgdat->kswapd_highest_zoneidx,
4414                                          kswapd_highest_zoneidx(pgdat,
4415                                                                highest_zoneidx));
4416
4417                          if (READ_ONCE(pgdat->kswapd_order) < reclaim_order)
4418                                  WRITE_ONCE(pgdat->kswapd_order, reclaim_order);
4419                  }
4420
4421                  finish_wait(&pgdat->kswapd_wait, &wait);
4422                  prepare_to_wait(&pgdat->kswapd_wait, &wait, TASK_INTERRUPTIBLE);
4423          }
```

<!-- src: P0999-02 -->
清单 11-28：`mm/vmscan.c`：`kswapd_try_to_sleep()` 短暂睡眠

<!-- src: P0999-03 -->
`kswapd_try_to_sleep()` 首先通过 `DEFINE_WAIT()` 声明一个等待队列条目。我们会把它加入 `struct pglist_data->kswapd_wait` 等待队列，以便有回收工作时被唤醒。

<!-- src: P0999-04 -->
等待队列的详细讨论不在本书范围内；概括地说，它让线程能在睡眠的同时等待事件发生。

<!-- src: P0999-05 -->
然后检查任务是否正在被冻结（相关讨论不在本书范围内），或者内核线程是否应终止；任一情况都必须提前退出。

<!-- src: P0999-06 -->
随后，通过 `prepare_to_wait()` 把 `wait` 等待队列条目加入 `struct pglist_data->kswapd_wait`，同时把当前线程的状态设为可中断睡眠。任务被调度后，会进入这种状态，直到等待队列将它唤醒。

<!-- src: P0999-07 -->
我们通过 `prepare_kswapd_sleep()` 判断是否需要睡眠；稍后将在清单 11-30 考察它。

<!-- src: P0999-08 -->
如果需要睡眠，就先尝试短暂睡眠，以便检测是否很快又被唤醒。

<!-- src: P0999-09 -->
如果确实需要睡眠，首先通过 `reset_isolation_suitable()` 重置内存紧缩状态，这会释放一些内存。然后尝试唤醒内存紧缩内核线程 `kcompactd`，以便它可能再释放一些内存。

<!-- src: P0999-10 -->
通过 `schedule_timeout()` 睡眠，指定时长为 0.1 秒（以 jiffies 为单位，这是内核内部的时间计量单位）。

<!-- src: P0999-11 -->
使用这个函数意味着我们指定了超时时间，因此能够判断是否到达超时。

<!-- src: P0999-12a -->
如果出现上述情况，可能表明高阶回收尝试失败后，我们过早进入了睡眠，因此必须小心，不要过早降低尝试回收的页簇阶数。

<!-- page: 1000 -->

<!-- src: P1000-01b -->
为此，我们通过 `kswapd_highest_zoneidx()` 重置检查的最高内存区，以防它已被重置为 `MAX_NR_ZONES`（见清单 11-27），并在先前的回收阶数与新确定的阶数之间取最大值。

<!-- src: P1000-02 -->
完成这次初始睡眠尝试后，通过 `finish_wait()` 从等待队列移出等待条目，再通过 `prepare_to_wait()` 将其重新设好，以便再次睡眠。

<!-- src: P1000-03 -->
接下来考虑较长时间的睡眠，见清单 11-29。

<!-- src: P1000-04 -->
```c
4425          /*
4426           * After a short sleep, check if it was a premature sleep. If not, then
4427           * go fully to sleep until explicitly woken up.
4428           */
4429          if (!remaining &&
4430              prepare_kswapd_sleep(pgdat, reclaim_order, highest_zoneidx)) {
...
4433                  /*
4434                   * vmstat counters are not perfectly accurate and the estimated
4435                   * value for counters such as NR_FREE_PAGES can deviate from the
4436                   * true value by nr_online_cpus * threshold. To avoid the zone
4437                   * watermarks being breached while under pressure, we reduce the
4438                   * per-cpu vmstat threshold while kswapd is awake and restore
4439                   * them before going back to sleep.
4440                   */
4441                  set_pgdat_percpu_threshold(pgdat, calculate_normal_threshold);
4442
4443                  if (!kthread_should_stop())
4444                          schedule();
4445
4446                  set_pgdat_percpu_threshold(pgdat, calculate_pressure_threshold);
4447          } else {
4448                  if (remaining)
4449                          count_vm_event(KSWAPD_LOW_WMARK_HIT_QUICKLY);
4450                  else
4451                          count_vm_event(KSWAPD_HIGH_WMARK_HIT_QUICKLY);
4452          }
4453          finish_wait(&pgdat->kswapd_wait, &wait);
4454 }
```

<!-- src: P1000-05 -->
清单 11-29：`mm/vmscan.c`：`kswapd_try_to_sleep()` 长时间睡眠

<!-- src: P1000-06 -->
清单 11-29 展示了 `kswapd_try_to_sleep()` 中考虑长时间睡眠的部分。

<!-- page: 1001 -->

<!-- src: P1001-01 -->
只有在前一次短暂睡眠没有被提前唤醒时，才会进行较长时间的睡眠。这由 `remaining` 等于零表示，即前一次调度睡眠已超时。立即睡眠之前，还会再次检查 `prepare_kswapd_sleep()`（见清单 11-30）。

<!-- src: P1001-02 -->
注意，如注释所述，我们会更新用于该节点回收决策的 `NR_FREE_PAGES` 内存区统计数据的阈值。

<!-- src: P1001-03 -->
这是因为，为了可扩展性，我们把统计数据积攒在每 CPU 链表中，并定期将其冲刷出去。然而在这里，必须提高这些数据的准确度，以免 `kswapd` 睡眠时意外跌破水位线。

<!-- src: P1001-04 -->
其中的细节不在本书讨论范围内，因此不作详细考察。

<!-- src: P1001-05 -->
`schedule()` 使调度器应用 `prepare_to_wait()` 设置的 `TASK_INTERRUPTIBLE` 状态，也就是进入可中断睡眠，并无限期等待，直到通过等待队列被唤醒。

<!-- src: P1001-06 -->
因此，`kswapd` 会无限期睡眠，直到有事件唤醒它；这正是期望的行为。

<!-- src: P1001-07 -->
被唤醒后，恢复该节点的统计阈值，并通过 `finish_wait()` 清理等待队列。

<!-- src: P1001-08 -->
至此，睡眠逻辑结束；所有相关的 `kswapd` 睡眠都已发生。

<!-- src: P1001-09 -->
下面在清单 11-30 中考察关键的 `prepare_kswapd_sleep()` 函数。

<!-- src: P1001-10a -->
```c
4021 /*
4022  * Prepare kswapd for sleeping. This verifies that there are no processes
4023  * waiting in throttle_direct_reclaim() and that watermarks have been met.
4024  *
4025  * Returns true if kswapd is ready to sleep
4026  */
4027 static bool prepare_kswapd_sleep(pg_data_t *pgdat, int order,
4028                                  int highest_zoneidx)
4029 {
4030          /*
4031           * The throttled processes are normally woken up in balance_pgdat() as
4032           * soon as allow_direct_reclaim() is true. But there is a potential
4033           * race between when kswapd checks the watermarks and a process gets
4034           * throttled. There is also a potential race if processes get
4035           * throttled, kswapd wakes, a large process exits thereby balancing the
4036           * zones, which causes kswapd to exit balance_pgdat() before reaching
4037           * the wake up checks. If kswapd is going to sleep, no process should
4038           * be sleeping on pfmemalloc_wait, so wake them now if necessary. If
4039           * the wake up is premature, processes will wake kswapd and get
4040           * throttled again. The difference from wake ups in balance_pgdat() is
4041           * that here we are under prepare_to_wait().
4042           */
4043          if (waitqueue_active(&pgdat->pfmemalloc_wait))
```

<!-- page: 1002 -->

<!-- src: P1002-01b -->
```c
4044                  wake_up_all(&pgdat->pfmemalloc_wait);
4045
4046          /* Hopeless node, leave it to direct reclaim */
4047          if (pgdat->kswapd_failures >= MAX_RECLAIM_RETRIES)
4048                  return true;
4049
4050          if (pgdat_balanced(pgdat, order, highest_zoneidx)) {
4051                  clear_pgdat_congested(pgdat);
4052                  return true;
4053          }
4054
4055          return false;
4056 }
```

<!-- src: P1002-02 -->
清单 11-30：`mm/vmscan.c`：`prepare_kswapd_sleep()`

<!-- src: P1002-03 -->
`prepare_kswapd_sleep()` 的任务，是判断 `kswapd` 是否已无事可做，或者它是否无法帮助缓解内存压力。

<!-- src: P1002-04 -->
它首先确保没有直接回收线程仍在睡眠、等待 `kswapd` 改善情况，因为我们很可能即将睡眠，无法帮助它们。

<!-- src: P1002-05 -->
即使我们眼下没有睡眠，这样做最坏也只是使直接回收再次受到限速，并再次尝试唤醒 `kswapd`。

<!-- src: P1002-06 -->
直接回收限速的更多信息见第 11.6.2 节。之后，检查节点记录的 `kswapd` 失败次数 `struct pglist_data->kswapd_failures` 是否达到或超过 `MAX_RECLAIM_RETRIES`（硬编码为 16 次尝试）。

<!-- src: P1002-07 -->
如果是，`kswapd` 就无力帮助，不如睡眠，把工作留给直接回收。

<!-- src: P1002-08 -->
否则，通过 `pgdat_balanced()` 判断节点是否“平衡”；该函数将在第 11.4.4 节清单 11-31 中考察。平衡节点的含义见第 11.4.4 节；归根结底，节点平衡意味着 `kswapd` 无事可做，应进入睡眠。此外，我们通过 `clear_pgdat_congested()` 清除表示该节点附近的回收严重拥塞的标志，因为节点已平衡、无需回收，就意味着它不可能处于拥塞状态。

<!-- src: P1002-09 -->
如果节点不平衡，就表示不应睡眠，间接回收应开始。

<!-- src: P1002-10 -->
### 11.4.4 节点平衡

<!-- src: P1002-11 -->
间接回收的最终目的，是使所针对的节点达到平衡。

<!-- src: P1002-12a -->
节点平衡，简单地说，就是在所请求的阶数下，至少有一个本可用于分配的内存区，其空闲页数（计入低内存储备，相关细节见第 2.4.1 节）达到或超过高水位线。

<!-- page: 1003 -->

<!-- src: P1003-01b; continuation of P1002-12a in the PDF -->

<!-- src: P1003-02 -->
这一点由 `pgdat_balanced()` 检查，见清单 11-31（省略范围外的 NUMA 平衡逻辑）。

<!-- src: P1003-03 -->
```c
3972 /*
3973  * Returns true if there is an eligible zone balanced for the request order
3974  * and highest_zoneidx
3975  */
3976 static bool pgdat_balanced(pg_data_t *pgdat, int order, int highest_zoneidx)
3977 {
3978          int i;
3979          unsigned long mark = -1;
3980          struct zone *zone;
3981
3982          /*
3983           * Check watermarks bottom-up as lower zones are more likely to
3984           * meet watermarks.
3985           */
3986          for (i = 0; i <= highest_zoneidx; i++) {
3987                  zone = pgdat->node_zones + i;
3988
3989                  if (!managed_zone(zone))
3990                          continue;
...
3995                  mark = high_wmark_pages(zone);
3996                  if (zone_watermark_ok_safe(zone, order, mark, highest_zoneidx))
3997                          return true;
3998          }
3999
4000          /*
4001           * If a node has no managed zone within highest_zoneidx, it does not
4002           * need balancing by definition. This can happen if a zone-restricted
4003           * allocation tries to wake a remote kswapd.
4004           */
4005          if (mark == -1)
4006                  return true;
4007
4008          return false;
4009 }
```

<!-- src: P1003-04 -->
清单 11-31：`mm/vmscan.c`：`pgdat_balanced()`

<!-- src: P1003-05 -->
`pgdat_balanced()` 自下而上遍历节点中的内存区，检查至少一个内存区的空闲页数是否达到或超过高水位线。

<!-- page: 1004 -->

<!-- src: P1004-01 -->
通过 `managed_zone()` 测试后，跳过所有不管理任何伙伴页分配器所控制页的内存区，再通过 `high_wmark_pages()` 取得该内存区的高水位线值。

<!-- src: P1004-02 -->
通过 `zone_watermark_ok_safe()`，针对指定的分配阶数检查该内存区与水位线。该函数最终调用 `__zone_watermark_ok()`（见第 2 章第 2.8.2 节清单 2-59）。

<!-- src: P1004-03 -->
如果没有内存区可供检查，就自然返回成功；否则，如果没有任何内存区拥有足够的空闲页，就表示失败。

<!-- src: P1004-04 -->
既然已经考察了如何判断节点是否平衡，就可以研究间接回收的下一个阶段（如图 11-10 所示）：通过 `balance_pgdat()` 平衡节点。我们从清单 11-32 开始考察它（省略范围外的 PSI 内存压力钩子、lockdep 钩子、cgroup、进程冻结、工作集和缓冲区头溢出逻辑）。

<!-- src: P1004-05a -->
```c
4133 /*
4134  * For kswapd, balance_pgdat() will reclaim pages across a node from zones
4135  * that are eligible for use by the caller until at least one zone is
4136  * balanced.
4137  *
4138  * Returns the order kswapd finished reclaiming at.
4139  *
4140  * kswapd scans the zones in the highmem->normal->dma direction. It skips
4141  * zones which have free_pages > high_wmark_pages(zone), but once a zone is
4142  * found to have free_pages <= high_wmark_pages(zone), any page in that zone
4143  * or lower is eligible for reclaim until at least one usable zone is
4144  * balanced.
4145  */
4146 static int balance_pgdat(pg_data_t *pgdat, int order, int highest_zoneidx)
4147 {
4148          int i;
4149          unsigned long nr_soft_reclaimed;
...
4152          unsigned long nr_boost_reclaim;
4153          unsigned long zone_boosts[MAX_NR_ZONES] = { 0, };
4154          bool boosted;
4155          struct zone *zone;
4156          struct scan_control sc = {
4157                  .gfp_mask = GFP_KERNEL,
4158                  .order = order,
4159                  .may_unmap = 1,
4160          };
4161
4162          set_task_reclaim_state(current, &sc.reclaim_state);
...
4166          count_vm_event(PAGEOUTRUN);
4167
4168          /*
```

<!-- page: 1005 -->

<!-- src: P1005-01b -->
```c
4169           * Account for the reclaim boost. Note that the zone boost is left in
4170           * place so that parallel allocations that are near the watermark will
4171           * stall or direct reclaim until kswapd is finished.
4172           */
4173          nr_boost_reclaim = 0;
4174          for (i = 0; i <= highest_zoneidx; i++) {
4175                  zone = pgdat->node_zones + i;
4176                  if (!managed_zone(zone))
4177                          continue;
4178
4179                  nr_boost_reclaim += zone->watermark_boost;
4180                  zone_boosts[i] = zone->watermark_boost;
4181          }
4182          boosted = nr_boost_reclaim;
```

<!-- src: P1005-02 -->
清单 11-32：`mm/vmscan.c`：`balance_pgdat()` 内存区水位线提升

<!-- src: P1005-03 -->
`balance_pgdat()` 首先初始化状态，并将 `struct task_struct->rs` 字段设为指向 `struct scan_control.reclaim_state` 字段中新初始化的 `struct reclaim_state` 对象。

<!-- src: P1005-04 -->
目前，`struct reclaim_state` 字段用于跟踪 slab 回收量。内核的 slab 分配不在本书讨论范围内；概括地说，它是内核实现高效的小于一页大小的分配的手段，也就是内核中的 `malloc()`。

<!-- src: P1005-05 -->
slab 分配的对象也可以留在缓存中以提高效率，而这些缓存在回收过程中可以缩减以释放内存；这里测量的正是这一部分。

<!-- src: P1005-06 -->
接下来，通过 `PAGEOUTRUN` 事件值记录间接回收正在发生。

<!-- src: P1005-07 -->
随后统计节点中发生水位线提升的内存区，将提升的总页数汇总到 `nr_boost_reclaim`，并把各内存区的提升量存入局部数组 `zone_boosts`。

<!-- src: P1005-08 -->
当迁移类型碎片化发生时，就会执行内存区水位线提升，在各条水位线上增加固定量。

<!-- src: P1005-09 -->
迁移类型见第 2 章第 2.5 节。概括地说，它是物理内存页的一项属性，用于决定内存是否可移动。这样，我们可以把可移动内存与不可移动内存（即内核分配使用的内存）分开维护，以防二者交错导致碎片化，进而无法释放高阶页簇。

<!-- src: P1005-10 -->
不过，当找不到所需迁移类型的内存时，我们会从其他迁移类型的页块“窃取”内存（第 2 章亦有讨论；概括地说，页块是阶数为 `pageblock_order` 的物理连续内存块，x86-64 上为阶数 9）。

<!-- src: P1005-11a -->
这在 `steal_suitable_fallback()` 中完成（见第 2 章第 2.8.6 节清单 2-68）。一旦发生这种情况，我们希望尽快消除碎片化，因此要提高每条水位线

<!-- page: 1006 -->

<!-- src: P1006-01b -->
固定的页数，由 `boost_watermark()` 完成；每次最多提升一个页块的大小。

<!-- src: P1006-02 -->
这样做时，物理页分配路径上的 `rmqueue()` 会主动唤醒该节点的 `kswapd`（见第 2 章第 2.8.3 节清单 2-60）。

<!-- src: P1006-03 -->
这样做是为了防止其他迁移类型的页块继续受到侵占，从而减少由此产生的碎片化。

<!-- src: P1006-04 -->
如果节点已平衡、原本不需要回收，我们就利用这整个过程中收集的信息，判断是否仍应执行间接回收，专门释放内存以避免进一步窃取其他迁移类型的页块。

<!-- src: P1006-05 -->
如果节点不平衡，就忽略内存区水位线提升，按常规方式回收。

<!-- src: P1006-06 -->
建立上述状态后，我们继续执行回收，如清单 11-33 所示。

<!-- src: P1006-07a -->
```c
4184 restart:
4185          set_reclaim_active(pgdat, highest_zoneidx);
4186          sc.priority = DEF_PRIORITY;
4187          do {
4188                  unsigned long nr_reclaimed = sc.nr_reclaimed;
4189                  bool raise_priority = true;
4190                  bool balanced;
4191                  bool ret;
4192
4193                  sc.reclaim_idx = highest_zoneidx;
...
4216                  /*
4217                   * If the pgdat is imbalanced then ignore boosting and preserve
4218                   * the watermarks for a later time and restart. Note that the
4219                   * zone watermarks will be still reset at the end of balancing
4220                   * on the grounds that the normal reclaim should be enough to
4221                   * re-evaluate if boosting is required when kswapd next wakes.
4222                   */
4223                  balanced = pgdat_balanced(pgdat, sc.order, highest_zoneidx);
4224                  if (!balanced && nr_boost_reclaim) {
4225                          nr_boost_reclaim = 0;
4226                          goto restart;
4227                  }
4228
4229                  /*
4230                   * If boosting is not active then only reclaim if there are no
4231                   * eligible zones. Note that sc.reclaim_idx is not used as
4232                   * buffer_heads_over_limit may have adjusted it.
4233                   */
4234                  if (!nr_boost_reclaim && balanced)
4235                          goto out;
4236
```

<!-- page: 1007 -->

<!-- src: P1007-01b -->
```c
4237                  /* Limit the priority of boosting to avoid reclaim writeback */
4238                  if (nr_boost_reclaim && sc.priority == DEF_PRIORITY - 2)
4239                          raise_priority = false;
4240
4241                  /*
4242                   * Do not writeback or swap pages for boosted reclaim. The
4243                   * intent is to relieve pressure not issue sub-optimal IO
4244                   * from reclaim context. If no pages are reclaimed, the
4245                   * reclaim will be aborted.
4246                   */
4247                  sc.may_writepage = !laptop_mode && !nr_boost_reclaim;
4248                  sc.may_swap = !nr_boost_reclaim;
4249
4250                  /*
4251                   * Do some background aging of the anon list, to give
4252                   * pages a chance to be referenced before reclaiming. All
4253                   * pages are rotated regardless of classzone as this is
4254                   * about consistent aging.
4255                   */
4256                  age_active_anon(pgdat, &sc);
4257
4258                  /*
4259                   * If we're getting trouble reclaiming, start doing writepage
4260                   * even in laptop mode.
4261                   */
4262                  if (sc.priority < DEF_PRIORITY - 2)
4263                          sc.may_writepage = 1;
...
4272                  /*
4273                   * There should be no need to raise the scanning priority if
4274                   * enough pages are already being scanned that that high
4275                   * watermark would be met at 100% efficiency.
4276                   */
4277                  if (kswapd_shrink_node(pgdat, &sc))
4278                          raise_priority = false;
4279
4280                  /*
4281                   * If the low watermark is met there is no need for processes
4282                   * to be throttled on pfmemalloc_wait as they should not be
4283                   * able to safely make forward progress. Wake them
4284                   */
4285                  if (waitqueue_active(&pgdat->pfmemalloc_wait) &&
4286                                  allow_direct_reclaim(pgdat))
4287                          wake_up_all(&pgdat->pfmemalloc_wait);
4288
4289                  /* Check if kswapd should be suspending */
```

<!-- page: 1008 -->

<!-- src: P1008-01c -->
```c
...
4293                  if (ret || kthread_should_stop())
4294                          break;
4295
4296                  /*
4297                   * Raise priority if scanning rate is too low or there was no
4298                   * progress in reclaiming pages
4299                   */
4300                  nr_reclaimed = sc.nr_reclaimed - nr_reclaimed;
4301                  nr_boost_reclaim -= min(nr_boost_reclaim, nr_reclaimed);
4302
4303                  /*
4304                   * If reclaim made no progress for a boost, stop reclaim as
4305                   * IO cannot be queued and it could be an infinite loop in
4306                   * extreme circumstances.
4307                   */
4308                  if (nr_boost_reclaim && !nr_reclaimed)
4309                          break;
4310
4311                  if (raise_priority || !nr_reclaimed)
4312                          sc.priority--;
4313          } while (sc.priority >= 1);
```

<!-- src: P1008-02 -->
清单 11-33：`mm/vmscan.c`：`balance_pgdat()` 核心回收

<!-- src: P1008-03 -->
首先通过 `set_reclaim_active()`，为从最低内存区到可供分配的最高内存区设置 `ZONE_RECLAIM_ACTIVE` 标志。

<!-- src: P1008-04 -->
这样便逐个记录了可能用于分配的内存区正在进行间接回收，让内核的其他部分能够跟踪此状态。

<!-- src: P1008-05 -->
把 `struct scan_control->priority` 设为 `DEF_PRIORITY`。它规定回收时应检查多少 LRU 向量内容，以移位数表示；`DEF_PRIORITY` 硬编码为 12，意味着应检查 `lru_vec_size >> 12` 个页簇。

<!-- src: P1008-06 -->
然后进入核心回收循环。我们反复尝试在该节点上回收，并在未回收任何页，或者 `raise_priority` 被清除时，逐渐提高优先级。`raise_priority` 在每轮循环重新设为 `true`，只有回收释放了足够多的页、预计很快就能退出循环，或者因内存区水位线提升而进行的回收跨越了过多优先级时，才会清除。下面会分别考察这两种情况。

<!-- src: P1008-07 -->
首先通过 `pgdat_balanced()` 判断节点是否平衡（见清单 11-31）。

<!-- src: P1008-08 -->
如清单 11-32 下方的讨论所述，实际上我们把内存区水位线提升视为一种单独的间接回收模式：只有节点已经平衡时才执行这种模式专属的逻辑；若是如此，就把 `nr_boost_reclaim` 重置为零并重新开始循环。

<!-- src: P1008-09 -->
另一方面，如果 `pgdat_balanced()` 表明节点已平衡，且无需考虑内存区水位线提升，就说明目标已经达成，退出循环。

<!-- page: 1009 -->

<!-- src: P1009-01 -->
无论节点尚未平衡，还是正在考虑内存区水位线提升，循环中余下的逻辑都会执行。

<!-- src: P1009-02 -->
如果处于内存区水位线提升的间接回收模式，就确保优先级数值不降至 `DEF_PRIORITY - 2` 以下（要记住，优先级数值越低，考察的页簇越多）；因此，此时禁止继续提高回收强度（即每轮循环递减 `struct scan_control->priority`）。

<!-- src: P1009-03 -->
是否允许在回收期间回写脏页，由 `struct scan_control->may_writepage` 决定：必须既未启用笔记本电脑模式（该模式为了避免旋转介质启动，会在回收期间避免回写），又未处于内存区水位线提升模式；在后者中，回写只会拖慢为避免页块碎片化而尽快释放内存的过程。

<!-- src: P1009-04 -->
同理，如果处于内存区水位线提升模式，也会清除 `struct scan_control->may_swap`，避免将页换出到磁盘。

<!-- src: P1009-05 -->
随后，通过 `age_active_anon()` 轮转最多 `SWAP_CLUSTER_MAX` 个匿名页（硬编码为 32 个）。该函数对活跃链表中的页簇“老化”；如果 `inactive_is_low()` 表明非活跃匿名链表太小，就把它们移到非活跃链表（见第 11.5.3 节清单 11-42）。

<!-- src: P1009-06 -->
这一老化最终由 `shrink_active_list()` 执行；我们将在清单 11-56 和第 ?? 节详细考察它。

<!-- src: P1009-07 -->
**注意** 我们特别注意对活跃匿名 LRU 向量进行后台老化，以确保链表中保留足够多的页簇，让匿名页簇有机会在逐出前被再次引用。此外，通常我们也比逐出文件后备页簇更不愿意逐出匿名页簇（考虑 `cachet rim mode`）；因此还必须确保匿名页簇持续、均匀地老化。

<!-- src: P1009-08 -->
接下来，与直接回收（见第 11.3 节）一样，如果回收遇到困难，表现为已经进入第三轮或更低优先级的循环，就应覆盖笔记本电脑模式，允许在回收期间回写脏页。注意，这不影响内存区水位线提升模式，因为在这种情况下，我们已明确禁止优先级强度越过这一层级。

<!-- src: P1009-09 -->
完成所有状态设置后，就可以通过 `kswapd_shrink_node()` 真正执行回收；稍后将在清单 11-35 中考察它。

<!-- src: P1009-10 -->
该函数的返回值表示是否至少扫描了请求的页数。如果是，就无需提高回收强度（而应在下次检查节点是否平衡时直接退出）；否则就应提高。

<!-- src: P1009-11 -->
当然，分配进程可能在回收后立即使节点重新失衡。不过，既然在当前优先级下取得了不错的回收效果，合理的做法是直接再试一次，避免不必要地遍历更多页簇。

<!-- src: P1009-12a -->
接下来，考虑当前受到直接回收限速的线程（见第 11.6.2 节）。它们正在等待

<!-- page: 1010 -->

<!-- src: P1010-01b -->
`struct pglist_data->pfmemalloc_wait` 等待队列，所以我们检查是否有等待者，然后通过 `allow_direct_reclaim()` 检查是否已释放足够多的内存，能为落后的直接回收提供充足的储备内存并将它唤醒（见第 11.6.2 节清单 11-79）。

<!-- src: P1010-02 -->
如果满足条件，就唤醒所有睡眠线程，让它们恢复直接回收。

<!-- src: P1010-03 -->
此时，通过 `kthread_should_stop()` 检查内核线程是否以某种方式被终止，并作相应处理。

<!-- src: P1010-04 -->
然后，计算 `struct scan_control->nr_reclaimed` 中的已回收页数（最终由 `kswapd_shrink_node()` 调用的回收机制设置，见清单 11-35）与循环开始时保存在 `nr_reclaimed` 中的旧回收页数之间的差值。

<!-- src: P1010-05 -->
在内存区水位线提升模式下，目标是回收至少与提升总页数相等的页数；因此，从用于判断该模式是否应继续的 `nr_boost_reclaim` 中，扣除已回收页数。

<!-- src: P1010-06 -->
如果它降为零，且节点在其他方面已平衡，下一轮循环就会退出间接回收。

<!-- src: P1010-07 -->
如果处于水位线提升模式而一页也未回收，就直接中止。因为此时可能需要 I/O，但我们不允许执行 I/O，否则可能一直循环下去。

<!-- src: P1010-08 -->
接下来，如讨论开头所述，如果 `raise_priority` 未被清除（它在每轮循环开始时重置为 `true`），或者没有回收任何页，就递减优先级数值；后一种情况说明没有取得进展，因此提高回收强度是合理的。

<!-- src: P1010-09 -->
注意，只要 `struct scan_control->priority` 大于或等于 1，循环就会继续，也就是说最多扫描一半的可用页簇。

<!-- src: P1010-10 -->
循环结束后，还要做一些收尾工作，见清单 11-34。

<!-- src: P1010-11a -->
```c
4315          if (!sc.nr_reclaimed)
4316                  pgdat->kswapd_failures++;
4317
4318 out:
4319          clear_reclaim_active(pgdat, highest_zoneidx);
4320
4321          /* If reclaim was boosted, account for the reclaim done in this pass */
4322          if (boosted) {
4323                  unsigned long flags;
4324
4325                  for (i = 0; i <= highest_zoneidx; i++) {
4326                          if (!zone_boosts[i])
4327                                  continue;
4328
4329                          /* Increments are under the zone lock */
4330                          zone = pgdat->node_zones + i;
4331                          spin_lock_irqsave(&zone->lock, flags);
```

<!-- page: 1011 -->

<!-- src: P1011-01b -->
```c
4332                          zone->watermark_boost -= min(zone->watermark_boost, zone_boosts[i]);
4333                          spin_unlock_irqrestore(&zone->lock, flags);
4334                  }
4335
4336                  /*
4337                   * As there is now likely space, wakeup kcompact to defragment
4338                   * pageblocks.
4339                   */
4340                  wakeup_kcompactd(pgdat, pageblock_order, highest_zoneidx);
4341          }
...
4343          snapshot_refaults(NULL, pgdat);
...
4346          set_task_reclaim_state(current, NULL);
4347
4348          /*
4349           * Return the order kswapd stopped reclaiming at as
4350           * prepare_kswapd_sleep() takes it into account. If another caller
4351           * entered the allocator slow path while kswapd was awake, order will
4352           * remain at the higher level.
4353           */
4354          return sc.order;
4355 }
```

<!-- src: P1011-02 -->
清单 11-34：`mm/vmscan.c`：`balance_pgdat()` 回收后收尾工作

<!-- src: P1011-03 -->
主回收循环结束后，执行清单 11-34 所示的最后几项收尾工作。

<!-- src: P1011-04 -->
首先查看 `struct scan_control->nr_reclaimed`，判断是否回收了页。如果没有，说明未取得向前进展，这次 `kswapd` 调用徒劳且失败，因此递增 `struct pglist_data->kswapd_failures` 计数器。

<!-- src: P1011-05 -->
这有助于识别间接回收根本无助于改善情况的无望情形。

<!-- src: P1011-06 -->
检查之后，通过 `clear_reclaim_active()` 清除从最低内存区到可供分配的最高内存区的 `ZONE_RECLAIM_ACTIVE` 标志。

<!-- src: P1011-07 -->
这表明这些内存区已不再进行间接回收。接下来，如果执行过水位线提升回收，就从每个曾提升水位线的内存区减去提升量，最多减去该内存区最初提升的数值，同时确保结果不会低于零。

<!-- src: P1011-08 -->
无论是否取得进展，都会这样做；因此，水位线提升只持续一次间接回收过程。

<!-- src: P1011-09 -->
同样，也会趁此唤醒内存紧缩内核线程 `kcompactd`，通过内存紧缩消除碎片化，因为此时这项尝试更可能奏效。相关讨论不在本书范围内。

<!-- page: 1012 -->

<!-- src: P1012-01 -->
处理完水位线提升情况后，调用 `snapshot_refaults()`（见清单 11-38），保存该节点当前的“重新缺页”统计数据。其用途见第 11.5.2 节及清单 11-41 附近的讨论。

<!-- src: P1012-02 -->
随后，清除 `struct task_struct` 中的回收状态字段，返回 `kswapd` 停止回收时的阶数，供 `kswapd()` 考虑（见清单 11-26）。实际回收最终由 `kswapd_shrink_node()` 执行；清单 11-35 展示了它。

<!-- src: P1012-03a -->
```c
4058 /*
4059  * kswapd shrinks a node of pages that are at or below the highest usable
4060  * zone that is currently unbalanced.
4061  *
4062  * Returns true if kswapd scanned at least the requested number of pages to
4063  * reclaim or if the lack of progress was due to pages under writeback.
4064  * This is used to determine if the scanning priority needs to be raised.
4065  */
4066 static bool kswapd_shrink_node(pg_data_t *pgdat,
4067                                 struct scan_control *sc)
4068 {
4069          struct zone *zone;
4070          int z;
4071
4072          /* Reclaim a number of pages proportional to the number of zones */
4073          sc->nr_to_reclaim = 0;
4074          for (z = 0; z <= sc->reclaim_idx; z++) {
4075                  zone = pgdat->node_zones + z;
4076                  if (!managed_zone(zone))
4077                          continue;
4078
4079                  sc->nr_to_reclaim += max(high_wmark_pages(zone), SWAP_CLUSTER_MAX);
4080          }
4081
4082          /*
4083           * Historically care was taken to put equal pressure on all zones but
4084           * now pressure is applied based on node LRU order.
4085           */
4086          shrink_node(pgdat, sc);
4087
4088          /*
4089           * Fragmentation may mean that the system cannot be rebalanced for
4090           * high-order allocations. If twice the allocation size has been
4091           * reclaimed then recheck watermarks only at order-0 to prevent
4092           * excessive reclaim. Assume that a process requested a high-order
4093           * can direct reclaim/compact.
4094           */
```

<!-- page: 1013 -->

<!-- src: P1013-01b -->
```c
4095          if (sc->order && sc->nr_reclaimed >= compact_gap(sc->order))
4096                  sc->order = 0;
4097
4098          return sc->nr_scanned >= sc->nr_to_reclaim;
4099 }
```

<!-- src: P1013-02 -->
清单 11-35：`mm/vmscan.c`：`kswapd_shrink_node()`

<!-- src: P1013-03 -->
`kswapd_shrink_node()` 首先要完成一项重要任务：确定总共应尝试回收多少页。

<!-- src: P1013-04 -->
它采取保守做法：对于 `struct scan_control->reclaim_idx` 所确定的每个可能用于分配的内存区，尝试回收与该区高水位线相等的页数。

<!-- src: P1013-05 -->
每种情况下，都以 `SWAP_CLUSTER_MAX` 作为尝试回收页数的下限，这与它作为整个回收机制中操作最小粒度的作用一致。

<!-- src: P1013-06 -->
最后，通过核心回收机制的入口 `shrink_node()` 执行实际回收；我们将在第 11.5 节清单 11-40 考察它。回收结束后，要谨慎决定是否继续尝试高阶回收，因为它比低阶回收更容易失败。

<!-- src: P1013-07 -->
因此，通过 `compact_gap()` 估计内存紧缩可能释放多少页——该值等于所请求页簇阶数所对应页数的两倍。如果至少已回收这么多页，就认为可以安全地将回收阶数重置为零。

<!-- src: P1013-08 -->
最后返回一个布尔值，表明扫描页数是否至少达到了请求回收的页数，供 `balance_pgdat()` 判断是否应提高回收强度（如清单 11-33 所示）。

<!-- src: P1013-09 -->
## 11.5 内存回收机制

<!-- src: P1013-10; original figure and labels preserved in PDF snapshot -->
![图 11-11 原书图：核心回收机制代码路径](../images/page-1013-vector-snapshot.png)

<!-- src: P1013-11 -->
图 11-11：核心回收机制代码路径

<!-- page: 1014 -->

<!-- src: P1014-01 -->
**注意** 图 11-11 中的某些函数也可能由其他代码路径调用；不过图中展示的是回收通常采用的路径。

<!-- src: P1014-02 -->
直接回收（见第 11.3 节）和间接回收（见第 11.4 节）外围的逻辑，决定如何调用回收、调用多少次以及使用什么优先级；“回收机制”则是实际执行回收的核心组件。

<!-- src: P1014-03 -->
与许多内核功能一样，它被抽象为一系列越来越具体的函数。每一阶段的回收操作都描述为“缩减”内存，处理粒度逐步变细。

<!-- src: P1014-04 -->
首先通过 `shrink_node()` 缩减整个节点（见清单 11-40），将在第 11.5.3 节考察。

<!-- src: P1014-05 -->
接下来，通过 `shrink_lruvec()` 缩减节点中包含的 LRU 向量（LRU 向量详见第 11.2 节），见清单 11-51；将在第 11.5.5 节考察。

<!-- src: P1014-06 -->
再通过 `shrink_list()` 缩减每条 LRU 向量（见清单 11-55），将在第 11.5.6 节考察。此时，我们可能通过 `shrink_active_list()` 缩减活跃链表（即使页簇降级，见清单 11-56），也可能通过 `shrink_inactive_list()` 缩减非活跃链表（见清单 11-61）；后者最终调用 `shrink_page_list()`（见清单 11-63），真正执行页簇回收。

<!-- src: P1014-07 -->
我们将在第 11.5.7 节考察活跃 LRU 向量的缩减（即页簇降级），在第 11.5.9 节考察非活跃 LRU 向量的缩减；后者执行实际回收。

<!-- src: P1014-08 -->
首先，在第 11.5.1 节考察贯穿回收代码的 `struct scan_control` 对象（见清单 11-36）。

<!-- src: P1014-09 -->
### 11.5.1 扫描控制对象

<!-- src: P1014-10 -->
如第 11.4 节和第 11.3 节所述，回收机制由 `struct scan_control` 对象配置。

<!-- src: P1014-11 -->
这个数据结构包含许多标志（以位字段定义）；为清楚起见，我们将其数据字段与标志字段分开考察，先看清单 11-36 中的数据字段（省略范围外的 cgroup 字段）。

<!-- src: P1014-12a -->
```c
66  struct scan_control {
67          /* How many pages shrink_list() should reclaim */
68          unsigned long nr_to_reclaim;
69
70          /*
71           * Nodemask of nodes allowed by the caller. If NULL, all nodes
72           * are scanned.
73           */
74          nodemask_t      *nodemask;
...
82          /*
83           * Scan pressure balancing between anon and file LRUs
```

<!-- page: 1015 -->

<!-- src: P1015-01b -->
```c
84           */
85          unsigned long   anon_cost;
86          unsigned long   file_cost;
...
132          /* Allocation order */
133          s8 order;
134
135          /* Scan (total_size >> priority) pages at once */
136          s8 priority;
137
138          /* The highest zone to isolate pages for reclaim from */
139          s8 reclaim_idx;
140
141          /* This context's GFP mask */
142          gfp_t gfp_mask;
143
144          /* Incremented by the number of inactive pages that were scanned */
145          unsigned long nr_scanned;
146
147          /* Number of pages freed so far during a call to shrink_zones() */
148          unsigned long nr_reclaimed;
149
150          struct {
151                  unsigned int dirty;
152                  unsigned int unqueued_dirty;
153                  unsigned int congested;
154                  unsigned int writeback;
155                  unsigned int immediate;
156                  unsigned int file_taken;
157                  unsigned int taken;
158          } nr;
159
160          /* for recording the reclaimed slab by now */
161          struct reclaim_state reclaim_state;
162  };
```

<!-- src: P1015-02 -->
清单 11-36：`mm/vmscan.c`：`struct scan_control` 数据字段

<!-- src: P1015-03 -->
下面逐个考察清单 11-36 所示字段：

<!-- src: P1015-04 -->
- `nr_to_reclaim`：由调用者设置，指定尝试回收的基本页数量。

<!-- src: P1015-05 -->
- `nodemask`：由调用者设置，指定可供考虑回收的节点。

<!-- src: P1015-06a -->
- `anon_cost`：在 `shrink_node()` 中设置（见清单 11-40），表示相对于文件后备页簇，回收匿名页簇的代价。这个相对代价由工作集逻辑确定；该逻辑检查先前回收的页簇是否很快再次发生“重新缺页”。详细讨论

<!-- page: 1016 -->

<!-- src: P1016-01b -->
不在本书讨论范围内。不过，匿名页簇与文件后备页簇的代价都保存在 `struct lruvec` 字段中，由 `lru_note_cost()` 及调用它的 `lru_note_cost_folio()` 计算，而工作集逻辑中的 `workingset_refault()` 会触发这些函数。`shrink_node()` 只是根据 `struct lruvec` 的值设置 `anon_cost` 和 `file_cost` 字段。更多信息见第 11.5.2 节。

<!-- src: P1016-02 -->
- `file_cost`：在 `shrink_node()` 中设置（见清单 11-40），表示相对于匿名页簇，回收文件后备页簇的代价。参见 `anon_cost` 条目。

<!-- src: P1016-03 -->
- `order`：由调用者设置，指定触发回收的分配阶数。

<!-- src: P1016-04 -->
- `priority`：由调用者设置，指定本轮回收应考察的页数。它以右移位数表示，通常从 `DEF_PRIORITY`（硬编码为 12）开始。例如，右移 12 位意味着考察 LRU 向量内容的 1/4096（LRU 向量详见第 11.2 节）。

<!-- src: P1016-05 -->
- `reclaim_idx`：由调用者设置，指定分配失败时可使用的最高内存区索引。

<!-- src: P1016-06 -->
- `gfp_mask`：由调用者设置，指定失败分配的获取空闲页（GFP）标志掩码，因而也指定这次分配受到的限制。

<!-- src: P1016-07 -->
- `nr_scanned`：由回收机制设置，记录回收过程中扫描（即检查）的基本页数。

<!-- src: P1016-08 -->
- `nr_reclaimed`：由回收机制设置，记录回收并因此释放的基本页数。

<!-- src: P1016-09 -->
- `nr.dirty`：由回收机制设置，汇总 `struct reclaim_state->nr_dirty` 计数，表示已扫描页簇中处于脏状态（设置 `PG_dirty`）或正在回写（设置 `PG_writeback`）的基本页数。

<!-- src: P1016-10 -->
- `nr.unqueued_dirty`：由回收机制设置，汇总 `struct reclaim_state->nr_unqueued_dirty` 计数，表示已扫描页簇中处于脏状态（设置 `PG_dirty`）、但尚未进入回写（未设置 `PG_writeback`）的基本页数。

<!-- src: P1016-11 -->
- `nr.congested`：由回收机制设置，汇总 `struct reclaim_state->nr_congested` 计数，表示已扫描页簇中同时设置 `PG_writeback` 和 `PG_reclaim` 的基本页数；这说明这些页至少又经历了一轮回收，但回写仍未完成，表明正在回收的页簇发生了回写拥塞。

<!-- src: P1016-12 -->
- `nr.writeback`：由回收机制设置，汇总 `struct reclaim_state->nr_writeback` 计数，表示回收时正在回写（设置 `PG_writeback`）的已扫描页簇基本页数，但不包括标记为“立即”的页（见 `nr.immediate`）。

<!-- page: 1017 -->

<!-- src: P1017-01 -->
- `nr.immediate`：由回收机制设置，汇总 `struct reclaim_state->nr_immediate` 计数，表示正在回写（设置 `PG_writeback`）、由 `kswapd` 扫描且同时设置 `PG_reclaim` 的文件后备页簇基本页数。这表明它们在回收过程中反复周转，而我们已经判定回写过量，表现为节点设置了 `PGDAT_WRITEBACK` 标志（详见清单 11-44 所考察的 `shrink_node()` 部分附近的讨论）。

<!-- src: P1017-02 -->
- `nr.file_taken`：由回收机制设置，表示已从 LRU 链表隔离以供回收的文件后备页簇基本页数（隔离由 `isolate_lru_pages()` 完成，见清单 11-57）。

<!-- src: P1017-03 -->
- `nr.taken`：由回收机制设置，表示已从 LRU 链表隔离以供回收的全部页簇基本页数（隔离由 `isolate_lru_pages()` 完成，见清单 11-57）。

<!-- src: P1017-04 -->
- `reclaim_state`：由回收机制设置，记录 slab 分配器成功释放内存后更新的 slab 专属状态。

<!-- src: P1017-05 -->
清单 11-37 展示了 `struct scan_control` 中的标志字段（省略范围外的 cgroup、电源管理和 NUMA 降级标志）。

<!-- src: P1017-06a -->
```c
66  struct scan_control {
...
88          /* Can active pages be deactivated as part of reclaim? */
89  #define DEACTIVATE_ANON 1
90  #define DEACTIVATE_FILE 2
91          unsigned int may_deactivate:2;
92          unsigned int force_deactivate:1;
93          unsigned int skipped_deactivate:1;
94
95          /* Writepage batching in laptop mode; RECLAIM_WRITE */
96          unsigned int may_writepage:1;
97
98          /* Can mapped pages be reclaimed? */
99          unsigned int may_unmap:1;
100
101          /* Can pages be swapped as part of reclaim? */
102          unsigned int may_swap:1;
...
121          /* One of the zones is ready for compaction */
122          unsigned int compaction_ready:1;
123
124          /* There is easily reclaimable cold cache in the current node */
125          unsigned int cache_trim_mode:1;
126
127          /* The file pages on the current node are dangerously low */
128          unsigned int file_is_tiny:1;
```

<!-- page: 1018 -->

<!-- src: P1018-01b -->
```c
...
162  };
```

<!-- src: P1018-02 -->
清单 11-37：`mm/vmscan.c`：`struct scan_control` 标志字段

<!-- src: P1018-03 -->
这些字段都使用 C 位字段语法：冒号后的数字定义各字段占用的位数。

<!-- src: P1018-04 -->
下面逐个考察清单 11-37 所示字段：

<!-- src: P1018-05 -->
- `may_deactivate`：在 `shrink_node()` 中设置（见清单 11-40），决定回收是否可以处理活跃 LRU 向量（活跃与非活跃 LRU 向量详见第 11.2 节）；也就是 `shrink_list()`（见清单 11-55）能否调用 `shrink_active_list()`（见清单 11-56）。匿名页簇和文件后备页簇分别有 `DEACTIVATE_ANON` 和 `DEACTIVATE_FILE` 标志。

<!-- src: P1018-06 -->
- `force_deactivate`：作为直接回收的一部分，在 `do_try_to_free_pages()` 中设置（见清单 11-20）；强制让文件后备页簇和匿名页簇降级。发生跳过降级的情况之后设置它，以确保执行这两类回收。

<!-- src: P1018-07 -->
- `skipped_deactivate`：在 `shrink_node()` 中设置（见清单 11-40），表示 `force_deactivate` 已设置，因此 `shrink_list()`（见清单 11-55）没有调用 `shrink_active_list()`（见清单 11-56）。

<!-- src: P1018-08 -->
- `may_writepage`：由调用者设置，指定回收过程中能否将脏页簇写回磁盘；核心函数 `shrink_page_list()` 会检查它。

<!-- src: P1018-09 -->
- `may_swap`：由调用者设置，指定回收过程中能否将页簇换出到磁盘。

<!-- src: P1018-10 -->
- `compaction_ready`：供直接回收使用，表示应优先进行内存紧缩而非回收。它在 `shrink_zones()` 中设置（见清单 11-21），由 `compaction_ready()` 判断是否适用，并由 `do_try_to_free_pages()` 检查（见清单 11-20）；如果设置，后者就中止回收，让位于内存紧缩。

<!-- src: P1018-11 -->
- `cache_trim_mode`：在 `shrink_node()` 中设置（见清单 11-40），表示文件后备页簇不允许降级、且 LRU 向量中存在大量非活跃文件后备页簇时，只考虑回收文件后备页簇。

<!-- src: P1018-12 -->
- `file_is_tiny`：在 `shrink_node()` 中设置（见清单 11-40），表示存在大量待回收的匿名页簇、匿名页簇不允许降级，而且即使释放所有文件后备页簇，也不足以满足间接回收：待回收文件后备页簇的基本页数与空闲文件后备页簇之和，低于节点各内存区高水位线的总和。在这种情况下，只扫描匿名页簇。

<!-- page: 1019 -->

<!-- src: P1019-01 -->
由 `struct scan_control` 控制、同时由直接回收和间接回收调用的回收过程，从 `shrink_node()` 开始（见清单 11-40），随后沿图 11-11 所示代码路径进行。

<!-- src: P1019-02 -->
### 11.5.2 工作集简述

<!-- src: P1019-03 -->
内核工作集功能的详细说明不在本书讨论范围内，不过它提供的数据是回收决策的重要依据，因此有必要概述工作集是什么，以及这些数据如何得出。

<!-- src: P1019-04 -->
进程的工作集，是它在任一时刻正常运行所需的内存范围，也就是该进程正在使用的页簇。

<!-- src: P1019-05 -->
我们还可以把这个定义扩展到整个系统，即某一时刻所有进程正在使用的内存。从回收的角度看，工作集的重要问题是：我们是否正在使工作集中的页簇反复“抖动”？

<!-- src: P1019-06 -->
这里的抖动，是指页簇反复被使用，却也反复被回收；也就是回收后很快再次发生缺页（称为“重新缺页”）。

<!-- src: P1019-07 -->
“重新缺页距离”等于一个页簇从逐出到重新缺页之间，在非活跃链表中扫描的页簇数量，在这里至关重要。图 11-12 展示了这个概念。

<!-- src: P1019-08; original figure and labels preserved in PDF snapshot -->
![图 11-12 原书图：重新缺页距离示例](../images/page-1019-vector-snapshot.png)

<!-- src: P1019-09 -->
图 11-12：重新缺页距离示例

<!-- src: P1019-10 -->
在图 11-12 中，我们考虑回收最左侧的页簇（它位于非活跃链表尾部）。

<!-- src: P1019-11 -->
如果重新缺页距离小于非活跃与活跃链表的页簇总数，那么假如当初激活了这个页簇，它本不会被回收，自然也不会重新缺页。图中的实线箭头表示这种情况。

<!-- src: P1019-12 -->
但如果重新缺页距离大于非活跃和活跃链表长度之和，也就是整个回收缓存的容量，就无法阻止抖动：用户试图使用的内存多于系统实际拥有的内存（图中虚线表示这种情况）。

<!-- src: P1019-13 -->
这正是该信息发挥关键作用的地方：如果前一种情况下发生抖动，工作集逻辑就会激活重新缺页的页簇，使它及时获得引用，以免再次被回收。

<!-- src: P1019-14 -->
然而，这也意味着活跃链表中的其他页簇或许停留得过久；无论如何，都应从活跃链表中降级一些页簇，为新提升的页簇腾出位置。

<!-- page: 1020 -->

<!-- src: P1020-01 -->
如果错误地降级了某个随后又重新缺页的页簇，这一机制也会纠正局面，因此这样做是安全的。

<!-- src: P1020-02 -->
总的来说，我们可以利用这些信息，在从活跃链表降级与从非活跃链表回收之间取得平衡；清单 11-41 附近的讨论会考察这一点。

<!-- src: P1020-03 -->
看其实际做法：无论是 `do_try_to_free_pages()` 中的直接回收（见清单 11-20），还是 `balance_pgdat()` 中的间接回收（见清单 11-34），都会在回收结束后调用 `snapshot_refaults()`。

<!-- src: P1020-04 -->
该函数为已激活的匿名页簇和文件后备页簇各自的重新缺页数量取快照。随后可以用快照数据判断自上次检查以来是否有更多页簇重新缺页，并在这种情况下缩减活跃链表。

<!-- src: P1020-05 -->
清单 11-38 展示了执行快照的 `snapshot_refaults()`。

<!-- src: P1020-06 -->
```c
3555 static void snapshot_refaults(struct mem_cgroup *target_memcg, pg_data_t *pgdat)
3556 {
3557          struct lruvec *target_lruvec;
3558          unsigned long refaults;
3559
3560          target_lruvec = mem_cgroup_lruvec(target_memcg, pgdat);
3561          refaults = lruvec_page_state(target_lruvec, WORKINGSET_ACTIVATE_ANON);
3562          target_lruvec->refaults[0] = refaults;
3563          refaults = lruvec_page_state(target_lruvec, WORKINGSET_ACTIVATE_FILE);
3564          target_lruvec->refaults[1] = refaults;
3565 }
```

<!-- src: P1020-07 -->
清单 11-38：`mm/vmscan.c`：`snapshot_refaults()`

<!-- src: P1020-08 -->
`snapshot_refaults()` 更新与指定节点关联的 `struct lruvec`（该类型详见第 11.2 节；cgroup 情况除外，相关讨论不在本书范围内）。

<!-- src: P1020-09 -->
它把当前匿名页簇重新缺页并激活的计数（归类为 `WORKINGSET_ACTIVATE_ANON`）存入 `struct lruvec->refaults[0]`，把当前文件后备页簇重新缺页并激活的计数（归类为 `WORKINGSET_ACTIVATE_FILE`）存入 `struct lruvec->refaults[1]`。

<!-- src: P1020-10 -->
#### 11.5.2.1 匿名页簇与文件后备页簇的重新缺页代价

<!-- src: P1020-11 -->
需要注意，重新缺页既可能发生在工作集变化时，也可能发生在工作集中已知的活跃页簇从活跃链表中被挤出、需要重新装入时。

<!-- src: P1020-12 -->
为了区分这两种情况，`shrink_active_list()`（见清单 11-56）会设置 `PG_workingset` 标志，并在页簇的整个生命周期内保留它，以表示该页簇至少曾经属于活跃 LRU。

<!-- src: P1020-13a -->
重新缺页时调用的 `workingset_refault()` 会注意到这一标志，并用它计算相对代价

<!-- page: 1021 -->

<!-- src: P1021-01b -->
，用于匿名页簇与文件后备页簇之间的比较，并分别存入 `struct lruvec->anon_cost` 和 `struct lruvec->file_cost`。

<!-- src: P1021-02 -->
如果与文件后备页簇相比，匿名页簇发生了大量重新缺页，也就是抖动，就应优先回收文件后备页簇；反之亦然。

<!-- src: P1021-03 -->
这由 `get_scan_count()` 计算；我们将在第 11.5.4 节清单 11-47 中考察。

<!-- src: P1021-04 -->
因此，每当曾经活跃的页簇重新缺页时，最终都会通过 `lru_note_cost()` 计入其代价；清单 11-39 展示了该函数。

<!-- src: P1021-05 -->
此外，如果一个脏页簇（无论是文件后备页簇，还是正在换出的匿名页簇）成功写出到磁盘，我们也假定它曾属于工作集，并相应计入代价。

<!-- src: P1021-06a -->
```c
298  void lru_note_cost(struct lruvec *lruvec, bool file, unsigned int nr_pages)
299  {
300          do {
301                  unsigned long lrusize;
302
303                  /*
304                   * Hold lruvec->lru_lock is safe here, since
305                   * 1) The pinned lruvec in reclaim, or
306                   * 2) From a pre-LRU page during refault (which also holds the
307                   *    rcu lock, so would be safe even if the page was on the LRU
308                   *    and could move simultaneously to a new lruvec).
309                   */
310                  spin_lock_irq(&lruvec->lru_lock);
311                  /* Record cost event */
312                  if (file)
313                          lruvec->file_cost += nr_pages;
314                  else
315                          lruvec->anon_cost += nr_pages;
316
317                  /*
318                   * Decay previous events
319                   *
320                   * Because workloads change over time (and to avoid
321                   * overflow) we keep these statistics as a floating
322                   * average, which ends up weighing recent refaults
323                   * more than old ones.
324                   */
325                  lrusize = lruvec_page_state(lruvec, NR_INACTIVE_ANON) +
326                            lruvec_page_state(lruvec, NR_ACTIVE_ANON) +
327                            lruvec_page_state(lruvec, NR_INACTIVE_FILE) +
328                            lruvec_page_state(lruvec, NR_ACTIVE_FILE);
329
330                  if (lruvec->file_cost + lruvec->anon_cost > lrusize / 4) {
```

<!-- page: 1022 -->

<!-- src: P1022-01b -->
```c
331                          lruvec->file_cost /= 2;
332                          lruvec->anon_cost /= 2;
333                  }
334                  spin_unlock_irq(&lruvec->lru_lock);
335          } while ((lruvec = parent_lruvec(lruvec)));
336  }
```

<!-- src: P1022-02 -->
清单 11-39：`mm/swap.c`：`lru_note_cost()`

<!-- src: P1022-03 -->
本书不讨论 cgroup 情况，因此不考察 `lru_note_cost()` 的外层循环。

<!-- src: P1022-04 -->
首先，把传给函数、以基本页数表示的文件页簇和匿名页簇代价分别累加。如果两者的总和超过 LRU 基本页总数的四分之一，就将它们分别减半，使数值衰减。

<!-- src: P1022-05 -->
这样既可以避免溢出，也能让最近发生的重新缺页比更早的事件具有更大权重。

<!-- src: P1022-06 -->
稍后在 `shrink_node()` 中，它们会被设置到 `struct scan_control->anon_cost` 与 `struct scan_control->file_cost` 字段，如清单 11-40 和第 11.5.3 节所示。

<!-- src: P1022-07 -->
### 11.5.3 缩减节点

<!-- src: P1022-08; original figure and labels preserved in PDF snapshot -->
![图 11-13 原书图：回收机制中的节点缩减代码路径](../images/page-1022-vector-snapshot.png)

<!-- src: P1022-09 -->
图 11-13：回收机制：缩减节点的代码路径

<!-- src: P1022-10 -->
所有回收调用共用的核心逻辑从 `shrink_node()` 开始；我们从清单 11-40 开始考察它（省略所有完全不在本书范围内的 cgroup 逻辑，以及显然不在范围内的电源管理处理）。

<!-- src: P1022-11 -->
图 11-14 展示了这个函数的逻辑。

<!-- page: 1023 -->

<!-- src: P1023-01; original figure and labels preserved in PDF snapshot -->
![图 11-14 原书图：shrink_node() 逻辑](../images/page-1023-vector-snapshot.png)

<!-- src: P1023-02 -->
图 11-14：`shrink_node()` 逻辑

<!-- page: 1024 -->

<!-- src: P1024-01 -->
我们从清单 11-40 开始考察 `shrink_node()`。

<!-- src: P1024-02 -->
```c
3194 static void shrink_node(pg_data_t *pgdat, struct scan_control *sc)
3195 {
3196          struct reclaim_state *reclaim_state = current->reclaim_state;
3197          unsigned long nr_reclaimed, nr_scanned;
3198          struct lruvec *target_lruvec;
3199          bool reclaimable = false;
3200          unsigned long file;
3201
3202          target_lruvec = mem_cgroup_lruvec(sc->target_mem_cgroup, pgdat);
3203
3204 again:
...
3211          memset(&sc->nr, 0, sizeof(sc->nr));
3212
3213          nr_reclaimed = sc->nr_reclaimed;
3214          nr_scanned = sc->nr_scanned;
3215
3216          /*
3217           * Determine the scan balance between anon and file LRUs.
3218           */
3219          spin_lock_irq(&target_lruvec->lru_lock);
3220          sc->anon_cost = target_lruvec->anon_cost;
3221          sc->file_cost = target_lruvec->file_cost;
3222          spin_unlock_irq(&target_lruvec->lru_lock);
```

<!-- src: P1024-03 -->
清单 11-40：`mm/vmscan.c`：`shrink_node()` 前置部分

<!-- src: P1024-04 -->
`shrink_node()` 首先建立一些局部状态，包括确定与当前 cgroup 或节点相关的 `struct lruvec`。

<!-- src: P1024-05 -->
本书不讨论 cgroup。不过这里的函数虽然引用了 cgroup 状态，却承担双重职责：禁用 cgroup 时，`struct lruvec`（该类型详见第 11.2 节）与节点关联，`mem_cgroup_lruvec()` 会处理两种情况。

<!-- src: P1024-06 -->
我们把 `struct scan_control->nr` 统计对象清零，再保存到目前为止已扫描和已回收的基本页数的局部副本。

<!-- src: P1024-07 -->
最后，取得与匿名页簇回收和文件页簇回收相关的代价值（如何计算见第 11.5.2 节）。我们将在引用这些值的函数中考察它们的用途。

<!-- src: P1024-08 -->
初始化完成后，接下来判断是否应进行匿名页簇与文件后备页簇的降级，见清单 11-41。

<!-- src: P1024-09a -->
```c
3224          /*
3225           * Target desirable inactive:active list ratios for the anon
3226           * and file LRU lists.
```

<!-- page: 1025 -->

<!-- src: P1025-01b -->
```c
3227           */
3228          if (!sc->force_deactivate) {
3229                  unsigned long refaults;
3230
3231                  refaults = lruvec_page_state(target_lruvec,
3232                                  WORKINGSET_ACTIVATE_ANON);
3233                  if (refaults != target_lruvec->refaults[0] ||
3234                          inactive_is_low(target_lruvec, LRU_INACTIVE_ANON))
3235                          sc->may_deactivate |= DEACTIVATE_ANON;
3236                  else
3237                          sc->may_deactivate &= ~DEACTIVATE_ANON;
3238
3239                  /*
3240                   * When refaults are being observed, it means a new
3241                   * workingset is being established. Deactivate to get
3242                   * rid of any stale active pages quickly.
3243                   */
3244                  refaults = lruvec_page_state(target_lruvec,
3245                                  WORKINGSET_ACTIVATE_FILE);
3246                  if (refaults != target_lruvec->refaults[1] ||
3247                      inactive_is_low(target_lruvec, LRU_INACTIVE_FILE))
3248                          sc->may_deactivate |= DEACTIVATE_FILE;
3249                  else
3250                          sc->may_deactivate &= ~DEACTIVATE_FILE;
3251          } else
3252                  sc->may_deactivate = DEACTIVATE_ANON | DEACTIVATE_FILE;
```

<!-- src: P1025-02 -->
清单 11-41：`mm/vmscan.c`：`shrink_node()` 活跃／非活跃比例逻辑

<!-- src: P1025-03 -->
`shrink_node()` 中处理活跃／非活跃比例的逻辑（见清单 11-41），首先检查 `struct scan_control->force_deactivate` 是否已设置。直接回收中的 `do_try_to_free_pages()` 会在此前跳过降级时设置它。

<!-- src: P1025-04 -->
否则，检查当前已激活、又发生重新缺页的匿名页簇和文件后备页簇的数量是否不同于上次快照值，据此判断是否出现了新的重新缺页。相关逻辑见第 11.5.2 节。

<!-- src: P1025-05 -->
如果出现新的重新缺页，就相应地通过设置 `struct scan_control->may_deactivate` 中的 `DEACTIVATE_ANON` 和 `DEACTIVATE_FILE` 标志，允许从匿名或文件后备 LRU 链表降级页簇。

<!-- src: P1025-06 -->
如果 `inactive_is_low()` 判断非活跃 LRU 链表太小，也允许降级。清单 11-42 将考察这个函数。

<!-- src: P1025-07a -->
```c
2677 /*
2678  * The inactive anon list should be small enough that the VM never has
2679  * to do too much work.
2680  *
2681  * The inactive file list should be small enough to leave most memory
```

<!-- page: 1026 -->

<!-- src: P1026-01b -->
```c
2682  * to the established workingset on the scan-resistant active list,
2683  * but large enough to avoid thrashing the aggregate readahead window.
2684  *
2685  * Both inactive lists should also be large enough that each inactive
2686  * page has a chance to be referenced again before it is reclaimed.
2687  *
2688  * If that fails and refaulting is observed, the inactive list grows.
2689  *
2690  * The inactive_ratio is the target ratio of ACTIVE to INACTIVE pages
2691  * on this LRU, maintained by the pageout code. An inactive_ratio
2692  * of 3 means 3:1 or 25% of the pages are kept on the inactive list.
2693  *
2694  * total     target    max
2695  * memory    ratio     inactive
2696  * -------------------------------------
2697  *   10MB       1         5MB
2698  *  100MB       1        50MB
2699  *    1GB       3       250MB
2700  *   10GB      10       0.9GB
2701  *  100GB      31         3GB
2702  *    1TB     101        10GB
2703  *   10TB     320        32GB
2704  */
2705 static bool inactive_is_low(struct lruvec *lruvec, enum lru_list inactive_lru)
2706 {
2707          enum lru_list active_lru = inactive_lru + LRU_ACTIVE;
2708          unsigned long inactive, active;
2709          unsigned long inactive_ratio;
2710          unsigned long gb;
2711
2712          inactive = lruvec_page_state(lruvec, NR_LRU_BASE + inactive_lru);
2713          active = lruvec_page_state(lruvec, NR_LRU_BASE + active_lru);
2714
2715          gb = (inactive + active) >> (30 - PAGE_SHIFT);
2716          if (gb)
2717                  inactive_ratio = int_sqrt(10 * gb);
2718          else
2719                  inactive_ratio = 1;
2720
2721          return inactive * inactive_ratio < active;
2722 }
```

<!-- src: P1026-02 -->
清单 11-42：`mm/vmscan.c`：`inactive_is_low()`

<!-- src: P1026-03a -->
从 `inactive_is_low()` 可以看出，我们力求在活跃与非活跃链表之间保持一种大幅偏向活跃链表的平衡，以尽量避免回收，减少回收需要完成的工作，

<!-- page: 1027 -->

<!-- src: P1027-01b -->
并让页簇获得尽可能多的机会避开回收。

<!-- src: P1027-02 -->
此前介绍的重新缺页逻辑会处理那些本应降级的页簇，因此两者结合，既形成了经过良好调校的启发式方法，也提供了在沉重内存压力下避免抖动的机制。

<!-- src: P1027-03 -->
处理完活跃与非活跃 LRU 链表的平衡之后，在执行回收前还需继续配置 `struct scan_control` 对象；见清单 11-43。

<!-- src: P1027-04a -->
```c
3254          /*
3255           * If we have plenty of inactive file pages that aren't
3256           * thrashing, try to reclaim those first before touching
3257           * anonymous pages.
3258           */
3259          file = lruvec_page_state(target_lruvec, NR_INACTIVE_FILE);
3260          if (file >> sc->priority && !(sc->may_deactivate & DEACTIVATE_FILE))
3261                  sc->cache_trim_mode = 1;
3262          else
3263                  sc->cache_trim_mode = 0;
3264
3265          /*
3266           * Prevent the reclaimer from falling into the cache trap: as
3267           * cache pages start out inactive, every cache fault will tip
3268           * the scan balance towards the file LRU. And as the file LRU
3269           * shrinks, so does the window for rotation from references.
3270           * This means we have a runaway feedback loop where a tiny
3271           * thrashing file LRU becomes infinitely more attractive than
3272           * anon pages. Try to detect this based on file LRU size.
3273           */
...
3275          unsigned long total_high_wmark = 0;
3276          unsigned long free, anon;
3277          int z;
3278
3279          free = sum_zone_node_page_state(pgdat->node_id, NR_FREE_PAGES);
3280          file = node_page_state(pgdat, NR_ACTIVE_FILE) +
3281                     node_page_state(pgdat, NR_INACTIVE_FILE);
3282
3283          for (z = 0; z < MAX_NR_ZONES; z++) {
3284                  struct zone *zone = &pgdat->node_zones[z];
3285                  if (!managed_zone(zone))
3286                          continue;
3287
3288                  total_high_wmark += high_wmark_pages(zone);
3289          }
3290
```

<!-- page: 1028 -->

<!-- src: P1028-01b -->
```c
3291          /*
3292           * Consider anon: if that's low too, this isn't a
3293           * runaway file reclaim problem, but rather just
3294           * extreme pressure. Reclaim as per usual then.
3295           */
3296          anon = node_page_state(pgdat, NR_INACTIVE_ANON);
3297
3298          sc->file_is_tiny =
3299                  file + free <= total_high_wmark &&
3300                  !(sc->may_deactivate & DEACTIVATE_ANON) &&
3301                  anon >> sc->priority;
```

<!-- src: P1028-02 -->
清单 11-43：`mm/vmscan.c`：`shrink_node()` 进一步配置回收

<!-- src: P1028-03 -->
考察清单 11-43 中 `shrink_node()` 的进一步回收配置：首先判断是否启用 `struct scan_control->cache_trim_mode` 指定的缓存修剪模式。

<!-- src: P1028-04 -->
在这个模式下，我们倾向于只考察文件页簇（由 `get_scan_count()` 决定；将在第 11.5.4 节清单 11-47 考察）。

<!-- src: P1028-05 -->
若文件页簇足够多，以致在当前优先级下会被扫描，而且没有迹象表明它们正在抖动，就启用这个模式（如果它们正在抖动，`struct scan_control->may_deactivate` 中就会设置 `DEACTIVATE_FILE`）。

<!-- src: P1028-06 -->
这清楚表明：如果可行，回收会优先处理文件后备页簇，然后才尝试匿名页簇，因为回收后者的代价很可能更高。

<!-- src: P1028-07 -->
尽管如此，还必须防止退化情况：由于偏好回收文件后备页簇，而始终不回收匿名页簇；这样可能使少量文件页簇占据回收工作的主要部分，却忽略更大的一批匿名页簇。

<!-- src: P1028-08 -->
首先检查空闲基本页数与非活跃、活跃文件 LRU 基本页数之和，是否不超过各内存区高水位线之和。若是，说明仅释放文件页簇不足以让 `kswapd` 睡眠，回收可能无限期持续运行。

<!-- src: P1028-09 -->
还要确保匿名 LRU 没有抖动（即匿名页簇不允许降级）；否则，将重点放在文件页簇上就不会有问题。

<!-- src: P1028-10 -->
最后，确保非活跃匿名页簇足够多，在当前优先级下可以进行匿名页簇回收；如果不满足，就只说明总体上处于严重内存压力之下。

<!-- src: P1028-11 -->
如果这些条件都满足，就设置 `struct scan_control->file_is_tiny`。它覆盖 `struct scan_control->cache_trim_mode`，使扫描只针对匿名页簇；具体由 `get_scan_count()` 设置（见第 11.5.4 节清单 11-47）。

<!-- page: 1029 -->

<!-- src: P1029-01 -->
完成 `struct scan_control` 对象配置后，就可以执行实际回收及回收后的工作。清单 11-44 展示了 `shrink_node()` 的这一部分。

<!-- src: P1029-02a -->
```c
3304          shrink_node_memcgs(pgdat, sc);
3305
3306          if (reclaim_state) {
3307                  sc->nr_reclaimed += reclaim_state->reclaimed_slab;
3308                  reclaim_state->reclaimed_slab = 0;
3309          }
...
3317          if (sc->nr_reclaimed - nr_reclaimed)
3318                  reclaimable = true;
3319
3320          if (current_is_kswapd()) {
3321                  /*
3322                   * If reclaim is isolating dirty pages under writeback,
3323                   * it implies that the long-lived page allocation rate
3324                   * is exceeding the page laundering rate. Either the
3325                   * global limits are not being effective at throttling
3326                   * processes due to the page distribution throughout
3327                   * zones or there is heavy usage of a slow backing
3328                   * device. The only option is to throttle from reclaim
3329                   * context which is not ideal as there is no guarantee
3330                   * the dirtying process is throttled in the same way
3331                   * balance_dirty_pages() manages.
3332                   *
3333                   * Once a node is flagged PGDAT_WRITEBACK, kswapd will
3334                   * count the number of pages under pages flagged for
3335                   * immediate reclaim and stall if any are encountered
3336                   * in the nr_immediate check below.
3337                   */
3338                  if (sc->nr.writeback && sc->nr.writeback == sc->nr.taken)
3339                          set_bit(PGDAT_WRITEBACK, &pgdat->flags);
3340
3341                  /* Allow kswapd to start writing pages during reclaim.*/
3342                  if (sc->nr.unqueued_dirty == sc->nr.file_taken)
3343                          set_bit(PGDAT_DIRTY, &pgdat->flags);
3344
3345                  /*
3346                   * If kswapd scans pages marked for immediate
3347                   * reclaim and under writeback (nr_immediate), it
3348                   * implies that pages are cycling through the LRU
3349                   * faster than they are written so forcibly stall
3350                   * until some pages complete writeback.
3351                   */
3352                  if (sc->nr.immediate)
3353                          reclaim_throttle(pgdat, VMSCAN_THROTTLE_WRITEBACK);
```

<!-- page: 1030 -->

<!-- src: P1030-01b -->
```c
3354          }
3355
3356          /*
3357           * Tag a node/memcg as congested if all the dirty pages were marked
3358           * for writeback and immediate reclaim (counted in nr.congested).
...
3362           */
3363          if ((current_is_kswapd() ||
3364               (cgroup_reclaim(sc) && writeback_throttling_sane(sc))) &&
3365              sc->nr.dirty && sc->nr.dirty == sc->nr.congested)
3366                  set_bit(LRUVEC_CONGESTED, &target_lruvec->flags);
3367
3368          /*
3369           * Stall direct reclaim for IO completions if the lruvec is
3370           * node is congested. Allow kswapd to continue until it
3371           * starts encountering unqueued dirty pages or cycling through
3372           * the LRU too quickly.
3373           */
3374          if (!current_is_kswapd() && current_may_throttle() &&
...
3376              test_bit(LRUVEC_CONGESTED, &target_lruvec->flags))
3377                  reclaim_throttle(pgdat, VMSCAN_THROTTLE_CONGESTED);
3378
3379          if (should_continue_reclaim(pgdat, sc->nr_reclaimed - nr_reclaimed,
3380                                          sc))
3381                  goto again;
3382
3383          /*
3384           * Kswapd gives up on balancing particular nodes after too
3385           * many failures to reclaim anything from them and goes to
3386           * sleep. On reclaim progress, reset the failure counter. A
3387           * successful direct reclaim run will revive a dormant kswapd.
3388           */
3389          if (reclaimable)
3390                  pgdat->kswapd_failures = 0;
3391 }
```

<!-- src: P1030-02 -->
清单 11-44：`mm/vmscan.c`：`shrink_node()` 回收及后处理

<!-- src: P1030-03 -->
实际回收由 `shrink_node_memcgs()` 执行，我们将在第 11.5.5 节清单 11-50 中考察。

<!-- src: P1030-04 -->
完成后，首先检查是否需要更新 `struct scan_control->reclaim_state`，以保存 slab 释放机制所释放内存的统计数据。

<!-- src: P1030-05 -->
然后判断是否取得进展，即是否实际回收了任何页簇，并将结果保存在布尔变量 `reclaimable` 中。

<!-- src: P1030-06 -->
接下来考察由 `current_is_kswapd()` 判断的、仅适用于间接回收的逻辑。

<!-- page: 1031 -->

<!-- src: P1031-01 -->
首先，把本轮扫描中正在回写（即设置了 `PG_writeback` 标志）的页数（保存在 `struct scan_control->nr.writeback` 中）与已“隔离”的页数（保存在 `struct scan_control->nr.taken` 中）比较。

<!-- src: P1031-02 -->
隔离的页，是为回收作准备而从 LRU 链表移出的页；这一操作由 `isolate_lru_pages()` 完成，我们将在本章稍后的清单 11-57 中考察。

<!-- src: P1031-03 -->
如果两者相等，说明脏页限速可能不够快，无法避免需要将它们写回（回写中的脏页平衡限速机制见第 10 章第 10.14 节）；也可能是回收本身没有受到限速（回收限速详见第 11.6 节）。

<!-- src: P1031-04 -->
此时设置节点标志 `PGDAT_WRITEBACK`。进行 `kswapd` 回收时，它会使核心回收函数 `shrink_page_list()`（见第 11.5.9 节清单 11-63）将这些页标记为立即回收：最终递增的是 `struct scan_control->nr.immediate`，而不是 `struct scan_control->nr.writeback`。这最终会引发回收限速（稍后讨论这一情况）。

<!-- src: P1031-05 -->
接下来考察尚未排队的脏页数量：这些页所属的页簇是脏的，但还未设置 `PG_writeback`。如果它们的数量等于为回收而隔离的文件页数，就表明存在大量脏页，于是设置节点上的 `PGDAT_DIRTY` 标志。

<!-- src: P1031-06 -->
`PGDAT_DIRTY` 标志使 `shrink_page_list()`（见第 11.5.9 节清单 11-63）在间接回收（即 `kswapd`）期间直接回写文件后备页簇，而不是等待通常的回写过程完成（见第 10 章）。

<!-- src: P1031-07 -->
然后检查是否有任何 `PGDAT_WRITEBACK` 页被标记为立即回收（仍是间接回收的情况）。如果有，就通过 `reclaim_throttle()` 进行回收限速，并指定 `VMSCAN_THROTTLE_WRITEBACK` 标志（详见第 11.6 节清单 11-75）。

<!-- src: P1031-08 -->
接下来考虑间接回收中的一种情况（由 `current_is_kswapd()` 检查；第 3364 行的 cgroup 条件和健全性测试不在本书讨论范围内，且禁用 cgroup 时结果为假）：存在脏页或正在回写的页（保存在 `struct scan_control->nr.dirty` 中），而其数量等于 `struct scan_control->nr.congested` 中的“拥塞”页数量。

<!-- src: P1031-09 -->
拥塞计数等于正在回写、同时设置了 `PG_reclaim` 标志的页数，意味着这些页又绕非活跃 LRU 向量走了一轮，却仍未完成回写。

<!-- src: P1031-10 -->
如果这个计数等于正在回写的页数，就表明回收反复循环，却无法从文件后备页中取得进展。这意味着严重拥塞，因此设置 LRU 向量的 `LRUVEC_CONGESTED` 标志，记录这一情况。

<!-- src: P1031-11a -->
紧接着的条件判断会检查直接回收时是否设置了该标志。间接回收不这样做；在后一种情况下，只会在所有已扫描页簇都正在回写时限速，如前述 `VMSCAN_THROTTLE_CONGESTED` 限速情况。

<!-- page: 1032 -->

<!-- src: P1032-01b; continuation of previous paragraph in PDF -->

<!-- src: P1032-02 -->
通过 `current_may_throttle()` 判断当前线程能否限速；只有少数特殊边缘情况不能。

<!-- src: P1032-03 -->
在这种情况下，通过 `reclaim_throttle()` 限速，并指定 `VMSCAN_THROTTLE_CONGESTED` 标志（详见第 11.6 节清单 11-75）。

<!-- src: P1032-04 -->
考察完所有这些限速情况后，通过 `should_continue_reclaim()` 判断是否应重复回收尝试。稍后将在清单 11-45 中考察它。

<!-- src: P1032-05 -->
否则，只要至少回收了一些页，就重置 `struct pglist_data->kswapd_failures` 计数器，因为已有进展，不希望因此放弃回收。

<!-- src: P1032-06 -->
如果不这样做，`kswapd` 可能无谓地空转，而不是在连续 `MAX_RECLAIM_RETRIES` 次尝试毫无进展后进入睡眠；该阈值硬编码为 16。

<!-- src: P1032-07a -->
```c
3076 /*
3077  * Reclaim/compaction is used for high-order allocation requests. It reclaims
3078  * order-0 pages before compacting the zone. should_continue_reclaim() returns
3079  * true if more pages should be reclaimed such that when the page allocator
3080  * calls try_to_compact_pages() that it will have enough free pages to succeed.
3081  * It will give up earlier than that if there is difficulty reclaiming pages.
3082  */
3083 static inline bool should_continue_reclaim(struct pglist_data *pgdat,
3084                                          unsigned long nr_reclaimed,
3085                                          struct scan_control *sc)
3086 {
3087          unsigned long pages_for_compaction;
3088          unsigned long inactive_lru_pages;
3089          int z;
3090
3091          /* If not in reclaim/compaction mode, stop */
3092          if (!in_reclaim_compaction(sc))
3093                  return false;
3094
3095          /*
3096           * Stop if we failed to reclaim any pages from the last SWAP_CLUSTER_MAX
3097           * number of pages that were scanned. This will return to the caller
3098           * with the risk reclaim/compaction and the resulting allocation attempt
3099           * fails. In the past we have tried harder for __GFP_RETRY_MAYFAIL
3100           * allocations through requiring that the full LRU list has been scanned
3101           * first, by assuming that zero delta of sc->nr_scanned means full LRU
3102           * scan, but that approximation was wrong, and there were corner cases
3103           * where always a non-zero amount of pages were scanned.
```

<!-- page: 1033 -->

<!-- src: P1033-01b -->
```c
3104           */
3105          if (!nr_reclaimed)
3106                  return false;
3107
3108          /* If compaction would go ahead or the allocation would succeed, stop */
3109          for (z = 0; z <= sc->reclaim_idx; z++) {
3110                  struct zone *zone = &pgdat->node_zones[z];
3111                  if (!managed_zone(zone))
3112                          continue;
3113
3114                  switch (compaction_suitable(zone, sc->order, 0, sc->reclaim_idx)) {
3115                  case COMPACT_SUCCESS:
3116                  case COMPACT_CONTINUE:
3117                          return false;
3118                  default:
3119                          /* check next zone */
3120                          ;
3121                  }
3122          }
3123
3124          /*
3125           * If we have not reclaimed enough pages for compaction and the
3126           * inactive lists are large enough, continue reclaiming
3127           */
3128          pages_for_compaction = compact_gap(sc->order);
3129          inactive_lru_pages = node_page_state(pgdat, NR_INACTIVE_FILE);
3130          if (can_reclaim_anon_pages(NULL, pgdat->node_id, sc))
3131                  inactive_lru_pages += node_page_state(pgdat, NR_INACTIVE_ANON);
3132
3133          return inactive_lru_pages > pages_for_compaction;
3134 }
```

<!-- src: P1033-02 -->
清单 11-45：`mm/vmscan.c`：`should_continue_reclaim()`

<!-- src: P1033-03 -->
`should_continue_reclaim()` 只与那些准备调用内存紧缩的高阶页簇分配有关。前面提到，内存紧缩不在本书讨论范围内；它是内核迁移可移动页簇（即迁移类型为可移动的页簇，详见第 2 章第 2.5 节）的过程：在物理内存中移动它们，让相邻的低阶空闲页簇能够合并为一个高阶空闲页簇。

<!-- src: P1033-04 -->
尽管不在本书范围内，内存紧缩仍是回收工作方式的重要组成部分，因此就像工作集逻辑一样，有必要考察它与回收如何衔接，即使不深入讨论内存紧缩本身的过程。

<!-- page: 1034 -->

<!-- src: P1034-01 -->
`should_continue_reclaim()` 在还需进一步回收、以释放足够多的页使内存紧缩能够成功时返回 `true`。注意，`kswapd_try_to_sleep()` 会唤醒内存紧缩内核线程 `kcompactd`，如第 11.4.3 节清单 11-28 所示。

<!-- src: P1034-02 -->
首先通过 `in_reclaim_compaction()` 判断本次回收是否伴随内存紧缩；清单 11-46 展示了该函数。

<!-- src: P1034-03 -->
```c
3065 /* Use reclaim/compaction for costly allocs or under memory pressure */
3066 static bool in_reclaim_compaction(struct scan_control *sc)
3067 {
3068          if (IS_ENABLED(CONFIG_COMPACTION) && sc->order &&
3069                          (sc->order > PAGE_ALLOC_COSTLY_ORDER ||
3070                           sc->priority < DEF_PRIORITY - 2))
3071                  return true;
3072
3073          return false;
3074 }
```

<!-- src: P1034-04 -->
清单 11-46：`mm/vmscan.c`：`in_reclaim_compaction()`

<!-- src: P1034-05 -->
`in_reclaim_compaction()` 首先检查是否启用了内存紧缩，以及触发回收的是阶数 4 或更高的页簇分配（`PAGE_ALLOC_COSTLY_ORDER` 硬编码为 3），或者阶数 1 或更高的页簇分配、且因 `struct scan_control->priority` 低于 `DEF_PRIORITY - 2` 而进入回收的第四轮或更后面的循环。

<!-- src: P1034-06 -->
回到清单 11-45 中的 `should_continue_reclaim()`：如果 `in_reclaim_compaction()` 表明这次分配不适合内存紧缩，就不考虑继续回收。同样，如果完全没有回收任何页簇，也中止。

<!-- src: P1034-07 -->
然后通过 `compaction_suitable()` 检查可供分配的内存区中是否有任何一个已适合内存紧缩；如果有，就退出，表示不应继续回收。

<!-- src: P1034-08 -->
最后，检查是否有足够多的非活跃页簇（以基本页数表示），让我们可以回收满足内存紧缩需要的页数，并据此决定是否继续回收。

<!-- src: P1034-09 -->
通过 `compact_gap()` 确定应有的页数；它等于分配失败的阶数所对应基本页数的两倍，被认为是内存紧缩成功所需空闲页数的良好启发式估计。

<!-- src: P1034-10 -->
随后取得非活跃页簇计数（以基本页数表示）。只有在 `can_reclaim_anon_pages()` 允许时才纳入匿名页簇；该函数先检查是否至少有一些可用于换出的交换页，如果没有，再检查是否可以进行 NUMA 降级（该主题不在本书讨论范围内）。

<!-- src: P1034-11 -->
若非活跃页总数超过内存紧缩所需的基本页数，继续回收就有意义；否则没有意义。

<!-- page: 1035 -->

<!-- src: P1035-01 -->
### 11.5.4 确定扫描平衡

<!-- src: P1035-02 -->
如图 11-11 所示，在配置 `struct scan_control` 之后，回收下一层实质性操作是 `shrink_lruvec()`（见第 11.5.5 节清单 11-51）。

<!-- src: P1035-03 -->
`shrink_lruvec()` 调用的关键函数之一是 `get_scan_count()`，它决定文件后备页簇与匿名页簇之间如何分配扫描量。清单 11-47 展示了该函数（省略不会造成逻辑理解障碍的范围外 cgroup 逻辑）。

<!-- src: P1035-04a -->
```c
2731 /*
2732  * Determine how aggressively the anon and file LRU lists should be
2733  * scanned.
2734  *
2735  * nr[0] = anon inactive pages to scan; nr[1] = anon active pages to scan
2736  * nr[2] = file inactive pages to scan; nr[3] = file active pages to scan
2737  */
2738 static void get_scan_count(struct lruvec *lruvec, struct scan_control *sc,
2739                             unsigned long *nr)
2740 {
2741          struct pglist_data *pgdat = lruvec_pgdat(lruvec);
2742          struct mem_cgroup *memcg = lruvec_memcg(lruvec);
2743          unsigned long anon_cost, file_cost, total_cost;
2744          int swappiness = mem_cgroup_swappiness(memcg);
2745          u64 fraction[ANON_AND_FILE];
2746          u64 denominator = 0;    /* gcc */
2747          enum scan_balance scan_balance;
2748          unsigned long ap, fp;
2749          enum lru_list lru;
2750
2751          /* If we have no swap space, do not bother scanning anon pages. */
2752          if (!sc->may_swap || !can_reclaim_anon_pages(memcg, pgdat->node_id, sc)) {
2753                  scan_balance = SCAN_FILE;
2754                  goto out;
2755          }
...
2769          /*
2770           * Do not apply any pressure balancing cleverness when the
2771           * system is close to OOM, scan both anon and file equally
2772           * (unless the swappiness setting disagrees with swapping).
2773           */
2774          if (!sc->priority && swappiness) {
2775                  scan_balance = SCAN_EQUAL;
2776                  goto out;
2777          }
2778
2779          /*
```

<!-- page: 1036 -->

<!-- src: P1036-01b -->
```c
2780           * If the system is almost out of file pages, force-scan anon.
2781           */
2782          if (sc->file_is_tiny) {
2783                  scan_balance = SCAN_ANON;
2784                  goto out;
2785          }
2786
2787          /*
2788           * If there is enough inactive page cache, we do not reclaim
2789           * anything from the anonymous working right now.
2790           */
2791          if (sc->cache_trim_mode) {
2792                  scan_balance = SCAN_FILE;
2793                  goto out;
2794          }
```

<!-- src: P1036-02 -->
清单 11-47：`mm/vmscan.c`：`get_scan_count()` 初始化与边缘情况

<!-- src: P1036-03 -->
`get_scan_count()` 维护一个 `enum_scan_balance` 值，指示函数后半部分如何处理。`SCAN_EQUAL` 表示每条链表都按其页数经优先级调整后的结果扫描，也就是说不额外调整可扫描页数。

<!-- src: P1036-04 -->
`SCAN_ANON` 表示只扫描匿名页簇，`SCAN_FILE` 表示只扫描文件后备页簇。

<!-- src: P1036-05 -->
最后，`SCAN_FRACT` 是 `get_scan_count()` 的常用模式：它根据启发式方法得出的比例分配要扫描的基本页数。

<!-- src: P1036-06 -->
输出参数 `nr` 指向一个长度为 4 的 `unsigned long` 数组，分别规定匿名非活跃、匿名活跃、文件后备非活跃、文件后备活跃 LRU 要扫描多少基本页；在所有情况下都会设置它。

<!-- src: P1036-07 -->
我们先考察清单 11-47 中的初始化和边缘情况，然后在清单 11-48 中考察 `SCAN_FRACT` 情况。

<!-- src: P1036-08 -->
逻辑从初始化开始，其中最值得注意的是调用 `mem_cgroup_swappiness()`。在不使用 cgroup 时，它返回系统范围的“swappiness”值。这是一个整数，表示系统偏好将页换出到磁盘的程度，范围从 0 到 200：0 表示完全不愿换出，200 表示只愿换出；100 表示在两者之间平均分配。

<!-- src: P1036-09 -->
全局 swappiness 值保存在 `vm_swappiness` 变量中，默认是 60。

<!-- src: P1036-10 -->
随后考虑一系列边缘情况：如果不允许使用交换空间，或者没有交换条目，就设置 `SCAN_FILE`。

<!-- src: P1036-11a -->
如果优先级已降至零，因此正在扫描全部页，并且 swappiness 非零，那么此时系统已经接近内存不足

<!-- page: 1037 -->

<!-- src: P1037-01b -->
（OOM）状态；我们不调整各 LRU 要扫描的页数，而是将模式设为 `SCAN_EQUAL`。

<!-- src: P1037-02 -->
如果设置了 `struct scan_control->file_is_tiny` 条件，表示文件后备页簇所剩不多，就优先处理匿名页簇，把扫描模式设为 `SCAN_ANON`（这一条件如何设置，详见清单 11-43 附近对 `shrink_node()` 的讨论）。最后，如果启用了 `struct scan_control->cache_trim_mode` 中的缓存修剪模式，表示有足够多的文件后备页簇可释放，且它们未发生抖动，就优先释放文件页簇，因此返回 `SCAN_FILE`（设置方式同样见清单 11-43 附近对 `shrink_node()` 的讨论）。

<!-- src: P1037-03 -->
**注意** 缓存修剪模式是页缓存的一项关键特性：内核乐于用尽可能多的内存保存已访问的磁盘数据，但也会同样迅速地丢弃它们。一旦遇到发生抖动的数据，或非活跃文件 LRU 缩小，就尝试平衡回收。

<!-- src: P1037-04 -->
清单 11-48 展示了 `SCAN_FRACT` 情况。

<!-- src: P1037-05a -->
```c
2796          scan_balance = SCAN_FRACT;
2797          /*
2798           * Calculate the pressure balance between anon and file pages.
2799           *
2800           * The amount of pressure we put on each LRU is inversely
2801           * proportional to the cost of reclaiming each list, as
2802           * determined by the share of pages that are refaulting, times
2803           * the relative IO cost of bringing back a swapped out
2804           * anonymous page vs reloading a filesystem page (swappiness).
2805           *
2806           * Although we limit that influence to ensure no list gets
2807           * left behind completely: at least a third of the pressure is
2808           * applied, before swappiness.
2809           *
2810           * With swappiness at 100, anon and file have equal IO cost.
2811           */
2812          total_cost = sc->anon_cost + sc->file_cost;
2813          anon_cost = total_cost + sc->anon_cost;
2814          file_cost = total_cost + sc->file_cost;
2815          total_cost = anon_cost + file_cost;
2816
2817          ap = swappiness * (total_cost + 1);
2818          ap /= anon_cost + 1;
2819
2820          fp = (200 - swappiness) * (total_cost + 1);
2821          fp /= file_cost + 1;
2822
2823          fraction[0] = ap;
2824          fraction[1] = fp;
```

<!-- page: 1038 -->

<!-- src: P1038-01b -->
```c
2825          denominator = ap + fp;
```

<!-- src: P1038-02 -->
清单 11-48：`mm/vmscan.c`：`get_scan_count()` 的比例计算情况

<!-- src: P1038-03 -->
清单 11-48 展示了 `get_scan_count()` 在 `SCAN_FRACT` 模式下如何分配扫描页数：我们在长度硬编码为 2 的 `fraction[ANON_AND_FILE]` 数组中，分别计算匿名页和文件后备页所占比例的分子，再计算共同的分母。

<!-- src: P1038-04 -->
这里同时使用重新缺页统计值 `struct scan_control->anon_cost`、`struct scan_control->file_cost` 和 swappiness 统计值（简要说明见第 11.5.2 节）。

<!-- src: P1038-05 -->
这一计算颇为繁琐，所以逐步展开。首先合并两个代价值，得到总代价；然后定义新的匿名页代价和文件页代价，各等于原总代价加上相应类别自己的代价。

<!-- src: P1038-06 -->
接着，重新把总代价定义为这两个新值的和。这样很容易混淆，所以用 \(a\) 表示原始匿名页代价，\(f\) 表示原始文件后备页代价，\(A\) 表示新算出的匿名代价（即 `anon_cost`），\(F\) 表示新算出的文件后备代价（即 `file_cost`），\(t\) 表示原始总代价（`total_cost`），\(T\) 表示重新定义的总代价。于是：

\[
t=a+f,\qquad A=t+a=(a+f)+a=2a+f,
\]
\[
F=t+f=(a+f)+f=a+2f,\qquad T=A+F=2a+f+a+2f=3a+3f.
\]

接下来，利用 \(T\)、\(A\)、\(F\) 和 swappiness 参数（记为 \(S\)）计算匿名页和文件后备页的比例。

<!-- src: P1038-07 -->
注意，代码在这些值上加 1，以免整数运算中除以零，或出现乘数为零的情况。内核必须对此格外小心，因为内核中不允许进行浮点运算。

<!-- src: P1038-08 -->
为简化推导，下面忽略这些加 1 的偏移。

<!-- src: P1038-09 -->
于是，按代码将匿名页的分子记为 \(ap\)，并将文件后备页的分母记为 \(fp\)：

\[
ap=\frac{ST}{A},\qquad fp=\frac{(200-S)T}{F}.
\]

代码中称为 `denominator` 的分母等于这两者之和。记为 \(D\)：

\[
D=\frac{ST}{A}+\frac{(200-S)T}{F}.
\]

现在可以计算匿名页比例 \(Fr_a\) 和文件后备页比例 \(Fr_f\)：

\[
Fr_a=\frac{ST/A}{ST/A+(200-S)T/F}.
\]

<!-- page: 1039 -->

<!-- src: P1039-01 -->
\[
Fr_f=\frac{(200-S)T/F}{ST/A+(200-S)T/F}.
\]

将分子和分母同除以 \(T\)，得到：

\[
Fr_a=\frac{S/A}{S/A+(200-S)/F},\qquad
Fr_f=\frac{(200-S)/F}{S/A+(200-S)/F}.
\]

再将分子和分母同乘 \(AF\)，可简化为：

\[
Fr_a=\frac{SF}{SF+(200-S)A},\qquad
Fr_f=\frac{(200-S)A}{SF+(200-S)A}.
\]

<!-- src: P1039-02 -->
分母的作用只是将各分子除以分子之和，也就是得到匿名页和文件后备页的相对比例。因此，将 \(D\) 重新定义为新的分母，并用 `struct scan_control->anon_cost` 和 `struct scan_control->file_cost` 的原值 \(a\)、\(f\) 表示：

\[
Fr_a=\frac{SF}{D}=\frac{S(a+2f)}{D},\qquad
Fr_f=\frac{(200-S)A}{D}=\frac{(200-S)(2a+f)}{D}.
\]

<!-- src: P1039-03 -->
**注意** 为了简化，前面去掉了加 1 的情形。在这里，可把完全没有重新缺页等同于两类重新缺页次数相同；即如果 \(a=f=0\)，可认为两者都等于 1。

<!-- src: P1039-04 -->
匿名页比例与 swappiness 乘以“匿名重新缺页次数加两倍文件后备重新缺页次数”的结果成正比；换句话说，其中最多有三分之二来自文件后备重新缺页次数。

<!-- src: P1039-05 -->
文件后备页比例与 swappiness 的补值成正比（回顾其范围为 0 到 200，从完全不想换出，到宁愿牺牲全部文件后备回收而只进行换出），也与“两倍匿名重新缺页次数加文件后备重新缺页次数”成正比；换句话说，其中最多有三分之二来自匿名重新缺页次数。

<!-- src: P1039-06 -->
因此，匿名页扫描量与文件后备页抖动成正比，最多占扫描量的三分之二；文件后备页扫描量与匿名页抖动成正比，也最多占扫描量的三分之二。

<!-- page: 1040 -->

<!-- src: P1040-01 -->
这使匿名页扫描量与匿名页抖动成反比，文件后备页扫描量同样与文件后备页抖动成反比。

<!-- src: P1040-02 -->
三分之二的上限相当微妙，不过注释有所提示：我们不会让任何一条链表完全落后；无论抖动如何，在考虑 swappiness 之前，至少分配三分之一的扫描压力。

<!-- src: P1040-03 -->
但 swappiness 始终是优先起作用的参数：匿名页扫描量与它成正比，文件后备页扫描量与它的补值成正比。

<!-- src: P1040-04 -->
例如，swappiness 等于 50 时，扫描量分配给匿名页的比例为 25%，文件后备页为 75%；等于 150 时，则分别为 75% 和 25%。

<!-- src: P1040-05 -->
在图 11-15 中观察匿名重新缺页次数上升时施加于文件后备页簇的回收压力，可以看到：swappiness 始终以线性方式起作用；已有的文件重新缺页会使逐渐上升的压力曲线起初有所下移（因为压力取决于两类重新缺页的比值）；而且压力始终受到上限约束。

<!-- src: P1040-06; original graph and labels preserved in PDF snapshot -->
![图 11-15 原书曲线图：文件后备页回收压力分配示例](../images/page-1040-vector-snapshot.png)

<!-- src: P1040-07 -->
图 11-15：文件后备页回收压力分配示例

<!-- page: 1041 -->

<!-- src: P1041-01 -->
注意，图 11-15 显示，当 swappiness 为 100 时，文件后备页所受的压力最终总被限制在三分之二。

<!-- src: P1041-02 -->
在其他 swappiness 值下，要考察匿名重新缺页次数远大于文件后备重新缺页次数时的公式，以确定文件后备 LRU 压力在极限情况下趋向何值。

<!-- src: P1041-03 -->
将公式展开：

\[
Fr_f=\frac{(200-S)(2a+f)}{S(f+2a)+(200-S)(2a+f)}.
\]

<!-- src: P1041-04 -->
若假定 \(a\) 远大于 \(f\)，就可以忽略后者：

\[
\operatorname{Max}(Fr_f)=\frac{2a(200-S)}{2aS+2a(200-S)}.
\]

<!-- src: P1041-05 -->
消去 \(a\) 并展开，原书给出：

\[
\operatorname{Max}(Fr_f)=\frac{200-S}{200-S/2}.
\]

<!-- src: P1041-06 -->
这一结果可在图 11-15 中观察到。

<!-- src: P1041-07 -->
图 11-16 给出了匿名 LRU 的对应情况。

<!-- src: P1041-08; original graph and labels preserved in PDF snapshot -->
![图 11-16 原书曲线图：匿名页回收压力分配示例](../images/page-1041-vector-snapshot.png)

<!-- src: P1041-09 -->
图 11-16：匿名页回收压力分配示例

<!-- page: 1042 -->

<!-- src: P1042-01 -->
从图 11-16 可见，同样的模式再次出现，只是 swappiness 通过从 200 中减去而反转。

<!-- src: P1042-02 -->
与文件后备页情况采用相同方法，可以观察到匿名 LRU 压力在极限情况下的最大值如下：

\[
\operatorname{Max}(Fr_a)=\frac{S(a+2f)}{S(a+2f)+(200-S)(2a+f)}.
\]

<!-- src: P1042-03 -->
同样，在极限情况下，文件后备页的重新缺页次数很大，因此可以忽略匿名页的重新缺页计数，得到：

\[
\operatorname{Max}(Fr_a)=\frac{2fS}{2fS+f(200-S)}.
\]

<!-- src: P1042-04 -->
消去 \(f\) 并展开，得到：

\[
\operatorname{Max}(Fr_a)=\frac{2S}{200+S}.
\]

这一点可在图 11-16 中观察到。

<!-- src: P1042-05 -->
确定如何处理之后，回到 `get_scan_count()`。清单 11-49 展示了将这些计算实际应用到输出数组 `nr` 的代码。

<!-- src: P1042-06a -->
```c
2826 out:
2827          for_each_evictable_lru(lru) {
2828                  int file = is_file_lru(lru);
2829                  unsigned long lruvec_size;
2830                  unsigned long low, min;
2831                  unsigned long scan;
2832
2833                  lruvec_size = lruvec_lru_size(lruvec, lru, sc->reclaim_idx);
...
2891                  scan = lruvec_size;
...
2894                  scan >>= sc->priority;
...
2903                  switch (scan_balance) {
2904                  case SCAN_EQUAL:
2905                          /* Scan lists relative to size */
2906                          break;
2907                  case SCAN_FRACT:
2908                          /*
2909                           * Scan types proportional to swappiness and
2910                           * their relative recent reclaim efficiency.
2911                           * Make sure we don't miss the last page on
2912                           * the offlined memory cgroups because of a
2913                           * round-off error.
2914                           */
2915                          scan = mem_cgroup_online(memcg) ?
2916                                 div64_u64(scan * fraction[file], denominator) :
```

<!-- page: 1043 -->

<!-- src: P1043-01b -->
```c
2917                                 DIV64_U64_ROUND_UP(scan * fraction[file],
2918                                                         denominator);
2919                          break;
2920                  case SCAN_FILE:
2921                  case SCAN_ANON:
2922                          /* Scan one type exclusively */
2923                          if ((scan_balance == SCAN_FILE) != file)
2924                                  scan = 0;
2925                          break;
2926                  default:
2927                          /* Look ma, no brain */
2928                          BUG();
2929                  }
2930
2931                  nr[lru] = scan;
2932          }
2933 }
```

<!-- src: P1043-02 -->
清单 11-49：`mm/vmscan.c`：`get_scan_count()` 计算扫描平衡

<!-- src: P1043-03 -->
清单 11-49 所考察的 `get_scan_count()` 部分，为输出数组 `nr` 填入每条 LRU 要扫描的页数。

<!-- src: P1043-04 -->
这里用 `for_each_evictable_lru()` 宏依次遍历非活跃匿名、活跃匿名、非活跃文件后备、活跃文件后备 LRU，并在每轮将 `enum lru_list` 类型的变量 `lru` 设为对应链表。

<!-- src: P1043-05 -->
通过 `lruvec_lru_size()` 计算每条 LRU 链表的大小；在不使用 cgroup 时，只需将该数量按优先级右移，作为各 LRU 要扫描的基本页数。

<!-- src: P1043-06 -->
对于每一种扫描模式，检查是否需要调整扫描数量。`SCAN_EQUAL` 按定义无需调整，因为它只是按各链表经优先级调整后的页数进行扫描。

<!-- src: P1043-07 -->
为了判断当前考察的是否为文件后备 LRU，每轮循环开始时定义布尔变量 `file`，用 `is_file_lru()` 得出其值，以便正确处理匿名页簇与文件后备页簇之间的差异。

<!-- src: P1043-08 -->
在 `SCAN_FRACT` 模式下，把先前算出的比例应用于要扫描的页数。注意，如果禁用 cgroup，`mem_cgroup_online()` 默认返回 `true`。

<!-- src: P1043-09 -->
`div64_u64()` 使无符号 64 位除法在 32 位架构上也能安全执行。

<!-- src: P1043-10 -->
最后，对于 `SCAN_FILE` 和 `SCAN_ANON` 模式，把全部扫描页数分配给文件后备页簇或匿名页簇中的一种。

<!-- src: P1043-11 -->
考察完这个函数，就可以在 `shrink_lruvec()` 中看它如何使用；第 11.5.5 节清单 11-51 将考察后者。

<!-- page: 1044 -->

<!-- src: P1044-01 -->
### 11.5.5 缩减 LRU 向量

<!-- src: P1044-02; original figure and labels preserved in PDF snapshot -->
![图 11-17 原书图：缩减 LRU 向量的代码路径](../images/page-1044-vector-snapshot.png)

<!-- src: P1044-03 -->
图 11-17：回收机制：缩减 LRU 向量的代码路径

<!-- src: P1044-04 -->
从图 11-17 可见，执行 `shrink_node()` 之后（详见第 11.5.3 节清单 11-40），接下来调用 `shrink_node_memcgs()`；我们在清单 11-50 中考察它（省略范围外的 cgroup 和实时调度逻辑）。

<!-- src: P1044-05 -->
```c
3136 static void shrink_node_memcgs(pg_data_t *pgdat, struct scan_control *sc)
3137 {
...
3180          shrink_lruvec(lruvec, sc);
3181
3182          shrink_slab(sc->gfp_mask, pgdat->node_id, memcg,
3183                         sc->priority);
...
3192 }
```

<!-- src: P1044-06 -->
清单 11-50：`mm/vmscan.c`：`shrink_node_memcgs()`

<!-- src: P1044-07 -->
`shrink_node_memcgs()` 的大部分内容涉及 cgroup 逻辑，不在本书讨论范围内。不过，无论是否启用 cgroup，都会调用 `shrink_lruvec()`，按照指定的 `struct scan_control` 对象对该节点进行回收；清单 11-51 将考察这一函数。

<!-- src: P1044-08 -->
**注意** 还会调用 `shrink_slab()`，让 slab 内存释放未使用的缓存内存。不过，这完全不在本书讨论范围内。

<!-- src: P1044-09 -->
图 11-18 展示了 `shrink_lruvec()` 的逻辑。

<!-- page: 1045 -->

<!-- src: P1045-01; original figure and labels preserved in PDF snapshot -->
![图 11-18 原书图：shrink_lruvec() 逻辑](../images/page-1045-vector-snapshot.png)

<!-- src: P1045-02 -->
图 11-18：`shrink_lruvec()` 逻辑

<!-- page: 1046 -->

<!-- src: P1046-01 -->
**注意** 图 11-18 所说的“扫描较多”与“扫描较少”，指的是相对于目标扫描页数的比例。因此，即使文件后备 LRU 向量与匿名 LRU 向量实际扫描了完全相同的页数，原本目标页数较少的一方也被视为“扫描较多”，原本目标页数较多的一方则被视为“扫描较少”。

<!-- src: P1046-02 -->
我们从清单 11-51 开始考察 `shrink_lruvec()`（省略范围外的 cgroup、实时调度和块设备插入逻辑）。

<!-- src: P1046-03 -->
```c
2950 static void shrink_lruvec(struct lruvec *lruvec, struct scan_control *sc)
2951 {
2952          unsigned long nr[NR_LRU_LISTS];
2953          unsigned long targets[NR_LRU_LISTS];
2954          unsigned long nr_to_scan;
2955          enum lru_list lru;
2956          unsigned long nr_reclaimed = 0;
2957          unsigned long nr_to_reclaim = sc->nr_to_reclaim;
...
2959          bool scan_adjusted;
2960
2961          get_scan_count(lruvec, sc, nr);
2962
2963          /* Record the original scan target for proportional adjustments later */
2964          memcpy(targets, nr, sizeof(nr));
2965
2966          /*
2967           * Global reclaiming within direct reclaim at DEF_PRIORITY is a normal
2968           * event that can occur when there is little memory pressure e.g.
2969           * multiple streaming readers/writers. Hence, we do not abort scanning
2970           * when the requested number of pages are reclaimed when scanning at
2971           * DEF_PRIORITY on the assumption that the fact we are direct
2972           * reclaiming implies that kswapd is not keeping up and it is best to
2973           * do a batch of work at once. For memcg reclaim one check is made to
2974           * abort proportional reclaim if either the file or anon lru has already
2975           * dropped to zero at the first pass.
2976           */
2977          scan_adjusted = (!cgroup_reclaim(sc) && !current_is_kswapd() &&
2978                           sc->priority == DEF_PRIORITY);
```

<!-- src: P1046-04 -->
清单 11-51：`mm/vmscan.c`：`shrink_lruvec()` 前置部分

<!-- src: P1046-05 -->
清单 11-51 中的 `shrink_lruvec()` 开头先调用 `get_scan_count()`（见第 11.5.4 节清单 11-47），确定文件后备与匿名、非活跃与活跃各 LRU 向量要扫描的页数，并将结果全部保存在局部数组 `nr` 中。

<!-- src: P1046-06 -->
然后将这些值复制到 `targets` 数组，便于随后修改 `nr`，同时保留原始目标值。

<!-- page: 1047 -->

<!-- src: P1047-01 -->
接下来判断当前是否在执行直接回收，且处于默认优先级；如果是，就启用“调整后的”扫描（这里不考虑 cgroup；注意，禁用 cgroup 时 `cgroup_reclaim()` 返回 `false`）。

<!-- src: P1047-02 -->
在此模式下，忽略 `struct scan_control->nr_to_reclaim` 目标，改为一直循环，直到扫描完 `nr` 指定的所有页。

<!-- src: P1047-03 -->
如注释所述，理由是此时尚未承受严重内存压力（因为处于默认优先级），而直接回收已经被调用，说明原先设置的目标不足以应对当前这点内存压力。

<!-- src: P1047-04 -->
默认优先级 `DEF_PRIORITY` 硬编码为 12，只扫描 LRU 链表的 1/4096，因此在通常情况下应相对安全。

<!-- src: P1047-05 -->
完成状态设置并确定是否需要调整扫描模式后，进入清单 11-52 所示的核心回收循环。

<!-- src: P1047-06 -->
```c
2981          while (nr[LRU_INACTIVE_ANON] || nr[LRU_ACTIVE_FILE] ||
2982                                          nr[LRU_INACTIVE_FILE]) {
2983                  unsigned long nr_anon, nr_file, percentage;
2984                  unsigned long nr_scanned;
2985
2986                  for_each_evictable_lru(lru) {
2987                          if (nr[lru]) {
2988                                  nr_to_scan = min(nr[lru], SWAP_CLUSTER_MAX);
2989                                  nr[lru] -= nr_to_scan;
2990
2991                                  nr_reclaimed += shrink_list(lru, nr_to_scan,
2992                                                              lruvec, sc);
2993                          }
2994                  }
...
2998                  if (nr_reclaimed < nr_to_reclaim || scan_adjusted)
2999                          continue;
```

<!-- src: P1047-07 -->
清单 11-52：`mm/vmscan.c`：`shrink_lruvec()` 主回收循环

<!-- src: P1047-08 -->
只要还有待扫描的非活跃匿名页、活跃文件后备页或非活跃文件后备页，就继续循环；如果只剩活跃匿名页，则另行处理。

<!-- src: P1047-09 -->
逐一遍历各条 LRU 链表（包括活跃匿名页），每批最多回收 `SWAP_CLUSTER_MAX` 个页。无论是否真正回收，都会立即从 `nr` 中扣除这批页数；需要扫描的页数为零的 LRU 向量则跳过。

<!-- src: P1047-10 -->
实际回收由 `shrink_list()` 执行，稍后将在清单 11-55 中考察。它返回真正回收的页数，我们将其累加到 `nr_reclaimed`。

<!-- page: 1048 -->

<!-- src: P1048-01 -->
完成第一轮回收后，检查是否尚未扫描全部所需页数，或者是否启用了调整后的扫描模式；只要满足其中之一，就重复循环，直到 `nr` 中计数的页都扫描完，但活跃匿名页除外。

<!-- src: P1048-02 -->
接下来执行回收后的逻辑，如清单 11-53 所示。

<!-- src: P1048-03a -->
```c
3001                  /*
3002                   * For kswapd and memcg, reclaim at least the number of pages
3003                   * requested. Ensure that the anon and file LRUs are scanned
3004                   * proportionally what was requested by get_scan_count(). We
3005                   * stop reclaiming one LRU and reduce the amount scanning
3006                   * proportional to the original scan target.
3007                   */
3008                  nr_file = nr[LRU_INACTIVE_FILE] + nr[LRU_ACTIVE_FILE];
3009                  nr_anon = nr[LRU_INACTIVE_ANON] + nr[LRU_ACTIVE_ANON];
3010
3011                  /*
3012                   * It's just vindictive to attack the larger once the smaller
3013                   * has gone to zero. And given the way we stop scanning the
3014                   * smaller below, this makes sure that we only make one nudge
3015                   * towards proportionality once we've got nr_to_reclaim.
3016                   */
3017                  if (!nr_file || !nr_anon)
3018                          break;
3019
3020                  if (nr_file > nr_anon) {
3021                          unsigned long scan_target = targets[LRU_INACTIVE_ANON] +
3022                                                  targets[LRU_ACTIVE_ANON] + 1;
3023                          lru = LRU_BASE;
3024                          percentage = nr_anon * 100 / scan_target;
3025                  } else {
3026                          unsigned long scan_target = targets[LRU_INACTIVE_FILE] +
3027                                                  targets[LRU_ACTIVE_FILE] + 1;
3028                          lru = LRU_FILE;
3029                          percentage = nr_file * 100 / scan_target;
3030                  }
3031
3032                  /* Stop scanning the smaller of the LRU */
3033                  nr[lru] = 0;
3034                  nr[lru + LRU_ACTIVE] = 0;
3035
3036                  /*
3037                   * Recalculate the other LRU scan count based on its original
3038                   * scan target and the percentage scanning already complete
3039                   */
```

<!-- page: 1049 -->

<!-- src: P1049-01b -->
```c
3040                  lru = (lru == LRU_FILE) ? LRU_BASE : LRU_FILE;
3041                  nr_scanned = targets[lru] - nr[lru];
3042                  nr[lru] = targets[lru] * (100 - percentage) / 100;
3043                  nr[lru] -= min(nr[lru], nr_scanned);
3044
3045                  lru += LRU_ACTIVE;
3046                  nr_scanned = targets[lru] - nr[lru];
3047                  nr[lru] = targets[lru] * (100 - percentage) / 100;
3048                  nr[lru] -= min(nr[lru], nr_scanned);
3049
3050                  scan_adjusted = true;
3051          }
```

<!-- src: P1049-02 -->
清单 11-53：`mm/vmscan.c`：`shrink_lruvec()` 回收循环后处理

<!-- src: P1049-03 -->
清单 11-54 所考察的 `shrink_lruvec()` 部分，旨在维持 `get_scan_count()` 表达的各 LRU 向量之间的比例（见第 11.5.4 节清单 11-47）。

<!-- src: P1049-04 -->
由于每批最多处理 `SWAP_CLUSTER_MAX` 个页（硬编码为 32），有可能在达到或超过回收目标时，根本没有保持 swappiness 要求的文件后备页与匿名页之间的比例。

<!-- src: P1049-05 -->
这里的逻辑试图纠正这一点：首先彻底停止扫描已经扫描得较多的链表。毕竟，已经扫描的页无法撤销扫描，只能通过增加后续扫描来调整比例；在原先扫描得较少的链表上增加扫描最有效。

<!-- src: P1049-06 -->
首先，分别汇总文件后备与匿名页的活跃、非活跃链表中还有多少页待扫描。

<!-- src: P1049-07 -->
如果任一总数为零，就中止调整；否则可能使另一类链表的目标也降为零，造成不必要的回收停顿。

<!-- src: P1049-08 -->
否则，继续判断文件后备页和匿名页哪一类还有更多页待扫描（即此前扫描较少的一类），分别由 `nr_file` 和 `nr_anon` 保存。

<!-- src: P1049-09 -->
对于剩余页较多的一类，我们清除另一类的目标，使回收仅针对扫描较多的链表，并保存扫描较多的链表尚待扫描的页数百分比。

<!-- src: P1049-10 -->
这样做是为了利用这个百分比，使扫描较少的链表最终达到一个互补的已扫描百分比。

<!-- src: P1049-11 -->
`get_scan_count()` 的输出（见清单 11-47）使文件后备页与匿名页的比例总是彼此互补。例如，若扫描 20% 的文件后备页，就扫描 80% 的匿名页；一类页的已扫描比例，等于 100% 减去另一类页的已扫描比例（此时扫描数量已经按回收优先级截断）。更多细节见第 11.5.4 节。

<!-- page: 1050 -->

<!-- src: P1050-01 -->
为了恢复比例，这里应用同样的逻辑：既然知道扫描较多的链表已扫描了其目标页数的多少比例，就简单地将互补比例，也就是 100% 减去该百分比，设为扫描较少链表的目标。

<!-- src: P1050-02 -->
此外，还要扣除已扫描的页数，以免超过目标，并将结果下限设为零。

<!-- src: P1050-03 -->
最后，设置调整后的扫描模式，使这套逻辑只执行一次，并确保确实扫描到目标页数。然后重新循环，执行图 11-18 所示的调整后扫描。

<!-- src: P1050-04 -->
一个具体例子更容易理解。假设 `struct scan_control->nr_to_reclaim` 为 128，而 `get_scan_count()`（见清单 11-47）将匿名页目标设为总计 128 页、平均分配给两条链表，并将文件后备页目标设为总计 256 页、平均分配给两条链表。

<!-- src: P1050-05 -->
初始的页回收目标见表 11-1。

<!-- src: P1050-06 -->
表 11-1：比例示例，第一部分

<!-- src: P1050-07 -->
| LRU | 目标扫描页数 | 目标比例 |
|---|---:|---:|
| 非活跃匿名 | 64 | 10% |
| 活跃匿名 | 64 | 10% |
| 非活跃文件后备 | 256 | 40% |
| 活跃文件后备 | 256 | 40% |

<!-- src: P1050-08 -->
注意，这意味着文件后备页占 80%、匿名页占 20%。每条 LRU 向量各循环一次后，假定扫描的页全部回收，就达到了 `struct scan_control->nr_to_reclaim` 目标。

<!-- src: P1050-09 -->
但这完全没有形成按比例的扫描；实际上我们对各链表扫描的数量完全相同，如表 11-2 所示。

<!-- src: P1050-10 -->
表 11-2：比例示例，第二部分

<!-- src: P1050-11 -->
| LRU | 剩余扫描页数 | 已扫描页数 | 已扫描比例 | 已扫描／目标比例 |
|---|---:|---:|---:|---:|
| 非活跃匿名 | 32 | 32 | 25% | 50% |
| 活跃匿名 | 32 | 32 | 25% | 50% |
| 非活跃文件后备 | 224 | 32 | 25% | 12.5% |
| 活跃文件后备 | 224 | 32 | 25% | 12.5% |

<!-- src: P1050-12 -->
表 11-2 清楚表明了问题：我们已达到回收目标，但已扫描比例与 `get_scan_count()`（见清单 11-47）的规定毫无关系。

<!-- src: P1050-13 -->
此外，显然匿名页一侧几乎没有调整余地：再扫描一批 `SWAP_CLUSTER_MAX` 个页，匿名 LRU 向量就会耗尽。这与我们打算大幅多扫描文件后备页的目标背道而驰。

<!-- src: P1050-14 -->
因此可以理解，为何只扫描此前扫描较少的页——也就是剩余待扫描页数较多的那一类——是合理的。

<!-- page: 1051 -->

<!-- src: P1051-01 -->
当前尚可扫描 448 个文件后备页，却只有 64 个匿名页；因此，扫描更多文件后备页显然更有利于纠正比例。

<!-- src: P1051-02 -->
在这个例子中，清单 11-53 算法使用的百分比等于 32 除以目标值 64，即 50%。

<!-- src: P1051-03 -->
所以，每条非活跃和活跃文件后备 LRU 向量的新目标是 256 的 50%，即 128 页；减去已经扫描的 32 页，还各有 96 页待扫描。调整后的扫描模式只扫描文件后备 LRU 向量，总共再扫描 192 页。

<!-- src: P1051-04 -->
假设按这些比例成功扫描，最终的合计结果如表 11-3 所示。

<!-- src: P1051-05 -->
表 11-3：比例示例，第三部分

<!-- src: P1051-06 -->
| LRU | 已扫描页数 | 已扫描比例 | 已扫描／目标比例 |
|---|---:|---:|---:|
| 非活跃匿名 | 32 | 10% | 50% |
| 活跃匿名 | 32 | 10% | 50% |
| 非活跃文件后备 | 128 | 40% | 50% |
| 活跃文件后备 | 128 | 40% | 50% |

<!-- src: P1051-07 -->
表 11-3 展示了每条 LRU 向量最终的扫描页数：匿名页链表维持最初扫描的 32 页；每条文件后备向量则在最初 32 页之外，再扫描 96 页。

<!-- src: P1051-08 -->
我们总共扫描了（也可能回收了）320 页，是请求回收页数的 2.5 倍，但保持了要求的比例。

<!-- src: P1051-09 -->
**注意** 我们完成了 `get_scan_count()` 目标的 50%（见清单 11-47）。但在间接回收，或处于低于默认优先级的直接回收中，我们并不打算达到这些目标；目标只是回收页数达到或超过请求的数量。

<!-- src: P1051-10 -->
完成这套逻辑后，或此前按上述条件提前退出后，执行清单 11-54 所示的循环后逻辑。

<!-- src: P1051-11 -->
```c
3053          sc->nr_reclaimed += nr_reclaimed;
3054
3055          /*
3056           * Even if we did not try to evict anon pages at all, we want to
3057           * rebalance the anon lru active/inactive ratio.
3058           */
3059          if (can_age_anon_pages(lruvec_pgdat(lruvec), sc) &&
3060              inactive_is_low(lruvec, LRU_INACTIVE_ANON))
3061                  shrink_active_list(SWAP_CLUSTER_MAX, lruvec,
3062                                     sc, LRU_ACTIVE_ANON);
3063 }
```

<!-- src: P1051-12 -->
清单 11-54：`mm/vmscan.c`：`shrink_lruvec()` 末尾部分

<!-- src: P1051-13a -->
在 `shrink_lruvec()` 结束时，如清单 11-54 所示，我们直接检查是否能使匿名页老化，也就是

<!-- page: 1052 -->

<!-- src: P1052-01b -->
`can_age_anon_pages()` 是否返回 `true`。除了 NUMA 降级的情况，该函数只检查是否至少有一个可用的交换页。

<!-- src: P1052-02 -->
然后通过 `inactive_is_low()` 检查非活跃匿名 LRU 向量是否按比例过小（见第 11.5.3 节清单 11-42）。

<!-- src: P1052-03 -->
如果是，就通过 `shrink_active_list()` 缩减活跃链表（见第 11.5.7 节清单 11-56）。

<!-- src: P1052-04 -->
**注意** 第 11.4.4 节讨论间接回收时指出，活跃匿名页簇需要持续老化，因此在间接回收中，我们特别注意维持足够大的非活跃匿名页簇 LRU 链表。因为 `get_scan_count()` 很可能认为不应回收活跃匿名页簇，例如在缓存修剪模式下。更多信息见第 11.5.7 节。

<!-- src: P1052-05 -->
### 11.5.6 缩减单条 LRU 链表

<!-- src: P1052-06; original figure and labels preserved in PDF snapshot -->
![图 11-19 原书图：缩减单条 LRU 链表的代码路径](../images/page-1052-vector-snapshot.png)

<!-- src: P1052-07 -->
图 11-19：回收机制：缩减单条 LRU 链表的代码路径

<!-- src: P1052-08 -->
现在处理的粒度已达到单条 LRU 向量，无论它是文件后备还是匿名、非活跃还是活跃。负责缩减它的是 `shrink_list()`，见清单 11-55。该函数由 `shrink_lruvec()` 调用（见清单 11-51），如第 11.5.5 节所述。

<!-- src: P1052-09a -->
```c
2663 static unsigned long shrink_list(enum lru_list lru, unsigned long nr_to_scan,
2664                                   struct lruvec *lruvec, struct scan_control *sc)
2665 {
2666          if (is_active_lru(lru)) {
2667                  if (sc->may_deactivate & (1 << is_file_lru(lru)))
2668                          shrink_active_list(nr_to_scan, lruvec, sc, lru);
2669                  else
2670                          sc->skipped_deactivate = 1;
2671                  return 0;
2672          }
```

<!-- page: 1053 -->

<!-- src: P1053-01b -->
```c
2673
2674          return shrink_inactive_list(nr_to_scan, lruvec, sc, lru);
2675 }
```

<!-- src: P1053-02 -->
清单 11-55：`mm/vmscan.c`：`shrink_list()`

<!-- src: P1053-03 -->
`shrink_list()` 相当直接：如果它处理的是活跃 LRU（文件后备或匿名，由 `is_active_lru()` 检查），就检查 `struct scan_control->may_deactivate` 是否允许页簇降级，并用 `is_file_lru()` 判断该 LRU 是否为文件后备，从而选取相应的 `DEACTIVATE_ANON` 或 `DEACTIVATE_FILE` 位。

<!-- src: P1053-04 -->
如果允许，就通过 `shrink_active_list()` 缩减活跃链表，也就是让该 LRU 向量中的页簇降级（见清单 11-56），如第 11.5.7 节所述。如果不允许，就设置 `struct scan_control->skipped_deactivate`，让直接回收的 `do_try_to_free_pages()` 在需要时选择强制降级（见第 11.3 节清单 11-20）。如果处理的是非活跃 LRU，就通过 `shrink_inactive_list()` 缩减非活跃链表，也就是执行回收（见清单 11-61），将在第 11.5.9 节考察。

<!-- src: P1053-05 -->
### 11.5.7 缩减活跃链表

<!-- src: P1053-06; original figure and labels preserved in PDF snapshot -->
![图 11-20 原书图：缩减活跃链表的代码路径](../images/page-1053-vector-snapshot.png)

<!-- src: P1053-07 -->
图 11-20：回收机制：缩减活跃链表的代码路径

<!-- src: P1053-08 -->
如第 11.2 节和第 11.5.9 节更详细的说明所述，LRU 中有活跃链表和非活跃链表。页簇通常先进入非活跃链表；回收时，通过硬件设置、软件可清除的页表访问标志，检查它们自上次检查以来是否被访问。如果被访问，就将其标记为已引用；再次遇到时，若又被访问，便提升到活跃链表。

<!-- page: 1054 -->

<!-- src: P1054-01 -->
活跃链表中的页簇通常在发生抖动，或者非活跃链表小到应从活跃链表转移页簇时降级。

<!-- src: P1054-02 -->
总体而言，回收更倾向于持续扫描文件后备页簇，因此会调用 `shrink_list()`（见清单 11-55），且 `struct scan_control->may_deactivate` 已设置 `DEACTIVATE_FILE` 标志。

<!-- src: P1054-03 -->
但匿名页簇可能不会如此持续地得到处理，因此我们必须额外确保持续让页簇降级：在间接回收（见第 11.4.4 节）和缩减 LRU 向量（见第 11.5.5 节）时，主动把页簇从活跃匿名链表移到非活跃链表。

<!-- src: P1054-04 -->
无论哪种情况，只有在发生抖动，或者 `inactive_is_low()` 判断非活跃链表太小、无法维持活跃与非活跃链表之间所需的平衡时，才会降级（见第 11.5.3 节清单 11-42）。

<!-- src: P1054-05 -->
负责将页簇从活跃链表移到非活跃链表的是 `shrink_active_list()`，见清单 11-56（省略范围外的统计更新、实时内核调度逻辑、缓冲区头处理、cgroup 处理和跟踪钩子）。

<!-- src: P1054-06a -->
```c
2492 /*
2493  * shrink_active_list() moves folios from the active LRU to the inactive LRU.
2494  *
2495  * We move them the other way if the folio is referenced by one or more
2496  * processes.
2497  *
2498  * If the folios are mostly unmapped, the processing is fast and it is
2499  * appropriate to hold lru_lock across the whole operation. But if
2500  * the folios are mapped, the processing is slow (folio_referenced()), so
2501  * we should drop lru_lock around each folio. It's impossible to balance
2502  * this, so instead we remove the folios from the LRU while processing them.
2503  * It is safe to rely on the active flag against the non-LRU folios in here
2504  * because nobody will play with that bit on a non-LRU folio.
2505  *
2506  * The downside is that we have to touch folio->_refcount against each folio.
2507  * But we had to alter folio->flags anyway.
2508  */
2509 static void shrink_active_list(unsigned long nr_to_scan,
2510                                 struct lruvec *lruvec,
2511                                 struct scan_control *sc,
2512                                 enum lru_list lru)
2513 {
2514          unsigned long nr_taken;
2515          unsigned long nr_scanned;
2516          unsigned long vm_flags;
2517          LIST_HEAD(l_hold);      /* The folios which were snipped off */
2518          LIST_HEAD(l_active);
2519          LIST_HEAD(l_inactive);
```

<!-- page: 1055 -->

<!-- src: P1055-01b -->
```c
2520          unsigned nr_deactivate, nr_activate;
2521          unsigned nr_rotated = 0;
2522          int file = is_file_lru(lru);
2523          struct pglist_data *pgdat = lruvec_pgdat(lruvec);
2524
2525          lru_add_drain();
2526
2527          spin_lock_irq(&lruvec->lru_lock);
2528
2529          nr_taken = isolate_lru_pages(nr_to_scan, lruvec, &l_hold,
2530                                       &nr_scanned, sc, lru);
...
2538          spin_unlock_irq(&lruvec->lru_lock);
2539
2540          while (!list_empty(&l_hold)) {
2541                  struct folio *folio;
...
2544                  folio = lru_to_folio(&l_hold);
2545                  list_del(&folio->lru);
2546
2547                  if (unlikely(!folio_evictable(folio))) {
2548                          folio_putback_lru(folio);
2549                          continue;
2550                  }
...
2560                  /* Referenced or rmap lock contention: rotate */
2561                  if (folio_referenced(folio, 0, sc->target_mem_cgroup,
2562                                       &vm_flags) != 0) {
2563                  /*
2564                   * Identify referenced, file-backed active folios and
2565                   * give them one more trip around the active list. So
2566                   * that executable code get better chances to stay in
2567                   * memory under moderate memory pressure. Anon folios
2568                   * are not likely to be evicted by use-once streaming
2569                   * IO, plus JVM can create lots of anon VM_EXEC folios,
2570                   * so we ignore them here.
2571                   */
2572                  if ((vm_flags & VM_EXEC) && folio_is_file_lru(folio)) {
2573                          nr_rotated += folio_nr_pages(folio);
2574                          list_add(&folio->lru, &l_active);
2575                          continue;
2576                  }
2577          }
2578
2579          folio_clear_active(folio);      /* we are de-activating */
```

<!-- page: 1056 -->

<!-- src: P1056-01c -->
```c
2580          folio_set_workingset(folio);
2581          list_add(&folio->lru, &l_inactive);
2582          }
2583
2584          /*
2585           * Move folios back to the lru list.
2586           */
2587          spin_lock_irq(&lruvec->lru_lock);
2588
2589          nr_activate = move_pages_to_lru(lruvec, &l_active);
2590          nr_deactivate = move_pages_to_lru(lruvec, &l_inactive);
2591          /* Keep all free folios in l_active list */
2592          list_splice(&l_inactive, &l_active);
...
2598          spin_unlock_irq(&lruvec->lru_lock);
...
2601          free_unref_page_list(&l_active);
...
2604 }
```

<!-- src: P1056-02 -->
清单 11-56：`mm/vmscan.c`：`shrink_active_list()`

<!-- src: P1056-03 -->
`shrink_active_list()` 维护三条链表：`l_hold` 保存从原 LRU 链表隔离的页簇，`l_active` 保存打算放回活跃链表的页簇，`l_inactive` 保存打算通过放到非活跃链表末尾而降级的页簇。

<!-- src: P1056-04 -->
首先通过 `lru_add_drain()` 排空已缓存、待各批次装满后放入 LRU 向量的成批页簇（页簇批次详见第 11.7 节；该函数见第 11.7.12 节清单 11-110）。然后获取保护 `struct lruvec` 的锁。禁用 cgroup 时，该数据结构按节点设置，包含每一条独立的 LRU 向量。更多信息见第 11.2.1 节。

<!-- src: P1056-05 -->
**注意** `struct lruvec->lru_lock` 的争用非常激烈，因此内核极力缩短持有它的时间。

<!-- src: P1056-06 -->
持有 LRU 锁后，从链表隔离 LRU 页簇，放入 `l_hold`；尝试扫描 `nr_to_scan` 个页，并把实际扫描页数存入 `nr_scanned`。

<!-- src: P1056-07 -->
这一操作由 `isolate_lru_pages()` 完成，见第 11.5.8 节清单 11-57。它还递增每个隔离页簇的引用计数，将其固定在内存中。

<!-- src: P1056-08 -->
该函数返回隔离页簇所包含的基本页数，存入 `nr_taken`。

<!-- src: P1056-09 -->
页簇隔离后，我们迅速释放锁，然后遍历 `l_hold` 链表。

<!-- src: P1056-10 -->
与回收本身一样，我们从链表末尾向前遍历，通过 `lru_to_folio()` 取得尾端页簇。

<!-- page: 1057 -->

<!-- src: P1057-01 -->
加入隔离页簇链表的每个页簇，都通过其 `struct folio->lru` 链表节点字段记录在 `l_hold` 中的位置。

<!-- src: P1057-02 -->
因此，先通过 `list_del()` 将页簇移出该链表，以便放入判断后选定的链表。

<!-- src: P1057-03 -->
接着谨慎检查页簇是否经过 `mlock()` 锁定，或以其他方式标记为不可逐出。如果是，就中止这次操作，通过 `folio_putback_lru()` 把页簇放回相应的 LRU 链表（该函数最终调用 `folio_add_lru()`，见第 11.7.5 节清单 11-88；它也会撤销先前增加的页簇引用计数）。

<!-- src: P1057-04 -->
再考虑一个边缘情况：如果根据硬件设置、软件清除的页表访问标志，由反向映射函数 `folio_referenced()`（见第 7 章）判定页簇自上次检查以来在任意映射中被访问，且它是映射可执行代码的文件后备页簇，就一直将其保留在活跃链表中，并加入 `l_active`。

<!-- src: P1057-05 -->
其他情况下，一律清除 `PG_active` 标志，设置 `PG_workingset` 以表明该页簇曾经活跃（工作集概述见第 11.5.2 节），再将它加入 `l_inactive`。

<!-- src: P1057-06 -->
循环结束后，由于要修改 LRU 向量，我们再次取得 `struct lruvec->lru_lock`，分别通过 `move_pages_to_lru()` 将非活跃与活跃页簇移到相应链表（该函数见第 11.5.8 节清单 11-60）。

<!-- src: P1057-07 -->
随后处理 `move_pages_to_lru()` 工作方式中的一个特殊点：如果撤销隔离时增加的页簇引用计数后发现应释放该页簇，就将释放操作积攒成批；`move_pages_to_lru()` 会把待释放页簇留在传给它的输入链表中。

<!-- src: P1057-08 -->
通过 `list_splice()` 将这两条链表合并到 `l_active`，再交给 `free_unref_page_list()`，把页簇释放回物理分配器（物理内存分配器详见第 2 章）。

<!-- src: P1057-09 -->
**注意** 重要的是，页簇会不加区别地从活跃链表移到非活跃链表（`VM_EXEC` 边缘情况除外），这里并不作其他判断；一旦决定缩减活跃链表，就把这些页簇放到非活跃链表中，成为潜在的回收对象。

<!-- src: P1057-10 -->
### 11.5.8 隔离 LRU 页簇

<!-- src: P1057-11 -->
缩减 LRU 链表的操作可分为两步：先把页簇从链表中隔离，并注意确保在隔离过程中它们保持稳定、未在我们眼前发生变化；再真正缩减它们。

<!-- src: P1057-12 -->
LRU 页簇由 `isolate_lru_pages()` 隔离；我们从清单 11-57 开始考察它（省略范围外的数据预取逻辑、跟踪钩子和统计记录）。

<!-- src: P1057-13 -->
该函数假定已持有 `struct lruvec->lru_lock`。

<!-- src: P1057-14a -->
```c
2117 /*
2118  * Isolating page from the lruvec to fill in @dst list by nr_to_scan times.
```

<!-- page: 1058 -->

<!-- src: P1058-01b -->
```c
2119  *
2120  * lruvec->lru_lock is heavily contended. Some of the functions that
2121  * shrink the lists perform better by taking out a batch of pages
2122  * and working on them outside the LRU lock.
2123  *
2124  * For pagecache intensive workloads, this function is the hottest
2125  * spot in the kernel (apart from copy_*_user functions).
2126  *
2127  * Lru_lock must be held before calling this function.
2128  *
2129  * @nr_to_scan: The number of eligible pages to look through on the list.
2130  * @lruvec:     The LRU vector to pull pages from.
2131  * @dst:        The temp list to put pages on to.
2132  * @nr_scanned: The number of pages that were scanned.
2133  * @sc:         The scan_control struct for this reclaim session
2134  * @lru:        LRU list id for isolating
2135  *
2136  * returns how many pages were moved onto *@dst.
2137  */
2138 static unsigned long isolate_lru_pages(unsigned long nr_to_scan,
2139                  struct lruvec *lruvec, struct list_head *dst,
2140                  unsigned long *nr_scanned, struct scan_control *sc,
2141                  enum lru_list lru)
2142 {
2143          struct list_head *src = &lruvec->lists[lru];
2144          unsigned long nr_taken = 0;
...
2148          unsigned long scan, total_scan, nr_pages;
2149          LIST_HEAD(folios_skipped);
2150
2151          total_scan = 0;
2152          scan = 0;
```

<!-- src: P1058-02 -->
清单 11-57：`mm/vmscan.c`：`isolate_lru_pages()` 前置部分

<!-- src: P1058-03 -->
`isolate_lru_pages()` 首先设置局部变量，包括 `folios_skipped` 链表，用来保存因各种原因决定跳过的页簇。

<!-- src: P1058-04 -->
把 `src` 链表设为要隔离的 LRU 向量；由输入的 `enum lru_list` 值指定它是 `struct lruvec` 的非活跃匿名、活跃匿名、非活跃文件后备还是活跃文件后备 LRU 链表。

<!-- src: P1058-05 -->
完成这些设置后，遍历链表中的页簇，如清单 11-58 所示。

<!-- src: P1058-06a -->
```c
2153          while (scan < nr_to_scan && !list_empty(src)) {
2154                  struct list_head *move_to = src;
2155                  struct folio *folio;
2156
```

<!-- page: 1059 -->

<!-- src: P1059-01b -->
```c
2157                  folio = lru_to_folio(src);
...
2160                  nr_pages = folio_nr_pages(folio);
2161                  total_scan += nr_pages;
2162
2163                  if (folio_zonenum(folio) > sc->reclaim_idx) {
...
2165                          move_to = &folios_skipped;
2166                          goto move;
2167                  }
2168
2169                  /*
2170                   * Do not count skipped folios because that makes the function
2171                   * return with no isolated folios if the LRU mostly contains
2172                   * ineligible folios. This causes the VM to not reclaim any
2173                   * folios, triggering a premature OOM.
2174                   * Account all pages in a folio.
2175                   */
2176                  scan += nr_pages;
2177
2178                  if (!folio_test_lru(folio))
2179                          goto move;
2180                  if (!sc->may_unmap && folio_mapped(folio))
2181                          goto move;
2182
2183                  /*
2184                   * Be careful not to clear the lru flag until after we're
2185                   * sure the folio is not being freed elsewhere -- the
2186                   * folio release code relies on it.
2187                   */
2188                  if (unlikely(!folio_try_get(folio)))
2189                          goto move;
2190
2191                  if (!folio_test_clear_lru(folio)) {
2192                          /* Another thread is already isolating this folio */
2193                          folio_put(folio);
2194                          goto move;
2195                  }
2196
2197                  nr_taken += nr_pages;
...
2199                  move_to = dst;
2200 move:
2201                  list_move(&folio->lru, move_to);
2202          }
```

<!-- src: P1059-02 -->
清单 11-58：`mm/vmscan.c`：`isolate_lru_pages()` 主循环

<!-- page: 1060 -->

<!-- src: P1060-01 -->
清单 11-58 所考察的 `isolate_lru_pages()` 部分，遍历输入 LRU 向量中的页簇，并通过 `lru_to_folio()` 取出链表尾端的页簇。

<!-- src: P1060-02 -->
**注意** 回顾一下：页簇加入 LRU 链表时放在表头，而回收从表尾读取。因此，隔离时从 LRU 链表表尾取得页簇，正符合这些链表预期的工作方式。

<!-- src: P1060-03 -->
此时尚未从 LRU 链表取出该页簇，我们会谨慎处理。先通过 `folio_nr_pages()` 确定页簇包含的基本页数，并加到已扫描页簇的累计数 `total_scan` 中。

<!-- src: P1060-04 -->
注意，`scan` 只统计未跳过的页簇；循环中将它与 `nr_to_scan` 比较，以免只扫描了一批不符合条件的页簇，却一个也没有隔离。

<!-- src: P1060-05 -->
每个页簇最终移到哪里，取决于 `move_to` 变量；它最初设为 `src`，即将页簇放回原链表。

<!-- src: P1060-06 -->
如果页簇所在内存区的索引高于触发回收的失败分配可使用的最高内存区索引，就跳过该页簇；这个上限保存在 `struct scan_control->reclaim_idx` 中（节点和内存区详见第 2 章第 2.4 节）。

<!-- src: P1060-07 -->
其他扫描后却未能隔离页簇的情况，不算“跳过”，因此仍将这些页簇计入已扫描、但未隔离的数量。

<!-- src: P1060-08 -->
如果发现页簇因某种原因已不在 LRU 中，即未设置 `PG_lru`，就通过 `list_move()` 将它移回输入链表的表头。

<!-- src: P1060-09 -->
**注意** 这些链表操作之所以安全，是因为函数假定已持有 `struct lruvec->lru_lock`。

<!-- src: P1060-10 -->
同样，如果 `struct scan_control->may_unmap` 表示不能取消页簇映射，而 `folio_mapped()` 表明该页簇的映射计数较高，也将它移回源链表。

<!-- src: P1060-11 -->
处理完这些边缘情况后，通过 `folio_try_get()` 尝试递增页簇引用计数。如果页簇锁发生争用，就不等待，而是不隔离它。

<!-- src: P1060-12 -->
最后，若页簇引用计数递增后，在尝试清除 `PG_lru` 标志时发现它已不再被标记为位于 LRU 中，就假定另一个线程正在隔离它，撤销增加的引用计数并中止，将页簇放回原 LRU 链表。

<!-- src: P1060-13 -->
排除这些情况后，递增 `nr_taken`（记录隔离页簇数，供返回调用者），并将 `move_to` 指向调用者指定的目标链表。

<!-- src: P1060-14 -->
清单 11-59 展示了循环结束后的处理。

<!-- src: P1060-15a -->
```c
2204          /*
2205           * Splice any skipped folios to the start of the LRU list. Note that
2206           * this disrupts the LRU order when reclaiming for lower zones but
```

<!-- page: 1061 -->

<!-- src: P1061-01b -->
```c
2207           * we cannot splice to the tail. If we did then the SWAP_CLUSTER_MAX
2208           * scanning would soon rescan the same folios to skip and waste lots
2209           * of cpu cycles.
2210           */
2211          if (!list_empty(&folios_skipped)) {
...
2214                  list_splice(&folios_skipped, src);
...
2222          }
2223          *nr_scanned = total_scan;
...
2228          return nr_taken;
2229 }
```

<!-- src: P1061-02 -->
清单 11-59：`mm/vmscan.c`：`isolate_lru_pages()` 末尾部分

<!-- src: P1061-03 -->
清单 11-59 所考察的 `isolate_lru_pages()` 部分，首先把 `folios_skipped` 中的页簇放回源链表，并将它们放到队列后部（即链表表头），以免按 `SWAP_CLUSTER_MAX` 大小的批次遍历时反复扫描相同的跳过页簇。

<!-- src: P1061-04 -->
最后，把已扫描的基本页总数（包括跳过的页）写入输出参数 `nr_scanned`，返回隔离的页数。

<!-- src: P1061-05 -->
隔离的页簇保存在局部链表中，随后必须根据归属放回相应链表。这由 `move_pages_to_lru()` 完成，见清单 11-60（省略调试检查、范围外的工作集钩子及巨页处理）。

<!-- src: P1061-06 -->
该函数也假定已持有 `struct lruvec->lru_lock`。

<!-- src: P1061-07a -->
```c
2317 /*
2318  * move_pages_to_lru() moves folios from private @list to appropriate LRU list.
2319  * On return, @list is reused as a list of folios to be freed by the caller.
2320  *
2321  * Returns the number of pages moved to the given lruvec.
2322  */
2323 static unsigned int move_pages_to_lru(struct lruvec *lruvec,
2324                                        struct list_head *list)
2325 {
2326          int nr_pages, nr_moved = 0;
2327          LIST_HEAD(folios_to_free);
2328
2329          while (!list_empty(list)) {
2330                  struct folio *folio = lru_to_folio(list);
...
2333                  list_del(&folio->lru);
2334                  if (unlikely(!folio_evictable(folio))) {
2335                          spin_unlock_irq(&lruvec->lru_lock);
```

<!-- page: 1062 -->

<!-- src: P1062-01b -->
```c
2336                          folio_putback_lru(folio);
2337                          spin_lock_irq(&lruvec->lru_lock);
2338                          continue;
2339                  }
2340
2341                  /*
2342                   * The folio_set_lru needs to be kept here for list integrity.
2343                   * Otherwise:
2344                   *   #0 move_pages_to_lru             #1 release_pages
2345                   *   if (!folio_put_testzero())
2346                   *                                    if (folio_put_testzero())
2347                   *                                      !lru //skip lru_lock
2348                   *     folio_set_lru()
2349                   *     list_add(&folio->lru,)
2350                   *                                        list_add(&folio->lru,)
2351                   */
2352                  folio_set_lru(folio);
2353
2354                  if (unlikely(folio_put_testzero(folio))) {
2355                          __folio_clear_lru_flags(folio);
...
2362                          list_add(&folio->lru, &folios_to_free);
2363
2364                          continue;
2365                  }
...
2372                  lruvec_add_folio(lruvec, folio);
2373                  nr_pages = folio_nr_pages(folio);
2374                  nr_moved += nr_pages;
...
2377          }
2378
2379          /*
2380           * To save our caller's stack, now use input list for pages to free.
2381           */
2382          list_splice(&folios_to_free, list);
2383
2384          return nr_moved;
2385 }
```

<!-- src: P1062-02 -->
清单 11-60：`mm/vmscan.c`：`move_pages_to_lru()`

<!-- src: P1062-03 -->
`move_pages_to_lru()` 从输入链表尾端逐个遍历，通过 `lru_to_folio()` 取出页簇，再通过 `list_del()` 把它从输入链表移除。

<!-- page: 1063 -->

<!-- src: P1063-01 -->
与 `shrink_active_list()` 一样，通过 `folio_evictable()` 确认页簇没有经 `mlock()` 锁定，也没有以其他方式标记为不可逐出。如果不可逐出，就通过 `folio_putback_lru()` 放回相应 LRU 链表（该函数最终调用 `folio_add_lru()`，见第 11.7.5 节清单 11-88；同时撤销先前增加的引用计数）。

<!-- src: P1063-02 -->
检查之后，先设置 `PG_lru` 标志（具体时机十分微妙，见代码注释），再撤销隔离页簇时增加的引用计数。

<!-- src: P1063-03 -->
现在考虑一种情况：页簇隔离时增加的引用计数是它最后剩余的引用。我们希望把这类情况积攒起来，统一释放，而不是逐个释放。因此，先清除页簇的 LRU 专属标志 `PG_lru`、`PG_active` 和 `PG_unevictable`，再将它加入 `folios_to_free`，然后处理下一个页簇。

<!-- src: P1063-04 -->
否则，通过 `lruvec_add_folio()` 将页簇加入指定的 LRU 链表（见第 11.2.2 节清单 11-13）。

<!-- src: P1063-05 -->
然后通过 `folio_nr_pages()` 统计已移动的基本页数，并累加到 `nr_moved`。

<!-- src: P1063-06 -->
最后，将所有待释放页簇放入输入链表，供调用者释放（这样做是为了提高效率），再返回已移动页簇包含的基本页数。

<!-- src: P1063-07 -->
### 11.5.9 缩减非活跃链表

<!-- src: P1063-08; original figure and labels preserved in PDF snapshot -->
![图 11-21 原书图：缩减非活跃链表](../images/page-1063-vector-snapshot.png)

<!-- src: P1063-09 -->
图 11-21：回收机制：缩减非活跃链表

<!-- src: P1063-10 -->
缩减非活跃 LRU 链表时，内核才真正执行回收；回收逻辑的其余部分都是为控制这一过程而设计的。

<!-- src: P1063-11 -->
这发生在 `shrink_inactive_list()` 中，见清单 11-61（省略范围外的 cgroup 逻辑、统计更新和跟踪钩子）。

<!-- src: P1063-12a -->
```c
2401 static unsigned long
2402 shrink_inactive_list(unsigned long nr_to_scan, struct lruvec *lruvec,
```

<!-- page: 1064 -->

<!-- src: P1064-01b -->
```c
2403                       struct scan_control *sc, enum lru_list lru)
2404 {
2405          LIST_HEAD(page_list);
2406          unsigned long nr_scanned;
2407          unsigned int nr_reclaimed = 0;
2408          unsigned long nr_taken;
2409          struct reclaim_stat stat;
2410          bool file = is_file_lru(lru);
2411          enum vm_event_item item;
2412          struct pglist_data *pgdat = lruvec_pgdat(lruvec);
2413          bool stalled = false;
2414
2415          while (unlikely(too_many_isolated(pgdat, file, sc))) {
2416                  if (stalled)
2417                          return 0;
2418
2419                  /* wait a bit for the reclaimer. */
2420                  stalled = true;
2421                  reclaim_throttle(pgdat, VMSCAN_THROTTLE_ISOLATED);
2422
2423                  /* We are about to die and free our memory. Return now. */
2424                  if (fatal_signal_pending(current))
2425                          return SWAP_CLUSTER_MAX;
2426          }
2427
2428          lru_add_drain();
2429
2430          spin_lock_irq(&lruvec->lru_lock);
2431
2432          nr_taken = isolate_lru_pages(nr_to_scan, lruvec, &page_list,
2433                                       &nr_scanned, sc, lru);
...
2442          spin_unlock_irq(&lruvec->lru_lock);
2443
2444          if (nr_taken == 0)
2445                  return 0;
2446
2447          nr_reclaimed = shrink_page_list(&page_list, pgdat, sc, &stat, false);
2448
2449          spin_lock_irq(&lruvec->lru_lock);
2450          move_pages_to_lru(lruvec, &page_list);
...
2458          spin_unlock_irq(&lruvec->lru_lock);
2459
2460          lru_note_cost(lruvec, file, stat.nr_pageout);
...
2461          free_unref_page_list(&page_list);
```

<!-- page: 1065 -->

<!-- src: P1065-01c -->
```c
2462
2463          /*
2464           * If dirty pages are scanned that are not queued for IO, it
2465           * implies that flushers are not doing their job. This can
2466           * happen when memory pressure pushes dirty pages to the end of
2467           * the LRU before the dirty limits are breached and the dirty
2468           * data has expired. It can also happen when the proportion of
2469           * dirty pages grows not through writes but through memory
2470           * pressure reclaiming all the clean cache. And in some cases,
2471           * the flushers simply cannot keep up with the allocation
2472           * rate. Nudge the flusher threads in case they are asleep.
2473           */
2474          if (stat.nr_unqueued_dirty == nr_taken)
2475                  wakeup_flusher_threads(WB_REASON_VMSCAN);
2476
2477          sc->nr.dirty += stat.nr_dirty;
2478          sc->nr.congested += stat.nr_congested;
2479          sc->nr.unqueued_dirty += stat.nr_unqueued_dirty;
2480          sc->nr.writeback += stat.nr_writeback;
2481          sc->nr.immediate += stat.nr_immediate;
2482          sc->nr.taken += nr_taken;
2483          if (file)
2484                  sc->nr.file_taken += nr_taken;
...
2489          return nr_reclaimed;
2490 }
```

<!-- src: P1065-02 -->
清单 11-61：`mm/vmscan.c`：`shrink_inactive_list()`

<!-- src: P1065-03 -->
`shrink_inactive_list()` 先初始化多个局部变量，其中 `page_list` 用于保存准备考虑回收的隔离页簇。

<!-- src: P1065-04 -->
然后检查是否需要对回收限速：在严重内存压力下，如果大量任务都试图分配内存，各自隔离许多页簇以供回收，LRU 可能被缩减得过小，无法有效扫描。

<!-- src: P1065-05 -->
此时就要对回收限速（见第 11.6 节）。是否需要限速由 `too_many_isolated()` 判断；清单 11-62 展示了它（省略范围外的 cgroup 逻辑）。

<!-- src: P1065-06a -->
```c
2273 /*
2274  * A direct reclaimer may isolate SWAP_CLUSTER_MAX pages from the LRU list and
2275  * then get rescheduled. When there are massive number of tasks doing page
2276  * allocation, such sleeping direct reclaimers may keep piling up on each CPU,
2277  * the LRU list will go small and be scanned faster than necessary, leading to
2278  * unnecessary swapping, thrashing and OOM.
2279  */
2280 static int too_many_isolated(struct pglist_data *pgdat, int file,
```

<!-- page: 1066 -->

<!-- src: P1066-01b -->
```c
2281                  struct scan_control *sc)
2282 {
2283          unsigned long inactive, isolated;
2284          bool too_many;
2285
2286          if (current_is_kswapd())
2287                  return 0;
...
2292          if (file) {
2293                  inactive = node_page_state(pgdat, NR_INACTIVE_FILE);
2294                  isolated = node_page_state(pgdat, NR_ISOLATED_FILE);
2295          } else {
2296                  inactive = node_page_state(pgdat, NR_INACTIVE_ANON);
2297                  isolated = node_page_state(pgdat, NR_ISOLATED_ANON);
2298          }
2299
2300          /*
2301           * GFP_NOIO/GFP_NOFS callers are allowed to isolate more pages, so they
2302           * won't get blocked by normal direct-reclaimers, forming a circular
2303           * deadlock.
2304           */
2305          if ((sc->gfp_mask & (__GFP_IO | __GFP_FS)) == (__GFP_IO | __GFP_FS))
2306                  inactive >>= 3;
2307
2308          too_many = isolated > inactive;
2309
2310          /* Wake up tasks throttled due to too_many_isolated. */
2311          if (!too_many)
2312                  wake_throttle_isolated(pgdat);
2313
2314          return too_many;
2315 }
```

<!-- src: P1066-02 -->
清单 11-62：`mm/vmscan.c`：`too_many_isolated()`

<!-- src: P1066-03 -->
`too_many_isolated()` 只考虑直接回收的情况，因为后台回收不会像直接回收那样以病态方式扩大规模。

<!-- src: P1066-04 -->
我们统计 LRU 中有多少非活跃页，并将其与隔离页总数比较。如果隔离页数超过非活跃页数的八分之一，就表明隔离页过多。

<!-- src: P1066-05 -->
**注意：**对于 `GFP_NOIO` 或 `GFP_NOFS` 分配，触发回收的失败分配不允许进行 I/O 或访问文件系统；为避免死锁，我们允许隔离页数一直增长到与非活跃页数相等。

<!-- src: P1066-06 -->
如果判定隔离页并不过多，就通过 `wake_throttle_isolated()` 唤醒所有因此受到限速的线程。

<!-- page: 1067 -->

<!-- src: P1067-01 -->
回到 `shrink_inactive_list()` 和清单 11-61，可以看到：如果 `too_many_isolated()` 表明隔离页簇确实过多，我们就通过 `reclaim_throttle()` 启用回收限速，并设置 `VMSCAN_THROTTLE_ISOLATED` 标志（见第 11.6 节的清单 11-75）。

<!-- src: P1067-02 -->
如果在睡眠期间出现致命信号，我们便提前退出；否则再次检查，若这种情况再次出现，就退出函数并指示失败。

<!-- src: P1067-03 -->
完成这一检查后，我们通过 `lru_add_drain()` 立即将尚未冲入 LRU、但本应位于 LRU 上的批次中的页簇排入 LRU（见清单 11-110 和第 11.7.12 节）。然后取得 `struct lruvec->lru_lock`，通过 `isolate_lru_pages()` 隔离 LRU 页簇供检查（见清单 11-57 和第 11.5.8 节），随后释放锁；如果没有隔离到任何页簇，就退出并指示失败。

<!-- src: P1067-04 -->
既已隔离页簇，且知道能够继续回收，我们就调用 `shrink_page_list()` 执行回收。它是回收机制的核心，我们很快将在清单 11-63 中考察。

<!-- src: P1067-05 -->
这个函数返回已回收的基本页数量，并将其存入 `nr_reclaimed`。

<!-- src: P1067-06 -->
未回收的页簇仍留在 `page_list` 中，所以接下来需要把它们移到适当的 LRU 链表。为此，我们在持有 `struct lruvec->lru_lock` 时调用 `move_pages_to_lru()`（见清单 11-60 和第 11.5.8 节）。完成后调用 `lru_note_cost()`，对成功换出到磁盘的脏页簇进行记账。详见清单 11-39 和第 11.5.2.1 节。

<!-- src: P1067-07 -->
随后，我们通过 `free_unref_page_list()` 释放 `move_pages_to_lru()` 指出应释放的所有页簇（细节亦见清单 11-60 和第 11.5.8 节）。

<!-- src: P1067-08 -->
完成这些操作后，如果似乎有过多脏页簇未被回写，就通过 `wakeup_flusher_threads()` 唤醒回写刷新线程（相关细节见第 10 章第 10.11 节的清单 10-35）；在返回已回收基本页的数量之前，还要更新 `struct scan_control` 的统计信息。

<!-- src: P1067-09 -->
我们在图 11-22 中考察关键函数 `shrink_page_list()` 的逻辑。

<!-- src: P1067-10 -->
![PDF 物理页 1067 的原页矢量图](../images/page-1067-vector-snapshot.png)

<!-- page: 1068 -->

<!-- src: P1068-01 -->
图 11-22：`shrink_page_list()` 主循环逻辑。

<!-- src: P1068-02 -->
![PDF 物理页 1068 的原页矢量图](../images/page-1068-vector-snapshot.png)

<!-- page: 1069 -->

<!-- src: P1069-01 -->
清单 11-63 展示了 `shrink_page_list()`（省略不在本书讨论范围内的实时调度钩子、cgroup 逻辑、调试断言、巨页逻辑、NUMA 降级、统计更新、缓冲区头释放及热插拔支持）。

<!-- src: P1069-02 -->
```c
1589 static unsigned int shrink_page_list(struct list_head *page_list,
1590                                       struct pglist_data *pgdat,
1591                                       struct scan_control *sc,
1592                                       struct reclaim_stat *stat,
1593                                       bool ignore_references)
1594 {
1595          LIST_HEAD(ret_pages);
1596          LIST_HEAD(free_pages);
...
1598          unsigned int nr_reclaimed = 0;
...
1603          memset(stat, 0, sizeof(*stat));
...
1607 retry:
1608          while (!list_empty(page_list)) {
1609                  struct address_space *mapping;
1610                  struct folio *folio;
1611                  enum page_references references = PAGEREF_RECLAIM;
1612                  bool dirty, writeback;
1613                  unsigned int nr_pages;
...
1617                  folio = lru_to_folio(page_list);
1618                  list_del(&folio->lru);
1619
1620                  if (!folio_trylock(folio))
1621                          goto keep;
...
1625                  nr_pages = folio_nr_pages(folio);
1626
1627                  /* Account the number of base pages */
1628                  sc->nr_scanned += nr_pages;
1629
1630                  if (unlikely(!folio_evictable(folio)))
1631                          goto activate_locked;
1632
1633                  if (!sc->may_unmap && folio_mapped(folio))
1634                          goto keep_locked;
```

<!-- src: P1069-03 -->
清单 11-63：`mm/vmscan.c`：`shrink_page_list()` 的准备部分与循环开始部分。

<!-- src: P1069-04a -->
首先初始化局部状态，包括 `ret_pages` 链表和 `free_pages` 链表。前者保存未能回收、将通过 `page_list` 返回给调用方以便放回适当 LRU 链表的页簇；后者保存我们

<!-- page: 1070 -->

<!-- src: P1070-01b -->
已成功回收、因而准备释放的页簇，我们会在操作结束时批量释放它们。

<!-- src: P1070-02 -->
在循环中，我们通过 `lru_to_folio()` 从输入的隔离页簇链表尾部取出一个页簇，再通过 `list_del()` 将其从输入链表删除。

<!-- src: P1070-03 -->
**注意：**稍后会在迭代结束时，将需要交还给调用方、由其放回相应 LRU 的未回收页簇拼接到已清空的输入链表上。

<!-- src: P1070-04 -->
每次迭代都乐观地尝试给页簇加锁：还有其他页簇可供考虑回收，因此我们不想阻塞。如果加锁失败，就保留该页簇并将其轮转到链表尾部（这些标签将在清单 11-69 中逐一考察）。

<!-- src: P1070-05 -->
如果页簇无法逐出（已被 `mlock()` 锁定，或经 `folio_evictable()` 检查发现被标记为不可逐出），我们就激活它，使其不妨碍可回收的页簇。

<!-- src: P1070-06 -->
最后，如果页簇映射到了用户态，而 `struct scan_control->may_unmap` 为假，就不允许解除映射，也无法回收该页簇；因此保留它，并将它轮转到链表尾部。

<!-- src: P1070-07 -->
确认可以继续后，便检查处于回写状态的页簇；清单 11-64 展示了相关代码。

<!-- src: P1070-08a -->
```c
1636          /*
1637           * The number of dirty pages determines if a node is marked
1638           * reclaim_congested. kswapd will stall and start writing
1639           * folios if the tail of the LRU is all dirty unqueued folios.
1640           */
1641          folio_check_dirty_writeback(folio, &dirty, &writeback);
1642          if (dirty || writeback)
1643                  stat->nr_dirty += nr_pages;
1644
1645          if (dirty && !writeback)
1646                  stat->nr_unqueued_dirty += nr_pages;
1647
1648          /*
1649           * Treat this folio as congested if folios are cycling
1650           * through the LRU so quickly that the folios marked
1651           * for immediate reclaim are making it to the end of
1652           * the LRU a second time.
1653           */
1654          if (writeback && folio_test_reclaim(folio))
1655                  stat->nr_congested += nr_pages;
...
1701          if (folio_test_writeback(folio)) {
...
1703                  if (current_is_kswapd() &&
1704                      folio_test_reclaim(folio) &&
```

<!-- page: 1071 -->

<!-- src: P1071-01b -->
```c
1705                      test_bit(PGDAT_WRITEBACK, &pgdat->flags)) {
1706                          stat->nr_immediate += nr_pages;
1707                          goto activate_locked;
...
1710                  } else if (writeback_throttling_sane(sc) ||
...
1713                             /*
1714                              * This is slightly racy -
1715                              * folio_end_writeback() might have
1716                              * just cleared the reclaim flag, then
1717                              * setting the reclaim flag here ends up
1718                              * interpreted as the readahead flag - but
1719                              * that does not matter enough to care.
1720                              * What we do want is for this folio to
1721                              * have the reclaim flag set next time
1722                              * memcg reclaim reaches the tests above,
1723                              * so it will then wait for writeback to
1724                              * avoid OOM; and it's also appropriate
1725                              * in global reclaim.
1726                              */
1727                          folio_set_reclaim(folio);
1728                          stat->nr_writeback += nr_pages;
1729                          goto activate_locked;
...
1738                  }
1739          }
```

<!-- src: P1071-02 -->
清单 11-64：`mm/vmscan.c`：`shrink_page_list()` 的回写处理。

<!-- src: P1071-03 -->
清单 11-64 所示的 `shrink_page_list()` 部分，首先通过 `folio_check_dirty_writeback()` 判定页簇是否有文件作为后备，且处于脏状态或回写状态。

<!-- src: P1071-04 -->
如果文件系统支持，`folio_check_dirty_writeback()` 会提供钩子供其自定义处理。随后函数将结果写入 `dirty` 和 `writeback`。

<!-- src: P1071-05 -->
对于正在回写、而我们希望回收的页簇，通常会设置 `PG_reclaim`；这一操作见从第 1710 行开始的分支。

<!-- src: P1071-06 -->
**注意：**这里的源码截取方式有些别扭：`writeback_throttling_sane()` 是针对 cgroup 的检查；未启用 cgroup 时它返回真。因此，就本书讨论范围而言，可以将此处视为 `else` 分支。

<!-- src: P1071-07 -->
大多数情况下都会这样做，因为回写完成时会调用 `folio_end_writeback()`；它检查 `PG_reclaim`，若该标志已设置，便清除标志并调用 `folio_rotate_reclaimable()`（见清单 11-92 和第 11.7.7 节）。

<!-- page: 1072 -->

<!-- src: P1072-01 -->
该函数将页簇放到非活跃 LRU 尾部，因此一旦出现内存压力，就会考虑回收它，进而立即将其回收。

<!-- src: P1072-02 -->
不过，如果这是间接回收（由 `current_is_kswapd()` 检查），`PG_reclaim` 已设置但页簇尚未回写，而且我们此前已判定所有隔离页簇同时处于回写状态（在 `shrink_node()` 中检查；见清单 11-40 和第 11.5.3 节）并设置了节点标志 `PGDAT_WRITEBACK`，那么就递增 `struct reclaim_state` 中的 `nr_immediate` 字段。

<!-- src: P1072-03 -->
当 `shrink_node()`（见清单 11-40）发现 `struct reclaim_state->nr_immediate` 非零时，就会对回收限速，以便回写完成。

<!-- src: P1072-04 -->
在这种情况下，我们还会激活该页簇，使其不妨碍其他页簇；这让 `folio_rotate_reclaimable()`（见清单 11-92）可以将它移到非活跃 LRU 的前端。

<!-- src: P1072-05 -->
执行轮转时，`folio_rotate_reclaimable()` 会将页簇放进页簇批次（关于页簇批次，见第 11.7 节），以便一次批量移动页簇，提高效率（注意，回收会将这些尚未进入 LRU 的批次排空，因此不会漏掉任何页簇）。

<!-- src: P1072-06 -->
最终会调用 `lru_move_tail_fn()`：它先清除 `PG_active` 标志，再将页簇移到非活跃 LRU 向量的尾部。

<!-- src: P1072-07 -->
处理完正在回写的页簇后，我们考察如何检测页簇是否被使用，即是否被用户空间引用；清单 11-65 展示了这一部分。

<!-- src: P1072-08 -->
```c
1741          if (!ignore_references)
1742                  references = folio_check_references(folio, sc);
1743
1744          switch (references) {
1745          case PAGEREF_ACTIVATE:
1746                  goto activate_locked;
1747          case PAGEREF_KEEP:
1748                  stat->nr_ref_keep += nr_pages;
1749                  goto keep_locked;
1750          case PAGEREF_RECLAIM:
1751          case PAGEREF_RECLAIM_CLEAN:
1752                  ; /* try to reclaim the folio below */
1753          }
```

<!-- src: P1072-09 -->
清单 11-65：`mm/vmscan.c`：`shrink_page_list()` 的引用处理。

<!-- src: P1072-10 -->
在清单 11-65 所示的 `shrink_page_list()` 部分，页簇引用的处理完全封装在 `folio_check_references()` 中；我们将在清单 11-70 和第 11.5.10 节详细考察它。

<!-- src: P1072-11 -->
只有未设置 `ignore_references` 时才会进行这项检查——普通回收不会设置它，因此这里可以不考虑这一条件。但如果设置了它，请注意 `references` 的默认值是 `PAGEREF_RECLAIM`。

<!-- src: P1072-12a -->
该函数返回一个 `enum page_references` 值，指示后续如何处理：`PAGEREF_RECLAIM` 表示可以继续回收，

<!-- page: 1073 -->

<!-- src: P1073-01b -->
`PAGEREF_RECLAIM_CLEAN` 表示可以继续回收，但页簇为脏页簇时不可回收；`PAGEREF_KEEP` 表示应将页簇轮转到其当前所在链表的尾部；`PAGEREF_ACTIVATE` 表示应将页簇加入活跃 LRU 向量，即激活页簇。

<!-- src: P1073-02 -->
在调用 `folio_check_references()` 后执行的 `switch` 语句中，我们分别处理上述情况。

<!-- src: P1073-03 -->
完成这些操作后，便处理清单 11-66 所示的交换与映射逻辑。关于页簇引用的含义及其判定方法，仍请参见第 11.5.10 节的详细讨论。

<!-- src: P1073-04a -->
```c
1766          /*
1767           * Anonymous process memory has backing store?
1768           * Try to allocate it some swap space here.
1769           * Lazyfree folio could be freed directly
1770           */
1771          if (folio_test_anon(folio) && folio_test_swapbacked(folio)) {
1772                  if (!folio_test_swapcache(folio)) {
1773                          if (!(sc->gfp_mask & __GFP_IO))
1774                                  goto keep_locked;
1775                          if (folio_maybe_dma_pinned(folio))
1776                                  goto keep_locked;
...
1791                          if (!add_to_swap(folio)) {
...
1793                                  goto activate_locked_split;
...
1803                          }
1804                  }
...
1810          }
...
1822          /*
1823           * The folio is mapped into the page tables of one or more
1824           * processes. Try to unmap it here.
1825           */
1826          if (folio_mapped(folio)) {
1827                  enum ttu_flags flags = TTU_BATCH_FLUSH;
1828                  bool was_swapbacked = folio_test_swapbacked(folio);
...
1833                  try_to_unmap(folio, flags);
1834                  if (folio_mapped(folio)) {
1835                          stat->nr_unmap_fail += nr_pages;
1836                          if (!was_swapbacked &&
1837                              folio_test_swapbacked(folio))
1838                                  stat->nr_lazyfree_fail += nr_pages;
1839                          goto activate_locked;
1840                  }
```

<!-- page: 1074 -->

<!-- src: P1074-01b -->
```c
1841          }
```

<!-- src: P1074-02 -->
清单 11-66：`mm/vmscan.c`：`shrink_page_list()`，加入交换缓存及映射处理。

<!-- src: P1074-03 -->
重要的是，在清单 11-66 所示的 `shrink_page_list()` 部分，我们首先检查是否需要换出。第 12 章有关交换空间的第 12.2 节将详细考察这一情况，这里仍重述其细节。如果页簇既是匿名页簇，又设置了 `PG_swapbacked` 标志，就会考虑将它换出。如果页簇是匿名的，却没有 `PG_swapbacked` 标志，它就是可惰性释放页簇，即通过带有 `MADV_FREE` 标志的 `madvise()` 释放的内存；清单 11-68 将考察这种情况。

<!-- src: P1074-04 -->
如果 `PG_swapcache` 标志表明该页簇尚未位于交换缓存中，就考虑将其加入交换缓存。

<!-- src: P1074-05 -->
如果引发回收的缺页不能执行 I/O，我们不会考虑将该页簇加入交换缓存，而只是轮转它；如果内核通过获取用户页（Get User Pages，GUP）机制固定了该页簇，也同样如此（关于 GUP，见第 8 章第 8.1.2 节）。

<!-- src: P1074-06 -->
我们通过 `folio_maybe_dma_pinned()` 检查 GUP 情况（见第 8 章第 8.1.3 节的清单 8-14）；如果检查为真，就只轮转该页簇。

<!-- src: P1074-07 -->
最后，如果能够继续把页簇放入交换缓存，就通过 `add_to_swap()` 完成（见清单 12-20 和第 12-20 节）。

<!-- src: P1074-08 -->
如果此操作失败（例如交换空间耗尽），我们就激活页簇，使其不妨碍可回收的页簇；否则可以继续。请注意，指定要换出的页簇最终会被标记为脏，以便写回磁盘。清单 `??` 将考察脏页簇的处理。

<!-- src: P1074-09 -->
接下来，如果页簇位于任何用户态映射中，就需要先彻底解除映射，才能执行回收。

<!-- src: P1074-10 -->
我们使用 `folio_mapped()` 检测这一点，再借助反向映射函数 `try_to_unmap()`（见第 12 章第 `??` 节的清单 12-23）遍历所有映射该页簇的 `struct vm_area_struct`（VMA）对象（反向映射详见第 7 章），并从这些对象中解除映射。

<!-- src: P1074-11 -->
这里对交换缓存条目有一处细节：反向映射遍历调用的底层函数 `try_to_unmap_one()` 会对交换缓存条目做特殊处理，以交换条目替换它们，而不是直接将它们清除。

<!-- src: P1074-12 -->
具体做法见第 12 章第 `??` 节的清单 12-24。

<!-- src: P1074-13 -->
对于文件后备页簇，我们只是清除映射；若再次引用该页簇，就会发生缺页异常，并从磁盘把文件后备页簇重新读入内存。

<!-- src: P1074-14 -->
如果调用 `try_to_unmap()` 后页簇仍处于映射状态，说明解除映射失败；我们据此更新统计信息，并激活该页簇，使其不妨碍回收。

<!-- src: P1074-15 -->
完成后，我们在清单 11-67 中考察脏页簇的处理。

<!-- src: P1074-16a -->
```c
1843          mapping = folio_mapping(folio);
```

<!-- page: 1075 -->

<!-- src: P1075-01b -->
```c
1844          if (folio_test_dirty(folio)) {
1845                  /*
1846                   * Only kswapd can writeback filesystem folios
1847                   * to avoid risk of stack overflow. But avoid
1848                   * injecting inefficient single-folio I/O into
1849                   * flusher writeback as much as possible: only
1850                   * write folios when we've encountered many
1851                   * dirty folios, and when we've already scanned
1852                   * the rest of the LRU for clean folios and see
1853                   * the same dirty folios again (with the reclaim
1854                   * flag set).
1855                   */
1856                  if (folio_is_file_lru(folio) &&
1857                      (!current_is_kswapd() ||
1858                       !folio_test_reclaim(folio) ||
1859                       !test_bit(PGDAT_DIRTY, &pgdat->flags))) {
...
1868                          folio_set_reclaim(folio);
1869
1870                          goto activate_locked;
1871                  }
1872
1873                  if (references == PAGEREF_RECLAIM_CLEAN)
1874                          goto keep_locked;
1875                  if (!may_enter_fs(folio, sc->gfp_mask))
1876                          goto keep_locked;
1877                  if (!sc->may_writepage)
1878                          goto keep_locked;
1879
1880                  /*
1881                   * Folio is dirty. Flush the TLB if a writable entry
1882                   * potentially exists to avoid CPU writes after I/O
1883                   * starts and then write it out here.
1884                   */
1885                  try_to_unmap_flush_dirty();
1886                  switch (pageout(folio, mapping, &plug)) {
1887                  case PAGE_KEEP:
1888                          goto keep_locked;
1889                  case PAGE_ACTIVATE:
1890                          goto activate_locked;
1891                  case PAGE_SUCCESS:
1892                          stat->nr_pageout += nr_pages;
1893
1894                          if (folio_test_writeback(folio))
1895                                  goto keep;
1896                          if (folio_test_dirty(folio))
1897                                  goto keep;
```

<!-- page: 1076 -->

<!-- src: P1076-01c -->
```c
1898
1899                          /*
1900                           * A synchronous write - probably a ramdisk. Go
1901                           * ahead and try to reclaim the folio.
1902                           */
1903                          if (!folio_trylock(folio))
1904                                  goto keep;
1905                          if (folio_test_dirty(folio) ||
1906                              folio_test_writeback(folio))
1907                                  goto keep_locked;
1908                          mapping = folio_mapping(folio);
1909                          fallthrough;
1910                  case PAGE_CLEAN:
1911                          ; /* try to free the folio below */
1912                  }
1913          }
```

<!-- src: P1076-02 -->
清单 11-67：`mm/vmscan.c`：`shrink_page_list()` 的脏页簇处理。

<!-- src: P1076-03 -->
清单 11-67 所示的 `shrink_page_list()` 部分处理正在回收的脏页簇。

<!-- src: P1076-04 -->
只有间接回收会处理脏的文件后备页簇，以免内核栈变得过深而导致栈溢出；在内核环境中，栈溢出是致命错误，会造成内核恐慌和系统停机。

<!-- src: P1076-05 -->
这是因为，在因页分配而进行直接回收时，我们无法确定内核栈已有多深；相比之下，`kswapd` 内核进程的结构是明确的。

<!-- src: P1076-06 -->
此外，只有脏的文件后备页簇尚未标记 `PG_reclaim`（先前没有跳过该页簇），并且节点标志 `PGDAT_DIRTY` 已设置、表明检查过的页簇全是脏的而且没有一个开始回写时，我们才会回写它。

<!-- src: P1076-07 -->
否则，文件后备页簇会设置 `PG_reclaim`，以确保回写结束时，`folio_end_writeback()` 会调用 `folio_rotate_reclaimable()`，立刻安排其接受回收（见清单 11-92 和第 11.7.7 节；回写的整体介绍见第 10 章）。

<!-- src: P1076-08 -->
接着激活该页簇，使它在再次被考虑回收之前有机会完成回写。

<!-- src: P1076-09 -->
然后检查 `folio_check_references()`（见清单 11-70 和第 11.5.10 节）是否指示仅在页簇干净时回收，也就是说，该页簇先前曾被引用。此时保留页簇，并将它轮转到 LRU 向量的尾部。

<!-- src: P1076-10 -->
如果触发回收的分配所带的获取空闲页（Get Free Pages，GFP）标志不允许进入文件系统（GFP 标志详见第 2 章第 2.6 节），如 `may_enter_fs()` 所检查的那样；或者 `struct scan_control->may_writepage` 标志已清除，那么显然无法进行回写，因而这些情况下也要轮转页簇。

<!-- page: 1077 -->

<!-- src: P1077-01 -->
在尝试执行可能不必要地将页簇再次标脏的 I/O 写入之前，我们调用 `try_to_unmap_flush_dirty()`，确保按需冲刷 TLB。

<!-- src: P1077-02 -->
有关页簇如何释放及内核如何维护 TLB 的更多细节，见第 7 章第 7.1 节。

<!-- src: P1077-03 -->
接下来尝试开始回写该脏页簇。如果它是有交换空间作为后备的匿名页簇，就会开始把页簇数据写入交换空间（详见第 12 章第 12.2.3 节）。

<!-- src: P1077-04 -->
我们通过 `pageout()` 执行换出；清单 11-71 和第 11.5.11 节将考察该函数。它返回一个 `pageout_t` 枚举值，指示后续如何处理：`PAGE_KEEP` 表示回写尚未完成，应将页簇轮转到当前 LRU 向量尾部（仍保持加锁）；`PAGE_ACTIVATE` 表示应将其移至活跃 LRU 向量，即激活它（仍保持加锁）；`PAGE_SUCCESS` 表示页簇已立即写入磁盘，此时已解锁；最后，`PAGE_CLEAN` 表示发现页簇是干净的，无需换出（仍保持加锁）。

<!-- src: P1077-05 -->
对于 `PAGE_KEEP`，我们立即转去轮转页簇；如果返回 `PAGE_ACTIVATE`，则转去激活。`PAGE_CLEAN` 表示页簇实际上并非脏页簇，因而直接进入清单 11-68 所示的 `shrink_page_list()` 下一部分。

<!-- src: P1077-06 -->
对于 `PAGE_SUCCESS`（表示页簇已提交回写，且很可能是异步回写），还需要做一些工作。我们再次检查 `PG_writeback` 和 `PG_dirty` 是否已清除，然后尝试加锁，并在持锁状态下再次检查。如果页簇仍为脏、正在回写，或无法加锁，就轮转该页簇。

<!-- src: P1077-07 -->
一般预期此处的页簇仍在异步回写，因此很可能会在这里轮转，等待回写完成。

<!-- src: P1077-08 -->
接下来进入 `shrink_page_list()` 的下一部分：处理可惰性释放的情况，并从所属映射中移除页簇。清单 11-68 将对此进行考察。

<!-- src: P1077-09a -->
```c
1959          if (folio_test_anon(folio) && !folio_test_swapbacked(folio)) {
1960                  /* follow __remove_mapping for reference */
1961                  if (!folio_ref_freeze(folio, 1))
1962                          goto keep_locked;
1963                  /*
1964                   * The folio has only one reference left, which is
1965                   * from the isolation. After the caller puts the
1966                   * folio back on the lru and drops the reference, the
1967                   * folio will be freed anyway. It doesn't matter
1968                   * which lru it goes on. So we don't bother checking
1969                   * the dirty flag here.
1970                   */
...
1973          } else if (!mapping || !__remove_mapping(mapping, folio, true,
```

<!-- page: 1078 -->

<!-- src: P1078-01b -->
```c
1974              sc->target_mem_cgroup))
1975                  goto keep_locked;
```

<!-- src: P1078-02 -->
清单 11-68：`mm/vmscan.c`：`shrink_page_list()` 的惰性释放与映射移除。

<!-- src: P1078-03 -->
在清单 11-68 所示的 `shrink_page_list()` 部分，首先考虑惰性释放的情况：用户使用带有 `MADV_FREE` 标志的 `madvise()` 释放了一段内存。这些页簇被标记为匿名页簇，但未设置 `PG_swapbacked` 标志。

<!-- src: P1078-04 -->
此时我们立即冻结页簇，即以原子方式将预期为一的引用计数改为零。这样，稍后转去释放页簇时（见清单 11-69），无需再采取任何动作，就能直接释放。

<!-- src: P1078-05 -->
否则，我们检查页簇是否有映射（这个命名很不恰当），也就是是否有引用它的页缓存或交换缓存条目。如果有，就通过 `__remove_mapping()` 从该映射移除页簇（见清单 11-73），具体过程见第 11.5.12 节。

<!-- src: P1078-06 -->
如果这一步失败，或惰性释放时的引用计数冻结失败，就只保留并轮转该页簇。

<!-- src: P1078-07 -->
接下来在清单 11-69 中考察 `shrink_page_list()` 的最后一部分。

<!-- src: P1078-08a -->
```c
1978          folio_unlock(folio);
...
1980          /*
1981           * Folio may get swapped out as a whole, need to account
1982           * all pages in it.
1983           */
1984          nr_reclaimed += nr_pages;
...
1992                  list_add(&folio->lru, &free_pages);
1993          continue;
1994
1995 activate_locked_split:
...
2004 activate_locked:
2005          /* Not a candidate for swapping, so reclaim swap space. */
2006          if (folio_test_swapcache(folio) &&
2007              (mem_cgroup_swap_full(&folio->page) ||
2008               folio_test_mlocked(folio)))
2009                  try_to_free_swap(&folio->page);
...
2011          if (!folio_test_mlocked(folio)) {
2012                  int type = folio_is_file_lru(folio);
2013                  folio_set_active(folio);
2014                  stat->nr_activate[type] += nr_pages;
...
2016          }
2017 keep_locked:
```

<!-- page: 1079 -->

<!-- src: P1079-01b -->
```c
2018          folio_unlock(folio);
2019 keep:
2020          list_add(&folio->lru, &ret_pages);
...
2023  }
2024  /* 'page_list' is always empty here */
...
2039  try_to_unmap_flush();
2040  free_unref_page_list(&free_pages);
2041
2042  list_splice(&ret_pages, page_list);
...
2047  return nr_reclaimed;
2048 }
```

<!-- src: P1079-02 -->
清单 11-69：`mm/vmscan.c`：`shrink_page_list()` 的结尾部分。

<!-- src: P1079-03 -->
清单 11-69 所示的 `shrink_page_list()` 部分，首先处理页簇因回收而已准备好释放的成功情况。我们解锁页簇，增加返回给调用方的 `nr_reclaimed` 计数，将页簇加入 `free_list` 以便批量释放，然后开始下一轮循环。

<!-- src: P1079-04 -->
随后考察前面跳转到的各个标签，它们用于激活和保留（即轮转）页簇。

<!-- src: P1079-05 -->
激活时，我们检查页簇是否位于交换缓存中，且交换缓存已满（由 `mem_cgroup_swap_full()` 检查；即使未使用 cgroup，此函数也能正确识别可用交换资源是否耗尽），或者该页簇已被 `mlock()` 锁定，因而不适合换出。如果符合这些条件，就通过 `try_to_free_swap()` 尝试释放相关交换缓存空间（详见第 12 章第 12.2.4 节的清单 12-31）。

<!-- src: P1079-06 -->
我们再次确认页簇未被 `mlock()` 锁定（例如它可能在未加锁期间被锁定）；若已锁定，激活就没有特别的意义。

<!-- src: P1079-07 -->
如果未锁定，就设置 `PG_active` 标志。随后把页簇放回 LRU 时，无论它是匿名页簇还是文件后备页簇，此标志都会使它进入活跃 LRU。

<!-- src: P1079-08 -->
无论是要保留还是激活一个已加锁的页簇，继续之前都要先将它解锁；而无论是激活还是保留页簇，一般都会把它加入 `ret_pages` 链表。

<!-- src: P1079-09 -->
此时到达循环末尾，输入的 `page_list` 已为空。

<!-- src: P1079-10 -->
释放页簇前，我们调用 `try_to_unmap_flush()` 批量冲刷 TLB；尤其是因为我们希望避免对文件后备页簇的写入造成不必要的再次标脏。

<!-- src: P1079-11 -->
有关页簇如何释放及内核如何维护 TLB 的更多细节，见第 7 章第 7.1 节。

<!-- page: 1080 -->

<!-- src: P1080-01 -->
然后通过 `free_unref_page_list()` 将 `free_list` 中成功回收的页簇释放给物理分配器（物理内存分配器详见第 2 章）。

<!-- src: P1080-02 -->
完成后，将此前存入 `ret_pages`、需要保留（即轮转）或激活的页簇放回输入的 `page_list`，以便调用方将它们放回适当的 LRU 向量。

<!-- src: P1080-03 -->
最后返回本次操作回收的基本页数。

<!-- src: P1080-04 -->
### 11.5.10 回收时检查页簇引用

<!-- src: P1080-05 -->
回收与最近最少使用（Last Recently Used，LRU）算法的关键环节之一，是确定数据是否曾被访问。如第 11.2 节所述，我们维护活跃和非活跃 LRU 链表，以高效、可行的方式近似实现真正的 LRU 算法。

<!-- src: P1080-06 -->
出现内存压力时，我们检查非活跃 LRU 向量中的页簇，且只在此时检查自上次检查以来页簇是否被访问。

<!-- src: P1080-07 -->
这是借助硬件提供的实用功能实现的：页表项的已访问标志，也称“年轻”（young）标志。例如，在 x86-64 上，通过 `pte_young()` 检查 `_PAGE_ACCESSED` 标志。

<!-- src: P1080-08 -->
这个标志的实用之处在于，软件可以清除它，而访问该映射时硬件会设置它。

<!-- src: P1080-09 -->
执行这项检查、并将 LRU 向量的逻辑应用于页簇引用的函数是 `folio_check_references()`；清单 11-70 展示了它。

<!-- src: P1080-10a -->
```c
1433 static enum page_references folio_check_references(struct folio *folio,
1434                                                    struct scan_control *sc)
1435 {
1436          int referenced_ptes, referenced_folio;
1437          unsigned long vm_flags;
1438
1439          referenced_ptes = folio_referenced(folio, 1, sc->target_mem_cgroup,
1440                                          &vm_flags);
1441          referenced_folio = folio_test_clear_referenced(folio);
1442
1443          /*
1444           * The supposedly reclaimable folio was found to be in a VM_LOCKED vma.
1445           * Let the folio, now marked Mlocked, be moved to the unevictable list.
1446           */
1447          if (vm_flags & VM_LOCKED)
1448                  return PAGEREF_ACTIVATE;
1449
1450          /* rmap lock contention: rotate */
1451          if (referenced_ptes == -1)
```

<!-- page: 1081 -->

<!-- src: P1081-01b -->
```c
1452                  return PAGEREF_KEEP;
1453
1454          if (referenced_ptes) {
1455                  /*
1456                   * All mapped folios start out with page table
1457                   * references from the instantiating fault, so we need
1458                   * to look twice if a mapped file/anon folio is used more
1459                   * than once.
1460                   *
1461                   * Mark it and spare it for another trip around the
1462                   * inactive list. Another page table reference will
1463                   * lead to its activation.
1464                   *
1465                   * Note: the mark is set for activated folios as well
1466                   * so that recently deactivated but used folios are
1467                   * quickly recovered.
1468                   */
1469                  folio_set_referenced(folio);
1470
1471
1472
1473                  if (referenced_folio || referenced_ptes > 1)
1474                          return PAGEREF_ACTIVATE;
1475
1476                  /*
1477                   * Activate file-backed executable folios after first usage.
1478                   */
1479                  if ((vm_flags & VM_EXEC) && folio_is_file_lru(folio))
1480                          return PAGEREF_ACTIVATE;
1481
1482                  return PAGEREF_KEEP;
1483          }
1484
1485          /* Reclaim if clean, defer dirty folios to writeback */
1486          if (referenced_folio && folio_is_file_lru(folio))
1487                  return PAGEREF_RECLAIM_CLEAN;
1488
1489          return PAGEREF_RECLAIM;
1490 }
```

<!-- src: P1081-02 -->
清单 11-70：`mm/vmscan.c`：`folio_check_references()`

<!-- src: P1081-03 -->
`folio_check_references()` 首先利用 `folio_referenced()` 遍历页簇的反向映射，找出所有映射该页簇的 `struct vm_area_struct`（VMA）对象，然后遍历各对象的页表，直至 PTE 层；此时检查页表项的已访问标志，并同时以原子方式清除它。

<!-- page: 1082 -->

<!-- src: P1082-01 -->
反向映射功能通过 `folio_referenced_one()` 检查每个 VMA；该函数执行上述操作。

<!-- src: P1082-02 -->
`folio_referenced()` 还会取得所有引用该页簇的 VMA 的标志集合，并将其返回调用方。该函数返回找到的引用数。

<!-- src: P1082-03 -->
页表的更多内容见第 3 章，VMA 与进程内存见第 4 章，反向映射见第 7 章。

<!-- src: P1082-04 -->
取得这些信息后，我们测试并清除页簇的 `PG_referenced` 标志。

<!-- src: P1082-05 -->
该标志表示上次检查时发现页簇受到引用。每次检查都会清除它，因此只有页簇自上次检查后再次被引用，它才会重新设置。

<!-- src: P1082-06 -->
不过，在处理引用之前，我们先检查两个边缘情况。如果页簇来自被 `mlock()` 锁定的虚拟范围，如 `VM_LOCKED` 标志所示，它就不能回收，因此我们激活它，使它不妨碍回收。

<!-- src: P1082-07 -->
同样，如果判定页簇引用时发生锁争用，`folio_referenced()` 会返回 `-1`；此时我们只轮转页簇。

<!-- src: P1082-08 -->
最后执行核心检查：如果任何映射在上次检查之后确实引用了该页簇，就设置 `PG_referenced` 标志。

<!-- src: P1082-09 -->
随后判断上次检查时是否也有引用，或者是否有不止一个映射引用了该页簇。任一情况都表明该页簇可能属于工作集、此时几乎肯定正在使用，因此应激活它。

<!-- src: P1082-10 -->
否则，考虑一种特殊情况：若页簇受到引用，先前却未设置 `PG_referenced`，并且它有文件作为后备、映射了可执行代码（由 VMA 标志 `VM_EXEC` 指示），就跳过二次引用检查，直接通过 `PAGEREF_ACTIVATE` 指示立即激活。

<!-- src: P1082-11 -->
**注意：**内核特别尽力快速激活可执行代码的映射，因为回收这些映射会增加执行代码时的延迟。

<!-- src: P1082-12 -->
如果页簇这次受到引用、而上次没有，就通过 `PAGEREF_KEEP` 指示将它轮转到当前链表尾部。

<!-- src: P1082-13 -->
如果页簇自上次检查以来未受到引用，就表明它可以回收。如果它有文件作为后备，我们返回 `PAGEREF_RECLAIM_CLEAN`，表示仅在页簇干净时才回收，脏数据则留给回写处理。

<!-- src: P1082-14 -->
否则，返回 `PAGEREF_RECLAIM`，表示可以直接回收该页簇。

<!-- src: P1082-15 -->
### 11.5.11 回收时换出

<!-- src: P1082-16a -->
当我们需要把脏页簇写回磁盘时，无论是把交换缓存中以交换空间为后备的页簇写入磁盘交换空间，还是处理脏的文件后备

<!-- page: 1083 -->

<!-- src: P1083-01b -->
页簇，都是通过 `pageout()` 完成的；清单 11-71 展示了它（省略讨论范围外的缓冲区处理、跟踪钩子和统计更新）。

<!-- src: P1083-02a -->
```c
1211 /*
1212  * pageout is called by shrink_page_list() for each dirty page.
1213  * Calls ->writepage().
1214  */
1215 static pageout_t pageout(struct folio *folio, struct address_space *mapping,
1216                          struct swap_iocb **plug)
1217 {
1218          /*
1219           * If the folio is dirty, only perform writeback if that write
1220           * will be non-blocking. To prevent this allocation from being
1221           * stalled by pagecache activity. But note that there may be
1222           * stalls if we need to run get_block(). We could test
1223           * PagePrivate for that.
1224           *
1225           * If this process is currently in __generic_file_write_iter() against
1226           * this folio's queue, we can perform writeback even if that
1227           * will block.
1228           *
1229           * If the folio is swapcache, write it back even if that would
1230           * block, for some throttling. This happens by accident, because
1231           * swap_backing_dev_info is bust: it doesn't reflect the
1232           * congestion state of the swapdevs. Easy to fix, if needed.
1233           */
1234          if (!is_page_cache_freeable(folio))
1235                  return PAGE_KEEP;
1236          if (!mapping) {
...
1248                  return PAGE_KEEP;
1249          }
1250          if (mapping->a_ops->writepage == NULL)
1251                  return PAGE_ACTIVATE;
1252
1253          if (folio_clear_dirty_for_io(folio)) {
1254                  int res;
1255                  struct writeback_control wbc = {
1256                          .sync_mode = WB_SYNC_NONE,
1257                          .nr_to_write = SWAP_CLUSTER_MAX,
1258                          .range_start = 0,
1259                          .range_end = LLONG_MAX,
1260                          .for_reclaim = 1,
1261                          .swap_plug = plug,
1262                  };
1263
1264                  folio_set_reclaim(folio);
1265                  res = mapping->a_ops->writepage(&folio->page, &wbc);
```

<!-- page: 1084 -->

<!-- src: P1084-01b -->
```c
1266                  if (res < 0)
1267                          handle_write_error(mapping, folio, res);
1268                  if (res == AOP_WRITEPAGE_ACTIVATE) {
1269                          folio_clear_reclaim(folio);
1270                          return PAGE_ACTIVATE;
1271                  }
1272
1273                  if (!folio_test_writeback(folio)) {
1274                          /* synchronous write or broken a_ops? */
1275                          folio_clear_reclaim(folio);
1276                  }
...
1279                  return PAGE_SUCCESS;
1280          }
1281
1282          return PAGE_CLEAN;
1283 }
```

<!-- src: P1084-02 -->
清单 11-71：`mm/vmscan.c`：`pageout()`

<!-- src: P1084-03 -->
`pageout()` 首先通过 `is_page_cache_freeable` 检查关联的页缓存（或交换缓存）条目是否可释放；清单 11-72 展示了这一函数。

<!-- src: P1084-04 -->
```c
1039 static inline int is_page_cache_freeable(struct folio *folio)
1040 {
1041          /*
1042           * A freeable page cache page is referenced only by the caller
1043           * that isolated the page, the page cache and optional buffer
1044           * heads at page->private.
1045           */
1046          return folio_ref_count(folio) - folio_test_private(folio) ==
1047                  1 + folio_nr_pages(folio);
1048 }
```

<!-- src: P1084-05 -->
清单 11-72：`mm/vmscan.c`：`is_page_cache_freeable`

<!-- src: P1084-06 -->
重要的是，`is_page_cache_freeable` 确保我们不会试图回收那些被固定的次数超出预期引用数的页簇。

<!-- src: P1084-07 -->
回到清单 11-71 中的 `pageout()`：如果页簇目前不可释放，我们就指示将其轮转；同样，若未指定映射（例如一个没有交换缓存的匿名页簇），也如此处理。

<!-- src: P1084-08 -->
接着检查虚拟文件系统是否有用于写出单个页簇的钩子，即 `struct address_space->a_ops->writepage` 中的 `struct address_space_operations` 钩子。

<!-- src: P1084-09 -->
如果没有，就无法写出该页；但它是脏页，因此应让它不妨碍回收，故指示激活它。

<!-- src: P1084-10a -->
最后，准备开始回写。首先调用 `folio_clear_dirty_for_io()`，检查是否能够回写，

<!-- page: 1085 -->

<!-- src: P1085-01b -->
并重置脏标志，将页簇（及其关联的映射，不过此时映射应已清除）标记为干净。

<!-- src: P1085-02 -->
详细分析见第 10 章第 10.10 节的清单 10-30。

<!-- src: P1085-03 -->
如果能够回写，我们会回写 `SWAP_CLUSTER_MAX` 个页，并设置 `PG_reclaim` 标志；如此一来，回写结束时，`folio_rotate_reclaimable()` 会立即把页簇放到队列前端供回收（见清单 11-92 和第 11.7.7 节）。该函数在回写完成时由 `folio_end_writeback()` 调用（回写的总体介绍见第 10 章）。

<!-- src: P1085-04 -->
我们处理写入错误和文件系统指示应改为激活页簇的情况，还检查是否发生了同步 I/O，即页簇的 `PG_writeback` 标志是否已经清除。如果已清除，就清除 `PG_reclaim`，因为我们确定回写现已完成。

<!-- src: P1085-05 -->
这种情况下返回换出成功；否则，如果 `folio_clear_dirty_for_io()` 失败，说明试图调用它时页簇其实并非脏页，于是返回页簇为干净的结果。

<!-- src: P1085-06 -->
此逻辑针对交换空间的详细分析，见第 12 章第 12.2.4 节。

<!-- src: P1085-07 -->
### 11.5.12 回收时移除映射

<!-- src: P1085-08 -->
页簇接受回收、即将释放时，必须把它从包含它的“映射”中移除；这里的映射指 `folio_mapping()` 函数返回的对象。

<!-- src: P1085-09 -->
对于文件后备页簇，它是描述页缓存条目的 `struct address_space` 对象（页缓存详见第 9 章）；对于匿名页簇，它是描述包含该页簇的交换缓存的交换器地址空间的 `struct address_space` 对象，若不存在这种条目（即页簇不在交换缓存中），则为 `NULL`。

<!-- src: P1085-10 -->
**注意：**“映射”并不能很好地表达这个实体的含义，即页簇所属的整体抽象。它很容易与页簇的引用（自上次检查以来的访问次数），或页簇是否被映射（由页簇的映射计数决定）混淆。

<!-- src: P1085-11 -->
在存在映射时，回收会调用 `__remove_mapping()`。清单 11-73 展示了它（省略缺陷检查、部分较长的注释、讨论范围外的工作集及 cgroup 逻辑，以及映射缩减逻辑）。

<!-- src: P1085-12a -->
```c
1289 static int __remove_mapping(struct address_space *mapping, struct folio *folio,
1290                             bool reclaimed, struct mem_cgroup *target_memcg)
1291 {
1292          int refcount;
...
```

<!-- page: 1086 -->

<!-- src: P1086-01b -->
```c
1298          if (!folio_test_swapcache(folio))
1299                  spin_lock(&mapping->host->i_lock);
1300          xa_lock_irq(&mapping->i_pages);
...
1326          refcount = 1 + folio_nr_pages(folio);
1327          if (!folio_ref_freeze(folio, refcount))
1328                  goto cannot_free;
1329          /* note: atomic_cmpxchg in page_ref_freeze provides the smp_rmb */
1330          if (unlikely(folio_test_dirty(folio))) {
1331                  folio_ref_unfreeze(folio, refcount);
1332                  goto cannot_free;
1333          }
1334
1335          if (folio_test_swapcache(folio)) {
1336                  swp_entry_t swap = folio_swap_entry(folio);
...
1340                  __delete_from_swap_cache(folio, swap, shadow);
1341                  xa_unlock_irq(&mapping->i_pages);
1342                  put_swap_page(&folio->page, swap);
1343          } else {
1344                  void (*free_folio)(struct folio *);
1345
1346                  free_folio = mapping->a_ops->free_folio;
...
1366                  __filemap_remove_folio(folio, shadow);
1367                  xa_unlock_irq(&mapping->i_pages);
...
1370                  spin_unlock(&mapping->host->i_lock);
1371
1372                  if (free_folio)
1373                          free_folio(folio);
1374          }
1375
1376          return 1;
1377
1378 cannot_free:
1379          xa_unlock_irq(&mapping->i_pages);
1380          if (!folio_test_swapcache(folio))
1381                  spin_unlock(&mapping->host->i_lock);
1382          return 0;
1383 }
```

<!-- src: P1086-02 -->
清单 11-73：`mm/vmscan.c`：`__remove_mapping()`

<!-- src: P1086-03 -->
`__remove_mapping()` 首先取得适当的锁，以便从所属映射中移除页簇。

<!-- src: P1086-04a -->
随后进行关键的引用计数检查：必须避免回收被内核任务固定的页簇，此时我们预期

<!-- page: 1087 -->

<!-- src: P1087-01b -->
页缓存或交换缓存除我们为页簇中的各页施加的隔离引用之外，还持有一个引用。

<!-- src: P1087-02 -->
我们调用 `folio_ref_freeze()`，尝试以原子方式将现有引用计数改为零。如果失败，就直接退出，因为此时无法从映射中移除页簇，也就无法继续释放它。

<!-- src: P1087-03 -->
随后再次确认页簇不是脏的；如果是，就解除冻结并中止。

<!-- src: P1087-04 -->
接下来考虑交换空间的情况：从交换缓存中删除页簇。详细分析见第 12 章第 12.2.4 节。

<!-- src: P1087-05 -->
否则，通过 `__filemap_remove_folio()` 从所属 `struct address_space` 对象中的 xarray 移除该页簇；此函数详见第 9 章第 9.9.1 节的清单 9-89。

<!-- src: P1087-06 -->
如果文件系统在 `struct address_space->a_ops->free_folio` 的 `struct address_space_operations` 钩子中提供了 `free_folio()`，我们便调用它。

<!-- src: P1087-07 -->
然后返回，指示操作成功。

<!-- src: P1087-08 -->
## 11.6 回收限速

<!-- src: P1087-09 -->
### 11.6.1 一般回收限速

<!-- src: P1087-10 -->
在多种情况下，由于回收因种种原因未取得进展，我们必须暂停回收一段时间。这由 `reclaim_throttle()` 实现；稍后将在清单 11-75 中考察它。

<!-- src: P1087-11 -->
图 11-23 展示了调用此函数的各处代码。

<!-- src: P1087-12 -->
![PDF 物理页 1087 的原页图像](../images/page-1087-vector-snapshot.png)

<!-- src: P1087-13 -->
图 11-23：`reclaim_throttle()` 的调用方。

<!-- src: P1087-14 -->
在直接回收的情况下，我们有专门的直接回收限速，用于后备存储设备非常慢等导致回写非常缓慢的情形。这个特殊情况由 `throttle_direct_reclaim()` 处理（见清单 11-77），第 11.6.2 节将对此加以讨论。

<!-- src: P1087-15a -->
此外，我们还考虑直接回收陷入停滞、毫无进展的情况，此时直接睡眠一段时间较为合适。这个操作由

<!-- page: 1088 -->

<!-- src: P1088-01b -->
`shrink_zones()` 调用（见清单 11-21 和第 11.3 节）；后者又调用 `consider_reclaim_throttle()`，清单 11-74 展示了它。

<!-- src: P1088-02 -->
```c
3425 static void consider_reclaim_throttle(pg_data_t *pgdat, struct scan_control *sc)
3426 {
3427          /*
3428           * If reclaim is making progress greater than 12% efficiency then
3429           * wake all the NOPROGRESS throttled tasks.
3430           */
3431          if (sc->nr_reclaimed > (sc->nr_scanned >> 3)) {
3432                  wait_queue_head_t *wqh;
3433
3434                  wqh = &pgdat->reclaim_wait[VMSCAN_THROTTLE_NOPROGRESS];
3435                  if (waitqueue_active(wqh))
3436                          wake_up(wqh);
3437
3438                  return;
3439          }
3440
3441          /*
3442           * Do not throttle kswapd or cgroup reclaim on NOPROGRESS as it will
3443           * throttle on VMSCAN_THROTTLE_WRITEBACK if there are too many pages
3444           * under writeback and marked for immediate reclaim at the tail of the
3445           * LRU.
3446           */
3447          if (current_is_kswapd() || cgroup_reclaim(sc))
3448                  return;
3449
3450          /* Throttle if making no progress at high prioities. */
3451          if (sc->priority == 1 && !sc->nr_reclaimed)
3452                  reclaim_throttle(pgdat, VMSCAN_THROTTLE_NOPROGRESS);
3453 }
```

<!-- src: P1088-03 -->
清单 11-74：`mm/vmscan.c`：`consider_reclaim_throttle()`

<!-- src: P1088-04 -->
回收限速机制使用 `struct pglist_data->reclaim_wait` 数组，其中包含针对每一种回收限速类别的等待队列。

<!-- src: P1088-05 -->
**注意：**如本书其他部分所述，等待队列是内核中让线程在等待某个事件发生时进入睡眠的手段。回收限速发生时，我们建立一个等待队列条目，然后睡眠；但等待队列是可访问的，因此这些线程能够被唤醒。

<!-- src: P1088-06 -->
清单 11-74 中的 `consider_reclaim_throttle()` 由 `shrink_zones()` 在直接回收过程中调用，针对的是可从中分配内存的第一个节点。

<!-- page: 1089 -->

<!-- src: P1089-01 -->
在这个函数中，我们关心直接回收是否取得足够进展。实质上有一个高水位线：一旦已回收页数超过已扫描页数的 `2³` 或 `1/8`，即 `12.5%`，就唤醒所有受到限速的进程。

<!-- src: P1089-02 -->
否则，如果完全没有回收任何页，并且当前处于最低优先级（一，即扫描整个非活跃和活跃链表的情况），就表明我们根本无法取得进展，因此应通过 `reclaim_throttle()` 对该进程限速（见清单 11-75）。

<!-- src: P1089-03 -->
此时以枚举 `vmscan_throttle_state` 中的 `VMSCAN_THROTTLE_NOPROGRESS` 值指定这种情况。

<!-- src: P1089-04 -->
清单 11-75 展示了 `reclaim_throttle()`（省略实时内核调度逻辑及跟踪钩子）。

<!-- src: P1089-05a -->
```c
1104 void reclaim_throttle(pg_data_t *pgdat, enum vmscan_throttle_state reason)
1105 {
1106          wait_queue_head_t *wqh = &pgdat->reclaim_wait[reason];
1107          long timeout, ret;
1108          DEFINE_WAIT(wait);
1109
1110          /*
1111           * Do not throttle IO workers, kthreads other than kswapd or
1112           * workqueues. They may be required for reclaim to make
1113           * forward progress (e.g. journalling workqueues or kthreads).
1114           */
1115          if (!current_is_kswapd() &&
1116              current->flags & (PF_IO_WORKER|PF_KTHREAD)) {
...
1118                  return;
1119          }
1120
1121          /*
1122           * These figures are pulled out of thin air.
1123           * VMSCAN_THROTTLE_ISOLATED is a transient condition based on too many
1124           * parallel reclaimers which is a short-lived event so the timeout is
1125           * short. Failing to make progress or waiting on writeback are
1126           * potentially long-lived events so use a longer timeout. This is shaky
1127           * logic as a failure to make progress could be due to anything from
1128           * writeback to a slow device to excessive references pages at the tail
1129           * of the inactive LRU.
1130           */
1131          switch(reason) {
1132          case VMSCAN_THROTTLE_WRITEBACK:
1133                  timeout = HZ/10;
1134
1135                  if (atomic_inc_return(&pgdat->nr_writeback_throttled) == 1) {
1136                          WRITE_ONCE(pgdat->nr_reclaim_start,
```

<!-- page: 1090 -->

<!-- src: P1090-01b -->
```c
1137                                  node_page_state(pgdat, NR_THROTTLED_WRITTEN));
1138                  }
1139
1140                  break;
1141          case VMSCAN_THROTTLE_CONGESTED:
1142                  fallthrough;
1143          case VMSCAN_THROTTLE_NOPROGRESS:
1144                  if (skip_throttle_noprogress(pgdat)) {
...
1146                          return;
1147                  }
1148
1149                  timeout = 1;
1150
1151                  break;
1152          case VMSCAN_THROTTLE_ISOLATED:
1153                  timeout = HZ/50;
1154                  break;
1155          default:
1156                  WARN_ON_ONCE(1);
1157                  timeout = HZ;
1158                  break;
1159          }
1160
1161          prepare_to_wait(wqh, &wait, TASK_UNINTERRUPTIBLE);
1162          ret = schedule_timeout(timeout);
1163          finish_wait(wqh, &wait);
1164
1165          if (reason == VMSCAN_THROTTLE_WRITEBACK)
1166                  atomic_dec(&pgdat->nr_writeback_throttled);
...
1171 }
```

<!-- src: P1090-02 -->
清单 11-75：`mm/vmscan.c`：`reclaim_throttle()`

<!-- src: P1090-03 -->
`reclaim_throttle()` 处理以下四种情况：

<!-- src: P1090-04 -->
- `VMSCAN_THROTTLE_WRITEBACK`：正在回写的页簇使回收饱和，却仍未写回磁盘；因此必须对回收限速，给它们完成回写的机会。这种情况如何出现，见第 11.5.3 节。

<!-- src: P1090-05 -->
- `VMSCAN_THROTTLE_ISOLATED`：许多直接回收线程可能在隔离了一批页簇后进入睡眠（页簇隔离详见第 11.5.8 节），导致隔离页簇数增长过多，使 LRU 链表缩得比应有的更小。此时我们进行限速。回收逻辑和内存紧缩都会调用这一机制，因为两者都会隔离页簇。

<!-- src: P1090-06 -->
- `VMSCAN_THROTTLE_NOPROGRESS`：直接回收毫无进展时，由 `consider_reclaim_throttle()` 调用（见清单 11-74）。

<!-- page: 1091 -->

<!-- src: P1091-01 -->
- `VMSCAN_THROTTLE_CONGESTED`：标记为待回写和立即回收的页簇，在链表中轮转了一圈，却仍未写回（因而也未被回收）；所以我们对回收限速，给这些页簇回写的机会。此情况如何出现，见第 11.5.3 节。

<!-- src: P1091-02 -->
清单 11-75 中的 `reclaim_throttle()` 首先跳过对 `kswapd` 以外的内核线程及 I/O 工作线程的限速，以免阻断回收成功所必需的前进进程。

<!-- src: P1091-03 -->
随后根据限速模式确定一系列任意设定的超时时间。对于 `VMSCAN_THROTTLE_WRITEBACK`，还通过 `struct pglist_data->nr_writeback_throttled` 跟踪正在发生的回写限速；每当此值首次递增，即回写限速开始时，还会设置 `struct pglist_data->nr_reclaim_start` 字段，以跟踪受限速时已写入的基本页数。

<!-- src: P1091-04 -->
在 `VMSCAN_THROTTLE_WRITEBACK` 情况下，限速时长为十分之一秒；对于 `VMSCAN_THROTTLE_CONGESTED` 和 `VMSCAN_THROTTLE_NOPROGRESS`，则等待可能的最短时间，除非 `skip_throttle_noprogress()` 指示应跳过限速（稍后将在清单 11-76 中考察）。

<!-- src: P1091-05 -->
最后，在 `VMSCAN_THROTTLE_ISOLATED` 模式下，等待五十分之一秒。然后通过 `prepare_to_wait()`、`schedule_timeout()` 和 `finish_wait()` 进入睡眠。这些函数的讨论见清单 11-29 附近。

<!-- src: P1091-06 -->
请注意，在此过程中也可能被提前唤醒。最后，若处于 `VMSCAN_THROTTLE_WRITEBACK` 情况，便递减 `struct pglist_data->nr_writeback_throttled`，因为限速已经结束。

<!-- src: P1091-07 -->
清单 11-76 展示了 `skip_throttle_noprogress()`。

<!-- src: P1091-08a -->
```c
1071 static bool skip_throttle_noprogress(pg_data_t *pgdat)
1072 {
1073          int reclaimable = 0, write_pending = 0;
1074          int i;
1075
1076          /*
1077           * If kswapd is disabled, reschedule if necessary but do not
1078           * throttle as the system is likely near OOM.
1079           */
1080          if (pgdat->kswapd_failures >= MAX_RECLAIM_RETRIES)
1081                  return true;
1082
1083          /*
1084           * If there are a lot of dirty/writeback pages then do not
1085           * throttle as throttling will occur when the pages cycle
1086           * towards the end of the LRU if still under writeback.
1087           */
1088          for (i = 0; i < MAX_NR_ZONES; i++) {
1089                  struct zone *zone = pgdat->node_zones + i;
1090
```

<!-- page: 1092 -->

<!-- src: P1092-01b -->
```c
1091                  if (!managed_zone(zone))
1092                          continue;
1093
1094                  reclaimable += zone_reclaimable_pages(zone);
1095                  write_pending += zone_page_state_snapshot(zone,
1096                                                    NR_ZONE_WRITE_PENDING);
1097          }
1098          if (2 * write_pending <= reclaimable)
1099                  return true;
1100
1101          return false;
1102 }
```

<!-- src: P1092-02 -->
清单 11-76：`mm/vmscan.c`：`skip_throttle_noprogress()`

<!-- src: P1092-03 -->
`skip_throttle_noprogress()` 首先在间接回收失败时指示跳过限速（我们已连续 `MAX_RECLAIM_RETRIES` 次未能回收页簇，该常量硬编码为十六；此节点的 `kswapd` 内核线程现已停下）。

<!-- src: P1092-04 -->
然后判断待写入页数（脏页、正在回写的页或其他不稳定页的总数）是否小于或等于全部可回收页数（各 LRU 向量大小之和）的一半；如果是，就跳过限速。

<!-- src: P1092-05 -->
如果超过一半，就不跳过限速。因此，只有出现大量脏页或正在回写的页时才会执行限速。

<!-- src: P1092-06 -->
所有这类判断都是依据真实工作负载形成的启发式规则，用于相应调整回收行为。

<!-- src: P1092-07 -->
### 11.6.2 直接回收限速

<!-- src: P1092-08 -->
执行直接回收时，`__perform_reclaim()` 会在当前线程的 `struct task_struct->flags` 字段中设置 `PF_MEMALLOC` 标志（见清单 11-18）。这使 `__gfp_pfmemalloc_flags()`（见第 11.1 节的清单 11-5）允许忽略水位线（通过 `ALLOC_NO_WATERMARKS`）。

<!-- src: P1092-09 -->
这有一定风险：如果回收因某种原因进行得很慢，我们可能将内存储备耗尽到危险的低水平。为避免如此，我们会检查储备是否趋低，并在必要时对直接回收限速。

<!-- src: P1092-10 -->
这一操作由 `throttle_direct_reclaim()` 完成，如清单 11-77 所示。

<!-- src: P1092-11a -->
```c
3712 /*
3713  * Throttle direct reclaimers if backing storage is backed by the network
3714  * and the PFMEMALLOC reserve for the preferred node is getting dangerously
3715  * depleted. kswapd will continue to make progress and wake the processes
3716  * when the low watermark is reached.
3717  *
3718  * Returns true if a fatal signal was delivered during throttling. If this
3719  * happens, the page allocator should not consider triggering the OOM killer.
```

<!-- page: 1093 -->

<!-- src: P1093-01b -->
```c
3720  */
3721 static bool throttle_direct_reclaim(gfp_t gfp_mask, struct zonelist *zonelist,
3722                                     nodemask_t *nodemask)
3723 {
3724          struct zoneref *z;
3725          struct zone *zone;
3726          pg_data_t *pgdat = NULL;
3727
3728          /*
3729           * Kernel threads should not be throttled as they may be indirectly
3730           * responsible for cleaning pages necessary for reclaim to make forward
3731           * progress. kjournald for example may enter direct reclaim while
3732           * committing a transaction where throttling it could forcing other
3733           * processes to block on log_wait_commit().
3734           */
3735          if (current->flags & PF_KTHREAD)
3736                  goto out;
3737
3738          /*
3739           * If a fatal signal is pending, this process should not throttle.
3740           * It should return quickly so it can exit and free its memory
3741           */
3742          if (fatal_signal_pending(current))
3743                  goto out;
3744
3745          /*
3746           * Check if the pfmemalloc reserves are ok by finding the first node
3747           * with a usable ZONE_NORMAL or lower zone. The expectation is that
3748           * GFP_KERNEL will be required for allocating network buffers when
3749           * swapping over the network so ZONE_HIGHMEM is unusable.
3750           *
3751           * Throttling is based on the first usable node and throttled processes
3752           * wait on a queue until kswapd makes progress and wakes them. There
3753           * is an affinity then between processes waking up and where reclaim
3754           * progress has been made assuming the process wakes on the same node.
3755           * More importantly, processes running on remote nodes will not compete
3756           * for remote pfmemalloc reserves and processes on different nodes
3757           * should make reasonable progress.
3758           */
3759          for_each_zone_zonelist_nodemask(zone, z, zonelist,
3760                                          gfp_zone(gfp_mask), nodemask) {
3761                  if (zone_idx(zone) > ZONE_NORMAL)
3762                          continue;
3763
```

<!-- page: 1094 -->

<!-- src: P1094-01c -->
```c
3764                  /* Throttle based on the first usable node */
3765                  pgdat = zone->zone_pgdat;
3766                  if (allow_direct_reclaim(pgdat))
3767                          goto out;
3768                  break;
3769          }
3770
3771          /* If no zone was usable by the allocation flags then do not throttle */
3772          if (!pgdat)
3773                  goto out;
```

<!-- src: P1094-02 -->
清单 11-77：`mm/vmscan.c`：`throttle_direct_reclaim()` 的初始检查。

<!-- src: P1094-03 -->
`throttle_direct_reclaim()` 旨在考虑一种情况：由于回收速度很慢，内存储备不断下降，因而应对直接回收限速。例如，交换空间或页缓存的后备存储位于网络挂载之上，就可能出现这种情况。

<!-- src: P1094-04 -->
与内核中许多机制一样，这里的判断也具有很强的启发式性质，并考虑了若干边缘情况。请注意，如果函数返回真，直接回收就不会发生，调用它的 `try_to_free_pages()` 最终将向 `__alloc_pages_slowpath()` 返回“已取得进展”（尽管实际上没有取得进展）；这意味着我们不会调用 OOM 杀手，而是循环重试。

<!-- src: P1094-05 -->
只有在限速后的一种特定情况下才会如此；稍后会考察。一般而言，该函数返回假（跳转到 `out` 标签时也是如此）。返回假时，直接回收会照常进行。

<!-- src: P1094-06 -->
首先排除内核线程，因为对它们的回收限速可能使依赖它们的其他工作停滞。

<!-- src: P1094-07 -->
其次，如果有待处理的致命信号，就不应限速，否则只会延迟进程的拆除；我们需要确保在进程随即释放其全部内存之前，为这一过程释放足够内存。

<!-- src: P1094-08 -->
然后遍历可能供分配的每个内存区（关于节点、内存区、内存区列表及相关内容，见第 2 章第 2.4 节）。

<!-- src: P1094-09 -->
只考虑普通内存区（数值上不高于 `ZONE_NORMAL` 的内存区，因此实际排除了 `ZONE_MOVABLE` 和 `ZONE_DEVICE` 等特殊内存区），并检查这些内存区所在的每个节点是否允许直接回收，即其内存储备没有显示耗尽迹象。

<!-- src: P1094-10 -->
节点是否允许直接回收，由 `allow_direct_reclaim()` 检查；稍后将在清单 11-79 中考察它。

<!-- src: P1094-11 -->
最后，如果没有找到位于 `ZONE_NORMAL` 或更低级别的内存区，就完全不进行限速，因为无法评估这些内存区。

<!-- src: P1094-12 -->
清单 11-78 展示了限速逻辑。

<!-- src: P1094-13a -->
```c
3775          /* Account for the throttling */
```

<!-- page: 1095 -->

<!-- src: P1095-01b -->
```c
3776          count_vm_event(PGSCAN_DIRECT_THROTTLE);
3777
3778          /*
3779           * If the caller cannot enter the filesystem, it's possible that it
3780           * is due to the caller holding an FS lock or performing a journal
3781           * transaction in the case of a filesystem like ext[3|4]. In this case,
3782           * it is not safe to block on pfmemalloc_wait as kswapd could be
3783           * blocked waiting on the same lock. Instead, throttle for up to a
3784           * second before continuing.
3785           */
3786          if (!(gfp_mask & __GFP_FS))
3787                  wait_event_interruptible_timeout(pgdat->pfmemalloc_wait,
3788                          allow_direct_reclaim(pgdat), HZ);
3789          else
3790                  /* Throttle until kswapd wakes the process */
3791                  wait_event_killable(zone->zone_pgdat->pfmemalloc_wait,
3792                          allow_direct_reclaim(pgdat));
3793
3794          if (fatal_signal_pending(current))
3795                  return true;
3796
3797 out:
3798          return false;
3799 }
```

<!-- src: P1095-02 -->
清单 11-78：`mm/vmscan.c`：`throttle_direct_reclaim()` 的限速部分。

<!-- src: P1095-03 -->
清单 11-78 所示的 `throttle_direct_reclaim()` 部分执行实际限速，使进程暂停，直到 `kswapd`——执行间接回收的内核线程——释放足够内存，允许直接回收继续（注意，在此之前我们已先触发间接回收，才尝试直接回收）。

<!-- src: P1095-04 -->
如果获取空闲页（Get Free Pages，GFP）标志掩码中未设置 `__GFP_FS`，就表示禁止访问文件系统（GFP 标志详见第 2 章第 2.6 节）。

<!-- src: P1095-05 -->
此时设置一个超时，以避免直接回收和间接回收等待同一事物时发生死锁。

<!-- src: P1095-06 -->
如果不是这种情况，就一直等待到间接回收建立足够的内存储备、可以继续，并通知我们这一点。

<!-- src: P1095-07 -->
最后，限速结束后，再次检查是否有待处理的致命信号。如果有，就中止直接回收，因为此时间接回收已完成所需工作，我们可以直接退出回收机制，正确处理致命信号。

<!-- src: P1095-08 -->
否则，继续直接回收。这里等待的是 `struct pglist_data->pfmemalloc_wait`，一个专门用于控制直接回收限速的等待队列。

<!-- page: 1096 -->

<!-- src: P1096-01 -->
当间接回收在 `balance_pgdat()` 中取得进展时，会唤醒这个等待队列（见第 11.4.4 节的清单 11-32）：这里再次测试 `allow_direct_reclaim()`（见清单 11-79），若返回真，就唤醒 `struct pglist_data->pfmemalloc_wait`。

<!-- src: P1096-02 -->
在间接回收进程即将进入睡眠之前，`prepare_kswapd_sleep()`（见第 11.4.3 节的清单 11-30）也会唤醒这个队列，以避免竞争条件使直接回收持续停滞。

<!-- src: P1096-03 -->
清单 11-79 展示了 `allow_direct_reclaim()`。

<!-- src: P1096-04a -->
```c
3672 static bool allow_direct_reclaim(pg_data_t *pgdat)
3673 {
3674          struct zone *zone;
3675          unsigned long pfmemalloc_reserve = 0;
3676          unsigned long free_pages = 0;
3677          int i;
3678          bool wmark_ok;
3679
3680          if (pgdat->kswapd_failures >= MAX_RECLAIM_RETRIES)
3681                  return true;
3682
3683          for (i = 0; i <= ZONE_NORMAL; i++) {
3684                  zone = &pgdat->node_zones[i];
3685                  if (!managed_zone(zone))
3686                          continue;
3687
3688                  if (!zone_reclaimable_pages(zone))
3689                          continue;
3690
3691                  pfmemalloc_reserve += min_wmark_pages(zone);
3692                  free_pages += zone_page_state(zone, NR_FREE_PAGES);
3693          }
3694
3695          /* If there are no reserves (unexpected config) then do not throttle */
3696          if (!pfmemalloc_reserve)
3697                  return true;
3698
3699          wmark_ok = free_pages > pfmemalloc_reserve / 2;
3700
3701          /* kswapd must be awake if processes are being throttled */
3702          if (!wmark_ok && waitqueue_active(&pgdat->kswapd_wait)) {
3703                  if (READ_ONCE(pgdat->kswapd_highest_zoneidx) > ZONE_NORMAL)
3704                          WRITE_ONCE(pgdat->kswapd_highest_zoneidx, ZONE_NORMAL);
3705
3706                  wake_up_interruptible(&pgdat->kswapd_wait);
3707          }
3708
```

<!-- page: 1097 -->

<!-- src: P1097-01b -->
```c
3709          return wmark_ok;
3710 }
```

<!-- src: P1097-02 -->
清单 11-79：`mm/vmscan.c`：`allow_direct_reclaim()`

<!-- src: P1097-03 -->
`allow_direct_reclaim()` 首先判断该节点的间接回收尝试次数是否超过允许的次数（由 `MAX_RECLAIM_RETRIES` 定义，硬编码为 16）。如果是，间接回收就帮不上忙，只剩直接回收可用，所以应允许它继续。

<!-- src: P1097-04 -->
否则，遍历指定节点的所有内存区，跳过不受管理的内存区（由 `managed_zone()` 判定），即伙伴分配器在其中连一页也不管理的内存区（详见第 2 章）。此外，还跳过那些根本没有可回收页的内存区，由 `zone_reclaimable_pages()` 判定。

<!-- src: P1097-05 -->
随后累计为使用 `PF_MEMALLOC` 任务标志进行分配而设置的所有储备，也就是各内存区的最低水位线；同时累计各内存区的空闲页数。

<!-- src: P1097-06 -->
如果出现根本没有设置任何储备的异常情况，就退出并允许直接回收，因为不存在的内存储备不可能被侵犯。这是一个奇特的配置，但仍须考虑。

<!-- src: P1097-07 -->
最后检查各内存区累计空闲页数是否超过累计内存储备的一半，以判定直接回收能否继续。

<!-- src: P1097-08 -->
这说明回收运作得足够合理，直接回收可以继续，不必限速。

<!-- src: P1097-09 -->
最后，如果即将表明应进行限速，我们会确保间接交换被唤醒，并重置它，使其从 `ZONE_NORMAL` 或更低级别的内存区回收，以取得能够补充各可分配内存区储备的页。

<!-- src: P1097-10 -->
## 11.7 页簇批次

<!-- src: P1097-11 -->
每个 `lruvec` 都有一个争用严重的 `lru_lock`。因此，批量执行 `lruvec` 操作并在批次处理期间持锁，通常比逐页簇反复获取和释放锁更高效。请注意，我们不会将复合页簇组成批次。

<!-- src: P1097-12 -->
这些批次由 `struct folio_batch` 对象表示（与传统的 `struct pagevec` 对象逐字节相同）：

<!-- src: P1097-13a -->
```c
74  /**
75   * struct folio_batch - A collection of folios.
76   *
77   * The folio_batch is used to amortise the cost of retrieving and
78   * operating on a set of folios. The order of folios in the batch may be
79   * significant (eg delete_from_page_cache_batch()). Some users of the
```

<!-- page: 1098 -->

<!-- src: P1098-01b -->
```c
80   * folio_batch store "exceptional" entries in it which can be removed
81   * by calling folio_batch_remove_exceptionals().
82   */
83  struct folio_batch {
84          unsigned char nr;
85          bool percpu_pvec_drained;
86          struct folio *folios[PAGEVEC_SIZE];
87  };
```

<!-- src: P1098-02 -->
清单 11-80：`include/linux/pagevec.h`：`struct folio_batch`

<!-- src: P1098-03 -->
每个批次最多有 `PAGEVEC_SIZE` 个条目（硬编码为 15。根据结构体对齐规则，最终每个批次恰好占 16 个系统字；在 64 位系统上是 128 字节，即每批次两个缓存行）。

<!-- src: P1098-04 -->
各字段如下：

<!-- src: P1098-05 -->
- `nr`：表示批次中的页簇数。

<!-- src: P1098-06 -->
- `percpu_pvec_drained`：此标志表示是否已发起排空；排空是指将批次中的页簇放回适当的 `lruvec` 链表。

<!-- src: P1098-07 -->
- `folios`：含有 `PAGEVEC_SIZE` 个页簇的数组。

<!-- src: P1098-08 -->
页簇批次可以独立使用，但核心批次保存在一系列每 CPU 全局对象中，并按各批次中的页簇将接受的操作分开：

<!-- src: P1098-09 -->
### 11.7.1 CPU 页簇批次

<!-- src: P1098-10 -->
其余页簇批次均声明于 `struct cpu_fbatches`，并在 `cpu_fbatches` 中实例化：

<!-- src: P1098-11a -->
```c
58  /*
59   * The following folio batches are grouped together because they are protected
60   * by disabling preemption (and interrupts remain enabled).
61   */
62  struct cpu_fbatches {
63          local_lock_t lock;
64          struct folio_batch lru_add;
65          struct folio_batch lru_deactivate_file;
66          struct folio_batch lru_deactivate;
67          struct folio_batch lru_lazyfree;
68  #ifdef CONFIG_SMP
69          struct folio_batch activate;
70  #endif
71  };
72  static DEFINE_PER_CPU(struct cpu_fbatches, cpu_fbatches) = {
73          .lock = INIT_LOCAL_LOCK(lock),
```

<!-- page: 1099 -->

<!-- src: P1099-01b -->
```c
74  };
```

<!-- src: P1099-02 -->
清单 11-81：`mm/swap.c`：`struct cpu_fbatches` 与 `cpu_fbatches`

<!-- src: P1099-03 -->
访问这些批次时会持有局部锁，持锁期间禁用抢占。

<!-- src: P1099-04 -->
### 11.7.2 LRU 轮转

<!-- src: P1099-05 -->
LRU 轮转维护一个页簇批次。这项操作将页簇放到非活跃链表尾部，以便接下来回收（稍后将详细讨论）。`folio_rotate_reclaimable()` 在回写结束时使用它（也就是脏文件页簇的数据写回磁盘时；回写详见第 10 章）。此操作要求禁用 IRQ，因此单独保存在局部的 `struct lru_rotate` 对象中，并实例化为 `lru_rotate`：

<!-- src: P1099-06 -->
```c
49  /* Protecting only lru_rotate.fbatch which requires disabling interrupts */
50  struct lru_rotate {
51          local_lock_t lock;
52          struct folio_batch fbatch;
53  };
54  static DEFINE_PER_CPU(struct lru_rotate, lru_rotate) = {
55          .lock = INIT_LOCAL_LOCK(lock),
56  };
```

<!-- src: P1099-07 -->
清单 11-82：`mm/swap.c`：`struct lru_rotate` 与 `lru_rotate`

<!-- src: P1099-08 -->
访问此批次时持有局部锁，持锁期间会禁用抢占并屏蔽中断。

<!-- src: P1099-09 -->
### 11.7.3 `mlock`

<!-- src: P1099-10 -->
最后，另有单独的 `mlock()` 页簇链表，供被 `mlock` 锁定、即变为不可逐出的页簇使用：

<!-- src: P1099-11 -->
```c
31  struct mlock_pvec {
32          local_lock_t lock;
33          struct pagevec vec;
34  };
35
36  static DEFINE_PER_CPU(struct mlock_pvec, mlock_pvec) = {
37          .lock = INIT_LOCAL_LOCK(lock),
38  };
```

<!-- src: P1099-12 -->
清单 11-83：`mm/mlock.c`：`struct mlock_pvec` 与 `mlock_pvec`

<!-- src: P1099-13 -->
访问它时持有局部锁，持锁期间禁用抢占。

<!-- page: 1100 -->

<!-- src: P1100-01 -->
请注意，这个页簇批次与其余批次分开维护：尽管其中的页簇也按批处理，却不使用下文所述的相同回调机制。

<!-- src: P1100-02 -->
### 11.7.4 页簇操作

<!-- src: P1100-03 -->
前面考察 `lruvec` 操作时，我们暂未讨论使用页簇批次的操作。这些操作由执行实际所需工作的回调函数实现。现在来看这些函数：

<!-- src: P1100-04 -->
![PDF 物理页 1100 的原页矢量图](../images/page-1100-vector-snapshot.png)

<!-- src: P1100-05 -->
图 11-24：`lruvec` 页簇批次排空回调。

<!-- src: P1100-06 -->
这些函数实际执行从 `lruvec` 添加和移除页簇的操作；排空每个页簇批次时，会以 `move_fn_t` 回调的形式调用它们。批次达到容量上限（`PAGEVEC_SIZE`）时会排空，手动发起排空时也会如此。

<!-- src: P1100-07 -->
`folio_batch_move_lru()` 执行每个批次的实际排空操作：

<!-- src: P1100-08a -->
```c
232 static void folio_batch_move_lru(struct folio_batch *fbatch, move_fn_t move_fn)
233 {
234          int i;
235          struct lruvec *lruvec = NULL;
236          unsigned long flags = 0;
237
238          for (i = 0; i < folio_batch_count(fbatch); i++) {
239                  struct folio *folio = fbatch->folios[i];
240
241                  /* block memcg migration while the folio moves between lru */
242                  if (move_fn != lru_add_fn && !folio_test_clear_lru(folio))
243                          continue;
```

<!-- page: 1101 -->

<!-- src: P1101-01b -->
```c
244
245                  lruvec = folio_lruvec_relock_irqsave(folio, lruvec, &flags);
246                  move_fn(lruvec, folio);
247
248                  folio_set_lru(folio);
249          }
250
251          if (lruvec)
252                  unlock_page_lruvec_irqrestore(lruvec, flags);
253          folios_put(fbatch->folios, folio_batch_count(fbatch));
254          folio_batch_init(fbatch);
255 }
```

<!-- src: P1101-02 -->
清单 11-84：`mm/swap.c`：`folio_batch_move_lru()`

<!-- src: P1101-03 -->
其逻辑如下：

<!-- src: P1101-04 -->
1. 对页簇批次中的每个条目（条目数取自 `nr` 字段，经 `folio_batch_count()` 访问）：

<!-- src: P1101-05 -->
   a. 通过 `folio_test_clear_lru()` 清除页簇的 LRU 标志（若已设置），并判断之前是否设置过。

<!-- src: P1101-06 -->
   b. 如果指定的回调不是 `lru_add_fn()`，且该页簇不是 LRU 页簇，即目前不在任何 LRU 上，就跳过它。在此处，我们唯一预期会处理非 LRU 页簇的情况，是通过 `lru_add_fn()` 添加页簇。

<!-- src: P1101-07 -->
   c. 使用 `folio_lruvec_relock_irqsave()` 确定页簇所在的 `lruvec`（通过 `folio_lruvec()`），并与上次锁定的 `lruvec` 比较。如果相同，就不执行任何操作；否则通过 `unlock_page_lruvec_irqrestore()` 释放先前的锁，再通过 `folio_lruvec_lock_irqsave()` 锁定新的 `lruvec`。持有 `lruvec` 锁期间始终禁用中断。

<!-- src: P1101-08 -->
   d. 调用指定的回调 `move_fn`。请注意，各回调在执行操作前都通过 `folio_get()` 增加页簇的引用计数，以免处理期间页簇被释放。

<!-- src: P1101-09 -->
   e. 通过 `folio_set_lru()` 设置页簇的 LRU 标志。

<!-- src: P1101-10 -->
2. 通过 `unlock_page_lruvec_irqrestore()` 解锁 `lruvec`。

<!-- src: P1101-11 -->
3. 使用 `folios_put()` 递减各页簇在页簇操作期间增加的引用计数。

<!-- src: P1101-12 -->
4. 最后，通过 `folio_batch_init()` 重置页簇批次：将 `nr` 字段重置为 0，并将 `percpu_pvec_drained` 设为假。请注意，调用该函数之前已经取得局部锁，因此可以安全修改批次。

<!-- src: P1101-13 -->
只有执行排空的函数才会直接调用 `folio_batch_move_lru()`。其他情况下使用 `folio_batch_add_and_move()`，它向批次添加页簇；如果批次已满，或出现边缘情况，就通过 `folio_batch_move_lru()` 排空批次：

<!-- src: P1101-14a -->
```c
257 static void folio_batch_add_and_move(struct folio_batch *fbatch,
258                  struct folio *folio, move_fn_t move_fn)
```

<!-- page: 1102 -->

<!-- src: P1102-01b -->
```c
259 {
260          if (folio_batch_add(fbatch, folio) && !folio_test_large(folio) &&
261              !lru_cache_disabled())
262                  return;
263          folio_batch_move_lru(fbatch, move_fn);
264 }
```

<!-- src: P1102-02 -->
清单 11-85：`mm/swap.c`：`folio_batch_add_and_move()`

<!-- src: P1102-03 -->
始终执行排空的边缘情况有两种：页是复合页（由 `folio_test_large()` 检查），或 LRU 缓存被完全禁用（由 `lru_cache_disabled()` 检查）。前一种情况下，底层基本页已经很大，再进行批量处理意义较小。

<!-- src: P1102-04 -->
每个批次通过 `folio_batch_add()` 加入页簇；该函数返回批次中仍可用的槽位数。调用它时，当然须持有适用于该批次的所有局部锁：

<!-- src: P1102-05 -->
```c
116 /**
117  * folio_batch_add() - Add a folio to a batch.
118  * @fbatch: The folio batch.
119  * @folio: The folio to add.
120  *
121  * The folio is added to the end of the batch.
122  * The batch must have previously been initialised using folio_batch_init().
123  *
124  * Return: The number of slots still available.
125  */
126 static inline unsigned folio_batch_add(struct folio_batch *fbatch,
127                 struct folio *folio)
128 {
129          fbatch->folios[fbatch->nr++] = folio;
130          return fbatch_space(fbatch);
131 }
```

<!-- src: P1102-06 -->
清单 11-86：`include/linux/pagevec.h`：`folio_batch_add()`

<!-- src: P1102-07 -->
可用的页簇批次空间通过 `fbatch_space()` 判定：

<!-- src: P1102-08 -->
```c
111 static inline unsigned int fbatch_space(struct folio_batch *fbatch)
112 {
113          return PAGEVEC_SIZE - fbatch->nr;
114 }
```

<!-- src: P1102-09 -->
清单 11-87：`include/linux/pagevec.h`：`fbatch_space()`

<!-- src: P1102-10 -->
它只是用页簇批次大小 `PAGEVEC_SIZE` 减去批次中的当前页簇数。由于批次是每 CPU 的，且局部锁会禁用抢占，所以这一操作是安全的。

<!-- src: P1102-11a -->
接下来考察所有调用 `folio_batch_add_and_move()` 的函数：它们是除排空批次以外，所有通过批次操作页簇的函数，

<!-- page: 1103 -->

<!-- src: P1103-01b -->
也就是通常在 `lruvec` 中操作用户空间页簇的方式：

<!-- src: P1103-02 -->
![PDF 物理页 1103 的原页矢量图](../images/page-1103-vector-snapshot.png)

<!-- src: P1103-03 -->
图 11-25：非排空页簇批次操作。

<!-- src: P1103-04 -->
除 `folio_add_lru()` 外，所有这些函数都会在链表间移动页簇（`mark_page_lazyfree()` 只是把页簇移入非活跃链表）；只有 `folio_add_lru()` 是首次将页簇加入 LRU 的途径。先来看它：

<!-- src: P1103-05 -->
### 11.7.5 将页簇加入批次

<!-- src: P1103-06 -->
我们用 `folio_add_lru()` 将页簇加入批次；清单 11-88 展示了它。

<!-- src: P1103-07a -->
```c
470 /**
471  * folio_add_lru - Add a folio to an LRU list.
472  * @folio: The folio to be added to the LRU.
473  *
474  * Queue the folio for addition to the LRU. The decision on whether
475  * to add the page to the [in]active [file|anon] list is deferred until the
476  * folio_batch is drained. This gives a chance for the caller of folio_add_lru()
477  * have the folio added to the active list using folio_mark_accessed().
478  */
479 void folio_add_lru(struct folio *folio)
480 {
481          struct folio_batch *fbatch;
482
483          VM_BUG_ON_FOLIO(folio_test_active(folio) &&
484                          folio_test_unevictable(folio), folio);
485          VM_BUG_ON_FOLIO(folio_test_lru(folio), folio);
```

<!-- page: 1104 -->

<!-- src: P1104-01b -->
```c
486
487          folio_get(folio);
488          local_lock(&cpu_fbatches.lock);
489          fbatch = this_cpu_ptr(&cpu_fbatches.lru_add);
490          folio_batch_add_and_move(fbatch, folio, lru_add_fn);
491          local_unlock(&cpu_fbatches.lock);
492 }
```

<!-- src: P1104-02 -->
清单 11-88：`mm/swap.c`：`folio_add_lru()`

<!-- src: P1104-03 -->
这里的逻辑很直接：完成一些合理性断言后，我们增加页簇的引用计数，以免处理时页簇被释放；取得 `cpu_fbatches` 对象的局部锁（从而禁用抢占）；从 `cpu_fbatches.lru_add` 取得此 CPU 的批次；调用 `folio_batch_add_and_move()` 执行批量添加；最后释放局部锁。

<!-- src: P1104-04 -->
`folio_add_lru()` 是将页簇加入 LRU 的途径，因此位于所有可逐出的用户内存页簇分配的核心（要可逐出，页簇就必须位于 LRU 上）。

<!-- src: P1104-05 -->
所以，考察哪些代码调用此函数颇有价值：这能使我们更全面地理解 LRU 与内核其他部分的交互。下一页将考察匿名页簇和文件后备页簇对 `folio_add_lru()` 的调用。

<!-- src: P1104-06 -->
对于匿名页簇的调用，我们标明了哪些非核心子系统的调用方会调用某些函数；为简洁起见，这些函数也被省略。这里的目的是只突出核心调用方。

<!-- page: 1105 -->

<!-- src: P1105-01 -->
![PDF 物理页 1105 的原页矢量图](../images/page-1105-vector-snapshot.png)

<!-- src: P1105-02 -->
图 11-26：匿名页簇调用 `folio_add_lru()` 的路径。

<!-- src: P1105-03 -->
图例：

<!-- src: P1105-04 -->
- 表示最终触发将页簇加入 LRU 的关键函数。

<!-- src: P1105-05 -->
- 表示 `folio_add_lru()`。

<!-- src: P1105-06 -->
- 表示存在专门的文件系统调用方，有时还存在 shmem 或 secretmem 调用方；为简洁起见，此处省略它们。

<!-- page: 1106 -->

<!-- src: P1106-01 -->
![PDF 物理页 1106 的原页矢量图](../images/page-1106-vector-snapshot.png)

<!-- src: P1106-02 -->
图 11-27：文件后备页簇调用 `folio_add_lru()` 的路径。

<!-- src: P1106-03 -->
下面考察 `lru_add_fn()`：

<!-- src: P1106-04a -->
```c
192 static void lru_add_fn(struct lruvec *lruvec, struct folio *folio)
```

<!-- page: 1107 -->

<!-- src: P1107-01b -->
```c
193 {
194          int was_unevictable = folio_test_clear_unevictable(folio);
195          long nr_pages = folio_nr_pages(folio);
196
197          VM_BUG_ON_FOLIO(folio_test_lru(folio), folio);
198
199          /*
200           * Is an smp_mb__after_atomic() still required here, before
201           * folio_evictable() tests the mlocked flag, to rule out the possibility
202           * of stranding an evictable folio on an unevictable LRU? I think
203           * not, because __munlock_page() only clears the mlocked flag
204           * while the LRU lock is held.
205           *
206           * (That is not true of __page_cache_release(), and not necessarily
207           * true of release_pages(): but those only clear the mlocked flag after
208           * folio_put_testzero() has excluded any other users of the folio.)
209           */
210          if (folio_evictable(folio)) {
211                  if (was_unevictable)
212                          __count_vm_events(UNEVICTABLE_PGRESCUED, nr_pages);
213          } else {
214                  folio_clear_active(folio);
215                  folio_set_unevictable(folio);
216                  /*
217                   * folio->mlock_count = !!folio_test_mlocked(folio)?
218                   * But that leaves __mlock_page() in doubt whether another
219                   * actor has already counted the mlock or not. Err on the
220                   * safe side, underestimate, let page reclaim fix it, rather
221                   * than leaving a page on the unevictable LRU indefinitely.
222                   */
223                  folio->mlock_count = 0;
224                  if (!was_unevictable)
225                          __count_vm_events(UNEVICTABLE_PGCULLED, nr_pages);
226          }
227
228          lruvec_add_folio(lruvec, folio);
229          trace_mm_lru_insertion(folio);
230 }
```

<!-- src: P1107-02 -->
清单 11-89：`mm/swap.c`：`lru_add_fn()`

<!-- src: P1107-03 -->
其逻辑如下：

<!-- src: P1107-04 -->
1. 通过 `folio_test_clear_unevictable()` 测试并清除页簇的 `PG_unevictable` 标志。之所以这样做，是因为页簇先前可能不可逐出，现在却已变得可逐出（其 `PG_mlocked` 标志已清除，和／或所属映射的不可逐出状态已清除）。

<!-- page: 1108 -->

<!-- src: P1108-01 -->
2. 通过 `folio_test_lru()` 断言页簇尚不在 LRU 上，因为若已在 LRU 上，就出现了严重的内核缺陷。

<!-- src: P1108-02 -->
3. 通过 `folio_evictable()` 判定页簇是否可逐出；它确保页簇的映射字段未标记为不可逐出，且页簇未被标记为 `mlocked`。

<!-- src: P1108-03 -->
4. 如果页簇不可逐出，就清除活跃页簇标志、设置页簇的 `PG_unevictable` 标志、重置 `mlock_count`，并更新统计信息。

<!-- src: P1108-04 -->
5. 最后，通过 `lruvec_add_folio()` 真正把页簇加入 LRU 链表。

<!-- src: P1108-05 -->
### 11.7.6 页簇激活

<!-- src: P1108-06 -->
下面考察 `folio_activate()`：

<!-- src: P1108-07 -->
```c
369 static void folio_activate(struct folio *folio)
370 {
371          if (folio_test_lru(folio) && !folio_test_active(folio) &&
372              !folio_test_unevictable(folio)) {
373                  struct folio_batch *fbatch;
374
375                  folio_get(folio);
376                  local_lock(&cpu_fbatches.lock);
377                  fbatch = this_cpu_ptr(&cpu_fbatches.activate);
378                  folio_batch_add_and_move(fbatch, folio, folio_activate_fn);
379                  local_unlock(&cpu_fbatches.lock);
380          }
381 }
```

<!-- src: P1108-08 -->
清单 11-90：`mm/swap.c`：`folio_activate()`

<!-- src: P1108-09 -->
需要主动激活页簇，也就是将它放进其 `lruvec` 的活跃 LRU 链表时，会调用此函数。逻辑很直接：如果页簇标记为 LRU、尚未激活且可逐出，就增加其引用计数（排空时由 `folio_batch_move_lru()` 递减），并在持有局部锁时调用 `folio_batch_add_and_move()`，将页簇加入激活批次。

<!-- src: P1108-10 -->
下面考察排空批次时调用的函数 `folio_activate_fn()`：

<!-- src: P1108-11a -->
```c
344 static void folio_activate_fn(struct lruvec *lruvec, struct folio *folio)
345 {
346          if (!folio_test_active(folio) && !folio_test_unevictable(folio)) {
347                  long nr_pages = folio_nr_pages(folio);
348
349                  lruvec_del_folio(lruvec, folio);
350                  folio_set_active(folio);
351                  lruvec_add_folio(lruvec, folio);
```

<!-- page: 1109 -->

<!-- src: P1109-01b -->
```c
352                  trace_mm_lru_activate(folio);
353
354                  __count_vm_events(PGACTIVATE, nr_pages);
355                  __count_memcg_events(lruvec_memcg(lruvec), PGACTIVATE,
356                                       nr_pages);
357          }
358 }
```

<!-- src: P1109-02 -->
清单 11-91：`mm/swap.c`：`folio_activate_fn()`

<!-- src: P1109-03 -->
首先再次检查页簇是否活跃及可逐出。此函数在局部锁下运行，因而抢占已禁用，我们不应遇到这些状态在处理期间发生变化。

<!-- src: P1109-04 -->
随后只需通过 `lruvec_del_folio()` 将页簇从当前 LRU 链表移除，通过 `folio_set_active()` 设置页簇的活跃标志，再通过 `lruvec_add_folio()` 将它重新加入活跃 LRU 链表。

<!-- src: P1109-05 -->
此外，还通过 `trace_mm_lru_activate()` 在 tracefs 中记录该事件，并更新统计信息。

<!-- src: P1109-06 -->
只有 `folio_mark_accessed()` 会调用 `folio_activate()`。该函数是内核手动使页簇依次经历非活跃、非活跃／已引用、活跃／未引用状态的关键函数（见图 11-7 和清单 11-11）。

<!-- src: P1109-07 -->
### 11.7.7 页簇轮转

<!-- src: P1109-08 -->
清单 11-92 展示了 `folio_rotate_reclaimable()`。

<!-- src: P1109-09a -->
```c
276 /*
277  * Writeback is about to end against a folio which has been marked for
278  * immediate reclaim. If it still appears to be reclaimable, move it
279  * to the tail of the inactive list.
280  *
281  * folio_rotate_reclaimable() must disable IRQs, to prevent nasty races.
282  */
283 void folio_rotate_reclaimable(struct folio *folio)
284 {
285          if (!folio_test_locked(folio) && !folio_test_dirty(folio) &&
286              !folio_test_unevictable(folio) && folio_test_lru(folio)) {
287                  struct folio_batch *fbatch;
288                  unsigned long flags;
289
290                  folio_get(folio);
291                  local_lock_irqsave(&lru_rotate.lock, flags);
292                  fbatch = this_cpu_ptr(&lru_rotate.fbatch);
293                  folio_batch_add_and_move(fbatch, folio, lru_move_tail_fn);
294                  local_unlock_irqrestore(&lru_rotate.lock, flags);
295          }
296 }
```

<!-- page: 1110 -->

<!-- src: P1110-01 -->
清单 11-92：`mm/swap.c`：`folio_rotate_reclaimable()`

<!-- src: P1110-02 -->
当回写即将结束，即脏页簇（其数据相对于磁盘上的后备文件已发生变化）的数据已写回时，`folio_end_writeback()` 会调用此函数，但前提是该页簇还设置了回收标志，也就是当前正在接受回收、即将被逐出：

<!-- src: P1110-03 -->
```c
1599 void folio_end_writeback(struct folio *folio)
1600 {
1601          /*
1602           * folio_test_clear_reclaim() could be used here but it is an
1603           * atomic operation and overkill in this particular case. Failing
1604           * to shuffle a folio marked for immediate reclaim is too mild
1605           * a gain to justify taking an atomic operation penalty at the
1606           * end of every folio writeback.
1607           */
1608          if (folio_test_reclaim(folio)) {
1609                  folio_clear_reclaim(folio);
1610                  folio_rotate_reclaimable(folio);
1611          }
...
1627 }
```

<!-- src: P1110-04 -->
清单 11-93：`mm/filemap.c`：`folio_end_writeback()` 摘录。

<!-- src: P1110-05 -->
由于回收可能被回写阻塞，页簇此时未必位于非活跃链表尾部（即易被回收的位置）。因此，此函数确保回写完成后，页簇立即可供回收。

<!-- src: P1110-06 -->
请注意，`folio_rotate_reclaimable()` 断言页簇必须已解锁、干净（即无需进一步回写）、可逐出，且当前位于 LRU 上。调用 `folio_batch_add_and_move()` 时，抢占与中断均已禁用，以避免不利的竞争条件。

<!-- src: P1110-07 -->
它照例增加页簇的引用计数（排空时由 `folio_batch_move_lru()` 递减），并在持有局部锁时调用 `folio_batch_add_and_move()`，将页簇加入激活批次。

<!-- src: P1110-08 -->
下面考察 `lru_move_tail_fn()`：

<!-- src: P1110-09a -->
```c
266 static void lru_move_tail_fn(struct lruvec *lruvec, struct folio *folio)
267 {
268          if (!folio_test_unevictable(folio)) {
269                  lruvec_del_folio(lruvec, folio);
270                  folio_clear_active(folio);
271                  lruvec_add_folio_tail(lruvec, folio);
272                  __count_vm_events(PGROTATED, folio_nr_pages(folio));
273          }
```

<!-- page: 1111 -->

<!-- src: P1111-01b -->
```c
274 }
```

<!-- src: P1111-02 -->
清单 11-94：`mm/swap.c`：`lru_move_tail_fn()`

<!-- src: P1111-03 -->
再次检查页簇是否不可逐出，以确保它此后没有变为不可逐出；随后将页簇从当前 LRU 移除，使其降为非活跃，并如清单 11-14 所示，将它加入非活跃 LRU 链表尾部。

<!-- src: P1111-04 -->
### 11.7.8 页簇降为非活跃

<!-- src: P1111-05 -->
下面考察 `deactivate_page()`：

<!-- src: P1111-06 -->
```c
679 /*
680  * deactivate_page - deactivate a page
681  * @page: page to deactivate
682  *
683  * deactivate_page() moves @page to the inactive list if @page was on the active
684  * list and was not an unevictable page. This is done to accelerate the reclaim
685  * of @page.
686  */
687 void deactivate_page(struct page *page)
688 {
689          struct folio *folio = page_folio(page);
690
691          if (folio_test_lru(folio) && folio_test_active(folio) &&
692              !folio_test_unevictable(folio)) {
693                  struct folio_batch *fbatch;
694
695                  folio_get(folio);
696                  local_lock(&cpu_fbatches.lock);
697                  fbatch = this_cpu_ptr(&cpu_fbatches.lru_deactivate);
698                  folio_batch_add_and_move(fbatch, folio, lru_deactivate_fn);
699                  local_unlock(&cpu_fbatches.lock);
700          }
701 }
```

<!-- src: P1111-07 -->
清单 11-95：`mm/swap.c`：`deactivate_page()`

<!-- src: P1111-08 -->
此函数确认页簇位于 LRU、处于活跃状态且可逐出，然后照常增加引用计数、取得局部锁（此处仅禁用抢占），再调用 `folio_batch_add_and_move()` 填充批次（并通过 `lru_deactivate_fn()` 排空）。

<!-- src: P1111-09 -->
下面考察 `lru_deactivate_fn()`：

<!-- src: P1111-10a -->
```c
576 static void lru_deactivate_fn(struct lruvec *lruvec, struct folio *folio)
577 {
578          if (folio_test_active(folio) && !folio_test_unevictable(folio)) {
```

<!-- page: 1112 -->

<!-- src: P1112-01b -->
```c
579                  long nr_pages = folio_nr_pages(folio);
580
581                  lruvec_del_folio(lruvec, folio);
582                  folio_clear_active(folio);
583                  folio_clear_referenced(folio);
584                  lruvec_add_folio(lruvec, folio);
585
586                  __count_vm_events(PGDEACTIVATE, nr_pages);
587                  __count_memcg_events(lruvec_memcg(lruvec), PGDEACTIVATE,
588                                       nr_pages);
589          }
590 }
```

<!-- src: P1112-02 -->
清单 11-96：`mm/swap.c`：`lru_deactivate_fn()`

<!-- src: P1112-03 -->
该函数确认页簇仍处于活跃状态且可逐出。随后，清除它在 LRU 上的活跃和已引用标志，再将它加入非活跃链表。

<!-- src: P1112-04 -->
DAMON 监测工具通过 `damon_pa_deactivate_pages()` 使用它（此机制见后面的章节）；使用 `MADV_COLD` 或 `MADV_PAGEOUT` 选项时，`madvise()` 函数中的 `madvise_cold_or_pageout_pte_range()` 也会调用它。

<!-- src: P1112-05 -->
### 11.7.9 文件页簇降为非活跃

<!-- src: P1112-06 -->
下面考察 `deactivate_file_folio()`：

<!-- src: P1112-07a -->
```c
654 /**
655  * deactivate_file_folio() - Deactivate a file folio.
656  * @folio: Folio to deactivate.
657  *
658  * This function hints to the VM that @folio is a good reclaim candidate,
659  * for example if its invalidation fails due to the folio being dirty
660  * or under writeback.
661  *
662  * Context: Caller holds a reference on the folio.
663  */
664 void deactivate_file_folio(struct folio *folio)
665 {
666          struct folio_batch *fbatch;
667
668          /* Deactivating an unevictable folio will not accelerate reclaim */
669          if (folio_test_unevictable(folio))
670                  return;
671
672          folio_get(folio);
673          local_lock(&cpu_fbatches.lock);
674          fbatch = this_cpu_ptr(&cpu_fbatches.lru_deactivate_file);
```

<!-- page: 1113 -->

<!-- src: P1113-01b -->
```c
675          folio_batch_add_and_move(fbatch, folio, lru_deactivate_file_fn);
676          local_unlock(&cpu_fbatches.lock);
677 }
```

<!-- src: P1113-02 -->
清单 11-97：`mm/swap.c`：`deactivate_file_folio()`

<!-- src: P1113-03 -->
请注意，与其他 LRU 操作不同，这里除了确认页簇可逐出外，不对其状态做其他断言；我们只是通过局部锁禁用抢占，并照常调用 `folio_batch_add_and_move()`。

<!-- src: P1113-04 -->
下面考察 `lru_deactivate_file_fn()`：

<!-- src: P1113-05a -->
```c
514 /*
515  * If the folio cannot be invalidated, it is moved to the
516  * inactive list to speed up its reclaim. It is moved to the
517  * head of the list, rather than the tail, to give the flusher
518  * threads some time to write it out, as this is much more
519  * effective than the single-page writeout from reclaim.
520  *
521  * If the folio isn't mapped and dirty/writeback, the folio
522  * could be reclaimed asap using the reclaim flag.
523  *
524  * 1. active, mapped folio -> none
525  * 2. active, dirty/writeback folio -> inactive, head, reclaim
526  * 3. inactive, mapped folio -> none
527  * 4. inactive, dirty/writeback folio -> inactive, head, reclaim
528  * 5. inactive, clean -> inactive, tail
529  * 6. Others -> none
530  *
531  * In 4, it moves to the head of the inactive list so the folio is
532  * written out by flusher threads as this is much more efficient
533  * than the single-page writeout from reclaim.
534  */
535 static void lru_deactivate_file_fn(struct lruvec *lruvec, struct folio *folio)
536 {
537          bool active = folio_test_active(folio);
538          long nr_pages = folio_nr_pages(folio);
539
540          if (folio_test_unevictable(folio))
541                  return;
542
543          /* Some processes are using the folio */
544          if (folio_mapped(folio))
545                  return;
546
547          lruvec_del_folio(lruvec, folio);
548          folio_clear_active(folio);
549          folio_clear_referenced(folio);
550
```

<!-- page: 1114 -->

<!-- src: P1114-01b -->
```c
551          if (folio_test_writeback(folio) || folio_test_dirty(folio)) {
552                  /*
553                   * Setting the reclaim flag could race with
554                   * folio_end_writeback() and confuse readahead. But the
555                   * race window is _really_ small and it's not a critical
556                   * problem.
557                   */
558                  lruvec_add_folio(lruvec, folio);
559                  folio_set_reclaim(folio);
560          } else {
561                  /*
562                   * The folio's writeback ended while it was in the batch.
563                   * We move that folio to the tail of the inactive list.
564                   */
565                  lruvec_add_folio_tail(lruvec, folio);
566                  __count_vm_events(PGROTATED, nr_pages);
567          }
568
569          if (active) {
570                  __count_vm_events(PGDEACTIVATE, nr_pages);
571                  __count_memcg_events(lruvec_memcg(lruvec), PGDEACTIVATE,
572                                       nr_pages);
573          }
574 }
```

<!-- src: P1114-02 -->
清单 11-98：`mm/swap.c`：`lru_deactivate_file_fn()`

<!-- src: P1114-03 -->
此函数内容相当丰富，因为文件后备页簇还须考虑文件系统操作相关的逻辑。首先确保页簇既非不可逐出（通过 `folio_test_unevictable()`），也未被映射（通过实用的 `folio_mapped()` 判断页簇是否映射到用户空间）。我们既不能碰不可逐出的页簇，也不应尝试将当前映射到用户空间的页簇降为非活跃。

<!-- src: P1114-04 -->
随后从页簇批次的 LRU 链表移除页簇，清除活跃和已引用标志。如果页簇正在回写（即它已变脏，且正在写回磁盘），或仍为脏页簇（即存在尚未写回磁盘的更改），就通过 `folio_set_reclaim()` 标记待回收；若两者均非如此，则立即放到非活跃 LRU 链表尾部，表明它会在下一轮被回收。

<!-- src: P1114-05 -->
调用 `deactivate_file_folio()` 的唯一函数是 `invalidate_mapping_pagevec()`；当 inode 需要使其全部映射失效（包括页簇批次上的映射）时，会调用它。

<!-- src: P1114-06 -->
### 11.7.10 页簇惰性释放

<!-- src: P1114-07 -->
下面考察 `mark_page_lazyfree()`：

<!-- src: P1114-08a -->
```c
703 /**
```

<!-- page: 1115 -->

<!-- src: P1115-01b -->
```c
704  * mark_page_lazyfree - make an anon page lazyfree
705  * @page: page to deactivate
706  *
707  * mark_page_lazyfree() moves @page to the inactive file list.
708  * This is done to accelerate the reclaim of @page.
709  */
710 void mark_page_lazyfree(struct page *page)
711 {
712          struct folio *folio = page_folio(page);
713
714          if (folio_test_lru(folio) && folio_test_anon(folio) &&
715              folio_test_swapbacked(folio) && !folio_test_swapcache(folio) &&
716              !folio_test_unevictable(folio)) {
717                  struct folio_batch *fbatch;
718
719                  folio_get(folio);
720                  local_lock(&cpu_fbatches.lock);
721                  fbatch = this_cpu_ptr(&cpu_fbatches.lru_lazyfree);
722                  folio_batch_add_and_move(fbatch, folio, lru_lazyfree_fn);
723                  local_unlock(&cpu_fbatches.lock);
724          }
725 }
```

<!-- src: P1115-02 -->
清单 11-99：`mm/swap.c`：`mark_page_lazyfree()`

<!-- src: P1115-03 -->
该函数执行多项检查：确保目标页簇位于 LRU、为匿名页簇、有交换空间作为后备（除惰性释放时外，匿名页簇总是有交换空间作为后备）、不在交换缓存中（交换缓存详见交换空间一章），且可逐出。随后照例增加页簇引用计数，并通过局部锁禁用抢占。

<!-- src: P1115-04 -->
顾名思义，该函数用于惰性释放页簇。`madvise()` 系统调用通过 `madvise_dontneed_free()`，进而通过 `madvise_free_single_vma()` 和 `madvise_free_pte_range()` 使用它，此时内存被标记为 `MADV_DONTNEED`（通过 `walk_page_range()` 使用 `madvise_free_walk_ops` 回调）。`madvise_free_huge_pmd()` 也在巨页情况下使用它。

<!-- src: P1115-05 -->
下面考察 `lru_lazyfree_fn()`：

<!-- src: P1115-06a -->
```c
592 static void lru_lazyfree_fn(struct lruvec *lruvec, struct folio *folio)
593 {
594          if (folio_test_anon(folio) && folio_test_swapbacked(folio) &&
595              !folio_test_swapcache(folio) && !folio_test_unevictable(folio)) {
596                  long nr_pages = folio_nr_pages(folio);
597
598                  lruvec_del_folio(lruvec, folio);
599                  folio_clear_active(folio);
600                  folio_clear_referenced(folio);
601                  /*
```

<!-- page: 1116 -->

<!-- src: P1116-01b -->
```c
602                   * Lazyfree folios are clean anonymous folios. They have
603                   * the swapbacked flag cleared, to distinguish them from normal
604                   * anonymous folios
605                   */
606                  folio_clear_swapbacked(folio);
607                  lruvec_add_folio(lruvec, folio);
608
609                  __count_vm_events(PGLAZYFREE, nr_pages);
610                  __count_memcg_events(lruvec_memcg(lruvec), PGLAZYFREE,
611                                       nr_pages);
612          }
613 }
```

<!-- src: P1116-02 -->
清单 11-100：`mm/swap.c`：`lru_lazyfree_fn()`

<!-- src: P1116-03 -->
它在持有 `lruvec` 锁时再次确认页簇为匿名页簇、有交换空间作为后备、不在交换缓存中且可逐出。

<!-- src: P1116-04 -->
随后从当前 LRU 链表移除页簇，使其降为非活跃、清除已引用状态，并特别清除有交换空间作为后备的状态，再将它重新加入 LRU 链表。此时它将进入非活跃文件 LRU 链表，因为通过 `lruvec_add_folio()` 加入时，`folio_lru_list()` 会将其识别为此类页簇。

<!-- src: P1116-05 -->
在 `shrink_page_list()` 的回收过程中，会明确检查可惰性释放页簇（见清单 11-63）。

<!-- src: P1116-06 -->
### 11.7.11 `mlock` 页簇批次

<!-- src: P1116-07 -->
`mlock()` 逻辑维护一个单独的页簇批次，用于将页簇移到不可逐出 LRU 链表（实际上不存在这样的 LRU 链表，但这些页簇无论如何都会被标记为不可逐出，并从所有 LRU 链表移除）。

<!-- src: P1116-08 -->
请注意，这段逻辑使用了页簇批次的旧名称——页向量或 `pagevec`。两者完全等价，所以凡是看到 `pagevec`，都可以代入“页簇批次”。

<!-- src: P1116-09 -->
`__mlock_page()`、`__mlock_new_page()` 和 `__munlock_page()` 都通过 `add_page_to_lru_list()` 与 `del_page_from_lru_list()` 直接操作 LRU 链表（这两个函数最终分别调用 `lruvec_add_folio()` 和 `lruvec_del_folio()`）。

<!-- src: P1116-10 -->
这些函数执行实际的 `lruvec` 操作，并在页簇批次排空时调用：排空既可能因批次已满，也可能由直接触发：

<!-- src: P1116-11a -->
```c
61  static struct lruvec *__mlock_page(struct page *page, struct lruvec *lruvec)
62  {
63          /* There is nothing more we can do while it's off LRU */
64          if (!TestClearPageLRU(page))
65                  return lruvec;
66
67          lruvec = folio_lruvec_relock_irq(page_folio(page), lruvec);
```

<!-- page: 1117 -->

<!-- src: P1117-01b -->
```c
68
69          if (unlikely(page_evictable(page))) {
70                  /*
71                   * This is a little surprising, but quite possible:
72                   * PageMlocked must have got cleared already by another CPU.
73                   * Could this page be on the Unevictable LRU? I'm not sure,
74                   * but move it now if so.
75                   */
76                  if (PageUnevictable(page)) {
77                          del_page_from_lru_list(page, lruvec);
78                          ClearPageUnevictable(page);
79                          add_page_to_lru_list(page, lruvec);
80                          __count_vm_events(UNEVICTABLE_PGRESCUED,
81                                            thp_nr_pages(page));
82                  }
83                  goto out;
84          }
85
86          if (PageUnevictable(page)) {
87                  if (PageMlocked(page))
88                          page->mlock_count++;
89                  goto out;
90          }
91
92          del_page_from_lru_list(page, lruvec);
93          ClearPageActive(page);
94          SetPageUnevictable(page);
95          page->mlock_count = !!PageMlocked(page);
96          add_page_to_lru_list(page, lruvec);
97          __count_vm_events(UNEVICTABLE_PGCULLED, thp_nr_pages(page));
98  out:
99          SetPageLRU(page);
100          return lruvec;
101 }
```

<!-- src: P1117-02 -->
清单 11-101：`mm/mlock.c`：`__mlock_page()`

<!-- src: P1117-03 -->
其逻辑如下：

<!-- src: P1117-04 -->
1. 确认页簇位于 LRU，并以原子方式将其标记为非 LRU；如果此前已经是非 LRU，就中止。

<!-- src: P1117-05 -->
2. 如果尚未取得页簇的 `lruvec`，就通过 `folio_lruvec_relock_irq()` 取得它；若还未加锁，也在此加锁。

<!-- src: P1117-06 -->
3. 通过 `page_evictable()` 检查页是否可逐出；此函数同时检查 `PG_mlocked` 页簇锁标志和页簇映射字段中的不可逐出标志（详见 `mlock()` 一节）。此时页簇至少应已标记为 `mlocked`，因此通常不预期检查为真；若为真，就提前退出。

<!-- page: 1118 -->

<!-- src: P1118-01 -->
   a. 这里还处理一个边缘情况：如果另一个处理器核心与此操作竞争，清除了 `PG_mlocked` 标志，我们就清除页簇的不可逐出标志，借此“救回”它（记住，`lruvec_add_folio()` 用 `folio_lru_list()` 决定将页簇放在哪条 LRU 链表上；若设置不可逐出页簇标志，就不会放到活跃／非活跃 LRU 链表上，清除该标志则会放入）。

<!-- src: P1118-02 -->
4. 如果页已标记为不可逐出且已被 `mlock` 锁定，就递增页簇的 `mlock_count` 字段，并提前退出。

<!-- src: P1118-03 -->
5. 在正常情况下，从当前 LRU 链表取出页簇，清除其活跃标志并标记为不可逐出，根据页簇标志当前是否设置来设定 `mlock_count`，再调用 `add_page_to_lru_list()`，它只会更新统计信息。

<!-- src: P1118-04 -->
6. 最后，设置页簇的 LRU 标志，表示页簇现位于虚拟的不可逐出 LRU 链表。

<!-- src: P1118-05 -->
`__mlock_new_page()` 用于新分配的页簇，因此简单得多：

<!-- src: P1118-06 -->
```c
103 static struct lruvec *__mlock_new_page(struct page *page, struct lruvec *lruvec)
104 {
105          VM_BUG_ON_PAGE(PageLRU(page), page);
106
107          lruvec = folio_lruvec_relock_irq(page_folio(page), lruvec);
108
109          /* As above, this is a little surprising, but possible */
110          if (unlikely(page_evictable(page)))
111                  goto out;
112
113          SetPageUnevictable(page);
114          page->mlock_count = !!PageMlocked(page);
115          __count_vm_events(UNEVICTABLE_PGCULLED, thp_nr_pages(page));
116 out:
117          add_page_to_lru_list(page, lruvec);
118          SetPageLRU(page);
119          return lruvec;
120 }
```

<!-- src: P1118-07 -->
清单 11-102：`mm/mlock.c`：`__mlock_new_page()`

<!-- src: P1118-08 -->
最后，`__munlock_page()` 以相反方向执行与 `__mlock_page()` 相同的操作。

<!-- src: P1118-09 -->
上述函数都与专用于 `mlock()` 操作的 `mlock_pvec` 页簇批次交互。中心排空函数 `mlock_pagevec()` 会调用相应的排空函数：

<!-- src: P1118-10a -->
```c
179 /*
180  * mlock_pagevec() is derived from pagevec_lru_move_fn():
```

<!-- page: 1119 -->

<!-- src: P1119-01b -->
```c
181  * perhaps that can make use of such page pointer flags in future,
182  * but for now just keep it for mlock. We could use three separate
183  * pagevecs instead, but one feels better (munlocking a full pagevec
184  * does not need to drain mlocking pagevecs first).
185  */
186 static void mlock_pagevec(struct pagevec *pvec)
187 {
188          struct lruvec *lruvec = NULL;
189          unsigned long mlock;
190          struct page *page;
191          int i;
192
193          for (i = 0; i < pagevec_count(pvec); i++) {
194                  page = pvec->pages[i];
195                  mlock = (unsigned long)page & (LRU_PAGE | NEW_PAGE);
196                  page = (struct page *)((unsigned long)page - mlock);
197                  pvec->pages[i] = page;
198
199                  if (mlock & LRU_PAGE)
200                          lruvec = __mlock_page(page, lruvec);
201                  else if (mlock & NEW_PAGE)
202                          lruvec = __mlock_new_page(page, lruvec);
203                  else
204                          lruvec = __munlock_page(page, lruvec);
205          }
206
207          if (lruvec)
208                  unlock_page_lruvec_irq(lruvec);
209          release_pages(pvec->pages, pvec->nr);
210          pagevec_reinit(pvec);
211 }
```

<!-- src: P1119-02 -->
清单 11-103：`mm/mlock.c`：`mlock_pagevec()`

<!-- src: P1119-03 -->
页簇批次中每个页簇指针的低两位，用于表示该页簇要调用 `__mlock_page()`（设置 `LRU_PAGE`）、`__mlock_new_page()`（设置 `NEW_PAGE`），还是 `__munlock_page()`（两个低位标志均未设置）。

<!-- src: P1119-04 -->
该函数按需调用各个排空函数，通过 `unlock_page_lruvec_irq()` 释放持有的 `lruvec` 锁，通过 `release_pages()` 递减页簇引用计数，再通过 `pagevec_reinit()` 清空批次，以便重新使用。

<!-- src: P1119-05 -->
页簇批次已满时，最终调用 `mlock_pagevec()` 的函数如下：

<!-- src: P1119-06a -->
```c
239 /**
240  * mlock_folio - mlock a folio already on (or temporarily off) LRU
241  * @folio: folio to be mlocked.
242  */
```

<!-- page: 1120 -->

<!-- src: P1120-01b -->
```c
243 void mlock_folio(struct folio *folio)
244 {
245          struct pagevec *pvec;
246
247          local_lock(&mlock_pvec.lock);
248          pvec = this_cpu_ptr(&mlock_pvec.vec);
249
250          if (!folio_test_set_mlocked(folio)) {
251                  int nr_pages = folio_nr_pages(folio);
252
253                  zone_stat_mod_folio(folio, NR_MLOCK, nr_pages);
254                  __count_vm_events(UNEVICTABLE_PGMLOCKED, nr_pages);
255          }
256
257          folio_get(folio);
258          if (!pagevec_add(pvec, mlock_lru(&folio->page)) ||
259              folio_test_large(folio) || lru_cache_disabled())
260                  mlock_pagevec(pvec);
261          local_unlock(&mlock_pvec.lock);
262 }
```

<!-- src: P1120-02 -->
清单 11-104：`mm/mlock.c`：`mlock_folio()`

<!-- src: P1120-03 -->
```c
264 /**
265  * mlock_new_page - mlock a newly allocated page not yet on LRU
266  * @page: page to be mlocked, either a normal page or a THP head.
267  */
268 void mlock_new_page(struct page *page)
269 {
270          struct pagevec *pvec;
271          int nr_pages = thp_nr_pages(page);
272
273          local_lock(&mlock_pvec.lock);
274          pvec = this_cpu_ptr(&mlock_pvec.vec);
275          SetPageMlocked(page);
276          mod_zone_page_state(page_zone(page), NR_MLOCK, nr_pages);
277          __count_vm_events(UNEVICTABLE_PGMLOCKED, nr_pages);
278
279          get_page(page);
280          if (!pagevec_add(pvec, mlock_new(page)) ||
281              PageHead(page) || lru_cache_disabled())
282                  mlock_pagevec(pvec);
283          local_unlock(&mlock_pvec.lock);
284 }
```

<!-- src: P1120-04 -->
清单 11-105：`mm/mlock.c`：`mlock_new_page()`

<!-- src: P1120-05a -->
```c
286 /**
```

<!-- page: 1121 -->

<!-- src: P1121-01b -->
```c
287  * munlock_page - munlock a page
288  * @page: page to be munlocked, either a normal page or a THP head.
289  */
290 void munlock_page(struct page *page)
291 {
292          struct pagevec *pvec;
293
294          local_lock(&mlock_pvec.lock);
295          pvec = this_cpu_ptr(&mlock_pvec.vec);
296          /*
297           * TestClearPageMlocked(page) must be left to __munlock_page(),
298           * which will check whether the page is multiply mlocked.
299           */
300
301          get_page(page);
302          if (!pagevec_add(pvec, page) ||
303              PageHead(page) || lru_cache_disabled())
304                  mlock_pagevec(pvec);
305          local_unlock(&mlock_pvec.lock);
306 }
```

<!-- src: P1121-02 -->
清单 11-106：`mm/mlock.c`：`munlock_page()`

<!-- src: P1121-03 -->
这些函数执行相似操作：取得页簇批次的局部锁以禁用抢占；设置或清除页簇的 `PG_mlocked` 标志；更新统计信息；通过 `folio_get()` 或等价的旧函数 `get_page()` 增加页簇引用计数；再尝试通过 `pagevec_add()`（与 `folio_batch_add()` 完全等价）将页簇加入每 CPU 的 `lruvec`。若页簇是复合页（通过 `folio_test_large()` 检查），或 LRU 缓存被完全禁用（下文将讨论），则不按批次处理。最后释放局部锁。

<!-- src: P1121-04 -->
这里的一点差异是设置标志，指示页簇批次中的每个页簇应接受哪种操作：`mlock_lru()` 指定 `LRU_PAGE`，`mlock_new()` 指定 `LRU_NEW`。

<!-- src: P1121-05 -->
### 11.7.12 页簇批次排空

<!-- src: P1121-06 -->
当页簇批次被“排空”时，会调用其排空回调函数，并执行这些页簇原先被批量收集所要执行的操作。

<!-- src: P1121-07 -->
批次已满时，可以通过 `folio_batch_add_and_move()` 单独排空：它以适当的回调调用 `folio_batch_move_lru()`；在某些情况下进行每 CPU 全局排空时，也会排空。

<!-- src: P1121-08 -->
执行每 CPU 全局排空的关键函数是 `lru_add_drain_cpu()`（它假定抢占已经禁用，通常是通过取得局部锁）：

<!-- src: P1121-09a -->
```c
615 /*
616  * Drain pages out of the cpu's folio_batch.
```

<!-- page: 1122 -->

<!-- src: P1122-01b -->
```c
617  * Either "cpu" is the current CPU, and preemption has already been
618  * disabled; or "cpu" is being hot-unplugged, and is already dead.
619  */
620 void lru_add_drain_cpu(int cpu)
621 {
622          struct cpu_fbatches *fbatches = &per_cpu(cpu_fbatches, cpu);
623          struct folio_batch *fbatch = &fbatches->lru_add;
624
625          if (folio_batch_count(fbatch))
626                  folio_batch_move_lru(fbatch, lru_add_fn);
627
628          fbatch = &per_cpu(lru_rotate.fbatch, cpu);
629          /* Disabling interrupts below acts as a compiler barrier. */
630          if (data_race(folio_batch_count(fbatch))) {
631                  unsigned long flags;
632
633                  /* No harm done if a racing interrupt already did this */
634                  local_lock_irqsave(&lru_rotate.lock, flags);
635                  folio_batch_move_lru(fbatch, lru_move_tail_fn);
636                  local_unlock_irqrestore(&lru_rotate.lock, flags);
637          }
638
639          fbatch = &fbatches->lru_deactivate_file;
640          if (folio_batch_count(fbatch))
641                  folio_batch_move_lru(fbatch, lru_deactivate_file_fn);
642
643          fbatch = &fbatches->lru_deactivate;
644          if (folio_batch_count(fbatch))
645                  folio_batch_move_lru(fbatch, lru_deactivate_fn);
646
647          fbatch = &fbatches->lru_lazyfree;
648          if (folio_batch_count(fbatch))
649                  folio_batch_move_lru(fbatch, lru_lazyfree_fn);
650
651          folio_activate_drain(cpu);
652 }
```

<!-- src: P1122-02 -->
清单 11-107：`mm/swap.c`：`lru_add_drain_cpu()`

<!-- src: P1122-03 -->
请注意，`data_race()` 用于表示这里预期存在且可以容忍数据竞争，并明确禁用 KCSAN 对此处的检查（该主题超出了本节范围）。

<!-- src: P1122-04 -->
它依次针对以下每种回调调用 `folio_batch_move_lru()`：

<!-- src: P1122-05 -->
- 通过 `lru_add_fn()` 添加页簇。

<!-- src: P1122-06 -->
- 通过 `lru_move_tail_fn()` 轮转可回收页簇。

<!-- src: P1122-07 -->
- 通过 `lru_deactivate_file_fn()` 将文件页簇降为非活跃。

<!-- src: P1122-08 -->
- 通过 `lru_deactivate_fn()` 将页簇降为非活跃。

<!-- page: 1123 -->

<!-- src: P1123-01 -->
- 通过 `lru_lazyfree_fn()` 惰性释放页簇。

<!-- src: P1123-02 -->
- 通过 `folio_activate_drain()` 和 `folio_activate_fn()` 激活页簇。

<!-- src: P1123-03 -->
`mlock()` 页簇由 `mlock_page_drain_local()` 和 `mlock_page_drain_remote()` 单独排空。这两个函数的作用相似，只是在本地情况下明确获取 `mlock_pvec` 局部锁，而远程情况下明确检查 CPU 是否已离线，因此不需要锁：

<!-- src: P1123-04 -->
```c
213 void mlock_page_drain_local(void)
214 {
215          struct pagevec *pvec;
216
217          local_lock(&mlock_pvec.lock);
218          pvec = this_cpu_ptr(&mlock_pvec.vec);
219          if (pagevec_count(pvec))
220                  mlock_pagevec(pvec);
221          local_unlock(&mlock_pvec.lock);
222 }
```

<!-- src: P1123-05 -->
清单 11-108：`mm/mlock.c`：`mlock_page_drain_local()`

<!-- src: P1123-06 -->
```c
224 void mlock_page_drain_remote(int cpu)
225 {
226          struct pagevec *pvec;
227
228          WARN_ON_ONCE(cpu_online(cpu));
229          pvec = &per_cpu(mlock_pvec.vec, cpu);
230          if (pagevec_count(pvec))
231                  mlock_pagevec(pvec);
232 }
```

<!-- src: P1123-07 -->
清单 11-109：`mm/mlock.c`：`mlock_page_drain_remote()`

<!-- src: P1123-08 -->
两者都调用第 11.7.11 节介绍的 `mlock_pagevec()`。核心页簇与 `mlock` 批次的排空函数会从多个调用位置执行：

<!-- src: P1123-09 -->
```c
727 void lru_add_drain(void)
728 {
729          local_lock(&cpu_fbatches.lock);
730          lru_add_drain_cpu(smp_processor_id());
731          local_unlock(&cpu_fbatches.lock);
732          mlock_page_drain_local();
733 }
```

<!-- src: P1123-10 -->
清单 11-110：`mm/swap.c`：`lru_add_drain()`

<!-- src: P1123-11 -->
这是关键的排空函数。它在调用 `lru_add_drain_cpu()` 之前取得局部锁，随后调用 `mlock_page_drain_local()` 处理 `mlock` 页簇。

<!-- page: 1124 -->

<!-- src: P1124-01 -->
`lru_add_and_bh_lrus_drain()` 执行相同操作，只是还通过 `invalidate_bh_lrus_cpu()` 使缓冲区头 LRU 链表失效。这超出了本节范围：

<!-- src: P1124-02 -->
```c
735 /*
736  * It's called from per-cpu workqueue context in SMP case so
737  * lru_add_drain_cpu and invalidate_bh_lrus_cpu should run on
738  * the same cpu. It shouldn't be a problem in !SMP case since
739  * the core is only one and the locks will disable preemption.
740  */
741 static void lru_add_and_bh_lrus_drain(void)
742 {
743          local_lock(&cpu_fbatches.lock);
744          lru_add_drain_cpu(smp_processor_id());
745          local_unlock(&cpu_fbatches.lock);
746          invalidate_bh_lrus_cpu();
747          mlock_page_drain_local();
748 }
```

<!-- src: P1124-03 -->
清单 11-111：`mm/swap.c`：`lru_add_and_bh_lrus_drain()`

<!-- src: P1124-04 -->
此函数由 `lru_add_drain_per_cpu()` 调用，后者又由 `__lru_add_drain_all()` 调用（下文详述）。

<!-- src: P1124-05 -->
最后是 `lru_add_drain_cpu_zone()`；内存紧缩在 `compact_zone()` 中调用它（详见介绍内存紧缩的章节）：

<!-- src: P1124-06 -->
```c
750 void lru_add_drain_cpu_zone(struct zone *zone)
751 {
752          local_lock(&cpu_fbatches.lock);
753          lru_add_drain_cpu(smp_processor_id());
754          drain_local_pages(zone);
755          local_unlock(&cpu_fbatches.lock);
756          mlock_page_drain_local();
757 }
```

<!-- src: P1124-07 -->
清单 11-112：`mm/swap.c`：`lru_add_drain_cpu_zone()`

<!-- src: P1124-08 -->
这里的关键差异在于调用 `drain_local_pages()`，将所有每 CPU 页（Per-CPU-Pages，PCP）排入空闲链表。

<!-- src: P1124-09 -->
到目前为止，我们讨论的是排空指定 CPU 上的页簇，尚未讨论排空所有 CPU。后者由 `lru_add_drain_all()` 处理，它又调用 `__lru_add_drain_all()`。

<!-- src: P1124-10 -->
下面考察此函数；为清晰起见，省略审慎的同步机制：

<!-- src: P1124-11a -->
```c
783 /*
784  * Doesn't need any cpu hotplug locking because we do rely on per-cpu
785  * kworkers being shut down before our page_alloc_cpu_dead callback is
786  * executed on the offlined cpu.
787  * Calling this function with cpu hotplug locks held can actually lead
```

<!-- page: 1125 -->

<!-- src: P1125-01b -->
```c
788  * to obscure indirect dependencies via WQ context.
789  */
790 static inline void __lru_add_drain_all(bool force_all_cpus)
791 {
...
863          cpumask_clear(&has_work);
864          for_each_online_cpu(cpu) {
865                  struct work_struct *work = &per_cpu(lru_add_drain_work, cpu);
866
867                  if (cpu_needs_drain(cpu)) {
868                          INIT_WORK(work, lru_add_drain_per_cpu);
869                          queue_work_on(cpu, mm_percpu_wq, work);
870                          __cpumask_set_cpu(cpu, &has_work);
871                  }
872          }
873
874          for_each_cpu(cpu, &has_work)
875                  flush_work(&per_cpu(lru_add_drain_work, cpu));
...
879 }
```

<!-- src: P1125-02 -->
清单 11-113：`mm/swap.c`：`__lru_add_drain_all()`

<!-- src: P1125-03 -->
此函数使用 `lru_add_drain_work` 工作队列异步执行工作*。这些工作又各自调用 `lru_add_drain_per_cpu()`，后者只调用前面介绍的 `lru_add_and_bh_lrus_drain()`。

<!-- src: P1125-04 -->
该函数通过 `cpu_needs_drain()` 判断是否需要排空：

<!-- src: P1125-05 -->
```c
768 static bool cpu_needs_drain(unsigned int cpu)
769 {
770          struct cpu_fbatches *fbatches = &per_cpu(cpu_fbatches, cpu);
771
772          /* Check these in order of likelihood that they're not zero */
773          return folio_batch_count(&fbatches->lru_add) ||
774                  data_race(folio_batch_count(&per_cpu(lru_rotate.fbatch, cpu))) ||
775                  folio_batch_count(&fbatches->lru_deactivate_file) ||
776                  folio_batch_count(&fbatches->lru_deactivate) ||
777                  folio_batch_count(&fbatches->lru_lazyfree) ||
778                  folio_batch_count(&fbatches->activate) ||
779                  need_mlock_page_drain(cpu) ||
780                  has_bh_in_lru(cpu, NULL);
781 }
```

<!-- src: P1125-06 -->
清单 11-114：`mm/swap.c`：`cpu_needs_drain()`

<!-- src: P1125-07 -->
* 工作队列超出了本书范围，但它是内核中有大量文档介绍的一部分。

<!-- page: 1126 -->

<!-- src: P1126-01 -->
此函数检查各批次是否有可冲入 LRU 的页簇，同时通过 `need_mlock_page_drain()` 检查 `mlock` 页簇的等价情况，通过 `has_bh_in_lru()` 检查缓冲区头的等价情况。

<!-- src: P1126-02 -->
`__lru_add_drain_all()` 从多个位置调用，通常经由 `lru_add_drain_all()`，但 `lru_cache_disable()` 会直接调用它。

<!-- src: P1126-03 -->
后者用于完全禁用页簇批量处理，并以原子方式递增 `lru_disable_count`。`lru_cache_disabled()` 使用此值判定页簇批次是否启用；当其表明已禁用时，`folio_batch_add_and_move()` 就立即调用 `folio_batch_move_lru()`，实际上变为直接传递。

<!-- src: P1126-04 -->
`lru_cache_disable()` 与 `lru_cache_enable()` 配对，后者只是以原子方式递增 `lru_disable_count`。成对使用可有序地禁用／重新启用页簇批次。下面考察 `lru_cache_disable()`：

<!-- src: P1126-05 -->
```c
894 /*
895  * lru_cache_disable() needs to be called before we start compiling
896  * a list of pages to be migrated using isolate_lru_page().
897  * It drains pages on LRU cache and then disable on all cpus until
898  * lru_cache_enable is called.
899  *
900  * Must be paired with a call to lru_cache_enable().
901  */
902 void lru_cache_disable(void)
903 {
904          atomic_inc(&lru_disable_count);
905          /*
906           * Readers of lru_disable_count are protected by either disabling
907           * preemption or rcu_read_lock:
908           *
909           * preempt_disable, local_irq_disable  [bh_lru_lock()]
910           * rcu_read_lock                       [rt_spin_lock CONFIG_PREEMPT_RT]
911           * preempt_disable                     [local_lock !CONFIG_PREEMPT_RT]
912           *
913           * Since v5.1 kernel, synchronize_rcu() is guaranteed to wait on
914           * preempt_disable() regions of code. So any CPU which sees
915           * lru_disable_count = 0 will have exited the critical
916           * section when synchronize_rcu() returns.
917           */
918          synchronize_rcu_expedited();
919 #ifdef CONFIG_SMP
920          __lru_add_drain_all(true);
921 #else
922          lru_add_and_bh_lrus_drain();
923 #endif
924 }
```

<!-- src: P1126-06 -->
清单 11-115：`mm/swap.c`：`lru_cache_disable()`

<!-- page: 1127 -->

<!-- src: P1127-01 -->
暂且不看同步工作，可以看到这里的关键操作是递增 `lru_disable_count` 并调用 `__lru_add_drain_all()`。

<!-- src: P1127-02 -->
内存热插拔（在 `offline_pages()` 中）、页簇迁移（在 `do_migrate_pages()`、`do_pages_move()` 和 `__alloc_contig_migrate_range()` 中），以及通过 `mbind()` 应用内存策略（在 `do_mbind()` 中）时，都会禁用 LRU 缓存。
