<!-- page: 640 -->

<!-- src: P0640-01..P0640-02; chapter number and split title combined from PDF -->
# 第 9 章 页缓存

<!-- src: P0640-03 -->
默认情况下，Linux 中对文件的所有访问都会经过一个位于用户空间与底层磁盘之间的透明缓存，称为页缓存。由于访问内存远快于访问磁盘，这能显著提升文件读取与写入的性能。本章将详细考察它的工作方式。

<!-- src: P0640-04 -->
访问永久存储中的数据明显慢于访问内存中的数据（或许某些类似内存的特定存储系统，以及本书尚未预见的其他系统除外）：访问 SSD 上的数据慢四倍以上，访问传统硬盘上的数据则慢八十倍以上。

<!-- src: P0640-05 -->
因此，将这些数据缓存并尽可能长时间地保留是合理的做法。这就是所谓的“页缓存”。除明确要求绕过页缓存的文件访问外（例如直接 I/O 或直接访问 DAX；两者均不属于本书讨论范围），所有文件访问都会从该缓存取得数据并把数据放入其中，而不是直接访问底层存储。

<!-- src: P0640-06 -->
页缓存也简化了内核对文件的处理：任何需要从磁盘读取数据或向磁盘写入数据的操作，都要有缓冲区保存数据；页缓存提供了这个缓冲区。

<!-- page: 641 -->

<!-- src: P0641-01 -->
因此，从文件读取数据，就变成先在页缓存中查找；若数据不在缓存中，再执行所需 I/O 将其放入缓存，同时让提出请求的进程休眠。

<!-- src: P0641-02 -->
有关通过 `read()` 和内存映射缺页异常从页缓存读取数据的详细过程，分别参见下面的 9.3 节和 9.4 节。

<!-- src: P0641-03 -->
向文件写入则更复杂。不过，内存管理单元（MMU）的硬件支持使处理更容易：我们可以将页映射为只读，使写入时产生缺页异常（见 6.9 节），借此通知文件系统某个文件即将被写入；这一过程称为脏页跟踪。

<!-- src: P0641-04 -->
称其为“脏页跟踪”，是因为数据被修改过的页称为脏页（一般的脏页跟踪见 10.1 节，缺页异常驱动的脏页跟踪见 10.12 节）。

<!-- src: P0641-05 -->
这些“脏”数据会通过称为回写的过程同步到磁盘。回写既可以直接触发（例如通过 `fsync()`、`msync()` 或 `munmap()`），也可以由内核后台任务间接触发；后者按系统配置定期将数据写回磁盘（后文将考察具体做法）。回写细节将在专门的一章讨论。

<!-- src: P0641-06 -->
数据同步到磁盘后，相关页再次映射为只读，此时便称为干净页。实现方式是利用反向映射（见第 7 章）找出哪些映射引用这些内存页，再更新所有这些映射。

<!-- src: P0641-07; NOTE -->
**注意**：由 RAM 支撑的文件系统（如 tmpfs）或抽象文件系统（如 hugetlbfs），其页缓存条目构成了它们的全部状态，自然不需要脏页跟踪。从理论上说，凭借 VFS 的灵活性，实际向永久介质写入数据的文件系统也可以不把脏页跟踪用作回写跟踪机制；不过，这样做并不明智。

<!-- src: P0641-08 -->
上面只是简要提及回写。由于它涉及的内容很多，这里将讨论留给专门介绍回写的章节。

<!-- src: P0641-09 -->
关于页缓存，马上会想到几个问题：它存放在哪里？如何记账？怎样访问和更新？

<!-- src: P0641-10 -->
我们将逐一回答这些问题。不过，要作出有意义的回答，必须先退一步考察提供通用内核文件抽象的虚拟文件系统（VFS）。

<!-- src: P0641-11 -->
## 9.1 虚拟文件系统（VFS）

<!-- src: P0641-12 -->
内核通过名为虚拟文件系统（VFS）的接口抽象不同文件系统，从而支持种类繁多的文件系统。理解 VFS 的工作方式，是理解页缓存工作方式的关键。

<!-- src: P0641-13 -->
VFS 和整个文件系统领域是个广泛的话题，因此这里先简要概述基础知识，再聚焦页缓存的具体细节。

<!-- src: P0641-14a; paragraph continues on next physical page -->
Linux 文件系统中，与任何文件关联的关键实体是 inode。它是包含文件元数据的对象（注意，

<!-- page: 642 -->

<!-- src: P0641-14b; continuation of previous paragraph -->
在 Linux 中，目录被视为一种特殊文件），由内核数据类型 `struct inode` 描述。

<!-- src: P0642-01; NOTE -->
**注意**：对于 inode 中“i”的含义存在争论，但人们普遍认为它是“index”的缩写。

<!-- src: P0642-02 -->
每个文件和目录都由一个 inode 描述，并通过 inode 编号索引（可以在 shell 中运行 `ls -i` 查看这些编号）。编号保存在 `struct inode->i_ino` 中。

<!-- src: P0642-03 -->
用户态进程通常不直接与 inode 交互，而是使用打开文件时由 `open()` 获得的文件描述符（fd）。内核用一个 `struct file` 对象跟踪进程打开的每个文件：该对象通过 `f_inode` 字段引用已打开的 inode，通过 `f_pos` 记录文件中的当前位置，通过 `f_mode` 记录文件的打开模式，另外还保存文件路径及其他元数据。

<!-- src: P0642-04; NOTE -->
**注意**：打开文件的过程当然可能由 `fopen()` 或其他库函数封装，但其底层仍是同一个 `open` 系统调用。

<!-- src: P0642-05 -->
因此，多个 `struct file` 对象可能同时引用同一个底层文件；每个对象表示该文件的一次映射。

<!-- src: P0642-06 -->
页缓存中的每个对象都由一个 `struct address_space` 对象唯一描述。每个文件后备的 `struct folio`（以及 `struct page`）通过自身的 `mapping` 字段引用它；`struct inode` 通过 `i_mapping` 字段引用它；`struct file` 则通过 `f_mapping` 字段引用它。

<!-- src: P0642-07; NOTE -->
**注意**：从内存管理子系统的角度看，对于文件或其他可缓存实体，`struct address_space` 是最重要的元数据；它代表页缓存中的一个条目。

<!-- src: P0642-08 -->
每个已挂载文件系统实例的核心元数据由一个超级块对象 `struct super_block` 描述；其下所有 inode 都保存在 `s_inodes` 链表中。

<!-- src: P0642-09 -->
上述每类对象都有相关的定制函数，使文件系统能够提供自己的特定功能：

<!-- src: P0642-10 -->
- `struct inode->i_op` 在 `struct inode_operations` 对象中指定文件系统提供的 inode 操作函数。通常在新 inode 首次初始化时设置。

<!-- src: P0642-11 -->
- `struct file->f_op` 在 `struct file_operations` 对象中指定文件系统提供的文件操作函数。打开文件时，`do_dentry_open()` 从该 inode 的 `struct inode->i_fop` 字段取得它。`i_fop` 通常在 inode 或超级块初始化时设置。

<!-- src: P0642-12 -->
- `struct address_space->a_ops` 在 `struct address_space_operations` 对象中指定文件系统提供的地址空间操作函数。与 `struct inode->i_op` 一样，它通常在 inode 初始化时设置。

<!-- page: 643 -->

<!-- src: P0643-01 -->
- `struct super_block->s_op` 在 `struct super_operations` 对象中指定文件系统提供的超级块操作函数。它在超级块初始化时设置。

<!-- src: P0643-02 -->
- 当 VMA 描述的区域被映射到内存时，`struct vm_area_struct->vm_ops` 指定文件系统提供的 VMA 操作函数。这些回调封装在 `struct vm_operations_struct` 类型中。首次映射该 VMA 时，调用 `struct file_operations->mmap` 回调并设置这一字段。

<!-- src: P0643-03 -->
我们将详细考察与页缓存相关的操作。图 9-1 展示整个 VFS 对象体系之间的关系。

<!-- src: P0643-04; figure checked against PDF snapshot -->
图中，`struct task_struct` 的 `mm` 指向 `struct mm_struct`，其 `files` 指向 `struct files_struct`；后者的 `fdt` 指向 `struct fdtable`，文件描述符 `fd` 对应 `struct file`。`struct mm_struct` 的 `mmap` 指向 `struct vm_area_struct`；若文件被映射，该 VMA 的 `vm_file` 指向 `struct file`。`struct file` 的 `f_inode` 指向 `struct inode`，其 `f_mapping` 指向 `struct address_space`。`struct inode` 的 `i_sb` 指向 `struct super_block`，其 `i_mapping` 也指向 `struct address_space`；超级块的 `s_inodes` 连接 inode，`super_blocks` 连接超级块。`struct address_space` 的 `host` 指回 inode，`i_pages` 保存从 `index = 0` 到最后一页的 `struct page`；各页的 `mapping` 指回 `struct address_space`。省略的中间页以原图中的省略号表示，具体连线和层次见原页快照。

<!-- src: P0643-05 -->
图 9-1：虚拟文件系统（VFS）的核心对象

![PDF 物理页 643 的图 9-1 原页快照](../images/page-0643-vector-snapshot.png)

<!-- page: 644 -->

<!-- src: P0644-01 -->
这一切的基础是核心对象 `struct address_space`：它定义一个可映射的页缓存条目，也就是一个能够存在于页缓存中的对象，通常是文件。

<!-- src: P0644-02 -->
`struct address_space` 这个“mapping”来自哪里？它指向 `struct inode->i_data` 字段，在 inode 和映射对象完成初始化后，由 `inode_init_always()` 设置。`inode_init_always()` 通过 `alloc_inode()` 调用，而文件系统在建立 inode 时会调用 `alloc_inode()`。

<!-- src: P0644-03 -->
## 9.2 简要插叙：可扩展数组（xarray）

<!-- src: P0644-04 -->
页缓存使用的一种基础数据结构是 xarray（eXtensible array，可扩展数组），因此值得详细考察。xarray 旨在实现具备以下性质的数据结构：

<!-- src: P0644-05 -->
- 将机器字大小的索引映射到指针或数值，同时在遍历相邻条目时保持空间效率和缓存效率。对于现代 CPU 的缓存，访问某个地址紧邻之前或之后的内存，远比沿双向链表等结构中的任意指针访问更容易。

<!-- src: P0644-06 -->
- 添加或移除新元素时，能够高效扩张和收缩。

<!-- src: P0644-07 -->
- 通过 RCU 机制执行无锁读取。

<!-- src: P0644-08 -->
- 对需要加锁的写操作自动执行加锁。

<!-- src: P0644-09 -->
- 能够将一段键范围映射到单个值。

<!-- src: P0644-10 -->
- 允许为元素设置“标记”，随后能够单独且高效地遍历具有该标记的元素，从而快速对元素分类。

<!-- src: P0644-11; NOTE; source expands RCU as Read-Create-Update -->
**注意**：读—创建—更新（Read-Create-Update，RCU）是一种加锁机制，允许使用者在读取数据时无需获取锁，也无需执行内存栅栏或原子操作。它通过将写入推迟到不会发生读取的“宽限期”来实现这一点。对于以读取为主的数据结构，使用 RCU 可显著提高性能。

<!-- src: P0644-12 -->
再看其他选择：动态数组面对任意键时空间效率很差；哈希表虽有空间效率，缓存性能却不佳，红黑树也一样；B 树必须存储键值对，因此空间效率不高；现有的内核基数树实现则在最坏情况下空间和时间效率都很差（某个不幸的索引可能使树的深度大幅增加）。

<!-- src: P0644-13 -->
xarray 能保存两类数据：指针（必须按 4 字节对齐，稍后会解释原因）和能够放进指针中的有符号正数值（即从零到 `LONG_MAX`，含两端）。

<!-- src: P0644-14 -->
xarray 由一个轻量级的 `struct xarray` 对象表示（页缓存中这一类型的主要使用者是 `struct address_space->i_pages`），如清单 9-1 所示。

<!-- page: 645 -->

<!-- src: P0645-01; Listing 9-1; exact source code -->
```text
280  /**
281   * struct xarray - The anchor of the XArray.
282   * @xa_lock: Lock that protects the contents of the XArray.
283   *
284   * To use the xarray, define it statically or embed it in your data structure.
285   * It is a very small data structure, so it does not usually make sense to
286   * allocate it separately and keep a pointer to it in your data structure.
287   *
288   * You may use the xa_lock to protect your own data structures as well.
289   */
290  /*
291   * If all of the entries in the array are NULL, @xa_head is a NULL pointer.
292   * If the only non-NULL entry in the array is at index 0, @xa_head is that
293   * entry.  If any other entry in the array is non-NULL, @xa_head points
294   * to an @xa_node.
295   */
296  struct xarray {
297          spinlock_t      xa_lock;
298  /* private: The rest of the data structure is not to be used directly. */
299          gfp_t           xa_flags;
300          void __rcu *    xa_head;
301  };
```

<!-- src: P0645-02 -->
清单 9-1：`include/linux/xarray.h`：`struct xarray`

<!-- src: P0645-03 -->
该结构包含：用于保护无法仅凭 RCU 完成的操作的自旋锁 `xa_lock`；可指定 xarray 标志的 `xa_flags`；以及 xarray 树的根 `xa_head`。后两个字段是私有的，不应由 xarray 代码之外的部分使用。

<!-- src: P0645-04; extractor misclassified prose as heading -->
通过清单 9-2 的 `XARRAY_INIT()`，可以看到新分配的 xarray 对象是什么样子。

<!-- src: P0645-05; Listing 9-2; exact source code -->
```text
303  #define XARRAY_INIT(name, flags) {                              \
304          .xa_lock = __SPIN_LOCK_UNLOCKED(name.xa_lock),          \
305          .xa_flags = flags,                                      \
306          .xa_head = NULL,                                        \
307  }
```

<!-- src: P0645-06 -->
清单 9-2：`include/linux/xarray.h`：`XARRAY_INIT()`

<!-- src: P0645-07 -->
如清单 9-1 的注释所述，`NULL` 条目表示整个数组为空；若数组只有索引 0 处一个条目，该条目就直接保存在 `xa_head` 中。

<!-- src: P0645-08; extractor misclassified prose as heading -->
xarray 的元素可以是什么值？清单 9-3 中 `BITS_PER_XA_VALUE` 的注释对此作了说明。

<!-- src: P0645-09; Listing 9-3 begins; exact source code -->
```text
23  /*
24   * The bottom two bits of the entry determine how the XArray interprets
25   * the contents:
```

<!-- page: 646 -->

<!-- src: P0646-01; Listing 9-3 continued; exact source code -->
```text
26   *
27   * 00: Pointer entry
28   * 10: Internal entry
29   * x1: Value entry or tagged pointer
30   *
31   * Attempting to store internal entries in the XArray is a bug.
32   *
33   * Most internal entries are pointers to the next node in the tree.
34   * The following internal entries have a special meaning:
35   *
36   * 0-62: Sibling entries
37   * 256: Retry entry
38   * 257: Zero entry
39   *
40   * Errors are also represented as internal entries, but use the negative
41   * space (-4094 to -2).  They're never stored in the slots array; only
42   * returned by the normal API.
43   */
44
45  #define BITS_PER_XA_VALUE       (BITS_PER_LONG - 1)
```

<!-- src: P0646-02 -->
清单 9-3：`include/linux/xarray.h`：`BITS_PER_XA_VALUE()`

<!-- src: P0646-03 -->
这解释了为何 xarray 引用的指针必须按 4 字节对齐：要留出指针类型中最低两位，用于这些标识。

<!-- src: P0646-04 -->
这也解释了为何 xarray 中保存的整数值必须为正且不大于 `LONG_MAX`：需要腾出一个位来标明它们是数值条目。

<!-- src: P0646-05 -->
xarray API 的使用者除非遇到错误，否则不应碰到内部条目，因此只需通过 `xa_is_value()` 判断某条目是否为数值，如清单 9-4 所示。

<!-- src: P0646-06; Listing 9-4; exact source code -->
```text
72  /**
73   * xa_is_value() - Determine if an entry is a value.
74   * @entry: XArray entry.
75   *
76   * Context: Any context.
77   * Return: True if the entry is a value, false if it is a pointer.
78   */
79  static inline bool xa_is_value(const void *entry)
80  {
81          return (unsigned long)entry & 1;
82  }
```

<!-- src: P0646-07 -->
清单 9-4：`include/linux/xarray.h`：`xa_is_value()`

<!-- src: P0646-08; extractor misclassified prose as heading -->
之后可通过 `xa_to_value()` 从数值条目中提取数值，如清单 9-5 所示。

<!-- src: P0646-09; Listing 9-5 begins; exact source code -->
```text
60  /**
```

<!-- page: 647 -->

<!-- src: P0647-01; Listing 9-5 continued; exact source code -->
```text
61   * xa_to_value() - Get value stored in an XArray entry.
62   * @entry: XArray entry.
63   *
64   * Context: Any context.
65   * Return: The value stored in the XArray entry.
66   */
67  static inline unsigned long xa_to_value(const void *entry)
68  {
69          return (unsigned long)entry >> 1;
70  }
```

<!-- src: P0647-02 -->
清单 9-5：`include/linux/xarray.h`：`xa_to_value()`

<!-- src: P0647-03; extractor misclassified prose as heading -->
反过来，可用 `xa_mk_value()` 创建这样的条目，如清单 9-6 所示。

<!-- src: P0647-04; Listing 9-6; exact source code -->
```text
47  /**
48   * xa_mk_value() - Create an XArray entry from an integer.
49   * @v: Value to store in XArray.
50   *
51   * Context: Any context.
52   * Return: An entry suitable for storing in the XArray.
53   */
54  static inline void *xa_mk_value(unsigned long v)
55  {
56          WARN_ON((long)v < 0);
57          return (void *)((v << 1) | 1);
58  }
```

<!-- src: P0647-05 -->
清单 9-6：`include/linux/xarray.h`：`xa_mk_value()`

<!-- src: P0647-06 -->
不过，xarray 的内部实现当然必须引用内部条目。可以用 `xa_is_internal()` 判断某条目是否属于内部条目，如清单 9-7 所示。

<!-- src: P0647-07; Listing 9-7; exact source code -->
```text
162  /*
163   * xa_is_internal() - Is the entry an internal entry?
164   * @entry: XArray entry.
165   *
166   * Context: Any context.
167   * Return: %true if the entry is an internal entry.
168   */
169  static inline bool xa_is_internal(const void *entry)
170  {
171          return ((unsigned long)entry & 3) == 2;
172  }
```

<!-- src: P0647-08 -->
清单 9-7：`include/linux/xarray.h`：`xa_is_internal()`

<!-- src: P0647-09; extractor misclassified prose as heading -->
再用 `xa_to_internal()` 提取其值，如清单 9-8 所示。

<!-- src: P0647-10; Listing 9-8 begins; exact source code -->
```text
150  /*
```

<!-- page: 648 -->

<!-- src: P0648-01; Listing 9-8 continued; exact source code -->
```text
151   * xa_to_internal() - Extract the value from an internal entry.
152   * @entry: XArray entry.
153   *
154   * Context: Any context.
155   * Return: The value which was stored in the internal entry.
156   */
157  static inline unsigned long xa_to_internal(const void *entry)
158  {
159          return (unsigned long)entry >> 2;
160  }
```

<!-- src: P0648-02 -->
清单 9-8：`include/linux/xarray.h`：`xa_to_internal()`

<!-- src: P0648-03; extractor misclassified prose as heading -->
最后，可用 `xa_mk_internal()` 创建这样的值，如清单 9-9 所示。

<!-- src: P0648-04; Listing 9-9; exact source code -->
```text
132  /*
133   * xa_mk_internal() - Create an internal entry.
134   * @v: Value to turn into an internal entry.
135   *
136   * Internal entries are used for a number of purposes.  Entries 0-255 are
137   * used for sibling entries (only 0-62 are used by the current code).  256
138   * is used for the retry entry.  257 is used for the reserved / zero entry.
139   * Negative internal entries are used to represent errnos.  Node pointers
140   * are also tagged as internal entries in some situations.
141   *
142   * Context: Any context.
143   * Return: An XArray internal entry corresponding to this value.
144   */
145  static inline void *xa_mk_internal(unsigned long v)
146  {
147          return (void *)((v << 2) | 2);
148  }
```

<!-- src: P0648-05 -->
清单 9-9：`include/linux/xarray.h`：`xa_mk_internal()`

<!-- src: P0648-06 -->
由于内核指针不可能合理地落在虚拟地址空间开头或末尾的 4 KiB 中，因此可以用这些地址表示特殊值。

<!-- src: P0648-07 -->
虚拟地址空间最高端的部分可用于存储错误：错误编码为负整数，最大可达 `-4095`（即 `-MAX_ERRNO`）。

<!-- src: P0648-08 -->
这样一来，就能把负错误值编码为内部条目并返回给调用方。使用者可通过 `xa_is_err()` 检查是否为错误，如清单 9-10 所示。

<!-- src: P0648-09; Listing 9-10 begins; exact source code -->
```text
190  /**
191   * xa_is_err() - Report whether an XArray operation returned an error
192   * @entry: Result from calling an XArray function
193   *
194   * If an XArray operation cannot complete an operation, it will return
```

<!-- page: 649 -->

<!-- src: P0649-01; Listing 9-10 continued; exact source code -->
```text
195   * a special value indicating an error.  This function tells you
196   * whether an error occurred; xa_err() tells you which error occurred.
197   *
198   * Context: Any context.
199   * Return: %true if the entry indicates an error.
200   */
201  static inline bool xa_is_err(const void *entry)
202  {
203          return unlikely(xa_is_internal(entry) &&
204                          entry >= xa_mk_internal(-MAX_ERRNO));
205  }
```

<!-- src: P0649-02 -->
清单 9-10：`include/linux/xarray.h`：`xa_is_err()`

<!-- src: P0649-03; extractor misclassified prose as heading -->
可以用 `xa_err()` 提取这些错误值，如清单 9-11 所示。

<!-- src: P0649-04; Listing 9-11; exact source code -->
```text
207  /**
208   * xa_err() - Turn an XArray result into an errno.
209   * @entry: Result from calling an XArray function.
210   *
211   * If an XArray operation cannot complete an operation, it will return
212   * a special pointer value which encodes an errno.  This function extracts
213   * the errno from the pointer value, or returns 0 if the pointer does not
214   * represent an errno.
215   *
216   * Context: Any context.
217   * Return: A negative errno or 0.
218   */
219  static inline int xa_err(void *entry)
220  {
221          /* xa_to_internal() would not do sign extension. */
222          if (xa_is_err(entry))
223                  return (long)entry >> 2;
224          return 0;
225  }
```

<!-- src: P0649-05 -->
清单 9-11：`include/linux/xarray.h`：`xa_err()`

<!-- src: P0649-06 -->
内部条目通常提供指向 `struct xa_node` 对象的指针；这些对象组成一棵树。xarray 节点由 `struct xa_node` 类型描述，可以通过 `xa_is_node()` 检查条目是否为节点，如清单 9-12 所示。

<!-- src: P0649-07; Listing 9-12; exact source code -->
```text
1239 /* Private */
1240 static inline bool xa_is_node(const void *entry)
1241 {
1242          return xa_is_internal(entry) && (unsigned long)entry > 4096;
1243 }
```

<!-- src: P0649-08 -->
清单 9-12：`include/linux/xarray.h`：`xa_is_node()`

<!-- src: P0649-09; extractor misclassified prose as heading -->
可通过 `xa_to_node()` 将它转换为 `struct xa_node`，如清单 9-13 所示。

<!-- page: 650 -->

<!-- src: P0650-01; Listing 9-13; exact source code -->
```text
1233 /* Private */
1234 static inline struct xa_node *xa_to_node(const void *entry)
1235 {
1236          return (struct xa_node *)((unsigned long)entry - 2);
1237 }
```

<!-- src: P0650-02 -->
清单 9-13：`include/linux/xarray.h`：`xa_to_node()`

<!-- src: P0650-03 -->
可通过 `xa_mk_node()` 构造它，如清单 9-14 所示。

<!-- src: P0650-04; Listing 9-14; exact source code -->
```text
1227 /* Private */
1228 static inline void *xa_mk_node(const struct xa_node *node)
1229 {
1230          return (void *)((unsigned long)node | 2);
1231 }
```

<!-- src: P0650-05 -->
清单 9-14：`include/linux/xarray.h`：`xa_mk_node()`

<!-- src: P0650-06 -->
当内部条目不指向节点，也不表示错误时，它使用虚拟地址空间低端的部分取值，代表以下特殊情况之一（如清单 9-3 的注释所述）：

<!-- src: P0650-07 -->
- 同胞条目 0–62：仅供高级 xarray API 使用。它表示多个索引跨越 xarray 中的同一条目，其值表示该条目相对于所跨越条目的偏移。

<!-- src: P0650-08 -->
- 重试条目 256，即 `XA_RETRY_ENTRY`：仅供高级 xarray API 使用。它表示另一个线程持有 `xa_lock`，且正在更新该条目。为避免取得一个可能暂时失效的引用，应重新开始操作。

<!-- src: P0650-09 -->
- 零条目 257，即 `XA_ZERO_ENTRY`：表示该条目并非空置，但其值是 `NULL`。普通 API 中（xarray API 的讨论见下文 9.2.1 节），这类条目直接表现为 `NULL` 值；高级 API 则可能直接遇到这一特殊值。

<!-- src: P0650-10 -->
内部条目可以是节点这一事实，提示了 xarray 的内部结构：它本质上是一棵基数树，但经过优化，可以用任意地址范围作键，比先前的内核基数树实现更进一步。

<!-- src: P0650-11 -->
清单 9-15 展示 `struct xa_node` 数据结构。

<!-- src: P0650-12; Listing 9-15 begins; exact source code -->
```text
1133 /*
1134   * @count is the count of every non-NULL element in the ->slots array
1135   * whether that is a value entry, a retry entry, a user pointer,
1136   * a sibling entry or a pointer to the next level of the tree.
1137   * @nr_values is the count of every element in ->slots which is
1138   * either a value entry or a sibling of a value entry.
1139   */
1140 struct xa_node {
1141          unsigned char   shift;          /* Bits remaining in each slot */
1142          unsigned char   offset;         /* Slot offset in parent */
```

<!-- page: 651 -->

<!-- src: P0651-01; Listing 9-15 continued; exact source code -->
```text
1143          unsigned char   count;          /* Total entry count */
1144          unsigned char   nr_values;      /* Value entry count */
1145          struct xa_node __rcu *parent;   /* NULL at top of tree */
1146          struct xarray   *array;         /* The array we belong to */
1147          union {
1148                  struct list_head private_list;  /* For tree user */
1149                  struct rcu_head rcu_head;       /* Used when freeing node */
1150           };
1151          void __rcu      *slots[XA_CHUNK_SIZE];
1152          union {
1153                  unsigned long   tags[XA_MAX_MARKS][XA_MARK_LONGS];
1154                  unsigned long   marks[XA_MAX_MARKS][XA_MARK_LONGS];
1155           };
1156 };
```

<!-- src: P0651-02 -->
清单 9-15：`include/linux/xarray.h`：`struct xa_node`

<!-- src: P0651-03; PDF superscript verified as 2⁶ -->
每个节点都含有 `XA_CHUNK_SIZE` 个保存指针的“槽”。除极小型嵌入式系统外，该值为 2⁶，即 64 个指针（在 x86-64 上为 512 字节）。各槽保存条目，其中一些条目还可能指向下一层节点。

<!-- src: P0651-04 -->
与动态数组有些相似，当空间用尽时，xarray 的容量会翻倍。不过，与动态数组不同，xarray 是通过安装新的 `struct xa_node` 实现扩容的（第一次扩容时，在 `struct xarray->xa_head` 中安装一个节点条目，令其指向新节点；该节点的第一个槽保存指向原有根条目的条目）。

<!-- src: P0651-05; source says shift increased by XA_CHUNK_SIZE -->
这个父节点插入到树根，其 `shift` 增加 `XA_CHUNK_SIZE`。该值表示节点的每个条目跨越多大的索引范围。例如，`shift` 为 6 时，槽 1 中的节点条目偏移 2⁶（即 64）个索引，槽 2 偏移 128 个，依此类推。

<!-- src: P0651-06 -->
在一棵 xarray 树中，每个索引可以直接确定为第 i 个叶节点（对于跨越多个索引的条目，要按其覆盖的整个范围计数）。因此，按上述方式扩展树，只会增大数组中可使用的最大索引。

<!-- src: P0651-07 -->
下面看一个 xarray 中只有一个值、再添加一个值的例子，如图 9-2 所示（下文所有图中，`*` 表示数值，`N` 表示指向节点的指针）。

![PDF 物理页 651 的清单与正文原页快照](../images/page-0651-vector-snapshot.png)

<!-- page: 652 -->

<!-- src: P0652-01; Figure 9-2 checked against PDF snapshot -->
图 9-2 上半部分中，只有一个数值 `*` 的 `struct xarray` 直接以 `xa_head` 保存该值；下半部分增加第二个数值后，`xa_head` 指向 `shift: 0` 的 `struct xa_node`，其前两个槽分别保存两个 `*`。上下两种状态以虚线分隔。

<!-- src: P0652-02 -->
图 9-2：将 xarray 从一个元素扩展为两个元素

![PDF 物理页 652 的图 9-2 原页快照](../images/page-0652-vector-snapshot.png)

<!-- src: P0652-03 -->
当 xarray 只有一个或没有元素时，不必分配额外内存；值可以直接放在 `struct xarray->xa_head` 字段中。

<!-- src: P0652-04 -->
现在看看填满一个节点的全部 `XA_CHUNK_SIZE` 个槽、然后再增加一个值时会怎样，如图 9-3 所示。

<!-- page: 653 -->

<!-- src: P0653-01; Figure 9-3 checked against PDF snapshot -->
图 9-3 上半部分是 `xa_head` 指向一个 `shift: 0` 的 `struct xa_node`、该节点的槽均装满数值 `*` 的状态。下半部分增加一个值后，`xa_head` 指向新的 `shift: 6` 节点；其第 0 槽与第 1 槽各保存一个节点指针 `N`，分别指向 `offset: 0` 的旧 `shift: 0` 节点和 `offset: 1` 的新 `shift: 0` 节点；新值位于后者的首槽。

<!-- src: P0653-02 -->
图 9-3：在含有 `XA_CHUNK_SIZE` 个元素的 xarray 中再增加一个元素

![PDF 物理页 653 的图 9-3 原页快照](../images/page-0653-vector-snapshot.png)

<!-- src: P0653-03; PDF superscript verified as 2⁶ -->
从整体上看，这里的操作仍相当简单：保留原有的 `struct xa_node`，在新建的 `struct xa_node` 的条目中引用它，并将新节点的 `shift` 设为 `XA_CHUNK_SHIFT`；此处该值取 6（表示 2⁶ 个 `XA_CHUNK_SIZE` 条目，即 64）。这样只需完成扩展 xarray 所必需的最少工作。

<!-- src: P0653-04 -->
因此，最顶层 `struct xa_node` 中每个条目的偏移，等于 `XA_CHUNK_SIZE` 乘以该条目在数组中的索引。我们在新分配并赋给最顶层 `struct xa_node` 数组第二个条目的 `struct xa_node` 对象中容纳第 65 个条目。这个节点的 `offset` 为 1；父节点的 `shift` 与叶节点的 `offset` 共同决定数组中每个值的位置。

<!-- src: P0653-05; PDF superscript verified as XA_CHUNK_SIZE² -->
下一次扩容会在最顶层的 `struct xa_node` 填满时发生。每个节点有 `XA_CHUNK_SIZE` 个条目，顶层节点保存 `XA_CHUNK_SIZE` 个指向叶节点的引用，而每个叶节点又含有 `XA_CHUNK_SIZE` 个值，因此总共可保存 `XA_CHUNK_SIZE²` 个条目；若 `XA_CHUNK_SIZE` 为 64，就是 4,096 个。达到这一点后必须扩展 xarray，如图 9-4 所示。

<!-- page: 654 -->

<!-- src: P0654-01; Figure 9-4 checked against PDF snapshot -->
图 9-4 上半部分中，`xa_head` 指向 `shift: 6` 的顶层节点，其节点指针 `N` 可到达 `offset: 0` 至 `offset: 63` 的 `shift: 0` 子节点，后者各有保存数值 `*` 的槽。下半部分中，新的顶层节点为 `shift: 12`；它的第一个 `N` 指向 `shift: 6, offset: 0` 的原顶层节点，其已有子节点保持原样；第二个 `N` 指向新的 `shift: 6, offset: 1` 节点，再由该节点指向装有新值的 `shift: 0, offset: 0` 叶节点。虚线及省略号表示原图省略的已有子节点和条目。

<!-- src: P0654-02; PDF caption has XA_CHUNK_SIZE² + 1 -->
图 9-4：含有 `XA_CHUNK_SIZE² + 1` 个元素的 xarray 再增加一个元素时的扩展

![PDF 物理页 654 的图 9-4 原页快照](../images/page-0654-vector-snapshot.png)

<!-- page: 655 -->

<!-- src: P0655-01 -->
从顶层看，过程再次显得很简单：分配一个新的 `struct xa_node`，把它放在紧接 `struct xarray` 之下的根位置，再将原有节点作为新数组的第一个元素。

<!-- src: P0655-02 -->
不过，实际扩容稍复杂一些：为了在正确的 `shift` 层级添加新的数值条目，需要分配两个节点，而不只是一个。

<!-- src: P0655-03; NOTE -->
**注意**：如果添加的条目跳过了某些索引（例如，xarray 的大小为 1，却在索引 4097 插入条目），就会加入空条目填充 xarray，使其能够容纳新插入的条目。

<!-- src: P0655-04; source has Sections ?? placeholders -->
到目前为止，考察的数值条目都只存在于叶节点中，即 `shift` 为 0。实际上，也可以在更高的 `shift` 层保存跨越多个索引的条目，例如表示高阶页簇（1 阶页簇跨越 2 个子页，2 阶页簇跨越 4 个，依此类推；详见 ?? 节和 ?? 节）。

<!-- src: P0655-05 -->
为了让这样的高阶数值条目能够存在于 xarray 扩容自然形成的层级之外的 `shift` 层，存储过程会寻找不大于所跨索引数量的最高 `shift` 层，并使用紧邻该条目的“同胞”条目扩展其占据的范围。

<!-- src: P0655-06; PDF exponent verified as 2⁹ -->
例如，如果希望跨越 2⁹ 个索引，可以把条目放在 `shift` 为 6 的节点中（其中每个条目跨越 64 个索引），再紧接着放置 7 个同胞条目（这样总共跨越 64 × 8，即所需的 512 个索引）。

<!-- src: P0655-07 -->
前面已经提到 `XA_CHUNK_SIZE`，下面通过清单 9-16 考察其定义。

<!-- src: P0655-08; Listing 9-16; exact source code -->
```text
1115 /*
1116   * The xarray is constructed out of a set of 'chunks' of pointers.  Choosing
1117   * the best chunk size requires some tradeoffs.  A power of two recommends
1118   * itself so that we can walk the tree based purely on shifts and masks.
1119   * Generally, the larger the better; as the number of slots per level of the
1120   * tree increases, the less tall the tree needs to be.  But that needs to be
1121   * balanced against the memory consumption of each node.  On a 64-bit system,
1122   * xa_node is currently 576 bytes, and we get 7 of them per 4kB page.  If we
1123   * doubled the number of slots per node, we'd get only 3 nodes per 4kB page.
1124   */
1125 #ifndef XA_CHUNK_SHIFT
1126 #define XA_CHUNK_SHIFT          (CONFIG_BASE_SMALL ? 4 : 6)
1127 #endif
1128 #define XA_CHUNK_SIZE           (1UL << XA_CHUNK_SHIFT)
1129 #define XA_CHUNK_MASK           (XA_CHUNK_SIZE - 1)
1130 #define XA_MAX_MARKS            3
1131 #define XA_MARK_LONGS           DIV_ROUND_UP(XA_CHUNK_SIZE, BITS_PER_LONG)
```

<!-- src: P0655-09 -->
清单 9-16：`include/linux/xarray.h`：`XA_CHUNK_SIZE`

<!-- src: P0655-10a; paragraph continues on next physical page -->
将元数据与 xarray 条目关联十分有用。为此，每个节点都使用最多 `XA_MAX_MARKS`（3）组标签和标记，

<!-- page: 656 -->

<!-- src: P0655-10b; continuation of previous paragraph -->
`tags` 和 `marks` 字段的每一位都用于标识该节点所含条目块中的一个条目。

<!-- src: P0656-01 -->
它们存储在一个联合体中，因此互斥。两者的区别是：`marks` 会向树的上层传播，使高效搜索带标记的条目更容易；`tags` 则不会传播。

<!-- src: P0656-02 -->
这一机制很有用：遍历大型 xarray 时，可以区分不同元素，例如只搜索某些特定类型的条目；这些类型可用标记或标签表示。

<!-- src: P0656-03 -->
页缓存机制广泛用它来标记脏页簇和正在回写的页簇，本章后文会看到。

<!-- src: P0656-04 -->
### 9.2.1 API

<!-- src: P0656-05 -->
xarray 实现提供两套独立的 API：“普通”API 和“高级”API。前者自动处理加锁，接口相对直接；后者更灵活，但要求使用者根据需要正确加锁。

<!-- src: P0656-06 -->
这里不会深入分析其代码，不过可以先看看普通 API 的一个基本函数 `xa_store()`，见清单 9-17。

<!-- src: P0656-07; Listing 9-17 begins; exact source code; PDF text layer wraps comment -->
```text
1560 /**
1561   * xa_store() - Store this entry in the XArray.
1562   * @xa: XArray.
1563   * @index: Index into array.
1564   * @entry: New entry.
1565   * @gfp: Memory allocation flags.
1566   *
1567   * After this function returns, loads from this index will return @entry.
1568   * Storing into an existing multi-index entry updates the entry of every index
.
1569   * The marks associated with @index are unaffected unless @entry is %NULL.
1570   *
1571   * Context: Any context.  Takes and releases the xa_lock.
1572   * May sleep if the @gfp flags permit.
1573   * Return: The old entry at this index on success, xa_err(-EINVAL) if @entry
1574   * cannot be stored in an XArray, or xa_err(-ENOMEM) if memory allocation
1575   * failed.
1576   */
1577 void *xa_store(struct xarray *xa, unsigned long index, void *entry, gfp_t gfp)
1578 {
1579          void *curr;
1580
1581          xa_lock(xa);
1582          curr = __xa_store(xa, index, entry, gfp);
1583          xa_unlock(xa);
1584
```

<!-- page: 657 -->

<!-- src: P0657-01; Listing 9-17 continued; exact source code -->
```text
1585          return curr;
1586 }
```

<!-- src: P0657-02 -->
清单 9-17：`lib/xarray.c`：`xa_store()`

<!-- src: P0657-03 -->
该函数将条目 `entry` 存入 `struct xarray` 对象 `xa` 的索引 `index` 处。可以看到，它替使用者获取了 `struct xarray->xa_lock`。

<!-- src: P0657-04; extractor misclassified prose as heading -->
主要工作由 `__xa_store()` 完成（省略不属于本书讨论范围的条目空闲跟踪逻辑），如清单 9-18 所示。

<!-- src: P0657-05; Listing 9-18; exact source code; PDF text layer wraps signature -->
```text
1525 /**
1526   * __xa_store() - Store this entry in the XArray.
1527   * @xa: XArray.
1528   * @index: Index into array.
1529   * @entry: New entry.
1530   * @gfp: Memory allocation flags.
1531   *
1532   * You must already be holding the xa_lock when calling this function.
1533   * It will drop the lock if needed to allocate memory, and then reacquire
1534   * it afterwards.
1535   *
1536   * Context: Any context.  Expects xa_lock to be held on entry.  May
1537   * release and reacquire xa_lock if @gfp flags permit.
1538   * Return: The old entry at this index or xa_err() if an error happened.
1539   */
1540 void *__xa_store(struct xarray *xa, unsigned long index, void *entry, gfp_t
gfp)
1541 {
1542          XA_STATE(xas, xa, index);
1543          void *curr;
1544
1545          if (WARN_ON_ONCE(xa_is_advanced(entry)))
1546                  return XA_ERROR(-EINVAL);
...
1550          do {
1551                  curr = xas_store(&xas, entry);
...
1554          } while (__xas_nomem(&xas, gfp));
1555
1556          return xas_result(&xas, curr);
1557 }
```

<!-- src: P0657-06 -->
清单 9-18：`lib/xarray.c`：`__xa_store()`

<!-- src: P0657-07 -->
函数通过 `xa_is_advanced()` 断言该条目不是任何仅供高级 API 使用的实体，例如 `XA_RETRY_ENTRY` 或同胞条目，因为基础 API 调用不适合进行这类操作。

<!-- src: P0657-08a; paragraph continues on next physical page -->
余下的逻辑依赖一项内部使用的高级 API 功能。高级 API 往往使用一个类型为 `struct xa_state` 的状态迭代器变量，

<!-- page: 658 -->

<!-- src: P0657-08b; continuation of previous paragraph; extractor misclassified as heading -->
并在各函数调用之间传递它。清单 9-19 将考察这个对象。

<!-- src: P0658-01; Listing 9-19; exact source code -->
```text
1309 /*
1310   * The xa_state is opaque to its users.  It contains various different pieces
1311   * of state involved in the current operation on the XArray.  It should be
1312   * declared on the stack and passed between the various internal routines.
1313   * The various elements in it should not be accessed directly, but only
1314   * through the provided accessor functions.  The below documentation is for
1315   * the benefit of those working on the code, not for users of the XArray.
1316   *
1317   * @xa_node usually points to the xa_node containing the slot we're operating
1318   * on (and @xa_offset is the offset in the slots array).  If there is a
1319   * single entry in the array at index 0, there are no allocated xa_nodes to
1320   * point to, and so we store %NULL in @xa_node.  @xa_node is set to
1321   * the value %XAS_RESTART if the xa_state is not walked to the correct
1322   * position in the tree of nodes for this operation.  If an error occurs
1323   * during an operation, it is set to an %XAS_ERROR value.  If we run off the
1324   * end of the allocated nodes, it is set to %XAS_BOUNDS.
1325   */
1326 struct xa_state {
1327          struct xarray *xa;
1328          unsigned long xa_index;
1329          unsigned char xa_shift;
1330          unsigned char xa_sibs;
1331          unsigned char xa_offset;
1332          unsigned char xa_pad;           /* Helps gcc generate better code */
1333          struct xa_node *xa_node;
1334          struct xa_node *xa_alloc;
1335          xa_update_node_t xa_update;
1336          struct list_lru *xa_lru;
1337 };
```

<!-- src: P0658-02 -->
清单 9-19：`include/linux/xarray.h`：`struct xa_state`

<!-- src: P0658-03 -->
该对象既用于遍历，也用于更新 xarray 元素。它保存当前交互的条目相关的状态，例如正在查找或新插入的条目。

<!-- src: P0658-04; extractor misclassified prose as heading -->
下面逐项考察各字段，省略填充字段和不属于本书讨论范围的 LRU 字段：

<!-- src: P0658-05; extractor misclassified list item as heading -->
- `xa`：当前操作的 `struct xarray` 对象。

<!-- src: P0658-06 -->
- `xa_index`：所关注条目在 xarray 中的索引。xarray 的条目从零开始编号；条目的索引由它在叶节点中的位置决定，若某条目跨越一段索引范围，还需相应调整。

<!-- src: P0658-07 -->
- `xa_shift`：表示该条目要放置的层级。只有跨越多个索引的条目才与之有关；普通的单索引条目，其 `xa_shift` 为零。

<!-- page: 659 -->

<!-- src: P0659-01; extractor misclassified list item as heading -->
- `xa_sibs`：该条目需要的同胞条目数量。

<!-- src: P0659-02; extractor misclassified list item as heading -->
- `xa_offset`：该条目在给定节点中的偏移。

<!-- src: P0659-03; extractor misclassified list item as heading -->
- `xa_node`：条目所在的节点。

<!-- src: P0659-04; extractor misclassified list item as heading -->
- `xa_alloc`：指向为执行本次操作新分配的内存的指针。

<!-- src: P0659-05 -->
- `xa_update`：使用者通过高级 API 提供的可选 `xa_update_node_t` 回调。每当包含该条目的 `struct xa_node` 节点的 `count` 或 `nr_values` 更新时，就调用它。

<!-- src: P0659-06; extractor misclassified prose as heading -->
`struct xa_state` 通常通过宏 `XA_STATE()` 初始化，如清单 9-20 所示。

<!-- src: P0659-07; Listing 9-20; exact source code -->
```text
1360 /**
1361   * XA_STATE() - Declare an XArray operation state.
1362   * @name: Name of this operation state (usually xas).
1363   * @array: Array to operate on.
1364   * @index: Initial index of interest.
1365   *
1366   * Declare and initialise an xa_state on the stack.
1367   */
1368 #define XA_STATE(name, array, index)                            \
1369          struct xa_state name = __XA_STATE(array, index, 0, 0)
```

<!-- src: P0659-08 -->
清单 9-20：`include/linux/xarray.h`：`XA_STATE()`

<!-- src: P0659-09; extractor misclassified prose as heading -->
该宏又调用 `__XA_STATE()`，实际为字段赋值，如清单 9-21 所示。

<!-- src: P0659-10; Listing 9-21; exact source code -->
```text
1347 #define __XA_STATE(array, index, shift, sibs)  {        \
1348          .xa = array,                                    \
1349          .xa_index = index,                              \
1350          .xa_shift = shift,                              \
1351          .xa_sibs = sibs,                                \
1352          .xa_offset = 0,                                 \
1353          .xa_pad = 0,                                    \
1354          .xa_node = XAS_RESTART,                         \
1355          .xa_alloc = NULL,                               \
1356          .xa_update = NULL,                              \
1357          .xa_lru = NULL,                                 \
1358 }
```

<!-- src: P0659-11 -->
清单 9-21：`include/linux/xarray.h`：`__XA_STATE()`

<!-- src: P0659-12 -->
对于跨越多个索引的条目，可以直接使用 `__XA_STATE()` 宏；其他情况下，用 `XA_STATE()` 就足够了。

<!-- src: P0659-13 -->
此外，若使用者要操作跨越多个索引的条目，`XA_STATE_ORDER()` 是一个方便的宏，可用来配置 `struct xa_state` 对象，如清单 9-22 所示。

<!-- page: 660 -->

<!-- src: P0660-01; Listing 9-22; exact source code -->
```text
1371 /**
1372   * XA_STATE_ORDER() - Declare an XArray operation state.
1373   * @name: Name of this operation state (usually xas).
1374   * @array: Array to operate on.
1375   * @index: Initial index of interest.
1376   * @order: Order of entry.
1377   *
1378   * Declare and initialise an xa_state on the stack.  This variant of
1379   * XA_STATE() allows you to specify the 'order' of the element you
1380   * want to operate on.`
1381   */
1382 #define XA_STATE_ORDER(name, array, index, order)               \
1383          struct xa_state name = __XA_STATE(array,                \
1384                          (index >> order) << order,              \
1385                          order - (order % XA_CHUNK_SHIFT),       \
1386                          (1U << (order % XA_CHUNK_SHIFT)) - 1)
```

<!-- src: P0660-02 -->
清单 9-22：`include/linux/xarray.h`：`XA_STATE_ORDER()`

<!-- src: P0660-03 -->
这实际上很有助于理解跨越一段索引范围的条目：`order` 表示要跨越的索引数量是 2 的几次幂（页缓存再次成为主要用例，其中可能含有高阶页簇，因此使用“阶”这一术语很贴切）。

<!-- src: P0660-04 -->
该宏对齐条目的索引，确定能够容纳它的下一个较低 `shift` 值（从 `order` 中减去它除以块大小所得的余数），并计算同胞条目的数量，使之比这个按字节计的偏移少一。

<!-- src: P0660-05 -->
注意，某些 `xa_node` 值具有特殊含义：

<!-- src: P0660-06 -->
- `XA_ERROR()`：表示发生了错误，与返回一个可通过 `xa_is_err()` 检查的错误条目相同（见清单 9-10）。

<!-- src: P0660-07 -->
- `XAS_BOUNDS`：表示当前迭代已越过任意节点中目前可用索引的末尾。

<!-- src: P0660-08 -->
- `XAS_RESTART`：表示迭代器的状态不适合遍历，必须重新开始。这是其初始默认值。

<!-- src: P0660-09 -->
### 9.2.2 其余内容

<!-- src: P0660-10 -->
前面通过 `xa_store()` 示例介绍了 xarray API 的实现方式，也考察了遍历 xarray 时使用的核心数据结构。

<!-- src: P0660-11 -->
如果深入分析整个 API，所需内容足以写成单独一章。继续探讨页缓存时，自然还会经常遇到 xarray 操作；由此可了解 API 的用法，尤其是高级 API。

<!-- page: 661 -->

<!-- src: P0661-01 -->
此外，xarray 的文档也很详尽。概括地说，基础 API 的简单操作包括：从 xarray 加载条目的 `xa_load()`、向 xarray 存储条目的 `xa_store()`、从 xarray 删除条目的 `xa_erase()`，以及在 xarray 中查找条目的 `xa_find()`。

<!-- src: P0661-02 -->
## 9.3 从文件读取

<!-- src: P0661-03; extractor misclassified prose as heading -->
清单 9-23 展示一个用 C 编写的例子：从文件读取数据到缓冲区，且未使用库层面的缓冲。

<!-- src: P0661-04; Listing 9-23 begins; exact source code -->
```text
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>
int main(void)
{
int fd = open("test.txt", O_RDONLY);
ssize_t num_bytes = 0;
int err = EXIT_FAILURE;
struct stat statbuf;
char *buf;
size_t size;
if (fd == -1) {
perror("open");
goto exit;
}
if (fstat(fd, &statbuf)) {
perror("fstat");
goto exit_close;
}
size = statbuf.st_size;
if (size == 0) {
err = EXIT_SUCCESS;
goto exit_close;
}
buf = malloc(size + 1);
if (!buf) {
perror("malloc");
goto exit_close;
}
```

<!-- page: 662 -->

<!-- src: P0662-01; Listing 9-23 continued; exact source code -->
```text
do {
ssize_t ret = read(fd, &buf[num_bytes], size - num_bytes);
if (ret == -1) {
perror("read");
goto exit_free;
}
num_bytes += ret;
} while (num_bytes < size);
buf[size] = '\0';
printf("%s", buf);
err = EXIT_SUCCESS;
exit_free:
free(buf);
exit_close:
close(fd);
exit:
return err;
}
```

<!-- src: P0662-02 -->
清单 9-23：文件读取操作示例

<!-- src: P0662-03 -->
该示例使用 `read()` 从文件描述符读取数据到缓冲区（常用的替代函数 `fread()` 做的是同类操作，但内部带缓冲，并且在其他语义方面也有差别）。

<!-- src: P0662-04 -->
这会调用 `read()` 系统调用，后者再调用 `ksys_read()`。`ksys_read()` 取得已打开文件描述符的 `struct fd` 对象（其中含有标志及对描述该打开文件的 `struct file` 对象的引用），必要时通过 `fdget_pos()` 增加引用计数，调用 `vfs_read()` 执行读取，然后在必要时通过 `fdput_pos()` 减少引用计数。

<!-- src: P0662-05; NOTE -->
**注意**：`struct file` 对象记录文件中的当前位置。多个线程可能同时访问同一个文件，因此会产生多个读写操作相互重叠的潜在冲突。幸好，自 Linux 3.14 起，这个问题由锁解决：如果普通文件或目录由不止一个线程打开，就会自动设置 `FMODE_ATOMIC_POS` 模式。此时，`fdget_pos()` 会自动获取 `struct file->f_pos_lock`，`fdput_pos()` 则释放它。这一行为由 POSIX.1-2008/SUSv4 的 XSI 2.9.7 节（“Thread Interactions with Regular File Operations”）规定；详情参见 `read()` 手册页的“bugs”部分。

<!-- page: 663 -->

<!-- src: P0663-01 -->
这里体现了 VFS 实现的灵活性：如果提供了 `struct file->f_op->read()` 函数（`struct file_operations` 对象 `f_op` 中由文件系统指定的字段），`vfs_read()` 就调用它；若指定的是 `read_iter()`，则调用 `new_sync_read()`，由后者再调用这个迭代读取函数。

<!-- src: P0663-02 -->
`read_iter` 文件操作完成同样的任务，但使用 `struct iov_iter` 迭代器对象。借助这种方式，I/O 操作可以跨多种不同类型的 I/O 实体统一抽象（包括管道、`iovec` 对象和用户态缓冲区等）。这里仅关注用户缓冲区情形。

<!-- src: P0663-03 -->
清单 9-24 展示 `new_sync_read()`。

<!-- src: P0663-04; Listing 9-24; exact source code; PDF text layer wraps signature -->
```text
379  static ssize_t new_sync_read(struct file *filp, char __user *buf, size_t len,
loff_t *ppos)
380  {
381          struct kiocb kiocb;
382          struct iov_iter iter;
383          ssize_t ret;
384
385          init_sync_kiocb(&kiocb, filp);
386          kiocb.ki_pos = (ppos ? *ppos : 0);
387          iov_iter_ubuf(&iter, READ, buf, len);
388
389          ret = call_read_iter(filp, &kiocb, &iter);
390          BUG_ON(ret == -EIOCBQUEUED);
391          if (ppos)
392                  *ppos = kiocb.ki_pos;
393          return ret;
394  }
```

<!-- src: P0663-05 -->
清单 9-24：`fs/read_write.c`：`new_sync_read()`

<!-- src: P0663-06 -->
函数先通过 `init_sync_kiocb()` 初始化内核 I/O 控制块对象 `struct kiocb`：其 `ki_filp` 字段设为 `struct file` 对象 `filp`，`ki_flags` 设为 `struct file->f_iocb_flags`，`ki_ioprio` 设为当前任务的 I/O 优先级（不属于本书讨论范围），`ki_pos` 设为当前文件位置。其他字段全部清零。

<!-- src: P0663-07 -->
“I/O 控制块”对象 `kiocb` 作为贯穿整个 I/O 操作的状态使用；由于操作是同步的，该对象保存在栈上。`struct file->f_iocb_flags` 字段则是在打开文件时，由 `do_dentry_open()` 中的辅助函数 `iocb_flags()` 确定的，如清单 9-25 所示。

<!-- src: P0663-08; Listing 9-25 begins; exact source code -->
```text
3384 static inline int iocb_flags(struct file *file)
3385 {
3386          int res = 0;
3387          if (file->f_flags & O_APPEND)
3388                  res |= IOCB_APPEND;
3389          if (file->f_flags & O_DIRECT)
3390                  res |= IOCB_DIRECT;
```

<!-- page: 664 -->

<!-- src: P0664-01; Listing 9-25 continued; exact source code -->
```text
3391          if (file->f_flags & O_DSYNC)
3392                  res |= IOCB_DSYNC;
3393          if (file->f_flags & __O_SYNC)
3394                  res |= IOCB_SYNC;
3395          return res;
3396 }
```

<!-- src: P0664-02 -->
清单 9-25：`include/linux/fs.h`：`iocb_flags()`

<!-- src: P0664-03 -->
这些标志的详情参见 `open` 手册页。注意，用户不会直接使用 `__O_SYNC`；它表示指定了 `O_SYNC`。

<!-- src: P0664-04 -->
初始化 `kiocb` 后，通过 `iov_iter_ubuf()` 为用户缓冲区建立用于 `READ` 的 `struct iov_iter` 对象；随后调用 `call_read_iter()` 执行实际读取，再检查不应出现的错误条件，并在适用时更新文件位置 `ppos`。

<!-- src: P0664-05; extractor misclassified prose as heading -->
清单 9-26 展示 `call_read_iter()`。

<!-- src: P0664-06; Listing 9-26; exact source code -->
```text
2178 static inline ssize_t call_read_iter(struct file *file, struct kiocb *kio,
2179                                       struct iov_iter *iter)
2180 {
2181          return file->f_op->read_iter(kio, iter);
2182 }
```

<!-- src: P0664-07 -->
清单 9-26：`include/linux/fs.h`：`call_read_iter()`

<!-- src: P0664-08 -->
它只是调用 `struct file->f_op->read_iter()`（`struct file_operations` 类型的 `f_op` 字段中由文件系统指定的函数）。

<!-- src: P0664-09 -->
各文件系统在这里指定自己的函数，但大多数最终会调用内核内部函数完成核心实现。来看一个具体例子：ext4 文件系统在 `ext4_file_operations` 中指定的 `ext4_file_read_iter()`，见清单 9-27（省略不属于本书讨论范围的直接 I/O 和 DAX 逻辑）。

<!-- src: P0664-10; Listing 9-27; exact source code -->
```text
115  static ssize_t ext4_file_read_iter(struct kiocb *iocb, struct iov_iter *to)
116  {
117          struct inode *inode = file_inode(iocb->ki_filp);
118
119          if (unlikely(ext4_forced_shutdown(EXT4_SB(inode->i_sb))))
120                  return -EIO;
121
122          if (!iov_iter_count(to))
123                  return 0; /* skip atime */
...
132          return generic_file_read_iter(iocb, to);
133  }
```

<!-- src: P0664-11 -->
清单 9-27：`fs/ext4/file.c`：`ext4_file_read_iter()`

<!-- page: 665 -->

<!-- src: P0665-01 -->
除了 ext4 专有的一些处理和无需操作的情形外，该函数只是将操作转交给 `generic_file_read_iter()`，其实现位于 `mm/filemap.c`。

<!-- src: P0665-02 -->
考察文件系统专用逻辑时，很快会发现几乎所有路径最终都通向 `mm/filemap.c` 中的函数；该文件实质上提供内核用于页缓存操作的一组库函数。

<!-- src: P0665-03; extractor misclassified prose as heading -->
下面考察 `generic_file_read_iter()`，见清单 9-28；省略不属于本书讨论范围的直接 I/O 逻辑。

<!-- src: P0665-04; Listing 9-28; exact source code -->
```text
2734 /**
2735   * generic_file_read_iter - generic filesystem read routine
2736   * @iocb:       kernel I/O control block
2737   * @iter:       destination for the data read
2738   *
2739   * This is the "read_iter()" routine for all filesystems
2740   * that can use the page cache directly.
2741   *
2742   * The IOCB_NOWAIT flag in iocb->ki_flags indicates that -EAGAIN shall
2743   * be returned when no data can be read without waiting for I/O requests
2744   * to complete; it doesn't prevent readahead.
2745   *
2746   * The IOCB_NOIO flag in iocb->ki_flags indicates that no new I/O
2747   * requests shall be made for the read or for readahead.  When no data
2748   * can be read, -EAGAIN shall be returned.  When readahead would be
2749   * triggered, a partial, possibly empty read shall be returned.
2750   *
2751   * Return:
2752   * * number of bytes copied, even for partial reads
2753   * * negative error code (or 0 if IOCB_NOIO) if nothing was read
2754   */
2755 ssize_t
2756 generic_file_read_iter(struct kiocb *iocb, struct iov_iter *iter)
2757 {
2758          size_t count = iov_iter_count(iter);
2759          ssize_t retval = 0;
2760
2761          if (!count)
2762                  return 0; /* skip atime */
...
2806          return filemap_read(iocb, iter, retval);
2807 }
```

<!-- src: P0665-05 -->
清单 9-28：`mm/filemap.c`：`generic_file_read_iter()`

<!-- src: P0665-06 -->
函数再次检查迭代器是否为空；若为空就不执行操作，否则把主要工作交给 `filemap_read()`。总结一下，从一次 `read()` 调用到内核实际从页缓存读取数据，典型路径见清单 9-29。

<!-- page: 666 -->

<!-- src: P0666-01; Figure 9-5 checked against PDF snapshot -->
图 9-5 中，读取路径依次为 `read()` 系统调用、`ksys_read()`、`vfs_read()`、`new_sync_read()`、`call_read_iter()`、`generic_file_read_iter()`，最后到达 `filemap_read()`。

<!-- src: P0666-02 -->
图 9-5：`filemap_read()` 从页缓存获取数据的路径

![PDF 物理页 666 的图 9-5 原页快照](../images/page-0666-vector-snapshot.png)

<!-- src: P0666-03; extractor misclassified prose as heading -->
清单 9-29 展示 `filemap_read()`；这里省略不属于本书讨论范围的 io_uring 专用逻辑和 dcache 冲刷逻辑。

<!-- src: P0666-04; Listing 9-29 begins; exact source code -->
```text
2613 /**
2614   * filemap_read - Read data from the page cache.
2615   * @iocb: The iocb to read.
2616   * @iter: Destination for the data.
2617   * @already_read: Number of bytes already read by the caller.
2618   *
2619   * Copies data from the page cache.  If the data is not currently present,
2620   * uses the readahead and read_folio address_space operations to fetch it.
2621   *
2622   * Return: Total number of bytes copied, including those already read by
2623   * the caller.  If an error happens before any bytes are copied, returns
2624   * a negative error number.
2625   */
2626 ssize_t filemap_read(struct kiocb *iocb, struct iov_iter *iter,
2627                  ssize_t already_read)
2628 {
2629          struct file *filp = iocb->ki_filp;
2630          struct file_ra_state *ra = &filp->f_ra;
2631          struct address_space *mapping = filp->f_mapping;
2632          struct inode *inode = mapping->host;
2633          struct folio_batch fbatch;
2634          int i, error = 0;
...
2636          loff_t isize, end_offset;
2637
2638          if (unlikely(iocb->ki_pos >= inode->i_sb->s_maxbytes))
2639                  return 0;
2640          if (unlikely(!iov_iter_count(iter)))
```

<!-- page: 667 -->

<!-- src: P0667-01; Listing 9-29 continued; exact source code -->
```text
2641                  return 0;
2642
2643          iov_iter_truncate(iter, inode->i_sb->s_maxbytes);
2644          folio_batch_init(&fbatch);
```

<!-- src: P0667-02 -->
清单 9-29：`mm/filemap.c`：`filemap_read()` 的初始化

<!-- src: P0667-03 -->
函数先做几项合理性检查：`struct kiocb->ki_pos` 表示文件中的当前位置，函数检查它没有超过 `struct inode->i_sb->s_maxbytes`（也就是 `struct super_block->s_maxbytes`）的值，该值表示已挂载文件系统允许的最大文件大小；函数还再次确认迭代器不为空。

<!-- src: P0667-04 -->
然后通过 `iov_iter_truncate()` 将待写入目标缓冲区的大小限制在这一最大文件大小以内（该上限通常非常大，例如作者的 ext4 系统上为 16 TiB）。

<!-- src: P0667-05 -->
函数按 `struct folio_batch` 批次处理页缓存中的页簇，使用变量 `fbatch`，并通过 `folio_batch_init()` 初始化它。

<!-- src: P0667-06 -->
接下来进入循环，每次同步取得最多 `PAGEVEC_SIZE` 个页簇组成的批次（这是标准的页簇批次大小；页簇批次的一般讨论见 11.7 节），如清单 9-30 所示。

<!-- src: P0667-07; Listing 9-30; exact source code -->
```text
2646          do {
2647                  cond_resched();
...
2657                  if (unlikely(iocb->ki_pos >= i_size_read(inode)))
2658                          break;
2659
2660                  error = filemap_get_pages(iocb, iter, &fbatch);
2661                  if (error < 0)
2662                          break;
```

<!-- src: P0667-08 -->
清单 9-30：`mm/filemap.c`：`filemap_read()` 获取页（循环开始）

<!-- src: P0667-09 -->
每轮循环开始时，函数通过 `cond_resched()` 有条件地允许进程重新调度；这只与未实现完全抢占的内核有关。

<!-- src: P0667-10 -->
如果 `struct kiocb` 对象 `ki_pos` 字段中的文件位置等于或超过 `i_size_read()` 返回的 inode 文件大小（在 64 位系统中，它与 `struct inode->i_size` 完全相同），就说明工作完成，退出循环。

<!-- src: P0667-11 -->
接着通过 `filemap_get_pages()` 从页缓存取得页簇。函数传入指向 `struct kiocb` 和 `struct iov_iter` 的指针，表明要将哪些页缓存页簇放进 `struct folio_batch` 对象 `fbatch`。

<!-- src: P0667-12 -->
下面的 9.5 节将详细分析 `filemap_get_pages()`。调用它是 `filemap_read()` 的核心，因为真正查找页缓存的就是这个函数。

<!-- src: P0667-13 -->
关键是，返回的每个页簇的引用计数都会增加，使它们在此次操作期间被固定在内存中。

<!-- page: 668 -->

<!-- src: P0668-01 -->
取得页簇后，函数先做一些后续处理，再将数据复制到目标缓冲区，然后重新循环，取得下一批数据，如清单 9-31 所示。

<!-- src: P0668-02; Listing 9-31; exact source code; PDF text layer wraps comments -->
```text
2664                    /*
2665                   * i_size must be checked after we know the pages are Uptodate
.
2666                     *
2667                   * Checking i_size after the check allows us to calculate
2668                   * the correct value for "nr", which means the zero-filled
2669                   * part of the page is not copied back to userspace (unless
2670                   * another truncate extends the file - this is desired though)
.
2671                     */
2672                  isize = i_size_read(inode);
2673                  if (unlikely(iocb->ki_pos >= isize))
2674                          goto put_folios;
2675                  end_offset = min_t(loff_t, isize, iocb->ki_pos + iter->count);
...
2683                    /*
2684                   * When a read accesses the same folio several times, only
2685                   * mark it as accessed the first time.
2686                     */
2687                  if (!pos_same_folio(iocb->ki_pos, ra->prev_pos - 1,
2688                                                                fbatch.folios[0]))
2689                          folio_mark_accessed(fbatch.folios[0]);
```

<!-- src: P0668-03 -->
清单 9-31：`mm/filemap.c`：`filemap_read()` 的后续处理

<!-- src: P0668-04 -->
只有取得页簇之后，函数才检查新更新、保存在 `struct kiocb->ki_pos` 中的文件位置是否等于或超过当前文件大小（另一个线程可能已将文件扩展），以确保复制的数据确实位于正在读取的文件内（如代码注释所述）。若不在范围内，就跳到 `put_folios` 标签，立即退出循环。

<!-- src: P0668-05 -->
然后确定本次操作的终止偏移：取 inode 指定的文件大小 `isize`，与文件内偏移 `struct kiocb->ki_pos` 加上尚待处理的字节数 `struct iov_iter->count` 两者中的较小值。这个结果就是本次读取的独占上界。

<!-- src: P0668-06 -->
接下来判断是否要通过 `folio_mark_accessed()` 将首个页簇标记为已访问（详见 11.2 节）。这样标记是为告知内存回收逻辑：该页簇最近被使用过，回收优先级应降低。

<!-- src: P0668-07 -->
为何有时不标记批次中的首个页簇？因为一次顺序读取可能在同一个页簇内开始并结束。记住，文件偏移以字节为粒度，而页簇至少以基本页为粒度。

<!-- page: 669 -->

<!-- src: P0669-01 -->
因此，理论上可能先读取同一页簇的第 0–100 字节，再读取第 101–200 字节，接着读取第 201–300 字节，依此类推。实际上这个页簇只被需要了一次，反复将其标记为已访问并不准确。

<!-- src: P0669-02 -->
读取文件时，函数通过 `struct file_ra_state` 对象的 `prev_pos` 字段记录上一次请求的数据块的独占上界。该对象（保存在变量 `ra` 中）存储文件的预读状态，取自 `struct file->f_ra` 字段。预读将在 9.7 节详细讨论；此处只需知道 `prev_pos` 存在这里。

<!-- src: P0669-03 -->
函数通过 `pos_same_folio()` 判断当前文件偏移 `struct kiocb->ki_pos` 与已知的上次位置是否指向同一个首个页簇，如清单 9-32 所示。

<!-- src: P0669-04; Listing 9-32; exact source code; PDF text layer wraps signature -->
```text
2606 static inline bool pos_same_folio(loff_t pos1, loff_t pos2, struct folio *
folio)
2607 {
2608          unsigned int shift = folio_shift(folio);
2609
2610          return (pos1 >> shift == pos2 >> shift);
2611 }
```

<!-- src: P0669-05 -->
清单 9-32：`mm/filemap.c`：`pos_same_folio()`

<!-- src: P0669-06 -->
该函数通过 `folio_shift()` 确定表示页簇大小的位移量（即位数），相应右移两个字节位置后再比较。

<!-- src: P0669-07 -->
完成这一检查后，就可以开始把页缓存页簇复制到迭代器，如清单 9-33 所示。

<!-- src: P0669-08; Listing 9-33 begins; exact source code; PDF text layer wraps expressions -->
```text
2691                  for (i = 0; i < folio_batch_count(&fbatch); i++) {
2692                          struct folio *folio = fbatch.folios[i];
2693                          size_t fsize = folio_size(folio);
2694                          size_t offset = iocb->ki_pos & (fsize - 1);
2695                          size_t bytes = min_t(loff_t, end_offset - iocb->ki_pos
,
2696                                               fsize - offset);
2697                          size_t copied;
2698
2699                          if (end_offset < folio_pos(folio))
2700                                  break;
2701                          if (i > 0)
2702                                  folio_mark_accessed(folio);
...
2711                          copied = copy_folio_to_iter(folio, offset, bytes, iter
);
2712
2713                          already_read += copied;
2714                          iocb->ki_pos += copied;
```

<!-- page: 670 -->

<!-- src: P0670-01; Listing 9-33 continued; exact source code -->
```text
2715                          ra->prev_pos = iocb->ki_pos;
2716
2717                          if (copied < bytes) {
2718                                  error = -EFAULT;
2719                                  break;
2720                            }
2721                    }
```

<!-- src: P0670-02 -->
清单 9-33：`mm/filemap.c`：`filemap_read()` 复制页簇

<!-- src: P0670-03 -->
函数通过 `folio_batch_count()` 计数，逐个遍历由 `filemap_get_pages()` 取得的页缓存页簇，分别处理每一个。

<!-- src: P0670-04 -->
它用 `folio_size()` 确定页簇大小 `fsize`，再通过对页簇大小取掩码确定页簇内偏移 `offset`；要从页簇读取的字节数 `bytes`，等于页簇大小减去 `offset`，或者如果读取范围在页簇末尾之前结束，则等于到最终偏移为止的字节数，取两者中的较小值。

<!-- src: P0670-05 -->
如果某个页簇在文件中的起始偏移（由 `folio_pos()` 确定）超出了读取范围的独占终点 `end_offset`，函数就中止该操作。

<!-- src: P0670-06 -->
除第一个页簇外（其特殊处理方式已在上文说明），其他页簇都会通过 `folio_mark_accessed()` 标记为已访问。这对内存回收很重要：读取文件说明关联的页缓存页簇被访问过，因此应降低其回收优先级。有关机制详见 11.2 节。

<!-- src: P0670-07 -->
实际复制由 `copy_folio_to_iter()` 完成。如果它未能复制全部字节，就意味着发生了不可恢复的缺页异常（例如，缓冲区至少有一部分未映射或为只读）；函数将错误码 `EFAULT` 存入 `error`，并退出复制循环。

<!-- src: P0670-08 -->
值得注意的是，函数返回时若已经复制了部分字节，就会忽略错误信息，只返回已复制的字节数。例如，用户用 `mmap()` 映射一段区域，却尝试向其中复制比该区域所映射范围更多的字节（且后面没有紧邻的映射），也不会收到错误。

<!-- src: P0670-09 -->
检查这一错误状态之前，函数会先更新 `struct kiocb->ki_pos`，反映新的文件位置；尤其要更新 `struct file_ra_state->prev_pos`，记录已成功读取的数据量。

<!-- src: P0670-10; Listing 9-34 begins; exact source code -->
```text
2722 put_folios:
2723                  for (i = 0; i < folio_batch_count(&fbatch); i++)
2724                          folio_put(fbatch.folios[i]);
2725                  folio_batch_init(&fbatch);
2726          } while (iov_iter_count(iter) && iocb->ki_pos < isize && !error);
2727
2728          file_accessed(filp);
2729
2730          return already_read ? already_read : error;
```

<!-- page: 671 -->

<!-- src: P0671-01; Listing 9-34 continued; exact source code -->
```text
2731 }
```

<!-- src: P0671-02 -->
清单 9-34：`mm/filemap.c`：`filemap_read()` 的页簇清理（循环结束）

<!-- src: P0671-03 -->
最后，在循环中，函数对 `filemap_get_pages()` 返回的每个页簇减少此前增加的引用计数，并通过 `folio_batch_init()` 重设页簇批次 `fbatch`，为下一轮迭代作准备。

<!-- src: P0671-04 -->
`do/while` 循环会在以下任一情形下结束：迭代已完成（即 `iov_iter_count()` 返回零）；文件偏移计数器 `struct kiocb->ki_pos` 等于或超过文件大小；或者发生错误。

<!-- src: P0671-05 -->
返回前，函数调用 `file_accessed()`；它再通过 `touch_atime()` 更新文件的访问时间（即 atime）。

<!-- src: P0671-06; NOTE -->
**注意**：现代文件系统通常以 `relatime` 选项挂载，避免每次访问都更新文件元数据，造成极其不必要的 I/O。在这种模式下，如果自上次更新时间以来文件或其元数据被修改，或者上次访问已是一日以前，就更新访问时间（`touch_atime()` 调用 `atime_needs_update()`，后者再调用 `relatime_need_update()` 执行检查）。

<!-- src: P0671-07 -->
这里还缺少的关键代码是 `filemap_get_pages()` 的实现。不过，相关讨论留到下面的 9.5 节；现在先看访问页缓存条目的另一种最常见方式，即文件后备映射的缺页异常。

<!-- src: P0671-08 -->
## 9.4 文件后备映射的读取缺页异常

<!-- src: P0671-09 -->
若用 `mmap()` 将文件映射到内存，则在发生缺页异常时查找页缓存中的文件内容。这是用户空间应用访问文件数据的另一种方式（在这种情况下，数据在缺页时按需获取），因此这里会详细分析。

<!-- src: P0671-10 -->
我们已在 6.2 节考察此类缺页异常的处理逻辑（尤其参见图 6-3；文件后备映射缺页的专门讨论见 6.8 节），并指出主要工作由 `__do_fault()` 完成（见清单 6-32）。

<!-- src: P0671-11 -->
这里不重复该清单。由于这一操作发生在 VMA 层，缺页处理会委托给文件系统定义的 `struct vm_area_struct->vm_ops->fault()` 函数（即 `struct vm_operations_struct->fault()`）。

<!-- src: P0671-12 -->
再次以 ext4 为文件系统示例：`ext4_file_vm_ops->fault` 将操作转交给 `filemap_fault()`。后者本质上是内核为文件后备映射缺页提供的关键“库函数”，因此许多文件系统直接将整个操作委托给它。

<!-- src: P0671-13a; paragraph continues on next physical page -->
这种操作与上文 9.3 节讨论的读取操作有一个关键区别：缺页处理每次只针对单个页簇，而不是一批页簇。这在某些方面简化了工作，不过还必须

![PDF 物理页 671 的原页快照](../images/page-0671-vector-snapshot.png)

<!-- page: 672 -->

<!-- src: P0671-13b; continuation of previous paragraph -->
考虑该页簇将通过缺页处理进入的 VMA 的属性。

<!-- src: P0672-01 -->
缺页异常处理的种种细节（每次处理一个页簇、必须置身于缺页处理逻辑并与 `struct vm_fault` 状态对象等缺页 API 交互、粒度是 VMA 而非文件，等等），意味着读取与缺页异常之间共享的逻辑不可避免地要有一定程度的重复。

<!-- src: P0672-02 -->
因此，这里和下文 9.5 节关于访问页缓存条目的讨论，会涉及与上文 9.3 节的 `read()` 方法相似的步骤；但我们会详细考察两者在细节上的微妙差异。

<!-- src: P0672-03 -->
由于这个函数相当复杂，在深入代码之前，先退一步用图 9-6 查看其整体流程。

![PDF 物理页 672 的原页快照](../images/page-0672-vector-snapshot.png)

<!-- page: 673 -->

<!-- src: P0673-01; Figure 9-6 checked against PDF snapshot -->
图 9-6 从“索引是否有效”开始：若无效，返回 `SIGBUS`；若有效，通过 `filemap_get_folio()` 从页缓存读取页簇。若页簇已在缓存中，调用 `do_async_mmap_readahead()`，再进入图 9-7 的后续处理；若不在缓存中，先调用 `do_sync_mmap_readahead()`，通过 `filemap_invalidate_lock_shared()` 获取失效锁，再用 `__filemap_get_folio()` 创建或取得页簇。成功后也进入后续处理；失败时，根据是否已释放 `mmap_lock`，分别返回 `VM_FAULT_RETRY` 或 `VM_FAULT_OOM`。图中还标出来自图 9-7、9-8 的 `retry_find` 回返路径。

<!-- src: P0673-02 -->
图 9-6：`filemap_fault()` 从页缓存获取数据

![PDF 物理页 673 的图 9-6 原页快照](../images/page-0673-vector-snapshot.png)

<!-- src: P0673-03 -->
首先检查文件内索引是否有效；若无效，就向进程发送 `SIGBUS` 信号。

<!-- src: P0673-04; NOTE -->
**注意**：`SIGBUS` 与 `SIGSEGV` 的区别并不总是非常清楚；两者的界线相当模糊（都意味着无效内存访问）。但概括地说：

<!-- src: P0673-05 -->
- 当对一个有效地址进行无效访问时，会产生 `SIGSEGV`，例如访问未映射内存，或访问没有相应权限的内存（例如向只读映射写入）。

<!-- src: P0673-06 -->
- 当访问一个无效地址时，不论访问操作本身是否有效，都会产生 `SIGBUS`；例如，在不支持非对齐访问的体系结构上访问未对齐地址，或者本节尤其相关的情况：访问文件映射中没有文件内容支撑的部分。

<!-- page: 674 -->

<!-- src: P0674-01 -->
触发这种情况很容易：用 `mmap()` 映射文件时指定比文件实际大小更大的范围，再访问文件末尾之后的某个页（如果一个页只包含文件的部分内容，其未映射部分读取时会返回零）。图 9-6 和图 9-7 展示了这些不属于文件范围的访问（原因是 `struct folio->index` 被判定无效）。此外，尝试读取文件时发生错误也会引发 `SIGBUS`，例如访问网络文件系统中的文件而连接出了问题；图 9-8 展示了这种情况。

<!-- src: P0674-02 -->
如果索引有效，就调用 `filemap_get_folio()`，查看页簇是否已存在于页缓存。若已存在，这就是一次次要缺页异常（稍后详述）；函数只需通过 `do_async_mmap_readahead()` 发起任何必要的异步预读（预读详见下文 9.7 节），然后进入后续处理阶段。

<!-- src: P0674-03 -->
若页簇不在缓存中，这就是一次主要缺页异常：函数先通过 `do_sync_mmap_readahead()` 尝试阻塞式预读，再调用 `__filemap_get_folio()`，检查能否取回刚读入的页簇；若预读失败，则由后者分配一个页簇，供填入磁盘数据。

<!-- src: P0674-04 -->
注意，在此期间，函数通过 `filemap_invalidate_lock_shared()` 获取失效锁，以防与页簇截断和失效操作发生竞争。后面对代码的详细考察会进一步解释。

<!-- src: P0674-05 -->
如果这一步失败，就意味着内存不足。因此，函数根据是否已释放 `struct mm_struct->mmap_lock` 作出不同处理：若已经释放，则以 `VM_FAULT_RETRY` 解决这次缺页异常，以便重新获取该锁再试（前提是尚未重试过一次）；否则以 `VM_FAULT_OOM` 表示内存不足。

<!-- src: P0674-06 -->
如果函数的这一部分成功，就进入图 9-7 所示的后续处理阶段。

![PDF 物理页 674 的原页快照](../images/page-0674-vector-snapshot.png)

<!-- page: 675 -->

<!-- src: P0675-01; Figure 9-7 checked against PDF snapshot -->
图 9-7 从图 9-6 的成功路径接入：先由 `lock_folio_maybe_drop_mmap()` 锁定页簇。若页簇已被截断，就回到图 9-6 的 `retry_find`；若未截断，则检查页簇是否为最新状态。若不是，且尚未持有失效锁，就返回 `retry_find`；若已持有失效锁，就转到图 9-8 的 `page_not_uptodate`。若页簇为最新状态，还要确认其索引仍有效；无效则返回 `SIGBUS`，有效则完成缺页处理并设置 `VM_FAULT_LOCKED` 标志。

<!-- src: P0675-02 -->
图 9-7：`filemap_fault()` 的后续处理

![PDF 物理页 675 的图 9-7 原页快照](../images/page-0675-vector-snapshot.png)

<!-- src: P0675-03 -->
这里必须锁定页簇，以保证它保持稳定，不会正被更新或截断。由于这些操作可能需要较长时间，如果锁发生争用，就会释放 `struct mm_struct->mmap_lock`；这一过程由 `lock_folio_maybe_drop_mmap()` 完成。

<!-- src: P0675-04 -->
取得锁后，需要检查等待期间底层状态是否发生变化。若发生变化，就通过 `retry_find` 标签重新查找页簇（如果尚未持有失效锁，还要获取该锁）。

<!-- src: P0675-05 -->
其中有一个特殊边界情况：页簇不是“最新”的，即尚未从磁盘完整取回。原因可能是预读未能取得数据，也可能是发生错误。这种情况在 `page_not_uptodate` 处处理，下方图 9-8 将予以说明。

<!-- src: P0675-06 -->
如果该页簇在文件中的索引无效（即已经发生截断，函数也考虑到了这一变化，但发现该索引落在文件末尾之外），就向进程发送 `SIGBUS` 信号。

<!-- src: P0675-07 -->
最后，如果一切正常，就完成操作，并通过 `VM_FAULT_LOCKED` 表明页簇仍处于锁定状态。

<!-- src: P0675-08 -->
下面通过图 9-8 考察 `filemap_fault()` 中 `page_not_uptodate` 标签所处理的页簇非最新状态情形。

<!-- page: 676 -->

<!-- src: P0676-01; Figure 9-8 checked against PDF snapshot -->
图 9-8 从图 9-7 接入，先通过 `filemap_read_folio()` 从磁盘读取页簇。若已经释放 `mmap_lock`，返回 `VM_FAULT_RETRY`；否则检查是否发生错误：有错误则向进程发送 `SIGBUS`，没有错误则返回图 9-6 的 `retry_find`。

<!-- src: P0676-02 -->
图 9-8：`filemap_fault()` 对页簇非最新状态的处理

![PDF 物理页 676 的图 9-8 原页快照](../images/page-0676-vector-snapshot.png)

<!-- src: P0676-03 -->
这个过程相对直接：通过 `filemap_read_folio()` 尝试显式读取页簇。无论是否发生错误，只要释放了 `struct mm_struct->mmap_lock`，就用 `VM_FAULT_RETRY` 表示应重试缺页异常（释放锁可能意味着此时映射甚至已不再有效）。

<!-- src: P0676-04 -->
如果没有释放锁，就检查是否发生错误；若有错误，则向进程发送 `SIGBUS`。否则，若页簇已成功取回，就跳到图 9-6 中的 `retry_find` 标签。

<!-- src: P0676-05 -->
简要考察过函数后，现在逐行详细分析 `filemap_fault()`。其开头部分见清单 9-35。

<!-- src: P0676-06; Listing 9-35 begins; exact source code -->
```text
3061 /**
3062   * filemap_fault - read in file data for page fault handling
3063   * @vmf:        struct vm_fault containing details of the fault
3064   *
3065   * filemap_fault() is invoked via the vma operations vector for a
3066   * mapped memory region to read in file data during a page fault.
3067   *
3068   * The goto's are kind of ugly, but this streamlines the normal case of having
3069   * it in the page cache, and handles the special cases reasonably without
3070   * having a lot of duplicated code.
3071   *
3072   * vma->vm_mm->mmap_lock must be held on entry.
3073   *
3074   * If our return value has VM_FAULT_RETRY set, it's because the mmap_lock
3075   * may be dropped before doing I/O or by lock_folio_maybe_drop_mmap().
```

<!-- page: 677 -->

<!-- src: P0677-01; Listing 9-35 continued; exact source code -->
```text
3076   *
3077   * If our return value does not have VM_FAULT_RETRY set, the mmap_lock
3078   * has not been released.
3079   *
3080   * We never return with VM_FAULT_RETRY and a bit from VM_FAULT_ERROR set.
3081   *
3082   * Return: bitwise-OR of %VM_FAULT_ codes.
3083   */
3084 vm_fault_t filemap_fault(struct vm_fault *vmf)
3085 {
3086          int error;
3087          struct file *file = vmf->vma->vm_file;
3088          struct file *fpin = NULL;
3089          struct address_space *mapping = file->f_mapping;
3090          struct inode *inode = mapping->host;
3091          pgoff_t max_idx, index = vmf->pgoff;
3092          struct folio *folio;
3093          vm_fault_t ret = 0;
3094          bool mapping_locked = false;
3095
3096          max_idx = DIV_ROUND_UP(i_size_read(inode), PAGE_SIZE);
3097          if (unlikely(index >= max_idx))
3098                  return VM_FAULT_SIGBUS;
```

<!-- src: P0677-02 -->
清单 9-35：`mm/filemap.c`：`filemap_fault()` 的初始化

<!-- src: P0677-03 -->
首先初始化变量。回顾 6.2 节，`struct vm_fault` 对象在缺页处理全过程中传递状态；函数返回类型为 `vm_fault_t` 的值，表示缺页处理的结果。

<!-- src: P0677-04 -->
函数通过 `i_size_read()` 取得 inode 指示的文件大小，并向上取整到系统的 `PAGE_SIZE`，得到文件后备映射中可引用的最大独占索引 `max_idx`。

<!-- src: P0677-05 -->
如果缺页位置在文件中的页偏移 `struct vm_fault->pgoff` 等于或超过 `max_idx`，此次缺页就越过了文件末尾，必须返回 `VM_FAULT_SIGBUS`，表示 `SIGBUS` 错误。

<!-- src: P0677-06; extractor misclassified prose as heading -->
下一步尝试从页缓存取得页簇，如清单 9-36 所示。

<!-- src: P0677-07; Listing 9-36 begins; exact source code; PDF text layer wraps comment -->
```text
3100           /*
3101           * Do we have something in the page cache already?
3102            */
3103          folio = filemap_get_folio(mapping, index);
3104          if (likely(folio)) {
3105                    /*
3106                   * We found the page, so try async readahead before waiting
for
3107                   * the lock.
3108                     */
3109                  if (!(vmf->flags & FAULT_FLAG_TRIED))
```

<!-- page: 678 -->

<!-- src: P0678-01; Listing 9-36 continued; exact source code -->
```text
3110                          fpin = do_async_mmap_readahead(vmf, folio);
3111                  if (unlikely(!folio_test_uptodate(folio))) {
3112                          filemap_invalidate_lock_shared(mapping);
3113                          mapping_locked = true;
3114                    }
3115          } else {
3116                  /* No page in the page cache at all */
3117                  count_vm_event(PGMAJFAULT);
3118                  count_memcg_event_mm(vmf->vma->vm_mm, PGMAJFAULT);
3119                  ret = VM_FAULT_MAJOR;
3120                  fpin = do_sync_mmap_readahead(vmf);
3121 retry_find:
3122                    /*
3123                   * See comment in filemap_create_folio() why we need
3124                   * invalidate_lock
3125                     */
3126                  if (!mapping_locked) {
3127                          filemap_invalidate_lock_shared(mapping);
3128                          mapping_locked = true;
3129                    }
3130                  folio = __filemap_get_folio(mapping, index,
3131                                            FGP_CREAT|FGP_FOR_MMAP,
3132                                                vmf->gfp_mask);
3133                  if (!folio) {
3134                          if (fpin)
3135                                  goto out_retry;
3136                          filemap_invalidate_unlock_shared(mapping);
3137                          return VM_FAULT_OOM;
3138                    }
3139           }
```

<!-- src: P0678-02 -->
清单 9-36：`mm/filemap.c`：`filemap_fault()` 从页缓存获取页簇

<!-- src: P0678-03 -->
函数调用 `filemap_get_folio()`（详见下文 9.5 节）尝试从页缓存取得页簇，并根据是否成功取得页簇决定下一步操作。

<!-- src: P0678-04 -->
当进程访问所映射的数据，而数据当前完全不在内存中时，就发生“主要”缺页异常；例如文件后备内存尚未存在于页缓存，或者匿名内存需要从交换空间调回。这两种情况的主要缺页异常都需要 I/O。

<!-- src: P0678-05 -->
相对地，“次要”缺页异常是指进程访问已经在 RAM 中、但尚未建立映射的内存时发生的缺页异常（例如新建的匿名页或 shmem 页的私有页簇，或页缓存中已有的页簇）。

<!-- src: P0678-06 -->
这里可以看到这一分类的实际应用：若页簇不在页缓存中，函数就为 `PGMAJFAULT` 事件类型增加统计值（次要缺页异常的数量可由 `PGFAULT` 事件计数减去 `PGMAJFAULT` 事件计数得到）。

<!-- page: 679 -->

<!-- src: P0679-01; NOTE -->
**注意**：可通过 `/proc/vmstat` 中的 `pgfault` 和 `pgmajfault` 条目查看系统范围内的缺页异常总数；它们分别输出 `PGFAULT` 和 `PGMAJFAULT` 的统计值。内存管理层的这些主要缺页计数器并非统计主要和次要缺页异常的唯一来源：例如，每个 `struct task_struct` 都维护 `min_flt` 和 `maj_flt` 统计值，可通过 `/proc/$pid/stat`（或更方便的 `ps` 命令）、`getrusage()` 等访问；`perf` 工具也会记录相关统计。这些值不会与系统范围的统计完全一致，因为它们由 `mm_account_fault()` 记账；例如，以 `FAULT_FLAG_TRIED` 标志表示已经重试过的次要缺页异常会被视为主要缺页异常。缺页处理的整体细节见 6.2 节。

<!-- src: P0679-02 -->
更简单的情况是页簇已在页缓存中：无需进一步操作来提供底层内存。不过，仍有几个因素需要考虑。

<!-- src: P0679-03 -->
首先，如果这次缺页处理不是刚刚重试的（由 `FAULT_FLAG_TRIED` 标志判断），就尝试通过 `do_async_mmap_readahead()` 执行异步预读。

<!-- src: P0679-04 -->
之所以检查该标志，是因为此前尝试处理这次缺页异常并释放 `struct mm_struct->mmap_lock` 时，会设置 `FAULT_FLAG_TRIED`。若确实释放过锁，此前的尝试就已经执行过这一步，再做一次会重复工作。

<!-- src: P0679-05 -->
`do_async_mmap_readahead()` 执行的异步预读会尝试以异步方式将预计用户很快要访问的数据读入页缓存。9.7 节将详细说明其工作方式。

<!-- src: P0679-06 -->
接着检查页簇是否不是最新的，也就是没有设置 `PG_uptodate` 标志。磁盘数据读入并填充页簇时会设置该标志。不过，既然该页簇已存在于页缓存中，而此时我们尚未锁住它，出现这种情况的唯一原因可能是正发生失效操作（例如缓存页已不再代表文件内容，需要更新）。

<!-- src: P0679-07 -->
此时调用 `filemap_invalidate_lock_shared()` 获取 `struct address_space->invalidate_lock`，以便与其他失效操作及可能与失效操作发生竞争的操作同步。并将 `mapping_locked` 设为 `true`，记录之后需要释放这把锁。

<!-- src: P0679-08 -->
若在页缓存中找不到页簇，就更新统计信息以记下这一事实（并相应将返回值设为 `VM_FAULT_MAJOR`），然后通过 `do_sync_mmap_readahead()` 执行同步预读，尝试填充页缓存（详情见 9.7 节）。

<!-- src: P0679-09; NOTE -->
**注意**：即便执行预读，也不一定真的从磁盘取得页簇。例如，用户通过 `madvise()` 指定 `MADV_RANDOM`，声明某段内存是随机访问的，预读就会中止。下面将看到此时怎样取得数据。

<!-- page: 680 -->

<!-- src: P0680-01 -->
这个函数以及上文讨论的异步预读函数都会返回一个 `struct file` 对象 `fpin`。这个值代表什么？

<!-- src: P0680-02 -->
I/O 是耗时操作，因此我们倾向于不在整个过程中持有 `struct mm_struct->mmap_lock` 信号量，以免其他线程需要获取写锁时造成争用（这是读写信号量，多个读操作可并行进行，但写操作独占）。

<!-- src: P0680-03 -->
若释放这把锁，就必须维持文件的引用计数，确保在锁被释放期间文件不会从我们脚下消失。因此，每个可能释放该锁的函数都接受并返回一个 `fpin` 参数。

<!-- src: P0680-04 -->
函数检查传入的 `fpin`，判断文件是否已被固定（这意味着锁已释放）。若尚未固定，就调用 `get_file()`，增加 `struct file->f_count` 引用计数；返回的文件对象赋给局部变量 `fpin`。

<!-- src: P0680-05 -->
同步预读完成后，若尚未持有 `struct address_space->invalidate_lock`，就通过 `filemap_invalidate_lock_shared()` 获取它；同时再次设置 `mapping_locked`，记录已持有该锁。

<!-- src: P0680-06 -->
这样做是因为接下来要调用 `__filemap_get_folio()`，并设置 `FGP_CREAT`：若没有现有页簇，就要创建新页簇供填入磁盘数据；因此必须确保创建页簇与使页簇失效之间不会发生竞争。

<!-- src: P0680-07; NOTE -->
**注意**：下文 9.5 节会更详细地讨论这段逻辑。此处只需注意：如果 `__filemap_get_folio()` 通过 `filemap_alloc_folio()` 分配新页簇，并通过 `filemap_add_folio()` 将它放入页缓存，该页簇的引用计数会是 1。因此，如果后续逻辑认定它不能满足此次缺页异常（例如文件截断与缺页处理发生竞争），清理阶段就会调用 `folio_put()`，导致页簇被释放。

<!-- src: P0680-08 -->
上面的同步预读很可能已经从磁盘取得页簇；不过，若发生错误或预读因其他原因没有继续，也可能尚未取得。

<!-- src: P0680-09 -->
原因可能是错误，也可能是用户通过 `madvise()` 和 `MADV_RANDOM` 将内存标为随机访问（使虚拟内存区域 VMA 带有 `VM_RAND_READ` 标志）等情况。此时根本不会执行预读。

<!-- src: P0680-10; source has unclosed parenthesis -->
无论如何，函数都必须能够取得页簇：它可能来自预读操作，也可能是刚分配、尚未标记为最新状态的新页簇（如何真正读入这些数据，将在下面清单 9-37 附近的讨论中说明）。

<!-- src: P0680-11 -->
如果 `__filemap_get_folio()` 无法按需取得页簇，尽管 `FGP_CREAT` 要求在找不到现有页簇时创建一个，就说明发生了内存不足。

<!-- src: P0680-12a; paragraph continues on next physical page -->
如果取得了 `fpin`，表明锁已释放，就可以在返回值中加入

<!-- page: 681 -->

<!-- src: P0680-12b; continuation of previous paragraph; extractor misclassified as heading -->
`VM_FAULT_RETRY`，让缺页处理重试；到那时可能已有更多内存可用（这一分支由稍后说明的 `out_retry` 标签处理）。

<!-- src: P0681-01; extractor misclassified prose as heading -->
否则，直接返回 `VM_FAULT_OOM`，表示发生内存不足，缺页处理无法继续。

<!-- src: P0681-02; extractor misclassified prose as heading -->
考虑完这些情况后，还有后续处理要做，如清单 9-37 所示。

<!-- src: P0681-03; Listing 9-37 begins; exact source code -->
```text
3141          if (!lock_folio_maybe_drop_mmap(vmf, folio, &fpin))
3142                  goto out_retry;
3143
3144          /* Did it get truncated? */
3145          if (unlikely(folio->mapping != mapping)) {
3146                  folio_unlock(folio);
3147                  folio_put(folio);
3148                  goto retry_find;
3149           }
3150          VM_BUG_ON_FOLIO(!folio_contains(folio, index), folio);
3151
3152           /*
3153           * We have a locked page in the page cache, now we need to check
3154           * that it's up-to-date. If not, it is going to be due to an error.
3155            */
3156          if (unlikely(!folio_test_uptodate(folio))) {
3157                    /*
3158                   * The page was in cache and uptodate and now it is not.
3159                   * Strange but possible since we didn't hold the page lock all
3160                   * the time. Let's drop everything get the invalidate lock and
3161                   * try again.
3162                     */
3163                  if (!mapping_locked) {
3164                          folio_unlock(folio);
3165                          folio_put(folio);
3166                          goto retry_find;
3167                    }
3168                  goto page_not_uptodate;
3169           }
3170
3171           /*
3172           * We've made it this far and we had to drop our mmap_lock, now is the
3173           * time to return to the upper layer and have it re-find the vma and
3174           * redo the fault.
3175            */
3176          if (fpin) {
3177                  folio_unlock(folio);
3178                  goto out_retry;
3179           }
3180          if (mapping_locked)
3181                  filemap_invalidate_unlock_shared(mapping);
```

<!-- page: 682 -->

<!-- src: P0682-01; Listing 9-37 continued; exact source code -->
```text
3182
3183           /*
3184           * Found the page and have a reference on it.
3185           * We must recheck i_size under page lock.
3186            */
3187          max_idx = DIV_ROUND_UP(i_size_read(inode), PAGE_SIZE);
3188          if (unlikely(index >= max_idx)) {
3189                  folio_unlock(folio);
3190                  folio_put(folio);
3191                  return VM_FAULT_SIGBUS;
3192           }
3193
3194          vmf->page = folio_file_page(folio, index);
3195          return ret | VM_FAULT_LOCKED;
```

<!-- src: P0682-02 -->
清单 9-37：`mm/filemap.c`：`filemap_fault()` 的后续处理

<!-- src: P0682-03 -->
首先，在把页簇返回给通用缺页处理逻辑之前，必须锁住它。函数通过 `lock_folio_maybe_drop_mmap()` 完成此事。若该页簇因底层 I/O 正在进行而已被锁定，这个函数会尝试通过 `maybe_unlock_mmap_for_io()` 释放 `struct mm_struct->mmap_lock`。无论如何，它都会尝试获取页簇锁（必要时等待）。

<!-- src: P0682-04 -->
如果成功，就继续；否则，尝试重试缺页处理，返回 `VM_FAULT_RETRY`（见下面的清单 9-39）。

<!-- src: P0682-05; source says 'as a hole' -->
9.11 节将详细考察该函数以及整个页簇加锁机制。

<!-- src: P0682-06 -->
现在已锁住页簇，可以确定它是否处于良好、稳定的状态。首先检查它是否被截断，即文件大小是否缩小，致使该页簇不再属于这个文件映射。

<!-- src: P0682-07 -->
按照惯例，这会由 `struct folio->mapping` 字段被设为 `NULL` 表示（例如在 `page_cache_delete()` 中）。

<!-- src: P0682-08 -->
该字段的任何改变都必须在持有页簇锁时进行，因此现在持有这把锁，就能确定该字段会保持稳定。

<!-- src: P0682-09 -->
由于理论上该页簇在截断之后还可能重新关联到另一个映射，函数只检查其 `mapping` 是否仍与此前相同。若不同，就解锁并减少页簇引用计数，再到上面清单 9-36 的 `retry_find` 重新查找或创建页簇；这一次一定会建立失效锁。

<!-- src: P0682-10 -->
函数通过 `folio_contains()` 执行一项 `CONFIG_DEBUG_VM` 合理性检查，确保页簇确实位于预期索引。

<!-- src: P0682-11 -->
接下来检查该页簇与磁盘数据是否一致，即是否带有页簇标志 `PG_uptodate`。代码注释有些误导，似乎只有“错误”才会造成非最新状态；但从 `do_sync_mmap_readahead()` 可知，其他条件也可能造成这种情况，例如用户通过 `madvise()` 和 `MADV_RANDOM` 将该区域指定为随机访问，或者连续发生缓存未命中。

<!-- page: 683 -->

<!-- src: P0683-01 -->
如果页簇确实不是最新状态，就先检查是否持有失效锁 `struct address_space->invalidate_lock`。若未持有，就解锁页簇并减少其引用计数，跳到 `retry_find`（见上文清单 9-37），在持有失效锁的情况下重试，以处理可能的竞争。

<!-- src: P0683-02 -->
若已持有该锁，就主动通过 `page_not_uptodate` 标签尝试从磁盘读取页簇；其代码在下文清单 9-38 后讨论。完成后会重试该操作。

<!-- src: P0683-03 -->
到此已取得正确的页簇。但如果为了来到这一步而释放过 `struct mm_struct->mmap_lock`，就无法确定虚拟映射仍然存在，因此必须通过返回 `VM_FAULT_RETRY` 告知通用缺页处理程序重试。函数为此先解锁页簇，再跳到下文清单 9-39 所述的 `out_retry`。

<!-- src: P0683-04 -->
现在已确定页簇符合预期，于是通过 `filemap_invalidate_unlock_shared()` 释放失效锁。

<!-- src: P0683-05 -->
解决缺页异常前，还必须做最后一次检查：若文件在页簇被锁住之前发生过截断，该页簇的索引是否仍位于文件大小范围内？

<!-- src: P0683-06 -->
如果不在范围内，就解锁页簇、减少其引用计数，并返回 `VM_FAULT_SIGBUS`，表示应向进程发送 `SIGBUS` 信号。

<!-- src: P0683-07 -->
最后，既然页簇正确，就能解决缺页异常。函数通过 `folio_file_page()` 按索引找出页簇中对应的子页，将其设为解决缺页异常的 `struct page`，并在返回值中设置 `VM_FAULT_LOCKED`，表示页簇仍被锁定。

<!-- src: P0683-08 -->
接着考察代码对边界情况的处理，如清单 9-38 所示。

<!-- src: P0683-09; Listing 9-38; exact source code -->
```text
3197 page_not_uptodate:
3198           /*
3199           * Umm, take care of errors if the page isn't up-to-date.
3200           * Try to re-read it _once_. We do this synchronously,
3201           * because there really aren't any performance issues here
3202           * and we need to check for errors.
3203            */
3204          fpin = maybe_unlock_mmap_for_io(vmf, fpin);
3205          error = filemap_read_folio(file, mapping->a_ops->read_folio, folio);
3206          if (fpin)
3207                  goto out_retry;
3208          folio_put(folio);
3209
3210          if (!error || error == AOP_TRUNCATED_PAGE)
3211                  goto retry_find;
3212          filemap_invalidate_unlock_shared(mapping);
3213
3214          return VM_FAULT_SIGBUS;
```

<!-- page: 684 -->

<!-- src: P0684-01 -->
清单 9-38：`mm/filemap.c`：`filemap_fault()` 中页簇非最新状态的情形

<!-- src: P0684-02 -->
只有在上述清单 9-37 中，页簇不是最新状态、但已持有失效锁 `struct address_space->invalidate_lock` 时，才会到达这里。这表示没有执行预读（例如内存被标记为随机访问，或发生错误），因此必须直接读取页簇。

<!-- src: P0684-03 -->
再次尝试 I/O 之前，函数通过 `maybe_unlock_mmap_for_io()`（见清单 6-41）尝试释放 `struct mm_struct->mmap_lock`，以免虚拟地址空间在整个操作期间实际上只能被读取。之后，函数通过 `filemap_read_folio()`（见清单 9-56）直接尝试将数据读入页簇；该函数封装文件系统指定的 `struct address_space->a_ops->read_folio()`（`struct address_space_operations` 回调集的一部分），在重试后清除错误并检查页簇已是最新状态。读取以同步方式进行：函数通过 `folio_wait_locked_killable()` 等待读操作释放页簇锁。

<!-- src: P0684-04 -->
有关该函数及一般情况下如何将页簇从磁盘读入页缓存的详细分析，参见 9.6 节；等待逻辑详见 9.11 节。

<!-- src: P0684-05; source has 'qas' typo -->
若 `fpin` 已设置，表示释放过 `struct mm_struct->mmap_lock`，就跳到 `out_retry` 标签（在下文清单 9-39 后讨论），告知通用缺页处理程序重试：此时所需页簇可能已读入页缓存，也可能观察到了可以通过重试避开的错误。（无论是哪种情况都必须重试，因为映射本身可能已不存在。）

<!-- src: P0684-06 -->
若始终持有锁，先通过 `folio_put()` 解除对页簇的固定，再检查是否发生错误：如果没有错误，或者错误为 `AOP_TRUNCATED_PAGE`，表示页簇可能只是被截断，就跳到上述清单 9-36 的 `retry_find` 标签。

<!-- src: P0684-07 -->
最后，如果出现无法恢复的错误，函数释放失效锁，并返回 `VM_FAULT_SIGBUS`，表明这次访问无效，调用进程应收到 `SIGBUS` 信号。

<!-- src: P0684-08 -->
最后一个边界情况见清单 9-39。

<!-- src: P0684-09; Listing 9-39 begins; exact source code; PDF text layer wraps comment -->
```text
3216 out_retry:
3217           /*
3218           * We dropped the mmap_lock, we need to return to the fault handler to
3219           * re-find the vma and come back and find our hopefully still
populated
3220           * page.
3221            */
3222          if (folio)
3223                  folio_put(folio);
3224          if (mapping_locked)
```

<!-- page: 685 -->

<!-- src: P0685-01; Listing 9-39 continued; exact source code -->
```text
3225                  filemap_invalidate_unlock_shared(mapping);
3226          if (fpin)
3227                  fput(fpin);
3228          return ret | VM_FAULT_RETRY;
3229 }
```

<!-- src: P0685-02 -->
清单 9-39：`mm/filemap.c`：`filemap_fault()` 的重试情形

<!-- src: P0685-03 -->
执行到此处时，`struct mm_struct->mmap_lock` 已释放。因此，发生缺页异常的内存可能在此期间发生变化，当前缺页处理不能继续，必须重试。

<!-- src: P0685-04 -->
首先，函数通过 `folio_put()` 减少页簇引用计数，撤销固定；若持有失效锁，则通过 `filemap_invalidate_unlock_shared()` 释放；再通过 `fput()` 解除对 `struct file` 的固定。

<!-- src: P0685-05 -->
然后在返回值中设置 `VM_FAULT_RETRY`，表示必须重试缺页处理。

<!-- src: P0685-06 -->
## 9.5 读取页缓存条目

<!-- src: P0685-07 -->
有多条路径可以从页缓存读取页簇。它们的差别在于：是仅尝试从页缓存读取——如果条目尚不在缓存中，就报告找不到；还是尝试将数据读入页缓存——如果条目尚不在缓存中，就从磁盘读取页簇，放入页缓存后再返回。

<!-- src: P0685-08 -->
此外，还可以选择从页缓存读取；若不存在相应条目，则创建一个页缓存条目，将其标为“非最新”（即尚未从磁盘读入），但暂不继续读取。下面分别考察：

<!-- src: P0685-09; source prose conflicts with subsequent exceptional-entry description -->
**从页缓存批量读取页簇**：如果不希望将数据读入页缓存，而只想读取其中已有的内容（不存在的条目报告缺失），就使用 `filemap_get_folios()`、`find_get_entries()` 和 `find_lock_entries()` 等函数。这些函数不返回不存在的条目。下文 9.5.1 节将考察这一情形。

<!-- src: P0685-10 -->
**将一批页簇读入页缓存**：如果需要读取一批页簇，已有的从页缓存取出，不在缓存中的则从磁盘读入页缓存，就使用上文 9.3 节 `filemap_read()` 调用的 `filemap_get_pages()`。它从页缓存读取指定范围的页簇；若不存在，就从磁盘读取，并在必要时执行预读。下文 9.5.2 节将说明。

<!-- src: P0685-11a; paragraph continues on next physical page -->
**从页缓存读取单个页簇**：`filemap_get_folio()` 只检查页簇是否在缓存中；若存在就取得，若不存在就返回错误。它封装 `__filemap_get_folio()` 并且不传入标志；后者在其他地方也会被直接调用。如果向 `__filemap_get_folio()` 传入 `FGP_CREAT`，而页缓存中没有相应页簇，就分配一个页簇，并将这个新

<!-- page: 686 -->

<!-- src: P0685-11b; continuation of previous paragraph -->
分配的页簇加入页缓存。它尚未标为最新状态，因此仍须从磁盘读取后才能使用。下文 9.5.3 节将考察这一情形。

<!-- src: P0686-01; extractor misclassified prose as heading -->
**将单个页簇读入页缓存**：一些文件系统、驱动程序及其他内核组件需要从页缓存读取单个页簇，最终会调用 `do_read_cache_folio()` 完成此事；下文 9.5.4 节将考察。

<!-- src: P0686-02; extractor misclassified prose as heading; source references Section 12.2.1 -->
最后，12.2.1 节将考察把页簇实际加入页缓存的机制。

<!-- src: P0686-03 -->
真正从磁盘执行读取的函数见 9.6 节；预读见 9.7 节。

<!-- src: P0686-04 -->
### 9.5.1 从页缓存批量读取页簇

<!-- src: P0686-05 -->
我们经常只需要从页缓存取得已有条目对应的页簇，也就是先前已从磁盘读入、目前已存在于页缓存中的条目。`find_get_entries()` 正是为此而设，如清单 9-40 所示。

<!-- src: P0686-06; Listing 9-40 begins; exact source code -->
```text
2036 /**
2037   * find_get_entries - gang pagecache lookup
2038   * @mapping:    The address_space to search
2039   * @start:      The starting page cache index
2040   * @end:        The final page index (inclusive).
2041   * @fbatch:     Where the resulting entries are placed.
2042   * @indices:    The cache indices corresponding to the entries in @entries
2043   *
2044   * find_get_entries() will search for and return a batch of entries in
2045   * the mapping.  The entries are placed in @fbatch.  find_get_entries()
2046   * takes a reference on any actual folios it returns.
2047   *
2048   * The entries have ascending indexes.  The indices may not be consecutive
2049   * due to not-present entries or large folios.
2050   *
2051   * Any shadow entries of evicted folios, or swap entries from
2052   * shmem/tmpfs, are included in the returned array.
2053   *
2054   * Return: The number of entries which were found.
2055   */
2056 unsigned find_get_entries(struct address_space *mapping, pgoff_t start,
2057                  pgoff_t end, struct folio_batch *fbatch, pgoff_t *indices)
2058 {
2059          XA_STATE(xas, &mapping->i_pages, start);
2060          struct folio *folio;
2061
2062          rcu_read_lock();
2063          while ((folio = find_get_entry(&xas, end, XA_PRESENT)) != NULL) {
```

<!-- page: 687 -->

<!-- src: P0687-01; Listing 9-40 continued; exact source code -->
```text
2064                  indices[fbatch->nr] = xas.xa_index;
2065                  if (!folio_batch_add(fbatch, folio))
2066                          break;
2067           }
2068          rcu_read_unlock();
2069
2070          return folio_batch_count(fbatch);
2071 }
```

<!-- src: P0687-02 -->
清单 9-40：`mm/filemap.c`：`find_get_entries()`

<!-- src: P0687-03 -->
该函数遍历页缓存条目的 xarray（位于 `struct address_space->i_pages`），找出从 `start` 到 `end`（含两端）的页范围内的所有页簇，也就是页缓存条目中包含指定范围各页的已存在页簇。它将这些页簇放入 `fbatch` 指定的 `struct folio_batch`，最多放入标准页簇批次大小 `PAGEVEC_SIZE` 个，即 15 个页簇。

<!-- src: P0687-04 -->
由于遍历范围内可能存在未驻留页簇，还需要一种方式指出批次中的每个条目对应哪些页偏移。因此，参数 `indices` 传入一个大小为 `PAGEVEC_SIZE` 的页偏移数组的指针。

<!-- src: P0687-05 -->
每个条目由 `find_get_entry()` 定位；遍历 xarray 的状态则由经 `XA_STATE()` 初始化的 `struct xa_state` 变量 `xas` 在调用之间传递。

<!-- src: P0687-06 -->
函数还返回“特殊”条目：它们是数值条目而不是指针条目，表示页簇已被移除。调用方应通过 `xa_is_value()` 检测并处理它们。整个操作在 RCU 锁保护下执行，以防其他线程在此期间操作页簇。

<!-- src: P0687-07 -->
函数返回的每个实际页簇，其引用计数都会先增加。

<!-- src: P0687-08 -->
清单 9-41 展示 `find_get_entry()`。

<!-- src: P0687-09; Listing 9-41 begins; exact source code -->
```text
2001 static inline struct folio *find_get_entry(struct xa_state *xas, pgoff_t max,
2002                  xa_mark_t mark)
2003 {
2004          struct folio *folio;
2005
2006 retry:
2007          if (mark == XA_PRESENT)
2008                  folio = xas_find(xas, max);
2009           else
2010                  folio = xas_find_marked(xas, max, mark);
2011
2012          if (xas_retry(xas, folio))
2013                  goto retry;
2014           /*
2015           * A shadow entry of a recently evicted page, a swap
2016           * entry from shmem/tmpfs or a DAX entry.  Return it
```

<!-- page: 688 -->

<!-- src: P0688-01; Listing 9-41 continued; exact source code -->
```text
2017           * without attempting to raise page count.
2018            */
2019          if (!folio || xa_is_value(folio))
2020                  return folio;
2021
2022          if (!folio_try_get_rcu(folio))
2023                  goto reset;
2024
2025          if (unlikely(folio != xas_reload(xas))) {
2026                  folio_put(folio);
2027                  goto reset;
2028           }
2029
2030          return folio;
2031 reset:
2032          xas_reset(xas);
2033          goto retry;
2034 }
```

<!-- src: P0688-02 -->
清单 9-41：`mm/filemap.c`：`find_get_entry()`

<!-- src: P0688-03 -->
虽然该函数可以通过 `xas_find_marked()` 查找带特定 xarray 标记的条目，但这里只考察 `mark` 设为 `XA_PRESENT`、即查找已存在页簇的情况。

<!-- src: P0688-04; source refers to Listing 9-47 above, which appears later -->
余下逻辑类似于上文清单 9-47 的 `filemap_get_read_batch()`，不过与 `mapping_get_entry()` 最为接近。为了避免重复，相关说明留到下文清单 9-52 附近，以及围绕清单 9-51 对整个无锁页缓存协议的讨论。

<!-- src: P0688-05 -->
如果希望按这种方式取得页簇，并且还要锁定它们，就需要额外的处理。`find_lock_entries()` 提供了这种能力，如下面清单 9-42 所示。9.9.4 节讨论的缓存清除逻辑会在清单 9-116 的 `invalidate_mapping_pagevec()` 中使用它。

<!-- src: P0688-06; Listing 9-42 begins; exact source code -->
```text
2073 /**
2074   * find_lock_entries - Find a batch of pagecache entries.
2075   * @mapping:    The address_space to search.
2076   * @start:      The starting page cache index.
2077   * @end:        The final page index (inclusive).
2078   * @fbatch:     Where the resulting entries are placed.
2079   * @indices:    The cache indices of the entries in @fbatch.
2080   *
2081   * find_lock_entries() will return a batch of entries from @mapping.
2082   * Swap, shadow and DAX entries are included.  Folios are returned
2083   * locked and with an incremented refcount.  Folios which are locked
2084   * by somebody else or under writeback are skipped.  Folios which are
2085   * partially outside the range are not returned.
```

<!-- page: 689 -->

<!-- src: P0689-01; Listing 9-42 continued; exact source code -->
```text
2086   *
2087   * The entries have ascending indexes.  The indices may not be consecutive
2088   * due to not-present entries, large folios, folios which could not be
2089   * locked or folios under writeback.
2090   *
2091   * Return: The number of entries which were found.
2092   */
2093 unsigned find_lock_entries(struct address_space *mapping, pgoff_t start,
2094                  pgoff_t end, struct folio_batch *fbatch, pgoff_t *indices)
2095 {
2096          XA_STATE(xas, &mapping->i_pages, start);
2097          struct folio *folio;
2098
2099          rcu_read_lock();
2100          while ((folio = find_get_entry(&xas, end, XA_PRESENT))) {
2101                  if (!xa_is_value(folio)) {
2102                          if (folio->index < start)
2103                                  goto put;
2104                          if (folio->index + folio_nr_pages(folio) - 1 > end)
2105                                  goto put;
2106                          if (!folio_trylock(folio))
2107                                  goto put;
2108                          if (folio->mapping != mapping ||
2109                              folio_test_writeback(folio))
2110                                  goto unlock;
2111                          VM_BUG_ON_FOLIO(!folio_contains(folio, xas.xa_index),
2112                                              folio);
2113                    }
2114                  indices[fbatch->nr] = xas.xa_index;
2115                  if (!folio_batch_add(fbatch, folio))
2116                          break;
2117                  continue;
2118 unlock:
2119                  folio_unlock(folio);
2120 put:
2121                  folio_put(folio);
2122           }
2123          rcu_read_unlock();
2124
2125          return folio_batch_count(fbatch);
2126 }
```

<!-- src: P0689-02 -->
清单 9-42：`mm/filemap.c`：`find_lock_entries()`

<!-- src: P0689-03a; paragraph continues on next physical page -->
该函数与 `find_get_entries()` 类似，只是还会锁定找到的页簇（但不会等待锁，而只会乐观地尝试取得每个页簇的锁）。与前者一样，由于可能跳过未驻留页簇，或遇到

<!-- page: 690 -->

<!-- src: P0689-03b; continuation of previous paragraph -->
跨越多个页的复合页簇，因此必须返回页偏移索引。找到的所有页簇，其引用计数当然都会增加。

<!-- src: P0690-01 -->
`find_lock_entries()` 的调用方可能面对复合页簇，所以必须确保取回的每个页簇确实完整落在指定范围内（页偏移从 `start` 到 `end`，含两端）：检查每个 `struct folio->index` 位于所需范围内，且页簇不会越过其终点。

<!-- src: P0690-02 -->
关键是，函数不会等待页簇解锁，而只通过 `folio_trylock()` 推测性地尝试获取锁。若页簇已经锁住，就跳过它。

<!-- src: P0690-03 -->
安全地锁住后，还要比较 `struct folio->mapping` 与 `mapping`，确认页簇没有被截断，也没有随后被重新分配并附着到另一页缓存条目。此外，正在回写的页簇也不会返回（详情见回写一章）。

<!-- src: P0690-04 -->
最后，在将页簇加入批次之前，函数执行一项 `CONFIG_DEBUG_VM` 合理性检查，确保页簇索引正确。

<!-- src: P0690-05 -->
`filemap_get_folios()` 取得页簇的方式与 `find_get_entry()` 相似，但它不返回索引，会跳过特殊值，并且在批次已满时更新 `start` 参数（这里传入的是指针），使其指向接下来待检查页簇的起点。

<!-- src: P0690-06; source says overhang start and beginning, likely typo -->
与 `find_lock_entries()` 不同，它允许页簇超出输入范围的起点和开头。清单 9-43 展示该函数（省略不属于本书讨论范围的 hugetlb 逻辑）。

<!-- src: P0690-07; Listing 9-43 begins; exact source code -->
```text
2128 /**
2129   * filemap_get_folios - Get a batch of folios
2130   * @mapping:    The address_space to search
2131   * @start:      The starting page index
2132   * @end:        The final page index (inclusive)
2133   * @fbatch:     The batch to fill.
2134   *
2135   * Search for and return a batch of folios in the mapping starting at
2136   * index @start and up to index @end (inclusive).  The folios are returned
2137   * in @fbatch with an elevated reference count.
2138   *
2139   * The first folio may start before @start; if it does, it will contain
2140   * @start.  The final folio may extend beyond @end; if it does, it will
2141   * contain @end.  The folios have ascending indices.  There may be gaps
2142   * between the folios if there are indices which have no folio in the
2143   * page cache.  If folios are added to or removed from the page cache
2144   * while this is running, they may or may not be found by this call.
2145   *
2146   * Return: The number of folios which were found.
2147   * We also update @start to index the next folio for the traversal.
2148   */
2149 unsigned filemap_get_folios(struct address_space *mapping, pgoff_t *start,
2150                  pgoff_t end, struct folio_batch *fbatch)
2151 {
```

<!-- page: 691 -->

<!-- src: P0691-01; Listing 9-43 continued; exact source code -->
```text
2152          XA_STATE(xas, &mapping->i_pages, *start);
2153          struct folio *folio;
2154
2155          rcu_read_lock();
2156          while ((folio = find_get_entry(&xas, end, XA_PRESENT)) != NULL) {
2157                  /* Skip over shadow, swap and DAX entries */
2158                  if (xa_is_value(folio))
2159                          continue;
2160                  if (!folio_batch_add(fbatch, folio)) {
2161                          unsigned long nr = folio_nr_pages(folio);
...
2165                          *start = folio->index + nr;
2166                          goto out;
2167                    }
2168           }
2169
2170           /*
2171           * We come here when there is no page beyond @end. We take care to not
2172           * overflow the index @start as it confuses some of the callers. This
2173           * breaks the iteration when there is a page at index -1 but that is
2174           * already broken anyway.
2175            */
2176          if (end == (pgoff_t)-1)
2177                  *start = (pgoff_t)-1;
2178           else
2179                  *start = end + 1;
2180 out:
2181          rcu_read_unlock();
2182
2183          return folio_batch_count(fbatch);
2184 }
```

<!-- src: P0691-02 -->
清单 9-43：`mm/filemap.c`：`filemap_get_folios()`

<!-- src: P0691-03 -->
这个函数与前面讨论过的函数相似，所以我们不再逐项重复其逻辑；但请注意，当 `end` 之后不存在页时，它会谨慎处理这一情况。

<!-- src: P0691-04 -->
此类查找函数还有其他变体，例如 `find_get_pages_contig()` 和 `find_get_pages_range_tag()`。不过，它们大体上与我们已经考察的函数相似；到目前为止的讨论足以说明从页缓存中查找页簇的一般机制。

<!-- src: P0691-05 -->
### 9.5.2 将一批页簇读入页缓存

<!-- src: P0691-06 -->
我们先考察清单 9-44 中的 `filemap_get_pages()`（省略超出本书范围的、专用于 io_uring 的 `IOCB_WAITQ` 处理）。`filemap_read()` 使用该函数从页缓存取回一批页簇（见第 9.3 节和清单 9-30）。

<!-- page: 692 -->

<!-- src: P0692-01; Listing 9-44 begins; exact source code -->
```text
2546 static int filemap_get_pages(struct kiocb *iocb, struct iov_iter *iter,
2547                  struct folio_batch *fbatch)
2548 {
2549          struct file *filp = iocb->ki_filp;
2550          struct address_space *mapping = filp->f_mapping;
2551          struct file_ra_state *ra = &filp->f_ra;
2552          pgoff_t index = iocb->ki_pos >> PAGE_SHIFT;
2553          pgoff_t last_index;
2554          struct folio *folio;
2555          int err = 0;
2556
2557          last_index = DIV_ROUND_UP(iocb->ki_pos + iter->count, PAGE_SIZE);
2558 retry:
2559          if (fatal_signal_pending(current))
2560                  return -EINTR;
2561
2562          filemap_get_read_batch(mapping, index, last_index, fbatch);
2563          if (!folio_batch_count(fbatch)) {
2564                  if (iocb->ki_flags & IOCB_NOIO)
2565                          return -EAGAIN;
2566                  page_cache_sync_readahead(mapping, ra, filp, index,
2567                                  last_index - index);
2568                  filemap_get_read_batch(mapping, index, last_index, fbatch);
2569           }
2570          if (!folio_batch_count(fbatch)) {
2571                  if (iocb->ki_flags & (IOCB_NOWAIT | IOCB_WAITQ))
2572                          return -EAGAIN;
2573                  err = filemap_create_folio(filp, mapping,
2574                                  iocb->ki_pos >> PAGE_SHIFT, fbatch);
2575                  if (err == AOP_TRUNCATED_PAGE)
2576                          goto retry;
2577                  return err;
2578           }
2579
2580          folio = fbatch->folios[folio_batch_count(fbatch) - 1];
2581          if (folio_test_readahead(folio)) {
2582                  err = filemap_readahead(iocb, filp, mapping, folio, last_index
);
2583                  if (err)
2584                          goto err;
2585           }
2586          if (!folio_test_uptodate(folio)) {
...
2590                  err = filemap_update_page(iocb, mapping, iter, folio);
2591                  if (err)
2592                          goto err;
2593           }
```

<!-- page: 693 -->

<!-- src: P0693-01; Listing 9-44 continued; exact source code -->
```text
2594
2595          return 0;
2596 err:
2597          if (err < 0)
2598                  folio_put(folio);
2599          if (likely(--fbatch->nr))
2600                  return 0;
2601          if (err == AOP_TRUNCATED_PAGE)
2602                  goto retry;
2603          return err;
2604 }
```

<!-- src: P0693-02 -->
清单 9-44：`mm/filemap.c`：`filemap_get_pages()`

<!-- src: P0693-03 -->
我们根据 `struct kiocb` 参数 `iocb` 确定需要读取的页范围（有关这种类型的更多细节，见第 9.3 节；它实际上用于传递贯穿迭代器操作的状态）。

<!-- src: P0693-04 -->
我们使用 `struct kiocb->ki_pos` 字段确定文件中的当前位置，再将其右移 `PAGE_SHIFT` 位，得出必须从中开始读取的基本页索引，并存入 `index` 变量。

<!-- src: P0693-05 -->
整个读取操作最终由 `struct iov_iter` 对象控制，我们可以从其 `struct iov_iter->count` 字段得知还需读取多少字节。

<!-- src: P0693-06 -->
我们据此通过 `DIV_ROUND_UP()` 计算页索引范围的包含性上界（注意，如果索引落在页簇内部，我们会取得整个页簇）。

<!-- src: P0693-07; note -->
**注意** 由此产生的一个结果是：如果迭代器范围按页对齐，我们还会读取最后一个请求页之后的页簇。例如，若试图只读取一页，实际上会读取两页，而非一页。

<!-- src: P0693-08 -->
至此，我们有了此页缓存条目的 `struct address_space` 对象中的起点 `index`，以及所需读取范围的包含性上界 `last_index`；现在可以取回相应页簇，并将它们放入 `struct folio_batch` 对象 `fbatch`（有关页簇批次的更多内容，见第 11.7 节）。

<!-- src: P0693-09 -->
在继续这一操作之前，我们先检查进程是否有待处理的致命信号，因为接下来可能通过预读执行 I/O（见第 9.7 节）。若有，就提前退出并返回 `-EINTR` 错误码。

<!-- src: P0693-10 -->
我们通过 `filemap_get_read_batch()` 实际读取页缓存中的页；下文将在清单 9-47 中考察此函数。

<!-- src: P0693-11 -->
我们用 `folio_batch_count()` 检查是否取回了页簇。若没有，就尝试通过 `page_cache_sync_readahead()` 执行同步预读，除非迭代器指定了 `IOCB_NOIO` 标志，表示不允许 I/O（某些特定文件系统在适当的情形下使用此标志）；在这种情况下，我们直接返回 `EAGAIN` 错误，表示请求了 I/O，因此需要重复该操作。

<!-- page: 694 -->

<!-- src: P0694-01 -->
这个函数无条件地至少预读一页，即使读取以随机访问模式进行也是如此（与 `do_sync_mmap_readahead()` 不同），所以再次调用 `filemap_get_read_batch()` 时应能获得至少一个页簇。有关预读的一般讨论，见第 9.7 节。

<!-- src: P0694-02 -->
接下来我们遇到一种略微棘手的边界情形：即使执行了同步预读，仍未能取回页簇。

<!-- src: P0694-03; list item heading -->
**检查预读后是否确实取回了页簇**

<!-- src: P0694-04 -->
预读失败的原因可能是系统确实已耗尽内存（甚至可能正在处理一次 OOM 杀手事件），也可能是分配时使用的 GFP 标志（详见第 2.6 节）不允许进行分配。此外，即使尚未发生 OOM，极端的内存压力也可能阻止分配；例如，指定了 `GFP_NOFS`，而分配却需要访问文件系统。在这些情况下，释放内存与尝试读取它之间可能存在显著的竞争。

<!-- src: P0694-05; list item heading and text -->
**如果预读失败，非阻塞情形** 我们必须执行 I/O，因此首先检查是否指定了 `IOCB_NOWAIT`（或超出本书范围、由 io_uring 指定的 `IOCB_WAITQ`）标志。如果指定，就返回 `EAGAIN` 错误码，表示在不允许阻塞的情况下该操作会阻塞。

<!-- src: P0694-06; list item heading and text -->
**读取数据的最后尝试** 此时内存压力已十分严重，因此我们直接通过 `filemap_create_folio()` 尝试读入一个页簇。此函数既分配容纳所读数据的页簇，也从磁盘读取数据。

<!-- src: P0694-07; list item heading and text; extraction put heading in code fence -->
**检查截断** 如果 `filemap_create_folio()` 返回 `AOP_TRUNCATED_PAGE`，就表示页簇可能已被截断。这时跳回 `retry` 标签，重新尝试该操作。

<!-- src: P0694-08; list item heading and text -->
**退出** 最后，预读失败处理逻辑退出，并指明是否发生错误。我们已尽最大努力尝试取回单个页簇。

<!-- src: P0694-09 -->
下面在清单 9-45 中考察 `filemap_create_folio()`。

<!-- src: P0694-10; Listing 9-45 begins; exact source code -->
```text
2489 static int filemap_create_folio(struct file *file,
2490                  struct address_space *mapping, pgoff_t index,
2491                  struct folio_batch *fbatch)
2492 {
2493          struct folio *folio;
2494          int error;
2495
2496          folio = filemap_alloc_folio(mapping_gfp_mask(mapping), 0);
2497          if (!folio)
2498                  return -ENOMEM;
2499
2500           /*
```

<!-- page: 695 -->

<!-- src: P0695-01; Listing 9-45 continued; exact source code -->
```text
2501           * Protect against truncate / hole punch. Grabbing invalidate_lock
2502           * here assures we cannot instantiate and bring uptodate new
2503           * pagecache folios after evicting page cache during truncate
2504           * and before actually freeing blocks.  Note that we could
2505           * release invalidate_lock after inserting the folio into
2506           * the page cache as the locked folio would then be enough to
2507           * synchronize with hole punching. But there are code paths
2508           * such as filemap_update_page() filling in partially uptodate
2509           * pages or ->readahead() that need to hold invalidate_lock
2510           * while mapping blocks for IO so let's hold the lock here as
2511           * well to keep locking rules simple.
2512            */
2513          filemap_invalidate_lock_shared(mapping);
2514          error = filemap_add_folio(mapping, folio, index,
2515                          mapping_gfp_constraint(mapping, GFP_KERNEL));
2516          if (error == -EEXIST)
2517                  error = AOP_TRUNCATED_PAGE;
2518          if (error)
2519                  goto error;
2520
2521          error = filemap_read_folio(file, mapping->a_ops->read_folio, folio);
2522          if (error)
2523                  goto error;
2524
2525          filemap_invalidate_unlock_shared(mapping);
2526          folio_batch_add(fbatch, folio);
2527          return 0;
2528 error:
2529          filemap_invalidate_unlock_shared(mapping);
2530          folio_put(folio);
2531          return error;
2532 }
```

<!-- src: P0695-02 -->
清单 9-45：`mm/filemap.c`：`filemap_create_folio()`

<!-- src: P0695-03 -->
我们首先通过 `filemap_alloc_folio()` 分配一个页簇；若无法分配，就返回内存不足错误。随后，在通过 `filemap_add_folio()` 将新建的页簇加入页缓存之前，我们利用 `filemap_invalidate_lock_shared()`，围绕失效操作谨慎地安排锁的使用。第 12.2.1 节与清单 9-54 将考察 `filemap_add_folio()`。

<!-- src: P0695-04 -->
如果无法将该页簇加入页缓存，就带错误退出；若原因是截断造成的重复条目，则明确以 `AOP_TRUNCATED_PAGE` 表示。

<!-- src: P0695-05 -->
最后，我们通过 `filemap_read_folio()` 实际从磁盘读取。下文将在第 9.6 节和清单 9-56 中详细考察这个函数。

<!-- src: P0695-06a; paragraph continues on next physical page; extraction misclassified as heading -->
回到 `filemap_get_pages()`：处理完这个边界情况后，我们进入通常的情况，即 `filemap_get_read_batch()` 返回的批次。该批次最后一个页簇

<!-- page: 696 -->

<!-- src: P0695-06b; continuation of previous paragraph -->
含有特定的附加信息：它可能是进一步预读所需处理的最后一个页簇，也可能是后面那些页簇与磁盘内容尚不同步之前的最后一个页簇；后一种情况下，必须从磁盘读取那些页簇。

<!-- src: P0696-01; extraction misclassified as heading -->
第一种情况下，执行 `filemap_readahead()`；有关此函数，见第 9.7 节和清单 9-67。

<!-- src: P0696-02; extraction misclassified as heading -->
第二种情况下，执行 `filemap_update_page()`。下面在清单 9-46 中考察它（省略超出本书范围的 io_uring 专用逻辑以及会分散注意力的非等待处理）：

<!-- src: P0696-03; Listing 9-46 begins; exact source code -->
```text
2434 static int filemap_update_page(struct kiocb *iocb,
2435                  struct address_space *mapping, struct iov_iter *iter,
2436                  struct folio *folio)
2437 {
2438          int error;
...
2444                  filemap_invalidate_lock_shared(mapping);
...
2447          if (!folio_trylock(folio)) {
...
2452                          filemap_invalidate_unlock_shared(mapping);
2453                            /*
2454                           * This is where we usually end up waiting for a
2455                           * previously submitted readahead to finish.
2456                              */
2457                          folio_put_wait_locked(folio, TASK_KILLABLE);
2458                          return AOP_TRUNCATED_PAGE;
...
2463           }
2464
2465          error = AOP_TRUNCATED_PAGE;
2466          if (!folio->mapping)
2467                  goto unlock;
2468
2469          error = 0;
2470          if (filemap_range_uptodate(mapping, iocb->ki_pos, iter, folio))
2471                  goto unlock;
...
2477          error = filemap_read_folio(iocb->ki_filp, mapping->a_ops->read_folio,
2478                            folio);
2479          goto unlock_mapping;
2480 unlock:
2481          folio_unlock(folio);
2482 unlock_mapping:
2483          filemap_invalidate_unlock_shared(mapping);
2484          if (error == AOP_TRUNCATED_PAGE)
2485                  folio_put(folio);
2486          return error;
```

<!-- page: 697 -->

<!-- src: P0697-01; Listing 9-46 continued; exact source code -->
```text
2487 }
```

<!-- src: P0697-02 -->
清单 9-46：`mm/filemap.c`：`filemap_update_page()`

<!-- src: P0697-03 -->
我们先用 `filemap_invalidate_lock_shared()` 谨慎地对失效操作加锁，然后尝试锁定页簇，以便从磁盘读入数据。若锁存在竞争，就释放失效锁，并通过 `folio_put_wait_locked()` 在一次操作中完成页簇引用计数递减和等待锁释放。有关页簇加锁的整体情况，详见第 9.11 节。函数返回 `AOP_TRUNCATED_PAGE` 来表示发生了这种情况；其可能原因是截断。

<!-- src: P0697-04 -->
如果成功加锁，但 `struct folio->mapping` 字段为空，便说明发生了并发截断；因此返回 `AOP_TRUNCATED_PAGE`，指明这一情况。

<!-- src: P0697-05 -->
我们通过 `filemap_range_uptodate()` 检查页簇是否已是最新状态；这个函数会专门处理页簇属于迭代器范围的情形。若已是最新状态，就可以直接退出。

<!-- src: P0697-06 -->
否则，通过 `filemap_read_folio()` 从磁盘实际读取数据到页簇中。下文将在第 9.6 节和清单 9-56 中详细考察此函数。

<!-- src: P0697-07 -->
完成后，解锁页簇并返回所发生的任何错误。若无错误，页簇此时便已存在，且内容处于最新状态。

<!-- src: P0697-08 -->
回到 `filemap_get_pages()`：无论是否需要更新，若发生错误，就放弃对最后一个页簇的引用；如果此前至少成功处理了一个页簇，则将整个操作视为成功。否则，若错误表示可能发生了截断，就跳至 `retry` 标签；若无法处理任何页簇，最后返回相应错误。

<!-- src: P0697-09 -->
这一操作的主要工作由 `filemap_get_read_batch()` 完成。我们将在清单 9-47 中考察它。

<!-- src: P0697-10; Listing 9-47 begins; exact source code -->
```text
2337 /*
2338   * filemap_get_read_batch - Get a batch of folios for read
2339   *
2340   * Get a batch of folios which represent a contiguous range of bytes in
2341   * the file.  No exceptional entries will be returned.  If @index is in
2342   * the middle of a folio, the entire folio will be returned.  The last
2343   * folio in the batch may have the readahead flag set or the uptodate flag
2344   * clear so that the caller can take the appropriate action.
2345   */
2346 static void filemap_get_read_batch(struct address_space *mapping,
2347                  pgoff_t index, pgoff_t max, struct folio_batch *fbatch)
2348 {
2349          XA_STATE(xas, &mapping->i_pages, index);
2350          struct folio *folio;
2351
2352          rcu_read_lock();
2353          for (folio = xas_load(&xas); folio; folio = xas_next(&xas)) {
2354                  if (xas_retry(&xas, folio))
```

<!-- page: 698 -->

<!-- src: P0698-01; Listing 9-47 continued; exact source code -->
```text
2355                          continue;
2356                  if (xas.xa_index > max || xa_is_value(folio))
2357                          break;
2358                  if (xa_is_sibling(folio))
2359                          break;
2360                  if (!folio_try_get_rcu(folio))
2361                          goto retry;
2362
2363                  if (unlikely(folio != xas_reload(&xas)))
2364                          goto put_folio;
2365
2366                  if (!folio_batch_add(fbatch, folio))
2367                          break;
2368                  if (!folio_test_uptodate(folio))
2369                          break;
2370                  if (folio_test_readahead(folio))
2371                          break;
2372                  xas_advance(&xas, folio->index + folio_nr_pages(folio) - 1);
2373                  continue;
2374 put_folio:
2375                  folio_put(folio);
2376 retry:
2377                  xas_reset(&xas);
2378           }
2379          rcu_read_unlock();
2380 }
```

<!-- src: P0698-02 -->
清单 9-47：`mm/filemap.c`：`filemap_get_read_batch()`

<!-- src: P0698-03 -->
我们使用从页缓存映射的 `struct address_space` 对象取得的可扩展数组数据结构查找页簇（详见第 9.2 节）。

<!-- src: P0698-04 -->
整个过程中，我们传递一个由 `XA_STATE()` 初始化的 `struct xa_state` 对象。操作在 RCU 锁保护下进行；对 RCU 的讨论超出了本书范围。不过我们可以确定，在这种情况下，只要持有该锁，页簇就不会在我们脚下被移走。

<!-- src: P0698-05 -->
首先依据 `xas_retry()` 的结果检查是否需要重试：这些情况要求重新开始可扩展数组的遍历。该函数调用 `xas_reset()` 来重置遍历，所以此时只需继续循环。

<!-- src: P0698-06 -->
接下来考虑边界情况。这份清单很好地说明，在内存管理子系统中面对竞争条件必须何等谨慎，以及为了效率而允许多少操作保持在进行中的状态：

<!-- src: P0698-07; list item -->
**迭代是否已经结束？** 如果 `struct xa_state->xa_index` 超过包含性的最大索引 `max`，便已完成，随即退出。

<!-- src: P0698-08a; list item continues on next physical page -->
**条目是否为特殊条目？** 页缓存机制有时会使可扩展数组中存在“特殊”条目，也就是包含

<!-- page: 699 -->

<!-- src: P0698-08b; continuation of previous list item -->
值而非指针的条目。若确实如此（通过 `xa_is_value()` 检查），便说明该页簇已被逐出，因此必须中止操作（我们严格要求返回连续的条目）。

<!-- src: P0699-01; list item -->
**是否与失效／读取操作发生竞争？** 如果与一次失效操作及随后的另一次读取发生竞争，可能载入一个高阶页簇，而我们最终观察到一个尾页。这种情况由 `xa_is_sibling()` 标示，必须中止迭代。

<!-- src: P0699-02; list item -->
**页簇是否已释放？** 我们尝试通过 `folio_try_get_rcu()` 取得页簇的引用。不过，在准备释放时，页簇可能已被“冻结”（见内存回收一章）；RCU 不能对此提供保护，所以此时需要重试。

<!-- src: P0699-03; list item -->
**页簇是否移动了？** 我们终于可以稍微放松，因为已经取得该页簇的引用计数；不过与此同时它仍可能移动（或被移除），所以要通过 `xas_reload()` 重新载入该条目来检查。如果不是同一个页簇，就必须放弃引用，再次重复上述步骤。

<!-- src: P0699-04 -->
另见下文清单 9-51，其中会讨论 `filemap` 代码里一段与此高度相关的注释；该注释概述了无锁页缓存协议。

<!-- src: P0699-05 -->
排除这些边界情况之后，我们得到的页簇引用计数已经增加（即被固定），且其状态与预期相符，于是通过 `folio_batch_add()` 将它加入 `struct folio_batch`。

<!-- src: P0699-06 -->
接着，还必须考虑刚加入的页簇是否通过 `folio_test_uptodate()` 判定为与磁盘内容同步，以及通过 `folio_test_readahead()` 检查其预读标志是否未设置（该标志表示上一次预读停在这里，还需继续预读）。

<!-- src: P0699-07 -->
如果上述任一条件不满足，就必须返回调用方，让调用方处理，因此我们提前退出。

<!-- src: P0699-08 -->
最后，通过 `xas_advance()` 让 `struct xa_state` 越过所有尾页（如果该页簇为高阶页簇）。

<!-- src: P0699-09 -->
### 9.5.3 从页缓存读取单个页簇

<!-- src: P0699-10 -->
如第 9.4 节所述，处理缺页异常时，我们首先需要确定相应页簇是否在页缓存中；若在，就取回它。这通过清单 9-48 所示的 `filemap_get_folio()` 完成。

<!-- src: P0699-11; Listing 9-48 begins; exact source code -->
```text
516  /**
517   * filemap_get_folio - Find and get a folio.
518   * @mapping: The address_space to search.
519   * @index: The page index.
520   *
521   * Looks up the page cache entry at @mapping & @index.  If a folio is
522   * present, it is returned with an increased refcount.
523   *
524   * Otherwise, %NULL is returned.
```

<!-- page: 700 -->

<!-- src: P0700-01; Listing 9-48 continued; exact source code -->
```text
525   */
526  static inline struct folio *filemap_get_folio(struct address_space *mapping,
527                                          pgoff_t index)
528  {
529          return __filemap_get_folio(mapping, index, 0, 0);
530  }
```

<!-- src: P0700-02 -->
清单 9-48：`include/linux/pagemap.h`：`filemap_get_folio()`

<!-- src: P0700-03 -->
返回的页簇没有加锁；若其内容不是最新的，也不会从磁盘读取；若原先没有该页簇，也不会分配新页簇。主要工作交给 `__filemap_get_folio()`；这个函数的行为具有很大的灵活性，见清单 9-49（省略下文将描述的标志注释，以及超出本书范围的空闲页处理）。

<!-- src: P0700-04 -->
此外，调用 `__filemap_get_folio()` 时还可以传入一组标志，以细致控制页簇的取得方式，以及在页簇不存在时是否分配新页簇并将其加入页缓存（上文第 9.4 节所述的 `filemap_fault()` 处理缺页异常时便会这样做）。

<!-- src: P0700-05 -->
`__filemap_get_folio()` 使用“查找并取得页”（Find Get Page，FGP）标志决定其行为：

<!-- src: P0700-06; list item -->
**`FGP_ACCESSED`** 将页簇标记为已访问。

<!-- src: P0700-07; list item -->
**`FGP_LOCK`** 返回加锁状态的页簇。

<!-- src: P0700-08; list item -->
**`FGP_ENTRY`** 默认情况下，若可扩展数组中的页簇条目实际上不是指向页簇的指针，而是“特殊”条目，例如表示刚被回收的条目（也称“影子”条目，本书不讨论）、交换条目（见交换空间一章）或 DAX 条目（本书不讨论），此函数不会返回它们。这个标志改变该行为，在此类情况下按原样返回条目。

<!-- src: P0700-09; list item -->
**`FGP_CREAT`** 这是关键的行为标志：如果无论出于什么原因都找不到页簇，且未设置此标志，函数便返回 `NULL`。若设置了它，则会分配一个页簇，将其加入页缓存并锁定，准备将数据读入。重要的是，该页簇的内容并非最新，即尚未从磁盘读取；如果需要读取，须由调用方完成。在这种情况下，调用可能休眠。

<!-- src: P0700-10; list item -->
**`FGP_FOR_MMAP`** 表示应以未锁定状态返回页簇，因为设置该标志的调用方对此有所预期；唯一设置它的函数是 `filemap_fault()`。

<!-- src: P0700-11; list item -->
**`FGP_WRITE`** 表示将写入该页簇。如果还指定了 `FGP_CREATE`，且底层块设备可以回写（由 `mapping_can_writeback()` 判定），最终会在分配页簇时使用 `__GFP_WRITE` 标志。有关此标志，见第 2.6 节。`FGP_WRITE` 也会影响空闲页处理，但这一主题超出了本书范围。

<!-- src: P0700-12a; list item continues on next physical page -->
**`FGP_NOFS`**（仅在设置 `FGP_CREAT` 时有意义）表示分配物理页时清除 `__GFP_FS` 标志，使分配过程不得调用

<!-- page: 701 -->

<!-- src: P0700-12b; continuation of previous list item -->
文件系统。这通常用于文件系统必须取回一个页簇、却不能允许递归访问文件系统的情况（例如为避免死锁）。

<!-- src: P0701-01; list item -->
**`FGP_NOWAIT`** 若指定了 `FGP_LOCK`，表示尝试锁定页簇前不应等待其解锁；如果无法取得锁，就明确返回 `NULL`。此外，若指定了 `FGP_CREAT`，则清除默认的物理分配标志 `GFP_KERNEL`，改为设置 `GFP_NOWAIT` 和 `__GFP_NOWARN` 的组合。这表示不得执行直接内存回收（它可能导致等待），也意味着不允许文件系统或 I/O 活动；若分配失败，也不会向内核日志输出警告。详见第 2.6 节。

<!-- src: P0701-02; list item -->
**`FGP_STABLE`** 某些情况下，页簇必须处于“稳定”状态，即当前未在回写。设置此标志，可通过 `folio_wait_stable()` 确保返回页簇前回写已经完成。回写机制的整体细节见回写一章。

<!-- src: P0701-03 -->
我们先考察清单 9-49 中 `__filemap_get_folio()` 的开头部分，它从页缓存执行初始读取，并处理相关 FGP 标志。

<!-- src: P0701-04; Listing 9-49 begins; exact source code -->
```text
1881 /**
1882   * __filemap_get_folio - Find and get a reference to a folio.
1883   * @mapping: The address_space to search.
1884   * @index: The page index.
1885   * @fgp_flags: %FGP flags modify how the folio is returned.
1886   * @gfp: Memory allocation flags to use if %FGP_CREAT is specified.
1887   *
1888   * Looks up the page cache entry at @mapping & @index.
1889   *
1890   * @fgp_flags can be zero or more of these flags:
...
1907   * If %FGP_LOCK or %FGP_CREAT are specified then the function may sleep even
1908   * if the %GFP flags specified for %FGP_CREAT are atomic.
1909   *
1910   * If there is a page cache page, it is returned with an increased refcount.
1911   *
1912   * Return: The found folio or %NULL otherwise.
1913   */
1914 struct folio *__filemap_get_folio(struct address_space *mapping, pgoff_t index
,
1915                  int fgp_flags, gfp_t gfp)
1916 {
1917          struct folio *folio;
1918
1919 repeat:
```

<!-- page: 702 -->

<!-- src: P0702-01; Listing 9-49 continued; exact source code -->
```text
1920          folio = mapping_get_entry(mapping, index);
1921          if (xa_is_value(folio)) {
1922                  if (fgp_flags & FGP_ENTRY)
1923                          return folio;
1924                  folio = NULL;
1925           }
1926          if (!folio)
1927                  goto no_page;
1928
1929          if (fgp_flags & FGP_LOCK) {
1930                  if (fgp_flags & FGP_NOWAIT) {
1931                          if (!folio_trylock(folio)) {
1932                                  folio_put(folio);
1933                                  return NULL;
1934                            }
1935                  } else {
1936                          folio_lock(folio);
1937                    }
1938
1939                  /* Has the page been truncated? */
1940                  if (unlikely(folio->mapping != mapping)) {
1941                          folio_unlock(folio);
1942                          folio_put(folio);
1943                          goto repeat;
1944                    }
1945                  VM_BUG_ON_FOLIO(!folio_contains(folio, index), folio);
1946           }
1947
1948          if (fgp_flags & FGP_ACCESSED)
1949                  folio_mark_accessed(folio);
...
1956          if (fgp_flags & FGP_STABLE)
1957                  folio_wait_stable(folio);
```

<!-- src: P0702-02 -->
清单 9-49：`mm/filemap.c`：`__filemap_get_folio()` 从页缓存读取

<!-- src: P0702-03 -->
实际从页缓存读取由 `mapping_get_entry()` 完成，下文清单 9-52 将考察该函数。请注意，这会增加所取回页簇的引用计数，使其固定在内存中；若出现问题，就必须递减此计数。

<!-- src: P0702-04a; note continues on next physical page -->
**注意** 这里要注意：无论是因缺页异常而载入、从文件读取，还是通过预读载入，所有读入页缓存的页簇在此过程中都会增加引用计数。这源于页缓存为尽量减少 I/O 而尽可能长时间保留文件数据，并依靠内存回收在压力下释放文件后备页簇。页簇进入页缓存时引用计数会增加；加入文件系统私有元数据、加入 LRU 链表、映射到内存时也会增加，

<!-- page: 703 -->

<!-- src: P0702-04b; continuation of previous note -->
进而被页表引用时也会增加；内核以任何其他方式引用它时同样如此。

<!-- src: P0703-01 -->
我们首先检查此值是否“特殊”，即它既非 `NULL`，也不是指向页簇的指针；这由 `xa_is_value()` 判定。若指定了 `FGP_ENTRY`，就按调用方预期直接返回该值。否则，将它视为页簇不存在（事实上确实如此；这类值始终提供对缺失条目的描述信息），并把 `folio` 设为 `NULL`。

<!-- src: P0703-02 -->
接着检查页簇是否未找到，或者是否属于特殊条目而未指定 `FGP_ENTRY`；若是，就转入下文清单 9-50 所述的 `no_page` 标签处理缺失页。

<!-- src: P0703-03 -->
随后，如果通过 `FGP_LOCK` 请求了加锁，我们就尝试锁住页簇。若未指定该标志，调用方要么自行加锁，要么并不在乎页簇是否处于变化之中。我们很快会回到这段逻辑。

<!-- src: P0703-04 -->
处理完加锁逻辑后，若指定了 `FGP_ACCESSED`，便通过 `folio_mark_accessed()` 将页簇标记为已访问（这种标记的影响见内存回收一章）；若指定了 `FGP_STABLE`，则调用 `folio_wait_stable()` 等待回写完成（回写的更多细节见回写一章）。

<!-- src: P0703-05 -->
回到加锁逻辑。它只在设置了 `FGP_LOCK` 时执行。若还指定了 `FGP_NOWAIT`，我们不会等待锁，而是用 `folio_trylock()` 在锁尚未被持有时尝试取得它。若锁已被持有，就通过 `folio_put()` 释放对页簇的引用并返回 `NULL`。若未指定 `FGP_NOWAIT`，便直接用 `folio_lock()` 等待已有锁释放（页簇加锁的更多细节见下文第 9.11 节）。

<!-- src: P0703-06 -->
最后，在取得锁后，我们检查该页簇是否已被截断，并可能在此之后被分配给其他映射；这表现为 `struct folio->mapping` 字段不再与我们查找页簇所用的 `mapping` 相同。

<!-- src: P0703-07 -->
此时通过 `folio_unlock()` 解锁页簇，通过 `folio_put()` 递减其引用计数，并跳转到 `repeat` 标记重新尝试该操作。

<!-- src: P0703-08 -->
加锁逻辑最后还会执行合理性检查（只在设置 `CONFIG_DEBUG_VM` 时适用），确保索引与页簇相互匹配。

<!-- src: P0703-09 -->
至此，如果找到了页簇，就将其返回（第 1998 行）；否则执行清单 9-50 所示的缺失页处理逻辑。

<!-- src: P0703-10; Listing 9-50 begins; exact source code -->
```text
1958 no_page:
1959          if (!folio && (fgp_flags & FGP_CREAT)) {
1960                  int err;
1961                  if ((fgp_flags & FGP_WRITE) && mapping_can_writeback(mapping))
1962                          gfp |= __GFP_WRITE;
1963                  if (fgp_flags & FGP_NOFS)
1964                          gfp &= ~__GFP_FS;
1965                  if (fgp_flags & FGP_NOWAIT) {
1966                          gfp &= ~GFP_KERNEL;
1967                          gfp |= GFP_NOWAIT | __GFP_NOWARN;
```

<!-- page: 704 -->

<!-- src: P0704-01; Listing 9-50 continued; exact source code -->
```text
1968                    }
1969
1970                  folio = filemap_alloc_folio(gfp, 0);
1971                  if (!folio)
1972                          return NULL;
1973
1974                  if (WARN_ON_ONCE(!(fgp_flags & (FGP_LOCK | FGP_FOR_MMAP))))
1975                          fgp_flags |= FGP_LOCK;
1976
1977                  /* Init accessed so avoid atomic mark_page_accessed later */
1978                  if (fgp_flags & FGP_ACCESSED)
1979                          __folio_set_referenced(folio);
1980
1981                  err = filemap_add_folio(mapping, folio, index, gfp);
1982                  if (unlikely(err)) {
1983                          folio_put(folio);
1984                          folio = NULL;
1985                          if (err == -EEXIST)
1986                                  goto repeat;
1987                    }
1988
1989                    /*
1990                   * filemap_add_folio locks the page, and for mmap
1991                   * we expect an unlocked page.
1992                     */
1993                  if (folio && (fgp_flags & FGP_FOR_MMAP))
1994                          folio_unlock(folio);
1995           }
1996
1997          return folio;
1998 }
```

<!-- src: P0704-02 -->
清单 9-50：`mm/filemap.c`：`__filemap_get_folio()` 的缺失页处理

<!-- src: P0704-03 -->
只有在页簇缺失且指定了 `FGP_CREAT` 时，我们才会实际执行某些操作。此时将分配一个页簇，并把它加入页缓存。

<!-- src: P0704-04 -->
我们先确定要传给物理内存分配器的“获取空闲页”（Get Free Pages，GFP）标志。第二章物理内存的第 2.6 节对此有详尽讨论；上述各项标志前面也已详细讨论。

<!-- src: P0704-05 -->
接着，通过 `filemap_alloc_folio()` 实际分配。该函数先执行一些与 NUMA 有关的处理，然后把操作交给 `folio_alloc()`；后者最终通过 `alloc_pages()` 使用物理页分配器进行分配。有关此过程，见第二章物理内存的第 2.8 节。

<!-- src: P0704-06a; paragraph continues on next physical page -->
若分配失败，就直接返回 `NULL`。否则，执行合理性检查，确保要么不需要锁，如

<!-- page: 705 -->

<!-- src: P0704-06b; continuation of previous paragraph -->
`FGP_FOR_MMAP` 所示；要么需要锁，并指定了 `FGP_LOCK`。如果出现未满足这一要求的边界情况，就发出警告，并仍通过设置该标志覆盖原来的设定（这很重要，因为操作可能重复）。

<!-- src: P0705-01 -->
随后通过 `filemap_add_folio()` 将新分配的页簇加入页缓存（见下文清单 9-54 和第 12.2.1 节）。注意，此操作会顺便锁住页簇。

<!-- src: P0705-02 -->
若出现错误，我们就放弃对页簇的引用，并将其设为 `NULL`；除非错误是此位置已有页簇，即发生了竞争，此时就重复该操作以取得它。

<!-- src: P0705-03 -->
最后，若设置了 `FGP_FOR_MMAP`，就按照调用方预期，通过 `folio_unlock()` 解锁页簇。

<!-- src: P0705-04 -->
在页缓存中实际查找页簇的工作由 `mapping_get_entry()` 完成。

<!-- src: P0705-05 -->
我们将在清单 9-52 中考察这个函数。不过在此之前，源码中有一段非常有用的注释，见清单 9-51。

<!-- src: P0705-06; Listing 9-51 exact source code -->
```text
1818 /*
1819   * Lockless page cache protocol:
1820   * On the lookup side:
1821   * 1. Load the folio from i_pages
1822   * 2. Increment the refcount if it's not zero
1823   * 3. If the folio is not found by xas_reload(), put the refcount and retry
1824   *
1825   * On the removal side:
1826   * A. Freeze the page (by zeroing the refcount if nobody else has a reference)
1827   * B. Remove the page from i_pages
1828   * C. Return the page to the page allocator
1829   *
1830   * This means that any page may have its reference count temporarily
1831   * increased by a speculative page cache (or fast GUP) lookup as it can
1832   * be allocated by another user before the RCU grace period expires.
1833   * Because the refcount temporarily acquired here may end up being the
1834   * last refcount on the page, any page allocation must be freeable by
1835   * folio_put().
1836   */
```

<!-- src: P0705-07 -->
清单 9-51：`mm/filemap.c`：无锁页缓存协议

<!-- src: P0705-08 -->
该协议说明如何仅在 RCU 锁下执行页缓存操作。RCU 不像传统锁那样工作，而是利用我们能够知道事物何时可能更新这一点，判断何时可以安全地写入值，而不会有出乎意料的读取。

<!-- src: P0705-09 -->
我们将在下文第 9.9 节考察页缓存中如何移除页簇。不过概括地说，这里描述的、从 `struct address_space->i_pages` 可扩展数组中取出／移除页簇的顺序，意味着一种可能性：一个实际上已经从可扩展数组中移除的页簇，在释放之前，其引用计数可能暂时增加，从而阻止其释放。

<!-- page: 706 -->

<!-- src: P0706-01 -->
为处理这一点，在所有可能发生此类情况的场合，我们都确保使用 `xas_reload()`；例如下文清单 9-52 所述的 `mapping_get_entry()`，以及前文清单 9-47 所述的 `filemap_get_read_batch()`。

<!-- src: P0706-02; Listing 9-52 exact source code -->
```text
1838 /*
1839   * mapping_get_entry - Get a page cache entry.
1840   * @mapping: the address_space to search
1841   * @index: The page cache index.
1842   *
1843   * Looks up the page cache entry at @mapping & @index.  If it is a folio,
1844   * it is returned with an increased refcount.  If it is a shadow entry
1845   * of a previously evicted folio, or a swap entry from shmem/tmpfs,
1846   * it is returned without further action.
1847   *
1848   * Return: The folio, swap or shadow entry, %NULL if nothing is found.
1849   */
1850 static void *mapping_get_entry(struct address_space *mapping, pgoff_t index)
1851 {
1852          XA_STATE(xas, &mapping->i_pages, index);
1853          struct folio *folio;
1854
1855          rcu_read_lock();
1856 repeat:
1857          xas_reset(&xas);
1858          folio = xas_load(&xas);
1859          if (xas_retry(&xas, folio))
1860                  goto repeat;
1861           /*
1862           * A shadow entry of a recently evicted page, or a swap entry from
1863           * shmem/tmpfs.  Return it without attempting to raise page count.
1864            */
1865          if (!folio || xa_is_value(folio))
1866                  goto out;
1867
1868          if (!folio_try_get_rcu(folio))
1869                  goto repeat;
1870
1871          if (unlikely(folio != xas_reload(&xas))) {
1872                  folio_put(folio);
1873                  goto repeat;
1874           }
1875 out:
1876          rcu_read_unlock();
1877
1878          return folio;
1879 }
```

<!-- page: 707 -->

<!-- src: P0707-01 -->
清单 9-52：`mm/filemap.c`：`mapping_get_entry()`

<!-- src: P0707-02 -->
其总体操作与 `filemap_get_read_batch()` 相似（见上文清单 9-47），但只取回一个页簇。操作在 RCU 锁下进行；如上文讨论清单 9-51 时简述的那样，这一操作本身容易发生竞争，因此必须谨慎执行。与 `filemap_get_read_batch()` 一样，我们通过 `xas_load()` 载入条目，再用 `xas_retry()` 检查条目是否表示需要重试；若需要，就重置并重新执行整个操作。若未找到页簇，则返回 `NULL`。

<!-- src: P0707-03 -->
随后检查条目是否“特殊”，即既非 `NULL`，也不是指向页簇的指针；这表示它近期已被释放，留下了移除后的“影子”条目（见下文第 9.9 节），或者是交换条目（详见交换空间一章）。无论哪一种，都直接返回该值供调用方处理。

<!-- src: P0707-04 -->
接着尝试通过 `folio_try_get_rcu()` 增加页簇的引用计数。它可能与页簇的移除发生竞争，因此如果失败，就直接重新执行操作。

<!-- src: P0707-05 -->
最后，正如前文所讨论的，尽管已经增加了引用计数，页簇的移动（或移除）仍可能与我们竞争；因此重新载入条目，检查是否仍是同一个页簇。若不是，就放弃引用并重试。

<!-- src: P0707-06 -->
### 9.5.4 将单个页簇读入页缓存

<!-- src: P0707-07 -->
不少文件系统、驱动程序和内核内部调用方最终都需要从页缓存中取回单个页簇；若它尚不存在，还要从磁盘读取到其中。图 9-9 展示了这些调用方。

<!-- src: P0707-08; Figure 9-9 labels and arrows verified against PDF image -->
图中，文件系统、驱动程序、`swapon` 系统调用和 `uprobe` 指向 `read_mapping_page()`；文件系统、块设备和 SCSI 指向 `read_mapping_folio()`；文件系统、驱动程序和 `shmem` 指向 `read_cache_page_gfp()`。`read_mapping_page()`、文件系统的另一条路径以及 `read_cache_page_gfp()` 汇入 `read_cache_page()`；`read_mapping_folio()` 通往 `read_cache_folio()`，`read_cache_page()` 通往 `do_read_cache_page()`，最后 `read_cache_folio()` 和 `do_read_cache_page()` 都汇入 `do_read_cache_folio()`。

![图 9-9 原书页图：将单个页簇读入页缓存的调用方](../images/page-0707-vector-snapshot.png)

<!-- src: P0707-09 -->
图 9-9：将单个页簇读入页缓存的调用方

<!-- src: P0707-10 -->
无论最初由谁发起读取，最终都会进入 `do_read_cache_folio()`。我们将在清单 9-53 中考察它。

<!-- page: 708 -->

<!-- src: P0708-01; Listing 9-53 begins; exact source code -->
```text
3472 static struct folio *do_read_cache_folio(struct address_space *mapping,
3473                  pgoff_t index, filler_t filler, struct file *file, gfp_t gfp)
3474 {
3475          struct folio *folio;
3476          int err;
3477
3478          if (!filler)
3479                  filler = mapping->a_ops->read_folio;
3480 repeat:
3481          folio = filemap_get_folio(mapping, index);
3482          if (!folio) {
3483                  folio = filemap_alloc_folio(gfp, 0);
3484                  if (!folio)
3485                          return ERR_PTR(-ENOMEM);
3486                  err = filemap_add_folio(mapping, folio, index, gfp);
3487                  if (unlikely(err)) {
3488                          folio_put(folio);
3489                          if (err == -EEXIST)
3490                                  goto repeat;
3491                          /* Presumably ENOMEM for xarray node */
3492                          return ERR_PTR(err);
3493                    }
3494
3495                  goto filler;
3496           }
3497          if (folio_test_uptodate(folio))
3498                  goto out;
3499
3500          if (!folio_trylock(folio)) {
3501                  folio_put_wait_locked(folio, TASK_UNINTERRUPTIBLE);
3502                  goto repeat;
3503           }
3504
3505          /* Folio was truncated from mapping */
3506          if (!folio->mapping) {
3507                  folio_unlock(folio);
3508                  folio_put(folio);
3509                  goto repeat;
3510           }
3511
3512          /* Someone else locked and filled the page in a very small window */
3513          if (folio_test_uptodate(folio)) {
3514                  folio_unlock(folio);
3515                  goto out;
3516           }
3517
3518 filler:
```

<!-- page: 709 -->

<!-- src: P0709-01; Listing 9-53 continued; exact source code -->
```text
3519          err = filemap_read_folio(file, filler, folio);
3520          if (err) {
3521                  folio_put(folio);
3522                  if (err == AOP_TRUNCATED_PAGE)
3523                          goto repeat;
3524                  return ERR_PTR(err);
3525           }
3526
3527 out:
3528          folio_mark_accessed(folio);
3529          return folio;
3530 }
```

<!-- src: P0709-02 -->
清单 9-53：`mm/filemap.c`：`do_read_cache_folio()`

<!-- src: P0709-03 -->
该函数通过 `filler` 参数接收一个可选的 `filler_t` 回调（见清单 9-57），它指定必要时实际从磁盘读取页簇的函数。如果未指定，就默认采用 `struct address_space_operations` 中指定的、文件系统专用的 `struct address_space->a_ops->read_folio` 回调。下文第 9.6 节讨论这些读取如何工作。

<!-- src: P0709-04 -->
我们通过 `filemap_get_folio()` 尝试从页缓存取得页簇（见第 9.5.3 节和清单 9-48）。若未找到页缓存条目，就通过 `filemap_alloc_folio()` 分配一个；若分配失败，则返回内存不足错误。

<!-- src: P0709-05 -->
随后通过 `filemap_add_folio()` 将该页簇加入页缓存；下文清单 9-54 和第 12.2.1 节将考察此函数。

<!-- src: P0709-06 -->
如果无法加入的原因是此偏移处已有页簇，就直接重新尝试从页缓存取回页簇，以找到那个已存在的页簇。

<!-- src: P0709-07 -->
否则，如果发生其他错误，就返回该错误。在这两种情况下，都会放弃对已分配页簇的引用，使其能够被回收。

<!-- src: P0709-08 -->
如果我们分配了页簇，它的内容必然不是最新的，因此直接跳到 `filler` 标签“填充”页簇，即从磁盘读取到其中。

<!-- src: P0709-09 -->
如果确实在页缓存中找到了页簇，那么此时其引用计数已增加。我们检查它的内容是否为最新；若是，除了收尾工作无须再做其他事，便跳到 `out` 标签。否则必须锁定页簇，准备从磁盘读入。

<!-- src: P0709-10 -->
尝试锁定页簇时，我们在调用 `folio_put_wait_locked()` 的过程中合并引用计数递减与休眠操作。有关页簇加锁的整体情况，详见第 9.11 节。

<!-- src: P0709-11a; paragraph continues on next physical page -->
从磁盘读取之前，必须采取通常的步骤以防范截断。如果发现 `struct folio->mapping` 指向的页缓存对象与当前检查的页缓存对象不符，就解锁页簇、递减其引用计数，并重新执行

<!-- page: 710 -->

<!-- src: P0709-11b; continuation of previous paragraph -->
整个过程（如果原先的页簇已被截断，也许会分配一个新页簇）。

<!-- src: P0710-01 -->
接着检查一个边界情况：页簇在极短的时间窗口内被更新。若如此，就无须从磁盘读取，因此解锁页簇并退出。

<!-- src: P0710-02 -->
最后，此时页簇既已锁定，又需要从磁盘读取，于是通过 `filemap_read_folio()` 执行读取。下文将在第 9.6 节和清单 9-56 中详细考察此函数。

<!-- src: P0710-03 -->
若读取失败，就放弃引用；如果失败由截断造成（以 `AOP_TRUNCATED_PAGE` 错误码表示），则重复整个操作，否则退出。

<!-- src: P0710-04 -->
最后，如果一切顺利，就通过 `folio_mark_accessed` 将页簇标记为已访问（该函数见内存回收一章的清单 11-11）；此次页缓存访问表明文件确实被主动访问过。然后返回页簇，此时它已存在于页缓存中，且内容为最新。

<!-- src: P0710-05 -->
### 9.5.5 将页簇加入页缓存

<!-- src: P0710-06 -->
为页缓存分配好页簇后，必须把它们加入页缓存，并插入相关可扩展数组的正确位置。这由 `filemap_add_folio()` 完成，见清单 9-54（省略超出本书范围的工作集逻辑）。

<!-- src: P0710-07; Listing 9-54 exact source code -->
```text
926  int filemap_add_folio(struct address_space *mapping, struct folio *folio,
927                                  pgoff_t index, gfp_t gfp)
928  {
929          void *shadow = NULL;
930          int ret;
931
932          __folio_set_locked(folio);
933          ret = __filemap_add_folio(mapping, folio, index, gfp, &shadow);
934          if (unlikely(ret))
935                  __folio_clear_locked(folio);
936          else {
...
948                  folio_add_lru(folio);
949           }
950          return ret;
951  }
```

<!-- src: P0710-08 -->
清单 9-54：`mm/filemap.c`：`filemap_add_folio()`

<!-- src: P0710-09 -->
注意，我们会为工作集逻辑跟踪近期被逐出的页簇，相关信息存储在可扩展数组中引用“影子”条目的值字段内。本书不讨论这一逻辑。

<!-- src: P0710-10 -->
该函数先锁定页簇，再调用 `__filemap_add_folio()` 完成主要工作；原文还称后者在没有错误时会清除锁，而发生错误时我们手动清除锁。因此，成功时返回的页簇处于锁定状态。

<!-- page: 711 -->

<!-- src: P0711-01 -->
最后，如果操作成功，就通过 `folio_add_lru()` 把页簇加入 LRU（详情见内存回收一章的第 ?? 节和清单 11-88）。

<!-- src: P0711-02 -->
我们在清单 9-55 中考察 `__filemap_add_folio()`（省略超出本书范围的工作集逻辑、调试断言、大页、跟踪、统计和 cgroup 逻辑）。

<!-- src: P0711-03; Listing 9-55 begins; exact source code -->
```text
838  noinline int __filemap_add_folio(struct address_space *mapping,
839                  struct folio *folio, pgoff_t index, gfp_t gfp, void **shadowp)
840  {
841          XA_STATE(xas, &mapping->i_pages, index);
...
844          long nr = 1;
...
856                  xas_set_order(&xas, index, folio_order(folio));
857                  nr = folio_nr_pages(folio);
...
860          gfp &= GFP_RECLAIM_MASK;
861          folio_ref_add(folio, nr);
862          folio->mapping = mapping;
863          folio->index = xas.xa_index;
864
865          do {
866                  unsigned int order = xa_get_order(xas.xa, xas.xa_index);
867                  void *entry, *old = NULL;
868
869                  if (order > folio_order(folio))
870                          xas_split_alloc(&xas, xa_load(xas.xa, xas.xa_index),
871                                          order, gfp);
872                  xas_lock_irq(&xas);
873                  xas_for_each_conflict(&xas, entry) {
874                          old = entry;
875                          if (!xa_is_value(entry)) {
876                                  xas_set_err(&xas, -EEXIST);
877                                  goto unlock;
878                            }
879                    }
880
881                  if (old) {
...
884                          /* entry may have been split before we acquired lock
*/
885                          order = xa_get_order(xas.xa, xas.xa_index);
886                          if (order > folio_order(folio)) {
...
889                                  xas_split(&xas, old, order);
890                                  xas_reset(&xas);
891                            }
892                    }
```

<!-- page: 712 -->

<!-- src: P0712-01; Listing 9-55 continued; exact source code -->
```text
893
894                  xas_store(&xas, folio);
895                  if (xas_error(&xas))
896                          goto unlock;
897
898                  mapping->nrpages += nr;
...
907  unlock:
908                  xas_unlock_irq(&xas);
909          } while (xas_nomem(&xas, gfp));
910
911          if (xas_error(&xas))
912                  goto error;
...
915          return 0;
916  error:
...
919          folio->mapping = NULL;
920          /* Leave page->index set: truncation relies upon it */
921          folio_put_refs(folio, nr);
922          return xas_error(&xas);
923  }
```

<!-- src: P0712-02 -->
清单 9-55：`mm/filemap.c`：`__filemap_add_folio()`

<!-- src: P0712-03; note -->
**注意** 对这个函数的讨论，大部分围绕工作集检测逻辑及其使用的“影子条目”。虽然它超出了本书范围，但由于占据了函数的很大一部分，若完全不涉及便不妥。为了便于理解，你也可以把注意力集中在 `xas_store()` 上：它是实际存储条目的函数调用；同时关注内存不足时的边界情况处理。

<!-- src: P0712-04 -->
这里建立一个 `struct xa_state` 对象，以保存 `struct address_space` 页缓存条目中指定索引处的可扩展数组状态。

<!-- src: P0712-05 -->
我们特别注意较大页簇的尺寸：相应地增加待加入页簇的引用计数，并设置它的索引及 `struct address_space` 映射。

<!-- src: P0712-06 -->
作为其中的一步，我们通过 `xas_set_order()` 设置 `xas` 对象，以便在当前位置放入该页簇的阶。这个操作并不意味着此位置原有条目也具有相同的阶，因此稍后必须明确检查。

<!-- src: P0712-07 -->
随后进入一个用于处理高内存压力情形的循环。只有当 `xas_nomem()` 表示先前的一次分配因内存不足而失败（例如在拆分已有可扩展数组条目时），循环才会继续。

<!-- src: P0712-08 -->
若如此，`xas_nomem()` 会尝试分配内存；成功时继续循环，否则就以内存不足错误退出。

<!-- page: 713 -->

<!-- src: P0713-01 -->
通常情况下，这个循环只会执行一轮。

<!-- src: P0713-02 -->
这里的复杂性主要来自工作集逻辑和较大尺寸页簇的处理。如第 9.2 节所述，跨越多个索引的可扩展数组条目（即较大尺寸的页簇）具有更复杂的树结构，其中包含兄弟节点等。

<!-- src: P0713-03 -->
再加上已被逐出的原有条目可能留下一个供工作集计算使用的值条目，所以这里必须谨慎。

<!-- src: P0713-04 -->
我们先通过 `xa_get_order()` 确定此位置原有可扩展数组节点的阶。若它大于准备加入此位置的页簇的阶，就必须拆分它，以取得阶正确的条目。

<!-- src: P0713-05 -->
这时我们取得条目上的锁，然后通过 `xas_find_conflict()` 遍历任何原有条目。我们再次寻找“影子”条目，即含有工作集逻辑所用数值的条目。

<!-- src: P0713-06 -->
若在准备放置页簇的范围内发现的任何条目不是值条目，就存在冲突，并以 `EEXIST` 错误表示这一点（只有页簇的阶大于 0 时才需要考虑一个范围）。

<!-- src: P0713-07 -->
如果我们确实在希望加入页簇的范围内发现了冲突条目，且其阶大于所需的阶，就必须将其拆分。

<!-- src: P0713-08 -->
最终通过 `xas_store()` 将页簇存入可扩展数组，释放锁；若未出现内存不足情形，就继续进行错误处理。

<!-- src: P0713-09 -->
重要的是，我们还更新 `struct address_space->nrpages` 计数，以表明现在加入了一个页表条目（如果页簇的阶大于 0，它可能跨越多个页）。

<!-- src: P0713-10 -->
这一点非常重要，因为内核会明确使用这个计数器，确定给定页缓存条目中实际存在多少页。

<!-- src: P0713-11 -->
## 9.6 从磁盘读取页簇

<!-- src: P0713-12 -->
将数据从磁盘实际读入页缓存主要有两种方式：其一是预读，我们将在第 9.7 节讨论；其二是从磁盘读取单个页簇（也可能作为批量操作的一部分）。本节讨论后一种方式。

<!-- src: P0713-13 -->
许多调用方需要我们从磁盘读取单个页簇。在第 9.5 节考察内核通常如何访问页缓存页簇时，我们已经看过两种核心方式。

<!-- src: P0713-14 -->
通过 `read()` 系统调用读取页簇时，最终会经由 `filemap_get_pages()` 批量读取页簇，如清单 9-44 和第 9.5.2 节所示。同样，`filemap_fault()` 在必要时也需要从磁盘读取，如第 9.4 节和清单 9-35 所述。

<!-- page: 714 -->

<!-- src: P0714-01 -->
此外，文件系统、驱动程序和其他子系统也会访问页簇，最终调用 `do_read_cache_folio()`（见图 9-9 和清单 9-53）；必要时，该函数会从磁盘读取。

<!-- src: P0714-02 -->
无论操作从哪里发起，页簇最终都通过 `filemap_read_folio()` 从磁盘读取。我们将在清单 9-56 中考察这个函数。

<!-- src: P0714-03; Listing 9-56 exact source code -->
```text
2382 static int filemap_read_folio(struct file *file, filler_t filler,
2383                  struct folio *folio)
2384 {
2385          int error;
2386
2387           /*
2388           * A previous I/O error may have been due to temporary failures,
2389           * eg. multipath errors.  PG_error will be set again if read_folio
2390           * fails.
2391            */
2392          folio_clear_error(folio);
2393          /* Start the actual read. The read will unlock the page. */
2394          error = filler(file, folio);
2395          if (error)
2396                  return error;
2397
2398          error = folio_wait_locked_killable(folio);
2399          if (error)
2400                  return error;
2401          if (folio_test_uptodate(folio))
2402                  return 0;
2403          if (file)
2404                  shrink_readahead_size_eio(&file->f_ra);
2405          return -EIO;
2406 }
```

<!-- src: P0714-04 -->
清单 9-56：`mm/filemap.c`：`filemap_read_folio()`

<!-- src: P0714-05; extraction misclassified as heading -->
传给这个函数的页簇必须已经锁定，准备好写入数据。

<!-- src: P0714-06 -->
这个函数本质上是 `filler` 的包装器；`filler` 的类型是 `filler_t`，用于指定实际执行磁盘读取的回调，定义见清单 9-57。

<!-- src: P0714-07; Listing 9-57 exact source code -->
```text
493  typedef int filler_t(struct file *, struct folio *);
```

<!-- src: P0714-08 -->
清单 9-57：`include/linux/pagemap.h`：`filler_t`

<!-- src: P0714-09 -->
该函数接收要读取的页簇和描述所读取的打开文件的 `struct file` 对象；若读取成功则返回 0，否则返回错误码。

<!-- src: P0714-10 -->
调用该函数前，我们会清除页簇上的 `PG_error` 标志，假定先前的任何此类错误都是暂时的。

<!-- page: 715 -->

<!-- src: P0715-01 -->
如果 `filler` 回调返回错误，我们就直接把错误传给调用方。否则，等待锁释放；此时数据应已读入页簇，且页簇内容应是最新的。若确实如此，就返回 0，表示没有错误。

<!-- src: P0715-02 -->
否则，调用 `shrink_readahead_size_eio()`，因错误而缩小预读规模，然后返回 `EIO` 表示发生了错误。

<!-- src: P0715-03 -->
最终，实际从磁盘读取的方式由文件系统决定，因此这里不详加考察。不过无论具体实现如何，数据读取后，页簇最终都会被解锁，并设置 `PG_uptodate` 页簇标志，表示已正确从磁盘读取数据。

<!-- src: P0715-04 -->
正因如此，这个函数可以等待页簇解锁，且知道届时数据已正确读入页簇（或已报告错误）。

<!-- src: P0715-05 -->
通常，磁盘 I/O 完成时会调用 `page_endio()`；我们在清单 9-58 中考察它。

<!-- src: P0715-06; Listing 9-58 exact source code -->
```text
1630 /*
1631   * After completing I/O on a page, call this routine to update the page
1632   * flags appropriately
1633   */
1634 void page_endio(struct page *page, bool is_write, int err)
1635 {
1636          if (!is_write) {
1637                  if (!err) {
1638                          SetPageUptodate(page);
1639                  } else {
1640                          ClearPageUptodate(page);
1641                          SetPageError(page);
1642                    }
1643                  unlock_page(page);
1644          } else {
1645                  if (err) {
1646                          struct address_space *mapping;
1647
1648                          SetPageError(page);
1649                          mapping = page_mapping(page);
1650                          if (mapping)
1651                                  mapping_set_error(mapping, err);
1652                    }
1653                  end_page_writeback(page);
1654           }
1655 }
```

<!-- src: P0715-07 -->
清单 9-58：`mm/filemap.c`：`page_endio()`

<!-- src: P0715-08a; paragraph continues on next physical page -->
该函数分为读取和写入两部分。两种情况下，只要发生错误，都会设置 `PG_error` 页簇标志；写入时还会通过 `mapping_set_error()` 在相关的 `struct address_space` 映射对象中设置

<!-- page: 716 -->

<!-- src: P0715-08b; continuation of previous paragraph -->
错误。

<!-- src: P0716-01 -->
对于回写，会调用 `end_page_writeback()`；它调用 `folio_end_writeback()`，而后者包装了 `__folio_end_writeback()`。我们将在回写一章的清单 ?? 中考察它。

<!-- src: P0716-02 -->
这里相关的是读取分支：我们使用生成的页簇标志宏辅助函数设置或清除页簇标志。若无错误，就设置 `PG_uptodate`；若有错误，就清除它并设置 `PG_error`。两种情况下，都会通过包装了 `folio_unlock()` 的 `unlock_page()` 解锁页簇。有关页簇加锁的整体情况，详见第 9.11 节。

<!-- src: P0716-03 -->
## 9.7 预读

<!-- src: P0716-04 -->
预读是将读取操作或文件后备缺页异常实际需要的页之外的其他页，提前读入页缓存的过程。这样做的依据是，用户很可能还会访问后续的连续数据；因此，在请求前面的数据时，同时把后面的数据预先读入更有效率。

<!-- src: P0716-05 -->
预读机制允许读取操作交错进行：在一次主缺页异常（即调用进程必须阻塞，直到从磁盘读回数据的缺页异常）引发预读时，给一个页簇设置 `PG_readahead` 标志。此后，当一次次缺页异常读取该页簇时（即页簇已在页缓存中，但尚未映射到进程），就会再次触发预读。

<!-- src: P0716-06 -->
前一种预读称为“同步”预读，后一种称为异步预读。随着我们顺序读取数据，每次在次缺页异常中遇到 `PG_readahead` 标志，便启动下一批预读，并为后续的某个页簇设置 `PG_readahead`，以便再次触发预读。

<!-- src: P0716-07 -->
这使后台、异步预读操作能够持续进行；理想情况下，对顺序访问而言，可以从一开始就避免发生主缺页异常，或者至少显著减少其发生次数。

<!-- src: P0716-08 -->
默认情况下，预读的最大页数由块设备信息对象（BDI）决定，存放在 `struct backing_dev_info->ra_pages` 中。

<!-- src: P0716-09 -->
可以通过针对块设备文件（例如 `/dev/sda1`）调用 `ioctl()`，使用 `BLKRASET` 命令修改这个参数（用 `BLKRAGET` 命令读取）。其默认值为 `VM_READAHEAD_PAGES`，在 `bdi_alloc()` 中设置。

<!-- src: P0716-10 -->
也可以通过 sysfs 目录中的 `/sys/devices/virtual/bdi/<maj:min>/read_ahead_kb` 读取和设置预读值（其中 `maj` 和 `min` 分别是主设备号与次设备号）；例如对于 `/dev/sda1`，使用 `/sys/block/sda1/bdi/read_ahead_kb` 更方便。此处以千字节为单位。

<!-- src: P0716-11a; paragraph continues on next physical page -->
还可以使用 `blockdev` 命令行工具：例如运行 `blockdev --getra /dev/sda1`，取得以逻辑扇区（固定为 512 字节单位）表示的

<!-- page: 717 -->

<!-- src: P0716-11b; continuation of previous paragraph -->
`/dev/sda1` 预读值；或运行 `blockdev --setra 512 /dev/sda1`，例如将其设为 512 个扇区（256 KiB）。

<!-- src: P0717-01 -->
用户还可以通过 `madvise()` 或 `posix_fadvise()` 调整预读行为，分别用 `MADV_SEQUENTIAL` 或 `POSIX_FADV_SEQUENTIAL` 提示文件将被顺序访问；也可以分别用 `MADV_RANDOM` 或 `POSIX_FADV_RANDOM` 提示文件将被随机访问，因而不应发生预读。

<!-- src: P0717-02 -->
因此，存在三种不同的预读“模式”，对于文件后备内存映射保存在 `struct vm_area_struct`（VMA）级别（使用 VMA 标志），或保存在 `struct file` 级别（使用文件模式），见表 9-1。

<!-- src: P0717-03; Table 9-1 verified against PDF image -->
表 9-1：预读模式

| 模式 | `madvise()` 标志 | `posix_fadvise()` 标志 | VMA 标志 | 文件模式 |
|---|---|---|---|---|
| 随机访问 | `MADV_RANDOM` | `POSIX_FADV_RANDOM` | `VM_RAND_READ` | `FMODE_RANDOM` |
| 常规 | `MADV_NORMAL` | `POSIX_FADV_NORMAL` | — | — |
| 顺序访问 | `MADV_SEQUENTIAL` | `POSIX_FADV_SEQ` | `VM_SEQ_READ` | — |

![表 9-1 原书页图](../images/page-0717-vector-snapshot.png)

<!-- src: P0717-04 -->
预读本身可由第 9.5 节所述的普通 `read()` 或缺页异常读取机制启动：前者经由清单 9-44 和第 9.5.2 节所示的 `filemap_get_pages()`，后者经由清单 9-35 和第 9.4 节所示的 `filemap_fault()`；需要预读的自定义文件系统代码或其他内核机制也可以直接访问它。

<!-- src: P0717-05 -->
预读有两种：

<!-- src: P0717-06; list item -->
**同步预读** 在发生主缺页异常时进行，也就是页簇根本不在页缓存中的时候。此时应尝试取得页簇，并从这里开始启动预读。我们读入若干页簇，并建立一个“异步尾部”：除了立即读取的页簇，还包括若干稍后才读取的页簇；当用户访问某个同步预读的页簇时，将读取这部分页簇。我们为该页簇设置 `PG_readahead` 标志，异步预读利用此标志判断何时执行这一任务。第 9.7.1 节将考察同步预读。

<!-- src: P0717-07; list item -->
**异步预读** 在发生次缺页异常时进行，即页簇已存在于页缓存中，但进程尚未映射它。此时检查所映射页簇是否设置了 `PG_readahead` 标志。如果设置，就继续执行异步预读；否则不进行预读。第 9.7.2 节将考察异步预读。

<!-- src: P0717-08 -->
我们在图 9-10 中考察预读经过内核的调用路径。

<!-- page: 718 -->

<!-- src: P0718-01; Figure 9-10 verified against original PDF image -->
图中，`read()` 进入 `filemap_get_pages()`；页缓存中无页簇时走 `page_cache_sync_readahead()`，遇到 `PG_readahead` 时经 `filemap_readahead()` 进入 `page_cache_async_readahead()`。缺页异常进入 `filemap_fault()`：主缺页走 `do_sync_mmap_readahead()`，次缺页走 `do_async_mmap_readahead()`。设置 `VM_SEQ_READ` 时，同步路径经过 `page_cache_sync_ra()`；检测到 `PG_readahead` 时，异步路径经过 `page_cache_async_ra()`。这些路径再进入 `ondemand_readahead()`，后者可走 `page_cache_ra_order()`，必要时回退至 `do_page_cache_ra()`；`FADV_WILLNEED` 可经 `force_page_cache_ra()` 到达 `do_page_cache_ra()`。接下来的文件系统路径由 `page_cache_ra_unbounded()` 和 `read_pages()` 通向 `a_ops->readahead()` 及其调用的 `readahead_folio()`；若没有 `a_ops->readahead()`，则走 `a_ops->read_folio()`。原图还标出了 `FMODE_RANDOM`／禁用预读、文件系统与大页等分支条件。

![图 9-10 原书页图：预读调用路径](../images/page-0718-vector-snapshot.png)

<!-- src: P0718-02 -->
图 9-10：预读调用路径

<!-- src: P0718-03; note -->
**注意** 另外还有 `readahead()` 系统调用，它调用 `ksys_readahead()`；其实现方式实际上是通过 `vfs_fadvise()`，以 `POSIX_FADV_WILLNEED` 调用 `posix_fadvise()`。如图 9-10 所示，最终会调用 `force_page_cache_ra()`；调用链为 `generic_fadvise()` 调用 `force_page_cache_readahead()`，后者再调用它。

<!-- src: P0718-04 -->
考察预读如何执行之前，先看预读状态如何延续：`struct readahead_control` 对象贯穿各预读调用传递，见清单 9-59。

<!-- src: P0718-05; Listing 9-59 begins; exact source code -->
```text
1152 /**
1153   * struct readahead_control - Describes a readahead request.
1154   *
1155   * A readahead request is for consecutive pages.  Filesystems which
1156   * implement the ->readahead method should call readahead_page() or
1157   * readahead_page_batch() in a loop and attempt to start I/O against
1158   * each page in the request.
1159   *
1160   * Most of the fields in this struct are private and should be accessed
1161   * by the functions below.
1162   *
1163   * @file: The file, used primarily by network filesystems for authentication.
1164   *        May be NULL if invoked internally by the filesystem.
1165   * @mapping: Readahead this filesystem object.
1166   * @ra: File readahead state.  May be NULL.
1167   */
```

<!-- page: 719 -->

<!-- src: P0719-01; Listing 9-59 continued; exact source code -->
```text
1168 struct readahead_control {
1169          struct file *file;
1170          struct address_space *mapping;
1171          struct file_ra_state *ra;
1172 /* private: use the readahead_* accessors instead */
1173          pgoff_t _index;
1174          unsigned int _nr_pages;
1175          unsigned int _batch_count;
1176 };
```

<!-- src: P0719-02 -->
清单 9-59：`include/linux/pagemap.h`：`struct readahead_control`

<!-- src: P0719-03 -->
逐一考察各字段：

<!-- src: P0719-04; field -->
**`file`** 与预读操作关联的 `struct file`（如果确实有关联）。这些对象描述与进程关联的已打开文件描述符；即使用户进程在映射文件后关闭了文件描述符，该对象仍会保留，因为 `mmap()` 会将其固定。若此字段存在，`ra` 字段通常指向 `struct file->f_ra`。

<!-- src: P0719-05; field -->
**`mapping`** 执行预读所针对的 `struct address_space` 页缓存对象。

<!-- src: P0719-06; field -->
**`ra`** 跟踪预读操作相关统计信息的 `file_ra_state` 对象，下文清单 9-61 将考察它。如果操作与文件对象相关联，此字段通常指向 `struct file->f_ra`。

<!-- src: P0719-07; field; extractor misclassified wrapped prose as code -->
**`_index`**（内部字段）此次预读请求中第一页相对于 `struct address_space` 的页索引。可以通过 `readahead_index()` 访问；如果需要字节偏移，则通过 `readahead_pos()` 访问。

<!-- src: P0719-08; field; extractor misclassified wrapped prose as code -->
**`_nr_pages`**（内部字段）此次预读请求中的页数。可以通过 `readahead_count()` 访问；如果需要字节数，则通过 `readahead_length()` 访问。

<!-- src: P0719-09; field; source spelling preserved -->
**`_batch_count`**（内部字段）上次读回的页簇包含的子页数。可通过 `reaahead_batch_count()` 访问。

<!-- src: P0719-10 -->
通常，`struct readahead_control` 对象由 `DEFINE_READAHEAD()` 宏初始化，如清单 9-60 所示。

<!-- src: P0719-11; Listing 9-60 exact source code -->
```text
#define DEFINE_READAHEAD(ractl, f, r, m, i)                             \
struct readahead_control ractl = {                              \
.file = f,                                              \
.mapping = m,                                           \
.ra = r,                                                \
._index = i,                                            \
}
```

<!-- src: P0719-12 -->
清单 9-60：`include/linux/pagemap.h`：`DEFINE_READAHEAD()`

<!-- page: 720 -->

<!-- src: P0720-01; extractor misclassified as heading -->
该宏按指定值初始化 `file`、`mapping`、`ra` 和 `_index` 字段，并将 `_nr_pages` 与 `_batch_count` 清零。

<!-- src: P0720-02; extractor misclassified as heading -->
我们在清单 9-61 中考察由 `struct file_ra_state` 描述的文件预读状态。

<!-- src: P0720-03; Listing 9-61 exact source code -->
```text
908  /**
909   * struct file_ra_state - Track a file's readahead state.
910   * @start: Where the most recent readahead started.
911   * @size: Number of pages read in the most recent readahead.
912   * @async_size: Numer of pages that were/are not needed immediately
913   *      and so were/are genuinely "ahead".  Start next readahead when
914   *      the first of these pages is accessed.
915   * @ra_pages: Maximum size of a readahead request, copied from the bdi.
916   * @mmap_miss: How many mmap accesses missed in the page cache.
917   * @prev_pos: The last byte in the most recent read request.
918   *
919   * When this structure is passed to ->readahead(), the "most recent"
920   * readahead means the current readahead.
921   */
922  struct file_ra_state {
923          pgoff_t start;
924          unsigned int size;
925          unsigned int async_size;
926          unsigned int ra_pages;
927          unsigned int mmap_miss;
928          loff_t prev_pos;
929  };
```

<!-- src: P0720-04 -->
清单 9-61：`include/linux/fs.h`：`struct file_ra_state`

<!-- src: P0720-05 -->
逐一考察各字段：

<!-- src: P0720-06; field -->
**`start`** 在 `struct address_space` 页缓存对象中开始预读的索引。

<!-- src: P0720-07; field -->
**`size`** 此次预读迄今已读入的页数。

<!-- src: P0720-08; field -->
**`async_size`** 范围末尾处、用于异步启动下一次预读尝试的页数。我们通过为该页簇设置 `PG_readahead` 标志来跟踪这一点（注意：只在该页簇此前尚未存在于页缓存时设置）。次缺页异常会检查此标志，并通过异步预读代码路径处理（见第 9.7.2 节）。

<!-- src: P0720-09; field -->
**`ra_pages`** 最多预读的页数，取自 `struct backing_dev_info->ra_pages`。

<!-- src: P0720-10; field -->
**`mmap_miss`** 给定文件的缺页异常造成主缺页异常的次数，表明预读时页缓存未命中。我们在 `do_sync_mmap_readahead()` 中据此决定是否完全放弃预读：如果未命中次数超过 `MMAP_LOTSAMISS`（硬编码为一个文件的 100 次缓存未命中），就放弃。

<!-- page: 721 -->

<!-- src: P0721-01; field -->
**`prev_pos`** 最近一次读取请求的最后一个字节。

<!-- src: P0721-02 -->
此类型在打开文件时由 `file_ra_state_init()` 初始化，见清单 9-62。

<!-- src: P0721-03; Listing 9-62 exact source code -->
```text
134  /*
135   * Initialise a struct file's readahead state.  Assumes that the caller has
136   * memset *ra to zero.
137   */
138  void
139  file_ra_state_init(struct file_ra_state *ra, struct address_space *mapping)
140  {
141          ra->ra_pages = inode_to_bdi(mapping->host)->ra_pages;
142          ra->prev_pos = -1;
143  }
```

<!-- src: P0721-04 -->
清单 9-62：`mm/readahead.c`：`file_ra_state_init()`

<!-- src: P0721-05 -->
如前所述，这个函数只是将 `prev_pos` 设为无效值，并从 BDI 的 `struct backing_dev_info->ra_pages` 字段取得 `ra_pages`。

<!-- src: P0721-06 -->
### 9.7.1 同步预读

<!-- src: P0721-07 -->
源于 `read()` 的 `filemap_get_pages()` 读取与源于 `filemap_fault()` 的读取存在显著差别：前者跨越一个缓冲区容量的读取，因而涉及多个页簇；后者则是引入单个页簇的缺页处理。

<!-- src: P0721-08 -->
我们先考察概念上较简单的一种：由 `filemap_fault()` 处理的文件后备缺页异常。如果此处发生主缺页异常，就通过 `do_sync_mmap_readahead()` 执行同步预读；见清单 9-63（省略超出本书范围的透明大页处理）。

<!-- src: P0721-09; Listing 9-63 begins; exact source code -->
```text
2691 /*
2692   * Synchronous readahead happens when we don't even find a page in the page
2693   * cache at all.  We don't want to perform IO under the mmap sem, so if we
have
2694   * to drop the mmap sem we return the file that was pinned in order for us to
do
2695   * that.  If we didn't pin a file then we return NULL.  The file that is
2696   * returned needs to be fput()'ed when we're done with it.
2697   */
2698 static struct file *do_sync_mmap_readahead(struct vm_fault *vmf)
2699 {
2700          struct file *file = vmf->vma->vm_file;
2701          struct file_ra_state *ra = &file->f_ra;
2702          struct address_space *mapping = file->f_mapping;
2703          DEFINE_READAHEAD(ractl, file, ra, mapping, vmf->pgoff);
2704          struct file *fpin = NULL;
2705          unsigned long vm_flags = vmf->vma->vm_flags;
```

<!-- page: 722 -->

<!-- src: P0722-01; Listing 9-63 continued; exact source code -->
```text
2706          unsigned int mmap_miss;
...
2726          /* If we don't want any read-ahead, don't bother */
2727          if (vm_flags & VM_RAND_READ)
2728                  return fpin;
2729          if (!ra->ra_pages)
2730                  return fpin;
2731
2732          if (vm_flags & VM_SEQ_READ) {
2733                  fpin = maybe_unlock_mmap_for_io(vmf, fpin);
2734                  page_cache_sync_ra(&ractl, ra->ra_pages);
2735                  return fpin;
2736           }
2737
2738          /* Avoid banging the cache line if not needed */
2739          mmap_miss = READ_ONCE(ra->mmap_miss);
2740          if (mmap_miss < MMAP_LOTSAMISS * 10)
2741                  WRITE_ONCE(ra->mmap_miss, ++mmap_miss);
2742
2743           /*
2744           * Do we miss much more than hit in this file? If so,
2745           * stop bothering with read-ahead. It will only hurt.
2746            */
2747          if (mmap_miss > MMAP_LOTSAMISS)
2748                  return fpin;
2749
2750           /*
2751           * mmap read-around
2752            */
2753          fpin = maybe_unlock_mmap_for_io(vmf, fpin);
2754          ra->start = max_t(long, 0, vmf->pgoff - ra->ra_pages / 2);
2755          ra->size = ra->ra_pages;
2756          ra->async_size = ra->ra_pages / 4;
2757          ractl._index = ra->start;
2758          page_cache_ra_order(&ractl, ra, 0);
2759          return fpin;
2760 }
```

<!-- src: P0722-02 -->
清单 9-63：`mm/filemap.c`：`do_sync_mmap_readahead()`

<!-- src: P0722-03 -->
该函数属于缺页处理机制，因此调用时会持有 `struct mm_struct->mmap_lock`。由于对此锁的竞争可能很激烈，我们希望在需要从磁盘读取数据、执行 I/O 时能够释放它。若释放该锁，则必须固定正在读取的文件，也就是增加其引用计数，以防对象被释放。

<!-- page: 723 -->

<!-- src: P0723-01 -->
因此，若已释放该锁并固定了文件对象，此函数会返回指向那个 `struct file` 对象的指针，即返回已固定的文件。更多细节见第 6.2 节。

<!-- src: P0723-02 -->
如上文清单 9-60 所示，这里使用 `DEFINE_READAHEAD()` 宏定义贯穿预读调用传递的 `struct readahead_control`，并指定以 `struct file->f_ra` 作为 `struct file_ra_state` 状态。

<!-- src: P0723-03 -->
放入 `struct readahead_control` 对象的其他字段较为直接：发生缺页异常的文件、缺页页簇所属的 `struct address_space` 页缓存对象，以及 `struct vm_fault->pgoff` 指定的该页簇在页缓存对象中的页偏移。

<!-- src: P0723-04 -->
我们立即检查映射了缺页页簇的 `struct vm_area_struct`（VMA）是否设置了 `VM_RAND_READ` 标志；这表示映射将以随机方式、而非顺序方式访问。此时继续预读没有意义，因此直接中止。

<!-- src: P0723-05 -->
同样，如果 BDI 或用户将最大预读页数设为零，预读便无法继续，也要中止操作。

<!-- src: P0723-06; subsection heading and paragraph -->
#### 9.7.1.1 顺序缺页读取

接着确定采用两种模式中的哪一种执行预读。第一种是尽可能取回最大数量的预读页：当 `struct vm_area_struct`（VMA）设置了 `VM_SEQ_READ` 标志，即要求顺序预读时执行（用户已通过 `madvise()` 指定 `MADV_SEQUENTIAL`）。

<!-- src: P0723-07 -->
此时，在通过 `page_cache_sync_ra()` 执行预读之前，先尝试通过 `maybe_unlock_mmap_for_io()` 为 I/O 释放 `struct mm_struct->mmap_lock`（详细说明见缺页异常一章的清单 ??）。下文清单 9-65 将考察 `page_cache_sync_ra()`；传给它的预读最大页数为 `struct file_ra_state->ra_pages`。

<!-- src: P0723-08 -->
请注意，在这种模式下，预读从文件的当前偏移开始。我们也不会尝试跟踪缺页异常是否未命中，而是无条件地执行预读。

<!-- src: P0723-09 -->
在此模式下执行预读，最终会使“按需”预读调用 `ondemand_readahead()`；该函数用启发式方法决定预读规模。下文清单 9-70 将考察它。

<!-- src: P0723-10; subsection heading and paragraph -->
#### 9.7.1.2 `mmap` 周边读取

另一种模式不从文件的当前偏移开始，而是围绕缺页页簇读取，因为用户可能向后也可能向前读取。我们使用 `struct file_ra_state->mmap_miss` 字段跟踪预读对这个文件的帮助程度。

<!-- src: P0723-11 -->
每次调用此函数，都意味着预读缓存未命中（否则不会遇到主缺页异常），因此递增 `struct file_ra_state->mmap_miss` 计数；但当计数超过 `MMAP_LOTSAMISS` 限值的十倍时，就不再递增。

<!-- page: 724 -->

<!-- src: P0724-01 -->
每次缓存命中（即文件内发生次缺页异常）时，此计数会递减。这发生在 `do_async_mmap_readahead()` 中。

<!-- src: P0724-02 -->
如果此时计数超过 `MMAP_LOTSAMISS` 限值（硬编码为 100 页），就中止操作。

<!-- src: P0724-03 -->
否则，以最大预读规模进行预读，范围以文件中发生缺页异常的偏移为中心，必要时截取到文件起点。与顺序访问的情况一样，在通过 `page_cache_ra_order()` 执行预读前，先尝试通过 `maybe_unlock_mmap_for_io()` 释放 `struct mm_struct->mmap_lock`；下文清单 9-77 将描述前一个函数。`struct file_ra_state` 对象的配置使预读如图 9-11 所示：每个方格代表文件中的一个页簇，黑色方格表示发生缺页异常的页簇，灰色方格表示设置 `PG_readahead` 标志的位置，即下一次异步预读的起点。

<!-- src: P0724-04 -->
预读范围围绕页偏移安排在中间，而异步部分的大小为整个范围的四分之一（整数运算向下取整）。

<!-- src: P0724-05; Figure 9-11 verified against PDF image -->
图中，`ra->ra_pages` 标出整个预读范围，黑色方格的索引为 `vmf->pgoff`，灰色方格所在尾部范围的长度为 `ra->async_size`；两端的省略号表示文件还有其他页簇。

![图 9-11 原书页图：mmap 周边读取的预读范围](../images/page-0724-vector-snapshot.png)

<!-- src: P0724-06 -->
图 9-11：`mmap` 周边读取的预读范围

<!-- src: P0724-07; subsection heading and paragraph -->
#### 9.7.1.3 `read()` 同步预读

如果作为 `read()` 操作的一部分调用的 `filemap_get_pages()`（见清单 9-44 和第 9.5.2 节）无法取回该批次中的任何页簇，就通过 `page_cache_sync_readahead()` 执行同步预读，并将请求的页簇数 `req_count` 设为尚需读取的页簇数。我们在清单 9-64 中考察 `page_cache_sync_readahead()`。

<!-- src: P0724-08; Listing 9-64 begins; exact source code -->
```text
1196 /**
1197   * page_cache_sync_readahead - generic file readahead
1198   * @mapping: address_space which holds the pagecache and I/O vectors
1199   * @ra: file_ra_state which holds the readahead state
1200   * @file: Used by the filesystem for authentication.
1201   * @index: Index of first page to be read.
1202   * @req_count: Total number of pages being read by the caller.
1203   *
1204   * page_cache_sync_readahead() should be called when a cache miss happened:
1205   * it will submit the read.  The readahead logic may decide to piggyback more
1206   * pages onto the read request if access patterns suggest it will improve
1207   * performance.
1208   */
```

<!-- page: 725 -->

<!-- src: P0725-01; Listing 9-64 continued; exact source code -->
```text
1209 static inline
1210 void page_cache_sync_readahead(struct address_space *mapping,
1211                  struct file_ra_state *ra, struct file *file, pgoff_t index,
1212                  unsigned long req_count)
1213 {
1214          DEFINE_READAHEAD(ractl, file, ra, mapping, index);
1215          page_cache_sync_ra(&ractl, req_count);
1216 }
```

<!-- src: P0725-02 -->
清单 9-64：`include/linux/pagemap.h`：`page_cache_sync_readahead()`

<!-- src: P0725-03 -->
该函数用上文清单 9-60 所示的 `DEFINE_READAHEAD()` 宏声明一个 `struct readahead_control` 对象，以继续预读；其中，`struct file_ra_state` 参数 `ra` 已被 `filemap_get_pages()` 设置为指向 `struct file->f_ra`。

<!-- src: P0725-04; extractor misclassified as heading -->
随后将这个对象传给 `page_cache_sync_ra()`；下文清单 9-65 将考察它。

<!-- src: P0725-05; subsection heading and paragraph -->
#### 9.7.1.4 共用的同步预读

设置 `VM_SEQ_READ` 时调用同步预读的缺页处理路径，与通常执行同步预读的 `filemap_get_pages()` 路径，最终都会调用 `page_cache_sync_ra()`；我们在清单 9-65 中考察它。

<!-- src: P0725-06; Listing 9-65 begins; exact source code -->
```text
675  void page_cache_sync_ra(struct readahead_control *ractl,
676                  unsigned long req_count)
677  {
678          bool do_forced_ra = ractl->file && (ractl->file->f_mode & FMODE_RANDOM
);
679
680           /*
681           * Even if readahead is disabled, issue this request as readahead
682           * as we'll need it to satisfy the requested range. The forced
683           * readahead will do the right thing and limit the read to just the
684           * requested range, which we'll set to 1 page for this case.
685            */
686          if (!ractl->ra->ra_pages || blk_cgroup_congested()) {
687                  if (!ractl->file)
688                          return;
689                  req_count = 1;
690                  do_forced_ra = true;
691           }
692
693          /* be dumb */
694          if (do_forced_ra) {
695                  force_page_cache_ra(ractl, req_count);
696                  return;
697           }
698
```

<!-- page: 726 -->

<!-- src: P0726-01; Listing 9-65 continued; exact source code -->
```text
699          ondemand_readahead(ractl, NULL, req_count);
700  }
```

<!-- src: P0726-02 -->
清单 9-65：`mm/readahead.c`：`page_cache_sync_ra()`

<!-- src: P0726-03 -->
该函数首先检查文件是否设置了 `FMODE_RANDOM` 标志（即通过 `posix_fadvise()` 指定 `POSIX_FADV_RANDOM`）。

<!-- src: P0726-04 -->
通常你会预期这意味着中止预读；直到 2010 年 Linux 2.6.33 中的提交 `0141450f66c3: readahead: introduce FMODE_RANDOM for POSIX_FADV_RANDOM`，情况确实如此。

<!-- src: P0726-05 -->
但后来发现，虽然文件被标记为随机访问，`read()` 执行的读取仍会触发多次读取，而这些数据原本可以在一次操作中全部读入。

<!-- src: P0726-06 -->
此逻辑不适用于设置了 `VM_RAND_READ` 的文件后备映射缺页异常，因为这种情况在到达这里之前就已中止（而且它对此也没有用：文件后备映射确实可能随机访问，用户每次访问的是一个页簇，而非一个缓冲区容量的数据）。

<!-- src: P0726-07 -->
出现这一边界情况时，会通过 `force_page_cache_ra()` 强制预读；下文清单 9-66 将考察它。

<!-- src: P0726-08 -->
我们还要考虑完全禁用预读的情况，即 `struct file_ra_state->ra_pages` 被设为零。原因可能是设备无法支持预读、发生错误导致预读被禁用，或用户指定不应预读。注意，这里不讨论 `blk_cgroup_congested()` 检查，因为它与 cgroup 有关，超出本书范围。

<!-- src: P0726-09 -->
预读被禁用时，我们将请求限制为单个页簇，并执行强制预读，至少提供所需的最小页簇。

<!-- src: P0726-10 -->
注意，任何返回的页簇都不会立即读完，而是异步安排 I/O。调用方必须处理内容尚未处于最新状态的页簇（由 `read()` 和缺页异常要求的预读都是如此）。

<!-- src: P0726-11 -->
在更可能的、无需强制预读的情况下，则通过 `ondemand_readahead()` 执行“按需”预读；下文清单 9-70 将考察它。

<!-- src: P0726-12; subsection heading and paragraph -->
#### 9.7.1.5 强制预读

如果文件设置了 `FMODE_RANDOM`，或预读被完全禁用，使预读不应按通常方式继续，我们便通过 `force_page_cache_ra()` 强制执行一种简单的预读，见下文清单 9-66。

<!-- src: P0726-13; Listing 9-66 begins; exact source code -->
```text
296  /*
297   * Chunk the readahead into 2 megabyte units, so that we don't pin too much
298   * memory at once.
299   */
300  void force_page_cache_ra(struct readahead_control *ractl,
301                  unsigned long nr_to_read)
```

<!-- page: 727 -->

<!-- src: P0727-01; Listing 9-66 continued; exact source code -->
```text
302  {
303          struct address_space *mapping = ractl->mapping;
304          struct file_ra_state *ra = ractl->ra;
305          struct backing_dev_info *bdi = inode_to_bdi(mapping->host);
306          unsigned long max_pages, index;
307
308          if (unlikely(!mapping->a_ops->read_folio && !mapping->a_ops->readahead
))
309                  return;
310
311           /*
312           * If the request exceeds the readahead window, allow the read to
313           * be up to the optimal hardware IO size
314            */
315          index = readahead_index(ractl);
316          max_pages = max_t(unsigned long, bdi->io_pages, ra->ra_pages);
317          nr_to_read = min_t(unsigned long, nr_to_read, max_pages);
318          while (nr_to_read) {
319                  unsigned long this_chunk = (2 * 1024 * 1024) / PAGE_SIZE;
320
321                  if (this_chunk > nr_to_read)
322                          this_chunk = nr_to_read;
323                  ractl->_index = index;
324                  do_page_cache_ra(ractl, this_chunk, 0);
325
326                  index += this_chunk;
327                  nr_to_read -= this_chunk;
328           }
329  }
```

<!-- src: P0727-02 -->
清单 9-66：`mm/readahead.c`：`force_page_cache_ra()`

<!-- src: P0727-03 -->
如果页缓存对象 `struct address_space_operations` 的 `struct address_space->a_ops` 地址空间操作既未指定 `readahead()` 回调，也未指定 `read_folio()` 回调（执行预读时若未指定前者，就以后者作为后备），该函数会中止，因为这时预读根本无法继续。

<!-- src: P0727-04; extractor misclassified as heading -->
否则，执行一种简单的预读，直至所请求的页全部完成预读。

<!-- src: P0727-05 -->
`struct backing_dev_info->io_pages` 字段决定一次提交的 I/O 请求最多能读取多少页，因此为可读取的最大页数设定上限（否则这个上限由 `struct file_ra_state->ra_pages` 决定；它默认取自 `struct backing_dev_info->ra_pages`，但也能在其他地方修改）。

<!-- src: P0727-06 -->
我们以此作为 `nr_to_read` 的上限，后者表示应强制预读多少页。随后循环，每次最多读取 2 MiB 的数据块，并通过 `do_page_cahe_ra()` 完成主要工作。

<!-- page: 728 -->

<!-- src: P0728-01 -->
### 9.7.2 异步预读

<!-- src: P0728-02 -->
发生次缺页异常时执行异步预读：即缺页处理或由 `read()` 要求的文件读取在页缓存中找到了条目，而最近读出的页簇设置了 `PG_readahead` 标志。

<!-- src: P0728-03 -->
同步或异步预读逻辑会在页簇上设置这一标志，以便在下一次主缺页异常发生前再次触发预读（从而使预读操作交错进行）。重要的是，如果页簇在预读开始时已经存在于页缓存中，就不会给它设置此标志。

<!-- src: P0728-04 -->
若在 `filemap_get_pages()` 中发生由 `read()` 要求的次缺页读取操作（见上文清单 9-44），就会调用 `filemap_readahead()` 处理异步预读；我们在清单 9-67 中考察它。只有页簇已设置 `PG_readahead` 标志时才会调用此函数。

<!-- src: P0728-05; Listing 9-67 exact source code -->
```text
2534 static int filemap_readahead(struct kiocb *iocb, struct file *file,
2535                  struct address_space *mapping, struct folio *folio,
2536                  pgoff_t last_index)
2537 {
2538          DEFINE_READAHEAD(ractl, file, &file->f_ra, mapping, folio->index);
2539
2540          if (iocb->ki_flags & IOCB_NOIO)
2541                  return -EAGAIN;
2542          page_cache_async_ra(&ractl, folio, last_index - folio->index);
2543          return 0;
2544 }
```

<!-- src: P0728-06 -->
清单 9-67：`mm/filemap.c`：`filemap_readahead()`

<!-- src: P0728-07 -->
如预期，该函数用 `DEFINE_READAHEAD()` 宏（见上文清单 9-60）定义 `struct readahead_control` 对象。不过请注意，它明确将 `_index` 字段设为 `struct folio->index`，也就是令操作从标有 `PG_readahead` 的页簇开始（包括该页簇），向前推进。

<!-- src: P0728-08 -->
若内核 I/O 操作的 `struct kiocb` 状态变量 `iocb` 设置了 `IOCB_NOIO`，我们就必须以 `EAGAIN` 错误中止，因为接下来当然要执行 I/O。

<!-- src: P0728-09 -->
随后把操作交给 `page_cache_async_ra()`，并指定从此页簇开始的整个数据范围都要读取。下文清单 9-69 将考察此函数。

<!-- src: P0728-10; note -->
**注意** 如上文讨论 `filemap_get_pages()` 时所述（见清单 9-44），如果所读取页簇的范围按页对齐，且只读取了文件的一部分，就还会读取范围之后的一个页簇，即包括 `last_index`。也可能给这个页簇设置 `PG_readahead`，从而立即触发预读。这时调用 `filemap_readahead()` 时，`last_index` 等于 `struct folio->index`，因此传给 `page_cache_async_ra()` 的 `req_count` 为 0。

<!-- src: P0728-11a; paragraph continues on next physical page -->
若发生缺页异常，只要这次缺页尚属第一次尝试，`filemap_fault()` 就会无条件调用 `do_async_mmap_readahead()`，

<!-- page: 729 -->

<!-- src: P0728-11b; continuation of previous paragraph -->
而不会自行检查 `PG_readahead`；这一检查留给 `do_async_mmap_readahead()`。我们在清单 9-68 中考察该函数。

<!-- src: P0729-01; Listing 9-68 exact source code -->
```text
3032 /*
3033   * Asynchronous readahead happens when we find the page and PG_readahead,
3034   * so we want to possibly extend the readahead further.  We return the file
that
3035   * was pinned if we have to drop the mmap_lock in order to do IO.
3036   */
3037 static struct file *do_async_mmap_readahead(struct vm_fault *vmf,
3038                                              struct folio *folio)
3039 {
3040          struct file *file = vmf->vma->vm_file;
3041          struct file_ra_state *ra = &file->f_ra;
3042          DEFINE_READAHEAD(ractl, file, ra, file->f_mapping, vmf->pgoff);
3043          struct file *fpin = NULL;
3044          unsigned int mmap_miss;
3045
3046          /* If we don't want any read-ahead, don't bother */
3047          if (vmf->vma->vm_flags & VM_RAND_READ || !ra->ra_pages)
3048                  return fpin;
3049
3050          mmap_miss = READ_ONCE(ra->mmap_miss);
3051          if (mmap_miss)
3052                  WRITE_ONCE(ra->mmap_miss, --mmap_miss);
3053
3054          if (folio_test_readahead(folio)) {
3055                  fpin = maybe_unlock_mmap_for_io(vmf, fpin);
3056                  page_cache_async_ra(&ractl, folio, ra->ra_pages);
3057           }
3058          return fpin;
3059 }
```

<!-- src: P0729-02 -->
清单 9-68：`mm/filemap.c`：`do_async_mmap_readahead()`

<!-- src: P0729-03 -->
该函数按预期通过 `DEFINE_READAHEAD()` 宏定义预读对象（见上文清单 9-60），并保留了上文第 9.7.1 节所述同步预读的文件固定逻辑。

<!-- src: P0729-04 -->
若 `struct vm_area_struct`（VMA）映射指定了 `VM_RAND_READ` 标志，或者预读已禁用，就无须处理，直接退出。

<!-- src: P0729-05 -->
否则，更新 `struct file_ra_state->mmap_miss` 字段。即使该页簇没有 `PG_readahead` 标志，也会减少未命中计数，因为发生次缺页异常本身便意味着缓存命中。

<!-- src: P0729-06 -->
最后，若设置了 `PG_readahead`，就继续调用异步预读：先通过 `maybe_unlock_mmap_for_io()` 执行释放 `struct mm_struct->mmap_lock` 的步骤，然后由 `page_cache_async_ra()` 执行预读；下文清单 9-69 将考察它。

<!-- page: 730 -->

<!-- src: P0730-01; subsection heading and paragraph -->
#### 9.7.2.1 共用的异步预读

由 `read()` 要求的异步预读和由缺页异常触发的异步预读，最终都交给 `page_cache_async_ra()`；下文清单 9-69 将考察它（省略超出本书范围的 cgroup 逻辑）。

<!-- src: P0730-02; Listing 9-69 exact source code -->
```text
703  void page_cache_async_ra(struct readahead_control *ractl,
704                  struct folio *folio, unsigned long req_count)
705  {
706          /* no readahead */
707          if (!ractl->ra->ra_pages)
708                  return;
709
710           /*
711           * Same bit is used for PG_readahead and PG_reclaim.
712            */
713          if (folio_test_writeback(folio))
714                  return;
715
716          folio_clear_readahead(folio);
...
721          ondemand_readahead(ractl, folio, req_count);
722  }
```

<!-- src: P0730-03 -->
清单 9-69：`mm/readahead.c`：`page_cache_async_ra()`

<!-- src: P0730-04 -->
如果预读被禁用（`struct file_ra_state->ra_pages` 字段为零），这里就无事可做，直接中止。

<!-- src: P0730-05 -->
否则，要谨慎处理回写：`PG_writeback` 意味着 `PG_reclaim` 标志可能已设置，而 `PG_readahead` 与它复用同一个标志位。因此，为避免意外设置此位而引发错误，这里会中止操作。

<!-- src: P0730-06 -->
否则，由于现在即将处理该标志，我们先清除 `PG_readahead`，以免并发的异步预读操作启动。

<!-- src: P0730-07 -->
最后，把实际预读交给 `ondemand_readahead()` 执行按需预读；下文清单 9-70 将考察它。

<!-- src: P0730-08 -->
### 9.7.3 按需预读

<!-- src: P0730-09 -->
当发生异步预读，或发生由 `read()` 要求的同步预读（经由上文清单 9-44 所示的 `filemap_get_pages()`），或在存在 `VM_SEQ_READ` 标志时发生由缺页异常要求的同步预读，内核最终都会执行“按需”预读。

<!-- src: P0730-10 -->
在这种情况下，内核可以在预读过程中用启发式方法决定如何调整预读，而不必由调用方强制指定。

<!-- src: P0730-11a; paragraph continues on next physical page -->
由于这个函数相当复杂，且依赖启发式方法，我们会简要考察一系列顺序

<!-- page: 731 -->

<!-- src: P0730-11b; continuation of previous paragraph -->
`read()` 操作的一个例子：每次读取一个页，读取的是尚未进入页缓存的一个很大的文件，最大预读页数为 32，如图 9-12 所示。

<!-- src: P0731-01; Figure 9-12 verified against original PDF image -->
图中，虚线方格表示页簇尚未进入页缓存；阴影方格表示 `filemap_get_pages()` 当前正在读取的页簇；字母 `R` 表示设置了 `PG_readahead` 标志的页簇。流程从一次 4 页的同步预读开始，后续异步预读范围依次扩大为 8、16、32 页，并保持在最多 32 页；每次标有 `R` 的位置触发下一次预读。

![图 9-12 原书页图：顺序单页读取时的按需 read() 预读示例](../images/page-0731-vector-snapshot.png)

<!-- src: P0731-02 -->
图 9-12：顺序单页读取时按需 `read()` 预读的示例

<!-- src: P0731-03 -->
请注意，虚线方格表示尚未进入页缓存的页簇，阴影方格表示 `filemap_get_pages()` 当前正在读取的页簇（见清单 9-44），`R` 表示带有 `PG_readahead` 标志的页簇。

<!-- src: P0731-04 -->
我们马上会看到，在最大预读页数为 32（这是典型默认值）、且每次只读取一页时，初始同步预读被调整为 4 页。这由 `get_init_ra_size()` 决定（见下文清单 9-76）。

<!-- src: P0731-05 -->
第一个设置 `PG_readahead` 的页簇与起点的偏移为请求大小（此例中为一页）。由于范围按页对齐时，`filemap_get_pages()` 会额外读取最后一个请求页之后的一页（详见清单 9-44 附近的讨论），所以第一次同步预读之后，我们总会立即触发第一次异步预读。

<!-- src: P0731-06 -->
这第一次异步预读随后使预读规模翻倍至 8 页，这是由 `get_next_ra_size()` 决定的（见清单 9-72）。

<!-- src: P0731-07 -->
此后，过程继续，直到达到最大预读规模 32 页。请注意，我们会形成一种模式：开始处理与下一批预读页簇对应的次缺页异常时，就启动异步预读；因此在顺序读取中不断避免主缺页异常，符合预期目标。

<!-- src: P0731-08a; paragraph continues on next physical page -->
即使用户关闭文件描述符，又打开另一个描述符读取同一文件（因此我们无法再取得原来 `struct file->f_ra` 中的 `struct file_ra_state` 对象），在遇到下一个 `PG_readahead` 时，仍可通过 `page_cache_next_miss()` 恢复此状态（其使用上下文见下文清单 9-71）。事实上，即使同步预读并非该文件中的第一次预读，我们也会尝试寻找

<!-- page: 732 -->

<!-- src: P0731-08b; continuation of previous paragraph -->
基于上下文的顺序读取证据，方法是调用 `try_context_readahead()`（见下文清单 9-73）。

<!-- src: P0732-01 -->
无论哪一种情况，只要有任何顺序读取的证据，按需预读都会尽力把页读入内存，因为数据已在内存中相较于必须等待从磁盘读取，具有显著性能优势。

<!-- src: P0732-02 -->
如内存回收一章将讨论的，内核会很快把数据读入页缓存，但在内存压力下也会同样迅速地将其回收，因此这里采用较为宽松的预读方式完全可行。

<!-- src: P0732-03 -->
下面详细考察执行按需预读的 `ondemand_readahead()`；我们从清单 9-70 开始。

<!-- src: P0732-04; Listing 9-70 exact source code -->
```text
553  /*
554   * A minimal readahead algorithm for trivial sequential/random reads.
555   */
556  static void ondemand_readahead(struct readahead_control *ractl,
557                  struct folio *folio, unsigned long req_size)
558  {
559          struct backing_dev_info *bdi = inode_to_bdi(ractl->mapping->host);
560          struct file_ra_state *ra = ractl->ra;
561          unsigned long max_pages = ra->ra_pages;
562          unsigned long add_pages;
563          pgoff_t index = readahead_index(ractl);
564          pgoff_t expected, prev_index;
565          unsigned int order = folio ? folio_order(folio) : 0;
566
567           /*
568           * If the request exceeds the readahead window, allow the read to
569           * be up to the optimal hardware IO size
570            */
571          if (req_size > max_pages && bdi->io_pages > max_pages)
572                  max_pages = min(req_size, bdi->io_pages);
```

<!-- src: P0732-05 -->
清单 9-70：`mm/readahead.c`：`ondemand_readahead()` 的开头部分

<!-- src: P0732-06 -->
首先从 `struct readahead_control` 对象取得预读起始索引；如果提供了页簇，还要取得其阶（提供页簇意味着这是异步预读）。同时，将由 `struct file_ra_state->ra_pages` 得出的最大预读页数存入 `max_pages`。

<!-- src: P0732-07 -->
随后检查请求的预读规模是否超过最大页数。若超过，这个最大页数并非硬性限制；而是改用 `struct backing_dev_info->io_pages` 字段，即单次 I/O 操作可取得的最佳最大页数，作为最大页数。

<!-- src: P0732-08 -->
建立初始状态后，我们开始用启发式方法判断当前预读进展及下一步行动；见清单 9-71。

<!-- page: 733 -->

<!-- src: P0733-01; Listing 9-71 begins; exact source code -->
```text
574           /*
575           * start of file
576            */
577          if (!index)
578                  goto initial_readahead;
579
580           /*
581           * It's the expected callback index, assume sequential access.
582           * Ramp up sizes, and push forward the readahead window.
583            */
584          expected = round_up(ra->start + ra->size - ra->async_size,
585                          1UL << order);
586          if (index == expected || index == (ra->start + ra->size)) {
587                  ra->start += ra->size;
588                  ra->size = get_next_ra_size(ra, max_pages);
589                  ra->async_size = ra->size;
590                  goto readit;
591           }
592
593           /*
594           * Hit a marked folio without valid readahead state.
595           * E.g. interleaved reads.
596           * Query the pagecache for async_size, which normally equals to
597           * readahead size. Ramp it up and use it as the new readahead size.
598            */
599          if (folio) {
600                  pgoff_t start;
601
602                  rcu_read_lock();
603                  start = page_cache_next_miss(ractl->mapping, index + 1,
604                                     max_pages);
605                  rcu_read_unlock();
606
607                  if (!start || start - index > max_pages)
608                          return;
609
610                  ra->start = start;
611                  ra->size = start - index;       /* old async_size */
612                  ra->size += req_size;
613                  ra->size = get_next_ra_size(ra, max_pages);
614                  ra->async_size = ra->size;
615                  goto readit;
616           }
617
618           /*
619           * oversize read
620            */
```

<!-- page: 734 -->

<!-- src: P0734-01; Listing 9-71 continued; exact source code -->
```text
621          if (req_size > max_pages)
622                  goto initial_readahead;
623
624           /*
625           * sequential cache miss
626           * trivial case: (index - prev_index) == 1
627           * unaligned reads: (index - prev_index) == 0
628            */
629          prev_index = (unsigned long long)ra->prev_pos >> PAGE_SHIFT;
630          if (index - prev_index <= 1UL)
631                  goto initial_readahead;
632
633           /*
634           * Query the page cache and look for the traces(cached history pages)
635           * that a sequential stream would leave behind.
636            */
637          if (try_context_readahead(ractl->mapping, ra, index, req_size,
638                            max_pages))
639                  goto readit;
```

<!-- src: P0734-02 -->
清单 9-71：`mm/readahead.c`：`ondemand_readahead()` 的启发式判断

<!-- src: P0734-03 -->
对预读处于文件开头的情况，我们有专门处理：若预读索引为 0，就立即转入该处理。

<!-- src: P0734-04 -->
接下来考虑异步预读：我们预期它恰好在范围终点之前 `struct file_ra_state->async_size` 页处启动（例如见图 9-11）。若异步预读命中，就准备下一次预读。

<!-- src: P0734-05 -->
此时继续执行预读，把下一次预读的起点放在上一批预读所填充页簇之后，令异步部分的大小等于预读规模（即将它置于下一批预读的开头），并通过 `get_next_ra_size()` 取得新的预读规模；我们在清单 9-72 中考察该函数。

<!-- src: P0734-06; Listing 9-72 begins; exact source code -->
```text
351  /*
352   *  Get the previous window size, ramp it up, and
353   *  return it as the new window size.
354   */
355  static unsigned long get_next_ra_size(struct file_ra_state *ra,
356                                        unsigned long max)
357  {
358          unsigned long cur = ra->size;
359
360          if (cur < max / 16)
361                  return 4 * cur;
362          if (cur <= max / 2)
363                  return 2 * cur;
```

<!-- page: 735 -->

<!-- src: P0735-01; Listing 9-72 continued; exact source code -->
```text
364          return max;
365  }
```

<!-- src: P0735-02 -->
清单 9-72：`mm/readahead.c`：`get_next_ra_size()`

<!-- src: P0735-03 -->
这完全是启发式算法：若当前规模小于最大值的十六分之一，便扩大为四倍（这意味着最多只需两次扩大操作便能超过这一阈值）；若不大于最大预读规模的一半，则扩大为两倍；否则设为最大预读规模。

<!-- src: P0735-04 -->
请注意，由于现在会执行这次预读，当遇到下一块开头那个设置了 `PG_readahead` 的页簇时，所有预读页应已就位，我们不应遇到主缺页异常。

<!-- src: P0735-05 -->
如果确实遇到主缺页异常（例如访问预读范围之外的页簇，或读取交错进行），`struct file->f_ra` 就会被重置。

<!-- src: P0735-06 -->
这时，我们可能遇到一个带有 `PG_readahead` 标志、却出现在预期之外位置的页簇。此时调用方的异步预读处理程序会设置 `folio` 参数，所以可以明确检查。

<!-- src: P0735-07 -->
这里尝试通过 `page_cache_next_miss()` 用启发式方法确定下一块的位置；该函数从当前点开始扫描页缓存，寻找一个未驻留的页。

<!-- src: P0735-08 -->
如果找不到，或者找到的位置超过最大预读页数，就中止。

<!-- src: P0735-09 -->
否则，利用启发式取得的信息设置下一次预读，方式与在预期位置发现标志时完全相同。

<!-- src: P0735-10 -->
接下来考虑请求方要求的页数超过最大值的情形（即使计入对 `struct backing_dev_info->io_pages` 应用的增量，仍超过最大值）。我们把它视作初始预读，稍后再讨论。

<!-- src: P0735-11 -->
每次读取时，`filemap_read()` 都会更新 `struct file_ra_state->prev_pos`，记录上一次由 `read()` 要求的读取位置。如果该位置距当前点为 0 或 1 页，我们再次把它视作初始预读，因为这意味着顺序读取时缓存未命中。

<!-- src: P0735-12 -->
这种情况可能来自一系列每次读取一页的 `read()` 调用；它们合起来构成顺序读取，因此说明在此基础上执行预读是合理的。

<!-- src: P0735-13 -->
最后，我们完全转向启发式判断：通过 `try_context_readahead()` 尽力寻找表示顺序读取正在进行的痕迹。下文清单 9-73 将考察该函数。

<!-- src: P0735-14; Listing 9-73 begins; exact source code -->
```text
424  static int try_context_readahead(struct address_space *mapping,
425                                   struct file_ra_state *ra,
426                                   pgoff_t index,
427                                   unsigned long req_size,
428                                   unsigned long max)
429  {
```

<!-- page: 736 -->

<!-- src: P0736-01; Listing 9-73 continued; exact source code -->
```text
430          pgoff_t size;
431
432          size = count_history_pages(mapping, index, max);
433
434           /*
435           * not enough history pages:
436           * it could be a random read
437            */
438          if (size <= req_size)
439                  return 0;
440
441           /*
442           * starts from beginning of file:
443           * it is a strong indication of long-run stream (or whole-file-read)
444            */
445          if (size >= index)
446                  size *= 2;
447
448          ra->start = index;
449          ra->size = min(size + req_size, max);
450          ra->async_size = 1;
451
452          return 1;
453  }
```

<!-- src: P0736-02 -->
清单 9-73：`mm/readahead.c`：`try_context_readahead()`

<!-- src: P0736-03 -->
它使用 `count_history_pages()`（下文清单 9-74 将考察）统计从 `index - 1` 到 `index - max` 中有多少页存在于页缓存，以此估计连续缓存的页数，从而判断是否存在顺序读取模式。

<!-- src: P0736-04 -->
如果统计规模小于请求的规模，就接受这不是顺序读取模式的判断。

<!-- src: P0736-05 -->
否则，就认定它是顺序读取。如果已缓存页数 `size` 等于或超过 `index`，即文件中的偏移，这说明从文件开头直到此处的条目都已存入页缓存，强烈暗示正在读取整个文件；此时将 `size` 翻倍，以增加即将设置的预读规模。

<!-- src: P0736-06 -->
然后设置 `struct file_ra_state` 的字段，使预读从当前索引开始，读取先前已确定为连续读入的规模（可能已翻倍）与请求规模之和（但不超过最大预读规模），并安排在本块末尾触发下一次异步预读。

<!-- src: P0736-07; extractor misclassified as code -->
下面在清单 9-74 中考察 `count_history_pages()`：

<!-- src: P0736-08; Listing 9-74 begins; exact source code -->
```text
406  /*
407   * Count contiguously cached pages from @index-1 to @index-@max,
408   * this count is a conservative estimation of
409   *      - length of the sequential read sequence, or
```

<!-- page: 737 -->

<!-- src: P0737-01; Listing 9-74 continued; exact source code -->
```text
410   *      - thrashing threshold in memory tight systems
411   */
412  static pgoff_t count_history_pages(struct address_space *mapping,
413                                     pgoff_t index, unsigned long max)
414  {
415          pgoff_t head;
416
417          rcu_read_lock();
418          head = page_cache_prev_miss(mapping, index - 1, max);
419          rcu_read_unlock();
420
421          return index - 1 - head;
422  }
```

<!-- src: P0737-02 -->
清单 9-74：`mm/readahead.c`：`count_history_pages()`

<!-- src: P0737-03 -->
该函数使用 `page_cache_prev_miss()` 在描述 `struct address_space` 页缓存对象的可扩展数组中向后扫描，返回从 `index - 1` 开始遇到的第一个缓存中不存在的条目的索引。

<!-- src: P0737-04 -->
用 `index - 1` 减去这个索引，便得出连续范围。最后，在应用上述全部启发式方法后，我们实际执行预读；见下文清单 9-75。

<!-- src: P0737-05; Listing 9-75 begins; exact source code -->
```text
641           /*
642           * standalone, small random read
643           * Read as is, and do not pollute the readahead state.
644            */
645          do_page_cache_ra(ractl, req_size, 0);
646          return;
647
648  initial_readahead:
649          ra->start = index;
650          ra->size = get_init_ra_size(req_size, max_pages);
651          ra->async_size = ra->size > req_size ? ra->size - req_size : ra->size;
652
653  readit:
654           /*
655           * Will this read hit the readahead marker made by itself?
656           * If so, trigger the readahead marker hit now, and merge
657           * the resulted next readahead window into the current one.
658           * Take care of maximum IO pages as above.
659            */
660          if (index == ra->start && ra->size == ra->async_size) {
661                  add_pages = get_next_ra_size(ra, max_pages);
662                  if (ra->size + add_pages <= max_pages) {
663                          ra->async_size = add_pages;
664                          ra->size += add_pages;
665                  } else {
666                          ra->size = max_pages;
```

<!-- page: 738 -->

<!-- src: P0738-01; Listing 9-75 continued; exact source code -->
```text
667                          ra->async_size = max_pages >> 1;
668                    }
669           }
670
671          ractl->_index = ra->start;
672          page_cache_ra_order(ractl, ra, order);
673  }
```

<!-- src: P0738-02 -->
清单 9-75：`mm/readahead.c`：`ondemand_readahead()` 的预读调用

<!-- src: P0738-03 -->
如果检测不到顺序预读，就把此次读取视为随机读取，交给 `do_page_cache_ra()` 执行预读，并指定前瞻量为零，同时完全不修改预读状态。

<!-- src: P0738-04 -->
如果要执行初始预读，就将起点重置为当前索引，并通过启发式函数 `get_init_ra_size()` 确定预读规模；下文清单 9-76 将考察它。

<!-- src: P0738-05 -->
我们设置下一次异步预读的位置（由 `struct file_ra_state->async_size` 指定）：若新确定的规模超过请求规模，就从范围末端向前偏移与新规模相等的页数；否则，偏移请求规模。

<!-- src: P0738-06; Listing 9-76 exact source code -->
```text
331  /*
332   * Set the initial window size, round to next power of 2 and square
333   * for small size, x 4 for medium, and x 2 for large
334   * for 128k (32 page) max ra
335   * 1-2 page = 16k, 3-4 page 32k, 5-8 page = 64k, > 8 page = 128k initial
336   */
337  static unsigned long get_init_ra_size(unsigned long size, unsigned long max)
338  {
339          unsigned long newsize = roundup_pow_of_two(size);
340
341          if (newsize <= max / 32)
342                  newsize = newsize * 4;
343          else if (newsize <= max / 4)
344                  newsize = newsize * 2;
345           else
346                  newsize = max;
347
348          return newsize;
349  }
```

<!-- src: P0738-07 -->
清单 9-76：`mm/readahead.c`：`get_init_ra_size()`

<!-- src: P0738-08 -->
该函数用启发式方法确定规模：将请求规模向上取整到最近的 2 的幂并取平方，然后若其不大于最大预读规模的三十二分之一，就乘以 4；若不大于最大预读规模的四分之一，就乘以 2；否则直接设为最大预读规模。

<!-- page: 739 -->

<!-- src: P0739-01 -->
随后流程落到 `readit` 标签，执行顺序预读；上面的其他逻辑也会调用这同一段代码。

<!-- src: P0739-02 -->
还要额外检查能否合并下一次异步预读的触发点；若可以，就进行合并（请注意，下一个 `PG_readahead` 标志要么位于下一批预读块的开头，要么在达到最大预读页数上限时位于该块的中间）。

<!-- src: P0739-03 -->
最后，设置 `struct readahead_control` 的预读索引，再把实际预读工作交给 `page_cache_ra_order()`；下文清单 9-77 将考察它。

<!-- src: P0739-04 -->
### 9.7.4 共用预读代码

<!-- src: P0739-05 -->
最终有两个执行页缓存预读的函数：下文清单 9-77 所示的 `page_cache_ra_order()`，以及清单 9-78 所示的 `do_page_cache_ra()`。

<!-- src: P0739-06; Listing 9-77 begins; exact source code -->
```text
490  void page_cache_ra_order(struct readahead_control *ractl,
491                  struct file_ra_state *ra, unsigned int new_order)
492  {
493          struct address_space *mapping = ractl->mapping;
494          pgoff_t index = readahead_index(ractl);
495          pgoff_t limit = (i_size_read(mapping->host) - 1) >> PAGE_SHIFT;
496          pgoff_t mark = index + ra->size - ra->async_size;
497          int err = 0;
498          gfp_t gfp = readahead_gfp_mask(mapping);
499
500          if (!mapping_large_folio_support(mapping) || ra->size < 4)
501                  goto fallback;
502
503          limit = min(limit, index + ra->size - 1);
504
505          if (new_order < MAX_PAGECACHE_ORDER) {
506                  new_order += 2;
507                  if (new_order > MAX_PAGECACHE_ORDER)
508                          new_order = MAX_PAGECACHE_ORDER;
509                  while ((1 << new_order) > ra->size)
510                            new_order--;
511           }
512
513          filemap_invalidate_lock_shared(mapping);
514          while (index <= limit) {
515                  unsigned int order = new_order;
516
517                  /* Align with smaller pages if needed */
518                  if (index & ((1UL << order) - 1)) {
519                          order = __ffs(index);
520                          if (order == 1)
521                                  order = 0;
```

<!-- page: 740 -->

<!-- src: P0740-01; Listing 9-77 continued; exact source code -->
```text
522                    }
523                  /* Don't allocate pages past EOF */
524                  while (index + (1UL << order) - 1 > limit) {
525                          if (--order == 1)
526                                  order = 0;
527                    }
528                  err = ra_alloc_folio(ractl, index, mark, order, gfp);
529                  if (err)
530                          break;
531                  index += 1UL << order;
532           }
533
534          if (index > limit) {
535                  ra->size += index - limit - 1;
536                  ra->async_size += index - limit - 1;
537           }
538
539          read_pages(ractl);
540          filemap_invalidate_unlock_shared(mapping);
541
542           /*
543           * If there were already pages in the page cache, then we may have
544           * left some gaps.  Let the regular readahead code take care of this
545           * situation.
546            */
547          if (!err)
548                  return;
549  fallback:
550          do_page_cache_ra(ractl, ra->size, ra->async_size);
551  }
```

<!-- src: P0740-02 -->
清单 9-77：`mm/readahead.c`：`page_cache_ra_order()`

<!-- src: P0740-03 -->
该函数通过 `mapping_large_folio_support()` 判断继续执行还是转入后备路径。这一部分超出本书范围，而且只有文件系统启用了大页簇支持时才会使用；具备这种支持的文件系统只占少数。无论如何，它仅在透明大页功能可用时才相关，所以此函数超出本书讨论范围，在这里只供参考。

<!-- src: P0740-04 -->
这里我们主要注意：后备路径和强制预读都会使用 `do_page_cache_ra()` 执行预读；清单 9-78 将考察它。

<!-- src: P0740-05; Listing 9-78 begins; exact source code -->
```text
269  /*
270   * do_page_cache_ra() actually reads a chunk of disk.  It allocates
271   * the pages first, then submits them for I/O. This avoids the very bad
272   * behaviour which would occur if page allocations are causing VM writeback.
273   * We really don't want to intermingle reads and writes like that.
274   */
275  static void do_page_cache_ra(struct readahead_control *ractl,
```

<!-- page: 741 -->

<!-- src: P0741-01; Listing 9-78 continued; exact source code -->
```text
276                  unsigned long nr_to_read, unsigned long lookahead_size)
277  {
278          struct inode *inode = ractl->mapping->host;
279          unsigned long index = readahead_index(ractl);
280          loff_t isize = i_size_read(inode);
281          pgoff_t end_index;      /* The last page we want to read */
282
283          if (isize == 0)
284                  return;
285
286          end_index = (isize - 1) >> PAGE_SHIFT;
287          if (index > end_index)
288                  return;
289          /* Don't read past the page containing the last byte of the file */
290          if (nr_to_read > end_index - index)
291                  nr_to_read = end_index - index + 1;
292
293          page_cache_ra_unbounded(ractl, nr_to_read, lookahead_size);
294  }
```

<!-- src: P0741-02 -->
清单 9-78：`mm/readahead.c`：`do_page_cache_ra()`

<!-- src: P0741-03 -->
若从 `page_cache_ra_order()` 回退，`lookahead_size` 参数设为 `struct file_ra_state->async_size`；否则，无论是 `ondemand_readahead()` 中的随机预读（见清单 9-75），还是通过 `force_page_cache_ra()` 执行的强制预读（见清单 ??），它都会设为零。

<!-- src: P0741-04 -->
函数先检查文件此时是否已被截断，即大小是否为零；若是，就中止。同样，如果设置在 `struct readahead_control->_index` 中的起始索引，超过根据文件大小确定的最后一个数据页，也会中止。

<!-- src: P0741-05 -->
最后，按文件大小限制读取页数，然后将实际预读操作交给 `page_cache_ra_unbounded()`；下文清单 9-79 将考察它。

<!-- src: P0741-06; Listing 9-79 begins; exact source code -->
```text
186  /**
187   * page_cache_ra_unbounded - Start unchecked readahead.
188   * @ractl: Readahead control.
189   * @nr_to_read: The number of pages to read.
190   * @lookahead_size: Where to start the next readahead.
191   *
192   * This function is for filesystems to call when they want to start
193   * readahead beyond a file's stated i_size.  This is almost certainly
194   * not the function you want to call.  Use page_cache_async_readahead()
195   * or page_cache_sync_readahead() instead.
196   *
197   * Context: File is referenced by caller.  Mutexes may be held by caller.
198   * May sleep, but will not reenter filesystem to reclaim memory.
199   */
```

<!-- page: 742 -->

<!-- src: P0742-01; Listing 9-79 continued; exact source code -->
```text
200  void page_cache_ra_unbounded(struct readahead_control *ractl,
201                  unsigned long nr_to_read, unsigned long lookahead_size)
202  {
203          struct address_space *mapping = ractl->mapping;
204          unsigned long index = readahead_index(ractl);
205          gfp_t gfp_mask = readahead_gfp_mask(mapping);
206          unsigned long i;
207
208           /*
209           * Partway through the readahead operation, we will have added
210           * locked pages to the page cache, but will not yet have submitted
211           * them for I/O.  Adding another page may need to allocate memory,
212           * which can trigger memory reclaim.  Telling the VM we're in
213           * the middle of a filesystem operation will cause it to not
214           * touch file-backed pages, preventing a deadlock.  Most (all?)
215           * filesystems already specify __GFP_NOFS in their mapping's
216           * gfp_mask, but let's be explicit here.
217            */
218          unsigned int nofs = memalloc_nofs_save();
219
220          filemap_invalidate_lock_shared(mapping);
221           /*
222           * Preallocate as many pages as we will need.
223            */
224          for (i = 0; i < nr_to_read; i++) {
225                  struct folio *folio = xa_load(&mapping->i_pages, index + i);
226
227                  if (folio && !xa_is_value(folio)) {
228                            /*
229                           * Page already present?  Kick off the current batch
230                           * of contiguous pages before continuing with the
231                           * next batch.  This page may be the one we would
232                           * have intended to mark as Readahead, but we don't
233                           * have a stable reference to this page, and it's
234                           * not worth getting one just for that.
235                              */
236                          read_pages(ractl);
237                            ractl->_index++;
238                          i = ractl->_index + ractl->_nr_pages - index - 1;
239                          continue;
240                    }
241
242                  folio = filemap_alloc_folio(gfp_mask, 0);
243                  if (!folio)
244                          break;
245                  if (filemap_add_folio(mapping, folio, index + i,
246                                          gfp_mask) < 0) {
```

<!-- page: 743 -->

<!-- src: P0743-01; Listing 9-79 continued; exact source code -->
```text
247                          folio_put(folio);
248                          read_pages(ractl);
249                            ractl->_index++;
250                          i = ractl->_index + ractl->_nr_pages - index - 1;
251                          continue;
252                    }
253                  if (i == nr_to_read - lookahead_size)
254                          folio_set_readahead(folio);
255                    ractl->_nr_pages++;
256           }
257
258           /*
259           * Now start the IO.  We ignore I/O errors - if the folio is not
260           * uptodate then the caller will launch read_folio again, and
261           * will then handle the error.
262            */
263          read_pages(ractl);
264          filemap_invalidate_unlock_shared(mapping);
265          memalloc_nofs_restore(nofs);
266  }
```

<!-- src: P0743-02 -->
清单 9-79：`mm/readahead.c`：`page_cache_ra_unbounded()`

<!-- src: P0743-03 -->
该函数承担分配页簇、将其放入页缓存、再触发底层块设备把数据读入页簇的主要工作。

<!-- src: P0743-04 -->
我们使用 `readahead_gfp_mask()` 确定物理内存分配所用的 GFP 标志。该函数通过 `mapping_gfp_mask()` 得到适合 `struct address_space` 映射的标志，同时指定 `__GFP_NORETRY` 和 `__GFP_NOWARN`，以防此处分配失败时重试或发出警告。详见第二章物理内存的第 2.6 节。

<!-- src: P0743-05 -->
我们还使用 `memalloc_nofs_save()`，隐式阻止此处的分配设置 `__GFP_FS`，避免死锁。同样，详情见物理内存一章。

<!-- src: P0743-06 -->
通过 `filemap_invalidate_lock_shared()` 在整个操作期间取得失效锁（事后通过 `filemap_invalidate_unlock_shared()` 释放），防止并发操作执行任何可能的失效处理而造成干扰。

<!-- src: P0743-07 -->
接着循环遍历与页缓存 `struct address_space` 对象关联的可扩展数组中的每一页，首先检查是否不知何故该页簇其实已经在页缓存中。

<!-- src: P0743-08 -->
若已存在，就通过 `read_pages()` 为这些页启动 I/O（见下文清单 9-80），并相应更新索引计数，以计入此前读取的页，再继续循环。

<!-- src: P0743-09a; paragraph continues on next physical page -->
否则，先通过 `filemap_alloc_folio()` 分配一个 0 阶页簇（高阶页簇由 `do_page_cache_ra()` 处理，其逻辑超出了本书范围），再通过

<!-- page: 744 -->

<!-- src: P0743-09b; continuation of previous paragraph -->
`filemap_add_folio()` 将其加入页缓存（更多细节见清单 9-54，原书此处的节号缺失）。请注意，该函数返回已锁定、准备写入数据的页簇。

<!-- src: P0744-01 -->
若加入页缓存失败，我们就放弃页簇引用，并像页已经存在时那样通过 `read_pages()` 尝试把数据读入这些页，然后越过已读页继续循环。

<!-- src: P0744-02 -->
接下来，当索引等于预读总规模减去前瞻规模时，代码设置 `PG_readahead` 标志。

<!-- src: P0744-03; note -->
**注意** 为求完整，还需指出：对于高阶页簇，在 `page_cache_ra_order()` 调用的 `ra_alloc_folio()` 中也会设置此标志；但这同样超出本书范围，所以不再深入讨论。

<!-- src: P0744-04 -->
完成后，通过 `read_pages()` 启动实际的物理预读，如下文清单 9-80 所示。

<!-- src: P0744-05 -->
### 9.7.5 物理预读

<!-- src: P0744-06 -->
为预读而实际从磁盘读取数据的工作由 `read_pages()` 完成；我们在清单 9-80 中考察它（省略超出本书范围的块设备 plug 逻辑及一项多余的错误检查）。

<!-- src: P0744-07; Listing 9-80 begins; exact source code -->
```text
146  static void read_pages(struct readahead_control *rac)
147  {
148          const struct address_space_operations *aops = rac->mapping->a_ops;
149          struct folio *folio;
...
152          if (!readahead_count(rac))
153                  return;
...
157          if (aops->readahead) {
158                  aops->readahead(rac);
159                    /*
160                   * Clean up the remaining folios.  The sizes in ->ra
161                   * may be used to size the next readahead, so make sure
162                   * they accurately reflect what happened.
163                     */
164                  while ((folio = readahead_folio(rac)) != NULL) {
165                          unsigned long nr = folio_nr_pages(folio);
166
167                          folio_get(folio);
168                          rac->ra->size -= nr;
169                          if (rac->ra->async_size >= nr) {
170                                  rac->ra->async_size -= nr;
171                                  filemap_remove_folio(folio);
172                            }
173                          folio_unlock(folio);
174                          folio_put(folio);
```

<!-- page: 745 -->

<!-- src: P0745-01; Listing 9-80 continued; exact source code -->
```text
175                    }
176          } else {
177                  while ((folio = readahead_folio(rac)) != NULL)
178                          aops->read_folio(rac->file, folio);
179           }
...
184  }
```

<!-- src: P0745-02 -->
清单 9-80：`mm/readahead.c`：`read_pages()`

<!-- src: P0745-03 -->
首先通过 `readahead_count()` 检查 `struct readahead_control->_nr_pages`；若为零，就无事可做，直接中止。

<!-- src: P0745-04 -->
随后决定如何继续。如果文件系统在 `struct address_space_operations` 类型的 `struct address_space->a_ops` 地址空间操作中提供了 `readahead()` 处理程序，就用它让文件系统执行实际预读，把数据读入各页簇。

<!-- src: P0745-05 -->
若未提供，就退回到通过 `readahead_folio()` 逐个取回范围内页簇，再分别调用 `struct address_space_operations->read_folio` 手动执行预读。

<!-- src: P0745-06 -->
如果文件系统无法预读全部页簇，我们就手动遍历剩余页簇，并通过 `filemap_remove_folio()` 将其彻底移出页缓存（更多细节见第 9.9 节的清单 9-88）。

<!-- src: P0745-07 -->
此时还要确保更新 `struct file_ra_state->async_size`，使其在预读范围内继续有效。

<!-- src: P0745-08 -->
文件系统指定的 `struct address_space_operations->read_folio` 处理程序通常首先使用 `readahead_folio()` 取得页簇；后备处理程序也是如此，因此我们在清单 9-81 中考察它。

<!-- src: P0745-09; Listing 9-81 exact source code -->
```text
1277 /**
1278   * readahead_folio - Get the next folio to read.
1279   * @ractl: The current readahead request.
1280   *
1281   * Context: The folio is locked.  The caller should unlock the folio once
1282   * all I/O to that folio has completed.
1283   * Return: A pointer to the next folio, or %NULL if we are done.
1284   */
1285 static inline struct folio *readahead_folio(struct readahead_control *ractl)
1286 {
1287          struct folio *folio = __readahead_folio(ractl);
1288
1289          if (folio)
1290                  folio_put(folio);
1291          return folio;
1292 }
```

<!-- page: 746 -->

<!-- src: P0746-01 -->
清单 9-81：`include/linux/pagemap.h`：`readahead_folio()`

<!-- src: P0746-02 -->
该函数只把主要工作交给 `__readahead_folio()`，完成后递减页簇的引用计数，解除对它的固定。我们在清单 9-82 中考察 `__readahead_folio()`（省略一些会分散注意力的错误检查）。

<!-- src: P0746-03; Listing 9-82 exact source code -->
```text
1241 static inline struct folio *__readahead_folio(struct readahead_control *ractl)
1242 {
1243          struct folio *folio;
...
1246          ractl->_nr_pages -= ractl->_batch_count;
1247          ractl->_index += ractl->_batch_count;
1248
1249          if (!ractl->_nr_pages) {
1250                  ractl->_batch_count = 0;
1251                  return NULL;
1252           }
1253
1254          folio = xa_load(&ractl->mapping->i_pages, ractl->_index);
...
1256          ractl->_batch_count = folio_nr_pages(folio);
1257
1258          return folio;
1259 }
```

<!-- src: P0746-04 -->
清单 9-82：`include/linux/pagemap.h`：`__readahead_folio()`

<!-- src: P0746-05 -->
所有操作都以 `struct readahead_control->_batch_count` 字段决定的粒度执行；每次此字段由前一个页簇的大小设置。

<!-- src: P0746-06 -->
这是因为预读状态指向我们当前正在载入的页簇，因此下一轮必须知道前一个页簇的大小，才能越过它到下一个页簇。

<!-- src: P0746-07 -->
函数直接通过 `xa_load()` 从页缓存的当前预读索引取得页簇；若已超过预读范围大小，则返回 `NULL`。

<!-- src: P0746-08 -->
因此，这个函数可供前面所见的循环使用，逐个遍历预读范围内的页簇。

<!-- src: P0746-09 -->
## 9.8 缺页周边处理

<!-- src: P0746-10 -->
为了减少引入内存时处理缺页异常所花的时间，缺页处理机制会在 `do_read_fault()` 处理读取缺页时执行“缺页周边处理”（fault-around）。

<!-- src: P0746-11 -->
重要的是，它只处理次缺页异常：也就是批量引入已经存在于页缓存中的内存，跳过任何需要主缺页异常的条目。

<!-- page: 747 -->

<!-- src: P0747-01 -->
缺页异常一章的第 6.5 节讨论了这一机制；不过这里为了方便，再看一遍 `do_fault_around()`（此前见清单 6-28），重列于清单 9-83。

<!-- src: P0747-02; Listing 9-83 begins; exact source code -->
```text
4443 /*
4444   * do_fault_around() tries to map few pages around the fault address. The hope
4445   * is that the pages will be needed soon and this will lower the number of
4446   * faults to handle.
4447   *
4448   * It uses vm_ops->map_pages() to map the pages, which skips the page if it's
4449   * not ready to be mapped: not up-to-date, locked, etc.
4450   *
4451   * This function doesn't cross the VMA boundaries, in order to call map_pages
()
4452   * only once.
4453   *
4454   * fault_around_bytes defines how many bytes we'll try to map.
4455   * do_fault_around() expects it to be set to a power of two less than or equal
4456   * to PTRS_PER_PTE.
4457   *
4458   * The virtual address of the area that we map is naturally aligned to
4459   * fault_around_bytes rounded down to the machine page size
4460   * (and therefore to page order).  This way it's easier to guarantee
4461   * that we don't cross page table boundaries.
4462   */
4463 static vm_fault_t do_fault_around(struct vm_fault *vmf)
4464 {
4465          unsigned long address = vmf->address, nr_pages, mask;
4466          pgoff_t start_pgoff = vmf->pgoff;
4467          pgoff_t end_pgoff;
4468          int off;
4469
4470          nr_pages = READ_ONCE(fault_around_bytes) >> PAGE_SHIFT;
4471          mask = ~(nr_pages * PAGE_SIZE - 1) & PAGE_MASK;
4472
4473          address = max(address & mask, vmf->vma->vm_start);
4474          off = ((vmf->address - address) >> PAGE_SHIFT) & (PTRS_PER_PTE - 1);
4475          start_pgoff -= off;
4476
4477           /*
4478           *  end_pgoff is either the end of the page table, the end of
4479           *  the vma or nr_pages from start_pgoff, depending what is nearest.
4480            */
4481          end_pgoff = start_pgoff -
4482                  ((address >> PAGE_SHIFT) & (PTRS_PER_PTE - 1)) +
4483                  PTRS_PER_PTE - 1;
4484          end_pgoff = min3(end_pgoff, vma_pages(vmf->vma) + vmf->vma->vm_pgoff -
1,
```

<!-- page: 748 -->

<!-- src: P0748-01; Listing 9-83 continued; exact source code -->
```text
4485                          start_pgoff + nr_pages - 1);
4486
4487          if (pmd_none(*vmf->pmd)) {
4488                  vmf->prealloc_pte = pte_alloc_one(vmf->vma->vm_mm);
4489                  if (!vmf->prealloc_pte)
4490                          return VM_FAULT_OOM;
4491           }
4492
4493          return vmf->vma->vm_ops->map_pages(vmf, start_pgoff, end_pgoff);
4494 }
```

<!-- src: P0748-02 -->
清单 9-83：`mm/memory.c`：`do_fault_around()`

<!-- src: P0748-03 -->
概括地说，如果文件系统支持，此函数就围绕缺页地址，最多读取 `fault_around_bytes` 字节的数据来引入页；此值可通过 `/sys/kernel/debug/fault_around_bytes` sysfs 可调参数配置。

<!-- src: P0748-04 -->
默认值为 64 KiB；如果页大小为 4 KiB（如 x86-64），就是 16 页。我们将范围起点与缺页周边处理的大小对齐，再引入包含缺页地址的指定页数（例如地址 `0x1000` 会引入从 `0` 到 `0xf000`、包含两端的页）。然后按 VMA 和页表边界裁剪范围，避免取得锁时可能出现的问题，也因此避免额外复杂性。

<!-- src: P0748-05 -->
关于这部分代码，缺页异常一章的第 6.5 节有更详细的说明。

<!-- src: P0748-06 -->
这里我们转而关注 `struct vm_area_struct`（VMA）的 `vm_ops->map_pages()` 函数；它属于 `struct vm_operations_struct` 回调，承担这里的主要工作。

<!-- src: P0748-07 -->
与读取数据和处理文件映射缺页异常一样，文件系统可以自行选择实现方式，但通常会使用库函数，这里是 `filemap_map_pages()`。我们在清单 9-84 中考察它（省略超出本书范围的大页及硬件中毒处理）。

<!-- src: P0748-08; Listing 9-84 begins; exact source code -->
```text
3322 vm_fault_t filemap_map_pages(struct vm_fault *vmf,
3323                               pgoff_t start_pgoff, pgoff_t end_pgoff)
3324 {
3325          struct vm_area_struct *vma = vmf->vma;
3326          struct file *file = vma->vm_file;
3327          struct address_space *mapping = file->f_mapping;
3328          pgoff_t last_pgoff = start_pgoff;
3329          unsigned long addr;
3330          XA_STATE(xas, &mapping->i_pages, start_pgoff);
3331          struct folio *folio;
3332          struct page *page;
3333          unsigned int mmap_miss = READ_ONCE(file->f_ra.mmap_miss);
3334          vm_fault_t ret = 0;
3335
3336          rcu_read_lock();
3337          folio = first_map_page(mapping, &xas, end_pgoff);
```

<!-- page: 749 -->

<!-- src: P0749-01; Listing 9-84 continued; exact source code -->
```text
3338          if (!folio)
3339                  goto out;
...
3346          addr = vma->vm_start + ((start_pgoff - vma->vm_pgoff) << PAGE_SHIFT);
3347          vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd, addr, &vmf->ptl);
3348          do {
...
3350                  page = folio_file_page(folio, xas.xa_index);
...
3354                  if (mmap_miss > 0)
3355                            mmap_miss--;
3356
3357                  addr += (xas.xa_index - last_pgoff) << PAGE_SHIFT;
3358                  vmf->pte += xas.xa_index - last_pgoff;
3359                  last_pgoff = xas.xa_index;
3360
3361                    /*
3362                   * NOTE: If there're PTE markers, we'll leave them to be
3363                   * handled in the specific fault path, and it'll prohibit the
3364                   * fault-around logic.
3365                     */
3366                  if (!pte_none(*vmf->pte))
3367                          goto unlock;
3368
3369                  /* We're about to handle the fault */
3370                  if (vmf->address == addr)
3371                          ret = VM_FAULT_NOPAGE;
3372
3373                  do_set_pte(vmf, page, addr);
3374                  /* no need to invalidate: a not-present page won't be cached
*/
3375                  update_mmu_cache(vma, addr, vmf->pte);
...
3381                  folio_unlock(folio);
3382                  continue;
3383 unlock:
...
3388                  folio_unlock(folio);
3389                  folio_put(folio);
3390          } while ((folio = next_map_page(mapping, &xas, end_pgoff)) != NULL);
3391          pte_unmap_unlock(vmf->pte, vmf->ptl);
3392 out:
3393          rcu_read_unlock();
3394          WRITE_ONCE(file->f_ra.mmap_miss, mmap_miss);
3395          return ret;
3396 }
```

<!-- src: P0749-02 -->
清单 9-84：`mm/filemap.c`：`filemap_map_pages()`

<!-- page: 750 -->

<!-- src: P0750-01 -->
首先完成一些初始化，并通过 `XA_STATE()` 建立可扩展数组 `struct xa_state` 对象，使其指向所查找页簇的第一个页偏移。

<!-- src: P0750-02 -->
我们用 `first_map_page()` 取得范围中的第一个页簇；该函数见清单 ??。

<!-- src: P0750-03; Listing 9-85 exact source code -->
```text
3306 static inline struct folio *first_map_page(struct address_space *mapping,
3307                                            struct xa_state *xas,
3308                                            pgoff_t end_pgoff)
3309 {
3310          return next_uptodate_page(xas_find(xas, end_pgoff),
3311                                    mapping, xas, end_pgoff);
3312 }
```

<!-- src: P0750-04 -->
清单 9-85：`mm/filemap.c`：`first_map_page()`

<!-- src: P0750-05 -->
它调用 `next_uptodate_page()` 辅助函数；我们稍后在清单 9-87 中考察该函数。

<!-- src: P0750-06 -->
传给它的页簇通过 `xas_find()` 取得，并指定查找直到 `end_pgoff`（包括该位置）为止的下一个页簇。

<!-- src: P0750-07 -->
随后在循环中使用 `next_map_page()`；该函数见清单 ??。

<!-- src: P0750-08; Listing 9-86 exact source code -->
```text
3314 static inline struct folio *next_map_page(struct address_space *mapping,
3315                                           struct xa_state *xas,
3316                                           pgoff_t end_pgoff)
3317 {
3318          return next_uptodate_page(xas_next_entry(xas, end_pgoff),
3319                                    mapping, xas, end_pgoff);
3320 }
```

<!-- src: P0750-09 -->
清单 9-86：`mm/filemap.c`：`next_map_page()`

<!-- src: P0750-10 -->
它大致相当于 `first_map_page()`，只是使用 `xas_next_entry()`；后者是查找下一个条目的内联、更高效的 `xas_find()` 版本。

<!-- src: P0750-11 -->
这两个函数只是辅助函数，用于在指定范围的页缓存中查找下一个带有 `PG_uptodate` 的页簇，即下一个已经存在且有效的页簇。

<!-- src: P0750-12 -->
稍后再回到 `next_uptodate_page()`；现在先考察使用它的逻辑。

<!-- src: P0750-13 -->
如果 `first_map_page()` 找不到页簇，就意味着页缓存的指定范围内没有合适的页簇，直接中止。

<!-- src: P0750-14 -->
否则，将地址确定为 VMA 起点减去 `start_pgoff` 与 `struct vm_area_struct->vm_pgoff` 字段之差。乍看可能奇怪，但这样做考虑到 `mremap()` 可以移动 VMA，同时保留相同的 `struct vm_area_struct->vm_pgoff`，即使它已不再有效，以避免不必要地更新反向映射数据结构（更多细节见第 8.2.3 节）。

<!-- page: 751 -->

<!-- src: P0751-01 -->
这仿照了 `linear_page_index()` 中的逻辑；更多讨论见清单 7-23 附近。

<!-- src: P0751-02 -->
取得地址后，通过 `pte_offset_map_lock()` 对 PTE 页表加锁（页表及其加锁详情见虚拟内存一章）。

<!-- src: P0751-03 -->
持有此锁后，就能够操作 PTE 条目，因此可在这里很快直接完成一次次缺页处理。

<!-- src: P0751-04 -->
随后循环，每轮调用 `next_map_page()`（见清单 ??）取得下一个有效页。

<!-- src: P0751-05 -->
注意，此时无论是 `first_map_page()` 还是 `next_map_page()`（两者都调用 `next_uptodate_page()`），都已增加页簇的引用计数并将其锁定，还确保它稳定、未被截断、内容为最新。

<!-- src: P0751-06 -->
如果页簇的阶大于 0，我们实际上可能多次遇到同一个页簇，因为查找函数每次只是递增索引。因此，每轮循环开始时都通过 `folio_file_page()` 确定当前索引处的 `struct page` 子页。

<!-- src: P0751-07 -->
我们跟踪 `struct file->f_ra` 中 `struct file_ra_state->mmap_miss` 的预读计数器，并在操作完成后更新它。

<!-- src: P0751-08 -->
随后更新偏移，以计入当前页可能是较大页簇中的一个子页，再判断所涉 PTE 是否为空；只有为空才能继续，否则转到下一页。

<!-- src: P0751-09 -->
若缺页状态的 `struct vm_fault->address` 字段已设为目标地址，就暗示文件系统专用的缺页处理程序已经安装一个地址，因此把返回值设为 `VM_FAULT_NOPAGE` 以表示这一点。

<!-- src: P0751-10 -->
此时通过 `do_set_pte()` 实际设置 PTE，使它指向找到的页，即完成一次次缺页处理（该函数的详细讨论见第 6.8 节清单 6-35）。

<!-- src: P0751-11 -->
对于需要的体系结构（x86-64 不需要），通过 `update_mmu_cache()` 表明该页表已更新。无须执行 TLB 操作，因为只有在 PTE 条目此前为空时我们才会继续。

<!-- src: P0751-12 -->
完成后，解锁 `struct folio`，再循环检查下一页。

<!-- src: P0751-13 -->
请注意，PTE 直到循环结束才解锁：记住，我们已确保不会跨越页表边界，因此对于单个 PTE 只需取得这把锁一次。

<!-- src: P0751-14 -->
现在已经考察了此函数的核心逻辑，下面回到清单 9-87 中的 `next_uptodate_page()`。

<!-- src: P0751-15; Listing 9-87 begins; exact source code -->
```text
3265 static struct folio *next_uptodate_page(struct folio *folio,
3266                                         struct address_space *mapping,
3267                                         struct xa_state *xas, pgoff_t end_pgoff
)
3268 {
3269          unsigned long max_idx;
```

<!-- page: 752 -->

<!-- src: P0752-01; Listing 9-87 continued; exact source code -->
```text
3270
3271          do {
3272                  if (!folio)
3273                          return NULL;
3274                  if (xas_retry(xas, folio))
3275                          continue;
3276                  if (xa_is_value(folio))
3277                          continue;
3278                  if (folio_test_locked(folio))
3279                          continue;
3280                  if (!folio_try_get_rcu(folio))
3281                          continue;
3282                  /* Has the page moved or been split? */
3283                  if (unlikely(folio != xas_reload(xas)))
3284                          goto skip;
3285                  if (!folio_test_uptodate(folio) || folio_test_readahead(folio)
)
3286                          goto skip;
3287                  if (!folio_trylock(folio))
3288                          goto skip;
3289                  if (folio->mapping != mapping)
3290                          goto unlock;
3291                  if (!folio_test_uptodate(folio))
3292                          goto unlock;
3293                  max_idx = DIV_ROUND_UP(i_size_read(mapping->host), PAGE_SIZE);
3294                  if (xas->xa_index >= max_idx)
3295                          goto unlock;
3296                  return folio;
3297 unlock:
3298                  folio_unlock(folio);
3299 skip:
3300                  folio_put(folio);
3301          } while ((folio = xas_next_entry(xas, end_pgoff)) != NULL);
3302
3303          return NULL;
3304 }
```

<!-- src: P0752-02 -->
清单 9-87：`mm/filemap.c`：`next_uptodate_page()`

<!-- src: P0752-03 -->
这是一个有用的辅助函数：它完成所有必要的收尾检查，确认页簇内容为最新、状态稳定、适合引用；同时取得引用并加锁，处理所需步骤及可能出现的各类边界情况。

<!-- src: P0752-04 -->
请注意，该函数尝试取得页簇锁；若锁有竞争，就跳过这个页簇。缺页周边处理旨在成为尽力而为的优化，因此不会等待锁变为可用。

<!-- page: 753 -->

<!-- src: P0753-01 -->
该函数接收一个来自页缓存的已存在页簇，并执行 `do/while` 循环，以便发现此页簇不合适时检查下一个。

<!-- src: P0753-02 -->
如果可扩展数组条目通过 `xas_retry()` 表示查找需要重试，就按要求重试。随后用 `xa_is_value()` 判断条目是否包含值而非指针（这表示页簇已被逐出）；若是，同样继续检查下一个页簇。

<!-- src: P0753-03 -->
尝试取得引用之前，先快速检查页簇是否已经锁定；若未锁定，则通过 `folio_try_get_rcu()` 尝试取得页簇锁。如果任一检查失败，就检查下一个页簇。

<!-- src: P0753-04 -->
通过 `xas_reload()` 检查页簇是否已移动或拆分；若是，就递减引用计数，再检查范围内的下一个页簇。

<!-- src: P0753-05 -->
接下来执行关键检查：通过 `folio_test_uptodate()` 判断页簇内容是否为最新。若不是，说明尚未从磁盘读回，因此不能使用。为求速度，我们在取得锁之前执行此检查，取得锁后还会重新检查。

<!-- src: P0753-06 -->
然后仔细检查页簇是否设置了 `PG_readahead` 标志。若设置，表示读入该页簇时应继续预读。这里无法执行预读，所以递减引用计数，转而检查下一个页簇。

<!-- src: P0753-07 -->
随后通过 `folio_trylock()` 尝试取得页簇锁；若失败，说明存在锁竞争，于是递减引用计数，检查下一个页簇。

<!-- src: P0753-08 -->
取得锁后，检查 `struct folio->mapping` 字段是否与准备访问的 `struct address_space` 页缓存对象匹配。若不匹配，说明发生了截断，于是解锁页簇，检查下一个。

<!-- src: P0753-09 -->
同样，在持有锁的情况下重新检查 `PG_uptodate`，确保它在取得锁之前没有被改变。

<!-- src: P0753-10 -->
最后执行合理性检查，确保文件大小未改变到令页簇中的当前索引无效；若已如此，就中止。

<!-- src: P0753-11 -->
若所有检查均通过，就返回页簇。若循环遍历完整个范围仍未找到合适的页簇，则返回 `NULL`；最终 `filemap_map_pages()` 会通过退出自身循环来处理这种情况。

<!-- src: P0753-12 -->
## 9.9 移除页缓存条目与截断

<!-- src: P0753-13 -->
从页缓存移除页簇涉及许多相互配合的步骤，因为必须考虑这些页簇正被用作什么；关键的一项是利用反向映射解除页簇的映射，因为任意数量的用户可能正在映射这些页缓存页簇。我们将在第 9.9.3 节考察这一点。

<!-- src: P0753-14 -->
不过，我们先在第 9.9.1 节考察：把这些因素考虑妥当之后，如何从页缓存移除一个页簇。这种基本机制与上层处理相比相对直接。

<!-- page: 754 -->

<!-- src: P0754-01 -->
因此，我们将在第 9.9.2 节考察通过截断从页缓存移除页簇的现有机制；截断即调整文件大小或删除文件，导致页簇不再存在于页缓存的过程。

<!-- src: P0754-02 -->
接着，在第 9.9.4 节考察通过 `vm.drop_caches` 可调参数丢弃缓存的机制如何实现，然后在第 9.9.5 节讨论该机制如何把页簇从页缓存彻底逐出。

<!-- src: P0754-03 -->
### 9.9.1 从页缓存移除页簇

<!-- src: P0754-04 -->
一旦知道应移除某个页簇，最直接的方法就是调用 `filemap_remove_folio()`；我们在清单 ?? 中考察它（省略一些无关的 inode 回收逻辑）。

<!-- src: P0754-05; Listing 9-88 exact source code -->
```text
240  /**
241   * filemap_remove_folio - Remove folio from page cache.
242   * @folio: The folio.
243   *
244   * This must be called only on folios that are locked and have been
245   * verified to be in the page cache.  It will never put the folio into
246   * the free list because the caller has a reference on the page.
247   */
248  void filemap_remove_folio(struct folio *folio)
249  {
250          struct address_space *mapping = folio->mapping;
251
252          BUG_ON(!folio_test_locked(folio));
253          spin_lock(&mapping->host->i_lock);
254          xa_lock_irq(&mapping->i_pages);
255          __filemap_remove_folio(folio, NULL);
256          xa_unlock_irq(&mapping->i_pages);
...
259          spin_unlock(&mapping->host->i_lock);
260
261          filemap_free_folio(mapping, folio);
262  }
```

<!-- src: P0754-06 -->
清单 9-88：`mm/filemap.c`：`filemap_remove_folio()`

<!-- src: P0754-07 -->
注意，旧版函数 `delete_from_page_cache()` 也包装了此函数。

<!-- src: P0754-08 -->
此函数要求传入的页簇已锁定，所有截断及页簇移除函数也有此要求。先锁定宿主 inode，再锁定描述它的可扩展数组，然后通过 `__filemap_remove_folio()` 移除页簇。下文清单 9-89 将考察这个函数。

<!-- src: P0754-09; extractor misclassified as code -->
最后调用 `filemap_free_folio()`；它会调用 `struct address_space->a_ops` 中由 `struct address_space_operations` 的 `free_folio()` 处理程序指定的任何文件系统自定义页簇释放逻辑。

<!-- src: P0754-10 -->
我们在清单 9-89 中考察 `__filemap_remove_folio()`（省略跟踪钩子）。

<!-- page: 755 -->

<!-- src: P0755-01; Listing 9-89 exact source code -->
```text
212  /*
213   * Delete a page from the page cache and free it. Caller has to make
214   * sure the page is locked and that nobody else uses it - or that usage
215   * is safe.  The caller must hold the i_pages lock.
216   */
217  void __filemap_remove_folio(struct folio *folio, void *shadow)
218  {
219          struct address_space *mapping = folio->mapping;
...
222          filemap_unaccount_folio(mapping, folio);
223          page_cache_delete(mapping, folio, shadow);
224  }
```

<!-- src: P0755-02 -->
清单 9-89：`mm/filemap.c`：`__filemap_remove_folio()`

<!-- src: P0755-03 -->
函数先通过 `filemap_unaccount_folio()` 相应更新统计值，再通过 `page_cache_delete()` 从关联的可扩展数组移除页簇并更新页簇；我们在清单 9-90 中考察后者（省略超出本书范围的大页和 DAX 逻辑以及一项调试检查）。

<!-- src: P0755-04; Listing 9-90 exact source code -->
```text
124  static void page_cache_delete(struct address_space *mapping,
125                                     struct folio *folio, void *shadow)
126  {
127          XA_STATE(xas, &mapping->i_pages, folio->index);
128          long nr = 1;
...
140          xas_store(&xas, shadow);
141          xas_init_marks(&xas);
142
143          folio->mapping = NULL;
144          /* Leave page->index set: truncation lookup relies upon it */
145          mapping->nrpages -= nr;
146  }
```

<!-- src: P0755-05 -->
清单 9-90：`mm/filemap.c`：`page_cache_delete()`

<!-- src: P0755-06 -->
此函数以 `shadow` 替换页缓存条目；工作集逻辑可以用它跟踪逐出及重新缺页（本书不讨论），但这里传入的总是 `NULL`。该值通过 `xas_store()` 设置。

<!-- src: P0755-07; extractor misclassified as heading -->
页簇既已移除，还要通过 `xas_init_marks()` 清除任何标记（如回写、脏标记等）。

<!-- src: P0755-08 -->
最后，十分关键的是，把 `struct folio->mapping` 字段设为 `NULL`，以将页簇标记为已截断。内核其余部分高度依赖这一点来检测页簇何时被截断；同时也能避免从现已截断的页簇出发进行错误的反向映射遍历。

<!-- src: P0755-09 -->
还要更新 `struct address_space->nrpages` 计数，表明已从描述该页缓存条目的可扩展数组中移除这个页簇。

<!-- page: 756 -->

<!-- src: P0756-01 -->
除了移除单个页簇，还可以通过 `delete_from_page_cache_batch()` 批量移除页缓存中的页簇。我们在清单 9-91 中考察它（省略跟踪钩子及超出本书范围的 inode 回收逻辑）。

<!-- src: P0756-02; Listing 9-91 exact source code -->
```text
318  void delete_from_page_cache_batch(struct address_space *mapping,
319                                    struct folio_batch *fbatch)
320  {
321          int i;
322
323          if (!folio_batch_count(fbatch))
324                  return;
325
326          spin_lock(&mapping->host->i_lock);
327          xa_lock_irq(&mapping->i_pages);
328          for (i = 0; i < folio_batch_count(fbatch); i++) {
329                  struct folio *folio = fbatch->folios[i];
...
332                  filemap_unaccount_folio(mapping, folio);
333           }
334          page_cache_delete_batch(mapping, fbatch);
335          xa_unlock_irq(&mapping->i_pages);
...
338          spin_unlock(&mapping->host->i_lock);
339
340          for (i = 0; i < folio_batch_count(fbatch); i++)
341                  filemap_free_folio(mapping, fbatch->folios[i]);
342  }
```

<!-- src: P0756-03 -->
清单 9-91：`mm/filemap.c`：`delete_from_page_cache_batch()`

<!-- src: P0756-04 -->
其逻辑与 `__filemap_remove_folio()` 对应，只是改为使用 `struct folio_batch` 类型批量执行（关于该类型，详见第 11.7 节）。

<!-- src: P0756-05 -->
与前面一样，通过 `filemap_unaccount_folio()` 更新页簇的统计值，并通过 `filemap_free_folio()` 调用文件系统的任何自定义释放逻辑。单页簇情形中 `page_cache_delete()` 的职责，在这里由 `page_cache_delete_batch()` 承担；我们在清单 9-92 中考察它（省略超出本书范围的 DAX 处理和一项调试检查）。

<!-- src: P0756-06; Listing 9-92 begins; exact source code -->
```text
264  /*
265   * page_cache_delete_batch - delete several folios from page cache
266   * @mapping: the mapping to which folios belong
267   * @fbatch: batch of folios to delete
268   *
269   * The function walks over mapping->i_pages and removes folios passed in
270   * @fbatch from the mapping. The function expects @fbatch to be sorted
271   * by page index and is optimised for it to be dense.
272   * It tolerates holes in @fbatch (mapping entries at those indices are not
273   * modified).
274   *
```

<!-- page: 757 -->

<!-- src: P0757-01; Listing 9-92 continued; exact source code -->
```text
275   * The function expects the i_pages lock to be held.
276   */
277  static void page_cache_delete_batch(struct address_space *mapping,
278                               struct folio_batch *fbatch)
279  {
280          XA_STATE(xas, &mapping->i_pages, fbatch->folios[0]->index);
281          long total_pages = 0;
282          int i = 0;
283          struct folio *folio;
...
286          xas_for_each(&xas, folio, ULONG_MAX) {
287                  if (i >= folio_batch_count(fbatch))
288                          break;
289
290                  /* A swap/dax/shadow entry got inserted? Skip it. */
291                  if (xa_is_value(folio))
292                          continue;
293                    /*
294                   * A page got inserted in our range? Skip it. We have our
295                   * pages locked so they are protected from being removed.
296                   * If we see a page whose index is higher than ours, it
297                   * means our page has been removed, which shouldn't be
298                   * possible because we're holding the PageLock.
299                     */
300                  if (folio != fbatch->folios[i]) {
...
292                          continue;
293                    }
294
295                  WARN_ON_ONCE(!folio_test_locked(folio));
296
297                  folio->mapping = NULL;
298                  /* Leave folio->index set: truncation lookup relies on it */
299
300                    i++;
301                  xas_store(&xas, NULL);
302                  total_pages += folio_nr_pages(folio);
303           }
304          mapping->nrpages -= total_pages;
305  }
```

<!-- src: P0757-02 -->
清单 9-92：`mm/filemap.c`：`page_cache_delete_batch()`

<!-- src: P0757-03a; paragraph continues on next physical page -->
此函数从批次第一个页簇开始遍历范围内的所有页簇，直到检查的页簇数等于批次大小。由于页簇已经加锁，我们不会与截断发生竞争；但范围内可能插入新页簇，

<!-- page: 758 -->

<!-- src: P0757-03b; continuation of previous paragraph; extractor misclassified as heading -->
这些新页簇会被跳过；每次都断言当前检查的页簇等于批次中预期的页簇。

<!-- src: P0758-01 -->
随后将 `struct folio->mapping` 字段设为 `NULL`，并累计页簇包含的页数，最后从 `struct address_space->nrpages` 中减去该总数。

<!-- src: P0758-02 -->
### 9.9.2 页簇截断

<!-- src: P0758-03 -->
文件系统与内核可以通过多种方式触发页缓存中的页簇截断。图 9-13 展示了不同路径。

<!-- src: P0758-04; Figure 9-13 verified against PDF image -->
图中，文件系统可经 `truncate_setsize()` 调用 `truncate_pagecache()`，或经 `truncate_inode_pages_final()` 进入 `truncate_inode_pages()`；文件系统或块设备也可直接调用 `truncate_pagecache_range()` 或 `truncate_inode_pages_range()`。这些路径汇入 `truncate_inode_pages_range()`，随后依据处理情形调用 `truncate_inode_folio()`、`truncate_inode_partial_folio()` 和 `truncate_cleanup_folio()`；图中另标出了 `shmem` 的调用来源。

![图 9-13 原书页图：页簇截断代码路径](../images/page-0758-vector-snapshot.png)

<!-- src: P0758-05 -->
图 9-13：页簇截断代码路径

<!-- src: P0758-06; extractor misclassified as heading -->
首先在清单 9-93 中考察 `truncate_setsize()`。

<!-- src: P0758-07; Listing 9-93 begins; exact source code -->
```text
758  /**
759   * truncate_setsize - update inode and pagecache for a new file size
760   * @inode: inode
761   * @newsize: new file size
762   *
763   * truncate_setsize updates i_size and performs pagecache truncation (if
764   * necessary) to @newsize. It will be typically be called from the filesystem'
s
765   * setattr function when ATTR_SIZE is passed in.
766   *
767   * Must be called with a lock serializing truncates and writes (generally
768   * i_rwsem but e.g. xfs uses a different lock) and before all filesystem
769   * specific block truncation has been performed.
770   */
```

<!-- page: 759 -->

<!-- src: P0759-01; Listing 9-93 continued; exact source code -->
```text
771  void truncate_setsize(struct inode *inode, loff_t newsize)
772  {
773          loff_t oldsize = inode->i_size;
774
775          i_size_write(inode, newsize);
776          if (newsize > oldsize)
777                  pagecache_isize_extended(inode, oldsize, newsize);
778          truncate_pagecache(inode, newsize);
779  }
```

<!-- src: P0759-02 -->
清单 9-93：`mm/truncate.c`：`truncate_setsize()`

<!-- src: P0759-03 -->
此函数通过 `i_size_write()` 更新文件大小；若文件变长，则通过 `pagecache_isize_extended()` 处理。这里关注的是文件缩小，因此不考察这些处理。

<!-- src: P0759-04; extractor misclassified as heading -->
随后把截断操作交给 `truncate_pagecache()`，见清单 9-94。

<!-- src: P0759-05; Listing 9-94 begins; exact source code -->
```text
723  /**
724   * truncate_pagecache - unmap and remove pagecache that has been truncated
725   * @inode: inode
726   * @newsize: new file size
727   *
728   * inode's new i_size must already be written before truncate_pagecache
729   * is called.
730   *
731   * This function should typically be called before the filesystem
732   * releases resources associated with the freed range (eg. deallocates
733   * blocks). This way, pagecache will always stay logically coherent
734   * with on-disk format, and the filesystem would not have to deal with
735   * situations such as writepage being called for a page that has already
736   * had its underlying blocks deallocated.
737   */
738  void truncate_pagecache(struct inode *inode, loff_t newsize)
739  {
740          struct address_space *mapping = inode->i_mapping;
741          loff_t holebegin = round_up(newsize, PAGE_SIZE);
742
743           /*
744           * unmap_mapping_range is called twice, first simply for
745           * efficiency so that truncate_inode_pages does fewer
746           * single-page unmaps.  However after this first call, and
747           * before truncate_inode_pages finishes, it is possible for
748           * private pages to be COWed, which remain after
749           * truncate_inode_pages finishes, hence the second
750           * unmap_mapping_range call must be made for correctness.
751            */
752          unmap_mapping_range(mapping, holebegin, 0, 1);
753          truncate_inode_pages(mapping, newsize);
```

<!-- page: 760 -->

<!-- src: P0760-01; Listing 9-94 continued; exact source code -->
```text
754          unmap_mapping_range(mapping, holebegin, 0, 1);
755  }
```

<!-- src: P0760-02 -->
清单 9-94：`mm/truncate.c`：`truncate_pagecache()`

<!-- src: P0760-03 -->
该函数利用 `unmap_mapping_range()` 解除已缩小的页簇部分的映射（如果确实缩小了）；我们将在第 9.9.3 节考察这个解除映射函数。

<!-- src: P0760-04 -->
如注释所指出，截断前、后各解除一次映射，既为减少截断操作需要执行的操作数，也为处理任何较晚发生的写时复制缺页异常。

<!-- src: P0760-05; extractor misclassified as heading -->
实际截断交由 `truncate_inode_pages()` 完成；见清单 9-96。

<!-- src: P0760-06; extractor misclassified as heading -->
在考察它之前，先看清单 9-95 中的 `truncate_inode_pages_final()`。

<!-- src: P0760-07; Listing 9-95 begins; exact source code -->
```text
456  /**
457   * truncate_inode_pages_final - truncate *all* pages before inode dies
458   * @mapping: mapping to truncate
459   *
460   * Called under (and serialized by) inode->i_rwsem.
461   *
462   * Filesystems have to use this in the .evict_inode path to inform the
463   * VM that this is the final truncate and the inode is going away.
464   */
465  void truncate_inode_pages_final(struct address_space *mapping)
466  {
467           /*
468           * Page reclaim can not participate in regular inode lifetime
469           * management (can't call iput()) and thus can race with the
470           * inode teardown.  Tell it when the address space is exiting,
471           * so that it does not install eviction information after the
472           * final truncate has begun.
473            */
474          mapping_set_exiting(mapping);
475
476          if (!mapping_empty(mapping)) {
477                    /*
478                   * As truncation uses a lockless tree lookup, cycle
479                   * the tree lock to make sure any ongoing tree
480                   * modification that does not see AS_EXITING is
481                   * completed before starting the final truncate.
482                     */
483                  xa_lock_irq(&mapping->i_pages);
484                  xa_unlock_irq(&mapping->i_pages);
485           }
486
487          truncate_inode_pages(mapping, 0);
```

<!-- page: 761 -->

<!-- src: P0761-01; Listing 9-95 continued; exact source code -->
```text
488  }
```

<!-- src: P0761-02 -->
清单 9-95：`mm/truncate.c`：`truncate_inode_pages_final()`

<!-- src: P0761-03 -->
该函数在 inode 被彻底销毁之前调用，最终把截断操作交给 `truncate_inode_pages()`，并把大小设为零，因为文件正被移除。清单 9-96 将考察它。

<!-- src: P0761-04; Listing 9-96 exact source code -->
```text
437  /**
438   * truncate_inode_pages - truncate *all* the pages from an offset
439   * @mapping: mapping to truncate
440   * @lstart: offset from which to truncate
441   *
442   * Called under (and serialised by) inode->i_rwsem and
443   * mapping->invalidate_lock.
444   *
445   * Note: When this function returns, there can be a page in the process of
446   * deletion (inside __filemap_remove_folio()) in the specified range.  Thus
447   * mapping->nrpages can be non-zero when this function returns even after
448   * truncation of the whole mapping.
449   */
450  void truncate_inode_pages(struct address_space *mapping, loff_t lstart)
451  {
452          truncate_inode_pages_range(mapping, lstart, (loff_t)-1);
453  }
454  EXPORT_SYMBOL(truncate_inode_pages);
```

<!-- src: P0761-05 -->
清单 9-96：`mm/truncate.c`：`truncate_inode_pages()`

<!-- src: P0761-06 -->
它调用 `truncate_inode_pages_range()`，并指定无界的结束偏移；我们在清单 9-98 中考察此函数。

<!-- src: P0761-07; extractor misclassified as heading -->
内核还提供 `truncate_pagecache_range()`，见清单 9-97。

<!-- src: P0761-08; Listing 9-97 begins; exact source code -->
```text
833  /**
834   * truncate_pagecache_range - unmap and remove pagecache that is hole-punched
835   * @inode: inode
836   * @lstart: offset of beginning of hole
837   * @lend: offset of last byte of hole
838   *
839   * This function should typically be called before the filesystem
840   * releases resources associated with the freed range (eg. deallocates
841   * blocks). This way, pagecache will always stay logically coherent
842   * with on-disk format, and the filesystem would not have to deal with
843   * situations such as writepage being called for a page that has already
844   * had its underlying blocks deallocated.
845   */
846  void truncate_pagecache_range(struct inode *inode, loff_t lstart, loff_t lend)
847  {
```

<!-- page: 762 -->

<!-- src: P0762-01; Listing 9-97 continued; exact source code -->
```text
848          struct address_space *mapping = inode->i_mapping;
849          loff_t unmap_start = round_up(lstart, PAGE_SIZE);
850          loff_t unmap_end = round_down(1 + lend, PAGE_SIZE) - 1;
851           /*
852           * This rounding is currently just for example: unmap_mapping_range
853           * expands its hole outwards, whereas we want it to contract the hole
854           * inwards.  However, existing callers of truncate_pagecache_range are
855           * doing their own page rounding first.  Note that unmap_mapping_range
856           * allows holelen 0 for all, and we allow lend -1 for end of file.
857            */
858
859           /*
860           * Unlike in truncate_pagecache, unmap_mapping_range is called only
861           * once (before truncating pagecache), and without "even_cows" flag:
862           * hole-punching should not remove private COWed pages from the hole.
863            */
864          if ((u64)unmap_end > (u64)unmap_start)
865                  unmap_mapping_range(mapping, unmap_start,
866                                      1 + unmap_end - unmap_start, 0);
867          truncate_inode_pages_range(mapping, lstart, lend);
868  }
```

<!-- src: P0762-02 -->
清单 9-97：`mm/truncate.c`：`truncate_pagecache_range()`

<!-- src: P0762-03 -->
它为文件系统提供对文件“打洞”的手段，即删除文件的一部分，使这部分可以当作稀疏区域处理。执行时，必须解除打洞区域的映射，并截断该范围。

<!-- src: P0762-04 -->
该函数通过 `unmap_mapping_range()` 解除打洞范围的映射（见清单 ??），再由 `truncate_inode_pages_range()` 截断打洞范围；我们从清单 9-98 开始考察后者（省略超出本书范围的实时调度器提示及调试检查）。

<!-- src: P0762-05; Listing 9-98 begins; exact source code -->
```text
306  /**
307   * truncate_inode_pages_range - truncate range of pages specified by start &
end byte offsets
308   * @mapping: mapping to truncate
309   * @lstart: offset from which to truncate
310   * @lend: offset to which to truncate (inclusive)
311   *
312   * Truncate the page cache, removing the pages that are between
313   * specified offsets (and zeroing out partial pages
314   * if lstart or lend + 1 is not page aligned).
315   *
316   * Truncate takes two passes - the first pass is nonblocking.  It will not
317   * block on page locks and it will not block on writeback.  The second pass
318   * will wait.  This is to prevent as much IO as possible in the affected
region.
```

<!-- page: 763 -->

<!-- src: P0763-01; Listing 9-98 continued; exact source code -->
```text
319   * The first pass will remove most pages, so the search cost of the second
pass
320   * is low.
321   *
322   * We pass down the cache-hot hint to the page freeing code.  Even if the
323   * mapping is large, it is probably the case that the final pages are the most
324   * recently touched, and freeing happens in ascending file offset order.
325   *
326   * Note that since ->invalidate_folio() accepts range to invalidate
327   * truncate_inode_pages_range is able to handle cases where lend + 1 is not
328   * page aligned properly.
329   */
330  void truncate_inode_pages_range(struct address_space *mapping,
331                                  loff_t lstart, loff_t lend)
332  {
333          pgoff_t         start;          /* inclusive */
334          pgoff_t         end;            /* exclusive */
335          struct folio_batch fbatch;
336          pgoff_t         indices[PAGEVEC_SIZE];
337          pgoff_t         index;
338          int             i;
339          struct folio    *folio;
340          bool            same_folio;
341
342          if (mapping_empty(mapping))
343                  return;
344
345           /*
346           * 'start' and 'end' always covers the range of pages to be fully
347           * truncated. Partial pages are covered with 'partial_start' at the
348           * start of the range and 'partial_end' at the end of the range.
349           * Note that 'end' is exclusive while 'lend' is inclusive.
350            */
351          start = (lstart + PAGE_SIZE - 1) >> PAGE_SHIFT;
352          if (lend == -1)
353                    /*
354                   * lend == -1 indicates end-of-file so we have to set 'end'
355                   * to the highest possible pgoff_t and since the type is
356                   * unsigned we're using -1.
357                     */
358                  end = -1;
359           else
360                  end = (lend + 1) >> PAGE_SHIFT;
361
362          folio_batch_init(&fbatch);
```

<!-- src: P0763-02 -->
清单 9-98：`mm/truncate.c`：`truncate_inode_pages_range()` 的开头部分

<!-- page: 764 -->

<!-- src: P0764-01 -->
如注释所述，该函数执行两轮遍历，我们将分别考察。它使用 `struct folio_batch` 类型批量执行操作（有关这种数据类型，详见第 11.7 节）。

<!-- src: P0764-02 -->
若映射为空，就无事可做，直接中止。否则，设置 `start` 和 `end` 为所检查范围按页对齐的包含性下界与排他性上界。

<!-- src: P0764-03 -->
开始第一轮遍历前，通过 `folio_batch_init()` 初始化页簇批次，以启动批量操作；第一轮见清单 ??。

<!-- src: P0764-04; Listing 9-99 exact source code -->
```text
363          index = start;
364          while (index < end && find_lock_entries(mapping, index, end - 1,
365                          &fbatch, indices)) {
366                  index = indices[folio_batch_count(&fbatch) - 1] + 1;
367                  truncate_folio_batch_exceptionals(mapping, &fbatch, indices);
368                  for (i = 0; i < folio_batch_count(&fbatch); i++)
369                          truncate_cleanup_folio(fbatch.folios[i]);
370                  delete_from_page_cache_batch(mapping, &fbatch);
371                  for (i = 0; i < folio_batch_count(&fbatch); i++)
372                          folio_unlock(fbatch.folios[i]);
373                  folio_batch_release(&fbatch);
...
375           }
```

<!-- src: P0764-05 -->
清单 9-99：`mm/truncate.c`：`truncate_inode_pages_range()` 的第一轮遍历

<!-- src: P0764-06 -->
我们使用 `find_lock_entries()`（见第 9.5.1 节清单 9-40）查找范围内的页缓存条目，乐观地尝试锁住每个条目，并跳过无法锁定或期间已被截断的条目。因此，此轮不会阻塞。

<!-- src: P0764-07 -->
调用 `truncate_folio_batch_exceptionals()` 移除批次中的“特殊”条目。这些页缓存条目已经被逐出，却留下供内核工作集逻辑使用的数据。该逻辑超出了本书范围；这里要点是这些条目并非有效页簇，应过滤掉。

<!-- src: P0764-08 -->
对于每个有效页簇，调用 `truncate_cleanup_folio()` 执行实际截断；我们将在清单 9-103 中再讨论此函数。

<!-- src: P0764-09 -->
完成截断后，通过 `delete_from_page_cache_batch()` 从页缓存移除这些页簇（注意此时它们均已加锁；见清单 9-91）。

<!-- src: P0764-10 -->
随后解锁每个页簇，并通过 `folio_batch_release()` 释放页簇批次对象。

<!-- src: P0764-11 -->
第一轮完成后，处理指定范围两端未按页对齐的部分，即部分截断。在这部分范围内，我们只将数据清零；见清单 9-100。

<!-- src: P0764-12; Listing 9-100 begins; exact source code -->
```text
363          same_folio = (lstart >> PAGE_SHIFT) == (lend >> PAGE_SHIFT);
```

<!-- page: 765 -->

<!-- src: P0765-01; Listing 9-100 continued; exact source code -->
```text
364          folio = __filemap_get_folio(mapping, lstart >> PAGE_SHIFT, FGP_LOCK,
0);
365          if (folio) {
366                  same_folio = lend < folio_pos(folio) + folio_size(folio);
367                  if (!truncate_inode_partial_folio(folio, lstart, lend)) {
368                          start = folio->index + folio_nr_pages(folio);
369                          if (same_folio)
370                                  end = folio->index;
371                    }
372                  folio_unlock(folio);
373                  folio_put(folio);
374                  folio = NULL;
375           }
376
377          if (!same_folio)
378                  folio = __filemap_get_folio(mapping, lend >> PAGE_SHIFT,
379                                                  FGP_LOCK, 0);
380          if (folio) {
381                  if (!truncate_inode_partial_folio(folio, lstart, lend))
382                          end = folio->index;
383                  folio_unlock(folio);
384                  folio_put(folio);
385           }
```

<!-- src: P0765-02 -->
清单 9-100：`mm/truncate.c`：`truncate_inode_pages_range()` 的部分截断

<!-- src: P0765-03 -->
先设置 `same_folio`，表示范围的起点和终点是否落在同一页内。稍后会修正此值，以计入高阶页簇。

<!-- src: P0765-04 -->
把 `FGP_LOCK` 传给 `__filemap_get_folio()`，表示取回页簇时应锁住它。如果当前锁有竞争，就会等待其变为可用。

<!-- src: P0765-05 -->
取得页簇后，更新 `same_folio` 以计入页簇可能为高阶的情况，然后调用 `truncate_inode_partial_folio()` 执行主要工作。

<!-- src: P0765-06 -->
如果这是一个较高阶的页簇，且无法拆分，我们就更新整体截断范围的起点（以及可能的终点）以跳过它；不过，这一行为超出了本书范围。

<!-- src: P0765-07 -->
操作完成后，解锁页簇并放弃引用，再对范围末端执行同样的操作。

<!-- src: P0765-08; extractor misclassified as heading -->
完成后，进入第二轮遍历，见清单 9-101。

<!-- src: P0765-09; Listing 9-101 begins; exact source code -->
```text
401          index = start;
402          while (index < end) {
...
404                  if (!find_get_entries(mapping, index, end - 1, &fbatch,
405                                  indices)) {
406                          /* If all gone from start onwards, we're done */
```

<!-- page: 766 -->

<!-- src: P0766-01; Listing 9-101 continued; exact source code -->
```text
407                          if (index == start)
408                                  break;
409                          /* Otherwise restart to make sure all gone */
410                          index = start;
411                          continue;
412                    }
413
414                  for (i = 0; i < folio_batch_count(&fbatch); i++) {
415                          struct folio *folio = fbatch.folios[i];
416
417                          /* We rely upon deletion not changing page->index */
418                          index = indices[i];
419
420                          if (xa_is_value(folio))
421                                  continue;
422
423                          folio_lock(folio);
...
425                          folio_wait_writeback(folio);
426                          truncate_inode_folio(mapping, folio);
427                          folio_unlock(folio);
428                          index = folio_index(folio) + folio_nr_pages(folio) -
1;
429                    }
430                  truncate_folio_batch_exceptionals(mapping, &fbatch, indices);
431                  folio_batch_release(&fbatch);
432                    index++;
433           }
434  }
```

<!-- src: P0766-02 -->
清单 9-101：`mm/truncate.c`：`truncate_inode_pages_range()` 的第二轮遍历

<!-- src: P0766-03 -->
这一轮通过 `find_get_entries()` 取得原始条目（见第 9.5.1 节清单 9-40），然后像之前一样继续处理。如果 `find_get_entries()` 未找到条目（也许因为所有条目都已移除），若操作只完成了一部分，就从头开始，以确保全部清除；否则直接退出。

<!-- src: P0766-04 -->
请注意，可能遇到上一轮已删除的条目。即使删除了页簇，我们仍有意保留 `struct folio->index` 字段；我们依靠这一点，正确跟踪范围内的索引（`find_get_entries()` 已将它们放入 `indices` 数组）。

<!-- src: P0766-05 -->
跳过非页簇指针条目后，这次有意通过 `folio_lock()` 等待页簇锁变为可用（见清单 9-137），随后还通过 `folio_wait_writeback()` 等待任何回写完成（见清单 9-146；页簇加锁的一般细节见第 9.11 节）。这确保页簇稳定，只要它尚未被并发截断；然后依靠 `truncate_inode_folio()` 实际截断并删除页簇。

<!-- page: 767 -->

<!-- src: P0767-01; extractor misclassified as heading -->
接下来在清单 9-102 中考察 `truncate_inode_folio()`。

<!-- src: P0767-02; Listing 9-102 exact source code -->
```text
190  int truncate_inode_folio(struct address_space *mapping, struct folio *folio)
191  {
192          if (folio->mapping != mapping)
193                  return -EIO;
194
195          truncate_cleanup_folio(folio);
196          filemap_remove_folio(folio);
197          return 0;
198  }
```

<!-- src: P0767-03 -->
清单 9-102：`mm/truncate.c`：`truncate_inode_folio()`

<!-- src: P0767-04 -->
此函数假定传入的页簇已锁定，然后执行通常的截断步骤（我们本来就要截断；如果其他执行者抢先完成，此处便无事可做，并返回错误，表示这是意外情况）。

<!-- src: P0767-05 -->
随后通过 `truncate_cleanup_folio()` 执行截断；我们在清单 9-103 中考察它。接着通过 `filemap_remove_folio()`（见清单 ??）彻底移除页簇。

<!-- src: P0767-06; Listing 9-103 exact source code -->
```text
163  /*
164   * If truncate cannot remove the fs-private metadata from the page, the page
165   * becomes orphaned.  It will be left on the LRU and may even be mapped into
166   * user pagetables if we're racing with filemap_fault().
167   *
168   * We need to bail out if page->mapping is no longer equal to the original
169   * mapping.  This happens a) when the VM reclaimed the page while we waited on
170   * its lock, b) when a concurrent invalidate_mapping_pages got there first and
171   * c) when tmpfs swizzles a page between a tmpfs inode and swapper_space.
172   */
173  static void truncate_cleanup_folio(struct folio *folio)
174  {
175          if (folio_mapped(folio))
176                    unmap_mapping_folio(folio);
177
178          if (folio_has_private(folio))
179                  folio_invalidate(folio, 0, folio_size(folio));
180
181           /*
182           * Some filesystems seem to re-dirty the page even after
183           * the VM has canceled the dirty bit (eg ext3 journaling).
184           * Hence dirty accounting check is placed after invalidation.
185            */
186          folio_cancel_dirty(folio);
187          folio_clear_mappedtodisk(folio);
188  }
```

<!-- page: 768 -->

<!-- src: P0768-01 -->
清单 9-103：`mm/truncate.c`：`truncate_cleanup_folio()`

<!-- src: P0768-02 -->
若页簇当前已被映射（由 `folio_mapped()` 根据映射计数推断），就通过 `unmap_mapping_folio()` 解除映射（见清单 9-106）。

<!-- src: P0768-03 -->
如果页簇含有私有状态，就表示可能存在文件系统需要使之失效的状态；这时调用 `folio_invalidate()`。如果页缓存条目的 `struct address_space->a_ops` 中，由 `struct address_space_operations` 类型指定的地址空间操作提供了 `invalidate_folio()` 处理程序，该函数便会调用它。

<!-- src: P0768-04 -->
最后还要处理一些边界情况：通过 `folio_cancel_dirty()` 撤销任何错误的 `PG_dirty` 标志，然后移除该标志。

<!-- src: P0768-05; extractor misclassified as heading -->
最后在清单 9-104 中考察 `truncate_inode_partial_folio()`（省略超出本书范围的大页处理）。

<!-- src: P0768-06; Listing 9-104 begins; exact source code -->
```text
200  /*
201   * Handle partial folios.  The folio may be entirely within the
202   * range if a split has raced with us.  If not, we zero the part of the
203   * folio that's within the [start, end] range, and then split the folio if
204   * it's large.  split_page_range() will discard pages which now lie beyond
205   * i_size, and we rely on the caller to discard pages which lie within a
206   * newly created hole.
207   *
208   * Returns false if splitting failed so the caller can avoid
209   * discarding the entire folio which is stubbornly unsplit.
210   */
211  bool truncate_inode_partial_folio(struct folio *folio, loff_t start, loff_t
end)
212  {
213          loff_t pos = folio_pos(folio);
214          unsigned int offset, length;
215
216          if (pos < start)
217                  offset = start - pos;
218           else
219                  offset = 0;
220          length = folio_size(folio);
221          if (pos + length <= (u64)end)
222                  length = length - offset;
223           else
224                  length = end + 1 - pos - offset;
225
226          folio_wait_writeback(folio);
227          if (length == folio_size(folio)) {
228                  truncate_inode_folio(folio->mapping, folio);
229                  return true;
230           }
231
```

<!-- page: 769 -->

<!-- src: P0769-01; Listing 9-104 continued; exact source code -->
```text
232           /*
233           * We may be zeroing pages we're about to discard, but it avoids
234           * doing a complex calculation here, and then doing the zeroing
235           * anyway if the page split fails.
236            */
237          folio_zero_range(folio, offset, length);
238
239          if (folio_has_private(folio))
240                  folio_invalidate(folio, offset, length);
241          if (!folio_test_large(folio))
242                  return true;
...
249  }
```

<!-- src: P0769-02 -->
清单 9-104：`mm/truncate.c`：`truncate_inode_partial_folio()`

<!-- src: P0769-03 -->
该函数处理未按页对齐的页簇截断部分。显然，此时不能实际从页缓存移除条目，因此改为将范围内的数据清零。

<!-- src: P0769-04 -->
首先确定文件中起点的偏移，并把操作长度限制在页簇内部；在通过 `folio_wait_writeback()` 等待任何进行中的回写完成后（见清单 9-146；更多细节见第 9.11 节），检查一个边界情况：该范围是否实际上覆盖整个页簇。若是，就通过 `truncate_inode_folio()` 截断页簇（见清单 9-102），然后退出。否则，通过 `folio_zero_range()` 将所需范围清零，再执行与 `truncate_cleanup_folio()` 相同的失效检查（见上文对清单 9-103 的讨论）。

<!-- src: P0769-05 -->
最后还有关于大页处理的逻辑，但它超出了本书范围，因此不考察此函数的这一部分。

<!-- src: P0769-06 -->
### 9.9.3 解除页簇映射

<!-- src: P0769-07 -->
截断中的一个重要环节，是处理当前正在映射这些页缓存条目的进程。

<!-- src: P0769-08 -->
我们通过解除所有已映射的被截断页簇的映射来处理。

<!-- src: P0769-09 -->
若要在一个字节范围内解除页簇的映射，就使用 `unmap_mapping_range()`；该函数见清单 ??。

<!-- src: P0769-10; Listing 9-105 begins; exact source code -->
```text
3575 /**
3576   * unmap_mapping_range - unmap the portion of all mmaps in the specified
3577   * address_space corresponding to the specified byte range in the underlying
3578   * file.
3579   *
3580   * @mapping: the address space containing mmaps to be unmapped.
3581   * @holebegin: byte in first page to unmap, relative to the start of
3582   * the underlying file.  This will be rounded down to a PAGE_SIZE
3583   * boundary.  Note that this is different from truncate_pagecache(), which
```

<!-- page: 770 -->

<!-- src: P0770-01; Listing 9-105 continued; exact source code -->
```text
3584   * must keep the partial page.  In contrast, we must get rid of
3585   * partial pages.
3586   * @holelen: size of prospective hole in bytes.  This will be rounded
3587   * up to a PAGE_SIZE boundary.  A holelen of zero truncates to the
3588   * end of the file.
3589   * @even_cows: 1 when truncating a file, unmap even private COWed pages;
3590   * but 0 when invalidating pagecache, don't throw away private data.
3591   */
3592 void unmap_mapping_range(struct address_space *mapping,
3593                  loff_t const holebegin, loff_t const holelen, int even_cows)
3594 {
3595          pgoff_t hba = holebegin >> PAGE_SHIFT;
3596          pgoff_t hlen = (holelen + PAGE_SIZE - 1) >> PAGE_SHIFT;
3597
3598          /* Check for overflow. */
3599          if (sizeof(holelen) > sizeof(hlen)) {
3600                  long long holeend =
3601                          (holebegin + holelen + PAGE_SIZE - 1) >> PAGE_SHIFT;
3602                  if (holeend & ~(long long)ULONG_MAX)
3603                          hlen = ULONG_MAX - hba + 1;
3604           }
3605
3606          unmap_mapping_pages(mapping, hba, hlen, even_cows);
3607 }
```

<!-- src: P0770-02 -->
清单 9-105：`mm/memory.c`：`unmap_mapping_range()`

<!-- src: P0770-03 -->
完成一些防止溢出的收尾处理后，操作最终交给 `unmap_mapping_pages()`；我们将在下文清单 9-107 中考察它。

<!-- src: P0770-04; extractor misclassified as heading -->
参数 `even_cow` 用于表明是否也要解除此范围内的写时复制页簇的映射。

<!-- src: P0770-05 -->
若要解除单个页簇的映射，可以使用 `unmap_mapping_folio()`；我们在清单 9-106 中考察它（省略一项调试检查）。

<!-- src: P0770-06; Listing 9-106 begins; exact source code -->
```text
3510 /**
3511   * unmap_mapping_folio() - Unmap single folio from processes.
3512   * @folio: The locked folio to be unmapped.
3513   *
3514   * Unmap this folio from any userspace process which still has it mmaped.
3515   * Typically, for efficiency, the range of nearby pages has already been
3516   * unmapped by unmap_mapping_pages() or unmap_mapping_range().  But once
3517   * truncation or invalidation holds the lock on a folio, it may find that
3518   * the page has been remapped again: and then uses unmap_mapping_folio()
3519   * to unmap it finally.
3520   */
3521 void unmap_mapping_folio(struct folio *folio)
3522 {
3523          struct address_space *mapping = folio->mapping;
```

<!-- page: 771 -->

<!-- src: P0771-01; Listing 9-106 continued; exact source code -->
```text
3524          struct zap_details details = { };
3525          pgoff_t first_index;
3526          pgoff_t last_index;
...
3530          first_index = folio->index;
3531          last_index = folio->index + folio_nr_pages(folio) - 1;
3532
3533          details.even_cows = false;
3534          details.single_folio = folio;
3535          details.zap_flags = ZAP_FLAG_DROP_MARKER;
3536
3537          i_mmap_lock_read(mapping);
3538          if (unlikely(!RB_EMPTY_ROOT(&mapping->i_mmap.rb_root)))
3539                  unmap_mapping_range_tree(&mapping->i_mmap, first_index,
3540                                           last_index, &details);
3541          i_mmap_unlock_read(mapping);
3542 }
```

<!-- src: P0771-02 -->
清单 9-106：`mm/memory.c`：`unmap_mapping_folio()`

<!-- src: P0771-03 -->
我们为移除映射（称为“清除映射”，zapping）做好准备，并指定 `ZAP_FLAG_DROP_MARKER` 标志，表示要彻底移除该页簇。

<!-- src: P0771-04 -->
第 7.1.4 节详细考察了清除映射的过程；本节仅简要回顾，以观察页缓存条目如何利用这一机制解除映射。

<!-- src: P0771-05 -->
如果页缓存对象中以 `struct address_space->i_mmap` 为根的红黑树为空，就无事可做；否则把操作交给 `unmap_mapping_range_tree()`，见清单 9-108。

<!-- src: P0771-06 -->
关于此树结构，详见反向映射一章。接下来考察解除一个页范围映射的 `unmap_mapping_pages()`，见清单 9-107。

<!-- src: P0771-07; Listing 9-107 begins; exact source code -->
```text
3544 /**
3545   * unmap_mapping_pages() - Unmap pages from processes.
3546   * @mapping: The address space containing pages to be unmapped.
3547   * @start: Index of first page to be unmapped.
3548   * @nr: Number of pages to be unmapped.  0 to unmap to end of file.
3549   * @even_cows: Whether to unmap even private COWed pages.
3550   *
3551   * Unmap the pages in this address space from any userspace process which
3552   * has them mmaped.  Generally, you want to remove COWed pages as well when
3553   * a file is being truncated, but not when invalidating pages from the page
3554   * cache.
3555   */
3556 void unmap_mapping_pages(struct address_space *mapping, pgoff_t start,
3557                  pgoff_t nr, bool even_cows)
3558 {
```

<!-- page: 772 -->

<!-- src: P0772-01; Listing 9-107 continued; exact source code -->
```text
3559          struct zap_details details = { };
3560          pgoff_t first_index = start;
3561          pgoff_t last_index = start + nr - 1;
3562
3563          details.even_cows = even_cows;
3564          if (last_index < first_index)
3565                  last_index = ULONG_MAX;
3566
3567          i_mmap_lock_read(mapping);
3568          if (unlikely(!RB_EMPTY_ROOT(&mapping->i_mmap.rb_root)))
3569                  unmap_mapping_range_tree(&mapping->i_mmap, first_index,
3570                                           last_index, &details);
3571          i_mmap_unlock_read(mapping);
3572 }
```

<!-- src: P0772-02 -->
清单 9-107：`mm/memory.c`：`unmap_mapping_pages()`

<!-- src: P0772-03 -->
该函数把操作交给 `unmap_mapping_range_tree()`，同时谨慎处理溢出情况（若检测到溢出，就从起点一直解除映射到末尾）。

<!-- src: P0772-04; extractor misclassified as code -->
我们在清单 9-108 中考察 `unmap_mapping_range_tree()`。

<!-- src: P0772-05; Listing 9-108 exact source code -->
```text
3489 static inline void unmap_mapping_range_tree(struct rb_root_cached *root,
3490                                              pgoff_t first_index,
3491                                              pgoff_t last_index,
3492                                              struct zap_details *details)
3493 {
3494          struct vm_area_struct *vma;
3495          pgoff_t vba, vea, zba, zea;
3496
3497          vma_interval_tree_foreach(vma, root, first_index, last_index) {
3498                  vba = vma->vm_pgoff;
3499                  vea = vba + vma_pages(vma) - 1;
3500                  zba = max(first_index, vba);
3501                  zea = min(last_index, vea);
3502
3503                  unmap_mapping_range_vma(vma,
3504                          ((zba - vba) << PAGE_SHIFT) + vma->vm_start,
3505                          ((zea - vba + 1) << PAGE_SHIFT) + vma->vm_start,
3506                                     details);
3507           }
3508 }
```

<!-- src: P0772-06 -->
清单 9-108：`mm/memory.c`：`unmap_mapping_range_tree()`

<!-- src: P0772-07 -->
它通过 `vma_interval_tree_foreach()` 遍历可能映射此页簇的每个 `struct vm_area_struct`（VMA）对象（关于该函数，详见反向映射一章第 ?? 节的清单 7-42）。对每个对象，都尝试通过 `unmap_mapping_range_vma()` 实际解除映射；我们在清单 9-109 中考察后者。

<!-- page: 773 -->

<!-- src: P0773-01; Listing 9-109 exact source code -->
```text
3482 static void unmap_mapping_range_vma(struct vm_area_struct *vma,
3483                  unsigned long start_addr, unsigned long end_addr,
3484                  struct zap_details *details)
3485 {
3486          zap_page_range_single(vma, start_addr, end_addr - start_addr, details)
;
3487 }
```

<!-- src: P0773-02 -->
清单 9-109：`mm/memory.c`：`unmap_mapping_range_vma()`

<!-- src: P0773-03; extractor misclassified as heading -->
它仅包装了 `zap_page_range_single()`；我们在清单 9-110 中考察该函数（省略超出本书范围的 MMU 通知器逻辑）。

<!-- src: P0773-04; Listing 9-110 exact source code -->
```text
1761 /**
1762   * zap_page_range_single - remove user pages in a given range
1763   * @vma: vm_area_struct holding the applicable pages
1764   * @address: starting address of pages to zap
1765   * @size: number of bytes to zap
1766   * @details: details of shared cache invalidation
1767   *
1768   * The range must fit into one VMA.
1769   */
1770 static void zap_page_range_single(struct vm_area_struct *vma, unsigned long
address,
1771                  unsigned long size, struct zap_details *details)
1772 {
...
1774          struct mmu_gather tlb;
1775
1776          lru_add_drain();
...
1779          tlb_gather_mmu(&tlb, vma->vm_mm);
1780          update_hiwater_rss(vma->vm_mm);
...
1782          unmap_single_vma(&tlb, vma, address, range.end, details);
...
1784          tlb_finish_mmu(&tlb);
1785 }
```

<!-- src: P0773-05 -->
清单 9-110：`mm/memory.c`：`zap_page_range_single()`

<!-- src: P0773-06 -->
该函数调用 `unmap_single_vma()`（见第 7.1.3 节清单 7-59），利用 `tlb_gather_mmu()` 执行 TLB 失效处理（见第 7.1.2 节清单 7-54），并在 `tlb_finish_mmu()` 中完成 TLB 失效处理（见第 7.1.4 节清单 7-79）；同时通过 `update_hiwater_rss()` 相应更新 RSS 内存使用量的历史最高水位。

<!-- src: P0773-07 -->
至此，所有映射了被截断映射的进程都已解除相应映射，因此若再访问截断范围内的文件，就会发生缺页异常。

<!-- page: 774 -->

<!-- src: P0774-01 -->
### 9.9.4 丢弃缓存

<!-- src: P0774-02 -->
`vm.drop_caches` 可调参数使内核能够“丢弃”（即释放）所有干净的页缓存页（还可选择丢弃所有缓存的 slab 条目，但这超出了本章范围）。

<!-- src: P0774-03 -->
一个典型用途是测量会执行 I/O 的程序的性能，同时希望消除测量噪声；示例见清单 9-111。

<!-- src: P0774-04; Listing 9-111 exact source commands -->
```text
$ echo 1 | sudo tee /proc/sys/vm/drop_caches
$ sudo sysctl vm.drop_caches=1 # alternative
```

<!-- src: P0774-05 -->
清单 9-111：`drop_caches` 接口用法示例

<!-- src: P0774-06 -->
这通常不是用户应在生产系统中执行的操作，因为系统面临内存压力时会回收缓存（见内存回收一章）；所以清空这些缓存只会降低系统性能。

<!-- src: P0774-07 -->
下面看内核实现：sysctl 在 `vm_table` 对象中配置，对它的操作由 `drop_caches_sysctl_handler()` 处理，见清单 9-112。

<!-- src: P0774-08; Listing 9-112 begins; exact source code -->
```text
50  int drop_caches_sysctl_handler(struct ctl_table *table, int write,
51                  void *buffer, size_t *length, loff_t *ppos)
52  {
53          int ret;
54
55          ret = proc_dointvec_minmax(table, write, buffer, length, ppos);
56          if (ret)
57                  return ret;
58          if (write) {
59                  static int stfu;
60
61                  if (sysctl_drop_caches & 1) {
62                          iterate_supers(drop_pagecache_sb, NULL);
63                          count_vm_event(DROP_PAGECACHE);
64                    }
65                  if (sysctl_drop_caches & 2) {
66                          drop_slab();
67                          count_vm_event(DROP_SLAB);
68                    }
69                  if (!stfu) {
70                          pr_info("%s (%d): drop_caches: %d\n",
71                                  current->comm, task_pid_nr(current),
72                                  sysctl_drop_caches);
73                    }
74                  stfu |= sysctl_drop_caches & 4;
75           }
76          return 0;
77  }
```

<!-- page: 775 -->

<!-- src: P0775-01 -->
清单 9-112：`fs/drop_caches.c`：`drop_caches_sysctl_handler()`

<!-- src: P0775-02 -->
`proc_dointvec_minmax()` 函数只是从 sysctl 调用取得参数，用于决定接下来的处理方式。

<!-- src: P0775-03 -->
如果用户传入的值设置了位 0，就清空页缓存；若设置位 1，则通过 `drop_slab()` 丢弃 slab 缓存；最后，设置位 2 会限制内核日志输出。

<!-- src: P0775-04; extractor misclassified as heading -->
`iterate_supers()` 函数对所有活动超级块执行一个函数，见清单 9-113。

<!-- src: P0775-05; Listing 9-113 exact source code -->
```text
702  /**
703   *      iterate_supers - call function for all active superblocks
704   *      @f: function to call
705   *      @arg: argument to pass to it
706   *
707   *      Scans the superblock list and calls given function, passing it
708   *      locked superblock and given argument.
709   */
710  void iterate_supers(void (*f)(struct super_block *, void *), void *arg)
711  {
712          struct super_block *sb, *p = NULL;
713
714          spin_lock(&sb_lock);
715          list_for_each_entry(sb, &super_blocks, s_list) {
716                  if (hlist_unhashed(&sb->s_instances))
717                          continue;
718                    sb->s_count++;
719                  spin_unlock(&sb_lock);
720
721                  down_read(&sb->s_umount);
722                  if (sb->s_root && (sb->s_flags & SB_BORN))
723                          f(sb, arg);
724                  up_read(&sb->s_umount);
725
726                  spin_lock(&sb_lock);
727                  if (p)
728                          __put_super(p);
729                  p = sb;
730           }
731          if (p)
732                  __put_super(p);
733          spin_unlock(&sb_lock);
734  }
```

<!-- src: P0775-06 -->
清单 9-113：`fs/super.c`：`iterate_supers()`

<!-- page: 776 -->

<!-- src: P0776-01 -->
`super_blocks` 链表是由 `sb_lock` 保护的全局变量，包含系统中的所有超级块（如图 9-1 所示）；各超级块通过 `s_list` 字段连接。

<!-- src: P0776-02 -->
`struct super_block->s_instances` 字段是贯穿超级块的节点，用于将它们关联到一个 `struct file_system_type`。若该节点未被哈希，因而不属于任何已知文件系统，就跳过该条目。

<!-- src: P0776-03 -->
我们直接递增超级块的引用计数 `s_count`，然后释放超级块链表锁 `sb_lock`，以便执行超级块回调时不占用这把锁。

<!-- src: P0776-04; extractor misclassified as heading -->
我们还会释放 `s_umount` 信号量，以防在此操作期间文件系统从脚下卸载。

<!-- src: P0776-05; extractor misclassified as heading -->
只有设置了 `SB_BORN` 标志、表示文件系统已挂载时，我们才会引用超级块。

<!-- src: P0776-06 -->
操作完成后，通过 `__put_super()` 递减先前所引用超级块的引用计数（延后执行是为避免需要安全地遍历链表）。

<!-- src: P0776-07; extractor misclassified as heading -->
遍历时执行的函数是 `drop_pagecache_sb()`，见清单 9-114。

<!-- src: P0776-08; Listing 9-114 begins; exact source code -->
```text
18  static void drop_pagecache_sb(struct super_block *sb, void *unused)
19  {
20          struct inode *inode, *toput_inode = NULL;
21
22          spin_lock(&sb->s_inode_list_lock);
23          list_for_each_entry(inode, &sb->s_inodes, i_sb_list) {
24                  spin_lock(&inode->i_lock);
25                    /*
26                   * We must skip inodes in unusual state. We may also skip
27                   * inodes without pages but we deliberately won't in case
28                   * we need to reschedule to avoid softlockups.
29                     */
30                  if ((inode->i_state & (I_FREEING|I_WILL_FREE|I_NEW)) ||
31                      (mapping_empty(inode->i_mapping) && !need_resched())) {
32                          spin_unlock(&inode->i_lock);
33                          continue;
34                    }
35                  __iget(inode);
36                  spin_unlock(&inode->i_lock);
37                  spin_unlock(&sb->s_inode_list_lock);
38
39                  invalidate_mapping_pages(inode->i_mapping, 0, -1);
40                  iput(toput_inode);
41                  toput_inode = inode;
42
43                  cond_resched();
44                  spin_lock(&sb->s_inode_list_lock);
45           }
46          spin_unlock(&sb->s_inode_list_lock);
```

<!-- src: P0776-09; extraction image reference preserved -->
![PDF 第 776 页原页快照](../images/page-0776-vector-snapshot.png)

<!-- page: 777 -->

<!-- src: P0777-01; Listing 9-114 continued; exact source code -->
```text
47          iput(toput_inode);
48  }
```

<!-- src: P0777-02 -->
清单 9-114：`fs/drop_caches.c`：`drop_pagecache_sb()`

<!-- src: P0777-03 -->
为访问超级块的 `s_inodes` 链表，先持有 `struct super_block->s_inode_list_lock`，再取得单个 inode 的 `struct inode` 锁。

<!-- src: P0777-04 -->
如果 inode 处于“不寻常”的状态，例如符合以下任一情况，就跳过它：

<!-- src: P0777-05; list item -->
- `i_state` 设置了 `I_FREEING`：表示 inode 即将释放，正在等待脏数据回写。

<!-- src: P0777-06; list item -->
- `i_state` 设置了 `I_WILL_FREE`：表示 inode 即将释放（即将设置 `I_FREEING`）。

<!-- src: P0777-07; list item -->
- `i_state` 设置了 `I_NEW`：表示 inode 刚创建，可能被错误地重复创建。只有清除此标志后，inode 才稳定；该标志用于处理 inode 创建过程中的竞争。

<!-- src: P0777-08; list item -->
- 与 inode 关联的 `struct address_space` 页缓存对象没有映射任何页（由 `mapping_empty()` 判定），并且不需要重新调度；此时释放 inode 属于多余工作。

<!-- src: P0777-09 -->
要特别注意避免争用 `s_inode_list_lock`：某些情况下可能遍历大量此类对象，导致软锁死。因此，如果需要重新调度，就继续处理（从而释放这把锁）。详见提交 `c27d82f52f75: fs/drop_caches.c: avoid softlockups in drop_pagecache_sb()`。

<!-- src: P0777-10 -->
若 inode 通过这些检查，就通过 `__iget()` 增加其引用计数，再释放 inode 锁（此时它已不会在我们脚下消失），也释放 `struct super_block->s_inode_list_lock`。

<!-- src: P0777-11 -->
实际缓存释放由 `invalidate_mapping_pages()` 完成。我们特别注意递减上一个 inode 的引用计数，以免发生锁顺序倒置；还通过 `cond_resched()` 在锁已释放时允许进程重新调度（只对未启用完全抢占的内核有关）。

<!-- src: P0777-12; note -->
**注意** 锁顺序倒置是指两把或更多锁在加锁与解锁之间的取得顺序被无意颠倒，从而造成死锁。

<!-- src: P0777-13 -->
我们在清单 9-115 中详细考察 `invalidate_mapping_pages()`。

<!-- src: P0777-14; Listing 9-115 begins; exact source code -->
```text
550  /**
551   * invalidate_mapping_pages - Invalidate all clean, unlocked cache of one
inode
552   * @mapping: the address_space which holds the cache to invalidate
553   * @start: the offset 'from' which to invalidate
554   * @end: the offset 'to' which to invalidate (inclusive)
```

<!-- page: 778 -->

<!-- src: P0778-01; Listing 9-115 continued; exact source code -->
```text
555   *
556   * This function removes pages that are clean, unmapped and unlocked,
557   * as well as shadow entries. It will not block on IO activity.
558   *
559   * If you want to remove all the pages of one inode, regardless of
560   * their use and writeback state, use truncate_inode_pages().
561   *
562   * Return: the number of the cache entries that were invalidated
563   */
564  unsigned long invalidate_mapping_pages(struct address_space *mapping,
565                  pgoff_t start, pgoff_t end)
566  {
567          return invalidate_mapping_pagevec(mapping, start, end, NULL);
568  }
```

<!-- src: P0778-02 -->
清单 9-115：`mm/truncate.c`：`invalidate_mapping_pages()`

<!-- src: P0778-03; extractor misclassified as heading -->
该函数将操作交给 `invalidate_mapping_pagevec()`，见清单 9-116。

<!-- src: P0778-04; Listing 9-116 begins; exact source code -->
```text
491  /**
492   * invalidate_mapping_pagevec - Invalidate all the unlocked pages of one inode
493   * @mapping: the address_space which holds the pages to invalidate
494   * @start: the offset 'from' which to invalidate
495   * @end: the offset 'to' which to invalidate (inclusive)
496   * @nr_pagevec: invalidate failed page number for caller
497   *
498   * This helper is similar to invalidate_mapping_pages(), except that it
accounts
499   * for pages that are likely on a pagevec and counts them in @nr_pagevec,
which
500   * will be used by the caller.
501   */
502  unsigned long invalidate_mapping_pagevec(struct address_space *mapping,
503                  pgoff_t start, pgoff_t end, unsigned long *nr_pagevec)
504  {
505          pgoff_t indices[PAGEVEC_SIZE];
506          struct folio_batch fbatch;
507          pgoff_t index = start;
508          unsigned long ret;
509          unsigned long count = 0;
510          int i;
511
512          folio_batch_init(&fbatch);
513          while (find_lock_entries(mapping, index, end, &fbatch, indices)) {
514                  for (i = 0; i < folio_batch_count(&fbatch); i++) {
515                          struct folio *folio = fbatch.folios[i];
516
517                          /* We rely upon deletion not changing folio->index */
```

<!-- page: 779 -->

<!-- src: P0779-01; Listing 9-116 continued; exact source code -->
```text
518                          index = indices[i];
519
520                          if (xa_is_value(folio)) {
521                                  count += invalidate_exceptional_entry(mapping,
522                                                                                index,
523                                                                                folio);
524                                  continue;
525                            }
526                          index += folio_nr_pages(folio) - 1;
527
528                          ret = mapping_evict_folio(mapping, folio);
529                          folio_unlock(folio);
530                            /*
531                           * Invalidation is a hint that the folio is no longer
532                           * of interest and try to speed up its reclaim.
533                              */
534                          if (!ret) {
535                                  deactivate_file_folio(folio);
536                                  /* It is likely on the pagevec of a remote CPU
*/
537                                  if (nr_pagevec)
538                                              (*nr_pagevec)++;
539                            }
540                          count += ret;
541                    }
542                  folio_batch_remove_exceptionals(&fbatch);
543                  folio_batch_release(&fbatch);
544                  cond_resched();
545                    index++;
546           }
547          return count;
548  }
```

<!-- src: P0779-02 -->
清单 9-116：`mm/truncate.c`：`invalidate_mapping_pagevec()`

<!-- src: P0779-03 -->
该函数每次通过 `find_lock_entries()` 取回一个 `struct folio_batch` 的页簇（对此类型的更广泛讨论见第 11.7 节）。我们将在第 9.5.1 节和清单 9-42 中考察 `find_lock_entries()`；顾名思义，它在指定范围内查找与映射（即 `struct address_space` 对象）关联、且已锁定（即设置了 `PG_locked` 页簇标志）的页簇。

<!-- src: P0779-04 -->
我们还会在第 9.11 节考察页簇加锁；概括地说，这会使同时操作该页簇的其他线程休眠，直到页簇解锁。

<!-- src: P0779-05; extractor misclassified as heading -->
随后逐个处理这些已锁定的文件页簇，将它们从内存逐出。对每个页簇，我们：

<!-- src: P0779-06a; list item continues on next physical page -->
- 处理返回的页簇批次中可能存在的特殊条目，其中含有已逐出页簇的影子条目。这通过

<!-- page: 780 -->

<!-- src: P0779-06b; continuation of previous list item -->
  `xa_is_value()` 判定（见第 9.2 节）；它检查返回的可扩展数组条目是否标记为值，而非指针。

<!-- src: P0780-01; list item -->
- 尝试通过 `mapping_evict_folio()` 从页缓存移除条目（稍后在清单 9-117 中考察）。若逐出失败，既然原本想移除它，令其失活以便更早回收便是合理做法；我们通过 `deactivate_file_folio()` 实现这一点（关于内存回收及活动／非活动页簇，详见第 11 章）。

<!-- src: P0780-02 -->
最后，处理完所有页簇后，通过 `folio_batch_remove_exceptionals()` 清除任何“特殊”条目，以便将批次传给 `folio_batch_release()`；后者最终通过 `release_pages()` 释放所有底层物理页。

<!-- src: P0780-03; note -->
**注意** “影子”条目和“特殊”条目可能令人困惑，但目前只需略过这些细节，知道它们是此处必须处理的边界情况即可。特殊条目是“可扩展数组”（eXtensible Arrays）的产物（见第 9.2 节），影子条目则属于工作集逻辑（本书不讨论）。

<!-- src: P0780-04 -->
### 9.9.5 页簇逐出

<!-- src: P0780-05 -->
丢弃缓存时，`mapping_evict_folio()` 用于逐出要清除缓存的页簇。我们在清单 9-117 中考察它。

<!-- src: P0780-06; Listing 9-117 exact source code -->
```text
270  static long mapping_evict_folio(struct address_space *mapping,
271                  struct folio *folio)
272  {
273          if (folio_test_dirty(folio) || folio_test_writeback(folio))
274                  return 0;
275          /* The refcount will be elevated if any page in the folio is mapped */
276          if (folio_ref_count(folio) >
277                          folio_nr_pages(folio) + folio_has_private(folio) + 1)
278                  return 0;
279          if (folio_has_private(folio) && !filemap_release_folio(folio, 0))
280                  return 0;
281
282          return remove_mapping(mapping, folio);
283  }
```

<!-- src: P0780-07 -->
清单 9-117：`mm/truncate.c`：`mapping_evict_folio()`

<!-- src: P0780-08 -->
该函数假定传入的页簇已锁定。如果页簇为脏页或正在回写，就无事可做，适时中止；这两种情况下若此时将它逐出，都会造成数据丢失。

<!-- page: 781 -->

<!-- src: P0781-01 -->
我们还检查页簇是否被内核固定，即它的引用计数是否高于仅由用户态引用时的预期值。

<!-- src: P0781-02 -->
如果页簇带有私有数据，说明在这种失效操作中必须执行自定义释放逻辑；我们在 `filemap_release_folio()` 中完成它。

<!-- src: P0781-03 -->
若存在 `struct address_space->a_ops->release_folio()` 处理程序，该函数就调用它（这是文件系统为自定义处理指定的 `struct address_space_operations` 对象中的处理程序）。

<!-- src: P0781-04 -->
最后，通过 `remove_mapping()` 把页簇从页缓存彻底移除。它属于在内存压力下移除页簇的内存回收逻辑，我们在此共用这套逻辑；内存回收一章的清单 ?? 将考察它。

<!-- src: P0781-05 -->
## 9.10 缓冲区与块 I/O

<!-- src: P0781-06 -->
虽然页缓存将文件操作与底层磁盘隔离开来，但最终仍必须面对实际设备：除非映射以 RAM 为后备，否则必须执行 I/O，才能真正从磁盘取回数据或把数据写入磁盘。通常会使用块设备，即以块为粒度工作的存储设备。

<!-- src: P0781-07 -->
块的最小大小为 512 字节，最大为基本页大小，在 x86-64 上为 4 KiB。因此，这称为设备的块大小。

<!-- src: P0781-08 -->
可以把块设备看作块数组，每个块在数组中的索引称为块号。以这种方式抽象设备，称为逻辑块寻址（Logical Block Addressing，LBA）。

<!-- src: P0781-09 -->
因此，我们必须能够在页缓存条目的页簇与它们所跨越的磁盘块号之间转换。

<!-- src: P0781-10 -->
用于映射页内每个块的基本数据结构是 `struct buffer_head`。从历史上看，它既用于这种映射，也曾作为块 I/O 操作的基本单位。

<!-- src: P0781-11 -->
但在现代内核中，此数据结构只用于映射；块设备 I/O 操作则编码在 `struct bio` 对象中，我们将在第 9.10.5 节讨论。

<!-- src: P0781-12 -->
### 9.10.1 缓冲区头简介

<!-- src: P0781-13 -->
`struct buffer_head` 数据结构编码了块与内存页之间的映射。

<!-- src: P0781-14 -->
这一数据结构是内核中不太受青睐的一角；文件系统并非一定要使用它，但仍有许多文件系统在使用，只是使用范围比过去小得多。

<!-- src: P0781-15a; paragraph continues on next physical page -->
缓冲区头在现代的主要用途，是将块（例如大小为 512 字节，小于页大小）映射到页内的位置。还存在其他机制，例如在 `include/linux/iomap.h` 头文件中实现的 `iomap` 功能，

<!-- page: 782 -->

<!-- src: P0781-15b; continuation of previous paragraph -->
但对它的讨论超出了本书范围。

<!-- src: P0782-01; extractor misclassified as heading -->
我们在清单 9-118 中考察 `struct buffer_head`。

<!-- src: P0782-02; Listing 9-118 exact source code -->
```text
52  /*
53   * Historically, a buffer_head was used to map a single block
54   * within a page, and of course as the unit of I/O through the
55   * filesystem and block layers.  Nowadays the basic I/O unit
56   * is the bio, and buffer_heads are used for extracting block
57   * mappings (via a get_block_t call), for tracking state within
58   * a page (via a page_mapping) and for wrapping bio submission
59   * for backward compatibility reasons (e.g. submit_bh).
60   */
61  struct buffer_head {
62          unsigned long b_state;          /* buffer state bitmap (see above) */
63          struct buffer_head *b_this_page;/* circular list of page's buffers */
64          struct page *b_page;            /* the page this bh is mapped to */
65
66          sector_t b_blocknr;             /* start block number */
67          size_t b_size;                  /* size of mapping */
68          char *b_data;                   /* pointer to data within the page */
69
70          struct block_device *b_bdev;
71          bh_end_io_t *b_end_io;          /* I/O completion */
72          void *b_private;                /* reserved for b_end_io */
73          struct list_head b_assoc_buffers; /* associated with another mapping
*/
74          struct address_space *b_assoc_map;      /* mapping this buffer is
75                                                     associated with */
76          atomic_t b_count;               /* users using this buffer_head */
77          spinlock_t b_uptodate_lock;     /* Used by the first bh in a page, to
78                                           * serialise IO completion of other
79                                           * buffers in the page */
80  };
```

<!-- src: P0782-03 -->
清单 9-118：`include/linux/buffer_head.h`：`struct buffer_head`

<!-- src: P0782-04 -->
关键字段 `b_state` 包含由 `enum bh_state_bits` 各位构成的位集，用来描述缓冲区状态，见清单 9-119。

<!-- src: P0782-05; Listing 9-119 begins; exact source code -->
```text
21  enum bh_state_bits {
22          BH_Uptodate,    /* Contains valid data */
23          BH_Dirty,       /* Is dirty */
24          BH_Lock,        /* Is locked */
25          BH_Req,         /* Has been submitted for I/O */
26
27          BH_Mapped,      /* Has a disk mapping */
28          BH_New,         /* Disk mapping was newly created by get_block */
29          BH_Async_Read,  /* Is under end_buffer_async_read I/O */
```

<!-- page: 783 -->

<!-- src: P0783-01; Listing 9-119 continued; exact source code -->
```text
30          BH_Async_Write, /* Is under end_buffer_async_write I/O */
31          BH_Delay,       /* Buffer is not yet allocated on disk */
32          BH_Boundary,    /* Block is followed by a discontiguity */
33          BH_Write_EIO,   /* I/O error on write */
34          BH_Unwritten,   /* Buffer is allocated on disk but not written */
35          BH_Quiet,       /* Buffer Error Prinks to be quiet */
36          BH_Meta,        /* Buffer contains metadata */
37          BH_Prio,        /* Buffer should be submitted with REQ_PRIO */
38          BH_Defer_Completion, /* Defer AIO completion to workqueue */
39
40          BH_PrivateStart,/* not a state bit, but the first bit available
41                           * for private allocation by other entities
42                              */
43  };
```

<!-- src: P0783-02 -->
清单 9-119：`include/linux/buffer_head.h`：`enum bh_state_bits`

<!-- src: P0783-03 -->
逐一考察 `struct buffer_head` 中的字段：

<!-- src: P0783-04; field -->
**`b_state`** 描述缓冲区当前状态，也就是与相应磁盘块映射的内存区域的状态；它由清单 9-119 所示的 `enum bh_state_bits` 标志按位或组合成位图。

<!-- src: P0783-05; field -->
**`b_this_page`** 若块大小小于页大小，就需要多个缓冲区头描述包含页数据的各个块。此字段用循环单向链表将它们连接起来。

<!-- src: P0783-06; field -->
**`b_page`** 这些块映射到的 `struct page`。

<!-- src: P0783-07; field -->
**`b_blocknr`** 此映射起始处的块号。

<!-- src: P0783-08; field -->
**`b_size`** 映射大小，以字节为单位。

<!-- src: P0783-09; field -->
**`b_data`** 一个便于使用的字段，包含指向此块所映射的页内偏移的指针。内核通常通过 `set_bh_page()` 利用直接映射，使此操作容易完成。

<!-- src: P0783-10; field; extractor misclassified wrapped prose as code -->
**`b_bdev`** 指向描述块设备的 `struct block_device` 类型对象的引用。

<!-- src: P0783-11; field -->
**`b_end_io`** 类型为 `bh_end_io_t` 的 I/O 完成回调，其签名为 `void (bh_end_io_t)(struct buffer_head *bh, int uptodate)`。调用时传入缓冲区头以及一个布尔值，表示 I/O 操作是否成功使块与磁盘同步。

<!-- src: P0783-12; field -->
**`b_private`** 一个由用户定义的 `void *` 字段，供 `b_end_io` 回调传递所需的附加状态。

<!-- src: P0783-13; field -->
**`b_assoc_buffers`** 一个 `struct list_head` 节点，使缓冲区头能够保存在另一条链表中。

<!-- src: P0783-14; field -->
**`b_assoc_map`** 此缓冲区及页所属的 `struct address_space` 页缓存映射对象。

<!-- page: 784 -->

<!-- src: P0784-01; field -->
**`b_count`** 使用此缓冲区头的用户数的原子引用计数。`get_bh()` 增加它，`put_bh()` 减少它。

<!-- src: P0784-02; field -->
**`b_uptodate_lock`** 位于 `b_this_page` 链表中第一个缓冲区头上的锁，用于在 I/O 完成时串行化一页内多个缓冲区的操作，以便只有当所有块的内容都为最新时，才给底层页设置 `PG_updtodate`。例如，`end_buffer_async_read()` 和 `end_buffer_async_write()` 都将它用于这一目的；二者也都用作 `b_end_io` 回调。有些文件系统也为同一目的使用这把锁。

<!-- src: P0784-03 -->
缓冲区头由 `alloc_buffer_head()` 从 slab 缓存分配（经由 `kmem_cache_zalloc()`），且总是通过 `struct folio->private` 字段附着在页簇上。

<!-- src: P0784-04 -->
并非每个页缓存页簇都需要附着缓冲区头，具体如何运作由文件系统决定。不过，向页缓存读取数据通常不会使页簇附着缓冲区头；写入则会，除非文件系统以其他方式跟踪写入。

<!-- src: P0784-05 -->
原因是：读入页缓存的数据只有在组成页簇的每个块都已读取之后，用户态才能访问（以 `uptodate` 标志表示）。实际 I/O 操作封装在 `struct bio` 对象中（见下文第 9.10.5 节），其中指定了完成时调用的回调；因此无须把块映射到页簇，因为读取完成后便不再需要这一信息。

<!-- src: P0784-06 -->
写入则不同。写入持续进行，发生在页簇已提供给用户空间之后，并以块为粒度执行；所以需要某种方法跟踪每个块的当前写入状态。因此，如果文件系统使用缓冲区头，写入数据时就会把它们附着到页簇。

<!-- src: P0784-07 -->
### 9.10.2 `blockdev`

<!-- src: P0784-08 -->
前面讨论了磁盘块与文件页缓存条目的关系。不过，为使文件系统正确运作，还必须能够访问磁盘上不属于任何文件数据的元数据。同样，内核还允许通过代表磁盘块设备的设备文件，直接访问磁盘中的原始数据；`/dev/sda1` 是这类设备的典型例子。

<!-- src: P0784-09 -->
两种情况下都需要以块为粒度访问磁盘数据，而把这些数据保存在页缓存中也很合理。这通过特殊的 `blockdev` 文件系统实现。

<!-- src: P0784-10 -->
每个块设备都由 `struct block_device` 类型描述，并由 `add_partition()` 分配和初始化。磁盘上的每个分区各自构成一个块设备。

<!-- src: P0784-11 -->
块设备实际由 `bdev_alloc()` 分配；它在 `blockdev` 文件系统中分配一个 inode（该文件系统由特殊的 `blockdev_superblock` 超级块表示）。这个 inode，尤其是它的 `struct address_space` 页缓存映射，代表整个块设备；该 inode 存放在 `struct block_device->bd_inode` 中。

<!-- page: 785 -->

<!-- src: P0785-01 -->
与通常在创建时分配 inode 号的文件系统不同，`blockdev` 文件系统作为抽象、短暂的内存中实体，在 `bdev_add()` 中将 inode 号 `struct inode->i_ino` 设为等于块设备的设备号，如清单 9-120 所示。

<!-- src: P0785-02; note -->
**注意** 设备号由主设备号和次设备号成对组成，描述系统中的一个设备；它通常在挂载于 `/dev` 的 `devtmpfs` 文件系统中以特殊文件表示，可通过 `ls -l` 查看其主、次设备号。

<!-- src: P0785-03; Listing 9-120 exact source code -->
```text
507  void bdev_add(struct block_device *bdev, dev_t dev)
508  {
509          bdev->bd_dev = dev;
510          bdev->bd_inode->i_rdev = dev;
511          bdev->bd_inode->i_ino = dev;
512          insert_inode_hash(bdev->bd_inode);
513  }
```

<!-- src: P0785-04 -->
清单 9-120：`block/bdev.c`：`bdev_add()`

<!-- src: P0785-05 -->
创建 `/dev/sda1` 这样的块设备文件的 inode 时，会调用 `init_special_inode()`，把 `def_blk_fops` 这个 `struct file_operations` 回调集赋给它。

<!-- src: P0785-06 -->
这一点很重要，因为此 inode 与在块设备初始化期间创建、并由 `bdev_alloc()` 放入 `struct block_device->bd_inode` 的那个 inode 不同。

<!-- src: P0785-07 -->
为了不论使用哪个设备文件，都让设备访问块设备的同一个页缓存条目，`def_blk_fops->open` 函数 `blkdev_open()` 会相应设置已打开的 `struct file` 对象，如清单 9-121 所示（省略无关代码）。

<!-- src: P0785-08; Listing 9-121 exact source code -->
```text
465  static int blkdev_open(struct inode *inode, struct file *filp)
466  {
467          struct block_device *bdev;
...
485          bdev = blkdev_get_by_dev(inode->i_rdev, filp->f_mode, filp);
486          if (IS_ERR(bdev))
487                  return PTR_ERR(bdev);
488
489          filp->private_data = bdev;
490          filp->f_mapping = bdev->bd_inode->i_mapping;
491          filp->f_wb_err = filemap_sample_wb_err(filp->f_mapping);
492          return 0;
493  }
```

<!-- src: P0785-09 -->
清单 9-121：`block/fops.c`：`blkdev_open()`

<!-- src: P0785-10 -->
该函数调用 `blkdev_get_by_dev()`，后者再调用 `blkdev_get_no_open()`；它通过 `ilookup()` 查找 inode，其 inode 号是我们在 `bdev_add()` 中分配的设备号（见清单 9-120）。

<!-- page: 786 -->

<!-- src: P0786-01; extractor misclassified as code -->
我们把块设备的 `struct block_device->bd_inode->i_mapping` 所指向的 `struct address_space` 页缓存映射对象赋给 `struct file->f_mapping`，并把 `struct file->private_data` 字段设为 `struct block_device` 对象。

<!-- src: P0786-02 -->
这很重要，因为设备文件的 inode 本质上指向块设备；所以每个设备文件本身并无意义，真正重要的只是块设备的内容。

<!-- src: P0786-03; subsection heading and paragraph -->
#### 9.10.2.1 `blockdev` 缓冲区

`blockdev` 文件系统暴露分区中原始数据的全部内容，可以像访问一个按逻辑块寻址方式组织的平面文件一样直接访问。

<!-- src: P0786-04 -->
这很关键：只需计算文件系统中每页含多少块，现在就能直接访问块设备上任意块号处的数据。

<!-- src: P0786-05; note -->
**注意** 令人烦恼的是，内核常以“逻辑扇区”表示文件系统相关索引；每个逻辑扇区固定为 512 字节，类型为 `sector_t`，而不是按块或字节划分，更为合理。更复杂的是，内核在这方面并不始终一致；使用 `sector_t` 类型，也不一定表示数值以扇区为单位。因此，考察文件系统代码时，务必确认所见数值是否以预期的单位表示。

<!-- src: P0786-06 -->
包含这些块设备页的页缓存条目，与其所后备文件中任何已存在的页缓存条目完全并行存在，且是后者的副本。

<!-- src: P0786-07 -->
因此，文件系统已挂载时不宜直接访问这些数据，尤其不宜直接写入块设备，因为该写入可能与脏文件页的写入发生竞争。

<!-- src: P0786-08; note -->
**注意** 不过，从用户的角度看，在块设备未挂载时直接访问它非常有用。例如，可以很方便地把磁盘镜像写入 USB 存储棒。

<!-- src: P0786-09 -->
然而，从文件系统的角度看，这个接口最有用之处是能够访问底层磁盘上存储元数据的块；否则这些块不容易直接访问。

<!-- src: P0786-10 -->
含有这些原始块数据的页缓存条目，就是 `/proc/meminfo` 及 `free` 命令行工具所称的缓冲区；这一点依次由 `meminfo_proc_show()` 和 `si_meminfo()` 确定。该值由清单 9-122 所示的 `nr_blockdev_pages()` 计算。

<!-- src: P0786-11; Listing 9-122 begins; exact source code -->
```text
515  long nr_blockdev_pages(void)
516  {
517          struct inode *inode;
518          long ret = 0;
519
520          spin_lock(&blockdev_superblock->s_inode_list_lock);
```

<!-- page: 787 -->

<!-- src: P0787-01; Listing 9-122 continued; exact source code -->
```text
521          list_for_each_entry(inode, &blockdev_superblock->s_inodes, i_sb_list)
522                  ret += inode->i_mapping->nrpages;
523          spin_unlock(&blockdev_superblock->s_inode_list_lock);
524
525          return ret;
526  }
```

<!-- src: P0787-02 -->
清单 9-122：`block/bdev.c`：`nr_blockdev_pages()`

<!-- src: P0787-03 -->
可以看到，该函数遍历所有 `blockdev` inode（它们按设备映射），累计 `struct address_space->nrpages` 中已分配的页数。

<!-- src: P0787-04 -->
### 9.10.3 访问块

<!-- src: P0787-05 -->
有不少函数利用 `blockdev` 直接查找文件系统的后备块设备上的块，以便取回文件系统元数据。它们以 `struct buffer_head` 类型工作，返回描述被查找块的数据，见图 9-14。

<!-- src: P0787-06; Figure 9-14 verified against original PDF image -->
图中，`sb_bread()` 与 `sb_bread_unmovable()` 汇入 `__bread_gfp()`；若内容不是最新的，便走 `__bread_slow()`。`sb_getblk()` 与 `sb_getblk_gfp()` 进入 `__getblk_gfp()`；前一条读取路径也由此取得缓冲区头。`__getblk_gfp()` 调用 `__find_get_block()`，查找失败时走 `__getblk_slow()`，后者经 `grow_buffers()` 到达 `grow_dev_page()`；若块未在缓存中，则 `__find_get_block()` 走 `__find_get_block_slow()`。

![图 9-14 原书页图：访问磁盘块](../images/page-0787-vector-snapshot.png)

<!-- src: P0787-07 -->
图 9-14：访问磁盘块

<!-- src: P0787-08; note -->
**注意** 与文件系统代码中的许多函数一样，文件系统可以实现自己的版本。例如，ext4 实现了 `ext4_sb_bread()`，在 `sb_bread()` 的工作基础上加入 ext4 专用改动。因此，这些函数应理解为执行块读取的实用函数，而非唯一的规范实现。

<!-- src: P0787-09a; paragraph continues on next physical page -->
概括地说，图 9-14 中的函数分为两类：一类希望取回描述缓冲区内块的 `struct buffer_head`，并

<!-- page: 788 -->

<!-- src: P0787-09b; continuation of previous paragraph -->
要求如果页缓存条目的内容不是最新，就把缓冲区读入页缓存，即 `sb_bread()`（见清单 9-123）和 `sb_bread_unmovable()`（见清单 9-124）；另一类即使缓冲区内容不是最新，也只取回该块的缓冲区头，即 `sb_getblk()`（见清单 9-125）和 `sb_getblk_gfp()`（见清单 9-126）。无论哪一类，如果缓冲区页不存在，或没有附着缓冲区头，就通过 `__getblk_slow()` 进入慢速路径，为它们分配内存（见清单 ??）。

<!-- src: P0788-01 -->
这些初始函数的不同变体决定了必要时如何分配缓冲区头：必须分配不可移动内存时使用 `sb_bread_unmovable()`；需要指定物理内存分配的 GFP 标志时使用 `sb_getblk_gfp()`（这些标志详见第 2.6 节）。

<!-- src: P0788-02; Listing 9-123 exact source code -->
```text
336  static inline struct buffer_head *
337  sb_bread(struct super_block *sb, sector_t block)
338  {
339          return __bread_gfp(sb->s_bdev, block, sb->s_blocksize, __GFP_MOVABLE);
340  }
```

<!-- src: P0788-03 -->
清单 9-123：`include/linux/buffer_head.h`：`sb_bread()`

<!-- src: P0788-04 -->
此函数把主要工作交给 `__bread_gfp()`（见清单 9-127），通过 `struct super_block->s_bdev` 字段取得超级块所在的 `struct block_device` 块设备，同时传入其块大小、待查找块，以及表示缓冲区头分配可移动的物理页标志 `__GFP_MOVABLE`。

<!-- src: P0788-05; Listing 9-124 exact source code -->
```text
342  static inline struct buffer_head *
343  sb_bread_unmovable(struct super_block *sb, sector_t block)
344  {
345          return __bread_gfp(sb->s_bdev, block, sb->s_blocksize, 0);
346  }
```

<!-- src: P0788-06 -->
清单 9-124：`include/linux/buffer_head.h`：`sb_bread_unmovable()`

<!-- src: P0788-07 -->
`sb_bread_unmovable()` 与 `sb_bread()` 的作用相同，只是不指定 `__GFP_MOVABLE`，所以分配出的 `struct buffer_head` 不可移动。

<!-- src: P0788-08; Listing 9-125 exact source code -->
```text
360  static inline struct buffer_head *
361  sb_getblk(struct super_block *sb, sector_t block)
362  {
363          return __getblk_gfp(sb->s_bdev, block, sb->s_blocksize, __GFP_MOVABLE)
;
364  }
```

<!-- src: P0788-09 -->
清单 9-125：`include/linux/buffer_head.h`：`sb_getblk()`

<!-- page: 789 -->

<!-- src: P0789-01 -->
此函数把主要工作交给 `__getblk_gfp()`（见清单 9-131），指定 `__GFP_MOVABLE`，表示缓冲区头的物理分配应当可移动。

<!-- src: P0789-02; Listing 9-126 exact source code -->
```text
367  static inline struct buffer_head *
368  sb_getblk_gfp(struct super_block *sb, sector_t block, gfp_t gfp)
369  {
370          return __getblk_gfp(sb->s_bdev, block, sb->s_blocksize, gfp);
371  }
```

<!-- src: P0789-03 -->
清单 9-126：`include/linux/buffer_head.h`：`sb_getblk_gfp()`

<!-- src: P0789-04; extractor misclassified as heading -->
`sb_getblk_gfp()` 与 `sb_getblk()` 的作用相同，只是允许通过 `gfp` 参数指定 GFP 标志。

<!-- src: P0789-05; extractor misclassified as heading -->
`sb_bread()` 和 `sb_bread_unmovable()` 最终都会调用 `__bread_gfp()`，见清单 9-127。

<!-- src: P0789-06; Listing 9-127 exact source code -->
```text
1362 /**
1363   *  __bread_gfp() - reads a specified block and returns the bh
1364   *  @bdev: the block_device to read from
1365   *  @block: number of block
1366   *  @size: size (in bytes) to read
1367   *  @gfp: page allocation flag
1368   *
1369   *  Reads a specified block, and returns buffer head that contains it.
1370   *  The page cache can be allocated from non-movable area
1371   *  not to prevent page migration if you set gfp to zero.
1372   *  It returns NULL if the block was unreadable.
1373   */
1374 struct buffer_head *
1375 __bread_gfp(struct block_device *bdev, sector_t block,
1376                     unsigned size, gfp_t gfp)
1377 {
1378          struct buffer_head *bh = __getblk_gfp(bdev, block, size, gfp);
1379
1380          if (likely(bh) && !buffer_uptodate(bh))
1381                  bh = __bread_slow(bh);
1382          return bh;
1383 }
```

<!-- src: P0789-07 -->
清单 9-127：`fs/buffer.c`：`__bread_gfp()`

<!-- src: P0789-08 -->
该函数通过 `__getblk_gfp()` 取得描述块的 `struct buffer_head`；随后若目标块内容不是最新的，就通过 `__bread_slow()` 从磁盘读取，见清单 9-128。

<!-- src: P0789-09; Listing 9-128 begins; exact source code -->
```text
1168 static struct buffer_head *__bread_slow(struct buffer_head *bh)
1169 {
1170          lock_buffer(bh);
1171          if (buffer_uptodate(bh)) {
```

<!-- page: 790 -->

<!-- src: P0790-01; Listing 9-128 continued; exact source code -->
```text
1172                  unlock_buffer(bh);
1173                  return bh;
1174          } else {
1175                  get_bh(bh);
1176                  bh->b_end_io = end_buffer_read_sync;
1177                  submit_bh(REQ_OP_READ, bh);
1178                  wait_on_buffer(bh);
1179                  if (buffer_uptodate(bh))
1180                          return bh;
1181           }
1182          brelse(bh);
1183          return NULL;
1184 }
```

<!-- src: P0790-02 -->
清单 9-128：`fs/buffer.c`：`__bread_slow()`

<!-- src: P0790-03 -->
`__bread_slow()` 使用旧版 `submit_bh()` 函数读取块（见第 9.10.6 节清单 9-135）；该函数把操作包装在 `struct bio` 中（这一过程见第 9.10.5 节）。

<!-- src: P0790-04 -->
读取操作完成时调用的回调被设为 `end_buffer_read_sync()`；我们在清单 9-129 中考察它。

<!-- src: P0790-05; Listing 9-129 exact source code -->
```text
153  /*
154   * Default synchronous end-of-IO handler..  Just mark it up-to-date and
155   * unlock the buffer. This is what ll_rw_block uses too.
156   */
157  void end_buffer_read_sync(struct buffer_head *bh, int uptodate)
158  {
159          __end_buffer_read_notouch(bh, uptodate);
160          put_bh(bh);
161  }
```

<!-- src: P0790-06 -->
清单 9-129：`fs/buffer.c`：`end_buffer_read_sync()`

<!-- src: P0790-07 -->
此函数先把操作交给清单 9-130 所示的 `__end_buffer_read_notouch()`，然后通过 `put_bh()` 递减缓冲区头的引用计数。

<!-- src: P0790-08; Listing 9-130 begins; exact source code -->
```text
134  /*
135   * End-of-IO handler helper function which does not touch the bh after
136   * unlocking it.
137   * Note: unlock_buffer() sort-of does touch the bh after unlocking it, but
138   * a race there is benign: unlock_buffer() only use the bh's address for
139   * hashing after unlocking the buffer, so it doesn't actually touch the bh
140   * itself.
141   */
142  static void __end_buffer_read_notouch(struct buffer_head *bh, int uptodate)
143  {
144          if (uptodate) {
```

<!-- page: 791 -->

<!-- src: P0791-01; Listing 9-130 continued; exact source code -->
```text
145                  set_buffer_uptodate(bh);
146          } else {
147                  /* This happens, due to failed read-ahead attempts. */
148                  clear_buffer_uptodate(bh);
149           }
150          unlock_buffer(bh);
151  }
```

<!-- src: P0791-02 -->
清单 9-130：`fs/buffer.c`：`__end_buffer_read_notouch()`

<!-- src: P0791-03 -->
它只是先在读取成功时将缓冲区标记为最新，再解锁缓冲区（即清除 `struct buffer_head->b_state` 中的 `BH_Locked` 标志）。

<!-- src: P0791-04 -->
回到清单 9-128 中的 `__bread_slow()`：提交缓冲区头后，我们通过 `wait_on_buffer()` 等待操作完成。如果缓冲区已锁定，该函数会调用 `__wait_on_buffer()`。后者又将等待交给 `wait_on_bit_io()`；它超出了本书的讨论范围，但会使进程一直等待到该位被清除。

<!-- src: P0791-05 -->
最后，如果缓冲区头的内容是最新的，`__bread_slow()` 就返回该缓冲区头；否则，若发生错误，它会通过 `brelse()` 释放对缓冲区头的引用，并返回 `NULL`。

<!-- src: P0791-06 -->
无论调用了上述哪个函数，最终都会调用清单 9-131 所示的 `__getblk_gfp()`。

<!-- src: P0791-07; Listing 9-131 exact source code -->
```text
1317 /*
1318   * __getblk_gfp() will locate (and, if necessary, create) the buffer_head
1319   * which corresponds to the passed block_device, block and size. The
1320   * returned buffer has its reference count incremented.
1321   *
1322   * __getblk_gfp() will lock up the machine if grow_dev_page's
1323   * try_to_free_buffers() attempt is failing.  FIXME, perhaps?
1324   */
1325 struct buffer_head *
1326 __getblk_gfp(struct block_device *bdev, sector_t block,
1327               unsigned size, gfp_t gfp)
1328 {
1329          struct buffer_head *bh = __find_get_block(bdev, block, size);
1330
1331          might_sleep();
1332          if (bh == NULL)
1333                  bh = __getblk_slow(bdev, block, size, gfp);
1334          return bh;
1335 }
```

<!-- src: P0791-08 -->
清单 9-131：`fs/buffer.c`：`__getblk_gfp()`

<!-- src: P0791-09 -->
至此，我们不再深入考察其逻辑，因为进一步探讨就会离开内存管理代码，进入文件系统代码。

<!-- page: 792 -->

<!-- src: P0792-01 -->
### 9.10.4 块写入

<!-- src: P0792-02 -->
块写入机制更多属于文件系统子系统，而非内存管理，因此我们不会在此过多停留；不过仍会简要考察几个相关函数，首先是清单 9-132 所示的 `__block_commit_write()`。

<!-- src: P0792-03; Listing 9-132 exact source code -->
```text
2061 static int __block_commit_write(struct inode *inode, struct page *page,
2062                  unsigned from, unsigned to)
2063 {
2064          unsigned block_start, block_end;
2065          int partial = 0;
2066          unsigned blocksize;
2067          struct buffer_head *bh, *head;
2068
2069          bh = head = page_buffers(page);
2070          blocksize = bh->b_size;
2071
2072          block_start = 0;
2073          do {
2074                  block_end = block_start + blocksize;
2075                  if (block_end <= from || block_start >= to) {
2076                          if (!buffer_uptodate(bh))
2077                                  partial = 1;
2078                  } else {
2079                          set_buffer_uptodate(bh);
2080                          mark_buffer_dirty(bh);
2081                    }
2082                  if (buffer_new(bh))
2083                          clear_buffer_new(bh);
2084
2085                  block_start = block_end;
2086                  bh = bh->b_this_page;
2087          } while (bh != head);
2088
2089           /*
2090           * If this is a partial write which happened to make all buffers
2091           * uptodate then we can optimize away a bogus read_folio() for
2092           * the next read(). Here we 'discover' whether the page went
2093           * uptodate as a result of this (potentially partial) write.
2094            */
2095          if (!partial)
2096                  SetPageUptodate(page);
2097          return 0;
2098 }
```

<!-- src: P0792-04 -->
清单 9-132：`fs/buffer.c`：`__block_commit_write()`

<!-- page: 793 -->

<!-- src: P0793-01 -->
回写完成时会调用此函数。它将指定范围内的每个缓冲区标记为最新，并检查该范围内的其他缓冲区是否也都已如此标记；若是，就设置页簇的 `PG_updtodate` 标志。

<!-- src: P0793-02 -->
这个标志与从磁盘读取数据有关，但写入也可能达到相同的结果：写入覆盖了原本会使页簇并非最新的数据之后，页簇便会处于最新状态。

<!-- src: P0793-03 -->
与此对应的读取函数是 `end_buffer_async_read()`。作为文件写入时脏数据跟踪的一部分，我们通过 `mark_buffer_dirty()` 将块标记为脏；更多细节见回写章节的第 10.12 节。清单 9-133 考察该函数（略去无关的跟踪和 cgroup 逻辑）。

<!-- src: P0793-04; Listing 9-133 begins; exact source code -->
```text
1044 /*
1045   * The relationship between dirty buffers and dirty pages:
1046   *
1047   * Whenever a page has any dirty buffers, the page's dirty bit is set, and
1048   * the page is tagged dirty in the page cache.
1049   *
1050   * At all times, the dirtiness of the buffers represents the dirtiness of
1051   * subsections of the page.  If the page has buffers, the page dirty bit is
1052   * merely a hint about the true dirty state.
1053   *
1054   * When a page is set dirty in its entirety, all its buffers are marked dirty
1055   * (if the page has buffers).
1056   *
1057   * When a buffer is marked dirty, its page is dirtied, but the page's other
1058   * buffers are not.
1059   *
1060   * Also.  When blockdev buffers are explicitly read with bread(), they
1061   * individually become uptodate.  But their backing page remains not
1062   * uptodate - even if all of its buffers are uptodate.  A subsequent
1063   * block_read_full_folio() against that folio will discover all the uptodate
1064   * buffers, will set the folio uptodate and will perform no I/O.
1065   */
1066
1067 /**
1068   * mark_buffer_dirty - mark a buffer_head as needing writeout
1069   * @bh: the buffer_head to mark dirty
1070   *
1071   * mark_buffer_dirty() will set the dirty bit against the buffer, then set
1072   * its backing page dirty, then tag the page as dirty in the page cache
1073   * and then attach the address_space's inode to its superblock's dirty
1074   * inode list.
1075   *
1076   * mark_buffer_dirty() is atomic.  It takes bh->b_page->mapping->private_lock,
1077   * i_pages lock and mapping->host->i_lock.
1078   */
1079 void mark_buffer_dirty(struct buffer_head *bh)
```

<!-- page: 794 -->

<!-- src: P0794-01; Listing 9-133 continued; exact source code -->
```text
1080 {
1081          WARN_ON_ONCE(!buffer_uptodate(bh));
...
1085           /*
1086           * Very *carefully* optimize the it-is-already-dirty case.
1087            *
1088           * Don't let the final "is it dirty" escape to before we
1089           * perhaps modified the buffer.
1090            */
1091          if (buffer_dirty(bh)) {
1092                  smp_mb();
1093                  if (buffer_dirty(bh))
1094                          return;
1095           }
1096
1097          if (!test_set_buffer_dirty(bh)) {
1098                  struct page *page = bh->b_page;
1099                  struct address_space *mapping = NULL;
...
1102                  if (!TestSetPageDirty(page)) {
1103                          mapping = page_mapping(page);
1104                          if (mapping)
1105                                  __set_page_dirty(page, mapping, 0);
1106                    }
...
1108                  if (mapping)
1109                          __mark_inode_dirty(mapping->host, I_DIRTY_PAGES);
1110           }
1111 }
```

<!-- src: P0794-02 -->
清单 9-133：`fs/buffer.c`：`mark_buffer_dirty()`

<!-- src: P0794-03 -->
此函数首先非常谨慎地检查缓冲区是否已经被标记为脏，并设置内存屏障，以免 CPU 流水线执行造成混淆。随后它将缓冲区标记为脏；若页此前尚未被标记为脏，就调用 `__set_page_dirty()`。它还确保通过 `__mark_inode_dirty()` 将 inode 标记为脏。

<!-- src: P0794-04 -->
关于整体脏数据跟踪机制的更多细节，见回写章节第 10.12 节和第 10.12 节中的讨论。

<!-- src: P0794-05 -->
### 9.10.5 块 I/O（BIO）操作

<!-- src: P0794-06 -->
这里我们又从内存管理转入了文件系统逻辑，因此只作非常简短的考察。

<!-- src: P0794-07 -->
块 I/O 操作的基本操作对象是 `bio`，由 `struct bio` 类型描述。它表示提交给相应块设备的一次异步 I/O 操作。

<!-- src: P0794-08 -->
这类操作通常通过 `submit_bio()` 提交，由相应的块设备异步执行。

<!-- page: 795 -->

<!-- src: P0795-01 -->
我们再看看文件同步的情形：同步由 `generic_file_fsync()` 执行（见回写章节中的清单 ??），该函数调用 `blkdev_issue_flush()`，向块子系统提交 I/O 操作。我们在清单 9-134 中考察它。

<!-- src: P0795-02; Listing 9-134 exact source code -->
```text
452  /**
453   * blkdev_issue_flush - queue a flush
454   * @bdev:       blockdev to issue flush for
455   *
456   * Description:
457   *    Issue a flush for the block device in question.
458   */
459  int blkdev_issue_flush(struct block_device *bdev)
460  {
461          struct bio bio;
462
463          bio_init(&bio, bdev, NULL, 0, REQ_OP_WRITE | REQ_PREFLUSH);
464          return submit_bio_wait(&bio);
465  }
```

<!-- src: P0795-03 -->
清单 9-134：`block/blk-flush.c`：`blkdev_issue_flush()`

<!-- src: P0795-04 -->
此处先通过 `bio_init` 初始化该对象，指定大小为零并请求冲刷，然后通过 `submit_bio_wait()` 提交操作并等待其完成。

<!-- src: P0795-05 -->
### 9.10.6 缓冲区头 I/O 操作

<!-- src: P0795-06 -->
提交缓冲区头以执行读取 I/O 时使用的旧版包装函数是 `submit_bh()`，如清单 9-135 所示。

<!-- src: P0795-07; Listing 9-135 exact source code -->
```text
2723 int submit_bh(blk_opf_t opf, struct buffer_head *bh)
2724 {
2725          return submit_bh_wbc(opf, bh, NULL);
2726 }
```

<!-- src: P0795-08 -->
清单 9-135：`fs/buffer.c`：`submit_bh()`

<!-- src: P0795-09 -->
此函数将主要工作交给 `submit_bh_wbc()`；后者也处理写入，如清单 9-136 所示（其中略去本书讨论范围之外的 fscrypt 和 cgroup 逻辑）。

<!-- src: P0795-10; Listing 9-136 begins; exact source code -->
```text
2676 tatic int submit_bh_wbc(blk_opf_t opf, struct buffer_head *bh,
2677                           struct writeback_control *wbc)
2678 {
2679          const enum req_op op = opf & REQ_OP_MASK;
2680          struct bio *bio;
2681
2682          BUG_ON(!buffer_locked(bh));
2683          BUG_ON(!buffer_mapped(bh));

<!-- page: 796 -->

<!-- src: P0796-01; Listing 9-136 continued; exact source code -->
2684          BUG_ON(!bh->b_end_io);
2685          BUG_ON(buffer_delay(bh));
2686          BUG_ON(buffer_unwritten(bh));
2687
2688           /*
2689           * Only clear out a write error when rewriting
2690            */
2691          if (test_set_buffer_req(bh) && (op == REQ_OP_WRITE))
2692                  clear_buffer_write_io_error(bh);
2693
2694          if (buffer_meta(bh))
2695                  opf |= REQ_META;
2696          if (buffer_prio(bh))
2697                  opf |= REQ_PRIO;
2698
2699          bio = bio_alloc(bh->b_bdev, 1, opf, GFP_NOIO);
...
2703          bio->bi_iter.bi_sector = bh->b_blocknr * (bh->b_size >> 9);
2704
2705          bio_add_page(bio, bh->b_page, bh->b_size, bh_offset(bh));
2706          BUG_ON(bio->bi_iter.bi_size != bh->b_size);
2707
2708          bio->bi_end_io = end_bio_bh_io_sync;
2709          bio->bi_private = bh;
2710
2711          /* Take care of bh's that straddle the end of the device */
2712          guard_bio_eod(bio);
2713
2714          if (wbc) {
2715                  wbc_init_bio(wbc, bio);
...
2716           }
2717
2718          submit_bio(bio);
2719          return 0;
2720 }
```

<!-- src: P0796-02 -->
清单 9-136：`fs/buffer.c`：`submit_bh_wbc()`

<!-- src: P0796-03 -->
同样，我们不在此过多讨论这个函数，列出它只是为了提供参考；需要注意的是，它将缓冲区操作转换为块 I/O 操作，并使用 `submit_bio()` 将其异步提交给块子系统。

<!-- src: P0796-04 -->
## 9.11 页簇加锁与等待

<!-- src: P0796-05a -->
执行某些操作时，我们需要表明，在操作完成之前不应访问页簇；这起到类似于

<!-- page: 797 -->

<!-- src: P0797-01b -->
互斥锁的作用。这通过页簇标志 `PG_locked` 实现；如果无条件需要获取锁，则使用 `folio_lock()`，我们在清单 9-137 中考察它。

<!-- src: P0797-02; Listing 9-137 exact source code -->
```text
913  /**
914   * folio_lock() - Lock this folio.
915   * @folio: The folio to lock.
916   *
917   * The folio lock protects against many things, probably more than it
918   * should.  It is primarily held while a folio is being brought uptodate,
919   * either from its backing file or from swap.  It is also held while a
920   * folio is being truncated from its address_space, so holding the lock
921   * is sufficient to keep folio->mapping stable.
922   *
923   * The folio lock is also held while write() is modifying the page to
924   * provide POSIX atomicity guarantees (as long as the write does not
925   * cross a page boundary).  Other modifications to the data in the folio
926   * do not hold the folio lock and can race with writes, eg DMA and stores
927   * to mapped pages.
928   *
929   * Context: May sleep.  If you need to acquire the locks of two or
930   * more folios, they must be in order of ascending index, if they are
931   * in the same address_space.  If they are in different address_spaces,
932   * acquire the lock of the folio which belongs to the address_space which
933   * has the lowest address in memory first.
934   */
935  static inline void folio_lock(struct folio *folio)
936  {
937          might_sleep();
938          if (!folio_trylock(folio))
939                  __folio_lock(folio);
940  }
```

<!-- src: P0797-03 -->
清单 9-137：`include/linux/pagemap.h`：`folio_lock()`

<!-- src: P0797-04 -->
请注意，旧版 `lock_page()` 函数对 `struct page` 类型执行等价操作。

<!-- src: P0797-05 -->
正如注释所表明的，页簇锁有多种用途，其中最主要的是在使页簇成为最新状态的过程中持有该锁。此外，正在通过缺页机制调入的页簇会被加锁，正在被截断或正在经历 `write()` 操作的页簇也是如此。

<!-- src: P0797-06 -->
在这些情况下持有锁，是为了让内核在要求页簇具有有效状态时，不会尝试访问尚无有效状态的页簇；此外，通过获取锁，内核也获得了一种使页簇“稳定”下来的方式，尤其是在截断方面。

<!-- src: P0797-07 -->
页缓存将页簇已分配并放入页缓存的状态，与从磁盘读回该页簇的数据后的状态区分开来（到后一个时点，页簇才称为“最新”，由页簇标志 `PG_uptodate` 表示）。

<!-- page: 798 -->

<!-- src: P0798-01 -->
页簇可能在这种状态下等待异步 I/O 操作相当长的一段时间。因此，例如缺页处理机制实现了 `maybe_unlock_mmap_for_io()`，以便在等待该操作完成时释放竞争激烈的 `struct mm_struct->mmap_lock`。

<!-- src: P0798-02 -->
这也意味着，等待这把锁比等待普通互斥锁复杂得多：例如通过 `folio_lock()` 获取锁，就意味着该线程应当等待所有必须完成的 I/O，之后锁才可以被释放。

<!-- src: P0798-03 -->
这还意味着，启动异步 I/O 以读入数据的代码会隐式等待该 I/O。例如，缺页处理机制执行同步预读后（见第 ?? 节），会调用 `lock_folio_maybe_drop_mmap()` 来锁定页簇（如果缺页状态允许），从而隐式等待 I/O 完成。

<!-- src: P0798-04 -->
这也解释了为什么如此多的内核代码首先乐观地尝试 `folio_trylock()`，再真正进入加锁过程：这样做意味着完全无需等待 I/O。正如清单 9-137 所示，就连 `folio_lock()` 也会先尝试这一操作。

<!-- src: P0798-05 -->
我们在清单 9-138 中考察 `folio_trylock()`。

<!-- src: P0798-06; Listing 9-138 exact source code -->
```text
888  /**
889   * folio_trylock() - Attempt to lock a folio.
890   * @folio: The folio to attempt to lock.
891   *
892   * Sometimes it is undesirable to wait for a folio to be unlocked (eg
893   * when the locks are being taken in the wrong order, or if making
894   * progress through a batch of folios is more important than processing
895   * them in order).  Usually folio_lock() is the correct function to call.
896   *
897   * Context: Any context.
898   * Return: Whether the lock was successfully acquired.
899   */
900  static inline bool folio_trylock(struct folio *folio)
901  {
902          return likely(!test_and_set_bit_lock(PG_locked, folio_flags(folio, 0))
);
903  }
```

<!-- src: P0798-07 -->
清单 9-138：`include/linux/pagemap.h`：`folio_trylock()`

<!-- src: P0798-08 -->
它只是执行一个按位操作：检查 `PG_locked` 是否已设置；若未设置，则将其设置。请注意，旧版 `trylock_page()` 包装了这个函数。

<!-- src: P0798-09 -->
由于页簇锁意味着线程可能在等待 I/O 时睡眠，我们也实现了允许致命信号中断这一过程的能力（默认情况下不可中断）。该能力通过 `folio_lock_killable()` 提供，我们在清单 9-139 中考察它。

<!-- src: P0798-10; Listing 9-139 begins; exact source code -->
```text
963  /**
964   * folio_lock_killable() - Lock this folio, interruptible by a fatal signal.

<!-- page: 799 -->

<!-- src: P0799-01; Listing 9-139 continued; exact source code -->
965   * @folio: The folio to lock.
966   *
967   * Attempts to lock the folio, like folio_lock(), except that the sleep
968   * to acquire the lock is interruptible by a fatal signal.
969   *
970   * Context: May sleep; see folio_lock().
971   * Return: 0 if the lock was acquired; -EINTR if a fatal signal was received.
972   */
973  static inline int folio_lock_killable(struct folio *folio)
974  {
975          might_sleep();
976          if (!folio_trylock(folio))
977                  return __folio_lock_killable(folio);
978          return 0;
979  }
```

<!-- src: P0799-02 -->
清单 9-139：`include/linux/pagemap.h`：`folio_lock_killable()`

<!-- src: P0799-03 -->
它与无条件加锁的 `folio_lock()` 不同，因为它会返回错误码，以说明操作是否成功。此外，它调用 `__folio_lock_killable()`（见清单 ??），而不是 `__folio_lock()`（清单 9-140 所示）；前者指定该操作可以被致命信号中断。

<!-- src: P0799-04 -->
请注意，旧版 `lock_page_killable()` 函数包装了这一操作。

<!-- src: P0799-05; Listing 9-140 exact source code -->
```text
1658 /**
1659   * __folio_lock - Get a lock on the folio, assuming we need to sleep to get it
.
1660   * @folio: The folio to lock
1661   */
1662 void __folio_lock(struct folio *folio)
1663 {
1664          folio_wait_bit_common(folio, PG_locked, TASK_UNINTERRUPTIBLE,
1665                                  EXCLUSIVE);
1666 }
```

<!-- src: P0799-06 -->
清单 9-140：`mm/filemap.c`：`__folio_lock()`

<!-- src: P0799-07 -->
这个函数把使进程睡眠的主要工作交给 `folio_wait_bit_common()`；下文清单 9-150 将考察该函数。这里指定 `TASK_UNINTERRUPTIBLE`，表示线程在这一操作期间不得被中断。

<!-- src: P0799-08 -->
这里还指定了 `EXCLUSIVE`，表示等待中的线程被唤醒时应设置该标志。它是 `enum behavior` 的一个枚举值，我们在清单 9-141 中考察该枚举。

<!-- src: P0799-09; Listing 9-141 begins; exact source code -->
```text
1181 /*
1182   * A choice of three behaviors for folio_wait_bit_common():
1183   */
1184 enum behavior {
1185          EXCLUSIVE,      /* Hold ref to page and take the bit when woken, like

<!-- page: 800 -->

<!-- src: P0800-01; Listing 9-141 continued; exact source code -->
1186                           * __folio_lock() waiting on then setting PG_locked.
1187                              */
1188          SHARED,         /* Hold ref to page and check the bit when woken, like
1189                           * folio_wait_writeback() waiting on PG_writeback.
1190                              */
1191          DROP,           /* Drop ref to page before wait, no check when woken,
1192                           * like folio_put_wait_locked() on PG_locked.
1193                              */
1194 };
```

<!-- src: P0800-02 -->
清单 9-141：`mm/filemap.c`：`enum behavior`

<!-- src: P0800-03 -->
我们在清单 ?? 中考察 `__folio_lock_killable()`。

<!-- src: P0800-04; Listing 9-142 exact source code -->
```text
1669 int __folio_lock_killable(struct folio *folio)
1670 {
1671          return folio_wait_bit_common(folio, PG_locked, TASK_KILLABLE,
1672                                          EXCLUSIVE);
1673 }
```

<!-- src: P0800-05 -->
清单 9-142：`mm/filemap.c`：`__folio_lock_killable()`

<!-- src: P0800-06 -->
这里使用 `TASK_KILLABLE` 标志，表示线程可以在操作期间被杀死。

<!-- src: P0800-07 -->
由于我们实现的是谨慎处理等待的代码，其中可能有正在睡眠的线程等待标志变化，因此还必须在 `folio_unlock()` 中谨慎处理解锁；我们在清单 9-143 中考察它（略去分散注意力的错误检查）。

<!-- src: P0800-08; Listing 9-143 exact source code -->
```text
1517 /**
1518   * folio_unlock - Unlock a locked folio.
1519   * @folio: The folio.
1520   *
1521   * Unlocks the folio and wakes up any thread sleeping on the page lock.
1522   *
1523   * Context: May be called from interrupt or process context.  May not be
1524   * called from NMI context.
1525   */
1526 void folio_unlock(struct folio *folio)
1527 {
...
1532          if (clear_bit_unlock_is_negative_byte(PG_locked, folio_flags(folio, 0)
))
1533                  folio_wake_bit(folio, PG_locked);
1534 }
```

<!-- src: P0800-09 -->
清单 9-143：`mm/filemap.c`：`folio_unlock()`

<!-- src: P0800-10 -->
这里调用 `folio_wake_bit()`，唤醒所有等待锁被清除的线程。我们在清单 9-144 中考察这个函数。

<!-- page: 801 -->

<!-- src: P0801-01; Listing 9-144 begins; exact source code -->
```text
1127 static void folio_wake_bit(struct folio *folio, int bit_nr)
1128 {
1129          wait_queue_head_t *q = folio_waitqueue(folio);
1130          struct wait_page_key key;
1131          unsigned long flags;
1132          wait_queue_entry_t bookmark;
1133
1134          key.folio = folio;
1135          key.bit_nr = bit_nr;
1136          key.page_match = 0;
1137
1138          bookmark.flags = 0;
1139          bookmark.private = NULL;
1140          bookmark.func = NULL;
1141          INIT_LIST_HEAD(&bookmark.entry);
1142
1143          spin_lock_irqsave(&q->lock, flags);
1144          __wake_up_locked_key_bookmark(q, TASK_NORMAL, &key, &bookmark);
1145
1146          while (bookmark.flags & WQ_FLAG_BOOKMARK) {
1147                    /*
1148                   * Take a breather from holding the lock,
1149                   * allow pages that finish wake up asynchronously
1150                   * to acquire the lock and remove themselves
1151                   * from wait queue
1152                     */
1153                  spin_unlock_irqrestore(&q->lock, flags);
1154                  cpu_relax();
1155                  spin_lock_irqsave(&q->lock, flags);
1156                  __wake_up_locked_key_bookmark(q, TASK_NORMAL, &key, &bookmark)
;
1157           }
1158
1159           /*
1160           * It's possible to miss clearing waiters here, when we woke our page
1161           * waiters, but the hashed waitqueue has waiters for other pages on it
.
1162           * That's okay, it's a rare case. The next waker will clear it.
1163            *
1164           * Note that, depending on the page pool (buddy, hugetlb, ZONE_DEVICE,
1165           * other), the flag may be cleared in the course of freeing the page;
1166           * but that is not required for correctness.
1167            */
1168          if (!waitqueue_active(q) || !key.page_match)
1169                  folio_clear_waiters(folio);
1170
1171          spin_unlock_irqrestore(&q->lock, flags);

<!-- page: 802 -->

<!-- src: P0802-01; Listing 9-144 continued; exact source code -->
1172 }
```

<!-- src: P0802-02 -->
清单 9-144：`mm/filemap.c`：`folio_wake_bit()`

<!-- src: P0802-03 -->
我们不深入探究这个函数的所有细节，但要注意几点：底层机制为页簇维护等待队列，使我们能够把等待页簇标志变化的线程加入队列。可通过 `folio_waitqueue()` 访问该等待队列。等待队列是内核让线程在睡眠期间等待特定事件发生的一种机制。

<!-- src: P0802-04 -->
我们还注意到，有等待者的页簇会设置 `PG_waiters` 标志。在 `folio_wake()` 中，这一点表现得更明确：只有该标志已设置，它才调用 `folio_wake_bit()`，如清单 9-145 所示。

<!-- src: P0802-05; Listing 9-145 exact source code -->
```text
1174 static void folio_wake(struct folio *folio, int bit)
1175 {
1176          if (!folio_test_waiters(folio))
1177                  return;
1178          folio_wake_bit(folio, bit);
1179 }
```

<!-- src: P0802-06 -->
清单 9-145：`mm/filemap.c`：`folio_wake()`

<!-- src: P0802-07 -->
`folio_end_writeback()` 会使用它来唤醒等待 `PG_writeback` 标志的线程，因为在这一时点回写已经完成。

<!-- src: P0802-08 -->
现在应该很清楚了：除 `PG_locked` 外，也可以等待其他页簇标志。`folio_wait_writeback()` 确实会这样做，以便在有此要求的文件系统和块设备上等待页簇回写完成（有关其用法的细节，见回写章节）。

<!-- src: P0802-09 -->
我们在清单 9-146 中考察这一函数（略去不在本书讨论范围内的跟踪钩子）。

<!-- src: P0802-10; Listing 9-146 exact source code -->
```text
3019 /**
3020   * folio_wait_writeback - Wait for a folio to finish writeback.
3021   * @folio: The folio to wait for.
3022   *
3023   * If the folio is currently being written back to storage, wait for the
3024   * I/O to complete.
3025   *
3026   * Context: Sleeps.  Must be called in process context and with
3027   * no spinlocks held.  Caller should hold a reference on the folio.
3028   * If the folio is not locked, writeback may start again after writeback
3029   * has finished.
3030   */
3031 void folio_wait_writeback(struct folio *folio)
3032 {
3033          while (folio_test_writeback(folio)) {
...
3035                  folio_wait_bit(folio, PG_writeback);
3036           }
3037 }

<!-- page: 803 -->

```

<!-- src: P0803-01 -->
清单 9-146：`mm/page-writeback.c`：`folio_wait_writeback()`

<!-- src: P0803-02 -->
它只是循环检查 `PG_writeback` 标志是否已设置，并通过 `folio_wait_bit()` 等待。这个函数只是 `folio_wait_bit_common()`（见清单 ??）的包装：它指定 `TASK_UNINTERRUPTIBLE`，但把行为设为 `SHARED`，表示我们要等待该位被清除，而不是在此时设置该位（这与上文清单 9-137 中 `folio_lock()` 所用的 `EXCLUSIVE` 不同）。我们在清单 9-147 中考察它。

<!-- src: P0803-03; Listing 9-147 exact source code -->
```text
1445 void folio_wait_bit(struct folio *folio, int bit_nr)
1446 {
1447          folio_wait_bit_common(folio, bit_nr, TASK_UNINTERRUPTIBLE, SHARED);
1448 }
```

<!-- src: P0803-04 -->
清单 9-147：`mm/filemap.c`：`folio_wait_bit()`

<!-- src: P0803-05 -->
`do_read_cache_folio()` 所引用的 `folio_put_wait_locked()` 函数使用 `DROP` 行为：先放弃一个引用，再等待解锁，如清单 9-148 所示。

<!-- src: P0803-06; Listing 9-148 exact source code -->
```text
1457 /**
1458   * folio_put_wait_locked - Drop a reference and wait for it to be unlocked
1459   * @folio: The folio to wait for.
1460   * @state: The sleep state (TASK_KILLABLE, TASK_UNINTERRUPTIBLE, etc).
1461   *
1462   * The caller should hold a reference on @folio.  They expect the page to
1463   * become unlocked relatively soon, but do not wish to hold up migration
1464   * (for example) by holding the reference while waiting for the folio to
1465   * come unlocked.  After this function returns, the caller should not
1466   * dereference @folio.
1467   *
1468   * Return: 0 if the folio was unlocked or -EINTR if interrupted by a signal.
1469   */
1470 int folio_put_wait_locked(struct folio *folio, int state)
1471 {
1472          return folio_wait_bit_common(folio, PG_locked, state, DROP);
1473 }
```

<!-- src: P0803-07 -->
清单 9-148：`mm/filemap.c`：`folio_put_wait_locked()`

<!-- src: P0803-08 -->
同其他等待功能一样，它也把操作交给 `folio_wait_bit_common()`；我们稍后将在清单 ?? 中考察该函数。

<!-- src: P0803-09 -->
有时我们希望等待 `PG_locked`，却不获取这把锁。为此，`folio_wait_locked()` 通过 `folio_wait_bit()`（见上文清单 9-147）使用 `SHARED` 语义，如清单 9-149 所示。

<!-- src: P0803-10; Listing 9-149 begins; exact source code -->
```text
1015 /*
1016   * Wait for a folio to be unlocked.
1017   *
1018   * This must be called with the caller "holding" the folio,

<!-- page: 804 -->

<!-- src: P0804-01; Listing 9-149 continued; exact source code -->
1019   * ie with increased folio reference count so that the folio won't
1020   * go away during the wait.
1021   */
1022 static inline void folio_wait_locked(struct folio *folio)
1023 {
1024          if (folio_test_locked(folio))
1025                  folio_wait_bit(folio, PG_locked);
1026 }
```

<!-- src: P0804-02 -->
清单 9-149：`include/linux/pagemap.h`：`folio_wait_locked()`

<!-- src: P0804-03 -->
同样，`folio_wait_locked_killable()` 做的是同一件事，只是允许致命信号中断线程。

<!-- src: P0804-04 -->
最后，我们从清单 9-150 开始考察 `folio_wait_bit_common()`（略去不在讨论范围内的 PSI 和延迟记账的内存颠簸逻辑）。

<!-- src: P0804-05; Listing 9-150 begins; exact source code -->
```text
1216 static inline int folio_wait_bit_common(struct folio *folio, int bit_nr,
1217                  int state, enum behavior behavior)
1218 {
1219          wait_queue_head_t *q = folio_waitqueue(folio);
1220          int unfairness = sysctl_page_lock_unfairness;
1221          struct wait_page_queue wait_page;
1222          wait_queue_entry_t *wait = &wait_page.wait;
...
1237          init_wait(wait);
1238          wait->func = wake_page_function;
1239          wait_page.folio = folio;
1240          wait_page.bit_nr = bit_nr;
1241
1242 repeat:
1243          wait->flags = 0;
1244          if (behavior == EXCLUSIVE) {
1245                  wait->flags = WQ_FLAG_EXCLUSIVE;
1246                  if (--unfairness < 0)
1247                          wait->flags |= WQ_FLAG_CUSTOM;
1248           }
1249
1250           /*
1251           * Do one last check whether we can get the
1252           * page bit synchronously.
1253            *
1254           * Do the folio_set_waiters() marking before that
1255           * to let any waker we _just_ missed know they
1256           * need to wake us up (otherwise they'll never
1257           * even go to the slow case that looks at the
1258           * page queue), and add ourselves to the wait
1259           * queue if we need to sleep.
1260            *
1261           * This part needs to be done under the queue

<!-- page: 805 -->

<!-- src: P0805-01; Listing 9-150 continued; exact source code -->
1262           * lock to avoid races.
1263            */
1264          spin_lock_irq(&q->lock);
1265          folio_set_waiters(folio);
1266          if (!folio_trylock_flag(folio, bit_nr, wait))
1267                  __add_wait_queue_entry_tail(q, wait);
1268          spin_unlock_irq(&q->lock);
1269
1270           /*
1271           * From now on, all the logic will be based on
1272           * the WQ_FLAG_WOKEN and WQ_FLAG_DONE flag, to
1273           * see whether the page bit testing has already
1274           * been done by the wake function.
1275            *
1276           * We can drop our reference to the folio.
1277            */
1278          if (behavior == DROP)
1279                  folio_put(folio);
```

<!-- src: P0805-02 -->
清单 9-150：`mm/filemap.c`：`folio_wait_bit_common()` 的前置部分

<!-- src: P0805-03 -->
我们不会细究此函数的每一个微小细节，但会考察其中的关键部分。这里的大量功能来自内核的等待队列实现；它依靠等待队列，把等待页簇标志位被清除的线程加入队列。

<!-- src: P0805-04 -->
某一位改变时调用的函数是 `wake_page_function()`。为了避免陷入等待队列实现细节，我们不考察该函数；不过，我们会在清单 9-151 中重现其注释，说明这里建立的各个等待队列标志如何使用。

<!-- src: P0805-05; Listing 9-151 begins; exact source code -->
```text
1042 /*
1043   * The page wait code treats the "wait->flags" somewhat unusually, because
1044   * we have multiple different kinds of waits, not just the usual "exclusive"
1045   * one.
1046   *
1047   * We have:
1048   *
1049   *  (a) no special bits set:
1050   *
1051   *      We're just waiting for the bit to be released, and when a waker
1052   *      calls the wakeup function, we set WQ_FLAG_WOKEN and wake it up,
1053   *      and remove it from the wait queue.
1054   *
1055   *      Simple and straightforward.
1056   *
1057   *  (b) WQ_FLAG_EXCLUSIVE:
1058   *
1059   *      The waiter is waiting to get the lock, and only one waiter should

<!-- page: 806 -->

<!-- src: P0806-01; Listing 9-151 continued; exact source code -->
1060   *      be woken up to avoid any thundering herd behavior. We'll set the
1061   *      WQ_FLAG_WOKEN bit, wake it up, and remove it from the wait queue.
1062   *
1063   *      This is the traditional exclusive wait.
1064   *
1065   *  (c) WQ_FLAG_EXCLUSIVE | WQ_FLAG_CUSTOM:
1066   *
1067   *      The waiter is waiting to get the bit, and additionally wants the
1068   *      lock to be transferred to it for fair lock behavior. If the lock
1069   *      cannot be taken, we stop walking the wait queue without waking
1070   *      the waiter.
1071   *
1072   *      This is the "fair lock handoff" case, and in addition to setting
1073   *      WQ_FLAG_WOKEN, we set WQ_FLAG_DONE to let the waiter easily see
1074   *      that it now has the lock.
1075   */
1076 static int wake_page_function(wait_queue_entry_t *wait, unsigned mode, int
sync, void *arg)
1077 {
...
1125 }
```

<!-- src: P0806-02 -->
清单 9-151：`mm/filemap.c`：`wake_page_function()`

<!-- src: P0806-03 -->
回到清单 9-150，我们看到其中引用了全局变量 `sysctl_page_lock_unfairness`，它对应可调参数 `vm.page_lock_unfairness`。

<!-- src: P0806-04 -->
这个参数限制了在 `EXCLUSIVE` 模式下我们可以容忍锁从眼前被其他线程抢走多少次；在这种模式下，我们打算在另一个线程一释放锁时就获取它。既然我们不得不等待，这种情况就已经发生过一次，因此一开始便递减该值。如果超过这一限度，最终会设置 `WQ_FLAG_CUSTOM`，表示此时无论如何都应把锁交给我们，由 `wake_page_function()` 处理。

<!-- src: P0806-05 -->
在进入等待循环前，我们还会最后尝试一次获取所需的标志位，同时设置 `PG_waiters`，表明有线程正在等待某个标志位。如果无法获取该标志位，就把当前线程加入等待队列。

<!-- src: P0806-06 -->
接着，如果指定了 `DROP` 模式，我们便按照该模式的语义放弃一个页簇引用。

<!-- src: P0806-07 -->
下面在清单 9-152 中考察核心等待循环。

<!-- src: P0806-08; Listing 9-152 begins; exact source code -->
```text
1281           /*
1282           * Note that until the "finish_wait()", or until
1283           * we see the WQ_FLAG_WOKEN flag, we need to
1284           * be very careful with the 'wait->flags', because
1285           * we may race with a waker that sets them.
1286            */
1287          for (;;) {
1288                  unsigned int flags;

<!-- page: 807 -->

<!-- src: P0807-01; Listing 9-152 continued; exact source code -->
1289
1290                  set_current_state(state);
1291
1292                  /* Loop until we've been woken or interrupted */
1293                  flags = smp_load_acquire(&wait->flags);
1294                  if (!(flags & WQ_FLAG_WOKEN)) {
1295                          if (signal_pending_state(state, current))
1296                                  break;
1297
1298                          io_schedule();
1299                          continue;
1300                    }
1301
1302                  /* If we were non-exclusive, we're done */
1303                  if (behavior != EXCLUSIVE)
1304                          break;
1305
1306                  /* If the waker got the lock for us, we're done */
1307                  if (flags & WQ_FLAG_DONE)
1308                          break;
1309
1310                    /*
1311                   * Otherwise, if we're getting the lock, we need to
1312                   * try to get it ourselves.
1313                     *
1314                   * And if that fails, we'll have to retry this all.
1315                     */
1316                  if (unlikely(test_and_set_bit(bit_nr, folio_flags(folio, 0))))
1317                          goto repeat;
1318
1319                  wait->flags |= WQ_FLAG_DONE;
1320                  break;
1321           }
```

<!-- src: P0807-02 -->
清单 9-152：`mm/filemap.c`：`folio_wait_bit_common()` 的主循环

<!-- src: P0807-03 -->
首先通过 `set_current_state()` 设置 `state` 参数指定的调度状态，也就是任务应处于不可中断状态，还是可被致命信号中断的状态。

<!-- src: P0807-04 -->
接着进入循环，等待等待队列被唤醒；期间通过 `io_schedule()` 重新调度，从而使当前进程睡眠。

<!-- src: P0807-05 -->
在这一阶段，如果模式并非独占，我们就已完成等待，可以退出循环。同样，在 `EXCLUSIVE` 模式下，如果等待队列标志 `WQ_FLAG_DONE` 已设置，我们就已持有锁，也可以退出。

<!-- src: P0807-06 -->
否则，检查锁是否已经从眼前被其他线程抢走；若是，就返回 `repeat` 标签，重新执行不公平次数检查。

<!-- src: P0807-07 -->
最后，如果已经持有锁，就将其标记出来并退出循环。接下来，清单 9-153 完成余下操作。

<!-- page: 808 -->

<!-- src: P0808-01; Listing 9-153 exact source code -->
```text
1216           /*
1217           * If a signal happened, this 'finish_wait()' may remove the last
1218           * waiter from the wait-queues, but the folio waiters bit will remain
1219           * set. That's ok. The next wakeup will take care of it, and trying
1220           * to do it here would be difficult and prone to races.
1221            */
1222          finish_wait(q, wait);
...
1337           /*
1338           * NOTE! The wait->flags weren't stable until we've done the
1339           * 'finish_wait()', and we could have exited the loop above due
1340           * to a signal, and had a wakeup event happen after the signal
1341           * test but before the 'finish_wait()'.
1342            *
1343           * So only after the finish_wait() can we reliably determine
1344           * if we got woken up or not, so we can now figure out the final
1345           * return value based on that state without races.
1346            *
1347           * Also note that WQ_FLAG_WOKEN is sufficient for a non-exclusive
1348           * waiter, but an exclusive one requires WQ_FLAG_DONE.
1349            */
1350          if (behavior == EXCLUSIVE)
1351                  return wait->flags & WQ_FLAG_DONE ? 0 : -EINTR;
1352
1353          return wait->flags & WQ_FLAG_WOKEN ? 0 : -EINTR;
1354 }
```

<!-- src: P0808-02 -->
清单 9-153：`mm/filemap.c`：`folio_wait_bit_common()` 的结尾部分

<!-- src: P0808-03 -->
我们通过 `finish_wait()` 结束等待队列操作，然后谨慎检查是否曾被信号中断；如果是，就返回 `EINTR` 错误。

<!-- src: P0808-04 -->
至此，等待已经完成，所需的行为也已经实现。

<!-- page: 809 -->

<!-- src: P0809-00; PDF blank except running header -->
