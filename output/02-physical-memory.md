<!-- page: 20 -->

# 2

## 物理内存

物理内存描述了系统中所有可被至少一个核心任意寻址的内存。通常，这以 RAM 模块的形式存在，但也可能包括其他形式的随机访问存储。在本章中，我们将探讨内核如何管理、分配和抽象这一资源。

物理地址告诉 CPU 在哪里找到特定的内存字节。例如，DRAM 将每个单独的字节存储在一个称为 bank 的特定阵列的特定行和列中，并通过存储在特定插槽中的 DIMM 上的特定通道进行访问。物理地址编码了所有这些信息的。

在内核中，物理地址被赋予 `phys_addr_t` 类型，该类型等于字长，例如，对于 64 位系统，这只是一个无符号 64 位整数。

如果我们试图单独管理每个内存字节，那么与之相关的跟踪开销将超过系统中可用的内存量。这显然是不可行的，因此我们必须妥协，将内存划分为聚合块，我们称之为页。

<!-- page: 21 -->

架构的基础页大小（Base page size）是硬件配置的最小支持页大小，因此是内存的基本单位。对于 x86-64，这是 2^12 或 4,096 字节，但对于 arm64 和其他架构，这可能有所不同。在 Linux 内核中，基础页大小被定义为 `PAGE_SIZE` 字节（这是架构特定的，因此在相应的 `arch/` 头文件中声明）。

我们将页进一步划分为节点（Node）和内存区。让我们看看这些术语的含义：

大型服务器机箱可能支持多个 CPU 插槽，一些内存模块连接到一个 CPU，一些连接到另一个 CPU，依此类推，远程内存块之间通过某种缓慢的互连机制连接。

具有这种内存配置的系统被称为具有非统一内存访问（NUMA）内存架构。

> **注意** 此外，系统甚至可能拥有没有关联 CPU 的内存块，对于任何核心来说访问都很慢，或者连接到具有与其他内存局部性的 CPU，但这些内存也连接到同一个 CPU，但具有其他降低访问速度的特性。

即使在现代硬件上的单 CPU 系统通常也被视为 NUMA，只是定义了一个拥有所有物理内存的单个 NUMA 节点（NUMA node）。

为了使内核考虑这些异构内存块，它们被划分为物理连续的域，称为节点，每个物理内存页属于且仅属于一个节点。

在每个节点内，内存根据物理地址范围进一步划分为称为内存区的区域。这是因为该范围的内存自然具有重要特性，或者因为内存范围被任意分配给特定用途。内存区与节点重叠。

需要注意的是，对于启用 NUMA 的现代系统，物理内存分配始终由节点和内存区参数化（即使它们可能由调用栈上层的函数自动确定）。

为了高效地分配内存，内核一次分配 2 的幂次个基础页，分配页的阶（Order）等于该 2 的幂次，例如，阶为 3 的分配由 2^3 = 8 个基础页组成。每个物理内存基础页都有关联的元数据，存储在 `struct page` 对象中，而由 1 个或多个基础页组成的聚合块表示为 `struct folio` 对象。

为了方便，我们定义了页框号（Page Frame Number, PFN）这一有用概念，它只是物理地址除以页大小，换句话说，如果你将物理页视为数组中的元素，PFN 就是该页在该数组中的索引。`PFN_PHYS()` 和 `PHYS_PFN()` 用于在这两者之间进行转换。

<!-- page: 22 -->

内存进一步划分为页块（Page block）（其阶由 `pageblock_order` 定义，在 x86-64 上为 9，即 512 页）。这些是可以应用迁移类型的最小页数。迁移类型确定页是否可以迁移，即移动，由 `enum migratetype` 描述。稍后会有更多介绍。

让我们通过图 2-1 查看一个物理内存布局示例。

Node 2

Zone C

Node 1

Page

Page block

Zone B

Node 0

Zone A

Physical address 0

图 2-1：物理内存布局示例

该线代表从零到系统可用最大值的物理内存。

请注意，为了简单起见，此图排除了内存空洞（不可用作普通内存的物理内存块——无论是空的、保留的还是被设备使用的）。

每个节点和内存区将物理地址空间划分为连续的内存块，内存区与节点重叠。每个节点和内存区都是页对齐的，因此基础页明确属于一个节点和一个内存区。

![Vector illustrations or tables on PDF page 22](../images/page-0022-vector-snapshot.png)

<!-- page: 23 -->

> **注意** 实际上，不同的节点和内存区可能会相互重叠，例如在重叠区域的内存访问时间在每个节点中相等的情况下，但为了简洁起见，我们将假设这些范围是独立的。

## 2.1 struct page

为了管理内存页，我们必须存储关于它们的元数据——用于标识页具有哪些特性的标志（flags）、用于确定是否可以释放该页的引用计数，以及大量其他与其使用方式相关的特定元数据。

**注意** 为了避免混淆，我们不涵盖所有内核配置和平台的组合，而是专注于具有合理配置的现代 64 位小端架构。这看起来可能有些异端，但试图涵盖所有内容会使本书变得不可读，也会让我的理智变得不可知。

封装这些数据的数据类型是 `struct page`，对于现代 64 位系统，它包含：

- 一个 `flags` 字段，用于指定页的属性，并额外编码内存区以及可选的节点（node）信息（在某些配置选项下，它还可以编码“section”信息，但这超出了当前的讨论范围）。通过 `set_page_zone()` 和 `set_page_node()` 进行设置，并通过 `page_zonenum()` 和 `page_to_nid()` 进行访问。

- 一个 40 字节的元数据联合体（union），这是一系列数据结构的联合体，具体取决于页的用途。它用于根据页的类型存储相关的元数据；或者如果用于“slab”页（有关此内容的更多信息，请参阅 slab 章节），整个 `struct page` 会被转换（cast）为一个 `struct slab` 对象，该对象共享 `flags`、`_refcount` 和 `memcg_data` 字段，但会覆盖元数据联合体以及 `_mapcount`/`page_type` 字段。

- 如果不是 slab 页——则是一个联合体，包含 `_mapcount` 变量（应通过 `page_mapcount()` 访问），用于计数页表映射次数（如果该页可以在用户态中映射）；或者是一个 `page_type` 字段，提供关于页类型的更多详细信息。

- 一个引用计数`_refcount` 字段（应通过 `page_ref_count()` 访问），用于确定该页是否可以被释放，通常由 `get_page()` 递增，由 `put_page()` 递减。

- 一个 `memcg_data` 字段，用于存储与内存 cgroup 相关的数据，通常是指向 cgroup 数据结构的指针。

在现代 x86-64 系统上，该结构的总大小为 64 字节（典型的 L1 缓存行大小），并且通常以连续的方式在内存中布局，这意味着 `struct page` 对象可以被非常高效地访问。

每个 `struct page` 代表内核（通常也是系统）支持的最小页大小（例如，对于 x86-64，这是 4 KiB），然而，物理上连续的页可以组合在一起，形成复合页（compound

<!-- page: 24 -->

pages），作为一个块进行分配。为了理清这一概念，我们将复合页的第一个 `struct page` 指定为头页（head page），其余的指定为尾页（tail pages）。

复合页始终由 2 的幂次方个基础页组成，等于 $2^{order}$，被称为“order-N”页。例如，order-0 页的大小为 $2^0 = 1$ 个基础页，order-1 页的大小为 $2^1 = 2$ 个基础页，order-2 页的大小为 $2^2 = 4$ 个基础页，依此类推。

为了增加复杂性，可以分配高阶页（higher order pages）而不使其成为复合页——在这种情况下，假设页的所有者知道哪个 `struct page` 代表该高阶页。为了获取复合页，必须设置 `__GFP_COMP` 标志（关于 GFP 标志的更多内容稍后介绍）。

这里的术语令人困惑——高阶页和基础页都简单地被称为页。一个好的经验法则是，除非明确限定为“复合”页或“order-N”页，否则通常可以安全地假设术语“页”指的是基础大小的页，特别是当它作为单位表达时，例如“137 页”。

总体而言，`struct page` 的哲学是尽可能高效地利用每个对象所占用的空间，榨取所有可用空间的价值。因此，大量使用了联合体来重载结构体内每个偏移量的用途，以及前述的将 `struct page` 转换为 `struct slab`（该对象用于 slab 分配，有关此内容的更多信息，请参阅 slab 章节）。

历史上，当引用一个 `struct page` 时（例如作为函数参数），无法保证它不是尾页。直到最近，解决方案一直是始终调用 `compound_head()`，如果它确实是尾页，则将其交换为其头页。

然而，内核明智地转向了明确指示这些参数不是尾页，从而消除这种不确定性。这是通过使用 `struct folio` 类型实现的，该类型与 `struct page` 一一对应，但始终是非复合页或头页。存在辅助函数以简化接口更新时的过渡，目前 `struct folio` 包含一个顶层联合体，其中包含一个 `struct page`，因此在这两者之间转换非常容易。更多内容稍后介绍。

在剔除与现代 x86-64 系统不相关的字段后，定义如下，如清单 2-1 所示。

```text
72  struct page {
73          unsigned long flags;            /* Atomic flags, some possibly
74                                           * updated asynchronously */
75           /*
76           * Five words (20/40 bytes) are available in this union.
77           * WARNING: bit 0 of the first word is used for PageTail(). That
78           * means the other users of this union MUST NOT use the bit to
79           * avoid collision and false-positive PageTail().
80            */
81          union {
...
/* ... (metadata union) ... */
186           };
```

<!-- page: 25 -->

```text
187
188          union {         /* This union is 4 bytes in size. */
189                    /*
190                   * If the page can be mapped to userspace, encodes the number
191                   * of times this page is referenced by a page table.
192                     */
193                  atomic_t _mapcount;
194
195                    /*
196                   * If the page is neither PageSlab nor mappable to userspace,
197                   * the value stored here may help determine what this page
198                   * is used for.  See page-flags.h for a list of page types
199                   * which are currently stored here.
200                     */
201                  unsigned int page_type;
202           };
203
204          /* Usage count. *DO NOT USE DIRECTLY*. See page_ref.h */
205          atomic_t _refcount;
206
207  #ifdef CONFIG_MEMCG
208          unsigned long memcg_data;
209  #endif
...
229  } _struct_page_alignment;
Listing 2-1: include/linux/mm_types.h: struct page definition
```

`_struct_page_alignment` 定义指定，如果设置了 `CONFIG_HAVE_ALIGNED_STRUCT_PAGE`（在现代系统上通常如此），则页应对齐到双倍系统字长（例如，对于 64 位系统为 16 字节）。这允许 SLUB 分配器在此大小上执行原子操作以获得更好的性能。最终，对于 x86-64 和 arm64，这应该没有影响，因为在两种情况下 `struct page` 都将是缓存行大小——即 64 字节，如清单 2-2 所示。

```text
66  #ifdef CONFIG_HAVE_ALIGNED_STRUCT_PAGE
67  #define _struct_page_alignment  __aligned(2 * sizeof(unsigned long))
68  #else
69  #define _struct_page_alignment
70  #endif
Listing 2-2: include/linux/mm_types.h: _struct_page_alignment
```

以图形形式表示（左侧的数字表示字节偏移量，垂直分隔线表示联合体中的不同条目或转换为另一种类型），如图 2-2 所示。

![Vector illustrations or tables on PDF page 25](../images/page-0025-vector-snapshot.png)

<!-- page: 26 -->

```text
0
unsigned long flags
4
8
12
16
20
24
```

(metadata union)

```text
28
struct slab fields
32
36
40
44
48
atomic_t _mapcount                   unsigned int page_type
52
atomic_t _refcount
56
unsigned long memcg_data
60
64
```

Userspace mappable Kernel non-slab page Slab page

Figure 2-2: struct page layout for a typical 64-bit architecture

### 2.1.1 元数据

#### 2.1.1.1 匿名/页缓存页 如果一个页被分配为简单的“匿名”页（即不与文件绑定，也不用于需要更多元数据的任何特殊用途），或者是页缓存（包含内存映射文件数据的页，无论是显式映射的还是自动缓存的，详见后续相关章节）的一部分，那么使用的元数据联合体（union）如清单 2-3 所示。

```text
82                  struct {        /* Page cache and anonymous pages */
83                            /**
84                           * @lru: Pageout list, eg. active_list protected by
85                           * lruvec->lru_lock.  Sometimes used as a generic list
```

![Vector illustrations or tables on PDF page 26](../images/page-0026-vector-snapshot.png)

<!-- page: 27 -->

```text
86                           * by the page owner.
87                              */
88                          union {
89                                  struct list_head lru;
90
91                                  /* Or, for the Unevictable "LRU list" slot */
92                                  struct {
93                                          /* Always even, to negate PageTail */
94                                          void *__filler;
95                                          /* Count page's or folio's mlocks */
96                                          unsigned int mlock_count;
97                                     };
98
99                                  /* Or, free page */
100                                  struct list_head buddy_list;
101                                  struct list_head pcp_list;
102                            };
103                          /* See page-flags.h for PAGE_MAPPING_FLAGS */
104                          struct address_space *mapping;
105                          pgoff_t index;          /* Our offset within mapping.
*/
106                            /**
107                           * @private: Mapping-private opaque data.
108                           * Usually used for buffer_heads if PagePrivate.
109                           * Used for swp_entry_t if PageSwapCache.
110                           * Indicates order in the buddy system if PageBuddy.
111                              */
112                          unsigned long private;
113                    };
Listing 2-3: include/linux/mm_types.h: Anonymous page/page cache metadata union
struct
```

### 这包括：

- lru/mlock_count – 一个联合体，要么是列表头字段 lru，用于将页连接到按最近最少使用（LRU）顺序维护的列表中；要么，如果该页本身包含 LRU 列表元数据，则该字段为 mlock_count，即该内存被 mlock() 锁定的次数计数。

- mapping – 一个类型和命名都具有欺骗性的字段 – 如果该页是页缓存的一部分（正如人们所预期的那样），它指向页缓存特定的 struct address_space 映射字段；然而，低 2 位被用作标志，如果单独设置了 PAGE_MAPPING_ANON 标志，它将指向一个 struct anon_vma 对象（详见后续相关章节）。如果该页不出现在 LRU 列表中（称为“非 LRU”），它可能会设置 PAGE_MAPPING_MOVABLE 标志，在这种情况下，mapping 指向一个 struct movable_operations 对象。最后，如果标志设置为 PAGE_MAPPING_KSM（前两者的组合），它指向一个私有的

<!-- page: 28 -->

KSM 数据结构。KSM 是内核同页合并（Kernel Samepage Merging），允许对内存页进行去重，通常用于虚拟机。这一切相当令人困惑！

- index – 如果该页位于页（或交换）缓存中，此字段指示该页在映射文件中的偏移量。

- private – 一个包含私有数据的字段，拥有该页的文件系统可以将其用于自身目的（有关更多详细信息，请参阅 PG_private 注释）。

注 列表头（list head）是一个包含指向双向环形列表中前一个和后一个节点的指针的结构，其实现方式非常巧妙：通过将节点保留在结构体内，并利用从结构体起始位置到该条目的静态已知偏移量，从而能够在编译时检索节点内容，请参阅 include/linux/list.h 以查看实现。

我们在图 2-3 中以图形形式对此进行了检查。

```text
8
12
struct list_head lru
16
unsigned int mlock_count
20
24
struct address_space *mapping
28
32
pgoff_t index
36
40
unsigned long private
44
48
```

Anonymous page Page cache

Figure 2-3: Anonymous page/page cache metadata union struct

![Vector illustrations or tables on PDF page 28](../images/page-0028-vector-snapshot.png)

<!-- page: 29 -->

#### 2.1.1.2 尾页 尾页元数据以一种稍显不清晰的方式表示 – 两个包含来自以下结构体的重叠信息的联合体，如清单 2-4 所示。

```text
136                  struct {        /* Tail pages of compound page */
137                          unsigned long compound_head;    /* Bit zero is set */
138
139                          /* First tail page only */
140                          unsigned char compound_dtor;
141                          unsigned char compound_order;
142                          atomic_t compound_mapcount;
143                          atomic_t compound_pincount;
144  #ifdef CONFIG_64BIT
145                          unsigned int compound_nr; /* 1 << compound_order */
146  #endif
147                    };
148                  struct {        /* Second tail page of compound page */
149                          unsigned long _compound_pad_1;  /* compound_head */
150                          unsigned long _compound_pad_2;
151                          /* For both global and memcg */
152                          struct list_head deferred_list;
153                    };
Listing 2-4: include/linux/mm_types.h: Tail page metadata union structs
```

每个尾页都设置了 compound_head 字段，这是一个指向头页的指针，并且额外设置了最低位（这就是我们通过 PageTail() 识别尾页的方式）。这是由 set_compound_head() 设置的，如清单 2-5 所示。

```text
806  static __always_inline void set_compound_head(struct page *page, struct page *
head)
807  {
808          WRITE_ONCE(page->compound_head, (unsigned long)head + 1);
809  }
Listing 2-5: include/linux/page-flags.h: set_compound_head()
```

### 此处的调用栈是 prep_compound_page()，它调用 prep_compound_tail()，如清单 2-6 所示。

```text
801  static void prep_compound_tail(struct page *head, int tail_idx)
802  {
803          struct page *p = head + tail_idx;
804
805          p->mapping = TAIL_MAPPING;
806          set_compound_head(p, head);
807  }
Listing 2-6: mm/page_alloc.c: prep_compound_tail()
```

<!-- page: 30 -->

请注意，这将 mapping 字段设置为已知的“毒化”值 TAIL_MAPPING，以将这些页标记为尾页，从而在调试时更容易识别它们。

第一个尾页包含有关复合页（compound page）的额外信息（由于如果一页包含多个最小页大小的页，则该页为复合页，因此我们确定至少有一个尾页来存放这些信息）。

```text
We set this additional data in prep_compound_head() which is also in-
voked by prep_compound_page() which sets the compound_dtor, compound_order,
compound_mapcount, compound_pincount and compound_nr fields as shown in Listing
2-7.
793  static void prep_compound_head(struct page *page, unsigned int order)
794  {
795          set_compound_page_dtor(page, COMPOUND_PAGE_DTOR);
796          set_compound_order(page, order);
797          atomic_set(compound_mapcount_ptr(page), -1);
798          atomic_set(compound_pincount_ptr(page), 0);
799  }
Listing 2-7: mm/page_alloc.c: prep_compound_head()
```

请注意，我们将初始 mapcount 字段设置为 -1，以表示尚未建立任何映射。检查清单 2-8 中引用的设置器和获取器。

```text
891  static inline void set_compound_page_dtor(struct page *page,
892                  enum compound_dtor_id compound_dtor)
893  {
894          VM_BUG_ON_PAGE(compound_dtor >= NR_COMPOUND_DTORS, page);
895          page[1].compound_dtor = compound_dtor;
896  }
Listing 2-8: include/linux/mm.h: set_compound_page_dtor()
```

### 复合阶（compound order）在 set_compound_order() 中设置，如清单 2-9 所示。

```text
905  static inline void set_compound_order(struct page *page, unsigned int order)
906  {
907          page[1].compound_order = order;
908  #ifdef CONFIG_64BIT
909          page[1].compound_nr = 1U << order;
910  #endif
911  }
Listing 2-9: include/linux/mm.h: set_compound_order()
```

### 我们通过 compound_mapcount_ptr() 获取复合映射计数（compound mapcount），如清单 2-10 所示。

```text
309  static inline atomic_t *compound_mapcount_ptr(struct page *page)
```

<!-- page: 31 -->

```text
310  {
311          return &page[1].compound_mapcount;
312  }
Listing 2-10: include/linux/mm_types.h: compound_mapcount_ptr()
```

最后，我们通过 compound_pincount_ptr() 获取复合固定计数（compound pincount），如清单 2-11 所示。

```text
314  static inline atomic_t *compound_pincount_ptr(struct page *page)
315  {
316          return &page[1].compound_pincount;
317  }
Listing 2-11: include/linux/mm_types.h: compound_pincount_ptr()
```

此处提到的阶（order）定义了组合在一起的页的数量——复合页中包含的基础页数量等于 2^order。使用 2 的幂次方允许我们使用伙伴分配器进行高效分配（稍后会有更多介绍！）。最大阶等于 MAX_ORDER - 1（通常为 10，即 2^10 = 1024 页，在 x86-64 上这是 4 MiB）。

可以看到，每个被设置的字段都从头部页偏移 1——这证实了这些数据存储在第一个尾页中。

我们可以在清单 2-12 中看到 prep_compound_page() 如何调用这些函数。

```text
809  void prep_compound_page(struct page *page, unsigned int order)
810  {
811          int i;
812          int nr_pages = 1 << order;
813
814          __SetPageHead(page);
815          for (i = 1; i < nr_pages; i++)
816                  prep_compound_tail(page, i);
817
818          prep_compound_head(page, order);
819  }
Listing 2-12: mm/page_alloc.c: prep_compound_page()
```

这里 __SetPageHead() 设置一个标志，以指示该页是头部页，然后调用我们上面探讨过的函数。这些标志选项是使用宏生成的，例如 __SETPAGEFLAG()，并最终设置 struct page 对象中的 flags 字段。

deferred_list 字段被透明大页（transparent huge page，见后续关于此主题的章节）逻辑用于存储各个组成页以进行延迟处理，通常通过 page_deferred_list() 访问。

大页（页大小大于最小支持页大小的页）必须由复合页组成，因此我们知道至少会有两个尾页，因此可以安全地引用第二个尾页，如清单 2-13 所示。

<!-- page: 32 -->

```text
294  static inline struct list_head *page_deferred_list(struct page *page)
295  {
296           /*
297           * See organization of tail pages of compound page in
298           * "struct page" definition.
299            */
300          return &page[2].deferred_list;
301  }
Listing 2-13: include/linux/huge_mm.h: page_deferred_list()
```

### 我们在图 2-4 中以图形形式对此进行了考察。

```text
8
unsigned long compound_head
12
16
unsigned char
compound_dtor, compound_order
20
atomic_t compound_mapcount
24
atomic_t compound_pincount
28
unsigned int compound_nr
struct list_head deferred_list
32
36
40
44
48
```

第一个尾部页 第二个尾部页（如果很大） 所有其他尾部页

图 2-4：尾部页元数据联合体字段

### 回顾每个字段的用途：

- compound_head – 指向复合页（compound page）头部页的指针，其最高位被置位（例如，如果头部页位于 0xf00ba100，则该值为 0xf00ba101，并且需要屏蔽掉最低位）。对于接受 struct page 作为参数的函数来说，一个常见的任务是检查该页是否实际上是尾部页，如果是，则获取其头部页。这通过 compound_head() 宏实现（稍后会有更多介绍！），该字段允许我们通过 PageTail() 确定一个页是否为尾部页，或者更一般地通过 PageCompound() 确定其是否为复合页。

![Vector illustrations or tables on PDF page 32](../images/page-0032-vector-snapshot.png)

<!-- page: 33 -->

- compound_dtor – 这决定了复合页的析构函数，即在释放该页时要调用的函数。这是 enum compound_dtor_id 中的一个值（参见清单 2-14），用于索引 compound_page_dtors 数组（参见清单 2-15），以便在 destroy_large_folio() 中调用适当的析构函数。

```text
877  /* Keep the enum in sync with compound_page_dtors array in mm/page_alloc.c
```

*/

```text
878  enum compound_dtor_id {
879          NULL_COMPOUND_DTOR,
880          COMPOUND_PAGE_DTOR,
881  #ifdef CONFIG_HUGETLB_PAGE
882          HUGETLB_PAGE_DTOR,
883  #endif
884  #ifdef CONFIG_TRANSPARENT_HUGEPAGE
885          TRANSHUGE_PAGE_DTOR,
886  #endif
887          NR_COMPOUND_DTORS,
888  };
Listing 2-14: include/linux/mm.h: enum compound_dtor_id
```

### 我们在清单 2-15 中考察复合页析构函数数组。

```text
410  compound_page_dtor * const compound_page_dtors[NR_COMPOUND_DTORS] = {
411          [NULL_COMPOUND_DTOR] = NULL,
412          [COMPOUND_PAGE_DTOR] = free_compound_page,
413  #ifdef CONFIG_HUGETLB_PAGE
414          [HUGETLB_PAGE_DTOR] = free_huge_page,
415  #endif
416  #ifdef CONFIG_TRANSPARENT_HUGEPAGE
417          [TRANSHUGE_PAGE_DTOR] = free_transhuge_page,
418  #endif
419  };
Listing 2-15: mm/page_alloc.c: compound_page_dtors[]
```

- compound_order – 如前所述，这定义了可能为复合页的页的顺序（order），表示为 2 的幂——一个 order-1 页的大小为 2^1 = 2 个基础页（例如，对于 x86-64 为 8 KiB），一个 order-2 页的大小为 2^2 = 4 个基础页，依此类推。

- compound_mapcount – 复合页整体被映射到虚拟内存中的次数计数。这取代了复合页中任何单个 struct page 组件中的 _mapcount 字段，并由诸如 compound_mapcount()/folio_entire_mapcount() 和 page_mapcount() 等函数引用（如果该页是复合页）。

- compound_pincount – 当复合页构成用户内存且这些页被“固定”（pinned）在原地（即使其不能被移动或换出，关于用户页和固定稍后会有更多介绍）时，该字段用于存储复合页被固定次数的精确计数。

<!-- page: 34 -->

- compound_nr – 这是一个在 64 位架构中为方便起见而添加的字段，其值等于 2^compound_order，即该复合页占用的基础页数量。

- deferred_list – 如前所述，这用于透明大页（transparent huge page）功能的一部分，关于此主题的详细内容见后续章节。

#### 2.1.1.3 页表页 页表（关于此主题的详细内容见后续章节）需要一个锁来同步更改，通常在这些最低两层页表级别（指定为“PTE”和“PMD”——我们将在下一章中更详细地介绍这些含义）“拆分”这些锁是高效的，因此每个单独的页都有独立的锁。此外，还有一些大页和架构特定的元数据，方便存储在使用中的 struct page 这个基本上“空闲”的数据存储中。考察如清单 2-16 所示的结构体。

N O T E 注意，与 struct page 代码清单一样，我们假设 ALLOC_SPLIT_PTLOCKS 未设置，对于现代 64 位架构这是实际情况，因为该参数由自旋锁大小是否超过 unsigned long 中的字节数决定，除非配置了锁调试，否则这种情况不会发生。

```text
154                  struct {        /* Page table pages */
155                          unsigned long _pt_pad_1;        /* compound_head */
156                          pgtable_t pmd_huge_pte; /* protected by page->ptl */
157                          unsigned long _pt_pad_2;        /* mapping */
158                          union {
159                                  struct mm_struct *pt_mm; /* x86 pgds only */
160                                  atomic_t pt_frag_refcount; /* powerpc */
161                            };
...
165                          spinlock_t ptl;
...
167                    };
Listing 2-16: include/linux/mm_types.h: Page table metadata union struct
```

注意，该结构体中的填充确保 compound_head 中的尾部页位被清除，因此 PageTail() 将返回 false，并且作为非尾部页，留出空间以确保来自页缓存结构体的 mapping 字段为空（您会注意到，元数据联合体结构体都费心确保这种情况成立——除了正在使用的字段外，struct page 将被清零）。同样，当 mapping 本应指向匿名/页缓存条目时，该字段保持为零，以避免将该页误认为匿名页或页缓存页。

<!-- page: 35 -->

考虑每个字段：

- pmd_huge_pte – 这由透明大页功能（关于此主题的详细内容见后续章节）使用，用于将一个潜在的大页 PMD 与底层后备 PTE 关联起来。其类型为 pgtable_t，对于 x86-64 和 arm64，它被 typedef 为 struct page*。如果设置了 USE_SPLIT_PMD_PTLOCKS（通常是这种情况，见下文），则 pmd_huge_pte() 引用此字段。

- pt_mm – 这由 x86 架构使用，用于存储从 PGD 页表指向其相关 struct mm_struct 的指针（稍后会有更多介绍！）

- pt_frag_refcount – 这是一个 PowerPC 特定的字段（为了简洁起见，本书仅考察 x86-64）。

- ptl – 当设置了 USE_SPLIT_PTE_PTLOCKS 时，此锁用于 PTE 页表（当由 CONFIG_NR_CPUS 定义的最大核心数，通常默认至少为 64，大于或等于 CONFIG_SPLIT_PTLOCK_CPUS，后者通常默认为 4，因此对于任何现代系统，这种情况几乎肯定成立），当设置了 USE_SPLIT_PMD_PTLOCKS 时用于 PMD 页表（当设置了 USE_SPLIT_PTE_PTLOCKS 和 CONFIG_ARCH_ENABLE_SPLIT_PMD_PTLOCK 时，这通常是实际情况），否则使用共享锁。

我们在图 2-5 中以图形形式对此进行了考察。

```text
8
12
16
pgtable_t pmd_huge_pte
20
24
28
32
struct mm_struct *pt_mm               atomic_t pt_frag_refcount
36
40
spinlock_t ptl
44
48
```

x86-64 PowerPC 其他架构

图 2-5：页表元数据联合体结构体

![Vector illustrations or tables on PDF page 35](../images/page-0035-vector-snapshot.png)

<!-- page: 36 -->

#### 2.1.1.4 其他元数据 struct page 元数据联合体中还包含一些额外的结构体，它们非常具体，且对于物理内存分配器（physical memory allocator）的核心功能而言并非至关重要，因此我不会详细展开，但为了完整性，让我们逐一检查它们，从清单 2-17 所示的 page_pool 元数据联合体结构体开始。

```text
114                  struct {        /* page_pool used by netstack */
115                            /**
116                           * @pp_magic: magic value to avoid recycling non
117                           * page_pool allocated pages.
118                              */
119                          unsigned long pp_magic;
120                          struct page_pool *pp;
121                          unsigned long _pp_mapping_pad;
122                          unsigned long dma_addr;
123                          union {
124                                     /**
125                                   * dma_addr_upper: might require a 64-bit
126                                   * value on 32-bit architectures.
127                                      */
128                                  unsigned long dma_addr_upper;
129                                     /**
130                                   * For frag page support, not supported in
131                                   * 32-bit architectures with 64-bit DMA.
132                                      */
133                                  atomic_long_t pp_frag_count;
134                            };
135                    };
Listing 2-17: include/linux/mm_types.h: page_pool metadata union struct
```

### 我们在图 2-6 中以图形形式检查 page_pool 元数据联合体结构体。

![Vector illustrations or tables on PDF page 36](../images/page-0036-vector-snapshot.png)

<!-- page: 37 -->

```text
8
unsigned long pp_magic
12
16
struct page_pool *pp
20
24
28
32
unsigned long dma_addr
36
40
unsigned long dma_addr_upper              atomic_long_t pp_frag_count
44
48
```

32 位架构 64 位架构

图 2-6：page_pool 元数据联合体结构体

请注意，pp_magic 保持低位清晰，以确保它不会通过 PageTail() 被误识别为复合尾页（compound tail page），同样，映射偏移量（mapping offset）保持为零，以确保该页不会意外地被误认为页缓存条目。

### 我们在清单 2-18 中检查 ZONE_DEVICE 元数据联合体结构体。

```text
168                  struct {        /* ZONE_DEVICE pages */
169                          /** @pgmap: Points to the hosting device page map. */
170                          struct dev_pagemap *pgmap;
171                          void *zone_device_data;
172                            /*
173                           * ZONE_DEVICE private pages are counted as being
174                           * mapped so the next 3 words hold the mapping, index,
175                           * and private fields from the source anonymous or
176                           * page cache page while the page is migrated to
device
177                           * private memory.
178                           * ZONE_DEVICE MEMORY_DEVICE_FS_DAX pages also
179                           * use the mapping, index, and private fields when
```

![Vector illustrations or tables on PDF page 37](../images/page-0037-vector-snapshot.png)

<!-- page: 38 -->

```text
180                           * pmem backed DAX files are mapped.
181                              */
182                    };
Listing 2-18: include/linux/mm_types.h: ZONE_DEVICE metadata union struct
```

我们在图 2-7 中以图形形式检查 ZONE_DEVICE 元数据联合体结构体。

```text
8
struct dev_pagemap *pgmap
12
16
void *zone_device_data
20
24
struct address_space *mapping
28
32
pgoff_t index
36
40
unsigned long private
44
48
```

图 2-7：ZONE_DEVICE 元数据联合体结构体

虽然该结构体定义了上面两个参数（再次注意，pgmap 指针的对齐将确保低位清晰，以避免页被误识别），但下面三个参数是从匿名页/页缓存元数据联合体结构体中适配而来的。

#### 2.1.1.5 RCU 头 最后，元数据联合体包含一个读取、复制、更新（Read, Copy, Update, RCU）数据结构 – struct rcu_head – 用于高效地从 slab 分配器（slab allocator）中释放页。这看起来是不必要的，因为 struct slab 单独声明了此结构体，并与 struct page 对象共享位。

![Vector illustrations or tables on PDF page 38](../images/page-0038-vector-snapshot.png)

<!-- page: 39 -->

### 2.1.2 struct slab

struct slab 对象是独立于 struct page 声明的，并不构成其元数据联合体的一部分，但会在两者之间进行转换，通过 page_slab() 从页转换为 slab，并通过 slab_page() 转换回来。因此，它实际上是一个元数据联合体条目，尽管它维护在一个独立的数据结构中，如图 2-2 所示。

该对象用于跟踪与内核 slab 分配器相关的状态，该分配器在此页中缓存对象以供分配，详见后续关于此主题的章节。

我不会过多纠结于每个字段的具体含义，因为详细讨论更适合放在 slab 章节中，但简而言之，三种不同的 slab 分配器（SLAB、SLUB 和 SLOB）通常共享以下字段：

- slab_list – 这是一个双向链表节点，允许 slab 页根据所使用的特定 slab 算法被放置在空闲列表中。该字段的对齐确保最低位为清晰，因此不会被 PageTail() 误认为尾页。

- rcu_head – 这构成了允许对 struct slab 对象使用读取、复制、更新（RCU）的基本数据结构。我将在 slab 章节中更详细地介绍其具体细节。与 slab_list 类似，对齐确保它不会被误认为尾页。

- slab_cache – 这是该特定 slab 所属的 slab 缓存对象。注意，这与匿名页/页缓存的映射字段重合，因此我们依赖于此处的对齐，以确保低位不会被错误地设置，从而错误地指示这是一个匿名页或可迁移页。

我们在清单 2-19 中检查 struct slab 数据结构。

```text
8  /* Reuses the bits in struct page */
9  struct slab {
10          unsigned long __page_flags;
11
12  #if defined(CONFIG_SLAB)
13
14          union {
15                  struct list_head slab_list;
16                  struct rcu_head rcu_head;
17           };
18          struct kmem_cache *slab_cache;
19          void *freelist; /* array of free object indexes */
20          void *s_mem;    /* first object */
21          unsigned int active;
22
23  #elif defined(CONFIG_SLUB)
24
25          union {
26                  struct list_head slab_list;
27                  struct rcu_head rcu_head;
```

<!-- page: 40 -->

```text
28  #ifdef CONFIG_SLUB_CPU_PARTIAL
29                  struct {
30                          struct slab *next;
31                          int slabs;      /* Nr of slabs left */
32                    };
33  #endif
34           };
35          struct kmem_cache *slab_cache;
36          /* Double-word boundary */
37          void *freelist;         /* first free object */
38          union {
39                  unsigned long counters;
40                  struct {
41                          unsigned inuse:16;
42                          unsigned objects:15;
43                          unsigned frozen:1;
44                    };
45           };
46          unsigned int __unused;
47
48  #elif defined(CONFIG_SLOB)
49
50          struct list_head slab_list;
51          void *__unused_1;
52          void *freelist;         /* first free block */
53          long units;
54          unsigned int __unused_2;
55
56  #else
57  #error "Unexpected slab allocator configured"
58  #endif
59
60          atomic_t __page_refcount;
61  #ifdef CONFIG_MEMCG
62          unsigned long memcg_data;
63  #endif
64  };
Listing 2-19: mm/slab.h: struct slab
```

有多种 slab 分配器可供选择，其结构因所使用的分配器而异（如果选择 SLUB，则还取决于是否设置了 CONFIG_SLUB_CPU_PARTIAL 配置选项）。

### 我们将依次考察每一类 slab 分配器。

<!-- page: 41 -->

#### 2.1.2.1 slab 分配器

```text
0
4
8
12
struct list_head slab_list                 struct rcu_head rcu_head
16
20
24
struct kmem_cache *slab_cache
28
32
void *freelist
36
40
void *s_mem
44
48
unsigned int active
52
```

活动 slab 页 RCU 释放 slab 页

```text
Figure 2-8: CONFIG_SLAB struct slab
```

每种不同的分配器都有略微不同的字段，这里考察 SLAB 分配器特有的字段（不幸的是，slab 分配超出了本书的范围）：

- freelist – 一个先进先出（FIFO）队列，包含空闲对象的索引，这些索引指向 s_mem。

- s_mem – 一个连续的 slab 对象数组，freelist 中的索引指向该数组。

- active – 这是正在使用的 slab 对象的数量（即从该页中分配的对象数量）。

![Vector illustrations or tables on PDF page 41](../images/page-0041-vector-snapshot.png)

<!-- page: 42 -->

#### 2.1.2.2 SLUB 分配器

```text
0
4
8
struct slab *next
12
struct list_head slab_list
struct rcu_head rcu_head
16
int slabs
20
24
struct kmem_cache *slab_cache
28
32
void *freelist
36
40
unsigned long counters = unsigned inuse:16, objects:15, frozen:1
44
48
52
```

活动 slab 页 活动、每 CPU 部分缓存 RCU 释放 slab 页

```text
Figure 2-9: CONFIG_SLUB struct slab
```

请注意，此处的“活动、每 CPU 部分缓存”字段是通过设置 CONFIG_SLUB_CPU_PARTIAL 配置选项启用的。

简要查看每个 SLUB 特定字段：

- next –（仅当设置 CONFIG_SLUB_CPU_PARTIAL 时）如果当前 slab 对象仅代表整体缓存的一部分，则此字段指向下一个 slab。

- slabs –（仅当设置 CONFIG_SLUB_CPU_PARTIAL 时）此特定缓存中的 slab 数量。

- freelist – 线程安全的空闲对象可访问列表。

- counters – 由位域 inuse、objects 和 frozen 组成，提供 counters 变量以便一次性复制所有这些字段。

![Vector illustrations or tables on PDF page 42](../images/page-0042-vector-snapshot.png)

<!-- page: 43 -->

#### 2.1.2.3 SLOB 分配器

```text
0
4
8
12
struct list_head slab_list
16
20
24
28
32
void *freelist
36
40
long units
44
48
52
Figure 2-10: CONFIG_SLOB struct slab
```

简要查看 SLOB 特有的字段：

```text
• freelist – Pointer to the first free struct slob_block.
```

- units – 如果为正值，表示该块的大小；如果为负值，表示下一个块的偏移量。

### 2.1.3 页标志

描述页属性的页标志存储在 struct page 中的三个独立字段中：

![Vector illustrations or tables on PDF page 43](../images/page-0043-vector-snapshot.png)

<!-- page: 44 -->

- struct page->flags – 该字段专门用于设置大量标志中的任意一个，每个标志均在 enum pageflags 中定义。共有 28 个基本标志，此外还有重载这些标志的附加标志。

- struct page->page_type – 该字段为非 slab、非用户可映射页定义了附加字段，这些字段以预处理器宏的形式声明，但仍保留与 flags 字段相同的 PG_ 前缀。

- struct page->mapping – 该字段的最低两位可设置为 PAGE_MAPPING_ANON、PAGE_MAPPING_MOVABLE 或两者的组合 PAGE_MAPPING_KSM。这些位指示该页是匿名页、可迁移页，还是内核同页合并（KSM）功能的一部分。这些位当然都带有 PAGE_MAPPING_ 前缀。

大多数页标志及相关函数定义在 include/linux/page-flags.h 头文件中。标志通过形如 xxxPageyyy 的 test/set/clear 函数进行访问。大多数标志由宏生成，但少数需要特殊处理的标志是手动声明的。无论哪种情况，它们都遵循相同的命名约定：

- Pagexxx() – 这是一个布尔函数，仅用于测试标志是否已设置。

- SetPagexxx() – 设置该标志，并保证此操作是原子的。

- __SetPagexxx() – 设置该标志，但不保证是原子操作。

- TestSetPagexxx() – 设置该标志，并以布尔值形式返回旧状态，保证此操作是原子的。

- ClearPagexxx() – 清除该标志，并保证此操作是原子的。

- __ClearPagexxx() – 清除该标志，但不保证是原子操作。

- TestClearPagexxx() – 清除该标志，并以布尔值形式返回旧状态，保证此操作是原子的。

在大多数情况下，标志指定了一种策略，该策略会对页进行检查，并可能转换访问标志所针对的页：

- PF_POISONED_CHECK – 通过 PagePoisoned() 检查 flags 字段是否被设置为已知的“毒化”值，这意味着标志无效。此检查始终强制执行，并且在下述所有策略中，除了它们各自的检查外，都会进行此项检查。

- PF_ANY – 可用于任何页，无论其是复合页、头页还是尾页。

- PF_HEAD – 如果页是复合页，则通过 compound_head() 将其转换为头页；否则不做任何操作。

- PF_ONLY_HEAD – 始终检查以确保该页不是尾页。

- PF_NO_TAIL – 如果 setting/clearing.，则检查以确保该页不是尾页。

- PF_NO_COMPOUND – 如果 setting/- 清除，则检查以确保该页不是复合页。

<!-- page: 45 -->

- PF_SECOND – 始终检查以确保它是头页，并访问第二页（即第一个尾页）上的标志。

请注意，这些检查是通过 VM_BUG_ON_PGFLAGS() 执行的，只有当配置了 CONFIG_DEBUG_VM_PGTABLE 时，它在运行时才会执行有意义的操作。

我们在表 2-1 中检查了所有可用的页标志辅助函数。

<!-- page: 46 -->

## 表 2-1：页标志辅助函数

### 测试 设置 清除 策略 标志

```text
PageActive            SetPageActive              (__,Test)ClearPageActive      PF_HEAD        PG_active
PageAnon†               -                               -                                  -                 PAGE_MAPPING_ANON
PageAnonExclusive∗∗   SetPageAnonExclusive∗∗     (__)ClearPageAnonExclusive∗∗  PF_ANY         ←PG_anon_exclusive
PageBuddy∗            __SetPageBuddy∗            __ClearPageBudy∗              -               PG_buddy
PageChecked           SetPageChecked             ClearPageChecked              PF_NO_COMPOUND ←PG_checked
PageCompound‡         -                           ClearPageCompound‡            -               -
PageDirty             (Test)SetPageDirty         (__,Test)ClearPageDirty       PF_HEAD        PG_dirty
PageDoubleMap         (Test)SetPageDoubleMap     (Test)ClearPageDoubleMap      PF_SECOND      ←PG_double_map
PageError             SetPageError               (Test)ClearPageError          PF_NO_TAIL     PG_error
PageForeign           SetPageForeign             ClearPageForeign              PF_NO_COMPOUND ←PG_foreign
PageGuard∗            __SetPageGuard∗            __ClearPageGuard∗             -               PG_guard
PageHasHWPoisoned     (Test)SetPageHasHWPoisoned (Test)ClearPageHasHWPoisoned  PF_SECOND      ←PG_has_hwpoisoned
PageHead∗∗            __SetPageHead              (__)ClearPageHead             PF_ANY         PG_head
PageHeadHuge‡          -                               -                                  -                 -
PageHuge‡               -                               -                                  -                 -
PageHWPoison          (Test)SetPageHWPoison      (Test)ClearPageHWPoison       PF_ANY         PG_hwpoison
PageIdle              SetPageIdle                ClearPageIdle                 PF_ANY         PG_idle
PageIsolated          SetPageIsolated            ClearPageIsolated             PF_ANY         ←PG_isolated
PageKsm†                -                               -                                  -                 PAGE_MAPPING_KSM
PageLocked            __SetPageLocked            __ClearPageLocked             PF_NO_TAIL     PG_locked
PageLRU               SetPageLRU                 (__,Test)ClearPageLRU         PF_HEAD        PG_lru
PageMappedToDisk      SetPageMappedToDisk        ClearPageMappedToDisk         PF_NO_TAIL     PG_mappedtodisk
PageMappingFlags†      -                               -                                  -                 PAGE_MAPPING_FLAGS
PageMlocked           (Test)SetPageMlocked       (__,Test)ClearPageMlocked     PF_NO_TAIL     PG_mlocked
(__)PageMovable†      __SetPageMovable†          __ClearPageMovable†           -               PAGE_MAPPING_MOVABLE
PageOffline∗          __SetPageOffline∗          __ClearPageOffline∗           -               PG_offline
PageOwnerPriv1        SetPageOwnerPriv1          (Test)ClearPageOwnerPriv1     PF_ANY         PG_owner_priv_1
PagePinned            (Test)SetPagePinned        (Test)ClearPagePinned         PF_NO_COMPOUND PG_pinned
PagePoisoned‡          -                               -                                  -                 -
PagePrivate           SetPagePrivate             ClearPagePrivate              PF_ANY         PG_private
PagePrivate2          (Test)SetPagePrivate2      (Test)ClearPagePrivate2       PF_ANY         PG_private_2
PageReadahead         SetPageReadahead           (Test)ClearPageReadahead      PF_NO_COMPOUND ←PG_readahead
PageReclaim           SetPageReclaim             (Test)ClearPageReclaim        PF_NO_TAIL     PG_reclaim
PageReferenced        (__)SetPageReferenced      (__,Test)ClearPageReferenced  PF_HEAD        PG_referenced
PageReported          __SetPageReported          __ClearPageReported           PF_NO_COMPOUND ←PG_reported
PageReserved          (__)SetPageReserved        (__)ClearPageReserved         PF_NO_COMPOUND PG_reserved
PageSavePinned        SetPageSavePinned          ClearPageSavePinned           PF_NO_COMPOUND ←PG_savepinned
PageSkipKASanPoison   SetSkipKASanPoison         ClearSkipKASanPoison          PF_HEAD        PG_skip_kasan_poison
PageSlab              __SetPageSlab              __ClearPageSlab               PF_NO_TAIL     PG_slab
PageSlobFree          SetPageSlobFree            ClearPageSlobFree             PF_NO_TAIL     ←PG_slob_free
PageSwapBacked        (__)SetPageSwapBacked      (__)ClearPageSwapBacked       PF_NO_TAIL     PG_swapbacked
PageSwapCache∗∗       SetPageSwapCache           ClearPageSwapCache            PF_NO_TAIL     ←PG_swapcache
PageTable∗            __SetPageTable∗            __ClearPageTable∗             -               PG_table
PageTail‡               -                               -                                  -                 -
PageTransCompound‡     -                               -                                  -                 -
PageTransHuge‡         -                               -                                  -                 -
PageTransTail‡         -                               -                                  -                 -
PageUncached          SetPageUncached            ClearPageUncached             PF_NO_COMPOUND PG_uncached
PageUnevictable       SetPageUnevictable         (__,Test)ClearPageUnevictable PF_HEAD        PG_unevictable
PageUptodate∗∗        (__)SetPageUptodate∗∗      ClearPageUptodate             PF_NO_TAIL     PG_uptodate
PageVmemmapSelfHosted SetPageVmemmapSelfHosted   ClearPageVmemmapSelfHosted    PF_ANY         ←PG_owner_priv_1
PageWaiters           SetPageWaiters             ClearPageWaiters              PF_ONLY_HEAD   PG_waiters
PageWorkingset        SetPageWorkingset          (Test)ClearPageWorkingset     PF_HEAD        PG_workingset
PageWriteback         (Test)SetPageWriteback     (Test)ClearPageWriteback      PF_NO_TAIL     PG_writeback
PageXenRemapped       SetPageXenRemapped         ClearPageXenRemapped          PF_NO_COMPOUND ←PG_xen_remapped
PageYoung             SetPageYoung               TestClearPageYoung            PF_ANY         PG_young
```

# 图例：

![Vector illustrations or tables on PDF page 46](../images/page-0046-vector-snapshot.png)

<!-- page: 47 -->

- （无符号） – 表示该标志存储在 struct page->flags 中，且相关函数由宏生成。

- ∗ – 表示该标志存储在 struct page->page_type 中，且相关函数由宏生成。

- ∗∗ – 表示该函数引用了 struct page->flags 中的标志，但它是手动实现的，而非由宏生成。

- † – 表示该标志存储在 struct page->mapping 中，且它是手动实现的，而非由宏生成。

- ‡ – 表示该函数是手动实现的，但没有与之关联的标志，不过遵循相同的命名约定。

- ← – 表示该标志复用了现有的标志，而不是拥有自己独立的位。

enum pageflags 中的 PG_arch_1、PG_arch_2 和 PG_fscache 标志没有关联的函数，因此被排除在前面的表格之外。此外，其中一些标志的可用性取决于配置选项是否被设置。

我们将逐一检查每个标志，但在这样做之前，让我们先检查关键的 struct folio 数据结构。

## 2.2 struct folio

虽然复合页（compound pages）是一个有用的抽象，但对于任何使用指向 struct page 指针的代码来说，它都会造成一种不幸的歧义——你可能始终在处理一个任意的尾页（tail page）。这是一个问题，因为复合页的元数据位于头页（head page）上，或者位于紧随其后的某个尾页上。

因此，历史上任何必须处理 struct page 的函数都会通过 compound_head() 进行处理，该函数以页为输入，并保证如果该页是复合页则返回头页，否则返回该页本身。

这显然是次优的，并导致函数意外地弱类型化——如果不仔细检查代码，就无法知道由 struct page 参数化的函数是打算与头页（或非复合页）交互，还是与尾页交互。

struct folio 通过明确保证它要么是非复合页，要么是复合页的头页，从而解决了这些缺陷。它与 struct page 二进制兼容，并且可以使用一些在 struct page 和 struct folio 之间进行转换的包装函数（page_folio() 和 folio_page()）来替代它。

这些包装函数旨在随着内核逐渐在越来越多的地方直接使用 struct folio 而随时间推移从内核中移除。

struct folio 的声明还提供了一个精彩的描述：“页簇是一组在物理上、虚拟上和逻辑上连续的字节。其大小是 2 的幂，并且对齐到相同的 2 的幂。它至少

<!-- page: 48 -->

与 PAGE_SIZE 一样大。如果它在页缓存中，它位于文件偏移量处，该偏移量是该 2 的幂的倍数。它可能被映射到用户空间，地址可以是任意的页偏移量，但其内核虚拟地址（virtual address）对齐到其大小。”

我们将在本章稍后检查物理内存的分配，并在下一章检查虚拟内存，但足以说明这两者正如这里描述的那样精确对齐。

### 我们在清单 2-20 中检查 struct folio 数据结构。

```text
231  /**
232   * struct folio - Represents a contiguous set of bytes.
233   * @flags: Identical to the page flags.
234   * @lru: Least Recently Used list; tracks how recently this folio was used.
235   * @mlock_count: Number of times this folio has been pinned by mlock().
236   * @mapping: The file this page belongs to, or refers to the anon_vma for
237   *    anonymous memory.
238   * @index: Offset within the file, in units of pages.  For anonymous memory,
239   *    this is the index from the beginning of the mmap.
240   * @private: Filesystem per-folio data (see folio_attach_private()).
241   *    Used for swp_entry_t if folio_test_swapcache().
242   * @_mapcount: Do not access this member directly.  Use folio_mapcount() to
243   *    find out how many times this folio is mapped by userspace.
244   * @_refcount: Do not access this member directly.  Use folio_ref_count()
245   *    to find how many references there are to this folio.
246   * @memcg_data: Memory Control Group data.
247   *
248   * A folio is a physically, virtually and logically contiguous set
249   * of bytes.  It is a power-of-two in size, and it is aligned to that
250   * same power-of-two.  It is at least as large as %PAGE_SIZE.  If it is
251   * in the page cache, it is at a file offset which is a multiple of that
252   * power-of-two.  It may be mapped into userspace at an address which is
253   * at an arbitrary page offset, but its kernel virtual address is aligned
254   * to its size.
255   */
256  struct folio {
257          /* private: don't document the anon union */
258          union {
259                  struct {
260          /* public: */
261                          unsigned long flags;
262                          union {
263                                  struct list_head lru;
264          /* private: avoid cluttering the output */
265                                  struct {
266                                          void *__filler;
267          /* public: */
268                                          unsigned int mlock_count;
269          /* private: */
```

<!-- page: 49 -->

```text
270                                     };
271          /* public: */
272                            };
273                          struct address_space *mapping;
274                          pgoff_t index;
275                          void *private;
276                          atomic_t _mapcount;
277                          atomic_t _refcount;
278  #ifdef CONFIG_MEMCG
279                          unsigned long memcg_data;
280  #endif
281          /* private: the union with struct page is transitional */
282                    };
283                  struct page page;
284           };
285  };
Listing 2-20: include/linux/mm_types.h: struct folio
```

这镜像了用于匿名/页缓存页的 struct page 结构，并与 struct page 类型联合（union）在一起以方便使用（这被 folio_page() 使用）。

### 我们在图 2-11 中以图形形式对此进行了考察。

![Vector illustrations or tables on PDF page 49](../images/page-0049-vector-snapshot.png)

<!-- page: 50 -->

```text
0
unsigned long flags
4
8
12
struct list_head lru
16
unsigned int mlock_count
20
24
struct address_space *mapping
28
struct page fields
32
pgoff_t index
36
40
unsigned long private
44
48
atomic_t _mapcount
52
atomic_t _refcount
56
unsigned long memcg_data
60
64
```

Anonymous page Page cache Page union

```text
Figure 2-11: struct folio
```

由于页结构（page structure）的大多数使用场景是匿名页（anonymous page）或页缓存页，页簇数据结构直接包含这些字段，并且这些字段与 struct page 二进制兼容（即字段精确放置在 struct page 中相同字段的相同偏移量处）。

### 让我们考察用于在 struct page 和 struct folio 代码之间进行转换的辅助函数代码。

folio_page() 及其姊妹函数 page_folio() 是其中的关键，因为它们允许在 struct page 和 struct folio 之间进行转换。

### 我们在清单 2-21 中考察 page_folio()。

```text
262  /**
263   * page_folio - Converts from page to folio.
264   * @p: The page.
```

![Vector illustrations or tables on PDF page 50](../images/page-0050-vector-snapshot.png)

<!-- page: 51 -->

```text
265   *
266   * Every page is part of a folio.  This function cannot be called on a
267   * NULL pointer.
268   *
269   * Context: No reference, nor lock is required on @page.  If the caller
270   * does not hold a reference, this call may race with a folio split, so
271   * it should re-check the folio still contains this page after gaining
272   * a reference on the folio.
273   * Return: The folio which contains this page.
274   */
275  #define page_folio(p)           (_Generic((p),                          \
276          const struct page *:    (const struct folio *)_compound_head(p), \
277          struct page *:          (struct folio *)_compound_head(p)))
Listing 2-21: include/linux/page-flags.h: page_folio()
```

### 我们在清单 2-22 中考察 folio_page()。

```text
279  /**
280   * folio_page - Return a page from a folio.
281   * @folio: The folio.
282   * @n: The page number to return.
283   *
284   * @n is relative to the start of the folio.  This function does not
285   * check that the page number lies within @folio; the caller is presumed
286   * to have a reference to the page.
287   */
288  #define folio_page(folio, n)    nth_page(&(folio)->page, n)
Listing 2-22: include/linux/page-flags.h: folio_page()
```

由于从页到页簇的转换可以从任何基础页（base page）进行，page_folio() 隐式地应用了 _compound_head()，它是 compound_head() 的非类型化版本，因此该函数只需以页作为参数即可。

folio_page() 稍微复杂一些，因为调用者可能希望访问头页（head page）或特定的尾页（tail page）。这通过提供一个索引参数来解决，以便调用者可以指示需要哪个页。

由于某些标志位于尾页上，拥有一个辅助函数来检索位于特定页上的页标志是方便的，这由 folio_flags() 提供，如清单 2-23 所示。

```text
315  static unsigned long *folio_flags(struct folio *folio, unsigned n)
316  {
317          struct page *page = &folio->page;
318
319          VM_BUG_ON_PGFLAGS(PageTail(page), page);
320          VM_BUG_ON_PGFLAGS(n > 0 && !test_bit(PG_head, &page->flags), page);
321          return &page[n].flags;
322  }
```

<!-- page: 52 -->

```text
Listing 2-23: include/linux/page-flags.h: folio_flags()
```

它执行预期的功能，并带有用于检查健全性的调试断言（仅在设置 CONFIG_DEBUG_VM_PGTABLE 时启用）。这些断言确保页簇页不是尾页（这意味着出了严重错误），并且如果正在测试尾页，则头页已设置 PG_head，断言正在检查的是一个复合页（compound page）。

struct folio 的字段具有与 struct page 相同的含义，同样，_mapcount 和 _refcount 字段不应直接访问，而应分别通过 folio_mapcount() 和 folio_ref_count() 访问（尽管引用计数通常由 folio_get() 和 folio_put() 处理）。

标志辅助函数以与 struct page 相同的方式在 include/linux/page-flags.h 头文件中生成，只是约定它们使用 folio_ 前缀而不是 Page 前缀。此外，策略（policies）不是以相同的方式强制执行的，而是宏将指定的策略加上 FOLIO_ 前缀，并为每个策略设置定义，例如 FOLIO_PF_ANY。这通过 folio_flags() 选择要检查的适当页，但跳过任何 CONFIG_DEBUG_VM_PGTABLE 检查。考察等效的 folio 前缀：

```text
• folio_test_xxx() (equivalent of Pagexxx())
• folio_set_xxx() (equivalent of SetPagexxx())
• __folio_set_xxx() (equivalent of __SetPagexxx())
• folio_test_set_xxx() (equivalent of TestSetPagexxx())
• folio_clear_xxx() (equivalent of ClearPagexxx())
• __folio_clear_xxx() (equivalent of __ClearPagexxx())
• folio_test_clear_xxx() (equivalent of TestClearPagexxx())
```

我们在表 2-2 中考察所有 folio 标志辅助函数。

<!-- page: 53 -->

# 表 2-2：页簇标志辅助函数

### 测试 设置 清除 页标志

```text
folio_test_active              folio_set_active                (__)folio_(test_)clear_active      0     PG_active
folio_test_anon†               -                               -                                  0     PAGE_MAPPING_ANON
folio_test_checked             folio_set_checked               folio_clear_checked                0     ←PG_checked
folio_test_dirty               folio_(test_)set_dirty          (__)folio_(test_)clear_dirty       0     PG_dirty
folio_test_double_map          folio_(test_)set_double_map     folio_(test_)clear_double_map      1     ←PG_double_map
folio_test_error               folio_set_error                 folio_(test_)clear_error           0     PG_error
folio_test_foreign             folio_set_foreign               folio_clear_foreign                0     ←PG_foreign
folio_test_has_hwpoisoned      folio_(test_)set_has_hwpoisoned folio_(test_)clear_has_hwpoisoned  1     ←PG_has_hwpoisoned
folio_test_head∗∗              __folio_set_head                (__)folio_clear_head               0     PG_head
folio_test_hugetlb‡             -                                 -                                     0      -
folio_test_hwpoison            folio_(test_)set_hwpoison       folio_(test_)clear_hwpoison        0     PG_hwpoison
folio_test_idle                folio_set_idle                  folio_clear_idle                   0     PG_idle
folio_test_isolated            folio_set_isolated              folio_clear_isolated               0     ←PG_isolated
folio_test_ksm†                -                               -                                  0     PAGE_MAPPING_KSM
folio_test_large∗∗             -                               -                                  0     PG_head
folio_test_locked              __folio_set_locked              __folio_clear_locked               0     PG_locked
folio_test_lru                 folio_set_lru                   (__)folio_(test_)clear_lru         0     PG_lru
folio_test_mappedtodisk        folio_set_mappedtodisk          folio_clear_mappedtodisk           0     PG_mappedtodisk
folio_mapping_flags†           -                               -                                  0     PAGE_MAPPING_FLAGS
folio_test_mlocked             folio_(test_)set_mlocked        (__)folio_(test_)clear_mlocked     0     PG_mlocked
folio_test_movable             -                               -                                  0     PAGE_MAPPING_MOVABLE
folio_test_owner_priv_1        folio_set_owner_priv_1          folio_(test_)clear_owner_priv_1    0     PG_owner_priv_1
folio_test_pinned              folio_(test_)set_pinned         folio_(test_)clear_pinned          0     PG_pinned
folio_test_private             folio_set_private               folio_clear_private                0     PG_private
folio_test_private_2           folio_(test_)set_private_2      folio_(test_)clear_private_2       0     PG_private_2
folio_test_readahead           folio_set_readahead             folio_(test_)clear_readahead       0     ←PG_readahead
folio_test_reclaim             folio_set_reclaim               folio_(test_)clear_reclaim         0     PG_reclaim
folio_test_referenced          (__)folio_set_referenced        (__)folio_(test_)clear_referenced  0     PG_referenced
folio_test_reported            __folio_set_reported            __folio_clear_reported             0     ←PG_reported
folio_test_reserved            (__)folio_set_reserved          (__)folio_clear_reserved           0     PG_reserved
folio_test_savepinned          folio_set_savepinned            folio_clear_savepinned             0     ←PG_savepinned
folio_test_skip_kasan_poison   folio_set_skip_kasan_poison     folio_clear_skip_kasan_poison      0     PG_skip_kasan_poison
folio_test_slab                __folio_set_slab                __folio_clear_slab                 0     PG_slab
folio_test_slob_free           folio_set_slob_free             folio_clear_slob_free              0     ←PG_slob_free
folio_test_swapbacked          (__)folio_set_swapbacked        (__)folio_clear_swapbacked         0     PG_swapbacked
folio_test_swapcache∗∗         folio_set_swapcache             folio_clear_swapcache              0     ←PG_swapcache
folio_test_transhuge‡           -                                 -                                     0      -
folio_test_uncached            folio_set_uncached              folio_clear_uncached               0     PG_uncached
folio_test_unevictable         folio_set_unevictable           (__)folio_(test_)clear_unevictable 0     PG_unevictable
folio_test_uptodate∗∗          (__)folio_mark_uptodate∗∗       folio_clear_uptodate               0     PG_uptodate
folio_test_vmemmap_self_hosted folio_set_vmemmap_self_hosted   folio_clear_vmemmap_self_hosted    0     ←PG_owner_priv_1
folio_test_waiters             folio_set_waiters               folio_clear_waiters                0     PG_waiters
folio_test_workingset          folio_set_workingset            folio_(test_)clear_workingset      0     PG_workingset
folio_test_writeback           folio_(test_)set_writeback      folio_(test_)clear_writeback       0     PG_writeback
folio_test_xen_remapped        folio_set_xen_remapped          folio_clear_xen_remapped           0     ←PG_xen_remapped
folio_test_young               folio_set_young                 folio_test_clear_young             0     PG_young
```

# 如前所述，符号含义如下：

# - （无符号） – 表示该标志存储在 struct folio->flags 中，且该函数由宏生成。

- ∗∗ – 表示该函数引用了 struct folio->flags 中的标志，但它是手动实现的，而非由宏生成。

- † – 表示该标志存储在 struct folio->mapping 中，并且是手动实现的，而非由宏生成。

- ‡ – 表示该函数是手动实现的，但没有关联的标志，不过遵循相同的命名约定。

# - ← – 表示该标志复用了现有标志，而不是分配自己的位。

![Vector illustrations or tables on PDF page 53](../images/page-0053-vector-snapshot.png)

<!-- page: 54 -->

注释：

- 由于实际上并未对页簇标志辅助函数应用任何策略，策略列被替换为 struct page 偏移量，指示哪个 struct page 实际包含辅助函数引用的 flags 字段。

- 没有页簇标志辅助函数引用 struct page->page_type。

- folio_mapping_flags()（相当于 PageMappingFlags()）打破了页簇标志测试以 folio_test_ 为前缀的约定。

## 2.3 物理内存模型

虽然我们讨论了 struct page（以及等效的 struct folio 对象），但我们尚未探讨这些对象具体存储在哪里以及如何维护。这种实现方式被称为系统的物理内存模型。它描述了 struct page 对象的布局，并且由于这种布局旨在表示物理内存，因此它也是系统中内存布局的一种表示。

从物理地址（通常方便地表示为页框号（PFNs），即物理地址按页大小移位后成为物理内存的索引，仿佛它是一个巨大的数组）转换为 struct page 或 struct folio 对象，或者反之，是内核中的一个关键任务，每当我们需要从地址访问页元数据或反之时都会执行此操作。

这是通过 page_to_pfn() 和 pfn_to_page() 宏实现的，其最终实现取决于内存模型。

有两种可用的内存模型 – 由 CONFIG_FLATMEM 指定的“扁平”内存模型和由 CONFIG_SPARSEMEM 指定的“稀疏”内存模型。

扁平内存模型声明了一个全局变量 mem_map，它只是一个 struct page 条目的数组。对于内存空洞存在冗余条目，并且不可用内存热插拔。这在现代系统中是不切实际的，因此我们不再进一步研究它。

稀疏内存模型维护表示分散的、“稀疏”的连续物理内存块的节（sections）。稀疏内存模型可以通过额外的配置选项进一步修改：

- CONFIG_SPARSEMEM_VMEMMAP – 提供一个虚拟映射全局变量 vmemmap，它实现了 mem_map 变量的虚拟等效物，用于 page_to_pfn() 和 pfn_to_page() 的快速实现。虚拟内存在第 3 章中讨论——简而言之，它允许将物理内存映射到任意地址。

- CONFIG_SPARSEMEM_EXTREME – 允许动态分配节（下文描述），从而在内存布局上提供完全的灵活性。

现代系统将使用稀疏内存模型并定义这两个配置选项，因此我们只研究此配置。

<!-- page: 55 -->

### 2.3.1 节

在稀疏内存模型中，连续的物理内存块由节表示。每个节由动态分配的（因为我们假设设置了 CONFIG_SPARSEMEM_EXTREME）数组 struct mem_section **mem_section 中的 struct mem_section 对象表示。

mem_section 数组是二维的，第一个索引被称为节根索引，第二个是根内的索引。每个根由一个包含 SECTIONS_PER_ROOT 个 struct mem_section 对象数组的基础页组成。更多细节见下文。

### 每个节跨越 SECTION_SIZE_BITS 位（因此是 2SECTION_SIZE_BITS

字节）。默认情况下，这是 27 位或 128 MiB（这是 x86-64 的 SECTION_SIZE_BITS 以及页大小低于 64 KiB 的 arm64 的 SECTION_SIZE_BITS 的情况）。

检查如清单 2-24 所示的 struct mem_section（由于我们假设稀疏内存模型，我们省略了此结构体的 CONFIG_PAGE_EXTENSION 部分）。

```text
1424 struct mem_section {
1425           /*
1426           * This is, logically, a pointer to an array of struct
1427           * pages.  However, it is stored with some other magic.
1428           * (see sparse.c::sparse_init_one_section())
1429            *
1430           * Additionally during early boot we encode node id of
1431           * the location of the section here to guide allocation.
1432           * (see sparse.c::memory_present())
1433            *
1434           * Making it a UL at least makes someone do a cast
1435           * before using it wrong.
1436            */
1437          unsigned long section_mem_map;
1438
1439          struct mem_section_usage *usage;
...
1448           /*
1449           * WARNING: mem_section must be a power-of-2 in size for the
1450           * calculation and use of SECTION_ROOT_MASK to make sense.
1451            */
1452 };
Listing 2-24: include/linux/mmzone.h: struct mem_section
```

section_mem_map 字段包含指向 struct page 数组的指针，并利用其至少对齐到 6 位的事实来存储一些 SECTION_* 标志，以存储节的各个属性。

可以通过 __section_mem_map_addr() 访问页数组。然而，由于我们只考虑设置了 CONFIG_SPARSEMEM_VMEMMAP 的系统，我们

<!-- page: 56 -->

通常不需要以这种方式访问页，因为我们只需偏移架构特定的 vmemmap 数组即可访问这些页。

usage 字段是一个 struct mem_section_usage 对象，其中包含一个位图，指示 PFN 是否为有效的内存区域（即我们是否实际可以使用它），以及描述节中包含的页块的标志。

注 位图是一系列字节，将字节内的单个位视为等于位偏移量的布尔值。

存储在 section_mem_map 中的节标志如下：

- SECTION_MARKED_PRESENT – 指示内存节实际物理存在于系统中。这由 present_section()、present_section_nr() 和 pfn_in_present_section() 测试。

- SECTION_HAS_MEM_MAP – 确定 section_mem_map 字段是否实际指向 struct page 对象数组，即节本身是否有效。这由 valid_section() 和 valid_section_nr() 检查，更重要的是由 pfn_valid() 检查。

- SECTION_IS_ONLINE – 确定可热插拔内存是否实际在线，并由 online_section() 和 online_section_nr() 检查。

- SECTION_IS_EARLY – 确定节是否正在进行早期内存初始化。由 early_section() 检查。

- SECTION_TAINT_ZONE_DEVICE – 与 SECTION_IS_ONLINE 一起使用，指示节是 ZONE_DEVICE 的一部分。由 online_device_section() 检查。此主题超出了本书的范围。

```text
We examine struct mem_section_usage in Listing 2-25.
1412 struct mem_section_usage {
1413 #ifdef CONFIG_SPARSEMEM_VMEMMAP
1414          DECLARE_BITMAP(subsection_map, SUBSECTIONS_PER_SECTION);
1415 #endif
1416          /* See declaration of similar field in struct zone */
1417          unsigned long pageblock_flags[0];
1418 };
Listing 2-25: include/linux/mmzone.h: struct mem_section_usage
```

subsection_map 字段是一个位图，指示子节是否有效，即我们是否实际能够使用它。可以通过 subsection_map_index() 将 PFN 转换为子节，并通过 pfn_section_valid() 检查其有效性。

每个区（section）被划分为大小为 SUBSECTION_SIZE 字节（SUBSECTION_SHIFT 位）的子区（subsection），该值被硬编码为 2 MiB。每个区包含 SUBSECTIONS_PER_SECTION 个子区，假设区的大小为 27 位，则每个区包含 64 个子区。

请注意，我们仅跟踪子区是否有效，而不是跟踪页，因此跟踪页是否实际有效的粒度为 2 MiB。在

<!-- page: 57 -->

内存初始化的早期阶段，当识别出内存范围时，包含有效页的整个子区都会被标记为有效。

### 2.3.2 PFN 有效性

因此，确定页框号（Page Frame Number, PFN）是否有效，简化为确定该 PFN 所属的区/子区，然后检查该 subsection_map 位图的过程。这由 pfn_valid() 执行，它通过 valid_section() 检查区的有效性，并通过 pfn_section_valid() 检查 PFN 所属子区的有效性，如清单 2-26 所示。

```text
1602 static inline int pfn_section_valid(struct mem_section *ms, unsigned long pfn)
1603 {
1604          int idx = subsection_map_index(pfn);
1605
1606          return test_bit(idx, ms->usage->subsection_map);
1607 }
Listing 2-26: include/linux/mmzone.h: pfn_section_valid()
```

我们通过 subsection_map_index() 确定区内的子区索引，并使用该索引访问区的 usage->subsection_map 字段，如清单 2-27 所示。

```text
1596 static inline int subsection_map_index(unsigned long pfn)
1597 {
1598          return (pfn & ~(PAGE_SECTION_MASK)) / PAGES_PER_SUBSECTION;
1599 }
Listing 2-27: include/linux/mmzone.h: subsection_map_index()
```

这简单地通过获取 PFN 在区内的偏移量的低位，并除以每个子区的页数，来找到子区偏移量。

### 2.3.3 PFN 与区之间的转换

处理区需要在 PFN 和 struct mem_section 对象之间进行转换。这是通过一系列函数实现的。首先是 pfn_to_section_nr()，它简单地确定区号，即区的索引（想象物理内存是一个简单的数组），如清单 2-28 所示。

```text
1384 static inline unsigned long pfn_to_section_nr(unsigned long pfn)
1385 {
1386          return pfn >> PFN_SECTION_SHIFT;
1387 }
Listing 2-28: include/linux/mmzone.h: pfn_to_section_nr()
```

一个更有用的函数是 __pfn_to_section()，它将 PFN 直接转换为 struct mem_section 对象，如清单 2-29 所示。

<!-- page: 58 -->

```text
1589 static inline struct mem_section *__pfn_to_section(unsigned long pfn)
1590 {
1591          return __nr_to_section(pfn_to_section_nr(pfn));
1592 }
Listing 2-29: include/linux/mmzone.h: __pfn_to_section()
```

这调用了 pfn_to_section_nr() 以获取 PFN 的区号，然后调用 __nr_to_section() 将其转换为 struct mem_section，如清单 2-30 所示。

```text
1475 static inline struct mem_section *__nr_to_section(unsigned long nr)
1476 {
1477          unsigned long root = SECTION_NR_TO_ROOT(nr);
1478
1479          if (unlikely(root >= NR_SECTION_ROOTS))
1480                  return NULL;
1481
1482 #ifdef CONFIG_SPARSEMEM_EXTREME
1483          if (!mem_section || !mem_section[root])
1484                  return NULL;
1485 #endif
1486          return &mem_section[root][nr & SECTION_ROOT_MASK];
1487 }
Listing 2-30: include/linux/mmzone.h: __nr_to_section()
```

这通过 SECTION_NR_TO_ROOT() 确定该区属于哪个根（root）（该宏简单地用 SECTIONS_PER_ROOT 除区号），并在 mem_section[][] 数组中查找该区，将其作为第一个索引，并通过 SECTION_ROOT_MASK 屏蔽低位来确定第二个数组索引。

### 2.3.4 页块标志

struct mem_section_usage 中的 pageblock_flags[] 数组，也称为区的使用图（use map），包含用于设置区内包含的页块（page block）属性的标志。

### 其大小为 SECTION_BLOCKFLAGS_BITS 位（因此 usemap_size(). bytes），如清单 2-31 所示

```text
1377 #define SECTION_BLOCKFLAGS_BITS \
1378          ((1UL << (PFN_SECTION_SHIFT - pageblock_order)) * NR_PAGEBLOCK_BITS)
Listing 2-31: include/linux/mmzone.h: SECTION_BLOCKFLAGS_BITS
```

这本质上是将每个区可以包含的页块数量乘以 NR_PAGEBLOCK_BITS。后者的值是 enum_pageblock_bits 中的最后一个条目，表示其大小，如清单 2-32 所示。

```text
18  enum pageblock_bits {
```

<!-- page: 59 -->

```text
19           PB_migrate,
20          PB_migrate_end = PB_migrate + PB_migratetype_bits - 1,
21                          /* 3 bits required for migrate types */
22          PB_migrate_skip,/* If set the block is skipped by compaction */
23
24           /*
25           * Assume the bits will always align on a word. If this assumption
26           * changes then get/set pageblock needs updating.
27            */
28           NR_PAGEBLOCK_BITS
29  };
Listing 2-32: include/linux/pageblock-flags.h: enum pageblock_bits
```

这为在 enum migratetype 中声明的每种迁移类型“预留”了足够的空间，并为额外的内存整理（compaction）标志添加了空间。

要获取此“使用图”，可以使用 section_to_usemap() 函数简单地获取区的 ->usage->pageblock_flags 字段。进而，get_pageblock_bitmap() 使用了该字段。

### 该值被描述为位图，但每次返回 NR_PAGEBLOCK_BITS 位，而不是单个位。

访问这些值是通过 get_pfnblock_flags_mask() 完成的，该函数进而调用 __get_pfnblock_flags_mask()，如清单 2-33 所示。

```text
550  static __always_inline
551  unsigned long __get_pfnblock_flags_mask(const struct page *page,
552                                          unsigned long pfn,
553                                          unsigned long mask)
554  {
555          unsigned long *bitmap;
556          unsigned long bitidx, word_bitidx;
557          unsigned long word;
558
559          bitmap = get_pageblock_bitmap(page, pfn);
560          bitidx = pfn_to_bitidx(page, pfn);
561          word_bitidx = bitidx / BITS_PER_LONG;
562          bitidx &= (BITS_PER_LONG-1);
563           /*
564           * This races, without locks, with set_pfnblock_flags_mask(). Ensure
565           * a consistent read of the memory array, so that results, even though
566           * racy, are not corrupted.
567            */
568          word = READ_ONCE(bitmap[word_bitidx]);
569          return (word >> bitidx) & mask;
570  }
Listing 2-33: mm/page_alloc.c: __get_pfnblock_flags_mask()
```

<!-- page: 60 -->

这仅仅是查找由 pfn_to_bitidx() 确定的位图内的索引，并应用提供的掩码。检查 pfn_to_bitidx()，如清单 2-34 所示。

```text
540  static inline int pfn_to_bitidx(const struct page *page, unsigned long pfn)
541  {
542  #ifdef CONFIG_SPARSEMEM
543          pfn &= (PAGES_PER_SECTION-1);
544  #else
545          pfn = pfn - round_down(page_zone(page)->zone_start_pfn,
pageblock_nr_pages);
546  #endif /* CONFIG_SPARSEMEM */
547          return (pfn >> pageblock_order) * NR_PAGEBLOCK_BITS;
548  }
Listing 2-34: mm/page_alloc.c: pfn_to_bitidx()
```

这通过用 PAGES_PER_SECTION 的低位进行掩码来获取 PFN 的低位，按 pageblock order 移位（注意此顺序以基本页为单位表示，因此我们可以整齐地处理以页为单位表示的 PFN），然后乘以 NR_PAGEBLOCK_BITS，即我们要检索的数据大小。

**注意** 由于这是一个 2 的幂，应用了经典的位运算技巧，即简单地减去 1 以将其下方的所有位设置为 1，用作掩码。例如，0b1000 - 1 是 0b0111。

这些值由 set_pfnblock_flags_mask() 设置，该函数执行类似的操作，只是小心处理数据竞争。

“使用映射”的一个重要用途是通过 get_pageblock_migratetype() 获取页块的迁移类型，该函数简单地调用 get_pfnblock_flags_mask() 并传入 MIGRATETYPE_MASK。

```text
The compaction skip flag is also retrieved from get_pfnblock_flags_mask()
in get_pageblock_skip().
```

### 2.3.5 查找 struct page/struct folio 对象

由于设置了 CONFIG_SPARSEMEM_VMEMMAP，struct page 对象（因此 struct folio 对象也是）是通过 vmemmap 全局变量查找的（x86-64 的 vmemmap 仅仅是内核已建立的虚拟内存映射中的一个偏移量，arm64 的 vmemmap 也是如此）。

从 PFN 转换为 page 是通过 pfn_to_page() 实现的，这是一个宏，它调用 __pfn_to_page()，如清单 2-35 所示。

```text
25  #define __pfn_to_page(pfn)      (vmemmap + (pfn))
Listing 2-35: include/asm-generic/memory_model.h: __pfn_to_page()
```

同样，反向转换如清单 2-36 所示。

```text
26  #define __page_to_pfn(page)     (unsigned long)((page) - vmemmap)
Listing 2-36: include/asm-generic/memory_model.h: __page_to_pfn()
```

<!-- page: 61 -->

这些操作极其简单，因为虚拟内存映射已经设置好，并且设计为只需进行偏移即可，当然，这是一种非常高效的页查找方式。

我们将在下一章中更多地讨论虚拟内存，但大体上，它是一种将物理内存中分散的页映射到任意“虚拟”地址的机制。

## 2.4 节点和内存区

计算机的物理布局可能导致内存的不同区域具有不同的访问时间，具体取决于从哪个核心访问它们。例如，考虑一台双插槽机器——这些机器通常在每个 CPU 插槽上连接有一组 RAM。访问连接到给定插槽的内存会很快，然而，访问属于另一个插槽的内存必须经过某种互连，因此相对于“本地”内存来说会慢。

为了考虑这一点，内核将核心和内存细分为 NUMA 节点。连接到 NUMA 节点的内存对于也位于该节点内的核心具有均匀的内存访问时间。

真实系统的架构可能很复杂，不同节点之间的互连可能具有不同的“距离”。可以通过在系统上调用 numactl --hardware 来检查这些架构。

每个节点代表一个物理连续的内存范围，尽管在该范围内可能存在“空洞”（要么是完全不存在的内存，要么是保留给设备或系统的范围）。

内存区描述了一个物理连续的内存范围，该范围因具有独特的属性而被分类——例如，ZONE_DMA32 描述了 32 位设备可以执行直接内存访问（DMA）操作的内存区。

给定的物理内存地址属于且仅属于一个内存区和一个节点。然而，内存区可以并且通常确实会重叠节点。每个节点由 pg_data_t 类型表示。这些结构中的每一个都包含一个 struct zone 对象数组，这些对象表示存在于该节点中的内存区部分。

每个内存区都指定了水位线，这些水位线决定了内存回收（即释放，也就是“回收”内存的努力）行为，如图 2-12 所示。

![Vector illustrations or tables on PDF page 61](../images/page-0061-vector-snapshot.png)

<!-- page: 62 -->

Free pages

Allocate pages

High

Start indirect reclaim on all nodes

If any zone in a node that could be allocated from at the requested order has free pages equal to or exceeding the high water mark, indirect reclaim sleeps for that node.

Low

Minimum

Direct reclaim, block until page allocated, or OOM.

Time

Figure 2-12: Zone Watermarks

如上所见，当内存区中的空闲页超过这些水位线时，会发生以下情况：

- WMARK_MIN – 当内存区中的空闲基本页等于或低于 WMARK_MIN 与低内存保留（见下文）之和时，分配会阻塞，同时执行直接回收（详见第 11.3 节）——内核将尝试释放足够的内存以满足分配。如果无法做到，可能会出现内存不足（OOM）状况（有关此问题的更多细节，请参阅 OOM 章节）。

- WMARK_LOW – 当内存区中的空闲基本页等于或低于 WMARK_LOW 时，kswapd 内核进程被唤醒以执行间接回收（详见第 11.4 节），尝试在分配节点掩码中的所有节点后台释放页，通过 wake_all_kswapds() 实现。

- WMARK_HIGH – 当节点中任何可以按请求顺序进行分配的内存区（该内存区曾低于 WMARK_LOW）的空闲基本页等于或高于 WMARK_HIGH 时，该节点的 kswapd 进程被放入睡眠状态。

- WMARK_PROMO – 用于 NUMA 平衡内存分层模式的水位线。这有一个非常具体的目的，有关更多细节，请参阅 sysctl/kernel 文档。

检查 pg_data_t 的简化版本，剥离除核心字段外的所有内容，如清单 2-37 所示。

```text
905  typedef struct pglist_data {
906           /*
907           * node_zones contains just the zones for THIS node. Not all of the
908           * zones may be populated, but it is the full list. It is referenced
by
909           * this node's node_zonelists as well as other node's node_zonelists.
910            */
911          struct zone node_zones[MAX_NR_ZONES];
```

![Vector illustrations or tables on PDF page 62](../images/page-0062-vector-snapshot.png)

<!-- page: 63 -->

```text
912
913           /*
914           * node_zonelists contains references to all zones in all nodes.
915           * Generally the first zones will be references to this node's
916           * node_zones.
917            */
918          struct zonelist node_zonelists[MAX_ZONELISTS];
919
920          int nr_zones; /* number of populated zones in this node */
...
942          unsigned long node_start_pfn;
943          unsigned long node_present_pages; /* total number of physical pages */
944          unsigned long node_spanned_pages; /* total size of physical page
945                                               range, including holes */
946          int node_id;
...
970           /*
971           * This is a per-node reserve of pages that are not available
972           * to userspace allocations.
973            */
974          unsigned long           totalreserve_pages;
...
1008          unsigned long           flags;
...
1015 } pg_data_t;
Listing 2-37: include/linux/mmzone.h: Simplified pg_data_t
```

每个节点的 pg_data_t 对象都包含与该节点关联的所有 struct zone 对象。它通常被称为 pgdat。

### 检查这些字段：

- node_zones – 一个 struct zone 对象数组，其中每个对象描述与该节点重叠的该内存区的部分。MAX_NR_ZONES 在构建时根据内核配置生成，并指示系统支持的最大内存区数量。

- node_zonelists – 一个 struct zonelist 对象数组，描述分配位置应按顺序尝试从中分配的内存区。如清单 2-38 所示进行检查。

```text
878  struct zonelist {
879          struct zoneref _zonerefs[MAX_ZONES_PER_ZONELIST + 1];
880  };
Listing 2-38: include/linux/mmzone.h: struct zonelist
```

共有 MAX_ZONELISTS 个这样的 struct zonelist，在 NUMA 系统中，它们是 ZONELIST_FALLBACK（索引 0）和 ZONELIST_NOFALLBACK（索引 1）。默认使用的 zonelist 是 ZONELIST_FALLBACK，它允许回退到除请求节点以外的其他节点。ZONELIST_NOFALLBACK 选项

<!-- page: 64 -->

用于支持 __GFP_THISNODE 分配标志，并且 zonelist 由 gfp_zonelist() 选择。如清单 2-39 所示检查 struct zoneref。

```text
859  struct zoneref {
860          struct zone *zone;      /* Pointer to actual zone */
861          int zone_idx;           /* zone_idx(zoneref->zone) */
862  };
Listing 2-39: include/linux/mmzone.h: struct zoneref
```

这引用了 struct zone，并存储了一个内存区索引以便使用。提供了访问器来访问这些字段 – zonelist_zone() 用于访问 struct zone 对象，zonelist_zone_idx() 用于访问索引，并且为了方便，zonelist_node_idx() 通过 zone_to_nid() 提供与该内存区关联的节点索引。即使对于未填充的内存区，这里也有内存区条目（如果内存区包含至少一个存在的页，即位于节点/内存区内存范围内且实际可分配的页，则该内存区被视为已填充）。可以通过 for_each_zone() 遍历在线节点上的所有内存区，可以通过 for_each_populated_zone() 遍历在线节点上的所有已填充内存区。

- nr_zones – 该节点中已填充内存区的数量（具有至少一个存在页的内存区）。通过 populated_zone() 确定内存区是否已填充。

- node_start_pfn – 该节点跨越的第一个页的页框号（Page Frame Number, PFN）。注意，这可能不是一个存在的页。最后一个 PFN 并未存储，而是通过 node_end_pfn() 推导得出，后者进而调用 pgdat_end_pfn()，该方法通过将 node_spanned_pages 加到 node_start_pfn 上来获得一个排他边界。

- node_present_pages – 确定存在页的数量，即节点内可分配的页（不属于内存空洞、在线且可用）。内存空洞是指由于物理上不存在、映射到设备或保留供系统使用而无法用于普通用途的物理内存范围。通过 node_present_pages() 访问。

- node_spanned_pages – 该节点跨越的物理内存范围，包括不可分配的 PFN。通过 node_spanned_pages() 访问。

- node_id – 也称为节点的 nid，一个标识节点的索引。

- totalreserve_pages – 计算每个节点保留的页数量，以服务于高优先级分配并防止 RAM 完全耗尽。这由 vm.lowmem_reserve_ratio 和 vm.min_free_kbytes sysctl 可调参数决定，并由 calculate_totalreserve_pages() 确定。

<!-- page: 65 -->

- flags – 指定指示节点各种特性的标志，用于修改内存回收行为。用于标志的位在 enum pgdat_flags 中声明：

– PGDAT_DIRTY – 指示节点上存在过多的脏页，这些脏页位于 LRU 的末尾，因此不会很快被排队进行回收。这在 shrink_node() 中设置。 – PGDAT_WRITEBACK – 指示节点上存在过多的正在回写（即正在将其内容写回磁盘）的页，用于回收目的。这也设置在 shrink_node() 中。 – PGDAT_RECLAIM_LOCKED – 指示节点上正在进行内存回收，并用于防止并发的回收尝试。在 node_reclaim() 中设置和清除。

通过 NODE_DATA() 辅助函数按节点索引（或 nid）访问节点。可以通过 page_to_nid() 确定节点的 ID（它编码在 struct page 的 flags 字段中）。

内存区由 enum zone_type 描述。可用的内存区由内核配置决定，但对于现代 64 位系统，通常包括：

- ZONE_DMA – 在 x86-64 架构上，这涵盖了具有博物馆价值的遗留设备能够执行直接内存访问（Direct Memory Access, DMA）的范围（DMA 是一种硬件独立于 CPU 将数据传输到/从内存的机制）。对于典型的 x86 系统，这涵盖了内存的前 24 位，即 16 MiB。然而，对于其他架构，特别是 arm64，这可能涵盖除放入可选内存区之外的所有内存。当设备可以访问任何位置的内存且无需分离时，就会出现这种情况。

- ZONE_DMA32 – 这涵盖了 32 位 DMA 设备能够执行 DMA 的范围，除非所有物理内存（除放入可选内存区之外的部分）都位于 ZONE_DMA 中。

- ZONE_NORMAL – 这包括未位于其他内存区中的剩余内存。

- ZONE_MOVABLE – 这是一个特殊的内存区，必须通过 kernelcore 和/或 movablecore 命令行参数启用。kernelcore 指定的内存将存在于 ZONE_MOVABLE 以外的内存区中，其余部分如果原本会被放置在 ZONE_NORMAL 中，则将被包含在 ZONE_MOVABLE 中。这样做的目的是将内核可以移动的分配保持在物理上连续的区域中，而不是将可移动和不可移动内存混合在一起。这有助于减少碎片并提高高阶页的可用性。

检查 struct zone 的简化版本，去除除核心字段外的所有内容，如清单 2-40 所示。

```text
515  struct zone {
516          /* Read-mostly fields */
517
```

<!-- page: 66 -->

```text
518          /* zone watermarks, access with *_wmark_pages(zone) macros */
519          unsigned long _watermark[NR_WMARK];
520          unsigned long watermark_boost;
521
522          unsigned long nr_reserved_highatomic;
523
524           /*
525           * We don't know if the memory that we're going to allocate will be
526           * freeable or/and it will be released eventually, so to avoid totally
527           * wasting several GB of ram we must reserve some of the lower zone
528           * memory (otherwise we risk to run OOM on the lower zones despite
529           * there being tons of freeable ram on the higher zones).  This array
is
530           * recalculated at runtime if the sysctl_lowmem_reserve_ratio sysctl
531           * changes.
532            */
533          long lowmem_reserve[MAX_NR_ZONES];
...
536          int node;
...
538          struct pglist_data      *zone_pgdat;
539          struct per_cpu_pages    __percpu *per_cpu_pageset;
540          struct per_cpu_zonestat __percpu *per_cpu_zonestats;
541           /*
542           * the high and batch values are copied to individual pagesets for
543           * faster access
544            */
545          int pageset_high;
546          int pageset_batch;
...
556          /* zone_start_pfn == zone_start_paddr >> PAGE_SHIFT */
557          unsigned long           zone_start_pfn;
...
601          atomic_long_t           managed_pages;
602          unsigned long           spanned_pages;
603          unsigned long           present_pages;
...
611          const char              *name;
...
632          /* free areas of different sizes */
633          struct free_area        free_area[MAX_ORDER];
634
635          /* zone flags, see below */
636          unsigned long           flags;
637
638          /* Primarily protects free_area */
639          spinlock_t              lock;
```

<!-- page: 67 -->

```text
...
677          bool                    contiguous;
...
680          /* Zone statistics */
681          atomic_long_t           vm_stat[NR_VM_ZONE_STAT_ITEMS];
682          atomic_long_t           vm_numa_event[NR_VM_NUMA_EVENT_ITEMS];
683  } ____cacheline_internodealigned_in_smp;
Listing 2-40: include/linux/mmzone.h: Simplified struct zone
```

查看每个字段：

```text
• _watermark – An array of NR_WMARK watermark values expressed in base
pages for each of the watermarks – WMARK_MIN, WMARK_LOW, WMARK_HIGH
and WMARK_PROMO. These should not be accessed directly but rather via
wmark_pages(), min_wmark_pages(), low_wmark_pages() or high_wmark_pages().
```

- watermark_boost – 一个用于提前进行内存回收而添加到水位线上的值。该值在 `boost_watermark()` 中设置，其幅度由可调参数 `vm.watermark_boost_factor` 进行缩放。当页块（pageblock）混合了不同迁移类型时，会设置此值。这是一种旨在减少碎片化的启发式方法，因此 `boost_watermark()` 仅从 `steal_suitable_fallback()` 中设置。

- nr_reserved_highatomic – 为独占的高阶原子分配（high-order atomic allocations）预留的页数量。

- lowmem_reserve – 指定当从分配请求指定的内存区以外的其他内存区分配页时，应保留的页数量。这是为了防止那些不需要从每个内存区分配页的分配请求耗尽页。下文将更详细地讨论此问题。该值在 `setup_per_zone_lowmem_reserve()` 中设置，并由可调参数 `vm.lowmem_reserve_ratio` 控制。

- node – 指示此 `struct zone` 所属内存区的节点 ID（或 nid）。通过 `zone_to_nid()` 访问，并由 `zone_set_nid()` 设置。

- zone_pgdat – 指向表示此内存区所属节点的 `pg_data_t` 对象的指针。

- per_cpu_pageset – 指向 `struct per_cpu_pages` 的每 CPU数组的指针，该数组描述了每 CPU 页（Per-CPU-Pages，或称页集），它们作为空闲页的每 CPU 缓存，以避免在页分配/释放时产生锁竞争。更多细节请参见第 2.7.3 节。每 CPU 数组（带有稀疏标签 `__percpu`）为每个核心都有一个条目，访问时根据当前核心进行偏移。会采取措施避免缓存行之间的伪共享（false sharing）。

- per_cpu_zonestats – 包含在 `struct per_cpu_zonestat` 对象中的每 CPU 内存区统计信息。

- pageset_high – 用于设置每个 `struct per_cpu_pages->high` 的值，指定每个页集应包含的最大基本页（base pages）数量。由 `pageset_update()` 设置（该函数由 `__zone_set_pageset_high_and_batch()` 设置）。

<!-- page: 68 -->

- pageset_batch – 用于设置每个 `struct per_cpu_pages->batch` 的值，指定在重新填充 PCP 列表时检索的页的批量大小。由 `pageset_update()` 设置（该函数由 `__zone_set_pageset_high_and_batch()` 设置）。

- zone_start_pfn – 此内存区跨越的第一个物理基本页的页框号（Page Frame Number, PFN）。

- spanned_pages – 此内存区对象跨越的基本页数量，例如 `zone_end_pfn - zone_start_pfn`，这包括所有“空洞”和预留页。

- present_pages – 物理上可用的基本页数量 – 等于跨越的页数量减去任何不可用的页（即“空洞”）。

- managed_pages – 可供伙伴分配器使用的页数量（这实际上等于存在的基本页数量减去预留页数量）。

- name – 指向描述该内存区的字符串的指针（例如 “ZONE_NORMAL”），取自 `zone_names[]` 静态数组。

- free_area – 按阶（order）索引的 `struct free_area` 空闲链表数组（每个 `struct free_area` 包含按迁移类型划分的 `struct page` 列表）。

- flags – 由 `enum zone_flags` 定义的、影响内存区行为的标志。

- lock – 内存区的自旋锁（Spin lock），用于访问空闲链表。

- contiguous – 一个布尔值，指示此内存区中没有空洞，这用作 `pageblock_pfn_to_page()` 中的优化。

- vm_stat – 此内存区的统计信息。

- vm_numa_event – 此内存区的 NUMA 特定统计信息。

可以通过 `zone_spans_pfn()` 确定某个 PFN 是否被某个内存区跨越，该函数简单地检查 PFN 是否小于或等于 `struct zone->zone_start_pfn` 且小于 `zone_end_pfn()`。

### 2.4.1 低内存保留

低内存保留（low memory reserve）机制旨在防止资源较少的内存区中的页被那些本可以由资源更丰富的内存区满足的分配请求耗尽。只有当在特定内存区尝试分配但无法由该内存区满足时，此机制才会生效。在这种情况下，分配器会尝试从其下方的内存区进行分配。

如前所述，现代 64 位系统将包含以下内存区（尽管 ZONE_MOVABLE 和 ZONE_DEVICE 是可选的）：

```text
1. ZONE_DMA
2. ZONE_DMA32
3. ZONE_NORMAL
4. ZONE_MOVABLE
5. ZONE_DEVICE
```

<!-- page: 69 -->

这也是这些内存区在 enum zone_type 中声明的顺序。这意味着 ZONE_DMA32 位于 ZONE_NORMAL 之下，ZONE_DEVICE 位于 ZONE_MOVABLE 之上，依此类推。

因此，指定从 ZONE_MOVABLE 进行的分配，如果该内存区没有可用内存，则可以从 ZONE_NORMAL、ZONE_DMA32 或 ZONE_DMA 中获取。

为了决定如何将这些低内存保留应用于这些分配，使用了可调参数 vm.lowmem_reserve_ratio。该参数指定了一组与可用内存区对应的整数。例如，在我的系统中观察到：

```text
[~]$ sysctl vm.lowmem_reserve_ratio
vm.lowmem_reserve_ratio = 256   128     32      0       0
```

每个整数按升序对应每个内存区，因此比率分配如表 2-3 所示。

表 2-3：低内存区比率

```text
ZONE_DMA ZONE_DMA32 ZONE_NORMAL ZONE_MOVABLE ZONE_DEVICE
1/256   1/128    1/32      0          0
```

请注意，非零比率会被取倒数，以确定每个内存区的额外保留倍数。零表示无调整。

这是一个相当令人困惑的主题，因此必须明确一点——我们使用的比率由我们实际最终分配所在的内存区指定，并应用于那些本可以从中分配但未分配的内存区的管理页总和。例如，如果我们请求 ZONE_NORMAL 但最终在 ZONE_DMA 中进行了分配，我们将建立 ZONE_NORMAL 和 ZONE_DMA32 中管理页总和的 1/256 作为保留。

该启发式算法以这种方式实现，以便惩罚与那些本可以从中分配但未分配的可用页数量成比例。

我们在表 2-4 中对此进行了可视化。

表 2-4：低内存区惩罚

```text
Actual                         Requested zone
zone        ZONE_DMA ZONE_DMA32 ZONE_NORMAL ZONE_MOVABLE ZONE_DEVICE
```

- ZONE_DMA
- 1/256 1/256 1/256 1/256

- ZONE_DMA32
- 1/128 1/128 1/128

```text
ZONE_NORMAL                  •         1/32       1/32
ZONE_MOVABLE                            •          0
ZONE_DEVICE                                           •
```

低内存保留值可以在 /proc/zoneinfo 中观察到，列在 ‘protection’ 下，依次为每个请求的内存区提供低内存基础页保留计数，例如在我的机器上：

![Vector illustrations or tables on PDF page 69](../images/page-0069-vector-snapshot.png)

<!-- page: 70 -->

```text
Node 0, zone      DMA
managed  3977
protection: (0, 2991, 10163, 30084, 30084)
Node 0, zone    DMA32
managed  765917
protection: (0, 0, 14344, 54185, 54185)
Node 0, zone   Normal
managed  1836032
protection: (0, 0, 0, 159364, 159364)
Node 0, zone  Movable
managed  5099663
protection: (0, 0, 0, 0, 0)
Node 0, zone  Device
managed  0
protection: (0, 0, 0, 0, 0)
```

### 我们在表 2-5 中检查了管理页的总和。

表 2-5：被绕过的内存区页

```text
Actual                         Requested zone
zone        ZONE_DMA ZONE_DMA32 ZONE_NORMAL  ZONE_MOVABLE ZONE_DEVICE
```

- ZONE_DMA
- 765,917 2,601,949 7,701,612 7,701,612

- ZONE_DMA32
- 1,836,032 6,935,695 6,935,695

- ZONE_NORMAL
- 5,099,663 5,099,663

```text
ZONE_MOVABLE                            •          0
ZONE_DEVICE                                            •
```

### 如果我们应用这些比率，可以在表 2-6 中观察到保留页需求。

表 2-6：保留页需求

```text
Actual                         Requested zone
zone        ZONE_DMA ZONE_DMA32 ZONE_NORMAL ZONE_MOVABLE ZONE_DEVICE
```

- ZONE_DMA
- 2,991 10,163 30,084 30,084

- ZONE_DMA32
- 14,344 54,185 54,185

- ZONE_NORMAL
- 159,364 159,364

```text
ZONE_MOVABLE                            •          0
ZONE_DEVICE                                           •
```

### 你可以看到，这些值与 /proc/zoneinfo 报告的数值正确对齐。

这些保留值被添加到由 __zone_watermark_ok() 确定的最小水位线值中，如清单 2-59 所示。

```text
3995           /*
3996           * Check watermarks for an order-0 allocation request. If these
3997           * are not met, then a high-order request also cannot go ahead
```

![Vector illustrations or tables on PDF page 70](../images/page-0070-vector-snapshot.png)

<!-- page: 71 -->

```text
3998           * even if a suitable page happened to be free.
3999            */
4000          if (free_pages <= min + z->lowmem_reserve[highest_zoneidx])
4001                  return false;
Listing 2-41: mm/page_alloc.c: Excerpt from __zone_watermark_ok()
```

这由 zone_watermark_fast() 调用——如果空闲页超过此值，则不允许分配，如清单 2-58 所示。

```text
4060                  if (usable_free > mark + z->lowmem_reserve[highest_zoneidx])
4061                          return true;
Listing 2-42: mm/page_alloc.c: Excerpt from zone_watermark_fast()
```

在这两种情况下，lowmem_reserve[] 值都是使用 highest_zoneidx 值引用的，该值指示分配请求所在的内存区。

这些页计数由 setup_per_zone_lowmem_reserve() 建立，你可以在其中看到该算法的运行情况。请注意，这由早期内存设置函数 init_per_zone_wmark_min() 触发，并在通过 lowmem_reserve_ratio_sysctl_handler() 更改可调参数时触发。

```text
Examining setup_per_zone_lowmem_reserve() as shown in Listing 2-43.
8642 /*
8643   * setup_per_zone_lowmem_reserve - called whenever
8644   *      sysctl_lowmem_reserve_ratio changes.  Ensures that each zone
8645   *      has a correct pages reserved value, so an adequate number of
8646   *      pages are left in the zone after a successful __alloc_pages().
8647   */
8648 static void setup_per_zone_lowmem_reserve(void)
8649 {
8650          struct pglist_data *pgdat;
8651          enum zone_type i, j;
8652
8653          for_each_online_pgdat(pgdat) {
8654                  for (i = 0; i < MAX_NR_ZONES - 1; i++) {
8655                          struct zone *zone = &pgdat->node_zones[i];
8656                          int ratio = sysctl_lowmem_reserve_ratio[i];
8657                          bool clear = !ratio || !zone_managed_pages(zone);
8658                          unsigned long managed_pages = 0;
8659
8660                          for (j = i + 1; j < MAX_NR_ZONES; j++) {
8661                                  struct zone *upper_zone = &pgdat->node_zones[j
];
8662
8663                                  managed_pages += zone_managed_pages(upper_zone
);
8664
8665                                  if (clear)
```

<!-- page: 72 -->

```text
8666                                          zone->lowmem_reserve[j] = 0;
8667                                     else
8668                                          zone->lowmem_reserve[j] =
managed_pages / ratio;
8669                            }
8670                    }
8671           }
8672
8673          /* update totalreserve_pages */
8674          calculate_totalreserve_pages();
8675 }
Listing 2-43: mm/page_alloc.c: setup_per_zone_lowmem_reserve()
```

在这里我们可以看到，我们遍历每个在线节点的每个内存区，累加我们自身上方每个内存区的管理页，并如上文所述对这些页应用指定的比率。

这也触发了对 calculate_totalreserve_pages() 的调用，该函数计算总保留页，结合了每个节点和内存区的低内存保留和高水位线。

### 2.4.2 总保留页

我们在 `struct pglist_data->totalreserve_pages` 中跟踪每个节点内的保留页总数，并在全局值 `totalreserve_pages` 中跟踪所有节点和内存区中这些值的总和。

在此上下文中，页被“保留”意味着什么？简单来说，就是我们认为它们不可用于用户态分配。

这些值在 `calculate_totalreserve_pages()` 中计算，该函数在 `vm.lowmem_reserve_ratio` 可调参数更改时由 `setup_per_zone_lowmem_reserve()` 调用，以及在 `vm.min_free_kbytes` 可调参数更改或内存热添加/热移除时由 `__setup_per_zone_wmarks()` 调用。

```text
We examine calculate_totalreserve_pages() in Listing 2-44.
8603 /*
8604   * calculate_totalreserve_pages - called when sysctl_lowmem_reserve_ratio
8605   *      or min_free_kbytes changes.
8606   */
8607 static void calculate_totalreserve_pages(void)
8608 {
8609          struct pglist_data *pgdat;
8610          unsigned long reserve_pages = 0;
8611          enum zone_type i, j;
8612
8613          for_each_online_pgdat(pgdat) {
8614
8615                  pgdat->totalreserve_pages = 0;
8616
```

<!-- page: 73 -->

```text
8617                  for (i = 0; i < MAX_NR_ZONES; i++) {
8618                          struct zone *zone = pgdat->node_zones + i;
8619                          long max = 0;
8620                          unsigned long managed_pages = zone_managed_pages(zone)
;
8621
8622                          /* Find valid and maximum lowmem_reserve in the zone
*/
8623                          for (j = i; j < MAX_NR_ZONES; j++) {
8624                                  if (zone->lowmem_reserve[j] > max)
8625                                          max = zone->lowmem_reserve[j];
8626                            }
8627
8628                          /* we treat the high watermark as reserved pages. */
8629                          max += high_wmark_pages(zone);
8630
8631                          if (max > managed_pages)
8632                                  max = managed_pages;
8633
8634                          pgdat->totalreserve_pages += max;
8635
8636                          reserve_pages += max;
8637                    }
8638           }
8639          totalreserve_pages = reserve_pages;
8640 }
Listing 2-44: mm/page_alloc.c: calculate_totalreserve_pages()
```

我们获取了尽可能保守的值——这是上述 2.4.1 节中描述的最大低内存保留量与每个内存区的高水位线（high water mark）的组合。

回想一下，在低水位线（low water mark）处会启动间接回收（indirect reclaim）（这是一个后台进程，试图“回收”，即从内存中驱逐页，其优先释放用于缓存文件数据的内存），而在最低水位线（minimum water mark）处，这种回收会以阻塞调用的方式更强制地执行。

高水位线标志着间接回收停止的点。当空闲内存穿过这一水平时，什么也不会发生，它只在执行内存回收时才有意义（有关此功能的详细检查，请参阅内存回收章节）。

然而，它是一个判断内存区健康状况的有用启发式指标——如果其空闲页位于高水位线之上，则在任何情况下都不需要回收。

该算法将高水位线与可能的最大低内存区保护相加——这是为了考虑每个内存区的最坏情况分配，即从该内存区进行的分配，为了从较低的内存区分配而绕过最多的页。

<!-- page: 74 -->

## 2.5 迁移类型

在内核中，物理内存被细分为节点（node）、内存区、阶（order）和迁移类型。节点按内存局部性划分内存（即访问某些内存是否涉及从长“距离”获取），内存区按内存范围划分内存，这对硬件可能至关重要（如果设备无法 DMA 到/从为其目的分配的内存，则它是无用的），或者对于将类似分配分组在一起是有意义的（如 ZONE_MOVABLE 和 ZONE_DEVICE 的情况）。阶决定了分配的物理连续内存的数量。那么迁移类型呢？

顾名思义，迁移类型根据页的移动性对页进行分类。某些内存可以被移动，某些可以被回收，某些则完全不可移动。在此上下文中，“移动”内存意味着什么？当内存被虚拟映射时（下一章将详细介绍），内存的使用者对被引用的实际物理页毫不知情。因此，内核可以移动这些映射（称为迁移，将在专门讨论此主题的章节中详细介绍）。

这三种情况构成了基本的迁移类型，尽管还有用于特定用例的额外类型。它们由 `enum migratetype` 定义：

- MIGRATE_UNMOVABLE – 这些页完全不能被迁移。这通常是内核分配的情况，这些分配基本上通过其物理地址直接索引访问，因此不存在允许页移动的抽象。

- MIGRATE_MOVABLE – 这些页可以不受限制地迁移。这通常是用户态分配的情况。

- MIGRATE_RECLAIMABLE – 令人困惑的是，这专门指 slab 分配的内存，这些内存本身不可移动，但在内存压力下可以通过调用“页收缩器”（page shrinkers）来移除未使用的页从而缩小。这通常是在调用 `kmem_cache_create()` 时通过 SLAB_ACCOUNT 标志指定的。

- MIGRATE_HIGHATOMIC – 一种特殊的迁移类型，用于为高阶原子分配（在不可中断状态下执行的分配）保留内存。

- MIGRATE_CMA – 这些页用于使用连续内存分配器（Contiguous Memory Allocator, CMA）分配内存。该机制在启动早期保留内存，然后将其以 MIGRATE_CMA 类型添加回伙伴分配器。这些页可用于 MIGRATE_MOVABLE 分配或 CMA 特定的分配，但不能用于其他用途。这样，页可以根据需要移动，以按需提供物理连续的内存块。CMA 实现细节超出了本书的范围。

- MIGRATE_ISOLATE – 标记为此迁移类型的页不允许被分配。这用于 CMA 机制早期将内存从其他迁移类型转移到 MIGRATE_CMA，以及内存热插拔。这些细节超出了本书的范围。

<!-- page: 75 -->

以这种方式对内存进行分类的目的是为了促进永无止境且必然是启发式的减少内存碎片化的追求。在伙伴分配器的上下文中（如上一章所述），当页被释放时，我们将较小的页合并为较大的页。如果我们发现已分配的内存位于本可以与它们的伙伴合并的块之间，并且这些页是可移动的，我们就可以迁移它们。

然而，如果我们混合可移动和不可移动的页，我们可能会陷入痛苦的境地，这种碎片化会阻止我们这样做。同样，对于本身不可移动的 slab 分配，我们可以缩小内存以释放连续空间，然后进行合并。再次，如果不可移动的页位于可收缩内存之间，我们这样做就会受到阻碍。

因此，将这些不同的迁移类型分组在一起是合理的。内核通过为页块（page blocks）分配迁移类型来实现这一点。这些是阶为 `pageblock_order` 的物理内存连续块，通常是 9 阶（即 2 MiB 的内存）。这些块是自然对齐的，因此能够合并到页块阶。

这在内核中是如何实际实现的？所有空闲列表（free lists）都按迁移类型细分（稍后详细介绍空闲列表），并且分配将指定需要哪种迁移类型（稍后也会详细介绍），因此可以为所需的迁移类型分配页。

页的迁移类型是通过 get_pageblock_migratetype() 确定的，该函数查找分配给页块（page block）的迁移类型（有关此存储位置和方式的详细信息，请参阅第 2.3.4 节）。这在释放页时用于确定应将其放入哪个空闲列表。对于每 CPU 页（Per-CPU Page，PCP）列表，情况有所不同，因为 PCP 列表单独存储迁移类型以实现快速访问，但 PCP 页最初也是从页块中派生其迁移类型的。有关此内容的更多详细信息，请参阅第 2.7.3 节。

在早期启动期间，memmap_init_zone_range() 将所有可用的页块标记为 MIGRATE_MOVABLE，该函数调用 memmap_init_range()，最终调用 set_pageblock_migratetype() 来实际设置此值。

当尝试分配内存但没有所需迁移类型的页时，会发生迁移类型窃取（migrate type stealing）。这是从另一种迁移类型中获取空闲页，并将其放入所需迁移类型的空闲列表中，以便满足请求。这在 __rmqueue_fallback() 中实现。第 2.8.6 节对此进行了相当详细的介绍。

__rmqueue_fallback() 会尝试回退到另一种迁移类型，该回退顺序由 find_suitable_fallback() 确定的可合并迁移类型的优先级列表指定（只有不可移动、可移动和可回收的迁移类型是可合并的——由 migratetype_is_mergeable() 指定）。

至关重要的是，除了一个非常具体的情况外，这种努力会尝试窃取尽可能大的阶（order）页。这有助于通过减少这些努力导致页块混合不同迁移类型的程度，从而减少碎片化。

能够从其他迁移类型中“窃取”页的事实意味着页块可能包含混合的迁移类型。这是不

<!-- page: 76 -->

受欢迎的，但在内存压力下有时是必要的。因此，get_pageblock_migratetype() 仅仅是启发式的，页块的迁移类型被设置为该页块中占比最大的迁移类型。请注意，如果发生迁移类型碎片化，水位线会受到提升，以预留更多页来抵消增加的碎片化。

重要的是，这种窃取机制试图从其他迁移类型中窃取尽可能大的阶页，这意味着通常可以窃取页块阶或更高阶的页，然后简单地将其重新分配给所需的迁移类型。这意味着在伙伴分配器的早期分配过程中，页块可以从默认的 MIGRATE_MOVABLE 转移到其他所需的迁移类型，而不会产生碎片化（一旦转移了一个高阶页，就可以根据需要将其拆分为更小的页）。

同样重要的是要注意，如果目标迁移类型是 MIGRATE_RECLAIMABLE 或 MIGRATE_UNMOVABLE，can_steal_fallback() 将简单地允许页块从一种类型转移到另一种类型。由于这两种类型都不能迁移（MIGRATE_RECLAIMABLE 页只能在彼此之间缩小），因此窃取实际上可迁移的页（这些页本可以在稍后合并在一起）被认为比一次简单地获取整个块更严重。

没有比这更好的例子来说明迁移类型是如何作为一种启发式机制来减少碎片化的，而碎片化本身按其性质也是一项启发式任务。

## 2.6 GFP 标志

在分配内存时，使用 GFP（“Get Free Pages”）标志来指定内存应如何分配。所有内核分配都必须指定这些标志，它们定义在 include/linux/gfp.h 头文件中。

这些标志由一系列以 __GFP 为前缀的修饰符（例如 __GFP_DMA）和以 GFP_ 为前缀的有用组合（例如 GFP_KERNEL）组成。这些标志可以根据需要进行按位或组合。内核将修饰符分为不同的类别，我们将逐一检查。

### 2.6.1 物理地址内存区修饰符

这些指定分配应从哪个内存区产生：

- __GFP_DMA – 指示分配应从 ZONE_DMA 产生。

- __GFP_HIGHMEM – 指示分配应从 ZONE_HIGHMEM 产生。对于 64 位系统不相关。

- __GFP_DMA32 – 指示分配应从 ZONE_DMA32 产生。

GFP_ZONEMASK 值提供了所有这些值的掩码，此外还有 __GFP_MOVABLE，它指示如果已配置且可用，页可以放置在 ZONE_MOVABLE 中。

<!-- page: 77 -->

注 ZONE_MOVABLE 是一个内存区，如果指定了 kernelcore 和/或 movablecore 命令行参数，该内存区就存在，它提供了一个物理连续的内存范围，其中可以放置可移动页。

### 2.6.2 页移动性和放置提示

这些标志指示页可以有多大的移动性（例如内核可以在多大程度上移动它们）：

- __GFP_MOVABLE – 指示页应具有 MIGRATE_MOVABLE 迁移类型（由 gfp_migratetype() 确定），并且其页可以由内核根据需要移动（移动底层内存页的过程称为迁移）。此外，它指示如果 ZONE_MOVABLE 跨越足够的页，内存可以从该内存区分配。此标志横跨移动性和内存区修饰符两个类别。

- __GFP_RECLAIMABLE – 指示页应具有 MIGRATE_RECLAIMABLE 迁移类型（同样，由 gfp_migratetype() 确定）。对于 slab 分配，它指的是设置了 SLAB_RECLAIM_ACCOUNT 标志的内存，这些内存在内存回收时可以通过“收缩器”（shrinkers）释放未使用的页（不要与 __GFP_RECLAIM 混淆）。更多相关内容见 slab 章节。

- __GFP_WRITE – 一个提示，指示文件支持的内存将被写入。这是一个放置提示，因为它在 prepare_alloc_pages() 中设置分配上下文中的 spread_dirty_pages 标志（稍后介绍分配上下文）。这将用于在节点之间分布潜在的脏页，以便没有节点超过其脏页限制（脏页是具有需要刷回磁盘的更改的页）。这仅在分配器的快速路径上被尊重，如果没有节点具有足够低的脏页计数，则此标志将被忽略。

- __GFP_HARDWALL – 一个提示，指示应尊重进程的 cgroup cpuset.mems 设置，即分配应仅发生在指定的节点上（cpusets 是 cgroups 的一个功能，允许用户将进程限制在特定的 CPU 和内存节点上）。请参阅 cgroup v2 管理指南中的 cpuset 设置。这在 prepare_alloc_pages() 中设置。请注意，cgroups 不在本书范围内。

- __GFP_THISNODE – 严格要求页必须从请求的节点分配。这在 gfp_zonelist() 中用于将可用内存区限制为仅指定节点上的内存区。

- __GFP_ACCOUNT – 指示如果启用了 cgroups kmemcg 控制器，则此页应向其“计费”，如果控制器不允许分配，则不会发生分配。在 __alloc_pages() 中直接引用。

<!-- page: 78 -->

### 2.6.3 水位线修饰符

这些标志决定了在分配时如何执行水位线限制，以及相关的如何利用内存区紧急储备：

- __GFP_ATOMIC – 这表明调用者由于处于原子上下文（例如中断处理程序）而无法睡眠（因此无法进行直接回收）。针对此场景，分配过程会进行多项调整。

- __GFP_HIGH – 这表明该分配具有高优先级，并且必须执行以使系统能够向前推进。这将降低水位线，从而为分配器提供更多可用的保留内存，因为 __GFP_HIGH 隐含了分配器标志 ALLOC_HIGH。

- __GFP_MEMALLOC – 这是一个极端标志，因为它使内存区内的所有内存均可用于分配，而不管水位线如何。它旨在用于调用者知道内存即将在此分配后立即变得可用的情况。通常，此标志应仅由内存管理子系统内部使用，否则有耗尽所有内存的风险。

- __GFP_NOMEMALLOC – 明确禁止访问紧急内存储备。如果同时设置了这两个标志，则覆盖 __GFP_MEMALLOC。

### 2.6.4 回收修饰符

这些标志指示在分配时可以执行哪些内存回收操作：

N O T E 内存回收是通过丢弃文件后备页并交换到磁盘来回收物理内存的过程，将在第 11 章中更详细地讨论。

- __GFP_IO – 指示可以执行 I/O。这用于 may_enter_fs() 中的回收逻辑 – 如果内存位于交换缓冲区中（参见后续章节）且未设置 __GFP_FS。它也在压缩逻辑中使用（同样，参见相关章节），以确定在此过程中是否可以执行 I/O，如在 try_to_compact_pages() 中检查的那样。清除此标志用于完全不允许任何 I/O 的情况。通常通过辅助标志 GFP_NOIO 使用。

- __GFP_FS – 指示应执行低级文件系统调用（是否执行 I/O 由 __GFP_IO 决定）。当获取文件系统锁且导致文件系统操作的分配可能导致死锁时，通常会清除此标志。这在回收中通过 may_enter_fs() 检查使用 – 如果设置了 __GFP_FS，则无条件地将其设为 true。通常通过辅助标志 GFP_NOFS 调用。

- __GFP_DIRECT_RECLAIM – 指示可以执行直接回收 – 这是在严重的内存压力下，分配器在分配时立即尝试回收内存的地方。如果分配失败是可以接受的（例如存在回退选项），则应清除此标志。直接

<!-- page: 79 -->

回收可能会睡眠。如果清除此标志，则不会调用 OOM 杀手（在 __alloc_pages_slowpath() 中检查，有关此内容的更多信息，请参见回收章节）。

- __GFP_KSWAPD_RECLAIM – 指示当内存区达到低水位线级别时，可以由 kswapd 内核线程执行间接回收。有关更多详细信息，请参见回收章节。

- __GFP_RECLAIM – 一个辅助标志，可用于确定是否设置了任何回收，或者完全启用/禁用回收。等于 __GFP_DIRECT_RECLAIM | __GFP_KSWAPD_RECLAIM。

- __GFP_RETRY_MAYFAIL – 如果页具有昂贵的阶数（即阶数大于 PAGE_ALLOC_COSTLY_ORDER），则我们通常不会重试直接回收尝试。这会覆盖此行为。此外，如果设置了此标志，则不会调用 OOM 杀手（在 __alloc_pages_may_oom() 中检查）。

- __GFP_NORETRY – 仅尝试一次直接回收然后放弃，即使另一次尝试本可以取得进展。如果可用内存不足以满足请求，这也不会调用 OOM 杀手。

- __GFP_NOFAIL – 一个需要极其谨慎使用的激进标志，它执行与 __GFP_NORETRY 完全相反的操作，直接回收会无限循环，直到成功获取页为止。合理性得以保持，因为如果您尝试对阶数为 2 或更高的页执行此操作，将生成内核警告。

### 2.6.5 操作修饰符

操作修饰符启用或禁用分配器采取的具体操作：

- __GFP_NOWARN – 防止内核输出关于分配失败的警告，最相关的是在 warn_alloc() 中。通常用于执行具有回退选项或失败并非异常事件的分配时。

- __GFP_COMP – 指示如果分配的阶数大于 0，则应通过 prep_compound_page() 将页配置为复合页。

- __GFP_ZERO – 在分配页之后，将内存清零。用于例如 get_zeroed_page()。在 want_init_on_alloc() 中检查，并在 post_alloc_hook() 中执行，后者调用 kernel_init_pages() 来完成繁重的工作。如果设置了 __GFP_SKIP_ZERO，则忽略此操作。

- __GFP_ZEROTAGS – 将内存标签清零（一种 arm64 特定的内存安全特性），最终在 tag_clear_highpage() 中实现，后者由 post_alloc_hook() 调用。仅当设置了 __GFP_ZERO 且未设置 __GFP_SKIP_ZERO 时适用。

- __GFP_SKIP_ZERO – 如果设置，即使设置了相应的 GFP 标志，也阻止页/标签清零。仅当设置了 CONFIG_KASAN_HW_TAGS 时可用且相关。

<!-- page: 80 -->

- __GFP_SKIP_KASAN_UNPOISON – 导致 KASAN 在页分配时跳过解除投毒。KASAN 超出了本书的范围。仅当设置了 CONFIG_KASAN_HW_TAGS 时可用且相关。

- __GFP_SKIP_KASAN_POISON – 导致 KASAN 在页释放时跳过投毒。KASAN 超出了本书的范围。仅当设置了 CONFIG_KASAN_HW_TAGS 时可用且相关。

- __GFP_NOLOCKDEP – 如果启用了锁依赖跟踪（通过 CONFIG_LOCKDEP），这似乎禁用了直接回收，以避免在 __need_reclaim() 中进行锁依赖检查。

### 2.6.6 预定义的 GFP 标志组合

与其单独指定各个标志，不如使用合理的预定义组合，这样方便得多。逐一检查这些组合：

- GFP_KERNEL – __GFP_RECLAIM, __GFP_IO, __GFP_FS – 标准内核分配，允许直接回收和间接回收，也允许磁盘I/O. 可能会睡眠。

- GFP_HIGHUSER_MOVABLE – GFP_HIGHUSER, __GFP_MOVABLE, __GFP_SKIP_KASAN_POISON – 典型的用户态分配，从do_anonymous_page()分配，该函数调用alloc_zeroed_user_highpage_movable()，不过更常见的是使用架构特定的函数，例如 x86-64 有alloc_zeroed_user_highpage_movable()，arm64 也有alloc_zeroed_user_highpage_movable()。这些函数都将此标志与__GFP_ZERO 结合使用以执行清零操作。对高内存的引用对现代64位系统没有意义，因此在此处没有实际意义。

```text
• GFP_HIGHUSER – GFP_USER, __GFP_HIGHMEM – Equivalent to GFP_USER for modern
64-bit systems.
```

- GFP_USER – __GFP_RECLAIM, __GFP_IO, __GFP_FS, __GFP_HARDWALL – 用于通常由内核和用户态共同访问的分配（因为它不将内存标记为可移动）。同时也为其他用户态分配的标志集提供基础。与内核分配相同，但启用了硬墙（hardwall），允许使用 cpuset。

- GFP_ATOMIC – __GFP_ATOMIC, __GFP_HIGH, __GFP_KSWAPD_RECLAIM – 在调用者无法睡眠的条件下进行分配（例如在中断上下文中），但允许间接回收，并且该分配应被标记为高优先级。

```text
• GFP_KERNEL_ACCOUNT – GFP_KERNEL, __GFP_ACCOUNT – Kernel allocation with
kmemcg accounting.
```

- GFP_NOWAIT – __GFP_KSWAPD_RECLAIM – 仅允许间接回收，在直接回收时完全禁用I/O和文件系统访问，用于分配时绝对不容忍任何延迟的情况。

- GFP_NOIO – __GFP_RECLAIM – 与GFP_KERNEL相同，但未设置__GFP_IO 和__GFP_FS 标志，意味着在直接回收时完全不允许I/O。通常不应直接使用此标志，而应由memalloc_noio_save()设置，并由memalloc_noio_restore()清除。

<!-- page: 81 -->

- GFP_NOFS – __GFP_RECLAIM, __GFP_IO – 将执行直接回收，并可能执行 I/O（因此可能会睡眠），但不会使用底层文件系统接口。这通常适用于在文件系统中持有锁的情况，因为使用文件系统接口进行回收可能会导致死锁。与 GFP_NOIO 一样，不应直接使用该标志，而应通过 memalloc_nofs_save() 设置，并通过 memalloc_nofs_restore() 清除。

- GFP_DMA – __GFP_DMA – 完全不进行回收，并从 ZONE_DMA 中分配。用于非常遗留的设备内存分配。对于将所有内存仅放置在 ZONE_DMA 中的架构，此指定的意义较小。

- GFP_DMA32 – __GFP_DMA32 – 完全不进行回收，并从 ZONE_DMA32 中分配。用于设备内存分配，其中设备的地址总线宽度为 32 位。

- GFP_TRANSHUGE_LIGHT – GFP_HIGHUSER_MOVABLE, __GFP_COMP, __GFP_NOMEMALLOC, __GFP_NOWARN，并屏蔽 __GFP_RECLAIM – 用于透明大页分配（THP），有关此内容的更多详细信息，请参阅大页章节。此轻量级版本不尝试回收，并旨在分配失败时快速失败。

```text
• GFP_TRANSHUGE – GFP_TRANSHUGE_LIGHT, __GFP_DIRECT_RECLAIM – Another THP
flag which additionally enables direct reclaim.
```

### 2.6.7 内存分配标志

可以指定进程特定的标志，在设置期间，这些标志会调整分配 GFP 标志。这些标志用于进程无法执行某些操作的情况。GFP 修改由 current_gfp_context() 应用，但 PF_MEMALLOC 除外。进程标志如下：

- PF_MEMALLOC_NOIO – 这会清除 __GFP_IO 和 __GFP_FS 标志，禁用所有直接回收 I/O 或文件系统访问。由 memalloc_noio_save() 设置，并由 memalloc_noio_restore() 恢复。

- PF_MEMALLOC_NOFS – 这会清除 __GFP_FS，禁用所有直接回收文件系统访问。由 memalloc_nofs_save() 设置，并由 memalloc_nofs_restore() 恢复。

```text
• PF_MEMALLOC_PIN – This clears __GFP_MOVABLE ensuring that the migrate type
will not be MIGRATE_MOVABLE. Set by memalloc_pin_save() and restored by
memalloc_pin_restore().
• PF_MEMALLOC – This prevents reclaim from occurring (as checked in
__need_reclaim()) and ignores watermarks (setting the allocation
flag ALLOC_NO_WATERMARKS in __gfp_pfmemalloc_flags()). This is set by
memalloc_noreclaim_save() and restored by memalloc_noreclaim_restore().
```

<!-- page: 82 -->

## 2.7 伙伴分配器

### 2.7.1 算法

内核中支撑物理内存分配的关键算法是伙伴分配器。这是一种概念上非常简单的算法，用于以 2 的幂大小的块来分配内存，并且能够在内存块被释放时非常迅速地将其合并，正如前一章关于分配器的内容所述。

简要回顾一下——其思路是首先将可用内存划分为尽可能大的 2 的幂次方大小的块，直至达到最大限制（MAX_ORDER - 1）。Linux 内核的伙伴分配器负责分配基础页大小的内存（slab 分配器允许分配更小的尺寸，有关此方面的详细信息，请参阅下一章关于 slab 分配器的内容）。每个 2 的幂次方块大小被称为该块的阶（order），其等于 2order 个基础页。

每个 NUMA 节点、内存区、阶次和迁移类型都维护一个独立的空闲链表。分配内存时，分配器会尝试从所请求的阶次进行分配。如果该阶次没有可用的块，它会检查阶次大于所请求阶次的每个空闲链表，直到找到可用的块为止。如果这仍然失败，则会尝试不同的迁移类型（有关此操作的更多详细信息，请参阅第 2.8.6 节）。

此时，该块被拆分为两部分，以便向空闲列表中添加 2 个阶次为 - 1 的页。每个被拆分的块都被称为另一个块的伙伴。此过程会重复执行，直到有满足所需阶次的页可用为止。

伙伴分配器真正的“诀窍”在于，给定一个块的 PFN，能够迅速确定其伙伴块的 PFN。为此，我们确保每个内存块都按其块大小进行对齐。这样一来，确定一个较大的块被拆分后所得到的两个块的地址就变得非常简单。例如，如果 order-3 PFN 处的块 0b01011000 被拆分为两个 order-2 块，这将导致伙伴 0b01011000 和 0b01011100.

这使得在常数时间内确定一个块的“伙伴”变得非常容易——只需翻转位于 order 位置的比特位，例如在上面的示例中，翻转比特位 2。这将把 0b01011000 映射到伙伴 0b01011100，并将 0b01011100 映射到伙伴 0b01011000，符合预期。使用伙伴分配器的另一个优点在于，我们可以通过对合并后的块及其伙伴执行按位与操作，来获取合并后块的 PFN——这会清除 order 比特位，从而保留两个地址中较低的那个，该地址现在以 order + 1 的粒度涵盖了两者，例如 0b01011100 和 0b01011000 的合并 PFN 为 0b01011000。要在程序中实现这一点，我们需要使用异或二进制运算来完成比特位翻转，这在 __find_buddy_pfn() 中完成，如清单 2-45 所示。

```text
307  static inline unsigned long
308  __find_buddy_pfn(unsigned long page_pfn, unsigned int order)
309  {
310          return page_pfn ^ (1 << order);
311  }
```

<!-- page: 83 -->

```text
Listing 2-45: mm/internal.h: __find_buddy_pfn()
```

在释放页时，我们也会尝试将它们合并。这正是伙伴分配器算法的精妙之处——由于每个块要么处于最大阶数，要么已被一分为二，我们只需尝试与自己的伙伴块合并，然后尝试将该块与其伙伴块合并，依此类推，直到获得尽可能大的块为止，从而执行与分配时拆分操作相反的过程。

由于查找伙伴（buddy）极其简单，因此可以非常快速地完成，整个操作的时间复杂度为 O(MAX_ORDER)。

### 获取伙伴页的实际过程需要稍多一些工作，如清单 2-46 所示。

```text
327  static inline struct page *find_buddy_page_pfn(struct page *page,
328                          unsigned long pfn, unsigned int order, unsigned long *
buddy_pfn)
329  {
330          unsigned long __buddy_pfn = __find_buddy_pfn(pfn, order);
331          struct page *buddy;
332
333          buddy = page + (__buddy_pfn - pfn);
334          if (buddy_pfn)
335                  *buddy_pfn = __buddy_pfn;
336
337          if (page_is_buddy(page, buddy, order))
338                  return buddy;
339          return NULL;
340  }
Listing 2-46: mm/internal.h: find_buddy_page_pfn()
```

该函数同时获取伙伴的 PFN 及其 struct page。请注意，`__buddy_pfn - pfn` 可能会发生下溢（所有值均为无符号数），但这是有意为之的——伙伴的 PFN 可能大于或小于该页的 PFN。这里的关键在于调用 `page_is_buddy()`，它检查伙伴页是否实际存在且可用，如清单 2-47 所示。

```text
256  /*
257   * This function checks whether a page is free && is the buddy
258   * we can coalesce a page and its buddy if
259   * (a) the buddy is not in a hole (check before calling!) &&
260   * (b) the buddy is in the buddy system &&
261   * (c) a page and its buddy have the same order &&
262   * (d) a page and its buddy are in the same zone.
263   *
264   * For recording whether a page is in the buddy system, we set PageBuddy.
265   * Setting, clearing, and testing PageBuddy is serialized by zone->lock.
266   *
```

<!-- page: 84 -->

```text
267   * For recording page's order, we use page_private(page).
268   */
269  static inline bool page_is_buddy(struct page *page, struct page *buddy,
270                                   unsigned int order)
271  {
272          if (!page_is_guard(buddy) && !PageBuddy(buddy))
273                  return false;
274
275          if (buddy_order(buddy) != order)
276                  return false;
277
278           /*
279           * zone check is done late to avoid uselessly calculating
280           * zone/node ids for pages that could never merge.
281            */
282          if (page_zone_id(page) != page_zone_id(buddy))
283                  return false;
284
285          VM_BUG_ON_PAGE(page_count(buddy) != 0, buddy);
286
287          return true;
288  }
Listing 2-47: mm/internal.h: page_is_buddy()
```

检查其逻辑：

1. 保护页（Guard pages）不在本章讨论范围内（而且只有在设置了 CONFIG_DEBUG_PAGEALLOC 时才相关），因此忽略这些情况，我们首先通过 `PageBuddy()` 检查该页是否由伙伴页分配器管理。这应该能处理所有伙伴页不可用的情况。

2. 接下来，我们通过 `buddy_order()` 检查候选伙伴页是否确实与我们正在寻找其伙伴的页具有相同的阶（order）。伙伴页将其阶存储在 struct page 的私有字段中，此函数用于检索该值。

3. 最后，我们确保这两个伙伴页不跨越内存区边界。

请参阅前一章关于分配器的内容，以详细了解伙伴分配器算法。

### 2.7.2 空闲链表

空闲链表按节点（node）、内存区、阶（order）和迁移类型进行细分。

节点元数据存储在 pg_data_t 对象中，其中包含每个内存区的数据，位于 `struct zone pg_data_t->node_zones[MAX_NR_ZONES]` 字段中。

每个 struct zone 包含一个空闲链表数组，用于每种页阶大小，位于 `struct free_area struct zone->free_area[MAX_ORDER]` 字段中，并由自旋锁 `spinlock_t lock` 字段保护。

<!-- page: 85 -->

需要注意的是，一个内存区（本质上是一个物理地址范围）可能会被细分为多个 struct zone 对象，因为每个节点在该内存区中的部分都将拥有自己的对象。

检查 struct free_area 类型，如清单 2-48 所示。

```text
105  struct free_area {
106          struct list_head        free_list[MIGRATE_TYPES];
107          unsigned long           nr_free;
108  };
Listing 2-48: include/linux/mmzone.h: struct free_area
```

这简单地包含了每种迁移类型的空闲链表头以及空闲块的计数。空闲链表由 struct page 对象组成，这些对象使用 `struct page->lru` 字段来存储链表节点。

页通过 `add_to_free_list()` 和 `add_to_free_list_tail()` 添加到空闲链表中，通过 `move_to_free_list()` 移动到不同的空闲链表中，并通过 `del_page_from_free_list()` 从空闲链表中删除。

### 2.7.3 每 CPU 空闲页（PCPs）/页集（Pagesets）

除了核心空闲链表外，还有一个额外的每 CPU 空闲链表“缓存”，用于较低阶的页，以便在不获取锁的情况下进行高效分配。这些链表存储在 `struct zone->per_cpu_pageset` 字段中的 struct per_cpu_pages 对象中。每 CPU 页（Per-CPU Pages）缩写为 PCPs，每个 CPU 的 PCPs 集合被称为其页集（pageset）。

每次物理分配首先尝试从页集页中分配，每次释放尝试释放到页集页中。这些页本质上处于悬而未决的状态（它们实际上并未被释放），并作为分配与真实空闲链表之间的缓存，起到优化的作用。

**注** 你可以通过 /proc/zoneinfo 获取每个内存区的 pagestat 统计信息。

我们在清单 2-49 中检查 struct per_cpu_pages 类型。

```text
383  /* Fields and list protected by pagesets local_lock in page_alloc.c */
384  struct per_cpu_pages {
385          spinlock_t lock;        /* Protects lists field */
386          int count;              /* number of pages in the list */
387          int high;               /* high watermark, emptying needed */
388          int batch;              /* chunk size for buddy add/remove */
389          short free_factor;      /* batch scaling factor during free */
390  #ifdef CONFIG_NUMA
391          short expire;           /* When 0, remote pagesets are drained */
392  #endif
393
394          /* Lists of pages, one per migrate type stored on the pcp-lists */
395          struct list_head lists[NR_PCP_LISTS];
396  } ____cacheline_aligned_in_smp;
```

<!-- page: 86 -->

```text
Listing 2-49: include/linux/mmzone.h: struct per_cpu_pages
```

这存储在 struct zone 类型中，为系统中的每个 CPU 都有一个条目。每 CPU 数据本质上是一个数据数组（对齐到缓存行大小以避免伪共享），并按 CPU 索引。它们通常由 `alloc_percpu()` 分配，并通过 `per_cpu_ptr()` 引用，或者为了方便起见，使用 `this_cpu_ptr()`。我们在清单 2-50 中检查 struct zone 的每 CPU 页集字段。

```text
515  struct zone {
...
539          struct per_cpu_pages    __percpu *per_cpu_pageset;
...
683  } ____cacheline_internodealigned_in_smp;
Listing 2-50: include/linux/mmzone.h: struct zone per_cpu_pageset field
```

条目在早期启动期间由 `build_all_zonelists_init()` 初始化，该函数最初使用 boot_pageset，直到内存管理器初始化完成。

内存管理器初始化后，使用 `setup_zone_pageset()` 通过 `alloc_percpu()` 分配页集，覆盖初始启动值，并通过 `per_cpu_pages_init()` 和 `zone_set_pageset_high_and_batch()` 进行初始化。

如果页的阶在释放时成本不是太高（参见下一节关于释放的内容，我们将更详细地讨论），则页集会被填充，最高包括阶为 PAGE_ALLOC_COSTLY_ORDER 的页，目前设置为 3，这意味着阶为 0、阶为 1、阶为 2 和阶为 3 的页可以成为页集的一部分。`pcp_allowed_order()` 用于确定某个页的阶是否允许在 PCP 中。

NR_PCP_LISTS 指定了每个 pageset 中列表的数量，该数量等于在 PCP 上允许的迁移类型的数量， MIGRATE_PCPTYPES，乘以 PAGE_ALLOC_COSTLY_ORDER + 1 （即支持的阶数数量），加上 NR_PCP_THP 被设置为 1 如果 CONFIG_TRANSPARENT_HUGEPAGE 被设置。这为所有支持的迁移类型和页阶提供了空闲列表（此外还有一个用于透明大页的“阶”，有关此内容的更多信息将在大页一章中介绍）。逐一检查每个字段：

- lock – 用于保护 lists 字段的锁，通常通过 pcp_spin_lock_irqsave() 或 pcp_spin_trylock_irqsave() 获取，并由 pcp_spin_unlock_irqrestore() 释放。请注意，我们禁用了中断，因为 free_pcppages_bulk() 要求这样做（有关更多说明，请参阅 drain_zone_pages() 中的注释）。

- count – 这是页集中基础页数量的简单计数（当从页集中释放一页时，to/allocated，count 字段会incremented/decremented 2order）。

- high – 指示允许位于此 pageset 中的页的高水位线。如果超过该值，页将被排空回普通空闲列表。此值不会直接读取，而是通过 nr_pcp_high() 读取，该函数根据内存区的情况返回高值或较低的值

<!-- page: 87 -->

正在经历 reclaim/too 许多高阶页存在于页集中。由 pageset_update() 更新。此值通过 zone_highsize() 设置为默认值——即内存区的“低水位线”，这是开始内存回收之前允许在内存区中存在的空闲页数量，除以 CPU 数量——或者通过 vm.percpu_pagelist_high_fraction 可调参数设置。

- batch – 确定当特定迁移 type/order 为空时，向列表分配的最小基础页数量，以及当超过高水位线时，释放回空闲列表的基础页数量。实际分配的页数由 __rmqueue_pcplist() 决定，释放回的页数由 nr_pcp_free() 决定。此字段由 zone_batchsize() 设置为 1 MiB/0.1% 的内存区管理页数量中的较小值。

- free_factor – 一个值，在从页集分配时除以 2，在将页释放到页集时乘以 2。在将页集的页释放回空闲列表时，batch 乘以 2free_factor。如果此值大于零，则当释放 order-1 或更高阶的页到页集时，我们总是将页释放回空闲列表，以减少高阶碎片。有关此内容的更多详细信息，请参阅以下部分。这是一种指数退避形式。

- expire – 此字段由 refresh_cpu_vm_stats() 用于在延迟后清空远程内存区（即执行刷新的核心所在的节点）的一批页集。

- lists – 包含每个支持的迁移类型和阶数的 PCP 空闲列表。这些列表是由 struct page 对象通过其 lru 字段连接而成的。

## 2.8 分配器实现

### 2.8.1 可视化分配器

最终调用物理页分配器的函数如下。分配器背后的关键函数是 __alloc_pages()，而 __alloc_pages_bulk() 是同一逻辑的一个版本，旨在高效地批量分配多个页，如图 ?? 所示。

<!-- page: 88 -->

```text
get_zeroed_page()                  alloc_pages_exact()
folio_alloc()                   alloc_page()                __get_free_pages()                   kmalloc_order()
alloc_slab_page()                    Node?                      alloc_pages()                   __folio_alloc_node()
```

否 是

```text
alloc_pages_node()            __alloc_pages_node()              __alloc_pages()                     __folio_alloc()
```

如果失败

```text
__alloc_pages_bulk()              alloc_pages_bulk_array()
alloc_pages_bulk_array_mempolicy()                    alloc_pages_bulk_array_node()
```

图 2-13：内核中的物理页分配

### 注意：

### - 表示导出的函数。

### - 表示所有其他函数最终都会到达的关键函数。

由此可见，所有非批量物理内存分配最终都由 __alloc_pages() 执行。因此，要理解内核中的物理分配，分析该函数是关键，如清单 2-51 所示。

```text
5513 struct page *__alloc_pages(gfp_t gfp, unsigned int order, int preferred_nid,
5514                                                          nodemask_t *nodemask)
Listing 2-51: mm/page_alloc.c: __alloc_pages() prototype
```

gfp 字段指定 GFP 标志，其中包括任何内存区指定；order 指定所需的页阶（如果大于 0，则函数返回一个复合页）；preferred_nid 指定分配的首选节点；nodemask 指定可以在哪些节点上分配内存。nodemask_t 类型是一个大小为 MAX_NUMNODES 的位图。

然后，它使用这些参数通过 prepare_alloc_pages() 和 current_gfp_context() 生成在整个分配过程中使用的一组基础参数。这会产生以下初始值：

```text
• order = order
• alloc_gfp = gfp
– & ~__GFP_FS if PF_MEMALLOC_NOIO/PF_MEMALLOC_NOFS is set.
– & ~__GFP_IO if PF_MEMALLOC_NOIO is set.
– & ~__GFP_MOVABLE if PF_MEMALLOC_PIN is set.
```

![Vector illustrations or tables on PDF page 88](../images/page-0088-vector-snapshot.png)

<!-- page: 89 -->

```text
• alloc_flags = ALLOC_WMARK_LOW
– | ALLOC_KSWAPD if __GFP_KSWAP_RECLAIM is set.
– | ALLOC_NOFRAGMENT if ZONE_NORMAL and ZONE_DMA32 populated.
– | ALLOC_CPUSET if cpusets enabled and interrupt context/nodemask
```

### 集合。

```text
• ac = struct alloc_context {
. zonelist = node_zonelist(preferred_nid, gfp)
. migratetype = gfp_migratetype(gfp)
. highest_zoneidx = gfp_zone(gfp)
. spread_dirty_pages = gfp & __GFP_WRITE
. preferred_zoneref = first_zones_zonelist(zonelist, highest_zoneidx, nodemask)
. nodemask = nodemask [or if cpusets enabled, not in interrupt context and no
nodemask specified = cpuset_current_mems_allowed]
}
```

让我们快速浏览一下 __alloc_pages，并检查图 2-14 中所示的分配物理内存所涉及的整个调用栈。

初始化 GFP 和分配标志

```text
Try to allocate from get_page_from_freelist()
```

是的

成功？返回 struct page 否

```text
Reset gfp, nodemask and spread_dirty_pages
Try to allocate from __alloc_pages_slowpath()
```

图 2-14：__alloc_pages() 的可视化

标志的初始化包括应用全局 GFP 掩码 gfp_allowed_mask（通常仅在启动期间适用），通过 current_gfp_context() 获取任何进程特定的 memalloc 标志设置，调用 prepare_alloc_pages() 以设置一个 struct alloc_context 对象并可能在最后应用 alloc_flags_nofragment() 之前修改分配标志，以避免 ZONE_DMA32 中的碎片化。

### 这些标志及其初始值的最终结果已在上一页中描述。

请注意，我们并未深入探讨 __alloc_pages_slowpath() 在此处，但更应在清单 11-1 在 11 在内存回收时，因为直接回收就发生在这里。

![Vector illustrations or tables on PDF page 89](../images/page-0089-vector-snapshot.png)

<!-- page: 90 -->

获取 ac->zonelist 中的下一个内存区，起始位置为

```text
ac->preferred_zoneref, if none remain return NULL
```

如果启用了 cpusets 且设置了 ALLOC_CPUSET，则不检查与该节点关联的 CPU

允许吗？

```text
is permitted via __cpuset_node_allowed()
```

是

如果启用了脏页分散，检查我们是否在 node_dirty_ok() 的限制之内 在限制之内吗？

是

如果 ALLOC_NOFALLBACK，在线节点数超过 1 且没有节点，并且我们正在查看一个非首选的内存区

在本地节点上吗？ 重置循环 是，检查是否在本地节点

检查该内存区的空闲页是否高于 否

```text
watermark via zone_watermark_fast()
```

水位线正常吗？

```text
and ALLOC_NO_WATERMARKS not set
```

是 失败 成功

```text
node_reclaim()?
```

否 rmqueue() 从该内存区获取页 成功吗？

是

```text
Prepare page via prep_new_page()
and possibly reserve pageblock
via reserve_highatomic_pageblock()
Return struct page
Figure 2-15: Visualisation of get_page_from_freelist()
```

![Vector illustrations or tables on PDF page 90](../images/page-0090-vector-snapshot.png)

<!-- page: 91 -->

检查 order 是否允许使用 PCP 列表

```text
Can use PCP?              Invoke rmqueue_pcplist()
via pcp_allowed_order()
```

否

```text
Invoke rmqueue_buddy()
```

检查内存区是否已提升 是

已提升？唤醒 kswapd 否

返回页

### 图 2-16：rmqueue() 的可视化

```text
Acquire zone->lock
```

尝试从 是

检查是否为更高阶

```text
MIGRATE_HIGHATOMIC via
```

更难？

```text
and ALLOC_HARDER set
__rmqueue_smallest()
```

否 否

从 __rmqueue() 分配 成功？

是

```text
Release zone->lock
Release zone->lock
```

是

更新内存区空闲页 否

成功？返回

```text
NULL
stats, check_new_pages()
```

否

正常？

是

更新内存区 NUMA 统计 返回页

### 图 2-17：rmqueue_buddy() 的可视化

__rmqueue() 是 __rmqueue_smallest() 的简单封装，并增加了如下逻辑：如果失败，则回退到 __rmqueue_fallback()，从另一个迁移类型中窃取，如图 2-18 所示。

![Vector illustrations or tables on PDF page 91](../images/page-0091-vector-snapshot.png)

<!-- page: 92 -->

```text
Get page via __rmqueue_smallest()
```

成功？

否 是

从何处获取页

```text
__rmqueue_fallback()
Return page
```

图 2-18：__rmqueue() 的可视化 rmqueue_pcplist() 是一种从 PCP 列表中获取页的简单机制，因此对其进行可视化并没有太大意义。让我们来看看 __rmqueue_smallest()，因为页实际上是从空闲列表中获取的，如图 2-19 所示。

```text
Set current_order to the requested order
Return NULL
```

否

```text
Check if current_order
```

有效（低于 MAX_ORDER）有效？

是

尝试从空闲列表中移除页 否

```text
current_order
list via get_page_from_free_area()
Got page?
Increment
```

是

通过 expand() 拆分伙伴

返回阶数为 的页

图 2-19：__rmqueue_smallest() 的可视化

### 我们在图 ?? 中可视化了 expand()，其逻辑相当简单。

![Vector illustrations or tables on PDF page 92](../images/page-0092-vector-snapshot.png)

<!-- page: 93 -->

检查是否可以拆分该页（order > 请求值）

将该页的后半部分添加到

```text
free list via add_to_free_list(), decre-
ment page order and set_buddy_order()
```

图 2-20：expand() 的可视化

最后，让我们考察 __rmqueue_fallback()，当没有所需迁移类型的页可用，且需要从其他迁移类型“窃取”一页时，就会调用该函数，如图 2-21 所示。

![Vector illustrations or tables on PDF page 93](../images/page-0093-vector-snapshot.png)

<!-- page: 94 -->

```text
Check if ALLOC_NOFRAGMENT is set
```

设置？

是 否

将 min_order 设置为页块阶数

将 min_order 设置为请求的阶数

```text
Set current_order to MAX_ORDER - 1
Return false
```

（我们按阶数递减的顺序循环） 是

```text
Decrement current_order
Check if current_order < min_order                   Less?
```

否 否

```text
Found?                   find_suitable_fallback()
```

是

检查边界情况：如果我们无法窃取，则请求 MIGRATE_MOVABLE 和该页

边界情况？

阶数高于请求的阶数 否 是

查找最小的可窃取

通过

```text
steal_suitable_fallback()
```

页代替

页

图 2-21：__rmqueue_fallback() 的可视化

这里需要注意的一个关键点是，在通常情况下，会从另一个迁移类型中“窃取”尽可能大的页。我们可以获取一个页块大小或更大的页，或者干脆将整个页块转换过来，从而实现零碎片。

```text
2.8.2  __alloc_pages()
```

### 检查实际函数（剥离了超出范围的 memcg 和跟踪点逻辑），如清单 2-52 所示。

```text
5510 /*
5511   * This is the 'heart' of the zoned buddy allocator.
```

![Vector illustrations or tables on PDF page 94](../images/page-0094-vector-snapshot.png)

<!-- page: 95 -->

```text
5512   */
5513 struct page *__alloc_pages(gfp_t gfp, unsigned int order, int preferred_nid,
5514                                                          nodemask_t *nodemask)
5515 {
5516          struct page *page;
5517          unsigned int alloc_flags = ALLOC_WMARK_LOW;
5518          gfp_t alloc_gfp; /* The gfp_t that was actually used for allocation */
5519          struct alloc_context ac = { };
5520
5521           /*
5522           * There are several places where we assume that the order value is
sane
5523           * so bail out early if the request is out of bound.
5524            */
5525          if (WARN_ON_ONCE_GFP(order >= MAX_ORDER, gfp))
5526                  return NULL;
5527
5528          gfp &= gfp_allowed_mask;
5529           /*
5530           * Apply scoped allocation constraints. This is mainly about GFP_NOFS
5531           * resp. GFP_NOIO which has to be inherited for all allocation
requests
5532           * from a particular context which has been marked by
5533           * memalloc_no{fs,io}_{save,restore}. And PF_MEMALLOC_PIN which
ensures
5534           * movable zones are not used during allocation.
5535            */
5536          gfp = current_gfp_context(gfp);
5537          alloc_gfp = gfp;
5538          if (!prepare_alloc_pages(gfp, order, preferred_nid, nodemask, &ac,
5539                          &alloc_gfp, &alloc_flags))
5540                  return NULL;
5541
5542           /*
5543           * Forbid the first pass from falling back to types that fragment
5544           * memory until all local zones are considered.
5545            */
5546          alloc_flags |= alloc_flags_nofragment(ac.preferred_zoneref->zone, gfp)
;
5547
5548          /* First allocation attempt */
5549          page = get_page_from_freelist(alloc_gfp, order, alloc_flags, &ac);
5550          if (likely(page))
5551                  goto out;
5552
5553          alloc_gfp = gfp;
5554          ac.spread_dirty_pages = false;
```

<!-- page: 96 -->

```text
5555
5556           /*
5557           * Restore the original nodemask if it was potentially replaced with
5558           * &cpuset_current_mems_allowed to optimize the fast-path attempt.
5559            */
5560          ac.nodemask = nodemask;
5561
5562          page = __alloc_pages_slowpath(alloc_gfp, order, &ac);
5563
5564 out:
...
5573          return page;
5574 }
Listing 2-52: mm/page_alloc.c: Simplified __alloc_pages()
```

顶层逻辑如下：

1. 检查以确保指定的 order 在允许的范围内（0 到 MAX_ORDER - 1）。

2. 将 gfp 与 gfp_allowed_mask 进行掩码操作 – 这仅在早期启动和电源状态转换期间相关。

3. 调用 current_gfp_context() 根据当前线程是否设置了 memalloc 标志来调整 GFP 标志。当线程处于不允许某些类型分配的上下文中执行分配时，这些标志会被设置，并存储在线程的 flags 字段中：

- PF_MEMALLOC_NOIO – 这会清除 __GFP_IO 和 __GFP_FS，意味着在分配期间不能发生 I/O 或低级文件系统操作。当在分配期间持有文件系统锁时，这对于避免死锁非常重要。由 memalloc_noio_save() 设置，并由 memalloc_noio_restore() 清除。
- PF_MEMALLOC_NOFS – 类似于 PF_MEMALLOC_NOIO，但约束较弱 – 这会清除 __GFP_FS，意味着在分配期间不能发生低级文件系统操作。由 memalloc_nofs_save() 设置，并由 memalloc_nofs_restore() 清除。
- PF_MEMALLOC_PIN – 通过清除 __GFP_MOVABLE GFP 标志，防止已分配的内存被移动。由 memalloc_pin_save() 设置，并由 memalloc_pin_restore() 清除。目前仅在 __gup_longterm_locked() 中使用。

4. 在将 gfp 标志复制到 alloc_gfp 后，调用 prepare_alloc_pages()，该函数设置 alloc_gfp、alloc_flags 和 struct alloc_context 对象 ac。这三个值参数化了快速路径分配尝试。在某些情况下，此步骤可能会失败。

5. 更新 alloc_flags 以设置 ALLOC_NOFRAGMENT，以便在 alloc_flags_nofragment() 认为必要时避免内存区之间的内存碎片。

<!-- page: 97 -->

```text
6. Attempt fast path allocation via get_page_from_freelist(), parameterised
by alloc_gfp, order, alloc_flags and ac.
```

7. 仅当此尝试失败时 – 将原始 gfp 标志恢复到 alloc_gfp，禁用脏页分散，重置允许节点的掩码，并调用 __alloc_pages_slowpath() 执行慢速路径分配。此逻辑的大部分属于直接内存回收，将在内存回收章节中进行检查。

对于大多数分配，我们可以将其简化为 – 根据输入参数生成 struct alloc_context，尝试快速路径，如果失败，则尝试慢速路径。

### 让我们查看清单 2-53 中所示的 struct alloc_context。

```text
196  /*
197   * Structure for holding the mostly immutable allocation parameters passed
198   * between functions involved in allocations, including the alloc_pages*
199   * family of functions.
200   *
201   * nodemask, migratetype and highest_zoneidx are initialized only once in
202   * __alloc_pages() and then never change.
203   *
204   * zonelist, preferred_zone and highest_zoneidx are set first in
205   * __alloc_pages() for the fast path, and might be later changed
206   * in __alloc_pages_slowpath(). All other functions pass the whole structure
207   * by a const pointer.
208   */
209  struct alloc_context {
210          struct zonelist *zonelist;
211          nodemask_t *nodemask;
212          struct zoneref *preferred_zoneref;
213          int migratetype;
214
215           /*
216           * highest_zoneidx represents highest usable zone index of
217           * the allocation request. Due to the nature of the zone,
218           * memory on lower zone than the highest_zoneidx will be
219           * protected by lowmem_reserve[highest_zoneidx].
220            *
221           * highest_zoneidx is also used by reclaim/compaction to limit
222           * the target zone since higher zone than this index cannot be
223           * usable for this allocation request.
224            */
225          enum zone_type highest_zoneidx;
226          bool spread_dirty_pages;
227  };
Listing 2-53: mm/internal.h: struct alloc_context
```

<!-- page: 98 -->

该数据结构贯穿所有分配路径。逐一检查各字段：

- zonelist – struct zonelist 是一个内存区列表，用于在分配时依次尝试。分配过程中所使用的内存区列表决定了将尝试哪些内存区。存在两种可能的 zonelist：包含所有可用内存区的列表，以及仅包含 preferred_nid 节点上可用内存区的列表。在快速路径分配中，这通过 node_zonelist() 来确定，默认选择 ZONELIST_FALLBACK zonelist（即包含所有节点内存区的列表），或者如果指定了 __GFP_THISNODE 标志，则选择 ZONELIST_NOFALLBACK（即仅包含所选节点内存区的列表）。

- nodemask – 仅透传传递给 __alloc_pages() 的 nodemask 参数。如果启用了 cgroups cpusets 功能，且任务上下文（即非中断上下文）中未提供 nodemask，则将其设置为 cpuset_current_mems_allowed 全局变量。

- highest_zoneidx – 最高内存区类型的索引（例如 ZONE_DMA32）将根据 GFP 标志位确定的 gfp_zone）。这通过第  节中描述的物理地址内存区修饰符来确定 2.6.1. 这是分配所请求的内存区——即分配器本应从其中获取内存的内存区。

- preferred_zoneref – 该字段最后设置，用于确定在遍历每个内存区时首先查看的内存区。它使用 first_zones_zonelist() 在 ac->zonelist 中查找位于 ac->highest_zoneidx 及以下且存在于 ac->nodemask 上的第一个内存区。

- 迁移类型 – 由 gfp_migratetype() 确定的分配迁移类型，该类型由第 2.6.2 节中描述的 GFP 页移动性标志决定。在早期启动阶段，存在一个可能同样影响移动性的全局变量——page_group_by_mobility_disabled——但对于常规分配而言，这不是需要考虑的因素。

```text
• spread_dirty_pages – Set true if __GFP_WRITE is set.
```

我们可以在 prepare_alloc_pages() 中看到这一机制的实际运行（不包括超出范围的 CMA 代码），如清单 2-54 所示。

```text
5297 static inline bool prepare_alloc_pages(gfp_t gfp_mask, unsigned int order,
5298                  int preferred_nid, nodemask_t *nodemask,
5299                  struct alloc_context *ac, gfp_t *alloc_gfp,
5300                  unsigned int *alloc_flags)
5301 {
5302          ac->highest_zoneidx = gfp_zone(gfp_mask);
5303          ac->zonelist = node_zonelist(preferred_nid, gfp_mask);
5304          ac->nodemask = nodemask;
5305          ac->migratetype = gfp_migratetype(gfp_mask);
5306
5307          if (cpusets_enabled()) {
5308                  *alloc_gfp |= __GFP_HARDWALL;
```

<!-- page: 99 -->

```text
5309                    /*
5310                   * When we are in the interrupt context, it is irrelevant
5311                   * to the current task context. It means that any node ok.
5312                     */
5313                  if (in_task() && !ac->nodemask)
5314                          ac->nodemask = &cpuset_current_mems_allowed;
5315                    else
5316                          *alloc_flags |= ALLOC_CPUSET;
5317           }
5318
5319           might_alloc(gfp_mask);
5320
5321          if (should_fail_alloc_page(gfp_mask, order))
5322                  return false;
...
5326          /* Dirty zone balancing only done in the fast path */
5327          ac->spread_dirty_pages = (gfp_mask & __GFP_WRITE);
5328
5329           /*
5330           * The preferred zone is used for statistics but crucially it is
5331           * also used as the starting point for the zonelist iterator. It
5332           * may get reset for allocations that ignore memory policies.
5333            */
5334          ac->preferred_zoneref = first_zones_zonelist(ac->zonelist,
5335                                          ac->highest_zoneidx, ac->nodemask);
5336
5337          return true;
5338 }
Listing 2-54: mm/page_alloc.c:  prepare_alloc_pages()
```

该逻辑主要遵循上文对 struct alloc_context 字段的描述，但存在一些细微差别——如果启用了 cgroup cpusets，则会在 GFP 标志中设置 __GFP_HARDWALL，并在分配标志中设置 ALLOC_CPUSET（关于分配标志的更多信息见后文），前提是不处于任务上下文或未指定 nodemask。

此外，会调用 should_fail_alloc_page() 来确定在 CONFIG_FAIL_PAGE_ALLOC 下缺页异常是否应当失败（最终会调用 __should_fail_alloc_page()）。如果启用了故障注入（通过 CONFIG_FAULT_INJECTION），则会启用此功能，但这超出了本书的范围（更多细节请参阅故障注入文档）。

```text
Before invoking prepare_alloc_pages(), __alloc_pages() defaults alloc_flags
to ALLOC_WMARK_LOW. prepare_alloc_pages() also possibly sets the ALLOC_CPUSET
flag.
```

这些是除 GFP 标志之外的额外标志，用于确定应如何执行分配——我们现在来考察它们（所有这些标志均声明于 mm/internal.h 中）。

### 首先，考虑水位线标志：

<!-- page: 100 -->

- ALLOC_WMARK_MIN – 仅当内存区水位线处于或高于最低水位线（最低水位线）时才进行分配（需考虑预留，并在分配更高阶页时检查至少存在一个页）。

- ALLOC_WMARK_LOW – 同上，针对低水位线（low watermark）。这是默认行为。

- ALLOC_WMARK_HIGH – 同上，针对高水位线（high watermark）。

- ALLOC_NO_WATERMARKS – 在分配时忽略水位线。

这些标志与 enum zone_watermarks 中对应的枚举项保持同步，因此只需应用 ALLOC_WMARK_MASK 即可简单地提取索引。例如，这在 get_page_from_freelist()（快速路径分配逻辑）中被使用。

其余标志设置在更高的位上，并且可以组合使用：

- ALLOC_OOM – 表示该任务正被选为内存不足（Out-Of-Memory, OOM）的受害者，因此应降低水位线以允许分配，因为该进程反正即将终止。

- ALLOC_HARDER – 比平时更努力地尝试分配。降低水位线以允许即使在低内存场景下也能进行分配。

- ALLOC_HIGH – 表示高优先级分配，这会进一步降低水位线。由 __GFP__HIGH 隐含。

- ALLOC_CPUSET – cpuset 特定的分配标志，超出了本书的范围。

- ALLOC_CMA – 表示 CMA 分配，超出了本书的范围。

- ALLOC_NOFRAGMENT – 表示分配不应从其他迁移类型的页块（pageblock）中窃取页。

- ALLOC_KSWAPD – 表示应唤醒 kswapd 进程以执行间接回收（indirect reclaim）。这些是致力于将空闲页回收至内存区的内核线程，将在内存回收章节中进一步介绍。

让我们考察 get_page_from_freelist()（已简化，移除了部分注释和延迟的 struct page 初始化）。我们可以将该函数分为三个部分。首先是初始部分和内存区循环的开始部分，如清单 2-55 所示。

```text
4165 static struct page *
4166 get_page_from_freelist(gfp_t gfp_mask, unsigned int order, int alloc_flags,
4167                                                  const struct alloc_context *ac
)
4168 {
4169          struct zoneref *z;
4170          struct zone *zone;
4171          struct pglist_data *last_pgdat = NULL;
4172          bool last_pgdat_dirty_ok = false;
4173          bool no_fallback;
4174
4175 retry:
```

<!-- page: 101 -->

```text
4176           /*
4177           * Scan zonelist, looking for a zone with enough free.
4178           * See also __cpuset_node_allowed() comment in kernel/cgroup/cpuset.c.
4179            */
4180          no_fallback = alloc_flags & ALLOC_NOFRAGMENT;
4181          z = ac->preferred_zoneref;
4182          for_next_zone_zonelist_nodemask(zone, z, ac->highest_zoneidx,
4183                                          ac->nodemask) {
Listing 2-55: mm/page_alloc.c: Preface of get_page_from_freelist()
```

我们遍历由节点掩码（node mask）指定的每个内存区，以找到一个可以从中获取页的候选内存区。循环代码首先检查边界情况，如清单 2-56 所示。

```text
4184                  struct page *page;
4185                  unsigned long mark;
4186
4187                  if (cpusets_enabled() &&
4188                          (alloc_flags & ALLOC_CPUSET) &&
4189                          !__cpuset_zone_allowed(zone, gfp_mask))
4190                                  continue;
...
4210                  if (ac->spread_dirty_pages) {
4211                          if (last_pgdat != zone->zone_pgdat) {
4212                                  last_pgdat = zone->zone_pgdat;
4213                                  last_pgdat_dirty_ok = node_dirty_ok(zone->
zone_pgdat);
4214                            }
4215
4216                          if (!last_pgdat_dirty_ok)
4217                                  continue;
4218                    }
4219
4220                  if (no_fallback && nr_online_nodes > 1 &&
4221                      zone != ac->preferred_zoneref->zone) {
4222                          int local_nid;
4223
4224                            /*
4225                           * If moving to a remote node, retry but allow
4226                           * fragmenting fallbacks. Locality is more important
4227                           * than fragmentation avoidance.
4228                              */
4229                          local_nid = zone_to_nid(ac->preferred_zoneref->zone);
4230                          if (zone_to_nid(zone) != local_nid) {
4231                                  alloc_flags &= ~ALLOC_NOFRAGMENT;
4232                                  goto retry;
4233                            }
4234                    }
```

<!-- page: 102 -->

```text
Listing 2-56: mm/page_alloc.c: get_page_from_freelist() edge cases
```

### 在这里我们执行几项检查：

### - 如果设置了 ALLOC_CPUSET，且根据 cgroup cpuset 功能该 CPU 不被允许，则我们拒绝该内存区。

- 如果已设置 spread_dirty_pages 分配标志（通过传递 __GFP_WRITE GFP 标志实现），我们会检查每个新节点是否通过 node_dirty_ok() 超出了脏页限制。如果超出了，则不从该节点分配，因为 __GFP_WRITE 暗示这将是一个文件后备分配，因此只会使脏页限制超出得更多。

- 如果设置了 ALLOC_NOFRAGMENT 标志，且我们不在首选节点上，则清除此标志并重试该操作。

最后，我们执行内存区水位线检查和请求页的实际分配这一关键步骤，如清单 2-57 所示。

```text
4237                  if (!zone_watermark_fast(zone, order, mark,
4238                                         ac->highest_zoneidx, alloc_flags,
4239                                         gfp_mask)) {
...
4277                    }
4278
4279 try_this_zone:
4280                  page = rmqueue(ac->preferred_zoneref->zone, zone, order,
4281                                  gfp_mask, alloc_flags, ac->migratetype);
4282                  if (page) {
4283                          prep_new_page(page, order, gfp_mask, alloc_flags);
4284
4285                            /*
4286                           * If this is a high-order atomic allocation then
check
4287                           * if the pageblock should be reserved for the future
4288                              */
4289                          if (unlikely(order && (alloc_flags & ALLOC_HARDER)))
4290                                  reserve_highatomic_pageblock(page, zone, order
);
4291
4292                          return page;
4293                  } else {
...
4301                    }
4302           }
4303
4304           /*
4305           * It's possible on a UMA machine to get through all zones that are
```

<!-- page: 103 -->

```text
4306           * fragmented. If avoiding fragmentation, reset and try again.
4307            */
4308          if (no_fallback) {
4309                  alloc_flags &= ~ALLOC_NOFRAGMENT;
4310                  goto retry;
4311           }
4312
4313          return NULL;
4314 }
Listing 2-57: mm/page_alloc.c: get_page_from_freelist() watermark check and page
retrieval
```

这里的关键步骤是通过 zone_watermark_fast() 进行的快速路径内存区水位线检查（如果此函数失败，我们排除“慢速”水位线检查的情况，因为这将在内存回收章节中介绍），以及通过 rmqueue() 实际获取页，其中页通过 prep_new_page() 进行准备。我们将依次检查这些步骤。

### 为了检查内存区水位线是否已被超过，我们使用如清单 2-58 所示的 zone_watermark_fast()。

```text
4039 static inline bool zone_watermark_fast(struct zone *z, unsigned int order,
4040                                  unsigned long mark, int highest_zoneidx,
4041                                  unsigned int alloc_flags, gfp_t gfp_mask)
4042 {
4043          long free_pages;
4044
4045          free_pages = zone_page_state(z, NR_FREE_PAGES);
4046
4047           /*
4048           * Fast check for order-0 only. If this fails then the reserves
4049           * need to be calculated.
4050            */
4051          if (!order) {
4052                  long usable_free;
4053                  long reserved;
4054
4055                  usable_free = free_pages;
4056                  reserved = __zone_watermark_unusable_free(z, 0, alloc_flags);
4057
4058                  /* reserved may over estimate high-atomic reserves. */
4059                  usable_free -= min(usable_free, reserved);
4060                  if (usable_free > mark + z->lowmem_reserve[highest_zoneidx])
4061                          return true;
4062           }
4063
4064          if (__zone_watermark_ok(z, order, mark, highest_zoneidx, alloc_flags,
4065                                              free_pages))
4066                  return true;
```

<!-- page: 104 -->

```text
4067           /*
4068           * Ignore watermark boosting for GFP_ATOMIC order-0 allocations
4069           * when checking the min watermark. The min watermark is the
4070           * point where boosting is ignored so that kswapd is woken up
4071           * when below the low watermark.
4072            */
4073          if (unlikely(!order && (gfp_mask & __GFP_ATOMIC) && z->watermark_boost
4074                  && ((alloc_flags & ALLOC_WMARK_MASK) == WMARK_MIN))) {
4075                  mark = z->_watermark[WMARK_MIN];
4076                  return __zone_watermark_ok(z, order, mark, highest_zoneidx,
4077                                          alloc_flags, free_pages);
4078           }
4079
4080          return false;
4081 }
Listing 2-58: mm/page_alloc.c: zone_watermark_fast()
```

`__zone_watermark_unusable_free()` 函数返回在内存区内被指定为“不可用”的基础页（base pages）数量——这默认为页序（page order）减 1（如果是 0 序则为 0）。这确保了除了 0 序之外，在任何时候内存区中始终至少保留一个指定顺序的页。如果未设置 `ALLOC_HARDER` 或 `ALLOC_OOM`，该值还包括为高原子页块（high atomic page blocks）保留的页。

在快速路径（0 序页）中，这是确定内存区水位线检查是否通过所需的全部内容（同时也考虑了上文 2.4 节中讨论的低内存保留，lowmem reserves）。

对于更高顺序的分配器或此快速检查失败的情况，我们调用慢速路径函数 `__zone_watermark_ok()`（剥离了范围之外的 CMA 代码），如清单 2-59 所示。

```text
3968 bool __zone_watermark_ok(struct zone *z, unsigned int order, unsigned long
mark,
3969                           int highest_zoneidx, unsigned int alloc_flags,
3970                           long free_pages)
3971 {
3972          long min = mark;
3973          int o;
3974          const bool alloc_harder = (alloc_flags & (ALLOC_HARDER|ALLOC_OOM));
3975
3976          /* free_pages may go negative - that's OK */
3977          free_pages -= __zone_watermark_unusable_free(z, order, alloc_flags);
3978
3979          if (alloc_flags & ALLOC_HIGH)
3980                  min -= min / 2;
3981
3982          if (unlikely(alloc_harder)) {
3983                    /*
3984                   * OOM victims can try even harder than normal ALLOC_HARDER
```

<!-- page: 105 -->

```text
3985                   * users on the grounds that it's definitely going to be in
3986                   * the exit path shortly and free memory. Any allocation it
3987                   * makes during the free path will be small and short-lived.
3988                     */
3989                  if (alloc_flags & ALLOC_OOM)
3990                          min -= min / 2;
3991                    else
3992                          min -= min / 4;
3993           }
3994
3995           /*
3996           * Check watermarks for an order-0 allocation request. If these
3997           * are not met, then a high-order request also cannot go ahead
3998           * even if a suitable page happened to be free.
3999            */
4000          if (free_pages <= min + z->lowmem_reserve[highest_zoneidx])
4001                  return false;
4002
4003          /* If this is an order-0 request then the watermark is fine */
4004          if (!order)
4005                  return true;
4006
4007          /* For a high-order request, check at least one suitable page is free
*/
4008          for (o = order; o < MAX_ORDER; o++) {
4009                  struct free_area *area = &z->free_area[o];
4010                  int mt;
4011
4012                  if (!area->nr_free)
4013                          continue;
4014
4015                  for (mt = 0; mt < MIGRATE_PCPTYPES; mt++) {
4016                          if (!free_area_empty(area, mt))
4017                                  return true;
4018                    }
...
4026                  if (alloc_harder && !free_area_empty(area, MIGRATE_HIGHATOMIC)
)
4027                          return true;
4028           }
4029          return false;
4030 }
Listing 2-59: mm/page_alloc.c: __zone_watermark_ok()
```

### 与之前一样，__zone_watermark_unusable_free() 用于考虑保留页。

<!-- page: 106 -->

在此之后，我们检查那些减少所需最小空闲页数的分配标志的影响（ALLOC_OOM 优先于 ALLOC_HARDER，因此如果两者都设置，则只有 ALLOC_OOM 生效）：

表 2-7: 分配标志对水位线的影响

- ALLOC_HIGH ALLOC_OOM ALLOC_HARDER ∆Req’d pages
- −25%
- −50%
- −50%
- −62.5%
- −75%

在 OOM 条件下进一步降低水位线要求的动机在于，成为 OOM 目标（因此使用设置了 ALLOC_OOM 进行分配）的进程很快就会被杀死，所以允许它再分配一些内存无关紧要——这些内存很快就会释放。

低内存保留量会被考虑在内（如 2.4 节所述）。对于 0 阶页，这些检查已经足够。

对于高阶页，会执行额外的检查——对于 PCP 可用的迁移类型（MIGRATE_UNMOVABLE、MIGRATE_MOVABLE 或 MIGRATE_RECLAIMABLE），必须存在至少一个等于或高于所需阶数的页。如果设置了 ALLOC_HARDER 或 ALLOC_OOM，则也可以使用 MIGRATE_HIGHATOMIC 迁移类型。

回顾 zone_watermark_fast()，我们涵盖了一个非常具体的边缘情况——对于通过 __GFP_ATOMIC 分配的 0 阶页，当内存区水位线提升且分配标志设置为 ALLOC_WMARK_MIN 时，我们再次调用 __zone_watermark_ok()，并将水位线设置为 WMARK_MIN，即在这些特定情况下完全移除水位线提升。

### 2.8.3 rmqueue()

一旦确定了要从中分配的内存区，我们就需要从空闲列表中实际执行分配。这通过 rmqueue() 实现（剥离了范围之外的 CMA 代码），如清单 2-60 所示。

```text
3820 static inline
3821 struct page *rmqueue(struct zone *preferred_zone,
3822                          struct zone *zone, unsigned int order,
3823                          gfp_t gfp_flags, unsigned int alloc_flags,
3824                          int migratetype)
3825 {
3826          struct page *page;
3827
3828           /*
3829           * We most definitely don't want callers attempting to
3830           * allocate greater than order-1 page units with __GFP_NOFAIL.
3831            */
3832          WARN_ON_ONCE((gfp_flags & __GFP_NOFAIL) && (order > 1));
```

![Vector illustrations or tables on PDF page 106](../images/page-0106-vector-snapshot.png)

<!-- page: 107 -->

```text
3833
3834          if (likely(pcp_allowed_order(order))) {
...
3841                          page = rmqueue_pcplist(preferred_zone, zone, order,
3842                                          gfp_flags, migratetype, alloc_flags);
3843                          if (likely(page))
3844                                  goto out;
...
3846           }
3847
3848          page = rmqueue_buddy(preferred_zone, zone, order, alloc_flags,
3849                                                                migratetype);
3850
3851 out:
3852          /* Separate test+clear to avoid unnecessary atomics */
3853          if (unlikely(test_bit(ZONE_BOOSTED_WATERMARK, &zone->flags))) {
3854                  clear_bit(ZONE_BOOSTED_WATERMARK, &zone->flags);
3855                  wakeup_kswapd(zone, 0, 0, zone_idx(zone));
3856           }
3857
3858          VM_BUG_ON_PAGE(page && bad_range(zone, page), page);
3859          return page;
3860 }
Listing 2-60: mm/page_alloc.c: rmqueue()
```

### 逻辑如下：

1. 如果分配的顺序（order）满足 Per-CPU-Pages (PCPs) 的使用条件（由 pcp_allowed_order() 指示，更多细节请参见第 2.7.3 节），则使用 rmqueue_pcplist() 从这些 PCP 中进行分配。这避免了获取内存区锁的需要。

2. 如果无法从 PCP 中获取页，则调用 rmqueue_buddy() 直接从伙伴分配器中获取页。

3. 如果内存区的水位线已被提升，则唤醒 kswapd 以执行间接回收（indirect reclaim）。我们将在内存回收章节中详细讨论这一点。这种提升发生在迁移类型碎片化发生时（参见第 2.8.6 节），以减少碎片化页块的影响。

### 2.8.4 rmqueue_buddy()

### 我们在清单 2-61 中检查 rmqueue_buddy()（省略了统计更新）。

```text
3699 static __always_inline
3700 struct page *rmqueue_buddy(struct zone *preferred_zone, struct zone *zone,
3701                             unsigned int order, unsigned int alloc_flags,
3702                             int migratetype)
3703 {
```

<!-- page: 108 -->

```text
3704          struct page *page;
3705          unsigned long flags;
3706
3707          do {
3708                  page = NULL;
3709                  spin_lock_irqsave(&zone->lock, flags);
3710                    /*
3711                   * order-0 request can reach here when the pcplist is skipped
3712                   * due to non-CMA allocation context. HIGHATOMIC area is
3713                   * reserved for high-order atomic allocation, so order-0
3714                   * request should skip it.
3715                     */
3716                  if (order > 0 && alloc_flags & ALLOC_HARDER)
3717                          page = __rmqueue_smallest(zone, order,
MIGRATE_HIGHATOMIC);
3718                  if (!page) {
3719                          page = __rmqueue(zone, order, migratetype, alloc_flags
);
3720                          if (!page) {
3721                                  spin_unlock_irqrestore(&zone->lock, flags);
3722                                  return NULL;
3723                            }
3724                    }
...
3727                  spin_unlock_irqrestore(&zone->lock, flags);
3728          } while (check_new_pages(page, order));
...
3733          return page;
3734 }
Listing 2-61: mm/page_alloc.c: rmqueue_buddy()
```

在这里，我们进入一个循环，如果通过 __rmqueue_smallest() 设置了 ALLOC_HARDER，则从 MIGRATE_HIGHATOMIC 中分配页；否则，或者如果前者失败，则通过 __rmqueue() 进行分配。然后它更新内存区统计信息。该循环调用 check_new_pages()，确保从空闲列表返回的页被正确设置为空闲页，并在内核环形缓冲区中打印警报。这几乎永远不会循环（通常这种情况发生在内核中出现释放后使用（use-after-free）错误时）。

### 2.8.5 rmqueue_pcplist()

### 检查清单 2-62 中显示的 rmqueue_pcplist()。

```text
3777 /* Lock and remove page from the per-cpu list */
3778 static struct page *rmqueue_pcplist(struct zone *preferred_zone,
3779                          struct zone *zone, unsigned int order,
3780                          gfp_t gfp_flags, int migratetype,
3781                          unsigned int alloc_flags)
```

<!-- page: 109 -->

```text
3782 {
3783          struct per_cpu_pages *pcp;
3784          struct list_head *list;
3785          struct page *page;
3786          unsigned long flags;
3787          unsigned long __maybe_unused UP_flags;
3788
3789           /*
3790           * spin_trylock may fail due to a parallel drain. In the future, the
3791           * trylock will also protect against IRQ reentrancy.
3792            */
3793          pcp_trylock_prepare(UP_flags);
3794          pcp = pcp_spin_trylock_irqsave(zone->per_cpu_pageset, flags);
3795          if (!pcp) {
3796                  pcp_trylock_finish(UP_flags);
3797                  return NULL;
3798           }
3799
3800           /*
3801           * On allocation, reduce the number of pages that are batch freed.
3802           * See nr_pcp_free() where free_factor is increased for subsequent
3803           * frees.
3804            */
3805          pcp->free_factor >>= 1;
3806          list = &pcp->lists[order_to_pindex(migratetype, order)];
3807          page = __rmqueue_pcplist(zone, order, migratetype, alloc_flags, pcp,
list);
3808          pcp_spin_unlock_irqrestore(pcp, flags);
3809          pcp_trylock_finish(UP_flags);
3810          if (page) {
3811                  __count_zid_vm_events(PGALLOC, page_zonenum(page), 1);
3812                  zone_statistics(preferred_zone, zone, 1);
3813           }
3814          return page;
3815 }
Listing 2-62: mm/page_alloc.c: rmqueue_pcplist()
```

### 逻辑如下：

1. 通过 pcp_trylock_prepare() 设置 PCP 锁（禁用中断以避免重入），并通过 pcp_spin_trylock_irqsave() 获取 PCP 锁。

2. 获取特定于该内存区和 CPU 的 struct per_cpu_pages 对象。如果无法获取锁，则通过 pcp_trylock_finish() 恢复中断并返回 NULL。

3. 将“空闲因子”（free factor）除以 2。该值用于缩放批量释放回普通空闲列表的 PCP 页数量。对于每个

<!-- page: 110 -->

释放到 PCP 列表的页，该值加倍；对于每个从 PCP 列表分配的页，该值减半。由于我们在这里进行分配，因此将其减半。

4. 使用 order_to_pindex() 确定要从中获取页的正确 PCP 列表，该函数简单地确定特定顺序和迁移类型的 PCP 列表的数组索引。

### 5. 通过 __rmqueue_pcplist() 实际获取页。

```text
6. Release the PCP lock via pcp_spin_unlock_irqrestore() and re-enable IRQs
via pcp_trylock_finish().
```

### 7. 如果页被正确获取，则更新一些统计信息并返回结果。

### 检查如清单 2-63 所示的 __rmqueue_pcplist()。

```text
3736 /* Remove page from the per-cpu list, caller must protect the list */
3737 static inline
3738 struct page *__rmqueue_pcplist(struct zone *zone, unsigned int order,
3739                          int migratetype,
3740                          unsigned int alloc_flags,
3741                          struct per_cpu_pages *pcp,
3742                          struct list_head *list)
3743 {
3744          struct page *page;
3745
3746          do {
3747                  if (list_empty(list)) {
3748                          int batch = READ_ONCE(pcp->batch);
3749                          int alloced;
3750
3751                            /*
3752                           * Scale batch relative to order if batch implies
3753                           * free pages can be stored on the PCP. Batch can
3754                           * be 1 for small zones or for boot pagesets which
3755                           * should never store free pages as the pages may
3756                           * belong to arbitrary zones.
3757                              */
3758                          if (batch > 1)
3759                                  batch = max(batch >> order, 2);
3760                          alloced = rmqueue_bulk(zone, order,
3761                                          batch, list,
3762                                          migratetype, alloc_flags);
3763
3764                          pcp->count += alloced << order;
3765                          if (unlikely(list_empty(list)))
3766                                  return NULL;
3767                    }
3768
3769                  page = list_first_entry(list, struct page, pcp_list);
```

<!-- page: 111 -->

```text
3770                  list_del(&page->pcp_list);
3771                  pcp->count -= 1 << order;
3772          } while (check_new_pcp(page, order));
3773
3774          return page;
3775 }
Listing 2-63: mm/page_alloc.c: __rmqueue_pcplist()
```

### 其逻辑如下：

1. 如果 PCP 列表为空，则使用 rmqueue_bulk() 对其进行重新填充。我们基于 per_cpu_pages->batch 字段进行重新填充，重新填充 max(⌊batch

### 2order ⌋, 2) 个等于指定 order 的页。如果此操作未能分配页，则中止并返回 NULL。

### 2. 从 PCP 列表中获取第一个条目，将其从列表中删除，并更新统计信息。

3. 如果启用了 CONFIG_DEBUG_PAGEALLOC，则通过 check_new_pcp() 检查该页。如果检查失败，则重复获取页的操作。如果成功，则返回该页。

### 检查如清单 2-64 所示的 __rmqueue()（为清晰起见，移除了范围外的 CMA 逻辑）。

```text
3079 static __always_inline struct page *
3080 __rmqueue(struct zone *zone, unsigned int order, int migratetype,
3081                                                  unsigned int alloc_flags)
3082 {
3083          struct page *page;
...
3099 retry:
3100          page = __rmqueue_smallest(zone, order, migratetype);
3101          if (unlikely(!page)) {
...
3105                  if (!page && __rmqueue_fallback(zone, order, migratetype,
3106                                                                         alloc_flags))
3107                          goto retry;
3108           }
3109          return page;
3110 }
Listing 2-64: mm/page_alloc.c: __rmqueue()
```

这仅仅是 __rmqueue_smallest() 的一个封装，并通过 __rmqueue_fallback() 提供后备页分配。后备机制会尝试将页从后备迁移类型移动到所需的迁移类型，然后重试该操作。

### 2.8.6 迁移类型后备

### 检查如清单 2-65 所示的 __rmqueue_fallback()。

<!-- page: 112 -->

```text
2987 /*
2988   * Try finding a free buddy page on the fallback list and put it on the free
2989   * list of requested migratetype, possibly along with other pages from the
same
2990   * block, depending on fragmentation avoidance heuristics. Returns true if
2991   * fallback was found so that __rmqueue_smallest() can grab it.
2992   *
2993   * The use of signed ints for order and current_order is a deliberate
2994   * deviation from the rest of this file, to make the for loop
2995   * condition simpler.
2996   */
2997 static __always_inline bool
2998 __rmqueue_fallback(struct zone *zone, int order, int start_migratetype,
2999                                                  unsigned int alloc_flags)
3000 {
3001          struct free_area *area;
3002          int current_order;
3003          int min_order = order;
3004          struct page *page;
3005          int fallback_mt;
3006          bool can_steal;
3007
3008           /*
3009           * Do not steal pages from freelists belonging to other pageblocks
3010           * i.e. orders < pageblock_order. If there are no local zones free,
3011           * the zonelists will be reiterated without ALLOC_NOFRAGMENT.
3012            */
3013          if (alloc_flags & ALLOC_NOFRAGMENT)
3014                  min_order = pageblock_order;
3015
3016           /*
3017           * Find the largest available free page in the other list. This
roughly
3018           * approximates finding the pageblock with the most free pages, which
3019           * would be too costly to do exactly.
3020            */
3021          for (current_order = MAX_ORDER - 1; current_order >= min_order;
3022                                  --current_order) {
3023                  area = &(zone->free_area[current_order]);
3024                  fallback_mt = find_suitable_fallback(area, current_order,
3025                                  start_migratetype, false, &can_steal);
3026                  if (fallback_mt == -1)
3027                          continue;
3028
3029                    /*
3030                   * We cannot steal all free pages from the pageblock and the
```

<!-- page: 113 -->

```text
3031                   * requested migratetype is movable. In that case it's better
to
3032                   * steal and split the smallest available page instead of the
3033                   * largest available page, because even if the next movable
3034                   * allocation falls back into a different pageblock than this
3035                   * one, it won't cause permanent fragmentation.
3036                     */
3037                  if (!can_steal && start_migratetype == MIGRATE_MOVABLE
3038                                          && current_order > order)
3039                          goto find_smallest;
3040
3041                  goto do_steal;
3042           }
3043
3044          return false;
3045
3046 find_smallest:
3047          for (current_order = order; current_order < MAX_ORDER;
3048                                                          current_order++) {
3049                  area = &(zone->free_area[current_order]);
3050                  fallback_mt = find_suitable_fallback(area, current_order,
3051                                  start_migratetype, false, &can_steal);
3052                  if (fallback_mt != -1)
3053                          break;
3054           }
3055
3056           /*
3057           * This should not happen - we already found a suitable fallback
3058           * when looking for the largest page.
3059            */
3060          VM_BUG_ON(current_order == MAX_ORDER);
3061
3062 do_steal:
3063          page = get_page_from_free_area(area, fallback_mt);
3064
3065          steal_suitable_fallback(zone, page, alloc_flags, start_migratetype,
3066                                                                         can_steal);
3067
3068          trace_mm_page_alloc_extfrag(page, order, current_order,
3069                  start_migratetype, fallback_mt);
3070
3071          return true;
3072
3073 }
Listing 2-65: mm/page_alloc.c: __rmqueue_fallback()
```

<!-- page: 114 -->

如果调用了 `__rmqueue_fallback()`，说明我们未能找到具有所需迁移类型且阶数（order）大于或等于所需阶数的页，因此我们回退到从另一个迁移类型中移动页到所需的迁移类型。

页的迁移类型是通过 `get_pageblock_migratetype()` 从其所属的页块（page block）确定的，但这只是一种启发式方法，因为我们可以在小于页块粒度的粒度上从一个迁移块“窃取”页用于另一个迁移块。当页被释放时，它将最终返回到与其页块的迁移类型关联的空闲列表。如果设置了 `ALLOC_NOFRAGMENT`，则不允许这样做。

**注意** 页块是特定大小的物理页的对齐集合。例如，x86-64 的页块粒度是阶数 9，即 512 个基本页。

逻辑如下：

1. 如果设置了 `ALLOC_FRAGMENT`，则设置的最小阶数（从回退迁移类型移动到所需迁移类型的页的阶数）为页块阶数，否则将此值设置为所需阶数。

2. 从最大允许阶数（`MAX_ORDER - 1`，通常为 10）迭代到最小阶数，如果 `find_suitable_fallback()` 指示找不到合适的回退迁移类型，则再次循环。如果找不到任何合适的类型，则返回 `false`，指示未找到回退方案。此迭代是寻找拥有最多空闲页的迁移类型的一种近似手段。

3. 如果 `find_suitable_fallback()` 指示我们不能窃取整个页块，且所需的迁移类型是 `MIGRATE_MOVABLE`，并且我们正在考虑移动一个大于所需阶数的页，我们倾向于移动尽可能小的页。退出循环并执行 `find_smallest` 分支。

4. 否则，执行 `do_steal` 分支。

5. `find_smallest` 分支仅从最小页大小到最大页大小重复顶层迭代。这用于当我们尝试寻找拥有大约最多空闲页的迁移类型时会产生较少碎片的情况。一旦完成，我们落入 `do_steal` 分支。

6. `do_steal` 分支调用 `steal_suitable_fallback()` 来执行实际的页窃取，更新统计信息并返回 `true`，以指示窃取成功且应重试 `__rmqueue()`。

在此处重要的是要注意，如第 2.5 节所述，由于这种窃取机制，页块级别的迁移类型仅仅是启发式的——我们最终可能会得到包含不同迁移类型混合的页块。我们通过“窃取”尽可能大的页来尽量避免这种情况，这样理想情况下我们可以简单地更改页块的迁移类型而不产生碎片。

然而，如果我们被迫混合迁移类型，我们会保留更多内存以防止进一步的碎片化——每当遇到这种情况时，我们通过内存区提升（boosting）来实现这一点。这会增加水位线，从而导致更早发生内存回收。

<!-- page: 115 -->

### 水位线提升（watermark boost）由 boost_watermark() 应用，该函数仅在 steal_suitable_fallback() 中被调用。

### 检查 find_suitable_fallback()，如清单 2-66 所示。

```text
2832 /*
2833   * Check whether there is a suitable fallback freepage with requested order.
2834   * If only_stealable is true, this function returns fallback_mt only if
2835   * we can steal other freepages all together. This would help to reduce
2836   * fragmentation due to mixed migratetype pages in one pageblock.
2837   */
2838 int find_suitable_fallback(struct free_area *area, unsigned int order,
2839                          int migratetype, bool only_stealable, bool *can_steal)
2840 {
2841          int i;
2842          int fallback_mt;
2843
2844          if (area->nr_free == 0)
2845                  return -1;
2846
2847          *can_steal = false;
2848          for (i = 0;; i++) {
2849                  fallback_mt = fallbacks[migratetype][i];
2850                  if (fallback_mt == MIGRATE_TYPES)
2851                          break;
2852
2853                  if (free_area_empty(area, fallback_mt))
2854                          continue;
2855
2856                  if (can_steal_fallback(order, migratetype))
2857                          *can_steal = true;
2858
2859                  if (!only_stealable)
2860                          return fallback_mt;
2861
2862                  if (*can_steal)
2863                          return fallback_mt;
2864           }
2865
2866          return -1;
2867 }
Listing 2-66: mm/page_alloc.c: find_suitable_fallback()
```

### 以及它调用的 can_steal_fallback()，如清单 2-67 所示。

```text
2678 /*
2679   * When we are falling back to another migratetype during allocation, try to
2680   * steal extra free pages from the same pageblocks to satisfy further
2681   * allocations, instead of polluting multiple pageblocks.
```

<!-- page: 116 -->

```text
2682   *
2683   * If we are stealing a relatively large buddy page, it is likely there will
2684   * be more free pages in the pageblock, so try to steal them all. For
2685   * reclaimable and unmovable allocations, we steal regardless of page size,
2686   * as fragmentation caused by those allocations polluting movable pageblocks
2687   * is worse than movable allocations stealing from unmovable and reclaimable
2688   * pageblocks.
2689   */
2690 static bool can_steal_fallback(unsigned int order, int start_mt)
2691 {
2692           /*
2693           * Leaving this order check is intended, although there is
2694           * relaxed order check in next check. The reason is that
2695           * we can actually steal whole pageblock if this condition met,
2696           * but, below check doesn't guarantee it and that is just heuristic
2697           * so could be changed anytime.
2698            */
2699          if (order >= pageblock_order)
2700                  return true;
2701
2702          if (order >= pageblock_order / 2 ||
2703                  start_mt == MIGRATE_RECLAIMABLE ||
2704                  start_mt == MIGRATE_UNMOVABLE ||
2705                    page_group_by_mobility_disabled)
2706                  return true;
2707
2708          return false;
2709 }
Listing 2-67: mm/page_alloc.c: can_steal_fallback()
```

该逻辑依赖于 fallbacks[] 数组，该数组编码了每种迁移类型的主要和次要回退（fallback），如表 2-8 所示。

表 2-8：迁移类型回退

迁移类型 主要回退 次要回退

```text
MIGRATE_UNMOVABLE            MIGRATE_RECLAIMABLE          MIGRATE_MOVABLE
MIGRATE_MOVABLE              MIGRATE_RECLAIMABLE          MIGRATE_UNMOVABLE
MIGRATE_RECLAIMABLE          MIGRATE_UNMOVABLE            MIGRATE_MOVABLE
```

### 请注意，其他迁移类型没有回退。逻辑如下：

### 1. 如果空闲列表中没有页，则返回 -1，表示未找到合适的回退。

2. 尝试主要回退，通过 free_area_empty() 检查在所需的阶（order）和迁移类型下是否存在页。如果不存在，则尝试次要回退。如果两者都失败，则返回 -1，表示未找到合适的回退。

![Vector illustrations or tables on PDF page 116](../images/page-0116-vector-snapshot.png)

<!-- page: 117 -->

3. 将 can_steal 输出参数设置为 can_steal_fallback() 的结果。这检查阶是否大于或等于页块（page block）的一半（此时我们可以将该页块视为主要属于所需的迁移类型，一旦窃取），或者如果分配是 MIGRATE_RECLAIMABLE 或 MIGRATE_UNMOVABLE，则无论页大小如何都进行窃取，而不是将不可移动页混合在可移动页块中。page_group_by_mobility_disabled 也会导致始终发生窃取，但这仅与内存非常低的系统相关。

4. 如果 only_stealable 未设置（这是任何 page_alloc.c 分配调用的情况），则返回选定的迁移类型，否则仅在 can_steal 已设置时才返回它。

### 检查如清单 2-68 所示的 steal_suitable_fallback()。

```text
2748 /*
2749   * This function implements actual steal behaviour. If order is large enough,
2750   * we can steal whole pageblock. If not, we first move freepages in this
2751   * pageblock to our migratetype and determine how many already-allocated pages
2752   * are there in the pageblock with a compatible migratetype. If at least half
2753   * of pages are free or compatible, we can change migratetype of the pageblock
2754   * itself, so pages freed in the future will be put on the correct free list.
2755   */
2756 static void steal_suitable_fallback(struct zone *zone, struct page *page,
2757                  unsigned int alloc_flags, int start_type, bool whole_block)
2758 {
2759          unsigned int current_order = buddy_order(page);
2760          int free_pages, movable_pages, alike_pages;
2761          int old_block_type;
2762
2763          old_block_type = get_pageblock_migratetype(page);
2764
2765           /*
2766           * This can happen due to races and we want to prevent broken
2767           * highatomic accounting.
2768            */
2769          if (is_migrate_highatomic(old_block_type))
2770                  goto single_page;
2771
2772          /* Take ownership for orders >= pageblock_order */
2773          if (current_order >= pageblock_order) {
2774                  change_pageblock_range(page, current_order, start_type);
2775                  goto single_page;
2776           }
2777
2778           /*
2779           * Boost watermarks to increase reclaim pressure to reduce the
2780           * likelihood of future fallbacks. Wake kswapd now as the node
2781           * may be balanced overall and kswapd will not wake naturally.
```

<!-- page: 118 -->

```text
2782            */
2783          if (boost_watermark(zone) && (alloc_flags & ALLOC_KSWAPD))
2784                  set_bit(ZONE_BOOSTED_WATERMARK, &zone->flags);
2785
2786          /* We are not allowed to try stealing from the whole block */
2787          if (!whole_block)
2788                  goto single_page;
2789
2790          free_pages = move_freepages_block(zone, page, start_type,
2791                                                       &movable_pages);
2792           /*
2793           * Determine how many pages are compatible with our allocation.
2794           * For movable allocation, it's the number of movable pages which
2795           * we just obtained. For other types it's a bit more tricky.
2796            */
2797          if (start_type == MIGRATE_MOVABLE) {
2798                  alike_pages = movable_pages;
2799          } else {
2800                    /*
2801                   * If we are falling back a RECLAIMABLE or UNMOVABLE
allocation
2802                   * to MOVABLE pageblock, consider all non-movable pages as
2803                   * compatible. If it's UNMOVABLE falling back to RECLAIMABLE
or
2804                   * vice versa, be conservative since we can't distinguish the
2805                   * exact migratetype of non-movable pages.
2806                     */
2807                  if (old_block_type == MIGRATE_MOVABLE)
2808                          alike_pages = pageblock_nr_pages
2809                                                  - (free_pages + movable_pages)
;
2810                    else
2811                          alike_pages = 0;
2812           }
2813
2814          /* moving whole block can fail due to zone boundary conditions */
2815          if (!free_pages)
2816                  goto single_page;
2817
2818           /*
2819           * If a sufficient number of pages in the block are either free or of
2820           * comparable migratability as our allocation, claim the whole block.
2821            */
2822          if (free_pages + alike_pages >= (1 << (pageblock_order-1)) ||
2823                            page_group_by_mobility_disabled)
2824                  set_pageblock_migratetype(page, start_type);
2825
```

<!-- page: 119 -->

```text
2826          return;
2827
2828 single_page:
2829          move_to_free_list(page, zone, current_order, start_type);
2830 }
Listing 2-68: mm/page_alloc.c: steal_suitable_fallback()
```

检查其逻辑：

1. 如果由于竞争条件，现有页框（page frame）的迁移类型被设置为 MIGRATE_HIGHATOMIC，则不要尝试窃取整个页框，而是进入 single_page 分支。

2. 如果所需的 order 等于或超过页框 order，则我们只需更改范围内每个页框的迁移类型，因为要使分配被允许，它们必须仅包含空闲页，然后我们调用 single_page 分支将页移动到新的迁移类型空闲列表。

3. 如果上述两种情况均不适用，且我们能够这样做，则调用 boost_watermark() 以添加水位线提升，然后如果设置了 ALLOC_KSWAPD，我们设置 ZONE_BOSTED_WATERMARK 位，以确保执行间接回收的内核进程 kswapd 被唤醒。详见第 11 章。

4. 如果不允许将整个页框窃取到新的迁移类型，则直接跳转到 single_page 分支。

5. 此时我们需要窃取一个块，但该页框可能由旧迁移类型的已分配页和空闲页混合组成。使用 move_freepages_block()（以及 move_freepages()）移动包含该页的页框内的空闲页，同时注意不要跨越内存区边界。已分配但可移动的页的数量被赋值给 movable_pages。被移动的空闲页的数量被返回并赋值给 free_pages。

6. 接下来我们计算 alike_pages，它是页框内与期望迁移类型兼容的已分配页的数量：

- 如果目标迁移类型是可移动的，则页的数量简单地等于页框内已分配的可移动页的数量，即 movable_pages。
- 否则，如果源页框是 MIGRATE_MOVABLE，则等于页框内所有不可移动的页。
- 否则，如果源或目标迁移类型都不是 MIGRATE_MOVABLE，我们认为没有页是相似的。我们这样做是为了保守，因为我们无法轻松区分不同的不可移动迁移类型。

7. 如果在 move_freepages_block() 中没有移动任何空闲页，我们跳转到 single_page 分支。

8. 否则，我们通过求和 free_pages 和 alike_pages 并查看其是否

<!-- page: 120 -->

等于或超过页框大小的一半（即，如果相似的页和将在迁移类型之间移动的空闲页主导了该页框），来确定是否将页框迁移类型更改为目标。如果是，我们通过 set_pageblock_migratetype() 设置页框迁移类型。

### 9. single_page 分支调用 move_to_free_list() 以将页“窃取”到目标迁移类型。

### 检查如清单 2-69 所示的 __rmqueue_smallest()。

```text
2553 static __always_inline
2554 struct page *__rmqueue_smallest(struct zone *zone, unsigned int order,
2555                                                  int migratetype)
2556 {
2557          unsigned int current_order;
2558          struct free_area *area;
2559          struct page *page;
2560
2561          /* Find a page of the appropriate size in the preferred list */
2562          for (current_order = order; current_order < MAX_ORDER; ++current_order
) {
2563                  area = &(zone->free_area[current_order]);
2564                  page = get_page_from_free_area(area, migratetype);
2565                  if (!page)
2566                          continue;
2567                  del_page_from_free_list(page, zone, current_order);
2568                  expand(zone, page, order, current_order, migratetype);
2569                  set_pcppage_migratetype(page, migratetype);
2570                  trace_mm_page_alloc_zone_locked(page, order, migratetype,
2571                                  pcp_allowed_order(order) &&
2572                                  migratetype < MIGRATE_PCPTYPES);
2573                  return page;
2574           }
2575
2576          return NULL;
2577 }
Listing 2-69: mm/page_alloc.c: __rmqueue_smallest()
```

### 此函数假设持有内存区自旋锁，并包含伙伴算法的分配部分：

### 1. 从目标页阶遍历到最大阶。

2. 尝试为目标阶和迁移类型获取一个页，使用 get_page_from_free_area() 获取该页，并使用 del_page_from_free_list() 将其从空闲列表中删除。

3. 如果成功，则调用 expand()，如果分配的阶高于所需阶，则将多余的页放回相应的空闲列表。

<!-- page: 121 -->

4. 调用 set_pcppage_migratetype() 将 struct page->index 设置为迁移类型，以便将来该页被释放到每 CPU 列表时方便使用。此外，我们为此次分配注册一个跟踪事件。

检查如清单 2-70 所示的 expand()。

```text
2340 static inline void expand(struct zone *zone, struct page *page,
2341          int low, int high, int migratetype)
2342 {
2343          unsigned long size = 1 << high;
2344
2345          while (high > low) {
2346                    high--;
2347                  size >>= 1;
2348                  VM_BUG_ON_PAGE(bad_range(zone, &page[size]), &page[size]);
2349
2350                    /*
2351                   * Mark as guard pages (or page), that will allow to
2352                   * merge back to allocator when buddy will be freed.
2353                   * Corresponding page table entries will not be touched,
2354                   * pages will stay not present in virtual address space
2355                     */
2356                  if (set_page_guard(zone, &page[size], high, migratetype))
2357                          continue;
2358
2359                  add_to_free_list(&page[size], zone, high, migratetype);
2360                  set_buddy_order(&page[size], high);
2361           }
2362 }
Listing 2-70: mm/page_alloc.c: expand()
```

由于每个页阶代表 2 的幂，拆分高阶页只需将页拆分为两个低一阶的页，将其中一个放入相应的空闲列表，然后对另一个重复此过程，直到得到我们要返回的页及其伙伴，伙伴是最后放入空闲列表的页。

调用此函数时，high 设置为已分配的阶，low 设置为所需的阶，我们循环 high - low 次，将 high - low 个页放入空闲列表。每次循环开始时递减 high，这意味着该字段指定拆分后页的阶。set_page_guard() 的调用仅在设置了 CONFIG_DEBUG_PAGEALLOC 时才相关，因此为了简洁我们忽略它。

在整个迭代过程中，size 变量跟踪拆分页的大小（以基础页为单位表示）。我们选择通过引用 &page[size] 将拆分页的后半部分释放回空闲列表，使用 add_to_free_list()，并使用 set_buddy_order() 正确设置其伙伴阶。

<!-- page: 122 -->

这最终在 page 处留下一个所需阶的页。由于我们即将将其从空闲列表中移除并提供给进程，因此不需要设置伙伴阶。

内核包含一种机制，用于专门保留一个页块大小的内存，用于高阶原子分配（在内核无法睡眠的情况下执行的分配，例如在中断上下文中），如清单 2-71 所示。

```text
2869 /*
2870   * Reserve a pageblock for exclusive use of high-order atomic allocations if
2871   * there are no empty page blocks that contain a page with a suitable order
2872   */
2873 static void reserve_highatomic_pageblock(struct page *page, struct zone *zone,
2874                                  unsigned int alloc_order)
2875 {
2876          int mt;
2877          unsigned long max_managed, flags;
2878
2879           /*
2880           * Limit the number reserved to 1 pageblock or roughly 1% of a zone.
2881           * Check is race-prone but harmless.
2882            */
2883          max_managed = (zone_managed_pages(zone) / 100) + pageblock_nr_pages;
2884          if (zone->nr_reserved_highatomic >= max_managed)
2885                  return;
2886
2887          spin_lock_irqsave(&zone->lock, flags);
2888
2889          /* Recheck the nr_reserved_highatomic limit under the lock */
2890          if (zone->nr_reserved_highatomic >= max_managed)
2891                  goto out_unlock;
2892
2893          /* Yoink! */
2894          mt = get_pageblock_migratetype(page);
2895          /* Only reserve normal pageblocks (i.e., they can merge with others)
*/
2896          if (migratetype_is_mergeable(mt)) {
2897                  zone->nr_reserved_highatomic += pageblock_nr_pages;
2898                  set_pageblock_migratetype(page, MIGRATE_HIGHATOMIC);
2899                  move_freepages_block(zone, page, MIGRATE_HIGHATOMIC, NULL);
2900           }
2901
2902 out_unlock:
2903          spin_unlock_irqrestore(&zone->lock, flags);
2904 }
Listing 2-71: mm/page_alloc.c: reserve_highatomic_pageblock()
```

<!-- page: 123 -->

如果分配高于 0 阶且设置了 ALLOC_HARDER 标志（通常在内存压力下的原子分配中设置），则由 get_page_from_freelist()（参见清单 ??）调用此函数。仅当 migratetype_is_mergeable() 为真时，页块才会移动到 MIGRATE_HIGHATOMIC，该函数指示迁移类型是否可以有回退。

此迁移类型的使用将在内存回收章节中更详细地介绍。检查 rmqueue_bulk()（移除了范围外的 CMA 逻辑），如清单 2-72 所示。

```text
3112 /*
3113   * Obtain a specified number of elements from the buddy allocator, all under
3114   * a single hold of the lock, for efficiency.  Add them to the supplied list.
3115   * Returns the number of new pages which were placed at *list.
3116   */
3117 static int rmqueue_bulk(struct zone *zone, unsigned int order,
3118                          unsigned long count, struct list_head *list,
3119                          int migratetype, unsigned int alloc_flags)
3120 {
3121          int i, allocated = 0;
3122
3123          /* Caller must hold IRQ-safe pcp->lock so IRQs are disabled. */
3124          spin_lock(&zone->lock);
3125          for (i = 0; i < count; ++i) {
3126                  struct page *page = __rmqueue(zone, order, migratetype,
3127                                                                         alloc_flags);
3128                  if (unlikely(page == NULL))
3129                          break;
3130
3131                  if (unlikely(check_pcp_refill(page, order)))
3132                          continue;
3133
3134                    /*
3135                   * Split buddy pages returned by expand() are received here in
3136                   * physical page order. The page is added to the tail of
3137                   * caller's list. From the callers perspective, the linked
list
3138                   * is ordered by page number under some conditions. This is
3139                   * useful for IO devices that can forward direction from the
3140                   * head, thus also in the physical page order. This is useful
3141                   * for IO devices that can merge IO requests if the physical
3142                   * pages are ordered properly.
3143                     */
3144                  list_add_tail(&page->pcp_list, list);
3145                    allocated++;
...
3149           }
3150
3151           /*
```

<!-- page: 124 -->

```text
3152           * i pages were removed from the buddy list even if some leak due
3153           * to check_pcp_refill failing so adjust NR_FREE_PAGES based
3154           * on i. Do not confuse with 'allocated' which is the number of
3155           * pages added to the pcp list.
3156            */
3157          __mod_zone_page_state(zone, NR_FREE_PAGES, -(i << order));
3158          spin_unlock(&zone->lock);
3159          return allocated;
3160 }
Listing 2-72: mm/page_alloc.c: rmqueue_bulk()
```

rmqueue_bulk() 尝试从 zone 的 migratetype 空闲列表中移除 count 个 order 大小的页，设置 alloc_flags，并将它们添加到 list 中，返回实际分配的页数。

繁重的工作由之前检查过的 __rmqueue() 执行，而页状态由 check_pcp_refill() 进行检查，该函数执行检查以确保返回的页是有效的，通常是为了避免 use-after-free（释放后使用）错误。

### 2.8.7 新页准备

当一页准备好从伙伴分配器返回时，需要对其应用一些最终准备工作。这是通过 prep_new_page() 完成的，该函数由 get_page_from_freelist() 和 __alloc_pages_bulk() 调用。检查如清单 2-73 所示的代码。

```text
2529 static void prep_new_page(struct page *page, unsigned int order, gfp_t
gfp_flags,
2530                                                          unsigned int
alloc_flags)
2531 {
2532          post_alloc_hook(page, order, gfp_flags);
2533
2534          if (order && (gfp_flags & __GFP_COMP))
2535                  prep_compound_page(page, order);
2536
2537           /*
2538           * page is set pfmemalloc when ALLOC_NO_WATERMARKS was necessary to
2539           * allocate the page. The expectation is that the caller is taking
2540           * steps that will free more memory. The caller should avoid the page
2541           * being used for !PFMEMALLOC purposes.
2542            */
2543          if (alloc_flags & ALLOC_NO_WATERMARKS)
2544                  set_page_pfmemalloc(page);
2545           else
2546                  clear_page_pfmemalloc(page);
2547 }
Listing 2-73: mm/page_alloc.c: prep_new_page()
```

<!-- page: 125 -->

所有页都会调用 post_alloc_hook()，该函数执行基本初始化，始终包括：

```text
• Clear struct page->private via set_page_private().
```

- 通过 set_page_refcounted() 将引用计数设置为 1。

- 如果配置了这样做，则通过 kernel_init_pages() 将页清零（例如，如果设置了 __GFP_ZERO）。

复合页还会调用 prep_compound_page()，该函数已在第 2.1.1 节中讨论过。

## 2.9 释放页

内核分配的页具有引用计数，因为它们可以被多个不同的进程使用（例如，fork 出的进程之间共享的内存，或对文件映射的多个引用）。引用计数存储在 struct page->_refcount 字段中（或等效地存储在 struct folio->_refcount 中）。该字段跟踪页的“使用者”数量，一旦该计数达到零，页最终将被释放。

get_page() 或 folio_get() 增加页的引用计数，而 put_page() 或 folio_put() 减少它（不应直接引用 _refcount 字段）。

put_page_testzero() 原子地减少页的引用计数器，并检查其是否已达到零。这被所有公开导出的页释放函数使用。

内核页的释放通常由 __free_pages() 执行，无论是通过 slab 分配器还是直接执行。用户态页使用 folio 释放，这会调用 release_pages()（更多细节请参见第 7.1 节）。

最终，所有释放都归结为两个地方之一——如果是从 PCP 列表释放，则为 free_unref_page_commit()；否则为 __free_one_page()。这些构成了分配器释放机制的核心。

释放页的逻辑比分配页的逻辑更简单——分配可能会引发内存回收或需要特殊处理（例如，在原子上下文中分配，或持有递归文件系统锁时分配）——而释放页仅由决定将它们放在哪里以及尽可能与空闲伙伴页合并组成。

由于底层机制并不复杂，因此无需以图表形式可视化它们，而是直接检查相关函数。

然而，关于底层函数具体如何调用存在复杂性——释放机制有许多入口点，它们考虑到被释放的页可能是 order-0 或复合页，可能是批量释放或非批量释放，以及上述引用计数机制。我们在图 2-22 中对此进行了可视化。

![Vector illustrations or tables on PDF page 125](../images/page-0125-vector-snapshot.png)

<!-- page: 126 -->

```text
put_page()
__pagevec_release()              folio_put()
If folio_put_testzero()
put_pages_list()             release_pages()               __folio_put()
If put_page_testzero()                      If put_page_testzero()
```

Pages compound? Page compound?

no yes yes no

```text
free_unref_page_list()              __folio_put_large()                  __folio_put_small()
Apply __page_cache_release()             Apply __page_cache_release()
free_page()
destroy_large_folio()                  free_unref_page()
```

(or couldn’t lock PCP)

```text
free_pages()
free_compound_page()                    MIGRATE_ISOLATE?
yes                 no
If put_page_testzero()
__free_pages()
free_the_page()               free_one_page()             free_unref_page_commit()
If pcp->count >= high
Acquire zone->lock
```

yes

```text
__free_page()
```

PCP order?

no

```text
__free_pages_ok()
Acquire zone->lock
__free_one_page()
free_pcppages_bulk()
Acquire zone->lock
```

# 图 2-22：释放物理页

# 请注意：

# - 表示导出的函数。

# - 表示所有其他函数最终都会到达的关键函数。

释放页的两个关键函数是 free_unref_page_commit() 和 __free_one_page()，前者将页释放到 PCP 列表中，后者将页释放到底层的空闲列表中。让我们首先查看清单 2-74 中所示的 free_unref_page_commit()。

```text
3435 static void free_unref_page_commit(struct zone *zone, struct per_cpu_pages *
pcp,
3436                                     struct page *page, int migratetype,
3437                                     unsigned int order)
3438 {
3439          int high;
3440          int pindex;
```

![Vector illustrations or tables on PDF page 126](../images/page-0126-vector-snapshot.png)

<!-- page: 127 -->

```text
3441          bool free_high;
3442
3443          __count_vm_event(PGFREE);
3444          pindex = order_to_pindex(migratetype, order);
3445          list_add(&page->pcp_list, &pcp->lists[pindex]);
3446          pcp->count += 1 << order;
3447
3448           /*
3449           * As high-order pages other than THP's stored on PCP can contribute
3450           * to fragmentation, limit the number stored when PCP is heavily
3451           * freeing without allocation. The remainder after bulk freeing
3452           * stops will be drained from vmstat refresh context.
3453            */
3454          free_high = (pcp->free_factor && order && order <=
PAGE_ALLOC_COSTLY_ORDER);
3455
3456          high = nr_pcp_high(pcp, zone, free_high);
3457          if (pcp->count >= high) {
3458                  int batch = READ_ONCE(pcp->batch);
3459
3460                  free_pcppages_bulk(zone, nr_pcp_free(pcp, high, batch,
free_high), pcp, pindex);
3461           }
3462 }
Listing 2-74: mm/page_alloc.c: free_unref_page_commit()
```

代码的初始部分很直接——我们确定将页放置在哪个 PCP 列表中，将其放置在那里并更新统计信息。这里出现的唯一复杂性在于确定何时将页从 PCP 列表释放到底层的空闲列表中。

我们通过 nr_pcp_high() 来确定何时将 PCP 页刷新到空闲列表中。这会计算当前 CPU 的 PCP 空闲页的有效高水位线。

当我们确定需要将 PCP 页刷新回空闲列表时，我们通过 free_pcppages_bulk() 来执行此操作，该函数通过 nr_pcp_free() 确定我们要释放多少页。

如果设置了 PCP 的 free_factor，页是复合页，且页的阶数使其有资格存在于 PCP 列表中，则我们设置 free_high 变量。虽然你可能认为在一个专门用于释放 PCP 页的函数中这并不必要，但如果启用了透明大页，大页也可能存在于 PCP 列表中。

### 我们在清单 2-75 中查看 nr_pcp_high()。

```text
3417 static int nr_pcp_high(struct per_cpu_pages *pcp, struct zone *zone,
3418                         bool free_high)
3419 {
3420          int high = READ_ONCE(pcp->high);
3421
```

<!-- page: 128 -->

```text
3422          if (unlikely(!high || free_high))
3423                  return 0;
3424
3425          if (!test_bit(ZONE_RECLAIM_ACTIVE, &zone->flags))
3426                  return high;
3427
3428           /*
3429           * If reclaim is active, limit the number of pages that can be
3430           * stored on pcp lists
3431            */
3432          return min(READ_ONCE(pcp->batch) << 2, high);
3433 }
Listing 2-75: mm/page_alloc.c: nr_pcp_high()
```

我们可以看到，如果没有设置 PCP 高水位线（这只应发生在内核早期阶段）或者设置了 free_high，我们指示无论如何都应继续刷新 PCP 列表。

如清单 2-74 中的注释所示，free_high 在从 PCP 列表执行了分配而没有随后的释放，且页的阶数较高的情况下被设置。这是因为 PCP 列表上的高阶页相当容易导致碎片化（高阶页总是可以分解为低阶页，反之则不然）。你会注意到，内存管理子系统包含大量启发式规则。这些是基于实际经验优化的结果。

接下来，如果内存区中未指示内存回收，我们简单地使用 PCP 列表指定的高水位线级别。如果指示了内存回收，则我们选择批次大小乘以 4 或高水位线中较小的那个（通常前者要小得多）。这同样是一个精心调整的启发式规则。

我们可以看到，PCP 页充当每核心缓存，页优先从中分配并释放到其中。通过这样做，我们避免了昂贵的内存区锁，从而提高了分配和释放内存的性能。

查看清单 2-76 中所示的 nr_pcp_free()。

```text
3388 static int nr_pcp_free(struct per_cpu_pages *pcp, int high, int batch,
3389                         bool free_high)
3390 {
3391          int min_nr_free, max_nr_free;
3392
3393          /* Free everything if batch freeing high-order pages. */
3394          if (unlikely(free_high))
3395                  return pcp->count;
3396
3397          /* Check for PCP disabled or boot pageset */
3398          if (unlikely(high < batch))
3399                  return 1;
3400
3401          /* Leave at least pcp->batch pages on the list */
3402          min_nr_free = batch;
```

<!-- page: 129 -->

```text
3403          max_nr_free = high - batch;
3404
3405           /*
3406           * Double the number of pages freed each time there is subsequent
3407           * freeing of pages without any allocation.
3408            */
3409          batch <<= pcp->free_factor;
3410          if (batch < max_nr_free)
3411                    pcp->free_factor++;
3412          batch = clamp(batch, min_nr_free, max_nr_free);
3413
3414          return batch;
3415 }
Listing 2-76: mm/page_alloc.c: nr_pcp_free()
```

与其对 nr_pcp_high() 的影响一致，如果设置了 free_high，我们清除所有 PCP 页，而不是一个批次。此外，如果 PCP 被禁用或我们处于启动阶段，我们一次释放一页。

然而，在大多数情况下，我们观察到以下过程：

- 设置界限：min_nr_free 设置为批次大小，max_nr_free 设置为 PCP 高水位线值减去一个批次。这意味着我们总是至少释放一个批次，但总是在 PCP 上保留至少一个批次大小的页。

- 将批次大小乘以 2^free_factor，如果此增加不超过允许排空的页的最大数量，则增加 free_factor。如 2.7.3 节所述，这是一种启发式规则，确保存储在 PCP 列表中的页与从中分配的页成比例，如果中间没有发生分配，则指数级增加释放回空闲列表的页的数量。

- 最后，我们将要排空的页数量限制在 min_nr_free 到 max_nr_free 的范围内。

free_pcppages_bulk()，顾名思义，批量释放一定数量的 PCP 页，如清单 2-77 所示。

```text
1535 static void free_pcppages_bulk(struct zone *zone, int count,
1536                                          struct per_cpu_pages *pcp,
1537                                          int pindex)
1538 {
1539          int min_pindex = 0;
1540          int max_pindex = NR_PCP_LISTS - 1;
1541          unsigned int order;
1542          bool isolated_pageblocks;
1543          struct page *page;
1544
1545           /*
1546           * Ensure proper count is passed which otherwise would stuck in the
1547           * below while (list_empty(list)) loop.
```

<!-- page: 130 -->

```text
1548            */
1549          count = min(pcp->count, count);
1550
1551          /* Ensure requested pindex is drained first. */
1552          pindex = pindex - 1;
1553
1554          /* Caller must hold IRQ-safe pcp->lock so IRQs are disabled. */
1555          spin_lock(&zone->lock);
1556          isolated_pageblocks = has_isolate_pageblock(zone);
1557
1558          while (count > 0) {
...
1602           }
1603
1604          spin_unlock(&zone->lock);
1605 }
Listing 2-77: mm/page_alloc.c: free_pcppages_bulk() top level
```

### 此函数最初执行以下操作：

### - 执行健全性检查，确保我们只尝试释放可用数量的页。

- 将 pindex 减一（由 order 和 migrate type 确定的 PCP 列表索引），以便内部循环最初递增该索引时，能够优先排空被释放页的 order/migrate type。

### - 在内部循环周围获取 zone 锁。

- 通过 has_isolate_pageblock() 确定 zone 是否包含任何 MIGRATE_ISOLATE pageblock，该函数通过检查 zone 的 nr_isolate_pageblock 计数器来实现此目的。

在调用内部循环之前，直到 count 达到零（这计算了需要排空的基础页数量），如 Listing 2-78 所示。

```text
1559                  struct list_head *list;
1560                  int nr_pages;
1561
1562                  /* Remove pages from lists in a round-robin fashion. */
1563                  do {
1564                          if (++pindex > max_pindex)
1565                                  pindex = min_pindex;
1566                          list = &pcp->lists[pindex];
1567                          if (!list_empty(list))
1568                                  break;
1569
1570                          if (pindex == max_pindex)
1571                                     max_pindex--;
1572                          if (pindex == min_pindex)
```

<!-- page: 131 -->

```text
1573                                     min_pindex++;
1574                  } while (1);
1575
1576                  order = pindex_to_order(pindex);
1577                  nr_pages = 1 << order;
1578                  BUILD_BUG_ON(MAX_ORDER >= (1<<NR_PCP_ORDER_WIDTH));
1579                  do {
1580                          int mt;
1581
1582                          page = list_last_entry(list, struct page, pcp_list);
1583                          mt = get_pcppage_migratetype(page);
1584
1585                          /* must delete to avoid corrupting pcp list */
1586                          list_del(&page->pcp_list);
1587                          count -= nr_pages;
1588                          pcp->count -= nr_pages;
1589
1590                          if (bulkfree_pcp_prepare(page))
1591                                  continue;
1592
1593                          /* MIGRATE_ISOLATE page should not go to pcplists */
1594                          VM_BUG_ON_PAGE(is_migrate_isolate(mt), page);
1595                          /* Pageblock could have been isolated meanwhile */
1596                          if (unlikely(isolated_pageblocks))
1597                                  mt = get_pageblock_migratetype(page);
1598
1599                          __free_one_page(page, page_to_pfn(page), zone, order,
mt, FPI_NONE);
1600                          trace_mm_page_pcpu_drain(page, order, mt);
1601                  } while (count > 0 && !list_empty(list));
Listing 2-78: mm/page_alloc.c: free_pcppages_bulk() inner loop
```

### 检查逻辑：

- 正如注释所建议的那样，我们以轮询方式开始遍历 PCP 列表，从正在释放的页的 order 和 migrate type 开始。由于 PCP 列表按每个 order 的 migrate type 布局，这意味着我们在每个递增的 order 中，按顺序释放不可移动（unmovable）、可移动（movable）和可回收（reclaimable）的页，直到回绕到最低的 order 和 migrate type。

- 我们获取 PCP 列表中的最后一个页，并使用 get_pcppage_migratetype() 检索其 migrate type。该值被放置在 PCP 页的 struct page 的 index 字段中，以优化查找。

- 该页从 PCP 空闲列表中删除，并更新统计信息。调用 bulkfree_pcp_prepare()，进而调用 check_free_page()（如果设置了 CONFIG_DEBUG_VM，则还有更多检查），以确保该页符合预期。

<!-- page: 132 -->

- 如果 zone 内存在隔离的 pageblock，PCP 页可能在释放后被隔离，因此为了安全起见，我们在此情况下检索页块指定的 migrate type。

- 最后，我们调用 __free_one_page() 来执行实际释放页的主要工作。此函数假设已持有 zone 锁。

#### 2.9.0.1 FPI 标志 Free Page Internal (FPI) 标志调整页释放行为。

检查 Listing 2-79 中所示的 __free_one_page() 签名。

```text
1102 static inline void __free_one_page(struct page *page,
1103                  unsigned long pfn,
1104                  struct zone *zone, unsigned int order,
1105                  int migratetype, fpi_t fpi_flags)
Listing 2-79: mm/page_alloc.c: __free_one_page() signature
```

我们可以看到有一个类型为 fpi_t 的 fpi_flags 参数。这声明了影响页释放行为的标志：

- FPI_NONE – 对释放行为没有影响。

- FPI_SKIP_REPORT_NOTIFY – 这与空闲页报告机制交互，指示不应为此页生成此类报告。

- FPI_TO_TAIL – 强制将页释放到相关空闲列表的末尾。这是一种优化，用于已知无需或不适合洗牌页（通常行为）的特定实例。

- FPI_SKIP_KASAN_POISON – Linux 内核地址消毒器（KASAN）是一种旨在捕获动态内存分配错误的机制。其操作的一部分是“投毒”，即使用可识别的模式唯一标记未使用的页，以便检测并突出显示释放后使用（use-after-free）。此标志导致在不适用的页上不执行此操作。

这些标志都指定位域中的位，因此可以根据需要组合使用。

### 2.9.1 __free_one_page()

检查 __free_one_page() 的顶层逻辑，如清单 2-80 所示。

```text
1102 static inline void __free_one_page(struct page *page,
1103                  unsigned long pfn,
1104                  struct zone *zone, unsigned int order,
1105                  int migratetype, fpi_t fpi_flags)
1106 {
1107          struct capture_control *capc = task_capc(zone);
1108          unsigned long buddy_pfn;
1109          unsigned long combined_pfn;
```

<!-- page: 133 -->

```text
1110          struct page *buddy;
1111          bool to_tail;
1112
1113          VM_BUG_ON(!zone_is_initialized(zone));
1114          VM_BUG_ON_PAGE(page->flags & PAGE_FLAGS_CHECK_AT_PREP, page);
1115
1116          VM_BUG_ON(migratetype == -1);
1117          if (likely(!is_migrate_isolate(migratetype)))
1118                  __mod_zone_freepage_state(zone, 1 << order, migratetype);
1119
1120          VM_BUG_ON_PAGE(pfn & ((1 << order) - 1), page);
1121          VM_BUG_ON_PAGE(bad_range(zone, page), page);
1122
1123          while (order < MAX_ORDER - 1) {
...
1161           }
...
1181 }
Listing 2-80: mm/page_alloc.c: __free_one_page() top-level logic
```

### 该代码执行以下步骤：

### 1. 初始设置和健全性检查。

2. 合并循环 – 这是代码中实现伙伴分配器合并部分的部分，即检查该页的伙伴是否空闲，如果是，则合并为一个 order-order + 1 的页，并循环回去尝试合并该块。这就是为什么循环迭代到但不包括允许的最大阶数 MAX_ORDER - 1，因为每次迭代可能会导致合并为一个 order + 1 的页。

### 3. 将页添加到空闲列表 – 最后，逻辑将该页添加到适当的空闲列表中。

注意，代码通过 struct capture_control 引用了内存规整（compaction），但这超出了本章的范围，有关此内容的更多信息，请参阅关于内存规整和迁移的章节。

### 检查 __free_one_page() 的合并循环，如清单 2-81 所示。

```text
1124                  if (compaction_capture(capc, page, order, migratetype)) {
1125                          __mod_zone_freepage_state(zone, -(1 << order),
1126                                                                         migratetype);
1127                          return;
1128                    }
1129
1130                  buddy = find_buddy_page_pfn(page, pfn, order, &buddy_pfn);
1131                  if (!buddy)
1132                          goto done_merging;
1133
1134                  if (unlikely(order >= pageblock_order)) {
```

<!-- page: 134 -->

```text
1135                            /*
1136                           * We want to prevent merge between freepages on
pageblock
1137                           * without fallbacks and normal pageblock. Without
this,
1138                           * pageblock isolation could cause incorrect freepage
or CMA
1139                           * accounting or HIGHATOMIC accounting.
1140                              */
1141                          int buddy_mt = get_pageblock_migratetype(buddy);
1142
1143                          if (migratetype != buddy_mt
1144                                          && (!migratetype_is_mergeable(
migratetype) ||
1145                                                  !migratetype_is_mergeable(
buddy_mt)))
1146                                  goto done_merging;
1147                    }
1148
1149                    /*
1150                   * Our buddy is free or it is CONFIG_DEBUG_PAGEALLOC guard
page,
1151                   * merge with it and move up one order.
1152                     */
1153                  if (page_is_guard(buddy))
1154                          clear_page_guard(zone, buddy, order, migratetype);
1155                    else
1156                          del_page_from_free_list(buddy, zone, order);
1157                  combined_pfn = buddy_pfn & pfn;
1158                  page = page + (combined_pfn - pfn);
1159                  pfn = combined_pfn;
1160                    order++;
Listing 2-81: mm/page_alloc.c: __free_one_page() merge loop
```

此代码在 order < MAX_ORDER - 1 时被调用。检查其逻辑（注意，同样，我们将内存规整代码的讨论推迟到相关章节）：

1. 查找伙伴页 – 这是合并过程中的关键步骤 – 我们需要确定是否存在可以通过 find_buddy_page_pfn() 与之合并的页（这利用了第 2.7.1 节和前一章中描述的伙伴分配器算法）。如果不存在这样的页，我们退出循环，因为无法进行进一步的合并。

2. 检查是否跨越页块边界 – 如果阶数达到或超过页块阶数（page block order），则我们正在跨两个页块合并页。由于我们按页块启发式地分配迁移类型，我们需要检查以确保伙伴的迁移类型与我们正在合并的页的迁移类型可合并

<!-- page: 135 -->

（最终，我们将把合并后的页放在原始页迁移类型的空闲列表中）。我们通过 migratetype_is_mergeable() 来实现这一点。

3. 将伙伴页从其空闲列表中移除 – 最后，我们将伙伴页从其空闲列表中移除，然后相应地更新 PFN、页和阶数，然后循环以查看是否可以再次合并。

最后，在任何合并发生后，我们将新合并的页添加到适当的空闲列表中，如清单 2-82 所示。

```text
1163 done_merging:
1164          set_buddy_order(page, order);
1165
1166          if (fpi_flags & FPI_TO_TAIL)
1167                  to_tail = true;
1168          else if (is_shuffle_order(order))
1169                  to_tail = shuffle_pick_tail();
1170           else
1171                  to_tail = buddy_merge_likely(pfn, buddy_pfn, page, order);
1172
1173          if (to_tail)
1174                  add_to_free_list_tail(page, zone, order, migratetype);
1175           else
1176                  add_to_free_list(page, zone, order, migratetype);
1177
1178          /* Notify page reporting subsystem of freed page */
1179          if (!(fpi_flags & FPI_SKIP_REPORT_NOTIFY))
1180                  page_reporting_notify_free(order);
Listing 2-82: mm/page_alloc.c: __free_one_page() add page to free list
```

除了空闲页报告（超出本书范围）之外，这里的唯一复杂性在于决定是将页添加到空闲列表的头部还是尾部。如果设置了 FPI_TO_TAIL，则算法机制被覆盖，否则我们通过 is_shuffle_order() 开始确定是否需要发生内存洗牌（memory shuffle）。这只适用于 order-10 页，并且仅在设置了 CONFIG_SHUFFLE_PAGE_ALLOCATOR 时适用（这是一个旨在使页分配器在存在直接映射内存侧缓存（directmapping memory-side-cache）时更高效的功能。此主题超出本书范围）。如果是这样，则调用 shuffle_pick_tail() 随机选择是否将页放置在空闲列表的尾部。

在通常情况下，是否将页放置在空闲列表的尾部由 buddy_merge_likely() 决定。顾名思义，这决定了页是否可能很快被合并。如果是，将页放在列表的尾部是一个好主意，这样它就不会很快被分配（从而变得不可用于合并）。

在选择放置页的位置后，根据情况调用 add_to_free_list() 或 add_to_free_list_tail()。

检查 buddy_merge_likely()，如清单 2-83 所示。

<!-- page: 136 -->

```text
1053 /*
1054   * If this is not the largest possible page, check if the buddy
1055   * of the next-highest order is free. If it is, it's possible
1056   * that pages are being freed that will coalesce soon. In case,
1057   * that is happening, add the free page to the tail of the list
1058   * so it's less likely to be used soon and more likely to be merged
1059   * as a higher order page
1060   */
1061 static inline bool
1062 buddy_merge_likely(unsigned long pfn, unsigned long buddy_pfn,
1063                     struct page *page, unsigned int order)
1064 {
1065          unsigned long higher_page_pfn;
1066          struct page *higher_page;
1067
1068          if (order >= MAX_ORDER - 2)
1069                  return false;
1070
1071          higher_page_pfn = buddy_pfn & pfn;
1072          higher_page = page + (higher_page_pfn - pfn);
1073
1074          return find_buddy_page_pfn(higher_page, higher_page_pfn, order + 1,
1075                          NULL) != NULL;
1076 }
Listing 2-83: mm/page_alloc.c: buddy_merge_likely()
```

这里需要注意的关键点是，我们正在检查 order + 1 级别的页，这些页可能会被合并为 order + 2 级别的页（如果 order 级别的页可以合并为 order + 1 级别，我们本应已经将它们合并了）。

实际上，我们是在检查：如果该页的伙伴（buddy）被释放，是否会导致合并为 order + 2 级别的页？我们通过简单地调用 find_buddy_page_pfn() 来检查 order + 1 级别的页，以查看其伙伴是否可用，从而实现这一检查。

<!-- page: 137 -->

[原文提取异常，第137页]
