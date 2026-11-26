<!-- page: 224 -->

# 4

## 进程内存

我们已经考察了内核如何管理物理内存以及映射虚拟内存。这为探索 Linux 内存管理器中 arguably 最重要的领域——进程内存——奠定了基础。这是进程分配、释放、映射和取消映射内存的方式，更重要的是，这是用户态进程与内存交互的全部机制。

鉴于内核存在的意义在于为用户态提供抽象（换句话说：为用户态进程提供抽象），因此，为了深入理解内存管理整体，理解这些关键接口至关重要。

我们在清单 4-1 中考察了一个简单的用户态程序，该程序分配并释放系统内存。

```text
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
int main(void)
{
```

<!-- page: 225 -->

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

清单 4-1: mmap 和 munmap 的简单使用

请注意，我们使用 mmap() 而不是 malloc()，因为后者使用用户态分配器，偶尔与内核交互以获取内存，而前者直接将内存映射到用户态进程中，这可能由内核物理分配器分配的匿名*页支持。我们指定 MAP_PRIVATE 和 MAP_ANONYMOUS 标志，因此期望被分配匿名物理页。

我们可以使用 /proc/$pid/smaps† procfs 接口来观察虚拟内存布局。检查清单 4-1 在 mmap() 调用后的情况，在此实例中，该调用返回了指向 0x7ffff7fbf000 的指针，如清单 4-4 所示。

```text
$ cat /proc/$PID/smaps
7ffff7fbf000-7ffff7fc4000 rw-p 00000000 00:00 0
Size:                 20 kB
Rss:                   0 kB
Listing 4-2: /proc/$PID/smaps output after mmap() of 0x7ffff7fbf000
```

我们可以看到包含我们指针的内存区域存在，但这里有些奇怪——“RSS”是“Resident Set Size”（常驻集大小）的缩写，它指示实际分配了多少内存，但它报告为 0 字节，即没有分配任何内存（注意请求的 20,000 字节已按页对齐为 20 KiB，即 20,480 字节）。这是怎么回事？

答案分两部分——首先，如果 /proc/$pid/smaps 指的不是实际的页表和物理页，那它们指的是什么？答案是虚拟内存区域（Virtual Memory Areas, VMAs）——这些是共享特征（例如权限、标志等）的连续内存块，由 struct vm_area_struct 类型描述。

其次，也是更重要的是，从用户态的角度看内存已被分配，但从内核的角度看既未分配也未映射，这是如何可能的？答案源于这样一个事实：内核可以决定当硬件缺页异常发生时发生什么。当访问未映射的内存或发生被页标志禁止的操作时，会触发缺页异常

*. “匿名”页是指由物理内存而非文件支持的页。 †. 我们将在后续章节中详细介绍内存相关的 procfs 接口。

<!-- page: 226 -->

（例如写入标记为只读的内存），并且关键在于，内核可以捕获并处理这些异常，在适当时纠正问题并恢复进程。

因此，将内存分配延迟到进程首次尝试访问它的时候成为可能。当这种情况发生时，会发生缺页异常，内核可以访问进程的 struct mm_struct 对象（该对象描述其地址空间并包含其所有 VMA），检查是否存在包含被访问地址的 VMA，然后分配所需的物理后备内存和任何页表，将它们指向后备页并恢复进程。这种技术被称为按需调页（demand paging）。

按需调页的概念是内核严重依赖的一个概念。另一个是写时复制（Copy-on-Write, CoW）。这是将读写内存映射映射为只读，当写入时发生缺页异常时，底层页被复制，因此称为“写时复制”。

这对于加速进程 fork 很有用，因为我们只需建立到父进程的 CoW 映射，而完全避免复制任何底层内存，但在分配内存时也很有用。

早期，内核建立一个零页，这只是一个所有内容都设置为零的页。当映射私有内存时，内核可以简单地将内存映射为指向零页的 CoW——读取时该内存将读取零，写入时它将被复制，从而建立实际分配的内存。

内存映射可以仅映射底层物理内存（匿名映射）或底层文件。我们将前者描述为匿名支持（anonymous-backed），后者描述为文件支持（file-backed）。

如果匿名内存具有 PG_swapbacked 页簇标志，它就可以被“换出”（swapped out），此时映射将不关联任何页簇，数据将被写入磁盘，并在缺页异常时再次“换入”（swapped in）。关于交换内存的更多细节将在交换内存章节中介绍。

## 4.1 过度提交

分配比系统中实际安装的内存更多的内存的能力（将实际的映射和分配推迟到访问时）被称为过度提交（overcommit）。内核通过 vm.overcommit_memory 可调参数设置，并由内核在 __vm_enough_memory() 中检查，允许三种不同的过度提交模式：

- OVERCOMMIT_GUESS (0) – 默认 – 如果进程尝试分配明显荒谬数量的内存，即超过总安装 RAM 和交换空间之和，则禁止该分配，否则允许。

- OVERCOMMIT_ALWAYS (1) – 不执行任何检查，允许所有分配。这在已知将进行大量分配但大部分保持稀疏的情况下可能有用。

- OVERCOMMIT_NEVER (2) – 试图完全避免过度提交。系统允许分配的虚拟内存总量在 vm_commit_limit() 中计算，并由 vm.overcommit_kbytes 或 vm.overcommit_ratio VM 可调参数指定。任何时刻允许的最大分配量是可用交换空间总量加上 vm.overcommit_kbytes 或所有非 hugetlb RAM 的 vm.overcommit_ratio%。此限制可以在 /proc/meminfo 中作为 CommitLimit 观察到。请注意，通过 vm.admin_reserve_kbytes 可调参数为 root 操作预留了额外空间，并且通过 vm.user_reserve_kbytes 为用户态进程预留空间，以确保系统恢复始终可以发生。

<!-- page: 227 -->

这里的一个关键区别是，在 OVERCOMMIT_GUESS 模式下，检查是针对正在分配的内存量进行的，而在 OVERCOMMIT_NEVER 模式下，检查是针对系统的总已提交内存大小进行的，即所有进程分配的虚拟内存量，但不一定由内核物理分配/映射。

例如，调用 mmap() 或 malloc() 分配 1 GiB 的 RAM 会使已提交内存增加 1 GiB，而不一定增加物理内存使用量。此值可以在 /proc/meminfo 中作为 Committed_AS 观察到，该值存储在每 CPU计数器 vm_committed_as 中。

**注意** 每 CPU 计数器是一种在 CPU 之间高效累积计数器的机制，同时允许等于计数器批处理大小的一定程度的误差，更多详情请参见 lib/percpu_counter.c。

这里有一个重要的注意事项 – 任何以无法触发按需分页（demand paging）方式分配的内存，例如 PROT_NONE 或 PROT_READ（不带 PROT_WRITE），不会贡献到任何提交统计中，因为如果写入该内存，将导致段错误（segfault）。

**注意** 此外，设置了 MAP_NORESERVE 标志的 mmap() 内存也不贡献到提交统计中，但在 OVERCOMMIT_NEVER 模式下不尊重此标志，因此仅在 OVERCOMMIT_GUESS 模式下有意义且有用，在该模式下甚至不执行基本的总 RAM 和交换空间检查（此规则的一个例外是 hugetlb 映射，但这些超出了本讨论的范围）。

```text
However memory mapped this way will show up in /proc/$PID/status
VmSize and VmPeak statistics. This is checked via security_vm_enough_memory_mm()
(which in turn calls __vm_enough_memory()) which is typically either invoked via
accountable_mapping() or shmem_acct_size().
```

请注意，没有哪种模式能阻止按需分页，这是 Linux 系统的一个关键组成部分 – 当进程 fork 时，fork 进程的内存使用写时复制（Copy-on-Write, CoW）机制与子进程共享，该机制将复制的页标记为只读，同时仍指向底层物理页，从而允许子进程内存仅在更改时才单独分配。如果每次都必须实际复制内存，这个基本操作会慢得多。

让我们采用清单 4-1 并将其更新为写入第一页，如清单 4-3 所示。

```text
#include <stdio.h>
```

<!-- page: 228 -->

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

清单 4-3：mmap 触摸页然后 munmap

我们现在可以看到，内存的第一页已经被分配，并且观察二进制的 /proc/$PID/pagemap 接口表明它已如预期被映射，如清单 4-4 所示。

```text
$ cat /proc/$PID/smaps
7ffff7fbf000-7ffff7fc4000 rw-p 00000000 00:00 0
Size:                 20 kB
Rss:                   4 kB
```

清单 4-4：mmap() 和触摸第一页后的 /proc/$PID/smaps 输出

因此总结一下 – 每个进程都有一个 struct mm_struct 对象描述其地址空间，其中包含一组 struct vm_area_struct 对象，描述不同的虚拟分配（称为 VMA）。当虚拟分配内存时，不一定分配物理内存或将其映射到虚拟地址空间，因为这可以通过缺页异常推迟到访问时，这一过程称为按需分页。

让我们更详细地检查这些概念中的每一个，但首先退后一步，整体查看用户态分配，如 图 4-1 所示。

![Vector illustrations or tables on PDF page 228](../images/page-0228-vector-snapshot.png)

<!-- page: 229 -->

## 4.2 从宏观视角看用户态内存

```text
mm_struct                                                          mm_struct
vma     vma                vma                    vma                   vma                    vma                    vma
avc      avc            avc      avc               file                  file                   file                   avc
anon_vma               anon_vma                       address_space                     address_space            anon_vma
folio             folio      folio           folio         folio         folio                folio             folio      folio
Data      Data         Data      Data           Data         Data         Data                Data              Data      Data
PTE                    PTE                    PTE                 PTE                                PTE
PMD                    PMD                    PMD                                        PMD
PUD                                PUD                                        PUD
P4D                                                               P4D
PGD                                                               PGD
VA                       VA                       VA               VA                       VA                       VA
```

图 4-1：用户态内存分配概览

### 请注意：

A

###

### 表示 B 是声明在 A 中的一个列表的成员。

B

A

###

### 表示 B 是以 A 为根的红色/黑色树中的一个节点。

B

### 4.2.1 描述用户态内存

### 这张图乍一看可能有些令人望而生畏，因此让我们逐一检查每个元素：

![Vector illustrations or tables on PDF page 229](../images/page-0229-vector-snapshot.png)

<!-- page: 230 -->

struct mm_struct – 这是描述进程整个地址空间的核心数据结构，其中最显著的是包含一个虚拟内存区域（Virtual Memory Areas，简称 VMAs）的列表和一个区间树*，这些 VMA 描述了每个有效的用户态内存范围。详见第 4.3 节。

struct vm_area_struct (VMAs) – 这是整个内存管理子系统中最重要的数据结构之一，描述了有效的用户态虚拟内存范围及其属性。访问由 VMA 描述的范围内的内存是有效的，而访问该范围之外的内存则是无效的。详见第 4.4 节。

struct anon_vma_chain – 虚拟内存处于不断变化的状态——VMA 经常被拆分和扩展，进程被 fork 并获取其父进程页簇的写时复制映射，然而在整个过程中，我们必须跟踪页簇属于哪个 VMA，反之亦然。因此，VMA 和底层页簇之间存在多对多的映射关系。鉴于每个匿名（即非文件支持的）内存块都由一个 anon_vma 描述，我们需要一个对象将这些 anon_vma 和 VMA “粘合”在一起——anon_vma_chain 对象就是这种粘合剂。这在第 7 章中有详细描述。

struct file – 单个文件可以从多个不同的进程进行映射。

当文件在进程中打开时，file 对象描述该打开的文件，并且对于文件支持的内存映射而言，它引用了描述支持该文件的页簇的底层 address_space。因此，file 对象类似于 anon_vma_chain 对象，因为它在文件页簇和 VMA 之间提供了多对多映射的“粘合剂”，但由于每个进程对每个打开的文件只拥有一个且仅拥有一个 file 对象，且文件支持的 VMA 不像匿名 VMA 那样受到相同的拆分和扩展影响，因此其复杂性较低。详见第 4.5 节。

struct anon_vma – 构成匿名内存映射的每个页簇都需要能够回溯到与其关联的 VMA，这是通过页簇的 mapping 字段实现的。它们所引用的对象是 anon_vma，它将所有此类页簇分组在一起。该对象与 anon_vma_chain 一起构成了从页簇到 VMA 的反向映射。详见第 7 章。

struct address_space – 描述驻留在页缓存中的元素，页缓存是文件或块设备缓冲区等其他“可缓存”对象的内存中缓存表示。构成页缓存条目的页簇必须能够回溯引用其所属的 VMA，该对象提供了使它们能够这样做的“粘合剂”。与 anon_vma 对象一样，这些对象通过 mapping 字段引用其 address_mapping。详见第 4.5 节。

*. 区间树是一种红色/黑色树，旨在高效地定位包含区间内某个值的元素。

<!-- page: 231 -->

struct folio – 描述由物理分配器提供的单个基础内存页或它们的复合聚合体的元数据。详见第 2.2 节。

数据页（Data pages）– 这些是包含实际数据（被虚拟映射和内核元数据结构引用）的底层物理内存基础页。

页表（Page tables，PGD - PTE）– 这些是稀疏数据结构，在 x86-64 架构中每个占用一个基础内存页，提供虚拟地址和物理地址之间的映射。关于页表结构的详细检查，请参阅前一章。

虚拟地址（Virtual Addresses，VAs）– 这些是用户态中所有程序员熟悉的内存地址，也是所有其他内存管理机制的最终结果。

我们将在本章的其余部分中，对上述引用的每个进程内存特定的元数据结构进行非常详细的描述。

## 4.3 进程地址空间

每个进程的内存状态都存储在 struct mm_struct 对象中。这些对象包含了内核描述用户态进程虚拟内存地址空间所需的所有信息，并通过进程状态对象 struct task_struct 的 mm 字段进行引用。

内核线程不需要用户空间映射，但每次调度内核线程时刷新 TLB 都是低效的，因此内核使用了一种被称为惰性 TLB（lazy TLB）的技巧，该技巧在内核中存在了很长时间。这种机制将之前调度的任务的 struct mm_struct 对象存储在 active_mm 字段中，而不是 mm 字段，后者被设置为 NULL*。由于硬件中已加载了来自该进程的页表映射和 PGD，因此至关重要的一点是增加引用计数器并标记我们依赖于该映射保持有效。这由调度器在 context_switch() 中执行，如清单 4-5 所示。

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

*. 情况并非总是如此，因为内核线程实际上可以通过 kthread_use_mm() “借用”一个完整的 struct mm_struct，但大多数时候内核线程不会这样做。

<!-- page: 232 -->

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
Listing 4-5: kernel/sched/core.c: context_switch()
```

struct mm_struct 的引用计数（维护在原子字段 mm->mm_count 中）由 mmgrab() 递增，由 mmdrop() 递减。指示惰性 TLB 状态的架构特定机制由 enter_lazy_tlb() 执行。

然而，mm_struct 的主要目的是存储进程虚拟内存地址空间的状态，最基础的是指向其 PGD 表的指针（这是硬件中虚拟内存映射根节点物理地址分配的虚拟等价物）、其所有 VMA 的集合（稍后将详细讨论）以及重要的锁。

由于该数据结构包含大量字段，为了保持重点，我们仅检查清单 4-6 中显示的核心字段。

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
Listing 4-6: include/linux/mm_types.h: Simplified struct mm_struct
```

### 检查每个字段：

- mmap – 指向地址空间中的第一个 VMA，这些 VMA 通过 vm_area_struct->vm_prev 和 vm_next 指针连接成一个链表。mm_struct 中的 VMA 按排序顺序保存，因此该 VMA 也是进程地址空间中地址最低的 VMA。

### - mm_rb – 用于在搜索操作期间高效遍历 VMA 的 red/black 树的根节点。

<!-- page: 235 -->

- vmacache_seqnum – 用于跟踪当前 VMA 缓存是否有效的“序列号”。这些缓存按线程保存在 struct task_struct->vmacache 字段中，其有效性取决于该字段自身的序列号是否与此序列号匹配。有关 VMA 缓存的更多信息，请参阅第 4.4.5 节。

- get_unmapped_area – 用于在进程地址空间中查找未映射内存的默认方法，适用于未指定特定虚拟内存区域（VMA）的文件后备映射，以及所有非共享的匿名映射。对于 x86-64，该值在 arch_pick_mmap_layout() 中设置，通常将其设置为 arch_get_unmapped_area_topdown()。我们将在第 4.4 节中对此进行更详细的探讨。

- mmap_base – 如果未指定固定地址，则 mmap() 分配将从该最小地址开始执行。该值在 setup_new_exec() 中设置，后者进而调用 arch_pick_mmap_layout()，然后在 x86-64 的情况下调用 arch_pick_mmap_base()。这是一个在地址空间中设置得相对较高的值，以避免进程的 data 段（通过 brk() 系统调用扩展），但又足够低，以避免从高地址分配并向下增长的栈。出于安全原因，该值通常也是随机化的。

- task_size – 进程可占用的最大虚拟内存大小。对于 x86-64 与 4 页表层级 128 TiB（小于 4 KiB），与 5 页表 64 PiB（小于 4 KiB），即等于 TASK_SIZE有关页表映射的更多信息，请参阅虚拟内存章节。

- highest_vm_end – 地址空间中所含 VMA 的最大排他上界，即虚拟映射的“结束”位置。在诸如 __vma_link_rb()、__vma_adjust() 和 detach_vmas_to_be_unmapped() 等函数中更新。

- pgd – 地址空间最高阶页表的虚拟映射，即页全局目录（PGD）。所有页表操作均相对于此进行。

- mm_users – 有关 mm_struct 引用计数的说明，请参见第 4.3.1 节。

- mm_count – 有关 mm_struct 引用计数的说明，请参见第 4.3.1 节。

- pgtables_bytes – 原子值，指示地址空间中 PTE 页表所占用的字节数。通过 mm_pgtables_bytes() 访问，通过 mm_inc_nr_ptes() 递增，并通过 mm_dec_nr_ptes() 递减。例如，它由 pmd_install() 递增，并由 free_pte_range() 递减。

```text
• map_count – A count of the number of VMAs contained within the
mm_struct. This is incremented in vma_link(), __insert_vm_struct()
and dup_mmap() and decremented in __vma_adjust() and
detach_vmas_to_be_unmapped().
```

<!-- page: 236 -->

- page_table_lock – 两个最重要的用户空间内存锁之一，表面上用于保护那些不具备细粒度锁的页表，但实际上保护着许多其他机制。下文将对此进行更详细的讨论。

- mmap_lock – 两个最重要的用户空间锁之一，实际上是一个 read/write 信号量。关于此主题的后续章节将对此进行详细讨论，同时也涉及 page_table_lock。

- mmlist – 一个 struct list_head 节点，用于维护一个 mm_struct 对象的链表，该链表由 init_mm->mmlist 维护，并由 mmlist_lock 保护。它被交换空间逻辑使用，并在交换空间章节中进行了更详细的讨论。

- def_flags – 指定应用于所有 VMA 的默认 VMA 标志。这主要被 mlock() 功能用于指定 VM_LOCKED 当用户调用 mlockall() 与 MCL_FUTURE 标志位，用于锁定所有新分配的映射（此操作在 apply_mlockall_flags()，参见 sec- tion 8.2.1 有关此特定默认标志用法的更多详细信息）。此标志应用于核心映射函数 do_brk_flags() 和 do_mmap().

- write_protect_seq – 用于保护页写保护操作的锁，例如用于写时复制（COW）操作（在 copy_page_range() 中用于复制页表映射），并在 lockless_pages_from_mm() 的无锁路径中被 GUP 检查。

- flags – 包含一个标志位图，用于描述 mm_struct 的属性，相关内容将在第 4.3.5 节中讨论。

- owner – 指示由哪个进程（由 struct task_struct 表示）“拥有”此虚拟地址空间。仅当通过 CONFIG_MEMCG，并由 mm_init_owner()（设置为进程 mm_init），由 mm_clear_owner（用于 copy_process）并通过 mm_update_next_owner()（在 execve() 在 exec_mmap）以及退出时 exit_mm()).

- cpu_bitmap – 由 mm_cpumask() 使用，提供一个 cpumask_t 类型的位图，指示该 mm_struct 亲和于哪些 CPU。特别用于 TLB 逻辑，以确定哪些核心实际上需要针对某个进程执行 TLB 缓存操作。

### 4.3.1 mm_struct 引用计数

如上所述，struct mm_struct 对象中存在两个引用计数——mm_users 和 mm_count。下面逐一考察：

#### 4.3.1.1 mm_users 由 mmget() 递增（或者，如果我们谨慎地检查是否已经到达零用户，则使用 mmget_not_zero()），并由 mmput() 递减（或者，可选地，通过 mmput_async() 异步递减。）

<!-- page: 237 -->

它统计指向进程地址空间的用户态引用数量。如果此值非零，则 mm_count 也必然非零（即整个用户空间计为 1 个 mm_count）。

当此引用计数达到零时，所有用户态特定的元数据以及所有用户态映射都会通过 __mmput() 被拆除。重要的是，内核映射仍然存在，整个对象也依然存在，mm_count 仅仅被递减；只有当 mm_count 也达到零时，整个对象才会被拆除（见下文）。

递增此引用计数的其他使用者可能包括：通过 copy_process() 调用 copy_mm() 进而调用 mmget() 的 fork 出的进程；通过 kernel_move_pages() 在节点间移动页面的 move_pages() 系统调用；以及许多其他使用者，通常是通过 get_task_mm() 和 access_process_vm() 函数。

#### 4.3.1.2 mm_count 由 mmgrab() 递增，并由 mmdrop() 递减。

它统计指向进程地址空间的内核引用数量（重要的是，包括进程本身，即其 struct task_struct 对象）。

当进入惰性 TLB 模式时，引用计数会递增。这发生在内核进程重用现有的进程地址空间映射而不换出其 PGD（这涉及昂贵的 TLB 失效操作）时，或者发生在诸如退出进程的任务需要拆除某些结构但需暂时保留 mm_struct 的情况下，例如在 exit_mm() 中。有关 TLB 的更多信息，请参阅虚拟内存章节。任何非零数量的 mm_users 都计为 1 个 mm_count。

如果引用计数降至零，这将调用 __mmdrop()，该函数会释放 mm_struct 的 PGD 以及 mm_struct 本身，并执行其他清理任务。此时，所有用户映射将已经被释放。

### 4.3.2 初始进程地址空间

每个处理器都有一个空闲任务（idle task），它代表当没有其他处理器工作时调度器切换进来的任务*。从表面上看，它是所有其他进程派生自的进程。

每个 CPU 空闲任务的前身是在内核初始化早期创建的，并静态声明为 init_task。其 active_mm 字段被赋值为 init_mm，init_mm 代表每个空闲任务共享的 mm_struct。mm 字段被设置为 NULL，因为这是一个内核进程，因此被定义为不拥有其自身的独立 mm_struct，如清单 4-7 所示。

*. 我们互换使用“任务”和“进程”——表示进程的数据结构是 struct task_struct，从内核的角度来看，进程被定义为拥有一个独立的任务对象，然而在日常用语中，我们会将同一实体描述为进程。额外的混淆可能源于内核将每个独立的线程视为一个单独的进程，而用户态程序员可能认为每个线程都是同一进程的一部分，然而从内核的角度来看，我们将这些视为拥有共享 mm_struct 对象的进程。

<!-- page: 238 -->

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
Listing 4-7: mm/init-mm.c: init_mm
```

注意 mm_users 字段被初始化为 2。这确保了没有多余的 mmput() 尝试拆除该对象。

全局 struct mm_struct 对象 init_mm 用于多种不同的目的（这并非详尽列表）：

- 作为上述 CPU 空闲任务的 active mm_struct，以及在 CPU 初始化期间使用，例如在 cpu_init() 中，它是分配给 CPU 的第一个 active mm_struct；以及在热插拔系统中 CPU 离线时调用的 finish_cpu() 中。

- 在内核初始化期间，此时我们需要建立 PGD 以执行早期内存映射（例如在 fill_p4d() 中），并且需要访问共享的 page_table_lock 以同步跨 CPU 的页表更新（例如在 __kernel_physical_mapping_init() 中）。

- 作为内核特定页表函数的 mm_struct 参数，如 pgd_offset_k()（它仅使用它来访问内核 PGD），或 __pte_alloc_kernel()，后者使用它来获取内核 PTE 分配的 page_table_lock。

- 作为用于交换逻辑的进程地址空间 mm_struct 对象列表的头部，该列表存储在 init_mm.mmlist 字段中，并在例如 try_to_unuse()、drain_mmlist() 和 try_to_unmap_one() 中被操作。

- 在 x86-64 架构中，当通过 flush_tlb_func() 刷新 TLB 且惰性 TLB 生效时（这比最小刷新更廉价），或者通过 leave_mm() “离开”当前 mm_struct 时，该函数用于通过切换到 init_mm 来强制 TLB 刷新（如果 CPU 空闲任务是这样设置的）。该函数也被 x86-64 特定的 use_temporary_mm() 使用，后者通过 __text_poke() 用于文本修补（text poke）功能，以实现内核实时补丁（例如通过 KGDB）。

<!-- page: 239 -->

- 当在 x86-64 架构中发生“虚假故障”（spurious fault）时，在 spurious_kernel_fault() 中处理。出于效率原因，可能允许 TLB 条目保持陈旧状态，而故障在此处处理。init_mm 对象仅用于获取内核特定的 PGD，以检查映射是否有效。

其关键目的既是为了在内核初始化期间提供一个早期的内核进程地址空间，也是为了维护全局内核（即非用户态）状态，例如 mmlist 对象的头部、内核 PGD、锁以及其他全局内存状态。

init_mm 使用的 PGD 非常重要，因为它包含所有内核映射的顶层。这被赋值为静态对象 swapper_pg_dir（在 x86-64 中，这是 init_top_pgt 的别名）。

### 4.3.3 内核 PGD 维护

内核页表映射根植于 `swapper_pg_dir` 中定义的 PGD，并被分配给 `init_mm`。

无论处于用户态还是内核态，用户态映射始终存在。在 x86-64 架构上，哪些内核映射存在取决于是否启用了一项重要的安全缓解措施，称为页表隔离（Page Table Isolation, PTI）。该措施旨在解决“熔毁”（meltdown）安全漏洞（关于该漏洞的详细讨论超出了本书的范围）。

内核需要建立用户态映射，以便处理诸如系统调用等进程特定的事务，从而能够与用户态内存进行交互，例如在内核和用户态之间复制内存，因此必须在两者之间维护这些映射。

#### 4.3.3.1 页表隔离 当未实施 PTI 缓解措施时，映射结构很简单——内核和用户态都包含内核和用户态映射，其中内核映射通过设置页标志使其在用户态中不可用，并且内核映射的维护方式使得在上下文切换之间不需要刷新 TLB（有关这些标志的更多信息，请参阅虚拟内存章节）。

该功能通过 `CONFIG_PAGE_TABLE_ISOLATION` 提供，但即使设置了此配置选项，只有当 `X86_FEATURE_PTI` 标志被设置时，该缓解措施才会启用，而这仅在 CPU 易受熔毁攻击影响时才会启用，该检查在 `pti_check_boottime_disable()` 中进行。

当启用 PTI 时，PGD 被分配为 order-1（即 8 KiB）的页簇，并包含两个独立的 PGD 表，一个用于用户态模式，另一个用于内核态模式。

在内核态模式（order-1 PGD 的前 4 KiB）中，所有内核和用户态映射都存在，但是用户态映射被标记为不可执行，以避免在用户态模式下发生页表分配错误。

然而，在用户态模式（order-1 PGD 的后 4 KiB）中，仅存在一组最基本的内核映射，这是允许

<!-- page: 240 -->

内核转换所需的最小集合。通过使用 order-1 PGD 页，我们只需翻转一个位即可在两者之间切换，这正是 `kernel_to_user_pgdp()` 和 `user_to_kernel_pgdp()` 所做的。

重要的是要注意，`struct mm_struct->pgd` 字段被设置为 order-1 PGD 的内核部分，即较低的部分，而用户态映射保留在相邻的基础页中。这意味着在由内核执行的其他进程地址空间的初始转换过程中，内核映射得以保留。

当需要为用户态更新 PGD 项时，会调用函数 `pti_set_user_pgtbl()`，如果 PTI 缓解措施已实施，该函数会调用 `__pti_set_user_pgtbl()`。此函数使用 `kernel_to_user_pgdp()` 更新 PGD 的用户态部分，并在 PGD 的内核部分添加一个等效项，如前所述，该等效项禁用了执行权限。

进程之间的切换最终由 `switch_mm_irqs_off()` 执行，通常是在上下文切换时通过 `context_switch()`（如清单 4-5 所示）执行，但也通过 `switch_mm()` 或 `activate_mm()` 在其他代码路径中执行。

这些函数更改 CPU 当前在硬件中使用的 PGD，对于 x86-64 架构，这由 `cr3` 控制寄存器指定，其值由 `build_cr3()` 确定，并由 `load_new_mm_cr3()`* 设置。

然而，请注意，我们仍然处于内核态，因为如果确实需要切换到用户态，在实际切换之前还需要执行其他操作。因此，如上所述，我们使用指向内核 PGD 表的 `struct mm_struct->pgd` 字段，因此该逻辑基本上保持不变。

真正的变化出现在从系统调用或中断（包括调度器中断）返回的入口代码中，例如 `common_interrupt_return()` 和 `entry_SYSCALL_64()`，它们都调用了 `SWITCH_TO_KERNEL_CR3()` 和 `SWITCH_TO_USER_CR3_STACK()` 汇编宏，这些宏在将 PGD 加载到 `cr3` 之前相应地修正了 PGD。

我在这里相当详细地关注 PTI 逻辑，因为它使原本相当清晰的内核和用户态页表映射逻辑变得复杂，如果没有这种缓解措施，它们只是简单地存储在同一页表中，只是内核映射被明确地设为对用户态不可用。

#### 4.3.3.2 在进程之间维护内核映射 早期内核代码更新 `swapper_pg_dir` 以包含直接映射、vmalloc 区域以及其他至关重要的内核全局映射。因此，相当大范围的 内核内存地址已经在 `init_mm` 中建立，并被后续进程继承，这些进程在 fork 和执行时从前者复制这些映射。

当考察内核映射在新用户态进程创建时如何传播时，我们需要考虑 Unix 系统中的两个经典执行操作——`fork()` 和 `execve()`：

*. 这里有一些与 PCID 相关的额外逻辑，但这超出了本书的范围。

<!-- page: 241 -->

在 `fork` 时，页表通过 `copy_page_range()` 复制，该函数依次由 `dup_mmap()`、`dup_mm()`、`copy_mm()`、`copy_process()` 和 `kernel_clone()` 调用。这会复制页表的全部内容，因此新进程接收 PGD 中所有现有内核映射的副本，以及所有现有用户态映射的副本。

在 `execve` 时，要么调用 `kernel_execve()`，要么用户态调用 `exec_ve()` 变体之一，这些变体调用 `do_execveat_common()`。这两条路径最终都调用 `mm_alloc()`，该函数通过 `mm_init()` 初始化新分配的 `struct mm_struct` 对象。

此函数通过 `mm_alloc_pgd()` 分配 PGD，最终调用架构特定的 `pgd_alloc()`，这里考察如清单 4-8 所示的 x86-64 实现。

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
Listing 4-8: arch/x86/mm/pgtable.c: pgd_alloc()
```

我们在此排除预填充逻辑，因为它在现代系统中通常不相关。然而，相关的是如清单 4-9 所示的 `pgd_ctor()`。

```text
123  static void pgd_ctor(struct mm_struct *mm, pgd_t *pgd)
124  {
```

<!-- page: 242 -->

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
Listing 4-9: arch/x86/mm/pgtable.c: pgd_ctor()
```

这直接从全局内核 PGD 对象 `swapper_pg_dir` 复制内核范围内所有地址的映射，该范围由 `KERNEL_PGD_BOUNDARY`（提供内核地址范围内第一个 PGD 项的索引）和 `KERNEL_PGD_PTRS`（指示内核映射项的数量）定义。这是通过如清单 4-10 所示的 `clone_pgd_range()` 完成的。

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
Listing 4-10: arch/x86/include/asm/pgtable.h: clone_pgd_range()
```

<!-- page: 243 -->

这里的基本任务非常简单——从 swapper_pg_dir 复制单个 PGD 条目到目标 PGD，然而由于 PTI 的存在，情况变得复杂——如果 PTI 处于活动状态，我们还需要从初始 PGD 的用户空间部分将最小的用户空间内核映射复制到这个新的 PGD 中。

请注意，pgd_alloc() 在整个操作期间持有全局 pgd_lock，该锁保护包含系统中所有 PGD 的 pgd_list，并允许通过 pgd_list_add() 将此新 PGD 添加进去。

在 x86-64 的早期初始化过程中（最显著的是直接映射，详见虚拟内存章节对此的详细考察），此列表通过 sync_global_pgds() 使用，以确保所有内核映射保持更新。然而重要的是，在内核映射初始化之后，没有足够大的虚拟内存区域可以被映射，以至于需要更新 PGD。请注意，大多数内核虚拟地址使用直接映射，因此这实际上并不是那么具有限制性。

由于所有指向 P4D 映射的 PGD 条目都被复制了，因此所有内核映射在每个进程之间共享（对于 PTI，仅在上述的内核模式下）。因此，P4D 或更低级别的所有更改都会传播，因为所有内核映射都指向相同的 P4D。

在内核启动时，init 进程（PID 1）在 rest_init() 中初始化（最终由 start_kernel() 调用），该函数调用 user_mode_thread() 设置此进程执行 kernel_init()。这最终调用 run_init_process()，进而如前所述调用 kernel_execve()。

### 4.3.4 进程地址空间锁定

在进程地址空间级别有两个关键的锁：自旋锁 struct mm_struct->page_table_lock 和 struct mm_struct->mmap_lock，后者是一个读写信号量。

这些锁绝对至关重要，因为它们被非常频繁地使用，因此详细考察其使用情况是有用的：

#### 4.3.4.1 页表锁 如虚拟内存章节 3.1.4 节所述，此锁用于在竞争较少的较高页表级别进行页表锁定，通常是 PMD 以上的所有级别。这里有一些细微之处——对内核映射的操作通常无条件地对此锁用于 PMD，例如在由 vmalloc 通过 pte_alloc_kernel_track() 调用的 __pte_alloc_kernel() 中。当然，如果架构根本不使用 PMD/PTE 的分拆锁，那么此锁将用于所有页表更新。

然而，存在使用该锁进行非页表操作的情况。这在遥远的内核过去更为常见，但现在已缩小到仅少数几个实例：

- 保护栈扩展 – 在 expand_downwards()（通常用于栈）和 expand_upwards() 中发生的 VMA 扩展会导致线程不安全字段被更新，特别是 VMA 间隙计算。由于 mmap_lock 信号量允许同时读取访问，

<!-- page: 244 -->

page_table_lock 被用于将整个更新过程置于临界区中。这仅仅是将一个可用的锁重载用于完全不同的用途。

- 保护 VMA 间隙计算 – （仅在设置了 CONFIG_DEBUG_VM_RB 时适用）– 在 vma_compute_subtree_gap() 中执行 VMA 子树间隙的计算（参见下一节关于 VMA 的内容以了解其含义），该函数由 browse_rb()（通过 validate_mm()）调用。此操作期间保持持有 page_table_lock，该锁是在提交 acf128d048c7: mm: validate_mm browse_rb SMP race condition 中引入的。添加此锁是因为，如果此函数与 vma_gap_update() 发生竞争，可能会导致数据损坏。由于此更新函数在 expand_downwards() 和 expand_upwards() 中被调用，并且当时可能也持有读信号量（使信号量失效），使用此锁解决了数据竞争问题。

- 保护 __anon_vma_prepare() 中 anon_vma 字段和链链接的更新 – 这里可能有多个线程试图执行相同的操作，从而使更新成为一个临界区。同样，page_table_lock 是此阶段方便使用的锁。有关此操作使用的更多详细信息，请参见下面关于反向映射的章节。

#### 4.3.4.2 mmap 锁 struct mm_struct->mmap_lock 字段指定了一个 read/write 信号量对象，用于同步地址空间内的虚拟内存区域（VMA）以及 mm_struct 的其他状态。

这是一把竞争非常激烈的锁，在大量地方被使用，可以说它是整个 Linux 内核中最重要的锁之一。因此，值得对其进行一些详细的探讨：

struct rw_semaphore 对象是一种锁类型，它允许多个读者并发访问临界区，但重要的是，它仅在没有读者存在时才允许写入。其设计目标是确保读者不会饿死写者*，尽管理论上可能出现相反的情况（但在实践中这种情况绝不应发生）。

该锁的设计使得，如果线程只是读取字段，它们之间不会相互竞争（理论上状态是不可变的，因此它们之间没有理由相互竞争，尽管实际情况并非完全如此，参见上文关于在 VMA 扩展时使用 page_table_lock 的说明）。

有一些辅助函数封装了常见操作：

- 4.3.4.3 通用 mmap_lock 函数
- mmap_init_lock() – 初始化锁，在初始化 mm_struct 时于 mm_init() 中使用。

*. 在锁的获取和释放过程中没有死锁、活锁或编程错误的情况下。如果读锁未能正确释放，那么它确实可能饿死等待的写者，但这种情况在正常运行的内核中绝不应发生。

<!-- page: 245 -->

- mmap_assert_locked() – 调用 lockdep 断言以确认已持有锁*，并执行 VM_BUG_ON_MM() 检查，该检查仅在设置 CONFIG_DEBUG_VM 时生效。

- mmap_assert_write_locked() – 调用 lockdep 断言，检查是否持有写锁，并执行 VM_BUG_ON_MM() 检查，该检查仅在设置了 CONFIG_DEBUG_VM 时才会产生影响。

- mmap_lock_is_contended() – 对 rwsem_is_contended() 的封装，用于检查希望执行当前不可用操作的线程等待列表是否非空。show_smaps_rollup() 使用此函数以避免对 /proc/$pid/smaps_rollup 接口的访问产生严重的争用。该函数是在 mm: proc: smaps_rollup: do not stall write attempts on mmap_lock（提交 ff9f47f6f00c）中引入的，旨在防止具有大内存占用的进程在使用该接口时发生阻塞。类似的 smaps_rollup 功能被移植到 BPF，并随之引入了此用法，因此该函数也会在 task_vma_seq_get_next() 中被调用。

#### 4.3.4.4 mmap_lock 写函数 请注意，我们将在下文更详细地描述这些函数的使用。

- mmap_write_lock() – 获取 mm_struct 的写锁。封装了 mmap_lock 上的 down_write()。最终调用 __down_write()，后者调用 __down_write_common() 将状态设置为 TASK_UNINTERRUPTIBLE，这表明在等待锁期间，尝试获取锁的线程应被标记为不可中断。

```text
• mmap_write_lock_nested() – Acquires a nested lock on the mm_struct. Wraps
down_write_nested() on mmap_lock, which only differs from down_write()
if CONFIG_DEBUG_LOCK_ALLOC is specified. Used to specify that there is
SINGLE_DEPTH_NESTING in dup_mmap().
```

- mmap_write_lock_killable() – 获取 mm_struct 的写锁。在 mmap_lock 上封装 down_write_killable()。最终调用 __down_write_killable()，后者调用 __down_write_common() 将状态设置为 TASK_KILLABLE，这表明在等待锁期间，尝试获取锁的线程应响应致命信号，但除此之外处于不可中断状态。

```text
• mmap_write_trylock() – Tries to acquire a write lock on the mm_struct.
Wraps down_write_trylock() on mmap_lock. Ultimately invokes the function
__down_write_trylock().
```

- mmap_write_downgrade() – 将 mm_struct 上的写锁转换为读锁，即“降级”该锁。封装了 mmap_lock 上的 downgrade_write()。最终调用函数 __downgrade_write()。

```text
• mmap_write_unlock() – Releases a write lock on the mm_struct. Wraps
up_write() on mmap_lock. Ultimately invokes the function __up_write().
```

lockdep 是一种用于检查锁依赖关系并发现锁相关缺陷的机制。本书不涉及该主题。

<!-- page: 246 -->

#### 4.3.4.5 mmap_lock 读函数 注意，我们将在下文更详细地描述这些函数的用法。

- mmap_read_lock() – 获取 mm_struct 的读锁。封装了针对 mmap_lock 的 down_read()。最终调用 __down_read()，后者调用 __down_read_common() 并将状态设置为 TASK_UNINTERRUPTIBLE，这表明在等待锁期间，尝试获取锁的线程应被标记为不可中断。

- mmap_read_lock_killable() – 获取 mm_struct 的读锁。封装了针对 mmap_lock 的 down_read_killable()。最终调用 __down_read_killable()，后者调用 __down_read_common() 并将状态设置为 TASK_KILLABLE，这表明在等待锁期间，尝试获取锁的线程应响应致命信号，但除此之外应保持不可中断。

```text
• mmap_read_trylock() – Tries to acquire a read lock on the mm_struct.
Wraps down_read_trylock() on mmap_lock. Ultimately invokes the function
__down_read_trylock().
```

- mmap_read_unlock() – 释放 mm_struct 的读锁。封装了针对 mmap_lock 的 up_read()。最终调用函数 __up_read()。

- mmap_read_unlock_non_owner() – 释放 mm_struct 的读锁。封装了 up_read_non_owner()，该函数断言即将释放锁的线程不是该锁的“所有者”。仅在定义了 CONFIG_DEBUG_LOCK_ALLOC 时才有影响。最终调用函数 __up_read()。

#### 4.3.4.6 mmap 锁的使用

为了考察进程地址空间的 mmap_lock 的生命周期及其使用者，这些变体之间的差异不如以下两点重要：a. 是否正在获取/释放锁，以及 b. 该锁是读锁还是写锁。

为了了解此锁在内核中的重要程度及其使用频率，让我们可视化该读写锁被获取/释放的位置。

此锁的争用相当激烈，因此覆盖其所有使用场景是不切实际的。因此，范围已限定为：

- 排除 struct mm_struct 对象的初始化，因为可以预期在此处持有锁，且在此阶段不太可能出现大量争用。
- 排除所有驱动程序的使用、大页功能、System V 风格的共享内存功能、cgroup 和 ptrace 逻辑。
- 如果逻辑因架构而异，则针对 x86-64 架构。
- 如果考察特定二进制格式的特定逻辑，则针对 ELF。

因此，聚焦于此锁的核心使用者，让我们相对详尽地考察它们获取和释放锁的位置。这让我们对

<!-- page: 247 -->

### 这些锁在哪里被获取以及争用它们的函数范围有了认识。

### 后续图表使用以下图例：

表示在此函数中获取（通常也释放）了 mmap_lock。如果存在 R，则表示获取了读锁；如果存在 W，则表示获取了写锁。后缀的含义可能有所不同，具体由伴随文本指定，例如 (Releases) 表示释放锁，而非获取锁。

表示在调用此函数时持有 mmap_lock，但在其他地方获取/释放。

syscall: 表示此函数是系统调用，而非函数调用。

表示此函数是中断处理程序、CPU 异常处理程序，或位于用户/内核之间的转换点，而非函数调用。

W

```text
syscall: mremap()
```

(Downgrades to)

```text
W
syscall: munmap()
R
__vm_munmap()
__do_munmap()
```

W

```text
do_brk_flags()
syscall: brk()
vm_munmap()
syscall: map_pgoff()                syscall: mmap()                 syscall: old_mmap()
```

(old mm)

R

```text
ksys_mmap_pgoff()
syscall: msync()
exec_mmap()
elf_map()
```

W

```text
begin_new_exec()
vm_mmap_pgoff()
vm_mmap()
syscall: remap_file_pages()
load_elf_binary()
do_mmap()
execve() syscalls
```

图 4-2: mmap mmap_lock 调用

![Vector illustrations or tables on PDF page 247](../images/page-0247-vector-snapshot.png)

<!-- page: 248 -->

W

```text
dup_mm()                        dup_mmap()
```

If not CLONE_VM (i.e. not a thread)

W

```text
copy_mm()                      copy_process()
exit_mmap()
(Via mmput_async_fn())
mmput_async()
syscall: clone3()
__mmput()
kernel_clone()
syscall: vfork()                   syscall: fork()                   syscall: clone()
mmput()
```

# 图 4-3: Fork mmap_lock 调用

R (From figure 4-9)

```text
do_user_addr_fault()
From figure 4-5              handle_mm_fault()
do_numa_page()
remove_device_exclusive_entry()
__handle_mm_fault()
If is_device_exclusive_entry()
```

Else

```text
lock_page_or_retry()
do_swap_page()
handle_pte_fault()                do_anonymous_page()
```

(Try drop if can’t lock folio)

R (Releases)

```text
do_wp_page()
__folio_lock_or_retry()
do_fault()
(Release if fault_flag_allow_retry_first()
and not FAULT_FLAG_RETRY_NOWAIT,
or FAULT_FLAG_KILLABLE and
do_read_fault()              do_cow_fault()             do_shared_fault()
__folio_lock_killable() failed to acquire lock)
__do_fault()
Via vma->vm_ops->fault()
filemap_fault()
```

R (Releases)

```text
lock_folio_maybe_drop_mmap()
```

(Try drop if can’t lock folio and not FAULT_FLAG_RETRY_NOWAIT)

(Releases)

R

```text
maybe_unlock_mmap_for_io()
```

(Release if no pinned folio,

```text
fault_flag_allow_retry_first(),
and not FAULT_FLAG_RETRY_NOWAIT)
```

# 图 4-4: 缺页异常 mmap_lock 调用

# 注意：如果缺页异常释放了 mmap_lock，则缺页异常处理程序返回 VM_FAULT_RETRY 或 VM_FAULT_COMPLETED。

![Vector illustrations or tables on PDF page 248](../images/page-0248-vector-snapshot.png)

<!-- page: 249 -->

```text
syscall: process_vm_readv()                   syscall: process_vm_writev()
```

R

```text
process_vm_rw_single_vec()
process_vm_rw_core()
pin_user_pages_remote()
pin_user_pages_fast()                     get_user_pages_fast()
pin_user_pages()                                                             internal_get_user_pages_fast()
get_user_pages()
Slow path, no FOLL_FAST_ONLY
R
(If FOLL_LONGTERM)
get_user_pages_remote()                                                            __gup_longterm_unlocked()
__gup_longterm_locked()
```

R (Reacquires)

R

```text
__get_user_pages_remote()
__get_user_pages_locked()
get_dump_page()
```

R (Reacquires)

R

```text
If FOLL_LONGTERM not set
get_user_pages_unlocked()
fixup_user_fault()
pin_user_pages_unlocked()
To handle_mm_fault() in figure 4-4
```

R

```text
__access_remote_vm()
From access_remote_vm() in figure 4-10
access_process_vm()
```

## 图 4-5：GUP mmap_lock 调用

R

```text
__mm_populate()
```

## 释放写锁之后

W

```text
do_mlock()
syscall: mlock()                  syscall: mlock2()
```

W

W

```text
W
syscall: munlock()
syscall: mlockall()
syscall: munlockall()
```

## 图 4-6：mlock() mmap_lock 调用

![Vector illustrations or tables on PDF page 249](../images/page-0249-vector-snapshot.png)

<!-- page: 250 -->

(如果

```text
faultin_vma_page_range()
```

(释放/重新获取读锁

(释放/重新获取读锁

```text
around vfs_fadvise() call)
around vfs_fadvise() call)
```

释放它)

R

R

R

```text
madvise_willneed()
madvise_populate()
madvise_remove()
madvise_vma_behavior()
R/W
(Lock taken depends on madvise_need_mmap_write())
do_madvise()
syscall: madvise()                     syscall: process_madvise()
Figure 4-7: madvise() mmap_lock invocations
```

![Vector illustrations or tables on PDF page 250](../images/page-0250-vector-snapshot.png)

<!-- page: 251 -->

W

```text
dump_vma_snapshot()
do_coredump()
If sig_kernel_coredump()
get_signal()
arch_do_signal_or_restart()
exit_to_user_mode_loop()
If _TIF_SIGPENDING
exit_to_user_mode_prepare()
__syscall_exit_to_user_mode_work()                   irqentry_exit_to_user_mode()
```

To figure 4-9

```text
syscall_exit_to_user_mode()
irq: exc_int3()                 irq: exc_vmm_communication()
exc_debug_user()                      irqentry_exit()
ret_from_fork()
```

IRQ handlers

```text
irq: exc_debug()
```

## 图 4-8：核心转储 (x86-64) mmap_lock 调用

![Vector illustrations or tables on PDF page 251](../images/page-0251-vector-snapshot.png)

<!-- page: 252 -->

```text
syscall: rt_sigreturn()                exc: exc_general_protection()
```

### 如果帧无效

```text
signal_fault()                       fixup_iopl_exception()
```

R

```text
print_vma_addr()
show_signal_msg()                                  show_signal()
gp_user_force_sig_segv()
__bad_area_nosemaphore()
exc: exc_bounds()
```

R (释放)

```text
exc: exc_alignment_check()
bad_area_nosemaphore()            __bad_area()
do_trap()
```

Before lock taken

To figure 4-4

R

```text
do_user_addr_fault()              bad_area()
do_error_trap()                  do_int3_user()
```

From figure 4-8

```text
handle_page_fault()        bad_area_access_error()
handle_invalid_op()
exc: exc_divide_error()
exc: exc_page_fault()
exc: exc_overflow()                                                   exc: exc_invalid_tss()
exc: exc_invalid_op()
exc: exc_segment_not_present()                                            exc: exc_stack_segment()
exc: exc_coproc_segment_overrun()
```

# 图 4-9：CPU 异常 (x86-64) mmap_lock 调用

![Vector illustrations or tables on PDF page 252](../images/page-0252-vector-snapshot.png)

<!-- page: 253 -->

```text
/proc/$pid/map_files
Via proc_map_files_inode_operations.lookup()                           Via proc_map_files_operations.iterate_shared()
```

R

R

```text
proc_map_files_lookup()                       proc_map_files_instantiate()
proc_map_files_readdir()
```

Initialised on generated file inode

```text
/proc/$pid/smaps_rollup
Via proc_pid_smaps_rollup_operations.open()
```

R

```text
/proc/$pid/numa_maps
map_files_get_link()
smaps_rollup_open()
Via proc_pid_numa_maps_operations.open()
```

R

R

```text
map_files_d_revalidate()
pid_numa_maps_open()
show_smaps_rollup()
Via proc_pid_numa_maps_op
/proc/$pid/smaps
Via proc_pid_smaps_operations.open()
pid_smaps_open()
Via proc_pid_smaps_op()
```

(释放)

R

W

R

R

```text
pagemap_read()
m_start()
m_stop()
clear_refs_write()
Via proc_pid_maps_op()
Via proc_pagemap_operations.read()                                                                 Via proc_clear_refs_operations.write()
/proc/pagemap
/proc/$pid/clear_refs
pid_maps_open()
Via proc_pid_maps_operations.open()
/proc/$pid/maps
/proc/$pid/mem
To __access_remote_vm() in figure 4-5
mem_read()
Via proc_mem_operations
access_remote_vm()
mem_rw()
.read()/write()
mem_write()
/proc/$pid/cmdline
get_mm_proctitle()
get_mm_cmdline()              get_task_cmdline()
Via proc_environ_operations.read()
environ_read()
/proc/$pid/environ               proc_pid_cmdline_read()
Via proc_pid_cmdline_ops .read()
```

# 图 4-10：procfs mmap_lock 调用

![Vector illustrations or tables on PDF page 253](../images/page-0253-vector-snapshot.png)

<!-- page: 254 -->

R

```text
oom_reap_task_mm()
oom_reap_task()
oom_reaper()
```

### 用于

### OOM 回收的内核线程

R

```text
syscall: process_mrelease()
```

### 图 4-11：内存不足 (OOM) 杀手 mmap_lock 调用

R

```text
replace_mm_exe_file()
prctl_set_mm_exe_file()
```

Before lock taken

R

```text
prctl_set_mm_map()
PR_SET_MM_EXE_FILE
PR_SET_MM_MAP
```

(Lock taken only if

(Lock taken on not above options)

```text
PR_SET_VMA_ANON_NAME)
```

R

W

```text
prctl_set_mm()
prctl_set_vma()
PR_SET_MM                PR_SET_VMA
```

W

```text
syscall: prctl()
```

### （在系统调用中获取锁，如果设置了 PR_SET_THP_DISABLE）

### 图 4-12：prctl() 对 mmap_lock 的调用

![PDF 第 254 页上的矢量插图或表格](../images/page-0254-vector-snapshot.png)

<!-- page: 255 -->

W

R

```text
R
(If MPOL_F_ADDR)
do_migrate_pages()
do_get_mempolicy()
do_mbind()
kernel_migrate_pages()
kernel_get_mempolicy()
kernel_mbind()
syscall: migrate_pages()
syscall: get_mempolicy()
syscall: mbind()
```

R

R

```text
W
add_page_for_migration()
syscall: set_mempolicy_home_node()
task_numa_work()
```

Kernel thread for

```text
do_pages_move()
```

NUMA balancing

R

```text
kernel_move_pages()
do_pages_stat()                        do_pages_stat_array()
syscall: move_pages()
```

图 4-13：NUMA mmap_lock 调用

R

```text
unuse_mm()
```

W

```text
try_to_unuse()
do_mprotect_pkey()
syscall: swapoff()           syscall: mprotect()
do_mincore()
```

R

```text
syscall: mincore()
```

图 4-14：其他 mmap_lock 调用

### 4.3.5 进程地址空间标志

struct mm_struct->flags 字段包含一个位图，其中的位描述了进程地址空间的属性。这些标志定义在 include/linux/sched/coredump.h 中（尽管位于此处，但并非所有标志都与核心转储相关）。逐一检查每个标志：

#### 4.3.5.1 核心转储用户标志 核心转储（core dump）是一种机制，通常在发生段错误（segfault）或其他异常退出时，将进程的内存状态写入磁盘上的“核心文件”（core file，由 /proc/sys/kernel/core_pattern 指定），以便在之后进行检查

![Vector illustrations or tables on PDF page 255](../images/page-0255-vector-snapshot.png)

<!-- page: 256 -->

这一事实可用于调试目的（有关此方面的更多信息，请参阅 /proc/sys/kernel 文档）。

请注意，这些表示的是值，而不是位索引。这些值占据 flags 字段的前 MMF_DUMPABLE_BITS（即 2）位：

- SUID_DUMP_DISABLE – 完全禁用核心转储。

- SUID_DUMP_USER – 核心转储将由进程用户执行 – 这是默认模式，除非被转储的二进制文件是 setuid 的，并且 /proc/sys/fs/suid_dumpable 指示了其他模式。

- SUID_DUMP_ROOT – 核心转储将由 root 用户执行。

这些值通过 __get_dumpable()（以 flags 本身作为参数）和 get_dumpable()（以 mm_struct 作为参数）进行访问，并通过 set_dumpable() 进行设置。

用户态可以通过 prctl()（指定 PR_SET_DUMPABLE 模式）来调整进程的核心转储模式，但现在禁止通过这种方式设置 SUID_DUMP_ROOT。如果未另行指定，模式默认为 SUID_DUMP_USER。

如果二进制文件是 setuid 的，则模式将由 /proc/sys/fs/suid_dumpable 决定 – 该值对应于上述每种模式的索引（有关此方面的更多信息，请参阅 /proc/sys/fs 文档）。这在 begin_new_exec() 中确定，并在 commit_creds() 中根据进程凭证的变化进行修改。

#### 4.3.5.2 核心转储过滤标志 哪些类别的内存会被核心转储，也存储在 struct mm_struct->flags 字段中，并在 /proc/$pid/coredump_filter（或通过 coredump_filter 内核参数）中指定，有关如何读取和设置这些值的更多详细信息，请参阅 proc 文档。

请注意，每个 VMA 都可以通过指定 VM_DONTDUMP 标志来完全覆盖转储过程。另一方面，某些类型的 VMA 始终会被转储，这通过 always_dump_vma() 确定 – 任何被分配了名称的 VMA 都被假定始终重要，此外还有 vsyscall 映射。

检查这些由 vma_dump_size() 处理的标志：

- MMF_DUMP_ANON_PRIVATE – 转储匿名的、非大页的私有 VMA。

- MMF_DUMP_ANON_SHARED – 转储匿名的、非大页的共享 VMA。

- MMF_DUMP_MAPPED_PRIVATE – 转储文件映射的、私有的 VMA。

- MMF_DUMP_MAPPED_SHARED – 转储文件映射的、共享的 VMA（如果文件是匿名的，例如由 memfd() 创建，则这将退化为 MMF_DUMP_ANON_SHARED）。

- MMF_DUMP_ELF_HEADERS – 转储 ELF 头。要求设置 VM_READ 标志，并且 VMA 没有偏移。

- MMF_DUMP_HUGETLB_PRIVATE – 转储 hugetlb 私有映射，这通过 is_vm_hugetlb_page() 确定，即要求设置 VM_HUGETLB VMA 标志。要求未设置 VMA_SHARED。

<!-- page: 257 -->

- MMF_DUMP_HUGETLB_SHARED – 转储 hugetlb 共享映射，判定方式如上所述，仅当设置了 VMA_SHARED 时生效。

- MMF_DUMP_DAX_PRIVATE – 转储 DAX（文件系统直接访问，详见 DAX 文档）私有 VMA 块。本书不涉及此内容。

- MMF_DUMP_DAX_SHARED – 转储 DAX 共享 VMA 块。本书不涉及此内容。

```text
The default flags are determined by MMF_DUMP_FILTER_DEFAULT, set-
ting MMF_DUMP_ANON_PRIVATE, MMF_DUMP_ANON_SHARED, MMF_DUMP_HUGETLB_PRIVATE
and MMF_DUMP_MASK_DEFAULT_ELF which enables MMF_DUMP_ELF_HEADERS if
CONFIG_CORE_DUMP_DEFAULT_ELF_HEADERS is configured.
```

#### 4.3.5.3 其他标志 mm_struct 对象可以拥有许多其他非核心转储（non-coredump）标志。考察它们：

- MMF_VM_MERGEABLE – 由内核相同页合并（Kernel Samepage Merging, KSM）逻辑使用，用于将虚拟内存区域（VMA）标记为可合并。本书不涵盖此内容。

- MMF_VM_HUGEPAGE – 由透明大页（Transparent Huge Pages, THP）使用（关于此内容的更多信息见大页章节），以指示该进程中的页簇可以转换为大页。在 khugepaged_fork()（在从 dup_mmap() 进行 fork 时调用）中由 khugepaged 内核线程检查。如果设置了此标志，则会调用 __khugepaged_enter()，将 mm_struct 标记为可用。在退出时再次检查，即在 __mmput() 中拆除 mm_struct 时调用的 khugepaged_exit() 中。

- MMF_HAS_UPROBES – 用于指示 mm_struct 的地址空间中存在用户态探针（uprobes）。本书不涵盖此内容。

- MMF_RECALC_UPROBES – 指示需要为此 mm_struct 重新计算 uprobes。本书不涵盖此内容。

- MMF_OOM_SKIP – 指示属于该 mm_struct 的进程的内存应被内存不足（Out Of Memory, OOM）杀手忽略。当通过 mm_is_oom_victim()（检查 MMF_OOM_VICTIM 标志）识别出进程已经是 OOM 受害者时，在 exit_mmap() 中设置；在 oom_reap_task() 中回收完成后设置，以达到相同目的；以及当进程是全局 init 进程（通过 is_global_init() 检查）时，在 __oom_kill_process() 中设置。

- MMF_UNSTABLE – 由 OOM 杀手在 __oom_reap_task_mm() 中设置，以指示正在回收的地址空间不再稳定，如 check_stable_address_space() 所示，并由 do_anonymous_page()、finish_fault()、大页等效函数以及内存迁移代码检查。

- MMF_HUGE_ZERO_PAGE – 指示已通过 mm_get_huge_zero_page() 为该地址空间获取了一个大零页。

- MMF_DISABLE_THP – 完全禁用透明大页（THP）。由 prctl()（指定 PR_SET_THP_DISABLE 模式）设置，并且可以通过

<!-- page: 258 -->

```text
either via prctl() using PR_GET_THP_DISABLE or from observing the status in
proc/$pid/status. Checked in hugepage_vma_check() (alongside checking the
VMA flag VM_NOHUGEPAGE).
```

- MMF_OOM_VICTIM – 在 mark_oom_victim() 中设置，以指示进程是 OOM 杀手的受害者，并通过 mm_is_oom_victim() 检查，以确定是否在 exit_mmap() 中设置 MMF_OOM_SKIP，如上文所述。

- MMF_OOM_REAP_QUEUED – 在 queue_oom_reaper() 中同时测试和设置，以标记该进程将成为 OOM 重复回收的对象，并设置定时器以执行此操作。

- MMF_MULTIPROCESS – 指示 mm_struct 被多个进程引用。当进程通过 copy_process() 在 copy_oom_score_adj() 中被复制时设置，并在 __set_oom_adj() 中使用，以确保 mm_struct 被固定（即对其应用 mmgrab() 以递增其 mm_count 引用计数）。

- MMF_HAS_PINNED – 由获取用户页（Get User Pages, GUP）逻辑在 mm_set_has_pinned_flag() 中设置，以指示已设置 FOLL_PIN，因此调用 GUP 旨在固定进程中的页簇。一旦设置，此状态将在进程生命周期内保持。在 page_needs_cow_for_dma() 中检查，以确定页簇是否可能为 DMA 而固定（这会设置此固定标志），以及在 pte_is_pinned() 中检查，后者由 clear_soft_dirty() 使用以清除软脏标志，但在可能存在固定页簇时明确不清除。

## 4.4 虚拟内存区域（VMA）

每个具有相似特征的连续虚拟内存范围（更具体地说，是以相同方式处理缺页异常的*范围）都由虚拟内存区域（Virtual Memory Areas, VMA）表示。

这些最终是构建用户态内存分配的基本构建块——如果一个进程在某个地址有内存映射，那么它必须有一个跨越包含该地址的基础页的 VMA。

由于我们可以按需“调入”内存，因此我们实际上不需要为有效的内存范围分配物理内存，甚至不需要建立页表映射，我们只需在其包含的 VMA 中标记其为有效即可。

考察简化的 struct vm_area_struct（保留关键字段），如清单 4-11 所示。

```text
397  /*
398   * This struct describes a virtual memory area. There is one of these
399   * per VM-area/task. A VM area is any part of the process virtual memory
400   * space that has a special rule for the page-fault handlers (ie a shared
```

*. 当内存未被虚拟映射，或者不允许以用户尝试的方式访问（例如，向页表标志指示为只读的内存写入）时，会发生缺页异常，我们稍后将对此进行更详细的描述。

<!-- page: 259 -->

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
Listing 4-11: include/linux/mm_types.h: Simplified struct vm_area_struct
```

### 检查每个字段：

### - vm_start – 由该区域映射的第一个地址。必须按页对齐。

### - vm_end – 由该区域映射的内存的排他上界，即其映射内存之后的 1 字节处。

### - vm_next – 进程地址空间中按地址排序的下一个 VMA，如果是最后一个则为 NULL。

### - vm_prev – 进程地址空间中按地址排序的上一个 VMA，如果是第一个则为 NULL。

- vm_rb – 节点对象，用于将此 VMA 链接到包含在进程地址空间中的 VMA 二叉红黑树中，该树以 struct mm_struct->mm_rb 为根。

<!-- page: 261 -->

- rb_subtree_gap – 二叉树中位于我们左侧的所有节点中的最大空闲间隙，即在此 VMA 及以下相邻 VMA 的 vm_end 和 vm_start 之间的最大差值。这用于在 get_unmapped_area() 中更高效地确定放置映射的适当空闲区域。这是通过 vma_gap_callbacks_compute_max() 计算的，该函数由宏生成器 RB_DECLARE_CALLBACKS_MAX() 生成。这在 vma_gap_callbacks_propagate() 中被引用，该函数由相同的宏生成并由执行子树间隙更新的 vma_gap_update() 调用。该字段用于在 unmapped_area() 中确定放置映射的未映射区域。

- vm_mm – 指向该 VMA 所属的进程地址空间的 struct mm_struct 的指针。

- vm_page_prot – 应用于 VMA 定义范围内的 PTE（如果是大页，则为更高阶页表）的 pgprot_t 保护位。这在各种缺页异常处理程序中应用，例如在 do_anonymous_page() 中，该字段通过 entry = mk_pte(page, vma->vm_page_prot) 被引用。该字段最初由架构特定的 vm_get_page_prot() 函数确定，对于 x86-64，由 protection_map 数组确定，如虚拟内存章节中图 3.13 所述，其中选定的位由下文描述的 vm_flags 字段确定。请注意，这可以通过 vma_set_page_prot() 进一步修改，特别是当非匿名映射的底层 VMA 需要在首次发生写入时收到通知时，由 vma_wants_writenotify() 确定。

- vm_flags – 描述 VMA 的标志。这是一个广泛的主题，详见下文 4.4.1 节的详细讨论。

- shared.rb – 如果是文件支持的（即引用 struct address_space 对象），则是一个用于放置在挂在地址空间 i_mmap 字段上的间隔树中的节点对象。在 4.5 节中详细讨论。

- shared.rb_subtree_last – 与上述 rb 节点一起使用，作为地址空间间隔树放置的一部分。同样，参见 4.5 节对此的讨论。

- anon_name – 这与上述 shared 对象联合持有，因此该字段仅存在于映射匿名内存的 VMA 中。它包含描述映射的名称，例如 heap、stack 等。对该字段的访问由 mmap_lock 信号量序列化，在调用此函数时必须持有该锁。应通过 anon_vma_name() 函数获取，该函数通过 mmap_assert_locked() 断言持有此锁，如 4.3.4.3 节所述。这由动态分配的 struct anon_vma_name 对象表示，该对象使用通用内核引用计数器类型 struct kref 包装引用计数，以及包含名称本身的字符串。它由 anon_vma_name_alloc() 分配，通过 anon_vma_name_get() 获取引用，并由 anon_vma_name_put() 释放（如果引用计数

<!-- page: 262 -->

达到零，则通过 anon_vma_name_free() 释放）。匿名 VMA 名称仅在指定 CONFIG_ANON_VMA_NAME 时可用。

- anon_vma – 表示将页簇与 VMA 链接起来的对象。由于 VMA 是短暂的，并且多个不同的 VMA 可以引用内存中的相同区域，因此尝试引用页簇中的 VMA 或 VMA 中的页簇是不切实际的。相反，使用中间对象 struct anon_vma 将两者联系在一起。此对象的使用被称为内存范围的反向映射，如第 7 章所述。如果此 VMA 存在此类映射，则该字段引用此对象。对该字段的访问由 struct mm_struct->page_table_lock 序列化，如 4.3.4.1 节所述。

- anon_vma_chain – 分叉意味着 anon_vma 对象可能与多个不同的进程相关联。为了将它们联系在一起，struct anon_vma_chain 对象使用 same_vma 字段挂在此字段上。更多详情请参见 4.3.4.1 节。

- vm_ops – 包含在 struct vm_operations_struct 中定义的操作，为多种不同操作提供回调，其中最值得注意的是在其 fault 字段中指定的缺页异常处理程序（以及在其 huge_fault 字段中的大页等效项）。该字段与缺页异常行为紧密相关，因此我们将在专门的第 6 节中详细讨论。

- vm_pgoff – 如果是文件支持的，则是指向底层文件的偏移量，以基本页为单位。如果是匿名的，则是内存最初映射时的“虚拟页偏移”（即在任何 mremap() 之前），即其映射的虚拟地址，以基本页为单位。在这两种情况下，VMA 内地址的页偏移由 linear_page_index() 确定。在某些特殊情况下，这可能有所不同，例如通过 remap_pfn_range() 映射到用户态的内核内存，有关此类特殊映射的更多详情请参见 6.12 节。

- vm_file – 如果是文件支持的，则引用描述此内存映射的文件的 struct file 对象。如果 VMA 描述匿名映射，则为 NULL。

- vm_private_data – 可供驱动程序和“特殊”映射私有使用的字段。

- vm_policy – 用于跟踪适用于此内存范围的 NUMA“内存策略”的字段，该策略由 struct mempolicy 对象定义。如果指定了 vm_ops->get_policy() 回调，则它会取代此字段，该回调由 __get_vma_policy() 函数（通过 get_vma_policy()）查找。有关 NUMA 的更多详情请参见第 10 章。

### 4.4.1 VMA 标志

VMA 的 struct vm_area_struct->vm_flags 字段包含一个标志位图，用于描述其属性并决定缺页异常时发生的情况。即使两个区域

<!-- page: 263 -->

具有不同标志的 VMA 会彼此紧邻排列（忽略被视为临时性的 VM_SOFTDIRTY）。还有其他特征决定了两个 VMA 是否等价（或可合并），这由 is_mergeable_vma() 确定。

逐一检查这些标志，它们全部在 include/linux/mm.h 头文件中声明。请注意，当定义了特定架构的行为时，为了简洁起见，我们描述的是 x86-64：

- VM_NONE –（不是标志，而是零值）– 表示完全没有指定任何标志。这将导致页表标志等于 PAGE_NONE。这相当于完全没有设置任何标志，对于 protection_map 映射（即 VMA 标志与页表标志之间的映射）而言，当仅针对这些字段进行掩码操作时，它用于指定 VM_SHARED、VM_READ、VM_WRITE 和 VM_EXEC 均未设置的情况。

- VM_READ – 当 VMA 描述的内存范围具有读取权限时设置。当内存使用 PROT_READ 标志映射时，则设置此字段。

- VM_WRITE – 当 VMA 描述的内存范围具有写入权限时设置。当内存使用 PROT_WRITE 标志映射时，则设置此字段。

- VM_EXEC – 当 VMA 描述的内存范围具有执行权限时设置。当内存使用 PROT_EXEC 标志映射时，则设置此字段。

- VM_SHARED – 当 VMA 描述的内存范围将在进程之间共享时设置。设置此标志后，写时复制语义将不适用；否则，对于映射到零页*的内存，写时复制语义始终适用。当内存使用 MAP_SHARED 标志映射时，则设置此字段。

- VM_MAYREAD – 这表明 VMA 描述的内存范围具备被读取的能力，即使当前未设置 VM_READ，这意味着它可能会通过类似 mprotect() 的操作被更改。

- VM_MAYWRITE – 这表明 VMA 描述的内存范围具备被写入的能力，即使当前未设置 VM_WRITE，这意味着它可能会通过类似 mprotect() 的操作被更改。如果设置了此标志但未设置 VM_SHARED，则该映射将是写时复制映射，因为虽然它可以被写入但不是共享的，这暗示其后续状态将成为写时复制映射。此条件通过 is_cow_mapping() 进行检查。

- VM_MAYEXEC – 这表明 VMA 描述的内存范围具备在其中执行代码的能力，即使当前未设置 VM_EXEC，这意味着它可能会通过类似 mprotect() 的操作被更改。

*. 零页是一块保持为零的内存区域。通过最初将写时复制映射指向此页，读取操作将返回零，而写入操作实际上会导致为该映射分配一个专用的内存页。

<!-- page: 264 -->

- VM_MAYSHARE – 一个略显奇怪的标志，因为虚拟内存区域（VMA）无法像保护标志（读、写和执行）那样在共享和非共享之间转换。它似乎仅对没有 MMU 的架构有意义，在这些架构上，似乎有必要将共享能力与特定的 VMA 关联起来。对于现代架构，这与 VM_SHARED 可以互换，因为它可以且仅在同时设置此标志时才会被设置。

- VM_GROWSDOWN – 指示该 VMA 描述的是向下增长的进程栈。对于具有向上增长栈或两者皆有的架构，也定义了 VM_GROWSUP 标志。

- VM_PFNMAP – 指示 VMA 描述的内存范围没有 struct folio 来描述它们。这通常用于将设备内存映射到用户态，通常通过 remap_pfn_range() 实现。

- VM_LOCKED – 指示 VMA 描述的内存已通过 mlock() 锁定。它在 VMA 内锁定内存之前被设置，既用于 mlock 逻辑本身以确定是在锁定还是解锁（在 mlock_pte_range() 中），也用于需要知道此信息的内核逻辑，最显著的是内存回收，因为页簇可能在从 LRU 列表中移除之前就已经成为内存回收的对象（有关此内容的更多信息，请参见第 11.2 节）。以这种方式锁定的内存也会被缺页异常调入。

- VM_LOCKONFAULT – 延迟对 VMA 描述的内存范围内的页簇执行 mlock()，直到发生缺页异常。这是由用户通过向 mlock2() 传递 MLOCK_ONFAULT 或向 mlockall() 传递 MCL_ONFAULT 来设置的。如果执行 mlock() 操作时未设置此标志，则指定的范围会被调入内存。如果设置了该标志，则内存不会被调入，这一点由 populate_vma_page_range() 强制执行。

- VM_IO – 指示 VMA 范围映射的内存由 I/O 接口而非物理内存支持。这表明内核不应访问该内存，因为这样做可能会导致意外的副作用。通常，这由内存映射 I/O 设备寄存器支持，但不一定必须如此。这通常由 remap_pfn_range()（进而调用 remap_pfn_range_notrack()）设置，后者会设置此标志、VM_PFNMAP、VM_DONTEXPAND 和 VM_DONTDUMP。通常，内核中避免访问此内存的检查会检查此标志或 VM_PFNMAP，并且同样避免两者。

- VM_SEQ_READ – 指示该 VMA 的内存（如果映射了文件，这才有真正的意义）将被顺序消费——增加预读页（通过 do_sync_mmap_readahead()），并在读取后更积极地执行内存回收（在 folio_referenced_one() 中检查）。这是通过 madvise() 使用 MADV_SEQUENTIAL 标志设置的。

- VM_RAND_READ – 指示该 VMA 的内存（如果映射了文件，这才有真正的意义）将以非顺序方式消费，即随机访问——预读的作用大大降低，因此应避免使用（在 do_sync_mmap_readahead() 和 do_async_mmap_readahead() 中强制执行）。这是通过 madvise() 使用 MADV_RANDOM 标志设置的。

<!-- page: 265 -->

- VM_DONTCOPY – 指示在进程 fork 时不应复制此 VMA。这在 dup_mmap() 中进行检查，可以通过 madvise() 使用 MADV_DONTFORK 设置，并通过 MADV_DOFORK 清除；此外，内核也会在 fork 某些内存范围不合适的情况下设置此标志。

- VM_DONTEXPAND – 指示不得通过 mremap() 扩展该 VMA。对于扩展此类映射毫无意义的情况（例如设备映射内存），此标志非常有用，并且确实由 remap_pfn_range() 设置。

- VM_DONTDUMP – 指示由该 VMA 描述的内存范围不应出现在核心转储（core dumps）中。这可以通过 madvise() 使用 MADV_DONTDUMP 设置（并通过 MADV_DODUMP 清除），但内核也会为不适合出现在核心转储中的内存（例如设备内存或机密内存）设置此标志（同样由 remap_pfn_range() 设置）。

- VM_WIPEONFORK – 指示由该 VMA 描述的内存范围应在 fork 时被清除，而不是与其子进程建立写时复制关系。这可以通过 madvise() 使用 MADV_WIPEONFORK 设置（并通过 MADV_KEEPONFORK 清除），但内核也使用此标志来防止 fork 那些不适合被 fork 的内存。此标志仅对私有匿名内存有效。

- VM_NORESERVE – 指定不应为由此 VMA 描述的内存范围预留交换空间（swap space），但这仅在 overcommit 模式（参见第 4.1 节）未设置为 OVERCOMMIT_NEVER 时才有意义。这是在 mmap() 中通过指定 MAP_NORESERVE 标志来指定的。有关交换空间在内核中如何工作的更多信息，请参阅交换空间章节。

- VM_SOFTDIRTY – 一个临时标志，指示自上次使用内核中的 soft-dirty 功能清除以来，VMA 内的内存是否已被写入。与其他 VMA 标志不同，此标志不影响一个 VMA 是否独立于另一个 VMA – 如果两个 VMA 除了此标志外完全相同，则它们可以被合并（由 is_mergeable_vma() 强制实施）。

- VM_ACCOUNT – 指示由该 VMA 描述的内存范围用于过度提交（overcommit）的记账目的（有关此内容的更多信息，请参见第 4.1 节），在 vm_acct_memory() 中设置。内存是否可记账由 accountable_mapping() 决定 – 如果 VMA 具有 VM_WRITE 标志，但未设置 VM_NORESERVE 或 VM_SHARED，则它是可记账的。可记账内存会更新可在 /proc/meminfo 中观察到的 Committed_AS 统计信息。

- VM_MIXEDMAP – 由该 VMA 描述的内存范围包含由 struct folio 描述的内存以及 VM_PFNMAP 风格的“纯 PFN”映射的混合。这用于启用“特殊”映射的写时复制，对此的讨论超出了本书的范围。

- VM_HUGEPAGE – 指示由该 VMA 描述的内存范围已通过 madvise() 标记为 MADV_HUGEPAGE，以将该范围标记为适合合并为透明大页（Transparent Huge Pages, THP）。仅当 /sys/kernel/mm/transparent_hugepages/enabled sysfs

<!-- page: 266 -->

可调参数设置为 madvise 时，此标志才有意义。有关 THP 的更多详细信息，请参见大页章节。

- VM_NOHUGEPAGE – 类似于 VM_HUGEPAGE，这指示由该 VMA 描述的内存范围已通过 madvise() 标记为 MADV_NOHUGEPAGE，表明此内存不适合由 THP 功能合并为大页。有关 THP 的更多详细信息，请参见大页章节。

- VM_HUGETLB – 指示由该 VMA 描述的内存范围构成了 hugetlb 大页内存区域的后备。有关此内容的更多详细信息，请参见大页章节。

- VM_MERGEABLE – 由内核同页合并（Kernel Samepage Merging, KSM）逻辑使用，用于将 VMA 标记为可合并。这超出了本书的范围。

- VM_UFFD_MISSING – 用于跟踪 userfaultfd 内存范围内的缺失页。这超出了本书的范围。

- VM_UFFD_WP – 用于跟踪 userfaultfd 内存范围内的写保护页。这超出了本书的范围。

- VM_SYNC – 由文件直接访问（Direct Access for files, DAX）逻辑使用，以指示应发生同步缺页异常。对 DAX 的讨论超出了本书的范围。

### 4.4.2 分配与释放

VMA 对象通过 vm_area_alloc() 进行分配，该函数简单地通过 kmem_cache_alloc() 从 slab 缓存中分配（有关此内容的更多信息，请参见 slab 章节），如清单 4-12 所示。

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
Listing 4-12: kernel/fork.c: vm_area_alloc()
```

这会调用 vma_init() 来执行初始化，如清单 4-13 所示。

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

```text
621          INIT_LIST_HEAD(&vma->anon_vma_chain);
622  }
Listing 4-13: include/linux/mm.h: vma_init()
```

这将对象清零，将 VMA 所属的进程的 struct mm_struct 对象赋值给它，分配一些清零的操作 dummy_vm_ops，并初始化 anon_vma_chain 列表。

内核决定将已分配的 VMA 放置在哪里以及触发此操作的方式构成了内存映射的主题，在第 5 章中讨论。

通常，内核会尝试操作现有的 VMA 以适应内存映射，这是一个足够广泛的主题，因此有一个专门的章节来讨论它 – 第 5.1 节。

VMA 通过 vm_area_free() 释放，如清单 5-45 所示。

```text
484  void vm_area_free(struct vm_area_struct *vma)
485  {
486          free_anon_vma_name(vma);
487          kmem_cache_free(vm_area_cachep, vma);
488  }
Listing 4-14: kernel/fork.c: vm_area_free()
```

这最终通过 slab 函数 kmem_cache_free() 将 VMA 内存释放回缓存，并通过 free_anon_vma_name() 释放任何已分配的匿名内存映射名称。

### 4.4.3 VMA 布局

VMA 以两种不同的方式连接在一起 – 通过双向链表（尽管不是通过 struct list_head）连接到其所属的 struct mm_struct，由 mm_struct 的 mmap 字段作为头部，并通过每个 VMA 的 vm_prev 和 vm_next 字段相互连接。重要的是，此列表按虚拟地址顺序维护。

此列表允许线性遍历 VMA 并确定每个 VMA 的前驱和后继，但对于查找特定地址并不高效。通过以 mm_struct 的 mm_rb 字段为根的红黑二叉搜索树来实现高效查找，每个 VMA 在其 vm_rb 字段中托管一个节点。

该树以 VMA 的 vm_end 字段为键，这些字段保证不重叠（我们在链接时检查这一点）。在搜索时，我们遍历树以查找具有大于起始地址的 vm_end 值的节点，然后在每种情况下测试 vm_start 是否小于我们的起始地址。

```text
Let’s consider an example VMA tree with VMAs between 0x0 - 0x500, 0x500
- 0x1000, 0x2000 - 0x3000, 3250 - 3750, 0x4000 - 0x4500 and 0x6000 - 0x7000 in Figure
4-15.
```

![Vector illustrations or tables on PDF page 267](../images/page-0267-vector-snapshot.png)

<!-- page: 268 -->

```text
mm_struct
mmap
mm_rb
vma
vma
vma
vma
vma
vma
0       500      1000     1500     2000     2500     3000     3500     4000     4500     5000     5500     6000     6500     7000
```

虚拟地址

图 4-15：VMA 布局示例

请注意，这里每个 VMA 都按其表示的范围成比例显示，并且排列方式使得虚拟地址从左到右递增。

VMA 以二叉树形式链接，以 struct vm_area_struct->vm_end 为键，同时通过 vm_prev 和 vm_next 以链表形式相互连接。

### 4.4.4 VMA 插入/移除

我们在代码清单 4-15 的内核结构体 `struct rb_node` 中检查红黑二叉树节点类型。

```text
5  struct rb_node {
6          unsigned long  __rb_parent_color;
7          struct rb_node *rb_right;
8          struct rb_node *rb_left;
9  } __attribute__((aligned(sizeof(long))));
Listing 4-15: include/linux/rbtree_types.h: struct rb_node
```

`__rb_parent_color` 字段用作红黑树算法的一部分（这超出了本书的范围，但任何优秀的算法书籍都会涵盖它），其中 `rb_left` 和 `rb_right` 分别指向包含 `vm_end` 小于当前节点值的子树（位于左侧）和包含 `vm_end` 大于当前节点值的子树（位于右侧）。根对象 `struct rb_root` 仅仅封装了一个 `rb_node`。

为了将新的虚拟内存区域（VMA）插入到进程地址空间中，我们需要获取父节点的指针（这是为了设置 `__rb_parent_color` 字段）以及 `rb_left` 或 `rb_right` 字段之一的指针，以知道将新节点放置在哪里。

为了维护链表，我们还需要知道一个相邻的 VMA 对象，恰好是前一个 VMA。由此，我们可以找到在我们被插入之前的下一个 VMA，更新它，并将自己指向前一个和后一个 VMA。

![Vector illustrations or tables on PDF page 268](../images/page-0268-vector-snapshot.png)

<!-- page: 269 -->

### 所有这些均由代码清单 4-16 中所示的 `find_vma_links()` 函数提供。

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
Listing 4-16: mm/mmap.c: find_vma_links()
```

### 该函数接受拥有者 `mm_struct`、我们要链接的 VMA 的起始地址 `addr`、我们要链接的 VMA 的排他结束边界 `end`，并输出：

- `pprev` – 指向紧邻此 VMA 之前的 `struct vm_area_struct`（VMA）的指针，如果插入的 VMA 将具有进程地址空间中最低的虚拟地址，则为 NULL。

- `rb_link` – 指向父节点中 `rb_left` 或 `rb_right` 字段的指针，新插入节点的指针必须放置在该字段中。

<!-- page: 270 -->

- `rb_parent` – 指向父节点的指针，如果这将是该地址空间中的第一个 VMA，则为 NULL。

该函数通过遍历每个节点来工作，确定包含的 VMA 的 `vm_end` 边界是否大于要插入的 VMA 的起始地址 `addr` – 如果是，这表明我们应该向左遍历。在这种情况下，该 VMA 可能会与我们的 VMA 重叠 – 我们通过检查它是否在我们之后开始来检查这一点，如果不是，我们引发错误。

否则，我们向右遍历，并且在两种情况下，我们都设置 `__rb_link` 指向我们要遍历到的节点。由于我们将循环条件设定为此非 NULL，最终结果将是它指向 NULL，因此这就是我们应该插入 VMA 的位置。

这里的一个重要细微差别是我们如何跟踪前一个 VMA – 这仅在我们向右遍历时更新。这是正确的，因为在向右遍历之前，我们没有前驱，而当我们这样做时，父节点必须是最近的前驱，因为父节点的 `vm_end` 必须小于我们的，并且其左子树必须小于其本身。

`find_vma_links()` 的使用者有点杂乱：

- `__insert_vm_struct()` – 这被 `__vma_adjust()` 用作辅助函数，作为 VMA 拆分的一部分（在第 5.1 节中详细涵盖）。

- `insert_vm_struct()` – 这是一个辅助函数，用于封装 VMA 的插入，被某些初始化函数和超出范围的“特殊”映射处理函数 `__install_special_mapping()` 使用。

- `copy_vma()` – 当 VMA 需要被复制并因此插入其他地方时，`mremap()` 逻辑使用此函数。

- `munmap_vma_range()` – 讽刺的是，这是调用 `find_vma_links()` 进行 VMA 遍历的最常见方式之一 – 它被 `mmap_region()` 和 `do_brk_flags()` 使用，以解除任何现有映射，同时获取插入新 VMA 所需的字段。

无论使用哪种方法获取 `find_vma_links()` 返回的值，VMA 最终都是通过 `__vma_link()` 链接到进程地址空间中的，如代码清单 5-51 所示。

```text
636  static void
637  __vma_link(struct mm_struct *mm, struct vm_area_struct *vma,
638          struct vm_area_struct *prev, struct rb_node **rb_link,
639          struct rb_node *rb_parent)
640  {
641          __vma_link_list(mm, vma, prev);
642          __vma_link_rb(mm, vma, rb_link, rb_parent);
643  }
Listing 4-17: mm/mmap.c: __vma_link()
```

<!-- page: 271 -->

这将正在插入的 VMA 链接到 VMA 链表和红黑树中。注意参数与 `find_vma_links()` 提供的参数相匹配 – `prev`、`rb_link` 和 `rb_parent`。

### 我们首先通过 __vma_link_list() 将节点插入到链表中，Listing 4-18 展示了该函数的实现。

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
Listing 4-18: mm/util.c: __vma_link_list()
```

这处理了该 VMA 拥有进程地址空间中最早地址的情况（由 prev 为 NULL 指示），并相应地正确更新 mm_struct->mmap 字段。

### 被插入的 VMA、其前驱（如果是第一个，则为 mm_struct 对象）和后继（如果存在）都会被更新。

### 节点通过 __vma_link_rb() 插入到红黑树中，如 Listing 4-19 所示。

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

```text
610           * immediately update the gap to the correct value. Finally we
611           * rebalance the rbtree after all augmented values have been set.
612            */
613          rb_link_node(&vma->vm_rb, rb_parent, rb_link);
614          vma->rb_subtree_gap = 0;
615          vma_gap_update(vma);
616          vma_rb_insert(vma, &mm->mm_rb);
617  }
Listing 4-19: mm/mmap.c: __vma_link_rb()
```

这执行了对 VMA 子树间隙（subtree gap）的更新，并通过 vma_gap_update() 将变更传播到其他节点（存储在其 rb_subtree_gap 字段中）。该字段用于确定小于或等于当前 VMA 区域的 VMA 之间的最大间隙，并在内存映射逻辑确定新 VMA 放置位置时使用。我们将在第 5 章中详细讨论这种初始映射是如何完成的。

实际上，我们通过 rb_link_node() 将节点插入树中，这是内核通用红黑树实现中执行此操作的函数。

最后，我们调用 vma_rb_insert()，它启动 rb_insert_augmented() 以平衡树，并传递 vma_gap_callbacks 回调对象，以便在平衡过程中维护子树间隙的计算。

回到 __vma_link() – 该函数将由 __insert_vm_struct() 或 vma_link() 调用。让我们先看看前者，它相对简单，如 Listing 5-50 所示。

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
Listing 4-20: mm/mmap.c: __insert_vm_struct()
```

这简单地调用 find_vma_links()，然后通过 __vma_link() 链接找到的内容，最后递增 mm_struct->map_count 字段，以指示那里存在一个新的映射。

### 现在查看 Listing 4-21 中展示的 vma_link()。

<!-- page: 273 -->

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
Listing 4-21: mm/mmap.c: vma_link()
```

这同样调用了 __vma_link()，但还包含处理基于文件的 VMA 的逻辑，调用 __vma_link_file() 并获取包含链接到该文件的 VMA 的 struct address_space->i_mmap 区间树的适当锁。有关此内容的更多信息，请参阅关于页缓存的章节。

最后，调用 validate_mm()，它仅在设置了 CONFIG_DEBUG_VM_RB 时执行操作，用于验证由 VMA 逻辑设置的子树间隙。

VMA 的移除稍微复杂一些，关于解除内存映射的深入处理请参见第 5 章，不过我们将检查最终被调用的函数 __vma_unlink()，如 Listing 5-41 所示。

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
Listing 4-22: mm/mmap.c: __vma_unlink()
```

这首先通过 vma_rb_erase_ignore() 从 VMA 树中擦除红黑树节点 – 进而调用 __vma_rb_erase()，后者调用通用红黑树擦除函数 rb_erase_augmented()。

<!-- page: 274 -->

接下来，它通过 __vma_unlink_list() 将 VMA 从链表中释放，如 Listing 5-42 所示。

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
Listing 4-23: mm/util.c: __vma_unlink_list()
```

这执行了 __vma_link_list() 操作的逆过程，在将 VMA 前后的节点链接在一起以排除被解除链接的 VMA 之前，先复制 VMA 前后的内容，同时考虑到这可能是进程地址空间中的第一个 VMA，并相应地处理 mm_struct->mmap 的更新。

最后，通过 vmacache_invalidate() 使 VMA 缓存失效，该函数简单地递增 mm_struct->vmacache_seqnum 序列号来实现这一点。有关 VMA 缓存整体的讨论，请参见下文。

### 4.4.5 VMA 遍历

遍历链表很简单——`struct vm_area_struct` 中的 `vm_prev` 和 `vm_next` 字段提供了遍历这些节点的便捷方式，并且每个 `mm_struct` 都通过其 `mmap` 字段指定了具有最早虚拟地址的 VMA。

然而，按地址查找 VMA 则更为复杂——毕竟，我们建立了一整套红黑树结构以高效地实现这一目标。实现这一目标的主要手段是通过 `find_vma()`，如清单 4-24 所示。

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
Listing 4-24: mm/mmap.c: find_vma()
```

如前所述，VMA 维护在一棵以排他上界 `vm_end` 为键的树中，该函数简单地返回满足输入地址小于 `vm_end` 条件的最早地址（即第一个）的 VMA，或者如果找不到这样的 VMA，则返回 NULL。

这意味着，如果您正在搜索一个地址范围，则需要额外的检查，即检查您范围的起始地址是否大于返回的 VMA 的 `vm_start`。

以这种方式返回 VMA 允许最大的灵活性——我们可以找到大于指定地址的最接近的 VMA，并通过其 `vm_prev` 字段确定小于它的最接近的 VMA（如果需要的话）。

此函数要求持有 `mm_struct->mmap_lock` 信号量的读锁。

第一阶段是检查 VMA 缓存，看看它是否包含指定地址处的 `struct vm_area_struct` (VMA) 对象，通过 `vmacache_find()` 实现。如果是，则简单地返回此 VMA。我们稍后将回到 VMA 缓存的话题。

如果不存在 VMA 缓存条目，我们遍历红黑树。这简单地从 `mm_struct->mm_rb` 开始遍历树，检查每个节点——如果正在检查的节点结束于我们的目标地址之后，我们检查较低地址的 VMA，否则我们检查较高地址的 VMA。

当检查 `vm_end` 大于我们地址的节点时，这些节点实际上可能包含目标地址，因此我们进行额外的检查，看看 `vm_start` 是否小于或等于它——如果是，我们可以提前退出。

完成后，我们通过 `vmacache_update()` 更新 VMA 缓存。

<!-- page: 276 -->

#### 4.4.5.1 VMA 缓存 VMA 缓存简单地是在每个线程的 `struct task_struct->vmacache` 字段中存储的地址与 VMA 之间的哈希。

它使用“序列号”与更新的 VMA 映射保持同步——这是一个简单的整数，维护在 `mm_struct->vmacache_seqnum` 中，每次 VMA 映射更新时都会递增。如果 VMA 缓存的序列号与此不匹配，则它被失效且不被使用。

VMA 缓存中使用的关键数据结构是 `struct vmacache`，如清单 4-25 所示。

```text
34  struct vmacache {
35          u64 seqnum;
36          struct vm_area_struct *vmas[VMACACHE_SIZE];
37  };
Listing 4-25: include/linux/mm_types_task.h: struct vmacache
```

这维护了一个非常简单的 VMA 对象哈希以及上述序列号。此哈希中的条目数由 `VMACACHE_SIZE` 定义，而 `VMACACHE_SIZE` 又由 `VMACACHE_BITS` 决定，并硬编码为 2 位，即 4 个条目。`VMACACHE_MASK` 指定有效的哈希表数组条目作为位掩码。

查找中使用的哈希由 `VMACACHE_HASH()` 决定，如清单 4-26 所示。

```text
19  #define VMACACHE_HASH(addr) ((addr >> VMACACHE_SHIFT) & VMACACHE_MASK)
Listing 4-26: mm/vmacache.c: VMACACHE_HASH()
```

这简单地通过 `VMACACHE_SHIFT` 值进行移位，该值设置为 `PMD_SHIFT`，在 x86-64 上是 21。这意味着在 2 兆字节对齐块中的地址都将解析到同一个数组条目。这已被启发式地确定为仍然是一个有用的粒度。

VMA 缓存条目的查找通过 `vmacache_find()` 执行，如清单 4-27 所示。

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
Listing 4-27: mm/vmacache.c: vmacache_find()
```

我们首先通过 `vmacache_valid()` 确定缓存是否有效，然后遍历所有条目，仅使用哈希值作为起点。如果我们找到一个包含该地址的 VMA（我们不可能合理地缓存位于目标地址之后的 VMA），我们返回它，否则我们返回 NULL。

### 我们在清单 4-28 中检查 vmacache_valid()。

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
Listing 4-28: mm/vmacache.c: vmacache_valid()
```

### 这首先通过 vmacache_valid_mm() 检查 VMA 是否属于当前任务的 mm_struct 以及它是否不是内核线程，然后检查以确

<!-- page: 278 -->

保该缓存和 mm_struct 的序列号彼此相等。如果不相等，则重置序列号，并通过 vmacache_flush() 刷新缓存，该函数只是将整个 vmas 数组清零。

### 最后，对 VMA 缓存的更新是通过清单 4-29 中所示的 vmacache_update() 执行的。

```text
35  void vmacache_update(unsigned long addr, struct vm_area_struct *newvma)
36  {
37          if (vmacache_valid_mm(newvma->vm_mm))
38                  current->vmacache.vmas[VMACACHE_HASH(addr)] = newvma;
39  }
Listing 4-29: mm/vmacache.c: vmacache_update()
```

## 4.5 页缓存简介

在内核中，所有文件、块 I/O 缓冲区和其他相关的“可缓存”对象都保存在内存中的一个键缓存中——即页缓存。我们将简要研究这一主题的基础知识及其与进程内存的关系，但有关此主题的更多详细信息，请参阅专门的页缓存章节。

通常，所有文件都由该缓存中介（例外情况是使用直接 I/O 或直接访问（DAX）的情况，这两个主题均不在本书范围内），内存映射和流式读取操作都从该缓存中读取（对于后者，参见 filemap_read()）。

页缓存中存在的每个对象都由一个 struct address_space 对象描述，映射中的底层页簇通过 mapping 字段指向该对象，如清单 4-30 所示。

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
Listing 4-30: include/linux/fs.h: struct address_space
```

### 检查每个字段：

- host – 如果该对象引用一个文件，此字段引用该文件的 struct inode 对象*。对于页缓存中存在的非文件对象，此字段可以为 NULL。

- i_pages – 一个可扩展数组（eXtensible array）†，包含指向页缓存映射页簇的 struct page 对象的指针。这与 struct folio->index 字段密不可分，该字段指定页簇在页缓存映射中的页偏移量（通过其 mapping 字段引用该映射）。

- invalidate_lock – 一个读写信号量，用于同步对映射的修改，例如读取到页缓存中（例如通过函数 read_cache_page_gfp()）、向其中添加页簇（例如通过 filemap_create_folio() 函数），或在截断时（由文件系统使用 filemap_invalidate_lock() 获取）。

- gfp_mask – 应用于此页缓存条目中页簇分配的 GFP 掩码（有关这些掩码的更多详细信息，请参阅物理内存章节中的 2.6 节）。通常通过 mapping_gfp_mask() 访问。值得注意的是，filemap_create_folio() 引用它来分配页缓存页簇。

*. inode 是一个数据结构，包含文件系统对象的元数据，例如文件大小、访问时间和其他相关信息。它独立于文件在文件系统内的名称或位置。 †. 可扩展数组是一种高效的数据结构，用于存储可能稀疏的大量指针集合，并能够高效地遍历到下一个和上一个元素。内核关于此的文档非常详尽。

<!-- page: 280 -->

- i_mmap_writable – 一个原子计数，用于确定该对象是否被至少一个可写内存映射（即共享映射）引用。如果仅执行了写时复制映射（或者它未被内存映射），这将设置为 0；对于更常见的 MAP_SHARED 文件映射情况（例如在设置了 VM_SHARED 标志的 VMA 下），此值为正，由 mmap_region() 中的 mapping_map_writable() 设置。当移除共享映射时，由 mapping_unmap_writable() 递减。这实现为一个计数器，因为它可以被多个 VMA 引用，因此某些映射可能是私有的，而其他映射则不是，其总体目的是确定底层页簇是否可以被用户态任意写入（由 mapping_writably_mapped() 检查，它只是确定此值是否大于零）。此值可以为负，因为可以通过 mapping_deny_writable() 拒绝可写访问（如果值已经小于或等于零，则失败）。当通过指定 F_SEAL_WRITE 选项的 fcntl() 进行密封/解封时，memfd 功能使用此机制。此拒绝通过 mapping_allow_writable() 反转。

- i_mmap – 指向此可缓存对象的映射的红黑区间树的根。该树由 struct vm_area_struct 节点（即 VMA）组成。它最显著地通过 __vma_link_file() 用于 VMA 区间树操作。匿名映射等效地将它们的 VMA 悬挂在 struct anon_vma 对象上。有关此内容的更多信息，请参阅 5.1 节。

- i_mmap_rwsem – 用于保护 i_mmap 字段的读写信号量。由辅助函数 i_mmap_lock_write()、i_mmap_trylock_write()、i_mmap_unlock_write()、i_mmap_trylock_read()、i_mmap_lock_read() 和 i_mmap_unlock_read() 进行操作。遍历此区间树时必须持有读锁，操作此区间树时必须持有写锁。这通常由执行跨虚拟内存区域（VMA）操作的内存操作调用，例如 unmap_mapping_range_tree()。

- nrpages – 当前存在于页缓存中的此页缓存条目的页数。重要的是，这不等于文件的大小（包含在 struct inode->i_size 中）。例如，一个新打开的文件如果页缓存中还没有页，其 nrpages 将为零，并且每次有页被读入页缓存时，此值都会递增。因此，这给出了包含在 i_pages 中的页的计数。这由 i_pages 的 xarray 锁保护，并在诸如 __filemap_add_folio() 和 page_cache_delete() 等函数中操作。

- writeback_index – 指定回写（即把页缓存中修改过的数据写回到底层存储设备，如磁盘）应开始的页偏移量。由文件系统实现使用，也在 write_cache_pages() 中用于跟踪回写操作直至完成。有关回写的更多信息，请参阅页缓存章节。

<!-- page: 281 -->

- a_ops – 一个 struct address_space_operations 对象，指定针对此页缓存对象的操作函数，由底层文件系统指定。当文件系统不需要特定行为时，通常使用通用函数。有关此内容的更多信息，请参阅页缓存章节。

- flags – 一个标志位图，使用 enum mapping_flags 中描述的位来描述页缓存对象。有关此内容的更多详细信息，请参阅页缓存章节。

- wb_err – 该对象发生的最后一次回写错误。有关此内容的更多信息，请参阅页缓存章节。

- private_lock – 一个自旋锁，保留给该对象所在的文件系统使用。

- private_list – 一个链表头字段，保留给该对象所在的文件系统使用。

- private_data – 一个 void 指针字段，保留给该对象所在的文件系统使用。

该对象充当底层页缓存页簇和虚拟内存区域（VMA）之间的中介，因为这两者都是短暂的。它可能被来自不同进程的 VMA 引用，同样，一个文件也可以从不同的页簇映射。

存储数据的底层页缓存页簇通过其 mapping 字段引用页缓存对象。共享映射（即 MAP_SHARED）直接将虚拟地址映射到底层页缓存页簇。

基于文件的私有映射（这是奇怪的生物，详见第 5 章）要么引用到页缓存页簇的只读写时复制映射，要么引用一个完全独立的匿名页簇，但其 VMA 保留在 i_mmap 树上。

如果 VMA 由文件支持，则其 struct vm_area_struct->vm_file 字段中包含对该文件的引用。缺页异常机制使用此引用来获取底层的 struct address_space 对象，并在内存映射时由 mmap_region() 设置。

VMA 的 vm_file 字段引用的对象是一个 struct file 对象，它包含由进程打开的文件的文件元数据，其中最相关的是 f_mapping 字段，该字段引用 address_space 对象。

Linux 虚拟文件系统中的一个文件关联有一个 inode，它描述文件的元数据（但特别不包括其路径）。内核对此的表示是 struct inode 对象，但打开的文件由 struct file 描述，后者确实引用了特定路径。

由于基于文件的 VMA 是通过文件描述符（因此是特定路径下的文件）明确建立的，因此在这里使用文件对象是合理的。f_mapping 字段重复了 f_inode 的 i_mapping 字段，但由于文件对 inode 的引用被缓存，因此缓存映射也是有用的。通常，此映射简单地等于 &f_inode->i_data，但不能总是假设这种情况成立。

<!-- page: 282 -->

涉及页缓存的更有趣的操作发生在缺页异常时（参见第 6 节），这会调用 VMA 的 struct vm_area_struct->vm_ops->fault() 处理程序，该处理程序要么由文件系统定制，要么更典型地被设置为 filemap_fault() 函数。

这执行文件的实际“缺页调入”，利用 a_ops 函数集（一个 struct address_space_operations 对象）来执行实际从底层文件读取和回写所需的底层工作。

页缓存的一个有趣方面是，当从磁盘读取数据时，用户很可能希望访问超过第一页的数据，而且底层块设备也不一定针对此粒度的数据检索进行了优化。因此，进行预读（readahead）是有意义的，即在页缓存中读取比请求更多的数据。

即使页缓存条目使用完毕后保留它们也是有用的，因为从页缓存读取文件数据比从硬盘读取快得多，并且比从 SSD 或 NVMe 设备等更快的存储读取明显更快。

因此，内核非常倾向于尽可能多地缓存文件数据并将其存储在页缓存中，同时通过内存回收使内存能够在内存压力下轻松释放，如果内存被其他用途所需。

内存的释放由内存回收控制（有关此内容的更多信息，请参阅内存回收章节），并且我们如何优先确定哪些先被释放，由页簇在相应 LRU 列表上的位置决定（有关此内容的更多信息，参见第 11.2 节）。

地址空间对象由文件系统的超级块（描述整个文件系统元数据的结构）分配，由 struct super_block 描述，并通过 struct super_operations->alloc_inode() 实现。

地址空间，包括其 a_ops，由文件系统本身设置，例如 ext4 在 __ext4_iget() 中初始化 inode，并通过 ext4_set_aops() 设置 a_ops。

这是一次快速概览，因为页缓存是一个足够大的主题，值得拥有自己的章节，因此请参考该章节以获取更详细的分析。

## 4.6 每进程内存管理统计计数器

内存管理统计对用户至关重要，因为它们是确定系统内内存状态的主要手段。这些计数器跟踪多种不同的内容，每一项都可以通过 procfs 等接口访问（更多详情请参见第 14.5 节）。

关键的每进程内存管理计数器包括：

- MM_FILEPAGES – 统计包含由文件支持的数据的驻留页（resident pages），不包括由 shmem 内存支持的那些（见下文）。

- MM_ANONPAGES – 统计驻留的匿名内存。

<!-- page: 283 -->

- MM_SWAPENTS – 统计匿名交换项（anonymous swap entries）的数量，即当前被交换出（swapped out）的页的数量。

- MM_SHMEMPAGES – 统计包含由 shmem 文件支持的数据的驻留页，例如 tmpfs 和共享的“匿名”映射。

在一个匿名的枚举（enum）中维护了 NR_MM_COUNTERS 个这样的值。

这些值本身存储在两处——存储在 struct task_struct->rss_stat 中的每线程 struct task_rss_stat 状态，以及存储在 mm_struct->rss_stat 中的每进程地址空间特定的 struct mm_rss_stat 状态。

为什么有两个不同的位置？这是为了考虑到这些计数器属于虚拟地址空间，但可能由多个线程更新，且每个线程都可能并发地进行更新。

N O T E 在 Linux 中，每个单独的线程都被视为一个不同的进程，每个进程都有独立的 struct task_struct 对象，但它们共享同一个 mm_struct。

为了避免严重的锁竞争，每线程的值会被更新，并且仅在每 TASK_RSS_EVENTS_THRESH 个事件时“刷新”到每地址空间的值。

我们在清单 4-31 中检查 struct task_rss_stat 类型。

```text
53  /* per-thread cached information, */
54  struct task_rss_stat {
55          int events;     /* for synchronization threshold */
56          int count[NR_MM_COUNTERS];
57  };
Listing 4-31: include/linux/mm_types_task.h: struct task_rss_stat
```

计数器简单地存储在 count 数组中，events 跟踪已发生的事件数量，以便按照清单 4-32 所示，以 TASK_RSS_EVENTS_THRESH 为批次进行速率限制。

```text
60  struct mm_rss_stat {
61          atomic_long_t count[NR_MM_COUNTERS];
62  };
Listing 4-32: include/linux/mm_types_task.h: struct mm_rss_stat
```

这里维护了一个原子计数器，因为各个线程会更新 count，所以原子值在这些线程之间进行同步。

计数器分别由 inc_mm_counter_fast() 和 dec_mm_counter_fast() 进行递增和递减，这两个函数都将实际操作委托给 add_mm_counter_fast()，如清单 4-33 所示。

```text
194  static void add_mm_counter_fast(struct mm_struct *mm, int member, int val)
195  {
196          struct task_struct *task = current;
197
```

<!-- page: 284 -->

```text
198          if (likely(task->mm == mm))
199                  task->rss_stat.count[member] += val;
200           else
201                  add_mm_counter(mm, member, val);
202  }
Listing 4-33: mm/memory.c: add_mm_counter_fast()
```

请注意，如果内存访问针对的是不属于当前进程的 mm_struct 对象，则该函数回退到 add_mm_counter()，后者简单地递增 mm_struct->rss_stat 的值。

检查每线程值是否准备好刷新到每地址空间值的函数是 check_sync_rss_stat()，它在 handle_mm_fault() 中被调用，即在缺页异常处理过程的开始处。

N O T E 这仅在指定了 SPLIT_RSS_COUNTING 指令时发生，而这又仅在同时指定了 USE_SPLIT_PTE_PTLOCKS 时才会发生。x86-64 架构符合这种情况。并非所有可能更新统计信息的方式都会导致 RSS 统计信息的同步，例如，内核中的零拷贝 TCP 接收实现使用 vm_insert_pages() 将数据放入内存，这根本不会更新 RSS 统计信息。

### 检查清单 4-34 中所示的 check_sync_rss_stat()。

```text
208  static void check_sync_rss_stat(struct task_struct *task)
209  {
210          if (unlikely(task != current))
211                  return;
212          if (unlikely(task->rss_stat.events++ > TASK_RSS_EVENTS_THRESH))
213                  sync_mm_rss(task->mm);
214  }
Listing 4-34: mm/memory.c: check_sync_rss_stat()
```

这简单地递增当前任务的 struct task_rss_stat.event 值，如果它超过阈值 TASK_RSS_EVENTS_THRESH，则调用 sync_mm_rss()，如清单 4-35 所示。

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

```text
Listing 4-35: mm/memory.c: sync_mm_rss()
```

这简单地遍历 MM 计数器，并通过 add_mm_counter() 设置 mm_struct->rss_stat 中的值。

这些计数器用于通过 /proc/$pid/status 等接口向用户输出内存使用统计信息。需要注意的是，由于这里描述的限速机制，这些值对于每个线程最多可能不准确 TASK_RSS_EVENTS_THRESH 个页，例如在 x86-64 上最多为 256 KiB。

因此，对于拥有大量线程的进程，这些值可能相当不可靠，如果需要绝对准确性，应使用 /proc/$pid/smaps_rollup 等替代方案。有关读取这些值的 procfs 接口的详细描述，请参见第 14.5 节。

N O T E 自内核 6.2 以来，这些值的不准确性已得到改善，在 mm: convert mm's rss stats into percpu_counter（提交 f1a7941243c1）中。
