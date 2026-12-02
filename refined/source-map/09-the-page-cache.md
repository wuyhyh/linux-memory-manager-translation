# 第九章《页缓存》原文对应表

PDF 物理页 640–809；译文 `../09-the-page-cache.md`。源单元按自然段、标题、列表项、图注、表格及代码清单编号；跨页单元使用 `a/b` 后缀。

## PDF 物理页 640

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0640-01 | `9` | 与 `P0640-02` 合并为章节标题 |
| P0640-02 | `THE PAGE CACHE` | 与 `P0640-01` 合并为章节标题；辅助提取断词 |
| P0640-03 | `By default all file accesses` | 同号 `src` |
| P0640-04 | `Accessing data stored on permanent storage` | 同号 `src` |
| P0640-05 | `It is therefore sensible` | 同号 `src` |
| P0640-06 | `This also simplifies` | 同号 `src` |

## PDF 物理页 641

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0641-01 | `Reading from a file therefore` | 同号 `src` |
| P0641-02 | `See Sections 9.3 and 9.4` | 同号 `src` |
| P0641-03 | `Writing to files is rather more complicated` | 同号 `src` |
| P0641-04 | `We refer to this process` | 同号 `src` |
| P0641-05 | `This 'dirty' data` | 同号 `src` |
| P0641-06 | `Once the data is synchronised` | 同号 `src` |
| P0641-07 | `NOTE RAM-backed file systems` | 同号 `src`；提示段 |
| P0641-08 | `We have briefly touched upon writeback` | 同号 `src` |
| P0641-09 | `There are a number of questions` | 同号 `src` |
| P0641-10 | `We will find answers` | 同号 `src` |
| P0641-11 | `9.1 The Virtual File System (VFS)` | 同号 `src` |
| P0641-12 | `The kernel supports a huge variety` | 同号 `src` |
| P0641-13 | `Discussion of the VFS` | 同号 `src` |
| P0641-14a | `The key entity associated` (first part) | 同号 `src`；下页续 |

## PDF 物理页 642

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0641-14b | `directories are considered special kinds` | 同号 `src`；接续上页 |
| P0642-01 | `NOTE There is debate` | 同号 `src`；提示段 |
| P0642-02 | `Every file and directory` | 同号 `src` |
| P0642-03 | `Userland processes typically don't interact` | 同号 `src` |
| P0642-04 | `NOTE Of course the open()` | 同号 `src`；提示段 |
| P0642-05 | `As a result, multiple struct file` | 同号 `src` |
| P0642-06 | `Each object within the page cache` | 同号 `src` |
| P0642-07 | `NOTE From the perspective` | 同号 `src`；提示段 |
| P0642-08 | `Each instance of a mounted filesystem` | 同号 `src` |
| P0642-09 | `Each of these objects` | 同号 `src` |
| P0642-10 | `struct inode->i_op` | 同号 `src`；列表项 |
| P0642-11 | `struct file->f_op` | 同号 `src`；列表项 |
| P0642-12 | `struct address_space->a_ops` | 同号 `src`；列表项 |

## PDF 物理页 643

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0643-01 | `struct super_block->s_op` | 同号 `src`；列表项 |
| P0643-02 | `struct vm_area_struct->vm_ops` | 同号 `src`；列表项 |
| P0643-03 | `We will examine the operations` | 同号 `src` |
| P0643-04 | Figure 9-1, VFS object relationships | 同号 `src`；逐项说明图中对象、字段、关系；原页快照保留 |
| P0643-05 | `Figure 9-1: Core Virtual File System` | 同号 `src` |

## PDF 物理页 644

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0644-01 | `Underlying it all` | 同号 `src` |
| P0644-02 | `Where does the struct address_space` | 同号 `src` |
| P0644-03 | `9.2 A Brief Digression` | 同号 `src` |
| P0644-04 | `A fundamental data structure` | 同号 `src` |
| P0644-05 | `Maps system word size indices` | 同号 `src`；列表项 |
| P0644-06 | `Expands and contracts` | 同号 `src`；列表项 |
| P0644-07 | `Perform lockless reads` | 同号 `src`；列表项 |
| P0644-08 | `Automatically performs locking` | 同号 `src`；列表项 |
| P0644-09 | `Is able to map a range` | 同号 `src`；列表项 |
| P0644-10 | `Allows elements to be assigned` | 同号 `src`；列表项 |
| P0644-11 | `NOTE Read-Create-Update (RCU)` | 同号 `src`；原书将 RCU 展开为 `Read-Create-Update`，照录待复核 |
| P0644-12 | `Considering alternatives` | 同号 `src` |
| P0644-13 | `An xarray can contain` | 同号 `src` |
| P0644-14 | `An xarray is represented` | 同号 `src` |

## PDF 物理页 645

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0645-01 | Listing 9-1, lines 280–301 | 同号 `src`；代码原文 |
| P0645-02 | `Listing 9-1: include/linux/xarray.h` | 同号 `src` |
| P0645-03 | `This consists of a spin lock` | 同号 `src` |
| P0645-04 | `We can see what a newly allocated` | 同号 `src`；提取器误标标题 |
| P0645-05 | Listing 9-2, lines 303–307 | 同号 `src`；代码原文 |
| P0645-06 | `Listing 9-2: include/linux/xarray.h` | 同号 `src` |
| P0645-07 | `As per the comment in listing 9-1` | 同号 `src` |
| P0645-08 | `What values can be elements` | 同号 `src`；提取器误标标题 |
| P0645-09 | Listing 9-3, lines 23–25 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 646

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0646-01 | Listing 9-3, lines 26–45 | 同号 `src`；代码原文 |
| P0646-02 | `Listing 9-3: include/linux/xarray.h` | 同号 `src` |
| P0646-03 | `This explains why pointers` | 同号 `src` |
| P0646-04 | `This also explains why integer values` | 同号 `src` |
| P0646-05 | `A user of the xarray API` | 同号 `src` |
| P0646-06 | Listing 9-4, lines 72–82 | 同号 `src`；代码原文 |
| P0646-07 | `Listing 9-4: include/linux/xarray.h` | 同号 `src` |
| P0646-08 | `We can then extract a value` | 同号 `src`；提取器误标标题 |
| P0646-09 | Listing 9-5, line 60 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 647

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0647-01 | Listing 9-5, lines 61–70 | 同号 `src`；代码原文 |
| P0647-02 | `Listing 9-5: include/linux/xarray.h` | 同号 `src` |
| P0647-03 | `And generate it in the first place` | 同号 `src`；提取器误标标题 |
| P0647-04 | Listing 9-6, lines 47–58 | 同号 `src`；代码原文 |
| P0647-05 | `Listing 9-6: include/linux/xarray.h` | 同号 `src` |
| P0647-06 | `However, of course the internal` | 同号 `src` |
| P0647-07 | Listing 9-7, lines 162–172 | 同号 `src`；代码原文 |
| P0647-08 | `Listing 9-7: include/linux/xarray.h` | 同号 `src` |
| P0647-09 | `And extract it via xa_to_internal()` | 同号 `src`；提取器误标标题 |
| P0647-10 | Listing 9-8, line 150 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 648

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0648-01 | Listing 9-8, lines 151–160 | 同号 `src`；代码原文 |
| P0648-02 | `Listing 9-8: include/linux/xarray.h` | 同号 `src` |
| P0648-03 | `Finally, these values can be created` | 同号 `src`；提取器误标标题 |
| P0648-04 | Listing 9-9, lines 132–148 | 同号 `src`；代码原文 |
| P0648-05 | `Listing 9-9: include/linux/xarray.h` | 同号 `src` |
| P0648-06 | `As kernel pointers won't sensibly` | 同号 `src` |
| P0648-07 | `We utilise the space` | 同号 `src` |
| P0648-08 | `This way, errors can be passed` | 同号 `src` |
| P0648-09 | Listing 9-10, lines 190–194 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 649

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0649-01 | Listing 9-10, lines 195–205 | 同号 `src`；代码原文 |
| P0649-02 | `Listing 9-10: include/linux/xarray.h` | 同号 `src` |
| P0649-03 | `These error values can be extracted` | 同号 `src`；提取器误标标题 |
| P0649-04 | Listing 9-11, lines 207–225 | 同号 `src`；代码原文 |
| P0649-05 | `Listing 9-11: include/linux/xarray.h` | 同号 `src` |
| P0649-06 | `Internal entries typically provide` | 同号 `src` |
| P0649-07 | Listing 9-12, lines 1239–1243 | 同号 `src`；代码原文 |
| P0649-08 | `Listing 9-12: include/linux/xarray.h` | 同号 `src` |
| P0649-09 | `Converted to a struct xa_node` | 同号 `src`；提取器误标标题 |

## PDF 物理页 650

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0650-01 | Listing 9-13, lines 1233–1237 | 同号 `src`；代码原文 |
| P0650-02 | `Listing 9-13: include/linux/xarray.h` | 同号 `src` |
| P0650-03 | `And constructed via xa_mk_node()` | 同号 `src` |
| P0650-04 | Listing 9-14, lines 1227–1231 | 同号 `src`；代码原文 |
| P0650-05 | `Listing 9-14: include/linux/xarray.h` | 同号 `src` |
| P0650-06 | `When an internal entry` | 同号 `src` |
| P0650-07 | `Sibling entry 0 - 62` | 同号 `src`；列表项 |
| P0650-08 | `Retry entry 256` | 同号 `src`；列表项 |
| P0650-09 | `Zero entry 257` | 同号 `src`；列表项 |
| P0650-10 | `That this is a node` | 同号 `src` |
| P0650-11 | `We examine the struct xa_node` | 同号 `src` |
| P0650-12 | Listing 9-15, lines 1133–1142 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 651

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0651-01 | Listing 9-15, lines 1143–1156 | 同号 `src`；代码原文 |
| P0651-02 | `Listing 9-15: include/linux/xarray.h` | 同号 `src` |
| P0651-03 | `Each individual node contains` | 同号 `src`；PDF 上标 2⁶ 已核对 |
| P0651-04 | `Rather, similar to a dynamic array` | 同号 `src` |
| P0651-05 | `This parent node is inserted` | 同号 `src`；原书称 `shift` 增加 `XA_CHUNK_SIZE`，照录待复核；PDF 上标 2⁶ 已核对 |
| P0651-06 | `Within an xarray tree` | 同号 `src` |
| P0651-07 | `Let's examine the case` | 同号 `src`；原页快照保留 |

## PDF 物理页 652

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0652-01 | Figure 9-2, one to two entries | 同号 `src`；图中对象、槽与前后状态逐项说明 |
| P0652-02 | `Figure 9-2: Expanding an xarray` | 同号 `src`；原页快照保留 |
| P0652-03 | `In the case of an xarray` | 同号 `src` |
| P0652-04 | `Now let's examine` | 同号 `src` |

## PDF 物理页 653

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0653-01 | Figure 9-3, full node plus one | 同号 `src`；图中层级、偏移与数值逐项说明 |
| P0653-02 | `Figure 9-3: Expanding an xarray` | 同号 `src`；原页快照保留 |
| P0653-03 | `We perform the minimum amount` | 同号 `src`；PDF 上标 2⁶ 已核对 |
| P0653-04 | `This therefore indicates` | 同号 `src` |
| P0653-05 | `The next expansion will occur` | 同号 `src`；PDF 上标 `XA_CHUNK_SIZE²` 已核对 |

## PDF 物理页 654

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0654-01 | Figure 9-4, tree expansion | 同号 `src`；图中两级新旧节点、偏移与数值逐项说明 |
| P0654-02 | `Figure 9-4: Expanding an xarray` | 同号 `src`；PDF 上标 `XA_CHUNK_SIZE² + 1` 已核对；原页快照保留 |

## PDF 物理页 655

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0655-01 | `Once again the procedure` | 同号 `src` |
| P0655-02 | `The expansion is slightly more involved` | 同号 `src` |
| P0655-03 | `NOTE If entries are added` | 同号 `src`；提示段 |
| P0655-04 | `So far we've examined value entries` | 同号 `src`；原书 `Sections ?? and ??` 占位符照录 |
| P0655-05 | `In order to accommodate` | 同号 `src` |
| P0655-06 | `For instance, if I wish` | 同号 `src`；PDF 上标 2⁹ 已核对 |
| P0655-07 | `We have mentioned XA_CHUNK_SIZE` | 同号 `src` |
| P0655-08 | Listing 9-16, lines 1115–1131 | 同号 `src`；代码原文 |
| P0655-09 | `Listing 9-16: include/linux/xarray.h` | 同号 `src` |
| P0655-10a | `It's very useful to associate` (first part) | 同号 `src`；下页续 |

## PDF 物理页 656

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0655-10b | `each bit of the tags` | 同号 `src`；接续上页 |
| P0656-01 | `These are stored in a union` | 同号 `src` |
| P0656-02 | `Having this facility` | 同号 `src` |
| P0656-03 | `This is used extensively` | 同号 `src` |
| P0656-04 | `9.2.1 API` | 同号 `src` |
| P0656-05 | `There are two separate APIs` | 同号 `src` |
| P0656-06 | `We won't examine the code deeply` | 同号 `src` |
| P0656-07 | Listing 9-17, lines 1560–1584 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 657

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0657-01 | Listing 9-17, lines 1585–1586 | 同号 `src`；代码原文 |
| P0657-02 | `Listing 9-17: lib/xarray.c` | 同号 `src` |
| P0657-03 | `This stores the entry entry` | 同号 `src` |
| P0657-04 | `The heavy lifting is performed` | 同号 `src`；提取器误标标题 |
| P0657-05 | Listing 9-18, lines 1525–1557 | 同号 `src`；代码原文，含原书省略号和文字层折行 |
| P0657-06 | `Listing 9-18: lib/xarray.c` | 同号 `src` |
| P0657-07 | `The function asserts` | 同号 `src` |
| P0657-08a | `The rest of the logic` (first part) | 同号 `src`；下页续 |

## PDF 物理页 658

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0657-08b | `of type struct xa_state` | 同号 `src`；接续上页，提取器误标标题 |
| P0658-01 | Listing 9-19, lines 1309–1337 | 同号 `src`；代码原文 |
| P0658-02 | `Listing 9-19: include/linux/xarray.h` | 同号 `src` |
| P0658-03 | `This object is used` | 同号 `src` |
| P0658-04 | `Examining each field` | 同号 `src`；提取器误标标题 |
| P0658-05 | `xa` | 同号 `src`；列表项，提取器误标标题 |
| P0658-06 | `xa_index` | 同号 `src`；列表项 |
| P0658-07 | `xa_shift` | 同号 `src`；列表项 |

## PDF 物理页 659

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0659-01 | `xa_sibs` | 同号 `src`；列表项；提取器误标标题 |
| P0659-02 | `xa_offset` | 同号 `src`；列表项；提取器误标标题 |
| P0659-03 | `xa_node` | 同号 `src`；列表项；提取器误标标题 |
| P0659-04 | `xa_alloc` | 同号 `src`；列表项；提取器误标标题 |
| P0659-05 | `xa_update` | 同号 `src`；列表项 |
| P0659-06 | `The struct xa_state object` | 同号 `src`；提取器误标标题 |
| P0659-07 | Listing 9-20, lines 1360–1369 | 同号 `src`；代码原文 |
| P0659-08 | `Listing 9-20: include/linux/xarray.h` | 同号 `src` |
| P0659-09 | `Which, in turn, invokes` | 同号 `src`；提取器误标标题 |
| P0659-10 | Listing 9-21, lines 1347–1358 | 同号 `src`；代码原文 |
| P0659-11 | `Listing 9-21: include/linux/xarray.h` | 同号 `src` |
| P0659-12 | `The __XA_STATE() macro` | 同号 `src` |
| P0659-13 | `Additionally, a user wishing` | 同号 `src` |

## PDF 物理页 660

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0660-01 | Listing 9-22, lines 1371–1386 | 同号 `src`；代码原文 |
| P0660-02 | `Listing 9-22: include/linux/xarray.h` | 同号 `src` |
| P0660-03 | `This is actually rather useful` | 同号 `src` |
| P0660-04 | `This aligns the index` | 同号 `src`；原书称按“字节”计的偏移，照录待复核 |
| P0660-05 | `Note that there are certain` | 同号 `src` |
| P0660-06 | `XA_ERROR()` | 同号 `src`；列表项 |
| P0660-07 | `XAS_BOUNDS` | 同号 `src`；列表项 |
| P0660-08 | `XAS_RESTART` | 同号 `src`；列表项 |
| P0660-09 | `9.2.2 The Rest` | 同号 `src` |
| P0660-10 | `We have touched on xa_store()` | 同号 `src` |
| P0660-11 | `If we were to dive deep` | 同号 `src` |

## PDF 物理页 661

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0661-01 | `The xarray documentation is` | 同号 `src` |
| P0661-02 | `9.3 Reading From a File` | 同号 `src` |
| P0661-03 | `We examine an example` | 同号 `src`；提取器误标标题 |
| P0661-04 | Listing 9-23, first part | 同号 `src`；代码原文，下页续 |

## PDF 物理页 662

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0662-01 | Listing 9-23, final part | 同号 `src`；代码原文 |
| P0662-02 | `Listing 9-23: Example file read operation` | 同号 `src` |
| P0662-03 | `This uses read()` | 同号 `src` |
| P0662-04 | `This invokes the read() system call` | 同号 `src` |
| P0662-05 | `NOTE The struct file object` | 同号 `src`；提示段，含并发文件位置锁与 POSIX 引用 |

## PDF 物理页 663

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0663-01 | `This is where the flexible implementation` | 同号 `src` |
| P0663-02 | `The read_iter file operation` | 同号 `src` |
| P0663-03 | `We examine new_sync_read()` | 同号 `src` |
| P0663-04 | Listing 9-24, lines 379–394 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0663-05 | `Listing 9-24: fs/read_write.c` | 同号 `src` |
| P0663-06 | `This starts by initialising` | 同号 `src` |
| P0663-07 | `The 'I/O control block' object` | 同号 `src` |
| P0663-08 | Listing 9-25, lines 3384–3390 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 664

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0664-01 | Listing 9-25, lines 3391–3396 | 同号 `src`；代码原文 |
| P0664-02 | `Listing 9-25: include/linux/fs.h` | 同号 `src` |
| P0664-03 | `See the manual page for open` | 同号 `src` |
| P0664-04 | `After kiocb is initialised` | 同号 `src` |
| P0664-05 | `We examine call_read_iter()` | 同号 `src`；提取器误标标题 |
| P0664-06 | Listing 9-26, lines 2178–2182 | 同号 `src`；代码原文 |
| P0664-07 | `Listing 9-26: include/linux/fs.h` | 同号 `src` |
| P0664-08 | `This simply invokes` | 同号 `src` |
| P0664-09 | `Each file system specifies` | 同号 `src` |
| P0664-10 | Listing 9-27, lines 115–133 | 同号 `src`；代码原文，含原书省略号 |
| P0664-11 | `Listing 9-27: fs/ext4/file.c` | 同号 `src` |

## PDF 物理页 665

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0665-01 | `Other than some ext4-specific handling` | 同号 `src` |
| P0665-02 | `When examining file system-specific logic` | 同号 `src` |
| P0665-03 | `We examine generic_file_read_iter()` | 同号 `src`；提取器误标标题 |
| P0665-04 | Listing 9-28, lines 2734–2807 | 同号 `src`；代码原文，含原书省略号 |
| P0665-05 | `Listing 9-28: mm/filemap.c` | 同号 `src` |
| P0665-06 | `This performs the empty iterator` | 同号 `src` |

## PDF 物理页 666

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0666-01 | Figure 9-5, read call path | 同号 `src`；原图调用顺序逐项对应 |
| P0666-02 | `Figure 9-5: filemap_read()` | 同号 `src`；原页快照保留 |
| P0666-03 | `We examine filemap_read()` | 同号 `src`；提取器误标标题 |
| P0666-04 | Listing 9-29, lines 2613–2640 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 667

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0667-01 | Listing 9-29, lines 2641–2644 | 同号 `src`；代码原文 |
| P0667-02 | `Listing 9-29: mm/filemap.c` | 同号 `src` |
| P0667-03 | `We start by performing` | 同号 `src` |
| P0667-04 | `We then limit the size` | 同号 `src` |
| P0667-05 | `We process folios` | 同号 `src` |
| P0667-06 | `Next, we begin a loop` | 同号 `src` |
| P0667-07 | Listing 9-30, lines 2646–2662 | 同号 `src`；代码原文，含原书省略号 |
| P0667-08 | `Listing 9-30: mm/filemap.c` | 同号 `src` |
| P0667-09 | `We start by conditionally` | 同号 `src` |
| P0667-10 | `If the position within` | 同号 `src` |
| P0667-11 | `Next, we retrieve` | 同号 `src` |
| P0667-12 | `We examine filemap_get_pages()` | 同号 `src` |
| P0667-13 | `Importantly, the reference count` | 同号 `src` |

## PDF 物理页 668

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0668-01 | `After folios have been retrieved` | 同号 `src` |
| P0668-02 | Listing 9-31, lines 2664–2689 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0668-03 | `Listing 9-31: mm/filemap.c` | 同号 `src` |
| P0668-04 | `We check to see whether` | 同号 `src` |
| P0668-05 | `We determine the terminating offset` | 同号 `src` |
| P0668-06 | `Next, we determine whether` | 同号 `src` |
| P0668-07 | `Why do we sometimes not do this` | 同号 `src` |

## PDF 物理页 669

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0669-01 | `As a result, we might` | 同号 `src` |
| P0669-02 | `As we read through the file` | 同号 `src` |
| P0669-03 | `We determine whether the current offset` | 同号 `src` |
| P0669-04 | Listing 9-32, lines 2606–2611 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0669-05 | `Listing 9-32: mm/filemap.c` | 同号 `src` |
| P0669-06 | `This simply determines the shift` | 同号 `src` |
| P0669-07 | `Once this check has been completed` | 同号 `src` |
| P0669-08 | Listing 9-33, lines 2691–2714 | 同号 `src`；代码原文，下页续，含原书省略号及文字层折行 |

## PDF 物理页 670

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0670-01 | Listing 9-33, lines 2715–2721 | 同号 `src`；代码原文 |
| P0670-02 | `Listing 9-33: mm/filemap.c` | 同号 `src` |
| P0670-03 | `We iterate through each` | 同号 `src` |
| P0670-04 | `We determine the size` | 同号 `src` |
| P0670-05 | `If, for some reason` | 同号 `src` |
| P0670-06 | `For all but the first folio` | 同号 `src` |
| P0670-07 | `The actual copy operation` | 同号 `src` |
| P0670-08 | `Interestingly, on return` | 同号 `src` |
| P0670-09 | `Prior to checking` | 同号 `src` |
| P0670-10 | Listing 9-34, lines 2722–2730 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 671

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0671-01 | Listing 9-34, line 2731 | 同号 `src`；代码原文 |
| P0671-02 | `Listing 9-34: mm/filemap.c` | 同号 `src` |
| P0671-03 | `Finally within the loop` | 同号 `src` |
| P0671-04 | `The do/while loop is terminated` | 同号 `src` |
| P0671-05 | `Prior to returning` | 同号 `src` |
| P0671-06 | `NOTE Typically modern file systems` | 同号 `src`；提示段 |
| P0671-07 | `The key bit of code` | 同号 `src` |
| P0671-08 | `9.4 File-Backed Read Faults` | 同号 `src` |
| P0671-09 | `If a file is mapped` | 同号 `src` |
| P0671-10 | `We explored how the page fault` | 同号 `src` |
| P0671-11 | `We won't duplicate this listing` | 同号 `src` |
| P0671-12 | `Again, using ext4` | 同号 `src` |
| P0671-13a | `A key difference between` (first part) | 同号 `src`；下页续；原页快照保留 |

## PDF 物理页 672

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0671-13b | `need to take into account` | 同号 `src`；接续上页 |
| P0672-01 | `Nuances of the handling of page faults` | 同号 `src` |
| P0672-02 | `As a result, we will tread` | 同号 `src` |
| P0672-03 | `As this function is rather complicated` | 同号 `src`；原页快照保留 |

## PDF 物理页 673

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0673-01 | Figure 9-6, filemap_fault retrieval flow | 同号 `src`；各判断、调用、返回及回返路径逐项说明 |
| P0673-02 | `Figure 9-6: filemap_fault()` | 同号 `src`；原页快照保留 |
| P0673-03 | `We start by checking` | 同号 `src` |
| P0673-04 | `NOTE The difference between a SIGBUS` | 同号 `src`；提示段 |
| P0673-05 | `A SIGSEGV arises` | 同号 `src`；列表项；原书将“未映射内存”作为“有效地址”的例子，照录待复核 |
| P0673-06 | `A SIGBUS arises` | 同号 `src`；列表项 |

## PDF 物理页 674

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0674-01 | `This can be trivially triggered` | 同号 `src` |
| P0674-02 | `If the index is valid` | 同号 `src` |
| P0674-03 | `Otherwise, this is a major fault` | 同号 `src` |
| P0674-04 | `Note that we acquire` | 同号 `src` |
| P0674-05 | `If we fail at this point` | 同号 `src` |
| P0674-06 | `If we succeed in this portion` | 同号 `src`；原页快照保留 |

## PDF 物理页 675

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0675-01 | Figure 9-7, filemap_fault post-processing | 同号 `src`；各判断、回返及返回状态逐项说明 |
| P0675-02 | `Figure 9-7: filemap_fault()` | 同号 `src`；原页快照保留 |
| P0675-03 | `Here we must lock the folio` | 同号 `src` |
| P0675-04 | `After we have acquired` | 同号 `src` |
| P0675-05 | `There is one specific edge case` | 同号 `src` |
| P0675-06 | `If the index of this folio` | 同号 `src` |
| P0675-07 | `Finally if all is good` | 同号 `src` |
| P0675-08 | `We examine the case` | 同号 `src` |

## PDF 物理页 676

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0676-01 | Figure 9-8, not-uptodate branch | 同号 `src`；读取、锁状态、错误及重试路径逐项说明 |
| P0676-02 | `Figure 9-8: filemap_fault()` | 同号 `src`；原页快照保留 |
| P0676-03 | `This is relatively straightforward` | 同号 `src` |
| P0676-04 | `If we did not drop the lock` | 同号 `src` |
| P0676-05 | `Now we have examining` | 同号 `src` |
| P0676-06 | Listing 9-35, lines 3061–3075 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 677

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0677-01 | Listing 9-35, lines 3076–3098 | 同号 `src`；代码原文 |
| P0677-02 | `Listing 9-35: mm/filemap.c` | 同号 `src` |
| P0677-03 | `We begin by initialising` | 同号 `src` |
| P0677-04 | `We determine the maximum exclusive index` | 同号 `src` |
| P0677-05 | `If the page offset` | 同号 `src` |
| P0677-06 | `Next, we attempt to retrieve` | 同号 `src`；提取器误标标题 |
| P0677-07 | Listing 9-36, lines 3100–3109 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 678

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0678-01 | Listing 9-36, lines 3110–3139 | 同号 `src`；代码原文 |
| P0678-02 | `Listing 9-36: mm/filemap.c` | 同号 `src` |
| P0678-03 | `We try to retrieve the folio` | 同号 `src` |
| P0678-04 | `A 'major' fault occurs` | 同号 `src` |
| P0678-05 | `A 'minor' fault` | 同号 `src` |
| P0678-06 | `We can see this in action` | 同号 `src` |

## PDF 物理页 679

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0679-01 | `NOTE Total page faults` | 同号 `src`；提示段，含多种统计口径及重试例外 |
| P0679-02 | `The simpler case` | 同号 `src` |
| P0679-03 | `Firstly, if this fault` | 同号 `src` |
| P0679-04 | `We test this flag` | 同号 `src` |
| P0679-05 | `The asynchronous readahead` | 同号 `src` |
| P0679-06 | `Next we test to see` | 同号 `src` |
| P0679-07 | `In this case, we acquire` | 同号 `src` |
| P0679-08 | `In the instance where no folio` | 同号 `src` |
| P0679-09 | `NOTE Note that this readahead` | 同号 `src`；提示段 |

## PDF 物理页 680

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0680-01 | `This function, as well as` | 同号 `src` |
| P0680-02 | `Performing I/O is a lengthy operation` | 同号 `src` |
| P0680-03 | `If we do so` | 同号 `src` |
| P0680-04 | `The input fpin is checked` | 同号 `src` |
| P0680-05 | `Once the synchronous readahead` | 同号 `src` |
| P0680-06 | `We do so, because` | 同号 `src` |
| P0680-07 | `NOTE We will get into this logic` | 同号 `src`；提示段 |
| P0680-08 | `We will have, most likely` | 同号 `src` |
| P0680-09 | `This can be due to an error` | 同号 `src` |
| P0680-10 | `Regardless, we must be able` | 同号 `src`；原文括号未闭合 |
| P0680-11 | `If we cannot retrieve a folio` | 同号 `src` |
| P0680-12a | `If we have taken an fpin` (first part) | 同号 `src`；下页续 |

## PDF 物理页 681

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0680-12b | `ing the VM_FAULT_RETRY flag` | 同号 `src`；接续上页，提取器误标标题 |
| P0681-01 | `Otherwise we simply return` | 同号 `src`；提取器误标标题 |
| P0681-02 | `After each of these cases` | 同号 `src`；提取器误标标题 |
| P0681-03 | Listing 9-37, lines 3141–3181 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 682

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0682-01 | Listing 9-37, lines 3182–3195 | 同号 `src`；代码原文 |
| P0682-02 | `Listing 9-37: mm/filemap.c` | 同号 `src` |
| P0682-03 | `Firstly, we must lock` | 同号 `src` |
| P0682-04 | `If it succeeds` | 同号 `src` |
| P0682-05 | `We examine this function` | 同号 `src`；原书 `as a hole` 按上下文译出 |
| P0682-06 | `Now we have the folio locked` | 同号 `src` |
| P0682-07 | `By convention` | 同号 `src` |
| P0682-08 | `Any change to this field` | 同号 `src` |
| P0682-09 | `Since it may also` | 同号 `src` |
| P0682-10 | `We perform a CONFIG_DEBUG_VM` | 同号 `src` |
| P0682-11 | `Next, we determine if` | 同号 `src` |

## PDF 物理页 683

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0683-01 | `If the folio is indeed not up to date` | 同号 `src` |
| P0683-02 | `Otherwise, if we have the lock held` | 同号 `src` |
| P0683-03 | `At this stage we have the correct folio` | 同号 `src` |
| P0683-04 | `Now we are sure` | 同号 `src` |
| P0683-05 | `We must perform one final check` | 同号 `src` |
| P0683-06 | `If this is the case` | 同号 `src` |
| P0683-07 | `Finally, we have the correct folio` | 同号 `src` |
| P0683-08 | `Next we examine the edge case` | 同号 `src` |
| P0683-09 | Listing 9-38, lines 3197–3214 | 同号 `src`；代码原文 |

## PDF 物理页 684

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0684-01 | `Listing 9-38: mm/filemap.c` | 同号 `src` |
| P0684-02 | `This case is only reached` | 同号 `src` |
| P0684-03 | `Before attempting I/O again` | 同号 `src` |
| P0684-04 | `See Section 9.6` | 同号 `src` |
| P0684-05 | `In the case that we dropped` | 同号 `src`；原书 `qas` 疑似笔误，按语境译出 |
| P0684-06 | `If we maintained the lock` | 同号 `src` |
| P0684-07 | `Finally we are at a point` | 同号 `src` |
| P0684-08 | `The final edge case` | 同号 `src` |
| P0684-09 | Listing 9-39, lines 3216–3224 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 685

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0685-01 | Listing 9-39, lines 3225–3229 | 同号 `src`；代码原文 |
| P0685-02 | `Listing 9-39: mm/filemap.c` | 同号 `src` |
| P0685-03 | `To reach this point` | 同号 `src` |
| P0685-04 | `Firstly, we unwind` | 同号 `src` |
| P0685-05 | `We then return` | 同号 `src` |
| P0685-06 | `9.5 Reading Page Cache Entries` | 同号 `src` |
| P0685-07 | `There are a number of routes` | 同号 `src` |
| P0685-08 | `In addition we may also choose` | 同号 `src` |
| P0685-09 | `Reading a batch of folios from the page cache` | 同号 `src`；原书称不返回不存在条目，后续清单又含特殊条目，待复核 |
| P0685-10 | `Reading a batch of folios into the page cache` | 同号 `src` |
| P0685-11a | `Reading a single folio from the page cache` (first part) | 同号 `src`；下页续 |

## PDF 物理页 686

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0685-11b | `allocated folio is added` | 同号 `src`；接续上页 |
| P0686-01 | `Reading a single folio into the page cache` | 同号 `src`；提取器误标标题 |
| P0686-02 | `Finally, we examine the actual mechanism` | 同号 `src`；原书引用 12.2.1 节，照录待复核 |
| P0686-03 | `The functions which actually perform` | 同号 `src` |
| P0686-04 | `9.5.1 Reading a Batch` | 同号 `src` |
| P0686-05 | `Often we simply need` | 同号 `src` |
| P0686-06 | Listing 9-40, lines 2036–2063 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 687

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0687-01 | Listing 9-40, lines 2064–2071 | 同号 `src`；代码原文 |
| P0687-02 | `Listing 9-40: mm/filemap.c` | 同号 `src` |
| P0687-03 | `This function walks through` | 同号 `src` |
| P0687-04 | `Since we may end up` | 同号 `src` |
| P0687-05 | `Each entry is located` | 同号 `src` |
| P0687-06 | `The function also returns` | 同号 `src`；特殊条目及 RCU 条件保留 |
| P0687-07 | `Every folio that it does find` | 同号 `src` |
| P0687-08 | `We examine find_get_entry()` | 同号 `src` |
| P0687-09 | Listing 9-41, lines 2001–2016 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 688

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0688-01 | Listing 9-41, lines 2017–2034 | 同号 `src`；代码原文 |
| P0688-02 | `Listing 9-41: mm/filemap.c` | 同号 `src` |
| P0688-03 | `Though this function can be used` | 同号 `src` |
| P0688-04 | `The remainder of the logic` | 同号 `src`；原书称清单 9-47 在上文，实际尚未出现，照录待复核 |
| P0688-05 | `In the instance where` | 同号 `src` |
| P0688-06 | Listing 9-42, lines 2073–2085 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 689

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0689-01 | Listing 9-42, lines 2086–2126 | 同号 `src`；代码原文 |
| P0689-02 | `Listing 9-42: mm/filemap.c` | 同号 `src` |
| P0689-03a | `This function behaves similarly` | 同号 `src`；跨页段落前半 |

## PDF 物理页 690

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0689-03b | `counter compound folios` | 同号 `src`；跨页段落后半 |
| P0690-01 | `find_lock_entries() is invoked` | 同号 `src` |
| P0690-02 | `Importantly, we do not wait` | 同号 `src` |
| P0690-03 | `Once safely locked` | 同号 `src` |
| P0690-04 | `Finally, before adding` | 同号 `src` |
| P0690-05 | `In filemap_get_folios()` | 同号 `src` |
| P0690-06 | `Unlike find_lock_entries()` | 同号 `src`；原书称 `start and beginning`，照录待复核 |
| P0690-07 | Listing 9-43, lines 2128–2151 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 691

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0691-01 | Listing 9-43, lines 2152–2184 | 同号 `src`；代码原文 |
| P0691-02 | `Listing 9-43` | 同号 `src` |
| P0691-03 | `This function resembles` | 同号 `src` |
| P0691-04 | `There are other variants` | 同号 `src` |
| P0691-05 | `9.5.2 Reading a Batch` | 同号 `src` |
| P0691-06 | `We start by examining` | 同号 `src` |

## PDF 物理页 692

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0692-01 | Listing 9-44, lines 2546–2593 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 693

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0693-01 | Listing 9-44, lines 2594–2604 | 同号 `src`；代码原文 |
| P0693-02 | `Listing 9-44` | 同号 `src` |
| P0693-03 | `We determine the range` | 同号 `src` |
| P0693-04 | `We use the struct kiocb` | 同号 `src` |
| P0693-05 | `The whole read operation` | 同号 `src` |
| P0693-06 | `We use this to calculate` | 同号 `src` |
| P0693-07 | `NOTE A consequence` | 同号 `src`；注意框 |
| P0693-08 | `At this point we have` | 同号 `src` |
| P0693-09 | `Before we proceed` | 同号 `src` |
| P0693-10 | `We perform the actual read` | 同号 `src` |
| P0693-11 | `We check to see whether` | 同号 `src` |

## PDF 物理页 694

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0694-01 | `This function unconditionally` | 同号 `src` |
| P0694-02 | `Afterwards we encounter` | 同号 `src` |
| P0694-03 | `Check whether we did` | 同号 `src`；分项标题 |
| P0694-04 | `Readahead may fail` | 同号 `src` |
| P0694-05 | `If readahead failed` | 同号 `src` |
| P0694-06 | `Last-ditch attempt` | 同号 `src` |
| P0694-07 | `Check for truncation` | 同号 `src`；辅助提取误置代码围栏，按 PDF 为普通文字 |
| P0694-08 | `Exit Finally` | 同号 `src` |
| P0694-09 | `We examine filemap_create_folio()` | 同号 `src` |
| P0694-10 | Listing 9-45, lines 2489–2500 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 695

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0695-01 | Listing 9-45, lines 2501–2532 | 同号 `src`；代码原文 |
| P0695-02 | `Listing 9-45` | 同号 `src` |
| P0695-03 | `We start by allocating` | 同号 `src`；原书 Section 12.2.1 照录 |
| P0695-04 | `If we unable to add` | 同号 `src` |
| P0695-05 | `Finally we perform` | 同号 `src` |
| P0695-06a | `Returning to filemap_get_pages()` | 同号 `src`；跨页段落前半，辅助提取误作标题 |

## PDF 物理页 696

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0695-06b | `contains specific additional information` | 同号 `src`；跨页段落后半 |
| P0696-01 | `In the first case` | 同号 `src`；辅助提取误作标题 |
| P0696-02 | `In the second case` | 同号 `src`；辅助提取误作标题 |
| P0696-03 | Listing 9-46, lines 2434–2486 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 697

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0697-01 | Listing 9-46, line 2487 | 同号 `src`；代码原文 |
| P0697-02 | `Listing 9-46` | 同号 `src` |
| P0697-03 | `We carefully lock` | 同号 `src` |
| P0697-04 | `if the locking is successful` | 同号 `src` |
| P0697-05 | `We check to see` | 同号 `src` |
| P0697-06 | `Otherwise, we perform` | 同号 `src` |
| P0697-07 | `When done we unlock` | 同号 `src` |
| P0697-08 | `Returning to filemap_get_pages()` | 同号 `src` |
| P0697-09 | `The heavy lifting` | 同号 `src` |
| P0697-10 | Listing 9-47, lines 2337–2354 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 698

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0698-01 | Listing 9-47, lines 2355–2380 | 同号 `src`；代码原文 |
| P0698-02 | `Listing 9-47` | 同号 `src` |
| P0698-03 | `We use the xarray` | 同号 `src` |
| P0698-04 | `Throughout we thread` | 同号 `src` |
| P0698-05 | `We start by checking` | 同号 `src` |
| P0698-06 | `Next, we consider` | 同号 `src` |
| P0698-07 | `Has the iteration terminated?` | 同号 `src`；列表项 |
| P0698-08a | `Is the entry exceptional?` | 同号 `src`；列表项前半，下页续 |

## PDF 物理页 699

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0698-08b | `values rather than pointers` | 同号 `src`；上页列表项续接 |
| P0699-01 | `Did we race with an invalidate/read?` | 同号 `src` |
| P0699-02 | `Did the folio get released?` | 同号 `src` |
| P0699-03 | `Has the folio moved?` | 同号 `src` |
| P0699-04 | `See also Listing 9-51` | 同号 `src` |
| P0699-05 | `Once we have ruled out` | 同号 `src` |
| P0699-06 | `After this, we then must` | 同号 `src` |
| P0699-07 | `If either of these` | 同号 `src` |
| P0699-08 | `Finally, we advance` | 同号 `src` |
| P0699-09 | `9.5.3 Reading a Single` | 同号 `src` |
| P0699-10 | `When we perform a page fault` | 同号 `src` |
| P0699-11 | Listing 9-48, lines 516–524 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 700

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0700-01 | Listing 9-48, lines 525–530 | 同号 `src`；代码原文 |
| P0700-02 | `Listing 9-48` | 同号 `src` |
| P0700-03 | `The folio is not locked` | 同号 `src` |
| P0700-04 | `In addition, __filemap_get_folio()` | 同号 `src` |
| P0700-05 | `__filemap_get_folio() uses` | 同号 `src` |
| P0700-06 | `FGP_ACCESSED` | 同号 `src` |
| P0700-07 | `FGP_LOCK` | 同号 `src` |
| P0700-08 | `FGP_ENTRY` | 同号 `src` |
| P0700-09 | `FGP_CREAT` | 同号 `src`；原文此项用 CREAT，后面 FGP_WRITE 项用 CREATE，分别照录 |
| P0700-10 | `FGP_FOR_MMAP` | 同号 `src` |
| P0700-11 | `FGP_WRITE` | 同号 `src`；原文 FGP_CREATE 与前项 FGP_CREAT 不一致，照录待复核 |
| P0700-12a | `FGP_NOFS` | 同号 `src`；跨页列表项前半 |

## PDF 物理页 701

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0700-12b | `physical page allocation` | 同号 `src`；跨页列表项后半 |
| P0701-01 | `FGP_NOWAIT` | 同号 `src` |
| P0701-02 | `FGP_STABLE` | 同号 `src` |
| P0701-03 | `We start by examining` | 同号 `src` |
| P0701-04 | Listing 9-49, lines 1881–1919 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 702

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0702-01 | Listing 9-49, lines 1920–1957 | 同号 `src`；代码原文 |
| P0702-02 | `Listing 9-49` | 同号 `src` |
| P0702-03 | `The actual read` | 同号 `src` |
| P0702-04a | `NOTE It’s important` | 同号 `src`；注意框前半，下页续 |

## PDF 物理页 703

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0702-04b | `and thus referenced by a page table` | 同号 `src`；注意框续接 |
| P0703-01 | `We start by examining whether` | 同号 `src` |
| P0703-02 | `Next, we check whether` | 同号 `src` |
| P0703-03 | `We then try to lock` | 同号 `src` |
| P0703-04 | `After the locking logic` | 同号 `src` |
| P0703-05 | `Returning to the lock logic` | 同号 `src` |
| P0703-06 | `Finally, once the lock` | 同号 `src` |
| P0703-07 | `In this instance` | 同号 `src` |
| P0703-08 | `Finally the locking logic` | 同号 `src` |
| P0703-09 | `At this point` | 同号 `src`；原书把第 1998 行称作返回行，照录待复核 |
| P0703-10 | Listing 9-50, lines 1958–1967 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 704

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0704-01 | Listing 9-50, lines 1968–1998 | 同号 `src`；代码原文 |
| P0704-02 | `Listing 9-50` | 同号 `src` |
| P0704-03 | `We only actually do something` | 同号 `src` |
| P0704-04 | `We start by determining` | 同号 `src` |
| P0704-05 | `Next we perform` | 同号 `src` |
| P0704-06a | `If this allocation fails` | 同号 `src`；跨页段落前半 |

## PDF 物理页 705

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0704-06b | `FGP_FOR_MMAP or we do` | 同号 `src`；跨页段落后半 |
| P0705-01 | `We then add` | 同号 `src`；原书 Section 12.2.1 照录 |
| P0705-02 | `If an error occurs` | 同号 `src` |
| P0705-03 | `Finally, if FGP_FOR_MMAP` | 同号 `src` |
| P0705-04 | `The actual lookup` | 同号 `src` |
| P0705-05 | `We examine this function` | 同号 `src` |
| P0705-06 | Listing 9-51, lines 1818–1836 | 同号 `src`；代码注释原文 |
| P0705-07 | `Listing 9-51` | 同号 `src` |
| P0705-08 | `This protocol details` | 同号 `src` |
| P0705-09 | `We examine how folio removal` | 同号 `src`；原文句法瑕疵，按可核实含义译出 |

## PDF 物理页 706

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0706-01 | `To handle this` | 同号 `src` |
| P0706-02 | Listing 9-52, lines 1838–1879 | 同号 `src`；代码原文 |

## PDF 物理页 707

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0707-01 | `Listing 9-52` | 同号 `src` |
| P0707-02 | `This parallels filemap_get_read_batch()` | 同号 `src` |
| P0707-03 | `Next we check to see` | 同号 `src` |
| P0707-04 | `Next we try to increment` | 同号 `src` |
| P0707-05 | `Finally, now we have incremented` | 同号 `src` |
| P0707-06 | `9.5.4 Reading a Single Folio` | 同号 `src` |
| P0707-07 | `There are a number` | 同号 `src` |
| P0707-08 | Figure 9-9 labels and arrows | 同号 `src`；依据 PDF 原页图像恢复关系，保留原页快照 |
| P0707-09 | `Figure 9-9` | 同号 `src` |
| P0707-10 | `Regardless of what invokes` | 同号 `src` |

## PDF 物理页 708

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0708-01 | Listing 9-53, lines 3472–3518 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 709

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0709-01 | Listing 9-53, lines 3519–3530 | 同号 `src`；代码原文 |
| P0709-02 | `Listing 9-53` | 同号 `src` |
| P0709-03 | `The function is passed` | 同号 `src` |
| P0709-04 | `We attempt to retrieve` | 同号 `src`；原文 `files` 疑为 `fails`，按上下文译出 |
| P0709-05 | `We then add` | 同号 `src`；原书 Section 12.2.1 照录 |
| P0709-06 | `If we are unable` | 同号 `src` |
| P0709-07 | `otherwise, if another error` | 同号 `src` |
| P0709-08 | `If we allocated a folio` | 同号 `src` |
| P0709-09 | `If we did indeed locate` | 同号 `src` |
| P0709-10 | `When we try to lock` | 同号 `src` |
| P0709-11a | `Before we read from disk` | 同号 `src`；跨页段落前半 |

## PDF 物理页 710

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0709-11b | `the procedure` | 同号 `src`；跨页段落后半 |
| P0710-01 | `Next we examine` | 同号 `src` |
| P0710-02 | `Finally we are in the position` | 同号 `src` |
| P0710-03 | `If this fails` | 同号 `src` |
| P0710-04 | `Finally, all being well` | 同号 `src` |
| P0710-05 | `9.5.5 Adding Folios` | 同号 `src` |
| P0710-06 | `Once folios intended` | 同号 `src` |
| P0710-07 | Listing 9-54, lines 926–951 | 同号 `src`；代码原文 |
| P0710-08 | `Listing 9-54` | 同号 `src` |
| P0710-09 | `Note that we track` | 同号 `src` |
| P0710-10 | `This locks the folio` | 同号 `src`；原书称无错时也清锁，与末句及代码矛盾，忠实保留待复核 |

## PDF 物理页 711

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0711-01 | `Finally if this succeeded` | 同号 `src`；原书 Section ?? 占位照录 |
| P0711-02 | `We examine __filemap_add_folio()` | 同号 `src` |
| P0711-03 | Listing 9-55, lines 838–892 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 712

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0712-01 | Listing 9-55, lines 893–923 | 同号 `src`；代码原文 |
| P0712-02 | `Listing 9-55` | 同号 `src` |
| P0712-03 | `NOTE The majority` | 同号 `src`；注意框 |
| P0712-04 | `This establishes a struct xa_state` | 同号 `src` |
| P0712-05 | `We take special care` | 同号 `src` |
| P0712-06 | `As part of this` | 同号 `src` |
| P0712-07 | `We then enter a loop` | 同号 `src` |
| P0712-08 | `If this is so` | 同号 `src` |

## PDF 物理页 713

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0713-01 | `In ordinary circumstances` | 同号 `src` |
| P0713-02 | `The complexity here` | 同号 `src` |
| P0713-03 | `This, combined` | 同号 `src` |
| P0713-04 | `We start by determining` | 同号 `src` |
| P0713-05 | `At this point` | 同号 `src`；原书称 xas_find_conflict，代码为 xas_for_each_conflict，照录待复核 |
| P0713-06 | `If any entry discovered` | 同号 `src` |
| P0713-07 | `If we did, in fact` | 同号 `src` |
| P0713-08 | `Ultimately the folio` | 同号 `src` |
| P0713-09 | `Importantly, we update` | 同号 `src`；原书称页表条目而非页缓存条目，照录待复核 |
| P0713-10 | `This is very important` | 同号 `src` |
| P0713-11 | `9.6 Reading Folios` | 同号 `src` |
| P0713-12 | `There are two principle means` | 同号 `src` |
| P0713-13 | `There are a number` | 同号 `src` |
| P0713-14 | `When reading folios` | 同号 `src` |

## PDF 物理页 714

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0714-01 | `In addition to this` | 同号 `src` |
| P0714-02 | `Regardless of where` | 同号 `src` |
| P0714-03 | Listing 9-56, lines 2382–2406 | 同号 `src`；代码原文 |
| P0714-04 | `Listing 9-56` | 同号 `src` |
| P0714-05 | `We require the folio` | 同号 `src`；辅助提取误作标题 |
| P0714-06 | `This function is essentially` | 同号 `src` |
| P0714-07 | Listing 9-57, line 493 | 同号 `src`；代码原文 |
| P0714-08 | `Listing 9-57` | 同号 `src` |
| P0714-09 | `This function accepts` | 同号 `src` |
| P0714-10 | `Before we invoke` | 同号 `src` |

## PDF 物理页 715

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0715-01 | `If the filler callback` | 同号 `src` |
| P0715-02 | `Otherwise, we invoke shrink_readahead_size_eio()` | 同号 `src` |
| P0715-03 | `Ultimately the actual read` | 同号 `src` |
| P0715-04 | `This is why` | 同号 `src` |
| P0715-05 | `Typically, when disk I/O` | 同号 `src` |
| P0715-06 | Listing 9-58, lines 1630–1655 | 同号 `src`；代码原文 |
| P0715-07 | `Listing 9-58` | 同号 `src` |
| P0715-08a | `This is divided into` | 同号 `src`；跨页段落前半 |

## PDF 物理页 716

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0715-08b | `ally set an error` | 同号 `src`；跨页段落后半 |
| P0716-01 | `For writeback we invoke` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0716-02 | `Pertinent here is the read case` | 同号 `src` |
| P0716-03 | `9.7 Readahead` | 同号 `src` |
| P0716-04 | `Readahead is the process` | 同号 `src` |
| P0716-05 | `The readahead mechanism allows` | 同号 `src` |
| P0716-06 | `The former kind` | 同号 `src` |
| P0716-07 | `This allows for` | 同号 `src` |
| P0716-08 | `The maximum number` | 同号 `src` |
| P0716-09 | `This parameter can be changed` | 同号 `src` |
| P0716-10 | `This readahead value` | 同号 `src` |
| P0716-11a | `You can also use` | 同号 `src`；跨页段落前半 |

## PDF 物理页 717

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0716-11b | `for e.g. /dev/sda1` | 同号 `src`；跨页段落后半 |
| P0717-01 | `Readahead behaviour` | 同号 `src` |
| P0717-02 | `This therefore allows` | 同号 `src` |
| P0717-03 | Table 9-1, all three modes and five columns | 同号 `src`；依据 PDF 原页恢复表格，保留快照 |
| P0717-04 | `The readahead itself` | 同号 `src` |
| P0717-05 | `There are two kinds` | 同号 `src` |
| P0717-06 | `Synchronous Readahead` | 同号 `src` |
| P0717-07 | `Asynchronous Readahead` | 同号 `src` |
| P0717-08 | `We examine the code paths` | 同号 `src` |

## PDF 物理页 718

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0718-01 | Figure 9-10 call paths and branch labels | 同号 `src`；依据 PDF 原页恢复图示关系，保留快照 |
| P0718-02 | `Figure 9-10` | 同号 `src` |
| P0718-03 | `NOTE There is additionally` | 同号 `src`；注意框 |
| P0718-04 | `Before we examine` | 同号 `src` |
| P0718-05 | Listing 9-59, lines 1152–1167 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 719

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0719-01 | Listing 9-59, lines 1168–1176 | 同号 `src`；代码原文 |
| P0719-02 | `Listing 9-59` | 同号 `src` |
| P0719-03 | `Examining each field` | 同号 `src` |
| P0719-04 | `file The struct file` | 同号 `src` |
| P0719-05 | `mapping The struct address_space` | 同号 `src` |
| P0719-06 | `ra A file_ra_state` | 同号 `src` |
| P0719-07 | `_index (internal)` | 同号 `src`；辅助提取将折行正文误作代码 |
| P0719-08 | `_nr_pages (internal)` | 同号 `src`；辅助提取将折行正文误作代码 |
| P0719-09 | `_batch_count (internal)` | 同号 `src`；原书 `reaahead_batch_count()` 拼写照录待复核 |
| P0719-10 | `Typically a struct readahead_control` | 同号 `src` |
| P0719-11 | Listing 9-60 macro | 同号 `src`；代码原文 |
| P0719-12 | `Listing 9-60` | 同号 `src` |

## PDF 物理页 720

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0720-01 | `This initialises` | 同号 `src`；辅助提取误作标题 |
| P0720-02 | `We examine file readahead state` | 同号 `src`；辅助提取误作标题 |
| P0720-03 | Listing 9-61, lines 908–929 | 同号 `src`；代码原文 |
| P0720-04 | `Listing 9-61` | 同号 `src` |
| P0720-05 | `Examining each field` | 同号 `src` |
| P0720-06 | `start The index` | 同号 `src` |
| P0720-07 | `size The number` | 同号 `src` |
| P0720-08 | `async_size The number` | 同号 `src` |
| P0720-09 | `ra_pages Maximum number` | 同号 `src` |
| P0720-10 | `mmap_miss The number` | 同号 `src` |

## PDF 物理页 721

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0721-01 | `prev_pos The last byte` | 同号 `src` |
| P0721-02 | `This type is initialised` | 同号 `src` |
| P0721-03 | Listing 9-62, lines 134–143 | 同号 `src`；代码原文 |
| P0721-04 | `Listing 9-62` | 同号 `src` |
| P0721-05 | `This function simply sets` | 同号 `src` |
| P0721-06 | `9.7.1 Synchronous Readahead` | 同号 `src` |
| P0721-07 | `There is a significant difference` | 同号 `src` |
| P0721-08 | `We start by examining` | 同号 `src` |
| P0721-09 | Listing 9-63, lines 2691–2705 | 同号 `src`；代码原文，下页续，文字层长注释折行 |

## PDF 物理页 722

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0722-01 | Listing 9-63, lines 2706–2760 | 同号 `src`；代码原文 |
| P0722-02 | `Listing 9-63` | 同号 `src` |
| P0722-03 | `The function forms part` | 同号 `src` |

## PDF 物理页 723

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0723-01 | `As a result` | 同号 `src` |
| P0723-02 | `We see the use` | 同号 `src` |
| P0723-03 | `The other fields` | 同号 `src` |
| P0723-04 | `Immediately, we check` | 同号 `src` |
| P0723-05 | `Equally, if the BDI` | 同号 `src` |
| P0723-06 | `9.7.1.1 Sequential Page Fault Read` | 同号 `src`；小节标题与同段正文 |
| P0723-07 | `In this instance` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0723-08 | `Note that we perform` | 同号 `src` |
| P0723-09 | `When we perform` | 同号 `src` |
| P0723-10 | `9.7.1.2 mmap Readaround` | 同号 `src`；小节标题与同段正文 |
| P0723-11 | `Each time this function` | 同号 `src` |

## PDF 物理页 724

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0724-01 | `Each time a cache hit` | 同号 `src` |
| P0724-02 | `If, at this stage` | 同号 `src` |
| P0724-03 | `Otherwise we specify` | 同号 `src` |
| P0724-04 | `The readahead is placed` | 同号 `src` |
| P0724-05 | Figure 9-11 labels and visual range | 同号 `src`；依据 PDF 原页恢复，保留快照 |
| P0724-06 | `Figure 9-11` | 同号 `src` |
| P0724-07 | `9.7.1.3 read() Synchronous Readahead` | 同号 `src`；小节标题与同段正文 |
| P0724-08 | Listing 9-64, lines 1196–1208 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 725

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0725-01 | Listing 9-64, lines 1209–1216 | 同号 `src`；代码原文 |
| P0725-02 | `Listing 9-64` | 同号 `src` |
| P0725-03 | `This declares a struct readahead_control` | 同号 `src` |
| P0725-04 | `This object is then passed` | 同号 `src`；辅助提取误作标题 |
| P0725-05 | `9.7.1.4 Shared Synchronous Readahead` | 同号 `src`；小节标题与同段正文 |
| P0725-06 | Listing 9-65, lines 675–698 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 726

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0726-01 | Listing 9-65, lines 699–700 | 同号 `src`；代码原文 |
| P0726-02 | `Listing 9-65` | 同号 `src` |
| P0726-03 | `This first checks` | 同号 `src` |
| P0726-04 | `Ordinarily you’d expect` | 同号 `src` |
| P0726-05 | `However, it was determined` | 同号 `src` |
| P0726-06 | `This logic is not relevant` | 同号 `src` |
| P0726-07 | `When this edge case` | 同号 `src` |
| P0726-08 | `We also consider` | 同号 `src` |
| P0726-09 | `In the case` | 同号 `src` |
| P0726-10 | `Note that any folio` | 同号 `src` |
| P0726-11 | `In the likely case` | 同号 `src` |
| P0726-12 | `9.7.1.5 Forced Readahead` | 同号 `src`；小节标题与同段正文 |
| P0726-13 | Listing 9-66, lines 296–301 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 727

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0727-01 | Listing 9-66, lines 302–329 | 同号 `src`；代码原文 |
| P0727-02 | `Listing 9-66` | 同号 `src` |
| P0727-03 | `This aborts if` | 同号 `src` |
| P0727-04 | `Otherwise, a simple form` | 同号 `src`；辅助提取误作标题 |
| P0727-05 | `The struct backing_dev_info->io_pages` | 同号 `src` |
| P0727-06 | `We use this value` | 同号 `src`；原书 `do_page_cahe_ra()` 拼写照录待复核 |

## PDF 物理页 728

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0728-01 | `9.7.2 Asynchronous Readahead` | 同号 `src` |
| P0728-02 | `Asynchronous readahead is performed` | 同号 `src` |
| P0728-03 | `This is set by either` | 同号 `src` |
| P0728-04 | `In the case of a read()` | 同号 `src` |
| P0728-05 | Listing 9-67, lines 2534–2544 | 同号 `src`；代码原文 |
| P0728-06 | `Listing 9-67` | 同号 `src` |
| P0728-07 | `This defines the struct readahead_control` | 同号 `src` |
| P0728-08 | `If the kernel I/O` | 同号 `src` |
| P0728-09 | `We then defer` | 同号 `src` |
| P0728-10 | `NOTE As discussed` | 同号 `src`；注意框 |
| P0728-11a | `In the case of a page fault` | 同号 `src`；跨页段落前半 |

## PDF 物理页 729

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0728-11b | `been tried` | 同号 `src`；跨页段落后半 |
| P0729-01 | Listing 9-68, lines 3032–3059 | 同号 `src`；代码原文，文字层长注释折行 |
| P0729-02 | `Listing 9-68` | 同号 `src` |
| P0729-03 | `This defines the readahead object` | 同号 `src` |
| P0729-04 | `If the struct vm_area_struct` | 同号 `src` |
| P0729-05 | `Otherwise, we update` | 同号 `src` |
| P0729-06 | `Finally, if PG_readahead` | 同号 `src` |

## PDF 物理页 730

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0730-01 | `9.7.2.1 Shared Asynchronous Readahead` | 同号 `src`；小节标题与同段正文 |
| P0730-02 | Listing 9-69, lines 703–722 | 同号 `src`；代码原文 |
| P0730-03 | `Listing 9-69` | 同号 `src` |
| P0730-04 | `If readahead is disabled` | 同号 `src` |
| P0730-05 | `Otherwise we are careful` | 同号 `src` |
| P0730-06 | `Otherwise, we clear` | 同号 `src` |
| P0730-07 | `Finally, we defer` | 同号 `src` |
| P0730-08 | `9.7.3 On-Demand Readahead` | 同号 `src` |
| P0730-09 | `When asynchronous readahead` | 同号 `src` |
| P0730-10 | `In this instance` | 同号 `src` |
| P0730-11a | `As this function is rather complicated` | 同号 `src`；跨页段落前半 |

## PDF 物理页 731

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0730-11b | `quential read() operations` | 同号 `src`；跨页段落后半 |
| P0731-01 | Figure 9-12 visual sequence | 同号 `src`；依据 PDF 原页恢复规模与标志，保留快照 |
| P0731-02 | `Figure 9-12` | 同号 `src` |
| P0731-03 | `Note that dashed boxes` | 同号 `src` |
| P0731-04 | `As we will examine shortly` | 同号 `src` |
| P0731-05 | `The first folio tagged` | 同号 `src` |
| P0731-06 | `This first asynchronous readahead` | 同号 `src` |
| P0731-07 | `From here on` | 同号 `src` |
| P0731-08a | `Even if the user closes` | 同号 `src`；跨页段落前半 |

## PDF 物理页 732

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0731-08b | `context-based sequential reads` | 同号 `src`；跨页段落后半 |
| P0732-01 | `In all cases` | 同号 `src` |
| P0732-02 | `As we explore in the reclaim chapter` | 同号 `src` |
| P0732-03 | `Let’s examine this in detail` | 同号 `src` |
| P0732-04 | Listing 9-70, lines 553–572 | 同号 `src`；代码原文 |
| P0732-05 | `Listing 9-70` | 同号 `src` |
| P0732-06 | `We start by obtaining` | 同号 `src` |
| P0732-07 | `We then check` | 同号 `src` |
| P0732-08 | `Once we have established` | 同号 `src` |

## PDF 物理页 733

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0733-01 | Listing 9-71, lines 574–620 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 734

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0734-01 | Listing 9-71, lines 621–639 | 同号 `src`；代码原文 |
| P0734-02 | `Listing 9-71` | 同号 `src` |
| P0734-03 | `We have special handling` | 同号 `src` |
| P0734-04 | `Next we consider` | 同号 `src` |
| P0734-05 | `In this instance` | 同号 `src` |
| P0734-06 | Listing 9-72, lines 351–363 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 735

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0735-01 | Listing 9-72, lines 364–365 | 同号 `src`；代码原文 |
| P0735-02 | `Listing 9-72` | 同号 `src` |
| P0735-03 | `This is entirely heuristic` | 同号 `src` |
| P0735-04 | `Note that, since we` | 同号 `src` |
| P0735-05 | `If we do encounter` | 同号 `src` |
| P0735-06 | `In this case` | 同号 `src` |
| P0735-07 | `Here we attempt` | 同号 `src` |
| P0735-08 | `If none is found` | 同号 `src` |
| P0735-09 | `Otherwise we setup` | 同号 `src` |
| P0735-10 | `Next we consider` | 同号 `src` |
| P0735-11 | `The struct file_ra_state->prev_pos` | 同号 `src` |
| P0735-12 | `This might be caused` | 同号 `src` |
| P0735-13 | `Finally we become` | 同号 `src` |
| P0735-14 | Listing 9-73, lines 424–429 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 736

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0736-01 | Listing 9-73, lines 430–453 | 同号 `src`；代码原文 |
| P0736-02 | `Listing 9-73` | 同号 `src` |
| P0736-03 | `This utilises count_history_pages()` | 同号 `src` |
| P0736-04 | `If the size is less` | 同号 `src`；原文 less 而代码 <=，照录待复核 |
| P0736-05 | `Otherwise, we accept` | 同号 `src` |
| P0736-06 | `We then set` | 同号 `src` |
| P0736-07 | `Examining count_history_pages()` | 同号 `src`；辅助提取误作代码 |
| P0736-08 | Listing 9-74, lines 406–409 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 737

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0737-01 | Listing 9-74, lines 410–422 | 同号 `src`；代码原文 |
| P0737-02 | `Listing 9-74` | 同号 `src` |
| P0737-03 | `This uses page_cache_prev_miss()` | 同号 `src` |
| P0737-04 | `Subtracting this` | 同号 `src` |
| P0737-05 | Listing 9-75, lines 641–666 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 738

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0738-01 | Listing 9-75, lines 667–673 | 同号 `src`；代码原文 |
| P0738-02 | `Listing 9-75` | 同号 `src` |
| P0738-03 | `In the instance that no sequential` | 同号 `src` |
| P0738-04 | `In the case that initial` | 同号 `src` |
| P0738-05 | `We set the position` | 同号 `src`；原文 async_size 文字与代码条件式疑有出入，照录待复核 |
| P0738-06 | Listing 9-76, lines 331–349 | 同号 `src`；代码原文 |
| P0738-07 | `Listing 9-76` | 同号 `src` |
| P0738-08 | `This heuristically determines` | 同号 `src`；原书称取平方，代码没有平方，照录待复核 |

## PDF 物理页 739

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0739-01 | `This then falls through` | 同号 `src` |
| P0739-02 | `There is an additional check` | 同号 `src`；原文语法缺损，按可核实含义译出 |
| P0739-03 | `Finally, we set` | 同号 `src` |
| P0739-04 | `9.7.4 Common Readahead Code` | 同号 `src` |
| P0739-05 | `There are two functions` | 同号 `src` |
| P0739-06 | Listing 9-77, lines 490–521 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 740

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0740-01 | Listing 9-77, lines 522–551 | 同号 `src`；代码原文 |
| P0740-02 | `Listing 9-77` | 同号 `src` |
| P0740-03 | `This function uses mapping_large_folio_support()` | 同号 `src` |
| P0740-04 | `We instead note` | 同号 `src` |
| P0740-05 | Listing 9-78, lines 269–275 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 741

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0741-01 | Listing 9-78, lines 276–294 | 同号 `src`；代码原文 |
| P0741-02 | `Listing 9-78` | 同号 `src` |
| P0741-03 | `The lookahead_size parameter` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0741-04 | `This starts by checking` | 同号 `src` |
| P0741-05 | `Finally the number of pages` | 同号 `src` |
| P0741-06 | Listing 9-79, lines 186–199 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 742

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0742-01 | Listing 9-79, lines 200–246 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 743

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0743-01 | Listing 9-79, lines 247–266 | 同号 `src`；代码原文 |
| P0743-02 | `Listing 9-79` | 同号 `src` |
| P0743-03 | `This function performs the meat` | 同号 `src` |
| P0743-04 | `We establish the GFP flags` | 同号 `src` |
| P0743-05 | `We also utilise memalloc_nofs_save()` | 同号 `src` |
| P0743-06 | `We acquire the invalidation lock` | 同号 `src` |
| P0743-07 | `We then loop through each` | 同号 `src` |
| P0743-08 | `If so, we go ahead` | 同号 `src` |
| P0743-09a | `Otherwise, we allocate` | 同号 `src`；跨页段落前半 |

## PDF 物理页 744

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0743-09b | `filemap_add_folio()` | 同号 `src`；跨页段落后半，原书 `Section` 后缺节号 |
| P0744-01 | `If adding the folio` | 同号 `src` |
| P0744-02 | `Next, we see` | 同号 `src` |
| P0744-03 | `NOTE For completeness` | 同号 `src`；注意框 |
| P0744-04 | `After this is complete` | 同号 `src` |
| P0744-05 | `9.7.5 Physical Readahead` | 同号 `src` |
| P0744-06 | `The actual physical act` | 同号 `src` |
| P0744-07 | Listing 9-80, lines 146–174 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 745

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0745-01 | Listing 9-80, lines 175–184 | 同号 `src`；代码原文 |
| P0745-02 | `Listing 9-80` | 同号 `src` |
| P0745-03 | `We start by checking` | 同号 `src` |
| P0745-04 | `Then we determine` | 同号 `src` |
| P0745-05 | `If none is provided` | 同号 `src` |
| P0745-06 | `If the file system is unable` | 同号 `src` |
| P0745-07 | `We make sure` | 同号 `src` |
| P0745-08 | `The file system-specified` | 同号 `src` |
| P0745-09 | Listing 9-81, lines 1277–1292 | 同号 `src`；代码原文 |

## PDF 物理页 746

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0746-01 | `Listing 9-81` | 同号 `src` |
| P0746-02 | `This simply defers` | 同号 `src` |
| P0746-03 | Listing 9-82, lines 1241–1259 | 同号 `src`；代码原文 |
| P0746-04 | `Listing 9-82` | 同号 `src` |
| P0746-05 | `Everything is performed` | 同号 `src` |
| P0746-06 | `This is because` | 同号 `src` |
| P0746-07 | `This simply uses xa_load()` | 同号 `src` |
| P0746-08 | `This therefore allows` | 同号 `src` |
| P0746-09 | `9.8 Fault-Around` | 同号 `src` |
| P0746-10 | `In order to minimise` | 同号 `src` |
| P0746-11 | `Importantly, this only` | 同号 `src` |

## PDF 物理页 747

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0747-01 | `We discuss this faulting mechanism` | 同号 `src` |
| P0747-02 | Listing 9-83, lines 4443–4484 | 同号 `src`；代码原文，下页续；文字层折行 |

## PDF 物理页 748

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0748-01 | Listing 9-83, lines 4485–4494 | 同号 `src`；代码原文 |
| P0748-02 | `Listing 9-83` | 同号 `src` |
| P0748-03 | `Broadly speaking` | 同号 `src` |
| P0748-04 | `This defaults to 64 KiB` | 同号 `src` |
| P0748-05 | `We go into more detail` | 同号 `src`；原句语法残缺，按可核实含义译出 |
| P0748-06 | `Here we will instead focus` | 同号 `src` |
| P0748-07 | `As with reading data` | 同号 `src` |
| P0748-08 | Listing 9-84, lines 3322–3337 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 749

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0749-01 | Listing 9-84, lines 3338–3396 | 同号 `src`；代码原文 |
| P0749-02 | `Listing 9-84` | 同号 `src` |

## PDF 物理页 750

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0750-01 | `After some initialisation` | 同号 `src` |
| P0750-02 | `We retrieve the first folio` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0750-03 | Listing 9-85, lines 3306–3312 | 同号 `src`；代码原文 |
| P0750-04 | `Listing 9-85` | 同号 `src` |
| P0750-05 | `This calls the next_uptodate_page()` | 同号 `src` |
| P0750-06 | `We provide a folio` | 同号 `src` |
| P0750-07 | `Later in the loop` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0750-08 | Listing 9-86, lines 3314–3320 | 同号 `src`；代码原文 |
| P0750-09 | `Listing 9-86` | 同号 `src` |
| P0750-10 | `This is roughly equivalent` | 同号 `src` |
| P0750-11 | `Each of these` | 同号 `src` |
| P0750-12 | `We’ll return` | 同号 `src` |
| P0750-13 | `If first_map_page() fails` | 同号 `src` |
| P0750-14 | `Otherwise, we determine` | 同号 `src`；原文说减去差值，与清单代码中的加法不一致，照录待复核 |

## PDF 物理页 751

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0751-01 | `This mimics the logic` | 同号 `src` |
| P0751-02 | `Once this address is obtained` | 同号 `src` |
| P0751-03 | `With this lock acquired` | 同号 `src` |
| P0751-04 | `We loop around` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0751-05 | `Note that at this stage` | 同号 `src` |
| P0751-06 | `We may actually encounter` | 同号 `src` |
| P0751-07 | `We keep track` | 同号 `src` |
| P0751-08 | `We then update offsets` | 同号 `src` |
| P0751-09 | `If the page fault state field` | 同号 `src` |
| P0751-10 | `At this stage` | 同号 `src` |
| P0751-11 | `For architectures that need it` | 同号 `src` |
| P0751-12 | `After this is done` | 同号 `src` |
| P0751-13 | `Note that we only unlock` | 同号 `src` |
| P0751-14 | `Now we have examined` | 同号 `src` |
| P0751-15 | Listing 9-87, lines 3265–3269 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 752

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0752-01 | Listing 9-87, lines 3270–3304 | 同号 `src`；代码原文 |
| P0752-02 | `Listing 9-87` | 同号 `src` |
| P0752-03 | `This is a useful helper` | 同号 `src` |
| P0752-04 | `Note that this function` | 同号 `src` |

## PDF 物理页 753

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0753-01 | `The function is handed` | 同号 `src` |
| P0753-02 | `We cover the case` | 同号 `src` |
| P0753-03 | `We do a fast check` | 同号 `src`；原书称 folio_try_get_rcu() 取锁，代码为取引用，照录待复核 |
| P0753-04 | `We check whether` | 同号 `src` |
| P0753-05 | `Next we perform the key check` | 同号 `src` |
| P0753-06 | `We then carefully check` | 同号 `src` |
| P0753-07 | `We then attempt` | 同号 `src` |
| P0753-08 | `With the lock acquired` | 同号 `src` |
| P0753-09 | `Equally, we perform` | 同号 `src` |
| P0753-10 | `Finally we perform` | 同号 `src` |
| P0753-11 | `If all checks` | 同号 `src` |
| P0753-12 | `9.9 Removing Page Cache Entries` | 同号 `src` |
| P0753-13 | `The removal of folios` | 同号 `src` |
| P0753-14 | `However, we start` | 同号 `src` |

## PDF 物理页 754

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0754-01 | `We therefore examine` | 同号 `src` |
| P0754-02 | `Next we examine` | 同号 `src` |
| P0754-03 | `9.9.1 Removing Folios` | 同号 `src` |
| P0754-04 | `The most straightforward means` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0754-05 | Listing 9-88, lines 240–262 | 同号 `src`；代码原文 |
| P0754-06 | `Listing 9-88` | 同号 `src` |
| P0754-07 | `Note that this function` | 同号 `src` |
| P0754-08 | `This requires the incoming folio` | 同号 `src` |
| P0754-09 | `Finally this invokes filemap_free_folio()` | 同号 `src`；辅助提取误作代码 |
| P0754-10 | `We examine __filemap_remove_folio()` | 同号 `src` |

## PDF 物理页 755

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0755-01 | Listing 9-89, lines 212–224 | 同号 `src`；代码原文 |
| P0755-02 | `Listing 9-89` | 同号 `src` |
| P0755-03 | `This updates statistics` | 同号 `src` |
| P0755-04 | Listing 9-90, lines 124–146 | 同号 `src`；代码原文 |
| P0755-05 | `Listing 9-90` | 同号 `src` |
| P0755-06 | `This replaces the page cache entry` | 同号 `src` |
| P0755-07 | `We also clear any marks` | 同号 `src`；辅助提取误作标题 |
| P0755-08 | `Finally, and very importantly` | 同号 `src` |
| P0755-09 | `We also update` | 同号 `src` |

## PDF 物理页 756

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0756-01 | `In addition to removing` | 同号 `src` |
| P0756-02 | Listing 9-91, lines 318–342 | 同号 `src`；代码原文 |
| P0756-03 | `Listing 9-91` | 同号 `src` |
| P0756-04 | `This mirrors the __filemap_remove_folio()` | 同号 `src` |
| P0756-05 | `As before, folios` | 同号 `src` |
| P0756-06 | Listing 9-92, lines 264–274 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 757

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0757-01 | Listing 9-92, lines 275–305 | 同号 `src`；代码原文，源书行号异常照录 |
| P0757-02 | `Listing 9-92` | 同号 `src` |
| P0757-03a | `This iterates over all` | 同号 `src`；跨页段落前半 |

## PDF 物理页 758

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0757-03b | `we skip, asserting` | 同号 `src`；跨页段落后半，辅助提取误作标题 |
| P0758-01 | `We then assign NULL` | 同号 `src` |
| P0758-02 | `9.9.2 Folio Truncation` | 同号 `src` |
| P0758-03 | `There are a number of ways` | 同号 `src` |
| P0758-04 | Figure 9-13 function arrows and labels | 同号 `src`；依据 PDF 原页核对，保留快照 |
| P0758-05 | `Figure 9-13` | 同号 `src` |
| P0758-06 | `First we examine` | 同号 `src`；辅助提取误作标题 |
| P0758-07 | Listing 9-93, lines 758–770 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 759

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0759-01 | Listing 9-93, lines 771–779 | 同号 `src`；代码原文 |
| P0759-02 | `Listing 9-93` | 同号 `src` |
| P0759-03 | `This updates the file size` | 同号 `src` |
| P0759-04 | `The truncation is then deferring` | 同号 `src`；辅助提取误作标题 |
| P0759-05 | Listing 9-94, lines 723–753 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 760

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0760-01 | Listing 9-94, lines 754–755 | 同号 `src`；代码原文 |
| P0760-02 | `Listing 9-94` | 同号 `src` |
| P0760-03 | `This unmaps mappings` | 同号 `src` |
| P0760-04 | `The unmapping is done` | 同号 `src` |
| P0760-05 | `It defers the actual truncation` | 同号 `src`；辅助提取误作标题 |
| P0760-06 | `Before we examine this` | 同号 `src`；辅助提取误作标题 |
| P0760-07 | Listing 9-95, lines 456–487 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 761

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0761-01 | Listing 9-95, line 488 | 同号 `src`；代码原文 |
| P0761-02 | `Listing 9-95` | 同号 `src` |
| P0761-03 | `This function is invoked` | 同号 `src` |
| P0761-04 | Listing 9-96, lines 437–454 | 同号 `src`；代码原文 |
| P0761-05 | `Listing 9-96` | 同号 `src` |
| P0761-06 | `This invokes truncate_inode_pages_range()` | 同号 `src` |
| P0761-07 | `The kernel also provides` | 同号 `src`；辅助提取误作标题 |
| P0761-08 | Listing 9-97, lines 833–847 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 762

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0762-01 | Listing 9-97, lines 848–868 | 同号 `src`；代码原文 |
| P0762-02 | `Listing 9-97` | 同号 `src` |
| P0762-03 | `This provides the means` | 同号 `src` |
| P0762-04 | `This function achieves that` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0762-05 | Listing 9-98, lines 306–318 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 763

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0763-01 | Listing 9-98, lines 319–362 | 同号 `src`；代码原文，文字层折行 |
| P0763-02 | `Listing 9-98` | 同号 `src` |

## PDF 物理页 764

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0764-01 | `As the comment suggests` | 同号 `src` |
| P0764-02 | `If the mapping is empty` | 同号 `src` |
| P0764-03 | `We initialise the folio batch` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0764-04 | Listing 9-99, lines 363–375 | 同号 `src`；代码原文 |
| P0764-05 | `Listing 9-99` | 同号 `src` |
| P0764-06 | `We use find_lock_entries()` | 同号 `src` |
| P0764-07 | `We invoke truncate_folio_batch_exceptionals()` | 同号 `src` |
| P0764-08 | `For each valid folio` | 同号 `src` |
| P0764-09 | `Once truncation has completed` | 同号 `src` |
| P0764-10 | `We then unlock` | 同号 `src` |
| P0764-11 | `Once this first pass` | 同号 `src` |
| P0764-12 | Listing 9-100, line 363 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 765

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0765-01 | Listing 9-100, lines 364–385 | 同号 `src`；代码原文 |
| P0765-02 | `Listing 9-100` | 同号 `src` |
| P0765-03 | `We start by setting same_folio` | 同号 `src` |
| P0765-04 | `We use FGP_LOCK` | 同号 `src` |
| P0765-05 | `Once obtained` | 同号 `src` |
| P0765-06 | `In the instance that this was` | 同号 `src` |
| P0765-07 | `After this operation` | 同号 `src` |
| P0765-08 | `After this is complete` | 同号 `src`；辅助提取误作标题 |
| P0765-09 | Listing 9-101, lines 401–406 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 766

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0766-01 | Listing 9-101, lines 407–434 | 同号 `src`；代码原文，文字层折行 |
| P0766-02 | `Listing 9-101` | 同号 `src` |
| P0766-03 | `In this pass we retrieve` | 同号 `src` |
| P0766-04 | `Note that we may encounter` | 同号 `src` |
| P0766-05 | `We skip non-folio` | 同号 `src` |

## PDF 物理页 767

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0767-01 | `Next we examine truncate_inode_folio()` | 同号 `src`；辅助提取误作标题 |
| P0767-02 | Listing 9-102, lines 190–198 | 同号 `src`；代码原文 |
| P0767-03 | `Listing 9-102` | 同号 `src` |
| P0767-04 | `This assumes the passed folio` | 同号 `src` |
| P0767-05 | `We then perform` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0767-06 | Listing 9-103, lines 163–188 | 同号 `src`；代码原文 |

## PDF 物理页 768

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0768-01 | `Listing 9-103` | 同号 `src` |
| P0768-02 | `We perform unmapping` | 同号 `src` |
| P0768-03 | `If the folio has private state` | 同号 `src` |
| P0768-04 | `Finally we have some edge case` | 同号 `src` |
| P0768-05 | `Finally we examine truncate_inode_partial_folio()` | 同号 `src`；辅助提取误作标题 |
| P0768-06 | Listing 9-104, lines 200–231 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 769

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0769-01 | Listing 9-104, lines 232–249 | 同号 `src`；代码原文 |
| P0769-02 | `Listing 9-104` | 同号 `src` |
| P0769-03 | `This function handles` | 同号 `src` |
| P0769-04 | `We start by determining` | 同号 `src` |
| P0769-05 | `Finally, there is logic` | 同号 `src` |
| P0769-06 | `9.9.3 Unmapping Folios` | 同号 `src` |
| P0769-07 | `An important part` | 同号 `src` |
| P0769-08 | `We handle this` | 同号 `src` |
| P0769-09 | `If we want to unmap` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0769-10 | Listing 9-105, lines 3575–3583 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 770

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0770-01 | Listing 9-105, lines 3584–3607 | 同号 `src`；代码原文 |
| P0770-02 | `Listing 9-105` | 同号 `src` |
| P0770-03 | `After performing` | 同号 `src` |
| P0770-04 | `This is parameterised by even_cow` | 同号 `src`；辅助提取误作标题；原文 even_cow 与参数 even_cows 不同，照录待复核 |
| P0770-05 | `If we wish to unmap` | 同号 `src` |
| P0770-06 | Listing 9-106, lines 3510–3523 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 771

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0771-01 | Listing 9-106, lines 3524–3542 | 同号 `src`；代码原文 |
| P0771-02 | `Listing 9-106` | 同号 `src` |
| P0771-03 | `We prepare ourselves` | 同号 `src` |
| P0771-04 | `While we examine` | 同号 `src` |
| P0771-05 | `if the page cache object's red/black tree` | 同号 `src` |
| P0771-06 | `See the reverse mapping chapter` | 同号 `src` |
| P0771-07 | Listing 9-107, lines 3544–3558 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 772

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0772-01 | Listing 9-107, lines 3559–3572 | 同号 `src`；代码原文 |
| P0772-02 | `Listing 9-107` | 同号 `src` |
| P0772-03 | `This defers the operation` | 同号 `src` |
| P0772-04 | `We examine unmap_mapping_range_tree()` | 同号 `src`；辅助提取误作代码 |
| P0772-05 | Listing 9-108, lines 3489–3508 | 同号 `src`；代码原文 |
| P0772-06 | `Listing 9-108` | 同号 `src` |
| P0772-07 | `This iterates through each` | 同号 `src`；原书 Section 后缺节号，译作 ?? 待复核 |

## PDF 物理页 773

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0773-01 | Listing 9-109, lines 3482–3487 | 同号 `src`；代码原文 |
| P0773-02 | `Listing 9-109` | 同号 `src` |
| P0773-03 | `This simply wraps` | 同号 `src`；辅助提取误作标题 |
| P0773-04 | Listing 9-110, lines 1761–1785 | 同号 `src`；代码原文 |
| P0773-05 | `Listing 9-110` | 同号 `src` |
| P0773-06 | `This invokes unmap_single_vma()` | 同号 `src` |
| P0773-07 | `At this point` | 同号 `src` |

## PDF 物理页 774

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0774-01 | `9.9.4 Dropping Caches` | 同号 `src` |
| P0774-02 | `The vm.drop_caches tunable` | 同号 `src` |
| P0774-03 | `A typical use` | 同号 `src` |
| P0774-04 | Listing 9-111 commands | 同号 `src`；命令原文 |
| P0774-05 | `Listing 9-111` | 同号 `src` |
| P0774-06 | `This is not something` | 同号 `src` |
| P0774-07 | `Let’s have a look` | 同号 `src` |
| P0774-08 | Listing 9-112, lines 50–77 | 同号 `src`；代码原文 |

## PDF 物理页 775

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0775-01 | `Listing 9-112` | 同号 `src` |
| P0775-02 | `The proc_dointvec_minmax()` | 同号 `src` |
| P0775-03 | `If the user passes` | 同号 `src` |
| P0775-04 | `The function iterate_supers()` | 同号 `src`；辅助提取误作标题 |
| P0775-05 | Listing 9-113, lines 702–734 | 同号 `src`；代码原文 |
| P0775-06 | `Listing 9-113` | 同号 `src` |

## PDF 物理页 776

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0776-01 | `The super_blocks list` | 同号 `src` |
| P0776-02 | `The struct super_block->s_instances` | 同号 `src` |
| P0776-03 | `We increment the super block's reference count` | 同号 `src` |
| P0776-04 | `We also drop the s_umount semaphore` | 同号 `src`；原文说释放以防卸载，与代码 down_read 取得锁相反，照录待复核 |
| P0776-05 | `We only reference a super block` | 同号 `src` |
| P0776-06 | `After the operation is done` | 同号 `src` |
| P0776-07 | `The function we iterate over` | 同号 `src` |
| P0776-08 | Listing 9-114, lines 18–46 | 同号 `src`；代码原文，下页续 |
| P0776-09 | extraction snapshot | 同号 `src`；保留原页图片引用 |

## PDF 物理页 777

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0777-01 | Listing 9-114, lines 47–48 | 同号 `src`；代码原文 |
| P0777-02 | `Listing 9-114` | 同号 `src` |
| P0777-03 | `The struct super_block->s_inode_list_lock` | 同号 `src` |
| P0777-04 | `If the inode is in an unusual state` | 同号 `src` |
| P0777-05 | `Its i_state has the I_FREEING` | 同号 `src` |
| P0777-06 | `Its i_state has the I_WILL_FREE` | 同号 `src` |
| P0777-07 | `Its i_state has the I_NEW` | 同号 `src` |
| P0777-08 | `The struct address_space page cache object` | 同号 `src` |
| P0777-09 | `Special care is taken` | 同号 `src`；原书 `soft lookup` 疑为 `soft lockup`，按提交说明译出待复核 |
| P0777-10 | `If the inode passes` | 同号 `src` |
| P0777-11 | `The actual freeing` | 同号 `src` |
| P0777-12 | `NOTE A lock (ordering) inversion` | 同号 `src`；注意框 |
| P0777-13 | `We examine the invalidate_mapping_pages()` | 同号 `src` |
| P0777-14 | Listing 9-115, lines 550–554 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 778

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0778-01 | Listing 9-115, lines 555–568 | 同号 `src`；代码原文 |
| P0778-02 | `Listing 9-115` | 同号 `src` |
| P0778-03 | `This defers the operation` | 同号 `src`；辅助提取误作标题 |
| P0778-04 | Listing 9-116, lines 491–517 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 779

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0779-01 | Listing 9-116, lines 518–548 | 同号 `src`；代码原文 |
| P0779-02 | `Listing 9-116` | 同号 `src` |
| P0779-03 | `This function retrieves folios` | 同号 `src` |
| P0779-04 | `We will also examine` | 同号 `src` |
| P0779-05 | `We process each` | 同号 `src`；辅助提取误作标题 |
| P0779-06a | `Handle exceptional entries` | 同号 `src`；跨页列表项前半 |

## PDF 物理页 780

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0779-06b | `determined by xa_is_value()` | 同号 `src`；跨页列表项后半 |
| P0780-01 | `Attempt to remove` | 同号 `src` |
| P0780-02 | `Finally, after we have processed` | 同号 `src` |
| P0780-03 | `NOTE It may seem confusing` | 同号 `src`；注意框 |
| P0780-04 | `9.9.5 Folio Eviction` | 同号 `src` |
| P0780-05 | `When dropping caches` | 同号 `src` |
| P0780-06 | Listing 9-117, lines 270–283 | 同号 `src`；代码原文 |
| P0780-07 | `Listing 9-117` | 同号 `src` |
| P0780-08 | `This function assumes` | 同号 `src` |

## PDF 物理页 781

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0781-01 | `We also check see` | 同号 `src` |
| P0781-02 | `If the folio has private data` | 同号 `src` |
| P0781-03 | `This invokes the struct address_space` | 同号 `src` |
| P0781-04 | `Finally, the folio is removed` | 同号 `src`；原书 Listing ?? 占位照录 |
| P0781-05 | `9.10 Buffers and Block I/O` | 同号 `src` |
| P0781-06 | `While the Page Cache abstracts` | 同号 `src` |
| P0781-07 | `The smallest size` | 同号 `src` |
| P0781-08 | `A block device can be envisioned` | 同号 `src` |
| P0781-09 | `We thus must be able` | 同号 `src` |
| P0781-10 | `The fundamental data structure` | 同号 `src` |
| P0781-11 | `However in the modern kernel` | 同号 `src` |
| P0781-12 | `9.10.1 An Introduction` | 同号 `src` |
| P0781-13 | `The struct buffer_head data structure` | 同号 `src` |
| P0781-14 | `This data structure is a rather` | 同号 `src` |
| P0781-15a | `The primary modern purpose` | 同号 `src`；跨页段落前半 |

## PDF 物理页 782

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0781-15b | `ality implemented` | 同号 `src`；跨页段落后半 |
| P0782-01 | `We examine struct buffer_head` | 同号 `src`；辅助提取误作标题 |
| P0782-02 | Listing 9-118, lines 52–80 | 同号 `src`；代码原文 |
| P0782-03 | `Listing 9-118` | 同号 `src` |
| P0782-04 | `The key field b_state` | 同号 `src` |
| P0782-05 | Listing 9-119, lines 21–29 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 783

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0783-01 | Listing 9-119, lines 30–43 | 同号 `src`；代码原文 |
| P0783-02 | `Listing 9-119` | 同号 `src` |
| P0783-03 | `Considering each field` | 同号 `src` |
| P0783-04 | `b_state` | 同号 `src` |
| P0783-05 | `b_this_page` | 同号 `src` |
| P0783-06 | `b_page` | 同号 `src` |
| P0783-07 | `b_blocknr` | 同号 `src` |
| P0783-08 | `b_size` | 同号 `src` |
| P0783-09 | `b_data` | 同号 `src` |
| P0783-10 | `b_bdev` | 同号 `src`；辅助提取将折行正文误作代码 |
| P0783-11 | `b_end_io` | 同号 `src` |
| P0783-12 | `b_private` | 同号 `src` |
| P0783-13 | `b_assoc_buffers` | 同号 `src` |
| P0783-14 | `b_assoc_map` | 同号 `src` |

## PDF 物理页 784

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0784-01 | `b_count` | 同号 `src` |
| P0784-02 | `b_uptodate_lock` | 同号 `src`；原书 PG_updtodate 疑为拼写错误，照录待复核 |
| P0784-03 | `Buffer heads are allocated` | 同号 `src` |
| P0784-04 | `Not every page cache folio` | 同号 `src` |
| P0784-05 | `This is because data read` | 同号 `src` |
| P0784-06 | `Writes are different` | 同号 `src` |
| P0784-07 | `9.10.2 blockdev` | 同号 `src` |
| P0784-08 | `We’ve discussed the relationship` | 同号 `src` |
| P0784-09 | `In both cases` | 同号 `src` |
| P0784-10 | `Each block device` | 同号 `src` |
| P0784-11 | `The actual allocation` | 同号 `src` |

## PDF 物理页 785

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0785-01 | `Unlike a typical file system` | 同号 `src` |
| P0785-02 | `NOTE A device number` | 同号 `src`；注意框 |
| P0785-03 | Listing 9-120, lines 507–513 | 同号 `src`；代码原文 |
| P0785-04 | `Listing 9-120` | 同号 `src` |
| P0785-05 | `When the inode for a block device file` | 同号 `src` |
| P0785-06 | `This is important` | 同号 `src` |
| P0785-07 | `In order for the device` | 同号 `src` |
| P0785-08 | Listing 9-121, lines 465–493 | 同号 `src`；代码原文 |
| P0785-09 | `Listing 9-121` | 同号 `src` |
| P0785-10 | `This invokes blkdev_get_by_dev()` | 同号 `src` |

## PDF 物理页 786

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0786-01 | `We assign the block device's` | 同号 `src`；辅助提取误作代码 |
| P0786-02 | `This is important` | 同号 `src` |
| P0786-03 | `9.10.2.1 blockdev Buffers` | 同号 `src`；小节标题与同段正文 |
| P0786-04 | `This is critical` | 同号 `src` |
| P0786-05 | `NOTE Rather irritatingly` | 同号 `src`；注意框 |
| P0786-06 | `The page cache entries containing` | 同号 `src` |
| P0786-07 | `Therefore it is ill-advised` | 同号 `src` |
| P0786-08 | `NOTE However, from a user's perspective` | 同号 `src`；注意框 |
| P0786-09 | `However, the most useful aspect` | 同号 `src` |
| P0786-10 | `The page cache entries containing this raw` | 同号 `src` |
| P0786-11 | Listing 9-122, lines 515–520 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 787

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0787-01 | Listing 9-122, lines 521–526 | 同号 `src`；代码原文 |
| P0787-02 | `Listing 9-122` | 同号 `src` |
| P0787-03 | `You can observe` | 同号 `src` |
| P0787-04 | `9.10.3 Accessing Blocks` | 同号 `src` |
| P0787-05 | `There are a number of functions` | 同号 `src` |
| P0787-06 | Figure 9-14 call paths | 同号 `src`；依据 PDF 原页图像核对箭头和标签，保留快照 |
| P0787-07 | `Figure 9-14` | 同号 `src` |
| P0787-08 | `NOTE As with much` | 同号 `src`；注意框 |
| P0787-09a | `Broadly speaking` | 同号 `src`；跨页段落前半 |

## PDF 物理页 788

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0787-09b | `expect the buffer` | 同号 `src`；跨页段落后半，原书 `slow patch` 疑为 `slow path`，按语境译出待复核 |
| P0788-01 | `The variants of the initial functions` | 同号 `src` |
| P0788-02 | Listing 9-123, lines 336–340 | 同号 `src`；代码原文 |
| P0788-03 | `Listing 9-123` | 同号 `src` |
| P0788-04 | `This function defers` | 同号 `src` |
| P0788-05 | Listing 9-124, lines 342–346 | 同号 `src`；代码原文 |
| P0788-06 | `Listing 9-124` | 同号 `src` |
| P0788-07 | `sb_bread_unmovable() does` | 同号 `src` |
| P0788-08 | Listing 9-125, lines 360–364 | 同号 `src`；代码原文 |
| P0788-09 | `Listing 9-125` | 同号 `src` |

## PDF 物理页 789

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0789-01 | `This function defers its heavy lifting` | 同号 `src` |
| P0789-02 | Listing 9-126, lines 367–371 | 同号 `src`；代码原文 |
| P0789-03 | `Listing 9-126` | 同号 `src` |
| P0789-04 | `sb_getblk_gfp() does` | 同号 `src`；辅助提取误作标题 |
| P0789-05 | `Ultimately each of` | 同号 `src`；辅助提取误作标题 |
| P0789-06 | Listing 9-127, lines 1362–1383 | 同号 `src`；代码原文 |
| P0789-07 | `Listing 9-127` | 同号 `src` |
| P0789-08 | `This retrieves the struct buffer_head` | 同号 `src` |
| P0789-09 | Listing 9-128, lines 1168–1171 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 790

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0790-01 | Listing 9-128, lines 1172–1184 | 同号 `src`；代码原文 |
| P0790-02 | `Listing 9-128` | 同号 `src` |
| P0790-03 | `Reading a block using` | 同号 `src` |
| P0790-04 | `The function end_buffer_read_sync()` | 同号 `src` |
| P0790-05 | Listing 9-129, lines 153–161 | 同号 `src`；代码原文 |
| P0790-06 | `Listing 9-129` | 同号 `src` |
| P0790-07 | `This function defers` | 同号 `src` |
| P0790-08 | Listing 9-130, lines 134–144 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 791

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0791-01 | Listing 9-130, lines 145–151 | 同号 `src`；代码原文 |
| P0791-02 | `Listing 9-130` | 同号 `src` |
| P0791-03 | `This simply marks` | 同号 `src` |
| P0791-04 | `Returning to __bread_slow()` | 同号 `src` |
| P0791-05 | `Finally, __bread_slow()` | 同号 `src` |
| P0791-06 | `Regardless of the function invoked` | 同号 `src`；辅助提取误作标题 |
| P0791-07 | Listing 9-131, lines 1317–1335 | 同号 `src`；代码原文 |
| P0791-08 | `Listing 9-131` | 同号 `src` |
| P0791-09 | `At this point` | 同号 `src` |

## PDF 物理页 792

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0792-01 | `9.10.4 Block Writes` | 同号 `src` |
| P0792-02 | `We will not dwell too long` | 同号 `src` |
| P0792-03 | Listing 9-132, lines 2061–2098 | 同号 `src`；代码原文 |
| P0792-04 | `Listing 9-132` | 同号 `src` |

## PDF 物理页 793

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0793-01 | `This is invoked when writeback is complete` | 同号 `src`；与代码位置疑有出入，照录待复核 |
| P0793-02 | `This is a flag relevant` | 同号 `src` |
| P0793-03 | `The read equivalent of this` | 同号 `src` |
| P0793-04 | Listing 9-133, lines 1044–1079 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 794

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0794-01 | Listing 9-133, lines 1080–1111 | 同号 `src`；代码原文 |
| P0794-02 | `Listing 9-133` | 同号 `src` |
| P0794-03 | `This starts by very cautiously` | 同号 `src` |
| P0794-04 | `See the discussion around dirty tracking` | 同号 `src`；原书两次引用同一节号 10.12，照录待复核 |
| P0794-05 | `9.10.5 Block I/O (BIO) Operations` | 同号 `src` |
| P0794-06 | `Again, we are straying` | 同号 `src` |
| P0794-07 | `The fundamental operator` | 同号 `src` |
| P0794-08 | `These operations are typically submitted` | 同号 `src` |

## PDF 物理页 795

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0795-01 | `Let’s additionally examine` | 同号 `src`；原书清单 ?? 占位符照录待复核 |
| P0795-02 | Listing 9-134, lines 452–465 | 同号 `src`；代码原文 |
| P0795-03 | `Listing 9-134` | 同号 `src` |
| P0795-04 | `Here we initialise` | 同号 `src` |
| P0795-05 | `9.10.6 Buffer Head I/O Operations` | 同号 `src` |
| P0795-06 | `The legacy wrapper function` | 同号 `src`；辅助提取误作标题 |
| P0795-07 | Listing 9-135, lines 2723–2726 | 同号 `src`；代码原文 |
| P0795-08 | `Listing 9-135` | 同号 `src` |
| P0795-09 | `This function defers` | 同号 `src` |
| P0795-10 | Listing 9-136, lines 2676–2683 | 同号 `src`；代码原文，下页续；原书 `tatic` 照录 |

## PDF 物理页 796

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0796-01 | Listing 9-136, lines 2684–2720 | 同号 `src`；续上页代码，文字层折行照录 |
| P0796-02 | `Listing 9-136` | 同号 `src` |
| P0796-03 | `Again, we do not dwell` | 同号 `src` |
| P0796-04 | `9.11 Folio Locking and Waiting` | 同号 `src` |
| P0796-05a | `When performing certain operations` | 同号 `src`；跨页句上半 |

## PDF 物理页 797

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0797-01b | `mutual exclusion lock` | 同号 `src`；跨页句下半 |
| P0797-02 | Listing 9-137, lines 913–940 | 同号 `src`；代码原文 |
| P0797-03 | `Listing 9-137` | 同号 `src` |
| P0797-04 | `Note that the legacy lock_page()` | 同号 `src` |
| P0797-05 | `As the comment suggests` | 同号 `src` |
| P0797-06 | `The lock is held` | 同号 `src` |
| P0797-07 | `The page cache separates` | 同号 `src`；原书括号未闭合，按语义译出 |

## PDF 物理页 798

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0798-01 | `A folio can sit` | 同号 `src` |
| P0798-02 | `It also means that the act` | 同号 `src` |
| P0798-03 | `This also means that code which begins` | 同号 `src`；原书 `Section ??` 照录 |
| P0798-04 | `This also explains why` | 同号 `src` |
| P0798-05 | `We examine folio_trylock()` | 同号 `src` |
| P0798-06 | Listing 9-138, lines 888–903 | 同号 `src`；代码原文，文字层折行照录 |
| P0798-07 | `Listing 9-138` | 同号 `src` |
| P0798-08 | `Which simply performs` | 同号 `src` |
| P0798-09 | `Since a folio lock implies` | 同号 `src` |
| P0798-10 | Listing 9-139, lines 963–964 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 799

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0799-01 | Listing 9-139, lines 965–979 | 同号 `src`；续上页代码 |
| P0799-02 | `Listing 9-139` | 同号 `src` |
| P0799-03 | `This differs from the unconditional` | 同号 `src`；原书 `Listing ??` 照录 |
| P0799-04 | `Note that this is wrapped` | 同号 `src` |
| P0799-05 | Listing 9-140, lines 1658–1666 | 同号 `src`；代码原文，文字层折行照录 |
| P0799-06 | `Listing 9-140` | 同号 `src` |
| P0799-07 | `This function defers` | 同号 `src` |
| P0799-08 | `It also specifies EXCLUSIVE` | 同号 `src` |
| P0799-09 | Listing 9-141, lines 1181–1185 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 800

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0800-01 | Listing 9-141, lines 1186–1194 | 同号 `src`；续上页代码 |
| P0800-02 | `Listing 9-141` | 同号 `src` |
| P0800-03 | `We examine __folio_lock_killable()` | 同号 `src`；原书 `Listing ??` 照录 |
| P0800-04 | Listing 9-142, lines 1669–1673 | 同号 `src`；代码原文 |
| P0800-05 | `Listing 9-142` | 同号 `src` |
| P0800-06 | `Here the TASK_KILLABLE flag` | 同号 `src` |
| P0800-07 | `The fact that we are implementing` | 同号 `src` |
| P0800-08 | Listing 9-143, lines 1517–1534 | 同号 `src`；代码原文，文字层折行照录 |
| P0800-09 | `Listing 9-143` | 同号 `src` |
| P0800-10 | `This invokes folio_wake_bit()` | 同号 `src` |

## PDF 物理页 801

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0801-01 | Listing 9-144, lines 1127–1171 | 同号 `src`；代码原文，下页续；文字层折行照录 |

## PDF 物理页 802

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0802-01 | Listing 9-144, line 1172 | 同号 `src`；续上页代码 |
| P0802-02 | `Listing 9-144` | 同号 `src` |
| P0802-03 | `We won’t get into the gritty details` | 同号 `src` |
| P0802-04 | `We also note here` | 同号 `src` |
| P0802-05 | Listing 9-145, lines 1174–1179 | 同号 `src`；代码原文 |
| P0802-06 | `Listing 9-145` | 同号 `src` |
| P0802-07 | `This is utilised by folio_end_writeback()` | 同号 `src` |
| P0802-08 | `As should be clear by now` | 同号 `src` |
| P0802-09 | `We examine this in Listing 9-146` | 同号 `src` |
| P0802-10 | Listing 9-146, lines 3019–3037 | 同号 `src`；代码原文；源提取把下页图注置于围栏内 |

## PDF 物理页 803

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0803-01 | `Listing 9-146` | 同号 `src`；辅助提取误置代码围栏 |
| P0803-02 | `This simply loops` | 同号 `src`；原书括号未闭合及 `Listing ??` 照录待复核 |
| P0803-03 | Listing 9-147, lines 1445–1448 | 同号 `src`；代码原文 |
| P0803-04 | `Listing 9-147` | 同号 `src` |
| P0803-05 | `The folio_put_wait_locked() function` | 同号 `src` |
| P0803-06 | Listing 9-148, lines 1457–1473 | 同号 `src`；代码原文 |
| P0803-07 | `Listing 9-148` | 同号 `src` |
| P0803-08 | `This, as with other wait functionality` | 同号 `src`；原书 `Listing ??` 照录 |
| P0803-09 | `Sometimes we want to wait` | 同号 `src` |
| P0803-10 | Listing 9-149, lines 1015–1018 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 804

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0804-01 | Listing 9-149, lines 1019–1026 | 同号 `src`；续上页代码 |
| P0804-02 | `Listing 9-149` | 同号 `src` |
| P0804-03 | `Equally folio_wait_locked_killable()` | 同号 `src` |
| P0804-04 | `Finally, let’s examine` | 同号 `src` |
| P0804-05 | Listing 9-150, lines 1216–1261 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 805

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0805-01 | Listing 9-150, lines 1262–1279 | 同号 `src`；续上页代码 |
| P0805-02 | `Listing 9-150` | 同号 `src` |
| P0805-03 | `We won’t examine this function` | 同号 `src` |
| P0805-04 | `The function which is invoked` | 同号 `src`；原书将 wait queue 误作 write queue，按上下文谨慎译出 |
| P0805-05 | Listing 9-151, lines 1042–1059 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 806

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0806-01 | Listing 9-151, lines 1060–1125 | 同号 `src`；续上页代码，文字层折行照录 |
| P0806-02 | `Listing 9-151` | 同号 `src` |
| P0806-03 | `Returning to Listing 9-150` | 同号 `src` |
| P0806-04 | `This is used to limit` | 同号 `src` |
| P0806-05 | `Before we enter into the wait loop` | 同号 `src` |
| P0806-06 | `Next, if the DROP mode` | 同号 `src` |
| P0806-07 | `We examine the core waiting loop` | 同号 `src` |
| P0806-08 | Listing 9-152, lines 1281–1288 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 807

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0807-01 | Listing 9-152, lines 1289–1321 | 同号 `src`；续上页代码 |
| P0807-02 | `Listing 9-152` | 同号 `src` |
| P0807-03 | `We start by setting` | 同号 `src` |
| P0807-04 | `We then loop` | 同号 `src`；原书 work queue 按等待队列上下文译出，待复核 |
| P0807-05 | `At this stage` | 同号 `src` |
| P0807-06 | `Otherwise we check` | 同号 `src` |
| P0807-07 | `Finally, if we have the lock` | 同号 `src` |

## PDF 物理页 808

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0808-01 | Listing 9-153, lines 1216–1354 | 同号 `src`；代码原文；原书行号 1216–1222 与上文主循环行号顺序不一致，照录 |
| P0808-02 | `Listing 9-153` | 同号 `src` |
| P0808-03 | `We wrap up the wait queue operation` | 同号 `src` |
| P0808-04 | `At this point the waiting is complete` | 同号 `src` |

## PDF 物理页 809

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0809-00 | 仅运行页眉，无正文 | 同号 `src`；PDF 原页核对 |
