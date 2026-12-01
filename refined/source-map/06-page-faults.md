# 第六章原文单元对应表

本表编号对应 `refined/06-page-faults.md` 的 `src` 注释。英文以 PDF 物理页为依据，`work/pages/` 仅辅助提取。代码及命令输出在译文中按原页保留。

## PDF 物理页 360

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0360-01 | `6` | 第六章标题 |
| P0360-02 | `PAGE FAULTS` | 第六章标题；提取器断词 |
| P0360-03 | `In linux, the actual physical allocation of userland memory` | 同号 `src` |
| P0360-04 | `The page faults themselves arise due to the computer’s Memory Management Unit` | 同号 `src` |
| P0360-05 | `When page faults occur at an address contained within a valid mapping` | 同号 `src` |
| P0360-06 | `When this occurs, the pages are said to be ‘faulted in’` | 同号 `src`；跨页续 P0361-01 |

## PDF 物理页 361

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0361-01 | `fault can be pre-triggered when using mmap()` | 同号 `src`；续 P0360-06 |
| P0361-02 | `The page fault mechanism permits a disconnect` | 同号 `src` |
| P0361-03 | `Broadly speaking there are two types of page faults` | 同号 `src` |
| P0361-04 | `Complexity arises around swap, page migration and NUMA balancing` | 同号 `src` |
| P0361-05 | `When it comes to architecture-specific functionality` | 同号 `src` |
| P0361-06 | `6.1 Hardware page fault handling` | 同号 `src` |
| P0361-07 | `Implementations differ in how they handle hardware page fault handling` | 同号 `src` |
| P0361-08 | `We examine how x86-64 invokes the general fault handling logic` | 同号 `src` |

## PDF 物理页 362

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0362-01 | Figure 6-1 hardware fault flowchart, branches and labels | 同号 `src`；原页快照保留全部箭头和条件 |
| P0362-02 | `Figure 6-1: Overview of x86-64 hardware page faulting` | 同号 `src` |
| P0362-03 | `The x86-64 architecture defines a handler` | 同号 `src` |
| P0362-04 | Listing 6-1, lines 1475–1494 | 同号 `src`；下一页续 |

## PDF 物理页 363

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0363-01 | Listing 6-1, lines 1495–1498 | 同号 `src`；清单结束 |
| P0363-02 | `Listing 6-1: arch/x86/mm/fault.c: handle_page_fault()` | 同号 `src` |
| P0363-03 | `We start by determining whether the fault occurred in kernel space` | 同号 `src` |
| P0363-04 | `6.1.1 Kernel page faults` | 同号 `src` |
| P0363-05 | `Firstly, we will examine how page faults` | 同号 `src` |
| P0363-06 | `Regardless, this necessitates entirely separate handling` | 同号 `src` |
| P0363-07 | Listing 6-2, lines 1128–1139 | 同号 `src` |
| P0363-08 | `Listing 6-2: arch/x86/mm/fault.c: fault_in_kernel_space()` | 同号 `src` |
| P0363-09 | `This first checks if the page fault is for the legacy vsyscall page` | 同号 `src` |
| P0363-10 | `Otherwise, it simply checks to see if the virtual address` | 同号 `src` |
| P0363-11 | `Faults in kernel address space is handled by do_kern_addr_fault()` | 同号 `src` |
| P0363-12 | Listing 6-3, lines 1141–1142 | 同号 `src`；下一页续 |

## PDF 物理页 364

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0364-01 | Listing 6-3, lines 1143–1208 | 同号 `src`；清单结束 |
| P0364-02 | `Listing 6-3: arch/x86/mm/fault.c: do_kern_addr_fault()` | 同号 `src` |
| P0364-03 | `Firstly we determine whether the kernel fault was spurious` | 同号 `src` |
| P0364-04 | `NOTE The Transaction Lookaside Buffer (TLB)` | 同号 `src`；原文 `Transaction` 疑似应为 `Translation`，照录待复核 |
| P0364-05 | `Therefore, if the kernel tries to write to read-only memory` | 同号 `src` |
| P0364-06 | Listing 6-4, lines 985–994 | 同号 `src`；下一页续 |

## PDF 物理页 365

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0365-01 | Listing 6-4, lines 995–1041 | 同号 `src`；下一页续 |

## PDF 物理页 366

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0366-01 | Listing 6-4, lines 1042–1070 | 同号 `src`；清单结束 |
| P0366-02 | `Listing 6-4: arch/x86/mm/fault.c: spurious_kernel_fault()` | 同号 `src` |
| P0366-03 | `This simply walks the page tables` | 同号 `src` |
| P0366-04 | `There is an additional check for PTE` | 同号 `src`；提取器误标标题，原文表述与清单检查 PMD 的顺序疑似不符 |
| P0366-05 | `Each of these checks is performed by spurious_kernel_fault_check()` | 同号 `src`；提取器误标标题 |
| P0366-06 | Listing 6-5, lines 974–980 | 同号 `src`；下一页续 |

## PDF 物理页 367

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0367-01 | Listing 6-5, lines 981–983 | 同号 `src`；清单结束 |
| P0367-02 | `Listing 6-5: arch/x86/mm/fault.c: spurious_kernel_fault_check()` | 同号 `src` |
| P0367-03 | `This simply checks whether the PTE` | 同号 `src` |
| P0367-04 | `Coming back to do_kern_addr_fault()` | 同号 `src` |
| P0367-05 | Listing 6-6, lines 799–849 | 同号 `src` |
| P0367-06 | `Listing 6-6: arch/x86/mm/fault.c: Kernel handling` | 同号 `src` |
| P0367-07 | `Note that we elide the user-mode handling` | 同号 `src` |
| P0367-08 | Listing 6-7, lines 711–722 | 同号 `src`；下一页续 |

## PDF 物理页 368

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0368-01 | Listing 6-7, lines 723–761 | 同号 `src`；清单结束 |
| P0368-02 | `Listing 6-7: arch/x86/mm/fault.c: kernelmode_fixup_or_oops()` | 同号 `src` |
| P0368-03 | `We first check to see if we are fixing up an exception` | 同号 `src`；跨页续 P0369-01 |

## PDF 物理页 369

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0369-01 | `directly, i.e. by simply accessing a userland virtual address` | 同号 `src`；续 P0368-03 |
| P0369-02 | `If we indeed we were fixing up` | 同号 `src` |
| P0369-03 | `Finally, we cover an AMD spurious page fault edge case` | 同号 `src` |
| P0369-04 | `NOTE A kernel oops means` | 同号 `src` |
| P0369-05 | `Examining page_fault_oops() as shown in Listing 6-8.` | 同号 `src` |
| P0369-06 | Listing 6-8, lines 631–657 | 同号 `src`；下一页续 |

## PDF 物理页 370

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0370-01 | Listing 6-8, lines 658–701 | 同号 `src`；下一页续 |

## PDF 物理页 371

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0371-01 | Listing 6-8, lines 702–709 | 同号 `src`；清单结束 |
| P0371-02 | `Listing 6-8: arch/x86/mm/fault.c: page_fault_oops()` | 同号 `src` |
| P0371-03 | `Note this function is explicitly invoked for invalid accesses` | 同号 `src` |
| P0371-04 | `Was this was a stack overflow due to hitting a ‘guard page’` | 同号 `src` |
| P0371-05 | `If the kernel is EFI-enabled via CONFIG_EFI` | 同号 `src` |
| P0371-06 | `Finally, if kfence handling is enabled` | 同号 `src` |
| P0371-07 | `After these checks are complete` | 同号 `src` |
| P0371-08 | `6.1.2 Userland page faults` | 同号 `src` |
| P0371-09 | `Now let’s examine the userland case` | 同号 `src` |
| P0371-10 | `Let’s start by examining the initial checks` | 同号 `src` |
| P0371-11 | Listing 6-9, lines 1219–1229 | 同号 `src`；下一页续 |

## PDF 物理页 372

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0372-01 | Listing 6-9, lines 1230–1295 | 同号 `src`；下一页续 |

## PDF 物理页 373

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0373-01 | Listing 6-9, lines 1296–1324 | 同号 `src`；清单结束 |
| P0373-02 | `Listing 6-9: arch/x86/mm/fault.c: do_user_addr_fault() Initial checks` | 同号 `src` |
| P0373-03 | `The logic is as follows:` | 同号 `src`；提取器误标标题 |
| P0373-04 | `Check whether the fault is arising from the kernel` | 同号 `src` |
| P0373-05 | `If the error code indicates that a page table entry` | 同号 `src`；提取器误标标题 |
| P0373-06 | `If page fault handling is disabled` | 同号 `src` |

## PDF 物理页 374

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0374-01 | `If the fault occurred in user mode` | 同号 `src` |
| P0374-02 | `After updating statistics` | 同号 `src` |
| P0374-03 | `If the fault occurred in the legacy vsyscall page` | 同号 `src` |
| P0374-04 | `Next, we acquire the struct mm_struct->mmap_lock` | 同号 `src`；提取器误标标题 |
| P0374-05 | Listing 6-10, lines 1326–1361 | 同号 `src`；下一页续 |

## PDF 物理页 375

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0375-01 | Listing 6-10, lines 1362–1397 | 同号 `src`；清单结束 |
| P0375-02 | `Listing 6-10: arch/x86/mm/fault.c: do_user_addr_fault() fault handling` | 同号 `src` |
| P0375-03 | `If we can’t immediately acquire the struct mm_struct->mmap_lock` | 同号 `src` |

## PDF 物理页 376

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0376-01 | `We now find ourselves in the core page fault handling logic` | 同号 `src` |
| P0376-02 | `Once we have determined which VMA fulfils this requirement` | 同号 `src` |
| P0376-03 | `If not, we check to see if this is a stack` | 同号 `src` |
| P0376-04 | `Prior to handing over to the generic page table handler` | 同号 `src` |
| P0376-05 | `Prior to handing over to the generic page fault handler` | 同号 `src`；原文重复引介，两段均保留 |
| P0376-06 | Listing 6-11, lines 1075–1126 | 同号 `src` |

## PDF 物理页 377

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0377-01 | `Listing 6-11: arch/x86/mm/fault.c: access_error()` | 同号 `src` |
| P0377-02 | `We indicate an access error if:` | 同号 `src`；提取器误标标题 |
| P0377-03 | `The fault was a write fault but the VMA` | 同号 `src`；提取器误标标题 |
| P0377-04 | `The fault was a protection fault` | 同号 `src`；提取器误标标题 |
| P0377-05 | `The VMA is designated as not being accessible` | 同号 `src` |
| P0377-06 | `If at any point a bad access is detected` | 同号 `src` |
| P0377-07 | `Finally, after the page fault handling is complete` | 同号 `src` |
| P0377-08 | Listing 6-12, lines 1399–1427 | 同号 `src`；下一页续 |

## PDF 物理页 378

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0378-01 | Listing 6-12, lines 1428–1459 | 同号 `src`；清单结束 |
| P0378-02 | `Listing 6-12: arch/x86/mm/fault.c: do_user_addr_fault() post-fault handling` | 同号 `src` |
| P0378-03 | `This logic behaves according to the enum vm_fault_reason` | 同号 `src` |
| P0378-04 | `6.1.3 Success conditions` | 同号 `src` |
| P0378-05 | `VM_FAULT_COMPLETED – The page fault is complete` | 同号 `src`；跨页续 P0379-01 |

## PDF 物理页 379

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0379-01 | `faulting logic and FAULT_FLAG_ALLOW_RETRY logic` | 同号 `src`；续 P0378-05 |
| P0379-02 | `~VM_FAULT_ERROR – The page fault is complete` | 同号 `src` |
| P0379-03 | `6.1.4 Informational` | 同号 `src` |
| P0379-04 | `VM_FAULT_MAJOR – Indicates that a major fault` | 同号 `src` |
| P0379-05 | `VM_FAULT_NOPAGE – Indicates that the PTE` | 同号 `src` |
| P0379-06 | `VM_FAULT_WRITE – Indicates that a write fault` | 同号 `src` |
| P0379-07 | `VM_FAULT_LOCKED – Indicates that the faulted-in folio` | 同号 `src` |
| P0379-08 | `VM_FAULT_DONE_COW – Indicates the VMA-specific fault handler` | 同号 `src` |
| P0379-09 | `VM_FAULT_NEEDDSYNC – Indicates a DAX mapping` | 同号 `src` |
| P0379-10 | `6.1.5 Error conditions` | 同号 `src` |
| P0379-11 | `VM_FAULT_RETRY – mmap_lock released` | 同号 `src` |
| P0379-12 | `VM_FAULT_OOM – mmap_lock released` | 同号 `src` |
| P0379-13 | `VM_FAULT_SIGBUS – Indicates that an access` | 同号 `src` |

## PDF 物理页 380

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0380-01 | `VM_FAULT_SIGSEGV – Indicates that an access` | 同号 `src` |
| P0380-02 | `VM_FAULT_HWPOISON, VM_FAULT_HWPOISON_LARGE` | 同号 `src` |
| P0380-03 | `VM_FAULT_FALLBACK – Indicates that a huge page fault` | 同号 `src` |
| P0380-04 | `We examine the post-fault logic in Figure 6-2.` | 同号 `src` |
| P0380-05 | Figure 6-2 fault-handling flow | 同号 `src`；保留原页快照 |
| P0380-06 | `Figure 6-2: Overview of post-fault handling` | 同号 `src` |
| P0380-07 | `Note that after the page fault handler returns` | 同号 `src` |

## PDF 物理页 381

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0381-01 | `We start by checking whether a fault-specific signal` | 同号 `src` |
| P0381-02 | Listing 6-13, lines 423–435 | 同号 `src`；代码原文 |
| P0381-03 | `Listing 6-13: include/linux/sched/signal.h` | 同号 `src` |
| P0381-04 | `If we are in kernel mode and a fatal signal` | 同号 `src` |
| P0381-05 | `If there is no fault signal pending` | 同号 `src` |
| P0381-06 | `If not, we check to see whether the VM_FAULT_RETRY` | 同号 `src` |
| P0381-07 | `Next we release the lock unconditionally` | 同号 `src` |
| P0381-08 | `Otherwise we examine the different possible error states` | 同号 `src` |
| P0381-09 | `A fatal signal (i.e. SIGKILL is pending` | 同号 `src` |
| P0381-10 | `VM_FAULT_OOM – There is insufficient memory` | 同号 `src`；跨页续 P0382-01 |

## PDF 物理页 382

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0382-01 | `the kernelmode_fixup_or_oops() handler` | 同号 `src`；续 P0381-10 |
| P0382-02 | `VM_FAULT_SIGBUS, VM_FAULT_HWPOISON` | 同号 `src`；提取器误置代码围栏 |
| P0382-03 | `VM_FAULT_SIGSEGV – Raise a SIGSEGV signal` | 同号 `src`；提取器误置代码围栏 |
| P0382-04 | `Any other flag – This should not occur` | 同号 `src` |
| P0382-05 | `6.2 Page fault handling` | 同号 `src` |
| P0382-06 | `We now reach the core of page fault handling` | 同号 `src` |
| P0382-07 | `We have explored the enum vm_fault_reason` | 同号 `src` |
| P0382-08 | `Let’s examine the enum fault_flag bitmap flags` | 同号 `src` |
| P0382-09 | `FAULT_FLAG_WRITE – Indicates that the fault` | 同号 `src` |
| P0382-10 | `FAULT_FLAG_MKWRITE – internal` | 同号 `src` |
| P0382-11 | `FAULT_FLAG_ALLOW_RETRY – Indicates that` | 同号 `src`；跨页续 P0383-01 |

## PDF 物理页 383

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0383-01 | `chapter), DAX logic (out of scope)` | 同号 `src`；续 P0382-11 |
| P0383-02 | `FAULT_FLAG_RETRY_NOWAIT – A flag used by` | 同号 `src` |
| P0383-03 | `FAULT_FLAG_KILLABLE – Indicates that the process` | 同号 `src` |
| P0383-04 | `FAULT_FLAG_TRIED – Set when FAULT_FLAG_RETRY` | 同号 `src` |
| P0383-05 | `FAULT_FLAG_USER – Indicates that the fault` | 同号 `src` |
| P0383-06 | `FAULT_FLAG_REMOTE – Indicates that we are faulting` | 同号 `src` |
| P0383-07 | `FAULT_FLAG_INSTRUCTION – Indicates that the fault` | 同号 `src` |
| P0383-08 | `FAULT_FLAG_INTERRUPTIBLE – Indicates that` | 同号 `src`；跨页续 P0384-01 |

## PDF 物理页 384

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0384-01 | `this in userfaultfd_get_blocking_state()` | 同号 `src`；续 P0383-08；提取器误置代码围栏 |
| P0384-02 | `FAULT_FLAG_UNSHARE – Indicates that` | 同号 `src` |
| P0384-03 | `FAULT_FLAG_ORIG_PTE_VALID – Indicates whether` | 同号 `src` |
| P0384-04 | `The default set of flags are set to` | 同号 `src` |
| P0384-05 | `The generic page handling function handle_mm_fault()` | 同号 `src` |
| P0384-06 | `Now, let’s examine handle_mm_fault()` | 同号 `src` |
| P0384-07 | Listing 6-14, lines 5123–5139 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 385

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0385-01 | Listing 6-14, lines 5140–5174 | 同号 `src`；代码原文 |
| P0385-02 | `Listing 6-14: mm/memory.c: handle_mm_fault()` | 同号 `src` |
| P0385-03 | `This starts by setting the task to the TASK_RUNNING` | 同号 `src` |
| P0385-04 | `There’s numerous statistical updates` | 同号 `src`；提取器误标标题 |
| P0385-05 | `arch_vma_access_permitted() – We perform` | 同号 `src` |

## PDF 物理页 386

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0386-01 | `__handle_mm_fault() – This is the core` | 同号 `src`；提取器误标标题 |
| P0386-02 | `After the fault is complete, we perform accounting` | 同号 `src` |
| P0386-03 | `Throughout the generic page fault handler` | 同号 `src` |
| P0386-04 | Listing 6-15, lines 481–511 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 387

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0387-01 | Listing 6-15, lines 512–525 | 同号 `src`；代码原文 |
| P0387-02 | `Listing 6-15: include/linux/mm.h: struct vm_fault` | 同号 `src` |
| P0387-03 | `This consists of a set of constant fields` | 同号 `src` |
| P0387-04 | `This defaults to GFP_KERNEL` | 同号 `src` |
| P0387-05 | `The rest of the fields can vary` | 同号 `src` |
| P0387-06 | `Finally, either orig_pte or orig_pmd` | 同号 `src` |
| P0387-07 | `We examine the generic page fault mechanism` | 同号 `src` |
| P0387-08 | `Note that: A ... Denotes that A calls B` | 同号 `src`；图示图例，保留原页快照 |

## PDF 物理页 388

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0388-01 | `This diagram elides huge page, device mapping` | 同号 `src` |
| P0388-02 | Figure 6-3 flowchart | 同号 `src`；原页快照保留全部分支 |
| P0388-03 | `Figure 6-3: Overview of simplified non-huge` | 同号 `src` |
| P0388-04 | `Examining the core function, __handle_mm_fault()` | 同号 `src` |
| P0388-05 | Listing 6-16, lines 4961–4962 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 389

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0389-01 | Listing 6-16, lines 4963–5060 | 同号 `src`；代码原文，原书以省略号截取函数 |
| P0389-02 | `Listing 6-16: mm/memory.c: __handle_mm_fault()` | 同号 `src` |
| P0389-03 | `This sets up the struct vm_fault object` | 同号 `src` |

## PDF 物理页 390

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0390-01 | `P4D – Allocated via p4d_alloc_one()` | 同号 `src`；提取器误置代码围栏 |
| P0390-02 | `PUD – Allocated via __pud_alloc_one()` | 同号 `src`；提取器误置代码／标题 |
| P0390-03 | `PMD – Allocated via pmd_alloc_one()` | 同号 `src`；提取器误标标题 |
| P0390-04 | `Note that in each potential page table allocation` | 同号 `src` |
| P0390-05 | `The remainder of the fault handling logic` | 同号 `src` |
| P0390-06 | Listing 6-17, lines 4860–4913 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 391

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0391-01 | Listing 6-17, lines 4914–4959 | 同号 `src`；代码原文 |
| P0391-02 | `Listing 6-17: mm/memory.c: handle_pte_fault()` | 同号 `src` |

## PDF 物理页 392

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0392-01 | `We start by checking whether the PMD` | 同号 `src` |
| P0392-02 | `Otherwise, the mapping is valid up to the PTE` | 同号 `src` |
| P0392-03 | `If the PTE entry is empty` | 同号 `src` |
| P0392-04 | `We are now at a significant point` | 同号 `src` |
| P0392-05 | Listing 6-18, lines 629–632 | 同号 `src`；代码原文 |
| P0392-06 | `Listing 6-18: include/linux/mm.h` | 同号 `src` |
| P0392-07 | `This is a key definition` | 同号 `src` |
| P0392-08 | `If this function determines that the VMA` | 同号 `src` |
| P0392-09 | `Otherwise we check to see whether the PTE` | 同号 `src` |
| P0392-10 | `Next we check to see if the page` | 同号 `src` |
| P0392-11 | `Finally, we reach the Copy on Write handler` | 同号 `src` |
| P0392-12 | `6.2.1 Edge cases` | 同号 `src` |
| P0392-13 | `We have moved very quickly over the key logic` | 同号 `src` |
| P0392-14 | `Next, we have logic dealing with the case` | 同号 `src`；跨页续 P0393-01 |

## PDF 物理页 393

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0393-01 | `the entry we are building based on the original PTE` | 同号 `src`；续 P0392-14 |
| P0393-02 | `In any case, this entry is then marked accessed` | 同号 `src` |
| P0393-03 | `We then reach specific handling for a spurious fault` | 同号 `src` |
| P0393-04 | `6.2.2 Page flags` | 同号 `src` |
| P0393-05 | `We will examine each of these in turn` | 同号 `src` |
| P0393-06 | `Importantly – All mappings which are not VM_SHARED` | 同号 `src` |
| P0393-07 | `6.3 Anonymous page fault` | 同号 `src` |
| P0393-08 | `At this point, the page fault has occurred` | 同号 `src` |
| P0393-09 | `This is handled via do_anonymous_page()` | 同号 `src` |
| P0393-10 | Listing 6-19, lines 4026–4039 | 同号 `src`；代码原文，下页续 |
| P0393-11 | `The TLB is the Transaction Lookaside Buffer` | 同号 `src`；原书术语疑似笔误 |

## PDF 物理页 394

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0394-01 | Listing 6-19, lines 4040–4098 | 同号 `src`；代码原文，下页续；原书以省略号截取函数 |

## PDF 物理页 395

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0395-01 | Listing 6-19, lines 4099–4140 | 同号 `src`；代码原文 |
| P0395-02 | `Listing 6-19: mm/memory.c: do_anonymous_page()` | 同号 `src` |
| P0395-03 | `We start by checking whether the struct vm_area_struct` | 同号 `src` |
| P0395-04 | `This might seem counter-intuitive` | 同号 `src`；跨页续 P0396-01 |

## PDF 物理页 396

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0396-01 | `an unlinked tmpfs clone of /dev/zero` | 同号 `src`；续 P0395-04 |
| P0396-02 | `Next we go right ahead and allocate a new PTE` | 同号 `src` |
| P0396-03 | `6.3.1 Zero page` | 同号 `src` |
| P0396-04 | `A very useful concept within the page faulting mechanism` | 同号 `src` |
| P0396-05 | `This way, no actual physical memory need be allocated` | 同号 `src` |
| P0396-06 | `This is determined by the fact that a write fault` | 同号 `src` |
| P0396-07 | `The PFN of the zero page is determined` | 同号 `src` |
| P0396-08 | Listing 6-20, lines 1221–1225 | 同号 `src`；代码原文 |
| P0396-09 | `Listing 6-20: include/linux/pgtable.h` | 同号 `src` |
| P0396-10 | `this PFN is set up in init_zero_pfn()` | 同号 `src` |
| P0396-11 | Listing 6-21, lines 164–172 | 同号 `src`；代码原文 |
| P0396-12 | `Listing 6-21: mm/memory.c: init_zero_pfn()` | 同号 `src` |
| P0396-13 | `mmap_region() invokes the functions shmem_zero_setup()` | 同号 `src`；脚注 |

## PDF 物理页 397

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0397-01 | `Using early_initcall() to declare` | 同号 `src` |
| P0397-02 | `The x86-64 architecture establishes ZERO_PAGE()` | 同号 `src` |
| P0397-03 | Listing 6-22, lines 50–56 | 同号 `src`；代码原文 |
| P0397-04 | `Listing 6-22: arch/x86/include/asm/pgtable.h` | 同号 `src` |
| P0397-05 | `This uses virt_to_page()` | 同号 `src` |
| P0397-06 | `We convert the PFN obtained from my_zero_pfn()` | 同号 `src` |
| P0397-07 | `This will be allocated on Copy on Write` | 同号 `src` |
| P0397-08 | `The PTE table’s lock is then acquired` | 同号 `src` |
| P0397-09 | `The MMU TLB is updated` | 同号 `src` |
| P0397-10 | `Finally, we check to see whether the struct mm_struct is stable` | 同号 `src` |
| P0397-11 | `6.3.2 anon_vma preparation` | 同号 `src` |
| P0397-12 | `We must set up the struct anon_vma` | 同号 `src` |
| P0397-13 | `See Chapter 7 for a very in-depth explanation` | 同号 `src` |
| P0397-14 | `Note that, while we are setting up an anon_vma` | 同号 `src` |

## PDF 物理页 398

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0398-01 | `6.3.3 Physical page allocation` | 同号 `src` |
| P0398-02 | `The physical page for the mapping is allocated` | 同号 `src` |
| P0398-03 | Listing 6-23, lines 37–38 | 同号 `src`；代码原文 |
| P0398-04 | `Listing 6-23: arch/x86/include/asm/page.h` | 同号 `src` |
| P0398-05 | `This invokes alloc_page_vma()` | 同号 `src` |
| P0398-06 | `__GFP_ZERO – Zero the memory` | 同号 `src` |
| P0398-07 | `__GFP_MOVABLE – A key defining characteristic` | 同号 `src` |
| P0398-08 | `__GFP_SKIP_KASAN_POISON, __GFP_SKIP_KASAN_UNPOISON` | 同号 `src` |
| P0398-09 | `__GFP_DIRECT_RECLAIM – Indicates that` | 同号 `src` |
| P0398-10 | `__GFP_KSWAPD_RECLAIM – Indicates that` | 同号 `src` |
| P0398-11 | `__GFP_IO – Indicates that I/O` | 同号 `src` |
| P0398-12 | `__GFP_FS – Indicates that file systems` | 同号 `src` |
| P0398-13 | `__GFP_HARDWALL – Indicates that` | 同号 `src` |
| P0398-14 | `See section 2.6 for an in-depth explanation` | 同号 `src` |
| P0398-15 | `Examining alloc_page_vma() itself` | 同号 `src` |

## PDF 物理页 399

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0399-01 | Listing 6-24, lines 287–293 | 同号 `src`；代码原文 |
| P0399-02 | `Listing 6-24: include/linux/gfp.h` | 同号 `src` |
| P0399-03 | `This invokes vma_alloc_folio()` | 同号 `src` |
| P0399-04 | `After the memory is allocated` | 同号 `src` |
| P0399-05 | `6.3.4 Setting up the PTE entry` | 同号 `src` |
| P0399-06 | `We then move on to setting up the PTE entry` | 同号 `src` |
| P0399-07 | `We invoke pte_sw_mkyoung()` | 同号 `src` |
| P0399-08 | `Next, we adjust the PTE flags` | 同号 `src` |
| P0399-09 | `A pointer to the PTE entry itself` | 同号 `src` |
| P0399-10 | `Because we only just acquired a lock` | 同号 `src` |
| P0399-11 | `Otherwise, we check whether we are in a stable` | 同号 `src` |
| P0399-12 | `We then increment the anonymous page statistics` | 同号 `src` |

## PDF 物理页 400

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0400-01 | `6.3.5 Adding to the reverse mapping and LRU` | 同号 `src` |
| P0400-02 | `As this is user memory` | 同号 `src` |
| P0400-03 | `Secondly, we must add the folio` | 同号 `src` |
| P0400-04 | `We are now ready to actually set` | 同号 `src` |
| P0400-05 | `Afterwards, we unlock the PTE lock` | 同号 `src` |
| P0400-06 | `6.4 Non-anonymous page fault` | 同号 `src` |
| P0400-07 | `Non-anonymous page faults are handled by do_fault()` | 同号 `src` |
| P0400-08 | Listing 6-25, lines 4609–4634 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 401

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0401-01 | Listing 6-25, lines 4635–4665 | 同号 `src`；代码原文 |
| P0401-02 | `Listing 6-25: mm/memory.c: do_fault()` | 同号 `src` |
| P0401-03 | `This starts with specific handling for an edge case` | 同号 `src` |
| P0401-04 | `If this is not present, something has gone wrong` | 同号 `src` |
| P0401-05 | `If the PMD is not present` | 同号 `src`；跨页续 P0402-01 |

## PDF 物理页 402

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0402-01 | `having acquired the PTE lock` | 同号 `src`；续 P0401-05 |
| P0402-02 | `This allows us to account for the situation` | 同号 `src` |
| P0402-03 | `What remains are the various types of faults` | 同号 `src` |
| P0402-04 | `Read fault – do_read_fault()` | 同号 `src`；提取器误将列表项尾部置代码围栏 |
| P0402-05 | `MAP_PRIVATE file-backed mapping write fault` | 同号 `src` |
| P0402-06 | `Shared write fault – do_shared_fault()` | 同号 `src` |
| P0402-07 | `After invoking the handlers to service the fault` | 同号 `src` |
| P0402-08 | `Each of these handlers invokes __do_fault()` | 同号 `src` |
| P0402-09 | `6.4.1 Folio locks` | 同号 `src` |
| P0402-10 | `When performing these operations` | 同号 `src` |
| P0402-11 | `In each of the below operations` | 同号 `src` |
| P0402-12 | `These locks are acquired via folio_lock()` | 同号 `src`；提取器误置代码围栏 |
| P0402-13 | `Page fault handlers may indicate` | 同号 `src` |
| P0402-14 | `It’s important to note that these functions` | 同号 `src` |

## PDF 物理页 403

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0403-01 | `There is a lot of intricate machinery` | 同号 `src` |
| P0403-02 | `We will examine the aforementioned __do_fault()` | 同号 `src` |
| P0403-03 | `6.5 Non-anonymous read page fault` | 同号 `src` |
| P0403-04 | `Non-anonymous read faults are handled` | 同号 `src` |
| P0403-05 | Listing 6-26, lines 4509–4533 | 同号 `src`；代码原文；PDF 文字层有折行 |
| P0403-06 | `Listing 6-26: mm/memory.c: do_read_fault()` | 同号 `src` |
| P0403-07 | `This for the most part simply invokes` | 同号 `src` |
| P0403-08 | `The key difference however is in the fault-around logic` | 同号 `src` |

## PDF 物理页 404

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0404-01 | `A typical example of this would be` | 同号 `src` |
| P0404-02 | `This is distinct from read-ahead` | 同号 `src` |
| P0404-03 | `Whether fault-around can occur` | 同号 `src` |
| P0404-04 | `This value must be equal to a power-of-2` | 同号 `src` |
| P0404-05 | `Important: This means that the range` | 同号 `src` |
| P0404-06 | `E.g. if the faulting address was 0xe000` | 同号 `src` |
| P0404-07 | Listing 6-27, lines 4496–4507 | 同号 `src`；代码原文 |
| P0404-08 | `Listing 6-27: mm/memory.c: should_fault_around()` | 同号 `src` |
| P0404-09 | `Other than a userfaultfd-specific check` | 同号 `src` |
| P0404-10 | `The actual fault-around is performed in do_fault_around()` | 同号 `src`；跨页续 P0405-01 |

## PDF 物理页 405

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0405-01 | `the read faulting address has already been faulted in` | 同号 `src`；续 P0404-10 |
| P0405-02 | `Examining this function as shown in Listing 6-28` | 同号 `src`；提取器误标标题 |
| P0405-03 | Listing 6-28, lines 4443–4484 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 406

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0406-01 | Listing 6-28, lines 4485–4494 | 同号 `src`；代码原文 |
| P0406-02 | `Listing 6-28: mm/memory.c: do_fault_around()` | 同号 `src` |
| P0406-03 | `This delegates the operation to the struct vm_area_struct` | 同号 `src` |
| P0406-04 | `We perform this pre-allocation` | 同号 `src` |
| P0406-05 | `The remaining code calculates` | 同号 `src` |
| P0406-06 | `We determine the number of pages` | 同号 `src` |
| P0406-07 | `We obtain a mask at the granularity` | 同号 `src` |
| P0406-08 | `We want to keep the range` | 同号 `src`；跨页续 P0407-01 |
| P0406-09 | `This uses a very common bit-wise trick` | 同号 `src`；脚注 |
| P0406-10 | `Page table boundaries are point at which` | 同号 `src`；脚注 |

## PDF 物理页 407

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0407-01 | `sible to step outside of the bounds` | 同号 `src`；续 P0406-08 |
| P0407-02 | `Returning to the code, we apply` | 同号 `src` |
| P0407-03 | `Earlier, we set start_pgoff` | 同号 `src` |
| P0407-04 | `Next we must obtain the inclusive end page offset` | 同号 `src` |
| P0407-05 | `We now possess both start_pgoff and end_pgoff` | 同号 `src` |
| P0407-06 | `We discuss the specifies of the default map_pages` | 同号 `src` |

## PDF 物理页 408

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0408-01 | `6.6 Non-anonymous MAP_PRIVATE Copy on Write page fault` | 同号 `src`；标题跨行 |
| P0408-02 | `When a mapping is obtained via mmap()` | 同号 `src` |
| P0408-03 | `However, once a write fault occurs` | 同号 `src` |
| P0408-04 | `Importantly, if the file mapping is truncated` | 同号 `src` |
| P0408-05 | `This is what makes this type of mapping hazardous` | 同号 `src` |
| P0408-06 | `This edge case is handled via do_cow_fault()` | 同号 `src` |
| P0408-07 | Listing 6-29, lines 4535–4565 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 409

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0409-01 | Listing 6-29, lines 4566–4572 | 同号 `src`；代码原文 |
| P0409-02 | `Listing 6-29: mm/memory.c: do_cow_fault()` | 同号 `src` |
| P0409-03 | `This somewhat mirrors do_anonymous_page()` | 同号 `src` |
| P0409-04 | `Additionally this allocated page is placed` | 同号 `src` |
| P0409-05 | `Prior to this, we set up the reverse mapping` | 同号 `src` |
| P0409-06 | `However, this differs from an anonymous page fault` | 同号 `src` |
| P0409-07 | `If an error arises` | 同号 `src` |
| P0409-08 | `If neither are the case` | 同号 `src` |
| P0409-09 | `We assign the folio flag PG_uptodate` | 同号 `src` |
| P0409-10 | `The page at this stage will be locked` | 同号 `src` |
| P0409-11 | `6.7 Non-anonymous shared write fault` | 同号 `src` |
| P0409-12 | `When a non-anonymous page faults` | 同号 `src`；跨页续 P0410-01 |

## PDF 物理页 410

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0410-01 | `not been read faulted before` | 同号 `src`；续 P0409-12；提取器误标标题 |
| P0410-02 | Listing 6-30, lines 4574–4607 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0410-03 | `Listing 6-30: mm/memory.c: do_shared_fault()` | 同号 `src` |
| P0410-04 | `As with the other non-anonymous fault handlers` | 同号 `src` |

## PDF 物理页 411

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0411-01 | `Examining do_page_mkwrite()` | 同号 `src`；提取器误标标题 |
| P0411-02 | Listing 6-31, lines 2953–2986 | 同号 `src`；代码原文 |
| P0411-03 | `Listing 6-31: mm/memory.c: do_page_mkwrite()` | 同号 `src` |
| P0411-04 | `This allows an underlying filesystem` | 同号 `src` |
| P0411-05 | `This ultimately invokes the struct vm_area_struct` | 同号 `src`；提取器误置代码围栏 |
| P0411-06 | `After this we exit if an error is raised` | 同号 `src`；跨页续 P0412-01 |

## PDF 物理页 412

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0412-01 | `function returns 0 which indicates` | 同号 `src`；续 P0411-06 |
| P0412-02 | `The other difference between other fault handlers` | 同号 `src` |
| P0412-03 | `This is invoked with the folio locked` | 同号 `src` |
| P0412-04 | `6.8 Shared non-anonymous fault logic` | 同号 `src` |
| P0412-05 | `The non-anonymous fault handlers all share logic` | 同号 `src` |
| P0412-06 | `Let’s examine __do_fault()` | 同号 `src` |
| P0412-07 | Listing 6-32, lines 4142–4169 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 413

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0413-01 | Listing 6-32, lines 4170–4201 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0413-02 | `Listing 6-32: mm/memory.c: __do_fault()` | 同号 `src` |
| P0413-03 | `This logic begins with some careful handling` | 同号 `src` |
| P0413-04 | `Finally, we check whether the fault handler` | 同号 `src` |
| P0413-05 | `The intricacies of what is actually implemented` | 同号 `src` |
| P0413-06 | `Once the folio has been faulted in` | 同号 `src` |
| P0413-07 | Listing 6-33, lines 4330–4337 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 414

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0414-01 | Listing 6-33, lines 4338–4395 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 415

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0415-01 | Listing 6-33, lines 4396–4405 | 同号 `src`；代码原文 |
| P0415-02 | `Listing 6-33: mm/memory.c: finish_fault()` | 同号 `src` |
| P0415-03 | `We start by determining which field` | 同号 `src` |
| P0415-04 | `We then perform a careful check` | 同号 `src` |
| P0415-05 | `If the PTE has not yet been allocated` | 同号 `src` |
| P0415-06 | `With the PTE lock acquired` | 同号 `src` |
| P0415-07 | Listing 6-34, lines 4322–4328 | 同号 `src`；代码原文 |
| P0415-08 | `Listing 6-34: mm/memory.c: vmf_pte_changed()` | 同号 `src` |
| P0415-09 | `If an original PTE entry was stored` | 同号 `src` |
| P0415-10 | `If not, then the PTE table` | 同号 `src` |
| P0415-11 | `If nothing has changed beneath us` | 同号 `src` |

## PDF 物理页 416

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0416-01 | Listing 6-35, lines 4290–4320 | 同号 `src`；代码原文 |
| P0416-02 | `Listing 6-35: mm/memory.c: do_set_pte()` | 同号 `src` |
| P0416-03 | `For architectures that require it` | 同号 `src`；提取器误标标题 |
| P0416-04 | `Then arch_wants_old_prefaulted_pte()` | 同号 `src` |
| P0416-05 | `Similar to do_anonymous_page()` | 同号 `src` |
| P0416-06 | `Finally we differentiate between a MAP_PRIVATE` | 同号 `src`；跨页续 P0417-01 |

## PDF 物理页 417

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0417-01 | `via page_add_new_anon_rmap()` | 同号 `src`；续 P0416-06；提取器误标标题 |
| P0417-02 | `In the latter case the folio is added` | 同号 `src` |
| P0417-03 | `6.9 Write-protected page fault` | 同号 `src` |
| P0417-04 | `When a mapping exists on a write fault` | 同号 `src` |
| P0417-05 | Figure 6-4 flowchart | 同号 `src`；原页快照保留全部分支 |
| P0417-06 | `Figure 6-4: Simplified overview` | 同号 `src` |

## PDF 物理页 418

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0418-01 | `Note that the case of an attempted write access` | 同号 `src` |
| P0418-02 | `This function applies to both anonymous` | 同号 `src` |
| P0418-03 | `do_wp_page() is invoked with the PTE table` | 同号 `src` |
| P0418-04 | Listing 6-36, lines 3338–3389 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 419

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0419-01 | Listing 6-36, lines 3390–3434 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 420

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0420-01 | Listing 6-36, lines 3435–3480 | 同号 `src`；代码原文 |
| P0420-02 | `Listing 6-36: mm/memory.c: do_wp_page()` | 同号 `src` |
| P0420-03 | `This starts by asserting that` | 同号 `src` |

## PDF 物理页 421

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0421-01 | `Equally, if FAULT_FLAG_UNSHARE has not been specified` | 同号 `src` |
| P0421-02 | `Next, we obtain the struct page object` | 同号 `src` |
| P0421-03 | `However, if there is no copyable page mapped` | 同号 `src` |
| P0421-04 | `If there is no copyable page mapped` | 同号 `src` |
| P0421-05 | `Next we have separate handling` | 同号 `src` |
| P0421-06 | `6.9.1 Non-anonymous folios` | 同号 `src` |
| P0421-07 | `if we are unsharing` | 同号 `src` |
| P0421-08 | `Otherwise we check to see` | 同号 `src` |
| P0421-09 | `It might seem odd that a writable shared` | 同号 `src` |
| P0421-10 | `6.9.2 Anonymous folios` | 同号 `src` |
| P0421-11 | `Anonymous mappings ... comprise the bulk` | 同号 `src` |
| P0421-12 | `Examining this` | 同号 `src` |
| P0421-13 | `Anonymous exclusive folio` | 同号 `src` |

## PDF 物理页 422

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0422-01 | `Excessive folio references` | 同号 `src` |
| P0422-02 | `Non-LRU folio` | 同号 `src` |
| P0422-03 | `Excessive folio references again` | 同号 `src` |
| P0422-04 | `Free swap cache` | 同号 `src` |
| P0422-05 | `Final excessive folio references check` | 同号 `src` |
| P0422-06 | `Folio reuse` | 同号 `src` |

## PDF 物理页 423

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0423-01 | `6.9.3 Folio/PFN sharing` | 同号 `src` |
| P0423-02 | `When a non-anonymous or non-folio backed` | 同号 `src` |
| P0423-03 | `The primary reason that this kind of fault occurs` | 同号 `src` |
| P0423-04 | `Each ultimately invokes wp_page_reuse()` | 同号 `src` |
| P0423-05 | Listing 6-37, lines 3282–3302 | 同号 `src`；代码原文 |
| P0423-06 | `Listing 6-37: mm/memory.c: wp_pfn_shared()` | 同号 `src` |
| P0423-07 | `If there is no pfn_mkwrite handler` | 同号 `src` |
| P0423-08 | `If an error or VM_FAULT_NOPAGE` | 同号 `src` |

## PDF 物理页 424

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0424-01 | Listing 6-38, lines 3248–3280 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0424-02 | `Listing 6-38: mm/memory.c: finish_mkwrite_fault()` | 同号 `src` |
| P0424-03 | `For more details on the VM_MIXEDMAP` | 同号 `src`；提取器误标标题 |
| P0424-04 | `In the more common case of a shared` | 同号 `src` |
| P0424-05 | Listing 6-39, lines 3304–3307 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 425

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0425-01 | Listing 6-39, lines 3308–3336 | 同号 `src`；代码原文 |
| P0425-02 | `Listing 6-39: mm/memory.c: wp_page_shared()` | 同号 `src` |
| P0425-03 | `This maintains the same structure as wp_pfn_shared()` | 同号 `src` |
| P0425-04 | `If a page_mkwrite handler is in place` | 同号 `src` |
| P0425-05 | `Finally this handling invokes finish_mkwrite_fault()` | 同号 `src` |
| P0425-06 | `If the VMA does not require notifying` | 同号 `src` |

## PDF 物理页 426

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0426-01 | `Handling the fact that this mapping has now been marked dirty` | 同号 `src` |
| P0426-02 | Listing 6-40, lines 2988–3028 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 427

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0427-01 | Listing 6-40, lines 3029–3036 | 同号 `src`；代码原文 |
| P0427-02 | `Listing 6-40: mm/memory.c: fault_dirty_shared_page()` | 同号 `src` |
| P0427-03 | `This somewhat overlaps with the page cache logic` | 同号 `src` |
| P0427-04 | `The folio itself is set dirty` | 同号 `src`；原文 `address_mapping` 疑似与代码的 `address_space` 不一致，照录 |
| P0427-05 | `With this operation complete` | 同号 `src`；同上 |
| P0427-06 | `If there was no page_mkwrite handler` | 同号 `src` |
| P0427-07 | `Finally, if the folio was successfully dirtied` | 同号 `src` |
| P0427-08 | `We determine whether we can do so` | 同号 `src` |
| P0427-09 | Listing 6-41, lines 607–623 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 428

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0428-01 | Listing 6-41, lines 624–626 | 同号 `src`；代码原文 |
| P0428-02 | `Listing 6-41: mm/internal.h: maybe_unlock_mmap_for_io()` | 同号 `src` |
| P0428-03 | `We only drop the lock if retry is still permitted` | 同号 `src` |
| P0428-04 | `The mapping is pinned via its struct file vm_file` | 同号 `src` |
| P0428-05 | `If a file pin was acquired` | 同号 `src` |
| P0428-06 | `6.9.4 Page reuse` | 同号 `src` |
| P0428-07 | `When reusing a shared writeable` | 同号 `src` |
| P0428-08 | Listing 6-42, lines 3038–3060 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 429

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0429-01 | Listing 6-42, lines 3061–3071 | 同号 `src`；代码原文 |
| P0429-02 | `Listing 6-42: mm/memory.c: wp_page_reuse()` | 同号 `src` |
| P0429-03 | `The NUMA balancing logic tracks the last CPU` | 同号 `src` |
| P0429-04 | `The flush_cache_page() and update_mmu_cache()` | 同号 `src` |
| P0429-05 | `A new PTE entry is derived` | 同号 `src` |
| P0429-06 | `The flags are updated by ptep_set_access_flags()` | 同号 `src`；提取器误标标题 |
| P0429-07 | `6.9.5 Folio copying` | 同号 `src` |
| P0429-08 | `If all else has failed` | 同号 `src` |
| P0429-09 | Listing 6-43, lines 3073–3083 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 430

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0430-01 | Listing 6-43, lines 3084–3137 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 431

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0431-01 | Listing 6-43, lines 3144–3147 | 同号 `src`；代码原文 |
| P0431-02 | `Listing 6-43: mm/memory.c: wp_page_copy() folio copying` | 同号 `src` |
| P0431-03 | `The function is called with a reference` | 同号 `src` |
| P0431-04 | `At this stage, the folio being copied to` | 同号 `src` |
| P0431-05 | `As a result, we must allocated` | 同号 `src` |
| P0431-06 | `Next, we perform the actual copy` | 同号 `src` |
| P0431-07 | `Otherwise, we allocate a new folio` | 同号 `src` |
| P0431-08 | `The __wp_page_copy_user() function is trivial` | 同号 `src` |
| P0431-09 | `Next we handle updating the PTE` | 同号 `src` |
| P0431-10 | `Examining the remaining logic` | 同号 `src` |
| P0431-11 | Listing 6-44, lines 3148–3157 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 432

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0432-01 | Listing 6-44, lines 3158–3201 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 433

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0433-01 | Listing 6-44, lines 3202–3246 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0433-02 | `Listing 6-44: mm/memory.c: wp_page_copy()` | 同号 `src` |
| P0433-03 | `Given that we previously dropped the PTE` | 同号 `src` |

## PDF 物理页 434

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0434-01 | `On x86-64 we do not need to flush` | 同号 `src` |
| P0434-02 | `If we aren’t simply unsharing` | 同号 `src` |
| P0434-03 | `Next we reach more nuanced logic` | 同号 `src` |
| P0434-04 | `We start by invoking ptep_clear_flush_notify()` | 同号 `src` |
| P0434-05 | Listing 6-45, lines 91–100 | 同号 `src`；代码原文 |
| P0434-06 | `Listing 6-45: mm/pgtable-generic.c` | 同号 `src` |
| P0434-07 | `This clears the PTE via ptep_get_and_clear()` | 同号 `src` |
| P0434-08 | `We then determine whether the PTE was accessible` | 同号 `src` |
| P0434-09 | Listing 6-46, lines 747–757 | 同号 `src`；代码原文 |
| P0434-10 | `Listing 6-46: arch/x86/include/asm/pgtable.h` | 同号 `src` |

## PDF 物理页 435

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0435-01 | `If the PTE entry was marked present` | 同号 `src` |
| P0435-02 | `Finally, if we do need to flush` | 同号 `src` |
| P0435-03 | `Once this operation is complete` | 同号 `src` |
| P0435-04 | `This means that we can now simply set` | 同号 `src` |
| P0435-05 | `We proceed by adding the new anonymous folio` | 同号 `src` |
| P0435-06 | `We set the PTE entry via set_pte_at_notify()` | 同号 `src` |
| P0435-07 | `Afterwards we have some careful logic` | 同号 `src` |
| P0435-08 | `Finally the new_page local variable` | 同号 `src` |
| P0435-09 | `Once this is complete, we ultimately reduce` | 同号 `src` |
| P0435-10 | `Otherwise, for example if the PTE has been changed` | 同号 `src` |
| P0435-11 | `We additionally unlock the PTE` | 同号 `src` |
| P0435-12 | `Finally, if a page was copied` | 同号 `src` |
| P0435-13 | `6.10 Stack expansion` | 同号 `src` |
| P0435-14 | `In do_user_addr_fault(), if a struct vm_area_struct` | 同号 `src`；跨页续 P0436-01 |

## PDF 物理页 436

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0436-01 | `which possesses the VM_GROWSDOWN flag` | 同号 `src`；续 P0435-14；提取器误标标题 |
| P0436-02 | `In Linux, stacks automatically expand` | 同号 `src` |
| P0436-03 | `This in turn invokes expand_downwards()` | 同号 `src` |
| P0436-04 | Listing 6-47, lines 2438–2474 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 437

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0437-01 | Listing 6-47, lines 2475–2513 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0437-02 | `Listing 6-47: mm/mmap.c: expand_downwards()` | 同号 `src` |
| P0437-03 | `We start by examining the nearest VMA` | 同号 `src` |

## PDF 物理页 438

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0438-01 | `We then ensure that a struct anon_vma` | 同号 `src` |
| P0438-02 | `If it has not, then we first check` | 同号 `src` |
| P0438-03 | `Next, we perform checks to ensure` | 同号 `src` |
| P0438-04 | `If this is permitted, we then perform` | 同号 `src` |
| P0438-05 | `We update the mm_struct->stack_vm` | 同号 `src` |
| P0438-06 | `This is needed because the entries` | 同号 `src` |
| P0438-07 | `We then adjust the vm_start` | 同号 `src` |
| P0438-08 | `The VMA has its subtree gap calculation` | 同号 `src` |
| P0438-09 | `Returning to acct_stack_growth()` | 同号 `src` |
| P0438-10 | Listing 6-48, lines 2307–2318 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 439

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0439-01 | Listing 6-48, lines 2319–2344 | 同号 `src`；代码原文 |
| P0439-02 | `Listing 6-48: mm/mmap.c: acct_stack_growth()` | 同号 `src` |
| P0439-03 | `The first check is whether the address space limit` | 同号 `src` |
| P0439-04 | `Net, we explicitly ensure that the stack` | 同号 `src` |
| P0439-05 | `Finally, security_vm_enough_memory_mm()` | 同号 `src` |
| P0439-06 | `6.11 Userland bad area handling` | 同号 `src` |
| P0439-07 | `All accesses to incorrect areas` | 同号 `src` |
| P0439-08 | `Examining this function` | 同号 `src`；提取器误标标题 |
| P0439-09 | Listing 6-49, lines 799–812 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 440

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0440-01 | Listing 6-49, lines 813–849 | 同号 `src`；代码原文 |
| P0440-02 | `Listing 6-49: arch/x86/mm/fault.c` | 同号 `src` |
| P0440-03 | `We start by considering an edge case` | 同号 `src` |
| P0440-04 | `We make sure for the rest of the handling` | 同号 `src`；跨页续 P0441-01 |

## PDF 物理页 441

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0441-01 | `two very specific cases` | 同号 `src`；续 P0440-04 |
| P0441-02 | `The reported error is adjusted` | 同号 `src` |
| P0441-03 | Listing 6-50, lines 605–619 | 同号 `src`；代码原文 |
| P0441-04 | `Listing 6-50: arch/x86/mm/fault.c` | 同号 `src` |
| P0441-05 | `We check whether we need to perform a fixup` | 同号 `src` |
| P0441-06 | `If unhandled segfaults are set to be displayed` | 同号 `src` |
| P0441-07 | Listing 6-51, lines 763–777 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 442

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0442-01 | Listing 6-51, lines 778–788 | 同号 `src`；代码原文 |
| P0442-02 | `Listing 6-51: arch/x86/mm/fault.c` | 同号 `src` |
| P0442-03 | `The architecture-specific struct thread_struct` | 同号 `src`；原文 `struct task_sched->thread` 疑似笔误，照录 |
| P0442-04 | `The signal is then transmitted` | 同号 `src` |
| P0442-05 | `Finally, local IRQs are disabled` | 同号 `src` |
| P0442-06 | `6.12 Special mappings` | 同号 `src` |
| P0442-07 | `Some userland mappings are deemed special` | 同号 `src` |
| P0442-08 | `For modern architectures a user-definable page table flag` | 同号 `src` |
| P0442-09 | `There are broadly two forms of special mappings` | 同号 `src` |
| P0442-10 | `The vm_normal_page() function is used` | 同号 `src` |
| P0442-11 | Listing 6-52, lines 570–573 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 443

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0443-01 | Listing 6-52, lines 574–617 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 444

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0444-01 | Listing 6-52, lines 618–673 | 同号 `src`；代码原文 |
| P0444-02 | `Listing 6-52: mm/memory.c: vm_normal_page()` | 同号 `src` |
| P0444-03 | `This will return NULL in the case` | 同号 `src` |
| P0444-04 | `The VM_MIXEDMAP variant` | 同号 `src` |
| P0444-05 | `We will not examine VM_MIXEDMAP mappings` | 同号 `src` |
| P0444-06 | `The VM_PFNMAP approach` | 同号 `src` |
| P0444-07 | Listing 6-53, lines 2471–2474 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 445

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0445-01 | Listing 6-53, lines 2475–2521 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 446

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0446-01 | Listing 6-53, lines 2522–2526 | 同号 `src`；代码原文 |
| P0446-02 | `Listing 6-53: mm/memory.c: remap_pfn_range_notrack()` | 同号 `src` |
| P0446-03 | `This walks the page tables of the userland mappings` | 同号 `src` |
| P0446-04 | `When a Copy on Write fault occurs` | 同号 `src` |
| P0446-05 | Listing 6-54, lines 2844–2897 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 447

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0447-01 | Listing 6-54, lines 2898–2937 | 同号 `src`；代码原文 |
| P0447-02 | `Listing 6-54: mm/memory.c: __wp_page_copy_user()` | 同号 `src` |
| P0447-03 | `This is also used for non-special mapping copying` | 同号 `src` |
| P0447-04 | `In order to perform the Copy On Write` | 同号 `src`；跨页续 P0448-01；提取器误标标题 |

## PDF 物理页 448

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0448-01 | `PFN set) into the newly allocated page` | 同号 `src`；续 P0447-04 |
| P0448-02 | `If the copy fails` | 同号 `src` |
| P0448-03 | `We have moved quickly through this topic` | 同号 `src` |

## PDF 物理页 449

PDF 原页经 `pdftotext` 核实仅有运行页眉，没有正文源单元。
