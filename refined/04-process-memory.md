<!-- page: 224 -->

<!-- src: P0224-01..P0224-02; chapter number and spaced heading combined -->
# 第 4 章 进程内存

<!-- src: P0224-03 -->
我们已经考察了内核如何管理物理内存，以及如何映射虚拟内存。这为探索 Linux 内存管理器中或许最重要的领域——进程内存——奠定了基础。进程借此分配、释放、映射和解除映射内存；更重要的是，用户态进程与内存交互的一切途径都在这里。

<!-- src: P0224-04 -->
内核存在的理由是为用户态提供抽象；换言之，就是为用户态进程提供抽象。因此，要深入理解整个内存管理，这些接口正是需要理解的关键。

<!-- src: P0224-05 -->
清单 4-1 展示了一个分配和释放系统内存的简单用户态程序。

<!-- src: P0224-06; exact source code, continues next page -->
```text
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>

int main(void)
{
```

<!-- page: 225 -->

<!-- src: P0225-01; exact source code continuation -->
```text
        char *ptr = mmap(NULL, 20000, PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);

        if (ptr == MAP_FAILED || munmap(ptr, 20000) != 0) {
                perror("mmap");
                return EXIT_FAILURE;
        }

        return EXIT_SUCCESS;
}
```

<!-- src: P0225-02 -->
清单 4-1：`mmap` 和 `munmap` 的简单用法。

<!-- src: P0225-03 -->
注意，这里使用 `mmap()` 而非 `malloc()`：后者使用用户态分配器，只偶尔与内核交互以获取内存；前者则直接将内存映射到用户态进程中，其后备内存可能是由内核的物理分配器分配的匿名页*。我们指定了 `MAP_PRIVATE` 和 `MAP_ANONYMOUS` 标志，因此预期得到匿名物理页。

<!-- src: P0225-04 -->
可以通过 `/proc/$pid/smaps`† 这一 procfs 接口观察虚拟内存布局。清单 4-4 展示了对清单 4-1 中 `mmap()` 调用之后的情况进行检查的结果；在这次运行中，该调用返回指针 `0x7ffff7fbf000`。

<!-- src: P0225-05; exact source output -->
```text
$ cat /proc/$PID/smaps

7ffff7fbf000-7ffff7fc4000 rw-p 00000000 00:00 0
Size:                 20 kB

Rss:                         0 kB
```

<!-- src: P0225-06 -->
清单 4-2：`mmap()` 映射 `0x7ffff7fbf000` 后的 `/proc/$PID/smaps` 输出。

<!-- src: P0225-07 -->
可以看到，包含该指针的内存区域确实存在，但这里有些奇怪：“RSS”是“Resident Set Size”（常驻集大小）的缩写，表示实际分配了多少内存，可它报告的是 0 字节，即什么也没有分配（注意，请求的 20,000 字节已经按页对齐到 20 KiB，也就是 20,480 字节）。这是怎么回事？

<!-- src: P0225-08 -->
答案分为两部分。首先，如果 `/proc/$pid/smaps` 所指的不是实际的页表和物理页，它究竟指什么？答案是虚拟内存区域（Virtual Memory Areas，VMA）：它们是共享某些特征（例如权限、标志等）的连续内存块，由 `struct vm_area_struct` 类型描述。

<!-- src: P0225-09; sentence continues on next physical page -->
其次，更重要的是，为什么从用户态的角度看内存已经分配，而从内核的角度看却既未分配也未映射？答案在于：发生硬件缺页异常时，内核可以决定如何处理。访问未映射内存，或执行页标志所禁止的操作时，都会触发缺页异常，

<!-- src: P0225-10; footnote * -->
*“匿名”页以物理内存而不是文件作为后备。

<!-- src: P0225-11; footnote † -->
†本书将在后面的章节详细讨论内存专用的 procfs 接口。

<!-- page: 226 -->

<!-- src: P0226-01; continuation of P0225-09 -->
例如写入标为只读的内存。关键在于，内核能够捕获并处理这些异常，在适当的情况下纠正问题并恢复进程运行。

<!-- src: P0226-02 -->
因此，可以把内存分配推迟到进程第一次试图访问它时。发生访问时会产生缺页异常；内核可以访问该进程的 `struct mm_struct` 对象（它描述进程的地址空间，并包含其全部 VMA），检查是否存在包含被访问地址的 VMA，然后分配物理后备内存以及所需的任何页表，使页表指向后备页，最后恢复进程运行。这项技术称为按需分页。

<!-- src: P0226-03 -->
内核大量依赖按需分页这一概念。另一个重要概念是写时复制（Copy-on-Write，CoW）：把一个可读写的内存映射建立为只读映射；写入时发生缺页异常，底层页便被复制，“写时复制”因此得名。

<!-- src: P0226-04 -->
它有助于加快进程派生：只需为父进程的内存建立 CoW 映射，就能避免复制任何底层内存；它在分配内存时也很有用。

<!-- src: P0226-05 -->
内核在早期就建立一个零页，也就是内容全部为零的页。映射私有内存时，内核可以直接把该内存以 CoW 方式映射到零页：读取它会得到零；写入它时则会复制零页，从而建立实际分配的内存。

<!-- src: P0226-06 -->
一个内存映射可以只映射底层物理内存，也可以映射底层文件。前者称为匿名内存后备映射，后者称为文件后备映射。

<!-- src: P0226-07 -->
如果匿名内存带有 `PG_swapbacked` 页簇标志，它就能够被“换出”：此时不再有页簇与该映射关联，数据会写入磁盘；发生缺页异常时再将其“换入”。有关内容将在交换内存一章进一步讨论。

<!-- src: P0226-08 -->
## 4.1 超量提交

<!-- src: P0226-09 -->
分配超过系统实际安装容量的内存（将真正的映射和分配推迟到访问时）称为超量提交（overcommit）。内核允许三种不同的超量提交模式，通过可调参数 `vm.overcommit_memory` 设置，并由内核在 `__vm_enough_memory()` 中检查：

<!-- src: P0226-10 -->
- **`OVERCOMMIT_GUESS`（0，默认）**：如果进程试图分配明显荒谬的内存量，即超过已安装 RAM 与交换空间容量之和，就拒绝该分配；否则允许。

<!-- src: P0226-11 -->
- **`OVERCOMMIT_ALWAYS`（1）**：完全不执行检查，允许一切分配。已知会进行巨大分配、但实际使用的内存大多稀疏的场景，可能适合采用这种模式。

<!-- src: P0226-12; item continues on next physical page -->
- **`OVERCOMMIT_NEVER`（2）**：尝试彻底避免超量提交。系统整体允许分配的虚拟内存量

<!-- page: 227 -->

<!-- src: P0227-01; continuation of P0226-12 -->
由 `vm_commit_limit()` 计算，并由 VM 可调参数 `vm.overcommit_kbytes` 或 `vm.overcommit_ratio` 指定。任何时刻允许的最大分配量，是可用交换空间总量加上 `vm.overcommit_kbytes`，或者加上全部非 hugetlb RAM 的 `vm.overcommit_ratio%`。可以在 `/proc/meminfo` 中以 `CommitLimit` 查看这一限制。注意，系统还会通过 `vm.admin_reserve_kbytes` 可调参数为 root 操作预留额外空间，并通过 `vm.user_reserve_kbytes` 为用户态进程预留空间，以保证始终能够执行系统恢复。

<!-- src: P0227-02 -->
这里有一个关键区别：在 `OVERCOMMIT_GUESS` 模式下，检查针对的是本次要分配的内存量；而在 `OVERCOMMIT_NEVER` 模式下，检查针对系统已提交内存的总量，即所有进程已经分配的虚拟内存量，尽管内核未必已为它们分配或映射物理内存。

<!-- src: P0227-03 -->
例如，调用 `mmap()` 或 `malloc()` 分配 1 GiB RAM，会使已提交内存增加 1 GiB，却未必使物理内存用量有任何增加。可以在 `/proc/meminfo` 中以 `Committed_AS` 观察这一数值；它存储在每 CPU 计数器 `vm_committed_as` 中。

<!-- src: P0227-04; note -->
**注意：**每 CPU 计数器是一种在多个 CPU 之间高效累积计数的机制，同时容许一定的小幅误差，其大小等于计数器的批量大小；详见 `lib/percpu_counter.c`。

<!-- src: P0227-05 -->
这里有一项重要的附带条件：以无法触发按需分页的方式分配的内存，例如 `PROT_NONE` 或 `PROT_READ`（未指定 `PROT_WRITE`），不会计入任何提交量，因为若写入这种内存，结果会是段错误。

<!-- src: P0227-06; note -->
**注意：**此外，设置了 `MAP_NORESERVE` 标志的 `mmap()` 内存不会计入提交量；不过，`OVERCOMMIT_NEVER` 模式不认可这一标志。因此，只有在 `OVERCOMMIT_GUESS` 模式下它才有实际意义，此时连 RAM 与交换空间总量这一基本检查都不会执行（hugetlb 映射是这一规则的例外，但不属于本次讨论范围）。

<!-- src: P0227-07; extracted as code, PDF shows ordinary prose -->
不过，以这种方式映射的内存仍会出现在 `/proc/$PID/status` 的 `VmSize` 和 `VmPeak` 统计值中。对此的检查由 `security_vm_enough_memory_mm()` 执行；它又会调用 `__vm_enough_memory()`，而它本身通常由 `accountable_mapping()` 或 `shmem_acct_size()` 调用。

<!-- src: P0227-08 -->
注意，任何一种模式都不会阻止按需分页，而它是 Linux 系统的重要组成部分。进程派生时，派生进程的内存通过写时复制（CoW）机制与子进程共享：复制的页被标为只读，但仍指向底层物理页；只有在子进程修改内存时，才需要单独为其分配内存。如果每次执行这一基本操作都必须实际复制内存，速度就会慢得多。

<!-- src: P0227-09 -->
我们在清单 4-1 的基础上加入对第一页的写入，如清单 4-3 所示。

<!-- src: P0227-10; exact source code, continues next page -->
```text
#include <stdio.h>
```

<!-- page: 228 -->

<!-- src: P0228-01; exact source code continuation -->
```text
#include <stdlib.h>
#include <sys/mman.h>

int main(void)
{
        char *ptr = mmap(NULL, 20000, PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);

         ptr[0] = 'x';

         if (ptr == MAP_FAILED || munmap(ptr, 20000) != 0) {
                 perror("mmap");
                 return EXIT_FAILURE;
         }

         return EXIT_SUCCESS;
}
```

<!-- src: P0228-02 -->
清单 4-3：`mmap` 后访问页，再调用 `munmap`。

<!-- src: P0228-03 -->
现在可以看到，内存的第一页已经分配；观察二进制接口 `/proc/$PID/pagemap` 也表明，它如预期那样被映射了，如清单 4-4 所示。

<!-- src: P0228-04; exact source output -->
```text
$ cat /proc/$PID/smaps

7ffff7fbf000-7ffff7fc4000 rw-p 00000000 00:00 0
Size:                 20 kB

Rss:                        4 kB
```

<!-- src: P0228-05 -->
清单 4-4：`mmap()` 并访问第一页后的 `/proc/$PID/smaps` 输出。

<!-- src: P0228-06 -->
回顾一下：每个进程都有一个描述其地址空间的 `struct mm_struct` 对象，其中包含一组 `struct vm_area_struct` 对象，用于描述各个独立的虚拟内存分配区域（称为 VMA）。在虚拟地址空间分配内存，并不一定会分配物理内存或将其映射到该空间；这两项工作可以通过称为按需分页的过程，推迟到访问发生并引发缺页异常时。

<!-- src: P0228-07 -->
下面进一步考察这些概念。不过，先退一步，从整体上看用户态内存分配，如图 4-1 所示。

<!-- page: 229 -->

<!-- src: P0229-01 -->
## 4.2 从宏观角度看用户态内存

<!-- src: P0229-02; diagram labels and relationships preserved in original snapshot -->
图中展示两个 `mm_struct`；每个对象关联多个 VMA。VMA 经 `avc`／`anon_vma` 或经 `file`／`address_space` 关联底层页簇与数据，图中还画出 PTE、PMD、PUD、P4D、PGD 各级页表通向虚拟地址（VA）的关系。各对象之间的具体连线和重复实例见原页快照。

![PDF 第 229 页图 4-1 原页快照](../images/page-0229-vector-snapshot.png)

<!-- src: P0229-03 -->
**图 4-1：用户态内存分配概览**

<!-- src: P0229-04 -->
注意，图中的记号具有以下含义：

<!-- src: P0229-05 -->
- `A` 与 `B` 之间的链表记号表示：`B` 是 `A` 中声明的链表的一个成员。

<!-- src: P0229-06 -->
- `A` 与 `B` 之间的树形记号表示：`B` 是以 `A` 为根的红黑树中的一个节点。

<!-- src: P0229-07 -->
### 4.2.1 描述用户态内存

<!-- src: P0229-08 -->
这张图初看可能有些令人眼花缭乱，下面依次考察其中的每个元素：

<!-- page: 230 -->

<!-- src: P0230-01 -->
**`struct mm_struct`**：这是描述进程整个地址空间的核心数据结构；尤其重要的是，它包含虚拟内存区域（VMA）的链表和区间树*，这些 VMA 描述用户态内存的每一个有效范围。见 4.3 节。

<!-- src: P0230-02 -->
**`struct vm_area_struct`（VMA）**：这是整个内存管理子系统中最重要的数据结构之一，用于描述有效的用户态虚拟内存范围及其属性。访问 VMA 所描述范围内的内存是有效的，访问该范围外的内存则无效。见 4.4 节。

<!-- src: P0230-03 -->
**`struct anon_vma_chain`**：虚拟内存始终处于变化之中：VMA 经常被拆分和扩展，进程会派生并以 CoW 方式映射父进程的页簇；在这一切过程中，我们仍必须跟踪页簇属于哪些 VMA，反之亦然。

<!-- src: P0230-04; continuation of struct anon_vma_chain item -->
因此，VMA 与底层页簇之间存在多对多映射。鉴于每一块匿名（即非文件后备）内存都由一个 `anon_vma` 描述，需要有一个对象将这些内存与 VMA“粘合”起来；`anon_vma_chain` 对象正是这层粘合。第 7 章将详细讨论它。

<!-- src: P0230-05 -->
**`struct file`**：单个文件可以由多个不同的进程映射。

<!-- src: P0230-06; continuation of struct file item -->
进程打开文件时，会由一个 `file` 对象描述该已打开文件。对文件后备内存映射而言，它还有一个有用的作用：引用底层的 `address_space`，由后者描述为文件提供后备的页簇。

<!-- src: P0230-07; continuation of struct file item -->
因此，`file` 对象与 `anon_vma_chain` 对象相似：在文件页簇与 VMA 的多对多映射中，它也充当“粘合”层。不过，它涉及的复杂性较低，因为每个进程对每个已打开文件都恰有一个 `file` 对象，而且文件后备 VMA 不会像匿名 VMA 那样发生拆分和扩展。见 4.5 节。

<!-- src: P0230-08 -->
**`struct anon_vma`**：构成匿名内存映射的每个页簇，都需要能够追溯与自己关联的 VMA；它通过页簇的 `mapping` 字段做到这一点。这些页簇引用的对象就是 `anon_vma`，它把所有这样的页簇归在一起。该对象与 `anon_vma_chain` 一同构成从页簇到 VMA 的反向映射。第 7 章将详细讨论。

<!-- src: P0230-09 -->
**`struct address_space`**：它描述驻留在页缓存中的一个元素。页缓存是文件或其他“可缓存”对象（例如块设备缓冲区）在内存中的缓存表示。

<!-- src: P0230-10; continuation of struct address_space item -->
构成页缓存条目的页簇必须能够反向找到拥有它们的 VMA；这个对象为此提供“粘合”层。与 `anon_vma` 对象一样，这些页簇通过 `mapping` 字段引用其 `address_mapping`。见 4.5 节。

<!-- src: P0230-11; footnote * -->
*区间树是一种红黑树，设计用于高效定位区间中包含某个值的元素。

<!-- page: 231 -->

<!-- src: P0231-01 -->
**`struct folio`**：由物理分配器提供的元数据，描述单个基本内存页或由多个基本页组成的复合聚合体。见 2.2 节。

<!-- src: P0231-02 -->
**数据页**：这些是底层的物理内存基本页，包含虚拟映射和内核元数据结构所引用的实际数据。

<!-- src: P0231-03 -->
**页表（PGD 至 PTE）**：它们是稀疏数据结构，在 x86-64 上每个都占用一个基本内存页，用于建立虚拟地址到物理地址的映射。上一章详细考察了页表结构。

<!-- src: P0231-04 -->
**虚拟地址（VA）**：它们是程序员都熟悉的用户态内存地址，也是其余全部内存管理机制运作后的最终结果。

<!-- src: P0231-05 -->
本章剩余部分将相当详细地描述上面涉及的每一种进程内存专用元数据结构。

<!-- src: P0231-06 -->
## 4.3 进程地址空间

<!-- src: P0231-07 -->
每个进程的内存状态都存放在 `struct mm_struct` 对象中。这些对象包含内核描述用户态进程虚拟内存地址空间所需的全部信息，并由进程状态对象 `struct task_struct` 的 `mm` 字段引用。

<!-- src: P0231-08 -->
内核线程不需要用户空间映射，但每次调度内核线程时都冲刷 TLB 会很低效。因此，内核使用一种存在已久的技巧，称为惰性 TLB：把先前调度任务的 `struct mm_struct` 对象存入 `active_mm` 字段，而不是设为 `NULL` 的 `mm` 字段*。由于硬件中仍装载着该进程的页表映射和 PGD，必须增加引用计数，并标明我们依赖这一映射继续存在。调度器在 `context_switch()` 中执行这些操作，如清单 4-5 所示。

<!-- src: P0231-09; exact source code, continues next page -->
```text
5130 static __always_inline struct rq *
5131 context_switch(struct rq *rq, struct task_struct *prev,
5132                 struct task_struct *next, struct rq_flags *rf)
5133 {
...
5143           /*
5144           * kernel -> kernel   lazy + transfer active
5145           *   user -> kernel   lazy + mmgrab() active
5146            *
```

<!-- src: P0231-10; footnote * -->
*实际情况并非总是如此：内核线程还可以通过 `kthread_use_mm()` 完全“借用”一个 `struct mm_struct`；但大多数时候内核线程并不这样做。

<!-- page: 232 -->

<!-- src: P0232-01; exact source code continuation -->
```text
5147           * kernel ->   user   switch + mmdrop() active
5148           *   user ->   user   switch
5149            */
5150          if (!next->mm) {                                // to kernel
5151                  enter_lazy_tlb(prev->active_mm, next);
5152
5153                  next->active_mm = prev->active_mm;
5154                  if (prev->mm)                           // from user
5155                          mmgrab(prev->active_mm);
5156                    else
5157                          prev->active_mm = NULL;
5158          } else {                                        // to user
...
5170                  if (!prev->mm) {                        // from kernel
5171                          /* will mmdrop() in finish_task_switch(). */
5172                          rq->prev_mm = prev->active_mm;
5173                          prev->active_mm = NULL;
5174                    }
5175           }
...
5185          return finish_task_switch(prev);
5186 }
```

<!-- src: P0232-02 -->
清单 4-5：`kernel/sched/core.c` 中的 `context_switch()`。

<!-- src: P0232-03 -->
`struct mm_struct` 的引用计数保存在原子字段 `mm->mm_count` 中，由 `mmgrab()` 增加、`mmdrop()` 减少。标示惰性 TLB 状态的架构专用操作由 `enter_lazy_tlb()` 执行。

<!-- src: P0232-04 -->
不过，`mm_struct` 的核心用途是保存进程虚拟内存地址空间的状态：最基本的是指向 PGD 表的指针（在虚拟内存映射中相当于把物理地址指定为硬件映射根节点）、全部 VMA 的集合（稍后详述），以及重要的锁。

<!-- src: P0232-05 -->
由于这个数据结构包含大量字段，为了聚焦重点，我们只考察清单 4-6 所示的核心字段。

<!-- src: P0232-06; exact source code, continues next page -->
```text
486  struct mm_struct {
487          struct {
488                  struct vm_area_struct *mmap;            /* list of VMAs */
489                  struct rb_root mm_rb;
490                  u64 vmacache_seqnum;                   /* per-thread vmacache
*/
...
492                  unsigned long (*get_unmapped_area) (struct file *filp,
493                                  unsigned long addr, unsigned long len,
494                                  unsigned long pgoff, unsigned long flags);
...
496                  unsigned long mmap_base;        /* base of mmap area */
```

<!-- page: 233 -->

<!-- src: P0233-01; exact source code continuation -->
```text
...
503                  unsigned long task_size;        /* size of task vm space */
504                  unsigned long highest_vm_end;   /* highest vma end address */
505                  pgd_t * pgd;
...
517                    /**
518                   * @mm_users: The number of users including userspace.
519                     *
520                   * Use mmget()/mmget_not_zero()/mmput() to modify. When this
521                   * drops to 0 (i.e. when the task exits and there are no other
522                   * temporary reference holders), we also release a reference
on
523                   * @mm_count (which may then free the &struct mm_struct if
524                   * @mm_count also drops to 0).
525                     */
526                  atomic_t mm_users;
527
528                    /**
529                   * @mm_count: The number of references to &struct mm_struct
530                   * (@mm_users count as 1).
531                     *
532                   * Use mmgrab()/mmdrop() to modify. When this drops to 0, the
533                   * &struct mm_struct is freed.
534                     */
535                  atomic_t mm_count;
536
537  #ifdef CONFIG_MMU
538                  atomic_long_t pgtables_bytes;   /* PTE page table pages */
539  #endif
540                  int map_count;                  /* number of VMAs */
541
542                  spinlock_t page_table_lock; /* Protects page tables and some
543                                               * counters
544                                                    */
545                    /*
546                   * With some kernel config, the current mmap_lock's offset
547                   * inside 'mm_struct' is at 0x120, which is very optimal, as
548                   * its two hot fields 'count' and 'owner' sit in 2 different
549                   * cachelines,  and when mmap_lock is highly contended, both
550                   * of the 2 fields will be accessed frequently, current layout
551                   * will help to reduce cache bouncing.
552                     *
553                   * So please be careful with adding new fields before
554                   * mmap_lock, which can easily push the 2 fields into one
555                   * cacheline.
556                     */
557                  struct rw_semaphore mmap_lock;
```

<!-- page: 234 -->

<!-- src: P0234-01; exact source code continuation -->
```text
558
559                  struct list_head mmlist; /* List of maybe swapped mm's. These
560                                            * are globally strung together off
561                                            * init_mm.mmlist, and are protected
562                                            * by mmlist_lock
563                                                */
...
575                  unsigned long def_flags;
576
577                    /**
578                   * @write_protect_seq: Locked when any thread is write
579                   * protecting pages mapped by this mm to enforce a later COW,
580                   * for instance during page table copying for fork().
581                     */
582                  seqcount_t write_protect_seq;
...
603                  unsigned long flags; /* Must use atomic bitops to access */
...
610                    /*
611                   * "owner" points to a task that is regarded as the canonical
612                   * user/owner of this mm. All of the following must be true in
613                   * order for it to be changed:
614                     *
615                   * current == mm->owner
616                   * current->mm != mm
617                   * new_owner->mm == mm
618                   * new_owner->alloc_lock is held
619                     */
620                  struct task_struct __rcu *owner;
...
675          } __randomize_layout;
676
677           /*
678           * The mm_cpumask needs to be at the end of mm_struct, because it
679           * is dynamically sized based on nr_cpu_ids.
680            */
681          unsigned long cpu_bitmap[];
682  };
```

<!-- src: P0234-02 -->
清单 4-6：`include/linux/mm_types.h`：简化的 `struct mm_struct`。

<!-- src: P0234-03 -->
逐一考察各字段：

<!-- src: P0234-04 -->
- **`mmap`**：指向地址空间中的第一个 VMA。各 VMA 通过 `vm_area_struct->vm_prev`、`vm_next` 指针连成链表。一个 `mm_struct` 中的 VMA 按地址排序，因此这里指向的也是进程地址空间中地址最低的 VMA。

<!-- src: P0234-05 -->
- **`mm_rb`**：红黑树的根节点，用于在搜索操作中高效遍历 VMA。

<!-- page: 235 -->

<!-- src: P0235-01 -->
- **`vmacache_seqnum`**：用于跟踪当前 VMA 缓存是否有效的“序列号”。缓存按线程保存在 `struct task_struct->vmacache` 字段中；其有效性取决于缓存自身的序列号是否与这里的序列号匹配。VMA 缓存详见 4.4.5 节。

<!-- src: P0235-02 -->
- **`get_unmapped_area`**：在进程地址空间中寻找未映射内存的默认方法；文件后备映射没有指定 VMA 专用方法时，以及所有非共享匿名映射，都使用它。在 x86-64 上，该字段由 `arch_pick_mmap_layout()` 设置，通常设为 `arch_get_unmapped_area_topdown()`。4.4 节会进一步考察。

<!-- src: P0235-03 -->
- **`mmap_base`**：未指定固定地址时，执行 `mmap()` 分配所用的最低地址。它在 `setup_new_exec()` 中设置；后者会调用 `arch_pick_mmap_layout()`，在 x86-64 上又会调用 `arch_pick_mmap_base()`。这个值设在地址空间中相对较高的位置，以避开进程的数据段（它通过 `brk()` 系统调用扩展），同时又足够低，以避开从高地址分配、向下增长的栈。通常还会出于安全原因将其随机化。

<!-- src: P0235-04 -->
- **`task_size`**：进程可占用的最大虚拟内存大小。在 x86-64 上，四级页表时为 128 TiB（减去 4 KiB），五级页表时为 64 PiB（减去 4 KiB），即等于 `TASK_SIZE`。关于页表映射，详见虚拟内存一章。

<!-- src: P0235-05 -->
- **`highest_vm_end`**：地址空间内 VMA 结束地址的最大独占上界，即虚拟映射的“末端”。由 `__vma_link_rb()`、`__vma_adjust()` 和 `detach_vmas_to_be_unmapped()` 等函数更新。

<!-- src: P0235-06 -->
- **`pgd`**：地址空间最高层级页表——页全局目录（Page Global Directory，PGD）——的虚拟映射。所有页表操作都以它为基准。

<!-- src: P0235-07 -->
- **`mm_users`**：`mm_struct` 引用计数的说明见 4.3.1 节。

<!-- src: P0235-08 -->
- **`mm_count`**：`mm_struct` 引用计数的说明见 4.3.1 节。

<!-- src: P0235-09 -->
- **`pgtables_bytes`**：一个原子值，表示地址空间中的 PTE 页表占用的字节数。通过 `mm_pgtables_bytes()` 访问，通过 `mm_inc_nr_ptes()` 增加，通过 `mm_dec_nr_ptes()` 减少。例如，`pmd_install()` 会增加它，`free_pte_range()` 会减少它。

<!-- src: P0235-10; extracted as code, PDF shows list item -->
- **`map_count`**：`mm_struct` 所包含的 VMA 数量。`vma_link()`、`__insert_vm_struct()` 和 `dup_mmap()` 会增加这一计数；`__vma_adjust()` 和 `detach_vmas_to_be_unmapped()` 会减少它。

<!-- page: 236 -->

<!-- src: P0236-01 -->
- **`page_table_lock`**：两个最重要的用户空间内存锁之一。名义上，它保护没有细粒度锁的页表；实际上，它还保护多种其他机制。下文会更详细地讨论。

<!-- src: P0236-02 -->
- **`mmap_lock`**：另一个最重要的用户空间内存锁，实际上是一个读写信号量。下文有关该主题的部分会将它与 `page_table_lock` 一起详细讨论。

<!-- src: P0236-03 -->
- **`mmlist`**：一个 `struct list_head` 节点，用来维护 `mm_struct` 对象的链表。这些对象串接在 `init_mm->mmlist` 链表上，并受 `mmlist_lock` 保护。交换空间逻辑会使用它；交换空间一章将进一步讨论。

<!-- src: P0236-04 -->
- **`def_flags`**：指定应用到所有 VMA 的默认 VMA 标志。最显著的用途是 `mlock()` 功能：用户调用 `mlockall()` 并设置 `MCL_FUTURE` 标志，以锁定以后新分配的全部映射时，用它指定 `VM_LOCKED`（这一操作在 `apply_mlockall_flags()` 中执行；这一默认标志的具体用法见 8.2.1 节）。核心映射函数 `do_brk_flags()` 和 `do_mmap()` 会应用此标志。

<!-- src: P0236-05 -->
- **`write_protect_seq`**：保护页写保护操作所用的锁，例如写时复制（CoW）操作。`copy_page_range()` 在复制页表映射时使用它，GUP 则在 `lockless_pages_from_mm()` 的无锁路径中检查它。

<!-- src: P0236-06 -->
- **`flags`**：包含描述 `mm_struct` 属性的标志位图，见下文 4.3.5 节。

<!-- src: P0236-07 -->
- **`owner`**：指出哪个由 `struct task_struct` 表示的进程“拥有”这个虚拟地址空间。只有通过 `CONFIG_MEMCG` 启用内存 cgroup（memcg）时，该字段才可用。它由 `mm_init_owner()` 初始化（在 `mm_init()` 中设为某个进程），由 `mm_clear_owner()` 清除（用于 `copy_process()` 中的错误分支），并由 `mm_update_next_owner()` 指定给下一个所有者（在 `exec_mmap()` 中执行 `execve()` 时，以及在 `exit_mm()` 中退出时调用）。

<!-- src: P0236-08 -->
- **`cpu_bitmap`**：由 `mm_cpumask()` 使用，以提供一个 `cpumask_t` 类型的位图，指出这个 `mm_struct` 与哪些 CPU 关联。特别是，TLB 逻辑用它确定哪些核心确实需要针对该进程执行 TLB 缓存操作。

<!-- src: P0236-09 -->
### 4.3.1 `mm_struct` 引用计数

<!-- src: P0236-10 -->
如上所述，`struct mm_struct` 对象有两个引用计数：`mm_users` 和 `mm_count`。下面依次考察。

<!-- src: P0236-11 -->
#### 4.3.1.1 `mm_users`

<!-- src: P0236-12 -->
它由 `mmget()` 增加；如果需要谨慎处理用户数可能已经降到零的情况，则由 `mmget_not_zero()` 增加。由 `mmput()` 减少，也可以选择通过 `mmput_async()` 异步减少。

<!-- page: 237 -->

<!-- src: P0237-01 -->
它统计进程地址空间的用户态引用数。只要这个值非零，`mm_count` 也必定非零（即用户空间整体算作一个 `mm_count` 引用）。

<!-- src: P0237-02 -->
当这一引用计数降为零时，`__mmput()` 会拆除全部用户态专用元数据及所有用户态映射。关键是，内核映射和整个对象仍然存在；此时只会减少 `mm_count`，只有它也降为零时才会拆除整个对象（见下文）。

<!-- src: P0237-03 -->
其他增加这一引用计数的使用者包括派生的进程（通过依次调用 `copy_process()`、`copy_mm()` 和 `mmget()`），以及通过 `kernel_move_pages()` 在节点间移动页的 `move_pages()` 系统调用等许多使用者；它们往往经由 `get_task_mm()` 和 `access_process_vm()` 函数取得引用。

<!-- src: P0237-04 -->
#### 4.3.1.2 `mm_count`

<!-- src: P0237-05 -->
它由 `mmgrab()` 增加，由 `mmdrop()` 减少。

<!-- src: P0237-06 -->
它统计进程地址空间的内核引用数；其中尤其包括进程本身，即它的 `struct task_struct` 对象。

<!-- src: P0237-07 -->
进入惰性 TLB 模式时，这一引用计数会增加：例如，内核进程复用现有进程地址空间映射，而不换出其 PGD（换出会涉及代价高昂的 TLB 失效）；或者，进程退出等任务需要拆除内容，却还要暂时保留 `mm_struct`，例如在 `exit_mm()` 中。有关 TLB 的进一步内容见虚拟内存一章。任何非零的 `mm_users` 值都算作一个 `mm_count` 引用。

<!-- src: P0237-08 -->
如果这一引用计数降为零，就会调用 `__mmdrop()`；它会释放 `mm_struct` 的 PGD 和 `mm_struct` 本身，并执行其他收尾工作。此时全部用户态映射都已释放。

<!-- src: P0237-09 -->
### 4.3.2 初始进程地址空间

<!-- src: P0237-10 -->
每个处理器都有一个空闲任务：调度器在处理器没有其他工作可做时，就切换到它*。从表面上说，其他所有进程都由它派生。

<!-- src: P0237-11 -->
每个 CPU 的空闲任务的先祖在内核初始化的很早阶段创建，并静态声明为 `init_task`。其 `active_mm` 字段设为 `init_mm`，后者代表各空闲任务共享的 `mm_struct`。由于这是一个内核进程，按定义没有自己的独立 `mm_struct`，因此 `mm` 字段设为 `NULL`，如清单 4-7 所示。

<!-- src: P0237-12; footnote * -->
*这里交替使用“任务”和“进程”：表示进程的数据结构是 `struct task_struct`；从内核角度看，只要拥有独立的任务对象，就可定义为一个进程，而通常用语也会把同一实体称为进程。另外还可能产生混淆：内核把每个单独的线程都视作一个独立进程，用户态程序员却可能认为它们属于同一个进程；从内核角度看，它们是共享 `mm_struct` 对象的进程。

<!-- page: 238 -->

<!-- src: P0238-01; exact source code -->
```text
30  struct mm_struct init_mm = {
31          .mm_rb          = RB_ROOT,
32          .pgd            = swapper_pg_dir,
33          .mm_users       = ATOMIC_INIT(2),
34          .mm_count       = ATOMIC_INIT(1),
35          .write_protect_seq = SEQCNT_ZERO(init_mm.write_protect_seq),
36          MMAP_LOCK_INITIALIZER(init_mm)
37          .page_table_lock =  __SPIN_LOCK_UNLOCKED(init_mm.page_table_lock),
38          .arg_lock       =  __SPIN_LOCK_UNLOCKED(init_mm.arg_lock),
39          .mmlist         = LIST_HEAD_INIT(init_mm.mmlist),
40          .user_ns        = &init_user_ns,
41          .cpu_bitmap     = CPU_BITS_NONE,
42  #ifdef CONFIG_IOMMU_SVA
43          .pasid          = INVALID_IOASID,
44  #endif
45          INIT_MM_CONTEXT(init_mm)
46  };
```

<!-- src: P0238-02 -->
清单 4-7：`mm/init-mm.c` 中的 `init_mm`。

<!-- src: P0238-03 -->
注意，`mm_users` 字段初始化为 2。这保证任何无端的 `mmput()` 调用都不会试图拆除该对象。

<!-- src: P0238-04 -->
全局 `struct mm_struct` 对象 `init_mm` 有多种用途（下列举例并不穷尽）：

<!-- src: P0238-05 -->
- 如上所述，它是 CPU 空闲任务活动中的 `mm_struct`；还在 CPU 初始化期间使用，例如在 `cpu_init()` 中，它是指定给 CPU 的第一个活动 `mm_struct`，以及在 `finish_cpu()` 中使用；后者会在热插拔系统中的 CPU 离线等情形下调用。

<!-- src: P0238-06 -->
- 内核初始化期间，需要一个已建立的 PGD 来执行早期内存映射（例如在 `fill_p4d()` 中），还需要一个共享的 `page_table_lock`，用于同步各 CPU 的页表更新（例如在 `__kernel_physical_mapping_init()` 中）。

<!-- src: P0238-07 -->
- 它作为内核专用页表函数的 `mm_struct` 参数，例如 `pgd_offset_k()`（仅用它访问内核 PGD），以及 `__pte_alloc_kernel()`（用它获取内核 PTE 分配所需的 `page_table_lock`）。

<!-- src: P0238-08 -->
- 它是进程地址空间 `mm_struct` 对象链表的表头，该链表用于交换空间逻辑，保存在 `init_mm.mmlist` 字段中，并由 `try_to_unuse()`、`drain_mmlist()` 和 `try_to_unmap_one()` 等函数操作。

<!-- src: P0238-09 -->
- 在 x86-64 上，执行 `flush_tlb_func()` 冲刷 TLB 且启用惰性 TLB 时会使用它（这比最小冲刷的开销还低）；或者，`leave_mm()` 通过切换到 `init_mm` 来“离开”当前 `mm_struct`，以强制执行 TLB 冲刷，前提是 CPU 空闲任务按这种方式设置。该函数还由 x86-64 专用的 `use_temporary_mm()` 使用；后者供文本修改功能经由 `__text_poke()` 对运行中的内核进行补丁修改，例如通过 KGDB。

<!-- page: 239 -->

<!-- src: P0239-01 -->
- x86-64 的 `spurious_kernel_fault()` 处理“伪缺页异常”时也会使用它。出于效率考虑，可以暂时容许一个 TLB 条目保持陈旧状态，并在此处处理由此产生的异常。这里使用 `init_mm` 对象，只是为了取得内核专用的 PGD，以检查映射是否有效。

<!-- src: P0239-02 -->
它的主要用途，是在内核初始化早期提供一个内核进程地址空间，同时维护全局内核状态（即非用户态状态），例如 `mmlist` 对象的表头、内核 PGD、锁以及其他全局内存状态。

<!-- src: P0239-03 -->
`init_mm` 使用的 PGD 非常重要，因为它包含所有内核映射的顶层。这个 PGD 被指定为静态对象 `swapper_pg_dir`（在 x86-64 上，这是 `init_top_pgt` 的别名）。

<!-- src: P0239-04 -->
### 4.3.3 内核 PGD 的维护

<!-- src: P0239-05 -->
内核页表映射以 `swapper_pg_dir` 中定义、并赋给 `init_mm` 的 PGD 为根。

<!-- src: P0239-06 -->
无论运行于用户态还是内核态，用户态映射始终存在。在 x86-64 上，究竟有哪些内核映射存在，取决于是否启用一项重要的安全缓解措施——页表隔离（Page Table Isolation，PTI）。它是为应对“Meltdown”安全漏洞而实现的（详细讨论该漏洞不属于本书范围）。

<!-- src: P0239-07 -->
内核需要保留用户态映射，以执行系统调用等进程专用操作，从而与用户态内存交互，例如在内核与用户态之间复制内存；因此，这些映射必须在两者之间得到维护。

<!-- src: P0239-08 -->
#### 4.3.3.1 页表隔离

<!-- src: P0239-09 -->
未启用 PTI 缓解措施时，映射很简单：内核态和用户态都包含内核映射与用户态映射；内核映射的页标志使它们在用户态不可使用，并且内核映射的维护方式使上下文切换时无需冲刷 TLB（这些标志详见虚拟内存一章）。

<!-- src: P0239-10 -->
该功能通过 `CONFIG_PAGE_TABLE_ISOLATION` 提供；不过，即使设置了这一配置选项，只有 `X86_FEATURE_PTI` 标志也被设置时才会启用缓解措施，而后者仅在 CPU 易受 Meltdown 影响时启用，由 `pti_check_boottime_disable()` 检查。

<!-- src: P0239-11 -->
启用 PTI 时，PGD 会分配为 1 阶页簇，即 8 KiB，内含两张独立的 PGD 表：一张用于用户态，一张用于内核态。

<!-- src: P0239-12 -->
在内核态中，1 阶 PGD 的前 4 KiB 包含全部内核映射和用户态映射；不过，用户态映射被标为不可执行，以避免在用户态指定页表时出现任何错误。

<!-- src: P0239-13; sentence continues on next physical page -->
而在用户态中，1 阶 PGD 的后 4 KiB 只包含最低限度的内核映射，即允许

<!-- page: 240 -->

<!-- src: P0240-01; continuation of P0239-13 -->
切换到内核所必需的映射。采用 1 阶 PGD 页后，在两张表之间切换只需翻转一个位；`kernel_to_user_pgdp()` 和 `user_to_kernel_pgdp()` 正是这样做的。

<!-- src: P0240-02 -->
特别要注意，`struct mm_struct->pgd` 字段设为 1 阶 PGD 的内核部分，即较低地址的部分；用户态映射保存在相邻的基本页中。这意味着，在内核中首次切换到另一个进程地址空间时，内核映射仍会保留。

<!-- src: P0240-03 -->
需要更新用户态的某个 PGD 条目时，会调用 `pti_set_user_pgtbl()`；如果启用了 PTI 缓解措施，该函数会调用 `__pti_set_user_pgtbl()`。后者通过 `kernel_to_user_pgdp()` 更新 PGD 的用户态部分，并如前所述，在 PGD 的内核部分添加一个对应条目，同时禁止其执行。

<!-- src: P0240-04 -->
进程之间的切换最终由 `switch_mm_irqs_off()` 完成，通常是在通过 `context_switch()`（见清单 4-5）进行上下文切换时；其他代码路径也可通过 `switch_mm()` 或 `activate_mm()` 调用它。

<!-- src: P0240-05 -->
这些函数会改变 CPU 硬件当前使用的 PGD。在 x86-64 上，它由 `cr3` 控制寄存器指定，寄存器值由 `build_cr3()` 确定，并由 `load_new_mm_cr3()` 设置*。

<!-- src: P0240-06 -->
不过请注意，此时仍处于内核态，因为若接下来要切换至用户态，还必须先完成其他操作。因此，如上所述，这里使用指向内核 PGD 表的 `struct mm_struct->pgd` 字段，这部分逻辑基本保持不变。

<!-- src: P0240-07 -->
真正的变化发生在从系统调用或中断（包括调度器中断）返回的入口代码中，例如 `common_interrupt_return()` 和 `entry_SYSCALL_64()`。它们都调用 `SWITCH_TO_KERNEL_CR3()` 和 `SWITCH_TO_USER_CR3_STACK()` 汇编宏，在将 PGD 装入 `cr3` 前作相应调整。

<!-- src: P0240-08 -->
这里较详细地讨论 PTI 逻辑，是因为它使本来相当清晰的内核与用户态页表映射逻辑变得复杂；若没有这一缓解措施，两类映射只需存储在同一组页表中，并明确禁止用户态使用内核映射。

<!-- src: P0240-09 -->
#### 4.3.3.2 在进程间维护内核映射

<!-- src: P0240-10 -->
早期内核代码会更新 `swapper_pg_dir`，纳入直接映射、`vmalloc` 区域以及其他关键的全内核映射。因此，`init_mm` 中已经建立了相当大范围的内核内存地址；后续每个进程在派生和执行时都会从它复制这些映射，因而继承它们。

<!-- src: P0240-11 -->
考察创建新用户态进程时内核映射如何传播，需要考虑 Unix 系统的两种经典执行操作：`fork()` 和 `execve()`。

<!-- src: P0240-12; footnote * -->
*这里还有一些与 PCID 有关的额外逻辑，但不属于本书讨论范围。

<!-- page: 241 -->

<!-- src: P0241-01 -->
执行 `fork` 时，页表由 `copy_page_range()` 复制；调用链依次经过 `kernel_clone()`、`copy_process()`、`copy_mm()` 和 `dup_mm()`、`dup_mmap()`，最终调用该函数。它复制页表的全部内容，因此新进程既得到 PGD 中所有现存内核映射的副本，也得到全部现存用户态映射的副本。

<!-- src: P0241-02 -->
执行 `execve` 时，要么调用 `kernel_execve()`，要么由用户态调用某个 `exec_ve()` 变体，再由它调用 `do_execveat_common()`。这两条路径最终都会调用 `mm_alloc()`，由后者通过 `mm_init()` 初始化新分配的 `struct mm_struct` 对象。

<!-- src: P0241-03 -->
该函数通过 `mm_alloc_pgd()` 分配 PGD；后者最终调用架构专用的 `pgd_alloc()`。这里考察清单 4-8 所示的 x86-64 实现。

<!-- src: P0241-04; exact source code -->
```text
424  pgd_t *pgd_alloc(struct mm_struct *mm)
425  {
426          pgd_t *pgd;
...
430          pgd = _pgd_alloc();
431
432          if (pgd == NULL)
433                  goto out;
434
435          mm->pgd = pgd;
...
446           /*
447           * Make sure that pre-populating the pmds is atomic with
448           * respect to anything walking the pgd_list, so that they
449           * never see a partially populated pgd.
450            */
451          spin_lock(&pgd_lock);
452
453          pgd_ctor(mm, pgd);
...
457          spin_unlock(&pgd_lock);
458
459          return pgd;
...
467  out:
468          return NULL;
469  }
```

<!-- src: P0241-05 -->
清单 4-8：`arch/x86/mm/pgtable.c` 中的 `pgd_alloc()`。

<!-- src: P0241-06 -->
这里省略了预填充逻辑，因为它通常与现代系统无关。值得关注的是清单 4-9 所示的 `pgd_ctor()`。

<!-- src: P0241-07; exact source code, continues next page -->
```text
123  static void pgd_ctor(struct mm_struct *mm, pgd_t *pgd)
124  {
```

<!-- page: 242 -->

<!-- src: P0242-01; exact source code continuation -->
```text
125          /* If the pgd points to a shared pagetable level (either the
126             ptes in non-PAE, or shared PMD in PAE), then just copy the
127             references from swapper_pg_dir. */
128          if (CONFIG_PGTABLE_LEVELS == 2 ||
129              (CONFIG_PGTABLE_LEVELS == 3 && SHARED_KERNEL_PMD) ||
130              CONFIG_PGTABLE_LEVELS >= 4) {
131                  clone_pgd_range(pgd + KERNEL_PGD_BOUNDARY,
132                                  swapper_pg_dir + KERNEL_PGD_BOUNDARY,
133                                  KERNEL_PGD_PTRS);
134           }
135
136          /* list required to sync kernel mapping updates */
137          if (!SHARED_KERNEL_PMD) {
138                  pgd_set_mm(pgd, mm);
139                  pgd_list_add(pgd);
140           }
141  }
```

<!-- src: P0242-02 -->
清单 4-9：`arch/x86/mm/pgtable.c` 中的 `pgd_ctor()`。

<!-- src: P0242-03 -->
对于内核地址范围内的全部地址，这段代码直接从全局内核 PGD 对象 `swapper_pg_dir` 复制；内核地址范围由 `KERNEL_PGD_BOUNDARY`（给出内核地址范围中第一个 PGD 条目的索引）和 `KERNEL_PGD_PTRS`（表示内核映射条目的数量）定义。这项复制由清单 4-10 所示的 `clone_pgd_range()` 执行。

<!-- src: P0242-04; exact source code -->
```text
1232 /*
1233   * clone_pgd_range(pgd_t *dst, pgd_t *src, int count);
1234   *
1235   *  dst - pointer to pgd range anywhere on a pgd page
1236   *  src - ""
1237   *  count - the number of pgds to copy.
1238   *
1239   * dst and src can be on the same page, but the range must not overlap,
1240   * and must not cross a page boundary.
1241   */
1242 static inline void clone_pgd_range(pgd_t *dst, pgd_t *src, int count)
1243 {
1244          memcpy(dst, src, count * sizeof(pgd_t));
1245 #ifdef CONFIG_PAGE_TABLE_ISOLATION
1246          if (!static_cpu_has(X86_FEATURE_PTI))
1247                  return;
1248          /* Clone the user space pgd as well */
1249          memcpy(kernel_to_user_pgdp(dst), kernel_to_user_pgdp(src),
1250                 count * sizeof(pgd_t));
1251 #endif
1252 }
```

<!-- src: P0242-05 -->
清单 4-10：`arch/x86/include/asm/pgtable.h` 中的 `clone_pgd_range()`。

<!-- page: 243 -->

<!-- src: P0243-01 -->
这里的基本任务非常简单：把 `swapper_pg_dir` 中的一个 PGD 条目复制到目标 PGD。不过，PTI 带来了额外复杂性：如果 PTI 正在生效，还必须把初始 PGD 的用户态部分中最低限度的用户态内核映射复制到这个新 PGD。

<!-- src: P0243-02 -->
注意，`pgd_alloc()` 在整个操作期间持有全局 `pgd_lock`，它保护包含系统中全部 PGD 的 `pgd_list`，并允许通过 `pgd_list_add()` 把新 PGD 加入其中。

<!-- src: P0243-03 -->
在 x86-64 的早期初始化期间，这个链表由 `sync_global_pgds()` 使用，以保证所有内核映射持续更新；最重要的用途是直接映射的初始化（详见虚拟内存一章）。不过，关键在于内核映射初始化完成后，能够再被映射的任何虚拟内存区域都不够大，不至于需要更新 PGD。注意，大部分内核虚拟地址都使用直接映射，所以这个限制实际上并不严苛。

<!-- src: P0243-04 -->
由于指向 P4D 映射的 PGD 条目全部被复制，各进程便共享全部内核映射（启用 PTI 时，如前所述，仅在内核态共享）。因此，P4D 层或更低层的所有变化都会传播，因为全部内核映射都指向相同的 P4D。

<!-- src: P0243-05 -->
内核启动时，`rest_init()`（最终由 `start_kernel()` 调用）会初始化 init 进程，即 PID 1；它调用 `user_mode_thread()`，将该进程设为执行 `kernel_init()`。最终，`kernel_init()` 调用 `run_init_process()`，后者又如上所述调用 `kernel_execve()`。

<!-- src: P0243-06 -->
### 4.3.4 进程地址空间加锁

<!-- src: P0243-07 -->
进程地址空间层面的两个关键锁，是自旋锁 `struct mm_struct->page_table_lock` 和读写信号量 `struct mm_struct->mmap_lock`。

<!-- src: P0243-08 -->
这两个锁至关重要，使用极为频繁，因此值得详细考察其用法。

<!-- src: P0243-09 -->
#### 4.3.4.1 页表锁

<!-- src: P0243-10 -->
如虚拟内存一章 3.1.4 节所述，这个锁用于竞争较少的较高页表层级，通常是 PMD 以上的所有层级。不过，情况有些细微差别：操作内核映射时，通常会无条件使用此锁保护 PMD，例如 `__pte_alloc_kernel()` 中就是如此；`vmalloc` 会通过 `pte_alloc_kernel_track()` 调用它。当然，如果架构根本不为 PMD／PTE 使用拆分锁，那么所有页表更新都会使用这个锁。

<!-- src: P0243-11 -->
不过，有些场合还会将此锁用于页表之外的操作。这在很早以前的内核中更常见，如今只剩少数几种情况：

<!-- src: P0243-12; item continues on next physical page -->
- **保护栈扩展**：在 `expand_downwards()`（通常用于栈）和 `expand_upwards()` 中，VMA 会扩展，导致非线程安全的字段被更新，特别是 VMA 间隙的计算。由于 `mmap_lock` 信号量允许多个读取者同时访问，

<!-- page: 244 -->

<!-- src: P0244-01; continuation of P0243-12 -->
这里使用 `page_table_lock`，将整个更新过程置于临界区。这不过是把一个现成的锁用于完全不同的用途。

<!-- src: P0244-02 -->
- **保护 VMA 间隙计算**（仅当设置了 `CONFIG_DEBUG_VM_RB` 时适用）：`vma_compute_subtree_gap()` 会计算 VMA 子树间隙（其含义见下一节 VMA 讨论）；`browse_rb()` 经 `validate_mm()` 调用这个函数。该操作全程持有 `page_table_lock`，这一做法由提交 `acf128d048c7`（`mm: validate_mm browse_rb SMP race condition`）引入。原因是，如果此函数与 `vma_gap_update()` 发生竞争，可能导致数据损坏。由于后一个更新函数会在 `expand_downwards()` 和 `expand_upwards()` 中调用，而当时也可能持有读信号量（使信号量在此处无济于事），使用这个锁便能解决数据竞争。

<!-- src: P0244-03 -->
- **保护 `__anon_vma_prepare()` 中 `anon_vma` 字段及链表连接的更新**：多个线程可能同时试图执行同一操作，因此更新必须处于临界区。此时 `page_table_lock` 同样是一个方便使用的锁。有关该操作的更多内容，见下文反向映射部分。

<!-- src: P0244-04 -->
#### 4.3.4.2 `mmap` 锁

<!-- src: P0244-05 -->
`struct mm_struct->mmap_lock` 字段指定一个读写信号量对象，用于同步地址空间中的 VMA 及其他 `mm_struct` 状态。

<!-- src: P0244-06 -->
这是一个竞争极为激烈的锁，在大量地方使用；可以说，它是整个内核中最重要的锁之一。因此值得稍作深入考察。

<!-- src: P0244-07 -->
`struct rw_semaphore` 对象是一种锁，允许多个读取者并发进入临界区，但关键在于，只有不存在读取者时才允许写入。其设计使读取者无法让写入者一直得不到锁*；不过，理论上反过来的情况可能发生（实践中则应当永远不会发生）。

<!-- src: P0244-08 -->
该锁的设计目标是：如果线程只是读取字段，它们就不会相互争用（理论上状态不可变，因此也没有理由争用；但实际情况并不完全如此，参见上文关于 VMA 扩展时使用 `page_table_lock` 的说明）。

<!-- src: P0244-09 -->
有一些辅助函数封装了常见操作：

<!-- src: P0244-10 -->
#### 4.3.4.3 通用 `mmap_lock` 函数

<!-- src: P0244-11 -->
- **`mmap_init_lock()`**：初始化该锁；在初始化 `mm_struct` 时由 `mm_init()` 使用。

<!-- src: P0244-12; footnote * -->
*上述保证以锁的获取和释放不发生死锁、活锁或编程错误为前提。若读锁未正确释放，确实可能让等待的写入者一直得不到锁，但正确运行的内核不应出现这种情况。

<!-- page: 245 -->

<!-- src: P0245-01 -->
- **`mmap_assert_locked()`**：调用 lockdep 断言，确认锁已被持有*；还执行 `VM_BUG_ON_MM()` 检查，后者只有在设置 `CONFIG_DEBUG_VM` 时才有效果。

<!-- src: P0245-02 -->
- **`mmap_assert_write_locked()`**：调用 lockdep 断言，确认写锁已被持有；还执行 `VM_BUG_ON_MM()` 检查，后者只有在设置 `CONFIG_DEBUG_VM` 时才有效果。

<!-- src: P0245-03 -->
- **`mmap_lock_is_contended()`**：封装 `rwsem_is_contended()`，检查等待执行当前不可用操作的线程链表是否非空。`show_smaps_rollup()` 用它避免访问 `/proc/$pid/smaps_rollup` 接口时产生严重争用。此用法由提交 `ff9f47f6f00c`（`mm: proc: smaps_rollup: do not stall write attempts on mmap_lock`）引入，目的是防止大内存占用进程使用该接口时发生停顿。类似的 `smaps_rollup` 功能后来移植到 BPF，也带去了这一用法，因此 `task_vma_seq_get_next()` 也会调用此函数。

<!-- src: P0245-04 -->
#### 4.3.4.4 `mmap_lock` 写操作函数

<!-- src: P0245-05 -->
下面还会更详细地描述这些函数的用法。

<!-- src: P0245-06 -->
- **`mmap_write_lock()`**：获取 `mm_struct` 上的写锁，封装对 `mmap_lock` 的 `down_write()` 调用。最终调用 `__down_write()`，后者调用 `__down_write_common()` 并将状态设为 `TASK_UNINTERRUPTIBLE`，表示试图获取锁的线程在等待期间应标为不可中断。

<!-- src: P0245-07; extracted as code, PDF shows list item -->
- **`mmap_write_lock_nested()`**：获取 `mm_struct` 上的嵌套锁，封装对 `mmap_lock` 的 `down_write_nested()` 调用；只有指定 `CONFIG_DEBUG_LOCK_ALLOC` 时，它才与 `down_write()` 不同。用于指定 `dup_mmap()` 中的 `SINGLE_DEPTH_NESTING`。

<!-- src: P0245-08 -->
- **`mmap_write_lock_killable()`**：获取 `mm_struct` 上的写锁，封装对 `mmap_lock` 的 `down_write_killable()` 调用。最终调用 `__down_write_killable()`，后者调用 `__down_write_common()` 并将状态设为 `TASK_KILLABLE`，表示试图获取锁的线程在等待期间应响应致命信号，但在其他情况下保持不可中断。

<!-- src: P0245-09; extracted as code, PDF shows list item -->
- **`mmap_write_trylock()`**：尝试获取 `mm_struct` 上的写锁，封装对 `mmap_lock` 的 `down_write_trylock()` 调用。最终调用 `__down_write_trylock()`。

<!-- src: P0245-10 -->
- **`mmap_write_downgrade()`**：将 `mm_struct` 上的写锁转换为读锁，即“降级”。封装对 `mmap_lock` 的 `downgrade_write()` 调用。最终调用 `__downgrade_write()`。

<!-- src: P0245-11; extracted as code, PDF shows list item -->
- **`mmap_write_unlock()`**：释放 `mm_struct` 上的写锁，封装对 `mmap_lock` 的 `up_write()` 调用。最终调用 `__up_write()`。

<!-- src: P0245-12; footnote * -->
*lockdep 是检查锁依赖关系、发现加锁错误的一种机制；其细节不属于本书讨论范围。

<!-- page: 246 -->

<!-- src: P0246-01 -->
#### 4.3.4.5 `mmap_lock` 读操作函数

<!-- src: P0246-02 -->
下面还会更详细地描述这些函数的用法。

<!-- src: P0246-03 -->
- **`mmap_read_lock()`**：获取 `mm_struct` 上的读锁，封装对 `mmap_lock` 的 `down_read()` 调用。最终调用 `__down_read()`，后者调用 `__down_read_common()` 并将状态设为 `TASK_UNINTERRUPTIBLE`，表示试图获取锁的线程在等待期间应标为不可中断。

<!-- src: P0246-04 -->
- **`mmap_read_lock_killable()`**：获取 `mm_struct` 上的读锁，封装对 `mmap_lock` 的 `down_read_killable()` 调用。最终调用 `__down_read_killable()`，后者调用 `__down_read_common()` 并将状态设为 `TASK_KILLABLE`，表示试图获取锁的线程在等待期间应响应致命信号，但在其他情况下保持不可中断。

<!-- src: P0246-05; extracted as code, PDF shows list item -->
- **`mmap_read_trylock()`**：尝试获取 `mm_struct` 上的读锁，封装对 `mmap_lock` 的 `down_read_trylock()` 调用。最终调用 `__down_read_trylock()`。

<!-- src: P0246-06 -->
- **`mmap_read_unlock()`**：释放 `mm_struct` 上的读锁，封装对 `mmap_lock` 的 `up_read()` 调用。最终调用 `__up_read()`。

<!-- src: P0246-07 -->
- **`mmap_read_unlock_non_owner()`**：释放 `mm_struct` 上的读锁，封装 `up_read_non_owner()`；后者断言释放锁的线程不是该锁的“所有者”。只有定义了 `CONFIG_DEBUG_LOCK_ALLOC` 时才有效果。最终调用 `__up_read()`。

<!-- src: P0246-08 -->
#### 4.3.4.6 `mmap` 锁的使用

<!-- src: P0246-09 -->
为了考察进程地址空间中 `mmap_lock` 的生命周期和使用者，这些变体之间的区别，不如以下两点重要：一是获取还是释放锁，二是读锁还是写锁。

<!-- src: P0246-10 -->
为了感受这个锁在内核中的重要性及使用频率，下面以可视化方式列出读写锁被获取和释放的地点。

<!-- src: P0246-11 -->
这一锁的争用如此普遍，以至于逐一涵盖所有用法并不现实。因此，范围限定如下：

<!-- src: P0246-12 -->
- 排除 `struct mm_struct` 对象初始化：预计此时会持有该锁，而且这一阶段不太可能发生大量争用。

<!-- src: P0246-13 -->
- 排除所有驱动程序用法、大页功能、System V 风格的共享内存功能、cgroup 和 ptrace 逻辑。

<!-- src: P0246-14 -->
- 如果逻辑因架构而异，则聚焦 x86-64 架构。

<!-- src: P0246-15 -->
- 考察二进制格式专用逻辑时，聚焦 ELF。

<!-- src: P0246-16; sentence continues on next physical page -->
因此，我们聚焦这个锁的核心使用者，相当全面地考察它在何处被获取、何处被释放。这有助于了解

<!-- page: 247 -->

<!-- src: P0247-01; continuation of P0246-16 -->
这些锁的获取位置，以及与之竞争的函数覆盖范围有多广。

<!-- src: P0247-02 -->
以下各图使用如下图例：

<!-- src: P0247-03 -->
第一种记号表示该函数会获取（并通常也会释放）`mmap_lock`。标有 `R` 表示获取读锁，标有 `W` 表示获取写锁。附加文字可能改变记号含义，例如 `(Releases)` 表示释放而非获取锁。

<!-- src: P0247-04 -->
第二种记号表示调用此函数时已经持有 `mmap_lock`，锁的获取和释放发生在别处。

<!-- src: P0247-05 -->
`syscall:` 表示该函数是系统调用，而不是普通函数调用。

<!-- src: P0247-06 -->
另一种记号表示该函数是中断处理程序、CPU 异常处理程序，或者位于用户态与内核态的切换处，而不是普通函数调用。

<!-- src: P0247-07; diagram labels, arrows and layout preserved in snapshot -->
图 4-2 展示内存映射相关路径中的 `mmap_lock` 调用：`syscall: mremap()` 标为 `W`；`syscall: munmap()` 经 `__vm_munmap()` 到 `__do_munmap()`，图中注明由 `W` 降为 `R`；`syscall: brk()` 通向 `do_brk_flags()` 并标为 `W`，旁列 `vm_munmap()`。`syscall: map_pgoff()`、`syscall: mmap()`、`syscall: old_mmap()`、`ksys_mmap_pgoff()`、`vm_mmap()`、`vm_mmap_pgoff()`、`do_mmap()` 构成映射路径；另外列出 `syscall: msync()` 和 `syscall: remap_file_pages()`。执行路径还包括 `execve()` 系统调用、`begin_new_exec()`、`exec_mmap()`（标有旧 `mm` 的 `R`）、`load_elf_binary()` 和 `elf_map()`。各节点之间的箭头及锁标记位置见原图。

![PDF 第 247 页图 4-2 原页快照](../images/page-0247-vector-snapshot.png)

<!-- src: P0247-08 -->
**图 4-2：`mmap` 路径中的 `mmap_lock` 调用**

<!-- page: 248 -->

<!-- src: P0248-01; Figure 4-3 diagram -->
图 4-3 展示派生路径：`syscall: clone3()`、`syscall: vfork()`、`syscall: fork()` 和 `syscall: clone()` 经 `kernel_clone()`、`copy_process()`、`copy_mm()`、`dup_mm()` 到 `dup_mmap()`；仅当未设置 `CLONE_VM`（即并非线程）时执行相应复制，`dup_mmap()` 标为 `W`。释放一侧列出 `mmput()`、`__mmput()`、`exit_mmap()`，以及通过 `mmput_async_fn()` 的 `mmput_async()`；图中另有一处 `W` 标记。具体箭头和锁位置见原图。

![PDF 第 248 页图 4-3、图 4-4 原页快照](../images/page-0248-vector-snapshot.png)

<!-- src: P0248-02 -->
**图 4-3：派生路径中的 `mmap_lock` 调用**

<!-- src: P0248-03; Figure 4-4 diagram -->
图 4-4 展示缺页异常路径：从图 4-9 的 `do_user_addr_fault()`（标为 `R`）或图 4-5 的路径进入 `handle_mm_fault()`，再经 `__handle_mm_fault()` 到 `handle_pte_fault()`；分支包括 `do_numa_page()`、`do_anonymous_page()`、`do_swap_page()`、`do_wp_page()`，以及在 `is_device_exclusive_entry()` 条件下的 `remove_device_exclusive_entry()`。文件缺页路径经 `do_fault()`、`do_read_fault()`／`do_cow_fault()`／`do_shared_fault()`、`__do_fault()` 和 `vma->vm_ops->fault()` 到 `filemap_fault()`。

<!-- src: P0248-04; Figure 4-4 continuation of diagram information -->
图中还标出可能释放读锁的操作：`lock_page_or_retry()`、`__folio_lock_or_retry()` 在无法锁住页簇时尝试释放；其条件是 `fault_flag_allow_retry_first()` 且未设置 `FAULT_FLAG_RETRY_NOWAIT`，或者设置 `FAULT_FLAG_KILLABLE` 且 `__folio_lock_killable()` 无法获取锁。`lock_folio_maybe_drop_mmap()` 在无法锁住页簇且未设置 `FAULT_FLAG_RETRY_NOWAIT` 时尝试释放；`maybe_unlock_mmap_for_io()` 则在没有被 pin 的页簇、`fault_flag_allow_retry_first()` 成立且未设置 `FAULT_FLAG_RETRY_NOWAIT` 时释放。它们在图中标为 `R (Releases)`。

<!-- src: P0248-05 -->
**图 4-4：缺页异常路径中的 `mmap_lock` 调用**

<!-- src: P0248-06 -->
**注意：**如果缺页异常处理过程释放了 `mmap_lock`，处理程序就会返回 `VM_FAULT_RETRY` 或 `VM_FAULT_COMPLETED`。

<!-- page: 249 -->

<!-- src: P0249-01; Figure 4-5 diagram -->
图 4-5 展示 GUP 路径：`syscall: process_vm_readv()` 与 `syscall: process_vm_writev()` 经 `process_vm_rw_core()`、`process_vm_rw_single_vec()` 进入远端 pin 页路径；图中还列出 `pin_user_pages_remote()`、`pin_user_pages_fast()`、`pin_user_pages()`、`get_user_pages_fast()`、`internal_get_user_pages_fast()`、`get_user_pages()`、`get_user_pages_remote()`、`__get_user_pages_remote()`、`__get_user_pages_locked()`、`get_dump_page()`、`fixup_user_fault()`、`get_user_pages_unlocked()`、`pin_user_pages_unlocked()`，并指向图 4-4 的 `handle_mm_fault()`。`FOLL_LONGTERM` 条件下另有 `__gup_longterm_locked()`、`__gup_longterm_unlocked()`；图中标出没有 `FOLL_FAST_ONLY` 时的慢速路径、未设置 `FOLL_LONGTERM` 时的路径，以及读锁重新获取的 `R (Reacquires)` 标记。`access_process_vm()`、`__access_remote_vm()` 从图 4-10 的 `access_remote_vm()` 路径进入，相关读锁标为 `R`。各分支箭头见原图。

![PDF 第 249 页图 4-5、图 4-6 原页快照](../images/page-0249-vector-snapshot.png)

<!-- src: P0249-02 -->
**图 4-5：GUP 路径中的 `mmap_lock` 调用**

<!-- src: P0249-03; Figure 4-6 diagram -->
图 4-6 展示 `mlock()` 路径：`syscall: mlock()` 和 `syscall: mlock2()` 经 `do_mlock()`，在释放写锁后进入标为 `R` 的 `__mm_populate()`；`do_mlock()` 标为 `W`。`syscall: munlock()`、`syscall: mlockall()` 和 `syscall: munlockall()` 也各标有 `W`。

<!-- src: P0249-04 -->
**图 4-6：`mlock()` 路径中的 `mmap_lock` 调用**

<!-- page: 250 -->

<!-- src: P0250-01; Figure 4-7 diagram -->
图 4-7 展示 `madvise()` 路径：`syscall: madvise()` 和 `syscall: process_madvise()` 经 `do_madvise()`；该函数获取 `R` 还是 `W`，取决于 `madvise_need_mmap_write()`。后续包括 `madvise_vma_behavior()`、`madvise_willneed()`、`madvise_populate()` 和 `madvise_remove()`；后三者标为 `R`。`madvise_willneed()` 与 `madvise_remove()` 在调用 `vfs_fadvise()` 前后释放并重新获取读锁；`madvise_populate()` 在 `faultin_vma_page_range()` 释放读锁时重新获取它。各箭头及标记见原图。

![PDF 第 250 页图 4-7 原页快照](../images/page-0250-vector-snapshot.png)

<!-- src: P0250-02 -->
**图 4-7：`madvise()` 路径中的 `mmap_lock` 调用**

<!-- page: 251 -->

<!-- src: P0251-01; Figure 4-8 diagram -->
图 4-8 展示 x86-64 核心转储路径中 `mmap_lock` 的使用。图中从 `ret_from_fork()`、`syscall_exit_to_user_mode()` 及中断／异常入口（`irq: exc_int3()`、`irq: exc_vmm_communication()`、`exc_debug_user()`、`irq: exc_debug()`、`irqentry_exit()`）汇入 `__syscall_exit_to_user_mode_work()`／`irqentry_exit_to_user_mode()`、`exit_to_user_mode_prepare()`、`exit_to_user_mode_loop()`。当 `_TIF_SIGPENDING` 时，依次经 `arch_do_signal_or_restart()`、`get_signal()`；若 `sig_kernel_coredump()` 成立，则进入 `do_coredump()`、`dump_vma_snapshot()`，后者标为写锁 `W`。图中另有通往图 4-9 的连接。确切的箭头方向和节点位置见原图。

![PDF 第 251 页图 4-8 原页快照](../images/page-0251-vector-snapshot.png)

<!-- src: P0251-02 -->
**图 4-8：核心转储（x86-64）路径中的 `mmap_lock` 调用**

<!-- page: 252 -->

<!-- src: P0252-01; Figure 4-9 diagram -->
图 4-9 展示 x86-64 CPU 异常路径。图中包括 `syscall: rt_sigreturn()` 的坏帧分支、`signal_fault()`、`exc: exc_general_protection()`、`fixup_iopl_exception()`、`gp_user_force_sig_segv()`、`show_signal()`、`show_signal_msg()`、`print_vma_addr()`（标为读锁 `R`），以及 `__bad_area_nosemaphore()`、`bad_area_nosemaphore()`、`__bad_area()`、`bad_area()`、`bad_area_access_error()`。异常处理分支还有 `do_trap()`、`do_error_trap()`、`do_int3_user()`、`handle_invalid_op()`、`handle_page_fault()` 和 `do_user_addr_fault()`；后者标为 `R`，并通向图 4-4。`R (Releases)` 表示在获取锁之前释放读锁。图中列出的入口有 `exc: exc_bounds()`、`exc: exc_alignment_check()`、`exc: exc_divide_error()`、`exc: exc_page_fault()`、`exc: exc_overflow()`、`exc: exc_invalid_tss()`、`exc: exc_invalid_op()`、`exc: exc_segment_not_present()`、`exc: exc_stack_segment()` 和 `exc: exc_coproc_segment_overrun()`；它还与图 4-8 相连。各路径、条件和箭头见原图。

![PDF 第 252 页图 4-9 原页快照](../images/page-0252-vector-snapshot.png)

<!-- src: P0252-02 -->
**图 4-9：CPU 异常（x86-64）路径中的 `mmap_lock` 调用**

<!-- page: 253 -->

<!-- src: P0253-01; Figure 4-10 diagram -->
图 4-10 展示 procfs 路径中的 `mmap_lock` 调用。`/proc/$pid/map_files` 的 `lookup()` 和 `iterate_shared()` 路径，分别涉及 `proc_map_files_lookup()`／`proc_map_files_instantiate()` 和 `proc_map_files_readdir()`；图中还列出在生成的文件 inode 上初始化的 `map_files_get_link()`、`map_files_d_revalidate()`，并标有读锁 `R`。`/proc/$pid/smaps_rollup` 经 `smaps_rollup_open()` 到 `show_smaps_rollup()`；`/proc/$pid/numa_maps` 经 `pid_numa_maps_open()`，`/proc/$pid/smaps` 经 `pid_smaps_open()`，`/proc/$pid/maps` 经 `pid_maps_open()`，并有 `m_start()`、`m_stop()` 的 `R`／`(Releases)` 标记。`/proc/pagemap` 经 `pagemap_read()`；`/proc/$pid/clear_refs` 经 `clear_refs_write()`，标为写锁 `W`。`/proc/$pid/mem` 经 `mem_read()`／`mem_write()`、`mem_rw()`、`access_remote_vm()`，通往图 4-5 的 `__access_remote_vm()`。`/proc/$pid/cmdline` 经 `get_task_cmdline()`、`get_mm_cmdline()`、`get_mm_proctitle()`；`/proc/$pid/environ` 经 `environ_read()`。各条路径的 procfs 操作结构及精确箭头见原图。

![PDF 第 253 页图 4-10 原页快照](../images/page-0253-vector-snapshot.png)

<!-- src: P0253-02 -->
**图 4-10：procfs 路径中的 `mmap_lock` 调用**

<!-- page: 254 -->

<!-- src: P0254-01; Figure 4-11 diagram -->
图 4-11 展示 OOM 杀手路径：用于 OOM 回收的内核线程 `oom_reaper()` 经 `oom_reap_task()` 到 `oom_reap_task_mm()`，以及 `syscall: process_mrelease()`；相关节点标为读锁 `R`。具体连接见原图。

![PDF 第 254 页图 4-11、图 4-12 原页快照](../images/page-0254-vector-snapshot.png)

<!-- src: P0254-02 -->
**图 4-11：内存不足（OOM）杀手路径中的 `mmap_lock` 调用**

<!-- src: P0254-03; Figure 4-12 diagram -->
图 4-12 展示 `prctl()` 路径：`syscall: prctl()` 标为写锁 `W`，其中 `PR_SET_MM` 经 `prctl_set_mm()`，在 `PR_SET_MM_EXE_FILE` 下经 `prctl_set_mm_exe_file()` 到 `replace_mm_exe_file()`，在 `PR_SET_MM_MAP` 下经 `prctl_set_mm_map()`，相关读锁 `R` 的获取位置见原图。`PR_SET_VMA` 经 `prctl_set_vma()`，仅在 `PR_SET_VMA_ANON_NAME` 时获取所示锁；其他选项的锁位置另有说明。若为 `PR_SET_THP_DISABLE`，系统调用中获取锁。图中保留了“获取锁之前”的条件和读写锁标记。

<!-- src: P0254-04 -->
**图 4-12：`prctl()` 路径中的 `mmap_lock` 调用**

<!-- page: 255 -->

<!-- src: P0255-01; Figure 4-13 diagram -->
图 4-13 展示 NUMA 路径：`syscall: migrate_pages()` 经 `kernel_migrate_pages()` 到 `do_migrate_pages()`，标为 `W`；`syscall: get_mempolicy()` 经 `kernel_get_mempolicy()` 到 `do_get_mempolicy()`，仅在 `MPOL_F_ADDR` 条件下使用图中的读锁 `R`；`syscall: mbind()` 经 `kernel_mbind()` 到 `do_mbind()`，标为 `W`。另有 `syscall: set_mempolicy_home_node()`、负责 NUMA 均衡的内核线程 `task_numa_work()`、`add_page_for_migration()`、`syscall: move_pages()`、`kernel_move_pages()`、`do_pages_move()`、`do_pages_stat()`、`do_pages_stat_array()`，相应的 `R` 标记和箭头见原图。

![PDF 第 255 页图 4-13、图 4-14 原页快照](../images/page-0255-vector-snapshot.png)

<!-- src: P0255-02 -->
**图 4-13：NUMA 路径中的 `mmap_lock` 调用**

<!-- src: P0255-03; Figure 4-14 diagram -->
图 4-14 汇集其他用途：`syscall: swapoff()` 经 `try_to_unuse()` 到 `unuse_mm()`，标有 `R`；`syscall: mprotect()` 到 `do_mprotect_pkey()`，标有 `W`；`syscall: mincore()` 到 `do_mincore()`，标有 `R`。具体连接见原图。

<!-- src: P0255-04 -->
**图 4-14：其他路径中的 `mmap_lock` 调用**

<!-- src: P0255-05 -->
### 4.3.5 进程地址空间标志

<!-- src: P0255-06 -->
`struct mm_struct->flags` 字段包含一个位图，位图中的标志描述进程地址空间的属性。它们定义在 `include/linux/sched/coredump.h` 中（尽管位于这个文件里，并非所有标志都与核心转储有关）。下面逐一考察。

<!-- src: P0255-07 -->
#### 4.3.5.1 核心转储用户标志

<!-- src: P0255-08; sentence continues on next physical page -->
核心转储通常在进程发生段错误或以其他异常方式退出时，将其内存状态写入磁盘上的“core 文件”（文件位置由 `/proc/sys/kernel/core_pattern` 指定），以供事后

<!-- page: 256 -->

<!-- src: P0256-01; continuation of P0255-08 -->
调试检查（详见 `/proc/sys/kernel` 文档）。

<!-- src: P0256-02 -->
注意，以下标志表示值，而非位索引。它们占据 `flags` 字段的前 `MMF_DUMPABLE_BITS`（即 2）位：

<!-- src: P0256-03 -->
- **`SUID_DUMP_DISABLE`**：完全禁用核心转储。

<!-- src: P0256-04 -->
- **`SUID_DUMP_USER`**：由进程所属用户执行核心转储。这是默认模式，除非被转储的二进制文件设置了 setuid，且 `/proc/sys/fs/suid_dumpable` 指定了另一模式。

<!-- src: P0256-05 -->
- **`SUID_DUMP_ROOT`**：由 root 用户执行核心转储。

<!-- src: P0256-06 -->
可通过 `__get_dumpable()`（参数为标志本身）和 `get_dumpable()`（参数为 `mm_struct`）访问这些模式，通过 `set_dumpable()` 设置。

<!-- src: P0256-07 -->
用户态可以通过 `prctl()`（指定 `PR_SET_DUMPABLE` 模式）调整进程的转储模式，但现在已禁止用这种方法设置 `SUID_DUMP_ROOT`。未另行指定时，模式默认为 `SUID_DUMP_USER`。

<!-- src: P0256-08 -->
如果二进制文件设置了 setuid，模式就由 `/proc/sys/fs/suid_dumpable` 决定，其索引与上列各模式对应（详见 `/proc/sys/fs` 文档）。`begin_new_exec()` 会确定该模式；进程凭据变化时，`commit_creds()` 会修改它。

<!-- src: P0256-09 -->
#### 4.3.5.2 核心转储过滤标志

<!-- src: P0256-10 -->
哪些类别的内存被纳入核心转储，也存储在 `struct mm_struct->flags` 字段中，并在 `/proc/$pid/coredump_filter` 中指定（也可通过 `coredump_filter` 内核参数指定）。如何读取和设置这些标志，详见 proc 文档。

<!-- src: P0256-11 -->
注意，每个 VMA 都可以通过指定 `VM_DONTDUMP` 标志，完全覆盖转储过程的决定。另一方面，某些类型的 VMA 始终会被转储，由 `always_dump_vma()` 决定：任何分配了名称的 VMA 都被认为始终重要，`vsyscall` 映射也是如此。

<!-- src: P0256-12 -->
下面考察由 `vma_dump_size()` 处理的各个标志：

<!-- src: P0256-13 -->
- **`MMF_DUMP_ANON_PRIVATE`**：转储匿名、非大页的私有 VMA。

<!-- src: P0256-14 -->
- **`MMF_DUMP_ANON_SHARED`**：转储匿名、非大页的共享 VMA。

<!-- src: P0256-15 -->
- **`MMF_DUMP_MAPPED_PRIVATE`**：转储文件映射的私有 VMA。

<!-- src: P0256-16 -->
- **`MMF_DUMP_MAPPED_SHARED`**：转储文件映射的共享 VMA。如果文件是匿名的（例如通过 `memfd()` 创建），则退化为 `MMF_DUMP_ANON_SHARED`。

<!-- src: P0256-17 -->
- **`MMF_DUMP_ELF_HEADERS`**：转储 ELF 头。要求设置 `VM_READ` 标志，且 VMA 不存在偏移。

<!-- src: P0256-18 -->
- **`MMF_DUMP_HUGETLB_PRIVATE`**：转储 hugetlb 私有映射，由 `is_vm_hugetlb_page()` 判断，即要求设置 VMA 标志 `VM_HUGETLB`，且未设置 `VMA_SHARED`。

<!-- page: 257 -->

<!-- src: P0257-01 -->
- **`MMF_DUMP_HUGETLB_SHARED`**：转储 hugetlb 共享映射，判定方式同上，只是设置了 `VMA_SHARED`。

<!-- src: P0257-02 -->
- **`MMF_DUMP_DAX_PRIVATE`**：转储 DAX（文件系统直接访问，见 DAX 文档）私有 VMA 块。不属于本书讨论范围。

<!-- src: P0257-03 -->
- **`MMF_DUMP_DAX_SHARED`**：转储 DAX 共享 VMA 块。不属于本书讨论范围。

<!-- src: P0257-04; extracted as code, PDF shows ordinary prose -->
默认标志由 `MMF_DUMP_FILTER_DEFAULT` 决定：它设置 `MMF_DUMP_ANON_PRIVATE`、`MMF_DUMP_ANON_SHARED`、`MMF_DUMP_HUGETLB_PRIVATE` 和 `MMF_DUMP_MASK_DEFAULT_ELF`；若配置了 `CONFIG_CORE_DUMP_DEFAULT_ELF_HEADERS`，后者会启用 `MMF_DUMP_ELF_HEADERS`。

<!-- src: P0257-05 -->
#### 4.3.5.3 其他标志

<!-- src: P0257-06 -->
`mm_struct` 对象还有一些与核心转储无关的标志，下面逐一考察：

<!-- src: P0257-07 -->
- **`MMF_VM_MERGEABLE`**：内核同页合并（KSM）逻辑用它将 VMA 标为可合并。不属于本书讨论范围。

<!-- src: P0257-08 -->
- **`MMF_VM_HUGEPAGE`**：透明大页（THP）用它表示本进程的页簇可以转换成大页（有关内容见大页一章）。`khugepaged` 内核线程会在 `khugepaged_fork()` 中检查它；该函数在派生时由 `dup_mmap()` 调用。如果设置了此标志，就调用 `__khugepaged_enter()`，将该 `mm_struct` 标为可用。在退出时还会再次由 `khugepaged_exit()` 检查；`__mmput()` 拆除 `mm_struct` 时会调用它。

<!-- src: P0257-09 -->
- **`MMF_HAS_UPROBES`**：表示 `mm_struct` 的地址空间中存在 uprobes。不属于本书讨论范围。

<!-- src: P0257-10 -->
- **`MMF_RECALC_UPROBES`**：表示需要为该 `mm_struct` 重新计算 uprobes。不属于本书讨论范围。

<!-- src: P0257-11 -->
- **`MMF_OOM_SKIP`**：表示 OOM 杀手应忽略属于该 `mm_struct` 的进程内存。进程经 `mm_is_oom_victim()`（检查 `MMF_OOM_VICTIM` 标志）认定已是 OOM 受害者时，`exit_mmap()` 会设置它；`oom_reap_task()` 在回收完成后也会设置，以达到相同目的；若进程是全局 init 进程（由 `is_global_init()` 检查），`__oom_kill_process()` 也会设置。

<!-- src: P0257-12 -->
- **`MMF_UNSTABLE`**：OOM 杀手在 `__oom_reap_task_mm()` 中设置此标志，表示正在回收的地址空间已不再稳定；`check_stable_address_space()` 会据此作出判断，`do_anonymous_page()`、`finish_fault()`、对应的大页函数和内存迁移代码也会检查它。

<!-- src: P0257-13 -->
- **`MMF_HUGE_ZERO_PAGE`**：表示已通过 `mm_get_huge_zero_page()` 为该地址空间取得一个大零页。

<!-- src: P0257-14; item continues on next physical page -->
- **`MMF_DISABLE_THP`**：完全禁用透明大页（THP）。由 `prctl()` 设置（指定 `PR_SET_THP_DISABLE` 模式）；还可以

<!-- page: 258 -->

<!-- src: P0258-01; extracted as code, continuation of P0257-14 -->
通过使用 `PR_GET_THP_DISABLE` 的 `prctl()` 查询，或查看 `proc/$pid/status` 中的状态。`hugepage_vma_check()` 会检查它，同时还会检查 VMA 标志 `VM_NOHUGEPAGE`。

<!-- src: P0258-02 -->
- **`MMF_OOM_VICTIM`**：`mark_oom_victim()` 设置此标志，表示进程是 OOM 杀手的受害者。可通过 `mm_is_oom_victim()` 检查；如前所述，它决定 `exit_mmap()` 是否设置 `MMF_OOM_SKIP`。

<!-- src: P0258-03 -->
- **`MMF_OOM_REAP_QUEUED`**：`queue_oom_reaper()` 会检查并设置此标志，表明进程将成为 OOM 回收的对象，并设置执行回收的定时器。

<!-- src: P0258-04 -->
- **`MMF_MULTIPROCESS`**：表示多个进程引用该 `mm_struct`。在 `copy_process()` 复制进程时，由 `copy_oom_score_adj()` 设置；`__set_oom_adj()` 用它确保固定该 `mm_struct`（即对它调用 `mmgrab()`，增加其 `mm_count` 引用计数）。

<!-- src: P0258-05 -->
- **`MMF_HAS_PINNED`**：GUP 逻辑在 `mm_set_has_pinned_flag()` 中设置它，表示设置了 `FOLL_PIN`，因此本次 GUP 调用意在固定进程中的页簇。一经设置，这个标志会在进程的整个生命周期中保留。`page_needs_cow_for_dma()` 检查它，以判断是否可能有页簇被 DMA 固定（这种固定会设置该标志）；`pte_is_pinned()` 也会检查它，`clear_soft_dirty()` 使用后者清除软脏标志，但在可能存在被固定页簇时明确不执行清除。

<!-- src: P0258-06 -->
## 4.4 虚拟内存区域（VMA）

<!-- src: P0258-07 -->
每段具有相似特征的连续虚拟内存范围（更确切地说，以相同方式处理缺页异常*的范围），都由虚拟内存区域（Virtual Memory Areas，VMA）表示。

<!-- src: P0258-08 -->
VMA 最终是用户态内存分配所依赖的基本构件：如果某个进程的 VMA 覆盖包含某地址的基本页，那么该进程就在该地址映射了内存。

<!-- src: P0258-09 -->
由于可以按需将内存“故障调入”，一个内存范围要成为有效范围，不必真的已分配物理内存，甚至不必已建立页表映射；只需在包含它的 VMA 中将其标为有效即可。

<!-- src: P0258-10 -->
清单 4-11 展示简化的 `struct vm_area_struct`，其中保留了关键字段。

<!-- src: P0258-11; exact source code, continues next page -->
```text
397  /*
398   * This struct describes a virtual memory area. There is one of these
399   * per VM-area/task. A VM area is any part of the process virtual memory
400   * space that has a special rule for the page-fault handlers (ie a shared
```

<!-- src: P0258-12; footnote * -->
*当内存没有被虚拟映射，或者用户试图以不被允许的方式访问它时（例如页表标志表明内存只读，却试图写入），就会发生缺页异常。稍后将对此作更详细的说明。

<!-- page: 259 -->

<!-- src: P0259-01; exact source code continuation -->
```text
401   * library, the executable area etc).
402   */
403  struct vm_area_struct {
404          /* The first cache line has the info for VMA tree walking. */
405
406          unsigned long vm_start;         /* Our start address within vm_mm. */
407          unsigned long vm_end;           /* The first byte after our end
address
408                                             within vm_mm. */
409
410          /* linked list of VM areas per task, sorted by address */
411          struct vm_area_struct *vm_next, *vm_prev;
412
413          struct rb_node vm_rb;
414
415           /*
416           * Largest free memory gap in bytes to the left of this VMA.
417           * Either between this VMA and vma->vm_prev, or between one of the
418           * VMAs below us in the VMA rbtree and its ->vm_prev. This helps
419           * get_unmapped_area find a free area of the right size.
420            */
421          unsigned long rb_subtree_gap;
422
423          /* Second cache line starts here. */
424
425          struct mm_struct *vm_mm;        /* The address space we belong to. */
426
427           /*
428           * Access permissions of this VMA.
429           * See vmf_insert_mixed_prot() for discussion.
430            */
431          pgprot_t vm_page_prot;
432          unsigned long vm_flags;         /* Flags, see mm.h. */
433
434           /*
435           * For areas with an address space and backing store,
436           * linkage into the address_space->i_mmap interval tree.
437            *
438           * For private anonymous mappings, a pointer to a null terminated
string
439           * containing the name given to the vma, or NULL if unnamed.
440            */
441
442          union {
443                  struct {
444                          struct rb_node rb;
445                          unsigned long rb_subtree_last;
```

<!-- page: 260 -->

<!-- src: P0260-01; exact source code continuation -->
```text
446                  } shared;
447                    /*
448                   * Serialized by mmap_sem. Never use directly because it is
449                   * valid only when vm_file is NULL. Use anon_vma_name instead.
450                     */
451                  struct anon_vma_name *anon_name;
452           };
453
454           /*
455           * A file's MAP_PRIVATE vma can be in both i_mmap tree and anon_vma
456           * list, after a COW of one of the file pages.  A MAP_SHARED vma
457           * can only be in the i_mmap tree.  An anonymous MAP_PRIVATE, stack
458           * or brk vma (with NULL file) can only be in an anon_vma list.
459            */
460          struct list_head anon_vma_chain; /* Serialized by mmap_lock &
461                                            * page_table_lock */
462          struct anon_vma *anon_vma;      /* Serialized by page_table_lock */
463
464          /* Function pointers to deal with this struct. */
465          const struct vm_operations_struct *vm_ops;
466
467          /* Information about our backing store: */
468          unsigned long vm_pgoff;         /* Offset (within vm_file) in
PAGE_SIZE
469                                             units */
470          struct file * vm_file;          /* File we map to (can be NULL). */
471          void * vm_private_data;         /* was vm_pte (shared mem) */
...
480          struct mempolicy *vm_policy;    /* NUMA policy for the VMA */
...
483  } __randomize_layout;
```

<!-- src: P0260-02 -->
清单 4-11：`include/linux/mm_types.h`：简化的 `struct vm_area_struct`。

<!-- src: P0260-03 -->
逐一考察各字段：

<!-- src: P0260-04 -->
- **`vm_start`**：这个区域映射的第一个地址，必须按页对齐。

<!-- src: P0260-05 -->
- **`vm_end`**：这个区域所映射内存的独占上界，即映射内存末尾之后的第一个字节。

<!-- src: P0260-06 -->
- **`vm_next`**：按地址排序后，进程地址空间中的下一个 VMA；如果当前 VMA 是最后一个，则为 `NULL`。

<!-- src: P0260-07 -->
- **`vm_prev`**：按地址排序后，进程地址空间中的前一个 VMA；如果当前 VMA 是第一个，则为 `NULL`。

<!-- src: P0260-08 -->
- **`vm_rb`**：把这个 VMA 连接到进程地址空间的 VMA 红黑树中的节点对象；树根为 `struct mm_struct->mm_rb`。

<!-- page: 261 -->

<!-- src: P0261-01 -->
- **`rb_subtree_gap`**：二叉树中位于当前节点左侧的所有节点里最大的空闲间隙，也就是当前节点或其下方相邻 VMA 的 `vm_end` 与 `vm_start` 之间的最大差值。`get_unmapped_area()` 用它更高效地确定放置映射的合适空闲区域。它通过宏生成器 `RB_DECLARE_CALLBACKS_MAX()` 生成的 `vma_gap_callbacks_compute_max()` 计算；同一个宏还生成 `vma_gap_callbacks_propagate()`，由执行子树间隙更新的 `vma_gap_update()` 调用。`unmapped_area()` 使用该字段确定放置映射的未映射区域。

<!-- src: P0261-02 -->
- **`vm_mm`**：指向这个 VMA 所属进程地址空间的 `struct mm_struct`。

<!-- src: P0261-03 -->
- **`vm_page_prot`**：`pgprot_t` 类型的保护位，应用于 VMA 所定义范围内的 PTE；如果是大页，也应用于更高层级的页表。各缺页异常处理程序会应用它，例如在 `do_anonymous_page()` 中通过 `entry = mk_pte(page, vma->vm_page_prot)` 引用该字段。它最初由架构专用的 `vm_get_page_prot()` 确定；在 x86-64 上取决于 `protection_map` 数组，如虚拟内存一章图 3.13 所述，所选位由下文的 `vm_flags` 字段决定。还可以通过 `vma_set_page_prot()` 进一步修改，特别是非匿名映射的底层 VMA 需要在首次写入时收到通知的情况；这一需求由 `vma_wants_writenotify()` 判断。

<!-- src: P0261-04 -->
- **`vm_flags`**：描述 VMA 的标志。这是一个广泛的话题，详见下文 4.4.1 节。

<!-- src: P0261-05 -->
- **`shared.rb`**：如果由文件提供后备（即引用 `struct address_space` 对象），它是将 VMA 放入地址空间 `i_mmap` 字段所挂区间树的节点对象。详见 4.5 节。

<!-- src: P0261-06 -->
- **`shared.rb_subtree_last`**：与上述 `rb` 节点配合，用于地址空间区间树中的放置。也见 4.5 节。

<!-- src: P0261-07; item continues on next physical page -->
- **`anon_name`**：它与前述 `shared` 对象位于同一个联合体，所以只有映射匿名内存的 VMA 才使用这个字段。它存有描述映射的名称，例如堆、栈等。访问该字段由 `mmap_lock` 信号量串行化；调用相关函数时必须持有该锁。应通过 `anon_vma_name()` 获取此字段；该函数会通过 4.3.4.3 节所述的 `mmap_assert_locked()` 断言锁已持有。它由动态分配的 `struct anon_vma_name` 对象表示，该对象用通用内核引用计数器类型 `struct kref` 封装引用计数，并包含名称字符串本身。`anon_vma_name_alloc()` 分配该对象，`anon_vma_name_get()` 取得一个引用，`anon_vma_name_put()` 释放一个引用；如果引用计数

<!-- page: 262 -->

<!-- src: P0262-01; continuation of P0261-07 -->
降为零，后者就通过 `anon_vma_name_free()` 释放它。只有指定了 `CONFIG_ANON_VMA_NAME`，才支持匿名 VMA 名称。

<!-- src: P0262-02 -->
- **`anon_vma`**：表示连接页簇与 VMA 的对象。由于 VMA 是短暂存在的，而且多个不同的 VMA 可以引用内存中的相同区域，试图直接在页簇中引用 VMA，或在 VMA 中引用页簇，都不切实际。因此使用中间对象 `struct anon_vma` 把两者关联起来。该对象的使用称为内存范围的反向映射，见第 7 章。如果此 VMA 存在这样的映射，该字段就引用相应对象。访问它由 `struct mm_struct->page_table_lock` 串行化，如 4.3.4.1 节所述。

<!-- src: P0262-03 -->
- **`anon_vma_chain`**：进程派生使一个 `anon_vma` 对象可以与多个不同进程关联。为了把它们连起来，`struct anon_vma_chain` 对象通过 `same_vma` 字段挂在这个字段上。详见 4.3.4.1 节。

<!-- src: P0262-04 -->
- **`vm_ops`**：包含 `struct vm_operations_struct` 中定义的操作，为多种操作提供回调；其中也许最值得注意的是 `fault` 字段指定的缺页异常处理程序，以及 `huge_fault` 字段中的大页对应处理程序。这个字段与缺页行为紧密相关，因此将在专门讨论它的第 6 节详细说明。

<!-- src: P0262-05 -->
- **`vm_pgoff`**：如果由文件提供后备，表示在底层文件中的偏移，以基本页为单位。如果是匿名内存，则表示内存最初映射时（即任何 `mremap()` 之前）的“虚拟页偏移”，也就是映射的虚拟地址，以基本页为单位。两种情况下，VMA 内某个地址的页偏移都由 `linear_page_index()` 确定。也存在不同的特殊情况，例如通过 `remap_pfn_range()` 将内核内存映射到用户态；此类特殊映射详见 6.12 节。

<!-- src: P0262-06 -->
- **`vm_file`**：如果由文件提供后备，就引用描述所映射文件的 `struct file` 对象。如果 VMA 描述匿名映射，则为 `NULL`。

<!-- src: P0262-07 -->
- **`vm_private_data`**：供驱动程序和“特殊”映射私有使用的字段。

<!-- src: P0262-08 -->
- **`vm_policy`**：用于跟踪适用于此内存范围的 NUMA“内存策略”，由 `struct mempolicy` 对象定义。如果指定了 `vm_ops->get_policy()` 回调，该回调会取代此字段；`__get_vma_policy()`（经 `get_vma_policy()`）会查找该回调。有关 NUMA 的更多内容见第 10 章。

<!-- src: P0262-09 -->
### 4.4.1 VMA 标志

<!-- src: P0262-10; sentence continues on next physical page -->
VMA 的 `struct vm_area_struct->vm_flags` 字段包含一个位图，位图中的标志描述 VMA 的属性，并决定发生缺页异常时的行为。每一组独特的标志子集都定义一个独立的 VMA，即使两个区域

<!-- page: 263 -->

<!-- src: P0263-01; continuation of P0262-10 -->
紧挨着，只要标志不同也是如此（不计被视为短暂状态的 `VM_SOFTDIRTY`）。还有其他特征会决定一个 VMA 与另一个 VMA 是否等价、能否合并，由 `is_mergeable_vma()` 判断。

<!-- src: P0263-02 -->
下面逐一考察这些标志，它们都声明在 `include/linux/mm.h` 头文件中。为简洁起见，涉及架构专用行为时，仅描述 x86-64。

<!-- src: P0263-03 -->
- **`VM_NONE`**（不是一个标志，而是零值）：表示完全没有指定标志，产生的页表标志等于 `PAGE_NONE`。它等价于绝对没有设置任何标志；在 `protection_map` 中建立 VMA 标志到页表标志的对应时，可用于表示仅以 `VM_SHARED`、`VM_READ`、`VM_WRITE` 和 `VM_EXEC` 为掩码后，四者均未设置的情况。

<!-- src: P0263-04 -->
- **`VM_READ`**：VMA 描述的内存范围允许读取时设置。用 `PROT_READ` 标志映射内存时会设置此字段。

<!-- src: P0263-05 -->
- **`VM_WRITE`**：VMA 描述的内存范围允许写入时设置。用 `PROT_WRITE` 标志映射内存时会设置此字段。

<!-- src: P0263-06 -->
- **`VM_EXEC`**：VMA 描述的内存范围允许执行时设置。用 `PROT_EXEC` 标志映射内存时会设置此字段。

<!-- src: P0263-07 -->
- **`VM_SHARED`**：VMA 描述的内存范围在进程之间共享时设置。设置它时不适用写时复制语义；否则总会适用，内存会映射到零页*。用 `MAP_SHARED` 标志映射内存时会设置此字段。

<!-- src: P0263-08 -->
- **`VM_MAYREAD`**：表示 VMA 描述的内存范围具有可读取的能力，即使当前未设置 `VM_READ`；这意味着以后可能通过 `mprotect()` 等操作改变权限。

<!-- src: P0263-09 -->
- **`VM_MAYWRITE`**：表示 VMA 描述的内存范围具有可写入的能力，即使当前未设置 `VM_WRITE`；这意味着以后可能通过 `mprotect()` 等操作改变权限。如果设置了它，但未设置 `VM_SHARED`，该映射就是写时复制映射：它可以写入却不共享，意味着以后变为可写时要以写时复制方式进行。这一条件由 `is_cow_mapping()` 检查。

<!-- src: P0263-10 -->
- **`VM_MAYEXEC`**：表示 VMA 描述的内存范围具有执行代码的能力，即使当前未设置 `VM_EXEC`；这意味着以后可能通过 `mprotect()` 等操作改变权限。

<!-- src: P0263-11; footnote * -->
*零页是一块始终保持为零的内存。最初让写时复制映射指向这个页，读取便会得到零，而写入时会为该映射实际分配一个专用内存页。

<!-- page: 264 -->

<!-- src: P0264-01 -->
- **`VM_MAYSHARE`**：这个标志有些奇怪：VMA 无法像读、写、执行等保护标志那样，在共享与非共享之间转换。它似乎只对没有 MMU 的架构有意义，在那里把“可以共享”的能力与特定 VMA 关联似乎是必要的。对现代架构来说，它与 `VM_SHARED` 可以互换，因为它只能、也确实只会在 `VM_SHARED` 同时设置时才被设置。

<!-- src: P0264-02 -->
- **`VM_GROWSDOWN`**：表示 VMA 描述的是进程向下增长的栈。对于栈向上增长或两种方向都支持的架构，还定义了 `VM_GROWSUP` 标志。

<!-- src: P0264-03 -->
- **`VM_PFNMAP`**：表示 VMA 描述的内存范围没有 `struct folio` 对象来描述。通常用于把设备内存映射到用户态，常通过 `remap_pfn_range()` 实现。

<!-- src: P0264-04 -->
- **`VM_LOCKED`**：表示 VMA 描述的内存已通过 `mlock()` 锁定。它在锁定 VMA 内的内存之前设置；`mlock` 逻辑本身用它判断正在锁定还是解锁（在 `mlock_pte_range()` 中），其他需要知道这一状态的内核逻辑也会用它，尤其是内存回收：某个页簇在从 LRU 链表移除之前，可能就已成为回收对象（详见 11.2 节）。以这种方式锁定的内存还会被故障调入。

<!-- src: P0264-05 -->
- **`VM_LOCKONFAULT`**：推迟到 VMA 所描述范围发生缺页异常时才对页簇执行 `mlock()`。用户向 `mlock2()` 传入 `MLOCK_ONFAULT`，或向 `mlockall()` 传入 `MCL_ONFAULT`，就会设置它。执行 `mlock()` 而未设置此标志时，指定范围会被故障调入内存；若设置了它，则不会故障调入，由 `populate_vma_page_range()` 保证。

<!-- src: P0264-06 -->
- **`VM_IO`**：表示 VMA 范围映射的是由 I/O 接口而非物理内存提供后备的内存。这表明内核不应访问它，否则可能产生意外副作用。它通常由内存映射 I/O 设备寄存器提供后备，但不一定如此。`remap_pfn_range()` 通常会设置它；该函数又会调用 `remap_pfn_range_notrack()`，并设置 `VM_IO`、`VM_PFNMAP`、`VM_DONTEXPAND` 和 `VM_DONTDUMP`。内核中避免访问此类内存的检查，通常检查这个标志或 `VM_PFNMAP`，两者都会避开。

<!-- src: P0264-07 -->
- **`VM_SEQ_READ`**：表示 VMA 映射的内存将被顺序读取（真正有意义的情况主要是映射文件）。它会增加预读页数（通过 `do_sync_mmap_readahead()`），并在读完之后更积极地回收页（由 `folio_referenced_one()` 检查）。通过 `madvise()` 使用 `MADV_SEQUENTIAL` 标志设置。

<!-- src: P0264-08 -->
- **`VM_RAND_READ`**：表示 VMA 映射的内存将被非顺序、即随机访问（真正有意义的情况主要是映射文件）。此时预读的作用小得多，所以会避免预读，由 `do_sync_mmap_readahead()` 和 `do_async_mmap_readahead()` 保证。通过 `madvise()` 使用 `MADV_RANDOM` 标志设置。

<!-- page: 265 -->

<!-- src: P0265-01 -->
- **`VM_DONTCOPY`**：表示进程派生时不应复制此 VMA。`dup_mmap()` 会检查它；可通过 `madvise()` 使用 `MADV_DONTFORK` 设置，使用 `MADV_DOFORK` 清除；内核也会在不适合派生某些内存范围时设置它。

<!-- src: P0265-02 -->
- **`VM_DONTEXPAND`**：表示不得通过 `mremap()` 扩展此 VMA。对于设备映射内存等扩展后毫无意义的映射，这很有用；`remap_pfn_range()` 确实会设置此标志。

<!-- src: P0265-03 -->
- **`VM_DONTDUMP`**：表示 VMA 描述的内存范围不应出现在核心转储中。可通过 `madvise()` 使用 `MADV_DONTDUMP` 设置，使用 `MADV_DODUMP` 清除；内核也会为不适合纳入核心转储的内存（例如设备内存或秘密内存）设置它，`remap_pfn_range()` 同样会设置它。

<!-- src: P0265-04 -->
- **`VM_WIPEONFORK`**：表示进程派生时应清空 VMA 描述的内存范围，而不是使其与子进程形成写时复制关系。可通过 `madvise()` 使用 `MADV_WIPEONFORK` 设置，使用 `MADV_KEEPONFORK` 清除；内核也会用它阻止派生不适合继承的内存。此标志仅对私有匿名内存有效。

<!-- src: P0265-05 -->
- **`VM_NORESERVE`**：指定不为 VMA 描述的内存范围预留交换空间，但只有超量提交模式（见 4.1 节）不是 `OVERCOMMIT_NEVER` 时才有意义。调用 `mmap()` 时指定 `MAP_NORESERVE` 就会设置它。内核中的交换空间机制详见交换空间一章。

<!-- src: P0265-06 -->
- **`VM_SOFTDIRTY`**：短暂状态标志，表示自上次通过内核软脏功能清除后，VMA 内的内存被写入过。与其他 VMA 标志不同，它不决定两个 VMA 是否相互独立：若两个 VMA 除此标志外完全相同，就可以合并，由 `is_mergeable_vma()` 保证。

<!-- src: P0265-07 -->
- **`VM_ACCOUNT`**：表示 VMA 描述的内存范围计入超量提交的核算（详见 4.1 节），在 `vm_acct_memory()` 中设置。映射是否需要核算由 `accountable_mapping()` 决定：若 VMA 设置了 `VM_WRITE`，但既未设置 `VM_NORESERVE` 也未设置 `VM_SHARED`，就需要核算。计入核算的内存会更新 `/proc/meminfo` 中可见的 `Committed_AS` 统计值。

<!-- src: P0265-08 -->
- **`VM_MIXEDMAP`**：VMA 描述的内存范围中，既有由 `struct folio` 描述的内存，也有 `VM_PFNMAP` 风格的“纯 PFN”映射。它用于支持“特殊”映射的写时复制；有关讨论不属于这里的范围。

<!-- src: P0265-09; item continues on next physical page -->
- **`VM_HUGEPAGE`**：表示 VMA 描述的内存范围已通过 `madvise()` 标为 `MADV_HUGEPAGE`，从而表明该范围适合合并为透明大页（THP）。只有当 `/sys/kernel/mm/transparent_hugepages/enabled` 这一 sysfs

<!-- page: 266 -->

<!-- src: P0266-01; continuation of P0265-09 -->
可调参数设为 `madvise` 时，它才有意义。有关 THP 的更多内容见大页一章。

<!-- src: P0266-02 -->
- **`VM_NOHUGEPAGE`**：与 `VM_HUGEPAGE` 类似，表示 VMA 描述的内存范围已通过 `madvise()` 标为 `MADV_NOHUGEPAGE`，即 THP 功能不应将这段内存合并为大页。详见大页一章。

<!-- src: P0266-03 -->
- **`VM_HUGETLB`**：表示这个 VMA 描述的内存范围是一个 hugetlb 大页内存区域的后备。详见大页一章。

<!-- src: P0266-04 -->
- **`VM_MERGEABLE`**：内核同页合并（KSM）逻辑用它将 VMA 标为可合并。不属于本书讨论范围。

<!-- src: P0266-05 -->
- **`VM_UFFD_MISSING`**：用于跟踪 `userfaultfd` 内存范围中的缺失页。不属于本书讨论范围。

<!-- src: P0266-06 -->
- **`VM_UFFD_WP`**：用于跟踪 `userfaultfd` 内存范围中的写保护页。不属于本书讨论范围。

<!-- src: P0266-07 -->
- **`VM_SYNC`**：文件直接访问（DAX）逻辑用它表示应发生同步缺页异常。DAX 的讨论不属于本书范围。

<!-- src: P0266-08 -->
### 4.4.2 分配与释放

<!-- src: P0266-09 -->
VMA 对象通过 `vm_area_alloc()` 分配；该函数只是通过 `kmem_cache_alloc()` 从 slab 缓存分配对象（slab 详见相关章节），如清单 4-12 所示。

<!-- src: P0266-10; exact source code -->
```text
455  struct vm_area_struct *vm_area_alloc(struct mm_struct *mm)
456  {
457          struct vm_area_struct *vma;
458
459          vma = kmem_cache_alloc(vm_area_cachep, GFP_KERNEL);
460          if (vma)
461                  vma_init(vma, mm);
462          return vma;
463  }
```

<!-- src: P0266-11 -->
清单 4-12：`kernel/fork.c` 中的 `vm_area_alloc()`。

<!-- src: P0266-12 -->
它调用 `vma_init()` 执行初始化，如清单 4-13 所示。

<!-- src: P0266-13; exact source code, continues next page -->
```text
614  static inline void vma_init(struct vm_area_struct *vma, struct mm_struct *mm)
615  {
616          static const struct vm_operations_struct dummy_vm_ops = {};
617
618          memset(vma, 0, sizeof(*vma));
619          vma->vm_mm = mm;
620          vma->vm_ops = &dummy_vm_ops;
```

<!-- page: 267 -->

<!-- src: P0267-01; exact source code continuation -->
```text
621          INIT_LIST_HEAD(&vma->anon_vma_chain);
622  }
```

<!-- src: P0267-02 -->
清单 4-13：`include/linux/mm.h` 中的 `vma_init()`。

<!-- src: P0267-03 -->
该函数将对象清零，把 VMA 所属进程的 `struct mm_struct` 对象赋给它，指定操作均为空的 `dummy_vm_ops`，并初始化 `anon_vma_chain` 链表。

<!-- src: P0267-04 -->
内核如何决定把已分配的 VMA 放在何处、什么操作会触发这一过程，是第 5 章内存映射的主题。

<!-- src: P0267-05 -->
内核通常会尝试操作现有 VMA，以容纳内存映射；这个主题内容足够广泛，因此专设 5.1 节讨论。

<!-- src: P0267-06 -->
VMA 通过 `vm_area_free()` 释放，如清单 5-45 所示。

<!-- src: P0267-07; exact source code -->
```text
484  void vm_area_free(struct vm_area_struct *vma)
485  {
486          free_anon_vma_name(vma);
487          kmem_cache_free(vm_area_cachep, vma);
488  }
```

<!-- src: P0267-08 -->
清单 4-14：`kernel/fork.c` 中的 `vm_area_free()`。

<!-- src: P0267-09 -->
该函数最终通过 slab 函数 `kmem_cache_free()` 将 VMA 内存归还缓存，并通过 `free_anon_vma_name()` 释放已分配的匿名内存映射名称。

<!-- src: P0267-10 -->
### 4.4.3 VMA 布局

<!-- src: P0267-11 -->
VMA 以两种方式关联：其一，通过双向链表连接到所属的 `struct mm_struct`，链表由 `mm_struct` 的 `mmap` 字段为表头，各 VMA 通过 `vm_prev` 和 `vm_next` 字段相连（但未使用 `struct list_head`）。关键是，这个链表按虚拟地址排序。

<!-- src: P0267-12 -->
链表允许线性遍历 VMA，并确定每个 VMA 的前驱和后继，但按特定地址查找时效率不高。高效查找依赖一棵红黑二叉搜索树：树根在 `mm_struct` 的 `mm_rb` 字段，每个 VMA 的 `vm_rb` 字段包含一个树节点。

<!-- src: P0267-13 -->
树以 VMA 的 `vm_end` 字段为键，各 VMA 保证不重叠（在连接它们时会检查）。搜索时，遍历树以寻找 `vm_end` 大于目标起始地址的节点；每次都检查其 `vm_start` 是否小于目标起始地址。

<!-- src: P0267-14; extracted as code, PDF shows ordinary prose -->
来看图 4-15 中的一个 VMA 树示例，其 VMA 范围分别为 `0x0`–`0x500`、`0x500`–`0x1000`、`0x2000`–`0x3000`、`3250`–`3750`、`0x4000`–`0x4500` 和 `0x6000`–`0x7000`。

<!-- page: 268 -->

<!-- src: P0268-01; Figure 4-15 diagram -->
图 4-15 以 `mm_struct` 的 `mmap` 链表和 `mm_rb` 红黑树为起点，连接六个 VMA；横轴是从左至右递增的虚拟地址，刻度从 0 到 7000，每隔 500 标注一次。VMA 在图中的宽度与它们所代表的范围成比例。具体链表／树连线见原页快照。

![PDF 第 268 页图 4-15 原页快照](../images/page-0268-vector-snapshot.png)

<!-- src: P0268-02 -->
**图 4-15：VMA 布局示例**

<!-- src: P0268-03 -->
注意，每个 VMA 都按其代表的范围成比例绘制，并按虚拟地址从左至右递增的顺序排列。

<!-- src: P0268-04 -->
这些 VMA 以 `struct vm_area_struct->vm_end` 为键连接成二叉树，同时还通过 `vm_prev` 和 `vm_next` 彼此组成链表。

<!-- src: P0268-05 -->
### 4.4.4 VMA 插入／移除

<!-- src: P0268-06 -->
清单 4-15 展示内核中的红黑二叉树节点类型 `struct rb_node`。

<!-- src: P0268-07; exact source code -->
```text
5  struct rb_node {
6          unsigned long  __rb_parent_color;
7          struct rb_node *rb_right;
8          struct rb_node *rb_left;
9  } __attribute__((aligned(sizeof(long))));
```

<!-- src: P0268-08 -->
清单 4-15：`include/linux/rbtree_types.h` 中的 `struct rb_node`。

<!-- src: P0268-09 -->
`__rb_parent_color` 字段供红黑树算法使用（超出本书范围，但任何一本好的算法书都会介绍）；`rb_left` 和 `rb_right` 分别指向左、右子树：左子树中的 VMA 的 `vm_end` 小于当前节点，右子树中的则大于它。根对象 `struct rb_root` 只是对 `rb_node` 的封装。

<!-- src: P0268-10 -->
要把新 VMA 插入进程地址空间，需要取得指向父节点的指针（以设置 `__rb_parent_color` 字段），还需要指向 `rb_left` 或 `rb_right` 字段的指针，以确定新节点应放在哪里。

<!-- src: P0268-11 -->
要维护链表，还需要知道一个相邻的 VMA 对象，这恰好是前一个 VMA。有了它，就可以找到插入前的下一个 VMA，更新其连接，并让当前 VMA 指向前一个和后一个 VMA。

<!-- page: 269 -->

<!-- src: P0269-01 -->
清单 4-16 所示的 `find_vma_links()` 函数提供了上述全部信息。

<!-- src: P0269-02; exact source code -->
```text
488  static int find_vma_links(struct mm_struct *mm, unsigned long addr,
489                  unsigned long end, struct vm_area_struct **pprev,
490                  struct rb_node ***rb_link, struct rb_node **rb_parent)
491  {
492          struct rb_node **__rb_link, *__rb_parent, *rb_prev;
493
494          mmap_assert_locked(mm);
495          __rb_link = &mm->mm_rb.rb_node;
496          rb_prev = __rb_parent = NULL;
497
498          while (*__rb_link) {
499                  struct vm_area_struct *vma_tmp;
500
501                  __rb_parent = *__rb_link;
502                  vma_tmp = rb_entry(__rb_parent, struct vm_area_struct, vm_rb);
503
504                  if (vma_tmp->vm_end > addr) {
505                          /* Fail if an existing vma overlaps the area */
506                          if (vma_tmp->vm_start < end)
507                                  return -ENOMEM;
508                          __rb_link = &__rb_parent->rb_left;
509                  } else {
510                          rb_prev = __rb_parent;
511                          __rb_link = &__rb_parent->rb_right;
512                    }
513           }
514
515          *pprev = NULL;
516          if (rb_prev)
517                  *pprev = rb_entry(rb_prev, struct vm_area_struct, vm_rb);
518          *rb_link = __rb_link;
519          *rb_parent = __rb_parent;
520          return 0;
521  }
```

<!-- src: P0269-03 -->
清单 4-16：`mm/mmap.c` 中的 `find_vma_links()`。

<!-- src: P0269-04 -->
该函数接受所属的 `mm_struct`、待连接 VMA 的起始地址 `addr`、待连接 VMA 的独占结束边界 `end`，并输出：

<!-- src: P0269-05 -->
- **`pprev`**：指向紧邻当前 VMA 之前的 `struct vm_area_struct`（VMA）；若插入后它的虚拟地址是进程地址空间中最低的，则为 `NULL`。

<!-- src: P0269-06 -->
- **`rb_link`**：指向父节点中 `rb_left` 或 `rb_right` 字段的指针，新插入节点的指针应放入该字段。

<!-- page: 270 -->

<!-- src: P0270-01 -->
- **`rb_parent`**：指向父节点；若这是地址空间中的第一个 VMA，则为 `NULL`。

<!-- src: P0270-02 -->
函数遍历每个节点，判断其中 VMA 的 `vm_end` 边界是否大于待插入 VMA 的起始地址 `addr`；若是，就应向左遍历。此时现有 VMA 可能与待插入 VMA 重叠：检查它是否在待插入范围结束之后才开始，若不是就报错。

<!-- src: P0270-03 -->
否则向右遍历；无论走哪个方向，都会让 `__rb_link` 指向将要进入的节点。由于循环只在该指针非 `NULL` 时继续，最后它会指向 `NULL`，也就是待插入 VMA 应当放置的位置。

<!-- src: P0270-04 -->
这里有个重要细节：只有向右遍历时才更新前一个 VMA。这样是正确的，因为向右之前并无前驱；一旦向右，父节点必定是最近的前驱，因为其 `vm_end` 小于待插入 VMA，而其左子树中的节点又都小于父节点。

<!-- src: P0270-05 -->
`find_vma_links()` 的使用者有些五花八门：

<!-- src: P0270-06 -->
- **`__insert_vm_struct()`**：`__vma_adjust()` 在拆分 VMA 时以它为辅助函数（详见 5.1 节）。

<!-- src: P0270-07 -->
- **`insert_vm_struct()`**：封装 VMA 插入操作的辅助函数，由一些初始化函数和不属于本书讨论范围的“特殊”映射处理函数 `__install_special_mapping()` 使用。

<!-- src: P0270-08 -->
- **`copy_vma()`**：`mremap()` 逻辑在需要复制 VMA、并在别处插入时使用它。

<!-- src: P0270-09 -->
- **`munmap_vma_range()`**：颇为有趣的是，这也是为遍历 VMA 而调用 `find_vma_links()` 的最常见方式之一。`mmap_region()` 和 `do_brk_flags()` 用它解除现有映射，同时取得插入新 VMA 所需的字段。

<!-- src: P0270-10 -->
无论通过什么方法取得 `find_vma_links()` 返回的各值，最终都是由清单 5-51 所示的 `__vma_link()` 把 VMA“连接”到进程地址空间。

<!-- src: P0270-11; exact source code -->
```text
636  static void
637  __vma_link(struct mm_struct *mm, struct vm_area_struct *vma,
638          struct vm_area_struct *prev, struct rb_node **rb_link,
639          struct rb_node *rb_parent)
640  {
641          __vma_link_list(mm, vma, prev);
642          __vma_link_rb(mm, vma, rb_link, rb_parent);
643  }
```

<!-- src: P0270-12 -->
清单 4-17：`mm/mmap.c` 中的 `__vma_link()`。

<!-- page: 271 -->

<!-- src: P0271-01 -->
该函数把待插入 VMA 同时连接到 VMA 链表和红黑树中。注意，其 `prev`、`rb_link`、`rb_parent` 参数正好对应 `find_vma_links()` 提供的值。

<!-- src: P0271-02 -->
首先通过 `__vma_link_list()` 插入链表，如清单 4-18 所示。

<!-- src: P0271-03; exact source code -->
```text
275  void __vma_link_list(struct mm_struct *mm, struct vm_area_struct *vma,
276                  struct vm_area_struct *prev)
277  {
278          struct vm_area_struct *next;
279
280          vma->vm_prev = prev;
281          if (prev) {
282                  next = prev->vm_next;
283                  prev->vm_next = vma;
284          } else {
285                  next = mm->mmap;
286                  mm->mmap = vma;
287           }
288          vma->vm_next = next;
289          if (next)
290                  next->vm_prev = vma;
291  }
```

<!-- src: P0271-04 -->
清单 4-18：`mm/util.c` 中的 `__vma_link_list()`。

<!-- src: P0271-05 -->
该函数处理当前 VMA 在进程地址空间中地址最低的情况（`prev` 为 `NULL`），并相应地正确更新 `mm_struct->mmap` 字段。

<!-- src: P0271-06 -->
新插入的 VMA、它的前驱（若它是第一个 VMA，则改为 `mm_struct` 对象）以及存在时的后继，都会被更新。

<!-- src: P0271-07 -->
通过 `__vma_link_rb()` 将节点插入红黑树，如清单 4-19 所示。

<!-- src: P0271-08; exact source code, continues next page -->
```text
595  void __vma_link_rb(struct mm_struct *mm, struct vm_area_struct *vma,
596                  struct rb_node **rb_link, struct rb_node *rb_parent)
597  {
598          /* Update tracking information for the gap following the new vma. */
599          if (vma->vm_next)
600                  vma_gap_update(vma->vm_next);
601           else
602                  mm->highest_vm_end = vm_end_gap(vma);
603
604           /*
605           * vma->vm_prev wasn't known when we followed the rbtree to find the
606           * correct insertion point for that vma. As a result, we could not
607           * update the vma vm_rb parents rb_subtree_gap values on the way down.
608           * So, we first insert the vma with a zero rb_subtree_gap value
609           * (to be consistent with what we did on the way down), and then
```

<!-- page: 272 -->

<!-- src: P0272-01; exact source code continuation -->
```text
610           * immediately update the gap to the correct value. Finally we
611           * rebalance the rbtree after all augmented values have been set.
612            */
613          rb_link_node(&vma->vm_rb, rb_parent, rb_link);
614          vma->rb_subtree_gap = 0;
615          vma_gap_update(vma);
616          vma_rb_insert(vma, &mm->mm_rb);
617  }
```

<!-- src: P0272-02 -->
清单 4-19：`mm/mmap.c` 中的 `__vma_link_rb()`。

<!-- src: P0272-03 -->
该函数通过 `vma_gap_update()` 更新 VMA 的子树间隙，并将变化传播到其他节点（存放在各节点的 `rb_subtree_gap` 字段中）。该字段用于确定当前 VMA 或其下方、地址更低的 VMA 区域之间的最大间隙；内存映射逻辑决定新 VMA 的位置时会使用它。第 5 章将详细讨论初始映射如何完成。

<!-- src: P0272-04 -->
实际上，节点由 `rb_link_node()` 插入树中；这是内核通用红黑树实现中负责这一操作的函数。

<!-- src: P0272-05 -->
最后调用 `vma_rb_insert()`，它会启动 `rb_insert_augmented()` 来平衡树，同时传入 `vma_gap_callbacks` 回调对象，以便在平衡过程中维护子树间隙的计算值。

<!-- src: P0272-06 -->
回到 `__vma_link()`：调用它的要么是 `__insert_vm_struct()`，要么是 `vma_link()`。先考察清单 5-50 所示、相对简单的前者。

<!-- src: P0272-07; exact source code -->
```text
666  /*
667   * Helper for vma_adjust() in the split_vma insert case: insert a vma into the
668   * mm's list and rbtree.  It has already been inserted into the interval tree.
669   */
670  static void __insert_vm_struct(struct mm_struct *mm, struct vm_area_struct *
vma)
671  {
672          struct vm_area_struct *prev;
673          struct rb_node **rb_link, *rb_parent;
674
675          if (find_vma_links(mm, vma->vm_start, vma->vm_end,
676                             &prev, &rb_link, &rb_parent))
677                  BUG();
678          __vma_link(mm, vma, prev, rb_link, rb_parent);
679           mm->map_count++;
680  }
```

<!-- src: P0272-08 -->
清单 4-20：`mm/mmap.c` 中的 `__insert_vm_struct()`。

<!-- src: P0272-09 -->
它只是调用 `find_vma_links()`，再根据所得结果通过 `__vma_link()` 连接 VMA，最后增加 `mm_struct->map_count` 字段，以表示又有一个新映射存在。

<!-- src: P0272-10 -->
接着考察清单 4-21 所示的 `vma_link()`。

<!-- page: 273 -->

<!-- src: P0273-01; exact source code -->
```text
645  static void vma_link(struct mm_struct *mm, struct vm_area_struct *vma,
646                          struct vm_area_struct *prev, struct rb_node **rb_link,
647                          struct rb_node *rb_parent)
648  {
649          struct address_space *mapping = NULL;
650
651          if (vma->vm_file) {
652                  mapping = vma->vm_file->f_mapping;
653                  i_mmap_lock_write(mapping);
654           }
655
656          __vma_link(mm, vma, prev, rb_link, rb_parent);
657          __vma_link_file(vma);
658
659          if (mapping)
660                  i_mmap_unlock_write(mapping);
661
662           mm->map_count++;
663          validate_mm(mm);
664  }
```

<!-- src: P0273-02 -->
清单 4-21：`mm/mmap.c` 中的 `vma_link()`。

<!-- src: P0273-03 -->
它同样调用 `__vma_link()`，但还包含处理文件后备 VMA 的逻辑：调用 `__vma_link_file()`，并为包含与该地址空间关联的 VMA 的 `struct address_space->i_mmap` 区间树获取适当的锁。有关内容详见页缓存一章。

<!-- src: P0273-04 -->
最后调用 `validate_mm()`；只有设置了 `CONFIG_DEBUG_VM_RB`，它才会实际工作，验证 VMA 逻辑设置的子树间隙。

<!-- src: P0273-05 -->
移除 VMA 的过程稍复杂一些；第 5 章将深入讨论解除内存映射。不过，这里先考察最终会调用的 `__vma_unlink()`，如清单 5-41 所示。

<!-- src: P0273-06; exact source code -->
```text
682  static __always_inline void __vma_unlink(struct mm_struct *mm,
683                                                  struct vm_area_struct *vma,
684                                                  struct vm_area_struct *ignore)
685  {
686          vma_rb_erase_ignore(vma, &mm->mm_rb, ignore);
687          __vma_unlink_list(mm, vma);
688          /* Kill the cache */
689          vmacache_invalidate(mm);
690  }
```

<!-- src: P0273-07 -->
清单 4-22：`mm/mmap.c` 中的 `__vma_unlink()`。

<!-- src: P0273-08 -->
它首先通过 `vma_rb_erase_ignore()` 从 VMA 树中删除红黑树节点；后者依次调用 `__vma_rb_erase()` 和通用红黑树删除函数 `rb_erase_augmented()`。

<!-- page: 274 -->

<!-- src: P0274-01 -->
接着通过清单 5-42 所示的 `__vma_unlink_list()` 将 VMA 从链表中移除。

<!-- src: P0274-02; exact source code -->
```text
293  void __vma_unlink_list(struct mm_struct *mm, struct vm_area_struct *vma)
294  {
295          struct vm_area_struct *prev, *next;
296
297          next = vma->vm_next;
298          prev = vma->vm_prev;
299          if (prev)
300                  prev->vm_next = next;
301           else
302                  mm->mmap = next;
303          if (next)
304                  next->vm_prev = prev;
305  }
```

<!-- src: P0274-03 -->
清单 4-23：`mm/util.c` 中的 `__vma_unlink_list()`。

<!-- src: P0274-04 -->
它执行与 `__vma_link_list()` 相反的操作：先取得 VMA 前后节点的副本，再将二者直接连起来，绕过被移除的 VMA；同时考虑当前 VMA 可能是地址空间中第一个 VMA 的情况，并相应更新 `mm_struct->mmap`。

<!-- src: P0274-05 -->
最后，通过 `vmacache_invalidate()` 使 VMA 缓存失效；该函数只是增加 `mm_struct->vmacache_seqnum` 序列号。下文将整体讨论 VMA 缓存。

<!-- src: P0274-06 -->
### 4.4.5 VMA 遍历

<!-- src: P0274-07 -->
遍历链表很直接：`struct vm_area_struct` 的 `vm_prev` 和 `vm_next` 字段方便逐项行进，每个 `mm_struct` 的 `mmap` 字段则指定虚拟地址最低的 VMA。

<!-- src: P0274-08 -->
但按地址查找 VMA 更复杂；毕竟我们正是为高效查找建立了整棵红黑树。主要方法是清单 4-24 所示的 `find_vma()`。

<!-- src: P0274-09; exact source code, continues next page -->
```text
2252 /* Look up the first VMA which satisfies  addr < vm_end,  NULL if none. */
2253 struct vm_area_struct *find_vma(struct mm_struct *mm, unsigned long addr)
2254 {
2255          struct rb_node *rb_node;
2256          struct vm_area_struct *vma;
2257
2258          mmap_assert_locked(mm);
2259          /* Check the cache first. */
2260          vma = vmacache_find(mm, addr);
2261          if (likely(vma))
2262                  return vma;
2263
```

<!-- page: 275 -->

<!-- src: P0275-01; exact source code continuation -->
```text
2264          rb_node = mm->mm_rb.rb_node;
2265
2266          while (rb_node) {
2267                  struct vm_area_struct *tmp;
2268
2269                  tmp = rb_entry(rb_node, struct vm_area_struct, vm_rb);
2270
2271                  if (tmp->vm_end > addr) {
2272                          vma = tmp;
2273                          if (tmp->vm_start <= addr)
2274                                  break;
2275                          rb_node = rb_node->rb_left;
2276                  } else
2277                          rb_node = rb_node->rb_right;
2278           }
2279
2280          if (vma)
2281                  vmacache_update(addr, vma);
2282          return vma;
2283 }
```

<!-- src: P0275-02 -->
清单 4-24：`mm/mmap.c` 中的 `find_vma()`。

<!-- src: P0275-03 -->
如上所述，VMA 保存在一棵以独占上界 `vm_end` 为键的树中。该函数只返回地址最低（即第一个）且满足输入地址小于其 `vm_end` 的 VMA；若找不到，就返回 `NULL`。

<!-- src: P0275-04 -->
因此，如果要搜索的是一个地址范围，还必须再检查：该范围的起始地址是否大于返回 VMA 的 `vm_start`。

<!-- src: P0275-05 -->
这种返回方式提供最大灵活性：可以找到大于指定地址的最近 VMA；如果需要，还可通过其 `vm_prev` 字段确定小于指定地址的最近 VMA。

<!-- src: P0275-06 -->
调用该函数时必须持有 `mm_struct->mmap_lock` 信号量的读锁。

<!-- src: P0275-07 -->
第一步是通过 `vmacache_find()` 检查 VMA 缓存，查看其中是否有指定地址对应的 `struct vm_area_struct`（VMA）对象；若有就直接返回。稍后再讨论 VMA 缓存。

<!-- src: P0275-08 -->
如果没有 VMA 缓存条目，就遍历红黑树：从 `mm_struct->mm_rb` 出发，逐个检查节点；若当前节点在目标地址之后结束，就检查地址更低的 VMA，否则检查地址更高的 VMA。

<!-- src: P0275-09 -->
当节点的 `vm_end` 大于目标地址时，它可能实际上包含该地址，因此还要检查其 `vm_start` 是否小于或等于目标地址；若是，便可提前结束。

<!-- src: P0275-10 -->
完成后，通过 `vmacache_update()` 更新 VMA 缓存。

<!-- page: 276 -->

<!-- src: P0276-01 -->
#### 4.4.5.1 VMA 缓存

<!-- src: P0276-02 -->
VMA 缓存就是地址到 VMA 的一个哈希表，保存在每个线程的 `struct task_struct->vmacache` 字段中。

<!-- src: P0276-03 -->
它通过“序列号”与更新后的 VMA 映射保持同步：`mm_struct->vmacache_seqnum` 中维护一个简单整数，每次 VMA 映射更新时都会增加。如果 VMA 缓存的序列号与它匹配，缓存就会失效，不再使用。

<!-- src: P0276-04 -->
VMA 缓存使用的关键数据结构是清单 4-25 所示的 `struct vmacache`。

<!-- src: P0276-05; exact source code -->
```text
34  struct vmacache {
35          u64 seqnum;
36          struct vm_area_struct *vmas[VMACACHE_SIZE];
37  };
```

<!-- src: P0276-06 -->
清单 4-25：`include/linux/mm_types_task.h` 中的 `struct vmacache`。

<!-- src: P0276-07 -->
它维护了一个非常简单的 VMA 对象哈希表，以及前述序列号。表中条目数由 `VMACACHE_SIZE` 定义，而后者由硬编码为 2 位的 `VMACACHE_BITS` 决定，即共有 4 个条目。`VMACACHE_MASK` 以位掩码指定哈希表数组的有效条目。

<!-- src: P0276-08 -->
查找所用的哈希值由清单 4-26 所示的 `VMACACHE_HASH()` 决定。

<!-- src: P0276-09; exact source code -->
```text
19  #define VMACACHE_HASH(addr) ((addr >> VMACACHE_SHIFT) & VMACACHE_MASK)
```

<!-- src: P0276-10 -->
清单 4-26：`mm/vmacache.c` 中的 `VMACACHE_HASH()`。

<!-- src: P0276-11 -->
它只是把地址右移 `VMACACHE_SHIFT` 位；该值设为 `PMD_SHIFT`，在 x86-64 上为 21。这意味着处于同一个 2 MiB 对齐块内的地址都会落到同一个数组条目。这一粒度是根据启发式经验选定的，仍然有用。

<!-- src: P0276-12 -->
VMA 缓存条目由清单 4-27 所示的 `vmacache_find()` 查找。

<!-- src: P0276-13; exact source code, continues next page -->
```text
61  struct vm_area_struct *vmacache_find(struct mm_struct *mm, unsigned long addr)
62  {
63          int idx = VMACACHE_HASH(addr);
64          int i;
65
66          count_vm_vmacache_event(VMACACHE_FIND_CALLS);
67
68          if (!vmacache_valid(mm))
69                  return NULL;
70
71          for (i = 0; i < VMACACHE_SIZE; i++) {
72                  struct vm_area_struct *vma = current->vmacache.vmas[idx];
73
```

<!-- page: 277 -->

<!-- src: P0277-01; exact source code continuation -->
```text
74                  if (vma) {
75  #ifdef CONFIG_DEBUG_VM_VMACACHE
76                          if (WARN_ON_ONCE(vma->vm_mm != mm))
77                                  break;
78  #endif
79                          if (vma->vm_start <= addr && vma->vm_end > addr) {
80                                  count_vm_vmacache_event(VMACACHE_FIND_HITS);
81                                  return vma;
82                            }
83                    }
84                  if (++idx == VMACACHE_SIZE)
85                          idx = 0;
86           }
87
88          return NULL;
89  }
```

<!-- src: P0277-02 -->
清单 4-27：`mm/vmacache.c` 中的 `vmacache_find()`。

<!-- src: P0277-03 -->
先通过 `vmacache_valid()` 确定缓存是否有效；然后从哈希值指定的条目开始，遍历全部条目。若找到包含目标地址的 VMA（不宜缓存排在目标地址之后的 VMA），就返回它；否则返回 `NULL`。

<!-- src: P0277-04 -->
清单 4-28 展示 `vmacache_valid()`。

<!-- src: P0277-05; exact source code -->
```text
41  static bool vmacache_valid(struct mm_struct *mm)
42  {
43          struct task_struct *curr;
44
45          if (!vmacache_valid_mm(mm))
46                  return false;
47
48          curr = current;
49          if (mm->vmacache_seqnum != curr->vmacache.seqnum) {
50                    /*
51                   * First attempt will always be invalid, initialize
52                   * the new cache for this task here.
53                     */
54                  curr->vmacache.seqnum = mm->vmacache_seqnum;
55                  vmacache_flush(curr);
56                  return false;
57           }
58          return true;
59  }
```

<!-- src: P0277-06 -->
清单 4-28：`mm/vmacache.c` 中的 `vmacache_valid()`。

<!-- src: P0277-07; sentence continues on next physical page -->
它先通过 `vmacache_valid_mm()` 检查 VMA 是否属于当前任务的 `mm_struct`，并检查当前任务不是内核线程，然后检查

<!-- page: 278 -->

<!-- src: P0278-01; continuation of P0277-07 -->
缓存与 `mm_struct` 的序列号是否相等。若不等，就重置序列号，并通过 `vmacache_flush()` 清空缓存；后者只是把整个 `vmas` 数组清零。

<!-- src: P0278-02 -->
最后，VMA 缓存通过清单 4-29 所示的 `vmacache_update()` 更新。

<!-- src: P0278-03; exact source code -->
```text
35  void vmacache_update(unsigned long addr, struct vm_area_struct *newvma)
36  {
37          if (vmacache_valid_mm(newvma->vm_mm))
38                  current->vmacache.vmas[VMACACHE_HASH(addr)] = newvma;
39  }
```

<!-- src: P0278-04 -->
清单 4-29：`mm/vmacache.c` 中的 `vmacache_update()`。

<!-- src: P0278-05 -->
## 4.5 页缓存简介

<!-- src: P0278-06 -->
在内核中，所有文件、块 I/O 缓冲区以及其他相关的“可缓存”对象，都保存在内存中的一个关键缓存——页缓存中。这里将简要考察这一主题的基础，以及它与进程内存的关系；更多内容请参见专门讨论页缓存的章节。

<!-- src: P0278-07 -->
通常，所有文件都经由这个缓存处理（直接 I/O 或直接访问 DAX 是例外，二者均不属于本书讨论范围）；内存映射操作和流式读取操作都会从该缓存读取（后者见 `filemap_read()`）。

<!-- src: P0278-08 -->
页缓存中的每个对象都由一个 `struct address_space` 对象描述，映射中的底层页簇通过 `mapping` 字段指向它，如清单 4-30 所示。

<!-- src: P0278-09; exact source code, continues next page -->
```text
402  /**
403   * struct address_space - Contents of a cacheable, mappable object.
404   * @host: Owner, either the inode or the block_device.
405   * @i_pages: Cached pages.
406   * @invalidate_lock: Guards coherency between page cache contents and
407   *   file offset->disk block mappings in the filesystem during invalidates.
408   *   It is also used to block modification of page cache contents through
409   *   memory mappings.
410   * @gfp_mask: Memory allocation flags to use for allocating pages.
411   * @i_mmap_writable: Number of VM_SHARED mappings.
412   * @nr_thps: Number of THPs in the pagecache (non-shmem only).
413   * @i_mmap: Tree of private and shared mappings.
414   * @i_mmap_rwsem: Protects @i_mmap and @i_mmap_writable.
415   * @nrpages: Number of page entries, protected by the i_pages lock.
416   * @writeback_index: Writeback starts here.
417   * @a_ops: Methods.
418   * @flags: Error bits and flags (AS_*).
419   * @wb_err: The most recent error which has occurred.
420   * @private_lock: For use by the owner of the address_space.
```

<!-- page: 279 -->

<!-- src: P0279-01; exact source code continuation -->
```text
421   * @private_list: For use by the owner of the address_space.
422   * @private_data: For use by the owner of the address_space.
423   */
424  struct address_space {
425          struct inode            *host;
426          struct xarray           i_pages;
427          struct rw_semaphore     invalidate_lock;
428          gfp_t                   gfp_mask;
429          atomic_t                i_mmap_writable;
...
434          struct rb_root_cached   i_mmap;
435          struct rw_semaphore     i_mmap_rwsem;
436          unsigned long           nrpages;
437          pgoff_t                 writeback_index;
438          const struct address_space_operations *a_ops;
439          unsigned long           flags;
440          errseq_t                wb_err;
441          spinlock_t              private_lock;
442          struct list_head        private_list;
443          void                    *private_data;
444  } __attribute__((aligned(sizeof(long)))) __randomize_layout;
```

<!-- src: P0279-02 -->
清单 4-30：`include/linux/fs.h` 中的 `struct address_space`。

<!-- src: P0279-03 -->
逐一考察各字段：

<!-- src: P0279-04 -->
- **`host`**：如果此对象指向文件，该字段引用文件的 `struct inode` 对象*。对于页缓存中的非文件对象，它可以为 `NULL`。

<!-- src: P0279-05 -->
- **`i_pages`**：一个可扩展数组（eXtensible array）†，其中存放页缓存映射页簇的 `struct page` 对象指针。它与 `struct folio->index` 字段密不可分；后者指定页簇在页缓存映射中的页偏移，而页簇通过 `mapping` 字段引用该映射。

<!-- src: P0279-06 -->
- **`invalidate_lock`**：读写信号量，用于同步映射的修改，例如读入页缓存（如通过 `read_cache_page_gfp()`）、向其中添加页簇（如通过 `filemap_create_folio()`），或截断时的操作（文件系统通过 `filemap_invalidate_lock()` 获取此锁）。

<!-- src: P0279-07; item continues on next physical page -->
- **`gfp_mask`**：应用于此

<!-- src: P0279-08; footnote * -->
*inode 是包含文件系统对象元数据的数据结构，例如文件大小、访问时间及其他相关信息；它独立于文件在文件系统中的名称和位置。

<!-- src: P0279-09; footnote † -->
†可扩展数组是一种高效存储大量可能稀疏的指针的数据结构，并且可以高效遍历到前后元素。内核对此有大量文档。

<!-- page: 280 -->

<!-- src: P0280-01; continuation of P0279-07 -->
页缓存条目内页簇分配的 GFP 掩码（这些掩码详见物理内存一章 2.6 节）。通常通过 `mapping_gfp_mask()` 访问。`filemap_create_folio()` 分配页缓存页簇时尤其会引用它。

<!-- src: P0280-02 -->
- **`i_mmap_writable`**：一个原子计数，用于判断是否至少有一个可写内存映射（即共享映射）引用此对象。若只有写时复制映射（或者根本没有内存映射），它为 0；更常见的 `MAP_SHARED` 文件映射（例如 VMA 设置 `VM_SHARED`）使它为正，由 `mmap_region()` 中的 `mapping_map_writable()` 设置。共享映射被移除时，`mapping_unmap_writable()` 会减少它。之所以用计数器，是因为多个 VMA 都可能引用该对象，所以部分映射可能为私有，其他映射可能不是；其最终目的是判断用户态能否任意写入底层页簇（`mapping_writably_mapped()` 通过判断此值是否大于零来检查）。它也可能为负，因为 `mapping_deny_writable()` 可以拒绝可写访问（若此值尚未小于或等于零，该函数会失败）。`memfd` 功能在通过指定 `F_SEAL_WRITE` 选项的 `fcntl()` 进行封印／解除封印时会使用它。`mapping_allow_writable()` 可以撤销这一拒绝。

<!-- src: P0280-03 -->
- **`i_mmap`**：指向此可缓存对象的映射所组成的红黑区间树的根。树由 `struct vm_area_struct` 节点（即 VMA）组成，VMA 区间树操作尤其通过 `__vma_link_file()` 使用它。匿名映射则相应地把 VMA 挂在 `struct anon_vma` 对象下。详见 5.1 节。

<!-- src: P0280-04 -->
- **`i_mmap_rwsem`**：保护 `i_mmap` 字段的读写信号量。辅助函数 `i_mmap_lock_write()`、`i_mmap_trylock_write()`、`i_mmap_unlock_write()`、`i_mmap_trylock_read()`、`i_mmap_lock_read()` 和 `i_mmap_unlock_read()` 会操作它。遍历区间树时必须持有读锁，修改它时必须持有写锁。通常由跨多个 VMA 执行操作的内存函数使用，例如 `unmap_mapping_range_tree()`。

<!-- src: P0280-05 -->
- **`nrpages`**：此页缓存条目当前存在于页缓存中的页数。关键是，它不等于文件大小（后者保存在 `struct inode->i_size` 中）。例如，新打开的文件若尚无页进入页缓存，`nrpages` 就为零；此后每次把页读入页缓存，它都会增加。因此，它统计的是 `i_pages` 中包含的页数。它受 `i_pages` 的 xarray 锁保护，并由 `__filemap_add_folio()`、`page_cache_delete()` 等函数操作。

<!-- src: P0280-06 -->
- **`writeback_index`**：指定回写开始的页偏移。回写是把页缓存中修改过的数据写回磁盘等后备存储。文件系统实现会使用它，`write_cache_pages()` 也用它跟踪回写操作直至完成。回写的更多内容见页缓存一章。

<!-- page: 281 -->

<!-- src: P0281-01 -->
- **`a_ops`**：一个 `struct address_space_operations` 对象，指定针对这个页缓存对象执行操作时调用的函数，由底层文件系统指定。若文件系统不需要特殊行为，通常使用通用函数。详见页缓存一章。

<!-- src: P0281-02 -->
- **`flags`**：使用 `enum mapping_flags` 描述的位所组成的位图，用来描述页缓存对象。详见页缓存一章。

<!-- src: P0281-03 -->
- **`wb_err`**：这个对象最近一次发生的回写错误。详见页缓存一章。

<!-- src: P0281-04 -->
- **`private_lock`**：保留给此对象所属文件系统使用的自旋锁。

<!-- src: P0281-05 -->
- **`private_list`**：保留给此对象所属文件系统使用的链表头字段。

<!-- src: P0281-06 -->
- **`private_data`**：保留给此对象所属文件系统使用的 `void` 指针字段。

<!-- src: P0281-07 -->
这个对象充当底层页缓存页簇与 VMA 之间的中介，因为两者都可能短暂存在。不同进程的 VMA 都可能引用它，正如不同页簇都可能映射同一个文件。

<!-- src: P0281-08 -->
存储数据的底层页缓存页簇通过其 `mapping` 字段引用页缓存对象。共享映射（即 `MAP_SHARED`）直接将虚拟地址映射到底层页缓存页簇。

<!-- src: P0281-09 -->
文件后备内存的私有映射（这种映射有些特别，详见第 5 章）要么引用页缓存页簇的只读写时复制映射，要么引用完全独立的匿名页簇；但其 VMA 仍保留在 `i_mmap` 树中。

<!-- src: P0281-10 -->
如果 VMA 由文件提供后备，它的 `struct vm_area_struct->vm_file` 字段就保存对该文件的引用。缺页异常处理机制通过这一字段取得底层 `struct address_space` 对象；内存映射时在 `mmap_region()` 中设置它。

<!-- src: P0281-11 -->
VMA 的 `vm_file` 字段所引用的是 `struct file` 对象；它包含进程打开的文件的元数据，其中最相关的字段是引用 `address_space` 对象的 `f_mapping`。

<!-- src: P0281-12 -->
Linux 虚拟文件系统中的文件关联一个 inode，用于描述文件的元数据（但特别不包含路径）。内核以 `struct inode` 对象表示它；打开的文件则由 `struct file` 描述，后者确实指向具体路径。

<!-- src: P0281-13 -->
文件后备 VMA 必然是通过文件描述符（也就是具体路径上的文件）显式建立的，因此在这里使用 `file` 对象是合理的。`f_mapping` 字段与 `f_inode` 的 `i_mapping` 字段重复；但既然 `file` 对 inode 的引用已有缓存，再缓存映射也有用。通常这个映射恰好等于 `&f_inode->i_data`，但不能总是假定如此。

<!-- page: 282 -->

<!-- src: P0282-01 -->
与页缓存有关、更值得关注的操作发生在缺页异常时（见第 6 节）：它们调用 VMA 的 `struct vm_area_struct->vm_ops->fault()` 处理程序。该处理程序可以由文件系统定制，但更常见的是设为 `filemap_fault()` 函数。

<!-- src: P0282-02 -->
它实际执行文件的“故障调入”，利用 `a_ops` 函数集（一个 `struct address_space_operations` 对象）完成从底层文件读取数据和向其回写所需的实际工作。

<!-- src: P0282-03 -->
页缓存有一个有趣之处：从磁盘读取数据时，用户很可能需要访问的并不只有第一页；而底层块设备也未必针对这种粒度的数据获取作了优化。因此，预读是合理的，也就是读入页缓存的数据量超过本次请求量。

<!-- src: P0282-04 -->
即使页缓存条目暂时用完，继续保留它们也有好处：从页缓存读取文件数据明显快于从硬盘读取，也显著快于从 SSD 或 NVMe 等更快的存储设备读取。

<!-- src: P0282-05 -->
因此，内核非常倾向于尽可能缓存文件数据，并将其保存在页缓存中；同时，若内存压力下其他用途需要内存，也要使这些内存能够通过回收方便地释放。

<!-- src: P0282-06 -->
内存释放由回收机制控制（详见回收一章）；究竟优先释放什么，则由页簇在相应 LRU 链表中的位置决定（详见 11.2 节）。

<!-- src: P0282-07 -->
`address_space` 对象由文件系统的超级块分配。超级块是描述整个文件系统的元数据，由 `struct super_block` 表示；分配通过 `struct super_operations->alloc_inode()` 实现。

<!-- src: P0282-08 -->
`address_space`（包括其 `a_ops`）由文件系统本身设置。例如，ext4 在 `__ext4_iget()` 中初始化 inode，并通过 `ext4_set_aops()` 设置 `a_ops`。

<!-- src: P0282-09 -->
这里的介绍只是走马观花；页缓存的内容多到值得单独写成一章，因此更详细的分析请参见该章。

<!-- src: P0282-10 -->
## 4.6 每进程内存管理统计计数器

<!-- src: P0282-11 -->
内存管理统计信息对用户至关重要，因为它们是判断系统内存状态的主要手段。这些计数器跟踪多个不同方面，均可通过 procfs 等接口访问（详见 14.5 节）。

<!-- src: P0282-12 -->
每进程内存管理的关键计数器如下：

<!-- src: P0282-13 -->
- **`MM_FILEPAGES`**：统计包含文件后备数据的常驻页，不包括由 shmem 内存提供后备的页（见下文）。

<!-- src: P0282-14 -->
- **`MM_ANONPAGES`**：统计常驻匿名内存。

<!-- page: 283 -->

<!-- src: P0283-01 -->
- **`MM_SWAPENTS`**：统计匿名交换空间条目的数量，即当前已换出的页数。

<!-- src: P0283-02 -->
- **`MM_SHMEMPAGES`**：统计包含 shmem 文件后备数据的常驻页，例如 tmpfs 和共享“匿名”映射。

<!-- src: P0283-03 -->
这些数值共有 `NR_MM_COUNTERS` 个，保存在一个匿名枚举中。

<!-- src: P0283-04 -->
数值本身存放在两个地方：每线程的 `struct task_rss_stat` 状态，位于 `struct task_struct->rss_stat`；以及每进程地址空间专用的 `struct mm_rss_stat` 状态，位于 `mm_struct->rss_stat`。

<!-- src: P0283-05 -->
为什么需要两个不同位置？因为这些计数器属于虚拟地址空间，却可能由多个线程更新，而且每个线程都可能并发更新。

<!-- src: P0283-06; note -->
**注意：**在 Linux 中，每个单独的线程都被视为不同的进程；它们各有独立的 `struct task_struct` 对象，却共享同一个 `mm_struct`。

<!-- src: P0283-07 -->
为了避免激烈的锁争用，更新先写入每线程数值，每经过 `TASK_RSS_EVENTS_THRESH` 个事件才将其“冲刷”到每地址空间数值中。

<!-- src: P0283-08 -->
清单 4-31 展示 `struct task_rss_stat` 类型。

<!-- src: P0283-09; exact source code -->
```text
53  /* per-thread cached information, */
54  struct task_rss_stat {
55          int events;     /* for synchronization threshold */
56          int count[NR_MM_COUNTERS];
57  };
```

<!-- src: P0283-10 -->
清单 4-31：`include/linux/mm_types_task.h` 中的 `struct task_rss_stat`。

<!-- src: P0283-11 -->
计数器直接存储在 `count` 数组中，`events` 跟踪已发生事件的数量，以便按每批 `TASK_RSS_EVENTS_THRESH` 个事件限制更新频率，如清单 4-32 所示。

<!-- src: P0283-12; exact source code -->
```text
60  struct mm_rss_stat {
61          atomic_long_t count[NR_MM_COUNTERS];
62  };
```

<!-- src: P0283-13 -->
清单 4-32：`include/linux/mm_types_task.h` 中的 `struct mm_rss_stat`。

<!-- src: P0283-14 -->
这里维护原子计数器，因为各个线程都会更新 `count`，原子值使这些更新彼此同步。

<!-- src: P0283-15 -->
`inc_mm_counter_fast()` 和 `dec_mm_counter_fast()` 分别增加和减少计数器，二者都把实际操作交给清单 4-33 所示的 `add_mm_counter_fast()`。

<!-- src: P0283-16; exact source code, continues next page -->
```text
194  static void add_mm_counter_fast(struct mm_struct *mm, int member, int val)
195  {
196          struct task_struct *task = current;
197
```

<!-- page: 284 -->

<!-- src: P0284-01; exact source code continuation -->
```text
198          if (likely(task->mm == mm))
199                  task->rss_stat.count[member] += val;
200           else
201                  add_mm_counter(mm, member, val);
202  }
```

<!-- src: P0284-02 -->
清单 4-33：`mm/memory.c` 中的 `add_mm_counter_fast()`。

<!-- src: P0284-03 -->
注意，如果所访问的内存属于并非当前进程的 `mm_struct` 对象，该函数就回退到 `add_mm_counter()`；后者直接增加 `mm_struct->rss_stat` 的值。

<!-- src: P0284-04 -->
检查每线程数值是否该冲刷到每地址空间数值的函数是 `check_sync_rss_stat()`；它在 `handle_mm_fault()` 中调用，也就是缺页异常处理过程的起始阶段。

<!-- src: P0284-05; note -->
**注意：**只有指定 `SPLIT_RSS_COUNTING` 指令时才会这样，而它又只在指定 `USE_SPLIT_PTE_PTLOCKS` 时才会被指定；x86-64 满足这一条件。并非所有可能更新统计值的途径都会同步 RSS 统计。例如，内核的零复制 TCP 接收实现通过 `vm_insert_pages()` 将数据放入内存，完全不会更新 RSS 统计值。

<!-- src: P0284-06 -->
清单 4-34 展示 `check_sync_rss_stat()`。

<!-- src: P0284-07; exact source code -->
```text
208  static void check_sync_rss_stat(struct task_struct *task)
209  {
210          if (unlikely(task != current))
211                  return;
212          if (unlikely(task->rss_stat.events++ > TASK_RSS_EVENTS_THRESH))
213                  sync_mm_rss(task->mm);
214  }
```

<!-- src: P0284-08 -->
清单 4-34：`mm/memory.c` 中的 `check_sync_rss_stat()`。

<!-- src: P0284-09 -->
该函数只是增加当前任务的 `struct task_rss_stat.event` 值；如果它超过阈值 `TASK_RSS_EVENTS_THRESH`，就调用清单 4-35 所示的 `sync_mm_rss()`。

<!-- src: P0284-10; exact source code -->
```text
181  void sync_mm_rss(struct mm_struct *mm)
182  {
183          int i;
184
185          for (i = 0; i < NR_MM_COUNTERS; i++) {
186                  if (current->rss_stat.count[i]) {
187                          add_mm_counter(mm, i, current->rss_stat.count[i]);
188                          current->rss_stat.count[i] = 0;
189                    }
190           }
191          current->rss_stat.events = 0;
192  }
```

<!-- page: 285 -->

<!-- src: P0285-01 -->
清单 4-35：`mm/memory.c` 中的 `sync_mm_rss()`。

<!-- src: P0285-02 -->
该函数直接遍历各个 MM 计数器，并通过 `add_mm_counter()` 将数值设到 `mm_struct->rss_stat` 中。

<!-- src: P0285-03 -->
这些计数器通过 `/proc/$pid/status` 等接口向用户输出内存使用统计。必须注意，由于上述限速机制，每个线程的这些数值最多可能有 `TASK_RSS_EVENTS_THRESH` 页的误差；在 x86-64 上，例如最多为 256 KiB。

<!-- src: P0285-04 -->
因此，对于线程极多的进程，这些数值可能相当不可靠；如果需要绝对准确，应使用 `/proc/$pid/smaps_rollup` 等替代接口。读取这些数值的 procfs 接口详见 14.5 节。

<!-- src: P0285-05; note -->
**注意：**自内核 6.2 起，这些数值的误差已得到改善，见提交 `f1a7941243c1`（`mm: convert mm's rss stats into percpu_counter`）。
