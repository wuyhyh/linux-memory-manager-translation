<!-- page: 954 -->

# 11

内存回收与内存压力

当请求的内存量超过当前可提供的内存量，且不得不动用内存储备时，就会产生内存压力。内存回收是内核缓解内存压力的手段。这一点至关重要，因为 Linux 在页缓存中大量缓存文件数据，允许内存过度提交（允许用户映射比物理可用内存更多的内存），并采用按需分页（仅在实际使用内存时才分配内存），因此，内存压力可能随时出现。本章将详细探讨内存回收机制。

内存回收有两种形式——间接回收，发生在请求内存的内存区低于低水位线时；以及直接回收，发生在内存区低于其最低水位线时。

参见第 2.4 在 2 有关节点、内存区及其水位线的详细信息，但简而言之，它们是 NUMA 概念：每个节点包含的内存具有大致相等的访问延迟，而内存区则描述连续的物理内存范围，这些范围是主要的

<!-- page: 955 -->

主要为了考虑那些只能访问特定范围内内存的硬件设备，而将其作为独立的实体来维护。

内存使用量、水位线与内存回收性能之间的关系如图 2-12 和第 2 章所示，但为方便起见，我们在此将其复现于图 11-1 中。

空闲页

分配页

高

在所有节点上启动间接回收

如果节点中某个可以按请求的阶次进行分配的内存区，其空闲页数量等于或超过高水位线，则针对该节点的间接回收将进入睡眠状态。

低

最小

直接回收，阻塞直至页分配成功，或触发内存不足。

时间

图 11-1：内存区水位线

我们将在第 11.4 节和第 11.3 节中分别探讨间接回收和直接回收，随后在第 11.5 节中考察内核中推进内存回收的共享机制。

如图 2-13 在 2.8.1 在 2 在物理内存上，无论内核通过何种方式调用内存页的物理分配，所有路径最终都指向 __alloc_pages()（如清单 2-52 以及图 2-14).

__alloc_pages() 尝试在“快速路径”上分配内存，即在符合条件的内存区中，水位线处于低水位线及以上，既不需要间接回收也不需要直接回收。如果对所有有效内存区均失败，则回退到“慢速路径”，在此路径中可根据需要调用间接回收或直接回收。

我们在 11.1 节中考察分配“慢路径”，因为这是整个 Linux 内核中内存回收的入口点。

在此之后，我们将在第 11.2 节中考察内核用于跟踪最近最少使用内存的 LRU 机制，以便决定回收哪些内存，包括用于页缓存的内存和用于匿名内存的内存。

随后，我们将在第 11.4 节中考察间接回收的实际内存回收机制，并在第 11.3 节中考察直接回收的实际内存回收机制。

最后，我们考察页簇批次，这是一种将页簇存储在固定数组中，并在每个页簇批次填满后以批次形式进行处理的方式。我们将在第 11.7 节中对此进行考察。

![Vector illustrations or tables on PDF page 955](../images/page-0955-vector-snapshot.png)

<!-- page: 956 -->

## 11.1 物理分配慢速路径

通过“快速路径”进行分配时，即从每 CPU 页（参见第 2.7.3 节）或从水位线处于 WMARK_LOW 级别及以上的内存区（在 __alloc_pages() 中）进行分配时，内核会尽可能减少工作量以提供内存。

然而，如果我们能够从中分配的所有节点和内存区的空闲页都低于 WMARK_LOW 级别（考虑到预留和分配标志，这些标志会根据 __zone_watermark_ok() 中的确定结果对此进行调整，如清单 2-59 和第 2.8.2 节所示），我们就必须在 __alloc_pages_slowpath() 中采取“慢速”路径。

我们在图 11-2 中考察了该函数逻辑的核心部分。

![Vector illustrations or tables on PDF page 956](../images/page-0956-vector-snapshot.png)

<!-- page: 957 -->

```text
WMARK_LOW
```

禁止在 __GFP_ATOMIC 分配失败时组合使用

```text
and __GFP_DIRECT_RECLAIM flags.
__alloc_pages()
```

若如此，发出警告并清除 __GFP_ATOMIC。

确定分配标志

```text
via gfp_to_alloc_flags().
```

确定首选内存区

```text
via first_zones_zonelist().
```

若设置了 ALLOC_KSWAPD，执行间接重试标签，参见图 回收（见第 11.4 节）

11-3 或图 11-4。

```text
all nodes via wake_all_kswapds().
```

将页返回给调用者。

是

查看间接回收是否救了我们，尝试

```text
allocate via get_page_from_freelist(),
```

成功？

这次在 WMARK_MIN 水位线处。

否

如果必须遵守水位线且 order >

```text
PAGE_ALLOC_COSTLY_ORDER or both order
```

> 1 且分配不可移动，则可以尝试压缩。

通过 尝试早期直接压缩

是

尝试压缩？

```text
__alloc_pages_direct_compact().
```

否

```text
If ALLOC_KSWAPD set, wake_all_kswapds(),
```

如果 kswapd 已回到睡眠状态，则为否。成功？

是

将页返回给调用者。

```text
If __gfp_pfmemalloc_flags() allows
```

预留将被使用，更新标志并重新计算首选

```text
zone via first_zones_zonelist().
```

将页返回给调用者。

是

通过 再次尝试分配

```text
get_page_from_freelist().
Success?
```

将页返回给调用者。

否则为否，但可以直接

通过 尝试直接回收 reclaim & !PF_MEMALLOC 是

转到 nopage 标签

```text
__alloc_pages_direct_reclaim()
```

成功？

（见图 11-4）。

（见第 11.3 节）。

否

将页返回给调用者。

是

通过 尝试直接压缩

```text
__alloc_pages_direct_compact().
Success?
```

转到 nopage 标签（见图 11-4）。

否

是

如果设置了 __GFP_NORETRY，或者两者都

```text
order > PAGE_ALLOC_COSTLY_ORDER &
```

中止？

```text
!__GFP_RETRY_MAYFAIL, then abort.
```

否

转到图 11-3。

### 图 11-2: __alloc_pages_slowpath() 核心逻辑 942 第 11 章

![PDF 第 957 页上的矢量插图或表格](../images/page-0957-vector-snapshot.png)

<!-- page: 958 -->

我们将从下面的清单 11-1 开始详细检查代码。当 __alloc_pages_slowpath() 首次尝试分配内存失败时，我们尝试重试，可能会调用 OOM 杀手。我们在图 11-3 中检查此逻辑。

来自图 11-2

到图 11-2 中的 retry 标签。

是

确定是否重试

重试？

```text
via should_reclaim_retry().
```

到图 11-2 中的 retry 标签。

否 是

如果直接回收

重试内存规整？

取得了进展，并且

```text
we should_compact_retry().
```

将页返回给调用者。

否

是

回收未成功，因此通过 OOM 杀手进行

成功？

```text
__alloc_pages_may_oom().
```

否

转到 nopage 标签（见图 11-4）。

如果当前线程正在被 OOM

是

```text
killed (tsk_is_oom_victim()) & either
```

中止？

```text
ALLOC_OOM or __GFP_NOMEMALLOC are
```

否 设置，中止以避免 ∞ 循环。

到图 11-2 中的 retry 标签。

是

```text
If __alloc_pages_may_oom()
```

取得了进展，那么

进展？

我们有理由重试。

否

转到 nopage 标签（见图 11-4）。

```text
Figure 11-3: __alloc_pages_slowpath() Retry/OOM Logic
```

## 当找不到页时调用的逻辑如图 11-4 所示。

来自图 11-2 和图 11-3

如果设置了 __GFP_NOFAIL，并且允许直接回收，我们必须继续重试。

调用 warn_alloc()（警告

否

必须重试？

如果未设置 __GFP_NOWARN，则

到图 11-2 中的 retry 标签。

关于失败的分配），并返回 NULL。

是

否

在通过

成功？

```text
__alloc_pages_cpuset_fallback().
```

更努力地尝试分配之前，对标志和阶数进行健全性检查。

是

将页返回给调用者。

```text
Figure 11-4: __alloc_pages_slowpath() No Page Logic
```

![PDF 第 958 页上的矢量插图或表格](../images/page-0958-vector-snapshot.png)

<!-- page: 959 -->

如果我们到达慢速路径分配器函数 __alloc_pages_slowpath()，那么我们需要执行内存回收，无论是间接回收还是直接回收。

我们从清单 11-1 开始检查 __alloc_pages_slowpath()（省略了一些超出范围的内存规整逻辑，但保留一般的调用以供说明，同时也省略了超出范围的 CMA 和大部分超出范围的 CPU 集逻辑）。

```text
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
5031           /*
5032           * We also sanity check to catch abuse of atomic reserves being used
by
5033           * callers that are not in atomic context.
5034            */
5035          if (WARN_ON_ONCE((gfp_mask & (__GFP_ATOMIC|__GFP_DIRECT_RECLAIM)) ==
5036                                  (__GFP_ATOMIC|__GFP_DIRECT_RECLAIM)))
5037                  gfp_mask &= ~__GFP_ATOMIC;
Listing 11-1: mm/page_alloc.c: __alloc_pages_slowpath() Preface
```

我们在 can_direct_reclaim 中记录是否能够执行直接回收，这由用户指定 __GFP_DIRECT_RECLAIM 决定（有关 GFP 标志的整体详细描述，请参见第 2.6 节）。

我们还注意到是否超过了存储在 costly_order 中的“昂贵”分配大小。这是通过 PAGE_ALLOC_COSTLY_ORDER 值（硬编码为 order-3）确定的，超过此值的分配被确定为在回收期间的普通内存压力下不太可能自然合并。

我们执行健全性检查，以确保在请求原子分配时未指定直接回收（原子分配是在不允许睡眠的上下文中执行的分配，例如中断上下文），因为直接回收必然意味着非原子上下文（例如，在实时内核中，它会触发自愿上下文切换）。

<!-- page: 960 -->

在这种情况下，会发出警告，但假设调用者可能试图滥用为原子分配保留的内存，因此仅在清除原子标志的情况下允许分配继续进行。

在执行完此初始逻辑后，我们继续执行所需的间接回收，我们在清单 11-2 中检查这种情况。

```text
5039 restart:
5040          compaction_retries = 0;
5041          no_progress_loops = 0;
5042          compact_priority = DEF_COMPACT_PRIORITY;
...
5046           /*
5047           * The fast path uses conservative alloc_flags to succeed only until
5048           * kswapd needs to be woken up, and to avoid the cost of setting up
5049           * alloc_flags precisely. So we do that now.
5050            */
5051          alloc_flags = gfp_to_alloc_flags(gfp_mask);
5052
5053           /*
5054           * We need to recalculate the starting point for the zonelist iterator
5055           * because we might have used different nodemask in the fast path, or
5056           * there was a cpuset modification and we are retrying - otherwise we
5057           * could end up iterating over non-eligible zones endlessly.
5058            */
5059          ac->preferred_zoneref = first_zones_zonelist(ac->zonelist,
5060                                          ac->highest_zoneidx, ac->nodemask);
5061          if (!ac->preferred_zoneref->zone)
5062                  goto nopage;
...
5077          if (alloc_flags & ALLOC_KSWAPD)
5078                  wake_all_kswapds(order, gfp_mask, ac);
5079
5080           /*
5081           * The adjusted alloc_flags might result in immediate success, so try
5082           * that first
5083            */
5084          page = get_page_from_freelist(gfp_mask, order, alloc_flags, ac);
5085          if (page)
5086                  goto got_pg;
Listing 11-2: mm/page_alloc.c: __alloc_pages_slowpath() Indirect Reclaim
```

我们首先通过 gfp_to_alloc_flags() 确定要应用于此分配的正确分配标志。之前我们设置了一些保守的值，最值得注意的是 ALLOC_WMARK_LOW，表示分配必须处于或高于低水位线。这次我们改为设置 ALLOC_WMARK_MIN，并在 gfp_to_alloc_flags() 中推导其余的标志，如清单 11-3 所示（为简洁起见省略了构建断言以及超出范围的 CMA 和 CPU 集逻辑）。

<!-- page: 961 -->

```text
415  static inline unsigned int
416  gfp_to_alloc_flags(gfp_t gfp_mask)
417  {
418          unsigned int alloc_flags = ALLOC_WMARK_MIN | ALLOC_CPUSET;
...
428           /*
429           * The caller may dip into page reserves a bit more if the caller
430           * cannot run direct reclaim, or if the caller has realtime scheduling
431           * policy or is asking for __GFP_HIGH memory.  GFP_ATOMIC requests
will
432           * set both ALLOC_HARDER (__GFP_ATOMIC) and ALLOC_HIGH (__GFP_HIGH).
433            */
434          alloc_flags |= (__force int)
435                  (gfp_mask & (__GFP_HIGH | __GFP_KSWAPD_RECLAIM));
436
437          if (gfp_mask & __GFP_ATOMIC) {
438                    /*
439                   * Not worth trying to allocate harder for __GFP_NOMEMALLOC
even
440                   * if it can't schedule.
441                     */
442                  if (!(gfp_mask & __GFP_NOMEMALLOC))
443                          alloc_flags |= ALLOC_HARDER;
...
449          } else if (unlikely(rt_task(current)) && in_task())
450                  alloc_flags |= ALLOC_HARDER;
...
454          return alloc_flags;
455  }
Listing 11-3: mm/page_alloc.c: gfp_to_alloc_flags()
```

这设置了 ALLOC_WMARK_MIN 标志，表明发生分配的内存区应处于或高于最小水位线，即 WMARK_MIN。它还设置了 ALLOC_CPUSET，但这超出了本书的范围。

我们根据分配标志确定是否允许访问进一步的预留资源。首先，如果设置了 __GFP_HIGH，则设置 ALLOC_HIGH（这两个值被维护为相同），这明确用于 32 位架构。

其次，也是更重要的是，如果设置了 __GFP_KSWAPD_RECLAIM，则也会设置 ALLOC_KSWAPD，表明间接回收（indirect reclaim）可以进行。

如果分配是原子的（由指定 __GFP_ATOMIC 标志指示），并且未明确禁止使用紧急预留资源（即未设置 __GFP_NOMEMALLOC 标志），则我们通过设置 ALLOC_HARDER 标志来默认访问这些预留资源。

### 最后，如果当前线程（由 current 宏表示）是通过 rt_task() 检查得出的实时任务，并且是通过

<!-- page: 962 -->

in_task()（即不在处理不可屏蔽中断或 NMI，而是在硬中断或软中断处理程序中），那么这就需要使用紧急预留内存，并且在这种情况下同样会设置 ALLOC_HARDER 标志。

回到 Listing 11-4 中调用此逻辑的 __alloc_pages_slowpath() 代码，我们使用 first_zones_zonelist() 辅助函数重新确定首选内存区，以防该首选内存区已发生变化；如果找不到任何可用的内存区，则跳转到无页处理逻辑（详见 Listing 11-9。关于内存区列表的更多信息，请参阅第 2.4 节）。

重要的是，接下来我们检查此时很可能已建立的 ALLOC_KSWAPD 标志，如果该标志已设置，则通过 wake_all_kswapds() 开始对该节点上所有内存区的间接内存回收，我们将在 Listing 11-24 和第 11.4 节中对此进行探讨。

随着这些标志被调整以允许利用内存区内存直至最低水位线，我们现在很有可能成功分配一个页，我们将通过 get_page_from_freelist() 尝试执行此操作（参见第 2.8.2 节中的 Listing 2-55 以及第 2 章）。如果成功，我们返回成功获取的页。

如果未成功，则意味着内存压力显著——即使在最低水位线水平下也无法满足请求，因此现在必须直接执行内存回收以处理该请求。我们在 Listing 11-4 中检查直接回收逻辑。

```text
5039           /*
5040           * For costly allocations, try direct compaction first, as it's likely
5041           * that we have enough base pages and don't need to reclaim. For non-
5042           * movable high-order allocations, do that as well, as compaction will
5043           * try prevent permanent fragmentation by migrating from blocks of the
5044           * same migratetype.
5045           * Don't try this for allocations that are allowed to ignore
5046           * watermarks, as the ALLOC_NO_WATERMARKS attempt didn't yet happen.
5047            */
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
5141           }
5142
5143 retry:
5144          /* Ensure kswapd doesn't accidentally go to sleep as long as we loop
*/
5145          if (alloc_flags & ALLOC_KSWAPD)
5146                  wake_all_kswapds(order, gfp_mask, ac);
5147
```

<!-- page: 963 -->

```text
5148          reserve_flags = __gfp_pfmemalloc_flags(gfp_mask);
5149          if (reserve_flags)
5150                  alloc_flags = gfp_to_alloc_flags_cma(gfp_mask, reserve_flags);
...
5152           /*
5153           * Reset the nodemask and zonelist iterators if memory policies can be
5154           * ignored. These allocations are high priority and system rather than
5155           * user oriented.
5156            */
5157          if (!(alloc_flags & ALLOC_CPUSET) || reserve_flags) {
5158                  ac->nodemask = NULL;
5159                  ac->preferred_zoneref = first_zones_zonelist(ac->zonelist,
5160                                          ac->highest_zoneidx, ac->nodemask);
5161           }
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
Listing 11-4: mm/page_alloc.c: __alloc_pages_slowpath() Direct Reclaim
```

虽然内存整理（compaction）超出了本书的范围，但我们指出了在慢路径分配过程中它可能发生的位置。在这里，我们首先尝试直接整理（direct compaction），即一种阻塞形式的整理，当且仅当通常允许直接回收时，并且要么我们达到了高成本的阶数（order），要么分配是更高阶的且正在分配的内存不是可移动的（movable）……

<!-- page: 964 -->

able（这可能是将内存移动的最后机会，以便在内存变得不可移动之前，能够将其与其他内存合并）。

在这种情况下，我们调用 __alloc_pages_direct_compact()，其详细细节超出了本书的范围。如果在直接整理（direct compaction）下分配成功，则返回该页。

N O T E 整理（Compaction）是内核迁移可移动页簇（movable folios）的过程，以便允许伙伴（buddies）合并为更高阶的页簇。通过此过程，内核能够避免高阶碎片化，从而防止因无法分配内存而导致的失败。

接下来，如果指定了 ALLOC_KSWAPD，我们会通过 wake_all_kswapds() 唤醒该节点所有内存区的 kswapd，以确保在我们仍在尝试分配时，间接回收（indirect reclaim）不会进入睡眠状态。

然后，在调用直接回收本身之前，我们执行一些维护工作。首先，我们通过 __gfp_pfmemalloc_flags() 检查是否可以使用内存预留（memory reserves），我们在清单 11-5 中对此进行了检查。

请注意，我们通过 gfp_to_alloc_flags_cma() 将 alloc_flags 设置为该函数的结果。CMA 超出了本书的范围，但无论其是否启用，它都会返回 reserve_flags 参数。

```text
4872 /*
4873   * Distinguish requests which really need access to full memory
4874   * reserves from oom victims which can live with a portion of it
4875   */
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
4889           }
4890
4891          return 0;
4892 }
Listing 11-5: mm/page_alloc.c: __gfp_pfmemalloc_flags()
```

这决定了在何种情况下可以使用紧急内存预留——大致上，__GFP_MEMALLOC（也可以通过在 struct task_struct->flags 中设置 PF_MEMALLOC 标志来跨线程指定）

<!-- page: 965 -->

意味着可以完全忽略水位线，并且可以使用内存区中的所有内存（由 ALLOC_NO_WATERMARKS 指示）。

**注意** 线程特定的分配标志通常通过 xxx_save() 和 xxx_restore() 辅助函数启用和禁用，例如，PF_MEMALLOC 可以分别通过 memalloc_noreclaim_save() 和 memalloc_noreclaim_restore() 进行设置/清除。

在非中断上下文中，使用 oom_reserves_allowed() 来确定这是否是内存不足（OOM）杀手的受害者，在这种情况下，允许使用额外的预留，因为我们知道该进程很快将被释放，因此无论如何很快就会释放其所有内存（我们用 ALLOC_OOM 标志表示这一点）。

如果设置了 __GFP_NOMEMALLOC，则完全禁止使用这些预留。

回到清单 11-4，如果可以使用预留，我们随后消除节点掩码限制，并通过 first_zones_zonelist() 重新确定首选内存区，以首先尝试在该内存区进行分配。

在此之后，我们无论如何都会尝试分配一个新页，以查看更改这些标志或间接回收是否导致了一种分配现在可以通过 get_page_from_freelist() 成功的情况（参见第 2.8.2 节和第二章中的清单 2-55）。如果是这样，我们返回该页簇。此时，我们准备好继续尝试直接回收。如果 can_direct_reclaim 未设置，即用户未指定 __GFP_DIRECT_RECLAIM，我们进入无页处理（no page handling）（参见清单 11-9）。同样，如果设置了 PF_MEMALLOC，表明不应继续回收（但应使用紧急预留），我们也进入无页处理。

这一点很重要，因为直接回收逻辑本身会设置此标志，我们希望避免回收反复递归。

最后，我们通过 __alloc_pages_direct_reclaim() 执行实际的直接回收，我们在清单 11-17 和第 11.3 节中对此进行了检查。如果成功，我们返回该页簇。

如果未成功，最后我们尝试直接压缩（direct compaction）通过 __alloc_pages_direct_compact()，如果成功，同样返回结果页簇。

一旦直接回收尝试耗尽，我们就到了必须确定重试是否有意义的点，我们在清单 11-6 中对此进行了检查。

```text
5188          /* Do not loop if specifically requested */
5189          if (gfp_mask & __GFP_NORETRY)
5190                  goto nopage;
5191
5192           /*
5193           * Do not retry costly high order allocations unless they are
5194           * __GFP_RETRY_MAYFAIL
5195            */
5196          if (costly_order && !(gfp_mask & __GFP_RETRY_MAYFAIL))
5197                  goto nopage;
```

<!-- page: 966 -->

```text
5198
5199          if (should_reclaim_retry(gfp_mask, order, ac, alloc_flags,
5200                                   did_some_progress > 0, &no_progress_loops))
5201                  goto retry;
5202
5203           /*
5204           * It doesn't make any sense to retry for the compaction if the order
-0
5205           * reclaim is not able to make any progress because the current
5206           * implementation of the compaction depends on the sufficient amount
5207           * of free memory (see __compaction_suitable)
5208            */
5209          if (did_some_progress > 0 &&
5210                          should_compact_retry(ac, order, alloc_flags,
5211                                  compact_result, &compact_priority,
5212                                     &compaction_retries))
5213                  goto retry;
Listing 11-6: mm/page_alloc.c: __alloc_pages_slowpath() Retry Logic
```

此逻辑的目的是评估重试是否有意义，如果有，则执行重试。首先，如果指定了 __GFP_NORETRY 标志，这明确提示不应尝试重试，因此我们立即转向无页处理（参见清单 11-9）。

昂贵分配（costly allocations）根据其定义，如果直接回收没有立即提供一个空闲页簇，则不太可能成功，因此，除非用户通过 __GFP_RETRY_MAYFAIL 标志明确指定希望此行为，否则在这种情况下我们也不进行重试。

最后，我们将决定权交给辅助函数 should_reclaim_retry()，我们在清单 11-7 中对此进行了检查。注意，作为参数之一，我们传入 did_some_progress，这是由 __alloc_pages_direct_reclaim() 设置的字段（参见第 11.3 节中的清单 11-17）。

这确定了在直接回收期间是否发生了向前进展，这将使重试回收操作变得有用。因此，这构成了 should_reclaim_retry() 标准的一部分。

在检查 should_reclaim_retry() 之前，我们看到，如果它成功，我们跳转到 retry 标签（清单 11-4），如果它失败且直接回收取得了向前进展，我们对通过 should_compact_retry() 重试压缩应用相同的逻辑。

压缩超出了本书的范围，因此我们不会详细检查它，而只是观察到它在此逻辑中发挥作用。

因此，我们只需要在此详细检查 should_reclaim_retry()，如清单 11-7 所示（省略了跟踪钩子和一些工作队列拥塞逻辑）。

```text
4899 /*
4900   * Checks whether it makes sense to retry the reclaim to make a forward
progress
4901   * for the given allocation request.
```

<!-- page: 967 -->

```text
4902   *
4903   * We give up when we either have tried MAX_RECLAIM_RETRIES in a row
4904   * without success, or when we couldn't even meet the watermark if we
4905   * reclaimed all remaining pages on the LRU lists.
4906   *
4907   * Returns true if a retry is viable or false to enter the oom path.
4908   */
4909 static inline bool
4910 should_reclaim_retry(gfp_t gfp_mask, unsigned order,
4911                       struct alloc_context *ac, int alloc_flags,
4912                       bool did_some_progress, int *no_progress_loops)
4913 {
4914          struct zone *zone;
4915          struct zoneref *z;
4916          bool ret = false;
4917
4918           /*
4919           * Costly allocations might have made a progress but this doesn't mean
4920           * their order will become available due to high fragmentation so
4921           * always increment the no progress counter for them
4922            */
4923          if (did_some_progress && order <= PAGE_ALLOC_COSTLY_ORDER)
4924                  *no_progress_loops = 0;
4925           else
4926                  (*no_progress_loops)++;
4927
4928           /*
4929           * Make sure we converge to OOM if we cannot make any progress
4930           * several times in the row.
4931            */
4932          if (*no_progress_loops > MAX_RECLAIM_RETRIES) {
4933                  /* Before OOM, exhaust highatomic_reserve */
4934                  return unreserve_highatomic_pageblock(ac, true);
4935           }
4936
4937           /*
4938           * Keep reclaiming pages while there is a chance this will lead
4939           * somewhere.  If none of the target zones can satisfy our allocation
4940           * request even if all reclaimable pages are considered then we are
4941           * screwed and have to go OOM.
4942            */
4943          for_each_zone_zonelist_nodemask(zone, z, ac->zonelist,
4944                                  ac->highest_zoneidx, ac->nodemask) {
4945                  unsigned long available;
4946                  unsigned long reclaimable;
4947                  unsigned long min_wmark = min_wmark_pages(zone);
4948                  bool wmark;
```

<!-- page: 968 -->

```text
4949
4950                  available = reclaimable = zone_reclaimable_pages(zone);
4951                  available += zone_page_state_snapshot(zone, NR_FREE_PAGES);
4952
4953                    /*
4954                   * Would the allocation succeed if we reclaimed all
4955                   * reclaimable pages?
4956                     */
4957                  wmark = __zone_watermark_ok(zone, order, min_wmark,
4958                                  ac->highest_zoneidx, alloc_flags, available);
...
4961                  if (wmark) {
4962                          ret = true;
4963                          break;
4964                    }
4965           }
...
4978          return ret;
4979 }
Listing 11-7: mm/page_alloc.c: should_reclaim_retry()
```

该函数接收一个指向 `__alloc_pages_slowpath()` 中 `no_progress_loops` 计数器的指针，该计数器用于跟踪在重试逻辑中发生了多少次没有进展的循环，从而允许我们在合适的时候最终中止重试。

如果取得了一些进展且这不是一个高成本（costly）的阶次分配，我们首先会重置此计数器。取得某种程度的进展并不能保证高成本分配会成功，因此在这种情况下我们不认为取得了进展。否则，我们递增 `no_progress_loops` 计数器。

然后，我们检查该计数是否超过 `MAX_RECLAIM_RETRIES`（硬编码为允许 16 次无进展循环）。如果是，我们通过 `unreserve_highatomic_pageblock()` 查看是否可以利用保留的高原子内存。

此保留区域旨在用于更高阶次的原子分配（原子意味着线程不能为分配而睡眠，因此无法执行更复杂的内存回收），然而在此情况下，我们允许使用此保留区域以避免触发 OOM 杀手。

接下来，我们手动遍历每个可能执行分配的内存区，并计算可以回收多少页簇，并以此来确定如果确实回收了所有这些页簇，重试在最低水位线水平上是否有任何成功的可能性（这通过 `zone_reclaimable_pages()` 函数确定）。

如果完全不可能进行回收，则我们中止重试；否则，我们尝试重试，直到出现 `MAX_RECLAIM_RETRIES` 次无进展循环为止。

这提供了一种合理的机制，即使在极端的内存压力下也尽力满足请求，只有在绝对必要时才诉诸于 OOM 杀手。

<!-- page: 969 -->

最后，如果重试不可行，我们就处于考虑内存不足状态的位置，我们在清单 11-8 中对此进行了检查。

```text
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
5239           }
Listing 11-8: mm/page_alloc.c: __alloc_pages_slowpath() OOM
```

在此情况下，我们通过 `__alloc_pages_may_oom()` 执行实际分配，我们在第 13 章的 13.4.1 节和清单 13-2 中对此进行了探讨。如果这导致立即有一个页簇可用以满足分配，则我们返回该页簇；否则，我们检查运行线程是 OOM 受害者的边缘情况（通过 `tsk_is_oom_victim()` 检查），并且要么使用了所有可用的保留资源（由 `ALLOC_OOM` 标志指定），要么因为设置了 `__GFP_NOMEMALLOC` 而没有可用的紧急保留资源，那么尽管我们即将被杀死，仍有陷入循环的风险，因此在这种情况下，我们简单地转向无页处理。

否则，如果 OOM 杀手取得了一些进展，我们重置 `no_progress_loops` 计数器并重试。

如果没有进展，或者逻辑中许多其他部分之一被调用并回退到跳转到无页处理逻辑，我们最终会到达处理分配失败的点，我们在清单 11-9 中对此进行了检查。

```text
5039 nopage:
5040           /*
5041           * Deal with possible cpuset update races or zonelist updates to avoid
5042           * a unnecessary OOM kill.
5043            */
5044          if (check_retry_cpuset(cpuset_mems_cookie, ac) ||
5045              check_retry_zonelist(zonelist_iter_cookie))
5046                  goto restart;
5047
5048           /*
5049           * Make sure that __GFP_NOFAIL request doesn't leak out and make sure
```

<!-- page: 970 -->

```text
5050           * we always retry
5051            */
5052          if (gfp_mask & __GFP_NOFAIL) {
5053                    /*
5054                   * All existing users of the __GFP_NOFAIL are blockable, so
warn
5055                   * of any new users that actually require GFP_NOWAIT
5056                     */
5057                  if (WARN_ON_ONCE_GFP(!can_direct_reclaim, gfp_mask))
5058                          goto fail;
...
5075                    /*
5076                   * Help non-failing allocations by giving them access to
memory
5077                   * reserves but do not use ALLOC_NO_WATERMARKS because this
5078                   * could deplete whole memory reserves which would just make
5079                   * the situation worse
5080                     */
5081                  page = __alloc_pages_cpuset_fallback(gfp_mask, order,
ALLOC_HARDER, ac);
5082                  if (page)
5083                          goto got_pg;
...
5086                  goto retry;
5087           }
5088 fail:
5089          warn_alloc(gfp_mask, ac->nodemask,
5090                          "page allocation failure: order:%u", order);
5091 got_pg:
5092          return page;
5093 }
Listing 11-9: mm/page_alloc.c: __alloc_pages_slowpath() Allocation Failure
```

当设置 `__GFP_NOFAIL` 标志时，会执行所有这些检查——在这种场景下，我们 simply 不被允许失败，因此必须无论发生什么情况都继续重试。否则，我们 simply 继续执行并让请求失败，通过 `warn_alloc()` 向内核环形缓冲区写入一条警告（如果未设置 `__GFP_NOWARN` 标志）。

否则，我们检查 `__GFP_NOFAIL` 已设置但 `__GFP_DIRECT_RECLAIM` 未设置的边缘情况，在这种情况下，我们假设 `__GFP_NOFAIL` 标志是被错误设置的，并中止分配。

在此之后，我们调用 `__alloc_pages_cpuset_fallback()`，它尝试进行最后一次分配（lastgasp allocation），设置 `ALLOC_HARDER` 以访问更多的紧急内存储备。

### 如果这成功了，我们返回生成的页簇，否则我们 simply 无条件地重试。

<!-- page: 971 -->

## 11.2 LRU 向量

为了最高效地利用系统中安装的内存，内核试图尽可能多地使用内存来缓存磁盘中的数据（有关此操作的精确细节，请参阅页缓存章节）。

虽然内核在将文件缓存到内存方面非常积极，但当出现内存压力时（即内存区达到其低水位线或最低水位线水平，有关此内容的更多信息请参阅物理内存章节），它也需要积极地再次释放它们（称为内存回收）。为此，我们需要对页簇进行优先级排序，以确保我们保留有用的页簇并消除不太有用的页簇。

内核旨在实现最近最少使用（Least Recently Used, LRU）缓存替换策略——从概念上讲，这与它的名称所暗示的一样——总是驱逐最近最少使用的页簇。在理想化形式中：

页簇被分配

页簇被访问

页簇被驱逐

最近最少使用 最近最多使用

图 11-5：理想化的 LRU

我说“旨在”，因为不幸的是，这种方法并不实用——为了在 LRU 列表中移动它们，捕获每一个单独的页簇访问会引入显著的延迟，因此内核实现了这种方法的一种近似。

内核并不是在每次访问时都在 LRU 中移动页簇，而是在本质上，每次我们考虑内存回收时，都会采样检查最近的页簇是否被访问过——这是可能的，因为硬件会设置

![Vector illustrations or tables on PDF page 971](../images/page-0971-vector-snapshot.png)

<!-- page: 972 -->

_PAGE_ACCESSED 页表标志，当每个基础页被访问时。这也称为“年轻”（young）标志，即由 `pte_young()` 测试的那个标志。

这是 x86-64 特定的，确定页访问的精确机制因架构而异。在 x86-64 中，这最终由 `ptep_test_and_clear_young()` 执行，它依次被 `ptep_clear_flush_young()` 和 `ptep_clear_flush_young_notify()` 调用。

该标志是“粘性”的，意味着它由硬件设置，并保持设置状态，直到内核清除它。因此，当执行内存回收时，可以检查此标志以查看自上次检查以来页簇是否处于活动状态，并清除它以备下次使用。这是通过 `folio_referenced()` 完成的，它执行从页簇到映射它的每个 PTE 的反向映射（rmap）遍历。

如果我们维护单个 LRU 列表，我们会遇到一个大问题——我们并没有在每次访问时都在 LRU 中移动页簇，因此无论哪个恰好位于列表的后部（并可能成为内存回收的对象），它可能是经常访问的页簇，也可能是很少访问的页簇，我们直到检查时才知道。这可能导致大量时间花费在检查那些不可回收的页簇上，从而显著减慢速度。

解决方案很简单——维护单独的活跃（active）和非活跃（inactive）LRU 列表。通过仅尝试从非活跃列表中回收，并将发现最近被使用的页簇“提升”到活跃列表，我们显著增加了实际回收内存的机会。

此外，我们可以选择何时扫描活跃列表，以便在我们方便的时候确定哪些页簇应该被降级到非活跃列表——在严重的内存压力下，我们可以专注于非活跃列表并几乎肯定能释放内存，否则我们也可以检查活跃列表，以确保两者适当平衡。

对于文件后备（file-backed）和匿名（anonymous）页簇，“驱逐”（Eviction）具有完全不同的含义——前者，当干净时（即没有待写回磁盘的更改），可以 simply 从页缓存中丢弃（如果需要再次使用则重新读取）。匿名页需要被交换出去，这是一个昂贵得多的操作。

因此，为文件后备页簇和匿名页簇维护单独的 LRU 列表是合理的，以便我们可以精确控制如何处理每种情况的驱逐，并可以在任一情况下批量执行相应的操作。

最后，完全无法驱逐的页（通常是已被 `mlock()` 的内存）不维护在这些列表中的任何一个上。这使我们表面上有 5 个 LRU 列表——但请注意，不可驱逐的页实际上在实践中不会被放置在任何列表上。

我们在第 11.5 节中详细探讨实际的底层机制。LRU 列表保存在每 memcg（即内存 cgroup，尽管 cgroups 超出了本书的范围）、每节点的 `struct lruvec` 数据结构中。我们在图 11-6 中对此进行了可视化。

![Vector illustrations or tables on PDF page 972](../images/page-0972-vector-snapshot.png)

<!-- page: 973 -->

页簇被分配

页簇被交换出去

被访问的页簇被保留

非活跃 匿名

页簇被去激活

被引用的页簇被激活

活跃 匿名

页簇被映射

页簇被驱逐

被访问的页簇被保留

非活跃 文件

页簇被去激活

被引用的页簇被激活

活跃 文件

被访问的可执行页簇被保留

最近最少使用 最近最多使用

图 11-6：LRU 列表

这需要一些额外的解释——每次页簇到达非活跃列表的末尾附近（并且这是正在考虑进行内存回收的页簇批次的一部分）时，我们检查任何底层 PTE 的页表访问位是否被设置——它被设置是页簇被“激活”的必要条件，但并非充分条件。

让我们检查执行此检查的函数的简化版本，`folio_check_references()`，如清单 11-10 所示（注意我们在清单 11-70 和第 11.5.10 节中检查完整版本）。

```text
1433 static enum page_references folio_check_references(struct folio *folio,
1434                                                    struct scan_control *sc)
1435 {
1436          int referenced_ptes, referenced_folio;
```

![Vector illustrations or tables on PDF page 973](../images/page-0973-vector-snapshot.png)

<!-- page: 974 -->

```text
1437          unsigned long vm_flags;
1438
1439          referenced_ptes = folio_referenced(folio, 1, sc->target_mem_cgroup,
1440                                                  &vm_flags);
1441          referenced_folio = folio_test_clear_referenced(folio);
...
1454          if (referenced_ptes) {
1455                    /*
1456                   * All mapped folios start out with page table
1457                   * references from the instantiating fault, so we need
1458                   * to look twice if a mapped file/anon folio is used more
1459                   * than once.
1460                     *
1461                   * Mark it and spare it for another trip around the
1462                   * inactive list.  Another page table reference will
1463                   * lead to its activation.
1464                     *
1465                   * Note: the mark is set for activated folios as well
1466                   * so that recently deactivated but used folios are
1467                   * quickly recovered.
1468                     */
1469                  folio_set_referenced(folio);
1470
1471                  if (referenced_folio || referenced_ptes > 1)
1472                          return PAGEREF_ACTIVATE;
...
1480                  return PAGEREF_KEEP;
1481           }
...
1487          return PAGEREF_RECLAIM;
1488 }
Listing 11-10: mm/vmscan.c: Simplified folio_check_references()
```

### 注意 – 此处省略了一些边缘情况。我们将在第 11.5 节中详细考察该函数。

这阐述了仅在非活动 LRU 列表中进行的额外“已引用”检查的细节。当通过 shrink_page_list() 在此列表中执行内存回收时，这将决定如何继续 – PAGEREF_ACTIVATE 表示应将页簇放入活动列表，PAGEREF_KEEP 表示应将其放在非活动列表的前端以再次遍历，而 PAGEREF_RECLAIM 表示应执行回收。

逻辑如下（同样，重要的是，我们在此忽略了一些边缘情况细节 – 参见第 11.5 节以获取完整分析）：

1. 通过 folio_referenced() 确定映射此页簇的 PTE（如果是大页，则为更高级别的页表项）中有多少个被标记为“年轻”（即对于 x86-64 架构，是否设置了 _PAGE_ACCESSED），同时清除此标志以便进行下一次检查。

<!-- page: 975 -->

2. 检查并清除页簇的 PG_referenced 标志。

3. 如果自上次检查以来，映射此页簇的 PTE 均未被访问，则我们继续执行回收。

4. 否则，我们设置 PG_referenced 标志以指示该页簇是年轻的。

5. 如果在此之前它已设置了引用标志，或者如果有超过 1 个 PTE 引用该页簇，则我们激活该页簇。请注意，该页簇将保留其 PG_referenced 标志，因此当被去激活时，它将在非活动列表中多循环一次。

6. 否则，我们保留该页簇，即将其放在非活动列表的前端以再次遍历。

对于活动 LRU，逻辑有所不同 – 对于匿名页，我们简单地允许页簇在遍历完列表后被去激活。对于文件页簇，我们为那些支持可执行范围（即包含代码的页簇）添加了一个边缘情况，如果它们被访问，则我们在活动列表中保留它们。有关更多细节，请参见清单 11-56 中的 shrink_active_list()。

当发生导致页簇被访问的事件时，例如从文件读取或写入，或者页簇被换入，则通过 folio_mark_accessed() 手动标记为已访问（稍后详细介绍此函数）。考察这些状态的变化：

回收

```text
Inactive
Inactive
Active
Referenced
Evicted
Unreferenced
Referenced
folio_mark_accessed()           folio_mark_accessed()
Active
```

Unreferenced

图 11-7：页簇活动/引用状态

请注意，实线表示页簇提升，虚线表示页簇降级，并且 folio_mark_accessed() 将从非活动、已引用状态提升为活动、未引用状态，而回收操作将提升为活动、已引用状态，即保留 PG_referenced 页标志。此外，从活动、未引用状态到活动、已引用状态的提升仅由 folio_mark_accessed() 执行。

```text
Examining folio_mark_accessed():-
431  /*
432   * Mark a page as having seen activity.
433   *
434   * inactive,unreferenced        ->      inactive,referenced
435   * inactive,referenced          ->      active,unreferenced
436   * active,unreferenced          ->      active,referenced
```

![Vector illustrations or tables on PDF page 975](../images/page-0975-vector-snapshot.png)

<!-- page: 976 -->

```text
437   *
438   * When a newly allocated page is not yet visible, so safe for non-atomic ops,
439   * __SetPageReferenced(page) may be substituted for mark_page_accessed(page).
440   */
441  void folio_mark_accessed(struct folio *folio)
442  {
443          if (!folio_test_referenced(folio)) {
444                  folio_set_referenced(folio);
445          } else if (folio_test_unevictable(folio)) {
446                    /*
447                   * Unevictable pages are on the "LRU_UNEVICTABLE" list. But,
448                   * this list is never rotated or maintained, so marking an
449                   * unevictable page accessed has no effect.
450                     */
451          } else if (!folio_test_active(folio)) {
452                    /*
453                   * If the folio is on the LRU, queue it for activation via
454                   * cpu_fbatches.activate. Otherwise, assume the folio is in a
455                   * folio_batch, mark it active and it'll be moved to the
active
456                   * LRU on the next drain.
457                     */
458                  if (folio_test_lru(folio))
459                          folio_activate(folio);
460                    else
461                          __lru_cache_activate_folio(folio);
462                  folio_clear_referenced(folio);
463                  workingset_activation(folio);
464           }
465          if (folio_test_idle(folio))
466                  folio_clear_idle(folio);
467  }
Listing 11-11: mm/swap.c: folio_mark_accessed()
```

这遵循上述逻辑，通过 folio_activate() 激活页簇，或者如果它在批次中，则通过 __lru_cache_activate_folio() 激活，该函数遍历相应 lruvec 中的每个条目并尝试在那里找到页簇以进行激活（两者均在第 11.7.6 节中稍后讨论）。

最后，记录了工作集激活（尽管超出了本书的范围），并且如果页簇被标记为空闲，我们清除该标志。

### 11.2.1 struct lruvec

封装所有这些内容的 数据结构 是 struct lruvec。可以通过 folio_lruvec() 获取 页簇 的 lruvec，该函数 通过 folio_memcg() 获取 页簇 的 memcg（最终 由 struct folio 的 memcg_data 字段 决定，如果它 位于 特定 memcg 中；或者 由 root_mem_cgroup 全局变量 决定，如果 未设置 任何 memcg）。这 最终 会 调用 mem_cgroup_lruvec()，该函数 查找 节点-

<!-- page: 977 -->

特定的 lruvec（该节点通过 folio_pgdat() 获取，最终调用 page_to_nid() 从页簇的标志字段中提取节点 ID）。

### 检查数据结构：-

```text
317  struct lruvec {
318          struct list_head                lists[NR_LRU_LISTS];
319          /* per lruvec lru_lock for memcg */
320          spinlock_t                      lru_lock;
321           /*
322           * These track the cost of reclaiming one LRU - file or anon -
323           * over the other. As the observed cost of reclaiming one LRU
324           * increases, the reclaim scan balance tips toward the other.
325            */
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
Listing 11-12: include/linux/mmzone.h: struct lruvec
```

### 逐个检查每个字段：-

### - lists[] – 包含上述每个 LRU 列表的头部，数组中的每个索引都在 enum lru_list 中定义：-

– LRU_INACTIVE_ANON – 非活动匿名页簇 LRU 列表。 – LRU_ACTIVE_ANON – 活动匿名页簇 LRU 列表。 – LRU_INACTIVE_FILE – 非活动文件页簇 LRU 列表。 – LRU_ACTIVE_FILE – 活动文件页簇 LRU 列表。 – LRU_UNEVICTABLE – 不可驱逐页簇的占位符，但是

### 没有实际关联的列表。列表头部被置为毒化值，以避免在 lruvec_init() 中发生不当访问。

```text
• lru_lock – Lock which protects fields in the struct lru_vec object,
typically locked via folio_lruvec_lock_irqsave() and unlocked via
unlock_page_lruvec_irqrestore().
```

- anon_cost – 用于跟踪相对于文件 LRU 回收匿名 LRU 的成本。这使得回收扫描能够在两者之间保持平衡。通过 lru_note_cost() 和 lru_note_cost_folio() 设置。有关详细信息，请参阅第 11.5 节。

<!-- page: 978 -->

- file_cost – 用于跟踪相对于匿名 LRU 回收文件 LRU 的成本。有关更多详细信息，请参阅第 11.5 节。

- nonresident_age – 工作集逻辑使用的非活动驱逐和激活计数器，这超出了本书的范围。由 workingset_age_nonresident() 递增。

- refaults[] – 记录重新缺页异常（refaults）的数量，即页簇被驱逐后又重新缺页异常的次数。用作工作集逻辑的一部分。

- flags – 包含在 enum lruvec_flags 中定义的与 lruvec 相关的标志。目前仅指定了一个标志 – LRUVEC_CONGESTED。内存回收使用此标志来标记存在大量脏文件页簇且被认为已出现拥塞的情况（脏意味着文件后备页簇已被修改但尚未回写到磁盘）。

- pgdat – 指向该节点的 pg_data_t 元数据对象的引用。通常通过 lruvec_pgdat() 获取。

### 11.2.2 lruvec 操作

我们现在已经了解了 lruvec 列表是什么以及页簇如何在其中移动，但它们是如何被添加到、从 LRU 列表中移除以及在 LRU 列表之间移动的呢？

页簇最终通过 lruvec_add_folio() 或 lruvec_add_folio_tail() 添加到 lruvec，并通过 lruvec_del_folio() 移除（内存回收的 isolate_lru_pages() 是一个特殊的例外，稍后讨论）：

```text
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
Listing 11-13: include/linux/mm_inline.h: lruvec_add_folio()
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

```text
123  }
Listing 11-14: include/linux/mm_inline.h: lruvec_add_folio_tail()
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
Listing 11-15: include/linux/mm_inline.h: lruvec_del_folio()
```

### 这些函数中的每一个都使用 folio_lru_list() 来确定特定的页簇应被分配到哪个 LRU 列表：

```text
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
85          VM_BUG_ON_FOLIO(folio_test_active(folio) && folio_test_unevictable(
folio), folio);
86
87          if (folio_test_unevictable(folio))
88                  return LRU_UNEVICTABLE;
89
90          lru = folio_is_file_lru(folio) ? LRU_INACTIVE_FILE : LRU_INACTIVE_ANON
;
91          if (folio_test_active(folio))
92                  lru += LRU_ACTIVE;
93
94          return lru;
95  }
Listing 11-16: include/linux/mm_inline.h: folio_lru_list()
```

### 一切都基于 struct folio 标志，通过 folio_test_xxx() 进行测试（有关这些函数如何工作的详细信息，请参阅第 2 章关于物理内存的内容）：

<!-- page: 980 -->

- folio_test_active() – 测试 PG_active 标志是否已设置 – 当页簇应当被激活（或保持激活状态）时，会设置此页簇标志。如果未设置，则该页簇应存在于非活动列表中。如果同时设置了此标志和 PG_unevictable 标志，则视为错误。

- folio_test_unevictable() – 测试 PG_unevictable 标志是否已设置 – 如果一个驻留在 LRU 中的用户映射页簇永远不应被驱逐，则会设置此页簇标志，例如在 __mlock_page() 或 __mlock_new_page() 中锁定（mlock）页簇时，或者如果页簇已设置 PG_mlocked 标志，或者其映射被标记为不可驱逐（如通过 folio_evictable() 测试所示）。

- folio_is_file_lru() – 测试 PG_swapbacked 标志是否未设置 – 此函数确定页簇是否应放置在文件 LRU 上。如果设置了 PG_swapbacked 页簇标志，表明该页簇有可用的交换后备缓存（因此可以被换出），则被视为匿名页簇；否则被视为文件映射，应放置在文件 LRU 上。

请注意，enum lru_list 类型的设计使得只需将 LRU_ACTIVE 加到值上，即可在非活动 LRU 和活动 LRU 之间进行切换。

当页簇在列表之间移动时，它们会从其中一个列表移除并添加到另一个列表，使用这些基本函数，除了 isolate_lru_pages() 这一特殊情况，它直接执行移动操作（更多细节见下文）。

什么调用了这些函数？主要接口是通过页簇批次（folio batches，也称为 pagevecs），它将页簇批量处理以放置到 LRU 列表或从 LRU 列表中移除。由于这本身就是一个重要主题，我们将在下一节中详细讨论。

与此同时，让我们检查那些与 lruvec_add_folio()、lruvec_add_folio_tail() 和 lruvec_del_folio() 交互的非页簇批次函数：

<!-- page: 981 -->

```text
Compaction Function
isolate_migratepages_block()
Isolation Functions
del_page_from_lru_list()
isolate_lru_page()
lruvec_add_folio()
lruvec_del_folio()
folio_isolate_lru()
release_pages()             __page_cache_release()
move_pages_to_lru()      check_move_unevictable_folios()
Folio Free Functions
isolate_lru_pages()
Reclaim Functions
```

图 11-8：非批量 LRU 函数

请注意，lruvec_add_folio_tail() 完全不被任何非批量方法引用。

有两个遗留的非页簇函数 add_page_to_lru_list() 和 del_page_from_lru_list()，它们分别简单地封装了相关的页簇函数 lruvec_add_folio() 和 lruvec_del_folio()。重要的是，这两个函数都假设 lru_lock 已被持有（只有 lruvec_del_folio() 用于非批量 LRU 操作）。

按类型检查每组不同的函数：

- 内存规整函数 – isolate_migratepages_block() 的工作方式与隔离函数类似，但专门针对一个页块（page block）中的页簇，并隔离其中所有可迁移的页簇。有关在此上下文中“隔离”含义的更多信息，请参阅下文对隔离函数的讨论；有关内存规整（compaction）的一般信息，请参阅内存规整章节。

- 内存回收函数 – 这些函数中的关键例外是 isolate_lru_pages()，因为它直接与 lruvec 列表交互。这很特殊，因为它是内存回收的关键热路径，也是将页簇从 lruvec 移动到内部回收列表的主要函数，这些列表随后用于执行回收操作，由 shrink_inactive_list() 和 shrink_active_list() 调用。调用时假设 lruvec 已被持有。其他与 lruvec 交互的内存回收函数是 move_pages_to_lru() 和 check_move_unevictable_folios()，它们都使用核心的 lruvec_*_folio() 函数来执行其操作。

- 页簇释放函数 – 当页簇被物理释放时（在其引用计数达到零时，通过 put_page_testzero() 测试），如果它们位于 lruvec 上，则需要从 lruvec 中移除。这

![Vector illustrations or tables on PDF page 981](../images/page-0981-vector-snapshot.png)

<!-- page: 982 -->

是通过 release_pages() 或 __page_cache_release() 实现的。这要么发生在页簇批次/pagevec 代码路径上（最终由 folio_batch_release() 或 pagevec_release() 调用，进而调用 release_pages()），要么发生在 folio_put() 或 put_page() 代码路径上（最终调用 __page_cache_release()）。有关更多细节，请参阅第 2 章关于物理内存的内容以及图 2.24。

- 隔离函数 – 操作 lruvec 页簇时的一种相当典型的方法是先将其从 lruvec 中隔离出来，然后再执行所需的操作。这是通过 folio_isolate_lru() 或 isolate_lru_page() 实现的。它们最终调用 lruvec_del_folio() 将页簇从其 lruvec 中拉出。

请注意，上述讨论的大多数操作都是从 lruvec 中移除页簇。当内存回收操作“添加”页簇到列表时，实际上只是更新不可驱逐页簇的统计信息。隔离和页簇释放都是关于移除页簇，而内存回收最多可能将页簇从一个列表移动到另一个列表，而不是在回收时移除它们。

大多数将页簇添加到 lruvec 的操作是使用页簇批次执行的，这在第 11.7 节中进行了讨论。

## 11.3 直接回收

当分配可能发生在的所有内存区的最小水位线（minimum watermark）被突破时，就会发生直接回收。此时，进程会阻塞，直到内存回收释放足够的页，使得我们希望从中进行分配的内存区的最小水位线不再被突破。

由于 __alloc_pages_slowpath() 会在直接回收取得进展期间循环执行，我们只需要确保每次调用 __alloc_pages_direct_reclaim() 时都能取得一些合理的进展（参见清单 11-17）。

我们在图 11-9 中检查直接回收的调用栈。

```text
__alloc_pages_direct_reclaim()
kswapd()
balance_pgdat()
__perform_reclaim()
try_to_free_pages()
kswapd_shrink_node()
do_try_to_free_pages()
shrink_zones()
shrink_node()
```

图 11-9：直接回收代码路径

![Vector illustrations or tables on PDF page 982](../images/page-0982-vector-snapshot.png)

<!-- page: 983 -->

如图 11-9 所示，直接回收是通过 __alloc_pages_direct_reclaim() 调用的，该函数由 __alloc_pages_slowpath() 调用，如清单 11-1 和第 11.1 节所示。

### 我们在清单 11-17 中检查 __alloc_pages_direct_reclaim()（省略了范围外的 PSI 内存压力跟踪）。

```text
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
4779           /*
4780           * If an allocation failed after direct reclaim, it could be because
4781           * pages are pinned on the per-cpu lists or in high alloc reserves.
4782           * Shrink them and try again
4783            */
4784          if (!page && !drained) {
4785                  unreserve_highatomic_pageblock(ac, false);
4786                  drain_all_pages(NULL);
4787                  drained = true;
4788                  goto retry;
4789           }
4790 out:
...
4793          return page;
4794 }
Listing 11-17: mm/page_alloc.c: __alloc_pages_direct_reclaim()
```

我们在 __alloc_pages_direct_reclaim() 中开始将实际的回收工作委托给 __perform_reclaim()（参见清单 11-18），该函数返回一个指示是否取得进展的值。如果没有取得进展，我们简单地退出并返回 NULL。

否则，我们尝试完成分配——如果成功，我们通过 get_page_from_freelist() 返回此页（参见第 2.8.2 节和第二章中的清单 2-55）。

![Vector illustrations or tables on PDF page 983](../images/page-0983-vector-snapshot.png)

<!-- page: 984 -->

如果这失败了，我们尝试取消保留预留的高原子页块（high atomic page block）。这是一个页块（即一个物理上连续的、大小为 pageblock_order 的页簇，预留用于辅助原子上下文中的高阶分配，原子上下文是指内核进程不能睡眠的上下文）。

如果需要采取此操作，随后我们调用 drain_all_pages() 以确保所有每 CPU 页（Per-CPU Pages）都被排空到空闲列表（关于这些的更多细节，参见第二章第 2.7.3 节）。

此时我们已经做了一切能做的事，因此我们在重试 get_page_from_freelist() 操作之前只尝试一次。如果这失败了，我们退出并报告失败。

既然我们将操作的重活委托给了 __perform_reclaim()，我们现在在清单 11-18 中检查它（省略了范围外的 CPU 集、lockdep 和实时调度器逻辑）。

```text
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
Listing 11-18: mm/page_alloc.c: __perform_reclaim()
The __perform_reclaim() function ultimately wraps try_to_free_pages(),
but in addition it invokes memalloc_noreclaim_save() and
memalloc_noreclaim_restore() which set (and clear if not previously set)
the PF_MEMALLOC flag in the current thread’s struct task_struct->flags field.
```

参见第二章第 2.6.7 节以了解有关 memalloc 标志的更多信息，但大体上，这些是每任务（即从用户态的角度看，每线程）的标志，它们全局影响内存分配，直到被清除。

PF_MEMALLOC 标志避免了在执行回收过程中分配内存时发生递归回收（否则这可能导致竞争条件或回收卡住），这在 __alloc_pages_slowpath() 和 __need_reclaim() 中进行了检查。

它还会导致在提供回收所需的任何分配过程中忽略所有水位线，这由 __gfp_pfmemalloc_flags() 检查。

<!-- page: 985 -->

我们在这里封装了 try_to_free_pages() 函数，我们在清单 11-19 中检查它（省略了构建错误检查和跟踪钩子）。

```text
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
3815           };
...
3825           /*
3826           * Do not enter reclaim if fatal signal was delivered while throttled.
3827           * 1 is returned so that the page allocator does not OOM kill at this
3828           * point.
3829            */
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
Listing 11-19: mm/vmscan.c: try_to_free_pages()
```

我们首先建立一个 struct scan_control 对象，并将其贯穿整个回收操作。我们在清单 11-36 和第 11.5 节中检查它。

在这里，我们将要回收的页数设置为 SWAP_CLUSTER_MAX，它等于写入文件系统交换文件（swap file）的页的批处理大小，因此构成了跨回收操作的自然批处理大小（参见第 12.2.3 节和第十二章以了解交换写入磁盘如何工作）。我们指示在回收时可能取消映射内存并进行交换，而是否可以将脏页簇（dirty folios）写入磁盘则由是否启用“笔记本模式”（laptop mode）决定。在此模式下，回收尝试避免写入

<!-- page: 986 -->

磁盘，尽可能避免耗电的旋转磁盘启动（在 SSD 的现代时代，这一点不太相关）。

因此，如果启用了笔记本模式，我们倾向于不写入磁盘，否则我们不会试图减少这一点。

此外，我们将操作的“优先级”设置为 DEF_PRIORITY。该值决定了应该检查多少 LRU 向量（参见第 11.2 节），以移位值表示，默认值为 12。

**注意** 优先级值指定队列长度应右移多少位，因此，如果它等于 12，例如，这意味着队列将向右移位 12 位。这相当于除以 4,096，意味着我们扫描 LRU 向量的 1/4,096 以查找要释放的页簇。随着该值减小，我们扫描的列表部分更多。

我们维护一个优先级，以便内存回收尽可能少地工作以实现回收，只有在较低优先级（即较高的优先级值，导致扫描的页更少）未能提供足够的回收时，才不情愿地扫描更多的页。

我们通过 throttle_direct_reclaim() 函数确定是否应该对直接回收进行脏页写入限速，我们在清单 11-77 中检查该函数。如果是，我们退出，返回 1 表示已取得进展，并允许 __alloc_pages_slowpath() 循环回去再次尝试分配，如有必要则进行直接回收。

否则，我们在通过 do_try_to_free_pages() 执行操作之前，通过 set_task_reclaim_state() 将描述回收状态的状态对象指针分配给当前线程，我们在清单 11-20 中检查该函数（省略了超出范围的延迟统计、cgroup 逻辑和工作集逻辑以及统计更新）。

```text
3567 /*
3568   * This is the main entry point to direct page reclaim.
3569   *
3570   * If a full scan of the inactive list fails to free enough memory then we
3571   * are "out of memory" and something needs to be killed.
3572   *
3573   * If the caller is !__GFP_FS then the probability of a failure is reasonably
3574   * high - the zone may be full of dirty or under-writeback pages, which this
3575   * caller can't do much about.  We kick the writeback threads and take
explicit
3576   * naps in the hope that some of these pages can be written.  But if the
3577   * allocating task holds filesystem locks which prevent writeout this might
not
3578   * work, and the allocation attempt will fail.
3579   *
3580   * returns:     0, if no pages reclaimed
3581   *              else, the number of pages reclaimed
3582   */
3583 static unsigned long do_try_to_free_pages(struct zonelist *zonelist,
3584                                            struct scan_control *sc)
```

<!-- page: 987 -->

```text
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
3609                    /*
3610                   * If we're getting trouble reclaiming, start doing
3611                   * writepage even in laptop mode.
3612                     */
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
3633           }
3634
3635          if (sc->nr_reclaimed)
3636                  return sc->nr_reclaimed;
3637
3638          /* Aborted reclaim to try compaction? don't OOM, then */
3639          if (sc->compaction_ready)
3640                  return 1;
3641
3642           /*
3643           * We make inactive:active ratio decisions based on the node's
3644           * composition of memory, but a restrictive reclaim_idx or a
```

<!-- page: 988 -->

```text
3645           * memory.low cgroup setting can exempt large amounts of
3646           * memory from reclaim. Neither of which are very common, so
3647           * instead of doing costly eligibility calculations of the
3648           * entire cgroup subtree up front, we assume the estimates are
3649           * good, and retry with forcible deactivation if that fails.
3650            */
3651          if (sc->skipped_deactivate) {
3652                  sc->priority = initial_priority;
3653                  sc->force_deactivate = 1;
3654                  sc->skipped_deactivate = 0;
3655                  goto retry;
3656           }
...
3669          return 0;
3670 }
Listing 11-20: mm/vmscan.c: do_try_to_free_pages()
```

在 do_try_to_free_pages() 中，当我们向下遍历优先级时（参见清单 11-19 周围的讨论以了解回收优先级的定义），我们反复尝试释放 SWAP_CLUSTER_MAX 个页，并在每次迭代时委托 shrink_zones() 执行实际的内存回收操作（参见清单 11-21）。

如果回收的页簇数量等于或超过请求回收的数量（即 SWAP_CLUSTER_MAX），则我们已成功完成内存回收，并退出循环。

否则，如果 struct scan_control->compaction_ready 字段由 shrink_zones() 设置，这表明我们应该中止内存回收以尝试内存整理。

参见清单 11-36 和第 11.5 节，以详细检查 struct scan_control 类型。

内存整理超出了本书的范围，但大致上，它通过移动页簇，使得相邻的低阶页簇可以合并，从而获得更高阶的页簇。

如果我们循环足够多次，使得 struct scan_control->priority 降至 DEF_PRIORITY 以下三个或更多级别，则这表明我们在回收内存时遇到了困难，因此即使启用了笔记本模式，我们也应该允许脏页簇的回写。

循环完成后，我们遍历每个可以从中分配的节点，并对每个节点调用 snapshot_refaults()（参见清单 11-38），该函数存储该节点当前的“重新故障”统计信息。参见第 11.5.2 节和清单 11-41 周围的讨论，以了解如何使用此信息。

然后我们检查是否回收了任何页，如果回收了任何页则返回——此时我们已经尽可能多地尝试回收，因此我们成功回收的页数必须足够。

否则，我们重复我们的内存整理检查，以确保当我们只是中止回收以尝试内存整理时，不会错误地指示回收失败。

<!-- page: 989 -->

在此之后，我们考虑另一种情况，即我们跳过了将活动页簇停用（即，将它们从活动 LRU 向量移动到非活动 LRU 向量）。如果是这样，鉴于内存回收没有产生任何结果，值得强制处理此事，无论如何都尝试这样做，并基于此重试操作。

我们在清单 11-21 中检查 do_try_to_free_pages() 调用的关键函数 shrink_zones()（省略了超出范围的 cgroup 和 32 位架构特定逻辑）。

```text
3455 /*
3456   * This is the direct reclaim path, for page-allocating processes.  We only
3457   * try to reclaim pages from zones which will satisfy the caller's allocation
3458   * request.
3459   *
3460   * If a zone is deemed to be full of pinned pages then just give it a light
3461   * scan then give up on it.
3462   */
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
3495                            /*
3496                           * If we already have plenty of memory free for
3497                           * compaction in this zone, don't free any more.
3498                           * Even though compaction is invoked for any
3499                           * non-zero order, only frequent costly order
3500                           * reclamation is disruptive enough to become a
3501                           * noticeable problem, like transparent huge
3502                           * page allocations.
3503                              */
3504                          if (IS_ENABLED(CONFIG_COMPACTION) &&
3505                              sc->order > PAGE_ALLOC_COSTLY_ORDER &&
3506                              compaction_ready(zone, sc)) {
3507                                  sc->compaction_ready = true;
3508                                  continue;
3509                            }
3510
3511                            /*
3512                           * Shrink each node in the zonelist once. If the
```

<!-- page: 990 -->

```text
3513                           * zonelist is ordered by zone (not the default) then
a
3514                           * node may be shrunk multiple times but in that case
3515                           * the user prefers lower zones being preserved.
3516                              */
3517                          if (zone->zone_pgdat == last_pgdat)
3518                                  continue;
...
3545                  if (!first_pgdat)
3546                          first_pgdat = zone->zone_pgdat;
...
3551                  last_pgdat = zone->zone_pgdat;
3552                  shrink_node(zone->zone_pgdat, sc);
3553           }
...
3555          if (first_pgdat)
3556                  consider_reclaim_throttle(first_pgdat, sc);
...
3553 }
Listing 11-21: mm/vmscan.c: shrink_zones()
```

在 `shrink_zones()` 中，我们遍历每个可以从中分配内存的内存区，检查在待分配的页簇的阶数（order）可能从中受益的情况下（即大于 `PAGE_ALLOC_COSTLY_ORDER`），我们是否能够执行内存规整（compaction），然后标记 `struct scan_control->compaction_ready` 字段，以指示调用函数应尝试执行内存规整而非内存回收，并继续循环以检查下一个内存区。

我们实际上是按节点（node）执行内存回收的，因此，当我们发现一个符合内存回收条件的内存区时，只有当它属于与之前不同的节点时，我们才会启动内存回收。

正如注释所暗示的那样，内存区列表（zonelist）的排序通常意味着每个节点只会被考虑一次，但如果 zonelist 的排序发生了变化，这可能导致节点被多次缩减——然而，如果 zonelist 已被如此修改，这应该符合用户的要求（有关节点、内存区和 zonelist 的更多信息，请参见第 2.4 节）。

最终，我们调用 `shrink_node()` 来执行内存回收。这是直接回收和间接回收（indirect reclaim）共用的核心内存回收路径，因此我们在第 11.5 节和清单 11-40 中对此进行了考察。

对于每次迭代中遇到的第一个节点，我们还通过 `consider_reclaim_throttle()` 确定是否应执行内存回收限速（reclaim throttle），这是一个我们在第 11.6 节中讨论的主题，并在清单 11-74 中考察了该函数。

<!-- page: 991 -->

## 11.4 间接回收

间接回收（Indirect Reclaim）是作为后台任务执行的内存回收，它使用每节点（per-node）内核线程实现，该线程等待被唤醒以应对需求（例如，当分配导致某个内存区低于低水位线（low water mark）时，在 `__alloc_pages_slowpath()` 中，参见清单 11-2 中描述的该函数部分）。

这些间接回收进程也被称为 kswapd，并据此命名，后缀为它们执行内存回收的节点编号（例如，如果一个 kswapd 线程在节点 0 上执行回收，它将显示为 [kswapd0]）。

我们可以在图 11-10 中看到间接回收操作的代码路径，该路径从 `kswapd()` 函数开始（参见清单 11-26），该函数在第 11.4.2 节中描述的内核线程中执行。

我们将在第 11.4.1 节中考察该内核线程是如何初始化和执行的。

```text
__alloc_pages_direct_reclaim()
kswapd()
balance_pgdat()
__perform_reclaim()
try_to_free_pages()
kswapd_shrink_node()
do_try_to_free_pages()
shrink_zones()
shrink_node()
```

图 11-10: 间接回收代码路径

### 11.4.1 初始化

内核线程在 kswapd_init() 中初始化，我们在清单 11-22 中对其进行考察。

```text
4672 static int __init kswapd_init(void)
4673 {
4674          int nid;
4675
4676          swap_setup();
4677          for_each_node_state(nid, N_MEMORY)
4678                  kswapd_run(nid);
4679          return 0;
4680 }
Listing 11-22: mm/vmscan.c: kswapd_init()
```

![Vector illustrations or tables on PDF page 991](../images/page-0991-vector-snapshot.png)

<!-- page: 992 -->

kswapd_init() 函数通过 swap_setup() 初始化交换空间（参见第 12.3.4 节中的清单 12-46 以及第 12 章），然后遍历所有附加了内存的节点，并对每个节点运行 kswapd_run()，我们在清单 11-23 中对其进行考察。

```text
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
4655           }
4656 }
Listing 11-23: mm/vmscan.c: kswapd_run()
```

kswapd_run() 函数导致 kswapd() 作为内核线程被调用，并将类型为 struct task_struct 的内核线程任务放置在节点的 struct pglist_data->kswapd 字段中。

如果此操作在初始化启动时失败，我们将导致内核 oops，这将导致内核完全无法启动。此函数也可能在热插拔操作期间被调用，但对此的讨论超出了本书的范围。

通常，kswapd 进程由 wake_all_kswapds() 函数唤醒，而 __alloc_pages_slowpath()（参见清单 11-2）在内存区低于低水位线时调用该函数以唤醒间接回收。我们在清单 11-24 中考察此函数。

```text
4796 static void wake_all_kswapds(unsigned int order, gfp_t gfp_mask,
4797                               const struct alloc_context *ac)
4798 {
4799          struct zoneref *z;
4800          struct zone *zone;
4801          pg_data_t *last_pgdat = NULL;
4802          enum zone_type highest_zoneidx = ac->highest_zoneidx;
4803
4804          for_each_zone_zonelist_nodemask(zone, z, ac->zonelist, highest_zoneidx
,
4805                                          ac->nodemask) {
4806                  if (!managed_zone(zone))
4807                          continue;
4808                  if (last_pgdat != zone->zone_pgdat) {
```

<!-- page: 993 -->

```text
4809                          wakeup_kswapd(zone, gfp_mask, order, highest_zoneidx);
4810                          last_pgdat = zone->zone_pgdat;
4811                    }
4812           }
4813 }
Listing 11-24: mm/page_alloc.c: wake_all_kswapds()
```

我们遍历分配可能使用的每个内存区，使用 managed_zone() 确保每个内存区在其范围内都有由伙伴分配器管理的页，并为这些节点中的每一个调用 wakeup_kswapd()。我们在清单 11-25 中考察此函数（省略了超出范围的 cgroup 逻辑和跟踪钩子）。

```text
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
4583                    /*
4584                   * There may be plenty of free memory available, but it's too
4585                   * fragmented for high-order allocations.  Wake up kcompactd
4586                   * and rely on compaction_suitable() to determine if it's
4587                   * needed.  If it fails, it will defer subsequent attempts to
4588                   * ratelimit its work.
4589                     */
4590                  if (!(gfp_flags & __GFP_DIRECT_RECLAIM))
4591                          wakeup_kcompactd(pgdat, order, highest_zoneidx);
4592                  return;
```

<!-- page: 994 -->

```text
4593           }
...
4597          wake_up_interruptible(&pgdat->kswapd_wait);
4598 }
Listing 11-25: mm/vmscan.c: wakeup_kswapd()
```

wakeup_kswapd() 函数首先再次断言该内存区包含由伙伴分配器管理的页（有关节点和内存区的更多信息，请参见第 2 章第 2.4 节），通过 managed_zone() 实现。

然后，它更新描述该节点（类型别名为 pg_data_t）的 struct pglist_data 元数据对象中的各种节点统计信息。

我们将提交给间接回收的最高内存区索引存储在 struct pglist_data->kswapd_highest_zoneidx 中，并将最高阶数存储在 struct pglist_data->order 中。

然后，我们检查 struct pglist_data->kswapd_wait 等待队列当前是否处于活动状态，即 kswapd 是否正在睡眠等待被唤醒。如果没有，则我们没有能力唤醒间接回收线程，因此中止。

等待队列是内核允许线程等待特定事件发生的一种机制，在此情况下，kswapd 等待被唤醒。

然后，我们考虑一种边缘情况——我们在 struct pglist_data->kswapd_failures 中跟踪 kswapd 未能回收内存的次数。一旦此次数达到或超过 MAX_RECLAIM_RETRIES（硬编码为 16 次尝试），进一步的间接回收尝试很可能徒劳无功，我们需要将该节点留给直接回收，而不是间接回收。

此外，我们还考虑节点处于平衡状态的情况，即已达到或超过其高水位线，并且不受内存区提升的影响（有关节点、内存区和内存区提升的更多信息，请参见第 2 章第 2.4 节）。

在这种情况下，我们不应该处于调用 kswapd 的状态。如果我们仍然处于这种状态，要么唤醒是虚假的，要么间接回收无法解决问题，因此我们必须中止间接回收尝试。

如果此分配不允许直接回收，如指定的 Get Free Pages (GFP) 标志掩码中缺少 __GFP_DIRECT_RECLAIM 标志所示（有关 GFP 标志的更多信息，请参见第 2 章第 2.6 节），则我们尝试唤醒压缩进程 kcompactd 以执行压缩。

压缩是内核移动内存以允许低阶页簇合并为高阶页簇，从而为分配提供高阶页簇的过程。此主题超出了本书的范围。

最后，如果没有阻止间接回收开始的情况，我们就将其唤醒。

### 11.4.2 kswapd 线程

kswapd() 函数（参见清单 11-26）实现了间接回收（indirect reclaim）机制，这是 kswapd 内核线程为每个 NUMA 节点运行的逻辑。我们在图 11-10 中可以看到，这会触发内存回收，最终调用核心回收函数 shrink_node()（参见第 11.5 节中的清单 11-40）。

![Vector illustrations or tables on PDF page 994](../images/page-0994-vector-snapshot.png)

<!-- page: 995 -->

我们在清单 11-26 中考察间接回收内核线程函数 kswapd()（省略了超出作用域的任务冻结逻辑和跟踪钩子）。

```text
4456 /*
4457   * The background pageout daemon, started as a kernel thread
4458   * from the init process.
4459   *
4460   * This basically trickles out pages so that we have _some_
4461   * free memory available even if there is no other activity
4462   * that frees anything up. This is needed for things like routing
4463   * etc, where we otherwise might have all activity going on in
4464   * asynchronous contexts that cannot page things out.
4465   *
4466   * If there are applications that are active memory-allocators
4467   * (most normal use), this basically shouldn't matter.
4468   */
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
4480           /*
4481           * Tell the memory management that we're a "memory allocator",
4482           * and that if we need more memory we should get access to it
4483           * regardless (see "__alloc_pages()"). "kswapd" should
4484           * never get caught in the normal page freeing logic.
4485            *
4486           * (Kswapd normally doesn't need memory anyway, but sometimes
4487           * you need a small amount of memory in order to be able to
4488           * page out something else, and this flag essentially protects
4489           * us from recursively trying to free more memory as we're
4490           * trying to free the first piece of memory in the first place).
4491            */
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

```text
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
4527                    /*
4528                   * Reclaim begins at the requested order but if a high-order
4529                   * reclaim fails then kswapd falls back to reclaiming for
4530                   * order-0. If that happens, kswapd will consider sleeping
4531                   * for the order it finished reclaiming at (reclaim_order)
4532                   * but kcompactd is woken to compact for the original
4533                   * request (alloc_order).
4534                     */
...
4537                  reclaim_order = balance_pgdat(pgdat, alloc_order,
4538                                                       highest_zoneidx);
4539                  if (reclaim_order < alloc_order)
4540                          goto kswapd_try_sleep;
4541           }
4542
4543          tsk->flags &= ~(PF_MEMALLOC | PF_KSWAPD);
4544
4545          return 0;
4546 }
Listing 11-26: mm/vmscan.c: kswapd()
```

我们首先设置各种初始局部变量，并将 kswapd 线程限制在与该节点相同的 CPU 上（如果存在此类限制）。特别需要注意的是，我们默认从最高的可能内存区开始分配。

然后，我们应用一些特定的任务内存分配标志——PF_MEMALLOC 和 PF_KSWAPD。前者防止进入内存回收流程，并允许使用所有内存保留区。后者将此进程标记为 kswapd 进程，这在多处通过 current_is_kswapd() 进行检查。

<!-- page: 997 -->

接着，我们重置与 kswapd 相关的各种节点字段：struct pglist_data->kswapd_order，它存储触发当前间接回收的分配阶数；struct pglist_data->kswapd_highest_zoneidx，它存储最高的内存区索引（我们在这里将其设置为无效值，稍后我们将讨论原因）；以及 struct pglist_data->nr_writeback_throttled，它跟踪回写限速发生的频率。

然后，我们进入主循环——这首先读取触发 kswapd 唤醒的最后一次分配阶数，以及我们通过 kswapd_highest_zoneidx() 确定的最高内存区索引，我们在清单 11-27 中考察该函数。

```text
4357 /*
4358   * The pgdat->kswapd_highest_zoneidx is used to pass the highest zone index to
4359   * be reclaimed by kswapd from the waker. If the value is MAX_NR_ZONES which
is
4360   * not a valid index then either kswapd runs for first time or kswapd couldn't
4361   * sleep after previous reclaim attempt (node is still unbalanced). In that
4362   * case return the zone index of the previous kswapd reclaim cycle.
4363   */
4364 static enum zone_type kswapd_highest_zoneidx(pg_data_t *pgdat,
4365                                             enum zone_type prev_highest_zoneidx
)
4366 {
4367          enum zone_type curr_idx = READ_ONCE(pgdat->kswapd_highest_zoneidx);
4368
4369          return curr_idx == MAX_NR_ZONES ? prev_highest_zoneidx : curr_idx;
4370 }
Listing 11-27: mm/vmscan.c: kswapd_highest_zoneidx()
```

关于 kswapd_highest_zoneidx() 需要注意的是，如果 struct pglist_data->kswapd_highest_zoneidx 字段被设置为 MAX_NR_ZONES，则我们将其重置为之前的最高内存区索引，而在 kswapd() 中，对于第一次调用，该值被设置为最大有效内存区，即 MAX_NR_ZONES - 1。

然后，我们调用 kswapd_try_to_sleep()，等待 kswapd 被唤醒以进行回收。我们稍后将在清单 11-28 中考察此函数。

我们读取这些字段，然后立即重置它们。接着，我们通过标准的 kthread_should_stop() 函数检查内核线程是否应该终止，然后通过 balance_pgdat() 函数执行实际的内存回收，我们在清单 11-32 中考察该函数。

根据注释，balance_pgdat() 返回回收完成的阶数（这可能已被重置为较低的阶数，例如 order-0）。如果发生了这种情况，我们不会简单地循环并重置分配阶数，而是直接跳转到调用 kswapd_try_to_sleep()，这将导致在原始分配阶数上执行内存规整，并且，如果我们上次完成回收的阶数高于刚刚设置的阶数，则考虑在较高的阶数上进行回收（参见 kswapd_try_to_sleep() 中的逻辑和清单 11-28，以了解如何确定这一点）。

<!-- page: 998 -->

最后，如果循环确实终止，我们将清除任务的 PF_MEMALLOC 和 PF_KSWAPD 标志，因为该线程不再用于 kswapd 目的，并且即将被终止。

### 11.4.3 kswapd 睡眠

间接回收操作的一个关键部分是睡眠，直到我们有工作要做。我们使用 kswapd_try_to_sleep() 进行等待，我们在清单 11-28 中检查该函数（省略了跟踪钩子）。

```text
4372 static void kswapd_try_to_sleep(pg_data_t *pgdat, int alloc_order, int
reclaim_order,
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
4383           /*
4384           * Try to sleep for a short interval. Note that kcompactd will only be
4385           * woken if it is possible to sleep for a short interval. This is
4386           * deliberate on the assumption that if reclaim cannot keep an
4387           * eligible zone balanced that it's also unlikely that compaction will
4388           * succeed.
4389            */
4390          if (prepare_kswapd_sleep(pgdat, reclaim_order, highest_zoneidx)) {
4391                    /*
4392                   * Compaction records what page blocks it recently failed to
4393                   * isolate pages from and skips them in the future scanning.
4394                   * When kswapd is going to sleep, it is reasonable to assume
4395                   * that pages and compaction may succeed so reset the cache.
4396                     */
4397                  reset_isolation_suitable(pgdat);
4398
4399                    /*
4400                   * We have freed the memory, now we should compact it to make
4401                   * allocation of the requested order possible.
4402                     */
4403                  wakeup_kcompactd(pgdat, alloc_order, highest_zoneidx);
4404
4405                  remaining = schedule_timeout(HZ/10);
4406
4407                    /*
4408                   * If woken prematurely then reset kswapd_highest_zoneidx and
```

<!-- page: 999 -->

```text
4409                   * order. The values will either be from a wakeup request or
4410                   * the previous request that slept prematurely.
4411                     */
4412                  if (remaining) {
4413                          WRITE_ONCE(pgdat->kswapd_highest_zoneidx,
4414                                          kswapd_highest_zoneidx(pgdat,
4415                                                                highest_zoneidx));
4416
4417                          if (READ_ONCE(pgdat->kswapd_order) < reclaim_order)
4418                                  WRITE_ONCE(pgdat->kswapd_order, reclaim_order)
;
4419                    }
4420
4421                  finish_wait(&pgdat->kswapd_wait, &wait);
4422                  prepare_to_wait(&pgdat->kswapd_wait, &wait, TASK_INTERRUPTIBLE
);
4423           }
Listing 11-28: mm/vmscan.c: kswapd_try_to_sleep() Short sleep
```

我们通过 DEFINE_WAIT() 声明一个等待队列项来开始 kswapd_try_to_sleep()。这就是我们将添加到等待队列 struct pglist_data->kswapd_wait 中的内容，以便在有回收任务需要执行时被唤醒。

关于等待队列的讨论超出了本书的范围，但它们大致是一种让线程等待事件发生并在期间睡眠的手段。

然后我们检查任务是否正在被冻结（对此的讨论超出了本书的范围），或者内核线程是否应该被终止，在这两种情况下，我们必须提前退出。

然后我们通过 prepare_to_wait() 将等待队列项 wait 添加到 struct pglist_data->kswapd_wait 等待队列中，该函数还将当前线程的状态设置为可中断睡眠。当任务被调度时，它将进入此状态，直到等待队列唤醒它。

我们通过 prepare_kswapd_sleep() 确定是否需要睡眠，我们稍后将在清单 11-30 中检查该函数。

如果我们需要睡眠，那么我们首先尝试进行短暂的睡眠，以便我们可以检测是否被快速唤醒。

如果我们需要睡眠，那么首先，我们通过 reset_isolation_suitable() 重置整理状态，这会释放一些内存，并尝试唤醒整理内核线程 kcompactd，以潜在地释放一些额外的内存。

我们通过 schedule_timeout() 进行睡眠，指定我们睡眠 0.1 秒（以 jiffies 为单位指定，这是内核内部的时间度量单位）。

使用此函数意味着我们指定了一个超时，因此我们可以检测是否达到了该超时。

如果是这样，这可能表明我们在一次失败的高阶回收尝试后过早地睡眠了，因此我们必须小心，不要过早地降低我们尝试回收的页簇的阶数。因此，我们重置我们检查的最高内存区，以防它通过 kswapd_highest_zoneidx() 被重置为 MAX_NR_ZONES（参见清单 11-27），并选择先前回收阶数和新建立的阶数中的最大值。

<!-- page: 1000 -->

在我们执行了这次初始的睡眠尝试后，我们通过 finish_wait() 从等待队列中移除等待项，并通过 prepare_to_wait() 重置它，以便再次准备睡眠。

### 然后我们考虑更长的睡眠，如清单 11-29 所示。

```text
4425           /*
4426           * After a short sleep, check if it was a premature sleep. If not,
then
4427           * go fully to sleep until explicitly woken up.
4428            */
4429          if (!remaining &&
4430              prepare_kswapd_sleep(pgdat, reclaim_order, highest_zoneidx)) {
...
4433                    /*
4434                   * vmstat counters are not perfectly accurate and the
estimated
4435                   * value for counters such as NR_FREE_PAGES can deviate from
the
4436                   * true value by nr_online_cpus * threshold. To avoid the zone
4437                   * watermarks being breached while under pressure, we reduce
the
4438                   * per-cpu vmstat threshold while kswapd is awake and restore
4439                   * them before going back to sleep.
4440                     */
4441                  set_pgdat_percpu_threshold(pgdat, calculate_normal_threshold);
4442
4443                  if (!kthread_should_stop())
4444                          schedule();
4445
4446                  set_pgdat_percpu_threshold(pgdat, calculate_pressure_threshold
);
4447          } else {
4448                  if (remaining)
4449                          count_vm_event(KSWAPD_LOW_WMARK_HIT_QUICKLY);
4450                    else
4451                          count_vm_event(KSWAPD_HIGH_WMARK_HIT_QUICKLY);
4452           }
4453          finish_wait(&pgdat->kswapd_wait, &wait);
4454 }
Listing 11-29: mm/vmscan.c: kswapd_try_to_sleep() Long Sleep
```

### 我们在清单 11-29 中检查了 kswapd_try_to_sleep() 中考虑执行长期睡眠的部分。

<!-- page: 1001 -->

只有当先前尝试的短睡眠没有导致提前唤醒时，我们才会执行更长的睡眠，这由 remaining 等于零来指示，即之前的调度尝试已经超时。在立即进入睡眠之前，我们还会再次检查 prepare_kswapd_sleep()（参见清单 11-30）。

请注意，根据注释，我们更新了用于评估该节点内存回收决策的 NR_FREE_PAGES 内存区统计信息的阈值。

这是因为，出于扩展性目的，我们在每 CPU 列表中批量处理统计数据，并定期刷新它们。然而在这种情况下，使这些统计数据更加准确至关重要，以避免在 kswapd 睡眠期间意外突破水位线。

这些细节超出了本书的范围，因此我们不会详细检查它们。

schedule() 函数使调度器应用由 prepare_to_wait() 设置的 TASK_INTERRUPTIBLE 状态，即无限期地进入可中断睡眠，直到通过等待队列从该睡眠中唤醒。

因此，这表明 kswapd 进入无限期睡眠，直到某事唤醒它，这是期望的行为。

一旦被唤醒，该节点的统计阈值将被恢复，并通过 finish_wait() 清除等待队列。

此时，睡眠逻辑结束，任何相关的 kswapd 睡眠都将发生。

我们现在检查清单 11-30 中的关键函数 prepare_kswapd_sleep()。

```text
4021 /*
4022   * Prepare kswapd for sleeping. This verifies that there are no processes
4023   * waiting in throttle_direct_reclaim() and that watermarks have been met.
4024   *
4025   * Returns true if kswapd is ready to sleep
4026   */
4027 static bool prepare_kswapd_sleep(pg_data_t *pgdat, int order,
4028                                  int highest_zoneidx)
4029 {
4030           /*
4031           * The throttled processes are normally woken up in balance_pgdat() as
4032           * soon as allow_direct_reclaim() is true. But there is a potential
4033           * race between when kswapd checks the watermarks and a process gets
4034           * throttled. There is also a potential race if processes get
4035           * throttled, kswapd wakes, a large process exits thereby balancing
the
4036           * zones, which causes kswapd to exit balance_pgdat() before reaching
4037           * the wake up checks. If kswapd is going to sleep, no process should
4038           * be sleeping on pfmemalloc_wait, so wake them now if necessary. If
4039           * the wake up is premature, processes will wake kswapd and get
4040           * throttled again. The difference from wake ups in balance_pgdat() is
4041           * that here we are under prepare_to_wait().
4042            */
4043          if (waitqueue_active(&pgdat->pfmemalloc_wait))
```

<!-- page: 1002 -->

```text
4044                  wake_up_all(&pgdat->pfmemalloc_wait);
4045
4046          /* Hopeless node, leave it to direct reclaim */
4047          if (pgdat->kswapd_failures >= MAX_RECLAIM_RETRIES)
4048                  return true;
4049
4050          if (pgdat_balanced(pgdat, order, highest_zoneidx)) {
4051                  clear_pgdat_congested(pgdat);
4052                  return true;
4053           }
4054
4055          return false;
4056 }
Listing 11-30: mm/vmscan.c: prepare_kswapd_sleep()
```

prepare_kswapd_sleep() 函数的任务是确定 kswapd 是否无事可做，或者它是否无法帮助缓解内存压力。

它首先确保没有直接回收正在睡眠并等待 kswapd 改善状况，因为既然我们很可能即将进入睡眠，我们就不会去改善状况。

即使我们当前不进入睡眠，这所能达到的最坏结果也只是导致直接回收再次被限速，并尝试再次唤醒 kswapd。

有关直接回收限速的更多信息，请参见第 11.6.2 节。在此之后，我们检查该节点失败的 kswapd 尝试次数，即 struct pglist_data->kswapd_failures 是否等于或超过最大值 MAX_RECLAIM_RETRIES（硬编码为 16 次尝试）。

如果是这样，那么 kswapd 无法做任何事情来帮助，因此我们不妨进入睡眠，将工作留给直接回收。

否则，我们通过 pgdat_balanced() 函数确定该节点是否“平衡”，我们在第 11.4.4 节的清单 11-31 中检查了该函数。参见第 11.4.4 节中关于平衡节点含义的解释，但最终我们将其理解为表明 kswapd 无事可做，在这种情况下我们应该进入睡眠。此外，我们通过 clear_pgdat_congested() 清除指示该节点周围存在显著回收拥塞的标志，因为平衡且因此不需要回收意味着它不可能拥塞。

如果节点不平衡，则我们指示不应发生睡眠，因此间接回收应开始。

### 11.4.4 节点平衡

间接回收（indirect reclaim）的最终目的是平衡执行该操作的节点。

所谓平衡一个节点，仅仅意味着在考虑

<!-- page: 1003 -->

### 低内存保留，详见第 2.4.1 节中关于此的详细信息）等于或超过高水位线。

### 这在 pgdat_balanced() 中进行检查，我们在清单 11-31 中对其进行考察（省略了超出范围的 NUMA 平衡逻辑）。

```text
3972 /*
3973   * Returns true if there is an eligible zone balanced for the request order
3974   * and highest_zoneidx
3975   */
3976 static bool pgdat_balanced(pg_data_t *pgdat, int order, int highest_zoneidx)
3977 {
3978          int i;
3979          unsigned long mark = -1;
3980          struct zone *zone;
3981
3982           /*
3983           * Check watermarks bottom-up as lower zones are more likely to
3984           * meet watermarks.
3985            */
3986          for (i = 0; i <= highest_zoneidx; i++) {
3987                  zone = pgdat->node_zones + i;
3988
3989                  if (!managed_zone(zone))
3990                          continue;
...
3995                          mark = high_wmark_pages(zone);
3996                  if (zone_watermark_ok_safe(zone, order, mark, highest_zoneidx)
)
3997                          return true;
3998           }
3999
4000           /*
4001           * If a node has no managed zone within highest_zoneidx, it does not
4002           * need balancing by definition. This can happen if a zone-restricted
4003           * allocation tries to wake a remote kswapd.
4004            */
4005          if (mark == -1)
4006                  return true;
4007
4008          return false;
4009 }
Listing 11-31: mm/vmscan.c: pgdat_balanced()
```

pgdat_balanced() 函数自底向上遍历节点中的内存区，检查至少有一个内存区的空闲页等于或超过高水位线。

<!-- page: 1004 -->

我们跳过任何不管理由伙伴分配器控制的页的内存区，这通过 `managed_zone()` 进行测试，然后通过 `high_wmark_pages()` 获取该内存区的高水位线（high watermark）值。

这通过 `zone_watermark_ok_safe()` 针对指定阶（order）的内存区进行检查，该函数最终会调用 `__zone_watermark_ok()`（参见第 2.8.2 节中的清单 2-59 以及第 2 章）。

如果没有内存区可以被检查，则我们平凡地成功；否则，如果没有内存区拥有足够的空闲页，我们指示失败。

现在我们已经研究了如何确定一个节点是否平衡，我们可以继续研究间接回收（indirect reclaim）的下一阶段（如图 11-10 所示），即通过 `balance_pgdat()` 对节点进行平衡，我们从清单 11-32 开始研究（省略了超出范围的 PSI 内存压力钩子、lockdep 钩子、cgroup、进程冻结、工作集和缓冲区头溢出逻辑）。

```text
4133 /*
4134   * For kswapd, balance_pgdat() will reclaim pages across a node from zones
4135   * that are eligible for use by the caller until at least one zone is
4136   * balanced.
4137   *
4138   * Returns the order kswapd finished reclaiming at.
4139   *
4140   * kswapd scans the zones in the highmem->normal->dma direction.  It skips
4141   * zones which have free_pages > high_wmark_pages(zone), but once a zone is
4142   * found to have free_pages <= high_wmark_pages(zone), any page in that zone
4143   * or lower is eligible for reclaim until at least one usable zone is
4144   * balanced.
4145   */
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
4160           };
4161
4162          set_task_reclaim_state(current, &sc.reclaim_state);
...
4166          count_vm_event(PAGEOUTRUN);
4167
4168           /*
```

![PDF 第 1004 页上的矢量插图或表格](../images/page-1004-vector-snapshot.png)

<!-- page: 1005 -->

```text
4169           * Account for the reclaim boost. Note that the zone boost is left in
4170           * place so that parallel allocations that are near the watermark will
4171           * stall or direct reclaim until kswapd is finished.
4172            */
4173          nr_boost_reclaim = 0;
4174          for (i = 0; i <= highest_zoneidx; i++) {
4175                  zone = pgdat->node_zones + i;
4176                  if (!managed_zone(zone))
4177                          continue;
4178
4179                  nr_boost_reclaim += zone->watermark_boost;
4180                  zone_boosts[i] = zone->watermark_boost;
4181           }
4182          boosted = nr_boost_reclaim;
Listing 11-32: mm/vmscan.c: balance_pgdat() Zone Boost
```

我们首先通过初始化状态来开始 balance_pgdat()，并将 struct task_struct->rs 字段设置为指向新初始化的 struct reclaim_state 对象的指针，该对象位于 struct scan_control.reclaim_state 字段中。

struct reclaim_state 字段目前用于跟踪由 slab 执行的内存回收量。内核 slab 分配超出了本书的范围，但大体上，它是内核允许进行高效的小于页大小的分配（即内核中的 malloc()）的机制。

由 slab 分配的对象也可以维护在缓存中以提高效率，这些缓存可以在内存回收期间被缩小以释放内存，这里测量的就是这种情况。

接下来，我们通过 PAGEOUTRUN 事件值注册间接内存回收正在发生。

然后，我们测量节点内已提升（boosted）的内存区，将提升的页数聚合到 nr_boost_reclaim 中，并将每个内存区的提升量存储在本地数组 zone_boosts 中。

当发生迁移类型碎片化时，会执行内存区提升，这会给每个水位线增加一个设定系数。

我们在第 2.5 节和第 2 章中讨论了迁移类型，但大体上，这是物理内存页的一个属性，它决定了内存是否可移动，从而我们可以将可移动内存与不可移动内存（即用于内核分配的内存）分开维护，以避免因可移动内存与不可移动内存交错而导致碎片化，进而导致无法释放高阶页簇。

然而，在无法找到所需迁移类型的内存的情况下，我们会从其他迁移类型的页块（page block）中“窃取”内存（这同样在第 2 章中涵盖，但大体上，页块是物理上连续的内存块，其阶数为 pageblock_order，在 x86-64 上为 9 阶）。

这在 steal_suitable_fallback() 中执行（参见第 2 章中的清单 2-68 和第 2.8.6 节）。如果发生这种情况，我们希望确保尽快修复碎片化，并通过增加每个水位线来实现

<!-- page: 1006 -->

### 在 boost_watermark() 中按固定数量的页，每次最多增加一个页块大小。

当我们这样做时，我们主动在 rmqueue() 中的物理页分配时唤醒该节点的 kswapd（参见第 2.8.3 节中的清单 2-60 和第 2 章）。

我们这样做是为了防止迁移类型页块的进一步污染，从而减少由此产生的碎片化。

如果节点是平衡的，因此否则不需要内存回收，我们将使用在此过程中收集的信息来确定是否应执行间接回收以释放内存，从而专门避免进一步的迁移类型窃取。

### 如果节点不平衡，则我们忽略内存区提升并按正常方式回收。

### 建立此状态后，我们继续执行清单 11-33 中探讨的回收操作。

```text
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
4216                    /*
4217                   * If the pgdat is imbalanced then ignore boosting and
preserve
4218                   * the watermarks for a later time and restart. Note that the
4219                   * zone watermarks will be still reset at the end of balancing
4220                   * on the grounds that the normal reclaim should be enough to
4221                   * re-evaluate if boosting is required when kswapd next wakes.
4222                     */
4223                  balanced = pgdat_balanced(pgdat, sc.order, highest_zoneidx);
4224                  if (!balanced && nr_boost_reclaim) {
4225                          nr_boost_reclaim = 0;
4226                          goto restart;
4227                    }
4228
4229                    /*
4230                   * If boosting is not active then only reclaim if there are no
4231                   * eligible zones. Note that sc.reclaim_idx is not used as
4232                   * buffer_heads_over_limit may have adjusted it.
4233                     */
4234                  if (!nr_boost_reclaim && balanced)
4235                          goto out;
4236
```

<!-- page: 1007 -->

```text
4237                  /* Limit the priority of boosting to avoid reclaim writeback
*/
4238                  if (nr_boost_reclaim && sc.priority == DEF_PRIORITY - 2)
4239                          raise_priority = false;
4240
4241                    /*
4242                   * Do not writeback or swap pages for boosted reclaim. The
4243                   * intent is to relieve pressure not issue sub-optimal IO
4244                   * from reclaim context. If no pages are reclaimed, the
4245                   * reclaim will be aborted.
4246                     */
4247                  sc.may_writepage = !laptop_mode && !nr_boost_reclaim;
4248                  sc.may_swap = !nr_boost_reclaim;
4249
4250                    /*
4251                   * Do some background aging of the anon list, to give
4252                   * pages a chance to be referenced before reclaiming. All
4253                   * pages are rotated regardless of classzone as this is
4254                   * about consistent aging.
4255                     */
4256                  age_active_anon(pgdat, &sc);
4257
4258                    /*
4259                   * If we're getting trouble reclaiming, start doing writepage
4260                   * even in laptop mode.
4261                     */
4262                  if (sc.priority < DEF_PRIORITY - 2)
4263                          sc.may_writepage = 1;
...
4272                    /*
4273                   * There should be no need to raise the scanning priority if
4274                   * enough pages are already being scanned that that high
4275                   * watermark would be met at 100% efficiency.
4276                     */
4277                  if (kswapd_shrink_node(pgdat, &sc))
4278                          raise_priority = false;
4279
4280                    /*
4281                   * If the low watermark is met there is no need for processes
4282                   * to be throttled on pfmemalloc_wait as they should not be
4283                   * able to safely make forward progress. Wake them
4284                     */
4285                  if (waitqueue_active(&pgdat->pfmemalloc_wait) &&
4286                                  allow_direct_reclaim(pgdat))
4287                          wake_up_all(&pgdat->pfmemalloc_wait);
4288
4289                  /* Check if kswapd should be suspending */
```

<!-- page: 1008 -->

```text
...
4293                  if (ret || kthread_should_stop())
4294                          break;
4295
4296                    /*
4297                   * Raise priority if scanning rate is too low or there was no
4298                   * progress in reclaiming pages
4299                     */
4300                  nr_reclaimed = sc.nr_reclaimed - nr_reclaimed;
4301                  nr_boost_reclaim -= min(nr_boost_reclaim, nr_reclaimed);
4302
4303                    /*
4304                   * If reclaim made no progress for a boost, stop reclaim as
4305                   * IO cannot be queued and it could be an infinite loop in
4306                   * extreme circumstances.
4307                     */
4308                  if (nr_boost_reclaim && !nr_reclaimed)
4309                          break;
4310
4311                  if (raise_priority || !nr_reclaimed)
4312                            sc.priority--;
4313          } while (sc.priority >= 1);
Listing 11-33: mm/vmscan.c: balance_pgdat() Core Reclaim
```

我们首先通过 set_reclaim_active() 将包括最高分配内存区在内的所有内存区标记为 ZONE_RECLAIM_ACTIVE 标志。

这记录了每个我们可能从中分配的内存区正在发生间接回收，以便我们可以在内核的其他部分跟踪此状态。

我们将 struct scan_control->priority 字段设置为 DEF_PRIORITY。这表明在执行内存回收时我们应该检查多少 LRU 向量（表示为移位值，因此硬编码为 12 的 DEF_PRIORITY 意味着我们应该检查 lru_vec_size >> 12 个页簇）。

然后我们进入核心回收循环。我们反复尝试对该节点进行回收，如果未回收任何页或 raise_priority 被清除，则逐渐提高优先级（这在每次循环中重置为 true，并且仅在回收清除的页足够多以至于我们即将退出循环，或者内存区提升回收持续经过太多优先级级别时才被清除。当我们遇到这两种情况时，我们将分别探讨它们）。

我们首先通过 pgdat_balanced() 评估节点是否平衡（参见清单 11-31）。

如清单 11-32 下方的讨论中所述，我们将内存区提升视为一种独立的间接回收模式——我们仅在节点已经平衡时才执行内存区提升特定的逻辑，如果是这种情况，则将 nr_boost_reclaim 重置为零并重启循环。

另一方面，如果 pgdat_balanced() 表明节点是平衡的，并且没有需要考虑的内存区提升，那么我们就达到了目标并退出循环。

<!-- page: 1009 -->

循环中其余的逻辑适用于节点不平衡或正在考虑内存区提升的情况。

在我们处于内存区提升间接回收模式的情况下，我们确保不会低于 DEF_PRIORITY - 2 的优先级（请记住，较低的优先级值意味着我们考虑更多的页簇），因此在这种情况下，我们禁用优先级的提升（即每次循环中 struct scan_control->priority 的递减）。

我们确定是否应当允许在内存回收期间回写脏页，这由 `struct scan_control->may_writepage` 中的设置决定。该设置基于两个条件：我们既未处于笔记本模式（laptop mode）（该模式通过避免在内存回收期间进行回写，从而明确避免启动旋转介质），也未处于内存区提升模式（zone boosting mode）（在该模式下，此类操作只会延迟我们快速释放内存，以避免页块碎片化）。

类似地，如果我们处于内存区提升模式，我们会通过在此情况下清除 `struct scan_control->may_swap` 来避免将页面交换（swap）到磁盘。

随后，我们通过 `age_active_anon()` 轮换最多 `SWAP_CLUSTER_MAX` 个匿名页（硬编码为 32），在其中我们对活动列表上的页簇进行“老化”处理，如果 `inactive_is_low()` 表明非活动匿名列表过小，则将其移至非活动列表（参见清单 11-42 和第 11.5.3 节）。

这种老化最终由 `shrink_active_list()` 执行，我们将在清单 11-56 和第 ?? 节中详细考察。

**注意** 我们格外小心地对活动匿名 LRU 向量执行后台老化，以确保我们在列表中维持足够数量的页簇，从而使匿名页簇在被逐出之前有机会被引用。此外，与文件后备页簇相比，我们通常更不愿意逐出匿名页簇（考虑缓存边缘模式），因此还必须确保对匿名页簇进行一致的老化处理。

接下来，如同直接回收一样（参见第 11.3 节），如果我们难以实现内存回收，如达到第三优先级循环或更低级别所示，我们应当覆盖笔记本模式并允许在内存回收期间回写脏页（请注意，这不影响内存区提升模式，因为在这种情况下我们已经明确防止优先级被提升到该级别以上）。

在设置好所有这些状态后，我们准备实际执行内存回收，我们通过 `kswapd_shrink_node()` 来完成这一操作，我们将在稍后的清单 11-35 中对其进行考察。

该函数的返回值指示我们是否至少扫描了请求数量的页面——如果是，则无需提升优先级（我们只需在下次检查节点是否平衡时退出）；否则，应当提升优先级。

当然，分配进程可能导致节点在内存回收后立即变得不平衡，然而鉴于我们在该优先级下回收取得了良好结果，简单地重试而不是遍历比必要更多的页簇是合理的。

接下来，我们考虑当前正在经历直接回收限速（direct reclaim throttling）的线程（参见第 11.6.2 节）。这些线程正在等待

<!-- page: 1010 -->

`struct pglist_data->pfmemalloc_wait` 等待队列，因此我们检查是否有等待者，然后检查是否已释放足够的内存，以提供足够的保留内存来唤醒滞后的直接回收，这由 `allow_direct_reclaim()` 检查（参见第 11.6.2 节中的清单 11-79）。

如果是这样，我们唤醒所有睡眠线程，以便它们可以恢复直接回收。

在此时，通过 `kthread_should_stop()` 检查内核线程是否以某种方式被终止，并相应地采取行动。

然后，我们计算已回收页面数量的差值，该数量最终由 `kswapd_shrink_node()` 调用的内存回收机制（参见清单 11-35）在 `struct scan_control->nr_reclaimed` 中设置，并与循环开始时存储在 `nr_reclaimed` 中的上次已回收页面计数进行比较。

在内存区提升模式下，我们旨在回收至少等于总提升页面数量的页面，因此我们从用于确定该模式是否应继续的 `nr_boost_reclaim` 值中扣除已回收的页面。

如果该值达到零且节点在其他方面是平衡的，我们将在下一次迭代中退出间接回收。

如果我们处于内存区提升模式且回收了零个页面，我们简单地中止，因为在此阶段可能需要 I/O，但我们禁止了 I/O，否则我们可能会陷入无限循环。

接下来，如讨论开始时所述，如果 `raise_priority` 未被清除（它在每次循环开始时重置为 true）或者没有回收任何页面，我们递减优先级，这表明没有取得进展，因此在这种情况下提升优先级是有意义的。

请注意，我们在 `struct scan_control->priority` 等于或大于一时循环，这意味着我们最多扫描可用页簇的一半。

在此循环完成后，我们继续进行一些日常维护任务，如清单 11-34 中所述。

```text
4315          if (!sc.nr_reclaimed)
4316                    pgdat->kswapd_failures++;
4317
4318 out:
4319          clear_reclaim_active(pgdat, highest_zoneidx);
4320
4321          /* If reclaim was boosted, account for the reclaim done in this pass
*/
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

```text
4332                          zone->watermark_boost -= min(zone->watermark_boost,
zone_boosts[i]);
4333                          spin_unlock_irqrestore(&zone->lock, flags);
4334                    }
4335
4336                    /*
4337                   * As there is now likely space, wakeup kcompact to defragment
4338                   * pageblocks.
4339                     */
4340                  wakeup_kcompactd(pgdat, pageblock_order, highest_zoneidx);
4341           }
...
4343          snapshot_refaults(NULL, pgdat);
...
4346          set_task_reclaim_state(current, NULL);
4347
4348           /*
4349           * Return the order kswapd stopped reclaiming at as
4350           * prepare_kswapd_sleep() takes it into account. If another caller
4351           * entered the allocator slow path while kswapd was awake, order will
4352           * remain at the higher level.
4353            */
4354          return sc.order;
4355 }
Listing 11-34: mm/vmscan.c: balance_pgdat() Post-Reclaim Housekeeping
```

在主内存回收循环完成后，我们执行一些最终的日常维护任务，如清单 11-34 所示。

我们首先确定是否回收了任何页面，如存储在 `struct scan_control->nr_reclaimed` 中所示。如果没有回收任何页面，则没有取得任何进展，`kswapd` 的调用是浪费且失败的——因此我们递增 `struct pglist_data->kswapd_failures` 计数器。

这有助于我们捕捉那些间接回收对改善状况毫无帮助的无助情况。

检查完此项后，我们通过 `clear_reclaim_active()` 清除从最高分配区到所有区（包括最高区）的 `ZONE_RECLAIM_ACTIVE` 标志。

这表明间接回收在这些内存区中不再处于活动状态。接下来，如果进行了内存区提升路径，我们清除每个拥有提升值的内存区的水位线提升（watermark boost），最多降至其初始提升级别（但确保不将其降至零以下）。

无论我们是否取得进展，提升仅持续一次间接回收路径的时间。

同样，我们花时间唤醒 `kcompactd` 压缩内核线程，通过压缩来消除内存碎片，因为此时尝试更有可能产生结果。对此的讨论超出了本书的范围。

<!-- page: 1012 -->

在考虑提升情况之后，我们调用 `snapshot_refaults()`（参见清单 11-38），它存储该节点当前“重故障”（refaults）的统计信息。有关如何使用此功能的解释，请参见第 11.5.2 节以及清单 11-41 周围的讨论。

在此之后，我们清除 struct task_struct 的内存回收状态字段，并返回 kswapd 停止内存回收时的 order，以便 kswapd()（参见清单 11-26）能够将其纳入考量。内存回收最终由 kswapd_shrink_node() 执行，我们将在清单 11-35 中对其进行探讨。

```text
4058 /*
4059   * kswapd shrinks a node of pages that are at or below the highest usable
4060   * zone that is currently unbalanced.
4061   *
4062   * Returns true if kswapd scanned at least the requested number of pages to
4063   * reclaim or if the lack of progress was due to pages under writeback.
4064   * This is used to determine if the scanning priority needs to be raised.
4065   */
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
4079                  sc->nr_to_reclaim += max(high_wmark_pages(zone),
SWAP_CLUSTER_MAX);
4080           }
4081
4082           /*
4083           * Historically care was taken to put equal pressure on all zones but
4084           * now pressure is applied based on node LRU order.
4085            */
4086          shrink_node(pgdat, sc);
4087
4088           /*
4089           * Fragmentation may mean that the system cannot be rebalanced for
4090           * high-order allocations. If twice the allocation size has been
4091           * reclaimed then recheck watermarks only at order-0 to prevent
4092           * excessive reclaim. Assume that a process requested a high-order
4093           * can direct reclaim/compact.
4094            */
```

<!-- page: 1013 -->

```text
4095          if (sc->order && sc->nr_reclaimed >= compact_gap(sc->order))
4096                  sc->order = 0;
4097
4098          return sc->nr_scanned >= sc->nr_to_reclaim;
4099 }
Listing 11-35: mm/vmscan.c: kswapd_shrink_node()
```

kswapd_shrink_node() 函数首先执行一项重要任务，即确定总共应尝试回收多少页。

它保守地选择回收与每个可能从中分配的内存区的高水位线（high water mark）相等的页数，这些内存区由 struct scan_control->reclaim_idx 确定。

在每种情况下，我们都使用 SWAP_CLUSTER_MAX 作为尝试回收页数的下限，这与它作为整个内存回收过程中所采取措施的最小粒度这一角色保持一致。

最后，我们通过核心内存回收机制的入口点 shrink_node() 执行实际的内存回收，我们将在第 11.5 节的清单 11-40 中对其进行探讨。在执行此操作后，我们谨慎地避免继续尝试在更高的 order 上进行内存回收，因为在更高 order 上尝试回收比在较低 order 上尝试回收更有可能失败。

因此，我们通过 compact_gap() 函数估算内存整理（compaction）可能能够释放的空间——这等于该页簇 order 对应页数的两倍——如果我们已经回收了至少这个数量的页，则我们认为可以安全地重置为 order 零的内存回收。

最后，我们返回一个布尔值，指示我们是否扫描了至少请求回收的页数，以便确定 balance_pgdat() 是否应当提高优先级（如清单 11-33 所示）。

## 11.5 内存回收机制

```text
shrink_node()
shrink_node_memcgs()
shrink_slab()
shrink_lruvec()
shrink_list()
shrink_active_list()                     shrink_inactive_list()
shrink_page_list()
```

图 11-11：核心内存回收机制代码路径

![Vector illustrations or tables on PDF page 1013](../images/page-1013-vector-snapshot.png)

<!-- page: 1014 -->

**注意** 图 11-11 中引用的一些函数可能由其他代码路径调用，但图中所示的是内存回收运行的典型方式。

虽然围绕直接回收（参见第 11.3 节）和间接回收（参见第 11.4 节）的逻辑决定了内存回收如何被调用、调用多少次以及以何种优先级调用，但“内存回收机制”是实际执行此内存回收的核心机制。

与许多内核功能一样，它被抽象为逐渐更具体的函数。在每个阶段，内存回收操作都被框定为“缩减”内存，且粒度越来越细。

我们首先通过 shrink_node()（参见清单 11-40）缩减整个 NUMA 节点。我们将在第 11.5.3 节中对此进行探讨。

接下来，我们通过 shrink_lruvec()（参见清单 11-51）缩减节点中包含的 LRU 向量（有关 LRU 向量的更多信息，参见第 11.2 节）。我们将在第 11.5.5 节中对此进行探讨。

我们通过 shrink_list()（参见清单 11-55）缩减每个单独的 LRU 向量。我们将在第 11.5.6 节中对此进行探讨。在此过程中，我们可能通过 shrink_active_list()（参见清单 11-56）缩减活动列表（即停用页簇），或者通过 shrink_inactive_list()（参见清单 11-61）缩减非活动列表，后者最终调用 shrink_page_list()（参见清单 11-63），执行实际的页簇内存回收。

我们将在第 11.5.7 节中探讨活动 LRU 向量的缩减（停用页簇），并在第 11.5.9 节中探讨非活动 LRU 向量的缩减，后者执行实际的内存回收。

我们首先在第 11.5.1 节中探讨贯穿内存回收代码的 struct scan_control（参见清单 11-36）对象。

### 11.5.1 扫描控制对象

如第 11.4 节和第 11.3 节所述，内存回收机制由 struct scan_control 对象进行配置。

该数据结构内部包含大量标志（以位域形式定义），为了清晰起见，我们将数据字段和标志字段分开说明，首先在第 11-36 节中检查其数据字段（省略了超出范围的 cgroup 字段）。

```text
66  struct scan_control {
67          /* How many pages shrink_list() should reclaim */
68          unsigned long nr_to_reclaim;
69
70           /*
71           * Nodemask of nodes allowed by the caller. If NULL, all nodes
72           * are scanned.
73            */
74          nodemask_t      *nodemask;
...
82           /*
83           * Scan pressure balancing between anon and file LRUs
```

![Vector illustrations or tables on PDF page 1014](../images/page-1014-vector-snapshot.png)

<!-- page: 1015 -->

```text
84            */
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
Listing 11-36: mm/vmscan.c: struct scan_control Data Fields
```

### 逐一检查清单 11-36 中显示的各个字段：

### nr_to_reclaim 用户定义——指定尝试

### 回收的基本页数量。

### nodemask 用户定义——指定可用于

### 回收的节点。

### anon_cost 在 shrink_node() 中设置（参见清单 11-40）——指示回收匿名页簇相对于文件后备页簇的相对成本，该成本由工作集逻辑确定，该逻辑检查先前已回收的页簇何时被快速“重新缺页”。详细讨论

<!-- page: 1016 -->

这一部分超出了本书的讨论范围，但匿名页簇和文件后备页簇的成本都维护在 struct lruvec 字段中，由 lru_note_cost() 计算，并由调用它的 lru_note_cost_folio() 触发，后者由 workingset_refault() 中的工作集逻辑触发。shrink_node() 仅根据 struct lruvec 的值设置 anon_cost 和 file_cost 字段。有关此内容的更多信息，请参阅第 11.5.2 节。

file_cost 在 shrink_node() 中设置（参见清单 11-40）——指示回收文件后备页簇相对于匿名页簇的相对成本。参见 anon_cost 条目。

order 用户定义——指定触发内存回收的分配顺序。

priority 用户定义——指定本次内存回收过程中应当考虑的页数。以右移值的表示形式给出，通常从 DEF_PRIORITY 开始（硬编码为 12）。例如，右移 12 位意味着我们考虑 LRU 向量内容的 1/4096th（有关这些的更多信息，请参见第 11.2 节）。

reclaim_idx 用户定义——指定可从中执行失败分配的最大内存区的索引。

gfp_mask 用户定义——指定失败分配的获取空闲页（GFP）掩码，从而对分配施加的限制。

nr_scanned 由内存回收设置——已扫描的基础页数量（即

内存回收

nr_reclaimed 由内存回收设置——表示内存回收所回收并释放的基础页数量。

```text
nr.dirty Set by reclaim—Aggregate of struct reclaim_state->nr_dirty counts—
```

已扫描的页簇数量（以基础页为单位），这些页簇要么是脏页（设置了 PG_dirty 标志），要么正在回写（设置了 PG_writeback 标志）。

nr.unqueued_dirty 由内存回收设置——struct reclaim_state->nr_unqueued_dirty 计数的总和——已扫描的页簇（以基础页为单位表示）中，处于脏页状态（已设置 PG_dirty 标志）且尚未进行回写（未设置 PG_writeback 标志）的数量。

```text
nr.congested Set by reclaim—Aggregate of struct reclaim_state->nr_congested
```

计数——已扫描的页簇数量（以基础页为单位），这些页簇同时设置了 PG_writeback 和 PG_reclaim 标志，表明这些页在未完成回写的情况下，至少又经历了一次内存回收，反映出被回收页簇的回写拥塞情况。

```text
nr.writeback Set by reclaim—Aggregate of struct reclaim_state->nr_writeback
```

计数——在内存回收时，正在回写（已设置 PG_writeback 标志）且未被标记为立即（如 nr.immediate 中所述）的已扫描页簇数量（以基础页为单位表示）。

<!-- page: 1017 -->

```text
nr.immediate Set by reclaim—Aggregate of struct reclaim_state->nr_immediate
```

counts——正在执行回写的文件后备页簇（以基础页为单位表示，即设置了 PG_writeback 标志）的数量，这些页簇正被 kswapd 扫描，同时也被标记了 PG_reclaim 标志，表明它们正在经历内存回收；此前我们已判定发生了过多的回写，这一点由该节点设置了 PGDAT_WRITEBACK 标志所指示（有关细节，请参阅围绕 shrink_node() 中相关部分的讨论，该部分在清单 11-44 中进行了检查）。

nr.file_taken 由内存回收设置——表示已从 LRU 中隔离出来以供内存回收的文件后备页簇数量（以基础页为单位）（隔离操作由 isolate_lru_pages() 执行，我们将在清单 11-57 中对其进行考察）。

nr.taken 由内存回收设置——表示已从 LRU 中隔离出来以供内存回收的页簇总数（以基础页为单位）（隔离操作由 isolate_lru_pages() 执行，我们将在清单 11-57 中对其进行考察）。

reclaim_state 由内存回收设置——slab 分配器能够释放内存后更新的 slab 特定状态。

我们在列表 11- 37 中考察了 struct scan_control 的标志特定字段（省略了超出范围的 cgroup、电源管理和 NUMA 降级标志）。

```text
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

```text
...
162  };
Listing 11-37: mm/vmscan.c: struct scan_control Flag Fields
```

这些字段均使用 C 编程语言中的位域语法，其中逗号分隔符后的数字后缀定义了每个字段所占用的位数。

检查清单 11-37 中显示的各个字段：

may_deactivate 在 shrink_node() 中设置（参见清单 11-40）——决定内存回收是否被允许与活动 LRU 向量交互（有关活动和非活动 LRU 向量的更多信息，请参见第 11.2 节），即 shrink_list()（参见清单 11-55）是否可以调用 shrink_active_list()（参见清单 11-56）。针对匿名页簇和文件后备页簇分别定义了标志，分别为 DEACTIVATE_ANON 和 DEACTIVATE_FILE。

```text
force_deactivate Set in do_try_to_free_pages() (see Listing 11-20) as part of di-
```

rect reclaim—强制使文件后备页簇和匿名页簇均变为非活动状态。在跳过非活动化处理的实例之后设置，以确保执行这些模式的内存回收。

skipped_deactivate 在 shrink_node() 中设置（参见清单 11-40）——指示 force_deactivate 已被设置，因此 shrink_list()（参见清单 11-55）未调用 shrink_active_list()（参见清单 11-56）。

may_writepage 用户定义——指定在内存回收过程中，脏页簇是否可以被回写到磁盘。在核心函数 shrink_page_list() 中进行检查。

may_swap 用户定义——指定在内存回收过程中，是否可以将页簇交换到磁盘。

compaction_ready 用于直接回收——指示优先进行内存整理而非内存回收。在 shrink_zones() 中设置（参见清单 11-21），此前已由 compaction_ready() 确定其适用性，并在 do_try_to_free_pages() 中进行检查（参见清单 11-20），如果该标志被设置，则中止内存回收尝试并推迟至内存整理。

cache_trim_mode 在 shrink_node() 中设置（参见清单 11-40）——指示在禁止文件后备页簇非活动化且 LRU 向量中存在大量非活动文件后备页簇的实例中，仅应考虑文件后备页簇作为内存回收的对象。

file_is_tiny 在 shrink_node() 中设置（参见清单 11-40）——指示存在这样一种情况：有大量匿名页簇面临内存回收，禁止匿名页簇的非活动化，并且即使释放所有文件后备页簇，也无法满足间接回收，即面临内存回收的文件后备页簇的基础页总数加上空闲文件后备页簇的总数小于节点中各内存区的高水位线之和。在此情况下，我们将扫描限制为仅针对匿名页簇。

<!-- page: 1019 -->

由 struct scan_control 所治理的、并由直接回收和间接回收共同调用的内存回收过程始于 shrink_node()（参见清单 11-40），并按照图 11-11 所示的代码路径进行。

### 11.5.2 工作集简要概述

虽然书中不涵盖内核中工作集功能的更详细描述，但它提供的数据构成了内存回收决策的关键部分，因此有必要概述其定义及其提供数据的确定方式。

进程的工作集是指在任意给定时间点，进程运行所需的内存范围，即进程正在使用的页簇。

我们可以将此定义扩展到系统层面，即任意给定时间点所有进程正在使用的内存。从内存回收的角度来看，工作集的重要性在于——我们是否正在工作集内“颠簸”（thrashing）页簇？

在此上下文中，“颠簸”意味着我们反复使用页簇，但它们又被反复回收，即在回收后不久再次发生缺页异常（称为“重新缺页”或 refaulting）。

“重新缺页距离”（refault distance），等于在页簇被驱逐和重新缺页之间，在非活动列表中扫描的页簇数量，在这里至关重要。我们在图 11-12 中考察这一概念。

Inactive Active

图 11-12：重新缺页距离示例

在图 11-12 中，我们考虑最左侧页簇（位于非活动列表尾部）的回收。

如果重新缺页距离小于非活动列表和活动列表中页簇的总数，那么如果该页簇被激活，它将永远不会被回收，因此也永远不会重新缺页。这由实线箭头表示。

然而，如果重新缺页距离大于非活动列表和活动列表的总和（这代表了整个回收缓存），那么任何措施都无法防止颠簸——用户试图使用的内存超过了系统中存在的内存（由虚线表示）。

在这种情况下，这些信息变得极具价值——如果我们在前一种情况下发生颠簸，工作集逻辑会激活重新缺页的页簇，以便它在被回收前及时被引用。

然而，这种情况意味着活动列表上的其他页簇可能被保留的时间比必要时间更长，无论如何，我们应该将页簇从活动列表降级，以为新提升的页簇腾出空间。

![Vector illustrations or tables on PDF page 1019](../images/page-1019-vector-snapshot.png)

<!-- page: 1020 -->

如果我们错误地降级了一个随后发生重新缺页的页簇，那么该机制将纠正这种情况，因此这是一种安全的操作。

总体而言，我们可以利用这些信息来指导从活动列表降级和从非活动列表回收之间的平衡——我们在围绕清单 11-41 的讨论中对此进行了考察。

考察其实际实现方式，我们注意到在 do_try_to_free_pages() 中的直接回收（参见清单 11-20）和 balance_pgdat() 中的间接回收（参见清单 11-34）中，都在内存回收完成后调用了 snapshot_refaults() 函数。

该函数对已激活的重新缺页匿名页簇和重新缺页文件后备页簇的数量进行快照。然后，我们可以使用这些快照数据来确定自上次检查以来是否发生了更多的页簇重新缺页，如果是，则在此情况下缩小活动列表。

快照由 snapshot_refaults() 执行，我们在清单 11-38 中对其进行考察。

```text
3555 static void snapshot_refaults(struct mem_cgroup *target_memcg, pg_data_t *
pgdat)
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
Listing 11-38: mm/vmscan.c: snapshot_refaults()
```

snapshot_refaults() 函数更新与指定节点关联的 struct lruvec（有关此类型的更多信息，请参见第 11.2 节）（在 cgroup 下除外，关于 cgroup 的讨论超出了本书的范围）。

这将当前的匿名页簇重新缺页和激活计数（归类于 WORKINGSET_ACTIVATE_ANON）放置在 struct lruvec->refaults[0] 中，并将当前的文件后备页簇重新缺页和激活计数（归类于 WORKINGSET_ACTIVATE_FILE）放置在 struct lruvec->refaults[1] 中。

#### 11.5.2.1 匿名页与文件后备页的缺页异常代价 需要注意的是，缺页异常既可能在工作集发生变化时发生，也可能在工作集内已知的活跃页簇因被逐出活跃列表而需要重新装入时发生。

为了区分这两种情况，shrink_active_list() 会设置 PG_workingset 标志（参见清单 11-56），并在其整个生命周期内保持该标志，以表明该页簇至少曾一度属于活跃 LRU 列表。

当发生缺页异常时调用的 workingset_refault() 函数会检测该标志的存在，并据此计算相对代价

<!-- page: 1021 -->

```text
between anonymous and file-backed folios, stored in struct lruvec->anon_cost
and struct lruvec->file_cost.
```

如果我们观察到大量的缺页异常，即与文件后备页簇相比，匿名页簇发生了抖动，那么我们就应当优先保留文件后备页簇，反之亦然。

### 这在 get_scan_count() 中进行计算，我们将在清单 11-47 和第 11.5.4 节中对其进行探讨。

因此，每当一个先前处于活动状态的页簇再次发生缺页异常时，我们最终会使用 lru_note_cost() 来核算其成本，我们将在清单 11-39 中对其进行探讨。

此外，如果一个脏页（无论是文件后备页簇还是正在被交换到磁盘的匿名页簇）成功被换出到磁盘，我们便假定它属于工作集的一部分，并据此进行核算。

```text
298  void lru_note_cost(struct lruvec *lruvec, bool file, unsigned int nr_pages)
299  {
300          do {
301                  unsigned long lrusize;
302
303                    /*
304                   * Hold lruvec->lru_lock is safe here, since
305                   * 1) The pinned lruvec in reclaim, or
306                   * 2) From a pre-LRU page during refault (which also holds the
307                   *    rcu lock, so would be safe even if the page was on the
LRU
308                   *    and could move simultaneously to a new lruvec).
309                     */
310                  spin_lock_irq(&lruvec->lru_lock);
311                  /* Record cost event */
312                  if (file)
313                          lruvec->file_cost += nr_pages;
314                    else
315                          lruvec->anon_cost += nr_pages;
316
317                    /*
318                   * Decay previous events
319                     *
320                   * Because workloads change over time (and to avoid
321                   * overflow) we keep these statistics as a floating
322                   * average, which ends up weighing recent refaults
323                   * more than old ones.
324                     */
325                  lrusize = lruvec_page_state(lruvec, NR_INACTIVE_ANON) +
326                            lruvec_page_state(lruvec, NR_ACTIVE_ANON) +
327                            lruvec_page_state(lruvec, NR_INACTIVE_FILE) +
328                            lruvec_page_state(lruvec, NR_ACTIVE_FILE);
329
330                  if (lruvec->file_cost + lruvec->anon_cost > lrusize / 4) {
```

<!-- page: 1022 -->

```text
331                          lruvec->file_cost /= 2;
332                          lruvec->anon_cost /= 2;
333                    }
334                  spin_unlock_irq(&lruvec->lru_lock);
335          } while ((lruvec = parent_lruvec(lruvec)));
336  }
Listing 11-39: mm/swap.c: lru_note_cost()
```

由于本书不考虑 cgroup 的情况，因此我们不会检查 lru_note_cost() 中的这个外层循环。

我们首先简单地累加以基本页为单位表示的文件成本和匿名成本，这些值被传递给该函数。然后，如果它们的总和超过总基本 LRU 页数的四分之一，我们将这些值衰减一半。

这样做既确保了不会发生溢出，又使较新的缺页异常比旧的缺页异常更具意义。

```text
This is later set to the struct scan_control->anon_cost and
struct scan_control->file_cost fields in shrink_node() as shown in Listing 11-
40 and Section 11.5.3.
```

### 11.5.3 缩减节点

```text
shrink_node()
shrink_node_memcgs()
shrink_lruvec()
shrink_list()
shrink_active_list()                     shrink_inactive_list()
shrink_page_list()
```

图 11-13：内存回收机制：缩减节点代码路径

所有内存回收调用共享的核心内存回收逻辑始于 shrink_node()，我们从清单 11-40 开始对其进行考察（省略了完全超出范围的 cgroup 逻辑，以及电源管理处理，后者肯定也超出了范围）。

我们在图 11-14 中考察该函数的逻辑。

![Vector illustrations or tables on PDF page 1022](../images/page-1022-vector-snapshot.png)

<!-- page: 1023 -->

```text
Reset struct scan_control
```

nr 字段中的统计信息。

强制去激活？

是 否

设置文件后备与匿名

确定活动 LRU 列表中的文件后备页 and/or 匿名页是否都应被去激活。

若发生抖动，则允许去激活。

缓存修剪模式

如果我们能够回收文件页且它们没有发生抖动，则启用“缓存修剪模式”——这将导致仅回收文件后备页。

小文件模式

如果我们能够回收匿名页、它们没有发生抖动，且回收所有文件后备页仍无法阻止 kswapd——则启用“小文件模式”，该模式会覆盖缓存修剪模式并导致仅回收匿名页。

通过执行回收

```text
shrink_node_memcgs()
```

当直接回收时，如果

如果所有被隔离的页都在回写，

```text
LRUVEC_CONGESTED set (meaning
mark node with PGDAT_WRITEBACK
```

是 否

```text
Is kswapd?
PG_writeback and PG_reclaim were
```

因此下次我们回收它们时，设置（用于 kswapd 回收），我们立即回写并限速。

回收直至回写完成。

如果所有被隔离的页都是脏页，强制回收进行回写

```text
directly via PGDAT_DIRTY.
```

如果所有被隔离的脏页都

```text
both PG_writeback and PG_reclaim
If we see PGDAT_WRITEBACK pages
```

已设置，即我们标记了

如果整理可以第二次执行，这些将是它们用于回收但未被回写，但我们需要释放更多低阶页，循环。

限速直至回写完成。

再次被回收，这些是

```text
“congested” so set LRUVEC_CONGESTED
```

是 并让直接回收限速。

循环？

否

完成。

### 图 11-14: shrink_node() 逻辑

![PDF 第 1023 页上的矢量插图或表格](../images/page-1023-vector-snapshot.png)

<!-- page: 1024 -->

### 我们开始在清单 11-40中检查 shrink_node()。

```text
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
3216           /*
3217           * Determine the scan balance between anon and file LRUs.
3218            */
3219          spin_lock_irq(&target_lruvec->lru_lock);
3220          sc->anon_cost = target_lruvec->anon_cost;
3221          sc->file_cost = target_lruvec->file_cost;
3222          spin_unlock_irq(&target_lruvec->lru_lock);
Listing 11-40: mm/vmscan.c: shrink_node() Preface
```

我们在 shrink_node() 中通过建立一些局部状态开始，包括确定与此 cgroup 或节点相关的 struct lruvec。

cgroups 的讨论超出了本书的范围，然而这是一个实例，其中该函数在引用 cgroup 状态的同时执行双重职责，并且在 cgroups 被禁用的情况下，struct lruvec（有关此内容的更多信息，请参见第 11.2 节）与节点相关联，并且 mem_cgroup_lruvec() 函数处理这两种情况。

我们将 struct scan_control->nr 统计对象清零，然后保留迄今为止已扫描和已回收的基础页数的本地副本。

最后，我们检索与匿名和文件页簇回收相关的匿名成本和文件成本（有关这些如何计算的详细信息，请参见第 11.5.2 节）。我们将在引用这些值的函数中检查这些值是如何使用的。

一旦此初始化完成，我们继续确定是否应该进行匿名和文件支持页簇的停用（deactivation），我们在清单 11-41中对此进行了探索。

```text
3224           /*
3225           * Target desirable inactive:active list ratios for the anon
3226           * and file LRU lists.
```

<!-- page: 1025 -->

```text
3227            */
3228          if (!sc->force_deactivate) {
3229                  unsigned long refaults;
3230
3231                  refaults = lruvec_page_state(target_lruvec,
3232                                  WORKINGSET_ACTIVATE_ANON);
3233                  if (refaults != target_lruvec->refaults[0] ||
3234                          inactive_is_low(target_lruvec, LRU_INACTIVE_ANON))
3235                          sc->may_deactivate |= DEACTIVATE_ANON;
3236                    else
3237                          sc->may_deactivate &= ~DEACTIVATE_ANON;
3238
3239                    /*
3240                   * When refaults are being observed, it means a new
3241                   * workingset is being established. Deactivate to get
3242                   * rid of any stale active pages quickly.
3243                     */
3244                  refaults = lruvec_page_state(target_lruvec,
3245                                  WORKINGSET_ACTIVATE_FILE);
3246                  if (refaults != target_lruvec->refaults[1] ||
3247                      inactive_is_low(target_lruvec, LRU_INACTIVE_FILE))
3248                          sc->may_deactivate |= DEACTIVATE_FILE;
3249                    else
3250                          sc->may_deactivate &= ~DEACTIVATE_FILE;
3251          } else
3252                  sc->may_deactivate = DEACTIVATE_ANON | DEACTIVATE_FILE;
Listing 11-41: mm/vmscan.c: shrink_node() Active/Inactive Ratio Logic
```

shrink_node() 的活跃/非活跃比例逻辑部分（在清单 11-41中探索）首先简单地检查是否已设置 struct scan_control->force_deactivate——这是在 do_try_to_free_pages() 中作为直接回收的一部分设置的，如果之前跳过了停用操作。

否则，我们通过检查当前已激活的重新故障（refaulted）匿名和文件支持页簇的数量是否与上次快照值不同，来确定是否发生了进一步的重新故障。有关此逻辑的讨论，请参见第 11.5.2 节。

如果是这样，我们通过设置 struct scan_control->may_deactivate 中的 DEACTIVATE_ANON 和 DEACTIVATE_FILE 标志，相应地允许从匿名和/或文件支持 LRU 列表中停用页簇。

如果非活跃 LRU 列表被认为太小，我们也会这样做，这由 inactive_is_low() 检查，我们在清单 11-42中对此进行了检查。

```text
2677 /*
2678   * The inactive anon list should be small enough that the VM never has
2679   * to do too much work.
2680   *
2681   * The inactive file list should be small enough to leave most memory
```

<!-- page: 1026 -->

```text
2682   * to the established workingset on the scan-resistant active list,
2683   * but large enough to avoid thrashing the aggregate readahead window.
2684   *
2685   * Both inactive lists should also be large enough that each inactive
2686   * page has a chance to be referenced again before it is reclaimed.
2687   *
2688   * If that fails and refaulting is observed, the inactive list grows.
2689   *
2690   * The inactive_ratio is the target ratio of ACTIVE to INACTIVE pages
2691   * on this LRU, maintained by the pageout code. An inactive_ratio
2692   * of 3 means 3:1 or 25% of the pages are kept on the inactive list.
2693   *
2694   * total     target    max
2695   * memory    ratio     inactive
2696   * -------------------------------------
2697   *   10MB       1         5MB
2698   *  100MB       1        50MB
2699   *    1GB       3       250MB
2700   *   10GB      10       0.9GB
2701   *  100GB      31         3GB
2702   *    1TB     101        10GB
2703   *   10TB     320        32GB
2704   */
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
2718           else
2719                  inactive_ratio = 1;
2720
2721          return inactive * inactive_ratio < active;
2722 }
Listing 11-42: mm/vmscan.c: inactive_is_low()
```

我们可以看到，在 inactive_is_low() 中，我们试图在活跃和非活跃列表之间保持一种平衡，这种平衡严重偏向活跃列表，以便我们尽可能避免回收，从而减少

<!-- page: 1027 -->

### 工作回收需要执行的操作，并赋予页簇最大的机会以避免被回收。

前文所述的重新故障（refaulting）逻辑考虑了页簇应当被去激活（deactivated）的情况，因此这两种机制的结合将一种经过良好调优的启发式算法与一种在重度内存压力下避免抖动（thrashing）的机制结合在了一起。

在考虑了活动（active）和非活动（inactive）LRU 列表之间的平衡之后，我们在执行回收之前继续对 `struct scan_control` 对象进行进一步配置，我们在清单 11-43 中对此进行了探讨。

```text
3254           /*
3255           * If we have plenty of inactive file pages that aren't
3256           * thrashing, try to reclaim those first before touching
3257           * anonymous pages.
3258            */
3259          file = lruvec_page_state(target_lruvec, NR_INACTIVE_FILE);
3260          if (file >> sc->priority && !(sc->may_deactivate & DEACTIVATE_FILE))
3261                  sc->cache_trim_mode = 1;
3262           else
3263                  sc->cache_trim_mode = 0;
3264
3265           /*
3266           * Prevent the reclaimer from falling into the cache trap: as
3267           * cache pages start out inactive, every cache fault will tip
3268           * the scan balance towards the file LRU.  And as the file LRU
3269           * shrinks, so does the window for rotation from references.
3270           * This means we have a runaway feedback loop where a tiny
3271           * thrashing file LRU becomes infinitely more attractive than
3272           * anon pages.  Try to detect this based on file LRU size.
3273            */
...
3275                  unsigned long total_high_wmark = 0;
3276                  unsigned long free, anon;
3277                  int z;
3278
3279                  free = sum_zone_node_page_state(pgdat->node_id, NR_FREE_PAGES)
;
3280                  file = node_page_state(pgdat, NR_ACTIVE_FILE) +
3281                             node_page_state(pgdat, NR_INACTIVE_FILE);
3282
3283                  for (z = 0; z < MAX_NR_ZONES; z++) {
3284                          struct zone *zone = &pgdat->node_zones[z];
3285                          if (!managed_zone(zone))
3286                                  continue;
3287
3288                          total_high_wmark += high_wmark_pages(zone);
3289                    }
3290
```

<!-- page: 1028 -->

```text
3291                    /*
3292                   * Consider anon: if that's low too, this isn't a
3293                   * runaway file reclaim problem, but rather just
3294                   * extreme pressure. Reclaim as per usual then.
3295                     */
3296                  anon = node_page_state(pgdat, NR_INACTIVE_ANON);
3297
3298                  sc->file_is_tiny =
3299                          file + free <= total_high_wmark &&
3300                          !(sc->may_deactivate & DEACTIVATE_ANON) &&
3301                          anon >> sc->priority;
Listing 11-43: mm/vmscan.c: shrink_node() Further Reclaim Configuration
```

检查 `shrink_node()` 中执行额外回收配置的部分，如清单 11-43 所示，我们首先确定是否启用 `struct scan_control->cache_trim_mode` 中指定的缓存修剪模式（cache trim mode）。

在此模式下，我们倾向于仅检查文件页簇（file folios）（由 `get_scan_count()` 确定，我们将在稍后的清单 11-47 和第 11.5.4 节中对其进行探讨）。

如果存在足够的文件页簇，使得它们将在当前优先级级别下被扫描，并且没有迹象表明它们正在发生抖动（如果它们正在发生抖动，则 `struct scan_control->may_deactivate` 将设置 `DEACTIVATE_FILE` 标志），我们就会这样做。

这清楚地表明，如果可能，我们更倾向于回收文件后备（file-backed）页簇，然后再尝试回收匿名（anonymous）页簇，因为后者可能比前者是更昂贵的操作。

话虽如此，我们必须谨慎避免一种退化场景，即因为我们更倾向于回收文件后备页簇，从而简单地永远不回收匿名页簇，这可能导致少量文件页簇主导回收过程，而忽略更大的一组匿名页簇。

我们通过首先确定所有空闲基础页（free base pages）以及非活动和活动文件 LRU 基础页的总和是否小于或等于内存区高水位线（high water marks）的总和来检测这种情况——这意味着仅释放文件页簇将不会允许 `kswapd` 睡眠，因此回收将继续运行，甚至可能无限期地运行。

我们还确保匿名 LRU 没有发生抖动（即不允许匿名页簇去激活），否则这表明专注于文件页簇不会有问题。

最后，我们确保非活动匿名页簇的数量足够大，以便在此优先级级别下执行匿名页簇回收；如果情况并非如此，则仅表明我们总体上处于严重的内存压力下。

如果满足这些条件，我们设置 `struct scan_control->file_is_tiny`，这将覆盖 `struct scan_control->cache_trim_mode`，并导致仅扫描匿名页簇，如 `get_scan_count()` 中设置的那样（参见清单 11-47 和第 11.5.4 节）。

<!-- page: 1029 -->

随着 `struct scan_control` 对象设置完毕，我们准备好执行实际的回收以及回收执行后的任务，我们在清单 11-44 中检查 `shrink_node()` 的这一部分。

```text
3304          shrink_node_memcgs(pgdat, sc);
3305
3306          if (reclaim_state) {
3307                  sc->nr_reclaimed += reclaim_state->reclaimed_slab;
3308                  reclaim_state->reclaimed_slab = 0;
3309           }
...
3317          if (sc->nr_reclaimed - nr_reclaimed)
3318                  reclaimable = true;
3319
3320          if (current_is_kswapd()) {
3321                    /*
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
3332                     *
3333                   * Once a node is flagged PGDAT_WRITEBACK, kswapd will
3334                   * count the number of pages under pages flagged for
3335                   * immediate reclaim and stall if any are encountered
3336                   * in the nr_immediate check below.
3337                     */
3338                  if (sc->nr.writeback && sc->nr.writeback == sc->nr.taken)
3339                          set_bit(PGDAT_WRITEBACK, &pgdat->flags);
3340
3341                  /* Allow kswapd to start writing pages during reclaim.*/
3342                  if (sc->nr.unqueued_dirty == sc->nr.file_taken)
3343                          set_bit(PGDAT_DIRTY, &pgdat->flags);
3344
3345                    /*
3346                   * If kswapd scans pages marked for immediate
3347                   * reclaim and under writeback (nr_immediate), it
3348                   * implies that pages are cycling through the LRU
3349                   * faster than they are written so forcibly stall
3350                   * until some pages complete writeback.
3351                     */
3352                  if (sc->nr.immediate)
3353                          reclaim_throttle(pgdat, VMSCAN_THROTTLE_WRITEBACK);
```

<!-- page: 1030 -->

```text
3354           }
3355
3356           /*
3357           * Tag a node/memcg as congested if all the dirty pages were marked
3358           * for writeback and immediate reclaim (counted in nr.congested).
...
3362            */
3363          if ((current_is_kswapd() ||
3364               (cgroup_reclaim(sc) && writeback_throttling_sane(sc))) &&
3365              sc->nr.dirty && sc->nr.dirty == sc->nr.congested)
3366                  set_bit(LRUVEC_CONGESTED, &target_lruvec->flags);
3367
3368           /*
3369           * Stall direct reclaim for IO completions if the lruvec is
3370           * node is congested. Allow kswapd to continue until it
3371           * starts encountering unqueued dirty pages or cycling through
3372           * the LRU too quickly.
3373            */
3374          if (!current_is_kswapd() && current_may_throttle() &&
...
3376              test_bit(LRUVEC_CONGESTED, &target_lruvec->flags))
3377                  reclaim_throttle(pgdat, VMSCAN_THROTTLE_CONGESTED);
3378
3379          if (should_continue_reclaim(pgdat, sc->nr_reclaimed - nr_reclaimed,
3380                                          sc))
3381                  goto again;
3382
3383           /*
3384           * Kswapd gives up on balancing particular nodes after too
3385           * many failures to reclaim anything from them and goes to
3386           * sleep. On reclaim progress, reset the failure counter. A
3387           * successful direct reclaim run will revive a dormant kswapd.
3388            */
3389          if (reclaimable)
3390                  pgdat->kswapd_failures = 0;
3391 }
Listing 11-44: mm/vmscan.c: shrink_node() Reclaim and Post-processing
```

### 我们通过 shrink_node_memcgs() 执行实际的内存回收，我们将在清单 11-50 和第 11.5.5 节中对其进行考察。

完成此操作后，我们首先检查是否需要更新 struct scan_control->reclaim_state，以存储关于由 slab 释放机制释放的内存的统计信息。

然后我们确定是否取得了任何进展，即是否实际回收了任何页簇，我们将此结果存储在布尔变量 reclaimable 中。

### 然后我们考虑间接回收（indirect reclaim）特有的逻辑，其前提条件是 current_is_kswapd() 函数。

<!-- page: 1031 -->

首先，我们将本次扫描中正在进行回写（即设置了 PG_writeback 标志）的页数（存储在 struct scan_control->nr.writeback 中）与我们已经“隔离”（isolated）的页数（存储在 struct scan_control->nr.taken 中）进行比较。

被隔离的页是指那些为了准备回收而从 LRU 列表中移除的页，这是由 isolate_lru_pages() 执行的，我们将在本章后面的清单 11-57 中对其进行考察。

如果两者相等，则表明我们没有足够快地对脏页进行限速（throttling），以避免不得不将它们回写（有关回写时脏页平衡限速机制的详细信息，请参阅第 10 章的第 10.14 节），或者内存回收没有被限速（有关回收限速的详细信息，请参阅第 11.6 节）。

在这种情况下，我们设置 PGDAT_WRITEBACK 节点标志，这会导致核心回收函数 shrink_page_list()（参见第 11.5.9 节的清单 11-63）在执行 kswapd 回收时，通过最终递增 struct scan_control->nr.immediate 而不是 struct scan_control->nr.writeback，将这些页标记为立即回收。这最终会导致回收限速（我们稍后会讨论这种情况）。

接下来，我们检查未入队的脏页数量——这些是属于脏页簇但尚未设置 PG_writeback 标志的页。如果这些页的数量等于为回收而隔离的文件页数量，这表明我们有大量的脏页，因此我们在该节点上设置 PGDAT_DIRTY 标志。

PGDAT_DIRTY 标志会导致 shrink_page_list()（参见第 11.5.9 节的清单 11-63）在间接回收（即 kswapd）时直接回写基于文件的页簇，而不是等待普通的回写过程完成（参见第 10 章）。

接下来，我们检查是否有任何 PGDAT_WRITEBACK 页被标记为立即回收（同样是在执行间接回收的情况下），如果是，我们通过 reclaim_throttle() 设置 VMSCAN_THROTTLE_WRITEBACK 标志来对回收进行限速（有关详细信息，请参阅第 11.6 节的清单 11-75）。

接下来，我们考虑间接回收的情况（通过 current_is_kswapd() 进行测试，请注意，第 3364 行上的 cgroup 和健全性测试超出了本书的范围，但如果 cgroup 被禁用，它们将评估为 false），其中存在脏页或回写页（存储在 struct scan_control->nr.dirty 中），并且这些页的数量等于存储在 struct scan_control->nr.congested 中的“拥塞”页数量。

拥塞计数等于处于回写状态且设置了 PG_reclaim 标志的页的数量，这意味着它们再次绕过了非活动 LRU 向量，但尚未被回写。

如果此计数等于回写页的数量，则意味着我们在回收过程中循环往复，无法为基于文件的页取得任何进展。这暗示了严重的拥塞，因此我们为 LRU 向量设置 LRUVEC_CONGESTED 标志以表明这一事实。

在紧接着的下一个谓词中，我们检查在直接回收情况下是否设置了该标志。我们不会在间接回收情况下这样做，在这种情况下，只有当所有扫描的页簇都在进行回写时才会进行限速，如前文提到的 VMSCAN_THROTTLE_CONGESTED 限速情况所示。

<!-- page: 1032 -->

我们调用 current_may_throttle() 来确定当前线程是否可以限速，只有在一些特殊的边缘情况下才不满足此条件。

在这种情况下，我们通过 reclaim_throttle() 设置 VMSCAN_THROTTLE_CONGESTED 标志来执行限速（有关详细信息，请参阅第 11.6 节的清单 11-75）。

在检查完所有这些限速情况后，我们通过 should_continue_reclaim() 确定是否应该重复回收尝试。我们稍后将在清单 11-45 中对其进行考察。

否则，如果我们执行了至少一些回收，我们就重置 struct pglist_data->kswapd_failures 计数器。这是因为我们取得了进展，我们不希望因此放弃回收。

如果我们不这样做，kswapd 可能会在 MAX_RECLAIM_RETRIES 次尝试（硬编码为十六次）没有进展后，无用地自旋而不是进入睡眠状态。

```text
3076 /*
3077   * Reclaim/compaction is used for high-order allocation requests. It reclaims
3078   * order-0 pages before compacting the zone. should_continue_reclaim() returns
3079   * true if more pages should be reclaimed such that when the page allocator
3080   * calls try_to_compact_pages() that it will have enough free pages to succeed
.
3081   * It will give up earlier than that if there is difficulty reclaiming pages.
3082   */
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
3095           /*
3096           * Stop if we failed to reclaim any pages from the last
SWAP_CLUSTER_MAX
3097           * number of pages that were scanned. This will return to the caller
3098           * with the risk reclaim/compaction and the resulting allocation
attempt
3099           * fails. In the past we have tried harder for __GFP_RETRY_MAYFAIL
3100           * allocations through requiring that the full LRU list has been
scanned
3101           * first, by assuming that zero delta of sc->nr_scanned means full LRU
3102           * scan, but that approximation was wrong, and there were corner cases
3103           * where always a non-zero amount of pages were scanned.
```

<!-- page: 1033 -->

```text
3104            */
3105          if (!nr_reclaimed)
3106                  return false;
3107
3108          /* If compaction would go ahead or the allocation would succeed, stop
*/
3109          for (z = 0; z <= sc->reclaim_idx; z++) {
3110                  struct zone *zone = &pgdat->node_zones[z];
3111                  if (!managed_zone(zone))
3112                          continue;
3113
3114                  switch (compaction_suitable(zone, sc->order, 0, sc->
reclaim_idx)) {
3115                  case COMPACT_SUCCESS:
3116                  case COMPACT_CONTINUE:
3117                          return false;
3118                  default:
3119                          /* check next zone */
3120                            ;
3121                    }
3122           }
3123
3124           /*
3125           * If we have not reclaimed enough pages for compaction and the
3126           * inactive lists are large enough, continue reclaiming
3127            */
3128          pages_for_compaction = compact_gap(sc->order);
3129          inactive_lru_pages = node_page_state(pgdat, NR_INACTIVE_FILE);
3130          if (can_reclaim_anon_pages(NULL, pgdat->node_id, sc))
3131                  inactive_lru_pages += node_page_state(pgdat, NR_INACTIVE_ANON)
;
3132
3133          return inactive_lru_pages > pages_for_compaction;
3134 }
Listing 11-45: mm/vmscan.c: should_continue_reclaim()
```

should_continue_reclaim() 仅与旨在调用内存规整（compaction）的高阶页簇分配相关。如前所述，内存规整不在本书的讨论范围内，但它是内核迁移可移动页簇（即具有可移动迁移类型的页簇，详见第 2 章第 2.5 节）的过程，也就是在物理内存中移动它们，以便将相邻的低阶空闲页簇合并为一个高阶空闲页簇。

尽管这不在讨论范围内，但它是内存回收执行方式的关键部分，因此，就像工作集逻辑一样，即使我们不深入探讨内存规整本身如何进行，检查它与内存回收的接口也是非常重要的。

<!-- page: 1034 -->

should_continue_reclaim() 函数在我们需要执行更多内存回收以释放足够的页供内存规整成功时返回 true。请注意，我们在 kswapd_try_to_sleep() 中唤醒内核内存规整线程 kcompactd，如清单 11-28 和第 11.4.3 节所示。

我们首先通过 in_reclaim_compaction() 确定这是否是受内存规整约束的内存回收，我们在清单 11-46 中检查该函数。

```text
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
Listing 11-46: mm/vmscan.c: in_reclaim_compaction()
```

in_reclaim_compaction() 函数首先检查内存规整是否已启用，导致内存回收的是阶数大于等于 4 的页簇分配（因为 PAGE_ALLOC_COSTLY_ORDER 被硬编码为 3），或者是阶数大于等于 1 的页簇分配且由于 struct scan_control->priority 小于 DEF_PRIORITY 减二，我们正处于内存回收的第四次或更多次迭代中。

回到清单 11-45 中的 should_continue_reclaim()，我们看到如果 in_reclaim_compaction() 表明该分配不适合内存规整，我们不会考虑继续内存回收。同样，如果没有回收任何页簇，我们也会中止。

然后，我们通过 compaction_suitable() 检查是否有任何可供分配的内存区处于适合内存规整的状态——如果有任何一个处于该状态，则我们退出并表明内存回收不应继续。

最后，我们检查是否有足够的非活动页簇（以基础页表示），以便我们能够回收足够的页来执行内存规整，并据此确定内存回收是否应继续。

我们通过 compact_gap() 确定我们应当拥有的可用页数量，它等于分配失败的阶数对应的基础页数量的两倍，这被认为是成功执行内存规整所需空闲页数量的良好启发式指标。

然后，我们获取非活动页簇（以基础页表示）的计数，仅当 can_reclaim_anon_pages() 为真时才包括匿名页簇，该函数首先检查是否有至少一些我们可以换出的交换页，如果没有，则检查 NUMA 降级是否可用（这是一个不在本书讨论范围内的主题）。

如果这些非活动页的总数超过我们进行内存规整所需的基础页数量，那么继续内存回收是有价值的，否则则不然。

<!-- page: 1035 -->

### 11.5.4 确定扫描平衡

如图 11-11 所示，在配置好 struct scan_control 之后执行的下一层实质性内存回收操作是 shrink_lruvec()（参见清单 11-51 和第 11.5.5 节）。

shrink_lruvec() 调用的一个关键函数是 get_scan_count()，它确定文件后备（file-backed）页簇和匿名页簇之间的扫描比例。我们在清单 11-47 中对此进行了考察（在不会混淆逻辑的情况下省略了超出范围的 cgroup 逻辑）。

```text
2731 /*
2732   * Determine how aggressively the anon and file LRU lists should be
2733   * scanned.
2734   *
2735   * nr[0] = anon inactive pages to scan; nr[1] = anon active pages to scan
2736   * nr[2] = file inactive pages to scan; nr[3] = file active pages to scan
2737   */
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
2752          if (!sc->may_swap || !can_reclaim_anon_pages(memcg, pgdat->node_id, sc
)) {
2753                  scan_balance = SCAN_FILE;
2754                  goto out;
2755           }
...
2769           /*
2770           * Do not apply any pressure balancing cleverness when the
2771           * system is close to OOM, scan both anon and file equally
2772           * (unless the swappiness setting disagrees with swapping).
2773            */
2774          if (!sc->priority && swappiness) {
2775                  scan_balance = SCAN_EQUAL;
2776                  goto out;
2777           }
2778
2779           /*
```

![Vector illustrations or tables on PDF page 1035](../images/page-1035-vector-snapshot.png)

<!-- page: 1036 -->

```text
2780           * If the system is almost out of file pages, force-scan anon.
2781            */
2782          if (sc->file_is_tiny) {
2783                  scan_balance = SCAN_ANON;
2784                  goto out;
2785           }
2786
2787           /*
2788           * If there is enough inactive page cache, we do not reclaim
2789           * anything from the anonymous working right now.
2790            */
2791          if (sc->cache_trim_mode) {
2792                  scan_balance = SCAN_FILE;
2793                  goto out;
2794           }
Listing 11-47: mm/vmscan.c: get_scan_count() Initialisation & Edge Cases
```

get_scan_count() 函数维护一个 enum_scan_balance 值，该值指示函数后半部分应如何继续——SCAN_EQUAL 表示应根据每个列表中经过优先级调整的页数来扫描每个列表，即我们不应调整可用于扫描的页数。

SCAN_ANON 表示只应扫描匿名页簇，而 SCAN_FILE 表示只应扫描文件后备页簇。

最后，SCAN_FRACT 是 get_scan_count() 运行的典型模式，它根据启发式确定的比例来分配要扫描的基础页数。

nr 输出参数指向一个大小为 4 的 unsigned long 数组，它分别定义了对匿名非活跃、匿名活跃、文件后备非活跃和文件活跃 LRU 列表应扫描多少基础页数，并且在所有情况下都会被设置。

我们首先考察清单 11-47 中的初始化和边缘情况，然后在清单 11-48 中考察 SCAN_FRACT 情况。

逻辑从初始化开始，最显著的是调用了 mem_cgroup_swappiness()。在非 cgroup 情况下，这返回系统范围的“swappiness”值，这是一个整数值，指示系统对交换到磁盘的偏好程度。其取值范围为 0 到 200，其中 0 表示完全排斥交换，200 表示仅偏好交换，100 表示两者之间平均分配。

全局 swappiness 值存储在 vm_swappiness 变量中，默认值为 60。

然后我们考虑一系列边缘情况——如果交换被禁止或者不存在交换条目，我们设置 SCAN_FILE。

如果我们已达到零优先级，因此正在扫描所有内容，并且 swappiness 非零，那么在此处我们接近内存不足

<!-- page: 1037 -->

### (OOM) 状态时，我们不调整每个 LRU 中要扫描的页数，将模式设置为 SCAN_EQUAL。

如果 struct scan_control->file_is_tiny 谓词被设置，表明文件后备页簇即将耗尽，那么我们偏好匿名页簇并将扫描模式设置为 SCAN_ANON（有关此设置的详细信息，参见清单 11-43 附近关于 shrink_node() 的讨论）。最后，如果缓存修剪模式（cache trim mode）被启用，即 struct scan_control->cache_trim_mode 被设置，这表明我们有足够的文件后备页簇可以释放，并且我们没有在抖动（thrashing）它们，因此我们偏好释放文件页簇，从而返回 SCAN_FILE（有关此设置的详细信息，参见清单 11-43 附近关于 shrink_node() 的讨论）。

**注意** 缓存修剪模式是页缓存的一个关键特性——内核会乐意用访问到的尽可能多的磁盘数据填满内存并保留它们，但同样地，它也会以同样的速度丢弃它们。一旦我们达到数据抖动的状态，或者非活跃文件 LRU 列表即将耗尽，我们就尝试平衡内存回收。

### 我们在清单 11-48 中检查 SCAN_FRACT 情况。

```text
2796          scan_balance = SCAN_FRACT;
2797           /*
2798           * Calculate the pressure balance between anon and file pages.
2799            *
2800           * The amount of pressure we put on each LRU is inversely
2801           * proportional to the cost of reclaiming each list, as
2802           * determined by the share of pages that are refaulting, times
2803           * the relative IO cost of bringing back a swapped out
2804           * anonymous page vs reloading a filesystem page (swappiness).
2805            *
2806           * Although we limit that influence to ensure no list gets
2807           * left behind completely: at least a third of the pressure is
2808           * applied, before swappiness.
2809            *
2810           * With swappiness at 100, anon and file have equal IO cost.
2811            */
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

```text
2825          denominator = ap + fp;
Listing 11-48: mm/vmscan.c: get_scan_count() Fractional Case
```

在 get_scan_count() 中计算 SCAN_FRACT 模式下要扫描的页数的划分的那部分代码（如清单 11-48 所示）中，我们确定了匿名页和文件后备页在大小为 ANON_AND_FILE（硬编码为 2）的 fraction 数组中的分子值，以及该分数的分母。

这里我们使用了缺页异常统计信息 struct scan_control->anon_cost 和 struct scan_control->file_cost，并结合了 swappiness 统计值（关于这些的简要说明，请参见第 11.5.2 节）。

这里的计算相当繁琐，因此我们逐步进行。我们首先将这些值合并为一个总成本，然后定义匿名页成本和文件成本，每个都等于总成本与相应成本值之和。

然后我们重新定义总成本为这两个值之和。这非常令人困惑，因此我们将匿名页成本记为 a，文件后备页成本记为 f，新计算的匿名成本（即 anon_cost）记为 A，新计算的文件后备成本（即 file_cost）记为 F，原始总成本（total_cost）记为 t，重新定义的总成本记为 T，并检查其形式：t = a + f A = t + a = (a + f) + a = 2a + f F = t + f = (a + f) + f = a + 2f T = A + F = 2a + f + a + 2f = 3a + 3f 从这里开始，我们使用 T、A、F 和 swappiness 参数（我们将其记为 S）来计算匿名和文件后备分数。

请注意，我们在执行整数算术时向这些值加 1，以避免除以零或乘数为零的情况，这是内核必须非常小心的地方，因为内核不允许执行浮点运算。

为了简化此计算，我们将忽略这些偏移量。

因此，将匿名页分子记为代码中的 ap，文件后备页分母记为 fp：

ap = ST

A fp = (200 −S)T

F 分母（如代码中命名）等于两者之和。我们将其记为 D：

D = ST

A + (200 −S)T

F 我们现在可以计算匿名页的比例（记为 Fra）和文件后备页的比例（记为 Frf）：

ST

Fra =

A ST

A + (200 −S)T

F

<!-- page: 1039 -->

(200 −S)T

Frf =

F ST

A + (200 −S)T

F 将分子和分母除以 T 得到：

Fra =

S A S A + 200 −S

F

Frf =

# 200 −S F S A + 200 −S

F 将分子和分母乘以 AF 可简化为：

Fra = SF SF + (200 −S)A, Frf = (200 −S)A SF + (200 −S)A

由于分母的目的仅仅是将每个分数除以分子之和，即确定匿名页和文件后备页的相对比例，让我们重新定义 D 为新的分母，并用 struct scan_control->anon_cost 和 struct scan_control->file_cost 的值（分别为 a 和 f）来表示方程：

Fra = SF

D = S(a + 2f)

D

Frf = (200 −S)A

D = (200 −S)(2a + f)

D

N O T E 为了简单起见，我们移除了加 1 的偏移情况，我们注意到在这里可以将没有缺页异常等同于缺页异常数量相等，也就是说，如果 a 和 f 等于零，可以认为它们都等于一。

匿名页的比例与 swappiness 乘以匿名缺页异常之和以及两倍的文件后备缺页异常成正比，换句话说——最多为三分之二文件后备缺页异常。

文件后备页的比例与 swappiness 的补数（回想一下，它的范围从零到两百，涵盖了从完全不交换到以牺牲所有文件后备内存回收为代价进行交换的意愿）乘以两倍匿名缺页异常之和以及文件后备缺页异常成正比，换句话说——最多为三分之二匿名缺页异常。

因此，匿名页的扫描与文件后备抖动成正比，最多占扫描量的三分之二，而文件后备页的扫描与匿名抖动成正比，最多占扫描量的三分之二。

![Vector illustrations or tables on PDF page 1039](../images/page-1039-vector-snapshot.png)

<!-- page: 1040 -->

这使得匿名扫描与匿名抖动成反比，文件后备扫描与文件后备抖动同样成反比。

这种三分之二的上限相当微妙，尽管注释暗示了这一点——我们不允许某个列表完全落后，无论抖动如何，始终提供至少三分之一的压力。

Swappiness 始终是一个主导参数，匿名扫描与其成正比，文件后备扫描与其补数成正比。

例如，如果 swappiness 等于 50，则扫描在 25% 的匿名页和 75% 的文件后备页上进行；如果它等于 150，则扫描在 75% 的匿名页和 25% 的文件后备页上进行。

如果我们检查图 11-15 中随着匿名缺页异常增加而对文件后备页簇施加的内存回收压力，我们会看到 swappiness 始终线性应用，现有的文件缺页异常会导致上升压力出现初始下降（因为这与两者之间的比率成正比），并且我们始终受到上限限制。

Swappiness=0, File Refaults=x

100%

90%

Swappiness=60, File Refaults=0

80%

Swappiness=60, File Refaults=5

70%

Swappiness=100, File Refaults=0

60%

Swappiness=100, File Refaults=5

50%

Swappiness=140, File Refaults=0

40%

File-Backed LRU Pressure

Swappiness=140, File Refaults=5

30%

20%

10%

Swappiness=200, File Refaults=x

# 0 1 2 3 4 5 6 7 8 9 10 0%

匿名缺页异常

图 11-15：文件后备内存回收压力分配示例

![Vector illustrations or tables on PDF page 1040](../images/page-1040-vector-snapshot.png)

<!-- page: 1041 -->

请注意，在图 11-15 中我们看到，在 swappiness 为 100 的情况下，我们最终总是将文件后备压力限制在三分之二。

在其他 swappiness 级别下，当匿名缺页异常显著超过文件后备缺页异常时，我们需要考虑这些方程，即确定文件后备 LRU 压力在极限情况下趋向于什么值。

让我们展开该方程：

Frf = (200 −S)(2a + f) S(f + 2a) + (200 −S)(2a + f)

如果我们假设 a 远远大于 f，则可以消除这一项：

Max(Frf) = 2a(200 −S) 2aS + 2a(200 −S)

消除 a 并展开后，我们得到：

Max(Frf) = 200 −S 200 −S/2

这可以在图 11-15 中观察到。

我们在图 11-16 中考虑等效的匿名 LRU 情况。

Swappiness=200, Anon Refaults=x

100%

90%

Swappiness=140, Anon Refaults=0

80%

Swappiness=140, Anon Refaults=5

70%

Swappiness=100, Anon Refaults=0

60%

Swappiness=100, Anon Refaults=5

50%

Swappiness=60, Anon Refaults=0

40%

匿名 LRU 压力

Swappiness=60, Anon Refaults=5

30%

20%

10%

Swappiness=0, Anon Refaults=x

# 0 1 2 3 4 5 6 7 8 9 10 0%

文件后备缺页异常

图 11-16：匿名内存回收压力分配示例

![Vector illustrations or tables on PDF page 1041](../images/page-1041-vector-snapshot.png)

<!-- page: 1042 -->

### 在图 11-16 中，我们观察到出现了相同的模式，只是 swappiness 通过从 200 中减去进行了反转。

### 执行与文件后备情况相同的任务，我们观察到在极限情况下，我们获得的最大匿名 LRU 压力如下：

### Max(Fra) = S(a + 2f) S(a + 2f) + (200 −S)(2a + f)

### 同样，在极限情况下，文件后备缺页异常很大，这意味着我们可以忽略匿名缺页异常计数，并得到：

### Max(Fra) = 2fS 2fS + f(200 −S)

### 消除 f 并展开后，我们得到：

### Max(Fra) = 2S 200 + S 这可以在图 11-16 中观察到。

现在我们已经确定了如何进行，我们回到 get_scan_count()，我们在清单 11-49 中检查实际将此应用于 nr 输出数组的代码。

```text
2826 out:
2827          for_each_evictable_lru(lru) {
2828                  int file = is_file_lru(lru);
2829                  unsigned long lruvec_size;
2830                  unsigned long low, min;
2831                  unsigned long scan;
2832
2833                  lruvec_size = lruvec_lru_size(lruvec, lru, sc->reclaim_idx);
...
2891                          scan = lruvec_size;
...
2894                  scan >>= sc->priority;
...
2903                  switch (scan_balance) {
2904                  case SCAN_EQUAL:
2905                          /* Scan lists relative to size */
2906                          break;
2907                  case SCAN_FRACT:
2908                            /*
2909                           * Scan types proportional to swappiness and
2910                           * their relative recent reclaim efficiency.
2911                           * Make sure we don't miss the last page on
2912                           * the offlined memory cgroups because of a
2913                           * round-off error.
2914                              */
2915                          scan = mem_cgroup_online(memcg) ?
2916                                 div64_u64(scan * fraction[file], denominator) :
```

![Vector illustrations or tables on PDF page 1042](../images/page-1042-vector-snapshot.png)

<!-- page: 1043 -->

```text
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
2929                    }
2930
2931                  nr[lru] = scan;
2932           }
2933 }
Listing 11-49: mm/vmscan.c: get_scan_count() Calculating Scan Balance
```

我们在清单 11-49 中检查的 get_scan_count() 部分用每个 LRU 中要扫描的页数填充输出 nr 数组。

这使用 for_each_evictable_lru() 宏分别遍历非活动匿名、活动匿名、非活动文件后备和活动文件后备 LRU，将 lru 变量设置为这些类型 enum lru_list 中的每一个。

我们通过 lruvec_lru_size() 计算每个 LRU 列表的大小，在非 cgroup 情况下，简单地根据此计数移位优先级级别来设置每个 LRU 的基本扫描页数。

对于每种扫描模式，我们查看是否需要调整扫描计数。对于 SCAN_EQUAL，根据定义我们不需要调整，因为这意味着我们简单地根据优先级调整的页数扫描每个列表。

为了确定我们是否正在检查文件后备 LRU，在每个循环开始时，我们定义使用 is_file_lru() 来确定此点的 file 布尔值。这样我们可以正确处理匿名和文件后备页簇之间的差异情况。

对于 SCAN_FRACT，我们将之前计算出的分数应用于我们需要扫描的页数。注意，如果禁用了 cgroups，mem_cgroup_online() 默认为 true。

div64_u64() 允许即使在 32 位架构上进行安全的无符号 64 位除法。

最后，对于 SCAN_FILE 和 SCAN_ANON 模式，我们将所有要扫描的页分配给匿名页或文件后备页。

在探索完此函数后，我们准备好查看它在 shrink_lruvec() 中的使用，我们在清单 11-51 和第 11.5.5 节中对此进行了检查。

<!-- page: 1044 -->

### 11.5.5 收缩 LRU 向量

```text
shrink_node()
shrink_node_memcgs()
shrink_lruvec()
shrink_list()
shrink_active_list()                     shrink_inactive_list()
shrink_page_list()
```

图 11-17：内存回收机制：收缩 LRU 向量代码路径

查看图 11-17，我们可以看到，在调用 shrink_node() 之后（详见清单 11-40 和第 11.5.3 节），接下来会调用 shrink_node_memcgs()，我们在清单 11-50 中对其进行了分析（省略了超出范围的 cgroup 和实时调度逻辑）。

```text
3136 static void shrink_node_memcgs(pg_data_t *pgdat, struct scan_control *sc)
3137 {
...
3180                  shrink_lruvec(lruvec, sc);
3181
3182                  shrink_slab(sc->gfp_mask, pgdat->node_id, memcg,
3183                                 sc->priority);
...
3192 }
Listing 11-50: mm/vmscan.c: shrink_node_memcgs()
```

shrink_node_memcgs() 函数的大部分逻辑涉及 cgroup，这超出了本书的讨论范围。不过，无论是否启用 cgroup，都会调用 shrink_lruvec() 来执行由指定的 struct scan_control 对象所配置的 NUMA 节点的内存回收，我们在清单 11-51 中对此进行了分析。

注 我们还调用了 shrink_slab()，它会使 slab 分配器释放未使用的缓存内存。然而，对此的讨论完全超出了本书的范围。

我们考察 shrink_lruvec() 在图中 11-18.

![Vector illustrations or tables on PDF page 1044](../images/page-1044-vector-snapshot.png)

<!-- page: 1045 -->

确定目标扫描在

```text
LRU vectors via get_scan_count().
```

之间如何分配。

如果处于直接回收状态且优先级为默认值（DEF_PRIORITY），则启用

“调整扫描模式”——该模式忽略

```text
struct scan_control->nr_to_reclaim
```

并回收页面直至达到目标。

如果已扫描的目标非活动匿名页和 inactive/active 文件后备页均已满足（我们忽略活动匿名页目标），则完成。

是

完成？

否

```text
Reclaim at most SWAP_CLUSTER_MAX
```

来自每个 LRU 向量

```text
tor via shrink_list().
```

是

调整模式？

否

否

```text
Reclaimed nr_to_reclaim?
```

是

如果我们已扫描完所有

启用调整的文件后备，或所有扫描模式。

匿名页，则停止。

如果非活动匿名页是

```text
low, shrink SWAP_CLUSTER_MAX pages
```

是

停止？

来自活动匿名 LRU

否

调整非活动和活动扫描

```text
vector via shrink_active_list().
```

调整 nr 目标，使我们仅针对扫描较少的 LRU 回收文件后备或匿名页中总待扫描页数更多的向量——等于 100% 减去

完成。

总待扫描页数中尚未扫描的百分比（即扫描较多的向量中，非活动 LRU 列表中的页数——减去已扫描的页数，上限为零）。

```text
Figure 11-18: shrink_lruvec() Logic
```

![Vector illustrations or tables on PDF page 1045](../images/page-1045-vector-snapshot.png)

<!-- page: 1046 -->

注 在图 11-18 中，当我们提到“扫描较多”和“扫描较少”时，指的是相对于目标扫描页数比例而言。因此，即使针对文件后备 LRU 向量和匿名 LRU 向量扫描的页数完全相同，目标扫描页数较少的那个向量被视为“扫描较多”，而目标扫描页数较多的那个向量则被视为“扫描较少”。

我们考察 shrink_lruvec() 从清单 11-51 （省略了超出范围的 cgroup、实时调度和块插桩逻辑）。

```text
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
2963          /* Record the original scan target for proportional adjustments later
*/
2964          memcpy(targets, nr, sizeof(nr));
2965
2966           /*
2967           * Global reclaiming within direct reclaim at DEF_PRIORITY is a normal
2968           * event that can occur when there is little memory pressure e.g.
2969           * multiple streaming readers/writers. Hence, we do not abort scanning
2970           * when the requested number of pages are reclaimed when scanning at
2971           * DEF_PRIORITY on the assumption that the fact we are direct
2972           * reclaiming implies that kswapd is not keeping up and it is best to
2973           * do a batch of work at once. For memcg reclaim one check is made to
2974           * abort proportional reclaim if either the file or anon lru has
already
2975           * dropped to zero at the first pass.
2976            */
2977          scan_adjusted = (!cgroup_reclaim(sc) && !current_is_kswapd() &&
2978                           sc->priority == DEF_PRIORITY);
Listing 11-51: mm/vmscan.c: shrink_lruvec() Preface
```

开头 shrink_lruvec() 如清单 11-51 以调用 get_scan_count()（参见清单 11-47 和 第 11.5.4）以确定在文件后备和匿名非活动及活动 LRU 向量中需要扫描的页数，所有这些均存储在本地 nr 数组中。

这些值随后会被复制到目标数组中，以便我们在处理过程中可以修改 nr 数组，同时保留原始的目标值。

![Vector illustrations or tables on PDF page 1046](../images/page-1046-vector-snapshot.png)

<!-- page: 1047 -->

随后，我们判断当前是否处于直接回收状态且优先级为默认级别，该级别会启用“调整”扫描（我们不考虑 cgroup 的情况，请注意，如果未启用 cgroup，cgroup_reclaim 将返回 false）。

在此模式下，我们忽略 struct scan_control->nr_to_reclaim 目标，而是简单地循环执行，直到扫描完由 nr 指定的所有页。

根据注释中的说明，这样做的理由是：我们尚未面临显著的内存压力（因为处于默认优先级），而直接回收被调用这一事实表明，否则已设置的目标不足以应对当前尚存的少量内存压力。

默认优先级 DEF_PRIORITY（硬编码为 12）会导致扫描 LRU 列表的 1/4096，因此在常规情况下这应该是相对安全的。

在确定状态并判断是否需要调整扫描模式后，我们开始核心回收循环，如清单 11-52 所示。

```text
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
2993                            }
2994                    }
...
2998                  if (nr_reclaimed < nr_to_reclaim || scan_adjusted)
2999                          continue;
Listing 11-52: mm/vmscan.c: shrink_lruvec() Main Reclaim Loop
```

只要仍有非活动匿名页、活动文件后备页和非活动文件后备页待扫描，我们就继续循环（如果只剩下活动匿名页，则单独处理）。

我们遍历每个 LRU 列表（包括活动匿名页），以最多 SWAP_CLUSTER_MAX 为一批进行回收，无论是否实际回收，该值都会立即从 nr 中递减。我们跳过没有待扫描页的 LRU 向量。

实际的内存回收是通过 shrink_list() 执行的，我们将在稍后的清单 11-55 中对其进行探讨，该函数返回实际回收的页数，我们将这些页数累加到 nr_reclaimed 中。

<!-- page: 1048 -->

在此初始回收路径执行完毕后，我们检查是否尚未扫描所有必需的页，或者是否启用了调整扫描模式（adjusted scan mode）——在这两种情况下，我们都会重复该循环，直到扫描完除计入 nr 的活动匿名页（active anonymous pages）之外的所有页。

### 完成此步骤后，我们执行回收后逻辑（post-reclaim logic），如清单 11-53 所示。

```text
3001                    /*
3002                   * For kswapd and memcg, reclaim at least the number of pages
3003                   * requested. Ensure that the anon and file LRUs are scanned
3004                   * proportionally what was requested by get_scan_count(). We
3005                   * stop reclaiming one LRU and reduce the amount scanning
3006                   * proportional to the original scan target.
3007                     */
3008                  nr_file = nr[LRU_INACTIVE_FILE] + nr[LRU_ACTIVE_FILE];
3009                  nr_anon = nr[LRU_INACTIVE_ANON] + nr[LRU_ACTIVE_ANON];
3010
3011                    /*
3012                   * It's just vindictive to attack the larger once the smaller
3013                   * has gone to zero.  And given the way we stop scanning the
3014                   * smaller below, this makes sure that we only make one nudge
3015                   * towards proportionality once we've got nr_to_reclaim.
3016                     */
3017                  if (!nr_file || !nr_anon)
3018                          break;
3019
3020                  if (nr_file > nr_anon) {
3021                          unsigned long scan_target = targets[LRU_INACTIVE_ANON]
+
3022                                                  targets[LRU_ACTIVE_ANON] + 1;
3023                          lru = LRU_BASE;
3024                          percentage = nr_anon * 100 / scan_target;
3025                  } else {
3026                          unsigned long scan_target = targets[LRU_INACTIVE_FILE]
+
3027                                                  targets[LRU_ACTIVE_FILE] + 1;
3028                          lru = LRU_FILE;
3029                          percentage = nr_file * 100 / scan_target;
3030                    }
3031
3032                  /* Stop scanning the smaller of the LRU */
3033                  nr[lru] = 0;
3034                  nr[lru + LRU_ACTIVE] = 0;
3035
3036                    /*
3037                   * Recalculate the other LRU scan count based on its original
3038                   * scan target and the percentage scanning already complete
3039                     */
```

<!-- page: 1049 -->

```text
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
3051           }
Listing 11-53: mm/vmscan.c: shrink_lruvec() Reclaim Loop Post-Processing
```

我们在清单 11-54 中考察的 shrink_lruvec() 部分旨在确保我们维持 get_scan_count() 所表达的 LRU 向量之间的比例（参见清单 11-47 和第 11.5.4 节）。

由于我们每次最多批量处理 SWAP_CLUSTER_MAX 个页（硬编码为 32 个页），我们可能会陷入一种不幸的境地：在达到或超过回收目标的同时，完全未能维持 swappiness 所断言的文件后备页（file-backed pages）与匿名页（anonymous pages）之间的比例。

此处存在的逻辑试图通过首先完全停止对已扫描最多的列表的扫描来纠正这种情况（毕竟，我们无法“取消扫描”已经扫描过的页，因此我们只能基于增加扫描来调整比例，而这在对扫描最少的列表上执行最为有效）。

我们首先分别确定文件后备页和匿名页在 inactive 和 active 列表中尚未扫描的总页数。

如果其中任何一个为零，我们就中止，因为否则我们可能会将其他列表减少到零，从而导致不必要的回收停顿（reclaim stalls）。

否则，我们继续执行，确定文件后备页或匿名页中哪一个还有最多的页尚未扫描（即扫描较少的列表），分别存储在 nr_file 和 nr_anon 中。

无论哪一个更多，我们都会清除另一个的目标，使得扫描较多的列表成为我们唯一从中回收的列表，并存储扫描较多的列表中剩余待扫描页的百分比。

此处的意图是使用该百分比，以确保扫描较少的列表具有互补的已扫描页百分比。

get_scan_count() 的输出（参见清单 11-47）使得文件后备页或匿名页的比例始终等于另一者的补数——例如，如果我们扫描 20% 的文件后备页，我们就扫描 80% 的匿名页，也就是说，一方的已扫描页比例等于 100% 减去另一方的已扫描页百分比（在根据回收优先级截断扫描计数之后）。更多细节请参见第 11.5.4 节。

<!-- page: 1050 -->

为了恢复比例性，我们在此处应用相同的逻辑——我们知道扫描较多的列表中目标页被扫描的比例，因此我们简单地针对扫描较少的列表的目标，即 100% 减去该百分比。

此外，我们减去已经扫描的页数，以便不超过目标，并将此结果限制为零。

最后，我们设置调整扫描模式（adjusted scan mode），以便此逻辑仅执行一次，并确保我们扫描页直到达到目标数量。然后我们循环回去执行调整后的扫描，如图 11-18 所示。

通过一个实际例子更容易理解这一点。考虑一种情况，其中 struct scan_control->nr_to_reclaim 字段被设置为 128，并且 get_scan_count()（参见清单 11-47）将匿名页目标设置为总共 128 个页并平均分配，将文件后备页目标设置为总共 256 个页并平均分配。

我们从表 11-1 中显示的页回收目标开始。

表 11-1：比例性示例第 1 部分

LRU Target Scan Target% Anonymous Inactive 64 10% Anonymous Active 64 10% File-backed Inactive 256 40% File-backed Active 256 40%

请注意，这意味着偏向文件后备页的 80%/20% 分割。在遍历每个 LRU 向量一次之后，假设所有页都被回收，我们达到了 struct scan_control->nr_to_reclaim 的目标值。

然而，这并没有导致任何比例性的扫描，事实上，我们只是均匀地扫描了所有列表，如表 11-2 所示。

表 11-2：比例性示例第 2 部分

LRU Remaining Scan Scanned Scanned% Scanned/Target% Anonymous Inactive 32 32 25% 50% Anonymous Active 32 32 25% 50% File-backed Inactive 224 32 25% 12.5% File-backed Active 224 32 25% 12.5%

表 11-2 完美地展示了这个问题。我们达到了回收目标，但扫描的比例与 get_scan_count()（参见清单 11-47）所指定的内容毫无关系。

此外，我们可以非常清楚地看到，从匿名页的角度来看，我们几乎没有操作空间——再多一批 SWAP_CLUSTER_MAX 个页，我们将耗尽匿名 LRU 向量，这将是荒谬的，因为我们的意图是扫描显著更多的文件后备页。

因此，仅仅扫描那些扫描较少的页，即剩余待扫描页数较多的页，这一明智之举变得显而易见。

![Vector illustrations or tables on PDF page 1050](../images/page-1050-vector-snapshot.png)

<!-- page: 1051 -->

我们有 448 个文件后备页可供扫描，而匿名页仅有 64 个，因此通过扫描更多的文件后备页，我们能够更好地纠正当前状况。

在此例中，我们看到在清单 11-53 所示算法中使用的百分比等于 32 除以目标值 64，即 50%。

这导致每个非活动文件后备 LRU 向量和活动文件后备 LRU 向量的目标值为 256 的 50%，即 128，减去已扫描的 32 页，剩下每个向量的目标值为 96，总计 192 页，这些页仅在调整扫描模式下扫描文件后备 LRU 向量。

假设我们成功按这些比例进行扫描，我们将得到如表 11-3 所示的最终汇总结果。

表 11-3：比例示例第 3 部分

LRU 已扫描 已扫描% 已扫描/目标% 匿名 非活动 32 10% 50% 匿名 活动 32 10% 50% 文件后备 非活动 128 40% 50% 文件后备 活动 128 40% 50%

我们在表 11-3 中可以看到每个 LRU 向量的最终扫描计数，即从匿名页列表中扫描的原始 32 页，以及文件后备向量中原始的 32 页加上增加的 96 页。

我们将扫描（并可能回收）320 页，这是目标回收数量的两倍半，但我们保持了所需的比例。

**注** 我们达到了 get_scan_count()（参见清单 11-47）目标值的 50%，但在低于默认优先级的间接回收或直接回收中，我们并不打算达到这些目标值，而是达到或超过请求回收的页数。

当此逻辑完成或如前所述提前退出时，我们执行如清单 11-54 所示的循环后逻辑。

```text
3053          sc->nr_reclaimed += nr_reclaimed;
3054
3055           /*
3056           * Even if we did not try to evict anon pages at all, we want to
3057           * rebalance the anon lru active/inactive ratio.
3058            */
3059          if (can_age_anon_pages(lruvec_pgdat(lruvec), sc) &&
3060              inactive_is_low(lruvec, LRU_INACTIVE_ANON))
3061                  shrink_active_list(SWAP_CLUSTER_MAX, lruvec,
3062                                     sc, LRU_ACTIVE_ANON);
3063 }
Listing 11-54: mm/vmscan.c: shrink_lruvec() Suffix
```

在 shrink_lruvec() 的末尾，如清单 11-54 所示，我们执行直接检查，以确定我们是否可以老化匿名页，即

![Vector illustrations or tables on PDF page 1051](../images/page-1051-vector-snapshot.png)

<!-- page: 1052 -->

can_age_anon_pages() 是否返回 true。除了 NUMA 降级（NUMA demotion）的情况外，这仅仅是检查我们是否至少有一个可用的交换页。

然后我们检查非活动匿名 LRU 向量是否按比例较小，我们通过 inactive_is_low() 进行检查（参见清单 11-42 和第 11.5.3 节）。

如果是，则我们通过 shrink_active_list() 收缩活动列表（参见清单 11-56 和第 11.5.7 节）。

**注** 鉴于我们在第 11.4.4 节关于间接回收中提到的活动匿名页簇的一致老化，我们在间接回收中特别关注维持足够大的非活动匿名页簇 LRU 列表，因为 get_scan_count() 很可能表明不应回收匿名活动页簇（例如在缓存修剪模式下）。详见第 11.5.7 节。

### 11.5.6 收缩单个 LRU 列表

```text
shrink_node()
shrink_node_memcgs()
shrink_lruvec()
shrink_list()
shrink_active_list()                     shrink_inactive_list()
shrink_page_list()
```

图 11-19：回收机制：收缩单个 LRU 列表的代码路径

我们现在处于单个 LRU 向量的粒度级别，无论是文件后备还是匿名，非活动还是活动，该向量由 shrink_list() 函数收缩，我们在清单 11-55 中对其进行考察。这是在 shrink_lruvec() 中调用的（参见清单 11-51），如第 11.5.5 节所述。

```text
2663 static unsigned long shrink_list(enum lru_list lru, unsigned long nr_to_scan,
2664                                   struct lruvec *lruvec, struct scan_control *
sc)
2665 {
2666          if (is_active_lru(lru)) {
2667                  if (sc->may_deactivate & (1 << is_file_lru(lru)))
2668                          shrink_active_list(nr_to_scan, lruvec, sc, lru);
2669                    else
2670                          sc->skipped_deactivate = 1;
2671                  return 0;
2672           }
```

![Vector illustrations or tables on PDF page 1052](../images/page-1052-vector-snapshot.png)

<!-- page: 1053 -->

```text
2673
2674          return shrink_inactive_list(nr_to_scan, lruvec, sc, lru);
2675 }
Listing 11-55: mm/vmscan.c: shrink_list()
```

shrink_list() 函数相当直接——如果 LRU 是活动的，无论是文件后备还是匿名（通过 is_active_lru() 检查），那么我们检查是否允许执行页簇去激活（folio deactivation），通过 struct scan_control->may_deactivate 字段，并使用 is_file_lru() 确定此 LRU 是否为文件后备，从而适当地偏移至 DEACTIVATE_ANON 或 DEACTIVATE_FILE。

如果是，则我们通过 shrink_active_list() 收缩活动列表，即在 LRU 向量中去激活页簇（参见清单 11-56），如第 11.5.7 节所述。如果不允许这样做，我们设置 struct scan_control->skipped_deactivate 字段，以便如果直接回收调用了此回收，do_try_to_free_pages() 函数（参见清单 11-20 和第 11.3 节）可以选择根据需要强制去激活。如果这是一个非活动 LRU，则我们执行非活动列表收缩，换句话说，通过 shrink_inactive_list() 进行回收（参见清单 11-61），我们在第 11.5.9 节中对此进行探讨。

### 11.5.7 缩减活动列表

间接回收

```text
balance_pgdat()
shrink_node()
age_active_anon()
shrink_node_memcgs()
```

如果匿名页

```text
shrink_lruvec()
```

非活动列表较低

如果匿名页非活动列表较低

如果可以停用

```text
shrink_list()
```

页

```text
shrink_active_list()                             shrink_inactive_list()
shrink_page_list()
```

图 11-20：回收机制：缩减活动列表代码路径

如第 11.2 节所述，并在第 11.5.9 节中更详细地描述，存在一个活动 LRU 列表和一个非活动 LRU 列表。页簇通常从非活动列表开始，然后在回收时检查它们自上次检查以来是否被访问过（通过硬件实现但可由软件重置的已访问页表标志）。如果是这样，它们会被标记为已引用，当再次遇到时，如果再次被访问，则会被提升到活动列表。

![Vector illustrations or tables on PDF page 1053](../images/page-1053-vector-snapshot.png)

<!-- page: 1054 -->

从活动列表降级通常发生在发生抖动（thrashing）时，或者当非活动列表变得足够小，以至于从活动列表转移到非活动列表变得有意义时。

一般来说，回收更倾向于持续扫描文件后备页簇，因此调用 shrink_list()（参见清单 11-55），其中 struct scan_control->may_deactivate 设置了 DEACTIVATE_FILE 标志。

然而，匿名页簇可能不会如此一致地被处理，因此我们必须做出额外努力以确保一致地停用页簇，因此我们主动将页簇从活动匿名列表移动到非活动列表，即在间接回收（参见第 11.4.4 节）和执行 LRU 向量缩减（参见第 11.5.5 节）时停用它们。

在所有情况下，这种停用仅发生在发生抖动时，或者当非活动列表太小而无法维持 inactive_is_low()（参见清单 11-42 和第 11.5.3 节）所确定的非活动列表和活动列表之间的期望平衡时。

将页簇从活动列表移动到非活动列表的函数是 shrink_active_list()，我们在清单 11-56 中对其进行探索（省略了范围外的统计更新、实时内核调度逻辑、缓冲区头处理、cgroup 处理以及跟踪钩子）。

```text
2492 /*
2493   * shrink_active_list() moves folios from the active LRU to the inactive LRU.
2494   *
2495   * We move them the other way if the folio is referenced by one or more
2496   * processes.
2497   *
2498   * If the folios are mostly unmapped, the processing is fast and it is
2499   * appropriate to hold lru_lock across the whole operation.  But if
2500   * the folios are mapped, the processing is slow (folio_referenced()), so
2501   * we should drop lru_lock around each folio.  It's impossible to balance
2502   * this, so instead we remove the folios from the LRU while processing them.
2503   * It is safe to rely on the active flag against the non-LRU folios in here
2504   * because nobody will play with that bit on a non-LRU folio.
2505   *
2506   * The downside is that we have to touch folio->_refcount against each folio.
2507   * But we had to alter folio->flags anyway.
2508   */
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

```text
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
2550                    }
...
2560                  /* Referenced or rmap lock contention: rotate */
2561                  if (folio_referenced(folio, 0, sc->target_mem_cgroup,
2562                                       &vm_flags) != 0) {
2563                            /*
2564                           * Identify referenced, file-backed active folios and
2565                           * give them one more trip around the active list. So
2566                           * that executable code get better chances to stay in
2567                           * memory under moderate memory pressure.  Anon folios
2568                           * are not likely to be evicted by use-once streaming
2569                           * IO, plus JVM can create lots of anon VM_EXEC folios
,
2570                           * so we ignore them here.
2571                              */
2572                          if ((vm_flags & VM_EXEC) && folio_is_file_lru(folio))
{
2573                                  nr_rotated += folio_nr_pages(folio);
2574                                  list_add(&folio->lru, &l_active);
2575                                  continue;
2576                            }
2577                    }
2578
2579                  folio_clear_active(folio);      /* we are de-activating */
```

<!-- page: 1056 -->

```text
2580                  folio_set_workingset(folio);
2581                  list_add(&folio->lru, &l_inactive);
2582           }
2583
2584           /*
2585           * Move folios back to the lru list.
2586            */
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
Listing 11-56: mm/vmscan.c: shrink_active_list()
```

shrink_active_list() 函数维护三个列表——l_hold 包含我们从其 LRU 列表中隔离出来的页簇，l_active 包含我们打算放回活动列表的页簇，l_inactive 包含我们打算通过将其放置在非活动列表末尾来停用的页簇。

我们首先通过 lru_add_drain() 排空任何已缓存以在每批满时放入 LRU 向量的批量页簇（有关页簇批次的更多信息，参见第 11.7 节）（参见清单 11-110 和第 11.7.12 节）。在此之后，我们获取 struct lruvec 周围的锁。当 cgroup 未生效时，此数据结构是一个每节点（per-node）结构，包含每个单独的 LRU 向量。有关此数据结构的更多信息，参见第 11.2.1 节。

**注意** struct lruvec->lru_lock 锁竞争非常激烈，因此内核会尽最大努力尝试最小化持有此锁的时间。

在获取 LRU 锁后，我们从列表中隔离 LRU 页簇并将它们放入 l_hold 列表，尝试扫描 nr_to_scan 个页，并将实际扫描的数量放入 nr_scanned。

我们通过 isolate_lru_pages() 完成此操作，我们在清单 11-57 和第 11.5.8 节中对其进行研究。这还会增加每个隔离页簇的引用计数，将其固定在内存中。

该函数返回被隔离的页簇中包含的基础页（base pages）数量，我们将此值存储在 nr_taken 中。

在页簇被隔离后，我们迅速释放锁并遍历 l_hold 列表。

我们像内存回收本身那样反向遍历该列表，通过查看列表尾部并使用 lru_to_folio() 获取该页簇。

<!-- page: 1057 -->

每个被添加到隔离页簇列表中的页簇，其 struct folio->lru 列表节点字段都引用了它在 l_hold 中的位置。

因此，我们通过 list_del() 将该页簇从此列表中移除，以便将其放入我们认为合适的列表中。

然后，我们仔细检查该页簇是否被 mlock() 锁定或标记为不可驱逐（unevictable）。如果是，我们中止操作，并通过 folio_putback_lru() 将该页簇放回适当的 LRU 列表（这最终会调用 folio_add_lru()，参见清单 11-88 和第 11.7.5 节，它还会降低该页簇的引用计数）。

我们考虑一种边缘情况——如果自我们上次检查以来，该页簇在任何映射中都被访问过（由硬件页表访问标志确定，即硬件置位、软件清位），并且由反向映射函数 folio_referenced() 确定（参见第 7 章），且该页簇是文件支持的并映射了可执行代码，我们就简单地将其无限期地保留在活动列表中，并将该页簇添加到 l_active 列表。

在所有其他情况下，我们清除 PG_active 标志，设置 PG_workingset 标志以表明该页簇曾经处于活动状态（关于工作集的简要概述，参见第 11.5.2 节），并将该页簇添加到 l_inactive 列表。

循环完成后，当我们修改 LRU 向量时，我们再次获取 struct lruvec->lru_lock 锁，通过 move_pages_to_lru() 将每个页簇移动到适当的列表中（关于此操作的探索，参见清单 11-60 和第 11.5.8 节）。我们对非活动页簇和活动页簇分别执行此操作。

然后，我们处理 move_pages_to_lru() 操作方式中的一个特殊细节——如果在降低隔离提供的页簇引用计数时，我们发现现在应该释放该页簇，我们会将其批量处理，move_pages_to_lru() 会将待释放的页簇放置在其提供的输入列表中。

我们通过 list_splice() 将这两个列表合并到 l_active 中，然后将其提交给 free_unref_page_list() 以将页簇释放给物理分配器（关于物理内存分配器的详细信息，参见第 2 章）。

**注意** 重要的是，我们看到页簇只是从活动列表无偏见地（除了 VM_EXEC 边缘情况外）转移到非活动列表，没有进行任何决策——一旦活动列表需要被清空，这些页簇就会被放入非活动列表并面临潜在的内存回收。

### 11.5.8 隔离 LRU 页簇

我们将缩小 LRU 列表的操作分为两部分：从列表中隔离页簇，并在此过程中确保它们是稳定的且未在我们脚下发生变化；以及实际缩小它们。

LRU 页簇的隔离由 isolate_lru_pages() 执行，我们从清单 11-57 开始对其进行考察（省略了超出范围的数据预取逻辑、跟踪钩子和统计记录）。

该函数假设 struct lruvec->lru_lock 已被持有。

```text
2117 /*
2118   * Isolating page from the lruvec to fill in @dst list by nr_to_scan times.
```

<!-- page: 1058 -->

```text
2119   *
2120   * lruvec->lru_lock is heavily contended.  Some of the functions that
2121   * shrink the lists perform better by taking out a batch of pages
2122   * and working on them outside the LRU lock.
2123   *
2124   * For pagecache intensive workloads, this function is the hottest
2125   * spot in the kernel (apart from copy_*_user functions).
2126   *
2127   * Lru_lock must be held before calling this function.
2128   *
2129   * @nr_to_scan: The number of eligible pages to look through on the list.
2130   * @lruvec:     The LRU vector to pull pages from.
2131   * @dst:        The temp list to put pages on to.
2132   * @nr_scanned: The number of pages that were scanned.
2133   * @sc:         The scan_control struct for this reclaim session
2134   * @lru:        LRU list id for isolating
2135   *
2136   * returns how many pages were moved onto *@dst.
2137   */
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
Listing 11-57: mm/vmscan.c: isolate_lru_pages() Preface
```

我们通过建立局部变量来开始 isolate_lru_pages()，其中包括 folios_skipped 列表，该列表存储我们因各种原因选择跳过的页簇。

我们将 src 列表设置为我们要从中隔离页簇的 LRU 向量，该向量由输入参数 enum lru_list 确定，它指定这是 struct lruvec 的非活动匿名、活动匿名、非活动文件支持还是活动文件支持 LRU 列表。

### 完成上述步骤后，我们遍历该列表中包含的页簇，如清单 11-58 所示。

```text
2153          while (scan < nr_to_scan && !list_empty(src)) {
2154                  struct list_head *move_to = src;
2155                  struct folio *folio;
2156
```

<!-- page: 1059 -->

```text
2157                  folio = lru_to_folio(src);
...
2160                  nr_pages = folio_nr_pages(folio);
2161                  total_scan += nr_pages;
2162
2163                  if (folio_zonenum(folio) > sc->reclaim_idx) {
...
2165                          move_to = &folios_skipped;
2166                          goto move;
2167                    }
2168
2169                    /*
2170                   * Do not count skipped folios because that makes the function
2171                   * return with no isolated folios if the LRU mostly contains
2172                   * ineligible folios.  This causes the VM to not reclaim any
2173                   * folios, triggering a premature OOM.
2174                   * Account all pages in a folio.
2175                     */
2176                  scan += nr_pages;
2177
2178                  if (!folio_test_lru(folio))
2179                          goto move;
2180                  if (!sc->may_unmap && folio_mapped(folio))
2181                          goto move;
2182
2183                    /*
2184                   * Be careful not to clear the lru flag until after we're
2185                   * sure the folio is not being freed elsewhere -- the
2186                   * folio release code relies on it.
2187                     */
2188                  if (unlikely(!folio_try_get(folio)))
2189                          goto move;
2190
2191                  if (!folio_test_clear_lru(folio)) {
2192                          /* Another thread is already isolating this folio */
2193                          folio_put(folio);
2194                          goto move;
2195                    }
2196
2197                  nr_taken += nr_pages;
...
2199                  move_to = dst;
2200 move:
2201                  list_move(&folio->lru, move_to);
2202           }
Listing 11-58: mm/vmscan.c: isolate_lru_pages() Main Loop
```

<!-- page: 1060 -->

在清单 11-58 中探讨的 `isolate_lru_pages()` 部分，我们遍历输入 LRU 向量中的页簇，并通过 `lru_to_folio()` 提取列表中的尾部项。

**注意** 提醒一下——页簇被添加到 LRU 链表的头部，并从尾部读取（由内存回收读取）。因此，当我们在隔离过程中从 LRU 列表的尾部读取页簇时，这符合这些列表的预期工作方式。

我们尚未将页簇从 LRU 列表中提取出来，并且对此操作非常谨慎。首先，我们通过 `folio_nr_pages()` 确定页簇中包含的基础页数量，并将其添加到已扫描页簇的累计总数 `total_scan` 中。

请注意，我们将 `scan` 维护为非跳过页簇的计数，并在循环中将此值与 `nr_to_scan` 进行比较，以确保我们不会仅仅扫描不合格的页簇却最终没有隔离任何页簇。

每个页簇最终的去向取决于 `move_to` 变量，我们将其初始化为 `src`，即简单地将页簇放回其原始列表。

如果页簇存在于比触发内存回收的失败分配所能分配的最大内存区更高的内存区中（有关节点和内存区的详细讨论，请参阅第 2.4 节和第 2 章），如存储在 `struct scan_control->reclaim_idx` 中，则该页簇会被跳过。

其他我们扫描但未能隔离页簇的情况并不构成该页簇被跳过，因此在这种情况下，我们将这些页簇计为已扫描但未隔离。

如果我们发现页簇由于某种原因已经从 LRU 中移除，即 `PG_lru` 标志未设置，我们通过 `list_move()` 将页簇移回输入列表的头部。

**注意** 这些列表操作是安全的，因为假设在此函数中我们持有 `struct lruvec->lru_lock`。

同样，如果根据 `struct scan_control->may_unmap` 确定我们无法解除页簇的映射，且根据 `folio_mapped()` 确定页簇具有升高的映射计数，那么我们也将其移回源列表。

在考虑了这些边缘情况后，我们尝试通过 `folio_try_get()` 增加页簇的引用计数。如果页簇锁存在竞争，我们不会等待它，而是直接不隔离该页簇。

最后，如果在增加页簇的引用计数后，当我们尝试清除 `PG_lru` 标志时发现它不再被标记为在 LRU 上，则我们假设另一个线程正在隔离该页簇，于是丢弃引用计数并中止操作，将页簇放回其原始 LRU 列表。

排除这些情况后，我们增加 `nr_taken`，该变量为我们维护一个已隔离页簇的计数，以便返回给调用者，并将 `move_to` 设置为调用者指定的目标列表。

我们在清单 11-59 中查看此循环之后的操作。

```text
2204           /*
2205           * Splice any skipped folios to the start of the LRU list. Note that
2206           * this disrupts the LRU order when reclaiming for lower zones but
```

<!-- page: 1061 -->

```text
2207           * we cannot splice to the tail. If we did then the SWAP_CLUSTER_MAX
2208           * scanning would soon rescan the same folios to skip and waste lots
2209           * of cpu cycles.
2210            */
2211          if (!list_empty(&folios_skipped)) {
...
2214                  list_splice(&folios_skipped, src);
...
2222           }
2223          *nr_scanned = total_scan;
...
2228          return nr_taken;
2229 }
Listing 11-59: mm/vmscan.c: isolate_lru_pages() Suffix
```

清单 11-59 中检查的 `isolate_lru_pages()` 部分首先将 `folios_skipped` 中的页簇放回源列表，将它们放在队列的末尾（通过将它们放在列表的头部），以便在遍历 `SWAP_CLUSTER_MAX` 批次的页簇时，我们不会反复扫描相同的被跳过的页簇。

最后，我们将扫描的总页数（包括被跳过的页）输出到输出参数 `nr_scanned`，并返回已隔离的页数。

在隔离页簇时，这些页簇被维护在一个本地列表中，之后需要放回它们所属的列表。这是由 `move_pages_to_lru()` 执行的，我们在清单 11-60 中对其进行探讨（省略调试检查和超出范围的工作集钩子以及大页处理）。

### 此函数还假设 struct lruvec->lru_lock 已被持有。

```text
2317 /*
2318   * move_pages_to_lru() moves folios from private @list to appropriate LRU list
.
2319   * On return, @list is reused as a list of folios to be freed by the caller.
2320   *
2321   * Returns the number of pages moved to the given lruvec.
2322   */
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

```text
2336                          folio_putback_lru(folio);
2337                          spin_lock_irq(&lruvec->lru_lock);
2338                          continue;
2339                    }
2340
2341                    /*
2342                   * The folio_set_lru needs to be kept here for list integrity.
2343                   * Otherwise:
2344                   *   #0 move_pages_to_lru             #1 release_pages
2345                   *   if (!folio_put_testzero())
2346                   *                                    if (folio_put_testzero()
)
2347                   *                                      !lru //skip lru_lock
2348                   *     folio_set_lru()
2349                   *     list_add(&folio->lru,)
2350                   *                                        list_add(&folio->lru
,)
2351                     */
2352                  folio_set_lru(folio);
2353
2354                  if (unlikely(folio_put_testzero(folio))) {
2355                          __folio_clear_lru_flags(folio);
...
2362                                  list_add(&folio->lru, &folios_to_free);
2363
2364                          continue;
2365                    }
...
2372                  lruvec_add_folio(lruvec, folio);
2373                  nr_pages = folio_nr_pages(folio);
2374                  nr_moved += nr_pages;
...
2377           }
2378
2379           /*
2380           * To save our caller's stack, now use input list for pages to free.
2381            */
2382          list_splice(&folios_to_free, list);
2383
2384          return nr_moved;
2385 }
Listing 11-60: mm/vmscan.c: move_pages_to_lru()
```

move_pages_to_lru() 函数从尾部遍历列表，通过 lru_to_folio() 提取每个实例中的页簇，并通过 list_del() 将该页簇从输入列表中删除。

<!-- page: 1063 -->

与 shrink_active_list() 一样，我们通过 folio_evictable() 检查以确保该页簇未被 mlock() 锁定或未被标记为不可回收（unevictable）；如果是这种情况，我们通过 folio_putback_lru() 将该页簇放回适当的 LRU 列表（这最终会调用 folio_add_lru()，参见清单 11-88 和第 11.7.5 节，它还会降低该页簇的引用计数）。

执行此检查后，我们设置 PG_lru 标志（注意注释中描述的微妙时序），然后降低被隔离页簇的引用计数。

现在我们处理由于页簇被隔离而导致的引用计数升高是最后一个剩余引用计数的情况。我们希望尝试批量处理此类情况，以便一次性删除它们，而不是逐个删除，因此将这些页簇添加到 folios_to_free 列表中，在此之前已清除其 LRU 特定的 PG_lru、PG_active 和 PG_unevictable 页标志，然后跳过到下一个页簇。

否则，我们通过 lruvec_add_folio() 将该页簇添加到指定的 LRU 列表中（参见清单 11-13 和第 11.2.2 节）。

然后，我们通过 folio_nr_pages() 统计已移动的基础页数量，并将其累加到 nr_moved 中。

最后，我们将所有待释放的页簇放置在输入列表中，以便调用者释放（这样做是为了效率），然后返回已移动的页簇的基础页计数。

### 11.5.9 收缩非活动列表

```text
shrink_node()
shrink_node_memcgs()
shrink_lruvec()
shrink_list()
shrink_active_list()                     shrink_inactive_list()
shrink_page_list()
```

图 11-21：回收机制：收缩非活动列表

收缩非活动 LRU 列表是在内核中执行实际内存回收的地方，而其余的所有回收逻辑都旨在控制这一过程的进行方式。

这发生在 shrink_inactive_list() 中，我们在清单 11-61 中对其进行考察（省略了超出范围的 cgroup 逻辑、统计更新和跟踪钩子）。

```text
2401 static unsigned long
2402 shrink_inactive_list(unsigned long nr_to_scan, struct lruvec *lruvec,
```

![Vector illustrations or tables on PDF page 1063](../images/page-1063-vector-snapshot.png)

<!-- page: 1064 -->

```text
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
2426           }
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

```text
2462
2463           /*
2464           * If dirty pages are scanned that are not queued for IO, it
2465           * implies that flushers are not doing their job. This can
2466           * happen when memory pressure pushes dirty pages to the end of
2467           * the LRU before the dirty limits are breached and the dirty
2468           * data has expired. It can also happen when the proportion of
2469           * dirty pages grows not through writes but through memory
2470           * pressure reclaiming all the clean cache. And in some cases,
2471           * the flushers simply cannot keep up with the allocation
2472           * rate. Nudge the flusher threads in case they are asleep.
2473            */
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
Listing 11-61: mm/vmscan.c: shrink_inactive_list()
```

我们从 shrink_inactive_list() 开始，初始化若干局部变量，其中包括用于存储我们希望考虑进行内存回收的已隔离页簇的 page_list。

随后，我们检查是否需要限制内存回收——如果当前处于大量任务在重度内存压力下尝试分配内存的状态，每个任务都隔离了大量页簇以考虑进行内存回收，这可能导致 LRU 链表被缩减到过小，从而无法被有效扫描。

在这种情况下，我们执行内存回收限速（参见第 11.6 节）。我们通过 too_many_isolated() 来确定是否有必要这样做，我们在清单 11-62 中对其进行了考察（省略了超出范围的 cgroup 逻辑）。

```text
2273 /*
2274   * A direct reclaimer may isolate SWAP_CLUSTER_MAX pages from the LRU list and
2275   * then get rescheduled. When there are massive number of tasks doing page
2276   * allocation, such sleeping direct reclaimers may keep piling up on each CPU,
2277   * the LRU list will go small and be scanned faster than necessary, leading to
2278   * unnecessary swapping, thrashing and OOM.
2279   */
2280 static int too_many_isolated(struct pglist_data *pgdat, int file,
```

<!-- page: 1066 -->

```text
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
2298           }
2299
2300           /*
2301           * GFP_NOIO/GFP_NOFS callers are allowed to isolate more pages, so
they
2302           * won't get blocked by normal direct-reclaimers, forming a circular
2303           * deadlock.
2304            */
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
Listing 11-62: mm/vmscan.c: too_many_isolated()
```

too_many_isolated() 函数仅考虑直接回收的情况，因为后台回收不会像直接回收那样以病态方式扩展。

我们统计 LRU 中存在的非活动页数量，并将其与已隔离页的总数进行比较。如果已隔离页的数量超过非活动页数量的八分之一，则表明已隔离页过多。

注 在 GFP_NOIO 或 GFP_NOFS 分配的情况下，如果触发回收的失败分配不允许 I/O 或文件系统访问，我们允许已隔离页的数量增长到与非活动页数量相同，以避免死锁。

如果我们确定已隔离页并未过多，就会通过 wake_throttle_isolated() 唤醒任何因此而被限速的线程。

<!-- page: 1067 -->

回到 shrink_inactive_list() 和 清单 11-61，我们看到，在这种情况下 too_many_isolated（）表示我们确实存在过多的已隔离页簇，因此我们通过 reclaim_throttle() 设置 VMSCAN_THROTTLE_ISOLATED 标志（参见清单 11-75 在 11.6).

如果在休眠期间出现了致命信号，我们会提前退出；否则，我们会再次检查，如果这种情况再次发生，则退出该函数并指示失败。

完成此检查后，我们确保任何包含本应位于 LRU 上但尚未刷新到 LRU 的页簇的页簇批次，都会立即通过 lru_add_drain() 排空到 LRU 中（参见清单 11-110 和第 11.7.12 节）。我们获取 struct lruvec->lru_lock，并通过 isolate_lru_pages() 隔离 LRU 页簇以供我们检查（参见清单 11-57 和第 11.5.8 节），随后释放该锁；如果未能隔离任何页簇，则退出并指示失败。

在页簇被隔离且确认可以继续进行内存回收后，我们通过调用 shrink_page_list() 来执行回收，该函数是内存回收机制的核心，我们将在稍后的清单 11-63 中对其进行详细分析。

此函数返回已回收的基页数量，并将该值存储在 nr_reclaimed 中。

任何未被回收的页簇都将保留在 page_list 中，因此我们需要将这些页簇移动到相应的 LRU 列表。我们在 struct lruvec->lru_lock 的保护下，通过 move_pages_to_lru() 来完成这一操作（参见清单 11-60 和第 11.5.8 节）。完成此操作后，我们调用 lru_note_cost() 来统计成功换出到磁盘的脏页簇。有关此操作的更多详细信息，请参见清单 11-39 和第 11.5.2.1 节。

完成此操作后，我们释放任何 move_pages_to_lru() 指示应被释放（再次参见清单 11-60 以及第 11.5.8 （详见 free_unref_page_list().

完成此操作后，如果似乎有太多脏页簇未通过 wakeup_flusher_threads（参见清单 10-35 以及第 10.11 有关此内容的详细信息，请参阅第 10），并在返回回收的基础页数之前更新 struct scan_control 的统计信息。

我们考察关键 shrink_page_list图 11- 22.

![Vector illustrations or tables on PDF page 1067](../images/page-1067-vector-snapshot.png)

<!-- page: 1068 -->

否

到循环后

页簇是否仍留在列表中？

到保留

是

如果这是 kswapd，且这是我们第二次看到该页簇不可驱逐，或者它已被映射且我们正处于回写饱和状态

否

如果页簇锁存在竞争，第二次我们看到该页簇不可驱逐，或者它已被映射且我们正处于回写饱和状态

可以考虑吗？

```text
struct scan_control->may_unmap is
```

页簇（设置了 PGDAT_WRITEBACK），为假，我们不能考虑该页簇。

标记为立即回写。

是

是

立即回写？

页簇在回写中？

到激活

是

否 否 是

```text
Set PG_reclaim flag.
```

检查自上次检查以来是否有

将作为

设置为立即

```text
Mapped VM_LOCKED?
```

映射访问过该页簇 回写 回写。

```text
via folio_check_references().
```

否 完成。

是

自上次检查以来被访问过？ PG_referenced 之前。 set/refs>1？

到激活

是

否 是

VM_EXEC 文件页簇？ 到保留 设置 PG_referenced 标志。

否 否

是

否

是

交换空间支持，不在交换缓存中？ 否 I/O 分配或可能被固定？ 成功？

否

是

```text
add_to_swap()
```

否

已映射？

try_to_unmap() 仍然已映射？ 到激活

是

是 否

否

脏页？

是

如果页簇之前设置了 PG_referenced，或者无法进入

否

文件页簇？

```text
file system or struct scan_control->may_writepage
```

否

惰性释放？

为假，我们不能将 out/swap 换出。

是

是

否

```text
Only kswapd can
```

是

是 换出文件页簇，

冻结？

可以换出？

仅当之前

否

文件页换出？

到保留

到保留

```text
flagged PG_reclaim, and
No
Yes
PAGE_KEEP
```

否

失败 脏页饱和

```text
pageout()
```

从

```text
Set PG_reclaim
```

页簇（设置了 PGDAT_DIRTY）。

页缓存条目

```text
PAGE_ACTIVATE          PAGE_SUCCESS
```

到激活

是 或交换缓存通过

WB/dirty？

```text
PAGE_CLEAN
__remove_mapping()
```

否

否 是

到释放页

锁定页簇？

### 图 11-22：shrink_page_list() 主循环逻辑

![PDF 第 1068 页上的矢量插图或表格](../images/page-1068-vector-snapshot.png)

<!-- page: 1069 -->

我们在清单 11-63 中检查 shrink_page_list()（省略了实时调度钩子、cgroup 逻辑、调试断言、大页逻辑、NUMA 降级、统计更新、缓冲区头释放以及热插拔支持）。

```text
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
Listing 11-63: mm/vmscan.c: shrink_page_list() Preface & Loop Start
```

我们首先初始化局部状态，包括列表 ret_pages，其中包含我们将返回给调用者的页簇，以便调用者将其放入适当的 LRU 列表（如果我们未能回收它们）；以及 free_pages，用于存放那些我们

<!-- page: 1070 -->

成功回收并因此准备释放的页簇，我们将在操作结束时批量释放它们。

在循环中，我们通过 lru_to_folio() 从隔离页簇输入列表的尾部读取一个页簇，并通过 list_del() 将该页簇从输入列表中删除。

**注意** 我们随后在每次迭代的末尾追加（即拼接）那些未被回收且需要返回给调用者以重新放回适当 LRU 的空输入列表。

在每次迭代中，我们乐观地尝试锁定页簇——当我们还有其他可供考虑回收的页簇时，我们不希望被阻塞。如果我们无法锁定，则保留该页簇并将其旋转到列表的末尾（我们在清单 11-69 中检查这些标签中的每一个）。

如果页簇无法被驱逐（被 mlock() 锁定或如 folio_evictable() 检查所示被标记为不可驱逐），则我们将其激活，以便它让位于那些可以被回收的页簇。

最后，如果页簇被用户态映射，但 struct scan_control->may_unmap 为 false，则我们不允许解除映射，因此无法回收它，于是保留该页簇并将其旋转到列表的末尾。

在确保我们可以继续之后，我们检查处于回写状态的页簇，这在清单 11-64 中进行了检查。

```text
1636                    /*
1637                   * The number of dirty pages determines if a node is marked
1638                   * reclaim_congested. kswapd will stall and start writing
1639                   * folios if the tail of the LRU is all dirty unqueued folios.
1640                     */
1641                  folio_check_dirty_writeback(folio, &dirty, &writeback);
1642                  if (dirty || writeback)
1643                          stat->nr_dirty += nr_pages;
1644
1645                  if (dirty && !writeback)
1646                          stat->nr_unqueued_dirty += nr_pages;
1647
1648                    /*
1649                   * Treat this folio as congested if folios are cycling
1650                   * through the LRU so quickly that the folios marked
1651                   * for immediate reclaim are making it to the end of
1652                   * the LRU a second time.
1653                     */
1654                  if (writeback && folio_test_reclaim(folio))
1655                          stat->nr_congested += nr_pages;
...
1701                  if (folio_test_writeback(folio)) {
...
1703                          if (current_is_kswapd() &&
1704                              folio_test_reclaim(folio) &&
```

<!-- page: 1071 -->

```text
1705                              test_bit(PGDAT_WRITEBACK, &pgdat->flags)) {
1706                                  stat->nr_immediate += nr_pages;
1707                                  goto activate_locked;
...
1710                          } else if (writeback_throttling_sane(sc) ||
...
1713                                     /*
1714                                   * This is slightly racy -
1715                                   * folio_end_writeback() might have
1716                                   * just cleared the reclaim flag, then
1717                                   * setting the reclaim flag here ends up
1718                                   * interpreted as the readahead flag - but
1719                                   * that does not matter enough to care.
1720                                   * What we do want is for this folio to
1721                                   * have the reclaim flag set next time
1722                                   * memcg reclaim reaches the tests above,
1723                                   * so it will then wait for writeback to
1724                                   * avoid OOM; and it's also appropriate
1725                                   * in global reclaim.
1726                                      */
1727                                  folio_set_reclaim(folio);
1728                                  stat->nr_writeback += nr_pages;
1729                                  goto activate_locked;
...
1738                            }
1739                    }
Listing 11-64: mm/vmscan.c: shrink_page_list() Writeback Handling
```

我们在清单 11-64 中探索的 shrink_page_list() 部分，通过 folio_check_dirty_writeback() 开始确定页簇是否为文件后备，并且是脏页还是处于回写状态。

如果文件系统支持，folio_check_dirty_writeback() 会暴露一个钩子，以允许对此进行自定义处理。然后我们将输出填充到 dirty 和 writeback 中。

当页簇处于回写状态且我们希望回收它时，我们通常设置 PG_reclaim，这在从第 1710 行开始的分支中可以看到。

**注意** 不幸的是，源代码在此处的裁剪相当尴尬——writeback_throttling_sane() 是一个 cgroup 特定的检查，如果未启用 cgroups，则返回 true。因此，就本书中此处范围内的目的而言，请将其视为 else 分支。

这是我们在大多数情况下所做的，因为当回写完成时，会调用 folio_end_writeback()，该函数测试 PG_reclaim，如果已设置，则清除此标志并调用 folio_rotate_reclaimable()（参见清单 11-92 和第 11.7.7 节）。

<!-- page: 1072 -->

该函数将页簇放置在非活动 LRU 的尾部，因此一旦存在内存压力，它就会被考虑用于回收，从而立即被回收。

然而，如果这是间接回收（由 current_is_kswapd() 检查），PG_reclaim 已经设置但页簇尚未回写，并且我们之前确定所有隔离的页簇同时都在回写中（在 shrink_node() 中检查，参见清单 11-40 和第 11.5.3 节），并且已设置节点标志 PGDAT_WRITEBACK，那么我们会递增 struct reclaim_state 字段中的 nr_immediate 字段。

当 shrink_node()（参见清单 11-40）发现 struct reclaim_state->nr_immediate 非零时，它会触发内存回收限速（reclaim throttling），以允许回写完成。

在此情况下，我们还会激活该页簇，使其不再阻碍回收流程，这使得 folio_rotate_reclaimable()（参见清单 11-92）能够将其移动到非活动 LRU 列表的前端。

当 folio_rotate_reclaimable() 执行轮换时，它会将页簇放入一个页簇批次（folio batch）中（有关页簇批次的更多信息，请参见第 11.7 节），以便我们可以一次移动一批页簇，从而提高效率（请注意，内存回收会清空这些非 LRU 批次，因此不会遗漏任何页簇）。

最终会调用 lru_move_tail_fn() 函数，该函数在将页簇移动到非活动 LRU 向量尾部之前，会清除 PG_active 页标志。

处理完回写页簇后，我们来看看如何检测页簇是否已被使用，即是否被用户空间引用，我们在清单 11-65 中对此进行了考察。

```text
1741                  if (!ignore_references)
1742                          references = folio_check_references(folio, sc);
1743
1744                  switch (references) {
1745                  case PAGEREF_ACTIVATE:
1746                          goto activate_locked;
1747                  case PAGEREF_KEEP:
1748                          stat->nr_ref_keep += nr_pages;
1749                          goto keep_locked;
1750                  case PAGEREF_RECLAIM:
1751                  case PAGEREF_RECLAIM_CLEAN:
1752                          ; /* try to reclaim the folio below */
1753                    }
Listing 11-65: mm/vmscan.c: shrink_page_list() Reference Handling
```

在清单 11-65 中展示的 shrink_page_list() 部分，我们注意到页簇引用处理完全被抽象到了 folio_check_references() 中，我们将在清单 11-70 和第 11.5.10 节中详细考察该函数。

我们仅在 ignore_references 未设置时执行此操作——在普通内存回收中不会设置该标志，因此我们可以忽略这一点。但如果它被设置了，请注意 references 默认值为 PAGEREF_RECLAIM。

该函数返回一个 enum page_references 值，指示如何继续处理，其中 PAGEREF_RECLAIM 表示我们可以继续进行内存回收，

<!-- page: 1073 -->

PAGEREF_RECLAIM_CLEAN 表示我们可以继续进行内存回收，但如果页簇是脏页则不行；PAGEREF_KEEP 表示该页簇应被轮换到其当前所在列表的末尾；PAGEREF_ACTIVATE 表示该页簇应被添加到活动 LRU 向量中，即被激活。

### 我们在调用 folio_check_references() 之后触发的 switch 语句中处理每种情况。

完成此步骤后，我们处理清单 11-66 中显示的交换空间和映射逻辑。同样，请参见第 11.5.10 节，以详细了解页簇引用的含义及其确定方式。

```text
1766                    /*
1767                   * Anonymous process memory has backing store?
1768                   * Try to allocate it some swap space here.
1769                   * Lazyfree folio could be freed directly
1770                     */
1771                  if (folio_test_anon(folio) && folio_test_swapbacked(folio)) {
1772                          if (!folio_test_swapcache(folio)) {
1773                                  if (!(sc->gfp_mask & __GFP_IO))
1774                                          goto keep_locked;
1775                                  if (folio_maybe_dma_pinned(folio))
1776                                          goto keep_locked;
...
1791                                  if (!add_to_swap(folio)) {
...
1793                                                  goto activate_locked_split;
...
1803                                     }
1804                            }
...
1810                    }
...
1822                    /*
1823                   * The folio is mapped into the page tables of one or more
1824                   * processes. Try to unmap it here.
1825                     */
1826                  if (folio_mapped(folio)) {
1827                          enum ttu_flags flags = TTU_BATCH_FLUSH;
1828                          bool was_swapbacked = folio_test_swapbacked(folio);
...
1833                          try_to_unmap(folio, flags);
1834                          if (folio_mapped(folio)) {
1835                                  stat->nr_unmap_fail += nr_pages;
1836                                  if (!was_swapbacked &&
1837                                      folio_test_swapbacked(folio))
1838                                          stat->nr_lazyfree_fail += nr_pages;
1839                                  goto activate_locked;
1840                            }
```

<!-- page: 1074 -->

```text
1841                    }
Listing 11-66: mm/vmscan.c: shrink_page_list() Add to Swap & Mappings
```

重要的是，我们在清单 11-66 中展示的 shrink_page_list() 部分开始时，会检查是否需要执行换出（swap-out）。我们在第 12 章“交换空间”专章的第 12.2 节中详细探讨了这种情况，但我们将在此重申相关细节。如果一个页簇既是匿名的（anonymous），又设置了 PG_swapbacked 页标志，则它会被考虑用于换出。如果一个页簇是匿名的但未设置 PG_swapbacked 页标志，这意味着它是一个惰性释放（lazy-free）页簇，即使用带有 MADV_FREE 标志的 madvise() 释放的内存，我们在清单 11-68 中考察了这种情况。

如果页簇尚未在交换缓存（swap cache）中（由 PG_swapcache 页标志指示），我们会考虑将其添加到交换缓存中。

如果导致内存回收的缺页异常无法执行 I/O，我们不会考虑将该页簇加入交换缓存，在这种情况下我们只是轮换该页簇；同样，如果页簇通过获取用户页（Get User Pages, GUP）机制被内核固定（pinned），我们也不会考虑（有关 GUP 的更多信息，请参见第 8.1.2 节和第 8 章）。

我们通过 folio_maybe_dma_pinned() 检查 GUP 情况（参见第 8 章中的清单 8-14 和第 8.1.3 节），如果情况属实，我们只是轮换该页簇。

最后，如果可以继续将页簇放入交换缓存，我们通过 add_to_swap() 执行此操作（参见清单 12-20 和第 12-20 节）。

如果这失败（例如，如果没有剩余的交换空间），我们激活该页簇，因为我们需要将其移开，以免阻碍我们可以回收的页簇；否则，我们可以继续前进。请注意，最终，指定用于换出的页簇会被标记为脏页，以便它可以被回写到磁盘。我们在清单 ?? 中考察了脏页处理。

接下来，如果页簇映射在任何用户态映射中，那么在执行内存回收之前，我们需要完全解除其映射。

我们通过 folio_mapped() 测试这一点，并利用反向映射函数 try_to_unmap()（参见第 12 章中的清单 12-23 和第 ?? 节）来完成遍历所有映射该页簇的 struct vm_area_struct（VMA）对象（有关反向映射的详细信息，请参见第 7 章）并从中解除映射的繁重工作。

这里的一个细微差别涉及交换缓存条目——由反向映射迭代调用的底层函数 try_to_unmap_one() 对交换缓存条目有特殊处理，用交换条目（swap entries）替换它们，而不是完全清除它们。

有关如何执行此操作的详细信息，请参见第 12 章中的清单 12-24 和第 ?? 节。

对于文件支持的页簇（file-backed folios），我们只需清除映射——如果页簇再次被引用，将发生缺页异常，文件支持的页簇将从磁盘读回内存。

如果在调用 try_to_unmap() 之后，页簇仍然被映射，这意味着尝试失败，我们相应地更新统计信息，并激活该页簇以将其移开，以免阻碍内存回收。

完成此步骤后，我们在清单 11-67 中考察脏页处理。

```text
1843                  mapping = folio_mapping(folio);
```

<!-- page: 1075 -->

```text
1844                  if (folio_test_dirty(folio)) {
1845                            /*
1846                           * Only kswapd can writeback filesystem folios
1847                           * to avoid risk of stack overflow. But avoid
1848                           * injecting inefficient single-folio I/O into
1849                           * flusher writeback as much as possible: only
1850                           * write folios when we've encountered many
1851                           * dirty folios, and when we've already scanned
1852                           * the rest of the LRU for clean folios and see
1853                           * the same dirty folios again (with the reclaim
1854                           * flag set).
1855                              */
1856                          if (folio_is_file_lru(folio) &&
1857                              (!current_is_kswapd() ||
1858                               !folio_test_reclaim(folio) ||
1859                               !test_bit(PGDAT_DIRTY, &pgdat->flags))) {
...
1868                                  folio_set_reclaim(folio);
1869
1870                                  goto activate_locked;
1871                            }
1872
1873                          if (references == PAGEREF_RECLAIM_CLEAN)
1874                                  goto keep_locked;
1875                          if (!may_enter_fs(folio, sc->gfp_mask))
1876                                  goto keep_locked;
1877                          if (!sc->may_writepage)
1878                                  goto keep_locked;
1879
1880                            /*
1881                           * Folio is dirty. Flush the TLB if a writable entry
1882                           * potentially exists to avoid CPU writes after I/O
1883                           * starts and then write it out here.
1884                              */
1885                          try_to_unmap_flush_dirty();
1886                          switch (pageout(folio, mapping, &plug)) {
1887                          case PAGE_KEEP:
1888                                  goto keep_locked;
1889                          case PAGE_ACTIVATE:
1890                                  goto activate_locked;
1891                          case PAGE_SUCCESS:
1892                                  stat->nr_pageout += nr_pages;
1893
1894                                  if (folio_test_writeback(folio))
1895                                          goto keep;
1896                                  if (folio_test_dirty(folio))
1897                                          goto keep;
```

<!-- page: 1076 -->

```text
1898
1899                                     /*
1900                                   * A synchronous write - probably a ramdisk.
Go
1901                                   * ahead and try to reclaim the folio.
1902                                      */
1903                                  if (!folio_trylock(folio))
1904                                          goto keep;
1905                                  if (folio_test_dirty(folio) ||
1906                                      folio_test_writeback(folio))
1907                                          goto keep_locked;
1908                                  mapping = folio_mapping(folio);
1909                                  fallthrough;
1910                          case PAGE_CLEAN:
1911                                  ; /* try to free the folio below */
1912                            }
1913                    }
Listing 11-67: mm/vmscan.c: shrink_page_list() Dirty Folio Handling
```

清单 11-67 中检查的 shrink_page_list() 部分处理正在经历内存回收的脏页簇（dirty folios）。

只有间接回收（indirect reclaim）处理基于文件的脏页簇，以避免内核栈变得过深从而导致栈溢出（stack overflow），在内核上下文中，这是一个致命错误，会导致内核恐慌（kernel panic）并停止系统。

这是因为在由页分配触发的直接回收过程中，我们无法确定内核栈的大小，而 kswapd 内核进程具有明确定义的结构。

此外，我们仅当脏页簇尚未被标记为 PG_reclaim（即之前未跳过该页簇）且 PGDAT_DIRTY 节点标志已设置时才回写基于文件的脏页簇，这表明检查的所有页簇都是脏的，且没有任何页簇开始回写。

否则，基于文件的页簇会设置 PG_reclaim，确保在回写时通过 folio_rotate_reclaimable() 立即将其调度为可回收状态（参见清单 11-92 和第 11.7.7 节），该函数在 folio_end_writeback() 中于回写结束时被调用（有关回写整体的更多信息，请参见第 10 章）。

然后该页簇被激活（activated），以便在再次考虑回收之前有机会被回写。

接下来，我们检查 folio_check_references()（参见清单 11-70 和第 11.5.10 节）是否指示回收仅应在页簇为干净时进行——也就是说，它之前被引用过。在这种情况下，我们保留该页簇，将其旋转到 LRU 向量的末尾。

如果由于触发回收的分配所关联的获取空闲页（Get Free Pages, GFP）标志（有关 GFP 标志的更多信息，请参见第 2 章第 2.6 节），如 may_enter_fs() 所检查的那样，我们无法进入文件系统，或者 struct scan_control->may_writepage 标志被清除，那么显然回写无法进行，因此我们也在这些情况下旋转页簇。

<!-- page: 1077 -->

我们调用 try_to_unmap_flush_dirty()，以确保在开始尝试写入 I/O 之前按需刷新 TLB，因为 I/O 可能会不必要地使页簇再次变脏。

有关页簇如何在内核中被释放以及 TLB 如何维护的更多细节，请参见第 7 章第 7.1 节。

接下来，我们尝试对脏页簇启动回写。如果它是一个匿名的、基于交换空间的页簇，则开始将该页簇的数据写入交换空间的过程（有关此内容的更多信息，请参见第 12 章第 12.2.3 节）。

我们通过 pageout() 执行此换出（paging out），我们在清单 11-71 和第 11.5.11 节中检查并探讨此函数。该函数返回一个 pageout_t 枚举值，指示如何继续——PAGE_KEEP 表示页簇应旋转到当前 LRU 向量的末尾，因为回写尚未完成（它保持锁定状态），PAGE_ACTIVATE 表示它应移动到活动 LRU 向量，即被激活（它保持锁定状态），PAGE_SUCCESS 表示页簇已立即写入磁盘并且现在已解锁，最后 PAGE_CLEAN 表示页簇被发现是干净的，不需要换出（它保持锁定状态）。

在 PAGE_KEEP 的情况下，我们立即移动以旋转页簇，否则如果返回 PAGE_ACTIVATE，我们移动以激活它。PAGE_CLEAN 表示页簇实际上不是脏的，因此我们立即直接移动到清单 11-68 中 shrink_page_list() 的下一部分。

在 PAGE_SUCCESS 的情况下（表示页簇已提交进行回写，很可能是异步的），还有更多工作要做。我们再次检查 PG_writeback 和 PG_dirty 是否已清除，然后尝试加锁并在锁下再次检查。如果页簇是脏的、正在回写中或我们无法加锁，则我们旋转页簇。

我们通常预期这里的页簇处于回写状态，因为它将异步地进行回写，因此页簇很可能在这里被旋转，等待回写完成。

完成此操作后，我们继续 shrink_page_list() 的下一部分，该部分涉及处理懒释放（lazy-free）情况以及将页簇从其所属映射中移除。我们在清单 11-68 中探讨这一点。

```text
1959                  if (folio_test_anon(folio) && !folio_test_swapbacked(folio)) {
1960                          /* follow __remove_mapping for reference */
1961                          if (!folio_ref_freeze(folio, 1))
1962                                  goto keep_locked;
1963                            /*
1964                           * The folio has only one reference left, which is
1965                           * from the isolation. After the caller puts the
1966                           * folio back on the lru and drops the reference, the
1967                           * folio will be freed anyway. It doesn't matter
1968                           * which lru it goes on. So we don't bother checking
1969                           * the dirty flag here.
1970                              */
...
1973                  } else if (!mapping || !__remove_mapping(mapping, folio, true,
```

<!-- page: 1078 -->

```text
1974                                                                 sc->target_mem_cgroup
))
1975                          goto keep_locked;
Listing 11-68: mm/vmscan.c: shrink_page_list() Lazy Free and Mapping Removal
```

在清单 11-68 中探索的 `shrink_page_list()` 部分，我们首先考虑懒释放（lazy-free）的情况——这是一种用户通过带有 `MADV_FREE` 标志的 `madvise()` 释放了一范围内存的实例。这些页簇被标记为匿名（anonymous），但未设置 `PG_swapbacked` 标志。

在这种情况下，我们立即冻结该页簇，即原子地将其预期的引用计数从 1 交换为 0，以便当我们稍后（在清单 11-69 中）尝试释放该页簇时，它可以立即被释放，而无需采取任何进一步的操作。

否则，我们检查该页簇是否具有映射（mapping）（不幸的是，这个命名相当糟糕），即指向它的页缓存或交换缓存（swap cache）条目。如果是这样，我们通过 `__remove_mapping()` 将该页簇从此映射中移除（参见清单 11-73），如第 11.5.12 节中所述。

### 如果此操作失败，或者懒释放冻结失败，我们简单地保留并轮换该页簇。

### 接下来，我们检查清单 11-69 中 `shrink_page_list()` 的最后部分。

```text
1978                  folio_unlock(folio);
...
1980                    /*
1981                   * Folio may get swapped out as a whole, need to account
1982                   * all pages in it.
1983                     */
1984                  nr_reclaimed += nr_pages;
...
1992                          list_add(&folio->lru, &free_pages);
1993                  continue;
1994
1995 activate_locked_split:
...
2004 activate_locked:
2005                  /* Not a candidate for swapping, so reclaim swap space. */
2006                  if (folio_test_swapcache(folio) &&
2007                      (mem_cgroup_swap_full(&folio->page) ||
2008                       folio_test_mlocked(folio)))
2009                          try_to_free_swap(&folio->page);
...
2011                  if (!folio_test_mlocked(folio)) {
2012                          int type = folio_is_file_lru(folio);
2013                          folio_set_active(folio);
2014                          stat->nr_activate[type] += nr_pages;
...
2016                    }
2017 keep_locked:
```

<!-- page: 1079 -->

```text
2018                  folio_unlock(folio);
2019 keep:
2020                  list_add(&folio->lru, &ret_pages);
...
2023           }
2024          /* 'page_list' is always empty here */
...
2039          try_to_unmap_flush();
2040          free_unref_page_list(&free_pages);
2041
2042          list_splice(&ret_pages, page_list);
...
2047          return nr_reclaimed;
2048 }
Listing 11-69: mm/vmscan.c: shrink_page_list() Suffix
```

在清单 11-69 中探索的 `shrink_page_list()` 部分，首先处理成功的情况，即页簇已达到因内存回收而准备被释放的状态。它被解锁，我们增加返回给调用者的 `nr_reclaimed` 计数，并将该页簇添加到 `free_list` 中以进行批量释放，然后循环回到下一个页簇。

然后，我们考虑我们一直跳转到的用于激活和保留（即轮换）页簇的各个标签。

在激活时，我们检查该页簇是否在交换缓存中，并且交换缓存已满（通过 `mem_cgroup_swap_full()` 检查，该函数即使在非 cgroup 情况下也能正确识别可用的交换资源是否已满），或者该页簇是否被 `mlock()` 锁定从而不符合换出条件。在这种情况下，我们尝试通过 `try_to_free_swap()` 释放相关的交换缓存空间（有关详细信息，请参见第 12 章中的清单 12-31 和第 12.2.4 节）。

我们再次检查以确保该页簇未被 `mlock()` 锁定（例如，在它未锁定期间变成了锁定状态），在这种情况下，激活并没有特别的意义。

如果没有，则我们设置 `PG_active` 标志，当页簇被放回 LRU 时，无论它是匿名的还是文件支持的，该标志都会导致它被放入活动 LRU。

无论我们是保留还是激活一个锁定的页簇，我们在继续之前都会先解锁它；并且无论是一般情况下激活还是保留页簇，我们都将其添加到 `ret_pages` 列表中。

在此阶段，我们到达循环的末尾，此时输入的 `page_list` 将为空。

我们调用 `try_to_unmap_flush` 以执行批量 TLB 刷新，然后才尝试释放页簇，特别是因为我们希望避免在文件支持的页簇上发生任何写入，这可能会导致它们被不必要地重新弄脏。

有关页簇如何在内核中释放以及 TLB 如何维护的更多详细信息，请参见第 7 章中的第 7.1 节。

<!-- page: 1080 -->

然后，我们通过 `free_unref_page_list()` 将 `free_list` 上成功回收的页簇释放给物理分配器（有关物理内存分配器的详细信息，请参见第 2 章）。

完成此操作后，我们将存储在 `ret_pages` 中、需要保留（即轮换）或激活的页簇放置到输入的 `page_list` 中，以便调用者可以将这些页簇放回适当的 LRU 向量中。

最后，我们返回在操作期间回收的基础页（base pages）数量。

### 11.5.10 回收页簇引用检查

内存回收和最近最少使用（Last Recently Used, LRU）算法的一个关键部分，是能够确定数据是否已被访问。如第 11.2 节所述，我们维护活跃和非活跃 LRU 列表，以便以高效的方式近似实现真正的 LRU 算法。

我们通过检查非活跃 LRU 向量中的页簇来实现这一点，并且仅在此时检查自上次检查以来该页簇是否已被访问。

我们通过硬件提供的一个有用特性来实现这一点，即已访问或“年轻”页表标志——例如，在 x86-64 架构中，这通过 pte_young() 进行检查，该函数检查 _PAGE_ACCESSED 标志。

此标志的有用之处在于，它可以由软件清除，但当该映射被访问时，硬件会将其置位。

执行此检查并围绕页簇引用应用 LRU 向量逻辑的函数是 folio_check_references()，我们在清单 11-70 中对其进行考察。

```text
1433 static enum page_references folio_check_references(struct folio *folio,
1434                                                    struct scan_control *sc)
1435 {
1436          int referenced_ptes, referenced_folio;
1437          unsigned long vm_flags;
1438
1439          referenced_ptes = folio_referenced(folio, 1, sc->target_mem_cgroup,
1440                                                  &vm_flags);
1441          referenced_folio = folio_test_clear_referenced(folio);
1442
1443           /*
1444           * The supposedly reclaimable folio was found to be in a VM_LOCKED vma
.
1445           * Let the folio, now marked Mlocked, be moved to the unevictable list
.
1446            */
1447          if (vm_flags & VM_LOCKED)
1448                  return PAGEREF_ACTIVATE;
1449
1450          /* rmap lock contention: rotate */
1451          if (referenced_ptes == -1)
```

<!-- page: 1081 -->

```text
1452                  return PAGEREF_KEEP;
1453
1454          if (referenced_ptes) {
1455                    /*
1456                   * All mapped folios start out with page table
1457                   * references from the instantiating fault, so we need
1458                   * to look twice if a mapped file/anon folio is used more
1459                   * than once.
1460                     *
1461                   * Mark it and spare it for another trip around the
1462                   * inactive list.  Another page table reference will
1463                   * lead to its activation.
1464                     *
1465                   * Note: the mark is set for activated folios as well
1466                   * so that recently deactivated but used folios are
1467                   * quickly recovered.
1468                     */
1469                  folio_set_referenced(folio);
1470
1471
1472
1473                  if (referenced_folio || referenced_ptes > 1)
1474                          return PAGEREF_ACTIVATE;
1475
1476                    /*
1477                   * Activate file-backed executable folios after first usage.
1478                     */
1479                  if ((vm_flags & VM_EXEC) && folio_is_file_lru(folio))
1480                          return PAGEREF_ACTIVATE;
1481
1482                  return PAGEREF_KEEP;
1483           }
1484
1485          /* Reclaim if clean, defer dirty folios to writeback */
1486          if (referenced_folio && folio_is_file_lru(folio))
1487                  return PAGEREF_RECLAIM_CLEAN;
1488
1489          return PAGEREF_RECLAIM;
1490 }
Listing 11-70: mm/vmscan.c: folio_check_references()
```

folio_check_references() 函数首先使用 folio_referenced() 遍历页簇的反向映射，首先检测所有映射该页簇的 struct vm_area_struct (VMA) 对象，然后遍历它们的页表，直到到达 PTE 级别，此时检查已访问页表标志，并同时原子地清除该标志。

<!-- page: 1082 -->

每个 VMA 都通过此反向映射功能使用 folio_referenced_one() 函数进行检查，该函数执行此操作。

folio_referenced() 函数还检索所有引用该页簇的 VMA 的标志集，并将其返回给调用者。此函数返回找到的引用数量。

有关页表的更多信息，请参见第 3 章；有关 VMA 和进程内存的更多信息，请参见第 4 章；有关反向映射的更多信息，请参见第 7 章。

在获取此信息后，我们测试并清除页簇的 PG_referenced 标志。

此标志用于指示在上次检查时发现该页簇被引用。我们每次都会清除它，因此只有当页簇自上次检查以来再次被引用时，该标志才会被置位。

然而，在执行引用处理之前，我们检查两种边缘情况——如果页簇来自被 mlock() 的虚拟范围（由 VM_LOCKED 标志指示），则它不能被回收，因此我们将其激活，使其避开回收路径。

同样，如果在尝试确定页簇引用时遇到锁竞争（由 folio_referenced() 返回 -1 指示），我们简单地轮转该页簇。

最后，我们执行核心检查——如果自上次检查以来确实有任何映射引用了此页簇，我们设置 PG_referenced 标志。

然后我们确定这是否发生在前两次检查中，或者是否来自多个映射的引用——在任何一种情况下，这都表明该页簇很可能是工作集的一部分，此时肯定正在使用中，因此应该被激活。

否则，我们考虑一种特殊情况——如果页簇被引用但之前未设置 PG_referenced 标志，但它是文件支持的并映射了可执行代码（由 VM_EXEC VMA 标志指示），我们跳过双重引用检查，并简单地指示应立即激活它，如 PAGEREF_ACTIVATE 所示。

**注意** 内核会特别努力快速激活可执行代码映射，因为回收这些映射在执行代码延迟方面可能代价高昂。

如果页簇被引用但之前未被引用，我们将其轮转到当前列表的末尾，如 PAGEREF_KEEP 所示。

如果自上次检查以来页簇未被引用，这表明它符合回收条件。如果页簇是文件支持的，我们返回 PAGEREF_RECLAIM_CLEAN，指示仅在干净时回收，将脏数据的回写留给回写机制处理。

否则，我们返回 PAGEREF_RECLAIM，指示该页簇可直接用于回收。

### 11.5.11 回收页写出 (Reclaim Page Out)

当我们需要将脏页簇 (dirty folios) 回写 到磁盘时，无论是交换空间 支持的、正在从交换缓存 (swap cache) 写出到磁盘交换空间 的页簇，还是脏的文件支持 (file-backed)

<!-- page: 1083 -->

页簇，我们都通过 pageout() 来完成此操作，我们在清单 11-71 中对其进行了检查（省略了超出范围的缓冲区处理、跟踪钩子和统计更新）。

```text
1211 /*
1212   * pageout is called by shrink_page_list() for each dirty page.
1213   * Calls ->writepage().
1214   */
1215 static pageout_t pageout(struct folio *folio, struct address_space *mapping,
1216                           struct swap_iocb **plug)
1217 {
1218           /*
1219           * If the folio is dirty, only perform writeback if that write
1220           * will be non-blocking.  To prevent this allocation from being
1221           * stalled by pagecache activity.  But note that there may be
1222           * stalls if we need to run get_block().  We could test
1223           * PagePrivate for that.
1224            *
1225           * If this process is currently in __generic_file_write_iter() against
1226           * this folio's queue, we can perform writeback even if that
1227           * will block.
1228            *
1229           * If the folio is swapcache, write it back even if that would
1230           * block, for some throttling. This happens by accident, because
1231           * swap_backing_dev_info is bust: it doesn't reflect the
1232           * congestion state of the swapdevs.  Easy to fix, if needed.
1233            */
1234          if (!is_page_cache_freeable(folio))
1235                  return PAGE_KEEP;
1236          if (!mapping) {
...
1248                  return PAGE_KEEP;
1249           }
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
1262                    };
1263
1264                  folio_set_reclaim(folio);
1265                  res = mapping->a_ops->writepage(&folio->page, &wbc);
```

<!-- page: 1084 -->

```text
1266                  if (res < 0)
1267                          handle_write_error(mapping, folio, res);
1268                  if (res == AOP_WRITEPAGE_ACTIVATE) {
1269                          folio_clear_reclaim(folio);
1270                          return PAGE_ACTIVATE;
1271                    }
1272
1273                  if (!folio_test_writeback(folio)) {
1274                          /* synchronous write or broken a_ops? */
1275                          folio_clear_reclaim(folio);
1276                    }
...
1279                  return PAGE_SUCCESS;
1280           }
1281
1282          return PAGE_CLEAN;
1283 }
Listing 11-71: mm/vmscan.c: pageout()
```

我们在 pageout() 中通过 is_page_cache_freeable 开始执行检查，以判断关联的页缓存（或交换空间）条目是否可释放 (freeable)，我们在清单 11-72 中对其进行了检查。

```text
1039 static inline int is_page_cache_freeable(struct folio *folio)
1040 {
1041           /*
1042           * A freeable page cache page is referenced only by the caller
1043           * that isolated the page, the page cache and optional buffer
1044           * heads at page->private.
1045            */
1046          return folio_ref_count(folio) - folio_test_private(folio) ==
1047                  1 + folio_nr_pages(folio);
1048 }
Listing 11-72: mm/vmscan.c: is_page_cache_freeable
```

is_page_cache_freeable 重要地确保我们不会尝试回收那些引用计数超出我们预期范围的页簇（即被固定 (pinned) 的页簇）。

回到清单 11-71 中的 pageout()，我们看到如果页簇当前不可释放，我们会指示该页簇应该被轮换 (rotated)；同样，如果没有指定映射 (mapping)（例如指示一个没有交换缓存的匿名页簇），我们也执行相同的操作。

然后我们检查是否有虚拟文件系统 (virtual file system) 钩子，以便通过 struct address_space->a_ops->writepage 中的 struct address_space_operations 钩子将单个页簇写出。

如果没有，我们就无法写出该页，但由于它是脏页，我们应该将其移出内存回收 的路径，因此指示将其激活 (activate)。

最后，我们准备好进行回写。我们首先调用 folio_clear_dirty_for_io()，该函数检查以确保我们可以回写

<!-- page: 1085 -->

并重置脏标志 (dirty flag)，将页簇标记为干净 (clean)（以及关联的映射，尽管在这种情况下映射应该被清除）。

有关此操作的详细探索，请参见第 10.10 节中的清单 10-30 和第 10 章。

如果我们能够回写，我们将回写 SWAP_CLUSTER_MAX 个页，并设置 PG_reclaim 标志，以便当回写结束时，通过 folio_rotate_reclaimable() 立即将该页簇放到队列的前端以供回收（参见清单 11-92 和第 11.7.7 节）。当回写完成时，在 folio_end_writeback() 中调用此函数（有关回写整体的更多信息，请参见第 10 章）。

我们处理任何写入错误，以及文件系统指示该页簇应该被激活的情况，我们还检查是否发生了同步 I/O，即页簇的 PG_writeback 标志是否已被清除。如果是，我们清除 PG_reclaim，因为我们确切地知道回写现在已完成。

在这种情况下，我们返回指示页写出成功；否则，如果 folio_clear_dirty_for_io() 失败，这表明在我们尝试调用该函数时页簇实际上并不是脏页，因此我们返回指示该页簇是干净的。

有关此逻辑的详细交换空间特定分析，请参见第 12 章中的第 12.2.4 节。

### 11.5.12 移除回收映射

当页簇经历内存回收并即将被释放时，我们必须将其从其所在的“映射”（mapping）中移除，即 `folio_mapping()` 函数返回的对象。

对于文件支持的页簇，这将是描述页缓存条目的 `struct address_space` 对象（有关页缓存的更多信息，请参见第 9 章）；对于匿名页簇，这将是描述交换地址空间（swapper address space）的 `struct address_space` 对象，该地址空间描述了包含该页簇的交换缓存（swap cache），或者如果没有这样的条目（即页簇不在交换缓存中），则为 NULL。

**注意** “映射”（Mapping）是一个糟糕的名称，用来表示该实体所代表的内容，即页簇发现自己所属的聚合抽象。它很容易与页簇的引用（自上次检查以来被访问的次数）或是否被映射（由页簇映射计数确定）混淆。

对于存在映射的那些情况，回收过程会调用 `__remove_mapping()`，我们在清单 11-73 中对其进行考察（省略了错误检查、一些较大的注释、超出范围的活跃工作集和 cgroup 逻辑，以及映射收缩逻辑）。

```text
1289 static int __remove_mapping(struct address_space *mapping, struct folio *folio
,
1290                              bool reclaimed, struct mem_cgroup *target_memcg)
1291 {
1292          int refcount;
...
```

<!-- page: 1086 -->

```text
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
1333           }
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
1374           }
1375
1376          return 1;
1377
1378 cannot_free:
1379          xa_unlock_irq(&mapping->i_pages);
1380          if (!folio_test_swapcache(folio))
1381                  spin_unlock(&mapping->host->i_lock);
1382          return 0;
1383 }
Listing 11-73: mm/vmscan.c: __remove_mapping()
```

`__remove_mapping()` 函数首先获取适当的锁，以便能够从映射中移除页簇。

### 在此之后，我们执行关键的引用计数检查——我们必须避免回收那些被内核任务固定的页簇，并且在此阶段，我们期望

<!-- page: 1087 -->

页缓存或交换缓存除了我们对页簇页应用隔离外，还持有一个引用。

我们调用 `folio_ref_freeze()`，它尝试原子地将现有引用计数交换为零。如果失败，我们简单地退出，因为我们无法从映射中移除页簇，因此无法继续释放它。

然后我们再次检查页簇是否不是脏页，如果是脏页，则解冻页簇并中止。

接下来我们考虑交换（swap）的情况——在这种情况下，我们从交换缓存中删除该页簇。有关详细分析，请参见第 12 章的第 12.2.4 节。

否则，我们通过 `__filemap_remove_folio()` 从包含该页簇的 `struct address_space` 对象内的 xarray 中移除该页簇，我们在第 9 章的清单 9-89 和第 9.9.1 节中详细考察了这一点。

```text
If the file system provides a free_folio()hook
in its struct address_space_operations hook in
struct address_space->a_ops->free_folio then we invoke it.
```

然后我们返回，指示操作成功。

## 11.6 回收限速

### 11.6.1 通用回收限速

在多种情况下，由于某种原因回收没有取得进展，我们必须暂停回收一段时间。这在 `reclaim_throttle()` 中执行，我们稍后将在清单 11-75 中对其进行考察。

我们在图 11-23 中考察了该函数的调用者。

直接回收

```text
shrink_zones()
```

回写

回收机制

回收机制

```text
do_writepages()
consider_reclaim_throttle()         shrink_node()
shrink_inactive_list()
```

同步所有写入无法分配

如果没有进展 如果需要回写或拥塞

如果隔离的页簇过多

```text
reclaim_throttle()
```

如果隔离的页簇过多

```text
isolate_migratepages_block()
```

内存规整

```text
Figure 11-23: Callers of reclaim_throttle()
```

在直接回收的情况下，我们有特定的直接回收限速机制，专为类似非常慢的后端存储导致回写非常慢的情况而设计。这个特定情况在 `throttle_direct_reclaim()` 中处理（参见清单 11-77），如第 11.6.2 节所述。

此外，我们还考虑直接回收卡住且没有进展的情况，在这种情况下，简单地睡眠一段时间是合适的。这

![Vector illustrations or tables on PDF page 1087](../images/page-1087-vector-snapshot.png)

<!-- page: 1088 -->

由 `shrink_zones()` 调用（参见清单 11-21 和第 11.3 节），后者又调用 `consider_reclaim_throttle()`，我们在清单 11-74 中对其进行考察。

```text
3425 static void consider_reclaim_throttle(pg_data_t *pgdat, struct scan_control *
sc)
3426 {
3427           /*
3428           * If reclaim is making progress greater than 12% efficiency then
3429           * wake all the NOPROGRESS throttled tasks.
3430            */
3431          if (sc->nr_reclaimed > (sc->nr_scanned >> 3)) {
3432                  wait_queue_head_t *wqh;
3433
3434                  wqh = &pgdat->reclaim_wait[VMSCAN_THROTTLE_NOPROGRESS];
3435                  if (waitqueue_active(wqh))
3436                          wake_up(wqh);
3437
3438                  return;
3439           }
3440
3441           /*
3442           * Do not throttle kswapd or cgroup reclaim on NOPROGRESS as it will
3443           * throttle on VMSCAN_THROTTLE_WRITEBACK if there are too many pages
3444           * under writeback and marked for immediate reclaim at the tail of the
3445           * LRU.
3446            */
3447          if (current_is_kswapd() || cgroup_reclaim(sc))
3448                  return;
3449
3450          /* Throttle if making no progress at high prioities. */
3451          if (sc->priority == 1 && !sc->nr_reclaimed)
3452                  reclaim_throttle(pgdat, VMSCAN_THROTTLE_NOPROGRESS);
3453 }
Listing 11-74: mm/vmscan.c: consider_reclaim_throttle()
```

回收限速机制使用 `struct pglist_data->reclaim_wait` 数组运行，该数组包含每种回收限速类别的等待队列。

**注意** 如本书其他地方所述，等待队列是内核中线程等待特定事件发生的一种机制，在此期间它们会睡眠。在回收限速的情况下，当发生限速时，我们建立一个等待队列条目，然后睡眠，然而我们公开这些等待队列，以便线程可以被唤醒。

清单 11-74 中显示的 `consider_reclaim_throttle()` 函数由 `shrink_zones()` 作为直接回收的一部分调用，针对的是第一个可能从中进行分配的节点。

<!-- page: 1089 -->

在此函数中，我们关注的是确定直接回收是否取得了足够的进展——本质上我们有一个高水位线（high water mark），当回收的页数超过 23 或扫描页数的 1/8（即 12.5%）时，我们将唤醒所有被限速（throttled）的进程。

否则，如果完全没有发生回收，且我们处于最低优先级级别（即 1，这种情况意味着我们扫描了整个非活动列表和活动列表），这表明我们完全未能取得进展，因此我们应该通过 reclaim_throttle() 对该进程进行限速（参见清单 11-75）。

```text
In this instance we specify this case via the enum vmscan_throttle_state
value VMSCAN_THROTTLE_NOPROGRESS.
```

### 我们在清单 11-75 中检查 reclaim_throttle() 函数（省略了实时内核调度逻辑和跟踪钩子）。

```text
1104 void reclaim_throttle(pg_data_t *pgdat, enum vmscan_throttle_state reason)
1105 {
1106          wait_queue_head_t *wqh = &pgdat->reclaim_wait[reason];
1107          long timeout, ret;
1108          DEFINE_WAIT(wait);
1109
1110           /*
1111           * Do not throttle IO workers, kthreads other than kswapd or
1112           * workqueues. They may be required for reclaim to make
1113           * forward progress (e.g. journalling workqueues or kthreads).
1114            */
1115          if (!current_is_kswapd() &&
1116              current->flags & (PF_IO_WORKER|PF_KTHREAD)) {
...
1118                  return;
1119           }
1120
1121           /*
1122           * These figures are pulled out of thin air.
1123           * VMSCAN_THROTTLE_ISOLATED is a transient condition based on too many
1124           * parallel reclaimers which is a short-lived event so the timeout is
1125           * short. Failing to make progress or waiting on writeback are
1126           * potentially long-lived events so use a longer timeout. This is
shaky
1127           * logic as a failure to make progress could be due to anything from
1128           * writeback to a slow device to excessive references pages at the
tail
1129           * of the inactive LRU.
1130            */
1131          switch(reason) {
1132          case VMSCAN_THROTTLE_WRITEBACK:
1133                  timeout = HZ/10;
1134
1135                  if (atomic_inc_return(&pgdat->nr_writeback_throttled) == 1) {
1136                          WRITE_ONCE(pgdat->nr_reclaim_start,
```

<!-- page: 1090 -->

```text
1137                                  node_page_state(pgdat, NR_THROTTLED_WRITTEN));
1138                    }
1139
1140                  break;
1141          case VMSCAN_THROTTLE_CONGESTED:
1142                  fallthrough;
1143          case VMSCAN_THROTTLE_NOPROGRESS:
1144                  if (skip_throttle_noprogress(pgdat)) {
...
1146                          return;
1147                    }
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
1159           }
1160
1161          prepare_to_wait(wqh, &wait, TASK_UNINTERRUPTIBLE);
1162          ret = schedule_timeout(timeout);
1163          finish_wait(wqh, &wait);
1164
1165          if (reason == VMSCAN_THROTTLE_WRITEBACK)
1166                  atomic_dec(&pgdat->nr_writeback_throttled);
...
1171 }
Listing 11-75: mm/vmscan.c: reclaim_throttle()
```

### 在 reclaim_throttle() 中，我们处理四种不同的情况：

### VMSCAN_THROTTLE_WRITEBACK 处于回写状态的页簇已经饱和了回收，但尚未被写回磁盘，因此我们必须对回收进行限速，以给予它们写回的机会。有关此情况如何产生的更多信息，请参阅第 11.5.3 节。

### VMSCAN_THROTTLE_ISOLATED 可能会出现这样一种情况：许多直接回收者（direct reclaimers）在隔离（isolated）了一批页簇后进入睡眠状态（有关页簇隔离的更多信息，请参阅第 11.5.8 节），导致已隔离的页簇数量增长过多，进而导致 LRU 列表变得比预期更小。在这种情况下，我们进行限速。此操作由回收逻辑和内存整理（compaction）两者调用，因为它们都会隔离页簇。

```text
VMSCAN_THROTTLE_NOPROGRESS Invoked by consider_reclaim_throttle() (see Listing
```

### 11-74) 当直接回收未取得任何进展时调用。

<!-- page: 1091 -->

VMSCAN_THROTTLE_CONGESTED 标记为回写并立即回收的页簇在列表中循环了一圈，但尚未被写回（因此也未被回收），因此我们对回收进行限速，以给予这些页簇被写回的机会。有关此情况如何产生的更多信息，请参阅第 11.5.3 节。

清单 11-75 中显示的 reclaim_throttle() 函数首先跳过对非 kswapd 内核线程或 I/O 工作线程的限速，以避免停止回收成功所必需的前进进展。

然后，我们根据限速模式确定一系列任意超时时间。在 VMSCAN_THROTTLE_WRITEBACK 的情况下，我们在 struct pglist_data->nr_writeback_throttled 中跟踪正在发生的回写限速，并且每次该值首次递增时（即回写限速刚开始时），设置 struct pglist_data->nr_reclaim_start 字段，以跟踪在限速期间写入的基础页数。

在 VMSCAN_THROTTLE_WRITEBACK 情况下，我们限速 1/10 秒；在 VMSCAN_THROTTLE_CONGESTED 和 VMSCAN_THROTTLE_NOPROGRESS 情况下，我们等待最短可能时间，除非 skip_throttle_noprogress() 指示我们不应这样做（我们稍后将在清单 11-76 中探讨这一点）。

最后，在 VMSCAN_THROTTLE_ISOLATED 模式下，我们等待 1/50 秒。然后我们通过 prepare_to_wait()、schedule_timeout() 和 finish_wait() 执行睡眠。有关这些函数的讨论，请参阅清单 11-29 周围的讨论。

请注意，在此过程中我们可能会被提前唤醒。最后，在 VMSCAN_THROTTLE_WRITEBACK 情况下，我们递减 struct pglist_data->nr_writeback_throttled，因为限速已完成。

```text
We examine skip_throttle_noprogress() in Listing 11-76.
1071 static bool skip_throttle_noprogress(pg_data_t *pgdat)
1072 {
1073          int reclaimable = 0, write_pending = 0;
1074          int i;
1075
1076           /*
1077           * If kswapd is disabled, reschedule if necessary but do not
1078           * throttle as the system is likely near OOM.
1079            */
1080          if (pgdat->kswapd_failures >= MAX_RECLAIM_RETRIES)
1081                  return true;
1082
1083           /*
1084           * If there are a lot of dirty/writeback pages then do not
1085           * throttle as throttling will occur when the pages cycle
1086           * towards the end of the LRU if still under writeback.
1087            */
1088          for (i = 0; i < MAX_NR_ZONES; i++) {
1089                  struct zone *zone = pgdat->node_zones + i;
1090
```

<!-- page: 1092 -->

```text
1091                  if (!managed_zone(zone))
1092                          continue;
1093
1094                  reclaimable += zone_reclaimable_pages(zone);
1095                  write_pending += zone_page_state_snapshot(zone,
1096                                                    NR_ZONE_WRITE_PENDING);
1097           }
1098          if (2 * write_pending <= reclaimable)
1099                  return true;
1100
1101          return false;
1102 }
Listing 11-76: mm/vmscan.c: skip_throttle_noprogress()
```

在 skip_throttle_noprogress() 中，我们首先指出，如果间接回收（indirect reclaim）失败（即我们未能回收页簇 MAX_RECLAIM_RETRIES 次（硬编码为十六次），且该节点的 kswapd 内核线程现已停止），则应跳过限速。

然后，我们确定待写回页数（脏页、回写页或其他不稳定页的总和）是否小于或等于所有可回收页数（所有 LRU 向量大小之和）的一半，如果是，则跳过限速。

如果数值更大，则我们不跳过脏页写入限速。因此，在发生脏页写入限速之前，我们必须看到大量的脏页/回写页。

所有这些考量都是基于实际工作负载的启发式方法，并据此调整内存回收行为。

### 11.6.2 直接回收限速

在执行直接回收时，会在 `__perform_reclaim()` 中设置当前线程的 `struct task_struct->flags` 字段中的 `PF_MEMALLOC` 标志（参见清单 11-18）。这会导致 `__gfp_pfmemalloc_flags()`（参见第 11.1 节中的清单 11-5）允许忽略水位线（通过 `ALLOC_NO_WATERMARKS`）。

如果由于某种原因，内存回收执行缓慢，这存在一定风险，我们可能会达到危险的低内存储备水平。为了避免这种情况，我们会检查储备是否正在耗尽，如果是，则对直接回收进行限速。

这由 `throttle_direct_reclaim()` 执行，如清单 11-77 所示。

```text
3712 /*
3713   * Throttle direct reclaimers if backing storage is backed by the network
3714   * and the PFMEMALLOC reserve for the preferred node is getting dangerously
3715   * depleted. kswapd will continue to make progress and wake the processes
3716   * when the low watermark is reached.
3717   *
3718   * Returns true if a fatal signal was delivered during throttling. If this
3719   * happens, the page allocator should not consider triggering the OOM killer.
```

<!-- page: 1093 -->

```text
3720   */
3721 static bool throttle_direct_reclaim(gfp_t gfp_mask, struct zonelist *zonelist,
3722                                          nodemask_t *nodemask)
3723 {
3724          struct zoneref *z;
3725          struct zone *zone;
3726          pg_data_t *pgdat = NULL;
3727
3728           /*
3729           * Kernel threads should not be throttled as they may be indirectly
3730           * responsible for cleaning pages necessary for reclaim to make
forward
3731           * progress. kjournald for example may enter direct reclaim while
3732           * committing a transaction where throttling it could forcing other
3733           * processes to block on log_wait_commit().
3734            */
3735          if (current->flags & PF_KTHREAD)
3736                  goto out;
3737
3738           /*
3739           * If a fatal signal is pending, this process should not throttle.
3740           * It should return quickly so it can exit and free its memory
3741            */
3742          if (fatal_signal_pending(current))
3743                  goto out;
3744
3745           /*
3746           * Check if the pfmemalloc reserves are ok by finding the first node
3747           * with a usable ZONE_NORMAL or lower zone. The expectation is that
3748           * GFP_KERNEL will be required for allocating network buffers when
3749           * swapping over the network so ZONE_HIGHMEM is unusable.
3750            *
3751           * Throttling is based on the first usable node and throttled
processes
3752           * wait on a queue until kswapd makes progress and wakes them. There
3753           * is an affinity then between processes waking up and where reclaim
3754           * progress has been made assuming the process wakes on the same node.
3755           * More importantly, processes running on remote nodes will not
compete
3756           * for remote pfmemalloc reserves and processes on different nodes
3757           * should make reasonable progress.
3758            */
3759          for_each_zone_zonelist_nodemask(zone, z, zonelist,
3760                                          gfp_zone(gfp_mask), nodemask) {
3761                  if (zone_idx(zone) > ZONE_NORMAL)
3762                          continue;
3763
```

<!-- page: 1094 -->

```text
3764                  /* Throttle based on the first usable node */
3765                  pgdat = zone->zone_pgdat;
3766                  if (allow_direct_reclaim(pgdat))
3767                          goto out;
3768                  break;
3769           }
3770
3771          /* If no zone was usable by the allocation flags then do not throttle
*/
3772          if (!pgdat)
3773                  goto out;
Listing 11-77: mm/vmscan.c: throttle_direct_reclaim() Initial Checks
```

`throttle_direct_reclaim()` 的目的是考虑这样一种场景：由于内存回收执行缓慢（例如，交换空间或页缓存的后端存储位于网络挂载上），导致内存储备变得很低，因此应当对直接回收进行限速。

与内核的许多部分一样，这相当具有启发式性质，并考虑了多种不同的边缘情况。请注意，如果该函数返回 true，则不会发生直接回收，并且调用的 `try_to_free_pages()` 函数最终将返回到 `__alloc_pages_slowpath()`，表明已经取得了进展（尽管实际上并未取得进展），这意味着我们不会触发 OOM 杀手，而是会循环回来再次尝试。

我们仅在限速后的一个特定情况下这样做，我们将稍后对此进行考察，通常该函数返回 false（这也是代码跳转到 `out` 标签时的行为）。当返回此值时，直接回收照常进行。

我们首先将内核线程排除在考虑范围之外，因为对这些线程的回收进行限速可能会导致依赖它们的其他操作停滞。

接下来，如果有致命信号挂起，我们不应进行限速，因为这样做只会延迟进程的拆除，我们需要确保在此之前释放足够的内存，然后立即释放所有进程内存。

接下来，我们遍历每个可能允许分配的内存区（有关节点、内存区、zonelist 及相关内容的更多信息，请参见第 2 章第 2.4 节）。

我们只考虑普通内存区（数值上为 `ZONE_NORMAL` 或低于它的内存区，因此实际上这排除了 `ZONE_MOVABLE` 和 `ZONE_DEVICE` 等特殊内存区），并简单地检查每个内存区所在的节点是否允许直接回收，即不表现出内存储备耗尽的迹象。

我们通过 `allow_direct_reclaim()` 检查节点是否有资格进行直接回收，我们将在清单 11-79 中对此进行考察。

最后，如果我们找不到 `ZONE_NORMAL` 或更低的内存区，我们简单地选择不进行任何限速，因为我们无法评估这些内存区。

我们在清单 11-78 中考察限速逻辑。

```text
3775          /* Account for the throttling */
```

<!-- page: 1095 -->

```text
3776          count_vm_event(PGSCAN_DIRECT_THROTTLE);
3777
3778           /*
3779           * If the caller cannot enter the filesystem, it's possible that it
3780           * is due to the caller holding an FS lock or performing a journal
3781           * transaction in the case of a filesystem like ext[3|4]. In this case
,
3782           * it is not safe to block on pfmemalloc_wait as kswapd could be
3783           * blocked waiting on the same lock. Instead, throttle for up to a
3784           * second before continuing.
3785            */
3786          if (!(gfp_mask & __GFP_FS))
3787                  wait_event_interruptible_timeout(pgdat->pfmemalloc_wait,
3788                          allow_direct_reclaim(pgdat), HZ);
3789           else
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
Listing 11-78: mm/vmscan.c: throttle_direct_reclaim() Throttling
```

我们在清单 11-78 中考察的 `throttle_direct_reclaim()` 部分执行实际的限速操作，挂起进程，直到 `kswapd`（即执行间接回收的内核线程）释放足够的内存以允许直接回收继续（请注意，在此阶段，我们在尝试直接回收形式之前已经触发了间接回收）。

如果 Get Free Pages (GFP) 标志掩码中未设置 __GFP_FS，这表明禁止访问文件系统（有关 GFP 标志的更多信息，请参见第 2 章第 2.6 节）。

在这种情况下，我们引入一个超时机制，以避免直接回收和间接回收等待同一资源时发生死锁。

如果不是这种情况，我们只需等待，直到间接回收建立起足够的内存储备，使我们能够继续执行，并且通知我们这种情况已经发生。

最后，在限速之后，我们再次检查是否有致命信号挂起。如果有，在这种情况下，我们实际上会中止直接回收，因为此时间接回收已经完成了所有必要的工作，我们只需退出回收机制并正确处理致命信号即可。

否则，我们简单地继续直接回收。我们正在等待 struct pglist_data->pfmemalloc_wait，这是一个专门用于控制直接回收限速的等待队列。

<!-- page: 1096 -->

当间接回收在 balance_pgdat() 中取得进展时（参见第 11.4.4 节中的清单 11-32），会唤醒此等待队列，在那里会再次测试 allow_direct_reclaim()（参见清单 11-79），如果它返回 true，则唤醒 struct pglist_data->pfmemalloc_wait。

它也会在 prepare_kswapd_sleep() 中被唤醒（参见第 11.4.3 节中的清单 11-30），就在间接回收进程被放入睡眠之前，以防止可能导致直接回收停滞的竞争条件。

```text
We examine allow_direct_reclaim() in Listing 11-79.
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
3693           }
3694
3695          /* If there are no reserves (unexpected config) then do not throttle
*/
3696          if (!pfmemalloc_reserve)
3697                  return true;
3698
3699          wmark_ok = free_pages > pfmemalloc_reserve / 2;
3700
3701          /* kswapd must be awake if processes are being throttled */
3702          if (!wmark_ok && waitqueue_active(&pgdat->kswapd_wait)) {
3703                  if (READ_ONCE(pgdat->kswapd_highest_zoneidx) > ZONE_NORMAL)
3704                          WRITE_ONCE(pgdat->kswapd_highest_zoneidx, ZONE_NORMAL)
;
3705
3706                  wake_up_interruptible(&pgdat->kswapd_wait);
3707           }
3708
```

<!-- page: 1097 -->

```text
3709          return wmark_ok;
3710 }
Listing 11-79: mm/vmscan.c: allow_direct_reclaim()
```

我们首先通过确定该节点是否经历了超过允许次数的间接回收尝试（由 MAX_RECLAIM_RETRIES 定义，硬编码为 16）来开始 allow_direct_reclaim()。如果是这样，那么间接回收对我们没有用处，因此我们只能依靠直接回收，所以应该允许它。

否则，我们遍历指定节点的所有内存区，如果内存区未被管理（由 managed_zone() 确定），即伙伴分配器在那里不管理任何页（有关此内容的更多信息，请参见第 2 章），则跳过该内存区。如果内存区中不包含任何我们可以回收的页（由 zone_reclaimable_pages() 确定），我们也跳过该内存区。

最后，我们累加所有为允许使用 PF_MEMALLOC 任务标志进行分配而设置的储备，即每个内存区的最小水位线，并额外累加每个内存区的空闲页数量。

如果我们发现自己处于没有设置任何储备的不寻常情况，我们退出并允许直接回收，因为我们不能违反不存在的内存储备。这将是一个奇怪的配置，但我们仍然必须考虑到这种情况。

最后，我们通过检查确保跨内存区累加的空闲页数量至少超过跨内存区累加的内存储备数量的一半，来确定直接回收是否可以继续。

这表明回收功能足够合理，直接回收可以在不限速的情况下继续。

最后，如果我们即将指示应该进行限速，我们确保唤醒间接交换，并重置它，以确保它从 ZONE_NORMAL 或更低级别回收，以确保我们获得有助于跨可分配内存区建立内存储备的页。

## 11.7 页簇批次

由于每个 lruvec 都持有一个竞争激烈的 lru_lock，因此通常更高效的做法是在持有锁的情况下对 lruvec 执行批量操作，而不是acquiring/releasing 逐个页簇地获取锁。请注意，我们不对复合页簇进行批处理。

这些批次由 struct folio_batch 对象表示（与传统的 struct pagevec 对象逐字节相同）：

```text
74  /**
75   * struct folio_batch - A collection of folios.
76   *
77   * The folio_batch is used to amortise the cost of retrieving and
78   * operating on a set of folios.  The order of folios in the batch may be
79   * significant (eg delete_from_page_cache_batch()).  Some users of the
```

<!-- page: 1098 -->

```text
80   * folio_batch store "exceptional" entries in it which can be removed
81   * by calling folio_batch_remove_exceptionals().
82   */
83  struct folio_batch {
84          unsigned char nr;
85          bool percpu_pvec_drained;
86          struct folio *folios[PAGEVEC_SIZE];
87  };
Listing 11-80: include/linux/pagevec.h: struct folio_batch
```

最多有 PAGEVEC_SIZE 每个批次中的条目数（这是硬编码为 15 根据结构体对齐规则，这意味着每个批次最终等于 16 系统词， 128 字节 64位系统或 2 每批次的缓存行）。

### 检查每个字段：

### - nr – 指示该批次中存在的页簇数量。

- percpu_pvec_drained – 这是一个标志，指示是否已启动排空操作——即当批处理中的页簇被放回（或排空）到相应的 lruvec 列表时。

```text
• folios – An array of PAGEVEC_SIZE folios.
```

虽然页簇批次可以独立使用，但核心批次维护在一组每 CPU 全局对象中，并按对每个批次中包含的页簇所执行的操作进行区分：

### 11.7.1 每 CPU 页簇批次

### 其余的页簇批次均在 struct cpu_fbatches 中声明，并在 cpu_fbatches: 中实例化：

```text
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

```text
74  };
Listing 11-81: mm/swap.c: struct cpu_fbatches and cpu_fbatches
```

在访问期间，这些对象会持有一把本地锁，该锁在持有期间会禁用抢占。

### 11.7.2 LRU 轮换

为 LRU 轮换维护了一个页簇批次。此操作将页簇放置在非活动列表的尾部，以便它们在下一次被回收（我们将在下文详细讨论此操作）。folio_rotate_reclaimable() 在回写结束时使用此操作（当脏文件页簇的数据被写回磁盘时，有关回写的更多信息请参见第 10 章）。由于这需要禁用中断，因此它与其他批次分开，保存在本地的 struct lru_rotate 对象中，并实例化为 lru_rotate:-

```text
49  /* Protecting only lru_rotate.fbatch which requires disabling interrupts */
50  struct lru_rotate {
51          local_lock_t lock;
52          struct folio_batch fbatch;
53  };
54  static DEFINE_PER_CPU(struct lru_rotate, lru_rotate) = {
55          .lock = INIT_LOCAL_LOCK(lock),
56  };
Listing 11-82: mm/swap.c: struct lru_rotate and lru_rotate
```

在访问期间，这些对象会持有一把本地锁，该锁在持有期间会禁用抢占并屏蔽中断。

### 11.7.3 mlock

最后，对于已被 mlock（即被标记为不可驱逐）的页簇，还有一个单独的 mlock() 页簇列表：-

```text
31  struct mlock_pvec {
32          local_lock_t lock;
33          struct pagevec vec;
34  };
35
36  static DEFINE_PER_CPU(struct mlock_pvec, mlock_pvec) = {
37          .lock = INIT_LOCAL_LOCK(lock),
38  };
Listing 11-83: mm/mlock.c: struct mlock_pvec and mlock_pvec
```

在访问期间，此对象会持有一把本地锁，该锁在持有期间会禁用抢占。

<!-- page: 1100 -->

请注意，此页簇批次是独立维护的——虽然该批次中的页簇会被批量处理，但它们并不使用下文所述的相同回调机制。

### 11.7.4 页簇操作

在考察 lruvec 操作时，我们之前排除了使用页簇批次的操作。这些操作被实现为回调函数，用于执行所需的具体操作。现在我们来研究它们：

```text
lru_deactivate_fn()
folio_activate_fn()
lru_lazyfree_fn()
lru_move_tail_fn()
lruvec_add_folio()            lruvec_del_folio()          lruvec_add_folio_tail()
lru_add_fn()             lru_deactivate_file_fn()
```

图 11-24：lruvec 页簇批次排空回调

这些函数实际上负责将页簇添加和移除出 lruvec，当每个页簇批次被排空时，作为 move_fn_t 回调被调用。这既发生在页簇达到其最大尺寸（PAGEVEC_SIZE）时，也发生在手动触发排空时。

###  folio_batch_move_lru() 函数执行对每个批次的实际排空操作：-

```text
232  static void folio_batch_move_lru(struct folio_batch *fbatch, move_fn_t move_fn
```

)

```text
233  {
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

![Vector illustrations or tables on PDF page 1100](../images/page-1100-vector-snapshot.png)

<!-- page: 1101 -->

```text
244
245                  lruvec = folio_lruvec_relock_irqsave(folio, lruvec, &flags);
246                  move_fn(lruvec, folio);
247
248                  folio_set_lru(folio);
249           }
250
251          if (lruvec)
252                  unlock_page_lruvec_irqrestore(lruvec, flags);
253          folios_put(fbatch->folios, folio_batch_count(fbatch));
254          folio_batch_init(fbatch);
255  }
Listing 11-84: mm/swap.c: folio_batch_move_lru()
```

逻辑如下：

1。对于页簇批次中的每一项（计数取自 nr 字段，通过 folio_batch_count() 访问）：-

(a) 如果页簇的 LRU 标志已设置，则将其清除，并通过 folio_test_clear_lru() 判断该标志之前是否已设置。(b) 如果指定的回调不是 lru_add_fn()，且该页簇为非 LRU 页簇（即当前不在任何 LRU 链表上），则跳过该页簇——在此处预期会对非 LRU 页簇执行操作的唯一情况是它们通过 lru_add_fn() 被添加时。(c) 使用 folio_lruvec_relock_irqsave() 确定该页簇所在的 lruvec（通过 folio_lruvec()），并将其与我们上次加锁的 lruvec 进行比较——如果两者相同，则不执行任何操作；否则，通过 unlock_page_lruvec_irqrestore() 释放之前的锁，并通过 folio_lruvec_lock_irqsave() 获取新 lruvec 的锁。在持有 lruvec 锁期间，我们始终禁用中断。(d) 调用指定的回调 move_fn。请注意，每个回调在执行其操作之前都会增加页簇的引用计数。

通过 folio_get() 确保它不会在底层被释放。(e) 通过 folio_set_lru() 设置页簇的 LRU 标志。

```text
2. Unlock the lruvec via unlock_page_lruvec_irqrestore().
```

3。使用 folios_put() 递减每个页簇的引用计数，该引用计数在页簇操作期间已被递增。

4。最后，通过 folio_batch_init() 重置页簇——这将把 nr 字段重置为 0，并将 percpu_pvec_drained 设置为 false。请注意，在调用此函数之前已获取本地锁，因此可以安全地修改该批次。

folio_batch_move_lru() 仅由执行排空操作的函数直接调用。否则，使用 folio_batch_add_and_move()，该函数会将操作添加到批次中；如果批次已满或发生边缘情况条件，则通过 folio_batch_move_lru() 排空该批次：-

```text
257  static void folio_batch_add_and_move(struct folio_batch *fbatch,
258                  struct folio *folio, move_fn_t move_fn)
```

<!-- page: 1102 -->

```text
259  {
260          if (folio_batch_add(fbatch, folio) && !folio_test_large(folio) &&
261              !lru_cache_disabled())
262                  return;
263          folio_batch_move_lru(fbatch, move_fn);
264  }
Listing 11-85: mm/swap.c: folio_batch_add_and_move()
```

我们始终执行排空操作的边界情况是——页簇为复合页（通过 folio_test_large() 检查）或 LRU 缓存被完全禁用（通过 lru_cache_disabled() 检查）。在前一种情况下，由于底层基础页已经很大，对操作进行批处理的意义较小。

页簇通过 folio_batch_add() 添加到每个批次中，该函数返回批次中仍可用的槽位数量。当然，调用此函数时必须持有适用于该批次的任何本地锁：

```text
116  /**
117   * folio_batch_add() - Add a folio to a batch.
118   * @fbatch: The folio batch.
119   * @folio: The folio to add.
120   *
121   * The folio is added to the end of the batch.
122   * The batch must have previously been initialised using folio_batch_init().
123   *
124   * Return: The number of slots still available.
125   */
126  static inline unsigned folio_batch_add(struct folio_batch *fbatch,
127                  struct folio *folio)
128  {
129          fbatch->folios[fbatch->nr++] = folio;
130          return fbatch_space(fbatch);
131  }
Listing 11-86: include/linux/pagevec.h: folio_batch_add()
```

### 这通过 fbatch_space() 确定可用的页簇批次空间：

```text
111  static inline unsigned int fbatch_space(struct folio_batch *fbatch)
112  {
113          return PAGEVEC_SIZE - fbatch->nr;
114  }
Listing 11-87: include/linux/pagevec.h: fbatch_space()
```

这仅仅是从页簇批次大小 PAGEVEC_SIZE 中减去批次中当前的页簇数量。由于批次是每 CPU 的，并且由于本地锁的存在，抢占将被禁用，因此此操作是安全的。

### 检查每个调用 folio_batch_add_and_move，这些是除排空外所有批量操作页簇的函数

<!-- page: 1103 -->

### 它们，即所有用户空间页簇在 lruvecs 中被操作的一般方式：-

```text
deactivate_page()
mark_page_lazyfree()
deactivate_file_folio()
lru_lazyfree_fn()
lru_deactivate_fn()
lru_deactivate_file_fn()
folio_batch_add_and_move()
folio_activate_fn()
lru_add_fn()
lru_move_tail_fn()
folio_activate()
folio_add_lru()
folio_rotate_reclaimable()
```

图 11-25：非排空页簇批处理操作

除 folio_add_lru() 外，所有这些操作都在列表之间移动页簇（mark_page_lazyfree() 只是将页簇移动到非活动列表），而 folio_add_lru() 是唯一将页簇首次添加到 LRU 的方式。让我们首先研究这一点：-

### 11.7.5 将页簇添加到批处理

### 我们使用 folio_add_lru() 将页簇添加到批处理，我们在清单 11-88 中对其进行研究。

```text
470  /**
471   * folio_add_lru - Add a folio to an LRU list.
472   * @folio: The folio to be added to the LRU.
473   *
474   * Queue the folio for addition to the LRU. The decision on whether
475   * to add the page to the [in]active [file|anon] list is deferred until the
476   * folio_batch is drained. This gives a chance for the caller of folio_add_lru
()
477   * have the folio added to the active list using folio_mark_accessed().
478   */
479  void folio_add_lru(struct folio *folio)
480  {
481          struct folio_batch *fbatch;
482
483          VM_BUG_ON_FOLIO(folio_test_active(folio) &&
484                          folio_test_unevictable(folio), folio);
485          VM_BUG_ON_FOLIO(folio_test_lru(folio), folio);
```

![Vector illustrations or tables on PDF page 1103](../images/page-1103-vector-snapshot.png)

<!-- page: 1104 -->

```text
486
487          folio_get(folio);
488          local_lock(&cpu_fbatches.lock);
489          fbatch = this_cpu_ptr(&cpu_fbatches.lru_add);
490          folio_batch_add_and_move(fbatch, folio, lru_add_fn);
491          local_unlock(&cpu_fbatches.lock);
492  }
Listing 11-88: mm/swap.c: folio_add_lru()
```

这里的逻辑很直接——在进行一些健全性断言之后，我们增加页簇的引用计数，以防止其在底层被释放；从 cpu_fbatches 对象中获取本地锁（禁用抢占）；从 cpu_fbatches.lru_add 中获取该 CPU 的批次；然后调用 folio_batch_add_and_move() 执行批量添加，最后释放本地锁。

folio_add_lru() 作为将页簇添加到 LRU 的机制，处于所有可驱逐用户内存页簇分配的核心位置（因为页簇必须被放置在 LRU 上才能被驱逐）。

因此，考察哪些代码调用了该函数是有意义的，这能让我们更广泛地了解 LRU 与内核其余部分之间的交互。我们在下文中考察对 folio_add_lru() 的匿名页簇和文件后备页簇调用。

对于匿名调用，我们指出哪些非核心子系统的调用者调用了某些函数，这些函数为了简洁起见也被排除在外。其意图是仅突出核心调用者。

<!-- page: 1105 -->

```text
Fork Functions
dup_mmap()
copy_page_range()
copy_p4d_range()
copy_pud_range()
Page Fault Functions
copy_pmd_range()
handle_mm_fault()
wp_page_copy()
copy_pte_range()
__handle_mm_fault()
do_wp_page()
copy_present_pte()
handle_pte_fault()
do_swap_page()
do_anonymous_page()
copy_present_page()
lru_cache_add_inactive_or_unevictable()
Used by swap, THP, FUSE,
lru_cache_add()
shmem, migrate, userfaultfd
shmem Functions                                                                                                            Reclaim Functions
shmem_getpage()                 shmem_getpage_gfp()                 folio_add_lru()
shrink_active_list()
shmem_read_mapping_page_gfp()             shmem_fault()                  folio_putback_lru()                 move_pages_to_lru()
Used by THP, DAMON,
putback_lru_page()
shrink_inactive_list()
madvise, cgroup, migrate
reclaim_page_list()
```

## 图 11-26：匿名页簇对 folio_add_lru() 的调用

# 图例：

# - 表示最终触发页簇被添加到 LRU 的关键函数。

```text
•  Denotes folio_add_lru() .
```

- 表示具有特定文件系统调用者，在某些情况下还有 shmem 或 secretmem 调用者的函数，为简洁起见我们省略了这些调用者。

![Vector illustrations or tables on PDF page 1105](../images/page-1105-vector-snapshot.png)

<!-- page: 1106 -->

```text
Page Fault Functions
handle_mm_fault()
do_wp_page()
__handle_mm_fault()
wp_page_copy()
handle_pte_fault()
do_fault()
do_read_fault()         do_cow_fault()         do_shared_fault()
finish_fault()
do_set_pte()
lru_cache_add_inactive_or_unevictable()
File Map Functions
read_mapping_folio()
lru_cache_add()
add_to_page_cache_lru()
folio_add_lru()
read_cache_folio()
readahead_expand()
filemap_add_folio()
do_read_cache_folio()
__filemap_get_folio()
ra_alloc_folio()                                                   filemap_create_folio()
pagecache_get_page()
filemap_get_pages()
page_cache_ra_order()              do_sync_mmap_readahead()
page_cache_sync_ra()
ondemand_readahead()
filemap_lock_folio()
filemap_read()
page_cache_async_ra()             page_cache_sync_readahead()
filemap_get_folio()
generic_file_read_iter()
filemap_readahead()               do_async_mmap_readahead()
filemap_fault()
page_cache_async_readahead()
Readahead functions                                                                                                       File Map Functions
```

## 图 11-27：文件后备页簇对 folio_add_lru() 的调用

```text
Examining lru_add_fn():-
192  static void lru_add_fn(struct lruvec *lruvec, struct folio *folio)
```

![Vector illustrations or tables on PDF page 1106](../images/page-1106-vector-snapshot.png)

<!-- page: 1107 -->

```text
193  {
194          int was_unevictable = folio_test_clear_unevictable(folio);
195          long nr_pages = folio_nr_pages(folio);
196
197          VM_BUG_ON_FOLIO(folio_test_lru(folio), folio);
198
199           /*
200           * Is an smp_mb__after_atomic() still required here, before
201           * folio_evictable() tests the mlocked flag, to rule out the
possibility
202           * of stranding an evictable folio on an unevictable LRU?  I think
203           * not, because __munlock_page() only clears the mlocked flag
204           * while the LRU lock is held.
205            *
206           * (That is not true of __page_cache_release(), and not necessarily
207           * true of release_pages(): but those only clear the mlocked flag
after
208           * folio_put_testzero() has excluded any other users of the folio.)
209            */
210          if (folio_evictable(folio)) {
211                  if (was_unevictable)
212                          __count_vm_events(UNEVICTABLE_PGRESCUED, nr_pages);
213          } else {
214                  folio_clear_active(folio);
215                  folio_set_unevictable(folio);
216                    /*
217                   * folio->mlock_count = !!folio_test_mlocked(folio)?
218                   * But that leaves __mlock_page() in doubt whether another
219                   * actor has already counted the mlock or not.  Err on the
220                   * safe side, underestimate, let page reclaim fix it, rather
221                   * than leaving a page on the unevictable LRU indefinitely.
222                     */
223                  folio->mlock_count = 0;
224                  if (!was_unevictable)
225                          __count_vm_events(UNEVICTABLE_PGCULLED, nr_pages);
226           }
227
228          lruvec_add_folio(lruvec, folio);
229          trace_mm_lru_insertion(folio);
230  }
Listing 11-89: mm/swap.c: lru_add_fn()
```

### 逻辑如下：-

1. 通过 folio_test_clear_unevictable() 测试并清除 PG_unevictable 页标志。这样做是因为该页簇之前可能处于不可回收状态，但现在已变为可回收状态（其 PG_mlocked 标志已被清除，和/或其映射的不可回收状态已被清除）。

<!-- page: 1108 -->

2. 通过 folio_test_lru() 断言该页簇尚未位于 LRU 列表上，因为如果这种情况发生，我们将遇到严重的内核错误。

3. 通过 folio_evictable() 确定该页簇是否可回收，该函数确保页簇的映射字段未被标记为不可回收，且未被标记为 mlocked。

4. 如果页簇不可回收，我们清除 active 页标志，设置 PG_unevictable 页标志，重置 mlock_count 并更新统计信息。

### 5. 最后，我们通过 lruvec_add_folio() 执行将页簇添加到 LRU 列表的实际任务。

### 11.7.6 页簇激活

```text
Examining folio_activate():-
369  static void folio_activate(struct folio *folio)
370  {
371          if (folio_test_lru(folio) && !folio_test_active(folio) &&
372              !folio_test_unevictable(folio)) {
373                  struct folio_batch *fbatch;
374
375                  folio_get(folio);
376                  local_lock(&cpu_fbatches.lock);
377                  fbatch = this_cpu_ptr(&cpu_fbatches.activate);
378                  folio_batch_add_and_move(fbatch, folio, folio_activate_fn);
379                  local_unlock(&cpu_fbatches.lock);
380           }
381  }
Listing 11-90: mm/swap.c: folio_activate()
```

当页簇需要被主动激活时，即放置在该页簇 lruvec 的 active LRU 列表上时，会调用此函数。逻辑很简单——如果页簇被标记为 LRU，尚未被激活，且不是不可回收的，则增加其引用计数（以便在 folio_batch_move_lru() 排空时递减），并在本地锁保护下调用 folio_batch_add_and_move() 将页簇添加到激活批次中。

### 检查 folio_activate_fn()，该函数在批次排空时被调用：-

```text
344  static void folio_activate_fn(struct lruvec *lruvec, struct folio *folio)
345  {
346          if (!folio_test_active(folio) && !folio_test_unevictable(folio)) {
347                  long nr_pages = folio_nr_pages(folio);
348
349                  lruvec_del_folio(lruvec, folio);
350                  folio_set_active(folio);
351                  lruvec_add_folio(lruvec, folio);
```

<!-- page: 1109 -->

```text
352                  trace_mm_lru_activate(folio);
353
354                  __count_vm_events(PGACTIVATE, nr_pages);
355                  __count_memcg_events(lruvec_memcg(lruvec), PGACTIVATE,
356                                           nr_pages);
357           }
358  }
Listing 11-91: mm/swap.c: folio_activate_fn()
```

我们首先再次检查页簇是否处于 active 状态且可回收，这是在本地锁保护下运行的，因此禁用了抢占，所以我们不应该遇到状态在背后发生变化的情况。

然后，我们简单地通过 lruvec_del_folio() 将页簇从其当前 LRU 列表中移除，通过 folio_set_active() 标记页簇的 active 标志，然后通过 lruvec_add_folio() 将其重新添加回 active LRU 列表。

### 此外，我们通过 trace_mm_lru_activate() 在 tracefs 中标记该事件并更新统计信息。

folio_activate() 仅由 folio_mark_accessed() 调用，后者是内核用于手动将页簇在 inactive（非活动）、inactive/referenced（非活动/已引用）、active/unreferenced（活动/未引用）状态之间循环的关键函数（参见图 11-7 和清单 11-11）。

### 11.7.7 页簇轮换

```text
We examine folio_rotate_reclaimable() in Listing 11-92.
276  /*
277   * Writeback is about to end against a folio which has been marked for
278   * immediate reclaim.  If it still appears to be reclaimable, move it
279   * to the tail of the inactive list.
280   *
281   * folio_rotate_reclaimable() must disable IRQs, to prevent nasty races.
282   */
283  void folio_rotate_reclaimable(struct folio *folio)
284  {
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
295           }
296  }
```

<!-- page: 1110 -->

```text
Listing 11-92: mm/swap.c: folio_rotate_reclaimable()
```

当回写即将结束时，即在脏页（dirty page，指相对于磁盘上支撑它的文件数据已发生变化的页）中的数据已被写回时，如果且仅如果该页簇也被标记了回收（reclaim）标志（即它当前正受到内存回收的影响，因此即将被驱逐），则会在 folio_end_writeback() 中调用此函数：

```text
1599 void folio_end_writeback(struct folio *folio)
1600 {
1601           /*
1602           * folio_test_clear_reclaim() could be used here but it is an
1603           * atomic operation and overkill in this particular case. Failing
1604           * to shuffle a folio marked for immediate reclaim is too mild
1605           * a gain to justify taking an atomic operation penalty at the
1606           * end of every folio writeback.
1607            */
1608          if (folio_test_reclaim(folio)) {
1609                  folio_clear_reclaim(folio);
1610                  folio_rotate_reclaimable(folio);
1611           }
...
1627 }
Listing 11-93: mm/filemap.c: Excerpt of folio_end_writeback()
```

该页簇当前可能并不位于非活动列表的末尾（即可能尚未处于可被回收的状态），因为内存回收可能因回写而被阻塞，因此此函数确保一旦回写完成，该页簇即可立即用于内存回收。

请注意，folio_rotate_reclaimable() 断言该页簇必须处于未锁定、干净（即不再需要执行回写）、可驱逐且当前存在于 LRU 链表上的状态。我们在禁用抢占和中断的情况下调用 folio_batch_add_and_move()，以避免不幸的竞争条件。

通常，它会增加页簇中的引用计数（稍后由 folio_batch_move_lru() 在清空时递减），并调用 folio_batch_add_and_move() 在本地锁保护下将页簇添加到激活批次中。

```text
Examining lru_move_tail_fn():-
266  static void lru_move_tail_fn(struct lruvec *lruvec, struct folio *folio)
267  {
268          if (!folio_test_unevictable(folio)) {
269                  lruvec_del_folio(lruvec, folio);
270                  folio_clear_active(folio);
271                  lruvec_add_folio_tail(lruvec, folio);
272                  __count_vm_events(PGROTATED, folio_nr_pages(folio));
273           }
```

<!-- page: 1111 -->

```text
274  }
Listing 11-94: mm/swap.c: lru_move_tail_fn()
```

我们重新断言不可驱逐测试，以确保该页簇此后未被标记为不可驱逐，然后将其从当前 LRU 中移除，使其非活动化，并将其添加到非活动 LRU 列表的末尾，如清单 11-14 所示。

### 11.7.8 页簇非活动化

```text
Examining deactivate_page():-
679  /*
680   * deactivate_page - deactivate a page
681   * @page: page to deactivate
682   *
683   * deactivate_page() moves @page to the inactive list if @page was on the
active
684   * list and was not an unevictable page.  This is done to accelerate the
reclaim
685   * of @page.
686   */
687  void deactivate_page(struct page *page)
688  {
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
700           }
701  }
Listing 11-95: mm/swap.c: deactivate_page()
```

这断言该页簇位于 LRU 上、处于活动状态且可驱逐，然后执行常规的引用计数增加和本地锁获取（在此情况下仅禁用抢占），随后调用 folio_batch_add_and_move() 以执行批次填充（并使用 lru_deactivate_fn() 进行清空）。

```text
Examining lru_deactivate_fn():-
576  static void lru_deactivate_fn(struct lruvec *lruvec, struct folio *folio)
577  {
578          if (folio_test_active(folio) && !folio_test_unevictable(folio)) {
```

<!-- page: 1112 -->

```text
579                  long nr_pages = folio_nr_pages(folio);
580
581                  lruvec_del_folio(lruvec, folio);
582                  folio_clear_active(folio);
583                  folio_clear_referenced(folio);
584                  lruvec_add_folio(lruvec, folio);
585
586                  __count_vm_events(PGDEACTIVATE, nr_pages);
587                  __count_memcg_events(lruvec_memcg(lruvec), PGDEACTIVATE,
588                                           nr_pages);
589           }
590  }
Listing 11-96: mm/swap.c: lru_deactivate_fn()
```

这断言该页簇仍处于活动状态且不可驱逐。然后 LRU 清除其活动标志和引用标志，并将其添加到非活动列表中。

DAMON 监控工具（参见后续关于此机制的章节）在 damon_pa_deactivate_pages() 中调用此功能，或者在 madvise() 函数 madvise_cold_or_pageout_pte_range() 中调用，当使用 MADV_COLD 或 MADV_PAGEOUT madvise 选项时触发。

### 11.7.9 文件页簇的停用

```text
Examining deactivate_file_folio():-
654  /**
655   * deactivate_file_folio() - Deactivate a file folio.
656   * @folio: Folio to deactivate.
657   *
658   * This function hints to the VM that @folio is a good reclaim candidate,
659   * for example if its invalidation fails due to the folio being dirty
660   * or under writeback.
661   *
662   * Context: Caller holds a reference on the folio.
663   */
664  void deactivate_file_folio(struct folio *folio)
665  {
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

```text
675          folio_batch_add_and_move(fbatch, folio, lru_deactivate_file_fn);
676          local_unlock(&cpu_fbatches.lock);
677  }
Listing 11-97: mm/swap.c: deactivate_file_folio()
```

请注意，除了确保该页簇是可驱逐的之外，我们在此处不对页簇的状态做出其他断言。与其他 LRU 操作不同，我们仅通过本地锁禁用抢占，并像往常一样调用 folio_batch_add_and_move()。

```text
Examining lru_deactivate_file_fn():-
514  /*
515   * If the folio cannot be invalidated, it is moved to the
516   * inactive list to speed up its reclaim.  It is moved to the
517   * head of the list, rather than the tail, to give the flusher
518   * threads some time to write it out, as this is much more
519   * effective than the single-page writeout from reclaim.
520   *
521   * If the folio isn't mapped and dirty/writeback, the folio
522   * could be reclaimed asap using the reclaim flag.
523   *
524   * 1. active, mapped folio -> none
525   * 2. active, dirty/writeback folio -> inactive, head, reclaim
526   * 3. inactive, mapped folio -> none
527   * 4. inactive, dirty/writeback folio -> inactive, head, reclaim
528   * 5. inactive, clean -> inactive, tail
529   * 6. Others -> none
530   *
531   * In 4, it moves to the head of the inactive list so the folio is
532   * written out by flusher threads as this is much more efficient
533   * than the single-page writeout from reclaim.
534   */
535  static void lru_deactivate_file_fn(struct lruvec *lruvec, struct folio *folio)
536  {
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

```text
551          if (folio_test_writeback(folio) || folio_test_dirty(folio)) {
552                    /*
553                   * Setting the reclaim flag could race with
554                   * folio_end_writeback() and confuse readahead.  But the
555                   * race window is _really_ small and  it's not a critical
556                   * problem.
557                     */
558                  lruvec_add_folio(lruvec, folio);
559                  folio_set_reclaim(folio);
560          } else {
561                    /*
562                   * The folio's writeback ended while it was in the batch.
563                   * We move that folio to the tail of the inactive list.
564                     */
565                  lruvec_add_folio_tail(lruvec, folio);
566                  __count_vm_events(PGROTATED, nr_pages);
567           }
568
569          if (active) {
570                  __count_vm_events(PGDEACTIVATE, nr_pages);
571                  __count_memcg_events(lruvec_memcg(lruvec), PGDEACTIVATE,
572                                           nr_pages);
573           }
574  }
Listing 11-98: mm/swap.c: lru_deactivate_file_fn()
```

这个函数相当复杂，因为文件支持的页簇涉及更多的逻辑来处理文件系统操作。我们首先确保该页簇既不是不可驱逐的（通过 folio_test_unevictable()），也不是已映射的（通过有用的函数 folio_mapped()，该函数确定页簇是否映射到用户空间）。我们不能触碰不可驱逐的页簇，也不应该尝试停用当前映射到用户空间的页簇。

然后，我们将该页簇从页簇批处理 LRU 列表中移除，清除其 active 和 referenced 标志。如果该页簇正在进行回写（即它已被弄脏并正在写回磁盘）或者是脏页（即有尚未写回磁盘的更改），则通过 folio_set_reclaim() 将其标记为待回收；如果这两种情况都不存在，则立即将其放入非活动 LRU 列表的尾部，表明该页簇将下一个被回收。

唯一调用 deactivate_file_folio() 的函数是 invalidate_mapping_pagevec()，当 inode 需要使其所有映射失效（包括页簇批处理上的映射）时，会调用该函数。

### 11.7.10 页簇延迟释放 (Folio Lazy Free)

```text
Examining mark_page_lazyfree():-
703  /**
```

<!-- page: 1115 -->

```text
704   * mark_page_lazyfree - make an anon page lazyfree
705   * @page: page to deactivate
706   *
707   * mark_page_lazyfree() moves @page to the inactive file list.
708   * This is done to accelerate the reclaim of @page.
709   */
710  void mark_page_lazyfree(struct page *page)
711  {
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
724           }
725  }
Listing 11-99: mm/swap.c: mark_page_lazyfree()
```

此函数执行了大量测试，以确保相关的页簇位于 LRU 链表上、是匿名页簇、由交换空间支持（匿名页簇始终由交换空间支持，除非正在被延迟释放）、不在交换缓存中（关于交换缓存的更多信息将在交换空间章节中介绍）且不是不可驱逐的。然后，它执行常规的页簇引用计数递增操作，并通过应用本地锁来禁用抢占。

顾名思义，此函数用于延迟释放页簇。当通过 madvise_dontneed_free() 以及 madvise_free_single_vma() 和 madvise_free_pte_range()（进而通过 walk_page_range() 使用 madvise_free_walk_ops 回调）将内存标记为 MADV_DONTNEED 时，madvise() 系统调用会使用此函数。它也被用于 madvise_free_huge_pmd() 中的大页情况。

```text
Examining lru_lazyfree_fn():-
592  static void lru_lazyfree_fn(struct lruvec *lruvec, struct folio *folio)
593  {
594          if (folio_test_anon(folio) && folio_test_swapbacked(folio) &&
595              !folio_test_swapcache(folio) && !folio_test_unevictable(folio)) {
596                  long nr_pages = folio_nr_pages(folio);
597
598                  lruvec_del_folio(lruvec, folio);
599                  folio_clear_active(folio);
600                  folio_clear_referenced(folio);
601                    /*
```

<!-- page: 1116 -->

```text
602                   * Lazyfree folios are clean anonymous folios.  They have
603                   * the swapbacked flag cleared, to distinguish them from
normal
604                   * anonymous folios
605                     */
606                  folio_clear_swapbacked(folio);
607                  lruvec_add_folio(lruvec, folio);
608
609                  __count_vm_events(PGLAZYFREE, nr_pages);
610                  __count_memcg_events(lruvec_memcg(lruvec), PGLAZYFREE,
611                                           nr_pages);
612           }
613  }
Listing 11-100: mm/swap.c: lru_lazyfree_fn()
```

此函数在 lruvec 锁的保护下，重新断言该页簇是匿名的、由交换空间支持的、不在交换缓存中且可驱逐的。

随后，该页簇从其当前的 LRU 链表中移除，被去激活，清除引用标志，然后独特地清除其 swapbacked 状态，再被添加回 LRU 链表。在这种情况下，由于 folio_lru_list() 在通过 lruvec_add_folio() 添加时会将其识别为文件页簇，因此它将进入非活动文件 LRU 链表。

延迟释放的页簇在内存回收过程中会在 shrink_page_list() 中被显式检查（参见清单 11-63）。

### 11.7.11 mlock 页簇批次

mlock() 逻辑维护一个独立的页簇批次，用于将页簇移动到不可驱逐 LRU 链表（实际上并不存在这样的 LRU 链表，但无论如何，这些页簇会被标记为不可驱逐，并从所有 LRU 链表中移除）。

请注意，此逻辑使用页簇批次的传统命名方案——页向量（page vectors）或 pagevecs。它们与页簇批次完全等效，因此每当看到 “pagevec” 时，请将其替换为 “folio batch”（页簇批次）。

```text
The functions __mlock_page(), __mlock_new_page() and __munlock_page()
all interact with LRU lists directly via add_page_to_lru_list() and
del_page_from_lru_list() (each of which ultimately invoke lruvec_add_folio()
and lruvec_del_folio() respectively).
```

这些函数执行实际的 lruvec 操作，并在页簇批次被排空时调用，无论是批次已满还是直接触发了排空操作：

```text
61  static struct lruvec *__mlock_page(struct page *page, struct lruvec *lruvec)
62  {
63          /* There is nothing more we can do while it's off LRU */
64          if (!TestClearPageLRU(page))
65                  return lruvec;
66
67          lruvec = folio_lruvec_relock_irq(page_folio(page), lruvec);
```

<!-- page: 1117 -->

```text
68
69          if (unlikely(page_evictable(page))) {
70                    /*
71                   * This is a little surprising, but quite possible:
72                   * PageMlocked must have got cleared already by another CPU.
73                   * Could this page be on the Unevictable LRU?  I'm not sure,
74                   * but move it now if so.
75                     */
76                  if (PageUnevictable(page)) {
77                          del_page_from_lru_list(page, lruvec);
78                          ClearPageUnevictable(page);
79                          add_page_to_lru_list(page, lruvec);
80                          __count_vm_events(UNEVICTABLE_PGRESCUED,
81                                            thp_nr_pages(page));
82                    }
83                  goto out;
84           }
85
86          if (PageUnevictable(page)) {
87                  if (PageMlocked(page))
88                            page->mlock_count++;
89                  goto out;
90           }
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
101  }
Listing 11-101: mm/mlock.c: __mlock_page()
```

### 逻辑如下：

### 1. 断言该页簇位于 LRU 上，并原子地将其标记为非 LRU；如果它已经是非 LRU，则中止操作。

2. 如果我们尚未获取该页簇的 lruvec，则获取它；如果尚未加锁，则通过 folio_lruvec_relock_irq() 对其进行加锁。

3. 通过 page_evictable() 检查该页是否可驱逐，该函数会同时检查 PG_mlocked 页簇标志以及页簇映射字段中的不可驱逐（unevictable）标志（有关此操作的更多详细信息，请参阅 mlock() 相关章节）。在此阶段，该页簇至少应被标记为 mlocked，因此我们不期望出现这种情况。随后我们提前退出。

<!-- page: 1118 -->

(a) 此处处理一个边缘情况——如果 PG_mlocked 标志已被另一个正在竞争此操作的核心清除，我们通过清除不可驱逐页簇标志来“拯救”该页簇（请记住，lruvec_add_folio() 使用 folio_lru_list() 来确定将页簇放置在哪个 LRU 列表上——如果设置了不可驱逐页簇标志，它不会将其放置在活动/非活动 LRU 列表上；如果清除了该标志，则会放置）。

4. 如果该页已被标记为不可驱逐且已 mlock，我们递增该页簇的 mlock_count 字段并提前退出。

5. 我们遇到正常情况——将该页簇从其当前 LRU 列表中移除，清除其活动页簇标志并将其标记为不可驱逐，根据页簇标志当前是否已设置来设置 mlock_count 计数，并调用 add_page_to_lru_list()，该函数将仅更新统计信息。

6. 最后，我们设置 LRU 页簇标志，以标记该页簇现在位于虚拟不可驱逐 LRU 列表上。

__mlock_new_page() 针对新分配的页簇被调用，因此其逻辑显著简化：

```text
103  static struct lruvec *__mlock_new_page(struct page *page, struct lruvec *
lruvec)
104  {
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
116  out:
117          add_page_to_lru_list(page, lruvec);
118          SetPageLRU(page);
119          return lruvec;
120  }
Listing 11-102: mm/mlock.c: __mlock_new_page()
```

最后，__munlock_page() 执行与 __mlock_page() 相反的操作。

这些函数都与专门用于 mlock() 操作的 mlock_pvec 页簇批次进行交互。中央排空函数调用特定的排空函数是 mlock_pagevec()：

```text
179  /*
180   * mlock_pagevec() is derived from pagevec_lru_move_fn():
```

<!-- page: 1119 -->

```text
181   * perhaps that can make use of such page pointer flags in future,
182   * but for now just keep it for mlock.  We could use three separate
183   * pagevecs instead, but one feels better (munlocking a full pagevec
184   * does not need to drain mlocking pagevecs first).
185   */
186  static void mlock_pagevec(struct pagevec *pvec)
187  {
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
203                    else
204                          lruvec = __munlock_page(page, lruvec);
205           }
206
207          if (lruvec)
208                  unlock_page_lruvec_irq(lruvec);
209          release_pages(pvec->pages, pvec->nr);
210          pagevec_reinit(pvec);
211  }
Listing 11-103: mm/mlock.c: mlock_pagevec()
```

页簇批次中每个页簇指针的低两位用于指示该页簇旨在调用 __mlock_page()（设置了 LRU_PAGE）、__mlock_new_page()（设置了 NEW_PAGE）还是 __munlock_page()（未设置任何低位标志）。

此函数根据需要调用各个排空函数，通过 unlock_page_lruvec_irq() 释放持有的任何 lruvec 锁，通过 release_pages() 递减页簇引用计数，并通过 pagevec_reinit() 清除页簇批次以备再次使用。

### 当页簇批次满时，最终调用 mlock_pagevec() 的函数如下：

```text
239  /**
240   * mlock_folio - mlock a folio already on (or temporarily off) LRU
241   * @folio: folio to be mlocked.
242   */
```

<!-- page: 1120 -->

```text
243  void mlock_folio(struct folio *folio)
244  {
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
255           }
256
257          folio_get(folio);
258          if (!pagevec_add(pvec, mlock_lru(&folio->page)) ||
259              folio_test_large(folio) || lru_cache_disabled())
260                  mlock_pagevec(pvec);
261          local_unlock(&mlock_pvec.lock);
262  }
Listing 11-104: mm/mlock.c: mlock_folio()
264  /**
265   * mlock_new_page - mlock a newly allocated page not yet on LRU
266   * @page: page to be mlocked, either a normal page or a THP head.
267   */
268  void mlock_new_page(struct page *page)
269  {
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
284  }
Listing 11-105: mm/mlock.c: mlock_new_page()
286  /**
```

<!-- page: 1121 -->

```text
287   * munlock_page - munlock a page
288   * @page: page to be munlocked, either a normal page or a THP head.
289   */
290  void munlock_page(struct page *page)
291  {
292          struct pagevec *pvec;
293
294          local_lock(&mlock_pvec.lock);
295          pvec = this_cpu_ptr(&mlock_pvec.vec);
296           /*
297           * TestClearPageMlocked(page) must be left to __munlock_page(),
298           * which will check whether the page is multiply mlocked.
299            */
300
301          get_page(page);
302          if (!pagevec_add(pvec, page) ||
303              PageHead(page) || lru_cache_disabled())
304                  mlock_pagevec(pvec);
305          local_unlock(&mlock_pvec.lock);
306  }
Listing 11-106: mm/mlock.c: munlock_page()
```

这些函数中的每一个都执行类似的操作——它们获取页簇批次的本地锁以禁用抢占，设置或清除 PG_mlocked 页簇标志，更新统计信息，通过 folio_get() 或遗留等效函数 get_page() 递增页簇引用计数，然后尝试通过 pagevec_add()（与 folio_batch_add() 完全等效）将页簇添加到每 CPU lruvec 中；如果页簇是复合页（通过 folio_test_large() 测试）或 LRU 缓存被完全禁用（下文将讨论），则绕过批次。最后，释放本地锁。

这里有一处不同，即设置一个标志以指示应对页簇批次（folio batch）中的每个页簇应用哪种操作——使用 mlock_lru() 来分配 LRU_PAGE，使用 mlock_new() 来分配 LRU_NEW。

### 11.7.12 页簇批次排空

当页簇批次被“排空”（drained）时，会调用其排空回调函数，并执行其被批量处理所对应的操作。

排空可以在批次满时通过 folio_batch_add_and_move() 单独发生，此时会在适当的回调上调用 folio_batch_move_lru()；也可以在特定情况下执行每 CPU 全局排空时发生。

执行每 CPU 全局排空的关键函数是 lru_add_drain_cpu()（它假设抢占已被禁用，通常是通过应用本地锁来实现的）：

```text
615  /*
616   * Drain pages out of the cpu's folio_batch.
```

<!-- page: 1122 -->

```text
617   * Either "cpu" is the current CPU, and preemption has already been
618   * disabled; or "cpu" is being hot-unplugged, and is already dead.
619   */
620  void lru_add_drain_cpu(int cpu)
621  {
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
637           }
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
652  }
Listing 11-107: mm/swap.c: lru_add_drain_cpu()
```

请注意，使用 data_race() 来表示预期存在数据竞争且可以容忍，并显式地为此禁用了 KCSAN 检查（这是一个超出本节范围的话题）。

### 这依次针对每个回调调用 folio_batch_move_lru()：

### 通过 lru_add_fn() 添加页簇。

### 通过 lru_move_tail_fn() 进行可回收页簇的轮换。

```text
Folio file deactivation via lru_deactivate_file_fn().
Folio deactivation via lru_deactivate_fn().
```

<!-- page: 1123 -->

```text
Folio lazy free via lru_lazyfree_fn().
Folio activation via folio_activate_drain() and folio_activate_fn().
```

mlock() 页簇在 mlock_page_drain_local() 和 mlock_page_drain_remote() 中单独排空，这两个函数执行类似的角色，只是在本地情况下显式获取 mlock_pvec 本地锁，而在远程情况下显式检查 CPU 是否离线，从而无需加锁：

```text
213  void mlock_page_drain_local(void)
214  {
215          struct pagevec *pvec;
216
217          local_lock(&mlock_pvec.lock);
218          pvec = this_cpu_ptr(&mlock_pvec.vec);
219          if (pagevec_count(pvec))
220                  mlock_pagevec(pvec);
221          local_unlock(&mlock_pvec.lock);
222  }
Listing 11-108: mm/mlock.c: mlock_page_drain_local()
224  void mlock_page_drain_remote(int cpu)
225  {
226          struct pagevec *pvec;
227
228          WARN_ON_ONCE(cpu_online(cpu));
229          pvec = &per_cpu(mlock_pvec.vec, cpu);
230          if (pagevec_count(pvec))
231                  mlock_pagevec(pvec);
232  }
Listing 11-109: mm/mlock.c: mlock_page_drain_remote()
```

这两个函数都如 11.7.11 节所述调用 mlock_pagevec()。核心页簇和 mlock 批次的排空函数都从多个调用点被调用：

```text
727  void lru_add_drain(void)
728  {
729          local_lock(&cpu_fbatches.lock);
730          lru_add_drain_cpu(smp_processor_id());
731          local_unlock(&cpu_fbatches.lock);
732          mlock_page_drain_local();
733  }
Listing 11-110: mm/swap.c: lru_add_drain()
```

这是关键的排空函数。它在调用 lru_add_drain_cpu() 之前应用本地锁，然后调用 mlock_page_drain_local() 来处理 mlock 页簇。

<!-- page: 1124 -->

函数 lru_add_and_bh_lrus_drain() 做同样的事情，只是它还通过 invalidate_bh_lrus_cpu() 调用缓冲区头（buffer head）LRU 列表的失效操作。这超出了本节的范围：

```text
735  /*
736   * It's called from per-cpu workqueue context in SMP case so
737   * lru_add_drain_cpu and invalidate_bh_lrus_cpu should run on
738   * the same cpu. It shouldn't be a problem in !SMP case since
739   * the core is only one and the locks will disable preemption.
740   */
741  static void lru_add_and_bh_lrus_drain(void)
742  {
743          local_lock(&cpu_fbatches.lock);
744          lru_add_drain_cpu(smp_processor_id());
745          local_unlock(&cpu_fbatches.lock);
746          invalidate_bh_lrus_cpu();
747          mlock_page_drain_local();
748  }
Listing 11-111: mm/swap.c: lru_add_and_bh_lrus_drain()
```

该函数由 lru_add_drain_per_cpu() 调用，而后者又由 __lru_add_drain_all() 调用（有关此函数的更多细节，请参见下文）。

### 最后，还有 lru_add_drain_cpu_zone()，它由 compact_zone() 中的内存规整（compaction）调用（有关此操作的更多细节，请参阅内存规整章节）：

```text
750  void lru_add_drain_cpu_zone(struct zone *zone)
751  {
752          local_lock(&cpu_fbatches.lock);
753          lru_add_drain_cpu(smp_processor_id());
754          drain_local_pages(zone);
755          local_unlock(&cpu_fbatches.lock);
756          mlock_page_drain_local();
757  }
Listing 11-112: mm/swap.c: lru_add_drain_cpu_zone()
```

### 这里的关键区别在于调用了 drain_local_pages()，它将所有每 CPU 页（Per-CPU-Pages, PCPs）排空到空闲列表（free lists）中。

到目前为止，我们已经涵盖了特定 CPU 上页簇的排空，但尚未涵盖所有 CPU 的排空。这是由 lru_add_drain_all() 处理的，它进而调用 __lru_add_drain_all()。

### 检查此函数，为了清晰起见，剥离掉复杂的同步机制：

```text
783  /*
784   * Doesn't need any cpu hotplug locking because we do rely on per-cpu
785   * kworkers being shut down before our page_alloc_cpu_dead callback is
786   * executed on the offlined cpu.
787   * Calling this function with cpu hotplug locks held can actually lead
```

<!-- page: 1125 -->

```text
788   * to obscure indirect dependencies via WQ context.
789   */
790  static inline void __lru_add_drain_all(bool force_all_cpus)
791  {
...
863          cpumask_clear(&has_work);
864          for_each_online_cpu(cpu) {
865                  struct work_struct *work = &per_cpu(lru_add_drain_work, cpu);
866
867                  if (cpu_needs_drain(cpu)) {
868                          INIT_WORK(work, lru_add_drain_per_cpu);
869                          queue_work_on(cpu, mm_percpu_wq, work);
870                          __cpumask_set_cpu(cpu, &has_work);
871                    }
872           }
873
874          for_each_cpu(cpu, &has_work)
875                  flush_work(&per_cpu(lru_add_drain_work, cpu));
...
879  }
Listing 11-113: mm/swap.c: __lru_add_drain_all()
```

这使用 lru_add_drain_work 工作队列（work queue）异步执行工作*。这些工作项进而调用 lru_add_drain_per_cpu()，后者简单地依次调用上文描述的 lru_add_and_bh_lrus_drain()。

### 此函数通过 cpu_needs_drain() 确定是否执行排空：

```text
768  static bool cpu_needs_drain(unsigned int cpu)
769  {
770          struct cpu_fbatches *fbatches = &per_cpu(cpu_fbatches, cpu);
771
772          /* Check these in order of likelihood that they're not zero */
773          return folio_batch_count(&fbatches->lru_add) ||
774                  data_race(folio_batch_count(&per_cpu(lru_rotate.fbatch, cpu)))
||
775                  folio_batch_count(&fbatches->lru_deactivate_file) ||
776                  folio_batch_count(&fbatches->lru_deactivate) ||
777                  folio_batch_count(&fbatches->lru_lazyfree) ||
778                  folio_batch_count(&fbatches->activate) ||
779                  need_mlock_page_drain(cpu) ||
780                  has_bh_in_lru(cpu, NULL);
781  }
Listing 11-114: mm/swap.c: cpu_needs_drain()
```

### * 工作队列超出了本书的范围，但它们是内核中高度文档化的部分。

<!-- page: 1126 -->

这检查是否有任何批次（batch）中有可用的页簇需要刷新，同时也通过 need_mlock_page_drain() 检查 mlock 页簇的等效情况，并通过 has_bh_in_lru() 检查缓冲区头（buffer head）的等效情况。

__lru_add_drain_all() 从多个不同的地方被调用，通常是通过 lru_add_drain_all()，但也由 lru_cache_disable() 直接调用。

此函数用于完全禁用页簇批处理，并原子地递增 lru_disable_count 值。lru_cache_disabled() 函数使用该值来确定页簇批处理是否启用；如果已设置（即禁用），则 folio_batch_add_and_move() 会简单地立即调用 folio_batch_move_lru()，即有效地作为直通（pass-through）处理。

lru_cache_disable() 与 lru_cache_enable() 配对使用，后者简单地原子地递增 lru_disable_count。使用这对函数允许系统地禁用/重新启用页簇批处理。检查 lru_cache_disable()：

```text
894  /*
895   * lru_cache_disable() needs to be called before we start compiling
896   * a list of pages to be migrated using isolate_lru_page().
897   * It drains pages on LRU cache and then disable on all cpus until
898   * lru_cache_enable is called.
899   *
900   * Must be paired with a call to lru_cache_enable().
901   */
902  void lru_cache_disable(void)
903  {
904          atomic_inc(&lru_disable_count);
905           /*
906           * Readers of lru_disable_count are protected by either disabling
907           * preemption or rcu_read_lock:
908            *
909           * preempt_disable, local_irq_disable  [bh_lru_lock()]
910           * rcu_read_lock                       [rt_spin_lock CONFIG_PREEMPT_RT
]
911           * preempt_disable                     [local_lock !CONFIG_PREEMPT_RT]
912            *
913           * Since v5.1 kernel, synchronize_rcu() is guaranteed to wait on
914           * preempt_disable() regions of code. So any CPU which sees
915           * lru_disable_count = 0 will have exited the critical
916           * section when synchronize_rcu() returns.
917            */
918          synchronize_rcu_expedited();
919  #ifdef CONFIG_SMP
920          __lru_add_drain_all(true);
921  #else
922          lru_add_and_bh_lrus_drain();
923  #endif
924  }
Listing 11-115: mm/swap.c: lru_cache_disable()
```

<!-- page: 1127 -->

将同步工作放在一边，我们可以看到这里的关键操作是递增 lru_disable_count 并调用 __lru_add_drain_all()。

LRU 缓存在内存热插拔（在 offline_pages() 中）、页簇迁移（在 do_migrate_pages()、do_pages_move() 和 __alloc_contig_migrate_range() 中）以及通过 mbind() 应用内存策略（在 do_mbind() 中）时被禁用。
