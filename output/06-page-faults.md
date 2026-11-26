<!-- page: 360 -->

# 6

## 缺页异常

在 Linux 中，用户态内存的实际物理分配并非发生在映射时，而是发生在访问该内存时触发的缺页异常时。当用户尝试访问的虚拟内存没有有效的页表映射，或者页表映射不允许所尝试的操作（例如，向只读映射进行写入）时，就会引发缺页异常。本章将详细考察这一机制。

缺页异常本身是由于计算机的内存管理单元（Memory Management Unit, MMU）检测到无效访问而产生的。内核可以指示硬件在发生这种情况时调用其处理程序，并且现代硬件允许在认为该访问是有效的情况下修正映射，即“修复”缺页异常。

当缺页异常发生在包含于有效映射内的地址时，内核能够通过执行该内存的物理分配并更新页表映射以正确引用它，从而为这段内存提供“支撑”（back）。这样做被称为按需分页（demand paging），因为内存的实际分配是按需发生的，而不是在映射时发生的。

当这种情况发生时，这些页被称为“缺页调入”（faulted in）（我们可以进一步细分为“读缺页”和“写缺页”）。请注意，一个页

<!-- page: 361 -->

在使用 mmap() 并通过 MAP_POPULATE 标志时，缺页可以被预先触发。从内核的角度来看，这等价于将它们写入调入。

缺页异常机制允许将用户态内存的映射与物理内存的分配以及建立指向它的页表映射这两者解耦——对于用户态内存而言，使其有效所需的一切仅仅是该范围包含在具有适当标志的虚拟内存区域（VMA）中。

大致来说，有两种类型的缺页异常——一种是由匿名映射引起的，另一种是由文件支持的映射引起的。它们各自具有不同的语义，前者分配物理内存来支撑它们，后者检查页缓存以查看文件是否已经可用，如果可用则映射到该文件，如果不可用则调用文件系统功能将数据放入页缓存后再进行映射。

复杂性围绕交换空间、页迁移和 NUMA 平衡产生，每一种都会导致在缺页异常时采取特定操作，然而对这些的讨论被推迟到各自的章节中。

当涉及到架构特定的功能时，我们必须谈论特定的架构，否则讨论该主题很快就会变得不切实际。

## 6.1 硬件缺页异常处理

不同实现在处理硬件缺页异常方面存在差异，但在处理之后，它们都共享通用的缺页异常处理代码。

我们在图 6-1 中考察了 x86-64 如何从 x86-64 硬件缺页异常调用通用的缺页异常处理逻辑。

![Vector illustrations or tables on PDF page 361](../images/page-0361-vector-snapshot.png)

<!-- page: 362 -->

```text
handle_page_fault()
```

Yes No

```text
do_kern_addr_fault()                    Kernel address?                    do_user_addr_fault()
```

Spurious?

Kernel exec fault?

Otherwise Yes

No

```text
If spurious_kernel_fault()
```

Yes

Ignore Bad area handling

Reserved bit fault?

Yes

No

No Yes

Yes

```text
access_error()?
expand_stack()?                        Faults off/no mm?
Lock mm->mmap_lock  No
Yes
```

No

```text
find_vma()
```

Found?

No

```text
Lock mm->mmap_lock
```

From figure 6-2 (retry)

```text
handle_mm_fault()
```

To figure 6-3

Figure 6-1: Overview of x86-64 hardware page faulting

x86-64 架构在 exc_page_fault() 中定义了硬件缺页异常的处理程序，该处理程序进而调用 handle_page_fault()，如清单 6-1 所示。

```text
1475 static __always_inline void
1476 handle_page_fault(struct pt_regs *regs, unsigned long error_code,
1477                                unsigned long address)
1478 {
...
1484          /* Was the fault on kernel-controlled part of the address space? */
1485          if (unlikely(fault_in_kernel_space(address))) {
1486                  do_kern_addr_fault(regs, error_code, address);
1487          } else {
1488                  do_user_addr_fault(regs, error_code, address);
1489                    /*
1490                   * User address page fault handling might have reenabled
1491                   * interrupts. Fixing up all potential exit points of
1492                   * do_user_addr_fault() and its leaf functions is just not
1493                   * doable w/o creating an unholy mess or turning the code
1494                   * upside down.
```

![Vector illustrations or tables on PDF page 362](../images/page-0362-vector-snapshot.png)

<!-- page: 363 -->

```text
1495                     */
1496                  local_irq_disable();
1497           }
1498 }
Listing 6-1: arch/x86/mm/fault.c: handle_page_fault()
```

我们首先通过 fault_in_kernel_space() 确定缺页异常是否发生在内核空间，然后使用此结果来确定调用 do_kern_addr_fault() 还是 do_user_addr_fault()。

### 6.1.1 内核缺页异常

首先，我们将考察虚拟地址空间中内核部分发生的缺页异常是如何被处理的。用户空间通常可用的功能，例如缺页时调入页，在内核中是不可用的，因此大多数情况下，内核地址中的缺页异常表明处于错误状态，但也有一些例外情况。

无论如何，这要求与用户态缺页异常完全不同的处理方式，该处理由 `fault_in_kernel_space()` 完成，如清单 6-2 所示。

```text
1128 bool fault_in_kernel_space(unsigned long address)
1129 {
1130           /*
1131           * On 64-bit systems, the vsyscall page is at an address above
1132           * TASK_SIZE_MAX, but is not considered part of the kernel
1133           * address space.
1134            */
1135          if (IS_ENABLED(CONFIG_X86_64) && is_vsyscall_vaddr(address))
1136                  return false;
1137
1138          return address >= TASK_SIZE_MAX;
1139 }
Listing 6-2: arch/x86/mm/fault.c: fault_in_kernel_space()
```

首先，它通过 `is_vsyscall_vaddr()` 检查缺页异常是否针对传统的 vsyscall 页。这是一个内存页，名义上被映射到用户空间以提高某些系统调用的性能，然而由于安全顾虑，此功能通常被禁用或模拟（通过 `CONFIG_X86_VSYSCALL_EMULATION`）。

否则，它只是检查虚拟地址是否等于或超过 `TASK_SIZE_MAX`，后者是用户态内存范围之外的第一个地址。

内核地址空间中的缺页异常由 `do_kern_addr_fault()` 处理（省略无关的 32 位和 kprobe 情况），如清单 6-3 所示。

```text
1141 /*
1142   * Called for all faults where 'address' is part of the kernel address
```

<!-- page: 364 -->

```text
1143   * space.  Might get called for faults that originate from *code* that
1144   * ran in userspace or the kernel.
1145   */
1146 static void
1147 do_kern_addr_fault(struct pt_regs *regs, unsigned long hw_error_code,
1148                     unsigned long address)
1149 {
...
1191          /* Was the fault spurious, caused by lazy TLB invalidation? */
1192          if (spurious_kernel_fault(hw_error_code, address))
1193                  return;
...
1199           /*
1200           * Note, despite being a "bad area", there are quite a few
1201           * acceptable reasons to get here, such as erratum fixups
1202           * and handling kernel code that can fault, like get_user().
1203            *
1204           * Don't take the mm semaphore here. If we fixup a prefetch
1205           * fault we could otherwise deadlock:
1206            */
1207          bad_area_nosemaphore(regs, hw_error_code, address);
1208 }
Listing 6-3: arch/x86/mm/fault.c: do_kern_addr_fault()
```

首先，我们确定内核缺页异常是否是虚假的——也就是说，由于懒惰 TLB（快表），内核 TLB 项被允许变得陈旧，这意味着由于 TLB 项的存在，可能会发生对写保护或执行保护内存区域的无效访问（参见第 7.1 节）。

**注意** 转换后备缓冲器（Translation Lookaside Buffer, TLB）是虚拟地址和物理地址之间的关键硬件缓存，用于避免每次内存访问都需要遍历页表。

因此，如果内核尝试写入只读内存或在 NX（不可执行）内存中执行，我们必须检查页表项是否实际上允许此操作，尽管发生了缺页异常。我们在 `spurious_kernel_fault()` 中执行此操作，如清单 6-4 所示。

```text
985  /*
986   * Handle a spurious fault caused by a stale TLB entry.
987   *
988   * This allows us to lazily refresh the TLB when increasing the
989   * permissions of a kernel page (RO -> RW or NX -> X).  Doing it
990   * eagerly is very expensive since that implies doing a full
991   * cross-processor TLB flush, even if no stale TLB entries exist
992   * on other processors.
993   *
994   * Spurious faults may only occur if the TLB contains an entry with
```

<!-- page: 365 -->

```text
995   * fewer permission than the page table entry.  Non-present (P = 0)
996   * and reserved bit (R = 1) faults are never spurious.
997   *
998   * There are no security implications to leaving a stale TLB when
999   * increasing the permissions on a page.
1000   *
1001   * Returns non-zero if a spurious fault was handled, zero otherwise.
1002   *
1003   * See Intel Developer's Manual Vol 3 Section 4.10.4.3, bullet 3
1004   * (Optional Invalidation).
1005   */
1006 static noinline int
1007 spurious_kernel_fault(unsigned long error_code, unsigned long address)
1008 {
1009          pgd_t *pgd;
1010          p4d_t *p4d;
1011          pud_t *pud;
1012          pmd_t *pmd;
1013          pte_t *pte;
1014          int ret;
1015
1016           /*
1017           * Only writes to RO or instruction fetches from NX may cause
1018           * spurious faults.
1019            *
1020           * These could be from user or supervisor accesses but the TLB
1021           * is only lazily flushed after a kernel mapping protection
1022           * change, so user accesses are not expected to cause spurious
1023           * faults.
1024            */
1025          if (error_code != (X86_PF_WRITE | X86_PF_PROT) &&
1026              error_code != (X86_PF_INSTR | X86_PF_PROT))
1027                  return 0;
1028
1029          pgd = init_mm.pgd + pgd_index(address);
1030          if (!pgd_present(*pgd))
1031                  return 0;
1032
1033          p4d = p4d_offset(pgd, address);
1034          if (!p4d_present(*p4d))
1035                  return 0;
1036
1037          if (p4d_large(*p4d))
1038                  return spurious_kernel_fault_check(error_code, (pte_t *) p4d);
1039
1040          pud = pud_offset(p4d, address);
1041          if (!pud_present(*pud))
```

<!-- page: 366 -->

```text
1042                  return 0;
1043
1044          if (pud_large(*pud))
1045                  return spurious_kernel_fault_check(error_code, (pte_t *) pud);
1046
1047          pmd = pmd_offset(pud, address);
1048          if (!pmd_present(*pmd))
1049                  return 0;
1050
1051          if (pmd_large(*pmd))
1052                  return spurious_kernel_fault_check(error_code, (pte_t *) pmd);
1053
1054          pte = pte_offset_kernel(pmd, address);
1055          if (!pte_present(*pte))
1056                  return 0;
1057
1058          ret = spurious_kernel_fault_check(error_code, pte);
1059          if (!ret)
1060                  return 0;
1061
1062           /*
1063           * Make sure we have permissions in PMD.
1064           * If not, then there's a bug in the page tables:
1065            */
1066          ret = spurious_kernel_fault_check(error_code, (pte_t *) pmd);
1067          WARN_ONCE(!ret, "PMD has incorrect permission bits\n");
1068
1069          return ret;
1070 }
Listing 6-4: arch/x86/mm/fault.c: spurious_kernel_fault()
```

这简单地遍历页表，检查每个页表级别是否存在，如果存在，则检查它是否可能是大页（有关此主题的更多信息，请参见大页章节），检查大页项（相当于页表项）是否有效；否则（如果页表映射存在），则到达页表项本身并在那里执行此检查。

### 针对 PTE 存在一项额外的检查，以防 PMD 设置了错误的权限，作为额外的错误检查。

### 如清单 6-5 所示，这些检查中的每一项均由 spurious_kernel_fault_check() 执行。

```text
974  static int spurious_kernel_fault_check(unsigned long error_code, pte_t *pte)
975  {
976          if ((error_code & X86_PF_WRITE) && !pte_write(*pte))
977                  return 0;
978
979          if ((error_code & X86_PF_INSTR) && !pte_exec(*pte))
980                  return 0;
```

<!-- page: 367 -->

```text
981
982          return 1;
983  }
Listing 6-5: arch/x86/mm/fault.c: spurious_kernel_fault_check()
```

这仅仅是检查 PTE（或 PTE 等效物）页表项是否确实与缺页异常相匹配，其中 X86_PF_WRITE 和 X86_PF_INSTR 是缺页异常错误码，分别代表对只读内存的写入以及对 NX 内存中代码的执行，并通过 pte_write() 和 pte_exec() 进行检查。

回到 do_kern_addr_fault()，如果该异常并非虚假的，我们将调用 bad_area_nosemaphore()，该函数用于处理在未持有 struct mm_struct->mmap_lock 信号量时发生的无效内存访问。进而，如清单 6-6 所示，它会调用 __bad_area_nosemaphore()，并将信号错误设置为 SEGV_MAPERR。

```text
799  static void
800  __bad_area_nosemaphore(struct pt_regs *regs, unsigned long error_code,
801                         unsigned long address, u32 pkey, int si_code)
802  {
803          struct task_struct *tsk = current;
804
805          if (!user_mode(regs)) {
806                  kernelmode_fixup_or_oops(regs, error_code, address,
807                                           SIGSEGV, si_code, pkey);
808                  return;
809           }
810
...
849  }
Listing 6-6: arch/x86/mm/fault.c: Kernel handling in __bad_area_nosemaphore()
```

请注意，我们省略了此函数的用户态处理部分，我们将在第 6.11 节中讨论。如清单 6-7 所示，它会传递到 kernelmode_fixup_or_oops()。

```text
711  static noinline void
712  kernelmode_fixup_or_oops(struct pt_regs *regs, unsigned long error_code,
713                           unsigned long address, int signal, int si_code,
714                           u32 pkey)
715  {
716          WARN_ON_ONCE(user_mode(regs));
717
718          /* Are we prepared to handle this kernel fault? */
719          if (fixup_exception(regs, X86_TRAP_PF, error_code, address)) {
720                    /*
721                   * Any interrupt that takes a fault gets the fixup. This makes
722                   * the below recursive fault logic only apply to a faults from
```

<!-- page: 368 -->

```text
723                   * task context.
724                     */
725                  if (in_interrupt())
726                          return;
727
728                    /*
729                   * Per the above we're !in_interrupt(), aka. task context.
730                     *
731                   * In this case we need to make sure we're not recursively
732                   * faulting through the emulate_vsyscall() logic.
733                     */
734                  if (current->thread.sig_on_uaccess_err && signal) {
735                          sanitize_error_code(address, &error_code);
736
737                          set_signal_archinfo(address, error_code);
738
739                          if (si_code == SEGV_PKUERR) {
740                                  force_sig_pkuerr((void __user *)address, pkey)
;
741                          } else {
742                                  /* XXX: hwpoison faults will set the wrong
code. */
743                                  force_sig_fault(signal, si_code, (void __user
*)address);
744                            }
745                    }
746
747                    /*
748                   * Barring that, we can do the fixup and be happy.
749                     */
750                  return;
751           }
752
753           /*
754           * AMD erratum #91 manifests as a spurious page fault on a PREFETCH
755           * instruction.
756            */
757          if (is_prefetch(regs, error_code, address))
758                  return;
759
760          page_fault_oops(regs, error_code, address);
761  }
Listing 6-7: arch/x86/mm/fault.c: kernelmode_fixup_or_oops()
```

首先，我们通过 fixup_exception() 检查是否正在修复来自内核 uaccess 接口的异常。第 8.1.1 节将对此进行详细说明，但简而言之——这是一种内核访问用户态映射的方式

<!-- page: 369 -->

直接地，即通过简单地访问用户态虚拟地址，但这只能在内核中某些指定的位置执行，以应对未处理的缺页异常。

如果我们确实正在修复（在我们这里考察的情况下并非如此——因为该异常发生在内核地址，而非用户态），那么不会导致 oops，并且我们执行另一项特定检查——如果我们不在中断上下文中，且当前 struct task_struct->thread 架构特定的线程信息状态结构体 struct thread_struct 的 sig_on_uaccess_err 标志已设置，并且指定了一个信号，则发送该信号。

最后，我们涵盖一个 AMD 虚假缺页异常的边缘情况，然后接受这是一个无效访问，因此必须引发内核 oops，并调用 page_fault_oops()。

**注意** 内核 oops 意味着内核中发生了严重错误。在通常情况下，它只会导致正在运行的用户态进程被 SIGKILL 终止，并向内核日志报告一条消息；然而，如果这是一个内核线程，或者在其他情况下（例如设置了可调参数 kernel.panic_on_oops），这将导致内核恐慌（kernel panic），即内核完全停止运行。

查看 Listing 6-8 中所示的 page_fault_oops()。

```text
631  static noinline void
632  page_fault_oops(struct pt_regs *regs, unsigned long error_code,
633                  unsigned long address)
634  {
635  #ifdef CONFIG_VMAP_STACK
636          struct stack_info info;
637  #endif
638          unsigned long flags;
639          int sig;
640
641          if (user_mode(regs)) {
642                    /*
643                   * Implicit kernel access from user mode?  Skip the stack
644                   * overflow and EFI special cases.
645                     */
646                  goto oops;
647           }
648
649  #ifdef CONFIG_VMAP_STACK
650           /*
651           * Stack overflow?  During boot, we can fault near the initial
652           * stack in the direct map, but that's not an overflow -- check
653           * that we're in vmalloc space to avoid this.
654            */
655          if (is_vmalloc_addr((void *)address) &&
656              get_stack_guard_info((void *)address, &info)) {
657                    /*
```

<!-- page: 370 -->

```text
658                   * We're likely to be running with very little stack space
659                   * left.  It's plausible that we'd hit this condition but
660                   * double-fault even before we get this far, in which case
661                   * we're fine: the double-fault handler will deal with it.
662                     *
663                   * We don't want to make it all the way into the oops code
664                   * and then double-fault, though, because we're likely to
665                   * break the console driver and lose most of the stack dump.
666                     */
667                  call_on_stack(__this_cpu_ist_top_va(DF) - sizeof(void*),
668                                handle_stack_overflow,
669                                ASM_CALL_ARG3,
670                                , [arg1] "r" (regs), [arg2] "r" (address), [arg3
] "r" (&info));
671
672                  unreachable();
673           }
674  #endif
675
676           /*
677           * Buggy firmware could access regions which might page fault.  If
678           * this happens, EFI has a special OOPS path that will try to
679           * avoid hanging the system.
680            */
681          if (IS_ENABLED(CONFIG_EFI))
682                  efi_crash_gracefully_on_page_fault(address);
683
684          /* Only not-present faults should be handled by KFENCE. */
685          if (!(error_code & X86_PF_PROT) &&
686              kfence_handle_page_fault(address, error_code & X86_PF_WRITE, regs)
)
687                  return;
688
689  oops:
690           /*
691           * Oops. The kernel tried to access some bad page. We'll have to
692           * terminate things with extreme prejudice:
693            */
694          flags = oops_begin();
695
696          show_fault_oops(regs, error_code, address);
697
698          if (task_stack_end_corrupted(current))
699                  printk(KERN_EMERG "Thread overran stack, or stack corrupted\n"
);
700
701          sig = SIGKILL;
```

<!-- page: 371 -->

```text
702          if (__die("Oops", regs, error_code))
703                  sig = 0;
704
705          /* Executive summary in case the body of the oops scrolled away */
706          printk(KERN_DEFAULT "CR2: %016lx\n", address);
707
708          oops_end(flags, regs, sig);
709  }
Listing 6-8: arch/x86/mm/fault.c: page_fault_oops()
```

请注意，此函数是专门为对内核映射的无效访问而显式调用的。如果处于内核上下文，它会执行几项特定检查；如果是在用户态尝试访问内核内存，则这些检查会被跳过：

- 这是是否是由于触及“保护页”（guard page）而导致的栈溢出？（即映射了一个页，使得在栈下方立即触发异常，从而可以检测到这种情况）。如果我们使用 vmalloc 内核栈（这使得检测这种情况变得容易，而使用直接映射的内核栈则更难跟踪此条件）。

- 如果内核通过 CONFIG_EFI 启用了 EFI，则针对有缺陷的固件执行特定处理。

- 最后，如果启用了 kfence 处理（通过 CONFIG_KFENCE），则如果该异常是由于内存不存在（not present）引起的，则让此逻辑处理该异常。

在这些检查完成后，我们执行 oops 本身，更新内核日志，并通过 oops_begin()、show_fault_oops()、__die() 和 oops_end() 执行普通的内核 oops 处理（此主题超出了本书的范围）。

### 6.1.2 用户态缺页异常

现在让我们来看看用户态的情况——请注意，当访问用户态地址时，无论是在用户态还是内核态，都会调用此路径。这在 do_user_addr_fault() 中处理。

让我们首先检查此函数执行的初始检查（省略超出范围的 kprobe 和 SMAP 处理），如清单 6-9 所示。

```text
1219 static inline
1220 void do_user_addr_fault(struct pt_regs *regs,
1221                          unsigned long error_code,
1222                          unsigned long address)
1223 {
1224          struct vm_area_struct *vma;
1225          struct task_struct *tsk;
1226          struct mm_struct *mm;
1227          vm_fault_t fault;
1228          unsigned int flags = FAULT_FLAG_DEFAULT;
1229
```

<!-- page: 372 -->

```text
1230          tsk = current;
1231          mm = tsk->mm;
1232
1233          if (unlikely((error_code & (X86_PF_USER | X86_PF_INSTR)) ==
X86_PF_INSTR)) {
1234                    /*
1235                   * Whoops, this is kernel mode code trying to execute from
1236                   * user memory.  Unless this is AMD erratum #93, which
1237                   * corrupts RIP such that it looks like a user address,
1238                   * this is unrecoverable.  Don't even try to look up the
1239                   * VMA or look for extable entries.
1240                     */
1241                  if (is_errata93(regs, address))
1242                          return;
1243
1244                  page_fault_oops(regs, error_code, address);
1245                  return;
1246           }
1247
...
1252           /*
1253           * Reserved bits are never expected to be set on
1254           * entries in the user portion of the page tables.
1255            */
1256          if (unlikely(error_code & X86_PF_RSVD))
1257                  pgtable_bad(regs, error_code, address);
...
1277           /*
1278           * If we're in an interrupt, have no user context or are running
1279           * in a region with pagefaults disabled then we must not take the
fault
1280            */
1281          if (unlikely(faulthandler_disabled() || !mm)) {
1282                  bad_area_nosemaphore(regs, error_code, address);
1283                  return;
1284           }
1285
1286           /*
1287           * It's safe to allow irq's after cr2 has been saved and the
1288           * vmalloc fault has been handled.
1289            *
1290           * User-mode registers count as a user access even for any
1291           * potential system fault or CPU buglet:
1292            */
1293          if (user_mode(regs)) {
1294                  local_irq_enable();
1295                  flags |= FAULT_FLAG_USER;
```

<!-- page: 373 -->

```text
1296          } else {
1297                  if (regs->flags & X86_EFLAGS_IF)
1298                          local_irq_enable();
1299           }
1300
1301          perf_sw_event(PERF_COUNT_SW_PAGE_FAULTS, 1, regs, address);
1302
1303          if (error_code & X86_PF_WRITE)
1304                  flags |= FAULT_FLAG_WRITE;
1305          if (error_code & X86_PF_INSTR)
1306                  flags |= FAULT_FLAG_INSTRUCTION;
1307
1308 #ifdef CONFIG_X86_64
1309           /*
1310           * Faults in the vsyscall page might need emulation.  The
1311           * vsyscall page is at a high address (>PAGE_OFFSET), but is
1312           * considered to be part of the user address space.
1313            *
1314           * The vsyscall page does not have a "real" VMA, so do this
1315           * emulation before we go searching for VMAs.
1316            *
1317           * PKRU never rejects instruction fetches, so we don't need
1318           * to consider the PF_PK bit.
1319            */
1320          if (is_vsyscall_vaddr(address)) {
1321                  if (emulate_vsyscall(error_code, regs, address))
1322                          return;
1323           }
1324 #endif
Listing 6-9: arch/x86/mm/fault.c: do_user_addr_fault() Initial checks
```

### 逻辑如下：

- 检查该异常是否源自内核（通过错误码未设置 X86_PF_USER 来指示）且正在尝试执行代码（通过 X86_PF_INSTR 来指示）。这是绝对不允许的——在任何情况下，内核模式都不应尝试从用户态执行代码，尤其是在这导致缺页异常时。

### - 如果错误码指示某个页表项翻转了保留位，则通过 pgtable_bad() 触发 oops。

- 如果缺页异常处理被禁用，或者我们处于原子上下文（例如在 IRQ 处理程序中），这由 faulthandler_disabled() 确定（该函数通过 in_atomic() 和 pagefault_disabled() 检查这两种情况），或者没有 struct mm_struct 上下文（例如这是一个经典的内核线程），那么我们不会处理该缺页异常，而是调用 bad_area_nosemaphore()。我们将在下文讨论各种用户态地址非法访问场景。

<!-- page: 374 -->

- 如果异常发生在用户模式，我们设置 FAULT_FLAG_USER 标志以指示这一点（关于缺页标志的更多信息见下文）。此外，我们会条件性地启用本地中断。中断处理超出了本书的范围。

- 在更新统计信息后，如果异常是写异常，则指定 FAULT_FLAG_WRITE；如果是执行异常，则指定 FAULT_FLAG_INSTRUCTION。

- 如果异常发生在传统的 vsyscall 页中，则在适当时提供对此的模拟。对此的讨论超出了本书的范围。

### 接下来，我们获取 struct mm_struct->mmap_lock 并调用如清单 6-10 所示的通用缺页异常处理逻辑。

```text
1326           /*
1327           * Kernel-mode access to the user address space should only occur
1328           * on well-defined single instructions listed in the exception
1329           * tables.  But, an erroneous kernel fault occurring outside one of
1330           * those areas which also holds mmap_lock might deadlock attempting
1331           * to validate the fault against the address space.
1332            *
1333           * Only do the expensive exception table search when we might be at
1334           * risk of a deadlock.  This happens if we
1335           * 1. Failed to acquire mmap_lock, and
1336           * 2. The access did not originate in userspace.
1337            */
1338          if (unlikely(!mmap_read_trylock(mm))) {
1339                  if (!user_mode(regs) && !search_exception_tables(regs->ip)) {
1340                            /*
1341                           * Fault from code in kernel from
1342                           * which we do not expect faults.
1343                              */
1344                          bad_area_nosemaphore(regs, error_code, address);
1345                          return;
1346                    }
1347 retry:
1348                  mmap_read_lock(mm);
1349          } else {
1350                    /*
1351                   * The above down_read_trylock() might have succeeded in
1352                   * which case we'll have missed the might_sleep() from
1353                   * down_read():
1354                     */
1355                  might_sleep();
1356           }
1357
1358          vma = find_vma(mm, address);
1359          if (unlikely(!vma)) {
1360                  bad_area(regs, error_code, address);
1361                  return;
```

<!-- page: 375 -->

```text
1362           }
1363          if (likely(vma->vm_start <= address))
1364                  goto good_area;
1365          if (unlikely(!(vma->vm_flags & VM_GROWSDOWN))) {
1366                  bad_area(regs, error_code, address);
1367                  return;
1368           }
1369          if (unlikely(expand_stack(vma, address))) {
1370                  bad_area(regs, error_code, address);
1371                  return;
1372           }
1373
1374           /*
1375           * Ok, we have a good vm_area for this memory access, so
1376           * we can handle it..
1377            */
1378 good_area:
1379          if (unlikely(access_error(error_code, vma))) {
1380                  bad_area_access_error(regs, error_code, address, vma);
1381                  return;
1382           }
1383
1384           /*
1385           * If for any reason at all we couldn't handle the fault,
1386           * make sure we exit gracefully rather than endlessly redo
1387           * the fault.  Since we never set FAULT_FLAG_RETRY_NOWAIT, if
1388           * we get VM_FAULT_RETRY back, the mmap_lock has been unlocked.
1389            *
1390           * Note that handle_userfault() may also release and reacquire
mmap_lock
1391           * (and not return with VM_FAULT_RETRY), when returning to userland to
1392           * repeat the page fault later with a VM_FAULT_NOPAGE retval
1393           * (potentially after handling any pending signal during the return to
1394           * userland). The return to userland is identified whenever
1395           * FAULT_FLAG_USER|FAULT_FLAG_KILLABLE are both set in flags.
1396            */
1397          fault = handle_mm_fault(vma, address, flags, regs);
Listing 6-10: arch/x86/mm/fault.c: do_user_addr_fault() fault handling
```

如果我们无法立即获取 struct mm_struct->mmap_lock，我们就进入一个非常具体的边缘情况——为了避免在内核 uaccess 处理中发生死锁（此时该锁可能已被持有），我们在此处执行昂贵的内核 search_exception_tables() 操作——如果此操作失败，则结束处理。如果我们能够获取该锁，那么只有当用户态缺页异常处理程序无法处理该异常时，才会执行此检查。有关 uaccess 的更多信息，请参见第 8.1.1 节。

<!-- page: 376 -->

现在，我们处于核心缺页异常处理逻辑中，持有 mm_struct 读锁，并准备继续执行通用的缺页异常逻辑。我们首先通过 find_vma() 找到 VMA（我们在第 4.4.5 节中对此进行了介绍），该函数确定第一个 vm_end 超过异常地址的 VMA。

一旦确定了哪个 VMA 满足此要求，我们必须通过检查异常地址是否位于其 vm_start 之上，来确定该异常地址是否位于该 VMA 内部。如果是，则情况良好，我们转到 good_area 以执行通用的缺页异常处理。

如果不是，我们检查这是否是一个向下增长的栈——对于地址有效且小于该 VMA 的 vm_start 的情况，它必须是向下增长的。我们通过 expand_stack() 执行此检查，该函数进而调用 expand_downwards()。有关此操作的详细分析，请参见第 6.10 节。

在移交给通用的页表处理程序之前，我们调用 access_error() 以确保对该 VMA 的访问确实是允许的（例如，写异常可能发生在写时复制映射上，但也可能发生在只读映射上，我们必须区分这两种情况）：

在移交给通用的缺页异常处理程序 handle_mm_fault() 之前，我们通过 access_error() 检查以确保这是一个有效的访问，如果访问正常则返回 0，否则返回 1（省略了超出范围的保护键和 SGX 检查），如清单 6-11 所示。

```text
1075 static inline int
1076 access_error(unsigned long error_code, struct vm_area_struct *vma)
1077 {
1078          /* This is only called for the current mm, so: */
1079          bool foreign = false;
...
1110          if (error_code & X86_PF_WRITE) {
1111                  /* write, present and write, not present: */
1112                  if (unlikely(!(vma->vm_flags & VM_WRITE)))
1113                          return 1;
1114                  return 0;
1115           }
1116
1117          /* read, present: */
1118          if (unlikely(error_code & X86_PF_PROT))
1119                  return 1;
1120
1121          /* read, not present: */
1122          if (unlikely(!vma_is_accessible(vma)))
1123                  return 1;
1124
1125          return 0;
1126 }
Listing 6-11: arch/x86/mm/fault.c: access_error()
```

<!-- page: 377 -->

### 在以下情况下，我们指示访问错误：

### - 该缺页异常是写缺页异常，但 VMA 不允许写入（因此确认这不是写时复制错误）。

### - 该缺页异常是保护缺页异常，即内存存在，但不允许读取。

- VMA 被指定为不可通过 vma_is_accessible() 访问（即 VM_ACCESS_FLAGS 中指定的标志均未设置 – 既没有 VM_READ，也没有 VM_WRITE 或 VM_EXEC）。

如果在任何时刻检测到非法访问，我们都会在 bad_area() 中处理此情况。我们将在第 6.11 节中详细研究这一点。在所有这些检查完成后，我们准备好执行通过 handle_mm_fault() 在所有架构之间共享的通用页表处理，请参阅第 6.2 节对此进行非常详细的分析！

最后，在缺页异常处理完成后，我们根据缺页异常的结果处理任何缺页后操作，如清单 6-12 所示。

```text
1399          if (fault_signal_pending(fault, regs)) {
1400                    /*
1401                   * Quick path to respond to signals.  The core mm code
1402                   * has unlocked the mm for us if we get here.
1403                     */
1404                  if (!user_mode(regs))
1405                          kernelmode_fixup_or_oops(regs, error_code, address,
1406                                                   SIGBUS, BUS_ADRERR,
1407                                                   ARCH_DEFAULT_PKEY);
1408                  return;
1409           }
1410
1411          /* The fault is fully completed (including releasing mmap lock) */
1412          if (fault & VM_FAULT_COMPLETED)
1413                  return;
1414
1415           /*
1416           * If we need to retry the mmap_lock has already been released,
1417           * and if there is a fatal signal pending there is no guarantee
1418           * that we made any progress. Handle this case first.
1419            */
1420          if (unlikely(fault & VM_FAULT_RETRY)) {
1421                  flags |= FAULT_FLAG_TRIED;
1422                  goto retry;
1423           }
1424
1425          mmap_read_unlock(mm);
1426          if (likely(!(fault & VM_FAULT_ERROR)))
1427                  return;
```

<!-- page: 378 -->

```text
1428
1429          if (fatal_signal_pending(current) && !user_mode(regs)) {
1430                  kernelmode_fixup_or_oops(regs, error_code, address,
1431                                           0, 0, ARCH_DEFAULT_PKEY);
1432                  return;
1433           }
1434
1435          if (fault & VM_FAULT_OOM) {
1436                  /* Kernel mode? Handle exceptions or die: */
1437                  if (!user_mode(regs)) {
1438                          kernelmode_fixup_or_oops(regs, error_code, address,
1439                                                   SIGSEGV, SEGV_MAPERR,
1440                                                   ARCH_DEFAULT_PKEY);
1441                          return;
1442                    }
1443
1444                    /*
1445                   * We ran out of memory, call the OOM killer, and return the
1446                   * userspace (which will retry the fault, or kill us if we got
1447                   * oom-killed):
1448                     */
1449                  pagefault_out_of_memory();
1450          } else {
1451                  if (fault & (VM_FAULT_SIGBUS|VM_FAULT_HWPOISON|
1452                               VM_FAULT_HWPOISON_LARGE))
1453                          do_sigbus(regs, error_code, address, fault);
1454                  else if (fault & VM_FAULT_SIGSEGV)
1455                          bad_area_nosemaphore(regs, error_code, address);
1456                    else
1457                          BUG();
1458           }
1459 }
Listing 6-12: arch/x86/mm/fault.c: do_user_addr_fault() post-fault handling
```

此逻辑根据 handle_mm_fault() 返回的 enum vm_fault_reason 进行行为处理，并对信号进行特殊处理。这些构成一个位图，因此可以组合：

### 6.1.3 成功条件

- VM_FAULT_COMPLETED – 缺页异常已完成并完全解决，且 struct mm_struct->mmap_lock 已释放。这发生在一种特定情况下 – 在允许重试（通过 FAULT_FLAG_ALLOW_RETRY 并在 fault_flag_allow_retry_first() 中测试）的第一次缺页尝试中，针对共享页写缺页异常，该异常在 fault_dirty_shared_page() 中使页变脏，并在通过 balance_dirty_pages_ratelimited() 平衡脏页后，检查是否可以在 maybe_unlock_mmap_for_io() 中发生解锁。我们在下文讨论脏共享页

<!-- page: 379 -->

缺页逻辑和 FAULT_FLAG_ALLOW_RETRY 逻辑，并在页缓存章节中讨论回写。

- ~VM_FAULT_ERROR – 缺页异常已完成并解决，然而 mmap_lock 仍被持有且必须释放。VM_FAULT_ERROR 是以下所述错误条件的位掩码。

### 6.1.4 信息性标志

- VM_FAULT_MAJOR – 指示发生了主要缺页异常（major fault）。主要缺页异常是指当发生缺页异常的内存不在 RAM 中时发生的情况——这通常意味着需要昂贵的磁盘访问——要么是通过交换空间换入内存，要么是将页加载到页缓存中。次要缺页异常（minor page fault）是指其他任何缺页异常。

- VM_FAULT_NOPAGE – 指示页表项（PTE）已被填充，但我们无法确定它指向哪个页簇，即 struct vm_fault->page 字段未指定（我们将在第 6.2 节中更详细地查看此数据结构，但大致上它包含缺页异常状态）。通常用于竞态条件替换了 PTE 条目，或者 PTE 最初就不打算指向数据页的情况。

- VM_FAULT_WRITE – 指示发生了写缺页异常。这仅由范围之外的内核同页合并（Kernel Samepage Merging, KSM）逻辑使用，该逻辑在内核 v6 之后不久被移除（在提交 cb8d86331343: mm: remove VM_FAULT_WRITE 中）。

- VM_FAULT_LOCKED – 指示换入的页簇已被标记为锁定，即设置了 PG_locked 页簇标志。

- VM_FAULT_DONE_COW – 指示 VMA 特定的缺页异常处理程序已经处理了写时复制操作。仅由文件直接访问（Direct Access for files, DAX）使用，而 DAX 不在本书讨论范围内。

- VM_FAULT_NEEDDSYNC – 指示 DAX 映射需要同步。DAX 的讨论不在本书范围内。

### 6.1.5 错误条件

- VM_FAULT_RETRY – mmap_lock 已释放 – 指示尝试获取锁但失败，因此函数提前退出以允许重试，而不是阻塞在锁上。这只发生一次，且仅在设置了 FAULT_FLAG_ALLOW_RETRY 时发生。在第二次尝试时，会设置 FAULT_FLAG_TRIED 以指示已经尝试过一次。

- VM_FAULT_OOM – mmap_lock 已释放 – 系统缺乏足够的内存来分配内存，且执行的任何直接回收都未能改变这一事实——必须调用内存不足（Out of Memory, OOM）杀手来释放一些内存（有关更多细节，请参阅相关章节）。

- VM_FAULT_SIGBUS – 指示对映射中的无效地址进行了访问（例如，读取内存映射文件超出存在页的范围）。进程将被发送 SIGBUS 信号。

<!-- page: 380 -->

- VM_FAULT_SIGSEGV – 指示对未映射的内存或用户没有权限的内存进行了访问。进程将被发送 SIGSEGV 信号。

- VM_FAULT_HWPOISON, VM_FAULT_HWPOISON_LARGE – 指示被访问的内存已被标记为硬件“中毒”（poisoned），这是 CONFIG_MEMORY_FAILURE 功能的一部分。此内容的讨论不在本书范围内。

- VM_FAULT_FALLBACK – 指示大页缺页异常失败，应回退到使用普通基础页。我们将大页的讨论推迟到大页章节，因此这里不会详细检查这种情况。

我们在图 6-2 中检查缺页异常后的逻辑。

来自图 6-3

```text
handle_mm_fault() complete
```

No

Yes

```text
fault_signal_pending()?
mm->mmap_lock unlkd
```

No

Yes

```text
Kernel mode?                                       Done                                     VM_FAULT_COMPLETED?
mm->mmap_lock unlkd
```

No

No

No

```text
VM_FAULT_ERROR?                                     VM_FAULT_RETRY?
```

Yes

```text
Unlck mm->mmap_lock
```

Yes

```text
mm->mmap_lock unlkd  Yes
To figure 6-1, set FAULT_FLAG_TRIED
```

Yes

```text
kernelmode_fixup_or_oops()
Kernel fatal_signal_pending()?
```

Yes

No

Yes

```text
Kernel mode?                                      VM_FAULT_OOM?
```

No No

Any other

```text
BUG()
pagefault_out_of_memory()                                Which flag?
VM_FAULT_SIGBUS
VM_FAULT_HWPOISON
VM_FAULT_SIGSEGV
VM_FAULT_HWPOISON_LARGE
do_sigbus()                     bad_area_nosemaphore()
```

图 6-2：do_user_addr_fault() 中缺页异常后处理的概述

请注意，在缺页异常处理程序返回且进程仍可能被调度（即未受到段错误影响）后，访问将再次尝试。缺页异常处理程序在成功处理缺页异常时，会更新页表，因此访问现在将成功。

![Vector illustrations or tables on PDF page 380](../images/page-0380-vector-snapshot.png)

<!-- page: 381 -->

我们首先通过 fault_signal_pending() 检查进程是否有待处理的特定缺页异常信号——这特定于通用缺页异常处理返回 VM_FAULT_RETRY 且如果存在待处理信号则打算中断重试缺页异常过程的情况，如清单 6-13 所示。

```text
423  /*
424   * This should only be used in fault handlers to decide whether we
425   * should stop the current fault routine to handle the signals
426   * instead, especially with the case where we've got interrupted with
427   * a VM_FAULT_RETRY.
428   */
429  static inline bool fault_signal_pending(vm_fault_t fault_flags,
430                                          struct pt_regs *regs)
431  {
432          return unlikely((fault_flags & VM_FAULT_RETRY) &&
433                          (fatal_signal_pending(current) ||
434                           (user_mode(regs) && signal_pending(current))));
435  }
Listing 6-13: include/linux/sched/signal.h: fault_signal_pending()
```

如果我们处于内核模式且该进程有待处理的致命信号（即 SIGKILL），或者处于用户模式且有任何待处理信号，则我们应该跳出以处理该信号。在内核情况下，我们最终会触发 kernelmode_fixup_or_oops()，因为必须处理缺页异常才能继续前进；用户模式可以简单地允许再次发生缺页异常。

如果没有待处理的缺页异常信号，我们检查 handle_mm_fault() 是否通过 VM_FAULT_COMPLETED 报告缺页异常处理已完成——这也意味着在 struct mm_struct->mmap_lock 信号量上获取的读锁已释放，因此我们可以直接退出。

如果没有，我们检查是否设置了 VM_FAULT_RETRY 标志，如果是，则指示必须重试缺页异常，并且 mmap_lock 已释放。这会在下一次 handle_mm_fault() 中设置 FAULT_FLAG_TRIED 标志，以向通用处理程序指示我们已经重试过。有关为什么以及何时指定此标志的详细信息，请参阅第 6.2 节。

接下来，我们无条件地释放锁，并通过将缺页异常处理程序的返回值与 VM_FAULT_ERROR 进行比较来确定是否处理了错误——如果没有，则我们直接返回。

否则，我们检查不同的可能错误状态：

- 致命信号（即 SIGKILL 待处理且我们处于内核模式——如果我们处于用户模式，我们可以简单地继续并推迟处理，然而在内核中我们必须立即解决它，因为我们不能冒着在内核实例化用户内存访问的地方返回时信号仍待处理的风险。在这种情况下，我们调用 kernelmode_fixup_or_oops() 来处理该问题。

- VM_FAULT_OOM – 内存不足以满足请求，即使进行了直接回收。如果处于内核模式，我们别无选择，只能调用

<!-- page: 382 -->

kernelmode_fixup_or_oops() 处理程序，然而如果在用户模式，我们可以通过 pagefault_out_of_memory() 调用内存不足（OOM）杀手。有关此内容的更多信息，请参阅 OOM 杀手章节。

```text
• VM_FAULT_SIGBUS, VM_FAULT_HWPOISON, VM_FAULT_HWPOISON_LARGE – Raise a SIGBUS
signal to the user process via do_sigbus().
• VM_FAULT_SIGSEGV – Raise a SIGSEGV signal to the user process via
bad_area_nosemaphore().
```

- 任何其他标志 – 这不应该发生，除了损坏的返回值外，唯一的可能性是处理程序返回 VM_FAULT_FALLBACK，然而这在这里不应该可能发生。我们通过一个导致 oops 的 BUG() 捕获这两种情况。

## 6.2 缺页异常处理

我们现在到达了内核中缺页异常处理的核心——在所有架构上使用的通用缺页异常处理器 handle_mm_fault()。这是整个 Linux 内核中最重要的函数之一，也是用户态内存实际被映射的地方。

我们上面已经探讨了 enum vm_fault_reason 返回类型——这些类型既在处理器内部使用，也用于向调用者指示缺页异常的结果。

让我们检查一下传入该函数（并贯穿缺页异常逻辑本身）的 enum fault_flag 位图标志，它们用于指示要处理的缺页异常类型及其属性：

- FAULT_FLAG_WRITE – 指示该异常是写保护异常，即用户尝试写入只读映射（该映射可能是一个写时复制页，也可能不是）。

- FAULT_FLAG_MKWRITE – 内部使用 – 指示该异常导致需要将页表映射设置为可写，针对的是指定了 struct vm_area_struct ->vm_ops->page_mkwrite() 或 struct vm_area_struct->vm_ops->pfn_mkwrite() 并由缺页异常处理器调用的 VMA。由 do_page_mkwrite() 和 wp_pfn_shared() 在内部设置。

- FAULT_FLAG_ALLOW_RETRY – 指示如果无法获取页簇锁，则简单地中止缺页异常逻辑并返回 VM_FAULT_RETRY，以指示应再次尝试该异常，此时设置 FAULT_FLAG_TRIED 以表明该异常已经尝试过。在重试时设置此标志意味着重试只会发生一次，这由 fault_flag_allow_retry_first() 检查。这由 __folio_lock_or_retry() 检查，后者又由 lock_page_or_retry() 以及 maybe_unlock_mmap_for_io() 调用，而 maybe_unlock_mmap_for_io() 本身又由 lock_folio_maybe_drop_mmap() 调用。这只适用于获取页簇锁的地方，即在 do_swap_page() 中（在交换

<!-- page: 383 -->

章），DAX 逻辑（超出本书范围），或者最有可能的是，通过 filemap_fault() 发生的基于文件的缺页异常（有关此内容的更多信息，请参阅页缓存章节）。除非指定了 FAULT_FLAG_RETRY_NOWAIT（下文将对此进行描述），否则这些操作会释放信号量 struct mm_struct->mmap_lock 上的读锁。使用此标志有助于在尝试锁定页簇时避免 mmap_lock 竞争。

- FAULT_FLAG_RETRY_NOWAIT – 当指定 FOLL_NOWAIT 时，获取用户页（Get User Pages, GUP）逻辑会使用此标志（有关此内容的更多信息，请参阅第 8.1.2 节），此外，一些驱动程序和 s390 架构也会使用它。这进一步修改了 FAULT_FLAG_ALLOW_RETRY 标志，以表明应允许重试，但也要求 __folio_lock_or_retry() 和 lock_folio_maybe_drop_mmap() 不要释放 mmap_lock，也不要等待以释放页簇锁。这防止了在等待锁时尝试解锁页簇（并稍后重新获取 mmap_lock）时进一步睡眠，因此称为“无等待”。这并未用于前文所述的核心缺页处理逻辑中，而是用于缺页异常处理程序的其他调用场景，例如 GUP。

- FAULT_FLAG_KILLABLE – 表明正在发生缺页异常的进程处于一种状态，即如有必要，可以向其发送 SIGKILL 信号。其结果是，上述用于重试情况的锁函数会调用 __folio_lock_killable() 而不是 __folio_lock()，并调用 folio_wait_locked_killable() 而不是 folio_wait_locked()，且 GUP 函数 fixup_user_fault() 会显式检查 SIGKILL 信号。

- FAULT_FLAG_TRIED – 当指定了 FAULT_FLAG_RETRY 且缺页异常正在被重试时设置。这确保重试仅发生一次。请参阅上文对 FAULT_FLAG_ALLOW_RETRY 的描述。

- FAULT_FLAG_USER – 表明缺页异常源自用户态。未设置此标志意味着缺页异常源自内核。重要的是，这并不指发生缺页异常的地址，该地址被假定为用户态地址。内核地址的缺页异常由 do_kern_addr_fault() 单独处理。

- FAULT_FLAG_REMOTE – 表明我们正在为除自身以外的其他进程地址空间中的内存进行缺页处理。这由获取用户页（GUP）接口以及某些显式访问远程进程地址空间的驱动程序使用，不属于普通的缺页处理。有关 GUP 的更多信息，请参阅第 8.1.2 节。其结果是，handle_mm_fault()（对于 GUP，则是 vma_permits_fault()）会通过 arch_vma_access_permitted() 检查访问权限。

- FAULT_FLAG_INSTRUCTION – 表明缺页异常发生在获取指令时，即执行代码时。

- FAULT_FLAG_INTERRUPTIBLE – 表明缺页处理可以被非致命信号中断，这仅与 userfaultfd 相关，而 userfaultfd 超出了本书的范围，它会检查

<!-- page: 384 -->

```text
this in userfaultfd_get_blocking_state() which is referenced by
handle_userfault().
```

- FAULT_FLAG_UNSHARE – 指示如果发生缺页异常的匿名页是写时复制（Copy on Write, CoW）页且被标记为独占，则应将其“解除共享”。GUP 在 faultin_page() 中使用此标志。请注意，如果这是一个写缺页异常（由 FAULT_FLAG_WRITE 指示），则该标志无效，因为无论如何都会复制该页。最终由 gup_must_unshare() 确定是否需要此操作，该函数由 follow_page_pte() 调用。有关 GUP 的详细讨论，请参见第 8.1.2 节。c89357e27f20: mm: support GUP-triggered unsharing of anonymous pages 引入了此功能，明确旨在避免一种情况：即 fork 出的页簇可能会发生 CoW，这意味着用户态映射将指向不同的页簇。

- FAULT_FLAG_ORIG_PTE_VALID – 指示 struct vm_fault 结构体中的 orig_pte 字段是否包含有效条目。如果设置了此标志，则包含有效条目；否则不包含。在 handle_pte_fault() 中，根据 struct vm_fault->pmd 字段是否为空（由 pmd_none() 确定）来设置或清除此标志。

默认标志集被设置为 FAULT_FLAG_DEFAULT – 它由 FAULT_FLAG_ALLOW_RETRY、FAULT_FLAG_KILLABLE 和 FAULT_FLAG_INTERRUPTIBLE 标志组成。这些标志在硬件缺页异常处理时设置。

通用页处理函数 handle_mm_fault() 既由第 6.1 节中描述的架构特定逻辑调用，也由内核的其他多个部分调用 – 包括不在讨论范围内的 AMD IOMMU 驱动程序、HMM、KSM 和 ftrace 组件，但更相关的是 – GUP 通过 faultin_page() 和 fixup_user_fault() 调用（有关 GUP 的详细描述，请参见第 8.1.2 节）。

现在，让我们检查如清单 6-14 所示的 handle_mm_fault()。

```text
5123 /*
5124   * By the time we get here, we already hold the mm semaphore
5125   *
5126   * The mmap_lock may have been released depending on flags and our
5127   * return value.  See filemap_fault() and __folio_lock_or_retry().
5128   */
5129 vm_fault_t handle_mm_fault(struct vm_area_struct *vma, unsigned long address,
5130                             unsigned int flags, struct pt_regs *regs)
5131 {
5132          vm_fault_t ret;
5133
5134          __set_current_state(TASK_RUNNING);
5135
5136          count_vm_event(PGFAULT);
5137          count_memcg_event_mm(vma->vm_mm, PGFAULT);
5138
5139          /* do counter updates before entering really critical section. */
```

<!-- page: 385 -->

```text
5140          check_sync_rss_stat(current);
5141
5142          if (!arch_vma_access_permitted(vma, flags & FAULT_FLAG_WRITE,
5143                                              flags & FAULT_FLAG_INSTRUCTION,
5144                                              flags & FAULT_FLAG_REMOTE))
5145                  return VM_FAULT_SIGSEGV;
5146
5147           /*
5148           * Enable the memcg OOM handling for faults triggered in user
5149           * space.  Kernel faults are handled more gracefully.
5150            */
5151          if (flags & FAULT_FLAG_USER)
5152                  mem_cgroup_enter_user_fault();
5153
5154          if (unlikely(is_vm_hugetlb_page(vma)))
5155                  ret = hugetlb_fault(vma->vm_mm, vma, address, flags);
5156           else
5157                  ret = __handle_mm_fault(vma, address, flags);
5158
5159          if (flags & FAULT_FLAG_USER) {
5160                  mem_cgroup_exit_user_fault();
5161                    /*
5162                   * The task may have entered a memcg OOM situation but
5163                   * if the allocation error was handled gracefully (no
5164                   * VM_FAULT_OOM), there is no need to kill anything.
5165                   * Just clean up the OOM state peacefully.
5166                     */
5167                  if (task_in_memcg_oom(current) && !(ret & VM_FAULT_OOM))
5168                          mem_cgroup_oom_synchronize(false);
5169           }
5170
5171          mm_account_fault(regs, address, flags, ret);
5172
5173          return ret;
5174 }
Listing 6-14: mm/memory.c: handle_mm_fault()
```

这首先将任务设置为 TASK_RUNNING 状态，因为无论其先前的调度器状态如何，进程在处理缺页异常时都被视为正在运行。

### 有许多统计更新，超出了本节范围，还有 cgroup 处理（有关详细检查，请参阅 cgroup 章节），剩下三个核心步骤：

- arch_vma_access_permitted() – 我们执行架构特定的检查，以确保 VMA 可访问，参数由缺页异常是写、执行和/或远程来指定。

<!-- page: 386 -->

### - __handle_mm_fault() – 这是通用缺页异常处理程序的核心，我们将很快对其进行研究。

- 缺页异常完成后，我们通过 mm_account_fault() 执行记账 – 这跟踪主要缺页异常（页根本不存在于 RAM 中，可能不得不从磁盘读取）和次要缺页异常（页存在于内存中，最坏情况下只需由物理分配器分配）以及跟踪性能统计信息。

在通用缺页异常处理程序 __handle_mm_fault() 中，状态通过 struct vm_fault 对象进行传递，如清单 6-15 所示。

```text
481  struct vm_fault {
482          const struct {
483                  struct vm_area_struct *vma;     /* Target VMA */
484                  gfp_t gfp_mask;                 /* gfp mask to be used for
allocations */
485                  pgoff_t pgoff;                  /* Logical page offset based
on vma */
486                  unsigned long address;          /* Faulting virtual address -
masked */
487                  unsigned long real_address;     /* Faulting virtual address -
unmasked */
488           };
489          enum fault_flag flags;          /* FAULT_FLAG_xxx flags
490                                           * XXX: should really be 'const' */
491          pmd_t *pmd;                     /* Pointer to pmd entry matching
492                                           * the 'address' */
493          pud_t *pud;                     /* Pointer to pud entry matching
494                                           * the 'address'
495                                               */
496          union {
497                  pte_t orig_pte;         /* Value of PTE at the time of fault
*/
498                  pmd_t orig_pmd;         /* Value of PMD at the time of fault,
499                                           * used by PMD fault only.
500                                               */
501           };
502
503          struct page *cow_page;          /* Page handler may use for COW fault
*/
504          struct page *page;              /* ->fault handlers should return a
505                                           * page here, unless VM_FAULT_NOPAGE
506                                           * is set (which is also implied by
507                                           * VM_FAULT_ERROR).
508                                               */
509          /* These three entries are valid only while holding ptl lock */
510          pte_t *pte;                     /* Pointer to pte entry matching
511                                           * the 'address'. NULL if the page
```

<!-- page: 387 -->

```text
512                                           * table hasn't been allocated.
513                                               */
514          spinlock_t *ptl;                /* Page table lock.
515                                           * Protects pte page table if 'pte'
516                                           * is not NULL, otherwise pmd.
517                                               */
518          pgtable_t prealloc_pte;         /* Pre-allocated pte page table.
519                                           * vm_ops->map_pages() sets up a page
520                                           * table from atomic context.
521                                           * do_fault_around() pre-allocates
522                                           * page table to avoid allocation from
523                                           * atomic context.
524                                               */
525  };
Listing 6-15: include/linux/mm.h: struct vm_fault
```

这由一组定义缺页异常且在整个过程中不变的常量字段组成 – vma 字段包含我们为其分配页的 struct vm_area_struct (VMA)，gfp_mask 指定应用于缺页异常期间进行的文件后备分配的 GFP 掩码（有关 GFP 标志的深入介绍，请参阅物理内存章节），该掩码从 __get_fault_gfp_mask() 获得。

这默认为 GFP_KERNEL，否则将被设置为 struct address_space->gfp_mask 字段与 __GFP_FS 和 __GFP_IO 按位组合的结果。接下来，pgoff 指定此缺页异常页在 VMA 内的页偏移量，由 linear_page_index() 确定（有关如何确定的详细信息，请参阅清单 7-23 及其周围的讨论）。address 包含页对齐的缺页异常地址，real_address 包含未对齐的地址。

其余字段可以在缺页异常过程中变化 – flags 包含前面描述的缺页异常标志，pmd 和 pud 包含指向 PMD 和 PUD 条目的指针，这些条目可能需要为映射分配（有关页表结构的更多信息，请参阅虚拟内存章节），pte 包含指向 PTE 条目的引用，如果已获取页表锁 ptl。

最后，orig_pte 或 orig_pmd 在需要时包含缺页异常发生时的原始 PTE 或 PMD，page 包含分配或分配给映射的物理 struct page，cow_page 包含如果发生写时复制 操作则新分配的页，prealloc_pte 包含如果已分配则预分配的 PTE 页表。

我们从图 6-3 开始，自上而下地研究通用缺页异常机制。

请注意：

A

表示 A 调用 B，但在其返回后执行其他操作。

B

![Vector illustrations or tables on PDF page 387](../images/page-0387-vector-snapshot.png)

<!-- page: 388 -->

- 此图省略了大页、设备映射和其他非核心功能，假设 x86-64 架构，并简化了逻辑的某些方面以增强清晰度。

```text
handle_mm_fault()
__handle_mm_fault()
```

分配/设置 P4D、PUD、PMD 页表

```text
handle_pte_fault()
pte_none()?
```

是 否

更新映射 分配映射

```text
pte_present()?                                          vma_is_anonymous()?
```

是

是 否 否

是否为 NUMA 页 如果

```text
do_swap_page()                            do_fault()                      do_anonymous_page()
pte_protnone() and
vma_is_accessible()
```

否

是

```text
vm_ops->fault?                       pte_none()?
Is NUMA?              do_numa_page()
```

否

（持有锁）

是

否

```text
VM_FAULT_NOPAGE
```

是

```text
FAULT_FLAG_WRITE?
```

获取 PTE 锁

```text
VM_FAULT_SIGBUS
```

是

PTE 已更改？

否

否

```text
VM_SHARED?
WP fault if !pte_write()
```

否 是

```text
and FAULT_FLAG_WRITE
```

是

```text
do_read_fault()
do_shared_fault()         do_cow_fault()
or FAULT_FLAG_UNSHARE
```

释放 PTE 锁

WP 异常？

并返回 0

```text
__do_fault()
```

是

（已获取页簇锁）

```text
do_wp_page()
```

否 否

```text
finish_fault()
do_set_pte()
```

（持有页簇锁）

是

FAULT_FLAG_WRITE? 通过设置脏页、已访问位

```text
pte_mkdirty(), pte_mkyoung()
set_pte_at()
```

## 图 6-3：简化的非大页通用缺页异常逻辑概览

检查核心函数 __handle_mm_fault()，省略我们在大页章节中讨论的大页处理，如清单 6-16 所示。

```text
4961 /*
4962   * By the time we get here, we already hold the mm semaphore
```

![PDF 第 388 页上的矢量插图或表格](../images/page-0388-vector-snapshot.png)

<!-- page: 389 -->

```text
4963   *
4964   * The mmap_lock may have been released depending on flags and our
4965   * return value.  See filemap_fault() and __folio_lock_or_retry().
4966   */
4967 static vm_fault_t __handle_mm_fault(struct vm_area_struct *vma,
4968                  unsigned long address, unsigned int flags)
4969 {
4970          struct vm_fault vmf = {
4971                  .vma = vma,
4972                  .address = address & PAGE_MASK,
4973                  .real_address = address,
4974                  .flags = flags,
4975                  .pgoff = linear_page_index(vma, address),
4976                  .gfp_mask = __get_fault_gfp_mask(vma),
4977           };
4978          struct mm_struct *mm = vma->vm_mm;
4979          unsigned long vm_flags = vma->vm_flags;
4980          pgd_t *pgd;
4981          p4d_t *p4d;
4982          vm_fault_t ret;
4983
4984          pgd = pgd_offset(mm, address);
4985          p4d = p4d_alloc(mm, pgd, address);
4986          if (!p4d)
4987                  return VM_FAULT_OOM;
4988
4989          vmf.pud = pud_alloc(mm, p4d, address);
4990          if (!vmf.pud)
4991                  return VM_FAULT_OOM;
...
5019          vmf.pmd = pmd_alloc(mm, vmf.pud, address);
5020          if (!vmf.pmd)
5021                  return VM_FAULT_OOM;
...
5033                  vmf.orig_pmd = *vmf.pmd;
...
5059          return handle_pte_fault(&vmf);
5060 }
Listing 6-16: mm/memory.c: __handle_mm_fault()
```

这按照前述描述设置了 struct vm_fault 对象，然后遍历页表直至该地址，如有必要，通过 p4d_alloc()、pud_alloc() 和 pmd_alloc() 分配新的页表。我们将在虚拟内存章节中详细考察页表的结构和分配，但为了明确说明此处（如果需要分配）是如何分配页表的，其过程如下（针对 x86-64）：

<!-- page: 390 -->

```text
P4D – Allocated via p4d_alloc_one() with the GFP_KERNEL_ACCOUNT GFP flags set
```

（有关 GFP 标志的讨论，请参阅物理内存章节）通过 get_zeroed_page() 获取一个物理页。将相关的 PGD 项设置为指向该页。

```text
PUD – Allocated via __pud_alloc_one() with the GFP_PGTABLE_USER GFP flags
```

### set 通过 get_zeroed_page() 获取一个物理页。将相关的 P4D 项设置为指向该页。

### PMD – Allocated via pmd_alloc_one() with the GFP_PGTABLE_USER GFP flags set

### 通过 alloc_pages() 获取一个物理页。将相关的 PUD 项设置为指向该页。

请注意，在每次潜在的页表分配中，我们都会显式检查分配是否成功；如果失败，则返回 VM_FAULT_OOM，以表明我们没有足够的内存来调入（fault in）该内存。

缺页处理逻辑的其余部分被委托给 handle_pte_fault()（省略了大页逻辑），如清单 6-17 所示。

```text
4860 static vm_fault_t handle_pte_fault(struct vm_fault *vmf)
4861 {
4862          pte_t entry;
4863
4864          if (unlikely(pmd_none(*vmf->pmd))) {
...
4871                  vmf->pte = NULL;
4872                  vmf->flags &= ~FAULT_FLAG_ORIG_PTE_VALID;
4873          } else {
...
4894                  vmf->pte = pte_offset_map(vmf->pmd, vmf->address);
4895                  vmf->orig_pte = *vmf->pte;
4896                  vmf->flags |= FAULT_FLAG_ORIG_PTE_VALID;
4897
4898                    /*
4899                   * some architectures can have larger ptes than wordsize,
4900                   * e.g.ppc44x-defconfig has CONFIG_PTE_64BIT=y and
4901                   * CONFIG_32BIT=y, so READ_ONCE cannot guarantee atomic
4902                   * accesses.  The code below just needs a consistent view
4903                   * for the ifs and we later double check anyway with the
4904                   * ptl lock held. So here a barrier will do.
4905                     */
4906                  barrier();
4907                  if (pte_none(vmf->orig_pte)) {
4908                          pte_unmap(vmf->pte);
4909                          vmf->pte = NULL;
4910                    }
4911           }
4912
4913          if (!vmf->pte) {
```

<!-- page: 391 -->

```text
4914                  if (vma_is_anonymous(vmf->vma))
4915                          return do_anonymous_page(vmf);
4916                    else
4917                          return do_fault(vmf);
4918           }
4919
4920          if (!pte_present(vmf->orig_pte))
4921                  return do_swap_page(vmf);
4922
4923          if (pte_protnone(vmf->orig_pte) && vma_is_accessible(vmf->vma))
4924                  return do_numa_page(vmf);
4925
4926          vmf->ptl = pte_lockptr(vmf->vma->vm_mm, vmf->pmd);
4927          spin_lock(vmf->ptl);
4928          entry = vmf->orig_pte;
4929          if (unlikely(!pte_same(*vmf->pte, entry))) {
4930                  update_mmu_tlb(vmf->vma, vmf->address, vmf->pte);
4931                  goto unlock;
4932           }
4933          if (vmf->flags & (FAULT_FLAG_WRITE|FAULT_FLAG_UNSHARE)) {
4934                  if (!pte_write(entry))
4935                          return do_wp_page(vmf);
4936                  else if (likely(vmf->flags & FAULT_FLAG_WRITE))
4937                          entry = pte_mkdirty(entry);
4938           }
4939          entry = pte_mkyoung(entry);
4940          if (ptep_set_access_flags(vmf->vma, vmf->address, vmf->pte, entry,
4941                                  vmf->flags & FAULT_FLAG_WRITE)) {
4942                  update_mmu_cache(vmf->vma, vmf->address, vmf->pte);
4943          } else {
4944                  /* Skip spurious TLB flush for retried page fault */
4945                  if (vmf->flags & FAULT_FLAG_TRIED)
4946                          goto unlock;
4947                    /*
4948                   * This is needed only for protection faults but the arch code
4949                   * is not yet telling us if this is a protection fault or not.
4950                   * This still avoids useless tlb flushes for .text page faults
4951                   * with threads.
4952                     */
4953                  if (vmf->flags & FAULT_FLAG_WRITE)
4954                          flush_tlb_fix_spurious_fault(vmf->vma, vmf->address);
4955           }
4956 unlock:
4957          pte_unmap_unlock(vmf->pte, vmf->ptl);
4958          return 0;
4959 }
Listing 6-17: mm/memory.c: handle_pte_fault()
```

<!-- page: 392 -->

我们首先检查 PMD 是否是新分配的（因此为空），如果是，我们将 struct vm_fault->pte 字段标记为 NULL，并清除 FAULT_FLAG_ORIG_PTE_VALID 标志，以指示尚未分配任何 PTE。

否则，映射在 PTE 级别上是有效的，我们通过 pte_offset_map() 将 pte 字段设置为指向 PTE 项的位置（请注意，对于 64 位架构，不会发生实际的“映射”操作），在此时复制一份到 orig_pte，并设置 FAULT_FLAG_ORIG_PTE_VALID 标志。

如果 PTE 项为空（通过 pte_none() 确定，PTE 项可能为空但并非完全为零，因为应用了掩码），我们将 PTE 字段设置为 NULL。

我们现在处于缺页异常处理的一个关键点——如果没有 PTE 项，这意味着尚未映射任何内容（甚至没有写时复制映射），并且该异常是关于分配内存或查找页缓存项，这由 vma_is_anonymous() 确定，如清单 6-18 所示。

```text
629  static inline bool vma_is_anonymous(struct vm_area_struct *vma)
630  {
631          return !vma->vm_ops;
632  }
Listing 6-18: include/linux/mm.h: vma_is_anonymous()
```

这是一个关键定义——如果 struct vm_area_struct (VMA) 缺乏自定义的 struct vm_operations_struct vm_ops，那么它就是匿名的，即只有非匿名（通常是文件支持的）内存映射需要自定义的 VMA 操作处理。

如果此函数确定 VMA 确实是匿名的，那么该异常由 do_anonymous_page() 处理；如果非匿名，则由 do_fault() 处理。我们稍后将检查两者。

否则，我们检查 PTE 项是否非空但不存在（即缺少 _PAGE_BIT_PRESENT 位），如果是，则它是一个被交换出的页，由 do_swap_page() 处理，这在交换空间章节中有讨论。

接下来，我们检查该页是否作为 NUMA 平衡的一部分被取消映射，这由 do_numa_page() 处理（有关此操作的详细解释，请参阅 NUMA 章节）。

最后，我们到达写时复制处理器——do_wp_page()——它处理写保护异常，包括处理写时复制 (CoW) 页缺页异常这一至关重要的情况。

### 6.2.1 边缘情况

我们在这里快速浏览了关键逻辑，但有一些边缘情况我们必须考虑。在检查 NUMA 页情况后，我们通过 pte_lockptr() 获取 PTE 页表锁，然后检查该异常是否已由竞争的异常处理器处理——如果是，我们简单地解锁 PTE 并退出（update_mmu_tlb() 对于非 MIPS/xtensa 架构不相关）。

接下来，我们有处理发生读异常或虚假写异常情况的逻辑。在这种情况下，如果发生了写异常，

<!-- page: 393 -->

我们基于原始 PTE 构建的项通过 pte_mkdirty() 被标记为脏。

无论如何，该条目随后通过 pte_mkyoung() 被标记为已访问，然后标志可能通过 ptep_set_access_flags() 更改，该函数指示标志是否已更改，并且如果为脏，则设置它们（如果其他标志已更改，则不值得更新）。

然后我们到达由过时的 TLB 项* 引起的虚假异常的具体处理——在 x86-64 上，这不需要额外处理，因此 flush_tlb_fix_spurious_fault() 是一个空操作。

### 6.2.2 页标志

我们将依次检查这些标志。请注意，在每种情况下，页表标志都是通过 vm_get_page_prot() 确定的（至少最初如此，如果非匿名 VMA 需要写通知，可能会修改，我们将在第 6.9 节中讨论这一点），并存储在 VMA 的 vm_page_prot 字段中——有关这些标志如何映射的详细信息，请参阅图 3.13，但大致上，这些标志由 VM_SHARED、VM_READ、VM_WRITE 和 VM_EXEC 的存在或缺失决定。

重要的是——所有不是 VM_SHARED 的映射默认都被标记为只读，因此它们是写时复制映射。这既适用于匿名映射，也适用于 MAP_PRIVATE 文件支持映射。

## 6.3 匿名页缺页异常

此时，缺页异常发生在由匿名 VMA 描述的内存范围内，并且该 VMA 没有写时复制映射或其他已建立的映射，需要分配一个页。

这通过 do_anonymous_page() 处理（省略了超出范围的大页、userfaultfd 和 cgroup 逻辑），如清单 6-19 所示。

```text
4026 /*
4027   * We enter with non-exclusive mmap_lock (to exclude vma changes,
4028   * but allow concurrent faults), and pte mapped but not yet locked.
4029   * We return with mmap_lock still held, but pte unmapped and unlocked.
4030   */
4031 static vm_fault_t do_anonymous_page(struct vm_fault *vmf)
4032 {
4033          struct vm_area_struct *vma = vmf->vma;
4034          struct page *page;
4035          vm_fault_t ret = 0;
4036          pte_t entry;
4037
4038          /* File mapping without ->vm_ops ? */
4039          if (vma->vm_flags & VM_SHARED)
```

*. TLB 是 Translation Lookaside Buffer（快表）——一个将虚拟地址映射到物理地址并包含所有相关页表标志的缓存。如果此缓存过时，可能会导致在页表中的映射实际上有效时发生异常。

<!-- page: 394 -->

```text
4040                  return VM_FAULT_SIGBUS;
4041
4042           /*
4043           * Use pte_alloc() instead of pte_alloc_map().  We can't run
4044           * pte_offset_map() on pmds where a huge pmd might be created
4045           * from a different thread.
4046            *
4047           * pte_alloc_map() is safe to use under mmap_write_lock(mm) or when
4048           * parallel threads are excluded by other means.
4049            *
4050           * Here we only have mmap_read_lock(mm).
4051            */
4052          if (pte_alloc(vma->vm_mm, vmf->pmd))
4053                  return VM_FAULT_OOM;
...
4059          /* Use the zero-page for reads */
4060          if (!(vmf->flags & FAULT_FLAG_WRITE) &&
4061                          !mm_forbids_zeropage(vma->vm_mm)) {
4062                  entry = pte_mkspecial(pfn_pte(my_zero_pfn(vmf->address),
4063                                                       vma->vm_page_prot));
4064                  vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd,
4065                                  vmf->address, &vmf->ptl);
4066                  if (!pte_none(*vmf->pte)) {
4067                          update_mmu_tlb(vma, vmf->address, vmf->pte);
4068                          goto unlock;
4069                    }
4070                  ret = check_stable_address_space(vma->vm_mm);
4071                  if (ret)
4072                          goto unlock;
...
4078                  goto setpte;
4079           }
4080
4081          /* Allocate our own private page. */
4082          if (unlikely(anon_vma_prepare(vma)))
4083                  goto oom;
4084          page = alloc_zeroed_user_highpage_movable(vma, vmf->address);
4085          if (!page)
4086                  goto oom;
...
4092           /*
4093           * The memory barrier inside __SetPageUptodate makes sure that
4094           * preceding stores to the page contents become visible before
4095           * the set_pte_at() write.
4096            */
4097          __SetPageUptodate(page);
4098
```

<!-- page: 395 -->

```text
4099          entry = mk_pte(page, vma->vm_page_prot);
4100          entry = pte_sw_mkyoung(entry);
4101          if (vma->vm_flags & VM_WRITE)
4102                  entry = pte_mkwrite(pte_mkdirty(entry));
4103
4104          vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd, vmf->address,
4105                            &vmf->ptl);
4106          if (!pte_none(*vmf->pte)) {
4107                  update_mmu_cache(vma, vmf->address, vmf->pte);
4108                  goto release;
4109           }
4110
4111          ret = check_stable_address_space(vma->vm_mm);
4112          if (ret)
4113                  goto release;
...
4122          inc_mm_counter_fast(vma->vm_mm, MM_ANONPAGES);
4123          page_add_new_anon_rmap(page, vma, vmf->address);
4124          lru_cache_add_inactive_or_unevictable(page, vma);
4125 setpte:
4126          set_pte_at(vma->vm_mm, vmf->address, vmf->pte, entry);
4127
4128          /* No need to invalidate - it was non-present before */
4129          update_mmu_cache(vma, vmf->address, vmf->pte);
4130 unlock:
4131          pte_unmap_unlock(vmf->pte, vmf->ptl);
4132          return ret;
4133 release:
4134          put_page(page);
4135          goto unlock;
4136 oom_free_page:
4137          put_page(page);
4138 oom:
4139          return VM_FAULT_OOM;
4140 }
Listing 6-19: mm/memory.c: do_anonymous_page()
```

我们首先检查 struct vm_area_struct (VMA) 是否设置了 VM_SHARED 标志——如果是，则说明出现了错误，因为如果 VMA 是匿名的，就不应该设置此标志。

这似乎有些反直觉，因为内存确实可以通过 MAP_SHARED 和 MAP_ANONYMOUS 同时映射为“匿名”和共享，然而这样做并不会产生匿名映射，而是进行内存映射

<!-- page: 396 -->

一个未链接的 /dev/zero 的 tmpfs 克隆，它被分配了自己的 inode。（有关内存映射的更多信息，请参阅第 5 章）*。

接下来，我们直接通过 pte_alloc() 分配一个新的页表项（如果需要），并将其分配给 struct vm_fault->pmd 中引用的 PMD 条目（如果存在）。如果失败，我们通过 VM_FAULT_OOM 报告内存不足。

### 6.3.1 零页

缺页异常机制中一个非常实用的概念是“零页”（zero page）的想法。这是一个预先分配并清零的内存页，在发生读缺页异常时，它被映射为一个写时复制（Copy on Write）页。

这样，对于匿名读缺页异常，无需分配实际的物理内存，实际的分配可以推迟到写入时进行。

这是通过判断是否未发生写缺页异常（即未设置 FAULT_FLAG_WRITE）来确定的，需要注意的是，由于我们上面已经检查过，因此知道这不是一个共享映射。此外，这还受 mm_forbids_zeropage() 的调节，但这仅在 s390 架构上被禁止，因此与我们关注的架构 x86-64 无关。

零页的页框号（PFN）通过 my_zero_pfn() 确定，该函数简单地引用外部变量 zero_pfn，如清单 6-20 所示。

```text
1221 static inline unsigned long my_zero_pfn(unsigned long addr)
1222 {
1223          extern unsigned long zero_pfn;
1224          return zero_pfn;
1225 }
Listing 6-20: include/linux/pgtable.h: my_zero_pfn()
```

该 PFN 在 init_zero_pfn() 中设置，该函数通过 ZERO_PAGE() 获取实际的零页，然后使用 page_to_pfn() 将其转换为 PFN，如清单 6-21 所示。

```text
164  /*
165   * CONFIG_MMU architectures set up ZERO_PAGE in their paging_init()
166   */
167  static int __init init_zero_pfn(void)
168  {
169          zero_pfn = page_to_pfn(ZERO_PAGE(0));
170          return 0;
171  }
172  early_initcall(init_zero_pfn);
Listing 6-21: mm/memory.c: init_zero_pfn()
```

*. mmap_region() 依次调用 shmem_zero_setup()、shmem_kernel_file_setup() 和 __shmem_file_setup() 函数来执行此操作。请注意，此内存仍然是由交换空间支持的，因此将被添加到匿名 LRU 列表中

<!-- page: 397 -->

使用 early_initcall() 声明它必须在 Linux 内核的早期初始化阶段运行。

x86-64 架构将 ZERO_PAGE() 定义为一个指向内核镜像中静态 .bss（因此被清零）段里预留的一页内存的引用，即如清单 6-22 所示的 empty_zero_page。

```text
50  /*
51   * ZERO_PAGE is a global shared page that is always zero: used
52   * for zero-mapped memory areas etc..
53   */
54  extern unsigned long empty_zero_page[PAGE_SIZE / sizeof(unsigned long)]
55          __visible;
56  #define ZERO_PAGE(vaddr) ((void)(vaddr),virt_to_page(empty_zero_page))
Listing 6-22: arch/x86/include/asm/pgtable.h: ZERO_PAGE()
```

这里使用 virt_to_page() 将此内核镜像地址转换为 struct page。

我们将通过 my_zero_pfn() 获得的 PFN 通过 pfn_pte() 转换为 PTE，然后通过 pte_mkspecial() 将其标记为“特殊”，后者简单地设置 _PAGE_SPECIAL 以表明这不是一个普通的映射。

这将在写时复制（Copy on Write）过程中由 wp_page_copy() 分配，该函数使用 alloc_zeroed_user_highpage_movable() 对其进行清零（我们将在第 6.9 节中讨论写时复制页）。

随后，通过 pte_offset_map_lock() 获取页表锁并检索 PTE 项地址（请注意，对于 64 位架构，不需要“mapping”参数）。

对于需要手动执行此操作的架构，通过 update_mmu_tlb() 更新 MMU TLB，但在 x86-64 架构中不需要这样做。

最后，我们通过 check_stable_address_space() 检查 struct mm_struct 是否稳定——“不稳定”的地址空间是指 OOM 杀手已经开始回收该地址空间的情况。如果是这样，映射可能会从我们脚下被移除，因此只需解锁并退出；否则，我们继续设置 PTE 项。

### 6.3.2 anon_vma 准备

如果与 VMA 关联的 struct anon_vma 对象尚不存在，我们必须通过 anon_vma_prepare() 对其进行设置——该函数会检查 struct vm_area_struct (VMA) 的 anon_vma 字段，如果为 NULL，则通过 __anon_vma_prepare() 分配一个新对象或与现有的相邻对象合并，并分配一个 struct anon_vma_chain 对象以将其连接到 VMA，从而将 anon_vma 绑定到 VMA。

有关反向映射整体的非常深入的说明，请参阅第 7 章。

请注意，虽然我们在设置 anon_vma 对象，但尚未将页簇指向它，这将在后面执行，如下所述。

<!-- page: 398 -->

### 6.3.3 物理页分配

映射的物理页通过物理分配宏 alloc_zeroed_user_highpage_movable() 进行分配（检查 x86-64 特定版本），如清单 6-23 所示。

```text
37  #define alloc_zeroed_user_highpage_movable(vma, vaddr) \
38          alloc_page_vma(GFP_HIGHUSER_MOVABLE | __GFP_ZERO, vma, vaddr)
Listing 6-23: arch/x86/include/asm/page.h: alloc_zeroed_user_highpage_movable()
```

这会调用 alloc_page_vma()，并设置 GFP_HIGHUSER_MOVABLE 和 __GFP_ZERO，前者是一组专门用于用户态内存分配的其他物理分配标志，对于 64 位系统而言，其含义为：

- __GFP_ZERO – 在分配内存后将其清零。这对于用户内存至关重要，因为如果不这样做，可能会导致高度不安全的 信息泄露，更不用说用户态完全依赖于这一点。

- __GFP_MOVABLE – 用户态内存的一个关键定义特征是它可以被迁移，即根据需要移动。用户态并不关心虚拟映射指向哪个物理地址，因此我们可以方便地移动它。有关何时以及如何执行此操作的更多信息，请参阅关于迁移/压缩的章节。最终结果是，内存被分配了迁移类型MIGRATE_MOVABLE，这是一种启发式方法，试图防止可移动和不可移动内存驻留在同一个页块中。有关此内容的更多信息，请参阅第 2.6.2 节。

- __GFP_SKIP_KASAN_POISON, __GFP_SKIP_KASAN_UNPOISON – 内核 KASAN 功能的范围外提示。

- __GFP_DIRECT_RECLAIM – 表示如果内存压力如此之高，以至于从中分配内存的内存区中的空闲页低于最低允许水平，则可以直接回收该内存。有关此内容的更多信息，请参阅第 2.4 节。

- __GFP_KSWAPD_RECLAIM – 表示如果内存压力导致从中分配此内存的内存区低于其低水位线（low watermark），则将由 kswapd 内核线程执行的间接回收（indirect reclaim）将被触发。同样，有关此内容的更多信息，请参阅第 2.4 节。

- __GFP_IO – 表示可以作为此分配的一部分执行 I/O。

- __GFP_FS – 表示可以作为分配的一部分利用文件系统。

- __GFP_HARDWALL – 表示当在 cgroup 中使用时，应遵守内存的 cpuset.mems 设置。有关此内容的更多详细信息，请参阅 cgroup 章节。

有关 GFP 标志的深入说明，请参阅第 2.6 节；有关物理内存分配整体的广泛考察，请参阅第 2 章。

检查 alloc_page_vma() 本身，如清单 6-24 所示。

<!-- page: 399 -->

```text
287  static inline struct page *alloc_page_vma(gfp_t gfp,
288                  struct vm_area_struct *vma, unsigned long addr)
289  {
290          struct folio *folio = vma_alloc_folio(gfp, 0, vma, addr, false);
291
292          return &folio->page;
293  }
Listing 6-24: include/linux/gfp.h: alloc_page_vma()
```

这会调用 vma_alloc_folio()，该函数考虑用户为此 VMA 指定的 NUMA 内存策略并相应地进行分配（有关此内容的详细分析，请参阅 NUMA 章节），最终通过 __folio_alloc() 执行分配，后者进而调用核心物理内存分配函数 __alloc_pages()。

内存分配后，我们通过 __SetPageUptodate() 设置页簇标志 PG_uptodate，该标志指示内存是否与磁盘同步。对于匿名内存，这显然是正确的。

### 6.3.4 设置 PTE 项

然后我们继续设置 PTE 项，首先通过 mk_pte() 设置从 struct vm_area_struct (VMA) 的 vm_flags 推断出的标志，这些标志存储在其 vm_page_prot 字段中，请注意，除非映射是共享的，否则这些映射默认始终映射为写时复制（Copy on Write）（即只读）。

我们调用 pte_sw_mkyoung()，该函数为未在硬件中设置此标志的体系结构设置已访问页表标志。然而，包括重点关注的 x86-64 在内的合理现代体系结构会在硬件中设置此标志，因此在这种情况下，此函数不执行任何操作。

接下来，如果这是一个写故障，我们调整 PTE 标志，因为在这种情况下，我们实际上不希望此页是写时复制的，因为我们刚刚为其分配了一个页（只读故障应命中上述的零页逻辑），因此通过 pte_mkwrite() 和 pte_mkdirty() 将页表映射标记为可写、脏页（dirty）和软脏页（soft-dirty）（该页确实已被写故障“触及”）。

然后，PTE 项本身的指针被放置在 struct vm_fault->pte 字段中，其锁被获取并放置在 ptl 字段中，使用 pmd 字段获取我们可能之前分配的 PTE 页的地址。

由于我们刚刚为此 PTE 获取了锁，我们必须检查竞态条件，因此现在通过 pte_none() 检查我们是否被抢先。如果是，我们简单地释放物理页并返回。

否则，我们通过 check_stable_address_space() 检查我们是否处于“稳定”地址空间（即未被 OOM 杀手针对的地址空间），正如我们在零页代码路径中所做的那样。如果不是，我们释放该页并中止操作。

然后，我们通过 inc_mm_counter_fast() 增加匿名页统计信息。

<!-- page: 400 -->

### 6.3.5 添加反向映射和 LRU 并设置 PTE

由于这是用户内存，我们还有几项额外任务需要执行——首先，我们必须通过 page_add_new_anon_rmap() 将页簇指向表示该内存的 struct anon_vma 对象（参见清单 7-20）。有关此内容的详细分析，请参见第 7.0.12 节。

其次，我们必须通过 lru_cache_add_inactive_or_unevictable() 将页簇添加到“最近最少使用”（LRU）缓存机制中——这是内核在决定将哪些页簇换出或从页缓存中驱逐时，用于跟踪页簇最近访问情况的一种手段。有关此内容的详细分析，请参见第 11.2 节。

现在，我们准备通过 set_pte_at() 实际设置 PTE 项（该函数进而调用 set_pte）。

之后，我们解锁 PTE 锁并返回——页已被调入，所有页表均已正确设置，并且内存已适当地添加到反向映射和 LRU 机制中。

## 6.4 非匿名页缺页异常

非匿名页缺页异常由 do_fault() 处理，该函数确定要调用哪个处理程序，如清单 6-25 所示。

```text
4609 /*
4610   * We enter with non-exclusive mmap_lock (to exclude vma changes,
4611   * but allow concurrent faults).
4612   * The mmap_lock may have been released depending on flags and our
4613   * return value.  See filemap_fault() and __folio_lock_or_retry().
4614   * If mmap_lock is released, vma may become invalid (for example
4615   * by other thread calling munmap()).
4616   */
4617 static vm_fault_t do_fault(struct vm_fault *vmf)
4618 {
4619          struct vm_area_struct *vma = vmf->vma;
4620          struct mm_struct *vm_mm = vma->vm_mm;
4621          vm_fault_t ret;
4622
4623           /*
4624           * The VMA was not fully populated on mmap() or missing VM_DONTEXPAND
4625            */
4626          if (!vma->vm_ops->fault) {
4627                    /*
4628                   * If we find a migration pmd entry or a none pmd entry, which
4629                   * should never happen, return SIGBUS
4630                     */
4631                  if (unlikely(!pmd_present(*vmf->pmd)))
4632                          ret = VM_FAULT_SIGBUS;
4633                  else {
4634                          vmf->pte = pte_offset_map_lock(vmf->vma->vm_mm,
```

<!-- page: 401 -->

```text
4635                                                               vmf->pmd,
4636                                                               vmf->address,
4637                                                               &vmf->ptl);
4638                            /*
4639                           * Make sure this is not a temporary clearing of pte
4640                           * by holding ptl and checking again. A R/M/W update
4641                           * of pte involves: take ptl, clearing the pte so that
4642                           * we don't have concurrent modification by hardware
4643                           * followed by an update.
4644                              */
4645                          if (unlikely(pte_none(*vmf->pte)))
4646                                  ret = VM_FAULT_SIGBUS;
4647                            else
4648                                  ret = VM_FAULT_NOPAGE;
4649
4650                          pte_unmap_unlock(vmf->pte, vmf->ptl);
4651                    }
4652          } else if (!(vmf->flags & FAULT_FLAG_WRITE))
4653                  ret = do_read_fault(vmf);
4654          else if (!(vma->vm_flags & VM_SHARED))
4655                  ret = do_cow_fault(vmf);
4656           else
4657                  ret = do_shared_fault(vmf);
4658
4659          /* preallocated pagetable is unused: free it */
4660          if (vmf->prealloc_pte) {
4661                  pte_free(vm_mm, vmf->prealloc_pte);
4662                  vmf->prealloc_pte = NULL;
4663           }
4664          return ret;
4665 }
Listing 6-25: mm/memory.c: do_fault()
```

这始于对一种边缘情况的特定处理——非匿名映射被假定会提供自身的缺页异常处理逻辑（该逻辑通常只是委托给 filemap_fault()），位于 struct vm_area_struct（VMA）的 struct vm_operations_struct vm_ops 字段中的 fault 字段内。

如果该结构不存在，说明出现了问题——要么我们遇到了损坏的对象，此时应返回 VM_FAULT_SIGBUS，以指示必须向发生缺页异常的进程发送 SIGBUS 信号；要么我们遇到了竞态条件，此时必须返回 VM_FAULT_NOPAGE，以指示我们不知道该缺页异常属于哪个页簇（即该页簇已在其他位置被缺页调入）。

如果 PMD 不存在，那么系统肯定已经损坏，因此在这种情况下我们会无条件地返回 VM_FAULT_SIGBUS，否则我们执行相同的 pte_none我们在  中执行的 () 检查 handle_pte_fault，只是这一次

<!-- page: 402 -->

获取页表项锁后——如果该页表项仍为空，则返回 VM_FAULT_SIGBUS，否则返回 VM_FAULT_NOPAGE。

这使我们能够处理以下情况：PTE 已被另一个缺页异常读取，随后被清除，然后按照提交 ff09d7ec9786 的描述被写入：mm/memory.c：在持有页表锁的情况下重新检查页表项。

剩下的就是各种被委托处理的缺页异常类型：

读异常 – do_read_fault当发生读缺页异常时（即

```text
FAULT_FLAG_WRITE was not set).
```

MAP_PRIVATE 文件后备映射写缺页异常 – do_cow_fault当基于文件的 MAP_PRIVATE 映射发生页写异常（参见第 5 （有关内存映射的更多信息，请参阅相关章节）。在这种情况下，尽管不存在现有的只读映射，但我们必须将其视为写时复制（Copy on Write）缺页异常，因为此类映射的语义要求页缓存条目在写入时必须执行写时复制操作。

共享写缺页异常 – do_shared_fault当共享映射（即具有 VM_SHARED 标志已设置）。

在调用处理程序以处理缺页异常后，会检查 struct vm_fault->prealloc_pte 字段，以查看是否仍有预分配的 PTE 页表分配——如果有，则在返回从相应缺页异常处理程序获得的结果之前将其释放。

这些处理程序中的每一个都会调用 __do_fault()，通过 struct vm_area_struct（VMA）的 struct vm_operations_struct vm_ops->fault 处理程序来缺页异常并调入内存，该处理程序返回一个已加锁的页簇。这会填充 struct vm_fault 对象中的相应字段，随后通过 finish_fault() 实际应用该对象，并通过 do_set_pte() 安装页表项（并将其添加到反向映射和 LRU 列表中）。

### 6.4.1 页簇锁

在执行这些操作时，我们会进入一种状态，此时页簇可能会被更新，因此在锁释放之前，必须将其视为不可用于任何进一步的操作——这是为了确保页簇在整个操作期间保持稳定，即不会以与正在进行的操作产生竞争的方式被修改，例如移除映射或类似的变更。

在以下每个操作中，共享的 __do_fault() 处理程序会获取页簇锁，而用于完成缺页异常的共享逻辑 finish_fault() 则假定该锁在整个过程中一直被持有。

```text
These locks are acquired via folio_lock() or the struct page equivalent
lock_page() and unlocked via folio_unlock() or unlock_page().
```

缺页异常处理程序可以通过 VM_FAULT_LOCKED 来指示它们已经获取了此锁，并且在发生缺页异常或 page_mkwrite 时预期会这样做，对于未获取锁的情况则有特殊处理。

需要注意的是，这些函数不仅仅是设置或清除页簇的 PG_locked 标志，而是会睡眠并等待该标志被清除。

<!-- page: 403 -->

围绕这些锁及其与页缓存操作（如回写）的交互，存在大量复杂的机制，但我们将在页缓存章节中详细讨论这一主题。

我们将在第 6.8 节中检查上述 __do_fault() 和 finish_fault() 的共享逻辑，与此同时，让我们逐一检查这些处理程序：

## 6.5 非匿名读缺页异常

非匿名读缺页异常由 do_read_fault() 处理，如清单 6-26 所示。

```text
4509 static vm_fault_t do_read_fault(struct vm_fault *vmf)
4510 {
4511          vm_fault_t ret = 0;
4512
4513           /*
4514           * Let's call ->map_pages() first and use ->fault() as fallback
4515           * if page by the offset is not ready to be mapped (cold cache or
4516           * something).
4517            */
4518          if (should_fault_around(vmf)) {
4519                  ret = do_fault_around(vmf);
4520                  if (ret)
4521                          return ret;
4522           }
4523
4524          ret = __do_fault(vmf);
4525          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE | VM_FAULT_RETRY)
))
4526                  return ret;
4527
4528          ret |= finish_fault(vmf);
4529          unlock_page(vmf->page);
4530          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE | VM_FAULT_RETRY)
))
4531                  put_page(vmf->page);
4532          return ret;
4533 }
Listing 6-26: mm/memory.c: do_read_fault()
```

这大部分只是调用 __do_fault() 来填充 struct vm_fault 对象，并调用 finish_fault() 来应用已缺页异常的内存，同时小心处理错误状态。

然而，关键区别在于缺页异常环绕（fault-around）逻辑——当从文件读取时，如果我们能够映射容易获取的页，这通常是有用的，基于一个通常合理的假设，即后续的页很可能接下来会被读取（即仅执行次要缺页异常）。

<!-- page: 404 -->

一个典型的例子是，文件的许多页簇存在于页缓存中，但尚未映射到发生缺页异常的 VMA 中。在这种情况下，简单地映射这些页簇相对便宜，但如果它们必须从磁盘检索，情况则不然。

这与预读不同，预读是从磁盘加载页簇到页缓存中，以预期进一步的读取，这是一个昂贵的操作。缺页异常环绕由文件系统通过 struct vm_area_struct (VMA) 的 struct vm_operations_struct vm_ops->map_pages 处理程序指定，这通常委托给通用的 filemap_map_pages()。

是否发生缺页异常环绕由 should_fault_around() 决定，并由静态变量 fault_around_bytes 中介，其默认值为 64 KiB，但可以通过 debugfs 可调参数 /sys/kernel/debug/fault_around_bytes 进行配置。

该值必须等于 2 的幂，即页顺序（page order），如果指定了其他值，则向下舍入到最近的此类值（这在 fault_around_bytes_set() 中完成）。它也必须不大于 PTE 可以映射的区域，即 PTRS_PER_PTE 页，因为它不跨越页边界。

重要提示：这意味着缺页异常“环绕”的范围确实是围绕地址的。例如，如果缺页异常引入了 16 页（对于 4 KiB 页大小的默认值），那么将是包含缺页异常地址的 16 页，而不是紧随其后的那些页。

例如，如果缺页异常地址是 0xe000，那么范围 0 到 0xf000（包含两端）内的地址将被缺页异常引入，而不是 0xe000 或之后的 16 页（向前读取是预读所做的，是不同的，在第 9.7 节的页缓存章节中讨论）。检查如清单 6-27 所示的 should_fault_around()。

```text
4496 /* Return true if we should do read fault-around, false otherwise */
4497 static inline bool should_fault_around(struct vm_fault *vmf)
4498 {
4499          /* No ->map_pages?  No way to fault around... */
4500          if (!vmf->vma->vm_ops->map_pages)
4501                  return false;
4502
4503          if (uffd_disable_fault_around(vmf->vma))
4504                  return false;
4505
4506          return fault_around_bytes >> PAGE_SHIFT > 1;
4507 }
Listing 6-27: mm/memory.c: should_fault_around()
```

除了 userfaultfd 特定的检查（超出本书范围）外，这只是检查 map_pages 处理程序是否可用，以及 fault_around_bytes 是否指定了至少 1 页。

实际的缺页异常环绕在 do_fault_around() 中执行。如果它返回非 0 值，则表示发生了错误，或者

<!-- page: 405 -->

读缺页异常地址已经被缺页异常引入（这将报告为 VM_FAULT_NOPAGE），我们不应继续执行缺页异常。

### 如清单 6-28 所示，检查此函数。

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

<!-- page: 406 -->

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
Listing 6-28: mm/memory.c: do_fault_around()
```

这将操作委托给 struct vm_area_struct (VMA) 的对象，其 struct vm_operations_struct vm_ops->map_pages 处理程序接收 struct vm_fault 对象以及要在 start_pgoff 和 end_pgoff 中映射的偏移量范围。在调用此处理程序之前，如果 PMD 项未设置，我们会“预分配”一个新的 PTE 表，并将其放置在 prealloc_pte 字段中供处理程序使用。

我们执行此预分配是为了避免 map_pages 处理程序内部从原子上下文调用分配器时可能出现的问题（引入于 7267ec008b5c: mm: postpone page table allocation until we have page to map 并在 f9ce0be71d1f: mm: Cleanup faultaround and finish_fault() codepaths 中完善）。

其余代码计算 start_pgoff 和 end_pgoff 应该是什么值。这相当棘手，因此我们将仔细检查：

- 我们确定 fault_around_bytes 指定的页数，并将其存储在 nr_pages 中。

- 我们获取故障周围块大小粒度的掩码，即对于 64 KiB，这将按 64 KiB 的块屏蔽内存*。

- 我们希望保持我们跨越的范围对齐到故障周围值，该值保证是 2 的幂，之后我们仅故障调入这些页 – 这意味着我们保证不会跨越页表边界†。为什么？虚拟地址根据页表的结构，对齐到它们跨越的地址范围，例如，除非虚拟地址通过一个对齐到 2 MiB 的值（PTE 表可以映射的范围），否则你不可能跨越 PTE 页表边界。由于我们明确限制 fault_around_bytes 至少等于基础页的大小，小于 2 MiB 且为 2 的幂，并且我们将故障调入地址的起始和结束范围对齐到该值，因此根本不可能

*. 这使用了一个非常常见的位运算技巧 – 如果你从 2 的幂中减去 1，你会得到其低位的掩码（例如 0b01000 得到 0b00111），然后如果你对该值取补，你会屏蔽高位，包括该位值（例如 0b01000 得到 0b111...11000）。 †. 页表边界是指虚拟地址的递增导致映射由至少一个不同的页表指定的点，例如从一个 PTE 移动到另一个 PTE，或从一个 PMD 移动到另一个 PMD，等等（如果映射地址的页表项位于多个页表的最后一个条目中，则可能一次跨越多个页表）。

<!-- page: 407 -->

步出页表的边界（注意，我们还将该范围限制在包含它的 VMA 范围内）。例如，从 0x200000 开始、大小为 0x200000 字节的范围将在 0x3fffff 处终止，不会跨越边界。

- 回到代码，我们将之前获得的掩码应用于我们的地址，使其对齐到 fault_around_bytes。我们必须考虑到这可能会导致一个小于起始地址的值，例如，考虑 vm_start 为 0x51000 且地址为 0x5f000，如果我们要对齐到 0x10000，这将导致地址为 0x50000，这先于 VMA。我们通过“钳制”到 VMA 的起始位置来解决这个问题，如果它超过我们的对齐值。

- 早些时候，我们将 start_pgoff 设置为 struct vm_fault->pgoff 字段（由 linear_page_index() 设置），该字段已经根据地址在 VMA 中的页偏移量进行了偏移。我们必须考虑到起始地址现在可能与此偏移，因此从 start_pgoff 中减去适当的值。

- 接下来，我们必须获取要映射的包含结束页偏移量 end_pgoff。事实是，我们必须将故障周围的范围起始“钳制”到 VMA 的起始位置，这带来了一个问题 – 该值可能没有对齐到 nr_pages，因此如果我们简单地加上 nr_pages，我们可能会无论如何都越过页边界。我们也可能超过 VMA 的 vm_end。为了解决这个问题，我们必须选择三个值中的最小值 – PTE 的末尾、vm_end 以及简单地偏移 nr_pages - 1。我们必须记住，我们的 start_pgoff 值不仅编码了地址在 VMA 内的偏移，还编码了 VMA 本身在底层页缓存对象（通常是文件）中的偏移，因此这里需要一些复杂的操作。要获取将映射到最终 PTE 条目的偏移量，我们必须从 start_pgoff 中减去目标起始地址未与 PTE 对齐的部分，即通过对 PTRS_PER_PTE 的低位进行掩码，然后偏移页表中的最大索引（因为 end_pgoff 是一个包含边界），即加上 PTRS_PER_PTE - 1。我们将此放在 end_pgoff 中。另外两个值很简单 – 我们可以通过将其跨越的页数（通过 vma_pages()）加到 VMA 的 vm_pgoff 并减去 1 来确定相对于页偏移量的 vm_end。获取故障周围块的末尾非常简单 – 我们只需将 start_pgoff 偏移 nr_pages - 1。

- 我们现在拥有 start_pgoff 和 end_pgoff，并准备好调用 map_pages 处理程序。

我们在第 9 章页缓存部分的 9.8 节中讨论默认 map_pages 处理程序的规范。

<!-- page: 408 -->

## 6.6 非匿名 MAP_PRIVATE 写时复制页

### 缺页异常

当通过 mmap() 获取文件映射但指定了 MAP_PRIVATE 时，这需要特殊处理——如果发生读缺页异常，这将导致一个写时复制（Copy on Write）映射，除了被映射为只读外，在硬件层面它与共享映射是等效的。

然而，一旦发生写缺页异常，页簇会被复制到一个匿名页中。因此，这就产生了一种边缘情况：一个非匿名映射可能会经历写时复制缺页异常。

重要的是，如果文件映射被截断，使得某个已映射的页不再有效（例如，文件以 O_TRUNC 标志打开以进行覆盖，或者调用 ftruncate() 并将大小设置为小于或等于已映射页的大小），则该映射将被无效化，从而丢失写入到任何此类写时复制匿名页中的所有数据。

这正是此类映射具有危险性的原因——底层文件必须保持完整，这些映射才能保持有效。共享映射也是如此，但区别在于，写入共享映射的数据会被回写到底层文件，因此不会丢失。

这种边缘情况通过 do_cow_fault() 进行处理（省略了超出范围的 cgroup 处理），如清单 6-29 所示。

```text
4535 static vm_fault_t do_cow_fault(struct vm_fault *vmf)
4536 {
4537          struct vm_area_struct *vma = vmf->vma;
4538          vm_fault_t ret;
4539
4540          if (unlikely(anon_vma_prepare(vma)))
4541                  return VM_FAULT_OOM;
4542
4543          vmf->cow_page = alloc_page_vma(GFP_HIGHUSER_MOVABLE, vma, vmf->address
);
4544          if (!vmf->cow_page)
4545                  return VM_FAULT_OOM;
...
4554          ret = __do_fault(vmf);
4555          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE | VM_FAULT_RETRY)
))
4556                  goto uncharge_out;
4557          if (ret & VM_FAULT_DONE_COW)
4558                  return ret;
4559
4560          copy_user_highpage(vmf->cow_page, vmf->page, vmf->address, vma);
4561          __SetPageUptodate(vmf->cow_page);
4562
4563          ret |= finish_fault(vmf);
4564          unlock_page(vmf->page);
4565          put_page(vmf->page);
```

<!-- page: 409 -->

```text
4566          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE | VM_FAULT_RETRY)
))
4567                  goto uncharge_out;
4568          return ret;
4569 uncharge_out:
4570          put_page(vmf->cow_page);
4571          return ret;
4572 }
Listing 6-29: mm/memory.c: do_cow_fault()
```

这在某种程度上类似于 do_anonymous_page()（参见清单 6-19），不同之处在于，它不是通过 alloc_zeroed_user_highpage_movable() 分配一个用于复制的页，而是直接使用 alloc_page_vma() 并指定 GFP_HIGHUSER_MOVABLE 进行分配。由于我们将直接复制数据到该页中，因此无需将其清零。

此外，这个分配的页被放置在 struct vm_fault->cow_page 字段中，而不是 page 字段中；如果无法进行此类分配，则返回 VM_FAULT_OOM 以指示内存不足状态。

在此之前，我们通过 anon_vma_prepare() 设置反向映射（同样，参见第 7 章以获取更深入的说明），因为该映射现在已成为匿名映射。

然而，这与匿名页缺页异常不同，我们必须调用 __do_fault() 来填充 struct vm_fault->page 字段，以便我们将数据复制到 cow_page 中。

如果出现错误，我们释放对 cow_page 的引用并退出。否则，如果返回 VM_FAULT_DONE_COW，这表明写时复制已经为我们执行完毕，我们可以直接返回。

如果上述两种情况都不成立，我们现在将拥有指向页缓存条目页簇的指针（位于 page 中）以及指向写时复制匿名页页簇的指针（位于 cow_page 中）。然后，我们必须通过 copy_user_highpage() 执行复制，在 64 位系统上，这等效于调用 copy_user_page()，通过 page_to_virt() 获取指定页簇的内核虚拟地址，这相当于执行 memcpy()。

与匿名页缺页异常一样，我们在将缺页异常的完成（包括建立页表项）委托给 finish_fault() 之前，为 cow_page 分配页标志PG_uptodate。

在此阶段，该页将被锁定（由 __do_fault() 锁定），因此我们解锁它，然后通过 put_page() 移除对它的引用。最后，在返回之前，我们检查错误条件或表明 cow_page 未被使用的条件（在这种情况下，从 cow_page 中释放一个引用）。

## 6.7 非匿名共享写缺页异常

当一个非匿名页发生缺页异常，且该页被映射为共享（即使用 MAP_SHARED 进行 mmap()），转化为 VMA 拥有 VM_SHARED 标志，并且

<!-- page: 410 -->

### 此前未发生读缺页异常，它将经历共享写缺页异常，由 do_shared_fault() 处理，如清单 6-30 所示。

```text
4574 static vm_fault_t do_shared_fault(struct vm_fault *vmf)
4575 {
4576          struct vm_area_struct *vma = vmf->vma;
4577          vm_fault_t ret, tmp;
4578
4579          ret = __do_fault(vmf);
4580          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE | VM_FAULT_RETRY)
))
4581                  return ret;
4582
4583           /*
4584           * Check if the backing address space wants to know that the page is
4585           * about to become writable
4586            */
4587          if (vma->vm_ops->page_mkwrite) {
4588                  unlock_page(vmf->page);
4589                  tmp = do_page_mkwrite(vmf);
4590                  if (unlikely(!tmp ||
4591                                  (tmp & (VM_FAULT_ERROR | VM_FAULT_NOPAGE)))) {
4592                          put_page(vmf->page);
4593                          return tmp;
4594                    }
4595           }
4596
4597          ret |= finish_fault(vmf);
4598          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE |
4599                                          VM_FAULT_RETRY))) {
4600                  unlock_page(vmf->page);
4601                  put_page(vmf->page);
4602                  return ret;
4603           }
4604
4605          ret |= fault_dirty_shared_page(vmf);
4606          return ret;
4607 }
Listing 6-30: mm/memory.c: do_shared_fault()
```

与其他非匿名缺页异常处理器一样，这通过 __do_fault() 执行实际的缺页异常处理，执行错误检查，并通过 finish_fault() 建立新的映射，但在两个方面有所不同——如果 struct vm_area_struct (VMA) 的对象 struct vm_operations_struct vm_ops->page_mkwrite 处理器被指定，则表明底层文件系统或等效组件希望在共享页簇变为可写时收到通知；其次，脏页状态通过 fault_dirty_shared_page() 进行更新。

<!-- page: 411 -->

### 检查 do_page_mkwrite()（省略超出范围的交换空间逻辑），如清单 6-31 所示。

```text
2953 /*
2954   * Notify the address space that the page is about to become writable so that
2955   * it can prohibit this or wait for the page to get into an appropriate state.
2956   *
2957   * We do this without the lock held, so that it can sleep if it needs to.
2958   */
2959 static vm_fault_t do_page_mkwrite(struct vm_fault *vmf)
2960 {
2961          vm_fault_t ret;
2962          struct page *page = vmf->page;
2963          unsigned int old_flags = vmf->flags;
2964
2965          vmf->flags = FAULT_FLAG_WRITE|FAULT_FLAG_MKWRITE;
...
2971          ret = vmf->vma->vm_ops->page_mkwrite(vmf);
2972          /* Restore original flags so that caller is not surprised */
2973          vmf->flags = old_flags;
2974          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE)))
2975                  return ret;
2976          if (unlikely(!(ret & VM_FAULT_LOCKED))) {
2977                  lock_page(page);
2978                  if (!page->mapping) {
2979                          unlock_page(page);
2980                          return 0; /* retry */
2981                    }
2982                  ret |= VM_FAULT_LOCKED;
2983          } else
2984                  VM_BUG_ON_PAGE(!PageLocked(page), page);
2985          return ret;
2986 }
Listing 6-31: mm/memory.c: do_page_mkwrite()
```

这允许底层文件系统拒绝授予页簇的写访问权限，或者执行允许此操作所需的步骤，无论是只读映射变为可写时（从 wp_page_shared() 调用，见第 6.9 节讨论），还是在此处当共享映射在没有中间读取的情况下首次被写入时。

```text
This ultimately invokes the struct vm_area_struct (VMA)’s object
struct vm_operations_struct vm_ops->page_mkwrite handler with the flags
FAULT_FLAG_WRITE and FAULT_FLAG_MKWRITE set.
```

在此之后，如果引发错误或者指示缺页异常已通过其他方式处理，我们将退出。如有必要，我们重新锁定页簇，并且如果地址空间不再有效（表明文件截断或页簇相对于其关联的 struct address_space 的其他形式的失效），则

<!-- page: 412 -->

该函数返回 0，这指示 do_shared_fault() 缺页异常已完成（并将重新触发缺页异常）。

与其他缺页异常处理程序之间的另一个区别是调用了 fault_dirty_shared_page()，它用于处理只读非匿名映射变为可写（见第 6.9 节对此情况的讨论）或如此处所示，新写入的共享映射的情况。

调用此函数时页簇已被锁定，这意味着它可以依赖页簇在整个操作期间保持稳定，并在完成时释放锁。我们将此函数的细节讨论推迟到页缓存章节。

## 6.8 共享非匿名缺页异常逻辑

非匿名缺页异常处理程序共享逻辑——__do_fault() 执行页簇的实际缺页异常处理，并在过程中对其进行锁定，而 finish_fault() 执行已缺页异常处理页簇的实际映射（并假定其已被锁定）。

让我们首先检查 __do_fault()，省略超出范围的页投毒逻辑，如清单 6-32 所示。

```text
4142 /*
4143   * The mmap_lock must have been held on entry, and may have been
4144   * released depending on flags and vma->vm_ops->fault() return value.
4145   * See filemap_fault() and __lock_page_retry().
4146   */
4147 static vm_fault_t __do_fault(struct vm_fault *vmf)
4148 {
4149          struct vm_area_struct *vma = vmf->vma;
4150          vm_fault_t ret;
4151
4152           /*
4153           * Preallocate pte before we take page_lock because this might lead to
4154           * deadlocks for memcg reclaim which waits for pages under writeback:
4155           *                              lock_page(A)
4156           *                              SetPageWriteback(A)
4157           *                              unlock_page(A)
4158           * lock_page(B)
4159           *                              lock_page(B)
4160           * pte_alloc_one
4161           *   shrink_page_list
4162           *     wait_on_page_writeback(A)
4163           *                              SetPageWriteback(B)
4164           *                              unlock_page(B)
4165           *                              # flush A, B to clear the writeback
4166            */
4167          if (pmd_none(*vmf->pmd) && !vmf->prealloc_pte) {
4168                  vmf->prealloc_pte = pte_alloc_one(vma->vm_mm);
4169                  if (!vmf->prealloc_pte)
```

<!-- page: 413 -->

```text
4170                          return VM_FAULT_OOM;
4171           }
4172
4173          ret = vma->vm_ops->fault(vmf);
4174          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE | VM_FAULT_RETRY
|
4175                              VM_FAULT_DONE_COW)))
4176                  return ret;
...
4195          if (unlikely(!(ret & VM_FAULT_LOCKED)))
4196                  lock_page(vmf->page);
4197           else
4198                  VM_BUG_ON_PAGE(!PageLocked(vmf->page), vmf->page);
4199
4200          return ret;
4201 }
Listing 6-32: mm/memory.c: __do_fault()
```

此逻辑以对 PTE 预分配的谨慎处理开始，如果 PMD 项未指向 PTE 且尚未预分配，则进行预分配。这是为了避免在回写过程中发生死锁（我们在页缓存章节中讨论的主题），如果缺页异常逻辑必须执行此分配。这是在提交 63f3655f9501: mm, memcg: fix reclaim deadlock with writeback 中添加的，并得到了很好的描述。接下来，我们将缺页异常处理简单地委托给底层 struct vm_area_struct (VMA) 对象的 struct vm_operations_struct vm_ops->fault 处理程序，然后检查错误或需要我们在不采取进一步操作的情况下退出的情况，在这种情况下我们提前退出。

最后，我们检查缺页异常处理程序是否确实锁定了页簇（通过 VM_FAULT_LOCKED 标志），如果没有，则我们自己进行锁定，因为调用者期望在此操作之后页簇已被锁定，这样我们就可以安全地映射它，而不用担心它从我们脚下消失。

此处理程序中实际实现的细节，通常委托给 filemap_fault()，在页缓存章节中详细讨论。

一旦页簇被缺页异常处理引入，我们必须在页簇被锁定期间将其建立在其映射中并执行最终设置。这由 finish_fault() 处理（省略超出范围的大页和 devmap 处理），如清单 6-33 所示。

```text
4330 /**
4331   * finish_fault - finish page fault once we have prepared the page to fault
4332   *
4333   * @vmf: structure describing the fault
4334   *
4335   * This function handles all that is needed to finish a page fault once the
4336   * page to fault in is prepared. It handles locking of PTEs, inserts PTE for
4337   * given page, adds reverse page mapping, handles memcg charges and LRU
```

<!-- page: 414 -->

```text
4338   * addition.
4339   *
4340   * The function expects the page to be locked and on success it consumes a
4341   * reference of a page being mapped (for the PTE which maps it).
4342   *
4343   * Return: %0 on success, %VM_FAULT_ code in case of error.
4344   */
4345 vm_fault_t finish_fault(struct vm_fault *vmf)
4346 {
4347          struct vm_area_struct *vma = vmf->vma;
4348          struct page *page;
4349          vm_fault_t ret;
4350
4351          /* Did we COW the page? */
4352          if ((vmf->flags & FAULT_FLAG_WRITE) && !(vma->vm_flags & VM_SHARED))
4353                  page = vmf->cow_page;
4354           else
4355                  page = vmf->page;
4356
4357           /*
4358           * check even for read faults because we might have lost our CoWed
4359           * page
4360            */
4361          if (!(vma->vm_flags & VM_SHARED)) {
4362                  ret = check_stable_address_space(vma->vm_mm);
4363                  if (ret)
4364                          return ret;
4365           }
4366
4367          if (pmd_none(*vmf->pmd)) {
...
4374                  if (vmf->prealloc_pte)
4375                          pmd_install(vma->vm_mm, vmf->pmd, &vmf->prealloc_pte);
4376                  else if (unlikely(pte_alloc(vma->vm_mm, vmf->pmd)))
4377                          return VM_FAULT_OOM;
4378           }
...
4387          vmf->pte = pte_offset_map_lock(vma->vm_mm, vmf->pmd,
4388                                        vmf->address, &vmf->ptl);
4389
4390          /* Re-check under ptl */
4391          if (likely(!vmf_pte_changed(vmf))) {
4392                  do_set_pte(vmf, page, vmf->address);
4393
4394                  /* no need to invalidate: a not-present page won't be cached
*/
4395                  update_mmu_cache(vma, vmf->address, vmf->pte);
```

<!-- page: 415 -->

```text
4396
4397                  ret = 0;
4398          } else {
4399                  update_mmu_tlb(vma, vmf->address, vmf->pte);
4400                  ret = VM_FAULT_NOPAGE;
4401           }
4402
4403          pte_unmap_unlock(vmf->pte, vmf->ptl);
4404          return ret;
4405 }
Listing 6-33: mm/memory.c: finish_fault()
```

我们首先确定 struct vm_fault 对象中哪个字段实际包含被调入的页——如果这是一个 MAP_PRIVATE 映射且发生了写缺页异常，则是 cow_page，否则它位于 page 字段中。

然后，在 MAP_PRIVATE 的情况下，我们通过 check_stable_address_space() 对地址空间的状态进行仔细检查，因为如果 OOM 杀手（Out Of Memory killer）已被激活，我们的写时复制页可能会在我们脚下消失（有关此问题的更多信息，请参阅 OOM 杀手章节）。

如果页表项尚未分配，我们在通过 pte_offset_map_lock() 获取页表项锁之前，要么从预分配的页表项中分配，要么直接分配（再次注意，对于 64 位架构，不需要“映射”）。

在获取页表项锁后，我们通过 vmf_pte_changed() 检查页表项是否已更改——如果是，我们返回 VM_FAULT_NOPAGE 以指示它已在脚下发生变化，因此不需要已分配的页。考察该函数，如清单 6-34 所示。

```text
4322 static bool vmf_pte_changed(struct vm_fault *vmf)
4323 {
4324          if (vmf->flags & FAULT_FLAG_ORIG_PTE_VALID)
4325                  return !pte_same(*vmf->pte, vmf->orig_pte);
4326
4327          return !pte_none(*vmf->pte);
4328 }
Listing 6-34: mm/memory.c: vmf_pte_changed()
```

如果存储了原始页表项（即当时已为相应的 PMD 分配了页表，因此即使为空也能获取原始页表项），则我们通过将其与原始值进行比较，检查在我们获取页表锁之前它是否已发生变化。

如果没有，则当时未分配页表，因此已分配了一个页表，其中每个页表项均为空，我们可以通过检查它是否仍然为空（使用 pte_none()）来查看是否有任何变化。

如果脚下没有任何变化，我们随后设置页表项以映射新调入的页，并通过 do_set_pte() 执行各种维护任务，如清单 6-35 所示。

<!-- page: 416 -->

```text
4290 void do_set_pte(struct vm_fault *vmf, struct page *page, unsigned long addr)
4291 {
4292          struct vm_area_struct *vma = vmf->vma;
4293          bool uffd_wp = pte_marker_uffd_wp(vmf->orig_pte);
4294          bool write = vmf->flags & FAULT_FLAG_WRITE;
4295          bool prefault = vmf->address != addr;
4296          pte_t entry;
4297
4298          flush_icache_page(vma, page);
4299          entry = mk_pte(page, vma->vm_page_prot);
4300
4301          if (prefault && arch_wants_old_prefaulted_pte())
4302                  entry = pte_mkold(entry);
4303           else
4304                  entry = pte_sw_mkyoung(entry);
4305
4306          if (write)
4307                  entry = maybe_mkwrite(pte_mkdirty(entry), vma);
4308          if (unlikely(uffd_wp))
4309                  entry = pte_mkuffd_wp(pte_wrprotect(entry));
4310          /* copy-on-write page */
4311          if (write && !(vma->vm_flags & VM_SHARED)) {
4312                  inc_mm_counter_fast(vma->vm_mm, MM_ANONPAGES);
4313                  page_add_new_anon_rmap(page, vma, addr);
4314                  lru_cache_add_inactive_or_unevictable(page, vma);
4315          } else {
4316                  inc_mm_counter_fast(vma->vm_mm, mm_counter_file(page));
4317                  page_add_file_rmap(page, vma, false);
4318           }
4319          set_pte_at(vma->vm_mm, addr, vmf->pte, entry);
4320 }
Listing 6-35: mm/memory.c: do_set_pte()
```

### 对于需要该操作的架构，指令缓存会被手动刷新，但 x86-64 并非如此。

然后，arch_wants_old_prefaulted_pte()（与 arm64 相关）和 pte_sw_mkyoung()（与 MIPS 相关）处理一些边缘情况的页表更新逻辑。这两者均与 x86-64 无关。

与 do_anonymous_page() 类似，如果缺页异常是写缺页异常，则 PTE 项会被标记为可写和脏页。这通过 maybe_mkwrite() 进行检查，该函数简单地将在其包含的 VMA 中指定了 VM_WRITE 的映射标记为可写。GUP 可以为非可写 VMA 触发写缺页异常，因此需要进行此检查。

最后，我们区分 MAP_PRIVATE 写时复制页和共享页——在这两种情况下，相关统计信息都会更新，而在前一种情况下，新缺页的页会被添加到匿名反向映射中

<!-- page: 417 -->

### 通过 page_add_new_anon_rmap()（有关此函数的详细检查，请参阅清单 7-20 和第 7.0.12 节）。

在后一种情况下，页簇通过 page_add_file_rmap() 添加到文件反向映射中（有关反向映射的更广泛讨论，请参阅第 7 章）。

## 6.9 写保护缺页异常

当写缺页异常发生时，如果存在映射但现有映射是只读的（尽管设置了 VM_WRITE），或者获取用户页（Get User Pages, GUP）逻辑请求通过 FAULT_FLAG_UNSHARE 解除匿名内存映射的共享，我们需要执行写时复制操作。这种情况由 do_wp_page() 处理，如图 6-4 所示。

do_wp_page()（持有 PTE 锁）

```text
Set vmf->page to
```
copyable page via

Return 0

```text
vm_normal_page()
To wp_page_reuse()
```
From

Yes

```text
If no vm_ops->pfn_mkwrite
wp_pfn_shared(),
wp_page_shared()
Yes
wp_pfn_shared()
```
Is NULL? Unshare?

No No

No

Yes, NULL page

```text
wp_page_reuse()
```
Is anon folio?

Shared writeable?

Yes, non-anonymous folio

No

No

Yes

Yes

Exclusive? Unshare?

```text
wp_page_copy()          wp_page_shared()
If no vm_ops->pfn_mkwrite
```
Yes

No

```text
To wp_page_reuse()
```
Yes

Return 0 refs > 3?

No

No

Is LRU folio?

```text
lru_add_drain()
```
Yes

Yes refs > 1 & swap cache?

No

No

```text
trylock_page()?
```
Yes

Yes

In swap cache?

```text
try_to_free_swap()
```
No

Yes

```text
unlock_page()
```
refs̸ = 1?

No

```text
page_move_anon_rmap()
unlock_page()
```
图 6-4：写保护缺页异常处理程序 do_wp_page() 的简化概述

![Vector illustrations or tables on PDF page 417](../images/page-0417-vector-snapshot.png)

<!-- page: 418 -->

请注意，对于尝试写入未设置 VM_WRITE 的 VMA 区域的情况，这已经由 access_error() 处理过了。

此函数适用于匿名和非匿名映射，因为当进程被 fork 时，匿名映射可能变为写时复制，而通过 MAP_PRIVATE 映射的非匿名映射也需要写时复制语义。

调用 do_wp_page() 时，包含该项的 PTE 表已被锁定。检查此函数，省略超出范围的 userfaultfd 和 KSM 逻辑，如清单 6-36 所示。

```text
3338 /*
3339   * This routine handles present pages, when
3340   * * users try to write to a shared page (FAULT_FLAG_WRITE)
3341   * * GUP wants to take a R/O pin on a possibly shared anonymous page
3342   *   (FAULT_FLAG_UNSHARE)
3343   *
3344   * It is done by copying the page to a new address and decrementing the
3345   * shared-page counter for the old page.
3346   *
3347   * Note that this routine assumes that the protection checks have been
3348   * done by the caller (the low-level page fault routine in most cases).
3349   * Thus, with FAULT_FLAG_WRITE, we can safely just mark it writable once we've
3350   * done any necessary COW.
3351   *
3352   * In case of FAULT_FLAG_WRITE, we also mark the page dirty at this point even
3353   * though the page will change only once the write actually happens. This
3354   * avoids a few races, and potentially makes it more efficient.
3355   *
3356   * We enter with non-exclusive mmap_lock (to exclude vma changes,
3357   * but allow concurrent faults), with pte both mapped and locked.
3358   * We return with mmap_lock still held, but pte unmapped and unlocked.
3359   */
3360 static vm_fault_t do_wp_page(struct vm_fault *vmf)
3361          __releases(vmf->ptl)
3362 {
3363          const bool unshare = vmf->flags & FAULT_FLAG_UNSHARE;
3364          struct vm_area_struct *vma = vmf->vma;
3365
3366          VM_BUG_ON(unshare && (vmf->flags & FAULT_FLAG_WRITE));
3367          VM_BUG_ON(!unshare && !(vmf->flags & FAULT_FLAG_WRITE));
...
3384          vmf->page = vm_normal_page(vma, vmf->address, vmf->orig_pte);
3385          if (!vmf->page) {
3386                  if (unlikely(unshare)) {
3387                          /* No anonymous page -> nothing to do. */
3388                          pte_unmap_unlock(vmf->pte, vmf->ptl);
3389                          return 0;
```

<!-- page: 419 -->

```text
3390                    }
3391
3392                    /*
3393                   * VM_MIXEDMAP !pfn_valid() case, or VM_SOFTDIRTY clear on a
3394                   * VM_PFNMAP VMA.
3395                     *
3396                   * We should not cow pages in a shared writeable mapping.
3397                   * Just mark the pages writable and/or call ops->pfn_mkwrite.
3398                     */
3399                  if ((vma->vm_flags & (VM_WRITE|VM_SHARED)) ==
3400                                       (VM_WRITE|VM_SHARED))
3401                          return wp_pfn_shared(vmf);
3402
3403                  pte_unmap_unlock(vmf->pte, vmf->ptl);
3404                  return wp_page_copy(vmf);
3405           }
3406
3407           /*
3408           * Take out anonymous pages first, anonymous shared vmas are
3409           * not dirty accountable.
3410            */
3411          if (PageAnon(vmf->page)) {
3412                  struct page *page = vmf->page;
3413
3414                    /*
3415                   * If the page is exclusive to this process we must reuse the
3416                   * page without further checks.
3417                     */
3418                  if (PageAnonExclusive(page))
3419                          goto reuse;
3420
3421                    /*
3422                   * We have to verify under page lock: these early checks are
3423                   * just an optimization to avoid locking the page and freeing
3424                   * the swapcache if there is little hope that we can reuse.
3425                     *
3426                   * PageKsm() doesn't necessarily raise the page refcount.
3427                     */
3428                  if (PageKsm(page) || page_count(page) > 3)
3429                          goto copy;
3430                  if (!PageLRU(page))
3431                            /*
3432                           * Note: We cannot easily detect+handle references
from
3433                           * remote LRU pagevecs or references to PageLRU()
pages.
3434                              */
```

<!-- page: 420 -->

```text
3435                          lru_add_drain();
3436                  if (page_count(page) > 1 + PageSwapCache(page))
3437                          goto copy;
3438                  if (!trylock_page(page))
3439                          goto copy;
3440                  if (PageSwapCache(page))
3441                          try_to_free_swap(page);
3442                  if (PageKsm(page) || page_count(page) != 1) {
3443                          unlock_page(page);
3444                          goto copy;
3445                    }
3446                    /*
3447                   * Ok, we've got the only page reference from our mapping
3448                   * and the page is locked, it's dark out, and we're wearing
3449                   * sunglasses. Hit it.
3450                     */
3451                  page_move_anon_rmap(page, vma);
3452                  unlock_page(page);
3453 reuse:
3454                  if (unlikely(unshare)) {
3455                          pte_unmap_unlock(vmf->pte, vmf->ptl);
3456                          return 0;
3457                    }
3458                  wp_page_reuse(vmf);
3459                  return VM_FAULT_WRITE;
3460          } else if (unshare) {
3461                  /* No anonymous page -> nothing to do. */
3462                  pte_unmap_unlock(vmf->pte, vmf->ptl);
3463                  return 0;
3464          } else if (unlikely((vma->vm_flags & (VM_WRITE|VM_SHARED)) ==
3465                                          (VM_WRITE|VM_SHARED))) {
3466                  return wp_page_shared(vmf);
3467           }
3468 copy:
3469           /*
3470           * Ok, we need to copy. Oh, well..
3471            */
3472          get_page(vmf->page);
3473
3474          pte_unmap_unlock(vmf->pte, vmf->ptl);
...
3479          return wp_page_copy(vmf);
3480 }
Listing 6-36: mm/memory.c: do_wp_page()
```

这首先断言，如果指定了 FAULT_FLAG_UNSHARE 标志，则不能指定 FAULT_FLAG_WRITE – 即它们是互斥的。

<!-- page: 421 -->

同样，如果未指定 FAULT_FLAG_UNSHARE，则必须指定 FAULT_FLAG_WRITE。

接下来，我们通过 vm_normal_page() 获取与 PTE 关联的 struct page 对象，并将其放入 struct vm_fault->page 字段。有关此内容的更多信息，请参阅第 6.12 节。然后，我们处理与 PTE 未关联可复制页对象的情况（即由 vm_normal_page() 处理的特殊情况 – 如果我们要解除共享，则只需退出即可，无需执行任何操作。

然而，如果没有映射可复制页且它是共享可写的 – 我们将操作委托给 wp_pfn_shared() – 这是针对设置了 VM_SHARED 的 VM_MIXEDMAP 或 VM_PFNMAP 映射的特定情况。当我们检查 wp_pfn_shared() 时，将在下文更详细地讨论这一点。

如果没有映射可复制页，且上述两种情况均不适用（例如，当映射指向零页时可能发生这种情况），则我们直接通过 wp_page_copy() 进行复制，同时释放 PTE 映射。

接下来，我们对匿名映射和非匿名映射进行分别处理 – 首先处理非匿名映射，因为这要简单得多。

### 6.9.1 非匿名页簇

如果我们要解除共享，则无需执行任何操作，因为此操作不支持非匿名页。

否则，我们检查非匿名 struct vm_area_struct (VMA) 是否可写且共享，如果是，则使用 wp_page_shared() 处理程序处理此缺页异常 – 这是 PTE 映射为只读的情况。

一个可写的共享非匿名映射具有只读 PTE（这是到达代码此位置所必须发生的情况）可能看起来有些奇怪，然而，当内存映射上的 vma_set_page_prot()，或在 mprotect() 修改内存区域保护时的 mprotect_fixup()，确定非匿名 VMA 在映射变为可写时需要通知（由 vma_wants_writenotify() 确定）时，确实会显式出现这种情况。

### 6.9.2 匿名页簇

匿名映射（具有可复制源页簇）构成了该函数复杂性的主要部分。其逻辑在于尽最大努力尝试复用页簇。我们首先执行最快的检查，然后经历一个移除不必要引用并查看这样做是否使复用成为可能（通过 wp_page_reuse()）的过程。

检查此部分（注意我们省略了超出范围的 Kernel Samepage Merging (KSM) 逻辑）：

匿名独占页簇 – 设置了 PG_anon_exclusive 页簇标志，这意味着只有一个且仅有一个对该页簇的引用，可以通过 wp_page_reuse() 直接复用。

<!-- page: 422 -->

过多的页簇引用 – 由于页簇尚未锁定，如果我们没有复用页簇的机会，则尝试避免锁定它。涉及 LRU 操作的页簇批次（例如 folio_add_lru()）在将页簇添加到页簇批次之前会获取页簇的引用（有关页簇批次的详细信息，请参阅第 11.7 节），此外可能还有交换缓存引用（有关交换缓存的详细信息，请参阅交换空间章节）。因此，如果页簇的引用数（由 page_count() 确定，该函数委托给 folio_ref_count() 并最终原子地读取页簇的 _refcount 字段）超过这 3 个潜在的临时引用来源，那么尝试复用页簇真的不值得，我们直接通过 wp_page_copy() 快捷地复制页。

非 LRU 页簇 – 如果相关页簇是非 LRU 的，即它位于正在被添加到 LRU 列表或正在被移动过程中的页簇批次中，我们持有一个多余的引用。为了尝试廉价地清除此类引用，我们通过 lru_add_drain() 从本地 CPU 的 LRU 页簇批次中排空页簇。此操作及其相关的上述检查是在提交 d4c470970d45 – mm: optimize do_wp_page() for fresh pages in local LRU pagevecs 中添加的。

再次过多的页簇引用 – 现在我们已经排空了 LRU，我们显式检查是否除了交换缓存引用外还有额外的引用 – 如果是，则我们必须复制。

释放交换缓存 – 我们首先尝试通过 trylock_page() 锁定页簇，这是一个非睡眠锁 – 如果失败，则我们直接复制页簇。现在已锁定，我们可以可靠地检查页簇是否在交换缓存中，并尝试使用 try_to_free_swap() 快速将其从中释放。有关交换缓存的更多信息，请参阅交换空间章节。

最终过多的页簇引用检查 – 现在，如果我们有超过 1 个引用，我们已没有更多技巧来减少它们。那么我们肯定处于必须复制页簇的情况。

页簇复用 – 我们终于到达了一个确定只有一个引用并可以继续尝试复用页簇而不是复制它的点。我们首先调用 page_move_anon_rmap()，它将页簇的 mapping 字段设置为包含该页簇的 struct vm_area_struct (VMA) 所指向的 struct anon_vma 对象。例如，如果一个进程缺页异常引入了一个页簇，fork 后父进程将其解除映射，而子进程访问该页簇触发写缺页异常，此逻辑将指向子进程的 anon_vma（有关此内容的更多信息，请参阅第 7 章）。此函数还设置 PG_anon_exclusive 以指示页簇现在被独占映射。之后，通过 unlock_page() 解锁页簇，并检查我们是否在进行 GUP 解除共享 – 如果是，则缺页异常已完成且解除共享成功。最后，对于所有其他情况，我们通过 wp_page_reuse() 复用页簇。

<!-- page: 423 -->

### 6.9.3 页簇/PFN 共享

当非匿名或非页簇支持（关于这些内容的更多信息，请参见第 6.12 节）的共享可写映射发生写缺页异常时，我们分别通过 wp_page_shared() 处理前一种情况，通过 wp_pfn_shared() 处理后一种情况。

发生此类缺页异常的主要原因是，该映射被有意标记为只读，以便在映射变为可写时通知底层文件系统，具体由 struct vm_area_struct (VMA) 的对象 struct vm_operations_struct 中的 vm_ops->page_mkwrite 或 vm_ops->pfn_mkwrite 处理程序分别决定。

两者最终都会调用 wp_page_reuse() 将页表项（PTE）标记为可写。这两个函数彼此相似，因为它们最终都会调用 mkwrite 处理程序，只是 wp_page_shared() 对底层页簇有额外的处理。首先考察 PFN 情况，如清单 6-37 所示。

```text
3282 /*
3283   * Handle write page faults for VM_MIXEDMAP or VM_PFNMAP for a VM_SHARED
3284   * mapping
3285   */
3286 static vm_fault_t wp_pfn_shared(struct vm_fault *vmf)
3287 {
3288          struct vm_area_struct *vma = vmf->vma;
3289
3290          if (vma->vm_ops && vma->vm_ops->pfn_mkwrite) {
3291                  vm_fault_t ret;
3292
3293                  pte_unmap_unlock(vmf->pte, vmf->ptl);
3294                  vmf->flags |= FAULT_FLAG_MKWRITE;
3295                  ret = vma->vm_ops->pfn_mkwrite(vmf);
3296                  if (ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE))
3297                          return ret;
3298                  return finish_mkwrite_fault(vmf);
3299           }
3300          wp_page_reuse(vmf);
3301          return VM_FAULT_WRITE;
3302 }
Listing 6-37: mm/memory.c: wp_pfn_shared()
```

如果没有 pfn_mkwrite 处理程序，则直接将缺页异常处理转发给 wp_page_reuse()。否则，释放 PTE 锁，以便 mkwrite 处理程序在必要时可以睡眠而不产生锁竞争，设置 FAULT_FLAG_MKWRITE 缺页标志以表明期望此缺页行为，并调用该处理程序本身。

如果出现错误或 VM_FAULT_NOPAGE 条件，我们直接以错误退出；否则，我们在 finish_mkwrite_fault() 中完成操作，该函数重新获取 PTE 锁（wp_page_reuse() 所期望的），并在调用 wp_page_reuse() 之前检查 PTE 是否在我们脚下发生了变化，如清单 6-38 所示。

<!-- page: 424 -->

```text
3248 /**
3249   * finish_mkwrite_fault - finish page fault for a shared mapping, making PTE
3250   *                        writeable once the page is prepared
3251   *
3252   * @vmf: structure describing the fault
3253   *
3254   * This function handles all that is needed to finish a write page fault in a
3255   * shared mapping due to PTE being read-only once the mapped page is prepared.
3256   * It handles locking of PTE and modifying it.
3257   *
3258   * The function expects the page to be locked or other protection against
3259   * concurrent faults / writeback (such as DAX radix tree locks).
3260   *
3261   * Return: %0 on success, %VM_FAULT_NOPAGE when PTE got changed before
3262   * we acquired PTE lock.
3263   */
3264 vm_fault_t finish_mkwrite_fault(struct vm_fault *vmf)
3265 {
3266          WARN_ON_ONCE(!(vmf->vma->vm_flags & VM_SHARED));
3267          vmf->pte = pte_offset_map_lock(vmf->vma->vm_mm, vmf->pmd, vmf->address
,
3268                                             &vmf->ptl);
3269           /*
3270           * We might have raced with another page fault while we released the
3271           * pte_offset_map_lock.
3272            */
3273          if (!pte_same(*vmf->pte, vmf->orig_pte)) {
3274                  update_mmu_tlb(vmf->vma, vmf->address, vmf->pte);
3275                  pte_unmap_unlock(vmf->pte, vmf->ptl);
3276                  return VM_FAULT_NOPAGE;
3277           }
3278          wp_page_reuse(vmf);
3279          return 0;
3280 }
Listing 6-38: mm/memory.c: finish_mkwrite_fault()
```

### 关于需要此机制的 VM_MIXEDMAP 和 VM_PFNMAP 映射的更多详细信息，请参见第 6.12 节。

在更常见的情况下，即具有只读映射的共享、可写非匿名映射（最可能是因为 VMA 满足 vma_wants_writenotify()），写缺页异常由 wp_page_shared() 处理，如清单 6-39 所示。

```text
3304 static vm_fault_t wp_page_shared(struct vm_fault *vmf)
3305          __releases(vmf->ptl)
3306 {
3307          struct vm_area_struct *vma = vmf->vma;
```

<!-- page: 425 -->

```text
3308          vm_fault_t ret = VM_FAULT_WRITE;
3309
3310          get_page(vmf->page);
3311
3312          if (vma->vm_ops && vma->vm_ops->page_mkwrite) {
3313                  vm_fault_t tmp;
3314
3315                  pte_unmap_unlock(vmf->pte, vmf->ptl);
3316                  tmp = do_page_mkwrite(vmf);
3317                  if (unlikely(!tmp || (tmp &
3318                                        (VM_FAULT_ERROR | VM_FAULT_NOPAGE)))) {
3319                          put_page(vmf->page);
3320                          return tmp;
3321                    }
3322                  tmp = finish_mkwrite_fault(vmf);
3323                  if (unlikely(tmp & (VM_FAULT_ERROR | VM_FAULT_NOPAGE))) {
3324                          unlock_page(vmf->page);
3325                          put_page(vmf->page);
3326                          return tmp;
3327                    }
3328          } else {
3329                  wp_page_reuse(vmf);
3330                  lock_page(vmf->page);
3331           }
3332          ret |= fault_dirty_shared_page(vmf);
3333          put_page(vmf->page);
3334
3335          return ret;
3336 }
Listing 6-39: mm/memory.c: wp_page_shared()
```

这保持了与 wp_pfn_shared() 相同的结构，只是增加了处理底层页簇争用的机制。第一个区别在于，我们在操作期间通过 get_page() 增加页簇的引用计数，并在退出时通过 put_page() 减少它。

如果存在 page_mkwrite 处理程序，我们通过 do_page_mkwrite() 调用它（如第 6.7 节、清单 6-31 中所述，当 do_shared_fault() 调用它时），如果成功，它会获取页簇锁。此操作在 PTE 表未加锁的情况下执行，以允许处理程序睡眠。

最后，此处理调用上述的 finish_mkwrite_fault() 以重新获取 PTE 锁，并调用 wp_page_reuse() 以重用底层页簇。

如果 VMA 不需要通知共享映射变为可写（即它没有 page_mkwrite 处理程序），则该函数简单地调用 wp_page_reuse() 并锁定页簇。

<!-- page: 426 -->

处理该映射现在已被标记为脏页的事实是通过 fault_dirty_shared_page() 完成的，该函数期望底层页簇已被锁定。完成后，我们丢弃页簇引用，因为我们不再需要担心它在此操作期间从我们脚下消失。考察此函数，如清单 6-40 所示。

```text
2988 /*
2989   * Handle dirtying of a page in shared file mapping on a write fault.
2990   *
2991   * The function expects the page to be locked and unlocks it.
2992   */
2993 static vm_fault_t fault_dirty_shared_page(struct vm_fault *vmf)
2994 {
2995          struct vm_area_struct *vma = vmf->vma;
2996          struct address_space *mapping;
2997          struct page *page = vmf->page;
2998          bool dirtied;
2999          bool page_mkwrite = vma->vm_ops && vma->vm_ops->page_mkwrite;
3000
3001          dirtied = set_page_dirty(page);
3002          VM_BUG_ON_PAGE(PageAnon(page), page);
3003           /*
3004           * Take a local copy of the address_space - page.mapping may be zeroed
3005           * by truncate after unlock_page().   The address_space itself remains
3006           * pinned by vma->vm_file's reference.  We rely on unlock_page()'s
3007           * release semantics to prevent the compiler from undoing this copying
.
3008            */
3009          mapping = page_rmapping(page);
3010          unlock_page(page);
3011
3012          if (!page_mkwrite)
3013                  file_update_time(vma->vm_file);
3014
3015           /*
3016           * Throttle page dirtying rate down to writeback speed.
3017            *
3018           * mapping may be NULL here because some device drivers do not
3019           * set page.mapping but still dirty their pages
3020            *
3021           * Drop the mmap_lock before waiting on IO, if we can. The file
3022           * is pinning the mapping, as per above.
3023            */
3024          if ((dirtied || page_mkwrite) && mapping) {
3025                  struct file *fpin;
3026
3027                  fpin = maybe_unlock_mmap_for_io(vmf, NULL);
3028                  balance_dirty_pages_ratelimited(mapping);
```

<!-- page: 427 -->

```text
3029                  if (fpin) {
3030                          fput(fpin);
3031                          return VM_FAULT_COMPLETED;
3032                    }
3033           }
3034
3035          return 0;
3036 }
Listing 6-40: mm/memory.c: fault_dirty_shared_page()
```

这在一定程度上与页缓存逻辑重叠，鉴于页缓存是一个庞大且重要的主题，我将其推迟到页缓存章节详细讨论，但在此处我们将简要提及。请参阅该章节以获取更深入的考察。

页簇本身被标记为脏，并且针对此操作执行的任何 struct address_mapping 处理都在 set_page_dirty() 中完成（它是 folio_mark_dirty() 的遗留封装）。

完成此操作后，我们通过 page_rmapping() 获取该页簇的 address_mapping 对象，并解锁该页簇。这种操作序列是必需的，以处理以下事实：截断（truncation）可能导致在未持锁的情况下将映射清零。

如果不存在 page_mkwrite 处理程序，则与映射关联的文件会通过 file_update_time() 更新其 ctime 和 mtime 字段。

最后，如果页簇成功被标记为脏，或者存在 page_mkwrite 处理程序（且已被调用），并且存在其 address_space 映射，则如果可能，我们会立即释放 struct mm_struct 的 mmap_lock 锁，因为我们即将等待 I/O，并希望减少竞争。

我们通过 Listing 6-41 中所示的 maybe_unlock_mmap_for_io() 来确定是否可以这样做。

```text
607  static inline struct file *maybe_unlock_mmap_for_io(struct vm_fault *vmf,
608                                                      struct file *fpin)
609  {
610          int flags = vmf->flags;
611
612          if (fpin)
613                  return fpin;
614
615           /*
616           * FAULT_FLAG_RETRY_NOWAIT means we don't want to wait on page locks
or
617           * anything, so we only pin the file and drop the mmap_lock if only
618           * FAULT_FLAG_ALLOW_RETRY is set, while this is the first attempt.
619            */
620          if (fault_flag_allow_retry_first(flags) &&
621              !(flags & FAULT_FLAG_RETRY_NOWAIT)) {
622                  fpin = get_file(vmf->vma->vm_file);
623                  mmap_read_unlock(vmf->vma->vm_mm);
```

<!-- page: 428 -->

```text
624           }
625          return fpin;
626  }
Listing 6-41: mm/internal.h: maybe_unlock_mmap_for_io()
```

仅当由 fault_flag_allow_retry_first() 确定仍允许重试时（即设置了缺页标志 FAULT_FLAG_ALLOW_RETRY 且未设置 FAULT_FLAG_TRIED），并且未指定 FAULT_FLAG_RETRY_NOWAIT（这明确表示我们不希望等待 I/O）时，我们才会释放锁。

如果释放了 mmap_lock，则通过其 struct file 的 vm_file 字段固定该映射。随后，脏页可能会根据脏页可调参数（如 vm.dirty_ratio）通过 balance_dirty_pages_ratelimited() 进行回写。请参阅页缓存章节以获取对此的详细分析。

如果获取了文件固定（file pin），则释放该固定并返回 VM_FAULT_COMPLETED，以指示缺页异常已处理且锁已释放；否则，我们返回 0，以指示无需设置额外的缺页标志。

### 6.9.4 页复用

当复用共享的可写非匿名 PFN 或页簇（通过 wp_pfn_shared() 或 wp_page_shared()），或者当确定匿名页仅拥有单个引用时，底层页簇的复用由 wp_page_reuse() 处理，如清单 6-42 所示

```text
3038 /*
3039   * Handle write page faults for pages that can be reused in the current vma
3040   *
3041   * This can happen either due to the mapping being with the VM_SHARED flag,
3042   * or due to us being the last reference standing to the page. In either
3043   * case, all we need to do here is to mark the page as writable and update
3044   * any related book-keeping.
3045   */
3046 static inline void wp_page_reuse(struct vm_fault *vmf)
3047           __releases(vmf->ptl)
3048 {
3049          struct vm_area_struct *vma = vmf->vma;
3050          struct page *page = vmf->page;
3051          pte_t entry;
3052
3053          VM_BUG_ON(!(vmf->flags & FAULT_FLAG_WRITE));
3054          VM_BUG_ON(page && PageAnon(page) && !PageAnonExclusive(page));
3055
3056           /*
3057           * Clear the pages cpupid information as the existing
3058           * information potentially belongs to a now completely
3059           * unrelated process.
3060            */
```

<!-- page: 429 -->

```text
3061          if (page)
3062                  page_cpupid_xchg_last(page, (1 << LAST_CPUPID_SHIFT) - 1);
3063
3064          flush_cache_page(vma, vmf->address, pte_pfn(vmf->orig_pte));
3065          entry = pte_mkyoung(vmf->orig_pte);
3066          entry = maybe_mkwrite(pte_mkdirty(entry), vma);
3067          if (ptep_set_access_flags(vma, vmf->address, vmf->pte, entry, 1))
3068                  update_mmu_cache(vma, vmf->address, vmf->pte);
3069          pte_unmap_unlock(vmf->pte, vmf->ptl);
3070          count_vm_event(PGREUSE);
3071 }
Listing 6-42: mm/memory.c: wp_page_reuse()
```

NUMA 平衡逻辑通过 cpupid 字段跟踪最后访问页簇的 CPU，该字段通常编码在 struct folio->flags 字段中（或者，如果架构和内核配置意味着此处空间不足，则位于 _last_cpupid 字段中）。我们通过 page_cpupid_xchg_last() 清除此字段，因为该信息现已失效（该页簇可能最后是由一个不相关的共享进程访问的）。

flush_cache_page() 和 update_mmu_cache() 函数是为需要手动维护内存缓存的架构调用的，然而我们关注的 x86-64 架构不需要这样做。

新的 PTE 条目仅从原始 PTE 条目 struct vm_fault->orig_pte 派生，其访问标志由 pte_mkyoung() 设置，由 pte_mkdirty() 标记为脏，如果 VMA 设置了 VM_WRITE 标志，则由 maybe_mkwrite() 设置为可写。

### 标志由 ptep_set_access_flags() 更新，随后释放 PTE 页表锁并更新统计信息。

### 6.9.5 页簇复制

如果其他方法都失败了，并且我们仅仅因为对共享只读页簇存在多个引用而需要执行写时复制或解除共享，那么我们必须继续将其复制。这由 wp_page_copy() 处理（省略了作用域外的 mmu notifier、userfaultfd、延迟统计和 cgroup 逻辑），如清单 6-43 所示。

```text
3073 /*
3074   * Handle the case of a page which we actually need to copy to a new page,
3075   * either due to COW or unsharing.
3076   *
3077   * Called with mmap_lock locked and the old page referenced, but
3078   * without the ptl held.
3079   *
3080   * High level logic flow:
3081   *
3082   * - Allocate a page, copy the content of the old page to the new one.
3083   * - Handle book keeping and accounting - cgroups, mmu-notifiers, etc.
```

<!-- page: 430 -->

```text
3084   * - Take the PTL. If the pte changed, bail out and release the allocated page
3085   * - If the pte is still the way we remember it, update the page table and all
3086   *   relevant references. This includes dropping the reference the page-table
3087   *   held to the old page, as well as updating the rmap.
3088   * - In any case, unlock the PTL and drop the reference we took to the old
page.
3089   */
3090 static vm_fault_t wp_page_copy(struct vm_fault *vmf)
3091 {
3092          const bool unshare = vmf->flags & FAULT_FLAG_UNSHARE;
3093          struct vm_area_struct *vma = vmf->vma;
3094          struct mm_struct *mm = vma->vm_mm;
3095          struct page *old_page = vmf->page;
3096          struct page *new_page = NULL;
3097          pte_t entry;
3098          int page_copied = 0;
...
3103          if (unlikely(anon_vma_prepare(vma)))
3104                  goto oom;
3105
3106          if (is_zero_pfn(pte_pfn(vmf->orig_pte))) {
3107                  new_page = alloc_zeroed_user_highpage_movable(vma,
3108                                                                       vmf->address);
3109                  if (!new_page)
3110                          goto oom;
3111          } else {
3112                  new_page = alloc_page_vma(GFP_HIGHUSER_MOVABLE, vma,
3113                                     vmf->address);
3114                  if (!new_page)
3115                          goto oom;
3116
3117                  if (!__wp_page_copy_user(new_page, old_page, vmf)) {
3118                            /*
3119                           * COW failed, if the fault was solved by other,
3120                           * it's fine. If not, userspace would re-fault on
3121                           * the same address and we will handle the fault
3122                           * from the second attempt.
3123                              */
3124                          put_page(new_page);
3125                          if (old_page)
3126                                  put_page(old_page);
...
3129                          return 0;
3130                    }
3131           }
...
3137          __SetPageUptodate(new_page);
```

<!-- page: 431 -->

```text
...
3144           /*
3145           * Re-check the pte - we dropped the lock
3146            */
3147          vmf->pte = pte_offset_map_lock(mm, vmf->pmd, vmf->address, &vmf->ptl);
Listing 6-43: mm/memory.c: wp_page_copy() folio copying
```

调用该函数时，输入页簇上持有一个引用（如果它由页簇支持，即不是纯 PFN 映射），因此它不会在我们脚下消失。

在此阶段，被复制的目标页簇将是匿名的——要么它本身就是一个匿名映射，要么如果这是一个 MAP_PRIVATE 映射的文件后备映射，那么在写时复制时，struct vm_area_struct (VMA) 将存在于 struct anon_vma 和 struct address_mapping->i_mmap 反向映射树中。

因此，如果尚未完成，我们必须通过 anon_vma_prepare() 分配并准备与此映射关联的 anon_vma。有关反向映射的更多详细信息，请参阅第 7 章。

接下来，我们执行页簇本身的实际复制——如果它是零页映射，则不需要复制，我们只需通过 alloc_zeroed_user_highpage_movable() 获取一个清零的页。如果我们无法分配，则委托给内存不足逻辑，该逻辑返回 VM_FAULT_OOM 并最终调用内存不足 (OOM) 杀手（有关更多详细信息，请参阅相关章节）。

否则，我们通过 alloc_page_vma() 分配一个新的页簇（注意，未清零，因为我们即将向其复制），并通过 __wp_page_copy_user() 复制页。如果失败，我们减少源页簇和新分配页簇的引用计数并返回零——如果缺页异常由竞争的缺页异常处理程序解决，我们可以简单地继续；如果没有，我们将再次触发缺页异常并可以重试。

__wp_page_copy_user() 函数对于页簇支持的情况很简单，但对于特殊的 PFN 映射则更复杂，因此我们将对其检查推迟到 6.12 节。在复制完成后，我们使用生成的 __SetPageUptodate 辅助函数通过 PG_uptodate 标志将页簇标记为最新。

接下来，我们处理更新 PTE 以及执行剩余的收尾任务。我们首先通过 pte_offset_map_lock() 获取 PTE 表锁，该锁被持有以准备更新 PTE 条目。

检查如清单 6-44 所示的剩余逻辑。

```text
3148          if (likely(pte_same(*vmf->pte, vmf->orig_pte))) {
3149                  if (old_page) {
3150                          if (!PageAnon(old_page)) {
3151                                  dec_mm_counter_fast(mm,
3152                                                  mm_counter_file(old_page));
3153                                  inc_mm_counter_fast(mm, MM_ANONPAGES);
3154                            }
3155                  } else {
3156                          inc_mm_counter_fast(mm, MM_ANONPAGES);
3157                    }
```

<!-- page: 432 -->

```text
3158                  flush_cache_page(vma, vmf->address, pte_pfn(vmf->orig_pte));
3159                  entry = mk_pte(new_page, vma->vm_page_prot);
3160                  entry = pte_sw_mkyoung(entry);
3161                  if (unlikely(unshare)) {
3162                          if (pte_soft_dirty(vmf->orig_pte))
3163                                  entry = pte_mksoft_dirty(entry);
...
3166                  } else {
3167                          entry = maybe_mkwrite(pte_mkdirty(entry), vma);
3168                    }
3169
3170                    /*
3171                   * Clear the pte entry and flush it first, before updating the
3172                   * pte with the new entry, to keep TLBs on different CPUs in
3173                   * sync. This code used to set the new PTE then flush TLBs,
but
3174                   * that left a window where the new PTE could be loaded into
3175                   * some TLBs while the old PTE remains in others.
3176                     */
3177                  ptep_clear_flush_notify(vma, vmf->address, vmf->pte);
3178                  page_add_new_anon_rmap(new_page, vma, vmf->address);
3179                  lru_cache_add_inactive_or_unevictable(new_page, vma);
3180                    /*
3181                   * We call the notify macro here because, when using secondary
3182                   * mmu page tables (such as kvm shadow page tables), we want
the
3183                   * new page to be mapped directly into the secondary page
table.
3184                     */
3185                  BUG_ON(unshare && pte_write(entry));
3186                  set_pte_at_notify(mm, vmf->address, vmf->pte, entry);
3187                  update_mmu_cache(vma, vmf->address, vmf->pte);
3188                  if (old_page) {
3189                            /*
3190                           * Only after switching the pte to the new page may
3191                           * we remove the mapcount here. Otherwise another
3192                           * process may come and find the rmap count
decremented
3193                           * before the pte is switched to the new page, and
3194                           * "reuse" the old page writing into it while our pte
3195                           * here still points into it and can be read by other
3196                           * threads.
3197                              *
3198                           * The critical issue is to order this
3199                           * page_remove_rmap with the ptp_clear_flush above.
3200                           * Those stores are ordered by (if nothing else,)
3201                           * the barrier present in the atomic_add_negative
```

<!-- page: 433 -->

```text
3202                           * in page_remove_rmap.
3203                              *
3204                           * Then the TLB flush in ptep_clear_flush ensures that
3205                           * no process can access the old page before the
3206                           * decremented mapcount is visible. And the old page
3207                           * cannot be reused until after the decremented
3208                           * mapcount is visible. So transitively, TLBs to
3209                           * old page will be flushed before it can be reused.
3210                              */
3211                          page_remove_rmap(old_page, vma, false);
3212                    }
3213
3214                  /* Free the old page.. */
3215                  new_page = old_page;
3216                  page_copied = 1;
3217          } else {
3218                  update_mmu_tlb(vma, vmf->address, vmf->pte);
3219           }
3220
3221          if (new_page)
3222                  put_page(new_page);
3223
3224          pte_unmap_unlock(vmf->pte, vmf->ptl);
...
3230          if (old_page) {
3231                  if (page_copied)
3232                          free_swap_cache(old_page);
3233                  put_page(old_page);
3234           }
...
3237          return (page_copied && !unshare) ? VM_FAULT_WRITE : 0;
3238 oom_free_new:
3239          put_page(new_page);
3240 oom:
3241          if (old_page)
3242                  put_page(old_page);
...
3245          return VM_FAULT_OOM;
3246 }
Listing 6-44: mm/memory.c: wp_page_copy() PTE update, housekeeping
```

鉴于我们之前释放了 PTE 页表锁，并且刚刚重新获取了该锁，我们需要检查 PTE 是否未在我们背后发生变化。如果没有变化，则我们继续设置 PTE，首先更新统计信息。

<!-- page: 434 -->

在 x86-64 上，我们不需要手动刷新缓存，因此 flush_cache_page() 及相关函数是空操作（no-ops），我们无需考虑；同样，pte_mksoft_dirty() 也不相关。

如果我们不仅仅是解除映射的共享，我们会通过 pte_mkdirty() 将其标记为脏页，并在 VMA 设置了 VM_WRITE 标志时（如同其他缺页异常处理器一样），通过 maybe_mkwrite() 将其设置为可写。

接下来我们到达更细致的逻辑。我们处于一种尴尬的情况：我们正在更新现有虚拟映射所指向的物理地址。这意味着各个 CPU 可能各自在其 TLB 缓存中拥有虚拟地址与旧物理地址之间的缓存映射，因此我们必须非常小心，以确保映射的变化在整个系统中一致地更新。

我们通过调用 ptep_clear_flush_notify() 开始——由于 MMU 通知超出了本书的范围，我们仅考虑 ptep_clear_flush()，它由 ptep_clear_flush_notify() 依次调用，如清单 6-45 所示。

```text
91  pte_t ptep_clear_flush(struct vm_area_struct *vma, unsigned long address,
92                         pte_t *ptep)
93  {
94          struct mm_struct *mm = (vma)->vm_mm;
95          pte_t pte;
96          pte = ptep_get_and_clear(mm, address, ptep);
97          if (pte_accessible(mm, pte))
98                  flush_tlb_page(vma, address);
99          return pte;
100  }
Listing 6-45: mm/pgtable-generic.c: ptep_clear_flush()
```

这通过 ptep_get_and_clear() 清除 PTE，该函数在将条目清零之前获取之前的 PTE 条目，并返回之前存在的内容。

然后我们通过 pte_accessible() 确定 PTE 最初是否可访问（即是否可能存在于 TLB 中），如清单 6-46 所示。

```text
747  static inline bool pte_accessible(struct mm_struct *mm, pte_t a)
748  {
749          if (pte_flags(a) & _PAGE_PRESENT)
750                  return true;
751
752          if ((pte_flags(a) & _PAGE_PROTNONE) &&
753                          atomic_read(&mm->tlb_flush_pending))
754                  return true;
755
756          return false;
757  }
Listing 6-46: arch/x86/include/asm/pgtable.h: pte_accessible()
```

<!-- page: 435 -->

如果 PTE 条目被标记为存在，或者它设置了 _PAGE_PROTNONE 页表标志且由 struct mm_struct->tlb_flush_pending 确定有刷新挂起（即正在进行需要刷新的 NUMA 重新平衡映射，有关该主题的更多信息请参阅 NUMA 章节），则被认为可访问。

最后，如果我们确实需要刷新此条目的 TLB 缓存，我们会通过 flush_tlb_page() 来实现，其机制我们将在第 7.1 节中详细讨论。

一旦此操作完成，任何尝试访问此内存的其他 CPU 都会触发缺页异常，从而与我们发生竞争，而不是访问不适当的物理地址。

这意味着我们现在可以简单地设置 PTE，而无需担心 TLB 状态，任何与此发生竞争的操作要么如上所述触发缺页异常，要么接收到正确的映射，没有任何陈旧数据。

我们继续通过 page_add_new_anon_rmap() 将新的匿名页簇添加到反向映射中（有关此内容的更多信息，请参见第 7.0.12 节），并通过 lru_cache_add_inactive_or_unevictable() 将该页簇添加到相关的 LRU 列表中，以便其可以被回收（有关 LRU 列表如何工作的更多信息，请参见第 11.7 节）。

我们通过 set_pte_at_notify() 设置 PTE 条目，同样，由于 MMU 通知超出了本书的范围，我们不会深入探讨这一逻辑方面，但请注意，这最终会依次调用 set_pte_at() 和 set_pte()。

之后，我们有一些谨慎的逻辑，用于通过 page_remove_rmap() 递减 copiedfrom 页簇的映射计数——第 7 章中描述的反向映射逻辑可能会导致对可见页簇的不当重用。然而，将此操作放置在我们清除 PTE 条目之后，避免了这个问题。

最后，new_page 局部变量指向旧页簇，以便递减其引用计数，而不是新分配的页。

一旦完成，我们最终将旧页簇的引用计数减少二，既是为了抵消新增加的引用计数，也是为了考虑从此处已执行写时复制的映射中移除底层引用。

否则，例如如果 PTE 在我们下方被更改（例如，另一个缺页异常与我们竞争并“获胜”），我们会根据需要递减可能新分配的页簇的引用以及源页簇增加的引用。

此外，我们解锁 PTE 页表锁，如果页簇确实被复制，则尝试通过 free_swap_cache() 释放交换缓存，该函数检查是否缺少映射计数并尝试获取锁以执行此操作（有关此内容的更多信息，请参见交换空间章节）。

最后，如果页被复制且这不是一个 unshare 操作，我们通过返回 VM_FAULT_WRITE 来指示这一点。

## 6.10 栈扩展

在 do_user_addr_fault() 中，如果找不到包含故障地址的 struct vm_area_struct（VMA），但找到了位于其上方的一个

<!-- page: 436 -->

### 具有 VM_GROWSDOWN 标志的 VMA，那么我们会调用 expand_stack() 来扩展栈。

在 Linux 中，栈会自动扩展到由栈大小 rlimit 指定的最大值，这就是允许此功能的功能。该检查由 expand_stack() 执行。我们考察栈向下增长的情况，这在大多数现代架构以及 x86-64 的某些情况下都是如此。

这进而调用 expand_downwards()，该函数以故障地址和位于其上方的 VMA 为参数（省略了超出范围的大页、性能事件跟踪和调试逻辑），如清单 6-47 所示。

```text
2438 /*
2439   * vma is the first one with address < vma->vm_start.  Have to extend vma.
2440   */
2441 int expand_downwards(struct vm_area_struct *vma,
2442                                     unsigned long address)
2443 {
2444          struct mm_struct *mm = vma->vm_mm;
2445          struct vm_area_struct *prev;
2446          int error = 0;
2447
2448          address &= PAGE_MASK;
2449          if (address < mmap_min_addr)
2450                  return -EPERM;
2451
2452          /* Enforce stack_guard_gap */
2453          prev = vma->vm_prev;
2454          /* Check that both stack segments have the same anon_vma? */
2455          if (prev && !(prev->vm_flags & VM_GROWSDOWN) &&
2456                          vma_is_accessible(prev)) {
2457                  if (address - prev->vm_end < stack_guard_gap)
2458                          return -ENOMEM;
2459           }
2460
2461          /* We must make sure the anon_vma is allocated. */
2462          if (unlikely(anon_vma_prepare(vma)))
2463                  return -ENOMEM;
2464
2465           /*
2466           * vma->vm_start/vm_end cannot change under us because the caller
2467           * is required to hold the mmap_lock in read mode.  We need the
2468           * anon_vma lock to serialize against concurrent expand_stacks.
2469            */
2470          anon_vma_lock_write(vma->anon_vma);
2471
2472          /* Somebody else might have raced and expanded it already */
2473          if (address < vma->vm_start) {
2474                  unsigned long size, grow;
```

<!-- page: 437 -->

```text
2475
2476                  size = vma->vm_end - address;
2477                  grow = (vma->vm_start - address) >> PAGE_SHIFT;
2478
2479                  error = -ENOMEM;
2480                  if (grow <= vma->vm_pgoff) {
2481                          error = acct_stack_growth(vma, size, grow);
2482                          if (!error) {
2483                                     /*
2484                                   * vma_gap_update() doesn't support concurrent
2485                                   * updates, but we only hold a shared
mmap_lock
2486                                   * lock here, so we need to protect against
2487                                   * concurrent vma expansions.
2488                                   * anon_vma_lock_write() doesn't help here, as
2489                                   * we don't guarantee that all growable vmas
2490                                   * in a mm share the same root anon vma.
2491                                   * So, we reuse mm->page_table_lock to guard
2492                                   * against concurrent vma expansions.
2493                                      */
2494                                  spin_lock(&mm->page_table_lock);
2495                                  if (vma->vm_flags & VM_LOCKED)
2496                                          mm->locked_vm += grow;
2497                                  vm_stat_account(mm, vma->vm_flags, grow);
2498                                  anon_vma_interval_tree_pre_update_vma(vma);
2499                                  vma->vm_start = address;
2500                                  vma->vm_pgoff -= grow;
2501                                  anon_vma_interval_tree_post_update_vma(vma);
2502                                  vma_gap_update(vma);
2503                                  spin_unlock(&mm->page_table_lock);
...
2506                            }
2507                    }
2508           }
2509          anon_vma_unlock_write(vma->anon_vma);
...
2512          return error;
2513 }
Listing 6-47: mm/mmap.c: expand_downwards()
```

我们首先检查栈 VMA 下方的最近 VMA，如果它是可访问的（由 vma_is_accessible() 确定，该函数仅检查是否设置了 VM_READ、VM_WRITE 或 VM_EXEC 中的任何一个），则检查以确保该 VMA 的结束地址至少位于此 VMA 下方 stack_guard_gap 字节处（这默认为 256 个基本页，对于具有 4 KiB 页的架构来说是 1 MiB 以下，但可以通过内核命令行参数 stack_guard_gap 进行调整）。

<!-- page: 438 -->

然后，我们确保为 VMA 分配了一个 struct anon_vma 对象。接下来，我们必须执行一些复杂的锁协商以防止并发更新——写锁定 anon_vma 以防止并发栈扩展，然后重新检查 VMA 是否尚未更新。

如果尚未更新，我们首先检查栈所需的扩展是否小于或等于 VMA 的虚拟页偏移 vm_pgoff——如果更大，则起始地址将低于零。

接下来，我们通过 acct_stack_growth() 执行检查，以确保允许栈扩展，我们将稍后对此进行考察。

如果允许这样做，我们随后会执行另一项复杂的锁操作技巧，以奇特的方式获取 struct mm_struct->page_table_lock。这是必需的，因为我们要更新 VMA 间隙（如第 5.1 节所述），而该更新不允许与其他同样持有 mm_struct->mmap_lock 信号量读锁的并发缺页异常同时发生。有关进程地址空间锁定的更多信息，请参见第 4.3.4.1 节。如果 VMA 设置了 VM_LOCKED 标志，表明所有未来的分配都应自动被 mlock，即固定在内存中（通过设置 MCL_FUTURE 标志调用 mlockall() 或在 mmap() 中使用 MAP_LOCKED 指定），则我们相应地更新 mm_struct->locked_vm 统计信息。

在执行反向映射维护工作（参见第 7 章）之前，我们通过 vm_stat_account() 更新 mm_struct->stack_vm 和 mm_struct->total_vm 统计信息——使用 anon_vma_interval_tree_pre_update_vma() 移除通过 VMA 的 struct anon_vma_chain 粘合对象引用该 VMA 的、以 struct anon_vma 为根的区间树中的引用。

之所以需要这样做，是因为该树中的条目是以 VMA 的 vm_pgoff 字段为键的，而我们要即将更新该字段。

然后，我们调整 vm_start 和 vm_pgoff 字段，以便将发生缺页的地址置于 VMA 的范围内，之后通过 anon_vma_interval_tree_post_update_vma() 重新建立反向映射。

通过 vma_gap_update() 更新 VMA 的子树间隙计算后，由于不再需要 page_table_lock，因此将其释放。最后，释放 anon_vma 锁，操作完成。

回到 acct_stack_growth()（省略大页逻辑），如清单 6-48 所示。

```text
2307 /*
2308   * Verify that the stack growth is acceptable and
2309   * update accounting. This is shared with both the
2310   * grow-up and grow-down cases.
2311   */
2312 static int acct_stack_growth(struct vm_area_struct *vma,
2313                               unsigned long size, unsigned long grow)
2314 {
2315          struct mm_struct *mm = vma->vm_mm;
2316          unsigned long new_start;
2317
2318          /* address space limit tests */
```

<!-- page: 439 -->

```text
2319          if (!may_expand_vm(mm, vma->vm_flags, grow))
2320                  return -ENOMEM;
2321
2322          /* Stack limit test */
2323          if (size > rlimit(RLIMIT_STACK))
2324                  return -ENOMEM;
2325
2326          /* mlock limit tests */
2327          if (mlock_future_check(mm, vma->vm_flags, grow << PAGE_SHIFT))
2328                  return -ENOMEM;
...
2336           /*
2337           * Overcommit..  This must be the final test, as it will
2338           * update security statistics.
2339            */
2340          if (security_vm_enough_memory_mm(mm, grow))
2341                  return -ENOMEM;
2342
2343          return 0;
2344 }
Listing 6-48: mm/mmap.c: acct_stack_growth()
```

第一个检查是通过 may_expand_vm() 验证是否遵守地址空间限制 RLIMIT_AS 和数据段限制 RLIMIT_DATA。

总之，我们显式确保堆栈不会增长超过由 RLIMIT_STACK 指定的最大允许堆栈大小，然后在适用时通过 mlock_future_check() 检查是否超过了 RLIMIT_MEMLOCK（当进程已调用 mlockall() 并设置了 MCL_FUTURE 标志时，此项检查相关）。

最后，调用 security_vm_enough_memory_mm() 以确保根据过度提交模式（参见第 4.1 节）不超出可用内存，并执行任何现有的安全钩子检查。

## 6.11 用户态错误区域处理

在用户态中对地址空间错误区域的所有访问最终都会调用 __bad_area_nosemaphore()，无论是直接调用还是从 bad_area_nosemaphore()、__bad_area() 或 bad_area() 调用。

### 检查此函数，省略内核处理部分，如清单 6-49 所示。

```text
799  static void
800  __bad_area_nosemaphore(struct pt_regs *regs, unsigned long error_code,
801                         unsigned long address, u32 pkey, int si_code)
802  {
803          struct task_struct *tsk = current;
...
811          if (!(error_code & X86_PF_USER)) {
812                  /* Implicit user access to kernel memory -- just oops */
```

<!-- page: 440 -->

```text
813                  page_fault_oops(regs, error_code, address);
814                  return;
815           }
816
817           /*
818           * User mode accesses just cause a SIGSEGV.
819           * It's possible to have interrupts off here:
820            */
821          local_irq_enable();
822
823           /*
824           * Valid to do another page fault here because this one came
825           * from user space:
826            */
827          if (is_prefetch(regs, error_code, address))
828                  return;
829
830          if (is_errata100(regs, address))
831                  return;
832
833          sanitize_error_code(address, &error_code);
834
835          if (fixup_vdso_exception(regs, X86_TRAP_PF, error_code, address))
836                  return;
837
838          if (likely(show_unhandled_signals))
839                  show_signal_msg(regs, error_code, address, tsk);
840
841          set_signal_archinfo(address, error_code);
842
843          if (si_code == SEGV_PKUERR)
844                  force_sig_pkuerr((void __user *)address, pkey);
845           else
846                  force_sig_fault(SIGSEGV, si_code, (void __user *)address);
847
848          local_irq_disable();
849  }
Listing 6-49: arch/x86/mm/fault.c: x86-64 __bad_area_nosemaphore() userland
handling
```

我们首先考虑一个边缘情况——来自具有用户态寄存器且位于用户态地址的内核模式缺页异常——这是专门为了处理英特尔的一项新功能（在撰写本书时是新的）——CET——它使用影子用户态堆栈提供安全缓解措施（有关此功能的更多信息，请参见 x86/fault: #PF improvements, mostly related to USER bit）。在这种情况下，我们只是通过 page_fault_oops() 触发一个 oops。

对于其余的处理，我们确保启用本地中断处理，因为现在没有理由继续抑制这些中断。然后我们检查

<!-- page: 441 -->

两个非常具体的情况——这个缺页异常是否是由 CPU 预取内存引起的？这在 is_prefetch() 中进行检查；以及这是否是一个具有非常特定勘误表的古老 AMD K8 处理器，如 is_errata100() 所检查的那样？在这两种情况下，我们简单地退出，如有必要可以重新触发缺页异常。

通过 sanitize_error_code() 调整报告的错误，以避免在用户模式访问内核地址时泄露关于内核页表的信息，如清单 6-50 所示。

```text
605  static void sanitize_error_code(unsigned long address,
606                                  unsigned long *error_code)
607  {
608           /*
609           * To avoid leaking information about the kernel page
610           * table layout, pretend that user-mode accesses to
611           * kernel addresses are always protection faults.
612            *
613           * NB: This means that failed vsyscalls with vsyscall=none
614           * will have the PROT bit.  This doesn't leak any
615           * information and does not appear to cause any problems.
616            */
617          if (address >= TASK_SIZE_MAX)
618                  *error_code |= X86_PF_PROT;
619  }
Listing 6-50: arch/x86/mm/fault.c: sanitize_error_code()
```

我们通过 fixup_vdso_exception() 检查是否需要为 VDSO 执行修复，这是一种机制，允许某些系统调用使用内核和用户态之间共享的内存以提高性能。对此的讨论超出了本书的范围。

如果通过 show_unhandled_signals 设置未处理的段错误要在内核日志中显示，则通过 show_signal_msg() 输出，这是许多程序员熟悉的输出，如清单 6-51 所示。

```text
763  /*
764   * Print out info about fatal segfaults, if the show_unhandled_signals
765   * sysctl is set:
766   */
767  static inline void
768  show_signal_msg(struct pt_regs *regs, unsigned long error_code,
769                  unsigned long address, struct task_struct *tsk)
770  {
771          const char *loglvl = task_pid_nr(tsk) > 1 ? KERN_INFO : KERN_EMERG;
772
773          if (!unhandled_signal(tsk, SIGSEGV))
774                  return;
775
776          if (!printk_ratelimit())
777                  return;
```

<!-- page: 442 -->

```text
778
779          printk("%s%s[%d]: segfault at %lx ip %px sp %px error %lx",
780                  loglvl, tsk->comm, task_pid_nr(tsk), address,
781                  (void *)regs->ip, (void *)regs->sp, error_code);
782
783          print_vma_addr(KERN_CONT " in ", regs->ip);
784
785          printk(KERN_CONT "\n");
786
787          show_opcodes(regs, loglvl);
788  }
Listing 6-51: arch/x86/mm/fault.c: show_signal_msg()
```

包含在进程的 struct task_sched->thread 字段中的架构特定的 struct thread_struct 对象由 set_signal_archinfo() 更新，以存储错误代码和故障地址。

随后，信号通过 force_sig_pkuerr()（如果错误是由于保护键引起的，这是一个超出本书范围的话题）或 force_sig_fault()（用于标准的 SIGSEGV 故障）传输到用户态进程。

最后，本地中断被禁用，因为故障处理在函数完成时期望它们处于禁用状态。

## 6.12 特殊映射

某些用户态映射被视为“特殊”，其定义是描述底层物理内存范围没有 struct page（因此也没有 struct folio 对象）。这些对象可能实际存在，但可能不希望对其应用通常的引用计数机制（例如映射到用户态的内核内存）。

对于现代架构，使用用户可定义的页表标志来指定映射为特殊映射——对于 x86-64，此标志是 _PAGE_SPECIAL。这使得在 pte_special() 中检查此标志变得简单。

特殊映射大致有两种形式，其特征是互斥的 struct vm_area_struct (VMA) 标志——VM_PFNMAP，表示虚拟地址和 PFN 之间的线性映射；以及 VM_MIXEDMAP，表示可以混合仅包含 PFN 的映射和具有描述性页簇的映射的范围。

vm_normal_page() 函数用于获取特定 VMA 内特定地址处的页对象，检查此（省略了超出范围的 devmap 逻辑以及不支持特殊映射页表标志的架构的逻辑），如清单 6-52 所示。

```text
570  /*
571   * vm_normal_page -- This function gets the "struct page" associated with a
pte.
572   *
573   * "Special" mappings do not wish to be associated with a "struct page" (
either
```

<!-- page: 443 -->

```text
574   * it doesn't exist, or it exists but they don't want to touch it). In this
575   * case, NULL is returned here. "Normal" mappings do have a struct page.
576   *
577   * There are 2 broad cases. Firstly, an architecture may define a pte_special
()
578   * pte bit, in which case this function is trivial. Secondly, an architecture
579   * may not have a spare pte bit, which requires a more complicated scheme,
580   * described below.
581   *
582   * A raw VM_PFNMAP mapping (ie. one that is not COWed) is always considered a
583   * special mapping (even if there are underlying and valid "struct pages").
584   * COWed pages of a VM_PFNMAP are always normal.
585   *
586   * The way we recognize COWed pages within VM_PFNMAP mappings is through the
587   * rules set up by "remap_pfn_range()": the vma will have the VM_PFNMAP bit
588   * set, and the vm_pgoff will point to the first PFN mapped: thus every
special
589   * mapping will always honor the rule
590   *
591   *      pfn_of_page == vma->vm_pgoff + ((addr - vma->vm_start) >> PAGE_SHIFT)
592   *
593   * And for normal mappings this is false.
594   *
595   * This restricts such mappings to be a linear translation from virtual
address
596   * to pfn. To get around this restriction, we allow arbitrary mappings so long
597   * as the vma is not a COW mapping; in that case, we know that all ptes are
598   * special (because none can have been COWed).
599   *
600   *
601   * In order to support COW of arbitrary special mappings, we have VM_MIXEDMAP.
602   *
603   * VM_MIXEDMAP mappings can likewise contain memory with or without "struct
604   * page" backing, however the difference is that _all_ pages with a struct
605   * page (that is, those where pfn_valid is true) are refcounted and considered
606   * normal pages by the VM. The disadvantage is that pages are refcounted
607   * (which can be slower and simply not an option for some PFNMAP users). The
608   * advantage is that we don't have to follow the strict linearity rule of
609   * PFNMAP mappings in order to support COWable mappings.
610   *
611   */
612  struct page *vm_normal_page(struct vm_area_struct *vma, unsigned long addr,
613                              pte_t pte)
614  {
615          unsigned long pfn = pte_pfn(pte);
616
617          if (IS_ENABLED(CONFIG_ARCH_HAS_PTE_SPECIAL)) {
```

<!-- page: 444 -->

```text
618                  if (likely(!pte_special(pte)))
619                          goto check_pfn;
620                  if (vma->vm_ops && vma->vm_ops->find_special_page)
621                          return vma->vm_ops->find_special_page(vma, addr);
622                  if (vma->vm_flags & (VM_PFNMAP | VM_MIXEDMAP))
623                          return NULL;
624                  if (is_zero_pfn(pfn))
625                          return NULL;
...
637                  print_bad_pte(vma, addr, pte, NULL);
638                  return NULL;
639           }
...
661  check_pfn:
662          if (unlikely(pfn > highest_memmap_pfn)) {
663                  print_bad_pte(vma, addr, pte, NULL);
664                  return NULL;
665           }
666
667           /*
668           * NOTE! We still have PageReserved() pages in the page tables.
669           * eg. VDSO mappings can cause them to exist.
670            */
671  out:
672          return pfn_to_page(pfn);
673  }
Listing 6-52: mm/memory.c: vm_normal_page()
```

在零页或特殊映射的情况下，这将返回 NULL，除非提供了 VMA 的 struct vm_operations_struct vm_ops->find_special_page 处理程序。这只在一个地方使用（在 xen 驱动程序中，这是一个虚拟化框架），因此这种情况不太可能发生。

VM_MIXEDMAP 变体允许通过 vm_insert_pages() 为多个页和 vm_insert_page() 为单个页将单独的页插入到现有的 VMA 中。为此提供了一个更简单的接口 vm_map_pages()。非页条目可以作为缺页异常处理程序的一部分通过 vmf_insert_mixed() 进行映射。

我们将不会详细研究 VM_MIXEDMAP 映射，因为它超出了本书的范围，但重要的是要知道此类映射的存在，并且它们用于将内核或设备内存映射到用户态。

VM_PFNMAP 方法是两种主要特殊映射形式中较简单的一种，通常用于简单地将内核内存范围映射到用户态，通常通过 remap_pfn_range()，最终调用 remap_pfn_range_notrack() 来完成繁重的工作，如清单 6-53 所示。

```text
2471 /*
2472   * Variant of remap_pfn_range that does not call track_pfn_remap.  The caller
2473   * must have pre-validated the caching bits of the pgprot_t.
2474   */
```

<!-- page: 445 -->

```text
2475 int remap_pfn_range_notrack(struct vm_area_struct *vma, unsigned long addr,
2476                  unsigned long pfn, unsigned long size, pgprot_t prot)
2477 {
2478          pgd_t *pgd;
2479          unsigned long next;
2480          unsigned long end = addr + PAGE_ALIGN(size);
2481          struct mm_struct *mm = vma->vm_mm;
2482          int err;
2483
2484          if (WARN_ON_ONCE(!PAGE_ALIGNED(addr)))
2485                  return -EINVAL;
2486
2487           /*
2488           * Physically remapped pages are special. Tell the
2489           * rest of the world about it:
2490           *   VM_IO tells people not to look at these pages
2491           *      (accesses can have side effects).
2492           *   VM_PFNMAP tells the core MM that the base pages are just
2493           *      raw PFN mappings, and do not have a "struct page" associated
2494           *      with them.
2495           *   VM_DONTEXPAND
2496           *      Disable vma merging and expanding with mremap().
2497           *   VM_DONTDUMP
2498           *      Omit vma from core dump, even when VM_IO turned off.
2499            *
2500           * There's a horrible special case to handle copy-on-write
2501           * behaviour that some programs depend on. We mark the "original"
2502           * un-COW'ed pages by matching them up with "vma->vm_pgoff".
2503           * See vm_normal_page() for details.
2504            */
2505          if (is_cow_mapping(vma->vm_flags)) {
2506                  if (addr != vma->vm_start || end != vma->vm_end)
2507                          return -EINVAL;
2508                  vma->vm_pgoff = pfn;
2509           }
2510
2511          vma->vm_flags |= VM_IO | VM_PFNMAP | VM_DONTEXPAND | VM_DONTDUMP;
2512
2513          BUG_ON(addr >= end);
2514          pfn -= addr >> PAGE_SHIFT;
2515          pgd = pgd_offset(mm, addr);
2516          flush_cache_range(vma, addr, end);
2517          do {
2518                  next = pgd_addr_end(addr, end);
2519                  err = remap_p4d_range(mm, pgd, addr, next,
2520                                  pfn + (addr >> PAGE_SHIFT), prot);
2521                  if (err)
```

<!-- page: 446 -->

```text
2522                          return err;
2523          } while (pgd++, addr = next, addr != end);
2524
2525          return 0;
2526 }
Listing 6-53: mm/memory.c: remap_pfn_range_notrack()
```

此函数遍历用户态映射的页表，在必要时进行分配，并在 remap_pte_range() 中将指定的内核 PFN 放入 PTE 中。请注意，如果这是一个写时复制（Copy On Write）映射，则 vm_pgoff 会被设置为该范围起始处的 PFN。这是那些没有特殊 PTE 标志、因此必须使用此方法来区分并识别原始映射的体系结构所必需的。

当写时复制映射（即非共享映射）发生写时复制异常时，此操作由 __wp_page_copy_user() 处理（省略了那些没有硬件访问位体系的逻辑），如清单 6-54 所示。

```text
2844 static inline bool __wp_page_copy_user(struct page *dst, struct page *src,
2845                                         struct vm_fault *vmf)
2846 {
2847          bool ret;
2848          void *kaddr;
2849          void __user *uaddr;
2850          bool locked = false;
2851          struct vm_area_struct *vma = vmf->vma;
2852          struct mm_struct *mm = vma->vm_mm;
2853          unsigned long addr = vmf->address;
2854
2855          if (likely(src)) {
2856                  copy_user_highpage(dst, src, addr, vma);
2857                  return true;
2858           }
2859
2860           /*
2861           * If the source page was a PFN mapping, we don't have
2862           * a "struct page" for it. We do a best-effort copy by
2863           * just copying from the original user address. If that
2864           * fails, we just zero-fill it. Live with it.
2865            */
2866          kaddr = kmap_atomic(dst);
2867          uaddr = (void __user *)(addr & PAGE_MASK);
...
2893           /*
2894           * This really shouldn't fail, because the page is there
2895           * in the page tables. But it might just be unreadable,
2896           * in which case we just give up and fill the result with
2897           * zeroes.
```

<!-- page: 447 -->

```text
2898            */
2899          if (__copy_from_user_inatomic(kaddr, uaddr, PAGE_SIZE)) {
2900                  if (locked)
2901                          goto warn;
2902
2903                  /* Re-validate under PTL if the page is still mapped */
2904                  vmf->pte = pte_offset_map_lock(mm, vmf->pmd, addr, &vmf->ptl);
2905                  locked = true;
2906                  if (!likely(pte_same(*vmf->pte, vmf->orig_pte))) {
2907                          /* The PTE changed under us, update local tlb */
2908                          update_mmu_tlb(vma, addr, vmf->pte);
2909                          ret = false;
2910                          goto pte_unlock;
2911                    }
2912
2913                    /*
2914                   * The same page can be mapped back since last copy attempt.
2915                   * Try to copy again under PTL.
2916                     */
2917                  if (__copy_from_user_inatomic(kaddr, uaddr, PAGE_SIZE)) {
2918                            /*
2919                           * Give a warn in case there can be some obscure
2920                           * use-case
2921                              */
2922 warn:
2923                          WARN_ON_ONCE(1);
2924                          clear_page(kaddr);
2925                    }
2926           }
2927
2928          ret = true;
2929
2930 pte_unlock:
2931          if (locked)
2932                  pte_unmap_unlock(vmf->pte, vmf->ptl);
2933          kunmap_atomic(kaddr);
2934          flush_dcache_page(dst);
2935
2936          return ret;
2937 }
Listing 6-54: mm/memory.c: __wp_page_copy_user()
```

这也用于非特殊映射的复制，不过这是一个由 copy_user_highpage() 处理的简单情况，其余的逻辑专门用于处理特殊映射。

### 为了执行写时复制（Copy On Write），内核简单地使用其用户态映射（该映射将具有适当的

<!-- page: 448 -->

PFN 设置）从源页复制数据，并通过 __copy_from_user_inatomic() 将其复制到新分配的页中。__copy_from_user_inatomic() 是常规 copy_from_user() 函数的不安全版本（有关此函数的更多信息，请参见第 8.1.1 节）。

如果复制失败，我们尝试再次复制，直到 PTE 页表锁；如果这仍然失败，我们简单地清除目标页。

我们快速浏览了这一主题，因为虽然了解这些类型的映射及其在缺页异常时如何处理是有用的，但这些映射使用的复杂细节超出了本书的范围。

<!-- page: 449 -->

[原文提取异常，第449页]
