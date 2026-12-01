# 第四章原文单元对应表

本表编号对应 `refined/04-process-memory.md` 的 `src` 注释。英文以 PDF 物理页为依据，`work/pages/` 仅辅助提取。清单代码和命令输出在译文中照原页复制。

## PDF 物理页 224

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0224-01 | `4` | 第四章标题 |
| P0224-02 | `PROCESS MEMORY` | 第四章标题 |
| P0224-03 | `We’ve examined how the kernel manages physical and maps virtual memory.` | 同号 `src` |
| P0224-04 | `Given that the kernel’s reason for being is to provide abstractions for userland` | 同号 `src` |
| P0224-05 | `We examine a simple userland program which allocates and frees system memory in Listing 4-1.` | 同号 `src` |
| P0224-06 | Listing 4-1, lines `#include <stdio.h>` through `{` | 同号 `src`；下一页续 |

## PDF 物理页 225

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0225-01 | Listing 4-1 continuation, from `char *ptr = mmap` through `}` | 同号 `src` |
| P0225-02 | `Listing 4-1: Simple use of mmap and munmap` | 同号 `src` |
| P0225-03 | `Note that we use mmap() rather than malloc()` | 同号 `src` |
| P0225-04 | `We can use the /proc/$pid/smaps† procfs interface` | 同号 `src`；原文称示例为 Listing 4-4，照录 |
| P0225-05 | `/proc/$PID/smaps` output, `Rss: 0 kB` | 同号 `src` |
| P0225-06 | `Listing 4-2: /proc/$PID/smaps output after mmap()` | 同号 `src` |
| P0225-07 | `We can see that the memory region containing our pointer is present` | 同号 `src` |
| P0225-08 | `Answering in two parts – firstly what exactly are /proc/$pid/smaps referring to` | 同号 `src` |
| P0225-09 | `Secondly, and more importantly, how can memory be allocated` | 同号 `src`；跨页续至 P0226-01 |
| P0225-10 | `*. ‘Anonymous’ pages are those that are backed by physical memory, not files.` | 同号 `src` |
| P0225-11 | `†. We will go over memory-specific procfs interfaces in great detail in a later chapter.` | 同号 `src` |

源文疑点：P0224-03 的 `manages physical and maps virtual memory` 省略了第一个宾语中的 `memory`；P0225-04 指向清单 4-4，但本页随后出现的是清单 4-2。译文按原书表述，未擅改编号。

## PDF 物理页 226

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0226-01 | `(e.g. writing into memory marked read-only) and crucially` | 同号 `src`；续 P0225-09 |
| P0226-02 | `As a result, it becomes possible to defer memory allocation` | 同号 `src` |
| P0226-03 | `This concept of demand paging is one which the kernel heavily relies upon.` | 同号 `src` |
| P0226-04 | `This is useful for speeding up forking of processes` | 同号 `src` |
| P0226-05 | `Early on the kernel establishes a zero page` | 同号 `src` |
| P0226-06 | `A memory mapping can map underlying physical memory alone mapping) or an underlying file.` | 同号 `src` |
| P0226-07 | `Anonymous memory is capable of being ‘swapped out’` | 同号 `src` |
| P0226-08 | `4.1 Overcommit` | 同号 `src` |
| P0226-09 | `The ability to allocate more memory than is actually installed in the system` | 同号 `src` |
| P0226-10 | `OVERCOMMIT_GUESS (0) – default` | 同号 `src` |
| P0226-11 | `OVERCOMMIT_ALWAYS (1)` | 同号 `src` |
| P0226-12 | `OVERCOMMIT_NEVER (2) – Attempt to avoid overcommit altogether.` | 同号 `src`；下一页续 |

P0226-06 原文 `alone mapping)` 有疑似残留括号或缺词；译文按该句可确认的“物理内存／文件”对比译出，未补造缺失内容。

## PDF 物理页 227

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0227-01 | `whole is calculated in vm_commit_limit()` | 同号 `src`；续 P0226-12 |
| P0227-02 | `A key difference here is that in OVERCOMMIT_GUESS mode` | 同号 `src` |
| P0227-03 | `For example, invoking mmap() or malloc() to allocate 1 GiB` | 同号 `src` |
| P0227-04 | `NOTE Per-CPU counters are a mechanism` | 同号 `src` |
| P0227-05 | `An important caveat here – any memory that is allocated` | 同号 `src` |
| P0227-06 | `NOTE Additionally, mmap()’d memory with the MAP_NORESERVE flag set` | 同号 `src` |
| P0227-07 | `However memory mapped this way will show up in /proc/$PID/status` | 同号 `src`；提取器误置代码围栏，PDF 为正文 |
| P0227-08 | `Note that no mode prevents demand paging` | 同号 `src` |
| P0227-09 | `Let’s take listing 4-1 and update it` | 同号 `src` |
| P0227-10 | Listing 4-3 begins: `#include <stdio.h>` | 同号 `src`；下一页续 |

## PDF 物理页 228

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0228-01 | Listing 4-3 continuation, `#include <stdlib.h>` through `}` | 同号 `src` |
| P0228-02 | `Listing 4-3: mmap touch page then munmap` | 同号 `src` |
| P0228-03 | `We can now see that the first page of memory has now been allocated` | 同号 `src` |
| P0228-04 | `/proc/$PID/smaps` output, `Rss: 4 kB` | 同号 `src` |
| P0228-05 | `Listing 4-4: /proc/$PID/smaps output after mmap() and touch 1st page` | 同号 `src` |
| P0228-06 | `So to recap – each process has a struct mm_struct object` | 同号 `src` |
| P0228-07 | `Let’s examine each of these concepts in more detail` | 同号 `src` |

P0228-03 称观察二进制 `/proc/$PID/pagemap` 接口，但紧接的清单 4-4 展示 `/proc/$PID/smaps`；按原文保留，并记为疑点。

## PDF 物理页 229

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0229-01 | `4.2 Userland memory from 50,000 feet` | 同号 `src` |
| P0229-02 | Figure 4-1 diagram: `mm_struct`, `vma`, `avc`, `file`, `anon_vma`, `address_space`, `folio`, `Data`, PTE through PGD and VA | 同号 `src`；原页快照保留连线 |
| P0229-03 | `Figure 4-1: Overview of userland memory allocation` | 同号 `src` |
| P0229-04 | `Note that:` | 同号 `src` |
| P0229-05 | `Denotes that B is a member of a list declared in A.` | 同号 `src` |
| P0229-06 | `Denotes that B is a node in a red/black tree rooted in A.` | 同号 `src` |
| P0229-07 | `4.2.1 Describing userland memory` | 同号 `src` |
| P0229-08 | `This diagram may seem a little overwhelming at first` | 同号 `src` |

## PDF 物理页 230

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0230-01 | `struct mm_struct – This is the core data structure` | 同号 `src` |
| P0230-02 | `struct vm_area_struct (VMAs) – This is one of the most important` | 同号 `src` |
| P0230-03 | `struct anon_vma_chain – Virtual memory is in a state of constant flux` | 同号 `src` |
| P0230-04 | `There is, as a result, a many-to-many mapping` | 同号 `src` |
| P0230-05 | `struct file – A single file can be mapped` | 同号 `src` |
| P0230-06 | `When a file is open in a process` | 同号 `src` |
| P0230-07 | `The file object therefore resembles the anon_vma_chain object` | 同号 `src` |
| P0230-08 | `struct anon_vma – Each folio which forms part` | 同号 `src` |
| P0230-09 | `struct address_space – Describes an element that resides within the page cache` | 同号 `src` |
| P0230-10 | `The folios which make up entries in the page cache` | 同号 `src` |
| P0230-11 | `*. An interval tree is a red/black tree` | 同号 `src` |

## PDF 物理页 231

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0231-01 | `struct folio – The metadata describing either a single base page` | 同号 `src` |
| P0231-02 | `Data pages – These are the underlying base pages` | 同号 `src` |
| P0231-03 | `Page tables (PGD - PTE) – These are sparse data structures` | 同号 `src` |
| P0231-04 | `Virtual Addresses (VAs) – These are the memory addresses used in userland` | 同号 `src` |
| P0231-05 | `We will spend the rest of this chapter describing each` | 同号 `src` |
| P0231-06 | `4.3 The process address space` | 同号 `src` |
| P0231-07 | `Each process has its memory state stored in struct mm_struct objects.` | 同号 `src` |
| P0231-08 | `Kernel threads do not require userspace mappings` | 同号 `src` |
| P0231-09 | Listing 4-5, `context_switch()` beginning | 同号 `src`；下一页续 |
| P0231-10 | `*. This is not always the case, as kernel threads can actually ‘borrow’` | 同号 `src` |

## PDF 物理页 232

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0232-01 | Listing 4-5 continuation, lines 5147–5186 | 同号 `src` |
| P0232-02 | `Listing 4-5: kernel/sched/core.c: context_switch()` | 同号 `src` |
| P0232-03 | `The struct mm_struct reference count` | 同号 `src` |
| P0232-04 | `The key purpose of mm_struct however is to store the state` | 同号 `src` |
| P0232-05 | `Since the data structure encompasses a great many fields` | 同号 `src` |
| P0232-06 | Listing 4-6, `struct mm_struct` lines 486–496 | 同号 `src`；下一页续 |

## PDF 物理页 233

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0233-01 | Listing 4-6 continuation, lines 503–557 | 同号 `src`；下一页续 |

## PDF 物理页 234

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0234-01 | Listing 4-6 continuation, lines 558–682 | 同号 `src` |
| P0234-02 | `Listing 4-6: include/linux/mm_types.h: Simplified struct mm_struct` | 同号 `src` |
| P0234-03 | `Examining each field:` | 同号 `src` |
| P0234-04 | `mmap – Points to the first VMA in the address space` | 同号 `src` |
| P0234-05 | `mm_rb – The root node of a red/black tree` | 同号 `src` |

## PDF 物理页 235

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0235-01 | `vmacache_seqnum – A ‘sequence number’` | 同号 `src` |
| P0235-02 | `get_unmapped_area – The default method used to find unmapped memory` | 同号 `src` |
| P0235-03 | `mmap_base – The minimum address from which mmap() allocations` | 同号 `src` |
| P0235-04 | `task_size – The maximum virtual memory size` | 同号 `src` |
| P0235-05 | `highest_vm_end – The maximum exclusive upper bound` | 同号 `src` |
| P0235-06 | `pgd – A virtual mapping of the highest order page table` | 同号 `src` |
| P0235-07 | `mm_users – See section 4.3.1` | 同号 `src` |
| P0235-08 | `mm_count – See section 4.3.1` | 同号 `src` |
| P0235-09 | `pgtables_bytes – Atomic value indicating the number of bytes` | 同号 `src` |
| P0235-10 | `map_count – A count of the number of VMAs` | 同号 `src`；提取器误置代码围栏，PDF 为列表项 |

## PDF 物理页 236

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0236-01 | `page_table_lock – One of the two most important userspace memory locks` | 同号 `src` |
| P0236-02 | `mmap_lock – The other of the two most important userspace locks` | 同号 `src` |
| P0236-03 | `mmlist – A struct list_head node` | 同号 `src` |
| P0236-04 | `def_flags – Specifies default VMA flags` | 同号 `src` |
| P0236-05 | `write_protect_seq – Lock used to protect` | 同号 `src` |
| P0236-06 | `flags – Contains a bitmap of flags` | 同号 `src` |
| P0236-07 | `owner – Indicates which process` | 同号 `src` |
| P0236-08 | `cpu_bitmap – Used by mm_cpumask()` | 同号 `src` |
| P0236-09 | `4.3.1 mm_struct reference counting` | 同号 `src` |
| P0236-10 | `As described above, there are two reference counts` | 同号 `src` |
| P0236-11 | `4.3.1.1 mm_users` | 同号 `src` |
| P0236-12 | `Incremented by mmget()` | 同号 `src` |

## PDF 物理页 237

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0237-01 | `Counts the number of userland references` | 同号 `src` |
| P0237-02 | `When this reference count reaches zero` | 同号 `src` |
| P0237-03 | `Other users which increment this reference counter` | 同号 `src` |
| P0237-04 | `4.3.1.2 mm_count` | 同号 `src` |
| P0237-05 | `Incremented by mmgrab() and decremented by mmdrop().` | 同号 `src` |
| P0237-06 | `Counts the number of kernel references` | 同号 `src` |
| P0237-07 | `The reference count is incremented when lazy TLB mode is entered` | 同号 `src` |
| P0237-08 | `If the reference count drops to zero` | 同号 `src` |
| P0237-09 | `4.3.2 The initial process address space` | 同号 `src` |
| P0237-10 | `Each processor has an idle task` | 同号 `src` |
| P0237-11 | `The progenitor of each CPU’s idle task` | 同号 `src` |
| P0237-12 | `*. we use ‘task’ and ‘process’ interchangeably` | 同号 `src` |

## PDF 物理页 238

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0238-01 | Listing 4-7, `mm/init-mm.c: init_mm`, lines 30–46 | 同号 `src` |
| P0238-02 | `Listing 4-7: mm/init-mm.c: init_mm` | 同号 `src` |
| P0238-03 | `Note that the mm_users field is initialised to 2.` | 同号 `src` |
| P0238-04 | `The global struct mm_struct object init_mm is used` | 同号 `src` |
| P0238-05 | `As the active mm_struct for the CPU idle tasks` | 同号 `src` |
| P0238-06 | `During kernel initialisation, where we need to have both a PGD` | 同号 `src` |
| P0238-07 | `As the mm_struct parameter for kernel-specific page table functions` | 同号 `src` |
| P0238-08 | `As the head of the list of mm_struct objects` | 同号 `src` |
| P0238-09 | `In x86-64, when flushing the TLB via flush_tlb_func()` | 同号 `src` |

## PDF 物理页 239

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0239-01 | `When a ‘spurious fault’ occurs in x86-64` | 同号 `src`；续上一页用途列表 |
| P0239-02 | `The key purpose is to both have an early kernel process address space` | 同号 `src` |
| P0239-03 | `The PGD used by init_mm is very important` | 同号 `src` |
| P0239-04 | `4.3.3 Kernel PGD maintenance` | 同号 `src` |
| P0239-05 | `Kernel page table mappings are rooted in the PGD` | 同号 `src` |
| P0239-06 | `Userland mappings are always present whether in userland or kernel mode` | 同号 `src` |
| P0239-07 | `The kernel needs to have userland mappings in place` | 同号 `src` |
| P0239-08 | `4.3.3.1 Page Table Isolation` | 同号 `src` |
| P0239-09 | `When the PTI mitigation is not in place` | 同号 `src` |
| P0239-10 | `The feature is made available via CONFIG_PAGE_TABLE_ISOLATION` | 同号 `src` |
| P0239-11 | `When PTI is enabled, then PGDs are allocated as order-1` | 同号 `src` |
| P0239-12 | `In kernel mode (the first 4 KiB of the order-1 PGD)` | 同号 `src` |
| P0239-13 | `In userland mode, however (the last 4 KiB of the order-1 GPD)` | 同号 `src`；下一页续；原文 `GPD` 疑似 `PGD` 笔误 |

## PDF 物理页 240

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0240-01 | `to permit kernel transition. By using order-1 PGD pages` | 同号 `src`；续 P0239-13 |
| P0240-02 | `Importantly, note that the struct mm_struct->pgd field` | 同号 `src` |
| P0240-03 | `When a PGD entry needs to be updated for userland` | 同号 `src` |
| P0240-04 | `Switching between processes is ultimately performed by switch_mm_irqs_off()` | 同号 `src` |
| P0240-05 | `These functions change the PGD the CPU is currently using` | 同号 `src` |
| P0240-06 | `Note however that we remain in kernel mode` | 同号 `src` |
| P0240-07 | `The real change arises in the entry code` | 同号 `src` |
| P0240-08 | `I have focused on the PTI logic in a fair bit of detail` | 同号 `src` |
| P0240-09 | `4.3.3.2 Maintaining kernel mappings between processes` | 同号 `src` |
| P0240-10 | `Early kernel code updates swapper_pg_dir` | 同号 `src` |
| P0240-11 | `When it comes to examining how kernel mappings are propagated` | 同号 `src` |
| P0240-12 | `*. There is some additional logic here relating to PCIDs` | 同号 `src` |

## PDF 物理页 241

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0241-01 | `On fork, page tables are copied via copy_page_range()` | 同号 `src` |
| P0241-02 | `On execve either kernel_execve() will be invoked` | 同号 `src` |
| P0241-03 | `This function allocates the PGD via mm_alloc_pgd()` | 同号 `src` |
| P0241-04 | Listing 4-8 `pgd_alloc()`, lines 424–469 | 同号 `src` |
| P0241-05 | `Listing 4-8: arch/x86/mm/pgtable.c: pgd_alloc()` | 同号 `src` |
| P0241-06 | `We exclude pre-population logic here` | 同号 `src` |
| P0241-07 | Listing 4-9 `pgd_ctor()` begins, lines 123–124 | 同号 `src`；下一页续 |

## PDF 物理页 242

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0242-01 | Listing 4-9 `pgd_ctor()` continuation, lines 125–141 | 同号 `src` |
| P0242-02 | `Listing 4-9: arch/x86/mm/pgtable.c: pgd_ctor()` | 同号 `src` |
| P0242-03 | `This directly copies from the swapper_pg_dir` | 同号 `src` |
| P0242-04 | Listing 4-10 `clone_pgd_range()`, lines 1232–1252 | 同号 `src` |
| P0242-05 | `Listing 4-10: arch/x86/include/asm/pgtable.h: clone_pgd_range()` | 同号 `src` |

## PDF 物理页 243

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0243-01 | `The fundamental task here is very simple` | 同号 `src` |
| P0243-02 | `Note that pgd_alloc() holds the global pgd_lock` | 同号 `src` |
| P0243-03 | `This list is used during early initialisation` | 同号 `src` |
| P0243-04 | `Since all of the PGD entries that point to P4D mappings` | 同号 `src` |
| P0243-05 | `On kernel start the init process, PID 1` | 同号 `src` |
| P0243-06 | `4.3.4 Process address space locking` | 同号 `src` |
| P0243-07 | `The two key locks at the process address space level` | 同号 `src` |
| P0243-08 | `These locks are absolutely critical` | 同号 `src` |
| P0243-09 | `4.3.4.1 Page table lock` | 同号 `src` |
| P0243-10 | `As described in the virtual memory chapter` | 同号 `src` |
| P0243-11 | `However, there are cases where the lock is used` | 同号 `src` |
| P0243-12 | `Protecting stack expansion` | 同号 `src` |

## PDF 物理页 244

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0244-01 | `page_table_lock is used to place the entire update process` | 同号 `src` |
| P0244-02 | `Protecting VMA gap calculation` | 同号 `src` |
| P0244-03 | `Protecting the update of the anon_vma field` | 同号 `src` |
| P0244-04 | `4.3.4.2 mmap lock` | 同号 `src` |
| P0244-05 | `The struct mm_struct->mmap_lock field` | 同号 `src` |
| P0244-06 | `It is a very heavily contended lock` | 同号 `src` |
| P0244-07 | `The struct rw_semaphore object is a lock type` | 同号 `src` |
| P0244-08 | `The lock is designed such that` | 同号 `src` |
| P0244-09 | `There are a number of helper functions` | 同号 `src` |
| P0244-10 | `4.3.4.3 General mmap_lock functions` | 同号 `src` |
| P0244-11 | `mmap_init_lock()` | 同号 `src` |
| P0244-12 | `Under circumstances where locks are acquired` | 同号 `src` |

## PDF 物理页 245

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0245-01 | `mmap_assert_locked()` | 同号 `src` |
| P0245-02 | `mmap_assert_write_locked()` | 同号 `src` |
| P0245-03 | `mmap_lock_is_contended()` | 同号 `src` |
| P0245-04 | `4.3.4.4 mmap_lock write functions` | 同号 `src` |
| P0245-05 | `Note that we describe the use of these` | 同号 `src` |
| P0245-06 | `mmap_write_lock()` | 同号 `src` |
| P0245-07 | `mmap_write_lock_nested()` | 同号 `src` |
| P0245-08 | `mmap_write_lock_killable()` | 同号 `src` |
| P0245-09 | `mmap_write_trylock()` | 同号 `src` |
| P0245-10 | `mmap_write_downgrade()` | 同号 `src` |
| P0245-11 | `mmap_write_unlock()` | 同号 `src` |
| P0245-12 | `lockdep is a means by which lock dependencies` | 同号 `src` |

## PDF 物理页 246

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0246-01 | `4.3.4.5 mmap_lock read functions` | 同号 `src` |
| P0246-02 | `Note that we describe the use of these` | 同号 `src` |
| P0246-03 | `mmap_read_lock()` | 同号 `src` |
| P0246-04 | `mmap_read_lock_killable()` | 同号 `src` |
| P0246-05 | `mmap_read_trylock()` | 同号 `src` |
| P0246-06 | `mmap_read_unlock()` | 同号 `src` |
| P0246-07 | `mmap_read_unlock_non_owner()` | 同号 `src` |
| P0246-08 | `4.3.4.6 Use of mmap locks` | 同号 `src` |
| P0246-09 | `For the purposes of examining the lifetime` | 同号 `src` |
| P0246-10 | `In order to get a sense of just how important` | 同号 `src` |
| P0246-11 | `This lock is quite so contended` | 同号 `src` |
| P0246-12 | `Exclude initialisation of struct mm_struct objects` | 同号 `src` |
| P0246-13 | `Exclude all driver usage` | 同号 `src` |
| P0246-14 | `The x86-64 architecture` | 同号 `src` |
| P0246-15 | `ELF, if examining binary format-specific logic` | 同号 `src` |
| P0246-16 | `Focusing therefore on the core users of this lock` | 同号 `src`；下一页续 |

## PDF 物理页 247

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0247-01 | `of both where these locks are acquired` | 同号 `src`；续 P0246-16 |
| P0247-02 | `The subsequent diagrams use this key:` | 同号 `src` |
| P0247-03 | `Denotes that an mmap_lock is acquired` | 同号 `src` |
| P0247-04 | `Denotes that an mmap_lock is held on invocation` | 同号 `src` |
| P0247-05 | `syscall: Denotes that this function is a system call` | 同号 `src` |
| P0247-06 | `Denotes that this function is an interrupt handler` | 同号 `src` |
| P0247-07 | Figure 4-2 diagram: mmap-related call graph and R/W lock marks | 同号 `src`；原图快照保留全部箭头与位置 |
| P0247-08 | `Figure 4-2: mmap mmap_lock invocations` | 同号 `src` |

## PDF 物理页 248

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0248-01 | Figure 4-3 diagram: fork paths and W marks | 同号 `src`；原图快照保留 |
| P0248-02 | `Figure 4-3: Fork mmap_lock invocations` | 同号 `src` |
| P0248-03 | Figure 4-4 diagram: page fault call paths | 同号 `src`；图中概述第一部分 |
| P0248-04 | Figure 4-4 diagram: lock release conditions | 同号 `src`；图中概述第二部分 |
| P0248-05 | `Figure 4-4: Page fault mmap_lock invocations` | 同号 `src` |
| P0248-06 | `Note: If a fault releases the mmap_lock` | 同号 `src` |

## PDF 物理页 249

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0249-01 | Figure 4-5 diagram: GUP paths, conditions and R marks | 同号 `src`；原图快照保留 |
| P0249-02 | `Figure 4-5: GUP mmap_lock invocations` | 同号 `src` |
| P0249-03 | Figure 4-6 diagram: mlock calls and R/W marks | 同号 `src`；原图快照保留 |
| P0249-04 | `Figure 4-6: mlock() mmap_lock invocations` | 同号 `src` |

## PDF 物理页 250

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0250-01 | Figure 4-7 diagram: madvise paths and R/W release/reacquire conditions | 同号 `src`；原图快照保留 |
| P0250-02 | `Figure 4-7: madvise() mmap_lock invocations` | 同号 `src` |

## PDF 物理页 251

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0251-01 | `Figure 4-8: Core dump call graph` | 同号 `src` |
| P0251-02 | `Figure 4-8: Core dump (x86-64) mmap_lock invocation` | 同号 `src` |

## PDF 物理页 252

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0252-01 | `Figure 4-9: CPU exception call graph` | 同号 `src` |
| P0252-02 | `Figure 4-9: CPU exception (x86-64) mmap_lock invocations` | 同号 `src` |

## PDF 物理页 253

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0253-01 | `Figure 4-10: procfs call graph` | 同号 `src` |
| P0253-02 | `Figure 4-10: procfs mmap_lock invocations` | 同号 `src` |

## PDF 物理页 254

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0254-01 | `Figure 4-11: OOM killer call graph` | 同号 `src` |
| P0254-02 | `Figure 4-11: Out Of Memory (OOM) killer mmap_lock invocations` | 同号 `src` |
| P0254-03 | `Figure 4-12: prctl call graph` | 同号 `src` |
| P0254-04 | `Figure 4-12: prctl() mmap_lock invocations` | 同号 `src` |

## PDF 物理页 255

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0255-01 | `Figure 4-13: NUMA call graph` | 同号 `src` |
| P0255-02 | `Figure 4-13: NUMA mmap_lock invocations` | 同号 `src` |
| P0255-03 | `Figure 4-14: miscellaneous call graph` | 同号 `src` |
| P0255-04 | `Figure 4-14: Miscellaneous mmap_lock invocations` | 同号 `src` |
| P0255-05 | `4.3.5 Process address space flags` | 同号 `src` |
| P0255-06 | `The struct mm_struct->flags field contains a bitmap` | 同号 `src` |
| P0255-07 | `4.3.5.1 Core dump user flags` | 同号 `src` |
| P0255-08 | `A core dump is the means by which` | 同号 `src`；下一页续 |

## PDF 物理页 256

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0256-01 | `fact for debugging purposes` | 同号 `src` |
| P0256-02 | `Note that these indicate values not bit indexes` | 同号 `src` |
| P0256-03 | `SUID_DUMP_DISABLE` | 同号 `src` |
| P0256-04 | `SUID_DUMP_USER` | 同号 `src` |
| P0256-05 | `SUID_DUMP_ROOT` | 同号 `src` |
| P0256-06 | `These are accessed via __get_dumpable()` | 同号 `src` |
| P0256-07 | `Userland can adjust a process’s dump mode` | 同号 `src` |
| P0256-08 | `If a binary is setuid` | 同号 `src` |
| P0256-09 | `4.3.5.2 Core dump filter flags` | 同号 `src` |
| P0256-10 | `Which classes of memory that get core dumped` | 同号 `src` |
| P0256-11 | `Note that each VMA can override` | 同号 `src` |
| P0256-12 | `Examining each of these flags` | 同号 `src` |
| P0256-13 | `MMF_DUMP_ANON_PRIVATE` | 同号 `src` |
| P0256-14 | `MMF_DUMP_ANON_SHARED` | 同号 `src` |
| P0256-15 | `MMF_DUMP_MAPPED_PRIVATE` | 同号 `src` |
| P0256-16 | `MMF_DUMP_MAPPED_SHARED` | 同号 `src` |
| P0256-17 | `MMF_DUMP_ELF_HEADERS` | 同号 `src` |
| P0256-18 | `MMF_DUMP_HUGETLB_PRIVATE` | 同号 `src` |

## PDF 物理页 257

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0257-01 | `MMF_DUMP_HUGETLB_SHARED` | 同号 `src` |
| P0257-02 | `MMF_DUMP_DAX_PRIVATE` | 同号 `src` |
| P0257-03 | `MMF_DUMP_DAX_SHARED` | 同号 `src` |
| P0257-04 | `The default flags are determined by MMF_DUMP_FILTER_DEFAULT` | 同号 `src` |
| P0257-05 | `4.3.5.3 Other flags` | 同号 `src` |
| P0257-06 | `There are a number of other non-coredump flags` | 同号 `src` |
| P0257-07 | `MMF_VM_MERGEABLE` | 同号 `src` |
| P0257-08 | `MMF_VM_HUGEPAGE` | 同号 `src` |
| P0257-09 | `MMF_HAS_UPROBES` | 同号 `src` |
| P0257-10 | `MMF_RECALC_UPROBES` | 同号 `src` |
| P0257-11 | `MMF_OOM_SKIP` | 同号 `src` |
| P0257-12 | `MMF_UNSTABLE` | 同号 `src` |
| P0257-13 | `MMF_HUGE_ZERO_PAGE` | 同号 `src` |
| P0257-14 | `MMF_DISABLE_THP` | 同号 `src`；下一页续 |

## PDF 物理页 258

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0258-01 | `either via prctl() using PR_GET_THP_DISABLE` | 同号 `src` |
| P0258-02 | `MMF_OOM_VICTIM` | 同号 `src` |
| P0258-03 | `MMF_OOM_REAP_QUEUED` | 同号 `src` |
| P0258-04 | `MMF_MULTIPROCESS` | 同号 `src` |
| P0258-05 | `MMF_HAS_PINNED` | 同号 `src` |
| P0258-06 | `4.4 Virtual Memory Areas (VMAs)` | 同号 `src` |
| P0258-07 | `Each contiguous range of virtual memory` | 同号 `src` |
| P0258-08 | `These are ultimately the fundamental building block` | 同号 `src` |
| P0258-09 | `Since we can ‘fault in’ memory on demand` | 同号 `src` |
| P0258-10 | `Examining a simplified struct vm_area_struct` | 同号 `src` |
| P0258-11 | `Listing 4-11 begins, lines 397–400` | 同号 `src` |
| P0258-12 | `A page fault occurs when memory is either not virtually mapped` | 同号 `src` |

## PDF 物理页 259

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0259-01 | `Listing 4-11, vm_area_struct lines 401–445` | 同号 `src` |

## PDF 物理页 260

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0260-01 | `Listing 4-11 continuation, lines 446–483` | 同号 `src` |
| P0260-02 | `Listing 4-11: include/linux/mm_types.h` | 同号 `src` |
| P0260-03 | `Examining each field:` | 同号 `src` |
| P0260-04 | `vm_start – The first address mapped` | 同号 `src` |
| P0260-05 | `vm_end – The exclusive upper bound` | 同号 `src` |
| P0260-06 | `vm_next – The next VMA` | 同号 `src` |
| P0260-07 | `vm_prev – The previous VMA` | 同号 `src` |
| P0260-08 | `vm_rb – Node object with linkage` | 同号 `src` |

## PDF 物理页 261

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0261-01 | `rb_subtree_gap – The largest free gap` | 同号 `src` |
| P0261-02 | `vm_mm – A pointer to the process address space` | 同号 `src` |
| P0261-03 | `vm_page_prot – The pgprot_t protection bits` | 同号 `src` |
| P0261-04 | `vm_flags – Flags describing the VMA` | 同号 `src` |
| P0261-05 | `shared.rb – If file-backed` | 同号 `src` |
| P0261-06 | `shared.rb_subtree_last – Used in conjunction` | 同号 `src` |
| P0261-07 | `anon_name – This is held in union` | 同号 `src`；下一页续 |

## PDF 物理页 262

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0262-01 | `reaches zero, frees it via anon_vma_name_free()` | 同号 `src` |
| P0262-02 | `anon_vma – Represents an object which links folios with VMAs` | 同号 `src` |
| P0262-03 | `anon_vma_chain – Forking means that an anon_vma object` | 同号 `src` |
| P0262-04 | `vm_ops – Contains operations defined` | 同号 `src` |
| P0262-05 | `vm_pgoff – If file-backed, the offset` | 同号 `src` |
| P0262-06 | `vm_file – If file-backed` | 同号 `src` |
| P0262-07 | `vm_private_data – A field available` | 同号 `src` |
| P0262-08 | `vm_policy – A field used to keep track` | 同号 `src` |
| P0262-09 | `4.4.1 VMA flags` | 同号 `src` |
| P0262-10 | `A VMA’s struct vm_area_struct->vm_flags field` | 同号 `src`；下一页续 |

## PDF 物理页 263

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0263-01 | `with different flags are immediately adjacent` | 同号 `src` |
| P0263-02 | `Examining each of the flags` | 同号 `src` |
| P0263-03 | `VM_NONE` | 同号 `src` |
| P0263-04 | `VM_READ` | 同号 `src` |
| P0263-05 | `VM_WRITE` | 同号 `src` |
| P0263-06 | `VM_EXEC` | 同号 `src` |
| P0263-07 | `VM_SHARED` | 同号 `src` |
| P0263-08 | `VM_MAYREAD` | 同号 `src` |
| P0263-09 | `VM_MAYWRITE` | 同号 `src` |
| P0263-10 | `VM_MAYEXEC` | 同号 `src` |
| P0263-11 | `The zero page is an area of memory` | 同号 `src` |

## PDF 物理页 264

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0264-01 | `VM_MAYSHARE` | 同号 `src` |
| P0264-02 | `VM_GROWSDOWN` | 同号 `src` |
| P0264-03 | `VM_PFNMAP` | 同号 `src` |
| P0264-04 | `VM_LOCKED` | 同号 `src` |
| P0264-05 | `VM_LOCKONFAULT` | 同号 `src` |
| P0264-06 | `VM_IO` | 同号 `src` |
| P0264-07 | `VM_SEQ_READ` | 同号 `src` |
| P0264-08 | `VM_RAND_READ` | 同号 `src` |

## PDF 物理页 265

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0265-01 | `VM_DONTCOPY` | 同号 `src` |
| P0265-02 | `VM_DONTEXPAND` | 同号 `src` |
| P0265-03 | `VM_DONTDUMP` | 同号 `src` |
| P0265-04 | `VM_WIPEONFORK` | 同号 `src` |
| P0265-05 | `VM_NORESERVE` | 同号 `src` |
| P0265-06 | `VM_SOFTDIRTY` | 同号 `src` |
| P0265-07 | `VM_ACCOUNT` | 同号 `src` |
| P0265-08 | `VM_MIXEDMAP` | 同号 `src` |
| P0265-09 | `VM_HUGEPAGE` | 同号 `src`；下一页续 |

## PDF 物理页 266

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0266-01 | `tunable is set to madvise` | 同号 `src` |
| P0266-02 | `VM_NOHUGEPAGE` | 同号 `src` |
| P0266-03 | `VM_HUGETLB` | 同号 `src` |
| P0266-04 | `VM_MERGEABLE` | 同号 `src` |
| P0266-05 | `VM_UFFD_MISSING` | 同号 `src` |
| P0266-06 | `VM_UFFD_WP` | 同号 `src` |
| P0266-07 | `VM_SYNC` | 同号 `src` |
| P0266-08 | `4.4.2 Allocation and freeing` | 同号 `src` |
| P0266-09 | `VMA objects are allocated via vm_area_alloc()` | 同号 `src` |
| P0266-10 | `Listing 4-12 vm_area_alloc() code` | 同号 `src` |
| P0266-11 | `Listing 4-12: kernel/fork.c: vm_area_alloc()` | 同号 `src` |
| P0266-12 | `This calls vma_init() to perform initialisation` | 同号 `src` |
| P0266-13 | `Listing 4-13 vma_init() begins` | 同号 `src`；下一页续 |

## PDF 物理页 267

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0267-01 | `Listing 4-13 continuation, lines 621–622` | 同号 `src` |
| P0267-02 | `Listing 4-13: include/linux/mm.h: vma_init()` | 同号 `src` |
| P0267-03 | `This zeroes the object` | 同号 `src` |
| P0267-04 | `The means by which the kernel decides` | 同号 `src` |
| P0267-05 | `Often, the kernel will attempt` | 同号 `src` |
| P0267-06 | `VMAs are freed via vm_area_free() as shown in Listing 5-45` | 同号 `src` |
| P0267-07 | `Listing 4-14: vm_area_free() code` | 同号 `src` |
| P0267-08 | `Listing 4-14: kernel/fork.c: vm_area_free()` | 同号 `src` |
| P0267-09 | `This ultimately frees the VMA memory` | 同号 `src` |
| P0267-10 | `4.4.3 VMA layout` | 同号 `src` |
| P0267-11 | `VMAs are tied together in two different ways` | 同号 `src` |
| P0267-12 | `This list permits linear traversal` | 同号 `src` |
| P0267-13 | `The tree is keyed on the vm_end field` | 同号 `src` |
| P0267-14 | `Let’s consider an example VMA tree` | 同号 `src` |

## PDF 物理页 268

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0268-01 | `Figure 4-15 diagram` | 同号 `src` |
| P0268-02 | `Figure 4-15: Example VMA layout` | 同号 `src` |
| P0268-03 | `Note that here each VMA is shown proportionate` | 同号 `src` |
| P0268-04 | `The VMAs are linked in a binary tree` | 同号 `src` |
| P0268-05 | `4.4.4 VMA insertion/removal` | 同号 `src` |
| P0268-06 | `We examine the red/black binary tree node type` | 同号 `src` |
| P0268-07 | `Listing 4-15: struct rb_node code` | 同号 `src` |
| P0268-08 | `Listing 4-15: include/linux/rbtree_types.h` | 同号 `src` |
| P0268-09 | `The __rb_parent_color field is used` | 同号 `src` |
| P0268-10 | `In order to insert new VMAs` | 同号 `src` |
| P0268-11 | `In order to maintain the linked list` | 同号 `src` |

## PDF 物理页 269

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0269-01 | `All of these are provided by the find_vma_links() function` | 同号 `src` |
| P0269-02 | `Listing 4-16: find_vma_links() code` | 同号 `src` |
| P0269-03 | `Listing 4-16: mm/mmap.c: find_vma_links()` | 同号 `src` |
| P0269-04 | `This function accepts the owning mm_struct` | 同号 `src` |
| P0269-05 | `pprev – A pointer to the struct vm_area_struct` | 同号 `src` |
| P0269-06 | `rb_link – A pointer to either the rb_left or rb_right` | 同号 `src` |

## PDF 物理页 270

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0270-01 | `rb_parent – A pointer to the parent node` | 同号 `src` |
| P0270-02 | `The function works by traversing` | 同号 `src` |
| P0270-03 | `Otherwise we traverse right` | 同号 `src` |
| P0270-04 | `An important nuance here is how we track` | 同号 `src` |
| P0270-05 | `The users of find_vma_links()` | 同号 `src` |
| P0270-06 | `__insert_vm_struct()` | 同号 `src` |
| P0270-07 | `insert_vm_struct()` | 同号 `src` |
| P0270-08 | `copy_vma()` | 同号 `src` |
| P0270-09 | `munmap_vma_range()` | 同号 `src` |
| P0270-10 | `Regardless of the method used to obtain` | 同号 `src` |
| P0270-11 | `Listing 4-17: __vma_link() code` | 同号 `src` |
| P0270-12 | `Listing 4-17: mm/mmap.c: __vma_link()` | 同号 `src` |

## PDF 物理页 271

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0271-01 | `This links the VMA being inserted` | 同号 `src` |
| P0271-02 | `We first insert into the linked list` | 同号 `src` |
| P0271-03 | `Listing 4-18: __vma_link_list() code` | 同号 `src` |
| P0271-04 | `Listing 4-18: mm/util.c: __vma_link_list()` | 同号 `src` |
| P0271-05 | `This handles the case where this VMA` | 同号 `src` |
| P0271-06 | `Both the inserted VMA, its predecessor` | 同号 `src` |
| P0271-07 | `The node is inserted into the red/black tree` | 同号 `src` |
| P0271-08 | `Listing 4-19: __vma_link_rb() begins` | 同号 `src`；下一页续 |

## PDF 物理页 272

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0272-01 | `Listing 4-19 continuation` | 同号 `src` |
| P0272-02 | `Listing 4-19: mm/mmap.c: __vma_link_rb()` | 同号 `src` |
| P0272-03 | `This performs an update of the VMA’s subtree gap` | 同号 `src` |
| P0272-04 | `We actually insert the node in the tree` | 同号 `src` |
| P0272-05 | `Finally we invoke vma_rb_insert()` | 同号 `src` |
| P0272-06 | `Coming back to __vma_link()` | 同号 `src` |
| P0272-07 | `Listing 4-20: __insert_vm_struct() code` | 同号 `src` |
| P0272-08 | `Listing 4-20: mm/mmap.c: __insert_vm_struct()` | 同号 `src` |
| P0272-09 | `This simply invokes find_vma_links()` | 同号 `src` |
| P0272-10 | `Now examining vma_link()` | 同号 `src` |

## PDF 物理页 273

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0273-01 | `Listing 4-21: vma_link() code` | 同号 `src` |
| P0273-02 | `Listing 4-21: mm/mmap.c: vma_link()` | 同号 `src` |
| P0273-03 | `This similarly invokes __vma_link()` | 同号 `src` |
| P0273-04 | `Finally, validate_mm() is called` | 同号 `src` |
| P0273-05 | `Removal of VMAs is a little more involved` | 同号 `src` |
| P0273-06 | `Listing 4-22: __vma_unlink() code` | 同号 `src` |
| P0273-07 | `Listing 4-22: mm/mmap.c: __vma_unlink()` | 同号 `src` |
| P0273-08 | `This starts by erasing the red/black tree node` | 同号 `src` |

## PDF 物理页 274

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0274-01 | `Next, it releases the VMA from the linked list` | 同号 `src` |
| P0274-02 | `Listing 4-23: __vma_unlink_list() code` | 同号 `src` |
| P0274-03 | `Listing 4-23: mm/util.c: __vma_unlink_list()` | 同号 `src` |
| P0274-04 | `This performs the inverse of what __vma_link_list() does` | 同号 `src` |
| P0274-05 | `Finally, the VMA cache is invalidated` | 同号 `src` |
| P0274-06 | `4.4.5 VMA traversal` | 同号 `src` |
| P0274-07 | `Traversing the linked list is straightforward` | 同号 `src` |
| P0274-08 | `Finding VMAs by address however is more involved` | 同号 `src` |
| P0274-09 | `Listing 4-24: find_vma() begins` | 同号 `src`；下一页续 |

## PDF 物理页 275

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0275-01 | `Listing 4-24 find_vma() continuation` | 同号 `src` |
| P0275-02 | `Listing 4-24: mm/mmap.c: find_vma()` | 同号 `src` |
| P0275-03 | `As discussed above, VMAs are maintained in a tree` | 同号 `src` |
| P0275-04 | `This necessitates an additional check` | 同号 `src` |
| P0275-05 | `Returning a VMA this way allows` | 同号 `src` |
| P0275-06 | `This function requires that a read lock` | 同号 `src` |
| P0275-07 | `The first stage is to checking the VMA cache` | 同号 `src` |
| P0275-08 | `If no VMA cache entry exists` | 同号 `src` |
| P0275-09 | `When examining nodes which have an vm_end` | 同号 `src` |
| P0275-10 | `When we are done, we update the VMA cache` | 同号 `src` |

## PDF 物理页 276

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0276-01 | `4.4.5.1 VMA cache` | 同号 `src` |
| P0276-02 | `The VMA cache is simply a hash` | 同号 `src` |
| P0276-03 | `It is kept in sync with updated VMA mappings` | 同号 `src` |
| P0276-04 | `The key data structure used in the VMA cache` | 同号 `src` |
| P0276-05 | `Listing 4-25: struct vmacache code` | 同号 `src` |
| P0276-06 | `Listing 4-25: include/linux/mm_types_task.h` | 同号 `src` |
| P0276-07 | `This maintains a very simple hash` | 同号 `src` |
| P0276-08 | `The hash used in the lookup is determined` | 同号 `src` |
| P0276-09 | `Listing 4-26: VMACACHE_HASH() code` | 同号 `src` |
| P0276-10 | `Listing 4-26: mm/vmacache.c` | 同号 `src` |
| P0276-11 | `This simply shifts by the VMACACHE_SHIFT value` | 同号 `src` |
| P0276-12 | `The lookup of VMA cache entries` | 同号 `src` |
| P0276-13 | `Listing 4-27 vmacache_find() begins` | 同号 `src` |

P0276-03 原文称序列号相同（`does match`）时缓存失效，与 P0277-05 清单 4-28 的“序列号不同时冲刷”条件矛盾；译文按原文保留“匹配”，不擅改为“不匹配”。

## PDF 物理页 277

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0277-01 | `Listing 4-27 vmacache_find() continuation` | 同号 `src` |
| P0277-02 | `Listing 4-27: mm/vmacache.c: vmacache_find()` | 同号 `src` |
| P0277-03 | `We first determine whether the cache is valid` | 同号 `src` |
| P0277-04 | `We examine vmacache_valid()` | 同号 `src` |
| P0277-05 | `Listing 4-28 vmacache_valid() code` | 同号 `src` |
| P0277-06 | `Listing 4-28: mm/vmacache.c` | 同号 `src` |
| P0277-07 | `This first checks if the VMA belongs` | 同号 `src`；下一页续 |

## PDF 物理页 278

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0278-01 | `sure that the sequence numbers` | 同号 `src` |
| P0278-02 | `Finally, updates made to the VMA cache` | 同号 `src` |
| P0278-03 | `Listing 4-29 vmacache_update() code` | 同号 `src` |
| P0278-04 | `Listing 4-29: mm/vmacache.c` | 同号 `src` |
| P0278-05 | `4.5 An introduction to the page cache` | 同号 `src` |
| P0278-06 | `Within the kernel, all files` | 同号 `src` |
| P0278-07 | `Typically all file are mediated by this cache` | 同号 `src` |
| P0278-08 | `Each of the objects present in the page cache` | 同号 `src` |
| P0278-09 | `Listing 4-30 address_space begins` | 同号 `src`；下一页续 |

## PDF 物理页 279

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0279-01 | `Listing 4-30 address_space continuation` | 同号 `src` |
| P0279-02 | `Listing 4-30: include/linux/fs.h` | 同号 `src` |
| P0279-03 | `Examining each field:` | 同号 `src` |
| P0279-04 | `host – If this object refers to a file` | 同号 `src` |
| P0279-05 | `i_pages – An eXtensible array` | 同号 `src` |
| P0279-06 | `invalidate_lock – A read/write semaphore` | 同号 `src` |
| P0279-07 | `gfp_mask – The GFP mask` | 同号 `src`；下一页续 |
| P0279-08 | `An inode is a data structure` | 同号 `src` |
| P0279-09 | `The eXtensible array is an efficient data structure` | 同号 `src` |

## PDF 物理页 280

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0280-01 | `page cache entry. Typically accessed via mapping_gfp_mask()` | 同号 `src` |
| P0280-02 | `i_mmap_writable – An atomic count` | 同号 `src` |
| P0280-03 | `i_mmap – The root of a red/black interval tree` | 同号 `src` |
| P0280-04 | `i_mmap_rwsem – A read/write semaphore` | 同号 `src` |
| P0280-05 | `nrpages – The number of pages` | 同号 `src` |
| P0280-06 | `writeback_index – Specifies the page offset` | 同号 `src` |

## PDF 物理页 281

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0281-01 | `a_ops – A struct address_space_operations object` | 同号 `src` |
| P0281-02 | `flags – A bitmap of flags` | 同号 `src` |
| P0281-03 | `wb_err – The last writeback error` | 同号 `src` |
| P0281-04 | `private_lock – A spinlock` | 同号 `src` |
| P0281-05 | `private_list – A list head` | 同号 `src` |
| P0281-06 | `private_data – A void pointer` | 同号 `src` |
| P0281-07 | `This object acts as an intermediary` | 同号 `src` |
| P0281-08 | `The underlying page cache folios` | 同号 `src` |
| P0281-09 | `Private mappings of file-backed memory` | 同号 `src` |
| P0281-10 | `If a VMA is backed by a file` | 同号 `src` |
| P0281-11 | `The object referenced by a VMA’s vm_file field` | 同号 `src` |
| P0281-12 | `A file in the linux virtual file system` | 同号 `src` |
| P0281-13 | `Since a file-backed VMA will have explicitly` | 同号 `src` |

## PDF 物理页 282

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0282-01 | `The more interesting operations involving the page cache` | 同号 `src` |
| P0282-02 | `This performs the actual ‘faulting in’ of files` | 同号 `src` |
| P0282-03 | `An interesting aspect of the page cache` | 同号 `src` |
| P0282-04 | `It is also useful to keep page cache entries` | 同号 `src` |
| P0282-05 | `Therefore the kernel very much favours caching` | 同号 `src` |
| P0282-06 | `The freeing of the memory is controlled by reclaim` | 同号 `src` |
| P0282-07 | `The address space object is allocated` | 同号 `src` |
| P0282-08 | `The address space, including its a_ops` | 同号 `src` |
| P0282-09 | `This has been a whistle-stop tour` | 同号 `src` |
| P0282-10 | `4.6 Per-process memory management statistical counters` | 同号 `src` |
| P0282-11 | `Memory management statistics are vitally important` | 同号 `src` |
| P0282-12 | `The key per-process memory management counters are` | 同号 `src` |
| P0282-13 | `MM_FILEPAGES` | 同号 `src` |
| P0282-14 | `MM_ANONPAGES` | 同号 `src` |

## PDF 物理页 283

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0283-01 | `MM_SWAPENTS` | 同号 `src` |
| P0283-02 | `MM_SHMEMPAGES` | 同号 `src` |
| P0283-03 | `There are NR_MM_COUNTERS of these values` | 同号 `src` |
| P0283-04 | `The values themselves are stored in two places` | 同号 `src` |
| P0283-05 | `Why are there two different locations?` | 同号 `src` |
| P0283-06 | `In linux, each individual thread` | 同号 `src` |
| P0283-07 | `In order to avoid heavy lock contention` | 同号 `src` |
| P0283-08 | `We examine the struct task_rss_stat type` | 同号 `src` |
| P0283-09 | `Listing 4-31 task_rss_stat code` | 同号 `src` |
| P0283-10 | `Listing 4-31: include/linux/mm_types_task.h` | 同号 `src` |
| P0283-11 | `The counters are simply stored in the count array` | 同号 `src` |
| P0283-12 | `Listing 4-32 mm_rss_stat code` | 同号 `src` |
| P0283-13 | `Listing 4-32: include/linux/mm_types_task.h` | 同号 `src` |
| P0283-14 | `Here an atomic counter is maintained` | 同号 `src` |
| P0283-15 | `The counters are incremented and decremented` | 同号 `src` |
| P0283-16 | `Listing 4-33 add_mm_counter_fast() begins` | 同号 `src`；下一页续 |

## PDF 物理页 284

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0284-01 | `Listing 4-33 add_mm_counter_fast() continuation` | 同号 `src` |
| P0284-02 | `Listing 4-33: mm/memory.c` | 同号 `src` |
| P0284-03 | `Note that, should the memory access` | 同号 `src` |
| P0284-04 | `The function which checks whether the per-thread values` | 同号 `src` |
| P0284-05 | `This only occurs if the SPLIT_RSS_COUNTING directive` | 同号 `src` |
| P0284-06 | `Examining check_sync_rss_stat()` | 同号 `src` |
| P0284-07 | `Listing 4-34 check_sync_rss_stat() code` | 同号 `src` |
| P0284-08 | `Listing 4-34: mm/memory.c` | 同号 `src` |
| P0284-09 | `This simply increments the current task’s` | 同号 `src` |
| P0284-10 | `Listing 4-35 sync_mm_rss() code` | 同号 `src` |

## PDF 物理页 285

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0285-01 | `Listing 4-35: mm/memory.c: sync_mm_rss()` | 同号 `src` |
| P0285-02 | `This simply iterates through the MM counters` | 同号 `src` |
| P0285-03 | `These counters are used to output memory usage statistics` | 同号 `src` |
| P0285-04 | `Therefore, for processes with a great many threads` | 同号 `src` |
| P0285-05 | `The inaccuracy of these values has been improved since kernel 6.2` | 同号 `src` |
