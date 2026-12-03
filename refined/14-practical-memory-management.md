<!-- page: 1232 -->

<!-- src: P1232-01..P1232-03; PDF 章节编号与两行标题合并排版 -->
# 第 14 章 实用内存管理

<!-- src: P1232-04 -->
我们已经探讨了内核内存管理器诸多功能的内部细节；然而在一般情况下，这些细节对用户是透明的。

<!-- src: P1232-05 -->
用户实际接触的是内核提供的接口。它们包括：

<!-- src: P1232-06 -->
**用户态 libc 内存分配函数**——`mmap()`（系统调用的封装函数，相关函数还有 `munmap()` 和 `msync()`）、`brk()`（相关的 `sbrk()` 是系统调用的封装函数），以及 `malloc()`（它在用户态维护一个可用内存的内部缓存，最初通过前述两类函数从内核取得内存）。我们已经在第 5 章（内存映射）和第 8 章（内存操作）详细讨论了这些函数。

<!-- src: P1232-07 -->
**读取 procfs 和 sysfs 接口**——procfs 和 sysfs 文件系统提供了多种查询内核内存情况的途径。

<!-- src: P1232-08 -->
**可调参数**——procfs 和 sysfs 都提供了多种可调标志，让用户既能执行操作，也能定制内存管理器的行为。

<!-- page: 1233 -->

<!-- src: P1233-01 -->
**崩溃报告和 sysrq**——内存不足（OOM）杀手释放内存时，会提供一份报告，说明当前可用内存以及内存不足状况发生时的细节。向 `/proc/sysrq-trigger` 写入 `m` 也能取得这份报告。

<!-- src: P1233-02 -->
**通过系统调用操作内存**——`madvise()` 允许针对一段虚拟内存向内核提供“提示”。`mprotect()` 允许修改一段虚拟内存的访问保护属性（主要是读、写、执行）。通过 `mmap()` 映射的内存可使用 `mremap()` 移动。使用 `mlock()` 可锁定内存范围，防止其被回收（使用 `munlock()` 解锁）。更多细节见第 8 章的内存操作部分。

<!-- src: P1233-03 -->
**跟踪内存使用情况**——跟踪软脏位、空闲页以及软脏状态的接口，还有 DAMON 数据访问监视器（Data Access MONitor），都可以用于跟踪进程内的内存行为。

<!-- src: P1233-04 -->
**检查页表元数据**——可通过页映射接口，即 `/proc/$pid/pagemap`、`/proc/$pid/kpagecount` 和 `/proc/$pid/kpageflags` 文件，检查页表和标志。

<!-- src: P1233-05 -->
**直接访问进程内存**——只要具有足够权限，就可通过 `/proc/$pid/mem` 直接访问进程内存。

<!-- src: P1233-06 -->
**复制内存**——可通过 `process_vm_readv()` 和 `process_vm_writev()` 在进程之间手动传输内存。

<!-- src: P1233-07 -->
**共享内存**——进程间可以通过多种方式共享内存。例如，通过 `mmap()` 使用 `MAP_SHARED` 标志映射匿名内存，让父进程与 `fork` 出的子进程、各子进程之间共享内存；或者让多个进程映射同一个共享文件，不论该文件是否由 RAM 后备。通过文件描述符共享内存，可以使用 System V 共享内存系统调用、POSIX `shm` 接口、以 `memfd_create()` 创建由 RAM 后备的匿名文件（即不会出现在文件系统中的文件），也可以简单地映射一个文件。

<!-- src: P1233-08 -->
**`userfaultfd`**——`userfaultfd` 使用户态能够处理缺页异常，并自行决定如何提供后备内存。

<!-- src: P1233-09 -->
**`ptrace()`**——`ptrace` 功能允许一个进程为了调试而访问另一个进程的内存（它为此使用“获取用户页”，即 GUP 功能；更多细节见第 8.1.2 节）。

<!-- src: P1233-10 -->
**`mincore()`**——`mincore` 接口允许应用程序判断哪些页常驻内存，哪些页会引起缺页异常。

<!-- src: P1233-11 -->
深入介绍这里的每一种接口，足以另写一本书。因此，我们将选择其中有用的一部分接口详细考察。

<!-- page: 1234 -->

<!-- src: P1234-01 -->
## 14.1 测量空闲内存

<!-- src: P1234-02 -->
用户想知道系统有多少空闲内存时，几乎肯定会使用 `free` 工具。例如：

<!-- src: P1234-03 -->
```text
[~]$ free
total        used        free      shared  buff/cache
available
Mem:        65779944     3973116    59395864      232428     3344276
61806828
Swap:       10485756           0    10485756
```

<!-- src: P1234-04 -->
清单 14-1：`free` 示例

<!-- src: P1234-05 -->
默认输出以 KiB 为单位，因此通常值得传入 `-h` 标志，获得“便于人阅读”的输出：

<!-- src: P1234-06 -->
```text
[~]$ free -h
total        used        free      shared  buff/cache
available
Mem:            62Gi       3.8Gi        56Gi       212Mi       3.2Gi        58
Gi
Swap:            9Gi          0B         9Gi
```

<!-- src: P1234-07 -->
清单 14-2：`free -h` 示例

<!-- src: P1234-08 -->
这个命令还有许多其他选项，但对大多数用户来说，这通常已经足够。

<!-- src: P1234-09 -->
要准确确定这些数字从何而来，就应查看 `free` 最初从哪里获取数据：`/proc/meminfo`（这里省略了与 `free` 输出无关的字段）：

<!-- src: P1234-10 -->
```text
[~]$ cat /proc/meminfo
MemTotal:       65779944 kB
MemFree:        59849892 kB
MemAvailable:   62306792 kB
Buffers:          395824 kB
Cached:          2767732 kB
SwapCached:            0 kB
...
SwapTotal:      10485756 kB
SwapFree:       10485756 kB
...
Shmem:            209176 kB
Slab:             338064 kB
SReclaimable:     207356 kB
SUnreclaim:       130708 kB
...
```

<!-- page: 1235 -->

<!-- src: P1235-01 -->
清单 14-3：`/proc/meminfo` 输出示例

<!-- src: P1235-02 -->
`free` 正是从这个接口获取数据，各项对应关系如下：

<!-- src: P1235-03 -->
- `total = MemTotal`——系统中可用的物理内存总量。如果运行在虚拟机中，或者某些内存因其他原因不可用，这个值可能小于安装的物理内存容量。

<!-- src: P1235-04 -->
- `used = MemTotal - MemAvailable`——或许令人意外，这是一项估计值，表示当前正在使用、在内存压力下不能轻易丢弃的内存：系统可用物理内存总量减去通过启发式方法确定的可用内存量（详见下文）。

<!-- src: P1235-05 -->
- `free = MemFree`——当前未用于任何用途的全部内存。

<!-- src: P1235-06 -->
- `shared = Shmem`——`shmem` 内存总量，即由 RAM 后备的文件系统使用的内存，最典型的是 `tmpfs`。

<!-- src: P1235-07 -->
- `buff/cache = Buffers + Cached + SReclaimable`——内核缓冲区和页缓存使用的内存量（两者详见页缓存一章），加上可回收的内核 slab 分配器页（具体含义见 slab 一章）。`Buffers` 等于块设备页的总数；`Cached` 等于文件后备页总数减去交换缓存页（交换缓存的工作方式见交换内存一章）和块设备页。因此，`buff/cache` 的合计值等于文件后备页与 slab 可回收页的总数减去交换缓存页。

<!-- src: P1235-08 -->
- `available = MemAvailable`——估计的可用内存量：使用它不会造成交换、抖动（页缓存条目被逐出后又重新缺页的循环，会给系统造成显著压力），也不会触发内存不足杀手。计算方法见下文。

<!-- src: P1235-09 -->
**注意** 关于 `free` 的实现细节，见 https://gitlab.com/procps-ng/procps/-/blob/master/src/free.c 和 https://gitlab.com/procps-ng/procps/-/blob/master/library/meminfo.c （截至写作时）。

<!-- src: P1235-10 -->
判断可用内存时，最重要的指标自然是 `MemAvailable`。多数情况下，用户会查看 `free` 输出中的 `available` 值，以判断系统还剩多少空闲内存，因此值得详细考察这个值的来源。

<!-- src: P1235-11 -->
这个值在本质上是启发式估计：为了避免抖动，必须保留一定比例的页缓存。为了避免触发回收、进而冒着触发 OOM 杀手的风险，页数必须同时高于高水位线（节点、内存区和水位线详见第 2.4 节）以及最坏情况下的低内存储备（分别详见第 2.4.2 节和第 2.4.1 节）。

<!-- src: P1235-12 -->
可用页数的算法按经验确定，如下所示：

<!-- page: 1236 -->

<!-- src: P1236-01 -->
- 求系统中每个内存区的低水位线之和。该值用于确定页缓存和可回收内核内存（即 slab 内存）至少要保留多少。在这两种情况下，保留量的上限均为可回收内存大小的一半。

<!-- src: P1236-02 -->
- 将可用内存的初始值设为总空闲内存减去 `totalreserve_pages`。`totalreserve_pages` 包含所有内存区高水位线之和，以及最坏情况下的低内存储备（该值的计算方法见第 2.4.2 节）。

<!-- src: P1236-03 -->
- 计算页缓存总大小（不含 `shmem`），假定它可以释放，将其加入可用内存，再减去各内存区低水位线之和；扣除的值至多为非 `shmem` 页缓存大小的一半，也就是说，我们最多保留一半非 `shmem` 页缓存。

<!-- src: P1236-04 -->
- 求可回收 slab 内存的总量（等于 `/proc/meminfo` 中的 `SReclaimable`），假定它可以释放，将其加入可用内存，再减去各内存区低水位线之和；扣除的值至多为可回收 slab 内存的一半，也就是说，我们最多保留一半可回收 slab 内存。

<!-- src: P1236-05 -->
**注意** 考虑页缓存时还有一个复杂因素：`shmem`。属于 `shmem` 的页簇位于页缓存中，但在 LRU 的意义上（LRU 与回收详见第 11 章）被视为匿名页，因此在内存压力下会被换出。`shmem` 的内容在内存压力下不能轻易丢弃（必须换出），所以不将其计入这项计算。

<!-- src: P1236-06 -->
综上，`MemAvailable` 等于空闲内存与能够迅速回收、且不属于保留量的内存之和。

<!-- src: P1236-07 -->
### 14.1.1 `MemAvailable` 的内核实现

<!-- src: P1236-08 -->
为 `/proc/meminfo` 生成数据的函数是 `meminfo_proc_show()`。它又调用 `si_mem_available()` 来获取 `MemAvailable` 的值：

<!-- src: P1236-09a -->
```text
5919 long si_mem_available(void)
5920 {
5921          long available;
5922          unsigned long pagecache;
5923          unsigned long wmark_low = 0;
5924          unsigned long pages[NR_LRU_LISTS];
5925          unsigned long reclaimable;
5926          struct zone *zone;
5927          int lru;
5928
```

<!-- page: 1237 -->

<!-- src: P1237-01b -->
```text
5929          for (lru = LRU_BASE; lru < NR_LRU_LISTS; lru++)
5930                  pages[lru] = global_node_page_state(NR_LRU_BASE + lru);
5931
5932          for_each_zone(zone)
5933                  wmark_low += low_wmark_pages(zone);
5934
5935          /*
5936           * Estimate the amount of memory available for userspace allocations,
5937           * without causing swapping or OOM.
5938           */
5939          available = global_zone_page_state(NR_FREE_PAGES) - totalreserve_pages;
5940
5941          /*
5942           * Not all the page cache can be freed, otherwise the system will
5943           * start swapping or thrashing. Assume at least half of the page
5944           * cache, or the low watermark worth of cache, needs to stay.
5945           */
5946          pagecache = pages[LRU_ACTIVE_FILE] + pages[LRU_INACTIVE_FILE];
5947          pagecache -= min(pagecache / 2, wmark_low);
5948          available += pagecache;
5949
5950          /*
5951           * Part of the reclaimable slab and other kernel memory consists of
5952           * items that are in use, and cannot be freed. Cap this estimate at the
5953           * low watermark.
5954           */
5955          reclaimable = global_node_page_state_pages(NR_SLAB_RECLAIMABLE_B) +
5956                  global_node_page_state(NR_KERNEL_MISC_RECLAIMABLE);
5957          available += reclaimable - min(reclaimable / 2, wmark_low);
5958
5959          if (available < 0)
5960                  available = 0;
5961          return available;
5962 }
```

<!-- src: P1237-02 -->
清单 14-4：`mm/page_alloc.c: si_mem_available()`

<!-- src: P1237-03 -->
这个函数调用 `global_node_page_state()` 获取聚合后的节点统计计数器，以确定每条 LRU 链表上的页数（LRU 详见第 11.2 节）。它检查从 `LRU_BASE + NR_LRU_BASE` 起、共有 `NR_LRU_LISTS` 个元素的可用 LRU 统计范围。

<!-- src: P1237-04 -->
此外，函数还通过 `global_node_page_state()`，利用 `NR_SLAB_RECLAIMABLE_B` 获取 slab 可回收页数，利用 `NR_KERNEL_MISC_RECLAIMABLE` 获取其他可回收内核缓冲页数。

<!-- page: 1238 -->

<!-- src: P1238-01 -->
`global_zone_page_state()` 函数通过 `NR_FREE_PAGES` 取得空闲页总数，再减去 `totalreserve_pages`（该值的取得方法仍见第 2.4.2 节）。

<!-- src: P1238-02 -->
### 14.1.2 高阶页簇

<!-- src: P1238-03 -->
多数情况下，用户只需知道可用内存总量。然而，驱动程序等执行的非 `vmalloc` 内核内存分配，往往需要高阶分配。例如，文件系统操作就可能提出这种需求。

<!-- src: P1238-04 -->
页阶的概念源于内核底层物理内存分配器——伙伴分配器——的性质（详见第 2.7 节）。

<!-- src: P1238-05 -->
高阶页簇的大小为 2<sup>order</sup> 个基本页。例如，5 阶页簇包含 2<sup>5</sup> 个页，即 32 页，在 x86-64 上大小为 128 KiB。

<!-- src: P1238-06 -->
伙伴分配器将物理内存聚合为最高 `MAX_ORDER−1` 阶的页簇。如果分配较低阶内存时，该阶可用页簇不足，就反复把较大的页簇对半拆分，直到得到所需大小的页簇。

<!-- src: P1238-07 -->
因此，0 阶页最容易获得：要么已有可用页，要么可以拆分任意其他高阶页簇，直到得到 0 阶页。

<!-- src: P1238-08 -->
对于高阶页簇，碎片化可能导致系统虽有足够内存，却没有足够连续的物理内存，即没有所需阶数的页簇。这时分配会失败，并可能进而调用内存不足（OOM）杀手。

<!-- src: P1238-09 -->
NUMA 系统又增加了一层复杂性，因为可能要求从特定节点取得内存（节点和内存区详见第 2.4 节）。

<!-- src: P1238-10 -->
**注意** 驱动程序也可能要求从特定内存区取得内存，例如 `ZONE_DMA32`。不过，低内存储备会防止这种资源耗尽（见第 2.4.1 节），因此不大可能造成严重的碎片化问题。

<!-- src: P1238-11 -->
因此，了解每个节点、每个内存区和每个页簇阶数的内存可用情况很有用。`/proc/buddyinfo` 提供了这些信息，例如：

<!-- src: P1238-12 -->
```text
$ cat /proc/buddyinfo
Node 0, zone      DMA      0      0      0      0      0      0      0      0      1      1
2
Node 0, zone    DMA32      5      6      6      4      5      3      6      6      5      4
221
Node 0, zone   Normal   3310   6163   9144   6336   2200    547    106     53     27     14
14288
```

<!-- src: P1238-13 -->
清单 14-5：`/proc/buddyinfo` 输出示例

<!-- page: 1239 -->

<!-- src: P1239-01 -->
每列对应一个页簇阶数。因此，例如这份输出表明，`DMA`、`DMA32` 和 `Normal` 内存区的 10 阶页簇数分别为 2、221 和 14,288。这个接口可用于判断系统是否已发生碎片化，或是否很快就可能发生碎片化：如果高阶页簇稀少，高阶页簇碎片化的可能性就会显著增加。

<!-- src: P1239-02 -->
### 14.1.3 小结

<!-- src: P1239-03 -->
使用 `free`，或查看 `/proc/meminfo` 中的 `MemAvailable`，可确定可用的空闲内存。

<!-- src: P1239-04 -->
如果担心高阶页簇碎片化，就检查 `/proc/buddyinfo`，确定当前高阶页簇的可用情况。

<!-- src: P1239-05 -->
## 14.2 测量进程的内存使用量

<!-- src: P1239-06 -->
用户常常想评估某个进程对系统内存使用情况的影响。

<!-- src: P1239-07 -->
获取进程内存使用详情最直接的途径是 `/proc/$pid/status`，或更简洁的 `/proc/$pid/stat`。

<!-- src: P1239-08 -->
**注意** 坦率地说，`/proc/$pid/statm` 接口已经相当过时，也没有提供多少有用的信息。

<!-- src: P1239-09 -->
这里我们重点介绍如何通过 `/proc/$pid/status` 确定进程使用了多少常驻内存，即常驻集大小（Resident Set Size，RSS）。这是专门为该进程发生缺页、从而进入内存的内存量。

<!-- src: P1239-10 -->
首先查看 `/proc/$pid/status`。例如，下面是某份输出中相关字段的示例：

<!-- src: P1239-11 -->
```text
$ cat /proc/$pid/status
...
VmHWM:     97384 kB
VmRSS:     97276 kB
RssAnon:           48080 kB
RssFile:           49196 kB
RssShmem:              0 kB
...
```

<!-- src: P1239-12 -->
清单 14-6：`/proc/$pid/status` 输出示例

<!-- src: P1239-13 -->
逐项来看：

<!-- src: P1239-14 -->
- `VmHWM`——表示进程常驻内存使用量的峰值，即进程运行期间使用过的最大常驻内存量。

<!-- page: 1240 -->

<!-- src: P1240-01 -->
- `VmRSS`——表示当前正在使用的常驻内存量，等于 `RssAnon`、`RssFile` 与 `RssShmem` 之和。

<!-- src: P1240-02 -->
- `RssAnon`——当前用于匿名映射、即非文件后备映射的常驻内存量。

<!-- src: P1240-03 -->
- `RssFile`——当前用于文件后备映射的常驻内存量（不含 `shmem` 内存）。

<!-- src: P1240-04 -->
- `RssShmem`——`shmem` 文件使用的内存量，即存储在 `tmpfs` 中的文件、“匿名”共享内存、System V 共享内存等使用的内存（更多细节见第 ?? 节）。

<!-- src: P1240-05 -->
这些值来自内核中用于跟踪内存事件的内存管理统计计数器。为了避免影响性能，计数器的更新受到节流。

<!-- src: P1240-06 -->
因此，这些值并不完全准确：每个线程可能与实际值相差最多 `TASK_RSS_EVENTS_THRESH`（64）页（在 x86-64 系统上即 256 KiB）。RSS 计数器详见第 4.6 节。

<!-- src: P1240-07 -->
还要注意一个边界情况：`vm_insert_pages()` 完全不同步 RSS 统计。内核的零复制 TCP 接收机制会使用这个函数；如果使用该机制，以这种方式取得的数据，其 RSS 统计要等到随后发生一次缺页异常才会被记入。

<!-- src: P1240-08 -->
如果用户想确定进程精确的常驻内存使用量，可以使用 `/proc/smaps`，或方便得多的 `/proc/smaps_rollup` 接口。它们通过显式遍历进程的 VMA 来确定内存使用量，例如：

<!-- src: P1240-09a -->
```text
$ cat /proc/$pid/smaps_rollup
564c5c06e000-7fffc2bf1000 ---p 00000000 00:00 0                          [rollup]
Rss:              101592 kB
Pss:               71426 kB
Pss_Dirty:         52380 kB
Pss_Anon:          52368 kB
Pss_File:          19046 kB
Pss_Shmem:            12 kB
Shared_Clean:      35892 kB
Shared_Dirty:         28 kB
Private_Clean:     13304 kB
Private_Dirty:     52368 kB
Referenced:       101592 kB
Anonymous:         52368 kB
LazyFree:              0 kB
AnonHugePages:     38912 kB
ShmemPmdMapped:        0 kB
FilePmdMapped:      2048 kB
Shared_Hugetlb:        0 kB
Private_Hugetlb:       0 kB
```

<!-- page: 1241 -->

<!-- src: P1241-01b -->
```text
Swap:                  0 kB
SwapPss:               0 kB
Locked:                0 kB
```

<!-- src: P1241-02 -->
清单 14-7：`/proc/$pid/smaps_rollup` 输出示例

<!-- src: P1241-03 -->
该接口持有 `struct mm_struct->mmap_lock`，通过 `walk_page_vma()` 遍历进程地址空间的 VMA，并逐页遍历页表，以抵达底层的 `struct page`；然后在 `smaps_account()` 中，根据页表标志确定每个虚拟地址范围内实际存在哪些页。

<!-- src: P1241-04 -->
### 14.2.1 比例集大小

<!-- src: P1241-05 -->
如果多个进程映射同一个文件，每个进程在映射发生缺页时，其常驻集大小（RSS）都会更新。因此，例如 100 个进程映射同一个文件时，将这些进程的 RSS 相加，表面上就会比实际使用的内存多出 100 倍。

<!-- src: P1241-06 -->
所以，说这个内存数值表示进程消耗了多少物理内存并不十分准确；更准确地说，它表示进程映射了多少物理内存。

<!-- src: P1241-07 -->
清单 14-7 中有 PSS（比例集大小，Proportional Set Size）相关条目。PSS 用于解决 RSS 重复计数的问题：对于每个映射某文件（例如共享库）的进程，不再让它独自计入文件的全部大小；相反，每个常驻页的大小除以该页被映射的次数（不论这些映射在同一进程内还是属于其他进程），即由 `page_mapcount()` 确定的每个 `struct page` 的映射计数。

<!-- src: P1241-08 -->
关于进程 `/proc/$pid/smaps` 输出中的比例集大小，下文第 14.5.2 节还会进一步讨论。

<!-- src: P1241-09 -->
### 14.2.2 小结

<!-- src: P1241-10 -->
一般来说，使用 `/proc/$pid/status` 并查看 `Rss` 和 `VmHWM` 字段，就足以分别确定当前和峰值内存使用量。

<!-- src: P1241-11 -->
不过，如果需要绝对精确的数据、进程创建了大量线程，或者想要比例值，就应使用 `/proc/$pid/smaps` 或 `/proc/$pid/smaps_rollup`。

<!-- src: P1241-12 -->
## 14.3 使用 `mmap()` 映射内存

<!-- src: P1241-13 -->
`mmap()` 函数是在进程内建立内存映射最直接的方法。多数情况下无需直接使用它，因为 `malloc()`（或封装它的抽象层）会根据需要使用 `sbrk()` 和 `mmap()` 为你从内核映射内存，同时还能有效管理小于一页的空闲块链表。

<!-- page: 1242 -->

<!-- src: P1242-01 -->
但有些情况适合直接使用 `mmap()`，例如映射文件，以利用直接读写页缓存的能力。

<!-- src: P1242-02 -->
关于内核如何实现这一逻辑，详见第 5.0.2 节。

<!-- src: P1242-03 -->
`mmap()` 调用包含六个参数——`void *mmap(void *addr, size_t length, int prot, int flags, int fd, off_t off)`——返回映射区域的指针；失败时返回常量 `MAP_FAILED`，并设置 `errno` 说明失败原因。

<!-- src: P1242-04 -->
`addr` 参数指定我们希望映射放置的位置。不过，通常会将它设为 `NULL`，表示愿意让内核决定（稍后会考察明确指定该地址的情况）。

<!-- src: P1242-05 -->
`length` 参数指定映射长度，不必按页对齐；如果未对齐，会隐式向上取整到页边界。`prot` 和 `flags` 指定映射的保护位（即读／写／执行），而 `flags` 则指定控制映射方式的标志。

<!-- src: P1242-06 -->
最后，如果映射文件，`fd` 指定该文件的文件描述符；否则设为 `-1`。`off` 指定文件内的偏移量。

<!-- src: P1242-07 -->
关于这一调用的详细分析，仍见第 5.0.2 节。注意，下文第 14.7 节会探讨如何在共享内存应用中使用 `mmap()`。

<!-- src: P1242-08 -->
### 14.3.1 映射匿名内存

<!-- src: P1242-09 -->
因此，一次典型的 `mmap()` 调用如下：

<!-- src: P1242-10a -->
```c
1  #include <stdio.h>
2  #include <stdlib.h>
3  #include <sys/mman.h>
4  #include <unistd.h>
5
6  int main(void)
7  {
8          const long page_size = sysconf(_SC_PAGESIZE);
9          char *ptr = mmap(NULL, page_size, PROT_READ | PROT_WRITE,
10                           MAP_ANON | MAP_PRIVATE, -1, 0);
11
12          if (ptr == MAP_FAILED) {
13                  perror("mmap");
14                  return EXIT_FAILURE;
15           }
16
17          /* ...do things with the mapping... */
18
19          if (munmap(ptr, page_size)) {
```

<!-- page: 1243 -->

<!-- src: P1243-01b -->
```c
20                  perror("munmap");
21                  return EXIT_FAILURE;
22           }
23
24          return EXIT_SUCCESS;
25  }
```

<!-- src: P1243-02 -->
清单 14-8：基本匿名 `mmap()` 映射示例

<!-- src: P1243-03 -->
这里指定 `PROT_READ` 和 `PROT_WRITE`，因为我们打算读写该映射；`MAP_ANON` 是 `MAP_ANONYMOUS` 的简写；指定 `MAP_PRIVATE` 则是因为我们不打算共享内存。

<!-- src: P1243-04 -->
必须始终检查 `mmap()` 是否返回 `MAP_FAILED`，并最终通过 `munmap()` 解除映射。

<!-- src: P1243-05 -->
### 14.3.2 映射文件

<!-- src: P1243-06 -->
映射文件更为实用，模式也类似，只是要通过 `open()` 打开文件，并传入相应的文件描述符和文件内偏移量：

<!-- src: P1243-07a -->
```c
1  #include <fcntl.h>
2  #include <stdio.h>
3  #include <stdlib.h>
4  #include <sys/mman.h>
5  #include <sys/stat.h>
6  #include <unistd.h>
7
8  int main(void)
9  {
10          int fd;
11          char *ptr;
12          struct stat st;
13
14          fd = open("test.txt", O_RDWR);
15          if (fd == -1) {
16                  perror("open");
17                  return EXIT_FAILURE;
18           }
19
20          if (fstat(fd, &st)) {
21                  perror("fstat");
22                  return EXIT_FAILURE;
23           }
24
25          ptr = mmap(NULL, st.st_size, PROT_READ | PROT_WRITE,
26                     MAP_SHARED_VALIDATE, fd, 0);
27          if (ptr == MAP_FAILED) {
```

<!-- page: 1244 -->

<!-- src: P1244-01b -->
```c
28                  perror("mmap");
29                  return EXIT_FAILURE;
30           }
31
32          close(fd);
33
34          /* ...do things with the mapping... */
35
36          if (msync(ptr, st.st_size, MS_SYNC)) {
37                  perror("msync");
38                  return EXIT_FAILURE;
39           }
40
41          if (munmap(ptr, st.st_size)) {
42                  perror("munmap");
43                  return EXIT_FAILURE;
44           }
45
46          return EXIT_SUCCESS;
47  }
```

<!-- src: P1244-02 -->
清单 14-9：基本文件 `mmap()` 映射示例

<!-- src: P1244-03 -->
这里从文件偏移量 0 开始映射，并指定共享映射（使用 `MAP_SHARED_VALIDATE`；它与 `MAP_SHARED` 相同，但不允许无效的映射标志组合）。

<!-- src: P1244-04 -->
注意，映射完成后不必继续保持文件打开。内核已经查找到 `struct file` 对象和页缓存的 `struct address_space` 对象，并增加了该对象的引用计数，因此无须让文件一直处于打开状态。

<!-- src: P1244-05 -->
我们通过 `msync()` 将修改同步到磁盘，并指定 `MS_SYNC` 标志。除检查以外，只有这个标志真正执行了工作，因为 `MS_ASYNC` 由回写隐式处理（见第 ?? 节），而 `MS_INVALIDATE` 只检查映射是否被 `mlock()` 锁定。

<!-- src: P1244-06 -->
这样会同步地把对文件的修改写入磁盘。`munmap()` 不会隐式执行这一步；同样，内核反正会在适当时候进行回写，因此并非必要。

<!-- src: P1244-07 -->
重要的是，与任何通过 `mmap()` 创建的映射一样，长度会向上取整到页边界。因此，在上面的代码中，有可能写入超出文件大小、却仍位于含有有效数据的同一页中的位置。

<!-- src: P1244-08 -->
这种写入完全不会产生效果。通过 `mmap()` 映射文件后，不论文件大小如何变化，映射范围都会保持不变。

<!-- src: P1244-09 -->
但是，如果映射的范围大于文件大小，或者文件被截断到不再包含我们所写的那一页，会怎样？这时会发生 `SIGBUS` 错误；映射文件时，考虑这一情况十分重要。

<!-- page: 1245 -->

<!-- src: P1245-01 -->
还要注意，访问文件时若发生错误（例如网络驱动器的挂载连接中断），也会发生 `SIGBUS`。

<!-- src: P1245-02 -->
文件被删除——更准确地说，被 `unlink()`——则没有影响：这只表示文件不再从原打开位置通过硬链接可达，但它仍作为磁盘上的 inode 存在（直到我们使用完毕），因此也仍有页缓存条目。

<!-- src: P1245-03 -->
### 14.3.3 私有文件映射

<!-- src: P1245-04 -->
有时需要映射文件，但用户不希望写入持久保存到该文件，而希望修改过的文件数据被复制到匿名内存。

<!-- src: P1245-05 -->
映射文件时为 `mmap()` 设置 `MAP_PRIVATE` 标志即可实现这一点。这种文件映射方式相当高效：它通过在页缓存上建立只读的写时复制映射来实现（底层工作方式详见第 5.0.2 节）。

<!-- src: P1245-06 -->
不过，必须留意它隐含的语义，或许令人意外：如果文件中已映射的页被截断（例如文件被覆盖或缩小），用户写入的任何数据都会丢失，缓冲区会恢复为新截断后的文件内容（详见第 6.6 节）。

<!-- src: P1245-07 -->
来看一个例子：

<!-- src: P1245-08a -->
```c
1  #include <fcntl.h>
2  #include <stdbool.h>
3  #include <stdio.h>
4  #include <stdlib.h>
5  #include <string.h>
6  #include <sys/mman.h>
7  #include <sys/stat.h>
8  #include <unistd.h>
9
10  int main(void)
11  {
12          int fd;
13          char *ptr;
14          struct stat st;
15
16          fd = open("test.txt", O_RDWR);
17          if (fd == -1) {
18                  perror("open");
19                  return EXIT_FAILURE;
20           }
21
22          if (fstat(fd, &st)) {
```

<!-- page: 1246 -->

<!-- src: P1246-01b -->
```c
23                  perror("fstat");
24                  return EXIT_FAILURE;
25           }
26
27          ptr = mmap(NULL, st.st_size, PROT_READ | PROT_WRITE,
28                     MAP_PRIVATE, fd, 0);
29          if (ptr == MAP_FAILED) {
30                  perror("mmap");
31                  return EXIT_FAILURE;
32           }
33
34          close(fd);
35
36          while (true) {
37                  char chr;
38
39                  if (strncmp(ptr, "exit", 4) == 0)
40                          break;
41
42                  chr = ptr[0];
43                  if (chr < 'a' || chr == 'z') {
44                          ptr[0] = 'a';
45                  } else {
46                            ptr[0]++;
47                    }
48
49                  printf("%s", ptr);
50                  sleep(1);
51           }
52
53          if (munmap(ptr, st.st_size)) {
54                  perror("munmap");
55                  return EXIT_FAILURE;
56           }
57
58          return EXIT_SUCCESS;
59  }
```

<!-- src: P1246-02 -->
清单 14-10：`MAP_PRIVATE` 文件 `mmap()` 映射示例

<!-- src: P1246-03 -->
这个程序在循环中不断更新文件内容的首字符，使该字符被复制到一个匿名页并留在那里，同时持续输出缓冲区的内容。

<!-- src: P1246-04 -->
不过，如果另一个进程写入该文件，你可能会观察到目前写入的数据立即丢失，因为映射被“重置”为与文件相同的内容。

<!-- page: 1247 -->

<!-- src: P1247-01 -->
### 14.3.4 固定映射

<!-- src: P1247-02 -->
建立大片空的虚拟地址范围，再在其中已知的虚拟地址上创建映射，可能很有用，例如实现自定义分配器时。

<!-- src: P1247-03 -->
可以为 `mmap()` 指定 `addr` 参数并同时设置 `MAP_FIXED`。如果不设 `MAP_FIXED`，`addr` 只是一项建议，`mmap()` 可以忽略它。

<!-- src: P1247-04 -->
但有一点很重要：应先在准备映射到的地址处建立映射。这听起来令人困惑，因为覆盖已有映射似乎很奇怪，直觉上会认为它会报错。然而事实并非如此：设置了 `MAP_FIXED` 的 `mmap()` 会直接覆盖其范围内的任何映射，并以新映射取代它们。

<!-- src: P1247-05 -->
如果既要坚持使用指定地址，又不希望发生覆盖，可以指定 `MAP_FIXED_NOREPLACE`；此时已有的重叠映射会导致错误。

<!-- src: P1247-06 -->
但如果目的并非一定要使用某些特定的固定地址，而只是要知道地址是什么——例如自定义分配器——就可以先用 `PROT_NONE` 建立一个空映射，再在这个空间内建立固定映射。

<!-- src: P1247-07 -->
`PROT_NONE` 映射可以任意大；在较严格的超量提交模式下，它也不计入用量（超量提交详见第 4.1 节）；一旦访问它，还会引发缺页异常。因此，它为这种实现提供了理想的底层地址空间。

<!-- src: P1247-08 -->
来看一个例子：

<!-- src: P1247-09a -->
```c
1  #include <stdio.h>
2  #include <stdlib.h>
3  #include <sys/mman.h>
4  #include <unistd.h>
5
6  #define MAX_ALLOCS (100)
7  #define ALLOC_SIZE (1 << 20) /* 1 MiB */
8
9  int main(void)
10  {
11          int i;
12          void *span;
13          const unsigned long page_size = (unsigned long)sysconf(_SC_PAGESIZE);
14          /* 4 TiB should be sufficient. */
15          const unsigned long size = page_size << 30;
16
17          span = mmap(NULL, size, PROT_NONE, MAP_ANON | MAP_PRIVATE, -1, 0);
18          if (span == MAP_FAILED) {
19                  perror("mmap");
20                  return EXIT_FAILURE;
21           }
```

<!-- page: 1248 -->

<!-- src: P1248-01b -->
```c
22
23          for (i = 0; i < MAX_ALLOCS; i++) {
24                  void *ptr = mmap(span + i * ALLOC_SIZE, ALLOC_SIZE,
25                                   PROT_READ | PROT_WRITE,
26                                   MAP_FIXED | MAP_ANON | MAP_PRIVATE, -1, 0);
27
28                  if (ptr == MAP_FAILED) {
29                          perror("internal mmap");
30                          return EXIT_FAILURE;
31                    }
32           }
33
34          /* Do something with mappings... */
35
36          if (munmap(span, size)) {
37                  perror("munmap");
38                  return EXIT_FAILURE;
39           }
40
41          return EXIT_SUCCESS;
42  }
```

<!-- src: P1248-02 -->
清单 14-11：固定 `mmap()` 映射示例

<!-- src: P1248-03 -->
这段代码先将一大片 4 TiB 内存映射为 `PROT_NONE`，再在其中建立 100 个各为 1 MiB 的独立读写映射。这里要注意 `munmap()` 非常灵活：指定范围内的所有映射都会被释放，不论其中包含什么（其实现的详细讨论见第 5.0.6 节）。

<!-- src: P1248-04 -->
## 14.4 解读内存不足报告

<!-- src: P1248-05 -->
内存不足（OOM）杀手被调用时（OOM 杀手详见相应章节），它会输出造成内存不足状况的详情。下面考察一份出现在内核日志中、可通过 `dmesg` 查看此日志的报告示例：

<!-- src: P1248-06a -->
```text
[    5.168012] oom invoked oom-killer: gfp_mask=0x140dca(GFP_HIGHUSER_MOVABLE|__GFP_COMP|
__GFP_ZERO), order=0, oom_score_adj=0
[    5.168019] CPU: 0 PID: 246 Comm: oom Not tainted 6.0.0+ #27
[    5.168021] Hardware name: QEMU Standard PC (i440FX + PIIX, 1996), BIOS Arch Linux
1.16.2-1-1 04/01/2014
[    5.168022] Call Trace:
[    5.168026]  <TASK>
[    5.168029]  ? __dump_stack+0x1b/0x21
[    5.168034]  ? dump_stack_lvl+0x27/0x3a
[    5.168036]  ? dump_stack+0xc/0x11
[    5.168038]  ? dump_header+0x43/0x97
[    5.168040]  ? oom_kill_process+0xd0/0xd5
```

<!-- page: 1249 -->

<!-- src: P1249-01b -->
```text
[    5.168042]  ? out_of_memory+0xbf/0x225
[    5.168044]  ? __alloc_pages_may_oom+0xea/0x14f
[    5.168046]  ? __alloc_pages_slowpath+0x2b3/0x4e6
[    5.168048]  ? __alloc_pages+0x157/0x181
[    5.168050]  ? __folio_alloc+0xf/0x36
[    5.168052]  ? vma_alloc_folio+0x79/0x1d9
[    5.168054]  ? do_anonymous_page+0x86/0x31f
[    5.168056]  ? follow_page_pte+0xe3/0x2a2
[    5.168059]  ? handle_pte_fault+0x144/0x168
[    5.168060]  ? __handle_mm_fault+0x26c/0x28d
[    5.168063]  ? handle_mm_fault+0x84/0xf6
[    5.168064]  ? faultin_page+0x52/0xc3
[    5.168066]  ? __get_user_pages+0x25c/0x311
[    5.168068]  ? populate_vma_page_range+0x46/0x67
[    5.168070]  ? __mm_populate+0x6b/0x106
[    5.168071]  ? vm_mmap_pgoff+0xdd/0xeb
[    5.168074]  ? ksys_mmap_pgoff+0x4c/0x154
[    5.168076]  ? __do_sys_mmap+0x12/0x23
[    5.168078]  ? __se_sys_mmap+0x5/0xa
[    5.168079]  ? __x64_sys_mmap+0x20/0x25
[    5.168081]  ? do_syscall_64+0x5a/0x86
[    5.168083]  ? entry_SYSCALL_64_after_hwframe+0x63/0xcd
[    5.168086]  </TASK>
[    5.168087] Mem-Info:
[    5.168087] active_anon:45 inactive_anon:1997113 isolated_anon:0
active_file:301 inactive_file:300 isolated_file:0
unevictable:0 dirty:56 writeback:0
slab_reclaimable:2419 slab_unreclaimable:4196
mapped:21 shmem:80 pagetables:4493 bounce:0
kernel_misc_reclaimable:0
free:25619 free_pcp:62 free_cma:0
[    5.168090] Node 0 active_anon:180kB inactive_anon:7988452kB active_file:1204kB
inactive_file:1200kB unevictable:0kB isolated(anon):0kB isolated(file):0kB mapped:84kB
dirty:224kB writeback:0kB shmem:320kB shmem_thp: 0kB shmem_pmdmapped: 0kB anon_thp:
7897088kB writeback_tmp:0kB kernel_stack:1792kB pagetables:17972kB all_unreclaimable? yes
[    5.168093] Node 0 DMA free:15360kB boost:0kB min:124kB low:152kB high:180kB
reserved_highatomic:0KB active_anon:0kB inactive_anon:0kB active_file:0kB inactive_file:0
kB unevictable:0kB writepending:0kB present:15992kB managed:15360kB mlocked:0kB bounce:0kB
free_pcp:0kB local_pcp:0kB free_cma:0kB
[    5.168097] lowmem_reserve[]: 0 2959 7938 7938
[    5.168099] Node 0 DMA32 free:44940kB boost:0kB min:25148kB low:31432kB high:37716kB
reserved_highatomic:0KB active_anon:0kB inactive_anon:2984160kB active_file:0kB
inactive_file:0kB unevictable:0kB writepending:0kB present:3129204kB managed:3035452kB
mlocked:0kB bounce:0kB free_pcp:0kB local_pcp:0kB free_cma:0kB
[    5.168102] lowmem_reserve[]: 0 0 4978 4978
[    5.168104] Node 0 Normal free:42176kB boost:0kB min:42304kB low:52880kB high:63456kB
reserved_highatomic:0KB active_anon:180kB inactive_anon:5003724kB active_file:1604kB
```

<!-- page: 1250 -->

<!-- src: P1250-01b -->
```text
inactive_file:800kB unevictable:0kB writepending:224kB present:5242880kB managed:5097828kB
mlocked:0kB bounce:0kB free_pcp:248kB local_pcp:248kB free_cma:0kB
[    5.168107] lowmem_reserve[]: 0 0 0 0
[    5.168109] Node 0 DMA: 0*4kB 0*8kB 0*16kB 0*32kB 0*64kB 0*128kB 0*256kB 0*512kB 1*1024kB (U
) 1*2048kB (M) 3*4096kB (M) = 15360kB
[    5.168117] Node 0 DMA32: 1*4kB (M) 4*8kB (UM) 4*16kB (UM) 3*32kB (U) 3*64kB (UM) 0*128kB
1*256kB (M) 1*512kB (M) 3*1024kB (M) 2*2048kB (UM) 9*4096kB (M) = 45188kB
[    5.168127] Node 0 Normal: 340*4kB (UME) 164*8kB (UE) 113*16kB (UME) 76*32kB (UME) 53*64kB (
UE) 25*128kB (UE) 6*256kB (UME) 3*512kB (UME) 1*1024kB (E) 0*2048kB 6*4096kB (UM) = 42176
kB
[    5.168137] Node 0 hugepages_total=0 hugepages_free=0 hugepages_surp=0 hugepages_size=2048kB
[    5.168138] 706 total pagecache pages
[    5.168138] 0 pages in swap cache
[    5.168139] Free swap  = 0kB
[    5.168139] Total swap = 0kB
[    5.168140] 2097019 pages RAM
[    5.168141] 0 pages HighMem/MovableOnly
[    5.168141] 59859 pages reserved
[    5.168142] Tasks state (memory values in pages):
[    5.168142] [  pid  ]   uid  tgid total_vm      rss pgtables_bytes swapents oom_score_adj
name
[    5.168145] [    115]     0   115    12408      270    90112        0          -250 systemd-
journal
[    5.168147] [    130]     0   130     7476      429    77824        0         -1000 systemd-
udevd
[    5.168149] [    135]     0   135     7312      317    81920        0             0 (udev-
worker)
[    5.168150] [    136]     0   136     7312      317    86016        0             0 (udev-
worker)
[    5.168152] [    137]     0   137     7312      328    77824        0             0 (udev-
worker)
[    5.168153] [    138]     0   138     7312      325    86016        0             0 (udev-
worker)
[    5.168154] [    139]     0   139     7312      328    81920        0             0 (udev-
worker)
[    5.168155] [    140]     0   140     7312      318    65536        0             0 (udev-
worker)
[    5.168157] [    141]     0   141     7312      319    81920        0             0 (udev-
worker)
[    5.168158] [    142]     0   142     7312      329    81920        0             0 (udev-
worker)
[    5.168159] [    143]     0   143     7312      327    77824        0             0 (udev-
worker)
[    5.168160] [    144]     0   144     7312      322    65536        0             0 (udev-
worker)
[    5.168161] [    145]     0   145     7312      321    86016        0             0 (udev-
worker)
```

<!-- page: 1251 -->

<!-- src: P1251-01b -->
```text
[    5.168163] [    146]     0   146     7481      377    90112        0             0 (udev-
worker)
[    5.168164] [    147]     0   147     7312      323    81920        0             0 (udev-
worker)
[    5.168165] [    148]     0   148     7483      355    90112        0             0 (udev-
worker)
[    5.168166] [    149]     0   149     7312      326    81920        0             0 (udev-
worker)
[    5.168167] [    150]     0   150     7312      325    77824        0             0 (udev-
worker)
[    5.168169] [    151]     0   151     7312      326    86016        0             0 (udev-
worker)
[    5.168170] [    152]     0   152     7312      327    77824        0             0 (udev-
worker)
[    5.168171] [    153]     0   153     7312      327    77824        0             0 (udev-
worker)
[    5.168172] [    154]     0   154     7312      328    81920        0             0 (udev-
worker)
[    5.168173] [    155]     0   155     7345      341    81920        0             0 (udev-
worker)
[    5.168174] [    156]     0   156     7345      329    77824        0             0 (udev-
worker)
[    5.168175] [    157]     0   157     7312      330    77824        0             0 (udev-
worker)
[    5.168176] [    158]     0   158     7312      331    77824        0             0 (udev-
worker)
[    5.168178] [    163]    81   163     2192      131    53248        0          -900 dbus-
daemon
[    5.168179] [    166]   974   166      770       79    40960        0             0 dhcpcd
[    5.168181] [    167]     0   167     4315      242    81920        0             0 systemd-
logind
[    5.168182] [    169]     0   169      873      110    40960        0             0 dhcpcd
[    5.168183] [    170]   974   170      722       75    40960        0             0 dhcpcd
[    5.168184] [    171]   974   171      722       75    40960        0             0 dhcpcd
[    5.168186] [    183]     0   183      757       68    40960        0             0 agetty
[    5.168187] [    184]     0   184     2125      200    57344        0             0 login
[    5.168188] [    189]  1000   189     4894      377    77824        0           100 systemd
[    5.168189] [    190]   974   190      767      101    40960        0             0 dhcpcd
[    5.168191] [    191]   974   191      767      101    40960        0             0 dhcpcd
[    5.168192] [    195]  1000   195     6020      697    77824        0           100 (sd-pam)
[    5.168193] [    203]  1000   203     1846      434    49152        0             0 zsh
[    5.168194] [    246]  1000   246 33555023  1991355 16007168        0             0 oom
[    5.168195] oom-kill:constraint=CONSTRAINT_NONE,nodemask=(null),cpuset=/,mems_allowed=0,
global_oom,task_memcg=/user.slice/user-1000.slice/session-c1.scope,task=oom,pid=246,uid
=1000
[    5.168206] Out of memory: Killed process 246 (oom) total-vm:134220092kB, anon-rss:7965416kB
, file-rss:4kB, shmem-rss:0kB, UID:1000 pgtables:15632kB oom_score_adj:0
```

<!-- page: 1252 -->

<!-- src: P1252-01 -->
清单 14-12：OOM 报告示例

<!-- src: P1252-02 -->
这份报告乍看之下相当吓人，甚至似乎无从理解。因此，我们从第一行开始，逐项拆解并分析输出。

<!-- src: P1252-03 -->
### 14.4.1 失败分配的统计信息

<!-- src: P1252-04 -->
输出的第一行给出了与失败分配相关的统计信息：

<!-- src: P1252-05 -->
```text
[    5.168012] oom invoked oom-killer: gfp_mask=0x140dca(GFP_HIGHUSER_MOVABLE|
__GFP_COMP|__GFP_ZERO), order=0, oom_score_adj=0
```

<!-- src: P1252-06 -->
清单 14-13：OOM 失败分配统计信息示例

<!-- src: P1252-07 -->
这一行标识的是请求内存并引发 OOM 状况的进程。重要的是，它不一定是大量占用内存的进程：按需分页和超量提交（见第 4.1 节）意味着任何进程在任何时刻都有可能触发 OOM 状况。它只是碰巧触发这一状况的进程。

<!-- src: P1252-08 -->
这行内容由 `dump_header()` 生成，包含四项信息：

<!-- src: P1252-09 -->
**调用进程名**——导致 OOM 状况的进程名称。这个进程很可能是无辜的，只是在内存压力严重时碰巧请求了内存。上面的例子中，进程名为 `oom`。

<!-- src: P1252-10 -->
**GFP 掩码**——相关物理内存分配使用的 GFP 标志（见第 2.6 节）。这一点值得注意，因为它会表明是否指定了特定内存区（例如 `__GFP_DMA32`），或者是否对分配施加了限制条件（例如 `__GFP_ATOMIC`），从而可能导致分配不可行。上述示例则是一次相对直接的用户内存分配：`GFP_HIGHUSER_MOVABLE` 表明触发该状况的是用户分配；分配的内存必须清零（`__GFP_ZERO`）；如果它是复合页簇，还必须将其初始化为复合页簇（`__GFP_COMP`）。

<!-- src: P1252-11 -->
**请求的页簇阶数**——这是一项十分重要的信息。如果请求的是 0 阶内存，即基本页大小（x86-64 上为 4 KiB），那么高阶碎片化肯定不是内存不足状况的原因。如果请求的是高阶内存，碎片化就很可能是一个促成因素。上例中的触发分配为 0 阶，因此原因不是高阶页簇碎片化。

<!-- src: P1252-12a -->
**`oom_score_adj`**——表示用户对内存不足“评分”作出的调整，这个评分用于为可能被 OOM 杀手选中的进程赋予权重。

<!-- page: 1253 -->

<!-- src: P1253-01b -->
其工作方式详见 OOM 一章。

<!-- src: P1253-02 -->
**注意** 对于阶数超过 `PAGE_ALLOC_COSTLY_ORDER` 的高阶分配，即任何 4 阶或以上的分配，内存不足杀手不会被调用，因为在严重碎片化时，杀死进程不大可能有助于释放这种高阶内存（直接回收逻辑详见第 11.3 节）。

<!-- src: P1253-03 -->
### 14.4.2 栈跟踪

<!-- src: P1253-04 -->
紧接着是一个调用栈，说明这次分配是如何发生的：

<!-- src: P1253-05 -->
```text
[    5.168019] CPU: 0 PID: 246 Comm: oom Not tainted 6.0.0+ #27
[    5.168021] Hardware name: QEMU Standard PC (i440FX + PIIX, 1996), BIOS
Arch Linux 1.16.2-1-1 04/01/2014
[    5.168022] Call Trace:
[    5.168026]  <TASK>
[    5.168029]  ? __dump_stack+0x1b/0x21
[    5.168034]  ? dump_stack_lvl+0x27/0x3a
[    5.168036]  ? dump_stack+0xc/0x11
[    5.168038]  ? dump_header+0x43/0x97
[    5.168040]  ? oom_kill_process+0xd0/0xd5
[    5.168042]  ? out_of_memory+0xbf/0x225
[    5.168044]  ? __alloc_pages_may_oom+0xea/0x14f
[    5.168046]  ? __alloc_pages_slowpath+0x2b3/0x4e6
[    5.168048]  ? __alloc_pages+0x157/0x181
[    5.168050]  ? __folio_alloc+0xf/0x36
[    5.168052]  ? vma_alloc_folio+0x79/0x1d9
[    5.168054]  ? do_anonymous_page+0x86/0x31f
[    5.168056]  ? follow_page_pte+0xe3/0x2a2
[    5.168059]  ? handle_pte_fault+0x144/0x168
[    5.168060]  ? __handle_mm_fault+0x26c/0x28d
[    5.168063]  ? handle_mm_fault+0x84/0xf6
[    5.168064]  ? faultin_page+0x52/0xc3
[    5.168066]  ? __get_user_pages+0x25c/0x311
[    5.168068]  ? populate_vma_page_range+0x46/0x67
[    5.168070]  ? __mm_populate+0x6b/0x106
[    5.168071]  ? vm_mmap_pgoff+0xdd/0xeb
[    5.168074]  ? ksys_mmap_pgoff+0x4c/0x154
[    5.168076]  ? __do_sys_mmap+0x12/0x23
[    5.168078]  ? __se_sys_mmap+0x5/0xa
[    5.168079]  ? __x64_sys_mmap+0x20/0x25
[    5.168081]  ? do_syscall_64+0x5a/0x86
[    5.168083]  ? entry_SYSCALL_64_after_hwframe+0x63/0xcd
[    5.168086]  </TASK>
```

<!-- src: P1253-06 -->
清单 14-14：OOM 栈跟踪示例

<!-- page: 1254 -->

<!-- src: P1254-01 -->
第一行尤其指出了分配失败所在的 CPU、失败进程的 PID（本例中，名为 `oom` 的进程 PID 为 246）、内核版本（`6.0.0+`）以及构建编号（本例为 `#27`）。

<!-- src: P1254-02 -->
标题还表明内核是否受到“污染”，即是否经过可能损害其稳定性、使之与原版内核不同的修改（例如加载了源码树之外的内核模块）。本例中，内核没有受到污染。

<!-- src: P1254-03 -->
最后，还可以看到导致调用 OOM 杀手的内核栈跟踪，以及发生故障的硬件简述。

<!-- src: P1254-04 -->
从中可见，在 `__alloc_pages_slowpath()` 中进入了页分配慢速路径（即尝试过直接回收；该代码详见第 11.1 节），继而通过 `out_of_memory()` 调用了 OOM 杀手。

<!-- src: P1254-05 -->
### 14.4.3 全局空闲页统计信息

<!-- src: P1254-06 -->
接下来报告系统当前的内存状态，首先是全局页数：

<!-- src: P1254-07 -->
```text
[    5.168087] Mem-Info:
[    5.168087] active_anon:45 inactive_anon:1997113 isolated_anon:0
active_file:301 inactive_file:300 isolated_file:0
unevictable:0 dirty:56 writeback:0
slab_reclaimable:2419 slab_unreclaimable:4196
mapped:21 shmem:80 pagetables:4493 bounce:0
kernel_misc_reclaimable:0
free:25619 free_pcp:62 free_cma:0
```

<!-- src: P1254-08 -->
清单 14-15：OOM 内存信息示例——全局空闲页统计信息

<!-- src: P1254-09 -->
这是内存状态数据的摘要，由 `show_mem()` 调用输出，从全局统计信息开始（在 `show_free_areas()` 中确定）。

<!-- src: P1254-10 -->
本节各值都以基本页为单位，即最小的内存页大小。在 x86-64 上，每页为 4 KiB。全局文件后备页计数既包含已映射的页缓存条目，也包含未映射的条目。

<!-- src: P1254-11 -->
除 `free_pcp` 外，以下各项都调用 `global_node_page_state()` 或 `global_zone_page_state()`，并分别传入 `enum node_stat_item` 或 `enum zone_stat_item` 参数，指定要读取的计数器：

<!-- src: P1254-12 -->
- `active_anon`——节点计数器 `NR_ACTIVE_ANON`（`LRU_ACTIVE_ANON` 的计数器）：活跃 LRU 上的匿名页（即非文件后备页）总数。这些页近期使用过，因此不大可能在不久后被回收（LRU 链表的一般介绍见第 11.2 节）。

<!-- src: P1254-13a -->
- `inactive_anon`——节点计数器 `NR_INACTIVE_ANON`（`LRU_INACTIVE_ANON` 的计数器）：非活跃 LRU 上的匿名页总数，即

<!-- page: 1255 -->

<!-- src: P1255-01b -->
这些页近期没有使用过，因此一旦出现内存压力，就可能在不久后被回收。

<!-- src: P1255-02 -->
- `isolated_anon`——节点计数器 `NR_ISOLATED_ANON`：从 LRU 链表中（表面上是暂时地）隔离出来的匿名页总数。隔离是为了对其执行迁移、由 `madvise()` 发起的 `MADV_PAGEOUT` 请求或热插拔等操作，可通过 `folio_isolate_lru()` 或 `isolate_lru_page()` 实施。这个值和下文的 `isolated_file` 可用于判断：将页从 LRU 链表隔离出来的操作（进而使页免于回收），是否可能导致了内存不足状况。

<!-- src: P1255-03 -->
- `active_file`——节点计数器 `NR_ACTIVE_FILE`（`LRU_ACTIVE_FILE` 的计数器）：活跃 LRU 上的文件后备页总数。不包括任何 `shmem` 页，即位于 `tmpfs` 等文件系统中的 RAM 后备文件页；它们由交换空间后备，因此被当作匿名内存。

<!-- src: P1255-04 -->
- `inactive_file`——节点计数器 `NR_INACTIVE_FILE`（`LRU_INACTIVE_FILE` 的计数器）：非活跃 LRU 上的文件后备页总数，不包括 `shmem` 页。

<!-- src: P1255-05 -->
- `isolated_file`——节点计数器 `NR_ISOLATED_FILE`：为了与上面 `isolated_anon` 所述相同目的而被（表面上暂时地）隔离的文件后备页总数，但这里仅包括非 `shmem` 文件后备页。

<!-- src: P1255-06 -->
- `unevictable`——节点计数器 `NR_UNEVICTABLE`（`LRU_UNEVICTABLE` 的计数器）：置于不可逐出 LRU 链表上的页总数（实际上这些内存并未维护在某条链表上，只是被指定为不可逐出）。这些页已通过 `mlock()` 标记为锁定，随后从匿名或文件 LRU 中隔离；在解锁前它们不会被纳入回收范围，实际上把这部分用户内存固定在 RAM 中。过度锁定会造成内存压力，因此这个指标可用于判断是否出现了这种情况。

<!-- src: P1255-07 -->
- `dirty`——节点计数器 `NR_FILE_DIRTY`：已标记为脏的文件后备页总数，即文件已修改、但尚待回写到磁盘的页数。脏页数量受脏页可调参数限速，例如 `vm.dirty_ratio` 和 `vm.dirty_background_ratio`；该比率是脏页与可标脏内存总页数之比，以百分比表示（算法详见第 ?? 节；另见下文第 14.6 节）。达到前台脏页上限后，进程会因 I/O 阻塞，直到足够的回写使系统降到上限以下。文件页进入回写时，按这一统计口径便不再算脏页，因此这两项统计互不重叠。

<!-- page: 1256 -->

<!-- src: P1256-01 -->
- `writeback`——节点计数器 `NR_WRITEBACK`：正在回写的文件后备页总数（回写机制详见第 ?? 节），即正在写回磁盘的页数。如上面 `dirty` 的说明所述，这项统计与脏页统计互斥。

<!-- src: P1256-02 -->
- `slab_reclaimable`——节点计数器 `NR_SLAB_RECLAIMABLE_B`：内核分配的、可通过调用 slab“收缩器”回收的 slab 页总数。收缩器会缩小 slab 缓存，以回收更多内存（详见第 ?? 节）。

<!-- src: P1256-03 -->
- `slab_unreclaimable`——节点计数器 `NR_SLAB_UNRECLAIMABLE_B`：内核分配、但无法回收的 slab 页总数。这个字段数值很大时，可能表明内核有问题，例如某个驱动程序分配了过多内存，却没有提供回收途径。

<!-- src: P1256-04 -->
- `mapped`——节点计数器 `NR_FILE_MAPPED`：映射到至少一组进程页表中的文件后备页（不含 `shmem`）总数；同一个页缓存条目即使被多个进程映射，也只会使该统计值增加一次。

<!-- src: P1256-05 -->
- `shmem`——节点计数器 `NR_SHMEM`：已映射的 `shmem` 内存页总数。它与匿名页统计有重叠，因为这些页实际上是匿名页（更准确地说，由交换空间后备）。

<!-- src: P1256-06 -->
- `pagetables`——节点计数器 `NR_PAGETABLE`：用于填充页表、从而把页映射到用户态内存的页总数（页表的一般介绍见第 3.1 节）。

<!-- src: P1256-07 -->
- `bounce`——内存区计数器 `NR_BOUNCE`：已分配的块设备“反弹”缓冲页总数。这类页用于无法访问 CPU 所能访问的全部内存范围的设备。该功能由 `CONFIG_BOUNCE` 启用；设置 `CONFIG_HIGHMEM` 时它默认开启，也就是在 32 位系统上。本书只关注 64 位体系结构（分析依赖体系结构的功能时尤其聚焦 x86-64），所以不讨论它。

<!-- src: P1256-08 -->
- `kernel_misc_reclaimable`——节点计数器 `NR_KERNEL_MISC_RECLAIMABLE`：内核分配的非 slab 页中，其他可回收页的总数。目前似乎没有使用这一项。

<!-- src: P1256-09 -->
- `free`——内存区计数器 `NR_FREE_PAGES`：系统中完全空闲、可以分配的页总数。

<!-- src: P1256-10a -->
- `free_pcp`——这个值不来自全局节点或内存区统计，而是来自各 CPU 的每 CPU 页（PCP）数据，空闲页数由这些数据累加。PCP 接口为分配和释放少量页提供快速的每 CPU 缓存，从而提高页分配性能（完整介绍见第 2.7.3 节）。

<!-- page: 1257 -->

<!-- src: P1257-01b -->
因此，这个值是所有 CPU 上空闲 PCP 页的总数。

<!-- src: P1257-02 -->
- `free_cma`——内存区计数器 `NR_FREE_CMA_PAGES`：空闲 CMA 页总数；这一主题不在本书范围内。

<!-- src: P1257-03 -->
### 14.4.4 每节点统计信息

<!-- src: P1257-04 -->
接下来，报告每个在线节点的统计信息：

<!-- src: P1257-05 -->
```text
[    5.168090] Node 0 active_anon:180kB inactive_anon:7988452kB active_file
:1204kB inactive_file:1200kB unevictable:0kB isolated(anon):0kB isolated(
file):0kB mapped:84kB dirty:224kB writeback:0kB shmem:320kB shmem_thp: 0
kB shmem_pmdmapped: 0kB anon_thp: 7897088kB writeback_tmp:0kB
kernel_stack:1792kB pagetables:17972kB all_unreclaimable? yes
```

<!-- src: P1257-06 -->
清单 14-16：OOM 内存信息示例——每节点统计信息

<!-- src: P1257-07 -->
这些字段大体上提供与前述相同的数据，只是改用 KiB 表示；注意，本例中只有一个节点。以下检查额外字段；它们同样由 `show_free_areas()` 输出，均来自 `global_node_page_state()`：

<!-- src: P1257-08 -->
- `shmem_thp`——`NR_SHMEM_THPS`：用作 `shmem` 的内存容量，以 KiB 为单位。这些页映射由 RAM 后备文件系统（例如 `tmpfs`）中的文件构成，在物理上足够连续，因此可通过透明大页机制映射为大页（THP 详见大页一章）。

<!-- src: P1257-09 -->
- `shmem_pmdmapped`——`NR_SHMEM_PMDMAPPED`：当前在 PMD 页表层级映射的 `shmem` 内存容量，以 KiB 为单位（即实际上正作为大页使用的内存）。

<!-- src: P1257-10 -->
- `anon_thp`——`NR_ANON_THPS`：当前由透明大页系统映射为大页的匿名内存（即非文件后备内存）容量，以 KiB 为单位。

<!-- src: P1257-11 -->
- `writeback_tmp`——`NR_WRITEBACK_TEMP`：当前正从临时缓冲区回写的文件后备内存容量，以 KiB 为单位。目前只有 FUSE 用户态文件系统接口使用它。

<!-- src: P1257-12 -->
- `kernel_stack`——`NR_KERNEL_STACK_KB`：进程内核部分关联的栈所使用的内存容量，以 KiB 为单位。内核的进程派生代码在 `account_kernel_stack()` 中更新这一数值（调用处为 `exit_task_stack_account()` 和 `dup_task_struct()`）。

<!-- src: P1257-13a -->
- `all_unreclaimable?`——如果间接回收（由 `kswapd` 内核线程执行，详见第 11.4 节）连续数次无法在某个节点上释放任何页，就会尝试直接回收；直接回收会采取更激进的措施释放内存（其工作方式见第 11.3 节）。

<!-- page: 1258 -->

<!-- src: P1258-01b -->
此时，该节点被认为不可回收，这个字段就设为 `yes`；否则设为 `no`。它由 `pg_data_t->kswapd_failures` 决定：每次 `balance_pgdat()` 在回收内存时无法取得进展，该值就增加；若它达到或超过 `MAX_RECLAIM_RETRIES`（硬编码为 16），就认为该节点不可回收。

<!-- src: P1258-02 -->
### 14.4.5 各内存区的统计信息

<!-- src: P1258-03 -->
随后，对每个在线节点中的每个内存区，报告与 `/proc/zoneinfo` 中所见类似的内存区统计信息：

<!-- src: P1258-04 -->
```text
[    5.168093] Node 0 DMA free:15360kB boost:0kB min:124kB low:152kB high:180
kB reserved_highatomic:0KB active_anon:0kB inactive_anon:0kB active_file
:0kB inactive_file:0kB unevictable:0kB writepending:0kB present:15992kB
managed:15360kB mlocked:0kB bounce:0kB free_pcp:0kB local_pcp:0kB
free_cma:0kB
[    5.168097] lowmem_reserve[]: 0 2959 7938 7938
[    5.168099] Node 0 DMA32 free:44940kB boost:0kB min:25148kB low:31432kB
high:37716kB reserved_highatomic:0KB active_anon:0kB inactive_anon
:2984160kB active_file:0kB inactive_file:0kB unevictable:0kB writepending
:0kB present:3129204kB managed:3035452kB mlocked:0kB bounce:0kB free_pcp
:0kB local_pcp:0kB free_cma:0kB
[    5.168102] lowmem_reserve[]: 0 0 4978 4978
[    5.168104] Node 0 Normal free:42176kB boost:0kB min:42304kB low:52880kB
high:63456kB reserved_highatomic:0KB active_anon:180kB inactive_anon
:5003724kB active_file:1604kB inactive_file:800kB unevictable:0kB
writepending:224kB present:5242880kB managed:5097828kB mlocked:0kB bounce
:0kB free_pcp:248kB local_pcp:248kB free_cma:0kB
[    5.168107] lowmem_reserve[]: 0 0 0 0
```

<!-- src: P1258-05 -->
清单 14-17：OOM 内存信息示例——各内存区统计信息

<!-- src: P1258-06 -->
重要的是，这里显示了每个内存区的水位线与空闲页数，从而清楚表明导致内存不足的状况。例如，若原因不是碎片化造成的高阶页分配失败，便很可能是跌破了最低水位线。

<!-- src: P1258-07 -->
水位线详见第 2.4 节。一般来说，某个内存区的空闲内存一旦低于低水位线，就会通过后台内核线程启动间接回收（见第 11.4 节）；达到高水位线时则停止。

<!-- src: P1258-08 -->
当空闲内存低于最低水位线时，会尝试直接回收——这是一种更激进、会阻塞进程的释放内存方式（见第 11.3 节）。如果仍无法取得进展，就会调用内存不足杀手。

<!-- src: P1258-09 -->
来看示例中的水位线：

<!-- page: 1259 -->

<!-- src: P1259-01 -->
表 14-1：OOM 水位线状态示例（KiB）

| 内存区 | 最低 | 低 | 高 | 空闲 |
|---|---:|---:|---:|---:|
| DMA | 124 | 152 | 180 | 15,360 |
| DMA32 | 45,060 | 51,344 | 37,57,628 | 44,940 |
| Normal | 42,304 | 52,880 | 63,456 | 42,176 |

<!-- src: P1259-02 -->
清单 14-17 的输出列出了每个内存区的低内存储备统计，标为 `lowmem_reserve[]`。它们等同于 `/proc/zoneinfo` 中的保护值；第 2.4.1 节已有详细说明。上例中，每条数据有四个数，分别对应节点中的四个内存区（注意最后的 `Movable` 内存区在此例中为空，所以没有单独显示其统计信息）。

<!-- src: P1259-03 -->
每个低内存储备数值表示：为了考虑从当前内存区之上的内存区分配，还必须额外保留多少页。例如，从 `DMA32` 分配时，`DMA` 需要保留 2,959 页，即 11,836 KiB；从 `Normal` 分配时，需要保留 7,938 页，即 31,752 KiB，依此类推。

<!-- src: P1259-04 -->
如果考虑低内存储备值，并假设失败的分配来自 `Normal` 内存区（除非输出中出现了指定其他内存区的 GFP 标志，否则就是这种情况；本例中没有），就得到以下数值：

<!-- src: P1259-05 -->
表 14-2：计入低内存储备后的 OOM 水位线状态示例（KiB）

| 内存区 | 最低 | 低 | 高 | 空闲 |
|---|---:|---:|---:|---:|
| DMA | 31,876 | 31,904 | 31,932 | 15,360 |
| DMA32 | 25,148 | 31432 | 37,716 | 44,940 |
| Normal | 42,304 | 52,880 | 63,456 | 42,176 |

<!-- src: P1259-06 -->
计入低内存储备后，立刻可以看出没有任何内存区能够满足内存请求。这就是内存不足状况发生的原因：各内存区的空闲页数都低于最低水位线，而且所有回收尝试都已进行。

<!-- src: P1259-07 -->
注意，如果任何内存区施加了“提升”，表明页块碎片化尤其严重，就应把提升值加到每条水位线上。上例没有提升（详见第 2.5 节）。

<!-- src: P1259-08 -->
每个节点的每个内存区都列在报告中，并给出节点编号、内存区名称及若干由 `show_free_areas()` 确定的统计值（全部以基本页为单位）：

<!-- src: P1259-09 -->
- `free`——内存区中的空闲页数。

<!-- src: P1259-10 -->
- `boost`——施加的水位线提升量。页块发生碎片化时，会提高内存区水位线，以降低碎片化造成内存不足的概率。这个值由 `boost_watermark()` 设置，后者由 `steal_suitable_fallback()` 触发。更多细节见第 2.4 节。

<!-- page: 1260 -->

<!-- src: P1260-01 -->
- `min`——该内存区的最低水位线。

<!-- src: P1260-02 -->
- `low`——该内存区的低水位线。

<!-- src: P1260-03 -->
- `high`——该内存区的高水位线。

<!-- src: P1260-04 -->
- `reserved_highatomic`——`struct zone->nr_reserved_highatomic`：可专门为高阶原子上下文分配预留一定数量的页，因为以其他方式取得这类页可能不可行。这个字段包含为此目的预留的页数。详见第 2.4 节。

<!-- src: P1260-05 -->
- `active_anon`——该内存区中位于活跃 LRU 的匿名基本页数，即不大可能很快被回收的页数。通过 `zone_page_state()` 读取 `NR_ZONE_ACTIVE_ANON` 字段确定。

<!-- src: P1260-06 -->
- `inactive_anon`——该内存区中位于非活跃 LRU 的匿名基本页数，即更可能很快被回收的页数。通过 `zone_page_state()` 读取 `NR_ZONE_INACTIVE_ANON` 字段确定。

<!-- src: P1260-07 -->
- `active_file`——该内存区中位于活跃 LRU 的文件后备基本页数，即更可能很快被回收的页数。通过 `zone_page_state()` 读取 `NR_ZONE_ACTIVE_FILE` 字段确定。

<!-- src: P1260-08 -->
- `inactive_file`——该内存区中位于非活跃 LRU 的文件后备基本页数，即较不可能很快被回收的页数。通过 `zone_page_state()` 读取 `NR_ZONE_INACTIVE_FILE` 字段确定。

<!-- src: P1260-09 -->
- `unevictable`——该内存区中已被 `mlock()` 锁定的页数，因此这些页不在任何 LRU 上，也完全不参与回收。如果数值很高，由于无法回收这些页，内存压力就会增加。通过 `zone_page_state()` 读取 `NR_ZONE_UNEVICTABLE` 字段确定。

<!-- src: P1260-10 -->
- `writepending`——该内存区中处于以下任一状态的页数：已标脏、等待回写到执行回写的文件系统；正在回写；或者等待被清理。通过 `zone_page_state()` 读取 `NR_ZONE_WRITE_PENDING` 字段确定。页被标脏时由 `folio_account_dirtied()` 更新，页被清理时由 `folio_account_cleaned()` 和 `folio_clear_dirty_for_io()` 更新，回写开始和结束时分别由 `__folio_start_writeback()` 和 `__folio_end_writeback()` 更新（回写详见第 ?? 节）。

<!-- src: P1260-11 -->
- `present`——`struct zone->present_pages`：内存区中实际存在的页数，即该内存区所跨原始范围内有物理内存后备的页数。

<!-- src: P1260-12 -->
- `managed`——`struct zone->managed_pages`：内存区中受管理的页数，即可供伙伴分配器使用的实际存在页数（无论目前是否已分配）。

<!-- page: 1261 -->

<!-- src: P1261-01 -->
- `mlocked`——已标记为 `mlock()` 锁定的常驻页数。它可能不同于上面的 `unevictable` 值，因为锁定页与将其放入不可逐出链表并非恰好同时发生。通过 `zone_page_state()` 读取 `NR_MLOCK` 字段确定。

<!-- src: P1261-02 -->
- `bounce`——该内存区中的反弹缓冲区数量。在 64 位系统上，这几乎不可能有意义；更多细节见上文第 14.2 节中的说明。

<!-- src: P1261-03 -->
- `free_pcp`——该内存区所有 CPU 上空闲的每 CPU 页（PCP）数量。PCP 详见第 2.7.3 节。这个值由 `show_free_areas()` 对每个在线 CPU 的 `struct zone->per_cpu_pageset` 值求和得出。

<!-- src: P1261-04 -->
- `local_pcp`——该内存区本地 CPU 上空闲的每 CPU 页（PCP）数量。PCP 详见第 2.7.3 节。

<!-- src: P1261-05 -->
- `free_cma`——与 Linux CMA 功能相关；该功能不在本书范围内。

<!-- src: P1261-06 -->
### 14.4.6 内存区的伙伴页统计信息

<!-- src: P1261-07 -->
随后，各节点和内存区输出伙伴页统计信息，详情与 `/proc/buddyinfo` 类似：

<!-- src: P1261-08 -->
```text
[    5.168109] Node 0 DMA: 0*4kB 0*8kB 0*16kB 0*32kB 0*64kB 0*128kB 0*256kB
0*512kB 1*1024kB (U) 1*2048kB (M) 3*4096kB (M) = 15360kB
[    5.168117] Node 0 DMA32: 1*4kB (M) 4*8kB (UM) 4*16kB (UM) 3*32kB (U) 3*64
kB (UM) 0*128kB 1*256kB (M) 1*512kB (M) 3*1024kB (M) 2*2048kB (UM) 9*4096
kB (M) = 45188kB
[    5.168127] Node 0 Normal: 340*4kB (UME) 164*8kB (UE) 113*16kB (UME) 76*32
kB (UME) 53*64kB (UE) 25*128kB (UE) 6*256kB (UME) 3*512kB (UME) 1*1024kB
(E) 0*2048kB 6*4096kB (UM) = 42176kB
[    5.168137] Node 0 hugepages_total=0 hugepages_free=0 hugepages_surp=0
hugepages_size=2048kB
```

<!-- src: P1261-09 -->
清单 14-18：OOM 内存信息示例——内存区伙伴页统计信息

<!-- src: P1261-10 -->
这里按不同的物理连续块大小，列出了伙伴分配器（内核底层物理内存分配器，详见第 2.7 节）的可用页数；这些块分别对应阶数递增的页簇。页簇的阶数表示它跨越的相邻物理基本页数是 2 的多少次幂。例如，1 阶页簇为 2<sup>1</sup> = 2 页，2 阶为 2<sup>2</sup> = 4 页，10 阶为 2<sup>10</sup> = 1024 页，依此类推。

<!-- src: P1261-11a -->
报告末尾还列出每节点的大页数据。本例取自 x86-64 系统，基本页大小为 4 KiB，系统只有一个节点、三个内存区（`DMA`、`DMA32` 和 `Normal`）。每个页簇阶数的大小都明确列出，后面还跟着一系列

<!-- page: 1262 -->

<!-- src: P1262-01b -->
括号中的字母，表示该阶有哪些迁移类型的页块可用。

<!-- src: P1262-02 -->
迁移类型决定内存页块应优先用于什么用途。这样划分内存，是为了避免混用可移动内存（例如内核可随意迁移的用户内存）与不可移动内存（例如无法迁移的内核内存）。

<!-- src: P1262-03 -->
内存释放回伙伴分配器时，分配器会把相邻内存块合并为更高阶的页簇。如果本可合并的某些内存目前仍已分配，只要它可移动，内核就能将其迁往别处，让合并继续，并扩大物理连续内存（迁移与内存紧缩详见相应章节）。

<!-- src: P1262-04 -->
然而，只要块中间有一个不可移动页，在该页释放之前，整块内存就会保持碎片化。因此，将内存划分为称作“页块”的分块（阶数为 `pageblock_order`，x86-64 上通常为 9 阶），并使同一页块具有相同迁移类型，是一种降低碎片化的启发式方法。

<!-- src: P1262-05 -->
迁移类型的详细分析见第 2.5 节。此处从迁移类型到缩写的映射由 `show_migration_types()` 完成，如下所示：

<!-- src: P1262-06 -->
- `U`——`MIGRATE_UNMOVABLE`，不可移动：既无法通过任何方式回收、也无法迁移的内核分配。

<!-- src: P1262-07 -->
- `M`——`MIGRATE_MOVABLE`，可移动：能够迁移的用户态分配。

<!-- src: P1262-08 -->
- `E`——`MIGRATE_RECLAIMABLE`，可移动：能够通过缩小而回收的内核 slab 分配，因此实际上可以移动。

<!-- src: P1262-09 -->
- `H`——`MIGRATE_HIGHATOMIC`，高阶原子分配：专门为高阶原子内存分配保留的内存；这类分配在原子模式下运行，不能等待获取内存。

<!-- src: P1262-10 -->
- `C`——`MIGRATE_CMA`，CMA：CMA 内存，不在本书范围内。

<!-- src: P1262-11 -->
- `I`——`MIGRATE_ISOLATE`，已隔离：由 `CONFIG_MEMORY_ISOLATION` 功能定义的已隔离（不可分配）内存；该功能不在本书范围内。

<!-- src: P1262-12 -->
如果需要某种迁移类型的内存，而内存区中缺少该类型，就可以从另一类型取得。其实现机制相当复杂，而且是启发式的（更多细节仍见第 2.5 节）。

<!-- src: P1262-13 -->
最坏情况下，可以通过拆分页块容许碎片化；不过会尽量避免这样做，因为这有违维护这一启发式划分的初衷。相反，更倾向于一次“窃取”整个页块，即一次性将其转换为所需迁移类型（第 2.5 节详细讨论了这套逻辑）。

<!-- src: P1262-14 -->
以下是几条有用的经验法则：

<!-- page: 1263 -->

<!-- src: P1263-01 -->
- `H`、`C`、`I` 迁移类型完全不能被“窃取”，也不能从中取页。它们确实是数量有限的资源。

<!-- src: P1263-02 -->
- 达到或超过页块阶数的迁移类型几乎无关紧要，因为可以立即窃取这些页块。因此，如果在（例如 x86-64 上）9 阶或更高阶仍有空闲内存，迁移类型碎片化就不大可能成为问题。

<!-- src: P1263-03 -->
- 同样，达到或超过半页块阶数的页簇（例如页块阶数为 9 时的 4 阶）也可能被窃取。

<!-- src: P1263-04 -->
- 分配不可移动或可回收内存时，总会直接窃取可移动页块。

<!-- src: P1263-05 -->
一般来说，只有高阶伙伴页显著不足、可能表明存在碎片化时，才真正值得评估这些值。检查各阶迁移类型的分布，也许可以辨别哪类分配可能导致了碎片化。

<!-- src: P1263-06 -->
将示例报告中的伙伴统计展开为表格：

<!-- src: P1263-07 -->
表 14-3：OOM 空闲伙伴页示例

```text
Zone
Order/Migrate types
Total Free
0       1      2       3      4     5     6     7     8   9    10
DMA    0       0      0       0      0     0     0     0     1 U 1 M   3  M  15,360 KiB
DMA32  1  M    4  UM  4  UM   3  U    3  UM  0     1 M   1 M   3 M 2 UM  9  M  45,188 KiB
Normal 340 UME 164 UE 113 UME 76 UME 53 UE 25 UE 6 UME 3 UME 1 E 0     6  UM 42,176 KiB
```

<!-- src: P1263-08 -->
### 14.4.7 全局统计信息

<!-- src: P1263-09 -->
输出的“显示内存”部分最后给出一些全局统计信息：

<!-- src: P1263-10 -->
```text
[    5.168138] 706 total pagecache pages
[    5.168138] 0 pages in swap cache
[    5.168139] Free swap  = 0kB
[    5.168139] Total swap = 0kB
[    5.168140] 2097019 pages RAM
[    5.168141] 0 pages HighMem/MovableOnly
[    5.168141] 59859 pages reserved
```

<!-- src: P1263-11 -->
清单 14-19：OOM 全局统计信息示例

<!-- src: P1263-12 -->
这里的各项统计都比较容易理解，但要注意，“reserved”指系统预留、因此不可分配的物理内存，而非内存管理中这个词的其他含义；它等于各内存区 `present` 页数与 `managed` 页数之差的总和（详见第 2.4 节）。

<!-- src: P1263-13 -->
注意，上述所有“显示内存”信息也可以通过 `sysrq-trigger` 接口取得，只需指定 `m` 选项。例如：

<!-- page: 1264 -->

<!-- src: P1264-01 -->
```text
$ echo m | sudo tee /proc/sysrq-trigger >/dev/null
$ dmesg
... details as above ...
```

<!-- src: P1264-02 -->
清单 14-20：从 `/proc/sysrq-trigger` 获取内存信息的示例

<!-- src: P1264-03 -->
### 14.4.8 内存不足杀手报告

<!-- src: P1264-04 -->
最后，报告还列出了所有正在运行的进程，展示 OOM 杀手的决策过程：

<!-- src: P1264-05a -->
```text
[    5.168142] [  pid  ]   uid  tgid total_vm      rss pgtables_bytes swapents oom_score_adj
name
[    5.168145] [    115]     0   115    12408      270    90112        0          -250 systemd-
journal
[    5.168147] [    130]     0   130     7476      429    77824        0         -1000 systemd-
udevd
[    5.168149] [    135]     0   135     7312      317    81920        0             0 (udev-
worker)
[    5.168150] [    136]     0   136     7312      317    86016        0             0 (udev-
worker)
[    5.168152] [    137]     0   137     7312      328    77824        0             0 (udev-
worker)
[    5.168153] [    138]     0   138     7312      325    86016        0             0 (udev-
worker)
[    5.168154] [    139]     0   139     7312      328    81920        0             0 (udev-
worker)
[    5.168155] [    140]     0   140     7312      318    65536        0             0 (udev-
worker)
[    5.168157] [    141]     0   141     7312      319    81920        0             0 (udev-
worker)
[    5.168158] [    142]     0   142     7312      329    81920        0             0 (udev-
worker)
[    5.168159] [    143]     0   143     7312      327    77824        0             0 (udev-
worker)
[    5.168160] [    144]     0   144     7312      322    65536        0             0 (udev-
worker)
[    5.168161] [    145]     0   145     7312      321    86016        0             0 (udev-
worker)
[    5.168163] [    146]     0   146     7481      377    90112        0             0 (udev-
worker)
[    5.168164] [    147]     0   147     7312      323    81920        0             0 (udev-
worker)
[    5.168165] [    148]     0   148     7483      355    90112        0             0 (udev-
worker)
[    5.168166] [    149]     0   149     7312      326    81920        0             0 (udev-
worker)
```

<!-- page: 1265 -->

<!-- src: P1265-01b -->
```text
[    5.168167] [    150]     0   150     7312      325    77824        0             0 (udev-
worker)
[    5.168169] [    151]     0   151     7312      326    86016        0             0 (udev-
worker)
[    5.168170] [    152]     0   152     7312      327    77824        0             0 (udev-
worker)
[    5.168171] [    153]     0   153     7312      327    77824        0             0 (udev-
worker)
[    5.168172] [    154]     0   154     7312      328    81920        0             0 (udev-
worker)
[    5.168173] [    155]     0   155     7345      341    81920        0             0 (udev-
worker)
[    5.168174] [    156]     0   156     7345      329    77824        0             0 (udev-
worker)
[    5.168175] [    157]     0   157     7312      330    77824        0             0 (udev-
worker)
[    5.168176] [    158]     0   158     7312      331    77824        0             0 (udev-
worker)
[    5.168178] [    163]    81   163     2192      131    53248        0          -900 dbus-
daemon
[    5.168179] [    166]   974   166      770       79    40960        0             0 dhcpcd
[    5.168181] [    167]     0   167     4315      242    81920        0             0 systemd-
logind
[    5.168182] [    169]     0   169      873      110    40960        0             0 dhcpcd
[    5.168183] [    170]   974   170      722       75    40960        0             0 dhcpcd
[    5.168184] [    171]   974   171      722       75    40960        0             0 dhcpcd
[    5.168186] [    183]     0   183      757       68    40960        0             0 agetty
[    5.168187] [    184]     0   184     2125      200    57344        0             0 login
[    5.168188] [    189]  1000   189     4894      377    77824        0           100 systemd
[    5.168189] [    190]   974   190      767      101    40960        0             0 dhcpcd
[    5.168191] [    191]   974   191      767      101    40960        0             0 dhcpcd
[    5.168192] [    195]  1000   195     6020      697    77824        0           100 (sd-pam)
[    5.168193] [    203]  1000   203     1846      434    49152        0             0 zsh
[    5.168194] [    246]  1000   246 33555023  1991355 16007168        0             0 oom
[    5.168195] oom-kill:constraint=CONSTRAINT_NONE,nodemask=(null),cpuset=/,mems_allowed=0,
global_oom,task_memcg=/user.slice/user-1000.slice/session-c1.scope,task=oom,pid=246,uid
=1000
[    5.168206] Out of memory: Killed process 246 (oom) total-vm:134220092kB, anon-rss:7965416kB
, file-rss:4kB, shmem-rss:0kB, UID:1000 pgtables:15632kB oom_score_adj:0
```

<!-- src: P1265-02 -->
清单 14-21：OOM 杀死进程报告示例

<!-- src: P1265-03 -->
这里列出系统中所有正在运行的进程、各自的 OOM 评分调整值（详见第 ?? 节），以及若干统计值，包括内核视角下每个进程的 PID 与其 TGID（线程组 ID）。OOM 评分调整值用于提高或降低 OOM 杀手杀死该进程的可能性。

<!-- page: 1266 -->

<!-- src: P1266-01 -->
该输出由 `dump_tasks()` 生成，它对每个线程调用 `dump_task()`。需要注意，在 Linux 中，每个独立线程都实现为一个单独的进程，只不过它与原始进程及该进程最初创建的其他线程共享虚拟地址空间。

<!-- src: P1266-02 -->
因此，用户态遇到的“PID”实际上是一个 TGID 值。要将这里的 PID 与用户态所理解的 PID 对应起来，应查看 TGID 列。

<!-- src: P1266-03 -->
报告显示了每个线程占用的总虚拟地址空间、其常驻集大小（RSS）、存储页表数据所用的内存以及交换空间。决定杀死哪个进程的因素，是后三项数值的组合，其中最重要的是 RSS，并受到 `oom_score_adj` 值的调整。

<!-- src: P1266-04 -->
OOM 杀手还会显示施加于此次分配、可能影响 OOM 决策的任何约束（这涉及内存 cgroup 和 NUMA 内存策略，均不在本书范围内）。

<!-- src: P1266-05 -->
最后，报告会摘要说明被杀死的进程及其统计信息（分别列出匿名、非 `shmem` 文件后备和 `shmem` 常驻内存），还有页表数值和 `oom_score_adj` 值。

<!-- src: P1266-06 -->
内核如何处理内存不足状况，详见 OOM 杀手一章。

<!-- src: P1266-07 -->
## 14.5 procfs 内存接口

<!-- src: P1266-08 -->
procfs 文件系统提供大量内存管理专用信息，可用于了解进程及整个系统的内存状态。

<!-- src: P1266-09 -->
内核提供多种不同的内存接口：

<!-- src: P1266-10 -->
- `/proc/vmstat`——所有全局内存统计计数器的封装接口，以原始形式列出。它以基本页为单位，列出内核中的所有计数项。内核实现位于 `vmstat_show()`。

<!-- src: P1266-11 -->
- `/proc/meminfo`——`vmstat` 虽然在计数器方面很全面，却缺少总内存、启发式计算的可用内存等基本信息和其他有用的计算结果。因此，`meminfo` 是更有用的全局内存信息主要来源，为方便起见以千字节表示。内核实现位于 `meminfo_proc_show()`。

<!-- src: P1266-12 -->
- `/proc/zoneinfo`——显示每节点统计信息，随后显示每内存区统计信息、页数、低内存储备值和水位线。此外还显示每内存区的页集合（即每 CPU 页，PCP；见第 2.7.3 节）。内核实现位于 `zoneinfo_show()`。

<!-- src: P1266-13 -->
- `/proc/buddyinfo`——提供每个节点、内存区和页簇阶数的空闲页数。内核实现位于 `frag_show()`。

<!-- page: 1267 -->

<!-- src: P1267-01 -->
- `/proc/pagetypeinfo`——需要较高权限。输出页块阶数（页块概念详见物理内存一章），并显示每页块隐含的页数、一张按节点、内存区和迁移类型列出空闲页数的表，以及一张按节点和内存区列出分配给各迁移类型的页块数的表。内核实现位于 `pagetypeinfo_show()`。如果指定了 `CONFIG_PAGE_OWNER` 配置选项，还会显示额外数据；不过这一功能不在本书讨论范围内。

<!-- src: P1267-02 -->
- `/proc/pressure/memory`——属于 PSI（压力停顿信息，Pressure Stall Information）框架的接口，该框架试图反映内存压力。它输出滚动平均值，表示部分进程因内存而停顿的进程运行时间比例。内核实现位于 `psi_memory_show()`。

<!-- src: P1267-03 -->
- `/proc/slabinfo`——需要较高权限。输出各类 slab 缓存对象中已分配和空闲对象的数量（详见 slab 一章）。内核实现位于 `slab_show()`。

<!-- src: P1267-04 -->
- `/proc/vmallocinfo`——需要较高权限。列出已分配的内核 `vmalloc` 地址范围；若能确定分配函数，还会列出该函数和范围大小。出于安全原因，这里的指针会被混淆（除非传入内核命令行选项 `no_hash_pointers`）。内核实现位于 `s_show()`。

<!-- src: P1267-05 -->
- `/proc/kcore`——以 ELF 核心转储文件的形式映射系统物理内存。如果工具拥有符号信息，就能定位文件位置，并按需访问内存，对运行中的内核进行调试。实现位于 `fs/proc/kcore.c`。本书不讨论这一接口，但它可让 `crash` 和 `drgn` 等调试器取得运行中内核的调试信息。

<!-- src: P1267-06 -->
- `/proc/kpagecount`、`/proc/kpageflags`——需要较高权限。它们属于 `pagemap` 实现，分别让用户获取某个物理内存页映射进用户空间的次数（即映射计数），以及页表标志。把这些文件视为 64 位整数数组，并定位到页框号（PFN）索引，即可取得数值。PFN 是物理页的索引，等于物理地址除以系统页大小。内核实现分别位于 `kpageflags_read()` 和 `kpagecount_read()`。

<!-- src: P1267-07a -->
- `/proc/$pid/status`、`/proc/$pid/stat`、`/proc/$pid/statm`——显示进程状态，包括内存统计信息，其中最重要的是 `VmRSS` 和 `VmHWM`，分别表示进程当前与峰值的常驻集大小。

<!-- page: 1268 -->

<!-- src: P1268-01b -->
内核实现位于 `task_mem()`。

<!-- src: P1268-02 -->
- `/proc/$pid/maps`、`/proc/$pid/smaps`、`/proc/$pid/smaps_rollup`——这组接口非常有用，也很重要。它们遍历进程页表，汇总进程内每个映射的数据，列出虚拟地址范围、权限、偏移量；若映射文件，则列出文件路径和设备主／次设备号；否则列出匿名映射的名称（若有）。`maps` 为每个映射提供一行数据；`smaps` 除此之外还提供底层物理页的汇总统计；`smaps_rollup` 输出总虚拟地址范围，并汇总整个进程的这些统计值。内核实现分别位于 `show_map()`、`show_smap()` 和 `show_smaps_rollup()`。

<!-- src: P1268-03 -->
- `/proc/$pid/map_files`——这是一份方便的已映射文件列表，形式是一组名称为 `from-to` 的子目录项；其中 `from` 和 `to` 是覆盖该范围的十六进制页对齐地址，每项都是指向所映射文件的符号链接。内核实现位于 `proc_map_files_readdir()`。

<!-- src: P1268-04 -->
- `/proc/$pid/numa_map`——与 `maps` 接口类似，列出映射并附带 NUMA 详情。`Nx=y` 表示节点 `x` 上映射了 `y` 个页；`mapmax` 表示扫描期间发现的、映射该范围内某一个页的最大进程数；此外还有其他统计信息。内核实现位于 `show_numa_map()`。

<!-- src: P1268-05 -->
- `/proc/$pid/oom_score`、`/proc/$pid/oom_adj`、`/proc/$pid/oom_score_adj`——`oom_score` 读取进程当前的内存不足（OOM）杀手“评分”（表示其占用多少内存，并包含调整值）；`oom_score_adj` 允许按进程手动调整这一评分（`oom_adj` 已弃用）。`oom_score_adj` 以总 RAM 与交换空间的千分之一为单位，范围为 -1000（-100%）至 1000（+100%）。`oom_score` 的表示方式相同，但归一化到 0 至 2000。更多细节见第 13 章及第 13.2.1、13.2 节。`oom_score` 的内核实现位于 `proc_oom_score()`；`oom_score_adj_read()` 负责读取调整值，`oom_score_adj_write()` 负责写入。

<!-- src: P1268-06 -->
- `/proc/$pid/pagemap`——一系列 64 位值，虚拟地址空间中的每个页对应一个值。把文件定位到虚拟页号乘以 `sizeof(uint64_t)`（即 8）的位置，就能取得相应的值。`pagemap` 文档对此有说明。每个值编码多个字段，表明页是否在 RAM 中、是否已换出、是否完全不存在；若页存在，还包括底层物理页的页框号（PFN），以及其他值。内核实现位于 `pagemap_read()`。

<!-- page: 1269 -->

<!-- src: P1269-01 -->
- `/proc/$pid/mem`——提供对进程整个虚拟地址空间的直接访问。只有该进程本身，或具有足够权限、能够为跟踪目的附加到该进程的其他进程，才能访问。调试器等会使用它；该文件可读可写。文件偏移量（通过定位调整）指定要读取或写入的虚拟地址。内核通过 `mem_rw()` 实现该功能，后者在 `access_remote_vm()` 中使用“获取用户页”（GUP）功能（详见第 8.1.2 节）。

<!-- src: P1269-02 -->
这些接口大体上易于理解，而且多数在 procfs 手册页中已有很好的文档。因此，这里不逐个深入讨论，而是花些时间详细考察其中几个，看看可以从中获得什么信息。

<!-- src: P1269-03 -->
### 14.5.1 速览：物理内存

<!-- src: P1269-04 -->
让我们通过 procfs 接口检查物理内存状态。首先查看 `/proc/meminfo`，它提供可用空闲内存的详情，如上文第 14.1 节所述：

<!-- src: P1269-05 -->
```text
MemTotal:        4000696 kB
MemFree:          302552 kB
MemAvailable:    3112644 kB
```

<!-- src: P1269-06 -->
清单 14-22：`/proc/meminfo` 中空闲内存字段示例

<!-- src: P1269-07 -->
这些字段由 `meminfo_proc_show()` 计算，是理解可用空闲内存的基础：它们分别是系统安装的可用物理内存总量、空闲内存量，以及假定释放可回收内存后的可用内存量。

<!-- src: P1269-08 -->
接下来查看 `/proc/zoneinfo`，它提供系统内存状态的每节点、每内存区详情（这里只关注最重要的数值）：

<!-- src: P1269-09a -->
```text
Node 0, zone      DMA
per-node stats
nr_inactive_anon 4014
nr_active_anon 43
nr_inactive_file 7977
nr_active_file 9454
nr_unevictable 0
nr_slab_reclaimable 3308
nr_slab_unreclaimable 3963
...
nr_anon_pages 3977
nr_mapped    6017
nr_file_pages 17511
nr_dirty     30
```

<!-- page: 1270 -->

<!-- src: P1270-01b -->
```text
nr_writeback 0
nr_writeback_temp 0
nr_shmem     80
...
nr_vmscan_write 0
nr_vmscan_immediate_reclaim 0
nr_dirtied   2947
nr_written   2917
nr_throttled_written 0
nr_kernel_misc_reclaimable 0
nr_foll_pin_acquired 0
nr_foll_pin_released 0
nr_kernel_stack 1376
nr_page_table_pages 196
nr_swapcached 0
```

<!-- src: P1270-02 -->
清单 14-23：`/proc/zoneinfo` 输出示例——每节点统计信息

<!-- src: P1270-03 -->
每个节点的第一个内存区还包含每节点统计信息。这些值反映了 `/proc/vmstat` 中的计数器状态，但此处仅针对所述节点。

<!-- src: P1270-04 -->
随后是每内存区统计信息。以下以 `Normal` 内存区的输出为例（只关注核心统计）：

<!-- src: P1270-05a -->
```text
Node 0, zone   Normal
pages free     1236891
boost    0
min      10576
low      13220
high     15864
spanned  1310720
present  1310720
managed  1274457
...
protection: (0, 0, 0, 0)
nr_free_pages 1236891
nr_zone_inactive_anon 4014
nr_zone_active_anon 43
nr_zone_inactive_file 7977
nr_zone_active_file 9454
nr_zone_unevictable 0
nr_zone_write_pending 30
nr_mlock     0
...
pagesets
cpu: 0
count: 1913
high:  3305
batch: 63
```

<!-- page: 1271 -->

<!-- src: P1271-01b -->
```text
vm stats threshold: 42
cpu: 1
count: 1561
high:  3305
batch: 63
vm stats threshold: 42
cpu: 2
count: 815
high:  3305
batch: 63
vm stats threshold: 42
cpu: 3
count: 1920
high:  3305
batch: 63
vm stats threshold: 42
node_unreclaimable:  0
start_pfn:           1048576
```

<!-- src: P1271-02 -->
清单 14-24：`/proc/zoneinfo` 输出示例——`Normal` 内存区统计信息

<!-- src: P1271-03 -->
所有数值均以基本页为单位。计数器大体容易理解，因此这里只关注内存区专用字段：

<!-- src: P1271-04 -->
- `free`——内存区中的空闲页数。

<!-- src: P1271-05 -->
- `boost`——如果页块发生碎片化，就会对各水位线额外施加“提升”，以降低继续发生碎片化的可能性。若存在这种提升，会在此处显示（详见第 2.4 节）。

<!-- src: P1271-06 -->
- `min`——最低水位线。空闲页数跌破此值时，分配会触发直接回收（见第 11.3 节），并阻塞直到回收成功；若无法成功，就触发内存不足（OOM）杀手。

<!-- src: P1271-07 -->
- `low`——低水位线。空闲页数跌破此值时，会在该分配允许的节点列表中的所有节点上启动间接回收（通常意味着所有节点）。

<!-- src: P1271-08 -->
- `high`——高水位线。如果某个节点的间接回收正在运行，而所有内存区都达到或超过各自的高水位线，间接回收便会休眠。

<!-- src: P1271-09 -->
- `spanned`——该节点中这个内存区所跨越的物理页总数。

<!-- src: P1271-10 -->
- `present`——在 `spanned` 页中，不属于内存空洞（看似有内存地址、实则没有对应内存的区域），也未因其他原因预留给硬件的页总数。

<!-- src: P1271-11 -->
- `managed`——伙伴分配器可用的页数。它不同于 `present`，因为 `free_area_init_core()` 会因多种用途预留内存，其中最主要的通常是 `memmap` 预留，即用于描述每个物理页的 `struct page` 对象数组（内存模型整体介绍见第 2.3 节）。

<!-- page: 1272 -->

<!-- src: P1272-01 -->
- `protection`——表示该内存区相对于同一节点中其上方各内存区的低内存储备值（详见第 2.4.1 节）。

<!-- src: P1272-02 -->
内存区详见第 2.4 节。其下方列出每个 CPU 的页集合（pageset），即每 CPU 页（PCP）数据：这是位于节点空闲链表与物理分配之间的一层缓存。逐项来看：

<!-- src: P1272-03 -->
- `count`——当前位于该 CPU 的每 CPU 页缓存中的基本页数（高阶页按其跨越的基本页数计入）。

<!-- src: P1272-04 -->
- `high`——该 CPU 的缓存开始向空闲链表冲刷之前，最多可容纳的页数。

<!-- src: P1272-05 -->
- `batch`——从空闲链表填充缓存时放入的页数，或缓存超过 `high` 时释放回空闲链表的页数。

<!-- src: P1272-06 -->
- `vm stats threshold`——PCP 统计累计的页数增量须达到这一阈值，统计值才会真正更新。

<!-- src: P1272-07 -->
每种迁移类型以及不超过 `PAGE_ALLOC_COSTLY_ORDER`（硬编码为 3）的各阶，都有独立的页集合。这些统计值汇总了全部阶数和迁移类型。页集合详见第 2.7.3 节。

<!-- src: P1272-08 -->
如果要检查伙伴分配器的当前状态，`/proc/buddyinfo` 是一个很好的起点：

<!-- src: P1272-09 -->
```text
Node 0, zone      DMA      0      0      0      0      0      0      0      0      1      1
3
Node 0, zone    DMA32      3      1      2      2      1      1      3      3      3      3
737
Node 0, zone   Normal      2      1      1      0      3      2      1      1      1      1
1206
```

<!-- src: P1272-10 -->
清单 14-25：`/proc/buddyinfo` 输出示例

<!-- src: P1272-11 -->
它直接列出各节点、各内存区、各阶在空闲链表上可用的空闲页数（因此不包括每 CPU 页）。从左到右依次是 0 阶至 10 阶的数量。于是，示例数据可整理为：

<!-- src: P1272-12 -->
表 14-4：OOM 空闲伙伴页示例

| 内存区 | 0 阶 | 1 阶 | 2 阶 | 3 阶 | 4 阶 | 5 阶 | 6 阶 | 7 阶 | 8 阶 | 9 阶 | 10 阶 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DMA | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 3 |
| DMA32 | 3 | 1 | 2 | 2 | 1 | 1 | 3 | 3 | 3 | 3 | 737 |
| Normal | 2 | 1 | 1 | 0 | 3 | 2 | 1 | 1 | 1 | 1 | 1206 |

<!-- src: P1272-13 -->
伙伴分配器详见第 2.7 节。如果权限足够，还可以在 `/proc/pagetypeinfo` 中看到更详细的分解数据（为便于阅读，略微调整了空格）：

<!-- page: 1273 -->

<!-- src: P1273-01 -->

```text
Page block order: 9
Pages per block:  512
Free pages count per migrate type at order     0    1    2    3    4    5    6    7    8    9
10
Node    0, zone      DMA, type    Unmovable    0    0    0    0    0    0    0    0    1    0
0
Node    0, zone      DMA, type      Movable    0    0    0    0    0    0    0    0    0    1
3
Node    0, zone      DMA, type  Reclaimable    0    0    0    0    0    0    0    0    0    0
0
Node    0, zone      DMA, type   HighAtomic    0    0    0    0    0    0    0    0    0    0
0
Node    0, zone    DMA32, type    Unmovable    1    0    0    0    0    0    1    1    1    1
0
Node    0, zone    DMA32, type      Movable    2    1    2    2    1    1    2    2    2    2
737
Node    0, zone    DMA32, type  Reclaimable    0    0    0    0    0    0    0    0    0    0
0
Node    0, zone    DMA32, type   HighAtomic    0    0    0    0    0    0    0    0    0    0
0
Node    0, zone   Normal, type    Unmovable    1    0    0    0    1    0    1    0    0    1
0
Node    0, zone   Normal, type      Movable    0    1    1    0    1    1    0    1    0    0
1206
Node    0, zone   Normal, type  Reclaimable    1    0    0    0    1    1    0    0    1    0
0
Node    0, zone   Normal, type   HighAtomic    0    0    0    0    0    0    0    0    0    0
0
Number of blocks type     Unmovable      Movable  Reclaimable   HighAtomic
Node 0, zone      DMA            1            7            0            0
Node 0, zone    DMA32            2         1526            0            0
Node 0, zone   Normal           22         2530            8            0
```

<!-- src: P1273-02 -->
清单 14-26：`/proc/pagetypeinfo` 输出示例

<!-- src: P1273-03 -->
这里先按迁移类型分解每一组空闲页，再列出涵盖已释放和已分配内存的页块迁移类型指定情况。回想一下，页块通常是 9 阶、即 2 MiB 的连续物理内存块；划分迁移类型的目的是减少碎片化（详见第 2.5 节）。

<!-- src: P1273-04 -->
空闲页输出由 `pagetypeinfo_showfree_print()` 确定，页块的类型指定则由 `pagetypeinfo_showblockcount_print()` 确定。

<!-- page: 1274 -->

<!-- src: P1274-01 -->
### 14.5.2 速览：虚拟内存

<!-- src: P1274-02 -->
用户态虚拟内存本质上与进程绑定，因为每个地址空间都与其他地址空间完全不同。因此，检查虚拟内存范围最有用的方法，是逐进程查看。

<!-- src: P1274-03 -->
除第 14.2 节讨论过的 `/proc/$pid/status` 及 `stat`／`statm` 变体提供的数据之外，最值得检查的逐进程接口是 `/proc/$pid/maps`、`/proc/$pid/smaps` 和 `/proc/$pid/smaps_rollup`。

<!-- src: P1274-04 -->
用一个示例程序来考察这些接口（省略不太有用的字段，并调整空白）：

<!-- src: P1274-05 -->
```text
Name:   mupdf
...
VmPeak:    59488 kB
VmSize:    59488 kB
VmLck:         0 kB
VmPin:         0 kB
VmHWM:     19456 kB
VmRSS:     19412 kB
RssAnon:   10664 kB
RssFile:    7980 kB
RssShmem:    768 kB
```

<!-- src: P1274-06 -->
清单 14-27：`/proc/$pid/status` 输出示例

<!-- src: P1274-07 -->
它表示当前已映射的虚拟地址空间跨越 59,488 KiB（`VmSize`），峰值也达到 59,488 KiB（`VmPeak`）。当前映射了 19,412 KiB（`VmRSS`）常驻内存，迄今峰值为 19,456 KiB（`VmHWM`）。已映射内存中，10,664 KiB（`RssAnon`）是匿名内存，7,980 KiB（`RssFile`）是文件后备内存（不含 `shmem`），768 KiB（`RssShmem`）是 `shmem` 内存（即 RAM 后备文件）。

<!-- src: P1274-08 -->
再看这个进程的 `/proc/$pid/maps`（为节省篇幅，略去若干共享库映射）：

<!-- src: P1274-09a -->
```text
556cf266e000-556cf26b1000 r--p 00000000 103:05 4805731                   /usr/bin/mupdf
556cf26b1000-556cf288f000 r-xp 00043000 103:05 4805731                   /usr/bin/mupdf
556cf288f000-556cf2a0d000 r--p 00221000 103:05 4805731                   /usr/bin/mupdf
556cf2a0d000-556cf2a1e000 r--p 0039e000 103:05 4805731                   /usr/bin/mupdf
556cf2a1e000-556cf49c1000 rw-p 003af000 103:05 4805731                   /usr/bin/mupdf
556cf49c1000-556cf49de000 rw-p 00000000 00:00 0
556cf6163000-556cf6b3e000 rw-p 00000000 00:00 0                          [heap]
7f3591c3d000-7f3591c3f000 r--p 00000000 103:05 4771151                   /usr/lib/libXrender.so
.1.3.0
...
7f3591dcc000-7f3591dcf000 r--p 00000000 103:05 4733534                   /usr/lib/libpcre2-8.so
.0.11.2
...
7f3592000000-7f3592026000 r--p 00000000 103:05 4721961                   /usr/lib/libc.so.6
...
7f3592240000-7f359224d000 rw-p 00000000 00:00 0
```

<!-- page: 1275 -->

<!-- src: P1275-01b -->
```text
...
7f359224e000-7f3592250000 r--p 00000000 103:05 4766188                   /usr/lib/libXdmcp.so
.6.0.0
...
7f35928e9000-7f35928ea000 r--p 00000000 103:05 4721936                   /usr/lib/ld-linux-x86
-64.so.2
...
7ffe32c2e000-7ffe32c4f000 rw-p 00000000 00:00 0                          [stack]
7ffe32de8000-7ffe32dec000 r--p 00000000 00:00 0                          [vvar]
7ffe32dec000-7ffe32dee000 r-xp 00000000 00:00 0                          [vdso]
ffffffffff600000-ffffffffff601000 --xp 00000000 00:00 0                  [vsyscall]
```

<!-- src: P1275-02 -->
清单 14-28：`/proc/$pid/maps` 输出示例

<!-- src: P1275-03 -->
这里列出了已映射内存的虚拟地址范围，既有匿名映射，也有文件后备映射；每个范围都描述一个 `struct vm_area_struct`。

<!-- src: P1275-04 -->
地址范围后面显示保护标志：`r` 表示可读，`w` 表示可写，`x` 表示可执行；`p` 或 `s` 分别表示私有映射或共享映射。

<!-- src: P1275-05 -->
如果是文件后备映射，接下来的几列显示文件内偏移量、挂载该文件的设备主／次设备号，以及文件的 inode 编号。

<!-- src: P1275-06 -->
如果是文件后备映射，最后一列显示文件路径。如果是匿名映射，但有名称（即 `struct vm_area_struct->anon_name` 非 `NULL`），名称会显示在方括号中。

<!-- src: P1275-07 -->
此外，某些匿名映射会根据特定条件获得名称：**vDSO**——如果 VMA 的 `struct vm_area_struct->mm` 字段没有引用关联的 `struct mm_struct` 对象，说明这是一个内核映射，而唯一可能的情况就是 vDSO 映射，即虚拟动态共享对象（virtual Dynamic Shared Object）；这是用户态与内核之间共享的内存，可提高某些系统调用的性能。

<!-- src: P1275-08 -->
**堆（Heap）**——如果映射范围起点不高于 `struct mm_struct->brk`，终点不低于 `struct mm_struct->start_brk`，则指定为堆。

<!-- src: P1275-09 -->
**栈（Stack）**——如果映射范围起点不高于 `struct mm_struct->start_stack`，终点不低于这个值，就指定为进程栈（由 `is_stack()` 判定）。它不同于通过 `MAP_GROWSDOWN` 等方式指定为用户定义栈的映射；它意在标识进程的总体栈。

<!-- src: P1275-10 -->
每个 VMA 的输出由 `show_map_vma()` 实现，`/proc/$pid/smaps` 也使用这个函数。

<!-- src: P1275-11 -->
上述接口提供映射的基本信息，而 `/proc/$pid/smaps` 还提供每个 VMA 的统计信息（这里省略不在本书范围内的大页和页大小字段）：

<!-- page: 1276 -->

<!-- src: P1276-01 -->
```text
556cf266e000-556cf26b1000 r--p 00000000 103:05 4805731                   /usr/
bin/mupdf
Size:                268 kB
...
Rss:                 268 kB
Pss:                 268 kB
Pss_Dirty:             0 kB
Shared_Clean:          0 kB
Shared_Dirty:          0 kB
Private_Clean:       268 kB
Private_Dirty:         0 kB
Referenced:          268 kB
Anonymous:             0 kB
LazyFree:              0 kB
...
Swap:                  0 kB
SwapPss:               0 kB
Locked:                0 kB
...
VmFlags: rd mr mw me sd
```

<!-- src: P1276-02 -->
清单 14-29：`/proc/$pid/smaps` 输出示例

<!-- src: P1276-03 -->
先显示一行与 `/proc/$pid/maps` 中这个 VMA 相同的数据，然后是描述该范围的若干统计信息（每项均以千字节表示）：

<!-- src: P1276-04 -->
- `Size`——虚拟映射的大小，等于 `struct vm_area_struct->vm_end - struct vm_area_struct->vm_start`。

<!-- src: P1276-05 -->
- `Rss`（常驻集大小）——常驻内存量，即当前存在于内存中的内存，不论由文件还是匿名内存后备。它包含范围中所有解析到物理内存页的内存。

<!-- src: P1276-06a -->
- `Pss`（比例集大小）——所有常驻内存页占用量之和，其中每个页的大小都除以它映射到进程中的次数。因此，未共享的内存与 `Rss` 的计数相同；共享内存的每个页则按映射计数分摊。如果文件以 `MAP_PRIVATE` 映射，映射中已复制到匿名内存的部分按匿名内存计入，即不除以映射计数；仍映射到页缓存的部分则按各页各自的映射计数缩放。情况可能很复杂，因为文件可以从不同偏移量映射，各页的映射计数可能不同，此外还存在 `MAP_PRIVATE` 的情况。假设一个 `MAP_PRIVATE` 映射跨越 10 个页，每页 4 KiB；其中一半已复制到私有匿名内存，另一半仍

<!-- page: 1277 -->

<!-- src: P1277-01b -->
映射底层文件的共享页缓存页，而该文件被映射了两次。`Rss` 为 40 KiB；`Pss` 则由 5 个各 4 KiB 的匿名页（共 20 KiB）和另外 20 KiB 在两个映射之间共享的内存（计入 10 KiB）组成，总计 30 KiB。考虑多个映射时，这个值最有用：对各进程的 PSS 求和，结果将等于系统中全部已映射内存。因此，可以把 PSS 看作一个 VMA 使用的常驻内存量，前提是共享内存在其所有映射之间平均分配。注意，待迁移、因而已分配迁移条目的内存，其映射计数视为 1。PSS 值由 `smaps_account()` 调用的 `smaps_page_accumulate()` 更新。

<!-- src: P1277-02 -->
- `Pss_Dirty`——所有脏页的比例集大小（即已修改、但若由文件后备则尚未回写到磁盘的内存）。

<!-- src: P1277-03 -->
- `Shared_Clean`——共享且非脏的常驻内存量。由 `smaps_page_accumulate()` 确定。

<!-- src: P1277-04 -->
- `Shared_Dirty`——共享且为脏的常驻内存量。由 `smaps_page_accumulate()` 确定。

<!-- src: P1277-05 -->
- `Private_Clean`——私有（即映射计数为 1）且非脏的常驻内存量。由 `smaps_page_accumulate()` 确定。这个值只对文件的 `MAP_PRIVATE` 映射有意义。对于匿名内存，仅读取新映射的内存会得到指向零页的映射，因而不会增加常驻内存使用量。可是读取文件的 `MAP_PRIVATE` 映射，会导致未修改、但确实占用常驻内存的内存以写时复制方式映射。一旦写入，就会计入 `Private_Dirty`。

<!-- src: P1277-06 -->
- `Private_Dirty`——私有（即映射计数为 1）且为脏的常驻内存量。由 `smaps_page_accumulate()` 确定。私有内存无法被清理，因为这种内存没有回写。

<!-- src: P1277-07a -->
- `Referenced`——满足以下任一条件的常驻内存量：空闲页跟踪框架（不在本书范围内）认定页已被访问；硬件设置的 `_PAGE_ACCESSED` PTE 标志经 `pte_young()` 检查表明近期被访问；或者页被标记为已引用（其 `struct page` 的 `PG_referenced` 标志已设置，表示回收机制认定页近期被访问，从而降低被回收的概率）。

<!-- page: 1278 -->

<!-- src: P1278-01b -->
如果考虑回收这部分内存，具有粘性的 PTE 位将保证其被标记为已引用（回收算法详见回收一章，特别是第 11.2 节）。因此，这个值可视为近期访问过的全部内存量之和，有助于了解该范围被回收的可能性及其最近使用时间。这个值在 `smaps_account()` 中计算。

<!-- src: P1278-02 -->
- `Anonymous`——常驻匿名内存量，最终由 `folio_test_anon()` 判定；它检查 `struct page->mapping` 是否设置了 `PAGE_MAPPING_ANON` 标志。这个值在 `smaps_account()` 中计算。

<!-- src: P1278-03 -->
- `LazyFree`——“惰性”释放的内存总量，判定条件是页为匿名页、但既无交换后备，也不为脏。这类内存已通过指定 `MADV_FREE` 标志的 `madvise()` 系统调用标记为应释放，因此回收会优先考虑它；但若在回收发生之前再次写入，就不会再被释放。这个值在 `smaps_account()` 中计算。

<!-- src: P1278-04 -->
- `Swap`——该范围内未常驻、而是已换出的内存量。除 `shmem` 映射（例如 `tmpfs`）外，由 `smaps_pte_entry()` 确定；`shmem` 需要更复杂的计算，由 `shmem_swap_usage()` 最终调用 `shmem_partial_swap_usage()` 完成。

<!-- src: P1278-05 -->
- `SwapPss`——该范围内已换出内存的比例值，采用前述 `Pss` 的相同算法。由 `smaps_pte_entry()` 确定。

<!-- src: P1278-06 -->
- `Locked`——所有被 `mlock()` 锁定的内存的比例集大小（该功能的使用详见第 8.2.1 节）。由 `smaps_page_accumulate()` 确定。

<!-- src: P1278-07 -->
- `VmFlags`——一组助记符，表示设置了哪些 `struct vm_area_struct`（VMA）标志，详见下文。由 `show_smap_vma_flags()` 确定。

<!-- src: P1278-08 -->
下面考察 `VmFlags` 字段中 VMA 标志与助记符的对应关系（省略 arm64 专有标志）：

<!-- page: 1279 -->

<!-- src: P1279-01 -->
表 14-5：`VmFlags` 对应关系

<!-- src: P1279-02 -->
| 助记符 | VMA 标志 |
|---|---|
| `rd` | `VM_READ` |
| `wr` | `VM_WRITE` |
| `ex` | `VM_EXEC` |
| `sh` | `VM_SHARED` |
| `mr` | `VM_MAYREAD` |
| `mw` | `VM_MAYWRITE` |
| `me` | `VM_MAYEXEC` |
| `ms` | `VM_MAYSHARE` |
| `gd` | `VM_GROWSDOWN` |
| `pf` | `VM_PFNMAP` |
| `lo` | `VM_LOCKED` |
| `io` | `VM_IO` |
| `sr` | `VM_SEQ_READ` |
| `rr` | `VM_RAND_READ` |
| `dc` | `VM_DONTCOPY` |
| `de` | `VM_DONTEXPAND` |
| `ac` | `VM_ACCOUNT` |
| `nr` | `VM_NORESERVE` |
| `ht` | `VM_HUGETLB` |
| `sf` | `VM_SYNC` |
| `ar` | `VM_ARCH_1` |
| `wf` | `VM_WIPEONFORK` |
| `dd` | `VM_DONTDUMP` |
| `sd` | `VM_SOFTDIRTY` |
| `mm` | `VM_MIXEDMAP` |
| `hg` | `VM_HUGEPAGE` |
| `nh` | `VM_NOHUGEPAGE` |
| `mg` | `VM_MERGEABLE` |
| `um` | `VM_UFFD_MISSING` |
| `uw` | `VM_UFFD_WP` |
| `ui` | `VM_UFFD_MINOR` |

<!-- src: P1279-03 -->
这些标志各自的详细说明见第 4.4.1 节。它们在 `show_smap()` 中判定并输出；大量字段则由 `smap_gather_stats()` 计算。该函数对非大页映射使用 `smaps_pte_range()` 遍历范围内的页表，后者调用 `smaps_pte_entry()`，最终调用 `smaps_account()`。

<!-- src: P1279-04 -->
这些数值是在持有进程地址空间锁时通过遍历页表取得的，因此不会遭受其他内存计数器那样的可扩展性误差。

<!-- src: P1279-05 -->
我们往往不在乎各个 VMA 的统计值之间有什么区别，只想知道整个进程的统计值。因此，为了方便，Linux 提供了 `/proc/$pid/smaps_rollup` 接口（前文第 14.2 节已提及）：

<!-- src: P1279-06a -->
```text
556cf266e000-7ffe32dee000 ---p 00000000 00:00 0                          [
rollup]
Rss:               19916 kB
```

<!-- page: 1280 -->

<!-- src: P1280-01b -->
```text
Pss:               14553 kB
Pss_Dirty:         11360 kB
Pss_Anon:          10976 kB
Pss_File:           3193 kB
Pss_Shmem:           384 kB
Shared_Clean:       5204 kB
Shared_Dirty:        768 kB
Private_Clean:      2968 kB
Private_Dirty:     10976 kB
Referenced:        19916 kB
Anonymous:         10976 kB
LazyFree:              0 kB
AnonHugePages:      8192 kB
ShmemPmdMapped:        0 kB
FilePmdMapped:         0 kB
Shared_Hugetlb:        0 kB
Private_Hugetlb:       0 kB
Swap:                  0 kB
SwapPss:               0 kB
Locked:                0 kB
```

<!-- src: P1280-02 -->
清单 14-30：`/proc/$pid/smaps_rollup` 输出示例

<!-- src: P1280-03 -->
它汇总了整个进程的 `/proc/$pid/smaps` 数值，但不包括在 `show_smap()` 中确定的字段（即 `KernelPageSize`、`MMUPageSize`、`THPeligible` 和 `ProtectionKey`）。此外还增加了 `Pss_Anon`、`Pss_File` 和 `Pss_Shmem` 三项数值。输出由 `show_smaps_rollup()` 生成。

<!-- src: P1280-04 -->
`Pss_Anon` 表示匿名内存的比例集大小（PSS）。它包含普通匿名内存，其数值与 RSS 相同；也包含通过 `MAP_PRIVATE` 映射、但尚未写入的文件后备内存。这部分内存因此是匿名的，却映射共享的页缓存数据，须按映射次数缩放。

<!-- src: P1280-05 -->
`Pss_File` 表示以 `MAP_SHARED` 映射的非 `shmem` 文件后备内存（即不属于 `tmpfs` 等由 RAM 后备的内存）的 PSS 总量。

<!-- src: P1280-06 -->
最后，`Pss_Shmem` 表示以 `MAP_SHARED` 映射的 `shmem` 文件后备内存的 PSS 总量。`Pss_Anon`、`Pss_File` 和 `Pss_Shmem` 之和等于 `Pss`。

<!-- src: P1280-07 -->
### 14.5.3 速览：页表探查

<!-- src: P1280-08 -->
通过 `/proc/$pid/pagemap`、`/proc/kpageflags` 和 `/proc/kpagecount` 接口，可以确定虚拟内存映射的页表项的大量数据。`pagemap` 文档对此有说明。

<!-- src: P1280-09 -->
先用虚拟页偏移量定位 `pagemap`，再利用取得的条目内容（若页存在，其中会包含 PFN），就能从 `kpagecount` 和 `kpageflags` 取得数据。

<!-- src: P1280-10 -->
来看一段与这些接口交互的程序：

<!-- page: 1281 -->

<!-- src: P1281-01 -->
```c
1  #include <fcntl.h>
2  #include <stdint.h>
3  #include <stdio.h>
4  #include <stdlib.h>
5  #include <sys/mman.h>
6  #include <unistd.h>
7  #include <linux/kernel-page-flags.h>
8
9  #define PAGEMAP_SOFTDIRTY (1UL << 55)
10  #define PAGEMAP_EXCLUSIVE (1UL << 56)
11  #define PAGEMAP_FILE      (1UL << 61)
12  #define PAGEMAP_SWAPPED   (1UL << 62)
13  #define PAGEMAP_PRESENT   (1UL << 63)
14
15  #define PAGEMAP_SWAP_OFFSET_SHIFT (5)
16  #define PAGEMAP_SWAP_TYPE_MASK ((1UL << 5) - 1)
17  /* 'Bits 0-54  page frame number (PFN) if present */
18  #define PAGEMAP_PFN_MASK ((1UL << 55) - 1)
19
20  static uint64_t read_u64(const char *path, uint64_t offset)
21  {
22          uint64_t ret;
23          int fd = open(path, O_RDWR);
24
25          if (fd < 0) {
26                  perror("open");
27                  exit(1);
28           }
29
30          if (lseek(fd, offset, SEEK_SET) != offset) {
31                  perror("lseek");
32                  exit(1);
33           }
34
35          if (read(fd, &ret, sizeof(ret)) != sizeof(ret)) {
36                  perror("read");
37                  exit(1);
38           }
39
40          return ret;
41  }
```

<!-- src: P1281-02 -->
清单 14-31：页表探查示例（头部）

<!-- src: P1281-03a -->
首先，我们依据文档中 `/proc/$pid/pagemap` 字段的取值定义若干常量，再实现一个简单函数，用于从文件的指定偏移量读取

<!-- page: 1282 -->

<!-- src: P1282-01b -->
一个 64 位值；读取各接口时都会复用它。

<!-- src: P1282-02 -->
```c
43  static uint64_t read_pagemap(const void *ptr)
44  {
45          const uint64_t virt_page_num = (uint64_t)ptr / getpagesize();
46          /* There is 'one 64-bit value for each virtual page'. */
47          const uint64_t offset = virt_page_num * sizeof(uint64_t);
48
49          return read_u64("/proc/self/pagemap", offset);
50  }
51
52  static uint64_t read_kpageflags(uint64_t pfn)
53  {
54          return read_u64("/proc/kpageflags", pfn * sizeof(uint64_t));
55  }
56
57  uint64_t read_mapcount(uint64_t pfn)
58  {
59          return read_u64("/proc/kpagecount", pfn * sizeof(uint64_t));
60  }
```

<!-- src: P1282-03 -->
清单 14-32：页表探查示例（接口读取函数）

<!-- src: P1282-04 -->
这里使用辅助函数 `read_u64()`，在指定位置读取各接口的数据。

<!-- src: P1282-05 -->
接着实现函数，读取这些数值并说明取得的数据：

<!-- src: P1282-06a -->
```c
62  static void describe_swapped(uint64_t pagemap)
63  {
64          /* Swap type and offset encoded in same location as PFN would be. */
65          const uint64_t type = pagemap & PAGEMAP_SWAP_TYPE_MASK;
66          const uint64_t offset =
67                  (pagemap & PAGEMAP_PFN_MASK) >> PAGEMAP_SWAP_OFFSET_SHIFT;
68
69          printf("swapped: type=%lu, offset=%lu\n", type, offset);
70  }
71
72  static void describe_kpageflags(uint64_t pfn)
73  {
74          uint64_t kpageflags = read_kpageflags(pfn);
75
76           /*
77           * There are a huge number of flags declared in
78           * uapi/include/linux/kernel-page-flags.h, we examine a subset.
79            */
80
81  #define PRINT_FLAGS(flag) \
```

<!-- page: 1283 -->

<!-- src: P1283-01b -->
```c
82          if (kpageflags & (1UL << KPF_##flag))   \
83                  printf(" [" #flag "]");
84
85          PRINT_FLAGS(ACTIVE);
86          PRINT_FLAGS(DIRTY);
87          PRINT_FLAGS(LOCKED);
88          PRINT_FLAGS(LRU);
89          PRINT_FLAGS(MMAP);
90          PRINT_FLAGS(NOPAGE);
91          PRINT_FLAGS(REFERENCED);
92          PRINT_FLAGS(SWAPBACKED);
93          PRINT_FLAGS(UPTODATE);
94          PRINT_FLAGS(WRITEBACK);
95
96  #undef PRINT_FLAGS
97  }
98
99  static void describe_addr(const void *ptr)
100  {
101          uint64_t pfn, mapcount;
102          const uint64_t pagemap = read_pagemap(ptr);
103
104          printf("%p: ", ptr);
105
106          if (!(pagemap & PAGEMAP_PRESENT)) {
107                  if (pagemap & PAGEMAP_SWAPPED) {
108                          describe_swapped(pagemap);
109                          return;
110                    }
111
112                  printf("<not present>\n");
113                  return;
114           }
115
116          printf("%s: ", (pagemap & PAGEMAP_FILE) ? "file" : "anon");
117
118          pfn = pagemap & PAGEMAP_PFN_MASK;
119          printf("pfn=%lu", pfn);
120
121          if (pagemap & PAGEMAP_SOFTDIRTY)
122                  printf(" [SD]");
123
124          if (pagemap & PAGEMAP_EXCLUSIVE)
125                  printf(" [EX]");
126
127          mapcount = read_mapcount(pfn);
128          printf(" mapped=%lu", mapcount);
```

<!-- page: 1284 -->

<!-- src: P1284-01b -->
```c
129
130          describe_kpageflags(pfn);
131
132          printf("\n");
133  }
```

<!-- src: P1284-02 -->
清单 14-33：页表探查示例（描述函数）

<!-- src: P1284-03 -->
可以看到，如果页不存在，它可能已换出；若未换出，就完全不存在。随后代码提取各种标志，并利用 `include/uapi/linux/kernel-page-flags.h` 中声明的标志（注意 `include/linux/kernel-page-flags.h` 还提供了稳定性较低的其他标志），取得 `struct page` 专用标志。

<!-- src: P1284-04 -->
这些标志有时是直接的页标志，有时是根据与该页相关的数据判定的伪标志。标志值带有 `KPF_` 前缀，在 `fs/proc/page.c` 中指定。

<!-- src: P1284-05 -->
最后来看一段示例程序：它先映射匿名内存，再映射文件，然后写入文件，并在每一步观察输出：

<!-- src: P1284-06a -->
```c
135  int main(void)
136  {
137          int fd;
138          char *ptr;
139          const long page_size = sysconf(_SC_PAGESIZE);
140
141          ptr = mmap(NULL, page_size, PROT_READ | PROT_WRITE,
142                     MAP_ANON | MAP_PRIVATE, -1, 0);
143          if (ptr == MAP_FAILED) {
144                  perror("mmap");
145                  return EXIT_FAILURE;
146           }
147
148          /* Won't be present yet. */
149          describe_addr(ptr);
150          ptr[0] = 'x';
151          /* Anonymous page description. */
152          describe_addr(ptr);
153
154          fd = open("test.txt", O_RDWR);
155          if (fd < 0) {
156                  perror("open");
157                  return EXIT_FAILURE;
158           }
159
160          ptr = mmap(NULL, page_size, PROT_READ | PROT_WRITE,
161                     MAP_SHARED, fd, 0);
162          if (ptr == MAP_FAILED) {
163                  perror("mmap");
```

<!-- page: 1285 -->

<!-- src: P1285-01b -->
```c
164                  return EXIT_FAILURE;
165           }
166
167          close(fd);
168
169          /* Won't be present yet. */
170          describe_addr(ptr);
171          printf("test contents: %s", ptr);
172          /* Now we have read from it, will be present. */
173          describe_addr(ptr);
174          ptr[0] = 'x';
175          /* Now we have updated, should see as dirty. */
176          describe_addr(ptr);
177
178          return EXIT_SUCCESS;
179  }
```

<!-- src: P1285-02 -->
清单 14-34：页表探查示例（`main` 函数）

<!-- src: P1285-03 -->
## 14.6 内存可调参数

<!-- src: P1285-04 -->
VM 有许多可调参数，位于 `/proc/sys/vm`，也可通过 `sysctl` 命令行工具以 `vm.<可调参数名>` 的形式访问。

<!-- src: P1285-05 -->
procfs 文档对它们已有详尽说明（另见内核的 `sysctl` 文档），所以我们只详细考察其中一部分核心参数：

<!-- src: P1285-06 -->
- `admin_reserve_kbytes`——`sysctl_admin_reserve_kbytes`：在 `OVERCOMMIT_NEVER` 模式下，为管理员（即具有 `CAP_SYS_ADMIN` 权限能力的用户）保留的内存量。默认值取 8 MiB 与初始空闲页数的 1/32 中较小者，且永不超过 8 MiB；由 `init_admin_reserve()` 确定。`__vm_enough_memory()` 会检查此值：如果用户没有系统管理权限能力，就从允许的分配大小中减去该值。在其他超量提交模式下，它不起作用。超量提交模式详见第 4.1 节。

<!-- src: P1285-07 -->
- `user_reserve_kbytes`——与 `sysctl_admin_reserve_kbytes` 类似，旨在定制系统处于 `OVERCOMMIT_NEVER` 超量提交模式时的行为（内核中的超量提交机制详见第 4.1 节）。它指定应保留多少内存，以防任一用户使系统陷入停滞。该值保存在全局变量 `sysctl_user_reserve_kbytes` 中，最初由 `init_user_reserve()` 设置为初始空闲页数的 1/32 与 128 MiB 中较小者。

<!-- src: P1285-08a -->
- `compact_memory`、`compact_unevictable_allowed`、`compaction_proactiveness`——写入第一个参数会触发 `sysctl_compaction_handler()`；后两个参数的状态分别保存在 `sysctl_compact_unevictable_allowed` 和 `sysctl_compaction_proactiveness` 中。

<!-- page: 1286 -->

<!-- src: P1286-01b -->
写入 `compact_memory` 会立即触发内存紧缩，调用 `compact_nodes()` 对系统中所有在线节点的内存进行紧缩。`compact_unevictable_allowed` 决定是否允许紧缩不可逐出的内存；在非实时内核上，默认允许。`compaction_proactiveness` 决定 `kcompactd` 内核线程运行时，内存紧缩采取多大程度的主动性。它以百分比表示，默认值为 20%。这个值通过 `should_proactive_compact_node()` 影响内存紧缩；如果设为 0%，就完全不进行内存紧缩。其影响的详细说明见第 ?? 节；概括地说，值越大，内核越主动地紧缩页。修改 `compaction_proactiveness` 时，会调用 `compaction_proactiveness_sysctl_handler()`，唤醒每个节点的 `kcompactd` 内核进程以应用变更。内存紧缩整体详见相应章节。

<!-- src: P1286-02a -->
- `dirty_background_bytes`／`dirty_background_ratio`、`dirty_bytes`／`dirty_ratio`——这些值规定回写如何运作（回写详见第 ?? 节），即修改过的数据何时写回磁盘。每组参数中的字节值和比例值互斥：设置其中一个时，另一个清零。默认字节值为零，使用比例值。后台版本决定每节点后台回写进程何时开始运行，将数据写回磁盘。如果指定字节值，它就是可写回磁盘的脏数据字节数。如果指定比例值，则表示脏内存占可标脏内存的百分比；可标脏内存是可能被标脏的内存，由已有文件页和空闲页组成，在 `global_dirtyable_memory()` 中计算。非后台版本决定何时使写入干净页的进程休眠，直到足够的回写完成。后台回写和使进程休眠的回写算法详见第 ?? 节。脏页数等于 `NR_FILE_DIRTY` 统计值（由 `global_node_page_state()` 使用），即 `/proc/zoneinfo` 中的 `nr_dirty`，或整个系统 `/proc/meminfo` 中的 `Dirty`。`dirty_background_bytes` 的状态保存在全局变量 `dirty_background_bytes`，`dirty_background_ratio` 的状态保存在 `dirty_background_ratio`，

<!-- page: 1287 -->

<!-- src: P1287-01b -->
`dirty_bytes` 保存在 `vm_dirty_bytes`，`dirty_ratio` 保存在 `vm_dirty_ratio`。分别修改这些值时，会依次由 `dirty_background_bytes_handler()`、`dirty_background_ratio_handler()`、`dirty_bytes_handler()` 和 `dirty_ratio_handler()` 处理。

<!-- src: P1287-02 -->
- `dirty_expire_centisecs`、`dirty_writeback_centisecs`——上述脏页可调参数决定在什么内存状态下开始回写，却没有决定何时开始。刚修改脏页就立即回写并不明智，因为用户完成操作前常会多次修改同一页。同样，若内核非要等到脏页多得必须回写、以免大量数据丢失时，才将数据写回磁盘，也荒谬。因此，我们在考虑对脏页进行周期性回写之前增加一段延迟（`dirty_expire_centisecs`），并隔一段时间唤醒回写内核线程，检查需要写回什么（`dirty_writeback_centisecs`）。注意，脏页数很高时，近期才标脏的内存仍可能被纳入回写。两个值都以厘秒表示，即百分之一秒；因此 100 厘秒等于 1 秒，1 厘秒等于 0.01 秒。`dirty_expire_centisecs` 默认值为 30,000（即 30 秒），`dirty_writeback_centisecs` 默认值为 5,000（即 5 秒）。前者保存在全局变量 `dirty_expire_interval`，后者保存在全局变量 `dirty_writeback_interval`；修改后者时会触发 `dirty_writeback_centisecs_handler()`。Linux 回写算法详见第 ?? 节。

<!-- src: P1287-03 -->
- `drop_caches`——这个接口让用户丢弃页缓存和 slab 页。正常运行时没有充分理由这样做，但测试文件存在或不存在内存缓存时的性能，可能会用到它。向接口写入 `1` 会丢弃页缓存的全部条目，写入 `2` 会丢弃可回收 slab 页，写入 `3` 则同时执行两项操作。在这些值上加 `4`（即设置第 2 位），会让操作只向内核日志输出一次。注意，任何阶段都不会因此丢弃脏数据缓存，所以不会造成数据丢失；但同样，如果用于性能测试，须确保脏页已回写到磁盘，否则它们仍会留在页缓存中。第 9.9.4 节详细考察了这个接口及其内核工作方式。执行该操作的主要函数是 `drop_caches_sysctl_handler()`。

<!-- page: 1288 -->

<!-- src: P1288-01 -->
- `lowmem_reserve_ratio`——决定分配回退到较低内存区时，每个内存区的低内存储备；该值表示为较高内存区中原本可以满足这次分配的内存所占的比例。这个主题较复杂；参数如何与机制相互作用，详见第 2.4.1 节。

<!-- src: P1288-02 -->
- `max_map_count`——决定一个进程在任何时刻最多可以映射多少个 VMA。该值保存在全局变量 `sysctl_max_map_count`，默认值为 `DEFAULT_MAX_MAP_COUNT`，等于 65,536 减去 `MAPCOUNT_ELF_CORE_MARGIN`。设置此限制是因为 ELF 文件格式会在核心转储中为每个 VMA 创建一个节，而节数存储为无符号短整数（即 16 位值）。另外还会增加若干信息节，因此要留出额外余量。内核将此值与 `struct mm_struct->map_count` 比较，后者跟踪进程地址空间中已映射的 VMA 数量。内核多处执行这一检查，最重要的是 `do_mmap()`。

<!-- src: P1288-03 -->
- `min_free_kbytes`——指定系统必须始终维持的最小空闲内存量，用于计算各内存区的最低水位线。这一点很重要：必须一直保有一些内存，否则内核或关键用户态进程可能无法正常工作，使系统挂起或变得不可用。默认值由 `calculate_min_free_kbytes()` 决定，该函数尝试根据系统可用内存设值，计算公式为 4√p；这里的 p 是各内存区超过高水位线的内存量，以千字节表示。在作者的机器上，计算结果为 67,584 KiB。各内存区的最低水位线由这一数值按该内存区管理的内存占总量的比例缩放而得。该值保存在全局变量 `min_free_kbytes`。修改参数时会触发 `min_free_kbytes_sysctl_handler()`，进而调用 `setup_per_zone_wmarks()` 更新水位线。

<!-- src: P1288-04a -->
- `mmap_min_addr`——指定进程中允许映射的最低地址。这很重要，例如若允许在虚拟地址零处分配，处理空指针就会有问题。该值保存在 `mmap_min_addr`，但输入时暂存于 `dac_mmap_min_addr`。如果设置了 `CONFIG_LSM_MMAP_MIN_ADDR`，它会为这里可指定的值设定硬性下限。更新操作由 `mmap_min_addr_handler()` 调用的 `update_mmap_min_addr()` 完成。在作者的 64 位 x86-64 系统上，默认值为 64 KiB。

<!-- page: 1289 -->

<!-- src: P1289-01b -->
只有具备 `CAP_SYS_RAWIO` 权限能力的用户才允许更新。

<!-- src: P1289-02 -->
- `oom_dump_tasks`、`oom_kill_allocating_task`——如果 `oom_dump_tasks` 非零，调用内存不足杀手时会转储所有任务；否则抑制这部分输出（对规模极大的系统可能有用）。默认值为 1。如果指定 `oom_kill_allocating_task`，杀手会杀死发起分配、从而触发 OOM 的任务，而非判定为消耗内存最多的任务。通常这并不是好主意，因为碰巧触发 OOM 的任务根本不一定是造成问题的任务，反而可能是无辜的旁观者。因此它默认设为 0。

<!-- src: P1289-03 -->
- `overcommit_memory`、`overcommit_kbytes`／`overcommit_ratio`——`overcommit_memory` 指定超量提交模式：`0` 为 `OVERCOMMIT_GUESS`，`1` 为 `OVERCOMMIT_ALWAYS`，`2` 为 `OVERCOMMIT_NEVER`。默认的 `OVERCOMMIT_GUESS` 模式只要分配量不超过已安装 RAM 与交换空间总量就允许分配（指定 `MAP_NORESERVE` 甚至可以绕过这一检查）。`OVERCOMMIT_ALWAYS` 模式不作任何检查，允许映射任何有效范围；`OVERCOMMIT_NEVER` 模式则跟踪应计入的已提交内存，并与上限比较。上限等于交换空间总量加上 `overcommit_bytes` 指定的内存量，或加上按全部已安装 RAM 的 `overcommit_ratio` 百分比计算的内存量（比例默认 50%）。`/proc/meminfo` 中的 `CommitLimit` 表示上限，`Committed_AS` 表示已提交总量。超量提交详见第 4.1 节。这些值分别保存在全局变量 `sysctl_overcommit_memory`、`sysctl_overcommit_kbytes` 和 `sysctl_overcommit_ratio`。

<!-- src: P1289-04 -->
- `page-cluster`——决定每次从交换空间取回多少个页，按交换空间内连续的页计算。参数实际指定页阶，即以 2 的幂表示的基本页数；除内存极小的机器外，默认值为 3。它保存在全局变量 `page_cluster`。

<!-- src: P1289-05 -->
- `panic_on_oom`——设为 `0` 时，OOM 杀手按常规方式杀死最严重的内存占用者（其判定方法见 OOM 杀手一章）。设为 `1` 时，如果系统内存耗尽就发生内核恐慌；若受内存策略或 cgroup 约束（两者均不在本书范围内），则照常处理。设为 `2` 时，Linux 在任何内存不足状况下都会发生内核恐慌。默认值当然是 `0`。该值保存在全局变量 `sysctl_panic_on_oom`。

<!-- src: P1289-06a -->
- `percpu_pagelist_high_fraction`——决定每个内存区有多少比例的页可以存放在每 CPU 页（PCP）中；PCP 是各 CPU 维护的缓存，以便分配和释放页时无需加锁（机制详见第 2.7.3 节）。

<!-- page: 1290 -->

<!-- src: P1290-01b -->
参数值本身指定这个比例的分母，用于决定每个 PCP 的 `high` 值，即其中最多可以驻留的页数。设为零（默认值）时，内核会根据内存区的低水位线和系统 CPU 数量，以启发式方法确定该值。否则，先用参数指定的分母去除内存区的受管理页数，再除以 CPU 数量。该值保存在全局变量 `percpu_pagelist_high_fraction`。PCP 的 `high` 数量由 `zone_highsize()` 计算。修改该值时会调用 `percpu_pagelist_high_fraction_sysctl_handler()`，执行合理性检查，并确保它不会造成不当的不平衡。

<!-- src: P1290-02 -->
- `stat_interval`／`stat_refresh`——VM 统计信息存储在每 CPU 缓存中，以免每次更新节点和内存区统计都要获取锁、从而影响性能。统计信息会定期冲刷回全局状态。`stat_interval` 指定这个时间间隔，以秒为单位。向 `stat_refresh` 写入内容可手动触发一次统计刷新。`stat_interval` 的值保存在全局变量 `sysctl_stat_interval` 中，并转换为内核 `jiffies`（内核内部的时间度量）。手动触发刷新会调用 `vmstat_refresh()`。

<!-- src: P1290-03 -->
- `swappiness`——以相当启发式的方式，表示回收时将内存换出与从页缓存丢弃页的相对代价。取值范围为 0 至 200；值越低，表示交换越昂贵；值越高，表示交换越便宜；100 表示两者的性能代价相同。它是真正意义上的可调参数，因为合适的值颇需通过经验确定。默认值为 60，合理地表明换出／换入比丢弃页缓存引用昂贵得多。该值保存在全局变量 `vm_swappiness`，回收过程中的 `get_scan_count()` 会利用它决定两者的取舍。该值如何影响算法，详见回收一章。

<!-- src: P1290-04a -->
- `watermark_boost_factor`、`watermark_scale_factor`——当不同迁移类型混入同一页块时，可能造成碎片化（迁移类型详见第 2.5 节）。为了抵消这种影响，出现此类混用时，可以对内存区的水位线施加提升系数。

<!-- page: 1291 -->

<!-- src: P1291-01b -->
提升系数按该内存区高水位线的倍数确定，以 10,000 为缩放因子；默认值为 15,000（即默认提升为该内存区高水位线的 1.5 倍）。`watermark_scale_factor` 决定各内存区水位线之间的距离，由 `__setup_per_zone_wmarks()` 计算，同样以 10,000 为缩放因子。默认值为 10，意味着最低、低和高水位线之间的距离为节点可用内存的 0.1%。允许的最大值为 3,000，即可用内存的 30%。`watermark_boost_factor` 的状态保存在同名全局变量中，`watermark_scale_factor` 也保存在同名全局变量中。提升由 `boost_watermark()` 施加。节点、内存区和水位线详见第 2.4 节。

<!-- src: P1291-02 -->
- `zone_reclaim_mode`——决定当内存区跌破本次分配所需水位线时，是否尝试回收，而非按默认方式直接尝试下一个可用内存区。它还决定在这种情况下如何回收。有趣的是，保存该值的全局变量名为 `node_reclaim_mode`。可以组合设置标志：`RECLAIM_ZONE`（1）表示内存区内存耗尽时尝试回收，`RECLAIM_WRITE`（2）表示回收时写出脏页，`RECLAIM_UNMAP`（4）表示回收时解除映射，即换出页。`get_page_from_freelist()` 会检查这个参数，由 `node_reclaim_enabled()` 判定是否启用。

<!-- src: P1291-03 -->
## 14.7 共享内存

<!-- src: P1291-04 -->
虚拟内存使 Linux 能够在多个进程中同时映射同一块物理内存。这可以用于显式地在进程间共享内存，常被用作高效的进程间通信（IPC）手段。

<!-- src: P1291-05 -->
内存可以通过多种不同方式共享，但根本原理都相同：建立文件后备映射（通常为 `shmem` 映射，即由 RAM 后备；更多细节见第 ?? 节），并让每个进程同时取得访问权限。

<!-- src: P1291-06 -->
共享内存可用于进程间通信（IPC）。不过，必须注意，仅仅在两个进程中映射同一块内存还不足以建立可用的 IPC；共享内存的进程之间仍须以某种方式同步。

<!-- src: P1291-07 -->
### 14.7.1 System V 共享内存

<!-- src: P1291-08 -->
System V 共享内存接口是 Linux 现有共享内存接口中最古老的一种，提供了大量围绕该机制的工具，以便构建健壮的 IPC。

<!-- page: 1292 -->

<!-- src: P1292-01 -->
下面看一个简单的服务器／客户端结构：它只建立一个共享内存映射，让两端都向其中写入：

<!-- src: P1292-02 -->
```c
1  #include <stdio.h>
2  #include <stdlib.h>
3  #include <string.h>
4  #include <sys/types.h>
5  #include <sys/ipc.h>
6  #include <sys/shm.h>
7  #include <unistd.h>
8
9  #define KEY (1234)
10  #define SIZE (4096)
11  #define NUM_LOOPS (10)
12
13  int main(void)
14  {
15          int i, shmid;
16          char *shm;
17
18          shmid = shmget(KEY, SIZE, IPC_CREAT | 0666);
19          if (shmid < 0) {
20                  perror("shmget");
21                  return EXIT_FAILURE;
22           }
23
24          shm = shmat(shmid, NULL, 0);
25          if (shm == (void *)-1) {
26                  perror("shmat");
27                  return EXIT_FAILURE;
28           }
29
30          memset(shm, 0, SIZE);
31
32          for (i = 0; i < NUM_LOOPS; i++) {
33                  shm[0] = 'a' + i;
34                  printf("server: %s\n", shm);
35                  sleep(1);
36           }
37
38          return EXIT_SUCCESS;
39  }
```

<!-- src: P1292-03 -->
清单 14-35：System V 共享内存服务器示例

<!-- src: P1292-04 -->
通过 `shmget()` 建立一个键，指定 `IPC_CREAT` 创建新的共享内存“段”。指定 `IPC_CREAT` 表示应创建该段，而非只访问它。此区域的权限设置方式与 `chmod()` 指定权限的方式相同。

<!-- page: 1293 -->

<!-- src: P1293-01 -->
然后通过 `shmat()` 附加该区域，取得指向它的指针，也就是将它映射进进程。第二个参数指定所需地址；如本例传入 `NULL`，表示不在乎映射到哪个地址。最后一个参数指定标志，本例不需要任何标志。

<!-- src: P1293-02 -->
至此，我们已创建共享内存映射，客户端只要指定同一个键就能访问：

<!-- src: P1293-03 -->
```c
1  #include <stdio.h>
2  #include <stdlib.h>
3  #include <sys/types.h>
4  #include <sys/ipc.h>
5  #include <sys/shm.h>
6  #include <unistd.h>
7
8  #define KEY (1234)
9  #define SIZE (4096)
10  #define NUM_LOOPS (10)
11
12  int main(void)
13  {
14          int i, shmid;
15          char *shm;
16
17          shmid = shmget(KEY, SIZE, 0666);
18          if (shmid < 0) {
19                  perror("shmget");
20                  return EXIT_FAILURE;
21           }
22
23          shm = shmat(shmid, NULL, 0);
24          if (shm == (void *)-1) {
25                  perror("shmat");
26                  return EXIT_FAILURE;
27           }
28
29          for (i = 0; i < NUM_LOOPS; i++) {
30                  shm[1] = 'a' + i;
31                  printf("client: %s\n", shm);
32                  sleep(1);
33           }
34
35          return EXIT_SUCCESS;
36  }
```

<!-- src: P1293-04 -->
清单 14-36：System V 共享内存客户端示例

<!-- src: P1293-05 -->
它与服务器的做法大体相同，只是不指定 `IPC_CREAT`，表示不创建共享内存段，只访问它。

<!-- page: 1294 -->

<!-- src: P1294-01 -->
注意，这里只是非常简略地介绍了机制的工作方式。在生产版本中，使用接口提供的信号量和其他设施来同步对共享数据的访问，会更为妥当。

<!-- src: P1294-02 -->
这种做法对底层机制进行了高度抽象，但总体方法与其他共享内存方式一样：建立一个共享文件，让多个进程映射它，从而访问共享内存。

<!-- src: P1294-03 -->
在内核中，具体实现从 `shmget()` 系统调用开始，最终调用 `newseg()`；后者使用 `shmem_kernel_file_setup()` 生成一个未链接的 `tmpfs` 文件（即存在于 `tmpfs` 中，却在任何目录中都没有文件项），由它充当共享文件。

<!-- src: P1294-04 -->
### 14.7.2 POSIX 共享内存

<!-- src: P1294-05 -->
POSIX 共享内存是 Linux 提供的一种较新的共享方式，基本上旨在接替 System V 方法。除进程间共享内存本身外，它同样提供了许多用共享内存构建 IPC 机制所需的组件。

<!-- src: P1294-06 -->
它类似 System V 接口，但使用文件描述符，由共享内存的进程通过 `mmap()` 映射；并且会在 `/dev/shm/<name>` 建立一个 `shmem`（即由 RAM 后备）文件，其中 `name` 由 `shm_open()` 指定：

<!-- src: P1294-07a -->
```c
1  #include <fcntl.h>
2  #include <stdio.h>
3  #include <stdlib.h>
4  #include <string.h>
5  #include <sys/mman.h>
6  #include <sys/shm.h>
7  #include <unistd.h>
8
9  #define SHM_NAME "test"
10  #define SIZE (4096)
11  #define NUM_LOOPS (10)
12
13  int main(void)
14  {
15          int i, fd;
16          char *ptr;
17
18          fd = shm_open(SHM_NAME, O_CREAT | O_RDWR, 0666);
19          if (fd < 0) {
20                  perror("shm_open");
21                  return EXIT_FAILURE;
22           }
23
24          if (ftruncate(fd, SIZE)) {
25                  perror("ftruncate");
```

<!-- page: 1295 -->

<!-- src: P1295-01b -->
```c
26                  return EXIT_FAILURE;
27           }
28
29          ptr = mmap(NULL, SIZE, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
30          if (ptr == MAP_FAILED) {
31                  perror("mmap");
32                  return EXIT_FAILURE;
33           }
34
35          memset(ptr, 0, SIZE);
36
37          for (i = 0; i < NUM_LOOPS; i++) {
38                  ptr[0] = 'a' + i;
39                  printf("server: %s\n", ptr);
40                  sleep(1);
41           }
42
43          /* Wait until client is done. */
44          while (ptr[1] != 'a' + (NUM_LOOPS - 1)) {
45                  sleep(1);
46           }
47
48          if (shm_unlink(SHM_NAME)) {
49                  perror("shm_unlink");
50                  return EXIT_FAILURE;
51           }
52
53          return EXIT_SUCCESS;
54  }
```

<!-- src: P1295-02 -->
清单 14-37：POSIX 共享内存服务器示例

<!-- src: P1295-03 -->
注意，与 System V 共享内存类似，我们必须指定由这个函数创建文件；这里使用与 `open()` 相同的通用 `O_CREAT`，表示文件若不存在就创建它。最后一个参数指定文件权限。

<!-- src: P1295-04 -->
通过 `ftruncate()` 设置共享文件的大小，之后就能将其用作共享内存映射。该文件会一直存在于 `/dev/shm` 目录中，直到使用 `shm_unlink()` 删除。

<!-- src: P1295-05 -->
再看客户端：

<!-- src: P1295-06a -->
```c
1  #include <fcntl.h>
2  #include <stdio.h>
3  #include <stdlib.h>
4  #include <sys/mman.h>
5  #include <sys/shm.h>
6  #include <unistd.h>
7
8  #define SHM_NAME "test"
```

<!-- page: 1296 -->

<!-- src: P1296-01b -->
```c
9  #define SIZE (4096)
10  #define NUM_LOOPS (10)
11
12  int main(void)
13  {
14          int i, fd;
15          char *ptr;
16
17          fd = shm_open(SHM_NAME, O_RDWR, 0666);
18          if (fd < 0) {
19                  perror("shm_open");
20                  return EXIT_FAILURE;
21           }
22
23          ptr = mmap(NULL, SIZE, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
24          if (ptr == MAP_FAILED) {
25                  perror("mmap");
26                  return EXIT_FAILURE;
27           }
28
29          for (i = 0; i < NUM_LOOPS; i++) {
30                  ptr[1] = 'a' + i;
31                  printf("client: %s\n", ptr);
32                  sleep(1);
33           }
34
35          return EXIT_SUCCESS;
36  }
```

<!-- src: P1296-02 -->
清单 14-38：POSIX 共享内存客户端示例

<!-- src: P1296-03 -->
它大体上与服务器相同，只是没有指定 `O_CREAT`。总体而言，这种实现对文件系统的抽象程度较低，更明显地建立了一个文件，由共享内存的各进程直接通过 `mmap()` 映射。

<!-- src: P1296-04 -->
这种实现依赖 `/dev/shm` 挂载为 `tmpfs` 文件系统，这是标准的要求。

<!-- src: P1296-05 -->
### 14.7.3 `fork` 进程之间的匿名共享内存

<!-- src: P1296-06 -->
进程派生子进程时，子进程以写时复制方式访问父进程已映射的内存，这意味着默认并不共享内存。

<!-- src: P1296-07 -->
然而，通过 `mmap()` 建立匿名共享映射，父子进程之间就能轻松共享内存：

<!-- src: P1296-08a -->
```c
1  #include <stdio.h>
2  #include <stdlib.h>
```

<!-- page: 1297 -->

<!-- src: P1297-01b -->
```c
3  #include <unistd.h>
4  #include <sys/mman.h>
5  #include <sys/wait.h>
6
7  #define NUM_LOOPS (10)
8
9  int main(void)
10  {
11          int i;
12          pid_t pid;
13          const long page_size = sysconf(_SC_PAGESIZE);
14          char *ptr = mmap(NULL, page_size, PROT_READ | PROT_WRITE,
15                           MAP_ANON | MAP_SHARED, -1, 0);
16
17          if (ptr == MAP_FAILED) {
18                  perror("mmap");
19                  return EXIT_FAILURE;
20           }
21
22          pid = fork();
23          if (pid == -1) {
24                  perror("fork");
25                  return EXIT_FAILURE;
26           }
27
28          /* Child. */
29          if (pid == 0) {
30                  for (i = 0; i < NUM_LOOPS; i++) {
31                          ptr[1] = 'a' + i;
32                          printf("child: %s\n", ptr);
33                          sleep(1);
34                    }
35
36                  return EXIT_SUCCESS;
37           }
38
39          /* Parent. */
40          for (i = 0; i < NUM_LOOPS; i++) {
41                  ptr[0] = 'a' + i;
42                  printf("parent: %s\n", ptr);
43                  sleep(1);
44           }
45
46          if (waitpid(pid, NULL, 0) == -1) {
47                  perror("waitpid");
48                  return EXIT_FAILURE;
49           }
```

<!-- page: 1298 -->

<!-- src: P1298-01b -->
```c
50
51          return EXIT_SUCCESS;
52  }
```

<!-- src: P1298-02 -->
清单 14-39：`fork` 进程之间匿名共享映射示例

<!-- src: P1298-03 -->
这里结合 `MAP_ANON` 和 `MAP_SHARED` 建立匿名共享映射。注意，底层实际上会创建一个未链接的 `tmpfs` 文件（即存在于 `tmpfs` 中，但在文件系统中没有目录项；详见第 5.0.2 节）。

<!-- src: P1298-04 -->
因此，`fork` 之后，父子进程共享这个指针。示例代码遍历字母，并在父子进程中分别输出，证明内存确实共享。

<!-- src: P1298-05 -->
### 14.7.4 通过 `memfd` 共享内存

<!-- src: P1298-06 -->
进程之间共享内存的另一种方式是创建 `memfd`。它会生成未链接的共享 `tmpfs` 文件，与上面匿名共享 `mmap()` 和 System V 共享内存的做法很像，但还允许对该文件描述符执行进一步的特殊操作。

<!-- src: P1298-07 -->
下面看这种方式的一个简单服务器：

<!-- src: P1298-08a -->
```c
1  #define _GNU_SOURCE
2  #include <fcntl.h>
3  #include <stdio.h>
4  #include <stdlib.h>
5  #include <string.h>
6  #include <sys/mman.h>
7  #include <unistd.h>
8
9  #define NAME "test"
10  #define SIZE (4096)
11  #define NUM_LOOPS (10)
12
13  int main(void)
14  {
15          int i, fd;
16          pid_t pid;
17          char *ptr;
18
19          fd = memfd_create(NAME, MFD_ALLOW_SEALING);
20          if (fd < 0) {
21                  perror("memfd_create");
22                  return EXIT_FAILURE;
23           }
24
25          if (ftruncate(fd, SIZE)) {
26                  perror("ftruncate");
```

<!-- page: 1299 -->

<!-- src: P1299-01b -->
```c
27                  return EXIT_FAILURE;
28           }
29
30          /* Do not permit the size to change henceforth. */
31          if (fcntl(fd, F_ADD_SEALS,
32                    F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL) < 0) {
33                  perror("fcntl");
34                  return EXIT_FAILURE;
35           }
36
37          ptr = mmap(NULL, SIZE, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
38          if (ptr == MAP_FAILED) {
39                  perror("mmap");
40                  return EXIT_FAILURE;
41           }
42
43          memset(ptr, 0, SIZE);
44
45          pid = getpid();
46          printf("Running at /proc/%d/fd/%d\n", pid, fd);
47
48          /* Wait for client... */
49          while (ptr[1] < 'a') {
50                  sleep(1);
51           }
52
53          for (i = 0; i < NUM_LOOPS; i++) {
54                  ptr[0] = 'a' + i;
55                  printf("server: %s\n", ptr);
56                  sleep(1);
57           }
58
59          return EXIT_SUCCESS;
60  }
```

<!-- src: P1299-02 -->
清单 14-40：`memfd` 共享映射服务器示例

<!-- src: P1299-03 -->
代码通过 `memfd_create()` 建立文件描述符，并指定 `MFD_ALLOW_SEALING`，允许对文件描述符施加封印，以限制可对其执行的操作。

<!-- src: P1299-04 -->
接着通过 `ftruncate()` 设置这个由 RAM 后备的共享内存文件的大小，再使用 `fcntl()` 指定 `F_SEAL_GROW`（禁止共享文件增大）和 `F_SEAL_SEAL`（禁止客户端进一步调整封印）。

<!-- src: P1299-05 -->
最后，我们可以通过 `mmap()` 映射文件描述符，再输出该文件描述符在进程 procfs 的 `fd` 目录中的条目位置。这是为了说明原理而简化的示例；实际使用时，会通过 UNIX 套接字等其他 IPC 方法传递文件描述符。

<!-- page: 1300 -->

<!-- src: P1300-01 -->
最后，可以将这一路径传给客户端：

<!-- src: P1300-02 -->
```c
1  #include <fcntl.h>
2  #include <stdio.h>
3  #include <stdlib.h>
4  #include <sys/mman.h>
5  #include <unistd.h>
6
7  #define SIZE (4096)
8  #define NUM_LOOPS (10)
9
10  int main(int argc, char **argv)
11  {
12          int i, fd;
13          char *ptr;
14
15          if (argc < 2) {
16                  fprintf(stderr, "usage: %s [path to fd]\n", argv[0]);
17                  return EXIT_FAILURE;
18           }
19
20          fd = open(argv[1], O_RDWR);
21          if (fd == -1) {
22                  perror("open");
23                  return EXIT_FAILURE;
24           }
25
26          ptr = mmap(NULL, SIZE, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
27          if (ptr == MAP_FAILED) {
28                  perror("mmap");
29                  return EXIT_FAILURE;
30           }
31
32          close(fd);
33
34          for (i = 0; i < NUM_LOOPS; i++) {
35                  ptr[1] = 'a' + i;
36                  printf("client: %s\n", ptr);
37                  sleep(1);
38           }
39
40          return EXIT_SUCCESS;
41  }
```

<!-- src: P1300-03 -->
清单 14-41：`memfd` 共享映射客户端示例

<!-- src: P1300-04 -->
客户端只是像对待普通文件一样映射并访问该文件描述符，修改映射中的数据，从而可以观察到服务器与客户端都在更新数据。
