# 第五章原文单元对应表

本表编号对应 `refined/05-memory-mapping.md` 的 `src` 注释。英文以 PDF 物理页为依据，`work/pages/` 仅辅助提取。清单代码和命令输出在译文中照原页复制。

## PDF 物理页 286

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0286-01 | `5` | 第五章标题 |
| P0286-02 | `MEMORY MAPPING` | 第五章标题 |
| P0286-03 | `As explored in Chapter 3 on Virtual Memory, a key capacity` | 同号 `src` |
| P0286-04 | `Examining the layout of a process in memory as shown in Figure 5-1.` | 同号 `src` |

## PDF 物理页 287

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0287-01 | Figure 5-1 diagram: `Stack`, `Program break`, `Heap`, `.bss`, `.data`, `.rodata`, `.text`, `Virtual address` | 同号 `src`；原页快照保留布局 |
| P0287-02 | `Figure 5-1: Simplified ELF image layout in memory` | 同号 `src` |
| P0287-03 | `There are two principle means by which a process such as this allocates memory` | 同号 `src`；`principle` 疑似 `principal` 笔误 |
| P0287-04 | `The code of the process is stored in the .text segment` | 同号 `src` |
| P0287-05 | `Any non-trivial program requires dynamically allocated memory` | 同号 `src` |
| P0287-06 | `However, if memory is required that is too large for the stack` | 同号 `src` |
| P0287-07 | `The two main functions that a programmer will be familiar with` | 同号 `src` |
| P0287-08 | `5.0.1 Program break` | 同号 `src` |
| P0287-09 | `The classic means of expanding the dynamic memory used by a process` | 同号 `src` |
| P0287-10 | `The malloc() allocator expands and shrinks this region` | 同号 `src` |
| P0287-11 | `*. Although it may manipulated at runtime via Variable Length Arrays` | 同号 `src`；原句缺少 `be` |

## PDF 物理页 288

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0288-01 | `The program break is typically manipulated by the standard C library function sbrk()` | 同号 `src` |
| P0288-02 | `Underlying both functions is the brk() system call` | 同号 `src` |
| P0288-03 | Listing 5-1, lines 153–201 | 同号 `src`；清单跨至物理页 290 |

## PDF 物理页 289

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0289-01 | Listing 5-1, lines 202–247 | 同号 `src`；续 P0288-03 |

## PDF 物理页 290

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0290-01 | Listing 5-1, line 248 | 同号 `src`；清单结束 |
| P0290-02 | `Listing 5-1: mm/mmap.c: syscall: brk()` | 同号 `src` |
| P0290-03 | `We acquire a write lock from the struct mm_struct->mmap_lock semaphore` | 同号 `src` |
| P0290-04 | `We then perform a series of sanity checks` | 同号 `src` |
| P0290-05 | `We page align the existing and candidate page break values` | 同号 `src` |
| P0290-06 | `If the caller is attempting to shrink the program break` | 同号 `src` |
| P0290-07 | `Otherwise, we invoke the key VMA function find_vma()` | 同号 `src` |
| P0290-08 | `Finally we perform the actual program break adjustment` | 同号 `src` |
| P0290-09 | `After a successful program break adjustment has been performed` | 同号 `src`；`except if mlockall()` 与清单 5-1 的 `populate` 条件疑似相反，照录待复核 |
| P0290-10 | `The core function which does the heavy lifting` | 同号 `src` |
| P0290-11 | Listing 5-2, lines 2968–2981 | 同号 `src`；清单跨至物理页 292 |

## PDF 物理页 291

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0291-01 | Listing 5-2, lines 2982–3028 | 同号 `src`；续 P0290-11 |

## PDF 物理页 292

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0292-01 | Listing 5-2, lines 3029–3039 | 同号 `src`；清单结束 |
| P0292-02 | `Listing 5-2: mm/mmap.c: do_brk_flags()` | 同号 `src` |
| P0292-03 | `In order to avoid duplication we’ll examine the logic here` | 同号 `src` |
| P0292-04 | `We start with a check – if the flags argument is set` | 同号 `src`；原文 `zero to 0` 疑似冗词 |
| P0292-05 | `The flags are then defaulted to the default flags specified` | 同号 `src` |
| P0292-06 | `For x86-64 this is aliased to VM_DATA_FLAGS_TSK_EXEC` | 同号 `src` |
| P0292-07 | `We then perform the following steps:` | 同号 `src` |
| P0292-08 | `Confirm that the memory we wish to expand the page break into is valid` | 同号 `src` |
| P0292-09 | `Check that we don’t exceed the RLIMIT_MEMLOCK limit` | 同号 `src`；提取器误置代码围栏，PDF 为列表项 |
| P0292-10 | `Unmap all existing mappings in the range via munmap_vma_range()` | 同号 `src` |
| P0292-11 | `Check we are permitted to expand our vm space` | 同号 `src` |
| P0292-12 | `Check that the total map count set by the vm.max_map_count` | 同号 `src` |

## PDF 物理页 293

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0293-01 | `Check to ensure we have sufficient memory` | 同号 `src` |
| P0293-02 | `Attempt to simply expand a preceding or following VMA` | 同号 `src` |
| P0293-03 | `If this is not possible, we allocate a new VMA` | 同号 `src` |
| P0293-04 | `Whether merged or not, we update mmap statistics` | 同号 `src` |
| P0293-05 | `Note that we will examine some of these invoked functions` | 同号 `src` |
| P0293-06 | `It’s important to note that both brk() and sbrk()` | 同号 `src` |
| P0293-07 | `In fact, if you try to use these functions yourself` | 同号 `src` |
| P0293-08 | `In the vast majority of cases a user need not concern themselves` | 同号 `src` |
| P0293-09 | `5.0.2 mmap()` | 同号 `src` |
| P0293-10 | `mmap() is arguably the key interface between userland and the kernel` | 同号 `src`；原文指称清单 5.0.2，照录 |
| P0293-11 | `void *mmap(void *addr, size_t length, int prot, int flags,` | 同号 `src`；声明逐字保留 |
| P0293-12 | `The function maps memory into the virtual address space` | 同号 `src` |
| P0293-13 | `Examining each of the parameters:` | 同号 `src` |
| P0293-14 | `addr – This is either NULL if the returned address is of no importance` | 同号 `src`；续 P0294-01 |

## PDF 物理页 294

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0294-01 | `All memory mapped by the kernel will be page-aligned` | 同号 `src`；续 P0293-14 |
| P0294-02 | `length – The size of the memory to be mapped` | 同号 `src` |
| P0294-03 | `prot – This determines how the memory is intended to be accessed` | 同号 `src` |
| P0294-04 | `flags – These determine the characteristics of the allocation` | 同号 `src` |
| P0294-05 | `fd – If the mapping is anonymous` | 同号 `src` |
| P0294-06 | `offset – This is only meaningful if a file is being mapped` | 同号 `src` |
| P0294-07 | `5.0.3 mmap map flags` | 同号 `src` |
| P0294-08 | `Flags which alter mapping behaviour are passed in the flags field` | 同号 `src` |
| P0294-09 | `These are either referenced directly in the kernel` | 同号 `src` |
| P0294-10 | Listing 5-3, lines 146–151 | 同号 `src`；下一页续 |
| P0294-11 | `*. While it might seem somewhat pointless, PROT_NONE can be be useful` | 同号 `src` |

## PDF 物理页 295

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0295-01 | Listing 5-3, lines 152–156 | 同号 `src`；清单结束 |
| P0295-02 | `Listing 5-3: include/linux/mman.h: calc_vm_flag_bits()` | 同号 `src` |
| P0295-03 | `Examining each of the possible flags` | 同号 `src` |
| P0295-04 | `MAP_PRIVATE – Mutually exclusive with MAP_SHARED` | 同号 `src` |
| P0295-05 | `MAP_SHARED – Indicates that more than one process` | 同号 `src` |
| P0295-06 | `MAP_SHARED_VALIDATE – The MAP_SHARED flag` | 同号 `src` |
| P0295-07 | `MAP_ANON/MAP_ANONYMOUS – Indicates that the underlying mapping` | 同号 `src` |
| P0295-08 | `MAP_POPULATE – Fault in the mapped memory immediately` | 同号 `src`；续 P0296-01 |

## PDF 物理页 296

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0296-01 | `therefore it is possible that memory mapped this way` | 同号 `src`；续 P0295-08 |
| P0296-02 | `MAP_FIXED – Indicates that the addr parameter is not a hint` | 同号 `src` |
| P0296-03 | `MAP_FIXED_NOREPLACE – This is equivalent to the MAP_FIXED flag` | 同号 `src` |
| P0296-04 | `MAP_GROWSDOWN – Indicates that this mapping is a stack` | 同号 `src` |
| P0296-05 | `MAP_LOCKED – Indicates that all memory faulted in` | 同号 `src`；续 P0297-01 |
| P0296-06 | `*. For architectures which grow program stacks upwards` | 同号 `src` |

## PDF 物理页 297

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0297-01 | `faulting in memory this does not guarantee` | 同号 `src`；续 P0296-05 |
| P0297-02 | `MAP_NORESERVE – Indicates that no swap space should be reserved` | 同号 `src` |
| P0297-03 | `The containing VMA will have the VM_NORESERVE flag set` | 同号 `src` |
| P0297-04 | `Otherwise, the containing VMA is determined to be non-accountable` | 同号 `src` |
| P0297-05 | `As a result, when mapping non-stack memory in OVERCOMMIT_GUESS` | 同号 `src` |
| P0297-06 | `This is true of OVERCOMMIT_ALWAYS` | 同号 `src` |
| P0297-07 | `As a result, for overcommit modes other than OVERCOMMIT_NEVER` | 同号 `src` |
| P0297-08 | `Only writable, private mappings are accountable` | 同号 `src` |
| P0297-09 | `MAP_SYNC – This is only meaningful for shared mappings` | 同号 `src` |
| P0297-10 | `MAP_UNINITIALIZED – Anonymous pages mapped by mmap()` | 同号 `src`；原文随后写 `MMAP_UNINITIALIZED`，照录待复核 |
| P0297-11 | `*. Except for hugetlb but this is out of scope` | 同号 `src` |

## PDF 物理页 298

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0298-01 | `MAP_32BIT – Only implemented for the x86 architecture` | 同号 `src` |
| P0298-02 | `MAP_HUGETLB, MAP_HUGE_2MB, MAP_HUGE_1GB` | 同号 `src` |
| P0298-03 | `MAP_NONBLOCK – A legacy flag` | 同号 `src` |
| P0298-04 | `MAP_STACK – Does nothing` | 同号 `src` |
| P0298-05 | `MAP_FILE – Deprecated and ignored` | 同号 `src` |
| P0298-06 | `MAP_DENYWRITE – Deprecated and ignored` | 同号 `src` |
| P0298-07 | `MAP_EXECUTABLE – Deprecated and ignored` | 同号 `src` |
| P0298-08 | `5.0.4 mmap kernel implementation` | 同号 `src` |
| P0298-09 | `The mmap() system call implementation is architecture-specific` | 同号 `src` |
| P0298-10 | Listing 5-4, lines 86–94 | 同号 `src` |
| P0298-11 | `Listing 5-4: arch/x86/kernel/sys_x86_64.c: syscall:mmap()` | 同号 `src` |
| P0298-12 | `This invokes ksys_mmap_pgoff()` | 同号 `src` |
| P0298-13 | Listing 5-5, lines 1548–1549 | 同号 `src`；下一页续 |
| P0298-14 | `*. This is utilised by the mmap2() system call` | 同号 `src` |

## PDF 物理页 299

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0299-01 | Listing 5-5, lines 1550–1591 | 同号 `src`；清单结束 |
| P0299-02 | `Listing 5-5: mm/mmap.c: ksys_mmap_pgoff()` | 同号 `src` |
| P0299-03 | `This is essentially pass-through to vm_mmap_pgoff()` | 同号 `src` |
| P0299-04 | Listing 5-6, lines 539–560 | 同号 `src` |

## PDF 物理页 300

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0300-01 | `Listing 5-6: mm/util.c: vm_mmap_pgoff()` | 同号 `src`；提取器误置代码围栏 |
| P0300-02 | `This starts by invoking security_mmap_file()` | 同号 `src` |
| P0300-03 | `The function finishes by populating` | 同号 `src` |
| P0300-04 | `We examine the key do_mmap() function starting in Listing 5-7.` | 同号 `src`；提取器误标为标题 |
| P0300-05 | Listing 5-7, lines 1366–1395 | 同号 `src` |
| P0300-06 | `Listing 5-7: mm/mmap.c: do_mmap() parameter filtering` | 同号 `src` |
| P0300-07 | `We start with some simple initialisation and filtering of parameters` | 同号 `src` |

## PDF 物理页 301

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0301-01 | `Finally, we ensure MAP_FIXED is always set` | 同号 `src` |
| P0301-02 | `We examine the next part of the function in Listing 5-8.` | 同号 `src`；提取器误标为标题 |
| P0301-03 | Listing 5-8, lines 1397–1443 | 同号 `src` |
| P0301-04 | `Listing 5-8: mm/mmap.c: do_mmap() initial checks and setup` | 同号 `src` |

## PDF 物理页 302

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0302-01 | `We start by ensuring that any specified hint address` | 同号 `src` |
| P0302-02 | Listing 5-9, lines 1304–1315 | 同号 `src` |
| P0302-03 | `Listing 5-9: mm/mmap.c: round_hint_to_min()` | 同号 `src` |
| P0302-04 | `We then ensure that both the len and pgoff parameters` | 同号 `src` |
| P0302-05 | `Next, we test to see if the struct mm_struct->map_count` | 同号 `src` |
| P0302-06 | `Where precisely this mapping will be situated in virtual memory` | 同号 `src` |
| P0302-07 | `If MAP_FIXED_NOREPLACE is specified` | 同号 `src` |
| P0302-08 | `VMA flags always default to VM_MAYREAD` | 同号 `src` |
| P0302-09 | `We then apply two mlock()-specific checks` | 同号 `src` |
| P0302-10 | `*. Capabilities are a fine-grained means` | 同号 `src` |

## PDF 物理页 303

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0303-01 | `Once these checks are complete, we go ahead and check the flags field` | 同号 `src` |
| P0303-02 | Listing 5-10, lines 1445–1485 | 同号 `src`；下一页续 |

## PDF 物理页 304

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0304-01 | Listing 5-10, lines 1486–1503 | 同号 `src`；清单结束 |
| P0304-02 | `Listing 5-10: mm/mmap.c: do_mmap() file-backed flag checks` | 同号 `src` |
| P0304-03 | `We start by checking the size of the mapped file` | 同号 `src`；提取器误标标题 |
| P0304-04 | Listing 5-11, lines 1353–1364 | 同号 `src` |
| P0304-05 | `Listing 5-11: mm/mmap.c: file_mmap_ok()` | 同号 `src` |
| P0304-06 | `This checks that the length of the mapping` | 同号 `src` |
| P0304-07 | `The maximum size is determined by file_mmap_size_max()` | 同号 `src` |

## PDF 物理页 305

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0305-01 | `After this check is performed, we establish a mask` | 同号 `src` |
| P0305-02 | `The LEGACY_MAP_MASK consists of the key mapping flags` | 同号 `src`；提取器误置代码围栏，PDF 为正文 |
| P0305-03 | `The type of mapping is masked by MAP_TYPE` | 同号 `src` |
| P0305-04 | `MAP_SHARED – For legacy reasons` | 同号 `src`；原文举例 `MAP_SHARED` 疑似笔误，照录 |
| P0305-05 | `MAP_SHARED_VALIDATE – Having already established` | 同号 `src` |
| P0305-06 | `MAP_PRIVATE – If the file is not opened in read mode` | 同号 `src`；续 P0306-01 |

## PDF 物理页 306

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0306-01 | `Finally, if this memory would be mapped as a stack` | 同号 `src`；续 P0305-06 |
| P0306-02 | `Having examined the file-backed logic` | 同号 `src` |
| P0306-03 | Listing 5-12, lines 1504–1524 | 同号 `src` |
| P0306-04 | `Listing 5-12: mm/mmap.c: do_mmap() anonymous flag checks` | 同号 `src` |
| P0306-05 | `If the mapping is shared, then we check` | 同号 `src` |
| P0306-06 | `We additionally set VM_SHARED and VM_MAYSHARE` | 同号 `src` |
| P0306-07 | `If the mapping is private, then importantly` | 同号 `src` |
| P0306-08 | `Finally, if neither MAP_SHARED or MAP_PRIVATE are specified` | 同号 `src` |
| P0306-09 | `Examining the final part of do_mmap() in Listing 5-13.` | 同号 `src` |
| P0306-10 | `*. Some architectures may specify the VM_GROWSUP flag` | 同号 `src` |

## PDF 物理页 307

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0307-01 | Listing 5-13, lines 1526–1546 | 同号 `src` |
| P0307-02 | `Listing 5-13: mm/mmap.c: do_mmap() shared mapping logic` | 同号 `src`；标题照录 |
| P0307-03 | `We start by handling the MAP_NORESERVE case` | 同号 `src` |
| P0307-04 | `Finally, with all flags set and checks performed` | 同号 `src` |
| P0307-05 | `If this succeeds, MAP_POPULATE semantics are checked` | 同号 `src`；锁定区域的填充描述与清单条件疑似不一致，待复核 |
| P0307-06 | `We start examining mmap_region() in Listing 5-14.` | 同号 `src`；提取器误标标题 |
| P0307-07 | Listing 5-14, lines 1681–1693 | 同号 `src`；下一页续 |

## PDF 物理页 308

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0308-01 | Listing 5-14 continuation, lines 1694–1725 | 同号 `src`；清单结束 |
| P0308-02 | `Listing 5-14: mm/mmap.c: mmap_region() initialisation and early exit` | 同号 `src` |
| P0308-03 | `We start by checking the address space limit via may_expand_vm()` | 同号 `src` |
| P0308-04 | `Note that any overlap of VMAs within the mapped range` | 同号 `src` |

## PDF 物理页 309

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0309-01 | `See section 5.0.6 below for a detailed examination` | 同号 `src`；提取器误标标题 |
| P0309-02 | `Finally, if we can simply merge the candidate new VMA` | 同号 `src` |
| P0309-03 | `We examine the code which allocates and initialises a new VMA` | 同号 `src`；提取器误标标题 |
| P0309-04 | Listing 5-15 code, from comment `Determine the object` through `addr = vma->vm_start` | 同号 `src`；按 PDF 原图修复辅助提取的缩进和折行，下一页续 |

## PDF 物理页 310

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0310-01 | Listing 5-15 code, from `If vm_flags changed` through `vma_link()` | 同号 `src`；按 PDF 原图修复辅助提取的缩进和折行，清单结束 |
| P0310-02 | `Listing 5-15: mm/mmap.c: mmap_region() VMA allocation and initialisation` | 同号 `src` |
| P0310-03 | `We allocate and initialise a new VMA via vm_area_alloc()` | 同号 `src` |

## PDF 物理页 311

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0311-01 | `The protection flags applicable to the VMA are determined` | 同号 `src` |
| P0311-02 | `As usual, the file-backed mapping case is more complicated` | 同号 `src` |
| P0311-03 | `Next, we increment the reference count on the struct file` | 同号 `src` |
| P0311-04 | `We assert that we don’t have buggy drivers` | 同号 `src` |
| P0311-05 | `Skipping the anonymous shared case for now` | 同号 `src` |
| P0311-06 | `In the case of a shared anonymous mapping` | 同号 `src` |
| P0311-07 | Listing 5-16, lines 4222–4240 | 同号 `src`；下一页续 |

## PDF 物理页 312

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0312-01 | Listing 5-16, lines 4241–4247 | 同号 `src`；清单结束 |
| P0312-02 | `Listing 5-16: mm/shmem.c: shmem_zero_setup()` | 同号 `src` |
| P0312-03 | `This establishes a copy of /dev/zero of the designated size` | 同号 `src` |
| P0312-04 | `Once this setup is established for each of the file-backed` | 同号 `src` |
| P0312-05 | `We then link this newly allocated and now set up VMA` | 同号 `src` |
| P0312-06 | `Finally, let’s examine mmap_region()’s error handling` | 同号 `src` |
| P0312-07 | Listing 5-17, lines 1806–1834 begins | 同号 `src`；下一页续 |
| P0312-08 | `*. Note that ‘shmem’ implements the RAM-based file systems` | 同号 `src`；提取器误标标题 |

## PDF 物理页 313

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0313-01 | Listing 5-17, lines 1835–1861 | 同号 `src`；清单结束 |
| P0313-02 | `Listing 5-17: mm/mmap.c: mmap_region() error handling and shared logic` | 同号 `src` |
| P0313-03 | `Each of the error handling cases effectively undo existing actions` | 同号 `src` |
| P0313-04 | `We start by updating statistics via vm_stat_account()` | 同号 `src` |
| P0313-05 | `If the locked mapping is permitted` | 同号 `src`；提取器误标标题 |
| P0313-06 | `We always set the soft-dirty VMA flag VM_SOFTDIRTY` | 同号 `src` |
| P0313-07 | `Finally, the struct vm_area_struct->vm_page_prot field` | 同号 `src` |
| P0313-08 | Listing 5-18, line 89 | 同号 `src`；下一页续 |

## PDF 物理页 314

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0314-01 | Listing 5-18, lines 90–102 | 同号 `src`；清单结束 |
| P0314-02 | `Listing 5-18: mm/mmap.c: vma_set_page_prot()` | 同号 `src` |
| P0314-03 | `This establishes page protection flags as determined by vm_pgprot_modify()` | 同号 `src` |
| P0314-04 | `This is vital, as the majority of physically-backed file systems` | 同号 `src` |
| P0314-05 | `Examining vma_wants_writenotify() as shown in Listing 5-19.` | 同号 `src`；提取器误标标题 |
| P0314-06 | Listing 5-19, lines 1624–1641 | 同号 `src`；下一页续 |

## PDF 物理页 315

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0315-01 | Listing 5-19, lines 1642–1663 | 同号 `src`；清单结束 |
| P0315-02 | `Listing 5-19: mm/mmap.c: vma_wants_writenotify()` | 同号 `src` |
| P0315-03 | `Write notify is only applicable to write-shared mappings` | 同号 `src` |
| P0315-04 | `The rest of the function deals with various edge cases` | 同号 `src` |
| P0315-05 | `If the mapping is special` | 同号 `src` |
| P0315-06 | `Finally, if the mapping is file-backed` | 同号 `src` |
| P0315-07 | `5.0.5 Choosing where to map` | 同号 `src` |
| P0315-08 | `In order to determine which unmapped area` | 同号 `src` |

## PDF 物理页 316

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0316-01 | Listing 5-20, lines 2208–2248 | 同号 `src` |
| P0316-02 | `Listing 5-20: mm/mmap.c: get_unmapped_area()` | 同号 `src` |
| P0316-03 | `This function either returns a virtual address` | 同号 `src`；跨页续 P0317-01，提取器误标标题 |

## PDF 物理页 317

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0317-01 | `be provided), of size len bytes` | 同号 `src`；续 P0316-03 |
| P0317-02 | `An architecture-specific check is performed via arch_mmap_check()` | 同号 `src` |
| P0317-03 | `If file-backed and the struct file->f_op` | 同号 `src` |
| P0317-04 | `If not file-backed, but MAP_SHARED is specified` | 同号 `src` |
| P0317-05 | `Otherwise, the general unmapped area handler is invoked` | 同号 `src` |
| P0317-06 | `The general unmapped area handler is determined early` | 同号 `src` |
| P0317-07 | `Examining mmap_is_legacy() as shown in Listing 5-21.` | 同号 `src` |
| P0317-08 | Listing 5-21, lines 62–68 | 同号 `src` |
| P0317-09 | `Listing 5-21: arch/x86/mm/mmap.c: mmap_is_legacy()` | 同号 `src` |
| P0317-10 | `This will result in a legacy mmap` | 同号 `src` |
| P0317-11 | `Examining the general unmapped area handler used for all but legacy cases` | 同号 `src` |
| P0317-12 | Listing 5-22, lines 160–162 | 同号 `src`；下一页续 |
| P0317-13 | `*. shmem is the filesystem which underlies tmpfs and ramfs.` | 同号 `src` |

## PDF 物理页 318

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0318-01 | Listing 5-22, lines 163–209 | 同号 `src`；下一页续 |

## PDF 物理页 319

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0319-01 | Listing 5-22, lines 210–228 | 同号 `src`；清单结束 |
| P0319-02 | `Listing 5-22: x86-64-specific arch/x86/kernel/sys_x86_64.c` | 同号 `src` |
| P0319-03 | `We start by performing a basic sanity check` | 同号 `src` |
| P0319-04 | `If the user has specified MAP_FIXED` | 同号 `src` |
| P0319-05 | `We then handle the case of a hint being provided` | 同号 `src` |
| P0319-06 | `Next, mmap_address_hint_valid() is called` | 同号 `src` |
| P0319-07 | `Finally, we check to see if the hint would overlap a VMA` | 同号 `src` |
| P0319-08 | `Ultimately, we specify a valid range` | 同号 `src` |
| P0319-09 | `This mmap_base parameter is determined by arch_pick_mmap_layout()` | 同号 `src`；续 P0320-01 |

## PDF 物理页 320

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0320-01 | `arch_pick_mmap_base() function is called` | 同号 `src`；续 P0319-09 |
| P0320-02 | Listing 5-23, lines 82–106 | 同号 `src` |
| P0320-03 | `Listing 5-23: arch/x86/mm/mmap.c: x86-64 mmap_base()` | 同号 `src` |
| P0320-04 | `This establishes a gap below the top of the maximum virtual address` | 同号 `src` |
| P0320-05 | `This is always clamped between 128 MiB and 5/6` | 同号 `src`；PDF 为分数 5/6，提取器拆散 |
| P0320-06 | `This base value is supplemented by a random value` | 同号 `src` |
| P0320-07 | `The final result is determined to be the combination` | 同号 `src` |

## PDF 物理页 321

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0321-01 | `With this value set, an struct vm_unmapped_area_info object` | 同号 `src` |
| P0321-02 | Listing 5-24, lines 1966–2011 | 同号 `src`；跨页续 |

## PDF 物理页 322

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0322-01 | Listing 5-24, lines 2012–2057 | 同号 `src`；下一页续 |

## PDF 物理页 323

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0323-01 | Listing 5-24, lines 2060–2063 | 同号 `src`；清单结束 |
| P0323-02 | `Listing 5-24: mm/mmap.c: unmapped_area_topdown()` | 同号 `src` |
| P0323-03 | `Firstly it’s worth examining the comment referenced by the code` | 同号 `src` |
| P0323-04 | Listing 5-25, lines 1865–1871 | 同号 `src` |
| P0323-05 | `Listing 5-25: mm/mmap.c: unmapped_area() comment` | 同号 `src` |
| P0323-06 | `So it’s important to remember that rather than looking for an address` | 同号 `src` |
| P0323-07 | `We therefore start by establishing high_limit` | 同号 `src` |
| P0323-08 | `We use the cached value struct mm_struct->highest_vm_end` | 同号 `src` |
| P0323-09 | `If this check fails` | 同号 `src` |
| P0323-10 | `We therefore have to traverse the tree` | 同号 `src` |
| P0323-11 | `Throughout the traversal, we maintain gap_start and gap_end` | 同号 `src` |
| P0323-12 | `We start by ensuring the root red/black tree node is valid` | 同号 `src` |
| P0323-13 | `As we are looking for the largest possible value` | 同号 `src`；跨页续 P0324-01 |

## PDF 物理页 324

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0324-01 | `at higher addresses) if there is sufficient subtree gap` | 同号 `src`；续 P0323-13 |
| P0324-02 | `If gap_end is below the lower limit` | 同号 `src` |
| P0324-03 | `Note that we are looking to place an entry before the highest node` | 同号 `src` |
| P0324-04 | `Otherwise, we must traverse any present left nodes` | 同号 `src` |
| P0324-05 | `If the current VMA under examination is a leaf node` | 同号 `src` |
| P0324-06 | `When we finally find a sufficient gap` | 同号 `src` |
| P0324-07 | `For the purposes of illustrating this process` | 同号 `src` |
| P0324-08 | Figure 5-2 tree, nodes numbered 1–9 and traversal arrows | 同号 `src`；原页快照保留树边和虚线箭头 |
| P0324-09 | `Figure 5-2: VMA tree gap traversal example` | 同号 `src` |
| P0324-10 | `As you can see, the algorithm implemented` | 同号 `src` |

## PDF 物理页 325

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0325-01 | `5.0.6 Unmapping memory` | 同号 `src` |
| P0325-02 | `Unmapping memory allocated by mmap() (or otherwise)` | 同号 `src` |
| P0325-03 | Listing 5-26, lines 2881–2885 | 同号 `src` |
| P0325-04 | `Listing 5-26: mm/mmap.c: munmap() system call` | 同号 `src` |
| P0325-05 | `This defers the unmapping operation to __vm_munmap()` | 同号 `src` |
| P0325-06 | Listing 5-27, lines 2850–2873 | 同号 `src` |
| P0325-07 | `Listing 5-27: mm/mmap.c: __vm_munmap()` | 同号 `src` |
| P0325-08 | `Examining __do_munmap() as shown in Listing 5-28.` | 同号 `src`；提取器误标标题 |
| P0325-09 | `*. The untagged_addr() invocation is only relevant` | 同号 `src` |

## PDF 物理页 326

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0326-01 | Listing 5-28, lines 2754–2798 | 同号 `src`；下一页续 |

## PDF 物理页 327

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0327-01 | Listing 5-28, lines 2799–2842 | 同号 `src`；清单结束 |
| P0327-02 | `Listing 5-28: mm/mmap.c: __do_munmap()` | 同号 `src` |
| P0327-03 | `We start by checking that the start value is both page-aligned` | 同号 `src` |
| P0327-04 | `Some architectures might hook the unmap operation` | 同号 `src`；提取器误标标题 |
| P0327-05 | `We identify the first struct vm_area_struct` | 同号 `src` |
| P0327-06 | `While we free memory in the range` | 同号 `src`；图 5-3 位于下一页 |

## PDF 物理页 328

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0328-01 | Figure 5-3 diagram, `start` and `start + len` boundaries | 同号 `src`；原页快照保留矩形布局 |
| P0328-02 | `Figure 5-3: munmap() VMA cases` | 同号 `src` |
| P0328-03 | `We deal with the overlapping VMAs using __split_vma()` | 同号 `src` |
| P0328-04 | `Now we have split any overlapping VMAs` | 同号 `src` |
| P0328-05 | `Finally, we perform TLB invalidation` | 同号 `src` |
| P0328-06 | `Examining detach_vmas_to_be_unmapped()` | 同号 `src`；提取器误置代码围栏 |
| P0328-07 | Listing 5-29, lines 2628–2650 | 同号 `src`；下一页续 |

## PDF 物理页 329

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0329-01 | Listing 5-29, lines 2651–2670 | 同号 `src`；清单结束 |
| P0329-02 | `Listing 5-29: mm/mmap.c: detach_vmas_to_be_unmapped()` | 同号 `src` |
| P0329-03 | `We start by determining the ‘insertion point’` | 同号 `src` |
| P0329-04 | `Next we start the process of detaching the VMAs` | 同号 `src` |
| P0329-05 | `We then loop through each VMA in the range` | 同号 `src` |
| P0329-06 | `When this is complete, we place the VMA` | 同号 `src` |
| P0329-07 | `Now we have in removed the VMAs` | 同号 `src` |
| P0329-08 | `Finally, we determine whether we can downgrade` | 同号 `src`；跨页续 P0330-01 |

## PDF 物理页 330

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0330-01 | `cause inadvertent accesses to TLB cache entries` | 同号 `src`；续 P0329-08，提取器误标标题 |
| P0330-02 | `Finally, examining remove_vma_list()` | 同号 `src`；提取器误标标题 |
| P0330-03 | Listing 5-30, lines 2583–2605 | 同号 `src` |
| P0330-04 | `Listing 5-30: mm/mmap.c: remove_vma_list()` | 同号 `src` |
| P0330-05 | `We start by updating the struct mm_struct->hiwater_vm` | 同号 `src` |
| P0330-06 | `Then, for each VMA to be removed` | 同号 `src` |
| P0330-07 | `Once each VMA is processed` | 同号 `src` |
| P0330-08 | `Examining remove_vma() as shown in Listing 5-31.` | 同号 `src`；提取器误标标题 |
| P0330-09 | Listing 5-31, lines 134–139 | 同号 `src`；下一页续 |

## PDF 物理页 331

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0331-01 | Listing 5-31, lines 140–149 | 同号 `src`；清单结束 |
| P0331-02 | `Listing 5-31: mm/mmap.c: remove_vma()` | 同号 `src` |
| P0331-03 | `If the VMA is file-backed and the file system` | 同号 `src` |
| P0331-04 | `5.1 VMA merge and split` | 同号 `src` |
| P0331-05 | `5.1.1 VMA merge` | 同号 `src` |
| P0331-06 | `Virtual regions of userland memory, represented by` | 同号 `src` |
| P0331-07 | `mm – The mm_struct associated with the process.` | 同号 `src` |
| P0331-08 | `prev – The VMA immediately preceding` | 同号 `src` |
| P0331-09 | `addr – The first address of either the VMA` | 同号 `src` |
| P0331-10 | `end – The exclusive upper bound` | 同号 `src` |
| P0331-11 | `vm_flags – The VMA flags` | 同号 `src` |
| P0331-12 | `There are eight possible cases in which a merge can occur` | 同号 `src` |
| P0331-13 | `New mapping, merge both` | 同号 `src` |
| P0331-14 | `*. There are further parameters` | 同号 `src` |

## PDF 物理页 332

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0332-01 | `New mapping, merge previous` | 同号 `src` |
| P0332-02 | `New mapping, merge next` | 同号 `src` |
| P0332-03 | `Adjust mapping, merge next, shrink previous` | 同号 `src` |
| P0332-04 | `Adjust mapping, merge previous, shrink current` | 同号 `src` |
| P0332-05 | `Adjust mapping, merge both` | 同号 `src` |
| P0332-06 | `Adjust mapping, merge previous` | 同号 `src` |
| P0332-07 | `Adjust mapping, merge next` | 同号 `src` |
| P0332-08 | `We visualise this in Figure 5-4.` | 同号 `src`；图位于下一页 |

## PDF 物理页 333

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0333-01 | Figure 5-4, eight numbered merge cases | 同号 `src`；原页快照保留灰色范围、箭头与虚线边界 |
| P0333-02 | `Figure 5-4: vma_merge() merge cases` | 同号 `src` |
| P0333-03 | `These cases are each explicitly referenced in the code` | 同号 `src` |
| P0333-04 | `VMA merging is performed by vma_merge()` | 同号 `src` |

## PDF 物理页 334

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0334-01 | `mmap_region() – When memory is first mapped` | 同号 `src` |
| P0334-02 | `do_brk_flags() – Similar to the mmap() case` | 同号 `src` |
| P0334-03 | `copy_vma() – Used by remap()` | 同号 `src` |
| P0334-04 | `mprotect_fixup() – Used by mprotect()` | 同号 `src` |
| P0334-05 | `madvise_update_vma() – Invoked by madvise()` | 同号 `src` |
| P0334-06 | `mlock_fixup() – When the mlock() system call` | 同号 `src` |
| P0334-07 | `mbind_range() – Part of what determines the attributes` | 同号 `src` |
| P0334-08 | `An important subtlety to note here for functions` | 同号 `src`；原文写 `va_start`，照录待复核 |
| P0334-09 | `Now we have examined each of the merge cases` | 同号 `src` |
| P0334-10 | Listing 5-32, lines 1122–1129 | 同号 `src`；跨页续 |

## PDF 物理页 335

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0335-01 | Listing 5-32, lines 1130–1175 | 同号 `src`；下一页续 |

## PDF 物理页 336

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0336-01 | Listing 5-32, lines 1176–1181 | 同号 `src`；清单结束 |
| P0336-02 | `Listing 5-32: mm/mmap.c: vma_merge() preface and predecessor merge` | 同号 `src` |
| P0336-03 | `Note that the callers of this function will hold` | 同号 `src` |
| P0336-04 | `addr - end will span a hole` | 同号 `src` |
| P0336-05 | `addr - end will span a portion of prev` | 同号 `src`；原文 `prev->end` 疑似应为 `prev->vm_end`，照录 |
| P0336-06 | `addr will be equal to area->vm_start` | 同号 `src` |
| P0336-07 | `We obtain the VMA after prev using vma_next()` | 同号 `src` |
| P0336-08 | `We then assign area to this VMA` | 同号 `src` |
| P0336-09 | `Finally before checking mergeability` | 同号 `src` |
| P0336-10 | `We start by checking whether we can merge with prev` | 同号 `src` |
| P0336-11 | `We then need to differentiate between cases 1 and 6` | 同号 `src` |
| P0336-12 | `One difference is that struct anon_vma mergeability` | 同号 `src` |
| P0336-13 | `Finally, the heavy lifting of the merge` | 同号 `src` |

## PDF 物理页 337

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0337-01 | `If an error occurs when adjusting` | 同号 `src` |
| P0337-02 | `Let’s examine the cases where we cannot merge with prev` | 同号 `src`；提取器误标标题 |
| P0337-03 | Listing 5-33, lines 1183–1211 | 同号 `src` |
| P0337-04 | `Listing 5-33: mm/mmap.c: vma_merge() successor merge only` | 同号 `src` |
| P0337-05 | `We start by checking whether we can merge with next` | 同号 `src` |
| P0337-06 | `Otherwise, we check to see whether the address range` | 同号 `src` |
| P0337-07 | `Otherwise, in case 3 we will already have assigned area` | 同号 `src` |

## PDF 物理页 338

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0338-01 | `In both cases we again perform the heavy lifting` | 同号 `src`；提取器误标标题 |
| P0338-02 | `5.1.2 Mergeability` | 同号 `src` |
| P0338-03 | `Once we have established that VMAs are adjacent` | 同号 `src` |
| P0338-04 | Listing 5-34, lines 1055–1077 | 同号 `src` |
| P0338-05 | `Listing 5-34: mm/mmap.c: can_vma_merge_after()` | 同号 `src` |
| P0338-06 | `This defers the heavy lifting to the helper functions` | 同号 `src` |
| P0338-07 | `the virtual page offset of the candidate VMA must be equal` | 同号 `src`；与清单中的加 `vma_pages()` 条件疑似不一致，照录 |
| P0338-08 | `can_vma_merge_before() is similar` | 同号 `src` |
| P0338-09 | Listing 5-35, lines 1029–1031 | 同号 `src`；下一页续 |

## PDF 物理页 339

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0339-01 | Listing 5-35, lines 1032–1053 | 同号 `src`；清单结束 |
| P0339-02 | `Listing 5-35: mm/mmap.c: can_vma_merge_before()` | 同号 `src` |
| P0339-03 | `The mergeability of a VMA is fundamentally determined` | 同号 `src` |
| P0339-04 | Listing 5-36, lines 985–1002 | 同号 `src`；下一页续 |

## PDF 物理页 340

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0340-01 | Listing 5-36, lines 1003–1013 | 同号 `src`；清单结束 |
| P0340-02 | `Listing 5-36: mm/mmap.c: is_mergeable_vma()` | 同号 `src` |
| P0340-03 | `Note that this check is essentially determining` | 同号 `src` |
| P0340-04 | `Examining each of these criteria` | 同号 `src` |
| P0340-05 | `vm_flags must be equal, excluding VM_SOFTDIRTY` | 同号 `src` |
| P0340-06 | `vm_file – If file-backed` | 同号 `src` |
| P0340-07 | `vm_ops->close – If VMA operations are provided` | 同号 `src` |
| P0340-08 | `anon_vma_name – Anonymous VMAs can be specifically named` | 同号 `src` |
| P0340-09 | `Finally, we have specific handling` | 同号 `src` |
| P0340-10 | `5.1.3 VMA adjust` | 同号 `src` |
| P0340-11 | `The __vma_adjust() function is parameterised` | 同号 `src` |

## PDF 物理页 341

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0341-01 | `Table 5-1: __vma_adjust() parameters` | 同号 `src` |
| P0341-02 | Table 5-1, 6 parameter rows × 8 case columns, and `*` note | 同号 `src`；根据 PDF 原页快照逐格恢复，原图保留 |
| P0341-03 | `Examining each parameter:` | 同号 `src` |
| P0341-04 | `vma – The VMA which will be adjusted` | 同号 `src` |
| P0341-05 | `start – The address at which` | 同号 `src` |
| P0341-06 | `end – The exclusive bound` | 同号 `src` |
| P0341-07 | `pgoff – The merged VMA’s vm_pgoff` | 同号 `src` |
| P0341-08 | `insert – The VMA to insert` | 同号 `src` |
| P0341-09 | `expand – The VMA to expand` | 同号 `src` |
| P0341-10 | `The __vma_adjust() function is huge` | 同号 `src` |
| P0341-11 | `We begin by determining what to do with the VMA` | 同号 `src` |
| P0341-12 | Listing 5-37, lines 692–707 | 同号 `src`；下一页续 |

## PDF 物理页 342

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0342-01 | Listing 5-37, lines 708–753 | 同号 `src`；下一页续 |

## PDF 物理页 343

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0343-01 | Listing 5-37, lines 754–779 | 同号 `src`；清单结束 |
| P0343-02 | `Listing 5-37: mm/mmap.c: __vma_adjust() initialisation` | 同号 `src` |
| P0343-03 | `Within this function we declare the following local variables` | 同号 `src` |
| P0343-04 | `next – The VMA immediately after vma` | 同号 `src` |
| P0343-05 | `adjust_next – The number of bytes` | 同号 `src` |
| P0343-06 | `remove_next denotes the following` | 同号 `src` |
| P0343-07 | `0 – No VMA removal will occur` | 同号 `src` |
| P0343-08 | `1 – next will be removed` | 同号 `src` |
| P0343-09 | `2 – next and next->vm_next will be removed` | 同号 `src` |
| P0343-10 | `3 – vma and next have been swapped` | 同号 `src`；续 P0344-01 |

## PDF 物理页 344

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0344-01 | `moved (case 8)` | 同号 `src`；续 P0343-10，提取器误标标题 |
| P0344-02 | `This is rather intricate and confusing` | 同号 `src` |
| P0344-03 | `It’s a good idea when trying to understand this code` | 同号 `src` |
| P0344-04 | `To make life easier, let’s look at an expanded version of figure 5-1` | 同号 `src`；原文指图 5-1，疑似应为表 5-1，照录 |
| P0344-05 | `Table 5-2: __vma_adjust() internal variables` | 同号 `src` |
| P0344-06 | Table 5-2, 9 variable rows × 8 case columns | 同号 `src`；根据 PDF 原页快照逐格恢复，原图保留 |
| P0344-07 | `Note that the references to next within the table` | 同号 `src` |
| P0344-08 | `Key:` | 同号 `src` |
| P0344-09 | `* – case 8 – Indicates that the vma` | 同号 `src` |
| P0344-10 | `** – case 4 – The negative value` | 同号 `src` |
| P0344-11 | `† – case 5 – The positive value` | 同号 `src` |
| P0344-12 | `‡ – case 6 – The operation is performed in two passes` | 同号 `src` |
| P0344-13 | `†† – case 6 – If area has no anon_vma field` | 同号 `src` |
| P0344-14 | `The purpose of the code above is to initialise these values` | 同号 `src` |
| P0344-15 | `The exporter and importer variables are used` | 同号 `src` |
| P0344-16 | Listing 5-38, lines 781–782 | 同号 `src`；下一页续 |

## PDF 物理页 345

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0345-01 | Listing 5-38, lines 783–794 | 同号 `src`；清单结束 |
| P0345-02 | `Listing 5-38: mm/mmap.c: __vma_adjust() importer/exporter` | 同号 `src` |
| P0345-03 | `This ensures that the struct anon_vma object state` | 同号 `src` |
| P0345-04 | `Now we have established the initial status` | 同号 `src` |
| P0345-05 | Listing 5-39, lines 795–826 | 同号 `src`；下一页续 |

## PDF 物理页 346

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0346-01 | Listing 5-39, lines 827–856 | 同号 `src`；清单结束 |
| P0346-02 | `Listing 5-39: mm/mmap.c: __vma_adjust() VMA update` | 同号 `src` |
| P0346-03 | `This is prefixed with the again label` | 同号 `src` |
| P0346-04 | `Let’s examine what is happening here:` | 同号 `src`；提取器误标标题 |
| P0346-05 | `If vma is file-backed` | 同号 `src` |
| P0346-06 | `When VMAs are adjusted, we must reconstruct` | 同号 `src`；续 P0347-01 |

## PDF 物理页 347

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0347-01 | `thus, prior to adjustment` | 同号 `src`；续 P0346-06 |
| P0347-02 | `Equally, we must do the equivalent for the address_space` | 同号 `src` |
| P0347-03 | `At this point we go ahead and make the changes to vma` | 同号 `src` |
| P0347-04 | `If adjust_next has been set` | 同号 `src` |
| P0347-05 | `Finally, we reinsert vma` | 同号 `src` |
| P0347-06 | `Note the sporadic *dcache*() functions` | 同号 `src` |
| P0347-07 | `Once this process is complete` | 同号 `src` |
| P0347-08 | Listing 5-40, lines 858–869 | 同号 `src`；下一页续 |
| P0347-09 | `*. Note that this function is generated via` | 同号 `src` |

## PDF 物理页 348

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0348-01 | Listing 5-40, lines 870–909 | 同号 `src`；清单结束 |
| P0348-02 | `Listing 5-40: mm/mmap.c: __vma_adjust() VMA removal/insertion` | 同号 `src` |
| P0348-03 | `We use __vma_unlink() to perform the actual removal` | 同号 `src`；提取器误标标题 |
| P0348-04 | Listing 5-41, lines 682–683 | 同号 `src`；下一页续 |
| P0348-05 | `*. Note that the special case handling` | 同号 `src` |

## PDF 物理页 349

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0349-01 | Listing 5-41, lines 684–690 | 同号 `src`；清单结束 |
| P0349-02 | `Listing 5-41: mm/mmap.c: __vma_unlink()` | 同号 `src` |
| P0349-03 | `The vma_rb_erase_ignore() invocation` | 同号 `src` |
| P0349-04 | Listing 5-42, lines 293–305 | 同号 `src` |
| P0349-05 | `Listing 5-42: mm/util.c: __vma_unlink_list()` | 同号 `src` |
| P0349-06 | `This handles the case where either vm_next or vm_prev is NULL` | 同号 `src`；原文指清单 7-82，但紧随标题为清单 5-43，照录待复核 |
| P0349-07 | Listing 5-43, lines 104–116 | 同号 `src` |
| P0349-08 | `Listing 5-43: mm/mmap.c: __remove_shared_vm_struct()` | 同号 `src` |

## PDF 物理页 350

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0350-01 | `The *dcache*() operations are for architectures` | 同号 `src` |
| P0350-02 | `The actual removal from the struct address_space->i_mmap` | 同号 `src`；提取器误置代码围栏 |
| P0350-03 | `If the operation is an insertion rather than a merge` | 同号 `src` |
| P0350-04 | `If we neither remove nor insert a VMA` | 同号 `src` |
| P0350-05 | `Finally if we have a struct anon_vma object` | 同号 `src` |
| P0350-06 | `Finally, if vma is file-backed` | 同号 `src` |
| P0350-07 | `After any removal performed here is complete` | 同号 `src` |
| P0350-08 | Listing 5-44, lines 911–931 | 同号 `src`；跨页续 |
| P0350-09 | `*. This functionality is largely used` | 同号 `src` |

## PDF 物理页 351

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0351-01 | Listing 5-44, lines 932–980 | 同号 `src`；下一页续 |

## PDF 物理页 352

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0352-01 | Listing 5-44, lines 981–983 | 同号 `src`；清单结束 |
| P0352-02 | `Listing 5-44: mm/mmap.c: __vma_adjust() VMA post-removal housekeeping` | 同号 `src` |
| P0352-03 | `We start by merging the (now unlinked) next VMA’s` | 同号 `src` |
| P0352-04 | `The struct mm_struct->map_count field is decremented` | 同号 `src`；原文 `via (see the NUMA chapter...)` 缺少函数名，译文不补造 |
| P0352-05 | Listing 5-45, lines 484–488 | 同号 `src` |
| P0352-06 | `Listing 5-45: kernel/fork.c: vm_area_free()` | 同号 `src` |
| P0352-07 | `This frees up any existent anonymous VMA name` | 同号 `src` |
| P0352-08 | `Next there’s something of a dance to cover case 8` | 同号 `src` |
| P0352-09 | `In case 6, signified by remove_next being equal to 2` | 同号 `src` |
| P0352-10 | `You will recall from figure 5-2` | 同号 `src`；文中图 5-2 指间隙遍历，与此处内容疑似不符，照录待复核 |

## PDF 物理页 353

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0353-01 | Figure 5-5, two iterations, `prev`, `area`, `next` | 同号 `src`；原页快照保留灰色范围、边界与箭头 |
| P0353-02 | `Figure 5-5: Case 6 iterations` | 同号 `src` |
| P0353-03 | `After updating the VMA gap` | 同号 `src` |
| P0353-04 | `Finally, we perform some integrity checks` | 同号 `src` |
| P0353-05 | `It’s important to note that in the above` | 同号 `src` |
| P0353-06 | `5.1.4 VMA split` | 同号 `src` |
| P0353-07 | `We have now examined how VMAs are merged together` | 同号 `src` |
| P0353-08 | `Eliding out of scope userfaultfd, it is invoked from:` | 同号 `src` |
| P0353-09 | `mbind_range() – When changing the NUMA policy` | 同号 `src` |
| P0353-10 | `mlock_fixup() – When mlock()’ing ranges` | 同号 `src` |
| P0353-11 | `mprotect_fixup() – When invoking mprotect()` | 同号 `src` |
| P0353-12 | `madvise_update_vma() – When performing a madvise()` | 同号 `src` |
| P0353-13 | `__do_munmap() – When unmapping memory ranges` | 同号 `src` |

## PDF 物理页 354

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0354-01 | `One means of doing this is via the wrapper function split_vma()` | 同号 `src` |
| P0354-02 | Listing 5-46, lines 2736–2747 | 同号 `src` |
| P0354-03 | `Listing 5-46: mm/mmap.c: split_vma()` | 同号 `src` |
| P0354-04 | `While the heavy lifting is deferred to __split_vma()` | 同号 `src` |
| P0354-05 | `Examining __split_vma() as shown in Listing 5-47.` | 同号 `src`；提取器误标标题 |
| P0354-06 | Listing 5-47, lines 2672–2697 | 同号 `src`；下一页续 |

## PDF 物理页 355

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0355-01 | Listing 5-47, lines 2698–2734 | 同号 `src`；清单结束 |
| P0355-02 | `Listing 5-47: mm/mmap.c: __split_vma()` | 同号 `src` |
| P0355-03 | `This begins by checking whether the struct vm_area_struct` | 同号 `src` |
| P0355-04 | `Next we duplicate the VMA` | 同号 `src` |
| P0355-05 | Listing 5-48, line 465 | 同号 `src`；下一页续 |

## PDF 物理页 356

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0356-01 | Listing 5-48, lines 466–482 | 同号 `src`；清单结束 |
| P0356-02 | `Listing 5-48: kernel/fork.c: vm_area_dup()` | 同号 `src` |
| P0356-03 | `This principally copies the existing VMA by assignment` | 同号 `src` |
| P0356-04 | `Note that the vm_rb node entry is not altered` | 同号 `src`；提取器误标标题 |
| P0356-05 | `The new_below parameter determines whether` | 同号 `src`；提取器误标标题 |
| P0356-06 | Figure 5-6, `!new_below` and `new_below` arrangements | 同号 `src`；原页快照保留灰色范围与边界 |
| P0356-07 | `Figure 5-6: Split VMA cases` | 同号 `src` |
| P0356-08 | `We duly update the new VMA’s vm_start/vm_end` | 同号 `src` |

## PDF 物理页 357

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0357-01 | `Once this housekeeping is done` | 同号 `src` |
| P0357-02 | Listing 5-49, lines 2581–2585 | 同号 `src` |
| P0357-03 | `Listing 5-49: include/linux/mm.h: vma_adjust()` | 同号 `src` |
| P0357-04 | `Which ultimately invokes __vma_adjust()` | 同号 `src` |
| P0357-05 | `The insert version of __vma_adjust()` | 同号 `src` |
| P0357-06 | Listing 5-50, lines 666–680 | 同号 `src` |
| P0357-07 | `Listing 5-50: mm/mmap.c: __insert_vm_struct()` | 同号 `src` |
| P0357-08 | `This uses find_vma_links()` | 同号 `src`；原文称 `mmap_count`，清单代码为 `map_count`，照录待复核 |
| P0357-09 | `Examining __vma_link() as shown in Listing 5-51.` | 同号 `src`；提取器误标标题 |
| P0357-10 | Listing 5-51, lines 636–641 | 同号 `src`；下一页续 |

## PDF 物理页 358

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0358-01 | Listing 5-51, lines 642–643 | 同号 `src`；清单结束 |
| P0358-02 | `Listing 5-51: mm/mmap.c: __vma_link()` | 同号 `src` |
| P0358-03 | `This links the new VMA into the linked list` | 同号 `src` |
| P0358-04 | `Finally, __split_vma() performs clean up` | 同号 `src` |

## PDF 物理页 359

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0359-01 | PDF 仅有运行页眉，无书籍正文 | 同号隐藏 `src` 标记 |
