<!-- page: 1232 -->

# 14

## 实 用 内 存

## 管 理

我们深入探讨了内核内存管理器众多特性的详细内部机制，然而在通常情况下，这些细节对用户是透明的。

用户与之交互的是内核暴露的接口。这些接口包括：

- 用户态 libc 内存分配函数 – mmap()（系统调用的封装）（以及相关的 munmap() 和 msync()），brk()（以及 sbrk()，系统调用的封装）和 malloc()（它维护一个可用的用户态内存内部缓存，最初使用上述前两个函数从内核获取内存）。我们在第 5 章（内存映射）和第 8 章（内存操作）中详细研究了这些内容。

- 读取 procfs 和 sysfs 接口 – 在 procfs 和 sysfs 文件系统中暴露了多种查询内核内存的手段。

- 可调参数 – procfs 和 sysfs 中提供了多个可调标志，允许用户执行操作以及自定义内存管理器的行为。

<!-- page: 1233 -->

崩溃报告与 sysrq – 当 OOM 杀手释放内存时，它会提供一份关于当前可用内存的报告，以及导致内存不足状况的相关细节。也可以通过向 /proc/sysrq-trigger 写入 m 来获取此信息。

通过系统调用操纵内存 – madvise() 允许针对一段虚拟内存向内核提供“提示”。mprotect() 允许操纵一段虚拟内存的访问保护（主要是读/写/执行）。通过 mmap() 映射的内存可以使用 mremap() 进行移动。可以使用 mlock() 锁定内存范围以防止其被回收（并使用 munlock() 解锁）。有关内存操纵的更多细节，请参阅第 8 章。

跟踪内存使用情况 – 诸如用于跟踪 softdirty 位、空闲页跟踪、soft-dirty 以及 DAMON 数据访问监视器（Data Access MONitor）的接口，允许跟踪进程内的内存行为。

检查页表元数据 – 可以通过页映射接口检查页表和标志

```text
via the page map interface via /proc/$pid/pagemap, /proc/$pid/kpagecount
and /proc/$pid/kpageflags files.
```

直接访问进程内存 – 在具有足够权限的情况下，可以直接通过 /proc/$pid/mem 访问进程的内存。

复制内存 – 内存可以通过 process_vm_readv() 和 process_vm_writev() 在进程之间手动传输。

```text
cesses via process_vm_readv() and process_vm_writev().
```

共享内存 – 内存可以通过多种方式在进程之间共享，例如使用 MAP_SHARED 标志通过 mmap() 映射匿名内存，以在父进程和 fork 出的子进程之间共享内存，或者由多个进程映射一个共享文件（无论是否有 RAM 支持）。通过文件描述符共享内存可以通过使用 System V 共享内存系统调用、POSIX shm 接口、使用 memfd_create() 创建一个有 RAM 支持的匿名文件（即不出现在文件系统中的文件），或者简单地映射一个文件来实现。

userfaultfd – userfaultfd 是一种机制，允许用户态处理缺页异常并手动决定如何为其提供后备支持。

ptrace() – ptrace 功能允许一个进程访问另一个进程的内存以用于调试目的（它利用获取用户页（Get User Pages，GUP）功能来实现这一点，有关此功能的更多细节，请参阅 8.1.2 节）。

mincore() – mincore 接口允许应用程序确定哪些页驻留在内存中，哪些会导致缺页异常。

深入涵盖所有这些内容将构成另一本书，因此我们将详细检查这些接口的一个有用子集。

<!-- page: 1234 -->

## 14.1 测量空闲内存

在试图确定系统中有多少可用空闲内存时，用户几乎肯定会使用 `free` 实用工具。例如：

```text
[~]$ free
total        used        free      shared  buff/cache
available
Mem:        65779944     3973116    59395864      232428     3344276
61806828
Swap:       10485756           0    10485756
```

Listing 14-1: free 示例

### 默认情况下，输出以 KiB 为单位表示，因此传递 `-h` 标志以获取“人类可读”的输出通常很有用：

```text
[~]$ free -h
total        used        free      shared  buff/cache
available
Mem:            62Gi       3.8Gi        56Gi       212Mi       3.2Gi        58
Gi
Swap:            9Gi          0B         9Gi
```

Listing 14-2: free -h 示例

### 该命令可以传递许多其他选项，但通常这对大多数用户来说已经足够了。

为了精确确定这些数字的来源，我们应该首先检查 `free` 从哪里获取其数据 – `/proc/meminfo`（省略与 `free` 输出不相关的字段）：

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

清单 14-3：/proc/meminfo 的示例输出

`free` 命令正是从该接口获取数据的，其映射关系如下：

- total = MemTotal – 系统中可用的总物理内存。如果在虚拟机中运行，或者部分内存因其他原因不可用，该值可能小于已安装的物理内存。

- used = MemTotal - MemAvailable – 也许令人惊讶的是，这是对当前正在使用且无法在内存压力下轻易丢弃的内存的估计，等于系统可用的总物理内存减去通过启发式方法确定的可用内存（有关详细信息，请参阅下文）。

- free = MemFree – 所有当前未用于任何目的的内存。

- shared = Shmem – shmem 内存的总量，即用于 RAM 支持的文件系统的内存，最典型的是 tmpfs。

- buff/cache = Buffers + Cached + SReclaimable – 内核缓冲区、页缓存（有关两者的更多详细信息，请参阅页缓存章节）或可回收的内核 slab 分配器页（有关其具体含义的详细信息，请参阅 slab 章节）所占用的内存量。Buffers 等于块设备页的总数，Cached 等于基于文件的页总数减去交换缓存（有关交换缓存工作原理的详细信息，请参阅交换空间章节）和块设备页。因此，buff/cache 的总和等于基于文件的页和可回收的 slab 页的总数减去交换缓存页。

- available = MemAvailable – 在不引起交换、抖动（一种驱逐并重新触发页缓存项缺页异常的循环，会导致严重的系统压力）或触发 OOM 杀手的情况下，估计可用的内存量。有关此值如何计算的详细信息，请参阅下文。

```text
N O T E     See https://gitlab.com/procps-ng/procps/-/blob/master/src/free.c and https:
//gitlab.com/procps-ng/procps/-/blob/master/library/meminfo.c for free imple-
mentation details (as of the time of writing).
```

确定可用内存的最重要指标，自然是 MemAvailable。在大多数情况下，用户通过查看 free 命令中的 available 值来确定系统中有多少空闲内存，因此值得详细研究该值的来源。

该值本质上是启发式的——为了避免抖动（thrashing），我们必须保留一定比例的页缓存。为了避免触发内存回收并冒着 OOM 杀手的风险，我们必须维持高于高水位线（high water mark，有关节点、内存区和水位线的更多信息，请参见第 2.4 节）以及最坏情况下的低内存保留（worst case low memory reserve，有关这些细节，请分别参见第 2.4.2 节和第 2.4.1 节）的页数。

确定可用页数的算法是根据经验确定的，如下所示：

<!-- page: 1236 -->

- 确定系统中每个内存区的低水位线（low water mark）之和。这将用于确定为页缓存和可回收的内核内存（即 slab 分配器内存）保留的最小内存量。在每种情况下，我们将此保留量限制为可回收内存大小的一半。

- 将可用内存初始化为总空闲内存减去 totalreserve_pages。totalreserve_pages 的值由所有内存区的高水位线之和以及最坏情况下的低内存保留量组成（有关此计算方式的详细信息，请参阅第 2.4.2 节）。

- 计算页缓存的总大小（不包括 shmem），并假设其可以被释放，将其加到可用内存中，然后减去每个内存区的低水位线之和（上限为非 shmem 页缓存大小的一半——即，我们最多保留非 shmem 页缓存的一半）。

- 计算可回收的 slab 内存之和（等于 /proc/meminfo 中的 SReclaimable），并假设其可以被释放，将其加到可用内存中，然后减去每个内存区的低水位线之和（上限为可回收 slab 内存的一半——即，我们最多保留 slab 可回收内存的一半）。

**注** 页缓存考虑中的一个额外复杂性是 shmem——属于这些的页簇驻留在页缓存中，但就 LRU（有关 LRU 和内存回收的更多信息，请参阅第 11 章）而言，它们被视为匿名页，因此在内存压力下会被交换出去。由于 shmem 组件在内存压力下无法轻松丢弃（它们需要被交换出去），因此我们不将其作为此计算的一部分。

因此，总结来说——MemAvailable 等于空闲内存和可快速回收的非保留内存之和。

### 14.1.1 MemAvailable 的内核实现

生成 /proc/meminfo 数据的函数是 meminfo_proc_show()。该函数进而调用 si_mem_available() 以获取 MemAvailable 值：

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

```text
5929          for (lru = LRU_BASE; lru < NR_LRU_LISTS; lru++)
5930                  pages[lru] = global_node_page_state(NR_LRU_BASE + lru);
5931
5932           for_each_zone(zone)
5933                  wmark_low += low_wmark_pages(zone);
5934
5935           /*
5936           * Estimate the amount of memory available for userspace allocations,
5937           * without causing swapping or OOM.
5938            */
5939          available = global_zone_page_state(NR_FREE_PAGES) - totalreserve_pages
;
5940
5941           /*
5942           * Not all the page cache can be freed, otherwise the system will
5943           * start swapping or thrashing. Assume at least half of the page
5944           * cache, or the low watermark worth of cache, needs to stay.
5945            */
5946          pagecache = pages[LRU_ACTIVE_FILE] + pages[LRU_INACTIVE_FILE];
5947          pagecache -= min(pagecache / 2, wmark_low);
5948          available += pagecache;
5949
5950           /*
5951           * Part of the reclaimable slab and other kernel memory consists of
5952           * items that are in use, and cannot be freed. Cap this estimate at
the
5953           * low watermark.
5954            */
5955          reclaimable = global_node_page_state_pages(NR_SLAB_RECLAIMABLE_B) +
5956                  global_node_page_state(NR_KERNEL_MISC_RECLAIMABLE);
5957          available += reclaimable - min(reclaimable / 2, wmark_low);
5958
5959          if (available < 0)
5960                  available = 0;
5961          return available;
5962 }
Listing 14-4: mm/page_alloc.c: si_mem_available()
```

该函数利用 global_node_page_state() 获取聚合节点统计计数器，指示每个 LRU 列表上的页数量（有关 LRU 的更多详细信息，请参阅 11.2 节），通过检查从 LRU_BASE + NR_LRU_BASE 偏移的、由 NR_LRU_LISTS 个元素组成的可用 LRU 统计范围。

global_node_page_state() 函数还用于通过 NR_SLAB_RECLAIMABLE_B 获取 slab 可回收页的数量，以及通过 NR_KERNEL_MISC_RECLAIMABLE 获取杂项但可回收的内核缓冲区页的数量。

<!-- page: 1238 -->

global_zone_page_state() 函数用于通过 NR_FREE_PAGES 获取总空闲页数量，减去 totalreserve_pages（同样，有关如何获取此值的详细信息，请参阅第 2.4.2 节）。

### 14.1.2 高阶页簇

在大多数情况下，用户只需知道总可用内存即可。然而，非 vmalloc 的内核内存分配（例如在驱动程序中执行的分配）通常需要高阶分配。这些需求可能源于文件系统操作等。

页阶（page order）的概念源于内核中底层物理内存分配器——伙伴分配器的特性（有关详细描述，请参阅第 2.7 节）。

高阶页簇的大小为 2^order 个基础页，例如，一个 5 阶页的大小为 2^5 或 32 个页，即在 x86-64 上大小为 128 KiB。

伙伴分配器将物理内存聚合为最高阶为 MAX_ORDER−1 的页簇。当分配较低阶的内存且该大小的页簇不足时，较大的页簇会被反复对半拆分，直到提供适当大小的页簇为止。

因此，0 阶页最容易获得——要么你有可用的，要么任何其他高阶页簇都可以被拆分直到你有可用的。

对于高阶页簇，碎片化可能意味着系统中虽有足够的内存，但没有物理连续的内存，即没有所需阶数的内存。在这种情况下，内存分配将失败，可能导致调用内存不足（Out Of Memory, OOM）杀手。

此外，NUMA 系统使情况更加复杂，因为你可能需要特定节点上的内存。（有关节点和内存区的更多信息，请参阅第 2.4 节）。

**注** 还可能出现这种情况，例如驱动程序需要来自特定内存区（如 ZONE_DMA32）的内存，然而低内存保留量保护了该资源免于耗尽（请参阅第 2.4.1 节），因此不太可能导致严重的碎片化问题。

因此，了解每个节点、内存区和页簇阶数的内存可用性是有用的。此信息可在 /proc/buddyinfo 中获取，例如：

```text
$ cat /proc/buddyinfo
Node 0, zone      DMA      0      0      0      0      0      0      0      0      1      1
2
Node 0, zone    DMA32      5      6      6      4      5      3      6      6      5      4
221
Node 0, zone   Normal   3310   6163   9144   6336   2200    547    106     53     27     14
14288
```

Listing 14-5: /proc/buddyinfo 输出示例

<!-- page: 1239 -->

每一列对应一个页簇阶数，因此例如这表明 DMA、DMA32 和 Normal 内存区的 10 阶页簇数量分别为 2、221 和 14,288。此接口可用于确定系统中是否已发生碎片化或即将发生碎片化——如果高阶页簇稀缺，则高阶页簇碎片化的可能性将显著增加。

### 14.1.3 总结

使用 /proc/meminfo 中的 free 或 MemAvailable 来确定可用的空闲内存。

如果高阶页簇（higher order folio）碎片化是一个关注点，请检查 /proc/buddyinfo 以确定当前高阶页簇的可用性。

## 14.2 测量进程的内存使用情况

用户通常希望评估特定进程对系统内存使用的影响。

获取进程内存使用细节的最直接方式是通过 /proc/$pid/status 或更简洁的 /proc/$pid/stat。

**注意** /proc/$pid/statm 接口实际上相当过时，且提供的信息实用性不高。

在这里，我们将重点介绍如何通过 /proc/$pid/status 确定进程使用的常驻内存量，这被称为常驻集大小（Resident Set Size，RSS）。这是专门被缺页异常调入该进程的内存量。

首先查看 /proc/$pid/status。例如，检查某些示例输出中的相关字段：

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

清单 14-6：/proc/$pid/status 的示例输出

逐一检查各项：

- VmHWM – 指示进程的峰值常驻内存使用量，即进程在执行期间利用的最大常驻内存量。

<!-- page: 1240 -->

- VmRSS – 指示当前正在使用的常驻内存量，等于 RssAnon、RssFile 和 RssShmem 的总和。

- RssAnon – 当前用于匿名（即非文件后备）映射的常驻内存量。

- RssFile – 当前用于文件后备映射（不包括 shmem 内存）的常驻内存量。

- RssShmem – 用于 shmem 文件的内存量，即存储在 tmpfs、‘匿名’共享内存、System V 共享内存等中的文件（有关更多详细信息，请参见第 ?? 节）。

这些值源自内核中维护的内存管理统计计数器，用于跟踪内存事件，其更新操作受到节流以避免性能影响。

因此，这些值并不完全准确。它们可能与实际情况存在偏差，每个线程最多可达 TASK_RSS_EVENTS_THRESH（64）页（即在 x86-64 系统上为 256 KiB）。有关 RSS 计数器的详细描述，请参见第 4.6 节。

值得注意的是，vm_insert_pages() 中存在一个边缘情况，它完全不同步 RSS 统计信息。内核中的零拷贝 TCP 接收机制使用了此功能，因此如果您正在使用此机制，则以这种方式检索的数据只有在随后的缺页异常发生后才会计算其 RSS 统计信息。

如果用户想要确定进程精确的常驻内存使用情况，/proc/smaps 或更方便的 /proc/smaps_rollup 接口通过显式遍历进程的虚拟内存区域（VMA）并确定内存使用情况来提供此信息，例如：

```text
$ cat /proc/$pid/smaps_rollup
564c5c06e000-7fffc2bf1000 ---p 00000000 00:00 0                          [
rollup]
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

```text
Swap:                  0 kB
SwapPss:               0 kB
Locked:                0 kB
Listing 14-7: Example /proc/$pid/smaps_rollup output
```

此过程在持有 struct mm_struct->mmap_lock 的情况下，通过 walk_page_vma() 遍历进程地址空间的 VMA，遍历每个单独页的页表以到达底层的 struct page，然后使用页表标志来确定每个虚拟地址范围内实际存在哪些页（在 smaps_account() 中）。

### 14.2.1 比例集大小

如果多个进程映射同一个文件，每个进程在缺页异常调入该映射时都会更新其常驻集大小（RSS）。因此，例如，如果 100 个进程映射单个文件，将这些进程的 RSS 相加会导致看起来使用的内存量是实际使用量的 100 倍。

因此，说内存指示进程消耗了多少物理内存并不完全正确，而是指示它映射了多少物理内存。

在清单 14-7 中，我们可以看到与 PSS 或比例集大小（Proportional Set Size）相关的条目。这是解决 RSS 过度计数问题的一种方法——而不是考虑每个映射文件（例如，共享库）的进程都计入该文件的整个大小，而是将每页常驻内存除以它被映射的次数（无论是在同一进程中还是由其他进程映射），即由 page_mapcount() 确定的每个 struct page 的映射计数。

有关在进程的 /proc/$pid/smaps 输出上下文中对比例集大小的进一步讨论，请参见下文第 14.5.2 节。

### 14.2.2 总结

通常，使用 /proc/$pid/status 并检查 Rss 和 VmHWM 字段，分别确定当前内存使用量和峰值内存使用量就足够了。

然而，如果你需要绝对精确的值，或者你的进程生成了大量线程，又或者你想要按比例计算的值，那么请使用 /proc/$pid/smaps 或 /proc/$pid/smaps_rollup。

## 14.3 使用 mmap() 进行内存映射

mmap() 函数是在进程内建立内存映射的最直接手段。在大多数情况下，使用它是没有必要的，因为 malloc()（或封装它的抽象层）会根据需要利用 sbrk() 和 mmap() 从内核映射内存，并且具有维护高效子页大小空闲列表的额外好处。

<!-- page: 1242 -->

然而，在某些情况下这样做是有意义的，例如在映射文件时，利用可以直接写入和读取页缓存这一事实。

有关此逻辑在内核中如何实现，请参阅第 5.0.2 节的深入分析。

mmap() 命令由六个参数组成 – void *mmap(void *addr, size_t length, int prot, int flags, int fd, off_t off) – 并返回指向映射区域的指针，或者返回 MAP_FAILED 常量值，同时设置 errno 以指示失败原因。

addr 参数指定我们首选的映射放置位置，但在典型用法中，这通常设置为 NULL，表示我们乐意让内核来决定（我们将很快检查指定此参数的情况）。

length 参数指定映射的长度，它不需要页对齐，但如果未对齐，它将隐式向上舍入到页边界。prot 和 flags 指定映射的保护位（即读/写/执行），flags 指定指定映射应如何执行的标志。

最后，fd 指定如果映射文件则为其文件描述符，否则为 -1，off 指定该文件中的偏移量。

同样，请参阅第 5.0.2 节对该命令的详细检查。注意，我们在第 14.7 节中探讨 mmap() 在共享内存应用程序中的使用。

### 14.3.1 映射匿名内存

因此，mmap() 的典型调用如下所示：

```text
1  #include <stdio.h>
2  #include <stdlib.h>
3  #include <sys/mman.h>
4  #include <unistd.h>
5
6  int main(void)
```

# 7 {

```text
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

```text
20                  perror("munmap");
21                  return EXIT_FAILURE;
22           }
23
24          return EXIT_SUCCESS;
25  }
```

清单 14-8：基本匿名 mmap() 映射示例

我们指定 PROT_READ 和 PROT_WRITE，因为我们打算让映射可读写；指定 MAP_ANON 作为 MAP_ANONYMOUS 的简写；指定 MAP_PRIVATE，因为我们没有共享内存的意图。

### 我们必须始终检查 mmap() 是否返回 MAP_FAILED，然后最终通过 munmap() 解除映射内存。

### 14.3.2 映射文件

### 映射文件更有用，遵循类似的模式，只是我们通过 open() 打开一个文件，并传递相关的文件描述符以及文件中的偏移量：

```text
1  #include <fcntl.h>
2  #include <stdio.h>
3  #include <stdlib.h>
4  #include <sys/mman.h>
5  #include <sys/stat.h>
6  #include <unistd.h>
7
8  int main(void)
```

# 9 {

```text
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

```text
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

清单 14-9：基本文件 mmap() 映射示例

这里我们在偏移量 0 处映射文件，表示我们将其映射为共享（我们使用 MAP_SHARED_VALIDATE，它与 MAP_SHARED 相同，但禁止无效的映射标志组合）。

注意，在映射之后，我们不需要再保持文件打开，内核已经查找了 struct file 对象和页缓存 struct address_space 对象，并增加了该对象的引用计数，从而消除了保持文件打开的需要。

我们通过 msync() 将更改同步到磁盘，指定 MS_SYNC 标志。这是唯一实际执行工作（除了检查之外）的标志，因为 MS_ASYNC 由回写隐式处理（参见第 ?? 节），而 MS_INVALIDATE 仅检查映射是否被 mlock() 锁定。

这将同步地将我们对文件的更改写入磁盘。munmap() 不会隐式执行此操作，因为无论如何内核稍后都会执行回写，所以这不是必须的。

重要的是 – 与任何由 mmap() 映射的内容一样，长度会向上舍入到页边界。因此，在上面显示的示例代码中，可以写入文件末尾之后但在包含有效数据的同一页内的条目。

在这种情况下，这些写入将完全不起作用。通过 mmap() 映射文件时，无论文件大小是否变化，该映射都将保持静态。

然而，如果我们映射的范围大于文件大小，或者文件被截断为小于我们写入的页的大小，会发生什么？在这种情况下，会出现 SIGBUS 错误，这在内存映射文件时非常重要，必须加以考虑。

<!-- page: 1245 -->

同样重要的是要注意，如果在访问文件时发生错误（例如，网络驱动器挂载断开连接），在这种情况下也会发生 SIGBUS。

注意，文件被删除，或者更准确地说被 unlink() 没有影响 – 这仅意味着文件不再从打开的位置硬链接，但作为磁盘上的 inode 仍然存在（直到我们完成使用它），因此也是页缓存中的一个条目。

### 14.3.3 私有文件映射

在某些情况下，所需的语义是映射一个文件，但用户要求对该文件的写入操作不持久化到该文件中，而是将修改后的文件数据复制到匿名内存中。

这可以通过在映射文件时在 mmap() 中设置 MAP_PRIVATE 标志来实现。以这种方式映射文件是相当高效的——它是通过建立指向页缓存的写时复制只读映射来实现的（有关此机制底层工作原理的详细分析，请参见第 5.0.2 节）。

然而，重要的是要牢记这所隐含的（可能令人惊讶的）语义——如果文件中的映射页被截断（例如，由于文件被覆盖或缩小），用户写入的任何数据都将丢失，并且缓冲区将回退到 newly truncated file（新截断后的文件）（有关更多细节，请参见第 6.6 节）。

查看一个示例：

```text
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

```text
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

清单 14-10：MAP_PRIVATE 文件 mmap() 映射示例

该程序循环更新文件第一个字符的内容，这会导致该页被复制到匿名页并保留在那里，同时输出缓冲区的内容。

然而，如果另一个进程写入该文件，你可以观察到已经写入的数据会立即丢失，因为映射被“重置”以匹配文件的内容。

<!-- page: 1247 -->

### 14.3.4 固定映射

建立大的、空的虚拟地址范围，并在其中以已知的虚拟地址进行映射，可能非常有用，例如在实现自定义分配器时。

我们可以通过指定 mmap() 的 addr 参数，并配合 MAP_FIXED 来实现这一点。如果没有 MAP_FIXED，addr 参数仅仅是建议性的，mmap() 可以自由选择忽略它。

然而，重要的是，在首次映射到该地址之前，必须已经建立了一个映射。这令人困惑，因为试图覆盖现有映射似乎很奇怪——直觉上认为这会导致错误，但事实并非如此——设置了 MAP_FIXED 标志的 mmap() 将简单地覆盖它所跨越的任何映射，并替换它。

如果你希望坚持使用指定的地址，但不希望发生这种覆盖行为，你可以指定 MAP_FIXED_NOREPLACE（在这种情况下，现有的重叠映射将导致引发错误）。

然而，如果你想要的不是特定的固定地址，而是已知的地址，例如自定义分配器的例子，那么你可以通过首先使用 PROT_NONE 建立一个空映射，然后在此空间内建立固定映射来绕过这个问题。

PROT_NONE 映射可以任意大，它不计入更严格的过度承诺模式（overcommit modes）（有关过度承诺的更多信息，请参见第 4.1 节），并且如果访问它会导致缺页异常，因此这构成了此类实现的完美背景。

考虑一个示例：

```text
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

```text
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

清单 14-11：固定 mmap() 映射示例

这将一个巨大的 4 TiB 内存范围映射为 PROT_NONE，然后在其内部映射 100 个独立的 1 MiB 读写映射。这里需要注意的一点是，munmap() 非常灵活——指定范围内的所有映射都会被释放，无论其中包含什么（有关此实现方式的详细讨论，请参见第 5.0.6 节）。

## 14.4 解读内存不足报告

当内存不足（Out Of Memory, OOM）杀手被调用时（有关 OOM 杀手的更多细节，请参阅 OOM 章节），它会输出导致内存不足状况的详细信息。让我们检查此报告的一个示例，该示例出现在内核日志中（可通过 dmesg 访问）：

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

Listing 14-12: 示例 OOM 报告

这相当令人望而生畏，乍一看，或许感觉难以理解。因此，让我们逐位分解并分析输出，从第一行开始：

### 14.4.1 分配失败统计

输出中的第一行输出了与失败的分配相关的统计信息：

```text
[    5.168012] oom invoked oom-killer: gfp_mask=0x140dca(GFP_HIGHUSER_MOVABLE|
__GFP_COMP|__GFP_ZERO), order=0, oom_score_adj=0
```

Listing 14-13: 示例 OOM 分配失败统计

这标识了导致 OOM 状况的请求内存的进程。重要的是，这并不一定是占用大量内存的进程，按需分页和过度提交（参见第 4.1 节）决定了任何进程在任何时候都可能引发 OOM 状况。它只是恰好触发了该状况的进程。

由 dump_header() 生成的这一行包含四部分信息：

调用进程名称 – 导致 OOM 状况的进程的名称。该进程可能完全无辜，只是在严重的内存压力下恰好请求了内存。在上面的示例中，这是一个名为 'oom' 的进程。

GFP 掩码 – 用于相关物理内存分配的 GFP 标志（参见第 2.6 节）。这一点很重要，因为它将指示是否指定了特定的内存区（例如 __GFP_DMA32），或者是否对分配施加了限制性条件（例如 __GFP_ATOMIC），这可能导致分配不可行。然而，在上面的示例中，这是一个相对简单的用户分配 – 指定了 GFP_HIGHUSER_MOVABLE，表明是用户分配触发了该状况，该分配必须清零 (__GFP_ZERO)，并且如果是复合页，则需初始化为复合页簇 (__GFP_COMP)。

请求的页簇阶 – 这是一个非常重要的信息 – 如果请求的内存阶为 0，即基础页大小（对于 x86-64 为 4 KiB），那么高阶碎片肯定不是内存不足状况的来源。如果是高阶，那么这可能是一个促成因素。在上面的示例中，触发分配的阶为 0，因此高阶页簇碎片不是原因。

oom_score_adj – 指示用户对用于对进程应用权重的内存不足“分数”所做的用户定义调整，这些进程正在

<!-- page: 1253 -->

### 被考虑用于 OOM 杀死的进程。有关此功能的更多详细信息，请参阅 OOM 章节。

N O T E 对于超过 PAGE_ALLOC_COSTLY_ORDER 的高阶分配，即任何 order-4 或更高阶的分配，不会调用内存不足杀手，因为在严重碎片化情况下，杀死进程不太可能有助于释放此类高阶内存（有关直接回收逻辑的更多详细信息，请参阅第 11.3 节）。

### 14.4.2 堆栈跟踪

### 紧随其后的是一个调用堆栈，指示该分配是如何发生的：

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

Listing 14-14: 示例 OOM 堆栈跟踪

<!-- page: 1254 -->

重要的是，第一行指示了分配失败发生的 CPU、失败进程的 PID（在本例中，进程 ‘oom’ 拥有 PID 246）、内核版本（6.0.0+）及其构建 ID（在本例中为 #27）。

该头部还指示内核是否已被污染（tainted），即内核是否以某种方式被修改，导致与原生内核（vanilla kernel）相比稳定性可能受损（例如，通过加载树外内核模块）。在给出的示例中，内核未被污染。

最后，我们观察到导致 OOM 杀手被调用的内核堆栈跟踪，以及故障发生的硬件的简要描述。

我们可以观察到，页分配慢路径（page allocation slow path）已被调用（即尝试了直接回收），在 __alloc_pages_slowpath() 中（有关此代码的详细检查，请参见第 11.1 节），这导致通过 out_of_memory() 调用了 OOM 杀手。

### 14.4.3 全局空闲页统计

在报告了关于系统当前内存状态的信息后，首先报告全局页计数：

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

Listing 14-15: 示例 OOM 内存信息 – 全局空闲页统计

这提供了内存状态数据的摘要，从 show_mem() 调用开始，首先显示全局统计信息（在 show_free_areas() 中确定）。

本节中的所有值均以基本页（base pages）表示，即最小内存页大小。对于 x86-64，每个页的大小为 4 KiB。全局文件后备（filebacked）计数包括已映射和未映射的页缓存条目。

```text
Each of these other than free_pcp utilise either global_node_page_state() or
global_zone_page_state() passing an enum node_stat_item or enum zone_stat_item
parameter respectively to specify the desired counters:-
```

- active_anon – 节点 – NR_ACTIVE_ANON（LRU_ACTIVE_ANON 的计数器） – 位于活跃 LRU（即最近被使用过且近期不太可能经历内存回收的页，关于 LRU 列表的详细信息请参见第 11.2 节）上的匿名页（即非文件后备页）的总数。

- inactive_anon – 节点 – NR_INACTIVE_ANON（LRU_INACTIVE_ANON 的计数器） – 位于非活跃 LRU（即

<!-- page: 1255 -->

近期未被使用，因此如果内存压力出现，将在近期面临内存回收的页）。

- isolated_anon – node – NR_ISOLATED_ANON – 已从 LRU 列表中（表面上是临时地）隔离出来的匿名页的总数，以便对其执行诸如迁移、通过 madvise() 发起的 MADV_PAGEOUT 请求，或通过 folio_isolate_lru() 或 isolate_lru_page() 进行的热插拔等操作。此计数器与下方的 isolated_file 可以作为有用的指标，用于判断将页从 LRU 列表中隔离（从而保护它们免受内存回收）的操作是否可能导致了内存不足状况。

- active_file – node – NR_ACTIVE_FILE（LRU_ACTIVE_FILE 的计数器）– 位于活动 LRU 上的文件后备页的总数。这排除了所有 shmem 页（即位于 tmpfs 等文件系统中的 RAM 后备文件），这些页由交换空间后备，因此被视为匿名内存。

- inactive_file – node – NR_INACTIVE_FILE（LRU_INACTIVE_FILE 的计数器）– 位于非活动 LRU 上的文件后备页的总数，不包括 shmem 页。

- isolated_file – node – NR_ISOLATED_FILE – 已表面上临时隔离的文件后备页（不包括 shmem）的总数，其目的与上述 isolated_anon 描述中所述相同，只是在此情况下是非 shmem 的文件后备页。

- unevictable – node – NR_UNEVICTABLE（LRU_UNEVICTABLE 的计数器）– 放置在不可驱逐 LRU 列表上的页的总数（实际上，内存并非维护在一个列表中，而是简单地被标记为不可驱逐）。这些页既已通过 mlock() 被标记为锁定，随后又从匿名或文件 LRU 中隔离出来，从而在解锁之前将其从内存回收的考虑中移除，有效地将这些用户内存固定在 RAM 中。过度的锁定可能导致内存压力，因此这是一个有用的指标，用于判断是否可能发生了此类情况。

- dirty – node – NR_FILE_DIRTY – 已被标记为脏的文件后备页的总数，即已被修改但等待回写到磁盘的文件。脏页的数量根据脏页可调参数进行速率限制，例如 vm.dirty_ratio 和 vm.dirty_background_ratio（比率是指脏页与可脏化内存总页数的比例（有关算法的更多细节，请参见 ??），以百分比表示（参见下文第 14.6 节）。一旦达到前台脏页限制，进程将阻塞在 I/O 上，直到发生足够的回写使系统低于此限制。当文件页经历回写时，就本统计而言，它不被视为脏页，因此这些统计是不重叠的。

<!-- page: 1256 -->

- writeback – node – NR_WRITEBACK – 正在回写的文件后备页的总数（有关回写机制的详细信息，请参见第 ?? 节），即正在被写回磁盘的页。如上文中对脏页（dirty）的描述所述，此统计量与脏页统计量互斥。

- slab_reclaimable – node – NR_SLAB_RECLAIMABLE_B – 内核分配的、可通过调用 slab “收缩器”（shrinkers）来回收的 slab 页的总数。这些收缩器通过减小 slab 缓存的大小来回收更多内存（有关更多详细信息，请参见第 ?? 节）。

- slab_unreclaimable – node – NR_SLAB_UNRECLAIMABLE_B – 内核分配的、无法被回收的 slab 页的总数，因此是不可回收的。该字段中的大值可能表明存在内核问题，例如某个驱动程序分配了过多的内存，但没有提供回收这些内存的机制。

- mapped – node – NR_FILE_MAPPED – 以文件为后备（非 shmem）且被映射到至少一组进程页表中的页的总数（即，如果同一个页缓存条目被多个进程映射，此统计值仅增加一次）。

- shmem – node – NR_SHMEM – 内存映射的 shmem 页的总数。这与匿名页统计信息重叠，因为这些页实际上是匿名页（或者更准确地说，是由交换空间后备的页）。

- pagetables – node – NR_PAGETABLE – 用于填充将页映射到用户态内存的页表所消耗的页的总数（有关页表的一般信息，请参见第 3.1 节）。

- bounce – zone – NR_BOUNCE – 已分配的块设备“弹跳”缓冲页的总数。这些页用于那些无法访问 CPU 所能访问的整个内存范围的设备。这通过 CONFIG_BOUNCE 启用，当设置 CONFIG_HIGHMEM 时默认开启，即系统为 32 位。由于本书仅关注 64 位架构（特别是在检查架构相关特性时，特指 x86-64），因此这不在讨论范围内。

- kernel_misc_reclaimable – node – NR_KERNEL_MISC_RECLAIMABLE – 已分配的其他可回收的非 slab 内核页的总数。目前似乎未使用此统计项。

- free – zone – NR_FREE_PAGES – 系统中完全空闲且可分配的页的总数。

- free_pcp – 该值并非源自全局节点或内存区统计信息，而是源自每个 CPU 的每 CPU 页（PCP）数据，从中累积空闲页。PCP 接口为分配和释放少量页提供了快速的每 CPU 缓存，从而提高了页分配性能（有关完整描述，请参见第 2.7.3 节）。

<!-- page: 1257 -->

因此，该值是所有 CPU 上空闲 PCP 页的总数。

- free_cma – zone – NR_FREE_CMA_PAGES – 空闲 CMA 页的总数，这是一个超出本书范围的主题。

### 14.4.4 每节点统计信息

接下来，显示每个在线节点的统计信息：

```text
[    5.168090] Node 0 active_anon:180kB inactive_anon:7988452kB active_file
:1204kB inactive_file:1200kB unevictable:0kB isolated(anon):0kB isolated(
file):0kB mapped:84kB dirty:224kB writeback:0kB shmem:320kB shmem_thp: 0
kB shmem_pmdmapped: 0kB anon_thp: 7897088kB writeback_tmp:0kB
kernel_stack:1792kB pagetables:17972kB all_unreclaimable? yes
```

Listing 14-16: 示例 OOM 内存信息 – 每节点统计信息

这些统计信息主要提供与上述相同的数据（尽管以 KiB 为单位表示），需要注意的是，在所示示例中只有一个节点。检查额外的字段，它们均源自 global_node_page_state()，同样由 show_free_areas() 调用：

- shmem_thp – NR_SHMEM_THPS – 用于 shmem（在基于 RAM 的文件系统（如 tmpfs）中映射文件）的内存千字节数，这些内存具有足够的物理连续性，可以通过透明大页（Transparent Huge Page）机制映射为大页（有关 THP 的更多信息，请参见大页章节）。

- shmem_pmdmapped – NR_SHMEM_PMDMAPPED – 用于 shmem 且当前在 PMD 页表级别映射的内存千字节数（即实际作为大页使用的部分）。

- anon_thp – NR_ANON_THPS – 当前由透明大页系统映射为大页的匿名（即非文件后备）内存千字节数。

- writeback_tmp – NR_WRITEBACK_TEMP – 当前正在从临时缓冲区进行回写的文件后备内存千字节数。目前这仅由 FUSE 用户态文件系统接口使用。

- kernel_stack – NR_KERNEL_STACK_KB – 用于进程内核部分关联栈的内存千字节数。在内核分叉代码中的 account_kernel_stack() 中更新（在 exit_task_stack_account() 和 dup_task_struct() 中）。

- all_unreclaimable? – 如果间接回收（通过 kswapd 内核线程，有关更多详细信息，请参见第 11.4 节）连续多次未能释放节点上的任何页，则将尝试直接回收，这将尝试采取更激进的步骤来释放内存（有关此功能的详细信息，请参见第 11.3 节）。

<!-- page: 1258 -->

在此阶段，该节点被视为不可回收，因此在这种情况下，该字段将被设置为 yes，否则设置为 no。该值由 pg_data_t->kswapd_failures 决定（每次 balance_pgdat() 未能取得内存回收进展时递增）——如果它等于或大于 MAX_RECLAIM_RETRIES（硬编码为 16），则该节点被视为不可回收。

### 14.4.5 内存区特定统计信息

随后，会为每个在线节点中的每个内存区显示类似于在 /proc/zoneinfo 中观察到的内存区特定统计信息：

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

清单 14-17：OOM 内存信息示例 – 内存区统计信息

重要的是，这里显示了每个内存区的水位线和空闲页，这清楚地表明了导致内存不足状况的条件（例如，如果不是由碎片化引起的高阶页分配，那么很可能是最低水位线已被违反）。

参见第 2.4 节关于水位线的详细讨论，但通常来说，对于每个内存区，一旦空闲内存低于其低水位线，就会通过后台内核线程启动间接回收（参见第 11.4 节）（并在达到高水位线时停止）。

当空闲内存低于其最低水位线时，会尝试直接回收（更激烈、阻塞式的释放内存努力）（参见第 11.3 节）。如果无法取得进展，则会调用 OOM 杀手。

检查示例中的水位线：

<!-- page: 1259 -->

表 14-1：OOM 水位线状态示例 (KiB)

内存区 最低 低 高 空闲 DMA 124 152 180 15,360 DMA32 45,060 51,344 37,57,628 44,940 Normal 42,304 52,880 63,456 42,176

在清单 14-17 所示的输出中，显示了每个内存区的低内存保留统计信息，标记为 lowmem_reserve[]。这些等同于在 /proc/zoneinfo 中显示的保护值，并在第 2.4.1 节中进行了详细描述。在上面的示例中，每个条目包含 4 个值，每个值都指向节点中包含的 4 个内存区（注意，最后一个内存区 movable 没有单独显示其统计信息，因为在此示例中它是空的）。

每个低保留统计信息指示必须保留多少额外的页，才能考虑从此内存区之上的内存区进行分配，例如，如果从 DMA32 分配，DMA 要求保留 2,959 页或 11,836 KiB 的保留内存，如果从 Normal 分配，则要求保留 7,938 页或 31,752 KiB 的保留内存，等等。

如果我们考虑低内存保留值，并假设失败的分配取自 normal 内存区（除非输出中显示指定了不同内存区的 GFP 标志，否则情况如此，示例中并非如此），我们得到以下值：

表 14-2：包含低内存保留的 OOM 水位线状态示例 (KiB)

内存区 最低 低 高 空闲 DMA 31,876 31,904 31,932 15,360 DMA32 25,148 31432 37,716 44,940 Normal 42,304 52,880 63,456 42,176

考虑到低内存保留，我们可以立即观察到没有任何内存区能够满足内存请求，这就是为什么会出现内存不足状况的原因，因为在每种情况下，空闲页都代表低于最低水位线，并且所有回收尝试都已完成。

请注意，如果任何内存区应用了“boost”（提升），表明页块特别碎片化，则应将此值加到每个水位线上。在上面的示例中没有 boost（参见第 2.5 节获取更多详细信息）。

每个节点内的每个内存区都被列出，说明节点编号、内存区名称和由 show_free_areas() 确定的一组统计信息（所有值均以基本页为单位）：

- free – 内存区内的空闲页数量。

- boost – 应用的水位线提升量。当页块变得碎片化时，内存区水位线会增加，以减少因此导致内存不足状况的可能性。此值在 boost_watermark() 中设置，由 steal_suitable_fallback() 触发。参见第 2.4 节获取更多详细信息。

![Vector illustrations or tables on PDF page 1259](../images/page-1259-vector-snapshot.png)

<!-- page: 1260 -->

- min – 此内存区的最低水位线。

- low – 此内存区的低水位线。

- high – 此内存区的高水位线。

- reserved_highatomic – struct zone->nr_reserved_highatomic – 可以保留一定数量的页，专门用于高阶原子上下文分配，因为否则获取这些页可能不可行。此字段包含为此目的保留的页数量。参见第 2.4 节获取更多详细信息。

- active_anon – 内存区特定的匿名基本页计数，这些页位于活动 LRU 上，即不太可能很快被回收的页。通过 zone_page_state() 确定，使用字段 NR_ZONE_ACTIVE_ANON。

- inactive_anon – 内存区特定的匿名基本页计数，这些页位于非活动 LRU 上，即更可能很快被回收的页。通过 zone_page_state() 确定，使用字段 NR_ZONE_INACTIVE_ANON。

- active_file – 内存区特定的文件支持基本页计数，这些页位于活动 LRU 上，即更可能很快被回收的页。通过 zone_page_state() 确定，使用字段 NR_ZONE_ACTIVE_FILE。

- inactive_file – 内存区特定的文件支持基本页计数，这些页位于非活动 LRU 上，即不太可能很快被回收的页。通过 zone_page_state() 确定，使用字段 NR_ZONE_INACTIVE_FILE。

- unevictable – 内存区内已被 mlock() 的页数量，因此不在任何 LRU 上，也不受回收影响。如果此数量很高，则由于无法回收它们，这将增加内存压力。通过 zone_page_state() 确定，使用字段 NR_ZONE_UNEVICTABLE。

- writepending – 内存区内处于等待回写到执行回写的文件系统的脏页、当前正在回写或等待清理的页数量。通过 zone_page_state() 确定，使用字段 NR_ZONE_WRITE_PENDING。在 folio_account_dirtied() 变脏时、folio_account_cleaned() 和 folio_clear_dirty_for_io() 变干净时，以及 __folio_start_writeback() 和 __folio_end_writeback() 开始/结束回写时更新（参见第 ?? 节获取更多关于回写的信息）。

- present – struct zone->present_pages – 内存区内存在的页数量，即由其跨越的原始范围中由物理内存支持的页。

- managed – struct zone->managed_pages – 内存区内受管理的页数量，即可供伙伴分配器使用的存在页（无论是否已分配）。

<!-- page: 1261 -->

- mlocked – 已被标记为 mlock() 的驻留页数量。这可能与上面的 unevictable 值不同，因为页的锁定和将其放置在不可驱逐列表上并不发生在完全相同的时间。通过 zone_page_state() 确定，使用字段 NR_MLOCK。

- bounce – 内存区内的弹跳缓冲区数量。这在 64 位系统上极不可能相关，参见上面第 14.2 节中对此的描述以获取更多详细信息。

- free_pcp – 该内存区在所有 CPU 上的空闲每 CPU 页（Per-CPU-Pages，PCP）数量。有关 PCP 的更多信息，请参见第 2.7.3 节。该值是通过在 show_free_areas() 中对每个在线 CPU 的 per-CPU struct zone->per_cpu_pageset 值求和计算得出的。

- local_pcp – 该内存区在本地 CPU 上的空闲每 CPU 页（PCP）数量。有关 PCP 的更多信息，请参见第 2.7.3 节。

- free_cma – 与 Linux CMA 功能相关，该功能不在本书讨论范围内。

### 14.4.6 内存区伙伴页统计

在此之后，每个节点和内存区都会输出其伙伴页统计信息，提供类似于 /proc/buddyinfo 的详细信息：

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

Listing 14-18: OOM 内存信息示例 – 内存区伙伴页统计

这些列表展示了不同物理连续块大小的可用伙伴分配器页（内核中的底层物理分配器，有关此分配的详细信息请参见 2.7 节），每个块大小按递增顺序对应一个页簇（页簇的阶数是其跨越的相邻物理基础页数量的 2 的幂次，例如，阶数为 1 的页簇大小为 2^1 = 2 页，阶数为 2 的页簇大小为 2^2 = 4 页，阶数为 10 的页簇大小为 2^10 = 1024 页，以此类推）。

在报告的末尾，还会报告每个节点的大页数据。在给出的示例中（来自 x86-64 系统），基础页大小为 4 KiB，系统具有单个节点和 3 个内存区（DMA、DMA32 和 Normal）。每个页簇阶数都明确显示了其大小，随后是一系列

<!-- page: 1262 -->

括号内的字母，指示在每个阶数上有哪些迁移类型页块可用。

迁移类型决定了应优先使用哪些内存页块。内存按此方式细分，以避免混合可移动内存（例如内核可以随意移动的用户内存）和不可移动内存（例如无法移动的内核内存）。

当内存被释放回伙伴分配器时，它会合并相邻的内存块以形成更高阶的页簇。如果某些本应被合并的内存当前已被分配，且该内存是可移动的，内核可以将其移动到其他位置，以便继续该操作并扩展物理连续内存（有关此操作的更多信息，请参见关于迁移和压缩的章节）。

然而，如果该块中间有一个不可移动的内存页，那么在该页被释放之前，该块将保持碎片化状态。因此，将内存划分为具有相同迁移类型的块（称为“页块”，阶数为 pageblock_order，在 x86-64 上通常为阶数 9）是一种减少碎片化的启发式方法。

有关迁移类型的详细分析，请参见第 2.5 节。此处看到的从迁移类型到缩写的映射是在 show_migration_types() 中执行的，如下所示：

- U – MIGRATE_UNMOVABLE – 不可移动 – 既不能以任何方式回收也不能移动的内核分配。

- M – MIGRATE_MOVABLE – 可移动 – 可以移动的用户态分配。

- E – MIGRATE_RECLAIMABLE – 可回收 – 可以缩小并因此回收的内核 slab 分配，从而使其在效果上变为可移动。

- H – MIGRATE_HIGHATOMIC – 高原子 – 专门为高阶原子内存分配保留的内存，这些分配在原子模式下运行，无法等待接收内存。

- C – MIGRATE_CMA – CMA – CMA 内存，不在本书讨论范围内。

- I – MIGRATE_ISOLATE – 隔离 – 由 CONFIG_MEMORY_ISOLATION 特性定义的隔离（不可分配）内存，该特性不在本书讨论范围内。

如果需要某种迁移类型的内存，但该内存区缺乏此类型的内存，则可以从其他类型的内存中获取。实现此操作的机制相当复杂且基于启发式规则（同样，有关此机制的更多详细信息，请参见第 2.5 节）。

在最坏的情况下，允许通过拆分页块来产生碎片化，但会尽可能避免这种情况（因为这样做会违背维护此启发式规则的初衷），而是倾向于一次性“窃取”整个页块，即一次性将其转换为所需的迁移类型（第 2.5 节的迁移类型部分对此逻辑有详尽的说明）。

一些有用的经验法则：

<!-- page: 1263 -->

- 迁移类型为 H、C 和 I 的内存完全不能被“窃取”或获取。它们确实是有限的资源。

- 阶数在页块阶数或更高的迁移类型在很大程度上无关紧要，因为它们可以立即被窃取，因此如果存在（例如在 x86-64 上）阶数 9 或更高的空闲内存，则迁移类型碎片化不太可能成为问题。

- 同样，阶数在半页块阶数（例如，如果页块大小为阶数 9，则半页块阶数等于阶数 4）或更高的迁移类型也可以被窃取。

- 不可移动或可回收内存的分配始终会先行窃取可移动页块，无论其他情况如何。

一般来说，只有当高阶伙伴页存在显著短缺时，这些值才真正值得评估，这可能表明存在碎片化。通过检查每个阶数上迁移类型的分布，可能可以辨别出哪些类型的分配导致了这种碎片化。

将示例报告中的伙伴统计信息扩展为表格：

Table 14-3: OOM 空闲伙伴页示例

```text
Zone
Order/Migrate types
Total Free
0       1      2       3      4     5     6     7     8   9    10
DMA    0       0      0       0      0     0     0     0     1 U 1 M   3  M  15,360 KiB
DMA32  1  M    4  UM  4  UM   3  U    3  UM  0     1 M   1 M   3 M 2 UM  9  M  45,188 KiB
Normal 340 UME 164 UE 113 UME 76 UME 53 UE 25 UE 6 UME 3 UME 1 E 0     6  UM 42,176 KiB
```

### 14.4.7 全局统计信息

输出中“显示内存（Show memory）”部分以一些全局统计信息收尾：

```text
[    5.168138] 706 total pagecache pages
[    5.168138] 0 pages in swap cache
[    5.168139] Free swap  = 0kB
[    5.168139] Total swap = 0kB
[    5.168140] 2097019 pages RAM
[    5.168141] 0 pages HighMem/MovableOnly
[    5.168141] 59859 pages reserved
```

清单 14-19：OOM 全局统计信息示例

这里的每一项统计信息都相对自明，但需要注意的是，“reserved（保留）”值是指系统保留的物理内存，因此不可用于分配，而不是内存管理中该词的其他定义，且等于每个内存区中现有页（present pages）与管理页（managed pages）之差的总和（有关此内容的更多细节，请参见第 2.4 节）。

请注意，上述所有“显示内存”信息也可以通过指定 m 选项的 sysrq-trigger 接口获取，例如：

![Vector illustrations or tables on PDF page 1263](../images/page-1263-vector-snapshot.png)

<!-- page: 1264 -->

```text
$ echo m | sudo tee /proc/sysrq-trigger >/dev/null
$ dmesg
... details as above ...
```

清单 14-20：从 /proc/sysrq-trigger 获取内存信息的示例

### 14.4.8 OOM 杀手报告

### 最后，OOM 杀手的决策过程会连同所有正在运行的进程一起列出：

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

清单 14-21：OOM 杀手报告示例

这列出了系统内所有正在运行的进程，它们的 OOM 分数调整值（有关此内容的更多信息，请参见第 ?? 节），该值用于使 OOM 杀手更有可能或更不可能杀死某个进程，以及一系列统计信息，包括每个进程的 PID（从内核的角度来看）及其 TGID（线程组 ID）。

<!-- page: 1266 -->

此输出由 dump_tasks() 生成，该函数为每个线程调用 dump_task()。重要的是要注意，在 Linux 中，每个单独的线程都实现为一个独立的进程，只是与从原始进程派生的所有其他线程以及原始进程最初派生的线程共享虚拟地址空间。

因此，当用户态遇到“PID”时，它实际上是一个 TGID 值。因此，为了识别用户态中理解的 PID，应参考 TGID 列。

显示了每个线程占用的总虚拟地址空间、其常驻集大小（RSS）、用于存储页表数据的内存以及交换空间。决定杀死哪个进程的因素是后三个值的组合，尤其是 RSS，并受 oom_score_adj 值的调节。

OOM 杀手会显示应用于分配的任何约束，这些约束可能会影响 OOM 决策（这与内存 cgroup 和 NUMA 内存策略相关，这两者均不在本书范围内）。

最后，显示一个摘要，详细说明被杀死的进程、其统计信息（区分匿名内存、非共享内存文件后备内存和共享内存常驻内存）以及页表和 oom_score_adj 值。

有关内核如何处理内存不足情况的更详细分析，请参见 OOM 杀手章节。

## 14.5 procfs 内存接口

procfs 文件系统提供了大量与内存管理相关的特定信息，这些信息可用于深入了解进程以及整个系统的内存状态。

内核中提供了多种不同的内存接口：

- /proc/vmstat – 所有全局内存统计计数器的封装，以原始形式显示。它以基本页为单位列出内核中计数的所有内容。内核实现在 vmstat_show() 中。

- /proc/meminfo – 虽然 vmstat 在计数器方面很全面，但它缺乏诸如总内存、启发式确定的可用内存等其他有用计算的基本信息。因此，meminfo 是全局内存信息更有用的主要来源，为方便起见，以千字节为单位表示。内核实现在 meminfo_proc_show() 中。

- /proc/zoneinfo – 显示每个 NUMA 节点的统计信息，随后是每个内存区的统计信息、页计数、低内存保留值和水位线。此外，还显示每个内存区的 pageset（或 Per-CPU-Pages/PCPs）（参见第 2.7.3 节）。内核实现在 zoneinfo_show() 中。

- /proc/buddyinfo – 提供每个 NUMA 节点、内存区和页簇阶数的空闲页计数。内核实现在 frag_show() 中。

<!-- page: 1267 -->

- /proc/pagetypeinfo – （需要提升权限）– 输出页块阶数（有关页块概念的详细信息，请参见物理内存章节）。这显示了隐含的每块页数、一个显示每个 NUMA 节点、内存区和迁移类型的空闲页计数的表格，以及一个显示每个 NUMA 节点和内存区分配给每种迁移类型的页块数量的表格。内核实现在 pagetypeinfo_show() 中。如果指定了 CONFIG_PAGE_OWNER 配置选项，则会显示额外的数据，但本书不讨论此功能。

- /proc/pressure/memory – 这是 PSI（Pressure Stall Information，压力停顿信息）框架的一部分，旨在提供关于内存压力的概念。它输出滚动平均值，指示某些进程因内存而停顿的时间比例。内核实现在 psi_memory_show() 中。

- /proc/slabinfo – （需要提升权限）– 提供输出，列出每种类型的已分配和空闲 slab 缓存对象的数量（有关更多详细信息，请参见 slab 章节）。内核实现在 slab_show() 中。

- /proc/vmallocinfo – （需要提升权限）– 已分配的 vmalloc 内核范围列表。如果可用，将列出分配内存的函数以及范围大小。出于安全原因，这里的指针将被混淆（除非传递了内核命令行选项 no_hash_pointers）。内核实现在 s_show() 中。

- /proc/kcore – 以 ELF 核心文件的形式映射系统的物理内存。如果工具拥有符号，它可以在此文件中查找并实时调试内核，按需访问内存。这在 fs/proc/kcore.c 中实现。这超出了本书的范围，但用于使 crash 和 drgn 等调试器能够获取关于正在运行的实时内核的调试信息。

- /proc/kpagecount, /proc/kpageflags – （需要提升权限）– 这些接口是 pagemap 实现的一部分，允许用户获取特定物理内存页被映射到用户空间的次数（即其 mapcount）以及页表标志。可以通过将这些文件视为 64 位整数数组并寻址到页框号索引（PFN，或物理页的索引，等于物理地址除以系统页大小）来获取这些值。内核实现在 kpageflags_read() 和 kpagecount_read() 中。

- /proc/$pid/status, /proc/$pid/stat, /proc/$pid/statm – 显示进程状态，包括内存统计信息，最值得注意的是 VmRSS 和 VmHWM，指示

<!-- page: 1268 -->

该进程当前的驻留集大小（Resident Set Size）使用量和高水位线使用量。内核实现在 task_mem() 中。

- /proc/$pid/maps, /proc/$pid/smaps, /proc/$pid/smaps_rollup – 一组非常有用且重要的接口，它们遍历进程的页表并累积关于该进程中每个映射的数据，列出虚拟地址范围、权限、偏移量、如果映射文件则列出文件路径和主要/次要设备号，如果不是则列出匿名映射的名称（如果有）。maps 接口提供每个映射一行数据，smaps 除了提供这些数据外，还提供关于底层物理页的累积统计信息，而 smaps_rollup 输出总的虚拟地址范围，并在整个进程中聚合这些统计信息。内核实现在 show_map()、show_smap() 和 show_smaps_rollup() 中，分别对应。

- /proc/$pid/map_files – 一个方便的已映射文件列表，实现为一组子目录，名称格式为 from-to（其中 from 和 to 是跨越该范围的十六进制页对齐地址），每个子目录都符号链接到它们映射的文件。内核实现在 proc_map_files_readdir() 中。

- /proc/$pid/numa_map – 显示类似 maps 接口的映射列表，并附带 NUMA 详细信息，其中 Nx=y 表示节点 x 映射了 y 个页，mapmax 显示在扫描过程中遇到的在此范围内映射单个页的最大进程数，以及其他统计信息。此接口的内核实现在 show_numa_map() 中。

- /proc/$pid/oom_score, /proc/$pid/oom_adj, /proc/$pid/oom_score_adj – oom_score 读取进程的当前内存不足（OOM）杀手“分数”（指示它占用的内存量，并应用任何调整），而 oom_score_adj 允许按进程手动调整此分数（oom_adj 已弃用）。oom_score_adj 以总 RAM 和交换空间的百分之十为单位表示，范围可以从 -1000（-100%）到 1000（+100%）。oom_score 以相同的方式表示，只是它被归一化到 0 到 2000 的范围。有关此功能的更多详细信息，请参见第 13 章以及第 13.2.1 节和第 13.2 节。oom_score 的内核实现在 proc_oom_score() 中。对于 oom_score_adj，oom_score_adj_read() 实现从此值读取，而 oom_score_adj_write() 实现向其写入。

- /proc/$pid/pagemap – 一系列 64 位值，虚拟地址空间中的每个页对应一个值。可以通过寻址到虚拟页号乘以 sizeof(uint64_t)（即 8）来获取这些值。这在 pagemap 中有文档说明。每个值编码了多个字段，指示该页是否存在于 RAM 中/已交换出/根本不存在，如果存在则指示底层物理页的页框号（PFN），以及其他值。内核实现在 pagemap_read() 中。

<!-- page: 1269 -->

- /proc/$pid/mem – 提供对进程整个虚拟地址空间的原始访问。这只能由进程本身以及具有足够权限以用于跟踪目的附加到该进程的进程访问。调试器等工具使用此接口，并且可以从中读取和写入。文件中的偏移量指定要读取或写入的虚拟地址（通过寻址调整）。此功能在内核中通过 mem_rw() 实现，它利用 access_remote_vm() 中的获取用户页（Get User Pages 或 GUP）功能（有关此功能的更多详细信息，请参见第 8.1.2 节）。

这些接口大多不言自明，并且在 procfs 手册页中大部分都有很好的文档说明，因此我们不会在这里对每个接口进行深入探讨，但让我们花点时间详细检查其中一些，以探索我们可以获取的信息类型：

### 14.5.1 快速概览：物理内存

让我们使用 procfs 接口来检查物理内存的状态。首先查看的是 /proc/meminfo，它提供了关于可用空闲内存的详细信息，如上文第 14.1 节所述：

```text
MemTotal:        4000696 kB
MemFree:          302552 kB
MemAvailable:    3112644 kB
```

清单 14-22：/proc/meminfo 空闲内存字段示例

这些字段在 meminfo_proc_show() 中计算，并提供了理解可用空闲内存的基础——即系统上安装的总物理可用内存、空闲内存的数量，以及如果可回收内存被释放后可用内存的数量。

接下来，检查 /proc/zoneinfo，它提供了系统中每个 NUMA 节点、每个内存区的内存状态详情（重点关注最重要的值）：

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

清单 14-23：/proc/zoneinfo 输出示例 – 每节点统计

每个节点中的第一个内存区还包含每节点统计信息。这些反映了在 /proc/vmstat 中找到的计数器的状态，不过在此情况下，这些值是特定于所描述的节点的。

### 以下是每内存区统计信息，例如 normal 内存区的示例输出（重点关注核心统计信息）：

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

清单 14-24：/proc/zoneinfo 输出示例 – Normal 内存区统计

所有值均以基本页为单位表示。计数器大体上是自解释的，因此我们将重点关注内存区特定的字段：

- free – 该内存区中空闲页的数量。

- boost – 如果页块（pageblocks）变得碎片化，则会对每个水位线应用额外的“提升”（boost），以减少这导致更多碎片化的可能性。如果存在这样的提升，它将在此处显示（有关详细解释，请参见第 2.4 节）。

- min – 最低水位线。如果空闲页低于此级别，分配将触发直接回收（参见第 11.3 节），并阻塞直到成功；如果无法成功，则触发内存不足（Out Of Memory, OOM）杀手。

- low – 低水位线。如果空闲页低于此级别，将在分配允许的节点列表（nodelist）中的所有节点上启动间接回收（indirect reclaim）（通常这意味着所有节点）。

- high – 高水位线。如果某个节点的间接回收处于活动状态，且所有内存区都达到或超过其高水位线，则它会休眠。

- spanned – 在此节点内，该内存区跨越的物理页总数。

- present – 在 spanned 页中，不是空洞（holes，即看似内存地址但实际上不寻址任何内存的区域）或未被硬件保留的页的总数。

- managed – 可供伙伴分配器使用的页数量。由于在 free_area_init_core() 中为各种目的保留了内存，因此这与 present 不同，其中大多数源于 memmap 保留，即描述每个物理页的 struct page 对象数组（有关整体内存模型的更多细节，请参见 2.3 节）。

<!-- page: 1272 -->

- protection – 指示该内存区相对于此节点中位于其上方的内存区的低内存保留值（有关此内容的更多细节，请参见第 2.4.1 节）。

有关内存区的更多信息，请参见第 2.4 节。在此之下，是每个 CPU 的 pageset 或每 CPU 页（Per-CPU-Page, PCP）数据，这是一个位于节点空闲列表和物理分配之间的缓存。检查每个字段：

- count – 当前存在于该 CPU 的每 CPU 页缓存中的基本页数量（高阶页根据其跨越的基本页数量进行累加）。

- high – 在该 CPU 的缓存中，在开始刷新到空闲列表之前可以持有的最大页数。

- batch – 当填充缓存或当缓存超过 high 时释放回空闲列表时，从空闲列表放入缓存或释放回空闲列表的页数。

- vm stats threshold – 在统计信息实际更新之前，PCP 统计信息所需增加的页数。

对于每种迁移类型以及包括 PAGE_ALLOC_COSTLY_ORDER（硬编码为 3）在内的阶数，都有单独的页集（page sets）。这些统计信息聚合了所有阶数和迁移类型。有关页集的更多信息，请参见第 2.7.3 节。

如果我们希望检查伙伴分配器的当前状态，/proc/buddyinfo 是一个很好的起点：

```text
Node 0, zone      DMA      0      0      0      0      0      0      0      0      1      1
3
Node 0, zone    DMA32      3      1      2      2      1      1      3      3      3      3
737
Node 0, zone   Normal      2      1      1      0      3      2      1      1      1      1
1206
```

清单 14-25：/proc/buddyinfo 输出示例

这非常简单地输出了每个节点、每个内存区和每个阶数在空闲列表中可用的空闲页（因此不包括每 CPU 页）。从左到右阅读，我们可以观察到阶数 0 到阶数 10 的计数。因此，此示例数据转换为：

表 14-4：OOM 空闲伙伴页示例

内存区 阶数

```text
0 1 2 3 4 5 6 7 8 9 10
DMA    0 0 0 0 0 0 0 0 1 1 3
DMA32 3 1 2 2 1 1 3 3 3 3 737
Normal 2 1 1 0 3 2 1 1 1 1 1206
```

有关伙伴分配器的更多细节，请参见第 2.7 节。如果我们具有足够的权限，可以在 /proc/pagetypeinfo 中看到更详细的分解（为了可读性，间距略有调整）：

![Vector illustrations or tables on PDF page 1272](../images/page-1272-vector-snapshot.png)

<!-- page: 1273 -->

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

清单 14-26：来自 /proc/pagetypeinfo 的示例输出

在此，每一组空闲页都按迁移类型进行细分，随后列出涵盖已释放和已分配内存的页块迁移类型指定（回顾一下，页块通常是连续物理内存的 order-9（即 2 MiB）块，并被划分为迁移类型以减少碎片（有关更多详细信息，请参见第 2.5 节）。

空闲页输出由 pagetypeinfo_showfree_print() 确定，页块指定由 pagetypeinfo_showblockcount_print() 确定。

<!-- page: 1274 -->

### 14.5.2 快速概览：虚拟内存

用户态虚拟内存本质上与进程相关联，因为每个地址空间都与其他任何地址空间完全独立。因此，检查虚拟内存范围最有用的方式是按进程进行。

除了 /proc/$pid/status 和 stat/statm 变体，详见第 14.2，需要考察的最重要的每进程接口是 /proc/$pid/maps，/proc/$pid/smaps 和 /proc/$pid/smaps_rollup.

### 让我们以一个示例程序为例，检查这些接口（省略了不太有用的字段并调整了空白字符）：-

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

清单 14-27：/proc/$pid/status 的示例输出

这表明其当前已映射的虚拟地址空间跨度为 59、488 KiB（VmSize），峰值达到 59、488 KiB（VmPeak）。它映射了 19、412 KiB（VmRSS）的常驻内存，迄今为止峰值达到 19、456 KiB（VmHWM）。在已映射的内存中，10、664 KiB（RssAnon）为匿名内存，7、980 KiB（RssFile）为文件后备（非共享内存），768 KiB（RssShmem）为共享内存（即 RAM 后备文件）。

### 检查该进程的 /proc/$pid/maps（为节省篇幅，省略了若干共享库映射）：-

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

清单 14-28：/proc/$pid/maps 的示例输出

这显示了已映射内存的虚拟地址范围，包括匿名内存和文件后备内存，每个范围都描述一个 struct vm_area_struct。

在显示地址范围的保护标志之后——r 表示可读，w 表示可写，x 表示可执行，p 或 s 分别表示该映射是私有还是共享。

如果映射是文件支持的，则接下来的列显示文件中的偏移量、文件所挂载设备的主设备号:次设备号以及其 inode 号。

如果是文件后备映射，则最后一列会显示文件路径。如果是匿名映射但具有名称（即 struct vm_area_struct->anon_name 不为 NULL），则会在方括号中显示该名称。

此外，某些匿名映射会根据特定条件被赋予名称：vDSO – 如果 VMA 没有关联的 struct mm_struct 对象（即其 struct vm_area_struct->mm 字段未引用任何对象），则表明这是一个内核映射，而这种情况只有在它是 vDSO 映射时才可能发生，即虚拟动态共享对象（virtual Dynamic Shared Object）——这是用户态与内核之间共享的内存，用于使某些系统调用更高效。

堆 – 如果映射范围起始于或低于 struct mm_struct->brk，且结束于或高于 struct mm_struct->start_brk，则该映射被指定为堆。

栈 – 如果映射范围的起始地址位于或低于 struct mm_struct->start_stack，且结束地址位于或高于该值，则该范围被指定为进程的栈（由 is_stack() 确定）。这与例如通过 MAP_GROWSDOWN 指定为用户定义栈的映射不同，而是旨在指示进程的整体栈。

每个 VMA 的输出由 show_map_vma() 实现，该函数也被 /proc/$pid/smaps. 使用

这提供了有关映射的基本详细信息，但 /proc/$pid/smaps 除了这些之外还提供每个 VMA 的统计信息（省略了超出范围的大页和页大小字段）：

<!-- page: 1276 -->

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

清单 14-29：/proc/$pid/smaps 输出示例

在显示一行与 /proc/$pid/maps 中该 VMA 相同的数据后，会跟随一组描述该范围的统计数据（均以千字节为单位）：

```text
• Size – Shows the size of the virtual mapping, equal to
struct vm_area_struct->vm_end - struct vm_area_struct->vm_start.
```

- Rss – 常驻集大小（Resident Set Size） – 常驻内存的量，即存在于内存中的内存，无论是文件支持的还是匿名的。这构成了该范围内所有解析为物理内存页的内存。

- Pss – 比例集大小（Proportional Set Size） – 这是所有常驻内存页所占内存的总和，每个页除以它被映射到进程的次数。因此，未共享的内存将按与 Rss 相同的方式计算，但每个共享内存页将除以映射计数。如果文件通过 MAP_PRIVATE 映射，则映射中已复制到匿名内存的部分将按匿名内存相同的方式计算，即不除以映射计数，而映射到页缓存的部分将根据每个页的映射计数进行缩放。这可能会变得复杂，因为文件可以在不同的偏移量处映射，这意味着除了 MAP_PRIVATE 情况外，映射计数可能逐页变化。考虑一个跨越 10 个 4 KiB 页的 MAP_PRIVATE 映射，其中一半页被复制到私有匿名内存，另一半仍然

<!-- page: 1277 -->

映射底层文件的共享页缓存页，该文件已被映射两次。Rss 值将为 40 KiB，然而 Pss 将等于 5 个 4 KiB 的匿名内存，总计 20 KiB，加上另外 20 KiB 在两个映射之间共享的内存，总计 10 KiB，因此 Pss 总计为 30 KiB。当考虑多个映射时，此值最有用 - 通过对每个进程的 PSS 值求和，总和将等于系统中所有已映射的内存。因此，PSS 可以被视为 VMA 利用的常驻内存量，假设我们将共享内存视为在所有该内存的映射之间平均分配。请注意，由于需要迁移而被分配了迁移条目的内存被视为具有 1 的映射计数。PSS 值在 smaps_page_accumulate() 中更新，该函数由 smaps_account() 调用。

- Pss_Dirty – 所有脏页（即已被修改但尚未回写到磁盘的内存，如果是文件支持的）的比例集大小值。

- Shared_Clean – 共享且未变脏的常驻内存量。在 smaps_page_accumulate() 中确定。

- Shared_Dirty – 共享且变脏的常驻内存量。在 smaps_page_accumulate() 中确定。

- Private_Clean – 私有（即具有 1 的映射计数）且未变脏的常驻内存量。在 smaps_page_accumulate() 中确定。这对于文件的 MAP_PRIVATE 映射才有意义。对于匿名内存，简单地读取新映射的内存将导致映射到零页，从而导致常驻内存使用量没有增加。然而，从文件的 MAP_PRIVATE 映射中读取将导致未修改的内存占用常驻内存，并在写时复制时发生。一旦写入，它将被计算为 Private_Dirty。

- Private_Dirty – 私有（即具有 1 的映射计数）且变脏的常驻内存量。在 smaps_page_accumulate() 中确定。私有内存永远无法被清理，因为没有这种内存的回写。

- Referenced – 已确定在空闲页跟踪框架（超出本书范围）中被访问、具有由硬件确定的 _PAGE_ACCESSED PTE 标志（由 pte_young() 检查）表明最近被访问，或被标记为已引用（即其 struct page 设置了 PG_referenced 标志，表明内存回收已确定该页最近被访问（降低了被回收的可能性）的常驻内存数量。

<!-- page: 1278 -->

如果此内存被考虑用于回收，粘性 PTE 位的存在将保证此内存被标记为已引用（有关回收算法的更多细节，请参见回收章节，特别是第 11.2 节）。因此，此值可以被视为所有最近被访问的内存的总和，从而提供了关于该范围被回收的可能性以及最近使用情况的见解。此值在 smaps_account() 中计算。

- Anonymous – 匿名、常驻内存的量，最终通过 folio_test_anon() 确定，该函数检查 struct page->mapping 是否设置了 PAGE_MAPPING_ANON 标志。此值在 smaps_account() 中计算。

- LazyFree – “懒惰”释放的内存总量，通过它是匿名的但不是交换支持的也不是脏页来确定。这是通过指定 MADV_FREE 标志的 madvise() 系统调用指示应该释放的内存。这导致该内存被优先考虑用于回收，然而如果在回收发生之前被写入，它们将不再被释放。此值在 smaps_account() 中计算。

- Swap – 范围内不常驻而是被交换出的内存量。这在 smaps_pte_entry() 中确定，除了 shmem 映射（例如 tmpfs），后者需要更复杂的计算，如在 shmem_swap_usage() 和最终在 shmem_partial_swap_usage() 中执行的计算。

- SwapPss – 范围内被交换出的内存量，作为比例值，使用上述为 Pss 描述的相同算法。这在 smaps_pte_entry() 中确定。

- Locked – 所有已被 mlock() 的内存的比例集大小（有关此功能用法的更多信息，请参见第 8.2.1 节）。在 smaps_page_accumulate() 中确定。

- VmFlags – 一个助记符列表，指示哪些 struct vm_area_struct (VMA) 标志已设置，如下所述。在 show_smap_vma_flags() 中确定。

检查 VMA 标志与 VmFlags 字段中显示的 VmFlags 助记符之间的映射（省略 arm64 特定标志）：

<!-- page: 1279 -->

表 14-5: VmFlags 映射

助记符 VMA 标志

```text
rd          VM_READ
wr          VM_WRITE
ex          VM_EXEC
sh          VM_SHARED
mr          VM_MAYREAD
mw          VM_MAYWRITE
me          VM_MAYEXEC
ms          VM_MAYSHARE
gd          VM_GROWSDOWN
pf          VM_PFNMAP
lo          VM_LOCKED
io          VM_IO
sr          VM_SEQ_READ
rr          VM_RAND_READ
dc          VM_DONTCOPY
de          VM_DONTEXPAND
ac          VM_ACCOUNT
nr          VM_NORESERVE
ht          VM_HUGETLB
sf          VM_SYNC
ar          VM_ARCH_1
wf          VM_WIPEONFORK
dd          VM_DONTDUMP
sd          VM_SOFTDIRTY
mm          VM_MIXEDMAP
hg          VM_HUGEPAGE
nh          VM_NOHUGEPAGE
mg          VM_MERGEABLE
um          VM_UFFD_MISSING
uw          VM_UFFD_WP
ui          VM_UFFD_MINOR
```

有关这些标志中每一个的详细描述，请参见第 4.4.1 节。这些都在 show_smap() 中确定并输出，其中大量字段在 smap_gather_stats() 中计算，该函数使用 smaps_pte_range() 遍历范围的页表（用于非大页映射），该函数调用 smaps_pte_entry() 并最终调用 smaps_account()。

由于这些值是在持有进程地址空间锁的情况下通过遍历页表获得的，因此它们不受与其他内存计数器相同的可扩展性不准确性的影响。

通常，各个 VMA 统计之间的区别并不重要，我们只想确定进程的总体统计。因此，为了方便，linux 暴露了 /proc/$pid/smaps_rollup 接口（之前在第 14.2 节中引用过）：

```text
556cf266e000-7ffe32dee000 ---p 00000000 00:00 0                          [
rollup]
Rss:               19916 kB
```

![Vector illustrations or tables on PDF page 1279](../images/page-1279-vector-snapshot.png)

<!-- page: 1280 -->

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
Listing 14-30: Example /proc/$pid/smaps_rollup output
```

这聚合了进程中所有 /proc/$pid/smaps 的值，但不包括在 show_smap() 中确定的字段（即 KernelPageSize、MMUPageSize、THPeligible 和 ProtectionKey）。此外，它还添加了三个额外的值 – Pss_Anon、Pss_File 和 Pss_Shmem。输出由 show_smaps_rollup() 生成。

Pss_Anon 值表示匿名内存的比例集大小（Proportional Set Size, PSS）。这包括普通的匿名内存（其值等同于 RSS 值），以及通过 MAP_PRIVATE 映射但尚未写入的文件后备内存（file-backed memory）。后者因此被视为匿名内存，但映射了共享的页缓存数据，并按映射次数进行缩放。

Pss_File 值表示使用 MAP_SHARED 映射的非 shmem（如 tmpfs 等 RAM 后备内存）文件后备内存的聚合 PSS。

最后，Pss_Shmem 表示使用 MAP_SHARED 映射的 shmem 文件后备内存的聚合 PSS。Pss_Anon、Pss_File 和 Pss_Shmem 的总和等于 Pss。

### 14.5.3 快速浏览：页表内省

使用 /proc/$pid/pagemap、/proc/kpageflags 和 /proc/kpagecount 接口，可以确定关于虚拟内存映射的页表项的大量数据。这在 pagemap 中有文档说明。

如果我们使用虚拟页偏移量（virtual page offset）在 pagemap 中进行偏移，然后可以使用该条目的内容（如果存在，将包含页框号（page frame number, PFN））从 kpagecount 和 kpageflags 中获取数据。

让我们检查一个与这些接口交互的程序：-

<!-- page: 1281 -->

```text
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

Listing 14-31: Example page table introspection (header)

### 我们首先根据 /proc/$pid/pagemap 字段中文档化的值建立一些常量，并实现一个简单的函数用于从

<!-- page: 1282 -->

### 文件中的特定偏移量读取 64 位值，我们将对每个接口重复使用此函数。

```text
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

Listing 14-32: Example page table introspection (interface readers)

### 在这里，我们利用 read_u64() 辅助函数从指定位置读取每个接口的数据。

### 在此之后，我们实现函数来读取这些值并描述获取的数据：-

```text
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

```text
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

```text
129
130          describe_kpageflags(pfn);
131
132          printf("\n");
133  }
```

Listing 14-33: Example page table introspection (describers)

我们观察到，如果页不存在，则它可能被交换（swapped），如果未被交换，则它根本不存在，然后提取各种标志并利用在 include/uapi/linux/kernel-page-flags.h 中声明的标志（注意 include/linux/kernel-page-flags.h 中还有额外的、不太稳定的标志）来获取 struct page 特定的标志。

这些标志有时直接是页标志，有时是根据与该页相关的数据确定的伪标志。这些标志值以 KPF_ 为前缀，并在 fs/proc/page.c 中指定。

### 最后，考察一个示例程序，该程序先映射匿名内存，然后映射文件，再向文件写入数据，并在每个阶段观察输出：-

```text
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

```text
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

清单 14-34：页表检查示例（主）

## 14.6 内存可调参数

有许多虚拟内存可调参数，位于 /proc/sys/vm 中，或者可以通过 sysctl 命令行接口访问，指定方式为 vm.<可调参数名称>。

关于这些内容的 procfs 文档非常详尽（另请参阅 sysctl 内核文档），因此我们将详细考察其中的一个核心子集：

- admin_reserve_kbytes – sysctl_admin_reserve_kbytes – 在 OVERCOMMIT_NEVER 模式下，应为管理员（即拥有 CAP_SYS_ADMIN 能力的用户）保留的内存量。此值默认为 8 MiB 与初始空闲页数的 1/32rd 中的较小者，且永远不能超过 8 MiB，该值由 init_admin_reserve() 确定。此检查在 __vm_enough_memory() 中进行，如果用户不具备系统管理权限，则从允许的分配大小中减去此值。在其他过度提交模式下，此设置没有影响。有关过度提交模式的更多详细信息，请参阅第 4.1 节。

- user_reserve_kbytes – 与 sysctl_admin_reserve_kbytes 可调参数类似，该参数旨在定制系统在 OVERCOMMIT_NEVER 过度提交模式下的行为（有关内核中过度提交机制的详细分析，请参阅第 4.1 节）。该值指定了需要预留的内存量，以防止任何单个用户导致系统完全停滞。该值由 sysctl_user_reserve_kbytes 全局变量指定，并在 init_user_reserve() 中初始设置，将其设为以下两者中的最小值

# 1 32rd 初始空闲页或 128 MiB。

```text
• compact_memory, compact_unevictable_allowed, compaction_proactiveness
– The first, when written to, triggers the sysctl_compaction_handler()
```

<!-- page: 1286 -->

该函数以及后两个可调参数的状态分别存储在 sysctl_compact_unevictable_allowed 和 sysctl_compaction_proactiveness 中。向 compact_memory 写入将立即触发内存整理，调用 compact_nodes() 以整理系统中所有在线节点的内存。compact_unevictable_allowed 可调参数决定是否可以整理不可驱逐的内存，对于非实时内核，默认允许。compaction_proactiveness 可调参数决定 kcompactd 内核线程运行时主动整理内存的积极程度。该值以百分比表示，默认为 20%。该值通过 should_proactive_compact_node() 影响内存整理。如果将其设置为 0%，则完全不会发生内存整理。有关该值如何影响内存整理的详细说明，请参见第 ?? 节——总体而言，该值越高，

内核在页整理方面越主动。当 compaction_proactiveness 可调参数被修改时，compaction_proactiveness_sysctl_handler() 会被调用，从而唤醒每个节点上的 kcompactd 内核进程以应用该更改。有关页整理整体的详细讨论，请参阅页整理章节。

- dirty_background_bytes/dirty_background_ratio、dirty_bytes/dirty_ratio – 这些值决定了回写的行为（有关回写的详细讨论见第 ?? 节），即修改后的数据在何时被写回磁盘。每个参数的字节数和比例版本互斥——当其中一个被设置时，另一个会被清零。默认情况下，字节数变体为零，使用比例值。这些可调参数的后台版本决定了每 NUMA 节点后台回写进程何时开始运行，将数据写回磁盘。如果指定了字节数，它表示可以写回磁盘的脏数据字节数。如果指定了比例，该值表示脏内存占可脏化内存的百分比，即可被弄脏的内存（包括现有的文件页和空闲页，在 global_dirtyable_memory() 中计算）。The

非后台值决定了在写入干净页时，写入进程开始休眠的阈值点，直到执行了足够的回写操作为止。同样，请参阅第 ?? 节，其中详细讨论了后台回写和引发休眠的回写的回写算法。脏页的数量等于 NR_FILE_DIRTY 统计值（在 global_node_page_state() 中使用），即 /proc/zoneinfo 中显示的 nr_dirty 值，或者在整个系统中，/proc/meminfo. 中显示的 Dirty 值。dirty_background_bytes 的状态存储在全局值 dirty_background_bytes 中，dirty_background_ratio 存储在 dirty_background_ratio 中，

<!-- page: 1287 -->

```text
dirty_bytes is stored in vm_dirty_bytes and dirty_ratio is stored in
vm_dirty_ratio.
Each of these values, when modified, are processed by the
dirty_background_bytes_handler(), dirty_background_ratio_handler(),
dirty_bytes_handler() and dirty_ratio_handler() functions respectively.
```

- dirty_expire_centisecs、dirty_writeback_centisecs – 虽然上述脏页可调参数决定了开始回写的内存条件，但它们并未决定回写开始的具体时间。如果在页面被修改后立即开始回写脏页，那将相当愚蠢，因为用户通常在完成工作之前会对同一页面进行多次修改。同样，如果内核必须等到脏页多到必须发生回写（以避免大量数据丢失）的程度才开始将数据写回磁盘，那也同样是荒谬的。因此，我们在考虑将脏页纳入周期性回写之前会添加一些延迟（dirty_expire_centisecs），并每隔一段时间唤醒回写内核线程，以检查哪些数据需要回写（dirty_writeback_centisecs）。请注意，当脏页计数较高时，较新的脏页仍可能被考虑进行回写。这两个值均以厘秒（centiseconds）表示，即百分之一秒，因此 100 厘秒相当于 1 秒，而 1 厘秒相当于 0.01 秒。dirty_expire_centisecs 的默认值为 30,000（即 30 秒），dirty_writeback_centisecs 的默认值为 5,000（即 5 秒）。dirty_expire_centisecs 存储在全局变量 dirty_expire_interval 中，dirty_writeback_centisecs 存储在全局变量 dirty_writeback_interval 中，当后者发生变化时会触发 dirty_writeback_centisecs_handler()。有关 Linux 回写算法的详细探讨，请参见第 ?? 节。

- drop_caches – 此接口允许用户丢弃页缓存和 slab 分配器页。在常规操作中，这样做没有正当理由，但在测试文件存在或不存在内存缓存时的性能时，这样做可能很有用。向此接口输出 1 会丢弃页缓存中的所有条目，输出 2 会丢弃可回收的 slab 页，输出 3 则同时执行这两项操作。在这些值上加上 4（即设置位 2）将导致该操作仅向内核日志输出一次。请注意，在任何阶段，这都不会丢弃已变脏数据的缓存，因此不会导致数据丢失；但同样，当用于性能测试目的时，必须确保脏页已回写到磁盘，否则这些脏页将保留在页缓存中。我们将在第 9.9.4 节中详细研究此接口及其在内核中的工作原理。调用此操作的主要函数是 drop_caches_sysctl_handler()。

<!-- page: 1288 -->

- lowmem_reserve_ratio – 确定每个内存区针对落入下方内存区的分配请求的低内存保留量，表示为上方本可用于服务该分配的内存区的内存分数。这是一个相当棘手的话题，因此请参阅第 2.4.1 节，以获取关于此功能如何工作以及该可调参数如何与之交互的详细描述。

- max_map_count – 确定进程在任何时刻可能映射的 VMA 的最大数量。该值由 sysctl_max_map_count 全局值指定，默认值为 DEFAULT_MAX_MAP_COUNT，等于 65,536 减去 MAPCOUNT_ELF_CORE_MARGIN。此限制的存在是因为 ELF 文件格式在核心转储（coredumps）中为每个 VMA 创建一个节（section），而节的数量存储为无符号短整型（即 16 位值）。此外，还会添加一些信息性节，因此需要额外的余量。该值与 struct mm_struct->map_count 进行比较，后者跟踪进程地址空间中已映射的 VMA 数量。此检查在内核中的多个位置执行，最显著的位置是 do_mmap()。

- min_free_kbytes – 指定系统在任何时刻必须维持的最小空闲内存量，该值用于计算内存区的最小水位线。这一点很重要，因为始终维持一定的内存至关重要，否则内核或关键用户态进程可能无法正确运行，从而导致系统挂起或变得无用。默认值由 calculate_min_free_kbytes() 确定，该函数尝试根据可用系统内存设置此值，计算得出该值等于 4√p，其中 p 是每个内存区超出高水位线的内存量（以千字节为单位）。在我的机器上，这得出 67,584 KiB 的值。每个内存区的最小水位线是通过将此值与该内存区管理的总内存比例进行缩放来确定的。这存储在 min_free_kbytes 全局值中。当该可调参数更改时，它会触发 min_free_kbytes_sysctl_handler()，进而触发 setup_per_zone_wmarks() 以更新水位线。

- mmap_min_addr – 这指定了进程中可以被映射的最小地址。这一点很重要，因为例如，如果允许在虚拟地址零处进行分配，那么空指针处理将变得有问题。该值存储在 mmap_min_addr 中，然而当输入时，它被保留在 dac_mmap_min_addr 中。如果设置了 CONFIG_LSM_MMAP_MIN_ADDR 值，那么这将为此处可以指定的值设置一个硬性下限。更新在 update_mmap_min_addr() 中执行，该函数由 mmap_min_addr_handler() 调用。在我的 64 位 x86-64 系统上，这默认为 64 KiB。

<!-- page: 1289 -->

仅当用户拥有 CAP_SYS_RAWIO 权限时，才允许进行更新。

- oom_dump_tasks, oom_kill_allocating_task – 如果 oom_dump_tasks 可调参数设置为非零值，则在调用 OOM 杀手时，所有任务都会被转储；否则，此输出将被抑制（对于真正庞大的系统可能很有用）。默认值为 1。如果指定了 oom_kill_allocating_task，则导致触发 OOM 杀手的那个分配的任务将被杀死，而不是被判定为消耗内存最多的那个任务。这通常不是一个好主意，因为恰好触发 OOM 的任务很可能并不是导致 OOM 的元凶，而只是一个无辜的旁观者。当然，此参数的默认值为 0。

- overcommit_memory, overcommit_kbytes/overcommit_ratio – 在 overcommit_memory 中指定过度提交（overcommit）模式，其中 0 表示 OVERCOMMIT_GUESS，1 表示 OVERCOMMIT_ALWAYS，2 表示 OVERCOMMIT_NEVER。在默认的 OVERCOMMIT_GUESS 模式下，只要分配不超过已安装的 RAM 和交换空间的总量，就允许分配（指定 MAP_NORESERVE 甚至绕过此检查）。在 OVERCOMMIT_ALWAYS 模式下，没有任何检查，允许映射任何有效范围；而在 OVERCOMMIT_NEVER 模式下，会跟踪可问责的已提交内存（accountable committed memory）并将其与限制值进行比较。限制值由总交换空间加上 overcommit_bytes 的内存或所有已安装 RAM 的 overcommit_ratio 决定，后者以百分比表示（默认为 50%）。可以在 /proc/meminfo 下的 CommitLimit 中观察该限制值，并在 Committed_AS 中查看总已提交计数。有关过度提交的详细讨论，请参见第 4.1 节。这些值存储在全局变量 sysctl_overcommit_memory、sysctl_overcommit_kbytes 和 sysctl_overcommit_ratio 中。

- page-cluster – 确定一次从交换空间中检索的页数，以交换空间内的连续页为单位进行衡量。实际值指定了一个页阶（page order），即基础页的 2 的幂次数量，对于拥有除极少量内存以外任何内存量的机器，默认值为 3。此值存储在全局变量 page_cluster 中。

- panic_on_oom – 如果设置为 0，则 OOM 杀手执行其常规工作，即杀死最严重的内存占用者（有关其工作原理的详细信息，请参见 OOM 杀手章节）。如果设置为 1，则当系统内存耗尽时引发恐慌（panic），或者如果受内存策略或 cgroup 因素约束（两者均超出本书范围），则照常处理。最后，如果设置为 2，Linux 在内存不足条件下总是引发恐慌。当然，此值的默认值为 0。此值存储在全局变量 sysctl_panic_on_oom 中。

- percpu_pagelist_high_fraction – 这确定了每个内存区中有多少比例的页可以存储在每 CPU 页（Per-CPU-Pages，或简称 PCP）中，PCP 是在每个 CPU 上维护的缓存，旨在防止需要

<!-- page: 1290 -->

释放和分配页（有关此机制工作原理的更多细节，请参见第 2.7.3 节）。该值本身指定了每个内存区中页数的分母，这将决定每个 PCP 的高值，即驻留在其中的最大页数。如果设置为零（这是其默认值），内核将基于该内存区的水位线和系统中的 CPU 数量，通过启发式方法确定此值。否则，如果指定了该值，则此值简单地用可调参数中指定的分母去除内存区管理的页数，然后再除以 CPU 数量。这存储在全局变量 percpu_pagelist_high_fraction 中。PCP 的高计数计算由 zone_highsize() 确定。当值被更改时，会调用 percpu_pagelist_high_fraction_sysctl_handler() 函数，该函数执行健全性检查，并确保该值不会导致不当的不平衡。

- stat_interval/stat_refresh – 为了避免更新节点和内存区统计信息时需要获取锁从而对性能造成影响，虚拟内存统计信息被存储在每 CPU缓存中。随后，这些统计信息会定期刷新回全局状态。stat_interval 可调参数指定了这个间隔，以秒为单位表示。可以通过向 stat_refresh 写入来手动触发统计信息刷新。stat_interval 可调参数的值存储在全局变量 sysctl_stat_interval 中，并转换为内核 jiffies（内核内部的时间度量单位）。调用手动统计信息刷新会导致调用 vmstat_refresh()。

- swappiness – 该值以相当启发式的方式表达了在内存回收过程中，将内存交换（swap）出去与从页缓存中丢弃页之间的相对成本。该值的范围从 0 到 200，较低的值表示交换成本更高，较高的值表示成本较低，其中 100 表示两者的性能成本相等。这是一个真正意义上的可调参数，因为它相当需要经验性地确定一个值。默认情况下，该值被设置为 60，合理地表明交换进/出的成本远高于丢弃对页缓存的引用。该值存储在全局变量 vm_swappiness 中。它在内存回收期间由 get_scan_count() 使用，以决定如何在两者之间做出选择。有关此参数如何影响算法的详细分析，请参阅关于内存回收的章节。

- watermark_boost_factor, watermark_scale_factor – 当页块（pageblock）中混合了不同的迁移类型时，这可能会导致碎片化（有关迁移类型的详细解释，请参阅第 2.5 节）。为了抵消这种影响，当发生这种混合时，可以对内存区中的水位线应用一个提升因子。

<!-- page: 1291 -->

提升因子确定提升量为该内存区高水位线的倍数，该倍数乘以 10,000，默认值为 15,000（意味着默认提升量为内存区高水位线的 1.5 倍）。watermark_scale_factor 确定每个内存区中水位线之间的距离，该距离由 __setup_per_zone_wmarks() 确定，并乘以 10,000。默认值为 10，这意味着最小、低和高水位线之间的距离为节点中可用内存的 0.1%。允许的最大值为 3,000，即可用内存的 30%。watermark_boost_factor 可调参数的状态存储在全局变量 watermark_boost_factor 中，而 watermark_scale_factor 存储在全局变量 watermark_scale_factor 中。提升操作在 boost_watermark() 中应用。有关节点、内存区和水位线的更多细节，请参阅第 2.4 节。

- zone_reclaim_mode – 此可调参数确定当内存区降至分配所需的水位线水平以下时，是否尝试进行内存回收，而不是默认简单地尝试下一个可用的内存区。此可调参数还决定了在这种情况下如何进行内存回收。有趣的是，存储此值的全局变量名为 node_reclaim_mode，它可以设置为可组合的标志：RECLAIM_ZONE (1) 用于在内存区内存耗尽时尝试回收，RECLAIM_WRITE (2) 用于在回收期间写出脏页，以及 RECLAIM_UNMAP (4) 用于在回收期间解除映射，即交换出页。对此可调参数的检查在 get_page_from_freelist() 中执行，其中 node_reclaim_enabled() 确定是否启用了此功能。

## 14.7 共享内存

虚拟内存的使用意味着 Linux 可以同时从多个进程映射相同的物理内存。这可以用于在进程之间显式共享内存，通常用作进程间通信（IPC）的一种高效手段。

内存可以通过多种不同的方式共享，它们从根本上以相同的方式工作——每个进程同时获得访问权限的文件后备映射（通常是 shmem 映射，即 RAM 后备，有关更多细节，请参阅第 ?? 节）。

共享内存可用于进程间通信（IPC），但需要注意的是，仅仅在两个进程之间映射相同的内存并不足以建立可用的 IPC——共享进程之间仍然需要通过某种方式进行同步。

### 14.7.1 System V 共享内存

System V 共享内存接口是 Linux 中现存最古老的共享内存接口，它围绕该机制提供了大量工具，以允许构建健壮的 IPC。

<!-- page: 1292 -->

### 考察一个简单的服务器/客户端架构，它仅建立共享内存映射并对每次写入进行处理：-

```text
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

Listing 14-35: System V 共享内存服务器示例

使用 shmget() 建立一个键（key），指定 IPC_CREAT 以创建一个新的共享内存“段”。指定 IPC_CREAT 表示应该创建该段，而不仅仅是访问它。该区域的权限设置方式与由 chmod() 指定的权限相同。

<!-- page: 1293 -->

然后通过 shmat() 获取指向该区域的指针，该函数将其附加到进程，即将其映射到进程中。第二个参数指定所需的地址，或者如此处所示，指定 NULL 表示映射在哪个地址并不重要，最后一个参数指定标志，这里我们不需要任何标志。

### 至此，我们已经创建了一个共享内存映射，客户端可以通过指定相同的键来访问它：

```text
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

Listing 14-36: System V 共享内存客户端示例

这基本上反映了服务端的行为，只是没有指定 IPC_CREAT，以表明我们并非在创建共享内存段，而仅仅是访问它。

<!-- page: 1294 -->

请注意，这只是对该机制工作原理的简要概述。在生产版本中，利用该接口暴露的信号量（semaphores）和其他机制来同步对共享数据的访问是合理的做法。

这种方法高度抽象了底层机制，然而总体方法与任何其他共享内存方法相同，即建立一个共享文件，多个进程通过映射该文件来访问共享内存。

在内核中，这具体通过系统调用 shmget() 实现，该调用最终会调用 newseg()，后者使用 shmem_kernel_file_setup() 生成一个未链接的 tmpfs 文件（即存在于 tmpfs 中但在任何目录中没有文件条目的文件），该文件充当共享文件。

### 14.7.2 POSIX 共享内存

POSIX 共享内存是 Linux 中一种更新的内存共享方式，旨在作为 System V 方法的继任者。同样，除了简单地在进程间共享内存外，还提供了许多作为 IPC 机制使用共享内存所需的构建块。

这类似于 System V 接口，只是利用一个文件描述符，该描述符被 mmap() 到共享进程中，并且在 /dev/shm/<name> 处建立一个 shmem（即 RAM 支持的）文件，其中 name 在 shm_open() 中指定：

```text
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

```text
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

Listing 14-37: POSIX 共享内存服务端示例

请注意，与 System V 共享内存类似，我们必须指定该函数创建文件，只是我们使用 open() 中使用的通用 O_CREAT 来指示如果文件尚不存在则应创建它。文件的权限在最后一个参数中指定。

共享文件的大小通过 ftruncate() 设置，然后可以用作共享内存映射。共享文件将保留在 /dev/shm 目录中，直到通过 shm_unlink() 将其移除。

### 查看客户端：

```text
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

```text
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

Listing 14-38: POSIX 共享内存客户端示例

这基本上镜像了服务端，只是没有指定 O_CREAT。总体而言，这种实现对文件系统的抽象程度较低，更明显地是建立一个文件，该文件简单地由共享内存的进程通过 mmap() 进行映射。

该实现依赖于 /dev/shm 被映射为 tmpfs 文件系统，这是标准要求。

### 14.7.3 跨 fork 进程的匿名共享内存

当一个进程 fork 出一个子进程时，子进程以写时复制的方式获得对父进程所映射内存的访问权限，这意味着默认情况下没有内存是共享的。

然而，通过使用 mmap() 进行匿名共享映射，可以在父进程和子进程之间轻松共享内存：

```text
1  #include <stdio.h>
2  #include <stdlib.h>
```

<!-- page: 1297 -->

```text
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

```text
50
51          return EXIT_SUCCESS;
52  }
```

清单 14-39：跨 fork 的匿名共享映射示例

在这里，我们使用 MAP_ANON 和 MAP_SHARED 的组合建立了一个共享的匿名映射。请注意，在底层，这实际上创建了一个未链接的 tmpfs 文件（即存在于 tmpfs 中但在文件系统里没有条目的文件，更多细节参见第 5.0.2 节）。

因此，当我们 fork 时，这个指针在父进程和子进程之间是共享的。此示例代码遍历字母，并在父进程和子进程中同时输出，以证明内存确实是共享的。

### 14.7.4 通过 memfd 共享内存

在进程间共享内存的另一种方法是生成一个 memfd，它生成一个未链接的共享 tmpfs 文件，非常类似于上面展示的共享匿名 mmap() 和 System V 共享内存方法，但允许对该文件描述符执行进一步的特殊操作。

检查这种方法的简单服务器：

```text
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

```text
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

清单 14-40：memfd 共享映射服务器示例

这通过 memfd_create() 建立一个文件描述符，指定 MFD_ALLOW_SEALING 以允许对该文件描述符进行密封（sealing），从而限制可以在其上执行的操作。

然后，我们通过 ftruncate() 建立基于 RAM 的共享内存文件的大小，接着使用 fcntl() 指定 F_SEAL_GROW（这是一种禁止共享文件尺寸增长的密封）和 F_SEAL_SEAL（禁止客户端进一步调整密封）。

最后，我们可以 mmap() 该文件描述符，并输出该文件描述符条目在进程 procfs fd 目录中的位置。这是一个为了说明目的而简化的示例，在实际中，你会使用另一种 IPC 方法（如 UNIX 套接字）来传输文件描述符。

<!-- page: 1300 -->

### 最后，我们可以将此路径传递给客户端：

```text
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

清单 14-41：示例 memfd 共享映射客户端

这简单地映射了文件描述符，并像访问任何文件一样访问它，修改映射中的数据，以便我们可以观察到服务器和客户端都在更新数据。
