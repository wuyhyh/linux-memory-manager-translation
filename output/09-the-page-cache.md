<!-- page: 640 -->

# 9

## 页缓存

默认情况下，Linux 中所有的文件访问都由一个位于用户空间和底层磁盘之间的透明缓存进行中介，该缓存被称为页缓存。当从文件读取或向文件写入时，这能显著提升性能，因为访问内存的速度远快于访问磁盘。在本章中，我们将详细考察其工作原理。

访问存储在永久存储设备上的数据比访问内存中的数据要慢得多（除非是在某些类内存存储系统或本书尚未预见的其他系统中），访问 SSD 上数据的速度比访问内存慢 4 倍以上，而访问传统硬盘上数据的速度则慢 80 倍以上。

因此，缓存这些数据并尽可能长时间地保留它们是合理的。这被称为“页缓存”，除了那些专门旨在绕过它（例如直接 I/O 或直接访问（DAX），但这两者均不在本书讨论范围内）的文件访问外，所有文件访问都会从此缓存中检索数据并将数据放入该缓存，而不是直接访问存储设备。

这也简化了内核对文件的处理——任何需要从磁盘读取数据或向磁盘写入数据的操作都需要使用一个缓冲区来维护这些数据——页缓存提供了这个缓冲区。

<!-- page: 641 -->

因此，从文件读取数据就变成了在页缓存中查找该数据，如果不存在，则执行所需的 I/O 操作将其放入缓存，同时请求进程进入睡眠状态。

有关如何通过 read() 和内存映射缺页异常分别从页缓存读取数据的详细信息，请参阅下文第 9.3 节和第 9.4 节。

然而，向文件写入要复杂得多，但内存管理单元（MMU）中的硬件支持使事情变得更容易——这允许我们将页映射为只读，当写入时产生缺页异常（参见第 6.9 节），我们可以利用这一点来通知文件系统某个文件即将被写入，这一过程被称为脏页跟踪（dirty tracking）。

我们将此过程称为“脏页跟踪”，因为数据被修改过的页被称为脏页（有关脏页跟踪的一般信息，参见第 10.1 节；有关缺页异常脏页跟踪的更多信息，参见第 10.12 节）。

这些“脏”数据通过一个称为回写的过程同步到磁盘，该过程可以直接触发（例如通过 fsync()、msync() 或 munmap()），也可以作为内核后台任务间接触发，该任务根据系统配置定期将数据写回磁盘（我们将在后面考察其执行方式）。我们将在专门讨论回写的章节中详细研究其细节。

一旦数据同步到磁盘，它再次被映射为只读，因此在此时被称为干净页（clean page）。这是通过利用反向映射（参见第 7 章）查找哪些映射引用了这些内存页，然后更新所有映射来实现的。

**注** 基于 RAM 的文件系统（如 tmpfs）或抽象文件系统（如 hugetlbfs），其页缓存中的条目构成了其全部状态，当然不需要脏页跟踪。理论上，由于 VFS 的灵活性，一个实际写入永久介质的文件系统可以放弃使用脏页跟踪作为回写跟踪机制，但这样做并不明智。

我们在此简要提及了回写，但由于这是一个很大的主题，我们将对其讨论推迟到专门讨论该主题的章节。

关于页缓存，有几个问题立即浮现在脑海中——它存储在哪里？它是如何计数的？它是如何被访问和更新的？

我们将为每个问题找到答案，然而为了提供有意义的回答，我们首先必须退后一步，考察提供通用内核文件抽象的虚拟文件系统（Virtual File System, VFS）。

## 9.1 虚拟文件系统（VFS）

内核通过一个称为虚拟文件系统（VFS）的接口对大量不同的文件系统进行了抽象，从而支持它们。理解其工作原理是理解页缓存工作原理的关键。

对 VFS 和文件系统整体的讨论是一个广泛的话题，因此我们将先简要概述其基本原理，然后再聚焦于页缓存的具体细节。

与 Linux 文件系统中任何文件相关的关键实体是 inode。这是一个包含与文件相关的元数据的对象（注意，在 Linux 中目录被视为一种特殊的文件），并由 struct inode 内核数据类型描述。

<!-- page: 642 -->

**注** 关于“i”的含义存在争议，但通常公认它是“index”（索引）的缩写。

每个文件和目录都由一个 inode 描述，每个 inode 由一个 inode 号索引（你可以在 shell 中运行 ls -i 来查看这些号码），该号码维护在 struct inode->i_ino 中。

用户态进程通常不直接与 inode 交互，而是与通过 open() 打开文件获得的文件描述符（fd）交互。进程的每个打开文件都由内核在一个 struct file 对象中跟踪，该对象通过其 f_inode 字段引用打开的 inode，通过 f_pos 引用文件内的当前偏移量，通过 f_mode 引用文件打开的模式，以及文件路径和其他元数据。

**注** 当然，open() 过程可能被 fopen() 或其他库函数抽象，但其底层仍然是相同的 open 系统调用。

因此，可能存在多个 struct file 对象引用同一个底层文件，每个对象代表该文件的一个映射。

页缓存中的每个对象都由一个 struct address_space 对象唯一描述，每个基于文件的 struct folio（同样适用于 struct page）在其 mapping 字段中引用该对象，struct inode 对象通过其 i_mapping 字段引用，struct file 对象通过其 f_mapping 字段引用。

**注** 从内存管理子系统的角度来看，struct address_space 对象是文件或任何其他可缓存实体最重要的元数据——它代表页缓存本身的一个条目。

每个挂载的文件系统实例的核心元数据由一个超级块（super block）对象描述，即 struct super_block，所有 inode 都在其 s_inodes 链表中维护。

这些对象中的每一个都有关联的定制函数，允许文件系统提供其自己的定制功能：

- struct inode->i_op 在一个 struct inode_operations 对象中指定文件系统为 inode 操作提供的函数。这通常在新的 inode 首次初始化时设置。

- struct file->f_op 在一个 struct file_operations 对象中指定文件系统为文件操作提供的函数。这是在 do_dentry_open() 中打开文件时从每个 inode 的 struct inode->i_fop 字段获取的。i_fop 字段通常在 inode 或超级块初始化时设置。

- struct address_space->a_ops 在一个 struct address_space_operations 对象中指定文件系统为地址空间操作提供的函数。与 struct inode->i_op 一样，这通常在 inode 初始化时设置。

<!-- page: 643 -->

- struct super_block->s_op 在一个 struct super_operations 对象中指定文件系统为超级块操作提供的函数。这在超级块初始化时设置。

- struct vm_area_struct->vm_ops 在一个 struct vm_operations_struct 类型中包装的回调中，指定文件系统为 VMA 操作提供的函数，当 VMA 描述的虚拟内存区域被内存映射时。这在 VMA 首次映射时，调用 struct file_operations->mmap 回调时设置。

我们将详细考察与页缓存相关的操作。我们在图 9-1 中考察了 VFS 对象之间的关系。

```text
struct mm_struct
struct task_struct
super_blocks
```

mm

```text
mmap
files
struct files_struct
struct vm_area_struct
struct super_block
fdt
vm_file
s_inodes
```

If mapped

```text
struct file
struct inode
struct fdtable
f_inode
```

fd

```text
f_mapping
i_sb
i_mapping
struct address_space
host
i_pages
struct page
mapping
index = 0
```

### ...

```text
struct page
mapping
```

index = last page

图 9-1：核心虚拟文件系统 (VFS) 对象

![Vector illustrations or tables on PDF page 643](../images/page-0643-vector-snapshot.png)

<!-- page: 644 -->

支撑这一切的是核心的 struct address_space 对象，它定义了一个可映射的页缓存条目，即一个可以存在于页缓存中的对象，通常是一个文件。

struct address_space 的 ‘mapping’ 源自何处？它指向 struct inode->i_data 字段，该字段在 inode_init_always() 中设置，此时 inode 和 mapping 对象的初始化已完成。inode_init_always() 通过 alloc_inode() 调用，而 alloc_inode() 由文件系统在建置 inode 时调用。

## 9.2 简短的插叙：可扩展数组 (xarrays)

页缓存中使用的一种基本数据结构是 xarray（可扩展数组），因此值得详细考察。xarray 的意图是实现一种具有以下特性的数据结构：

- 将系统字大小的索引映射到指针或数值，同时在遍历相邻条目时保持空间和缓存效率。在现代 CPU 的缓存中，访问地址紧邻的前后内存比访问任意指针（例如双向链表中的指针）要容易得多。

- 当添加或删除新元素时，能够高效地扩展和收缩。

- 通过 RCU 机制执行无锁读取。

- 自动对需要它的写操作执行加锁。

- 能够将一组键映射到单个值。

- 允许为元素分配一个 ‘mark’（标记），然后可以单独且高效地迭代这些标记，以实现元素的快速分类。

N O T E 读-创建-更新 (RCU) 是一种锁定机制，它允许用户在不获取锁或执行内存屏障（memory barrier）/原子操作的情况下读取数据。它通过将写入延迟到一个 ‘grace period’（宽限期）来实现这一点，在此期间不能有读取。使用 RCU 可以显著提高以读为主的数据结构的性能。

考虑替代方案——动态数组对于任意键来说空间效率极低；哈希表虽然空间效率高，但缓存性能较差；红黑树也是如此；B 树需要存储键/值对，因此空间效率不高；现有的内核基数树实现在最坏情况下的空间和时间效率都很差（不幸的索引可能导致树深度显著膨胀）。

xarray 可以包含两种类型的数据——指针（必须 4 字节对齐，我们稍后会解释原因）以及可以放入指针中的有符号正数值（即从 0 到 LONG_MAX 的数值，包含两端）。

xarray 由一个轻量级的 struct xarray 对象表示（页缓存中该类型的基本使用者是 struct address_space->i_pages），如清单 9-1 所示。

<!-- page: 645 -->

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
Listing 9-1: include/linux/xarray.h: struct xarray
```

它由一个自旋锁 (xa_lock) 组成，用于那些不能仅通过 RCU 执行的操作；一个标志位 (xa_flags)，可以在此指定 xarray 标志；以及 xarray 树的头部 xa_head。后两个字段是私有的，不打算在 xarray 代码之外使用。

### 通过检查清单 9-2 中显示的 XARRAY_INIT()，我们可以看到新分配的 xarray 对象的样子。

```text
303  #define XARRAY_INIT(name, flags) {                              \
304          .xa_lock = __SPIN_LOCK_UNLOCKED(name.xa_lock),          \
305          .xa_flags = flags,                                      \
306          .xa_head = NULL,                                        \
307  }
Listing 9-2: include/linux/xarray.h: XARRAY_INIT()
```

根据清单 9-1 中的注释，NULL 条目表示数组完全为空，如果数组仅包含索引 0 处的一个条目，则该条目将包含在 xa_head 中。

### xarray 中的元素可以是什么值？这在 `BITS_PER_XA_VALUE` 的注释中有描述，如清单 9-3 所示。

```text
23  /*
24   * The bottom two bits of the entry determine how the XArray interprets
25   * the contents:
```

<!-- page: 646 -->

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
Listing 9-3: include/linux/xarray.h: BITS_PER_XA_VALUE()
```

这解释了为什么 xarray 引用的指针必须是 4 字节对齐的——为了在指针类型的低两位中容纳这些标识符。

这也解释了为什么存储在 xarray 中的整数值必须是小于或等于 `LONG_MAX` 的正值——我们牺牲了一位来标记这些值。

xarray API 的使用者不应遇到内部条目，除非出现 bug，因此只需通过 `xa_is_value()` 关心条目是否为值，如清单 9-4 所示。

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
Listing 9-4: include/linux/xarray.h: xa_is_value()
```

### 然后我们可以通过 `xa_to_value()` 提取值条目，如清单 9-5 所示。

```text
60  /**
```

<!-- page: 647 -->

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
Listing 9-5: include/linux/xarray.h: xa_to_value()
```

### 并且最初通过 `xa_mk_value()` 生成它，如清单 9-6 所示。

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
Listing 9-6: include/linux/xarray.h: xa_mk_value()
```

然而，当然 xarray 的内部实现必须引用内部元素。我们可以通过 `xa_is_internal()` 确定条目是否为内部条目，如清单 9-7 所示。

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
Listing 9-7: include/linux/xarray.h: xa_is_internal()
```

### 并通过 `xa_to_internal()` 提取它，如清单 9-8 所示。

```text
150  /*
```

<!-- page: 648 -->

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
Listing 9-8: include/linux/xarray.h: xa_to_internal()
```

### 最后，这些值可以通过 `xa_mk_internal()` 创建，如清单 9-9 所示。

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
Listing 9-9: include/linux/xarray.h: xa_mk_internal()
```

由于内核指针不会合理地放置在虚拟地址空间的前 4 KiB 或后 4 KiB 中，我们可以使用这些空间来存储特殊值。

我们利用虚拟地址空间最上部的空间来存储错误——这些错误被编码为负整数值，最大为 -4095（即 -MAX_ERRNO）。

这样，通过将负错误值编码为内部条目，错误可以传回给调用者。用户可以通过 `xa_is_err()` 检查这一点，如清单 9-10 所示。

```text
190  /**
191   * xa_is_err() - Report whether an XArray operation returned an error
192   * @entry: Result from calling an XArray function
193   *
194   * If an XArray operation cannot complete an operation, it will return
```

<!-- page: 649 -->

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
Listing 9-10: include/linux/xarray.h: xa_is_err()
```

### 这些错误值可以通过 xa_err() 提取，如清单 9-11 所示。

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
Listing 9-11: include/linux/xarray.h: xa_err()
```

内部条目通常提供指向 struct xa_node 对象的指针，该对象构成树的一部分。xarray 节点由 struct xa_node 类型描述，并通过 xa_is_node() 进行检查，如清单 9-12 所示。

```text
1239 /* Private */
1240 static inline bool xa_is_node(const void *entry)
1241 {
1242          return xa_is_internal(entry) && (unsigned long)entry > 4096;
1243 }
Listing 9-12: include/linux/xarray.h: xa_is_node()
```

### 通过 xa_to_node() 转换为 struct xa_node，如清单 9-13 所示。

<!-- page: 650 -->

```text
1233 /* Private */
1234 static inline struct xa_node *xa_to_node(const void *entry)
1235 {
1236          return (struct xa_node *)((unsigned long)entry - 2);
1237 }
Listing 9-13: include/linux/xarray.h: xa_to_node()
```

并通过 xa_mk_node() 构建，如清单 9-14 所示。

```text
1227 /* Private */
1228 static inline void *xa_mk_node(const struct xa_node *node)
1229 {
1230          return (void *)((unsigned long)node | 2);
1231 }
Listing 9-14: include/linux/xarray.h: xa_mk_node()
```

当内部条目不指向节点或错误时，它利用虚拟地址空间范围的低位部分，成为以下特殊情况之一（如清单 9-3 中的注释所述）：

兄弟条目 0 - 62 – 仅用于高级 xarray API。这表示多个索引跨越 xarray 中的单个条目，该值指示此条目相对于被跨越条目的偏移量。

重试条目 256 – XA_RETRY_ENTRY – 仅用于高级 xarray API。表示另一个线程持有 xa_lock 并且正在更新条目的中途。为了避免获取可能瞬间被释放的引用，请重新开始该操作。

零条目 257 – XA_ZERO_ENTRY – 表示该条目非空，但代表 NULL 值。在正常 API 中（参见下文第 9.2.1 节关于 xarray API 的讨论），这些简单地表示为 NULL 值，然而高级 API 可以直接遇到这些值。

这是一个节点这一事实暗示了 xarray 的内部结构 – 它本质上是一棵基数树（radix tree），尽管经过优化以处理任意地址范围作为其键，改进了之前的内核基数树实现。

我们在清单 9-15 中检查 struct xa_node 数据结构。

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
Listing 9-15: include/linux/xarray.h: struct xa_node
```

每个单独的节点包含 XA_CHUNK_SIZE 个“槽位”（slots），其中包含指针。对于任何非微型嵌入式系统，这将是 26，即 64 个指针（在 x86-64 上为 512 字节）。这些槽位中的每一个都由条目组成，其中一些可能是进一步的节点。

相反，类似于动态数组，当 xarray 空间不足时，其容量会加倍。与动态数组不同，xarray 通过安装新的 struct xa_nodes 来实现这一点（第一次扩展时在 struct xarray->xa_head 中安装一个，并将指向之前头部的节点条目放在第一个槽位中）。

这个父节点被插入到头部，其 shift 增加 XA_CHUNK_SIZE，该值指示每个节点条目跨越的索引范围，例如，shift 为 6 表示槽位条目 1 中的节点偏移量为 26，即 64 个索引，条目 2 偏移 128，依此类推。

在 xarray 树中，每个索引简单地确定为第 i 个叶节点（考虑到跨越多个索引的条目，这些条目在其整个范围内被索引），因此通过上述方式扩展树，我们只增加数组中使用的最大索引。

让我们检查 xarray 中单个值的情况，并向其添加另一个值（以下所有图表使用 * 表示值，N 表示指向节点的指针），如图 9-2 所示。

![Vector illustrations or tables on PDF page 651](../images/page-0651-vector-snapshot.png)

<!-- page: 652 -->

```text
struct xarray
xa_head:  *
struct xarray
xa_head
struct xa_node
shift: 0
```

* *

Figure 9-2: Expanding an xarray From One Element to Two

对于包含一个或没有元素的 xarray，不需要分配额外的内存，而是可以将值简单地放置在 struct xarray->xa_head 字段中。

现在让我们检查一旦填充了整个节点的 XA_CHUNK_SIZE 个槽位条目，然后通过单个值进行扩展时的情况，如图 9-3 所示。

![Vector illustrations or tables on PDF page 652](../images/page-0652-vector-snapshot.png)

<!-- page: 653 -->

```text
struct xarray
xa_head
struct xa_node
shift: 0
*  *
...
*
struct xarray
xa_head
struct xa_node
shift: 6
```

N N

```text
struct xa_node
struct xa_node
shift: 0
offset: 0
shift: 0
offset: 1
*  *
...
*
```

*

Figure 9-3: Expanding an xarray of XA_CHUNK_SIZE Elements By 1

我们通过保留现有的 struct xa_node 并在新的 struct xa_node 的条目中引用它，同时将该新 struct xa_node 的 shift 分配为 XA_CHUNK_SHIFT（在此我们取为 6，表示 26 个 XA_CHUNK_SIZE，即 64），从而执行扩展 xarray 所需的最小工作量。

因此，这表明最顶层 struct xa_node 中的所有条目都偏移 XA_CHUNK_SIZE 乘以数组内的索引。我们将此封装在我们分配并分配给最顶层 struct xa_node 数组中第二个条目的新 struct xa_node 对象中，这添加了第 65 个条目。该节点的 offset 为 1，父节点的 shift 和叶节点的 offset 的组合告诉我们数组中每个值的位置。

下一次扩展将在最顶层 struct xa_node 变满时发生。由于每个节点包含 XA_CHUNK_SIZE 个条目，而顶层节点存储 XA_CHUNK_SIZE 个指向叶节点的引用，每个叶节点包含 XA_CHUNK_SIZE 个值，因此我们可以存储 XA_CHUNK_SIZE2 个条目，或者在 XA_CHUNK_SIZE 为 64 时为 4,096 个，这意味着我们在达到此点后必须扩展 xarray，如图 9-4 所示。

![Vector illustrations or tables on PDF page 653](../images/page-0653-vector-snapshot.png)

<!-- page: 654 -->

```text
struct xarray
xa_head
struct xa_node
shift: 6
N  N
...
N
struct xa_node
struct xa_node
shift: 0
offset: 0
shift: 0
offset: 63
...
*  *
...
*
*  *
...
*
struct xarray
xa_head
struct xa_node
shift: 12
```

N N

```text
struct xa_node
struct xa_node
shift: 6
offset: 0
shift: 6
offset: 1
N  N
...
N
```

N

```text
struct xa_node
```

### (existing children as shown above)

```text
shift: 0
offset: 0
```

*

### 图 9-4：将包含 XA_CHUNK_SIZE2+1 个元素的 xarray 扩展 1 个元素

![Vector illustrations or tables on PDF page 654](../images/page-0654-vector-snapshot.png)

<!-- page: 655 -->

再次说明，顶层的过程非常简单——我们分配一个新的 struct xa_node，将其放置在头部位置，紧接在 struct xarray 之下，并将之前的节点分配为新数组的第一个元素。

扩展过程稍微复杂一些，因为我们需要分配两个节点而不是一个，以便在正确的移位级别添加一个新的值条目。

N O T E 如果添加的条目跳过了索引（例如，大小为 1 的 xarray，在索引 4097 处插入一个条目），则会添加空条目以填充 xarray，从而容纳新插入的条目。

到目前为止，我们检查的仅存在于叶节点（即移位为 0 时）的值条目。实际上，可以在更高的移位级别维护跨越多个索引的条目，例如表示更高阶的页簇（一个 order-1 页簇跨越 2 个子页，一个 order-2 页簇跨越 4 个子页，等等，详见第 ?? 节和第 ?? 节）。

为了容纳这种高阶值条目，对于 xarray 扩展过程中自然产生的移位级别以外的情况，存储这些值的过程是找到小于或等于跨越索引数的最高移位级别，并使用紧邻其后的“兄弟”条目来扩展占用范围。

例如，如果我想要跨越 29 个索引，该条目可以放置在移位为 6 的节点中（其中每个条目跨越 64 个索引），随后跟随 7 个兄弟条目（因此跨越 64×8 即 512 个索引，满足要求）。

我们上面提到了 XA_CHUNK_SIZE，让我们查看清单 9-16 中的定义。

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
Listing 9-16: include/linux/xarray.h: XA_CHUNK_SIZE
```

将元数据与 xarray 条目关联起来非常有用，因此我们通过使用与每个节点关联的标签（tags）和标记（marks）来实现这一点，最多支持 XA_MAX_MARKS（3）个，并且

<!-- page: 656 -->

使用标签和标记字段中的每一位来标记包含在此节点中的条目块中的条目。

这些存储在一个联合体（union）中，因此是互斥的——两者的区别在于，标记会向上通过树传播，这使得更高效地搜索被标记的条目变得更容易，而标签则不会。

拥有这种功能非常有用，因为在遍历大型 xarray 时，区分不同的元素很有用，例如，我们可以通过标记或标签来指示，从而仅搜索特定类型的条目。

页缓存机制广泛使用此功能来标记脏页/回写页簇，您将在本章后面观察到这一点。

### 9.2.1 API

xarray 实现提供了两个独立的 API——“常规”API 和“高级”API。前者自动处理锁定，并提供一个相对简单的接口；后者提供更大的灵活性，但要求用户根据需要正确执行锁定。

我们不会深入检查代码，但作为开胃菜，让我们查看常规 API 中的一个基本函数 xa_store()，如清单 9-17 所示。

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

```text
1585          return curr;
1586 }
Listing 9-17: lib/xarray.c: xa_store()
```

这将条目 entry 存储在 struct xarray xa 的索引 index 处。如您所见，struct xarray->xa_lock 在这里代表用户被获取。

### 主要工作由 __xa_store() 完成（省略了超出范围的条目释放跟踪逻辑），如清单 9-18 所示。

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
Listing 9-18: lib/xarray.c: __xa_store()
```

该函数通过 xa_is_advanced() 断言该条目不包含任何高级 API 实体，例如 XA_RETRY_ENTRY 或兄弟条目，因为基本 API 调用不适合此类操作。

其余逻辑依赖于一个高级 API 特性，该特性在此处内部使用。高级 API 特性通常使用一个状态迭代器变量

<!-- page: 658 -->

### 类型为 struct xa_state，该变量贯穿函数调用。我们在清单 9-19 中检查此对象。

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
Listing 9-19: include/linux/xarray.h: struct xa_state
```

此对象用于遍历以及更新 xarray 元素。它维护关于我们正在交互的条目的状态，例如正在搜索或新插入的条目。

### 检查每个字段，省略填充和超出范围的 LRU 字段：

### - xa – 我们正在交互的 struct xarray 对象。

- xa_index – 我们在 xarray 中感兴趣的索引。xarray 中的条目从零开始，条目的索引由它是第 i 个叶节点决定，对于跨越索引范围的条目，相应地进行偏移。

- xa_shift – 指示该条目将被放置的级别。这仅对跨越多个索引的条目相关，普通的单索引条目的 xa_shift 为零。

<!-- page: 659 -->

### - xa_sibs – 该条目所需的兄弟条目数量。

### - xa_offset – 该条目在给定节点内的偏移量。

### - xa_node – 条目所在的节点。

### - xa_alloc – 指向新分配的内存的指针，用于执行此操作。

- xa_update – 一个可选的 xa_update_node_t 回调函数，由用户通过高级 API 提供，每当包含此条目的 struct xa_node 节点中的 count 或 nr_values 被更新时调用。

### struct xa_state 对象通常通过 XA_STATE() 宏进行初始化，如清单 9-20 所示。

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
Listing 9-20: include/linux/xarray.h: XA_STATE()
```

### 进而调用 __XA_STATE() 宏来实际分配字段值，如清单 9-21 所示。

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
Listing 9-21: include/linux/xarray.h: __XA_STATE()
```

对于跨越多个索引的条目情况，可以直接使用 __XA_STATE() 宏，否则使用 XA_STATE() 就足够了。

此外，对于希望操作跨越多个索引的条目的用户，有一个便捷的宏 XA_STATE_ORDER() 用于配置 struct xa_state 对象，如清单 9-22 所示。

<!-- page: 660 -->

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
Listing 9-22: include/linux/xarray.h: XA_STATE_ORDER()
```

这在理解跨越一系列索引的条目时实际上非常有用——order 指示了要跨越的索引数量（即 2 的幂次方，因为主要用例再次是页缓存，而页缓存可以由高阶页簇组成，因此使用这一术语是有帮助的）。

它对齐条目的索引，确定能够容纳它的下一个最低移位值（减去 order 除以块大小后的余数），并计算兄弟节点数量为该字节偏移量减一。

请注意，某些 xa_node 值具有特定含义：

- XA_ERROR() – 指示发生了错误，这与通过 xa_is_err() 检查的条目报告的错误相同（如清单 9-10 中所述）。

- XAS_BOUNDS – 指示当前迭代已超出任何节点中当前可用索引的末尾。

- XAS_RESTART – 指示迭代器不处于正确的遍历状态，必须重新开始。这是初始默认值。

### 9.2.2 其余部分

我们已经以 xa_store() 为例，探讨了 xarray API 的实现方式，并通过 xarray 遍历检查了所使用的核心数据结构。

如果我们深入挖掘该 API，这将需要整整一章篇幅的探索。自然，随着我们继续探索页缓存，我们将遇到 xarray 操作，因为这些操作被广泛使用，从中我们可以获得关于 API 使用方式的见解，尤其是高级 API。

<!-- page: 661 -->

此外，xarray 的文档也非常详尽。从广义上讲，基本 API 中的简单操作包括：从 xarray 加载条目的 xa_load()，将条目存储到 xarray 中的 xa_store()，从 xarray 中擦除条目的 xa_erase()，以及在 xarray 中查找条目的 xa_find()。

## 9.3 从文件读取

### 我们在清单 9-23 中考察了一个使用 C 语言从文件无缓冲读取到缓冲区中的示例。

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

Listing 9-23: 示例文件读取操作

这使用 read() 从文件描述符读取数据到缓冲区（常用的替代方案 fread() 执行相同的功能，只是内部有缓冲，并且存在其他语义差异）。

这会调用 read() 系统调用，进而调用 ksys_read() 函数。这为打开的文件描述符获取一个 struct fd 对象（包含标志和指向描述此打开文件的 struct file 对象的引用），如有必要通过 fdget_pos() 增加引用计数，调用 vfs_read() 执行读取，然后在必要时通过 fdput_pos() 减少引用计数。

**注** struct file 对象跟踪文件内的当前位置。鉴于多个线程可能同时访问此文件，这引发了关于多个相互重叠的读/写操作之间可能存在冲突的问题。幸运的是，自 Linux 3.14 起，这个问题通过一个锁得到了解答——如果文件被多个线程打开，则会自动为常规文件和目录设置 FMODE_ATOMIC_POS 模式。在这种情况下，struct file->f_pos_lock 会在 fdget_pos() 时自动获取，并在 fdput_pos() 时释放。这在 POSIX.1-2008/SUSv4 第 XSI 2.9.7 节（“线程与常规文件操作的交互”）中有规定，详见 read() 手册页条目的“bugs”部分。

<!-- page: 663 -->

这正是 VFS 灵活实现发挥作用的地方——vfs_read() 会调用 struct file->f_op->read() 函数（struct file_operations f_op 对象中由文件系统指定的字段）（如果提供了该函数），或者如果指定了 read_iter()，则调用 new_sync_read() 来调用它。

read_iter 文件操作执行相同的任务，只是使用 struct iov_iter 迭代器对象来执行该任务。这种方法抽象了多种不同类型 I/O 实体（管道、iovec 对象和用户态缓冲区等）上的 I/O 操作。我们将仅关注用户缓冲区的情况。

我们在清单 9-24 中考察 new_sync_read()。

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
Listing 9-24: fs/read_write.c: new_sync_read()
```

这首先通过 init_sync_kiocb() 初始化 struct kiocb 内核 I/O 控制块对象，将其 ki_filp 字段设置为 struct file 对象 filp，将其 ki_flags 字段设置为 struct file->f_iocb_flags，将 ki_ioprio 字段设置为当前任务的 I/O 优先级（超出本书范围），并将其 ki_pos 字段设置为当前文件位置。所有其他字段均被清零。

“I/O 控制块”对象 kiocb 充当贯穿 I/O 操作的状态，由于操作是同步的，该状态在栈上维护。struct file->f_iocb_flags 字段是在 do_dentry_open() 中通过 iocb_flags() 辅助函数在文件打开时确定的，如清单 9-25 所示。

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

```text
3391          if (file->f_flags & O_DSYNC)
3392                  res |= IOCB_DSYNC;
3393          if (file->f_flags & __O_SYNC)
3394                  res |= IOCB_SYNC;
3395          return res;
3396 }
Listing 9-25: include/linux/fs.h: iocb_flags()
```

有关这些标志的更多详细信息，请参阅 open 的手册页，请注意 __O_SYNC 并不直接由用户指定，而是意味着已指定了 O_SYNC。

在 kiocb 初始化后，通过 iov_iter_ubuf() 为读取用户缓冲区设置 struct iov_iter 对象，然后在检查错误条件并在相关时重置 ppos 文件位置之前，调用 call_read_iter() 以执行实际的读取。

### 我们在清单 9-26 中检查 call_read_iter()。

```text
2178 static inline ssize_t call_read_iter(struct file *file, struct kiocb *kio,
2179                                       struct iov_iter *iter)
2180 {
2181          return file->f_op->read_iter(kio, iter);
2182 }
Listing 9-26: include/linux/fs.h: call_read_iter()
```

这简单地调用了 struct file->f_op->read_iter() 函数（这是 struct file_operations f_op 字段中由文件系统指定的字段）。

每个文件系统在此处指定其自己的函数，尽管大多数最终都会调用内核内部函数以实现核心功能。让我们看一个具体的例子，即 ext4 文件系统的实现 ext4_file_read_iter()，它指定在 ext4_file_operations 中（省略了范围外的直接 I/O 和 DAX 逻辑），如清单 9-27 所示。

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
Listing 9-27: fs/ext4/file.c: ext4_file_read_iter()
```

<!-- page: 665 -->

除了某些 ext4 特定的处理和无操作（no-op）情况外，这仅仅是将操作转发给 generic_file_read_iter()，该函数在 mm/filemap.c 文件中实现。

在检查文件系统特定的逻辑时，你会很快注意到所有路径都倾向于回到 mm/filemap.c 中的函数——该文件提供了本质上作为内核用于页缓存操作的库函数。

### 我们在清单 9-28 中检查 generic_file_read_iter()（省略了范围外的直接 I/O 逻辑）。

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
Listing 9-28: mm/filemap.c: generic_file_read_iter()
```

这再次执行空迭代器无操作检查，然后简单地将繁重的工作委托给 filemap_read()。总结一下，从 read() 调用到内核实际从页缓存读取数据的典型路径如清单 9-29 所示。

<!-- page: 666 -->

```text
read() syscall
ksys_read()
vfs_read()
new_sync_read()
call_read_iter()
generic_file_read_iter()
filemap_read()
```

图 9-5: filemap_read() 页缓存检索

### 我们在清单 9-29 中检查 filemap_read()（省略了范围外的 io_uring 特定逻辑和 dcache 刷新逻辑）。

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

![Vector illustrations or tables on PDF page 666](../images/page-0666-vector-snapshot.png)

<!-- page: 667 -->

```text
2641                  return 0;
2642
2643          iov_iter_truncate(iter, inode->i_sb->s_maxbytes);
2644          folio_batch_init(&fbatch);
Listing 9-29: mm/filemap.c: filemap_read() Initialisation
```

我们首先执行几项健全性检查——struct kiocb->ki_pos 字段指示文件内的当前偏移量，我们检查以确保该值不超过 struct inode->i_sb->s_maxbytes（即 struct super_block->s_maxbytes）的值，该值指示挂载的文件系统允许的最大文件大小，并再次检查以确保迭代器不为空。

然后，我们通过 iov_iter_truncate() 将写入的目标缓冲区大小限制为该最大文件大小（这通常是一个非常大的值，例如，我的 ext4 系统限制为 16 TiB）。

我们在 struct folio_batch 批次中处理页缓存中的页簇，使用 fbatch 变量，并通过 folio_batch_init() 对其进行初始化。

接下来，我们开始一个循环，同步地每次检索一批大小为 PAGEVEC_SIZE 的页簇（标准的页簇批次大小，有关页簇批次的一般信息，请参阅第 11.7 节），如清单 9-30 所示。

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
Listing 9-30: mm/filemap.c: filemap_read() page retrieval (Start of Loop)
```

我们首先通过 cond_resched() 有条件地允许在每个循环中重新调度进程，这仅适用于缺乏完全抢占的内核。

如果 struct kiocb 对象中由 ki_pos 字段指定的位置等于或超过由 i_size_read() 确定的 inode 指示的文件大小（对于 64 位系统，这正好等于 struct inode->i_size），则我们已完成并退出循环。

接下来，我们通过 filemap_get_pages() 从页缓存中检索页簇，该函数传递 struct kiocb 和 struct iov_iter 指针，以指示应将哪些页缓存页簇放入 struct folio_batch fbatch 对象中。

我们在下面的第 9.5 节中详细检查 filemap_get_pages()。调用此函数是 filemap_read() 的核心，因为它实际上执行了页缓存查找。

重要的是，每个由此返回的页簇的引用计数都会增加，从而在操作期间将它们固定在内存中。

<!-- page: 668 -->

在检索页簇后，我们在将数据复制到目标缓冲区之前执行一些后处理，然后再次循环以检索下一批数据，如清单 9-31 所示。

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
Listing 9-31: mm/filemap.c: filemap_read() Post-Processing
```

我们检查存储在 struct kiocb->ki_pos 中的新更新的文件位置是否等于或超过当前文件大小（可能由另一个线程扩展），仅在检索页簇之后进行此检查，以确保我们复制的内容实际上位于我们正在读取的文件内（如注释所述）。如果不是，我们跳转到 put_folios 标签，并立即退出循环。

我们将操作的终止偏移量确定为 inode 指定的文件大小（isize）与文件内偏移量（struct kiocb->ki_pos）和待处理剩余字节数（struct iov_iter->count）之和的最小值，这指示了此次读取的排他上界。

接下来，我们通过 folio_mark_accessed() 确定是否将第一个页簇标记为已访问（有关此操作的更多详细信息，请参阅第 11.2 节）——我们将页簇标记为已访问，以向内存回收指示该页簇最近已被使用，因此其回收优先级应较低。

为什么我们有时不对批次中的第一个页簇执行此操作？这是因为顺序读取可能在同一个页簇内开始和停止——请记住，文件内的偏移量以字节粒度指定，然而页簇至少以基础页粒度存在。

<!-- page: 669 -->

因此，理论上我们可能从同一页簇中读取字节 0 到 100，然后字节 101 到 200，然后字节 201 到 300，依此类推，因此该页簇实际上只被需求一次，所以反复标记页簇为已访问将是不准确的。

当我们读取文件时，我们在 struct file_ra_state 对象的 prev_pos 字段中跟踪最后请求的数据块的排他边界。该对象（存储在变量 ra 中）存储文件的预读状态，并源自 struct file->f_ra 字段。我们在第 9.7 节中详细讨论预读，但在此处只需注意 prev_pos 字段存储于此即可。

我们通过 pos_same_folio() 确定当前文件内偏移量（struct kiocb->ki_pos）和已知的最后位置是否指向同一个第一个页簇，如清单 9-32 所示。

```text
2606 static inline bool pos_same_folio(loff_t pos1, loff_t pos2, struct folio *
folio)
2607 {
2608          unsigned int shift = folio_shift(folio);
2609
2610          return (pos1 >> shift == pos2 >> shift);
2611 }
Listing 9-32: mm/filemap.c: pos_same_folio()
```

这简单地通过 folio_shift() 确定构成页簇大小的移位量（即位数），并相应地偏移每个字节位置，然后进行比较。

完成此检查后，我们可以继续将页缓存中的页簇复制到迭代器中，如清单 9-33 所示。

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

```text
2715                          ra->prev_pos = iocb->ki_pos;
2716
2717                          if (copied < bytes) {
2718                                  error = -EFAULT;
2719                                  break;
2720                            }
2721                    }
Listing 9-33: mm/filemap.c: filemap_read() Folio Copying
```

我们遍历通过 filemap_get_pages() 获取的每个页缓存页簇（使用 folio_batch_count() 进行计数），并逐个进行处理。

我们确定页簇的大小 fsize（使用 folio_size()），页簇内的偏移量 offset（通过与页簇大小进行掩码操作得出），以及要从页簇中读取的字节数 bytes，后者等于页簇大小减去 offset，或者，如果读取范围在页簇结束前停止，则等于直到最终偏移量的字节数。

如果由于某种原因，该页簇在文件中的起始偏移量（由 folio_pos() 确定）超过了正在读取的范围的排他性结束边界 end_offset，我们将中止操作。

对于除第一个页簇之外的所有页簇（第一个页簇如上所述有特殊处理），通过 folio_mark_accessed() 将页簇标记为已访问。这对内存回收目的很重要——通过从文件读取，其关联的页缓存页簇已被访问，因此应在内存回收中降低优先级。有关此功能的更多详细信息，请参阅第 11.2 节。

实际的复制操作通过 copy_folio_to_iter() 执行。如果未能复制所有字节，这意味着发生了不可恢复的缺页异常（例如，缓冲区的一部分未映射或为只读），我们将 EFAULT 错误代码存储在 error 中，并退出复制循环。

有趣的是，在返回时，如果已复制了一些字节，我们会忽略错误消息，并简单地返回已复制的字节数，这意味着如果用户例如 mmap() 了一个区域，但试图向该区域复制比已映射更多的字节（且其后没有立即跟随的映射），则不会返回错误。

在检查此错误状态之前，我们更新 struct kiocb->ki_pos 字段以更新位置，并且重要的是更新 struct file_ra_state->prev_pos 字段以指示已成功读取的数据量。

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

```text
2731 }
Listing 9-34: mm/filemap.c: filemap_read() folio cleanup (End of Loop)
```

最后，在循环内，我们递减每个由 filemap_get_pages() 增加引用计数的返回页簇的引用计数，并通过 folio_batch_init() 重置页簇批次 fbatch，为下一次迭代做好准备。

do/while 循环的终止条件包括：迭代完成（即 iov_iter_count() 返回零）、struct kiocb->ki_pos 偏移计数器等于或超过文件大小，或者发生了错误。

在返回之前，该函数调用 file_accessed()，通过 touch_atime() 函数更新文件的访问时间（即 atime）。

**注意** 通常，现代文件系统以 relatime 选项挂载，以防止在每次访问时更新文件元数据，因为这会产生极其不必要的 I/O。在此模式下，如果自上次更新以来文件或其元数据已更新，或者上次访问是在一天之前，则会更新访问时间（touch_atime() 调用 atime_needs_update()，后者进而调用 relatime_need_update() 来执行此检查）。

这里缺失的关键代码部分是 filemap_get_pages() 的实现，但我们将把对此的讨论推迟到下面的第 9.5 节，而是查看访问页缓存条目的另一种最常见方式，即文件支持的缺页异常。

## 9.4 基于文件的读缺页异常

如果通过 mmap() 将文件映射到内存中，那么从页缓存中查找其内容发生在缺页异常发生时。这是用户空间（user space）应用程序访问文件数据的另一种方式（在这种情况下，是在缺页异常发生时按需访问），因此我们在此详细探讨它。

我们在第 6.2 节中探讨了此情况下缺页异常逻辑的工作方式（特别是参见图 6-3，以及第 6.8 节中关于基于文件的缺页异常的专门讨论），并指出繁重的工作是在 __do_fault() 中完成的（参见清单 6-32）。

我们不会重复该清单，相反，由于这是在 VMA 级别发生的一项操作，我们观察到缺页异常处理被委托给文件系统定义的 struct vm_area_struct->vm_ops->fault() 函数（即 struct vm_operations_struct->fault()）。

再次以 ext4 作为我们的示例文件系统，我们看到 ext4_file_vm_ops->fault 函数将该操作转发给 filemap_fault()。这是内核为基于文件的缺页异常提供的关键“库函数”（本质上），因此许多文件系统只是完全将该操作委托给它。

此操作与上述第 9.3 节中讨论的读操作之间的一个关键区别在于，缺页异常是基于单个页簇发生的，而不是基于批量发生的。在某些方面，这简化了问题，然而我们也需要

![Vector illustrations or tables on PDF page 671](../images/page-0671-vector-snapshot.png)

<!-- page: 672 -->

考虑到页簇被缺页异常填充到的 VMA 的属性。

缺页异常处理的细微差别（每次一个页簇，必须位于缺页异常逻辑中并与缺页异常 API 交互，例如与 struct vm_fault 状态对象交互，VMA 粒度而非文件粒度等）意味着在读取和缺页异常之间共享的逻辑必然需要得到一定程度的重复。

因此，我们将在此处以及下文关于访问页缓存条目的讨论（第 9.5 节）中踏过相似的地基，后者执行与 read() 方法（在上述第 9.3 节中）相似的步骤，然而我们将详细探讨每个步骤中存在的细微差别。

由于该函数相当复杂，让我们退后一步，在深入该函数细节之前，先在图 9-6 中以图形方式检查该函数。

![Vector illustrations or tables on PDF page 672](../images/page-0672-vector-snapshot.png)

<!-- page: 673 -->

no

Valid index? SIGBUS yes

Read folio from page cache

```text
via filemap_get_folio()
```

In page cache?

no yes

```text
do_sync_mmap_readahead()                                      do_async_mmap_readahead()
retry_find
```

To post-processing

Acquire invalidate lock via

```text
filemap_invalidate_lock_shared()
```

from Figures in Figure 9-7

9-7, 9-8

Create/get folio from

```text
__filemap_get_folio()
```

yes

Success?

no yes

```text
Dropped mmap_lock?              VM_FAULT_RETRY
```

no

```text
VM_FAULT_OOM
```

Figure 9-6: filemap_fault() Page Cache Retrieval

我们首先检查以确保对文件的索引是有效的，如果不是，我们简单地发送一个 SIGBUS 信号给进程。

N O T E SIGBUS 和 SIGSEGV 信号之间的区别并不总是完全清晰。两者之间的界限相当模糊（两者都意味着无效的内存访问），然而广义上讲：

- 当对有效地址发生无效访问时，会产生 SIGSEGV，例如访问未映射的内存，或访问没有权限的内存（例如写入只读映射）。
- 当访问无效地址时（无论访问本身是否有效），会产生 SIGBUS，例如在不支持非对齐访问的体系结构上访问非对齐地址，或者，相关地，访问文件映射中未被文件支持的部分。

![Vector illustrations or tables on PDF page 673](../images/page-0673-vector-snapshot.png)

<!-- page: 674 -->

这可以通过 mmap() 一个大于文件大小的文件并访问文件末尾之后的页来轻松触发（包含文件部分的页将为未映射部分返回零）。范围外的访问可以在图 9-6 和图 9-7 中观察到（这些情况是由于 struct folio->index 被判定为无效而产生的）。此外，在尝试读取文件时发生的错误（例如，访问遇到连接问题的网络文件系统上的文件）会导致产生 SIGBUS，如图 9-8 所示。

如果索引有效，我们调用 filemap_get_folio() 以查看页簇是否已存在于页缓存中。如果是，这是一个次要缺页异常（稍后会有更多介绍），我们简单地通过 do_async_mmap_readahead() 启动任何所需的异步预读（有关预读的详细说明，请参见下文第 9.7 节），然后进入后处理阶段。

否则，这是一个主要缺页异常，因此我们必须尝试通过 do_sync_mmap_readahead() 进行阻塞预读，然后查看我们是否可以通过 __filemap_get_folio() 读回我们刚刚读取的页簇（或者如果预读失败，则分配一个页簇以填充磁盘数据）。

请注意，我们在此期间通过 filemap_invalidate_lock_shared() 获取无效化锁（invalidate lock），以保护免受竞争的页簇截断和无效化的影响，更多细节将在代码的详细检查中介绍。

如果我们在这一点上失败，我们就内存不足，因此，取决于我们是否释放了 struct mm_struct->mmap_lock，如果我们释放了，则使用 VM_FAULT_RETRY 解决缺页异常（以便简单地重新获取它并再次尝试，如果尚未重试过一次），或者使用 VM_FAULT_OOM 来指示内存不足条件。

如果我们在该函数的这部分成功，我们进入后处理阶段，如图 9-7 所示。

![Vector illustrations or tables on PDF page 674](../images/page-0674-vector-snapshot.png)

<!-- page: 675 -->

From Figure 9-6

Lock folio via

```text
lock_folio_maybe_drop_mmap()
```

yes

Truncated? Go to retry_find in Figure 9-6 no no no

Up to date? Invalidate locked?

yes yes

```text
Go to page_not_uptodate
```

no

```text
SIGBUS
```

in Figure 9-8 Index still valid?

yes

Fault complete, set

```text
VM_FAULT_LOCKED flag
```

Figure 9-7: filemap_fault() Post-Processing

在这里，我们必须锁定页簇以确保它是稳定的，并且没有正在进行更新或截断。由于这些操作可能需要一段时间才能完成，如果 struct mm_struct->mmap_lock 锁存在竞争，我们将释放该锁 – 此过程由 lock_folio_maybe_drop_mmap() 执行。

在我们获取锁之后，我们现在必须查看在此期间我们下方是否发生了变化 – 如果发生了变化，我们通过 retry_find 标签重试页簇查找（如果尚未持有无效化锁，则获取无效化锁）。

有一个特定的边缘情况 – 页簇不是“最新的”（up to date），即尚未从磁盘完全检索。这可能是由于预读未能检索数据，或者发生了错误。我们在 page_not_uptodate 处解决此问题，如下文图 9-8 所述。

如果该页簇在文件中的索引无效（即已经发生截断并且我们已经将其考虑在内，但只是发现我们的索引超出了文件末尾），我们向进程发送 SIGBUS 信号。

最后，如果一切正常，我们完成操作，通过 VM_FAULT_LOCKED 指示页簇已锁定。

我们在图 9-8 中检查页簇不是最新的情况，从 filemap_fault() 中的 page_not_uptodate 标签开始。

![Vector illustrations or tables on PDF page 675](../images/page-0675-vector-snapshot.png)

<!-- page: 676 -->

From Figure 9-7

Read folio from disk

```text
via filemap_read_folio()
```

yes

```text
VM_FAULT_RETRY
Dropped mmap_lock?
```

no yes

```text
SIGBUS
```

Error?

no

Go to retry_find in Figure 9-6

Figure 9-8: filemap_fault() Page Not Up To Date Handling

这相对直接——我们尝试通过 filemap_read_folio() 显式读取页簇。无论是否发生错误，如果我们释放了 struct mm_struct->mmap_lock，我们就指示该缺页异常应通过 VM_FAULT_RETRY 重试（释放此锁可能意味着该映射甚至现在都不再有效）。

如果我们没有释放锁，我们检查是否出现了错误——如果是，则向进程发送 SIGBUS 信号；否则，如果一切正常且已获取到页簇，我们跳转到图 9-6 中描述的 retry_find 标签。

现在我们已经简要考察了该函数，让我们逐行详细考察 filemap_fault()，其初始部分如清单 9-35 所示。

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

![Vector illustrations or tables on PDF page 676](../images/page-0676-vector-snapshot.png)

<!-- page: 677 -->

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
Listing 9-35: mm/filemap.c: filemap_fault() Initialisation
```

我们首先初始化变量，回顾第 6.2 节可知，struct vm_fault 对象在缺页处理过程中传递缺页状态，并且我们返回一个 vm_fault_t 值以指示缺页处理的结果。

我们通过将文件的大小（由其 struct inode 指示，通过 i_size_read() 获取）向上取整到系统 PAGE_SIZE，来确定文件后备映射中可引用的最大排他索引 max_idx。

如果文件中的页偏移（struct vm_fault->pgoff）等于或超过此值，则缺页超出了文件末尾，我们必须返回 SIGBUS 错误，通过返回 VM_FAULT_SIGBUS 来指示。

### 接下来，我们尝试从页缓存中检索页簇，如清单 9-36 所示。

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
Listing 9-36: mm/filemap.c: filemap_fault() Page Cache Retrieval
```

我们尝试使用 filemap_get_folio()（在下文第 9.5 节中描述）从页缓存中检索页簇，并根据我们是否成功从页缓存中检索到页簇来决定下一步操作。

当进程访问当前完全不在内存中的数据映射内存时，会发生“主要”缺页异常，即当前不存在于页缓存中的文件后备内存，或需要换入的匿名内存。在这两种情况下，主要缺页异常都涉及 I/O。

另一方面，“次要”缺页异常是指进程访问存在于 RAM 中但尚未映射的内存时发生的缺页异常（即新的匿名或 shmem 页私有页簇，或现有的页缓存页簇）。

我们可以在这里看到这一机制的实际运作，如果页簇不存在于页缓存中，我们通过增加 PGMAJFAULT 事件类型的统计来标记这一点（次要缺页异常可以通过 PGFAULT 事件的计数减去 PGMAJFAULT 事件的计数来确定）。

<!-- page: 679 -->

**注意** 整个系统的总缺页异常次数可以通过 /proc/vmstat 中的 pgfault 和 pgmajfault 条目确定，它们分别输出 PGFAULT 和 PGMAJFAULT 的统计信息。请注意，这些内存管理级别的主要缺页异常计数器并不是唯一测量主要和次要缺页异常的计数器，例如每个 struct task_struct 都维护 min_flt 和 maj_flt 统计信息，可通过 /proc/$pid/stat（或更方便地通过 ps 命令）、getrusage() 等访问。此外，perf 工具也会记录统计信息。这些值不会与系统范围的统计信息完全一致，因为这些是由 mm_account_fault() 记录的，例如，一个必须重试的次要缺页异常（由 FAULT_FLAG_TRIED 标志指示）被视为主要缺页异常。有关缺页异常处理整体的更多细节，请参阅第 6.2 节。

较简单的情况是页簇存在于页缓存中——我们不需要做任何进一步的操作来支撑该内存。然而，我们必须考虑几个因素。

首先，如果该缺页异常刚刚没有重试（由 FAULT_FLAG_TRIED 标志指示），我们尝试通过 do_async_mmap_readahead() 执行异步预读。

我们测试此标志，因为当之前尝试处理此缺页异常时释放了 struct mm_struct->mmap_lock，FAULT_FLAG_TRIED 会被设置。如果已经释放了锁，它已经执行了此步骤，因此我们将重复工作。

在 do_async_mmap_readahead() 中执行的异步预读（asynchronous readahead）会尝试将我们预期用户即将访问的数据异步地、自然地读入页缓存。我们将在第 9.7 节中详细介绍其工作原理。

接下来，我们测试该页簇是否不是最新的，即未设置 PG_uptodate 标志。当从磁盘读取数据并将该页簇填充完毕后，会设置此标志。然而，由于该页簇已经存在于页缓存中，出现这种情况的唯一原因可能是正在发生失效操作（例如，缓存页不再代表文件内容且必须更新），因为我们尚未锁定该页簇。

在这种情况下，我们通过 filemap_invalidate_lock_shared() 获取 struct address_space->invalidate_lock，以与其他失效操作以及可能与失效操作产生竞争的操作进行同步。我们将 mapping_locked 设置为 true，以便知道稍后需要释放该锁。

如果在页缓存中未能找到页簇，我们会更新统计信息以记录这一事实（并相应地将返回值设置为 VM_FAULT_MAJOR），然后直接执行同步预读（synchronous readahead）以填充页缓存，通过 do_sync_mmap_readahead() 实现（有关此处发生情况的详细信息，请参阅第 9.7 节）。

**注意** 请注意，此预读实际上可能仍未能从磁盘检索到页簇。例如，如果用户通过 madvise() 并设置 MADV_RANDOM 标志来指定某内存区域为随机访问内存，这将导致预读中止。我们将在下文看到在这种情况下如何检索数据。

<!-- page: 680 -->

此函数以及上述讨论的异步预读都返回一个 struct file 对象，即 fpin。这个值代表什么？

执行 I/O 是一个耗时操作，因此我们倾向于不在整个过程中持有 struct mm_struct->mmap_lock 信号量，因为这可能导致竞争，当另一个线程需要获取写锁时（此锁是一个读写信号量，因此读操作可以同时进行，但写操作是排他的）。

如果我们这样做，就必须维护文件的引用计数，以确保在 mmap_lock 被释放期间文件不会从我们脚下消失。因此，每个可能释放此锁的函数都接受并返回一个 fpin 参数。

检查输入的 fpin 以查看文件是否已被固定（pin）（意味着锁已释放），如果没有，则调用 get_file()，该函数在返回文件对象之前会递增 struct file->f_count 引用计数，该文件对象被赋值给局部变量 fpin。

一旦同步预读完成，如果我们之前尚未获取 struct address_space->invalidate_lock，则通过 filemap_invalidate_lock_shared() 获取它，并再次标记 mapping_locked 以指示我们已获取该锁。

我们这样做，是因为我们即将调用 __filemap_get_folio() 并设置 FGP_CREAT 标志，这表明我们将创建一个新页簇以从磁盘填充数据，并且必须确保页簇的创建和失效之间不存在竞争。

**注意** 我们将在下文第 9.5 节中更详细地介绍此逻辑，但请注意，如果 __filemap_get_folio() 通过 filemap_alloc_folio() 分配一个新页簇并通过 filemap_add_folio() 将其添加到页缓存中，这将导致该页簇上只有一个引用计数。因此，如果后续逻辑确定该页簇无法满足缺页异常（例如，如果文件截断与缺页异常发生竞争），它将在清理过程中调用 folio_put()，从而导致该页簇被释放。

我们很可能已经在上述同步预读中从磁盘检索到了页簇。然而，在发生错误或者预读因其他原因无法继续的情况下，我们可能尚未检索到。

这可能是由于错误，或者例如内存被标记为随机访问（通过 madvise() 并设置 MADV_RANDOM 标志，导致 struct vm_area_struct (VMA) 标志拥有 VM_RAND_READ 标志）。在这种情况下，预读根本不会执行。

无论如何，我们必须能够检索到页簇，无论是从预读操作中定位到的，还是新分配的且尚未标记为最新的页簇（我们将在下文关于清单 9-37 的讨论中考虑如何实际检索这些数据）。

如果在 __filemap_get_folio() 中无法按需检索到页簇，尽管 FGP_CREAT 规定如果找不到现有页簇则应创建一个，那么这就发生了内存不足状况。

如果我们已经获取了 fpin，表明锁已释放，我们可以让缺页异常重试，到那时通过包含

<!-- page: 681 -->

### 在返回值中的 VM_FAULT_RETRY 标志，可能会有更多内存可用（这在 out_retry 标签处处理，下文将描述）。

### 否则，我们简单地返回 VM_FAULT_OOM，指示发生了内存不足状况且缺页异常无法继续。

### 在考虑完上述每种情况后，我们需要执行后处理，如清单 9-37 所示。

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
Listing 9-37: mm/filemap.c: filemap_fault() Post-Processing
```

首先，在将页簇返回给通用缺页异常处理逻辑之前，我们必须锁定该页簇。我们通过 lock_folio_maybe_drop_mmap() 来实现这一点。如果由于底层页簇当前正在发生 I/O 操作而已经处于锁定状态，此函数会尝试通过 maybe_unlock_mmap_for_io() 释放 struct mm_struct->mmap_lock。无论哪种情况，它都会尝试获取锁（必要时等待）。

如果成功，我们继续执行；否则，我们尝试重试缺页异常，返回 VM_FAULT_RETRY（参见下文清单 9-39）。

我们还会在下面的第 9.11 节中详细研究此函数以及页簇锁定作为一个整体。

现在页簇已锁定，我们可以确定地检查该页簇是否处于良好、稳定的状态。我们首先确定它是否被截断，即文件大小已减小，导致该页簇不再属于此文件映射。

按照惯例，这通过 struct folio->mapping 字段被设置为 NULL 来指示（例如在 page_cache_delete() 中）。

对该字段的任何更改都必须在页簇锁保护下执行，因此由于我们现在持有该锁，我们可以确定它将保持稳定。

由于理论上在截断后其映射也可能已被重新分配，我们只需检查映射是否仍与之前相同。如果不同——我们解锁并减少页簇的引用计数，并在上述清单 9-36 中的 retry_find 处尝试再次查找/创建它，这次肯定会建立失效锁。

我们执行 CONFIG_DEBUG_VM 健全性检查，通过 folio_contains() 确保页簇确实位于预期的索引处。

接下来，我们确定该页簇是否与磁盘上的数据保持最新（即拥有页标志 PG_uptodate）。尽管注释具有误导性，暗示只有“错误”可能导致这种情况，但其他条件也可能导致此结果，如 do_sync_mmap_readahead() 中确定的那样——例如用户通过 madvise() 使用 MADV_RANDOM 标志指定该区域为随机访问，或发生重复的缓存未命中。

<!-- page: 683 -->

如果页簇确实不是最新的，我们首先检查是否持有失效锁（struct address_space->invalidate_lock）。如果没有，则我们解锁并减少页簇的引用计数，跳转到 retry_find 以持有该锁重试操作，以应对竞态条件（参见上文清单 9-37）。

否则，如果我们持有该锁，我们强制处理此问题，并主动尝试在标签 page_not_uptodate 处从磁盘读取页簇，该标签在下文清单 9-38 中讨论。完成后将重试该操作。

在此阶段，我们拥有了正确的页簇。如果我们为了到达此点而释放了 struct mm_struct->mmap_lock，那么虚拟映射是否仍然存在就不再确定了，因此我们必须通过返回 VM_FAULT_RETRY 来通知通用缺页异常处理程序必须重试缺页异常。我们通过解锁页簇并跳转到 out_retry 来实现这一点，该标签在下文描述的清单 9-39 中说明。

现在我们确信页簇符合预期，我们通过 filemap_invalidate_unlock_shared() 释放失效锁。

在解决缺页异常之前，我们必须执行最后一项检查——检查发生缺页异常的页簇的索引是否仍在文件大小范围内，以防在锁定页簇之前文件已被截断。

如果是这种情况，我们解锁页簇，减少其引用计数，并返回 VM_FAULT_SIGBUS，指示应向进程发送 SIGBUS 信号。

最后，我们拥有了正确的页簇，可以解决缺页异常。我们通过 folio_file_page() 查找页簇中与索引相关的子页，并将其设置为 struct page 以解决缺页异常，返回时设置 VM_FAULT_LOCKED 标志以指示页簇已锁定。

接下来，我们检查代码中的边缘情况处理，如清单 9-38 所示。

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

```text
Listing 9-38: mm/filemap.c: filemap_fault() Page Not Up to Date Case
```

只有当在上文描述的清单 9-37 中，页簇不是最新的，但持有失效锁 struct address_space->invalidate_lock 时，才会到达此情况。这表明未执行预读（例如内存被标记为随机访问或发生了错误），因此必须直接读取该页簇。

在再次尝试 I/O 之前，我们尝试解锁 struct mm_struct->mmap_lock，以防止虚拟地址空间在整个操作期间通过 maybe_unlock_mmap_for_io() 变为功能上的只读（参见清单 6-41）。完成此操作后，我们通过 filemap_read_folio() 直接将数据读取到页簇中（参见清单 9-56），该函数封装了文件系统指定的 struct address_space->a_ops->read_folio() 函数（属于 struct address_space_operations 回调集的一部分），并在重试后清除错误并检查页簇是否为最新状态。它以同步方式执行此操作，通过 folio_wait_locked_killable() 等待读取操作使页簇解锁。

有关此函数的详细探索以及通常从磁盘读取页簇到页缓存的过程，请参见第 9.6 节。有关等待逻辑如何工作的详细信息，请参见第 9.11 节。

如果如 fpin 被设置所指示的那样，我们释放了 struct mm_struct->mmap_lock，则跳转到 out_retry 标签（在下面的清单 9-39 之后讨论），并指示通用缺页异常处理器我们希望重试该缺页异常，因为我们现在已经将所需的页簇读取到页缓存中，或者观察到一个我们可以避免的重试错误（再次强调，无论哪种情况，我们都必须这样做，因为映射本身可能已不再存在）。

如果我们保持了锁，则通过 folio_put() 取消固定页簇，然后检查以确定是否发生了错误——如果没有发生错误，或者是一个 AOP_TRUNCATED_PAGE 错误，表明页簇可能只是被截断了，则跳转到上面讨论的清单 9-36 中显示的 retry_find 标签。

最后，我们到达了一个发生无法恢复错误的点，因此我们释放失效锁，并通过返回 VM_FAULT_SIGBUS 来指示调用进程应接收 SIGBUS 信号，因为这是一个无效访问。

最后一个边缘情况显示在清单 9-39 中。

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

```text
3225                  filemap_invalidate_unlock_shared(mapping);
3226          if (fpin)
3227                  fput(fpin);
3228          return ret | VM_FAULT_RETRY;
3229 }
Listing 9-39: mm/filemap.c: filemap_fault() Retry Case
```

要到达这一点，我们将已经释放了 struct mm_struct->mmap_lock。因此，发生缺页异常的内存可能在我们脚下发生了变化，因此缺页异常无法继续，必须重试。

首先，我们通过 folio_put() 减少其引用计数来解除固定页簇，如果持有失效锁则通过 filemap_invalidate_unlock_shared() 释放它，并通过 fput() 移除对 struct file 的固定。

然后我们返回并设置 VM_FAULT_RETRY 标志，以指示必须重试该缺页异常。

## 9.5 读取页缓存条目

我们有多种途径从页缓存中读取页簇。每种途径的区别在于我们是仅尝试从页缓存读取（即如果条目尚未存在，则指示未找到该条目），还是读取到页缓存中（如果尚未存在，则从磁盘读取页簇到页缓存中并返回该页簇）。

此外，我们还可以选择从页缓存读取，创建一个页缓存条目并将其标记为“非最新”（即尚未从磁盘读取），但暂不执行读取操作。考察每种情况：

从页缓存读取一批页簇 在我们不希望读取到页缓存中，而仅希望从页缓存读取（如果不存在则指示缺失条目）的情况下，我们使用诸如 filemap_get_folios()、find_get_entries() 和 find_lock_entries() 等函数。这些函数简单地不返回不存在的条目。我们在下面的第 9.5.1 节中对此进行考察。

将一批页簇读取到页缓存中 在我们需要从页缓存读取一批页簇（如果已存在）或从磁盘读取到页缓存中（如果不存在）的情况下，我们利用 filemap_get_pages() 函数，该函数由上面第 9.3 节中描述的 filemap_read() 使用，从页缓存中读取指定范围内的页簇，如果不存在，则从磁盘读取它们，并在必要时执行预读。我们在下面的第 9.5.2 节中对此进行描述。

从页缓存读取单个页簇 filemap_get_folio() 函数简单地检查页簇是否存在于缓存中，如果存在则获取它，如果不存在则返回错误。这封装了 __filemap_get_folio()，不传递任何标志，该函数也在其他地方被直接调用。在将 FGP_CREAT 标志传递给 __filemap_get_folio() 的情况下，如果页缓存中不存在页簇，则分配一个页簇，并且这个新

<!-- page: 686 -->

分配的页簇被添加到页缓存中。它不会被标记为最新，因此仍然需要从磁盘读取才能使用。这在下面的第 9.5.3 节中进行考察。

### 从页缓存读取单个页簇 许多文件系统、驱动程序

以及其他内核组件需要从页缓存中读取单个页簇，最终调用 do_read_cache_folio() 来实现，我们将在第 9.5.4 节中对此进行考察。

### 最后，我们将在第 12.2.1 节中考察将页簇添加到页缓存的实际机制。

实际执行从磁盘读取的函数在第 9.6 节中进行了考察，预读在第 9.7 节中进行了描述。

### 9.5.1 从页缓存读取一批页簇

通常，我们只需要从页缓存中检索现有条目（present entries）的页簇，即那些已经存在于页缓存中且已从磁盘读取的条目。这正是 find_get_entries() 所完成的工作，如清单 9-40 所示。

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

```text
2064                  indices[fbatch->nr] = xas.xa_index;
2065                  if (!folio_batch_add(fbatch, folio))
2066                          break;
2067           }
2068          rcu_read_unlock();
2069
2070          return folio_batch_count(fbatch);
2071 }
Listing 9-40: mm/filemap.c: find_get_entries()
```

该函数遍历页缓存条目的 xarray（位于 struct address_space->i_pages 中），定位从 start 到 end（包含两端）范围内的所有页簇，即页缓存条目中包含指定范围内页的所有现有页簇。它将这些页簇放入 fbatch 中的 struct folio_batch，直到达到最大页簇批次大小（PAGEVEC_SIZE，即 15 个页簇），其中包含最多如此数量的页簇。

由于我们可能会处理该范围内的非现有（non-present）页簇，因此我们还需要一种机制来指示批次中每个条目所指的页偏移量，因此通过 indices 传入一个指向大小为 PAGEVEC_SIZE 的指针偏移量数组的指针，用于此目的。

每个条目都使用 find_get_entry() 进行定位，xarray 遍历的状态通过 struct xa_state 值 xas 传递，并通过 XA_STATE() 进行初始化。

该函数还返回“异常”（exceptional）条目，这些是值条目而非指针条目，表明页簇随后已被移除，可以通过 xa_is_value() 进行测试，调用者预期会处理这种情况。整个操作在 RCU 锁下执行，该锁保护其他线程在此期间操纵页簇。

它找到的每个页簇在返回之前都会增加其引用计数。

我们在清单 9-41 中考察 find_get_entry()。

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
Listing 9-41: mm/filemap.c: find_get_entry()
```

虽然该函数可以通过 xas_find_marked() 用于查找具有特定 xarray 标记的条目，但我们仅考虑 mark 设置为 XA_PRESENT 的情况，即查找现有页簇。

其余逻辑类似于上面清单 9-47 中所示的 filemap_get_read_batch()，但最接近 mapping_get_entry()。为了避免重复，我们将对此逻辑的描述推迟到下面清单 9-52 周围的讨论，以及描述无锁页缓存协议整体的清单 9-51 周围的关联讨论。

在我们希望以这种方式检索页簇但也需要锁定它们的情况下，需要付出更多努力，这由 find_lock_entries() 提供，如下面的清单 9-42 所示。这被第 9.9.4 节中讨论的缓存丢弃逻辑所利用，具体是在清单 9-116 中所示的函数 invalidate_mapping_pagevec() 中。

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
Listing 9-42: mm/filemap.c: find_lock_entries()
```

该函数的行为与 find_get_entries() 类似，只是额外会对找到的页簇进行加锁（但不等待锁，仅仅是乐观地尝试为每个页簇获取锁）。与那个函数一样，我们必须返回页偏移索引，因为我们可能会跳过不存在的页簇，或者遇到跨越多页的复合页簇（compound folios）。我们当然会增加所有找到的页簇的引用计数。

<!-- page: 690 -->

find_lock_entries() 由那些页簇为复合类型的调用者调用，因此我们必须小心确保我们检索到的每个页簇实际上都在指定的范围内（从页偏移 start 到 end，包含两端），方法是测试每个 struct folio->index 是否在所需范围内，并且没有超出该范围。

重要的是，我们不会等待页簇被锁定，只是通过 folio_trylock() 投机性地尝试获取锁。如果页簇已经被锁定，我们就跳过它。

一旦安全地锁定，我们必须通过比较 struct folio->mapping 和 mapping 来确保该页簇没有被截断，或者没有被重新分配并附加到另一个页缓存条目上。此外，我们不返回处于回写状态的页簇（详见回写章节）。

最后，在将页簇添加到批次之前，我们执行一个 CONFIG_DEBUG_VM 健全性检查，以确保页簇具有正确的索引。

在 filemap_get_folios() 中，我们以类似于 find_get_entry() 的方式检索页簇，只是我们不返回索引，跳过异常值，并在批次满时更新 start 参数（在此实例中是一个指针）为下一个待检查页簇的起始位置。

与 find_lock_entries() 不同，我们允许页簇超出输入范围的起始和结束位置。该函数如清单 9-43 所示（省略了超出范围的 hugetlb 逻辑）。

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
Listing 9-43: mm/filemap.c: filemap_get_folios()
```

该函数与我们之前检查的那些函数相似，因此我们不再赘述其逻辑，但请注意对 end 之后不存在页的情况的仔细处理。

这些查找函数还有其他变体，如 find_get_pages_contig() 和 find_get_pages_range_tag()，但它们大体上与我们已经检查过的函数相似，因此我们目前讨论的内容应该足以阐明在页缓存中找到页簇的一般机制。

### 9.5.2 将一批页簇读入页缓存

我们首先考察清单 9-44 中的 filemap_get_pages()（省略了超出范围的 iouring 特定的 IOCB_WAITQ 处理），该函数被 filemap_read()（参见第 9.3 节和清单 9-30）用于从页缓存中检索一批页簇。

<!-- page: 692 -->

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
Listing 9-44: mm/filemap.c: filemap_get_pages()
```

我们根据 struct kiocb 参数 iocb 来确定需要读取的页的范围（有关此类型的更多详细信息，请参阅第 9.3 节——它实际上用于传递贯穿迭代器操作的状态）。

我们使用 struct kiocb->ki_pos 字段来确定我们在文件中的位置，并通过移位 PAGE_SHIFT 来确定必须从中读取的基础页索引，并将此值放入 index 变量中。

整个读取操作最终由 struct iov_iter 对象控制，我们可以从 struct iov_iter->count 字段中确定剩余待读取的字节数。

我们使用此值通过 DIV_ROUND_UP() 计算页索引的包含上限（请注意，如果 index 偏移到了页簇内部，我们将获得完整的页簇）。

**注** 这一结果的一个后果是，如果迭代器范围是按页对齐的，我们也会读取最后一个请求之后的页簇。因此，例如，如果我们尝试读取单个页，实际上会读取两个页，而不是一个。

此时，我们拥有了此页缓存条目在 struct address_space 对象中的起始点 index，以及我们希望读取的范围的包含上限 last_index，并准备好检索关联的页簇并将其放入 struct folio_batch 对象 fbatch 中（有关页簇批次的更多信息，请参阅第 11.7 节）。

在进行此操作之前，我们检查进程是否有待处理的致命信号，以免通过预读（请参阅第 9.7 节）潜在地执行任何 I/O。如果是，我们提前退出，并指定 -EINTR 错误代码。

我们通过 filemap_get_read_batch() 执行页缓存页的实际读取，我们将在下面的清单 9-47 中对其进行研究。

我们通过 folio_batch_count() 检查是否检索到了任何页簇，如果没有，则尝试通过 page_cache_sync_readahead() 执行同步预读，除非为迭代器指定了 IOCB_NOIO 标志，这表明不允许 I/O（某些特定文件系统用于适合此场景的情况）——在这种情况下，我们简单地返回 EAGAIN 错误，以指示请求了 I/O，从而重复该操作。

<!-- page: 694 -->

该函数无条件地至少预读一页，即使读取是以随机访问模式执行的（与 do_sync_mmap_readahead() 不同），因此当我们再次调用 filemap_get_read_batch() 时，应该至少获得一个页簇。有关预读的一般性探讨，请参阅第 9.7 节。

随后，我们遇到了一个稍微棘手的边缘情况，即在同步预读之后仍然未能获取到页簇：

检查我们在预读后是否确实获取到了任何页簇

预读可能因系统单纯内存不足（甚至可能正在处理 OOM 杀手事件）而失败，或者分配 GFP 标志（有关此内容的更多信息，请参阅第 2.6 节）不允许进行分配。此外，即使没有 OOM，极端的内存压力也可能阻止分配，例如指定了 GFP_NOFS，但分配需要文件系统访问。在这种情况下，内存释放和尝试读取之间可能存在严重的竞争条件。

如果预读失败，非阻塞情况 我们将不得不执行 I/O，因此首先检查是否指定了 IOCB_NOWAIT（或超出范围的 io_uring 指定的 IOCB_WAITQ）标志，如果是，则返回 EAGAIN 错误代码，以表明在不允许阻塞的情况下我们会阻塞。

最后尝试读取数据 此时我们处于严重的内存压力下，因此我们简单地尝试直接读取一个页簇，通过 filemap_create_folio() 既分配一个用于读取数据的页簇，又直接从磁盘读取它。

```text
Check for truncation If filemap_create_folio() returns AOP_TRUNCATED_PAGE this
```

这表明该页簇可能已被截断。在这种情况下，我们跳回重试标签并再次尝试该操作。

退出 最后，预读失败处理逻辑退出，指示是否发生了错误。我们已经尽力了——尝试获取单个页簇。

我们在下面的清单 9-45 中检查 filemap_create_folio()。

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
Listing 9-45: mm/filemap.c: filemap_create_folio()
```

我们首先通过 filemap_alloc_folio() 分配一个页簇，如果无法完成分配，则返回内存不足错误。在此之后，我们围绕通过 filemap_invalidate_lock_shared() 进行的失效处理执行一些谨慎的加锁操作，然后通过 filemap_add_folio() 将新创建的页簇添加到页缓存中，我们将在清单 9-54 和第 12.2.1 节中对此进行考察。

如果我们无法将页簇添加到页缓存中，我们将以错误退出，并通过 AOP_TRUNCATED_PAGE 明确指示这是否是由截断（truncation）引起的重复条目。

最后，我们通过 filemap_read_folio() 执行从磁盘的实际读取，我们将在第 9.6 节和下面的清单 9-56 中详细考察该函数。

### 回到 filemap_get_pages()，一旦我们处理完这个边缘情况，我们就继续处理通常的情况——由 filemap_get_read_batch() 返回的批次

<!-- page: 696 -->

在批次中的最后一个页簇中包含特定的附加信息，因为这可能是需要进一步预读之前的最后一个页簇，或者是页簇与磁盘不同步（not up to date）之前的最后一个页簇，在这种情况下，需要从磁盘读取这些页簇。

### 在第一种情况下，执行 filemap_readahead()，请参阅第 9.7 节和清单 9-67 以了解对此的探索。

### 在第二种情况下，执行 filemap_update_page()，我们将在下面的清单 9-46 中对其进行考察（省略了超出范围的 io_uring 特定逻辑和令人分心的无等待处理）：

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

```text
2487 }
Listing 9-46: mm/filemap.c: filemap_update_page()
```

我们使用 filemap_invalidate_lock_shared() 围绕失效处理进行谨慎的加锁，然后尝试获取页簇的锁，以便从中读取磁盘数据。如果锁存在竞争，我们释放失效锁，并通过 folio_put_wait_locked() 将页簇引用计数的递减和等待锁释放合并为单个操作。有关页簇加锁的整体更多细节，请参阅第 9.11 节。我们通过返回 AOP_TRUNCATED_PAGE 来指示这种情况的发生，这很可能是由于截断引起的。

如果加锁成功，但 struct folio->mapping 字段为空，这表明发生了竞争性的截断，因此我们返回 AOP_TRUNCATED_PAGE，指示这种情况已经发生。

我们通过 filemap_range_uptodate() 检查页簇是否为最新（uptodate），该函数对页簇是迭代器范围的一部分这一情况有特殊处理。如果是这样，我们可以简单地退出。

否则，我们通过 filemap_read_folio() 执行从磁盘到页簇的实际读取，我们将在第 9.6 节和下面的清单 9-56 中详细考察该函数。

完成后，我们解锁页簇并返回出现的任何错误。否则，页簇现在存在且为最新状态。

回到 filemap_get_pages()——无论是否需要更新，如果发生错误，我们丢弃最后一个页簇的引用，并且如果我们成功处理了至少一个页簇，我们就将其视为成功。否则，如果错误指示可能的截断，我们跳转到重试标签，最后，如果无法处理任何页簇，则返回任何错误。

此操作的重活由 filemap_get_read_batch() 执行，我们将在清单 9-47 中对其进行探索。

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
Listing 9-47: mm/filemap.c: filemap_get_read_batch()
```

我们使用从页缓存映射的 struct address_space 对象中获取的 xarray 数据结构来查找页簇（有关此内容的更多信息，请参阅第 9.2 节）。

在整个过程中，我们传递一个通过 XA_STATE() 初始化的 struct xa_state 对象。该操作在 RCU 锁下执行，关于 RCU 的讨论超出了本文范围，但我们可以确定，在这种情况下，当持有此锁时，页簇不会从我们手中被移除。

我们首先根据 xas_retry() 的结果检查操作是否需要重试——这些是必须重新开始 xarray 遍历的情况。该函数调用 xas_reset() 来重置遍历，因此在这种情况下我们只需要循环回去即可。

接下来，我们考虑边缘情况。这个列表是一个很好的例子，说明了在内存管理子系统周围处理竞态条件时必须多么小心，以及为了效率，允许多少事务保持进行中：

迭代是否已终止？如果 struct xa_state->xa_index 超过最大包含索引 max，我们就完成了并退出。

条目是否是异常的？页缓存机制有时会导致 xarray 中存在“异常”条目，即包含

<!-- page: 699 -->

值而不是指针的条目。如果是这种情况（通过 xa_is_value() 检查），则表明页簇已被驱逐，因此我们必须中止操作（我们严格返回连续条目）。

我们是否与无效化/读取发生了竞态？如果我们与无效化后的另一次读取发生竞态，这可能导致加载更高阶的页簇，而我们可能会观察到尾部页。在这种情况下，由 xa_is_sibling() 指示，我们必须中止迭代。

页簇是否被释放？我们尝试通过 folio_try_get_rcu() 获取页簇的引用，但它可能已被“冻结”（有关此内容请参阅内存回收章节）以准备释放，而 RCU 并不能保护我们免受此影响，因此在这种情况下我们重试。

页簇是否移动了？我们终于可以稍微放松一下，因为我们已经获得了页簇的引用计数，但它在此期间可能仍然已经移动（或被移除），因此我们通过 xas_reload() 重新加载条目来检查——如果页簇不是同一个，则我们必须释放引用并再次尝试这一过程。

另请参阅下文清单 9-51，其中讨论了 filemap 代码中包含的一条高度相关的注释，该注释概述了无锁页缓存协议。

一旦我们排除了这些边缘情况，我们就拥有了一个引用计数已增加（即已固定）且符合预期的页簇，因此我们通过 folio_batch_add() 将其添加到 struct folio_batch 中。

在此之后，我们必须考虑刚刚添加的页簇是否通过 folio_test_uptodate() 与磁盘保持最新状态，并且未设置预读标志（这表明这是最后一次预读停止的位置，需要执行更多预读），如 folio_test_readahead() 所检查的那样。

如果这两种情况中的任何一种成立，则我们必须返回给调用者让他们处理，因此我们提前退出。

最后，我们使用 xas_advance() 将 struct xa_state 推进到所有尾部页之后（如果页簇是更高阶的）。

### 9.5.3 从页缓存读取单个页簇

当我们执行缺页异常时，如第 9.4 节所述，我们首先需要确定该页簇是否存在于页缓存中，如果存在则将其检索出来。我们通过清单 9-48 中所示的 filemap_get_folio() 来完成此操作。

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

```text
525   */
526  static inline struct folio *filemap_get_folio(struct address_space *mapping,
527                                          pgoff_t index)
528  {
529          return __filemap_get_folio(mapping, index, 0, 0);
530  }
Listing 9-48: include/linux/pagemap.h: filemap_get_folio()
```

页簇未被锁定，如果它不是最新的，也不会从磁盘读取，如果之前不存在，也不会分配新的页簇。繁重的工作被推迟到 __filemap_get_folio()，该函数在其行为上具有极大的灵活性，如清单 9-49 所示（省略了描述我们在下文描述且超出范围标志的注释以及页面空闲处理）。

此外，__filemap_get_folio() 可以带有一组标志调用，以实现对页簇如何检索以及如果页簇不存在是否分配新页簇并将其添加到页缓存的大量控制（正如我们在第 9.4 节上方描述的 filemap_fault() 中处理缺页异常时所做的那样）。

__filemap_get_folio() 使用“查找获取页”（FGP）标志来确定其行为：

FGP_ACCESSED 页簇将被标记为已访问。

FGP_LOCK 页簇将以锁定状态返回。

FGP_ENTRY 默认情况下，如果 xarray 中的页簇条目实际上不是指向页簇的指针，而是“异常”的，即指示一个新回收的条目（也称为“影子”条目，这超出了本书的范围），或交换空间条目（请参阅交换空间章节），或 DAX 条目（超出了本书的范围），此函数将不会返回它们。此标志改变此行为，在这种情况下改为按原样返回条目。

FGP_CREAT 这是一个关键的行为标志——如果由于某种原因找不到页簇且未设置此标志，则函数返回 NULL。但是，如果设置了此标志，则将分配一个页簇，将其添加到页缓存并锁定，准备读入。重要的是，页簇不会是最新的，即不会从磁盘读取，如果需要，由调用者执行此操作。在这种情况下，调用可能会睡眠

FGP_FOR_MMAP 指示页簇应以未锁定状态返回，因为设置此标志的调用者，即 filemap_fault()，是唯一执行此操作的函数，它期望如此。

FGP_WRITE 指示页簇将被写入。如果同时指定了 FGP_CREATE 且底层块设备可以回写（由 mapping_can_writeback() 确定），这最终会导致在页簇分配时使用 __GFP_WRITE 标志。有关此标志的详细信息，请参阅第 2.6 节。FGP_WRITE 也会影响页面空闲处理，但此主题超出了本书的范围。

FGP_NOFS（仅在设置 FGP_CREAT 时有意义）指示在物理页分配时通过清除 __GFP_FS 标志来避免调用文件系统。

<!-- page: 701 -->

这通常用于文件系统必须检索页簇但不允许递归访问文件系统的情况（例如，以避免死锁）。

FGP_NOWAIT 如果指定了 FGP_LOCK，则表明在尝试锁定页簇之前，不应等待该页簇变为未锁定状态。如果无法锁定，我们通过显式返回 NULL 来指示这一点。此外，如果指定了 FGP_CREAT，我们将清除默认的 GFP_KERNEL 物理分配标志，并改为设置 GFP_NOWAIT 和 __GFP_NOWARN 的组合，以表明不得执行直接回收（因为这可能会导致等待），隐含意味着不允许任何文件系统或 I/O 活动，并且不会在分配失败时向内核日志输出警告。有关更多详细信息，请参阅第 2.6 节。

FGP_STABLE 在某些情况下，页簇处于“稳定”状态（即当前未正在进行回写）非常重要。设置此标志可确保在返回页簇时回写已完成，这是由 folio_wait_stable() 函数实现的。有关回写整体工作原理的详细信息，请参阅回写章节。

我们首先检查 __filemap_get_folio() 的开头部分，该部分执行从页缓存的初始读取并处理相关的 FGP 标志，如清单 9-49 所示。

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
Listing 9-49: mm/filemap.c: __filemap_get_folio() Reading From Page Cache
```

从页缓存的实际读取由 mapping_get_entry() 执行，该函数将在下面的清单 9-52 中进行检查。请注意，这将增加检索到的页簇的引用计数以将其固定在内存中，如果出现问题，必须减少该引用计数。

**注意** 这里需要注意的是，所有读取到页缓存中的页簇——无论是通过缺页异常调入、从文件读取还是通过预读——在这样做时都会增加其引用计数。这是页缓存“尽可能长时间保留”文件数据的结果，旨在最小化 I/O，并依赖内存回收在内存压力下释放文件支持的页簇。引用计数在引入页缓存时增加，但在添加到私有文件系统元数据、添加到 LRU 列表、映射到内存

<!-- page: 703 -->

并因此被页表引用时，以及内核引用它的任何其他方式时也会增加。

我们首先检查该值是否为“异常”值，即它不是 NULL，但也不是指向页簇的指针，这由 xa_is_value() 确定。如果指定了 FGP_ENTRY，则我们简单地返回此值，因为调用者期望如此；否则，我们将其视为页簇不存在（事实上确实如此，这些值始终提供描述缺失条目的信息），并将 folio 设置为 NULL。

接下来，我们检查页簇是否未找到，或者在指定 FGP_ENTRY 的情况下是否为异常值。如果是这种情况，我们将推迟到标签 no_page 处的缺失页处理，如下面的清单 9-50 所述。

然后，如果通过 FGP_LOCK 请求，我们尝试锁定页簇。如果未指定此标志，则调用者要么自行执行锁定，要么页簇是否处于变动状态对其无关紧要。我们稍后将回到此逻辑。

在处理完锁定逻辑后，如果指定了 FGP_ACCESSED，我们简单地通过 folio_mark_accessed() 设置页簇为已访问状态（有关此影响的更多信息，请参阅内存回收章节）；如果指定了 FGP_STABLE，则调用 folio_wait_stable() 等待回写完成（有关回写的更多详细信息，请参阅回写章节）。

回到锁定逻辑。这仅在设置 FGP_LOCK 标志时调用。如果还指定了 FGP_NOWAIT，则我们不等待锁，而是使用 folio_trylock() 尝试获取锁（如果尚未持有）。如果已持有，则我们通过 folio_put() 释放对页簇的引用并返回 NULL。如果未指定 FGP_NOWAIT，我们简单地使用 folio_lock() 等待现有锁被释放（有关页簇锁定的更多详细信息，请参阅下面的第 9.11 节）。

最后，一旦获取锁，我们检查以确定页簇是否已被截断，并可能自那以后被分配给另一个映射，这由 struct folio->mapping 字段不再匹配我们正在查找页簇的映射来指示。

在这种情况下，我们通过 folio_unlock() 解锁页簇，通过 folio_put() 减少其引用计数，并通过跳转到 repeat 标签重试该操作。

最后，锁定逻辑执行一个健全性检查（仅在设置 CONFIG_DEBUG_VM 时适用），以确保索引和页簇相互匹配。

此时，如果找到了页簇，我们返回它（在第 1998 行），否则我们调用清单 9-50 中显示的缺失页逻辑。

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
Listing 9-50: mm/filemap.c: __filemap_get_folio() Missing Page Handling
```

我们实际上只在指定了 FGP_CREAT 的情况下，才对缺失的页簇执行操作。在这种情况下，我们将分配一个页簇并将其添加到页缓存中。

我们首先确定要传递给物理分配器的“获取空闲页”（Get Free Pages，GFP）标志。这在第 2.6 节的物理内存章节中进行了详细讨论，并且这些标志在上方也已详细讨论过。

接下来，我们通过 filemap_alloc_folio() 执行实际分配，该函数在执行一些 NUMA 特定行为后，将操作委托给 folio_alloc()，后者最终通过 alloc_pages() 使用物理页分配器进行分配，有关此操作的更多信息，请参阅物理内存章节的第 2.8 节。

如果此分配失败，我们简单地返回 NULL。否则，我们执行一个健全性检查，以确保要么不需要锁（如 FGP_FOR_MMAP 所示），要么在指定了 FGP_LOCK 的情况下需要锁。如果发生这种边缘情况，我们会发出警告，并无论如何都通过设置该标志来覆盖它（这是有意义的，因为我们可能会重复该操作）。

<!-- page: 705 -->

然后，我们通过 filemap_add_folio() 将新分配的页簇添加到页缓存中（参见下文清单 9-54 和第 12.2.1 节）。请注意，此操作的一部分是锁定该页簇。

如果发生错误，我们释放对页簇的引用，将其设置为 NULL，除非错误是该位置的页簇已经存在且发生了竞争条件，在这种情况下，我们重复该操作以获取它。

最后，如果设置了 FGP_FOR_MMAP，我们通过 folio_unlock() 解锁页簇，因为调用者期望我们这样做。

在页缓存中查找页簇的实际操作由 mapping_get_entry() 执行。

我们在清单 9-52 中检查此函数。然而，在此之前，源码中包含一个非常有用的注释，如清单 9-51 所示。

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
Listing 9-51: mm/filemap.c: Lockless Page Cache Protocol
```

该协议详细说明了如何仅在 RCU 锁下执行页缓存操作（RCU 锁不像经典锁那样工作，而是利用我们可以知道何时可能会更新数据这一事实，从而知道何时可以安全地写入值，而不会有任何意外的读取）。

我们在下文第 9.9 节中检查页簇在页缓存中是如何被移除的。然而，大致来说，这里描述的顺序，即页簇从 struct address_space->i_pages xarray 中检索/移除，导致了一种可能性：一个实际上已从 xarray 中移除的页簇的引用计数在释放之前被暂时增加，从而阻止其释放。

<!-- page: 706 -->

为了处理这种情况，我们确保在所有可能发生这种情况的实例中都使用 xas_reload()，例如在下文清单 9-52 中描述的 mapping_get_entry() 中，以及在先前描述的清单 9-47 中描述的 filemap_get_read_batch() 中。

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

```text
Listing 9-52: mm/filemap.c: mapping_get_entry()
```

这在一般操作上与 filemap_get_read_batch() 类似（参见上文清单 9-47），尽管它只检索单个页簇。该操作在 RCU 锁下执行，如上文围绕清单 9-51 的讨论中简要描述的那样，本质上存在竞争条件，因此必须小心执行。与 filemap_get_read_batch() 一样，我们通过 xas_load() 加载一个条目，并通过 xas_retry() 检查该条目是否指示需要重试操作，如果是，则重置并重复整个操作。如果未找到页簇，我们返回 NULL。

接下来，我们检查该条目是否为“异常”条目，即不为 NULL 但也不是指向页簇的指针，这表明它最近已被释放，要么是移除后留下的“影子”条目（参见下文第 9.9 节），要么是交换空间条目（参见交换空间章节以获取更多详细信息）。在每种情况下，我们简单地返回该值，由调用者处理。

接下来，我们尝试通过 folio_try_get_rcu() 增加页簇的引用计数。这可能与页簇移除发生竞争，因此如果失败，我们简单地重复该操作。

最后，既然我们已经增加了引用计数，如前所述，我们可能与页簇被移动（或移除）发生竞争，因此我们重新加载该条目并检查以确保页簇匹配。如果不匹配，我们释放引用计数并重复操作。

### 9.5.4 将单个页簇读入页缓存

有许多文件系统、驱动程序和内核内部调用者，最终都需要从页缓存中检索单个页簇，如果该页簇尚不存在，则需从磁盘读取数据到其中。我们在图 9-9 中考察了这些调用者。

文件系统、驱动程序、swapon 系统调用、uprobe 文件系统、块设备、SCSI 文件系统、驱动程序、shmem read_mapping_page()

```text
read_cache_page()      read_cache_page_gfp()
read_mapping_folio()           file systems
read_cache_folio()              do_read_cache_page()
do_read_cache_folio()
```

图 9-9：将单个页簇读入页缓存的调用者

无论是什么触发了最初的读取操作，我们最终都会进入 do_read_cache_folio()，我们在清单 9-53 中对其进行了考察。

![Vector illustrations or tables on PDF page 707](../images/page-0707-vector-snapshot.png)

<!-- page: 708 -->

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
Listing 9-53: mm/filemap.c: do_read_cache_folio()
```

该函数通过 filler 参数接收一个可选的 filler_t 回调（参见清单 9-57），该回调指定了一个函数，用于在必要时执行从磁盘读取页簇的实际操作。如果未指定，则默认使用 struct address_space_operations 中指定的 struct address_space->a_ops->read_folio 文件系统特定回调。我们在下文第 9.6 节中讨论这些读取操作是如何工作的。

我们尝试通过 filemap_get_folio() 从页缓存中检索页簇（参见第 9.5.3 节和清单 9-48）。如果未找到页缓存条目，我们通过 filemap_alloc_folio() 分配一个，如果分配失败，则返回内存不足错误。

然后，我们通过 filemap_add_folio() 将此页簇添加到页缓存中，我们在清单 9-54 和下文第 12.2.1 节中对其进行了考察。

如果由于该偏移量处已存在页簇而无法将页簇添加到页缓存，我们只需重复尝试从页缓存中检索页簇，以定位已存在的那个。

否则，如果出现了其他错误，我们返回此错误。在这两种情况下，我们都降低已分配页簇的引用计数，以便其被回收

如果我们分配了一个页簇，那么它不可能处于最新状态（uptodate），因此在这种情况下，我们直接跳转到 filler 标签处“填充”该页簇，即从磁盘读取它。

如果我们确实在页缓存中找到了该页簇，此时其引用计数已增加，我们检查它是否处于最新状态。如果是，则除了进行一些收尾工作外，我们无需做其他事情，跳转到 out 标签；否则，我们必须锁定该页簇并准备从磁盘读取数据到其中。

当我们尝试锁定页簇时，我们在 folio_put_wait_locked() 的调用中结合了引用计数递减和睡眠功能。有关页簇锁定的整体详细信息，请参见第 9.11 节。

在从磁盘读取之前，我们必须执行典型的防御截断（truncation）的操作。如果我们发现 struct folio->mapping 对页缓存对象的引用与正在检查的页缓存对象不匹配，则我们解锁页簇，递减其引用计数并重复

<!-- page: 710 -->

该过程（如果之前的页簇已被截断，则可能分配一个新的页簇）。

接下来，我们考察页簇在其可用的极短时间窗口内被更新的边缘情况。如果是这样，我们无需从磁盘读取，因此解锁页簇并退出。

最后，我们处于页簇既已锁定又需要从磁盘读取的状态，在这种情况下，我们使用 filemap_read_folio() 执行读取，我们在下文第 9.6 节和清单 9-56 中详细考察了该函数。

如果此操作失败，我们降低引用计数，如果这是由于截断引起的（由错误代码 AOP_TRUNCATED_PAGE 指示），则重复整个操作，否则退出。

最后，如果一切顺利，我们通过 folio_mark_accessed 标记该页簇为已访问（参见回收章节中的清单 11-11 对该函数的讨论），因为这次页缓存访问表明文件已被主动访问。完成此操作后，我们返回该页簇，此时它已存在于页缓存中且处于最新状态。

### 9.5.5 将页簇添加到页缓存

一旦为页缓存分配的页簇就绪，就需要将它们添加到页缓存中，并插入到相关 xarray 的正确位置。这由 `filemap_add_folio()` 执行，我们在清单 9-54 中对其进行考察（省略了超出范围的工作集逻辑）。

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
Listing 9-54: mm/filemap.c: filemap_add_folio()
```

请注意，我们跟踪最近被逐出的页簇用于工作集逻辑，该逻辑存储在 xarray 中包含的 value 字段中，这些字段引用“shadow”（影子）条目。这超出了本书的范围。

这会锁定页簇，然后调用 `__filemap_add_folio()` 执行繁重的工作，如果未发生错误，它也会清除锁；如果发生错误，我们则手动清除它。因此，在成功时，它返回的是已锁定的页簇。

<!-- page: 711 -->

最后，如果成功，我们通过 `folio_add_lru()` 将页簇添加到 LRU 中（有关详细信息，请参阅第 ?? 节的内存回收章节和清单 11-88）。

我们在清单 9-55 中考察 `__filemap_add_folio()`（省略了超出范围的工作集逻辑、调试断言、大页、跟踪、统计和 cgroup 逻辑）。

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
Listing 9-55: mm/filemap.c: __filemap_add_folio()
```

**注意** 对该函数的大部分讨论集中在与工作集检测以及作为该逻辑一部分使用的“shadow entries”（影子条目）相关的逻辑上。这超出了本书的范围，但由于它构成了该函数的很大一部分，如果不加以介绍将是失职的。为了简化起见，你可以转而关注 `xas_store()`，这是实际存储条目的函数调用，以及内存不足的边缘情况处理。

这建立了一个 `struct xa_state` 对象，以保留 `struct address_space` 页缓存条目在指定索引处的 xarray 状态。

我们特别小心地考虑较大的页簇大小，相应地增加要添加的页簇的引用计数，并建立其索引和 `struct address_space` 映射。

作为其中的一部分，我们通过 `xas_set_order()` 设置 xas 对象，以便在当前位置放置页簇顺序。这并不意味着该位置现有的条目具有相同的顺序，因此我们必须在后面显式检查这一点。

然后我们进入一个旨在处理高内存压力场景的循环，仅当 `xas_nomem()` 指示之前的分配因内存不足条件而失败时（例如在拆分现有的 xarray 条目时），该循环才会执行。

如果是这种情况，`xas_nomem()` 会尝试分配内存，如果成功则循环，否则如果内存不足则退出并指示此错误。

<!-- page: 713 -->

在正常情况下，此循环仅执行一次迭代。

这里的复杂性主要集中在工作集逻辑和处理较大的页簇大小上。如第 9.2 节所述，跨越多个索引的 xarray 条目（即较大的页簇大小）由更复杂的树结构组成，包括兄弟节点等。

结合被逐出的现有条目可能留下用于工作集计算的 value 条目这一事实，意味着我们必须在此处谨慎行事。

我们首先通过 `xa_get_order()` 确定该位置任何现有 xarray 节点的顺序。如果这超过了我们打算在该位置添加的页簇的顺序，我们必须对其进行拆分，以获得正确顺序的条目。

在此时，我们获取该条目的锁，然后通过 `xas_find_conflict()` 遍历任何现有条目。同样，我们在寻找“shadow”（影子）条目，即包含用于工作集逻辑的值的条目。

如果在我们要放置页簇的范围内发现的任何条目不是 value 条目，则存在冲突，我们指示 EEXIST 错误以表明这一点（仅当页簇的顺序大于 0 时，我们才考虑范围）。

如果我们确实在希望添加页簇的范围内发现了冲突条目，如果它超过我们所需的顺序，我们必须对其进行拆分。

最终，页簇通过 `xas_store()` 存储在 xarray 中，锁被消除，如果没有发生内存不足条件，我们继续处理错误。

重要的是，我们更新 `struct address_space->nrpages` 计数，以表明我们现在已添加了一个页表项（如果页簇的顺序大于 0，可能跨越多个页）。

这非常重要，因为该计数器在内核中被明确用于确定给定页缓存条目中实际存在多少页。

## 9.6 从磁盘读取页簇

数据实际从磁盘读取到页缓存主要有两种途径——预读，我们将在第 9.7 节中探讨；以及从磁盘读取单个页簇（可能以批量操作的形式进行）。本节将探讨后者。

有许多调用者要求我们从磁盘读取单个页簇。在探索内核如何通常访问页缓存页簇时，我们已经在第 9.5 节中检查了两种核心方法。

当通过 read() 系统调用读取页簇时，我们最终通过 filemap_get_pages() 批量读取页簇，如清单 9-44 和第 9.5.2 节所示。同样，filemap_fault() 也需要我们在必要时从磁盘读取，如第 9.4 节和清单 9-35 所述。

<!-- page: 714 -->

除此之外，还有许多文件系统、驱动程序和其他子系统的页簇访问最终会调用 do_read_cache_folio()（参见图 9-9 和清单 9-53），该函数在必要时从磁盘读取。

无论操作源自何处，页簇最终都是通过 filemap_read_folio() 从磁盘读取的，我们在清单 9-56 中对此进行了检查。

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
Listing 9-56: mm/filemap.c: filemap_read_folio()
```

### 我们要求传入此函数的页簇已经加锁，并准备好被写入。

该函数本质上是对 filler 的封装，filler 的类型为 filler_t，它指定了一个执行实际磁盘读取的回调，定义如清单 9-57 所示。

```text
493  typedef int filler_t(struct file *, struct folio *);
Listing 9-57: include/linux/pagemap.h: filler_t
```

该函数接受要读取的页簇、描述我们从中读取的打开文件的 struct file 对象，并在读取成功时返回错误代码或 0。

在调用此函数之前，我们清除该页簇的 PG_error 标志，假设任何此类先前错误都是暂时的。

<!-- page: 715 -->

如果 filler 回调返回错误，我们简单地将其转发给调用者。否则，我们等待锁被释放，此时页簇应该已被读取并处于最新状态（uptodate）。如果确实如此，我们返回零以表示没有发生错误。

否则，我们调用 shrink_readahead_size_eio() 以根据错误缩小预读大小，然后返回 EIO 以表示发生了错误。

最终，从磁盘的实际读取是文件系统特定的，因此我们在此不详细探讨。然而，无论实现如何，一旦数据被读取，页簇就会被解锁，并标记为 PG_uptodate 页标志，以指示数据已从磁盘正确读取。

这就是为什么在此函数中，我们可以睡眠等待页簇解锁，因为知道此时数据将被正确读取到页簇中（或指示发生错误）。

通常，当磁盘 I/O 完成时，会调用 page_endio()，我们在清单 9-58 中对此进行了检查。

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
Listing 9-58: mm/filemap.c: page_endio()
```

这分为两部分——读和写。在这两种情况下，如果发生错误，我们都会设置 PG_error 页标志；在写操作时，我们额外

<!-- page: 716 -->

通过 mapping_set_error() 在相关的 struct address_space mapping 对象中设置错误。

对于回写，我们调用 end_page_writeback()，它调用 folio_end_writeback()，后者封装了 __folio_end_writeback()，我们在回写章节的清单 ?? 中对此进行了探讨。

此处相关的是读的情况——我们使用生成的页标志宏辅助函数来设置/清除页标志，如果没有发生错误则设置 PG_uptodate，如果发生错误则清除它（并设置 PG_error）。在这两种情况下，我们都通过 unlock_page() 解锁页簇，该函数封装了 folio_unlock()。有关页簇锁定的更多细节，请参见第 9.11 节。

## 9.7 预读

预读（Readahead）是指将超出读取操作或文件支持的缺页异常所需范围的页读入页缓存的过程。这样做基于这样的假设：用户很可能想要访问顺序数据，因此在请求其前面的数据的同时提前读取这些数据会更有效率。

预读机制允许通过标记页簇来交错执行读取操作。当发生主要缺页异常（major fault，即需要阻塞调用进程直到数据能从磁盘读回）时，如果发生了预读，就会用 PG_readahead 标志标记该页簇。这样，当该页簇在次要缺页异常（minor fault，即页簇存在于页缓存中但尚未映射到进程）中被读取时，会再次触发预读。

前一种预读被称为“同步”预读，后一种被称为异步预读。当我们顺序读取数据时，每次在次要缺页异常中遇到 PG_readahead 标志时，我们就会启动下一批预读，并标记后续的页簇以 PG_readahead 标志，从而再次触发预读。

这使得后台异步预读操作能够持续进行，这意味着对于顺序访问，我们理想情况下可以完全避免主要缺页异常的发生，或者至少显著减少它们。

默认情况下，预读的最大页数由块设备信息对象（BDI）决定，具体由 struct backing_dev_info->ra_pages 指定。

可以通过对块设备文件（例如 /dev/sda1）使用 BLKRASET 命令的 ioctl() 调用来更改此参数（并使用 BLKRAGET 命令获取）。其默认值为 VM_READAHEAD_PAGES，在 bdi_alloc() 中设置。

此预读值也可以在 sysfs 目录 /sys/devices/virtual/bdi/<maj:min>/read_ahead_kb 中读取和设置（其中 maj 和 min 分别是主设备号和次设备号），或者更方便地通过 /sys/block/sda1/bdi/read_ahead_kb 进行设置（例如针对 /dev/sda1）。该值以千字节为单位指定。

您还可以使用 blockdev CLI 命令，通过 blockdev --getra /dev/sda1 获取以逻辑扇区（硬编码为 512 字节单位）表示的预读值。

<!-- page: 717 -->

例如针对 /dev/sda1，并使用 blockdev --setra 512 /dev/sda1 将预读设置为例如 512 个扇区（256 KiB）。

用户还可以进一步调节预读行为，使用 madvise() 或 posix_fadvise() 来提示文件将被顺序访问（分别通过 MADV_SEQUENTIAL 或 POSIX_FADV_SEQUENTIAL），或者提示文件将被随机访问，因此不应发生预读（分别通过 MADV_RANDOM 或 POSIX_FADV_RANDOM）。

因此，这允许维护三种不同的预读“模式”，这些模式在文件支持的内存映射（使用 VMA 标志）的 struct vm_area_struct (VMA) 级别或 struct file 级别（使用文件模式）上维护，如表 9-1 所示。

表 9-1：预读模式

```text
Mode          madvise() Flags posix_fadvise() Flags VMA Flags  File Mode
Random-Access MADV_RANDOM      POSIX_FADV_RANDOM     VM_RAND_READ FMODE_RANDOM
Normal         MADV_NORMAL      POSIX_FADV_NORMAL     -             -
Sequential      MADV_SEQUENTIAL  POSIX_FADV_SEQ        VM_SEQ_READ  -
```

预读本身由第 9.5 节中描述的用于读取页的常规 read() 或缺页异常机制发起，通过 filemap_get_pages() 实现，如清单 9-44 和第 9.5.2 节所示；或者由缺页异常发起，如 filemap_fault() 所示，如清单 9-35 和第 9.4 节所示；或者由自定义文件系统代码或其他需要它的内核机制直接访问。

有两种类型的预读：

同步预读 当发生主要缺页异常时执行，即页簇根本不存在于页缓存中。此时，我们应该尝试获取该页簇，并从该点开始发起预读。我们读入一些页簇，并建立一个“异步尾部”——除了我们立即读取的页簇之外，还有一组页簇，当用户访问同步预读页簇之一时，我们将读取这些页簇。我们用 PG_readahead 标志标记该页簇，异步预读使用该标志来确定何时执行此任务。我们在第 9.7.1 节中探讨同步预读。

异步预读 当发生次要缺页异常时执行，即

页簇存在于页缓存中但尚未被进程映射。当这种情况发生时，会检查已映射的页簇以确定其是否设置了 PG_readahead 标志。如果是，则执行异步预读；否则，不执行预读。我们在第 9.7.2 节中探讨异步预读。

我们在图 9-10 中检查预读在内核中经过的代码路径。

![Vector illustrations or tables on PDF page 717](../images/page-0717-vector-snapshot.png)

<!-- page: 718 -->

```text
read()
```
if not present in page cache if PG_readahead

```text
filemap_get_pages()
filemap_readahead()
```
page fault filesystem, huge filesystem

```text
page_cache_async_readahead()
page_cache_sync_readahead()                    filemap_fault()
```
major minor

```text
VM_SEQ_READ set                                                  if PG_readahead
page_cache_sync_ra()    do_sync_mmap_readahead()    do_async_mmap_readahead()    page_cache_async_ra()
FADV_WILLNEED
if FMODE_RANDOM/no RA
ondemand_readahead()
force_page_cache_ra()
```
fallback

```text
page_cache_ra_order()
do_page_cache_ra()
```
filesystem

```text
if no a_ops->readahead
read_pages()
a_ops->read_folio()
page_cache_ra_unbounded()
```
invokes

```text
a_ops->readahead()           readahead_folio()
```

图 9-10：预读调用路径

**注意** 此外还有一个 readahead() 系统调用，它调用 ksys_readahead()，其实现方式实际上是通过 vfs_fadvise() 执行指定 POSIX_FADV_WILLNEED 的 posix_fadvise() 调用。如图 9-10 所示，这最终会调用 force_page_cache_ra()，该函数通过 force_page_cache_readahead() 调用，而后者由 generic_fadvise() 调用。

在我们检查预读是如何执行之前，让我们先检查预读状态是如何延续的——struct readahead_control 对象贯穿预读调用，如清单 9-59 所示。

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

![Vector illustrations or tables on PDF page 718](../images/page-0718-vector-snapshot.png)

<!-- page: 719 -->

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
Listing 9-59: include/linux/pagemap.h: struct readahead_control
```

检查每个字段：

file 与预读操作关联的 struct file（如果确实有关联）。这些对象描述与进程关联的打开文件描述符（即使用户在内存映射文件后关闭了它，该对象仍然存在，因为它会被 mmap() 固定）。如果此字段存在，ra 字段通常是 struct file->f_ra 的指针。

mapping 我们正在为其执行预读的 struct address_space 页缓存对象。

ra 一个 file_ra_state 对象，用于跟踪与预读操作相关的统计信息，我们将在下文清单 9-61 中对其进行探讨。如果该操作关联了一个文件对象，这通常是指向 struct file->f_ra 的指针。

_index（内部）本次预读请求中第一页的页索引，

```text
relative to the struct address_space. Accessible via readahead_index() or
readahead_pos() if a byte offset is required.
```

_nr_pages（内部）本次预读请求中的页数。Ac-

```text
cessible via readahead_count() or readahead_length() if a byte count is re-
quired.
```

_batch_count（内部）我们读回的最后一个页簇的大小，以子页为单位。

```text
Accessible via reaahead_batch_count().
```

通常，struct readahead_control 对象由 DEFINE_READAHEAD() 宏进行初始化，如清单 9-60 所示。

```text
#define DEFINE_READAHEAD(ractl, f, r, m, i)                             \
struct readahead_control ractl = {                              \
.file = f,                                              \
.mapping = m,                                           \
.ra = r,                                                \
._index = i,                                            \
}
Listing 9-60: include/linux/pagemap.h: DEFINE_READAHEAD()
```

<!-- page: 720 -->

### 此操作按指定方式初始化 file、mapping、ra 和 _index 字段，并将 _nr_pages 和 _batch_count 字段清零。

### 我们考察由 struct file_ra_state 描述的文件预读状态，如清单 9-61 所示。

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
Listing 9-61: include/linux/fs.h: struct file_ra_state
```

### 逐一考察各字段：

### start 在 struct address_space 页缓存对象中，

### 预读起始位置的索引。

### size 本次预读中已读取的页数。

### async_size 从范围末尾开始，我们希望异步启动下一次预读尝试的页数。我们通过为该页簇打上 PG_readahead 标志来跟踪此状态（注意——仅当该页簇尚未存在于页缓存中时），该标志在次要缺页异常时被检查，并通过异步预读代码路径进行处理（参见第 9.7.2 节）。

### ra_pages 预读的最大页数，由

```text
struct backing_dev_info->ra_pages.
```

### mmap_miss 对于给定文件，缺页异常导致主要缺页异常的次数，表明预读发生了缓存未命中。我们在 do_sync_mmap_readahead() 中使用此值来决定是否完全放弃预读（如果未命中次数超过 MMAP_LOTSAMISS，即硬编码为每个文件 100 次缓存未命中，则我们放弃预读）。

<!-- page: 721 -->

### prev_pos 最近一次读取请求中的最后一个字节。

### 该类型在 file_ra_state_init() 中初始化，该操作在打开文件时执行，如清单 9-62 所示。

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
Listing 9-62: mm/readahead.c: file_ra_state_init()
```

该函数只是将 prev_pos 设置为无效值，并如前所述，从 BDI 字段 struct backing_dev_info->ra_pages 中获取 ra_pages 字段。

### 9.7.1 同步预读

由 filemap_get_pages() 源自 read() 跨越一个缓冲区大小的读取，因此涉及多个页簇，以及那些源自 filemap_fault() 包括单个页簇的缺页调入。

我们首先考察两者中概念上更简单的一种——由 filemap_fault() 处理的文件后备缺页异常。如果此处发生主要缺页异常，我们会通过 do_sync_mmap_readahead() 执行同步预读，相关内容见清单 9-63（省略了超出范围的透明大页处理）。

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
Listing 9-63: mm/filemap.c: do_sync_mmap_readahead()
```

该函数是缺页异常处理机制的一部分，因此执行时会持有 struct mm_struct->mmap_lock。由于该锁可能产生严重的竞争，我们需要具备在 I/O（例如从磁盘读取数据）发生时释放该锁的能力。在这种情况下，正在读入的文件必须被固定，即增加其引用计数，以防止该对象被释放。

<!-- page: 723 -->

因此，如果锁已释放且文件对象已被固定，该函数将返回指向该 struct file 对象的指针，并返回被固定的文件。有关更多详细信息，请参阅第 6.2 节。

我们看到使用 DEFINE_READAHEAD() 宏（如上文清单 9-60 所示）来定义 struct readahead_control，以便将其贯穿预读（readahead）调用，并指定使用 struct file->f_ra 作为 struct file_ra_state 状态。

放入 struct readahead_control 对象中的其他字段很直接——即发生缺页异常的文件、发生缺页异常的页簇所属的 struct address_space 页缓存对象，以及由 struct vm_fault->pgoff 指定的页簇在页缓存对象中的页偏移量。

首先，我们检查映射发生缺页异常的页簇的 struct vm_area_struct (VMA) 是否设置了 VM_RAND_READ 标志，这表明该映射将以随机方式访问，即非顺序访问。在这种情况下，继续执行预读没有意义，我们直接中止。

同样，如果 BDI 或用户指示最大预读页数为零，则无法执行预读，在此情况下我们也中止该操作。

#### 9.7.1.1 顺序缺页读取 接下来，我们确定将使用两种模式中的哪一种来执行预读——第一种是获取最大可能数量的预读页。当指定了 struct vm_area_struct (VMA) 标志 VM_SEQ_READ 时执行此操作，即指示顺序预读（用户已通过 madvise() 指定 MADV_SEQUENTIAL）。

在此情况下，我们尝试通过 maybe_unlock_mmap_for_io() 为 I/O 释放 struct mm_struct->mmap_lock（有关此操作的详细解释，请参阅缺页异常章节中的清单 ??），然后通过 page_cache_sync_ra() 继续执行预读操作，我们在下文清单 9-65 中对此进行了探讨，并指定要预读的最大页数，即 struct file_ra_state->ra_pages。

请注意，在此模式下，我们从文件内的当前偏移量开始执行预读。我们也不尝试跟踪是否错过了缺页异常，而是无条件地在此情况下执行预读。

当我们在此模式下执行预读时，这最终会导致“按需”预读调用 ondemand_readahead()，该函数启发式地确定如何调整预读大小。我们在下文清单 9-70 中对此进行了探讨。

#### 9.7.1.2 mmap 环绕预读 另一种模式不从文件内的当前偏移量开始，而是假设用户可能既向前也向后读取，因此在发生缺页异常的页簇周围进行读取。我们使用 struct file_ra_state->mmap_miss 字段来跟踪预读对此文件的帮助程度。

每次调用此函数时，都意味着发生了一次预读缓存未命中（否则我们就不会遇到主要缺页异常），因此我们递增 struct file_ra_state->mmap_miss 计数，除非它超过 MMAP_LOTSAMISS 限制乘以 10，此时达到上限。

<!-- page: 724 -->

每次发生缓存命中（即文件内的小缺页异常）时，此计数会递减。这发生在 do_async_mmap_readahead() 中。

如果在此阶段，我们超过了 MMAP_LOTSAMISS 限制（硬编码为 100 页），我们中止该操作。

否则，我们指定以最大预读大小进行预读，以文件内缺页异常的偏移量为中心，必要时限制到文件开头。与顺序情况一样，我们尝试通过 maybe_unlock_mmap_for_io() 释放 struct mm_struct->mmap_lock（如果可能），然后通过 page_cache_ra_order() 继续执行预读，如下文清单 9-77 所述。struct file_ra_state 对象的配置旨在执行如图 9-11 所示的预读，其中每个方块代表文件内的一个页簇，黑色方块表示发生缺页异常的页簇，灰色方块表示将设置 PG_readahead 标志的位置，即下次启动异步预读的位置。

预读位于我们预读的页范围中间，异步大小等于该范围的四分之一（使用整数向下取整）。

```text
ra->ra_pages
```

...

...

```text
vmf->pgoff
ra->async_size
```

图 9-11：mmap 环绕预读范围

#### 9.7.1.3 read() 同步预读 如果 filemap_get_pages()（参见清单 9-44 和第 9.5.2 节）作为 read() 操作的一部分被调用，且无法获取操作中的一批页簇中的任何一个，则它通过 page_cache_sync_readahead() 继续执行同步预读，指定请求的页簇数 req_count 等于尚未读取的页簇数量。我们在清单 9-64 中检查 page_cache_sync_readahead()。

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

![Vector illustrations or tables on PDF page 724](../images/page-0724-vector-snapshot.png)

<!-- page: 725 -->

```text
1209 static inline
1210 void page_cache_sync_readahead(struct address_space *mapping,
1211                  struct file_ra_state *ra, struct file *file, pgoff_t index,
1212                  unsigned long req_count)
1213 {
1214          DEFINE_READAHEAD(ractl, file, ra, mapping, index);
1215          page_cache_sync_ra(&ractl, req_count);
1216 }
Listing 9-64: include/linux/pagemap.h: page_cache_sync_readahead()
```

这通过上文清单 9-60 所示的 DEFINE_READAHEAD() 宏声明一个 struct readahead_control 对象以继续执行预读，其中 struct file_ra_state ra 参数已由 filemap_get_pages() 设置为指向 struct file->f_ra。

### 然后，该对象被传递给 page_cache_sync_ra()，我们将在下面的清单 9-65 中对其进行考察。

#### 9.7.1.4 共享同步预读 无论是缺页异常处理在指定 VM_SEQ_READ 时调用同步预读，还是 filemap_get_pages() 在一般执行同步预读时，最终都会调用 page_cache_sync_ra()，我们将在清单 9-65 中对其进行探索。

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

```text
699          ondemand_readahead(ractl, NULL, req_count);
700  }
Listing 9-65: mm/readahead.c: page_cache_sync_ra()
```

这首先检查文件是否设置了 FMODE_RANDOM 标志（即通过指定 POSIX_FADV_RANDOM 使用 posix_fadvise() 指定）。

通常，你会期望这意味着预读将被中止，直到 2010 年 Linux 2.6.33 中的提交 0141450f66c3: readahead: introduce FMODE_RANDOM for POSIX_FADV_RANDOM 之前，情况确实如此。

然而，人们发现，尽管文件被标记为随机访问，但由 read() 执行的读取只是调用了多次读取，而本可以在一次操作中读取所有内容。

这种逻辑与设置了 VM_RAND_READ 标志的文件后备映射上的缺页异常无关，因为这种情况会在到达此处之前被中止（在这种情况下，这种逻辑不会有用，因为文件后备映射确实可以随机访问，并且不是按缓冲区大小读取，而是由用户按页簇大小读取）。

当出现这种边缘情况时，我们通过 force_page_cache_ra() 强制预读，我们将在下面的清单 9-66 中对其进行考察。

我们还考虑了预读完全被禁用的情况——即 struct file_ra_state->ra_pages 被设置为零的情况。这可能是由于设备无法处理预读、发生了导致预读被禁用的错误，或者用户指定不应发生预读。请注意，我们在此不考虑 blk_cgroup_congested() 检查，因为这与 cgroup 相关，因此超出了本书的范围。

在预读被禁用的情况下，我们将自己限制为单个页簇，并执行强制预读，以便至少提供所需的最低页簇。

请注意，返回的任何页簇都不会立即被读取，而是异步调度 I/O。调用者必须处理尚未更新（uptodate）的页簇（无论是 read() 强制的还是缺页异常强制的预读都会这样做）。

在预读未被强制的常见情况下，我们通过 ondemand_readahead() 执行“按需”预读，我们将在下面的清单 9-70 中对其进行探索。

#### 9.7.1.5 强制预读 当由于文件设置了 FMODE_RANDOM 或预读完全被禁用而导致预读不应正常进行时，我们通过 force_page_cache_ra() 强制一种简单形式的预读，如下面的清单 9-66 所示。

```text
296  /*
297   * Chunk the readahead into 2 megabyte units, so that we don't pin too much
298   * memory at once.
299   */
300  void force_page_cache_ra(struct readahead_control *ractl,
301                  unsigned long nr_to_read)
```

<!-- page: 727 -->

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
Listing 9-66: mm/readahead.c: force_page_cache_ra()
```

如果 struct address_space->a_ops 地址空间操作（属于 struct address_space_operations 页缓存对象）未指定 readahead() 或 read_folio() 回调（后者在执行预读时，如果未指定前者则用作后备），则此函数将中止，因为在这种情况下预读根本无法进行。

### 否则，简单的预读形式将持续进行，直到所有请求的页都完成预读。

struct backing_dev_info->io_pages 字段决定了单次提交的 I/O 请求中最多可以读取的页数，从而为要读取的最大页数设定了上限（否则该上限由 struct file_ra_state->ra_pages 设定，其默认值为 struct backing_dev_info->ra_pages，但可以在其他地方被修改）。

我们将此值用作 nr_to_read 的上限，nr_to_read 指定了应该强制预读的页数。然后我们循环执行，每次最多读取 2 MiB 的数据块，使用 do_page_cahe_ra() 来完成繁重的工作。

<!-- page: 728 -->

### 9.7.2 异步预读

当发生轻微缺页异常（minor fault）时，即在执行缺页异常处理或 read() 强制的文件读取时找到了页缓存条目，且最近读取的页簇设置了 PG_readahead 标志，此时会执行异步预读。

这是由同步或异步预读逻辑在页簇上设置的，目的是在进一步的严重缺页异常（major fault）之前再次触发预读（从而交错执行预读操作）。重要的是要注意，在发生预读时，任何已经存在于页缓存中的页簇都不会被设置此标志。

对于在 filemap_get_pages() 中发生的由 read() 强制的轻微缺页异常读取操作（参见上文清单 9-44），会调用 filemap_readahead() 来处理异步预读，我们在清单 9-67 中对其进行考察。只有当页簇上设置了 PG_readahead 标志时，才会调用此函数。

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
Listing 9-67: mm/filemap.c: filemap_readahead()
```

正如预期，这使用 DEFINE_READAHEAD() 宏（如上文清单 9-60 所示）定义了 struct readahead_control 对象，但请注意，它显式地将 _index 字段设置为 struct folio->index，即将操作设置为从标记有 PG_readahead 的页簇开始并包含该页簇向前进行。

如果内核 I/O 操作 struct kiocb 状态变量 iocb 设置了 IOCB_NOIO 标志，我们必须中止并返回 EAGAIN 错误，因为显然我们即将执行 I/O。

然后我们将操作委托给 page_cache_async_ra()，指定从该页簇开始读取整个数据范围。我们在下文清单 9-69 中考察此函数。

**注意** 如上文围绕 filemap_get_pages()（参见清单 9-44）所述，如果被读取的页簇范围是页对齐的，并且我们只读取了文件的一部分，那么我们将读取范围之后的一个页簇，即包含 last_index。我们可能还会将此页簇标记为 PG_readahead，在这种情况下，我们将立即触发预读，调用 filemap_readahead()，其中 last_index 等于 struct folio->index，因此向 page_cache_async_ra() 传递 req_count 为 0。

对于缺页异常，只要这是第一次尝试处理该缺页异常，filemap_fault() 就会无条件地调用 do_async_mmap_readahead()。

<!-- page: 729 -->

它这样做时并不检查 PG_readahead，而是留给 do_async_mmap_readahead() 来执行。我们在清单 9-68 中考察此函数。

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
Listing 9-68: mm/filemap.c: do_async_mmap_readahead()
```

正如预期，这通过 DEFINE_READAHEAD() 宏（如上文清单 9-60 所示）定义了预读对象，保持了与上文 9.7.1 节中描述的同步预读相同的文件固定（pinning）逻辑。

如果 struct vm_area_struct (VMA) 映射指定了 VM_RAND_READ 标志或预读被禁用，则无事可做，我们直接退出。

否则，我们更新 struct file_ra_state->mmap_miss 字段，即使该页簇未指定 PG_readahead，也会减少未命中计数，因为发生轻微缺页异常这一事实本身就意味着缓存命中。

最后，如果指定了 PG_readahead，我们将继续执行异步预读，首先通过 maybe_unlock_mmap_for_io() 执行 struct mm_struct->mmap_lock 的释放操作，然后通过我们在下文清单 9-69 中考察的 page_cache_async_ra() 执行预读。

<!-- page: 730 -->

#### 9.7.2.1 共享异步预读 无论是由 read() 强制触发的预读，还是由缺页异常触发的预读，最终都会延迟到 page_cache_async_ra() 中处理，我们在下面的清单 9-69 中对其进行考察（省略了超出范围的 cgroup 逻辑）。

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
Listing 9-69: mm/readahead.c: page_cache_async_ra()
```

如果预读被禁用（表现为 struct file_ra_state->ra_pages 字段被设置为零），那么这里无事可做，我们将中止操作。

否则，我们会小心处理回写——PG_writeback 意味着 PG_reclaim 标志可能被设置，而 PG_readahead 复用了该标志位，因此在这种情况下，为了避免因该标志被意外设置而产生错误，我们将中止操作。

否则，我们将清除 PG_readahead 标志，因为我们即将处理它，并且不希望有竞争的异步预读操作开始。

最后，我们通过 ondemand_readahead() 将实际的预读延迟到按需预读中，我们在下面的清单 9-70 中对其进行探索。

### 9.7.3 按需预读

当发生异步预读，或者在存在 VM_SEQ_READ 标志的情况下发生由 read() 强制触发的同步预读（通过上述清单 9-44 中显示的 filemap_get_pages()）或由缺页异常强制触发的同步预读时，这将导致内核执行“按需”预读。

在这种情况下，内核被允许使用启发式算法来确定如何随着进程调整预读，而不是由调用者强制指定。

由于该函数相当复杂且依赖于启发式算法，我们将简要考察一个示例，说明预读对于一系列 se-

<!-- page: 731 -->

对尚未在页缓存中的超大文件执行连续的 read() 操作，每次读取 1 页，最大预读页数为 32 页，如图 9-12 所示。

...

...

同步 RA R

# 4 页

异步 RA R R ... ...

# 8 页 异步 RA R ... R ... ...

...

# 16 页 异步 RA ... R ... R ...

# 32 页

异步 RA ... ... R ... R ... ...

# 32 页

等等。

图 9-12：顺序单页读取的按需 read() 预读示例

请注意，虚线框表示尚未在页缓存中的页簇，阴影框表示当前正由 filemap_get_pages() 读取的页簇（参见清单 9-44），而 R 表示标记有 PG_readahead 标志的页簇。

正如我们稍后将详细分析的，鉴于最大预读页数为 32 页（这是典型的默认值）且每次仅读取单页，初始的同步预读被调整为 4 页。这是由 get_init_ra_size() 决定的（参见下文清单 9-76）。

第一个标记有 PG_readahead 的页簇偏移量为请求大小（在本例中为 1 页）。由于 filemap_get_pages() 在页对齐的情况下会额外读取最后一页之后的一个页（详见清单 9-44 周围的讨论），因此我们总是在同步预读之后立即触发第一次异步预读。

随后，这次异步预读将预读大小加倍至 8 页，这是由 get_next_ra_size() 规定的（参见清单 9-72）。

从此处开始，该过程持续进行，直到达到 32 页的最大预读大小。请注意，我们进入了一种模式：在处理与下一个预读块页簇相关的次要缺页异常（minor faults）开始时启动异步预读，从而在顺序读取过程中持续避免主要缺页异常（major faults），这正是设计意图所在。

即使用户关闭文件描述符并打开另一个读取同一文件的描述符（因此我们不再能访问 struct file->f_ra 中的 struct file_ra_state 对象），我们也能通过 page_cache_next_miss() 在遇到下一个 PG_readahead 时恢复此状态（参见下文清单 9-71 中的上下文）。事实上，即使是对于非首次发生的同步预读，我们也会尝试确定任何证据

![Vector illustrations or tables on PDF page 731](../images/page-0731-vector-snapshot.png)

<!-- page: 732 -->

通过 try_context_readahead() 进行基于上下文的顺序读取（参见下文清单 9-73）。

在所有情况下，按需预读（on-demand readahead）都会尽力读取页，只要存在任何顺序读取的迹象，因为将数据保留在内存中比等待从磁盘读取具有显著的性能优势。

正如我们在内存回收章节中探讨的那样，内核会非常迅速地读入页缓存数据，但在内存压力下也会同样迅速地回收这些数据，因此在这里大量读取是完全没问题的。

让我们详细考察执行按需预读的函数 ondemand_readahead()，我们从下文清单 9-70 开始分析。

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
Listing 9-70: mm/readahead.c: ondemand_readahead() prelude
```

我们首先从 struct readahead_control 对象中获取应继续进行的索引，如果提供了页簇，则获取页簇的阶（order）（如果提供了页簇，这意味着是异步预读）。我们还将可预读的最大页数（源自 struct file_ra_state->ra_pages）存储在 max_pages 中。

然后我们检查以确保请求的预读大小是否超过最大页数。如果是，这不被视为硬性限制，而是使用 struct backing_dev_info->io_pages 字段（指示在单次 I/O 操作中可获取的最大最优页数）作为最大页数。

一旦我们建立了一些初始状态，我们就开始尝试启发式地确定我们在预读中的位置以及如何继续，我们在清单 9-71 中对此进行探讨。

<!-- page: 733 -->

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
Listing 9-71: mm/readahead.c: ondemand_readahead() heuristics
```

对于预读处于文件起始位置的情况，我们有特殊的处理逻辑，因此如果预读索引为 0，我们将立即进入该分支。

接下来我们考虑异步预读的情况——我们期望异步预读恰好在范围结束前 struct file_ra_state->async_size 页处触发（参见图 9-11 的示例）。在此示例中，我们命中了异步预读，并为下一次预读做准备。

在此情况下，我们继续执行预读，将下一次预读的偏移量设置为紧接在上一次预读填充的页簇之后，将异步大小设置为等于预读大小（即将其放置在下一批预读的起始位置），并通过 get_next_ra_size() 获取新的预读大小，我们将在清单 9-72 中对此进行考察。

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

![Vector illustrations or tables on PDF page 734](../images/page-0734-vector-snapshot.png)

<!-- page: 735 -->

```text
364          return max;
365  }
Listing 9-72: mm/readahead.c: get_next_ra_size()
```

这完全是启发式的：如果大小小于最大可能值的 1/16（意味着最多需要 2 次放大操作才能超过此阈值），则将预读大小放大 4 倍；如果小于或等于最大预读大小的一半，则将其加倍；否则设置为最大预读大小。

请注意，由于我们现在将执行此次预读，当遇到下一个块开头且设置了 PG_readahead 标志的页簇时，所有预读页应当已经就位，因此我们不应遇到主要缺页异常（major faults）。

如果我们确实遇到了主要缺页异常（可能是由于访问了预读范围之外的页簇，或者是由于交错读取所致），struct file->f_ra 将被重置。

在这种情况下，我们可能会遇到 PG_readahead 标志，但它出现在非预期的位置。在此情况下，folio 参数将由调用方的异步预读处理器设置，因此我们可以显式地检查它。

在这里，我们尝试通过 page_cache_next_miss() 启发式地确定下一个块应该位于何处，该函数会扫描页缓存，查找从当前点开始不存在的页。

如果未找到，或者其位置超出了最大预读页数，我们将中止操作。

否则，我们将使用这种启发式获得的信息，以与在预期位置发现该信息完全相同的方式设置下一次预读。

接下来我们考虑请求者请求的页数超过最大页数的情况（即使考虑了应用于 struct backing_dev_info->io_pages 的增加量），我们将这种情况视为初始预读，我们将在下文探讨。

struct file_ra_state->prev_pos 字段在 filemap_read() 中的每次读取时都会更新，以指示最后一次由 read() 强制执行的读取位置。如果这是 0 或 1 页之前，我们再次将其视为初始预读，因为这暗示了顺序缓存未命中（sequential cache miss）。

这可能是由一系列单页的 read() 调用引起的，这些调用构成了顺序读取，从而暗示基于此进行预读在此处是有意义的。

最后，我们完全采用启发式方法，并付出巨大努力来确定是否存在暗示顺序读取正在进行的痕迹，通过 try_context_readahead() 实现，我们将在下面的清单 9-73 中对此进行考察。

```text
424  static int try_context_readahead(struct address_space *mapping,
425                                   struct file_ra_state *ra,
426                                   pgoff_t index,
427                                   unsigned long req_size,
428                                   unsigned long max)
429  {
```

<!-- page: 736 -->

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
Listing 9-73: mm/readahead.c: try_context_readahead()
```

这利用了 count_history_pages()（我们将在下面的清单 9-74 中考察）来确定从 index - 1 到 index - max 范围内有多少页存在于页缓存中，以此作为连续缓存页的估计值，从而指示顺序读取模式。

如果该大小小于请求的大小，我们接受这不是顺序读取模式。

否则，我们接受这一判断。如果 size 中缓存的页数等于或超过索引（即文件中的偏移量），这表明从文件开头到当前位置的条目已存储在页缓存中，这强烈暗示这是一次对整个文件的读取，此时 size 会加倍，以增加我们即将建立的预读量。

然后，我们设置 struct file_ra_state 的字段，使得我们从当前索引开始，读取我们已确定之前被连续读取的组合大小（可能已加倍）和请求的大小（最大不超过最大预读大小），并确定我们将在该块的末尾触发下一次异步预读。

```text
Examining count_history_pages() in Listing 9-74:
406  /*
407   * Count contiguously cached pages from @index-1 to @index-@max,
408   * this count is a conservative estimation of
409   *      - length of the sequential read sequence, or
```

<!-- page: 737 -->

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
Listing 9-74: mm/readahead.c: count_history_pages()
```

这使用 page_cache_prev_miss() 向后扫描描述 struct address_space 页缓存对象的 xarray，返回从 index - 1 开始第一个不在缓存中的条目的索引。

从 index - 1 中减去该值即可得到连续范围。最后，在所有这些启发式规则应用完毕后，我们继续实际执行预读，如下面的清单 9-75 所示。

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

```text
667                          ra->async_size = max_pages >> 1;
668                    }
669           }
670
671          ractl->_index = ra->start;
672          page_cache_ra_order(ractl, ra, order);
673  }
Listing 9-75: mm/readahead.c: ondemand_readahead() readahead invocations
```

如果未能检测到顺序预读，则我们将此视为随机读取，并委托给 do_page_cache_ra() 执行预读，指定零前瞻且不修改预读状态。

如果需要执行初始预读，我们将起始位置重置为当前索引，并通过启发式函数 get_init_ra_size() 确定预读大小，我们在下面的清单 9-76 中对其进行考察。

我们将执行下一次异步预读操作的位置（由 struct file_ra_state->async_size 指定）设置为等于从末尾开始的新确定大小的页数（如果该大小超过请求的大小），或者如果不是，则偏移请求的大小。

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
Listing 9-76: mm/readahead.c: get_init_ra_size()
```

这启发式地确定大小等于请求大小向上取整到最近的 2 的幂并平方，如果小于或等于最大预读大小的 1/32，则乘以 4；如果小于或等于最大预读大小的 1/4，则乘以 2；否则直接设置为最大预读大小。

<!-- page: 739 -->

然后，代码落入 readit 标签，在那里执行顺序预读，这与上面其他逻辑调用此处的相同逻辑一致。

有一个额外的检查，以查看我们是否可以合并下一个异步预读点，如果可以则执行合并（注意，我们将下一个 PG_readahead 放置在下一个预读块的起始位置，或者如果受最大预读页数限制，则放置在其中间）。

最后，我们设置 struct readahead_control 的预读索引，并将实际的预读委托给 page_cache_ra_order() 函数，我们在下面的清单 9-77 中对其进行探索。

### 9.7.4 通用预读代码

最终有两个函数被调用以执行向页缓存的预读：`page_cache_ra_order()`（我们在下面的清单 9-77 中对其进行考察）和 `do_page_cache_ra()`（我们在清单 9-78 中对其进行考察）。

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
Listing 9-77: mm/readahead.c: page_cache_ra_order()
```

该函数使用 `mapping_large_folio_support()` 来确定是继续执行还是回退到备用方案。这超出了本书的范围，且仅当文件系统启用了大页簇（large folio）支持时才适用，而只有少数文件系统支持此功能。无论如何，它仅在透明大页（transparent huge page）功能可用时才相关，这使得该函数超出了本书的范围，因此此处仅作为信息参考包含在内。

我们注意到，备用方案以及强制预读都使用 `do_page_cache_ra()` 来执行预读，我们在清单 9-78 中对其进行考察。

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
Listing 9-78: mm/readahead.c: do_page_cache_ra()
```

如果从 `page_cache_ra_order()` 回退，`lookahead_size` 参数将被设置为 `struct file_ra_state->async_size`；否则，无论是在 `ondemand_readahead()` 中执行随机预读时（参见清单 9-75），还是通过 `force_page_cache_ra()` 执行强制预读时（参见清单 ??），它都将被设置为零。

该函数首先检查文件是否已被截断，即大小为零。如果是，则中止。同样，如果起始索引（设置为 `struct readahead_control->_index`）超过了文件中给定大小的最后一页数据，我们也中止。

最后，要读取的页数受文件大小限制，然后将实际的预读操作委托给 `page_cache_ra_unbounded()`，我们在下面的清单 9-79 中对其进行考察。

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
Listing 9-79: mm/readahead.c: page_cache_ra_unbounded()
```

该函数执行了将页簇分配并放入页缓存的核心工作，随后触发底层块设备将数据读取到这些页簇中。

我们使用 `readahead_gfp_mask()` 来确定执行物理内存分配时使用的 GFP 标志，该函数利用 `mapping_gfp_mask()` 来确定适用于 `struct address_space` 映射的标志，同时指定 `__GFP_NORETRY` 和 `__GFP_NOWARN`，以防止在此处的分配失败时进行重试或发出警告。有关更多详细信息，请参阅物理内存章节中的第 2.6 节。

我们还利用 `memalloc_nofs_save()` 来隐式防止在此处的分配中设置 `__GFP_FS`，以避免死锁。同样，有关此问题的更多详细信息，请参阅物理内存章节。

我们通过 `filemap_invalidate_lock_shared()` 获取该操作的失效锁（之后通过 `filemap_invalidate_unlock_shared()` 释放），以防止竞争操作执行任何可能的失效操作从而产生干扰。

然后，我们遍历与页缓存 `struct address_space` 对象关联的 xarray 中的每个页，首先检查是否处于页簇实际上已经存在于页缓存中的状态。

如果是这样，我们通过 `read_pages()`（参见下文清单 9-80）继续执行这些页的 I/O，并相应地更新索引计数以计入已读取的页，然后继续循环。

否则，我们通过 `filemap_alloc_folio()` 分配一个 order-0 的页簇（更高阶的页簇由 `do_page_cache_ra()` 处理，其逻辑超出了本书的范围），然后通过

<!-- page: 744 -->

`filemap_add_folio()` 将其添加到页缓存中（有关更多详细信息，参见第 节中的清单 9-54）。请注意，该函数返回已加锁的页簇，准备向其写入数据。

如果将页簇添加到页缓存失败，我们降低其引用计数，并以与页已存在时相同的方式尝试通过 `read_pages()` 读取数据到页中，并继续循环跳过已读取的页。

接下来，我们看到设置 `PG_readahead` 标志的代码，如果索引等于要执行的预读大小减去预读前瞻大小（lookahead size）。

**注意** 为了完整性，我们注意到在 `page_cache_ra_order()` 调用的 `ra_alloc_folio()` 中，对于更高阶的情况也会设置此标志——同样，这超出了本书的范围，因此我们不再深入探讨。

完成此操作后，我们使用 `read_pages()` 启动物理预读，如下文清单 9-80 所示。

### 9.7.5 物理预读

为了预读目的而从磁盘读取数据的实际物理操作由 read_pages() 执行，我们在清单 9-80 中对其进行考察（省略了作用域外的块设备 plug 逻辑和一个多余的 bug 检查）。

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

```text
175                    }
176          } else {
177                  while ((folio = readahead_folio(rac)) != NULL)
178                          aops->read_folio(rac->file, folio);
179           }
...
184  }
Listing 9-80: mm/readahead.c: read_pages()
```

我们首先通过 readahead_count() 检查 struct readahead_control->_nr_pages，如果此值为零，则没有可执行的操作，我们中止。

然后我们确定如何继续——如果文件系统提供了 struct address_space->a_ops 地址空间操作，且 struct address_space_operations 类型指定了一个 readahead() 处理程序，则我们使用它来促使文件系统执行实际的预读，将数据读取到每个页簇中。

如果没有提供，则我们回退到使用 readahead_folio() 获取范围内的每个页簇，然后调用单独的 struct address_space_operations->read_folio 调用来手动执行预读。

如果文件系统无法预读所有页簇，我们手动遍历剩余的页簇，并通过 filemap_remove_folio() 将它们从页缓存中完全移除（有关更多详细信息，请参见第 9.9 节中的清单 9-88）。

在这种情况下，我们确保更新 struct file_ra_state->async_size 值，使其在预读范围内保持有效。

文件系统指定的 struct address_space_operations->read_folio 处理程序通常首先使用 readahead_folio() 来获取页簇，我们的回退处理程序也是如此，因此我们在清单 9-81 中对其进行考察。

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

```text
Listing 9-81: include/linux/pagemap.h: readahead_folio()
```

这仅仅是将繁重的工作委托给 __readahead_folio()，并在完成后降低页簇的引用计数以解除其固定。我们在清单 9-82 中考察 __readahead_folio()（省略了一些分散注意力的 bug 检查）。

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
Listing 9-82: include/linux/pagemap.h: __readahead_folio()
```

所有操作都以由 struct readahead_control->_batch_count 字段确定的粒度执行，该字段在每个实例中由前一个页簇的大小设置。

这是因为预读状态被设置为指向我们当前正在加载的页簇，因此在下一次迭代中，我们必须知道前一个页簇的大小，以便跳过它并到达下一个页簇。

这简单地使用 xa_load() 从页缓存中在当前预读索引处获取页簇，如果我们超出了预读的大小，则返回 NULL。

因此，这允许我们在迄今为止看到的循环中使用此函数来遍历预读范围内的每个页簇。

## 9.8 缺页环绕（Fault-Around）

为了最小化将内存调入（faulting in）所花费的时间，缺页异常机制会在 do_read_fault() 中对读缺页执行“缺页环绕”（fault-around）。

重要的是，这仅执行次要缺页（minor faults），即批量调入已经存在于页缓存中的内存，并跳过任何需要主要缺页（major fault）的情况。

<!-- page: 747 -->

我们在第 6.5 节的缺页异常章节中讨论了这种缺页机制，但让我们回顾一下 do_fault_around()（之前已在清单 6-28 中展示），为了方便起见，这里在清单 9-83 中再次列出。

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
Listing 9-83: mm/memory.c: do_fault_around()
```

从广义上讲，如果文件系统支持，这将读取并调入缺页地址周围最多 fault_around_bytes（可通过 /sys/kernel/debug/fault_around_bytes sysfs 可调参数配置）的数据。

默认情况下，如果页大小为 4 KiB（如在 x86-64 架构中），这相当于 64 KiB 或 16 个页。我们将范围的起始地址对齐到缺页环绕大小，然后调入包含缺页地址的所请求数量的页（例如，地址 0x1000 将调入范围 0 到 0xf000（含）内的页）。然后我们将此限制在虚拟内存区域（VMA）和页表边界内，以避免获取锁时出现任何问题，并避免由此产生的复杂性。

我们在缺页异常章节中对此进行了更详细的讨论，请参阅第 6.5 节以获取此代码的详细解释，我们将在那里进行更深入的探讨。

在这里，我们将重点放在 struct vm_area_struct（VMA）的 vm_ops->map_pages() 函数上，该函数在此处执行繁重的工作（它是 struct vm_operations_struct 回调的一部分）。

与读取数据和处理文件映射缺页异常解析一样，文件系统可以自由地做任何事情，但通常使用库函数，在这种情况下是 filemap_map_pages()。我们在清单 9-84 中检查此函数（省略了超出范围的大页和硬件中毒处理）。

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
Listing 9-84: mm/filemap.c: filemap_map_pages()
```

<!-- page: 750 -->

经过一些初始化，并通过 XA_STATE() 建立 xarray struct xa_state 对象，将其初始化为指向所寻找页簇的第一个页偏移。

我们使用 first_map_page() 获取范围内的第一个页簇，我们在清单 ?? 中对其进行检查。

```text
3306 static inline struct folio *first_map_page(struct address_space *mapping,
3307                                            struct xa_state *xas,
3308                                            pgoff_t end_pgoff)
3309 {
3310          return next_uptodate_page(xas_find(xas, end_pgoff),
3311                                    mapping, xas, end_pgoff);
3312 }
Listing 9-85: mm/filemap.c: first_map_page()
```

这调用了 next_uptodate_page() 辅助函数，我们稍后将在清单 9-87 中对其进行检查。

我们使用 xas_find() 向其提供一个页簇，指定我们希望找到直到并包括 end_pgoff 的下一个页簇。

在循环的后半部分，我们利用 next_map_page()，我们在清单 ?? 中对其进行检查。

```text
3314 static inline struct folio *next_map_page(struct address_space *mapping,
3315                                           struct xa_state *xas,
3316                                           pgoff_t end_pgoff)
3317 {
3318          return next_uptodate_page(xas_next_entry(xas, end_pgoff),
3319                                    mapping, xas, end_pgoff);
3320 }
Listing 9-86: mm/filemap.c: next_map_page()
```

这大致等同于 first_map_page()，只是它使用了 xas_next_entry()，这是 xas_find() 的内联、更高效版本，用于查找下一个条目。

这些函数都只是辅助函数，用于在此范围内查找页缓存中下一个 PG_uptodate 页簇，即下一个存在且有效的页簇。

我们稍后将回到 next_uptodate_page()，在此期间先检查使用它的逻辑。

如果 first_map_page() 未能找到页簇，则意味着在指定范围内页缓存中没有合适的页簇，我们直接中止。

否则，我们将地址确定为 VMA 的起始地址减去 start_pgoff 与 struct vm_area_struct->vm_pgoff 字段之间的差值。这看起来可能有些奇怪，但考虑到 mremap() 实际上可以在保持相同的 struct vm_area_struct->vm_pgoff 的同时移动 VMA，即使该值不再有效，以避免不必要地更新反向映射数据结构（更多细节请参见第 8.2.3 节）。

<!-- page: 751 -->

这模仿了 linear_page_index() 中的逻辑，有关此处的进一步讨论，请参见清单 7-23 周围的讨论。

获得此地址后，我们通过 pte_offset_map_lock() 获取围绕 PTE 页表的锁（有关页表和锁定的详细信息，请参见虚拟内存章节）。

获取此锁后，我们能够操作 PTE 条目，从而在此处非常快速地直接执行小缺页异常操作。

我们循环执行，在每次迭代中调用 next_map_page()（参见清单 ??）以获取下一个有效页。

请注意，在此阶段，first_map_page() 或 next_map_page()（两者都调用 next_uptodate_page()）已经增加了引用计数并获取了页簇的锁，同时确保其稳定且未被截断，并且是最新的（uptodate）。

如果页簇的大小大于 order-0，我们实际上可能会多次遇到同一个页簇，查找函数只是简单地每次递增索引。因此，我们在每次循环开始时通过 folio_file_page() 确定当前索引处的 struct page 子页。

我们跟踪 struct file->f_ra struct file_ra_state->mmap_miss 预读计数器，并在操作完成后更新它。

然后我们更新偏移量，以考虑到这可能是较大页簇内的子页这一事实，然后确定相关的 PTE 是否为空——只有当 PTE 为空时才能继续，否则我们移动到下一页。

如果缺页异常状态字段 struct vm_fault->address 已经设置为目标地址，这表明文件系统特定的缺页异常处理程序已经安装了一个地址，因此我们将返回值设置为 VM_FAULT_NOPAGE 以指示这一点。

在此阶段，我们执行实际的 PTE 设置，使其指向找到的页，即通过 do_set_pte() 执行小缺页异常（有关此函数的详细探索，请参见第 6.8 节中的清单 6-35）。

对于需要它的架构（x86-64 不需要），我们通过 update_mmu_cache() 指示该页表已更新。由于我们要求 PTE 条目在继续之前必须为空，因此无需执行任何 TLB 操作。

完成此操作后，我们解锁 struct folio 并循环到下一页进行检查。

请注意，我们只在循环完成后才解锁 PTE——请记住，我们确保不跨越页表边界，因此对于单个 PTE 只需获取一次此锁。

现在我们已经检查了此函数的核心逻辑，让我们回到清单 9-87 中的 next_uptodate_page()。

```text
3265 static struct folio *next_uptodate_page(struct folio *folio,
3266                                         struct address_space *mapping,
3267                                         struct xa_state *xas, pgoff_t end_pgoff
)
3268 {
3269          unsigned long max_idx;
```

<!-- page: 752 -->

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
Listing 9-87: mm/filemap.c: next_uptodate_page()
```

这是一个有用的辅助函数，它执行所有必要的维护工作，以检查页簇是否为最新（uptodate）、稳定且适合被引用，同时获取其引用计数并对其进行加锁，执行所有必要的操作并处理可能出现的所有边缘情况。

请注意，此函数尝试获取页簇的锁，如果存在争用，则跳过该页簇。缺页异常环绕（fault around）逻辑旨在作为一种尽力而为的优化，因此我们不会等待锁变得可用。

<!-- page: 753 -->

该函数从页缓存接收一个存在的页簇，我们执行 do/while 循环，以便在发现此页簇不合适时可以检查下一个。

我们通过 xas_retry() 覆盖 xarray 条目指示必须重试查找的情况，如果是这种情况，我们就这样做。然后我们通过 xa_is_value() 确定条目包含的是值而不是指针（这将指示页簇已被驱逐），如果是这种情况，我们同样继续到下一个页簇。

在尝试获取引用之前，我们进行快速检查，以查看页簇是否已经加锁，如果没有，则我们通过 folio_try_get_rcu() 尝试获取页簇锁。如果任一失败，则我们检查下一个页簇。

我们通过 xas_reload() 检查页簇是否已移动或拆分，如果是，我们减少引用计数并检查范围内的下一个页簇。

接下来我们执行关键检查——通过 folio_test_uptodate() 确定页簇是否为最新（uptodate）。如果不是，则它尚未从磁盘读回，因此不能使用。请注意，我们在获取锁之前执行此操作以提高速度，我们将在获取锁后重新检查此项。

然后我们仔细检查页簇是否被标记为 PG_readahead 标志。如果是，这表明在读取此页簇时，应执行进一步的预读。由于我们无法在此处执行此操作，我们减少引用计数并检查下一个页簇。

随后，我们尝试通过 folio_trylock() 获取页簇锁。如果失败，则表明存在锁竞争，我们将递减引用计数并检查下一个页簇。

在获取锁之后，我们检查以确保 struct folio->mapping 字段与我们试图访问的 struct address_space 页缓存对象相匹配。如果不匹配，这表明发生了截断（truncation），因此我们解锁该页簇并检查下一个。

同样，我们在持有锁的情况下再次执行 PG_uptodate 检查，以确保在我们获得锁之前该标志未被设置。

最后，我们执行一项健全性检查，以确保文件大小未发生变化，从而避免导致当前索引在页簇内无效；如果文件大小已变化，则中止操作。

如果所有检查均已完成，我们返回该页簇。如果循环遍历了整个范围但未找到任何内容，则我们返回 NULL，最终由 filemap_map_pages() 通过退出其自身的循环来处理此场景。

## 9.9 移除页缓存条目与截断

从页缓存中移除页簇涉及许多活动部件，因为必须考虑页簇的用途——重要的是，这涉及使用反向映射来解除页簇的映射，因为可能有任意数量的用户当前已映射了页缓存页簇。我们将在第 9.9.3 节中探讨这一点。

然而，我们在第 9.9.1 节中首先探讨从页缓存中移除页簇的基本机制，因为考虑到上述因素后，与位于其上方的机制相比，这一过程相对直接。

<!-- page: 754 -->

因此，我们在第 9.9.2 节中检查通过截断（即调整文件大小或删除文件，导致页簇不再存在于页缓存中）从页缓存中移除页簇的提供机制。

接下来，我们在第 9.9.4 节中检查通过 vm.drop_caches 可调参数丢弃缓存的机制是如何实现的，然后在第 9.9.5 节中探讨这如何完全将页簇从页缓存中驱逐。

### 9.9.1 从页缓存中移除页簇

一旦我们知道某个页簇应当被移除，从页缓存中移除该页簇最直接的方式是通过 filemap_remove_folio()，我们在清单 ?? 中对其进行检查（省略了一些无关的 inode 回收逻辑）。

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
Listing 9-88: mm/filemap.c: filemap_remove_folio()
```

请注意，此函数也被传统的 delete_from_page_cache() 函数所封装。

这要求传入的页簇必须已加锁，所有截断和页簇移除函数均如此。宿主 inode 被加锁，随后描述它的 xarray 也被加锁，我们通过 __filemap_remove_folio() 将其移除，我们在下面的清单 9-89 中对其进行检查。

```text
Finally this invokes filemap_free_folio() which invokes any custom
file system folio freeing logic in struct address_space->a_ops specifying a
struct address_space_operations handler for free_folio().
```

我们在清单 9-89 中检查 __filemap_remove_folio()（省略跟踪钩子）。

<!-- page: 755 -->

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
Listing 9-89: mm/filemap.c: __filemap_remove_folio()
```

这通过 filemap_unaccount_folio() 相应地更新统计信息，然后通过 page_cache_delete() 从关联的 xarray 中移除页簇并更新页簇，我们在清单 9-90 中对其进行检查（省略了超出范围的大页和 DAX 逻辑以及一个调试检查）。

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
Listing 9-90: mm/filemap.c: page_cache_delete()
```

这将页缓存条目替换为 shadow，该值可用于工作集逻辑以跟踪驱逐和重新故障（这超出了本书的范围），但在此实例中，我们无论如何都传入了 NULL。该值通过 xas_store() 设置。

### 我们还通过 xas_init_marks() 清除任何标记（例如回写/脏页等），因为该页簇已被移除。

最后，也是非常重要的一点，我们通过将 struct folio->mapping 字段设置为 NULL 来标记该页簇已被截断。内核的其他部分严重依赖此机制来检测页簇是否已被截断，同时也消除了从已被截断的页簇进行任何错误的反向映射遍历。

我们还更新 struct address_space->nrpages 计数，以指示该页簇已从描述页缓存条目的 xarray 中移除。

<!-- page: 756 -->

除了移除单个页簇外，还可以通过 delete_from_page_cache_batch() 批量从页缓存中移除页簇，我们在清单 9-91 中对此进行了考察（省略了跟踪钩子和超出范围的 inode 回收逻辑）。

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
Listing 9-91: mm/filemap.c: delete_from_page_cache_batch()
```

这与 __filemap_remove_folio() 的逻辑类似，只是使用 struct folio_batch 类型（有关此类型的更多信息，请参见第 11.7 节）以批量方式执行。

与之前一样，页簇的统计信息通过 filemap_unaccount_folio() 更新，并通过 filemap_free_folio() 调用任何文件系统自定义的释放逻辑。在单个页簇的情况下由 page_cache_delete() 扮演的角色，现在由 page_cache_delete_batch() 取代，我们在清单 9-92 中对此进行了考察（省略了超出范围的 DAX 处理和调试检查）。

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
Listing 9-92: mm/filemap.c: page_cache_delete_batch()
```

这从批次中的第一个页簇开始，遍历该范围内的所有页簇，直到检查的页簇数量等于批次中的数量为止。由于已经获取了页簇锁，我们受到保护，不会与截断操作发生竞争，但可能有新的页簇被插入到该范围内，这些

<!-- page: 758 -->

### 我们将其跳过，并在每个实例中断言正在检查的页簇等于我们在批次中预期的那个。

然后，我们将 struct folio->mapping 字段赋值为 NULL，并维护一个页簇页数的累计计数，以便在 struct address_space->nrpages 中进行递减，我们在操作结束时执行此递减。

### 9.9.2 页簇截断

文件系统和 Linux 内核有多种方式可以触发页缓存中的页簇截断。我们在图 9-13 中考察了不同的可能路径。

filesystem

```text
truncate_setsize()
```

filesystem filesystem

```text
truncate_pagecache()
truncate_inode_pages_final()
```

filesystem, block

```text
truncate_pagecache_range()
truncate_inode_pages()
```

filesystem, block

```text
truncate_inode_pages_range()
```

shmem shmem

```text
truncate_inode_folio()     truncate_inode_partial_folio()
truncate_cleanup_folio()
```

图 9-13：页簇截断代码路径

### 首先，我们考察清单 9-93 中的 truncate_setsize()。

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

![Vector illustrations or tables on PDF page 758](../images/page-0758-vector-snapshot.png)

<!-- page: 759 -->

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
Listing 9-93: mm/truncate.c: truncate_setsize()
```

这通过 i_size_write() 更新文件大小，如果文件被扩展，则通过 pagecache_isize_extended() 处理。我们关注的是文件缩小，因此不考察这些情况。

### 随后，截断操作委托给 truncate_pagecache()，我们在清单 9-94 中考察它。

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

```text
754          unmap_mapping_range(mapping, holebegin, 0, 1);
755  }
Listing 9-94: mm/truncate.c: truncate_pagecache()
```

这使用 unmap_mapping_range() 解除对已缩小部分（如果确实缩小了）的页簇映射，我们在第 9.9.3 节中考察该函数。

如注释所指出的，解除映射在截断前执行一次，在截断后执行一次，既是为了减少截断操作需要执行的操作数量，也是为了处理任何迟到的写时复制异常。

### 它将实际的截断操作委托给 truncate_inode_pages()，我们在清单 9-96 中考察它。

### 在考察它之前，我们先考察清单 9-95 中的 truncate_inode_pages_final()。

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

```text
488  }
Listing 9-95: mm/truncate.c: truncate_inode_pages_final()
```

此函数在 inode 被完全销毁之前调用，最终将截断操作（由于文件正在被删除，大小设置为零）委托给 truncate_inode_pages()，我们在清单 9-96 中考察它。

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
Listing 9-96: mm/truncate.c: truncate_inode_pages()
```

这调用了 truncate_inode_pages_range()，指定结束偏移量为无界。我们在清单 9-98 中考察此函数。

### 内核还提供了 truncate_pagecache_range()，我们在清单 9-97 中对其进行考察。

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
Listing 9-97: mm/truncate.c: truncate_pagecache_range()
```

这为文件系统提供了“打孔”（hole punch）文件的手段，即删除文件的部分内容，以便将其视为稀疏文件。当我们这样做时，必须解除打孔区域的映射，并在此范围内进行截断。

该函数通过 unmap_mapping_range()（参见清单 ??）在打孔范围内解除映射，并在 truncate_inode_pages_range() 中截断打孔范围，我们从清单 9-98 开始对其进行考察（省略了超出范围的实时调度器提示和调试检查）。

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
Listing 9-98: mm/truncate.c: truncate_inode_pages_range() Preface
```

<!-- page: 764 -->

正如注释所示，该函数执行两次遍历，我们将分别对每次遍历进行考察。它使用 struct folio_batch 类型以批量方式执行此操作（有关此数据类型的更多信息，请参见第 11.7 节）。

如果映射为空，我们无事可做，因此中止。否则，我们将 start 和 end 分别设置为要检查的范围的页对齐的包含边界和排除边界。

在开始第一次遍历之前，我们通过 folio_batch_init() 初始化页簇批次以开始批量操作，我们在清单 ?? 中考察第一次遍历。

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
Listing 9-99: mm/truncate.c: truncate_inode_pages_range() First Pass
```

我们使用 find_lock_entries()（参见第 9.5.1 节中的清单 9-40）在范围内查找页缓存条目，乐观地尝试锁定每个条目，跳过无法锁定或在此期间已被截断的条目。因此，这不会阻塞。

我们调用 truncate_folio_batch_exceptionals() 以移除批次中的“异常”条目。这些是已被逐出但留下了数据供内核中的工作集逻辑使用的页缓存条目。这超出了本书的范围，但简而言之，这些条目无效，应该被过滤掉。

对于每个有效的页簇，我们调用 truncate_cleanup_folio() 来执行实际的截断，我们将在清单 9-103 中回顾该函数。

截断完成后，我们通过 delete_from_page_cache_batch()（参见清单 9-91）将页簇从页缓存中移除（注意它们现在都已锁定）。

然后我们解锁每个页簇，并通过 folio_batch_release() 释放页簇批次对象。

当此第一轮处理完成后，我们继续处理指定范围中未对齐到页边界的部分，即部分截断（partial truncation）。在此范围内，我们简单地清零值，具体参见清单 9-100。

```text
363          same_folio = (lstart >> PAGE_SHIFT) == (lend >> PAGE_SHIFT);
```

<!-- page: 765 -->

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
Listing 9-100: mm/truncate.c: truncate_inode_pages_range() Partial Truncation
```

我们首先设置 `same_folio` 以指示范围的起始和结束是否位于同一个页内。随后我们会修正此值，以考虑高阶页簇（higher order folios）。

我们使用 `FGP_LOCK` 来指示应该锁定该页簇，并将其传递给 `__filemap_get_folio()` 以获取该页簇。如果当前存在锁竞争，这将等待锁可用。

获取页簇后，在调用 `truncate_inode_partial_folio()` 执行实际的主要工作之前，我们更新 `same_folio` 以考虑页簇可能是高阶的事实。

如果这是一个高阶页簇且我们无法将其拆分，我们会更新整体截断范围的起始位置（以及可能的结束位置）以跳过它（此行为超出了本书的范围）。

在此操作之后，我们解锁该页簇并释放其引用计数，然后对范围的结束位置执行相同的操作。

### 完成此步骤后，我们继续执行该操作的第二轮，我们在清单 9-101 中对此进行了探讨。

```text
401          index = start;
402          while (index < end) {
...
404                  if (!find_get_entries(mapping, index, end - 1, &fbatch,
405                                  indices)) {
406                          /* If all gone from start onwards, we're done */
```

<!-- page: 766 -->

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
Listing 9-101: mm/truncate.c: truncate_inode_pages_range() Second Pass
```

在这一轮中，我们通过 `find_get_entries()` 获取原始条目（参见清单 9-40 和第 9.5.1 节）。然后我们像之前一样继续处理。如果 `find_get_entries()` 失败（可能是因为所有条目都已被消除），那么如果操作部分完成，我们重新开始以确保获取所有内容，否则我们中止。

请注意，我们可能会遇到由前一轮删除的条目。我们依赖于这样一个事实：即使条目被删除，我们也会故意保留 `struct folio->index` 字段，以便正确跟踪范围内的索引（这些索引已由 `find_get_entries()` 放置在 `indices` 数组中）。

我们跳过非页簇指针条目，然后这次通过 `folio_lock()` 故意等待页簇锁可用（参见清单 9-137），接着通过 `folio_wait_writeback()` 等待任何回写完成（参见清单 9-146，以及第 9.11 节中关于页簇锁定的一般详细信息）。这确保了如果该页簇未被竞争性截断，它是稳定的，然后依赖 `truncate_inode_folio()` 执行实际的页簇截断和删除。

<!-- page: 767 -->

### 接下来我们检查清单 9-102 中的 truncate_inode_folio()。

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
Listing 9-102: mm/truncate.c: truncate_inode_folio()
```

这假设传入的页簇已被锁定，然后执行常规的截断操作（我们的意图是进行截断，如果其他人已经先处理了，那么我们就无事可做，并返回一个错误以表明这是意外情况）。

然后我们通过 truncate_cleanup_folio() 执行截断，我们在清单 9-103 中对其进行检查，并通过 filemap_remove_folio() 完全移除该页簇（参见列表 ??）。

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

```text
Listing 9-103: mm/truncate.c: truncate_cleanup_folio()
```

如果页簇当前已被映射（通过 folio_mapped() 推断的映射计数），我们通过 unmap_mapping_folio() 执行取消映射（参见清单 9-106）。

如果页簇具有私有状态，则表明可能存在文件系统需要失效的状态，在这种情况下，我们调用 folio_invalidate()，如果 struct address_space->a_ops 中类型为 struct address_space_operations 的地址空间操作指定了 invalidate_folio() 的处理程序，则调用该处理程序。

最后，我们有一些边缘情况处理——在移除标志之前，通过 folio_cancel_dirty() 撤销任何错误的 PG_dirty 标志。

### 最后，我们在清单 9-104 中检查 truncate_inode_partial_folio()（省略了超出范围的大页处理）。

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
Listing 9-104: mm/truncate.c: truncate_inode_partial_folio()
```

此函数处理被截断页簇中未对齐到页的部分。显然，在这种情况下，我们无法实际从页缓存中移除条目，因此我们改为将该范围内的数据清零。

我们首先确定文件内起始位置的偏移量，并将操作长度限制在页簇范围内，通过 folio_wait_writeback() 等待任何正在进行的回写（参见清单 9-146，以及第 9.11 节中关于此的更多内容），然后检查我们确实跨越整个页簇的边缘情况，在这种情况下，我们通过 truncate_inode_folio() 对其进行截断（参见清单 9-102）并退出。否则，我们通过 folio_zero_range() 将所需范围内的部分清零，然后完成与 truncate_cleanup_folio() 中相同的失效检查（参见上述清单 9-103 周围的讨论）。

最后，有一些与大页处理相关的逻辑，但这超出了本书的范围，因此我们不检查此函数的这部分。

### 9.9.3 解除页簇映射

截断操作的一个重要部分是处理当前已映射这些页缓存条目的进程。

我们通过简单地解除所有已映射页簇中所有被截断页簇的映射来处理此问题。

如果我们想要解除字节范围跨度内的页簇映射，我们会使用 unmap_mapping_range()，我们在清单 ?? 中对其进行考察。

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
Listing 9-105: mm/memory.c: unmap_mapping_range()
```

在执行一些确保不会发生溢出的善后工作后，该操作最终被委托给 unmap_mapping_pages()，我们在下文清单 9-107 中对其进行考察。

### 这通过 even_cow 参数化，以指示是否也应在此范围内解除写时复制页簇的映射。

如果我们希望解除单个页簇的映射，可以通过 unmap_mapping_folio() 来实现，我们在清单 9-106 中对其进行考察（省略了调试检查）。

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
Listing 9-106: mm/memory.c: unmap_mapping_folio()
```

我们为映射移除（称为“zap”）做准备，指定 ZAP_FLAG_DROP_MARKER 标志以指示我们要完全移除该页簇。

虽然我们在第 7.1.4 节中详细考察了 zap 的过程，但在本节中，我们将简要探讨这一主题，以便观察利用此功能解除页缓存条目映射的情况。

如果页缓存对象中根植于 struct address_space->i_mmap 的红黑树为空，则无需执行任何操作；否则，我们将操作委托给 unmap_mapping_range_tree()，我们在清单 9-108 中对其进行考察。

有关此树结构的更多详细信息，请参阅反向映射章节。接下来，我们考察执行页范围解除映射的 unmap_mapping_pages()。我们在清单 9-107 中对其进行考察。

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
Listing 9-107: mm/memory.c: unmap_mapping_pages()
```

这将操作委托给 unmap_mapping_range_tree()，并小心处理溢出场景（如果检测到溢出，则从起始位置开始解除映射）。

```text
We examine unmap_mapping_range_tree() in Listing 9-108.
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
Listing 9-108: mm/memory.c: unmap_mapping_range_tree()
```

这通过 vma_interval_tree_foreach() 迭代每个可能映射此页簇的 struct vm_area_struct (VMA) 对象（有关此操作的更多详细信息，请参阅反向映射章节中第 7.1.4 节的清单 7-42）。对于其中每一个，我们尝试通过 unmap_mapping_range_vma() 执行实际的解除映射操作，我们在清单 9-109 中对其进行考察。

<!-- page: 773 -->

```text
3482 static void unmap_mapping_range_vma(struct vm_area_struct *vma,
3483                  unsigned long start_addr, unsigned long end_addr,
3484                  struct zap_details *details)
3485 {
3486          zap_page_range_single(vma, start_addr, end_addr - start_addr, details)
;
3487 }
Listing 9-109: mm/memory.c: unmap_mapping_range_vma()
```

### 这简单地封装了 zap_page_range_single()，我们在清单 9-110 中对其进行考察（省略了超出范围的 MMU 通知器逻辑）。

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
Listing 9-110: mm/memory.c: zap_page_range_single()
```

这调用了 unmap_single_vma()（参见第 7.1.3 节中的清单 7-59），利用 tlb_gather_mmu()（参见第 7.1.2 节中的清单 7-54）执行 TLB 失效，并在 tlb_finish_mmu()（参见第 7.1.4 节中的清单 7-79）中完成 TLB 失效，同时使用 update_hiwater_rss() 相应地更新 RSS 内存使用的高水位线。

此时，所有映射了被截断映射的进程现在都将解除该映射，因此如果访问被截断范围内的文件，将会触发缺页异常。

<!-- page: 774 -->

### 9.9.4 丢弃缓存

vm.drop_caches 可调参数是一种机制，通过它内核可以“丢弃”（即释放）所有干净的页缓存页（也可以选择丢弃所有缓存的 slab 条目，但这超出了本章的范围）。

其典型用途是测量与 I/O 交互的程序的性能，并希望消除测量噪声，如清单 9-111 所示。

```text
$ echo 1 | sudo tee /proc/sys/vm/drop_caches
$ sudo sysctl vm.drop_caches=1 # alternative
```

Listing 9-111: drop_caches 接口的使用示例

在常规的生产系统中，用户通常不应执行此操作，因为当系统面临内存压力时（参见内存回收章节），缓存会被回收，因此清除这些缓存只会降低系统性能。

让我们来看看内核实现——该 sysctl 在 vm_table 对象中配置，与其交互被设置为由 drop_caches_sysctl_handler() 处理，如清单 9-112 所示。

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

```text
Listing 9-112: fs/drop_caches.c: drop_caches_sysctl_handler()
```

proc_dointvec_minmax() 函数简单地从 sysctl 调用中获取参数，这些参数用于确定如何继续执行。

如果用户传递的值设置了位 0，则清除页缓存。如果设置了位 1，则通过 drop_slab() 丢弃 slab 缓存。最后，设置位 2 会限制内核日志输出。

### 函数 iterate_supers() 对所有活动超级块执行一个函数，如清单 9-113 所示。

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
Listing 9-113: fs/super.c: iterate_supers()
```

<!-- page: 776 -->

super_blocks 列表是一个由 sb_lock 保护的全局变量，包含系统中的所有超级块（如图 9-1 所示），通过 s_list 字段连接在一起。

struct super_block->s_instances 字段是贯穿超级块的节点，将它们与 struct file_system_type 关联起来。如果它未被哈希化，因此不属于任何已知的文件系统，我们就跳过此条目。

我们在释放超级块列表锁 sb_lock 之前直接递增超级块的引用计数 s_count，以便在对超级块执行回调时不竞争此锁。

### 我们还会释放 s_umount 信号量，以防止在我们执行此操作时文件系统被卸载。

### 只有当 SB_BORN 标志被设置时，我们才会引用超级块，这表明文件系统已挂载。

操作完成后，我们通过 __put_super() 释放之前引用的超级块的引用计数（此操作被延迟，以避免需要安全地遍历列表）。

### 我们遍历的函数是 drop_pagecache_sb()，如清单 9-114 所示。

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

![Vector illustrations or tables on PDF page 776](../images/page-0776-vector-snapshot.png)

<!-- page: 777 -->

```text
47          iput(toput_inode);
48  }
Listing 9-114: fs/drop_caches.c: drop_pagecache_sb()
```

为了访问超级块的 s_inodes 列表，我们持有 struct super_block->s_inode_list_lock 锁，随后获取每个 inode 的 struct inode 锁。

如果 inode 处于“异常”状态，例如符合以下任一情况，则将其跳过：

- 其 i_state 设置了 I_FREEING 标志 – 这表明 inode 即将被释放，等待脏数据被回写。

- 其 i_state 设置了 I_WILL_FREE 标志 – 这表明 inode 即将被释放（即设置 I_FREEING 标志）。

- 其 i_state 设置了 I_NEW 标志 – 这表明 inode 是新创建的，可能会被错误地重复。只有当此标志被清除后，inode 才是稳定的，这用于解决 inode 创建过程中的竞态条件。

- 与 inode 关联的 struct address_space 页缓存对象未映射任何页（由 mapping_empty() 确定），且不需要重新调度 – 在此处释放 inode 将是多余的。

我们特别小心以避免 s_inode_list_lock 上的争用，因为在某些情况下可能会遍历许多此类对象，这可能导致软死锁（soft lockup），因此如果需要重新调度，我们继续执行（从而释放此锁）。有关详细信息，请参阅提交 c27d82f52f75: fs/drop_caches.c: avoid softlockups in drop_pagecache_sb()。

如果 inode 通过了这些测试，我们通过 __iget() 增加其引用计数，并释放其锁（因为现在它不会从我们脚下消失），同时也释放 struct super_block->s_inode_list_lock。

实际的缓存释放是通过 invalidate_mapping_pages() 完成的。我们特别小心地释放前一个 inode 的引用计数，以避免锁反转，并允许进程在释放锁的情况下通过 cond_resched() 重新调度（仅对没有完全抢占的内核相关）。

注 锁（顺序）反转发生在两个或多个已获取的锁在加锁和解锁之间的顺序被意外反转时，导致死锁。

我们在清单 9-115 中详细考察 invalidate_mapping_pages() 函数。

```text
550  /**
551   * invalidate_mapping_pages - Invalidate all clean, unlocked cache of one
inode
552   * @mapping: the address_space which holds the cache to invalidate
553   * @start: the offset 'from' which to invalidate
554   * @end: the offset 'to' which to invalidate (inclusive)
```

<!-- page: 778 -->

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
Listing 9-115: mm/truncate.c: invalidate_mapping_pages()
```

### 这将操作延迟到 invalidate_mapping_pagevec()，如清单 9-116 所示。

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
Listing 9-116: mm/truncate.c: invalidate_mapping_pagevec()
```

该函数每次通过一个 struct folio_batch 检索页簇（关于这些内容的更广泛讨论，请参见第 11.7 节），使用 find_lock_entries()。我们将在第 9.5.1 节和清单 9-42 中检查 find_lock_entries()，不过顾名思义，它在给定范围内查找与映射（即 struct address_space 对象）关联的页簇，这些页簇已被锁定（即应用了 PG_locked 页标志）。

我们还将讨论第 9.11 节中的页簇锁定，但大体上讲，这会导致任何同时对页簇执行操作的其他线程休眠，直到该页簇被解锁。

### 我们逐个处理现在已锁定的文件页簇，以便将它们从内存中逐出。对于每个页簇，我们：

- 处理返回的页簇批次中可能存在的异常条目，这些条目包含已逐出页簇的影子条目。这是

<!-- page: 780 -->

由 xa_is_value() 确定的（参见第 9.2 节），它检查返回的 xarray 条目是被标记为值还是指针。

- 尝试通过 mapping_evict_folio() 从页缓存中移除该条目（我们稍后将在清单 9-117 中检查此函数）。如果逐出失败，由于我们最初想要移除它，因此使该页簇失活以便其更快被回收是合理的，我们通过 deactivate_file_folio() 执行此操作（有关内存回收和活跃/非活跃页簇的更多信息，请参见第 11 章）。

最后，在处理完所有页簇后，我们通过 folio_batch_remove_exceptionals() 消除任何“异常”条目，以便能够将批次传递给 folio_batch_release()，后者最终通过 release_pages() 释放所有底层物理页。

**注** 引用“影子”和“异常”条目可能会让人困惑，但暂时你应该简单地略过这些点，并注意到这些是我们必须在此处处理的边缘情况。异常条目是“可扩展数组”（eXtensible Arrays，参见第 9.2 节）的产物，而影子条目是工作集逻辑的一部分（超出本书范围）。

### 9.9.5 页簇驱逐

在丢弃缓存时，使用 mapping_evict_folio() 函数来驱逐那些缓存已被丢弃的页簇。我们在清单 9-117 中对此进行了考察。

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
Listing 9-117: mm/truncate.c: mapping_evict_folio()
```

该函数假设传入的页簇已经加锁。如果页簇是脏页或正在进行回写，则无需执行任何操作，我们相应地中止该操作。在这两种情况下，如果在此阶段驱逐页簇，我们将面临数据丢失的风险。

<!-- page: 781 -->

我们还检查页簇是否被内核固定（pinned），即与仅被用户态引用时的预期相比，其引用计数是否升高。

如果页簇关联有私有数据，这意味着在此类无效化操作时必须应用自定义的释放逻辑，我们在 filemap_release_folio() 中执行此操作。

如果存在 struct address_space->a_ops->release_folio() 处理程序，则会调用它（该处理程序由文件系统通过 struct address_space_operations 对象指定，用于自定义处理）。

最后，通过 remove_mapping() 将页簇完全从页缓存中移除，该函数是用于在内存压力下移除页簇的内存回收逻辑的一部分，我们共享其逻辑。我们在内存回收章节的清单 ?? 中对此进行了考察。

## 9.10 缓冲区与块 I/O

虽然页缓存将文件操作与底层磁盘抽象开来，但最终橡胶必须接触路面，并且（如果不是基于 RAM 的映射）必须执行 I/O 才能实际从磁盘检索数据或将数据写入磁盘。通常，这是通过使用块设备来实现的。块设备是一种以块为粒度进行操作的存储设备。

块的最小大小为 512 字节，最大大小为基本页大小，在 x86-64 架构上为 4 KiB。因此，这被称为设备的块大小。

可以将块设备想象为一个块的数组，数组中每个块的索引被称为其块号。以这种方式抽象设备被称为逻辑块寻址（Logical Block Addressing, LBA）。

因此，我们必须能够在页缓存条目的页簇和它们所跨越的块的块号之间进行转换。

用于映射页内每个块的基本数据结构是 struct buffer_head。历史上，它既用于此映射，也用作块 I/O 操作的基本单元。

然而，在现代内核中，此数据结构仅用于映射目的，块设备的 I/O 操作则编码在 struct bio 对象中，我们将在第 9.10.5 节中对此进行介绍。

### 9.10.1 缓冲区头简介

struct buffer_head 数据结构编码了块与内存页之间的映射。

该数据结构是内核中一个不太受喜爱的角落，文件系统不必使用它们，但许多文件系统确实使用，尽管使用频率远低于过去。

缓冲区头的主要现代用途是将块（例如，大小可能为 512 字节，小于页大小）映射到页内的位置。存在用于此目的的替代机制，例如在 include/linux/iomap.h 头文件中实现的 iomap 功能-

<!-- page: 782 -->

### 性，但对此的讨论超出了本书的范围。

### 我们在清单 9-118 中考察 struct buffer_head。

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
Listing 9-118: include/linux/buffer_head.h: struct buffer_head
```

关键字段 b_state 包含一组描述缓冲区状态的 enum bh_state_bits 字段位集，如清单 9-119 所示。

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
Listing 9-119: include/linux/buffer_head.h: enum bh_state_bits
```

考虑 struct buffer_head 中的每个字段：

b_state 描述缓冲区的当前状态，即映射到关联磁盘块的内存区域，由如清单 9-119 所示的 enum bh_state_bits 标志的按位或组合位图组成。

b_this_page 如果块大小小于页大小，则需要多个缓冲区头来描述包含页数据的块。此字段用于将它们连接在一起，形成一个循环单链表。

b_page 块映射到的 struct page。

b_blocknr 此映射开始的块号。

b_size 映射的大小，以字节为单位。

b_data 一个便捷的字段，包含指向该块映射到页内偏移量的指针。内核通常使用直接映射并通过 set_bh_page() 使此操作变得简单。

b_bdev 对描述块设备的对象的引用，其类型为

```text
struct block_device.
```

b_end_io 当 I/O 完成时调用的回调，类型为 bh_end_io_t，签名为 void (bh_end_io_t)(struct buffer_head *bh, int uptodate)。调用时传入缓冲区头（buffer head）以及一个布尔值，指示 I/O 操作是否成功将块与磁盘同步。

b_private 一个 void * 用户定义字段，供 b_end_io 回调使用，以传递任何所需的额外状态。

b_assoc_buffers 一个 struct list_head 节点，使缓冲区头能够保留在另一个链表中。

b_assoc_map 该缓冲区和页所在的 struct address_space 页缓存映射对象。

<!-- page: 784 -->

b_count 此缓冲区头（buffer head）用户数量的原子引用计数。由 get_bh() 递增，由 put_bh() 递减。

b_uptodate_lock 一个锁，存在于 b_this_page 链表中的第一个缓冲区头内，用于在 I/O 完成时确保页内多个缓冲区之间的串行化，以便仅当所有块均为最新（up to date）时，才将底层页标记为 PG_updtodate。例如在 end_buffer_async_read() 和 end_buffer_async_write() 中使用，这两者均用作 b_end_io 回调。某些文件系统也将其用于相同目的。

缓冲区头通过 alloc_buffer_head()（经由 kmem_cache_zalloc()）从 slab 缓存中分配，并且始终附加到页簇的 struct folio->private 字段中。

并非每个页缓存页簇都需要附加缓冲区头，尽管具体如何操作取决于文件系统。然而，向页缓存的读取通常不会导致缓冲区头附加到页簇，但写入会，除非文件系统使用其他方法来跟踪写入。

这是因为读入页缓存的数据只有在组成页簇的每个块都被读取后，才对用户态可访问（由 uptodate 标志表示）。由于我们将实际的 I/O 操作封装在 struct bio 对象中（见下文第 9.10.5 节），该对象指定了完成时要调用的回调，因此我们消除了将块映射到页簇的需要，因为当读取完成时，此信息不再需要。

写入是不同的。这些是持续进行的，发生在页簇已提供给用户空间之后，并且在块级别上执行，因此我们需要某种机制来按块跟踪写入的当前状态。因此，如果文件系统使用缓冲区头，我们在写入数据时会将缓冲区头附加到页簇。

### 9.10.2 blockdev

我们讨论了磁盘块与文件页缓存条目之间的关系，然而为了使文件系统正确运行，它必须能够访问磁盘上不隶属于任何文件关联数据的元数据。同样，内核允许通过代表该磁盘块设备的设备文件访问磁盘上包含的原始数据，例如 /dev/sda1 就是此类设备的典型示例。

在这两种情况下，我们都需要对磁盘上包含的数据进行块级访问，并且将这些数据保留在页缓存中是合理的。这是通过特殊的 blockdev 文件系统实现的。

每个块设备由 struct block_device 类型描述，该类型由 add_partition() 分配和初始化。磁盘上的每个分区组成一个独立的块设备。

块设备的实际分配由 bdev_alloc() 执行，它在 blockdev 文件系统（由特殊的 blockdev_superblock 超级块表示）中分配一个 inode。此 inode，以及更重要的是其 struct address_space 页缓存映射，代表整个块设备，并放置在 struct block_device->bd_inode 中。

<!-- page: 785 -->

与典型的文件系统不同，后者在创建时分配 inode 号，而 blockdev 文件系统作为一个抽象且短暂的内存实体，在 bdev_add() 中将 inode 号 struct inode->i_ino 赋值为块设备的设备号，如清单 9-120 所示。

**注意** 设备号由主设备号和次设备号组成，用于描述系统中的设备，并在通常挂载于 /dev 的 devtmpfs 文件系统中表示为特殊文件，其主设备号和次设备号可通过 ls -l 查看。

```text
507  void bdev_add(struct block_device *bdev, dev_t dev)
508  {
509          bdev->bd_dev = dev;
510          bdev->bd_inode->i_rdev = dev;
511          bdev->bd_inode->i_ino = dev;
512          insert_inode_hash(bdev->bd_inode);
513  }
Listing 9-120: block/bdev.c: bdev_add()
```

当为 /dev/sda1 这样的块设备文件创建 inode 时，会调用 init_special_inode()，该函数为其分配 def_blk_fops struct file_operations 回调。

这一点很重要，因为此 inode 与在块设备初始化时创建并放置在 bdev_alloc() 中的 struct block_device->bd_inode 中的 inode 不是同一个。

为了使设备能够访问与块设备相同的页缓存条目，无论使用哪个设备文件，def_blk_fops->open 函数 blkdev_open() 都会相应地设置打开的 struct file 对象，如清单 9-121 所示（省略了无关代码）。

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
Listing 9-121: block/fops.c: blkdev_open()
```

这会调用 blkdev_get_by_dev()，进而调用 blkdev_get_no_open()，后者使用 ilookup() 查找我们在 bdev_add() 中将其编号赋值为设备号的那个 inode（参见清单 9-120）。

<!-- page: 786 -->

```text
We assign the block device’s struct block_device->bd_inode->i_mapping
struct address_space page cache mapping object to struct file->f_mapping and
set the struct file->private_data field to the struct block_device object.
```

这一点很重要，因为设备文件的 inode 本质上指向块设备，因此每个设备文件本身没有意义，只有块设备本身的内容才重要。

#### 9.10.2.1 blockdev 缓冲区 blockdev 文件系统暴露了分区中包含的所有原始数据，可以直接通过逻辑块寻址（Logical Block Addressing）方式下的扁平文件进行访问。

这一点至关重要，因为只需计算文件系统中每页包含的块数，我们就拥有了直接访问块设备中任意块号的块的手段。

N O T E 令人颇为恼火的是，内核经常以“逻辑扇区”（logical sectors）为单位来命名文件系统相关的索引，每个扇区硬编码为 512 字节，类型为 sector_t，而不是更合理地按块或字节进行细分。雪上加霜的是，内核在这方面并不总是一致，而且使用 sector_t 类型也不一定表示该值是以扇区为单位的。因此，在检查文件系统代码时，务必确保你观察到的值是以你预期的单位表示的。

包含这些块设备页的页缓存条目完全并行存在，并且是它们所支撑的文件在页缓存中已存在条目的副本。

因此，当文件系统已挂载时，不建议直接访问这些数据，尤其是当直接写入块设备时，这种写入可能会与来自脏页的写入发生竞争。

N O T E 然而，从用户角度来看，在未挂载时直接访问块设备非常有用。这使得诸如将磁盘镜像写入 USB 闪存盘等操作可以非常轻松地完成。

然而，从文件系统角度来看，拥有此接口最有用的一面是能够访问底层磁盘上包含元数据的那些块，否则这些块将难以直接访问。

包含此原始块数据的页缓存条目就是 /proc/meminfo 中提到的缓冲区，因此也是 free 命令行工具所确定的，这由 meminfo_proc_show() 和 si_meminfo() 依次确定。该值通过清单 9-122 中显示的 nr_blockdev_pages() 计算得出。

```text
515  long nr_blockdev_pages(void)
516  {
517          struct inode *inode;
518          long ret = 0;
519
520          spin_lock(&blockdev_superblock->s_inode_list_lock);
```

<!-- page: 787 -->

```text
521          list_for_each_entry(inode, &blockdev_superblock->s_inodes, i_sb_list)
522                  ret += inode->i_mapping->nrpages;
523          spin_unlock(&blockdev_superblock->s_inode_list_lock);
524
525          return ret;
526  }
Listing 9-122: block/bdev.c: nr_blockdev_pages()
```

你可以观察到，这会遍历所有 blockdev inode（它们由设备映射），累加 struct address_space->nrpages 分配的页计数。

### 9.10.3 访问块

有许多函数利用 blockdev 来直接查找文件系统后备块设备上的块，以便能够检索文件系统元数据。这些操作基于 struct buffer_head 类型，返回描述所查找块的数据，如图 9-14 所示。

```text
sb_bread()         sb_bread_unmovable()             sb_getblk()        sb_getblk_gfp()
__bread_gfp()
```

If not uptodate

```text
__bread_slow()               __getblk_gfp()
If __find_get_block() fails
__getblk_slow()         __find_get_block()
```

If not in cache

```text
grow_buffers()       __find_get_block_slow()
grow_dev_page()
```

Figure 9-14: Accessing Disk Blocks

N O T E 与文件系统代码中的许多情况一样，文件系统可以实现这些函数的自己的版本。例如，ext4 实现了自己的 ext4_sb_bread() 函数，该函数执行 sb_bread() 的工作，并进行了特定于 ext4 的更改。因此，这些函数应被解释为执行块读取的实用函数，而不是规范实现。

从广义上讲，图 9-14 可以分为那些希望检索描述缓冲区中块的 struct buffer_head 的函数，以及

![Vector illustrations or tables on PDF page 787](../images/page-0787-vector-snapshot.png)

<!-- page: 788 -->

期望如果页缓存条目不是最新的（uptodate），则将缓冲区读入页缓存的函数——sb_bread()（显示在清单 9-123 中）和 sb_bread_unmovable()（显示在清单 9-124 中）——以及那些即使缓冲区不是最新的也仅检索块缓冲头的函数——sb_getblk()（显示在清单 9-125 中）和 sb_getblk_gfp()（显示在清单 9-126 中）。在这两种情况下，如果缓冲区页不存在或未附加缓冲头，则会在 __getblk_slow() 中采取慢速路径来为这些分配内存（参见清单 ??）。

初始函数的变体决定了如果需要分配缓冲头，应如何执行，其中 sb_bread_unmovable() 用于分配必须不可移动的情况，而 sb_getblk_gfp() 用于需要指定 GFP 物理分配标志的情况（有关这些的详细信息，请参见第 2.6 节）。

```text
336  static inline struct buffer_head *
337  sb_bread(struct super_block *sb, sector_t block)
338  {
339          return __bread_gfp(sb->s_bdev, block, sb->s_blocksize, __GFP_MOVABLE);
340  }
Listing 9-123: include/linux/buffer_head.h: sb_bread()
```

此函数将繁重的工作委托给 __bread_gfp()（参见清单 9-127），通过 struct super_block->s_bdev 字段查找超级块所在的 struct block_device 块设备，以及其块大小、所查找的块，以及指示缓冲头分配可以是可移动的 __GFP_MOVABLE 物理页标志。

```text
342  static inline struct buffer_head *
343  sb_bread_unmovable(struct super_block *sb, sector_t block)
344  {
345          return __bread_gfp(sb->s_bdev, block, sb->s_blocksize, 0);
346  }
Listing 9-124: include/linux/buffer_head.h: sb_bread_unmovable()
```

sb_bread_unmovable() 执行与 sb_bread() 相同的工作，只是不指定 __GFP_MOVABLE，这将导致 struct buffer_head 分配为不可移动的。

```text
360  static inline struct buffer_head *
361  sb_getblk(struct super_block *sb, sector_t block)
362  {
363          return __getblk_gfp(sb->s_bdev, block, sb->s_blocksize, __GFP_MOVABLE)
;
364  }
Listing 9-125: include/linux/buffer_head.h: sb_getblk()
```

<!-- page: 789 -->

此函数将其繁重的工作委托给 __getblk_gfp()（参见清单 9-131），指定 __GFP_MOVABLE 以指示缓冲头的物理分配应该是可移动的。

```text
367  static inline struct buffer_head *
368  sb_getblk_gfp(struct super_block *sb, sector_t block, gfp_t gfp)
369  {
370          return __getblk_gfp(sb->s_bdev, block, sb->s_blocksize, gfp);
371  }
Listing 9-126: include/linux/buffer_head.h: sb_getblk_gfp()
```

### sb_getblk_gfp() 执行与 sb_getblk() 相同的功能，只是允许通过 gfp 参数指定 GFP 标志。

### 最终，sb_bread() 和 sb_bread_unmovable() 都会调用 __bread_gfp()，如清单 9-127 所示。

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
Listing 9-127: fs/buffer.c: __bread_gfp()
```

这使用 __getblk_gfp() 检索描述该块的 struct buffer_head，然后，如果感兴趣的块不是最新的（uptodate），则通过 __bread_slow() 从磁盘读取，如清单 9-128 所示。

```text
1168 static struct buffer_head *__bread_slow(struct buffer_head *bh)
1169 {
1170          lock_buffer(bh);
1171          if (buffer_uptodate(bh)) {
```

<!-- page: 790 -->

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
Listing 9-128: fs/buffer.c: __bread_slow()
```

使用 __bread_slow() 读取块是通过传统的 submit_bh() 函数执行的（参见第 9.10.6 节中的清单 9-135），该函数将操作封装在一个 struct bio 中（关于此过程的描述，参见第 9.10.5 节）。

函数 end_buffer_read_sync() 被指定为读操作完成时要调用的回调。我们在清单 9-129 中对此进行探讨。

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
Listing 9-129: fs/buffer.c: end_buffer_read_sync()
```

此函数在通过 put_bh() 降低 buffer head 引用计数之前，将操作委托给清单 9-130 中所示的 __end_buffer_read_notouch()。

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

```text
145                  set_buffer_uptodate(bh);
146          } else {
147                  /* This happens, due to failed read-ahead attempts. */
148                  clear_buffer_uptodate(bh);
149           }
150          unlock_buffer(bh);
151  }
Listing 9-130: fs/buffer.c: __end_buffer_read_notouch()
```

如果读取成功，这简单地标记 buffer 为最新状态，然后解锁 buffer（清除 struct buffer_head->b_state 中的 BH_Locked 标志）。

回到清单 9-128 中的 __bread_slow()，我们看到在提交 buffer head 之后，我们通过 wait_on_buffer() 等待操作完成，如果 buffer 被锁定，则调用 __wait_on_buffer()。这将等待委托给 wait_on_bit_io()，这超出了本书的范围，但会导致进程等待直到该位被清除。

最后，如果 __bread_slow() 中的 buffer head 是最新的，则返回该 buffer head；否则，如果发生错误，则通过 brelse() 释放对 buffer head 的引用并返回 NULL。

### 无论调用哪个函数，最终都会调用 __getblk_gfp()，如清单 9-131 所示。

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
Listing 9-131: fs/buffer.c: __getblk_gfp()
```

在此阶段，我们将不再进一步检查逻辑，因为我们正在偏离内存管理代码而进入文件系统代码。

<!-- page: 792 -->

### 9.10.4 块写入

我们不会在块写入机制上花费太多时间，因为这更多属于文件系统子系统的逻辑，而非内存管理，但我们将简要检查一些相关函数，从 __block_commit_write() 开始，如清单 9-132 所示。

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
Listing 9-132: fs/buffer.c: __block_commit_write()
```

<!-- page: 793 -->

当回写完成时调用此函数，它会将指定范围内的每个缓冲区标记为最新（uptodate），并检查该范围内的所有其他缓冲区是否也被标记为最新；如果是，则设置页簇的 PG_updtodate 标志。

这是一个与从磁盘读取数据相关的标志，但写入操作也可能达到相同的目标：由于覆盖了原本会使页簇变为非最新状态的数据，我们实现了最新状态。

与此对应的读取函数是 end_buffer_async_read()。作为文件写入脏页跟踪的一部分，我们通过 mark_buffer_dirty() 将块标记为脏。有关更多详细信息，请参阅回写章节中的第 10.12 节。我们在清单 9-133 中探讨此函数（省略了无关的跟踪和 cgroup 逻辑）。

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
Listing 9-133: fs/buffer.c: mark_buffer_dirty()
```

该函数首先非常谨慎地执行检查，以查看缓冲区是否已被标记为脏，并设置内存屏障以防止 CPU 流水线混淆情况。然后，我们将缓冲区标记为脏，如果页尚未被标记为脏，则调用 __set_page_dirty()。我们还确保通过 __mark_inode_dirty() 将 inode 标记为脏。

有关整体脏页跟踪的讨论，请参阅回写章节中的第 10.12 节和第 10.12 节以获取更多详细信息。

### 9.10.5 块 I/O (BIO) 操作

再次说明，我们在这里偏离了内存管理，进入了文件系统逻辑，因此我们将非常简要地审视相关内容。

块 I/O 操作的基本操作单元是 bio，由 struct bio 类型描述。它描述了一个提交给相关块设备的异步 I/O 操作。

这些操作通常通过 submit_bio() 提交，由相关块设备异步执行。

<!-- page: 795 -->

此外，让我们考察文件同步的情况，该过程由 generic_file_fsync() 执行（参见回写章节中的清单 ??），该函数会调用 blkdev_issue_flush() 以向块子系统提交一个 I/O 操作。我们在 9-134 中对其进行考察。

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
Listing 9-134: block/blk-flush.c: blkdev_issue_flush()
```

在这里，我们使用 bio_init 初始化该对象，指定大小为 0 并请求刷新（flush），然后通过 submit_bio_wait() 提交操作并等待其完成。

### 9.10.6 缓冲区头 I/O 操作

### 用于提交缓冲区头以进行读 I/O 的遗留包装函数是清单 9-135 中所示的 submit_bh()。

```text
2723 int submit_bh(blk_opf_t opf, struct buffer_head *bh)
2724 {
2725          return submit_bh_wbc(opf, bh, NULL);
2726 }
Listing 9-135: fs/buffer.c: submit_bh()
```

该函数将繁重的工作委托给 submit_bh_wbc()，后者也处理写操作，如清单 9-136 所示（省略了范围外的 fscrypt 和 cgroup 逻辑）。

```text
2676 tatic int submit_bh_wbc(blk_opf_t opf, struct buffer_head *bh,
2677                           struct writeback_control *wbc)
2678 {
2679          const enum req_op op = opf & REQ_OP_MASK;
2680          struct bio *bio;
2681
2682          BUG_ON(!buffer_locked(bh));
2683          BUG_ON(!buffer_mapped(bh));
```

<!-- page: 796 -->

```text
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
Listing 9-136: fs/buffer.c: submit_bh_wbc()
```

同样，我们不会在此函数上花费太多时间，这里仅出于信息目的展示它，但请注意，该函数将缓冲区操作转换为块 I/O 操作，并使用 submit_bio() 将其异步提交给块子系统。

## 9.11 页簇锁定与等待

### 在执行某些操作时，我们需要指示在操作完成之前不应访问该页簇，其功能类似于互斥锁。

<!-- page: 797 -->

这是通过 PG_locked 页簇标志实现的，如果需要无条件地获取锁，则通过 folio_lock() 应用，我们在清单 9-137 中对其进行考察。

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
Listing 9-137: include/linux/pagemap.h: folio_lock()
```

### 请注意，传统的 lock_page() 函数对 struct page 类型执行等效的操作。

正如注释所暗示的，页簇锁（folio lock）用于多种不同的目的，其中最主要的是使页簇保持最新状态（uptodate）。此外，正在被缺页异常调入的页簇会被加锁，正在被截断（truncated）或正在执行 write() 操作的页簇也会被加锁。

在这些情况下持有锁，是为了确保内核在需要访问页簇时，不会尝试访问一个状态无效的页簇；此外，通过获取锁，内核还拥有一种“稳定化”页簇的手段，特别是在涉及截断操作时。

页缓存将页簇被分配并放入页缓存的状态，与该页簇从磁盘读回数据的状态区分开来（此时该页簇被称为“最新状态”，由 PG_uptodate 页标志（folio flag）指示）。

<!-- page: 798 -->

页簇可能处于这种状态，等待异步 I/O 操作完成，这可能会持续相当长的时间。这就是为什么缺页异常机制例如实现了 maybe_unlock_mmap_for_io() 机制，以便在等待此操作完成时释放高度竞争的 struct mm_struct->mmap_lock。

这也意味着，等待锁的过程比典型的互斥锁要复杂得多——例如，通过使用 folio_lock() 获取锁，我们隐含地表示该线程应该等待在释放锁之前必须执行的任何 I/O 操作。

这也意味着，开始异步 I/O 以读取数据的代码会隐式地等待该 I/O 完成。例如，缺页异常机制在执行同步预读（synchronous readahead）（参见第 ?? 节）后，会调用 lock_folio_maybe_drop_mmap()，该函数会对页簇加锁（如果缺页状态允许），从而隐式地等待 I/O 完成。

这也解释了为什么大量的内核代码在正式获取锁之前，首先尝试乐观的 folio_trylock()，因为这隐含地表示完全不等待 I/O。甚至 folio_lock() 也会首先尝试这一点，如清单 9-137 所示。

我们在清单 9-138 中考察 folio_trylock()。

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
Listing 9-138: include/linux/pagemap.h: folio_trylock()
```

该函数简单地执行一个位操作，测试 PG_locked 是否已设置，如果未设置则将其设置。请注意，传统的 trylock_page() 封装了这个函数。

由于页簇锁隐含地表示线程可以睡眠以等待 I/O，我们实现了指定致命信号（fatal signal）可以中断此过程的能力（默认情况下它是不可中断的），通过 folio_lock_killable() 实现，我们在清单 9-139 中考察它。

```text
963  /**
964   * folio_lock_killable() - Lock this folio, interruptible by a fatal signal.
```

<!-- page: 799 -->

```text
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
Listing 9-139: include/linux/pagemap.h: folio_lock_killable()
```

这与无条件的 folio_lock() 不同，因为它返回一个错误代码，指示是否成功。此外，它调用 __folio_lock_killable()（参见清单 ??），而不是 __folio_lock()（如清单 9-140 所示），后者指定该操作是可被杀死的（killable）。

### 请注意，这被传统的 lock_page_killable() 函数封装。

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
Listing 9-140: mm/filemap.c: __folio_lock()
```

该函数将导致进程睡眠的重活委托给 folio_wait_bit_common()，我们在下面的清单 9-150 中考察它。这里指定 TASK_UNINTERRUPTIBLE，以表明线程在此操作期间不得被中断。

它还指定 EXCLUSIVE，以表明当等待的线程被唤醒时，应该设置该标志。这是 enum behavior 中的一个枚举值，我们在清单 9-141 中考察它。

```text
1181 /*
1182   * A choice of three behaviors for folio_wait_bit_common():
1183   */
1184 enum behavior {
1185          EXCLUSIVE,      /* Hold ref to page and take the bit when woken, like
```

<!-- page: 800 -->

```text
1186                           * __folio_lock() waiting on then setting PG_locked.
1187                              */
1188          SHARED,         /* Hold ref to page and check the bit when woken, like
1189                           * folio_wait_writeback() waiting on PG_writeback.
1190                              */
1191          DROP,           /* Drop ref to page before wait, no check when woken,
1192                           * like folio_put_wait_locked() on PG_locked.
1193                              */
1194 };
Listing 9-141: mm/filemap.c: enum behavior
We examine __folio_lock_killable() in Listing ??.
1669 int __folio_lock_killable(struct folio *folio)
1670 {
1671          return folio_wait_bit_common(folio, PG_locked, TASK_KILLABLE,
1672                                          EXCLUSIVE);
1673 }
Listing 9-142: mm/filemap.c: __folio_lock_killable()
```

### 此处使用 TASK_KILLABLE 标志来指示该线程在操作期间可以被终止。

由于我们实现的是谨慎的等待代码，其中可能有潜在的睡眠线程正在等待标志的变化，因此我们必须在 folio_unlock() 中对解锁操作实施谨慎的处理，我们在清单 9-143 中对此进行了检查（省略了分散注意力的错误检查）。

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
Listing 9-143: mm/filemap.c: folio_unlock()
```

### 这会调用 folio_wake_bit() 以唤醒任何等待锁被清除的线程。我们在清单 9-144 中对此进行了检查。

<!-- page: 801 -->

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
```

<!-- page: 802 -->

```text
1172 }
Listing 9-144: mm/filemap.c: folio_wake_bit()
```

我们不会深入探讨此函数的繁琐细节，但我们将在此指出几件事——存在一种底层机制，它维护用于页簇的等待队列，以便我们可以将等待页簇标志变化的线程排队。此等待队列可通过 folio_waitqueue() 访问。等待队列是内核允许线程在睡眠期间等待特定事件发生的一种手段。

我们在此还注意到，具有等待者的页簇将指定 PG_waiters 标志。这在 folio_wake() 中表现得更为明确，该函数仅在此标志被设置时才显式调用 folio_wake_bit()，如清单 9-145 所示。

```text
1174 static void folio_wake(struct folio *folio, int bit)
1175 {
1176          if (!folio_test_waiters(folio))
1177                  return;
1178          folio_wake_bit(folio, bit);
1179 }
Listing 9-145: mm/filemap.c: folio_wake()
```

这被 folio_end_writeback() 利用，以唤醒 PG_writeback 标志上的等待者，因为此时回写已经完成。

如前所述，可以等待 PG_locked 以外的页簇标志。确实在 folio_wait_writeback() 中这样做，以等待需要回写的文件系统和块设备的页簇的回写完成（有关此用法的详细信息，请参阅回写章节）。

我们在清单 9-146 中对此进行了检查（省略了一个超出范围的跟踪钩子）。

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
```

<!-- page: 803 -->

```text
Listing 9-146: mm/page-writeback.c: folio_wait_writeback()
```

这简单地循环，只要 PG_writeback 标志被设置，就等待 folio_wait_bit()。此函数只是 folio_wait_bit_common() 的包装器（参见列表 ??），指定 TASK_UNINTERRUPTIBLE 但设置 SHARED 以指示我们等待位被清除，但此时不设置它（不同于上述清单 9-137 中 folio_lock() 使用的 EXCLUSIVE）。我们在清单 9-147 中对此进行了检查。

```text
1445 void folio_wait_bit(struct folio *folio, int bit_nr)
1446 {
1447          folio_wait_bit_common(folio, bit_nr, TASK_UNINTERRUPTIBLE, SHARED);
1448 }
Listing 9-147: mm/filemap.c: folio_wait_bit()
```

folio_put_wait_locked() 函数，如 do_read_cache_folio() 所引用的，使用 DROP 行为来释放引用，然后等待解锁，如清单 9-148 所示。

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
Listing 9-148: mm/filemap.c: folio_put_wait_locked()
```

这与其他等待功能一样，将操作委托给 folio_wait_bit_common()，我们稍后将在列表 ?? 中对此进行检查。

有时我们希望在未获取锁的情况下等待 PG_locked。我们通过 folio_wait_bit() 利用 SHARED 语义（参见上述清单 9-147）在 folio_wait_locked() 中做到这一点，如清单 9-149 所示。

```text
1015 /*
1016   * Wait for a folio to be unlocked.
1017   *
1018   * This must be called with the caller "holding" the folio,
```

<!-- page: 804 -->

```text
1019   * ie with increased folio reference count so that the folio won't
1020   * go away during the wait.
1021   */
1022 static inline void folio_wait_locked(struct folio *folio)
1023 {
1024          if (folio_test_locked(folio))
1025                  folio_wait_bit(folio, PG_locked);
1026 }
Listing 9-149: include/linux/pagemap.h: folio_wait_locked()
```

### 同样地，folio_wait_locked_killable() 执行相同的功能，只是允许线程被致命信号中断。

最后，让我们从清单 9-150 开始检查 folio_wait_bit_common()（省略了作用域外的 PSI 和延迟记账抖动逻辑）。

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
```

<!-- page: 805 -->

```text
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
Listing 9-150: mm/filemap.c: folio_wait_bit_common() preamble
```

我们不会以绝对微观的细节来检查此函数，但我们会检查其关键要素。此功能的很大一部分源自内核的等待队列实现，该实现依赖于此机制来排队等待页簇位被清除的线程。

当位发生变化时调用的函数是 wake_page_function()。为了避免陷入写队列实现细节的泥潭，我们不会详细检查该函数，但我们将在此处复述解释我们在此处建立的每个等待队列标志如何被利用的注释，如清单 9-151 所示。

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
```

<!-- page: 806 -->

```text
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
Listing 9-151: mm/filemap.c: wake_page_function()
```

回到清单 9-150，我们看到我们引用了全局变量 sysctl_page_lock_unfairness，它指的是 vm.page_lock_unfairness 可调参数。

这用于限制我们在 EXCLUSIVE 模式下容忍锁被从我们手中抢走的频率，即我们打算在另一个线程释放锁后立即获取锁的模式。由于我们不得不等待，这种情况已经发生了一次，因此我们最初会递减此值。如果我们超过此限制，我们最终会设置 WQ_FLAG_CUSTOM 标志，以表明我们现在无论如何都应获得此锁，如 wake_page_function() 所处理的那样。

在进入等待循环之前，我们做最后一次努力尝试获取我们想要的标志，同时设置 PG_waiters 以指示有线程正在等待该标志。如果我们无法获取该标志，我们将当前线程添加到等待队列中。

### 接下来，如果指定了 DROP 模式，我们将按照语义含义释放一个页簇引用。

### 我们在下面的清单 9-152 中检查核心等待循环。

```text
1281           /*
1282           * Note that until the "finish_wait()", or until
1283           * we see the WQ_FLAG_WOKEN flag, we need to
1284           * be very careful with the 'wait->flags', because
1285           * we may race with a waker that sets them.
1286            */
1287          for (;;) {
1288                  unsigned int flags;
```

<!-- page: 807 -->

```text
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
Listing 9-152: mm/filemap.c: folio_wait_bit_common() main loop
```

我们首先通过 set_current_state() 设置 state 参数中指定的调度器模式，即任务应该是不可中断的还是可被杀死的。

### 然后我们进入循环，等待工作队列被唤醒，并通过 io_schedule() 进行重新调度（从而让该进程睡眠）。

在此阶段，如果模式不是独占的，我们就已完成并可以退出循环。同样，如果在 EXCLUSIVE 模式下设置了等待队列标志 WQ_FLAG_DONE，我们就获得了锁并可以退出。

否则，我们检查锁是否被从我们手中夺走，如果是，则循环回到 repeat 标签以执行不公平性检查。

### 最后，如果我们持有锁，我们将其标记并退出循环。接下来，我们在清单 9-153 中收尾。

<!-- page: 808 -->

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
Listing 9-153: mm/filemap.c: folio_wait_bit_common() suffix
```

我们通过 finish_wait() 完成等待队列操作，然后执行一些仔细的检查，看我们是否被信号中断，如果是，则返回 EINTR 错误。

### 此时等待已完成，并且已经实现了期望的行为。

<!-- page: 809 -->

[原文提取异常，第809页]
