# 第七章原文对应表

PDF 为源文；`work/pages/` 仅作为提取辅助。章号与标题在译文合并展示，两个源单元均保留编号。图示保留原页快照。

## PDF 物理页 450

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0450-01 | `7` | 与 P0450-02 合并显示 |
| P0450-02 | `REVERSE MAPPINGS` | 与 P0450-01 合并显示；提取标题断词 |
| P0450-03 | `When we try to reclaim or migrate memory` | 同号 `src` |
| P0450-04 | `A key operation within the kernel` | 同号 `src` |
| P0450-05 | `VMAs are ephemeral by nature` | 同号 `src` |

## PDF 物理页 451

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0451-01 | `7.0.1 Anonymous reverse mappings` | 同号 `src` |
| P0451-02 | `This is a confusing topic` | 同号 `src` |
| P0451-03 | `How about each folio maintaining a list` | 同号 `src` |
| P0451-04 | `We must therefore maintain an intermediary object` | 同号 `src` |
| P0451-05 | `Firstly let’s examine how a newly initialised` | 同号 `src` |
| P0451-06 | `Denotes that B is a member of a list` | 同号 `src`；图例 |
| P0451-07 | `Denotes that B is a node in a red/black tree` | 同号 `src`；图例 |
| P0451-08 | Figure 7-1 object labels and links | 同号 `src`；保留原页快照 |
| P0451-09 | `Figure 7-1: Initial struct anon_vma state` | 同号 `src` |

## PDF 物理页 452

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0452-01 | `It’s important to note that a newly initialised VMA` | 同号 `src` |
| P0452-02 | `The struct anon_vma_chain (AVC) object sits between` | 同号 `src` |
| P0452-03 | `We maintain an interval tree` | 同号 `src` |
| P0452-04 | `This is critical, as after a VMA split` | 同号 `src` |
| P0452-05 | `Each anon_vma maintains pointers to parent and root` | 同号 `src` |
| P0452-06 | `The number of anon_vma objects whose parent` | 同号 `src` |
| P0452-07 | `Each VMA backed by anonymous memory points` | 同号 `src` |
| P0452-08 | `The root and parent fields are initialised` | 同号 `src` |
| P0452-09 | `An interval tree is a red/black search tree` | 同号 `src`；脚注 |
| P0452-10 | `The virtual page offset of a folio` | 同号 `src`；脚注 |

## PDF 物理页 453

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0453-01 | Figure 7-2 object labels and links | 同号 `src`；保留原页快照 |
| P0453-02 | `Figure 7-2: Forked struct anon_vma` | 同号 `src` |
| P0453-03 | `After the process forks we have two sets` | 同号 `src` |
| P0453-04 | `In order to manage these two sets` | 同号 `src` |
| P0453-05 | `Since the child process’s VMA can reference` | 同号 `src` |
| P0453-06 | `However, once a folio is copied` | 同号 `src` |
| P0453-07 | `The above demonstrates that we must maintain` | 同号 `src` |

## PDF 物理页 454

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0454-01 | `Since no node can exist in more than one tree` | 同号 `src` |
| P0454-02 | `In order to achieve this we introduce` | 同号 `src` |
| P0454-03 | `Note that the interval tree entries` | 同号 `src` |
| P0454-04 | `Another means by which reverse mapping manipulations` | 同号 `src` |
| P0454-05 | `Consider a series of folios` | 同号 `src` |
| P0454-06 | `This is where the interval tree structure` | 同号 `src` |
| P0454-07 | `To see why, consider what make up` | 同号 `src`；脚注 |

## PDF 物理页 455

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0455-01 | Figure 7-3 object labels and links | 同号 `src`；保留原页快照 |
| P0455-02 | `Figure 7-3: struct anon_vma state after VMA split` | 同号 `src` |
| P0455-03 | `Here we simply create a new anon_vma_chain` | 同号 `src` |
| P0455-04 | `Again, the AVC object represents` | 同号 `src` |
| P0455-05 | `Something worth noting here` | 同号 `src` |
| P0455-06 | `A VMA of a forked child process` | 同号 `src` |
| P0455-07 | `We will return to this shortly` | 同号 `src` |
| P0455-08 | `Let’s examine what happens after figure 7-3` | 同号 `src` |

## PDF 物理页 456

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0456-01 | Figure 7-4 object labels and links | 同号 `src`；保留原页快照 |
| P0456-02 | `Figure 7-4: struct anon_vma state after split VMAs merged` | 同号 `src` |
| P0456-03 | `As you can see, this is identical to figure 7-1` | 同号 `src` |
| P0456-04 | `What about the merge of two separate VMAs` | 同号 `src`；原文 `is_mergeable_anon_vma())` 多一个括号，按可核实含义译 |

## PDF 物理页 457

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0457-01 | Figure 7-5 object labels and links | 同号 `src`；保留原页快照 |
| P0457-02 | `Figure 7-5: VMAs with separate struct anon_vmas` | 同号 `src` |
| P0457-03 | `7.0.2 Key points` | 同号 `src` |
| P0457-04 | `Since this is such a complicated` | 同号 `src` |
| P0457-05 | `The purpose of a reverse mapping` | 同号 `src` |
| P0457-06 | `Each struct anon_vma object simply represents` | 同号 `src` |
| P0457-07 | `A struct anon_vma_chain (AVC) object` | 同号 `src` |
| P0457-08 | `There exists one and only one AVC object` | 同号 `src` |
| P0457-09 | `Each AVC connects in both directions` | 同号 `src` |
| P0457-10 | `Each anon_vma object can reference` | 同号 `src` |
| P0457-11 | `We determine which VMA belongs to which folio` | 同号 `src`；跨页续 P0458-01 |

## PDF 物理页 458

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0458-01 | `anon_vma’s rb_root field` | 同号 `src`；续 P0457-11 |
| P0458-02 | `The whole reason for this complexity` | 同号 `src` |
| P0458-03 | `If a VMA has more than one entry` | 同号 `src` |
| P0458-04 | `The fact that forking exists` | 同号 `src` |
| P0458-05 | `The fact that VMAs can be split` | 同号 `src` |
| P0458-06 | `anon_vma objects themselves exist in a tree` | 同号 `src` |
| P0458-07 | `Looking up VMAs from the reverse mapping` | 同号 `src` |
| P0458-08 | `7.0.3 File reverse mappings` | 同号 `src` |
| P0458-09 | `We touch on the page cache in Chapter ??` | 同号 `src`；原书占位符保留 |
| P0458-10 | `Life is substantially easier for shared file-backed` | 同号 `src` |
| P0458-11 | `The page cache equivalent of the anon_vma` | 同号 `src` |
| P0458-12 | `Similar to anonymous reverse mappings` | 同号 `src` |
| P0458-13 | `Obtaining VMAs that may map a cache entry` | 同号 `src`；跨页续 P0459-01 |

## PDF 物理页 459

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0459-01 | `within each VMA’s shared.rb union field` | 同号 `src`；续 P0458-13 |
| P0459-02 | `Figure 7-6: Page cache-backed reverse mapping` | 同号 `src` |
| P0459-03 | Figure 7-6 object labels and links | 同号 `src`；保留原页快照 |
| P0459-04 | `Each page cache-backed folio provides` | 同号 `src` |
| P0459-05 | `Each address_space has an i_mmap field` | 同号 `src` |
| P0459-06 | `File-backed VMAs can split and merge` | 同号 `src` |
| P0459-07 | `Separate VMAs within the same process` | 同号 `src` |
| P0459-08 | `Forked shared file mappings continue` | 同号 `src` |
| P0459-09 | `An interesting thing to note` | 同号 `src` |

## PDF 物理页 460

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0460-01 | `This permits the efficient lookup of folios` | 同号 `src` |
| P0460-02 | `Being able to reference folios from a struct address_space` | 同号 `src` |
| P0460-03 | `An awkward edge case is a privately mapped` | 同号 `src` |
| P0460-04 | `These are strange beasts` | 同号 `src` |
| P0460-05 | `When file-mapped pages are truncated` | 同号 `src` |
| P0460-06 | `This means that MAP_PRIVATE file mappings` | 同号 `src` |
| P0460-07 | `For more details on the address_space type` | 同号 `src` |
| P0460-08 | `7.0.4 Anonymous reverse mapping types` | 同号 `src` |
| P0460-09 | `7.0.4.1 Relevant VMA fields` | 同号 `src` |
| P0460-10 | `After that whirlwind tour through reverse mapping` | 同号 `src` |
| P0460-11 | Listing 7-1, lines 403–461 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 461

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0461-01 | Listing 7-1, lines 462–483 | 同号 `src`；代码原文 |
| P0461-02 | `Listing 7-1: include/linux/mm_types.h` | 同号 `src` |
| P0461-03 | `Examining each field` | 同号 `src`；提取器误标标题 |
| P0461-04 | `anon_vma_chain – This heads the list` | 同号 `src`；提取器误标标题 |
| P0461-05 | `anon_vma – This points` | 同号 `src` |
| P0461-06 | `7.0.4.2 struct anon_vma` | 同号 `src` |
| P0461-07 | `And now examining struct anon_vma` | 同号 `src` |
| P0461-08 | Listing 7-2, lines 17–44 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 462

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0462-01 | Listing 7-2, lines 45–67 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0462-02 | `Listing 7-2: include/linux/rmap.h` | 同号 `src` |
| P0462-03 | `Examining each field` | 同号 `src`；提取器误标标题 |
| P0462-04 | `root – This points` | 同号 `src` |
| P0462-05 | `rwsem – A read/write semaphore` | 同号 `src` |
| P0462-06 | `refcount – An atomic reference count` | 同号 `src`；跨页续 P0463-01 |

## PDF 物理页 463

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0463-01 | `__put_anon_vma()` | 同号 `src`；续 P0462-06；提取器误标标题 |
| P0463-02 | `num_children – Counts` | 同号 `src` |
| P0463-03 | `num_active_vmas – Counts` | 同号 `src` |
| P0463-04 | `parent – Points` | 同号 `src` |
| P0463-05 | `rb_root – The root` | 同号 `src` |
| P0463-06 | `7.0.4.3 struct anon_vma_chain` | 同号 `src` |
| P0463-07 | `Examining the struct anon_vma_chain object` | 同号 `src` |
| P0463-08 | Listing 7-3, lines 69–85 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |
| P0463-09 | `mremap() retains the original virtual page offsets` | 同号 `src`；脚注 |

## PDF 物理页 464

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0464-01 | Listing 7-3, lines 86–91 | 同号 `src`；代码原文 |
| P0464-02 | `Listing 7-3: include/linux/rmap.h` | 同号 `src` |
| P0464-03 | `Examining each field` | 同号 `src` |
| P0464-04 | `vma – This is the struct vm_area_struct` | 同号 `src` |
| P0464-05 | `anon_vma – The struct anon_vma object` | 同号 `src` |
| P0464-06 | `same_vma – The struct list_head object` | 同号 `src` |
| P0464-07 | `rb – The node` | 同号 `src` |
| P0464-08 | `rb_subtree_last – Stores the largest` | 同号 `src` |
| P0464-09 | `cached_vma_start – Used` | 同号 `src` |
| P0464-10 | `cached_vma_last – Used` | 同号 `src` |
| P0464-11 | `7.0.5 Anonymous reverse mapping initialisation` | 同号 `src` |
| P0464-12 | `Now we have examined how reverse mappings function` | 同号 `src` |
| P0464-13 | `Each struct vm_area_struct (VMA) references` | 同号 `src` |
| P0464-14 | `The initial setup of the anon_vma objects` | 同号 `src` |
| P0464-15 | Listing 7-4, line 154 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 465

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0465-01 | Listing 7-4, lines 155–160 | 同号 `src`；代码原文 |
| P0465-02 | `Listing 7-4: include/linux/rmap.h` | 同号 `src` |
| P0465-03 | `This is invoked unconditionally` | 同号 `src` |
| P0465-04 | Listing 7-5, lines 159–194 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 466

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0466-01 | Listing 7-5, lines 195–233 | 同号 `src`；代码原文 |
| P0466-02 | `Listing 7-5: mm/rmap.c: __anon_vma_prepare()` | 同号 `src` |
| P0466-03 | `There is a lot to unpack here` | 同号 `src` |
| P0466-04 | `We start by allocating the struct anon_vma_chain` | 同号 `src`；跨页续 P0467-01 |

## PDF 物理页 467

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0467-01 | `VMA does not have a anon_vma` | 同号 `src`；续 P0466-04 |
| P0467-02 | `However in any case we absolutely do need` | 同号 `src` |
| P0467-03 | Listing 7-6, lines 139–142 | 同号 `src`；代码原文 |
| P0467-04 | `Listing 7-6: mm/rmap.c` | 同号 `src` |
| P0467-05 | `The actual allocation is performed` | 同号 `src` |
| P0467-06 | `In this case, we template objects` | 同号 `src`；提取器误标标题 |
| P0467-07 | `We free anon_vma_chain objects` | 同号 `src`；提取器误置代码围栏 |
| P0467-08 | Listing 7-7, lines 144–147 | 同号 `src`；代码原文 |
| P0467-09 | `Listing 7-7: mm/rmap.c` | 同号 `src` |
| P0467-10 | `Which simply invokes the standard slab free` | 同号 `src` |
| P0467-11 | Listing 7-8, lines 89–105 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 468

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0468-01 | Listing 7-8, lines 106–107 | 同号 `src`；代码原文 |
| P0468-02 | `Listing 7-8: mm/rmap.c` | 同号 `src` |
| P0468-03 | `Again, we use kmem_cache_alloc()` | 同号 `src` |
| P0468-04 | Listing 7-9, lines 450–457 | 同号 `src`；代码原文 |
| P0468-05 | `Listing 7-9: mm/rmap.c` | 同号 `src` |
| P0468-06 | `So taking into account this` | 同号 `src` |
| P0468-07 | `root – Set to point to itself` | 同号 `src` |
| P0468-08 | `rwsem – Initialised` | 同号 `src` |
| P0468-09 | `refcount – When allocated within the cache` | 同号 `src` |
| P0468-10 | `num_children – We initially set` | 同号 `src` |
| P0468-11 | `num_active_vmas – Equally set` | 同号 `src` |
| P0468-12 | `parent – Similar to root` | 同号 `src` |
| P0468-13 | `rb_root – This is initialised` | 同号 `src` |

## PDF 物理页 469

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0469-01 | `7.0.6 Reusing adjacent VMA’s anon_vma objects` | 同号 `src` |
| P0469-02 | `Returning to __anon_vma_prepare()` | 同号 `src` |
| P0469-03 | `We could in theory merge other compatible` | 同号 `src` |
| P0469-04 | `We therefore do attempt to do so` | 同号 `src`；原文指代疑有歧义，按相邻对象复用译 |
| P0469-05 | Listing 7-10, lines 1268–1298 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 470

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0470-01 | Listing 7-10, lines 1299–1302 | 同号 `src`；代码原文 |
| P0470-02 | `Listing 7-10: mm/mmap.c` | 同号 `src` |
| P0470-03 | `This simply attempts to determine` | 同号 `src` |
| P0470-04 | `We test what constitutes an anon_vma-mergeable VMA` | 同号 `src`；提取器误标标题 |
| P0470-05 | Listing 7-11, lines 1235–1266 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0470-06 | `Listing 7-11: mm/mmap.c` | 同号 `src` |

## PDF 物理页 471

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0471-01 | `The fundamental check is performed via anon_vma_compatible()` | 同号 `src` |
| P0471-02 | Listing 7-12, lines 1213–1233 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0471-03 | `Listing 7-12: mm/mmap.c` | 同号 `src` |
| P0471-04 | `In aggregate, reusable_anon_vma()` | 同号 `src` |
| P0471-05 | `The end of A’s virtual mapping` | 同号 `src`；提取器误标标题 |
| P0471-06 | `The NUMA memory policy` | 同号 `src` |
| P0471-07 | `Both A and B must have equivalent vm_file` | 同号 `src` |

## PDF 物理页 472

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0472-01 | `Both A and B’s VMA flags must be identical` | 同号 `src` |
| P0472-02 | `The vm_pgoff of the latter VMA` | 同号 `src` |
| P0472-03 | `The adjacent VMA which already maps` | 同号 `src` |
| P0472-04 | `Looking more closely at this final requirement` | 同号 `src` |
| P0472-05 | `This establishes the invariant` | 同号 `src` |
| P0472-06 | `Since the kernel already establishes` | 同号 `src` |
| P0472-07 | `If we didn’t have this criteria` | 同号 `src` |
| P0472-08 | `Note that there is one other place` | 同号 `src` |
| P0472-09 | `7.0.7 Connecting anon_vma objects` | 同号 `src` |
| P0472-10 | `We connect a struct anon_vma object` | 同号 `src`；提取器误置代码围栏 |
| P0472-11 | Listing 7-13, lines 149–153 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 473

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0473-01 | Listing 7-13, lines 154–157 | 同号 `src`；代码原文 |
| P0473-02 | `Listing 7-13: mm/rmap.c` | 同号 `src` |
| P0473-03 | `This is a convenience function` | 同号 `src` |
| P0473-04 | `Note that __anon_vma_prepare() invokes this` | 同号 `src` |
| P0473-05 | `7.0.8 Cloning anon_vma objects` | 同号 `src` |
| P0473-06 | `It might seem surprising` | 同号 `src` |
| P0473-07 | `However, the more you think about it` | 同号 `src` |
| P0473-08 | `On splitting a VMA` | 同号 `src` |
| P0473-09 | `This clone operation is performed` | 同号 `src`；提取器误标标题 |
| P0473-10 | Listing 7-14, lines 261–279 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 474

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0474-01 | Listing 7-14, lines 280–324 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 475

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0475-01 | Listing 7-14, lines 325–326 | 同号 `src`；代码原文 |
| P0475-02 | `Listing 7-14: mm/rmap.c` | 同号 `src` |
| P0475-03 | `This takes an existing struct vm_area_struct` | 同号 `src` |
| P0475-04 | `Over the course of the iteration` | 同号 `src` |
| P0475-05 | `If this function is called when forking` | 同号 `src` |
| P0475-06 | `If the clone operation is not caused by a fault` | 同号 `src`；原文 `fault` 疑似应为 `fork`，照录待复核 |
| P0475-07 | `anon_vma_clone() is used by __vma_adjust()` | 同号 `src` |
| P0475-08 | `7.0.9 Reusing anon_vma objects on fork` | 同号 `src` |
| P0475-09 | `Similar to __anon_vma_prepare()` | 同号 `src` |
| P0475-10 | `We first determine that this is a fork` | 同号 `src` |
| P0475-11 | `A source anon_vma is present` | 同号 `src` |
| P0475-12 | `It has one or no children` | 同号 `src` |
| P0475-13 | `Vitally – it has num_active_vmas` | 同号 `src` |
| P0475-14 | `Under what circumstances does this occur` | 同号 `src` |
| P0475-15 | `In reverse order because newer` | 同号 `src`；脚注 |

## PDF 物理页 476

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0476-01 | `7.0.10 Forking anon_vma objects` | 同号 `src` |
| P0476-02 | `Forking is one of the key operations` | 同号 `src` |
| P0476-03 | `When forking a process, dup_mmap()` | 同号 `src` |
| P0476-04 | Listing 7-15, lines 328–366 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 477

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0477-01 | Listing 7-15, lines 367–393 | 同号 `src`；代码原文 |
| P0477-02 | `Listing 7-15: mm/rmap.c` | 同号 `src` |
| P0477-03 | `This firstly checks whether the existing VMA` | 同号 `src` |
| P0477-04 | `Otherwise, the function` | 同号 `src`；提取器误标标题 |
| P0477-05 | `Invokes the above described anon_vma_clone()` | 同号 `src`；提取器误标标题 |
| P0477-06 | `Checks whether it reused an anon_vma` | 同号 `src`；提取器误标标题 |
| P0477-07 | `If not, allocates a new one` | 同号 `src`；提取器误置代码围栏 |
| P0477-08 | `Determines the new anon_vma’s root` | 同号 `src` |
| P0477-09 | `Points this VMA at the newly allocated` | 同号 `src` |
| P0477-10 | `When a page is un-CoW’d in do_wp_page()` | 同号 `src`；跨页续 P0478-01 |

## PDF 物理页 478

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0478-01 | `page_move_anon_rmap()` | 同号 `src`；续 P0477-10 |
| P0478-02 | `Note that any existing shared folios` | 同号 `src` |
| P0478-03 | `Important – The fact that an anon_vma` | 同号 `src` |
| P0478-04 | `The purpose of the reverse mapping` | 同号 `src` |
| P0478-05 | `7.0.11 VMA split and merge` | 同号 `src` |
| P0478-06 | `There are two functions in which an anon_vma clone occurs` | 同号 `src` |
| P0478-07 | `The former clones only if` | 同号 `src` |
| P0478-08 | `The latter clones in all cases` | 同号 `src` |
| P0478-09 | `However, what needs to be clarified` | 同号 `src` |
| P0478-10 | `The answer is that this is performed in __vma_adjust()` | 同号 `src` |
| P0478-11 | Listing 7-16, lines 456–468 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 479

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0479-01 | Listing 7-16, lines 469–477 | 同号 `src`；代码原文 |
| P0479-02 | `Listing 7-16: mm/mmap.c` | 同号 `src` |
| P0479-03 | `This simply rips through all struct anon_vma` | 同号 `src` |
| P0479-04 | Listing 7-17, lines 479–486 | 同号 `src`；代码原文 |
| P0479-05 | `Listing 7-17: mm/mmap.c` | 同号 `src` |
| P0479-06 | `Another task performed in __vma_adjust()` | 同号 `src` |
| P0479-07 | Listing 7-18, lines 162–167 | 同号 `src`；代码原文 |
| P0479-08 | `Listing 7-18: include/linux/rmap.h` | 同号 `src` |
| P0479-09 | `The removal of the absorbed VMA’s` | 同号 `src`；提取器误标标题 |
| P0479-10 | `The actual merge itself is performed by vma_merge()` | 同号 `src` |
| P0479-11 | Listing 7-19, line 1015 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 480

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0480-01 | Listing 7-19, lines 1016–1027 | 同号 `src`；代码原文 |
| P0480-02 | `Listing 7-19: mm/mmap.c` | 同号 `src` |
| P0480-03 | `If both VMAs possess anon_vma objects` | 同号 `src` |
| P0480-04 | `If either lacks an anon_vma` | 同号 `src` |
| P0480-05 | `Note that the check on whether vma is NULL` | 同号 `src` |
| P0480-06 | `7.0.12 Folio anon_vma operations` | 同号 `src` |
| P0480-07 | `The principle means by which a folio is linked` | 同号 `src` |
| P0480-08 | Listing 7-20, lines 1249–1265 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 481

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0481-01 | Listing 7-20, lines 1266–1283 | 同号 `src`；代码原文 |
| P0481-02 | `Listing 7-20: mm/rmap.c` | 同号 `src` |
| P0481-03 | `This sets the PG_swapbacked folio flag` | 同号 `src` |
| P0481-04 | `Finally the actual assignment to the struct anon_vma` | 同号 `src` |
| P0481-05 | `This function is invoked by all the usual` | 同号 `src` |
| P0481-06 | `The function is also refrence dby` | 同号 `src`；原书疑似拼写／断词错误 |
| P0481-07 | `If we are adding a new mapping` | 同号 `src` |
| P0481-08 | Listing 7-21, lines 1188–1195 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 482

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0482-01 | Listing 7-21, lines 1196–1242 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 483

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0483-01 | Listing 7-21, lines 1243–1247 | 同号 `src`；代码原文 |
| P0483-02 | `Listing 7-21: mm/rmap.c` | 同号 `src` |
| P0483-03 | `This is broadly similar to page_add_new_anon_rmap()` | 同号 `src` |
| P0483-04 | `An additional difference is the use of the rmap_t` | 同号 `src` |
| P0483-05 | `RMAP_NONE – No special treatment` | 同号 `src` |
| P0483-06 | `RMAP_EXCLUSIVE – Indicates that` | 同号 `src` |
| P0483-07 | `RMAP_COMPOUND – Indicates that` | 同号 `src` |
| P0483-08 | `We also invoke mlock_vma_page()` | 同号 `src` |
| P0483-09 | `page_add_anon_rmap() is invoked by KSM` | 同号 `src` |
| P0483-10 | `For both page_add_anon_rmap()` | 同号 `src` |
| P0483-11 | Listing 7-22, lines 1122–1134 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 484

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0484-01 | Listing 7-22, lines 1135–1159 | 同号 `src`；代码原文 |
| P0484-02 | `Listing 7-22: mm/rmap.c` | 同号 `src` |
| P0484-03 | `The logic of this function is as follows` | 同号 `src`；提取器误标标题 |
| P0484-04 | `Check whether the folio has already been marked anonymous` | 同号 `src` |
| P0484-05 | `If the page is not exclusively mapped` | 同号 `src` |
| P0484-06 | `The folio’s mapping field is set` | 同号 `src` |
| P0484-07 | `The index of the folio is set` | 同号 `src`；提取器误标标题 |
| P0484-08 | `If the mapping is exclusive` | 同号 `src`；提取器误标标题 |

## PDF 物理页 485

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0485-01 | `Examining linear_page_index()` | 同号 `src`；提取器误标标题 |
| P0485-02 | Listing 7-23, lines 845–854 | 同号 `src`；代码原文 |
| P0485-03 | `Listing 7-23: include/linux/pagemap.h` | 同号 `src` |
| P0485-04 | `Putting aside the out of scope huge page` | 同号 `src` |
| P0485-05 | `Note that there is a special case handled` | 同号 `src` |
| P0485-06 | Listing 7-24, lines 1092–1112 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 486

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0486-01 | Listing 7-24, lines 1113–1120 | 同号 `src`；代码原文 |
| P0486-02 | `Listing 7-24: mm/rmap.c` | 同号 `src` |
| P0486-03 | `This simply sets the mapping` | 同号 `src`；原书称清单 7-73，紧接标题是 7-25，照录 |
| P0486-04 | Listing 7-25, lines 1421–1454 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 487

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0487-01 | Listing 7-25, lines 1455–1471 | 同号 `src`；代码原文 |
| P0487-02 | `Listing 7-25: mm/rmap.c` | 同号 `src` |
| P0487-03 | `This either defers to page_remove_file_rmap()` | 同号 `src` |
| P0487-04 | `After some THP and cgroup handling` | 同号 `src` |
| P0487-05 | `This removal is invoked by zap_pte_range()` | 同号 `src` |
| P0487-06 | `Note the importance of the folio’s _mapcount field` | 同号 `src` |
| P0487-07 | `7.0.13 File-backed reverse mapping folio operations` | 同号 `src` |
| P0487-08 | `File-backed folios also count` | 同号 `src` |
| P0487-09 | Listing 7-26, lines 1285–1287 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 488

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0488-01 | Listing 7-26, lines 1288–1340 | 同号 `src`；代码原文 |
| P0488-02 | `Listing 7-26: mm/rmap.c` | 同号 `src` |
| P0488-03 | `We elide out of scope huge page handling` | 同号 `src` |
| P0488-04 | `Removal of file-backed folio mappings` | 同号 `src`；原书称清单 7-74，紧接标题是 7-27，照录 |
| P0488-05 | Listing 7-27, lines 1342–1378 | 同号 `src`；代码原文 |
| P0488-06 | `Listing 7-27: mm/rmap.c` | 同号 `src` |
| P0488-07 | `Eliding the out of scope huge page considerations` | 同号 `src`；提取器误标标题 |

## PDF 物理页 489

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0489-01 | `7.0.14 Unlinking anon_vma objects` | 同号 `src` |
| P0489-02 | `When a struct vm_area_struct (VMA) needs` | 同号 `src`；提取器误标标题 |
| P0489-03 | Listing 7-28, lines 395–434 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 490

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0490-01 | Listing 7-28, lines 435–448 | 同号 `src`；代码原文；PDF 文字层将 `__put_anon_vma()` 折行 |
| P0490-02 | `Listing 7-28: mm/rmap.c` | 同号 `src` |
| P0490-03 | `This iterates through a struct vm_area_struct` | 同号 `src` |
| P0490-04 | `This is performed under the lock` | 同号 `src` |
| P0490-05 | `If any are therefore rendered empty` | 同号 `src` |
| P0490-06 | `If the entry is not empty` | 同号 `src` |
| P0490-07 | `Once this is done` | 同号 `src`；原文称 `ABC`，上下文为 `AVC`，照录待复核 |
| P0490-08 | `Examining put_anon_vma()` | 同号 `src` |
| P0490-09 | Listing 7-29, lines 113–116 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 491

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0491-01 | Listing 7-29, line 117 | 同号 `src`；代码原文 |
| P0491-02 | `Listing 7-29: include/linux/rmap.h` | 同号 `src` |
| P0491-03 | `The refcount is decremented` | 同号 `src`；提取器误标标题 |
| P0491-04 | Listing 7-30, lines 2343–2350 | 同号 `src`；代码原文 |
| P0491-05 | `Listing 7-30: mm/rmap.c` | 同号 `src` |
| P0491-06 | `This frees the anon_vma` | 同号 `src`；提取器误标标题 |
| P0491-07 | `7.0.15 Walking the reverse mapping` | 同号 `src` |
| P0491-08 | `We have examined how the reverse mapping` | 同号 `src` |
| P0491-09 | `The key function which perform` | 同号 `src`；提取器误标标题 |
| P0491-10 | Listing 7-31, lines 2494–2502 | 同号 `src`；代码原文 |
| P0491-11 | `Listing 7-31: mm/rmap.c` | 同号 `src` |
| P0491-12 | `Alternatively the same thing` | 同号 `src`；原文 `i_mmap_rwsem)` 多一右括号 |
| P0491-13 | Listing 7-32, lines 2504–2507 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 492

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0492-01 | Listing 7-32, lines 2508–2513 | 同号 `src`；代码原文 |
| P0492-02 | `Listing 7-32: mm/rmap.c` | 同号 `src` |
| P0492-03 | `The Kernel Same-page Merging` | 同号 `src` |
| P0492-04 | Listing 7-33, lines 379–404 | 同号 `src`；代码原文 |
| P0492-05 | `Listing 7-33: include/linux/rmap.h` | 同号 `src` |
| P0492-06 | `This allows a caller to specify` | 同号 `src`；提取器误标标题 |
| P0492-07 | `arg – This is an arbitrary` | 同号 `src` |

## PDF 物理页 493

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0493-01 | `try_lock – Indicates whether` | 同号 `src` |
| P0493-02 | `contended – See above` | 同号 `src`；提取器误标标题 |
| P0493-03 | `rmap_one – A function` | 同号 `src` |
| P0493-04 | `done – Checked after each VMA` | 同号 `src` |
| P0493-05 | `anon_lock – An optional function` | 同号 `src` |
| P0493-06 | `invalid_vma – Used to determine` | 同号 `src`；提取器误标标题 |
| P0493-07 | `Examining the rmap_walk_anon()` | 同号 `src`；提取器误标标题 |
| P0493-08 | Listing 7-34, lines 2384–2408 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 494

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0494-01 | Listing 7-34, lines 2409–2431 | 同号 `src`；代码原文 |
| P0494-02 | `Listing 7-34: mm/rmap.c` | 同号 `src` |
| P0494-03 | `If a lock is held elsewhere` | 同号 `src` |
| P0494-04 | Listing 7-35, lines 778–785 | 同号 `src`；代码原文 |
| P0494-05 | `Listing 7-35: mm/util.c` | 同号 `src` |
| P0494-06 | `This function extracts the anon_vma` | 同号 `src` |
| P0494-07 | `This function then simply extracts` | 同号 `src`；提取器误标标题 |
| P0494-08 | `Examining rmap_walk_anon_lock()` | 同号 `src`；提取器误标标题 |

## PDF 物理页 495

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0495-01 | Listing 7-36, lines 2352–2382 | 同号 `src`；代码原文 |
| P0495-02 | `Listing 7-36: mm/rmap.c` | 同号 `src` |
| P0495-03 | `If a custom anon_lock()` | 同号 `src` |
| P0495-04 | `We then try to acquire` | 同号 `src` |
| P0495-05 | `Returning to rmap_walk_anon_lock()` | 同号 `src`；按原书函数名照录，上下文似应为 `rmap_walk_anon()` |
| P0495-06 | `We determine which AVCs` | 同号 `src` |
| P0495-07 | Listing 7-37, line 2572 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 496

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0496-01 | Listing 7-37, lines 2573–2574 | 同号 `src`；代码原文 |
| P0496-02 | `Listing 7-37: include/linux/mm.h` | 同号 `src` |
| P0496-03 | `This iterates through all` | 同号 `src` |
| P0496-04 | `In each of the iterations` | 同号 `src` |
| P0496-05 | `Examining the equivalent walk function` | 同号 `src`；提取器误标标题 |
| P0496-06 | Listing 7-38, lines 2433–2464 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 497

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0497-01 | Listing 7-38, lines 2465–2492 | 同号 `src`；代码原文 |
| P0497-02 | `Listing 7-38: mm/rmap.c` | 同号 `src` |
| P0497-03 | `This mirrors rmap_walk_anon()` | 同号 `src`；提取器误标标题 |
| P0497-04 | `In both cases, we determine` | 同号 `src`；提取器误标标题 |
| P0497-05 | Listing 7-39, lines 573–583 | 同号 `src`；代码原文 |
| P0497-06 | `Listing 7-39: mm/internal.h` | 同号 `src` |

## PDF 物理页 498

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0498-01 | `This functions by determining` | 同号 `src` |
| P0498-02 | Listing 7-40, lines 548–571 | 同号 `src`；代码原文 |
| P0498-03 | `Listing 7-40: mm/internal.h` | 同号 `src` |
| P0498-04 | `For non-compound` | 同号 `src` |
| P0498-05 | `Note that for anonymous backings` | 同号 `src` |
| P0498-06 | `The additional logic here` | 同号 `src` |
| P0498-07 | `The equivalent to folio_anon_vma()` | 同号 `src`；提取器误标标题 |
| P0498-08 | Listing 7-41, lines 787–790 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 499

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0499-01 | Listing 7-41, lines 791–815 | 同号 `src`；代码原文 |
| P0499-02 | `Listing 7-41: mm/util.c` | 同号 `src` |
| P0499-03 | `This performs a check against` | 同号 `src` |
| P0499-04 | `rmap_walk_file() then performs` | 同号 `src`；原书称确保页簇未锁定，与清单 7-38 的 `VM_BUG_ON_FOLIO(!folio_test_locked(...))` 相反，照录待复核 |
| P0499-05 | `Next the offsets to be searched` | 同号 `src` |
| P0499-06 | `We loop over the mappings` | 同号 `src`；提取器误标标题 |
| P0499-07 | Listing 7-42, lines 2555–2557 | 同号 `src`；代码原文 |
| P0499-08 | `Listing 7-42: include/linux/mm.h` | 同号 `src` |

## PDF 物理页 500

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0500-01 | `Which iterates through i_mmap` | 同号 `src` |
| P0500-02 | `Finally, the i_mmap_rwsem read lock` | 同号 `src` |
| P0500-03 | `There are a number of users` | 同号 `src` |
| P0500-04 | `folio_referenced()` | 同号 `src` |
| P0500-05 | `try_to_unmap()` | 同号 `src` |
| P0500-06 | `folio_mkclean()` | 同号 `src` |
| P0500-07 | `try_to_migrate()` | 同号 `src` |
| P0500-08 | `folio_make_device_exclusive()` | 同号 `src` |
| P0500-09 | `remove_migration_ptes()` | 同号 `src` |
| P0500-10 | `7.0.16 Walking the VMA` | 同号 `src` |
| P0500-11 | `Recall that the reverse mapping` | 同号 `src` |
| P0500-12 | `This is something that has to be checked` | 同号 `src` |
| P0500-13 | `We therefore must walk the page tables` | 同号 `src` |

## PDF 物理页 501

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0501-01 | Listing 7-43, lines 316–326 | 同号 `src`；代码原文 |
| P0501-02 | `Listing 7-43: include/linux/rmap.h` | 同号 `src` |
| P0501-03 | `Examining each field` | 同号 `src` |
| P0501-04 | `pfn – required` | 同号 `src` |
| P0501-05 | `nr_pages – required` | 同号 `src` |
| P0501-06 | `pgoff – required` | 同号 `src` |
| P0501-07 | `vma – required` | 同号 `src` |
| P0501-08 | `address – required` | 同号 `src` |
| P0501-09 | `pmd – output` | 同号 `src` |
| P0501-10 | `pte – output` | 同号 `src` |
| P0501-11 | `ptl – output` | 同号 `src` |
| P0501-12 | `flags – required (can be zero)` | 同号 `src` |
| P0501-13 | `Often these parameters are set by macro` | 同号 `src` |
| P0501-14 | Listing 7-44, lines 338–339 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 502

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0502-01 | Listing 7-44, lines 340–346 | 同号 `src`；代码原文 |
| P0502-02 | `Listing 7-44: include/linux/rmap.h` | 同号 `src` |
| P0502-03 | `This determines the PFN` | 同号 `src`；提取器误标标题 |
| P0502-04 | `The page_vma_mapped_walk() function itself` | 同号 `src` |
| P0502-05 | `This function is therefore typically called` | 同号 `src` |
| P0502-06 | Listing 7-45, lines 348–355 | 同号 `src`；代码原文；PDF 文字层将函数签名及注释折行，已核对 PDF |
| P0502-07 | `Listing 7-45: include/linux/rmap.h` | 同号 `src` |
| P0502-08 | `For anything resembling a modern system` | 同号 `src`；提取器误标标题 |
| P0502-09 | `Examining page_vma_mapped_walk()` | 同号 `src`；提取器误标标题 |
| P0502-10 | Listing 7-46, lines 127–136 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 503

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0503-01 | Listing 7-46, lines 137–197 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 504

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0504-01 | Listing 7-46, lines 198–278 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 505

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0505-01 | Listing 7-46, lines 279–289 | 同号 `src`；代码原文 |
| P0505-02 | `Listing 7-46: mm/page_vma_mapped.c` | 同号 `src` |
| P0505-03 | `This uses helper functions to adjust` | 同号 `src` |
| P0505-04 | Listing 7-47, lines 120–125 | 同号 `src`；代码原文；PDF 文字层函数签名折行 |
| P0505-05 | `Listing 7-47: mm/page_vma_mapped.c` | 同号 `src` |
| P0505-06 | `This advances the address field` | 同号 `src` |
| P0505-07 | `The vma_address_end() helper function` | 同号 `src` |
| P0505-08 | Listing 7-48, lines 585–596 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 506

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0506-01 | Listing 7-48, lines 597–605 | 同号 `src`；代码原文 |
| P0506-02 | `Listing 7-48: mm/internal.h` | 同号 `src` |
| P0506-03 | `For single-page folios` | 同号 `src` |
| P0506-04 | `PTEs are mapped via map_pte()` | 同号 `src` |
| P0506-05 | Listing 7-49, lines 16–54 | 同号 `src`；代码原文，包括原书省略号 |
| P0506-06 | `Listing 7-49: mm/page_vma_mapped.c` | 同号 `src` |
| P0506-07 | `The PTE entry is obtained` | 同号 `src` |
| P0506-08 | `Before a candidate PTE is returned` | 同号 `src` |
| P0506-09 | Listing 7-50, lines 56–62 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 507

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0507-01 | Listing 7-50, lines 63–108 | 同号 `src`；代码原文，含原书省略号；PDF 文字层注释折行 |
| P0507-02 | `Listing 7-50: mm/page_vma_mapped.c` | 同号 `src` |
| P0507-03 | `This simply checks whether the PTE` | 同号 `src` |
| P0507-04 | `Now we have examined the helper functions` | 同号 `src`；提取器误标标题 |
| P0507-05 | `1. Determine the PGD entry` | 同号 `src` |
| P0507-06 | `2. Determine the P4D entry` | 同号 `src` |
| P0507-07 | `3. Determine the PUD entry` | 同号 `src` |

## PDF 物理页 508

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0508-01 | `4. Determine the PMD entry` | 同号 `src` |
| P0508-02 | `5. If we reach this stage` | 同号 `src` |
| P0508-03 | `6. If we were able to map` | 同号 `src` |
| P0508-04 | `7. If the map or check failed` | 同号 `src` |
| P0508-05 | `7.0.17 Summary` | 同号 `src` |
| P0508-06 | `The reverse mapping functionality provides` | 同号 `src` |
| P0508-07 | `The equivalence between the anonymous` | 同号 `src` |
| P0508-08 | `The subject is complicated and confusing` | 同号 `src` |
| P0508-09 | `It’s important to emphasise` | 同号 `src` |
| P0508-10 | `7.1 Freeing userland memory and the TLB` | 同号 `src` |
| P0508-11 | `Freeing pages mapped by userland` | 同号 `src`；原书 `Transaction Lookaside Buffer` 疑为 `Translation`，照录 |
| P0508-12 | `We briefly touched on this topic` | 同号 `src` |
| P0508-13a | `Kernel memory by its nature` | 同号 `src`；跨页段落上半 |

## PDF 物理页 509

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0508-13b | `TLB maintenance* and cases` | 同号 `src`；跨页段落下半 |
| P0509-01 | `Userland on the other hand` | 同号 `src` |
| P0509-02 | `We therefore must be especially careful` | 同号 `src` |
| P0509-03 | `The process of gathering TLB operations` | 同号 `src` |
| P0509-04 | `The order in which operations` | 同号 `src` |
| P0509-05 | `1. Remove page table mappings` | 同号 `src` |
| P0509-06 | `2. Invalidate TLB caches` | 同号 `src` |
| P0509-07 | `3. (If freeing memory)` | 同号 `src` |
| P0509-08 | `7.1.1 Unmapping memory mapped regions` | 同号 `src` |
| P0509-09 | `See Chapter 5` | 同号 `src` |
| P0509-10 | `When examining how the TLB functionality` | 同号 `src` |
| P0509-11 | Listing 7-51, lines 2607–2621 | 同号 `src`；代码原文，下页续 |
| P0509-12 | `*. Mappings which exist there` | 同号 `src`；原文脚注 |

## PDF 物理页 510

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0510-01 | Listing 7-51, lines 2622–2626 | 同号 `src`；代码原文；PDF 文字层参数折行 |
| P0510-02 | `Listing 7-51: mm/mmap.c` | 同号 `src` |
| P0510-03 | `We start by invoking tlb_gather_mmu()` | 同号 `src` |
| P0510-04 | `It’s important to note that prior` | 同号 `src` |
| P0510-05 | `This is important as later` | 同号 `src`；提取器误标标题 |
| P0510-06 | `7.1.2 MMU gather initialisation` | 同号 `src` |
| P0510-07 | `The struct mmu_gather data structure` | 同号 `src`；提取器误标标题 |
| P0510-08 | Listing 7-52, lines 263–285 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 511

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0511-01 | Listing 7-52, lines 286–319 | 同号 `src`；代码原文 |
| P0511-02 | `Listing 7-52: include/asm-generic/tlb.h` | 同号 `src` |
| P0511-03 | `This stores mm, a pointer` | 同号 `src` |
| P0511-04 | `MMU operations are divided into batches` | 同号 `src` |
| P0511-05 | `The local and __pages fields` | 同号 `src` |

## PDF 物理页 512

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0512-01 | `Finally there are a number` | 同号 `src` |
| P0512-02 | `Whether we batch operations at all` | 同号 `src` |
| P0512-03 | `Examining struct mmu_gather_batch` | 同号 `src` |
| P0512-04 | Listing 7-53, lines 241–246 | 同号 `src`；代码原文 |
| P0512-05 | `Listing 7-53: include/asm-generic/tlb.h` | 同号 `src` |
| P0512-06 | `The batch consists of pages` | 同号 `src` |
| P0512-07 | `For the initial local copy` | 同号 `src` |
| P0512-08 | `We examine tlb_gather_mmu()` | 同号 `src` |
| P0512-09 | Listing 7-54, lines 289–300 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0512-10 | `Listing 7-54: mm/mmu_gather.c` | 同号 `src` |
| P0512-11 | `It’s worth noting that there is an alternative` | 同号 `src` |

## PDF 物理页 513

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0513-01 | Listing 7-55, lines 302–316 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0513-02 | `Listing 7-55: mm/mmu_gather.c` | 同号 `src` |
| P0513-03 | `These each differ only` | 同号 `src` |
| P0513-04 | Listing 7-56, lines 265–287 | 同号 `src`；代码原文 |
| P0513-05 | `Listing 7-56: mm/mmu_gather.c` | 同号 `src` |

## PDF 物理页 514

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0514-01 | `This initialises all fields` | 同号 `src` |
| P0514-02 | `tlb_table_init() simply sets batch` | 同号 `src` |
| P0514-03 | Listing 7-57, lines 331–349 | 同号 `src`；代码原文 |
| P0514-04 | `Listing 7-57: include/asm-generic/tlb.h` | 同号 `src` |
| P0514-05 | `Finally, we invoke the function inc_tlb_flush_pending()` | 同号 `src` |
| P0514-06 | `7.1.3 VMA unmapping` | 同号 `src` |
| P0514-07 | `Once we establish the struct mmu_gather` | 同号 `src`；提取器误标标题 |
| P0514-08 | Listing 7-58, lines 1698–1702 | 同号 `src`；代码原文，下页续 |
| P0514-09 | `*. One of the primary place` | 同号 `src`；原文脚注 |

## PDF 物理页 515

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0515-01 | Listing 7-58, lines 1703–1733 | 同号 `src`；代码原文 |
| P0515-02 | `Listing 7-58: mm/memory.c` | 同号 `src` |
| P0515-03 | `The MMU notifier logic is out of scope` | 同号 `src` |
| P0515-04 | `Other than this, we establish` | 同号 `src` |
| P0515-05 | `The ZAP_FLAG_DROP_MARKER flag` | 同号 `src` |
| P0515-06 | `Note that the input vma parameter` | 同号 `src` |

## PDF 物理页 516

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0516-01 | Listing 7-59, lines 1652–1696 | 同号 `src`；代码原文，含原书省略号 |
| P0516-02 | `Listing 7-59: mm/memory.c` | 同号 `src` |
| P0516-03 | `The untrack_pfn() handling` | 同号 `src`；原文 `page rage` 疑为 `page range`，按上下文译出 |
| P0516-04 | `7.1.4 Zapping memory ranges` | 同号 `src` |
| P0516-05 | `Examining unmap_page_range()` | 同号 `src`；提取器误置代码围栏 |
| P0516-06 | Listing 7-60, lines 1631–1643 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 517

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0517-01 | Listing 7-60, lines 1644–1649 | 同号 `src`；代码原文 |
| P0517-02 | `Listing 7-60: mm/memory.c` | 同号 `src` |
| P0517-03 | `This follows the typical page table walking pattern` | 同号 `src` |
| P0517-04 | `It differs a little in that` | 同号 `src` |
| P0517-05 | `The next level in the page table hierarchy` | 同号 `src` |
| P0517-06 | `In relation to the MMU gather logic` | 同号 `src` |
| P0517-07 | `These indicate that a TLB flush operation` | 同号 `src` |
| P0517-08 | Listing 7-61, lines 484–498 | 同号 `src`；代码原文；PDF 文字层函数签名折行 |
| P0517-09 | `Listing 7-61: include/asm-generic/tlb.h` | 同号 `src` |
| P0517-10 | `In the case that the fullmm flag` | 同号 `src` |

## PDF 物理页 518

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0518-01 | `The flush_cache_range() function` | 同号 `src` |
| P0518-02 | `In any case, tlb_update_vma_flags()` | 同号 `src` |
| P0518-03 | Listing 7-62, lines 397–414 | 同号 `src`；代码原文 |
| P0518-04 | `Listing 7-62: include/asm-generic/tlb.h` | 同号 `src` |
| P0518-05 | `In order to keep the order` | 同号 `src` |
| P0518-06 | `Returning to our traversal` | 同号 `src`；提取器误标标题 |
| P0518-07 | Listing 7-63, lines 1612–1626 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 519

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0519-01 | Listing 7-63, lines 1627–1629 | 同号 `src`；代码原文 |
| P0519-02 | `Listing 7-63: mm/memory.c` | 同号 `src` |
| P0519-03 | `This mirrors unmap_page_range()` | 同号 `src` |
| P0519-04 | `Examining the PUD equivalent` | 同号 `src`；提取器误标标题 |
| P0519-05 | Listing 7-64, lines 1583–1610 | 同号 `src`；代码原文，含原书省略号 |
| P0519-06 | `Listing 7-64: mm/memory.c` | 同号 `src` |
| P0519-07 | `This resembles the two levels above` | 同号 `src` |
| P0519-08 | `Examining the PMD equivalent` | 同号 `src` |
| P0519-09 | Listing 7-65, lines 1537–1546 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 520

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0520-01 | Listing 7-65, lines 1547–1581 | 同号 `src`；代码原文，含原书省略号 |
| P0520-02 | `Listing 7-65: mm/memory.c` | 同号 `src` |
| P0520-03 | `This maintains much of the logic` | 同号 `src` |
| P0520-04 | `Finally we reach the key function` | 同号 `src` |
| P0520-05 | Listing 7-66, lines 1402–1421 | 同号 `src`；代码原文，下页为清单标题 |

## PDF 物理页 521

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0521-01 | `Listing 7-66: mm/memory.c` | 同号 `src` |
| P0521-02 | `We start by setting the page size` | 同号 `src`；提取器误标标题 |
| P0521-03 | `The rss array is zeroed` | 同号 `src` |
| P0521-04 | `Finally two interesting functions` | 同号 `src` |
| P0521-05 | Listing 7-67, lines 706–736 | 同号 `src`；代码原文；PDF 文字层注释与表达式折行 |

## PDF 物理页 522

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0522-01 | `Listing 7-67: mm/rmap.c` | 同号 `src` |
| P0522-02 | `This function, as its name implies` | 同号 `src` |
| P0522-03 | `This field is used to track` | 同号 `src` |
| P0522-04 | `Returning to zap_pte_range()` | 同号 `src`；原书 `Listing ??` 占位符照录待复核 |
| P0522-05 | Listing 7-68, lines 1422–1455 | 同号 `src`；代码原文，下页续；含原书省略号 |

## PDF 物理页 523

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0523-01 | Listing 7-68, lines 1456–1508 | 同号 `src`；代码原文，含原书省略号 |
| P0523-02 | `Listing 7-68: mm/memory.c` | 同号 `src` |
| P0523-03 | `The top-level logic here checks` | 同号 `src` |
| P0523-04 | `The page associated with the mapping` | 同号 `src` |
| P0523-05 | `We next call should_zap_page()` | 同号 `src`；提取器误标标题 |
| P0523-06 | Listing 7-69, lines 1364–1377 | 同号 `src`；代码原文；PDF 文字层函数签名折行 |
| P0523-07 | `Listing 7-69: mm/memory.c` | 同号 `src` |
| P0523-08 | `This primarily determines whether` | 同号 `src` |
| P0523-09a | `The next step is subtle` | 同号 `src`；跨页段落上半 |

## PDF 物理页 524

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0523-09b | `we are clearing, otherwise` | 同号 `src`；跨页段落下半 |
| P0524-01 | `The TLB entry is marked removed` | 同号 `src`；提取器误标标题 |
| P0524-02 | Listing 7-70, lines 556–567 | 同号 `src`；代码原文 |
| P0524-03 | `Listing 7-70: include/asm-generic/tlb.h` | 同号 `src` |
| P0524-04 | `The __tlb_remove_tlb_entry() function` | 同号 `src` |
| P0524-05 | `Examining tlb_flush_pte_range()` | 同号 `src`；提取器误标标题 |
| P0524-06 | Listing 7-71, lines 520–529 | 同号 `src`；代码原文；PDF 文字层函数签名折行 |
| P0524-07 | `Listing 7-71: include/asm-generic/tlb.h` | 同号 `src` |
| P0524-08 | `This marks that PTEs have been cleared` | 同号 `src` |
| P0524-09 | Listing 7-72, lines 323–329 | 同号 `src`；代码原文，标题下页续 |

## PDF 物理页 525

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0525-01 | `Listing 7-72: include/asm-generic/tlb.h` | 同号 `src` |
| P0525-02 | `As we walk through each PTE entry` | 同号 `src` |
| P0525-03 | `At this point we check to see` | 同号 `src` |
| P0525-04a | `If the page is not anonymous` | 同号 `src`；原文列表项前半 |
| P0525-04b | `_PAGE_ACCESSED page table flag` | 同号 `src`；同一列表项续段 |
| P0525-05 | `After this the rss field` | 同号 `src` |
| P0525-06 | `The page is marked for removal` | 同号 `src` |
| P0525-07 | Listing 7-73, lines 1421–1434 | 同号 `src`；代码原文，下页续；含原书省略号 |

## PDF 物理页 526

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0526-01 | Listing 7-73, lines 1435–1471 | 同号 `src`；代码原文，含原书省略号 |
| P0526-02 | `Listing 7-73: mm/rmap.c` | 同号 `src` |
| P0526-03 | `It’s important to note that` | 同号 `src` |
| P0526-04 | `The key thing here is` | 同号 `src` |
| P0526-05 | `If this is not the case` | 同号 `src` |
| P0526-06 | `If the page was not in fact` | 同号 `src` |
| P0526-07 | Listing 7-74, lines 1342–1343 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 527

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0527-01 | Listing 7-74, lines 1344–1378 | 同号 `src`；代码原文，含原书省略号 |
| P0527-02 | `Listing 7-74: mm/rmap.c` | 同号 `src` |
| P0527-03 | `Which effectively does the same thing` | 同号 `src` |
| P0527-04 | `The __tlb_remove_page() function` | 同号 `src`；提取器误置代码围栏 |
| P0527-05 | `This adds the page to the active batch` | 同号 `src`；提取器误标标题 |
| P0527-06 | Listing 7-75, lines 79–103 | 同号 `src`；代码原文；PDF 文字层函数签名折行 |
| P0527-07 | `Listing 7-75: mm/mmu_gather.c` | 同号 `src` |

## PDF 物理页 528

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0528-01 | `We simply add the page` | 同号 `src` |
| P0528-02 | `Examining tlb_next_batch()` | 同号 `src`；提取器误标标题 |
| P0528-03 | Listing 7-76, lines 17–43 | 同号 `src`；代码原文 |
| P0528-04 | `Listing 7-76: mm/mmu_gather.c` | 同号 `src` |
| P0528-05 | `This checks whether the batch already` | 同号 `src` |
| P0528-06 | `The maximum number of pages` | 同号 `src` |
| P0528-07 | `Returning to zap_pte_range()` | 同号 `src` |
| P0528-08 | Listing 7-77, lines 1510–1513 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 529

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0529-01 | Listing 7-77, lines 1514–1535 | 同号 `src`；代码原文 |
| P0529-02 | `Listing 7-77: mm/memory.c` | 同号 `src` |
| P0529-03 | `Firstly, this registers RSS` | 同号 `src` |
| P0529-04 | `If we must force the flush` | 同号 `src` |
| P0529-05 | `Finally, after the lock is released` | 同号 `src`；提取器误标标题 |
| P0529-06 | `If we had to break out` | 同号 `src` |
| P0529-07 | `Returning to unmap_page_range()` | 同号 `src`；提取器误标标题 |
| P0529-08 | Listing 7-78, lines 500–506 | 同号 `src`；代码原文，下页续；PDF 文字层函数签名折行 |

## PDF 物理页 530

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0530-01 | Listing 7-78, lines 507–518 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0530-02 | `Listing 7-78: include/asm-generic/tlb.h` | 同号 `src` |
| P0530-03 | `This takes special care to avoid races` | 同号 `src` |
| P0530-04 | Listing 7-79, lines 318–342 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 531

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0531-01 | Listing 7-79, lines 343–359 | 同号 `src`；代码原文 |
| P0531-02 | `Listing 7-79: mm/mmu_gather.c` | 同号 `src` |
| P0531-03 | `This checks whether another TLB flush` | 同号 `src` |
| P0531-04 | `The actual flush and freeing` | 同号 `src`；提取器误标标题 |
| P0531-05 | `After this is done` | 同号 `src` |
| P0531-06 | `7.1.5 Freeing page tables` | 同号 `src` |
| P0531-07 | `Page tables are freed via free_pgtables()` | 同号 `src`；提取器误标标题 |
| P0531-08 | Listing 7-80, lines 405–417 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 532

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0532-01 | Listing 7-80, lines 423–438 | 同号 `src`；代码原文；原书省略号与 PDF 文字层表达式折行 |
| P0532-02 | `Listing 7-80: mm/memory.c` | 同号 `src` |
| P0532-03 | `This both removes page tables` | 同号 `src` |
| P0532-04 | Listing 7-81, lines 118–132 | 同号 `src`；代码原文 |
| P0532-05 | `Listing 7-81: mm/mmap.c` | 同号 `src` |
| P0532-06 | `This removes the VMA object` | 同号 `src` |
| P0532-07 | Listing 7-82, lines 104–106 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 533

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0533-01 | Listing 7-82, lines 107–116 | 同号 `src`；代码原文；含原书省略号 |
| P0533-02 | `Listing 7-82: mm/mmap.c` | 同号 `src` |
| P0533-03 | `This atomically decrements` | 同号 `src` |
| P0533-04 | `It’s important to take a step back` | 同号 `src` |
| P0533-05 | `This seems as if it would affect` | 同号 `src` |
| P0533-06 | `For an unmapping, unmap_region()` | 同号 `src` |
| P0533-07 | `As a result, we can optimise` | 同号 `src` |
| P0533-08 | `Note that, since we have already cleared` | 同号 `src` |
| P0533-09 | `We pass the PMD-level range` | 同号 `src` |
| P0533-10 | Listing 7-83, lines 340–349 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 534

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0534-01 | Listing 7-83, lines 350–400 | 同号 `src`；代码原文，下页续；含原书省略号 |

## PDF 物理页 535

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0535-01 | Listing 7-83, lines 401–403 | 同号 `src`；代码原文 |
| P0535-02 | `Listing 7-83: mm/memory.c` | 同号 `src` |
| P0535-03 | `The initial operations are quite intricate` | 同号 `src` |
| P0535-04 | `We perform a test to ensure` | 同号 `src` |
| P0535-05 | `We denote the bottom and top` | 同号 `src` |
| P0535-06 | `When adding PMD_SIZE to addr` | 同号 `src` |
| P0535-07 | `If the ceiling, aligned to PMD size` | 同号 `src` |
| P0535-08 | `If the now PMD-aligned ceiling` | 同号 `src` |
| P0535-09 | `After this, we perform` | 同号 `src` |
| P0535-10 | Listing 7-84, lines 307–319 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 536

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0536-01 | Listing 7-84, lines 320–338 | 同号 `src`；代码原文 |
| P0536-02 | `Listing 7-84: mm/memory.c` | 同号 `src` |
| P0536-03 | `This begins by performing page table freeing` | 同号 `src` |
| P0536-04 | `This sets the struct mmu_gather` | 同号 `src` |
| P0536-05 | `Examining the PUD level` | 同号 `src`；提取器误标标题 |
| P0536-06 | Listing 7-85, lines 273–288 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 537

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0537-01 | Listing 7-85, lines 289–305 | 同号 `src`；代码原文 |
| P0537-02 | `Listing 7-85: mm/memory.c` | 同号 `src` |
| P0537-03 | `This is almost entirely identical` | 同号 `src` |
| P0537-04 | `At the PMD level` | 同号 `src`；提取器误标标题 |
| P0537-05 | Listing 7-86, lines 239–262 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 538

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0538-01 | Listing 7-86, lines 263–271 | 同号 `src`；代码原文；提取器误将随后正文置于代码围栏 |
| P0538-02 | `Listing 7-86: mm/memory.c` | 同号 `src` |
| P0538-03 | `This again follows the same pattern` | 同号 `src`；提取器误置代码围栏 |
| P0538-04 | `The __pmd_free_tlb() function differs` | 同号 `src` |
| P0538-05 | `Finally the PTE function` | 同号 `src`；提取器误标标题 |
| P0538-06 | Listing 7-87, lines 226–237 | 同号 `src`；代码原文 |
| P0538-07 | `Listing 7-87: mm/memory.c` | 同号 `src` |
| P0538-08 | `This is significantly less involved` | 同号 `src` |
| P0538-09 | `It also in turn invokes` | 同号 `src` |

## PDF 物理页 539

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0539-01 | `7.1.6 Flushing the TLB` | 同号 `src` |
| P0539-02 | `The TLB mechanisms already described` | 同号 `src` |
| P0539-03 | `Note that the flushing logic` | 同号 `src` |
| P0539-04 | `The key function for flushing` | 同号 `src`；提取器误标标题 |
| P0539-05 | Listing 7-88, lines 259–263 | 同号 `src`；代码原文 |
| P0539-06 | `Listing 7-88: mm/mmu_gather.c` | 同号 `src` |
| P0539-07 | `With the tlb_flush_mmu_tlbonly()` | 同号 `src` |
| P0539-08 | `Examining tlb_flush_mmu_tlbonly()` | 同号 `src`；提取器误标标题 |
| P0539-09 | Listing 7-89, lines 416–429 | 同号 `src`；代码原文，含原书省略号 |
| P0539-10 | `Listing 7-89: include/asm-generic/tlb.h` | 同号 `src` |
| P0539-11 | `Not that the fields indicating` | 同号 `src`；原文疑为 `Note that`，按上下文译出 |
| P0539-12 | `*. We use ‘invalidate’ and ‘flush’` | 同号 `src`；原文脚注 |

## PDF 物理页 540

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0540-01 | `If something has changed in the range` | 同号 `src` |
| P0540-02 | Listing 7-90, lines 10–21 | 同号 `src`；代码原文；PDF 文字层表达式折行 |
| P0540-03 | `Listing 7-90: arch/x86/include/asm/tlb.h` | 同号 `src` |
| P0540-04 | `Note that stride_shift will be set` | 同号 `src` |
| P0540-05 | `The heavy lifting is performed` | 同号 `src`；提取器误标标题 |
| P0540-06 | Listing 7-91, lines 981–1001 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 541

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0541-01 | Listing 7-91, lines 1002–1020 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0541-02 | `Listing 7-91: arch/x86/mm/tlb.c` | 同号 `src` |
| P0541-03 | `We start by disabling preemption` | 同号 `src`；提取器误标标题 |
| P0541-04 | `We then determine whether` | 同号 `src` |
| P0541-05 | `This exists as an optimisation` | 同号 `src` |
| P0541-06 | `inc_mm_tlb_gen() is called` | 同号 `src` |
| P0541-07 | `The generation of a TLB operation` | 同号 `src` |
| P0541-08 | `The get_flush_tlb_info() function` | 同号 `src` |
| P0541-09 | Listing 7-92, lines 174–183 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 542

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0542-01 | Listing 7-92, lines 184–211 | 同号 `src`；代码原文 |
| P0542-02 | `Listing 7-92: arch/x86/include/asm/tlbflush.h` | 同号 `src` |
| P0542-03 | `We then reach an important part` | 同号 `src` |
| P0542-04 | `A TLB remote shootdown occurs` | 同号 `src` |
| P0542-05 | `The fundamental function` | 同号 `src` |
| P0542-06 | `How do we determine which CPUs` | 同号 `src` |
| P0542-07 | `Finally when the operation is complete` | 同号 `src` |

## PDF 物理页 543

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0543-01 | `The function which is invoked` | 同号 `src` |
| P0543-02 | Listing 7-93, lines 889–919 | 同号 `src`；代码原文，含原书省略号 |
| P0543-03 | `Listing 7-93: arch/x86/mm/tlb.c` | 同号 `src` |
| P0543-04 | `The heavy lifting of the IPI` | 同号 `src` |
| P0543-05 | `If no page tables are freed` | 同号 `src` |
| P0543-06 | `Both the remote and local shootdown` | 同号 `src` |
| P0543-07 | Listing 7-94, lines 716–726 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 544

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0544-01 | Listing 7-94, lines 727–777 | 同号 `src`；代码原文，下页续；含原书省略号与 PDF 文字层字段折行 |

## PDF 物理页 545

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0545-01 | Listing 7-94, lines 778–802 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0545-02 | `Listing 7-94: arch/x86/mm/tlb.c` | 同号 `src` |
| P0545-03 | `We start by retrieving per-CPU state` | 同号 `src` |
| P0545-04 | `We assert that IRQs are disabled` | 同号 `src` |
| P0545-05 | `If the current CPU is in lazy TLB mode` | 同号 `src` |
| P0545-06 | `If the generation number is not valid` | 同号 `src`；此表述与前述代码守卫条件疑有出入，照录待复核 |
| P0545-07 | `Finally, we perform some sanity checks` | 同号 `src` |

## PDF 物理页 546

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0546-01 | Listing 7-95, lines 804–849 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 547

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0547-01 | Listing 7-95, lines 850–879 | 同号 `src`；代码原文，含原书省略号 |
| P0547-02 | `Listing 7-95: arch/x86/mm/tlb.c` | 同号 `src` |
| P0547-03 | `At this point the flush is either` | 同号 `src` |
| P0547-04 | `The range-based approach ultimately invokes` | 同号 `src` |
| P0547-05 | `The global flush ultimately invokes` | 同号 `src` |
| P0547-06 | `After the flush is complete` | 同号 `src`；提取器误标标题 |
| P0547-07 | `7.1.7 Freeing pages` | 同号 `src` |
| P0547-08 | `struct page objects are freed` | 同号 `src`；提取器误置代码围栏 |
| P0547-09 | Listing 7-96, lines 45–50 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 548

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0548-01 | Listing 7-96, lines 51–66 | 同号 `src`；代码原文 |
| P0548-02 | `Listing 7-96: mm/mmu_gather.c` | 同号 `src` |
| P0548-03 | `This walks all of the struct mmu_gather_batch` | 同号 `src`；提取器误标标题 |
| P0548-04 | Listing 7-97, lines 299–312 | 同号 `src`；代码原文 |
| P0548-05 | `Listing 7-97: mm/swap_state.c` | 同号 `src` |
| P0548-06 | `This drains folio batches` | 同号 `src` |
| P0548-07 | `The actual decrement of the page reference count` | 同号 `src` |
| P0548-08 | Listing 7-98, lines 926–928 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 549

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0549-01 | Listing 7-98, lines 929–998 | 同号 `src`；代码原文，下页续；含原书省略号和 PDF 文字层表达式折行 |

## PDF 物理页 550

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0550-01 | Listing 7-98, lines 999–1013 | 同号 `src`；代码原文，含原书省略号 |
| P0550-02 | `Listing 7-98: mm/swap.c` | 同号 `src` |
| P0550-03 | `We won’t go into extensive detail` | 同号 `src` |
| P0550-04 | `The actual physical allocation` | 同号 `src`；提取器误标标题；原文称 physical allocation，此处为释放，照录待复核 |
| P0550-05 | `Note that we do not perform a check` | 同号 `src` |
| P0550-06 | `7.1.8 Lazy TLB mode` | 同号 `src` |
| P0550-07 | `Lazy TLB mode is a feature` | 同号 `src` |
| P0550-08 | `The fact that a process has entered` | 同号 `src`；提取器误标标题 |
| P0550-09 | Listing 7-99, lines 650–662 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 551

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0551-01 | Listing 7-99, lines 663–669 | 同号 `src`；代码原文 |
| P0551-02 | `Listing 7-99: arch/x86/mm/tlb.c` | 同号 `src` |
| P0551-03 | `This stores the fact that a process is lazy` | 同号 `src`；原文后半语法残缺，按可核实上下文谨慎译出 |
| P0551-04 | `When a process is switched` | 同号 `src` |
