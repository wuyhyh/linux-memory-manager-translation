# 第十二章《交换内存》源文对应表

原著 PDF 物理页 1128–1191；译文 `refined/12-swap-memory.md`。PDF 是最终依据，`work/pages/` 仅用于辅助提取。

## PDF 物理页 1128

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1128-01 | `12` 章节编号 | 与 P1128-02 合并为同一排版标题 |
| P1128-02 | `SWAP MEMORY` | 与 P1128-01 合并为同一排版标题 |
| P1128-03 | `Overcommit and demand paging mean` | 同号 `src` |
| P1128-04 | `When memory needs to be reclaimed from the page cache` | 同号 `src` |
| P1128-05 | `This isn't the case for anonymous memory` | 同号 `src` |
| P1128-06 | `A complexity that arises with this` | 同号 `src` |
| P1128-07a | `This means that the kernel must provide some special means` | 同号 `src`；跨页段落 |

## PDF 物理页 1129

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1129-01b | `entries") and designating such memory` | 同号 `src`；续上页段落 |
| P1129-02 | `The swap is often misunderstood` | 同号 `src` |
| P1129-03 | `This is important` | 同号 `src` |
| P1129-04 | `NOTE Thrashing describes the pathological condition` | 同号 `src` |
| P1129-05 | `As a result swap is inescapably linked` | 同号 `src` |
| P1129-06 | `12.1 The Swap Cache` | 同号 `src` |
| P1129-07 | `The page cache acts as a bridge` | 同号 `src`；原书 `Chapter ??` 占位符照录 |
| P1129-08 | `This simplifies accesses to storage` | 同号 `src` |
| P1129-09 | `The swap cache performs a similar role` | 同号 `src` |
| P1129-10 | `The "swap cache" therefore is a repository` | 同号 `src` |
| P1129-11 | `As is customary for this book` | 同号 `src` |
| P1129-12 | `The swap cache is defined by the swapper_spaces array` | 同号 `src`；原书 `Listing ??` 占位符照录 |
| P1129-13a | 清单 12-1 前段，行 40 | 同号 `src`；跨页代码 |

## PDF 物理页 1130

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1130-01b | 清单 12-1 后段，行 41 | 同号 `src`；续上页代码 |
| P1130-02 | `Listing 12-1` | 同号 `src` |
| P1130-03 | `In effect, swapper_spaces is a 2 dimensional array` | 同号 `src` |
| P1130-04 | `Each dynamic array contained within swapper_spaces` | 同号 `src` |
| P1130-05 | `Each struct address_space object is used` | 同号 `src` |
| P1130-06 | `If we know the index of the swap file` | 同号 `src` |
| P1130-07 | `The combination of these two bits of information` | 同号 `src` |
| P1130-08 | 清单 12-2，行 814–820 | 同号 `src` |
| P1130-09 | `Listing 12-2` | 同号 `src` |
| P1130-10 | `Swap entries are encoded via swp_entry()` | 同号 `src` |
| P1130-11 | 清单 12-3，行 38–47 | 同号 `src` |
| P1130-12 | `Listing 12-3` | 同号 `src` |
| P1130-13a | `The "type" referred to here` | 同号 `src`；跨页段落 |

## PDF 物理页 1131

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1131-01b | `the offset has the SWP_OFFSET_MASK applied` | 同号 `src`；续上页段落 |
| P1131-02 | `We can access swapper struct address_space objects` | 同号 `src`；辅助提取误作标题 |
| P1131-03 | 清单 12-4，行 30–32 | 同号 `src` |
| P1131-04 | `Listing 12-4` | 同号 `src` |
| P1131-05 | `As discussed previously` | 同号 `src` |
| P1131-06 | `We determine the index of the swap file` | 同号 `src` |
| P1131-07 | 清单 12-5，行 49–56 | 同号 `src` |
| P1131-08 | `Listing 12-5` | 同号 `src` |
| P1131-09 | `This simply shifts the swp_entry_t` | 同号 `src` |
| P1131-10 | 清单 12-6，行 58–65 | 同号 `src` |
| P1131-11 | `Listing 12-6` | 同号 `src` |
| P1131-12 | `Both of these functions simply invert` | 同号 `src` |
| P1131-13 | `12.1.1 Swapper Initialisation` | 同号 `src` |
| P1131-14 | `A swap file is made available` | 同号 `src` |
| P1131-15a | 清单 12-7 前段，行 661 | 同号 `src`；跨页代码 |

## PDF 物理页 1132

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1132-01b | 清单 12-7 后段，行 662–682 | 同号 `src`；续上页代码 |
| P1132-02 | `Listing 12-7` | 同号 `src` |
| P1132-03 | `This function is passed the index` | 同号 `src` |
| P1132-04 | `We allocate the space required` | 同号 `src` |
| P1132-05 | `Each of the "fake" struct address_space objects` | 同号 `src` |
| P1132-06 | `NOTE The struct address_space associated` | 同号 `src` |
| P1132-07 | `We then set the nr_swapper_spaces field` | 同号 `src`；原书称设为页数，代码 `nr` 实为 `struct address_space` 对象数，照录记疑 |

## PDF 物理页 1133

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1133-01 | `12.1.2 Assigning Folios to the Swap Cache` | 同号 `src` |
| P1133-02 | `Once we have placed a folio` | 同号 `src` |
| P1133-03 | `NOTE All of the subpages` | 同号 `src`；原文 `from the from` 重复，按可核实上下文处理 |
| P1133-04 | `This is done in add_to_swap_cache()` | 同号 `src` |
| P1133-05 | `This field can be used by file mappings` | 同号 `src` |
| P1133-06 | `This allows us to cleverly share` | 同号 `src` |
| P1133-07 | `The utility function folio_mapping()` | 同号 `src` |
| P1133-08 | 清单 12-8，行 799–815 | 同号 `src` |
| P1133-09 | `Listing 12-8` | 同号 `src` |
| P1133-10 | `This invokes swap_address_space()` | 同号 `src` |
| P1133-11 | 清单 12-9，行 348–352 | 同号 `src` |
| P1133-12 | `Listing 12-9` | 同号 `src` |

## PDF 物理页 1134

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1134-01 | `Which simply looks up the swap entry` | 同号 `src` |
| P1134-02 | `12.1.3 Page Table Mappings` | 同号 `src` |
| P1134-03 | `When memory is swapped out` | 同号 `src` |
| P1134-04 | `Since the swp_entry_t spans` | 同号 `src` |
| P1134-05 | `We identify swap PTEs` | 同号 `src` |
| P1134-06 | 清单 12-10，行 67–71 | 同号 `src` |
| P1134-07 | `Listing 12-10` | 同号 `src` |
| P1134-08 | `The defining characteristic of a PTE swap entry` | 同号 `src` |
| P1134-09 | `We determine whether the present bit` | 同号 `src` |
| P1134-10 | `The swp_entry_to_pte() function` | 同号 `src` |
| P1134-11 | 清单 12-11，行 86–96 | 同号 `src` |
| P1134-12 | `Listing 12-11` | 同号 `src` |
| P1134-13 | `This extracts the type` | 同号 `src` |

## PDF 物理页 1135

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1135-01 | `This is then passed to the architecture-specific` | 同号 `src` |
| P1135-02 | `Finally, the function invokes` | 同号 `src` |
| P1135-03 | 清单 12-12，行 229–236 | 同号 `src` |
| P1135-04 | `Listing 12-12` | 同号 `src` |
| P1135-05 | `The x86-64-specific __swp_entry()` | 同号 `src` |
| P1135-06 | `NOTE We invert the offset value` | 同号 `src` |
| P1135-07 | 清单 12-13，行 218–219 | 同号 `src` |
| P1135-08 | `Listing 12-13` | 同号 `src` |
| P1135-09 | `The SWP_OFFSET_FIRST_BIT value` | 同号 `src` |
| P1135-10 | `NOTE This operation therefore zeroes` | 同号 `src` |
| P1135-11 | `Returning to __swp_entry()` | 同号 `src` |
| P1135-12 | `The inverse of swp_entry_to_pte()` | 同号 `src`；原书误指清单 12-11，实际后续为清单 12-14，照录 |

## PDF 物理页 1136

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1136-01 | 清单 12-14，行 73–84 | 同号 `src` |
| P1136-02 | `Listing 12-14` | 同号 `src` |
| P1136-03 | `This starts with a new aspect` | 同号 `src` |
| P1136-04 | `We define a number of flags` | 同号 `src` |
| P1136-05 | `This preserves information` | 同号 `src` |
| P1136-06 | 清单 12-15，行 26–36 | 同号 `src` |
| P1136-07 | `Listing 12-15` | 同号 `src` |
| P1136-08 | `This indicates three possible flags` | 同号 `src` |
| P1136-09 | `In each instance` | 同号 `src` |
| P1136-10a | `Returning to pte_to_swp_entry()` | 同号 `src`；跨页段落 |

## PDF 物理页 1137

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1137-01b | `bits cleared. We then use` | 同号 `src`；续上页段落 |
| P1137-02 | `Finally we extract the architecture-specific type` | 同号 `src` |
| P1137-03 | `These are fed into` | 同号 `src` |
| P1137-04 | `12.2 Swapping Out` | 同号 `src` |
| P1137-05 | `Swapping out occurs as part of reclaim` | 同号 `src` |
| P1137-06 | `We examine how swapping out` | 同号 `src` |
| P1137-07 | 图 12-1 原页图像 | 同号 `src`；原页快照 |
| P1137-08 | `Figure 12-1` | 同号 `src` |
| P1137-09 | `NOTE When paged out` | 同号 `src` |

## PDF 物理页 1138

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1138-01 | `While we have examined shrink_page_list()` | 同号 `src` |
| P1138-02 | 清单 12-16，行 1589–1804 | 同号 `src`；原书重复行号 1804 照录 |
| P1138-03 | `Listing 12-16` | 同号 `src` |
| P1138-04 | `This determines whether the folio` | 同号 `src` |
| P1138-05 | `NOTE The PG_swapbacked flag` | 同号 `src` |
| P1138-06 | `If it is indeed permitted` | 同号 `src` |

## PDF 物理页 1139

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1139-01 | 清单 12-17，行 1822–1841 | 同号 `src` |
| P1139-02 | `Listing 12-17` | 同号 `src` |
| P1139-03 | `Note that we only perform` | 同号 `src` |
| P1139-04 | `This makes sense` | 同号 `src` |
| P1139-05 | `The function which ultimately performs` | 同号 `src` |
| P1139-06 | `We examine the parts of try_to_unmap()` | 同号 `src` |
| P1139-07 | `If, after the attempted unmapping` | 同号 `src` |
| P1139-08 | `Next, we consider how` | 同号 `src` |
| P1139-09a | 清单 12-18 前段，行 1843–1891 | 同号 `src`；跨页代码 |

## PDF 物理页 1140

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1140-01b | 清单 12-18 后段，行 1896–1913 | 同号 `src`；续上页代码 |
| P1140-02 | `Listing 12-18` | 同号 `src` |
| P1140-03 | `At this stage, the folio should be marked dirty` | 同号 `src` |
| P1140-04 | `At this point it's a case of checking` | 同号 `src` |
| P1140-05 | `In each of these instances` | 同号 `src` |
| P1140-06 | `In the usual course of events` | 同号 `src` |
| P1140-07 | `The reclaim logic which causes` | 同号 `src` |
| P1140-08a | 清单 12-19 前段，行 1843 | 同号 `src`；跨页代码 |

## PDF 物理页 1141

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1141-01b | 清单 12-19 后段，行 1973–2048 | 同号 `src`；续上页代码 |
| P1141-02 | `Listing 12-19` | 同号 `src` |
| P1141-03 | `NOTE Whatever pages are left` | 同号 `src` |
| P1141-04 | `Note that the mapping value` | 同号 `src` |
| P1141-05 | `So for an entry in the swap cache` | 同号 `src` |
| P1141-06 | `We explore the swap-relevant parts` | 同号 `src` |

## PDF 物理页 1142

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1142-01 | `Once this has been done` | 同号 `src` |
| P1142-02 | `In this instance we simply wish` | 同号 `src` |
| P1142-03 | `We note that all instances` | 同号 `src` |
| P1142-04 | `Let's examine each of this stages` | 同号 `src` |
| P1142-05 | `12.2.1 Adding a Folio to the Swap Cache` | 同号 `src` |
| P1142-06 | `When we designate folios` | 同号 `src` |
| P1142-07a | 清单 12-20 前段，行 164–192 | 同号 `src`；跨页代码 |

## PDF 物理页 1143

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1143-01b | 清单 12-20 后段，行 193–223 | 同号 `src`；续上页代码 |
| P1143-02 | `Listing 12-20` | 同号 `src` |
| P1143-03 | `We start by allocating a swap entry` | 同号 `src` |
| P1143-04 | `This uses a global per-CPU cache` | 同号 `src` |
| P1143-05 | `If allocated, then the returned` | 同号 `src` |
| P1143-06 | `If we successfully allocate` | 同号 `src` |
| P1143-07a | `At this point it is absolutely critical` | 同号 `src`；跨页段落 |

## PDF 物理页 1144

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1144-01b | `tries (see Section 12.2.2)` | 同号 `src`；续上页段落 |
| P1144-02 | `If any error occurs` | 同号 `src` |
| P1144-03 | `Note that the swap file handling logic` | 同号 `src` |
| P1144-04a | 清单 12-21 前段，行 302–349 | 同号 `src`；跨页代码 |

## PDF 物理页 1145

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1145-01b | 清单 12-21 后段，行 350 | 同号 `src`；续上页代码 |
| P1145-02 | `Listing 12-21` | 同号 `src` |
| P1145-03 | `The folio_alloc_swap() function starts` | 同号 `src` |
| P1145-04 | `For brevity, we won't examine` | 同号 `src`；原文重复 `needs refilling`，照录 |
| P1145-05 | `NOTE As previously discussed` | 同号 `src` |
| P1145-06 | `Returning to add_to_swap()` | 同号 `src` |
| P1145-07a | 清单 12-22 前段，行 84–119 | 同号 `src`；跨页代码 |

## PDF 物理页 1146

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1146-01b | 清单 12-22 后段，行 120–133 | 同号 `src`；续上页代码 |
| P1146-02 | `Listing 12-22` | 同号 `src` |
| P1146-03 | `In add_to_swap_cache() we can observe` | 同号 `src` |
| P1146-04 | `We won't dwell too deeply` | 同号 `src` |
| P1146-05 | `We obtain the offset` | 同号 `src` |
| P1146-06 | `NOTE In this instance` | 同号 `src` |
| P1146-07 | `We pin the folio` | 同号 `src` |
| P1146-08 | `For each individual sub-page` | 同号 `src` |
| P1146-09 | `We discuss how this field` | 同号 `src` |
| P1146-10 | `We update the struct address_space->nrpages` | 同号 `src` |

## PDF 物理页 1147

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1147-01 | `Finally, if no error arose` | 同号 `src` |
| P1147-02 | `12.2.2 Setting Page Table Swap Entries` | 同号 `src` |
| P1147-03 | `Returning to Figure 12-1` | 同号 `src` |
| P1147-04 | 清单 12-23，行 1801–1825 | 同号 `src` |
| P1147-05 | `Listing 12-23` | 同号 `src` |
| P1147-06 | `The try_to_unmap() function utilises` | 同号 `src` |
| P1147-07 | `We stop the traversal` | 同号 `src` |
| P1147-08 | `We pass enum ttu_flags` | 同号 `src`；页尾辅助图像为整页快照，无正文图示，按 PDF 原页不插入 |

## PDF 物理页 1148

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1148-01 | `We examine the swap-specific logic` | 同号 `src` |
| P1148-02a | 清单 12-24 前段，行 1476–1588 | 同号 `src`；跨页代码 |

## PDF 物理页 1149

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1149-01b | 清单 12-24 中段，行 1589–1754 | 同号 `src`；续上页代码 |

## PDF 物理页 1150

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1150-01c | 清单 12-24 后段，行 1758–1789 | 同号 `src`；续上页代码 |
| P1150-02 | `Listing 12-24` | 同号 `src` |
| P1150-03 | `The try_to_unmap_one() function starts` | 同号 `src` |
| P1150-04 | 清单 12-25，行 316–326 | 同号 `src` |
| P1150-05 | `Listing 12-25` | 同号 `src` |
| P1150-06 | `The struct page_vma_mapped_walk type` | 同号 `src` |
| P1150-07 | `The page_vma_mapped_walk() function` | 同号 `src` |
| P1150-08 | `NOTE At this stage` | 同号 `src` |
| P1150-09 | `We can therefore safely assume` | 同号 `src` |
| P1150-10 | `In the case of swap out` | 同号 `src` |

## PDF 物理页 1151

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1151-01 | `The edge case arises when` | 同号 `src` |
| P1151-02 | `We resolve this edge case` | 同号 `src` |
| P1151-03 | `With this edge case accounted for` | 同号 `src` |
| P1151-04 | `This way, if we happen` | 同号 `src` |
| P1151-05 | `We determine whether this is an anonymous page` | 同号 `src` |
| P1151-06 | `NOTE When updating PTEs` | 同号 `src`；原书将 TLB 的首词误写为 `Transaction`，译文沿既有术语 |
| P1151-07 | `The should_defer_flush() function` | 同号 `src` |
| P1151-08 | `In addition, if the mapping` | 同号 `src` |
| P1151-09 | `In the case that we defer flushing` | 同号 `src` |
| P1151-10 | `See Section 7.1` | 同号 `src` |
| P1151-11 | `As we have cleared the PTE` | 同号 `src` |
| P1151-12 | `Having previously set` | 同号 `src` |
| P1151-13 | `We use the oddly-named swap_duplicate()` | 同号 `src` |

## PDF 物理页 1152

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1152-01 | `Next, if the folio is anonymous-exclusive` | 同号 `src` |
| P1152-02 | `With edge cases handled` | 同号 `src` |
| P1152-03 | `Having obtained a swap PTE entry` | 同号 `src` |
| P1152-04 | `Finally, we decrement the page's map count` | 同号 `src` |
| P1152-05 | `12.2.3 Swapping Out to Disk` | 同号 `src` |
| P1152-06 | `We observe in Figure 12-1` | 同号 `src` |
| P1152-07 | `As demonstrated previously` | 同号 `src` |
| P1152-08a | 清单 12-26 前段，行 1211–1267 | 同号 `src`；跨页代码；辅助整页快照不作为正文图示 |

## PDF 物理页 1153

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1153-01b | 清单 12-26 后段，行 1268–1283 | 同号 `src`；续上页代码 |
| P1153-02 | `Listing 12-26` | 同号 `src` |
| P1153-03 | `The pageout() function marks` | 同号 `src` |
| P1153-04 | `Prior to doing this` | 同号 `src` |
| P1153-05 | `We call the struct address_space->a_ops callback` | 同号 `src` |
| P1153-06 | `NOTE We specify that up to SWAP_CLUSTER_MAX` | 同号 `src` |
| P1153-07 | `This is where the swap logic comes into play` | 同号 `src` |
| P1153-08 | `The address space operations for` | 同号 `src` |
| P1153-09a | 清单 12-27 前段，行 177 | 同号 `src`；跨页代码 |

## PDF 物理页 1154

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1154-01b | 清单 12-27 后段，行 178–208 | 同号 `src`；续上页代码 |
| P1154-02 | `Listing 12-27` | 同号 `src` |
| P1154-03 | `The swap_writepage() function starts` | 同号 `src` |
| P1154-04 | `Note that we pass` | 同号 `src` |
| P1154-05 | `We examine __swap_writepage()` | 同号 `src`；辅助提取误作标题 |
| P1154-06a | 清单 12-28 前段，行 335–360 | 同号 `src`；跨页代码 |

## PDF 物理页 1155

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1155-01b | 清单 12-28 后段，行 361–371 | 同号 `src`；续上页代码 |
| P1155-02 | `Listing 12-28` | 同号 `src` |
| P1155-03 | `The logic in __swap_writepage()` | 同号 `src` |
| P1155-04 | `We retrieve metadata about the swap entry` | 同号 `src` |
| P1155-05 | `If not, then we allocate` | 同号 `src` |
| P1155-06 | `The end_swap_bio_write() function` | 同号 `src`；原书 `Listing ??` 照录 |
| P1155-07 | `12.2.4 Freeing a Swapped Out Folio` | 同号 `src` |
| P1155-08 | `Finally, after writeback has been kicked off` | 同号 `src` |
| P1155-09 | `We don't examine the logic surrounding` | 同号 `src` |
| P1155-10 | `However, we do wish` | 同号 `src` |
| P1155-11 | `We therefore examine core` | 同号 `src` |
| P1155-12a | 清单 12-29 前段，行 1285 | 同号 `src`；跨页代码；辅助整页快照非正文图 |

## PDF 物理页 1156

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1156-01b | 清单 12-29 中段，行 1286–1336 | 同号 `src`；续上页代码 |

## PDF 物理页 1157

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1157-01c | 清单 12-29 后段，行 1340–1383 | 同号 `src`；续上页代码 |
| P1157-02 | `Listing 12-29` | 同号 `src` |
| P1157-03 | `The __remove_mapping() function starts` | 同号 `src` |
| P1157-04 | `We have already determined` | 同号 `src` |
| P1157-05 | `NOTE We explore folio freezing` | 同号 `src` |
| P1157-06 | `We explicitly check` | 同号 `src` |
| P1157-07 | `Note the comment describing` | 同号 `src` |
| P1157-08 | `In the case of a swap cache entry` | 同号 `src` |
| P1157-09a | 清单 12-30 前段，行 135–142 | 同号 `src`；跨页代码 |

## PDF 物理页 1158

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1158-01b | 清单 12-30 后段，行 143–162 | 同号 `src`；续上页代码 |
| P1158-02 | `Listing 12-30` | 同号 `src` |
| P1158-03 | `The __delete_from_swap_cache() looks up` | 同号 `src` |
| P1158-04 | `The shadow value is in reference to workout set` | 同号 `src`；原文 `workout set` 疑为 `working set`，按上下文译出 |
| P1158-05 | `The struct page->private field is cleared` | 同号 `src` |
| P1158-06 | `Note that this does not free the folio` | 同号 `src`；原书 `shrink_page_list(` 缺右括号，按函数名译出 |
| P1158-07 | `Another means by which swap entries` | 同号 `src`；原书 `9eliding` 疑为 `(eliding`，按上下文译出 |
| P1158-08a | 清单 12-31 前段，行 1586–1599 | 同号 `src`；跨页代码 |

## PDF 物理页 1159

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1159-01b | 清单 12-31 后段，行 1600–1623 | 同号 `src`；续上页代码 |
| P1159-02 | `Listing 12-31` | 同号 `src` |
| P1159-03 | `The try_to_free_swap() function performs` | 同号 `src`；原文称“至少一个已换出引用”，但代码 `if (folio_swapped(folio)) return 0` 表示存在引用时早退，照录记疑 |
| P1159-04 | 清单 12-32，行 225–242 | 同号 `src` |
| P1159-05 | `Listing 12-32` | 同号 `src` |
| P1159-06 | `The delete_from_swap_cache() function obtains` | 同号 `src` |
| P1159-07 | `12.3 Swapping In` | 同号 `src` |
| P1159-08a | `We have examined swapping out` | 同号 `src`；跨页段落 |

## PDF 物理页 1160

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1160-01b | `architecture-specific encoding` | 同号 `src`；续上页段落 |
| P1160-02 | `As a result, there is a very clear point` | 同号 `src` |
| P1160-03 | `NOTE The reason for a swap cache` | 同号 `src` |
| P1160-04 | `12.3.1 Page Fault on a Swapped Out Page` | 同号 `src` |
| P1160-05 | `We examine the page fault mechanism` | 同号 `src` |
| P1160-06 | `This then invokes do_swap_page()` | 同号 `src` |
| P1160-07a | 清单 12-33 前段，行 3710–3734 | 同号 `src`；跨页代码 |

## PDF 物理页 1161

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1161-01b | 清单 12-33 后段，行 3758–3764 | 同号 `src`；续上页代码 |
| P1161-02 | `Listing 12-33` | 同号 `src` |
| P1161-03 | `We start do_swap_page()` | 同号 `src` |
| P1161-04 | `We then obtain metadata regarding the swap` | 同号 `src` |
| P1161-05 | `NOTE We do not delve` | 同号 `src` |
| P1161-06 | `We then check the swap cache` | 同号 `src` |
| P1161-07 | `Otherwise, we must read from disk` | 同号 `src`；辅助提取误作标题 |
| P1161-08a | 清单 12-34 前段，行 3766–3796 | 同号 `src`；跨页代码 |

## PDF 物理页 1162

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1162-01b | 清单 12-34 后段，行 3797–3831 | 同号 `src`；续上页代码 |
| P1162-02 | `Listing 12-34` | 同号 `src` |
| P1162-03 | `If the swap device indicates` | 同号 `src` |
| P1162-04 | `We do so by allocating` | 同号 `src` |
| P1162-05 | `We then invoke swap_readpage()` | 同号 `src` |
| P1162-06a | `We examine swap_readpage()` | 同号 `src`；跨页段落 |

## PDF 物理页 1163

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1163-01b | `additional pages beyond that requested` | 同号 `src`；续上页段落 |
| P1163-02 | `This is performed via swapin_readahead()` | 同号 `src` |
| P1163-03 | `We then consider the situation` | 同号 `src` |
| P1163-04 | `We determine which of the cases` | 同号 `src` |
| P1163-05 | `In both cases` | 同号 `src` |
| P1163-06 | `Finally, if the page was successfully retrieved` | 同号 `src` |
| P1163-07 | `NOTE In the instance that asynchronous I/O` | 同号 `src` |
| P1163-08 | `The last few lines in Listing 12-35` | 同号 `src`；原书误指 12-35，所述锁逻辑位于清单 12-34，照录 |
| P1163-09 | `In the instance where we can simply try again` | 同号 `src` |
| P1163-10 | `See Section 9.6` | 同号 `src` |
| P1163-11 | `Therefore this lock acts as a barrier` | 同号 `src` |
| P1163-12 | `In the case of a retry` | 同号 `src` |
| P1163-13 | `With the swapped out read from disk` | 同号 `src` |
| P1163-14a | 清单 12-35 前段，行 3833 | 同号 `src`；跨页代码 |

## PDF 物理页 1164

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1164-01b | 清单 12-35 中段，行 3834–3907 | 同号 `src`；续上页代码 |

## PDF 物理页 1165

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1165-01c | 清单 12-35 后段，行 3908–3933 | 同号 `src`；续上页代码 |
| P1165-02 | `Listing 12-35` | 同号 `src` |
| P1165-03 | `Now we have a lock on the page` | 同号 `src` |
| P1165-04 | `We then carefully ensure` | 同号 `src` |
| P1165-05a | `If something is in a folio batch` | 同号 `src`；跨页段落；原书称 `folio batch (previously known as lruvec)`，与既有术语不一致，照录 |

## PDF 物理页 1166

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1166-01b | `sult in order to ensure` | 同号 `src`；续上页段落 |
| P1166-02 | `Next, we acquire a lock on the PTE` | 同号 `src` |
| P1166-03 | `Finally, we carefully determine` | 同号 `src`；原文此句语法残缺，按可核实上下文谨慎译出 |
| P1166-04 | `If the swap cache does not match` | 同号 `src` |
| P1166-05 | `Otherwise, we consider the case` | 同号 `src` |
| P1166-06 | `In this case, we must avoid` | 同号 `src` |
| P1166-07 | `After handling these edge cases` | 同号 `src` |
| P1166-08a | 清单 12-36 前段，行 3935–3954 | 同号 `src`；跨页代码 |

## PDF 物理页 1167

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1167-01b | 清单 12-36 后段，行 3955–4002 | 同号 `src`；续上页代码 |
| P1167-02 | `Listing 12-36` | 同号 `src` |
| P1167-03 | `We start by freeing the swap entry` | 同号 `src` |
| P1167-04 | `We determine whether we should` | 同号 `src`；辅助提取误作标题 |
| P1167-05a | 清单 12-37 前段，行 3638 | 同号 `src`；跨页代码 |

## PDF 物理页 1168

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1168-01b | 清单 12-37 后段，行 3639–3655 | 同号 `src`；续上页代码 |
| P1168-02 | `Listing 12-37` | 同号 `src` |
| P1168-03 | `We start should_try_to_free_swap()` | 同号 `src` |
| P1168-04 | `Then, if the page has been marked by mlock()` | 同号 `src` |
| P1168-05 | `Finally, we consider the case of a write fault` | 同号 `src` |
| P1168-06 | `NOTE We are so careful` | 同号 `src` |
| P1168-07 | `Returning to the portion of do_swap_page()` | 同号 `src` |
| P1168-08 | `Next, all of the hard work` | 同号 `src` |
| P1168-09a | `If this is the case` | 同号 `src`；跨页段落；原书称 `writeonly`，与下一页 `writable` 及代码含义不一致，照录记疑 |

## PDF 物理页 1169

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1169-01b | `and set VM_FAULT_WRITE` | 同号 `src`；续上页段落 |
| P1169-02 | `We also set the RMAP_EXCLUSIVE flag` | 同号 `src` |
| P1169-03 | `Next, we reinstate any soft-dirty flag` | 同号 `src` |
| P1169-04 | `We add this page to the reverse mapping` | 同号 `src` |
| P1169-05 | `With the page read from the cache` | 同号 `src` |
| P1169-06 | `Finally, if the FAULT_FLAG_WRITE flag` | 同号 `src` |
| P1169-07 | 清单 12-38，行 3935–3954 | 同号 `src`；原书行号与前一清单中同一函数片段不连续，照录 |
| P1169-08 | `Listing 12-38` | 同号 `src` |
| P1169-09 | `If the swap in operation works correctly` | 同号 `src` |
| P1169-10a | `In the case of an error arising` | 同号 `src`；跨页段落 |

## PDF 物理页 1170

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1170-01b | `if necessary, before doing the same` | 同号 `src`；续上页清理段落 |
| P1170-02 | `This simply mirrors cleanup` | 同号 `src` |
| P1170-03 | `This concludes the analysis` | 同号 `src` |
| P1170-04 | `NOTE In the case of a page` | 同号 `src` |
| P1170-05 | `12.3.2 Looking Up a Folio in the Swap Cache` | 同号 `src` |
| P1170-06 | `In do_swap_page(), we attempt` | 同号 `src` |
| P1170-07a | 清单 12-39 前段，行 319–352 | 同号 `src`；跨页代码 |

## PDF 物理页 1171

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1171-01b | 清单 12-39 后段，行 353–371 | 同号 `src`；续上页代码 |
| P1171-02 | `Listing 12-39` | 同号 `src` |
| P1171-03 | `We start by first pinning` | 同号 `src` |
| P1171-04 | `Next we leverage the fact` | 同号 `src` |
| P1171-05 | `With that done` | 同号 `src` |
| P1171-06 | `The remainder of the function` | 同号 `src` |
| P1171-07 | `In the case of swap readahead` | 同号 `src` |
| P1171-08 | `The method by which` | 同号 `src` |
| P1171-09 | `There are two types` | 同号 `src` |

## PDF 物理页 1172

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1172-01 | `Cluster readahead is less efficient` | 同号 `src`；原文有重复逗号，按原意译 |
| P1172-02 | `The function swap_use_vma_readahead()` | 同号 `src`；原书称 `enable_vma_readahead` 可完全禁用交换预读，与所述仅关闭 VMA 预读可能有歧义，照录 |
| P1172-03 | `The VMA readahead state` | 同号 `src` |
| P1172-04 | `This state value encodes` | 同号 `src` |
| P1172-05 | `Note that by default` | 同号 `src` |
| P1172-06 | `We will explore how this functions` | 同号 `src` |
| P1172-07 | `Otherwise, if the PG_readahead flag` | 同号 `src` |
| P1172-08 | `If VMA readahead is not enabled` | 同号 `src` |
| P1172-09 | `Finally, we return` | 同号 `src` |
| P1172-10 | `12.3.3 Reading Swapped Out Folios From Disk` | 同号 `src` |
| P1172-11 | `When reading a swapped out page` | 同号 `src` |
| P1172-12a | 清单 12-40 前段，行 448–478 | 同号 `src`；跨页代码 |

## PDF 物理页 1173

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1173-01b | 清单 12-40 后段，行 479–520 | 同号 `src`；续上页代码；行 495 的抽取物理折行已合并 |
| P1173-02 | `Listing 12-40` | 同号 `src` |
| P1173-03 | `Similar to __swap_writepage()` | 同号 `src` |

## PDF 物理页 1174

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1174-01 | `We start by checking if SWP_FS_OPS` | 同号 `src` |
| P1174-02 | `If the swap device indicates` | 同号 `src` |
| P1174-03 | `We then ultimately generate` | 同号 `src` |
| P1174-04 | `If the synchronous parameter` | 同号 `src` |
| P1174-05 | `Overall this function` | 同号 `src` |
| P1174-06 | `When performing readahead` | 同号 `src` |
| P1174-07 | 清单 12-41，行 835–853 | 同号 `src` |
| P1174-08 | `Listing 12-41` | 同号 `src` |
| P1174-09 | `The swapin_readahead() function uses` | 同号 `src`；原书把 `swap_cluster_readahead()` 写为 `swap_cluster_readhead()`，并有 `Listing ??`，照录 |
| P1174-10 | `The read_swap_cache_async() helper` | 同号 `src` |
| P1174-11a | 清单 12-42 前段，行 507 | 同号 `src`；跨页代码 |

## PDF 物理页 1175

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1175-01b | 清单 12-42 后段，行 508–526 | 同号 `src` |
| P1175-02 | `Listing 12-42` | 同号 `src`；原书路径为 `mm/swap-state.c`，与前后 `mm/swap_state.c` 不一致，照录 |
| P1175-03 | `Ultimately the read_swap_cache_async()` | 同号 `src`；辅助提取误作标题，按 PDF 正文处理 |
| P1175-04 | `This allocates a page` | 同号 `src` |
| P1175-05 | `We examine __read_swap_cache_async()` | 同号 `src`；辅助提取误作标题，按 PDF 正文处理 |
| P1175-06a | 清单 12-43 前段，行 409–428 | 同号 `src`；跨页代码 |

## PDF 物理页 1176

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1176-01b | 清单 12-43 中段，行 429–474 | 同号 `src`；续上页代码；行 456 物理折行合并 |

## PDF 物理页 1177

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1177-01b | 清单 12-43 后段，行 475–505 | 同号 `src`；行 487 物理折行合并 |
| P1177-02 | `Listing 12-43` | 同号 `src`；原书路径 `mm/swap-state.c` 照录 |
| P1177-03 | `In __read_swap_cache_async()` | 同号 `src` |
| P1177-04 | `We start by looking into the swap cache` | 同号 `src` |
| P1177-05 | `Throughout this lookup` | 同号 `src` |
| P1177-06 | `If the page is present` | 同号 `src` |
| P1177-07 | `If we see that nothing is swapped out` | 同号 `src`；原文 `swap cache is enabled` 与代码 `swap_slot_cache_enabled` 不完全一致，译文按上下文称交换槽缓存 |
| P1177-08 | `We then allocate a page` | 同号 `src` |

## PDF 物理页 1178

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1178-01 | `We invoke the swap file-specific logic` | 同号 `src` |
| P1178-02 | `If no error arose` | 同号 `src`；原文将 `EEXIST` 解释为条目释放，代码注释还包括其他竞态，照录记疑 |
| P1178-03 | `After the loop has exited` | 同号 `src`；原文称 `prepare the file`，而代码准备页，照录记疑 |
| P1178-04 | `If this fails` | 同号 `src`；原文称返回错误，代码返回 `NULL`，照录记疑 |
| P1178-05 | `12.3.4 Swap Cluster Readahead` | 同号 `src` |
| P1178-06 | `Swap cluster readhead is a simplistic` | 同号 `src` |
| P1178-07 | `This value is then used` | 同号 `src` |
| P1178-08 | `Cluster readahead is implemented` | 同号 `src`；原文函数名 `swap_cluster_readhead()` 少一个 `a`，交叉引用 `Listing ??`，照录 |
| P1178-09a | 后续清单前段，行 589–603 | 同号 `src`；跨页代码 |

## PDF 物理页 1179

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1179-01b | 清单 12-44 中段，行 604–651 | 同号 `src`；续上页代码 |

## PDF 物理页 1180

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1180-01b | 清单 12-44 后段，行 655–659 | 同号 `src`；行 658 物理折行合并 |
| P1180-02 | `Listing 12-44` | 同号 `src`；原书函数名少 `a`，照录 |
| P1180-03 | `The approach in swap_cluster_readhead()` | 同号 `src`；原书函数名少 `a`，照录 |
| P1180-04 | `We determine how many pages` | 同号 `src` |
| P1180-05 | `The returned value will be a power-of-2` | 同号 `src` |
| P1180-06 | `We account for the fact` | 同号 `src` |
| P1180-07 | `We then iterate through each` | 同号 `src` |
| P1180-08 | `For each page that is not the first` | 同号 `src`；原文“非第一个”，代码实为 `offset != entry_offset`，照录记疑 |
| P1180-09 | `After each loop` | 同号 `src` |
| P1180-10 | `We examine swapin_nr_pages()` | 同号 `src` |
| P1180-11a | 清单 12-45 前段，行 568–581 | 同号 `src`；跨页代码 |

## PDF 物理页 1181

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1181-01b | 清单 12-45 后段，行 582–587 | 同号 `src` |
| P1181-02 | `Listing 12-45` | 同号 `src` |
| P1181-03 | `The swapin_nr_pages() function` | 同号 `src` |
| P1181-04 | `This is set by swap_setup()` | 同号 `src` |
| P1181-05 | 清单 12-46，行 1068–1084 | 同号 `src` |
| P1181-06 | `Listing 12-46` | 同号 `src` |
| P1181-07 | `The swap_setup() function sets` | 同号 `src`；原文称“16 MiB 或以下”，代码 `megs < 16`，照录记疑 |
| P1181-08 | `This equates to` | 同号 `src` |
| P1181-09 | `Note that this can also` | 同号 `src` |
| P1181-10 | `NOTE We also use this value` | 同号 `src` |
| P1181-11 | `Returning to swapin_nr_pages()` | 同号 `src` |

## PDF 物理页 1182

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1182-01 | `After considering this edge case` | 同号 `src` |
| P1182-02 | `The swapin_readahead_hits value defaults` | 同号 `src` |
| P1182-03 | `We retain a function-scope static variable` | 同号 `src` |
| P1182-04 | `Equally, we track` | 同号 `src` |
| P1182-05 | `With these values in hand` | 同号 `src` |
| P1182-06a | 清单 12-47 前段，行 528–558 | 同号 `src`；跨页代码 |

## PDF 物理页 1183

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1183-01b | 清单 12-47 后段，行 559–566 | 同号 `src` |
| P1183-02 | `Listing 12-47` | 同号 `src` |
| P1183-03 | `NOTE Swap VMA readahead` | 同号 `src`；`Section ??` 照录 |
| P1183-04 | `The __swapin_nr_pages() function` | 同号 `src` |
| P1183-05 | `We start by determining` | 同号 `src` |
| P1183-06 | `If we are at two pages only` | 同号 `src` |
| P1183-07 | `If this is the case` | 同号 `src` |
| P1183-08 | `If we have encountered hits` | 同号 `src` |
| P1183-09 | `Finally, having been passed` | 同号 `src`；原文残句按可核实关系译出 |
| P1183-10 | `We make sure that we reduce` | 同号 `src` |
| P1183-11 | `NOTE We do not consider` | 同号 `src` |
| P1183-12 | `12.3.5 Swap VMA Readahead` | 同号 `src` |
| P1183-13a | `When swapin_readahead()` | 同号 `src`；跨页段落 |

## PDF 物理页 1184

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1184-01b | `of this), the swap_vma_readahead()` | 同号 `src`；续上页段落 |
| P1184-02a | 清单 12-48 前段，行 771–817 | 同号 `src`；跨页代码 |

## PDF 物理页 1185

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1185-01b | 清单 12-48 后段，行 818–833 | 同号 `src`；续上页代码 |
| P1185-02 | `Listing 12-48` | 同号 `src` |
| P1185-03 | `We start by establishing` | 同号 `src` |
| P1185-04 | 清单 12-49，行 337–346 | 同号 `src` |
| P1185-05 | `Listing 12-49` | 同号 `src` |
| P1185-06 | `This keeps track of the window` | 同号 `src`；原文称窗口用于 `reclaim`，与此节预读语境有疑，照录 |
| P1185-07 | `We set up this state` | 同号 `src` |
| P1185-08 | `With this state established` | 同号 `src` |
| P1185-09 | `Otherwise, we iterate through PTEs` | 同号 `src` |

## PDF 物理页 1186

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1186-01 | `NOTE We copy the PTE` | 同号 `src` |
| P1186-02 | `We then read the page` | 同号 `src` |
| P1186-03 | `If it succeeds` | 同号 `src` |
| P1186-04 | `If the offset doesn’t refer` | 同号 `src` |
| P1186-05 | `We drop the page reference` | 同号 `src` |
| P1186-06 | `We run this function synchronously` | 同号 `src` |
| P1186-07 | `The swap_ra_info() function populates` | 同号 `src` |
| P1186-08a | 清单 12-50 前段，行 709–735 | 同号 `src`；跨页代码 |

## PDF 物理页 1187

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1187-01b | 清单 12-50 后段，行 736–769 | 同号 `src` |
| P1187-02 | `Listing 12-50` | 同号 `src` |
| P1187-03 | `In swap_ra_info() we make use` | 同号 `src` |
| P1187-04 | `NOTE In swap VMA readahead` | 同号 `src` |
| P1187-05 | `We term this the maximum window` | 同号 `src` |
| P1187-06 | `At this point` | 同号 `src` |
| P1187-07 | `In order to be able` | 同号 `src` |

## PDF 物理页 1188

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1188-01 | `We set faddr` | 同号 `src` |
| P1188-02 | `In order to avoid any expensive` | 同号 `src`；原文称仅处理从缺页 PTE 开始的余部，后文含向后预读，照录记疑 |
| P1188-03 | `We say “virtual” PFN` | 同号 `src` |
| P1188-04 | `We retrieve the struct vm_area_struct` | 同号 `src` |
| P1188-05 | `We use this to retrieve` | 同号 `src` |
| P1188-06 | `We reuse the __swapin_nr_pages()` | 同号 `src` |
| P1188-07 | `One key difference here` | 同号 `src` |
| P1188-08 | `After determining the number` | 同号 `src` |
| P1188-09 | `With these determined` | 同号 `src` |
| P1188-10 | `Again if we determine` | 同号 `src` |
| P1188-11 | `Otherwise, we must be careful` | 同号 `src` |
| P1188-12 | `This function accepts parameters` | 同号 `src` |
| P1188-13 | `We consider three different scenarios` | 同号 `src` |

## PDF 物理页 1189

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1189-01 | `Forward Sequential Access` | 同号 `src` |
| P1189-02 | `Backwards Sequential Access` | 同号 `src`；原书 `fpn - win + 1` 与代码 `fpfn - win + 1` 不一致，照录记疑 |
| P1189-03 | `Random Access` | 同号 `src` |
| P1189-04 | `Once we have determined start` | 同号 `src` |
| P1189-05 | `Equally the faulting PFN` | 同号 `src` |
| P1189-06 | `We offset pte` | 同号 `src`；原书字段 `->pte` 与代码 `->ptes` 不一致，照录记疑 |
| P1189-07 | `We examine the key` | 同号 `src` |
| P1189-08 | 清单 12-51，行 696–707 | 同号 `src` |
| P1189-09 | `Listing 12-51` | 同号 `src` |
| P1189-10 | `The swap_ra_clamp_pfn() function` | 同号 `src` |
| P1189-11 | `We obtain start` | 同号 `src` |
| P1189-12a | `We determine the latter` | 同号 `src`；跨页段落 |

## PDF 物理页 1190

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1190-01b | `which PMD page table` | 同号 `src`；续上页段落 |
| P1190-02 | `NOTE This might be slightly hard` | 同号 `src` |
| P1190-03 | `We obtain end` | 同号 `src` |
| P1190-04 | `The end value is always` | 同号 `src` |
| P1190-05 | `As usual the complicated part` | 同号 `src` |
| P1190-06 | `Since we obtain the minimum` | 同号 `src` |

## PDF 物理页 1191

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P1191-01 | PDF 原页无正文，仅版权页脚；`work/pages/` 提示提取异常，已用 `pdftotext` 复核 | 同号隐藏 `src`；无待译正文 |
