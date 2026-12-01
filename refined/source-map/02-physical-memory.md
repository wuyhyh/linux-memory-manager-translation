# 第二章源文段落对应表

每个 `Pnnnn-xx` 与 `work/pages/` 对应物理页的空行分隔单元一致。译文中的 `src` 注释定位译文。

## PDF 物理页 20

### P0020-01

# 2

### P0020-02

## PHY SIC AL MEM ORY

### P0020-03

Physical memory describes all of the memory on a system which can be addressed arbitrarily by at least one core. Typically this will be in the form of RAM modules but could include other forms of random-access stores. Over the course of this chapter we will explore how the kernel manages, allocates and abstracts this resource.

### P0020-04

Physical addresses tell the CPU where to find a particular byte of memory. For example, DRAM stores each individual byte on a specific row and column in a specific array known as a bank, accessed by a specific channel on a DIMM stored in a specific slot. The physical address encodes all of this information.

### P0020-05

Within the kernel, physical addresses are assigned the phys_addr_t type which is equal to the word size, e.g. for a 64-bit system this is simply an unsigned 64-bit integer.

### P0020-06

If we were to try to manage every byte of memory individually the overhead associated with trying to keep a track of it would exceed the amount of available memory in the system. This is obviously intractable so we have to compromise and subdivide memory into aggregate blocks, which we call pages.

## PDF 核对说明

- `P0020-01` 和 `P0020-02` 是排版分开的同一章标题，译文合并为一个标题。

## PDF 物理页 21

### P0021-01

The base page size of an architecture is the hardware-configured minimum supported page size and thus the fundamental unit of memory. For x86-64 this is 212 or 4,096 bytes, for arm64 and other architectures however this can vary. In the Linux kernel the base page size is defined to be PAGE_SIZE bytes (This is architecture-specific and so declared in the appropriate arch/ header file).

### P0021-02

We subdivide pages further into nodes and zones. Let’s examine what each of these mean:

### P0021-03

Large server boxes may support more than once CPU socket with some memory modules attached to one CPU, some attached to another and so on, with some slow means of interconnect between remote blocks of memory.

### P0021-04

Systems with memory arranged in this configuration are said to have a Non-Uniform Memory Access (NUMA) memory architecture.

### P0021-05

N O T E In addition, systems may even have blocks of memory that don’t have a CPU associated with them and are slow for any core to access, or are attached to a CPU with locality to other memory also attached to the same CPU, but possess other characteristics which reduces the speed of access to them.

### P0021-06

Even single-CPU systems on modern hardware are typically treated as NUMA, only with a single NUMA node defined which owns all physical memory.

### P0021-07

In order for the kernel to take these heterogeneous memory blocks into account it subdivides them into physically contiguous domains known as nodes, with each page of physical memory belonging to one and only one node.

### P0021-08

Within each node memory is further divided based on physical address ranges into areas known as zones. This is either because that range of memory naturally possesses an important characteristic or because a range of memory has been arbitrarily assigned to a particular purpose. Zones overlap nodes.

### P0021-09

It is important to note that for a modern system which has NUMA enabled, physical memory allocation will always be parameterised by node and zone (even if they may have been automatically determined by a function higher up the call stack).

### P0021-10

In order to efficiently allocate memory the kernel allocates memory in power-of-two numbers of base pages at a time with the order of an allocated page being equal this power-of-two e.g. an order-3 allocation consists of 23 = 8 base pages of memory. Each base page of physical memory has metadata associated with it which is stored in struct page objects, with aggregate blocks of 1 or more base pages represented as a struct folio object.

### P0021-11

For convenience we define the useful notion of a Page Frame Number (PFN) which is simply the physical address divided by the page size, in other words if you were to conceive of physical pages as elements in an array, the PFN is the index of a page in that array. PFN_PHYS() and PHYS_PFN() are used to convert between the two.

PDF 视觉核对：`P0021-01` 的 `212` 实为 2 的 12 次方；`P0021-10` 的 `23` 实为 2 的 3 次方。译文按原页上标恢复。`P0021-10` 在 PDF 中分成两个自然段，抽取文本合为一单元；译文保留两个自然段。

## PDF 物理页 22

### P0022-01

Memory is further divided into page blocks (the order of which is defined by pageblock_order, 9 on x86-64, i.e. 512 pages). These are the smallest number of pages which can have a migrate type applied to them. A migrate type determines whether pages can be migrated i.e. moved around, described by enum migratetype. More on this later.

### P0022-02

Let’s examine an example physical memory layout in Figure 2-1.

### P0022-03

Node 2

### P0022-04

Zone C

### P0022-05

Node 1

### P0022-06

Page

### P0022-07

Page block

### P0022-08

Zone B

### P0022-09

Node 0

### P0022-10

Zone A

### P0022-11

Physical address 0

### P0022-12

Figure 2-1: Example physical memory layout

### P0022-13

The line represents physical memory from zero to the maximum available to the system.

### P0022-14

Note that this diagram excludes memory holes, (blocks of physical memory inaccessible for use as ordinary memory—either empty, reserved or used by devices) for simplicity.

### P0022-15

Each node and zone subdivides the physical address space into contiguous blocks of memory, with zones overlapping nodes. Each node and zone are page-aligned so base pages belong definitely to a node and a zone.

### P0022-16

![Vector illustrations or tables on PDF page 22](../images/page-0022-vector-snapshot.png)

PDF 视觉核对：图 2-1 的节点、内存区、页、页块及物理地址标签均可见；抽取文本中图内标签顺序不等同于二维图示位置，译文保留全部标签及原页快照。

## PDF 物理页 23

### P0023-01

N O T E It is actually possible for distinct nodes and zones to overlap one another, for instance in cases where access times for memory in the overlapping region are equivalent in each node, however for the sake of brevity we will assume these ranges are distinct.

### P0023-02

## 2.1 struct page

### P0023-03

In order to manage pages of memory we must store metadata about them— flags to identify what characteristics the page has, reference count to determine whether we can free the page or not and a whole host of other metadata specific to how they are used.

### P0023-04

N O T E Rather than confuse matters and include every permutation of kernel configuration and platform we focus on modern 64-bit, little-endian architectures with sensible configurations. This might seem like heresy, but trying to cover everything would render this book unreadable and my sanity unknowable.

### P0023-05

The data type that encapsulates this data is struct page which, for modern 64-bit systems contains:

### P0023-06

- A flags field which specifies attributes of the page and additionally en- codes zone and optionally node information (it can also encode ‘section’ information under certain configuration options, this is out of scope at this point.) set via set_page_zone() and set_page_node() and accessed via page_zonenum() and page_to_nid().

### P0023-07

- A 40-byte metadata union, a union of a series of data structures which varies depending on what the page is being used for. This is used to store pertinent metadata to the page depending on type, or if used for ‘slab’ pages (see the slab chapter for more on this) the whole struct page is cast to a struct slab object, which shares flags, _refcount and memcg_data fields but overwrites the metadata union and _mapcount/page_type fields.

### P0023-08

- If not a slab page—a union of either a _mapcount variable (which should be accessed via page_mapcount()) counting page table mappings if the page is mappable in userland (or a page_type field giving further details on the page type.

### P0023-09

- A reference count _refcount field (which should be accessed via page_ref_count()) used to determine if this page can be freed typically incremented by get_page() and decremented by put_page().

### P0023-10

- A memcg_data field used to store data pertinent to memory cgroups, typi- cally a pointer to a cgroup data structure.

### P0023-11

In total the size of the structure on a modern x86-64 system is 64 bytes (the typical size of a L1 cache line) and is typically laid out in such a way that it is accessed contiguously in memory meaning that struct page objects can be accessed very efficiently.

### P0023-12

Each struct page represents the smallest page size the kernel (and typically the system) supports (e.g. for x86-64 this is 4 KiB), however physically contiguous pages can be compounded together resulting in compound

源文注意：`P0023-08` 的括号不成对；译文按原句的 `_mapcount` 与 `page_type` 二选一关系表述。`P0023-12` 与下一页 `P0024-01` 构成跨页句。

## PDF 物理页 24

### P0024-01

pages allocated as a block. In order to square this circle we designate the first struct page of a compound page a head page and the remainder tail pages.

### P0024-02

Compound pages will always consist of a power-of-2 number of base pages equal to 2order and referred to as ‘order-N’ pages, e.g. an order-0 page is 20 = 1 base page in size, an order-1 page is 21 = 2 base pages in size, an order-2 page is 22 = 4 base pages in size and so forth.

### P0024-03

To add to the confusion, it is possible to allocate higher order pages without them being compound – in which case it is assumed the owner of the page simply knows which struct page represents the higher-order page. In order to obtain a compound page, the __GFP_COMP flag must be set (more on GFP flags later).

### P0024-04

The terminology is confusing here – both higher order pages and base pages are referred to simply as pages. A good rule of thumb is, unless qualified as a ‘compound’ page or an ‘order-N’ page, it is usually safe to assume that the term ‘page’ refers to a page of base size, especially when expressed as a unit e.g. ‘137 pages’.

### P0024-05

Overall the philosophy of struct page is to utilise the space taken up by each object as efficiently as possible, squeezing out the available space for all its worth. As a result there is a heavy use of unions overloading the use of each offset within the struct as well as the aforementioned casting of struct page to struct slab (this object is used for slab allocation, see the slab chapter for more on this).

### P0024-06

Historically when a struct page has been referred to (for example as a function parameter), it has not been possible to guarantee that it wasn’t a tail page. The solution until recently has been to always invoke compound_head() which, if it was indeed a tail page exchanged it for its head.

### P0024-07

However rather sensibly the kernel has moved towards explicitly indicating that these parameters are not tail pages so that this uncertainty can be eliminated. This is achieved by using the struct folio type which maps oneto-one to a struct page but is always either non-compound or a head page. Helper functions exist to ease the transition as interfaces are updated, and for the moment struct folio contains a top-level union with a struct page so it is very easy to convert between the two. More on this later.

### P0024-08

After excising fields that aren’t relevant to a modern x86-64 system the definition is as follows, as shown in Listing 2-1.

### P0024-09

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

PDF 视觉注意：`P0024-02` 的 `2order`、`20`、`21`、`22` 是上标表达，译文按 `2^order`、`2⁰`、`2¹`、`2²` 恢复；`P0024-09` 代码块逐字复制自抽取源文。

## PDF 物理页 25

### P0025-01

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

### P0025-02

The _struct_page_alignment define specifies that the page should be aligned to double system word size (e.g. 16 bytes for 64-bit systems) if CONFIG_HAVE_ALIGNED_STRUCT_PAGE is set which it typically will be on modern systems. This permits the SLUB allocator to perform atomic operations at this size for better performance. Ultimately for x86-64 and arm64 this should have no impact as in both cases struct page will be of cache line size – i.e. 64 bytes, as shown in Listing 2-2.

### P0025-03

```text
66  #ifdef CONFIG_HAVE_ALIGNED_STRUCT_PAGE
67  #define _struct_page_alignment  __aligned(2 * sizeof(unsigned long))
68  #else
69  #define _struct_page_alignment
70  #endif
Listing 2-2: include/linux/mm_types.h: _struct_page_alignment
```

### P0025-04

In graphical form (the digits on the left indicate byte offset, the vertical divisions indicate either different entries in a union or being cast to another type) as shown in Figure 2-2.

### P0025-05

![Vector illustrations or tables on PDF page 25](../images/page-0025-vector-snapshot.png)

清单 2-1 的后半和清单 2-2 的代码块按抽取源文逐字复制；清单标签原本被提取器并入围栏，译文在围栏外另给中文标题。

## PDF 物理页 26

### P0026-01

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

### P0026-02

(metadata union)

### P0026-03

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

### P0026-04

Userspace mappable Kernel non-slab page Slab page

### P0026-05

Figure 2-2: struct page layout for a typical 64-bit architecture

### P0026-06

### 2.1.1 Metadata

### P0026-07

#### 2.1.1.1 Anonymous/page cache pages If a page is either allocated as a simple ‘anonymous’ page (i.e. not tied to a file and not used for any special purpose requiring more metadata) or is a part of the page cache (a page containing data for a memory-mapped file, either explicitly mapped in or cached automatically, see later chapter on this topic) then the metadata union used is, as shown in Listing 2-3.

### P0026-08

```text
82                  struct {        /* Page cache and anonymous pages */
83                            /**
84                           * @lru: Pageout list, eg. active_list protected by
85                           * lruvec->lru_lock.  Sometimes used as a generic list
```

### P0026-09

![Vector illustrations or tables on PDF page 26](../images/page-0026-vector-snapshot.png)

图 2-2 的数字和字段被提取为两个围栏块，按源文逐字保留；译文在围栏外翻译可读图示类别。`P0026-07` 中标题与正文被提取器并入一个单元，译文分段但沿用同一编号。

## PDF 物理页 27

### P0027-01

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

### P0027-02

### This consists of:

### P0027-03

- lru/mlock_count – A union of either a list head field, lru, which is used to connect the page to a list maintained in possibly Least Recently Used (LRU) order or, if the page contains LRU list metadata itself, then the field is mlock_count a count of the number of times this memory has been mlock()’d.

### P0027-04

- mapping – A rather deceptively typed and named field – it points to a page cache-specific struct address_space mapping field if this page is part of the page cache (as one might expect), however the lower 2 bits are given over to flags and if the PAGE_MAPPING_ANON flag is set alone it will instead point to a struct anon_vma object (see later chapter on this topic). If the page does not appear on LRU lists (termed ‘non-LRU’) it may set the the PAGE_MAPPING_MOVABLE flag in which case the mapping points at a struct movable_operations object. Finally, if the flags are set to PAGE_MAPPING_KSM (a combination of the prior two) it points to a private

`P0027-04` 与 `P0028-01` 是跨页的同一列表项。清单 2-3 代码围栏中包含被提取器并入的英文标题，译文保留原块并另给中文标题。

## PDF 物理页 28

### P0028-01

KSM data structure. KSM is Kernel Samepage Merging, which allows for memory pages to be de-duplicated, typically used by virtual machines. All rather confusing!

### P0028-02

- index – If this page is within a page (or swap) cache this field indicates the offset of this page within the mapped file.

### P0028-03

- private – A field containing private data that the filesystem which owns the page can use for its own purposes (see the PG_private comment for more details).

### P0028-04

N O T E A list head is a structure containing pointers to previous and next nodes in a doublylinked ring list, implemented neatly by keeping nodes within structures and using the statically known offset of the entry from the start of the structure to be able to retrieve node contents at compile-time, see include/linux/list.h to see the implementation.

### P0028-05

We examine this in graphical form in Figure 2-3.

### P0028-06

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

### P0028-07

Anonymous page Page cache

### P0028-08

Figure 2-3: Anonymous page/page cache metadata union struct

### P0028-09

![Vector illustrations or tables on PDF page 28](../images/page-0028-vector-snapshot.png)

图 2-3 的偏移和字段按源文逐字保留，可读类别和图题在围栏外翻译；原页快照保留。

## PDF 物理页 29

### P0029-01

#### 2.1.1.2 Tail pages Tail page metadata is represented in a slightly less clear fashion – two unions containing overlapping information from the following structs, as shown in Listing 2-4.

### P0029-02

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

### P0029-03

Every tail page has the compound_head field set which is a pointer to the head page with the lower bit additionally set (this is how we identify tail pages via PageTail()). This is set by set_compound_head(), as shown in Listing 2-5.

### P0029-04

```text
806  static __always_inline void set_compound_head(struct page *page, struct page *
head)
807  {
808          WRITE_ONCE(page->compound_head, (unsigned long)head + 1);
809  }
Listing 2-5: include/linux/page-flags.h: set_compound_head()
```

### P0029-05

### The call stack for this is prep_compound_page() which calls prep_compound_tail(), as shown in Listing 2-6.

### P0029-06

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

`P0029-01` 把小节标题与首段并为一单元，译文拆为标题和段落。`P0029-05` 在 PDF 为普通段落，提取器误标 `###`；译文按 PDF 段落处理。三个清单围栏逐字复制，另列中文标题。

## PDF 物理页 30

### P0030-01

Note that this sets the mapping field to the known ‘poisoned’ value TAIL_MAPPING to mark these pages as being tail pages to make them more easily identifiable when debugging.

### P0030-02

The first tail page contains additional information on the compound page (since a page is compound if it contains more than one of the minimum page size, we know for sure there will be at least one tail page to place this in).

### P0030-03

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

### P0030-04

Note that we set the initial mapcount field to -1 to indicate that no mapping has yet been established. Examining the setters and getters referenced here in Listing 2-8.

### P0030-05

```text
891  static inline void set_compound_page_dtor(struct page *page,
892                  enum compound_dtor_id compound_dtor)
893  {
894          VM_BUG_ON_PAGE(compound_dtor >= NR_COMPOUND_DTORS, page);
895          page[1].compound_dtor = compound_dtor;
896  }
Listing 2-8: include/linux/mm.h: set_compound_page_dtor()
```

### P0030-06

### The compound order is set in set_compound_order() as shown in Listing 2-9.

### P0030-07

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

### P0030-08

### We obtain the compound mapcount via compound_mapcount_ptr() as shown in Listing 2-10.

### P0030-09

```text
309  static inline atomic_t *compound_mapcount_ptr(struct page *page)
```

PDF 视觉核对：`P0030-03` 的说明段落被抽取器并入代码围栏；译文将说明翻译为正文，仅从行 793 起逐字复制代码与清单标签。`P0030-06`、`P0030-08` 在 PDF 是普通段落，提取器误标为三级标题。清单 2-10 在下一物理页继续。

## PDF 物理页 31

### P0031-01

```text
310  {
311          return &page[1].compound_mapcount;
312  }
Listing 2-10: include/linux/mm_types.h: compound_mapcount_ptr()
```

### P0031-02

Finally, we obtain the compound pincount via compound_pincount_ptr() as shown in Listing 2-11.

### P0031-03

```text
314  static inline atomic_t *compound_pincount_ptr(struct page *page)
315  {
316          return &page[1].compound_pincount;
317  }
Listing 2-11: include/linux/mm_types.h: compound_pincount_ptr()
```

### P0031-04

The order referred to here defines the number of pages compounded together – the number of base pages contained in a compound page is equal to 2order. using a power-of-2 allows us to use a buddy allocator to efficiently allocate (more on that later!) The maximum order is equal to MAX_ORDER - 1 (typically 10, i.e. 210 = 1024 pages, on x86-64 this is 4 MiB).

### P0031-05

You can see that each field being set is offset by 1 from the head page – confirming that this data is stored in the first tail page.

### P0031-06

We can see how these are invoked by prep_compound_page() in Listing 2-12.

### P0031-07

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

### P0031-08

Here __SetPageHead() sets a flag to indicate that the page is a head page, before invoking the functions we have explored above. These flag options are generated using macros, e.g. __SETPAGEFLAG() and ultimately set the flags field in the struct page object.

### P0031-09

The deferred_list field is used by the transparent huge page (see later chapter on this topic) logic to store individual constituent pages for deferred processing, typically accessed via page_deferred_list().

### P0031-10

Huge pages (page sizes larger than the smallest supported page size) must consist of a compound page so we know will have at least two tail pages and therefore can safely reference a second tail page, as shown in Listing 2- 13.

`P0031-01` 续接上一页清单 2-10，代码按源文复制。`P0031-04` 中的 `2order` 和 `210` 是 PDF 上标，译文恢复为 `2^order`、`2¹⁰`。

## PDF 物理页 32

### P0032-01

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

### P0032-02

### We examine this in graphical form in Figure 2-4.

### P0032-03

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

### P0032-04

First tail page Second tail page (if huge) All other tail pages

### P0032-05

Figure 2-4: Tail page metadata union fields

### P0032-06

### Reviewing what each field is used for:

### P0032-07

- compound_head – Pointer to the head page of the compound page with its high bit set (e.g. if the head page resided at 0xf00ba100 then this value would be 0xf00ba101 and require the lower bit to be masked off). A com- mon task for a function that takes a struct page as an argument is to check whether the page is in fact a tail page and in that case obtain its head. This is achieved through the compound_head() macro (more on this later!) this field allows us to determine if a page is a tail page via PageTail() or more generally compound via PageCompound().

### P0032-08

![Vector illustrations or tables on PDF page 32](../images/page-0032-vector-snapshot.png)

PDF 原页 `P0032-07` 写指针的 “high bit set”，但同句示例 `0xf00ba100`→`0xf00ba101` 且说屏蔽 “lower bit”，与前文最低位标记相冲突。译文逐字保留“高位”和示例，待人工核对原著版本。`P0032-02`、`P0032-06` 是 PDF 普通段落，抽取器误标标题。

## PDF 物理页 33

### P0033-01

- compound_dtor – This determines the destructor for the compound page, i.e. the function to invoke on freeing of the page. This is one of enum compound_dtor_id (see Listing 2-14) which is used to index into the compound_page_dtors array (see Listing 2-15) to invoke the appropriate de- structor in destroy_large_folio().

### P0033-02

```text
877  /* Keep the enum in sync with compound_page_dtors array in mm/page_alloc.c
```

### P0033-03

*/

### P0033-04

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

### P0033-05

### We examine the compound page destructor array in Listing 2-15.

### P0033-06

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

### P0033-07

- compound_order – As previously discussed, this defines the order of the possibly-compound page, expressed as a power-of-two – an order-1 page is 21 = 2 base pages in size (e.g. 8 KiB for x86-64), an order-2 page is 22 = 4 base pages in size and so on.

### P0033-08

- compound_mapcount – A count of the number of times the compound page as a whole has been mapped into virtual memory. This super- sedes the _mapcount field in any of individual struct page components of the the compound page and is referenced instead by functions such as compound_mapcount()/folio_entire_mapcount() and page_mapcount() if the page is compound.

### P0033-09

- compound_pincount – When the compound page constitutes user memory and these pages are ‘pinned’ in place (i.e. made such that they cannot

`P0033-02` 与 `P0033-03` 是被提取器拆开的一个 C 注释，译文将注释按原顺序确定性拼回；`P0033-09` 与下一页 `P0034-01` 是一个跨页列表项。

## PDF 物理页 34

### P0034-01

be moved or paged out, more on user pages and pinning later), this field is used to store a precise count of the number of times the compound page has been pinned.

### P0034-02

- compound_nr – A field added for convenience in 64-bit architectures which is equal to 2compound_order i.e. the number of base pages this compound page occupies.

### P0034-03

- deferred_list – As described previously, this is used as part of the trans- parent huge page functionality, see later chapter on this topic.

### P0034-04

#### 2.1.1.3 Page table pages Page tables (see later chapter on this topic) require a lock to synchronise changes, and typically it is efficient to ‘split’ these locks at the lowest two page table levels (designated ‘PTEs’ and ‘PMDs’ – we go into more detail on what these mean in the next chapter) so there are separate locks for each individual page. Additionally there are some huge page and architecturespecific metadata that is convenient to store in the essentially ‘free’ data store that is a struct page in use. Examining the struct as shown in Listing 2-16.

### P0034-05

N O T E Note as with the struct page code listing we are assuming ALLOC_SPLIT_PTLOCKS is not set which is the case for modern 64-bit architectures as this parameter is determined by whether the spinlock size exceeds the number of bytes in an unsigned long which will not be the case unless lock debugging is configured.

### P0034-06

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

### P0034-07

Note that the padding in this struct ensures the tail page bit in compound_head is clear so PageTail() will return false, and as a non-tail page efforts space is left to ensure the mapping field from the page cache struct is null (you will note that the metadata union structs each go to pains to ensure this is the case – the struct page will be zeroed other than fields in use). Similarly, where the mapping would be for the anonymous/page cache entry is kept zeroed to avoid mistaking the page for either an anonymous or page cache one.

`P0034-04` 合并小节标题与正文，译文拆出标题。`P0034-02` 的 `2compound_order` 是上标表达，按 `2^compound_order` 恢复。

## PDF 物理页 35

### P0035-01

Considering each field:

### P0035-02

- pmd_huge_pte – This is used by the transparent hugepage functionality (see later chapter on this topic) to tie a potentially huge PMD to an un- derlying fallback PTE. Its type is pgtable_t which for x86-64 and arm64 is typedef’d to a struct page*. If USE_SPLIT_PMD_PTLOCKS is set (typically the case, see below) then pmd_huge_pte() references this field.

### P0035-03

- pt_mm – This is used by the x86 architecture to store a pointer from the PGD page table to its relevant struct mm_struct (more on this later!)

### P0035-04

- pt_frag_refcount – This is a PowerPC-specific field (for sake of brevity I examine only x86-64 in this book).

### P0035-05

- ptl – This lock is used for PTE page tables when USE_SPLIT_PTE_PTLOCKS is set (when the maximum number of cores defined by CONFIG_NR_CPUS, which typically defaults to at least 64, is greater than or equal to CONFIG_SPLIT_PTLOCK_CPUS, which typically defaults to 4, so this is almost certainly the case for any modern system) and used for PMD page ta- bles when USE_SPLIT_PMD_PTLOCKS is set (when USE_SPLIT_PTE_PTLOCKS and CONFIG_ARCH_ENABLE_SPLIT_PMD_PTLOCK are set which is typically the case), otherwise a shared lock is used.

### P0035-06

We examine this in graphical form in Figure 2-5.

### P0035-07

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

### P0035-08

x86-64 PowerPC Other architectures

### P0035-09

Figure 2-5: Page table metadata union struct

### P0035-10

![Vector illustrations or tables on PDF page 35](../images/page-0035-vector-snapshot.png)

图 2-5 字段和偏移按源文逐字保留；图中架构类别和图题另译为中文。

## PDF 物理页 36

### P0036-01

#### 2.1.1.4 Other metadata There are additional structs contained in the struct page metadata union that are very specific and less core to the functioning of the physical memory allocator so I won’t go over them in detail, however for completeness let’s examine them, starting with the page_pool metadata union struct as shown in Listing 2-17.

### P0036-02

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

### P0036-03

### We examine the page_pool metadata union struct in graphical form in Figure 2-6.

### P0036-04

![Vector illustrations or tables on PDF page 36](../images/page-0036-vector-snapshot.png)

`P0036-01` 在抽取文本中合并标题和正文；译文分段。`P0036-03` 在 PDF 是普通段落，抽取器误标标题。代码清单逐字复制。

## PDF 物理页 37

### P0037-01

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

### P0037-02

32-bit architecture 64-bit architecture

### P0037-03

Figure 2-6: page_pool metadata union struct

### P0037-04

Note that pp_magic maintains clear lower bits to ensure it isn’t misidentified as a compound tail page via PageTail() and equally the mapping offset is kept zeroed to ensure that the page is not inadvertently mistaken for a page cache entry.

### P0037-05

### We examine the ZONE_DEVICE metadata union struct in Listing 2-18.

### P0037-06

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

### P0037-07

![Vector illustrations or tables on PDF page 37](../images/page-0037-vector-snapshot.png)

`P0037-05` 在 PDF 是普通段落；`P0037-06` 的清单 2-18 在下一页续接。图示文本和代码从源文逐字复制。

## PDF 物理页 38

### P0038-01

```text
180                           * pmem backed DAX files are mapped.
181                              */
182                    };
Listing 2-18: include/linux/mm_types.h: ZONE_DEVICE metadata union struct
```

### P0038-02

We examine the ZONE_DEVICE metadata union struct in graphical form in Figure 2-7.

### P0038-03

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

### P0038-04

Figure 2-7: ZONE_DEVICE metadata union struct

### P0038-05

While the struct defines the upper two parameters (again noting that alignment of the pgmap pointer will ensure that lower bits are clear to avoid misidentification of the page) the lower three are adapted from the Anonymous page/page cache metadata union struct.

### P0038-06

#### 2.1.1.5 RCU head Finally, the metadata union contains a Read, Copy, Update (RCU) data structure – struct rcu_head – for use in freeing pages from the slab allocator efficiently. This appears to be unnecessary as struct slab declares this separately and shares bits with the struct page object.

### P0038-07

![Vector illustrations or tables on PDF page 38](../images/page-0038-vector-snapshot.png)

`P0038-06` 合并小节标题和正文，译文拆分；原文 “appears to be unnecessary” 的不确定语气保留。

## PDF 物理页 39

### P0039-01

### 2.1.2 struct slab

### P0039-02

The struct slab object is declared separately from struct page and does not form part of its metadata union but is however cast to/from it, converting from pages to slabs via page_slab() and back again via slab_page(). It is therefore effectively a metadata union entry, though maintained in a separate data structure and as per figure 2-2.

### P0039-03

This object is used to track state relating to the kernel slab allocator caching objects for allocation in this page, see later chapter on this topic.

### P0039-04

I won’t dwell too long on what each field refers to as going into detail on this is better suited to the slab chapter however, briefly, each of the three different slab allocators (SLAB, SLUB and SLOB) typically share the following fields:

### P0039-05

- slab_list – The doubly-linked list node that allows slab pages to be placed on free lists as deemed appropriate by the specific slab algorithm used. Alignment of this field ensures the lowest bit will be clear and so it won’t be mistaken by PageTail() for a tail page.

### P0039-06

- rcu_head – This forms the fundamental data structure permitting the use of Read, Copy, Update (RCU) for struct slab objects. I will cover the specifics of this in more detail in the slab chapter. Similar to slab_list alignment ensures this won’t be mistaken for a tail page.

### P0039-07

- slab_cache – The slab cache object this particular slab belongs to. Note that this coincides with the anonymous page/page cache mapping field so we rely on alignment here to ensure the lower bits will not be set falsely indicating an anonymous or movable page.

### P0039-08

We examine the struct slab data structure in Listing 2-19.

### P0039-09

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

`P0039-09` 的清单 2-19 在下一 PDF 物理页继续。

## PDF 物理页 40

### P0040-01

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

### P0040-02

There are different slab allocators available and the structure varies according to which one is used (and if SLUB is chosen, whether the CONFIG_SLUB_CPU_PARTIAL configuration options is set).

### P0040-03

### We examine each class of slab allocator in turn.

`P0040-01` 续接清单 2-19；`P0040-03` 在 PDF 是普通段落，抽取器误标标题。

## PDF 物理页 41

### P0041-01

#### 2.1.2.1 SLAB allocator

### P0041-02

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

### P0041-03

Active slab page RCU freeing slab page

### P0041-04

```text
Figure 2-8: CONFIG_SLAB struct slab
```

### P0041-05

Each different allocator has slightly different fields, examining fields specific to the SLAB allocator (unfortunately slab allocation is out of scope for the book):

### P0041-06

- freelist – A First In-First Out (FIFO) queue of indexes of free objects indexing into s_mem.

### P0041-07

- s_mem – A contiguous array of slab objects which freelist indexes into.

### P0041-08

- active – This is a count of the number of slab objects in use (i.e. that have been allocated from this page).

### P0041-09

![Vector illustrations or tables on PDF page 41](../images/page-0041-vector-snapshot.png)

图号标题被提取器误置于代码围栏，译文将其作为普通图题翻译；图示数值和技术标识符原样复制。

## PDF 物理页 42

### P0042-01

#### 2.1.2.2 SLUB allocator

### P0042-02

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

### P0042-03

Active slab page Active, per-CPU partial caches RCU freeing slab page

### P0042-04

```text
Figure 2-9: CONFIG_SLUB struct slab
```

### P0042-05

Note that the ‘active, per-CPU partial caches’ fields here are enabled by setting the CONFIG_SLUB_CPU_PARTIAL configuration option.

### P0042-06

Briefly examining each SLUB-specific field:

### P0042-07

- next – (only if CONFIG_SLUB_CPU_PARTIAL is set) If the current slab object only represents a partial portion of the overall cache, this points at the next slab.

### P0042-08

- slabs – (only if CONFIG_SLUB_CPU_PARTIAL is set) The number of slabs in this particular cache.

### P0042-09

- freelist – Thread-safe accessible list of free objects.

### P0042-10

- counters – This consists of the bitfields inuse, objects and frozen, with the counters variable provided for convenience to enable copying all of them at once.

### P0042-11

![Vector illustrations or tables on PDF page 42](../images/page-0042-vector-snapshot.png)

图号标题被提取器误置于代码围栏，译文将其作为普通图题翻译；图示数值和技术标识符原样复制。

## PDF 物理页 43

### P0043-01

#### 2.1.2.3 SLOB allocator

### P0043-02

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

### P0043-03

Briefly examining fields unique to the SLOB:

### P0043-04

```text
• freelist – Pointer to the first free struct slob_block.
```

### P0043-05

- units – If positive, indicates the size of this block, if negative indicates the offset of the next block.

### P0043-06

### 2.1.3 Page flags

### P0043-07

Page flags describing their attributes are kept in three separate fields in struct page:

### P0043-08

![Vector illustrations or tables on PDF page 43](../images/page-0043-vector-snapshot.png)

`P0043-04` 的列表项被提取器误置于代码围栏，PDF 为普通列表项；已翻译。图示原样复制。

## PDF 物理页 44

### P0044-01

- struct page->flags – This field specialises any of a large number of flags each of which are defined in enum pageflags. There are 28 basic flags as well as additional flags which overload these.

### P0044-02

- struct page->page_type – This field defines additional fields for non-slab, non-user mappable pages, declared as preprocessor macros but still maintaining the same PG_ prefix as flags fields.

### P0044-03

- struct page->mapping – The lower two bits of this field can be set to ei- ther PAGE_MAPPING_ANON, PAGE_MAPPING_MOVABLE, or the combination of both – PAGE_MAPPING_KSM. These indicate whether the page is anonymous, mov- able or part of the Kernel Samepage Merging (KSM) functionality. These of course are prefixed with the PAGE_MAPPING_ prefix.

### P0044-04

The majority of page flags and related functions are defined in the include/linux/page-flags.h header. Flags are accessed by test/set/clear functions of the form xxxPageyyy. The majority are generated by macros, but a few which require special handling are manually declared. Regardless they all follow the same naming convention:

### P0044-05

- Pagexxx() – This is a boolean function that simply tests whether the flag is set or not.

### P0044-06

- SetPagexxx() – This sets the flag and guarantees this is done atomically.

### P0044-07

- __SetPagexxx() – This sets the flag but is not guaranteed to be atomic.

### P0044-08

- TestSetPagexxx() – This sets the flag and returns the old state as a boolean, guaranteed to be done atomically.

### P0044-09

- ClearPagexxx() – This clears the flag and guarantees this is done atomi- cally.

### P0044-10

- __ClearPagexxx() – This clears the flag but is not guaranteed to be atomic.

### P0044-11

- TestClearPagexxx() – This clears the flag and returns the old state as a boolean, guaranteed to be done atomically.

### P0044-12

In most cases, flags specify a policy which performs a check on the page and potentially transforms which page the flags are accessed on:

### P0044-13

- PF_POISONED_CHECK – Checks whether the flags field is set to a known ‘poi- son’ value meaning that the flags are invalid via PagePoisoned(). This is always enforced and checked by all policies below in addition to their own checks.

### P0044-14

- PF_ANY – Can be used on any page, regardless of whether it is compound, head or tail.

### P0044-15

- PF_HEAD – Transform page to a head page if its compound or do nothing if not via compound_head() .

### P0044-16

- PF_ONLY_HEAD – Always check to ensure this isn’t a tail page.

### P0044-17

- PF_NO_TAIL – Check to ensure this is not a tail page if setting/clearing.

### P0044-18

- PF_NO_COMPOUND – Check to ensure it isn’t a compound page if setting/- clearing.

命名、原子性、返回旧状态及策略条件按原文逐项对齐；页 45 续列 `PF_SECOND`。

## PDF 物理页 45

### P0045-01

- PF_SECOND – Always check to ensure it is a head page, accesses flags on second page (i.e. first tail page).

### P0045-02

Note that these checks are performed via VM_BUG_ON_PGFLAGS() which will only do something meaningful at runtime if CONFIG_DEBUG_VM_PGTABLE is configured.

### P0045-03

We examine all available page flag helpers in Table 2-1.


## PDF 物理页 46

### P0046-01

## Table 2-1: Page flag helpers

### P0046-02

### Test Set Clear Policy Flag

### P0046-03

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

### P0046-04

# Key:

### P0046-05

![Vector illustrations or tables on PDF page 46](../images/page-0046-vector-snapshot.png)

表 2-1 所有技术标识符逐字复制，表头另译。PDF 中 `Key:` 是普通图例标签，抽取器误标为一级标题。

## PDF 物理页 47

### P0047-01

- (no symbol) – Denotes that the flag is stored in struct page->flags and the function was generated by a macro.

### P0047-02

- ∗– Denotes that the flag is stored in struct page->page_type and the func- tion was generated by a macro.

### P0047-03

- ∗∗– Denotes that the function refers to a struct page->flags flag but is implemented manually rather than being generated by a macro.

### P0047-04

- † – Denotes that the flag is stored in struct page->mapping and is imple- mented manually rather than being generated by a macro.

### P0047-05

- ‡ – Denotes that the function is implemented manually but has no flag associated with it but follows the same naming convention.

### P0047-06

- ←– Denotes a flag that overloads an existing flag rather than having its own bit assigned.

### P0047-07

The PG_arch_1, PG_arch_2 and PG_fscache flags from enum pageflags do not have functions associated with them so they were excluded from the preceding table. Additionally, a number of these flags are dependent on config options being set to be available.

### P0047-08

We will examine each flag individually, however before we do so let’s examine the key struct folio data structure.

### P0047-09

## 2.2 struct folio

### P0047-10

While compound pages are a useful abstraction they cause an unfortunate ambiguity for any code working with a pointer to a struct page – you might always be dealing with an arbitrary tail page. This is a problem because compound page metadata is located either on the head page or one of the tail pages immediately following it.

### P0047-11

As a result, any function that must process a struct page has historically passed it through compound_head() which takes a page as input and is guaranteed to returns either the head page if it is compound or the page itself if it is not.

### P0047-12

This is clearly suboptimal and results in functions being unintentionally weakly typed – there is no way to know whether a function parameterised by struct page is intended to interact with head (or non-compound) pages or tail pages without examining the code carefully.

### P0047-13

struct folio addresses these shortcomings by explicitly guaranteeing that it is either non-compound or the head of a compound page. it is binary-compatible with struct page and can be used in place of it with the use of some wrapper functions which translate between struct page and struct folio – page_folio() and folio_page().

### P0047-14

These wrapper functions are intended to be removed the kernel over time as it moves towards using struct folio’s directly in more and more places.

### P0047-15

The struct folio declaration also provides a wonderful description: “A folio is a physically, virtually and logically contiguous set of bytes. It is a power-of-two in size, and it is aligned to that same power-of-two. It is at

`P0047-15` 与下一页 `P0048-01` 是同一段 `struct folio` 定义引文。

## PDF 物理页 48

### P0048-01

least as large as PAGE_SIZE. If it is in the page cache, it is at a file offset which is a multiple of that power-of-two. It may be mapped into userspace at an address which is at an arbitrary page offset, but its kernel virtual address is aligned to its size.”

### P0048-02

We will examine allocation of physical memory later in this chapter and virtual memory in the next, but suffice to say the two are aligned precisely as described here.

### P0048-03

### We examining the struct folio data structure in Listing 2-20.

### P0048-04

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

`P0048-03` 在 PDF 是普通段落，提取器误标标题；清单 2-20 在后页续接。

## PDF 物理页 49

### P0049-01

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

### P0049-02

This mirrors the struct page structure for anonymous/page cache pages, and is unioned with the struct page type for convenience (this is used by folio_page()).

### P0049-03

### We examine this in graphical form in Figure 2-11.

### P0049-04

![Vector illustrations or tables on PDF page 49](../images/page-0049-vector-snapshot.png)


## PDF 物理页 50

### P0050-01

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

### P0050-02

Anonymous page Page cache Page union

### P0050-03

```text
Figure 2-11: struct folio
```

### P0050-04

As the majority of use cases of page structures are anonymous pages or page cache pages, the folio data structure directly contains these fields which are binary-compatible with struct page (i.e. fields are placed precisely at the same offsets as the same fields in struct page).

### P0050-05

### Let’s examine the code of helpers which convert between struct page and struct folio code.

### P0050-06

folio_page() and its sister function page_folio() are key amongst these as they allow for the transition between struct page and struct folio.

### P0050-07

### We examine page_folio() in Listing 2-21.

### P0050-08

```text
262  /**
263   * page_folio - Converts from page to folio.
264   * @p: The page.
```

### P0050-09

![Vector illustrations or tables on PDF page 50](../images/page-0050-vector-snapshot.png)

图 2-11 的英文图题被提取器误置于围栏；译文作为普通图题。`P0050-05`、`P0050-07` 在 PDF 是普通段落。清单 2-21 在下一页续接。

## PDF 物理页 51

### P0051-01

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

### P0051-02

### We examine folio_page() in Listing 2-22.

### P0051-03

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

### P0051-04

As the transition from page to folio can be taken from any base page page_folio() implicitly applies _compound_head() which is the untyped version of compound_head(), and thus this function need only be parameterised only by the page.

### P0051-05

folio_page() is a little trickier, as the caller may either wish to access the head page or a specific tail page. This is addressed by providing an index parameter so the caller can indicate which page is required.

### P0051-06

As some flags are located on tail pages, it is convenient to have a helper function which retrieves page flags located on a specific page, which is provided by folio_flags() as shown in Listing 2-23.

### P0051-07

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


## PDF 物理页 52

### P0052-01

```text
Listing 2-23: include/linux/page-flags.h: folio_flags()
```

### P0052-02

Which does what you’d expect, with debug assertions to check sanity (enabled only if CONFIG_DEBUG_VM_PGTABLE is set). The assertions ensure that the folio page isn’t a tail page (this would imply something had gone horribly wrong) and if a tail page is being tested, that the head page has PG_head set asserting that this is a compound page under examination.

### P0052-03

The struct folio fields have the same meaning as struct page and similarly _mapcount and _refcount fields should not be accessed directly but via folio_mapcount() and folio_ref_count() respectively (though the reference count will typically be handled by folio_get() and folio_put()).

### P0052-04

Flag helpers are generated in the same way they are for struct page’s in the include/linux/page-flags.h header, only with the convention that they have a folio_ prefix rather than a Page one. Additionally policies are not enforced in the same way, rather the macros prefix the specified policy with FOLIO_ and defines are set for each policy, e.g. FOLIO_PF_ANY. This selects the appropriate page to check via folio_flags() but skips any CONFIG_DEBUG_VM_PGTABLE checks. Examining equivalent folio prefixes:

### P0052-05

```text
• folio_test_xxx() (equivalent of Pagexxx())
• folio_set_xxx() (equivalent of SetPagexxx())
• __folio_set_xxx() (equivalent of __SetPagexxx())
• folio_test_set_xxx() (equivalent of TestSetPagexxx())
• folio_clear_xxx() (equivalent of ClearPagexxx())
• __folio_clear_xxx() (equivalent of __ClearPagexxx())
• folio_test_clear_xxx() (equivalent of TestClearPagexxx())
```

### P0052-06

We Examine all folio flag helpers in Table 2-2.

`P0052-01` 的清单标题及 `P0052-05` 的列表被提取器误置于围栏；按 PDF 作为图题/列表翻译。`P0051-07` 的代码主体逐字保留。

## PDF 物理页 53

### P0053-01

# Table 2-2: Folio flag helpers

### P0053-02

### Test Set Clear Page Flag

### P0053-03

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

### P0053-04

# As before the key is as follows:

### P0053-05

# - (no symbol) – Denotes that the flag is stored in struct folio->flags and the function was generated by a macro.

### P0053-06

- ∗∗– Denotes that the function refers to a struct folio->flags flag but is implemented manually rather than being generated by a macro.

### P0053-07

- † – Denotes that the flag is stored in struct folio->mapping and is imple- mented manually rather than being generated by a macro.

### P0053-08

- ‡ – Denotes that the function is implemented manually but has no flag associated with it but follows the same naming convention.

### P0053-09

# - ←– Denotes a flag that overloads an existing flag rather than having its own bit assigned.

### P0053-10

![Vector illustrations or tables on PDF page 53](../images/page-0053-vector-snapshot.png)

表 2-2 的技术标识符按源文逐字复制；表头和图例翻译。PDF 表题和图例不是章节标题，抽取器误加标题标记。

## PDF 物理页 54

### P0054-01

Notes:

### P0054-02

- As no policies are actually applied for the folio flag helpers, the policy column is replaced with a struct page offset indicating which struct page actually contains the flags field referenced by the helper.

### P0054-03

- No folio flag helpers refer to struct page->page_type.

### P0054-04

- folio_mapping_flags() (the equivalent of PageMappingFlags()) breaks the convention of folio flag tests being prefixed with folio_test_.

### P0054-05

## 2.3 Physical memory model

### P0054-06

While we have discussed struct page (and equivalently struct folio objects), we have not explored where exactly these are kept and how they are maintained. How this is done is termed the physical memory model of a system. It describes how struct page objects are laid out and, as this layout is designed to represent physical memory, it is also a representation of how memory is laid out in the system.

### P0054-07

Converting from physical addresses (very often conveniently represented as Page Frame Numbers (PFNs), physical addresses shifted by page size to become an index into physical memory as if it were one giant array) to struct page or struct folio objects, or vice-versa, is a key task within the kernel and performed whenever we need to access page metadata from an address or vice-versa.

### P0054-08

Doing so is achieved via the page_to_pfn() and pfn_to_page() macros whose ultimate implementations differ depending on memory model.

### P0054-09

There are two different memory models available – a ‘flat’ memory model specified by CONFIG_FLATMEM and a ‘sparse’ memory model specified by CONFIG_SPARSEMEM.

### P0054-10

The flat memory model declares a global variable mem_map which is simply an array of struct page entries. There are redundant entries for memory holes and memory hot-plugging is unavailable. This is not practical in a modern system and therefore we will not examine it any further.

### P0054-11

The sparse memory model maintains sections which represent disparate, ‘sparse’ blocks of contiguous physical memory. The sparse memory model can be further modified by additional configuration options:

### P0054-12

- CONFIG_SPARSEMEM_VMEMMAP – Provides a virtual mapping global vmemmap vari- able which implements a virtual equivalent to the mem_map variable for fast implementations of page_to_pfn() and pfn_to_page(). Virtual mem- ory is discussed in Chapter 3—briefly, it allows for physical memory to be mapped to arbitrary addresses.

### P0054-13

- CONFIG_SPARSEMEM_EXTREME – Permits for dynamic allocation of sections (de- scribed) below, allowing for complete flexibility in memory layout.

### P0054-14

A modern system will use a sparse memory model and define both of these configuration options so we examine only this configuration.


## PDF 物理页 55

### P0055-01

### 2.3.1 Sections

### P0055-02

In a sparse memory model contiguous blocks of physical memory are represented by sections. Each section is represented by a struct mem_section object in a dynamically allocated (since we assume CONFIG_SPARSEMEM_EXTREME is set) array struct mem_section **mem_section.

### P0055-03

The mem_section array is two dimensional, with the first index being termed a section root index and the second an index into the root. Each root consists of a base page containing an array of a SECTIONS_PER_ROOT count of struct mem_section objects. More on this below.

### P0055-04

### Each section spans SECTION_SIZE_BITS bits (therefore 2SECTION_SIZE_BITS

### P0055-05

bytes). By default this is 27 bits or 128 MiB (this is the case for SECTION_SIZE_BITS for x86-64 and SECTION_SIZE_BITS for arm64 with page size below 64 KiB).

### P0055-06

Examining struct mem_section as shown in Listing 2-24 (since we assume a sparse memory model we elide the CONFIG_PAGE_EXTENSION portion of this struct).

### P0055-07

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

### P0055-08

The section_mem_map field contains a pointer to the struct page array and takes advantage of the fact that it will be aligned to at least 6 bits to store some SECTION_* flags to store various attributes of the section.

### P0055-09

The page array can be accessed via __section_mem_map_addr(). However, as we are only considering systems which have CONFIG_SPARSEMEM_VMEMMAP set, we

`P0055-04`、`P0055-05` 是一个因上标公式被拆开的句子；PDF 显示 `2^SECTION_SIZE_BITS`，译文恢复公式。`P0055-09` 续接下一页 `P0056-01`。

## PDF 物理页 56

### P0056-01

generally have no need to access pages this way as we can simply offset into the architecture-specific vmemmap array to access these pages.

### P0056-02

The usage field is an struct mem_section_usage object which contains a bitmap indicating whether a PFN is a valid area of memory or not (i.e. whether we can actually use it) and flags describing page blocks contained within the section.

### P0056-03

N O T E A bitmap is a series of bytes which treat individual bits within the bytes as booleans at offset equal to the bit offset.

### P0056-04

Section flags stored in section_mem_map are as follows:

### P0056-05

- SECTION_MARKED_PRESENT – Indicates that a section of memory is actually physically present in the system. This is tested by present_section(), present_section_nr() and pfn_in_present_section().

### P0056-06

- SECTION_HAS_MEM_MAP – Determines whether the section_mem_map field actually refers to an array of struct page objects or not, i.e. whether the section itself is valid. This is checked by valid_section() and valid_section_nr() and more importantly pfn_valid().

### P0056-07

- SECTION_IS_ONLINE – Determines whether hotpluggable memory is actually online and checked by online_section() and online_section_nr().

### P0056-08

- SECTION_IS_EARLY – Determines whether the section is undergoing early memory initialisation. Checked by early_section().

### P0056-09

- SECTION_TAINT_ZONE_DEVICE – Used in conjunction with SECTION_IS_ONLINE to indicate that a section is part of a ZONE_DEVICE. Checked by online_device_section(). This topic is out of scope for the book.

### P0056-10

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

### P0056-11

The subsection_map field is a bitmap indicating whether a subsection is valid, i.e. whether we are actually able to use it. A PFN can be converted to a subsection via subsection_map_index() and checked for validity via pfn_section_valid().

### P0056-12

Each section is divided into subsections of SUBSECTION_SIZE bytes size (SUBSECTION_SHIFT bits), hard coded to 2 MiB. There are SUBSECTIONS_PER_SECTION subsections in each section, assuming 27 bits section size this results in 64 subsections per section.

### P0056-13

Note that we track only whether a subsection is valid, not a page, so the granularity of tracking whether pages are actually valid or not is 2 MiB. In

`P0056-10` 的引介句被提取器误并入代码围栏；译文将句子译为正文，代码从行 1412 起逐字复制。`P0056-13` 下一页续句。

## PDF 物理页 57

### P0057-01

the early stages of memory initialisation when memory ranges are identified, the entire subsection containing valid pages are marked valid.

### P0057-02

### 2.3.2 PFN validity

### P0057-03

Determining if a Page Frame Number (PFN) is valid therefore reduces to a process of determining a PFN’s section/subsection then checking this subsection_map bitmap. This is performed by pfn_valid() which checks validity of the section via valid_section() and the validity of a PFN’s subsection via pfn_section_valid() as shown in Listing 2-26.

### P0057-04

```text
1602 static inline int pfn_section_valid(struct mem_section *ms, unsigned long pfn)
1603 {
1604          int idx = subsection_map_index(pfn);
1605
1606          return test_bit(idx, ms->usage->subsection_map);
1607 }
Listing 2-26: include/linux/mmzone.h: pfn_section_valid()
```

### P0057-05

We determine the subsection index within the section via subsection_map_index(), which we use to index into the usage->subsection_map field of the section as shown in Listing 2-27.

### P0057-06

```text
1596 static inline int subsection_map_index(unsigned long pfn)
1597 {
1598          return (pfn & ~(PAGE_SECTION_MASK)) / PAGES_PER_SUBSECTION;
1599 }
Listing 2-27: include/linux/mmzone.h: subsection_map_index()
```

### P0057-07

Which simply finds the subsection offset by taking the lower bits of the PFN offsetting into the section and dividing by the number of pages per subsection.

### P0057-08

### 2.3.3 Converting between PFN and section

### P0057-09

Working with section necessitates converting between PFNs and struct mem_section objects. This is achieved via a number of functions. Firstly, pfn_to_section_nr(), which simply determines the section number, i.e. the index of the section (imagining physical memory being a simple array) as shown in Listing 2-28.

### P0057-10

```text
1384 static inline unsigned long pfn_to_section_nr(unsigned long pfn)
1385 {
1386          return pfn >> PFN_SECTION_SHIFT;
1387 }
Listing 2-28: include/linux/mmzone.h: pfn_to_section_nr()
```

### P0057-11

A more useful function is __pfn_to_section() which converts a PFN directly to a struct mem_section object as shown in Listing 2-29.


## PDF 物理页 58

### P0058-01

```text
1589 static inline struct mem_section *__pfn_to_section(unsigned long pfn)
1590 {
1591          return __nr_to_section(pfn_to_section_nr(pfn));
1592 }
Listing 2-29: include/linux/mmzone.h: __pfn_to_section()
```

### P0058-02

This invokes pfn_to_section_nr() to obtain the PFN’s section number, then __nr_to_section() to convert this to a struct mem_section as shown in Listing 2-30.

### P0058-03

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

### P0058-04

This determines which root the section belongs to via SECTION_NR_TO_ROOT() (which simply divides the section number by SECTIONS_PER_ROOT) and looks up the section in the mem_section[][] array by placing this in the first index and determining the second array index via SECTION_ROOT_MASK which masks the lower bits.

### P0058-05

### 2.3.4 Page block flags

### P0058-06

The pageblock_flags[] array in struct mem_section_usage, also termed the section’s use map, contains flags which set attributes for page blocks contained within the section.

### P0058-07

### It is of SECTION_BLOCKFLAGS_BITS bits (and thus usemap_size(). bytes) in size as shown in Listing 2-31

### P0058-08

```text
1377 #define SECTION_BLOCKFLAGS_BITS \
1378          ((1UL << (PFN_SECTION_SHIFT - pageblock_order)) * NR_PAGEBLOCK_BITS)
Listing 2-31: include/linux/mmzone.h: SECTION_BLOCKFLAGS_BITS
```

### P0058-09

This essentially multiplies the number of page blocks each section can contain by NR_PAGEBLOCK_BITS. This latter value is the last entry in enum_pageblock_bits denoting its size as shown in Listing 2-32.

### P0058-10

```text
18  enum pageblock_bits {
```

`P0058-07` 在 PDF 是普通段落，抽取器误标标题；原文的 `enum_pageblock_bits` 与清单中的 `enum pageblock_bits` 不同，译文忠实保留前者，待复核。清单 2-32 下一页续接。

## PDF 物理页 59

### P0059-01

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

### P0059-02

This ‘reserves’ sufficient space for each of the migrate types declared in enum migratetype as well as adding space for an additional compaction flag.

### P0059-03

To obtain this ‘use map’ the section_to_usemap() function can be used to simply obtains the section’s ->usage->pageblock_flags field. This is, in turn, used by get_pageblock_bitmap().

### P0059-04

### This value is described as a bitmap but returns NR_PAGEBLOCK_BITS at a time rather than single bits.

### P0059-05

Accessing these values is performed by get_pfnblock_flags_mask() which in turn invokes __get_pfnblock_flags_mask() as shown in Listing 2-33.

### P0059-06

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


## PDF 物理页 60

### P0060-01

This simply looks up the index within the bitmap determined by pfn_to_bitidx() and applies the supplied mask. Examining pfn_to_bitidx() as shown in Listing 2-34.

### P0060-02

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

### P0060-03

This takes the lower bits of the PFN by masking with the lower bits of PAGES_PER_SECTION, shifts by pageblock order (note this order is expressed in base pages so we neatly handle PFN being expressed in page units) and multiplies by NR_PAGEBLOCK_BITS which is the size of data we are retrieving.

### P0060-04

N O T E As this is a power-of-2 the classic bitwise trick of simply subtracting one for all bits below it to be set to use as a mask is applied. E.g. 0b1000 - 1 is 0b0111.

### P0060-05

These values are set by set_pfnblock_flags_mask() which performs a similar operation only taking care to handle data races.

### P0060-06

An important use of the ‘use map’ is to obtain a page block’s migrate type via get_pageblock_migratetype() which simply invokes get_pfnblock_flags_mask() with MIGRATETYPE_MASK.

### P0060-07

```text
The compaction skip flag is also retrieved from get_pfnblock_flags_mask()
in get_pageblock_skip().
```

### P0060-08

### 2.3.5 Looking up struct page/struct folio objects

### P0060-09

As CONFIG_SPARSEMEM_VMEMMAP is set, struct page objects (and thus struct folio objects) are looked up via the vmemmap global (x86-64’s vmemmap is simply an offset into the kernel’s established virtual memory map, as is arm64’s vmemmap).

### P0060-10

Converting from PFN to page is achieved via pfn_to_page() which is a macro that invokes __pfn_to_page() as shown in Listing 2-35.

### P0060-11

```text
25  #define __pfn_to_page(pfn)      (vmemmap + (pfn))
Listing 2-35: include/asm-generic/memory_model.h: __pfn_to_page()
```

### P0060-12

Equally converting the other way, as shown in Listing 2-36.

### P0060-13

```text
26  #define __page_to_pfn(page)     (unsigned long)((page) - vmemmap)
Listing 2-36: include/asm-generic/memory_model.h: __page_to_pfn()
```

`P0060-07` 是被提取器误置于代码围栏的说明句，按 PDF 作为正文翻译。其余三个围栏为实际代码，逐字复制。

## PDF 物理页 61

### P0061-01

These are incredibly simple as the virtual memory map has already been set up and designed to simply be offset into, and of course this is a very efficient means of looking up pages.

### P0061-02

We will speak more about virtual memory in the next chapter but broadly it is a means by which disparate pages of physical memory can be mapped to arbitrary ‘virtual’ addresses.

### P0061-03

## 2.4 Nodes and Zones

### P0061-04

The physical layout of a computer may result in different regions of memory having different access times depending from which core they are accessed. For example consider a dual-socket machine – these typically have banks of RAM attached to each CPU socket. Accesses to memory attached to a given socket will be fast, however accesses to memory belonging to another socket will have to pass over some kind of interconnect, and will therefore be slow relative to ‘local’ memory.

### P0061-05

In order to take this into account, the kernel subdivides cores and memory into NUMA nodes. Memory attached to a NUMA node has uniform memory access time for cores which also reside within that node.

### P0061-06

The architecture of a real system can be complicated and interconnects between different nodes can have varying ‘distances’ between them. The architecture of these can be examined on a system by invoking numactl --hardware.

### P0061-07

Each node represents a physically contiguous range of memory, though within that range there may be ‘holes’ (either memory that is not present at all or ranges that are reserved for devices or system).

### P0061-08

A zone describes a physically contiguous range of memory which is categorised by that range having a distinct attribute – for example ZONE_DMA32 describes the zone over which 32-bit devices can perform Direct Memory Access (DMA) operations.

### P0061-09

A given physical memory address belongs to one and only one zone and one and only one node. However, zones can and typically do overlap nodes. Each node is represented by the pg_data_t type. Each of these contain an array of struct zone objects which represent the portion of the zone that is present in that node.

### P0061-10

Each zone has watermarks specified which determine reclaim (the effort to free up, i.e. ‘reclaim’ memory) behaviour, as shown in Figure 2-12.

### P0061-11

![Vector illustrations or tables on PDF page 61](../images/page-0061-vector-snapshot.png)


## PDF 物理页 62

### P0062-01

Free pages

### P0062-02

Allocate pages

### P0062-03

High

### P0062-04

Start indirect reclaim on all nodes

### P0062-05

If any zone in a node that could be allocated from at the requested order has free pages equal to or exceeding the high water mark, indirect reclaim sleeps for that node.

### P0062-06

Low

### P0062-07

Minimum

### P0062-08

Direct reclaim, block until page allocated, or OOM.

### P0062-09

Time

### P0062-10

Figure 2-12: Zone Watermarks

### P0062-11

As seen above, when free pages in a zone pass these watermarks, then the following happens:

### P0062-12

- WMARK_MIN – When free base pages in the zone are at or below the sum of WMARK_MIN and the lowmem reserve (see below) then the allocation blocks while direct reclaim (see section 11.3 for more details) is performed – the kernel will try to free up memory sufficient to satisfy the allocation. If it cannot, an Out Of Memory (OOM) condition may arise (see the OOM chapter on this for more details).

### P0062-13

- WMARK_LOW – When free base pages in the zone are at or below WMARK_LOW the kswapd kernel process is woken up to perform indirect reclaim (see section 11.4 for more details) to attempt to free up pages in the back- ground for all nodes in the allocation nodemask via wake_all_kswapds().

### P0062-14

- WMARK_HIGH – When free base pages in any zone that could be allocated from by the failing allocation in the node at the requested order, which had dipped below WMARK_LOW is at or above WMARK_HIGH, the kswapd process for that nodeis put to sleep.

### P0062-15

- WMARK_PROMO – A watermark used in NUMA balancing memory tiering mode. This has a very specific purpose, see the sysctl/kernel documen- tation for more details.

### P0062-16

Examining a simplified version of pg_data_t stripping out all but the core fields as shown in Listing 2-37.

### P0062-17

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

### P0062-18

![Vector illustrations or tables on PDF page 62](../images/page-0062-vector-snapshot.png)

图 2-12 的全部文本标签译出并保留原页快照；`WMARK_MIN/LOW/HIGH/PROMO` 的不同阈值与限制逐项核对。清单 2-37 下一页续接。

## PDF 物理页 63

### P0063-01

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

### P0063-02

Each node’s pg_data_t object contains all of the struct zone objects associated with that node within it. It is often referred to as a pgdat.

### P0063-03

### Examining each of these fields:

### P0063-04

- node_zones – An array of struct zone objects each of which describing the portion of that zone that overlap this node. MAX_NR_ZONES is generated at build time based on kernel configuration and indicates the maximum number of zones the system supports.

### P0063-05

- node_zonelists – An array of struct zonelist objects describing zones al- locations should try to allocate from, in order. Examining it as shown in Listing 2-38.

### P0063-06

```text
878  struct zonelist {
879          struct zoneref _zonerefs[MAX_ZONES_PER_ZONELIST + 1];
880  };
Listing 2-38: include/linux/mmzone.h: struct zonelist
```

### P0063-07

There are MAX_ZONELISTS of these struct zonelist, which on a NUMA system are ZONELIST_FALLBACK (index 0) and ZONELIST_NOFALLBACK (index 1). The default zonelist used is ZONELIST_FALLBACK which permits fallback to nodes other than the one requested one, The ZONELIST_NOFALLBACK option

`P0063-07` 与 `P0064-01` 是跨页句，关于 `ZONELIST_NOFALLBACK` 的条件在下一页续接。

## PDF 物理页 64

### P0064-01

is to support the __GFP_THISNODE allocation flag, and the zonelist is chosen by gfp_zonelist(). Examining struct zoneref as shown in Listing 2-39.

### P0064-02

```text
859  struct zoneref {
860          struct zone *zone;      /* Pointer to actual zone */
861          int zone_idx;           /* zone_idx(zoneref->zone) */
862  };
Listing 2-39: include/linux/mmzone.h: struct zoneref
```

### P0064-03

This references struct zone with a zone index stored for convenience. Accessors are provided to access these fields – zonelist_zone() to access the struct zone object, zonelist_zone_idx() to access the index and for convenience zonelist_node_idx() provides the index of the node associated with this zone via zone_to_nid(). There are zone entries here even for zones that are not populated (a zone is populated if it contains at least one present page, i.e. a page that is within the node/zone memory range and actually allocatable). All zones on online nodes can be iterated through via for_each_zone(), all populated zones on online nodes can be iterated through via for_each_populated_zone().

### P0064-04

- nr_zones – Count of the number of populated zones in this node (zones which have at least one present page). A zone is determined to be popu- lated via populated_zone().

### P0064-05

- node_start_pfn – The Page Frame Number (PFN) of the first page spanned by this node. Note that this might not be a present page. The last PFN is not stored but rather deduced via node_end_pfn() which in turn invokes pgdat_end_pfn() which obtains an exclusive bound by simply adding node_spanned_pages to node_start_pfn.

### P0064-06

- node_present_pages – Determines the number of present pages, i.e. pages that are allocatable within the node (not part of a memory hole, on- line and available). A memory hole is a range of physical memory that is unavailable for ordinary use due to either not physically existing, or being mapped to devices or reserved for systems use. Accessed via node_present_pages().

### P0064-07

- node_spanned_pages – The range of physical memory spanned by this node, including PFNs that are not allocatable. This is accessed via node_spanned_pages().

### P0064-08

- node_id – Also known as the node’s nid, an index identifying the node.

### P0064-09

- totalreserve_pages – Counts the number of pages reserved per-node in order to service high priority allocations and prevent a total ex- haustion of RAM. This is determined by the vm.lowmem_reserve_ratio and vm.min_free_kbytes sysctl tunables and determined by calculate_totalreserve_pages().


## PDF 物理页 65

### P0065-01

- flags – Specifies flags that indicate various characteristics of the node used to modify reclaim behaviour. The bits used for the flags are de- clared in enum pgdat_flags:

### P0065-02

– PGDAT_DIRTY – Indicates that there are an excess of dirty pages on the node which are at the end of the LRU and thus not otherwise queued for reclaim soon. This is set in shrink_node(). – PGDAT_WRITEBACK – Indicates that there are an excess of pages in writeback (i.e. writing back their contest to disk) for the purposes of reclaim. This is also set in shrink_node(). – PGDAT_RECLAIM_LOCKED – Indicates that reclaim is taking place on the node and used to prevent concurrent reclaim attempts. Set and cleared in node_reclaim().

### P0065-03

Accessing nodes is performed via the NODE_DATA() helper function by node index (or nid). The ID of a node can be determined via page_to_nid() (it is encoded into the struct page flags field).

### P0065-04

Zones are described by enum zone_type. Available zones are determined by kernel configuration but for a modern 64-bit system typically consist of:

### P0065-05

- ZONE_DMA – On the x86-64 architecture this spans the range a museum- worthy legacy device is able to perform Direct Memory Access (DMA) upon (DMA is a means by which hardware can transfer data to/from memory independently of the CPU). For a typical x86-system this spans the first 24 bits of memory, i.e. 16 MiB. However, for other architec- tures, notably arm64, this may span all of the memory aside from those put into optional zones. This is the case when devices can access mem- ory anywhere and there is no need to separate.

### P0065-06

- ZONE_DMA32 – This spans the range a 32-bit DMA device is able to perform DMA upon, except in the case of all physical memory (aside from those put in optional zones) residing in ZONE_DMA.

### P0065-07

- ZONE_NORMAL – This comprises the remainder of memory not located in other zones.

### P0065-08

- ZONE_MOVABLE – This is a special zone that has to be enabled via the kernelcore and/or movablecore command line parameters. The kernelcore designated memory, will exist in zones other than ZONE_MOVABLE, the re- mainder will, if it would have otherwise been placed in ZONE_NORMAL, be contained within ZONE_MOVABLE. The purpose of doing this is to maintain allocations that can be moved around by the kernel in a physically con- tiguous region rather than mixing movable and unmovable memory together. This helps reduce fragmentation and improves the availability of higher order pages.

### P0065-09

Examining a simplified version of struct zone stripping out all but the core fields as shown in Listing 2-40.

### P0065-10

```text
515  struct zone {
516          /* Read-mostly fields */
517
```

`P0065-02` 的三项嵌套标志被提取器合为一个单元，译文拆成三个子项。原文 `writing back their contest` 疑似 `contents` 笔误，译文按上下文译“内容”，待复核。

## PDF 物理页 66

### P0066-01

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


## PDF 物理页 67

### P0067-01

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

### P0067-02

Looking at each field:

### P0067-03

```text
• _watermark – An array of NR_WMARK watermark values expressed in base
pages for each of the watermarks – WMARK_MIN, WMARK_LOW, WMARK_HIGH
and WMARK_PROMO. These should not be accessed directly but rather via
wmark_pages(), min_wmark_pages(), low_wmark_pages() or high_wmark_pages().
```

### P0067-04

- watermark_boost – A value which is added to watermarks in order to re- claim early. set in boost_watermark() with the magnitude being scaled by the vm.watermark_boost_factor tuneable. This is set when a pageblock mixes migrate types of different types and is a heuristic designed to reduce fragmentation, and therefore boost_watermark() is only set from steal_suitable_fallback().

### P0067-05

- nr_reserved_highatomic – The number of pages reserved for exclusive high-order atomic allocations.

### P0067-06

- lowmem_reserve – Specifies the number of pages which should be held in reserve when pages are allocated from zones other than the one speci- fied by the allocation. This is to prevent exhaustion of pages by alloca- tions which do not have to allocate pages from each zone. Discussed in more detail below. Set in setup_per_zone_lowmem_reserve() and controlled by the vm.lowmem_reserve_ratio tuneable.

### P0067-07

- node – Indicates the node ID (or nid) of the zone to which this struct zone belongs. Accessed by zone_to_nid() and set by by zone_set_nid().

### P0067-08

- zone_pgdat – A pointer to the pg_data_t object representing the node this zone belongs to.

### P0067-09

- per_cpu_pageset – Pointer to a per-CPU array of struct per_cpu_pages which describes Per-CPU-Pages (or page sets) which act as a per-CPU cache of free pages to avoid locks on page allocation/freeing. See sec- tion 2.7.3 for more details. Per-CPU arrays (with sparse tag __percpu) have an entry for each core and when accessed are offset according to the current core. Care is taken to avoid false sharing between cache lines.

### P0067-10

- per_cpu_zonestats – Per-CPU zone statistics contained in struct per_cpu_zonestat objects.

### P0067-11

- pageset_high – The value to set each struct per_cpu_pages->high specifying the maximum number of base pages each page set should contain. Set by pageset_update() (which is set by __zone_set_pageset_high_and_batch()).

`P0067-03` 的 `_watermark` 列表项被误置于代码围栏，按 PDF 翻译；清单 2-40 续页逐字复制。

## PDF 物理页 68

### P0068-01

- pageset_batch – The value to set each struct per_cpu_pages->batch speci- fying the batch size of pages to retrieve when refilling PCP lists . Set by pageset_update() (which is set by __zone_set_pageset_high_and_batch()).

### P0068-02

- zone_start_pfn – The Page Frame Number (PFN) of the first physical base page spanned by this zone.

### P0068-03

- spanned_pages – The number of base pages over which this zone object spans, e.g. zone_end_pfn - zone_start_pfn, this includes all ‘holes’ and re- served pages.

### P0068-04

- present_pages – The number of physically available base pages – equal to the number of spanned pages minus any unavailable pages (i.e. ‘holes’).

### P0068-05

- managed_pages – The number of page available to the buddy allocator (this is effectively present base pages minus reserved pages).

### P0068-06

- name – A pointer to a string describing the zone (e.g. “ZONE_NORMAL”), taken from the zone_names[] static array.

### P0068-07

- free_area – Array of struct free_area free lists indexed by order (each struct free_area contains per-migrate type lists of struct page ).

### P0068-08

- flags – Flags which impact zone behaviour as defined by enum zone_flags.

### P0068-09

- lock – Spin lock for the zone, used for access to free lists.

### P0068-10

- contiguous – A boolean value indicating that there are no holes in this zone, which is used as an optimisation in pageblock_pfn_to_page().

### P0068-11

- vm_stat – Statistics for this zone.

### P0068-12

- vm_numa_event – NUMA-specific statistics for this zone.

### P0068-13

Whether a PFN is spanned by a zone can be determined via zone_spans_pfn() which simply checks whether a PFN is less than or equal to struct zone->zone_start_pfn and less than zone_end_pfn().

### P0068-14

### 2.4.1 Low memory reserve

### P0068-15

The low memory reserve mechanism is designed to prevent exhaustion of pages in zones with fewer resources by allocations which could be serviced by zones with more. This only comes into play if an allocation is attempted in a particular zone but is unable to be fulfilled by that zone. If so, the allocator attempts to allocate from the zone below it.

### P0068-16

As discussed previously, a modern 64-bit system will consist of the following zones (though ZONE_MOVABLE and ZONE_DEVICE are optional):

### P0068-17

```text
1. ZONE_DMA
2. ZONE_DMA32
3. ZONE_NORMAL
4. ZONE_MOVABLE
5. ZONE_DEVICE
```

`P0068-13` 的原 PDF 明写 `PFN <= zone_start_pfn` 且 `< zone_end_pfn()`；与通常区间关系疑似相反，译文按原句保留，待复核。`P0068-17` 是被误置于代码围栏的编号列表，按 PDF 列表译出。

## PDF 物理页 69

### P0069-01

This is also the order in which the zones are declared in enum zone_type. This means that ZONE_DMA32 sits below ZONE_NORMAL and ZONE_DEVICE sits above ZONE_MOVABLE and so on.

### P0069-02

Therefore, an allocation designated to be taken from ZONE_MOVABLE could, if no memory were available there, be taken from ZONE_NORMAL, ZONE_DMA32 or ZONE_DMA.

### P0069-03

In order to decide how to apply the low memory reserve to these allocations, the tunable vm.lowmem_reserve_ratio is used. This specifies a range of integers which align with available zones. For example on my system I observe:

### P0069-04

```text
[~]$ sysctl vm.lowmem_reserve_ratio
vm.lowmem_reserve_ratio = 256   128     32      0       0
```

### P0069-05

Each integer relates to each zone in ascending order, so ratios are assigned as shown in Table 2-3.

### P0069-06

Table 2-3: Low memory zone ratios

### P0069-07

```text
ZONE_DMA ZONE_DMA32 ZONE_NORMAL ZONE_MOVABLE ZONE_DEVICE
1/256   1/128    1/32      0          0
```

### P0069-08

Note that non-zero ratios are inverted to determine the additional reserve multiplier for each zone. Zero indicates no adjustment.

### P0069-09

This is a rather confusing subject so it’s important to be clear – the ratio we use is specified by which zone we actually end up allocating in, and is applied to the sum of the managed pages of the ones we could have allocated in but did not. For example if we requested ZONE_NORMAL but ended up allocating in ZONE_DMA we will establish a reserve of 1/256 of the sum of managed pages in ZONE_NORMAL and ZONE_DMA32.

### P0069-10

The heuristic is implemented this way in order for the penalty to be proportional to the available pages that could have been allocated from but were not.

### P0069-11

We visualise this in table 2-4.

### P0069-12

Table 2-4: Low memory zone penalties

### P0069-13

```text
Actual                         Requested zone
zone        ZONE_DMA ZONE_DMA32 ZONE_NORMAL ZONE_MOVABLE ZONE_DEVICE
```

### P0069-14

- ZONE_DMA
- 1/256 1/256 1/256 1/256

### P0069-15

- ZONE_DMA32
- 1/128 1/128 1/128

### P0069-16

```text
ZONE_NORMAL                  •         1/32       1/32
ZONE_MOVABLE                            •          0
ZONE_DEVICE                                           •
```

### P0069-17

The low memory reserve values can be observed in /proc/zoneinfo listed under ‘protection’, providing low memory base page reserve counts for each requested zone sequentially, for example on my machine:

### P0069-18

![Vector illustrations or tables on PDF page 69](../images/page-0069-vector-snapshot.png)


## PDF 物理页 70

### P0070-01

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

### P0070-02

### We examine summed managed pages in Table 2-5.

### P0070-03

Table 2-5: Bypassed zone pages

### P0070-04

```text
Actual                         Requested zone
zone        ZONE_DMA ZONE_DMA32 ZONE_NORMAL  ZONE_MOVABLE ZONE_DEVICE
```

### P0070-05

- ZONE_DMA
- 765,917 2,601,949 7,701,612 7,701,612

### P0070-06

- ZONE_DMA32
- 1,836,032 6,935,695 6,935,695

### P0070-07

- ZONE_NORMAL
- 5,099,663 5,099,663

### P0070-08

```text
ZONE_MOVABLE                            •          0
ZONE_DEVICE                                            •
```

### P0070-09

### If we apply the ratios we can observe the reserve page requirements in Table 2-6.

### P0070-10

Table 2-6: Reserve page requirements

### P0070-11

```text
Actual                         Requested zone
zone        ZONE_DMA ZONE_DMA32 ZONE_NORMAL ZONE_MOVABLE ZONE_DEVICE
```

### P0070-12

- ZONE_DMA
- 2,991 10,163 30,084 30,084

### P0070-13

- ZONE_DMA32
- 14,344 54,185 54,185

### P0070-14

- ZONE_NORMAL
- 159,364 159,364

### P0070-15

```text
ZONE_MOVABLE                            •          0
ZONE_DEVICE                                           •
```

### P0070-16

### And you can see that these values align with those reported by /proc/zoneinfo correctly.

### P0070-17

These reserve values are added to the minimum watermark value as determined by __zone_watermark_ok() as shown in Listing 2-59.

### P0070-18

```text
3995           /*
3996           * Check watermarks for an order-0 allocation request. If these
3997           * are not met, then a high-order request also cannot go ahead
```

### P0070-19

![Vector illustrations or tables on PDF page 70](../images/page-0070-vector-snapshot.png)


## PDF 物理页 71

### P0071-01

```text
3998           * even if a suitable page happened to be free.
3999            */
4000          if (free_pages <= min + z->lowmem_reserve[highest_zoneidx])
4001                  return false;
Listing 2-41: mm/page_alloc.c: Excerpt from __zone_watermark_ok()
```

### P0071-02

This is invoked by zone_watermark_fast() – if free pages exceed this value the allocation is not permitted as shown in Listing 2-58.

### P0071-03

```text
4060                  if (usable_free > mark + z->lowmem_reserve[highest_zoneidx])
4061                          return true;
Listing 2-42: mm/page_alloc.c: Excerpt from zone_watermark_fast()
```

### P0071-04

In both cases the lowmem_reserve[] value is referenced using the highest_zoneidx value, indicating the zone that the allocation was requested at.

### P0071-05

These page counts are established by setup_per_zone_lowmem_reserve() where you can see this algorithm in action. Note that this is triggered by the early memory setup function init_per_zone_wmark_min() and on changes in the tunable via lowmem_reserve_ratio_sysctl_handler().

### P0071-06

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


## PDF 物理页 72

### P0072-01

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

### P0072-02

Here we can see that we iterate through each zone of each online node, cumulatively summing managed pages for each zone above our own and applying the specified ratio to these as described above.

### P0072-03

This also triggers a call to calculate_totalreserve_pages() which calculates total reserved pages combining the lowmem reserve and high watermark of each node and zone.

### P0072-04

### 2.4.2 Total reserved pages

### P0072-05

We keep track of the total number of reserved pages within each node in struct pglist_data->totalreserve_pages and the sum of these across all nodes and zones in the global value totalreserve_pages.

### P0072-06

What does it mean for pages to be reserved in this context? Simply that we consider them to be unavailable for userland allocation.

### P0072-07

These values are calculated in calculate_totalreserve_pages() which is invoked in setup_per_zone_lowmem_reserve() when the vm.lowmem_reserve_ratio tunable is changed and __setup_per_zone_wmarks() which is invoked when the vm.min_free_kbytes tunable is changed or memory is hot-added or hotremoved.

### P0072-08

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

页 69–70 的表 2-4、2-5、2-6 在提取文本中拆行错列；译文表格按 PDF 原页快照逐格恢复。页 71–72 的清单引介句被误并入代码围栏，已独立翻译；代码按提取内容保留。页 70 原文称清单 2-59，紧接着的实际清单标为 2-41；页 71 原文称清单 2-58，紧接着实际标为 2-42，译文保留原文指称并记待复核。页 71 原文称空闲页数超过限值则分配不被允许，而所示代码满足大于条件时返回 true，疑似矛盾，译文照录。

## PDF 物理页 73

### P0073-01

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

### P0073-02

We obtain the most conservative value possible – a combination of the maximum low memory reserve described above in section 2.4.1 with the high water mark of each zone.

### P0073-03

Recall that at the low water mark indirect reclaim is initiated (a background process which tries to ‘reclaim’, i.e. evict pages from memory, which prioritises freeing memory used to cache file data), and at the minimum water mark this is done rather more forcefully, as a blocking call.

### P0073-04

The high water mark denotes the point at which indirect reclaim is halted. When free memory passes through this level, nothing happens, it is only meaningful when performing reclaim (see the reclaim chapter for a detailed examination of how this functions).

### P0073-05

However, it is a useful heuristic for a zone being in good health – if its free pages sit above the high water mark, then no reclaim is necessary under any circumstances.

### P0073-06

This algorithm sums the high water mark with the maximum possible low memory zone protection – this is to account for the worst case scenario allocation in each zone, i.e. an allocation from the zone which bypasses the most pages in order to allocate from a lower one.


## PDF 物理页 74

### P0074-01

## 2.5 Migrate types

### P0074-02

Within the kernel physical memory is subdivided into node, zone, order and migrate type. Nodes divide memory by memory locality (i.e. whether accessing some memory involves obtaining it from a long ‘distance’), zones divide memory by memory range, which can be of critical importance to hardware (if a device cannot DMA to/from memory allocated for that purpose it’s useless) or meaningful for the purposes of grouping like allocations together (as is the case for ZONE_MOVABLE and ZONE_DEVICE). Order determines the amount of physically contiguous memory allocated. But what about migrate type?

### P0074-03

Migrate types, as the name implies, categorises pages based on their mobility. Some memory is able to be moved, some is able to be reclaimed and some is entirely unmovable. What does ‘moving’ memory in this context mean? When memory is virtually mapped (more on this in the next chapter), users of the memory are oblivious to the actual physical pages being referenced. As a result, these mappings can be moved around by the kernel (termed migration, covered in detail in the chapter on this subject).

### P0074-04

These three cases form the fundamental migrate types, though there are additional types for specific use case. These are defined by enum migratetype:

### P0074-05

- MIGRATE_UNMOVABLE – These pages cannot be migrated at all. This is typ- ically the case for kernel allocations which are accessed essentially di- rectly indexed by their physical address and thus no abstraction exists to permit page movement.

### P0074-06

- MIGRATE_MOVABLE – These pages can be migrated without restriction. Typi- cally the case for userland allocations.

### P0074-07

- MIGRATE_RECLAIMABLE – Rather confusingly this refers specifically to slab- allocated memory that is otherwise unmovable but might be shrunk un- der memory pressure by invoking ‘page shrinkers’ to remove unused pages. This is typically specified by the SLAB_ACCOUNT flag when invoking kmem_cache_create().

### P0074-08

- MIGRATE_HIGHATOMIC – A special migrate type used to reserve memory for atomic allocations (ones that are performed in an uninterruptible state) of higher order.

### P0074-09

- MIGRATE_CMA – These pages are used for allocating memory using the Con- tiguous Memory Allocator (CMA). This mechanism reserves memory early in boot which is then added back to the buddy allocator under MIGRATE_CMA. These pages can be used for MIGRATE_MOVABLE allocations or CMA-specific ones but nothing else. This way, pages can be moved as necessary to provide physically contiguous blocks of memory on de- mand. The details of how CMA is implemented are out of scope for this book.

### P0074-10

- MIGRATE_ISOLATE – Pages marked with this migrate type are not permit- ted to be allocated at all. This is used by the CMA mechanism early on to transfer memory from other migrate types to MIGRATE_CMA, as well as memory hot-plugging. The details of this are out of scope for this book.


## PDF 物理页 75

### P0075-01

The purpose of categorising memory in this way is in furtherance of the never ending and inevitably heuristic quest to reduce memory fragmentation. In the context of a buddy allocator (as described in the last chapter), we coalesce smaller pages into larger ones when they are freed. If we find that allocated memory sits between blocks that could otherwise be coalesced with their buddies and those pages are movable, we can migrate them.

### P0075-02

However, if we mix movable and unmovable pages together, we can end up in painful situations where this fragmentation prevents us from being able to do so. Equally, for slab allocations which are otherwise unmovable, we can shrink memory freeing up contiguous space which can then be coalesced. Again if unmovable pages sit between shrinkable memory our ability to do so is impeded.

### P0075-03

It is therefore sensible to group these different migrate types together. The kernel does this by assigning migrate types to page blocks. These are contiguous blocks of physical memory of order pageblock_order which is typically order-9 (i.e. 2 MiB of memory). These blocks are naturally aligned, so are able to be coalesced to page block order.

### P0075-04

How is this actually implemented in the kernel? All free lists are subdivided by migrate type (more on free lists later) and allocations will specify which migrate type is required (more on this later also), and so pages can be allocated for the desired migrate type.

### P0075-05

The migrate type of a page is determined via get_pageblock_migratetype() which looks up the migrate type assigned to a page block (see section 2.3.4 for details of how and where this is stored). This is used when freeing pages to know which free lists to place them in. This is not the case for Per-CPU- Page (PCP) lists which stores migrate type separately for fast access, but PCP pages derive their migrate type from the page block in the first instance. See section 2.7.3 for more details on this.

### P0075-06

During early boot all available page blocks are marked MIGRATE_MOVABLE by memmap_init_zone_range() which invokes memmap_init_range() and finally set_pageblock_migratetype() which actually sets this.

### P0075-07

When allocations are attempted but no pages exist of the required migrate type, migrate type stealing occurs. This is where free pages are taken from another migrate type and placed in the free list of the required migrate type to be able to fulfil the request. This is implemented in __rmqueue_fallback(). This is covered in section 2.8.6 in considerable detail.

### P0075-08

__rmqueue_fallback() will try to fallback to another migrate type as specified by a list of fallbacks in priority order of mergeable migrate types as determined by find_suitable_fallback() (only unmovable, movable and reclaimable migrate types are mergeable – as specified by migratetype_is_mergeable()).

### P0075-09

Crucially, except in one very specific case, this effort will try to steal the largest order page possible. This helps reduce fragmentation by reducing the degree to which these efforts will cause page blocks to end up mixing up migrate types.

### P0075-10

The fact we are able to ‘steal’ pages from other migrate types means it is possible for a page block to contain a mix of migrate types. This is un-


## PDF 物理页 76

### P0076-01

desirable but sometimes necessary under memory pressure. As a result, get_pageblock_migratetype() is merely heuristic and a page block’s migrate type is set to the migrate type most represented within the page block. Note that if migrate type fragmentation occurs, watermarks are subject to a boost, reserving more pages in order to offset the increased fragmentation.

### P0076-02

Importantly, the fact that this stealing mechanism attempts to steal the largest possible order page from another migrate type means it is often the case that page block order pages or above can be stolen, which are then simply reassigned to the required migrate type. This means that during early allocations of the buddy allocator page blocks can be transferred from the default of MIGRATE_MOVABLE to other migrate types as required without incurring fragmentation (once one higher order page is transferred it can be split into smaller pages as needed).

### P0076-03

Also it’s important to note that can_steal_fallback() will simply permit page blocks to be transferred from one type to another if the target migrate type is MIGRATE_RECLAIMABLE or MIGRATE_UNMOVABLE. As both of these cannot be migrated (MIGRATE_RECLAIMABLE pages can only be shrunk relative to one another), so stealing actually migratable pages that could otherwise later be coalesced together is considered more of a sin than simply taking a whole block at a time.

### P0076-04

There couldn’t be a greater example of how migrate types are a heuristic mechanism for the reduction of fragmentation which is itself by its nature a heuristic task.

### P0076-05

## 2.6 GFP flags

### P0076-06

When allocating memory GFP (‘Get Free Pages’) flags are used to specify how memory is to be allocated. All kernel allocations must specify these flags which are defined in the include/linux/gfp.h header.

### P0076-07

The flags are comprised of a series of modifiers which are prefixed with __GFP e.g. __GFP_DMA, and useful combinations which are prefixed GFP_, e.g. GFP_KERNEL. The flags can be bitwise-or combined as needed. The kernel divides modifiers into different categories, which we will examine in turn.

### P0076-08

### 2.6.1 Physical address zone modifiers

### P0076-09

These specify which zone the allocation should originate from:

### P0076-10

- __GFP_DMA – Indicates that the allocation should originate from ZONE_DMA.

### P0076-11

- __GFP_HIGHMEM – Indicates that the allocation should originate from ZONE_HIGHMEM. Not relevant for 64-bit systems.

### P0076-12

- __GFP_DMA32 – Indicates that the allocation should originate from ZONE_DMA32.

### P0076-13

The GFP_ZONEMASK values provides a mask for all of these values in additional to __GFP_MOVABLE which indicates that a page can be placed in ZONE_MOVABLE, if configured and available.

页 75–76 的 un- / desirable 是跨页断词，译文按原句续接。迁移类型列表中 PDF 排版产生的词内断字已按正常词义翻译。

## PDF 物理页 77

### P0077-01

N O T E ZONE_MOVABLE is a zone that exists if the kernelcore and/or movablecore command line parameters are specified which provides a physically contiguous range of memory where movable pages can be placed.

### P0077-02

### 2.6.2 Page mobility and placement hints

### P0077-03

These flags indicate how mobile pages can be (e.g. to what degree the kernel can move them around):

### P0077-04

- __GFP_MOVABLE – Indicates that the page should have a migrate type of MIGRATE_MOVABLE (determined by gfp_migratetype()) and whose pages can be moved by the kernel as needed (the process of moving underlying pages of memory is termed migration). Additionally, it indicates that if ZONE_MOVABLE spans sufficient pages memory can be allocated from this zone. This flag straddles both the mobility and zone modifier cat- egories.

### P0077-05

- __GFP_RECLAIMABLE – Indicates that the page should have a migrate type of MIGRATE_RECLAIMABLE (again, determined by gfp_migratetype()). For slab allocations it refers to memory which has the SLAB_RECLAIM_ACCOUNT flag set which can have unused pages freed via ‘shrinkers’ on reclaim (not to be confused with __GFP_RECLAIM). More on that in the slab chapter.

### P0077-06

- __GFP_WRITE – A hint indicating that file-backed memory will be written to. This is a placement hint as it sets the spread_dirty_pages flag in the allocation context (more on allocation context later) in prepare_alloc_pages(). This will be used to distribute potentially dirty pages amongst nodes in order that no node has its dirty page limit exceeded (dirty pages are pages that have changes which need to be flushed back to disk). This is only respected on the allocator’s fast path, if no node is available with a sufficiently low dirty page count, then this flag will be ignored.

### P0077-07

- __GFP_HARDWALL – A hint indicating that the process’s cgroup cpuset.mems setting should be honoured, i.e. that allocations should occur on the specified nodes only (cpusets are a feature of cgroups which allows users to limit processes to specific CPUs and memory nodes). See the cgroup v2 admin guide on cpuset settings. This is set in prepare_alloc_pages(). Note that cgroups are out of scope for the book.

### P0077-08

- __GFP_THISNODE – Strictly requires that pages must be allocated from the requested node. This is used in gfp_zonelist() to restrict available zones to those only on the specified node.

### P0077-09

- __GFP_ACCOUNT – Indicates that, if the cgroups kmemcg controller is en- abled, this page should be ‘charged’ to it, and if not permitted by the controller to allocate then no allocation will occur. Referenced directly in __alloc_pages().


## PDF 物理页 78

### P0078-01

### 2.6.3 Watermark modifiers

### P0078-02

These flags determine how watermark limits are enforced on allocation and relatedly how zone emergency reserves can be made us of:

### P0078-03

- __GFP_ATOMIC – This indicates that the caller can’t sleep (and as a result direct reclaim) due to being in an atomic context such as an interrupt handler. A number of tweaks are performed on allocation to suit this scenario.

### P0078-04

- __GFP_HIGH – This indicates that the allocation is high-priority and must be performed in order for the system to make forward progress. This will reduce watermarks making more reserved memory available to allo- cators, as __GFP_HIGH implies the allocator flag ALLOC_HIGH.

### P0078-05

- __GFP_MEMALLOC – This is an extreme flag to use as it makes all memory within a zone available for allocation regardless of watermarks. It is in- tended for cases where the caller knows that memory is on the verge of being made available immediately after this allocation. This flag should generally only be used by the memory manager subsystem internally as it risks exhausted memory entirely otherwise.

### P0078-06

- __GFP_NOMEMALLOC – Expressly forbids access to emergency memory re- serves altogether. Overrides __GFP_MEMALLOC if both flags are set.

### P0078-07

### 2.6.4 Reclaim modifiers

### P0078-08

These flags indicate what reclaim can be performed on allocation:

### P0078-09

N O T E Reclaim is the process by which physical memory is reclaimed by discarding filebacked pages and swapping out to disk, discussed in far more detail in Chapter 11.

### P0078-10

- __GFP_IO – Indicates that I/O may be performed. This is used by the re- claim logic in may_enter_fs() – if the memory is in the swap buffer (see later chapters on this) and __GFP_FS is not set. It is also used in com- paction logic (again, see the chapter on this) to determine if I/O can be performed during this process, as checked in try_to_compact_pages(). Clearing this flag is used when no I/O at all can be permitted. Will typi- cally be used via the helper flag GFP_NOIO.

### P0078-11

- __GFP_FS – Indicates that low-level filesystem calls should be performed (whether I/O is performed at all is determined by __GFP_IO). This is typ- ically cleared when filesystem locks are acquired and an allocation re- sulting in filesystem operations might cause deadlock. This is used in re- claim via the may_enter_fs() check – if __GFP_FS is set, then this is set true unconditionally. Will typically be invoked via the helper flag GFP_NOFS.

### P0078-12

- __GFP_DIRECT_RECLAIM – Indicates that direct reclaim can be performed – this is where, under severe memory pressure, the allocator tries to re- claim memory immediately upon allocation. This should be cleared if failing to allocate is acceptable (e.g. there are fallback options). Direct


## PDF 物理页 79

### P0079-01

reclaim might sleep. If this flag is cleared then the OOM killer will not be invoked (checked in __alloc_pages_slowpath(), see the reclaim chapter for more on this).

### P0079-02

- __GFP_KSWAPD_RECLAIM – Indicates that indirect reclaim can be performed by the kswapd kernel thread when the low watermark level is reached for a zone. See the reclaim chapter for more details.

### P0079-03

- __GFP_RECLAIM – A helper flag which can be used to determine whether reclaim is set at all or to enable/disable reclaim altogether. Equal to __GFP_DIRECT_RECLAIM | __GFP_KSWAPD_RECLAIM.

### P0079-04

- __GFP_RETRY_MAYFAIL – If a page has a costly order (i.e. has order greater than PAGE_ALLOC_COSTLY_ORDER) then we typically don’t retry a direct re- claim attempt. This overrides this behaviour. Additionally, if set, the OOM killer will not be invoked (checked in __alloc_pages_may_oom()).

### P0079-05

- __GFP_NORETRY – Only attempt to direct reclaim once then give up, even if forward progress could have been made in another attempt. This also does not invoke the OOM killer if insufficient memory is available to satisfy the request.

### P0079-06

- __GFP_NOFAIL – A drastic flag that should be used with great care, this does the diametric opposite of __GFP_NORETRY and direct reclaim instead loops indefinitely until a page is successfully obtained. Sanity prevails in that a kernel warning will be generated if you attempt this with pages of order 2 or greater.

### P0079-07

### 2.6.5 Action modifiers

### P0079-08

Action modifiers either enable or disable specific actions taken by the allocator:

### P0079-09

- __GFP_NOWARN – Prevent the kernel from outputting warnings about allo- cation failures, most pertinently in warn_alloc(). Typically used when performing allocations for which their are fallbacks or otherwise whose failures are not abnormal events.

### P0079-10

- __GFP_COMP – Indicates that, if the allocation is of greater than order 0, the page should be configured to be compound via prep_compound_page().

### P0079-11

- __GFP_ZERO – After allocating a page, zero the memory. Used in e.g. get_zeroed_page(). Checked in want_init_on_alloc() and performed in post_alloc_hook() which invokes kernel_init_pages() to do the heavy lift- ing. If __GFP_SKIP_ZERO is set this is ignored.

### P0079-12

- __GFP_ZEROTAGS – Zeros memory tags (an arm64-specific memory secu- rity feature), ultimately implemented in tag_clear_highpage() which is in turn invoked by post_alloc_hook(). Only applicable if __GFP_ZERO is set and __GFP_SKIP_ZERO is not.

### P0079-13

- __GFP_SKIP_ZERO – If set, prevents page/tag zeroing even if the ap- propriate GFP flags are also set. Available and relevant only if CONFIG_KASAN_HW_TAGS is set.


## PDF 物理页 80

### P0080-01

- __GFP_SKIP_KASAN_UNPOISON – Causes KASAN to skip unpoisioning on page allocation. KASAN is out of scope for this book. Available and relevant only if CONFIG_KASAN_HW_TAGS is set.

### P0080-02

- __GFP_SKIP_KASAN_POISON – Causes KASAN to skip poisoning on page free. KASAN is out of scope for this book. Available and relevant only if CONFIG_KASAN_HW_TAGS is set.

### P0080-03

- __GFP_NOLOCKDEP – If lock dependency tracking is enabled (via CONFIG_LOCKDEP) this appears to disable direct reclaim in order to avoid lock dependency checking there in __need_reclaim().

### P0080-04

### 2.6.6 Predefined GFP flag combinations

### P0080-05

Rather than specifying individual flags it is far more convenient to use a sensible predefined combination of them. Examining each of these:

### P0080-06

- GFP_KERNEL – __GFP_RECLAIM, __GFP_IO, __GFP_FS – Standard kernel allocation, both direct and indirect reclaim is permitted, as is disk I/O. May sleep.

### P0080-07

- GFP_HIGHUSER_MOVABLE – GFP_HIGHUSER, __GFP_MOVABLE, __GFP_SKIP_KASAN_POISON – The typical userland allocation which is allocated from do_anonymous_page() which invokes alloc_zeroed_user_highpage_movable() though more typically you have an arch-specific one, i.e. x86- 64 has alloc_zeroed_user_highpage_movable() and arm64 has alloc_zeroed_user_highpage_movable() also. These both combine this flag with __GFP_ZERO to perform the zeroing. The reference to high memory is not relevant to modern 64-bit systems so is not meaningful here.

### P0080-08

```text
• GFP_HIGHUSER – GFP_USER, __GFP_HIGHMEM – Equivalent to GFP_USER for modern
64-bit systems.
```

### P0080-09

- GFP_USER – __GFP_RECLAIM, __GFP_IO, __GFP_FS, __GFP_HARDWALL – Used for allo- cations that are typically to be accessed by both the kernel and userland (because it does not mark the memory movable). Also provides the ba- sis for flag sets for other userland allocations. Identical to kernel except that hardwall is enabled, permitting cpuset usage.

### P0080-10

- GFP_ATOMIC – __GFP_ATOMIC, __GFP_HIGH, __GFP_KSWAPD_RECLAIM – Allocation un- der conditions where the caller cannot sleep (e.g. in interrupt context) but indirect reclaim is permissible and the allocation should be marked high-priority.

### P0080-11

```text
• GFP_KERNEL_ACCOUNT – GFP_KERNEL, __GFP_ACCOUNT – Kernel allocation with
kmemcg accounting.
```

### P0080-12

- GFP_NOWAIT – __GFP_KSWAPD_RECLAIM – Only permits indirect reclaim, disables I/O and filesystem access altogether on direct reclaim and is to be used when absolutely no delays can be tolerated on allocation.

### P0080-13

- GFP_NOIO – __GFP_RECLAIM – The same as GFP_KERNEL except both __GFP_IO and __GFP_FS flags are not set meaning no I/O at all is permitted on di- rect reclaim. Typically this should not be used directly but rather set by memalloc_noio_save() and unset by memalloc_noio_restore().

页 78–79 的 `__GFP_DIRECT_RECLAIM` 条目跨页续句；页 80 的 `GFP_HIGHUSER`、`GFP_KERNEL_ACCOUNT` 两个列表项被提取器误置于代码围栏，已按 PDF 列表翻译。

## PDF 物理页 81

### P0081-01

- GFP_NOFS – __GFP_RECLAIM, __GFP_IO – Will direct reclaim and potentially perform I/O (and thus possibly sleep) but will not use low level filesys- tem interfaces. This is typically applicable where locks are held in the filesystem and reclaim using filesystem interfaces might deadlock. As with GFP_NOIO this should not be used directly but rather set via memalloc_nofs_save() and unset by memalloc_nofs_restore().

### P0081-02

- GFP_DMA – __GFP_DMA – No reclaim whatsoever and allocate from ZONE_DMA. Used for very legacy device memory allocation. In the case of architec- tures that place all memory only in ZONE_DMA this designation is less mean- ingful.

### P0081-03

- GFP_DMA32 – __GFP_DMA32 – No reclaim whatsoever and allocate from ZONE_DMA32. Used for device memory allocation where the device has a 32-bit address bus width.

### P0081-04

- GFP_TRANSHUGE_LIGHT – GFP_HIGHUSER_MOVABLE, __GFP_COMP, __GFP_NOMEMALLOC, __GFP_NOWARN, with __GFP_RECLAIM masked – Used for Transparent Huge Page allocations (THP), see huge page chapter for more details on this. This light version attempts no reclaim and is designed to fail fast if the allocation fails.

### P0081-05

```text
• GFP_TRANSHUGE – GFP_TRANSHUGE_LIGHT, __GFP_DIRECT_RECLAIM – Another THP
flag which additionally enables direct reclaim.
```

### P0081-06

### 2.6.7 Memalloc Flags

### P0081-07

It is possible to specify process-specific flags which, while they are set, adjust allocation GFP flags. These are used for situations where the process cannot perform certain actions. The GFP modifications are applied by current_gfp_context() except for PF_MEMALLOC. The process flags are as follows:

### P0081-08

- PF_MEMALLOC_NOIO – This clears __GFP_IO and __GFP_FS flags disabling all di- rect reclaim I/O or filesystem access. Set by memalloc_noio_save() and restored by memalloc_noio_restore().

### P0081-09

- PF_MEMALLOC_NOFS – This clears __GFP_FS disabling all direct reclaim filesystem access. Set by memalloc_nofs_save() and restored by memalloc_nofs_restore().

### P0081-10

```text
• PF_MEMALLOC_PIN – This clears __GFP_MOVABLE ensuring that the migrate type
will not be MIGRATE_MOVABLE. Set by memalloc_pin_save() and restored by
memalloc_pin_restore().
• PF_MEMALLOC – This prevents reclaim from occurring (as checked in
__need_reclaim()) and ignores watermarks (setting the allocation
flag ALLOC_NO_WATERMARKS in __gfp_pfmemalloc_flags()). This is set by
memalloc_noreclaim_save() and restored by memalloc_noreclaim_restore().
```


## PDF 物理页 82

### P0082-01

## 2.7 Buddy allocator

### P0082-02

### 2.7.1 Algorithm

### P0082-03

The key algorithm underpinning physical memory allocation in the kernel is a buddy allocator. This is a conceptually simple algorithm for allocating memory in power-of-2 chunks and is able to very quickly coalesce blocks of memory when they are freed, as described in the previous chapter on allocators.

### P0082-04

Briefly recapping – the idea is to initially divide available memory into the largest possible power-of-two blocks up to a maximum limit (MAX_ORDER - 1). The kernel’s buddy allocator allocates base pages of memory (the slab allocator allow for allocations of smaller size, see the following chapter on slab allocators for details on this). Each power-of-two block size is termed the block’s order, which equates to 2order base pages.

### P0082-05

A separate free list is maintained for each node, zone, order and migrate type. When memory is allocated, the allocator tries allocating from the order requested. If no block is available at this size, it checks each free list for orders greater than requested until it finds an available block. If this fails, then different migrate types are tried (see section 2.8.6 for more details on this).

### P0082-06

At this point the block is split into two parts to add 2 pages to the free list for order - 1. Each block that is split is called the buddy of the other. This process is repeated until pages at the required order are available.

### P0082-07

The real ‘trick’ of the buddy allocator is being able to quickly determine the PFN of the buddy of a block given its PFN. To do this, we ensure that each block of memory is aligned to its block size. By doing so, it becomes very simple to determine the address of the two blocks that a larger block was split into e.g. if the order-3 block at PFN 0b01011000 were split into two order-2 blocks, this would result in buddies at 0b01011000 and 0b01011100.

### P0082-08

This makes it very easy to determine a block’s ‘buddy’ in constant time – simply flip the bit at position order, e.g. in the example given above, flip bit 2. This would map 0b01011000 to buddy 0b01011100 and 0b01011100 to buddy 0b01011000 as expected. Another nice property of using a buddy allocator is that we can obtain the combined PFN of a coalesced block and its buddy by performing a bitwise and between them - this will clear the order bit leaving the lower of the two addresses which now comprises both at order + 1, e.g. 0b01011100 and 0b01011000 have a combined PFN of 0b01011000. To achieve this programmatically we need to use the exclusive or binary operation to achieve the bit flip which is done in __find_buddy_pfn() as shown in Listing 2-45.

### P0082-09

```text
307  static inline unsigned long
308  __find_buddy_pfn(unsigned long page_pfn, unsigned int order)
309  {
310          return page_pfn ^ (1 << order);
311  }
```


## PDF 物理页 83

### P0083-01

```text
Listing 2-45: mm/internal.h: __find_buddy_pfn()
```

### P0083-02

When freeing pages, we also try to coalesce them. This is the beauty of the buddy allocator algorithm – since each block is either of maximum order or has been divided into two, we simply try to coalesce with our buddy, then try to coalesce that block with its buddy and so on until we obtain the largest block possible, thereby doing the inverse of the splitting performed on allocation.

### P0083-03

Since looking up our buddy is incredibly simple, this can be done very quickly and the whole operation takes O(MAX_ORDER) time.

### P0083-04

### The actual process of obtaining a buddy page involves a little more effort as shown in Listing 2-46.

### P0083-05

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

### P0083-06

This function obtains both the buddy PFN and its struct page. Note that __buddy_pfn - pfn might underflow (all values are unsigned), however this is intentional – the buddy PFN might be greater than or less than the page’s PFN. What is key here is the invocation of page_is_buddy() which checks that the buddy page is actually present and available as shown in Listing 2-47.

### P0083-07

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


## PDF 物理页 84

### P0084-01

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

### P0084-02

Examining the logic:

### P0084-03

1. Guard pages are out of scope for this chapter (and only relevant if CONFIG_DEBUG_PAGEALLOC is set in any case) so disregarding these we start by checking whether the page is managed by the buddy page allocator via PageBuddy(). This should handle all cases of buddy pages not being available.

### P0084-04

2. Next we check to ensure the candidate buddy page is actually of the same order as the page whose buddy we are seeking via buddy_order(). Buddy pages store their order in the private field of struct page and this retrieves it.

### P0084-05

3. Finally, we ensure that the buddies do not cross a zone boundary.

### P0084-06

See the previous chapter on allocators for a detailed examination of the buddy allocator algorithm.

### P0084-07

### 2.7.2 Free lists

### P0084-08

Free lists are subdivided by node, zone, order and migrate type.

### P0084-09

Node metadata is stored in pg_data_t objects which contains per-zone data in the struct zone pg_data_t->node_zones[MAX_NR_ZONES] field.

### P0084-10

Each struct zone contains an array of free lists for each page order size in the struct free_area struct zone->free_area[MAX_ORDER] field protected by the spinlock_t lock field.

页 81 多个列表项被提取器误置于代码围栏，均按 PDF 列表翻译。页 82 原 PDF 的上标公式为 2^order 个基本页；抽取为 `2order`，译文按公式恢复。页 83 清单 2-45 的题注被误置于代码围栏，已独立译出。页 82–84 代码清单跨页，按源文代码逐段保留。

## PDF 物理页 85

### P0085-01

It’s important to note that one zone (which is fundamentally a physical address range) might be subdivided into several struct zone objects, as each node’s portion of a zone will have its own object.

### P0085-02

Examining the struct free_area type as shown in Listing 2-48.

### P0085-03

```text
105  struct free_area {
106          struct list_head        free_list[MIGRATE_TYPES];
107          unsigned long           nr_free;
108  };
Listing 2-48: include/linux/mmzone.h: struct free_area
```

### P0085-04

This simply contains the heads of the free lists themselves per-migrate type and a count of free blocks. The free lists consist of struct page objects which use the struct page->lru field to store list nodes.

### P0085-05

Pages are added to free lists via via add_to_free_list() and add_to_free_list_tail(), moved to a different free list via move_to_free_list() and deleted from a free list via del_page_from_free_list().

### P0085-06

### 2.7.3 Per-CPU free Pages (PCPs)/Pagesets

### P0085-07

Aside from the core free lists there is an additional ‘cache’ of per-CPU free lists for pages of lower orders to allow efficient allocation without acquiring a lock to do so, stored in struct per_cpu_pages objects in the struct zone->per_cpu_pageset field. Per-CPU Pages are abbreviated PCPs, and the set of each CPU’s PCPs is referred to as its pageset.

### P0085-08

Each physical allocation first tries to allocate from pageset pages, and each free tries to free to pageset pages. These pages are essentially in limbo (they are not actually freed) and act as a cache between allocations and the actual free lists as an optimisation.

### P0085-09

N O T E You can obtain per-zone pagestat statistics via /proc/zoneinfo.

### P0085-10

We examine the struct per_cpu_pages type in Listing 2-49.

### P0085-11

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


## PDF 物理页 86

### P0086-01

```text
Listing 2-49: include/linux/mmzone.h: struct per_cpu_pages
```

### P0086-02

This is stored in the struct zone type with an entry for each system CPU. Per-CPU data is essentially an array of data (aligned to cache line size to avoid false sharing), indexed by CPU. They are usually allocated by alloc_percpu() and referenced by per_cpu_ptr() or, for convenience, this_cpu_ptr(). We examine the struct zone per-CPU pageset field in Listing 2-50.

### P0086-03

```text
515  struct zone {
...
539          struct per_cpu_pages    __percpu *per_cpu_pageset;
...
683  } ____cacheline_internodealigned_in_smp;
Listing 2-50: include/linux/mmzone.h: struct zone per_cpu_pageset field
```

### P0086-04

Entries are initialised by build_all_zonelists_init() during early boot which uses boot_pageset initially until the memory manager is initialised.

### P0086-05

After the memory manager is initialised, setup_zone_pageset() is used to allocate pagesets overriding the initial boot values via alloc_percpu() and initialises them via per_cpu_pages_init() and zone_set_pageset_high_and_batch().

### P0086-06

Pagesets get populated if the page order is not too costly on free (see next section on freeing where we go into more detail), up to and including order of PAGE_ALLOC_COSTLY_ORDER, which is currently set to 3, meaning that pages of order-0, order-1, order-2 and order-3 can form part of pagesets. pcp_allowed_order() is used to determine whether a page order is permitted in a PCP.

### P0086-07

NR_PCP_LISTS specifies the number of lists per pageset, which is equal to the number of migrate types which are permitted on PCPs, MIGRATE_PCPTYPES, multiplied by PAGE_ALLOC_COSTLY_ORDER + 1 (i.e. the count of orders supported), plus NR_PCP_THP which is set to 1 if CONFIG_TRANSPARENT_HUGEPAGE is set. This provides free lists for all supported migrate types and page orders (plus an additional ‘order’ for transparent huge pages, more on this in the chapter on huge pages). Examining each field:

### P0086-08

- lock – Lock to protect the lists field typically acquired via pcp_spin_lock_irqsave() or pcp_spin_trylock_irqsave() and released by pcp_spin_unlock_irqrestore(). Note that we disable IRQs because free_pcppages_bulk() requires it (see the comment in drain_zone_pages() for more explanation).

### P0086-09

- count – This is a simple count of the number of base pages in the page- set (when a page is freed to/allocated from a pageset, the count field is incremented/decremented by 2order).

### P0086-10

- high – Indicates the high watermark of pages permitted to be on this pageset. If exceeded, pages are drained back to the ordinary free lists. This value is not read directly but rather via nr_pcp_high() which either returns the high value, or a lesser value depending on whether the zone


## PDF 物理页 87

### P0087-01

is undergoing reclaim/too many higher order pages are present on the pageset. Updated by pageset_update(). This is set either to a default— the zone ‘low watermark’, which is the number of free pages allowed in a zone before reclaim starts, divided by the number of CPUs— via zone_highsize() or via the vm.percpu_pagelist_high_fraction tunable.

### P0087-02

- batch – Determines the minimum number of base pages to allocate into a list for a specific migrate type/order when it is empty, and how many base pages to free back to free lists when the high watermark is exceeded. The actual number of pages to allocate is determined by __rmqueue_pcplist() and to free back by nr_pcp_free(). This field is set by zone_batchsize() to the smaller of 1 MiB/0.1% of the managed pages of the zone.

### P0087-03

- free_factor – A value which is divided by 2 on allocation from a pageset and multiplied by 2 on pages being freed to a pageset. batch is multiplied by 2free_factor when freeing pageset pages back to the free lists. If this value is greater than zero, then we always free pages back to free lists when freeing an order-1 or greater page to a pageset to reduce higher order fragmentation. See the following section for more details on this. This is a form of exponential back-off.

### P0087-04

- expire – This field is used by refresh_cpu_vm_stats() to drain a batch of pagesets for remote zones (i.e. on node in which the core executing the refresh does not reside) after a delay.

### P0087-05

- lists – Contains PCP free lists for every supported migrate type and or- der. The lists are of struct page objects tied together using their lru field.

### P0087-06

## 2.8 Allocator implementation

### P0087-07

### 2.8.1 Visualising the allocator

### P0087-08

The functions which ultimately invoke the physical page allocator are as follows. The key function underlying the allocator is __alloc_pages(), with __alloc_pages_bulk() being a version of the same logic designed for efficient allocation of multiple pages in bulk as shown in Figure ??.


## PDF 物理页 88

### P0088-01

```text
get_zeroed_page()                  alloc_pages_exact()
folio_alloc()                   alloc_page()                __get_free_pages()                   kmalloc_order()
alloc_slab_page()                    Node?                      alloc_pages()                   __folio_alloc_node()
```

### P0088-02

no yes

### P0088-03

```text
alloc_pages_node()            __alloc_pages_node()              __alloc_pages()                     __folio_alloc()
```

### P0088-04

If fails

### P0088-05

```text
__alloc_pages_bulk()              alloc_pages_bulk_array()
alloc_pages_bulk_array_mempolicy()                    alloc_pages_bulk_array_node()
```

### P0088-06

Figure 2-13: Physical page allocation in the kernel

### P0088-07

### Note that:

### P0088-08

### - Denotes functions that are exported.

### P0088-09

### - Denotes the key functions which all others ultimately arrive at.

### P0088-10

As this demonstrates, all non-bulk physical memory allocations are ultimately performed by __alloc_pages(). This is therefore the key function to analyse in order to understand physical allocation within the kernel as shown in Listing 2-51.

### P0088-11

```text
5513 struct page *__alloc_pages(gfp_t gfp, unsigned int order, int preferred_nid,
5514                                                          nodemask_t *nodemask)
Listing 2-51: mm/page_alloc.c: __alloc_pages() prototype
```

### P0088-12

The gfp field specifies GFP flags which includes any zone specification, order specifies the required page order (if greater than 0 then the function returns a compound page), preferred_nid specifies a preferred node for the allocation and nodemask specifies which nodes we are able to allocate memory on. The nodemask_t type is a bitmap of size equal to MAX_NUMNODES.

### P0088-13

It then uses these to generate a base set of parameters used throughout the allocation via prepare_alloc_pages() and current_gfp_context(). This results in initial values of:

### P0088-14

```text
• order = order
• alloc_gfp = gfp
– & ~__GFP_FS if PF_MEMALLOC_NOIO/PF_MEMALLOC_NOFS is set.
– & ~__GFP_IO if PF_MEMALLOC_NOIO is set.
– & ~__GFP_MOVABLE if PF_MEMALLOC_PIN is set.
```

### P0088-15

![Vector illustrations or tables on PDF page 88](../images/page-0088-vector-snapshot.png)

页 86–87 `high` 字段跨页续句。页 86–87 原 PDF 上标公式分别为 2^order 和 2^free_factor，抽取器丢失上标。页 87 原著 Figure ?? 交叉引用未解析，译文保留并记待复核。页 88 的图 2-13 抽取文本不能表达箭头关系，译文保存 PDF 原页快照并译出图中文字标记；页 88 参数列表从误标代码围栏恢复。

## PDF 物理页 89

### P0089-01

```text
• alloc_flags = ALLOC_WMARK_LOW
– | ALLOC_KSWAPD if __GFP_KSWAP_RECLAIM is set.
– | ALLOC_NOFRAGMENT if ZONE_NORMAL and ZONE_DMA32 populated.
– | ALLOC_CPUSET if cpusets enabled and interrupt context/nodemask
```

### P0089-02

### set.

### P0089-03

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

### P0089-04

Let’s go on a whistle-stop tour of __alloc_pages() and examine the entire call stack involved in allocating physical memory as shown in Figure 2-14.

### P0089-05

Initialise GFP and alloc flags

### P0089-06

```text
Try to allocate from get_page_from_freelist()
```

### P0089-07

yes

### P0089-08

Success? Return struct page no

### P0089-09

```text
Reset gfp, nodemask and spread_dirty_pages
Try to allocate from __alloc_pages_slowpath()
```

### P0089-10

Figure 2-14: Visualisation of __alloc_pages()

### P0089-11

Initialisation of flags consists of applying the global GFP mask gfp_allowed_mask (typically only applicable during boot), obtaining any process-specific memalloc flag settings via current_gfp_context(), invoking prepare_alloc_pages() to set up an struct alloc_context object and possibly modify the alloc flags before finally applying alloc_flags_nofragment() to avoid fragmentation in ZONE_DMA32.

### P0089-12

### The net result of these flags and their initial values are described on the previous page.

### P0089-13

Note that we do not explore __alloc_pages_slowpath() here but rather examine this in Listing 11-1 in Chapter 11 on reclaim, as this is where direct reclaim takes place.

### P0089-14

![Vector illustrations or tables on PDF page 89](../images/page-0089-vector-snapshot.png)


## PDF 物理页 90

### P0090-01

Get the next zone in ac->zonelist, starting at

### P0090-02

```text
ac->preferred_zoneref, if none remain return NULL
```

### P0090-03

If cpusets enabled and ALLOC_CPUSET set, no check that CPU associated with node

### P0090-04

Allowed?

### P0090-05

```text
is permitted via __cpuset_node_allowed()
```

### P0090-06

yes

### P0090-07

If spread dirty pages enabled check no we are within node_dirty_ok() limits Within limits?

### P0090-08

yes

### P0090-09

If ALLOC_NOFALLBACK, more than 1 online no node and we are looking at a zone other

### P0090-10

On local node? Reset loop than preferred, check if on local node yes

### P0090-11

Check if zone free pages are above no

### P0090-12

```text
watermark via zone_watermark_fast()
```

### P0090-13

Watermark OK?

### P0090-14

```text
and ALLOC_NO_WATERMARKS not set
```

### P0090-15

yes failed succeeded

### P0090-16

```text
node_reclaim()?
```

### P0090-17

no rmqueue() page from this zone Success?

### P0090-18

yes

### P0090-19

```text
Prepare page via prep_new_page()
and possibly reserve pageblock
via reserve_highatomic_pageblock()
Return struct page
Figure 2-15: Visualisation of get_page_from_freelist()
```

### P0090-20

![Vector illustrations or tables on PDF page 90](../images/page-0090-vector-snapshot.png)


## PDF 物理页 91

### P0091-01

Check if order is peryes mitted to use PCP list

### P0091-02

```text
Can use PCP?              Invoke rmqueue_pcplist()
via pcp_allowed_order()
```

### P0091-03

no

### P0091-04

```text
Invoke rmqueue_buddy()
```

### P0091-05

Check whether the zone is boosted yes

### P0091-06

Boosted? Wake up kswapd no

### P0091-07

Return page

### P0091-08

### Figure 2-16: Visualisation of rmqueue()

### P0091-09

```text
Acquire zone->lock
```

### P0091-10

Try to allocate from yes

### P0091-11

Check if higher order

### P0091-12

```text
MIGRATE_HIGHATOMIC via
```

### P0091-13

Harder?

### P0091-14

```text
and ALLOC_HARDER set
__rmqueue_smallest()
```

### P0091-15

no no

### P0091-16

Allocate from __rmqueue() Success?

### P0091-17

yes

### P0091-18

```text
Release zone->lock
Release zone->lock
```

### P0091-19

yes

### P0091-20

Update zone free page no

### P0091-21

Success? Return

### P0091-22

```text
NULL
stats, check_new_pages()
```

### P0091-23

no

### P0091-24

OK?

### P0091-25

yes

### P0091-26

Update zone NUMA stats Return page

### P0091-27

### Figure 2-17: Visualisation of rmqueue_buddy()

### P0091-28

__rmqueue() is a simple wrapper around __rmqueue_smallest() with the added logic of falling back to __rmqueue_fallback() to steal from another migrate type if this fails as shown in Figure 2-18.

### P0091-29

![Vector illustrations or tables on PDF page 91](../images/page-0091-vector-snapshot.png)


## PDF 物理页 92

### P0092-01

```text
Get page via __rmqueue_smallest()
```

### P0092-02

Success?

### P0092-03

no yes

### P0092-04

Get page from

### P0092-05

```text
__rmqueue_fallback()
Return page
```

### P0092-06

Figure 2-18: Visualisation of __rmqueue() rmqueue_pcplist() is a simple mechanism for retrieving a page from the PCP lists so there is not much benefit in visualising it. Let’s examine __rmqueue_smallest() as this is where pages are actually retrieved from free lists as shown in Figure 2-19.

### P0092-07

```text
Set current_order to the requested order
Return NULL
```

### P0092-08

no

### P0092-09

```text
Check if current_order
```

### P0092-10

valid (below MAX_ORDER) Valid?

### P0092-11

yes

### P0092-12

Try to remove page from free no

### P0092-13

```text
current_order
list via get_page_from_free_area()
Got page?
Increment
```

### P0092-14

yes

### P0092-15

Split buddies via expand()

### P0092-16

Return page of order

### P0092-17

Figure 2-19: Visualisation of __rmqueue_smallest()

### P0092-18

### We visualise expand(), whose logic is rather simple, in Figure ??.

### P0092-19

![Vector illustrations or tables on PDF page 92](../images/page-0092-vector-snapshot.png)

页 89–92 的流程图提取文本严重错序，译文按 PDF 原页快照恢复箭头与分支，源单元采用范围对应。页 89 原著写 `__GFP_KSWAP_RECLAIM`（前文为 `__GFP_KSWAPD_RECLAIM`），译文照录并记待复核。页 92 另有未解析“Figure ??”交叉引用，译文保留。

## PDF 物理页 93

### P0093-01

Check if can split the page (order > requested)

### P0093-02

Add the second half of the page to a

### P0093-03

```text
free list via add_to_free_list(), decre-
ment page order and set_buddy_order()
```

### P0093-04

Figure 2-20: Visualisation of expand()

### P0093-05

Finally, let’s examine __rmqueue_fallback(), this is invoked when no page of the required migrate type is available and a page needs to be ‘stolen’ from another migrate type as shown in Figure 2-21.

### P0093-06

![Vector illustrations or tables on PDF page 93](../images/page-0093-vector-snapshot.png)


## PDF 物理页 94

### P0094-01

```text
Check if ALLOC_NOFRAGMENT is set
```

### P0094-02

Set?

### P0094-03

yes no

### P0094-04

Set min_order to page block order

### P0094-05

Set min_order to requested order

### P0094-06

```text
Set current_order to MAX_ORDER - 1
Return false
```

### P0094-07

(we loop in decreasing order) yes

### P0094-08

```text
Decrement current_order
Check if current_order < min_order                   Less?
```

### P0094-09

no no

### P0094-10

```text
Found?                   find_suitable_fallback()
```

### P0094-11

yes

### P0094-12

Check edge case: If we can’t steal, request MIGRATE_MOVABLE and this page

### P0094-13

Edge case?

### P0094-14

has higher order than requested no yes

### P0094-15

Find smallest steal-

### P0094-16

Steal page via

### P0094-17

```text
steal_suitable_fallback()
```

### P0094-18

able page instead

### P0094-19

Figure 2-21: Visualisation of __rmqueue_fallback()

### P0094-20

A key point to note here is that under ordinary circumstances the largest possible page is ‘stolen’ from another migrate type. We can grab a page at a page block size or more than we simply convert the entire page block with zero fragmentation.

### P0094-21

```text
2.8.2  __alloc_pages()
```

### P0094-22

### Examining the actual function (stripping out of scope memcg and trace point logic) as shown in Listing 2-52.

### P0094-23

```text
5510 /*
5511   * This is the 'heart' of the zoned buddy allocator.
```

### P0094-24

![Vector illustrations or tables on PDF page 94](../images/page-0094-vector-snapshot.png)


## PDF 物理页 95

### P0095-01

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


## PDF 物理页 96

### P0096-01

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

### P0096-02

The top level logic is as follows:

### P0096-03

1. Check to ensure the specified order is within the permitted range (0 to MAX_ORDER - 1).

### P0096-04

2. Mask gfp against gfp_allowed_mask – this is only relevant during early boot and power state transition.

### P0096-05

3. Invoke current_gfp_context() to adjust GFP flags according to whether the current thread has memalloc flags set. These are set when the thread is performing allocations in a context where certain types of allocations cannot be permitted and are set in the thread’s flags field:

### P0096-06

- PF_MEMALLOC_NOIO – This clears __GFP_IO and __GFP_FS meaning no I/O or low-level filesystem operations can occur during allocation. This is important when filesystem locks are held during an alloca- tion to avoid deadlock. Set by memalloc_noio_save() and cleared by memalloc_noio_restore().
- PF_MEMALLOC_NOFS – Similar to PF_MEMALLOC_NOIO but a weaker constraint – This clears __GFP_FS meaning no low-level filesystem operations can occur during allocation. Set by memalloc_nofs_save() and cleared by memalloc_nofs_restore().
- PF_MEMALLOC_PIN – This prevents allocated memory from be- ing movable by clearing the __GFP_MOVABLE GFP flag. Set by memalloc_pin_save() and cleared by memalloc_pin_restore(). This is cur- rently only used in __gup_longterm_locked().

### P0096-07

4. After taking a copy of the gfp flags in alloc_gfp invoke prepare_alloc_pages() which sets alloc_gfp, alloc_flags and the struct alloc_context object ac. These three values parameterise the fast path allocation attempt. Under certain circumstances this step can fail.

### P0096-08

5. Update alloc_flags to set ALLOC_NOFRAGMENT in order to avoid memory fragmentation between zones if alloc_flags_nofragment() deems this necessary.

页 93–94 流程图按 PDF 快照恢复分支与回环；页 94 的 2.8.2 标题被误标代码。清单 2-52 横跨页 94–96，代码按提取源文逐段保留。

## PDF 物理页 97

### P0097-01

```text
6. Attempt fast path allocation via get_page_from_freelist(), parameterised
by alloc_gfp, order, alloc_flags and ac.
```

### P0097-02

7. If and only if this fails – restore the original gfp flags to alloc_gfp, disable dirty page spreading, reset the mask of allowable nodes and invoke __alloc_pages_slowpath() to perform slow path allocation. The bulk of this logic forms part of direct memory reclaim, which will be examined in the reclaim chapter.

### P0097-03

For most allocations we can simplify this to – generate struct alloc_context based on input parameters, try fast path, if failed, try slow path.

### P0097-04

### Let’s examine struct alloc_context as shown in Listing 2-53.

### P0097-05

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


## PDF 物理页 98

### P0098-01

This data structure is threaded through all allocation paths. Examining each field:

### P0098-02

- zonelist – A struct zonelist is a list of zones that will be tried for allo- cation. The zone list used during allocation is the one which deter- mine which zones will be tried. There are two possible zonelists – all available zones, and those available only on the preferred_nid node. In fast-path allocation this is determine via node_zonelist(), selecting the ZONELIST_FALLBACK zonelist (i.e. the one containing the zones of all nodes) by default or selecting the ZONELIST_NOFALLBACK (i.e. the one containing only the zones of the selected node) if the __GFP_THISNODE flag has been specified.

### P0098-03

- nodemask – Simply passes through the nodemask parameter passed to __alloc_pages(). If the cgroups cpusets feature is enabled and no nodemask is provided in task context (i.e. not interrupt context) then this to the cpuset_current_mems_allowed global.

### P0098-04

- highest_zoneidx – The index of the highest zone type (e.g. ZONE_DMA32) that will be examined as determined by GFP flags via gfp_zone(). This is de- termined via the physical address zone modifiers described in section 2.6.1. This is the requested zone for the allocation – i.e. the zone the allo- cator was intended to be taken from.

### P0098-05

- preferred_zoneref – This field is set last and determines the zone which we first look at when iterating through each zone. This uses first_zones_zonelist() to find the first zone in ac->zonelist that is at or below ac->highest_zoneidx which exists on ac->nodemask.

### P0098-06

- migratetype – The migratetype of the allocation as determined by gfp_migratetype() determined by GFP page mobility flags described in section 2.6.2. In early boot there is a global variable which may also im- pact mobility —page_group_by_mobility_disabled—but for ordinary alloca- tions this isn’t a consideration..

### P0098-07

```text
• spread_dirty_pages – Set true if __GFP_WRITE is set.
```

### P0098-08

We can see this in action in prepare_alloc_pages() (excluding out-of-scope CMA code) as shown in Listing 2-54.

### P0098-09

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


## PDF 物理页 99

### P0099-01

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

### P0099-02

The logic largely follows the description of struct alloc_context fields above, with some nuances – if the cgroup cpusets are enabled, then __GFP_HARDWALL is set in the GFP flags and ALLOC_CPUSET set in allocation flags (see later for more on allocation flags) if not in task context or a nodemask is specified.

### P0099-03

Additionally, should_fail_alloc_page() is called to determine whether a page fault should fail under CONFIG_FAIL_PAGE_ALLOC (ultimately invoking __should_fail_alloc_page()). This is enabled if fault injection is enabled (via CONFIG_FAULT_INJECTION) but this is beyond the scope of the book (see the fault injection documentation for more details).

### P0099-04

```text
Before invoking prepare_alloc_pages(), __alloc_pages() defaults alloc_flags
to ALLOC_WMARK_LOW. prepare_alloc_pages() also possibly sets the ALLOC_CPUSET
flag.
```

### P0099-05

These are additional flags beyond GFP flags which determine how allocations should be performed – let’s examine them now (all declared in mm/internal.h).

### P0099-06

### Firstly, considering the watermark flags:


## PDF 物理页 100

### P0100-01

- ALLOC_WMARK_MIN – Only allocate if the zone watermark is at or above the minimum watermark (taking into account reserves, and checking that at least one page exists if allocating higher order).

### P0100-02

- ALLOC_WMARK_LOW – Same as above, for the low watermark. Default be- haviour.

### P0100-03

- ALLOC_WMARK_HIGH – Same as above, for the high watermark.

### P0100-04

- ALLOC_NO_WATERMARKS – Ignore watermarks on allocation.

### P0100-05

These flags are kept in sync with the equivalent enum entries in enum zone_watermarks so the index can simply be extracted by applying the ALLOC_WMARK_MASK. This is used for example in get_page_from_freelist(), (the fast-path allocation logic).

### P0100-06

The remaining flags are set at higher bits and can be combined:

### P0100-07

- ALLOC_OOM – Indicates that the task is being targeted as an Out-Of- Memory (OOM) victim and watermarks should be reduced to permit allocations as the process is about to die anyway.

### P0100-08

- ALLOC_HARDER – Try to allocate harder than usual. Reduces watermarks to permit allocation even in low memory scenarios.

### P0100-09

- ALLOC_HIGH – Indicates high-priority allocation, which further reduces wa- termarks. Implied by __GFP__HIGH.

### P0100-10

- ALLOC_CPUSET – cpuset-specific allocation flag out of scope for this book.

### P0100-11

- ALLOC_CMA – Indicates a CMA allocation, out of scope for this book.

### P0100-12

- ALLOC_NOFRAGMENT – Indicates that allocations should not steal pages from other migratetype pageblocks.

### P0100-13

- ALLOC_KSWAPD – Indicates that kswapd processes should be woken to per- form indirect reclaim. These are kernel threads that work to reclaim free pages back to zones, covered further in the reclaim chapter.

### P0100-14

Let’s examine get_page_from_freelist() (simplified to remove some comments and deferred struct page initialisation). We can divide the function up into three parts. Firstly the initial portion and the beginning of the zone loop as shown in Listing 2-55.

### P0100-15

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

页 97 的第 6 步、页 98 的 `spread_dirty_pages` 条目和页 99 的说明段被误标为代码，已按正文恢复。页 99 原文将 `should_fail_alloc_page()` 的结果说成 “page fault should fail”，疑为 “page allocation” 之误；译文照录并记待复核。页 100 原文写 `__GFP__HIGH`（前文为 `__GFP_HIGH`），译文照录并记待复核。

## PDF 物理页 101

### P0101-01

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

### P0101-02

We are iterating through each zone specified by the node mask to find a candidate from which we can obtain pages. The loop code firstly examines edge cases as shown in Listing 2-56.

### P0101-03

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


## PDF 物理页 102

### P0102-01

```text
Listing 2-56: mm/page_alloc.c: get_page_from_freelist() edge cases
```

### P0102-02

### Here we perform a few checks:

### P0102-03

### - If ALLOC_CPUSET is set and the CPU is not allowed under the cgroup cpuset functionality then we reject the zone.

### P0102-04

- If the spread_dirty_pages allocation flag has been set (via the __GFP_WRITE GFP flag having been passed), we check each new node to see if it has exceeded dirty page limits via node_dirty_ok(). If it has then we do not allocate from it as the __GFP_WRITE hints that this will be a file-backed al- location and thus we would only be exceeding the dirty limit by even more.

### P0102-05

- If the ALLOC_NOFRAGMENT flag has been set and we are not on the preferred node, then we clear this flag and retry the operation.

### P0102-06

Finally we perform the vital step of the zone watermark check and the actual allocation of the requested page as shown in Listing 2-57.

### P0102-07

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


## PDF 物理页 103

### P0103-01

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

### P0103-02

The key steps here are the fast-path zone watermark check via zone_watermark_fast() (we exclude the ‘slow’ watermark check case if this function fails, as this is covered in the reclaim chapter) and the actual retrieval of pages via rmqueue() with the page being prepared via prep_new_page(). We will examine each of these in turn.

### P0103-03

### In order to check whether the zone watermark has been exceeded we use zone_watermark_fast() as shown in Listing 2-58.

### P0103-04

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


## PDF 物理页 104

### P0104-01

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

### P0104-02

The __zone_watermark_unusable_free() function returns how many base pages are designated ‘unusable’ within the zone – this defaults to the page order minus 1 (or 0 if order-0). This ensures that we always leave at least one page of the specified order in the zone at all times except for order-0. If neither ALLOC_HARDER or ALLOC_OOM are set also includes the pages kept reserved for high atomic page blocks.

### P0104-03

In the fast path (order-0 pages) this is all we need to determine whether the zone watermark check has passed (also taking into account lowmem reserves as discussed in section 2.4 above).

### P0104-04

For higher-order allocators or cases whether this fast check failed, we invoke the slow path function __zone_watermark_ok() (Stripping out-of-scope CMA code) as shown in Listing 2-59.

### P0104-05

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

页 101–104 的三个清单均跨页，代码按提取源文逐段复制；页 102 清单题注、列表首项的标题误标已恢复。页 104 PDF 确实写 “page order minus 1” 而没有指数符号，译文照录；其与“留一个指定阶页”的推论关系待复核。页 102 文字说 cpuset 不允许 CPU 而代码调用 `__cpuset_zone_allowed()`，译文照录并记待复核。

## PDF 物理页 105

### P0105-01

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

### P0105-02

### As before, __zone_watermark_unusable_free() is used to take into account reserved pages.


## PDF 物理页 106

### P0106-01

After this, we examine the impact of allocation flags that reduce the minimum required number of free pages (ALLOC_OOM supersedes ALLOC_HARDER so if both are set only ALLOC_OOM takes effect.):

### P0106-02

Table 2-7: Alloc flag watermark impact

### P0106-03

- ALLOC_HIGH ALLOC_OOM ALLOC_HARDER ∆Req’d pages
- −25%
- −50%
- −50%
- −62.5%
- −75%

### P0106-04

The motivation for reducing watermark requirements even further under OOM conditions is that a process that is a target for OOM (and thus allocating with ALLOC_OOM set) will soon be killed so allowing it to allocate some more memory is immaterial – the memory will be freed very soon.

### P0106-05

Low mem reserves are taken into account (as discussed in section 2.4). For order-0 pages these checks are sufficient.

### P0106-06

For higher-order pages additional checks are performed – at least one page at or above the required order must exist for PCP-usable migrate types (MIGRATE_UNMOVABLE, MIGRATE_MOVABLE, or MIGRATE_RECLAIMABLE). If either ALLOC_HARDER or ALLOC_OOM are set, then the MIGRATE_HIGHATOMIC migratetype can also be used.

### P0106-07

Looking back to zone_watermark_fast() we cover a very specific edge case – for order-0 pages, allocated via __GFP_ATOMIC, with zone watermark boost and allocation flags set to ALLOC_WMARK_MIN we invoke __zone_watermark_ok() again with the watermark set to WMARK_MIN, i.e. removing the watermark boost altogether under these specific circumstances.

### P0106-08

### 2.8.3 rmqueue()

### P0106-09

Once we have established the zone to allocate from, we need to actually perform the allocation from a freelist. This is achieved via rmqueue() (stripping out-of-scope CMA code) as shown in Listing 2-60.

### P0106-10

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

### P0106-11

![Vector illustrations or tables on PDF page 106](../images/page-0106-vector-snapshot.png)


## PDF 物理页 107

### P0107-01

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

### P0107-02

### The logic is as follows:

### P0107-03

1. If the order of the allocation is such that Per-CPU-Pages (PCPs) can be used as indicated by pcp_allowed_order() (see section 2.7.3 for more details), then we allocate from these using rmqueue_pcplist(). This avoids the need for acquiring a zone lock.

### P0107-04

2. If we are unable to retrieve a page from the PCP, invoke rmqueue_buddy() to retrieve the page directly from the buddy allocator.

### P0107-05

3. If the watermark for the zone has been boosted, then kswapd is woken up to perform indirect reclaim. We go into detail about this in the reclaim chapter. This boosting occurs when migrate type fragmentation occurs (see section 2.8.6) in order to reduce the impact of fragmented page blocks.

### P0107-06

### 2.8.4 rmqueue_buddy()

### P0107-07

### We examine rmqueue_buddy() in Listing 2-61 (eliding statistical updates).

### P0107-08

```text
3699 static __always_inline
3700 struct page *rmqueue_buddy(struct zone *preferred_zone, struct zone *zone,
3701                             unsigned int order, unsigned int alloc_flags,
3702                             int migratetype)
3703 {
```


## PDF 物理页 108

### P0108-01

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

### P0108-02

Here we enter a loop where we either allocate a page from MIGRATE_HIGHATOMIC if ALLOC_HARDER is set via __rmqueue_smallest() or via __rmqueue() if either the former is not the case or it fails. It then updates zone statistics. The loop invokes check_new_pages() which ensures the page returned from the free list is correctly set up as a free page and prints an alert in the kernel ring buffer. This should nearly never loop (typically this would occur if a use-after-free bug had arisen in the kernel).

### P0108-03

### 2.8.5 rmqueue_pcplist()

### P0108-04

### Examining rmqueue_pcplist() as shown in Listing 2-62.

### P0108-05

```text
3777 /* Lock and remove page from the per-cpu list */
3778 static struct page *rmqueue_pcplist(struct zone *preferred_zone,
3779                          struct zone *zone, unsigned int order,
3780                          gfp_t gfp_flags, int migratetype,
3781                          unsigned int alloc_flags)
```

页 106 的表 2-7 在抽取文本中丢失全部标记点，已按 PDF 原页快照恢复五行标志组合与百分比。页 105–108 清单代码跨页，逐段复制。

## PDF 物理页 109

### P0109-01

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

### P0109-02

### The logic is as follows:

### P0109-03

1. Setup PCP lock via pcp_trylock_prepare() (disabling IRQs to avoid reentry), acquiring the PCP lock via pcp_spin_trylock_irqsave().

### P0109-04

2. Retrieve the struct per_cpu_pages object specific to this zone and CPU. If lock cannot be acquired fails, restore IRQs via pcp_trylock_finish() and return NULL.

### P0109-05

3. Divide the ‘free factor’ by 2. This value is used to scale the number of PCP pages that are freed back to ordinary free lists. For each page that


## PDF 物理页 110

### P0110-01

is freed to a PCP list the value is doubled, for each page that is allocated from a PCP list it is halved. As we are allocating here, we halve.

### P0110-02

4. Determine the correct PCP list to retrieve a page from using order_to_pindex() which simply determines the array index of that a PCP list for specific order and migrate type.

### P0110-03

### 5. Actually retrieve the page via __rmqueue_pcplist().

### P0110-04

```text
6. Release the PCP lock via pcp_spin_unlock_irqrestore() and re-enable IRQs
via pcp_trylock_finish().
```

### P0110-05

### 7. Update some statistics if the page was correctly retrieved and return the result.

### P0110-06

### Examining __rmqueue_pcplist() as shown in Listing 2-63.

### P0110-07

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


## PDF 物理页 111

### P0111-01

```text
3770                  list_del(&page->pcp_list);
3771                  pcp->count -= 1 << order;
3772          } while (check_new_pcp(page, order));
3773
3774          return page;
3775 }
Listing 2-63: mm/page_alloc.c: __rmqueue_pcplist()
```

### P0111-02

### The logic of this is as follows:

### P0111-03

1. If the PCP list is empty, refill it using rmqueue_bulk(). We refill based on the per_cpu_pages->batch field, refilling max(⌊batch

### P0111-04

### 2order ⌋, 2) of pages of order equal to specified order. If this fails to allocate pages, we abort and return NULL.

### P0111-05

### 2. Retrieve the first entry from the PCP list, delete it from the list, update the stats.

### P0111-06

3. Check the page via check_new_pcp() if CONFIG_DEBUG_PAGEALLOC is enabled. If it fails, repeat page retrieval. If success, return page.

### P0111-07

### Examining __rmqueue() (out-of-scope CMA logic removed for clarity) as shown in Listing 2-64.

### P0111-08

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

### P0111-09

This is simply a wrapper around __rmqueue_smallest() with fallback page allocation provided via __rmqueue_fallback(). The fallback will try to move pages from a fallback migrate type to the migrate type we require, then retries the operation.

### P0111-10

### 2.8.6 Migrate type fallback

### P0111-11

### Examining __rmqueue_fallback() as shown in Listing 2-65.


## PDF 物理页 112

### P0112-01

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

页 109–110 第 3 条跨页续句；页 111 第 1 条公式被拆成两个源单元，已按 PDF 核对恢复为 `max(⌊batch / 2^order⌋, 2)`。若干编号列表项被误标标题/代码，按 PDF 列表翻译。页 109–112 清单代码跨页逐段保留。

## PDF 物理页 113

### P0113-01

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


## PDF 物理页 114

### P0114-01

If __rmqueue_fallback() is called we have failed to find a page of the required migrate type at or above the required order so we fallback to moving pages from another migrate type to the desired one.

### P0114-02

A page’s migrate type is determined from the page block it belongs to via get_pageblock_migratetype(), however this is only a heuristic as we can ‘steal’ pages from one migrate block for another at a granularity less than this. When a page is freed it will end up returning to a free list associate with migrate type of its page block. If ALLOC_NOFRAGMENT is set then this will not be permitted.

### P0114-03

N O T E Page blocks are aligned sets of physical pages of a specific size. Page block granularity for x86-64 is order 9 or 512 base pages for example.

### P0114-04

The logic is as follows:

### P0114-05

1. If ALLOC_FRAGMENT is set the minimum order (of page to be moved from a fallback migrate type to the one we require) to set is the pageblock order, otherwise set this to the required order.

### P0114-06

2. Iterating from largest allowable order (MAX_ORDER - 1, typically 10) to the minimum order, if find_suitable_fallback() indicates a suitable fallback migrate type can’t be fined, then loop again. If none can be found, returning false indicating that no fallback could be found. This iteration is an approximate means of finding the migrate type with the most free pages.

### P0114-07

3. If find_suitable_fallback() indicated that we cannot steal the whole page block the required migrate type is MIGRATE_MOVABLE and we are considering moving an order larger than required we prefer to move the smallest possible page. Exit the loop and perform the find_smallest branch.

### P0114-08

4. Otherwise, perform the do_steal branch.

### P0114-09

5. The find_smallest branch repeats the top-level iteration only from smallest to largest page size. This is used when we would get less fragmentation than trying to find the migrate type with approximately the most free pages. Once this is complete, we fall through to the do_steal branch.

### P0114-10

6. The do_steal branch invokes steal_suitable_fallback() to perform the actual stealing of pages, updates statistics and returns true to indicate that the steal was successful and __rmqueue() should be retried.

### P0114-11

It’s important to note here that, as discussed in section 2.5, as a result of this stealing mechanism migrate types at the page block level are merely heuristic – we can end up with page blocks containing a mix of different migrate types. This is something we try to avoid by ‘stealing’ the largest possible pages such that we can ideally simply change a page block’s migrate type with no fragmentation.

### P0114-12

However, if we are forced to mix migrate types, we reserve more memory to prevent further fragmentation – we achieve this through zone boosting whenever we encounter this situation. This increases watermarks, thereby causing reclaim to occur sooner.


## PDF 物理页 115

### P0115-01

### The watermark boost is applied by boost_watermark() which is called only in steal_suitable_fallback().

### P0115-02

### Examining find_suitable_fallback() as shown in Listing 2-66.

### P0115-03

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

### P0115-04

### And can_steal_fallback() which it invokes as shown in Listing 2-67.

### P0115-05

```text
2678 /*
2679   * When we are falling back to another migratetype during allocation, try to
2680   * steal extra free pages from the same pageblocks to satisfy further
2681   * allocations, instead of polluting multiple pageblocks.
```


## PDF 物理页 116

### P0116-01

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

### P0116-02

The logic depends on the fallbacks[] array which encodes the primary and secondary fallbacks for each migrate type, as shown in Table 2-8.

### P0116-03

Table 2-8: Migrate type fallbacks

### P0116-04

Migrate type Primary fallback Secondary fallback

### P0116-05

```text
MIGRATE_UNMOVABLE            MIGRATE_RECLAIMABLE          MIGRATE_MOVABLE
MIGRATE_MOVABLE              MIGRATE_RECLAIMABLE          MIGRATE_UNMOVABLE
MIGRATE_RECLAIMABLE          MIGRATE_UNMOVABLE            MIGRATE_MOVABLE
```

### P0116-06

### Note that other migrate types do not have fallbacks. The logic is as follows:

### P0116-07

### 1. If the free list contains no pages, return -1 indicating that no suitable fallback could be found.

### P0116-08

2. Try the primary fallback, checking whether pages exist at the required order and migrate type via free_area_empty(). If not, try the secondary. If both fail, return -1 indicating that no suitable fallback could be found.

### P0116-09

![Vector illustrations or tables on PDF page 116](../images/page-0116-vector-snapshot.png)

页 114 第 1 步原文为 `ALLOC_FRAGMENT`，与前后代码的 `ALLOC_NOFRAGMENT` 不同；译文照录并记待复核。页 116 表 2-8 的三行后备映射按 PDF 核对。代码清单 2-65、2-67 跨页续接，逐段复制。

## PDF 物理页 117

### P0117-01

3. Set the can_steal output parameter to the result of can_steal_fallback(). This checks whether the order is greater than or equal to half of a page block (at which point we can treat the page block as being majority the required migrate type once stolen), or if the allocation is MIGRATE_RECLAIMABLE or MIGRATE_UNMOVABLE we steal regardless rather than mix unmovable pages in movable page blocks. page_group_by_mobility_disabled will also cause a steal to always occur, however this is only relevant to systems with very low memory.

### P0117-02

4. If only_stealable is not set (the case for any page_alloc.c allocation invocation) then we return the chosen migrate type, otherwise we only return it if can_steal has been set.

### P0117-03

### Examining steal_suitable_fallback() as shown in Listing 2-68.

### P0117-04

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


## PDF 物理页 118

### P0118-01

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


## PDF 物理页 119

### P0119-01

```text
2826          return;
2827
2828 single_page:
2829          move_to_free_list(page, zone, current_order, start_type);
2830 }
Listing 2-68: mm/page_alloc.c: steal_suitable_fallback()
```

### P0119-02

Examining the logic:

### P0119-03

1. If the existing page block migrate type is set to MIGRATE_HIGHATOMIC due to race conditions, then do not attempt to steal the whole page block and instead take the single_page branch.

### P0119-04

2. If the required order is equal to or exceeds the page block order then we simply change the migrate type of each page block in range, since for the allocation to be permitted they must all contain only free pages, then we invoke the single_page branch to move the pages to the new migrate type free list.

### P0119-05

3. If neither of the above cases apply and we are able to do so we invoke boost_watermark() to add a watermark boost, then if ALLOC_KSWAPD is set we set the ZONE_BOSTED_WATERMARK bit to ensure kswapd, a kernel process which performs indirect reclaim, is woken up. See Chapter 11 for details.

### P0119-06

4. If we are not permitted to steal the whole page block to the new migrate type, simply skip ahead to the single_page branch.

### P0119-07

5. We are now at the point where we need to steal a block but the page block potentially consists of a mix of allocated and free pages of the old migrate type. Free pages within the page block containing the page are moved using move_freepages_block() (and move_freepages()), being careful not to cross zone boundaries. The number of allocated, but movable pages is assigned to movable_pages. The number of free pages moved is returned and assigned to free_pages.

### P0119-08

6. Next we calculate alike_pages, which is a count of the number of allocated pages within the pageblock are compatible with the desired migrate type:

### P0119-09

- If the target migrate type is movable, the number of pages is simply equal to the number of allocated, movable pages within the page- block, i.e. movable_pages.
- Otherwise if the source page block is MIGRATE_MOVABLE, this is equal to all unmovable pages within the page block.
- Otherwise if neither the source nor the target migrate type is MIGRATE_MOVABLE we consider no pages to be alike. We do this to be conservative as we can’t easily distinguish between different non- movable migrate types.

### P0119-10

7. If no free pages were moved in move_freepages_block() we jump to the single_page branch.

### P0119-11

8. Otherwise, we determine whether to change the page block migrate type to the target by summing free_pages and alike_pages and seeing if


## PDF 物理页 120

### P0120-01

this is equal to or exceeds half the page block size (i.e. if the pages which are alike and the free pages that will have been moved between migrate types dominate the page block). If so we set the page block migratetype via set_pageblock_migratetype().

### P0120-02

### 9. The single_page branch invokes move_to_free_list() to ‘steal’ the page to the target migrate type.

### P0120-03

### Examining __rmqueue_smallest() as shown in Listing 2-69.

### P0120-04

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

### P0120-05

### This functions assumes the zone spinlock is being held and contains the allocation part of the buddy algorithm:

### P0120-06

### 1. Iterate through each order from the target page order to maximum.

### P0120-07

2. Try to obtain a page for the target order and migrate type, using get_page_from_free_area() to obtain the page and del_page_from_free_list() to delete it from the free list.

### P0120-08

3. If successful invoke expand() which, if an order higher than required was allocated, places the unneeded pages back on the appropriate freelists.

页 119 文字写 `ZONE_BOSTED_WATERMARK` 而清单代码为 `ZONE_BOOSTED_WATERMARK`，译文照录并记待复核。页 119–120 第 8 条跨页续句，已续接。清单 2-68 横跨三页、清单 2-69 单页，代码逐字保留。

## PDF 物理页 121

### P0121-01

4. Invoke set_pcppage_migratetype() to set struct page->index to the migrate type for convenience when this page is freed to a PCP list in= future. Additionally we register a trace event for this allocation.

### P0121-02

Examining expand() as shown in Listing 2-70.

### P0121-03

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

### P0121-04

As each page order represents a power of 2 splitting up a higher order page simply consists of dividing a page into two of the order below, placing one of these on the appropriate free list and repeating the process for the other until we end up with the page we want to return and its buddy which is the last we place on a free list.

### P0121-05

This will be invoked with high set to the order that was allocated and low set to the required order and we loop high - low times, placing high - low pages onto freelists. Each loop starts by decrementing high meaning this field specifies the order of the page after splitting. The invocation of set_page_guard() is only relevant if CONFIG_DEBUG_PAGEALLOC is set so for brevity we will disregard it.

### P0121-06

Throughout the iteration the size variable tracks the size, expressed in base pages, of the split pages. We choose to free the latter portion of the split page back to the freelist via add_to_free_list() by referencing &page[size], setting its buddy order correctly using set_buddy_order().


## PDF 物理页 122

### P0122-01

This ultimately leaves a page of the required order at page. Since we are about to remove this from its free list and provide it to a process we do not need to set buddy order.

### P0122-02

The kernel contains a mechanism for reserving a page block’s worth of memory exclusively for high-order atomic allocations (allocations performed where the kernel cannot sleep, e.g. under interrupt context) as shown in Listing 2-71.

### P0122-03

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


## PDF 物理页 123

### P0123-01

This is invoked by get_page_from_freelist() (see listing ??) if the allocation is higher than order-0 and the ALLOC_HARDER flag is set (typically set for atomic allocations under memory pressure.) The page block is only moved to MIGRATE_HIGHATOMIC if migratetype_is_mergeable() which indicates whether a migrate type can have fallbacks.

### P0123-02

The use of this migrate type is covered in more detail in the reclaim chapter. Examining rmqueue_bulk() (With out-of-scope CMA logic removed) as shown in Listing 2-72.

### P0123-03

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


## PDF 物理页 124

### P0124-01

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

### P0124-02

rmqueue_bulk() attempts to remove count pages of order from zone’s migratetype free list with alloc_flags set and adds them to list, returning the number of pages actually allocated.

### P0124-03

The heavy lifting is performed by the previously examined __rmqueue(), with page state being checked by check_pcp_refill() which performs checks to ensure returned pages are valid typically to avoid use-after-free bugs.

### P0124-04

### 2.8.7 New page preparation

### P0124-05

When a page is ready to be returned from the buddy allocator it needs to have some final preparations applied. This is done via prep_new_page() which is called from get_page_from_freelist() and __alloc_pages_bulk(). Examining the code as shown in Listing 2-73.

### P0124-06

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

页 121 原文抽取有 `in= future`，依 PDF 句义译“将来”；页 123 原著清单交叉引用为 `listing ??`，照录并记待复核。页 123–124 清单 2-72 代码跨页，逐段保留。

## PDF 物理页 125

### P0125-01

All pages invoke post_alloc_hook() which performs basic initialisation which always includes:

### P0125-02

```text
• Clear struct page->private via set_page_private().
```

### P0125-03

- Set the ref count to 1 via set_page_refcounted().

### P0125-04

- Zero pages if configured to do so via kernel_init_pages() (e.g. if __GFP_ZERO is set).

### P0125-05

Compound pages also invoke prep_compound_page() which has already been discussed in section 2.1.1.

### P0125-06

## 2.9 Freeing pages

### P0125-07

Pages allocated by the kernel are reference-counted as they can be use by multiple different processes (for instance memory shared between forked process por multiple references to a file mapping). The reference count is stored in the struct page->_refcount field (or equivalently struct folio->_refcount). This field tracks the number of ‘users’ of the page which is ultimately freed once this count reaches zero.

### P0125-08

get_page() or folio_get() increments a page’s reference count and put_page() or folio_put() decrements it (the _refcount field should never be directly referenced).

### P0125-09

put_page_testzero() atomically decrement a page’s reference counter and checks whether it has reached zero. This is used by all publicly exported page free functions.

### P0125-10

Freeing of kernel pages is typically performed by __free_pages(), whether via the slab allocator or directly. Userland pages are freed using folio which invokes release_pages() (see section 7.1 for more details).

### P0125-11

Ultimately all frees end up in one of two places – free_unref_page_commit() if freeing from PCP lists or __free_one_page() otherwise. These comprise the heart of the allocator’s freeing mechanism.

### P0125-12

The logic for freeing pages is simpler than that of allocating them – allocation might incur reclaim or require special handling (for example allocating in an atomic context or with recursive file system locks held) – whereas freeing pages merely consists of deciding where to put them and coalescing them with free buddy pages if possible.

### P0125-13

As the underlying mechanisms are not complicated there is no need to visualise them in diagrammatic form, rather we examine the relevant functions directly.

### P0125-14

There is, however, complexity around how exactly underlying functions are invoked – there are many entry points to the freeing mechanism which take into account that pages being freed may be of order-0 or compound, may be being freed in bulk or not as well as the aforementioned reference counting mechanism. We visualise this in Figure 2-22.

### P0125-15

![Vector illustrations or tables on PDF page 125](../images/page-0125-vector-snapshot.png)


## PDF 物理页 126

### P0126-01

```text
put_page()
__pagevec_release()              folio_put()
If folio_put_testzero()
put_pages_list()             release_pages()               __folio_put()
If put_page_testzero()                      If put_page_testzero()
```

### P0126-02

Pages compound? Page compound?

### P0126-03

no yes yes no

### P0126-04

```text
free_unref_page_list()              __folio_put_large()                  __folio_put_small()
Apply __page_cache_release()             Apply __page_cache_release()
free_page()
destroy_large_folio()                  free_unref_page()
```

### P0126-05

(or couldn’t lock PCP)

### P0126-06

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

### P0126-07

yes

### P0126-08

```text
__free_page()
```

### P0126-09

PCP order?

### P0126-10

no

### P0126-11

```text
__free_pages_ok()
Acquire zone->lock
__free_one_page()
free_pcppages_bulk()
Acquire zone->lock
```

### P0126-12

# Figure 2-22: Freeing physical pages

### P0126-13

# Note that:

### P0126-14

# - Denotes functions that are exported.

### P0126-15

# - Denotes the key functions which all others ultimately arrive at.

### P0126-16

The two key functions for freeing pages are free_unref_page_commit() and __free_one_page(), with the former freeing a page to the PCP lists and the latter freeing a page to the underlying free lists. Let’s examine free_unref_page_commit() first as shown in Listing 2-74.

### P0126-17

```text
3435 static void free_unref_page_commit(struct zone *zone, struct per_cpu_pages *
pcp,
3436                                     struct page *page, int migratetype,
3437                                     unsigned int order)
3438 {
3439          int high;
3440          int pindex;
```

### P0126-18

![Vector illustrations or tables on PDF page 126](../images/page-0126-vector-snapshot.png)


## PDF 物理页 127

### P0127-01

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

### P0127-02

The initial part of the code is straightforward – we determine which PCP list to place the page on, place it there and update stats. The only complexity that arises here is in determining when to free or pages from the PCP lists to the underlying free lists.

### P0127-03

We determine when to flush PCP pages to free lists via nr_pcp_high(). This calculates the effective high watermark of the current CPU’s PCP free pages.

### P0127-04

When we have determined that PCP pages need to be flushed back to free lists, we do so via free_pcppages_bulk() which determines how many pages we free via nr_pcp_free().

### P0127-05

We set the free_high variable if the PCP free_factor is set, the page is compound and the page order is such that it is eligible to be present on PCP lists. While you might think this wouldn’t be necessary in a function specifically designed for PCP page freeing, huge pages can also be present on PCP lists if transparent huge pages are enabled.

### P0127-06

### We examine nr_pcp_high() in Listing 2-75.

### P0127-07

```text
3417 static int nr_pcp_high(struct per_cpu_pages *pcp, struct zone *zone,
3418                         bool free_high)
3419 {
3420          int high = READ_ONCE(pcp->high);
3421
```


## PDF 物理页 128

### P0128-01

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

### P0128-02

We can see that, if no PCP high watermark is set (which should only be the case in early kernel stages) or free_high is set, we indicate that flushing of PCP lists should go ahead no matter what.

### P0128-03

As the comment in listing 2-74 indicates, free_high is set in cases where an allocation has been performed from a PCP list without a subsequent free and the page is higher order. This is because higher order pages on PCP lists are rather prone to causing fragmentation (higher order pages can always be broken down into lower order ones, the reverse is not so). You’ll note that the memory management subsystem contains a great many heuristics. These are the results of optimisations based on real world experience.

### P0128-04

Next, if reclaim is not indicated within the zone, we simply use the PCP list’s designated high watermark level. If it is, then we select whichever is the smaller of the batch size multiplied by 4 or the high water mark (typically the former is considerably smaller). This is, again, a carefully tuned heuristic.

### P0128-05

We can see that the PCP pages act as a per-core cache where pages are preferentially allocated from and freed to. By doing so we avoid expensive zone locks and thus improve performance of allocating and freeing memory.

### P0128-06

Examining nr_pcp_free() as shown in Listing 2-76.

### P0128-07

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

页 125 的首个列表项被误标代码；页 126 图 2-22 的箭头与条件按 PDF 快照恢复并保留原图。页 128 原著称 `free_high` 在“从 PCP 分配且随后未释放”时设置，但清单 2-74 的 `free_high` 在释放路径按 `pcp->free_factor && order` 计算；疑似表述矛盾，译文照录待复核。

## PDF 物理页 129

### P0129-01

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

### P0129-02

In line with its affect on nr_pcp_high(), if free_high is set we clear all PCP pages rather than a batch. Also, if the PCP is disabled or we are in the boot phase, we free a page a time.

### P0129-03

In most cases however, we observe the following process:

### P0129-04

- Set bounds: min_nr_free set to the batch size and max_nr_free set to the PCP high watermark value minus a batch. This means we always free at least a batch, but always leave at least one batch size of pages on the PCP.

### P0129-05

- Multiply the batch size by 2free_factor and increase free_factor if this in- crease does not exceed the maximum permissible number of pages to drain. As discussed in section 2.7.3, this is a heuristic which ensures that pages stored on PCP lists are proportionate to pages allocated from them, exponentially increasing the number of pages drained back to free lists if intervening allocations do not occur.

### P0129-06

- Finally, we clamp the number of pages to drain to a range within min_nr_free to max_nr_free.

### P0129-07

free_pcppages_bulk(), as the name suggests, frees a number of PCP pages in bulk as shown in Listing 2-77.

### P0129-08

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


## PDF 物理页 130

### P0130-01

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

### P0130-02

### This initially:

### P0130-03

### - Performs a sanity check to ensure that we only attempt to free as many pages as are available.

### P0130-04

- Decrements the pindex by one (the index into the PCP list determined by order and migrate type) in order that the inner loop which initially in- crements this causes the freed page’s order/migrate type to be drained first.

### P0130-05

### - Acquires a zone lock around the inner loop.

### P0130-06

- Determines whether the zone contains any MIGRATE_ISOLATE pageblocks via has_isolate_pageblock() which checks the zone’s nr_isolate_pageblock counter to do so.

### P0130-07

Before invoking the inner loop until count has reached zero (this counts the name of base pages to be drained) as shown in Listing 2-78.

### P0130-08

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


## PDF 物理页 131

### P0131-01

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

### P0131-02

### Examining the logic:

### P0131-03

- As the comment suggests, we begin by traversing PCP lists in a round- robin fashion, beginning with the order and migrate type of the page being freed. Since PCP lists are laid out by migrate type for each order, this means we free pages of each migrate type in order from unmovable, movable, and reclaimable at each increasing order until we wrap around to the lowest order and migrate type.

### P0131-04

- We take the last page in the PCP list and use get_pcppage_migratetype() to retrieve its migrate type. This was placed in the index field of the PCP page’s struct page to optimise lookup.

### P0131-05

- The page is deleted from the PCP free list and stats are updated. bulkfree_pcp_prepare() is invoked which in turn calls check_free_page() (more if CONFIG_DEBUG_VM is set) to ensure the page is as expected.


## PDF 物理页 132

### P0132-01

- If there are isolated pageblocks within the zone, the PCP page might have been isolated since being freed so to be safe we retrieve the page block designated migrate type in this instance.

### P0132-02

- Finally, we invoke __free_one_page() to perform the heavy lifting of actu- ally freeing the pages. This function assumes a zone lock is held.

### P0132-03

#### 2.9.0.1 FPI flags Free Page Internal (FPI) flags adjust page free behaviour.

### P0132-04

Examining the signature of __free_one_page() as shown in Listing 2-79.

### P0132-05

```text
1102 static inline void __free_one_page(struct page *page,
1103                  unsigned long pfn,
1104                  struct zone *zone, unsigned int order,
1105                  int migratetype, fpi_t fpi_flags)
Listing 2-79: mm/page_alloc.c: __free_one_page() signature
```

### P0132-06

We can see that there is a fpi_flags parameter of type fpi_t. This declares flags which impact page free behaviour:

### P0132-07

- FPI_NONE – No impact on freeing behaviour.

### P0132-08

- FPI_SKIP_REPORT_NOTIFY – This interacts with the free page reporting mecha- nism to indicate that no such report should be generated for this page.

### P0132-09

- FPI_TO_TAIL – Forces pages to be freed to the back of the relevant free list. This is an optimisation used in specific instances where shuffling pages (the usual behaviour) is known to be unnecessary or inappropriate.

### P0132-10

- FPI_SKIP_KASAN_POISON – The linux kernel address sanitiser (KASAN) is a mechanism that is intended to catch errors in dynamic memory alloca- tion. One part of its operation is to ‘poison’, i.e. uniquely mark unused pages with a recognisable pattern that can be detected and highlighted as a use-after-free. This flag causes this not to be done for pages where this is not appropriate.

### P0132-11

These flags all specify bits in a bit field so they can be combined as needed.

### P0132-12

### 2.9.1 __free_one_page()

### P0132-13

Examining the top-level logic of __free_one_page() as shown in Listing 2-80.

### P0132-14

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

页 129 `2free_factor` 是 PDF 上标 2^free_factor，译文按代码移位关系恢复；页 130 原文 “counts the name of base pages” 疑为 number，译文按上下文译“统计基本页数”，待复核。页 130–131 清单 2-78 跨页续接，代码确定性复制。

## PDF 物理页 133

### P0133-01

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

### P0133-02

### The code performs the following steps:

### P0133-03

### 1. Initial setup and sanity checks.

### P0133-04

2. Merge loop – This is the part of the code that implements the coalescing part of the buddy allocator, i.e. checking whether the page’s buddy is free, if so coalescing into an order-order + 1 page and looping round and trying to coalesce that block. This is why the loop iterates up to but not including the maximum allowed order of MAX_ORDER - 1, since each iteration may result in coalescing to a order + 1 page.

### P0133-05

### 3. Add page to free list – Finally the logic adds the page to the appropriate free list.

### P0133-06

Note that the code refers to compaction via struct capture_control, however this is out of scope for this chapter, see the chapter on compaction and migration for more on this.

### P0133-07

### Examining the __free_one_page() merge loop as shown in Listing 2-81.

### P0133-08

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


## PDF 物理页 134

### P0134-01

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

### P0134-02

This code is invoked while order < MAX_ORDER - 1. Examining the logic (noting that, again, we defer discussion of compaction code to the relevant chapter):

### P0134-03

1. Find buddy page – This is the key step in the merging process – we need to determine if there is a page we can coalesce this one with via find_buddy_page_pfn() (this makes use of the buddy allocator algorithm described in section 2.7.1 and the previous chapter). If no such page exists we exit the loop as no further coalescing is possible.

### P0134-04

2. Check if cross a page block boundary – If we are page block order or above then we are merging pages across two page blocks. As we heuristically assign migrate type by page block, we need to check to ensure that the buddy’s migrate type is mergeable with the page we are coalescing


## PDF 物理页 135

### P0135-01

it into (ultimately we will place the coalesced page on a free list of the original page’s migrate type). We do this via migratetype_is_mergeable().

### P0135-02

3. Remove the buddy page from its free list – Finally we remove the buddy page from its free list, then update the PFN, page and order accordingly before looping to see if we can coalesce again.

### P0135-03

Finally after any coalescing has taken place we add our newly merged page to the appropriate free list as shown in Listing 2-82.

### P0135-04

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

### P0135-05

Other than free page reporting (out of scope for this book), the only complexity here is the decision of whether to add a page to the head or the tail of the free list. If FPI_TO_TAIL is set the algorithmic mechanism is overridden, otherwise we start by determining if a memory shuffle need occur via is_shuffle_order(). This is only applicable for order-10 pages and only if CONFIG_SHUFFLE_PAGE_ALLOCATOR is set (this is a feature that is designed to make the page allocator more efficient in the presence of a directmapping memory-side-cache. This topic is out of scope for the book). If so, shuffle_pick_tail() is called to randomly select whether to place to page on the tail of the free list or not.

### P0135-06

Under ordinary circumstances whether to place the page on the tail of the free list is determined by buddy_merge_likely(). As the name suggests this determines whether pages are likely to be merged soon. If they are, it is a good idea to put the page on the tail of the list so it doesn’t get allocated soon (and thus made unavailable for merging).

### P0135-07

After choosing where to put the page, add_to_free_list() or add_to_free_list_tail() is called as appropriate.

### P0135-08

Examining buddy_merge_likely() as shown in Listing 2-83.


## PDF 物理页 136

### P0136-01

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

### P0136-02

The key thing to note here is that we are examining pages at order + 1 which might be merged into a page of order + 2 (if pages of order order were mergeable to order + 1 we would have already merged them).

### P0136-03

In effect we are checking whether, should this page’s buddy get freed, would that result in a merge to order + 2? We achieve this by simply invoking find_buddy_page_pfn() for order + 1 to see if its buddy is available.


## PDF 物理页 137

### P0137-01

[原文提取异常，第137页]

页 137 已以 PDF 文字层和视觉页核对：仅有版权运行页眉，无书籍正文；`P0137-01` 是提取器异常占位，译文只保留隐藏标记，不生成可见正文。页 134–135 合并步骤跨页续句。
