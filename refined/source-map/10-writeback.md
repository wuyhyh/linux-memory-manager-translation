# 第十章《回写》原文对应表

PDF 物理页 810–953；译文 `../10-writeback.md`。源单元按自然段、标题、列表项、图注、表格及代码清单编号；跨页单元使用 `a/b` 后缀。PDF 为最终依据，`work/pages/` 仅为提取辅助。

## PDF 物理页 810

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0810-01 | `10` | 与 `P0810-02` 合并为章节标题 |
| P0810-02 | `WRITEBACK` | 与 `P0810-01` 合并为章节标题；辅助提取断词 |
| P0810-03 | `Writeback, as the names suggests` | 同号 `src`；原书 `names` 疑为 `name`，按可核实含义译出 |
| P0810-04 | `In order to track which page cache folios` | 同号 `src` |
| P0810-05 | `The actual process of writeback` | 同号 `src` |
| P0810-06 | `Writeback in Linux is divided` | 同号 `src` |
| P0810-07 | `Dirty Tracking` | 同号 `src`；列表项 |

## PDF 物理页 811

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0811-01 | `Dirty Page Balancing` | 同号 `src`；列表项 |
| P0811-02 | `Background Dirty Page Balancing` | 同号 `src`；列表项；原书 `of one tuneable` 疑为 `if one tuneable`，按上下文译出 |
| P0811-03 | `Synchronisation` | 同号 `src`；列表项 |
| P0811-04 | `Background Writeback` | 同号 `src`；列表项 |
| P0811-05 | `Writing Back to Disk` | 同号 `src`；列表项 |
| P0811-06 | `Writing Back to the Block Device` | 同号 `src`；列表项 |
| P0811-07 | `10.1 Dirty Tracking in the Kernel` | 同号 `src` |
| P0811-08 | `In order to keep track` | 同号 `src` |
| P0811-09 | `Recalling from Section 4.5` | 同号 `src`；辅助提取的整页快照仅为提取辅助，不作为原书图像引用 |

## PDF 物理页 812

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0812-01 | 图 10-1 原页图示及内部标签 | 同号 `src`；`page-0812-vector-snapshot.png` 保留图示，辅助提取的重复图片链接不另算源单元 |
| P0812-02 | `Figure 10-1: Dirty Page and inode Tracking` | 同号 `src` |
| P0812-03 | `Each device which ‘backs’` | 同号 `src` |
| P0812-04 | `The state of writeback on each BDI` | 同号 `src` |
| P0812-05 | `We tag dirty folios` | 同号 `src` |
| P0812-06 | `This enables us to very quickly iterate` | 同号 `src` |
| P0812-07 | `Once we have tagged` | 同号 `src` |
| P0812-08 | `If the kernel configuration option` | 同号 `src` |
| P0812-09 | `This makes sense` | 同号 `src` |
| P0812-10a | `However, if cgroups are in use` | 同号 `src`；跨页句上半，下页续 |

## PDF 物理页 813

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0813-01b | `then a pointer to the struct bdi_writeback` | 同号 `src`；续上页段落；辅助提取误作标题 |
| P0813-02 | `In either case` | 同号 `src`；辅助提取误作标题 |
| P0813-03 | `Maintaining this list` | 同号 `src` |
| P0813-04 | `Placing inodes into the dirty list` | 同号 `src`；原书两次引用同一节号 10.12，照录 |
| P0813-05 | `10.2 Marking the Folio Dirty` | 同号 `src` |
| P0813-06 | `Regardless of what makes the pages dirty` | 同号 `src` |
| P0813-07 | Listing 10-1, lines 2594–2620 | 同号 `src`；代码原文 |
| P0813-08 | `Listing 10-1` | 同号 `src`；辅助提取误置代码围栏 |

## PDF 物理页 814

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0814-01 | `Here the mark is set` | 同号 `src` |
| P0814-02 | `Statistics are updated` | 同号 `src` |
| P0814-03 | `10.3 Marking the inode Dirty` | 同号 `src` |
| P0814-04 | `Now we have marked` | 同号 `src` |
| P0814-05 | `This is performed in __mark_inode_dirty()` | 同号 `src` |
| P0814-06 | `The page cache code must handle` | 同号 `src` |
| P0814-07 | `In addition, the kernel handles` | 同号 `src` |
| P0814-08 | `NOTE Linux provides three timestamps` | 同号 `src` |
| P0814-09 | `The I_DIRTY_PAGES flag specifies` | 同号 `src` |
| P0814-10 | Listing 10-2, lines 2363–2411 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 815

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0815-01 | Listing 10-2, lines 2412–2458 | 同号 `src`；代码原文，下页续；PDF 文字层长注释折行 |

## PDF 物理页 816

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0816-01 | Listing 10-2, lines 2462–2491 | 同号 `src`；代码原文 |
| P0816-02 | `Listing 10-2` | 同号 `src` |
| P0816-03 | `The flags specified` | 同号 `src` |
| P0816-04 | `Interacting with the struct inode fields` | 同号 `src` |
| P0816-05 | `Next we determine whether` | 同号 `src`；原书 `node` 指代 inode，按上下文译出 |
| P0816-06 | `If the inode has transitioned` | 同号 `src` |
| P0816-07 | `This handles the CONFIG_CGROUP_WRITEBACK case` | 同号 `src` |
| P0816-08a | `We do this early` | 同号 `src`；跨页句上半 |

## PDF 物理页 817

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0817-01b | `acquire this at this stage` | 同号 `src`；跨页句下半；辅助提取误置代码围栏 |
| P0817-02 | `If the inode is already queued` | 同号 `src` |
| P0817-03 | `Next we check to see` | 同号 `src` |
| P0817-04 | `Finally, if the inode is in the process` | 同号 `src` |
| P0817-05 | `We always keep track` | 同号 `src` |
| P0817-06 | `An important nuance` | 同号 `src` |
| P0817-07 | `See Section 9.10.2` | 同号 `src` |
| P0817-08 | `NOTE The kernel counts time` | 同号 `src` |
| P0817-09 | `inode_io_list_move_locked() proceeds` | 同号 `src`；辅助提取误置代码围栏 |
| P0817-10 | `Each block device has` | 同号 `src` |
| P0817-11 | `We achieve this by first checking` | 同号 `src` |
| P0817-12 | `We then use the result` | 同号 `src` |

## PDF 物理页 818

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0818-01 | `10.4 Page Fault Dirty Tracking` | 同号 `src` |
| P0818-02 | 图 10-2 原页流程图及内部标签 | 同号 `src`；`page-0818-vector-snapshot.png` 保留图示；辅助提取的文字框内容不另算代码 |
| P0818-03 | `Figure 10-2` | 同号 `src` |
| P0818-04 | `We have already discussed` | 同号 `src` |
| P0818-05 | `We leverage the hardware memory management` | 同号 `src` |
| P0818-06 | `This is handled in wp_page_shared()` | 同号 `src` |
| P0818-07 | `As discussed in Section 9.1` | 同号 `src`；原书句末多余句点 |
| P0818-08 | `The majority of files systems` | 同号 `src` |
| P0818-09 | Listing 10-3, lines 3431–3433 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 819

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0819-01 | Listing 10-3, lines 3434–3442 | 同号 `src`；续上页代码 |
| P0819-02 | `Listing 10-3` | 同号 `src` |
| P0819-03 | `This function sets` | 同号 `src` |
| P0819-04 | Listing 10-4, lines 3425–3429 | 同号 `src`；代码原文 |
| P0819-05 | `Listing 10-4` | 同号 `src` |
| P0819-06 | `We have already discussed filemap_fault()` | 同号 `src` |
| P0819-07 | `However, we have yet to examine` | 同号 `src` |
| P0819-08 | Listing 10-5, lines 3399–3419 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 820

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0820-01 | Listing 10-5, lines 3420–3423 | 同号 `src`；续上页代码 |
| P0820-02 | `Listing 10-5` | 同号 `src` |
| P0820-03 | `This starts by invoking sb_start_pagefault()` | 同号 `src` |
| P0820-04 | Listing 10-6, lines 1909–1931 | 同号 `src`；代码原文；PDF 文字层长注释折行 |
| P0820-05 | `Listing 10-6` | 同号 `src` |
| P0820-06 | `The mtime and ctime` | 同号 `src` |
| P0820-07 | `Once the lock is acquired` | 同号 `src` |
| P0820-08 | `Once we have obtained` | 同号 `src` |
| P0820-09 | `We will examine this function shortly` | 同号 `src` |

## PDF 物理页 821

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0821-01 | Listing 10-7, lines 3065–3082 | 同号 `src`；代码原文 |
| P0821-02 | `Listing 10-7` | 同号 `src` |
| P0821-03 | `Once the page fault is complete` | 同号 `src`；`AAAAAA`／`BBBBBB`／`AAABBB` 示例逐项对应 |
| P0821-04 | `Regardless of what the kernel does` | 同号 `src` |
| P0821-05 | `For many modern file systems` | 同号 `src` |
| P0821-06 | `In some cases however` | 同号 `src` |

## PDF 物理页 822

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0822-01 | `In these cases` | 同号 `src` |
| P0822-02 | `This is achieved via` | 同号 `src`；原书 `predicated` 疑为 `predicate`，按语义译出 |
| P0822-03 | `This is required for a RAID 5 array` | 同号 `src` |
| P0822-04 | `If stable writes are required` | 同号 `src` |
| P0822-05 | `See also Section 10.10` | 同号 `src` |
| P0822-06 | `Returning to folio dirtying` | 同号 `src` |
| P0822-07 | Listing 10-8, lines 2717–2745 | 同号 `src`；代码原文，下页续；长注释的 PDF 文字层折行待校勘 |

## PDF 物理页 823

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0823-01 | Listing 10-8, lines 2746–2752 | 同号 `src`；续上页代码 |
| P0823-02 | `Listing 10-8` | 同号 `src` |
| P0823-03 | `We start by handling a race condition` | 同号 `src` |
| P0823-04 | `Again, this can be customised` | 同号 `src` |
| P0823-05 | Listing 10-9, lines 591–620 | 同号 `src`；代码原文，下页续；PDF 文字层折行待校勘，原注释 `It the page` 照录 |

## PDF 物理页 824

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0824-01 | Listing 10-9, lines 621–643 | 同号 `src`；续上页代码；原书行号 639／640 重复，照录 |
| P0824-02 | `Listing 10-9` | 同号 `src` |
| P0824-03 | `This starts by performing some block logic` | 同号 `src` |
| P0824-04 | `This operation is performed` | 同号 `src` |
| P0824-05 | `The actual dirtying` | 同号 `src` |
| P0824-06 | `These operations are only performed` | 同号 `src` |
| P0824-07 | `After the folio dirtying is complete` | 同号 `src`；原书 `Listing ??` 占位符照录 |

## PDF 物理页 825

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0825-01 | `This balancing is performed` | 同号 `src` |
| P0825-02 | `10.5 File Write Dirty Tracking` | 同号 `src` |
| P0825-03 | 图 10-3 原页流程图及内部标签 | 同号 `src`；`page-0825-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0825-04 | `Figure 10-3` | 同号 `src` |
| P0825-05a | `We have already discussed how files are read` | 同号 `src`；跨页句上半；原书此处称第 10.12 节为 above，照录 |

## PDF 物理页 826

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0826-01b | `ning the whole range of the write` | 同号 `src`；跨页句下半；辅助提取误作标题 |
| P0826-02 | `Assuming a file system exposes` | 同号 `src`；辅助提取误置代码围栏 |
| P0826-03 | `Again, the file system is free` | 同号 `src` |
| P0826-04 | `We discuss write synchronisation` | 同号 `src`；辅助提取误作标题 |
| P0826-05 | `We examine __generic_file_write_iter()` | 同号 `src`；辅助提取误作标题 |
| P0826-06 | Listing 10-10, lines 3779–3808 | 同号 `src`；代码原文，下页续；PDF 文字层长注释折行 |

## PDF 物理页 827

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0827-01 | Listing 10-10, lines 3809–3873 | 同号 `src`；续上页代码 |
| P0827-02 | `Listing 10-10` | 同号 `src` |
| P0827-03 | `This function first sets` | 同号 `src` |
| P0827-04 | `After the write is complete` | 同号 `src` |
| P0827-05 | `The actual ‘meat’` | 同号 `src` |
| P0827-06 | Listing 10-11, lines 3701–3717 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 828

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0828-01 | Listing 10-11, lines 3718–3769 | 同号 `src`；续上页代码，下页续 |

## PDF 物理页 829

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0829-01 | Listing 10-11, lines 3770–3776 | 同号 `src`；续上页代码 |
| P0829-02 | `Listing 10-11` | 同号 `src` |
| P0829-03 | `For brevity we will skip` | 同号 `src` |
| P0829-04 | `The function is divided into three key areas` | 同号 `src` |
| P0829-05 | `As usual, the write begin operation` | 同号 `src` |
| P0829-06 | Listing 10-12, lines 2100–2123 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 830

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0830-01 | Listing 10-12, lines 2124–2126 | 同号 `src`；续上页代码 |
| P0830-02 | `Listing 10-12` | 同号 `src` |
| P0830-03 | `This starts by actually pulling` | 同号 `src`；原书 `Listing ??` 照录 |
| P0830-04 | Listing 10-13, lines 111–118 | 同号 `src`；代码原文 |
| P0830-05 | `Listing 10-13` | 同号 `src` |
| P0830-06 | `The pagecache_get_page() function` | 同号 `src`；原书 `Listings starting with ??` 照录 |
| P0830-07 | `This sets the FGP_LOCK` | 同号 `src` |
| P0830-08 | `This means that this function` | 同号 `src` |
| P0830-09 | `block_write_begin() defers` | 同号 `src`；辅助提取误置代码围栏 |
| P0830-10 | `The __block_write_begin_int() function` | 同号 `src` |
| P0830-11 | `This function is very block I/O specific` | 同号 `src` |
| P0830-12 | `We now have all page cache folios` | 同号 `src` |
| P0830-13 | `Again, the file system has` | 同号 `src` |
| P0830-14 | `The generic_write_end() function` | 同号 `src` |
| P0830-15 | `The __block_commit_write() function` | 同号 `src` |

## PDF 物理页 831

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0831-01 | `However the key thing to note` | 同号 `src`；原书“below in Section 9.10.4”与章节顺序不符，照录；原书括号未闭合 |
| P0831-02 | `mark_buffer_dirty() also marks` | 同号 `src` |
| P0831-03 | `This explains clearly how writing a file` | 同号 `src` |
| P0831-04 | `10.6 Synchronising to Disk` | 同号 `src` |
| P0831-05 | `Sometimes a user needs` | 同号 `src` |
| P0831-06 | 图 10-4 原页同步调用图及内部标签 | 同号 `src`；`page-0831-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0831-07 | `Figure 10-4: Page Cache Synchronisation` | 同号 `src` |
| P0831-08 | `Key:` | 同号 `src`；图例下页续 |

## PDF 物理页 832

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0832-01 | `Denotes that A is a an entry point` | 同号 `src`；图例第一项，原书多余 `a` 照义译出 |
| P0832-02 | `Denotes that B is a function` | 同号 `src`；图例第二项 |
| P0832-03 | `*Note that we also include` | 同号 `src`；图注，原书 `Section 10-3` 疑为章节编号错误，照录 |
| P0832-04 | Listing 10-14, lines 2861–2877 | 同号 `src`；代码原文 |
| P0832-05 | `Listing 10-14` | 同号 `src` |
| P0832-06 | `This ultimately defers` | 同号 `src` |
| P0832-07 | `10.7 sync` | 同号 `src` |
| P0832-08 | `The most general means` | 同号 `src` |
| P0832-09 | Listing 10-15, lines 111–113 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 833

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0833-01 | Listing 10-15, lines 114–115 | 同号 `src`；续上页代码 |
| P0833-02 | `Listing 10-15` | 同号 `src` |
| P0833-03 | `This defers the core` | 同号 `src`；辅助提取误作标题 |
| P0833-04 | `Note that we keep track` | 同号 `src` |
| P0833-05 | Listing 10-16, lines 87–109 | 同号 `src`；代码原文 |
| P0833-06 | `Listing 10-16` | 同号 `src` |
| P0833-07 | `The function pipelines` | 同号 `src` |
| P0833-08 | `Wake up flusher threads` | 同号 `src`；列表项，辅助提取误断段 |
| P0833-09a | `Synchronously writeback` | 同号 `src`；列表项，跨页续 |

## PDF 物理页 834

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0834-01b | `10-39. This is the key function` | 同号 `src`；续上页列表项 |
| P0834-02 | `Synchronise super block metadata` | 同号 `src`；列表项，辅助提取误断词 |
| P0834-03 | `Synchronise blockdev device` | 同号 `src`；列表项，辅助提取误断词 |
| P0834-04 | `Laptop mode handling` | 同号 `src`；列表项 |
| P0834-05 | `10.8 syncfs` | 同号 `src` |
| P0834-06 | `The syncfs() system call` | 同号 `src` |
| P0834-07 | Listing 10-17, lines 25–51 | 同号 `src`；代码原文，下页续；PDF 文字层长注释折行 |

## PDF 物理页 835

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0835-01 | Listing 10-17, lines 52–71 | 同号 `src`；续上页代码 |
| P0835-02 | `Listing 10-17` | 同号 `src` |
| P0835-03 | `This proceeds only if` | 同号 `src` |
| P0835-04 | `Initiate folio writeback` | 同号 `src`；列表项 |
| P0835-05 | `Initiate super block synchronisation` | 同号 `src`；列表项 |
| P0835-06 | `Initiate blockdev synchronisation` | 同号 `src`；列表项 |
| P0835-07 | `Wait on folio writeback` | 同号 `src`；列表项，原书 `each to operation` 语法残缺，按上下文谨慎译出 |
| P0835-08 | `Wait on super block synchronisation` | 同号 `src`；列表项 |
| P0835-09a | `Wait on blockdev synchronisation` | 同号 `src`；列表项，跨页续 |

## PDF 物理页 836

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0836-01b | `filemap_write_and_wait()` | 同号 `src`；续上页列表项 |
| P0836-02 | `10.9 fsync` | 同号 `src` |
| P0836-03 | `Synchronisation can be performed` | 同号 `src` |
| P0836-04 | `Both of these functions` | 同号 `src` |
| P0836-05 | Listing 10-18, lines 206–216 | 同号 `src`；代码原文 |
| P0836-06 | `Listing 10-18` | 同号 `src` |
| P0836-07 | `This increments the reference count` | 同号 `src` |
| P0836-08 | `The vfs_fsync() function` | 同号 `src` |
| P0836-09 | Listing 10-19, lines 169–180 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 837

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0837-01 | Listing 10-19, lines 181–189 | 同号 `src`；续上页代码 |
| P0837-02 | `Listing 10-19` | 同号 `src` |
| P0837-03 | `This defers the fsync operation` | 同号 `src` |
| P0837-04 | `As always, file systems` | 同号 `src`；原书 `Listing ??` 照录 |
| P0837-05 | Listing 10-20, lines 1140–1160 | 同号 `src`；代码原文 |
| P0837-06 | `Listing 10-20` | 同号 `src` |
| P0837-07 | `This defers the heavy lifting` | 同号 `src` |
| P0837-08 | Listing 10-21, lines 1096–1098 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 838

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0838-01 | Listing 10-21, lines 1099–1137 | 同号 `src`；续上页代码，文字层长注释折行 |
| P0838-02 | `Listing 10-21` | 同号 `src` |
| P0838-03 | `This performs the write` | 同号 `src`；辅助提取误作标题 |
| P0838-04 | `We acquire the inode lock` | 同号 `src` |

## PDF 物理页 839

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0839-01 | `Now we have the inode lock` | 同号 `src` |
| P0839-02 | `We also cover the edge case` | 同号 `src` |
| P0839-03 | `Finally, we retrieve` | 同号 `src` |
| P0839-04 | `10.10 Writing Back to Disk` | 同号 `src` |
| P0839-05 | `The code paths which perform` | 同号 `src`；辅助提取整页快照并非原书图示，不另算源单元 |

## PDF 物理页 840

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0840-01 | 图 10-5 原页流程图及内部标签 | 同号 `src`；`page-0840-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0840-02 | `Figure 10-5` | 同号 `src` |
| P0840-03 | `There are two principle means` | 同号 `src`；原书 `principle` 应为 `principal`，按语义译出 |
| P0840-04 | `However from the kernel’s perspective` | 同号 `src` |
| P0840-05a | `Both however must interact` | 同号 `src`；跨页句上半 |

## PDF 物理页 841

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0841-01b | `writeback work which can be throttled` | 同号 `src`；跨页句下半，辅助提取误作标题 |
| P0841-02 | `The only instance in which` | 同号 `src` |
| P0841-03 | `We examine the struct bdi_writeback type` | 同号 `src` |
| P0841-04 | Listing 10-22, lines 83–137 | 同号 `src`；代码原文，下页续；PDF 文字层长注释折行 |

## PDF 物理页 842

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0842-01 | Listing 10-22, lines 138–163 | 同号 `src`；续上页代码，文字层长注释折行 |
| P0842-02 | `Listing 10-22` | 同号 `src` |
| P0842-03 | `We already discussed the b_dirty list` | 同号 `src` |
| P0842-04 | `We also maintain a great many statistics` | 同号 `src`；原书 `Section ??` 照录 |
| P0842-05 | `The key fields for background writeback` | 同号 `src` |
| P0842-06 | `Ultimately writeback is performed` | 同号 `src` |
| P0842-07 | `However, when specifying writeback` | 同号 `src` |
| P0842-08 | `This is achieved by the struct wb_writeback_work` | 同号 `src` |
| P0842-09 | `When work in addition` | 同号 `src` |
| P0842-10 | `No matter what path is taken` | 同号 `src` |
| P0842-11 | Listing 10-23, lines 2457–2458 | 同号 `src`；代码原文，下页续；文字层签名折行 |

## PDF 物理页 843

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0843-01 | Listing 10-23, lines 2459–2492 | 同号 `src`；续上页代码，长注释文字层折行 |
| P0843-02 | `Listing 10-23` | 同号 `src` |
| P0843-03 | `We start by obtaining` | 同号 `src` |
| P0843-04 | `We maintain an estimate` | 同号 `src` |
| P0843-05 | `Before writeback we set` | 同号 `src` |
| P0843-06a | `We then enter a loop` | 同号 `src`；跨页句上半 |

## PDF 物理页 844

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0844-01b | `try’s struct address_space_operations` | 同号 `src`；跨页句下半，辅助提取误作标题 |
| P0844-02 | `The loop continues only if` | 同号 `src` |
| P0844-03 | `In this instance reclaim behaviour` | 同号 `src` |
| P0844-04 | `Finally, if we are within the bandwidth interval` | 同号 `src`；原书 within 与清单中 `time_is_before_jiffies()` 的触发条件疑有出入，待复核 |
| P0844-05 | `Regardless of whether generic_writepages()` | 同号 `src` |
| P0844-06 | `Before examining write_cache_pages()` | 同号 `src` |
| P0844-07 | Listing 10-24, lines 45–70 | 同号 `src`；代码原文，下页续；文字层长注释折行 |

## PDF 物理页 845

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0845-01 | Listing 10-24, lines 71–102 | 同号 `src`；续上页代码 |
| P0845-02 | `Listing 10-24` | 同号 `src` |
| P0845-03 | `Examining each field` | 同号 `src` |
| P0845-04 | `nr_to_write` | 同号 `src`；字段项 |
| P0845-05 | `pages_skipped` | 同号 `src`；字段项 |
| P0845-06 | `range_start` | 同号 `src`；字段项 |
| P0845-07 | `range_end` | 同号 `src`；字段项 |
| P0845-08 | `sync_mode` | 同号 `src`；字段项 |
| P0845-09 | `for_kupdate` | 同号 `src`；字段项 |
| P0845-10 | `for_background` | 同号 `src`；字段项；原书 `v.dirty_background_bytes` 疑为配置名笔误，照录 |
| P0845-11 | `tagged_writepages` | 同号 `src`；字段项 |
| P0845-12 | `for_reclaim` | 同号 `src`；字段项 |
| P0845-13 | `range_cyclic` | 同号 `src`；字段项 |
| P0845-14a | `for_sync` | 同号 `src`；字段项，跨页续 |

## PDF 物理页 846

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0846-01b | `function handles this separately` | 同号 `src`；续上页字段项 |
| P0846-02 | `unpinned_fscache_wb` | 同号 `src`；字段项，辅助提取误作标题 |
| P0846-03 | `Now we have examined` | 同号 `src` |
| P0846-04 | Listing 10-25, lines 2250–2285 | 同号 `src`；代码原文，下页续；长注释文字层折行 |

## PDF 物理页 847

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0847-01 | Listing 10-25, lines 2286–2312 | 同号 `src`；续上页代码 |
| P0847-02 | `Listing 10-25` | 同号 `src` |
| P0847-03 | `Note that the function is passed` | 同号 `src` |
| P0847-04 | `The function operations on batches` | 同号 `src`；原书 operations 疑为 operates，按语义译出 |
| P0847-05 | `We then set the start and end page indexes` | 同号 `src` |
| P0847-06 | `If the operation is cyclic` | 同号 `src` |
| P0847-07a | `In non-cyclic mode` | 同号 `src`；跨页句上半 |

## PDF 物理页 848

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0848-01b | `setting range_whole to true` | 同号 `src`；跨页句下半，辅助提取误作标题 |
| P0848-02 | `Finally, we determine how to identify` | 同号 `src` |
| P0848-03 | `As discussed above` | 同号 `src`；辅助提取误作标题 |
| P0848-04 | `Next we examine the core loop` | 同号 `src`；辅助提取误作标题 |
| P0848-05 | Listing 10-26, lines 2313–2346 | 同号 `src`；代码原文，下页续；PDF 文字层长注释折行 |

## PDF 物理页 849

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0849-01 | Listing 10-26, lines 2347–2392 | 同号 `src`；续上页代码，下页续；文字层长注释折行 |

## PDF 物理页 850

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0850-01 | Listing 10-26, lines 2393–2400 | 同号 `src`；续上页代码 |
| P0850-02 | `Listing 10-26` | 同号 `src` |
| P0850-03 | `This starts by looking up` | 同号 `src` |
| P0850-04 | `If no pages were retrieved` | 同号 `src` |
| P0850-05 | `Note that, since we’ve updated` | 同号 `src` |
| P0850-06 | `We are about to mark` | 同号 `src` |
| P0850-07 | `Equally, if the folio is marked` | 同号 `src` |
| P0850-08 | `It is however possible` | 同号 `src` |
| P0850-09 | `If this is a synchronous operation` | 同号 `src` |
| P0850-10 | `After a sanity check` | 同号 `src` |
| P0850-11 | `This way, if a file write` | 同号 `src` |
| P0850-12a | `NOTE When a page fault occurs` | 同号 `src`；跨页注释上半 |

## PDF 物理页 851

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0851-01b | `further writes to the folio` | 同号 `src`；跨页注释下半 |
| P0851-02 | `Note that on page fault` | 同号 `src` |
| P0851-03 | `This renders the correct ‘cleaning’` | 同号 `src`；原书 `into it is complete` 疑为 `until`，按语义译出 |
| P0851-04 | `If we are unable to mark` | 同号 `src` |
| P0851-05 | `Otherwise, we invoke` | 同号 `src` |
| P0851-06 | `Note that importantly` | 同号 `src`；关于 `AOP_WRITEPAGE_ACTIVATE` 的原书表述照录待复核 |
| P0851-07 | `Regardless of the implementation` | 同号 `src` |
| P0851-08 | `Equally, when the I/O operation` | 同号 `src` |
| P0851-09 | `Next we have some rather fragile error handling` | 同号 `src` |
| P0851-10 | `However in the case` | 同号 `src` |
| P0851-11 | `Finally, if we have reached` | 同号 `src` |
| P0851-12 | `Once the loop is complete` | 同号 `src` |
| P0851-13 | Listing 10-27, lines 2402–2403 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 852

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0852-01 | Listing 10-27, lines 2404–2413 | 同号 `src`；续上页代码 |
| P0852-02 | `Listing 10-27` | 同号 `src` |
| P0852-03 | `If the range is cyclic and we were not able` | 同号 `src`；原书 `nr_pages` 与结构体字段 `nr_to_write` 不一致，照录待复核 |
| P0852-04 | `If the range was cyclic` | 同号 `src`；同上 |
| P0852-05 | `Finally we have the edge case` | 同号 `src` |
| P0852-06 | `By doing this` | 同号 `src` |
| P0852-07 | `We examine __folio_start_writeback()` | 同号 `src` |
| P0852-08 | Listing 10-28, lines 2955–2971 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 853

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0853-01 | Listing 10-28, lines 2972–3016 | 同号 `src`；续上页代码 |
| P0853-02 | `Listing 10-28` | 同号 `src` |
| P0853-03 | `This sets the folio’s writeback flag` | 同号 `src` |
| P0853-04 | `Except in an edge case specific to ext4` | 同号 `src` |
| P0853-05 | `It also invokes sb_mark_inode_writeback()` | 同号 `src` |
| P0853-06 | `When the writeback has completed` | 同号 `src` |
| P0853-07 | Listing 10-29, lines 2910–2919 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 854

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0854-01 | Listing 10-29, lines 2920–2953 | 同号 `src`；续上页代码 |
| P0854-02 | `Listing 10-29` | 同号 `src` |
| P0854-03 | `This is more or less the inverse` | 同号 `src`；原书 `block’s writeback list` 重复，译文按同一链表处理 |
| P0854-04 | `Finally, we examine` | 同号 `src` |
| P0854-05 | Listing 10-30, lines 2812–2824 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 855

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0855-01 | Listing 10-30, lines 2825–2874 | 同号 `src`；续上页代码，下页续 |

## PDF 物理页 856

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0856-01 | Listing 10-30, lines 2879–2885 | 同号 `src`；续上页代码 |
| P0856-02 | `Listing 10-30` | 同号 `src` |
| P0856-03 | `This starts by checking` | 同号 `src` |
| P0856-04 | `If not then the operation is simple` | 同号 `src` |
| P0856-05 | `As can be determined` | 同号 `src` |
| P0856-06 | `We perform the most critical task` | 同号 `src` |
| P0856-07 | `At this point` | 同号 `src` |
| P0856-08 | `Writes via write()` | 同号 `src` |
| P0856-09 | `This provides a guarantee` | 同号 `src` |
| P0856-10 | `As the comment suggest` | 同号 `src` |
| P0856-11 | `This serialises any possible race` | 同号 `src` |
| P0856-12 | `Once this is done` | 同号 `src` |

## PDF 物理页 857

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0857-01 | `As the comment states` | 同号 `src` |
| P0857-02 | `10.11 File System and Background Writeback` | 同号 `src` |
| P0857-03 | `When folios are dirtied` | 同号 `src`；原书称第 10.12 节，照录 |
| P0857-04 | `This is how most writeback` | 同号 `src` |
| P0857-05 | `The exception to this rule` | 同号 `src` |
| P0857-06 | `We examine how the process` | 同号 `src` |
| P0857-07 | 图 10-6 原页工作队列和脏 inode 链表图 | 同号 `src`；`page-0857-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0857-08 | `Figure 10-6` | 同号 `src` |
| P0857-09 | `The process of file system level writeback` | 同号 `src` |
| P0857-10 | `All struct bdi_writeback objects` | 同号 `src`；辅助提取误置代码围栏 |
| P0857-11 | `NOTE Work queues are a generic means` | 同号 `src` |

## PDF 物理页 858

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0858-01 | `The bdi_wq work queue` | 同号 `src`；辅助提取误作标题 |
| P0858-02 | Listing 10-31, lines 234–241 | 同号 `src`；代码原文 |
| P0858-03 | `Listing 10-31` | 同号 `src` |
| P0858-04 | `This function allocates a work queue` | 同号 `src` |
| P0858-05 | `Before any folios are dirtied` | 同号 `src` |
| P0858-06 | `We keep track of whether` | 同号 `src`；原书称 `status` 字段，而结构体代码为 `state`，照录待复核 |
| P0858-07 | `As a result, no writeback work` | 同号 `src` |
| P0858-08 | Listing 10-32, lines 244–257 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 859

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0859-01 | Listing 10-32, lines 258–267 | 同号 `src`；续上页代码 |
| P0859-02 | `Listing 10-32` | 同号 `src` |
| P0859-03 | `This checks to see` | 同号 `src` |
| P0859-04 | `The time interval is based` | 同号 `src` |
| P0859-05 | `When each struct bdi_writeback object` | 同号 `src` |
| P0859-06 | `We will examine this in Listing 10-44` | 同号 `src` |
| P0859-07 | `The periodic background writeback` | 同号 `src` |
| P0859-08 | `When synchronisation wakes up` | 同号 `src` |
| P0859-09 | Listing 10-33, lines 135–141 | 同号 `src`；代码原文 |
| P0859-10 | `Listing 10-33` | 同号 `src` |
| P0859-11 | `This function uses mod_delayed_work()` | 同号 `src` |

## PDF 物理页 860

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0860-01 | `When file system super blocks` | 同号 `src` |
| P0860-02 | Listing 10-34, lines 159–176 | 同号 `src`；代码原文 |
| P0860-03 | `Listing 10-34` | 同号 `src` |
| P0860-04 | `This starts by incrementing` | 同号 `src` |
| P0860-05 | `If the struct bdi_writeback object is registered` | 同号 `src` |
| P0860-06 | `if the struct bdi_writeback is not registered` | 同号 `src` |
| P0860-07 | `Note that when a BDI device` | 同号 `src` |
| P0860-08 | `Before diving into the implementation` | 同号 `src`；辅助提取整页快照并非原书图示，不另算源单元 |

## PDF 物理页 861

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0861-01 | 图 10-7 原页流程图及内部标签 | 同号 `src`；`page-0861-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0861-02 | `Figure 10-7` | 同号 `src` |
| P0861-03 | `This diagram shows all` | 同号 `src` |
| P0861-04 | `We have explored the various means` | 同号 `src` |
| P0861-05 | `The flusher threads are also awoken` | 同号 `src` |
| P0861-06a | `When the vm.dirty_background_ratio` | 同号 `src`；跨页句上半 |

## PDF 物理页 862

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0862-01b | `balance_dirty_pages()` | 同号 `src`；跨页句下半 |
| P0862-02 | `We have also previously explored` | 同号 `src` |
| P0862-03 | `We note that the actual worker function` | 同号 `src` |
| P0862-04 | `We examine the function which wakes up` | 同号 `src` |
| P0862-05 | Listing 10-35, lines 2266–2282 | 同号 `src`；代码原文 |
| P0862-06 | `Listing 10-35` | 同号 `src` |
| P0862-07 | `We disregard the blk_flush_plug()` | 同号 `src` |
| P0862-08 | `The key thing to note here` | 同号 `src` |
| P0862-09 | Listing 10-36, lines 2246–2252 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 863

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0863-01 | Listing 10-36, lines 2253–2256 | 同号 `src`；续上页代码 |
| P0863-02 | `Listing 10-36` | 同号 `src` |
| P0863-03 | `This function starts by invoking bdi_has_dirty_io()` | 同号 `src` |
| P0863-04 | Listing 10-37, lines 1188–1207 | 同号 `src`；代码原文；签名文字层折行 |
| P0863-05 | `Listing 10-37` | 同号 `src` |
| P0863-06 | `If the struct bdi_writeback object does not have` | 同号 `src` |
| P0863-07 | `As the comment suggests` | 同号 `src`；原书称这里同时设置及清除 `WB_start_all`，而清单只见设置，照录待复核 |
| P0863-08a | `Finally we invoke wb_wakeup()` | 同号 `src`；跨页句上半 |

## PDF 物理页 864

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0864-01b | `we maintain the struct bdi_writeback->work_list` | 同号 `src`；跨页句下半 |
| P0864-02 | Listing 10-38, lines 39–56 | 同号 `src`；代码原文 |
| P0864-03 | `Listing 10-38` | 同号 `src` |
| P0864-04 | `This is a subset` | 同号 `src` |
| P0864-05 | `nr_pages` | 同号 `src`；字段项，辅助提取误置代码围栏的续句已还原 |
| P0864-06 | `sb` | 同号 `src`；字段项 |
| P0864-07 | `list` | 同号 `src`；字段项，辅助提取误置代码围栏 |
| P0864-08 | `done` | 同号 `src`；字段项 |
| P0864-09 | `auto_free` | 同号 `src`；字段项；辅助提取与前一项连成一句 |
| P0864-10 | `Importantly, while the actual underlying writeback` | 同号 `src` |

## PDF 物理页 865

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0865-01 | `Let’s examine how struct bdi_writeback->work_list` | 同号 `src` |
| P0865-02 | `Let’s start by examining sync_inodes_sb()` | 同号 `src`；辅助提取误作标题 |
| P0865-03 | Listing 10-39, lines 2660–2697 | 同号 `src`；代码原文 |
| P0865-04 | `Listing 10-39` | 同号 `src` |

## PDF 物理页 866

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0866-01 | `This establishes a struct wb_writeback_work` | 同号 `src` |
| P0866-02 | `A struct wb_completion object` | 同号 `src` |
| P0866-03 | `If the block device is unspecified` | 同号 `src` |
| P0866-04 | `After acquiring the appropriate lock` | 同号 `src` |
| P0866-05 | `We examine the asynchronous version` | 同号 `src`；辅助提取误作标题 |
| P0866-06 | Listing 10-40, lines 2628–2640 | 同号 `src`；代码原文 |
| P0866-07 | `Listing 10-40` | 同号 `src` |
| P0866-08 | `This function obtains an upper bound` | 同号 `src`；原书称 `get_nr_dirty_inodes()`，而代码为 `get_nr_dirty_pages()`，照录待复核 |
| P0866-09 | Listing 10-41, lines 2610–2617 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 867

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0867-01 | Listing 10-41, lines 2618–2625 | 同号 `src`；续上页代码 |
| P0867-02 | `Listing 10-41` | 同号 `src` |
| P0867-03 | `This performs writeback without synchronisation` | 同号 `src`；辅助提取误作标题 |
| P0867-04 | Listing 10-42, lines 2588–2608 | 同号 `src`；代码原文 |
| P0867-05 | `Listing 10-42` | 同号 `src` |
| P0867-06 | `This resembles sync_inodes_sb()` | 同号 `src` |
| P0867-07 | `In each case` | 同号 `src`；辅助提取误作标题 |
| P0867-08 | Listing 10-43, lines 925–930 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 868

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0868-01 | Listing 10-43, lines 931–976 | 同号 `src`；续上页代码，下页续；原书注释 `nr_page` 与字段 `nr_pages` 不一致，照录 |

## PDF 物理页 869

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0869-01 | Listing 10-43, lines 977–1002 | 同号 `src`；续上页代码，PDF 文字层长注释折行 |
| P0869-02 | `Listing 10-43` | 同号 `src` |
| P0869-03 | `This function is meaningful only` | 同号 `src` |
| P0869-04 | `This ultimately invokes wb_queue_work()` | 同号 `src` |
| P0869-05 | `An interesting point to note` | 同号 `src` |

## PDF 物理页 870

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0870-01 | `10.12 Flusher Thread Operation` | 同号 `src` |
| P0870-02 | `We have now explored` | 同号 `src` |
| P0870-03 | Listing 10-44, lines 2201–2240 | 同号 `src`；代码原文 |
| P0870-04 | `Listing 10-44` | 同号 `src` |

## PDF 物理页 871

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0871-01 | `The flusher thread is implemented` | 同号 `src`；原书 wait queue 与此处 work queue 语境疑有混用，照录待复核 |
| P0871-02 | `If you examine running processes` | 同号 `src` |
| P0871-03 | Listing 10-45, procfs command and output | 同号 `src`；命令与输出原文 |
| P0871-04 | `Listing 10-45` | 同号 `src` |
| P0871-05 | `This thread is not used outside` | 同号 `src`；原书再次称 wait queue，照录待复核 |
| P0871-06 | `These kernel threads are only guaranteed` | 同号 `src` |
| P0871-07 | `Taking the example of kworker/u32:0-events_unbound` | 同号 `src` |
| P0871-08 | `As a result of this rescuer thread mechanism` | 同号 `src` |
| P0871-09 | `If it is not` | 同号 `src` |
| P0871-10 | `We invoke wb_do_writeback()` | 同号 `src` |
| P0871-11 | `If the rescuer thread is in use` | 同号 `src` |
| P0871-12 | `Finally the function must reschedule itself` | 同号 `src` |

## PDF 物理页 872

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0872-01 | `If, despite looping on writeback` | 同号 `src` |
| P0872-02 | `We examine the code paths` | 同号 `src` |
| P0872-03 | 图 10-8 原页调用图及内部标签 | 同号 `src`；`page-0872-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0872-04 | `Figure 10-8` | 同号 `src` |
| P0872-05 | `NOTE queue_io() is called` | 同号 `src` |
| P0872-06 | `Ultimately the task of the functions` | 同号 `src` |

## PDF 物理页 873

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0873-01 | `Dirtied inodes transition` | 同号 `src` |
| P0873-02 | `We examine how these transition` | 同号 `src` |
| P0873-03 | 图 10-9 原页链表生命周期图及内部标签 | 同号 `src`；`page-0873-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0873-04 | `Figure 10-9` | 同号 `src` |
| P0873-05 | `A folio that is written back` | 同号 `src` |
| P0873-06 | `Dirtying` | 同号 `src`；原书两处 `Section` 无节号，照录待复核 |
| P0873-07 | `Queueing` | 同号 `src`；原书括号未闭合，按语义译出 |
| P0873-08a | `Submitting` | 同号 `src`；跨页列表项上半 |

## PDF 物理页 874

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0874-01b | `tem writeback` | 同号 `src`；续上页列表项 |
| P0874-02 | `Requeueing` | 同号 `src`；列表项 |
| P0874-03 | `Dequeueing` | 同号 `src`；列表项 |
| P0874-04 | `NOTE An important point` | 同号 `src` |
| P0874-05 | `In exploring this lifecycle` | 同号 `src` |
| P0874-06 | Listing 10-46, lines 1405–1429 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 875

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0875-01 | Listing 10-46, lines 1430–1432 | 同号 `src`；续上页代码 |
| P0875-02 | `Listing 10-46` | 同号 `src` |
| P0875-03 | `Note that this function is parameterised` | 同号 `src` |
| P0875-04 | `This varies depending on the caller` | 同号 `src` |
| P0875-05 | `Importantly, queue_io()` | 同号 `src` |
| P0875-06 | `Note that writeback_sb_inodes()` | 同号 `src` |
| P0875-07 | `Next, inodes which are older` | 同号 `src` |
| P0875-08 | Listing 10-47, lines 1350–1368 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 876

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0876-01 | Listing 10-47, lines 1369–1403 | 同号 `src`；续上页代码，文字层长注释折行 |
| P0876-02 | `Listing 10-47` | 同号 `src`；辅助提取误置代码围栏 |
| P0876-03 | `The delaying_queue parameter` | 同号 `src`；辅助提取误置代码围栏 |
| P0876-04 | `The function loops through dirty inodes` | 同号 `src` |
| P0876-05a | `This traversal assumes` | 同号 `src`；跨页句上半 |

## PDF 物理页 877

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0877-01b | `an inode is placed at the front` | 同号 `src`；跨页句下半 |
| P0877-02 | `Traversing the list in reverse` | 同号 `src`；辅助提取遗漏整句，直接核对 PDF 原页恢复 |
| P0877-03 | `ABCD` | 同号 `src`；PDF 原页列表样例 |
| P0877-04 | `After each iteration` | 同号 `src`；辅助提取遗漏引介句，直接核对 PDF 原页恢复 |
| P0877-05 | `D / CD / BCD / ABCD` | 同号 `src`；PDF 原页四步列表样例，辅助提取漏 `D` |
| P0877-06 | `And therefore the order` | 同号 `src` |
| P0877-07 | `The inode has the I_SYNC_QUEUED flag` | 同号 `src` |
| P0877-08 | `Finally in this loop` | 同号 `src` |
| P0877-09 | `If we are dealing with inodes` | 同号 `src` |
| P0877-10 | `The final loop iterates backwards` | 同号 `src` |
| P0877-11 | `Consider a b_dirty list` | 同号 `src` |
| P0877-12 | `a1 a2 b1 a3 c1 c2 b2 a4` | 同号 `src`；PDF 原页样例，辅助提取丢空格 |
| P0877-13 | `In the first iteration` | 同号 `src` |
| P0877-14 | `a4 / a3 a4 / a2 a3 a4 / a1 a2 a3 a4` | 同号 `src`；PDF 原页逐步样例 |
| P0877-15 | `This leaves tmp as follows` | 同号 `src` |
| P0877-16 | `We next append entries` | 同号 `src` |
| P0877-17 | `b2 a1 a2 a3 a4 / b1 b2 a1 a2 a3 a4` | 同号 `src`；PDF 原页逐步样例 |
| P0877-18 | `Finally, we are left` | 同号 `src` |
| P0877-19 | `Which trivially gets prepended` | 同号 `src` |
| P0877-20 | `c2 b1 b2 a1 a2 a3 a4 / c1 c2 b1 b2 a1 a2 a3 a4` | 同号 `src`；PDF 原页逐步样例 |

## PDF 物理页 878

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0878-01 | `When we examine writeback_sb_inodes()` | 同号 `src` |
| P0878-02 | `Finally, the function returns a boolean value` | 同号 `src`；清单返回 `int moved`，原书称布尔值照录待复核 |
| P0878-03 | `Returning to queue_io()` | 同号 `src` |
| P0878-04 | Listing 10-48, lines 85–96 | 同号 `src`；代码原文 |
| P0878-05 | `Listing 10-48` | 同号 `src` |
| P0878-06 | `This function returns a boolean` | 同号 `src` |
| P0878-07 | `However, queue_io() ignores` | 同号 `src`；原书 `flags` 与清单 `state` 字段不一致，照录 |
| P0878-08 | `NOTE We can observe` | 同号 `src` |
| P0878-09 | `Now we have examined inode queuing` | 同号 `src` |
| P0878-10 | Listing 10-49, lines 1951–1952 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 879

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0879-01 | Listing 10-49, lines 1953–1971 | 同号 `src`；续上页代码 |
| P0879-02 | `Listing 10-49` | 同号 `src` |
| P0879-03 | `This function establishes struct wb_writeback_work` | 同号 `src` |
| P0879-04 | `We acquire struct bdi_writeback->list_lock` | 同号 `src` |
| P0879-05 | `In this instance the actual writeback` | 同号 `src` |
| P0879-06 | `Having examined this emergency writeback mode` | 同号 `src` |
| P0879-07 | Listing 10-50, lines 2171–2184 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 880

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0880-01 | Listing 10-50, lines 2185–2199 | 同号 `src`；续上页代码 |
| P0880-02 | `Listing 10-50` | 同号 `src`；辅助提取误置代码围栏 |
| P0880-03 | `During core writeback` | 同号 `src`；辅助提取误置代码围栏 |
| P0880-04 | `The function starts by looping` | 同号 `src`；原书 `Listing ??` 照录 |
| P0880-05 | Listing 10-51, lines 2078–2093 | 同号 `src`；代码原文 |
| P0880-06 | `Listing 10-51` | 同号 `src` |
| P0880-07 | `This is the mirror image` | 同号 `src` |

## PDF 物理页 881

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0881-01 | `Each time an entry is retrieved` | 同号 `src` |
| P0881-02 | `Each individual work entry` | 同号 `src` |
| P0881-03 | `This is vital` | 同号 `src` |
| P0881-04 | `After each work item is processed` | 同号 `src` |
| P0881-05 | `Once these work list items` | 同号 `src` |
| P0881-06 | `The wb_check_start_all() function` | 同号 `src` |
| P0881-07 | Listing 10-52, lines 2147–2168 | 同号 `src`；代码原文 |
| P0881-08 | `Listing 10-52` | 同号 `src` |
| P0881-09 | `This uses get_nr_dirty_pages()` | 同号 `src` |

## PDF 物理页 882

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0882-01 | `The work is cyclic` | 同号 `src` |
| P0882-02 | `The work is only performed` | 同号 `src`；原书 `Listing Listing` 重复，照录 |
| P0882-03 | `Ultimately the function` | 同号 `src` |
| P0882-04 | `The wb_check_background_flush() function` | 同号 `src`；原书 `Listing ??` 照录 |
| P0882-05 | Listing 10-53, lines 2095–2111 | 同号 `src`；代码原文 |
| P0882-06 | `Listing 10-53` | 同号 `src` |
| P0882-07 | `This determines whether` | 同号 `src` |
| P0882-08 | `We indicate that this operation` | 同号 `src` |
| P0882-09 | `These prior functions` | 同号 `src`；原书 `Listing ??` 照录 |
| P0882-10 | Listing 10-54, lines 2113–2117 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 883

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0883-01 | Listing 10-54, lines 2118–2145 | 同号 `src`；续上页代码 |
| P0883-02 | `Listing 10-54` | 同号 `src` |
| P0883-03 | `The vm.dirty_expire_centisecs tunable` | 同号 `src`；原书将 `dirty_expire` 对应 `dirty_writeback_interval`，与代码及前文疑有出入，照录待复核 |
| P0883-04 | `Otherwise, before proceeding` | 同号 `src`；同上 |
| P0883-05 | `We indicate that the writeback` | 同号 `src` |
| P0883-06 | `Again we initiate a cyclic writeback` | 同号 `src` |
| P0883-07 | Listing 10-55, lines 1973–1975 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 884

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0884-01 | Listing 10-55, lines 1976–2022 | 同号 `src`；续上页代码，下页续；长注释文字层折行 |

## PDF 物理页 885

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0885-01 | Listing 10-55, lines 2023–2071 | 同号 `src`；续上页代码，下页续 |

## PDF 物理页 886

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0886-01 | Listing 10-55, lines 2072–2076 | 同号 `src`；续上页代码 |
| P0886-02 | `Listing 10-55` | 同号 `src` |
| P0886-03 | `NOTE Moving forward` | 同号 `src`；PDF 原页 `inlvboldbackground` 疑为排版残留且 `vm.background_ratio`／`vm.background_bytes` 与前文名称不同，英文保留待复核 |
| P0886-04 | `This function loops until` | 同号 `src` |
| P0886-05 | `We examine the details` | 同号 `src` |

## PDF 物理页 887

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0887-01 | 图 10-10 原页流程图及内部标签 | 同号 `src`；`page-0887-vector-snapshot.png` 保留图示，辅助提取的文字框内容不另算代码 |
| P0887-02 | `Figure 10-10` | 同号 `src` |

## PDF 物理页 888

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0888-01 | `NOTE An important nuance` | 同号 `src`；原书称新变脏 inode 会被处理、并称避免活锁，语义疑有张力，照录待复核 |
| P0888-02 | `This operates in a loop` | 同号 `src` |
| P0888-03 | `Note that the function relies` | 同号 `src` |
| P0888-04 | `Equally, writeback_sb_inodes()` | 同号 `src` |
| P0888-05 | `If this is a background writeback` | 同号 `src`；原书称 `dirtied_when` 参数，此处代码为 `dirtied_before`，照录待复核 |
| P0888-06 | `It is here where` | 同号 `src` |
| P0888-07 | `We partition inodes` | 同号 `src` |
| P0888-08 | `As discussed around` | 同号 `src` |
| P0888-09 | `As further inodes might have been dirtied` | 同号 `src` |
| P0888-10 | `If no progress is made` | 同号 `src` |
| P0888-11 | `These may be due to` | 同号 `src` |

## PDF 物理页 889

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0889-01 | `This failing to have occurred` | 同号 `src` |
| P0889-02 | `This is performed by inode_sleep_on_writeback()` | 同号 `src` |
| P0889-03 | `We next examine the function` | 同号 `src` |
| P0889-04 | Listing 10-56, lines 1917–1949 | 同号 `src`；代码原文，文字层长注释折行 |
| P0889-05 | `Listing 10-56` | 同号 `src` |

## PDF 物理页 890

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0890-01 | `This function simply iterates` | 同号 `src` |
| P0890-02 | `It then attempts to acquire` | 同号 `src` |
| P0890-03 | `Each inode is then subject` | 同号 `src` |
| P0890-04 | `This function is rate-limited` | 同号 `src` |
| P0890-05 | `This allows for the function` | 同号 `src` |
| P0890-06 | `Now we have examined` | 同号 `src` |
| P0890-07 | Listing 10-57, lines 1763–1786 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 891

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0891-01 | Listing 10-57, lines 1787–1788 | 同号 `src`；续上页代码 |
| P0891-02 | `Listing 10-57` | 同号 `src` |
| P0891-03 | `The writeback core` | 同号 `src` |
| P0891-04 | `We always specify the entire range` | 同号 `src` |
| P0891-05 | `At this stage we do not specify` | 同号 `src` |
| P0891-06 | `We note the start time` | 同号 `src` |
| P0891-07 | Listing 10-58, lines 1790–1818 | 同号 `src`；代码原文，下页续；长注释文字层折行 |

## PDF 物理页 892

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0892-01 | Listing 10-58, lines 1819–1852 | 同号 `src`；续上页代码；文字层签名／注释折行 |
| P0892-02 | `Listing 10-58` | 同号 `src` |
| P0892-03 | `We iterate through each struct inode` | 同号 `src` |
| P0892-04 | `We then perform a series` | 同号 `src` |

## PDF 物理页 893

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0893-01 | `In order to put this check in context` | 同号 `src` |
| P0893-02 | `In the former case` | 同号 `src` |
| P0893-03 | `When we queue inodes` | 同号 `src` |
| P0893-04 | `Therefore, in the case` | 同号 `src` |
| P0893-05 | `The remaining case` | 同号 `src` |
| P0893-06 | `We can observe how these functions` | 同号 `src` |
| P0893-07 | `In each of these instances` | 同号 `src` |
| P0893-08 | `Since we can rely` | 同号 `src` |
| P0893-09 | `Since we keep ‘redirtying’` | 同号 `src` |
| P0893-10 | `The ‘redirtying’ process` | 同号 `src` |
| P0893-11 | Listing 10-59, lines 1308–1313 | 同号 `src`；代码原文 |
| P0893-12 | `Listing 10-59` | 同号 `src` |

## PDF 物理页 894

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0894-01 | `This locks the inode` | 同号 `src`；辅助提取误作标题 |
| P0894-02 | Listing 10-60, lines 1284–1306 | 同号 `src`；代码原文 |
| P0894-03 | `Listing 10-60` | 同号 `src` |
| P0894-04 | `This ultimately moves the inode` | 同号 `src` |
| P0894-05 | `NOTE Despite redirty_tail_locked()’s name` | 同号 `src` |
| P0894-06 | `We have to be careful` | 同号 `src` |
| P0894-07 | `Returning to the writeback_sb_inodes()` | 同号 `src` |

## PDF 物理页 895

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0895-01 | `We check whether the inode` | 同号 `src` |
| P0895-02 | `Finally, we check the case` | 同号 `src` |
| P0895-03 | `We don’t examine writeback_single_inode()` | 同号 `src` |
| P0895-04 | `inodes are serialised` | 同号 `src` |
| P0895-05 | `There are two variants` | 同号 `src`；原书 `enum writeback_sync_mode` 与代码类型 `writeback_sync_modes` 不一致，照录 |
| P0895-06 | `In the case where it is not required` | 同号 `src`；原书 `Listing ??` 照录 |
| P0895-07 | Listing 10-61, lines 1315–1321 | 同号 `src`；代码原文 |
| P0895-08 | `Listing 10-61` | 同号 `src` |
| P0895-09 | `You can observe how` | 同号 `src` |
| P0895-10 | `If we do require sync` | 同号 `src` |
| P0895-11 | `Once these checks are complete` | 同号 `src` |
| P0895-12 | Listing 10-62, lines 1854–1859 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 896

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0896-01 | Listing 10-62, lines 1860–1871 | 同号 `src`；续上页代码 |
| P0896-02 | `Listing 10-62` | 同号 `src` |
| P0896-03 | `We start by marking` | 同号 `src` |
| P0896-04 | `The function invokes wbc_attach-and_unlock_inode()` | 同号 `src`；原书用连字符而代码用下划线，照录待复核 |
| P0896-05 | `It’s at this point we determine` | 同号 `src`；原书 `tagged_writeback` 与结构体字段 `tagged_writepages` 不一致，照录待复核 |
| P0896-06 | `We defer the description` | 同号 `src` |
| P0896-07 | `Again the wbc_detach_inode()` | 同号 `src`；原书 `total_write` 与代码 `total_wrote` 不一致，照录待复核 |
| P0896-08 | `Finally, we examine` | 同号 `src` |
| P0896-09 | Listing 10-63, lines 1886–1890 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 897

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0897-01 | Listing 10-63, lines 1891–1915 | 同号 `src`；续上页代码 |
| P0897-02 | `Listing 10-63` | 同号 `src` |
| P0897-03 | `We start by looking up` | 同号 `src` |
| P0897-04 | `There are two key functions` | 同号 `src` |
| P0897-05 | `After this is done` | 同号 `src` |
| P0897-06 | `The requeue logic` | 同号 `src` |

## PDF 物理页 898

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0898-01 | Listing 10-64, lines 1497–1542 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 899

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0899-01 | Listing 10-64, lines 1543–1562 | 同号 `src`；续上页代码；原书 `Listing ??` 保留 |
| P0899-02 | `Listing 10-64` | 同号 `src` |
| P0899-03 | `This processes each inode` | 同号 `src` |
| P0899-04 | `We explore the logic` | 同号 `src` |

## PDF 物理页 900

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0900-01 | Figure 10-11 image | 同号 `src`；原页图像，页 899 辅助图片仅整页快照 |
| P0900-02 | `Figure 10-11` | 同号 `src` |
| P0900-03 | `We start by checking` | 同号 `src` |
| P0900-04 | `We then cover a special case` | 同号 `src` |
| P0900-05 | `Next we determine if any pages` | 同号 `src` |
| P0900-06 | `We then consider cases` | 同号 `src` |
| P0900-07 | `We start by determining` | 同号 `src` |

## PDF 物理页 901

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0901-01 | `In this case, where we have simply` | 同号 `src`；原书 `Listing ??` 保留 |
| P0901-02 | `If it was not the ‘slice’` | 同号 `src` |
| P0901-03 | `If no folio associated` | 同号 `src` |
| P0901-04 | `Finally, if no requeueing` | 同号 `src` |
| P0901-05 | Listing 10-65, lines 270–290 | 同号 `src`；代码原文 |
| P0901-06 | `Listing 10-65` | 同号 `src` |
| P0901-07 | `This function starts by clearing` | 同号 `src` |
| P0901-08 | `This also invokes` | 同号 `src` |
| P0901-09 | Listing 10-66, lines 98–100 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 902

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0902-01 | Listing 10-66, lines 101–106 | 同号 `src`；续上页代码 |
| P0902-02 | `Listing 10-66` | 同号 `src` |
| P0902-03 | `This resets the WB_has_dirty_io` | 同号 `src` |
| P0902-04 | `Returning to writeback_sb_inodes()` | 同号 `src` |
| P0902-05 | Listing 10-67, lines 1564–1593 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 903

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0903-01 | Listing 10-67, lines 1594–1659 | 同号 `src`；续上页代码 |
| P0903-02 | `Listing 10-67` | 同号 `src` |

## PDF 物理页 904

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0904-01 | `This function immediately invokes` | 同号 `src` |
| P0904-02 | `We next cover the case` | 同号 `src` |
| P0904-03 | `In all invocations` | 同号 `src` |
| P0904-04 | `If we subsequently discover` | 同号 `src` |
| P0904-05 | `Finally, if the inode metadata` | 同号 `src` |
| P0904-06 | `10.13 File Writeback` | 同号 `src` |
| P0904-07 | `We’ve seen how writeback` | 同号 `src` |
| P0904-08 | `Users can request` | 同号 `src` |
| P0904-09 | `NOTE Users can also specify` | 同号 `src` |
| P0904-10 | `In Section 10.6 and Figure 10-4` | 同号 `src`；原书重复写 `file_write_and_wait_range()`，照录 |
| P0904-11 | `We will examine each` | 同号 `src` |
| P0904-12 | `We observe how each` | 同号 `src` |

## PDF 物理页 905

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0905-01 | Figure 10-12 image | 同号 `src`；原页图像；页 904 辅助图片仅整页快照 |
| P0905-02 | `Figure 10-12` | 同号 `src` |
| P0905-03 | `Let’s examine each` | 同号 `src` |
| P0905-04 | Listing 10-68, lines 443–455 | 同号 `src`；代码原文 |
| P0905-05 | `Listing 10-68` | 同号 `src` |
| P0905-06 | `This function simply defers` | 同号 `src` |
| P0905-07 | Listing 10-69, lines 424–428 | 同号 `src`；代码原文 |
| P0905-08 | `Listing 10-69` | 同号 `src` |

## PDF 物理页 906

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0906-01 | `This simply defers its operation` | 同号 `src`；原书重复清单 10-69 并有 `??`，照录 |
| P0906-02 | Listing 10-70, lines 58–61 | 同号 `src`；代码原文 |
| P0906-03 | `Listing 10-70` | 同号 `src` |
| P0906-04 | `This simply defers the heavy lifting` | 同号 `src`；原书句子残缺，谨慎译出 |
| P0906-05 | Listing 10-71, lines 654–687 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 907

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0907-01 | Listing 10-71, line 688 | 同号 `src`；续上页代码 |
| P0907-02 | `Listing 10-71` | 同号 `src` |
| P0907-03 | `This uses mapping_needs_writeback()` | 同号 `src` |
| P0907-04 | `After this, the actual writing` | 同号 `src` |
| P0907-05 | `Other than in the case` | 同号 `src` |
| P0907-06 | `This seems redundant` | 同号 `src` |
| P0907-07 | `Finally this checks for errors` | 同号 `src`；原书括号未闭合，按语义译出 |
| P0907-08 | `Next we examine` | 同号 `src` |
| P0907-09 | Listing 10-72, lines 41–44 | 同号 `src`；代码原文 |
| P0907-10 | `Listing 10-72` | 同号 `src` |
| P0907-11 | `This defers its operation` | 同号 `src` |
| P0907-12 | Listing 10-73, lines 532–543 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 908

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0908-01 | Listing 10-73, lines 544–553 | 同号 `src`；续上页代码 |
| P0908-02 | `Listing 10-73` | 同号 `src` |
| P0908-03 | `This defers the heavy lifting` | 同号 `src` |
| P0908-04 | `Finally, we examine` | 同号 `src` |
| P0908-05 | Listing 10-74, lines 751–781 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 909

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0909-01 | Listing 10-74, lines 782–783 | 同号 `src`；续上页代码 |
| P0909-02 | `Listing 10-74` | 同号 `src` |
| P0909-03 | `This defers the write and wait` | 同号 `src` |
| P0909-04 | `Now we have examined` | 同号 `src` |
| P0909-05 | `We begin by examining` | 同号 `src` |
| P0909-06 | Listing 10-75, lines 394–422 | 同号 `src`；代码原文 |
| P0909-07 | `Listing 10-75` | 同号 `src` |

## PDF 物理页 910

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0910-01 | `This establishes a struct` | 同号 `src` |
| P0910-02 | Listing 10-76, lines 368–391 | 同号 `src`；代码原文 |
| P0910-03 | `Listing 10-76` | 同号 `src` |
| P0910-04 | `This starts by checking` | 同号 `src` |
| P0910-05 | `Otherwise we invoke` | 同号 `src` |
| P0910-06 | `The cgroup writeback logic` | 同号 `src` |
| P0910-07 | `We will now examine` | 同号 `src` |
| P0910-08 | Listing 10-77, lines 501–506 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 911

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0911-01 | Listing 10-77, lines 507–530 | 同号 `src`；续上页代码 |
| P0911-02 | `Listing 10-77` | 同号 `src` |
| P0911-03 | `This iterates through folio batches` | 同号 `src` |
| P0911-04 | `It uses pagevec_lookup_range_tag()` | 同号 `src` |
| P0911-05 | `The wait_on_page_writeback()` | 同号 `src` |
| P0911-06 | `After each wait period` | 同号 `src` |
| P0911-07 | `After each batch` | 同号 `src` |
| P0911-08 | `The net result` | 同号 `src` |

## PDF 物理页 912

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0912-01 | `10.14 Dirty Throttling` | 同号 `src` |
| P0912-02 | `In the process of performing writeback` | 同号 `src` |
| P0912-03 | `In such a circumstance` | 同号 `src` |
| P0912-04 | `In addition, reaching a point` | 同号 `src` |
| P0912-05 | `Under ordinary circumstances` | 同号 `src` |
| P0912-06 | `The primary means by which` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |
| P0912-07 | `These specify the maximum degree` | 同号 `src` |
| P0912-08 | `Background dirty limits` | 同号 `src` |
| P0912-09 | `Foreground dirty limits` | 同号 `src` |
| P0912-10 | `This does not tell the whole story` | 同号 `src` |
| P0912-11 | `It’s also important to note` | 同号 `src` |
| P0912-12 | `The overall process` | 同号 `src` |
| P0912-13a | `We will examine how this works` | 同号 `src`；下页续 |

## PDF 物理页 913

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0913-01b | `of. This is what is referred to` | 同号 `src`；续上页 |
| P0913-02 | `This is determined by` | 同号 `src` |
| P0913-03 | Listing 10-78, lines 338–363 | 同号 `src`；代码原文 |
| P0913-04 | `Listing 10-78` | 同号 `src` |
| P0913-05 | `This uses kernel statistics` | 同号 `src` |
| P0913-06 | `The means by which` | 同号 `src` |
| P0913-07 | `This should be invoked` | 同号 `src` |
| P0913-08 | Listing 10-79, lines 1937–1938 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 914

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0914-01 | Listing 10-79, lines 1939–1952 | 同号 `src`；续上页代码 |
| P0914-02 | `Listing 10-79` | 同号 `src` |
| P0914-03 | `This invokes balance_dirty_pages_ratelimited_flags()` | 同号 `src` |
| P0914-04 | `The ultimate intent` | 同号 `src` |
| P0914-05 | `However precisely how` | 同号 `src` |
| P0914-06 | `Imagine a single thread` | 同号 `src` |
| P0914-07 | `In this scenario` | 同号 `src` |
| P0914-08 | `So this is certainly not sensible` | 同号 `src` |
| P0914-09 | `NOTE To avoid having` | 同号 `src` |
| P0914-10 | `We must therefore find` | 同号 `src` |

## PDF 物理页 915

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0915-01 | `Throttle threads earlier` | 同号 `src` |
| P0915-02 | `Divide dirtying into scopes` | 同号 `src` |
| P0915-03 | `Keep track of writeback bandwidth` | 同号 `src` |
| P0915-04 | `Scale threads based on dirty rate` | 同号 `src` |
| P0915-05 | `Keep track of each thread’s dirtied pages` | 同号 `src` |
| P0915-06 | `Establish a per-block device` | 同号 `src` |
| P0915-07 | `Establish an ideal setpoint` | 同号 `src` |
| P0915-08 | `Smoothly adjust dirty rate limits` | 同号 `src` |
| P0915-09 | `Scale thread pauses` | 同号 `src` |

## PDF 物理页 916

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0916-01 | `Maintain minimum and maximum` | 同号 `src` |
| P0916-02 | `The point at which we transition` | 同号 `src` |
| P0916-03 | Listing 10-80, lines 701–705 | 同号 `src`；代码原文 |
| P0916-04 | `Listing 10-80` | 同号 `src` |
| P0916-05 | `This implementation results` | 同号 `src` |
| P0916-06 | Figure 10-13 image | 同号 `src`；原页图像 |
| P0916-07 | `Figure 10-13` | 同号 `src` |
| P0916-08 | `Here dirtying threads cause` | 同号 `src` |

## PDF 物理页 917

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0917-01 | `10.15 Rate-Limited Dirty Throttling` | 同号 `src` |
| P0917-02 | `It is relatively expensive` | 同号 `src` |
| P0917-03 | Listing 10-81, lines 1863–1903 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 918

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0918-01 | Listing 10-81, lines 1904–1935 | 同号 `src`；续上页代码 |
| P0918-02 | `Listing 10-81` | 同号 `src` |
| P0918-03 | `We start by checking` | 同号 `src` |
| P0918-04 | `After this we examine` | 同号 `src` |
| P0918-05 | `We query the struct` | 同号 `src` |
| P0918-06 | `This value is set by` | 同号 `src`；原文跨页，整段译文置于页 918 标记后 |

## PDF 物理页 919

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0919-01 | `We cap this value` | 同号 `src`；承接上页断词 |
| P0919-02 | `After this we perform a careful check` | 同号 `src` |
| P0919-03 | `This check is performed` | 同号 `src` |
| P0919-04 | `This is done in order to avoid` | 同号 `src` |
| P0919-05 | `We therefore use this per-CPU check` | 同号 `src` |
| P0919-06 | `If this edge case` | 同号 `src` |
| P0919-07 | `The bdp_ratelimits values` | 同号 `src` |
| P0919-08 | `After this we perform another edge case` | 同号 `src` |
| P0919-09 | `On thread exit` | 同号 `src` |
| P0919-10 | `This value is then simply added` | 同号 `src` |
| P0919-11 | `This is specifically implemented` | 同号 `src` |
| P0919-12 | `Finally we perform the core check` | 同号 `src` |

## PDF 物理页 920

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0920-01 | `We will examine balance_dirty_pages()` | 同号 `src` |
| P0920-02 | `The key parameters we need` | 同号 `src` |
| P0920-03 | `10.16 Dirty Throttle Statistics` | 同号 `src` |
| P0920-04 | `Let’s examine each field` | 同号 `src` |
| P0920-05 | `struct bdi_writeback->stats[WB_DIRTIED]` | 同号 `src` |
| P0920-06 | `struct bdi_writeback->stats[WB_WRITTEN]` | 同号 `src` |
| P0920-07 | `struct bdi_writeback->dirtied_stamp` | 同号 `src` |
| P0920-08 | `struct bdi_writeback->written_stamp` | 同号 `src`；辅助文本误置代码围栏，按 PDF 列表处理 |
| P0920-09 | `struct bdi_writeback->bw_time_stamp` | 同号 `src` |
| P0920-10 | `struct bdi_writeback->write_bandwidth` | 同号 `src` |
| P0920-11 | `struct bdi_writeback->avg_write_bandwidth` | 同号 `src` |

## PDF 物理页 921

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0921-01 | `struct bdi_writeback->balanced_dirty_ratelimit` | 同号 `src` |
| P0921-02 | `struct bdi_writeback->dirty_ratelimit` | 同号 `src` |
| P0921-03 | `struct bdi_writeback->bw_dwork` | 同号 `src` |
| P0921-04 | `struct bdi_writeback->completions` | 同号 `src` |
| P0921-05 | `struct wb_domain->completions` | 同号 `src` |
| P0921-06 | `struct task_struct->nr_dirtied` | 同号 `src` |
| P0921-07 | `struct task_struct->dirty_paused_when` | 同号 `src` |

## PDF 物理页 922

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0922-01 | `struct task_struct->nr_dirtied_pause` | 同号 `src`；原书 `Listing ??` 保留 |
| P0922-02 | `10.17 Bandwidth Updates` | 同号 `src` |
| P0922-03 | `Let’s examine the functions` | 同号 `src` |
| P0922-04 | Listing 10-82, lines 1330–1371 | 同号 `src`；代码原文 |
| P0922-05 | `Listing 10-82` | 同号 `src` |

## PDF 物理页 923

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0923-01 | `This uses the struct` | 同号 `src` |
| P0923-02 | `We examine this type` | 同号 `src` |
| P0923-03 | `The function derives` | 同号 `src` |
| P0923-04 | `The dirtied and written` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |
| P0923-05 | `If called from balance_dirty_pages()` | 同号 `src` |
| P0923-06 | `Finally we always update` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |
| P0923-07 | `When this function is periodically invoked` | 同号 `src` |
| P0923-08 | Listing 10-83, lines 1373–1378 | 同号 `src`；代码原文 |
| P0923-09 | `Listing 10-83` | 同号 `src` |
| P0923-10 | `Importantly, this establishes` | 同号 `src` |
| P0923-11 | `We now return` | 同号 `src` |
| P0923-12 | Listing 10-84, lines 122–132 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 924

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0924-01 | Listing 10-84, lines 133–141 | 同号 `src`；续上页代码 |
| P0924-02 | `Listing 10-84` | 同号 `src` |
| P0924-03 | `Each time this is used` | 同号 `src` |
| P0924-04 | `The avail field` | 同号 `src` |
| P0924-05 | `The thresh and bg_thresh` | 同号 `src` |
| P0924-06 | `The struct bdi_writeback-specific` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |
| P0924-07 | `Finally, the pos_ratio field` | 同号 `src` |
| P0924-08 | `Generally speaking` | 同号 `src` |
| P0924-09 | `Returning to __wb_update_bandwidth()` | 同号 `src` |
| P0924-10 | Listing 10-85, lines 1068–1081 | 同号 `src`；代码原文，下页续；公式排版文字层折行 |

## PDF 物理页 925

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0925-01 | Listing 10-85, lines 1082–1116 | 同号 `src`；续上页代码 |
| P0925-02 | `Listing 10-85` | 同号 `src` |
| P0925-03 | `NOTE The dirty throttling logic` | 同号 `src` |
| P0925-04 | `Note that in this function` | 同号 `src` |

## PDF 物理页 926

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0926-01 | `Note that this function` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |
| P0926-02 | `We subtract the value` | 同号 `src` |
| P0926-03 | `We attempt to obtain` | 同号 `src` |
| P0926-04 | `If the elapsed period` | 同号 `src`；公式据 PDF 原页核对 |
| P0926-05 | `After obtaining this value` | 同号 `src` |
| P0926-06 | `10.18 Dirty Position Control Ratio` | 同号 `src` |
| P0926-07 | `Before we examine` | 同号 `src` |
| P0926-08 | `As discussed previously` | 同号 `src` |
| P0926-09 | `We examine how this value` | 同号 `src` |

## PDF 物理页 927

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0927-01 | Figure 10-14 image | 同号 `src`；原页图像；页 926 辅助图片仅整页快照 |
| P0927-02 | `Figure 10-14` | 同号 `src` |
| P0927-03 | `Compare this figure` | 同号 `src` |
| P0927-04 | `The dirty position control ratio` | 同号 `src` |
| P0927-05 | Listing 10-86, lines 889–904 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 928

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0928-01 | Listing 10-86, lines 905–1049 | 同号 `src`；续上页代码；PDF 文字层长行折行 |

## PDF 物理页 929

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0929-01 | Listing 10-86, lines 1050–1066 | 同号 `src`；续上页代码 |
| P0929-02 | `Listing 10-86` | 同号 `src` |
| P0929-03 | `We won’t delve too deeply` | 同号 `src` |
| P0929-04 | `If the global number` | 同号 `src` |
| P0929-05 | `We note that the setpoint` | 同号 `src` |
| P0929-06 | `The dirty_freerun_ceiling()` | 同号 `src` |
| P0929-07 | `By default, vm.dirty_background_ratio` | 同号 `src` |
| P0929-08 | `While we won’t examine` | 同号 `src` |
| P0929-09 | Listing 10-87, lines 783–789 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 930

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0930-01 | Listing 10-87, lines 790–812 | 同号 `src`；续上页代码 |
| P0930-02 | `Listing 10-87` | 同号 `src` |
| P0930-03 | `Importantly, note that lengths` | 同号 `src` |
| P0930-04 | `The function calculates` | 同号 `src`；公式按 PDF／代码核对 |
| P0930-05 | `The result of this function` | 同号 `src` |
| P0930-06 | `The ratio indicates` | 同号 `src` |
| P0930-07 | `If dirty pages are in excess` | 同号 `src` |
| P0930-08 | `Returning to wb_position_ratio()` | 同号 `src` |

## PDF 物理页 931

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0931-01 | `We therefore obtain a scaled` | 同号 `src`；公式按 PDF 版面还原 |
| P0931-02 | `Again we do not dwell` | 同号 `src` |
| P0931-03 | `10.19 Dirty Limits` | 同号 `src` |
| P0931-04 | `As we’ve examined both` | 同号 `src` |
| P0931-05 | Listing 10-88, lines 365–419 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 932

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0932-01 | Listing 10-88, lines 420–430 | 同号 `src`；续上页代码 |
| P0932-02 | `Listing 10-88` | 同号 `src` |
| P0932-03 | `This retrieves the vm.dirty_bytes` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |
| P0932-04 | `The code then applies these tunables` | 同号 `src` |
| P0932-05 | `Equally the same process` | 同号 `src` |
| P0932-06 | `Finally, we consider` | 同号 `src` |
| P0932-07 | `There is some special handling` | 同号 `src` |
| P0932-08 | `We determine struct bdi_writeback-specific` | 同号 `src` |
| P0932-09 | Listing 10-89, lines 1509–1520 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 933

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0933-01 | Listing 10-89, lines 1521–1548 | 同号 `src`；续上页代码 |
| P0933-02 | `Listing 10-89` | 同号 `src` |
| P0933-03 | `This defers the calculation` | 同号 `src` |
| P0933-04 | `After this we determine` | 同号 `src` |
| P0933-05 | `We are cautious if` | 同号 `src` |

## PDF 物理页 934

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0934-01 | `We store this dirty count` | 同号 `src` |
| P0934-02 | Listing 10-90, lines 728–767 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 935

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0935-01 | Listing 10-90, lines 768–774 | 同号 `src`；续上页代码 |
| P0935-02 | `Listing 10-90` | 同号 `src` |
| P0935-03 | `This obtains a fraction` | 同号 `src` |
| P0935-04 | `We fundamentally determine` | 同号 `src`；公式按 PDF 版面还原 |
| P0935-05 | `This value is additionally modified` | 同号 `src` |
| P0935-06 | `10.20 Dirty Poll Interval` | 同号 `src` |
| P0935-07 | `Let’s briefly examine` | 同号 `src` |
| P0935-08 | Listing 10-91, lines 1398–1411 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 936

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0936-01 | Listing 10-91, lines 1412–1413 | 同号 `src`；续上页代码 |
| P0936-02 | `Listing 10-91` | 同号 `src` |
| P0936-03 | `This determines the number of pages` | 同号 `src`；原书“threshold exceeds dirty threshold”疑误，照录；公式据 PDF 原页核对 |
| P0936-04 | `10.21 Dirty Rate Limit` | 同号 `src` |
| P0936-05 | `We have now examined` | 同号 `src` |
| P0936-06 | Listing 10-92, lines 1166–1193 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 937

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0937-01 | Listing 10-92, lines 1194–1245 | 同号 `src`；续上页代码 |

## PDF 物理页 938

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0938-01 | Listing 10-92 closing fence | 同号 `src`；跨页代码结束 |
| P0938-02 | `Listing 10-92` | 同号 `src` |
| P0938-03 | `We start by examining the core` | 同号 `src` |
| P0938-04 | `We start by performing` | 同号 `src` |
| P0938-05 | `Note that we also multiply` | 同号 `src` |
| P0938-06 | `Note that, importantly` | 同号 `src` |
| P0938-07 | `NOTE Here I refer to threads` | 同号 `src` |
| P0938-08 | `The dirty_ratelimit variable` | 同号 `src` |
| P0938-09 | `After having obtained this` | 同号 `src` |
| P0938-10 | `The position ratio` | 同号 `src` |
| P0938-11 | `Note that this is the previous` | 同号 `src` |
| P0938-12 | `This is where a magical inference` | 同号 `src` |
| P0938-13a | `Thus if we had N processes` | 同号 `src`；原文跨页，下页续 |

## PDF 物理页 939

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0939-01b | `that dirty_rate = N` | 同号 `src`；续上页 |
| P0939-02 | `Since this is the task_ratelimit` | 同号 `src` |
| P0939-03 | `We can therefore determine` | 同号 `src`；公式据 PDF 原页还原 |
| P0939-04 | `Which, since we have inferred` | 同号 `src`；公式据 PDF 原页还原 |
| P0939-05 | `Therefore matching the dirty rate` | 同号 `src` |
| P0939-06 | `However, it is also useful` | 同号 `src` |
| P0939-07 | Listing 10-93, lines 1246–1272 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 940

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0940-01 | Listing 10-93, lines 1273–1322 | 同号 `src`；续上页代码 |
| P0940-02 | `Listing 10-93` | 同号 `src` |
| P0940-03 | `As usual we do not delve` | 同号 `src` |
| P0940-04 | `Finally, we examine how` | 同号 `src` |
| P0940-05 | Listing 10-94, lines 1246–1328 | 同号 `src`；代码原文 |
| P0940-06 | `Listing 10-94` | 同号 `src` |
| P0940-07 | `Here we store the raw` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |

## PDF 物理页 941

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0941-01 | `10.22 Maximum and Minimum Pause Time` | 同号 `src` |
| P0941-02 | `In order to prevent threads` | 同号 `src`；原书 `Listing ??` 保留 |
| P0941-03 | Listing 10-95, lines 1415–1432 | 同号 `src`；代码原文 |
| P0941-04 | `Listing 10-95` | 同号 `src` |
| P0941-05 | `This is always capped` | 同号 `src` |
| P0941-06 | `The function is passed` | 同号 `src` |
| P0941-07 | `The bw variable` | 同号 `src`；辅助文本误置代码围栏，按 PDF 正文处理 |
| P0941-08 | `Note that the offset-by-1 values` | 同号 `src`；公式按 PDF 版面核对 |
| P0941-09 | `This handles machines` | 同号 `src` |
| P0941-10 | `Again the use of HZ` | 同号 `src` |
| P0941-11 | `This calculation is simple` | 同号 `src` |
| P0941-12 | Listing 10-96, line 1434 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 942

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0942-01 | Listing 10-96, lines 1435–1507 | 同号 `src`；续上页代码 |
| P0942-02 | `Listing 10-96` | 同号 `src` |
| P0942-03 | `We establish a baseline of 10ms` | 同号 `src`；原文跨页，译文整段置于此处 |

## PDF 物理页 943

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0943-01 | `Next we determine` | 同号 `src` |
| P0943-02 | `We maintain a minimum` | 同号 `src` |
| P0943-03 | `This is to prevent` | 同号 `src` |
| P0943-04 | `We output the number` | 同号 `src` |
| P0943-05 | `Finally this function` | 同号 `src` |
| P0943-06 | `This allows processes` | 同号 `src` |
| P0943-07 | `10.23 Core Dirty Throttling` | 同号 `src` |
| P0943-08 | `The machinery discussed` | 同号 `src` |
| P0943-09 | `This function is invoked` | 同号 `src` |
| P0943-10 | Listing 10-97, lines 1550–1559 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 944

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0944-01 | Listing 10-97, lines 1560–1578 | 同号 `src`；续上页代码 |
| P0944-02 | `Listing 10-97` | 同号 `src` |
| P0944-03 | `We start by establishing` | 同号 `src` |
| P0944-04 | `Note that we also keep` | 同号 `src` |
| P0944-05 | `After this, we start` | 同号 `src` |
| P0944-06 | Listing 10-98, lines 1580–1635 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 945

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0945-01 | Listing 10-98, lines 1636–1642 | 同号 `src`；续上页代码 |
| P0945-02 | `Listing 10-98` | 同号 `src` |
| P0945-03 | `We set the struct` | 同号 `src` |
| P0945-04 | `We then establish` | 同号 `src` |
| P0945-05 | `We set dirty` | 同号 `src` |
| P0945-06 | `After this we, if not in laptop mode` | 同号 `src` |
| P0945-07 | `Note that we do not examine laptop mode` | 同号 `src` |
| P0945-08 | `Next, we gather` | 同号 `src` |
| P0945-09 | Listing 10-99, lines 1644–1674 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 946

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0946-01 | Listing 10-99, lines 1675–1738 | 同号 `src`；续上页代码 |
| P0946-02 | `Listing 10-99` | 同号 `src` |
| P0946-03 | `We start by determining` | 同号 `src` |
| P0946-04 | `In this instance we determine` | 同号 `src`；原书 `Listing ??` 保留 |
| P0946-05 | `We then reset` | 同号 `src` |
| P0946-06 | `After this the freerunning case` | 同号 `src` |
| P0946-07 | `We start by determining struct` | 同号 `src` |
| P0946-08 | `After this we determine whether` | 同号 `src` |
| P0946-09 | `We calculate the position ratio` | 同号 `src`；原文跨页，译文整段置此 |

## PDF 物理页 947

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0947-01 | `Finally, if bandwidth updating` | 同号 `src` |
| P0947-02 | `In this instance then` | 同号 `src` |
| P0947-03 | `Next we perform the actual pausing` | 同号 `src` |
| P0947-04 | Listing 10-100, lines 1740–1784 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 948

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0948-01 | Listing 10-100, lines 1785–1813 | 同号 `src`；续上页代码 |
| P0948-02 | `Listing 10-100` | 同号 `src` |
| P0948-03 | `We establish the struct bdi_writeback` | 同号 `src` |
| P0948-04 | `We then use these values` | 同号 `src`；原书 `Listing ??` 保留 |
| P0948-05 | `If we find ourselves` | 同号 `src` |
| P0948-06 | `Otherwise, we set period` | 同号 `src` |
| P0948-07 | `This value therefore` | 同号 `src` |
| P0948-08 | `We then obtain the time` | 同号 `src` |
| P0948-09 | `We then examine the case` | 同号 `src` |
| P0948-10 | `Next if the period` | 同号 `src` |

## PDF 物理页 949

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0949-01 | `Finally if the number` | 同号 `src` |
| P0949-02 | `All of the above` | 同号 `src` |
| P0949-03 | `Next we consider` | 同号 `src` |
| P0949-04 | `Finally we actually perform` | 同号 `src` |
| P0949-05 | `After this we perform` | 同号 `src` |
| P0949-06 | Listing 10-101, lines 1740–1764 | 同号 `src`；代码原文，下页续；原书行号与上页不连续 |

## PDF 物理页 950

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0950-01 | Listing 10-101, lines 1765–1768 | 同号 `src`；续上页代码 |
| P0950-02 | `Listing 10-101` | 同号 `src` |
| P0950-03 | `Finally we reset` | 同号 `src` |
| P0950-04 | `Next we examine` | 同号 `src` |
| P0950-05 | `If it is indeed zero` | 同号 `src` |
| P0950-06 | `We first check` | 同号 `src` |
| P0950-07 | `Otherwise, in cases` | 同号 `src` |
| P0950-08 | `10.24 Writeback Chunk Size` | 同号 `src` |
| P0950-09 | `When writing back` | 同号 `src` |
| P0950-10 | Listing 10-102, lines 1732–1751 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 951

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0951-01 | Listing 10-102, lines 1752–1761 | 同号 `src`；续上页代码 |
| P0951-02 | `Listing 10-102` | 同号 `src` |
| P0951-03 | `If the user specified` | 同号 `src` |
| P0951-04 | `Otherwise we limit` | 同号 `src` |
| P0951-05 | `All of this is designed` | 同号 `src` |
| P0951-06 | `10.25 Background Writeback Threshold` | 同号 `src` |
| P0951-07 | `When checking to determine` | 同号 `src` |
| P0951-08 | `We examine this` | 同号 `src` |
| P0951-09 | Listing 10-103, lines 1955–1968 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 952

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0952-01 | Listing 10-103, lines 1971–2016 | 同号 `src`；续上页代码 |
| P0952-02 | `Listing 10-103` | 同号 `src` |
| P0952-03 | `This function is something like` | 同号 `src` |
| P0952-04 | `A global struct dirty_throttle_control` | 同号 `src` |
| P0952-05 | `We establish thresholds` | 同号 `src` |
| P0952-06 | `If this is not the case` | 同号 `src` |
| P0952-07 | `We invoke wb_calc_thresh()` | 同号 `src` |
| P0952-08 | Listing 10-104, lines 776–777 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 953

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0953-01 | Listing 10-104, lines 778–781 | 同号 `src`；续上页代码 |
| P0953-02 | `Listing 10-104` | 同号 `src` |
| P0953-03 | `This is simply a wrapper` | 同号 `src` |
| P0953-04 | `The WB_RECLAIMABLE statistic` | 同号 `src` |
| P0953-05 | `If this exceeds` | 同号 `src` |
