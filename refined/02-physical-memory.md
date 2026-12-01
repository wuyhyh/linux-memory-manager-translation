<!-- page: 20 -->

<!-- src: P0020-01..P0020-02 -->
# 2 物理内存

<!-- src: P0020-03 -->
物理内存是指系统中至少有一个处理器核心能够以任意地址访问的全部内存。通常，它以 RAM 模块的形式存在，但也可能包括其他形式的随机存取存储器。在本章中，我们将探究内核如何管理、分配这种资源，以及如何对它进行抽象。

<!-- src: P0020-04 -->
物理地址告诉 CPU 到哪里寻找内存中的某一个字节。例如，DRAM 将每个字节存放在某个特定阵列（称为 bank）中的特定行和列；访问该阵列要经过某条特定通道，而该通道连接到安装在某个特定插槽中的 DIMM。物理地址编码了所有这些信息。

<!-- src: P0020-05 -->
在内核中，物理地址使用 `phys_addr_t` 类型，其宽度等于机器字长。例如，在 64 位系统上，它就是一个无符号 64 位整数。

<!-- src: P0020-06 -->
如果我们试图逐字节管理内存，为追踪每个字节而付出的开销就会超过系统中可用内存的容量。这显然不可行，所以我们必须作出折中：把内存划分成较大的集合块，称为页。

<!-- page: 21 -->

<!-- src: P0021-01 -->
某种体系结构的基本页大小，是硬件配置所支持的最小页大小，因此也是内存的基本单位。对于 x86-64，基本页大小为 2¹²，即 4,096 字节；但对于 arm64 和其他体系结构，这个值可能不同。在 Linux 内核中，基本页大小定义为 `PAGE_SIZE` 字节（它依赖于体系结构，因此声明在相应的 `arch/` 头文件中）。

<!-- src: P0021-02 -->
我们还将页按节点和内存区进一步划分。下面看看两者各自是什么意思：

<!-- src: P0021-03 -->
大型服务器可能有不止一个 CPU 插槽：一些内存模块连接到一个 CPU，另一些连接到另一个 CPU，依此类推；不同的远端内存块之间则通过某种速度较慢的互连方式相连。

<!-- src: P0021-04 -->
内存按这种方式布置的系统称为采用非一致性内存访问（Non-Uniform Memory Access，NUMA）内存体系结构。

<!-- src: P0021-05 -->
**注意：**此外，系统中甚至可能存在不与任何 CPU 关联、因而任何核心访问起来都很慢的内存块；也可能存在连接到某个 CPU、与同一 CPU 所连接的其他内存具有局部性，却因自身的其他特性而访问速度较低的内存块。

<!-- src: P0021-06 -->
在现代硬件上，即便是单 CPU 系统，通常也按 NUMA 系统处理，只不过只定义一个拥有全部物理内存的 NUMA 节点。

<!-- src: P0021-07 -->
为了让内核能够考虑这些性质各异的内存块，它将内存划分为物理上连续的域，称为节点。每个物理内存页都属于且只属于一个节点。

<!-- src: P0021-08 -->
在每个节点内部，内存又按照物理地址范围进一步划分为称为内存区（zone）的区域。这样划分，可能是因为该内存范围天然具有某种重要特性，也可能是因为某个内存范围被人为指定用于特定目的。内存区与节点的范围相互重叠。

<!-- src: P0021-09 -->
需要注意的是，在启用了 NUMA 的现代系统中，物理内存分配总是以节点和内存区为参数；即使这些参数可能已由调用栈上层的某个函数自动确定，也是如此。

<!-- src: P0021-10 -->
为了高效地分配内存，内核每次分配的基本页数是 2 的幂；所分配页块的阶（order）就是这个 2 的幂的指数。例如，3 阶分配包含 2³ = 8 个基本页。

每个物理内存基本页都有与之关联的元数据，存储在 `struct page` 对象中；由一个或多个基本页组成的集合块，则由 `struct folio` 对象表示。

<!-- src: P0021-11 -->
为方便起见，我们定义页框号（Page Frame Number，PFN）这一有用的概念：它就是物理地址除以页大小所得的值。换句话说，如果把物理页想象成数组中的元素，PFN 就是该页在数组中的索引。`PFN_PHYS()` 和 `PHYS_PFN()` 用于在两者之间转换。

<!-- page: 22 -->

<!-- src: P0022-01 -->
内存还会进一步划分为页块（page block；其阶由 `pageblock_order` 定义，在 x86-64 上为 9，即 512 页）。页块是能够被赋予迁移类型的最小页集合。迁移类型决定页能否迁移，也就是能否移动位置；它由 `enum migratetype` 描述。稍后我们会进一步讨论。

<!-- src: P0022-02 -->
下面来看图 2-1 中的一个物理内存布局示例。

<!-- src: P0022-03 -->
节点 2（Node 2）

<!-- src: P0022-04 -->
内存区 C（Zone C）

<!-- src: P0022-05 -->
节点 1（Node 1）

<!-- src: P0022-06 -->
页（Page）

<!-- src: P0022-07 -->
页块（Page block）

<!-- src: P0022-08 -->
内存区 B（Zone B）

<!-- src: P0022-09 -->
节点 0（Node 0）

<!-- src: P0022-10 -->
内存区 A（Zone A）

<!-- src: P0022-11 -->
物理地址 0（Physical address 0）

<!-- src: P0022-12 -->
图 2-1：物理内存布局示例

<!-- src: P0022-13 -->
图中的线表示从零开始、一直延伸到系统可用物理内存最大地址的物理内存。

<!-- src: P0022-14 -->
请注意，为简单起见，图中省略了内存空洞，即无法用作普通内存的物理内存块：它们可能是空的、被保留的，或者由设备使用。

<!-- src: P0022-15 -->
每个节点和内存区都将物理地址空间划分为连续的内存块，而内存区与节点的范围相互重叠。每个节点和内存区的边界都与页对齐，因此每个基本页都明确属于某个节点和某个内存区。

<!-- src: P0022-16 -->
![Vector illustrations or tables on PDF page 22](../images/page-0022-vector-snapshot.png)

<!-- page: 23 -->

<!-- src: P0023-01 -->
**注意：**实际上，不同节点和内存区之间也可能相互重叠。例如，如果重叠区域内的内存在各个节点上的访问时间相同，就可能出现这种情况。不过，为简洁起见，以下假定这些范围彼此不重叠。

<!-- src: P0023-02 -->
## 2.1 `struct page`

<!-- src: P0023-03 -->
为了管理内存页，我们必须保存它们的元数据：标识页具有哪些特性的标志、用来判断能否释放该页的引用计数，以及大量因页的用途而异的其他元数据。

<!-- src: P0023-04 -->
**注意：**为了避免把事情弄得过于复杂，本书不会涵盖内核配置与平台的每一种组合，而是聚焦于配置合理的现代 64 位小端体系结构。这听起来或许像是离经叛道，但如果试图面面俱到，本书就会难以阅读，至于我还能否保持理智，也就不得而知了。

<!-- src: P0023-05 -->
封装这些数据的数据类型是 `struct page`。在现代 64 位系统上，它包含：

<!-- src: P0023-06 -->
- `flags` 字段：指定页的属性，另外还编码内存区信息，并可选地编码节点信息（在某些配置选项下，它还可以编码“section”信息；这一点目前不在讨论范围内）。内存区和节点信息通过 `set_page_zone()` 与 `set_page_node()` 设置，通过 `page_zonenum()` 与 `page_to_nid()` 访问。

<!-- src: P0023-07 -->
- 一个 40 字节的元数据联合体（union）：由一系列数据结构共用，其具体形式取决于页的用途。它按页类型保存相关元数据；如果页用作“slab”页（详见 slab 章节），则整个 `struct page` 会被转换为 `struct slab` 对象。`struct slab` 与它共用 `flags`、`_refcount` 和 `memcg_data` 字段，但会覆写元数据联合体及 `_mapcount`/`page_type` 字段。

<!-- src: P0023-08 -->
- 如果不是 slab 页，则有一个联合体：其中或者是 `_mapcount` 变量，用来在该页可映射到用户态时统计页表映射数量（应通过 `page_mapcount()` 访问）；或者是 `page_type` 字段，用来提供关于页类型的更多细节。

<!-- src: P0023-09 -->
- 引用计数字段 `_refcount`：用于判断是否能够释放该页（应通过 `page_ref_count()` 访问），通常由 `get_page()` 增加，由 `put_page()` 减少。

<!-- src: P0023-10 -->
- `memcg_data` 字段：用于保存与内存 cgroup 有关的数据，通常是指向某个 cgroup 数据结构的指针。

<!-- src: P0023-11 -->
因此，在现代 x86-64 系统上，这个结构体总计 64 字节（这通常也是一条 L1 缓存行的大小），而且通常以一种使其在内存中连续访问的方式布局，所以能够非常高效地访问 `struct page` 对象。

<!-- src: P0023-12; continues: P0024-01 -->
每个 `struct page` 表示内核（通常也是系统）所支持的最小页大小（例如，在 x86-64 上为 4 KiB）。不过，物理上连续的页可以组合在一起，形成复合页；

<!-- page: 24 -->

<!-- src: P0024-01; continuation-of: P0023-12 -->
这些页作为一个内存块分配。为协调“每个 `struct page` 代表一个基本页”与“多个基本页可以组成复合页”这两点，我们将复合页的第一个 `struct page` 指定为头页，其余的指定为尾页。

<!-- src: P0024-02 -->
复合页包含的基本页数总是 2 的幂，即 2^order，并称为“N 阶页”。例如，0 阶页大小为 2⁰ = 1 个基本页，1 阶页为 2¹ = 2 个基本页，2 阶页为 2² = 4 个基本页，依此类推。

<!-- src: P0024-03 -->
更容易引起混淆的是，我们还可以分配并非复合页的高阶页。在这种情况下，假定该页的所有者自己知道哪个 `struct page` 代表这个高阶页。要获得复合页，必须设置 `__GFP_COMP` 标志（稍后将详细讨论 GFP 标志）。

<!-- src: P0024-04 -->
这里的术语容易混淆：高阶页和基本页都被简单地称为“页”。一个实用的判断准则是，除非明确限定为“复合”页或“N 阶”页，否则通常可以认为“页”指基本大小的页；尤其当它作为计量单位出现时，例如“137 页”。

<!-- src: P0024-05 -->
总体而言，`struct page` 的设计理念是尽可能有效地利用每个对象占用的空间，把可用空间充分挖掘出来。因此，它大量使用联合体，让结构体内同一偏移位置承担不同用途；前面提到的将 `struct page` 转换为 `struct slab` 也是如此（这一对象用于 slab 分配，详见 slab 章节）。

<!-- src: P0024-06 -->
过去，当代码引用一个 `struct page` 时（例如把它作为函数参数），无法保证它不是尾页。直到最近，解决办法始终是调用 `compound_head()`：如果传入的确实是尾页，就用相应的头页替换它。

<!-- src: P0024-07 -->
不过，内核后来采取了一种颇为合理的做法：明确表明这些参数不是尾页，从而消除这种不确定性。为此，它使用 `struct folio` 类型。这个类型与 `struct page` 一一对应，但始终表示非复合页或头页。随着接口逐步更新，辅助函数可以简化这一过渡；目前 `struct folio` 还在顶层使用一个与 `struct page` 共享的联合体，因此两者之间的转换非常容易。稍后会进一步讨论。

<!-- src: P0024-08 -->
删去与现代 x86-64 系统无关的字段后，定义如下，见清单 2-1。

<!-- src: P0024-09; exact source code -->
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

<!-- src: P0025-01; exact source code and source caption -->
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

清单 2-1：`include/linux/mm_types.h` 中 `struct page` 的定义。

<!-- src: P0025-02 -->
宏 `_struct_page_alignment` 规定：如果设置了 `CONFIG_HAVE_ALIGNED_STRUCT_PAGE`（现代系统通常会设置），`struct page` 应按系统机器字长的两倍对齐，例如在 64 位系统上按 16 字节对齐。这样，SLUB 分配器便能以这一宽度执行原子操作，从而获得更好的性能。不过，在 x86-64 和 arm64 上，这最终应当没有影响，因为两者的 `struct page` 都是一条缓存行的大小，即 64 字节，如清单 2-2 所示。

<!-- src: P0025-03; exact source code and source caption -->
```text
66  #ifdef CONFIG_HAVE_ALIGNED_STRUCT_PAGE
67  #define _struct_page_alignment  __aligned(2 * sizeof(unsigned long))
68  #else
69  #define _struct_page_alignment
70  #endif
Listing 2-2: include/linux/mm_types.h: _struct_page_alignment
```

清单 2-2：`include/linux/mm_types.h` 中的 `_struct_page_alignment`。

<!-- src: P0025-04 -->
其图形表示见图 2-2。图左侧的数字表示字节偏移；竖向的分隔表示联合体中的不同成员，或表示该结构体被转换为另一种类型。

<!-- src: P0025-05 -->
![Vector illustrations or tables on PDF page 25](../images/page-0025-vector-snapshot.png)

<!-- page: 26 -->

<!-- src: P0026-01; figure labels copied exactly -->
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

<!-- src: P0026-02 -->
（元数据联合体）

<!-- src: P0026-03; figure labels copied exactly -->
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

<!-- src: P0026-04 -->
图中三类页：可映射到用户态的页（Userspace mappable）、内核非 slab 页（Kernel non-slab page）、slab 页（Slab page）。图中的 `flags`、元数据联合体、`struct slab` 字段、`_mapcount`、`page_type`、`_refcount` 和 `memcg_data` 均沿用原有技术标识符。

<!-- src: P0026-05 -->
图 2-2：典型 64 位体系结构上的 `struct page` 布局

<!-- src: P0026-06 -->
### 2.1.1 元数据

<!-- src: P0026-07 -->
#### 2.1.1.1 匿名页／页缓存页

如果某个页是作为简单的“匿名”页分配的（即它不与文件关联，也不用于任何需要更多元数据的特殊用途），或者它属于页缓存（即包含某个内存映射文件的数据，不论该文件是被显式映射进来，还是被自动缓存；详见后面的相关章节），那么所使用的元数据联合体如清单 2-3 所示。

<!-- src: P0026-08; exact source code -->
```text
82                  struct {        /* Page cache and anonymous pages */
83                            /**
84                           * @lru: Pageout list, eg. active_list protected by
85                           * lruvec->lru_lock.  Sometimes used as a generic list
```

<!-- src: P0026-09 -->
![Vector illustrations or tables on PDF page 26](../images/page-0026-vector-snapshot.png)

<!-- page: 27 -->

<!-- src: P0027-01; exact source code and source caption -->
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

清单 2-3：`include/linux/mm_types.h` 中匿名页／页缓存页的元数据联合体结构。

<!-- src: P0027-02 -->
### 它由以下字段组成：

<!-- src: P0027-03 -->
- `lru`／`mlock_count`：一个联合体。其中一种形式是链表头字段 `lru`，用于把页连接到一条可能按最近最少使用（Least Recently Used，LRU）顺序维护的链表；另一种形式用于页自身保存 LRU 链表元数据的情况，此时字段为 `mlock_count`，记录这块内存被 `mlock()` 锁定的次数。

<!-- src: P0027-04; continues: P0028-01 -->
- `mapping`：这个字段的类型和名称颇具误导性。如果该页属于页缓存，它确实会如人们预期的那样指向页缓存专用的 `struct address_space` 映射字段；不过，该指针的低两位留给标志使用。如果只设置了 `PAGE_MAPPING_ANON` 标志，它转而指向一个 `struct anon_vma` 对象（详见后面的相关章节）。如果该页不在 LRU 链表上（称为“非 LRU 页”），它可能设置 `PAGE_MAPPING_MOVABLE` 标志；此时 `mapping` 指向一个 `struct movable_operations` 对象。最后，如果标志被设为 `PAGE_MAPPING_KSM`（前两个标志的组合），它就指向一个私有的

<!-- page: 28 -->

<!-- src: P0028-01; continuation-of: P0027-04 -->
KSM 数据结构。KSM 是 Kernel Samepage Merging（内核同页合并），它使内存页能够去重，通常用于虚拟机。这一切确实相当令人困惑！

<!-- src: P0028-02 -->
- `index`：如果该页位于页缓存（或交换缓存）中，这个字段表示该页在所映射文件中的偏移。

<!-- src: P0028-03 -->
- `private`：保存私有数据的字段；拥有该页的文件系统可以将它用于自身的目的（更多细节见关于 `PG_private` 的说明）。

<!-- src: P0028-04 -->
**注意：**链表头（list head）是一种结构，含有指向双向环形链表中前一节点和后一节点的指针。它的实现颇为巧妙：将链表节点放在其他结构体内部，并利用在编译时就已知的、该链表项相对于结构体起始位置的偏移，取回节点所在结构体的内容。具体实现见 `include/linux/list.h`。

<!-- src: P0028-05 -->
图 2-3 以图形形式展示了这一结构。

<!-- src: P0028-06; exact figure labels -->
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

<!-- src: P0028-07 -->
图中类别：匿名页（Anonymous page）、页缓存（Page cache）。

<!-- src: P0028-08 -->
图 2-3：匿名页／页缓存页的元数据联合体结构

<!-- src: P0028-09 -->
![Vector illustrations or tables on PDF page 28](../images/page-0028-vector-snapshot.png)

<!-- page: 29 -->

<!-- src: P0029-01 -->
#### 2.1.1.2 尾页

尾页的元数据以一种稍欠清晰的方式表示：如下列结构体所示，两个联合体包含彼此重叠的信息，见清单 2-4。

<!-- src: P0029-02; exact source code and source caption -->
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

清单 2-4：`include/linux/mm_types.h` 中尾页元数据的联合体结构。

<!-- src: P0029-03 -->
每个尾页都设置了 `compound_head` 字段。它指向头页，而且最低位也会置位（`PageTail()` 正是利用这一点识别尾页）。该字段由 `set_compound_head()` 设置，见清单 2-5。

<!-- src: P0029-04; exact source code and source caption -->
```text
806  static __always_inline void set_compound_head(struct page *page, struct page *
head)
807  {
808          WRITE_ONCE(page->compound_head, (unsigned long)head + 1);
809  }
Listing 2-5: include/linux/page-flags.h: set_compound_head()
```

清单 2-5：`include/linux/page-flags.h` 中的 `set_compound_head()`。

<!-- src: P0029-05 -->
相应的调用链是 `prep_compound_page()` 调用 `prep_compound_tail()`，见清单 2-6。

<!-- src: P0029-06; exact source code and source caption -->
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

清单 2-6：`mm/page_alloc.c` 中的 `prep_compound_tail()`。

<!-- page: 30 -->

<!-- src: P0030-01 -->
请注意，这里将 `mapping` 字段设为已知的“毒化”值 `TAIL_MAPPING`，用来标记这些页是尾页，以便在调试时更容易识别。

<!-- src: P0030-02 -->
第一个尾页还保存了关于复合页的其他信息。既然页只要包含不止一个最小大小的页就属于复合页，我们就可以确定它至少有一个尾页，可供存放这些信息。

<!-- src: P0030-03; source extraction mixes prose and code -->
我们在 `prep_compound_head()` 中设置这些附加数据；它同样由 `prep_compound_page()` 调用，并设置 `compound_dtor`、`compound_order`、`compound_mapcount`、`compound_pincount` 和 `compound_nr` 字段，如清单 2-7 所示。

```text
793  static void prep_compound_head(struct page *page, unsigned int order)
794  {
795          set_compound_page_dtor(page, COMPOUND_PAGE_DTOR);
796          set_compound_order(page, order);
797          atomic_set(compound_mapcount_ptr(page), -1);
798          atomic_set(compound_pincount_ptr(page), 0);
799  }
Listing 2-7: mm/page_alloc.c: prep_compound_head()
```

清单 2-7：`mm/page_alloc.c` 中的 `prep_compound_head()`。

<!-- src: P0030-04 -->
请注意，我们将 `mapcount` 字段的初始值设为 -1，表示尚未建立任何映射。清单 2-8 展示了这里引用的设置函数和获取函数。

<!-- src: P0030-05; exact source code and source caption -->
```text
891  static inline void set_compound_page_dtor(struct page *page,
892                  enum compound_dtor_id compound_dtor)
893  {
894          VM_BUG_ON_PAGE(compound_dtor >= NR_COMPOUND_DTORS, page);
895          page[1].compound_dtor = compound_dtor;
896  }
Listing 2-8: include/linux/mm.h: set_compound_page_dtor()
```

清单 2-8：`include/linux/mm.h` 中的 `set_compound_page_dtor()`。

<!-- src: P0030-06 -->
复合页的阶由 `set_compound_order()` 设置，如清单 2-9 所示。

<!-- src: P0030-07; exact source code and source caption -->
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

清单 2-9：`include/linux/mm.h` 中的 `set_compound_order()`。

<!-- src: P0030-08 -->
我们通过 `compound_mapcount_ptr()` 取得复合页的映射计数，如清单 2-10 所示。

<!-- src: P0030-09; exact source code continues on next PDF page -->
```text
309  static inline atomic_t *compound_mapcount_ptr(struct page *page)
```

<!-- page: 31 -->

<!-- src: P0031-01; exact continuation of Listing 2-10 -->
```text
310  {
311          return &page[1].compound_mapcount;
312  }
Listing 2-10: include/linux/mm_types.h: compound_mapcount_ptr()
```

清单 2-10：`include/linux/mm_types.h` 中的 `compound_mapcount_ptr()`。

<!-- src: P0031-02 -->
最后，我们通过 `compound_pincount_ptr()` 取得复合页的 pin 计数，见清单 2-11。

<!-- src: P0031-03; exact source code and source caption -->
```text
314  static inline atomic_t *compound_pincount_ptr(struct page *page)
315  {
316          return &page[1].compound_pincount;
317  }
Listing 2-11: include/linux/mm_types.h: compound_pincount_ptr()
```

清单 2-11：`include/linux/mm_types.h` 中的 `compound_pincount_ptr()`。

<!-- src: P0031-04 -->
这里所说的阶决定了组合在一起的页数：一个复合页所含基本页的数量等于 2^order。页数取 2 的幂，使我们能够使用伙伴分配器高效地分配内存（后文会详细介绍）。最大阶等于 `MAX_ORDER - 1`（通常为 10，即 2¹⁰ = 1024 页；在 x86-64 上相当于 4 MiB）。

<!-- src: P0031-05 -->
可以看到，所设置的每个字段相对于头页都偏移了 1 个页位置；这证实了这些数据保存在第一个尾页中。

<!-- src: P0031-06 -->
清单 2-12 展示了 `prep_compound_page()` 如何调用这些函数。

<!-- src: P0031-07; exact source code and source caption -->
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

清单 2-12：`mm/page_alloc.c` 中的 `prep_compound_page()`。

<!-- src: P0031-08 -->
这里，`__SetPageHead()` 先设置一个标志，表明该页是头页，然后才调用上文考察过的函数。这些页标志操作由宏生成，例如 `__SETPAGEFLAG()`；最终，它们会设置 `struct page` 对象中的 `flags` 字段。

<!-- src: P0031-09 -->
`deferred_list` 字段由透明大页逻辑使用（详见后面的相关章节），用于保存组成大页、等待延后处理的各个页；通常通过 `page_deferred_list()` 访问它。

<!-- src: P0031-10 -->
大页（即大小超过系统支持的最小页大小的页）必须是复合页，因此我们知道它至少有两个尾页，也就可以安全地引用第二个尾页，如清单 2-13 所示。

<!-- page: 32 -->

<!-- src: P0032-01; exact source code and source caption -->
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

清单 2-13：`include/linux/huge_mm.h` 中的 `page_deferred_list()`。

<!-- src: P0032-02 -->
图 2-4 以图形形式展示了这一结构。

<!-- src: P0032-03; exact figure labels -->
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

<!-- src: P0032-04 -->
图中类别：第一个尾页（First tail page）、第二个尾页（如果是大页；Second tail page (if huge)）、其余所有尾页（All other tail pages）。

<!-- src: P0032-05 -->
图 2-4：尾页元数据联合体的字段

<!-- src: P0032-06 -->
下面逐一查看各字段的用途：

<!-- src: P0032-07 -->
- `compound_head`：指向复合页头页的指针，其高位被置位（例如，如果头页位于 `0xf00ba100`，该字段的值就会是 `0xf00ba101`，因此需要屏蔽最低位）。对于接收 `struct page` 参数的函数，一项常见工作是检查该页是否实际上为尾页；若是，就取得它的头页。这可通过 `compound_head()` 宏完成（稍后详述）。此字段使我们能够通过 `PageTail()` 判断某页是否为尾页，或者更一般地，通过 `PageCompound()` 判断它是否为复合页。

<!-- src: P0032-08 -->
![Vector illustrations or tables on PDF page 32](../images/page-0032-vector-snapshot.png)

<!-- page: 33 -->

<!-- src: P0033-01 -->
- `compound_dtor`：决定复合页的析构函数，也就是释放该页时要调用的函数。其值为 `enum compound_dtor_id` 的一个成员（见清单 2-14）；该值用作 `compound_page_dtors` 数组（见清单 2-15）的索引，以便 `destroy_large_folio()` 调用相应的析构函数。

<!-- src: P0033-02..P0033-03; extracted code comment joined deterministically -->
```text
877  /* Keep the enum in sync with compound_page_dtors array in mm/page_alloc.c
*/
```

<!-- src: P0033-04; exact source code and source caption -->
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

清单 2-14：`include/linux/mm.h` 中的 `enum compound_dtor_id`。

<!-- src: P0033-05 -->
清单 2-15 展示了复合页析构函数数组。

<!-- src: P0033-06; exact source code and source caption -->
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

清单 2-15：`mm/page_alloc.c` 中的 `compound_page_dtors[]`。

<!-- src: P0033-07 -->
- `compound_order`：如前所述，定义页（可能是复合页）的阶，以 2 的幂表示。1 阶页大小为 2¹ = 2 个基本页（例如，在 x86-64 上为 8 KiB），2 阶页大小为 2² = 4 个基本页，依此类推。

<!-- src: P0033-08 -->
- `compound_mapcount`：记录整个复合页被映射进虚拟内存的次数。如果该页是复合页，这个计数就取代组成它的各个 `struct page` 中的 `_mapcount` 字段；`compound_mapcount()`、`folio_entire_mapcount()` 以及 `page_mapcount()` 等函数会改用它。

<!-- src: P0033-09; continues: P0034-01 -->
- `compound_pincount`：当复合页属于用户内存，而且这些页被“固定”在原位时（也就是使它们不能

<!-- page: 34 -->

<!-- src: P0034-01; continuation-of: P0033-09 -->
移动或被换出；后文会进一步讨论用户页和固定操作），这个字段用于精确记录整个复合页被固定的次数。

<!-- src: P0034-02 -->
- `compound_nr`：为方便起见而在 64 位体系结构中增加的字段，等于 2^compound_order，也就是这个复合页占用的基本页数量。

<!-- src: P0034-03 -->
- `deferred_list`：如前所述，它用于透明大页功能；详见后面的相关章节。

<!-- src: P0034-04 -->
#### 2.1.1.3 页表页

页表（详见后面的相关章节）需要用锁来同步修改。通常，在页表的最低两级（称为“PTE”和“PMD”；下一章会详细解释它们的含义）将锁“拆分”是高效的做法，这样每个单独的页都有自己的锁。此外，还有一些与大页和特定体系结构有关的元数据；对于正在使用的 `struct page` 而言，把这些元数据放进它基本上“空闲”的存储空间很方便。其结构见清单 2-16。

<!-- src: P0034-05 -->
**注意：**与前面列出的 `struct page` 代码一样，这里假定未设置 `ALLOC_SPLIT_PTLOCKS`。现代 64 位体系结构通常就是如此，因为是否设置这个参数取决于自旋锁的大小是否超过一个 `unsigned long` 所占的字节数；除非配置了锁调试，否则不会超过。

<!-- src: P0034-06; exact source code and source caption -->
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

清单 2-16：`include/linux/mm_types.h` 中页表元数据的联合体结构。

<!-- src: P0034-07 -->
请注意，这个结构体中的填充字段确保 `compound_head` 中的尾页标志位为零，因此 `PageTail()` 会返回 false。此外，由于它不是尾页，还留出了空间来确保页缓存结构中的 `mapping` 字段为空（可以看到，各种元数据联合体结构都竭力保证这一点：除正在使用的字段外，`struct page` 的其余部分都会清零）。同样，匿名页／页缓存条目中 `mapping` 所在的位置也保持为零，以免把这个页误认为匿名页或页缓存页。

<!-- page: 35 -->

<!-- src: P0035-01 -->
逐个来看这些字段：

<!-- src: P0035-02 -->
- `pmd_huge_pte`：透明大页功能使用这个字段（详见后面的相关章节），将可能是大页的 PMD 与底层作为回退方案的 PTE 联系起来。它的类型为 `pgtable_t`；在 x86-64 和 arm64 上，该类型被定义为 `struct page*` 的别名。如果设置了 `USE_SPLIT_PMD_PTLOCKS`（通常如此，见下文），`pmd_huge_pte()` 就会引用该字段。

<!-- src: P0035-03 -->
- `pt_mm`：x86 体系结构使用这个字段，保存一个从 PGD 页表指向对应 `struct mm_struct` 的指针（后文详述）。

<!-- src: P0035-04 -->
- `pt_frag_refcount`：这是 PowerPC 特有的字段（为简洁起见，本书只考察 x86-64）。

<!-- src: P0035-05 -->
- `ptl`：设置了 `USE_SPLIT_PTE_PTLOCKS` 时，这把锁用于 PTE 页表。设置该选项的条件是：`CONFIG_NR_CPUS` 定义的最大核心数（通常默认至少为 64）大于或等于 `CONFIG_SPLIT_PTLOCK_CPUS`（通常默认为 4），所以几乎所有现代系统都满足这一条件。设置了 `USE_SPLIT_PMD_PTLOCKS` 时，这把锁也用于 PMD 页表；该选项要求同时设置 `USE_SPLIT_PTE_PTLOCKS` 和 `CONFIG_ARCH_ENABLE_SPLIT_PMD_PTLOCK`，通常也会满足。否则就使用一把共享锁。

<!-- src: P0035-06 -->
图 2-5 以图形形式展示了这一结构。

<!-- src: P0035-07; figure text copied exactly -->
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

<!-- src: P0035-08 -->
图中类别：x86-64、PowerPC、其他体系结构（Other architectures）。

<!-- src: P0035-09 -->
图 2-5：页表元数据联合体结构

<!-- src: P0035-10 -->
![Vector illustrations or tables on PDF page 35](../images/page-0035-vector-snapshot.png)

<!-- page: 36 -->

<!-- src: P0036-01 -->
#### 2.1.1.4 其他元数据

`struct page` 的元数据联合体还包含其他一些结构体。它们的用途非常专门，与物理内存分配器的核心功能关系较小，因此我不会详细讨论；不过，为求完整，我们还是逐一看看。首先是清单 2-17 所示的 `page_pool` 元数据联合体结构。

<!-- src: P0036-02; exact source code and source caption -->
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

清单 2-17：`include/linux/mm_types.h` 中的 `page_pool` 元数据联合体结构。

<!-- src: P0036-03 -->
图 2-6 以图形形式展示了 `page_pool` 元数据联合体结构。

<!-- src: P0036-04 -->
![Vector illustrations or tables on PDF page 36](../images/page-0036-vector-snapshot.png)

<!-- page: 37 -->

<!-- src: P0037-01; figure text copied exactly -->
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

<!-- src: P0037-02 -->
图中类别：32 位体系结构（32-bit architecture）、64 位体系结构（64-bit architecture）。

<!-- src: P0037-03 -->
图 2-6：`page_pool` 元数据联合体结构

<!-- src: P0037-04 -->
请注意，`pp_magic` 的低位保持为零，以确保 `PageTail()` 不会误将该页识别为复合页的尾页；同样，`mapping` 所在偏移处也保持为零，以免该页被意外误认为页缓存条目。

<!-- src: P0037-05 -->
清单 2-18 展示了 `ZONE_DEVICE` 元数据联合体结构。

<!-- src: P0037-06; exact source code continues on next PDF page -->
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

<!-- src: P0037-07 -->
![Vector illustrations or tables on PDF page 37](../images/page-0037-vector-snapshot.png)

<!-- page: 38 -->

<!-- src: P0038-01; exact continuation and source caption -->
```text
180                           * pmem backed DAX files are mapped.
181                              */
182                    };
Listing 2-18: include/linux/mm_types.h: ZONE_DEVICE metadata union struct
```

清单 2-18：`include/linux/mm_types.h` 中的 `ZONE_DEVICE` 元数据联合体结构。

<!-- src: P0038-02 -->
图 2-7 以图形形式展示了 `ZONE_DEVICE` 元数据联合体结构。

<!-- src: P0038-03; figure text copied exactly -->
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

<!-- src: P0038-04 -->
图 2-7：`ZONE_DEVICE` 元数据联合体结构

<!-- src: P0038-05 -->
这个结构体定义了上方两个参数（再次注意，`pgmap` 指针的对齐会确保其低位为零，以免误判页的类型）；下方三个参数则借用了匿名页／页缓存页的元数据联合体结构中的字段。

<!-- src: P0038-06 -->
#### 2.1.1.5 RCU 头

最后，元数据联合体还包含一个 Read, Copy, Update（RCU）数据结构 `struct rcu_head`，用于高效释放 slab 分配器中的页。这看起来没有必要，因为 `struct slab` 已单独声明了这个字段，并与 `struct page` 对象共用相同的位。

<!-- src: P0038-07 -->
![Vector illustrations or tables on PDF page 38](../images/page-0038-vector-snapshot.png)

<!-- page: 39 -->

<!-- src: P0039-01 -->
### 2.1.2 `struct slab`

<!-- src: P0039-02 -->
`struct slab` 对象与 `struct page` 分开声明，并不属于后者的元数据联合体；不过，两者可以相互转换：通过 `page_slab()` 将页转换为 slab，再通过 `slab_page()` 转换回来。因此，尽管它单独维护在另一个数据结构中，实际上仍相当于元数据联合体的一个成员，如图 2-2 所示。

<!-- src: P0039-03 -->
这个对象用于跟踪内核 slab 分配器在该页中缓存待分配对象时的相关状态；详见后面的相关章节。

<!-- src: P0039-04 -->
我不会在这里过多讨论每个字段的具体含义，因为在 slab 章节详细讨论更为合适。不过，简要地说，三种不同的 slab 分配器（SLAB、SLUB 和 SLOB）通常共用以下字段：

<!-- src: P0039-05 -->
- `slab_list`：一个双向链表节点，使 slab 页能够按照所用 slab 算法认为合适的方式放入空闲链表。该字段的对齐保证最低位为零，因此 `PageTail()` 不会误把它识别为尾页。

<!-- src: P0039-06 -->
- `rcu_head`：这是允许 `struct slab` 对象使用 Read, Copy, Update（RCU）的基础数据结构。有关具体机制，我会在 slab 章节进一步详细介绍。与 `slab_list` 一样，对齐也保证它不会被误认为尾页。

<!-- src: P0039-07 -->
- `slab_cache`：这个特定 slab 所属的 slab 缓存对象。请注意，它与匿名页／页缓存页的 `mapping` 字段占据同一位置，所以这里依赖对齐，确保低位不会被错误置位，进而误将该页标记为匿名页或可移动页。

<!-- src: P0039-08 -->
清单 2-19 展示了 `struct slab` 数据结构。

<!-- src: P0039-09; exact code, continues on next PDF page -->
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

<!-- src: P0040-01; exact continuation and source caption -->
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

清单 2-19：`mm/slab.h` 中的 `struct slab`。

<!-- src: P0040-02 -->
系统可以使用不同的 slab 分配器，结构体的内容会随所选分配器而变化；如果选择 SLUB，它还取决于是否设置了 `CONFIG_SLUB_CPU_PARTIAL` 配置选项。

<!-- src: P0040-03 -->
下面依次考察每一类 slab 分配器。

<!-- page: 41 -->

<!-- src: P0041-01 -->
#### 2.1.2.1 SLAB 分配器

<!-- src: P0041-02; exact figure text -->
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

<!-- src: P0041-03 -->
图中类别：活动的 slab 页（Active slab page）、由 RCU 释放的 slab 页（RCU freeing slab page）。

<!-- src: P0041-04; extracted caption was fenced -->
图 2-8：`CONFIG_SLAB` 下的 `struct slab`

<!-- src: P0041-05 -->
不同分配器的字段各有细微差别。下面考察 SLAB 分配器特有的字段（遗憾的是，slab 分配本身不在本书的讨论范围内）：

<!-- src: P0041-06 -->
- `freelist`：由空闲对象索引构成的先进先出（First In-First Out，FIFO）队列；这些索引用于访问 `s_mem`。

<!-- src: P0041-07 -->
- `s_mem`：由 slab 对象构成的连续数组，`freelist` 中的索引指向其中的元素。

<!-- src: P0041-08 -->
- `active`：正在使用的 slab 对象数量，也就是从这个页中分配出去的对象数量。

<!-- src: P0041-09 -->
![Vector illustrations or tables on PDF page 41](../images/page-0041-vector-snapshot.png)

<!-- page: 42 -->

<!-- src: P0042-01 -->
#### 2.1.2.2 SLUB 分配器

<!-- src: P0042-02; exact figure text -->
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

<!-- src: P0042-03 -->
图中类别：活动的 slab 页（Active slab page）、活动的每 CPU 部分缓存（Active, per-CPU partial caches）、由 RCU 释放的 slab 页（RCU freeing slab page）。

<!-- src: P0042-04; extracted caption was fenced -->
图 2-9：`CONFIG_SLUB` 下的 `struct slab`

<!-- src: P0042-05 -->
请注意，图中“活动的每 CPU 部分缓存”相关字段，只有设置了 `CONFIG_SLUB_CPU_PARTIAL` 配置选项才会启用。

<!-- src: P0042-06 -->
下面简要考察各个 SLUB 特有字段：

<!-- src: P0042-07 -->
- `next`：（仅当设置 `CONFIG_SLUB_CPU_PARTIAL` 时）如果当前 slab 对象只代表整个缓存的一部分，它就指向下一个 slab。

<!-- src: P0042-08 -->
- `slabs`：（仅当设置 `CONFIG_SLUB_CPU_PARTIAL` 时）这个特定缓存中的 slab 数量。

<!-- src: P0042-09 -->
- `freelist`：可以线程安全地访问的空闲对象链表。

<!-- src: P0042-10 -->
- `counters`：由 `inuse`、`objects` 和 `frozen` 位字段组成；同时提供 `counters` 变量，是为了方便一次性复制所有这些字段。

<!-- src: P0042-11 -->
![Vector illustrations or tables on PDF page 42](../images/page-0042-vector-snapshot.png)

<!-- page: 43 -->

<!-- src: P0043-01 -->
#### 2.1.2.3 SLOB 分配器

<!-- src: P0043-02; exact figure text and source caption -->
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

图 2-10：`CONFIG_SLOB` 下的 `struct slab`

<!-- src: P0043-03 -->
下面简要考察 SLOB 特有的字段：

<!-- src: P0043-04; source bullet misclassified as code -->
- `freelist`：指向第一个空闲的 `struct slob_block` 的指针。

<!-- src: P0043-05 -->
- `units`：如果为正值，表示这个块的大小；如果为负值，表示下一个块的偏移。

<!-- src: P0043-06 -->
### 2.1.3 页标志

<!-- src: P0043-07 -->
描述页属性的页标志保存在 `struct page` 的三个不同字段中：

<!-- src: P0043-08 -->
![Vector illustrations or tables on PDF page 43](../images/page-0043-vector-snapshot.png)

<!-- page: 44 -->

<!-- src: P0044-01 -->
- `struct page->flags`：这个字段用于表示大量不同的标志；每个标志都在 `enum pageflags` 中定义。基本标志有 28 个，此外还有复用这些标志位的其他标志。

<!-- src: P0044-02 -->
- `struct page->page_type`：这个字段为非 slab、不可映射到用户态的页定义额外字段。这些字段声明为预处理器宏，但仍沿用标志字段的 `PG_` 前缀。

<!-- src: P0044-03 -->
- `struct page->mapping`：这个字段的低两位可以设置为 `PAGE_MAPPING_ANON`、`PAGE_MAPPING_MOVABLE`，或两者的组合 `PAGE_MAPPING_KSM`。它们分别表明该页是匿名页、可移动页，或属于 Kernel Samepage Merging（KSM）功能。显然，这些标志使用 `PAGE_MAPPING_` 前缀。

<!-- src: P0044-04 -->
绝大多数页标志及相关函数都定义在 `include/linux/page-flags.h` 头文件中。访问标志时使用形如 `xxxPageyyy` 的测试、设置和清除函数。大多数函数由宏生成；少数需要特殊处理的函数则由人工声明。无论如何，它们都遵循相同的命名约定：

<!-- src: P0044-05 -->
- `Pagexxx()`：布尔函数，仅测试标志是否已设置。

<!-- src: P0044-06 -->
- `SetPagexxx()`：设置标志，并保证以原子方式完成。

<!-- src: P0044-07 -->
- `__SetPagexxx()`：设置标志，但不保证原子性。

<!-- src: P0044-08 -->
- `TestSetPagexxx()`：设置标志，并以布尔值返回它此前的状态；保证整个操作以原子方式完成。

<!-- src: P0044-09 -->
- `ClearPagexxx()`：清除标志，并保证以原子方式完成。

<!-- src: P0044-10 -->
- `__ClearPagexxx()`：清除标志，但不保证原子性。

<!-- src: P0044-11 -->
- `TestClearPagexxx()`：清除标志，并以布尔值返回它此前的状态；保证整个操作以原子方式完成。

<!-- src: P0044-12 -->
在大多数情况下，标志还指定一种策略：该策略会对页作检查，并可能改变实际访问其标志的是哪一个页：

<!-- src: P0044-13 -->
- `PF_POISONED_CHECK`：通过 `PagePoisoned()` 检查 `flags` 字段是否被设置为某个已知的“毒化”值；该值意味着标志无效。下面所有策略除各自的检查外，都必须执行这项检查。

<!-- src: P0044-14 -->
- `PF_ANY`：可用于任何页，不论它是复合页、头页还是尾页。

<!-- src: P0044-15 -->
- `PF_HEAD`：如果该页是复合页，就通过 `compound_head()` 将其转换为头页；否则不作改变。

<!-- src: P0044-16 -->
- `PF_ONLY_HEAD`：始终检查并确保该页不是尾页。

<!-- src: P0044-17 -->
- `PF_NO_TAIL`：仅在设置或清除标志时检查并确保该页不是尾页。

<!-- src: P0044-18 -->
- `PF_NO_COMPOUND`：仅在设置或清除标志时检查并确保该页不是复合页。

<!-- page: 45 -->

<!-- src: P0045-01 -->
- `PF_SECOND`：始终检查并确保该页是头页，但访问第二个页，也就是第一个尾页上的标志。

<!-- src: P0045-02 -->
请注意，这些检查通过 `VM_BUG_ON_PGFLAGS()` 执行；只有配置了 `CONFIG_DEBUG_VM_PGTABLE`，它在运行时才会产生有意义的效果。

<!-- src: P0045-03 -->
表 2-1 列出了全部可用的页标志辅助函数。

<!-- page: 46 -->

<!-- src: P0046-01 -->
**表 2-1：页标志辅助函数**

<!-- src: P0046-02 -->
**列名：**测试（Test）　设置（Set）　清除（Clear）　策略（Policy）　标志（Flag）

<!-- src: P0046-03; exact source table -->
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

<!-- src: P0046-04 -->
**图例：**

<!-- src: P0046-05 -->
![Vector illustrations or tables on PDF page 46](../images/page-0046-vector-snapshot.png)

<!-- page: 47 -->

<!-- src: P0047-01 -->
- 无符号：表示标志保存在 `struct page->flags` 中，且函数由宏生成。

<!-- src: P0047-02 -->
- `∗`：表示标志保存在 `struct page->page_type` 中，且函数由宏生成。

<!-- src: P0047-03 -->
- `∗∗`：表示函数对应的是 `struct page->flags` 中的标志，但函数由人工实现，而非由宏生成。

<!-- src: P0047-04 -->
- `†`：表示标志保存在 `struct page->mapping` 中，且函数由人工实现，而非由宏生成。

<!-- src: P0047-05 -->
- `‡`：表示函数由人工实现，并无对应的标志，但遵循相同的命名约定。

<!-- src: P0047-06 -->
- `←`：表示该标志复用已有标志，而不是分配给它独立的位。

<!-- src: P0047-07 -->
`enum pageflags` 中的 `PG_arch_1`、`PG_arch_2` 和 `PG_fscache` 标志没有对应的函数，因此未列入上表。此外，表中还有一些标志只有设置了相应配置选项后才可用。

<!-- src: P0047-08 -->
我们将在后文逐一考察这些标志。不过，在此之前，先来看看关键的 `struct folio` 数据结构。

<!-- src: P0047-09 -->
## 2.2 `struct folio`

<!-- src: P0047-10 -->
复合页是一种有用的抽象，但对于任何使用 `struct page` 指针的代码，它都会造成一种令人遗憾的歧义：代码拿到的可能始终是复合页中任意一个尾页。这会成为问题，因为复合页的元数据存放在头页，或者紧随其后的某个尾页中。

<!-- src: P0047-11 -->
因此，过去凡是必须处理 `struct page` 的函数，都会先将它交给 `compound_head()`：该函数以一个页为输入，并保证在它是复合页时返回头页，否则返回该页本身。

<!-- src: P0047-12 -->
这显然不是理想做法，还会使函数无意中具有较弱的类型约束：如果不仔细检查代码，就无法知道一个以 `struct page` 为参数的函数究竟打算处理头页（或非复合页），还是尾页。

<!-- src: P0047-13 -->
`struct folio` 通过明确保证自己要么是非复合页、要么是复合页的头页，解决了这些不足。它与 `struct page` 在二进制层面兼容；借助在 `struct page` 和 `struct folio` 之间转换的包装函数 `page_folio()` 与 `folio_page()`，可以用它代替 `struct page`。

<!-- src: P0047-14 -->
随着内核在越来越多的地方直接使用 `struct folio`，这些包装函数最终打算逐步从内核中移除。

<!-- src: P0047-15; continues: P0048-01 -->
`struct folio` 的声明中还有一段精彩的描述：“folio 是一组在物理、虚拟和逻辑上均连续的字节。它的大小是 2 的幂，并按同一个 2 的幂对齐。它至少

<!-- page: 48 -->

<!-- src: P0048-01; continuation-of: P0047-15 -->
与 `PAGE_SIZE` 一样大。如果它位于页缓存中，那么它在文件中的偏移是该 2 的幂的整数倍。它可以映射到用户空间中任意页偏移对应的地址，但它的内核虚拟地址按自身大小对齐。”

<!-- src: P0048-02 -->
我们将在本章后文考察物理内存分配，并在下一章考察虚拟内存；目前只需知道，二者确实严格按这里描述的方式对齐。

<!-- src: P0048-03 -->
清单 2-20 展示了 `struct folio` 数据结构。

<!-- src: P0048-04; exact source code continues on next PDF page -->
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

<!-- src: P0049-01; exact continuation and source caption -->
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

清单 2-20：`include/linux/mm_types.h` 中的 `struct folio`。

<!-- src: P0049-02 -->
这一结构对应于匿名页／页缓存页所用的 `struct page` 结构；为方便起见，它还与 `struct page` 类型组成联合体（`folio_page()` 会用到这一点）。

<!-- src: P0049-03 -->
图 2-11 以图形形式展示了它。

<!-- src: P0049-04 -->
![Vector illustrations or tables on PDF page 49](../images/page-0049-vector-snapshot.png)

<!-- page: 50 -->

<!-- src: P0050-01; exact figure text -->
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

<!-- src: P0050-02 -->
图中类别：匿名页（Anonymous page）、页缓存（Page cache）、页联合体（Page union）。

<!-- src: P0050-03; extracted caption was fenced -->
图 2-11：`struct folio`

<!-- src: P0050-04 -->
由于页结构的绝大多数使用场景都是匿名页或页缓存页，`struct folio` 数据结构直接包含这些字段；它们与 `struct page` 在二进制层面兼容，也就是说，对应字段在两个结构体中恰好位于相同偏移处。

<!-- src: P0050-05 -->
下面来考察在 `struct page` 和 `struct folio` 之间转换的辅助函数代码。

<!-- src: P0050-06 -->
其中，`folio_page()` 及其配套函数 `page_folio()` 尤为关键，因为它们使 `struct page` 与 `struct folio` 之间的转换成为可能。

<!-- src: P0050-07 -->
清单 2-21 展示了 `page_folio()`。

<!-- src: P0050-08; exact source code continues on next PDF page -->
```text
262  /**
263   * page_folio - Converts from page to folio.
264   * @p: The page.
```

<!-- src: P0050-09 -->
![Vector illustrations or tables on PDF page 50](../images/page-0050-vector-snapshot.png)

<!-- page: 51 -->

<!-- src: P0051-01; exact continuation and source caption -->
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

清单 2-21：`include/linux/page-flags.h` 中的 `page_folio()`。

<!-- src: P0051-02 -->
清单 2-22 展示了 `folio_page()`。

<!-- src: P0051-03; exact source code and source caption -->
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

清单 2-22：`include/linux/page-flags.h` 中的 `folio_page()`。

<!-- src: P0051-04 -->
由于从页转换到 folio 时，起点可以是任意基本页，`page_folio()` 会隐式调用 `_compound_head()`。它是 `compound_head()` 不带类型约束的版本，因此这个函数只需要以页为参数。

<!-- src: P0051-05 -->
`folio_page()` 稍微复杂一些，因为调用者可能希望访问头页，也可能希望访问某个特定尾页。它通过提供索引参数来解决这个问题，让调用者指出需要哪一个页。

<!-- src: P0051-06 -->
有些标志位于尾页上，因此提供一个取得指定页上页标志的辅助函数会很方便。清单 2-23 中的 `folio_flags()` 就承担这一工作。

<!-- src: P0051-07; exact source code, caption on next page -->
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

<!-- src: P0052-01; extracted source caption was fenced -->
清单 2-23：`include/linux/page-flags.h` 中的 `folio_flags()`。

<!-- src: P0052-02 -->
它的行为正如预期，并用调试断言检查状态是否合理（只有设置了 `CONFIG_DEBUG_VM_PGTABLE` 才会启用）。这些断言确保 folio 对应的页不是尾页（否则就意味着发生了严重错误）；如果正在测试某个尾页，则还确保头页设置了 `PG_head`，以确认所检查的确实是复合页。

<!-- src: P0052-03 -->
`struct folio` 的字段与 `struct page` 中对应字段的含义相同。同样，不应直接访问 `_mapcount` 和 `_refcount`，而应分别通过 `folio_mapcount()` 和 `folio_ref_count()` 访问（不过，引用计数通常由 `folio_get()` 和 `folio_put()` 处理）。

<!-- src: P0052-04 -->
标志辅助函数同样在 `include/linux/page-flags.h` 中以与 `struct page` 标志函数相同的方式生成，不过命名上使用 `folio_` 前缀，而不是 `Page` 前缀。另外，这里的策略并不是按完全相同的方式执行：宏会在指定策略前加上 `FOLIO_`，并为每种策略设置相应的定义，例如 `FOLIO_PF_ANY`。它通过 `folio_flags()` 选出要检查的页，但跳过任何 `CONFIG_DEBUG_VM_PGTABLE` 检查。对应的 folio 函数前缀如下：

<!-- src: P0052-05; source list misclassified as code -->
- `folio_test_xxx()`（对应 `Pagexxx()`）
- `folio_set_xxx()`（对应 `SetPagexxx()`）
- `__folio_set_xxx()`（对应 `__SetPagexxx()`）
- `folio_test_set_xxx()`（对应 `TestSetPagexxx()`）
- `folio_clear_xxx()`（对应 `ClearPagexxx()`）
- `__folio_clear_xxx()`（对应 `__ClearPagexxx()`）
- `folio_test_clear_xxx()`（对应 `TestClearPagexxx()`）

<!-- src: P0052-06 -->
表 2-2 列出了全部 folio 标志辅助函数。

<!-- page: 53 -->

<!-- src: P0053-01 -->
**表 2-2：folio 标志辅助函数**

<!-- src: P0053-02 -->
**列名：**测试（Test）　设置（Set）　清除（Clear）　页偏移（Page）　标志（Flag）

<!-- src: P0053-03; exact source table -->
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

<!-- src: P0053-04 -->
与前表一样，图例如下：

<!-- src: P0053-05 -->
- 无符号：表示标志保存在 `struct folio->flags` 中，且函数由宏生成。

<!-- src: P0053-06 -->
- `∗∗`：表示函数对应的是 `struct folio->flags` 中的标志，但由人工实现，而不是由宏生成。

<!-- src: P0053-07 -->
- `†`：表示标志保存在 `struct folio->mapping` 中，且函数由人工实现，而不是由宏生成。

<!-- src: P0053-08 -->
- `‡`：表示函数由人工实现，没有对应的标志，但遵循相同的命名约定。

<!-- src: P0053-09 -->
- `←`：表示该标志复用已有标志，而不是占用独立的标志位。

<!-- src: P0053-10 -->
![Vector illustrations or tables on PDF page 53](../images/page-0053-vector-snapshot.png)

<!-- page: 54 -->

<!-- src: P0054-01 -->
说明：

<!-- src: P0054-02 -->
- folio 标志辅助函数实际上不应用任何策略，因此表中的“策略”列改成了 `struct page` 偏移，用以指出辅助函数引用的 `flags` 字段实际位于哪一个 `struct page` 中。

<!-- src: P0054-03 -->
- 没有任何 folio 标志辅助函数引用 `struct page->page_type`。

<!-- src: P0054-04 -->
- `folio_mapping_flags()`（对应 `PageMappingFlags()`）是一个例外：它不遵循 folio 标志测试函数以 `folio_test_` 为前缀的命名约定。

<!-- src: P0054-05 -->
## 2.3 物理内存模型

<!-- src: P0054-06 -->
前面已经讨论了 `struct page`（以及与之对应的 `struct folio` 对象），但我们还没有探究它们究竟存放在何处、又如何维护。这套机制称为系统的物理内存模型。它描述 `struct page` 对象的排列方式；由于这种排列旨在表示物理内存，它也反映了系统中内存的布局。

<!-- src: P0054-07 -->
在内核中，一项关键工作是在物理地址（通常为了方便表示为页框号 PFN，即将物理地址按页大小移位后，得到一个仿佛把整个物理内存看作巨型数组时的索引）与 `struct page` 或 `struct folio` 对象之间双向转换。每当我们需要从地址取得页元数据，或反过来从页元数据取得地址时，都会执行这种转换。

<!-- src: P0054-08 -->
这一转换由 `page_to_pfn()` 和 `pfn_to_page()` 宏实现；它们最终采用的具体实现取决于内存模型。

<!-- src: P0054-09 -->
有两种可选的内存模型：由 `CONFIG_FLATMEM` 指定的“平坦”内存模型，以及由 `CONFIG_SPARSEMEM` 指定的“稀疏”内存模型。

<!-- src: P0054-10 -->
平坦内存模型声明一个全局变量 `mem_map`，它只是一个由 `struct page` 条目组成的数组。内存空洞也会占用其中多余的条目，而且无法进行内存热插拔。这在现代系统中并不实用，因此我们不再进一步讨论它。

<!-- src: P0054-11 -->
稀疏内存模型维护称为“区段”（section）的单元，用来表示分散存在、各自又在物理上连续的内存块。还可以通过额外的配置选项进一步调整稀疏内存模型：

<!-- src: P0054-12 -->
- `CONFIG_SPARSEMEM_VMEMMAP`：提供一个具有虚拟映射的全局变量 `vmemmap`。它是 `mem_map` 变量在虚拟地址空间中的对应形式，可使 `page_to_pfn()` 和 `pfn_to_page()` 得以高效实现。第 3 章将讨论虚拟内存；简单地说，它允许把物理内存映射到任意地址。

<!-- src: P0054-13 -->
- `CONFIG_SPARSEMEM_EXTREME`：允许动态分配区段（下文详述），从而使内存布局具有完全的灵活性。

<!-- src: P0054-14 -->
现代系统会使用稀疏内存模型，并定义这两个配置选项，因此下面只考察这种配置。

<!-- page: 55 -->

<!-- src: P0055-01 -->
### 2.3.1 区段

<!-- src: P0055-02 -->
在稀疏内存模型中，物理上连续的内存块由区段（section）表示。每个区段对应一个 `struct mem_section` 对象；这些对象位于动态分配的 `struct mem_section **mem_section` 数组中（因为这里假定设置了 `CONFIG_SPARSEMEM_EXTREME`）。

<!-- src: P0055-03 -->
`mem_section` 是一个二维数组：第一个索引称为区段根索引，第二个索引是根内部的索引。每个根由一个基本页构成，该页包含一个由 `SECTIONS_PER_ROOT` 个 `struct mem_section` 对象组成的数组。下面会进一步说明。

<!-- src: P0055-04..P0055-05; source sentence split by formula extraction -->
每个区段跨越 `SECTION_SIZE_BITS` 位，因此大小为 2^SECTION_SIZE_BITS 字节。其默认值为 27 位，也就是 128 MiB（在 x86-64 上的 `SECTION_SIZE_BITS`，以及基本页大小小于 64 KiB 的 arm64 上的 `SECTION_SIZE_BITS`，都是如此）。

<!-- src: P0055-06 -->
清单 2-24 展示了 `struct mem_section`（因为这里假定使用稀疏内存模型，所以略去了该结构体中 `CONFIG_PAGE_EXTENSION` 对应的部分）。

<!-- src: P0055-07; exact source code and source caption -->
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

清单 2-24：`include/linux/mmzone.h` 中的 `struct mem_section`。

<!-- src: P0055-08 -->
`section_mem_map` 字段包含一个指向 `struct page` 数组的指针，并利用该指针因对齐而至少有 6 个低位可用这一事实，在其中存放若干 `SECTION_*` 标志，以表示区段的各种属性。

<!-- src: P0055-09; continues: P0056-01 -->
可以通过 `__section_mem_map_addr()` 访问页数组。不过，因为我们只考虑设置了 `CONFIG_SPARSEMEM_VMEMMAP` 的系统，

<!-- page: 56 -->

<!-- src: P0056-01; continuation-of: P0055-09 -->
通常无须以这种方式访问页；只要在体系结构特定的 `vmemmap` 数组中按偏移查找，就能访问这些页。

<!-- src: P0056-02 -->
`usage` 字段是一个 `struct mem_section_usage` 对象。它包含一个位图，指出某个 PFN 是否对应有效的内存区域，也就是我们实际能否使用它；还包含用于描述该区段中页块的标志。

<!-- src: P0056-03 -->
**注意：**位图是一串字节，把字节中的各个位当作布尔值使用；每个位的位置由它的位偏移确定。

<!-- src: P0056-04 -->
保存在 `section_mem_map` 中的区段标志如下：

<!-- src: P0056-05 -->
- `SECTION_MARKED_PRESENT`：表示这一内存区段在系统中实际以物理形式存在。通过 `present_section()`、`present_section_nr()` 和 `pfn_in_present_section()` 测试它。

<!-- src: P0056-06 -->
- `SECTION_HAS_MEM_MAP`：判断 `section_mem_map` 字段是否实际指向一个 `struct page` 对象数组，也就是该区段本身是否有效。`valid_section()`、`valid_section_nr()`，尤其是 `pfn_valid()`，都会检查它。

<!-- src: P0056-07 -->
- `SECTION_IS_ONLINE`：判断可热插拔内存是否实际上处于上线状态，由 `online_section()` 和 `online_section_nr()` 检查。

<!-- src: P0056-08 -->
- `SECTION_IS_EARLY`：判断区段是否正处于内存早期初始化阶段，由 `early_section()` 检查。

<!-- src: P0056-09 -->
- `SECTION_TAINT_ZONE_DEVICE`：与 `SECTION_IS_ONLINE` 一起使用，表示某个区段属于 `ZONE_DEVICE`，由 `online_device_section()` 检查。本书不讨论这一主题。

<!-- src: P0056-10; source extraction mixes prose and code -->
清单 2-25 展示了 `struct mem_section_usage`。

```text
1412 struct mem_section_usage {
1413 #ifdef CONFIG_SPARSEMEM_VMEMMAP
1414          DECLARE_BITMAP(subsection_map, SUBSECTIONS_PER_SECTION);
1415 #endif
1416          /* See declaration of similar field in struct zone */
1417          unsigned long pageblock_flags[0];
1418 };
Listing 2-25: include/linux/mmzone.h: struct mem_section_usage
```

清单 2-25：`include/linux/mmzone.h` 中的 `struct mem_section_usage`。

<!-- src: P0056-11 -->
`subsection_map` 字段是一个位图，表示子区段是否有效，也就是我们能否实际使用它。可通过 `subsection_map_index()` 将 PFN 转换为子区段索引，再通过 `pfn_section_valid()` 检查它是否有效。

<!-- src: P0056-12 -->
每个区段进一步划分为大小为 `SUBSECTION_SIZE` 字节（`SUBSECTION_SHIFT` 位）的子区段，这一大小被硬编码为 2 MiB。每个区段有 `SUBSECTIONS_PER_SECTION` 个子区段；假设区段大小为 27 位，结果就是每区段 64 个子区段。

<!-- src: P0056-13; continues on next PDF page -->
请注意，我们只跟踪子区段是否有效，而不逐页跟踪；因此，实际页是否有效的跟踪粒度为 2 MiB。在

<!-- page: 57 -->

<!-- src: P0057-01; continuation-of: P0056-13 -->
内存初始化的早期阶段识别内存范围时，只要子区段包含有效页，就会将整个子区段标记为有效。

<!-- src: P0057-02 -->
### 2.3.2 PFN 的有效性

<!-- src: P0057-03 -->
因此，判断一个页框号（PFN）是否有效，可以归结为先确定该 PFN 所在的区段和子区段，再检查 `subsection_map` 位图。`pfn_valid()` 完成这项工作：它通过 `valid_section()` 检查区段的有效性，并通过 `pfn_section_valid()` 检查该 PFN 所在子区段的有效性，如清单 2-26 所示。

<!-- src: P0057-04; exact source code and source caption -->
```text
1602 static inline int pfn_section_valid(struct mem_section *ms, unsigned long pfn)
1603 {
1604          int idx = subsection_map_index(pfn);
1605
1606          return test_bit(idx, ms->usage->subsection_map);
1607 }
Listing 2-26: include/linux/mmzone.h: pfn_section_valid()
```

清单 2-26：`include/linux/mmzone.h` 中的 `pfn_section_valid()`。

<!-- src: P0057-05 -->
我们通过 `subsection_map_index()` 确定子区段在区段内的索引，再用该索引访问这个区段的 `usage->subsection_map` 字段，如清单 2-27 所示。

<!-- src: P0057-06; exact source code and source caption -->
```text
1596 static inline int subsection_map_index(unsigned long pfn)
1597 {
1598          return (pfn & ~(PAGE_SECTION_MASK)) / PAGES_PER_SUBSECTION;
1599 }
Listing 2-27: include/linux/mmzone.h: subsection_map_index()
```

清单 2-27：`include/linux/mmzone.h` 中的 `subsection_map_index()`。

<!-- src: P0057-07 -->
这个函数只是取出 PFN 中表示区段内偏移的低位，再除以每个子区段所含的页数，从而得到子区段偏移。

<!-- src: P0057-08 -->
### 2.3.3 PFN 与区段之间的转换

<!-- src: P0057-09 -->
处理区段时，需要在 PFN 与 `struct mem_section` 对象之间转换。这通过一组函数完成。首先是 `pfn_to_section_nr()`：它只是确定区段编号，也就是把物理内存想象成一个简单数组时该区段的索引，如清单 2-28 所示。

<!-- src: P0057-10; exact source code and source caption -->
```text
1384 static inline unsigned long pfn_to_section_nr(unsigned long pfn)
1385 {
1386          return pfn >> PFN_SECTION_SHIFT;
1387 }
Listing 2-28: include/linux/mmzone.h: pfn_to_section_nr()
```

清单 2-28：`include/linux/mmzone.h` 中的 `pfn_to_section_nr()`。

<!-- src: P0057-11 -->
更有用的函数是 `__pfn_to_section()`：它直接将 PFN 转换为 `struct mem_section` 对象，如清单 2-29 所示。

<!-- page: 58 -->

<!-- src: P0058-01; exact source code and source caption -->
```text
1589 static inline struct mem_section *__pfn_to_section(unsigned long pfn)
1590 {
1591          return __nr_to_section(pfn_to_section_nr(pfn));
1592 }
Listing 2-29: include/linux/mmzone.h: __pfn_to_section()
```

清单 2-29：`include/linux/mmzone.h` 中的 `__pfn_to_section()`。

<!-- src: P0058-02 -->
它先调用 `pfn_to_section_nr()` 取得 PFN 所在的区段编号，再调用 `__nr_to_section()` 将该编号转换为 `struct mem_section`，见清单 2-30。

<!-- src: P0058-03; exact source code and source caption -->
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

清单 2-30：`include/linux/mmzone.h` 中的 `__nr_to_section()`。

<!-- src: P0058-04 -->
该函数通过 `SECTION_NR_TO_ROOT()` 确定区段属于哪个根（它只是用区段编号除以 `SECTIONS_PER_ROOT`），随后在 `mem_section[][]` 数组中查找区段：把根作为第一个索引，再用 `SECTION_ROOT_MASK` 提取区段编号的低位，确定第二个索引。

<!-- src: P0058-05 -->
### 2.3.4 页块标志

<!-- src: P0058-06 -->
`struct mem_section_usage` 中的 `pageblock_flags[]` 数组也称为该区段的“使用映射”（use map），其中的标志用于设置该区段内页块的属性。

<!-- src: P0058-07 -->
它的大小为 `SECTION_BLOCKFLAGS_BITS` 位（因此为 `usemap_size()` 字节），如清单 2-31 所示。

<!-- src: P0058-08; exact source code and source caption -->
```text
1377 #define SECTION_BLOCKFLAGS_BITS \
1378          ((1UL << (PFN_SECTION_SHIFT - pageblock_order)) * NR_PAGEBLOCK_BITS)
Listing 2-31: include/linux/mmzone.h: SECTION_BLOCKFLAGS_BITS
```

清单 2-31：`include/linux/mmzone.h` 中的 `SECTION_BLOCKFLAGS_BITS`。

<!-- src: P0058-09 -->
本质上，这个公式用每个区段可以容纳的页块数量乘以 `NR_PAGEBLOCK_BITS`。后者是 `enum_pageblock_bits` 中的最后一个条目，表示它的大小，如清单 2-32 所示。

<!-- src: P0058-10; exact source code continues on next PDF page -->
```text
18  enum pageblock_bits {
```

<!-- page: 59 -->

<!-- src: P0059-01; exact continuation and source caption -->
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

清单 2-32：`include/linux/pageblock-flags.h` 中的 `enum pageblock_bits`。

<!-- src: P0059-02 -->
这样就为 `enum migratetype` 中声明的各类迁移类型“预留”了足够空间，并为一个额外的内存规整（compaction）标志增加了空间。

<!-- src: P0059-03 -->
要取得这张“使用映射”，可以调用 `section_to_usemap()`；它只是返回区段的 `->usage->pageblock_flags` 字段。随后，`get_pageblock_bitmap()` 又会使用它。

<!-- src: P0059-04 -->
尽管这个值被称为位图，但它每次返回的是 `NR_PAGEBLOCK_BITS` 位，而不是单个位。

<!-- src: P0059-05 -->
访问这些值由 `get_pfnblock_flags_mask()` 完成；它又调用 `__get_pfnblock_flags_mask()`，见清单 2-33。

<!-- src: P0059-06; exact source code and source caption -->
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

清单 2-33：`mm/page_alloc.c` 中的 `__get_pfnblock_flags_mask()`。

<!-- page: 60 -->

<!-- src: P0060-01 -->
这个函数只是通过 `pfn_to_bitidx()` 确定要查找的位图索引，再应用传入的掩码。下面看清单 2-34 中的 `pfn_to_bitidx()`。

<!-- src: P0060-02; exact source code and source caption -->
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

清单 2-34：`mm/page_alloc.c` 中的 `pfn_to_bitidx()`。

<!-- src: P0060-03 -->
它通过 `PAGES_PER_SECTION` 的低位构成的掩码取出 PFN 的低位，按 `pageblock_order` 右移（注意，这个阶以基本页为单位，因此能恰好处理同样以页为单位表示的 PFN），再乘以 `NR_PAGEBLOCK_BITS`，也就是我们要读取的数据宽度。

<!-- src: P0060-04 -->
**注意：**因为这里的数值是 2 的幂，所以使用了一种经典的位运算技巧：减去 1，便会使其下方所有位都变成 1，可用作掩码。例如，`0b1000 - 1` 等于 `0b0111`。

<!-- src: P0060-05 -->
这些值由 `set_pfnblock_flags_mask()` 设置。它执行类似的操作，只是还要注意处理数据竞争。

<!-- src: P0060-06 -->
“使用映射”的一个重要用途是通过 `get_pageblock_migratetype()` 取得页块的迁移类型；该函数只是以 `MIGRATETYPE_MASK` 调用 `get_pfnblock_flags_mask()`。

<!-- src: P0060-07; source prose misclassified as code -->
内存规整跳过标志也由 `get_pageblock_skip()` 通过 `get_pfnblock_flags_mask()` 取得。

<!-- src: P0060-08 -->
### 2.3.5 查找 `struct page`／`struct folio` 对象

<!-- src: P0060-09 -->
由于设置了 `CONFIG_SPARSEMEM_VMEMMAP`，`struct page` 对象（进而 `struct folio` 对象）通过全局变量 `vmemmap` 查找。x86-64 上的 `vmemmap` 只是指向内核已建立的虚拟内存映射的一个偏移；arm64 上也是如此。

<!-- src: P0060-10 -->
通过 `pfn_to_page()` 可以将 PFN 转换为页；它是一个会调用 `__pfn_to_page()` 的宏，如清单 2-35 所示。

<!-- src: P0060-11; exact source code and source caption -->
```text
25  #define __pfn_to_page(pfn)      (vmemmap + (pfn))
Listing 2-35: include/asm-generic/memory_model.h: __pfn_to_page()
```

清单 2-35：`include/asm-generic/memory_model.h` 中的 `__pfn_to_page()`。

<!-- src: P0060-12 -->
反向转换也是如此，见清单 2-36。

<!-- src: P0060-13; exact source code and source caption -->
```text
26  #define __page_to_pfn(page)     (unsigned long)((page) - vmemmap)
Listing 2-36: include/asm-generic/memory_model.h: __page_to_pfn()
```

清单 2-36：`include/asm-generic/memory_model.h` 中的 `__page_to_pfn()`。

<!-- page: 61 -->

<!-- src: P0061-01 -->
这些实现非常简单，因为虚拟内存映射已经建立，而且其设计本来就允许直接通过偏移访问；这种查找页的方式当然也非常高效。

<!-- src: P0061-02 -->
下一章会进一步讨论虚拟内存。概括地说，它是一种把彼此分散的物理内存页映射到任意“虚拟”地址的机制。

<!-- src: P0061-03 -->
## 2.4 节点与内存区

<!-- src: P0061-04 -->
计算机的物理布局可能使不同内存区域的访问时间随访问它们的核心而变化。例如，考虑一台双插槽机器：通常，每个 CPU 插槽都有与之连接的 RAM 组。访问连接到本插槽的内存会很快；而访问属于另一插槽的内存，必须经过某种互连，因此相对于“本地”内存会较慢。

<!-- src: P0061-05 -->
为了考虑这一点，内核把核心和内存划分为 NUMA 节点。对于同属某个 NUMA 节点的核心，访问连接到该节点的内存所需时间是均匀的。

<!-- src: P0061-06 -->
真实系统的体系结构可能很复杂，不同节点之间互连的“距离”也可能各不相同。可以在系统上运行 `numactl --hardware` 来查看这种架构。

<!-- src: P0061-07 -->
每个节点代表一段物理上连续的内存范围，不过这个范围内可能有“空洞”：这些地址处或者根本没有内存，或者被保留给设备或系统使用。

<!-- src: P0061-08 -->
内存区（zone）描述一段物理上连续、因具有某种独特属性而被归为一类的内存范围。例如，`ZONE_DMA32` 描述允许 32 位设备执行直接内存访问（Direct Memory Access，DMA）操作的内存区。

<!-- src: P0061-09 -->
一个物理内存地址属于且只属于一个内存区，也属于且只属于一个节点。不过，内存区可以与节点重叠，而且通常确实如此。每个节点由 `pg_data_t` 类型表示。每个 `pg_data_t` 都包含一个 `struct zone` 对象数组；各对象表示相应内存区位于这个节点内的那一部分。

<!-- src: P0061-10 -->
每个内存区都设有水位线，用于决定内存回收（即努力释放内存，把它“回收”出来）时的行为，如图 2-12 所示。

<!-- src: P0061-11 -->
![Vector illustrations or tables on PDF page 61](../images/page-0061-vector-snapshot.png)

<!-- page: 62 -->

<!-- src: P0062-01 -->
空闲页（Free pages）

<!-- src: P0062-02 -->
分配页（Allocate pages）

<!-- src: P0062-03 -->
高水位线（High）

<!-- src: P0062-04 -->
在所有节点上启动间接回收（Start indirect reclaim on all nodes）

<!-- src: P0062-05 -->
如果一个节点中任何一个按所请求阶数可供分配的内存区，其空闲页数等于或超过高水位线，该节点的间接回收就会休眠。

<!-- src: P0062-06 -->
低水位线（Low）

<!-- src: P0062-07 -->
最低水位线（Minimum）

<!-- src: P0062-08 -->
直接回收；阻塞，直至分配到页，或发生 OOM。

<!-- src: P0062-09 -->
时间（Time）

<!-- src: P0062-10 -->
图 2-12：内存区水位线

<!-- src: P0062-11 -->
如上图所示，当内存区中的空闲页数越过这些水位线时，会发生以下情况：

<!-- src: P0062-12 -->
- `WMARK_MIN`：当内存区的空闲基本页数小于或等于 `WMARK_MIN` 与低内存保留量之和（见下文）时，分配操作会阻塞，同时执行直接回收（详见第 11.3 节）：内核会尝试释放足够的内存来满足这次分配。如果做不到，就可能出现内存不足（OOM）状态（详见 OOM 章节）。

<!-- src: P0062-13 -->
- `WMARK_LOW`：当内存区的空闲基本页数小于或等于 `WMARK_LOW` 时，会唤醒内核进程 `kswapd` 执行间接回收（详见第 11.4 节），通过 `wake_all_kswapds()` 在后台尝试为分配节点掩码中的所有节点释放页。

<!-- src: P0062-14 -->
- `WMARK_HIGH`：对于该节点中本次失败分配按所请求阶数可以从中取得页、而且此前曾降至 `WMARK_LOW` 以下的任何内存区，当其中的空闲基本页数达到或超过 `WMARK_HIGH` 时，该节点的 `kswapd` 进程就会休眠。

<!-- src: P0062-15 -->
- `WMARK_PROMO`：用于 NUMA 平衡的内存分层模式的水位线。它有一个非常专门的用途；详见 sysctl／内核文档。

<!-- src: P0062-16 -->
清单 2-37 给出了删去非核心字段后的 `pg_data_t` 简化版本。

<!-- src: P0062-17; exact source code continues on next PDF page -->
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

<!-- src: P0062-18 -->
![Vector illustrations or tables on PDF page 62](../images/page-0062-vector-snapshot.png)

<!-- page: 63 -->

<!-- src: P0063-01; exact continuation and source caption -->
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

清单 2-37：`include/linux/mmzone.h` 中简化的 `pg_data_t`。

<!-- src: P0063-02 -->
每个节点的 `pg_data_t` 对象都包含与该节点关联的全部 `struct zone` 对象。它通常也被称为 `pgdat`。

<!-- src: P0063-03 -->
下面逐一考察这些字段：

<!-- src: P0063-04 -->
- `node_zones`：由 `struct zone` 对象组成的数组，每个对象描述对应内存区与这个节点重叠的那一部分。`MAX_NR_ZONES` 在构建时依据内核配置生成，表示系统支持的最大内存区数量。

<!-- src: P0063-05 -->
- `node_zonelists`：由 `struct zonelist` 对象组成的数组，按顺序描述分配操作应尝试从哪些内存区取得内存。其结构见清单 2-38。

<!-- src: P0063-06; exact source code and source caption -->
```text
878  struct zonelist {
879          struct zoneref _zonerefs[MAX_ZONES_PER_ZONELIST + 1];
880  };
Listing 2-38: include/linux/mmzone.h: struct zonelist
```

清单 2-38：`include/linux/mmzone.h` 中的 `struct zonelist`。

<!-- src: P0063-07; continues: P0064-01 -->
这种 `struct zonelist` 共有 `MAX_ZONELISTS` 个。在 NUMA 系统上，它们分别是 `ZONELIST_FALLBACK`（索引 0）和 `ZONELIST_NOFALLBACK`（索引 1）。默认使用的区域链表是 `ZONELIST_FALLBACK`，允许回退到所请求节点以外的其他节点。`ZONELIST_NOFALLBACK` 选项

<!-- page: 64 -->

<!-- src: P0064-01; continuation-of: P0063-07 -->
用于支持 `__GFP_THISNODE` 分配标志，而具体采用哪个区域链表由 `gfp_zonelist()` 选择。清单 2-39 展示了 `struct zoneref`。

<!-- src: P0064-02; exact source code and source caption -->
```text
859  struct zoneref {
860          struct zone *zone;      /* Pointer to actual zone */
861          int zone_idx;           /* zone_idx(zoneref->zone) */
862  };
Listing 2-39: include/linux/mmzone.h: struct zoneref
```

清单 2-39：`include/linux/mmzone.h` 中的 `struct zoneref`。

<!-- src: P0064-03 -->
它引用一个 `struct zone`，并为方便起见同时保存内存区索引。访问这些字段有相应的访问函数：`zonelist_zone()` 取得 `struct zone` 对象，`zonelist_zone_idx()` 取得索引，而 `zonelist_node_idx()` 则为方便起见，通过 `zone_to_nid()` 提供该内存区所属节点的索引。这里甚至为未填充的内存区保留了条目（只要内存区至少含有一个实际存在的页，就算已填充；这样的页位于节点／内存区的内存范围内，并且确实可分配）。可以通过 `for_each_zone()` 遍历上线节点上的全部内存区，也可以通过 `for_each_populated_zone()` 遍历上线节点上的全部已填充内存区。

<!-- src: P0064-04 -->
- `nr_zones`：该节点中已填充内存区的数量，也就是至少有一个实际存在页的内存区数量。通过 `populated_zone()` 判断一个内存区是否已填充。

<!-- src: P0064-05 -->
- `node_start_pfn`：该节点所跨越的第一页的页框号（PFN）。请注意，这一页未必实际存在。最后一个 PFN 不单独保存，而由 `node_end_pfn()` 推导；后者又调用 `pgdat_end_pfn()`，将 `node_spanned_pages` 加到 `node_start_pfn` 上，得到一个不包含在范围内的末端界限。

<!-- src: P0064-06 -->
- `node_present_pages`：实际存在页的数量，也就是节点内可分配的页数（这些页不属于内存空洞，处于上线状态并且可用）。内存空洞是无法供普通用途使用的一段物理内存范围，原因可能是它实际上并不存在、被映射给设备，或被保留供系统使用。通过 `node_present_pages()` 访问该字段。

<!-- src: P0064-07 -->
- `node_spanned_pages`：该节点所跨越的物理内存范围，包括不可分配的 PFN。通过 `node_spanned_pages()` 访问。

<!-- src: P0064-08 -->
- `node_id`：也称为节点的 `nid`，是标识节点的索引。

<!-- src: P0064-09 -->
- `totalreserve_pages`：统计每个节点中保留的页数，以便满足高优先级分配，并防止 RAM 被彻底耗尽。该值由 `vm.lowmem_reserve_ratio` 和 `vm.min_free_kbytes` 两个 sysctl 可调参数决定，并由 `calculate_totalreserve_pages()` 计算。

<!-- page: 65 -->

<!-- src: P0065-01 -->
- `flags`：指定表明节点各种特性的标志，用于调整内存回收行为。标志所用的位声明在 `enum pgdat_flags` 中：

<!-- src: P0065-02 -->
  - `PGDAT_DIRTY`：表示节点上有过多脏页位于 LRU 末端，因此不会很快以其他方式进入回收队列。这个标志由 `shrink_node()` 设置。
  - `PGDAT_WRITEBACK`：表示为了回收而处于回写状态的页过多，也就是正在把内容写回磁盘。这个标志也由 `shrink_node()` 设置。
  - `PGDAT_RECLAIM_LOCKED`：表示节点正在执行内存回收，用于防止并发的回收尝试。它在 `node_reclaim()` 中设置和清除。

<!-- src: P0065-03 -->
可以根据节点索引（或 `nid`）通过辅助函数 `NODE_DATA()` 访问节点。页所属节点的 ID 可通过 `page_to_nid()` 确定（它编码在 `struct page` 的 `flags` 字段中）。

<!-- src: P0065-04 -->
内存区由 `enum zone_type` 描述。可用的内存区取决于内核配置，但对现代 64 位系统来说，通常包括：

<!-- src: P0065-05 -->
- `ZONE_DMA`：在 x86-64 体系结构上，它涵盖那些堪称博物馆藏品的老旧设备能够执行直接内存访问（DMA）的地址范围。DMA 是硬件不依赖 CPU、直接在设备与内存之间传输数据的一种方式。对典型 x86 系统而言，这个范围是前 24 位地址能够覆盖的内存，即 16 MiB。然而在其他体系结构，特别是 arm64 上，它可能涵盖除被划入可选内存区以外的全部内存。设备能够访问任意位置的内存、不需要单独划区时，就是这种情况。

<!-- src: P0065-06 -->
- `ZONE_DMA32`：它涵盖 32 位 DMA 设备能够执行 DMA 的地址范围；例外是，除被划入可选内存区的部分外，全部物理内存都位于 `ZONE_DMA` 的情况。

<!-- src: P0065-07 -->
- `ZONE_NORMAL`：包含不在其他内存区中的其余内存。

<!-- src: P0065-08 -->
- `ZONE_MOVABLE`：这是一个特殊内存区，必须通过命令行参数 `kernelcore` 和／或 `movablecore` 启用。指定为 `kernelcore` 的内存会位于 `ZONE_MOVABLE` 以外的内存区；对于其余内存，如果原本会被放进 `ZONE_NORMAL`，则会被放进 `ZONE_MOVABLE`。这样做是为了把内核能够移动的分配保存在物理上连续的区域，而不把可移动与不可移动的内存混在一起。这有助于减少碎片，并提高高阶页的可用性。

<!-- src: P0065-09 -->
清单 2-40 给出了只保留核心字段的简化版 `struct zone`。

<!-- src: P0065-10; exact source code continues on next PDF page -->
```text
515  struct zone {
516          /* Read-mostly fields */
517
```

<!-- page: 66 -->

<!-- src: P0066-01; exact continuation of Listing 2-40 -->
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

<!-- src: P0067-01; exact continuation and source caption -->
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

清单 2-40：`include/linux/mmzone.h` 中简化的 `struct zone`。

<!-- src: P0067-02 -->
下面逐个查看这些字段：

<!-- src: P0067-03; source list item misclassified as code -->
- `_watermark`：由 `NR_WMARK` 个水位线数值组成的数组，数值以基本页为单位，分别对应 `WMARK_MIN`、`WMARK_LOW`、`WMARK_HIGH` 和 `WMARK_PROMO`。不应直接访问该数组，而应使用 `wmark_pages()`、`min_wmark_pages()`、`low_wmark_pages()` 或 `high_wmark_pages()`。

<!-- src: P0067-04 -->
- `watermark_boost`：加到水位线上、以便更早开始回收的数值。它由 `boost_watermark()` 设置，其幅度按可调参数 `vm.watermark_boost_factor` 缩放。当一个页块混有不同迁移类型时会设置这一值；它是一种旨在减少碎片的启发式措施。因此，`boost_watermark()` 只会由 `steal_suitable_fallback()` 调用。

<!-- src: P0067-05 -->
- `nr_reserved_highatomic`：专门为高阶原子分配保留的页数。

<!-- src: P0067-06 -->
- `lowmem_reserve`：当分配操作从其指定内存区以外的内存区取得页时，应保留的页数。这样可以防止那些不一定非要从某个内存区分配的操作耗尽该区中的页。下文会详细讨论。它由 `setup_per_zone_lowmem_reserve()` 设置，并受可调参数 `vm.lowmem_reserve_ratio` 控制。

<!-- src: P0067-07 -->
- `node`：表示这个 `struct zone` 所属节点的节点 ID（或 `nid`）。通过 `zone_to_nid()` 访问，由 `zone_set_nid()` 设置。

<!-- src: P0067-08 -->
- `zone_pgdat`：指向代表这个内存区所属节点的 `pg_data_t` 对象的指针。

<!-- src: P0067-09 -->
- `per_cpu_pageset`：指向每 CPU `struct per_cpu_pages` 数组的指针。该结构描述每 CPU 页（Per-CPU-Pages，PCP，也称页集），作为每 CPU 空闲页缓存，以避免在页分配和释放时获取锁。详见第 2.7.3 节。带有 `__percpu` 稀疏标记的每 CPU 数组，为每个核心提供一个条目；访问时会按当前核心进行偏移。此外还会注意避免缓存行之间的伪共享。

<!-- src: P0067-10 -->
- `per_cpu_zonestats`：保存在 `struct per_cpu_zonestat` 对象中的每 CPU 内存区统计信息。

<!-- src: P0067-11 -->
- `pageset_high`：用于设置各 `struct per_cpu_pages->high` 的值，指定每个页集最多应包含多少个基本页。它由 `pageset_update()` 设置（而该函数又由 `__zone_set_pageset_high_and_batch()` 设置）。

<!-- page: 68 -->

<!-- src: P0068-01 -->
- `pageset_batch`：用于设置各 `struct per_cpu_pages->batch` 的值，指定重新填充 PCP 链表时一次取得的页数。它由 `pageset_update()` 设置（而该函数又由 `__zone_set_pageset_high_and_batch()` 设置）。

<!-- src: P0068-02 -->
- `zone_start_pfn`：这个内存区跨越的第一个物理基本页的页框号（PFN）。

<!-- src: P0068-03 -->
- `spanned_pages`：这个内存区对象跨越的基本页数量，例如 `zone_end_pfn - zone_start_pfn`；其中包括所有“空洞”和保留页。

<!-- src: P0068-04 -->
- `present_pages`：物理上可用的基本页数量，等于跨越的总页数减去不可用页（即“空洞”）。

<!-- src: P0068-05 -->
- `managed_pages`：伙伴分配器可用的页数，实际上等于实际存在的基本页数减去保留页数。

<!-- src: P0068-06 -->
- `name`：指向描述内存区的字符串（例如 `ZONE_NORMAL`）的指针，字符串取自静态数组 `zone_names[]`。

<!-- src: P0068-07 -->
- `free_area`：由 `struct free_area` 空闲链表组成、按阶索引的数组；每个 `struct free_area` 又包含按迁移类型分类的 `struct page` 链表。

<!-- src: P0068-08 -->
- `flags`：影响内存区行为的标志，定义在 `enum zone_flags` 中。

<!-- src: P0068-09 -->
- `lock`：内存区的自旋锁，用于访问空闲链表。

<!-- src: P0068-10 -->
- `contiguous`：一个布尔值，表示这个内存区没有空洞；`pageblock_pfn_to_page()` 利用它进行优化。

<!-- src: P0068-11 -->
- `vm_stat`：这个内存区的统计信息。

<!-- src: P0068-12 -->
- `vm_numa_event`：这个内存区的 NUMA 专用统计信息。

<!-- src: P0068-13 -->
可以通过 `zone_spans_pfn()` 判断某个 PFN 是否位于内存区跨越的范围内；按原文表述，这个函数只是检查 PFN 是否小于或等于 `struct zone->zone_start_pfn`，并且小于 `zone_end_pfn()`。

<!-- src: P0068-14 -->
### 2.4.1 低内存保留

<!-- src: P0068-15 -->
低内存保留机制旨在防止本来可以由资源更丰富的内存区满足的分配耗尽资源较少的内存区中的页。只有当分配尝试首先针对某个特定内存区，而该区无法满足它时，这一机制才会发挥作用。此时，分配器会尝试从该区下方的内存区分配。

<!-- src: P0068-16 -->
如前所述，现代 64 位系统具有以下内存区（其中 `ZONE_MOVABLE` 和 `ZONE_DEVICE` 是可选的）：

<!-- src: P0068-17; source ordered list misclassified as code -->
1. `ZONE_DMA`
2. `ZONE_DMA32`
3. `ZONE_NORMAL`
4. `ZONE_MOVABLE`
5. `ZONE_DEVICE`

<!-- page: 69 -->

<!-- src: P0069-01 -->
这也是这些内存区在 `enum zone_type` 中的声明顺序。这意味着 `ZONE_DMA32` 位于 `ZONE_NORMAL` 下方，`ZONE_DEVICE` 位于 `ZONE_MOVABLE` 上方，依此类推。

<!-- src: P0069-02 -->
因此，原本指定从 `ZONE_MOVABLE` 获取的分配，如果那里没有可用内存，也可以从 `ZONE_NORMAL`、`ZONE_DMA32` 或 `ZONE_DMA` 获取。

<!-- src: P0069-03 -->
为了决定如何将低内存保留机制应用于这些分配，使用可调参数 `vm.lowmem_reserve_ratio`。它指定一组与可用内存区对应的整数。例如，在我的系统上可以看到：

<!-- src: P0069-04 -->
<!-- exact source command and output -->
```text
[~]$ sysctl vm.lowmem_reserve_ratio
vm.lowmem_reserve_ratio = 256   128     32      0       0
```

<!-- src: P0069-05 -->
每个整数依次对应一个内存区，所以比率的分配如表 2-3 所示。

<!-- src: P0069-06 -->
**表 2-3：低内存区比率**

<!-- src: P0069-07 -->
| `ZONE_DMA` | `ZONE_DMA32` | `ZONE_NORMAL` | `ZONE_MOVABLE` | `ZONE_DEVICE` |
|---:|---:|---:|---:|---:|
| 1/256 | 1/128 | 1/32 | 0 | 0 |

<!-- src: P0069-08 -->
注意，要对非零比率取倒数，才能确定每个内存区的附加保留乘数。零表示不作调整。

<!-- src: P0069-09 -->
这个问题相当容易混淆，因此必须说明清楚：所用比率由最终实际进行分配的内存区决定，并应用于那些原本可以从中分配、但最终没有从中分配的内存区的受管理页数之和。例如，如果请求的是 `ZONE_NORMAL`，但最终从 `ZONE_DMA` 分配，就会设立一项保留量，其大小为 `ZONE_NORMAL` 和 `ZONE_DMA32` 的受管理页数之和的 1/256。

<!-- src: P0069-10 -->
这种启发式方法之所以如此实现，是为了让惩罚量与那些本可以从中分配、但并未从中分配的可用页数成正比。

<!-- src: P0069-11 -->
表 2-4 将这一点可视化。

<!-- src: P0069-12 -->
**表 2-4：低内存区惩罚比率**

<!-- src: P0069-13, P0069-14, P0069-15, P0069-16; table rows reconstructed from PDF -->
| 实际分配区 ＼ 请求区 | `ZONE_DMA` | `ZONE_DMA32` | `ZONE_NORMAL` | `ZONE_MOVABLE` | `ZONE_DEVICE` |
|---|---:|---:|---:|---:|---:|
| `ZONE_DMA` | • | 1/256 | 1/256 | 1/256 | 1/256 |
| `ZONE_DMA32` |  | • | 1/128 | 1/128 | 1/128 |
| `ZONE_NORMAL` |  |  | • | 1/32 | 1/32 |
| `ZONE_MOVABLE` |  |  |  | • | 0 |
| `ZONE_DEVICE` |  |  |  |  | • |

<!-- src: P0069-17 -->
低内存保留值可以在 `/proc/zoneinfo` 中的 `protection` 项下查看，它依次列出了针对各请求内存区保留的低内存基本页数。例如，在我的机器上：

<!-- src: P0069-18 -->
![PDF 第 69 页的表 2-3 和表 2-4 原页快照](../images/page-0069-vector-snapshot.png)

<!-- page: 70 -->

<!-- src: P0070-01 -->
<!-- exact source output -->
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

<!-- src: P0070-02 -->
表 2-5 列出了求和后的受管理页数。

<!-- src: P0070-03 -->
**表 2-5：跳过的内存区页数**

<!-- src: P0070-04, P0070-05, P0070-06, P0070-07, P0070-08; table rows reconstructed from PDF -->
| 实际分配区 ＼ 请求区 | `ZONE_DMA` | `ZONE_DMA32` | `ZONE_NORMAL` | `ZONE_MOVABLE` | `ZONE_DEVICE` |
|---|---:|---:|---:|---:|---:|
| `ZONE_DMA` | • | 765,917 | 2,601,949 | 7,701,612 | 7,701,612 |
| `ZONE_DMA32` |  | • | 1,836,032 | 6,935,695 | 6,935,695 |
| `ZONE_NORMAL` |  |  | • | 5,099,663 | 5,099,663 |
| `ZONE_MOVABLE` |  |  |  | • | 0 |
| `ZONE_DEVICE` |  |  |  |  | • |

<!-- src: P0070-09 -->
应用这些比率后，就可以在表 2-6 中看到所需的保留页数。

<!-- src: P0070-10 -->
**表 2-6：所需保留页数**

<!-- src: P0070-11, P0070-12, P0070-13, P0070-14, P0070-15; table rows reconstructed from PDF -->
| 实际分配区 ＼ 请求区 | `ZONE_DMA` | `ZONE_DMA32` | `ZONE_NORMAL` | `ZONE_MOVABLE` | `ZONE_DEVICE` |
|---|---:|---:|---:|---:|---:|
| `ZONE_DMA` | • | 2,991 | 10,163 | 30,084 | 30,084 |
| `ZONE_DMA32` |  | • | 14,344 | 54,185 | 54,185 |
| `ZONE_NORMAL` |  |  | • | 159,364 | 159,364 |
| `ZONE_MOVABLE` |  |  |  | • | 0 |
| `ZONE_DEVICE` |  |  |  |  | • |

<!-- src: P0070-16 -->
可以看到，这些值与 `/proc/zoneinfo` 报告的值完全吻合。

<!-- src: P0070-17 -->
这些保留值会加到由 `__zone_watermark_ok()` 确定的最低水位线值上，如原文所称的清单 2-59 所示。

<!-- src: P0070-18; exact code continues on next PDF page -->
```text
3995           /*
3996           * Check watermarks for an order-0 allocation request. If these
3997           * are not met, then a high-order request also cannot go ahead
```

<!-- src: P0070-19 -->
![PDF 第 70 页的表 2-5、表 2-6 原页快照](../images/page-0070-vector-snapshot.png)

<!-- page: 71 -->

<!-- src: P0071-01; exact source code continuation -->
```text
3998           * even if a suitable page happened to be free.
3999            */
4000          if (free_pages <= min + z->lowmem_reserve[highest_zoneidx])
4001                  return false;
Listing 2-41: mm/page_alloc.c: Excerpt from __zone_watermark_ok()
```

<!-- src: P0071-02 -->
这是由 `zone_watermark_fast()` 调用的——按原文表述，如果空闲页数超过这个值，就不允许分配，如清单 2-58 所示。

<!-- src: P0071-03 -->
```text
4060                  if (usable_free > mark + z->lowmem_reserve[highest_zoneidx])
4061                          return true;
Listing 2-42: mm/page_alloc.c: Excerpt from zone_watermark_fast()
```

<!-- src: P0071-04 -->
在这两种情况下，都是用 `highest_zoneidx` 的值索引 `lowmem_reserve[]`，以指明分配请求原本针对的内存区。

<!-- src: P0071-05 -->
这些页数由 `setup_per_zone_lowmem_reserve()` 确定，从中可以看到这个算法的实际运作。注意，早期内存设置函数 `init_per_zone_wmark_min()` 会触发它；通过 `lowmem_reserve_ratio_sysctl_handler()` 修改该可调参数时，也会触发它。

<!-- src: P0071-06; introductory sentence extracted into code fence; code continues next page -->
清单 2-43 展示了 `setup_per_zone_lowmem_reserve()`。

```text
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

<!-- src: P0072-01; exact source code continuation -->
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

<!-- src: P0072-02 -->
这里可以看到，我们遍历每个在线节点的各个内存区，逐步累加其上方各内存区的受管理页数，并按前述方法对这些页数应用指定的比率。

<!-- src: P0072-03 -->
这还会触发对 `calculate_totalreserve_pages()` 的调用；该函数将每个节点和内存区的低内存保留量与高水位线结合起来，计算保留页总数。

<!-- src: P0072-04 -->
### 2.4.2 保留页总数

<!-- src: P0072-05 -->
每个节点内部保留页的总数记录在 `struct pglist_data->totalreserve_pages` 中，而所有节点和内存区的保留页之和记录在全局变量 `totalreserve_pages` 中。

<!-- src: P0072-06 -->
在这里，“保留页”是什么意思？简单说，就是我们认为这些页不能用于用户态分配。

<!-- src: P0072-07 -->
这些值由 `calculate_totalreserve_pages()` 计算。修改可调参数 `vm.lowmem_reserve_ratio` 时调用的 `setup_per_zone_lowmem_reserve()` 会调用它；修改可调参数 `vm.min_free_kbytes`，或者热添加或热移除内存时调用的 `__setup_per_zone_wmarks()` 也会调用它。

<!-- src: P0072-08; introductory sentence extracted into code fence; code continues next page -->
清单 2-44 展示了 `calculate_totalreserve_pages()`。

```text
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

<!-- src: P0073-01; exact source code continuation -->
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

<!-- src: P0073-02 -->
我们取得了尽可能保守的值——将前述第 2.4.1 节中的最大低内存保留量与每个内存区的高水位线结合起来。

<!-- src: P0073-03 -->
回想一下，到达低水位线时会启动间接回收（这是一个尝试“回收”，即从内存中驱逐页的后台过程，优先释放用于缓存文件数据的内存）；到达最低水位线时，则会以强制性更高的方式，通过阻塞调用执行回收。

<!-- src: P0073-04 -->
高水位线标示间接回收停止的位置。空闲内存穿过这一水位时不会发生任何事；它仅在执行回收时才有意义（回收一章将详细研究其工作方式）。

<!-- src: P0073-05 -->
不过，高水位线可以作为判断内存区健康状态的有用启发式指标：如果该区的空闲页数高于高水位线，那么在任何情况下都无需回收。

<!-- src: P0073-06 -->
这个算法把高水位线与可能的最大低内存区保护量相加，目的是涵盖每个内存区分配时的最坏情形，即为了从更低的内存区分配而跳过最多页数的分配。

<!-- page: 74 -->

<!-- src: P0074-01 -->
## 2.5 迁移类型

<!-- src: P0074-02 -->
在内核中，物理内存按节点、内存区、阶和迁移类型细分。节点依据内存的局部性划分内存（即访问某些内存是否需要从较远的“距离”取得它）；内存区依据内存的地址范围划分内存。这种范围划分对硬件可能至关重要（如果设备无法对为此目的分配的内存进行 DMA 读写，该内存便没有用处），也可能有助于将相似的分配归在一起（如 `ZONE_MOVABLE` 和 `ZONE_DEVICE`）。阶决定所分配的物理连续内存量。那么，迁移类型又是什么？

<!-- src: P0074-03 -->
顾名思义，迁移类型依据页的可移动性对页分类。有些内存可以移动，有些可以回收，还有些完全不能移动。这里的“移动”内存是什么意思？当内存被虚拟映射时（下一章会详述），使用内存的一方并不知道实际引用的是哪些物理页。因此，内核能够移动这些映射，称为迁移；专门讨论这一主题的章节将详细介绍它。

<!-- src: P0074-04 -->
这三种情形构成了基本迁移类型，不过针对特定用途还存在其他类型。它们由 `enum migratetype` 定义：

<!-- src: P0074-05 -->
- `MIGRATE_UNMOVABLE`：这些页完全不能迁移。内核分配通常属于这种情况：对它们的访问基本上直接以其物理地址为索引，因此不存在允许移动页的抽象层。

<!-- src: P0074-06 -->
- `MIGRATE_MOVABLE`：这些页可以不受限制地迁移。用户态分配通常属于这种情况。

<!-- src: P0074-07 -->
- `MIGRATE_RECLAIMABLE`：这个名称颇易令人困惑；它特指通过 slab 分配的内存。这些内存虽然不能移动，却可能在内存压力下通过调用“页收缩器”移除未使用的页而缩减。调用 `kmem_cache_create()` 时，通常通过 `SLAB_ACCOUNT` 标志指定这一类型。

<!-- src: P0074-08 -->
- `MIGRATE_HIGHATOMIC`：一种特殊迁移类型，用于为较高阶的原子分配保留内存；原子分配是在不可中断状态下执行的分配。

<!-- src: P0074-09 -->
- `MIGRATE_CMA`：这些页用于通过连续内存分配器（Contiguous Memory Allocator，CMA）分配内存。该机制在启动早期保留内存，随后将其作为 `MIGRATE_CMA` 加回伙伴分配器。这些页可以用于 `MIGRATE_MOVABLE` 分配或 CMA 专用分配，但不能用于其他分配。如此一来，就能按需移动页，以提供物理连续的内存块。CMA 的实现细节不在本书范围内。

<!-- src: P0074-10 -->
- `MIGRATE_ISOLATE`：标为这种迁移类型的页完全不允许被分配。CMA 机制在早期使用它将内存从其他迁移类型转入 `MIGRATE_CMA`，内存热插拔也使用它。这些细节不在本书范围内。

<!-- page: 75 -->

<!-- src: P0075-01 -->
这样分类内存，是为了推进一项永无止境、且不可避免地要依赖启发式方法的工作：减少内存碎片。在伙伴分配器的语境下（上一章已有介绍），较小的页释放时，我们会将它们合并为较大的页。如果发现已分配的内存位于本可与伙伴合并的内存块之间，而那些页是可移动的，我们便可以迁移它们。

<!-- src: P0075-02 -->
然而，如果将可移动页与不可移动页混合在一起，就可能陷入棘手局面：碎片会阻碍上述合并。同样，对于本身不能移动的 slab 分配，我们可以缩减内存，释放连续空间，再将其合并。若不可移动页夹在可收缩内存之间，这种合并能力也会受阻。

<!-- src: P0075-03 -->
因此，将不同迁移类型归在一起是合理的。内核通过给页块指定迁移类型来做到这一点。页块是阶为 `pageblock_order` 的物理连续内存块，通常为 9 阶（即 2 MiB 内存）。这些内存块天然对齐，因此可以合并至页块阶。

<!-- src: P0075-04 -->
内核究竟如何实现这一点？所有空闲链表都按迁移类型细分（后文将详述空闲链表），分配也会指定所需迁移类型（后文同样会详述），因此可以为所需迁移类型分配页。

<!-- src: P0075-05 -->
页的迁移类型由 `get_pageblock_migratetype()` 确定，该函数查找分配给页块的迁移类型（其存储位置和方式详见第 2.3.4 节）。释放页时，内核用它来确定应把页放入哪条空闲链表。每 CPU 页（Per-CPU-Page，PCP）链表不采用这种方式，因为它单独存储迁移类型以便快速访问；但 PCP 页的迁移类型最初仍来源于页块。更多细节见第 2.7.3 节。

<!-- src: P0075-06 -->
启动早期，`memmap_init_zone_range()` 调用 `memmap_init_range()`，后者最终调用实际执行设置的 `set_pageblock_migratetype()`，将所有可用页块标为 `MIGRATE_MOVABLE`。

<!-- src: P0075-07 -->
尝试分配时，如果不存在所需迁移类型的页，就会发生迁移类型“窃取”：从另一种迁移类型取出空闲页，将它们放入所需类型的空闲链表，以满足请求。此操作在 `__rmqueue_fallback()` 中实现，第 2.8.6 节将作相当详细的介绍。

<!-- src: P0075-08 -->
`__rmqueue_fallback()` 会按优先顺序列出的后备类型尝试回退到另一种迁移类型。这份列表由 `find_suitable_fallback()` 根据可合并的迁移类型确定；按照 `migratetype_is_mergeable()` 的规定，只有不可移动、可移动和可回收三种迁移类型可合并。

<!-- src: P0075-09 -->
关键的是，除了一种非常具体的情形，这一过程都会尝试窃取阶数尽可能大的页。这样可降低碎片化程度，因为它减少了这类操作造成页块混合不同迁移类型的程度。

<!-- src: P0075-10; sentence continues on next physical page -->
能够从其他迁移类型“窃取”页，意味着一个页块可能包含多种迁移类型。这并不理想，

<!-- page: 76 -->

<!-- src: P0076-01; continuation of P0075-10 -->
但在内存压力下有时却是必要的。因此，`get_pageblock_migratetype()` 只是一种启发式判断，页块的迁移类型会设置为该页块中占比最高的迁移类型。注意，若出现迁移类型碎片化，水位线会得到提升，从而保留更多页以抵消加剧的碎片化。

<!-- src: P0076-02 -->
重要的是，由于这种窃取机制会尝试从另一迁移类型窃取阶数尽可能大的页，因此经常能窃取到页块阶或更高阶的页，然后直接把它们重新指定为所需迁移类型。这意味着，在伙伴分配器分配的早期，可以按需要将页块从默认的 `MIGRATE_MOVABLE` 转为其他迁移类型，而不会产生碎片（一旦转移了一个较高阶的页，就可以按需将其拆成更小的页）。

<!-- src: P0076-03 -->
还须注意，如果目标迁移类型为 `MIGRATE_RECLAIMABLE` 或 `MIGRATE_UNMOVABLE`，`can_steal_fallback()` 会直接允许将页块从一种类型转为另一种类型。由于这两类页都不能迁移（`MIGRATE_RECLAIMABLE` 页只能彼此相对地收缩），相比于一次取走整个内存块，窃取那些本来可在以后合并在一起的真正可迁移页，被认为是更严重的问题。

<!-- src: P0076-04 -->
没有什么比这更能说明：迁移类型是一种用于减少碎片的启发式机制，而减少碎片这项工作本身也具有启发式性质。

<!-- src: P0076-05 -->
## 2.6 GFP 标志

<!-- src: P0076-06 -->
分配内存时，使用 GFP（“Get Free Pages”，获取空闲页）标志指定内存应如何分配。所有内核分配都必须指定这些标志；它们定义在头文件 `include/linux/gfp.h` 中。

<!-- src: P0076-07 -->
这些标志包括一系列以 `__GFP` 为前缀的修饰符，例如 `__GFP_DMA`；还包括以 `GFP_` 为前缀的实用组合，例如 `GFP_KERNEL`。可按需对这些标志进行按位或组合。内核将修饰符分成不同类别，下文将逐一考察。

<!-- src: P0076-08 -->
### 2.6.1 物理地址内存区修饰符

<!-- src: P0076-09 -->
这些修饰符指定分配应来自哪个内存区：

<!-- src: P0076-10 -->
- `__GFP_DMA`：表示分配应来自 `ZONE_DMA`。

<!-- src: P0076-11 -->
- `__GFP_HIGHMEM`：表示分配应来自 `ZONE_HIGHMEM`。与 64 位系统无关。

<!-- src: P0076-12 -->
- `__GFP_DMA32`：表示分配应来自 `ZONE_DMA32`。

<!-- src: P0076-13 -->
`GFP_ZONEMASK` 的值为以上所有标志以及 `__GFP_MOVABLE` 提供掩码；`__GFP_MOVABLE` 表示若已配置并存在 `ZONE_MOVABLE`，则可以将页置于其中。

<!-- page: 77 -->

<!-- src: P0077-01 -->
**注意：**如果指定了 `kernelcore` 和／或 `movablecore` 命令行参数，`ZONE_MOVABLE` 内存区就会存在；它提供一段物理连续的内存范围，可放置可移动页。

<!-- src: P0077-02 -->
### 2.6.2 页可移动性与放置提示

<!-- src: P0077-03 -->
这些标志表示页可以移动到何种程度（例如，内核能在多大程度上移动它们）：

<!-- src: P0077-04 -->
- `__GFP_MOVABLE`：表示页应具有 `MIGRATE_MOVABLE` 迁移类型（由 `gfp_migratetype()` 确定），内核可按需移动这些页（移动底层内存页的过程称为迁移）。此外，它还表示如果 `ZONE_MOVABLE` 跨越足够多的页，就可以从该内存区分配内存。这个标志同时属于可移动性和内存区修饰符两个类别。

<!-- src: P0077-05 -->
- `__GFP_RECLAIMABLE`：表示页应具有 `MIGRATE_RECLAIMABLE` 迁移类型（同样由 `gfp_migratetype()` 确定）。对于 slab 分配，它指设置了 `SLAB_RECLAIM_ACCOUNT` 标志的内存；回收时可通过“收缩器”释放其中未使用的页（不要与 `__GFP_RECLAIM` 混淆）。slab 一章会进一步讨论这一点。

<!-- src: P0077-06 -->
- `__GFP_WRITE`：提示文件支持的内存将被写入。这是放置提示，因为它会在 `prepare_alloc_pages()` 中设置分配上下文里的 `spread_dirty_pages` 标志（后文将详述分配上下文）。该标志将用于把可能变脏的页分散到不同节点，使任何节点的脏页数量都不超过其限额（脏页是发生了修改、需要刷新回磁盘的页）。它只在分配器快速路径上得到遵循；如果没有脏页数足够低的可用节点，这个标志会被忽略。

<!-- src: P0077-07 -->
- `__GFP_HARDWALL`：提示应遵守进程 cgroup 的 `cpuset.mems` 设置，即只能在指定节点上分配（cpuset 是 cgroup 的一项功能，允许用户将进程限制在特定 CPU 和内存节点上）。参见 cgroup v2 管理指南中有关 cpuset 设置的内容。该标志在 `prepare_alloc_pages()` 中设置。注意，cgroup 不在本书讨论范围内。

<!-- src: P0077-08 -->
- `__GFP_THISNODE`：严格要求只能从所请求的节点分配页。`gfp_zonelist()` 使用它将可用内存区限制在指定节点上。

<!-- src: P0077-09 -->
- `__GFP_ACCOUNT`：表示如果启用了 cgroup 的 `kmemcg` 控制器，就应将这个页“记账”到该控制器；若控制器不允许这次分配，就不会进行分配。`__alloc_pages()` 直接引用这个标志。

<!-- page: 78 -->

<!-- src: P0078-01 -->
### 2.6.3 水位线修饰符

<!-- src: P0078-02 -->
这些标志决定分配时如何执行水位线限制，以及与此相关的内存区紧急保留量如何使用：

<!-- src: P0078-03 -->
- `__GFP_ATOMIC`：表示调用者处于原子上下文（例如中断处理程序），因此不能休眠，也不能进行直接回收。分配过程会进行若干调整，以适应这种情形。

<!-- src: P0078-04 -->
- `__GFP_HIGH`：表示这次分配是高优先级的，必须执行才能让系统继续取得进展。它会降低水位线，使更多保留内存可供分配器使用，因为 `__GFP_HIGH` 隐含分配器标志 `ALLOC_HIGH`。

<!-- src: P0078-05 -->
- `__GFP_MEMALLOC`：这是一个极端的标志，因为它使内存区中的全部内存都可用于分配，而不受水位线约束。它用于调用者知道在本次分配之后会立即释放出内存的情形。一般只有内存管理子系统内部才应使用它，否则有将内存彻底耗尽的风险。

<!-- src: P0078-06 -->
- `__GFP_NOMEMALLOC`：明确禁止访问任何紧急内存保留量。如果它与 `__GFP_MEMALLOC` 同时设置，前者会覆盖后者。

<!-- src: P0078-07 -->
### 2.6.4 回收修饰符

<!-- src: P0078-08 -->
这些标志指示分配时允许执行何种回收：

<!-- src: P0078-09 -->
**注意：**回收是通过丢弃文件支持的页和交换到磁盘来收回物理内存的过程，第 11 章会详细讨论。

<!-- src: P0078-10 -->
- `__GFP_IO`：表示可以执行 I/O。回收逻辑在 `may_enter_fs()` 中使用它：当内存位于交换缓冲区（后续章节会介绍）且未设置 `__GFP_FS` 时，它参与判断。规整逻辑也使用它（同样参见讨论规整的章节），由 `try_to_compact_pages()` 检查这一过程能否执行 I/O。当完全不允许执行 I/O 时，应清除此标志。通常通过辅助标志 `GFP_NOIO` 使用它。

<!-- src: P0078-11 -->
- `__GFP_FS`：表示可以执行底层文件系统调用（是否可以执行任何 I/O 由 `__GFP_IO` 决定）。通常在取得文件系统锁时清除此标志，因为分配若导致文件系统操作，可能造成死锁。回收通过 `may_enter_fs()` 检查使用它：如果设置了 `__GFP_FS`，该检查会无条件为真。通常通过辅助标志 `GFP_NOFS` 使用它。

<!-- src: P0078-12; sentence continues on next physical page -->
- `__GFP_DIRECT_RECLAIM`：表示可以执行直接回收；在严重内存压力下，分配器会在分配时立即尝试回收内存。如果分配失败可以接受（例如有后备方案），就应清除此标志。直接

<!-- page: 79 -->

<!-- src: P0079-01; continuation of P0078-12 -->
回收可能会休眠。若清除此标志，就不会调用 OOM 杀手（在 `__alloc_pages_slowpath()` 中检查；回收一章将进一步讨论）。

<!-- src: P0079-02 -->
- `__GFP_KSWAPD_RECLAIM`：表示当内存区到达低水位线时，可由 `kswapd` 内核线程执行间接回收。更多细节见回收一章。

<!-- src: P0079-03 -->
- `__GFP_RECLAIM`：一个辅助标志，可用于判断是否设置了任何回收标志，或者整体启用／禁用回收。它等于 `__GFP_DIRECT_RECLAIM | __GFP_KSWAPD_RECLAIM`。

<!-- src: P0079-04 -->
- `__GFP_RETRY_MAYFAIL`：如果页具有代价高昂的阶（即阶数大于 `PAGE_ALLOC_COSTLY_ORDER`），通常不会重试直接回收。这个标志会覆盖该行为。此外，设置它时不会调用 OOM 杀手（在 `__alloc_pages_may_oom()` 中检查）。

<!-- src: P0079-05 -->
- `__GFP_NORETRY`：只尝试一次直接回收，之后就放弃，即使再次尝试可能取得进展也是如此。若内存不足以满足请求，也不会调用 OOM 杀手。

<!-- src: P0079-06 -->
- `__GFP_NOFAIL`：一种必须极其谨慎使用的激进标志。它与 `__GFP_NORETRY` 完全相反：直接回收会无限循环，直到成功取得一个页。不过，内核仍有一道合理性检查：如果尝试将它用于 2 阶或更高阶的页，就会产生内核警告。

<!-- src: P0079-07 -->
### 2.6.5 操作修饰符

<!-- src: P0079-08 -->
操作修饰符会启用或禁用分配器执行的特定操作：

<!-- src: P0079-09 -->
- `__GFP_NOWARN`：阻止内核输出分配失败警告，最相关的是 `warn_alloc()` 中的警告。通常用于有后备方案的分配，或失败并不异常的分配。

<!-- src: P0079-10 -->
- `__GFP_COMP`：表示如果分配的阶数大于 0，应通过 `prep_compound_page()` 将该页配置为复合页。

<!-- src: P0079-11 -->
- `__GFP_ZERO`：分配页后将内存清零。例如，`get_zeroed_page()` 会使用它。`want_init_on_alloc()` 会检查这个标志；`post_alloc_hook()` 调用 `kernel_init_pages()` 执行实际清零工作。如果设置了 `__GFP_SKIP_ZERO`，则忽略这个标志。

<!-- src: P0079-12 -->
- `__GFP_ZEROTAGS`：将内存标签清零（这是 arm64 特有的内存安全功能），最终由 `tag_clear_highpage()` 实现，而它由 `post_alloc_hook()` 调用。只有设置了 `__GFP_ZERO` 且未设置 `__GFP_SKIP_ZERO` 时才适用。

<!-- src: P0079-13 -->
- `__GFP_SKIP_ZERO`：设置后，即使也设置了相应的 GFP 标志，仍会阻止页和标签清零。只有设置了 `CONFIG_KASAN_HW_TAGS` 时才可用且有意义。

<!-- page: 80 -->

<!-- src: P0080-01 -->
- `__GFP_SKIP_KASAN_UNPOISON`：使 KASAN 在分配页时跳过解除毒化。KASAN 不在本书讨论范围内。只有设置了 `CONFIG_KASAN_HW_TAGS` 时才可用且有意义。

<!-- src: P0080-02 -->
- `__GFP_SKIP_KASAN_POISON`：使 KASAN 在释放页时跳过毒化。KASAN 不在本书讨论范围内。只有设置了 `CONFIG_KASAN_HW_TAGS` 时才可用且有意义。

<!-- src: P0080-03 -->
- `__GFP_NOLOCKDEP`：如果通过 `CONFIG_LOCKDEP` 启用了锁依赖跟踪，这个标志似乎会在 `__need_reclaim()` 中禁用直接回收，以避免在那里执行锁依赖检查。

<!-- src: P0080-04 -->
### 2.6.6 预定义 GFP 标志组合

<!-- src: P0080-05 -->
与其逐个指定标志，使用合理的预定义组合要方便得多。下面逐一考察：

<!-- src: P0080-06 -->
- `GFP_KERNEL`：`__GFP_RECLAIM`、`__GFP_IO`、`__GFP_FS`。标准内核分配，既允许直接回收，也允许间接回收，还允许磁盘 I/O。可能休眠。

<!-- src: P0080-07 -->
- `GFP_HIGHUSER_MOVABLE`：`GFP_HIGHUSER`、`__GFP_MOVABLE`、`__GFP_SKIP_KASAN_POISON`。这是典型的用户态分配，由 `do_anonymous_page()` 调用 `alloc_zeroed_user_highpage_movable()` 执行；更常见的是使用架构专用的实现，例如 x86-64 和 arm64 都有 `alloc_zeroed_user_highpage_movable()`。二者都将此标志与 `__GFP_ZERO` 组合，以执行清零。在现代 64 位系统中，高端内存的概念不适用，因此这里对它的引用没有实际意义。

<!-- src: P0080-08; list item misclassified as code -->
- `GFP_HIGHUSER`：`GFP_USER`、`__GFP_HIGHMEM`。在现代 64 位系统上等同于 `GFP_USER`。

<!-- src: P0080-09 -->
- `GFP_USER`：`__GFP_RECLAIM`、`__GFP_IO`、`__GFP_FS`、`__GFP_HARDWALL`。用于通常会由内核和用户态双方访问的分配（因为它没有将内存标记为可移动）。它也是其他用户态分配所用标志集合的基础。除启用了 hardwall、从而允许使用 cpuset 之外，它与内核分配相同。

<!-- src: P0080-10 -->
- `GFP_ATOMIC`：`__GFP_ATOMIC`、`__GFP_HIGH`、`__GFP_KSWAPD_RECLAIM`。用于调用者不能休眠（例如处于中断上下文）的条件下进行分配；但仍允许间接回收，且应将分配标为高优先级。

<!-- src: P0080-11; list item misclassified as code -->
- `GFP_KERNEL_ACCOUNT`：`GFP_KERNEL`、`__GFP_ACCOUNT`。带 `kmemcg` 记账的内核分配。

<!-- src: P0080-12 -->
- `GFP_NOWAIT`：`__GFP_KSWAPD_RECLAIM`。只允许间接回收，在直接回收时完全禁用 I/O 和文件系统访问，适用于分配过程绝对不能容忍延迟的情形。

<!-- src: P0080-13 -->
- `GFP_NOIO`：`__GFP_RECLAIM`。与 `GFP_KERNEL` 相同，但未设置 `__GFP_IO` 和 `__GFP_FS`，因此直接回收时完全不允许 I/O。通常不应直接使用它，而应通过 `memalloc_noio_save()` 设置、通过 `memalloc_noio_restore()` 撤销。

<!-- page: 81 -->

<!-- src: P0081-01 -->
- `GFP_NOFS`：`__GFP_RECLAIM`、`__GFP_IO`。它会进行直接回收，也可能执行 I/O（因而可能休眠），但不会使用底层文件系统接口。这通常适用于已持有文件系统锁、而回收过程使用文件系统接口可能造成死锁的情形。与 `GFP_NOIO` 一样，不应直接使用它，而应通过 `memalloc_nofs_save()` 设置、通过 `memalloc_nofs_restore()` 撤销。

<!-- src: P0081-02 -->
- `GFP_DMA`：`__GFP_DMA`。完全不执行回收，并从 `ZONE_DMA` 分配。用于非常老式的设备内存分配。对于将全部内存都置于 `ZONE_DMA` 的架构，这一指定的意义较小。

<!-- src: P0081-03 -->
- `GFP_DMA32`：`__GFP_DMA32`。完全不执行回收，并从 `ZONE_DMA32` 分配。用于设备地址总线宽度为 32 位的设备内存分配。

<!-- src: P0081-04 -->
- `GFP_TRANSHUGE_LIGHT`：`GFP_HIGHUSER_MOVABLE`、`__GFP_COMP`、`__GFP_NOMEMALLOC`、`__GFP_NOWARN`，并屏蔽 `__GFP_RECLAIM`。用于透明大页（THP）分配；更多细节见大页一章。这个轻量版本不尝试回收，设计目标是在分配失败时快速失败。

<!-- src: P0081-05; list item misclassified as code -->
- `GFP_TRANSHUGE`：`GFP_TRANSHUGE_LIGHT`、`__GFP_DIRECT_RECLAIM`。另一种 THP 标志，额外启用直接回收。

<!-- src: P0081-06 -->
### 2.6.7 Memalloc 标志

<!-- src: P0081-07 -->
可以指定进程专属标志；只要这些标志处于设置状态，就会调整分配时的 GFP 标志。它们用于进程无法执行某些操作的情形。除 `PF_MEMALLOC` 外，GFP 修改由 `current_gfp_context()` 应用。进程标志如下：

<!-- src: P0081-08 -->
- `PF_MEMALLOC_NOIO`：清除 `__GFP_IO` 和 `__GFP_FS` 标志，禁用直接回收中的全部 I/O 和文件系统访问。由 `memalloc_noio_save()` 设置，由 `memalloc_noio_restore()` 恢复。

<!-- src: P0081-09 -->
- `PF_MEMALLOC_NOFS`：清除 `__GFP_FS`，禁用直接回收中的全部文件系统访问。由 `memalloc_nofs_save()` 设置，由 `memalloc_nofs_restore()` 恢复。

<!-- src: P0081-10; two list items misclassified as one code fence -->
- `PF_MEMALLOC_PIN`：清除 `__GFP_MOVABLE`，确保迁移类型不会是 `MIGRATE_MOVABLE`。由 `memalloc_pin_save()` 设置，由 `memalloc_pin_restore()` 恢复。
- `PF_MEMALLOC`：阻止发生回收（在 `__need_reclaim()` 中检查），并忽略水位线（在 `__gfp_pfmemalloc_flags()` 中设置分配标志 `ALLOC_NO_WATERMARKS`）。由 `memalloc_noreclaim_save()` 设置，由 `memalloc_noreclaim_restore()` 恢复。

<!-- page: 82 -->

<!-- src: P0082-01 -->
## 2.7 伙伴分配器

<!-- src: P0082-02 -->
### 2.7.1 算法

<!-- src: P0082-03 -->
支撑内核物理内存分配的关键算法是伙伴分配器。从概念上说，这是一个以 2 的幂大小的内存块进行分配的简单算法，而且能够在内存块释放时迅速将其合并，如前一章关于分配器的讨论所述。

<!-- src: P0082-04 -->
简要回顾一下：其思路是，最初将可用内存划分为尽可能大的、大小为 2 的幂的内存块，但不超过上限 `MAX_ORDER - 1`。内核的伙伴分配器分配的是内存基本页（slab 分配器允许分配更小的大小，详见下一章有关 slab 分配器的内容）。每种大小为 2 的幂的内存块都有一个“阶”，对应 2^阶 个基本页。

<!-- src: P0082-05 -->
每个节点、内存区、阶和迁移类型都维护一条独立的空闲链表。分配内存时，分配器先尝试从请求的阶分配。如果该大小没有可用内存块，就检查各个大于请求阶数的空闲链表，直到找到可用内存块。如果仍失败，再尝试不同的迁移类型（详见第 2.8.6 节）。

<!-- src: P0082-06 -->
此时，将内存块分成两部分，以便向 `order - 1` 阶的空闲链表添加两个页块。每个拆分所得内存块都是另一个的伙伴。重复这一过程，直到所需阶数的页可用。

<!-- src: P0082-07 -->
伙伴分配器真正的“妙处”，在于能根据一个内存块的 PFN 快速确定其伙伴的 PFN。为此，我们保证每个内存块都按自身大小对齐。这样，确定一个较大内存块拆分所得两个内存块的地址就非常简单。例如，将 PFN 为 `0b01011000` 的 3 阶内存块拆成两个 2 阶内存块，就会得到 PFN 分别为 `0b01011000` 和 `0b01011100` 的两个伙伴。

<!-- src: P0082-08 -->
这使我们能够在常数时间内轻松确定内存块的“伙伴”：只需翻转阶数所对应位置的位。例如，在上述例子中翻转第 2 位，就会按预期将 `0b01011000` 映射为伙伴 `0b01011100`，也会将 `0b01011100` 映射回伙伴 `0b01011000`。伙伴分配器还有一项便利性质：对两个伙伴的 PFN 执行按位与，就能得到合并后内存块的 PFN；该操作清除阶位，留下两个地址中较低的一个，现在它代表合并后 `order + 1` 阶的整个内存块。例如，`0b01011100` 与 `0b01011000` 合并后的 PFN 是 `0b01011000`。在程序中实现位翻转，需要使用按位异或运算；`__find_buddy_pfn()` 便这样做，如清单 2-45 所示。

<!-- src: P0082-09 -->
```text
307  static inline unsigned long
308  __find_buddy_pfn(unsigned long page_pfn, unsigned int order)
309  {
310          return page_pfn ^ (1 << order);
311  }
```

<!-- page: 83 -->

<!-- src: P0083-01; source caption extracted as code -->
**清单 2-45：`mm/internal.h`：`__find_buddy_pfn()`**

<!-- src: P0083-02 -->
释放页时，我们也会尝试合并它们。这正是伙伴分配器算法的优美之处：每个内存块要么处于最大阶，要么已被拆成两块，因此我们只需尝试将它与伙伴合并，再尝试将合并后的内存块与其伙伴合并，依此类推，直到得到尽可能大的内存块；这恰好是分配时拆分过程的逆过程。

<!-- src: P0083-03 -->
由于查找伙伴极其简单，这一过程可以很快完成，整个操作的时间复杂度为 `O(MAX_ORDER)`。

<!-- src: P0083-04 -->
取得伙伴页的实际过程还要多做一点工作，如清单 2-46 所示。

<!-- src: P0083-05 -->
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

<!-- src: P0083-06 -->
这个函数同时取得伙伴的 PFN 及其 `struct page`。注意，`__buddy_pfn - pfn` 可能发生无符号下溢（所有值都是无符号的），但这是有意为之：伙伴的 PFN 可能大于，也可能小于当前页的 PFN。这里的关键是调用 `page_is_buddy()`：它检查伙伴页是否确实存在且可用，如清单 2-47 所示。

<!-- src: P0083-07; exact code continues on next physical page -->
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

<!-- src: P0084-01; exact source code continuation -->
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

<!-- src: P0084-02 -->
考察其中的逻辑：

<!-- src: P0084-03 -->
1. 保护页不在本章讨论范围内（而且只有设置了 `CONFIG_DEBUG_PAGEALLOC` 时才有意义），因此先不考虑它们。我们首先通过 `PageBuddy()` 检查页是否由伙伴页分配器管理。这应能覆盖伙伴页不可用的所有情形。

<!-- src: P0084-04 -->
2. 接着通过 `buddy_order()` 检查候选伙伴页与我们要为其寻找伙伴的页是否确实具有相同阶数。伙伴页将阶数存储在 `struct page` 的 `private` 字段中，这个函数会取出该值。

<!-- src: P0084-05 -->
3. 最后，确保这两个伙伴不会跨越内存区边界。

<!-- src: P0084-06 -->
有关伙伴分配器算法的详细讨论，参见前一章关于分配器的内容。

<!-- src: P0084-07 -->
### 2.7.2 空闲链表

<!-- src: P0084-08 -->
空闲链表按节点、内存区、阶和迁移类型细分。

<!-- src: P0084-09 -->
节点元数据保存在 `pg_data_t` 对象中；它的 `pg_data_t->node_zones[MAX_NR_ZONES]` 字段包含以 `struct zone` 表示的各内存区数据。

<!-- src: P0084-10 -->
每个 `struct zone` 的 `struct zone->free_area[MAX_ORDER]` 字段都是一个 `struct free_area` 数组，针对每种页阶数保存一条空闲链表，并由 `spinlock_t` 类型的 `lock` 字段保护。

<!-- page: 85 -->

<!-- src: P0085-01 -->
需要注意，一个内存区（本质上是一段物理地址范围）可能被细分到多个 `struct zone` 对象中，因为每个节点所包含的该内存区部分都有自己的对象。

<!-- src: P0085-02 -->
清单 2-48 展示了 `struct free_area` 类型。

<!-- src: P0085-03 -->
```text
105  struct free_area {
106          struct list_head        free_list[MIGRATE_TYPES];
107          unsigned long           nr_free;
108  };
Listing 2-48: include/linux/mmzone.h: struct free_area
```

<!-- src: P0085-04 -->
它只包含按迁移类型划分的空闲链表表头，以及空闲内存块的计数。空闲链表由 `struct page` 对象组成，这些对象使用 `struct page->lru` 字段保存链表节点。

<!-- src: P0085-05 -->
通过 `add_to_free_list()` 和 `add_to_free_list_tail()` 将页加入空闲链表，通过 `move_to_free_list()` 将页移至另一条空闲链表，通过 `del_page_from_free_list()` 从空闲链表删除页。

<!-- src: P0085-06 -->
### 2.7.3 每 CPU 空闲页（PCP）／页集

<!-- src: P0085-07 -->
除了核心空闲链表，系统还为低阶页提供了一个由每 CPU 空闲链表构成的额外“缓存”，使分配无需获取锁即可高效进行。这些链表保存在 `struct zone->per_cpu_pageset` 字段所指向的 `struct per_cpu_pages` 对象中。每 CPU 页简称 PCP，每个 CPU 的 PCP 集合称为其页集。

<!-- src: P0085-08 -->
每次物理页分配都会先尝试从页集中的页分配，每次释放也会先尝试将页释放到页集中。这些页实际上处于一种悬而未决的状态（并未真正释放），作为分配与实际空闲链表之间的缓存，以优化性能。

<!-- src: P0085-09 -->
**注意：**可以通过 `/proc/zoneinfo` 获取各内存区的 `pagestat` 统计信息。

<!-- src: P0085-10 -->
清单 2-49 展示了 `struct per_cpu_pages` 类型。

<!-- src: P0085-11; listing caption on next PDF page -->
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

<!-- src: P0086-01; source caption extracted as code -->
**清单 2-49：`include/linux/mmzone.h`：`struct per_cpu_pages`**

<!-- src: P0086-02 -->
它存放在 `struct zone` 类型中，系统中的每个 CPU 都有一个条目。每 CPU 数据本质上是一个按 CPU 索引的数据数组（为了避免伪共享，按缓存行大小对齐）。通常由 `alloc_percpu()` 分配，并通过 `per_cpu_ptr()` 或更方便的 `this_cpu_ptr()` 引用。清单 2-50 展示了 `struct zone` 的每 CPU 页集字段。

<!-- src: P0086-03 -->
```text
515  struct zone {
...
539          struct per_cpu_pages    __percpu *per_cpu_pageset;
...
683  } ____cacheline_internodealigned_in_smp;
Listing 2-50: include/linux/mmzone.h: struct zone per_cpu_pageset field
```

<!-- src: P0086-04 -->
启动早期，`build_all_zonelists_init()` 会初始化这些条目；它最初使用 `boot_pageset`，直到内存管理器初始化完成。

<!-- src: P0086-05 -->
内存管理器初始化后，使用 `setup_zone_pageset()` 通过 `alloc_percpu()` 分配页集，覆盖初始启动值，并通过 `per_cpu_pages_init()` 和 `zone_set_pageset_high_and_batch()` 对其初始化。

<!-- src: P0086-06 -->
释放页时，只要页的阶数不至于过于昂贵，就会将其加入页集（下一节有关释放的内容会详细讨论）；允许的阶数包括 `PAGE_ALLOC_COSTLY_ORDER` 在内，而它目前设为 3。这意味着 0、1、2、3 阶页都可以成为页集的一部分。`pcp_allowed_order()` 用于判断 PCP 是否允许某个页阶数。

<!-- src: P0086-07 -->
`NR_PCP_LISTS` 指定每个页集中的链表数量，等于允许用于 PCP 的迁移类型数 `MIGRATE_PCPTYPES` 乘以 `PAGE_ALLOC_COSTLY_ORDER + 1`（即支持的阶数数量），再加上 `NR_PCP_THP`；如果设置了 `CONFIG_TRANSPARENT_HUGEPAGE`，后者为 1。这为所有受支持的迁移类型和页阶数提供空闲链表（还额外提供一个用于透明大页的“阶”；更多内容见大页一章）。下面逐一考察各字段：

<!-- src: P0086-08 -->
- `lock`：保护 `lists` 字段的锁，通常通过 `pcp_spin_lock_irqsave()` 或 `pcp_spin_trylock_irqsave()` 获取，通过 `pcp_spin_unlock_irqrestore()` 释放。注意，我们会禁用 IRQ，因为 `free_pcppages_bulk()` 要求如此（进一步说明见 `drain_zone_pages()` 中的注释）。

<!-- src: P0086-09 -->
- `count`：页集中基本页数量的简单计数（将页释放到页集时，计数增加 2^阶；从页集分配页时，计数减少 2^阶）。

<!-- src: P0086-10; item continues on next physical page -->
- `high`：表示允许保存在此页集中的页的高水位线。若超过该值，就将页排回普通空闲链表。读取这一值时不会直接访问字段，而是通过 `nr_pcp_high()`；该函数或者返回 `high` 的值，或者返回一个更低的值，具体取决于该内存区是否

<!-- page: 87 -->

<!-- src: P0087-01; continuation of P0086-10 -->
正在回收／页集中是否存在过多高阶页。该字段由 `pageset_update()` 更新。设置它时，可以通过 `zone_highsize()` 使用默认值——内存区“低水位线”除以 CPU 数量，其中低水位线是开始回收之前允许内存区保留的空闲页数；也可以通过可调参数 `vm.percpu_pagelist_high_fraction` 设置。

<!-- src: P0087-02 -->
- `batch`：决定某个迁移类型／阶的链表为空时，至少向该链表分配多少个基本页，以及超过高水位线时向普通空闲链表送回多少个基本页。实际分配数量由 `__rmqueue_pcplist()` 决定，实际送回数量由 `nr_pcp_free()` 决定。该字段由 `zone_batchsize()` 设置为 1 MiB 与内存区受管理页数的 0.1% 两者中的较小值。

<!-- src: P0087-03 -->
- `free_factor`：从页集分配页时除以 2，将页释放到页集时乘以 2 的一个值。把页集中的页送回普通空闲链表时，会用 2^`free_factor` 乘以 `batch`。如果此值大于零，那么将 1 阶或更高阶的页释放到页集时，我们总会把页送回普通空闲链表，以减少高阶碎片。更多细节见下一节。这是一种指数退避形式。

<!-- src: P0087-04 -->
- `expire`：`refresh_cpu_vm_stats()` 使用该字段，在经过一段延迟后，排出远端内存区的一个批次页集页（远端内存区所在的节点不是执行刷新的核心所处的节点）。

<!-- src: P0087-05 -->
- `lists`：包含针对所有受支持迁移类型和阶的 PCP 空闲链表。链表中的元素是通过 `lru` 字段连接起来的 `struct page` 对象。

<!-- src: P0087-06 -->
## 2.8 分配器实现

<!-- src: P0087-07 -->
### 2.8.1 分配器示意图

<!-- src: P0087-08 -->
下面列出最终会调用物理页分配器的函数。分配器的底层关键函数是 `__alloc_pages()`；`__alloc_pages_bulk()` 则是同一逻辑的另一版本，专为高效批量分配多个页而设计，如图中的原文未解析交叉引用“Figure ??”所示。

<!-- page: 88 -->

<!-- src: P0088-01, P0088-02, P0088-03, P0088-04, P0088-05; PDF diagram labels -->
图中的分支标注为 `Node?`（节点？）、`no`（否）、`yes`（是）及 `If fails`（如果失败）；各函数名称和箭头关系见下方原页快照。

<!-- src: P0088-06 -->
**图 2-13：内核中的物理页分配**

<!-- src: P0088-07 -->
注意：

<!-- src: P0088-08 -->
- 图中灰色背景表示已导出的函数。

<!-- src: P0088-09 -->
- 图中深色边框表示所有其他函数最终到达的关键函数。

<!-- src: P0088-10 -->
如图所示，所有非批量的物理内存分配最终都由 `__alloc_pages()` 执行。因此，为了理解内核中的物理内存分配，它是需要分析的关键函数，如清单 2-51 所示。

<!-- src: P0088-11 -->
```text
5513 struct page *__alloc_pages(gfp_t gfp, unsigned int order, int preferred_nid,
5514                                                          nodemask_t *nodemask)
Listing 2-51: mm/page_alloc.c: __alloc_pages() prototype
```

<!-- src: P0088-12 -->
`gfp` 字段指定 GFP 标志，包括内存区指定；`order` 指定所需的页阶数（若大于 0，该函数返回复合页）；`preferred_nid` 指定分配的首选节点；`nodemask` 指定可以在哪些节点上分配内存。`nodemask_t` 类型是大小等于 `MAX_NUMNODES` 的位图。

<!-- src: P0088-13 -->
然后，它通过 `prepare_alloc_pages()` 和 `current_gfp_context()`，利用这些参数生成贯穿分配过程的一组基础参数。由此得到的初始值为：

<!-- src: P0088-14; extracted list misclassified as code -->
- `order = order`
- `alloc_gfp = gfp`，并进行以下调整：
  - 若设置了 `PF_MEMALLOC_NOIO`／`PF_MEMALLOC_NOFS`，则与 `~__GFP_FS` 按位与。
  - 若设置了 `PF_MEMALLOC_NOIO`，则与 `~__GFP_IO` 按位与。
  - 若设置了 `PF_MEMALLOC_PIN`，则与 `~__GFP_MOVABLE` 按位与。

<!-- src: P0088-15 -->
![PDF 第 88 页图 2-13 原页快照](../images/page-0088-vector-snapshot.png)

<!-- page: 89 -->

<!-- src: P0089-01, P0089-02; source list broken across code fence and heading -->
- `alloc_flags = ALLOC_WMARK_LOW`，并作以下调整：
  - 若设置了原文所称的 `__GFP_KSWAP_RECLAIM`，则按位或上 `ALLOC_KSWAPD`。
  - 若 `ZONE_NORMAL` 和 `ZONE_DMA32` 均有内存，则按位或上 `ALLOC_NOFRAGMENT`。
  - 若启用了 cpuset，且中断上下文／节点掩码已设置，则按位或上 `ALLOC_CPUSET`。

<!-- src: P0089-03; source list misclassified as code -->
- `ac = struct alloc_context`，其中：
  - `zonelist = node_zonelist(preferred_nid, gfp)`
  - `migratetype = gfp_migratetype(gfp)`
  - `highest_zoneidx = gfp_zone(gfp)`
  - `spread_dirty_pages = gfp & __GFP_WRITE`
  - `preferred_zoneref = first_zones_zonelist(zonelist, highest_zoneidx, nodemask)`
  - `nodemask = nodemask`；若启用了 cpuset、不处于中断上下文且未指定节点掩码，则为 `cpuset_current_mems_allowed`。

<!-- src: P0089-04 -->
下面快速浏览 `__alloc_pages()`，并考察分配物理内存所涉及的整个调用栈，如图 2-14 所示。

<!-- src: P0089-05, P0089-06, P0089-07, P0089-08, P0089-09; PDF flowchart labels -->
先初始化 GFP 标志和分配标志，再尝试通过 `get_page_from_freelist()` 分配。若成功，返回 `struct page`；若失败，则重置 `gfp`、`nodemask` 和 `spread_dirty_pages`，再尝试通过 `__alloc_pages_slowpath()` 分配。

<!-- src: P0089-10 -->
**图 2-14：`__alloc_pages()` 示意图**

<!-- src: P0089-11 -->
初始化标志时，先应用全局 GFP 掩码 `gfp_allowed_mask`（通常只在启动期间适用），再通过 `current_gfp_context()` 取得任何进程专属的 memalloc 标志设置，调用 `prepare_alloc_pages()` 建立一个 `struct alloc_context` 对象并可能修改分配标志，最后应用 `alloc_flags_nofragment()`，以避免 `ZONE_DMA32` 中出现碎片。

<!-- src: P0089-12 -->
这些标志及其初始值的最终结果见上一页。

<!-- src: P0089-13 -->
注意，此处不考察 `__alloc_pages_slowpath()`；我们将在第 11 章回收部分的清单 11-1 中讨论它，因为直接回收在这里发生。

<!-- src: P0089-14 -->
![PDF 第 89 页图 2-14 原页快照](../images/page-0089-vector-snapshot.png)

<!-- page: 90 -->

<!-- src: P0090-01, P0090-02, P0090-03, P0090-04, P0090-05, P0090-06, P0090-07, P0090-08, P0090-09, P0090-10, P0090-11, P0090-12, P0090-13, P0090-14, P0090-15, P0090-16, P0090-17, P0090-18, P0090-19; PDF flowchart labels and paths -->
图 2-15 从 `ac->preferred_zoneref` 开始，依次取得 `ac->zonelist` 中的下一个内存区；若没有剩余内存区，返回 `NULL`。如果启用了 cpuset 且设置了 `ALLOC_CPUSET`，通过 `__cpuset_node_allowed()` 检查关联该节点的 CPU 是否被允许；不允许则继续循环。若启用了分散脏页，通过 `node_dirty_ok()` 检查是否仍在限额内；超限也继续循环。若设置 `ALLOC_NOFALLBACK`、在线节点多于一个，且当前查看的内存区不在首选节点上，则检查是否在本地节点；若否，重置循环。然后通过 `zone_watermark_fast()` 检查内存区空闲页是否高于水位线，以及是否未设置 `ALLOC_NO_WATERMARKS`。水位线检查失败时尝试 `node_reclaim()`；回收失败则继续循环，成功则进入后续分配。通过 `rmqueue()` 从该内存区取页；若失败则继续循环。成功后通过 `prep_new_page()` 准备页，并可能通过 `reserve_highatomic_pageblock()` 保留页块，最后返回 `struct page`。图中的所有是／否分支和回环见原页快照。

<!-- src: P0090-20 -->
![PDF 第 90 页图 2-15 原页快照](../images/page-0090-vector-snapshot.png)

<!-- page: 91 -->

<!-- src: P0091-01, P0091-02, P0091-03, P0091-04, P0091-05, P0091-06, P0091-07 -->
图 2-16 先通过 `pcp_allowed_order()` 检查该阶数能否使用 PCP 链表。若可以，调用 `rmqueue_pcplist()`；若不能，调用 `rmqueue_buddy()`，随后检查内存区是否处于水位线提升状态。若已提升，则唤醒 `kswapd`；否则直接返回页。唤醒之后也返回页。

<!-- src: P0091-08 -->
**图 2-16：`rmqueue()` 示意图**

<!-- src: P0091-09, P0091-10, P0091-11, P0091-12, P0091-13, P0091-14, P0091-15, P0091-16, P0091-17, P0091-18, P0091-19, P0091-20, P0091-21, P0091-22, P0091-23, P0091-24, P0091-25, P0091-26 -->
图 2-17 中，先取得 `zone->lock`，检查是否为较高阶分配且设置了 `ALLOC_HARDER`。若是，先通过 `__rmqueue_smallest()` 尝试从 `MIGRATE_HIGHATOMIC` 分配；若不成功，或上述条件不成立，则通过 `__rmqueue()` 分配。成功后释放 `zone->lock`、更新内存区空闲页统计并执行 `check_new_pages()`。如果检查不通过，则回到取页步骤；通过则更新内存区 NUMA 统计并返回页。分配失败时释放 `zone->lock`，返回 `NULL`。具体分支与回环见原页快照。

<!-- src: P0091-27 -->
**图 2-17：`rmqueue_buddy()` 示意图**

<!-- src: P0091-28 -->
`__rmqueue()` 只是对 `__rmqueue_smallest()` 的简单包装，额外增加的逻辑是：若后者失败，就回退到 `__rmqueue_fallback()`，从其他迁移类型窃取页，如图 2-18 所示。

<!-- src: P0091-29 -->
![PDF 第 91 页图 2-16、图 2-17 原页快照](../images/page-0091-vector-snapshot.png)

<!-- page: 92 -->

<!-- src: P0092-01, P0092-02, P0092-03, P0092-04, P0092-05 -->
图 2-18 先通过 `__rmqueue_smallest()` 取页；成功则返回该页，失败则从 `__rmqueue_fallback()` 取页。

<!-- src: P0092-06 -->
**图 2-18：`__rmqueue()` 示意图。**`rmqueue_pcplist()` 是从 PCP 链表取页的简单机制，因此没有太大必要为它绘制示意图。下面考察 `__rmqueue_smallest()`，因为它才是实际从空闲链表取页的地方，如图 2-19 所示。

<!-- src: P0092-07, P0092-08, P0092-09, P0092-10, P0092-11, P0092-12, P0092-13, P0092-14, P0092-15, P0092-16 -->
图 2-19 先将 `current_order` 设置为请求的阶数，再检查它是否有效（低于 `MAX_ORDER`）；若无效，返回 `NULL`。若有效，就通过 `get_page_from_free_area()` 尝试从当前阶的空闲链表取页。若未取到页，递增 `current_order` 并重新检查；若取到页，就通过 `expand()` 拆分伙伴，最后返回请求阶数的页。

<!-- src: P0092-17 -->
**图 2-19：`__rmqueue_smallest()` 示意图**

<!-- src: P0092-18 -->
图中的原文未解析交叉引用“Figure ??”展示了逻辑相当简单的 `expand()`。

<!-- src: P0092-19 -->
![PDF 第 92 页图 2-18、图 2-19 原页快照](../images/page-0092-vector-snapshot.png)

<!-- page: 93 -->

<!-- src: P0093-01, P0093-02, P0093-03; flowchart labels -->
图 2-20 检查是否还能拆分页（当前阶数大于请求阶数）。若能，则通过 `add_to_free_list()` 将页的后半部分加入空闲链表，将页阶数减一，并调用 `set_buddy_order()`；随后重复检查。

<!-- src: P0093-04 -->
**图 2-20：`expand()` 示意图**

<!-- src: P0093-05 -->
最后考察 `__rmqueue_fallback()`：当所需迁移类型没有可用页，必须从另一种迁移类型“窃取”页时，就会调用它，如图 2-21 所示。

<!-- src: P0093-06 -->
![PDF 第 93 页图 2-20 原页快照](../images/page-0093-vector-snapshot.png)

<!-- page: 94 -->

<!-- src: P0094-01, P0094-02, P0094-03, P0094-04, P0094-05, P0094-06, P0094-07, P0094-08, P0094-09, P0094-10, P0094-11, P0094-12, P0094-13, P0094-14, P0094-15, P0094-16, P0094-17, P0094-18; flowchart labels and paths -->
图 2-21 先检查是否设置了 `ALLOC_NOFRAGMENT`：若设置，将 `min_order` 设为页块阶；否则设为请求阶。接着把 `current_order` 设为 `MAX_ORDER - 1`，按阶数递减的顺序循环。若 `current_order < min_order`，返回 `false`；否则调用 `find_suitable_fallback()`。若未找到合适的后备迁移类型，则递减 `current_order` 后重试。若找到了，还要检查一个边界情形：不能直接窃取、请求类型为 `MIGRATE_MOVABLE`，且找到的页阶数高于请求阶数。如果符合这一情形，改找阶数最小的可窃取页；否则直接通过 `steal_suitable_fallback()` 窃取页。具体分支和回环见原页快照。

<!-- src: P0094-19 -->
**图 2-21：`__rmqueue_fallback()` 示意图**

<!-- src: P0094-20 -->
这里的关键是：通常会从另一种迁移类型“窃取”尽可能大的页。如果能取得页块大小或更大的页，就可以直接转换整个页块，而不产生碎片。

<!-- src: P0094-21; heading misclassified as code -->
### 2.8.2 `__alloc_pages()`

<!-- src: P0094-22 -->
清单 2-52 展示了实际函数（已去掉本书范围之外的 memcg 和跟踪点逻辑）。

<!-- src: P0094-23; listing continues on next PDF page -->
```text
5510 /*
5511   * This is the 'heart' of the zoned buddy allocator.
```

<!-- src: P0094-24 -->
![PDF 第 94 页图 2-21 原页快照](../images/page-0094-vector-snapshot.png)

<!-- page: 95 -->

<!-- src: P0095-01; exact code continues next page -->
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

<!-- src: P0096-01; exact source code continuation -->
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

<!-- src: P0096-02 -->
顶层逻辑如下：

<!-- src: P0096-03 -->
1. 检查指定的阶数是否在允许范围内（0 至 `MAX_ORDER - 1`）。

<!-- src: P0096-04 -->
2. 用 `gfp_allowed_mask` 掩蔽 `gfp`；这只在启动早期和电源状态转换时有意义。

<!-- src: P0096-05 -->
3. 调用 `current_gfp_context()`，根据当前线程是否设置了 memalloc 标志来调整 GFP 标志。当线程在某些分配类型不能获准的上下文中执行分配时，会在其 `flags` 字段设置这些标志：

<!-- src: P0096-06 -->
   - `PF_MEMALLOC_NOIO`：清除 `__GFP_IO` 和 `__GFP_FS`，意味着分配期间不能执行 I/O 或底层文件系统操作。在分配期间持有文件系统锁时，这对于避免死锁很重要。由 `memalloc_noio_save()` 设置，由 `memalloc_noio_restore()` 清除。
   - `PF_MEMALLOC_NOFS`：类似于 `PF_MEMALLOC_NOIO`，但约束较弱；它清除 `__GFP_FS`，意味着分配期间不能执行底层文件系统操作。由 `memalloc_nofs_save()` 设置，由 `memalloc_nofs_restore()` 清除。
   - `PF_MEMALLOC_PIN`：通过清除 GFP 标志 `__GFP_MOVABLE`，防止所分配内存成为可移动内存。由 `memalloc_pin_save()` 设置，由 `memalloc_pin_restore()` 清除。目前仅在 `__gup_longterm_locked()` 中使用。

<!-- src: P0096-07 -->
4. 将 GFP 标志复制到 `alloc_gfp` 后，调用 `prepare_alloc_pages()`；该函数设置 `alloc_gfp`、`alloc_flags` 和 `struct alloc_context` 对象 `ac`。这三个值作为快速路径分配尝试的参数。在某些情况下，这一步可能失败。

<!-- src: P0096-08 -->
5. 若 `alloc_flags_nofragment()` 认为有必要，则更新 `alloc_flags`，设置 `ALLOC_NOFRAGMENT`，以避免内存区之间的内存碎片化。

<!-- page: 97 -->

<!-- src: P0097-01; source numbered list misclassified as code -->
6. 使用 `alloc_gfp`、`order`、`alloc_flags` 和 `ac` 作为参数，通过 `get_page_from_freelist()` 尝试快速路径分配。

<!-- src: P0097-02 -->
7. 当且仅当这一步失败时，才将原始 `gfp` 标志恢复到 `alloc_gfp`，禁用脏页分散，重置允许使用的节点掩码，并调用 `__alloc_pages_slowpath()` 执行慢速路径分配。其中的大部分逻辑属于直接内存回收，回收一章会对此加以讨论。

<!-- src: P0097-03 -->
对于大多数分配，可以把这一过程简化为：根据输入参数生成 `struct alloc_context`；尝试快速路径；如果失败，再尝试慢速路径。

<!-- src: P0097-04 -->
清单 2-53 展示了 `struct alloc_context`。

<!-- src: P0097-05 -->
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

<!-- src: P0098-01 -->
这个数据结构会贯穿所有分配路径。下面逐一考察各字段：

<!-- src: P0098-02 -->
- `zonelist`：`struct zonelist` 是将依次尝试用于分配的内存区列表。分配期间所用的内存区列表决定会尝试哪些内存区。有两种可能的列表：包含所有可用内存区的列表，以及只包含 `preferred_nid` 节点上可用内存区的列表。快速路径分配时由 `node_zonelist()` 决定：默认选择 `ZONELIST_FALLBACK`（即包含所有节点内存区的列表）；如果指定了 `__GFP_THISNODE`，则选择 `ZONELIST_NOFALLBACK`（即只包含所选节点内存区的列表）。

<!-- src: P0098-03 -->
- `nodemask`：通常直接传递给 `__alloc_pages()` 的 `nodemask` 参数。如果启用了 cgroup 的 cpuset 功能，在任务上下文（即非中断上下文）中又未提供 `nodemask`，则改为全局的 `cpuset_current_mems_allowed`。

<!-- src: P0098-04 -->
- `highest_zoneidx`：要考察的最高内存区类型（例如 `ZONE_DMA32`）的索引，由 GFP 标志通过 `gfp_zone()` 确定。这取决于第 2.6.1 节所述的物理地址内存区修饰符。它就是本次分配请求的内存区，即分配器原本打算从中分配的内存区。

<!-- src: P0098-05 -->
- `preferred_zoneref`：这个字段最后设置，决定遍历各内存区时首先查看哪个内存区。它使用 `first_zones_zonelist()`，在 `ac->zonelist` 中寻找第一个位于 `ac->highest_zoneidx` 或其下方、且存在于 `ac->nodemask` 指定节点上的内存区。

<!-- src: P0098-06 -->
- `migratetype`：分配的迁移类型，由 `gfp_migratetype()` 根据第 2.6.2 节所述的 GFP 页可移动性标志确定。在启动早期，还有一个全局变量 `page_group_by_mobility_disabled` 可能影响可移动性；但对于普通分配，不必考虑它。

<!-- src: P0098-07; list item misclassified as code -->
- `spread_dirty_pages`：如果设置了 `__GFP_WRITE`，则设为真。

<!-- src: P0098-08 -->
清单 2-54 展示了 `prepare_alloc_pages()` 如何执行这些操作（省略了本书范围之外的 CMA 代码）。

<!-- src: P0098-09; listing continues next physical page -->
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

<!-- src: P0099-01; exact source code continuation -->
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

<!-- src: P0099-02 -->
总体逻辑基本遵循上面对 `struct alloc_context` 字段的说明，但有一些细节：如果启用了 cgroup cpuset，就会在 GFP 标志中设置 `__GFP_HARDWALL`；若不处于任务上下文，或者已指定 `nodemask`，还会在分配标志中设置 `ALLOC_CPUSET`（分配标志将在后文进一步讨论）。

<!-- src: P0099-03 -->
此外，会调用 `should_fail_alloc_page()`，在设置了 `CONFIG_FAIL_PAGE_ALLOC` 时判断是否应使一次页故障失败。最终调用的是 `__should_fail_alloc_page()`。该功能在通过 `CONFIG_FAULT_INJECTION` 启用故障注入时可用，但这超出本书范围（更多细节见故障注入文档）。

<!-- src: P0099-04; source prose misclassified as code -->
调用 `prepare_alloc_pages()` 之前，`__alloc_pages()` 将 `alloc_flags` 默认为 `ALLOC_WMARK_LOW`。`prepare_alloc_pages()` 还可能设置 `ALLOC_CPUSET` 标志。

<!-- src: P0099-05 -->
这些是 GFP 标志之外的附加标志，决定分配应如何执行；下面将考察它们（均在 `mm/internal.h` 中声明）。

<!-- src: P0099-06 -->
首先看水位线标志：

<!-- page: 100 -->

<!-- src: P0100-01 -->
- `ALLOC_WMARK_MIN`：只有内存区水位线达到或超过最低水位线时才分配（同时考虑保留量；如果分配高阶页，还要检查至少存在一个页）。

<!-- src: P0100-02 -->
- `ALLOC_WMARK_LOW`：与上述相同，但针对低水位线。这是默认行为。

<!-- src: P0100-03 -->
- `ALLOC_WMARK_HIGH`：与上述相同，但针对高水位线。

<!-- src: P0100-04 -->
- `ALLOC_NO_WATERMARKS`：分配时忽略水位线。

<!-- src: P0100-05 -->
这些标志与 `enum zone_watermarks` 中对应的枚举项保持同步，因此只需应用 `ALLOC_WMARK_MASK` 就能提取索引。例如，快速路径分配逻辑 `get_page_from_freelist()` 就这样使用它。

<!-- src: P0100-06 -->
其余标志设置在较高位，可以相互组合：

<!-- src: P0100-07 -->
- `ALLOC_OOM`：表示当前任务被选为内存不足（Out-Of-Memory，OOM）的牺牲进程；由于它即将退出，应降低水位线以允许分配。

<!-- src: P0100-08 -->
- `ALLOC_HARDER`：比通常更努力地尝试分配。降低水位线，使低内存情况下也能分配。

<!-- src: P0100-09 -->
- `ALLOC_HIGH`：表示高优先级分配，会进一步降低水位线。它由原文所写的 `__GFP__HIGH` 隐含。

<!-- src: P0100-10 -->
- `ALLOC_CPUSET`：cpuset 专用分配标志，不在本书范围内。

<!-- src: P0100-11 -->
- `ALLOC_CMA`：表示 CMA 分配，不在本书范围内。

<!-- src: P0100-12 -->
- `ALLOC_NOFRAGMENT`：表示分配不应从其他迁移类型的页块窃取页。

<!-- src: P0100-13 -->
- `ALLOC_KSWAPD`：表示应唤醒 `kswapd` 进程执行间接回收。这些内核线程负责回收空闲页，使其回到内存区；回收一章会进一步讨论。

<!-- src: P0100-14 -->
下面考察 `get_page_from_freelist()`（为简化起见，删去了部分注释和延后的 `struct page` 初始化）。可以将该函数分为三个部分。首先是初始部分和内存区循环的开头，如清单 2-55 所示。

<!-- src: P0100-15; exact code continues next physical page -->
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

<!-- src: P0101-01; exact source code continuation -->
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

<!-- src: P0101-02 -->
我们遍历节点掩码指定的各个内存区，以寻找可以从中取得页的候选区。循环代码首先处理边界情形，如清单 2-56 所示。

<!-- src: P0101-03; listing caption next physical page -->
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

<!-- src: P0102-01; caption extracted as code -->
**清单 2-56：`mm/page_alloc.c`：`get_page_from_freelist()` 的边界情形**

<!-- src: P0102-02 -->
这里进行了几项检查：

<!-- src: P0102-03 -->
- 如果设置了 `ALLOC_CPUSET`，而 cgroup cpuset 功能不允许该 CPU，则拒绝这个内存区。

<!-- src: P0102-04 -->
- 如果设置了 `spread_dirty_pages` 分配标志（因为传入了 GFP 标志 `__GFP_WRITE`），就通过 `node_dirty_ok()` 检查每个新节点是否已超过脏页限制。如果超限，就不从该节点分配，因为 `__GFP_WRITE` 提示这将是文件支持的分配，继续分配只会使脏页数量进一步超过限制。

<!-- src: P0102-05 -->
- 如果设置了 `ALLOC_NOFRAGMENT`，而当前不在首选节点上，就清除这个标志并重试该操作。

<!-- src: P0102-06 -->
最后，执行关键步骤：检查内存区水位线，并实际分配请求的页，如清单 2-57 所示。

<!-- src: P0102-07; exact code continues next physical page -->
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

<!-- src: P0103-01; exact source code continuation -->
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

<!-- src: P0103-02 -->
这里的关键步骤是通过 `zone_watermark_fast()` 执行快速路径内存区水位线检查，以及通过 `rmqueue()` 实际取得页，再由 `prep_new_page()` 准备该页。如果快速水位线检查失败，还存在一种“慢速”水位线检查；此处不纳入讨论，因为回收一章会介绍它。下面依次考察这些步骤。

<!-- src: P0103-03 -->
为了检查是否超过了内存区水位线，使用 `zone_watermark_fast()`，如清单 2-58 所示。

<!-- src: P0103-04; exact code continues next physical page -->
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

<!-- src: P0104-01; exact source code continuation -->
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

<!-- src: P0104-02 -->
`__zone_watermark_unusable_free()` 返回内存区内被指定为“不可用”的基本页数量：默认是页阶数减 1（如果是 0 阶，则为 0）。这确保除 0 阶外，内存区始终至少留有一个指定阶数的页。如果既未设置 `ALLOC_HARDER`，也未设置 `ALLOC_OOM`，该数值还包含为高阶原子页块保留的页。

<!-- src: P0104-03 -->
在快速路径（0 阶页）中，这些信息已经足够判断内存区水位线检查是否通过（同时还须考虑前述第 2.4 节讨论的低内存保留量）。

<!-- src: P0104-04 -->
对于更高阶的分配，或快速检查失败的情况，会调用慢速路径函数 `__zone_watermark_ok()`（省略本书范围之外的 CMA 代码），如清单 2-59 所示。

<!-- src: P0104-05; exact source code continues next physical page -->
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

<!-- src: P0105-01; exact source code continuation -->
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

<!-- src: P0105-02 -->
与前面一样，`__zone_watermark_unusable_free()` 用于计入保留页。

<!-- page: 106 -->

<!-- src: P0106-01 -->
接下来，考察降低最低所需空闲页数的分配标志有何影响（`ALLOC_OOM` 优先于 `ALLOC_HARDER`，因此二者同时设置时只有 `ALLOC_OOM` 生效）：

<!-- src: P0106-02 -->
**表 2-7：分配标志对水位线的影响**

<!-- src: P0106-03; table marks restored from PDF -->
| `ALLOC_HIGH` | `ALLOC_OOM` | `ALLOC_HARDER` | 所需页数变化 |
|:---:|:---:|:---:|---:|
|  |  | • | −25% |
| • |  |  | −50% |
|  | • |  | −50% |
| • |  | • | −62.5% |
| • | • |  | −75% |

<!-- src: P0106-04 -->
在 OOM 情况下进一步降低水位线要求，其动机是：成为 OOM 目标的进程（因而分配时设置了 `ALLOC_OOM`）很快就会被杀死，因此允许它再分配一点内存无关紧要——这些内存很快就会被释放。

<!-- src: P0106-05 -->
还要计入低内存保留量（如第 2.4 节所述）。对于 0 阶页，这些检查已经足够。

<!-- src: P0106-06 -->
对于更高阶的页，还要执行额外检查：在 PCP 可用的迁移类型（`MIGRATE_UNMOVABLE`、`MIGRATE_MOVABLE` 或 `MIGRATE_RECLAIMABLE`）中，必须至少存在一个阶数不低于所需阶数的页。如果设置了 `ALLOC_HARDER` 或 `ALLOC_OOM`，还可以使用 `MIGRATE_HIGHATOMIC` 迁移类型。

<!-- src: P0106-07 -->
回看 `zone_watermark_fast()`，它处理了一个非常具体的边界情形：通过 `__GFP_ATOMIC` 分配 0 阶页，内存区存在水位线提升，而分配标志设为 `ALLOC_WMARK_MIN`。在这些条件下，再次调用 `__zone_watermark_ok()`，并将水位线设为 `WMARK_MIN`，即完全去掉水位线提升。

<!-- src: P0106-08 -->
### 2.8.3 `rmqueue()`

<!-- src: P0106-09 -->
确定从哪个内存区分配后，还需要实际从空闲链表分配。通过 `rmqueue()` 完成这一操作（省略本书范围之外的 CMA 代码），如清单 2-60 所示。

<!-- src: P0106-10; exact source code continues next physical page -->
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

<!-- src: P0106-11 -->
![PDF 第 106 页表 2-7 原页快照](../images/page-0106-vector-snapshot.png)

<!-- page: 107 -->

<!-- src: P0107-01; exact source code continuation -->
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

<!-- src: P0107-02 -->
逻辑如下：

<!-- src: P0107-03 -->
1. 如果分配的阶数允许使用每 CPU 页（PCP），如 `pcp_allowed_order()` 所示（更多细节见第 2.7.3 节），就通过 `rmqueue_pcplist()` 从中分配。这样无需获取内存区锁。

<!-- src: P0107-04 -->
2. 如果无法从 PCP 取得页，就调用 `rmqueue_buddy()`，直接从伙伴分配器取页。

<!-- src: P0107-05 -->
3. 如果该内存区的水位线已提升，就唤醒 `kswapd` 执行间接回收。回收一章将详细讨论。发生迁移类型碎片化时会进行这种提升（见第 2.8.6 节），以减轻碎片化页块的影响。

<!-- src: P0107-06 -->
### 2.8.4 `rmqueue_buddy()`

<!-- src: P0107-07 -->
清单 2-61 展示了 `rmqueue_buddy()`（省略统计信息更新部分）。

<!-- src: P0107-08; exact code continues next physical page -->
```text
3699 static __always_inline
3700 struct page *rmqueue_buddy(struct zone *preferred_zone, struct zone *zone,
3701                             unsigned int order, unsigned int alloc_flags,
3702                             int migratetype)
3703 {
```

<!-- page: 108 -->

<!-- src: P0108-01; exact source code continuation -->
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

<!-- src: P0108-02 -->
这里进入一个循环：如果设置了 `ALLOC_HARDER`，通过 `__rmqueue_smallest()` 从 `MIGRATE_HIGHATOMIC` 分配页；否则，或者前一种尝试失败时，通过 `__rmqueue()` 分配。随后更新内存区统计信息。循环调用 `check_new_pages()`，检查从空闲链表返回的页是否已正确设置为空闲页，并在内核环形缓冲区中输出警报。这个循环几乎永远不应重复（典型的重复情形是内核中出现了释放后使用错误）。

<!-- src: P0108-03 -->
### 2.8.5 `rmqueue_pcplist()`

<!-- src: P0108-04 -->
清单 2-62 展示了 `rmqueue_pcplist()`。

<!-- src: P0108-05; exact code continues next physical page -->
```text
3777 /* Lock and remove page from the per-cpu list */
3778 static struct page *rmqueue_pcplist(struct zone *preferred_zone,
3779                          struct zone *zone, unsigned int order,
3780                          gfp_t gfp_flags, int migratetype,
3781                          unsigned int alloc_flags)
```

<!-- page: 109 -->

<!-- src: P0109-01; exact source code continuation -->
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

<!-- src: P0109-02 -->
逻辑如下：

<!-- src: P0109-03 -->
1. 通过 `pcp_trylock_prepare()` 准备 PCP 锁（禁用 IRQ，避免重入），再通过 `pcp_spin_trylock_irqsave()` 获取 PCP 锁。

<!-- src: P0109-04 -->
2. 取得专属于这个内存区和 CPU 的 `struct per_cpu_pages` 对象。如果无法取得锁，就通过 `pcp_trylock_finish()` 恢复 IRQ 并返回 `NULL`。

<!-- src: P0109-05; sentence continues next physical page -->
3. 将“释放因子”除以 2。该值用于调整从 PCP 送回普通空闲链表的页数。每有一个页释放到

<!-- page: 110 -->

<!-- src: P0110-01; continuation of P0109-05 -->
PCP 链表，该值就加倍；每有一个页从 PCP 链表分配，该值就减半。这里执行的是分配，因此将它减半。

<!-- src: P0110-02 -->
4. 使用 `order_to_pindex()` 确定要从哪条 PCP 链表取页；该函数只是确定特定阶数和迁移类型的 PCP 链表在数组中的索引。

<!-- src: P0110-03 -->
5. 通过 `__rmqueue_pcplist()` 实际取得页。

<!-- src: P0110-04; numbered list misclassified as code -->
6. 通过 `pcp_spin_unlock_irqrestore()` 释放 PCP 锁，并通过 `pcp_trylock_finish()` 重新启用 IRQ。

<!-- src: P0110-05 -->
7. 如果成功取得页，就更新若干统计信息并返回结果。

<!-- src: P0110-06 -->
清单 2-63 展示了 `__rmqueue_pcplist()`。

<!-- src: P0110-07; exact code continues next physical page -->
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

<!-- src: P0111-01; exact source code continuation -->
```text
3770                  list_del(&page->pcp_list);
3771                  pcp->count -= 1 << order;
3772          } while (check_new_pcp(page, order));
3773
3774          return page;
3775 }
Listing 2-63: mm/page_alloc.c: __rmqueue_pcplist()
```

<!-- src: P0111-02 -->
其逻辑如下：

<!-- src: P0111-03, P0111-04; formula split by extractor, restored from PDF -->
1. 如果 PCP 链表为空，就使用 `rmqueue_bulk()` 重新填充。填充数量根据 `per_cpu_pages->batch` 字段确定：取 `max(⌊batch / 2^order⌋, 2)` 个指定阶数的页。如果无法分配这些页，则中止并返回 `NULL`。

<!-- src: P0111-05 -->
2. 取得 PCP 链表的第一个条目，将它从链表中删除，并更新统计信息。

<!-- src: P0111-06 -->
3. 如果启用了 `CONFIG_DEBUG_PAGEALLOC`，就通过 `check_new_pcp()` 检查该页。若检查失败，重新取页；若成功，返回该页。

<!-- src: P0111-07 -->
清单 2-64 展示了 `__rmqueue()`（为清晰起见，删去本书范围之外的 CMA 逻辑）。

<!-- src: P0111-08 -->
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

<!-- src: P0111-09 -->
这只是对 `__rmqueue_smallest()` 的包装，并通过 `__rmqueue_fallback()` 提供后备页分配。后备机制会尝试将页从一个后备迁移类型转到所需迁移类型，然后重试分配操作。

<!-- src: P0111-10 -->
### 2.8.6 迁移类型回退

<!-- src: P0111-11 -->
清单 2-65 展示了 `__rmqueue_fallback()`。

<!-- page: 112 -->

<!-- src: P0112-01; exact source code continues next physical page -->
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

<!-- src: P0113-01; exact source code continuation -->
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

<!-- src: P0114-01 -->
如果调用了 `__rmqueue_fallback()`，就说明我们未能在所需迁移类型中找到阶数达到或超过请求阶数的页，因此要回退到从另一种迁移类型向目标类型转移页。

<!-- src: P0114-02 -->
页的迁移类型由它所属的页块通过 `get_pageblock_migratetype()` 确定；不过这只是一种启发式判断，因为我们可以以小于页块的粒度，从一个迁移类型页块向另一类型“窃取”页。页释放时，最终会回到与其所属页块的迁移类型关联的空闲链表。如果设置了 `ALLOC_NOFRAGMENT`，则不允许这样做。

<!-- src: P0114-03 -->
**注意：**页块是由特定大小的物理页构成的对齐集合。例如，在 x86-64 上，页块粒度为 9 阶，即 512 个基本页。

<!-- src: P0114-04 -->
逻辑如下：

<!-- src: P0114-05 -->
1. 如果设置了原文所称的 `ALLOC_FRAGMENT`，则把最小阶数（从后备迁移类型移至所需类型的页的最小阶数）设为页块阶；否则设为请求阶数。

<!-- src: P0114-06 -->
2. 从允许的最大阶数（`MAX_ORDER - 1`，通常为 10）迭代到最小阶数。如果 `find_suitable_fallback()` 表示未找到合适的后备迁移类型，就继续循环；若始终没有找到，则返回 `false`，表示没有可用的后备类型。这种迭代是一种近似寻找空闲页最多的迁移类型的方法。

<!-- src: P0114-07 -->
3. 如果 `find_suitable_fallback()` 表示不能窃取整个页块、所需迁移类型是 `MIGRATE_MOVABLE`，且当前考虑转移的阶数高于请求阶数，就倾向于转移尽可能小的页。退出循环并进入 `find_smallest` 分支。

<!-- src: P0114-08 -->
4. 否则，执行 `do_steal` 分支。

<!-- src: P0114-09 -->
5. `find_smallest` 分支重复顶层迭代，不过改为从最小页尺寸到最大页尺寸。与尝试近似寻找空闲页最多的迁移类型相比，这样可以产生更少碎片。完成后，执行流程自然落入 `do_steal` 分支。

<!-- src: P0114-10 -->
6. `do_steal` 分支调用 `steal_suitable_fallback()`，实际窃取页，更新统计信息，并返回 `true` 表示窃取成功，`__rmqueue()` 应重试。

<!-- src: P0114-11 -->
这里需要注意，正如第 2.5 节所述，由于这种窃取机制，页块级别的迁移类型只是一种启发式判断：一个页块最终可能混合不同迁移类型。我们会尝试通过“窃取”尽可能大的页来避免这种情形，理想情况下直接改变整个页块的迁移类型而不产生碎片。

<!-- src: P0114-12 -->
然而，如果不得不混合迁移类型，我们会保留更多内存，以防进一步碎片化。每次遇到这种情况，就通过提升内存区水位线来实现；水位线增高会让回收更早发生。

<!-- page: 115 -->

<!-- src: P0115-01 -->
水位线提升由 `boost_watermark()` 应用，而它只在 `steal_suitable_fallback()` 中调用。

<!-- src: P0115-02 -->
清单 2-66 展示了 `find_suitable_fallback()`。

<!-- src: P0115-03 -->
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

<!-- src: P0115-04 -->
它调用的 `can_steal_fallback()` 如清单 2-67 所示。

<!-- src: P0115-05; exact code continues next physical page -->
```text
2678 /*
2679   * When we are falling back to another migratetype during allocation, try to
2680   * steal extra free pages from the same pageblocks to satisfy further
2681   * allocations, instead of polluting multiple pageblocks.
```

<!-- page: 116 -->

<!-- src: P0116-01; exact source code continuation -->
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

<!-- src: P0116-02 -->
这一逻辑依赖数组 `fallbacks[]`，其中编码了各迁移类型的首选和次选后备类型，如表 2-8 所示。

<!-- src: P0116-03 -->
**表 2-8：迁移类型后备关系**

<!-- src: P0116-04, P0116-05 -->
| 迁移类型 | 首选后备类型 | 次选后备类型 |
|---|---|---|
| `MIGRATE_UNMOVABLE` | `MIGRATE_RECLAIMABLE` | `MIGRATE_MOVABLE` |
| `MIGRATE_MOVABLE` | `MIGRATE_RECLAIMABLE` | `MIGRATE_UNMOVABLE` |
| `MIGRATE_RECLAIMABLE` | `MIGRATE_UNMOVABLE` | `MIGRATE_MOVABLE` |

<!-- src: P0116-06 -->
注意，其他迁移类型没有后备类型。逻辑如下：

<!-- src: P0116-07 -->
1. 如果空闲链表中没有页，就返回 `-1`，表示找不到合适的后备类型。

<!-- src: P0116-08 -->
2. 先尝试首选后备类型，通过 `free_area_empty()` 检查所需阶数和迁移类型的页是否存在。如果不存在，再尝试次选后备类型。如果两者都失败，就返回 `-1`，表示找不到合适的后备类型。

<!-- src: P0116-09 -->
![PDF 第 116 页表 2-8 原页快照](../images/page-0116-vector-snapshot.png)

<!-- page: 117 -->

<!-- src: P0117-01 -->
3. 将输出参数 `can_steal` 设为 `can_steal_fallback()` 的结果。该函数检查阶数是否不低于页块阶的一半（此时窃取后可认为页块的多数属于所需迁移类型）；或者，如果分配类型为 `MIGRATE_RECLAIMABLE` 或 `MIGRATE_UNMOVABLE`，则不论阶数如何都允许窃取，以免在可移动页块中混入不可移动页。`page_group_by_mobility_disabled` 也会使窃取始终发生，不过这仅与内存极少的系统相关。

<!-- src: P0117-02 -->
4. 如果未设置 `only_stealable`（`page_alloc.c` 中任何分配调用都属于这种情况），就返回选中的迁移类型；否则只有设置了 `can_steal` 才返回它。

<!-- src: P0117-03 -->
清单 2-68 展示了 `steal_suitable_fallback()`。

<!-- src: P0117-04; exact source code continues next physical page -->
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

<!-- src: P0118-01; exact source code continuation -->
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

<!-- src: P0119-01; exact source code continuation -->
```text
2826          return;
2827
2828 single_page:
2829          move_to_free_list(page, zone, current_order, start_type);
2830 }
Listing 2-68: mm/page_alloc.c: steal_suitable_fallback()
```

<!-- src: P0119-02 -->
考察其中的逻辑：

<!-- src: P0119-03 -->
1. 如果由于竞争条件，现有页块的迁移类型被设为 `MIGRATE_HIGHATOMIC`，就不尝试窃取整个页块，而是进入 `single_page` 分支。

<!-- src: P0119-04 -->
2. 如果所需阶数等于或高于页块阶，就直接改变该范围内每个页块的迁移类型，因为既然允许这种分配，这些页块一定只包含空闲页；然后进入 `single_page` 分支，将页移到新迁移类型的空闲链表。

<!-- src: P0119-05 -->
3. 如果上述两种情况都不适用，而且条件允许，就调用 `boost_watermark()` 增加水位线提升量；随后，若设置了 `ALLOC_KSWAPD`，就设置原文所称的 `ZONE_BOSTED_WATERMARK` 位，确保执行间接回收的内核进程 `kswapd` 被唤醒。详见第 11 章。

<!-- src: P0119-06 -->
4. 如果不允许将整个页块窃取为新的迁移类型，就直接跳到 `single_page` 分支。

<!-- src: P0119-07 -->
5. 此时需要窃取一个内存块，但页块中可能同时包含旧迁移类型的已分配页和空闲页。通过 `move_freepages_block()`（以及 `move_freepages()`）移动包含目标页的页块中的空闲页，同时小心避免跨越内存区边界。已分配但可移动的页数赋给 `movable_pages`；已移动的空闲页数作为返回值赋给 `free_pages`。

<!-- src: P0119-08 -->
6. 接下来计算 `alike_pages`，即页块中已分配且与目标迁移类型相容的页数：

<!-- src: P0119-09; three source subitems in one extracted unit -->
   - 如果目标迁移类型为可移动类型，这个数量就是页块中已分配的可移动页数，即 `movable_pages`。
   - 否则，如果源页块是 `MIGRATE_MOVABLE`，该数量等于页块中所有不可移动页数。
   - 否则，如果源类型和目标类型都不是 `MIGRATE_MOVABLE`，就保守地认为没有相似页，因为难以区分不同的不可移动迁移类型。

<!-- src: P0119-10 -->
7. 如果 `move_freepages_block()` 没有移动任何空闲页，就跳到 `single_page` 分支。

<!-- src: P0119-11; sentence continues next physical page -->
8. 否则，将 `free_pages` 与 `alike_pages` 相加，判断是否应把页块的迁移类型改为目标类型：看它们的总数是否

<!-- page: 120 -->

<!-- src: P0120-01; continuation of P0119-11 -->
达到或超过页块大小的一半（即相似页与已在迁移类型之间移动的空闲页是否在页块中占优势）。如果达到，就通过 `set_pageblock_migratetype()` 设置页块的迁移类型。

<!-- src: P0120-02 -->
9. `single_page` 分支调用 `move_to_free_list()`，将页“窃取”到目标迁移类型。

<!-- src: P0120-03 -->
清单 2-69 展示了 `__rmqueue_smallest()`。

<!-- src: P0120-04 -->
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

<!-- src: P0120-05 -->
这个函数假定已持有内存区自旋锁，并包含伙伴算法的分配部分：

<!-- src: P0120-06 -->
1. 从目标页阶数开始遍历各阶，直至最大阶数。

<!-- src: P0120-07 -->
2. 尝试取得目标阶数和迁移类型的页：通过 `get_page_from_free_area()` 取得页，再通过 `del_page_from_free_list()` 将其从空闲链表删除。

<!-- src: P0120-08 -->
3. 如果成功，就调用 `expand()`；若分配的阶数高于请求阶数，它会将不需要的页放回相应空闲链表。

<!-- page: 121 -->

<!-- src: P0121-01 -->
4. 调用 `set_pcppage_migratetype()`，将 `struct page->index` 设为迁移类型，以便将来把该页释放到 PCP 链表时使用。另外，还为这次分配记录一个跟踪事件。

<!-- src: P0121-02 -->
清单 2-70 展示了 `expand()`。

<!-- src: P0121-03 -->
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

<!-- src: P0121-04 -->
由于每个页阶数都对应 2 的幂，将高阶页拆分只需把一个页分成两个低一阶的页，将其中一个放入相应空闲链表，然后对另一个重复这一过程，直到得到要返回的页；它的伙伴就是最后放入空闲链表的那一块。

<!-- src: P0121-05 -->
调用该函数时，`high` 为实际分配的阶数，`low` 为所需阶数；循环执行 `high - low` 次，将 `high - low` 个页块放入空闲链表。每次循环一开始就递减 `high`，因此该字段表示拆分后页块的阶数。`set_page_guard()` 只在设置了 `CONFIG_DEBUG_PAGEALLOC` 时才有意义，故为简洁起见，此处不讨论它。

<!-- src: P0121-06 -->
在整个迭代过程中，变量 `size` 以基本页为单位跟踪拆分页的大小。我们通过引用 `&page[size]`，选择将拆分页的后半部分经 `add_to_free_list()` 送回空闲链表，再用 `set_buddy_order()` 正确设置其伙伴阶数。

<!-- page: 122 -->

<!-- src: P0122-01 -->
最终，`page` 处会留下一个所需阶数的页。由于我们即将把它从空闲链表移除并提供给进程，因此无需设置其伙伴阶数。

<!-- src: P0122-02 -->
内核提供一种机制，可将相当于一个页块的内存专门保留给高阶原子分配（即内核不能休眠的情形下执行的分配，例如中断上下文），如清单 2-71 所示。

<!-- src: P0122-03 -->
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

<!-- src: P0123-01 -->
如果分配的阶数高于 0，且设置了 `ALLOC_HARDER`（通常在内存压力下的原子分配中设置），`get_page_from_freelist()` 就会调用该函数（原文交叉引用为“listing ??”）。只有当 `migratetype_is_mergeable()` 表明迁移类型可以有后备类型时，页块才会被移至 `MIGRATE_HIGHATOMIC`。

<!-- src: P0123-02 -->
回收一章会更详细地讨论这一迁移类型的用途。清单 2-72 展示了 `rmqueue_bulk()`（已移除本书范围之外的 CMA 逻辑）。

<!-- src: P0123-03; exact code continues next physical page -->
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

<!-- src: P0124-01; exact source code continuation -->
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

<!-- src: P0124-02 -->
`rmqueue_bulk()` 尝试在设置了 `alloc_flags` 的情况下，从 `zone` 的 `migratetype` 空闲链表中取出 `count` 个 `order` 阶的页，将它们加入 `list`，并返回实际分配的页数。

<!-- src: P0124-03 -->
主要工作由前文考察的 `__rmqueue()` 执行；`check_pcp_refill()` 会检查页状态，确保返回的页有效，通常是为了避免释放后使用错误。

<!-- src: P0124-04 -->
### 2.8.7 新页准备

<!-- src: P0124-05 -->
准备从伙伴分配器返回页时，还需执行一些最后的准备工作。这由 `prep_new_page()` 完成，`get_page_from_freelist()` 和 `__alloc_pages_bulk()` 都会调用它。代码如清单 2-73 所示。

<!-- src: P0124-06 -->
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

<!-- src: P0125-01 -->
所有页都会调用 `post_alloc_hook()`；它执行基本初始化，始终包括以下操作：

<!-- src: P0125-02; source list item misclassified as code -->
- 通过 `set_page_private()` 清除 `struct page->private`。

<!-- src: P0125-03 -->
- 通过 `set_page_refcounted()` 将引用计数设为 1。

<!-- src: P0125-04 -->
- 如果配置要求清零页，就通过 `kernel_init_pages()` 执行清零（例如设置了 `__GFP_ZERO` 时）。

<!-- src: P0125-05 -->
复合页还会调用 `prep_compound_page()`，第 2.1.1 节已经讨论过它。

<!-- src: P0125-06 -->
## 2.9 释放页

<!-- src: P0125-07 -->
内核分配的页采用引用计数，因为多个不同的进程可能使用同一个页（例如，fork 后进程之间共享的内存，或对某个文件映射的多个引用）。引用计数保存在 `struct page->_refcount` 字段中（或者等价地保存在 `struct folio->_refcount` 中）。该字段跟踪页的“使用者”数量；当计数最终降至零时，页才会被释放。

<!-- src: P0125-08 -->
`get_page()` 或 `folio_get()` 增加页的引用计数，`put_page()` 或 `folio_put()` 则减少它（不应直接引用 `_refcount` 字段）。

<!-- src: P0125-09 -->
`put_page_testzero()` 以原子方式递减页的引用计数，并检查它是否已降至零。所有公开导出的页释放函数都会使用它。

<!-- src: P0125-10 -->
内核页通常由 `__free_pages()` 释放，无论是经过 slab 分配器还是直接释放。用户态页则使用 folio 释放，后者会调用 `release_pages()`（更多细节见第 7.1 节）。

<!-- src: P0125-11 -->
最终，所有释放操作都到达两个位置之一：从 PCP 链表释放时到达 `free_unref_page_commit()`，否则到达 `__free_one_page()`。它们构成了分配器释放机制的核心。

<!-- src: P0125-12 -->
释放页的逻辑比页分配简单：分配可能引发回收，或者需要特殊处理（例如在原子上下文中分配，或持有递归文件系统锁时分配）；而释放只需决定将页放在哪里，并在可能时将其与空闲伙伴页合并。

<!-- src: P0125-13 -->
由于底层机制并不复杂，无须用图示表达；下面直接考察相关函数。

<!-- src: P0125-14 -->
不过，底层函数究竟如何被调用仍有一定复杂性：释放机制有许多入口，必须考虑待释放页是 0 阶页还是复合页、是否批量释放，以及前述引用计数机制。图 2-22 展示了这些路径。

<!-- src: P0125-15 -->
![PDF 第 125 页原页快照](../images/page-0125-vector-snapshot.png)

<!-- page: 126 -->

<!-- src: P0126-01, P0126-02, P0126-03, P0126-04, P0126-05, P0126-06, P0126-07, P0126-08, P0126-09, P0126-10, P0126-11; flowchart labels and branches restored from PDF -->
图中从 `put_page()`、`__pagevec_release()`、`folio_put()`、`put_pages_list()`、`release_pages()` 和 `__folio_put()` 等入口出发；`folio_put_testzero()` 与 `put_page_testzero()` 的条件决定是否继续释放。复合页判断把路径分向 `__folio_put_large()` 与 `__folio_put_small()`，并涉及 `__page_cache_release()`、`destroy_large_folio()`、`free_compound_page()`、`free_unref_page_list()`、`free_page()`、`free_pages()`、`__free_page()` 和 `__free_pages()`。之后还要判断 `MIGRATE_ISOLATE`、PCP 的阶数以及是否能够取得 PCP 锁：相应路径到达 `free_one_page()`、`free_the_page()`、`free_unref_page_commit()`、`__free_pages_ok()` 或 `__free_one_page()`。若 `pcp->count >= high`，则调用 `free_pcppages_bulk()`；图中也标出了需要取得 `zone->lock` 的路径。各箭头及“是／否”分支以原页快照为准。

<!-- src: P0126-12 -->
**图 2-22：释放物理页**

<!-- src: P0126-13 -->
注意：

<!-- src: P0126-14 -->
- 图中的浅灰色底纹表示已导出的函数。

<!-- src: P0126-15 -->
- 图中的深色标记表示其他函数最终到达的关键函数。

<!-- src: P0126-16 -->
释放页的两个关键函数是 `free_unref_page_commit()` 和 `__free_one_page()`：前者将页释放到 PCP 链表，后者将页释放到底层空闲链表。先考察 `free_unref_page_commit()`，如清单 2-74 所示。

<!-- src: P0126-17; exact source code continues on next physical page -->
```text
3435 static void free_unref_page_commit(struct zone *zone, struct per_cpu_pages *
pcp,
3436                                     struct page *page, int migratetype,
3437                                     unsigned int order)
3438 {
3439          int high;
3440          int pindex;
```

<!-- src: P0126-18 -->
![PDF 第 126 页图 2-22 原页快照](../images/page-0126-vector-snapshot.png)

<!-- page: 127 -->

<!-- src: P0127-01; exact source code continuation -->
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

<!-- src: P0127-02 -->
代码开头很直接：确定页应放入哪条 PCP 链表，将其放入，并更新统计信息。这里唯一复杂之处，是决定何时将 PCP 链表中的页释放到底层空闲链表。

<!-- src: P0127-03 -->
我们通过 `nr_pcp_high()` 确定何时应将 PCP 页冲刷到空闲链表。该函数计算当前 CPU 的 PCP 空闲页的有效高水位线。

<!-- src: P0127-04 -->
确定需要将 PCP 页冲刷回空闲链表后，通过 `free_pcppages_bulk()` 执行；它使用 `nr_pcp_free()` 确定要释放多少页。

<!-- src: P0127-05 -->
如果设置了 PCP 的 `free_factor`、页是复合页，且其阶数允许它出现在 PCP 链表中，就设置变量 `free_high`。虽然这似乎不应出现在专为释放 PCP 页而设计的函数里，但启用透明大页时，大页也可以位于 PCP 链表上。

<!-- src: P0127-06 -->
清单 2-75 展示了 `nr_pcp_high()`。

<!-- src: P0127-07; exact code continues on next physical page -->
```text
3417 static int nr_pcp_high(struct per_cpu_pages *pcp, struct zone *zone,
3418                         bool free_high)
3419 {
3420          int high = READ_ONCE(pcp->high);
3421
```

<!-- page: 128 -->

<!-- src: P0128-01; exact source code continuation -->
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

<!-- src: P0128-02 -->
可以看到，如果未设置 PCP 高水位线（这应当只发生在内核早期阶段），或者设置了 `free_high`，就表示无论如何都应冲刷 PCP 链表。

<!-- src: P0128-03 -->
按清单 2-74 的注释所述，在从 PCP 链表执行了一次分配、随后没有释放，并且页是高阶页时，会设置 `free_high`。这是因为 PCP 链表上的高阶页很容易造成碎片（高阶页总能拆成低阶页，反过来却并非如此）。可以看到，内存管理子系统包含大量启发式方法；它们是根据实际经验进行优化的结果。

<!-- src: P0128-04 -->
接下来，如果内存区没有进行回收，就直接使用 PCP 链表指定的高水位线；如果正在回收，则取批量大小的四倍与高水位线两者中的较小值（前者通常小得多）。这同样是一项经过仔细调校的启发式方法。

<!-- src: P0128-05 -->
由此可见，PCP 页充当每核心缓存：分配和释放都会优先使用它。这样可避免代价高昂的内存区锁，从而提高内存分配与释放的性能。

<!-- src: P0128-06 -->
清单 2-76 展示了 `nr_pcp_free()`。

<!-- src: P0128-07; exact code continues on next physical page -->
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

<!-- src: P0129-01; exact source code continuation -->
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

<!-- src: P0129-02 -->
与 `free_high` 对 `nr_pcp_high()` 的影响一致，设置它时，我们会清空所有 PCP 页，而不是只清空一个批次。此外，如果 PCP 已禁用，或者仍处于启动阶段，就一次释放一个页。

<!-- src: P0129-03 -->
不过，在大多数情况下，过程如下：

<!-- src: P0129-04 -->
- 设定上下界：将 `min_nr_free` 设为批量大小，将 `max_nr_free` 设为 PCP 高水位线减去一个批量大小。这意味着每次至少释放一个批次，但 PCP 上始终至少留下一个批次的页。

<!-- src: P0129-05 -->
- 将批量大小乘以 2^`free_factor`；若增加后的数量未超过允许排出的最大页数，就增加 `free_factor`。如第 2.7.3 节所述，这是一项启发式方法，使 PCP 链表中保存的页数与从中分配的页数相称；如果期间没有发生分配，送回空闲链表的页数便呈指数增长。

<!-- src: P0129-06 -->
- 最后，将要排出的页数限制在 `min_nr_free` 至 `max_nr_free` 的范围内。

<!-- src: P0129-07 -->
顾名思义，`free_pcppages_bulk()` 批量释放若干 PCP 页，如清单 2-77 所示。

<!-- src: P0129-08; exact source code continues next physical page -->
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

<!-- src: P0130-01; exact source code continuation -->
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

<!-- src: P0130-02 -->
它首先执行以下操作：

<!-- src: P0130-03 -->
- 执行合理性检查，确保尝试释放的页数不超过可用页数。

<!-- src: P0130-04 -->
- 将 `pindex` 减一；这个值是由阶数和迁移类型确定的 PCP 链表索引。内部循环一开始会递增它，因此这样处理后，首先排出的便是当前正在释放的页所属阶数／迁移类型的链表。

<!-- src: P0130-05 -->
- 在内部循环周围获取内存区锁。

<!-- src: P0130-06 -->
- 通过 `has_isolate_pageblock()` 判断内存区中是否存在任何 `MIGRATE_ISOLATE` 页块；该函数检查内存区的 `nr_isolate_pageblock` 计数器。

<!-- src: P0130-07 -->
随后调用内部循环，直到 `count` 降为零；它统计要排出的基本页数，如清单 2-78 所示。

<!-- src: P0130-08; exact source code continues next physical page -->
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

<!-- src: P0131-01; exact source code continuation -->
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

<!-- src: P0131-02 -->
考察其中的逻辑：

<!-- src: P0131-03 -->
- 如代码注释所述，首先以轮转方式遍历 PCP 链表，从当前待释放页的阶数和迁移类型开始。由于 PCP 链表按每个阶数内的迁移类型排列，这意味着在每个递增的阶数上，会按不可移动、可移动、可回收的顺序释放各迁移类型的页，直到回绕到最低阶和第一个迁移类型。

<!-- src: P0131-04 -->
- 取出 PCP 链表中的最后一个页，并通过 `get_pcppage_migratetype()` 取得其迁移类型。为了优化查找，该值先前已放在 PCP 页的 `struct page` 的 `index` 字段中。

<!-- src: P0131-05 -->
- 从 PCP 空闲链表中删除该页并更新统计信息。调用 `bulkfree_pcp_prepare()`，后者又调用 `check_free_page()`（若设置了 `CONFIG_DEBUG_VM`，还会执行更多检查），以确保页处于预期状态。

<!-- page: 132 -->

<!-- src: P0132-01 -->
- 如果内存区中存在已隔离的页块，那么 PCP 页可能在释放到 PCP 之后已被隔离；为安全起见，此时重新取得其页块指定的迁移类型。

<!-- src: P0132-02 -->
- 最后，调用 `__free_one_page()`，由它执行实际释放页的主要工作。这个函数假定已持有内存区锁。

<!-- src: P0132-03 -->
#### 2.9.0.1 FPI 标志

Free Page Internal（FPI，释放页内部）标志会调整页释放行为。

<!-- src: P0132-04 -->
清单 2-79 展示了 `__free_one_page()` 的函数签名。

<!-- src: P0132-05 -->
```text
1102 static inline void __free_one_page(struct page *page,
1103                  unsigned long pfn,
1104                  struct zone *zone, unsigned int order,
1105                  int migratetype, fpi_t fpi_flags)
Listing 2-79: mm/page_alloc.c: __free_one_page() signature
```

<!-- src: P0132-06 -->
可以看到，该函数有一个类型为 `fpi_t` 的参数 `fpi_flags`。它声明了影响页释放行为的标志：

<!-- src: P0132-07 -->
- `FPI_NONE`：不影响释放行为。

<!-- src: P0132-08 -->
- `FPI_SKIP_REPORT_NOTIFY`：它与空闲页报告机制交互，表示不应为这个页生成此类报告。

<!-- src: P0132-09 -->
- `FPI_TO_TAIL`：强制将页释放到相关空闲链表的尾部。这是在已知无需或不宜打乱页顺序（通常行为）的特定情况下使用的优化。

<!-- src: P0132-10 -->
- `FPI_SKIP_KASAN_POISON`：Linux 内核地址消毒器（KASAN）是一种旨在捕获动态内存分配错误的机制。它的一项操作是“毒化”，即以可识别的特殊模式标记未使用页，从而检测并指出释放后使用。对于不适合执行这一操作的页，该标志会跳过毒化。

<!-- src: P0132-11 -->
这些标志都对应位字段中的各个位，因此可以按需组合。

<!-- src: P0132-12 -->
### 2.9.1 `__free_one_page()`

<!-- src: P0132-13 -->
清单 2-80 展示了 `__free_one_page()` 的顶层逻辑。

<!-- src: P0132-14; exact source code continues next physical page -->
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

<!-- src: P0133-01; exact source code continuation -->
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

<!-- src: P0133-02 -->
代码执行以下步骤：

<!-- src: P0133-03 -->
1. 初始设置及合理性检查。

<!-- src: P0133-04 -->
2. 合并循环：这部分实现伙伴分配器的合并操作，即检查页的伙伴是否空闲；若空闲，就把它们合并成 `order + 1` 阶的页，随后再次循环，尝试继续合并。正因每次循环可能合并出 `order + 1` 阶页，循环才只迭代到最大允许阶 `MAX_ORDER - 1` 之前，而不包括该阶。

<!-- src: P0133-05 -->
3. 将页加入空闲链表：最后，逻辑将页加入相应空闲链表。

<!-- src: P0133-06 -->
注意，代码通过 `struct capture_control` 涉及内存规整，但这不在本章范围内；更多内容见讨论规整和迁移的章节。

<!-- src: P0133-07 -->
清单 2-81 展示了 `__free_one_page()` 的合并循环。

<!-- src: P0133-08; exact source code continues next physical page -->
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

<!-- src: P0134-01; exact source code continuation -->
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

<!-- src: P0134-02 -->
这段代码在 `order < MAX_ORDER - 1` 时调用。下面考察它的逻辑（再次说明，内存规整代码留待相关章节讨论）：

<!-- src: P0134-03 -->
1. 查找伙伴页：这是合并的关键步骤。我们通过 `find_buddy_page_pfn()` 判断是否存在可以与当前页合并的页（该函数使用第 2.7.1 节及前一章介绍的伙伴分配器算法）。如果不存在这样的页，就退出循环，因为无法继续合并。

<!-- src: P0134-04; sentence continues next physical page -->
2. 检查是否跨越页块边界：如果当前阶数达到或超过页块阶，合并的页就会跨越两个页块。由于迁移类型是按页块启发式指定的，我们必须检查伙伴的迁移类型是否能与将它合入的页的类型合并，

<!-- page: 135 -->

<!-- src: P0135-01; continuation of P0134-04 -->
因为合并后的页最终会放在原页迁移类型对应的空闲链表上。这通过 `migratetype_is_mergeable()` 完成。

<!-- src: P0135-02 -->
3. 将伙伴页从其空闲链表移除：最后，先将伙伴页从其空闲链表移除，再相应更新 PFN、`page` 和阶数，然后循环检查是否还能继续合并。

<!-- src: P0135-03 -->
所有可能的合并完成后，将新合并出的页加入相应空闲链表，如清单 2-82 所示。

<!-- src: P0135-04 -->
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

<!-- src: P0135-05 -->
除空闲页报告（不在本书范围内）之外，这里唯一复杂之处是决定将页加入空闲链表的表头还是表尾。如果设置了 `FPI_TO_TAIL`，就覆盖算法原本的决定；否则，先通过 `is_shuffle_order()` 判断是否需要打乱内存页顺序。这仅适用于 10 阶页，且仅在设置了 `CONFIG_SHUFFLE_PAGE_ALLOCATOR` 时适用（该功能旨在存在直接映射的内存侧缓存时提高页分配器效率；这个主题不在本书范围内）。如果需要打乱，调用 `shuffle_pick_tail()` 随机决定是否将页放到空闲链表尾部。

<!-- src: P0135-06 -->
在通常情况下，是否把页放在空闲链表尾部由 `buddy_merge_likely()` 决定。顾名思义，它判断这些页是否可能很快被合并。如果可能，将页放在链表尾部是合理的，这样它不太可能立即再次被分配（从而失去合并机会）。

<!-- src: P0135-07 -->
选定位置后，按需调用 `add_to_free_list()` 或 `add_to_free_list_tail()`。

<!-- src: P0135-08 -->
清单 2-83 展示了 `buddy_merge_likely()`。

<!-- page: 136 -->

<!-- src: P0136-01 -->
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

<!-- src: P0136-02 -->
这里的关键是：我们考察的是 `order + 1` 阶的页，它们可能合并成 `order + 2` 阶的页（如果当前 `order` 阶页可以合并成 `order + 1` 阶，我们早就已经将它们合并了）。

<!-- src: P0136-03 -->
实际上，我们是在检查：如果这个页的伙伴得到释放，是否就能合并成 `order + 2` 阶？只需针对 `order + 1` 阶调用 `find_buddy_page_pfn()`，查看其伙伴是否可用即可。

<!-- page: 137 -->

<!-- src: P0137-01; extraction anomaly: PDF page has no book body text -->

