<!-- page: 1128 -->

# 12

## 交换空间 (SWAP MEMORY)

过度提交 (Overcommit) 和按需分页 (demand paging) 意味着 Linux 允许进程映射的内存量超过系统安装的 RAM 容量。这意味着当大量内存被使用时，内核必须回收内存 (reclaim) 以满足未来的内存请求。交换空间 提供了一种通过将其写入磁盘来回收匿名内存 (anonymous memory) 的手段。我们将在本章中探讨实现这一目标的方式。

当需要从页缓存 中回收内存时，内核可以简单地丢弃其中的干净页 (clean pages)，从而快速释放内存，代价是下次访问该页时会引发主要缺页异常 (major fault)。

然而，匿名内存并非如此，它不能简单地被丢弃。相反，它会被“换出 (swapped out)”到磁盘，以便在稍后访问时再“换入 (swapped in)”。

由此产生的一种复杂性在于，换出操作需要时间才能完成，在此期间它随时可能被换回。

这意味着内核必须提供一种特殊的机制，将某些进程（通过“交换

<!-- page: 1129 -->

条目 (swap entries)”）映射的内存标记为已换出，并将此类内存指定为即将消失（占用“交换缓存 (swap cache)”）。我们将详细探讨这两者。

交换空间常被误解为一种增加系统内存容量或充当内存储备的手段，然而事实并非如此——其存在的唯一目的是为匿名内存提供回收的手段，从而提供一种在匿名内存和页缓存之间平衡内存压力 的机制。

这一点很重要，因为在高内存压力下，仅回收页缓存中的页簇 (folios) 或仅回收匿名内存都可能导致“抖动 (thrashing)”，而能够回收匿名内存有助于解决这一问题。

**注意** 抖动 (Thrashing) 描述的是一种病态状况，即高内存压力导致系统处于从磁盘持续调入数据（无论是换入还是从磁盘读入页缓存）并将其再次写出（无论是换出还是将脏文件数据回写 到磁盘）的永久状态。这会导致系统变得缓慢且不稳定，如果这种情况得不到解决，最终将变得不可用。

因此，交换空间与内存回收（见第 11 章）和缺页异常 (page faulting)（见第 6 章）密不可分。我们将研究在内存压力下，内存回收如何触发换出，以及当访问已换出的内存时，缺页异常如何触发换入。

## 12.1 交换缓存 (The Swap Cache)

页缓存 充当了存在于磁盘上的数据与与之交互的进程之间的桥梁，抽象了从文件读取（见第 ?? 章）以及在必要时向文件回写 的操作。

这简化了对存储的访问，并提供了一种解决进程之间读取和写入文件时可能发生的竞态条件 (races) 的手段，这些文件可能在过程中被回收。

交换缓存 (swap cache) 对匿名内存执行类似的角色，但与页缓存中的文件页不同，匿名内存只有在首次被换出时才会被放入交换缓存。

因此，“交换缓存”是一个存储页簇 (folios) 的仓库，这些页簇是内存回收 决定应当换出的，它们可能尚未换出，也可能刚刚被换回。正是交换缓存解决了这些竞态条件。

按照本书的惯例，我们将通过“自底向上”地检查交换缓存的功能来建立对其的理解，即检查实现它的数据结构和算法，并利用这些知识来理解它如何与交换实现的其他部分结合在一起。

交换缓存由 `swapper_spaces` 数组定义，该数组是一个包含 `MAX_SWAPFILES` 个指针的数组，每个指针指向一个长度为 `nr_swapper_spaces` 的 `struct address_space` 对象数组，如清单 ?? 所示。

```text
40  struct address_space *swapper_spaces[MAX_SWAPFILES] __read_mostly;
```

<!-- page: 1130 -->

```text
41  static unsigned int nr_swapper_spaces[MAX_SWAPFILES] __read_mostly;
Listing 12-1: mm/swap_state.c: swapper_spaces and nr_swapper_spaces
```

实际上，`swapper_spaces` 是一个二维数组，第一维是固定的，第二维是动态分配的，其长度等于 `nr_swapper_spaces[i]`（对于第 i 个交换文件）。

`swapper_spaces` 中包含的每个动态数组代表特定交换文件或分区中可用的空间（就交换实现而言，我们将所有交换后备源称为交换文件）。

每个 `struct address_space` 对象被用作一个“伪”页缓存对象，描述最多 `SWAP_ADDRESS_SPACE_PAGES` 个页，等于 16,384 个页或（假设 4 KiB 页）64 MiB 的数据。因此，如果我们知道交换文件中特定页的偏移量，我们只需将其右移 `SWAP_ADDRESS_SPACE_SHIFT` 位即可确定其所属的 `struct address_space` 的索引。

如果我们知道交换文件的索引（这被相当令人困惑地称为其“类型 (type)”），以及我们要从交换缓存中检索的页在该文件中的偏移量，我们就能够在 `swapper_spaces` 中定位该页。

这两部分信息的组合被称为“交换条目 (swap entry)”，由 `swp_entry_t` 类型别名描述，它简单地封装了一个 `unsigned long` 值，如清单 12-2 所示。该值是架构无关的 (architecture-independent)。

```text
814   /*
815    * A swap entry has to fit into a "unsigned long", as the entry is hidden
816    * in the "index" field of the swapper address space.
817    */
818  typedef struct {
819          unsigned long val;
820  } swp_entry_t;
Listing 12-2: include/linux/mm_types.h: swp_entry_t
```

交换条目通过 `swp_entry()` 进行编码，如清单 12-3 所示。

```text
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
Listing 12-3: include/linux/swapops.h: swp_entry()
```

这里提到的“类型 (type)”，尽管命名奇怪，指的是交换文件索引。类型值通过 `SWP_TYPE_SHIFT` 左移到高位置，而

<!-- page: 1131 -->

偏移量应用了 `SWP_OFFSET_MASK`，将其值限制为 `unsigned long` `swp_entry_t` 类型减去用于类型值的高位后的值。

### 我们可以通过 swap_address_space() 宏访问 swapper struct address_space 对象，如清单 12-4 所示。

```text
30  #define swap_address_space(entry)                           \
31          (&swapper_spaces[swp_type(entry)][swp_offset(entry) \
32                  >> SWAP_ADDRESS_SPACE_SHIFT])
Listing 12-4: mm/swap.h: swap_address_space()
```

如前所述，swapper 空间中的每个 struct address_space 管理 SWAP_ADDRESS_SPACE_PAGES 个页，这意味着通过移位 SWAP_ADDRESS_SPACE_SHIFT 可以获得动态数组中的正确索引。

### 我们通过 swp_type() 确定交换文件（或其“类型”）的索引，我们在清单 12-5 中对此进行了检查。

```text
49  /*
50   * Extract the `type' field from a swp_entry_t.  The swp_entry_t is in
51   * arch-independent format
52   */
53  static inline unsigned swp_type(swp_entry_t entry)
54  {
55          return (entry.val >> SWP_TYPE_SHIFT);
56  }
Listing 12-5: include/linux/swapops.h: swp_type()
```

这仅仅是移位 swp_entry_t 以提取类型值。我们通过 swp_offset() 从条目中提取页偏移量，我们在清单 12-6 中对此进行了检查。

```text
58  /*
59   * Extract the `offset' field from a swp_entry_t.  The swp_entry_t is in
60   * arch-independent format
61   */
62  static inline pgoff_t swp_offset(swp_entry_t entry)
63  {
64          return entry.val & SWP_OFFSET_MASK;
65  }
Listing 12-6: include/linux/swapops.h: swp_offset()
```

这两个函数都只是反转 swp_entry()（参见清单 12-3）中执行的操作，以获取条目中包含的组成类型和偏移量字段。

### 12.1.1 Swapper 初始化

交换文件通过 swapon() 系统调用提供给内核，该系统调用进而调用 init_swap_address_space()，我们在清单 12-7 中对此进行了检查。

```text
661  int init_swap_address_space(unsigned int type, unsigned long nr_pages)
```

<!-- page: 1132 -->

```text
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
677           }
678          nr_swapper_spaces[type] = nr;
679          swapper_spaces[type] = spaces;
680
681          return 0;
682  }
Listing 12-7: mm/swap_state.c: init_swap_address_space()
```

该函数接收交换文件的索引（其“类型”）以及交换文件能够存储的页数，后者用于计算描述这些可用页所需的 struct address_space 对象数量。

我们通过 kvcalloc() 分配存储这些对象所需的空间，该函数使用内核 slab 分配器（malloc() 的内核等价物）进行分配，大小等于页数除以 SWAP_ADDRESS_SPACE_PAGES 并向上取整。

每个“伪” struct address_space 对象都被初始化，禁用了回写功能，因为该功能未被使用，并且重要的是将 struct address_space_operations 设置为 swap_aops，这进而将 writepage 回调设置为 swap_writepage()，我们将在后面的清单 12-27 中对此进行检查。

N O T E 与 swapper_spaces 数组中每个条目关联的 struct address_space 独立于描述底层交换文件或分区的 struct address_space，它们完全是抽象的。

然后我们将 nr_swapper_spaces 字段设置为页数，并将我们新分配的 struct address_space 数组赋值给 swapper_spaces 中的相应条目。

<!-- page: 1133 -->

### 12.1.2 将页簇分配给交换缓存

一旦我们将页簇放入交换缓存，我们就需要能够查找它所属的交换缓存条目。我们通过为页簇的每个子页设置 struct page->private 字段（有关页簇及其子页关系的详细解释，请参见第 2.2 节）为 swp_entry_t 值来实现，这进而允许我们查找交换缓存条目。

N O T E 页簇的所有子页都将作为连续的页放置在同一个 struct address_space 中。因此，页簇的交换条目将从 struct folio->private 开始，连续排列直到页簇跨越的页数。

这在 add_to_swap_cache() 中完成，我们在第 12.2 节的清单 12-22 中对此进行了检查。该函数简单地调用 set_page_private() 来实现。

该字段可用于文件映射，但由于只有匿名内存可以被换出，因此我们使用它是安全的。存在于交换缓存中的内存还设置了页簇标志 PG_swapcache，因此我们知道如果设置了该标志，就应当查看 struct folio->private 而不是 struct folio->mapping。

这允许我们巧妙地共享一些文件处理代码并将其应用于交换缓存条目，最重要的是在内存回收中，swapper 空间 struct address_space 对象的脏状态决定了交换缓存条目是否需要写入磁盘（有关详细信息，请参见第 12.2 节）。

实用函数 folio_mapping()（参见清单 7-41）抽象了这种交换查找。为了方便起见，我们在清单 12-8 中展示了该函数的相关部分。

```text
799  struct address_space *folio_mapping(struct folio *folio)
800  {
...
807          if (unlikely(folio_test_swapcache(folio)))
808                  return swap_address_space(folio_swap_entry(folio));
...
815  }
Listing 12-8: mm/util.c: folio_mapping() Swap Cache Handling
```

这调用了 swap_address_space()（如清单 12-4 所示）来查找条目，进而通过 folio_swap_entry() 获取 swp_entry_t 条目，我们在清单 12-9 中对此进行了检查。

```text
348  static inline swp_entry_t folio_swap_entry(struct folio *folio)
349  {
350          swp_entry_t entry = { .val = page_private(&folio->page) };
351          return entry;
352  }
Listing 12-9: include/linux/swap.h: folio_swap_entry()
```

<!-- page: 1134 -->

它简单地通过 page_private() 从 struct folio->private 中查找交换条目。

### 12.1.3 页表映射

当内存被交换出去时，它并不会被解除映射，而是页表映射会被更新以引用交换缓存（swap cache），方法是在页表项（page table entry，PTE）级别编码一个 swp_entry_t（关于页表层级的详细信息请参见第 3 章），或者对于大页（huge pages）采用等效机制。

由于 swp_entry_t 跨越了 unsigned long 类型的大小，而页表项通常长度相同，因此我们必须牺牲交换条目偏移部分的一些位，以便每个体系结构能够相应地设置硬件特定的页表位。

我们使用 is_swap_pte() 来识别交换 PTE，我们在清单 12-10 中对此进行了考察。

```text
67  /* check whether a pte points to a swap entry */
68  static inline int is_swap_pte(pte_t pte)
69  {
70          return !pte_none(pte) && !pte_present(pte);
71  }
Listing 12-10: include/linux/swapops.h: is_swap_pte()
```

PTE 交换条目的定义特征是存在位（present bit）未被设置，但该条目并非完全为空（关于页表及其标志的更多详细信息，请参见第 3.1.2 节）。

我们通过 pte_present() 确定存在位是否已设置，通过 pte_none() 确定其是否已清除。

swp_entry_to_pte() 函数允许将架构无关的 swp_entry_t 值转换为适合该架构并可直接插入页表的 PTE 条目。我们在清单 12-11 中对此进行了考察。

```text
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
Listing 12-11: include/linux/swapops.h: swp_entry_to_pte()
```

这分别通过 swp_type()（参见清单 12-5）和 swp_offset()（参见清单 12-6）提取交换条目的类型（即交换文件索引）和偏移量。

<!-- page: 1135 -->

随后，该值被传递给架构特定的 __swp_entry() 函数，该函数生成一个可以放置在 PTE 中的条目。我们在清单 12-12 中对此函数进行了考察。

最后，该函数调用架构特定的 __swp_entry_to_pte()，将包含在 swp_entry_t 值中生成的 PTE 值转换为 PTE 特定类型 pte_t。对于 x86-64，这仅仅是直通（pass-through）。

```text
229  /*
230   * Shift the offset up "too far" by TYPE bits, then down again
231   * The offset is inverted by a binary not operation to make the high
232   * physical bits set.
233   */
234  #define __swp_entry(type, offset) ((swp_entry_t) { \
235          (~(unsigned long)(offset) << SWP_OFFSET_SHIFT >> SWP_TYPE_BITS) \
236          | ((unsigned long)(type) << (64-SWP_TYPE_BITS)) })
Listing 12-12: arch/x86/include/asm/pgtable_64.h: __swp_entry()
```

x86-64 特定的 __swp_entry() 函数首先将偏移值的按位取反结果左移 SWP_OFFSET_SHIFT 位，这样做是为了截断 x86-64 未提供空间的高位。我们在清单 12-13 中对此值进行了考察。

**注** 我们取反偏移值以缓解 L1TF 侧信道漏洞，对此漏洞的讨论超出了本书的范围。然而，其意图是这种取反操作会导致指定一个无效的物理地址（即使移位回原位后也是如此），从而防止推测执行，缓解该问题。

```text
218  /* We always extract/encode the offset by shifting it all the way up, and then
down again */
219  #define SWP_OFFSET_SHIFT        (SWP_OFFSET_FIRST_BIT+SWP_TYPE_BITS)
Listing 12-13: arch/x86/include/asm/pgtable_64.h: SWP_OFFSET_SHIFT
```

SWP_OFFSET_FIRST_BIT 的值等于 _PAGE_BIT_PROTNONE 加一，即表示该位及其以下的位在 PTE 中被保留，并从偏移量的可用空间中扣除。这占据了 9 位。SWP_TYPE_BITS 的值等于 5，这意味着保留位和类型值共占据 14 位，留下 50 位用于偏移量。

**注** 因此，此操作将所有低位清零。任何现有位的含义因此无效。交换条目的定义特征是它既不存在（通常最低有效位被清除）又非空。

回到清单 12-12 中的 __swp_entry()，我们可以看到，交换偏移量中不可用的上位被截断，然后我们右移 SWP_TYPE_BITS 位，为类型（即交换文件索引）在最高有效位处腾出空间，然后将其放置在那里。

swp_entry_to_pte() 的逆操作是 pte_to_swp_entry()，它将交换 PTE 转换为 swp_entry_t。我们在清单 12-11 中对此进行了考察。

<!-- page: 1136 -->

```text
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
Listing 12-14: include/linux/swapops.h: pte_to_swp_entry()
```

这开始涉及交换 PTE 的一个新方面——通过 pte_swp_clear_flags() 清除为映射建立的任何现有“交换标志”，我们在清单 12-15 中对此进行了考察。

我们定义了一些标志，它们“借用”了我们在 PTE 中为标志保留的部分中现有的位，即对于 x86-64，位于 SWP_OFFSET_FIRST_BIT 位或更低的位置。

这保留了我们希望维持在 PTE 级别并在映射被交换出去期间保留的信息。

```text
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
Listing 12-15: include/linux/swapops.h: pte_swp_clear_flags()
```

这表明了三种可能的标志——“交换独占”标志 _PAGE_SWP_EXCLUSIVE，用于确定交换条目是否独占映射到此 PTE；软脏（soft-dirty）标志，用于传播软件定义的脏位（详细信息请参见软脏文档）_PAGE_SWP_SOFT_DIRTY；以及一个超出范围的 userfaultfd 标志，用于跟踪用户写保护缺页处理 _PAGE_SWP_UFFD_WP。

在每种情况下，我们检查该标志，如果已设置，则将其清除。我们不会直接深入查看执行此操作的函数，因为它们只是对上述标志值的简单封装。

回到 pte_to_swp_entry()（参见清单 12-14），在清除标志后，我们现在拥有一个类型为 pte_t 的值，其中包含原始 PTE，其低位

<!-- page: 1137 -->

已被清除。然后我们使用架构特定的 __pte_to_swp_entry() 将其转换为 swp_entry_t（对于 x86-64，这是直通）。

最后，我们分别使用 __swp_type() 和 __swp_offset() 提取架构特定的类型（即交换文件索引）和偏移量，这两个函数简单地反转了 __swp_entry()（参见清单 12-12）执行的操作。

这些值被输入到架构无关的 swp_entry() 函数中，如清单 12-3 所示，该函数只是将这两个值组合成一个 swp_entry_t。

## 12.2 换出

换出是内存回收的一部分（参见第 11 章）。其关键函数是 shrink_page_list()（有关该函数的更完整讨论，请参见清单 11-63 周围的讨论）。

我们在图 12-1 中考察换出是如何执行的。

内存回收

如果尚未在交换缓存中

如果换出回写已完成

```text
shrink_page_list()
```

如果已映射 如果为脏页

```text
__remove_mapping()
free_unref_page_list()
add_to_swap()            try_to_unmap()              pageout()
```

1. 将页簇加入交换

2. 遍历

3. 换出页簇

4. （回写所有映射后，丢弃缓存，增加引用计数，分配至磁盘，开始异步回写。

```text
PG_swapcache flag,
```

每个的引用计数，替换完成）将页簇从交换缓存中移除，然后释放

```text
Assign swp_entry_t to
```

内存中的页表项。

```text
struct folio->private,
```

交换表项。

标记为脏页。

（参见第 12.2.1 节）（参见第 12.2.2 节）（参见第 12.2.3 节）（参见第 12.2.4 节）

图 12-1：换出概览

注 当页簇被换出时，它会被移动到相应 LRU 列表的头部（内存回收从尾部执行）。这会延迟任何实际释放内存的尝试，直到该页簇下次被考虑用于内存回收。然而，一个刚刚完成回写并设置了 PG_reclaim 标志的页簇（在换出时会被设置）会被立即放置在非活跃尾部，以便通过 folio_rotate_reclaimable() 进行下一次内存回收，该函数由 folio_end_writeback() 调用。有关内存回收的更多细节，请参见第 11 章。

![Vector illustrations or tables on PDF page 1137](../images/page-1137-vector-snapshot.png)

<!-- page: 1138 -->

虽然我们之前已经详细考察过 shrink_page_list，但为了研究它如何执行换出操作，我们将仅考察其中与此相关的部分，从清单 12-16 开始。

```text
1589 static unsigned int shrink_page_list(struct list_head *page_list,
1590                                       struct pglist_data *pgdat,
1591                                       struct scan_control *sc,
1592                                       struct reclaim_stat *stat,
1593                                       bool ignore_references)
1594 {
...
1608          while (!list_empty(page_list)) {
...
1766                    /*
1767                   * Anonymous process memory has backing store?
1768                   * Try to allocate it some swap space here.
1769                   * Lazyfree folio could be freed directly
1770                     */
1771                  if (folio_test_anon(folio) && folio_test_swapbacked(folio)) {
1772                          if (!folio_test_swapcache(folio)) {
...
1791                                  if (!add_to_swap(folio)) {
...
1793                                                  goto activate_locked_split;
...
1803                                     }
1804                            }
...
1804                    }
...
Listing 12-16: mm/vmscan.c: shrink_page_list() Adding to Swap Cache
```

这决定了页簇是否具备被换出到交换空间的资格——即它是否同时为匿名页且由交换空间支持，前者通过 folio_test_anon() 检查，后者通过检查 PG_swapbacked 页标志来确定。

注：PG_swapbacked 标志位被设置 page_add_new_anon_rmap分配匿名内存时（参见第 7），以及当页簇被换入时（通过 do_swap_page() 和 __read_swap_cache_async）。未设置 PG_swapbacked 标志的匿名内存属于惰性释放（即由用户标记的 MADV_FREE 通过标志 madvise（最终将在内存回收时被释放）参见第 8）。因此，PG_swapbacked 标志是匿名内存的一个定义性特征。

如果确实允许被换出，则我们调用 add_to_swap() 将其添加到交换缓存中，我们将在清单 12-20 在 12.2.1接下来，我们考虑在换出时如何将交换空间条目插入页表，这将在清单 12-17.

<!-- page: 1139 -->

```text
1822                    /*
1823                   * The folio is mapped into the page tables of one or more
1824                   * processes. Try to unmap it here.
1825                     */
1826                  if (folio_mapped(folio)) {
1827                          enum ttu_flags flags = TTU_BATCH_FLUSH;
...
1833                          try_to_unmap(folio, flags);
1834                          if (folio_mapped(folio)) {
...
1839                                  goto activate_locked;
1840                            }
1841                    }
Listing 12-17: mm/vmscan.c: shrink_page_list() Setting Up Swap Entries
```

请注意，此处只有在页簇已被映射的情况下才会执行操作，该判断由 folio_mapped() 辅助函数完成。此函数会查询页簇的映射计数，如第 2 章所述，该计数用于跟踪页簇被映射到的 PTE 数量（若为大页，则为 PMD 或 PUD 数量）（有关 PUD、PMD 和 PTE 页表的更多信息，请参阅第 3 章）。

这很合理，因为显然，尝试解除映射一个当前并未被映射的页簇毫无意义。由于在此阶段该页簇已被加锁，我们可以依赖其映射状态在对其执行内存回收之前不会发生改变。

最终执行解除映射操作的函数是 try_to_unmap()。在换出（swap out）的情况下，该函数会在相关的 PTE 页表项中引入交换空间条目，以此向 Linux 内核表明：如果这些映射发生缺页异常，则必须执行换入（swap in）操作。

我们在第12.2.2节的清单12-23中，考察了try_to_unmap()中与添加交换项相关的部分。

如果尝试解除映射后，页簇仍处于映射状态，这表明解除映射失败。在这种情况下，我们会“激活”该页簇，即如果它尚未位于活跃 LRU 上，则将其放入活跃 LRU，以便下次进行检查（该页簇将被添加到该列表的末尾）。参见第 11 有关 active/inactive LRU。

接下来，我们考虑如何实际执行将数据交换到磁盘的操作，相关内容见清单 12-18。

```text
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

```text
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
1912                            }
1913                    }
...
Listing 12-18: mm/vmscan.c: shrink_page_list() Swapping Out to Disk
```

在此阶段，页簇应已被标记为脏页。这可能是因为匿名页簇已被写入（因此不再是写时复制映射），从而导致页表项中的脏位被置位，并且如清单 12-23 和 12.2.2 节中讨论的，由 `try_to_unmap()` 调用的 `try_to_unmap_one()` 中设置了页簇的脏标志；或者是因为如清单 12-20 和 12.2.1 节所示，`add_to_swap()` 将其标记为脏页。这意味着清单 12-18 中显示的页簇脏标志测试将成功，因此将调用 `pageout()` 以执行实际的磁盘写出操作。我们将在清单 12-26 和 12.2.3 节中考察该函数与交换空间相关的行为。在 `pageout()` 调用完成后，我们确定其结果——如果已发起异步 I/O 以将页簇交换到磁盘，则返回 `PAGE_SUCCESS`，并且页簇被解锁。

此时，需要检查页簇是否以某种方式再次变脏（即无法写出）、是否无法立即重新加锁（例如，发生了同步回写，如基于 RAM 的文件系统），或者当前是否正在进行回写（这是一种可能的结果，有关回写功能的详细信息，请参阅第 10 章）。

在这些每种情况下，我们都“保留”该页簇（可能会将其激活），因为我们无法立即尝试释放它。这意味着释放页簇的操作将被推迟到稍后的阶段（同样，有关内存回收机制的详细分析，请参阅第 11 章）。

在通常情况下，页簇将受到 `pageout()` 的处理，该函数异步地将页簇交换到磁盘，然后将其放回其 LRU 列表中，即“保留”它，然后在下次受到内存回收时，最终被释放。

导致页簇释放的内存回收逻辑如清单 12-19 所示。

```text
1843                  if (folio_test_anon(folio) && !folio_test_swapbacked(folio)) {
```

<!-- page: 1141 -->

```text
...
1973                  } else if (!mapping || !__remove_mapping(mapping, folio, true,
1974                                                                 sc->target_mem_cgroup
))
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
2008                       folio_test_mlocked(folio)))
2009                          try_to_free_swap(&folio->page);
...
2017 keep_locked:
2018                  folio_unlock(folio);
2019 keep:
2020                  list_add(&folio->lru, &ret_pages);
...
2023           }
...
2040          free_unref_page_list(&free_pages);
2041
2042          list_splice(&ret_pages, page_list);
...
2048 }
Listing 12-19: mm/vmscan.c: shrink_page_list() Freeing Swap
```

**注意** 在此函数完成后，`page_list` 中剩余的任何页最终都会通过 `move_pages_to_lru()` 被放回适当的 LRU 列表中。

请注意，这里的 `mapping` 值将被设置为 `folio_mapping()` 的结果，不要将其与 `folio_mapped()` 混淆，后者指示页簇是否被任何用户态进程映射。

因此，对于交换缓存（swap cache）中当前未进行回写的条目，`mapping` 始终为非 NULL，这意味着如果我们到达 `shrink_page_list()` 中的这一点，我们将始终调用 `__remove_mapping()`。

我们在清单 12-29 和 12.2.4 节中探索 `__remove_mapping()` 中与交换相关的部分。该函数检查没有任何意外引用该页簇，然后降低引用计数以“冻结”它，在将其从交换缓存中移除并释放相关资源之前。

<!-- page: 1142 -->

完成此操作后，页簇被解锁并添加到 `free_pages` 列表中，最终通过 `free_unref_page_list()` 释放（有关物理页分配器释放机制的更多详细信息，请参阅 2.9 节）。`shrink_page_list()` 处理的最后一个交换情况是，交换缓存页簇因被 `mlocked` 而变得不符合交换出条件（清单中未显示一个特定的 cgroup 情况，但这超出了本书的范围）。

在这种情况下，我们只是希望释放与该页簇关联的交换缓存条目，我们通过 `try_to_free_swap()` 来实现这一点，我们将在清单 12-31 和 12.2.4 节中考察该函数。

我们注意到，所有激活或保留页簇的情况，我们都将页簇放置在 `ret_pages` 列表中，这些列表最终被放回适当的 LRU 列表中（有关 LRU 列表的一般详细信息，请参阅 11.2 节）。

让我们逐一考察交换出的每个阶段。

### 12.2.1 将页簇添加到交换缓存

当我们指定页簇被交换出时，我们必须首先将它们放入交换缓存，我们在 `shrink_page_list()` 的内存回收过程中通过调用 `add_to_swap()` 来执行此操作，如 12.2 节所述。我们在清单 12-20 中考察此函数。

```text
164  /**
165   * add_to_swap - allocate swap space for a folio
166   * @folio: folio we want to move to swap
167   *
168   * Allocate swap space for the folio and add the folio to the
169   * swap cache.
170   *
171   * Context: Caller needs to hold the folio lock.
172   * Return: Whether the folio was added to the swap cache.
173   */
174  bool add_to_swap(struct folio *folio)
175  {
176          swp_entry_t entry;
177          int err;
...
182          entry = folio_alloc_swap(folio);
183          if (!entry.val)
184                  return false;
185
186           /*
187           * XArray node allocations from PF_MEMALLOC contexts could
188           * completely exhaust the page allocator. __GFP_NOMEMALLOC
189           * stops emergency reserves from being allocated.
190            *
191           * TODO: this could cause a theoretical memory reclaim
192           * deadlock in the swap out path.
```

<!-- page: 1143 -->

```text
193            */
194           /*
195           * Add it to the swap cache.
196            */
197          err = add_to_swap_cache(&folio->page, entry,
198                          __GFP_HIGH|__GFP_NOMEMALLOC|__GFP_NOWARN, NULL);
199          if (err)
200                    /*
201                   * add_to_swap_cache() doesn't return -EEXIST, so we can
safely
202                   * clear SWAP_HAS_CACHE flag.
203                     */
204                  goto fail;
205           /*
206           * Normally the folio will be dirtied in unmap because its
207           * pte should be dirty. A special case is MADV_FREE page. The
208           * page's pte could have dirty bit cleared but the folio's
209           * SwapBacked flag is still set because clearing the dirty bit
210           * and SwapBacked flag has no lock protected. For such folio,
211           * unmap will not set dirty bit for it, so folio reclaim will
212           * not write the folio out. This can cause data corruption when
213           * the folio is swapped in later. Always setting the dirty flag
214           * for the folio solves the problem.
215            */
216          folio_mark_dirty(folio);
217
218          return true;
219
220  fail:
221          put_swap_page(&folio->page, entry);
222          return false;
223  }
Listing 12-20: mm/swap_state.c: add_to_swap()
```

我们首先使用 `folio_alloc_swap()` 分配一个交换条目，我们在清单 12-21 中考察该函数（省略了超出范围的大页和 cgroup 处理）。

这使用一个全局的每 CPU交换槽缓存，并尝试从此处分配，而不是诉诸于从底层交换介质（文件或分区）实际分配交换条目。

如果分配成功，则返回的 `swp_entry_t` 值编码了包含此条目的特定交换文件及其在该文件中的偏移量。如果没有足够的空间来分配交换空间，则我们返回 `false`。

如果我们成功分配了一个交换空间条目（swap entry），接下来我们将通过 add_to_swap_cache() 将其添加到相关的 struct address_space 交换器空间（swapper space）中。

### 在此阶段，至关重要的是，底层的页簇必须被标记为脏页（dirty）。我们预期在设置页表交换条目（page table swap entries）时（参见第 12.2.2 节）这种情况会发生，但为了确保这种情况始终成立，我们通过 folio_mark_dirty() 将该页簇标记为脏页。

<!-- page: 1144 -->

如果在交换空间条目创建后发生任何错误，我们将通过 put_swap_page() 降低其在交换文件中的引用计数。

请注意，决定如何与交换文件本身交互的交换文件处理逻辑（实现在 mm/swapfile.c 中）非常复杂，其细节超出了本书的范围。我们更侧重于构成交换空间实现一部分的高层抽象。

```text
302  swp_entry_t folio_alloc_swap(struct folio *folio)
303  {
304          swp_entry_t entry;
305          struct swap_slots_cache *cache;
306
307          entry.val = 0;
...
315           /*
316           * Preemption is allowed here, because we may sleep
317           * in refill_swap_slots_cache().  But it is safe, because
318           * accesses to the per-CPU data structure are protected by the
319           * mutex cache->alloc_lock.
320            *
321           * The alloc path here does not touch cache->slots_ret
322           * so cache->free_lock is not taken.
323            */
324          cache = raw_cpu_ptr(&swp_slots);
325
326          if (likely(check_cache_active() && cache->slots)) {
327                  mutex_lock(&cache->alloc_lock);
328                  if (cache->slots) {
329  repeat:
330                          if (cache->nr) {
331                                  entry = cache->slots[cache->cur];
332                                  cache->slots[cache->cur++].val = 0;
333                                     cache->nr--;
334                          } else if (refill_swap_slots_cache(cache)) {
335                                  goto repeat;
336                            }
337                    }
338                  mutex_unlock(&cache->alloc_lock);
339                  if (entry.val)
340                          goto out;
341           }
342
343          get_swap_pages(1, &entry, 1);
344  out:
...
349          return entry;
```

<!-- page: 1145 -->

```text
350  }
Listing 12-21: mm/swap_slots.c: folio_alloc_swap()
```

folio_alloc_swap() 函数首先检查一个交换槽缓存（swap slot cache），该缓存维护在 swp_slots 静态值中。它维护 SWAP_SLOTS_CACHE_SIZE 数量的交换槽值（硬编码为等于 SWAP_BATCH 或 64 个槽）。

为了简洁起见，我们不会详细检查此实现，但在缓存需要重新填充，或者缓存被禁用或需要重新填充的情况下，都会调用 get_swap_pages() 从可用的交换文件中获取交换空间条目。

**注意** 如前所述，我们不会详细检查交换文件的实现，因为这很快就会变成文件系统讨论，而不是内存管理讨论。

回到 add_to_swap()（如清单 12-20 所示），我们注意到，将新分配的交换空间条目（即现在与磁盘上交换文件中的特定偏移量绑定）添加到交换空间缓存（swap cache）的关键逻辑是由 add_to_swap_cache() 执行的，如清单 12-22 所示（省略了超出范围的工作集影子条目跟踪和调试逻辑）。

```text
84  /*
85   * add_to_swap_cache resembles filemap_add_folio on swapper_space,
86   * but sets SwapCache flag and private instead of mapping and index.
87   */
88  int add_to_swap_cache(struct page *page, swp_entry_t entry,
89                          gfp_t gfp, void **shadowp)
90  {
91          struct address_space *address_space = swap_address_space(entry);
92          pgoff_t idx = swp_offset(entry);
93          XA_STATE_ORDER(xas, &address_space->i_pages, idx, compound_order(page)
);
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
119                    }
```

<!-- page: 1146 -->

```text
120                  address_space->nrpages += nr;
121                  __mod_node_page_state(page_pgdat(page), NR_FILE_PAGES, nr);
122                  __mod_lruvec_page_state(page, NR_SWAPCACHE, nr);
123  unlock:
124                  xas_unlock_irq(&xas);
125          } while (xas_nomem(&xas, gfp));
126
127          if (!xas_error(&xas))
128                  return 0;
129
130          ClearPageSwapCache(page);
131          page_ref_sub(page, nr);
132          return xas_error(&xas);
133  }
Listing 12-22: mm/swap_state.c: add_to_swap_cache()
```

在 add_to_swap_cache() 中，我们可以看到，我们通过 swap_address_space() 获取的 struct address_space 对象（如清单 12-4 所示）利用 struct address_space->i_pages xarray 来存储交换空间缓存页（关于 xarray 的更多信息，请参见第 9 章第 9.2 节）。

我们不会深入探讨此处使用的 xarray 原语（同样，请参见第 9.2 节以获取详细分析），而是观察我们如何更新页簇和交换器地址空间（swapper address space），以标记该页簇现在位于交换空间缓存中。

我们通过 swp_offset() 获取交换地址中的偏移量（参见清单 12-6），然后构建 xarray 状态，以便能够遍历包含在页簇中的相关子页（sub-pages）。

**注意** 在这种情况下，页簇大于 order-0 的唯一情况是它是一个透明大页（Transparent Huge Page）。这超出了本书的范围，但我们可以看到我们通过 thp_nr_pages() 获取子页的数量，该函数只是查找复合页（compound pages）的数量，关于复合页簇的更多细节请参见第 2 章。

我们通过 page_ref_add() 增加其引用来固定（pin）该页簇，并通过由 SetPageSwapCache() 宏生成的辅助函数将该页簇标记为 PG_swapcache 标志。

对于页簇中的每个单独子页，我们通过使用 set_page_private() 函数将其 struct page->private 字段设置为描述其在此交换地址空间中位置的 swp_entry_t。请注意，如果是复合页簇，我们会根据子页索引对每个条目进行偏移，以考虑其在 xarray 中的偏移。

我们在第 12.1.2 节中讨论如何访问此字段。该字段最终通过 folio_mapping() 访问，我们在清单 12-8 中检查了其交换空间相关的部分。

我们相应地更新 struct address_space->nrpages 字段，以计算交换器地址空间中的条目数量，并相应地更新统计信息。

<!-- page: 1147 -->

最后，如果没有发生错误，我们直接退出；否则，我们清除页簇的 PG_swapcache 标志，通过 page_ref_sub() 解除固定，并返回错误。

### 12.2.2 设置页表交换项

回到图 12-1，我们观察到，在向交换缓存（swap cache）添加条目后，内存回收过程接着通过 try_to_unmap() 移除页表映射，我们在清单 12-23 中对此进行了检查。

```text
1801 /**
1802   * try_to_unmap - Try to remove all page table mappings to a folio.
1803   * @folio: The folio to unmap.
1804   * @flags: action and flags
1805   *
1806   * Tries to remove all the page table entries which are mapping this
1807   * folio.  It is the caller's responsibility to check if the folio is
1808   * still mapped if needed (use TTU_SYNC to prevent accounting races).
1809   *
1810   * Context: Caller must hold the folio lock.
1811   */
1812 void try_to_unmap(struct folio *folio, enum ttu_flags flags)
1813 {
1814          struct rmap_walk_control rwc = {
1815                  .rmap_one = try_to_unmap_one,
1816                  .arg = (void *)flags,
1817                  .done = page_not_mapped,
1818                  .anon_lock = folio_lock_anon_vma_read,
1819           };
1820
1821          if (flags & TTU_RMAP_LOCKED)
1822                  rmap_walk_locked(folio, &rwc);
1823           else
1824                  rmap_walk(folio, &rwc);
1825 }
Listing 12-23: mm/rmap.c: try_to_unmap()
```

try_to_unmap() 函数利用反向映射功能（有关此功能的详细信息请参见第 7 章）来查找所有可能引用指定页簇的 struct vm_area_struct (VMA) 映射，并调用指定的回调函数，即 try_to_unmap_one()，我们在清单 12-24 中检查了其交换特定的代码。

如果指定的 page_not_mapped() 函数返回 true，我们就停止遍历，该函数进而检查 folio_mapped() 是否返回 false——此函数简单地（原子地）检查 struct folio->_mapcount 字段是否大于或等于零（这等于页簇的映射数减一，因此值为零意味着它被映射了一次）。

我们将 enum ttu_flags 传递给该函数，以指定修改操作的各个选项，我们不会详细检查这些选项。

![Vector illustrations or tables on PDF page 1147](../images/page-1147-vector-snapshot.png)

<!-- page: 1148 -->

我们在清单 12-24 中检查 try_to_unmap_one() 中的交换特定逻辑（省略了与交换处理无关的逻辑、shrink_page_list() 未设置的 TTU 标志、超出范围的 MMU 通知器逻辑、大页处理、userfaultfd 处理、硬件中毒、架构特定的虚拟化、延迟释放（即通过 madvise() 的 MADV_FREE）、高水位线 RSS 处理、架构特定的缺失 PTE 标志处理以及调试检查）。

```text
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
1524                    /*
1525                   * If the folio is in an mlock()d vma, we must not swap it out
.
1526                     */
1527                  if (!(flags & TTU_IGNORE_MLOCK) &&
1528                      (vma->vm_flags & VM_LOCKED)) {
1529                          /* Restore the mlock which got missed */
1530                          mlock_vma_folio(folio, vma, false);
1531                          page_vma_mapped_walk_done(&pvmw);
1532                          ret = false;
1533                          break;
1534                    }
1535
1536                  subpage = folio_page(folio,
1537                                          pte_pfn(*pvmw.pte) - folio_pfn(folio))
;
1538                  address = pvmw.address;
1539                  anon_exclusive = folio_test_anon(folio) &&
1540                                   PageAnonExclusive(subpage);
1541
1542                  if (folio_test_hugetlb(folio)) {
...
1583                  } else {
...
1585                            /*
1586                           * Nuke the page table entry. When having to clear
1587                           * PageAnonExclusive(), we always have to flush.
1588                              */
```

<!-- page: 1149 -->

```text
1589                          if (should_defer_flush(mm, flags) && !anon_exclusive)
{
...
1598                                  pteval = ptep_get_and_clear(mm, address, pvmw.
pte);
...
1601                          } else {
1602                                  pteval = ptep_clear_flush(vma, address, pvmw.
pte);
1603                            }
1604                    }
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
1712                            }
...
1720                          if (anon_exclusive &&
1721                              page_try_share_anon_rmap(subpage)) {
1722                                  swap_free(entry);
1723                                  set_pte_at(mm, address, pvmw.pte, pteval);
1724                                  ret = false;
1725                                  page_vma_mapped_walk_done(&pvmw);
1726                                  break;
1727                            }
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

```text
...
1758                  } else {
...
1771                    }
...
1780                  page_remove_rmap(subpage, vma, folio_test_hugetlb(folio));
...
1783                  folio_put(folio);
1784           }
...
1788          return ret;
1789 }
Listing 12-24: mm/rmap.c: try_to_unmap_one() Swap Logic
```

try_to_unmap_one() 函数首先声明一个 struct page_vma_mapped_walk 类型（参见清单 12-25），用于在遍历映射该页簇的页表时传递状态，由 DEFINE_FOLIO_VMA_WALK() 初始化，并通过 page_vma_mapped_walk() 进行遍历。

```text
316  struct page_vma_mapped_walk {
317          unsigned long pfn;
318          unsigned long nr_pages;
319          pgoff_t pgoff;
320          struct vm_area_struct *vma;
321          unsigned long address;
322          pmd_t *pmd;
323          pte_t *pte;
324          spinlock_t *ptl;
325          unsigned int flags;
326  };
Listing 12-25: include/linux/rmap.h: struct page_vma_mapped_walk
```

struct page_vma_mapped_walk 类型编码了当前检查的 PTE 的状态以及我们获取的用于与该 PTE 交互的 PTE 锁，一旦我们完成对该 PTE 的操作，就必须释放该锁。

page_vma_mapped_walk() 函数遍历页表并为我们获取 PTE 锁（放置在 struct page_vma_mapped_walk->ptl 中），处理所有边缘情况并检测映射是否仍然有效，如果迭代可以继续则返回 true，否则返回 false。

**注意** 在此阶段，我们可以安全地假设 struct mm_struct->mmap_lock 已被持有。

因此，我们可以安全地假设在整个操作过程中 struct page_vma_mapped_walk->pte 可以被更新。

在换出（swap out）的情况下，shrink_page_list() 调用时设置了 TTU_BATCH_FLUSH 标志（并且可能设置了大页 PMD 标志，但这超出了本书的范围），因此 TTU_IGNORE_MLOCK 不会被设置，所以我们必须考虑 mlock() 的边缘情况。

<!-- page: 1151 -->

当 struct vm_area_struct (VMA) 标志 VM_LOCKED 已被设置，表明由该 VMA 描述的所有内存都应通过 mlock() 锁定，但不知何故未被标记为 PG_mlocked 或 PG_unevictable，或者以其他方式进入了内存回收时，就会出现这种边缘情况。

我们通过调用 mlock_vma_folio() 来解决这种情况，然后通过 page_vma_mapped_walk_done() 终止迭代并退出循环。有关 mlock() 的更多信息，请参阅第 8 章的 8.2.1 节。

考虑到这一边缘情况后，我们通过 folio_page() 确定子页（subpage），通过计算页簇（即头页）的 PFN 与 PTE 的 PFN 之间的差值来获得偏移量。

这样，如果我们恰好正在检查一个跨越多个 PTE 的复合页簇（在某些大页场景中是可能的），我们将单独检查每个尾部子页（有关 PTE、页簇和复合页的更多细节，请参阅第 2 章）。

我们确定这是否是一个仅由一个进程独占映射的匿名页，因为这会改变内核处理此类映射的方式，并且是我们编码在换出页簇中的一个特征。我们将此状态保留在 anon_exclusive 中。

**注意** 在更新 PTE 时，确保更新以可预测的顺序进行非常重要。因此，我们总是在将其设置为新值之前清除 PTE 条目（导致命中页表的对该地址的访问发生缺页异常）。我们还必须确保缓存虚拟地址到物理地址转换的转换后备缓冲器（Translation Lookaside Buffer, TLB）被适当清除。

should_defer_flush() 函数指示是否同时设置了 TTU_BATCH_FLUSH（对于内存回收为 true）以及 struct mm_struct 是否正被任何其他 CPU 使用。如果两者都为 true，则我们被允许且值得批量刷新 TLB，而不是在每次清除 PTE 条目时都进行刷新。

此外，如果映射是匿名独占的，那么我们确定没有其他 CPU 可能正在访问该映射，因此批量处理没有用处。

如果我们延迟刷新，我们调用 ptep_get_and_clear() 以原子方式清除并检索 PTE 值，而不更新 TLB。否则，我们调用 ptep_clear_flush()（参见第 6 章的清单 6-45），它既调用 ptep_get_and_clear() 又清除 TLB 刷新。

有关释放内存和 TLB 维护的更多信息，请参阅第 7 章的 7.1 节。

由于我们已经清除了 PTE，现在通过 folio_mark_dirty() 将页簇标记为脏页是有意义的，这对于交换写出的发生至关重要（参见 12.2.3 节），因为我们利用交换缓存页簇是脏页这一事实来启动此写出。

在之前将 struct page->private 字段设置为描述其在交换文件中分配位置的 swp_entry_t（参见 12.2.1 节）之后，我们检索此条目，以便将其放入 PTE 中。

我们使用命名奇特的 swap_duplicate() 来增加交换条目的引用计数，如果失败，我们恢复原始 PTE 并中止遍历。

<!-- page: 1152 -->

接下来，如果页簇是匿名独占的，我们调用 page_try_share_anon_rmap() 以去除 PG_anon_exclusive 标志，为换出做准备。如果失败，我们再次恢复 PTE 并中止遍历，通过 swap_free() 释放交换文件条目。

处理完边缘情况后，我们更新统计信息以记录换出，通过 swp_entry_to_pte() 将 swp_entry_t 值转换为 PTE 值（参见清单 12-11），并通过设置交换特定的 PTE 标志来继续，以保留我们希望在换入时恢复的内容——通过 pte_swp_mkexclusive() 设置匿名独占特征，通过 pte_swp_mksoft_dirty() 设置软脏标志。

在获得交换 PTE 条目并分配标志后，我们通过 set_pte_at() 设置 PTE 本身。在此阶段，交换条目已设置。

最后，我们减少页的映射计数，通过 page_remove_rmap() 更新统计信息并处理相关边缘情况，并通过 folio_put() 减少页簇的引用计数，因为页簇的映射对其持有一个引用，而该映射现在已被移除。

### 12.2.3 交换到磁盘

我们在图 12-1 中观察到，shrink_page_list() 会对需要被回收的脏页簇（dirty folios）调用 pageout()。

如前所述，到了这个阶段，交换出（swap out）流程已经保证所有将被交换出的页簇确实都是脏页，因此 pageout() 被调用以处理这些页簇，我们在清单 12-26 中对其进行探讨（省略了超出范围的 cgroup 和非交换特定逻辑）。

```text
1211 /*
1212   * pageout is called by shrink_page_list() for each dirty page.
1213   * Calls ->writepage().
1214   */
1215 static pageout_t pageout(struct folio *folio, struct address_space *mapping,
1216                           struct swap_iocb **plug)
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
1262                    };
1263
1264                  folio_set_reclaim(folio);
1265                  res = mapping->a_ops->writepage(&folio->page, &wbc);
1266                  if (res < 0)
1267                          handle_write_error(mapping, folio, res);
```

![Vector illustrations or tables on PDF page 1152](../images/page-1152-vector-snapshot.png)

<!-- page: 1153 -->

```text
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
Listing 12-26: mm/vmscan.c: pageout() Recap
```

pageout() 函数在此操作期间将 struct folio 标记为 PG_reclaim 标志，这将触发回写，进而设置 PG_writeback 标志并启动异步 I/O 以执行实际的磁盘写入。

在此之前，会调用 folio_clear_dirty_for_io()，该函数清除页簇的脏标志，并将指向该页簇的所有映射标记为只读，以便我们可以跟踪是否有其他操作使该页簇变脏，因为如果有其他操作使其变脏，它们将产生缺页异常（有关此过程的更多细节，请参阅第 10 章的清单 10-30）。

我们调用 struct address_space->a_ops 回调（这些回调被指定为 struct address_space_operations 对象）中的 writepage() 来写入单个页，以执行实际的回写。

**注意** 我们指定一次最多写入 SWAP_CLUSTER_MAX（硬编码为 32）个基础页——当写入非块设备（由文件系统中介）后端时，页写入会被批量处理，并在批次大小达到 SWAP_CLUSTER_MAX 时提交。我们不会详细检查文件系统的交换代码，但这个批次大小很重要，并且决定了内存回收中一般的批次大小（参见第 11 章）。

这就是交换逻辑发挥作用的地方，因为 shrink_page_list() 提供给 pageout() 的地址空间源自 folio_mapping()（参见清单 12-8），它显式检查页簇是否在交换缓存（swap cache）中，如果是，则返回 swapper 地址空间。

swapper 地址空间的地址空间操作在初始化时由 init_swap_address_space() 设置为 swap_aops，它将 writepage 回调设置为 swap_writepage()，这就是此处被调用的函数，我们在清单 12-27 中对其进行探讨（省略了超出范围的架构特定处理和 front-swap 逻辑）。

```text
177  /*
```

<!-- page: 1154 -->

```text
178   * We may have stale swap cache pages in memory: notice
179   * them here and get rid of the unnecessary final write.
180   */
181  int swap_writepage(struct page *page, struct writeback_control *wbc)
182  {
183          int ret = 0;
184
185          if (try_to_free_swap(page)) {
186                  unlock_page(page);
187                  goto out;
188           }
...
205          ret = __swap_writepage(page, wbc, end_swap_bio_write);
206  out:
207          return ret;
208  }
Listing 12-27: mm/page_io.c: swap_writepage()
```

swap_writepage() 函数首先尝试释放交换缓存，前提是通过 try_to_free_swap() 检查发现没有指向该页簇的已交换出引用（我们将在清单 12-31 和第 12.2.4 节中对其进行探讨）。如果是这样，我们退出而无需启动写入。否则，我们调用 __swap_writepage()，我们在清单 12-28 中对其进行探讨。

请注意，我们向 __swap_writepage() 传递一个指向 end_swap_bio_write() 的指针，以便在异步写入完成时调用它，并处理错误。

### 我们在清单 12-28 中检查 __swap_writepage()，省略了超出范围的调试检查和一个无关的注释。

```text
335  int __swap_writepage(struct page *page, struct writeback_control *wbc,
336                       bio_end_io_t end_write_func)
337  {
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
355           }
356
357          bio = bio_alloc(sis->bdev, 1,
358                          REQ_OP_WRITE | REQ_SWAP | wbc_to_write_flags(wbc),
359                          GFP_NOIO);
360          bio->bi_iter.bi_sector = swap_page_sector(page);
```

<!-- page: 1155 -->

```text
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
371  }
Listing 12-28: mm/page_io.c: __swap_writepage()
```

__swap_writepage() 中的逻辑引用了交换文件（swap file）的实现，由于这过于深入文件系统领域，我们不会详细探讨，但我们会从宏观的高层角度进行考察。

我们获取关于交换项（swap entry）的元数据，并确定是否应该调用包含该交换项的文件系统来执行回写，如果是这种情况，我们调用 swap_writepage_fs()。我们不会详细检查此函数，因为它同样很大程度上涉及文件系统逻辑。

如果不是这种情况，则我们分配一个 struct bio 对象（有关此对象的更多详细信息，请参见第 9 章的第 9.10.5 节）来描述将要异步执行的 I/O 操作，然后在 struct page 上设置 PG_writeback 标志以指示回写正在进行，并在通过 submit_bio() 提交块 I/O 操作之前解锁该页。

当异步 I/O 完成时调用的 end_swap_bio_write() 函数会调用 end_page_writeback()，后者进而调用 folio_end_writeback()（参见第 10 章的清单 ??），这很重要，因为它终止回写并调用 folio_rotate_reclaimable()，使该页簇成为下一个等待内存回收的对象——确保第 12.2.4 节中包含的逻辑在回写后立即执行。

### 12.2.4 释放已换出的页簇

最后，在换出（swap out）的回写被触发并完成之后，会调用 folio_rotate_reclaimable()，这会导致该页簇立即成为内存回收的对象。此时，我们可以观察到图 12-1 中 shrink_page_list() 调用 __remove_mapping() 以尝试从交换缓存（swap cache）中清除映射，并调用 free_unref_page_list() 以释放页簇本身。

我们不检查 free_unref_page_list() 周围的逻辑，因为这是一种通用的物理页簇释放机制，我们在第 2.9 节和第 2 章中已经涵盖。

然而，我们确实希望详细检查从交换缓存中移除页簇周围的逻辑。

因此，我们在清单 12-29 中检查 __remove_mapping() 中的核心逻辑和交换特定逻辑（省略了超出范围的工作集、cgroup 和非交换特定逻辑）。

```text
1285 /*
```

![Vector illustrations or tables on PDF page 1155](../images/page-1155-vector-snapshot.png)

<!-- page: 1156 -->

```text
1286   * Same as remove_mapping, but if the page is removed from the mapping, it
1287   * gets returned with a refcount of 0.
1288   */
1289 static int __remove_mapping(struct address_space *mapping, struct folio *folio
,
1290                              bool reclaimed, struct mem_cgroup *target_memcg)
1291 {
1292          int refcount;
...
1300          xa_lock_irq(&mapping->i_pages);
1301           /*
1302           * The non racy check for a busy page.
1303            *
1304           * Must be careful with the order of the tests. When someone has
1305           * a ref to the page, it may be possible that they dirty it then
1306           * drop the reference. So if PageDirty is tested before page_count
1307           * here, then the following race may occur:
1308            *
1309           * get_user_pages(&page);
1310           * [user mapping goes away]
1311           * write_to(page);
1312           *                              !PageDirty(page)    [good]
1313           * SetPageDirty(page);
1314           * put_page(page);
1315           *                              !page_count(page)   [good, discard it]
1316            *
1317           * [oops, our write_to data is lost]
1318            *
1319           * Reversing the order of the tests ensures such a situation cannot
1320           * escape unnoticed. The smp_rmb is needed to ensure the page->flags
1321           * load is not satisfied before that of page->_refcount.
1322            *
1323           * Note that if SetPageDirty is always performed via set_page_dirty,
1324           * and thus under the i_pages lock, then this ordering is not required
.
1325            */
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
```

<!-- page: 1157 -->

```text
...
1340                  __delete_from_swap_cache(folio, swap, shadow);
1341                  xa_unlock_irq(&mapping->i_pages);
1342                  put_swap_page(&folio->page, swap);
1343          } else {
...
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
Listing 12-29: mm/vmscan.c: __remove_mapping() Swap Logic
```

__remove_mapping() 函数通过 folio_ref_freeze() 开始冻结页簇的引用计数，该引用计数不能通过被映射到用户态或被内核使用而增加，否则冻结将失败。

到这一点为止，我们已经确定该页簇不是脏页，也不处于回写状态，因此它已经被换出到磁盘。

**注意** 我们在第 11 章关于内存回收中进一步探讨页簇冻结，但大体上，它原子地比较并交换预期的引用计数与零，确保我们不会与任何可能固定（pin）该页簇的操作发生竞争。解冻（unfreezing）会反转此操作。

我们显式检查页簇是否为脏页（因此处于不可释放的状态），如果是，则通过 folio_ref_unfreeze() 解冻并中止。

请注意描述更新引用计数和检查脏标志的仔细顺序的注释。

对于交换缓存项，我们通过 __delete_from_swap_cache() 从交换器（swapper）的 struct address_space 中删除该页簇，并清除其 PG_swapcache 标志，我们在清单 12-30 中检查此操作（省略了超出范围的调试检查），然后调用 put_swap_page() 以递减交换项上的引用。

```text
135  /*
136   * This must be called only on folios that have
137   * been verified to be in the swap cache.
138   */
139  void __delete_from_swap_cache(struct folio *folio,
140                          swp_entry_t entry, void *shadow)
141  {
142          struct address_space *address_space = swap_address_space(entry);
```

<!-- page: 1158 -->

```text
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
157           }
158          folio_clear_swapcache(folio);
159          address_space->nrpages -= nr;
160          __node_stat_mod_folio(folio, NR_FILE_PAGES, -nr);
161          __lruvec_stat_mod_folio(folio, NR_SWAPCACHE, -nr);
162  }
Listing 12-30: mm/swap_state.c: __delete_from_swap_cache()
```

__delete_from_swap_cache() 通过 swap_address_space()（参见清单 12-4）查找相应的交换器 struct address_space，并通过 swp_offset()（参见清单 12-6）获取其索引，然后执行 xarray 遍历，将条目设置为影子值（shadow value）。

影子值涉及工作集追踪逻辑（workout set tracing logic），这超出了本书的范围，因此为了论述方便，我们可以将其视为 NULL（实际上它通常就是 NULL）。

struct page->private 字段对于每个子页（subpage）都会被清除，以便不再引用此交换条目，并且 folio 的 PG_swapcache 标志会被清除，随后相应地更新统计数据。

请注意，这并不会释放该 folio，shrink_page_list() 逻辑会单独执行此操作，它将待删除的 folio 进行批量处理，并将其传递给 free_unref_page_list()。

从交换缓存中潜在移除交换条目的另一种方式是 try_to_free_swap()，我们在清单 12-31 中对其进行考察（省略了调试检查和电源管理逻辑）。

```text
1586 /*
1587   * If swap is getting full, or if there are no more mappings of this page,
1588   * then try_to_free_swap is called to free its swap space.
1589   */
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

```text
1600                  return 0;
...
1620          delete_from_swap_cache(folio);
1621          folio_set_dirty(folio);
1622          return 1;
1623 }
Listing 12-31: mm/swapfile.c: try_to_free_swap()
```

try_to_free_swap() 函数执行一系列健全性检查，以确保操作是在一个位于交换缓存中、尚未开始回写且至少有一个对被换出 folio 的引用（通过 folio_swapped() 检查）的 folio 上进行的，然后调用 delete_from_swap_cache()，我们在清单 12-32 中对其进行考察。

```text
225  /*
226   * This must be called only on folios that have
227   * been verified to be in the swap cache and locked.
228   * It will never put the folio into the free list,
229   * the caller has a reference on the folio.
230   */
231  void delete_from_swap_cache(struct folio *folio)
232  {
233          swp_entry_t entry = folio_swap_entry(folio);
234          struct address_space *address_space = swap_address_space(entry);
235
236          xa_lock_irq(&address_space->i_pages);
237          __delete_from_swap_cache(folio, entry, NULL);
238          xa_unlock_irq(&address_space->i_pages);
239
240          put_swap_page(&folio->page, entry);
241          folio_ref_sub(folio, folio_nr_pages(folio));
242  }
Listing 12-32: mm/swap_state.c: delete_from_swap_cache()
```

delete_from_swap_cache() 函数通过 folio_swap_entry()（参见清单 12-9）获取与 struct folio 关联的 swp_entry_t，然后通过 swap_address_space()（参见清单 12-4）获取交换器 struct address_space。在获取 struct address_space->i_pages xarray 的锁之后，调用 __delete_from_swap_cache()（参见清单 12-30）以执行从交换缓存中的实际移除，然后调用 put_swap_page() 以减少交换条目的引用，并通过 folio_ref_sub() 减少 folio 的引用计数。

## 12.3 换入（Swapping In）

我们已经考察了换出（swapping out），并在第 12.2.2 节中观察到，我们将被换出映射的 PTE 页表项替换为

<!-- page: 1160 -->

一种架构特定的 swp_entry_t 编码，该编码描述了发生缺页异常的页位于哪个交换文件以及在该文件中的偏移量，同时还包含一些交换标志。

因此，换入发生的时间点非常明确——当在被换出的页上发生缺页异常时。并且从 PTE 中，我们能够确定该页可能被换出到交换文件的哪个位置，或者该页位于交换缓存的哪个位置。

**注意** 交换缓存存在的原因恰恰是因为缺页异常可能在任何时间发生，而回写到磁盘需要时间才能完成，因此我们必须既向缺页异常处理机制指示被换出的页应在交换空间中查找，同时也暂时将该 folio 存储在交换缓存中。

### 12.3.1 对换出页的缺页异常

我们在第 6 章中详细考察了缺页异常机制，但请注意，确定缺页性质的位置发生在 handle_pte_fault() 中。当 PTE 非空但被标记为不存在（non-present）时，它确定该缺页异常是由内存被换出（swapped out）引起的（关于各种页表标志（包括 present 标志）的详细信息，请参阅第 3 章“虚拟内存”）。

随后，这会调用 do_swap_page() 来处理该缺页异常，我们从清单 12-33 开始对其进行考察（省略了范围外的非交换条目逻辑、cgroup 逻辑、工作集逻辑、硬件页中毒逻辑、内核同页合并（KSM）逻辑、错误检查、userfaultfd 处理以及特定于架构的缓存刷新逻辑）。

```text
3710 /*
3711   * We enter with non-exclusive mmap_lock (to exclude vma changes,
3712   * but allow concurrent faults), and pte mapped but not yet locked.
3713   * We return with pte unmapped and unlocked.
3714   *
3715   * We return with the mmap_lock locked or unlocked in the same cases
3716   * as does filemap_fault().
3717   */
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

```text
...
3758          /* Prevent swapoff from happening to us. */
3759          si = get_swap_device(entry);
3760          if (unlikely(!si))
3761                  goto out;
3762
3763          page = lookup_swap_cache(entry, vma, vmf->address);
3764          swapcache = page;
Listing 12-33: mm/memory.c: do_swap_page() Preface
```

我们在 do_swap_page() 中通过初始化局部变量并使用 pte_to_swp_entry() 从 PTE 获取 swp_entry_t 开始（详细信息请参阅清单 12-14 和第 12.1.3 节）。

然后，我们通过 get_swap_device() 获取有关交换空间的元数据，并对交换文件增加引用计数，以确保在我们下方不会执行 swapoff()。

**注意** 我们不会深入探讨 mm/swapfile.c 的实现细节，因为这些内容迅速变成了文件系统逻辑的范畴，而非内存管理。

然后，我们通过 lookup_swap_cache() 检查交换缓存，以查看该页是否仍位于交换缓存中，我们在清单 12-39 和第 12.3.2 节中详细考察了这一点。如果我们在交换缓存中找到了该页，则无需从磁盘读取，只需考虑清单 12-35 中所示的边缘情况后，即可直接从交换缓存映射该页并继续处理。

### 否则，我们必须从磁盘读取，其逻辑我们在清单 12-34 中进行了考察。

```text
3766          if (!page) {
3767                  if (data_race(si->flags & SWP_SYNCHRONOUS_IO) &&
3768                      __swap_count(entry) == 1) {
3769                          /* skip swapcache */
3770                          page = alloc_page_vma(GFP_HIGHUSER_MOVABLE, vma,
3771                                                                vmf->address);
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
3794                            }
3795                  } else {
3796                          page = swapin_readahead(entry, GFP_HIGHUSER_MOVABLE,
```

<!-- page: 1162 -->

```text
3797                                                       vmf);
3798                          swapcache = page;
3799                    }
3800
3801                  if (!page) {
3802                            /*
3803                           * Back out if somebody else faulted in this pte
3804                           * while we released the pte lock.
3805                              */
3806                          vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd,
3807                                          vmf->address, &vmf->ptl);
3808                          if (likely(pte_same(*vmf->pte, vmf->orig_pte)))
3809                                  ret = VM_FAULT_OOM;
3810                          goto unlock;
3811                    }
3812
3813                  /* Had to read the page from swap area: Major fault */
3814                  ret = VM_FAULT_MAJOR;
3815                  count_vm_event(PGMAJFAULT);
...
3824           }
3825
3826          locked = lock_page_or_retry(page, vma->vm_mm, vmf->flags);
3827
3828          if (!locked) {
3829                  ret |= VM_FAULT_RETRY;
3830                  goto out_release;
3831           }
Listing 12-34: mm/memory.c: do_swap_page() Reading From Disk
```

如果交换设备指示执行同步 I/O 更高效（如交换设备元数据中指定的 SWP_SYNCHRONOUS_IO 标志所示），并且我们是唯一引用此交换条目的实体，那么我们采取直接路径，完全绕过交换缓存，直接从交换空间读取该页。

我们通过 alloc_page_vma() 分配一个用户页，设置 locked 和 swap-backed 标志，并通过 lru_cache_add() 将其添加到适当的 LRU 列表中（有关 LRU 列表的更多信息，请参阅第 11 章第 11.2 节）（这最终会调用 folio_add_lru()，参见第 11 章中的清单 11-88）。

然后，我们调用 swap_readpage()，指定应同步执行读取。在此之前，我们通过 set_page_private() 将 struct page->private 设置为描述此交换条目的 swp_entry_t 值，并在之后将其清除。

我们在第 12.3.3 节的清单 12-40 中考察了 swap_readpage()。在通常的情况下，我们不执行同步预读，而是执行“交换预读”（swap readahead），类似于页缓存预读，即

<!-- page: 1163 -->

读取超出请求范围的额外页，以预期用户近期可能需要这些页。

这是通过 swapin_readahead() 执行的，我们在列表 12-41 和第 12.3.3 节中对其进行了考察。在这种情况下，我们将 swapcache 赋值为检索到的页，以记录 swapin_readahead() 函数调用已将此页放入交换缓存这一事实。

然后，我们考虑内存不足导致无法分配页，或者在 swapin_readahead() 中发生竞争的情况。

我们通过锁定 PTE 并检查 PTE 是否与我们发生缺页异常时的 PTE 相匹配来确定发生了哪种情况——如果不匹配，说明我们被竞争了；否则，说明我们内存不足，并通过将返回值更新为 VM_FAULT_OOM 来指示这一点（有关缺页异常机制整体的详细信息，请参阅第 6 章）。

在这两种未能获取页的情况下，我们都中止缺页异常并退出。

最后，如果成功检索到页，我们将其计为一次主要缺页异常（major fault），即导致 I/O 的缺页异常。

**注意** 在启动异步 I/O 以从交换空间检索数据的情况下，我们检索到的 struct page 将被锁定且未设置 PG_uptodate 标志——也就是说，该页已分配但尚未从交换空间读取。

清单 12-35 的最后几行至关重要——我们尝试通过 lock_page_or_retry() 获取刚刚获得的页的锁，该函数会检查以确定我们是否可以直接重试缺页异常，并释放 struct mm_struct->mmap_lock，以避免对其产生不必要的竞争（有关更多细节，请参阅第 6.2 节和第 6 章）。

如果我们稍后可以简单地重试，lock_page_or_retry() 将返回 false，否则它将等待直到锁可用（有关此机制如何工作的详细信息，请参阅第 9.11 节）。为什么在这里等待锁如此关键？在执行异步 I/O 的情况下（这是更可能的情况），该页将被锁定，并且只有在数据被读入内存时才会解锁（此时将在页簇上设置 PG_uptodate 标志）。

有关如何从磁盘将数据读取到页簇的更多详细信息，请参阅第 9 章的第 9.6 节。

因此，此锁充当屏障——在此之前，该页可能不包含已交换出的数据；在此之后，要么包含该数据，要么指示重试，要么发生了错误。

如果需要重试，我们在返回值中设置 VM_FAULT_RETRY 以中止，从而向缺页异常机制指示应重试该缺页异常（有关缺页异常机制的更多详细信息，请参阅第 6 章）。

对于从磁盘读取已交换出的数据，我们考虑清单 12-35 中所示的边缘情况。

```text
3833          if (swapcache) {
```

<!-- page: 1164 -->

```text
3834                    /*
3835                   * Make sure try_to_free_swap or swapoff did not release the
3836                   * swapcache from under us.  The page pin, and pte_same test
3837                   * below, are not enough to exclude that.  Even if it is still
3838                   * swapcache, we need to check that the page's swap has not
3839                   * changed.
3840                     */
3841                  if (unlikely(!PageSwapCache(page) ||
3842                               page_private(page) != entry.val))
3843                          goto out_page;
...
3858                    /*
3859                   * If we want to map a page that's in the swapcache writable,
we
3860                   * have to detect via the refcount if we're really the
exclusive
3861                   * owner. Try removing the extra reference from the local LRU
3862                   * pagevecs if required.
3863                     */
3864                  if ((vmf->flags & FAULT_FLAG_WRITE) && page == swapcache &&
3865                      !PageKsm(page) && !PageLRU(page))
3866                          lru_add_drain();
3867           }
...
3871           /*
3872           * Back out if somebody else already faulted in this pte.
3873            */
3874          vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd, vmf->address,
3875                            &vmf->ptl);
3876          if (unlikely(!pte_same(*vmf->pte, vmf->orig_pte)))
3877                  goto out_nomap;
3878
3879          if (unlikely(!PageUptodate(page))) {
3880                  ret = VM_FAULT_SIGBUS;
3881                  goto out_nomap;
3882           }
...
3895           /*
3896           * Check under PT lock (to protect against concurrent fork() sharing
3897           * the swap entry concurrently) for certainly exclusive pages.
3898            */
3899          if (!PageKsm(page)) {
...
3904                  exclusive = pte_swp_exclusive(vmf->orig_pte);
3905                  if (page != swapcache) {
3906                            /*
3907                           * We have a fresh page that is not exposed to the
```

<!-- page: 1165 -->

```text
3908                           * swapcache -> certainly exclusive.
3909                              */
3910                          exclusive = true;
3911                  } else if (exclusive && PageWriteback(page) &&
3912                            data_race(si->flags & SWP_STABLE_WRITES)) {
3913                            /*
3914                           * This is tricky: not all swap backends support
3915                           * concurrent page modifications while under writeback
.
3916                              *
3917                           * So if we stumble over such a page in the swapcache
3918                           * we must not set the page exclusive, otherwise we
can
3919                           * map it writable without further checks and modify
it
3920                           * while still under writeback.
3921                              *
3922                           * For these problematic swap backends, simply drop
the
3923                           * exclusive marker: this is perfectly fine as we
start
3924                           * writeback only if we fully unmapped the page and
3925                           * there are no unexpected references on the page
after
3926                           * unmapping succeeded. After fully unmapped, no
3927                           * further GUP references (FOLL_GET and FOLL_PIN) can
3928                           * appear, so dropping the exclusive marker and
mapping
3929                           * it only R/O is fine.
3930                              */
3931                          exclusive = false;
3932                    }
3933           }
Listing 12-35: mm/memory.c: do_swap_page() Edge Case Handling
```

现在我们持有该页的锁，首先考虑已设置交换缓存的情况，检查以确保该页没有在我们脚下从交换缓存中释放，或者如果它仍然是交换缓存页，则确保它引用的是我们发生缺页异常的同一个交换项；如果这两种情况之一不成立，则中止。

然后，我们仔细确保页簇没有升高的引用计数，因为在写缺页异常的情况下，我们需要明确知道是否独占映射该条目。

如果某些内容位于待刷新到相应 LRU 的页簇批次（以前称为 lruvec）中，我们将其刷新到相应的 LRU 列表（有关此机制的更多信息，请参阅第 11 章的第 11.7.12 节关于页簇批次排空和第 11.2 节）——其结果是降低引用计数，以便

<!-- page: 1166 -->

确保在稍后确定页簇是否被独占引用时避免假阴性。

接下来，我们获取页表项（PTE）的锁，使其稳定，然后立即检查以确保它没有因竞争而在我们脚下发生变化。如果发生了变化，我们中止。此外，如果此时该页未标记为 PG_uptodate，则我们在从磁盘读取交换数据时必须已遇到错误，因此中止，并指示应向发生缺页异常的进程发送终止性的 SIGBUS 信号。

最后，我们仔细确定该页是否确实被独占映射。我们根据通过 pte_swp_exclusive() 检索到的已交换出页的情况，将此编码到一个交换标志中。

如果交换缓存与我们正在添加映射的页不匹配，那么我们知道这是一个新分配的页，因此根据定义必须被独占映射。

否则，我们考虑 pte_swp_exclusive() 指示该页确实被独占映射，但也处于回写过程中，并且需要稳定写入的情况，如 SWP_STABLE_WRITES 标志所示。

在这种情况下，即使其他方面指示该页被独占映射，我们也必须避免指示该页被独占映射，否则我们将简单地使映射可写，而交换后端（无法处理在回写到磁盘时交换被修改的情况）可能会遇到这种情况。我们通过简单地不认为在这些条件下页簇被独占映射来避免这种情况。

在处理完这些边缘情况后，我们继续映射换入的页，并适当地释放交换空间和交换缓存。我们在清单 12-36 中对此进行考察。

```text
3935           /*
3936           * Remove the swap entry and conditionally try to free up the
swapcache.
3937           * We're already holding a reference on the page but haven't mapped it
3938           * yet.
3939            */
3940          swap_free(entry);
3941          if (should_try_to_free_swap(page, vma, vmf->flags))
3942                  try_to_free_swap(page);
3943
3944          inc_mm_counter_fast(vma->vm_mm, MM_ANONPAGES);
3945          dec_mm_counter_fast(vma->vm_mm, MM_SWAPENTS);
3946          pte = mk_pte(page, vma->vm_page_prot);
3947
3948           /*
3949           * Same logic as in do_wp_page(); however, optimize for pages that are
3950           * certainly not shared either because we just allocated them without
3951           * exposing them to the swapcache or because the swap entry indicates
3952           * exclusivity.
3953            */
3954          if (!PageKsm(page) && (exclusive || page_count(page) == 1)) {
```

<!-- page: 1167 -->

```text
3955                  if (vmf->flags & FAULT_FLAG_WRITE) {
3956                          pte = maybe_mkwrite(pte_mkdirty(pte), vma);
3957                          vmf->flags &= ~FAULT_FLAG_WRITE;
3958                          ret |= VM_FAULT_WRITE;
3959                    }
3960                  rmap_flags |= RMAP_EXCLUSIVE;
3961           }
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
3985                    /*
3986                   * Hold the lock to avoid the swap entry to be reused
3987                   * until we take the PT lock for the pte_same() check
3988                   * (to avoid false positives from pte_same). For
3989                   * further safety release the lock after the swap_free
3990                   * so that the swap count won't change under a
3991                   * parallel locked swapcache.
3992                     */
3993                  unlock_page(swapcache);
3994                  put_page(swapcache);
3995           }
3996
3997          if (vmf->flags & FAULT_FLAG_WRITE) {
3998                  ret |= do_wp_page(vmf);
3999                  if (ret & VM_FAULT_ERROR)
4000                          ret &= VM_FAULT_ERROR;
4001                  goto out;
4002           }
Listing 12-36: mm/memory.c: do_swap_page() Mapping Page and Freeing Swap
```

我们首先通过 swap_free() 释放与底层交换文件关联的交换项（由于我们更倾向于文件系统代码，因此不会像处理底层交换文件逻辑的其他部分那样详细检查这一点），然后尝试通过 try_to_free_swap() 释放交换缓存（如果这样做有意义的话）（参见第 12.2.4 节中的清单 12-31）。

### 我们通过 should_try_to_free_swap() 来确定是否应该这样做，我们在清单 12-37 中对此进行了检查。

```text
3638 static inline bool should_try_to_free_swap(struct page *page,
```

<!-- page: 1168 -->

```text
3639                                             struct vm_area_struct *vma,
3640                                             unsigned int fault_flags)
3641 {
3642          if (!PageSwapCache(page))
3643                  return false;
3644          if (mem_cgroup_swap_full(page) || (vma->vm_flags & VM_LOCKED) ||
3645              PageMlocked(page))
3646                  return true;
3647           /*
3648           * If we want to map a page that's in the swapcache writable, we
3649           * have to detect via the refcount if we're really the exclusive
3650           * user. Try freeing the swapcache to get rid of the swapcache
3651           * reference only in case it's likely that we'll be the exlusive user.
3652            */
3653          return (fault_flags & FAULT_FLAG_WRITE) && !PageKsm(page) &&
3654                  page_count(page) == 2;
3655 }
Listing 12-37: mm/memory.c: should_try_to_free_swap()
```

should_try_to_free_swap() 首先检查页是否被标记为交换缓存——当然，如果没有，我们就无法将其从交换缓存中释放，因此指示为 false。

然后，如果页已被 mlock() 标记为保持在内存中驻留，那么它根本不能被交换出去，因此将其保留在交换缓存中完全没有意义，所以在这种情况下我们指示应该释放它。

最后，我们考虑写缺页异常的情况，其中交换缓存是持有此页引用的唯一其他实体，如果是这样，那么释放交换缓存项以丢弃此引用是有意义的，以便页具有独占映射。

**注意** 我们在写缺页异常的情况下对独占映射非常谨慎，因为如果映射不是独占的，我们稍后会调用 do_wp_page()，如果情况如此，这可能会导致页被复制。

回到清单 12-36 中探索的 do_swap_page() 部分，在我们潜在地释放交换缓存项之后，我们相应地更新统计信息以记录交换入，并建立一个指向读入页的新页表项（PTE）。

接下来，确保我们准确确定我们是否独占映射的所有艰苦工作都得到了回报，因为我们检查是否已明确确定这是一个独占映射（通过 exclusive 布尔变量），或者页簇的引用计数是否等于一，如 page_count() 所检查的那样。

如果情况如此，并且这是一个写缺页异常，我们简单地通过 maybe_mkwrite() 使 PTE 可写（这里的“maybe”指的是我们双重检查包含的 struct vm_area_struct (VMA) 是否设置了 VM_WRITE 标志，表明它可以被写入），清除 FAULT_FLAG_WRITE 缺页标志

<!-- page: 1169 -->

并在返回值中设置 VM_FAULT_WRITE，以简单地使映射变为可写。

我们还在稍后将页簇添加到反向映射时设置 RMAP_EXCLUSIVE 标志，以向此逻辑表明这是一个独占映射。

接下来，我们恢复之前设置在映射上的任何软脏标志，如存储此信息的交换标志所示。

我们通过 page_add_anon_rmap() 将此页添加到反向映射（参见第 7.0.12 节中的清单 7-21 和第 7 章以获取此功能的详细处理），最后通过 set_pte_at() 设置 PTE（参见第 3 章以获取更多关于页表的信息）。

随着页从缓存中读取，添加到反向映射并设置好 PTE，我们现在可以解锁该页。我们还检查是否持有一个现在冗余的交换缓存页的引用，如果是，我们就释放它。

最后，如果缺页上设置了 FAULT_FLAG_WRITE 标志，即这是一个写缺页异常但非独占，那么我们必须将其作为写时复制缺页异常处理，由 do_wp_page() 处理（参见第 6.9 节中的清单 6-36 和第 6 章以获取此功能的详细探索）。随着交换页现在从磁盘或交换缓存中读入，并且指向它的 PTE 已安装到位，我们只需要检查清理和错误情况，我们在清单 12-38 中对此进行了探索。

```text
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
3950           }
3951          if (si)
3952                  put_swap_device(si);
3953          return ret;
3954 }
Listing 12-38: mm/memory.c: do_swap_page() Suffix
```

如果换入操作正确执行，或者我们提前退出，我们将撤销 PTE 锁，丢弃对交换设备的任何引用，并返回我们在整个操作过程中计算出的缺页异常处理值。

如果映射失败导致出现错误，我们将释放 PTE 锁，如有必要解锁该页，并丢弃对该页的引用

<!-- page: 1170 -->

如有必要，然后对交换缓存页执行相同操作（如果它不同），并如有必要丢弃对交换设备的引用，最后返回指定的缺页异常处理返回值。

这仅仅是镜像了函数成功路径上的清理操作，同时考虑到错误路径尚未有机会自行执行这些清理。

至此，我们完成了对换页异常机制的分析，该机制是内存被换出后重新换入的手段，或者如果尚未成功换出，则简单地从交换缓存中检索。

**注意** 如果在写盘完成之前从交换缓存中检索页，我们会标记该交换项为已清除且可供其他通过 swap_free() 换出的实体复用，这意味着我们不会不必要地占用交换空间。

### 12.3.2 在交换缓存中查找页簇

在 do_swap_page() 中，我们尝试通过 lookup_swap_cache() 在交换缓存中查找该页，我们在清单 12-39 中检查了该函数（省略了超出范围的大页逻辑）。

```text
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

```text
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
Listing 12-39: mm/swap_state.c: lookup_swap_cache()
```

我们首先通过 get_swap_device() 固定交换设备，如果这返回 NULL，表明我们无法固定，我们也返回 NULL，表明未能找到交换缓存项。

接下来，我们利用为换页进程使用 struct address_space 对象这一事实，利用页缓存的 find_get_page() 函数，该函数最终调用 __filemap_get_folio()（有关更多细节，请参见第 9.5.3 节中的清单 9-49 和第 9 章）以在 struct address_space 的 xarray 中查找该页。

完成此操作后，我们通过 put_swap_device() 丢弃对交换设备的引用。

函数的其余部分涉及交换预读，我们将在第 12.3.3 节中更详细地探讨这一主题，但这与页缓存的预读逻辑类似，即我们将一批页簇读入交换缓存，并用 PG_readahead 标志标记各个页，以便当从交换缓存中检索到该页时，表明我们应该触发对更多页簇的读取。

对于交换预读，我们不会立即执行此操作，而是简单地记录我们应当在下次从交换空间读取时读取更多页这一事实。

交换预读实现这一目标的方法是在每次遇到 PG_readahead 标志时，增加要预读的页簇数量。

有两种可用的交换预读算法——集群预读和 VMA 预读。前者读取连续的交换槽位，后者读取连续的虚拟页。

<!-- page: 1172 -->

集群预读比 VMA 预读效率低，因为用户在虚拟地址空间中顺序读取数据，，然而对于慢速旋转设备（如硬盘，而非 SSD，对于后者，突发的小随机访问问题较小）而言，它在磁盘访问方面更有效率。

函数 swap_use_vma_readahead() 确定使用哪一种，它基于一个 sysfs 可调标志，允许用户完全禁用交换预读（enable_vma_readahead），以及基于旋转介质的交换文件数量计数（nr_rotate_swap）——如果此值大于零，则禁用 VMA 预读。

VMA 预读状态存储在 struct vm_area_struct->swap_readahead_info 中，可以使用宏 GET_SWAP_RA_VAL() 检索（并通过 SWAP_RA_VAL() 生成）。

此状态值编码了三个整数——窗口大小（可以通过 SWAP_RA_WIN() 从预读值中提取）、设置 PG_readahead 的页簇被命中的次数（可以通过 SWAP_RA_HITS() 从预读值中获取），以及一个基础页对齐地址（可以通过 SWAP_RA_ADDR() 从预读值中获取）。

请注意，默认情况下，GET_SWAP_RA_VAL() 编码了一个命中计数为四、其余为零的值，以提供初始要检索的页簇数量。

我们将在第 12.3.3 节中更详细地探讨其工作原理，但回到清单 12-39 中的 lookup_swap_cache()，我们观察到，如果启用了 VMA 预读，并且查找到的页簇确实设置了 PG_readahead 标志，我们简单地增加命中计数（最多到 SWAP_RA_HITS_MAX），同时保留现有的窗口大小和我们查找的地址。

否则，如果未设置 PG_readahead 标志，我们简单地更新地址值为我们刚刚查找到的值。

如果未启用 VMA 预读（或未指定 VMA），我们更新 swapin_readahead_hits 原子静态值，该值被集群预读算法使用。

最后，如果我们找到了页，我们返回检索到的页。

### 12.3.3 从磁盘读取换出的页簇

当直接从磁盘读取换出的页时，我们使用 swap_readpage() 函数，我们在清单 12-40 中对其进行考察（省略了工作集、延迟记账、前端交换逻辑和调试断言）。

```text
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

```text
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
495           * Keep this task valid during swap readpage because the oom killer
may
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
Listing 12-40: mm/page_io.c: swap_readpage()
```

与 __swap_writepage() 类似，由于 swap_readpage() 的实现更偏向于文件 I/O 逻辑而非内存管理，因此我们不会深入探讨其细节。

<!-- page: 1174 -->

我们首先检查交换设备上是否设置了 SWP_FS_OPS，这表明交换操作应通过文件系统传递。在这种情况下，我们将操作委托给 swap_readpage_fs()。为了简洁起见，我们将不详细考察此函数。

如果交换设备通过 SWP_SYNCHRONOUS_IO 标志表明顺序访问数据更高效，那么我们直接通过 bdev_read_page() 读取该页。

最终，我们生成一个 struct bio 对象（有关此对象的更多详细信息，请参阅第 9 章的第 9.10.5 节），并通过 submit_bio() 将其提交给块设备。

如果指定了 synchronous 参数，那么我们在等待 IO 通过 blk_io_schedule() 完成期间，将任务置于不可中断睡眠状态。

总体而言，该函数最终调用块 I/O 层从磁盘读取数据，除非设置了 synchronous，否则为异步读取。

当执行由 do_swap_page() 发起的预读时，会调用 swapin_readahead() 函数。我们在清单 12-41 中对此进行探索。

```text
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
Listing 12-41: mm/swap_state.c: swapin_readahead()
```

swapin_readahead() 函数使用 swap_use_vma_readahead()（如第 12.3.2 节所述）来确定是通过 swap_cluster_readhead()（如列表 ?? 所示）执行簇预读（在第 12.3.4 节中探讨），还是通过 swap_vma_readahead()（如清单 12-48 所示）执行 VMA 预读（在第 12.3.5 节中探讨）。

read_swap_cache_async() 辅助函数用于分配一个页，将其读入交换缓存，然后从磁盘将换出的数据读入该页，可选地以同步方式进行。我们在清单 12-42 中对其进行考察。

```text
507  /*
```

<!-- page: 1175 -->

```text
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
Listing 12-42: mm/swap-state.c: read_swap_cache_async()
```

### 最终，read_swap_cache_async() 函数封装了 __read_swap_cache_async()，我们在清单 12-43 中对其进行考察。

这会分配一个页并将其添加到交换缓存中。如果成功，我们通过 swap_readpage() 从磁盘读取数据到该页中，我们在清单 12-40 中对其进行了考察。

### 我们在清单 12-43 中考察 __read_swap_cache_async()（省略了超出范围的工作集和 cgroup 逻辑）。

```text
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

```text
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
456                   * Swap entry may have been freed since our caller observed it
.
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

```text
475
476           /*
477           * The swap entry is ours to swap in. Prepare the new page.
478            */
479
480          __SetPageLocked(page);
481          __SetPageSwapBacked(page);
...
486          /* May fail (-ENOMEM) if XArray node allocation failed. */
487          if (add_to_swap_cache(page, entry, gfp_mask & GFP_RECLAIM_MASK, &
shadow))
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
Listing 12-43: mm/swap-state.c: __read_swap_cache_async()
```

在 __read_swap_cache_async() 中，我们立即进入一个循环，该循环用于考虑我们可能会与其他交换操作发生竞争的情况，如果发生这种情况，我们希望重试我们的操作。

我们首先通过 find_get_page() 查看交换缓存，以检查该页是否已经存在（这最终会调用 __filemap_get_folio()（有关更多详细信息，请参阅第 9.5.3 节和章节 9 中的清单 9-49），再次利用我们使用 struct address_space 对象维护交换缓存这一事实，因此可以在这里重用此页缓存功能。

在整个查找过程中，我们通过 get_swap_device() 确保交换设备被固定，如果设备变得不可用，则退出。

如果该页存在于交换缓存中，我们将其返回。否则，我们必须将一个页添加到交换缓存中，位置由指示我们要读取的 entry 中编码的 swp_entry_t 值指定。

如果我们看到该位置没有交换出的内容，并且交换缓存已启用，则跳过预读。存在一种竞争条件，意味着如果交换缓存被禁用，我们不能这样做，正如前面的注释所暗示的那样。

然后我们通过 alloc_page_vma() 分配一个页以添加到交换缓存中（有关物理页分配的更多信息，请参阅第 2 章），如果无法做到这一点，则返回 NULL。

<!-- page: 1178 -->

我们通过 swapcache_prepare() 调用交换文件特定的逻辑，以准备将此条目添加到交换缓存中。我们不会详细探讨这一点，因为交换文件实现的具体细节超出了范围（它更接近文件系统代码而非内存管理），但重要的是要注意这可能会导致错误，特别是如果交换条目在我们脚下被释放的话。

如果没有发生错误，则我们跳出循环。如果确实发生了错误，则我们通过减少其引用计数来释放该页，然后确定错误是否确实是条目在此期间被释放（由 EEXIST 指示），如果不是，我们退出并返回 NULL，否则我们等待一段时间，循环回来并重试。

在循环退出后，我们现在准备就绪，可以准备文件并将其添加到交换缓存中。我们将其标记为锁定和交换支持（它将保持锁定状态，直到在其他地方从磁盘读取数据到其中），然后通过 add_to_swap_cache() 将其添加到交换缓存中（参见清单 12-22）。

如果失败，我们释放状态并返回错误；否则，我们通过 lru_cache_add() 将其添加到适当的 LRU 列表中（有关 LRU 列表的更多信息，请参阅第 11 章中的第 11.2 节）（这最终会调用 folio_add_lru()，参见同样在第 11 章中的清单 11-88）。

### 12.3.4 交换簇预读

交换簇预读（Swap cluster readahead）是一种简单的预读方法，它使用原子静态值 `swapin_readahead_hits` 来跟踪在从交换缓存（swap cache）查找页时遇到 `PG_readahead` 标志的次数（该标志由预读逻辑在读取一定数量的页后设置，此时逻辑判断加载另一批页是高效的）。

然后，该值被用于确定每批中还要预读多少页。

簇预读在 `swap_cluster_readhead()` 中实现，我们在清单 ?? 中对其进行考察（省略了作用域外的块插件逻辑）。

```text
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

```text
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

```text
655          lru_add_drain();        /* Push any new pages onto the LRU now */
656  skip:
...
658          return read_swap_cache_async(entry, gfp_mask, vma, addr, do_poll, NULL
);
659  }
Listing 12-44: mm/swap_state.c: swap_cluster_readhead()
```

`swap_cluster_readhead()` 中的方法很简单，我们使用 `swapin_readahead_hits` 来确定要从连续的交换槽位中预读多少页，然后读取这些页。

我们通过 `swapin_nr_pages()` 来确定要读取多少页，我们稍后将在清单 12-45 中对其进行考察。

返回的值将是 2 的幂，因此通过减去 1，我们得到一个位掩码，可以使用它来计算起始偏移量和结束偏移量，从而描述一个与簇大小对齐且等于其大小的范围。

我们考虑到存储在交换文件中的第一页（即索引为 0 的页）是元数据头这一事实，如果起始偏移量被掩码为零，则进行偏移调整，并根据交换文件的大小限制结束偏移量。

然后，我们遍历每个条目，分配一个新页从磁盘读取，并通过 `__read_swap_cache_async()` 将其添加到交换缓存（参见清单 12-43），如果分配成功，则通过 `swap_readpage()` 发起从磁盘到该内存的读取（参见清单 12-40）。

对于每个不是第一页的页，我们设置 `PG_readahead` 标志，以便这会导致 `lookup_swap_cache()`（参见清单 12-39）增加 `swapin_readahead_hits`。

在每次循环之后，我们降低页的引用计数，然后通过 `lru_add_drain()` 强制任何批处理操作将页放入 LRU 列表（有关 LRU 列表的更多详细信息，请参见第 11 章第 11.2 节）（参见第 11.7.12 节和第 11 章中的清单 11-110）。最后，我们通过 `read_swap_cache_async()` 确保触发预读的那个页被读入，我们在第 12.3.3 节的清单 12-42 中对其进行考察。

我们在清单 12-45 中考察 `swapin_nr_pages()`。

```text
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

```text
582          if (!hits)
583                  WRITE_ONCE(prev_offset, offset);
584          atomic_set(&last_readahead_pages, pages);
585
586          return pages;
587  }
Listing 12-45: mm/swap_state.c: swapin_nr_pages()
```

`swapin_nr_pages()` 函数由多个静态变量参数化。第一个是 `page_cluster`，它确定在簇预读模式下要预读的最大 2 的幂次页数量。

这是在 Linux 内核生命周期早期由 `swap_setup()` 设置的，我们在清单 12-46 中对其进行考察。

```text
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
Listing 12-46: mm/swap.c: swap_setup()
```

`swap_setup()` 函数将要在 `page_cluster` 中预读的 2 的幂次页数量设置为 2（如果系统中可用内存为 16 兆字节或更少），或设置为 3（如果内存更多），以便在低内存设备上节省内存。

这意味着对于极低内存系统，最大预读页数为 4 页，对于其他系统则为 8 页。

请注意，也可以通过 sysctl 可调参数 `vm.page-cluster` 更新此值，以自定义控制簇预读。

**注意** 我们还在 VMA 预读中使用此值来确定要预读的最大页数，参见第 12.3.5 节中的 `swap_ra_info()` 以了解如何使用它。

回到 `swapin_nr_pages()` 和清单 12-45，我们看到如果用户将 `page_cluster` 设置为零，则我们返回 1，表示实际上不应进行预读。

<!-- page: 1182 -->

在考虑完这一边缘情况后，我们随后原子地将 swapin_readahead_hits 交换为零，从而重置该值，并因此获取设置了 PG_readahead 标志的页的命中次数（即用于交换集群预读，也就是之前所有被预读的页）。

如果之前未设置，swapin_readahead_hits 的值默认为四，以确保第一次集群预读能够一次性读入合理数量的页。

我们保留一个函数作用域的静态变量 prev_offset，用于跟踪在交换文件中最后一次遇到无命中时的偏移量，这应当等同于预读范围的起始位置。

同样，我们在函数作用域的静态变量 last_readahead_pages 中跟踪我们计算出的最后一次应该预读的页数。

有了这些值，我们将最后已知的这些值以及偏移量、命中次数和最大预读页数传递给 __swapin_nr_pages()（参见清单 12-47），该函数负责确定预读页数的繁重工作。

```text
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

```text
559
560          /* Don't shrink readahead too fast */
561          last_ra = prev_win / 2;
562          if (pages < last_ra)
563                  pages = last_ra;
564
565          return pages;
566  }
Listing 12-47: mm/swap_state.c: __swapin_nr_pages()
```

**注意** 交换 VMA 预读也使用此函数来确定预读的页数，参见清单 12-50 中的 swap_ra_info() 以及第 ?? 节以了解其用法。

__swapin_nr_pages() 函数，就像内核的许多部分一样，高度依赖启发式方法，并针对实际工作负载进行了调优。

我们首先确定一个基准数量，等于我们遇到的预读命中次数（基于这样的假设：如果我们已经在之前预读过的范围内读取了一定数量的页，那么继续预读更多页可能是值得的）加上最少两页。

如果只有两页，这表明没有遇到任何命中，我们需要确定是否适合进行预读——我们通过检查偏移量是否紧邻之前未注册命中的偏移量来实现这一点。

如果是这种情况，则表明我们正在顺序读取，因此更多的预读是合适的，否则我们将 pages 重置为一。

如果我们遇到了命中，则我们将页数向上取整至最少四页，并以 2 的幂次增加。如果这超过了允许的最大页数，我们将该数字限制为最大值。

最后，我们从 swapin_nr_pages()（参见清单 12-45）传入 last_readahead_pages 值，该值指示通过集群预读确定应该预读的最后一页数量，作为 prev_win 参数。

我们确保每次预读窗口减小时，最多减少一半，以便我们不会过快缩小预读规模。

**注意** 我们不考虑这些索引属于哪个交换文件（也称为交换类型，即交换文件的索引），因此不可避免地存在计算错误的机会。由于这一切旨在作为一种启发式方法以提高交换读取性能，因此决定保持简单优于避免此类计算错误。

### 12.3.5 交换 VMA 预读

当 swapin_readahead()（参见清单 12-41）调用 VMA 交换预读时，如由 swap_use_vma_readahead() 所确定（参见第 12.3.2 节对此的探索

<!-- page: 1184 -->

），将调用 swap_vma_readahead() 函数，我们在清单 12-48 中对其进行探索（省略了超出范围的块插桩逻辑）。

```text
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

```text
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
Listing 12-48: mm/swap_state.c: swap_vma_readahead()
```

我们首先建立一个 struct vma_swap_readahead 状态对象，我们将状态贯穿整个操作过程。我们在清单 12-49 中对其进行检查（假设是 64 位架构）。

```text
337  struct vma_swap_readahead {
338          unsigned short win;
339          unsigned short offset;
340          unsigned short nr_pte;
...
342          pte_t *ptes;
...
346  };
Listing 12-49: include/linux/swap.h: struct vma_swap_readahead
```

这用于跟踪应发生内存回收的页窗口，首次读取时交换项（swap entry）的偏移量，以及我们打算预读的 PTE 中交换项的数量，还有一个指向包含我们要预读的 PTE 的 PTE 页表中第一个 PTE 条目的指针（实际上可以将其视为一个数组）。

我们在 swap_ra_info() 中设置此状态，我们在清单 12-50 中对其进行检查，其中包含决定预读应如何进行的预读核心逻辑。

建立此状态后，我们首先检查窗口大小是否仅为单个条目，如果是，则没有预读要做，并跳转到函数末尾。

否则，我们遍历 PTE——跳过那些不是交换 PTE 或非交换 PTE 条目（超出本书范围，但这些是像迁移条目（migration entries）这样的东西，它们共享交换项的特征，但不引用交换空间）。

<!-- page: 1186 -->

**注意** 我们将 PTE 复制到 pentry，因为我们不持有 PTE 的锁，并且在循环过程中它们可能会被解除映射或以其他方式修改。

然后，我们通过 __read_swap_cache_async() 读取该条目的页（参见清单 12-43），如果失败，则继续循环到下一个条目。

如果成功，则通过 swap_readpage() 从磁盘读取到交换项（参见清单 12-40）。

如果偏移量不指向请求读取的交换项，即指向正在预读的交换项，我们用 PG_readahead 标记这些项，以便 lookup_swap_cache() 在稍后从这些项读取时更新 VMA 交换预读状态（参见清单 12-39）。

我们释放页引用，在循环完成后，我们通过 lru_add_drain() 强制任何批量操作将页放入 LRU 列表（有关 LRU 列表的更多详细信息，请参见第 11 章第 11.2 节）（参见第 11.7.12 节和第 11 章中的清单 11-110）。最后，如果预读操作被跳过，我们也使用 read_swap_cache_async() 函数确保最初请求的交换项被读取（参见第 12.3.3 节中的清单 12-42）。

如果我们跳过了预读，则同步运行此函数。

swap_ra_info() 函数填充 struct vma_swap_readahead 状态对象，但同时也实现了交换 VMA 预读的逻辑。我们在清单 12-50 中检查此函数（假设 x86-64 架构）。

```text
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

```text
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
Listing 12-50: mm/swap_state.c: swap_ra_info()
```

在 swap_ra_info() 中，我们利用 page_cluster 静态变量来确定要预读的最大页数，这也用于交换集群预读（参见第 12.3.4 节）。

**注意** 在交换 VMA 预读中，我们将窗口大小限制为最大为 SWAP_RA_ORDER_CEILING 的 2 的幂值，该值硬编码为五，意味着 32 页。

我们将此称为可能发生预读的最大窗口。如果这等于一，则不会发生预读，我们可以简单地退出，并通过将 struct vma_swap_readahead->win 设置为一来表示这一点。

此时，由于我们正在检查一系列连续的虚拟地址，我们需要读取每个映射的 PTE，以获取存储在这些条目中的 swp_entry_t 值。

为了能够高效地做到这一点，我们利用我们在缺页路径上被调用这一事实，因此可以访问描述缺页的 struct vm_fault 对象（有关缺页处理的一般详细信息，请参见第 6 章），从中我们可以获取缺页地址的 PTE。

<!-- page: 1188 -->

我们将 faddr 设置为缺页地址，并将 orig_pte 和 pte 都设置为缺页 PTE。

为了避免任何昂贵的页表遍历，我们将自己限制在从缺页 PTE 开始的 PTE 页表的剩余部分。此逻辑位于代码的后半部分，首先，我们通过 PFN_DOWN() 获取包含缺页地址所在页的虚拟 PFN（有关物理地址和页框号（Page Frame Numbers 或 PFNs）的更多信息，请参见第 2 章——本质上是将地址除以页大小，即如果你认为内存实际上是一个基础页的数组，那么这就是该数组中的索引），并将其存储在 fpfn 中。

我们在这里说“虚拟” PFN，因为通常 PFN 指的是物理地址的页偏移量，然而在这种情况下，我们仅对虚拟缺页地址使用相同的概念。

我们通过 GET_SWAP_RA_VAL() 获取 struct vm_area_struct (VMA) 编码的交换 VMA 预读状态（存储在 struct vm_area_struct->swap_readahead_info 中），从中我们推导出关于最后一次交换查找的状态。预读命中次数由 lookup_swap_cache() 在交换查找时写入（参见清单 12-39），而最后的缺页地址和窗口大小由代码后面的此函数写入。

我们使用它来获取最后检索地址的虚拟 PFN，并将其存储在 pfn 中，之前的窗口大小（即我们之前确定要预读的页数）存储在 prev_win 中，以及存储在 hits 中的命中次数。

我们重用 __swapin_nr_pages() 函数（参见清单 12-47），该函数也用于交换集群预读逻辑。

这里的一个关键区别是，我们不是使用交换空间中的偏移量，而是使用虚拟 PFN 偏移量来测量从交换空间读取的页之间的距离，因此我们将 pfn 作为 prev_offset 传递，将 fpfn 作为 offset 传递。

在确定要预读的页数后，我们相应地更新 struct vma_swap_readahead->win 字段和本地 win 值。

确定这些值后，我们将命中计数重置为零，并更新 struct vm_area_struct->swap_readahead_info 中的 VMA 交换预读状态，以包含缺页地址和确定的窗口大小，作为下次预读时这些值的先前值。我们通过 SWAP_RA_VAL() 生成此值。

再次，如果在此阶段我们确定窗口大小等于一，这表明不应发生预读，因此在这种情况下我们退出。

否则，我们必须小心确保只检查此页表中的 PTE，而不超出其范围。我们通过 swap_ra_clamp_pfn() 函数来实现这一点，我们在清单 12-51 中对该函数进行了考察。

该函数接受 VMA、发生缺页异常的地址、我们提议进行预读的起始（最左侧）PFN 和结束（最右侧）PFN 作为参数，同时也接受用于确定预读范围起始和结束的输出参数。

我们考虑三种不同的场景：

<!-- page: 1189 -->

正向顺序访问 交换空间正在以正向顺序访问模式被缺页调入，因此从页 `fpfn` 预读到窗口 `fpfn + win` 的（不包含）末尾。

反向顺序访问 交换空间正在以反向顺序访问模式被缺页调入，因此预读直到并包含缺页页，范围在 `fpn - win + 1` 和 `fpfn + 1` 之间。

随机访问 交换空间正在使用其他访问模式被缺页调入，因此取折中方案，预读的页中一半位于缺页地址之前，另一半位于其后。

一旦我们确定了起始和结束虚拟页框号（PFN）值，我们就可以使用这些值来确定 `swap_vma_readahead()` 需要读取的 PFN 数量，该数量简单地确定为 `end - start`，并将其放置在 `struct vma_swap_readahead->nr_pte` 中。

同样，缺页 PFN 相对于范围起始位置的偏移量等于 `fpfn` 和 `start` 之间的页数，因此我们将此值填充到 `struct vma_swap_readahead->offset` 中。

我们将 `pte` 偏移此偏移量值，然后将其赋值给 `struct vma_swap_readahead->pte`，以提供供 `swap_vma_readahead()` 检查的 PTE 页表中的第一个 PTE 条目。

我们在清单 12-51 中考察关键的 `swap_ra_clamp_pfn()` 函数。

```text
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
Listing 12-51: mm/swap_state.c: swap_ra_clamp_pfn()
```

`swap_ra_clamp_pfn()` 函数确定起始和结束虚拟页框号（PFN）值，它们分别等于 `lpfn` 和 `rpfn`，只是被限制在包含映射 `lpfn` 和 `rpfn` 所在页的 PTE 条目的 VMA 和 PTE 页表的起始和结束位置。

我们通过取 `lpfn`、`struct vm_area_struct`（VMA）起始地址的虚拟页框号（PFN），以及包含映射 `lpfn` 页的 PTE 条目的 PTE 中包含的最小虚拟页框号（PFN）这三者的最大值来获得 `start`。

我们通过将 `PMD_MASK` 应用于缺页地址来确定这些值中的后者，这会屏蔽地址中识别

<!-- page: 1190 -->

它引用的是哪个 PMD 页表，从而将地址约束到单个 PMD 条目，即 PTE 页表。

注 这部分内容可能稍难理解，因为可视化页表的布局很快就会变得令人困惑，请回顾第 3 章关于虚拟内存布局的内容，以观察页表之间是如何相互作用的。

我们通过取 rpfn、struct vm_area_struct (VMA) 的（排他性）结束地址的虚拟 PFN，以及包含缺页地址的那个 PTE 页表之后的下一个 PTE 页表的虚拟 PFN 这三者的最小值来获得 end。

end 值始终是一个排他性值，即预读范围中最后一个虚拟 PFN 加一。

通常，确定 end 的复杂部分在于对页表末尾的约束。我们基本上对 start 应用了相同的技术，即应用 PMD_MASK 掩码，只是我们还通过偏移 PMD_SIZE 来确保我们得到的是包含缺页地址的那个页表之后的页表。

由于我们取这三个值的最小值，我们永远不会超出 VMA 或 PTE 页表的末尾。

<!-- page: 1191 -->

[原文提取异常，第1191页]
