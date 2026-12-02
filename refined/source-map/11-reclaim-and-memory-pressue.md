# 第十一章《内存回收与内存压力》原文对应表

PDF 物理页 954–1127；译文 `../11-reclaim-and-memory-pressue.md`。PDF 为源文，`work/pages/` 仅作提取辅助。跨页续接用 `a/b` 后缀。

## PDF 物理页 954

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0954-01 | `11` | 与 `P0954-02` 合并为章节标题 |
| P0954-02 | `RECLAIM AND MEMORY PRESSURE` | 与 `P0954-01` 合并为章节标题；辅助提取断词，按 PDF 核对 |
| P0954-03 | `Memory pressure arises when more memory is requested` | 同号 `src` |
| P0954-04 | `There are two forms of reclaim` | 同号 `src`；原书 `z one` 疑为 `zone`，译为“内存区”并保留疑点 |
| P0954-05a | `See Section 2.4 in Chapter 2` | 同号 `src`；跨页段落，译文于本页合并，下一页 `b` 标记续接 |

## PDF 物理页 955

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0955-01b | `tained as distinct entities` | 续 `P0954-05a`，译文合并于上页 |
| P0955-02 | `The relationship between memory usage` | 同号 `src` |
| P0955-03 | 图 11-1 原页图示及内部标签 | 同号 `src`；`page-0955-vector-snapshot.png` 保留原图 |
| P0955-04 | `Figure 11-1: Zone Watermarks` | 同号 `src` |
| P0955-05 | `We examine indirect and direct reclaim separately` | 同号 `src` |
| P0955-06 | `As we can see in Figure 2-13` | 同号 `src` |
| P0955-07 | `__alloc_pages() attempts to allocate memory` | 同号 `src` |
| P0955-08 | `We examine the allocation “slow path”` | 同号 `src` |
| P0955-09 | `After this, we examine the LRU mechanism` | 同号 `src` |
| P0955-10 | `We then examine how the actual reclaim mechanism` | 同号 `src` |
| P0955-11 | `Finally, we examine folio batches` | 同号 `src` |

## PDF 物理页 956

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0956-01 | `11.1 Physical Allocation Slow Path` | 同号 `src` |
| P0956-02 | `When allocating via the “fast path”` | 同号 `src` |
| P0956-03 | `However if all nodes and zones` | 同号 `src` |
| P0956-04 | `We examine the core of the logic` | 同号 `src` |
| P0956-05a | 图 11-2 上半部分 | 同号 `src`；原页快照 |

## PDF 物理页 957

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0957-01b | 图 11-2 下半部分 | 同号 `src`；原页快照 |
| P0957-02 | `Figure 11-2: __alloc_pages_slowpath() Core Logic` | 同号 `src` |

## PDF 物理页 958

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0958-01 | `We will examine the code in detail` | 同号 `src` |
| P0958-02 | 图 11-3、图 11-4 原页流程图 | 同号 `src`；`page-0958-vector-snapshot.png` 保留原图及内部文字 |
| P0958-03 | `Figure 11-3: __alloc_pages_slowpath() Retry/OOM Logic` | 同号 `src` |
| P0958-04 | `The logic invoked when no page can be found` | 同号 `src`；辅助提取误作标题 |
| P0958-05 | `Figure 11-4: __alloc_pages_slowpath() No Page Logic` | 同号 `src` |

## PDF 物理页 959

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0959-01 | `If we reach the slow path allocator function` | 同号 `src` |
| P0959-02 | `We examine __alloc_pages_slowpath() starting` | 同号 `src` |
| P0959-03 | Listing 11-1, lines 5014–5037 | 同号 `src`；原书代码，长注释物理折行已合并 |
| P0959-04 | `Listing 11-1` | 同号 `src` |
| P0959-05 | `We record whether we are able` | 同号 `src` |
| P0959-06 | `We also note whether we have exceeded` | 同号 `src` |
| P0959-07 | `We perform a sanity check` | 同号 `src` |

## PDF 物理页 960

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0960-01 | `In this instance the issue is warned about` | 同号 `src` |
| P0960-02 | `After we perform this initial logic` | 同号 `src` |
| P0960-03 | Listing 11-2, lines 5039–5086 | 同号 `src`；原书代码 |
| P0960-04 | `Listing 11-2` | 同号 `src` |
| P0960-05 | `We start by determining the correct allocation flags` | 同号 `src` |

## PDF 物理页 961

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0961-01 | Listing 11-3, lines 415–455 | 同号 `src`；原书代码，长注释物理折行已合并 |
| P0961-02 | `Listing 11-3` | 同号 `src` |
| P0961-03 | `This sets the ALLOC_WMARK_MIN flag` | 同号 `src` |
| P0961-04 | `We determine whether to allow access` | 同号 `src` |
| P0961-05 | `Secondly, and more importantly` | 同号 `src` |
| P0961-06 | `If the allocation is atomic` | 同号 `src` |
| P0961-07a | `Finally, if the current thread` | 同号 `src`；跨页段落，下页续 |

## PDF 物理页 962

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0962-01b | `in_task() (i.e. not servicing` | 同号 `src`；续上页实时任务段落 |
| P0962-02 | `Returning to the __alloc_pages_slowpath() code` | 同号 `src`；原书清单 11-4 引用及未闭合括号照录疑点 |
| P0962-03 | `Importantly, next we check` | 同号 `src` |
| P0962-04 | `With these flags adjusted` | 同号 `src` |
| P0962-05 | `If not, then memory pressure is significant` | 同号 `src` |
| P0962-06a | 清单 11-4 前半，行 5039–5146 | 同号 `src`；原书代码 |

## PDF 物理页 963

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0963-01b | 清单 11-4 后半，行 5148–5186 | 同号 `src`；原书代码，续上页 |
| P0963-02 | `Listing 11-4` | 同号 `src` |
| P0963-03a | `While compaction is out of scope` | 同号 `src`；跨页段落 |

## PDF 物理页 964

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0964-01b | `able (this may be the last opportunity` | 同号 `src`；续上页段落 |
| P0964-02 | `In these circumstances we invoke` | 同号 `src` |
| P0964-03 | `NOTE Compaction is the process` | 同号 `src`；提示框 |
| P0964-04 | `Next, if ALLOC_KSWAPD is specified` | 同号 `src` |
| P0964-05 | `We then perform some housekeeping` | 同号 `src` |
| P0964-06 | `Note that we set alloc_flags` | 同号 `src` |
| P0964-07 | Listing 11-5, lines 4872–4892 | 同号 `src`；原书代码 |
| P0964-08 | `Listing 11-5` | 同号 `src` |
| P0964-09a | `This determines the circumstances` | 同号 `src`；跨页段落 |

## PDF 物理页 965

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0965-01b | `implies that watermarks can be ignored` | 同号 `src`；续上页段落 |
| P0965-02 | `NOTE Thread-specific allocation flags` | 同号 `src`；提示框 |
| P0965-03 | `In non-interrupt context` | 同号 `src` |
| P0965-04 | `If __GFP_NOMEMALLOC is set` | 同号 `src` |
| P0965-05 | `Returning to Listing 11-4` | 同号 `src` |
| P0965-06 | `After this we regardless attempt` | 同号 `src`；原书语法疏漏照意翻译 |
| P0965-07 | `This is important, because` | 同号 `src` |
| P0965-08 | `Finally we perform the actual direct reclaim` | 同号 `src` |
| P0965-09 | `If it does not` | 同号 `src` |
| P0965-10 | `Once direct reclaim attempts have been exhausted` | 同号 `src` |
| P0965-11a | 清单 11-6 前半，行 5188–5197 | 同号 `src`；代码续于下页 |

## PDF 物理页 966

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0966-01b | 清单 11-6 后半，行 5198–5213 | 同号 `src`；续上页代码 |
| P0966-02 | `Listing 11-6` | 同号 `src` |
| P0966-03 | `The purpose of this logic` | 同号 `src` |
| P0966-04 | `Costly allocations are` | 同号 `src` |
| P0966-05 | `Finally we defer the decision` | 同号 `src` |
| P0966-06 | `This determines whether forward progress` | 同号 `src` |
| P0966-07 | `Before we examine should_reclaim_retry()` | 同号 `src` |
| P0966-08 | `Compaction is out of scope` | 同号 `src` |
| P0966-09 | `We have therefore only should_reclaim_retry()` | 同号 `src` |
| P0966-10a | 清单 11-7 开头，行 4899–4901 | 同号 `src`；跨页代码 |

## PDF 物理页 967

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0967-01b | 清单 11-7 中段，行 4902–4948 | 同号 `src`；跨页代码，续上页 |

## PDF 物理页 968

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0968-01c | 清单 11-7 后段，行 4949–4979 | 同号 `src`；跨页代码，续上页 |
| P0968-02 | `Listing 11-7` | 同号 `src` |
| P0968-03 | `This function is passed a pointer` | 同号 `src` |
| P0968-04 | `We start by resetting this counter` | 同号 `src` |
| P0968-05 | `We then check to see if this count` | 同号 `src` |
| P0968-06 | `This reserve is intended for atomic allocations` | 同号 `src` |
| P0968-07 | `Next we manually iterate through each zone` | 同号 `src` |
| P0968-08 | `If absolutely no reclaim is possible` | 同号 `src` |
| P0968-09 | `This allows for a sensible mechanism` | 同号 `src` |

## PDF 物理页 969

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0969-01 | `Finally, if retry is not feasible` | 同号 `src` |
| P0969-02 | Listing 11-8, lines 5224–5239 | 同号 `src`；原书代码 |
| P0969-03 | `Listing 11-8` | 同号 `src` |
| P0969-04 | `We perform the actual allocation` | 同号 `src` |
| P0969-05 | `Otherwise, if the OOM killer made some progress` | 同号 `src` |
| P0969-06 | `If we did not` | 同号 `src` |
| P0969-07a | 清单 11-9 前半，行 5039–5049 | 同号 `src`；跨页代码 |

## PDF 物理页 970

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0970-01b | 清单 11-9 后半，行 5050–5093 | 同号 `src`；续上页代码 |
| P0970-02 | `Listing 11-9` | 同号 `src` |
| P0970-03 | `All of the checks are performed` | 同号 `src` |
| P0970-04 | `Otherwise, we check for the edge case` | 同号 `src` |
| P0970-05 | `After this we invoke` | 同号 `src` |
| P0970-06 | `If this succeeds we return` | 同号 `src`；辅助提取误作标题 |

## PDF 物理页 971

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0971-01 | `11.2 LRU Vectors` | 同号 `src` |
| P0971-02 | `In order to most efficiently make use` | 同号 `src` |
| P0971-03 | `While the kernel is aggressive` | 同号 `src` |
| P0971-04 | `The kernel aspires to implement` | 同号 `src` |
| P0971-05 | 图 11-5 原页图示 | 同号 `src`；原页快照 |
| P0971-06 | `Figure 11-5: Idealised LRU` | 同号 `src` |
| P0971-07 | `I say aspire to this` | 同号 `src` |
| P0971-08a | `Rather than moving folios around` | 同号 `src`；跨页段落 |

## PDF 物理页 972

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0972-01b | `_PAGE_ACCESSED page table flag` | 同号 `src`；续上页 |
| P0972-02 | `This is x86-64 specific` | 同号 `src` |
| P0972-03 | `This flag is ‘sticky’` | 同号 `src` |
| P0972-04 | `If we maintain a single LRU list` | 同号 `src` |
| P0972-05 | `The solution is simple` | 同号 `src` |
| P0972-06 | `In addition, we can choose` | 同号 `src` |
| P0972-07 | `‘Eviction’ has an entirely different meaning` | 同号 `src` |
| P0972-08 | `It is therefore sensible` | 同号 `src` |
| P0972-09 | `Finally, pages which cannot be evicted` | 同号 `src`；原书称五条 LRU，却又称不可逐出页不实际入任何链表，照录 |
| P0972-10 | `We explore the actual underlying mechanism` | 同号 `src` |

## PDF 物理页 973

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0973-01 | 图 11-6 原页图示 | 同号 `src`；原页快照 |
| P0973-02 | `Figure 11-6: LRU lists` | 同号 `src` |
| P0973-03 | `This requires some additional explanation` | 同号 `src` |
| P0973-04 | `Let’s examine a simplified version` | 同号 `src` |
| P0973-05a | 清单 11-10 前半，行 1433–1436 | 同号 `src`；跨页代码 |

## PDF 物理页 974

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0974-01b | 清单 11-10 后半，行 1437–1488 | 同号 `src`；续上页代码 |
| P0974-02 | `Listing 11-10` | 同号 `src` |
| P0974-03 | `Note – We elide` | 同号 `src`；提示 |
| P0974-04 | `This lays out the details` | 同号 `src` |
| P0974-05 | `The logic is as follows` | 同号 `src` |
| P0974-06 | `Determine how many PTEs` | 同号 `src`；列表项 1 |

## PDF 物理页 975

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0975-01 | `Check and clear` | 同号 `src`；列表项 2 |
| P0975-02 | `If no PTEs mapping this folio` | 同号 `src`；列表项 3 |
| P0975-03 | `Otherwise, we set` | 同号 `src`；列表项 4 |
| P0975-04 | `If it had the referenced flag` | 同号 `src`；列表项 5 |
| P0975-05 | `Otherwise, we keep the folio` | 同号 `src`；列表项 6 |
| P0975-06 | `For the active LRU` | 同号 `src` |
| P0975-07 | `When an event occurs` | 同号 `src` |
| P0975-08 | 图 11-7 原页图示 | 同号 `src`；原页快照 |
| P0975-09 | `Figure 11-7: Folio active/referenced states` | 同号 `src` |
| P0975-10 | `Note that solid lines` | 同号 `src` |
| P0975-11 | `Examining folio_mark_accessed()` | 同号 `src`；辅助提取误置代码围栏 |
| P0975-12a | `folio_mark_accessed()` 清单前半，行 431–436 | 同号 `src`；跨页代码 |

## PDF 物理页 976

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0976-01b | `folio_mark_accessed()` 清单后半，行 437–467 | 同号 `src`；续上页代码，原书注释称 `LRU_UNEVICTABLE` 链表但未维护，照录 |
| P0976-02 | `Listing 11-11` | 同号 `src` |
| P0976-03 | `This follows the logic described above` | 同号 `src` |
| P0976-04 | `Finally, working set activation` | 同号 `src` |
| P0976-05 | `11.2.1 struct lruvec` | 同号 `src` |
| P0976-06a | `The data structure which encapsulates` | 同号 `src`；跨页段落 |

## PDF 物理页 977

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0977-01b | `specific lruvec` | 同号 `src`；续上页段落 |
| P0977-02 | `Examining the data structure` | 同号 `src`；辅助提取误作标题 |
| P0977-03 | Listing 11-12, lines 317–337 | 同号 `src`；原书代码 |
| P0977-04 | `Listing 11-12` | 同号 `src` |
| P0977-05 | `Examining each field individually` | 同号 `src`；辅助提取误作标题 |
| P0977-06 | `lists[]` 字段说明 | 同号 `src` |
| P0977-07 | `LRU_INACTIVE_ANON` | 同号 `src`；枚举项 |
| P0977-08 | `LRU_ACTIVE_ANON` | 同号 `src`；枚举项 |
| P0977-09 | `LRU_INACTIVE_FILE` | 同号 `src`；枚举项 |
| P0977-10 | `LRU_ACTIVE_FILE` | 同号 `src`；枚举项 |
| P0977-11a | `LRU_UNEVICTABLE` | 同号 `src`；跨页列表项，原书下页说明无实际链表 |

## PDF 物理页 978

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0978-01b | `is no actual list associated` | 同号 `src`；续上页枚举项 |
| P0978-02 | `lru_lock` | 同号 `src`；原书写作 `struct lru_vec`，照录疑点 |
| P0978-03 | `anon_cost` | 同号 `src` |
| P0978-04 | `file_cost` | 同号 `src` |
| P0978-05 | `nonresident_age` | 同号 `src` |
| P0978-06 | `refaults[]` | 同号 `src` |
| P0978-07 | `flags` | 同号 `src` |
| P0978-08 | `pgdat` | 同号 `src` |
| P0978-09 | `11.2.2 lruvec Operations` | 同号 `src` |
| P0978-10 | `We now have a picture` | 同号 `src` |
| P0978-11 | `Folios are ultimately added` | 同号 `src` |
| P0978-12 | Listing 11-13, lines 97–106 | 同号 `src`；原书代码 |
| P0978-13 | `Listing 11-13` | 同号 `src` |
| P0978-14a | Listing 11-14, lines 114–122 | 同号 `src`；跨页代码 |

## PDF 物理页 979

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0979-01b | Listing 11-14, line 123 | 同号 `src`；续上页代码 |
| P0979-02 | `Listing 11-14` | 同号 `src` |
| P0979-03 | Listing 11-15, lines 131–140 | 同号 `src`；原书代码 |
| P0979-04 | `Listing 11-15` | 同号 `src` |
| P0979-05 | `Each of these use folio_lru_list()` | 同号 `src` |
| P0979-06 | Listing 11-16, lines 74–95 | 同号 `src`；原书代码，文字层长行物理折行已合并 |
| P0979-07 | `Listing 11-16` | 同号 `src` |
| P0979-08 | `Everything is predicated on struct folio flags` | 同号 `src`；辅助提取误作标题 |

## PDF 物理页 980

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0980-01 | `folio_test_active()` | 同号 `src`；列表项 |
| P0980-02 | `folio_test_unevictable()` | 同号 `src`；列表项 |
| P0980-03 | `folio_is_file_lru()` | 同号 `src`；列表项 |
| P0980-04 | `Note that the enum lru_list type` | 同号 `src` |
| P0980-05 | `When folios are moved between lists` | 同号 `src` |
| P0980-06 | `What invokes these functions?` | 同号 `src` |
| P0980-07 | `Meanwhile, let’s examine` | 同号 `src` |

## PDF 物理页 981

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0981-01 | 图 11-8 原页函数关系图 | 同号 `src`；原页快照 |
| P0981-02 | `Figure 11-8: Non-batched LRU functions` | 同号 `src` |
| P0981-03 | `Note that lruvec_add_folio_tail()` | 同号 `src` |
| P0981-04 | `There are two legacy non-folio functions` | 同号 `src` |
| P0981-05 | `Examining each of the different groups` | 同号 `src` |
| P0981-06 | `compaction functions` | 同号 `src`；列表项 |
| P0981-07 | `reclaim functions` | 同号 `src`；列表项，原书称 `lruvec` 被 held，照录为“持有” |
| P0981-08a | `folio free functions` | 同号 `src`；跨页列表项 |

## PDF 物理页 982

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0982-01b | `is achieved via either release_pages()` | 同号 `src`；续上页列表项 |
| P0982-02 | `isolation functions` | 同号 `src`；列表项 |
| P0982-03 | `Note that the majority of operations` | 同号 `src` |
| P0982-04 | `The majority of operations where folios are added` | 同号 `src` |
| P0982-05 | `11.3 Direct Reclaim` | 同号 `src` |
| P0982-06 | `Direct reclaim arises when` | 同号 `src` |
| P0982-07 | `As __alloc_pages_slowpath() loops` | 同号 `src` |
| P0982-08 | `We examine the direct reclaim call stack` | 同号 `src` |
| P0982-09 | 图 11-9 原页调用图 | 同号 `src`；原页快照 |
| P0982-10 | `Figure 11-9` | 同号 `src` |

## PDF 物理页 983

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0983-01 | `As shown in Figure 11-9` | 同号 `src` |
| P0983-02 | `We examine __alloc_pages_direct_reclaim()` | 同号 `src`；辅助提取误作标题 |
| P0983-03 | Listing 11-17, lines 4761–4794 | 同号 `src`；原书代码 |
| P0983-04 | `Listing 11-17` | 同号 `src` |
| P0983-05 | `We start __alloc_pages_direct_reclaim()` | 同号 `src` |
| P0983-06 | `Otherwise, we try to complete` | 同号 `src` |

## PDF 物理页 984

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0984-01 | `If this fails, we try to unreserve` | 同号 `src` |
| P0984-02 | `If we need to take this action` | 同号 `src` |
| P0984-03 | `At this point we have done all we can` | 同号 `src` |
| P0984-04 | `Having deferred the heavy lifting` | 同号 `src` |
| P0984-05 | Listing 11-18, lines 4735–4759 | 同号 `src`；原书代码 |
| P0984-06 | `Listing 11-18` | 同号 `src`；辅助提取把后续正文误置代码围栏，按 PDF 版面还原 |
| P0984-07 | `The __perform_reclaim() function` | 同号 `src` |
| P0984-08 | `See Section 2.6.7 in Chapter 2` | 同号 `src` |
| P0984-09 | `The PF_MEMALLOC flag avoids recursive reclaim` | 同号 `src` |
| P0984-10 | `It also results in all watermarks` | 同号 `src`；原书句末双句点疑点照意译 |

## PDF 物理页 985

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0985-01 | `We wrap the try_to_free_pages()` | 同号 `src` |
| P0985-02 | Listing 11-19, lines 3801–3842 | 同号 `src`；原书代码 |
| P0985-03 | `Listing 11-19` | 同号 `src` |
| P0985-04 | `We start by establishing` | 同号 `src` |
| P0985-05a | `Here we set the number of pages` | 同号 `src`；跨页段落 |

## PDF 物理页 986

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0986-01b | `disk as much as possible` | 同号 `src`；续笔记本电脑模式段落 |
| P0986-02 | `Therefore, if laptop mode is enabled` | 同号 `src` |
| P0986-03 | `In addition we set the “priority”` | 同号 `src` |
| P0986-04 | `NOTE The priority value specifies` | 同号 `src`；提示框，原书 `to instance` 疑为 `for instance`，照意译 |
| P0986-05 | `We maintain a priority` | 同号 `src` |
| P0986-06 | `We determine if we should throttle` | 同号 `src` |
| P0986-07 | `Otherwise, we assign a pointer` | 同号 `src` |
| P0986-08a | 清单 11-20 前段，行 3567–3584 | 同号 `src`；跨页代码，物理折行合并 |

## PDF 物理页 987

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0987-01b | 清单 11-20 中段，行 3585–3644 | 同号 `src`；续上页代码 |

## PDF 物理页 988

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0988-01c | 清单 11-20 后段，行 3645–3670 | 同号 `src`；续上页代码 |
| P0988-02 | `Listing 11-20` | 同号 `src` |
| P0988-03 | `In do_try_to_free_pages()` | 同号 `src` |
| P0988-04 | `If the number of folios reclaimed` | 同号 `src` |
| P0988-05 | `Otherwise, if the struct scan_control->compaction_ready` | 同号 `src` |
| P0988-06 | `See Listing 11-36` | 同号 `src` |
| P0988-07 | `Compaction is out of scope` | 同号 `src` |
| P0988-08 | `If we loop sufficient times` | 同号 `src` |
| P0988-09 | `After the loop is completed` | 同号 `src` |
| P0988-10 | `Then we check to see if any pages` | 同号 `src` |
| P0988-11 | `Otherwise, we repeat our compaction check` | 同号 `src` |

## PDF 物理页 989

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0989-01 | `After this, we consider one more case` | 同号 `src` |
| P0989-02 | `We examine the key shrink_zones()` | 同号 `src` |
| P0989-03a | 清单 11-21 前段，行 3455–3512 | 同号 `src`；跨页代码 |

## PDF 物理页 990

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0990-01b | 清单 11-21 后段，行 3513–3553 | 同号 `src`；续上页代码；原书末行重复 3553，照录 |
| P0990-02 | `Listing 11-21` | 同号 `src` |
| P0990-03 | `In shrink_zones()` | 同号 `src` |
| P0990-04 | `We actually perform the reclaim per-node` | 同号 `src` |
| P0990-05 | `As the comment alludes to` | 同号 `src` |
| P0990-06 | `We ultimately invoke shrink_node()` | 同号 `src` |
| P0990-07 | `For the first node we encounter` | 同号 `src` |

## PDF 物理页 991

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0991-01 | `11.4 Indirect Reclaim` | 同号 `src` |
| P0991-02 | `Indirect reclaim is reclaim` | 同号 `src` |
| P0991-03 | `These indirect reclaim processes` | 同号 `src` |
| P0991-04 | `We can see the code path` | 同号 `src` |
| P0991-05 | `We will examine how this kernel thread` | 同号 `src` |
| P0991-06 | 图 11-10 原页调用图 | 同号 `src`；原页快照 |
| P0991-07 | `Figure 11-10` | 同号 `src` |
| P0991-08 | `11.4.1 Initialisation` | 同号 `src` |
| P0991-09 | `The kernel threads are initialised` | 同号 `src` |
| P0991-10 | Listing 11-22, lines 4672–4680 | 同号 `src`；原书代码 |
| P0991-11 | `Listing 11-22` | 同号 `src` |

## PDF 物理页 992

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0992-01 | `The kswapd_init() function initialises` | 同号 `src` |
| P0992-02 | Listing 11-23, lines 4642–4656 | 同号 `src`；原书代码 |
| P0992-03 | `Listing 11-23` | 同号 `src` |
| P0992-04 | `The kswapd_run() function causes` | 同号 `src` |
| P0992-05 | `If this fails at boot` | 同号 `src` |
| P0992-06 | `Typically the kswapd process is woken` | 同号 `src` |
| P0992-07a | 清单 11-24 前半，行 4796–4808 | 同号 `src`；跨页代码 |

## PDF 物理页 993

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0993-01b | 清单 11-24 后半，行 4809–4813 | 同号 `src`；续上页代码 |
| P0993-02 | `Listing 11-24` | 同号 `src` |
| P0993-03 | `We iterate through each zone` | 同号 `src` |
| P0993-04a | 清单 11-25 前半，行 4555–4592 | 同号 `src`；跨页代码 |

## PDF 物理页 994

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0994-01b | 清单 11-25 后半，行 4593–4598 | 同号 `src`；续上页代码 |
| P0994-02 | `Listing 11-25` | 同号 `src` |
| P0994-03 | `The wakeup_kswapd() function starts` | 同号 `src` |
| P0994-04 | `It then updates various node statistics` | 同号 `src` |
| P0994-05 | `We store the highest zone` | 同号 `src`；原书写 `struct pglist_data->order`，清单为 `kswapd_order`，照录疑点 |
| P0994-06 | `We then check to see` | 同号 `src` |
| P0994-07 | `Wait queues are a means` | 同号 `src` |
| P0994-08 | `We then consider an edge case` | 同号 `src` |
| P0994-09 | `In addition we consider` | 同号 `src` |
| P0994-10 | `In this case` | 同号 `src` |
| P0994-11 | `If direct reclaim is not permitted` | 同号 `src` |
| P0994-12 | `Compaction is a process` | 同号 `src` |
| P0994-13 | `Finally, if nothing is preventing` | 同号 `src` |
| P0994-14 | `11.4.2 kswapd Thread` | 同号 `src` |
| P0994-15 | `The kswapd() function` | 同号 `src` |

## PDF 物理页 995

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0995-01 | `We examine the indirect reclaim kernel thread` | 同号 `src` |
| P0995-02a | 清单 11-26 前半，行 4456–4501 | 同号 `src`；跨页代码 |

## PDF 物理页 996

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0996-01b | 清单 11-26 后半，行 4502–4546 | 同号 `src`；续上页代码 |
| P0996-02 | `Listing 11-26` | 同号 `src` |
| P0996-03 | `We start by setting various initial local variables` | 同号 `src` |
| P0996-04 | `We then apply some task-specific` | 同号 `src` |

## PDF 物理页 997

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0997-01 | `We then reset various node fields` | 同号 `src` |
| P0997-02 | `We then enter the main loop` | 同号 `src` |
| P0997-03 | Listing 11-27, lines 4357–4370 | 同号 `src`；原书代码，物理折行合并 |
| P0997-04 | `Listing 11-27` | 同号 `src` |
| P0997-05 | `The key thing to note` | 同号 `src` |
| P0997-06 | `We then invoke kswapd_try_to_sleep()` | 同号 `src` |
| P0997-07 | `We read these fields` | 同号 `src` |
| P0997-08 | `As per the comment` | 同号 `src` |

## PDF 物理页 998

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0998-01 | `Finally, if the loop does terminate` | 同号 `src` |
| P0998-02 | `11.4.3 kswapd Sleeping` | 同号 `src` |
| P0998-03 | `A key part of the indirect reclaim operation` | 同号 `src` |
| P0998-04a | 清单 11-28 前段，行 4372–4408 | 同号 `src`；跨页代码 |

## PDF 物理页 999

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0999-01b | 清单 11-28 后段，行 4409–4423 | 同号 `src`；续上页代码 |
| P0999-02 | `Listing 11-28` | 同号 `src` |
| P0999-03 | `We start kswapd_try_to_sleep()` | 同号 `src` |
| P0999-04 | `Discussion of wait queues` | 同号 `src` |
| P0999-05 | `We then check if the task is being frozen` | 同号 `src` |
| P0999-06 | `We then add the wait wait queue entry` | 同号 `src` |
| P0999-07 | `We determine whether we need to sleep` | 同号 `src` |
| P0999-08 | `If we do need to sleep` | 同号 `src` |
| P0999-09 | `If we do need to sleep then firstly` | 同号 `src`；原书称 `reset_isolation_suitable()` 会释放内存，与清单注释的“重置缓存”有出入，照录待复核 |
| P0999-10 | `We sleep via schedule_timeout()` | 同号 `src` |
| P0999-11 | `Using this function means` | 同号 `src` |
| P0999-12a | `If so, then this might indicate` | 同号 `src`；所指“到达超时”或“提前唤醒”有歧义，代码为 `remaining` 非零时执行后续重设，忠实译出并记疑 |

## PDF 物理页 1000

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1000-01b | `maturely reduce the order` | 同号 `src`；续上页段落 |
| P1000-02 | `After we have performed this initial attempt` | 同号 `src` |
| P1000-03 | `We then consider a longer sleep` | 同号 `src`；辅助提取误作标题 |
| P1000-04 | Listing 11-29, lines 4425–4454 | 同号 `src`；原书代码，物理折行合并 |
| P1000-05 | `Listing 11-29` | 同号 `src` |
| P1000-06 | `We examine the portion` | 同号 `src`；辅助提取误作标题 |

## PDF 物理页 1001

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1001-01 | `We only perform a longer sleep` | 同号 `src` |
| P1001-02 | `Note that, as per the comment` | 同号 `src` |
| P1001-03 | `This is because, for scaling purposes` | 同号 `src` |
| P1001-04 | `The details of this` | 同号 `src` |
| P1001-05 | `The schedule() function causes` | 同号 `src` |
| P1001-06 | `This therefore indicates` | 同号 `src` |
| P1001-07 | `Once woken` | 同号 `src` |
| P1001-08 | `At this point` | 同号 `src` |
| P1001-09 | `We now examine` | 同号 `src` |
| P1001-10a | 清单 11-30 前段，行 4021–4043 | 同号 `src`；跨页代码，物理折行合并 |

## PDF 物理页 1002

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1002-01b | 清单 11-30 后段，行 4044–4056 | 同号 `src`；续上页代码 |
| P1002-02 | `Listing 11-30` | 同号 `src` |
| P1002-03 | `The prepare_kswapd_sleep() function` | 同号 `src` |
| P1002-04 | `It starts by ensuring` | 同号 `src` |
| P1002-05 | `Even if we don’t currently sleep` | 同号 `src` |
| P1002-06 | `See Section 11.6.2` | 同号 `src` |
| P1002-07 | `If so, then kswapd can do nothing` | 同号 `src` |
| P1002-08 | `Otherwise, we determine whether` | 同号 `src` |
| P1002-09 | `If the node is not balanced` | 同号 `src` |
| P1002-10 | `11.4.4 Node Balancing` | 同号 `src` |
| P1002-11 | `The ultimate purpose` | 同号 `src` |
| P1002-12a | `A node being balanced simply means` | 同号 `src`；跨页段落，译文合并于本页 |

## PDF 物理页 1003

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1003-01b | `the low memory reserve` | 续 `P1002-12a`，译文合并于上页；辅助提取误作标题 |
| P1003-02 | `This is checked in pgdat_balanced()` | 同号 `src`；辅助提取误作标题 |
| P1003-03 | Listing 11-31, lines 3972–4009 | 同号 `src`；原书代码 |
| P1003-04 | `Listing 11-31` | 同号 `src` |
| P1003-05 | `The pgdat_balanced() function iterates` | 同号 `src` |

## PDF 物理页 1004

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1004-01 | `We skip any that don’t manage` | 同号 `src` |
| P1004-02 | `This is checked against the zone` | 同号 `src` |
| P1004-03 | `If no zone could be checked` | 同号 `src` |
| P1004-04 | `Now we have examined` | 同号 `src` |
| P1004-05a | 清单 11-32 前段，行 4133–4168 | 同号 `src`；跨页代码 |

## PDF 物理页 1005

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1005-01b | 清单 11-32 后段，行 4169–4182 | 同号 `src`；续上页代码 |
| P1005-02 | `Listing 11-32` | 同号 `src` |
| P1005-03 | `We start balance_pgdat()` | 同号 `src` |
| P1005-04 | `The struct reclaim_state field` | 同号 `src` |
| P1005-05 | `Objects that are allocated by the slab` | 同号 `src` |
| P1005-06 | `Next, we register` | 同号 `src` |
| P1005-07 | `We then measure zones` | 同号 `src` |
| P1005-08 | `Zone boosting is performed` | 同号 `src` |
| P1005-09 | `We discuss migrate types` | 同号 `src` |
| P1005-10 | `However, under circumstances` | 同号 `src` |
| P1005-11a | `This is performed in steal_suitable_fallback()` | 同号 `src`；跨页段落 |

## PDF 物理页 1006

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1006-01b | `by a set number of pages` | 同号 `src`；续上页段落，辅助提取误作标题 |
| P1006-02 | `When we do so` | 同号 `src` |
| P1006-03 | `We do so in order` | 同号 `src` |
| P1006-04 | `If the node is balanced` | 同号 `src` |
| P1006-05 | `If the node is not balanced` | 同号 `src`；辅助提取误作标题 |
| P1006-06 | `With this state established` | 同号 `src`；辅助提取误作标题 |
| P1006-07a | 清单 11-33 前段，行 4184–4236 | 同号 `src`；跨页代码 |

## PDF 物理页 1007

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1007-01b | 清单 11-33 中段，行 4237–4289 | 同号 `src`；续上页代码 |

## PDF 物理页 1008

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1008-01c | 清单 11-33 后段，行 4293–4313 | 同号 `src`；续上页代码 |
| P1008-02 | `Listing 11-33` | 同号 `src` |
| P1008-03 | `We start by marking all zones` | 同号 `src` |
| P1008-04 | `This records for each zone` | 同号 `src` |
| P1008-05 | `We set the struct scan_control->priority` | 同号 `src` |
| P1008-06 | `We then enter the core reclaim loop` | 同号 `src`；原书称 `raise_priority` 被清除时提高优先级，与清单条件 `raise_priority || !nr_reclaimed` 不一致，照录待复核 |
| P1008-07 | `We start by assessing` | 同号 `src` |
| P1008-08 | `As mentioned in the discussion beneath` | 同号 `src`；原书称节点已平衡时清零 `nr_boost_reclaim` 并重启，与代码 `!balanced` 条件相反，照录待复核 |
| P1008-09 | `On the other hand` | 同号 `src` |

## PDF 物理页 1009

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1009-01 | `The remainder of the logic` | 同号 `src` |
| P1009-02 | `In the case of us being in zone boost` | 同号 `src` |
| P1009-03 | `We determine whether we ought to permit` | 同号 `src` |
| P1009-04 | `In a similar vein` | 同号 `src` |
| P1009-05 | `We then rotate up to SWAP_CLUSTER_MAX` | 同号 `src` |
| P1009-06 | `This aging is ultimately performed` | 同号 `src`；原书 `Section ??` 占位符照录 |
| P1009-07 | `NOTE We take extra care` | 同号 `src`；原书 `cachet rim mode` 难以确认，保留英文待复核 |
| P1009-08 | `Next, as in direct reclaim` | 同号 `src` |
| P1009-09 | `With all of this state` | 同号 `src` |
| P1009-10 | `The return value of this function` | 同号 `src` |
| P1009-11 | `Of course allocating processes` | 同号 `src` |
| P1009-12a | `Next, we consider those threads` | 同号 `src`；跨页段落 |

## PDF 物理页 1010

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1010-01b | `struct pglist_data->pfmemalloc_wait` | 同号 `src`；续上页段落 |
| P1010-02 | `If this is so` | 同号 `src` |
| P1010-03 | `At this point` | 同号 `src` |
| P1010-04 | `We then calculate the delta` | 同号 `src` |
| P1010-05 | `In zone boosting mode` | 同号 `src` |
| P1010-06 | `If this reaches zero` | 同号 `src` |
| P1010-07 | `If we are in zone boosting mode` | 同号 `src` |
| P1010-08 | `Next, as mentioned at the start` | 同号 `src` |
| P1010-09 | `Note that we loop while` | 同号 `src` |
| P1010-10 | `After this loop is complete` | 同号 `src` |
| P1010-11a | 清单 11-34 前段，行 4315–4331 | 同号 `src`；跨页代码 |

## PDF 物理页 1011

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1011-01b | 清单 11-34 后半，行 4332–4355 | 同号 `src`；续上页代码 |
| P1011-02 | `Listing 11-34` | 同号 `src` |
| P1011-03 | `After the main reclaim loop` | 同号 `src` |
| P1011-04 | `We start by determining whether` | 同号 `src` |
| P1011-05 | `This helps us catch` | 同号 `src` |
| P1011-06 | `After we check this` | 同号 `src` |
| P1011-07 | `This indicates that indirect reclaim` | 同号 `src` |
| P1011-08 | `This is whether or not` | 同号 `src` |
| P1011-09 | `Equally, we take the time` | 同号 `src` |

## PDF 物理页 1012

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1012-01 | `After considering the boosted case` | 同号 `src` |
| P1012-02 | `After this, we clear` | 同号 `src` |
| P1012-03a | 清单 11-35 前半，行 4058–4094 | 同号 `src`；跨页代码 |

## PDF 物理页 1013

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1013-01b | 清单 11-35 后半，行 4095–4099 | 同号 `src`；续上页代码 |
| P1013-02 | `Listing 11-35` | 同号 `src` |
| P1013-03 | `The kswapd_shrink_node() function starts` | 同号 `src` |
| P1013-04 | `It conservatively opts` | 同号 `src` |
| P1013-05 | `In each instance` | 同号 `src` |
| P1013-06 | `Finally, we perform the actual reclaim` | 同号 `src` |
| P1013-07 | `We therefore estimate` | 同号 `src` |
| P1013-08 | `Finally we return a boolean value` | 同号 `src` |
| P1013-09 | `11.5 The Reclaim Mechanism` | 同号 `src` |
| P1013-10 | 图 11-11 原页调用图 | 同号 `src`；原页快照 |
| P1013-11 | `Figure 11-11` | 同号 `src` |

## PDF 物理页 1014

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1014-01 | `NOTE Some of the functions` | 同号 `src`；提示框 |
| P1014-02 | `While the logic surrounding direct reclaim` | 同号 `src` |
| P1014-03 | `As with much kernel functionality` | 同号 `src` |
| P1014-04 | `We start by shrinking` | 同号 `src` |
| P1014-05 | `Next, we shrink the LRU vectors` | 同号 `src` |
| P1014-06 | `We shrink each individual LRU vector` | 同号 `src` |
| P1014-07 | `We explore shrinking` | 同号 `src` |
| P1014-08 | `We start by examining` | 同号 `src`；原书多余右括号照意译 |
| P1014-09 | `11.5.1 The Scan Control Object` | 同号 `src` |
| P1014-10 | `As mentioned in Sections 11.4 and 11.3` | 同号 `src` |
| P1014-11 | `This data structure has a great many flags` | 同号 `src` |
| P1014-12a | 清单 11-36 前半，行 66–83 | 同号 `src`；跨页代码 |

## PDF 物理页 1015

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1015-01b | 清单 11-36 后半，行 84–162 | 同号 `src`；续上页代码 |
| P1015-02 | `Listing 11-36` | 同号 `src` |
| P1015-03 | `Examining each of the fields` | 同号 `src`；辅助提取误作标题 |
| P1015-04 | `nr_to_reclaim` | 同号 `src`；字段项 |
| P1015-05 | `nodemask` | 同号 `src`；字段项 |
| P1015-06a | `anon_cost` | 同号 `src`；跨页字段项 |

## PDF 物理页 1016

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1016-01b | `sion of this is out of scope` | 同号 `src`；续 `anon_cost` 字段项 |
| P1016-02 | `file_cost` | 同号 `src`；字段项 |
| P1016-03 | `order` | 同号 `src`；字段项 |
| P1016-04 | `priority` | 同号 `src`；字段项 |
| P1016-05 | `reclaim_idx` | 同号 `src`；字段项 |
| P1016-06 | `gfp_mask` | 同号 `src`；字段项 |
| P1016-07 | `nr_scanned` | 同号 `src`；字段项，辅助提取换行 |
| P1016-08 | `nr_reclaimed` | 同号 `src`；字段项 |
| P1016-09 | `nr.dirty` | 同号 `src`；字段项，辅助提取误置代码围栏 |
| P1016-10 | `nr.unqueued_dirty` | 同号 `src`；字段项 |
| P1016-11 | `nr.congested` | 同号 `src`；字段项，辅助提取误置代码围栏 |
| P1016-12 | `nr.writeback` | 同号 `src`；字段项，辅助提取误置代码围栏 |

## PDF 物理页 1017

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1017-01 | `nr.immediate` | 同号 `src`；字段项，辅助提取误置代码围栏 |
| P1017-02 | `nr.file_taken` | 同号 `src`；字段项 |
| P1017-03 | `nr.taken` | 同号 `src`；字段项 |
| P1017-04 | `reclaim_state` | 同号 `src`；字段项 |
| P1017-05 | `We examine the flag-specific fields` | 同号 `src` |
| P1017-06a | 清单 11-37 前段，行 66–128 | 同号 `src`；跨页代码 |

## PDF 物理页 1018

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1018-01b | 清单 11-37 后段，行 162 | 同号 `src`；续上页代码 |
| P1018-02 | `Listing 11-37` | 同号 `src` |
| P1018-03 | `Each of these use the C bitfield syntax` | 同号 `src`；原书称 `comma delimiter`，而 C 位字段实际使用冒号，照意译并记疑 |
| P1018-04 | `Examining each of the fields` | 同号 `src` |
| P1018-05 | `may_deactivate` | 同号 `src`；字段项 |
| P1018-06 | `force_deactivate` | 同号 `src`；字段项 |
| P1018-07 | `skipped_deactivate` | 同号 `src`；字段项；原书称 `force_deactivate` 已设置因而跳过降级，与前项及清单 11-20 的流程疑有出入，照录 |
| P1018-08 | `may_writepage` | 同号 `src`；字段项 |
| P1018-09 | `may_swap` | 同号 `src`；字段项 |
| P1018-10 | `compaction_ready` | 同号 `src`；字段项 |
| P1018-11 | `cache_trim_mode` | 同号 `src`；字段项 |
| P1018-12 | `file_is_tiny` | 同号 `src`；字段项 |

## PDF 物理页 1019

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1019-01 | `The reclaim process which struct scan_control governs` | 同号 `src` |
| P1019-02 | `11.5.2 A Brief Overview of the Working Set` | 同号 `src` |
| P1019-03 | `While a more detailed description` | 同号 `src` |
| P1019-04 | `The working set of a process` | 同号 `src` |
| P1019-05 | `We can expand this definition` | 同号 `src` |
| P1019-06 | `Thrashing in this context` | 同号 `src` |
| P1019-07 | `The “refault distance”` | 同号 `src` |
| P1019-08 | 图 11-12 原页图示 | 同号 `src`；原页快照 |
| P1019-09 | `Figure 11-12` | 同号 `src` |
| P1019-10 | `In Figure 11-12` | 同号 `src` |
| P1019-11 | `If the refault distance is less` | 同号 `src` |
| P1019-12 | `However, if the refault distance is greater` | 同号 `src` |
| P1019-13 | `This is where this information` | 同号 `src` |
| P1019-14 | `However this being the case` | 同号 `src` |

## PDF 物理页 1020

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1020-01 | `If we wrongly demote a folio` | 同号 `src` |
| P1020-02 | `Overall we can use this information` | 同号 `src` |
| P1020-03 | `Examining how this is done in practice` | 同号 `src` |
| P1020-04 | `This takes a snapshot` | 同号 `src` |
| P1020-05 | `The snapshot is performed` | 同号 `src` |
| P1020-06 | Listing 11-38, lines 3555–3565 | 同号 `src`；原书代码 |
| P1020-07 | `Listing 11-38` | 同号 `src` |
| P1020-08 | `The snapshot_refaults() function updates` | 同号 `src` |
| P1020-09 | `This places the current anonymous folio` | 同号 `src` |
| P1020-10 | `11.5.2.1 Anonymous and File-Backed Refault Costing` | 同号 `src`；辅助提取与正文同一行，按 PDF 标题还原 |
| P1020-11 | `It’s important to note that refaults` | 同号 `src` |
| P1020-12 | `In order to differentiate` | 同号 `src` |
| P1020-13a | `The workingset_refault() function` | 同号 `src`；跨页段落 |

## PDF 物理页 1021

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1021-01b | `between anonymous and file-backed folios` | 同号 `src`；续上页段落 |
| P1021-02 | `If we are experiencing a large amount` | 同号 `src` |
| P1021-03 | `This is calculated in get_scan_count()` | 同号 `src`；辅助提取误作标题 |
| P1021-04 | `Therefore, on each occasion` | 同号 `src` |
| P1021-05 | `In addition, if a dirty folio` | 同号 `src` |
| P1021-06a | 清单 11-39 前半，行 298–330 | 同号 `src`；跨页代码，长注释折行合并 |

## PDF 物理页 1022

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1022-01b | 清单 11-39 后半，行 331–336 | 同号 `src`；续上页代码 |
| P1022-02 | `Listing 11-39` | 同号 `src` |
| P1022-03 | `Since we do not consider` | 同号 `src` |
| P1022-04 | `We start by simply accumulating` | 同号 `src` |
| P1022-05 | `This has the effect` | 同号 `src` |
| P1022-06 | `This is later set to` | 同号 `src`；辅助提取误置代码围栏 |
| P1022-07 | `11.5.3 Shrinking the Node` | 同号 `src` |
| P1022-08 | 图 11-13 原页调用图 | 同号 `src`；原页快照 |
| P1022-09 | `Figure 11-13` | 同号 `src` |
| P1022-10 | `The core reclaim logic` | 同号 `src` |
| P1022-11 | `We examine the logic` | 同号 `src` |

## PDF 物理页 1023

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1023-01 | 图 11-14 原页流程图 | 同号 `src`；原页快照 |
| P1023-02 | `Figure 11-14` | 同号 `src` |

## PDF 物理页 1024

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1024-01 | `We start to examine shrink_node()` | 同号 `src`；辅助提取误作标题 |
| P1024-02 | 清单 11-40，行 3194–3222 | 同号 `src`；原书代码 |
| P1024-03 | `Listing 11-40` | 同号 `src` |
| P1024-04 | `We start shrink_node()` | 同号 `src` |
| P1024-05 | `Discussion of cgroups` | 同号 `src` |
| P1024-06 | `We zero the struct scan_control->nr` | 同号 `src` |
| P1024-07 | `Finally, we retrieve` | 同号 `src` |
| P1024-08 | `Once this initialisation is complete` | 同号 `src` |
| P1024-09a | 清单 11-41 前半，行 3224–3226 | 同号 `src`；跨页代码 |

## PDF 物理页 1025

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1025-01b | 清单 11-41 后半，行 3227–3252 | 同号 `src`；续上页代码 |
| P1025-02 | `Listing 11-41` | 同号 `src` |
| P1025-03 | `The active/inactive ratio logic` | 同号 `src` |
| P1025-04 | `Otherwise, we determine` | 同号 `src` |
| P1025-05 | `If so, we permit deactivation` | 同号 `src` |
| P1025-06 | `We also do so if` | 同号 `src` |
| P1025-07a | 清单 11-42 前半，行 2677–2681 | 同号 `src`；跨页代码 |

## PDF 物理页 1026

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1026-01b | 清单 11-42 后半，行 2682–2722 | 同号 `src`；续上页代码，注释表格保留 |
| P1026-02 | `Listing 11-42` | 同号 `src` |
| P1026-03a | `We can see in inactive_is_low()` | 同号 `src`；跨页段落 |

## PDF 物理页 1027

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1027-01b | `work reclaim needs to do` | 同号 `src`；续上页段落，辅助提取误作标题 |
| P1027-02 | `The refaulting logic previously described` | 同号 `src` |
| P1027-03 | `With the balance between active` | 同号 `src` |
| P1027-04a | 清单 11-43 前半，行 3254–3290 | 同号 `src`；跨页代码，长行物理折行已合并 |

## PDF 物理页 1028

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1028-01b | 清单 11-43 后半，行 3291–3301 | 同号 `src`；续上页代码 |
| P1028-02 | `Listing 11-43` | 同号 `src` |
| P1028-03 | `Examining the portion of shrink_node()` | 同号 `src` |
| P1028-04 | `In this mode` | 同号 `src` |
| P1028-05 | `We do so if there are sufficient` | 同号 `src`；原书未闭合括号照意译 |
| P1028-06 | `This clearly demonstrates` | 同号 `src` |
| P1028-07 | `Having said this` | 同号 `src` |
| P1028-08 | `We detect this by first determining` | 同号 `src` |
| P1028-09 | `We also make sure` | 同号 `src` |
| P1028-10 | `Finally we make sure` | 同号 `src` |
| P1028-11 | `If these conditions are met` | 同号 `src` |

## PDF 物理页 1029

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1029-01 | `With the struct scan_control object set up` | 同号 `src` |
| P1029-02a | 清单 11-44 前半，行 3304–3353 | 同号 `src`；跨页代码 |

## PDF 物理页 1030

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1030-01b | 清单 11-44 后半，行 3354–3391 | 同号 `src`；续上页代码；原书注释 `if the lruvec is node is congested` 语法残缺，照录 |
| P1030-02 | `Listing 11-44` | 同号 `src` |
| P1030-03 | `We perform the actual reclaim` | 同号 `src`；辅助提取误作标题 |
| P1030-04 | `After this is done` | 同号 `src` |
| P1030-05 | `Then we determine` | 同号 `src` |
| P1030-06 | `We then consider indirect reclaim-specific logic` | 同号 `src`；辅助提取误作标题 |

## PDF 物理页 1031

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1031-01 | `Firstly, we compare` | 同号 `src` |
| P1031-02 | `Isolated pages are those` | 同号 `src` |
| P1031-03 | `If the two are equal` | 同号 `src` |
| P1031-04 | `In this case we set` | 同号 `src` |
| P1031-05 | `Next we examine the number of unqueued dirty pages` | 同号 `src` |
| P1031-06 | `The PGDAT_DIRTY flag causes` | 同号 `src` |
| P1031-07 | `Next we check to see` | 同号 `src` |
| P1031-08 | `Next we consider the case` | 同号 `src` |
| P1031-09 | `The congested count is equal` | 同号 `src` |
| P1031-10 | `If this count is equal` | 同号 `src`；原书称与 writeback 页数相等，代码为 `nr.dirty == nr.congested`，照录待核 |
| P1031-11a | `In the very next predicate` | 同号 `src`；跨页段落 |

## PDF 物理页 1032

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1032-01b | `case only when all` | 续 `P1031-11a`，译文合并于上页 |
| P1032-02 | `We invoke current_may_throttle()` | 同号 `src` |
| P1032-03 | `In this case we invoke the throttling` | 同号 `src` |
| P1032-04 | `Having examined all these throttle cases` | 同号 `src` |
| P1032-05 | `Otherwise, if we performed at least some reclaim` | 同号 `src` |
| P1032-06 | `If we did not do this` | 同号 `src`；原书称若不重置失败计数，`kswapd` 会空转而非在 16 次失败后睡眠，逻辑疑有出入，照录 |
| P1032-07a | 清单 11-45 前半，行 3076–3103 | 同号 `src`；跨页代码，长注释折行合并 |

## PDF 物理页 1033

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1033-01b | 清单 11-45 后半，行 3104–3134 | 同号 `src`；续上页代码 |
| P1033-02 | `Listing 11-45` | 同号 `src` |
| P1033-03 | `The should_continue_reclaim() is only relevant` | 同号 `src` |
| P1033-04 | `Even though this is out of scope` | 同号 `src` |

## PDF 物理页 1034

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1034-01 | `The should_continue_reclaim() function returns true` | 同号 `src` |
| P1034-02 | `We start by determining` | 同号 `src` |
| P1034-03 | Listing 11-46, lines 3065–3074 | 同号 `src`；原书代码 |
| P1034-04 | `Listing 11-46` | 同号 `src` |
| P1034-05 | `The in_reclaim_compaction() function checks` | 同号 `src` |
| P1034-06 | `Returning to should_continue_reclaim()` | 同号 `src` |
| P1034-07 | `Then we check to see` | 同号 `src` |
| P1034-08 | `Finally, we check` | 同号 `src` |
| P1034-09 | `We determine the number of pages` | 同号 `src` |
| P1034-10 | `We then retrieve a count` | 同号 `src` |
| P1034-11 | `If the total of these inactive pages` | 同号 `src` |

## PDF 物理页 1035

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1035-01 | `11.5.4 Determining Scan Balance` | 同号 `src` |
| P1035-02 | `As per Figure 11-11` | 同号 `src` |
| P1035-03 | `A key function which shrink_lruvec() invokes` | 同号 `src` |
| P1035-04a | 清单 11-47 前段，行 2731–2779 | 同号 `src`；跨页代码 |

## PDF 物理页 1036

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1036-01b | 清单 11-47 后半，行 2780–2794 | 同号 `src`；续上页代码 |
| P1036-02 | `Listing 11-47` | 同号 `src` |
| P1036-03 | `The get_scan_count() function maintains` | 同号 `src`；原书 `enum_scan_balance` 与代码 `enum scan_balance` 拼写不一致，照录待核 |
| P1036-04 | `SCAN_ANON indicates` | 同号 `src` |
| P1036-05 | `Finally, SCAN_FRACT` | 同号 `src` |
| P1036-06 | `The nr output parameter` | 同号 `src` |
| P1036-07 | `We start by examining` | 同号 `src` |
| P1036-08 | `The logic starts with initialisation` | 同号 `src` |
| P1036-09 | `The global swappiness value` | 同号 `src` |
| P1036-10 | `We then consider a series of edge cases` | 同号 `src` |
| P1036-11a | `If we have reached zero priority` | 同号 `src`；跨页段落 |

## PDF 物理页 1037

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1037-01b | `Memory (OOM) condition` | 同号 `src`；续上页段落，辅助提取误作标题 |
| P1037-02 | `If the struct scan_control->file_is_tiny` | 同号 `src` |
| P1037-03 | `NOTE Cache trim mode` | 同号 `src`；提示框 |
| P1037-04 | `We examine the SCAN_FRACT case` | 同号 `src`；辅助提取误作标题 |
| P1037-05a | 清单 11-48 前半，行 2796–2824 | 同号 `src`；跨页代码 |

## PDF 物理页 1038

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1038-01b | 清单 11-48 后半，行 2825 | 同号 `src`；续上页代码 |
| P1038-02 | `Listing 11-48` | 同号 `src` |
| P1038-03 | `In the portion of get_scan_count()` | 同号 `src` |
| P1038-04 | `Here we make use` | 同号 `src` |
| P1038-05 | `The calculation here is rather fiddly` | 同号 `src` |
| P1038-06 | `We then redefine the total cost` | 同号 `src`；含 PDF 原页公式 t、A、F、T |
| P1038-07 | `Note that we add one` | 同号 `src` |
| P1038-08 | `For the purposes of simplifying` | 同号 `src` |
| P1038-09 | `Therefore, denoting` | 同号 `src`；含原页公式 ap、fp、D、Fra；原书把 `fp` 称为 denominator，实为分子，照录并记疑 |

## PDF 物理页 1039

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1039-01 | `Frf` 及后续同除 T、同乘 AF 公式 | 同号 `src`；按 PDF 原页排版还原 |
| P1039-02 | `Since the purpose of the denominator` | 同号 `src`；含以 a、f 表示的公式 |
| P1039-03 | `NOTE Having removed the offset-by-1` | 同号 `src`；提示框 |
| P1039-04 | `The fraction of anonymous pages` | 同号 `src` |
| P1039-05 | `The fraction of file-backed pages` | 同号 `src` |
| P1039-06 | `Scanning of anonymous pages` | 同号 `src` |

## PDF 物理页 1040

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1040-01 | `This renders anonymous scanning` | 同号 `src` |
| P1040-02 | `This capping at two-thirds` | 同号 `src` |
| P1040-03 | `The swappiness is always` | 同号 `src` |
| P1040-04 | `For instance, if swappiness` | 同号 `src` |
| P1040-05 | `If we examine reclaim pressure` | 同号 `src` |
| P1040-06 | 图 11-15 原页曲线图 | 同号 `src`；原页快照及内部图例保留 |
| P1040-07 | `Figure 11-15` | 同号 `src` |

## PDF 物理页 1041

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1041-01 | `Note that Figure 11-15` | 同号 `src` |
| P1041-02 | `At other swappiness levels` | 同号 `src` |
| P1041-03 | `Let’s expand out the equation` | 同号 `src`；按 PDF 公式原样保留，展开式与前页推导的分母疑有出入 |
| P1041-04 | `If we assume that f` | 同号 `src`；按 PDF 公式原样保留 |
| P1041-05 | `Eliminating a and expanding` | 同号 `src`；PDF 结果 `(200-S)/(200-S/2)` 与上式的直接化简结果不同，照录待核 |
| P1041-06 | `Which we can observe` | 同号 `src` |
| P1041-07 | `We consider the equivalent` | 同号 `src` |
| P1041-08 | 图 11-16 原页曲线图 | 同号 `src`；原页快照及图例保留 |
| P1041-09 | `Figure 11-16` | 同号 `src` |

## PDF 物理页 1042

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1042-01 | `In Figure 11-16` | 同号 `src`；辅助提取误作标题 |
| P1042-02 | `Performing the same task` | 同号 `src`；含原页公式 |
| P1042-03 | `Again, in the limit` | 同号 `src`；含原页公式 |
| P1042-04 | `Eliminating f and expanding` | 同号 `src`；含原页公式及图 11-16 引用 |
| P1042-05 | `Now that we’ve determined` | 同号 `src` |
| P1042-06a | 清单 11-49 前段，行 2826–2916 | 同号 `src`；跨页代码 |

## PDF 物理页 1043

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1043-01b | 清单 11-49 后段，行 2917–2933 | 同号 `src`；续上页代码 |
| P1043-02 | `Listing 11-49` | 同号 `src` |
| P1043-03 | `The portion of get_scan_count()` | 同号 `src` |
| P1043-04 | `This uses the for_each_evictable_lru()` | 同号 `src` |
| P1043-05 | `We calculate the size` | 同号 `src` |
| P1043-06 | `For each scan mode` | 同号 `src` |
| P1043-07 | `In order to determine` | 同号 `src` |
| P1043-08 | `For SCAN_FRACT` | 同号 `src` |
| P1043-09 | `The div64_u64()` | 同号 `src` |
| P1043-10 | `Finally for SCAN_FILE` | 同号 `src` |
| P1043-11 | `With this function explored` | 同号 `src` |

## PDF 物理页 1044

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1044-01 | `11.5.5 Shrinking LRU Vectors` | 同号 `src` |
| P1044-02 | 图 11-17 原页调用图 | 同号 `src`；原页快照 |
| P1044-03 | `Figure 11-17` | 同号 `src` |
| P1044-04 | `Looking at Figure 11-17` | 同号 `src` |
| P1044-05 | Listing 11-50, lines 3136–3192 | 同号 `src`；原书代码 |
| P1044-06 | `Listing 11-50` | 同号 `src` |
| P1044-07 | `The majority of the shrink_node_memcgs()` | 同号 `src` |
| P1044-08 | `NOTE We also invoke shrink_slab()` | 同号 `src`；提示框 |
| P1044-09 | `We examine the logic` | 同号 `src` |

## PDF 物理页 1045

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1045-01 | 图 11-18 原页流程图 | 同号 `src`；原页快照 |
| P1045-02 | `Figure 11-18` | 同号 `src` |

## PDF 物理页 1046

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1046-01 | `NOTE In Figure 11-18` | 同号 `src`；提示框 |
| P1046-02 | `We examine shrink_lruvec()` | 同号 `src` |
| P1046-03 | Listing 11-51, lines 2950–2978 | 同号 `src`；原书代码，注释物理折行合并 |
| P1046-04 | `Listing 11-51` | 同号 `src` |
| P1046-05 | `The beginning of shrink_lruvec()` | 同号 `src` |
| P1046-06 | `These values are then copied` | 同号 `src` |

## PDF 物理页 1047

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1047-01 | `We then determine whether` | 同号 `src` |
| P1047-02 | `In this mode we ignore` | 同号 `src` |
| P1047-03 | `The justification for this` | 同号 `src` |
| P1047-04 | `The default priority` | 同号 `src` |
| P1047-05 | `Having established state` | 同号 `src` |
| P1047-06 | Listing 11-52, lines 2981–2999 | 同号 `src`；原书代码 |
| P1047-07 | `Listing 11-52` | 同号 `src` |
| P1047-08 | `We loop while inactive anonymous` | 同号 `src` |
| P1047-09 | `We iterate through each LRU list` | 同号 `src` |
| P1047-10 | `The actual reclaim is performed` | 同号 `src` |

## PDF 物理页 1048

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1048-01 | `After this initial pass` | 同号 `src` |
| P1048-02 | `With this done` | 同号 `src`；辅助提取误作标题 |
| P1048-03a | 清单 11-53 前半，行 3001–3039 | 同号 `src`；跨页代码，物理折行合并 |

## PDF 物理页 1049

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1049-01b | 清单 11-53 后半，行 3040–3051 | 同号 `src`；续上页代码 |
| P1049-02 | `Listing 11-53` | 同号 `src` |
| P1049-03 | `The portion of shrink_lruvec()` | 同号 `src`；原书误引 Listing 11-54，实为 11-53，照录 |
| P1049-04 | `Since we batch a maximum` | 同号 `src` |
| P1049-05 | `The logic that exists here` | 同号 `src` |
| P1049-06 | `We start by firstly determining` | 同号 `src` |
| P1049-07 | `If either of these are zero` | 同号 `src` |
| P1049-08 | `Otherwise, we proceed` | 同号 `src` |
| P1049-09 | `Whichever has more` | 同号 `src`；原书说明与代码中清零的类别疑相反，照录待核 |
| P1049-10 | `The intent here is` | 同号 `src` |
| P1049-11 | `The output of get_scan_count()` | 同号 `src` |

## PDF 物理页 1050

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1050-01 | `To recover proportionality` | 同号 `src` |
| P1050-02 | `We additionally subtract` | 同号 `src` |
| P1050-03 | `Finally, we set the adjusted scan mode` | 同号 `src` |
| P1050-04 | `It’s easier to understand this` | 同号 `src`；原书称文件后备页目标总计 256，表 11-1 则两条链表各 256，照录待核 |
| P1050-05 | `We start with page reclaim targets` | 同号 `src` |
| P1050-06 | `Table 11-1` | 同号 `src` |
| P1050-07 | 表 11-1 四行及表头 | 同号 `src`；按 PDF 原页列值保留 |
| P1050-08 | `Note that this implies` | 同号 `src` |
| P1050-09 | `However, this has not resulted` | 同号 `src` |
| P1050-10 | `Table 11-2` | 同号 `src` |
| P1050-11 | 表 11-2 四行及表头 | 同号 `src`；按 PDF 原页列值保留 |
| P1050-12 | `Table 11-2 perfectly demonstrates` | 同号 `src` |
| P1050-13 | `In addition, we can very clearly see` | 同号 `src` |
| P1050-14 | `Therefore the wisdom` | 同号 `src` |

## PDF 物理页 1051

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1051-01 | `We have 448 file-backed pages` | 同号 `src` |
| P1051-02 | `In this instance we see` | 同号 `src` |
| P1051-03 | `This results in a target` | 同号 `src` |
| P1051-04 | `Assuming we successfully scan` | 同号 `src` |
| P1051-05 | `Table 11-3` | 同号 `src` |
| P1051-06 | 表 11-3 四行及表头 | 同号 `src`；PDF 原页列值保留 |
| P1051-07 | `We can see in Table 11-3` | 同号 `src` |
| P1051-08 | `We will have scanned` | 同号 `src` |
| P1051-09 | `NOTE We hit 50%` | 同号 `src`；提示框 |
| P1051-10 | `With this logic complete` | 同号 `src` |
| P1051-11 | Listing 11-54, lines 3053–3063 | 同号 `src`；原书代码 |
| P1051-12 | `Listing 11-54` | 同号 `src` |
| P1051-13a | `At the end of shrink_lruvec()` | 同号 `src`；跨页段落 |

## PDF 物理页 1052

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1052-01b | `can_age_anon_pages() returns true` | 同号 `src`；续上页段落 |
| P1052-02 | `We then check to see` | 同号 `src` |
| P1052-03 | `If so, then we shrink` | 同号 `src` |
| P1052-04 | `NOTE Having noted in Section 11.4.4` | 同号 `src`；提示框 |
| P1052-05 | `11.5.6 Shrinking an Individual LRU List` | 同号 `src` |
| P1052-06 | 图 11-19 原页调用图 | 同号 `src`；原页快照 |
| P1052-07 | `Figure 11-19` | 同号 `src` |
| P1052-08 | `We are now at the level` | 同号 `src` |
| P1052-09a | 清单 11-55 前半，行 2663–2672 | 同号 `src`；跨页代码 |

## PDF 物理页 1053

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1053-01b | 清单 11-55 后半，行 2673–2675 | 同号 `src`；续上页代码 |
| P1053-02 | `Listing 11-55` | 同号 `src` |
| P1053-03 | `The shrink_list() function is rather straightforward` | 同号 `src` |
| P1053-04 | `If so, then we shrink` | 同号 `src` |
| P1053-05 | `11.5.7 Shrinking the Active List` | 同号 `src` |
| P1053-06 | 图 11-20 原页调用图 | 同号 `src`；原页快照 |
| P1053-07 | `Figure 11-20` | 同号 `src` |
| P1053-08 | `As described in Section 11.2` | 同号 `src` |

## PDF 物理页 1054

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1054-01 | `Demotion from the active list` | 同号 `src` |
| P1054-02 | `In general reclaim is more inclined` | 同号 `src` |
| P1054-03 | `However anonymous folios` | 同号 `src` |
| P1054-04 | `In all cases` | 同号 `src` |
| P1054-05 | `The function which moves folios` | 同号 `src` |
| P1054-06a | 清单 11-56 前段，行 2492–2519 | 同号 `src`；跨页代码 |

## PDF 物理页 1055

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1055-01b | 清单 11-56 中段，行 2520–2579 | 同号 `src`；续上页代码，长注释物理折行合并 |

## PDF 物理页 1056

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1056-01c | 清单 11-56 后段，行 2580–2604 | 同号 `src`；续前两页代码 |
| P1056-02 | `Listing 11-56` | 同号 `src` |
| P1056-03 | `The shrink_active_list() function maintains` | 同号 `src` |
| P1056-04 | `We start by draining` | 同号 `src` |
| P1056-05 | `NOTE The struct lruvec->lru_lock` | 同号 `src`；提示框 |
| P1056-06 | `With the LRU lock acquired` | 同号 `src` |
| P1056-07 | `We do this via isolate_lru_pages()` | 同号 `src` |
| P1056-08 | `The function returns` | 同号 `src` |
| P1056-09 | `With the folios isolated` | 同号 `src` |
| P1056-10 | `We iterate through the list backwards` | 同号 `src` |

## PDF 物理页 1057

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1057-01 | `Each folio that was added` | 同号 `src` |
| P1057-02 | `We therefore remove` | 同号 `src` |
| P1057-03 | `We then take care` | 同号 `src` |
| P1057-04 | `We consider an edge case` | 同号 `src` |
| P1057-05 | `In all other cases` | 同号 `src` |
| P1057-06 | `With the loop complete` | 同号 `src` |
| P1057-07 | `We then handle an odd wrinkle` | 同号 `src` |
| P1057-08 | `We combine these two lists` | 同号 `src` |
| P1057-09 | `NOTE Importantly` | 同号 `src`；提示框 |
| P1057-10 | `11.5.8 Isolating LRU Folios` | 同号 `src` |
| P1057-11 | `We divide the operation` | 同号 `src` |
| P1057-12 | `The isolation of LRU folios` | 同号 `src` |
| P1057-13 | `This function assumes` | 同号 `src` |
| P1057-14a | 清单 11-57 开头，行 2117–2118 | 同号 `src`；跨页代码 |

## PDF 物理页 1058

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1058-01b | 清单 11-57 后段，行 2119–2152 | 同号 `src`；续上页代码 |
| P1058-02 | `Listing 11-57` | 同号 `src` |
| P1058-03 | `We start isolate_lru_pages()` | 同号 `src` |
| P1058-04 | `We set the src list` | 同号 `src` |
| P1058-05 | `With this done` | 同号 `src`；辅助提取误作标题 |
| P1058-06a | 清单 11-58 前半，行 2153–2156 | 同号 `src`；跨页代码 |

## PDF 物理页 1059

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1059-01b | 清单 11-58 后半，行 2157–2202 | 同号 `src`；续上页代码 |
| P1059-02 | `Listing 11-58` | 同号 `src` |

## PDF 物理页 1060

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1060-01 | `In the portion of isolate_lru_pages()` | 同号 `src` |
| P1060-02 | `NOTE As a reminder` | 同号 `src`；提示框 |
| P1060-03 | `We have not yet extracted` | 同号 `src` |
| P1060-04 | `Note that we maintain scan` | 同号 `src` |
| P1060-05 | `Where each folio ends up` | 同号 `src` |
| P1060-06 | `A folio is skipped` | 同号 `src` |
| P1060-07 | `Other instances of us scanning` | 同号 `src` |
| P1060-08 | `If we find the folio` | 同号 `src` |
| P1060-09 | `NOTE These list operations` | 同号 `src`；提示框 |
| P1060-10 | `Equally if we are unable to unmap` | 同号 `src` |
| P1060-11 | `With these edge cases considered` | 同号 `src`；原书称 `folio_try_get()` 因“页簇锁争用”失败，与函数语义疑不符，照录待核 |
| P1060-12 | `Finally, if after the folio’s reference count` | 同号 `src` |
| P1060-13 | `With these cases ruled out` | 同号 `src`；原书称 `nr_taken` 计隔离页簇数，代码每次增加 `nr_pages`，照录待核 |
| P1060-14 | `We examine what we do after` | 同号 `src` |
| P1060-15a | 清单 11-59 前半，行 2204–2206 | 同号 `src`；跨页代码 |

## PDF 物理页 1061

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1061-01b | 清单 11-59 后半，行 2207–2229 | 同号 `src`；续上页代码 |
| P1061-02 | `Listing 11-59` | 同号 `src` |
| P1061-03 | `The portion of isolate_lru_pages()` | 同号 `src` |
| P1061-04 | `Finally we output` | 同号 `src` |
| P1061-05 | `When isolating folios` | 同号 `src` |
| P1061-06 | `This function also assumes` | 同号 `src`；辅助提取误作标题 |
| P1061-07a | 清单 11-60 前半，行 2317–2335 | 同号 `src`；跨页代码 |

## PDF 物理页 1062

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1062-01b | 清单 11-60 后半，行 2336–2385 | 同号 `src`；续上页代码，竞争注释保留 |
| P1062-02 | `Listing 11-60` | 同号 `src` |
| P1062-03 | `The move_pages_to_lru() function iterates` | 同号 `src` |

## PDF 物理页 1063

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1063-01 | `As in shrink_active_list()` | 同号 `src` |
| P1063-02 | `With this check performed` | 同号 `src` |
| P1063-03 | `We now account for the case` | 同号 `src` |
| P1063-04 | `Otherwise, we add` | 同号 `src` |
| P1063-05 | `We then count` | 同号 `src` |
| P1063-06 | `Finally, we place` | 同号 `src` |
| P1063-07 | `11.5.9 Shrinking the Inactive List` | 同号 `src` |
| P1063-08 | 图 11-21 原页调用图 | 同号 `src`；原页快照 |
| P1063-09 | `Figure 11-21` | 同号 `src` |
| P1063-10 | `Shrinking the inactive LRU list` | 同号 `src` |
| P1063-11 | `This occurs in shrink_inactive_list()` | 同号 `src` |
| P1063-12a | 清单 11-61 前段，行 2401–2402 | 同号 `src`；跨页代码 |

## PDF 物理页 1064

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1064-01b | 清单 11-61 中段，行 2403–2461 | 同号 `src`；续上页代码 |

## PDF 物理页 1065

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1065-01c | 清单 11-61 后段，行 2462–2490 | 同号 `src`；续上页代码 |
| P1065-02 | `Listing 11-61` | 同号 `src` |
| P1065-03 | `We start shrink_inactive_list()` | 同号 `src` |
| P1065-04 | `We then check to see whether` | 同号 `src` |
| P1065-05 | `In this instance` | 同号 `src` |
| P1065-06a | 清单 11-62 前段，行 2273–2280 | 同号 `src`；跨页代码 |

## PDF 物理页 1066

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1066-01b | 清单 11-62 后段，行 2281–2315 | 同号 `src`；续上页代码 |
| P1066-02 | `Listing 11-62` | 同号 `src` |
| P1066-03 | `The too_many_isolated() function` | 同号 `src` |
| P1066-04 | `We count how many inactive pages` | 同号 `src` |
| P1066-05 | `NOTE In the case of GFP_NOIO` | 同号 `src` |
| P1066-06 | `If we determine that we do not have` | 同号 `src` |

## PDF 物理页 1067

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1067-01 | `Returning to shrink_inactive_list()` | 同号 `src` |
| P1067-02 | `We exit early if a fatal signal` | 同号 `src` |
| P1067-03 | `With this checked, we ensure` | 同号 `src` |
| P1067-04 | `With folios isolated` | 同号 `src` |
| P1067-05 | `This function returns` | 同号 `src` |
| P1067-06 | `Any folios which were not reclaimed` | 同号 `src` |
| P1067-07 | `With this complete, we free` | 同号 `src` |
| P1067-08 | `With this complete, we wake up` | 同号 `src` |
| P1067-09 | `We examine the logic` | 同号 `src` |
| P1067-10 | 图 11-22 原页图像首部 | 同号 `src`；原页快照 |

## PDF 物理页 1068

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1068-01 | `Figure 11-22: shrink_page_list() Main Loop Logic` | 同号 `src` |
| P1068-02 | 图 11-22 原页图像续页 | 同号 `src`；原页快照 |

## PDF 物理页 1069

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1069-01 | `We examine shrink_page_list() in Listing 11-63` | 同号 `src` |
| P1069-02 | 清单 11-63 代码，行 1589–1634 | 同号 `src` |
| P1069-03 | `Listing 11-63` | 同号 `src` |
| P1069-04a | `We start by initialising local state` | 同号 `src`；跨页段落 |

## PDF 物理页 1070

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1070-01b | `were able to reclaim` | 同号 `src`；续上页段落 |
| P1070-02 | `Within the loop` | 同号 `src` |
| P1070-03 | `NOTE We later append` | 同号 `src` |
| P1070-04 | `On each iteration` | 同号 `src` |
| P1070-05 | `If the folio can't be evicted` | 同号 `src` |
| P1070-06 | `Finally if the folio is mapped` | 同号 `src` |
| P1070-07 | `After ensuring that we can proceed` | 同号 `src` |
| P1070-08a | 清单 11-64 前段，行 1636–1704 | 同号 `src`；跨页代码 |

## PDF 物理页 1071

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1071-01b | 清单 11-64 后段，行 1705–1739 | 同号 `src`；续上页代码 |
| P1071-02 | `Listing 11-64` | 同号 `src` |
| P1071-03 | `We start the portion of shrink_page_list()` | 同号 `src` |
| P1071-04 | `If the file-system supports it` | 同号 `src` |
| P1071-05 | `When a folio is under writeback` | 同号 `src` |
| P1071-06 | `NOTE The source is unfortunately cropped` | 同号 `src` |
| P1071-07 | `This is what we do in the majority of cases` | 同号 `src` |

## PDF 物理页 1072

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1072-01 | `This function places the folio` | 同号 `src` |
| P1072-02 | `However, if this is indirect reclaim` | 同号 `src` |
| P1072-03 | `When shrink_node() sees` | 同号 `src` |
| P1072-04 | `In this instance we also activate` | 同号 `src` |
| P1072-05 | `When folio_rotate_reclaimable() performs rotation` | 同号 `src` |
| P1072-06 | `The lru_move_tail_fn() function` | 同号 `src` |
| P1072-07 | `With writeback folios handled` | 同号 `src` |
| P1072-08 | 清单 11-65，行 1741–1753 | 同号 `src` |
| P1072-09 | `Listing 11-65` | 同号 `src` |
| P1072-10 | `The portion of shrink_page_list()` | 同号 `src` |
| P1072-11 | `We only do so if ignore_references` | 同号 `src` |
| P1072-12a | `This function returns an enum page_references` | 同号 `src`；跨页段落 |

## PDF 物理页 1073

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1073-01b | `PAGEREF_RECLAIM_CLEAN indicating` | 同号 `src`；续上页段落 |
| P1073-02 | `We handle each of the cases` | 同号 `src`；提取辅助误作标题 |
| P1073-03 | `With this complete, we handle swap` | 同号 `src` |
| P1073-04a | 清单 11-66 前段，行 1766–1840 | 同号 `src`；跨页代码 |

## PDF 物理页 1074

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1074-01b | 清单 11-66 后段，行 1841 | 同号 `src`；续上页代码 |
| P1074-02 | `Listing 11-66` | 同号 `src` |
| P1074-03 | `Importantly, we start` | 同号 `src` |
| P1074-04 | `If the folio is not already` | 同号 `src` |
| P1074-05 | `We do not consider a folio` | 同号 `src` |
| P1074-06 | `We check for the GUP case` | 同号 `src` |
| P1074-07 | `Finally if can proceed` | 同号 `src`；原书 `Section 12-20` 照录 |
| P1074-08 | `If this fails` | 同号 `src`；原书 `Listing ??` 照录 |
| P1074-09 | `Next, if the folio is mapped` | 同号 `src` |
| P1074-10 | `We test for this via folio_mapped()` | 同号 `src`；原书 `Section ??` 照录 |
| P1074-11 | `A nuance of this` | 同号 `src` |
| P1074-12 | `See Listing 12-24 and Section ??` | 同号 `src`；原书占位符照录 |
| P1074-13 | `For file-backed folios` | 同号 `src` |
| P1074-14 | `If, after invoking try_to_unmap()` | 同号 `src` |
| P1074-15 | `With this complete, we examine` | 同号 `src` |
| P1074-16a | 清单 11-67 前段，行 1843 | 同号 `src`；跨页代码 |

## PDF 物理页 1075

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1075-01b | 清单 11-67 中段，行 1844–1897 | 同号 `src`；续上页代码 |

## PDF 物理页 1076

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1076-01c | 清单 11-67 后段，行 1898–1913 | 同号 `src`；续上页代码 |
| P1076-02 | `Listing 11-67` | 同号 `src` |
| P1076-03 | `The portion of shrink_page_list()` | 同号 `src` |
| P1076-04 | `Only indirect reclaim handles` | 同号 `src` |
| P1076-05 | `This is because we cannot be sure` | 同号 `src` |
| P1076-06 | `In addition, we only writeback` | 同号 `src`；原文称尚未标记 `PG_reclaim`，与代码允许回写的条件疑相反，照录 |
| P1076-07 | `Otherwise a file-backed folio` | 同号 `src` |
| P1076-08 | `This folio is then activated` | 同号 `src` |
| P1076-09 | `Next we check to see whether` | 同号 `src` |
| P1076-10 | `If we can't enter the file system` | 同号 `src` |

## PDF 物理页 1077

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1077-01 | `We invoke try_to_unmap_flush_dirty()` | 同号 `src` |
| P1077-02 | `See Section 7.1` | 同号 `src` |
| P1077-03 | `Next we go ahead` | 同号 `src` |
| P1077-04 | `We perform this paging out via pageout()` | 同号 `src` |
| P1077-05 | `In the case of PAGE_KEEP` | 同号 `src` |
| P1077-06 | `In the case of PAGE_SUCCESS` | 同号 `src` |
| P1077-07 | `We typically expect the folio` | 同号 `src` |
| P1077-08 | `With this done` | 同号 `src` |
| P1077-09a | 清单 11-68 前段，行 1959–1973 | 同号 `src`；跨页代码 |

## PDF 物理页 1078

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1078-01b | 清单 11-68 后段，行 1974–1975 | 同号 `src`；续上页代码 |
| P1078-02 | `Listing 11-68` | 同号 `src` |
| P1078-03 | `In the portion of shrink_page_list()` | 同号 `src` |
| P1078-04 | `In this instance, we just immediately freeze` | 同号 `src` |
| P1078-05 | `Otherwise we check whether` | 同号 `src` |
| P1078-06 | `If this fails` | 同号 `src`；辅助提取误作标题 |
| P1078-07 | `Next we examine` | 同号 `src`；辅助提取误作标题 |
| P1078-08a | 清单 11-69 前段，行 1978–2017 | 同号 `src`；跨页代码 |

## PDF 物理页 1079

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1079-01b | 清单 11-69 后段，行 2018–2048 | 同号 `src`；续上页代码 |
| P1079-02 | `Listing 11-69` | 同号 `src` |
| P1079-03 | `The portion of shrink_page_list()` | 同号 `src`；原文 `free_list` 与代码 `free_pages` 不一致，照录 |
| P1079-04 | `We then consider each of the labels` | 同号 `src` |
| P1079-05 | `On activation we check` | 同号 `src` |
| P1079-06 | `We check again to ensure` | 同号 `src` |
| P1079-07 | `If not, then we set` | 同号 `src` |
| P1079-08 | `Whether we are keeping or activating` | 同号 `src` |
| P1079-09 | `At this stage we reach` | 同号 `src` |
| P1079-10 | `We invoke try_to_unmap_flush` | 同号 `src` |
| P1079-11 | `See Section 7.1` | 同号 `src` |

## PDF 物理页 1080

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1080-01 | `We then go ahead and free` | 同号 `src`；原文仍称 `free_list` |
| P1080-02 | `With this done, we place` | 同号 `src` |
| P1080-03 | `Finally, we return` | 同号 `src` |
| P1080-04 | `11.5.10 Reclaim Folio Reference Checking` | 同号 `src` |
| P1080-05 | `A key part of reclaim` | 同号 `src`；原文将 LRU 展开为 `Last Recently Used`，译文按既有术语，原文疑误 |
| P1080-06 | `We do this by examining folios` | 同号 `src` |
| P1080-07 | `We achieve this through` | 同号 `src` |
| P1080-08 | `The useful quality of this flag` | 同号 `src` |
| P1080-09 | `The function which performs` | 同号 `src` |
| P1080-10a | 清单 11-70 前段，行 1433–1451 | 同号 `src`；跨页代码 |

## PDF 物理页 1081

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1081-01b | 清单 11-70 后段，行 1452–1490 | 同号 `src`；续上页代码 |
| P1081-02 | `Listing 11-70` | 同号 `src` |
| P1081-03 | `The folio_check_references() function` | 同号 `src` |

## PDF 物理页 1082

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1082-01 | `Each VMA is examined` | 同号 `src` |
| P1082-02 | `The folio_referenced() function also retrieves` | 同号 `src` |
| P1082-03 | `See Chapter 3` | 同号 `src` |
| P1082-04 | `After retrieving this information` | 同号 `src` |
| P1082-05 | `This flag is used to indicate` | 同号 `src` |
| P1082-06 | `Before performing the reference handling` | 同号 `src` |
| P1082-07 | `Equally if we had some lock contention` | 同号 `src` |
| P1082-08 | `Finally we perform the core check` | 同号 `src` |
| P1082-09 | `We then determine whether` | 同号 `src` |
| P1082-10 | `Otherwise we consider a special case` | 同号 `src` |
| P1082-11 | `NOTE The kernel makes a special effort` | 同号 `src` |
| P1082-12 | `If the folio was referenced but not previously` | 同号 `src` |
| P1082-13 | `If the folio was not referenced` | 同号 `src` |
| P1082-14 | `Otherwise, we return PAGEREF_RECLAIM` | 同号 `src` |
| P1082-15 | `11.5.11 Reclaim Page Out` | 同号 `src` |
| P1082-16a | `When we need to write back dirty folios` | 同号 `src`；跨页段落 |

## PDF 物理页 1083

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1083-01b | `folios, we do this via pageout()` | 同号 `src`；续上页段落 |
| P1083-02a | 清单 11-71 前段，行 1211–1265 | 同号 `src`；跨页代码 |

## PDF 物理页 1084

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1084-01b | 清单 11-71 后段，行 1266–1283 | 同号 `src`；续上页代码 |
| P1084-02 | `Listing 11-71` | 同号 `src` |
| P1084-03 | `We start pageout()` | 同号 `src` |
| P1084-04 | 清单 11-72，行 1039–1048 | 同号 `src` |
| P1084-05 | `Listing 11-72` | 同号 `src` |
| P1084-06 | `is_page_cache_freeable importantly ensures` | 同号 `src` |
| P1084-07 | `Returning to pageout()` | 同号 `src` |
| P1084-08 | `We then check to see whether` | 同号 `src` |
| P1084-09 | `If not we cannot write` | 同号 `src` |
| P1084-10a | `Finally we are ready` | 同号 `src`；跨页段落 |

## PDF 物理页 1085

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1085-01b | `and resets the dirty flag` | 同号 `src`；续上页段落 |
| P1085-02 | `See Listing 10-30` | 同号 `src` |
| P1085-03 | `If we are able to writeback` | 同号 `src` |
| P1085-04 | `We handle any write errors` | 同号 `src` |
| P1085-05 | `In this case we return` | 同号 `src` |
| P1085-06 | `See Section 12.2.4` | 同号 `src` |
| P1085-07 | `11.5.12 Reclaim Mapping Removal` | 同号 `src` |
| P1085-08 | `When a folio undergoes reclaim` | 同号 `src` |
| P1085-09 | `In the case of a file-backed folio` | 同号 `src` |
| P1085-10 | `NOTE Mapping is a poor name` | 同号 `src` |
| P1085-11 | `For those instances` | 同号 `src` |
| P1085-12a | 清单 11-73 前段，行 1289–1292 | 同号 `src`；跨页代码 |

## PDF 物理页 1086

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1086-01b | 清单 11-73 后段，行 1298–1383 | 同号 `src`；续上页代码 |
| P1086-02 | `Listing 11-73` | 同号 `src` |
| P1086-03 | `The __remove_mapping() function starts` | 同号 `src` |
| P1086-04a | `After this we perform a vital reference count check` | 同号 `src`；跨页段落；辅助提取误作标题 |

## PDF 物理页 1087

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1087-01b | `the page cache or swap cache` | 同号 `src`；续上页段落 |
| P1087-02 | `We invoke folio_ref_freeze()` | 同号 `src` |
| P1087-03 | `We then double-check` | 同号 `src` |
| P1087-04 | `Next we consider the swap case` | 同号 `src` |
| P1087-05 | `Otherwise, we remove the folio` | 同号 `src` |
| P1087-06 | `If the file system provides a free_folio() hook` | 同号 `src`；辅助提取误作代码 |
| P1087-07 | `We then return` | 同号 `src` |
| P1087-08 | `11.6 Reclaim Throttling` | 同号 `src` |
| P1087-09 | `11.6.1 General Reclaim Throttling` | 同号 `src` |
| P1087-10 | `There are a number of circumstances` | 同号 `src` |
| P1087-11 | `We examine the callers` | 同号 `src` |
| P1087-12 | 图 11-23 原页图像 | 同号 `src`；原页快照 |
| P1087-13 | `Figure 11-23` | 同号 `src` |
| P1087-14 | `In the case of direct reclaim` | 同号 `src` |
| P1087-15a | `Additionally, we consider the case` | 同号 `src`；跨页段落 |

## PDF 物理页 1088

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1088-01b | `is invoked by shrink_zones()` | 同号 `src`；续上页段落 |
| P1088-02 | 清单 11-74，行 3425–3453 | 同号 `src` |
| P1088-03 | `Listing 11-74` | 同号 `src` |
| P1088-04 | `The reclaim throttle mechanism` | 同号 `src` |
| P1088-05 | `NOTE As mentioned elsewhere` | 同号 `src` |
| P1088-06 | `The consider_reclaim_throttle() function` | 同号 `src` |

## PDF 物理页 1089

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1089-01 | `In this function, we are concerned` | 同号 `src`；PDF 原页印作 `2³ or 1/8`，数学含义不一致，照录 |
| P1089-02 | `Otherwise, if no reclaim` | 同号 `src` |
| P1089-03 | `In this instance we specify` | 同号 `src`；辅助提取误作代码 |
| P1089-04 | `We examine the reclaim_throttle() function` | 同号 `src`；辅助提取误作标题 |
| P1089-05a | 清单 11-75 前段，行 1104–1136 | 同号 `src`；跨页代码 |

## PDF 物理页 1090

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1090-01b | 清单 11-75 后段，行 1137–1171 | 同号 `src`；续上页代码 |
| P1090-02 | `Listing 11-75` | 同号 `src` |
| P1090-03 | `In reclaim_throttle() we handle four different cases` | 同号 `src`；辅助提取误作标题 |
| P1090-04 | `VMSCAN_THROTTLE_WRITEBACK Folios under writeback` | 同号 `src`；列表项 |
| P1090-05 | `VMSCAN_THROTTLE_ISOLATED A situation` | 同号 `src`；列表项 |
| P1090-06 | `VMSCAN_THROTTLE_NOPROGRESS Invoked` | 同号 `src`；列表项被辅助提取误拆 |

## PDF 物理页 1091

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1091-01 | `VMSCAN_THROTTLE_CONGESTED Folios marked` | 同号 `src`；列表项 |
| P1091-02 | `The reclaim_throttle() function` | 同号 `src` |
| P1091-03 | `We then determine a series` | 同号 `src` |
| P1091-04 | `We throttle 1/10th` | 同号 `src` |
| P1091-05 | `Finally in VMSCAN_THROTTLE_ISOLATED` | 同号 `src` |
| P1091-06 | `Note that we can be woken up early` | 同号 `src` |
| P1091-07 | `We examine skip_throttle_noprogress()` | 同号 `src`；辅助提取误作代码 |
| P1091-08a | 清单 11-76 前段，行 1071–1090 | 同号 `src`；跨页代码 |

## PDF 物理页 1092

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1092-01b | 清单 11-76 后段，行 1091–1102 | 同号 `src`；续上页代码 |
| P1092-02 | `Listing 11-76` | 同号 `src` |
| P1092-03 | `In skip_throttle_noprogress()` | 同号 `src` |
| P1092-04 | `Then we determine if the write pending` | 同号 `src` |
| P1092-05 | `If it is more` | 同号 `src` |
| P1092-06 | `All of these kind of consideration` | 同号 `src` |
| P1092-07 | `11.6.2 Direct Reclaim Throttling` | 同号 `src` |
| P1092-08 | `When performing direct reclaim` | 同号 `src` |
| P1092-09 | `This is something of a risk` | 同号 `src` |
| P1092-10 | `This is performed by throttle_direct_reclaim()` | 同号 `src` |
| P1092-11a | 清单 11-77 前段，行 3712–3719 | 同号 `src`；跨页代码 |

## PDF 物理页 1093

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1093-01b | 清单 11-77 中段，行 3720–3763 | 同号 `src`；续上页代码 |

## PDF 物理页 1094

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1094-01c | 清单 11-77 后段，行 3764–3773 | 同号 `src`；续上页代码 |
| P1094-02 | `Listing 11-77` | 同号 `src` |
| P1094-03 | `The purpose of throttle_direct_reclaim()` | 同号 `src` |
| P1094-04 | `As with much of the kernel` | 同号 `src` |
| P1094-05 | `We only do so in one particular case` | 同号 `src` |
| P1094-06 | `We start by excluding kernel threads` | 同号 `src` |
| P1094-07 | `Next, if a fatal signal is pending` | 同号 `src` |
| P1094-08 | `Next we loop through each zone` | 同号 `src` |
| P1094-09 | `We consider only ordinary zones` | 同号 `src` |
| P1094-10 | `We check whether a node` | 同号 `src` |
| P1094-11 | `Finally, if we find no zone` | 同号 `src` |
| P1094-12 | `We examine the throttling logic` | 同号 `src` |
| P1094-13a | 清单 11-78 前段，行 3775 | 同号 `src`；跨页代码 |

## PDF 物理页 1095

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1095-01b | 清单 11-78 后段，行 3776–3799 | 同号 `src`；续上页代码 |
| P1095-02 | `Listing 11-78` | 同号 `src` |
| P1095-03 | `The portion of throttle_direct_reclaim()` | 同号 `src` |
| P1095-04 | `If __GFP_FS has not been set` | 同号 `src` |
| P1095-05 | `In this instance, we introduce a timeout` | 同号 `src` |
| P1095-06 | `If this is not the case` | 同号 `src` |
| P1095-07 | `Finally, after throttling` | 同号 `src` |
| P1095-08 | `Otherwise, we simply continue` | 同号 `src` |

## PDF 物理页 1096

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1096-01 | `This wait queue is woken up` | 同号 `src` |
| P1096-02 | `It is also woken in prepare_kswapd_sleep()` | 同号 `src` |
| P1096-03 | `We examine allow_direct_reclaim()` | 同号 `src`；辅助提取误作代码 |
| P1096-04a | 清单 11-79 前段，行 3672–3708 | 同号 `src`；跨页代码 |

## PDF 物理页 1097

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1097-01b | 清单 11-79 后段，行 3709–3710 | 同号 `src`；续上页代码 |
| P1097-02 | `Listing 11-79` | 同号 `src` |
| P1097-03 | `We start allow_direct_reclaim()` | 同号 `src` |
| P1097-04 | `Otherwise, we loop through all the zones` | 同号 `src` |
| P1097-05 | `Finally we accumulate` | 同号 `src` |
| P1097-06 | `If we find ourselves` | 同号 `src` |
| P1097-07 | `Finally we determine` | 同号 `src` |
| P1097-08 | `This indicates that reclaim` | 同号 `src` |
| P1097-09 | `Finally, if we are about to indicate` | 同号 `src`；原书称 `indirect swap`，按原文译出并记疑 |
| P1097-10 | `11.7 Folio Batches` | 同号 `src` |
| P1097-11 | `As each lruvec possesses` | 同号 `src` |
| P1097-12 | `These batches are represented` | 同号 `src` |
| P1097-13a | 清单 11-80 前段，行 74–79 | 同号 `src`；跨页代码 |

## PDF 物理页 1098

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1098-01b | 清单 11-80 后段，行 80–87 | 同号 `src`；续上页代码 |
| P1098-02 | `Listing 11-80` | 同号 `src` |
| P1098-03 | `There are a maximum of PAGEVEC_SIZE` | 同号 `src` |
| P1098-04 | `Examining each field` | 同号 `src` |
| P1098-05 | `nr – Indicates` | 同号 `src`；字段项 |
| P1098-06 | `percpu_pvec_drained – This is a flag` | 同号 `src`；字段项 |
| P1098-07 | `folios – An array` | 同号 `src`；字段项 |
| P1098-08 | `While folio batches can be used independently` | 同号 `src` |
| P1098-09 | `11.7.1 CPU Folio Batches` | 同号 `src` |
| P1098-10 | `Each of the remaining folio batches` | 同号 `src`；辅助提取误作标题 |
| P1098-11a | `struct cpu_fbatches` 前段，行 58–73 | 同号 `src`；跨页代码 |

## PDF 物理页 1099

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1099-01b | 清单 11-81 后段，行 74 | 同号 `src`；续上页代码 |
| P1099-02 | `Listing 11-81` | 同号 `src` |
| P1099-03 | `These maintain a local lock` | 同号 `src` |
| P1099-04 | `11.7.2 LRU Rotation` | 同号 `src` |
| P1099-05 | `A folio batch is maintained for LRU rotation` | 同号 `src` |
| P1099-06 | 清单 11-82，行 49–56 | 同号 `src` |
| P1099-07 | `Listing 11-82` | 同号 `src` |
| P1099-08 | `These maintain a local lock while being accessed` | 同号 `src` |
| P1099-09 | `11.7.3 mlock` | 同号 `src` |
| P1099-10 | `Finally, there is a separate mlock()` | 同号 `src` |
| P1099-11 | 清单 11-83，行 31–38 | 同号 `src` |
| P1099-12 | `Listing 11-83` | 同号 `src` |
| P1099-13 | `This maintains a local lock` | 同号 `src` |

## PDF 物理页 1100

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1100-01 | `Note that this folio batch` | 同号 `src` |
| P1100-02 | `11.7.4 Folio Operations` | 同号 `src` |
| P1100-03 | `Previously we excluded` | 同号 `src` |
| P1100-04 | 图 11-24 原页图像 | 同号 `src`；原页快照 |
| P1100-05 | `Figure 11-24` | 同号 `src` |
| P1100-06 | `These are the functions which actually add` | 同号 `src` |
| P1100-07 | `The folio_batch_move_lru() function` | 同号 `src`；辅助提取误作标题 |
| P1100-08a | 清单 11-84 前段，行 232–243 | 同号 `src`；跨页代码 |

## PDF 物理页 1101

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1101-01b | 清单 11-84 后段，行 244–255 | 同号 `src`；续上页代码 |
| P1101-02 | `Listing 11-84` | 同号 `src` |
| P1101-03 | `The logic is as follows` | 同号 `src` |
| P1101-04 | `For each entry in the folio batch` | 同号 `src` |
| P1101-05 | `(a) Clear the folio LRU flag` | 同号 `src`；列表子项 |
| P1101-06 | `(b) If the specified callback` | 同号 `src`；列表子项 |
| P1101-07 | `(c) Using folio_lruvec_relock_irqsave()` | 同号 `src`；列表子项 |
| P1101-08 | `(d) Invoke the specified callback` | 同号 `src`；列表子项 |
| P1101-09 | `(e) Set the folio LRU flag` | 同号 `src`；列表子项 |
| P1101-10 | `2. Unlock the lruvec` | 同号 `src` |
| P1101-11 | `3. Decrement each folio's reference count` | 同号 `src` |
| P1101-12 | `4. Finally, reset the folio` | 同号 `src` |
| P1101-13 | `folio_batch_move_lru() is only directly invoked` | 同号 `src` |
| P1101-14a | 清单 11-85 前段，行 257–258 | 同号 `src`；跨页代码 |

## PDF 物理页 1102

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1102-01b | 清单 11-85 后段，行 259–264 | 同号 `src`；续上页代码 |
| P1102-02 | `Listing 11-85` | 同号 `src` |
| P1102-03 | `The edge cases in which we always perform drain` | 同号 `src` |
| P1102-04 | `Folios are added to each batch` | 同号 `src` |
| P1102-05 | 清单 11-86，行 116–131 | 同号 `src` |
| P1102-06 | `Listing 11-86` | 同号 `src` |
| P1102-07 | `This determines how much folio batch space` | 同号 `src`；辅助提取误作标题 |
| P1102-08 | 清单 11-87，行 111–114 | 同号 `src` |
| P1102-09 | `Listing 11-87` | 同号 `src` |
| P1102-10 | `This simply subtracts` | 同号 `src` |
| P1102-11a | `Examining each function which invokes` | 同号 `src`；跨页段落 |

## PDF 物理页 1103

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1103-01b | `them, i.e. the usual means` | 同号 `src`；续上页段落 |
| P1103-02 | 图 11-25 原页图像 | 同号 `src`；原页快照 |
| P1103-03 | `Figure 11-25` | 同号 `src` |
| P1103-04 | `All of these other than folio_add_lru()` | 同号 `src` |
| P1103-05 | `11.7.5 Adding Folios to a Batch` | 同号 `src` |
| P1103-06 | `We add folios to a batch` | 同号 `src` |
| P1103-07a | 清单 11-88 前段，行 470–485 | 同号 `src`；跨页代码 |

## PDF 物理页 1104

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1104-01b | 清单 11-88 后段，行 486–492 | 同号 `src`；续上页代码 |
| P1104-02 | `Listing 11-88` | 同号 `src` |
| P1104-03 | `The logic here is straightforward` | 同号 `src` |
| P1104-04 | `folio_add_lru(), as the means` | 同号 `src` |
| P1104-05 | `It is informative then` | 同号 `src` |
| P1104-06 | `For anonymous invocations` | 同号 `src` |

## PDF 物理页 1105

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1105-01 | 图 11-26 原页图像 | 同号 `src`；原页快照 |
| P1105-02 | `Figure 11-26` | 同号 `src` |
| P1105-03 | `Key:` | 同号 `src` |
| P1105-04 | `Denotes the key functions` | 同号 `src`；图例项 |
| P1105-05 | `Denotes folio_add_lru()` | 同号 `src`；图例项 |
| P1105-06 | `Denotes a function that has specific file system` | 同号 `src`；图例项 |

## PDF 物理页 1106

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1106-01 | 图 11-27 原页图像 | 同号 `src`；原页快照 |
| P1106-02 | `Figure 11-27` | 同号 `src` |
| P1106-03 | `Examining lru_add_fn()` | 同号 `src`；辅助提取误作代码 |
| P1106-04a | 清单 11-89 前段，行 192 | 同号 `src`；跨页代码 |

## PDF 物理页 1107

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1107-01b | 清单 11-89 后段，行 193–230 | 同号 `src`；续上页代码 |
| P1107-02 | `Listing 11-89` | 同号 `src` |
| P1107-03 | `The logic is as follows` | 同号 `src` |
| P1107-04 | `Test and clear the PG_unevictable` | 同号 `src`；列表项 |

## PDF 物理页 1108

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1108-01 | `2. Asserts that the folio` | 同号 `src` |
| P1108-02 | `3. Determines whether the folio` | 同号 `src` |
| P1108-03 | `4. If the folio is not evictable` | 同号 `src` |
| P1108-04 | `5. Finally, we perform` | 同号 `src` |
| P1108-05 | `11.7.6 Folio Activation` | 同号 `src` |
| P1108-06 | `Examining folio_activate()` | 同号 `src`；辅助提取误作代码 |
| P1108-07 | 清单 11-90，行 369–381 | 同号 `src` |
| P1108-08 | `Listing 11-90` | 同号 `src` |
| P1108-09 | `This function is called when a folio` | 同号 `src` |
| P1108-10 | `Examining folio_activate_fn()` | 同号 `src`；辅助提取误作标题 |
| P1108-11a | 清单 11-91 前段，行 344–351 | 同号 `src`；跨页代码 |

## PDF 物理页 1109

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1109-01b | 清单 11-91 后段，行 352–358 | 同号 `src`；续上页代码 |
| P1109-02 | `Listing 11-91` | 同号 `src` |
| P1109-03 | `We start by checking again` | 同号 `src` |
| P1109-04 | `We then simply remove` | 同号 `src` |
| P1109-05 | `We additionally mark the event` | 同号 `src`；辅助提取误作标题 |
| P1109-06 | `folio_activate() is invoked only` | 同号 `src` |
| P1109-07 | `11.7.7 Folio Rotation` | 同号 `src` |
| P1109-08 | `We examine folio_rotate_reclaimable()` | 同号 `src`；辅助提取误作代码 |
| P1109-09a | 清单 11-92，行 276–296 | 同号 `src` |

## PDF 物理页 1110

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1110-01 | `Listing 11-92` | 同号 `src` |
| P1110-02 | `This function is called in folio_end_writeback()` | 同号 `src` |
| P1110-03 | 清单 11-93，行 1599–1627 | 同号 `src` |
| P1110-04 | `Listing 11-93` | 同号 `src` |
| P1110-05 | `The folio may not currently` | 同号 `src` |
| P1110-06 | `Note that folio_rotate_reclaimable() asserts` | 同号 `src` |
| P1110-07 | `It, as usual, increments` | 同号 `src`；原文称加入 `activation batch`，与轮转上下文不一致，照录 |
| P1110-08 | `Examining lru_move_tail_fn()` | 同号 `src`；辅助提取误作代码 |
| P1110-09a | 清单 11-94 前段，行 266–273 | 同号 `src`；跨页代码 |

## PDF 物理页 1111

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1111-01b | 清单 11-94 后段，行 274 | 同号 `src`；续上页代码 |
| P1111-02 | `Listing 11-94` | 同号 `src` |
| P1111-03 | `We reassert the unevictable test` | 同号 `src` |
| P1111-04 | `11.7.8 Folio Deactivation` | 同号 `src` |
| P1111-05 | `Examining deactivate_page()` | 同号 `src`；辅助提取误作代码 |
| P1111-06 | 清单 11-95，行 679–701 | 同号 `src` |
| P1111-07 | `Listing 11-95` | 同号 `src` |
| P1111-08 | `This asserts that the folio is on an LRU` | 同号 `src` |
| P1111-09 | `Examining lru_deactivate_fn()` | 同号 `src`；辅助提取误作代码 |
| P1111-10a | 清单 11-96 前段，行 576–578 | 同号 `src`；跨页代码 |

## PDF 物理页 1112

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1112-01b | 清单 11-96 后段，行 579–590 | 同号 `src`；续上页代码 |
| P1112-02 | `Listing 11-96` | 同号 `src` |
| P1112-03 | `This asserts that the folio is still active` | 同号 `src` |
| P1112-04 | `This is used by the DAMON monitoring tool` | 同号 `src` |
| P1112-05 | `11.7.9 File Folio Deactivation` | 同号 `src` |
| P1112-06 | `Examining deactivate_file_folio()` | 同号 `src`；辅助提取误作代码 |
| P1112-07a | 清单 11-97 前段，行 654–674 | 同号 `src`；跨页代码 |

## PDF 物理页 1113

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1113-01b | 清单 11-97 后段，行 675–677 | 同号 `src`；续上页代码 |
| P1113-02 | `Listing 11-97` | 同号 `src` |
| P1113-03 | `Note that we do not make assertions` | 同号 `src` |
| P1113-04 | `Examining lru_deactivate_file_fn()` | 同号 `src`；辅助提取误作代码 |
| P1113-05a | 清单 11-98 前段，行 514–550 | 同号 `src`；跨页代码 |

## PDF 物理页 1114

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1114-01b | 清单 11-98 后段，行 551–574 | 同号 `src`；续上页代码 |
| P1114-02 | `Listing 11-98` | 同号 `src` |
| P1114-03 | `This function is fairly meaty` | 同号 `src` |
| P1114-04 | `We then remove the folio` | 同号 `src` |
| P1114-05 | `The only function which invokes` | 同号 `src` |
| P1114-06 | `11.7.10 Folio Lazy Free` | 同号 `src` |
| P1114-07 | `Examining mark_page_lazyfree()` | 同号 `src`；辅助提取误作代码 |
| P1114-08a | 清单 11-99 前段，行 703 | 同号 `src`；跨页代码 |

## PDF 物理页 1115

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1115-01b | 清单 11-99 后段，行 704–725 | 同号 `src`；续上页代码 |
| P1115-02 | `Listing 11-99` | 同号 `src` |
| P1115-03 | `This performs a great number of tests` | 同号 `src` |
| P1115-04 | `This function is used` | 同号 `src`；原文惰性释放却称 `MADV_DONTNEED`，与前述 `MADV_FREE` 不一致，照录 |
| P1115-05 | `Examining lru_lazyfree_fn()` | 同号 `src`；辅助提取误作代码 |
| P1115-06a | 清单 11-100 前段，行 592–601 | 同号 `src`；跨页代码 |

## PDF 物理页 1116

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1116-01b | 清单 11-100 后段，行 602–613 | 同号 `src`；续上页代码 |
| P1116-02 | `Listing 11-100` | 同号 `src` |
| P1116-03 | `This reasserts, under lruvec lock` | 同号 `src` |
| P1116-04 | `The folio is then removed` | 同号 `src` |
| P1116-05 | `The lazy free folios are checked` | 同号 `src` |
| P1116-06 | `11.7.11 mlock Folio Batch` | 同号 `src` |
| P1116-07 | `The mlock() logic maintains` | 同号 `src`；原书称不存在不可逐出 LRU 链表，与前文有出入，照录 |
| P1116-08 | `Note that this logic uses` | 同号 `src` |
| P1116-09 | `The functions __mlock_page()` | 同号 `src`；辅助提取误作代码 |
| P1116-10 | `These perform the actual lruvec operations` | 同号 `src` |
| P1116-11a | 清单 11-101 前段，行 61–67 | 同号 `src`；跨页代码 |

## PDF 物理页 1117

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1117-01b | 清单 11-101 后段，行 68–101 | 同号 `src`；续上页代码 |
| P1117-02 | `Listing 11-101` | 同号 `src` |
| P1117-03 | `The logic is` | 同号 `src` |
| P1117-04 | `1. Assert that the folio is on an LRU` | 同号 `src`；列表项 |
| P1117-05 | `2. Obtain the lruvec` | 同号 `src`；列表项 |
| P1117-06 | `3. Check whether the page is evictable` | 同号 `src`；列表项 |

## PDF 物理页 1118

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1118-01 | `(a) We handle an edge case` | 同号 `src`；列表子项 |
| P1118-02 | `4. If the page was already marked unevictable` | 同号 `src` |
| P1118-03 | `5. We hit the normal case` | 同号 `src` |
| P1118-04 | `6. Finally, we set the LRU` | 同号 `src` |
| P1118-05 | `__mlock_new_page() is invoked` | 同号 `src` |
| P1118-06 | 清单 11-102，行 103–120 | 同号 `src` |
| P1118-07 | `Listing 11-102` | 同号 `src` |
| P1118-08 | `Finally, __munlock_page()` | 同号 `src` |
| P1118-09 | `These functions all interact` | 同号 `src` |
| P1118-10a | 清单 11-103 前段，行 179–180 | 同号 `src`；跨页代码 |

## PDF 物理页 1119

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1119-01b | 清单 11-103 后段，行 181–211 | 同号 `src`；续上页代码 |
| P1119-02 | `Listing 11-103` | 同号 `src` |
| P1119-03 | `The lower two bits` | 同号 `src` |
| P1119-04 | `This function invokes the individual drain functions` | 同号 `src` |
| P1119-05 | `The functions which ultimately invoke` | 同号 `src`；辅助提取误作标题 |
| P1119-06a | 清单 11-104 前段，行 239–242 | 同号 `src`；跨页代码 |

## PDF 物理页 1120

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1120-01b | 清单 11-104 后段，行 243–262 | 同号 `src`；续上页代码 |
| P1120-02 | `Listing 11-104` | 同号 `src` |
| P1120-03 | 清单 11-105，行 264–284 | 同号 `src` |
| P1120-04 | `Listing 11-105` | 同号 `src` |
| P1120-05a | 清单 11-106 前段，行 286 | 同号 `src`；跨页代码 |

## PDF 物理页 1121

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1121-01b | 清单 11-106 后段，行 287–306 | 同号 `src`；续上页代码 |
| P1121-02 | `Listing 11-106` | 同号 `src` |
| P1121-03 | `Each of these functions perform similar operations` | 同号 `src`；原书将清除 `PG_mlocked` 概括为共同动作，但清单 11-106 注释说明须推迟至 `__munlock_page()`，照录 |
| P1121-04 | `One thing that differs here` | 同号 `src`；原文称 `LRU_NEW`，前文代码是 `NEW_PAGE`，照录 |
| P1121-05 | `11.7.12 Folio Batch Drain` | 同号 `src` |
| P1121-06 | `When folio batches are drained` | 同号 `src` |
| P1121-07 | `Drains can occur individually` | 同号 `src` |
| P1121-08 | `The key function for performing` | 同号 `src` |
| P1121-09a | 清单 11-107 前段，行 615–616 | 同号 `src`；跨页代码 |

## PDF 物理页 1122

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1122-01b | 清单 11-107 后段，行 617–652 | 同号 `src`；续上页代码 |
| P1122-02 | `Listing 11-107` | 同号 `src` |
| P1122-03 | `Note that data_race()` | 同号 `src` |
| P1122-04 | `This invokes folio_batch_move_lru()` | 同号 `src`；辅助提取误作标题 |
| P1122-05 | `Folio addition via lru_add_fn()` | 同号 `src`；列表项 |
| P1122-06 | `Folio reclaimable rotation via lru_move_tail_fn()` | 同号 `src`；列表项 |
| P1122-07 | `Folio file deactivation` | 同号 `src`；列表项 |
| P1122-08 | `Folio deactivation via lru_deactivate_fn()` | 同号 `src`；列表项 |

## PDF 物理页 1123

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1123-01 | `Folio lazy free via lru_lazyfree_fn()` | 同号 `src`；列表项 |
| P1123-02 | `Folio activation via folio_activate_drain()` | 同号 `src`；列表项 |
| P1123-03 | `mlock() folios are drained separately` | 同号 `src` |
| P1123-04 | 清单 11-108，行 213–222 | 同号 `src` |
| P1123-05 | `Listing 11-108` | 同号 `src` |
| P1123-06 | 清单 11-109，行 224–232 | 同号 `src` |
| P1123-07 | `Listing 11-109` | 同号 `src` |
| P1123-08 | `Both of these invoke mlock_pagevec()` | 同号 `src` |
| P1123-09 | 清单 11-110，行 727–733 | 同号 `src` |
| P1123-10 | `Listing 11-110` | 同号 `src` |
| P1123-11 | `This is the key drain function` | 同号 `src` |

## PDF 物理页 1124

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1124-01 | `The function lru_add_and_bh_lrus_drain()` | 同号 `src` |
| P1124-02 | 清单 11-111，行 735–748 | 同号 `src` |
| P1124-03 | `Listing 11-111` | 同号 `src` |
| P1124-04 | `This function is invoked by lru_add_drain_per_cpu()` | 同号 `src` |
| P1124-05 | `Finally, there is lru_add_drain_cpu_zone()` | 同号 `src` |
| P1124-06 | 清单 11-112，行 750–757 | 同号 `src` |
| P1124-07 | `Listing 11-112` | 同号 `src` |
| P1124-08 | `The key difference here` | 同号 `src` |
| P1124-09 | `So far we've covered` | 同号 `src` |
| P1124-10 | `Examining this function` | 同号 `src`；辅助提取误作标题 |
| P1124-11a | 清单 11-113 前段，行 783–787 | 同号 `src`；跨页代码 |

## PDF 物理页 1125

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1125-01b | 清单 11-113 后段，行 788–879 | 同号 `src`；续上页代码 |
| P1125-02 | `Listing 11-113` | 同号 `src` |
| P1125-03 | `This uses the lru_add_drain_work work queue` | 同号 `src` |
| P1125-04 | `This function determines whether` | 同号 `src`；辅助提取误作标题 |
| P1125-05 | 清单 11-114，行 768–781 | 同号 `src` |
| P1125-06 | `Listing 11-114` | 同号 `src` |
| P1125-07 | `*. Work queues are out of scope` | 同号 `src`；脚注 |

## PDF 物理页 1126

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1126-01 | `This checks to see if any batch` | 同号 `src` |
| P1126-02 | `__lru_add_drain_all() is invoked` | 同号 `src` |
| P1126-03 | `This function is used to disable folio batching` | 同号 `src` |
| P1126-04 | `lru_cache_disable() is paired` | 同号 `src`；原文称 `lru_cache_enable()` 递增 `lru_disable_count`，与重新启用语义疑相反，照录 |
| P1126-05 | 清单 11-115，行 894–924 | 同号 `src` |
| P1126-06 | `Listing 11-115` | 同号 `src` |

## PDF 物理页 1127

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1127-01 | `Putting the synchronisation work to one side` | 同号 `src` |
| P1127-02 | `The LRU cache is disabled` | 同号 `src` |
