<!-- page: 1128 -->

<!-- src: P1128-01..P1128-02; chapter number and title combined from PDF -->
# 第 12 章 交换内存

<!-- src: P1128-03 -->
超量提交与按需分页意味着，Linux 允许进程映射的内存多于系统实际安装的 RAM。因此，当大量内存被使用时，内核必须回收内存，才能满足将来的内存请求。交换空间提供了一种回收匿名内存的手段：将匿名内存写出到磁盘。本章将探讨这是如何实现的。

<!-- src: P1128-04 -->
需要从页缓存中回收内存时，内核只须从中丢弃干净页，就能迅速释放内存，代价是下次访问该页会发生一次主要缺页异常。

<!-- src: P1128-05 -->
然而，匿名内存不能像这样直接丢弃。它必须先“换出”到磁盘，以便将来被访问时再“换入”。

<!-- src: P1128-06 -->
这带来一个复杂问题：换出操作需要一定时间才能完成，而在此期间，相关内存随时可能被重新换入。

<!-- src: P1128-07a -->
因此，内核必须提供特殊手段：对于映射了这部分内存的某些进程，将内存标记为已经换出（借助“交换

<!-- page: 1129 -->

<!-- src: P1129-01b -->
条目”）；同时将这部分内存标示为即将离开内存（占据“交换缓存”）。上述两者都将在本章详细讨论。

<!-- src: P1129-02 -->
交换空间常被误解为给系统增加内存容量或充当内存储备的手段，但两者都不是它的作用。它的全部目的，是使匿名内存能够被回收，进而提供一种在匿名内存与页缓存之间平衡内存压力的手段。

<!-- src: P1129-03 -->
这一点很重要：在严重内存压力下，仅回收页缓存页簇或仅回收匿名内存，都很可能造成“抖动”；能够回收匿名内存有助于缓解这个问题。

<!-- src: P1129-04 -->
**注意：**“抖动”是指这样一种病态状态：严重的内存压力使系统持续不断地从磁盘读入数据以处理缺页异常（包括换入的数据，以及从磁盘读入页缓存的数据），又将这些数据写回磁盘（通过换出，或把脏文件数据回写到磁盘）。系统因而变得缓慢、不稳定；如果这种情况得不到解决，最终将无法使用。

<!-- src: P1129-05 -->
因此，交换空间与内存回收（见第 11 章）及缺页处理（见第 6 章）都有不可分割的联系。我们将考察内存压力下回收如何触发换出，以及访问已换出内存时缺页异常如何触发换入。

<!-- src: P1129-06 -->
## 12.1 交换缓存

<!-- src: P1129-07 -->
页缓存在磁盘上的数据与使用这些数据的进程之间起桥梁作用：它抽象了从文件读取数据（见第 `??` 章），以及必要时将数据回写文件（见第 10 章）的操作。

<!-- src: P1129-08 -->
这简化了存储访问，也为解决进程读写文件期间该文件可能被回收所带来的竞争条件提供了手段。

<!-- src: P1129-09 -->
交换缓存对匿名内存起类似作用。不过，与页缓存中的文件页不同，匿名内存只有在第一次被换出时才会进入交换缓存。

<!-- src: P1129-10 -->
因此，“交换缓存”是一个页簇存放处：回收机制认为这些页簇应被换出，但它们可能尚未换出，也可能已经换出，或者刚刚被重新换入。交换缓存负责解决这些状态之间的竞争条件。

<!-- src: P1129-11 -->
依照本书惯常做法，我们将“自底向上”地考察交换缓存的工作方式：先研究实现它的数据结构和算法，再借此理解它如何与交换机制的其余部分结合。

<!-- src: P1129-12 -->
交换缓存由 `swapper_spaces` 数组定义。该数组含有 `MAX_SWAPFILES` 个指针，每个指针都指向一个包含 `nr_swapper_spaces` 个 `struct address_space` 对象的数组，如清单 `??` 所示。

<!-- src: P1129-13a -->
```c
40  struct address_space *swapper_spaces[MAX_SWAPFILES] __read_mostly;
```

<!-- page: 1130 -->

<!-- src: P1130-01b -->
```c
41  static unsigned int nr_swapper_spaces[MAX_SWAPFILES] __read_mostly;
```

<!-- src: P1130-02 -->
清单 12-1：`mm/swap_state.c`：`swapper_spaces` 和 `nr_swapper_spaces`

<!-- src: P1130-03 -->
实际上，`swapper_spaces` 是一个二维数组：第一维固定，第二维动态分配，长度等于 `nr_swapper_spaces[i]`（对于第 `i` 个交换文件）。

<!-- src: P1130-04 -->
`swapper_spaces` 中的每个动态数组都表示某个特定交换文件或交换分区的可用空间（在交换机制的实现中，我们把所有交换后备来源都称为交换文件）。

<!-- src: P1130-05 -->
每个 `struct address_space` 对象都用作一个“伪”页缓存对象，最多描述 `SWAP_ADDRESS_SPACE_PAGES` 个页，即 16,384 页；假设页大小为 4 KiB，相当于 64 MiB 数据。因此，若知道某页在交换文件中的偏移量，只需将其右移 `SWAP_ADDRESS_SPACE_SHIFT` 位，就能确定它所属的 `struct address_space` 在数组中的索引。

<!-- src: P1130-06 -->
如果知道交换文件的索引（令人困惑的是，它被称为“类型”）以及要从该文件的交换缓存中检索的页的偏移量，就能在 `swapper_spaces` 中定位该页。

<!-- src: P1130-07 -->
这两项信息的组合称为“交换条目”，由类型别名 `swp_entry_t` 表示。它只是封装了一个 `unsigned long` 值，如清单 12-2 所示。该值与体系结构无关。

<!-- src: P1130-08 -->
```c
814 /*
815  * A swap entry has to fit into a "unsigned long", as the entry is hidden
816  * in the "index" field of the swapper address space.
817  */
818 typedef struct {
819          unsigned long val;
820 } swp_entry_t;
```

<!-- src: P1130-09 -->
清单 12-2：`include/linux/mm_types.h`：`swp_entry_t`

<!-- src: P1130-10 -->
交换条目通过 `swp_entry()` 编码，如清单 12-3 所示。

<!-- src: P1130-11 -->
```c
38  /*
39   * Store a type+offset into a swp_entry_t in an arch-independent format
40   */
41  static inline swp_entry_t swp_entry(unsigned long type, pgoff_t offset)
42  {
43          swp_entry_t ret;
44
45          ret.val = (type << SWP_TYPE_SHIFT) | (offset & SWP_OFFSET_MASK);
46          return ret;
47  }
```

<!-- src: P1130-12 -->
清单 12-3：`include/linux/swapops.h`：`swp_entry()`

<!-- src: P1130-13a -->
这里的“类型”虽然命名古怪，指的就是交换文件索引。类型值通过 `SWP_TYPE_SHIFT` 左移至高位，

<!-- page: 1131 -->

<!-- src: P1131-01b -->
偏移量则应用 `SWP_OFFSET_MASK` 掩码，将其值限制在 `unsigned long` 类型的 `swp_entry_t` 中，扣除类型值所占高位后剩余位所能表示的范围内。

<!-- src: P1131-02 -->
我们可以通过 `swap_address_space()` 宏访问交换器的 `struct address_space` 对象，如清单 12-4 所示。

<!-- src: P1131-03 -->
```c
30  #define swap_address_space(entry)                           \
31          (&swapper_spaces[swp_type(entry)][swp_offset(entry) \
32                  >> SWAP_ADDRESS_SPACE_SHIFT])
```

<!-- src: P1131-04 -->
清单 12-4：`mm/swap.h`：`swap_address_space()`

<!-- src: P1131-05 -->
如前所述，交换器空间中的每个 `struct address_space` 管理 `SWAP_ADDRESS_SPACE_PAGES` 个页，所以右移 `SWAP_ADDRESS_SPACE_SHIFT` 位可得到动态数组中的正确索引。

<!-- src: P1131-06 -->
交换文件的索引（即其“类型”）由 `swp_type()` 确定，清单 12-5 展示了它。

<!-- src: P1131-07 -->
```c
49  /*
50   * Extract the `type' field from a swp_entry_t.  The swp_entry_t is in
51   * arch-independent format
52   */
53  static inline unsigned swp_type(swp_entry_t entry)
54  {
55          return (entry.val >> SWP_TYPE_SHIFT);
56  }
```

<!-- src: P1131-08 -->
清单 12-5：`include/linux/swapops.h`：`swp_type()`

<!-- src: P1131-09 -->
该函数只是将 `swp_entry_t` 中的值右移，提取类型值。页偏移量则通过 `swp_offset()` 从条目中提取，清单 12-6 展示了它。

<!-- src: P1131-10 -->
```c
58  /*
59   * Extract the `offset' field from a swp_entry_t.  The swp_entry_t is in
60   * arch-independent format
61   */
62  static inline pgoff_t swp_offset(swp_entry_t entry)
63  {
64          return entry.val & SWP_OFFSET_MASK;
65  }
```

<!-- src: P1131-11 -->
清单 12-6：`include/linux/swapops.h`：`swp_offset()`

<!-- src: P1131-12 -->
这两个函数只是将 `swp_entry()`（见清单 12-3）所做的操作反向执行，从交换条目中取得组成它的类型和偏移量字段。

<!-- src: P1131-13 -->
### 12.1.1 交换器初始化

<!-- src: P1131-14 -->
交换文件通过 `swapon()` 系统调用提供给内核；该调用继而调用 `init_swap_address_space()`，清单 12-7 展示了它。

<!-- src: P1131-15a -->
```c
661  int init_swap_address_space(unsigned int type, unsigned long nr_pages)
```

<!-- page: 1132 -->

<!-- src: P1132-01b -->
```c
662  {
663          struct address_space *spaces, *space;
664          unsigned int i, nr;
665
666          nr = DIV_ROUND_UP(nr_pages, SWAP_ADDRESS_SPACE_PAGES);
667          spaces = kvcalloc(nr, sizeof(struct address_space), GFP_KERNEL);
668          if (!spaces)
669                  return -ENOMEM;
670          for (i = 0; i < nr; i++) {
671                  space = spaces + i;
672                  xa_init_flags(&space->i_pages, XA_FLAGS_LOCK_IRQ);
673                  atomic_set(&space->i_mmap_writable, 0);
674                  space->a_ops = &swap_aops;
675                  /* swap cache doesn't use writeback related tags */
676                  mapping_set_no_writeback_tags(space);
677          }
678          nr_swapper_spaces[type] = nr;
679          swapper_spaces[type] = spaces;
680
681          return 0;
682  }
```

<!-- src: P1132-02 -->
清单 12-7：`mm/swap_state.c`：`init_swap_address_space()`

<!-- src: P1132-03 -->
该函数接收交换文件的索引（它的“类型”）及该文件能够容纳的页数，并据此计算描述这些可用页所需的 `struct address_space` 对象数。

<!-- src: P1132-04 -->
我们通过 `kvcalloc()` 分配存储这些对象的空间。这里按页数除以 `SWAP_ADDRESS_SPACE_PAGES` 并向上取整，得到对象数；`kvcalloc()` 使用内核 slab 分配器（相当于内核中的 `malloc()`）进行分配。

<!-- src: P1132-05 -->
随后初始化每个“伪” `struct address_space` 对象，禁用这里并不使用的回写功能；尤其重要的是，将其 `struct address_space_operations` 设为 `swap_aops`，使 `writepage` 回调指向 `swap_writepage()`，我们稍后将在清单 12-27 中考察它。

<!-- src: P1132-06 -->
**注意：**`swapper_spaces` 数组中各条目关联的 `struct address_space`，独立于描述底层交换文件或交换分区的对象；它们完全是一种抽象。

<!-- src: P1132-07 -->
然后，将 `nr_swapper_spaces` 字段设为页数，再把新分配的 `struct address_space` 数组赋给 `swapper_spaces` 中相应的条目。

<!-- page: 1133 -->

<!-- src: P1133-01 -->
### 12.1.2 将页簇分配给交换缓存

<!-- src: P1133-02 -->
页簇被放进交换缓存后，我们需要能查到它所属的交换缓存条目。为此，将页簇中每个子页的 `struct page->private` 字段（页簇与子页的关系详见第 2.2 节）设为一个 `swp_entry_t` 值；借助此值便能查找交换缓存条目。

<!-- src: P1133-03 -->
**注意：**页簇的所有子页都会作为连续页放入同一个 `struct address_space`。因此，该页簇的交换条目从 `struct folio->private` 起连续排列，数量等于页簇跨越的页数。

<!-- src: P1133-04 -->
这一操作由第 12.2 节下文清单 12-22 中的 `add_to_swap_cache()` 完成。该函数只是调用 `set_page_private()` 设置字段。

<!-- src: P1133-05 -->
文件映射也可能使用此字段，但只有匿名内存能够换出，所以这里使用它是安全的。交换缓存中的内存还会设置页簇标志 `PG_swapcache`；看到此标志时，我们就知道应检查 `struct folio->private`，而非 `struct folio->mapping`。

<!-- src: P1133-06 -->
这让我们可以巧妙地复用部分文件处理代码，将其用于交换缓存条目。最重要的场合是内存回收：交换器空间的 `struct address_space` 对象的脏状态决定交换缓存条目是否需要写入磁盘（详见第 12.2 节）。

<!-- src: P1133-07 -->
辅助函数 `folio_mapping()`（见清单 7-41）封装了交换缓存的查找。为方便起见，清单 12-8 在此重列相关部分。

<!-- src: P1133-08 -->
```c
799  struct address_space *folio_mapping(struct folio *folio)
800  {
...
807          if (unlikely(folio_test_swapcache(folio)))
808                  return swap_address_space(folio_swap_entry(folio));
...
815  }
```

<!-- src: P1133-09 -->
清单 12-8：`mm/util.c`：`folio_mapping()` 对交换缓存的处理。

<!-- src: P1133-10 -->
它调用 `swap_address_space()`（见清单 12-4）查找条目；后者又通过 `folio_swap_entry()` 取得 `swp_entry_t` 交换条目。清单 12-9 展示了该函数。

<!-- src: P1133-11 -->
```c
348  static inline swp_entry_t folio_swap_entry(struct folio *folio)
349  {
350          swp_entry_t entry = { .val = page_private(&folio->page) };
351          return entry;
352  }
```

<!-- src: P1133-12 -->
清单 12-9：`include/linux/swap.h`：`folio_swap_entry()`

<!-- page: 1134 -->

<!-- src: P1134-01 -->
它只是通过 `page_private()` 从 `struct folio->private` 中查出交换条目。

<!-- src: P1134-02 -->
### 12.1.3 页表映射

<!-- src: P1134-03 -->
内存被换出时，并不会解除映射；相反，页表映射会被更新为引用交换缓存：在 PTE 层编码一个 `swp_entry_t`（页表层级详见第 3 章）；巨页则使用等效做法。

<!-- src: P1134-04 -->
由于 `swp_entry_t` 的大小是一个 `unsigned long`，而页表项通常也恰好这么长，我们必须牺牲交换条目偏移量部分的一些位，让各体系结构能够相应设置硬件特有的页表位。

<!-- src: P1134-05 -->
我们用 `is_swap_pte()` 识别交换 PTE；清单 12-10 展示了它。

<!-- src: P1134-06 -->
```c
67  /* check whether a pte points to a swap entry */
68  static inline int is_swap_pte(pte_t pte)
69  {
70          return !pte_none(pte) && !pte_present(pte);
71  }
```

<!-- src: P1134-07 -->
清单 12-10：`include/linux/swapops.h`：`is_swap_pte()`

<!-- src: P1134-08 -->
交换 PTE 条目的决定性特征是未设置存在位，但该条目也不是完全清空的（页表及其标志详见第 3.1.2 节）。

<!-- src: P1134-09 -->
我们通过 `pte_present()` 判断存在位是否已设置，通过 `pte_none()` 判断条目是否为空。

<!-- src: P1134-10 -->
`swp_entry_to_pte()` 将与体系结构无关的 `swp_entry_t` 值转换成适合当前体系结构、可插入页表的 PTE 条目。清单 12-11 展示了它。

<!-- src: P1134-11 -->
```c
86  /*
87   * Convert the arch-independent representation of a swp_entry_t into the
88   * arch-dependent pte representation.
89   */
90  static inline pte_t swp_entry_to_pte(swp_entry_t entry)
91  {
92          swp_entry_t arch_entry;
93
94          arch_entry = __swp_entry(swp_type(entry), swp_offset(entry));
95          return __swp_entry_to_pte(arch_entry);
96  }
```

<!-- src: P1134-12 -->
清单 12-11：`include/linux/swapops.h`：`swp_entry_to_pte()`

<!-- src: P1134-13 -->
它分别通过 `swp_type()`（见清单 12-5）和 `swp_offset()`（见清单 12-6）提取交换条目的类型（即交换文件索引）和偏移量。

<!-- page: 1135 -->

<!-- src: P1135-01 -->
随后将两者传给体系结构专用的 `__swp_entry()`，由它生成可放入 PTE 的条目。清单 12-12 展示了此函数。

<!-- src: P1135-02 -->
最后，该函数调用体系结构专用的 `__swp_entry_to_pte()`，把装在 `swp_entry_t` 值中的、已生成的 PTE 值转换为 PTE 专用类型 `pte_t`。在 x86-64 上，这只是直接传递。

<!-- src: P1135-03 -->
```c
229 /*
230  * Shift the offset up "too far" by TYPE bits, then down again
231  * The offset is inverted by a binary not operation to make the high
232  * physical bits set.
233  */
234 #define __swp_entry(type, offset) ((swp_entry_t) { \
235          (~(unsigned long)(offset) << SWP_OFFSET_SHIFT >> SWP_TYPE_BITS) \
236          | ((unsigned long)(type) << (64-SWP_TYPE_BITS)) })
```

<!-- src: P1135-04 -->
清单 12-12：`arch/x86/include/asm/pgtable_64.h`：`__swp_entry()`

<!-- src: P1135-05 -->
x86-64 专用的 `__swp_entry()` 首先将偏移量逐位取反，再把结果左移 `SWP_OFFSET_SHIFT` 位；这样做是为了截断 x86-64 所提供空间之外的更高位。清单 12-13 给出了这个移位值。

<!-- src: P1135-06 -->
**注意：**我们将偏移量取反，是为了缓解 L1TF 侧信道漏洞；本书不讨论该漏洞的细节。其意图是让取反后的值指定一个无效物理地址（即便后来再移回原位也如此），从而阻止推测执行，缓解这一问题。

<!-- src: P1135-07 -->
```c
218 /* We always extract/encode the offset by shifting it all the way up, and then down again */
219 #define SWP_OFFSET_SHIFT        (SWP_OFFSET_FIRST_BIT+SWP_TYPE_BITS)
```

<!-- src: P1135-08 -->
清单 12-13：`arch/x86/include/asm/pgtable_64.h`：`SWP_OFFSET_SHIFT`

<!-- src: P1135-09 -->
`SWP_OFFSET_FIRST_BIT` 等于 `_PAGE_BIT_PROTNONE` 加一，意味着这一位及以下各位在 PTE 中保留，须从可用于偏移量的空间中扣除。这占用 9 位。`SWP_TYPE_BITS` 为 5，所以保留位与类型值总共占 14 位，余下 50 位供偏移量使用。

<!-- src: P1135-10 -->
**注意：**因此，这一操作会把所有低位清零。原先这些位的含义也就失效。交换条目的决定性特征是既“不存在”（通常最低有效位为零），又非空。

<!-- src: P1135-11 -->
回到清单 12-12 中的 `__swp_entry()`：由此可见，交换偏移量不可用的高位先被截断，然后再右移 `SWP_TYPE_BITS` 位，为放在最高有效位的类型（即交换文件索引）腾出空间，最后将类型置于其中。

<!-- src: P1135-12 -->
`swp_entry_to_pte()` 的逆操作是 `pte_to_swp_entry()`，它把交换 PTE 转换成 `swp_entry_t`。我们在清单 12-11 中考察它。

<!-- page: 1136 -->

<!-- src: P1136-01 -->
```c
73  /*
74   * Convert the arch-dependent pte representation of a swp_entry_t into an
75   * arch-independent swp_entry_t.
76   */
77  static inline swp_entry_t pte_to_swp_entry(pte_t pte)
78  {
79          swp_entry_t arch_entry;
80
81          pte = pte_swp_clear_flags(pte);
82          arch_entry = __pte_to_swp_entry(pte);
83          return swp_entry(__swp_type(arch_entry), __swp_offset(arch_entry));
84  }
```

<!-- src: P1136-02 -->
清单 12-14：`include/linux/swapops.h`：`pte_to_swp_entry()`

<!-- src: P1136-03 -->
这里先处理交换 PTE 的一个新问题：通过 `pte_swp_clear_flags()` 清除为该映射设置的任何现有“交换标志”；清单 12-15 展示了它。

<!-- src: P1136-04 -->
我们定义了多个标志，借用 PTE 中为标志保留区域的现有位；在 x86-64 上，就是 `SWP_OFFSET_FIRST_BIT` 位及其以下各位。

<!-- src: P1136-05 -->
如此可保存我们希望留在 PTE 层、即使映射被换出仍须保留的信息。

<!-- src: P1136-06 -->
```c
26  /* Clear all flags but only keep swp_entry_t related information */
27  static inline pte_t pte_swp_clear_flags(pte_t pte)
28  {
29          if (pte_swp_exclusive(pte))
30                  pte = pte_swp_clear_exclusive(pte);
31          if (pte_swp_soft_dirty(pte))
32                  pte = pte_swp_clear_soft_dirty(pte);
33          if (pte_swp_uffd_wp(pte))
34                  pte = pte_swp_clear_uffd_wp(pte);
35          return pte;
36  }
```

<!-- src: P1136-07 -->
清单 12-15：`include/linux/swapops.h`：`pte_swp_clear_flags()`

<!-- src: P1136-08 -->
这表明共有三种可能的标志：“交换独占”标志 `_PAGE_SWP_EXCLUSIVE`，用于判断交换条目是否仅映射到这个 PTE；传播软件定义脏位的软脏标志 `_PAGE_SWP_SOFT_DIRTY`（详见软脏文档）；以及本书不讨论、用于跟踪用户写保护缺页处理的 `userfaultfd` 标志 `_PAGE_SWP_UFFD_WP`。

<!-- src: P1136-09 -->
每次都检查相应标志，若已设置就清除。这里不直接考察执行这些操作的函数，因为它们只是上述标志值的简单封装。

<!-- src: P1136-10a -->
回到 `pte_to_swp_entry()`（见清单 12-14），清除标志后，我们得到一个 `pte_t` 类型的值，其中包含低位

<!-- page: 1137 -->

<!-- src: P1137-01b -->
相关位已清除。接着调用体系结构专用的 `__pte_to_swp_entry()`，将其转换成 `swp_entry_t`（在 x86-64 上只是直接传递）。

<!-- src: P1137-02 -->
最后分别通过 `__swp_type()` 和 `__swp_offset()` 提取体系结构专用的类型（即交换文件索引）和偏移量；这两个函数只是反向执行 `__swp_entry()`（见清单 12-12）所做的操作。

<!-- src: P1137-03 -->
然后将这两个值传给与体系结构无关的 `swp_entry()`（见清单 12-3），由它把两者组合成一个 `swp_entry_t`。

<!-- src: P1137-04 -->
## 12.2 换出

<!-- src: P1137-05 -->
换出是内存回收的一部分（见第 11 章）。其中的关键函数是 `shrink_page_list()`（该函数的详细讨论见清单 11-63 附近）。

<!-- src: P1137-06 -->
图 12-1 展示了换出的执行过程。

<!-- src: P1137-07 -->
![PDF 物理页 1137 的换出概览原图](../images/page-1137-vector-snapshot.png)

<!-- src: P1137-08 -->
图 12-1：换出概览。

<!-- src: P1137-09 -->
**注意：**页簇换出时会移到相应 LRU 链表的头部（回收从尾部开始）。这使实际释放内存的尝试推迟到下次考虑回收该页簇时。不过，刚完成回写且设置了 `PG_reclaim` 标志的页簇（换出时会如此），会由 `folio_end_writeback()` 调用 `folio_rotate_reclaimable()`，立即移到非活跃链表尾部，成为下一个待回收对象。更多细节见介绍回收的第 11 章。

<!-- page: 1138 -->

<!-- src: P1138-01 -->
尽管前面已详细考察 `shrink_page_list()`，为了研究它如何执行换出，这里只看与换出相关的部分，从清单 12-16 开始。

<!-- src: P1138-02 -->
```c
1589 static unsigned int shrink_page_list(struct list_head *page_list,
1590                                       struct pglist_data *pgdat,
1591                                       struct scan_control *sc,
1592                                       struct reclaim_stat *stat,
1593                                       bool ignore_references)
1594 {
...
1608          while (!list_empty(page_list)) {
...
1766                  /*
1767                   * Anonymous process memory has backing store?
1768                   * Try to allocate it some swap space here.
1769                   * Lazyfree folio could be freed directly
1770                   */
1771                  if (folio_test_anon(folio) && folio_test_swapbacked(folio)) {
1772                          if (!folio_test_swapcache(folio)) {
...
1791                                  if (!add_to_swap(folio)) {
...
1793                                          goto activate_locked_split;
...
1803                                  }
1804                          }
...
1804                  }
...
```

<!-- src: P1138-03 -->
清单 12-16：`mm/vmscan.c`：`shrink_page_list()` 将页簇加入交换缓存。

<!-- src: P1138-04 -->
这里判断页簇是否符合换出条件：它必须同时是匿名页簇且有交换空间作为后备；前者由 `folio_test_anon()` 检查，后者通过页簇标志 `PG_swapbacked` 检查。

<!-- src: P1138-05 -->
**注意：**分配匿名内存时，`page_add_new_anon_rmap()` 会设置 `PG_swapbacked`（见第 7 章）；页簇换入时，`do_swap_page()` 和 `__read_swap_cache_async()` 也会设置它。未设置 `PG_swapbacked` 的匿名内存是可惰性释放内存（即用户通过带有 `MADV_FREE` 标志的 `madvise()` 标记、待回收时最终释放的内存；见第 8 章）。因此，`PG_swapbacked` 标志是匿名内存的决定性特征。

<!-- src: P1138-06 -->
如果确实允许换出，就调用 `add_to_swap()` 将页簇加入交换缓存；第 12.2.1 节的清单 12-20 将考察此函数。接着看换出时如何把交换条目插入页表，清单 12-17 展示了相关代码。

<!-- page: 1139 -->

<!-- src: P1139-01 -->
```c
1822                  /*
1823                   * The folio is mapped into the page tables of one or more
1824                   * processes. Try to unmap it here.
1825                   */
1826                  if (folio_mapped(folio)) {
1827                          enum ttu_flags flags = TTU_BATCH_FLUSH;
...
1833                          try_to_unmap(folio, flags);
1834                          if (folio_mapped(folio)) {
...
1839                                  goto activate_locked;
1840                          }
1841                  }
```

<!-- src: P1139-02 -->
清单 12-17：`mm/vmscan.c`：`shrink_page_list()` 设置交换条目。

<!-- src: P1139-03 -->
请注意，只有 `folio_mapped()` 判定页簇已被映射时，才会在这里执行操作。它检查页簇的映射计数（见第 2 章）；该计数跟踪页簇映射到了多少个 PTE，若是巨页则跟踪 PMD 或 PUD（PUD、PMD 和 PTE 页表详见第 3 章）。

<!-- src: P1139-04 -->
这很合理：显然，试图解除当前并未映射的页簇的映射毫无意义。此时页簇已加锁，所以可以确信，在对它完成回收之前，其映射状态不会改变。

<!-- src: P1139-05 -->
最终执行解除映射的函数是 `try_to_unmap()`。对于换出，它改为在相关 PTE 条目中引入交换条目，以告知内核：如果这些映射发生缺页异常，就必须执行换入。

<!-- src: P1139-06 -->
第 12.2.2 节的清单 12-23 将考察 `try_to_unmap()` 中与添加交换条目有关的部分。

<!-- src: P1139-07 -->
如果尝试解除映射后页簇仍被映射，说明解除映射失败。此时我们“激活”页簇：如果它原本不在活跃 LRU 上，就把它放进去，以便下次再检查（页簇会被加入该链表末尾）。活跃／非活跃 LRU 的更多细节见第 11 章。

<!-- src: P1139-08 -->
接下来考虑如何实际将页簇换出到磁盘；清单 12-18 展示了相关代码。

<!-- src: P1139-09a -->
```c
1843                  mapping = folio_mapping(folio);
1844                  if (folio_test_dirty(folio)) {
...
1886                          switch (pageout(folio, mapping, &plug)) {
1887                          case PAGE_KEEP:
1888                                  goto keep_locked;
1889                          case PAGE_ACTIVATE:
1890                                  goto activate_locked;
1891                          case PAGE_SUCCESS:
```

<!-- page: 1140 -->

<!-- src: P1140-01b -->
```c
...
1896                                  if (folio_test_dirty(folio))
1897                                          goto keep;
...
1903                                  if (!folio_trylock(folio))
1904                                          goto keep;
1905                                  if (folio_test_dirty(folio) ||
1906                                      folio_test_writeback(folio))
1907                                          goto keep_locked;
1908                                  mapping = folio_mapping(folio);
1909                                  fallthrough;
1910                          case PAGE_CLEAN:
1911                                  ; /* try to free the folio below */
1912                          }
1913                  }
...
```

<!-- src: P1140-02 -->
清单 12-18：`mm/vmscan.c`：`shrink_page_list()` 将页簇换出到磁盘。

<!-- src: P1140-03 -->
此时页簇应已被标记为脏。原因可能是匿名页簇遭到写入（因此它不是写时复制映射），使 PTE 的脏位被设置，并由 `try_to_unmap()` 所调用的 `try_to_unmap_one()` 设置页簇脏标志（见清单 12-23 和第 12.2.2 节）；也可能是 `add_to_swap()` 将它标脏（见清单 12-20 和第 12.2.1 节）。因此，清单 12-18 中对脏标志的检查会通过，继而调用 `pageout()` 真正写出到磁盘；该函数与交换空间有关的行为见清单 12-26 和第 12.2.3 节。`pageout()` 调用完成后，我们检查其结果：如果已发起将页簇换出到磁盘的异步 I/O，就返回 `PAGE_SUCCESS`，页簇也已解锁。

<!-- src: P1140-04 -->
此时要检查页簇是否不知为何再次变脏（即无法写出）、是否不能立即重新加锁（例如像 RAM 后备文件系统那样发生了同步回写），或者回写是否仍在进行（这很可能发生；回写的工作方式详见第 10 章）。

<!-- src: P1140-05 -->
在这些情况中，我们都会“保留”页簇（也可能激活它），因为还不能立即尝试释放它。这意味着页簇的释放将推迟到后续阶段（回收机制详见第 11 章）。

<!-- src: P1140-06 -->
通常情况下，页簇经 `pageout()` 异步换出到磁盘，随后被放回其 LRU 链表，也就是被“保留”；待下次接受回收时，最终才会释放。

<!-- src: P1140-07 -->
清单 12-19 展示了促成页簇释放的回收逻辑。

<!-- src: P1140-08a -->
```c
1843                  if (folio_test_anon(folio) && !folio_test_swapbacked(folio)) {
```

<!-- page: 1141 -->

<!-- src: P1141-01b -->
```c
...
1973                  } else if (!mapping || !__remove_mapping(mapping, folio, true,
1974                                                                 sc->target_mem_cgroup))
1975                          goto keep_locked;
1976
1977                  folio_unlock(folio);
...
1992                          list_add(&folio->lru, &free_pages);
1993                  continue;
1994
1995 activate_locked_split:
...
2004 activate_locked:
2005                  /* Not a candidate for swapping, so reclaim swap space. */
2006                  if (folio_test_swapcache(folio) &&
...
2008                      folio_test_mlocked(folio)))
2009                          try_to_free_swap(&folio->page);
...
2017 keep_locked:
2018                  folio_unlock(folio);
2019 keep:
2020                  list_add(&folio->lru, &ret_pages);
...
2023          }
...
2040          free_unref_page_list(&free_pages);
2041
2042          list_splice(&ret_pages, page_list);
...
2048 }
```

<!-- src: P1141-02 -->
清单 12-19：`mm/vmscan.c`：`shrink_page_list()` 释放交换页簇。

<!-- src: P1141-03 -->
**注意：**此函数结束后，`page_list` 中留下的页最终都会通过 `move_pages_to_lru()` 放回适当的 LRU。

<!-- src: P1141-04 -->
请注意，这里的 `mapping` 值取自 `folio_mapping()`，不能与 `folio_mapped()` 混淆；后者表示页簇是否被任何用户态进程映射。

<!-- src: P1141-05 -->
所以，对于交换缓存中目前未在回写的条目，`mapping` 始终非 `NULL`。这意味着，一旦执行到 `shrink_page_list()` 的这一位置，就一定会调用 `__remove_mapping()`。

<!-- src: P1141-06 -->
第 12.2.4 节的清单 12-29 将考察 `__remove_mapping()` 中与交换空间相关的部分。该函数先检查页簇是否存在意料之外的引用，再通过降低引用计数“冻结”它，最后将其从交换缓存移除并释放相关资源。

<!-- page: 1142 -->

<!-- src: P1142-01 -->
完成后解锁页簇，将其加入 `free_pages` 链表；该链表最终通过 `free_unref_page_list()` 释放（物理页分配器的释放机制详见第 2.9 节）。`shrink_page_list()` 处理的最后一种交换情况是：交换缓存页簇因被 `mlock` 锁定而不再适合换出（清单中未展示的 cgroup 特有情况也会如此，但本书不讨论）。

<!-- src: P1142-02 -->
此时我们只想释放该页簇关联的交换缓存条目，并通过 `try_to_free_swap()` 完成；清单 12-31 和第 12.2.4 节将考察该函数。

<!-- src: P1142-03 -->
请注意，在所有激活或保留页簇的情况下，都会将它放入 `ret_pages` 链表，最终再将其放回适当的 LRU 链表（LRU 链表的一般介绍见第 11.2 节）。

<!-- src: P1142-04 -->
下面逐一考察换出过程的各个阶段。

<!-- src: P1142-05 -->
### 12.2.1 将页簇加入交换缓存

<!-- src: P1142-06 -->
当我们指定页簇要被换出时，必须先把它们放入交换缓存。如第 12.2 节所述，回收时的 `shrink_page_list()` 会调用 `add_to_swap()` 执行这一操作。清单 12-20 展示了该函数。

<!-- src: P1142-07a -->
```c
164 /**
165  * add_to_swap - allocate swap space for a folio
166  * @folio: folio we want to move to swap
167  *
168  * Allocate swap space for the folio and add the folio to the
169  * swap cache.
170  *
171  * Context: Caller needs to hold the folio lock.
172  * Return: Whether the folio was added to the swap cache.
173  */
174 bool add_to_swap(struct folio *folio)
175 {
176          swp_entry_t entry;
177          int err;
...
182          entry = folio_alloc_swap(folio);
183          if (!entry.val)
184                  return false;
185
186          /*
187           * XArray node allocations from PF_MEMALLOC contexts could
188           * completely exhaust the page allocator. __GFP_NOMEMALLOC
189           * stops emergency reserves from being allocated.
190           *
191           * TODO: this could cause a theoretical memory reclaim
192           * deadlock in the swap out path.
```

<!-- page: 1143 -->

<!-- src: P1143-01b -->
```c
193           */
194          /*
195           * Add it to the swap cache.
196           */
197          err = add_to_swap_cache(&folio->page, entry,
198                          __GFP_HIGH|__GFP_NOMEMALLOC|__GFP_NOWARN, NULL);
199          if (err)
200                  /*
201                   * add_to_swap_cache() doesn't return -EEXIST, so we can safely
202                   * clear SWAP_HAS_CACHE flag.
203                   */
204                  goto fail;
205          /*
206           * Normally the folio will be dirtied in unmap because its
207           * pte should be dirty. A special case is MADV_FREE page. The
208           * page's pte could have dirty bit cleared but the folio's
209           * SwapBacked flag is still set because clearing the dirty bit
210           * and SwapBacked flag has no lock protected. For such folio,
211           * unmap will not set dirty bit for it, so folio reclaim will
212           * not write the folio out. This can cause data corruption when
213           * the folio is swapped in later. Always setting the dirty flag
214           * for the folio solves the problem.
215           */
216          folio_mark_dirty(folio);
217
218          return true;
219
220 fail:
221          put_swap_page(&folio->page, entry);
222          return false;
223 }
```

<!-- src: P1143-02 -->
清单 12-20：`mm/swap_state.c`：`add_to_swap()`

<!-- src: P1143-03 -->
首先使用 `folio_alloc_swap()` 分配一个交换条目；清单 12-21 将考察该函数（省略本书不讨论的巨页和 cgroup 处理）。

<!-- src: P1143-04 -->
它利用一个全局的每 CPU 交换槽缓存，尝试从缓存中分配，而不直接从底层交换介质（文件或分区）实际分配交换条目。

<!-- src: P1143-05 -->
如果分配成功，返回的 `swp_entry_t` 值会编码包含该条目的特定交换文件及其中的偏移量。如果没有足够空间用于分配交换空间，就返回假。

<!-- src: P1143-06 -->
成功分配交换条目后，再通过 `add_to_swap_cache()` 将其加入相应的交换器空间 `struct address_space`。

<!-- src: P1143-07a -->
此时将底层页簇标记为脏页极为关键。我们预期在设置页表交换条目时会完成标脏（见第 12.2.2 节），

<!-- page: 1144 -->

<!-- src: P1144-01b -->
但为确保它始终被标脏，还要调用 `folio_mark_dirty()`。

<!-- src: P1144-02 -->
交换条目创建后若发生错误，就通过 `put_swap_page()` 减少它在交换文件中的引用计数。

<!-- src: P1144-03 -->
请注意，决定如何与交换文件本身交互的交换文件处理逻辑位于 `mm/swapfile.c`，相当复杂，其细节超出了本书范围。这里侧重构成交换机制的较高层抽象。

<!-- src: P1144-04a -->
```c
302 swp_entry_t folio_alloc_swap(struct folio *folio)
303 {
304          swp_entry_t entry;
305          struct swap_slots_cache *cache;
306
307          entry.val = 0;
...
315          /*
316           * Preemption is allowed here, because we may sleep
317           * in refill_swap_slots_cache(). But it is safe, because
318           * accesses to the per-CPU data structure are protected by the
319           * mutex cache->alloc_lock.
320           *
321           * The alloc path here does not touch cache->slots_ret
322           * so cache->free_lock is not taken.
323           */
324          cache = raw_cpu_ptr(&swp_slots);
325
326          if (likely(check_cache_active() && cache->slots)) {
327                  mutex_lock(&cache->alloc_lock);
328                  if (cache->slots) {
329 repeat:
330                          if (cache->nr) {
331                                  entry = cache->slots[cache->cur];
332                                  cache->slots[cache->cur++].val = 0;
333                                  cache->nr--;
334                          } else if (refill_swap_slots_cache(cache)) {
335                                  goto repeat;
336                          }
337                  }
338                  mutex_unlock(&cache->alloc_lock);
339                  if (entry.val)
340                          goto out;
341          }
342
343          get_swap_pages(1, &entry, 1);
344 out:
...
349          return entry;
```

<!-- page: 1145 -->

<!-- src: P1145-01b -->
```c
350 }
```

<!-- src: P1145-02 -->
清单 12-21：`mm/swap_slots.c`：`folio_alloc_swap()`

<!-- src: P1145-03 -->
`folio_alloc_swap()` 首先检查静态值 `swp_slots` 中维护的交换槽缓存。该缓存保存 `SWAP_SLOTS_CACHE_SIZE` 个交换槽值（硬编码为 `SWAP_BATCH`，即 64 个槽）。

<!-- src: P1145-04 -->
为简洁起见，这里不详细考察实现；无论是缓存需要补充，还是缓存已禁用或需要补充，都会调用 `get_swap_pages()` 从可用交换文件获取交换条目。

<!-- src: P1145-05 -->
**注意：**如前所述，我们不会详细考察交换文件实现，因为这一话题很快就会变成文件系统问题，而非内存管理问题。

<!-- src: P1145-06 -->
回到清单 12-20 中的 `add_to_swap()`：将新分配的交换条目（此时已绑定磁盘上某个交换文件的特定偏移量）加入交换缓存的关键逻辑由 `add_to_swap_cache()` 实现，如清单 12-22 所示（省略本书不讨论的工作集影子条目跟踪及调试逻辑）。

<!-- src: P1145-07a -->
```c
84  /*
85   * add_to_swap_cache resembles filemap_add_folio on swapper_space,
86   * but sets SwapCache flag and private instead of mapping and index.
87   */
88  int add_to_swap_cache(struct page *page, swp_entry_t entry,
89                          gfp_t gfp, void **shadowp)
90  {
91          struct address_space *address_space = swap_address_space(entry);
92          pgoff_t idx = swp_offset(entry);
93          XA_STATE_ORDER(xas, &address_space->i_pages, idx, compound_order(page));
94          unsigned long i, nr = thp_nr_pages(page);
...
101          page_ref_add(page, nr);
102          SetPageSwapCache(page);
103
104          do {
105                  xas_lock_irq(&xas);
106                  xas_create_range(&xas);
107                  if (xas_error(&xas))
108                          goto unlock;
109                  for (i = 0; i < nr; i++) {
...
116                          set_page_private(page + i, entry.val + i);
117                          xas_store(&xas, page);
118                          xas_next(&xas);
119                  }
```

<!-- page: 1146 -->

<!-- src: P1146-01b -->
```c
120                  address_space->nrpages += nr;
121                  __mod_node_page_state(page_pgdat(page), NR_FILE_PAGES, nr);
122                  __mod_lruvec_page_state(page, NR_SWAPCACHE, nr);
123 unlock:
124                  xas_unlock_irq(&xas);
125          } while (xas_nomem(&xas, gfp));
126
127          if (!xas_error(&xas))
128                  return 0;
129
130          ClearPageSwapCache(page);
131          page_ref_sub(page, nr);
132          return xas_error(&xas);
133 }
```

<!-- src: P1146-02 -->
清单 12-22：`mm/swap_state.c`：`add_to_swap_cache()`

<!-- src: P1146-03 -->
从 `add_to_swap_cache()` 可见，我们通过 `swap_address_space()`（见清单 12-4）取得的 `struct address_space` 对象，使用其 `struct address_space->i_pages` xarray 存储交换缓存页（xarray 详见第 9 章第 9.2 节）。

<!-- src: P1146-04 -->
这里不深入考察所用的 xarray 原语（详细分析仍见第 9.2 节），而着重看如何更新页簇与交换器地址空间，以标明该页簇现已进入交换缓存。

<!-- src: P1146-05 -->
我们通过 `swp_offset()`（见清单 12-6）取得交换地址中的偏移量，然后构建 xarray 状态，以便遍历页簇所含的相关子页。

<!-- src: P1146-06 -->
**注意：**这里页簇大于 0 阶的唯一情形是透明巨页。本书不讨论它，但可以看到，代码通过 `thp_nr_pages()` 取得子页数；这个函数只是查询复合页的页数。复合页簇的更多细节见第 2 章。

<!-- src: P1146-07 -->
通过 `page_ref_add()` 增加引用计数以固定页簇，再通过宏生成的辅助函数 `SetPageSwapCache()` 设置页簇的 `PG_swapcache` 标志。

<!-- src: P1146-08 -->
对于页簇的每个子页，使用 `set_page_private()` 将其 `struct page->private` 字段设为描述它在该交换地址空间中位置的 `swp_entry_t`。请注意，若是复合页簇，我们会为每个条目加上子页索引，以反映它在 xarray 中的偏移。

<!-- src: P1146-09 -->
第 12.1.2 节讨论了如何访问这个字段。最终通过 `folio_mapping()` 访问它；清单 12-8 展示了该函数与交换空间有关的部分。

<!-- src: P1146-10 -->
我们相应更新 `struct address_space->nrpages` 字段，记录交换器地址空间中的条目数，同时更新统计信息。

<!-- page: 1147 -->

<!-- src: P1147-01 -->
最后，如果未发生错误，就直接退出；否则清除页簇的 `PG_swapcache` 标志，通过 `page_ref_sub()` 取消固定，并返回错误。

<!-- src: P1147-02 -->
### 12.2.2 设置页表交换条目

<!-- src: P1147-03 -->
回到图 12-1，交换条目加入交换缓存后，回收机制会通过 `try_to_unmap()` 移除页表映射，清单 12-23 展示了该函数。

<!-- src: P1147-04 -->
```c
1801 /**
1802  * try_to_unmap - Try to remove all page table mappings to a folio.
1803  * @folio: The folio to unmap.
1804  * @flags: action and flags
1805  *
1806  * Tries to remove all the page table entries which are mapping this
1807  * folio. It is the caller's responsibility to check if the folio is
1808  * still mapped if needed (use TTU_SYNC to prevent accounting races).
1809  *
1810  * Context: Caller must hold the folio lock.
1811  */
1812 void try_to_unmap(struct folio *folio, enum ttu_flags flags)
1813 {
1814          struct rmap_walk_control rwc = {
1815                  .rmap_one = try_to_unmap_one,
1816                  .arg = (void *)flags,
1817                  .done = page_not_mapped,
1818                  .anon_lock = folio_lock_anon_vma_read,
1819          };
1820
1821          if (flags & TTU_RMAP_LOCKED)
1822                  rmap_walk_locked(folio, &rwc);
1823          else
1824                  rmap_walk(folio, &rwc);
1825 }
```

<!-- src: P1147-05 -->
清单 12-23：`mm/rmap.c`：`try_to_unmap()`

<!-- src: P1147-06 -->
`try_to_unmap()` 使用反向映射功能（详见第 7 章）找出所有可能引用指定页簇的 `struct vm_area_struct`（VMA）映射，并调用指定的回调函数 `try_to_unmap_one()`；清单 12-24 将考察该函数与交换空间有关的代码。

<!-- src: P1147-07 -->
若指定的 `page_not_mapped()` 返回真，就停止遍历。它又检查 `folio_mapped()` 是否返回假；后者只是以原子方式检查 `struct folio->_mapcount` 字段是否大于等于零（该字段等于页簇映射次数减一，因此零表示恰好映射一次）。

<!-- src: P1147-08 -->
我们还向函数传入 `enum ttu_flags`，用它指定改变操作方式的各类选项；这里不逐项考察。

<!-- page: 1148 -->

<!-- src: P1148-01 -->
清单 12-24 展示了 `try_to_unmap_one()` 中与交换空间有关的逻辑（省略与交换处理无关的逻辑、`shrink_page_list()` 未设置的 TTU 标志、不在讨论范围内的 MMU 通知器逻辑、巨页处理、`userfaultfd` 处理、硬件中毒、体系结构特有的虚拟化、惰性释放〔即通过 `madvise()` 设置 `MADV_FREE`〕、常驻集大小高水位线处理、体系结构特有的 PTE 标志缺失处理及调试检查）。

<!-- src: P1148-02a -->
```c
1476 static bool try_to_unmap_one(struct folio *folio, struct vm_area_struct *vma,
1477                       unsigned long address, void *arg)
1478 {
1479          struct mm_struct *mm = vma->vm_mm;
1480          DEFINE_FOLIO_VMA_WALK(pvmw, folio, vma, address, 0);
1481          pte_t pteval;
1482          struct page *subpage;
1483          bool anon_exclusive, ret = true;
...
1485          enum ttu_flags flags = (enum ttu_flags)(long)arg;
...
1520          while (page_vma_mapped_walk(&pvmw)) {
...
1524                  /*
1525                   * If the folio is in an mlock()d vma, we must not swap it out.
1526                   */
1527                  if (!(flags & TTU_IGNORE_MLOCK) &&
1528                      (vma->vm_flags & VM_LOCKED)) {
1529                          /* Restore the mlock which got missed */
1530                          mlock_vma_folio(folio, vma, false);
1531                          page_vma_mapped_walk_done(&pvmw);
1532                          ret = false;
1533                          break;
1534                  }
1535
1536                  subpage = folio_page(folio,
1537                                          pte_pfn(*pvmw.pte) - folio_pfn(folio));
1538                  address = pvmw.address;
1539                  anon_exclusive = folio_test_anon(folio) &&
1540                                   PageAnonExclusive(subpage);
1541
1542                  if (folio_test_hugetlb(folio)) {
...
1583                  } else {
...
1585                      /*
1586                       * Nuke the page table entry. When having to clear
1587                       * PageAnonExclusive(), we always have to flush.
1588                       */
```

<!-- page: 1149 -->

<!-- src: P1149-01b -->
```c
1589                          if (should_defer_flush(mm, flags) && !anon_exclusive) {
...
1598                                  pteval = ptep_get_and_clear(mm, address, pvmw.pte);
...
1601                          } else {
1602                                  pteval = ptep_clear_flush(vma, address, pvmw.pte);
1603                          }
1604                  }
...
1613                  /* Set the dirty flag on the folio now the pte is gone. */
1614                  if (pte_dirty(pteval))
1615                          folio_mark_dirty(folio);
...
1620                  if (PageHWPoison(subpage) && !(flags & TTU_IGNORE_HWPOISON)) {
...
1645                  } else if (folio_test_anon(folio)) {
1646                          swp_entry_t entry = { .val = page_private(subpage) };
1647                          pte_t swp_pte;
...
1707                          if (swap_duplicate(entry) < 0) {
1708                                  set_pte_at(mm, address, pvmw.pte, pteval);
1709                                  ret = false;
1710                                  page_vma_mapped_walk_done(&pvmw);
1711                                  break;
1712                          }
...
1720                          if (anon_exclusive &&
1721                              page_try_share_anon_rmap(subpage)) {
1722                                  swap_free(entry);
1723                                  set_pte_at(mm, address, pvmw.pte, pteval);
1724                                  ret = false;
1725                                  page_vma_mapped_walk_done(&pvmw);
1726                                  break;
1727                          }
...
1745                          dec_mm_counter(mm, MM_ANONPAGES);
1746                          inc_mm_counter(mm, MM_SWAPENTS);
1747                          swp_pte = swp_entry_to_pte(entry);
1748                          if (anon_exclusive)
1749                                  swp_pte = pte_swp_mkexclusive(swp_pte);
1750                          if (pte_soft_dirty(pteval))
1751                                  swp_pte = pte_swp_mksoft_dirty(swp_pte);
...
1754                          set_pte_at(mm, address, pvmw.pte, swp_pte);
```

<!-- page: 1150 -->

<!-- src: P1150-01c -->
```c
...
1758                  } else {
...
1771                  }
...
1780                  page_remove_rmap(subpage, vma, folio_test_hugetlb(folio));
...
1783                  folio_put(folio);
1784          }
...
1788          return ret;
1789 }
```

<!-- src: P1150-02 -->
清单 12-24：`mm/rmap.c`：`try_to_unmap_one()` 的交换逻辑。

<!-- src: P1150-03 -->
`try_to_unmap_one()` 首先声明一个 `struct page_vma_mapped_walk` 类型的对象（见清单 12-25），用于在遍历映射页簇的页表时传递状态。该对象由 `DEFINE_FOLIO_VMA_WALK()` 初始化，再通过 `page_vma_mapped_walk()` 逐项遍历。

<!-- src: P1150-04 -->
```c
316 struct page_vma_mapped_walk {
317          unsigned long pfn;
318          unsigned long nr_pages;
319          pgoff_t pgoff;
320          struct vm_area_struct *vma;
321          unsigned long address;
322          pmd_t *pmd;
323          pte_t *pte;
324          spinlock_t *ptl;
325          unsigned int flags;
326 };
```

<!-- src: P1150-05 -->
清单 12-25：`include/linux/rmap.h`：`struct page_vma_mapped_walk`

<!-- src: P1150-06 -->
`struct page_vma_mapped_walk` 记录当前检查的 PTE 的状态，以及为与 PTE 交互而取得的 PTE 锁；完成处理后必须释放该锁。

<!-- src: P1150-07 -->
`page_vma_mapped_walk()` 遍历页表并为我们取得 PTE 锁（存于 `struct page_vma_mapped_walk->ptl`），处理所有边缘情况，检测映射是否仍有效；若可继续遍历则返回真，否则返回假。

<!-- src: P1150-08 -->
**注意：**此时可以安全地假定 `struct mm_struct->mmap_lock` 已被持有。

<!-- src: P1150-09 -->
因此，可以安全地假定整个操作期间都能更新 `struct page_vma_mapped_walk->pte`。

<!-- src: P1150-10 -->
换出时，`shrink_page_list()` 在调用中设置 `TTU_BATCH_FLUSH` 标志（还可能设置一个巨页 PMD 标志，但本书不讨论）；因此不会设置 `TTU_IGNORE_MLOCK`，必须考虑 `mlock()` 边缘情况。

<!-- page: 1151 -->

<!-- src: P1151-01 -->
这种边缘情况是：`struct vm_area_struct`（VMA）的 `VM_LOCKED` 标志已设置，表明该 VMA 所描述的全部内存都应由 `mlock()` 锁定，但相关页簇不知为何没有标记 `PG_mlocked` 或 `PG_unevictable`，或通过其他途径进入了回收流程。

<!-- src: P1151-02 -->
为处理这一情况，我们调用 `mlock_vma_folio()`，随后通过 `page_vma_mapped_walk_done()` 结束遍历并退出循环。`mlock()` 的更多内容见第 8 章第 8.2.1 节。

<!-- src: P1151-03 -->
处理该边缘情况后，通过 `folio_page()` 确定子页；其偏移量由 PTE 对应的 PFN 减去页簇（即头页）的 PFN 得出。

<!-- src: P1151-04 -->
这样，即使正在检查的是分布于多个 PTE 的复合页簇（某些巨页情况下可能如此），也会逐个检查其尾部子页（PTE、页簇及复合页详见第 2 章）。

<!-- src: P1151-05 -->
接着判断它是否是只被一个进程独占映射的匿名页。内核对此类映射的处理方式不同，而且该属性会编码进换出的页簇中。我们把这一状态保存在 `anon_exclusive`。

<!-- src: P1151-06 -->
**注意：**更新 PTE 时，确保操作按可预测的顺序进行至关重要。因此总是先清除 PTE 条目（使访问该地址并查到页表的操作发生缺页异常），再设置新值。随后还必须确保缓存虚拟地址到物理地址转换的快表（TLB）得到适当清理。

<!-- src: P1151-07 -->
`should_defer_flush()` 检查 `TTU_BATCH_FLUSH` 是否设置（回收时为真），以及该 `struct mm_struct` 是否正由其他 CPU 使用。若两者均为真，就允许且值得将 TLB 冲刷批量执行，而非每次清除 PTE 条目时都冲刷。

<!-- src: P1151-08 -->
此外，如果映射是匿名独占的，我们就确定没有其他 CPU 能访问它，因此批量冲刷没有益处。

<!-- src: P1151-09 -->
如果延后冲刷，就调用 `ptep_get_and_clear()` 以原子方式清除并取回 PTE 值，不更新 TLB。否则调用 `ptep_clear_flush()`（见第 6 章的清单 6-45），它既调用 `ptep_get_and_clear()`，也冲刷 TLB。

<!-- src: P1151-10 -->
关于内存释放和 TLB 维护的更多内容，见第 7 章第 7.1 节。

<!-- src: P1151-11 -->
既已清除 PTE，此时通过 `folio_mark_dirty()` 将页簇标脏就顺理成章了。换出写入能否开始，关键取决于此（见第 12.2.3 节），因为我们正是利用交换缓存页簇的脏状态来发起写出。

<!-- src: P1151-12 -->
此前已将 `struct page->private` 设为描述页在交换文件中所分配位置的 `swp_entry_t`（见第 12.2.1 节）；现在取出此条目，准备放入 PTE。

<!-- src: P1151-13 -->
我们使用名称颇为古怪的 `swap_duplicate()` 增加交换条目的引用计数；若失败，就恢复原 PTE 并中止遍历。

<!-- page: 1152 -->

<!-- src: P1152-01 -->
接下来，如果页簇是匿名独占的，就调用 `page_try_share_anon_rmap()`，在准备换出时清除它的 `PG_anon_exclusive` 标志。若失败，就再次恢复 PTE 并中止遍历，同时通过 `swap_free()` 释放交换文件条目。

<!-- src: P1152-02 -->
处理完边缘情况后，更新统计信息以记录换出，通过 `swp_entry_to_pte()`（见清单 12-11）把 `swp_entry_t` 转换成 PTE 值，再设置希望在换入时保留并恢复的交换专用 PTE 标志：通过 `pte_swp_mkexclusive()` 设置匿名独占属性，通过 `pte_swp_mksoft_dirty()` 设置软脏标志。

<!-- src: P1152-03 -->
取得交换 PTE 条目并赋予标志后，调用 `set_pte_at()` 设置 PTE 本身。此时交换条目已设置完成。

<!-- src: P1152-04 -->
最后，通过 `page_remove_rmap()` 递减页的映射计数、更新统计信息并处理相关边缘情况；再通过 `folio_put()` 递减页簇的引用计数，因为页簇的映射会持有一个引用，而该映射现在已被移除。

<!-- src: P1152-05 -->
### 12.2.3 换出到磁盘

<!-- src: P1152-06 -->
从图 12-1 可见，`shrink_page_list()` 对需要回收的脏页簇调用 `pageout()`。

<!-- src: P1152-07 -->
如前所示，到这一步时，换出过程已确保所有待换出的页簇确实为脏。因此会对它们调用 `pageout()`；清单 12-26 展示了该函数（省略本书不讨论的 cgroup 逻辑和与交换空间无关的逻辑）。

<!-- src: P1152-08a -->
```c
1211 /*
1212  * pageout is called by shrink_page_list() for each dirty page.
1213  * Calls ->writepage().
1214  */
1215 static pageout_t pageout(struct folio *folio, struct address_space *mapping,
1216                          struct swap_iocb **plug)
1217 {
...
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
1266                  if (res < 0)
1267                          handle_write_error(mapping, folio, res);
```

<!-- page: 1153 -->

<!-- src: P1153-01b -->
```c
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

<!-- src: P1153-02 -->
清单 12-26：`mm/vmscan.c`：`pageout()` 回顾。

<!-- src: P1153-03 -->
`pageout()` 在此操作期间为 `struct folio` 设置 `PG_reclaim` 标志，这会触发回写；回写继而设置 `PG_writeback`，并发起实际写盘的异步 I/O。

<!-- src: P1153-04 -->
此前会调用 `folio_clear_dirty_for_io()`，清除页簇的脏标志，并将页簇的全部映射标记为只读，以便追踪是否还有其他操作将它标脏：若发生写入，便会触发缺页异常（此过程详见第 10 章的清单 10-30）。

<!-- src: P1153-05 -->
我们调用 `struct address_space->a_ops` 中写入单页的回调 `writepage()`（这些回调由一个 `struct address_space_operations` 对象指定），执行实际回写。

<!-- src: P1153-06 -->
**注意：**这里指定一次最多写入 `SWAP_CLUSTER_MAX` 个基本页（硬编码为 32）。对于非块设备后端（通过文件系统处理），页写入会批量收集，批量大小达到 `SWAP_CLUSTER_MAX` 时再提交。本书不详细考察文件系统交换代码，但这一批量大小很重要，也决定了回收过程通常采用的批次大小（见第 11 章）。

<!-- src: P1153-07 -->
交换逻辑在这里发挥作用：`shrink_page_list()` 传给 `pageout()` 的地址空间来自 `folio_mapping()`（见清单 12-8）；该函数明确检查页簇是否位于交换缓存中，若是，则返回交换器地址空间。

<!-- src: P1153-08 -->
交换器地址空间初始化时，`init_swap_address_space()` 将其地址空间操作设为 `swap_aops`，其中 `writepage` 回调设为 `swap_writepage()`。这里调用的正是它；清单 12-27 展示了该函数（省略本书不讨论的体系结构特有处理和前端交换逻辑）。

<!-- src: P1153-09a -->
```c
177 /*
```

<!-- page: 1154 -->

<!-- src: P1154-01b -->
```c
178  * We may have stale swap cache pages in memory: notice
179  * them here and get rid of the unnecessary final write.
180  */
181 int swap_writepage(struct page *page, struct writeback_control *wbc)
182 {
183          int ret = 0;
184
185          if (try_to_free_swap(page)) {
186                  unlock_page(page);
187                  goto out;
188          }
...
205          ret = __swap_writepage(page, wbc, end_swap_bio_write);
206 out:
207          return ret;
208 }
```

<!-- src: P1154-02 -->
清单 12-27：`mm/page_io.c`：`swap_writepage()`

<!-- src: P1154-03 -->
`swap_writepage()` 首先调用 `try_to_free_swap()`，检查页簇是否没有换出后的引用；若没有，就尝试释放交换缓存（该函数见清单 12-31 和第 12.2.4 节）。成功时无需发起写入即可退出。否则调用 `__swap_writepage()`，清单 12-28 将考察它。

<!-- src: P1154-04 -->
请注意，我们还向 `__swap_writepage()` 传入指向 `end_swap_bio_write()` 的指针，供异步写入完成时调用，并处理错误。

<!-- src: P1154-05 -->
清单 12-28 展示了 `__swap_writepage()`（省略本书不讨论的调试检查和一段无关注释）。

<!-- src: P1154-06a -->
```c
335 int __swap_writepage(struct page *page, struct writeback_control *wbc,
336                      bio_end_io_t end_write_func)
337 {
338          struct bio *bio;
339          int ret;
340          struct swap_info_struct *sis = page_swap_info(page);
...
348          if (data_race(sis->flags & SWP_FS_OPS))
349                  return swap_writepage_fs(page, wbc);
350
351          ret = bdev_write_page(sis->bdev, swap_page_sector(page), page, wbc);
352          if (!ret) {
353                  count_swpout_vm_event(page);
354                  return 0;
355          }
356
357          bio = bio_alloc(sis->bdev, 1,
358                          REQ_OP_WRITE | REQ_SWAP | wbc_to_write_flags(wbc),
359                          GFP_NOIO);
360          bio->bi_iter.bi_sector = swap_page_sector(page);
```

<!-- page: 1155 -->

<!-- src: P1155-01b -->
```c
361          bio->bi_end_io = end_write_func;
362          bio_add_page(bio, page, thp_size(page), 0);
363
364          bio_associate_blkg_from_page(bio, page);
365          count_swpout_vm_event(page);
366          set_page_writeback(page);
367          unlock_page(page);
368          submit_bio(bio);
369
370          return 0;
371 }
```

<!-- src: P1155-02 -->
清单 12-28：`mm/page_io.c`：`__swap_writepage()`

<!-- src: P1155-03 -->
`__swap_writepage()` 的逻辑涉及交换文件实现；由于深入其细节会过多涉及文件系统，这里只从较高层面考察。

<!-- src: P1155-04 -->
首先取得交换条目的元数据，判断是否应由底层文件系统执行回写；若是，就调用 `swap_writepage_fs()`。这个函数同样主要属于文件系统逻辑，此处不详细考察。

<!-- src: P1155-05 -->
否则，分配一个 `struct bio` 对象（详见第 9 章第 9.10.5 节），描述将异步执行的 I/O 操作；随后设置 `struct page` 上的 `PG_writeback` 标志，表示回写正在进行；解锁该页；再通过 `submit_bio()` 提交块 I/O 操作。

<!-- src: P1155-06 -->
异步 I/O 完成时调用的 `end_swap_bio_write()` 会调用 `end_page_writeback()`，后者又调用 `folio_end_writeback()`（见第 10 章的清单 `??`）。重要的是，它会结束回写并调用 `folio_rotate_reclaimable()`，使该页簇排在下一轮回收的前面，从而在回写完成后立即触发第 12.2.4 节所述的逻辑。

<!-- src: P1155-07 -->
### 12.2.4 释放已换出的页簇

<!-- src: P1155-08 -->
最后，换出时发起的回写完成后，调用 `folio_rotate_reclaimable()`，使页簇立即接受回收。此时，从图 12-1 可以看到，`shrink_page_list()` 调用 `__remove_mapping()`，尝试清除交换缓存中的映射；再调用 `free_unref_page_list()` 释放页簇本身。

<!-- src: P1155-09 -->
这里不考察 `free_unref_page_list()` 周围的逻辑，因为它是通用的物理页簇释放机制，已在第 2 章第 2.9 节讨论。

<!-- src: P1155-10 -->
不过，我们确实需要详细考察如何从交换缓存移除页簇。

<!-- src: P1155-11 -->
因此，清单 12-29 展示了 `__remove_mapping()` 中的核心及交换专用逻辑（省略本书不讨论的工作集、cgroup 和非交换专用逻辑）。

<!-- src: P1155-12a -->
```c
1285 /*
```

<!-- page: 1156 -->

<!-- src: P1156-01b -->
```c
1286  * Same as remove_mapping, but if the page is removed from the mapping, it
1287  * gets returned with a refcount of 0.
1288  */
1289 static int __remove_mapping(struct address_space *mapping, struct folio *folio,
1290                             bool reclaimed, struct mem_cgroup *target_memcg)
1291 {
1292          int refcount;
...
1300          xa_lock_irq(&mapping->i_pages);
1301          /*
1302           * The non racy check for a busy page.
1303           *
1304           * Must be careful with the order of the tests. When someone has
1305           * a ref to the page, it may be possible that they dirty it then
1306           * drop the reference. So if PageDirty is tested before page_count
1307           * here, then the following race may occur:
1308           *
1309           * get_user_pages(&page);
1310           * [user mapping goes away]
1311           * write_to(page);
1312           *                              !PageDirty(page)    [good]
1313           * SetPageDirty(page);
1314           * put_page(page);
1315           *                              !page_count(page)   [good, discard it]
1316           *
1317           * [oops, our write_to data is lost]
1318           *
1319           * Reversing the order of the tests ensures such a situation cannot
1320           * escape unnoticed. The smp_rmb is needed to ensure the page->flags
1321           * load is not satisfied before that of page->_refcount.
1322           *
1323           * Note that if SetPageDirty is always performed via set_page_dirty,
1324           * and thus under the i_pages lock, then this ordering is not required.
1325           */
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
```

<!-- page: 1157 -->

<!-- src: P1157-01c -->
```c
...
1340                  __delete_from_swap_cache(folio, swap, shadow);
1341                  xa_unlock_irq(&mapping->i_pages);
1342                  put_swap_page(&folio->page, swap);
1343          } else {
...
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

<!-- src: P1157-02 -->
清单 12-29：`mm/vmscan.c`：`__remove_mapping()` 的交换逻辑。

<!-- src: P1157-03 -->
`__remove_mapping()` 首先通过 `folio_ref_freeze()` 冻结页簇引用计数。若用户态映射或内核使用使该计数增加，就不能成功冻结。

<!-- src: P1157-04 -->
此时我们已经确认页簇不脏，也不在回写中，因此它已换出到磁盘。

<!-- src: P1157-05 -->
**注意：**介绍回收的第 11 章更详细地讨论了页簇冻结。概括而言，该操作以原子方式比较引用计数是否等于预期值，并在相等时将其改为零，从而避免与可能固定页簇的操作竞争。解除冻结则反向执行此操作。

<!-- src: P1157-06 -->
还会明确检查页簇是否为脏页（若是，则尚不能释放），如果为脏，就通过 `folio_ref_unfreeze()` 解除冻结并中止。

<!-- src: P1157-07 -->
请留意代码注释所述：引用计数更新与脏标志检查的顺序必须谨慎安排。

<!-- src: P1157-08 -->
若页簇是交换缓存条目，就通过 `__delete_from_swap_cache()` 将其从交换器的 `struct address_space` 中删除并清除 `PG_swapcache` 标志；清单 12-30 将考察该函数（省略本书不讨论的调试检查）。然后调用 `put_swap_page()` 递减交换条目的引用计数。

<!-- src: P1157-09a -->
```c
135 /*
136  * This must be called only on folios that have
137  * been verified to be in the swap cache.
138  */
139 void __delete_from_swap_cache(struct folio *folio,
140                         swp_entry_t entry, void *shadow)
141 {
142          struct address_space *address_space = swap_address_space(entry);
```

<!-- page: 1158 -->

<!-- src: P1158-01b -->
```c
143          int i;
144          long nr = folio_nr_pages(folio);
145          pgoff_t idx = swp_offset(entry);
146          XA_STATE(xas, &address_space->i_pages, idx);
...
152          for (i = 0; i < nr; i++) {
153                  void *entry = xas_store(&xas, shadow);
...
155                  set_page_private(folio_page(folio, i), 0);
156                  xas_next(&xas);
157          }
158          folio_clear_swapcache(folio);
159          address_space->nrpages -= nr;
160          __node_stat_mod_folio(folio, NR_FILE_PAGES, -nr);
161          __lruvec_stat_mod_folio(folio, NR_SWAPCACHE, -nr);
162 }
```

<!-- src: P1158-02 -->
清单 12-30：`mm/swap_state.c`：`__delete_from_swap_cache()`

<!-- src: P1158-03 -->
`__delete_from_swap_cache()` 通过 `swap_address_space()`（见清单 12-4）找出相应的交换器 `struct address_space`，并通过 `swp_offset()`（见清单 12-6）取得索引；然后遍历 xarray，将条目设为 `shadow` 值。

<!-- src: P1158-04 -->
`shadow` 值与工作集跟踪逻辑有关，这超出了本书范围；这里可暂且把它视为 `NULL`（实际上它也常常确实如此）。

<!-- src: P1158-05 -->
每个子页的 `struct page->private` 字段都会清零，使其不再引用该交换条目；页簇的 `PG_swapcache` 标志也会清除，然后相应更新统计信息。

<!-- src: P1158-06 -->
请注意，这一步不会释放页簇；`shrink_page_list()` 逻辑另行批量收集待删除页簇，并将它们传给 `free_unref_page_list()` 释放。

<!-- src: P1158-07 -->
还可能通过 `try_to_free_swap()` 将交换条目从交换缓存移除。清单 12-31 展示了它（省略调试检查和电源管理逻辑）。

<!-- src: P1158-08a -->
```c
1586 /*
1587  * If swap is getting full, or if there are no more mappings of this page,
1588  * then try_to_free_swap is called to free its swap space.
1589  */
1590 int try_to_free_swap(struct page *page)
1591 {
1592          struct folio *folio = page_folio(page);
...
1595          if (!folio_test_swapcache(folio))
1596                  return 0;
1597          if (folio_test_writeback(folio))
1598                  return 0;
1599          if (folio_swapped(folio))
```

<!-- page: 1159 -->

<!-- src: P1159-01b -->
```c
1600                  return 0;
...
1620          delete_from_swap_cache(folio);
1621          folio_set_dirty(folio);
1622          return 1;
1623 }
```

<!-- src: P1159-02 -->
清单 12-31：`mm/swapfile.c`：`try_to_free_swap()`

<!-- src: P1159-03 -->
`try_to_free_swap()` 执行一系列合理性检查，确保操作针对的页簇确实位于交换缓存中、尚未处于写出过程，并且至少存在一个指向已换出页簇的引用（由 `folio_swapped()` 检查）；然后调用 `delete_from_swap_cache()`，清单 12-32 将考察它。

<!-- src: P1159-04 -->
```c
225 /*
226  * This must be called only on folios that have
227  * been verified to be in the swap cache and locked.
228  * It will never put the folio into the free list,
229  * the caller has a reference on the folio.
230  */
231 void delete_from_swap_cache(struct folio *folio)
232 {
233          swp_entry_t entry = folio_swap_entry(folio);
234          struct address_space *address_space = swap_address_space(entry);
235
236          xa_lock_irq(&address_space->i_pages);
237          __delete_from_swap_cache(folio, entry, NULL);
238          xa_unlock_irq(&address_space->i_pages);
239
240          put_swap_page(&folio->page, entry);
241          folio_ref_sub(folio, folio_nr_pages(folio));
242 }
```

<!-- src: P1159-05 -->
清单 12-32：`mm/swap_state.c`：`delete_from_swap_cache()`

<!-- src: P1159-06 -->
`delete_from_swap_cache()` 首先通过 `folio_swap_entry()`（见清单 12-9）取得与 `struct folio` 关联的 `swp_entry_t`，再通过 `swap_address_space()`（见清单 12-4）取得交换器 `struct address_space`。取得 `struct address_space->i_pages` xarray 的锁后，调用 `__delete_from_swap_cache()`（见清单 12-30）实际从交换缓存移除页簇；随后调用 `put_swap_page()` 递减交换条目引用，并通过 `folio_ref_sub()` 递减页簇引用计数。

<!-- src: P1159-07 -->
## 12.3 换入

<!-- src: P1159-08a -->
前面已考察换出，并在第 12.2.2 节看到：我们用 `swp_entry_t` 的体系结构专用编码替换了已换出映射的 PTE 页表项，该值描述发生缺页的页所在的交换文件及其偏移量，

<!-- page: 1160 -->

<!-- src: P1160-01b -->
此外还带有若干交换标志。

<!-- src: P1160-02 -->
因此，换入发生的时间点非常明确：已换出页发生缺页异常之时。通过 PTE，我们既能查明该页可能换到了交换文件的什么位置，也能查明它在交换缓存中的位置。

<!-- src: P1160-03 -->
**注意：**设立交换缓存正是因为缺页异常可能随时发生，而写回磁盘需要时间。因此，我们既须通知缺页处理机制从交换空间查找已换出的页，也须在此期间把页簇存放在交换缓存中。

<!-- src: P1160-04 -->
### 12.3.1 已换出页的缺页异常

<!-- src: P1160-05 -->
第 6 章已详细考察缺页处理机制。这里要注意，`handle_pte_fault()` 是判定异常性质的关键位置：若 PTE 非空却标记为“不存在”，它就认定缺页是内存已换出所致（存在位等各种页表标志详见第 3 章“虚拟内存”）。

<!-- src: P1160-06 -->
随后调用 `do_swap_page()` 处理该异常。我们从清单 12-33 开始考察它（省略本书不讨论的非交换条目逻辑、cgroup 逻辑、工作集逻辑、硬件页中毒逻辑、内核同页合并〔Kernel Samepage Merging，KSM〕逻辑、缺陷检查、`userfaultfd` 处理及体系结构特有的缓存冲刷逻辑）。

<!-- src: P1160-07a -->
```c
3710 /*
3711  * We enter with non-exclusive mmap_lock (to exclude vma changes,
3712  * but allow concurrent faults), and pte mapped but not yet locked.
3713  * We return with pte unmapped and unlocked.
3714  *
3715  * We return with the mmap_lock locked or unlocked in the same cases
3716  * as does filemap_fault().
3717  */
3718 vm_fault_t do_swap_page(struct vm_fault *vmf)
3719 {
3720          struct vm_area_struct *vma = vmf->vma;
3721          struct page *page = NULL, *swapcache;
3722          struct swap_info_struct *si = NULL;
3723          rmap_t rmap_flags = RMAP_NONE;
3724          bool exclusive = false;
3725          swp_entry_t entry;
3726          pte_t pte;
3727          int locked;
3728          vm_fault_t ret = 0;
...
3734          entry = pte_to_swp_entry(vmf->orig_pte);
```

<!-- page: 1161 -->

<!-- src: P1161-01b -->
```c
...
3758          /* Prevent swapoff from happening to us. */
3759          si = get_swap_device(entry);
3760          if (unlikely(!si))
3761                  goto out;
3762
3763          page = lookup_swap_cache(entry, vma, vmf->address);
3764          swapcache = page;
```

<!-- src: P1161-02 -->
清单 12-33：`mm/memory.c`：`do_swap_page()` 的前置部分。

<!-- src: P1161-03 -->
`do_swap_page()` 首先初始化局部变量，并通过 `pte_to_swp_entry()` 从 PTE 取得 `swp_entry_t`（详见第 12.1.3 节的清单 12-14）。

<!-- src: P1161-04 -->
随后通过 `get_swap_device()` 取得交换设备元数据，同时增加交换文件的引用计数，确保处理期间不会执行 `swapoff()`。

<!-- src: P1161-05 -->
**注意：**这里不深入讨论 `mm/swapfile.c` 的实现细节，因为它们很快就会进入文件系统逻辑的领域，而不再属于内存管理。

<!-- src: P1161-06 -->
接着通过 `lookup_swap_cache()` 检查页是否仍位于交换缓存中；第 12.3.2 节的清单 12-39 将详细考察该函数。若能在交换缓存中找到该页，就无需从磁盘读取；在处理清单 12-35 所示的边缘情况后，可以直接从交换缓存映射该页。

<!-- src: P1161-07 -->
否则必须从磁盘读取，清单 12-34 展示了相关逻辑。

<!-- src: P1161-08a -->
```c
3766          if (!page) {
3767                  if (data_race(si->flags & SWP_SYNCHRONOUS_IO) &&
3768                      __swap_count(entry) == 1) {
3769                          /* skip swapcache */
3770                          page = alloc_page_vma(GFP_HIGHUSER_MOVABLE, vma,
3771                                                        vmf->address);
3772                          if (page) {
3773                                  __SetPageLocked(page);
3774                                  __SetPageSwapBacked(page);
...
3788                                  lru_cache_add(page);
3789
3790                                  /* To provide entry to swap_readpage() */
3791                                  set_page_private(page, entry.val);
3792                                  swap_readpage(page, true, NULL);
3793                                  set_page_private(page, 0);
3794                          }
3795                  } else {
3796                          page = swapin_readahead(entry, GFP_HIGHUSER_MOVABLE,
```

<!-- page: 1162 -->

<!-- src: P1162-01b -->
```c
3797                                                       vmf);
3798                          swapcache = page;
3799                  }
3800
3801                  if (!page) {
3802                          /*
3803                           * Back out if somebody else faulted in this pte
3804                           * while we released the pte lock.
3805                           */
3806                          vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd,
3807                                          vmf->address, &vmf->ptl);
3808                          if (likely(pte_same(*vmf->pte, vmf->orig_pte)))
3809                                  ret = VM_FAULT_OOM;
3810                          goto unlock;
3811                  }
3812
3813                  /* Had to read the page from swap area: Major fault */
3814                  ret = VM_FAULT_MAJOR;
3815                  count_vm_event(PGMAJFAULT);
...
3824          }
3825
3826          locked = lock_page_or_retry(page, vma->vm_mm, vmf->flags);
3827
3828          if (!locked) {
3829                  ret |= VM_FAULT_RETRY;
3830                  goto out_release;
3831          }
```

<!-- src: P1162-02 -->
清单 12-34：`mm/memory.c`：`do_swap_page()` 从磁盘读取。

<!-- src: P1162-03 -->
如果交换设备元数据中的 `SWP_SYNCHRONOUS_IO` 标志表明同步 I/O 更高效，而且只有我们引用此交换条目，就走直接路径：完全绕过交换缓存，直接从交换空间读入该页。

<!-- src: P1162-04 -->
具体做法是：通过 `alloc_page_vma()` 分配一个用户页，设置已锁定和有交换空间作为后备的标志，再通过 `lru_cache_add()` 将它加入适当的 LRU（LRU 链表详见第 11 章第 11.2 节；`lru_cache_add()` 最终调用 `folio_add_lru()`，见同章清单 11-88）。

<!-- src: P1162-05 -->
然后先用 `set_page_private()` 将 `struct page->private` 设为描述该交换条目的 `swp_entry_t` 值，再调用 `swap_readpage()` 并指定同步读取；调用后清除该字段。

<!-- src: P1162-06a -->
第 12.3.3 节的清单 12-40 将考察 `swap_readpage()`。通常情况下，我们不执行同步预读，而是执行类似页缓存预读的“交换预读”：除了请求的页之外，还读取

<!-- page: 1163 -->

<!-- src: P1163-01b -->
额外的页，预计用户近期会需要它们。

<!-- src: P1163-02 -->
这由 `swapin_readahead()` 执行；第 12.3.3 节的清单 12-41 将考察该函数。此时将取回的页赋给 `swapcache`，以记录 `swapin_readahead()` 已将此页放入交换缓存。

<!-- src: P1163-03 -->
然后考虑两种情况：内存不足以分配该页，或者 `swapin_readahead()` 中发生竞争。

<!-- src: P1163-04 -->
通过锁定 PTE，并检查它是否仍与发生缺页时的 PTE 相同，来区分两者。若不同，说明其他操作与我们竞争；否则说明内存耗尽，于是将返回值设为 `VM_FAULT_OOM` 以报告这一情况（缺页机制的整体细节见第 6 章）。

<!-- src: P1163-05 -->
在这两种无法取得页的情况下，都会中止缺页处理并退出。

<!-- src: P1163-06 -->
最后，如果成功取得页，就将这次异常计为主要缺页异常，即一次引发 I/O 的异常。

<!-- src: P1163-07 -->
**注意：**如果已发起从交换空间取回数据的异步 I/O，那么我们得到的 `struct page` 会处于加锁状态，且没有设置 `PG_uptodate`：它已分配，但尚未从交换空间读入数据。

<!-- src: P1163-08 -->
清单 12-35 最后几行至关重要：我们通过 `lock_page_or_retry()` 尝试锁定刚取得的页。它检查是否可以直接重试缺页处理，并释放 `struct mm_struct->mmap_lock`，以避免不必要的锁争用（详见第 6 章第 6.2 节）。

<!-- src: P1163-09 -->
若可以稍后重试，`lock_page_or_retry()` 返回假；否则它会等待锁可用（该机制详见第 9.11 节）。为什么在这里等待锁如此关键？更可能发生的是异步 I/O：此时页被锁定，只有数据读入内存后才解锁（届时页簇会设置 `PG_uptodate`）。

<!-- src: P1163-10 -->
从磁盘将数据读入页簇的更多细节，见第 9 章第 9.6 节。

<!-- src: P1163-11 -->
因此，这把锁起屏障作用：取得锁之前，该页很可能还没有已换出的数据；取得之后，该页要么已含有数据，要么指示重试，要么发生了错误。

<!-- src: P1163-12 -->
如果需要重试，就中止处理，并在返回值中设置 `VM_FAULT_RETRY`，通知缺页处理机制应重试此次异常（缺页处理详见第 6 章）。

<!-- src: P1163-13 -->
从磁盘读入已换出数据后，我们考虑清单 12-35 所示的边缘情况。

<!-- src: P1163-14a -->
```c
3833          if (swapcache) {
```

<!-- page: 1164 -->

<!-- src: P1164-01b -->
```c
3834                  /*
3835                   * Make sure try_to_free_swap or swapoff did not release the
3836                   * swapcache from under us. The page pin, and pte_same test
3837                   * below, are not enough to exclude that. Even if it is still
3838                   * swapcache, we need to check that the page's swap has not
3839                   * changed.
3840                   */
3841                  if (unlikely(!PageSwapCache(page) ||
3842                               page_private(page) != entry.val))
3843                          goto out_page;
...
3858                  /*
3859                   * If we want to map a page that's in the swapcache writable, we
3860                   * have to detect via the refcount if we're really the exclusive
3861                   * owner. Try removing the extra reference from the local LRU
3862                   * pagevecs if required.
3863                   */
3864                  if ((vmf->flags & FAULT_FLAG_WRITE) && page == swapcache &&
3865                      !PageKsm(page) && !PageLRU(page))
3866                          lru_add_drain();
3867          }
...
3871          /*
3872           * Back out if somebody else already faulted in this pte.
3873           */
3874          vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd, vmf->address,
3875                            &vmf->ptl);
3876          if (unlikely(!pte_same(*vmf->pte, vmf->orig_pte)))
3877                  goto out_nomap;
3878
3879          if (unlikely(!PageUptodate(page))) {
3880                  ret = VM_FAULT_SIGBUS;
3881                  goto out_nomap;
3882          }
...
3895          /*
3896           * Check under PT lock (to protect against concurrent fork() sharing
3897           * the swap entry concurrently) for certainly exclusive pages.
3898           */
3899          if (!PageKsm(page)) {
...
3904                  exclusive = pte_swp_exclusive(vmf->orig_pte);
3905                  if (page != swapcache) {
3906                      /*
3907                       * We have a fresh page that is not exposed to the
```

<!-- page: 1165 -->

<!-- src: P1165-01c -->
```c
3908                       * swapcache -> certainly exclusive.
3909                       */
3910                          exclusive = true;
3911                  } else if (exclusive && PageWriteback(page) &&
3912                            data_race(si->flags & SWP_STABLE_WRITES)) {
3913                      /*
3914                       * This is tricky: not all swap backends support
3915                       * concurrent page modifications while under writeback.
3916                       *
3917                       * So if we stumble over such a page in the swapcache
3918                       * we must not set the page exclusive, otherwise we can
3919                       * map it writable without further checks and modify it
3920                       * while still under writeback.
3921                       *
3922                       * For these problematic swap backends, simply drop the
3923                       * exclusive marker: this is perfectly fine as we start
3924                       * writeback only if we fully unmapped the page and
3925                       * there are no unexpected references on the page after
3926                       * unmapping succeeded. After fully unmapped, no
3927                       * further GUP references (FOLL_GET and FOLL_PIN) can
3928                       * appear, so dropping the exclusive marker and mapping
3929                       * it only R/O is fine.
3930                       */
3931                          exclusive = false;
3932                  }
3933          }
```

<!-- src: P1165-02 -->
清单 12-35：`mm/memory.c`：`do_swap_page()` 的边缘情况处理。

<!-- src: P1165-03 -->
现在页已被锁定。我们先考虑设置了交换缓存的情况，检查处理期间页是否已从交换缓存释放；即使它仍是交换缓存页，也要检查其交换条目是否仍是引发此次缺页的那一个。任一检查不通过就中止。

<!-- src: P1165-04 -->
然后谨慎确保页簇的引用计数没有额外增加，因为对于写入缺页，我们必须明确该条目是否由当前映射独占。

<!-- src: P1165-05a -->
若页簇仍在等待冲入相应 LRU 的页簇批次中（原书在此称其旧名为 `lruvec`），我们就把它冲入相应 LRU 链表（批次排空及其机制详见第 11 章第 11.7.12 节和第 11.2 节）；其结果是释放额外的引用，

<!-- page: 1166 -->

<!-- src: P1166-01b -->
以免稍后判断页簇是否被独占引用时得到假阴性结果。

<!-- src: P1166-02 -->
接着锁定 PTE 以稳定其状态，并立即检查它是否因竞争而发生变化；若已变化就中止。此时如果页未设置 `PG_uptodate`，说明从磁盘读取交换数据时发生错误，因此也要中止，并指示向发生缺页的进程发送终止性的 `SIGBUS` 信号。

<!-- src: P1166-03 -->
最后谨慎判断该页是否确实由当前映射独占。我们依据 `pte_swp_exclusive()` 从已换出页的交换标志中取得这一属性。

<!-- src: P1166-04 -->
如果交换缓存中的页与我们要添加映射的页不同，就知道后者是新分配的页，因而按定义必然是独占映射。

<!-- src: P1166-05 -->
否则，考虑 `pte_swp_exclusive()` 表明页确实被独占映射，但它又正在回写，而且 `SWP_STABLE_WRITES` 标志表明后端要求稳定写入的情况。

<!-- src: P1166-06 -->
此时即便原先指示为独占，也不能再这样标记；否则会直接把映射设为可写，而不允许回写期间修改交换页的后端就可能遇到并发修改。为避免这一点，在这些条件下不把页簇视为独占映射。

<!-- src: P1166-07 -->
处理完边缘情况后，我们开始映射换入的页，并按需释放交换条目和交换缓存。清单 12-36 展示了这一过程。

<!-- src: P1166-08a -->
```c
3935          /*
3936           * Remove the swap entry and conditionally try to free up the swapcache.
3937           * We're already holding a reference on the page but haven't mapped it
3938           * yet.
3939           */
3940          swap_free(entry);
3941          if (should_try_to_free_swap(page, vma, vmf->flags))
3942                  try_to_free_swap(page);
3943
3944          inc_mm_counter_fast(vma->vm_mm, MM_ANONPAGES);
3945          dec_mm_counter_fast(vma->vm_mm, MM_SWAPENTS);
3946          pte = mk_pte(page, vma->vm_page_prot);
3947
3948          /*
3949           * Same logic as in do_wp_page(); however, optimize for pages that are
3950           * certainly not shared either because we just allocated them without
3951           * exposing them to the swapcache or because the swap entry indicates
3952           * exclusivity.
3953           */
3954          if (!PageKsm(page) && (exclusive || page_count(page) == 1)) {
```

<!-- page: 1167 -->

<!-- src: P1167-01b -->
```c
3955                  if (vmf->flags & FAULT_FLAG_WRITE) {
3956                          pte = maybe_mkwrite(pte_mkdirty(pte), vma);
3957                          vmf->flags &= ~FAULT_FLAG_WRITE;
3958                          ret |= VM_FAULT_WRITE;
3959                  }
3960                  rmap_flags |= RMAP_EXCLUSIVE;
3961          }
...
3963          if (pte_swp_soft_dirty(vmf->orig_pte))
3964                  pte = pte_mksoft_dirty(pte);
...
3969          vmf->orig_pte = pte;
...
3976                  page_add_anon_rmap(page, vma, vmf->address, rmap_flags);
...
3980          set_pte_at(vma->vm_mm, vmf->address, vmf->pte, pte);
...
3983          unlock_page(page);
3984          if (page != swapcache && swapcache) {
3985                  /*
3986                   * Hold the lock to avoid the swap entry to be reused
3987                   * until we take the PT lock for the pte_same() check
3988                   * (to avoid false positives from pte_same). For
3989                   * further safety release the lock after the swap_free
3990                   * so that the swap count won't change under a
3991                   * parallel locked swapcache.
3992                   */
3993                  unlock_page(swapcache);
3994                  put_page(swapcache);
3995          }
3996
3997          if (vmf->flags & FAULT_FLAG_WRITE) {
3998                  ret |= do_wp_page(vmf);
3999                  if (ret & VM_FAULT_ERROR)
4000                          ret &= VM_FAULT_ERROR;
4001                  goto out;
4002          }
```

<!-- src: P1167-02 -->
清单 12-36：`mm/memory.c`：`do_swap_page()` 映射页并释放交换空间。

<!-- src: P1167-03 -->
首先通过 `swap_free()` 释放与底层交换文件关联的交换条目（与其余底层交换文件逻辑一样，因其更偏向文件系统代码，此处不深入讨论）；然后若有意义，就尝试通过 `try_to_free_swap()` 释放交换缓存（见第 12.2.4 节的清单 12-31）。

<!-- src: P1167-04 -->
是否应尝试释放，由 `should_try_to_free_swap()` 决定；清单 12-37 展示了该函数。

<!-- src: P1167-05a -->
```c
3638 static inline bool should_try_to_free_swap(struct page *page,
```

<!-- page: 1168 -->

<!-- src: P1168-01b -->
```c
3639                                            struct vm_area_struct *vma,
3640                                            unsigned int fault_flags)
3641 {
3642          if (!PageSwapCache(page))
3643                  return false;
3644          if (mem_cgroup_swap_full(page) || (vma->vm_flags & VM_LOCKED) ||
3645              PageMlocked(page))
3646                  return true;
3647          /*
3648           * If we want to map a page that's in the swapcache writable, we
3649           * have to detect via the refcount if we're really the exclusive
3650           * user. Try freeing the swapcache to get rid of the swapcache
3651           * reference only in case it's likely that we'll be the exlusive user.
3652           */
3653          return (fault_flags & FAULT_FLAG_WRITE) && !PageKsm(page) &&
3654                  page_count(page) == 2;
3655 }
```

<!-- src: P1168-02 -->
清单 12-37：`mm/memory.c`：`should_try_to_free_swap()`

<!-- src: P1168-03 -->
`should_try_to_free_swap()` 首先检查页是否标记为交换缓存页；如果不是，当然无法将它从交换缓存释放，所以返回假。

<!-- src: P1168-04 -->
然后，如果页已由 `mlock()` 标记为须常驻内存，就根本不能换出，因此保留在交换缓存中毫无意义；此时返回应释放的结果。

<!-- src: P1168-05 -->
最后考虑写入缺页的情况：如果交换缓存是唯一另一个持有该页引用的实体，就值得释放交换缓存条目、去掉这个引用，使该页成为独占映射。

<!-- src: P1168-06 -->
**注意：**对于写入缺页，我们如此谨慎地判断独占映射，是因为稍后在映射不独占时会调用 `do_wp_page()`，这可能导致页被复制。

<!-- src: P1168-07 -->
回到清单 12-36 中的 `do_swap_page()`：按需释放交换缓存条目后，更新统计信息以记录换入，并建立指向读入页的新 PTE 条目。

<!-- src: P1168-08 -->
接下来，前面为准确判定独占映射所做的工作发挥了作用：我们检查布尔变量 `exclusive` 是否明确表明这是独占映射，或由 `page_count()` 检查页簇引用计数是否等于一。

<!-- src: P1168-09a -->
如果满足条件，且这是写入缺页，就通过 `maybe_mkwrite()` 把 PTE 设为“只写”（这里的“maybe”表示还要再次确认所属 `struct vm_area_struct`〔VMA〕是否设置 `VM_WRITE`，即是否允许写入）；随后清除 `FAULT_FLAG_WRITE` 缺页标志，

<!-- page: 1169 -->

<!-- src: P1169-01b -->
并在返回值中设置 `VM_FAULT_WRITE`，以直接使映射变为可写。

<!-- src: P1169-02 -->
随后将页簇加入反向映射时，还设置 `RMAP_EXCLUSIVE` 标志，告诉该逻辑这是一个独占映射。

<!-- src: P1169-03 -->
接着根据先前保存这一信息的交换标志，恢复该映射原有的软脏标志。

<!-- src: P1169-04 -->
通过 `page_add_anon_rmap()` 将该页加入反向映射（详细分析见第 7 章第 7.0.12 节的清单 7-21），最后通过 `set_pte_at()` 设置 PTE（页表详见第 3 章）。

<!-- src: P1169-05 -->
页已从缓存读出、加入反向映射并设置好 PTE 后，就可以解锁。我们还检查自己是否持有一个现已多余的交换缓存页的引用；若有，就释放。

<!-- src: P1169-06 -->
最后，如果缺页仍设置 `FAULT_FLAG_WRITE`，也就是这次为写入缺页但映射并非独占，就必须把它作为写时复制缺页处理，由 `do_wp_page()` 完成（详细内容见第 6 章第 6.9 节的清单 6-36）。此时交换页已从磁盘或交换缓存读入，指向它的 PTE 也已安装，只剩清理及错误情况需要考察，见清单 12-38。

<!-- src: P1169-07 -->
```c
3935 unlock:
3936          pte_unmap_unlock(vmf->pte, vmf->ptl);
3937 out:
3938          if (si)
3939                  put_swap_device(si);
3940          return ret;
3941 out_nomap:
3942          pte_unmap_unlock(vmf->pte, vmf->ptl);
3943 out_page:
3944          unlock_page(page);
3945 out_release:
3946          put_page(page);
3947          if (page != swapcache && swapcache) {
3948                  unlock_page(swapcache);
3949                  put_page(swapcache);
3950          }
3951          if (si)
3952                  put_swap_device(si);
3953          return ret;
3954 }
```

<!-- src: P1169-08 -->
清单 12-38：`mm/memory.c`：`do_swap_page()` 的结尾部分。

<!-- src: P1169-09 -->
如果换入操作成功，或此前提前退出，就释放 PTE 锁、放下对交换设备的引用，并返回整个操作过程中计算的缺页处理结果。

<!-- src: P1169-10a -->
如果发生导致映射失败的错误，就释放 PTE 锁，必要时解锁页，再放下对该页的引用，

<!-- page: 1170 -->

<!-- src: P1170-01b -->
如有必要，对不同于该页的交换缓存页也执行同样操作，并在必要时放下对交换设备的引用，然后返回指定的缺页处理结果。

<!-- src: P1170-02 -->
这只是与函数成功路径上的清理相对应，同时考虑到错误路径尚未来得及自行完成这些操作。

<!-- src: P1170-03 -->
至此，对交换缺页机制的分析结束。内存换出之后，正是通过这一机制从交换空间将其换入；如果尚未成功换出，也可以直接从交换缓存取回。

<!-- src: P1170-04 -->
**注意** 如果某页在写出磁盘完成之前就从交换缓存中被取回，我们会通过 `swap_free()` 将其交换条目标记为空闲、可供其他换出操作重新使用，从而避免无谓占用交换空间。

<!-- src: P1170-05 -->
### 12.3.2 在交换缓存中查找页簇

<!-- src: P1170-06 -->
在 `do_swap_page()` 中，我们尝试通过 `lookup_swap_cache()` 在交换缓存中查找页；清单 12-39 展示了该函数，省略了本节范围之外的巨页逻辑。

<!-- src: P1170-07a -->
```c
319
320  /*
321   * Lookup a swap entry in the swap cache. A found page will be returned
322   * unlocked and with its refcount incremented - we rely on the kernel
323   * lock getting page table operations atomic even if we drop the page
324   * lock before returning.
325   */
326  struct page *lookup_swap_cache(swp_entry_t entry, struct vm_area_struct *vma,
327                                 unsigned long addr)
328  {
329          struct page *page;
330          struct swap_info_struct *si;
331
332          si = get_swap_device(entry);
333          if (!si)
334                  return NULL;
335          page = find_get_page(swap_address_space(entry), swp_offset(entry));
336          put_swap_device(si);
337
338          if (page) {
339                  bool vma_ra = swap_use_vma_readahead();
340                  bool readahead;
...
349                  readahead = TestClearPageReadahead(page);
350                  if (vma && vma_ra) {
351                          unsigned long ra_val;
352                          int win, hits;
```

<!-- page: 1171 -->

<!-- src: P1171-01b -->
```c
353
354                          ra_val = GET_SWAP_RA_VAL(vma);
355                          win = SWAP_RA_WIN(ra_val);
356                          hits = SWAP_RA_HITS(ra_val);
357                          if (readahead)
358                                  hits = min_t(int, hits + 1, SWAP_RA_HITS_MAX);
359                          atomic_long_set(&vma->swap_readahead_info,
360                                          SWAP_RA_VAL(addr, win, hits));
361                    }
362
363                  if (readahead) {
364                          count_vm_event(SWAP_RA_HIT);
365                          if (!vma || !vma_ra)
366                                  atomic_inc(&swapin_readahead_hits);
367                    }
368           }
369
370          return page;
371  }
```

<!-- src: P1171-02 -->
清单 12-39：`mm/swap_state.c`：`lookup_swap_cache()`。

<!-- src: P1171-03 -->
首先通过 `get_swap_device()` 固定交换设备；如果返回 `NULL`，表明无法固定设备，我们也返回 `NULL`，表示未能找到交换缓存条目。

<!-- src: P1171-04 -->
接着，利用交换器使用 `struct address_space` 对象这一事实，调用页缓存的 `find_get_page()` 函数；它最终会调用 `__filemap_get_folio()`（更多细节见第 9 章第 9.5.3 节的清单 9-49），在该 `struct address_space` 的可扩展数组中查找页。

<!-- src: P1171-05 -->
完成查找后，通过 `put_swap_device()` 放下对交换设备的引用。

<!-- src: P1171-06 -->
函数余下部分涉及交换预读，我们将在第 12.3.3 节详加讨论。它与页缓存的预读逻辑类似：将一批页簇读入交换缓存，并给其中的单个页设置 `PG_readahead` 标志。此后，从交换缓存取出那个页时，该标志表明应当触发对更多页簇的读取。

<!-- src: P1171-07 -->
但对于交换预读，我们并不立即执行进一步读取，而只是记录下一次从交换空间读取时应当读入更多页这一事实。

<!-- src: P1171-08 -->
交换预读所采用的方法是：每遇到一次 `PG_readahead` 标志，就增加要预读的页簇数。

<!-- src: P1171-09 -->
交换预读有两种算法：簇预读与 VMA 预读。前者读取连续的交换槽，后者读取连续的虚拟页。

<!-- page: 1172 -->

<!-- src: P1172-01 -->
簇预读的效率低于 VMA 预读，因为用户会在虚拟地址空间中顺序读取数据；不过，对于硬盘等转动式设备，它在磁盘访问方面更有效率。相较之下，对 SSD 而言，突发的小规模随机访问所造成的问题较轻。

<!-- src: P1172-02 -->
`swap_use_vma_readahead()` 决定使用哪种算法。它取决于一个可经 sysfs 调整、允许用户完全禁用交换预读的标志 `enable_vma_readahead`，以及基于转动式介质的交换文件数量 `nr_rotate_swap`；如果后者大于零，则禁用 VMA 预读。

<!-- src: P1172-03 -->
VMA 预读状态存储在 `struct vm_area_struct->swap_readahead_info` 中，可以用宏 `GET_SWAP_RA_VAL()` 取出（也可以用 `SWAP_RA_VAL()` 构造）。

<!-- src: P1172-04 -->
该状态值编码三个整数：窗口大小，可通过 `SWAP_RA_WIN()` 从预读值提取；命中设置了 `PG_readahead` 的页簇的次数，可通过 `SWAP_RA_HITS()` 取得；以及按基本页对齐的基地址，可通过 `SWAP_RA_ADDR()` 取得。

<!-- src: P1172-05 -->
注意，默认情况下，`GET_SWAP_RA_VAL()` 编码的命中次数为四，其余部分均为零，以便提供初始取回的页簇数量。

<!-- src: P1172-06 -->
我们将在第 12.3.3 节更详细地考察这一机制。回到清单 12-39 中的 `lookup_swap_cache()`：如果启用了 VMA 预读，并且查找到的页簇确实设置了 `PG_readahead` 标志，我们就增加命中次数（最高不超过 `SWAP_RA_HITS_MAX`），同时保留现有窗口大小并记录本次查找的地址。

<!-- src: P1172-07 -->
否则，如果未设置 `PG_readahead` 标志，就只是将地址值更新为刚刚查找的地址。

<!-- src: P1172-08 -->
如果未启用 VMA 预读（或者没有指定 VMA），我们就更新静态原子值 `swapin_readahead_hits`；簇预读算法会使用该值。

<!-- src: P1172-09 -->
最后，如果找到了页，就返回取回的页。

<!-- src: P1172-10 -->
### 12.3.3 从磁盘读取已换出的页簇

<!-- src: P1172-11 -->
直接从磁盘读取已换出的页时，使用 `swap_readpage()`；清单 12-40 展示了该函数，省略了本节范围之外的工作集、延迟记账、frontswap 逻辑及调试断言。

<!-- src: P1172-12a -->
```c
448  int swap_readpage(struct page *page, bool synchronous,
449                    struct swap_iocb **plug)
450  {
451          struct bio *bio;
452          int ret = 0;
453          struct swap_info_struct *sis = page_swap_info(page);
...
476          if (data_race(sis->flags & SWP_FS_OPS)) {
477                  swap_readpage_fs(page, plug);
478                  goto out;
```

<!-- page: 1173 -->

<!-- src: P1173-01b -->
```c
479           }
480
481          if (sis->flags & SWP_SYNCHRONOUS_IO) {
482                  ret = bdev_read_page(sis->bdev, swap_page_sector(page), page);
483                  if (!ret) {
484                          count_vm_event(PSWPIN);
485                          goto out;
486                    }
487           }
488
489          ret = 0;
490          bio = bio_alloc(sis->bdev, 1, REQ_OP_READ, GFP_KERNEL);
491          bio->bi_iter.bi_sector = swap_page_sector(page);
492          bio->bi_end_io = end_swap_bio_read;
493          bio_add_page(bio, page, thp_size(page), 0);
494           /*
495           * Keep this task valid during swap readpage because the oom killer may
496           * attempt to access it in the page fault retry time check.
497            */
498          if (synchronous) {
499                  get_task_struct(current);
500                  bio->bi_private = current;
501           }
502          count_vm_event(PSWPIN);
503          bio_get(bio);
504          submit_bio(bio);
505          while (synchronous) {
506                  set_current_state(TASK_UNINTERRUPTIBLE);
507                  if (!READ_ONCE(bio->bi_private))
508                          break;
509
510                  blk_io_schedule();
511           }
512          __set_current_state(TASK_RUNNING);
513          bio_put(bio);
514
515  out:
...
519          return ret;
520  }
```

<!-- src: P1173-02 -->
清单 12-40：`mm/page_io.c`：`swap_readpage()`。

<!-- src: P1173-03 -->
与 `__swap_writepage()` 类似，我们不会深入分析 `swap_readpage()` 的实现，因为它在一定程度上更属于文件 I/O 逻辑，而非内存管理。

<!-- page: 1174 -->

<!-- src: P1174-01 -->
首先检查交换设备是否设置 `SWP_FS_OPS`；该标志表示交换操作应经过文件系统。此时，我们把操作交由 `swap_readpage_fs()` 处理。为简洁起见，这里不详述该函数。

<!-- src: P1174-02 -->
如果交换设备通过 `SWP_SYNCHRONOUS_IO` 标志表明顺序访问数据效率更高，我们就通过 `bdev_read_page()` 直接读取该页。

<!-- src: P1174-03 -->
随后，我们构造一个 `struct bio` 对象（详见第 9 章第 9.10.5 节），并通过 `submit_bio()` 将其提交给块设备。

<!-- src: P1174-04 -->
如果指定了 `synchronous` 参数，在等待 I/O 完成时，就通过 `blk_io_schedule()` 使任务进入不可中断的睡眠状态。

<!-- src: P1174-05 -->
总的来说，此函数最终调用块 I/O 层，以异步方式从磁盘读取数据；设置 `synchronous` 时则以同步方式读取。

<!-- src: P1174-06 -->
执行由 `do_swap_page()` 发起的预读时，会调用 `swapin_readahead()`。清单 12-41 展示了该函数。

<!-- src: P1174-07 -->
```c
835  /**
836   * swapin_readahead - swap in pages in hope we need them soon
837   * @entry: swap entry of this memory
838   * @gfp_mask: memory allocation flags
839   * @vmf: fault information
840   *
841   * Returns the struct page for entry and addr, after queueing swapin.
842   *
843   * It's a main entry function for swap readahead. By the configuration,
844   * it will read ahead blocks by cluster-based(ie, physical disk based)
845   * or vma-based(ie, virtual address based on faulty address) readahead.
846   */
847  struct page *swapin_readahead(swp_entry_t entry, gfp_t gfp_mask,
848                                  struct vm_fault *vmf)
849  {
850          return swap_use_vma_readahead() ?
851                          swap_vma_readahead(entry, gfp_mask, vmf) :
852                          swap_cluster_readahead(entry, gfp_mask, vmf);
853  }
```

<!-- src: P1174-08 -->
清单 12-41：`mm/swap_state.c`：`swapin_readahead()`。

<!-- src: P1174-09 -->
`swapin_readahead()` 使用 `swap_use_vma_readahead()`（见第 12.3.2 节）来确定是通过 `swap_cluster_readhead()`（见清单 ??）执行簇预读（第 12.3.4 节将介绍），还是通过 `swap_vma_readahead()`（见清单 12-48）执行 VMA 预读（第 12.3.5 节将介绍）。

<!-- src: P1174-10 -->
辅助函数 `read_swap_cache_async()` 用于分配一个页，将它读入交换缓存，然后从磁盘把换出的数据读入该页；读取也可以选择同步进行。清单 12-42 展示了它。

<!-- src: P1174-11a -->
```c
507  /*
```

<!-- page: 1175 -->

<!-- src: P1175-01b -->
```c
508   * Locate a page of swap in physical memory, reserving swap cache space
509   * and reading the disk if it is not already cached.
510   * A failure return means that either the page allocation failed or that
511   * the swap entry is no longer in use.
512   */
513  struct page *read_swap_cache_async(swp_entry_t entry, gfp_t gfp_mask,
514                                     struct vm_area_struct *vma,
515                                     unsigned long addr, bool do_poll,
516                                     struct swap_iocb **plug)
517  {
518          bool page_was_allocated;
519          struct page *retpage = __read_swap_cache_async(entry, gfp_mask,
520                          vma, addr, &page_was_allocated);
521
522          if (page_was_allocated)
523                  swap_readpage(retpage, do_poll, plug);
524
525          return retpage;
526  }
```

<!-- src: P1175-02 -->
清单 12-42：`mm/swap-state.c`：`read_swap_cache_async()`。

<!-- src: P1175-03 -->
归根结底，`read_swap_cache_async()` 是对 `__read_swap_cache_async()` 的封装；清单 12-43 将展示后者。

<!-- src: P1175-04 -->
它分配一个页并将其加入交换缓存。如果成功，就通过 `swap_readpage()` 把磁盘数据读入该页；清单 12-40 已介绍过此函数。

<!-- src: P1175-05 -->
清单 12-43 展示了 `__read_swap_cache_async()`，其中省略了本节范围之外的工作集及 cgroup 逻辑。

<!-- src: P1175-06a -->
```c
409  struct page *__read_swap_cache_async(swp_entry_t entry, gfp_t gfp_mask,
410                          struct vm_area_struct *vma, unsigned long addr,
411                          bool *new_page_allocated)
412  {
413          struct swap_info_struct *si;
414          struct page *page;
...
417          *new_page_allocated = false;
418
419          for (;;) {
420                  int err;
421                    /*
422                   * First check the swap cache.  Since this is normally
423                   * called after lookup_swap_cache() failed, re-calling
424                   * that would confuse statistics.
425                     */
426                  si = get_swap_device(entry);
427                  if (!si)
428                          return NULL;
```

<!-- page: 1176 -->

<!-- src: P1176-01b -->
```c
429                  page = find_get_page(swap_address_space(entry),
430                                       swp_offset(entry));
431                  put_swap_device(si);
432                  if (page)
433                          return page;
434
435                    /*
436                   * Just skip read ahead for unused swap slot.
437                   * During swap_off when swap_slot_cache is disabled,
438                   * we have to handle the race between putting
439                   * swap entry in swap cache and marking swap slot
440                   * as SWAP_HAS_CACHE.  That's done in later part of code or
441                   * else swap_off will be aborted if we return NULL.
442                     */
443                  if (!__swp_swapcount(entry) && swap_slot_cache_enabled)
444                          return NULL;
445
446                    /*
447                   * Get a new page to read into from swap.  Allocate it now,
448                   * before marking swap_map SWAP_HAS_CACHE, when -EEXIST will
449                   * cause any racers to loop around until we add it to cache.
450                     */
451                  page = alloc_page_vma(gfp_mask, vma, addr);
452                  if (!page)
453                          return NULL;
454
455                    /*
456                   * Swap entry may have been freed since our caller observed it.
457                     */
458                  err = swapcache_prepare(entry);
459                  if (!err)
460                          break;
461
462                  put_page(page);
463                  if (err != -EEXIST)
464                          return NULL;
465
466                    /*
467                   * We might race against __delete_from_swap_cache(), and
468                   * stumble across a swap_map entry whose SWAP_HAS_CACHE
469                   * has not yet been cleared.  Or race against another
470                   * __read_swap_cache_async(), which has set SWAP_HAS_CACHE
471                   * in swap_map, but not yet added its page to swap cache.
472                     */
473                  schedule_timeout_uninterruptible(1);
474           }
```

<!-- page: 1177 -->

<!-- src: P1177-01b -->
```c
475
476           /*
477           * The swap entry is ours to swap in. Prepare the new page.
478            */
479
480          __SetPageLocked(page);
481          __SetPageSwapBacked(page);
...
486          /* May fail (-ENOMEM) if XArray node allocation failed. */
487          if (add_to_swap_cache(page, entry, gfp_mask & GFP_RECLAIM_MASK, &shadow))
488                  goto fail_unlock;
...
495          /* Caller will initiate read into locked page */
496          lru_cache_add(page);
497          *new_page_allocated = true;
498          return page;
499
500  fail_unlock:
501          put_swap_page(page, entry);
502          unlock_page(page);
503          put_page(page);
504          return NULL;
505  }
```

<!-- src: P1177-02 -->
清单 12-43：`mm/swap-state.c`：`__read_swap_cache_async()`。

<!-- src: P1177-03 -->
在 `__read_swap_cache_async()` 中，我们立即进入循环。这是因为本操作可能与其他交换操作竞争，而发生竞争时需要重试。

<!-- src: P1177-04 -->
首先，使用 `find_get_page()` 查询交换缓存，查看页是否已经存在。该函数最终会调用 `__filemap_get_folio()`（更多细节见第 9 章第 9.5.3 节的清单 9-49）。这里再次利用了以 `struct address_space` 对象维护交换缓存这一事实，因此能够复用页缓存的功能。

<!-- src: P1177-05 -->
查询期间，使用 `get_swap_device()` 确保交换设备处于被固定状态；如果设备已变为不可用，就退出。

<!-- src: P1177-06 -->
如果页已存在于交换缓存，就返回它。否则，必须按照被要求读取的 `entry` 中所编码的 `swp_entry_t` 值所指定的位置，将一个页加入交换缓存。

<!-- src: P1177-07 -->
如果发现该位置没有换出的内容，就在启用交换槽缓存时跳过预读。前面的注释指出了一种竞态：当它被禁用时，不能这样做。

<!-- src: P1177-08 -->
随后通过 `alloc_page_vma()` 分配一个页，以便将其加入交换空间（关于物理页分配，见第 2 章）；如果无法分配，就返回 `NULL`。

<!-- page: 1178 -->

<!-- src: P1178-01 -->
调用 `swapcache_prepare()`，执行针对交换文件的逻辑，为把该条目加入交换缓存做准备。由于交换文件实现细节不在本节范围内（它更接近文件系统代码而非内存管理），这里不深入讨论。不过需要注意，这一步可能出错，尤其是交换条目在我们操作期间被释放时。

<!-- src: P1178-02 -->
如果没有出错，就跳出循环。如果确实出错，则先递减引用计数以释放该页，再判断错误是否确为条目在此期间被释放（由 `EEXIST` 表示）：如果不是，就返回 `NULL` 并退出；否则，等待片刻、重新循环并再次尝试。

<!-- src: P1178-03 -->
退出循环后，就可以准备该文件并将其加入交换缓存。我们将页标记为已锁定、具有交换后备（在别处从磁盘向它读入数据之前，它会一直保持锁定），然后通过 `add_to_swap_cache()` 将其加入交换缓存（见清单 12-22）。

<!-- src: P1178-04 -->
如果失败，就释放相关状态并返回错误；否则，通过 `lru_cache_add()` 将页加入适当的 LRU 链表（关于 LRU 链表，见第 11 章第 11.2 节）。后者最终调用 `folio_add_lru()`（亦见第 11 章清单 11-88）。

<!-- src: P1178-05 -->
### 12.3.4 交换簇预读

<!-- src: P1178-06 -->
交换簇预读是一种简单的预读方法。它使用静态原子值 `swapin_readahead_hits`，记录从交换缓存查找页时遇到 `PG_readahead` 标志的次数。预读逻辑读入一定数量的页之后，会在判定再装入一批页比较有效时设置该标志。

<!-- src: P1178-07 -->
该值随后用于确定每一批还要预读多少页。

<!-- src: P1178-08 -->
簇预读由 `swap_cluster_readhead()` 实现；清单 ?? 展示了该函数，其中省略了本节范围之外的块设备插塞逻辑。

<!-- src: P1178-09a -->
```c
589  /**
590   * swap_cluster_readahead - swap in pages in hope we need them soon
591   * @entry: swap entry of this memory
592   * @gfp_mask: memory allocation flags
593   * @vmf: fault information
594   *
595   * Returns the struct page for entry and addr, after queueing swapin.
596   *
597   * Primitive swap readahead code. We simply read an aligned block of
598   * (1 << page_cluster) entries in the swap area. This method is chosen
599   * because it doesn't cost us any seek time.  We also make sure to queue
600   * the 'original' request together with the readahead ones...
601   *
602   * This has been extended to use the NUMA policies from the mm triggering
603   * the readahead.
```

<!-- page: 1179 -->

<!-- src: P1179-01b -->
```c
604   *
605   * Caller must hold read mmap_lock if vmf->vma is not NULL.
606   */
607  struct page *swap_cluster_readahead(swp_entry_t entry, gfp_t gfp_mask,
608                                  struct vm_fault *vmf)
609  {
610          struct page *page;
611          unsigned long entry_offset = swp_offset(entry);
612          unsigned long offset = entry_offset;
613          unsigned long start_offset, end_offset;
614          unsigned long mask;
615          struct swap_info_struct *si = swp_swap_info(entry);
...
618          bool do_poll = true, page_allocated;
619          struct vm_area_struct *vma = vmf->vma;
620          unsigned long addr = vmf->address;
621
622          mask = swapin_nr_pages(offset) - 1;
623          if (!mask)
624                  goto skip;
625
626          do_poll = false;
627          /* Read a page_cluster sized and aligned cluster around offset. */
628          start_offset = offset & ~mask;
629          end_offset = offset | mask;
630          if (!start_offset)      /* First page is swap header. */
631                    start_offset++;
632          if (end_offset >= si->max)
633                  end_offset = si->max - 1;
...
636          for (offset = start_offset; offset <= end_offset ; offset++) {
637                  /* Ok, do the async read-ahead now */
638                  page = __read_swap_cache_async(
639                          swp_entry(swp_type(entry), offset),
640                          gfp_mask, vma, addr, &page_allocated);
641                  if (!page)
642                          continue;
643                  if (page_allocated) {
644                          swap_readpage(page, false, &splug);
645                          if (offset != entry_offset) {
646                                  SetPageReadahead(page);
647                                  count_vm_event(SWAP_RA);
648                            }
649                    }
650                  put_page(page);
651           }
...
```

<!-- page: 1180 -->

<!-- src: P1180-01b -->
```c
655          lru_add_drain();        /* Push any new pages onto the LRU now */
656  skip:
...
658          return read_swap_cache_async(entry, gfp_mask, vma, addr, do_poll, NULL);
659  }
```

<!-- src: P1180-02 -->
清单 12-44：`mm/swap_state.c`：`swap_cluster_readhead()`。

<!-- src: P1180-03 -->
`swap_cluster_readhead()` 的方法很简单：使用 `swapin_readahead_hits` 确定要从连续交换槽预读多少页，然后读入这些页。

<!-- src: P1180-04 -->
通过 `swapin_nr_pages()` 确定页数；下文清单 12-45 将介绍该函数。

<!-- src: P1180-05 -->
返回值是二的幂，因此减一便得到一个位掩码。借助它可以计算起始与结束偏移，描述一个按簇大小对齐、长度等于该簇大小的范围。

<!-- src: P1180-06 -->
交换文件的第一个页（索引为零）是元数据头部，因此若起始偏移经掩码运算后为零，就将其向后移一页；同时按交换文件大小限制结束偏移。

<!-- src: P1180-07 -->
随后遍历各个条目，通过 `__read_swap_cache_async()`（见清单 12-43）分配一个新页以从磁盘读取，并将其加入交换缓存。如果分配成功，则通过 `swap_readpage()`（见清单 12-40）启动从磁盘向该内存页的读取。

<!-- src: P1180-08 -->
对于不是第一个的每个页，都设置 `PG_readahead` 标志，以使 `lookup_swap_cache()`（见清单 12-39）增加 `swapin_readahead_hits`。

<!-- src: P1180-09 -->
每次循环之后，我们放下所增加的页引用；接着通过 `lru_add_drain()` 强制执行所有批量操作，把页放入 LRU 链表（关于 LRU 链表，见第 11 章第 11.2 节；关于该函数，见第 11 章第 11.7.12 节的清单 11-110）。最后，通过 `read_swap_cache_async()` 确保触发预读的页也被读入；第 12.3.3 节的清单 12-42 已介绍此函数。

<!-- src: P1180-10 -->
清单 12-45 展示了 `swapin_nr_pages()`。

<!-- src: P1180-11a -->
```c
568  static unsigned long swapin_nr_pages(unsigned long offset)
569  {
570          static unsigned long prev_offset;
571          unsigned int hits, pages, max_pages;
572          static atomic_t last_readahead_pages;
573
574          max_pages = 1 << READ_ONCE(page_cluster);
575          if (max_pages <= 1)
576                  return 1;
577
578          hits = atomic_xchg(&swapin_readahead_hits, 0);
579          pages = __swapin_nr_pages(READ_ONCE(prev_offset), offset, hits,
580                                        max_pages,
581                                    atomic_read(&last_readahead_pages));
```

<!-- page: 1181 -->

<!-- src: P1181-01b -->
```c
582          if (!hits)
583                  WRITE_ONCE(prev_offset, offset);
584          atomic_set(&last_readahead_pages, pages);
585
586          return pages;
587  }
```

<!-- src: P1181-02 -->
清单 12-45：`mm/swap_state.c`：`swapin_nr_pages()`。

<!-- src: P1181-03 -->
`swapin_nr_pages()` 使用若干静态变量作为参数。第一个是 `page_cluster`，它决定簇预读模式下最多预读多少页，并以二的幂表示。

<!-- src: P1181-04 -->
`page_cluster` 在内核生命周期早期由 `swap_setup()` 设置；清单 12-46 展示了该函数。

<!-- src: P1181-05 -->
```c
1068 /*
1069   * Perform any setup for the swap system
1070   */
1071 void __init swap_setup(void)
1072 {
1073          unsigned long megs = totalram_pages() >> (20 - PAGE_SHIFT);
1074
1075          /* Use a smaller cluster for small-memory machines */
1076          if (megs < 16)
1077                  page_cluster = 2;
1078           else
1079                  page_cluster = 3;
1080           /*
1081           * Right now other parts of the system means that we
1082           * _really_ don't want to cluster much more
1083            */
1084 }
```

<!-- src: P1181-06 -->
清单 12-46：`mm/swap.c`：`swap_setup()`。

<!-- src: P1181-07 -->
`swap_setup()` 根据系统可用内存设置 `page_cluster` 中的预读页数的二次幂指数：内存为 16 兆字节或更少时设为二，超过时设为三，以便在低内存设备上节省内存。

<!-- src: P1181-08 -->
这意味着内存极少的系统最多预读 4 页，其他系统最多预读 8 页。

<!-- src: P1181-09 -->
注意，也可以通过 sysctl 可调参数 `vm.page-cluster` 更新这个值，自行控制簇预读。

<!-- src: P1181-10 -->
**注意** VMA 预读也会使用这个值来确定最多预读多少页；第 12.3.5 节的 `swap_ra_info()` 将展示其用法。

<!-- src: P1181-11 -->
回到 `swapin_nr_pages()` 和清单 12-45：如果用户将 `page_cluster` 设为零，就返回一，表示实际上不执行预读。

<!-- page: 1182 -->

<!-- src: P1182-01 -->
处理完这个边界情况后，我们原子地把 `swapin_readahead_hits` 与零交换，从而重置该值并取得此前命中带有 `PG_readahead` 标志的页的次数（对于交换簇预读，也就是先前预读的全部页）。

<!-- src: P1182-02 -->
如果先前未设置，`swapin_readahead_hits` 默认值为四，以确保第一次簇预读一次读入数量合理的一批页。

<!-- src: P1182-03 -->
函数作用域内的静态变量 `prev_offset` 用于记录没有命中时上一次遇到的交换文件偏移；它应当相当于某个预读范围的起点。

<!-- src: P1182-04 -->
同样，函数作用域内的静态变量 `last_readahead_pages` 记录上一次算出的应预读页数。

<!-- src: P1182-05 -->
有了这些值，就将其中上次记录的值，以及当前偏移、命中次数和最多可预读页数传给 `__swapin_nr_pages()`（见清单 12-47），由它承担确定预读页数的主要工作。

<!-- src: P1182-06a -->
```c
528  static unsigned int __swapin_nr_pages(unsigned long prev_offset,
529                                        unsigned long offset,
530                                        int hits,
531                                        int max_pages,
532                                        int prev_win)
533  {
534          unsigned int pages, last_ra;
535
536           /*
537           * This heuristic has been found to work well on both sequential and
538           * random loads, swapping to hard disk or to SSD: please don't ask
539           * what the "+ 2" means, it just happens to work well, that's all.
540            */
541          pages = hits + 2;
542          if (pages == 2) {
543                    /*
544                   * We can have no readahead hits to judge by: but must not get
545                   * stuck here forever, so check for an adjacent offset instead
546                   * (and don't even bother to check whether swap type is same).
547                     */
548                  if (offset != prev_offset + 1 && offset != prev_offset - 1)
549                          pages = 1;
550          } else {
551                  unsigned int roundup = 4;
552                  while (roundup < pages)
553                          roundup <<= 1;
554                  pages = roundup;
555           }
556
557          if (pages > max_pages)
558                  pages = max_pages;
```

<!-- page: 1183 -->

<!-- src: P1183-01b -->
```c
559
560          /* Don't shrink readahead too fast */
561          last_ra = prev_win / 2;
562          if (pages < last_ra)
563                  pages = last_ra;
564
565          return pages;
566  }
```

<!-- src: P1183-02 -->
清单 12-47：`mm/swap_state.c`：`__swapin_nr_pages()`。

<!-- src: P1183-03 -->
**注意** 交换 VMA 预读也用该函数确定预读页数；见清单 12-50 中的 `swap_ra_info()` 及第 ?? 节的相关说明。

<!-- src: P1183-04 -->
`__swapin_nr_pages()` 与内核的许多其他部分一样，高度依赖启发式规则，并针对实际工作负载调校。

<!-- src: P1183-05 -->
首先确定一个基准页数：已遇到的预读命中次数（因为如果已经读取了先前预读范围中的若干页，继续预读就很可能有益），再加上至少两页。

<!-- src: P1183-06 -->
如果页数仅为二，说明没有发生命中，此时需要判断是否应当预读：检查当前偏移是否紧邻上一个未发生命中时的偏移。

<!-- src: P1183-07 -->
若相邻，就表明可能正在顺序读取，因此适合继续预读；否则将 `pages` 重置为一。

<!-- src: P1183-08 -->
如果已有命中，就向上取整到至少四页，此后按二的幂增长。如果超过允许的最多页数，就将其限制在该上限。

<!-- src: P1183-09 -->
最后，`swapin_nr_pages()`（见清单 12-45）会将 `last_readahead_pages` 作为参数 `prev_win` 传入；它表示上一次确定的簇预读页数。

<!-- src: P1183-10 -->
我们确保预读窗口每次缩小时最多减半，以免预读规模下降过快。

<!-- src: P1183-11 -->
**注意** 我们不考虑这些偏移属于哪个交换文件（也称交换类型，即交换文件的索引），因此不可避免地可能算错。既然这一切只是为提高交换读取性能而采用的启发式方法，设计上选择保持简单，认为它比避免这类误算更重要。

<!-- src: P1183-12 -->
### 12.3.5 交换 VMA 预读

<!-- src: P1183-13a -->
当 `swapin_readahead()`（见清单 12-41）按照 `swap_use_vma_readahead()` 的判定（该函数见第 12.3.2 节）调用 VMA 交换预读时，

<!-- page: 1184 -->

<!-- src: P1184-01b -->
会调用 `swap_vma_readahead()`；清单 12-48 展示了该函数，省略了本节范围之外的块设备插塞逻辑。

<!-- src: P1184-02a -->
```c
771  /**
772   * swap_vma_readahead - swap in pages in hope we need them soon
773   * @fentry: swap entry of this memory
774   * @gfp_mask: memory allocation flags
775   * @vmf: fault information
776   *
777   * Returns the struct page for entry and addr, after queueing swapin.
778   *
779   * Primitive swap readahead code. We simply read in a few pages whose
780   * virtual addresses are around the fault address in the same vma.
781   *
782   * Caller must hold read mmap_lock if vmf->vma is not NULL.
783   *
784   */
785  static struct page *swap_vma_readahead(swp_entry_t fentry, gfp_t gfp_mask,
786                                         struct vm_fault *vmf)
787  {
...
790          struct vm_area_struct *vma = vmf->vma;
791          struct page *page;
792          pte_t *pte, pentry;
793          swp_entry_t entry;
794          unsigned int i;
795          bool page_allocated;
796          struct vma_swap_readahead ra_info = {
797                  .win = 1,
798           };
799
800          swap_ra_info(vmf, &ra_info);
801          if (ra_info.win == 1)
802                  goto skip;
...
805          for (i = 0, pte = ra_info.ptes; i < ra_info.nr_pte;
806               i++, pte++) {
807                  pentry = *pte;
808                  if (!is_swap_pte(pentry))
809                          continue;
810                  entry = pte_to_swp_entry(pentry);
811                  if (unlikely(non_swap_entry(entry)))
812                          continue;
813                  page = __read_swap_cache_async(entry, gfp_mask, vma,
814                                                 vmf->address, &page_allocated);
815                  if (!page)
816                          continue;
817                  if (page_allocated) {
```

<!-- page: 1185 -->

<!-- src: P1185-01b -->
```c
818                          swap_readpage(page, false, &splug);
819                          if (i != ra_info.offset) {
820                                  SetPageReadahead(page);
821                                  count_vm_event(SWAP_RA);
822                            }
823                    }
824                  put_page(page);
825           }
...
828          lru_add_drain();
829  skip:
...
831          return read_swap_cache_async(fentry, gfp_mask, vma, vmf->address,
832                                       ra_info.win == 1, NULL);
833  }
```

<!-- src: P1185-02 -->
清单 12-48：`mm/swap_state.c`：`swap_vma_readahead()`。

<!-- src: P1185-03 -->
首先建立一个 `struct vma_swap_readahead` 状态对象，在整个操作中传递状态。清单 12-49 展示了该结构（假定使用 64 位体系结构）。

<!-- src: P1185-04 -->
```c
337  struct vma_swap_readahead {
338          unsigned short win;
339          unsigned short offset;
340          unsigned short nr_pte;
...
342          pte_t *ptes;
...
346  };
```

<!-- src: P1185-05 -->
清单 12-49：`include/linux/swap.h`：`struct vma_swap_readahead`。

<!-- src: P1185-06 -->
该结构记录执行回收的页窗口、首次读入的交换条目偏移，以及打算对其交换条目执行预读的 PTE 数量；它还保存一个指针，指向包含待预读 PTE 的 PTE 页表中第一个 PTE 条目（实际上可以把该页表当作数组）。

<!-- src: P1185-07 -->
在 `swap_ra_info()` 中建立这一状态；该函数包含决定预读如何进行的核心逻辑，清单 12-50 将展示它。

<!-- src: P1185-08 -->
状态建立后，先检查窗口是否只有一个条目；如果是，就无需预读，跳至函数结尾。

<!-- src: P1185-09 -->
否则，遍历 PTE，跳过不是交换 PTE 的条目，以及虽具有交换条目的一些特征却并不指向交换空间的非交换条目（例如迁移条目；其细节超出本书范围）。

<!-- page: 1186 -->

<!-- src: P1186-01 -->
**注意** 我们把 PTE 复制到 `pentry`，因为没有持有 PTE 锁，循环期间它们可能被取消映射或以其他方式修改。

<!-- src: P1186-02 -->
随后通过 `__read_swap_cache_async()`（见清单 12-43）读取该条目对应的页；如果失败，就继续处理下一个条目。

<!-- src: P1186-03 -->
如果成功，就通过 `swap_readpage()`（见清单 12-40）把磁盘数据读入该交换条目对应的页。

<!-- src: P1186-04 -->
如果当前偏移不是请求读取的交换条目的偏移，也就是说，它对应正在预读的交换条目，就为这些页设置 `PG_readahead`，以便稍后从中读取时，`lookup_swap_cache()` 更新 VMA 交换预读状态（见清单 12-39）。

<!-- src: P1186-05 -->
然后放下页引用。循环结束后，通过 `lru_add_drain()` 强制执行所有批量操作，把页加入 LRU 链表（关于 LRU 链表，见第 11 章第 11.2 节；关于该函数，见第 11 章第 11.7.12 节的清单 11-110）。最后，即使跳过了预读，也要使用 `read_swap_cache_async()` 确保读入最初请求的交换条目（见第 12.3.3 节的清单 12-42）。

<!-- src: P1186-06 -->
如果跳过预读，就同步运行该函数。

<!-- src: P1186-07 -->
`swap_ra_info()` 填充 `struct vma_swap_readahead` 状态对象，同时也实现了交换 VMA 预读的逻辑。清单 12-50 展示了该函数（假定为 x86-64 体系结构）。

<!-- src: P1186-08a -->
```c
709  static void swap_ra_info(struct vm_fault *vmf,
710                          struct vma_swap_readahead *ra_info)
711  {
712          struct vm_area_struct *vma = vmf->vma;
713          unsigned long ra_val;
714          unsigned long faddr, pfn, fpfn;
715          unsigned long start, end;
716          pte_t *pte, *orig_pte;
717          unsigned int max_win, hits, prev_win, win, left;
...
722          max_win = 1 << min_t(unsigned int, READ_ONCE(page_cluster),
723                               SWAP_RA_ORDER_CEILING);
724          if (max_win == 1) {
725                  ra_info->win = 1;
726                  return;
727           }
728
729          faddr = vmf->address;
730          orig_pte = pte = pte_offset_map(vmf->pmd, faddr);
731
732          fpfn = PFN_DOWN(faddr);
733          ra_val = GET_SWAP_RA_VAL(vma);
734          pfn = PFN_DOWN(SWAP_RA_ADDR(ra_val));
735          prev_win = SWAP_RA_WIN(ra_val);
```

<!-- page: 1187 -->

<!-- src: P1187-01b -->
```c
736          hits = SWAP_RA_HITS(ra_val);
737          ra_info->win = win = __swapin_nr_pages(pfn, fpfn, hits,
738                                                 max_win, prev_win);
739          atomic_long_set(&vma->swap_readahead_info,
740                          SWAP_RA_VAL(faddr, win, 0));
741
742          if (win == 1) {
...
744                  return;
745           }
...
748          if (fpfn == pfn + 1)
749                  swap_ra_clamp_pfn(vma, faddr, fpfn, fpfn + win, &start, &end);
750          else if (pfn == fpfn + 1)
751                  swap_ra_clamp_pfn(vma, faddr, fpfn - win + 1, fpfn + 1,
752                                    &start, &end);
753          else {
754                  left = (win - 1) / 2;
755                  swap_ra_clamp_pfn(vma, faddr, fpfn - left, fpfn + win - left,
756                                    &start, &end);
757           }
758          ra_info->nr_pte = end - start;
759          ra_info->offset = fpfn - start;
760          pte -= ra_info->offset;
...
762          ra_info->ptes = pte;
...
769  }
```

<!-- src: P1187-02 -->
清单 12-50：`mm/swap_state.c`：`swap_ra_info()`。

<!-- src: P1187-03 -->
在 `swap_ra_info()` 中，我们与交换簇预读一样，用静态变量 `page_cluster` 确定最多预读多少页（见第 12.3.4 节）。

<!-- src: P1187-04 -->
**注意** 在交换 VMA 预读中，窗口大小还受二的幂数值 `SWAP_RA_ORDER_CEILING` 的限制；该值硬编码为五，因此上限为 32 页。

<!-- src: P1187-05 -->
这个值称为可能执行预读的最大窗口。如果它等于一，就不会预读；只需将 `struct vma_swap_readahead->win` 设为一并退出，以表明这一点。

<!-- src: P1187-06 -->
此时，由于考察的是一系列连续的虚拟地址，我们必须读取每个映射的 PTE，才能取得其中存储的 `swp_entry_t` 值。

<!-- src: P1187-07 -->
为了高效完成此事，我们利用当前处于缺页处理路径这一条件：因此可以访问描述该缺页的 `struct vm_fault` 对象（关于缺页处理的一般过程，见第 6 章），并从中取得缺页地址的 PTE。

<!-- page: 1188 -->

<!-- src: P1188-01 -->
把 `faddr` 设为缺页地址，并将 `orig_pte` 与 `pte` 都设为触发缺页的 PTE。

<!-- src: P1188-02 -->
为避免代价高昂的页表遍历，我们将范围限制在从触发缺页的 PTE 开始的 PTE 页表剩余部分。相关逻辑位于后面的代码中：首先通过 `PFN_DOWN()` 取得包含缺页地址所在页的虚拟 PFN，并存入 `fpfn`。关于物理地址和页框号（PFN），详见第 2 章；从本质上讲，PFN 是地址除以页大小的结果，也就是说，如果把内存视为由基本页构成的数组，它就是该数组的索引。

<!-- src: P1188-03 -->
这里称为“虚拟”PFN，是因为 PFN 通常指物理地址的页偏移，而本例只是将相同概念用于虚拟缺页地址。

<!-- src: P1188-04 -->
通过 `GET_SWAP_RA_VAL()` 取出编码于 `struct vm_area_struct`（VMA）中的交换 VMA 预读状态（存于 `struct vm_area_struct->swap_readahead_info`），从中得到上一次交换缓存查找的状态。预读命中次数由 `lookup_swap_cache()`（见清单 12-39）在交换缓存查找时写入；上次缺页地址和窗口大小则由本函数稍后在代码中写入。

<!-- src: P1188-05 -->
据此取得上次取回地址的虚拟 PFN，存入 `pfn`；上一个窗口大小，即上次确定的预读页数，存入 `prev_win`；命中次数存入 `hits`。

<!-- src: P1188-06 -->
这里复用交换簇预读逻辑也使用的 `__swapin_nr_pages()` 函数（见清单 12-47）。

<!-- src: P1188-07 -->
关键区别之一是：这里用虚拟 PFN 偏移而非交换空间内的偏移来衡量从交换空间读入的页之间的距离。因此，把 `pfn` 作为 `prev_offset`、`fpfn` 作为 `offset` 传入。

<!-- src: P1188-08 -->
确定预读页数后，相应更新 `struct vma_swap_readahead->win` 字段和局部变量 `win`。

<!-- src: P1188-09 -->
确定这些值后，将命中次数重置为零，并更新 `struct vm_area_struct->swap_readahead_info` 中的 VMA 交换预读状态，使它记录缺页地址和已确定的窗口大小，供下一次预读时作为先前值使用。此值通过 `SWAP_RA_VAL()` 构造。

<!-- src: P1188-10 -->
如果在此阶段再次确定窗口大小为一，表示不应预读，因此退出。

<!-- src: P1188-11 -->
否则，必须确保只检查当前页表中的 PTE，不越过其边界。为此使用 `swap_ra_clamp_pfn()`，清单 12-51 将展示该函数。

<!-- src: P1188-12 -->
该函数的参数包括 VMA、缺页地址、拟预读范围最左侧与最右侧的 PFN，以及用于输出所确定预读范围起点和终点的参数。

<!-- src: P1188-13 -->
这里考虑三种情况：

<!-- page: 1189 -->

<!-- src: P1189-01 -->
- **向前顺序访问**：交换内容沿连续页向前触发缺页，因此从 `fpfn` 开始预读，直至窗口的结束位置 `fpfn + win`（不含该位置）。

<!-- src: P1189-02 -->
- **向后顺序访问**：交换内容沿连续页向后触发缺页，因此在 `fpn - win + 1` 与 `fpfn + 1` 之间预读，范围包含触发缺页的页。

<!-- src: P1189-03 -->
- **随机访问**：交换内容按其他访问模式触发缺页，因此将范围分置于缺页地址两侧，一半页在它之前，另一半在它之后。

<!-- src: P1189-04 -->
确定起止虚拟 PFN 后，可以用它们算出 `swap_vma_readahead()` 要遍历的 PFN 数量，即 `end - start`，并将结果存入 `struct vma_swap_readahead->nr_pte`。

<!-- src: P1189-05 -->
同样，触发缺页的 PFN 相对范围起点的偏移，就是 `fpfn` 与 `start` 之间的页数，因此将其填入 `struct vma_swap_readahead->offset`。

<!-- src: P1189-06 -->
将 `pte` 按这个偏移向前移动，再赋给 `struct vma_swap_readahead->pte`，作为 `swap_vma_readahead()` 检查的 PTE 页表中的第一个 PTE 条目。

<!-- src: P1189-07 -->
清单 12-51 展示了关键函数 `swap_ra_clamp_pfn()`。

<!-- src: P1189-08 -->
```c
696  static inline void swap_ra_clamp_pfn(struct vm_area_struct *vma,
697                                       unsigned long faddr,
698                                       unsigned long lpfn,
699                                       unsigned long rpfn,
700                                       unsigned long *start,
701                                       unsigned long *end)
702  {
703          *start = max3(lpfn, PFN_DOWN(vma->vm_start),
704                        PFN_DOWN(faddr & PMD_MASK));
705          *end = min3(rpfn, PFN_DOWN(vma->vm_end),
706                      PFN_DOWN((faddr & PMD_MASK) + PMD_SIZE));
707  }
```

<!-- src: P1189-09 -->
清单 12-51：`mm/swap_state.c`：`swap_ra_clamp_pfn()`。

<!-- src: P1189-10 -->
`swap_ra_clamp_pfn()` 确定起止虚拟 PFN：原则上分别等于 `lpfn` 和 `rpfn`，但会按 VMA 的起止边界及包含映射 `lpfn` 与 `rpfn` 所对应页的 PTE 条目的 PTE 页表边界加以限制。

<!-- src: P1189-11 -->
起点取以下三者的最大值：`lpfn`、`struct vm_area_struct`（VMA）起始地址的虚拟 PFN，以及与映射 `lpfn` 所对应页的 PTE 条目同处一个 PTE 页表的最低虚拟 PFN。

<!-- src: P1189-12a -->
后一个值通过将 `PMD_MASK` 应用于缺页地址来确定；这个掩码会屏蔽地址中用于识别

<!-- page: 1190 -->

<!-- src: P1190-01b -->
它所指 PMD 页表的高位，从而把地址限制在单个 PMD 条目，也就是该 PTE 页表之内。

<!-- src: P1190-02 -->
**注意** 这部分可能不太容易理解，因为页表布局很快就会令人眼花缭乱；可回顾第 3 章有关虚拟内存布局的内容，观察各级页表如何相互配合。

<!-- src: P1190-03 -->
终点取以下三者的最小值：`rpfn`、`struct vm_area_struct`（VMA）结束地址（不包含该地址）的虚拟 PFN，以及包含缺页地址的 PTE 页表之后的下一张 PTE 页表的虚拟 PFN。

<!-- src: P1190-04 -->
终点始终是开区间边界，即预读范围中最后一个虚拟 PFN 加一。

<!-- src: P1190-05 -->
照例，确定终点最复杂的部分是使其不越过页表末尾。这里基本采用确定起点时的同一方法，应用 `PMD_MASK`，但再加上 `PMD_SIZE`，以确保得到包含缺页地址的页表之后的那张页表。

<!-- src: P1190-06 -->
由于取的是这三个值中的最小值，范围既不会越过 VMA 末尾，也不会越过 PTE 页表末尾。

<!-- page: 1191 -->

<!-- src: P1191-01 -->
<!-- PDF 原页无正文，仅有版权页脚；已按原始 PDF 核对。 -->
