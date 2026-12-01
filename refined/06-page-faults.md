<!-- page: 360 -->

<!-- src: P0360-01..P0360-02; chapter number and heading combined -->
# 第 6 章 缺页异常

<!-- src: P0360-03 -->
在 Linux 中，用户态内存真正的物理分配并不发生在建立映射时，而是在访问该内存引发缺页异常时。用户试图访问的虚拟内存若没有有效的页表映射，或者页表映射不允许所尝试的操作（例如向只读映射写入），就会发生缺页异常。本章将详细考察这一机制。

<!-- src: P0360-04 -->
缺页异常本身源于计算机的内存管理单元（Memory Management Unit，MMU）检测到无效访问。内核可以指示硬件在此时调用自己的处理程序；现代硬件允许在内核认为访问有效的情况下修正映射，也就是“修复”缺页异常。

<!-- src: P0360-05 -->
当缺页异常发生在有效映射内的地址上时，内核可以通过分配物理内存为这片内存提供后备，并更新页表映射，使其正确指向该物理内存。这称为按需分页，因为实际的内存分配发生在有需求时，而非建立映射时。

<!-- src: P0360-06; sentence continues on next physical page -->
发生这种情况时，称这些页已经“经缺页载入”（还可以细分为“读取缺页”和“写入缺页”）。注意，

<!-- page: 361 -->

<!-- src: P0361-01; continuation of P0360-06 -->
使用 `mmap()` 时可以通过 `MAP_POPULATE` 标志预先触发缺页异常。从内核的角度看，这等同于通过写入缺页载入这些页。

<!-- src: P0361-02 -->
缺页异常机制使用户态内存的映射，与物理内存分配及建立指向它的页表映射脱钩。用户态内存要成为有效内存，只需其范围落在具有适当标志的 VMA 内。

<!-- src: P0361-03 -->
概括地说，缺页异常有两类：一类发生在匿名映射上，另一类发生在文件后备映射上。两者的语义不同：前者会分配物理内存作为后备；后者先检查页缓存，若文件数据已在缓存中，就映射到该数据，否则调用文件系统功能，将数据放入页缓存后再建立映射。

<!-- src: P0361-04 -->
交换空间、页迁移和 NUMA 平衡使情况变得复杂；每一种都会在缺页异常时触发特定操作，不过它们的讨论留待各自的章节。

<!-- src: P0361-05 -->
涉及体系结构专用功能时，必须选定一种具体的体系结构，否则讨论很快就会变得不切实际。

<!-- src: P0361-06 -->
## 6.1 硬件缺页异常处理

<!-- src: P0361-07 -->
不同实现处理硬件缺页异常的方式不同，但完成各自的硬件处理后，它们会共用通用的缺页异常处理代码。

<!-- src: P0361-08 -->
图 6-1 展示了 x86-64 的硬件缺页异常如何进入通用缺页异常处理逻辑。

<!-- page: 362 -->

<!-- src: P0362-01; diagram labels, branch conditions and arrows preserved in snapshot -->
图 6-1 从 `handle_page_fault()` 开始，按地址是否属于内核空间分到 `do_kern_addr_fault()` 和 `do_user_addr_fault()`。内核分支先判断是否为可忽略的伪缺页异常，否则进入坏区域处理。用户分支依次涉及内核执行缺页、保留位错误、缺页处理被禁用或没有 `mm`、`find_vma()` 是否找到 VMA、`expand_stack()` 与 `access_error()` 的结果；失败路径进入坏区域处理，成功路径调用 `handle_mm_fault()`。图中还标明了 `mmap_lock` 获取位置，以及从图 6-2 重试、向图 6-3 继续的连接；各判断的“是／否”箭头与具体顺序见原图。

![PDF 第 362 页图 6-1 原页快照](../images/page-0362-vector-snapshot.png)

<!-- src: P0362-02 -->
**图 6-1：x86-64 硬件缺页异常处理概览**

<!-- src: P0362-03 -->
x86-64 体系结构在 `exc_page_fault()` 中定义了硬件缺页异常处理程序；该函数再调用清单 6-1 所示的 `handle_page_fault()`。

<!-- src: P0362-04; Listing 6-1 begins; exact extracted source code -->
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

<!-- page: 363 -->

<!-- src: P0363-01; Listing 6-1 continuation; exact source code -->
```text
1495                     */
1496                  local_irq_disable();
1497           }
1498 }
```

<!-- src: P0363-02 -->
清单 6-1：`arch/x86/mm/fault.c` 中的 `handle_page_fault()`。

<!-- src: P0363-03 -->
首先通过 `fault_in_kernel_space()` 判断缺页异常是否发生在内核空间，再据此决定调用 `do_kern_addr_fault()` 还是 `do_user_addr_fault()`。

<!-- src: P0363-04 -->
### 6.1.1 内核缺页异常

<!-- src: P0363-05 -->
先来看虚拟地址空间的内核部分发生缺页异常时如何处理。用户空间可以使用的常规功能，例如通过缺页异常载入页，并不适用于内核；因此，大多数情况下内核地址发生缺页异常表示出错，但也有例外。

<!-- src: P0363-06 -->
不管怎样，这要求内核缺页异常与用户态缺页异常分开处理；清单 6-2 所示的 `fault_in_kernel_space()` 负责识别这种情况。

<!-- src: P0363-07; exact source code -->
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
```

<!-- src: P0363-08 -->
清单 6-2：`arch/x86/mm/fault.c` 中的 `fault_in_kernel_space()`。

<!-- src: P0363-09 -->
它先通过 `is_vsyscall_vaddr()` 检查缺页地址是否属于旧式 `vsyscall` 页。这个页表面上被映射进用户空间，目的是提高某些系统调用的性能；但出于安全考虑，这项功能通常被禁用或通过 `CONFIG_X86_VSYSCALL_EMULATION` 仿真。

<!-- src: P0363-10 -->
否则，只需检查虚拟地址是否等于或超过 `TASK_SIZE_MAX`；这是用户态内存范围之外的第一个地址。

<!-- src: P0363-11 -->
内核地址空间中的缺页异常由 `do_kern_addr_fault()` 处理；清单 6-3 展示了该函数，省略无关的 32 位和 kprobe 情形。

<!-- src: P0363-12; Listing 6-3 begins; exact source code -->
```text
1141 /*
1142   * Called for all faults where 'address' is part of the kernel address
```


<!-- page: 364 -->

<!-- src: P0364-01; Listing 6-3 continuation; exact source code -->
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
```

<!-- src: P0364-02 -->
清单 6-3：`arch/x86/mm/fault.c` 中的 `do_kern_addr_fault()`。

<!-- src: P0364-03 -->
首先判断内核缺页异常是否为伪缺页异常：由于惰性 TLB 的作用，内核 TLB 条目可以暂时陈旧，因此可能因为 TLB 条目而对受写保护或禁止执行的内存区域发生无效访问（见 7.1 节）。

<!-- src: P0364-04; note -->
**注意：**`Transaction Lookaside Buffer`（TLB，快表）是虚拟地址与物理地址之间的一种关键硬件缓存，可避免每次内存访问都遍历页表。

<!-- src: P0364-05 -->
因此，如果内核试图向只读内存写入，或试图在设置了 NX（禁止执行）的内存中执行代码，就必须检查：尽管触发了缺页异常，页表项是否其实允许这一操作。清单 6-4 所示的 `spurious_kernel_fault()` 完成这项检查。

<!-- src: P0364-06; Listing 6-4 begins; exact source code -->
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

<!-- src: P0365-01; Listing 6-4 continuation; exact source code -->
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

<!-- src: P0366-01; Listing 6-4 continuation; exact source code -->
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
```

<!-- src: P0366-02 -->
清单 6-4：`arch/x86/mm/fault.c` 中的 `spurious_kernel_fault()`。

<!-- src: P0366-03 -->
该函数只是逐级遍历页表，检查每一级页表项是否存在；如果存在，就检查它是否可能是大页（关于这一主题，见大页章节）。若为大页，则检查大页条目（相当于 PTE）是否有效；否则，在各级页表映射均存在时到达 PTE 本身，并在这里执行检查。

<!-- src: P0366-04; extractor marked ordinary paragraph as heading -->
还会针对 PTE 进行一项额外检查，以防 PMD 设置了错误的权限，作为额外的程序错误检查。

<!-- src: P0366-05; extractor marked ordinary introductory sentence as heading -->
清单 6-5 所示的 `spurious_kernel_fault_check()` 执行上述各项检查。

<!-- src: P0366-06; Listing 6-5 begins; exact source code -->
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

<!-- src: P0367-01; Listing 6-5 final lines; exact source code -->
```text
981
982          return 1;
983  }
```

<!-- src: P0367-02 -->
清单 6-5：`arch/x86/mm/fault.c` 中的 `spurious_kernel_fault_check()`。

<!-- src: P0367-03 -->
它只检查 PTE（或与 PTE 等价的）页表项是否确实符合缺页异常所指的情况。`X86_PF_WRITE` 和 `X86_PF_INSTR` 是缺页异常错误码，分别表示向只读内存写入和在 NX 内存中执行代码；检查由 `pte_write()` 和 `pte_exec()` 完成。

<!-- src: P0367-04 -->
回到 `do_kern_addr_fault()`：如果异常并非伪缺页异常，就调用 `bad_area_nosemaphore()`。该函数用于在没有持有 `struct mm_struct->mmap_lock` 信号量的情况下处理无效内存访问；随后它调用 `__bad_area_nosemaphore()`，并把信号错误设为 `SEGV_MAPERR`，如清单 6-6 所示。

<!-- src: P0367-05; exact source code -->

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
```

<!-- src: P0367-06 -->
清单 6-6：`arch/x86/mm/fault.c` 中 `__bad_area_nosemaphore()` 的内核处理部分。

<!-- src: P0367-07 -->
注意，这里省去了该函数的用户模式处理；6.11 节将讨论它。内核模式路径转入清单 6-7 所示的 `kernelmode_fixup_or_oops()`。

<!-- src: P0367-08; Listing 6-7 begins; exact extracted source code -->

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

<!-- src: P0368-01; Listing 6-7 continuation; exact extracted source code -->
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
```

<!-- src: P0368-02 -->
清单 6-7：`arch/x86/mm/fault.c` 中的 `kernelmode_fixup_or_oops()`。

<!-- src: P0368-03; sentence continues on next physical page -->
首先通过 `fixup_exception()` 检查是否正在修复来自内核 `uaccess` 接口的异常。8.1.1 节会详细介绍这一机制；简而言之，它允许内核访问用户态映射，

<!-- page: 369 -->

<!-- src: P0369-01; continuation of P0368-03 -->
具体来说，就是直接访问一个用户态虚拟地址；但为了应对无法处理的缺页异常，这种访问只能在内核中指定的位置进行。

<!-- src: P0369-02 -->
如果确实在修复异常（这里考察的情形并非如此，因为缺页地址属于内核而非用户态），就不会触发 oops，并且还要执行一项特定检查：如果当前不在中断上下文，当前 `struct task_struct->thread` 体系结构专用线程信息状态（`struct thread_struct`）的 `sig_on_uaccess_err` 标志已设置，且指定了信号，就发送该信号。

<!-- src: P0369-03 -->
最后，处理 AMD 上一种伪缺页异常的边缘情况；若也不属于这种情况，就确认这是无效访问，必须触发内核 oops，并调用 `page_fault_oops()`。

<!-- src: P0369-04; note -->
**注意：**内核 oops 表示内核出了严重问题。一般情况下，它只会使正在运行的用户态进程收到 `SIGKILL`，并在内核日志中报告消息；但如果出错的是内核线程，或存在其他情况（例如设置了 `kernel.panic_on_oops` 可调参数），就会导致内核 panic，也就是使整个内核停止运行。

<!-- src: P0369-05 -->
清单 6-8 展示了 `page_fault_oops()`。

<!-- src: P0369-06; Listing 6-8 begins; exact extracted source code -->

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

<!-- src: P0370-01; Listing 6-8 continuation; exact extracted source code -->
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

<!-- src: P0371-01; Listing 6-8 final lines; exact source code -->
```text
702          if (__die("Oops", regs, error_code))
703                  sig = 0;
704
705          /* Executive summary in case the body of the oops scrolled away */
706          printk(KERN_DEFAULT "CR2: %016lx\n", address);
707
708          oops_end(flags, regs, sig);
709  }
```

<!-- src: P0371-02 -->
清单 6-8：`arch/x86/mm/fault.c` 中的 `page_fault_oops()`。

<!-- src: P0371-03 -->
注意，该函数明确用于访问内核映射无效时。在内核上下文中，它会执行若干专门检查；如果是用户态试图访问内核内存，这些检查就会跳过：

<!-- src: P0371-04 -->
- 如果使用 `vmalloc` 内核栈，是否因碰到“保护页”而发生栈溢出？保护页是栈下方一旦访问就会触发缺页异常的页，因此能检测出这种情况。`vmalloc` 内核栈使这一情况易于识别，而使用直接映射的内核栈则较难跟踪。

<!-- src: P0371-05 -->
- 如果通过 `CONFIG_EFI` 启用了 EFI，就对有缺陷的固件执行专门处理。

<!-- src: P0371-06 -->
- 最后，如果通过 `CONFIG_KFENCE` 启用了 KFENCE 处理，而且异常源于内存不存在，就交由该逻辑处理。

<!-- src: P0371-07 -->
完成这些检查后，函数通过 `oops_begin()`、`show_fault_oops()`、`__die()` 和 `oops_end()` 实际处理 oops，更新内核日志并执行常规内核 oops 处理（这一主题不在本书讨论范围内）。

<!-- src: P0371-08 -->
### 6.1.2 用户态缺页异常

<!-- src: P0371-09 -->
接着考察用户态情形。注意，无论是用户态还是内核态访问用户态地址，都会调用这条路径；处理函数是 `do_user_addr_fault()`。

<!-- src: P0371-10 -->
先看该函数执行的初步检查，如清单 6-9 所示；这里省去不在讨论范围内的 kprobe 和 SMAP 处理。

<!-- src: P0371-11; Listing 6-9 begins; exact source code -->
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

<!-- src: P0372-01; Listing 6-9 continuation; exact extracted source code -->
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

<!-- src: P0373-01; Listing 6-9 continuation; exact source code -->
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
```

<!-- src: P0373-02 -->
清单 6-9：`arch/x86/mm/fault.c` 中 `do_user_addr_fault()` 的初步检查。

<!-- src: P0373-03; extractor marked ordinary introductory sentence as heading -->
逻辑如下：

<!-- src: P0373-04 -->
- 检查异常是否来自内核（错误码中未设置 `X86_PF_USER`），且内核是否试图执行代码（由 `X86_PF_INSTR` 表示）。这根本不允许：内核模式在任何情况下都不应试图执行用户态代码，更不应因此触发缺页异常。

<!-- src: P0373-05; extractor marked ordinary list item as heading -->
- 如果错误码表明页表项的保留位被翻转，就通过 `pgtable_bad()` 触发 oops。

<!-- src: P0373-06 -->
- 如果缺页异常处理被禁用，或者当前处于原子上下文（例如 IRQ 处理程序中），由 `faulthandler_disabled()` 判断；它通过 `in_atomic()` 和 `pagefault_disabled()` 检查这两种情形。或者，如果没有 `struct mm_struct` 上下文（例如这是一个典型的内核线程），则不处理缺页异常，而是调用 `bad_area_nosemaphore()`。下文会讨论用户态地址无效的各种情形。

<!-- page: 374 -->

<!-- src: P0374-01 -->
- 如果异常发生在用户模式，就设置 `FAULT_FLAG_USER` 标志表示这一点（下文详述缺页标志）。此外，还会按条件启用本地 IRQ。中断处理不在本书讨论范围内。

<!-- src: P0374-02 -->
- 更新统计信息后，如果是写入缺页异常，就指定 `FAULT_FLAG_WRITE`；如果是执行代码引发的缺页异常，就指定 `FAULT_FLAG_INSTRUCTION`。

<!-- src: P0374-03 -->
- 如果缺页异常发生在旧式 `vsyscall` 页，就在适当情况下提供仿真。这不在本书讨论范围内。

<!-- src: P0374-04; extractor marked ordinary introductory sentence as heading -->
接着，获取 `struct mm_struct->mmap_lock`，并调用通用缺页异常处理逻辑，如清单 6-10 所示。

<!-- src: P0374-05; Listing 6-10 begins; exact extracted source code -->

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

<!-- src: P0375-01; Listing 6-10 continuation; exact extracted source code -->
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
```

<!-- src: P0375-02 -->
清单 6-10：`arch/x86/mm/fault.c` 中 `do_user_addr_fault()` 的缺页异常处理。

<!-- src: P0375-03 -->
如果不能立即获取 `struct mm_struct->mmap_lock`，就进入一个非常特殊的边缘情况：为避免在内核 `uaccess` 处理时该锁已被持有而发生死锁，这里执行开销较大的内核 `search_exception_tables()` 操作；如果查找失败，处理就此结束。如果能取得锁，则只有用户态缺页异常处理程序无法处理该异常时，才会执行这项检查。关于 `uaccess` 的更多内容见 8.1.1 节。

<!-- page: 376 -->

<!-- src: P0376-01 -->
现在已进入核心缺页异常处理逻辑，持有 `mm_struct` 读锁，可以继续执行通用缺页处理。首先通过 `find_vma()` 查找 VMA（见 4.4.5 节）；它找出 `vm_end` 大于缺页地址的第一个 VMA。

<!-- src: P0376-02 -->
找到满足这一条件的 VMA 后，还必须检查缺页地址是否在其中，即是否不低于该 VMA 的 `vm_start`。如果是，就进入 `good_area`，执行通用缺页异常处理。

<!-- src: P0376-03 -->
如果不是，就检查它是否是向下增长的栈；只有这样，低于该 VMA 的 `vm_start` 的地址才可能有效。这项检查通过 `expand_stack()` 执行，而它又会调用 `expand_downwards()`。详细分析见 6.10 节。

<!-- src: P0376-04 -->
在交给通用页表处理程序之前，我们调用 `access_error()`，确保 VMA 确实允许此次访问。例如，写入缺页异常可能发生在写时复制映射上，也可能发生在只读映射上，必须区分这两者：

<!-- src: P0376-05 -->
在交给通用缺页异常处理程序 `handle_mm_fault()` 之前，我们通过 `access_error()` 再次确认访问有效：允许访问时返回 0，否则返回 1。清单 6-11 展示了该函数，这里省去不在讨论范围内的保护密钥和 SGX 检查。

<!-- src: P0376-06; exact extracted source code -->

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
```

<!-- page: 377 -->

<!-- src: P0377-01 -->
清单 6-11：`arch/x86/mm/fault.c` 中的 `access_error()`。

<!-- src: P0377-02; extractor marked ordinary introductory sentence as heading -->
下列情况会判定为访问错误：

<!-- src: P0377-03; extractor marked ordinary list item as heading -->
- 此次异常是写入缺页异常，但 VMA 不允许写入，因此可以确认它不是写时复制引发的异常。

<!-- src: P0377-04; extractor marked ordinary list item as heading -->
- 此次异常是保护异常，即内存已经存在，但不允许读取。

<!-- src: P0377-05 -->
- `vma_is_accessible()` 判定该 VMA 不可访问，也就是 `VM_ACCESS_FLAGS` 中的标志一个也没有设置：`VM_READ`、`VM_WRITE` 和 `VM_EXEC` 均未设置。

<!-- src: P0377-06 -->
只要检测到无效访问，就在 `bad_area()` 中处理。6.11 节将详细考察该函数。完成所有检查后，便可通过 `handle_mm_fault()` 执行所有体系结构共用的通用页表处理；6.2 节对此有非常详细的分析！

<!-- src: P0377-07 -->
最后，缺页异常处理完成后，还要根据处理结果执行相应后续动作，如清单 6-12 所示。

<!-- src: P0377-08; Listing 6-12 begins; exact source code -->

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

<!-- src: P0378-01; Listing 6-12 continuation; exact extracted source code -->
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
```

<!-- src: P0378-02 -->
清单 6-12：`arch/x86/mm/fault.c` 中 `do_user_addr_fault()` 的缺页后处理。

<!-- src: P0378-03 -->
这段逻辑依据 `handle_mm_fault()` 返回的 `enum vm_fault_reason` 运行，并对信号作特殊处理。各结果构成一个位图，因此可以组合：

<!-- src: P0378-04 -->
### 6.1.3 成功条件

<!-- src: P0378-05; list item continues on next physical page -->
- `VM_FAULT_COMPLETED`：缺页异常已经完成并彻底解决，同时已释放 `struct mm_struct->mmap_lock`。这发生在一种特定情形：第一次尝试缺页处理时允许重试（通过 `FAULT_FLAG_ALLOW_RETRY` 指定，并由 `fault_flag_allow_retry_first()` 检查），且共享页发生写入缺页异常，由 `fault_dirty_shared_page()` 将页标为脏页；随后通过 `balance_dirty_pages_ratelimited()` 平衡脏页，并在 `maybe_unlock_mmap_for_io()` 中检查能否释放锁。下文将讨论共享脏页的

<!-- page: 379 -->

<!-- src: P0379-01; continuation of P0378-05 -->
缺页处理逻辑和 `FAULT_FLAG_ALLOW_RETRY` 逻辑；页缓存章节会讨论回写。

<!-- src: P0379-02 -->
- `~VM_FAULT_ERROR`：缺页异常已经完成并解决，但仍持有 `mmap_lock`，必须释放它。`VM_FAULT_ERROR` 是下文所述各错误条件的位掩码。

<!-- src: P0379-03 -->
### 6.1.4 信息标志

<!-- src: P0379-04 -->
- `VM_FAULT_MAJOR`：表示发生了主缺页异常。主缺页异常是指发生异常时所需内存不在 RAM 中；通常意味着需要代价高昂的磁盘访问，通过从交换空间换入内存，或把页载入页缓存。其他任何缺页异常都是次缺页异常。

<!-- src: P0379-05 -->
- `VM_FAULT_NOPAGE`：表示 PTE 已被填充，但无法确定它指向哪个页簇，也就是说 `struct vm_fault->page` 字段未指定（6.2 节会仔细考察该结构；概括地说，它保存缺页异常的状态）。通常在竞争条件导致 PTE 条目被替换，或者 PTE 原本就不应指向数据页时使用。

<!-- src: P0379-06 -->
- `VM_FAULT_WRITE`：表示发生了写入缺页异常。它只用于不在本书讨论范围内的内核同页合并（Kernel Samepage Merging，KSM）逻辑；在内核 v6 之后不久，这个标志由提交 `cb8d86331343`（`mm: remove VM_FAULT_WRITE`）移除。

<!-- src: P0379-07 -->
- `VM_FAULT_LOCKED`：表示经缺页载入的页簇已被标记为锁定，即设置了其 `PG_locked` 页簇标志。

<!-- src: P0379-08 -->
- `VM_FAULT_DONE_COW`：表示 VMA 专用缺页异常处理程序已经完成写时复制操作。它只用于本书讨论范围之外的文件直接访问（DAX）。

<!-- src: P0379-09 -->
- `VM_FAULT_NEEDDSYNC`：表示 DAX 映射需要同步。本书不讨论 DAX。

<!-- src: P0379-10 -->
### 6.1.5 错误条件

<!-- src: P0379-11 -->
- `VM_FAULT_RETRY`——`mmap_lock` 已释放：曾尝试获取锁但失败，因此函数没有阻塞等待，而是提前退出，以便重试。它只会发生一次，并且只有设置了 `FAULT_FLAG_ALLOW_RETRY` 才会发生。第二次尝试时会设置 `FAULT_FLAG_TRIED`，表示此前已经尝试过一次。

<!-- src: P0379-12 -->
- `VM_FAULT_OOM`——`mmap_lock` 已释放：系统没有足够内存来完成分配，任何已经执行的直接回收也未能改变这一状况；必须调用内存不足（OOM）杀手释放一些内存（详见相关章节）。

<!-- src: P0379-13 -->
- `VM_FAULT_SIGBUS`：表示访问了映射中的无效地址（例如读取内存映射文件现有页范围之外的数据）。进程会收到 `SIGBUS` 信号。

<!-- page: 380 -->

<!-- src: P0380-01 -->
- `VM_FAULT_SIGSEGV`：表示访问了未映射的内存，或者访问了用户没有权限使用的内存。进程会收到 `SIGSEGV` 信号。

<!-- src: P0380-02 -->
- `VM_FAULT_HWPOISON`、`VM_FAULT_HWPOISON_LARGE`：表示正在访问的内存已作为 `CONFIG_MEMORY_FAILURE` 功能的一部分被标记为硬件“中毒”。本书不讨论这一主题。

<!-- src: P0380-03 -->
- `VM_FAULT_FALLBACK`：表示大页的缺页处理失败，应回退到普通基本页。大页留待大页章节讨论，因此这里不详述这一情形。

<!-- src: P0380-04 -->
图 6-2 展示缺页异常后的处理逻辑。

<!-- src: P0380-05; diagram labels, branch conditions and arrows preserved in snapshot -->
图 6-2 从图 6-3 的 `handle_mm_fault()` 返回结果开始：先检查 `fault_signal_pending()`；随后依次判断内核模式、`VM_FAULT_COMPLETED`、`VM_FAULT_RETRY`、`VM_FAULT_ERROR`、内核致命信号及 `VM_FAULT_OOM`。各分支分别结束处理、设置 `FAULT_FLAG_TRIED` 返回图 6-1 重试、调用 `kernelmode_fixup_or_oops()` 或 `pagefault_out_of_memory()`；`VM_FAULT_SIGBUS`／硬件中毒进入 `do_sigbus()`，`VM_FAULT_SIGSEGV` 进入 `bad_area_nosemaphore()`，其余值进入 `BUG()`。图中还标明各处 `mmap_lock` 的释放状态；具体“是／否”箭头见原图。

![PDF 第 380 页图 6-2 原页快照](../images/page-0380-vector-snapshot.png)

<!-- src: P0380-06 -->
**图 6-2：`do_user_addr_fault()` 中缺页后处理概览**

<!-- src: P0380-07 -->
注意，缺页异常处理程序返回后，如果进程仍可被调度（即没有发生段错误），就会再次尝试该访问。若缺页异常处理成功，处理程序已经更新页表，因此此次访问将会成功。

<!-- page: 381 -->

<!-- src: P0381-01 -->
首先，通过 `fault_signal_pending()` 检查进程是否有与此次缺页异常相关的待处理信号。它专门用于通用缺页异常处理程序返回 `VM_FAULT_RETRY`、并打算在有信号待处理时中断缺页重试过程的情形，如清单 6-13 所示。

<!-- src: P0381-02; exact source code -->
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
```

<!-- src: P0381-03 -->
清单 6-13：`include/linux/sched/signal.h` 中的 `fault_signal_pending()`。

<!-- src: P0381-04 -->
如果处于内核模式，且该进程有致命信号（即 `SIGKILL`）待处理；或者处于用户模式，且有任何信号待处理，就应中断缺页处理，转而处理信号。在内核模式下，最终会触发 `kernelmode_fixup_or_oops()`，因为必须处理缺页异常才能继续执行；在用户模式下，则可以允许以后再次发生缺页异常。

<!-- src: P0381-05 -->
如果没有待处理的缺页相关信号，就检查 `handle_mm_fault()` 是否通过 `VM_FAULT_COMPLETED` 报告缺页异常处理完成。这也意味着先前取得的 `struct mm_struct->mmap_lock` 读锁已经释放，因此可以直接退出。

<!-- src: P0381-06 -->
如果没有完成，就检查是否设置了 `VM_FAULT_RETRY`。若已设置，既表示必须重试缺页处理，也表示 `mmap_lock` 已释放。下一次调用 `handle_mm_fault()` 时会设置 `FAULT_FLAG_TRIED`，向通用处理程序表明已经重试过。关于指定该标志的原因和时机，见 6.2 节。

<!-- src: P0381-07 -->
接着无条件释放锁，再将缺页处理程序的返回值与 `VM_FAULT_ERROR` 比较，以判断是否出错；若没有错误，就直接返回。

<!-- src: P0381-08 -->
否则，检查各种可能的错误状态：

<!-- src: P0381-09 -->
- 有致命信号（即 `SIGKILL`）待处理，且当前处于内核模式。在用户模式下，可以继续执行并推迟处理该信号；但在内核模式下，必须立即解决，因为不能冒险从内核发起的用户内存访问返回时仍留有待处理的异常。此时调用 `kernelmode_fixup_or_oops()` 处理问题。

<!-- src: P0381-10; list item continues on next physical page -->
- `VM_FAULT_OOM`：即使执行直接回收，仍没有足够的内存满足请求。如果处于内核模式，别无选择，只能调用

<!-- page: 382 -->

<!-- src: P0382-01; continuation of P0381-10 -->
`kernelmode_fixup_or_oops()`；如果处于用户模式，则可以通过 `pagefault_out_of_memory()` 调用内存不足（OOM）杀手。关于 OOM 杀手，见相关章节。

<!-- src: P0382-02; extractor misclassified list items as code -->
- `VM_FAULT_SIGBUS`、`VM_FAULT_HWPOISON`、`VM_FAULT_HWPOISON_LARGE`：通过 `do_sigbus()` 向用户进程发送 `SIGBUS` 信号。

<!-- src: P0382-03; extractor misclassified list items as code -->
- `VM_FAULT_SIGSEGV`：通过 `bad_area_nosemaphore()` 向用户进程发送 `SIGSEGV` 信号。

<!-- src: P0382-04 -->
- 任何其他标志：这本不应发生。除了返回值损坏，唯一可能的途径是处理程序返回 `VM_FAULT_FALLBACK`，但这里也不可能出现这一结果。两种情况都由会触发 oops 的 `BUG()` 捕获。

<!-- src: P0382-05 -->
## 6.2 缺页异常处理

<!-- src: P0382-06 -->
现在来到内核缺页异常处理的核心：所有体系结构共用的通用缺页异常处理程序 `handle_mm_fault()`。这是整个内核中最重要的函数之一，也是实际建立用户态内存映射的地方。

<!-- src: P0382-07 -->
前文已经探讨了 `enum vm_fault_reason` 返回类型；它们既用于处理程序内部，也用于向调用者报告缺页处理的结果。

<!-- src: P0382-08 -->
下面考察传给该函数（并沿缺页处理逻辑传递）的 `enum fault_flag` 位图标志；它们既表示要处理的缺页异常类型，也表示该异常的属性：

<!-- src: P0382-09 -->
- `FAULT_FLAG_WRITE`：表示此次异常是写保护异常，即用户试图向只读映射写入（该页可能是写时复制页，也可能不是）。

<!-- src: P0382-10 -->
- `FAULT_FLAG_MKWRITE`——内部标志：表示缺页异常导致某个 VMA 的页表映射需要变为可写；该 VMA 指定了 `struct vm_area_struct->vm_ops->page_mkwrite()` 或 `struct vm_area_struct->vm_ops->pfn_mkwrite()`，并且缺页处理程序已调用相应函数。此标志在 `do_page_mkwrite()` 和 `wp_pfn_shared()` 内部设置。

<!-- src: P0382-11; list item continues on next physical page -->
- `FAULT_FLAG_ALLOW_RETRY`：表示如果无法取得页簇锁，就直接中止缺页处理逻辑并返回 `VM_FAULT_RETRY`，指示重新尝试此次缺页处理；重试时设置 `FAULT_FLAG_TRIED`，表示此前已经尝试过。由 `fault_flag_allow_retry_first()` 检查，因此只允许重试一次。`__folio_lock_or_retry()` 会检查此标志；它由 `lock_page_or_retry()` 调用。`maybe_unlock_mmap_for_io()` 也会检查此标志，而它又由 `lock_folio_maybe_drop_mmap()` 调用。此标志只适用于需要获取页簇锁的地方，即在使磁盘与内存中的表示相一致时对文件后备页簇加锁：可能发生在 `do_swap_page()`（见交换空间

<!-- page: 383 -->

<!-- src: P0383-01; continuation of P0382-11 -->
章节）、本书范围外的 DAX 逻辑，或最常见的文件后备缺页处理 `filemap_fault()`（见页缓存章节）。这些路径会释放 `struct mm_struct->mmap_lock` 信号量的读锁，除非指定了 `FAULT_FLAG_RETRY_NOWAIT`（下文介绍）。使用这一标志有助于在尝试锁定页簇时降低 `mmap_lock` 的竞争。

<!-- src: P0383-02 -->
- `FAULT_FLAG_RETRY_NOWAIT`：GUP（获取用户页）逻辑在指定 `FOLL_NOWAIT` 时使用的标志（更多内容见 8.1.2 节），一些驱动程序和 s390 体系结构也会使用它。它进一步修改 `FAULT_FLAG_ALLOW_RETRY` 的含义：允许重试，但 `__folio_lock_or_retry()` 和 `lock_folio_maybe_drop_mmap()` 不应释放 `mmap_lock`，也不应等待页簇锁释放。这样，在等待该锁时，就不会因尝试释放页簇锁（以及随后重新获取 `mmap_lock`）而进一步睡眠，这正是“无需等待”的含义。前一节描述的核心缺页载入逻辑不使用此标志；它用于 GUP 等其他对缺页异常处理程序的调用。

<!-- src: P0383-03 -->
- `FAULT_FLAG_KILLABLE`：表示发生缺页异常的进程处于必要时可以接收 `SIGKILL` 信号的状态。其实际效果是：上述重试情形中使用的锁函数改为调用 `__folio_lock_killable()` 而非 `__folio_lock()`，调用 `folio_wait_locked_killable()` 而非 `folio_wait_locked()`；GUP 函数 `fixup_user_fault()` 也会明确检查 `SIGKILL` 信号。

<!-- src: P0383-04 -->
- `FAULT_FLAG_TRIED`：在指定 `FAULT_FLAG_RETRY` 且正在重试缺页处理时设置，保证最多重试一次。见上文对 `FAULT_FLAG_ALLOW_RETRY` 的说明。

<!-- src: P0383-05 -->
- `FAULT_FLAG_USER`：表示缺页异常源自用户态。没有设置此标志就意味着异常源自内核。务必注意，这并非指发生异常的地址；该地址被假定为用户态地址。内核地址的缺页异常另由 `do_kern_addr_fault()` 处理。

<!-- src: P0383-06 -->
- `FAULT_FLAG_REMOTE`：表示正在为不同于当前进程的另一个进程地址空间触发缺页并载入内存。GUP 接口及一些显式访问远端进程地址空间的驱动程序会使用它；它不是普通缺页处理的一部分。关于 GUP 的更多内容见 8.1.2 节。其实际效果是使 `handle_mm_fault()`（对于 GUP，还有 `vma_permits_fault()`）通过 `arch_vma_access_permitted()` 检查访问权限。

<!-- src: P0383-07 -->
- `FAULT_FLAG_INSTRUCTION`：表示缺页异常发生在取指令时，即执行代码时。

<!-- src: P0383-08; list item continues on next physical page -->
- `FAULT_FLAG_INTERRUPTIBLE`：表示缺页处理可以被非致命信号中断。这只与本书讨论范围之外的 userfaultfd 有关；后者在

<!-- page: 384 -->

<!-- src: P0384-01; continuation of P0383-08; extractor misclassified ordinary text as code -->
`userfaultfd_get_blocking_state()` 中检查此标志，而该函数由 `handle_userfault()` 引用。

<!-- src: P0384-02 -->
- `FAULT_FLAG_UNSHARE`：表示发生缺页异常的匿名页如果是写时复制（CoW）页且被标记为独占，就应将其“解除共享”。GUP 在 `faultin_page()` 中使用此标志。注意，如果这是写入缺页异常（由 `FAULT_FLAG_WRITE` 表示），此标志无效，因为那种情形下无论如何都会复制该页。最终是否需要解除共享，由 `follow_page_pte()` 调用的 `gup_must_unshare()` 判定。关于 GUP 的详细讨论见 8.1.2 节。提交 `c89357e27f20`（`mm: support GUP-triggered unsharing of anonymous pages`）引入了此功能，明确目的是避免这样一种情况：派生出的页簇发生写时复制，导致用户态映射指向另一个页簇。

<!-- src: P0384-03 -->
- `FAULT_FLAG_ORIG_PTE_VALID`：表示 `struct vm_fault` 中的 `orig_pte` 字段是否包含有效条目。设置此标志表示有效，否则表示无效。`handle_pte_fault()` 根据 `struct vm_fault->pmd` 字段是否为空（由 `pmd_none()` 判定）设置或清除此标志。

<!-- src: P0384-04 -->
默认标志集为 `FAULT_FLAG_DEFAULT`，由 `FAULT_FLAG_ALLOW_RETRY`、`FAULT_FLAG_KILLABLE` 和 `FAULT_FLAG_INTERRUPTIBLE` 构成。处理硬件缺页异常时会设置这些标志。

<!-- src: P0384-05 -->
通用缺页异常处理函数 `handle_mm_fault()` 既由 6.1 节所述的体系结构专用逻辑调用，也由内核中其他多个部分调用，包括不在讨论范围内的 AMD IOMMU 驱动程序、HMM、KSM 和 ftrace 组件；更相关的是，GUP 还会通过 `faultin_page()` 和 `fixup_user_fault()` 调用它（GUP 的详细说明见 8.1.2 节）。

<!-- src: P0384-06 -->
现在来看清单 6-14 中的 `handle_mm_fault()`。

<!-- src: P0384-07; Listing 6-14 begins; exact source code -->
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

<!-- src: P0385-01; continuation of Listing 6-14; exact source code -->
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
```

<!-- src: P0385-02 -->
清单 6-14：`mm/memory.c`：`handle_mm_fault()`

<!-- src: P0385-03 -->
函数首先将任务置于 `TASK_RUNNING` 状态，因为进程在处理缺页异常时被视为正在运行，不论它此前处于何种调度器状态。

<!-- src: P0385-04 -->
此外还有大量统计更新，以及本节不讨论的 cgroup 处理（详见 cgroup 章节）。略去这些之后，剩下三个核心步骤：

<!-- src: P0385-05; list item continues on next physical page -->
- `arch_vma_access_permitted()`：执行体系结构专用检查，确保 VMA 可访问；检查参数取决于此次缺页异常是否涉及写入、执行或远端访问。

<!-- page: 386 -->

<!-- src: P0386-01; extractor misclassified list item as heading -->
- `__handle_mm_fault()`：这是通用缺页异常处理程序的核心，稍后将详细考察。

<!-- src: P0386-02 -->
- 缺页处理完成后，通过 `mm_account_fault()` 进行记账：它统计主缺页异常（页根本不在 RAM 中，很可能必须从磁盘读取）和次缺页异常（页已在内存中，最多只需由物理分配器分配），还记录性能统计数据。

<!-- src: P0386-03 -->
在整个通用缺页异常处理程序中，`__handle_mm_fault()` 通过清单 6-15 所示的 `struct vm_fault` 对象传递状态。

<!-- src: P0386-04; Listing 6-15 begins; exact source code -->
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

<!-- src: P0387-01; continuation of Listing 6-15; exact source code -->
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
```

<!-- src: P0387-02 -->
清单 6-15：`include/linux/mm.h`：`struct vm_fault`

<!-- src: P0387-03 -->
它首先包含一组在整个缺页处理过程中不变的常量字段：`vma` 是发生缺页异常的页所属的 `struct vm_area_struct`（VMA）；`gfp_mask` 指定缺页处理期间文件后备分配所用的 GFP 掩码，该掩码由 `__get_fault_gfp_mask()` 获得（GFP 标志详见物理内存章节）。

<!-- src: P0387-04 -->
此掩码默认为 `GFP_KERNEL`；否则，取 `struct address_space->gfp_mask` 字段与 `__GFP_FS`、`__GFP_IO` 按位组合的结果。接着，`pgoff` 指定发生缺页的页在 VMA 内的页偏移，由 `linear_page_index()` 确定（其具体方法见清单 7-23 及附近的讨论）。`address` 是按页对齐的缺页地址，`real_address` 则是未对齐的地址。

<!-- src: P0387-05 -->
其余字段可在缺页处理期间变化：`flags` 包含前述缺页标志；`pmd` 和 `pud` 是指向 PMD 与 PUD 条目的指针，为建立映射可能需要分配相应的条目，也可能不需要（页表结构详见虚拟内存章节）；如果已获取页表锁 `ptl`，`pte` 则包含对 PTE 条目的引用。

<!-- src: P0387-06 -->
最后，在需要时，`orig_pte` 或 `orig_pmd` 保存发生缺页异常时原有的 PTE 或 PMD；`page` 包含已分配或已指定给该映射的物理 `struct page`；若发生写时复制操作，`cow_page` 包含新复制的页；若预先分配了 PTE 页表，`prealloc_pte` 则包含它。

<!-- src: P0387-07 -->
下面从顶层开始，参照图 6-3 考察通用缺页处理机制。

<!-- src: P0387-08 -->
注意：图中的标记表示 A 调用 B，但在 B 返回后，A 还会执行其他操作。

![PDF 物理页 387 的图示快照](../images/page-0387-vector-snapshot.png)

<!-- page: 388 -->

<!-- src: P0388-01 -->
- 此图略去了大页、设备映射及其他非核心功能，以 x86-64 体系结构为前提，并为清晰起见简化了部分逻辑。

<!-- src: P0388-02 -->
图中的主流程为 `handle_mm_fault()` 调用 `__handle_mm_fault()`，按需分配或设置 P4D、PUD、PMD 页表，再进入 `handle_pte_fault()`。当 PTE 不存在时，依据 PTE 状态和 VMA 是否匿名，分别进入 `do_swap_page()`、`do_fault()` 或 `do_anonymous_page()`；在已存在 PTE 的路径中，检查 NUMA 页、写保护异常、写入及解除共享标志，并按条件更新脏位和访问位。`do_fault()` 再依据 `vm_ops->fault`、`FAULT_FLAG_WRITE` 与 `VM_SHARED`，进入 `do_read_fault()`、`do_cow_fault()` 或 `do_shared_fault()`，经 `__do_fault()`、`finish_fault()` 或 `do_set_pte()` 完成映射。图中每条具体分支及锁操作以原页快照为准。

![PDF 物理页 388 的图示快照](../images/page-0388-vector-snapshot.png)

<!-- src: P0388-03 -->
图 6-3：简化后的非大页通用缺页处理逻辑概览

<!-- src: P0388-04 -->
下面考察核心函数 `__handle_mm_fault()`；如清单 6-16 所示，这里略去大页处理，其内容将在大页章节讨论。

<!-- src: P0388-05; Listing 6-16 begins; exact source code -->
```text
4961 /*
4962   * By the time we get here, we already hold the mm semaphore
```

<!-- page: 389 -->

<!-- src: P0389-01; continuation of Listing 6-16; exact source code -->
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
```

<!-- src: P0389-02 -->
清单 6-16：`mm/memory.c`：`__handle_mm_fault()`

<!-- src: P0389-03 -->
函数先按前述方式设置 `struct vm_fault` 对象，然后沿页表逐级查找该地址；必要时通过 `p4d_alloc()`、`pud_alloc()` 和 `pmd_alloc()` 分配新的页表。虚拟内存章节详细讨论了页表结构与分配；不过，为明确这里在需要分配时如何分配页表，下面以 x86-64 为例说明：

<!-- page: 390 -->

<!-- src: P0390-01; extractor misclassified list item as code -->
- P4D：由 `p4d_alloc_one()` 分配，使用 `GFP_KERNEL_ACCOUNT` GFP 标志（GFP 标志见物理内存章节），通过 `get_zeroed_page()` 获得一个物理页，并将相应 PGD 条目设置为指向该页。

<!-- src: P0390-02; extractor misclassified list item as code/heading -->
- PUD：由 `__pud_alloc_one()` 分配，使用 `GFP_PGTABLE_USER` GFP 标志，通过 `get_zeroed_page()` 获得一个物理页，并将相应 P4D 条目设置为指向该页。

<!-- src: P0390-03; extractor misclassified list item as heading -->
- PMD：由 `pmd_alloc_one()` 分配，使用 `GFP_PGTABLE_USER` GFP 标志，通过 `alloc_pages()` 获得一个物理页，并将相应 PUD 条目设置为指向该页。

<!-- src: P0390-04 -->
注意，每次可能分配页表时，函数都会显式检查分配是否成功；若失败，则返回 `VM_FAULT_OOM`，表示内存不足，无法将该内存载入。

<!-- src: P0390-05 -->
其余缺页处理逻辑交给 `handle_pte_fault()`；略去大页逻辑后，如清单 6-17 所示。

<!-- src: P0390-06; Listing 6-17 begins; exact source code -->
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

<!-- src: P0391-01; continuation of Listing 6-17; exact source code -->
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
```

<!-- src: P0391-02 -->
清单 6-17：`mm/memory.c`：`handle_pte_fault()`

<!-- page: 392 -->

<!-- src: P0392-01 -->
首先检查 PMD 是否为新分配的（因而为空）；若是，就把 `struct vm_fault->pte` 字段置为 `NULL`，并清除 `FAULT_FLAG_ORIG_PTE_VALID`，表示尚未分配 PTE。

<!-- src: P0392-02 -->
否则，映射直到 PTE 层都有效：通过 `pte_offset_map()` 将 `pte` 字段设为指向 PTE 条目（注意，对于 64 位体系结构，并不真正发生“映射”）；此时将该条目复制到 `orig_pte`，并设置 `FAULT_FLAG_ORIG_PTE_VALID`。

<!-- src: P0392-03 -->
如果 PTE 条目为空（由 `pte_none()` 判定；PTE 条目即使为空，也可能因应用了掩码而不完全为零），就将 `pte` 字段设为 `NULL`。

<!-- src: P0392-04 -->
现在到了缺页处理中的关键节点：如果不存在 PTE 条目，意味着还没有建立任何映射（连写时复制映射也没有），此次缺页异常需要分配内存或查找页缓存条目；究竟是哪一种，由清单 6-18 所示的 `vma_is_anonymous()` 判定。

<!-- src: P0392-05; exact source code -->
```text
629  static inline bool vma_is_anonymous(struct vm_area_struct *vma)
630  {
631          return !vma->vm_ops;
632  }
```

<!-- src: P0392-06 -->
清单 6-18：`include/linux/mm.h`：`vma_is_anonymous()`

<!-- src: P0392-07 -->
这是一个关键定义：如果 `struct vm_area_struct`（VMA）没有自定义的 `struct vm_operations_struct vm_ops`，它就是匿名 VMA；也就是说，只有非匿名内存映射（通常是文件后备映射）才需要自定义 VMA 操作处理。

<!-- src: P0392-08 -->
若此函数判定 VMA 确实为匿名 VMA，就由 `do_anonymous_page()` 处理缺页；若不是，则由 `do_fault()` 处理。稍后会考察这两种情况。

<!-- src: P0392-09 -->
否则，检查 PTE 条目是否非空却不在内存中（即缺少 `_PAGE_BIT_PRESENT` 位）；若是，就说明该页已换出，交由 `do_swap_page()` 处理，交换空间章节会讨论此函数。

<!-- src: P0392-10 -->
接下来检查该页是否作为 NUMA 均衡的一部分而被解除映射；这种情况由 `do_numa_page()` 处理（详见 NUMA 章节）。

<!-- src: P0392-11 -->
最后到达写时复制处理程序 `do_wp_page()`：它处理写保护异常，其中包括至关重要的写时复制（CoW）页缺页异常。

<!-- src: P0392-12 -->
### 6.2.1 边界情形

<!-- src: P0392-13; paragraph continues on next physical page -->
前面很快带过了关键逻辑，但还必须考虑一些边界情形。检查 NUMA 页的情况之后，通过 `pte_lockptr()` 获取 PTE 页表锁，再检查是否已有并发的缺页处理程序处理了此次异常；若是，只需解锁 PTE 并退出（`update_mmu_tlb()` 对 MIPS 和 xtensa 以外的体系结构无关紧要）。

<!-- src: P0392-14; paragraph continues on next physical page -->
随后是处理读取缺页或伪写入缺页异常的逻辑。在此情况下，如果发生写入缺页，

<!-- page: 393 -->

<!-- src: P0393-01; continuation of P0392-14 -->
就通过 `pte_mkdirty()` 将根据原始 PTE 构造的条目标为脏。

<!-- src: P0393-02 -->
无论哪种情况，接着都通过 `pte_mkyoung()` 将该条目标为已访问，再由 `ptep_set_access_flags()` 尝试修改标志。后者会指出标志是否发生变化，并在条目为脏时设置它们（若只是其他标志发生变化，则不值得更新）。

<!-- src: P0393-03 -->
随后到达针对陈旧 TLB 条目所导致的伪缺页异常的专门处理*：在 x86-64 上无须额外处理，因此 `flush_tlb_fix_spurious_fault()` 是空操作。

<!-- src: P0393-04 -->
### 6.2.2 页标志

<!-- src: P0393-05 -->
下面将逐一考察这些情况。注意，在每种情况下，页表标志都由 `vm_get_page_prot()` 确定（至少最初如此；如果非匿名 VMA 需要写入通知，标志可能会修改，见 6.9 节），并存入 VMA 的 `vm_page_prot` 字段。图 3.13 详细展示了这些标志的映射方式；大体而言，它们取决于是否具有 `VM_SHARED`、`VM_READ`、`VM_WRITE` 和 `VM_EXEC`。

<!-- src: P0393-06 -->
要紧的是：所有未设置 `VM_SHARED` 的映射默认都标记为只读，因此都是写时复制映射。匿名映射和 `MAP_PRIVATE` 文件后备映射均如此。

<!-- src: P0393-07 -->
## 6.3 匿名页缺页异常

<!-- src: P0393-08 -->
此时，缺页异常发生在匿名 VMA 描述的内存范围内；该 VMA 尚无写时复制映射或任何其他已建立的映射，因此需要分配一个页。

<!-- src: P0393-09 -->
这一情形由清单 6-19 所示的 `do_anonymous_page()` 处理（略去不在本书讨论范围内的大页、userfaultfd 和 cgroup 逻辑）。

<!-- src: P0393-10; Listing 6-19 begins; exact source code -->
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

<!-- src: P0393-11; footnote -->
* 原书称 TLB 为 Transaction Lookaside Buffer——它是缓存虚拟地址到物理地址及所有相关页表标志的快表。若其中的信息过时，即使页表中的映射实际上有效，也可能触发缺页异常。

<!-- page: 394 -->

<!-- src: P0394-01; continuation of Listing 6-19; exact source code -->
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

<!-- src: P0395-01; continuation of Listing 6-19; exact source code -->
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
```

<!-- src: P0395-02 -->
清单 6-19：`mm/memory.c`：`do_anonymous_page()`

<!-- src: P0395-03 -->
首先检查 `struct vm_area_struct`（VMA）是否设置了 `VM_SHARED`；若设置，说明出了问题，因为匿名 VMA 不应设置此标志。

<!-- src: P0395-04; paragraph continues on next physical page -->
这或许有悖直觉：确实可以通过 `MAP_SHARED` 和 `MAP_ANONYMOUS` 将内存同时映射为“匿名”和共享；然而，这样做产生的并非匿名映射，而是内存映射了

<!-- page: 396 -->

<!-- src: P0396-01; continuation of P0395-04 -->
`/dev/zero` 的一个已解除链接的 tmpfs 克隆，并为其分配独立的 inode（内存映射的更多内容见第 5 章）*。

<!-- src: P0396-02 -->
接下来立即通过 `pte_alloc()` 分配新的 PTE（如果需要），并在分配时将其赋给 `struct vm_fault->pmd` 引用的 PMD 条目。如果失败，就通过 `VM_FAULT_OOM` 报告内存不足。

<!-- src: P0396-03 -->
### 6.3.1 零页

<!-- src: P0396-04 -->
缺页处理机制中一个非常有用的概念是“零页”：它是一页预先分配并清零的内存，在读取缺页时作为写时复制页映射。

<!-- src: P0396-05 -->
这样，匿名读取缺页就无须实际分配物理内存，真正的分配可以推迟到发生写入时。

<!-- src: P0396-06 -->
是否使用零页，首先取决于没有发生写入缺页（即未设置 `FAULT_FLAG_WRITE`）；请注意，我们已经在上文确认这不是共享映射。`mm_forbids_zeropage()` 也会对此施加限制，不过只有 s390 体系结构禁止零页，与这里重点讨论的 x86-64 无关。

<!-- src: P0396-07 -->
零页的 PFN 由 `my_zero_pfn()` 确定；如清单 6-20 所示，该函数只是引用外部变量 `zero_pfn`。

<!-- src: P0396-08; exact source code -->
```text
1221 static inline unsigned long my_zero_pfn(unsigned long addr)
1222 {
1223          extern unsigned long zero_pfn;
1224          return zero_pfn;
1225 }
```

<!-- src: P0396-09 -->
清单 6-20：`include/linux/pgtable.h`：`my_zero_pfn()`

<!-- src: P0396-10 -->
这个 PFN 在 `init_zero_pfn()` 中设置：该函数通过 `ZERO_PAGE()` 取得实际零页，再使用 `page_to_pfn()` 将其转换为 PFN，如清单 6-21 所示。

<!-- src: P0396-11; exact source code -->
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
```

<!-- src: P0396-12 -->
清单 6-21：`mm/memory.c`：`init_zero_pfn()`

<!-- src: P0396-13; footnote continues on next physical page -->
* `mmap_region()` 依次调用 `shmem_zero_setup()`、`shmem_kernel_file_setup()` 和 `__shmem_file_setup()` 来完成这一操作。注意，这种内存仍以交换空间为后备，因此会加入匿名 LRU 链表。

<!-- page: 397 -->

<!-- src: P0397-01 -->
这里使用 `early_initcall()` 声明该函数必须在内核初始化早期运行。

<!-- src: P0397-02 -->
x86-64 体系结构中的 `ZERO_PAGE()` 指向内核映像静态 `.bss` 段中保留的一页内存 `empty_zero_page`；由于位于该段，此页已清零，如清单 6-22 所示。

<!-- src: P0397-03; exact source code -->
```text
50  /*
51   * ZERO_PAGE is a global shared page that is always zero: used
52   * for zero-mapped memory areas etc..
53   */
54  extern unsigned long empty_zero_page[PAGE_SIZE / sizeof(unsigned long)]
55          __visible;
56  #define ZERO_PAGE(vaddr) ((void)(vaddr),virt_to_page(empty_zero_page))
```

<!-- src: P0397-04 -->
清单 6-22：`arch/x86/include/asm/pgtable.h`：`ZERO_PAGE()`

<!-- src: P0397-05 -->
这里使用 `virt_to_page()` 将内核映像中的这个地址转换为 `struct page`。

<!-- src: P0397-06 -->
从 `my_zero_pfn()` 取得的 PFN 通过 `pfn_pte()` 转换为 PTE，再由 `pte_mkspecial()` 标记为“特殊”条目；后者只是设置 `_PAGE_SPECIAL`，表明这不是普通映射。

<!-- src: P0397-07 -->
发生写时复制时，`wp_page_copy()` 会为该映射分配页，并使用 `alloc_zeroed_user_highpage_movable()` 将其清零（下文 6.9 节会谈到写时复制页）。

<!-- src: P0397-08 -->
随后通过 `pte_offset_map_lock()` 获取 PTE 页表锁及 PTE 条目地址（注意，64 位体系结构无须真正执行“映射”）。

<!-- src: P0397-09 -->
对于需要手动更新 MMU TLB 的体系结构，通过 `update_mmu_tlb()` 执行更新；x86-64 体系结构不需要这样做。

<!-- src: P0397-10 -->
最后，使用 `check_stable_address_space()` 检查 `struct mm_struct` 是否稳定。“不稳定”地址空间指 OOM 杀手已经开始回收的地址空间。此时映射可能在我们操作期间被撤去，所以只需解锁并退出；否则，继续设置 PTE 条目。

<!-- src: P0397-11 -->
### 6.3.2 `anon_vma` 的准备

<!-- src: P0397-12 -->
如果与 VMA 关联的 `struct anon_vma` 对象尚不存在，就必须通过 `anon_vma_prepare()` 设置它：该函数检查 `struct vm_area_struct`（VMA）的 `anon_vma` 字段；若为 `NULL`，则通过 `__anon_vma_prepare()` 分配新对象，或与现有的相邻对象合并，并分配、连接一个 `struct anon_vma_chain` 对象，以绑定 `anon_vma` 和 VMA。

<!-- src: P0397-13 -->
反向映射整体的深入说明见第 7 章。

<!-- src: P0397-14 -->
注意，虽然这里设置了 `anon_vma` 对象，但尚未让页簇指向它；这一步稍后才会执行，如下文所述。

<!-- page: 398 -->

<!-- src: P0398-01 -->
### 6.3.3 物理页分配

<!-- src: P0398-02 -->
映射所需的物理页由物理分配宏 `alloc_zeroed_user_highpage_movable()` 分配；以 x86-64 专用版本为例，见清单 6-23。

<!-- src: P0398-03; exact source code -->
```text
37  #define alloc_zeroed_user_highpage_movable(vma, vaddr) \
38          alloc_page_vma(GFP_HIGHUSER_MOVABLE | __GFP_ZERO, vma, vaddr)
```

<!-- src: P0398-04 -->
清单 6-23：`arch/x86/include/asm/page.h`：`alloc_zeroed_user_highpage_movable()`

<!-- src: P0398-05 -->
它调用 `alloc_page_vma()`，设置 `GFP_HIGHUSER_MOVABLE` 和 `__GFP_ZERO`。前者是一组专门用于用户态内存分配的其他物理分配标志；在 64 位系统上包括：

<!-- src: P0398-06 -->
- `__GFP_ZERO`：分配后将内存清零。这对用户内存至关重要；不清零可能造成极不安全的信息泄露，而且用户态完全依赖内存已被清零这一点。

<!-- src: P0398-07 -->
- `__GFP_MOVABLE`：用户态内存的一个关键特征是可以迁移，也就是可以根据需要移动。用户态并不关心虚拟映射指向哪个物理地址，因此可以方便地移动它。关于迁移／压缩发生的时机与方式，见相关章节。最终，这类内存被赋予 `MIGRATE_MOVABLE` 迁移类型；这是一种启发式办法，旨在避免可移动内存与不可移动内存位于同一页块。更多内容见 2.6.2 节。

<!-- src: P0398-08 -->
- `__GFP_SKIP_KASAN_POISON`、`__GFP_SKIP_KASAN_UNPOISON`：给内核 KASAN 功能的提示，不在本书讨论范围内。

<!-- src: P0398-09 -->
- `__GFP_DIRECT_RECLAIM`：如果内存压力过大，致使分配所用内存区的空闲页低于允许的最低水平，表示可以直接回收内存。更多内容见 2.4 节。

<!-- src: P0398-10 -->
- `__GFP_KSWAPD_RECLAIM`：如果内存压力使分配所用内存区低于其低水位线，表示将触发由 `kswapd` 内核线程执行的间接回收。更多内容同样见 2.4 节。

<!-- src: P0398-11 -->
- `__GFP_IO`：表示此次分配期间可以执行 I/O。

<!-- src: P0398-12 -->
- `__GFP_FS`：表示此次分配期间可以使用文件系统。

<!-- src: P0398-13 -->
- `__GFP_HARDWALL`：表示在 cgroup 中使用时，应遵守内存的 `cpuset.mems` 设置。详见 cgroup 章节。

<!-- src: P0398-14 -->
GFP 标志的深入说明见 2.6 节；物理内存分配整体的广泛讨论见第 2 章。

<!-- src: P0398-15 -->
下面考察清单 6-24 中的 `alloc_page_vma()` 本身。

<!-- page: 399 -->

<!-- src: P0399-01; exact source code -->
```text
287  static inline struct page *alloc_page_vma(gfp_t gfp,
288                  struct vm_area_struct *vma, unsigned long addr)
289  {
290          struct folio *folio = vma_alloc_folio(gfp, 0, vma, addr, false);
291
292          return &folio->page;
293  }
```

<!-- src: P0399-02 -->
清单 6-24：`include/linux/gfp.h`：`alloc_page_vma()`

<!-- src: P0399-03 -->
它调用 `vma_alloc_folio()`，后者考虑用户为此 VMA 指定的 NUMA 内存策略，并据此进行分配（详见 NUMA 章节）；最终通过 `__folio_alloc()` 执行分配，而它又调用核心物理内存分配函数 `__alloc_pages()`。

<!-- src: P0399-04 -->
内存分配完成后，通过 `__SetPageUptodate()` 设置页簇标志 `PG_uptodate`。该标志表示内存是否与磁盘同步；对于匿名内存，这一点显然成立。

<!-- src: P0399-05 -->
### 6.3.4 设置 PTE 条目

<!-- src: P0399-06 -->
接着设置 PTE 条目。首先通过 `mk_pte()`，根据 `struct vm_area_struct`（VMA）的 `vm_flags` 在其 `vm_page_prot` 字段中所反映的标志设置 PTE 标志；请注意，除非映射是共享的，否则这些映射默认总是写时复制（即只读）映射。

<!-- src: P0399-07 -->
随后调用 `pte_sw_mkyoung()`，为不能在硬件中设置已访问页表标志的体系结构设置该标志。不过，包括本书重点讨论的 x86-64 在内，合理设计的现代体系结构都会在硬件中设置它，因此这里该调用不起作用。

<!-- src: P0399-08 -->
如果此次是写入缺页，则调整 PTE 标志：由于刚刚为它分配了一个页，我们实际上不希望它再是写时复制页（只读缺页应走上文的零页路径），因此使用 `pte_mkwrite()` 和 `pte_mkdirty()` 将页表映射标记为可写、脏及软脏（写入缺页确实已经“触及”该页）。

<!-- src: P0399-09 -->
然后，将指向 PTE 条目本身的指针放入 `struct vm_fault->pte` 字段，取得其锁并放入 `ptl` 字段；这里使用 `pmd` 字段取得之前可能已分配的 PTE 页表地址。

<!-- src: P0399-10 -->
由于此时才取得 PTE 锁，必须检查竞争条件；于是使用 `pte_none()` 检查其他执行者是否抢先完成操作。若是，就释放物理页并返回。

<!-- src: P0399-11 -->
否则，与零页路径一样，使用 `check_stable_address_space()` 检查地址空间是否“稳定”（即没有成为 OOM 杀手的目标）。如果不稳定，就释放该页并中止操作。

<!-- src: P0399-12 -->
接着通过 `inc_mm_counter_fast()` 增加匿名页统计计数。

<!-- page: 400 -->

<!-- src: P0400-01 -->
### 6.3.5 加入反向映射和 LRU，并设置 PTE

<!-- src: P0400-02 -->
由于这是用户内存，还要完成几项额外工作。首先，必须通过 `page_add_new_anon_rmap()` 让页簇指向代表它的 `struct anon_vma` 对象（见清单 7-20；详细说明见 7.0.12 节）。

<!-- src: P0400-03 -->
其次，必须通过 `lru_cache_add_inactive_or_unevictable()` 将页簇加入“最近最少使用”（LRU）缓存机制。内核借此跟踪页簇最近的访问情况，以决定哪些页簇应换出或从页缓存中驱逐。详细分析见 11.2 节。

<!-- src: P0400-04 -->
现在可以通过 `set_pte_at()`（它再调用 `set_pte()`）真正设置 PTE 条目了。

<!-- src: P0400-05 -->
随后，释放 PTE 锁并返回：该页已被载入，所有页表均已正确建立，内存也已按需加入反向映射和 LRU 机制。

<!-- src: P0400-06 -->
## 6.4 非匿名页缺页异常

<!-- src: P0400-07 -->
非匿名页缺页异常由 `do_fault()` 处理；如清单 6-25 所示，该函数决定调用哪个处理程序。

<!-- src: P0400-08; Listing 6-25 begins; exact source code -->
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

<!-- src: P0401-01; continuation of Listing 6-25; exact source code -->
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
```

<!-- src: P0401-02 -->
清单 6-25：`mm/memory.c`：`do_fault()`

<!-- src: P0401-03 -->
函数首先处理一种边界情形：非匿名映射理应在 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops` 字段的 `fault` 成员中提供自己的缺页处理逻辑（通常只是委托给 `filemap_fault()`）。

<!-- src: P0401-04 -->
如果没有该处理程序，说明出了问题：或者遇到了损坏状态，此时返回 `VM_FAULT_SIGBUS`，表示应向发生缺页的进程发送 `SIGBUS`；或者发生了竞争条件，此时必须返回 `VM_FAULT_NOPAGE`，表示不知道此次缺页属于哪个页簇（即其他地方已将其载入）。

<!-- src: P0401-05; paragraph continues on next physical page -->
如果 PMD 不存在，状态肯定异常，因此无条件返回 `VM_FAULT_SIGBUS`。否则，执行与 `handle_pte_fault()` 中相同的 `pte_none()` 检查，只不过此时

<!-- page: 402 -->

<!-- src: P0402-01; continuation of P0401-05 -->
已经取得 PTE 锁：若条目仍为空，返回 `VM_FAULT_SIGBUS`；否则返回 `VM_FAULT_NOPAGE`。

<!-- src: P0402-02 -->
这样就能处理另一处缺页处理程序已读取 PTE，随后将其清除，再写回的情况；提交 `ff09d7ec9786: mm/memory.c: recheck page table entry with page table lock held` 对此作了说明。

<!-- src: P0402-03 -->
剩下的是委托给不同处理程序的各类缺页异常：

<!-- src: P0402-04; extractor split list item around code fence -->
- 读取缺页异常：未设置 `FAULT_FLAG_WRITE` 时调用 `do_read_fault()`。

<!-- src: P0402-05 -->
- `MAP_PRIVATE` 文件后备映射的写入缺页异常：文件后备的 `MAP_PRIVATE` 映射发生写入缺页时调用 `do_cow_fault()`（内存映射的一般说明见第 5 章）。即使尚不存在只读映射，此处也必须按写时复制异常处理，因为这类映射的语义规定，写入时必须对页缓存条目执行写时复制。

<!-- src: P0402-06 -->
- 共享映射的写入缺页异常：共享映射（即设置了 `VM_SHARED` 的 VMA）发生写入缺页时调用 `do_shared_fault()`。

<!-- src: P0402-07 -->
调用相应处理程序处理缺页异常后，检查 `struct vm_fault->prealloc_pte`：如果还留有预分配的 PTE 页表，就先将其释放，再返回相应缺页处理程序的结果。

<!-- src: P0402-08 -->
上述处理程序都调用 `__do_fault()`，经由 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops->fault` 处理程序将内存载入；它返回一个已加锁的页簇，并填充 `struct vm_fault` 对象中的相应字段。随后由 `finish_fault()` 真正应用此次缺页处理结果，通过 `do_set_pte()` 安装 PTE（并加入反向映射和 LRU 链表）。

<!-- src: P0402-09 -->
### 6.4.1 页簇锁

<!-- src: P0402-10 -->
执行这些操作时，页簇有时可能被更新，因此在释放锁之前，必须视其为不可供其他操作使用，以保证页簇在整个操作期间保持稳定，也就是不发生会与当前操作竞争的修改，例如移除映射或类似变化。

<!-- src: P0402-11 -->
在下述各项操作中，共用的 `__do_fault()` 处理程序获取页簇锁；完成缺页处理的共用逻辑 `finish_fault()` 则假定此锁始终被持有。

<!-- src: P0402-12; extractor misclassified ordinary text as code -->
这些锁通过 `folio_lock()` 或对应的 `struct page` 函数 `lock_page()` 获取，通过 `folio_unlock()` 或 `unlock_page()` 释放。

<!-- src: P0402-13 -->
缺页处理程序可以通过 `VM_FAULT_LOCKED` 表明它们已获取此锁；对于 `fault` 或 `page_mkwrite`，处理程序预期应如此，否则有专门处理。

<!-- src: P0402-14 -->
需要注意，这些函数不只是设置或清除页簇的 `PG_locked` 标志，还会睡眠并等待该标志被清除。

<!-- page: 403 -->

<!-- src: P0403-01 -->
围绕这些锁及其与回写等页缓存操作的相互作用，存在许多复杂机制；我们将讨论留到页缓存章节，以便详细考察。

<!-- src: P0403-02 -->
6.8 节将考察上述共用逻辑 `__do_fault()` 和 `finish_fault()`；现在先逐一看各个处理程序：

<!-- src: P0403-03 -->
## 6.5 非匿名页的读取缺页异常

<!-- src: P0403-04 -->
非匿名页的读取缺页异常由清单 6-26 所示的 `do_read_fault()` 处理。

<!-- src: P0403-05; exact source code; PDF text layer wraps long conditions -->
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
```

<!-- src: P0403-06 -->
清单 6-26：`mm/memory.c`：`do_read_fault()`

<!-- src: P0403-07 -->
在大多数情况下，该函数只是调用 `__do_fault()` 填充 `struct vm_fault` 对象，再调用 `finish_fault()` 应用已载入的内存，同时处理错误状态。

<!-- src: P0403-08 -->
关键区别在于“缺页周边映射”（fault-around）逻辑：从文件读取时，若能轻易取得相邻页，通常可以合理假定后续很可能读取这些页，因而尝试将它们映射进来很有用（这时只会产生次缺页异常）。

<!-- page: 404 -->

<!-- src: P0404-01 -->
典型例子是：文件的多个页簇已在页缓存中，但尚未映射到发生缺页的 VMA。此时直接映射它们成本较低；如果必须从磁盘取回，就不是这样了。

<!-- src: P0404-02 -->
这不同于预读：预读为预期的后续读取而从磁盘将页簇载入页缓存，代价较高。文件系统通过 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops->map_pages` 处理程序指定缺页周边映射，该处理程序通常委托给通用的 `filemap_map_pages()`。

<!-- src: P0404-03 -->
是否能够执行缺页周边映射，由 `should_fault_around()` 决定，并受静态变量 `fault_around_bytes` 控制。其默认值为 64 KiB，也可通过 debugfs 可调项 `/sys/kernel/debug/fault_around_bytes` 配置。

<!-- src: P0404-04 -->
该值必须是 2 的幂，即对应某个页阶；如果指定了其他值，就由 `fault_around_bytes_set()` 向下取整到最近的此类值。它也不能大于一个 PTE 所能映射的范围，即 `PTRS_PER_PTE` 页，因为此操作不会跨越页表边界。

<!-- src: P0404-05 -->
重要的是：这意味着发生缺页的地址确实位于被“周边映射”的范围之中。例如，如果映射 16 页（页大小为 4 KiB 时的默认数量），映射的是包含缺页地址的那组 16 页，并非紧随该地址之后的 16 页。

<!-- src: P0404-06 -->
例如，若缺页地址是 `0xe000`，载入的地址范围就是从 `0` 到 `0xf000`（含两端），并非 `0xe000` 及其之后的 16 页。向前预读是预读机制所做的事，与此不同，见页缓存章节 9.7 节。现在看清单 6-27 所示的 `should_fault_around()`。

<!-- src: P0404-07; exact source code -->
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
```

<!-- src: P0404-08 -->
清单 6-27：`mm/memory.c`：`should_fault_around()`

<!-- src: P0404-09 -->
除了一项针对 userfaultfd 的检查（不在本书讨论范围内），该函数只是确认 `map_pages` 处理程序可用，并确认 `fault_around_bytes` 至少指定了一页。

<!-- src: P0404-10; paragraph continues on next physical page -->
实际的缺页周边映射由 `do_fault_around()` 执行。如果它返回非零值，就表示发生了错误，或者

<!-- page: 405 -->

<!-- src: P0405-01; continuation of P0404-10 -->
读取缺页地址已经被载入（此时返回 `VM_FAULT_NOPAGE`）；两种情况下都不应继续处理此次缺页。

<!-- src: P0405-02; extractor misclassified introduction as heading -->
下面考察清单 6-28 所示的函数。

<!-- src: P0405-03; Listing 6-28 begins; exact source code; PDF text layer wraps long lines -->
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

<!-- src: P0406-01; continuation of Listing 6-28; exact source code -->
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

<!-- src: P0406-02 -->
清单 6-28：`mm/memory.c`：`do_fault_around()`

<!-- src: P0406-03 -->
该函数将操作委托给 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops->map_pages` 处理程序，向它传入 `struct vm_fault` 对象以及待映射的偏移范围 `start_pgoff`、`end_pgoff`。调用之前，如果 PMD 条目尚未设置，就“预分配”一个新的 PTE 页表，并放入 `prealloc_pte` 字段供处理程序使用。

<!-- src: P0406-04 -->
之所以预分配，是为了避免 `map_pages` 处理程序在原子上下文中调用分配器而产生问题；此做法由提交 `7267ec008b5c: mm: postpone page table allocation until we have page to map` 引入，并由 `f9ce0be71d1f: mm: Cleanup faultaround and finish_fault() codepaths` 完善。

<!-- src: P0406-05 -->
其余代码计算 `start_pgoff` 和 `end_pgoff` 的值。这部分比较复杂，下面仔细说明：

<!-- src: P0406-06 -->
- 从 `fault_around_bytes` 求出页数，存入 `nr_pages`。

<!-- src: P0406-07 -->
- 取得粒度为缺页周边映射块大小的掩码；例如大小为 64 KiB 时，它会按 64 KiB 的块掩去内存地址的相应位*。

<!-- src: P0406-08; list item continues on next physical page -->
- 需要让映射范围按 `fault_around_bytes` 对齐；该值保证是 2 的幂，之后只在此范围内载入指定数量的页，因此保证不会跨越页表边界†。为什么？页表的结构决定虚拟地址总是按所覆盖的地址范围对齐；例如，除非虚拟地址经过对齐到 2 MiB 的值（一个 PTE 页表可映射的范围），否则不可能跨越 PTE 页表边界。我们明确限制 `fault_around_bytes`：它至少为一个基本页的大小，小于 2 MiB，且是 2 的幂；再按该值对载入范围的起点和终点对齐，于是根本不可能

<!-- src: P0406-09; footnote -->
* 这里使用了一个常见的位运算技巧：从 2 的幂减去 1，就得到其低位的掩码（例如 `0b01000` 得到 `0b00111`）；再对其取反，就掩去高位，包括该幂所对应的那一位（例如 `0b01000` 得到 `0b111...11000`）。

<!-- src: P0406-10; footnote -->
† 页表边界是虚拟地址增加时，映射开始由至少一个不同页表指定的位置，例如从一个 PTE 进入另一个 PTE，或从一个 PMD 进入另一个 PMD，依此类推；如果映射某地址的页表项位于多个页表各自的最后一个条目，也可能一次跨越多个边界。

<!-- page: 407 -->

<!-- src: P0407-01; continuation of P0406-08 -->
越过该页表的范围（注意，还会将该范围限制在包含它的 VMA 之内）。例如，从 `0x200000` 开始、长度为 `0x200000` 字节的范围，终点为 `0x3fffff`，不会跨越边界。

<!-- src: P0407-02 -->
- 回到代码，将先前取得的掩码应用于地址，使其按 `fault_around_bytes` 对齐。必须考虑，对齐后的值可能小于 VMA 起始地址：例如 `vm_start` 为 `0x51000`、地址为 `0x5f000`，若按 `0x10000` 对齐，结果是 `0x50000`，位于 VMA 之前。为解决此问题，若对齐值低于 VMA 起点，就将其截到 VMA 起点。

<!-- src: P0407-03 -->
- 前面已将 `start_pgoff` 设为 `struct vm_fault->pgoff` 字段（由 `linear_page_index()` 设置），它包含地址在 VMA 内的页偏移。现在起始地址可能已与原缺页地址不同，因此必须从 `start_pgoff` 减去相应的偏移量。

<!-- src: P0407-04 -->
- 接下来要取得待映射范围的包含式终止页偏移 `end_pgoff`。把缺页周边映射范围的起点截到 VMA 起点会带来问题：该值可能未按 `nr_pages` 对齐，若简单加上 `nr_pages`，仍可能跨越页表边界；也可能越过 VMA 的 `vm_end`。因此必须在三个值中取最小值：PTE 页表范围的末端、`vm_end`，以及从起点偏移 `nr_pages - 1` 所得的末端。还要记住，`start_pgoff` 不仅编码地址在 VMA 内的偏移，也编码 VMA 本身在底层页缓存对象（通常是文件）中的偏移，因此计算稍有曲折。为取得最后一个 PTE 条目所映射的偏移，先从 `start_pgoff` 减去目标起始地址在 PTE 页表范围内未对齐的部分，即通过 `PTRS_PER_PTE` 的低位掩码求得的部分；再加上页表中的最大索引 `PTRS_PER_PTE - 1`，因为 `end_pgoff` 是包含式边界，并将结果存入 `end_pgoff`。另外两个值较简单：VMA 末端相对于页偏移的位置，由 `vma_pages()` 得到它跨越的页数，加上 VMA 的 `vm_pgoff`，再减 1；缺页周边映射块的末端则只是 `start_pgoff + nr_pages - 1`。

<!-- src: P0407-05 -->
- 至此已有 `start_pgoff` 和 `end_pgoff`，可以调用 `map_pages` 处理程序。

<!-- src: P0407-06 -->
默认 `map_pages` 处理程序的细节见页缓存章节 9.8 节。

<!-- page: 408 -->

<!-- src: P0408-01; heading wraps in source -->
## 6.6 非匿名 `MAP_PRIVATE` 写时复制页缺页异常

<!-- src: P0408-02 -->
通过 `mmap()` 对文件建立映射、但指定了 `MAP_PRIVATE` 时，需要特殊处理：若发生读取缺页，将建立写时复制映射；除了在硬件中被映射为只读，它与共享映射等价。

<!-- src: P0408-03 -->
然而，一旦发生写入缺页，页簇就被复制到匿名页。这就产生一种边界情形：非匿名映射也可能发生写时复制异常。

<!-- src: P0408-04 -->
尤其需要注意，若文件映射被截断，使某个已映射页不再有效（例如，以 `O_TRUNC` 标志打开文件进行覆盖，或调用 `ftruncate()` 将大小设为该页对应位置或更小），映射就会失效，写入这些已执行写时复制的匿名页中的所有数据也会丢失。

<!-- src: P0408-05 -->
这正是此类映射的危险所在：底层文件必须保持完整，映射才能继续有效。共享映射也有同样的有效性要求，但写入数据会回写到底层文件，因此不会丢失。

<!-- src: P0408-06 -->
清单 6-29 所示的 `do_cow_fault()` 处理这一边界情形（略去讨论范围外的 cgroup 逻辑）。

<!-- src: P0408-07; Listing 6-29 begins; exact source code; PDF text layer wraps long lines -->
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

<!-- src: P0409-01; continuation of Listing 6-29; exact source code -->
```text
4566          if (unlikely(ret & (VM_FAULT_ERROR | VM_FAULT_NOPAGE | VM_FAULT_RETRY)
))
4567                  goto uncharge_out;
4568          return ret;
4569 uncharge_out:
4570          put_page(vmf->cow_page);
4571          return ret;
4572 }
```

<!-- src: P0409-02 -->
清单 6-29：`mm/memory.c`：`do_cow_fault()`

<!-- src: P0409-03 -->
这与 `do_anonymous_page()`（见清单 6-19）有些相似；不同之处是，分配用于复制的页时，它不调用 `alloc_zeroed_user_highpage_movable()`，而是直接调用 `alloc_page_vma()` 并指定 `GFP_HIGHUSER_MOVABLE`。由于内容会直接复制到此页，无须预先清零。

<!-- src: P0409-04 -->
此外，新分配页放入 `struct vm_fault->cow_page` 字段，而不是 `page` 字段；若无法分配，则返回 `VM_FAULT_OOM`，表示内存不足。

<!-- src: P0409-05 -->
在此之前，通过 `anon_vma_prepare()` 建立反向映射（深入说明仍见第 7 章），因为这一映射现在已成为匿名映射。

<!-- src: P0409-06 -->
但它与匿名页缺页异常不同：必须调用 `__do_fault()` 填充 `struct vm_fault->page` 字段，才能将该页复制到 `cow_page`。

<!-- src: P0409-07 -->
如果出错，就放弃对 `cow_page` 的引用并退出。否则，若返回 `VM_FAULT_DONE_COW`，表示写时复制已由处理程序代为完成，可以直接返回。

<!-- src: P0409-08 -->
若两者都不是，此时 `page` 指向页缓存条目的页簇，`cow_page` 指向写时复制得到的匿名页簇。随后必须通过 `copy_user_highpage()` 执行复制；在 64 位系统上，这等价于调用 `copy_user_page()`，用 `page_to_virt()` 取得指定页簇的内核虚拟地址，实际相当于一次 `memcpy()`。

<!-- src: P0409-09 -->
与匿名页缺页异常一样，给 `cow_page` 设置页簇标志 `PG_uptodate`，再由 `finish_fault()` 完成剩余缺页处理（包括建立 PTE 条目）。

<!-- src: P0409-10 -->
此时 `page` 已由 `__do_fault()` 加锁，因此先解锁，再通过 `put_page()` 释放对它的引用。最后检查错误条件，或检查表明 `cow_page` 未被使用的条件（此时也要释放对它的引用），然后返回。

<!-- src: P0409-11 -->
## 6.7 非匿名共享映射的写入缺页异常

<!-- src: P0409-12; paragraph continues on next physical page -->
当非匿名页在共享映射中发生缺页（即通过指定 `MAP_SHARED` 的 `mmap()` 建立映射，从而使 VMA 具有 `VM_SHARED` 标志），并且

<!-- page: 410 -->

<!-- src: P0410-01; continuation of P0409-12; extractor misclassified as heading -->
此前没有因读取而载入时，它将经历共享写入缺页异常，由清单 6-30 所示的 `do_shared_fault()` 处理。

<!-- src: P0410-02; exact source code; PDF text layer wraps long condition -->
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
```

<!-- src: P0410-03 -->
清单 6-30：`mm/memory.c`：`do_shared_fault()`

<!-- src: P0410-04 -->
与其他非匿名缺页处理程序一样，它通过 `__do_fault()` 实际载入页、检查错误，并通过 `finish_fault()` 建立新映射；但有两点不同：如果 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops->page_mkwrite` 处理程序存在，说明底层文件系统或等效对象希望在共享页簇变为可写时收到通知；其次，通过 `fault_dirty_shared_page()` 更新脏页状态。

<!-- page: 411 -->

<!-- src: P0411-01; extractor misclassified introduction as heading -->
下面考察清单 6-31 所示的 `do_page_mkwrite()`（略去讨论范围外的交换空间逻辑）。

<!-- src: P0411-02; exact source code -->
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
```

<!-- src: P0411-03 -->
清单 6-31：`mm/memory.c`：`do_page_mkwrite()`

<!-- src: P0411-04 -->
这样，底层文件系统便可在只读映射变为可写时（由 `wp_page_shared()` 调用，见 6.9 节），或在这里共享映射未经中间读取就首次被写入时，拒绝对页簇的写访问，或执行允许写入所需的操作。

<!-- src: P0411-05; extractor misclassified ordinary text as code -->
最终，该函数调用 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops->page_mkwrite` 处理程序，并设置 `FAULT_FLAG_WRITE` 和 `FAULT_FLAG_MKWRITE`。

<!-- src: P0411-06; paragraph continues on next physical page -->
随后，若发生错误，或返回值表明此次缺页已由其他方式处理，就退出。必要时重新锁定页簇；若地址空间已不再有效（表示文件截断，或该页簇相对于其关联的 `struct address_space` 以其他方式失效），

<!-- page: 412 -->

<!-- src: P0412-01; continuation of P0411-06 -->
函数返回 0，向 `do_shared_fault()` 表示缺页处理已完成（随后会再次触发缺页）。

<!-- src: P0412-02 -->
与其他缺页处理程序的另一处区别是调用 `fault_dirty_shared_page()`；它用于处理只读非匿名映射变为可写（见 6.9 节），或像这里一样，新载入的共享映射发生写入缺页的情况。

<!-- src: P0412-03 -->
调用它时页簇处于加锁状态，因此它可以依靠页簇在整个操作期间保持稳定；完成后由它释放锁。此函数的细节留到页缓存章节讨论。

<!-- src: P0412-04 -->
## 6.8 非匿名缺页处理的共用逻辑

<!-- src: P0412-05 -->
非匿名缺页处理程序共用两部分逻辑：`__do_fault()` 真正将页簇载入，并在此过程中给它加锁；`finish_fault()` 则真正映射已载入的页簇，且假定页簇仍处于加锁状态。

<!-- src: P0412-06 -->
先看清单 6-32 所示的 `__do_fault()`，这里略去讨论范围外的页中毒逻辑。

<!-- src: P0412-07; Listing 6-32 begins; exact source code -->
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

<!-- src: P0413-01; continuation of Listing 6-32; exact source code; PDF text layer wraps long condition -->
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
```

<!-- src: P0413-02 -->
清单 6-32：`mm/memory.c`：`__do_fault()`

<!-- src: P0413-03 -->
如果 PMD 条目还没有指向 PTE 页表，而且此前尚未预分配，函数首先谨慎地预分配 PTE 页表。这样做是为避免缺页处理逻辑在回写期间不得不分配它而发生死锁（回写见页缓存章节）。提交 `63f3655f9501: mm, memcg: fix reclaim deadlock with writeback` 引入了这一处理，并作了清楚说明。接着，将缺页处理委托给底层 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops->fault` 处理程序；若发生错误，或出现无需继续操作的情况，就提前退出。

<!-- src: P0413-04 -->
最后，通过 `VM_FAULT_LOCKED` 检查缺页处理程序是否确实锁定了页簇；若没有，就自行加锁，因为调用者期望此操作返回时页簇处于加锁状态，以便安全地映射它，而不会在操作中途失去该页簇。

<!-- src: P0413-05 -->
这个处理程序实际执行的复杂操作通常委托给 `filemap_fault()`；页缓存章节会详细讨论。

<!-- src: P0413-06 -->
载入页簇后，必须在它仍加锁时将其建立到映射中，并完成最终设置。这由清单 6-33 所示的 `finish_fault()` 处理（略去讨论范围外的大页与 devmap 处理）。

<!-- src: P0413-07; Listing 6-33 begins; exact source code -->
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

<!-- src: P0414-01; continuation of Listing 6-33; exact source code; PDF text layer wraps long comment -->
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

<!-- src: P0415-01; continuation of Listing 6-33; exact source code -->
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
```

<!-- src: P0415-02 -->
清单 6-33：`mm/memory.c`：`finish_fault()`

<!-- src: P0415-03 -->
先确定 `struct vm_fault` 对象的哪个字段包含载入的页：如果这是 `MAP_PRIVATE` 映射且发生写入缺页，则为 `cow_page`；否则为 `page`。

<!-- src: P0415-04 -->
接着，在 `MAP_PRIVATE` 的情况下，通过 `check_stable_address_space()` 仔细检查地址空间状态；如果 OOM 杀手已启动，写时复制页可能在我们操作期间消失（更多内容见 OOM 杀手章节）。

<!-- src: P0415-05 -->
若尚未分配 PTE 页表，就使用预分配的页表或直接分配，之后通过 `pte_offset_map_lock()` 获取 PTE 锁（再次注意，64 位体系结构不需要真正执行“映射”）。

<!-- src: P0415-06 -->
取得 PTE 锁后，通过 `vmf_pte_changed()` 检查 PTE 是否发生变化；若变化，就返回 `VM_FAULT_NOPAGE`，表明它在我们操作期间被修改，因此无需使用刚分配的页。该函数见清单 6-34。

<!-- src: P0415-07; exact source code -->
```text
4322 static bool vmf_pte_changed(struct vm_fault *vmf)
4323 {
4324          if (vmf->flags & FAULT_FLAG_ORIG_PTE_VALID)
4325                  return !pte_same(*vmf->pte, vmf->orig_pte);
4326
4327          return !pte_none(*vmf->pte);
4328 }
```

<!-- src: P0415-08 -->
清单 6-34：`mm/memory.c`：`vmf_pte_changed()`

<!-- src: P0415-09 -->
若保存了原始 PTE 条目（也就是当时相应 PMD 已指向 PTE 页表，因而可以取得原始 PTE 条目，即使它为空），就将当前值与原始值比较，检查在取得 PTE 页表锁前它是否变化。

<!-- src: P0415-10 -->
否则，当时尚未分配 PTE 页表；后来分配的页表中各 PTE 条目均为空，因此只需通过 `pte_none()` 检查条目现在是否仍为空，就能判断有无变化。

<!-- src: P0415-11 -->
如果在操作期间没有变化，随后通过 `do_set_pte()` 设置 PTE，使其映射新载入的页，并执行各项收尾工作，如清单 6-35 所示。

<!-- page: 416 -->

<!-- src: P0416-01; exact source code -->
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
```

<!-- src: P0416-02 -->
清单 6-35：`mm/memory.c`：`do_set_pte()`

<!-- src: P0416-03; extractor misclassified ordinary text as heading -->
对于需要手动刷新的体系结构，函数会刷新指令缓存；x86-64 不需要如此。

<!-- src: P0416-04 -->
接着，`arch_wants_old_prefaulted_pte()`（与 arm64 有关）和 `pte_sw_mkyoung()`（与 MIPS 有关）处理一些边界情形下的页表更新逻辑；两者均与 x86-64 无关。

<!-- src: P0416-05 -->
与 `do_anonymous_page()` 类似，若此次是写入缺页，就把 PTE 条目标为可写和脏。这里通过 `maybe_mkwrite()` 检查，它只在包含该映射的 VMA 指定了 `VM_WRITE` 时才将映射标为可写。GUP 可以针对不可写 VMA 触发写入缺页，因此需要此检查。

<!-- src: P0416-06; paragraph continues on next physical page -->
最后，区分 `MAP_PRIVATE` 写时复制页与共享页：两种情况下都会更新相应统计；对于前者，新载入的页通过 `page_add_new_anon_rmap()` 加入匿名反向映射，

<!-- page: 417 -->

<!-- src: P0417-01; continuation of P0416-06; extractor misclassified as heading -->
详见清单 7-20 和 7.0.12 节。

<!-- src: P0417-02 -->
对于后者，页簇通过 `page_add_file_rmap()` 加入文件反向映射（反向映射的整体讨论见第 7 章）。

<!-- src: P0417-03 -->
## 6.9 写保护缺页异常

<!-- src: P0417-04 -->
如果写入缺页时已有映射，但该映射仍为只读（尽管设置了 `VM_WRITE`）；或者获取用户页（GUP）逻辑通过 `FAULT_FLAG_UNSHARE` 请求解除匿名内存映射的共享，就需要执行写时复制。该情形由 `do_wp_page()` 处理，见图 6-4。

<!-- src: P0417-05 -->
图 6-4 展示 `do_wp_page()` 在持有 PTE 锁时如何先由 `vm_normal_page()` 查找可复制页，再按是否解除共享、是否为匿名页、是否独占、引用计数与交换缓存状态，进入 `wp_pfn_shared()`、`wp_page_shared()`、`wp_page_reuse()` 或 `wp_page_copy()`。原页快照保留全部判断、返回路径和锁操作。

<!-- src: P0417-06 -->
图 6-4：写保护缺页处理程序 `do_wp_page()` 的简化概览

![PDF 物理页 417 的图示快照](../images/page-0417-vector-snapshot.png)

<!-- page: 418 -->

<!-- src: P0418-01 -->
注意，如果试图写入未设置 `VM_WRITE` 的 VMA 区域，这种情况已由 `access_error()` 处理。

<!-- src: P0418-02 -->
此函数既适用于匿名映射，也适用于非匿名映射：进程 `fork()` 后，匿名映射可能变为写时复制映射；通过 `MAP_PRIVATE` 建立的非匿名映射同样需要写时复制语义。

<!-- src: P0418-03 -->
调用 `do_wp_page()` 时，包含相关条目的 PTE 页表已加锁。清单 6-36 展示此函数；这里略去讨论范围外的 userfaultfd 和 KSM 逻辑。

<!-- src: P0418-04; Listing 6-36 begins; exact source code -->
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

<!-- src: P0419-01; continuation of Listing 6-36; exact source code; PDF text layer wraps long comment -->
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

<!-- src: P0420-01; continuation of Listing 6-36; exact source code -->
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
```

<!-- src: P0420-02 -->
清单 6-36：`mm/memory.c`：`do_wp_page()`

<!-- src: P0420-03 -->
函数首先断言：若指定了 `FAULT_FLAG_UNSHARE`，就不能同时指定 `FAULT_FLAG_WRITE`，即两者互斥。

<!-- page: 421 -->

<!-- src: P0421-01 -->
同样，若未指定 `FAULT_FLAG_UNSHARE`，就必须指定 `FAULT_FLAG_WRITE`。

<!-- src: P0421-02 -->
接着，通过 `vm_normal_page()` 取得与 PTE 关联的 `struct page` 对象，放入 `struct vm_fault->page` 字段。该函数详见 6.12 节。然后处理 PTE 不关联可复制页对象的情形（即 `vm_normal_page()` 处理的一种特殊情况）：若只是要解除共享，就无须操作，直接退出。

<!-- src: P0421-03 -->
不过，若没有映射可复制页，且映射为共享可写，就将操作交给 `wp_pfn_shared()`；这是设置了 `VM_SHARED` 的 `VM_MIXEDMAP` 或 `VM_PFNMAP` 映射特有的情况。下文考察 `wp_pfn_shared()` 时会详述。

<!-- src: P0421-04 -->
若没有映射可复制页，且上述两种情况均不适用（例如映射指向零页），就先释放 PTE 映射，再直接通过 `wp_page_copy()` 复制该页。

<!-- src: P0421-05 -->
随后分别处理匿名和非匿名映射；先看较简单的非匿名映射。

<!-- src: P0421-06 -->
### 6.9.1 非匿名页簇

<!-- src: P0421-07 -->
若请求解除共享，则无须操作，因为非匿名页不支持此操作。

<!-- src: P0421-08 -->
否则，检查非匿名 `struct vm_area_struct`（VMA）是否可写且共享；若是，就由 `wp_page_shared()` 处理此次异常。这对应 PTE 映射为只读的情况。

<!-- src: P0421-09 -->
可写、共享的非匿名映射却有只读 PTE，或许显得奇怪（而进入此代码路径确实必须如此）；但建立内存映射时的 `vma_set_page_prot()`，或通过 `mprotect()` 修改内存区域保护属性时的 `mprotect_fixup()`，若由 `vma_wants_writenotify()` 判定非匿名 VMA 需要在映射变为可写时收到通知，就会明确这样设置。

<!-- src: P0421-10 -->
### 6.9.2 匿名页簇

<!-- src: P0421-11 -->
带有可复制源页簇的匿名映射，占据此函数大部分复杂逻辑。核心是尽可能复用页簇：先做最快的检查，再尝试移除不必要的引用，看看能否因此复用（通过 `wp_page_reuse()`）。

<!-- src: P0421-12 -->
下面逐项考察（略去讨论范围外的内核同页合并 KSM 逻辑）：

<!-- src: P0421-13 -->
- 匿名独占页簇：设置了页簇标志 `PG_anon_exclusive`，表示该页簇只有一个引用，因此可以通过 `wp_page_reuse()` 直接复用。

<!-- page: 422 -->

<!-- src: P0422-01 -->
- 页簇引用过多：此时尚未给页簇加锁；如果根本没有复用希望，应尽量避免加锁。与 LRU 操作相关的页簇批次（例如 `folio_add_lru()`）在将页簇加入批次前会取得一个引用（页簇批次详见 11.7 节）；此外，交换缓存也可能持有引用（交换缓存详见交换空间章节）。因此，如果 `page_count()` 判定的引用数（它委托给 `folio_ref_count()`，最终原子读取页簇的 `_refcount` 字段）超过这三种可能的临时引用来源，就不值得尝试复用，直接通过 `wp_page_copy()` 复制。

<!-- src: P0422-02 -->
- 非 LRU 页簇：如果相关页簇不在 LRU 上，即它正处于将被加入 LRU 链表或以其他方式移动的页簇批次中，就会有额外引用。为尝试以较低成本清除该引用，调用 `lru_add_drain()` 排空本地 CPU 的 LRU 页簇批次。此操作和前述检查由提交 `d4c470970d45 – mm: optimize do_wp_page() for fresh pages in local LRU pagevecs` 引入。

<!-- src: P0422-03 -->
- 再次检查页簇引用是否过多：排空 LRU 后，明确检查是否还存在超出交换缓存所持引用的其他引用；若有，就必须复制。

<!-- src: P0422-04 -->
- 释放交换缓存引用：先通过 `trylock_page()` 尝试锁定页簇，这是不会睡眠的加锁操作；若失败，就直接复制。加锁后，就能可靠地检查页簇是否位于交换缓存中，并通过 `try_to_free_swap()` 尝试尽快将其从中释放。交换缓存详见交换空间章节。

<!-- src: P0422-05 -->
- 最后一次检查页簇引用是否过多：此时如果引用数仍超过 1，就再没有减少引用的办法了；必须复制页簇。

<!-- src: P0422-06 -->
- 复用页簇：终于可以确定只有一个引用，可以尝试复用而非复制。先调用 `page_move_anon_rmap()`，将页簇的 `mapping` 字段设为包含它的 `struct vm_area_struct`（VMA）所指向的 `struct anon_vma` 对象。例如，某进程载入一个页簇后执行 `fork()`，父进程随后解除映射，而子进程访问该页簇并触发写入缺页，此逻辑就会改为指向子进程的 `anon_vma`（详见第 7 章）。该函数还设置 `PG_anon_exclusive`，表示页簇现在为独占映射。随后通过 `unlock_page()` 解锁，并检查是否是 GUP 解除共享：若是，异常处理完成，解除共享成功。对于其他情况，最后通过 `wp_page_reuse()` 复用页簇。

<!-- page: 423 -->

<!-- src: P0423-01 -->
### 6.9.3 页簇／PFN 共享

<!-- src: P0423-02 -->
非匿名页簇后备的共享可写映射，或不以页簇为后备的共享可写映射（详见 6.12 节），发生写入缺页时，前者由 `wp_page_shared()` 处理，后者由 `wp_pfn_shared()` 处理。

<!-- src: P0423-03 -->
这类缺页的主要原因是：映射被有意标为只读，以便映射变为可写时通知底层文件系统；是否需要通知，分别由 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops->page_mkwrite` 或 `vm_ops->pfn_mkwrite` 处理程序决定。

<!-- src: P0423-04 -->
两者最终都调用 `wp_page_reuse()`，将 PTE 标为可写；两函数也相似，都会最终调用各自的 `mkwrite` 处理程序，不过 `wp_page_shared()` 还需对底层页簇作额外处理。先看清单 6-37 所示的 PFN 情况。

<!-- src: P0423-05; exact source code -->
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
```

<!-- src: P0423-06 -->
清单 6-37：`mm/memory.c`：`wp_pfn_shared()`

<!-- src: P0423-07 -->
若没有 `pfn_mkwrite` 处理程序，就直接将此次缺页交给 `wp_page_reuse()`。否则先释放 PTE 锁，使 `mkwrite` 处理程序必要时可睡眠而不产生锁竞争；设置缺页标志 `FAULT_FLAG_MKWRITE`，表示希望执行这种缺页处理行为；然后调用该处理程序。

<!-- src: P0423-08 -->
若发生错误或返回 `VM_FAULT_NOPAGE`，直接带着该结果退出；否则，由 `finish_mkwrite_fault()` 完成操作。它重新获取 PTE 锁（`wp_page_reuse()` 需要此锁），检查 PTE 是否在此期间变化，然后调用 `wp_page_reuse()`，见清单 6-38。

<!-- page: 424 -->

<!-- src: P0424-01; exact source code; PDF text layer wraps long line -->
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
```

<!-- src: P0424-02 -->
清单 6-38：`mm/memory.c`：`finish_mkwrite_fault()`

<!-- src: P0424-03; extractor misclassified ordinary text as heading -->
需要这些机制的 `VM_MIXEDMAP` 和 `VM_PFNMAP` 映射，详见 6.12 节。

<!-- src: P0424-04 -->
更常见的情况是：共享、可写的非匿名映射具有只读 PTE（最可能因为该 VMA 满足 `vma_wants_writenotify()`）。此时，写入缺页由清单 6-39 所示的 `wp_page_shared()` 处理。

<!-- src: P0424-05; Listing 6-39 begins; exact source code -->
```text
3304 static vm_fault_t wp_page_shared(struct vm_fault *vmf)
3305          __releases(vmf->ptl)
3306 {
3307          struct vm_area_struct *vma = vmf->vma;
```

<!-- page: 425 -->

<!-- src: P0425-01; continuation of Listing 6-39; exact source code -->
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
```

<!-- src: P0425-02 -->
清单 6-39：`mm/memory.c`：`wp_page_shared()`

<!-- src: P0425-03 -->
该函数的结构与 `wp_pfn_shared()` 相同，但还必须处理底层页簇。首先，通过 `get_page()` 在操作期间增加页簇的引用计数，退出时再通过 `put_page()` 减少它。

<!-- src: P0425-04 -->
若存在 `page_mkwrite` 处理程序，就通过 `do_page_mkwrite()` 调用它；正如 6.7 节清单 6-31 中 `do_shared_fault()` 调用它时所述，成功后它会取得页簇锁。执行此操作时先释放 PTE 页表锁，使处理程序可以睡眠。

<!-- src: P0425-05 -->
最后，此路径调用上述 `finish_mkwrite_fault()`，重新取得 PTE 锁并调用 `wp_page_reuse()` 复用底层页簇。

<!-- src: P0425-06 -->
若 VMA 无须在共享映射变为可写时发出通知（即没有 `page_mkwrite` 处理程序），函数就直接调用 `wp_page_reuse()`，然后锁定页簇。

<!-- page: 426 -->

<!-- src: P0426-01 -->
`fault_dirty_shared_page()` 负责处理映射现已被标脏这一事实，它要求底层页簇已加锁。完成后释放页簇引用，因为操作期间已无须再防止它突然消失。该函数见清单 6-40。

<!-- src: P0426-02; Listing 6-40 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0427-01; continuation of Listing 6-40; exact source code -->
```text
3029                  if (fpin) {
3030                          fput(fpin);
3031                          return VM_FAULT_COMPLETED;
3032                    }
3033           }
3034
3035          return 0;
3036 }
```

<!-- src: P0427-02 -->
清单 6-40：`mm/memory.c`：`fault_dirty_shared_page()`

<!-- src: P0427-03 -->
这与页缓存逻辑有一定重叠；页缓存是庞大而重要的主题，因此详细讨论留到页缓存章节，这里只简要介绍。该章节会更全面地考察。

<!-- src: P0427-04 -->
通过 `set_page_dirty()` 将页簇本身标为脏；此操作对 `struct address_mapping` 的相关处理也在该函数内完成（它是 `folio_mark_dirty()` 的旧式包装函数）。

<!-- src: P0427-05 -->
操作完成后，通过 `page_rmapping()` 取得页簇的 `address_mapping` 对象，再解锁页簇。这样安排是因为：不在锁保护下时，截断可能使映射被清零。

<!-- src: P0427-06 -->
若没有 `page_mkwrite` 处理程序，就通过 `file_update_time()` 更新与映射关联的文件的 `ctime` 和 `mtime` 字段。

<!-- src: P0427-07 -->
最后，如果页簇成功标脏，或存在并已调用 `page_mkwrite` 处理程序，并且它有 `address_space` 映射，就尽可能立即释放 `struct mm_struct` 的 `mmap_lock`：接下来会等待 I/O，释放锁可降低竞争。

<!-- src: P0427-08 -->
是否能释放，由清单 6-41 所示的 `maybe_unlock_mmap_for_io()` 判定。

<!-- src: P0427-09; Listing 6-41 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0428-01; continuation of Listing 6-41; exact source code -->
```text
624           }
625          return fpin;
626  }
```

<!-- src: P0428-02 -->
清单 6-41：`mm/internal.h`：`maybe_unlock_mmap_for_io()`

<!-- src: P0428-03 -->
只有当 `fault_flag_allow_retry_first()` 判定仍允许重试（即设置了 `FAULT_FLAG_ALLOW_RETRY`，且未设置 `FAULT_FLAG_TRIED`），并且未指定 `FAULT_FLAG_RETRY_NOWAIT`（该标志明确表示不愿等待 I/O）时，才会释放锁。

<!-- src: P0428-04 -->
若释放了 `mmap_lock`，就通过映射的 `struct file vm_file` 字段固定该映射。之后，`balance_dirty_pages_ratelimited()` 根据 `vm.dirty_ratio` 等脏页可调参数，可能将脏页回写。详见页缓存章节。

<!-- src: P0428-05 -->
如果取得了文件引用，就释放它并返回 `VM_FAULT_COMPLETED`，表示缺页已处理完且锁已释放；否则返回 0，表示无须设置额外的缺页标志。

<!-- src: P0428-06 -->
### 6.9.4 页复用

<!-- src: P0428-07 -->
复用共享可写的非匿名 PFN 或页簇（通过 `wp_pfn_shared()` 或 `wp_page_shared()`），或确定某个匿名页只有单一引用时，都由清单 6-42 所示的 `wp_page_reuse()` 复用底层页簇。

<!-- src: P0428-08; Listing 6-42 begins; exact source code -->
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

<!-- src: P0429-01; continuation of Listing 6-42; exact source code -->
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
```

<!-- src: P0429-02 -->
清单 6-42：`mm/memory.c`：`wp_page_reuse()`

<!-- src: P0429-03 -->
NUMA 均衡逻辑通过 `cpupid` 字段跟踪最后访问页簇的 CPU；该字段通常编码在 `struct folio->flags` 中（如果体系结构和内核配置使该字段空间不足，则放在 `_last_cpupid` 字段中）。通过 `page_cpupid_xchg_last()` 清除此信息，因为它已失效（上次访问该页簇的可能是无关的共享进程）。

<!-- src: P0429-04 -->
`flush_cache_page()` 和 `update_mmu_cache()` 用于需要手动维护内存缓存的体系结构；本书重点讨论的 x86-64 不需要如此。

<!-- src: P0429-05 -->
新 PTE 条目由原始条目 `struct vm_fault->orig_pte` 派生；差别仅是通过 `pte_mkyoung()` 设置已访问标志，通过 `pte_mkdirty()` 标脏，且当 VMA 设置了 `VM_WRITE` 时通过 `maybe_mkwrite()` 标为可写。

<!-- src: P0429-06; extractor misclassified ordinary text as heading -->
在释放 PTE 页表锁和更新统计之前，`ptep_set_access_flags()` 会更新这些标志。

<!-- src: P0429-07 -->
### 6.9.5 页簇复制

<!-- src: P0429-08 -->
如果其他办法都不可行，由于共享只读页簇存在多个引用而必须执行写时复制或解除共享，就只能复制它。清单 6-43 所示的 `wp_page_copy()` 负责此事（略去讨论范围外的 MMU 通知器、userfaultfd、延迟记账和 cgroup 逻辑）。

<!-- src: P0429-09; Listing 6-43 begins; exact source code -->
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

<!-- src: P0430-01; continuation of Listing 6-43; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0431-01; continuation of Listing 6-43; exact source code -->
```text
...
3144           /*
3145           * Re-check the pte - we dropped the lock
3146            */
3147          vmf->pte = pte_offset_map_lock(mm, vmf->pmd, vmf->address, &vmf->ptl);
```

<!-- src: P0431-02 -->
清单 6-43：`mm/memory.c`：`wp_page_copy()` 中的页簇复制

<!-- src: P0431-03 -->
调用此函数时持有输入页簇的引用（前提是它确实有页簇后备，而非纯 PFN 映射），因此它不会在操作期间消失。

<!-- src: P0431-04 -->
此时目标页簇将是匿名的：映射本来可能就是匿名映射；若是通过 `MAP_PRIVATE` 建立的文件后备映射，写时复制后，该 `struct vm_area_struct`（VMA）便同时存在于 `struct anon_vma` 和 `struct address_mapping->i_mmap` 两棵反向映射树中。

<!-- src: P0431-05 -->
因此，如果尚未准备与此映射关联的 `anon_vma`，就必须通过 `anon_vma_prepare()` 分配并准备它。反向映射的更多内容见第 7 章。

<!-- src: P0431-06 -->
接下来真正复制页簇：如果映射的是零页，就不需要复制，只需通过 `alloc_zeroed_user_highpage_movable()` 取得一个已清零的页。若分配失败，就进入内存不足路径，返回 `VM_FAULT_OOM`，最终调用 OOM 杀手（详见相关章节）。

<!-- src: P0431-07 -->
否则，通过 `alloc_page_vma()` 分配新页簇（注意不清零，因为马上就会复制内容），并通过 `__wp_page_copy_user()` 复制该页。若复制失败，就减少源页簇和新分配页簇的引用计数并返回 0；如果并发的缺页处理程序已解决异常，就可继续运行；否则会再次触发缺页，并重新尝试。

<!-- src: P0431-08 -->
对于有页簇后备的情况，`__wp_page_copy_user()` 很简单；对特殊 PFN 映射则较复杂，留到 6.12 节考察。复制完成后，通过生成的辅助函数 `__SetPageUptodate` 设置 `PG_uptodate`，将页簇标为最新。

<!-- src: P0431-09 -->
接着更新 PTE 并完成其余收尾工作。首先通过 `pte_offset_map_lock()` 获取 PTE 页表锁，为更新 PTE 条目做准备。

<!-- src: P0431-10 -->
其余逻辑见清单 6-44。

<!-- src: P0431-11; Listing 6-44 begins; exact source code -->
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

<!-- src: P0432-01; continuation of Listing 6-44; exact source code; PDF text layer wraps comments -->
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

<!-- src: P0433-01; continuation of Listing 6-44; exact source code; PDF text layer wraps comments -->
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
```

<!-- src: P0433-02 -->
清单 6-44：`mm/memory.c`：`wp_page_copy()` 的 PTE 更新与收尾工作

<!-- src: P0433-03 -->
由于此前释放了 PTE 页表锁，而现在才重新获取，必须检查 PTE 是否在操作期间变化。若未变化，便开始设置 PTE，先更新统计数据。

<!-- page: 434 -->

<!-- src: P0434-01 -->
在 x86-64 上无须手动刷新缓存，因此 `flush_cache_page()` 及相关函数都是空操作，无须讨论；`pte_mksoft_dirty()` 同样无关。

<!-- src: P0434-02 -->
若不是仅解除映射的共享，就通过 `pte_mkdirty()` 将其标脏；与其他缺页处理程序一样，如果 VMA 设置了 `VM_WRITE`，再通过 `maybe_mkwrite()` 将其标为可写。

<!-- src: P0434-03 -->
随后到达更微妙的逻辑：现在要改变既有虚拟映射所指向的物理地址。各 CPU 的 TLB 缓存中可能分别保留着虚拟地址到旧物理地址的映射，因此必须格外小心，确保整个系统一致地更新映射。

<!-- src: P0434-04 -->
先调用 `ptep_clear_flush_notify()`；由于 MMU 通知不在本书范围内，这里只考察它调用的 `ptep_clear_flush()`，见清单 6-45。

<!-- src: P0434-05; exact source code -->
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
```

<!-- src: P0434-06 -->
清单 6-45：`mm/pgtable-generic.c`：`ptep_clear_flush()`

<!-- src: P0434-07 -->
它通过 `ptep_get_and_clear()` 清除 PTE：该函数在将条目清零前先取得旧 PTE 条目，并返回其原有值。

<!-- src: P0434-08 -->
接着，通过清单 6-46 所示的 `pte_accessible()` 判断 PTE 原先是否可访问，也就是是否可能存在于某个 TLB 中。

<!-- src: P0434-09; exact source code -->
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
```

<!-- src: P0434-10 -->
清单 6-46：`arch/x86/include/asm/pgtable.h`：`pte_accessible()`

<!-- page: 435 -->

<!-- src: P0435-01 -->
如果 PTE 条目被标为存在；或者设置了 `_PAGE_PROTNONE` 页表标志，且 `struct mm_struct->tlb_flush_pending` 表明有待执行的刷新（即某个映射正经历需要刷新的 NUMA 再均衡，详见 NUMA 章节），就认为它可访问。

<!-- src: P0435-02 -->
最后，若确实需要刷新此条目的 TLB 缓存，就通过 `flush_tlb_page()` 执行；其机制将在 7.1 节详细讨论。

<!-- src: P0435-03 -->
完成后，其他任何 CPU 若尝试访问此内存，都会触发缺页异常并与我们竞争，而不会访问错误的物理地址。

<!-- src: P0435-04 -->
因此，现在可以直接设置 PTE，不必再担心 TLB 状态；任何与此操作竞争的访问，要么如上所述触发缺页，要么取得正确映射，不会使用陈旧映射。

<!-- src: P0435-05 -->
接着通过 `page_add_new_anon_rmap()` 将新匿名页簇加入反向映射（详见 7.0.12 节），并通过 `lru_cache_add_inactive_or_unevictable()` 加入相应 LRU 链表，使其可以被回收（LRU 链表的工作方式见 11.7 节）。

<!-- src: P0435-06 -->
通过 `set_pte_at_notify()` 设置 PTE 条目；MMU 通知仍不在本书范围内，因此不考察该部分逻辑，但请注意，它最终依次调用 `set_pte_at()` 和 `set_pte()`。

<!-- src: P0435-07 -->
随后，使用 `page_remove_rmap()` 减少被复制源页簇的映射计数时需要谨慎：第 7 章所述的反向映射逻辑可能导致仍可见的页簇被不恰当地复用；不过，将此操作安排在清除 PTE 条目之后即可避免该问题。

<!-- src: P0435-08 -->
最后，让局部变量 `new_page` 指向旧页簇，以便随后减少旧页簇而非新分配页的引用。

<!-- src: P0435-09 -->
完成后，最终会把旧页簇的引用计数减 2：既撤销前面新增的引用，也计入此映射写时复制后失去的底层引用。

<!-- src: P0435-10 -->
否则，例如 PTE 在操作期间被改变（另一个缺页处理程序竞争获胜），就按需减少可能新分配的页簇的引用，以及前面对源页簇新增的引用。

<!-- src: P0435-11 -->
此外，释放 PTE 页表锁；若确实复制了页簇，就通过 `free_swap_cache()` 尝试释放交换缓存。该函数检查页簇是否已无映射计数，并尝试获取锁来执行释放（更多内容见交换空间章节）。

<!-- src: P0435-12 -->
最后，若复制了页且这不是解除共享操作，就返回 `VM_FAULT_WRITE` 加以表示。

<!-- src: P0435-13 -->
## 6.10 栈扩展

<!-- src: P0435-14; paragraph continues on next physical page -->
在 `do_user_addr_fault()` 中，如果找不到包含缺页地址的 `struct vm_area_struct`（VMA），但找到一个位于其上方、

<!-- page: 436 -->

<!-- src: P0436-01; continuation of P0435-14; extractor misclassified as heading -->
且设置了 `VM_GROWSDOWN` 标志的 VMA，就调用 `expand_stack()` 扩展栈。

<!-- src: P0436-02 -->
Linux 中的栈会自动扩展，直到达到栈大小资源限制所指定的最大值；这一功能正是实现这种扩展的机制。相关检查由 `expand_stack()` 执行。下面考察栈向下增长的情况；大多数现代体系结构以及某些 x86-64 情况均如此。

<!-- src: P0436-03 -->
它再调用 `expand_downwards()`，传入缺页地址和位于其上方的 VMA（略去讨论范围外的大页、性能事件跟踪和调试逻辑），见清单 6-47。

<!-- src: P0436-04; Listing 6-47 begins; exact source code -->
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

<!-- src: P0437-01; continuation of Listing 6-47; exact source code; PDF text layer wraps comments -->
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
```

<!-- src: P0437-02 -->
清单 6-47：`mm/mmap.c`：`expand_downwards()`

<!-- src: P0437-03 -->
首先查看栈 VMA 下方最近的 VMA：若它可访问（由 `vma_is_accessible()` 判定，该函数只检查 `VM_READ`、`VM_WRITE` 或 `VM_EXEC` 是否设置），就检查其末端与栈 VMA 之间是否至少保留 `stack_guard_gap` 字节。默认间隙为 256 个基本页；在页大小为 4 KiB 的体系结构上即 1 MiB，也可通过内核命令行参数 `stack_guard_gap` 调整。

<!-- page: 438 -->

<!-- src: P0438-01 -->
然后确保 VMA 已分配 `struct anon_vma` 对象。接着必须仔细协调锁，以防并发更新：先对 `anon_vma` 取得写锁，防止栈并发扩展，再检查 VMA 是否已被更新。

<!-- src: P0438-02 -->
若尚未更新，就先检查所需的栈增长量是否小于等于 VMA 的虚拟页偏移 `vm_pgoff`；若增长量更大，起始地址将低于零。

<!-- src: P0438-03 -->
接着通过 `acct_stack_growth()` 检查是否允许扩展栈，稍后会考察该函数。

<!-- src: P0438-04 -->
若允许，还要执行另一处复杂的锁操作：看似奇怪地获取 `struct mm_struct->page_table_lock`。这是因为必须更新 VMA 间隙（见 5.1 节），而其他并发的缺页处理程序也持有 `mm_struct->mmap_lock` 信号量的读锁，不能允许它们同时更新该间隙。进程地址空间加锁详见 4.3.4.1 节。若 VMA 设置了 `VM_LOCKED`，表示以后所有分配都应自动通过 `mlock` 锁定、即固定在内存中（可通过以 `MCL_FUTURE` 调用 `mlockall()`，或在 `mmap()` 中指定 `MAP_LOCKED`），还要相应更新 `mm_struct->locked_vm` 统计值。

<!-- src: P0438-05 -->
随后通过 `vm_stat_account()` 更新 `mm_struct->stack_vm` 和 `mm_struct->total_vm` 统计值，再执行反向映射收尾工作（见第 7 章）：通过 `anon_vma_interval_tree_pre_update_vma()`，从以 `struct anon_vma` 为根的区间树中移除经 VMA 的 `struct anon_vma_chain` 连接对象引用该 VMA 的条目。

<!-- src: P0438-06 -->
之所以需要如此，是因为这棵树中的条目以 VMA 的 `vm_pgoff` 字段为键，而该字段即将改变。

<!-- src: P0438-07 -->
然后调整 `vm_start` 和 `vm_pgoff`，将缺页地址纳入 VMA 范围，再通过 `anon_vma_interval_tree_post_update_vma()` 重新建立反向映射。

<!-- src: P0438-08 -->
通过 `vma_gap_update()` 更新 VMA 的子树间隙计算，随后释放不再需要的 `page_table_lock`。最后释放 `anon_vma` 锁，操作完成。

<!-- src: P0438-09 -->
下面回到清单 6-48 所示的 `acct_stack_growth()`（略去大页逻辑）。

<!-- src: P0438-10; Listing 6-48 begins; exact source code -->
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

<!-- src: P0439-01; continuation of Listing 6-48; exact source code -->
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
```

<!-- src: P0439-02 -->
清单 6-48：`mm/mmap.c`：`acct_stack_growth()`

<!-- src: P0439-03 -->
第一项检查通过 `may_expand_vm()` 确认是否遵守地址空间限制 `RLIMIT_AS` 和数据段限制 `RLIMIT_DATA`。

<!-- src: P0439-04 -->
接着明确检查栈是否超过 `RLIMIT_STACK` 指定的最大允许大小，再在适用时通过 `mlock_future_check()` 检查是否超过 `RLIMIT_MEMLOCK`（当进程以 `MCL_FUTURE` 标志调用过 `mlockall()` 时相关）。

<!-- src: P0439-05 -->
最后，调用 `security_vm_enough_memory_mm()`，按超量提交模式检查是否会超过可用内存（见 4.1 节），同时执行现有的安全钩子检查。

<!-- src: P0439-06 -->
## 6.11 用户态无效区域的处理

<!-- src: P0439-07 -->
用户态对地址空间错误区域的所有访问最终都会调用 `__bad_area_nosemaphore()`，无论是直接调用，还是经由 `bad_area_nosemaphore()`、`__bad_area()` 或 `bad_area()`。

<!-- src: P0439-08; extractor misclassified introduction as heading -->
下面考察清单 6-49 所示的函数；这里略去内核态处理。

<!-- src: P0439-09; Listing 6-49 begins; exact source code -->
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

<!-- src: P0440-01; continuation of Listing 6-49; exact source code -->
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
```

<!-- src: P0440-02 -->
清单 6-49：`arch/x86/mm/fault.c`：x86-64 的 `__bad_area_nosemaphore()` 用户态处理路径

<!-- src: P0440-03 -->
首先考虑一种边界情形：异常发生在内核态，却来自带有用户态寄存器且地址位于用户态的进程。这专门用于处理写作本书时 Intel 的一项新功能 CET；该功能利用用户态影子栈提供安全缓解措施（更多内容见 `x86/fault: #PF improvements, mostly related to USER bit`）。这种情况下，只通过 `page_fault_oops()` 触发内核 oops。

<!-- src: P0440-04; paragraph continues on next physical page -->
对于其余处理，先确保本地 IRQ 已启用，因为此时再无理由抑制它们。随后检查

<!-- page: 441 -->

<!-- src: P0441-01; continuation of P0440-04 -->
两种非常特定的情况：此次异常是否由 CPU 预取内存引起（由 `is_prefetch()` 检查）；或者是否发生在存在特定勘误的古老 AMD K8 处理器上（由 `is_errata100()` 检查）。任一情况均直接退出，必要时可再次触发缺页。

<!-- src: P0441-02 -->
随后通过 `sanitize_error_code()` 调整报告的错误码，避免用户态访问内核地址时泄露内核页表信息，见清单 6-50。

<!-- src: P0441-03; exact source code -->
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
```

<!-- src: P0441-04 -->
清单 6-50：`arch/x86/mm/fault.c`：`sanitize_error_code()`

<!-- src: P0441-05 -->
接着检查是否需要通过 `fixup_vdso_exception()` 对 VDSO 进行修复；该机制让某些系统调用能使用内核与用户态共享的内存来提高性能，不在本书讨论范围内。

<!-- src: P0441-06 -->
若 `show_unhandled_signals` 设置为在内核日志中显示未处理的段错误，就通过 `show_signal_msg()` 输出；许多程序员都熟悉清单 6-51 所示的这种输出。

<!-- src: P0441-07; Listing 6-51 begins; exact source code -->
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

<!-- src: P0442-01; continuation of Listing 6-51; exact source code -->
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
```

<!-- src: P0442-02 -->
清单 6-51：`arch/x86/mm/fault.c`：`show_signal_msg()`

<!-- src: P0442-03 -->
`set_signal_archinfo()` 更新进程 `struct task_sched->thread` 字段中的体系结构专用 `struct thread_struct` 对象，保存错误码和缺页地址。

<!-- src: P0442-04 -->
随后向用户态进程发送信号：若错误由保护键引起，则使用 `force_sig_pkuerr()`（该主题不在本书范围内）；普通的 `SIGSEGV` 缺页异常则使用 `force_sig_fault()`。

<!-- src: P0442-05 -->
最后再次禁用本地 IRQ，因为函数完成时缺页处理逻辑期望它们处于禁用状态。

<!-- src: P0442-06 -->
## 6.12 特殊映射

<!-- src: P0442-07 -->
某些用户态映射被视为“特殊”：定义上，没有描述底层物理内存范围的 `struct page`（因而也没有 `struct folio`）对象。这些对象实际上也可能存在，只是可能不希望对它们应用通常的引用计数机制，例如映射到用户态的内核内存。

<!-- src: P0442-08 -->
现代体系结构使用用户可定义的页表标志表示特殊映射；在 x86-64 上，该标志为 `_PAGE_SPECIAL`。因此可通过 `pte_special()` 简单检查。

<!-- src: P0442-09 -->
特殊映射大致有两种，由互斥的 `struct vm_area_struct`（VMA）标志区分：`VM_PFNMAP` 表示虚拟地址与 PFN 之间的线性映射；`VM_MIXEDMAP` 表示同一区间可混合纯 PFN 映射和有页簇描述的映射。

<!-- src: P0442-10 -->
`vm_normal_page()` 用于取得给定 VMA 中特定地址的页对象。清单 6-52 展示该函数（略去讨论范围外的 devmap 逻辑，以及不支持特殊映射页表标志的体系结构所用逻辑）。

<!-- src: P0442-11; Listing 6-52 begins; exact source code; PDF text layer wraps comment -->
```text
570  /*
571   * vm_normal_page -- This function gets the "struct page" associated with a
pte.
572   *
573   * "Special" mappings do not wish to be associated with a "struct page" (
either
```

<!-- page: 443 -->

<!-- src: P0443-01; continuation of Listing 6-52; exact source code; PDF text layer wraps comments -->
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

<!-- src: P0444-01; continuation of Listing 6-52; exact source code -->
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
```

<!-- src: P0444-02 -->
清单 6-52：`mm/memory.c`：`vm_normal_page()`

<!-- src: P0444-03 -->
对于零页或特殊映射，该函数返回 `NULL`，除非 VMA 提供了 `struct vm_operations_struct vm_ops->find_special_page` 处理程序。该处理程序仅在一处使用（虚拟化框架 Xen 驱动程序内），因此不大可能遇到。

<!-- src: P0444-04 -->
`VM_MIXEDMAP` 变体允许通过 `vm_insert_pages()` 将多个页、通过 `vm_insert_page()` 将单个页插入现有 VMA。较简单的接口是 `vm_map_pages()`。页簇之外的条目可由缺页处理程序通过 `vmf_insert_mixed()` 映射。

<!-- src: P0444-05 -->
本书不详细考察 `VM_MIXEDMAP` 映射，因为它超出讨论范围；但必须知道这种映射存在，可用于把内核或设备内存映射到用户态。

<!-- src: P0444-06 -->
`VM_PFNMAP` 是两种主要特殊映射形式中较简单的一种，通常用于直接将一段内核内存映射到用户态，通常通过 `remap_pfn_range()` 实现；后者最终调用清单 6-53 所示的 `remap_pfn_range_notrack()` 完成主要工作。

<!-- src: P0444-07; Listing 6-53 begins; exact source code -->
```text
2471 /*
2472   * Variant of remap_pfn_range that does not call track_pfn_remap.  The caller
2473   * must have pre-validated the caching bits of the pgprot_t.
2474   */
```

<!-- page: 445 -->

<!-- src: P0445-01; continuation of Listing 6-53; exact source code -->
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

<!-- src: P0446-01; continuation of Listing 6-53; exact source code -->
```text
2522                          return err;
2523          } while (pgd++, addr = next, addr != end);
2524
2525          return 0;
2526 }
```

<!-- src: P0446-02 -->
清单 6-53：`mm/memory.c`：`remap_pfn_range_notrack()`

<!-- src: P0446-03 -->
该函数遍历用户态映射的页表，必要时分配页表，并在 `remap_pte_range()` 中将指定内核 PFN 放入 PTE。注意，若这是写时复制映射，`vm_pgoff` 会设为范围起点的 PFN。没有特殊 PTE 标志的体系结构必须借此识别原始映射，因此需要这样设置。

<!-- src: P0446-04 -->
当写时复制映射（即非共享映射）发生写时复制缺页时，由清单 6-54 所示的 `__wp_page_copy_user()` 处理（略去不具备硬件已访问位的体系结构的逻辑）。

<!-- src: P0446-05; Listing 6-54 begins; exact source code -->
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

<!-- src: P0447-01; continuation of Listing 6-54; exact source code -->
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
```

<!-- src: P0447-02 -->
清单 6-54：`mm/memory.c`：`__wp_page_copy_user()`

<!-- src: P0447-03 -->
此函数也用于复制非特殊映射；不过，那种情况很简单，由 `copy_user_highpage()` 处理，其余逻辑则专门用于特殊映射。

<!-- src: P0447-04; paragraph continues on next physical page; extractor misclassified as heading -->
为了执行写时复制，内核直接从源页的用户态映射复制内容（该映射会设置相应的

<!-- page: 448 -->

<!-- src: P0448-01; continuation of P0447-04 -->
PFN），通过 `__copy_from_user_inatomic()` 复制到新分配页；它是通常使用的 `copy_from_user()` 的不安全版本（详见 8.1.1 节）。

<!-- src: P0448-02 -->
若复制失败，就在持有 PTE 页表锁的情况下重试；如果仍失败，就将目标页清零。

<!-- src: P0448-03 -->
这里较快地带过此主题：了解这类映射以及缺页时如何处理它们很有用，但其具体用途的复杂细节超出了本书范围。

<!-- page: 449 -->

<!-- PDF 物理页 449 仅有运行页眉，无正文源单元。 -->
