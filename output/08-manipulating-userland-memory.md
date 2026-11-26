<!-- page: 552 -->

# 8

## 用户空间内存操作

## 内存

存在多种情况，内核和用户态都需要操作用户空间内存。本章首先探讨内核执行此操作的手段，即通过直接用户内存访问（uaccess）和获取用户页（GUP）机制，随后考察若干用于操作用户空间内存属性的用户空间 API：mremap()、madvise()、mlock() 和 mprotect()。

## 8.1 从内核访问用户内存

有时内核需要访问用户空间内存。这与访问内核内存相比要复杂得多，因为访问内核内存可以直接使用直接映射（或内核文本映射），通过 __pa()、__va()、virt_to_folio() 及相关函数进行寻址，且只需考虑内核同步问题。

另一方面，用户空间映射并不那么容易被访问——它们各自拥有独立的页表，如果需要确定与之关联的页簇，就必须遍历这些页表，并且可能

<!-- page: 553 -->

并且随时可以被用户态操作，当用户态进程映射和取消映射内存时，这些映射可能会完全从你脚下消失。

内核中有两个独立的部分使内核能够访问用户内存——用户访问（或简称为 uaccess）和获取用户页（Get User Pages，GUP）接口。我们将对两者进行考察。

用户访问函数由当前进程的内核模式使用，仅尽力在用户内存和内核内存之间传输数据，不尝试执行任何类型的锁定或调整引用计数。

另一方面，GUP 允许固定页簇（即增加底层页簇的引用计数，使得在取消固定之前它们不会被释放），可选地返回页簇和 VMA 对象，并允许对整个操作的执行方式进行细粒度控制。

### 8.1.1 用户访问

许多内核系统调用从用户态映射中读取数据或向用户态映射写入数据。这些操作发生在当前进程的上下文中，处于内核模式，因此如果指定的用户态虚拟地址是有效的，要么其用户态映射已经就位，要么可以按需触发缺页异常将其调入（即该地址将在 VMA 中被标记为有效）。

uaccess 功能利用了这一点，通过在内核模式下执行一个非常精心编排和定制的 memcpy() 版本来实现。

这样做的基本问题，也是为什么你绝不应在内核中直接访问用户内存的原因，在于源自内核模式的未处理缺页异常通常没有恢复手段，从而导致内核 oops。

请注意，当从内核访问用户态内存并发生被正确处理的缺页异常（即页被调入）时，一切功能表现就如同该内存是由用户态调入的一样。有关缺页异常逻辑的详细信息，请参阅第 6 章。

然而，某些内核函数被赋予了特殊指定，允许它们触发缺页异常。这些函数使用所谓的“异常表”来标记允许访问的内核虚拟内存区域，以及关于如何从错误中恢复的信息。

关键的用户访问函数 copy_from_user() 和 copy_to_user() 正是使用这种机制来执行这些操作的。考察这两个函数：

```text
148  static __always_inline unsigned long __must_check
149  copy_from_user(void *to, const void __user *from, unsigned long n)
150  {
151          if (check_copy_size(to, n, false))
152                  n = _copy_from_user(to, from, n);
153          return n;
154  }
Listing 8-1: include/linux/uaccess.h: copy_from_user()
156  static __always_inline unsigned long __must_check
```

<!-- page: 554 -->

```text
157  copy_to_user(void __user *to, const void *from, unsigned long n)
158  {
159          if (check_copy_size(from, n, true))
160                  n = _copy_to_user(to, from, n);
161          return n;
162  }
Listing 8-2: include/linux/uaccess.h: copy_to_user()
```

请注意，`__must_check` 是一个编译器指令，如果返回值未被使用，它会生成一个警告；而 `__user` 是一个静态分析标签，用于断言传入的指针是用户态指针。

这两个函数都由 `from` 和 `to` 参数化，分别指示源缓冲区和目标缓冲区，`n` 指定要复制的字节数，返回值指示未能复制的字节数。该值非零通常意味着发生了缺页异常，因此可以将其用作错误指示器——如果结果为零，则操作成功，否则失败。在失败时，尾部字节会被清零。

这些函数的实际实现由 `_copy_from_user()` 和 `_copy_to_user()` 提供，具体是否内联取决于体系结构，但在我们重点关注的 x86-64 上，它们不会被内联。检查这些函数：

```text
10  unsigned long _copy_from_user(void *to, const void __user *from, unsigned long
```

n)

```text
11  {
12          unsigned long res = n;
13          might_fault();
14          if (!should_fail_usercopy() && likely(access_ok(from, n))) {
15                  instrument_copy_from_user(to, from, n);
16                  res = raw_copy_from_user(to, from, n);
17           }
18          if (unlikely(res))
19                  memset(to + (n - res), 0, res);
20          return res;
21  }
Listing 8-3: lib/usercopy.c: _copy_from_user()
26  unsigned long _copy_to_user(void __user *to, const void *from, unsigned long n
```

)

```text
27  {
28          might_fault();
29          if (should_fail_usercopy())
30                  return n;
31          if (likely(access_ok(to, n))) {
32                  instrument_copy_to_user(to, from, n);
33                  n = raw_copy_to_user(to, from, n);
34           }
35          return n;
```

<!-- page: 555 -->

```text
36  }
Listing 8-4: lib/usercopy.c: _copy_to_user()
```

### 注意：

- might_fault() 被内核锁/原子睡眠调试使用，并且仅在配置了 CONFIG_PROVE_LOCKING 或 CONFIG_DEBUG_ATOMIC_SLEEP 时才有意义。

- should_fail_usercopy() 是故障注入逻辑的一部分（仅在配置了 CONFIG_FAULT_INJECTION_USERCOPY 时才有意义），且不在本书讨论范围内。

- instrument_copy_from_user() 和 instrument_copy_to_user() 被 KASAN 和 KCSAN 使用，这两者均不在本书讨论范围内。

access_ok() 宏用于确定指定地址是否有效以进行用户态访问，在 x86-64 架构中，它使用通用的 __access_ok() 处理程序，该程序简单地检查地址是否低于允许的最大用户态虚拟地址，即 TASK_SIZE_MAX。

### 繁重的工作留给了这些函数的原始版本。检查这些函数：

```text
49  static __always_inline __must_check unsigned long
50  raw_copy_from_user(void *dst, const void __user *src, unsigned long size)
51  {
52          return copy_user_generic(dst, (__force void *)src, size);
53  }
Listing 8-5: arch/x86/include/asm/uaccess_64.h: raw_copy_from_user()
55  static __always_inline __must_check unsigned long
56  raw_copy_to_user(void __user *dst, const void *src, unsigned long size)
57  {
58          return copy_user_generic((__force void *)dst, src, size);
59  }
Listing 8-6: arch/x86/include/asm/uaccess_64.h: raw_copy_to_user()
```

注意，__force 是一个静态分析提示，对普通构建没有影响。它表示不应检查该指针的地址空间一致性。

### 这两个函数都调用了 copy_user_generic()，该函数执行实际的复制操作：

```text
27  static __always_inline __must_check unsigned long
28  copy_user_generic(void *to, const void *from, unsigned len)
29  {
30          unsigned ret;
31
32           /*
```

<!-- page: 556 -->

```text
33           * If CPU has ERMS feature, use copy_user_enhanced_fast_string.
34           * Otherwise, if CPU has rep_good feature, use
copy_user_generic_string.
35           * Otherwise, use copy_user_generic_unrolled.
36            */
37          alternative_call_2(copy_user_generic_unrolled,
38                           copy_user_generic_string,
39                           X86_FEATURE_REP_GOOD,
40                           copy_user_enhanced_fast_string,
41                           X86_FEATURE_ERMS,
42                           ASM_OUTPUT2("=a" (ret), "=D" (to), "=S" (from),
43                                       "=d" (len)),
44                           "1" (to), "2" (from), "3" (len)
45                           : "memory", "rcx", "r8", "r9", "r10", "r11");
46          return ret;
47  }
Listing 8-7: arch/x86/include/asm/uaccess_64.h: copy_user_generic()
```

这个 x86-64 特定的例程根据可用的 CPU 特性调用不同的汇编例程来执行实际的复制。为了简洁起见，我们只检查其中一个，即 copy_user_enhanced_fast_string()：

```text
149  /*
150   * Some CPUs are adding enhanced REP MOVSB/STOSB instructions.
151   * It's recommended to use enhanced REP MOVSB/STOSB if it's enabled.
152   *
153   * Input:
154   * rdi destination
155   * rsi source
156   * rdx count
157   *
158   * Output:
159   * eax uncopied bytes or 0 if successful.
160   */
161  SYM_FUNC_START(copy_user_enhanced_fast_string)
162           ASM_STAC
163          /* CPUs without FSRM should avoid rep movsb for short copies */
164          ALTERNATIVE "cmpl $64, %edx; jb copy_user_short_string", "",
X86_FEATURE_FSRM
165          movl %edx,%ecx
166  1:      rep movsb
167          xorl %eax,%eax
168           ASM_CLAC
169           RET
170
171  12:     movl %ecx,%edx          /* ecx is zerorest also */
172          jmp .Lcopy_user_handle_tail
173
```

<!-- page: 557 -->

```text
174          _ASM_EXTABLE_CPY(1b, 12b)
175  SYM_FUNC_END(copy_user_enhanced_fast_string)
Listing 8-8: arch/x86/lib/copy_user_64.S: copy_user_enhanced_fast_string()
```

关于此处实际复制是如何执行的描述不在讨论范围内，除了观察到我们直接操作提供的地址，没有进一步的抽象。这里需要注意的是汇编宏 _ASM_EXTABLE_CPY() 的调用。这在编译时用于指定异常表应包含标签 1 处指令的地址（执行实际复制的那条指令），并且如果在执行该指令时发生未处理的缺页异常，则在标签 12 处恢复执行。这是在 _ASM_EXTABLE_TYPE() 中完成的：

```text
135  # define _ASM_EXTABLE_TYPE(from, to, type)                      \
136          .pushsection "__ex_table","a" ;                         \
137          .balign 4 ;                                             \
138          .long (from) - . ;                                      \
139          .long (to) - . ;                                        \
140          .long type ;                                            \
141          .popsection
Listing 8-9: arch/x86/include/asm/asm.h: _ASM_EXTABLE_TYPE()
```

这设置了一个类型为 struct exception_table_entry 的异常表条目，存储允许的异常地址（此处表示为 from）和修复地址（此处表示为 to），相对于异常表条目以节省空间。

如果在正在读取/写入的内存范围内发生缺页异常并成功处理，则操作继续，就像在用户态中执行一样。然而，如果访问了无效地址或缺页异常时发生其他错误，则会收到特殊处理。

在 x86-64 架构中，确定内核模式下的无效缺页异常是否可以处理，或者是否应该导致内核 oops（从而可能导致系统挂起）的函数是 kernelmode_fixup_or_oops()。剔除无关细节后：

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
...
750                  return;
751           }
...
```

<!-- page: 558 -->

```text
760          page_fault_oops(regs, error_code, address);
761  }
Listing 8-10: arch/x86/mm/fault.c: kernelmode_fixup_or_oops()
```

这调用了 fixup_exception() 来检查故障地址是否被异常表引用（如果是，则执行修复）。如果没有，则调用 page_fault_oops()。

### 检查此函数：

```text
205  int fixup_exception(struct pt_regs *regs, int trapnr, unsigned long error_code
```

，

```text
206                      unsigned long fault_addr)
207  {
208          const struct exception_table_entry *e;
209          int type, reg, imm;
...
225          e = search_exception_tables(regs->ip);
226          if (!e)
227                  return 0;
228
229          type = FIELD_GET(EX_DATA_TYPE_MASK, e->data);
230          reg  = FIELD_GET(EX_DATA_REG_MASK,  e->data);
231          imm  = FIELD_GET(EX_DATA_IMM_MASK,  e->data);
232
233          switch (type) {
...
242          case EX_TYPE_COPY:
243                  return ex_handler_copy(e, regs, trapnr);
...
275           }
276          BUG();
277  }
Listing 8-11: arch/x86/mm/extable.c: fixup_exception()
```

这里的关键函数是 search_exception_tables()，它在内核、模块和 BPF 异常表中搜索出错地址。对于 uaccess 而言，关键的是由 search_kernel_exception_table() 搜索的内核表。这会调用 search_extable() 来执行主要工作。

### 这会对异常表中的地址执行二分查找，并使用 ex_to_insn() 从存储的相对地址中获取出错指令：

```text
18  static inline unsigned long ex_to_insn(const struct exception_table_entry *x)
19  {
20          return (unsigned long)&x->insn + x->insn;
21  }
```

<!-- page: 559 -->

```text
Listing 8-12: lib/extable.c: ex_to_insn()
```

它从异常表项的位置偏移，以获得正确的地址，从而与出错地址进行比较。

一旦找到表项，就会调用 ex_handler_copy() 来执行修复。这进而调用 ex_handler_fault()，后者调用 ex_handler_default()，该函数使用 ex_fixup_addr() 来修复出错的指令指针：

```text
26  static inline unsigned long
27  ex_fixup_addr(const struct exception_table_entry *x)
28  {
29          return (unsigned long)&x->fixup + x->fixup;
30  }
Listing 8-13: arch/x86/mm/extable.c: ex_fixup_addr()
```

这再次使用相对偏移量将指令指针指向指定的修复地址，从而允许清除缺页异常。这将导致返回非零值，因为并非所有字节都被复制，因此调用者可以推断出发生了错误。

当在内核和用户空间之间复制内存，但源/目标用户态缓冲区拥有内核虚拟地址时，会使用 copy_from_user_page() 和 copy_to_user_page() 函数。

这些函数执行仔细的缓存操作，以确保在通过直接映射访问内存可能导致用户态不一致的体系结构上，相应的缓存行被无效化。这不适用于 x86-64。

### 8.1.2 获取用户页 (GUP)

获取用户页 (GUP) 接口由一组函数组成，用于从内核遍历用户态映射，并且在大多数情况下，固定其底层页簇（增加其引用计数，使其无法被释放）。其中大多数都导出供驱动程序使用。

在固定内存时，GUP 函数会获取与指定用户内存范围相关联的 struct page 对象列表（在某些情况下，可选地获取 struct vm_area_struct 对象列表）。

请注意，我们排除了对大页的讨论（将所有此类讨论推迟到专门章节），以及非常具体的功能，如 DAX。

GUP 可用于固定页面以外的操作，例如引入页面、将它们标记为脏页或对它们执行各种检查。这些通常由特定的辅助函数导出，我们将在第 8.1.9 节中简要检查。

GUP 对输入内存范围的处理是通过 GUP 标志确定的，我们将很快检查每个标志。首先，让我们看一下核心 GUP API 和支持函数：

<!-- page: 560 -->

表 8-1: 核心 GUP 函数

```text
Sets
FOLL_GET?
Sets
FOLL_PIN?∗
Sets
FOLL_TOUCH?
```

GUP 函数 必须持有 mmap_lock？

必须输出页？

可以输出 vmas？

```text
get_user_pages()                 •             If pages set                 •             If FOLL_GET   •
pin_user_pages()              •                      •                      •          •
get_user_pages_unlocked()                     If pages set                 •             If FOLL_GET
pin_user_pages_unlocked()                             •                      •
get_user_pages_fast()                       •
get_user_pages_fast_only()                  •
pin_user_pages_fast()                                •                      •
pin_user_pages_fast_only()                            •                      •
get_user_pages_remote()          •             If pages set                 •             If FOLL_GET   •
pin_user_pages_remote()        •                      •          •          •          •
```

∗并允许使用 FOLL_LONGTERM。我们将很快介绍 FOLL_GET、FOLL_PIN 和 FOLL_LONGTERM 的含义。只有 _remote() 变体允许访问除当前运行进程之外的进程的 mm_struct，并且只有某些函数，特别是那些需要持有 mmap_lock 读信号量的函数，会返回 VMA 数组。

这些核心函数共享大部分参数，某些函数还有额外的特定参数。检查它们全部：

- start – （所有函数） – 初始的对齐到页的虚拟地址。

- nr_pages – （所有函数） – 要处理的基础页数量。

- gup_flags – （所有函数） – 修改内存遍历方式、要执行的操作以及其他修饰符的 GUP 标志。

- pages – （所有函数） – 指向可选的 struct page 对象输出数组的指针，用于放置与映射页相关的这些对象（必须至少有 nr_pages 个条目）。所有使用 FOLL_GET 或 FOLL_PIN 的函数都应指定这些，以便稍后能够解除固定。然而，这并未对 get_user_pages_fast() 或 get_user_pages_fast_only() 强制执行。

- vmas – get_user_pages[_remote](), pin_user_pages[_remote]() – 指向可选的 struct vm_area_struct 对象输出数组的指针（必须至少有 nr_pages 个条目）。支持此功能的 GUP 函数要求调用者持有 struct mm_struct->mmap_lock 读信号量，并且一旦释放该信号量，这些 VMA 将立即失效。因此，_remote 变体如果要求返回 VMA，则不得指定 locked 参数（参见下面对该参数的描述）。

- mm – get_user_pages_remote(), pin_user_pages_remote() – 一个 struct mm_struct 类型的对象，指定在其中执行 GUP 操作的进程地址空间。

```text
• locked – get_user_pages_remote(), pin_user_pages_remote() – A pointer
to an optional output boolean indicating whether the mmap_lock read
```

![Vector illustrations or tables on PDF page 560](../images/page-0560-vector-snapshot.png)

<!-- page: 561 -->

信号量是否因 VM_FAULT_RETRY 而被释放。如果指定了此参数，则不能使用 vmas 参数，因为一旦释放锁，VMA 就不再有效。

所有函数都返回已应用操作的基础页数量，或者如果出现问题则返回负错误代码。

### 8.1.3 固定页簇 (Pinning Folios)

固定用户态 内存的页簇 仅仅意味着增加底层页簇的引用计数，以便在页簇被解除固定 (unpinned) 之前不会被释放。这可以应用于匿名内存和文件后备内存。

如果页簇被固定，则不保证在返回时用户态映射仍然存在，或者从用户态的角度来看是否以任何方式有意义。因此，我们能给出的最强保证是这些页簇在某个时间点上是有效的。有关此背景的更多信息，请参阅固定用户页 (pin user pages) 文档。

固定页簇有两种方式 – FOLL_GET，只能通过 get_*() 系列函数执行，以及 FOLL_PIN，仅通过 pin_*() 函数（且无条件地）执行。这两种操作都要求指定 pages 输出参数以返回 struct page。

前者简单地增加底层页簇的引用计数，以确保其不被释放，并期望用户调用 folio_put() 或 put_page() 来减少引用计数。后者使用一种称为 GUP 固定 (GUP pinning) 的不同固定机制（下文描述）来达到相同的目的，并且必须通过 unpin_user_page()、unpin_user_pages()、unpin_user_pages_dirty_lock() 或 unpin_user_page_range_dirty_lock() 来解除固定。

在决定使用哪个接口时，标准如下*：

- 当用户内存访问是短期的，即所有操作都在持有 mmap_lock 的情况下固定执行（或不执行固定）时，使用 get_*_user_pages*()。要么操作数据（例如 __access_remote_vm()），要么仅操作 struct page/struct folio 或 struct vm_area_struct (VMA) 元数据。请注意，一旦释放锁，此内存将受到内存回收、迁移 (migration) 的影响，并在 fork 时成为写时复制 (copy-on-write, CoW) 映射。

- 当内存需要固定比持有 mmap_lock 更长的时间时，使用 pin_*_user_pages*()。内存可以短暂保留，在此期间发生操作（例如 DMA 回写），或者长期保留，此时应指定 FOLL_LONGTERM 标志以防止内存碎片化（这会导致内存迁移到不可移动的页块，下文将详细介绍）。在这两种情况下，内存不能被回收，也不能在 fork 时成为 CoW 映射，并且任何现有的 CoW 映射即使只读也会立即解除共享。

*. 有关此内容的更多详细信息，请参阅固定用户页文档

<!-- page: 562 -->

pin_*() 函数的主要用户是利用用户态内存进行 DMA 操作的 DMA* 例程，但最终触及页簇数据的其他用户，如直接 I/O，也使用它。

THis 检查允许内核的其他部分确定这些页簇是否可能用于 DMA 或以其他方式被操纵数据。这通过 folio_maybe_dma_pinned() 和 page_maybe_dma_pinned() 进行检查。执行此检查的位置如下：

内存回收 – 在 shrink_page_list() 中跳过标记为此方式的页簇的内存回收。

```text
shrink_page_list().
```

procfs – /proc/$pid/clear_refs 逻辑，当用于清除 soft-dirty 位时，在 clear_soft_dirty() 调用的 pte_is_pinned() 中使用此检查。这导致 GUP 固定的页簇在此操作中被跳过（也基于其他标准）。

反向映射，清除匿名独占 – 用于函数 page_try_share_anon_rmap()，该函数用于在页簇可能即将被共享时剥离匿名独占页簇标志。如果页簇是 GUP 固定的，则不执行此操作。

Fork，避免 GUP 固定时的 CoW – 函数 page_needs_cow_for_dma() 被 page_try_dup_anon_rmap() 使用。如果页簇是 GUP 固定的，则返回错误代码。这最显著地用于最终通过 copy_page_range()（由 dup_mmap() 调用）调用的 fork 逻辑，以强制复制。此外，大页逻辑也以类似方式使用它。

当使用 FOLL_PIN 时，struct mm_struct 标志 MMF_HAS_PINNED 在 mm_set_has_pinned_flag() 中为 mm_struct 的生命周期设置，并用作上述 page_needs_cow_for_dma() 的早期退出条件，以提高效率。

GUP 固定页簇的固定和解除固定由 /proc/vmstat 中的 nr_foll_pin_acquired 和 nr_foll_pin_released 统计信息跟踪。

非复合页簇的实际固定由 try_grab_page() 或 try_grab_folio() 执行。在每种情况下，FOLL_GET 导致每个固定的页簇的引用计数增加一，而 FOLL_PIN 则改为每个固定的页簇增加 GUP_PIN_COUNTING_BIAS。解除 FOLL_PIN 页簇的固定最终调用 gup_put_folio()，执行相反的操作。

在这种情况下，对于 FOLL_PIN，引用计数的增加/减少乘以 GUP_PIN_COUNTING_BIAS，指定为 210，因为该值在调试时易于“目测”，并且不太可能扭曲现有的引用计数，因此可以轻松确定。

然而，对于复合页簇，我们在第二个子页中有足够的空间来存储精确的 GUP 固定计数 (GUP-pin count)，即 compound_pincount，通过 compound_pincount_ptr() 或 folio_pincount_ptr() 访问。你可以在 folio_maybe_dma_pinned() 中看到其实际效果：

*. DMA 指直接内存访问 (Direct Memory Access) – 指设备直接读取或写入内存的能力，而不是由 CPU 中介内存访问。

<!-- page: 563 -->

```text
1473 /**
1474   * folio_maybe_dma_pinned - Report if a folio may be pinned for DMA.
1475   * @folio: The folio.
1476   *
1477   * This function checks if a folio has been pinned via a call to
1478   * a function in the pin_user_pages() family.
1479   *
1480   * For small folios, the return value is partially fuzzy: false is not fuzzy,
1481   * because it means "definitely not pinned for DMA", but true means "probably
1482   * pinned for DMA, but possibly a false positive due to having at least
1483   * GUP_PIN_COUNTING_BIAS worth of normal folio references".
1484   *
1485   * False positives are OK, because: a) it's unlikely for a folio to
1486   * get that many refcounts, and b) all the callers of this routine are
1487   * expected to be able to deal gracefully with a false positive.
1488   *
1489   * For large folios, the result will be exactly correct. That's because
1490   * we have more tracking data available: the compound_pincount is used
1491   * instead of the GUP_PIN_COUNTING_BIAS scheme.
1492   *
1493   * For more information, please see Documentation/core-api/pin_user_pages.rst.
1494   *
1495   * Return: True, if it is likely that the page has been "dma-pinned".
1496   * False, if the page is definitely not dma-pinned.
1497   */
1498 static inline bool folio_maybe_dma_pinned(struct folio *folio)
1499 {
1500          if (folio_test_large(folio))
1501                  return atomic_read(folio_pincount_ptr(folio)) > 0;
1502
1503           /*
1504           * folio_ref_count() is signed. If that refcount overflows, then
1505           * folio_ref_count() returns a negative value, and callers will avoid
1506           * further incrementing the refcount.
1507            *
1508           * Here, for that overflow case, use the sign bit to count a little
1509           * bit higher via unsigned math, and thus still get an accurate result
.
1510            */
1511          return ((unsigned int)folio_ref_count(folio)) >=
1512                  GUP_PIN_COUNTING_BIAS;
1513 }
Listing 8-14: include/linux/mm.h: folio_maybe_dma_pinned()
```

### 注意对引用计数溢出的谨慎处理。

<!-- page: 564 -->

与 FOLL_PIN 密切相关（且需要设置 FOLL_PIN 才可用）的一个标志是 FOLL_LONGTERM。这是一个提示，表明该映射是长期的，并且其数据很可能在使用期间被操作。

当使用 FOLL_LONGTERM 时，每个页簇都会被检查以确定其是否可长期固定（即不在 ZONE_MOVABLE 中，或者长期不可用），通过 is_longterm_pinnable_page() 进行检查，如果不可长期固定则解除固定。此检查在快速路径中通过 try_grab_folio() 进行，否则通过 check_and_migrate_movable_pages() 进行。

这还会调用一些额外的检查（例如，禁止对标记为 DAX 的虚拟内存区域（VMA）使用此模式，即直接访问，绕过页缓存，这是一个超出本书范围的话题），以考虑 GUP 固定内存的预期用途。

### 8.1.4 跟随标志

我们实际如何处理这些映射由 gup_flags 字段决定，通过以 FOLL_ 为前缀的“跟随”标志确定，这些标志在 include/linux/mm.h 头文件中声明。逐一检查如下：

- FOLL_GET – 两个核心固定标志之一，有关描述请参见上文关于固定（pinning）的章节。

- FOLL_PIN – 两个核心固定标志之一，有关描述请参见上文关于固定（pinning）的章节。

- FOLL_LONGTERM – 提示被 GUP 固定的页簇将具有较长的生命周期，有关描述请参见上文关于固定的章节。

```text
• FOLL_TOUCH – This sets the PG_accessed folio flag in follow_page_pte()
and follow_pfn_pte() via pte_mkyoung(), and if FOLL_WRITE is set, also
marks it dirty (see description of this flag below). It is implic-
itly set in get_user_pages(), __get_user_pages_remote() (therefore
also in get_user_pages_remote() and pin_user_pages_remote()), and
get_user_pages_unlocked().
```

- FOLL_HWPOISON – 遍历内存范围，如果在缺页调入时发现内存被硬件标记为中毒（即被硬件标记为不可用），则在 vm_fault_to_errno() 中显式返回 -EHWPOISON 错误，而不是 -EFAULT 错误。仅由 KVM 虚拟化逻辑使用。

- FOLL_DUMP – 顾名思义，用于 get_dump_page() 中的核心转储（core dump）功能，尽管也在其他地方使用。此标志检查不可用的页簇最终是否会导致对零页的引用，并防止它们被缺页调入。这在 no_page_table() 和 follow_page_pte() 中进行检查。

- FOLL_FORCE – 覆盖 VMA 标志 VM_READ 和 VM_WRITE，并允许访问任何 VMA。在 can_follow_write_pte() 和 check_vma_flags() 中进行检查。这是一个非常强大且危险的标志，应谨慎且少量使用。通常由 ptrace 用于访问否则无法访问的内存。

<!-- page: 565 -->

- FOLL_NOWAIT – 表示不应释放 mmap_lock，并且在重试缺页异常时不应等待。这映射到 FAULT_FLAG_RETRY_NOWAIT 标志。如果指定了此标志，则还隐含 FAULT_FLAG_ALLOW_RETRY。此标志在 faultin_page() 中进行检查。有关此标志如何影响缺页异常的详细信息，请参见第 6 章。

- FOLL_NOFAULT – 表示不应缺页调入内存，如果需要缺页，则应返回 -EFAULT 错误。在 faultin_page() 中进行检查。

- FOLL_MIGRATION – 如果页表映射无效，则调用迁移逻辑，而不是立即尝试缺页调入页簇（或者，如果指定了 FOLL_NOFAULT，则返回错误），而是尝试等待迁移页簇被填充。这由内核同页合并（Kernel Samepage Merging, KSM）功能使用（超出本书范围）。

- FOLL_REMOTE – 表示 GUP 操作应在远程 mm_struct 上执行。由 get_user_pages_remote() 和 pin_user_pages_remote() 设置。当设置此标志时，check_vma_flags() 调用的架构特定访问检查启用了远程访问，并且任何缺页异常都在设置 FAULT_FLAG_REMOTE 的情况下调用。

- FOLL_ANON – 强制要求被固定的内容仅由匿名页簇组成。这在 check_vma_flags() 中进行检查，如果 VMA 不是匿名的（通过 vma_is_anonymous() 检查），则返回 -EFAULT 错误。

- FOLL_SPLIT_PMD – 作为大页功能的一部分，导致 PMD 级别的大页被拆分为基本页。这由 make_device_exclusive_range() 使用，并从 follow_pmd_mask() 调用 split_huge_pmd()。为了保持简洁，我们故意不在此处涵盖 GUP 中包含的大页逻辑，有关页拆分的更多详细信息，请参见大页支持章节。

- FOLL_WRITE – 检查以确保内存范围可写（除非 FOLL_FORCE 覆盖此行为，在这种情况下我们无论如何都会继续），并缺页调入。如果还指定了 FOLL_TOUCH，则设置页表脏标志（在 follow_page_pte() 或 follow_pfn_pte() 中）。

- FOLL_NUMA – 如果页映射表明正在对映射的内存执行 NUMA 平衡，则将其视为未映射，以触发缺页异常（有关 NUMA 平衡的更多信息，请参见 NUMA 章节）。在 follow_page_pte() 和 follow_pmd_mask() 中进行检查。在 __get_user_pages() 中，除了指定 FOLL_FORCE 的情况外，所有情况都会设置此标志。

- FOLL_TRIED – 映射到缺页标志 FAULT_FLAG_TRIED，当缺页调入页面时 mmap_lock 已释放（表明出现了 VM_FAULT_RETRY 或 VM_FAULT_COMPLETED 缺页）时设置，并且将在 __get_user_pages_locked() 中重试缺页调入。

- FOLL_FAST_ONLY – 由函数 get_user_pages_fast_only() 和 pin_user_pages_fast_only() 设置。这防止这些函数在需要缺页异常时回退到非快速版本。

<!-- page: 566 -->

```text
pin_user_pages_fast_only()
get_user_pages_fast_only()
pin_user_pages_fast()
get_user_pages_fast()
pin_user_pages()            get_user_pages()              internal_get_user_pages_fast()
Slow path, no FOLL_FAST_ONLY
check_and_migrate_movable_pages()
__gup_longterm_locked()
__gup_longterm_unlocked()
__get_user_pages_remote()
__get_user_pages_locked()
get_user_pages_unlocked()
get_user_pages_remote()
__get_user_pages()
pin_user_pages_unlocked()
pin_user_pages_remote()
follow_page_mask()
lockless_pages_from_mm()
faultin_page()
gup_pgd_range()
follow_p4d_mask()
gup_p4d_range()
handle_mm_fault()
follow_pud_mask()
gup_pud_range()
follow_pmd_mask()
```

### 缺页时引入页...

```text
follow_page_pte()
gup_pmd_range()
If FOLL_GET/PIN
try_grab_page()
gup_pte_range()
try_grab_folio()
```

# 图 8-1：GUP 函数

# 请注意：-

# - 表示非静态 GUP 函数。

# - 表示关键函数。

### 8.1.5 GUP 函数

我们将逐一检查图 8-1 中的所有代码路径，以了解获取用户页（Get User Pages）功能逻辑的实际运作方式。

所有 GUP 函数都经过两条关键代码路径——对于 _fast() 函数，通过 lockless_pages_from_mm()；对于非 fast 函数，通过 __get_user_pages_locked()。首先，让我们检查非 fast GUP 函数：-

```text
2229 /**
```

![Vector illustrations or tables on PDF page 566](../images/page-0566-vector-snapshot.png)

<!-- page: 567 -->

```text
2230   * get_user_pages() - pin user pages in memory
2231   * @start:      starting user address
2232   * @nr_pages:   number of pages from start to pin
2233   * @gup_flags:  flags modifying lookup behaviour
2234   * @pages:      array that receives pointers to the pages pinned.
2235   *              Should be at least nr_pages long. Or NULL, if caller
2236   *              only intends to ensure the pages are faulted in.
2237   * @vmas:       array of pointers to vmas corresponding to each page.
2238   *              Or NULL if the caller does not require them.
2239   *
2240   * This is the same as get_user_pages_remote(), just with a less-flexible
2241   * calling convention where we assume that the mm being operated on belongs to
2242   * the current task, and doesn't allow passing of a locked parameter.  We also
2243   * obviously don't pass FOLL_REMOTE in here.
2244   */
2245 long get_user_pages(unsigned long start, unsigned long nr_pages,
2246                  unsigned int gup_flags, struct page **pages,
2247                  struct vm_area_struct **vmas)
2248 {
2249          if (!is_valid_gup_flags(gup_flags))
2250                  return -EINVAL;
2251
2252          return __gup_longterm_locked(current->mm, start, nr_pages,
2253                                       pages, vmas, gup_flags | FOLL_TOUCH);
2254 }
Listing 8-15: mm/gup.c: get_user_pages()
```

这要求在进入时持有 mmap_lock 读信号量。它在调用 __gup_longterm_locked() 执行繁重工作之前，检查 get_*() 核心函数的标志，并设置 FOLL_TOUCH。检查 is_valid_gup_flags() 检查函数：-

```text
2089 static bool is_valid_gup_flags(unsigned int gup_flags)
2090 {
2091           /*
2092           * FOLL_PIN must only be set internally by the pin_user_pages*() APIs,
2093           * never directly by the caller, so enforce that with an assertion:
2094            */
2095          if (WARN_ON_ONCE(gup_flags & FOLL_PIN))
2096                  return false;
2097           /*
2098           * FOLL_PIN is a prerequisite to FOLL_LONGTERM. Another way of saying
2099           * that is, FOLL_LONGTERM is a specific case, more restrictive case of
2100           * FOLL_PIN.
2101            */
2102          if (WARN_ON_ONCE(gup_flags & FOLL_LONGTERM))
2103                  return false;
2104
```

<!-- page: 568 -->

```text
2105          return true;
2106 }
Listing 8-16: mm/gup.c: is_valid_gup_flags()
```

### 这强制规定了 FOLL_PIN 和 FOLL_LONGTERM 标志只能由 pin_*() 函数设置。

### 检查 pin 变体，pin_user_pages()：-

```text
3204 /**
3205   * pin_user_pages() - pin user pages in memory for use by other devices
3206   *
3207   * @start:      starting user address
3208   * @nr_pages:   number of pages from start to pin
3209   * @gup_flags:  flags modifying lookup behaviour
3210   * @pages:      array that receives pointers to the pages pinned.
3211   *              Should be at least nr_pages long.
3212   * @vmas:       array of pointers to vmas corresponding to each page.
3213   *              Or NULL if the caller does not require them.
3214   *
3215   * Nearly the same as get_user_pages(), except that FOLL_TOUCH is not set, and
3216   * FOLL_PIN is set.
3217   *
3218   * FOLL_PIN means that the pages must be released via unpin_user_page().
Please
3219   * see Documentation/core-api/pin_user_pages.rst for details.
3220   */
3221 long pin_user_pages(unsigned long start, unsigned long nr_pages,
3222                      unsigned int gup_flags, struct page **pages,
3223                      struct vm_area_struct **vmas)
3224 {
3225          /* FOLL_GET and FOLL_PIN are mutually exclusive. */
3226          if (WARN_ON_ONCE(gup_flags & FOLL_GET))
3227                  return -EINVAL;
3228
3229          if (WARN_ON_ONCE(!pages))
3230                  return -EINVAL;
3231
3232          gup_flags |= FOLL_PIN;
3233          return __gup_longterm_locked(current->mm, start, nr_pages,
3234                                       pages, vmas, gup_flags);
3235 }
Listing 8-17: mm/gup.c: pin_user_pages()
```

这执行了一项检查，以确保未设置 FOLL_GET，在设置 FOLL_PIN 后，再次调用共享函数 __gup_longterm_locked() 执行繁重工作。

### 检查远程变体，get_user_pages_remote():-

<!-- page: 569 -->

```text
2138 /**
2139   * get_user_pages_remote() - pin user pages in memory
2140   * @mm:         mm_struct of target mm
2141   * @start:      starting user address
2142   * @nr_pages:   number of pages from start to pin
2143   * @gup_flags:  flags modifying lookup behaviour
2144   * @pages:      array that receives pointers to the pages pinned.
2145   *              Should be at least nr_pages long. Or NULL, if caller
2146   *              only intends to ensure the pages are faulted in.
2147   * @vmas:       array of pointers to vmas corresponding to each page.
2148   *              Or NULL if the caller does not require them.
2149   * @locked:     pointer to lock flag indicating whether lock is held and
2150   *              subsequently whether VM_FAULT_RETRY functionality can be
2151   *              utilised. Lock must initially be held.
2152   *
2153   * Returns either number of pages pinned (which may be less than the
2154   * number requested), or an error. Details about the return value:
2155   *
2156   * -- If nr_pages is 0, returns 0.
2157   * -- If nr_pages is >0, but no pages were pinned, returns -errno.
2158   * -- If nr_pages is >0, and some pages were pinned, returns the number of
2159   *    pages pinned. Again, this may be less than nr_pages.
2160   *
2161   * The caller is responsible for releasing returned @pages, via put_page().
2162   *
2163   * @vmas are valid only as long as mmap_lock is held.
2164   *
2165   * Must be called with mmap_lock held for read or write.
2166   *
2167   * get_user_pages_remote walks a process's page tables and takes a reference
2168   * to each struct page that each user address corresponds to at a given
2169   * instant. That is, it takes the page that would be accessed if a user
2170   * thread accesses the given user virtual address at that instant.
2171   *
2172   * This does not guarantee that the page exists in the user mappings when
2173   * get_user_pages_remote returns, and there may even be a completely different
2174   * page there in some cases (eg. if mmapped pagecache has been invalidated
2175   * and subsequently re faulted). However it does guarantee that the page
2176   * won't be freed completely. And mostly callers simply care that the page
2177   * contains data that was valid *at some point in time*. Typically, an IO
2178   * or similar operation cannot guarantee anything stronger anyway because
2179   * locks can't be held over the syscall boundary.
2180   *
2181   * If gup_flags & FOLL_WRITE == 0, the page must not be written to. If the
page
2182   * is written to, set_page_dirty (or set_page_dirty_lock, as appropriate) must
2183   * be called after the page is finished with, and before put_page is called.
```

<!-- page: 570 -->

```text
2184   *
2185   * get_user_pages_remote is typically used for fewer-copy IO operations,
2186   * to get a handle on the memory by some means other than accesses
2187   * via the user virtual addresses. The pages may be submitted for
2188   * DMA to devices or accessed via their kernel linear mapping (via the
2189   * kmap APIs). Care should be taken to use the correct cache flushing APIs.
2190   *
2191   * See also get_user_pages_fast, for performance critical applications.
2192   *
2193   * get_user_pages_remote should be phased out in favor of
2194   * get_user_pages_locked|unlocked or get_user_pages_fast. Nothing
2195   * should use get_user_pages_remote because it cannot pass
2196   * FAULT_FLAG_ALLOW_RETRY to handle_mm_fault.
2197   */
2198 long get_user_pages_remote(struct mm_struct *mm,
2199                  unsigned long start, unsigned long nr_pages,
2200                  unsigned int gup_flags, struct page **pages,
2201                  struct vm_area_struct **vmas, int *locked)
2202 {
2203          if (!is_valid_gup_flags(gup_flags))
2204                  return -EINVAL;
2205
2206          return __get_user_pages_remote(mm, start, nr_pages, gup_flags,
2207                                         pages, vmas, locked);
2208 }
Listing 8-18: mm/gup.c: get_user_pages_remote()
```

这再次通过 is_valid_gup_flags() 检查标志对于 get_*() 系列 GUP 函数是否有效，然后调用共享的远程函数 __get_user_pages_remote()。

### 检查其固定（pin）等价物，pin_user_pages_remote():-

```text
3164 /**
3165   * pin_user_pages_remote() - pin pages of a remote process
3166   *
3167   * @mm:         mm_struct of target mm
3168   * @start:      starting user address
3169   * @nr_pages:   number of pages from start to pin
3170   * @gup_flags:  flags modifying lookup behaviour
3171   * @pages:      array that receives pointers to the pages pinned.
3172   *              Should be at least nr_pages long.
3173   * @vmas:       array of pointers to vmas corresponding to each page.
3174   *              Or NULL if the caller does not require them.
3175   * @locked:     pointer to lock flag indicating whether lock is held and
3176   *              subsequently whether VM_FAULT_RETRY functionality can be
3177   *              utilised. Lock must initially be held.
3178   *
```

<!-- page: 571 -->

```text
3179   * Nearly the same as get_user_pages_remote(), except that FOLL_PIN is set.
See
3180   * get_user_pages_remote() for documentation on the function arguments,
because
3181   * the arguments here are identical.
3182   *
3183   * FOLL_PIN means that the pages must be released via unpin_user_page().
Please
3184   * see Documentation/core-api/pin_user_pages.rst for details.
3185   */
3186 long pin_user_pages_remote(struct mm_struct *mm,
3187                             unsigned long start, unsigned long nr_pages,
3188                             unsigned int gup_flags, struct page **pages,
3189                             struct vm_area_struct **vmas, int *locked)
3190 {
3191          /* FOLL_GET and FOLL_PIN are mutually exclusive. */
3192          if (WARN_ON_ONCE(gup_flags & FOLL_GET))
3193                  return -EINVAL;
3194
3195          if (WARN_ON_ONCE(!pages))
3196                  return -EINVAL;
3197
3198          gup_flags |= FOLL_PIN;
3199          return __get_user_pages_remote(mm, start, nr_pages, gup_flags,
3200                                         pages, vmas, locked);
3201 }
Listing 8-19: mm/gup.c: pin_user_pages_remote()
```

这检查以确保无效的 FOLL_GET 未被设置，pages 已指定，然后设置 FOLL_PIN，再调用共享的远程函数 __get_user_pages_remote()。

### 让我们现在来检查它：

```text
2109 static long __get_user_pages_remote(struct mm_struct *mm,
2110                                      unsigned long start, unsigned long
nr_pages,
2111                                      unsigned int gup_flags, struct page **
pages,
2112                                      struct vm_area_struct **vmas, int *locked)
2113 {
2114           /*
2115           * Parts of FOLL_LONGTERM behavior are incompatible with
2116           * FAULT_FLAG_ALLOW_RETRY because of the FS DAX check requirement on
2117           * vmas. However, this only comes up if locked is set, and there are
2118           * callers that do request FOLL_LONGTERM, but do not set locked. So,
2119           * allow what we can.
2120            */
2121          if (gup_flags & FOLL_LONGTERM) {
```

<!-- page: 572 -->

```text
2122                  if (WARN_ON_ONCE(locked))
2123                          return -EINVAL;
2124                    /*
2125                   * This will check the vmas (even if our vmas arg is NULL)
2126                   * and return -ENOTSUPP if DAX isn't allowed in this case:
2127                     */
2128                  return __gup_longterm_locked(mm, start, nr_pages, pages,
2129                                               vmas, gup_flags | FOLL_TOUCH |
2130                                               FOLL_REMOTE);
2131           }
2132
2133          return __get_user_pages_locked(mm, start, nr_pages, pages, vmas,
2134                                             locked,
2135                                         gup_flags | FOLL_TOUCH | FOLL_REMOTE);
2136 }
Listing 8-20: mm/gup.c: __get_user_pages_remote()
```

如果设置了 FOLL_LONGTERM 标志，这将调用 __gup_longterm_locked()，否则它将调用 __get_user_pages_locked()，在这两种情况下，都会设置 FOLL_TOUCH 和 FOLL_REMOTE，以指示应该触摸页簇（folios），并且正在访问远程的 mm_struct。

### 由于此函数以及之前检查的其他函数都引用了 __gup_longterm_locked()，让我们现在来检查它（我们将很快检查 __get_user_pages_locked()）：

```text
2059 /*
2060   * __gup_longterm_locked() is a wrapper for __get_user_pages_locked which
2061   * allows us to process the FOLL_LONGTERM flag.
2062   */
2063 static long __gup_longterm_locked(struct mm_struct *mm,
2064                                    unsigned long start,
2065                                    unsigned long nr_pages,
2066                                    struct page **pages,
2067                                    struct vm_area_struct **vmas,
2068                                    unsigned int gup_flags)
2069 {
2070          unsigned int flags;
2071          long rc;
2072
2073          if (!(gup_flags & FOLL_LONGTERM))
2074                  return __get_user_pages_locked(mm, start, nr_pages, pages,
vmas,
2075                                                 NULL, gup_flags);
2076          flags = memalloc_pin_save();
2077          do {
2078                  rc = __get_user_pages_locked(mm, start, nr_pages, pages, vmas,
2079                                               NULL, gup_flags);
2080                  if (rc <= 0)
```

<!-- page: 573 -->

```text
2081                          break;
2082                  rc = check_and_migrate_movable_pages(rc, pages, gup_flags);
2083          } while (!rc);
2084          memalloc_pin_restore(flags);
2085
2086          return rc;
2087 }
Listing 8-21: mm/gup.c: __gup_longterm_locked()
```

请注意，所有对 __get_user_pages_locked() 的调用都将 NULL 作为 locked 参数传递，这意味着，如果页簇需要被调入（faulted in），它们不能通过释放 mmap_lock 来重试。

如果未设置 FOLL_LONGTERM 标志，我们简单地调用 __get_user_pages_locked()；否则，如果设置了此标志，我们首先调用 memalloc_pin_save() 以设置进程分配标志 PF_MEMALLOC_PIN。

current_gfp_context() 使用此标志来屏蔽该进程所有物理分配的 __GFP_MOVABLE 分配标志，这意味着被调入的页簇将来自非可移动内存的页块（page block）。在循环完成后，通过 memalloc_pin_restore() 再次清除此标志。

在每次循环迭代中，如果我们未能固定（pin）任何页簇（没有向前进展），或者出现错误，我们简单地以该结果退出。否则，我们调用函数 check_and_migrate_movable_pages()（省略了大页和设备一致性页的代码，因为超出了范围）：

```text
1929 /*
1930   * Check whether all pages are pinnable, if so return number of pages.  If
some
1931   * pages are not pinnable, migrate them, and unpin all pages. Return zero if
1932   * pages were migrated, or if some pages were not successfully isolated.
1933   * Return negative error if migration fails.
1934   */
1935 static long check_and_migrate_movable_pages(unsigned long nr_pages,
1936                                              struct page **pages,
1937                                              unsigned int gup_flags)
1938 {
1939          unsigned long isolation_error_count = 0, i;
1940          struct folio *prev_folio = NULL;
1941          LIST_HEAD(movable_page_list);
1942          bool drain_allow = true, coherent_pages = false;
1943          int ret = 0;
1944
1945          for (i = 0; i < nr_pages; i++) {
1946                  struct folio *folio = page_folio(pages[i]);
1947
1948                  if (folio == prev_folio)
1949                          continue;
1950                  prev_folio = folio;
...
```

<!-- page: 574 -->

```text
1982                  if (folio_is_longterm_pinnable(folio))
1983                          continue;
...
1994                  if (!folio_test_lru(folio) && drain_allow) {
1995                          lru_add_drain_all();
1996                          drain_allow = false;
1997                    }
1998
1999                  if (folio_isolate_lru(folio)) {
2000                            isolation_error_count++;
2001                          continue;
2002                    }
2003                  list_add_tail(&folio->lru, &movable_page_list);
2004                  node_stat_mod_folio(folio,
2005                                      NR_ISOLATED_ANON + folio_is_file_lru(folio
),
2006                                      folio_nr_pages(folio));
2007           }
2008
2009          if (!list_empty(&movable_page_list) || isolation_error_count ||
2010               coherent_pages)
2011                  goto unpin_pages;
2012
2013           /*
2014           * If list is empty, and no isolation errors, means that all pages are
2015           * in the correct zone.
2016            */
2017          return nr_pages;
Listing 8-22: mm/gup.c: check_and_migrate_movable_pages() get movable pages
```

这用于确定实际上有多少页簇是长期可固定的，如果有任何页簇不是，则在尝试迁移所有非可移动页簇之前，将它们全部解除固定（unpin）。

此函数有 3 种不同的可能返回值 – nr_pages，即传递给它的页簇数量（即 __get_user_pages_locked() 能够固定的数量），如果迁移成功则为 0，如果出现错误则为负数。

因此，如果我们成功迁移了页簇，我们将在循环的下一次迭代中尝试再次固定它们。

此函数的第一部分试图确定有多少页簇需要迁移，将它们存储在 movable_page_list 中，并执行以下步骤（仅检查不同的页簇）：

1. 通过函数 folio_is_longterm_pinnable() 检查页簇是否长期可固定。如果是，则检查下一个页簇。

2. 如果页簇是非 LRU 的，即处于等待 LRU 指定的页簇批次中，则触发 LRU 排水（drain）（参见第 11.7.12 节），但在迭代过程中仅触发一次，以限制此昂贵操作的频率。

<!-- page: 575 -->

3. 尝试通过 folio_isolate_lru()* 将页簇隔离（将其从所有现有的 LRU 列表中移除），如果隔离尝试失败（即自清空以来该页簇已变为非 LRU 状态），则 isolation_error_count 递增。

### 4. 将页簇追加到 movable_page_list 并更新统计信息。

如果在此过程中没有发现任何未通过 folio_is_longterm_pinnable() 测试的页簇，我们只需返回 nr_pages 以表明未采取任何操作。否则，我们继续执行解除固定（unpinning）操作。

```text
Examining folio_is_longterm_pinnable():-
1565 static inline bool folio_is_longterm_pinnable(struct folio *folio)
1566 {
1567          return is_longterm_pinnable_page(&folio->page);
1568 }
Listing 8-23: include/linux/mm.h: folio_is_longterm_pinnable()
```

### 这会调用 is_longterm_pinnable_page()（省略超出范围的 CMA 处理）：

```text
1539 static inline bool is_longterm_pinnable_page(struct page *page)
1540 {
...
1547          /* The zero page may always be pinned */
1548          if (is_zero_pfn(page_to_pfn(page)))
1549                  return true;
1550
1551          /* Coherent device memory must always allow eviction. */
1552          if (is_device_coherent_page(page))
1553                  return false;
1554
1555          /* Otherwise, non-movable zone pages can be pinned. */
1556          return !is_zone_movable_page(page);
1557 }
Listing 8-24: include/linux/mm.h: is_longterm_pinnable_page()
```

默认情况下，零页（zero page）是可固定的，因为其性质决定了它永远不会移动。设备一致性内存（超出本书范围）绝对不可固定。最后剩下的是 is_zone_movable_page()：

```text
811  static inline bool is_zone_movable_page(const struct page *page)
812  {
813          return page_zonenum(page) == ZONE_MOVABLE;
814  }
```

*. 有关 folio_isolate_lru() 的更多详细信息，请参阅内存回收章节，但大体上，该函数将页从其当前的 LRU 列表中取出，以便将其转移到另一个列表中。有关 LRU 概念的更多内容，请参阅第 11.2 节。

<!-- page: 576 -->

```text
Listing 8-25: include/linux/mmzone.h: is_zone_movable_page()
```

对于大多数被检查的页，是否需要迁移到不可移动的页块（page block）将由它们是否位于 ZONE_MOVABLE 中决定。

### 一旦在 movable_page_list 中建立了可移动页的列表，我们就继续尝试迁移它们：

```text
2019 unpin_pages:
2020           /*
2021           * pages[i] might be NULL if any device coherent pages were found.
2022            */
2023          for (i = 0; i < nr_pages; i++) {
2024                  if (!pages[i])
2025                          continue;
2026
2027                  if (gup_flags & FOLL_PIN)
2028                          unpin_user_page(pages[i]);
2029                    else
2030                          put_page(pages[i]);
2031           }
2032
2033          if (!list_empty(&movable_page_list)) {
2034                  struct migration_target_control mtc = {
2035                          .nid = NUMA_NO_NODE,
2036                          .gfp_mask = GFP_USER | __GFP_NOWARN,
2037                    };
2038
2039                  ret = migrate_pages(&movable_page_list, alloc_migration_target
,
2040                                      NULL, (unsigned long)&mtc, MIGRATE_SYNC,
2041                                      MR_LONGTERM_PIN, NULL);
2042                  if (ret > 0) /* number of pages not migrated */
2043                          ret = -ENOMEM;
2044           }
2045
2046          if (ret && !list_empty(&movable_page_list))
2047                  putback_movable_pages(&movable_page_list);
2048          return ret;
2049 }
Listing 8-26: mm/gup.c: check_and_migrate_movable_pages() unpin pages
```

这首先释放了在调用 __get_user_pages_locked() 时获取的每个页的引用计数，或者如果页已被 GUP 固定，则通过 unpin_user_page() 解除固定。我们即将迁移这些页，这要求它们必须处于未固定状态。

<!-- page: 577 -->

如果我们至少有一些页需要移动，然后调用 migrate_pages() 来执行此操作（有关此功能如何工作的详细信息，请参阅迁移章节）。最后，如果迁移过程中发生错误，我们通过 putback_movable_pages() 将页放回原处。

#### 8.1.5.1 未加锁的 GUP 函数 我们现在已经检查了 GUP 功能的关键非快速接口，然而有几个函数是在未持有 struct mm_struct->mmap_lock 的情况下进入的，其中第一个是 __gup_longterm_unlocked()，当快速路径无法使用时由 internal_get_user_pages_fast() 调用：

```text
2892 static int __gup_longterm_unlocked(unsigned long start, int nr_pages,
2893                                     unsigned int gup_flags, struct page **pages
)
2894 {
2895          int ret;
2896
2897           /*
2898           * FIXME: FOLL_LONGTERM does not work with
2899           * get_user_pages_unlocked() (see comments in that function)
2900            */
2901          if (gup_flags & FOLL_LONGTERM) {
2902                  mmap_read_lock(current->mm);
2903                  ret = __gup_longterm_locked(current->mm,
2904                                              start, nr_pages,
2905                                              pages, NULL, gup_flags);
2906                  mmap_read_unlock(current->mm);
2907          } else {
2908                  ret = get_user_pages_unlocked(start, nr_pages,
2909                                                pages, gup_flags);
2910           }
2911
2912          return ret;
2913 }
Listing 8-27: mm/gup.c: __gup_longterm_unlocked()
```

当设置 FOLL_LONGTERM 时（参见清单 8-21），这简单地调用 __gup_longterm_locked()，并使用新获取的 mmap_lock 信号量的读锁；否则，它调用更通用的导出函数 get_user_pages_unlocked()：

```text
2257 /*
2258   * get_user_pages_unlocked() is suitable to replace the form:
2259   *
2260   *      mmap_read_lock(mm);
2261   *      get_user_pages(mm, ..., pages, NULL);
```

<!-- page: 578 -->

```text
2262   *      mmap_read_unlock(mm);
2263   *
2264   *  with:
2265   *
2266   *      get_user_pages_unlocked(mm, ..., pages);
2267   *
2268   * It is functionally equivalent to get_user_pages_fast so
2269   * get_user_pages_fast should be used instead if specific gup_flags
2270   * (e.g. FOLL_FORCE) are not required.
2271   */
2272 long get_user_pages_unlocked(unsigned long start, unsigned long nr_pages,
2273                               struct page **pages, unsigned int gup_flags)
2274 {
2275          struct mm_struct *mm = current->mm;
2276          int locked = 1;
2277          long ret;
2278
2279           /*
2280           * FIXME: Current FOLL_LONGTERM behavior is incompatible with
2281           * FAULT_FLAG_ALLOW_RETRY because of the FS DAX check requirement on
2282           * vmas.  As there are no users of this flag in this call we simply
2283           * disallow this option for now.
2284            */
2285          if (WARN_ON_ONCE(gup_flags & FOLL_LONGTERM))
2286                  return -EINVAL;
2287
2288          mmap_read_lock(mm);
2289          ret = __get_user_pages_locked(mm, start, nr_pages, pages, NULL,
2290                                        &locked, gup_flags | FOLL_TOUCH);
2291          if (locked)
2292                  mmap_read_unlock(mm);
2293          return ret;
2294 }
Listing 8-28: mm/gup.c: get_user_pages_unlocked()
```

同样，在检查 FOLL_LONGTERM 未设置（因为这应该由 __gup_longterm_unlocked() 处理）之后，这将繁重的工作委托给 __get_user_pages_locked()。请注意，缺页异常处理可能导致 mmap_lock 被释放，因此对此进行了跟踪，我们仅在锁仍被持有时才尝试解锁（有关缺页异常的更多内容，请参阅第 6 节）。

最后，该函数的 GUP 固定（pinned）变体 pin_user_pages_unlocked() 与其加锁版本 pin_user_pages() 类似，它断言必须指定页，FOLL_GET 不能设置，并且在调用 get_user_pages_unlocked() 执行繁重工作之前，如果尚未指定 FOLL_PIN，则设置 FOLL_PIN：

```text
3238 /*
3239   * pin_user_pages_unlocked() is the FOLL_PIN variant of
3240   * get_user_pages_unlocked(). Behavior is the same, except that this one sets
```

<!-- page: 579 -->

```text
3241   * FOLL_PIN and rejects FOLL_GET.
3242   */
3243 long pin_user_pages_unlocked(unsigned long start, unsigned long nr_pages,
3244                               struct page **pages, unsigned int gup_flags)
3245 {
3246          /* FOLL_GET and FOLL_PIN are mutually exclusive. */
3247          if (WARN_ON_ONCE(gup_flags & FOLL_GET))
3248                  return -EINVAL;
3249
3250          if (WARN_ON_ONCE(!pages))
3251                  return -EINVAL;
3252
3253          gup_flags |= FOLL_PIN;
3254          return get_user_pages_unlocked(start, nr_pages, pages, gup_flags);
3255 }
Listing 8-29: mm/gup.c: pin_user_pages_unlocked()
```

#### 8.1.5.2 核心非快速 GUP 函数 所有非快速 GUP 函数最终都会调用 __get_user_pages_locked()。该函数的大部分代码用于处理故障重试逻辑，这发生在 lock 参数非 NULL 时。检查函数的开头部分，这是如果调用者不希望重试时的全部逻辑：

```text
1383 /*
1384   * Please note that this function, unlike __get_user_pages will not
1385   * return 0 for nr_pages > 0 without FOLL_NOWAIT
1386   */
1387 static __always_inline long __get_user_pages_locked(struct mm_struct *mm,
1388                                                  unsigned long start,
1389                                                  unsigned long nr_pages,
1390                                                  struct page **pages,
1391                                                  struct vm_area_struct **vmas,
1392                                                  int *locked,
1393                                                  unsigned int flags)
1394 {
1395          long ret, pages_done;
1396          bool lock_dropped;
1397
1398          if (locked) {
1399                  /* if VM_FAULT_RETRY can be returned, vmas become invalid */
1400                  BUG_ON(vmas);
1401                  /* check caller initialized locked */
1402                  BUG_ON(*locked != 1);
1403           }
1404
1405          if (flags & FOLL_PIN)
```

<!-- page: 580 -->

```text
1406                  mm_set_has_pinned_flag(&mm->flags);
1407
1408           /*
1409           * FOLL_PIN and FOLL_GET are mutually exclusive. Traditional behavior
1410           * is to set FOLL_GET if the caller wants pages[] filled in (but has
1411           * carelessly failed to specify FOLL_GET), so keep doing that, but
only
1412           * for FOLL_GET, not for the newer FOLL_PIN.
1413            *
1414           * FOLL_PIN always expects pages to be non-null, but no need to assert
1415           * that here, as any failures will be obvious enough.
1416            */
1417          if (pages && !(flags & FOLL_PIN))
1418                  flags |= FOLL_GET;
1419
1420          pages_done = 0;
1421          lock_dropped = false;
1422          for (;;) {
1423                  ret = __get_user_pages(mm, start, nr_pages, flags, pages,
1424                                         vmas, locked);
1425                  if (!locked)
1426                          /* VM_FAULT_RETRY couldn't trigger, bypass */
1427                          return ret;
Listing 8-30: mm/gup.c: __get_user_pages_locked() non-retry logic
```

我们执行一些健全性检查，如果指定了页但之前未设置此标志，则设置 FOLL_GET，然后在 __get_user_pages() 中执行繁重的工作。如果页将被固定，我们还会如前所述为 struct mm_struct 对象设置 MMF_HAS_PINNED 标志。

lock 参数决定了是否可以处理返回 VM_FAULT_RETRY 或 VM_FAULT_COMPLETED 的缺页异常机制。当向缺页异常处理程序指定 FAULT_FLAG_ALLOW_RETRY 标志时（有关缺页异常的更多信息，请参见第 6 章；有关此特定行为的更多信息，请参见页缓存章节），如果文件支持的页簇通常因回写而被锁定，则会返回这些值。

当设置此标志且无法获取页簇锁时，struct mm_struct->mmap_lock 锁会被释放，以便不必阻塞在回写操作上，从而无需等待锁释放即可向前推进，以减少对 mmap_lock 的争用。

只有能够处理锁被释放的函数才能执行此操作，具体来说是 __get_user_pages_remote() 和 get_user_pages_unlocked() 及其调用者——参见图 8-1 以查看这些函数，其他函数仅将 NULL 作为 lock 参数传递，因此在这种情况下会跳过此逻辑。

检查函数的其余部分（为清晰起见重新列出循环的开头），它处理这种情况：

```text
1422          for (;;) {
1423                  ret = __get_user_pages(mm, start, nr_pages, flags, pages,
```

<!-- page: 581 -->

```text
1424                                         vmas, locked);
...
1429                  /* VM_FAULT_RETRY or VM_FAULT_COMPLETED cannot return errors
*/
1430                  if (!*locked) {
1431                          BUG_ON(ret < 0);
1432                          BUG_ON(ret >= nr_pages);
1433                    }
1434
1435                  if (ret > 0) {
1436                          nr_pages -= ret;
1437                          pages_done += ret;
1438                          if (!nr_pages)
1439                                  break;
1440                    }
1441                  if (*locked) {
1442                            /*
1443                           * VM_FAULT_RETRY didn't trigger or it was a
1444                           * FOLL_NOWAIT.
1445                              */
1446                          if (!pages_done)
1447                                  pages_done = ret;
1448                          break;
1449                    }
1450                    /*
1451                   * VM_FAULT_RETRY triggered, so seek to the faulting offset.
1452                   * For the prefault case (!pages) we only update counts.
1453                     */
1454                  if (likely(pages))
1455                          pages += ret;
1456                  start += ret << PAGE_SHIFT;
1457                  lock_dropped = true;
1458
1459 retry:
1460                    /*
1461                   * Repeat on the address that fired VM_FAULT_RETRY
1462                   * with both FAULT_FLAG_ALLOW_RETRY and
1463                   * FAULT_FLAG_TRIED.  Note that GUP can be interrupted
1464                   * by fatal signals, so we need to check it before we
1465                   * start trying again otherwise it can loop forever.
1466                     */
1467
1468                  if (fatal_signal_pending(current)) {
1469                          if (!pages_done)
1470                                  pages_done = -EINTR;
1471                          break;
1472                    }
```

<!-- page: 582 -->

```text
1473
1474                  ret = mmap_read_lock_killable(mm);
1475                  if (ret) {
1476                          BUG_ON(ret > 0);
1477                          if (!pages_done)
1478                                  pages_done = ret;
1479                          break;
1480                    }
1481
1482                  *locked = 1;
1483                  ret = __get_user_pages(mm, start, 1, flags | FOLL_TRIED,
1484                                         pages, NULL, locked);
1485                  if (!*locked) {
1486                          /* Continue to retry until we succeeded */
1487                          BUG_ON(ret != 0);
1488                          goto retry;
1489                    }
1490                  if (ret != 1) {
1491                          BUG_ON(ret > 1);
1492                          if (!pages_done)
1493                                  pages_done = ret;
1494                          break;
1495                    }
1496                    nr_pages--;
1497                    pages_done++;
1498                  if (!nr_pages)
1499                          break;
1500                  if (likely(pages))
1501                            pages++;
1502                  start += PAGE_SIZE;
1503           }
1504          if (lock_dropped && *locked) {
1505                    /*
1506                   * We must let the caller know we temporarily dropped the lock
1507                   * and so the critical section protected by it was lost.
1508                     */
1509                  mmap_read_unlock(mm);
1510                  *locked = 0;
1511           }
1512          return pages_done;
1513 }
Listing 8-31: mm/gup.c: __get_user_pages_locked() retry logic
```

### 逻辑如下：-

### 1. 尝试通过 __get_user_pages() 处理从地址 start 开始的 nr_pages 个页。

<!-- page: 583 -->

2. 断言既未发生错误，也未出现处理了超出预期数量的页的情况（__get_user_pages() 返回已处理的页的正数或负的错误码）。

3. 更新 nr_pages 和 pages_done 计数，如果已处理了足够数量的页，则退出循环。

4. 此时处于仍有页待处理的状态——如果锁未被释放，则我们不在重试逻辑中，因此必须退出。

5. 如果提供了 struct page 指针的 pages 数组，则根据已处理的页数量更新该变量，使其指向偏移位置。无论是否指定了该数组，都偏移 start 并设置 lock_dropped，以便我们知道在返回前需要释放锁，从而让调用者意识到锁至少被释放过一次，即使它后来被重新获取。

6. 通过 fatal_signal_pending() 检查是否有致命信号挂起。如果有，则继续此操作没有意义，我们应该退出循环。

7. 尝试通过 mmap_read_lock_killable() 重新获取 struct mm_struct->mmap_lock 信号量的读锁。如果失败，我们返回错误代码。

8. 尝试通过 __get_user_pages() 处理（从而触发缺页异常并调入）一个页，并设置 FOLL_TRIED 以指示我们已经重试过一次。如果必须再次重试（即锁再次被释放），我们将从步骤 6 开始持续重试此操作，直到成功或发生错误。

9. 成功时，相应地更新计数和偏移量，如果已完成，则退出循环，否则从步骤 1 开始重复整个操作，直到完成或发生错误。

现在我们将检查核心非快速处理程序 __get_user_pages()，从描述它的相当完整的注释以及初始检查和初始化开始：-

```text
1080 /**
1081   * __get_user_pages() - pin user pages in memory
1082   * @mm:         mm_struct of target mm
1083   * @start:      starting user address
1084   * @nr_pages:   number of pages from start to pin
1085   * @gup_flags:  flags modifying pin behaviour
1086   * @pages:      array that receives pointers to the pages pinned.
1087   *              Should be at least nr_pages long. Or NULL, if caller
1088   *              only intends to ensure the pages are faulted in.
1089   * @vmas:       array of pointers to vmas corresponding to each page.
1090   *              Or NULL if the caller does not require them.
1091   * @locked:     whether we're still with the mmap_lock held
1092   *
1093   * Returns either number of pages pinned (which may be less than the
1094   * number requested), or an error. Details about the return value:
```

<!-- page: 584 -->

```text
1095   *
1096   * -- If nr_pages is 0, returns 0.
1097   * -- If nr_pages is >0, but no pages were pinned, returns -errno.
1098   * -- If nr_pages is >0, and some pages were pinned, returns the number of
1099   *    pages pinned. Again, this may be less than nr_pages.
1100   * -- 0 return value is possible when the fault would need to be retried.
1101   *
1102   * The caller is responsible for releasing returned @pages, via put_page().
1103   *
1104   * @vmas are valid only as long as mmap_lock is held.
1105   *
1106   * Must be called with mmap_lock held.  It may be released.  See below.
1107   *
1108   * __get_user_pages walks a process's page tables and takes a reference to
1109   * each struct page that each user address corresponds to at a given
1110   * instant. That is, it takes the page that would be accessed if a user
1111   * thread accesses the given user virtual address at that instant.
1112   *
1113   * This does not guarantee that the page exists in the user mappings when
1114   * __get_user_pages returns, and there may even be a completely different
1115   * page there in some cases (eg. if mmapped pagecache has been invalidated
1116   * and subsequently re faulted). However it does guarantee that the page
1117   * won't be freed completely. And mostly callers simply care that the page
1118   * contains data that was valid *at some point in time*. Typically, an IO
1119   * or similar operation cannot guarantee anything stronger anyway because
1120   * locks can't be held over the syscall boundary.
1121   *
1122   * If @gup_flags & FOLL_WRITE == 0, the page must not be written to. If
1123   * the page is written to, set_page_dirty (or set_page_dirty_lock, as
1124   * appropriate) must be called after the page is finished with, and
1125   * before put_page is called.
1126   *
1127   * If @locked != NULL, *@locked will be set to 0 when mmap_lock is
1128   * released by an up_read().  That can happen if @gup_flags does not
1129   * have FOLL_NOWAIT.
1130   *
1131   * A caller using such a combination of @locked and @gup_flags
1132   * must therefore hold the mmap_lock for reading only, and recognize
1133   * when it's been released.  Otherwise, it must be held for either
1134   * reading or writing and will not be released.
1135   *
1136   * In most cases, get_user_pages or get_user_pages_fast should be used
1137   * instead of __get_user_pages. __get_user_pages should be used only if
1138   * you need some special @gup_flags.
1139   */
1140 static long __get_user_pages(struct mm_struct *mm,
1141                  unsigned long start, unsigned long nr_pages,
```

<!-- page: 585 -->

```text
1142                  unsigned int gup_flags, struct page **pages,
1143                  struct vm_area_struct **vmas, int *locked)
1144 {
1145          long ret = 0, i = 0;
1146          struct vm_area_struct *vma = NULL;
1147          struct follow_page_context ctx = { NULL };
1148
1149          if (!nr_pages)
1150                  return 0;
1151
1152          start = untagged_addr(start);
1153
1154          VM_BUG_ON(!!pages != !!(gup_flags & (FOLL_GET | FOLL_PIN)));
1155
1156           /*
1157           * If FOLL_FORCE is set then do not force a full fault as the hinting
1158           * fault information is unrelated to the reference behaviour of a task
1159           * using the address space
1160            */
1161          if (!(gup_flags & FOLL_FORCE))
1162                  gup_flags |= FOLL_NUMA;
Listing 8-32: mm/gup.c: __get_user_pages() initialisation
```

该函数首先初始化局部变量，并处理 `nr_pages` 为零的简单情况。调用 `untagged_addr()` 仅对标记地址的体系结构（如 x86-64）相关，而本书所考察的体系结构并不标记地址。

这里的关键点在于：如果指定了 `pages`，则必须指定 `FOLL_GET` 或 `FOLL_PIN` 之一；反之，如果指定了这两个标志中的任意一个，则必须同时指定 `pages`（你不能在没有引用页的情况下解除页的固定状态）。

最后，除了 `FOLL_FORCE` 情况外，所有情况都指定了 `FOLL_NUMA`，后者会导致 GUP 代码在指示 NUMA 平衡时触发完整缺页异常*。考察该函数的其余部分，即其主要循环（省略了超出作用域的 gate area、大页、设备页映射和手动缓存维护逻辑）：

```text
1164          do {
1165                  struct page *page;
1166                  unsigned int foll_flags = gup_flags;
1167                  unsigned int page_increm;
1168
1169                  /* first iteration or cross vma bound */
1170                  if (!vma || start >= vma->vm_end) {
```

*. NUMA 平衡是一个过程，内核通过该过程定期解除内存映射，如果内存尚未位于本地节点，则将其重新映射到本地节点。

<!-- page: 586 -->

```text
1171                          vma = find_extend_vma(mm, start);
...
1182                          if (!vma) {
1183                                  ret = -EFAULT;
1184                                  goto out;
1185                            }
1186                          ret = check_vma_flags(vma, gup_flags);
1187                          if (ret)
1188                                  goto out;
...
1205                    }
1206 retry:
1207                    /*
1208                   * If we have a pending SIGKILL, don't keep faulting pages and
1209                   * potentially allocating memory.
1210                     */
1211                  if (fatal_signal_pending(current)) {
1212                          ret = -EINTR;
1213                          goto out;
1214                    }
1215                  cond_resched();
1216
1217                  page = follow_page_mask(vma, start, foll_flags, &ctx);
1218                  if (!page || PTR_ERR(page) == -EMLINK) {
1219                          ret = faultin_page(vma, start, &foll_flags,
1220                                             PTR_ERR(page) == -EMLINK, locked);
1221                          switch (ret) {
1222                          case 0:
1223                                  goto retry;
1224                          case -EBUSY:
1225                          case -EAGAIN:
1226                                  ret = 0;
1227                                  fallthrough;
1228                          case -EFAULT:
1229                          case -ENOMEM:
1230                          case -EHWPOISON:
1231                                  goto out;
1232                            }
1233                          BUG();
1234                  } else if (PTR_ERR(page) == -EEXIST) {
1235                            /*
1236                           * Proper page table entry exists, but no
corresponding
1237                           * struct page. If the caller expects **pages to be
1238                           * filled in, bail out now, because that can't be done
1239                           * for this page.
1240                              */
```

<!-- page: 587 -->

```text
1241                          if (pages) {
1242                                  ret = PTR_ERR(page);
1243                                  goto out;
1244                            }
1245
1246                          goto next_page;
1247                  } else if (IS_ERR(page)) {
1248                          ret = PTR_ERR(page);
1249                          goto out;
1250                    }
1251                  if (pages) {
1252                          pages[i] = page;
...
1256                    }
1257 next_page:
1258                  if (vmas) {
1259                          vmas[i] = vma;
...
1261                    }
1262                  page_increm = 1 + (~(start >> PAGE_SHIFT) & ctx.page_mask);
...
1265                  i += page_increm;
1266                  start += page_increm * PAGE_SIZE;
1267                  nr_pages -= page_increm;
1268          } while (nr_pages);
1269 out:
...
1272          return i ? i : ret;
Listing 8-33: mm/gup.c: __get_user_pages() main loop
```

逻辑如下：

1. 如有必要，通过 `find_extend_vma()` 获取包含 `start` 的当前 VMA。这会定位包含该地址的 VMA，或者如果范围在栈内，则扩展栈。如果是这种情况，我们通过 `check_vma_flags()` 检查 VMA 标志是否一致，稍后我们将对此进行详细考察。如果我们找不到 VMA 或检查失败，则返回错误。

2. 如果有致命信号挂起，则以 `EINTR` 错误码提前退出。我们通过 `fatal_signal_pending()` 检查这一点。我们还通过 `cond_resched()` 指示调度器可以为了更高优先级的任务而调度出我们，因为在此阶段我们处于适合执行此操作的位置（如果内核未以完全抢占模式运行，这一点尤为重要）。

3. 通过 `follow_page_mask()` 遍历指定地址的页表，该函数要么返回指向其 `struct page` 对象的指针，要么如果页未缺页调入则返回 NULL，或者如果发生错误则返回错误。我们在下文第 8.1.6 节中讨论该函数的细节。

<!-- page: 588 -->

4. 如果页未缺页调入，或者发生了 `EMLINK` 错误（表明共享映射必须被解除共享，详见第 8.1.6 节），则我们尝试通过 `faultin_page()` 缺页调入该页，该函数在下文第 8.1.7 节中讨论。

5. 如果缺页调入成功，我们循环回到步骤 2 并再次重复该过程。请注意，在从交换空间、迁移或 NUMA 平衡或任何其他此类操作检索页与调用此 GUP 函数之间可能发生竞争条件，因此我们可能会在此处循环多次。

6. 如果缺页调入失败并返回 `EBUSY`（表明缺页逻辑返回了 `VM_FAULT_RETRY`）或 `EAGAIN`（表明缺页逻辑返回了 `VM_FAULT_COMPLETED`），则我们简单地退出，以便调用者可以重试该进程；否则，返回值被设置为错误码。

7. 如果 `follow_page_mask()` 返回 `EEXIST` 错误，这表明该项有效，但没有与该表项关联的 `struct page`。如果用户期望返回 `pages`，这是我们现在无法做到的，则我们报错退出；否则，我们简单地移动到下一页（有关此类映射的更多详细信息，请参阅第 6.12 节）。

8. 如果 follow 操作仅导致错误，则将返回值设置为该错误码并退出。

9. 如果我们成功检索到页，如果 `pages` 数组存在，则将其放入该数组中。

10. 如果用户要求返回 VMA，则将指向 VMA 的指针放入提供的数组中。请注意，这些指针仅在持有 `struct mm_struct->mmap_lock` 信号量的锁期间有效。

11. 我们将 i 递增 1，i 用于统计已处理的基础页（base pages）数量。请注意，即使省略了部分代码，这里的逻辑看起来仍然较为复杂——这是为了处理大页（huge page）逻辑，为了简洁起见，我们在本讨论中将其排除在外。在非大页情况下，page_increm 始终为 1。此外，我们将 start 增加一个基础页大小，并将 nr_pages 递减 1。

12. 最后，如果处理了任何页，我们返回计数；否则，如果发生了任何错误，我们返回错误；如果仅仅是无法继续推进，则返回零。我们优先指示有多少页被固定（pinned）或对其执行了操作，以便调用者可以重试，或者针对其他页未按预期处理这一事实做出相应响应。

回到 check_vma_flags()（省略超出范围的 DAX 和机密内存逻辑）：

```text
1027 static int check_vma_flags(struct vm_area_struct *vma, unsigned long gup_flags
)
1028 {
1029          vm_flags_t vm_flags = vma->vm_flags;
1030          int write = (gup_flags & FOLL_WRITE);
1031          int foreign = (gup_flags & FOLL_REMOTE);
```

<!-- page: 589 -->

```text
1032
1033          if (vm_flags & (VM_IO | VM_PFNMAP))
1034                  return -EFAULT;
1035
1036          if (gup_flags & FOLL_ANON && !vma_is_anonymous(vma))
1037                  return -EFAULT;
...
1045          if (write) {
1046                  if (!(vm_flags & VM_WRITE)) {
1047                          if (!(gup_flags & FOLL_FORCE))
1048                                  return -EFAULT;
1049                            /*
1050                           * We used to let the write,force case do COW in a
1051                           * VM_MAYWRITE VM_SHARED !VM_WRITE vma, so ptrace
could
1052                           * set a breakpoint in a read-only mapping of an
1053                           * executable, without corrupting the file (yet only
1054                           * when that file had been opened for writing!).
1055                           * Anon pages in shared mappings are surprising: now
1056                           * just reject it.
1057                              */
1058                          if (!is_cow_mapping(vm_flags))
1059                                  return -EFAULT;
1060                    }
1061          } else if (!(vm_flags & VM_READ)) {
1062                  if (!(gup_flags & FOLL_FORCE))
1063                          return -EFAULT;
1064                    /*
1065                   * Is there actually any vma we can reach here which does not
1066                   * have VM_MAYREAD set?
1067                     */
1068                  if (!(vm_flags & VM_MAYREAD))
1069                          return -EFAULT;
1070           }
1071           /*
1072           * gups are always data accesses, not instruction
1073           * fetches, so execute=false here
1074            */
1075          if (!arch_vma_access_permitted(vma, write, false, foreign))
1076                  return -EFAULT;
1077          return 0;
1078 }
Listing 8-34: mm/gup.c: check_vma_flags()
```

该函数根据指定的 GUP 标志对 struct vm_area_struct (VMA) 的标志执行健全性检查，包括权限检查。

### 如果发生以下情况，将返回错误：

<!-- page: 590 -->

- 指定了 VM_IO 或 VM_PFNMAP 中的任意一个，表明这是设备内存的原始映射（raw mapping）或来自内核内存的映射。这些不是可以通过 GUP 合理交互的内存区域。

### - 指定了 FOLL_ANON GUP 标志，但该 VMA 不是匿名的。

- VMA 是只读的（即未设置 VM_WRITE 标志），但指定了 FOLL_WRITE（除非 FOLL_FORCE 覆盖此行为）。如果这是一个潜在可写的共享映射（由 is_cow_mapping() 确定），则如注释所示，我们忽略 FOLL_FORCE 并无论如何都报错。

- VMA 不允许读取（即 VM_READ 标志被清除）且未指定 FOLL_FORCE。如果指定了 FOLL_FORCE 但映射永远无法变为可读（即未设置 VM_MAYREAD），则无论如何都报错。

### - 架构特定的检查 arch_vma_access_permitted() 失败。

### 8.1.6 遍历页表

为了获取用户态页表范围下的底层物理页，我们必须手动遍历每一级的页表。此过程由一系列在每一级上操作的函数执行，从 PGD 级别开始，由 follow_page_mask() 执行（省略超出范围的大页和 ZONE_DEVICE 内存）：

```text
820  /**
821   * follow_page_mask - look up a page descriptor from a user-virtual address
822   * @vma: vm_area_struct mapping @address
823   * @address: virtual address to look up
824   * @flags: flags modifying lookup behaviour
...
828   * @flags can have FOLL_ flags set, defined in <linux/mm.h>
...
833   * When getting an anonymous page and the caller has to trigger unsharing
834   * of a shared anonymous page first, -EMLINK is returned. The caller should
835   * trigger a fault with FAULT_FLAG_UNSHARE set. Note that unsharing is only
836   * relevant with FOLL_PIN and !FOLL_WRITE.
...
840   * Return: the mapped (struct page *), %NULL if no mapping exists, or
841   * an error pointer if there is a mapping to something not represented
842   * by a page descriptor (see also vm_normal_page()).
843   */
844  static struct page *follow_page_mask(struct vm_area_struct *vma,
845                                unsigned long address, unsigned int flags,
846                                struct follow_page_context *ctx)
```

<!-- page: 591 -->

```text
847  {
848          pgd_t *pgd;
849          struct page *page;
850          struct mm_struct *mm = vma->vm_mm;
...
861          pgd = pgd_offset(mm, address);
862
863          if (pgd_none(*pgd) || unlikely(pgd_bad(*pgd)))
864                  return no_page_table(vma, flags);
...
881          return follow_p4d_mask(vma, address, pgd, flags, ctx);
882  }
Listing 8-35: mm/gup.c: follow_page_mask()
```

每当找不到页表项时，都会调用 no_page_table()。这处理了与核心转储（core dumping）相关的一个边缘情况：

```text
444  static struct page *no_page_table(struct vm_area_struct *vma,
445                  unsigned int flags)
446  {
447           /*
448           * When core dumping an enormous anonymous area that nobody
449           * has touched so far, we don't want to allocate unnecessary pages or
450           * page tables.  Return error instead of NULL to skip handle_mm_fault,
451           * then get_dump_page() will return NULL to leave a hole in the dump.
452           * But we can only make this optimization where a hole would surely
453           * be zero-filled if handle_mm_fault() actually did handle it.
454            */
455          if ((flags & FOLL_DUMP) &&
456                          (vma_is_anonymous(vma) || !vma->vm_ops->fault))
457                  return ERR_PTR(-EFAULT);
458          return NULL;
459  }
Listing 8-36: mm/gup.c: no_page_table()
```

在每一级页表中，当找不到条目时（表明需要缺页调入内存），都会调用此函数。

### 检查 follow_p4d_mask()（省略大页处理）：

```text
794  static struct page *follow_p4d_mask(struct vm_area_struct *vma,
795                                      unsigned long address, pgd_t *pgdp,
796                                      unsigned int flags,
797                                      struct follow_page_context *ctx)
798  {
799          p4d_t *p4d;
800          struct page *page;
801
802          p4d = p4d_offset(pgdp, address);
```

<!-- page: 592 -->

```text
803          if (p4d_none(*p4d))
804                  return no_page_table(vma, flags);
...
806          if (unlikely(p4d_bad(*p4d)))
807                  return no_page_table(vma, flags);
...
817          return follow_pud_mask(vma, address, p4d, flags, ctx);
818  }
Listing 8-37: mm/gup.c: follow_p4d_mask()
```

与所有其他页表遍历逻辑一样，这里简单地使用 p*d_offset() 函数来访问每个页表层级（有关此内容的更多信息，请参阅虚拟内存章节）。同样，follow_pud_mask()（省略范围外的大页和设备映射逻辑）：

```text
754  static struct page *follow_pud_mask(struct vm_area_struct *vma,
755                                      unsigned long address, p4d_t *p4dp,
756                                      unsigned int flags,
757                                      struct follow_page_context *ctx)
758  {
759          pud_t *pud;
...
761          struct page *page;
762          struct mm_struct *mm = vma->vm_mm;
763
764          pud = pud_offset(p4dp, address);
765          if (pud_none(*pud))
766                  return no_page_table(vma, flags);
...
788          if (unlikely(pud_bad(*pud)))
789                  return no_page_table(vma, flags);
790
791          return follow_pmd_mask(vma, address, pud, flags, ctx);
792  }
Listing 8-38: mm/gup.c: follow_pud_mask()
```

### 检查 follow_pmd_mask()（省略范围外的大页逻辑、大页迁移逻辑、设备映射逻辑）：

```text
646  static struct page *follow_pmd_mask(struct vm_area_struct *vma,
647                                      unsigned long address, pud_t *pudp,
648                                      unsigned int flags,
649                                      struct follow_page_context *ctx)
650  {
651          pmd_t *pmd, pmdval;
652          spinlock_t *ptl;
653          struct page *page;
654          struct mm_struct *mm = vma->vm_mm;
```

<!-- page: 593 -->

```text
655
656          pmd = pmd_offset(pudp, address);
...
661          pmdval = READ_ONCE(*pmd);
662          if (pmd_none(pmdval))
663                  return no_page_table(vma, flags);
...
707          if (likely(!pmd_trans_huge(pmdval)))
708                  return follow_page_pte(vma, address, pmd, flags, &ctx->pgmap);
...
752  }
Listing 8-39: mm/gup.c: follow_pmd_mask()
```

### 注意，pmd_bad() 检查被推迟到 follow_page_pte() 中执行，我们现在将检查该函数，并省略范围外的内核相同页合并（KSM）和设备映射逻辑：

```text
519  static struct page *follow_page_pte(struct vm_area_struct *vma,
520                  unsigned long address, pmd_t *pmd, unsigned int flags,
521                  struct dev_pagemap **pgmap)
522  {
523          struct mm_struct *mm = vma->vm_mm;
524          struct page *page;
525          spinlock_t *ptl;
526          pte_t *ptep, pte;
527          int ret;
528
529          /* FOLL_GET and FOLL_PIN are mutually exclusive. */
530          if (WARN_ON_ONCE((flags & (FOLL_PIN | FOLL_GET)) ==
531                           (FOLL_PIN | FOLL_GET)))
532                  return ERR_PTR(-EINVAL);
...
534          if (unlikely(pmd_bad(*pmd)))
535                  return no_page_table(vma, flags);
536
537          ptep = pte_offset_map_lock(mm, pmd, address, &ptl);
538          pte = *ptep;
539          if (!pte_present(pte)) {
...
546                  if (likely(!(flags & FOLL_MIGRATION)))
547                          goto no_page;
548                  if (pte_none(pte))
549                          goto no_page;
...
556           }
557          if ((flags & FOLL_NUMA) && pte_protnone(pte))
558                  goto no_page;
559
```

<!-- page: 594 -->

```text
560          page = vm_normal_page(vma, address, pte);
Listing 8-40: mm/gup.c: follow_page_pte() page lookup
```

我们首先断言不同时指定 FOLL_PIN 和 FOLL_GET，然后执行推迟的 pmd_bad() 检查，通过 pte_offset_map_lock() 获取 PTE 锁（有关此内容的更多信息，请参阅虚拟内存章节），接着检查 PTE 项是否存在，如果不存在则退出（省略范围外的迁移逻辑）。

最后，我们考虑 NUMA 提示情况，由 pte_protnone() 检查，在这种情况下不应执行 GUP，并且应将其视为未找到该页。

最后，我们通过 vm_normal_page() 获取底层页（有关详细信息，请参阅第 6.12 节）。接下来，我们对页执行一系列检查：

```text
562           /*
563           * We only care about anon pages in can_follow_write_pte() and don't
564           * have to worry about pte_devmap() because they are never anon.
565            */
566          if ((flags & FOLL_WRITE) &&
567              !can_follow_write_pte(pte, page, vma, flags)) {
568                  page = NULL;
569                  goto out;
570           }
...
583          } else if (unlikely(!page)) {
584                  if (flags & FOLL_DUMP) {
585                          /* Avoid special (like zero) pages in core dumps */
586                          page = ERR_PTR(-EFAULT);
587                          goto out;
588                    }
589
590                  if (is_zero_pfn(pte_pfn(pte))) {
591                          page = pte_page(pte);
592                  } else {
593                          ret = follow_pfn_pte(vma, address, ptep, flags);
594                          page = ERR_PTR(ret);
595                          goto out;
596                    }
597           }
598
599          if (!pte_write(pte) && gup_must_unshare(flags, page)) {
600                  page = ERR_PTR(-EMLINK);
601                  goto out;
602           }
603
604          VM_BUG_ON_PAGE((flags & FOLL_PIN) && PageAnon(page) &&
605                         !PageAnonExclusive(page), page);
```

<!-- page: 595 -->

```text
Listing 8-41: mm/gup.c: follow_page_pte() page checks
```

首先，如果设置了 GUP 写标志 FOLL_WRITE，我们确定是否允许对内存进行写缺页异常。这是通过 can_follow_write_pte() 完成的：

```text
481  /* FOLL_FORCE can write to even unwritable PTEs in COW mappings. */
482  static inline bool can_follow_write_pte(pte_t pte, struct page *page,
483                                          struct vm_area_struct *vma,
484                                          unsigned int flags)
485  {
486          /* If the pte is writable, we can write to the page. */
487          if (pte_write(pte))
488                  return true;
489
490          /* Maybe FOLL_FORCE is set to override it? */
491          if (!(flags & FOLL_FORCE))
492                  return false;
493
494          /* But FOLL_FORCE has no effect on shared mappings */
495          if (vma->vm_flags & (VM_MAYSHARE | VM_SHARED))
496                  return false;
497
498          /* ... or read-only private ones */
499          if (!(vma->vm_flags & VM_MAYWRITE))
500                  return false;
501
502          /* ... or already writable ones that just need to take a write fault
*/
503          if (vma->vm_flags & VM_WRITE)
504                  return false;
505
506           /*
507           * See can_change_pte_writable(): we broke COW and could map the page
508           * writable if we have an exclusive anonymous page ...
509            */
510          if (!page || !PageAnon(page) || !PageAnonExclusive(page))
511                  return false;
512
513          /* ... and a write-fault isn't required for other reasons. */
514          if (vma_soft_dirty_enabled(vma) && !pte_soft_dirty(pte))
515                  return false;
516          return !userfaultfd_pte_wp(vma, pte);
517  }
Listing 8-42: mm/gup.c: can_follow_write_pte()
```

<!-- page: 596 -->

首先，它检查页表是否已经将此页映射为可读/可写——如果是这样，则不会发生写缺页异常，因此我们不需要指示该页应当被调入。

所有其他情况仅在指定了 FOLL_FORCE 时才适用——该页必须是私有的，潜在可写的（由 VM_MAYWRITE 标志确定），尚未可写（写缺页异常可以解决此问题，即未指定 VM_WRITE），普通的（不是 PFN 映射或类似情况），非独占匿名页，且不需要通过写缺页异常来满足软脏状态。

这是一个边缘情况，旨在处理以下情形：一个匿名页簇之前由于 fork 而在多个地方被共享，但现在是一个独占映射，但仍然是一个写时复制映射（在这种情况下，写时复制操作只会简单地将其映射为独占）。例如，当对仅以 PROT_READ 映射的内存范围执行 MAP_POPULATE，且该范围通过可读/写文件描述符映射，需要触及这些页时，就会使用这种情况。

最后，我们考虑该映射是一个特殊映射，即 vm_normal_page() 返回 NULL（详见第 6.12 节）。如果我们在进行核心转储，即指定了 FOLL_DUMP，那么我们会报错，因为这些情况不应出现；否则，如果是零页，我们简单地返回该页，否则委托给 follow_pfn_pte()：

```text
461  static int follow_pfn_pte(struct vm_area_struct *vma, unsigned long address,
462                  pte_t *pte, unsigned int flags)
463  {
464          if (flags & FOLL_TOUCH) {
465                  pte_t entry = *pte;
466
467                  if (flags & FOLL_WRITE)
468                          entry = pte_mkdirty(entry);
469                  entry = pte_mkyoung(entry);
470
471                  if (!pte_same(*pte, entry)) {
472                          set_pte_at(vma->vm_mm, address, pte, entry);
473                          update_mmu_cache(vma, address, pte);
474                    }
475           }
476
477          /* Proper page table entry exists, but no corresponding struct page */
478          return -EEXIST;
479  }
Listing 8-43: mm/gup.c: follow_pfn_pte()
```

如果同时设置了 FOLL_TOUCH 和 FOLL_WRITE，这会将 PTE 条目标记为脏，然后返回 EEXIST。这向 __get_user_pages() 表明无法将该地址与任何 struct page 关联；如果调用者需要一个页数组，则返回错误，否则这不是一个问题。

回到 follow_page_pte() 的页检查，我们检查页映射当前是否被标记为只读，但需要解除共享以解决一个棘手的边缘情况——这在 gup_must_unshare() 中进行检查：

<!-- page: 597 -->

```text
2968 /*
2969   * Indicates for which pages that are write-protected in the page table,
2970   * whether GUP has to trigger unsharing via FAULT_FLAG_UNSHARE such that the
2971   * GUP pin will remain consistent with the pages mapped into the page tables
2972   * of the MM.
2973   *
2974   * Temporary unmapping of PageAnonExclusive() pages or clearing of
2975   * PageAnonExclusive() has to protect against concurrent GUP:
2976   * * Ordinary GUP: Using the PT lock
2977   * * GUP-fast and fork(): mm->write_protect_seq
2978   * * GUP-fast and KSM or temporary unmapping (swap, migration):
2979   *   clear/invalidate+flush of the page table entry
2980   *
2981   * Must be called with the (sub)page that's actually referenced via the
2982   * page table entry, which might not necessarily be the head page for a
2983   * PTE-mapped THP.
2984   */
2985 static inline bool gup_must_unshare(unsigned int flags, struct page *page)
2986 {
2987           /*
2988           * FOLL_WRITE is implicitly handled correctly as the page table entry
2989           * has to be writable -- and if it references (part of) an anonymous
2990           * folio, that part is required to be marked exclusive.
2991            */
2992          if ((flags & (FOLL_WRITE | FOLL_PIN)) != FOLL_PIN)
2993                  return false;
2994           /*
2995           * Note: PageAnon(page) is stable until the page is actually getting
2996           * freed.
2997            */
2998          if (!PageAnon(page))
2999                  return false;
3000           /*
3001           * Note that PageKsm() pages cannot be exclusive, and consequently,
3002           * cannot get pinned.
3003            */
3004          return !PageAnonExclusive(page);
3005 }
Listing 8-44: include/linux/mm.h: gup_must_unshare()
```

GUP 共享* 处理的是这样一种场景：一个 fork 产生的写时复制页被只读固定（pinned），但被多个进程映射。在这种场景中，一旦发生 fork，被固定的页将不再是该进程所映射的页，这很可能不是调用者所期望的。

```text
*. Added in commit a7f226604170: mm/gup: trigger FAULT_FLAG_UNSHARE when R/O-pinning.
```

<!-- page: 598 -->

这个问题通过“解除共享”来解决，即使用 FAULT_FLAG_UNSHARE 标志触发 CoW（有关此操作的更多详细信息，请参阅第 6 节的缺页异常部分）——其标准是如上所示，对非独占匿名页进行设置了 FOLL_PIN 的只读 GUP 访问。

最后，一旦完成此操作，我们断言没有 GUP 不可共享内存逃过此检查。然后我们继续进行实际的页固定和清理任务：

```text
607          /* try_grab_page() does nothing unless FOLL_GET or FOLL_PIN is set. */
608          if (unlikely(!try_grab_page(page, flags))) {
609                  page = ERR_PTR(-ENOMEM);
610                  goto out;
611           }
612           /*
613           * We need to make the page accessible if and only if we are going
614           * to access its content (the FOLL_PIN case).  Please see
615           * Documentation/core-api/pin_user_pages.rst for details.
616            */
617          if (flags & FOLL_PIN) {
618                  ret = arch_make_page_accessible(page);
619                  if (ret) {
620                          unpin_user_page(page);
621                          page = ERR_PTR(ret);
622                          goto out;
623                    }
624           }
625          if (flags & FOLL_TOUCH) {
626                  if ((flags & FOLL_WRITE) &&
627                      !pte_dirty(pte) && !PageDirty(page))
628                          set_page_dirty(page);
629                    /*
630                   * pte_mkyoung() would be more correct here, but atomic care
631                   * is needed to avoid losing the dirty bit: it is easier to
use
632                   * mark_page_accessed().
633                     */
634                  mark_page_accessed(page);
635           }
636  out:
637          pte_unmap_unlock(ptep, ptl);
638          return page;
639  no_page:
640          pte_unmap_unlock(ptep, ptl);
641          if (!pte_none(pte))
642                  return NULL;
643          return no_page_table(vma, flags);
644  }
```

<!-- page: 599 -->

```text
Listing 8-45: mm/gup.c: follow_page_pte() pinning and cleanup
```

实际的固定操作由 try_grab_page() 执行，我们稍后会对其进行考察。如果设置了 FOLL_PIN 标志，则我们通过 arch_make_page_accessible() 使其可访问，这只与 s390 架构相关；如果指定了 FOLL_TOUCH 标志，我们通过 mark_page_accessed() 标记该页为已访问；如果同时设置了 FOLL_DIRTY，则通过 set_page_dirty() 将其标记为脏页。

### 最后，通过 pte_unmap_unlock() 释放 PTE 锁，并返回指向 struct page 对象的指针。

```text
Examining try_grab_page():-
184  /**
185   * try_grab_page() - elevate a page's refcount by a flag-dependent amount
186   * @page:    pointer to page to be grabbed
187   * @flags:   gup flags: these are the FOLL_* flag values.
188   *
189   * This might not do anything at all, depending on the flags argument.
190   *
191   * "grab" names in this file mean, "look at flags to decide whether to use
192   * FOLL_PIN or FOLL_GET behavior, when incrementing the page's refcount.
193   *
194   * Either FOLL_PIN or FOLL_GET (or neither) may be set, but not both at the
same
195   * time. Cases: please see the try_grab_folio() documentation, with
196   * "refs=1".
197   *
198   * Return: true for success, or if no action was required (if neither FOLL_PIN
199   * nor FOLL_GET was set, nothing is done). False for failure: FOLL_GET or
200   * FOLL_PIN was set, but the page could not be grabbed.
201   */
202  bool __must_check try_grab_page(struct page *page, unsigned int flags)
203  {
204          struct folio *folio = page_folio(page);
205
206          WARN_ON_ONCE((flags & (FOLL_GET | FOLL_PIN)) == (FOLL_GET | FOLL_PIN))
;
207          if (WARN_ON_ONCE(folio_ref_count(folio) <= 0))
208                  return false;
209
210          if (flags & FOLL_GET)
211                  folio_ref_inc(folio);
212          else if (flags & FOLL_PIN) {
213                    /*
214                   * Similar to try_grab_folio(): be sure to *also*
215                   * increment the normal page refcount field at least once,
216                   * so that the page really is pinned.
```

<!-- page: 600 -->

```text
217                     */
218                  if (folio_test_large(folio)) {
219                          folio_ref_add(folio, 1);
220                          atomic_add(1, folio_pincount_ptr(folio));
221                  } else {
222                          folio_ref_add(folio, GUP_PIN_COUNTING_BIAS);
223                    }
224
225                  node_stat_mod_folio(folio, NR_FOLL_PIN_ACQUIRED, 1);
226           }
227
228          return true;
229  }
Listing 8-46: mm/gup.c: try_grab_page()
```

该函数首先获取与该页关联的 struct folio，并检查 FOLL_GET 和 FOLL_PIN 是否未被错误地同时设置，以及该页簇的引用计数是否为正数。

FOLL_GET 的情况很简单——我们只需增加页簇的引用计数。FOLL_PIN 的情况则更复杂——大页簇的第一个尾部页有一个 compound_pincount 字段，可以存储固定计数。

对于 order-0 页簇，我们必须采用某种变通方法。相反，我们将引用计数增加 GUP_PIN_COUNTING_BIAS，该值被设置为 210 或 1,024。这个值被选作一种远高于预期引用计数上限的掩码，从而允许我们在前面清单 8-14 中描述的 folio_maybe_dma_pinned() 中识别出被固定的页。

### 8.1.7 缺页异常的页加载

### 页的实际加载是通过 faultin_page() 执行的，每当需要执行加载操作时，GUP 都会引用该函数：

```text
955  /*
956   * mmap_lock must be held on entry.  If @locked != NULL and *@flags
957   * does not include FOLL_NOWAIT, the mmap_lock may be released.  If it
958   * is, *@locked will be set to 0 and -EBUSY returned.
959   */
960  static int faultin_page(struct vm_area_struct *vma,
961                  unsigned long address, unsigned int *flags, bool unshare,
962                  int *locked)
963  {
964          unsigned int fault_flags = 0;
965          vm_fault_t ret;
966
967          if (*flags & FOLL_NOFAULT)
968                  return -EFAULT;
969          if (*flags & FOLL_WRITE)
```

<!-- page: 601 -->

```text
970                  fault_flags |= FAULT_FLAG_WRITE;
971          if (*flags & FOLL_REMOTE)
972                  fault_flags |= FAULT_FLAG_REMOTE;
973          if (locked)
974                  fault_flags |= FAULT_FLAG_ALLOW_RETRY | FAULT_FLAG_KILLABLE;
975          if (*flags & FOLL_NOWAIT)
976                  fault_flags |= FAULT_FLAG_ALLOW_RETRY |
FAULT_FLAG_RETRY_NOWAIT;
977          if (*flags & FOLL_TRIED) {
978                    /*
979                   * Note: FAULT_FLAG_ALLOW_RETRY and FAULT_FLAG_TRIED
980                   * can co-exist
981                     */
982                  fault_flags |= FAULT_FLAG_TRIED;
983           }
984          if (unshare) {
985                  fault_flags |= FAULT_FLAG_UNSHARE;
986                  /* FAULT_FLAG_WRITE and FAULT_FLAG_UNSHARE are incompatible */
987                  VM_BUG_ON(fault_flags & FAULT_FLAG_WRITE);
988           }
989
990          ret = handle_mm_fault(vma, address, fault_flags, NULL);
991
992          if (ret & VM_FAULT_COMPLETED) {
993                    /*
994                   * With FAULT_FLAG_RETRY_NOWAIT we'll never release the
995                   * mmap lock in the page fault handler. Sanity check this.
996                     */
997                  WARN_ON_ONCE(fault_flags & FAULT_FLAG_RETRY_NOWAIT);
998                  if (locked)
999                          *locked = 0;
1000                    /*
1001                   * We should do the same as VM_FAULT_RETRY, but let's not
1002                   * return -EBUSY since that's not reflecting the reality of
1003                   * what has happened - we've just fully completed a page
1004                   * fault, with the mmap lock released.  Use -EAGAIN to show
1005                   * that we want to take the mmap lock _again_.
1006                     */
1007                  return -EAGAIN;
1008           }
1009
1010          if (ret & VM_FAULT_ERROR) {
1011                  int err = vm_fault_to_errno(ret, *flags);
1012
1013                  if (err)
1014                          return err;
1015                  BUG();
```

<!-- page: 602 -->

```text
1016           }
1017
1018          if (ret & VM_FAULT_RETRY) {
1019                  if (locked && !(fault_flags & FAULT_FLAG_RETRY_NOWAIT))
1020                          *locked = 0;
1021                  return -EBUSY;
1022           }
1023
1024          return 0;
1025 }
Listing 8-47: mm/gup.c: faultin_page()
```

该函数首先检查是否设置了 FOLL_NOFAULT 标志——如果是，则这是一个空操作（no-op），因为显然不应发生缺页异常，并通过函数返回 EFAULT 错误码来指示这一点。

```text
The FAULT_FLAG_WRITE and FAULT_FLAG_REMOTE flags are passed through from
the respective FOLL_WRITE and FOLL_REMOTE flags.
```

如果 locked 参数非 NULL，则表明调用者接受在 I/O 期间释放 struct mm_struct->mmap_lock 并执行缺页重试，因此会设置 FAULT_FLAG_ALLOW_RETRY 和 FAULT_FLAG_KILLABLE 标志。

如果指定了 FOLL_NOWAIT 标志，则允许为 I/O 进行重试，但不会释放锁，通过 FAULT_FLAG_ALLOW_RETRY 和 FAULT_FLAG_RETRY_NOWAIT 标志实现。

最后，如果 unshare 参数被设置为 true 以处理读缺页需要写时复制页的情况，则会设置 FAULT_FLAG_UNSHARE 标志。我们还进行检查以确保是以只读方式发生缺页。

在所有这些设置完成后，实际的缺页异常通过 handle_mm_fault() 处理。有关此函数的详细分析，请参阅第 6 章的缺页异常部分。

一旦实际的页加载完成，返回值将被处理：

- VM_FAULT_COMPLETED – 指示锁已为 I/O 释放且操作已完成。我们相应地更新 locked 并返回 EAGAIN 以指示这种情况已发生。

- VM_FAULT_ERROR – 发生了错误，我们通过 vm_fault_to_errno() 将其转换为错误码并退出（如果缺页码无法转换为错误码，则引发内核 oops）。

- VM_FAULT_RETRY – 缺页需要重试，通过 EBUSY 指示并相应地更新 locked。

### 8.1.8 快速 GUP 函数

快速 GUP 路径试图执行与非快速类型相同的操作，但尝试避免获取 struct mm_struct->mmap_lock 信号量的锁。

这些函数与其非快速对应函数在几个方面有所不同：-

<!-- page: 603 -->

- 没有返回 struct vm_area_struct (VMA) 对象数组的机制，因为这些对象仅在持有 mmap_lock 信号量时有效，而快速路径函数正试图避免这种情况。

### - get_*() 变体显式设置 FOLL_GET 标志，因此 pages 参数也必须非 NULL。

- 除非使用 *_user_pages_fast_only() 变体，否则如果快速路径无法无锁地执行操作，函数将回退到使用非快速路径。

### - 仅允许使用部分标志，见下文：-

表 8-2：GUP 标志有效性

GUP 标志 非快速 快速

```text
FOLL_WRITE    •       •
FOLL_TOUCH     •
FOLL_GET      •       •
FOLL_DUMP      •
FOLL_FORCE    •       •
FOLL_NOWAIT    •
FOLL_NOFAULT   •       •
FOLL_HWPOISON  •
FOLL_NUMA      •
FOLL_MIGRATION •
FOLL_TRIED     •
FOLL_REMOTE    •
FOLL_ANON      •
FOLL_LONGTERM  •       •
FOLL_SPLIT_PMD •
FOLL_PIN      •       •
FOLL_FAST_ONLY          •
Examining get_user_pages_fast():-
3061 /**
3062   * get_user_pages_fast() - pin user pages in memory
3063   * @start:      starting user address
3064   * @nr_pages:   number of pages from start to pin
3065   * @gup_flags:  flags modifying pin behaviour
3066   * @pages:      array that receives pointers to the pages pinned.
3067   *              Should be at least nr_pages long.
3068   *
3069   * Attempt to pin user pages in memory without taking mm->mmap_lock.
3070   * If not successful, it will fall back to taking the lock and
3071   * calling get_user_pages().
3072   *
3073   * Returns number of pages pinned. This may be fewer than the number requested
.
3074   * If nr_pages is 0 or negative, returns 0. If no pages were pinned, returns
```

![Vector illustrations or tables on PDF page 603](../images/page-0603-vector-snapshot.png)

<!-- page: 604 -->

```text
3075   * -errno.
3076   */
3077 int get_user_pages_fast(unsigned long start, int nr_pages,
3078                          unsigned int gup_flags, struct page **pages)
3079 {
3080          if (!is_valid_gup_flags(gup_flags))
3081                  return -EINVAL;
3082
3083           /*
3084           * The caller may or may not have explicitly set FOLL_GET; either way
is
3085           * OK. However, internally (within mm/gup.c), gup fast variants must
set
3086           * FOLL_GET, because gup fast is always a "pin with a +1 page refcount
"
3087           * request.
3088            */
3089          gup_flags |= FOLL_GET;
3090          return internal_get_user_pages_fast(start, nr_pages, gup_flags, pages)
;
3091 }
Listing 8-48: mm/gup.c: get_user_pages_fast()
```

这与非快速 get_user_pages*() 函数（参见清单 8-16）一样，在无条件设置 FOLL_GET 并调用共享的 internal_get_user_pages_fast() 函数之前，会检查 is_valid_gup_flags()。

请注意，如果该函数无法固定所有请求的页，它将回退到非快速路径。如果不需要这种行为，则 get_user_pages_fast_only() 将仅使用快速方法固定页：-

```text
3012 /**
3013   * get_user_pages_fast_only() - pin user pages in memory
3014   * @start:      starting user address
3015   * @nr_pages:   number of pages from start to pin
3016   * @gup_flags:  flags modifying pin behaviour
3017   * @pages:      array that receives pointers to the pages pinned.
3018   *              Should be at least nr_pages long.
3019   *
3020   * Like get_user_pages_fast() except it's IRQ-safe in that it won't fall back
to
3021   * the regular GUP.
3022   * Note a difference with get_user_pages_fast: this always returns the
3023   * number of pages pinned, 0 if no pages were pinned.
3024   *
3025   * If the architecture does not support this function, simply return with no
3026   * pages pinned.
3027   *
3028   * Careful, careful! COW breaking can go either way, so a non-write
```

<!-- page: 605 -->

```text
3029   * access can get ambiguous page results. If you call this function without
3030   * 'write' set, you'd better be sure that you're ok with that ambiguity.
3031   */
3032 int get_user_pages_fast_only(unsigned long start, int nr_pages,
3033                               unsigned int gup_flags, struct page **pages)
3034 {
3035          int nr_pinned;
3036           /*
3037           * Internally (within mm/gup.c), gup fast variants must set FOLL_GET,
3038           * because gup fast is always a "pin with a +1 page refcount" request.
3039            *
3040           * FOLL_FAST_ONLY is required in order to match the API description of
3041           * this routine: no fall back to regular ("slow") GUP.
3042            */
3043          gup_flags |= FOLL_GET | FOLL_FAST_ONLY;
3044
3045          nr_pinned = internal_get_user_pages_fast(start, nr_pages, gup_flags,
3046                                                        pages);
3047
3048           /*
3049           * As specified in the API description above, this routine is not
3050           * allowed to return negative values. However, the common core
3051           * routine internal_get_user_pages_fast() *can* return -errno.
3052           * Therefore, correct for that here:
3053            */
3054          if (nr_pinned < 0)
3055                  nr_pinned = 0;
3056
3057          return nr_pinned;
3058 }
Listing 8-49: mm/gup.c: get_user_pages_fast_only()
```

这设置了 FOLL_FAST_ONLY，并返回固定的页数，如果发生错误则返回零，不会回退到非快速路径。这在无法获取 mmap_lock 的情况下非常有用。

### 类似地，GUP 固定（pin）变体与这些函数相似，只是设置 FOLL_PIN 而不是 FOLL_GET：

```text
3094 /**
3095   * pin_user_pages_fast() - pin user pages in memory without taking locks
3096   *
3097   * @start:      starting user address
3098   * @nr_pages:   number of pages from start to pin
3099   * @gup_flags:  flags modifying pin behaviour
3100   * @pages:      array that receives pointers to the pages pinned.
3101   *              Should be at least nr_pages long.
3102   *
3103   * Nearly the same as get_user_pages_fast(), except that FOLL_PIN is set. See
```

<!-- page: 606 -->

```text
3104   * get_user_pages_fast() for documentation on the function arguments, because
3105   * the arguments here are identical.
3106   *
3107   * FOLL_PIN means that the pages must be released via unpin_user_page().
Please
3108   * see Documentation/core-api/pin_user_pages.rst for further details.
3109   */
3110 int pin_user_pages_fast(unsigned long start, int nr_pages,
3111                          unsigned int gup_flags, struct page **pages)
3112 {
3113          /* FOLL_GET and FOLL_PIN are mutually exclusive. */
3114          if (WARN_ON_ONCE(gup_flags & FOLL_GET))
3115                  return -EINVAL;
3116
3117          if (WARN_ON_ONCE(!pages))
3118                  return -EINVAL;
3119
3120          gup_flags |= FOLL_PIN;
3121          return internal_get_user_pages_fast(start, nr_pages, gup_flags, pages)
;
3122 }
Listing 8-50: mm/gup.c: pin_user_pages_fast()
```

### 以及仅快速路径的等价函数：

```text
3125 /*
3126   * This is the FOLL_PIN equivalent of get_user_pages_fast_only(). Behavior
3127   * is the same, except that this one sets FOLL_PIN instead of FOLL_GET.
3128   *
3129   * The API rules are the same, too: no negative values may be returned.
3130   */
3131 int pin_user_pages_fast_only(unsigned long start, int nr_pages,
3132                               unsigned int gup_flags, struct page **pages)
3133 {
3134          int nr_pinned;
3135
3136           /*
3137           * FOLL_GET and FOLL_PIN are mutually exclusive. Note that the API
3138           * rules require returning 0, rather than -errno:
3139            */
3140          if (WARN_ON_ONCE(gup_flags & FOLL_GET))
3141                  return 0;
3142
3143          if (WARN_ON_ONCE(!pages))
3144                  return 0;
3145           /*
3146           * FOLL_FAST_ONLY is required in order to match the API description of
3147           * this routine: no fall back to regular ("slow") GUP.
```

<!-- page: 607 -->

```text
3148            */
3149          gup_flags |= (FOLL_PIN | FOLL_FAST_ONLY);
3150          nr_pinned = internal_get_user_pages_fast(start, nr_pages, gup_flags,
3151                                                        pages);
3152           /*
3153           * This routine is not allowed to return negative values. However,
3154           * internal_get_user_pages_fast() *can* return -errno. Therefore,
3155           * correct for that here:
3156            */
3157          if (nr_pinned < 0)
3158                  nr_pinned = 0;
3159
3160          return nr_pinned;
3161 }
Listing 8-51: mm/gup.c: pin_user_pages_fast_only()
```

这些函数最终都调用 internal_get_user_pages_fast()。这在某种程度上等同于非快速路径的 __get_user_pages()，只是增加了一些针对快速路径的处理：

```text
2964 static int internal_get_user_pages_fast(unsigned long start,
2965                                          unsigned long nr_pages,
2966                                          unsigned int gup_flags,
2967                                          struct page **pages)
2968 {
2969          unsigned long len, end;
2970          unsigned long nr_pinned;
2971          int ret;
2972
2973          if (WARN_ON_ONCE(gup_flags & ~(FOLL_WRITE | FOLL_LONGTERM |
2974                                         FOLL_FORCE | FOLL_PIN | FOLL_GET |
2975                                         FOLL_FAST_ONLY | FOLL_NOFAULT)))
2976                  return -EINVAL;
2977
2978          if (gup_flags & FOLL_PIN)
2979                  mm_set_has_pinned_flag(&current->mm->flags);
2980
2981          if (!(gup_flags & FOLL_FAST_ONLY))
2982                  might_lock_read(&current->mm->mmap_lock);
2983
2984          start = untagged_addr(start) & PAGE_MASK;
2985          len = nr_pages << PAGE_SHIFT;
2986          if (check_add_overflow(start, len, &end))
2987                  return 0;
2988          if (unlikely(!access_ok((void __user *)start, len)))
2989                  return -EFAULT;
2990
2991          nr_pinned = lockless_pages_from_mm(start, end, gup_flags, pages);
```

<!-- page: 608 -->

```text
2992          if (nr_pinned == nr_pages || gup_flags & FOLL_FAST_ONLY)
2993                  return nr_pinned;
2994
2995          /* Slow path: try to get the remaining pages with get_user_pages */
2996          start += nr_pinned << PAGE_SHIFT;
2997          pages += nr_pinned;
2998          ret = __gup_longterm_unlocked(start, nr_pages - nr_pinned, gup_flags,
2999                                            pages);
3000          if (ret < 0) {
3001                    /*
3002                   * The caller has to unpin the pages we already pinned so
3003                   * returning -errno is not an option
3004                     */
3005                  if (nr_pinned)
3006                          return nr_pinned;
3007                  return ret;
3008           }
3009          return ret + nr_pinned;
3010 }
Listing 8-52: mm/gup.c: internal_get_user_pages_fast()
```

该函数断言标志位符合图 8-2 中描述的允许范围，如果正在固定页（pinning），则如前所述，通过 mm_set_has_pinned_flag() 设置 struct mm_struct 的 MMF_HAS_PINNED 标志。

然后，如果未设置 FOLL_FAST_ONLY 标志（因为我们可以降级使用非快速路径），则指示此处可以获取锁；通过 check_add_overflow() 检查溢出；通过 access_ok() 检查内存范围的可访问性；随后将主要工作委托给 lockless_pages_from_mm()。

如果返回的页数少于预期且指定了 FOLL_FAST_ONLY，则我们直接返回该计数；否则，我们在偏移以计入已处理部分后，回退到非快速路径以获取剩余的页，通过调用 __gup_longterm_locked() 来实现这一点。

如果我们确实回退到此代码路径，与 __get_user_pages() 类似，只有在没有固定任何页时才返回错误；如果已固定了一些页，则我们仅指示固定了多少页。

```text
Examining lockless_pages_from_mm():-
2915 static unsigned long lockless_pages_from_mm(unsigned long start,
2916                                              unsigned long end,
2917                                              unsigned int gup_flags,
2918                                              struct page **pages)
2919 {
2920          unsigned long flags;
2921          int nr_pinned = 0;
2922          unsigned seq;
2923
2924          if (!IS_ENABLED(CONFIG_HAVE_FAST_GUP) ||
2925              !gup_fast_permitted(start, end))
```

<!-- page: 609 -->

```text
2926                  return 0;
2927
2928          if (gup_flags & FOLL_PIN) {
2929                  seq = raw_read_seqcount(&current->mm->write_protect_seq);
2930                  if (seq & 1)
2931                          return 0;
2932           }
2933
2934           /*
2935           * Disable interrupts. The nested form is used, in order to allow full
,
2936           * general purpose use of this routine.
2937            *
2938           * With interrupts disabled, we block page table pages from being
freed
2939           * from under us. See struct mmu_table_batch comments in
2940           * include/asm-generic/tlb.h for more details.
2941            *
2942           * We do not adopt an rcu_read_lock() here as we also want to block
IPIs
2943           * that come from THPs splitting.
2944            */
2945          local_irq_save(flags);
2946          gup_pgd_range(start, end, gup_flags, pages, &nr_pinned);
2947          local_irq_restore(flags);
2948
2949           /*
2950           * When pinning pages for DMA there could be a concurrent write
protect
2951           * from fork() via copy_page_range(), in this case always fail fast
GUP.
2952            */
2953          if (gup_flags & FOLL_PIN) {
2954                  if (read_seqcount_retry(&current->mm->write_protect_seq, seq))
{
2955                          unpin_user_pages_lockless(pages, nr_pinned);
2956                          return 0;
2957                  } else {
2958                          sanity_check_pinned_pages(pages, nr_pinned);
2959                    }
2960           }
2961          return nr_pinned;
2962 }
Listing 8-53: mm/gup.c: lockless_pages_from_mm()
```

### 这里的核心思想是，在假设页框未被从我们脚下释放的前提下，乐观地尝试递增范围内页的引用计数。最终，这与非快速路径类似，从 gup_pgd_range() 开始遍历页表后完成此操作。

<!-- page: 610 -->

鉴于我们没有 struct mm_struct->mmap_lock 这种“奢侈品”（我们正试图避免获取该锁以减少竞争），我们必须小心处理竞态条件。

我们检查 mm_struct->write_protect_seq 锁的状态，以避免在 fork 和 pin 之间发生竞态（由于 fork 逻辑基于 page_maybe_dma_pinned() 进行分支判断），从而防止对新写时复制映射进行写保护时出现冲突*。

有关序列计数器（sequence counter）锁定的详细信息，请参阅相关文档，但本质上它是一个原子序列号，在临界区被更新时设置为奇数，未被更新时设置为偶数。因此，如果值为奇数，我们立即中止操作；否则，我们存储该序列号，并通过 raw_read_seqcount() 获取其值。

一旦 gup_pgd_range() 完成，我们通过 read_seqcount_retry() 再次检查，该函数检查自操作开始以来序列号是否已改变，若改变则表明可能发生了竞态，此时将报错退出。请注意，当未发生竞态时调用的 sanity_check_pinned_pages() 仅在指定了 CONFIG_DEBUG_VM 时才相关。

除了这个竞态条件外，我们在禁用中断的情况下调用 gup_pgd_range()，以防止页表从我们脚下消失。该函数会更新 nr_pinned，我们随后返回该值。

在此之前，我们调用架构特定的 gup_fast_permitted() 来确定该操作是否被允许——对于 x86-64，这仅仅是检查以确保范围的结束地址是一个有效的虚拟地址。

与非快速路径类似，我们必须遍历页表层级，从 PGD 开始。同样，我们在此省略了范围外的大页（huge page）处理：

```text
2849 static void gup_pgd_range(unsigned long addr, unsigned long end,
2850                  unsigned int flags, struct page **pages, int *nr)
2851 {
2852          unsigned long next;
2853          pgd_t *pgdp;
2854
2855          pgdp = pgd_offset(current->mm, addr);
2856          do {
2857                  pgd_t pgd = READ_ONCE(*pgdp);
2858
2859                  next = pgd_addr_end(addr, end);
2860                  if (pgd_none(pgd))
2861                          return;
...
2870                  } else if (!gup_p4d_range(pgdp, pgd, addr, next, flags, pages,
nr))
2871                          return;
*. See commit 57efa1fe5957: mm/gup: prevent gup_fast from racing with COW during fork.
```

<!-- page: 611 -->

```text
2872          } while (pgdp++, addr = next, addr != end);
2873 }
Listing 8-54: mm/gup.c: gup_pgd_range()
```

这遍历输入范围，在必要时跨越 PGD 项边界，并通过 gup_p4d_range() 委托给下一层级（其返回值指示操作是否在任一阶段失败）：

```text
2824 static int gup_p4d_range(pgd_t *pgdp, pgd_t pgd, unsigned long addr, unsigned
long end,
2825                           unsigned int flags, struct page **pages, int *nr)
2826 {
2827          unsigned long next;
2828          p4d_t *p4dp;
2829
2830          p4dp = p4d_offset_lockless(pgdp, pgd, addr);
2831          do {
2832                  p4d_t p4d = READ_ONCE(*p4dp);
2833
2834                  next = p4d_addr_end(addr, end);
2835                  if (p4d_none(p4d))
2836                          return 0;
...
2842                  } else if (!gup_pud_range(p4dp, p4d, addr, next, flags, pages,
nr))
2843                          return 0;
2844          } while (p4dp++, addr = next, addr != end);
2845
2846          return 1;
2847 }
Listing 8-55: mm/gup.c: gup_p4d_range()
```

这里的一个区别在于使用了页表偏移函数的 p4d_offset_lockless() 变体。对于除 s390 以外的所有架构，这与非无锁版本完全等效。有关这些函数的一般信息，请参阅虚拟内存章节。

### 检查下一级的同一函数，gup_pud_range()：

```text
2796 static int gup_pud_range(p4d_t *p4dp, p4d_t p4d, unsigned long addr, unsigned
long end,
2797                           unsigned int flags, struct page **pages, int *nr)
2798 {
2799          unsigned long next;
2800          pud_t *pudp;
2801
2802          pudp = pud_offset_lockless(p4dp, p4d, addr);
2803          do {
2804                  pud_t pud = READ_ONCE(*pudp);
```

<!-- page: 612 -->

```text
2805
2806                  next = pud_addr_end(addr, end);
2807                  if (unlikely(!pud_present(pud)))
2808                          return 0;
...
2817                  } else if (!gup_pmd_range(pudp, pud, addr, next, flags, pages,
nr))
2818                          return 0;
2819          } while (pudp++, addr = next, addr != end);
2820
2821          return 1;
2822 }
Listing 8-56: mm/gup.c: gup_pud_range()
```

### 对于 PMD：

```text
2753 static int gup_pmd_range(pud_t *pudp, pud_t pud, unsigned long addr, unsigned
long end,
2754                  unsigned int flags, struct page **pages, int *nr)
2755 {
2756          unsigned long next;
2757          pmd_t *pmdp;
2758
2759          pmdp = pmd_offset_lockless(pudp, pud, addr);
2760          do {
2761                  pmd_t pmd = READ_ONCE(*pmdp);
2762
2763                  next = pmd_addr_end(addr, end);
2764                  if (!pmd_present(pmd))
2765                          return 0;
...
2789                  } else if (!gup_pte_range(pmd, pmdp, addr, next, flags, pages,
nr))
2790                          return 0;
2791          } while (pmdp++, addr = next, addr != end);
2792
2793          return 1;
2794 }
Listing 8-57: mm/gup.c: gup_pmd_range()
```

### 最后我们到达 gup_pte_range()（省略了超出范围的大页、设备映射、机密内存逻辑以及 s390 特定的页可访问性逻辑）：

```text
2348 /*
2349   * Fast-gup relies on pte change detection to avoid concurrent pgtable
2350   * operations.
2351   *
2352   * To pin the page, fast-gup needs to do below in order:
```

<!-- page: 613 -->

```text
2353   * (1) pin the page (by prefetching pte), then (2) check pte not changed.
2354   *
2355   * For the rest of pgtable operations where pgtable updates can be racy
2356   * with fast-gup, we need to do (1) clear pte, then (2) check whether page
2357   * is pinned.
2358   *
2359   * Above will work for all pte-level operations, including THP split.
2360   *
2361   * For THP collapse, it's a bit more complicated because fast-gup may be
2362   * walking a pgtable page that is being freed (pte is still valid but pmd
2363   * can be cleared already).  To avoid race in such condition, we need to
2364   * also check pmd here to make sure pmd doesn't change (corresponds to
2365   * pmdp_collapse_flush() in the THP collapse code path).
2366   */
2367 static int gup_pte_range(pmd_t pmd, pmd_t *pmdp, unsigned long addr,
2368                           unsigned long end, unsigned int flags,
2369                           struct page **pages, int *nr)
2370 {
...
2372          int nr_start = *nr, ret = 0;
2373          pte_t *ptep, *ptem;
2374
2375          ptem = ptep = pte_offset_map(&pmd, addr);
2376          do {
2377                  pte_t pte = ptep_get_lockless(ptep);
2378                  struct page *page;
2379                  struct folio *folio;
2380
2381                    /*
2382                   * Similar to the PMD case below, NUMA hinting must take slow
2383                   * path using the pte_protnone check.
2384                     */
2385                  if (pte_protnone(pte))
2386                          goto pte_unmap;
2387
2388                  if (!pte_access_permitted(pte, flags & FOLL_WRITE))
2389                          goto pte_unmap;
...
2400                  } else if (pte_special(pte))
2401                          goto pte_unmap;
2402
2403                  VM_BUG_ON(!pfn_valid(pte_pfn(pte)));
2404                  page = pte_page(pte);
2405
2406                  folio = try_grab_folio(page, 1, flags);
2407                  if (!folio)
2408                          goto pte_unmap;
```

<!-- page: 614 -->

```text
...
2415                  if (unlikely(pmd_val(pmd) != pmd_val(*pmdp)) ||
2416                      unlikely(pte_val(pte) != pte_val(*ptep))) {
2417                          gup_put_folio(folio, 1, flags);
2418                          goto pte_unmap;
2419                    }
2420
2421                  if (!pte_write(pte) && gup_must_unshare(flags, page)) {
2422                          gup_put_folio(folio, 1, flags);
2423                          goto pte_unmap;
2424                    }
...
2439                  folio_set_referenced(folio);
2440                  pages[*nr] = page;
2441                    (*nr)++;
2442          } while (ptep++, addr += PAGE_SIZE, addr != end);
2443
2444          ret = 1;
2445
2446 pte_unmap:
...
2449          pte_unmap(ptem);
2450          return ret;
2451 }
Listing 8-58: mm/gup.c: gup_pte_range()
```

这遵循了遍历页表的典型模式，与上述页表级别相同，但无锁算法的一个关键部分在此处应用——包含指向该 PTE 引用的 PMD 项的值和指针被传入，并且在处理之前获取 PTE 值（PMD 检查对于透明大页合并这一超出范围的情况更为相关）。

再次注意，在 x86-64 和其他现代 64 位架构上，映射和取消映射 PTE 是一个空操作（no-op），因此由于 32 位架构超出了本书的范围，这些操作大部分可以忽略。

在所有无法继续对底层页进行无锁固定的情况下，我们简单地退出。由于我们在固定页时更新 nr_Pages，因此我们能够固定哪些页的进度将传播回调用者。

如果 PTE 项表明正在通过 pte_protnone() 检查进行 NUMA 提示，或者映射是特殊的（通过 pte_special() 检查，详见第 6.12 节），函数将以这种方式退出。

由于我们无法将页调入（毕竟这是快速路径），我们通过架构特定的 pte_access_permitted() 显式检查页表标志是否符合预期。

<!-- page: 615 -->

这里最相关的检查是，如果指定了 FOLL_WRITE，该条目是否可写；如果不可写，我们简单地提前退出，并且（除非指定了 FOLL_FAST_ONLY）回退到慢速路径以将页调入。

我们通过 pfn_valid() 断言 PTE 引用的 PFN 是有效的，因为到这一点为止，此阶段之前的检查应该能确保这一事实。

### 然后，我们能够使用 pte_page() 获取指向底层 struct page 的指针。

接着，我们通过 try_grab_folio() 执行实际的固定（pinning）操作，稍后我们将详细研究该函数。如果此操作失败，我们则中止。

在固定该页之后，我们执行一致性检查——在我们固定期间，PTE（或在巨大页情况下为 PMD）是否在我们脚下发生了变化？我们通过比较操作前后的 PMD 和 PTE 值来执行此操作——如果它们不同，我们通过 gup_put_folio() 释放固定并中止。

在此之后，我们检查该页是否确实需要解除共享，如果是这种情况，我们再次通过 gup_put_folio() 撤销我们的乐观固定。

最后，我们设置页簇的引用标志 PG_referenced，因为 GUP 操作显然意味着已经进行了引用，并且我们将其添加到 pages 数组中。

```text
Coming back to try_grab_folio():-
98  /**
99   * try_grab_folio() - Attempt to get or pin a folio.
100   * @page:  pointer to page to be grabbed
101   * @refs:  the value to (effectively) add to the folio's refcount
102   * @flags: gup flags: these are the FOLL_* flag values.
103   *
104   * "grab" names in this file mean, "look at flags to decide whether to use
105   * FOLL_PIN or FOLL_GET behavior, when incrementing the folio's refcount.
106   *
107   * Either FOLL_PIN or FOLL_GET (or neither) must be set, but not both at the
108   * same time. (That's true throughout the get_user_pages*() and
109   * pin_user_pages*() APIs.) Cases:
110   *
111   *    FOLL_GET: folio's refcount will be incremented by @refs.
112   *
113   *    FOLL_PIN on large folios: folio's refcount will be incremented by
114   *    @refs, and its compound_pincount will be incremented by @refs.
115   *
116   *    FOLL_PIN on single-page folios: folio's refcount will be incremented by
117   *    @refs * GUP_PIN_COUNTING_BIAS.
118   *
119   * Return: The folio containing @page (with refcount appropriately
120   * incremented) for success, or NULL upon failure. If neither FOLL_GET
121   * nor FOLL_PIN was set, that's considered failure, and furthermore,
122   * a likely bug in the caller, so a warning is also emitted.
123   */
124  struct folio *try_grab_folio(struct page *page, int refs, unsigned int flags)
125  {
```

<!-- page: 616 -->

```text
126          if (flags & FOLL_GET)
127                  return try_get_folio(page, refs);
128          else if (flags & FOLL_PIN) {
129                  struct folio *folio;
130
131                    /*
132                   * Can't do FOLL_LONGTERM + FOLL_PIN gup fast path if not in a
133                   * right zone, so fail and let the caller fall back to the
slow
134                   * path.
135                     */
136                  if (unlikely((flags & FOLL_LONGTERM) &&
137                               !is_longterm_pinnable_page(page)))
138                          return NULL;
139
140                    /*
141                   * CAUTION: Don't use compound_head() on the page before this
142                   * point, the result won't be stable.
143                     */
144                  folio = try_get_folio(page, refs);
145                  if (!folio)
146                          return NULL;
147
148                    /*
149                   * When pinning a large folio, use an exact count to track it.
150                     *
151                   * However, be sure to *also* increment the normal folio
152                   * refcount field at least once, so that the folio really
153                   * is pinned.  That's why the refcount from the earlier
154                   * try_get_folio() is left intact.
155                     */
156                  if (folio_test_large(folio))
157                          atomic_add(refs, folio_pincount_ptr(folio));
158                    else
159                          folio_ref_add(folio,
160                                          refs * (GUP_PIN_COUNTING_BIAS - 1));
161                  node_stat_mod_folio(folio, NR_FOLL_PIN_ACQUIRED, refs);
162
163                  return folio;
164           }
165
166          WARN_ON_ONCE(1);
167          return NULL;
168  }
Listing 8-59: mm/gup.c: try_grab_folio()
```

<!-- page: 617 -->

FOLL_GET 的情况很简单——通过 try_get_folio() 实现页簇引用计数的实际递增，该函数只是被延迟调用（我们将稍后研究它）。

在 FOLL_PIN 的情况下，我们首先检查是否指定了 FOLL_LONGTERM。如果是，快速路径不会将长期固定的页迁移到不可移动的页块，而是通过 is_longterm_pinnable_page()（参见清单 8-24）检查它们是否已经处于此状态，如果不是则中止。

与 FOLL_GET 一样，我们尝试通过 try_get_folio() 递增引用计数，如果无法递增则中止，以便保留该页用于下一步。

最后，类似于 try_grab_page()，我们应用 GUP_PIN_COUNTING_BIAS（偏移一以计入我们为了保留页而进行的引用计数递增），或者在巨大页的情况下递增其 compound_pincount。

### 检查 try_get_folio()（省略超出范围的设备映射逻辑）：

```text
65  /*
66   * Return the folio with ref appropriately incremented,
67   * or NULL if that failed.
68   */
69  static inline struct folio *try_get_folio(struct page *page, int refs)
70  {
71          struct folio *folio;
72
73  retry:
74          folio = page_folio(page);
75          if (WARN_ON_ONCE(folio_ref_count(folio) < 0))
76                  return NULL;
77          if (unlikely(!folio_ref_try_add_rcu(folio, refs)))
78                  return NULL;
79
80           /*
81           * At this point we have a stable reference to the folio; but it
82           * could be that between calling page_folio() and the refcount
83           * increment, the folio was split, in which case we'd end up
84           * holding a reference on a folio that has nothing to do with the page
85           * we were given anymore.
86           * So now that the folio is stable, recheck that the page still
87           * belongs to this folio.
88            */
89          if (unlikely(page_folio(page) != folio)) {
...
92                  goto retry;
93           }
94
95          return folio;
96  }
Listing 8-60: mm/gup.c: try_get_folio()
```

<!-- page: 618 -->

这里的关键操作是 folio_ref_try_add_rcu()，它最终调用 folio_ref_add_unless()，除非当前引用计数为零，否则将增加页簇的引用计数。

虽然这超出了本文的范围，但我们将简要提及透明大页（transparent huge pages）功能——该功能偶尔会将高阶页簇拆分为 0 阶页簇。在这种情况下，与输入页关联的页簇可能不再属于我们增加了引用计数的那个页簇，此时我们必须重试。

### 8.1.9 GUP 辅助函数

内核中有许多部分通过除此处讨论的基本 GUP 函数以外的方式调用 GUP 逻辑。这些部分挂钩到 GUP 的各个部分，最显著的是缺页异常处理逻辑。

头文件 include/linux/mm.h 列出了导出的函数，如下所示，但我们将特别检查一个案例——__mm_populate()。这很重要，因为它是映射逻辑在调用 MAP_POPULATE 函数时用于缺页调入页面的函数：

```text
1645 /*
1646   * __mm_populate - populate and/or mlock pages within a range of address space
.
1647   *
1648   * This is used to implement mlock() and the MAP_POPULATE / MAP_LOCKED mmap
1649   * flags. VMAs must be already marked with the desired vm_flags, and
1650   * mmap_lock must not be held.
1651   */
1652 int __mm_populate(unsigned long start, unsigned long len, int ignore_errors)
1653 {
1654          struct mm_struct *mm = current->mm;
1655          unsigned long end, nstart, nend;
1656          struct vm_area_struct *vma = NULL;
1657          int locked = 0;
1658          long ret = 0;
1659
1660          end = start + len;
1661
1662          for (nstart = start; nstart < end; nstart = nend) {
1663                    /*
1664                   * We want to fault in pages for [nstart; end) address range.
1665                   * Find first corresponding VMA.
1666                     */
1667                  if (!locked) {
1668                          locked = 1;
1669                          mmap_read_lock(mm);
1670                          vma = find_vma(mm, nstart);
1671                  } else if (nstart >= vma->vm_end)
1672                          vma = vma->vm_next;
```

<!-- page: 619 -->

```text
1673                  if (!vma || vma->vm_start >= end)
1674                          break;
1675                    /*
1676                   * Set [nstart; nend) to intersection of desired address
1677                   * range with the first VMA. Also, skip undesirable VMA types.
1678                     */
1679                  nend = min(end, vma->vm_end);
1680                  if (vma->vm_flags & (VM_IO | VM_PFNMAP))
1681                          continue;
1682                  if (nstart < vma->vm_start)
1683                          nstart = vma->vm_start;
1684                    /*
1685                   * Now fault in a range of pages. populate_vma_page_range()
1686                   * double checks the vma flags, so that it won't mlock pages
1687                   * if the vma was already munlocked.
1688                     */
1689                  ret = populate_vma_page_range(vma, nstart, nend, &locked);
1690                  if (ret < 0) {
1691                          if (ignore_errors) {
1692                                  ret = 0;
1693                                  continue;       /* continue at next VMA */
1694                            }
1695                          break;
1696                    }
1697                  nend = nstart + ret * PAGE_SIZE;
1698                  ret = 0;
1699           }
1700          if (locked)
1701                  mmap_read_unlock(mm);
1702          return ret;     /* 0 or negative error code */
1703 }
Listing 8-61: mm/gup.c: __mm_populate()
```

此函数获取 struct mm_struct->mmap_lock 信号量的读锁，遍历每个 VMA，并通过 populate_vma_page_range() 在每个 VMA 中执行实际的页面缺页调入，注意对写时复制（Copy on Write, CoW）映射执行写缺页，将实际工作推迟给 __get_user_pages()：

```text
1515 /**
1516   * populate_vma_page_range() -  populate a range of pages in the vma.
1517   * @vma:   target vma
1518   * @start: start address
1519   * @end:   end address
1520   * @locked: whether the mmap_lock is still held
1521   *
1522   * This takes care of mlocking the pages too if VM_LOCKED is set.
1523   *
```

<!-- page: 620 -->

```text
1524   * Return either number of pages pinned in the vma, or a negative error
1525   * code on error.
1526   *
1527   * vma->vm_mm->mmap_lock must be held.
1528   *
1529   * If @locked is NULL, it may be held for read or write and will
1530   * be unperturbed.
1531   *
1532   * If @locked is non-NULL, it must held for read only and may be
1533   * released.  If it's released, *@locked will be set to 0.
1534   */
1535 long populate_vma_page_range(struct vm_area_struct *vma,
1536                  unsigned long start, unsigned long end, int *locked)
1537 {
1538          struct mm_struct *mm = vma->vm_mm;
1539          unsigned long nr_pages = (end - start) / PAGE_SIZE;
1540          int gup_flags;
1541          long ret;
1542
1543          VM_BUG_ON(!PAGE_ALIGNED(start));
1544          VM_BUG_ON(!PAGE_ALIGNED(end));
1545          VM_BUG_ON_VMA(start < vma->vm_start, vma);
1546          VM_BUG_ON_VMA(end   > vma->vm_end, vma);
1547          mmap_assert_locked(mm);
1548
1549           /*
1550           * Rightly or wrongly, the VM_LOCKONFAULT case has never used
1551           * faultin_page() to break COW, so it has no work to do here.
1552            */
1553          if (vma->vm_flags & VM_LOCKONFAULT)
1554                  return nr_pages;
1555
1556          gup_flags = FOLL_TOUCH;
1557           /*
1558           * We want to touch writable mappings with a write fault in order
1559           * to break COW, except for shared mappings because these don't COW
1560           * and we would not want to dirty them for nothing.
1561            */
1562          if ((vma->vm_flags & (VM_WRITE | VM_SHARED)) == VM_WRITE)
1563                  gup_flags |= FOLL_WRITE;
1564
1565           /*
1566           * We want mlock to succeed for regions that have any permissions
1567           * other than PROT_NONE.
1568            */
1569          if (vma_is_accessible(vma))
1570                  gup_flags |= FOLL_FORCE;
```

<!-- page: 621 -->

```text
1571
1572           /*
1573           * We made sure addr is within a VMA, so the following will
1574           * not result in a stack expansion that recurses back here.
1575            */
1576          ret = __get_user_pages(mm, start, nr_pages, gup_flags,
1577                                  NULL, NULL, locked);
1578          lru_add_drain();
1579          return ret;
1580 }
Listing 8-62: mm/gup.c: populate_vma_page_range()
```

我们不会对此进行过于深入的探讨，但这里的关键点在于应用了定制化的逻辑——在这里，我们始终触碰这些页，确保对写时复制映射执行缺页异常处理，并使用 FOLL_FORCE 以确保进程始终成功。最终，我们通过 lru_add_drain() 排空页簇批次，以确保页簇随后立即存在于 LRU 列表中（有关页簇批次的更多信息，请参见第 11.7 节）。

## 8.2 用户态内存操作 API

### 8.2.1 mlock()

mlock() 系统调用允许用户指定某些内存范围不得受到内存回收的影响，而是必须被固定（pinned）在内存中。这通过一个地址和一个长度参数来指定应用该策略的范围。

其实际结果是，指定范围内的页簇不会被放置在任何 LRU 列表上（在合成意义上，它们被放置在 LRU_UNEVICTABLE 列表上，但该列表在现实中并不存在，它只是一个标记，表示该页簇根本不应被放置在任何列表上）。有关更多细节，请参见第 11.2 节。

mlock2() 系统调用提供相同的功能，只是提供了一个 flags 参数，允许指定 MLOCK_ONFAULT 标志，表示该范围应被锁定，并且所有未来的映射一旦通过缺页异常进入内存，就应立即被锁定。

munlock() 系统调用用于反转此操作。除了这些之外，还有 mlockall() 和 munlockall() 系统调用，分别用于锁定和解锁系统中的所有内存。

mlockall() 系统调用可以指定标志，其中必须指定一个或多个标志——MCL_CURRENT，表示应锁定所有当前映射；MCL_FUTURE，表示应锁定所有未来映射；最后是 MCL_ONFAULT，它是 mlockall() 中 MLOCK_ONFAULT 的等效标志，导致对尚未驻留在内存中的映射在发生缺页异常时进行锁定。

默认情况下，以这种方式锁定内存会导致非驻留内存被填充并变为驻留状态，然后才被锁定。MLOCK_ONFAULT

<!-- page: 622 -->

和 MCL_ONFAULT 标志改变了这种行为，它们锁定所有驻留内存，并将锁定操作推迟到内存通过缺页异常进入内存时执行。

锁定功能通过在 struct vm_area_struct (VMA) 级别使用 VM_LOCKED 标志来实现，并利用页簇标志 PG_mlocked 和 PG_unevictable 来指示不应允许回收该内存。

mlock() 系统调用在 mlock() 中实现，如清单 8-63 所示。

```text
615  SYSCALL_DEFINE2(mlock, unsigned long, start, size_t, len)
616  {
617          return do_mlock(start, len, VM_LOCKED);
618  }
Listing 8-63: mm/mlock.c: mlock() System Call
```

mlock() 系统调用将实际的锁定机制委托给 do_mlock() 实现（如清单 8-66 所示），指定我们要对内存范围应用 VM_LOCKED，其结果是导致该范围内的所有内存都应用 PG_mlocked 和 PG_unevictable 标志，从而将它们从 LRU 列表中移除并防止内存回收。

mlock2() 系统调用类似，在 mlock2() 中实现，如清单 8-64 所示。

```text
620  SYSCALL_DEFINE3(mlock2, unsigned long, start, size_t, len, int, flags)
621  {
622          vm_flags_t vm_flags = VM_LOCKED;
623
624          if (flags & ~MLOCK_ONFAULT)
625                  return -EINVAL;
626
627          if (flags & MLOCK_ONFAULT)
628                  vm_flags |= VM_LOCKONFAULT;
629
630          return do_mlock(start, len, vm_flags);
631  }
Listing 8-64: mm/mlock.c: mlock2() System Call
```

mlock2() 系统调用的行为与 mlock() 系统调用类似，只是它额外检查 MLOCK_ONFAULT 标志（如果设置了除此之外的其他标志，也会引发错误），如果提供了该标志，则指定应向 do_mlock() 设置 VM_LOCKED 和 VM_LOCKONFAULT 两个标志（参见清单 8-66）。如果没有指定任何标志（即 flags 参数等于零），则只向 do_mlock() 提供 VM_LOCKED，系统调用的行为与 mlock() 系统调用完全相同。

munlock() 系统调用在 munlock() 中实现，如清单 8-65 所示。

<!-- page: 623 -->

```text
633  SYSCALL_DEFINE2(munlock, unsigned long, start, size_t, len)
634  {
635          int ret;
636
637          start = untagged_addr(start);
638
639          len = PAGE_ALIGN(len + (offset_in_page(start)));
640          start &= PAGE_MASK;
641
642          if (mmap_write_lock_killable(current->mm))
643                  return -EINTR;
644          ret = apply_vma_lock_flags(start, len, 0);
645          mmap_write_unlock(current->mm);
646
647          return ret;
648  }
Listing 8-65: mm/mlock.c: munlock() System Call
```

munlock() 系统调用首先获取提供的 start 地址的无标签地址等价物（这仅适用于本书范围之外的架构）。

### 整个范围都是页对齐的，因此该范围触及的所有基础页都将应用解锁操作。

随后获取并释放 struct mm_struct->mmap_lock 信号量的写锁，在临界区内使用 apply_vma_lock_flags() 函数（参见清单 8-68）来执行解锁操作，在 flags 参数中指定零值，以指示应清除任何锁定 VMA 标志（随之，底层页簇标志也会被更新以清除锁定标志，并将内存重新放回内存回收 LRU 列表）。

为了简洁起见，我们不会详细检查 mlockall() 和 munlockall() 系统调用的实现，因为它们是同一主题的变体。

```text
568  static __must_check int do_mlock(unsigned long start, size_t len, vm_flags_t
flags)
569  {
570          unsigned long locked;
571          unsigned long lock_limit;
572          int error = -ENOMEM;
573
574          start = untagged_addr(start);
575
576          if (!can_do_mlock())
577                  return -EPERM;
578
579          len = PAGE_ALIGN(len + (offset_in_page(start)));
580          start &= PAGE_MASK;
581
```

<!-- page: 624 -->

```text
582          lock_limit = rlimit(RLIMIT_MEMLOCK);
583          lock_limit >>= PAGE_SHIFT;
584          locked = len >> PAGE_SHIFT;
585
586          if (mmap_write_lock_killable(current->mm))
587                  return -EINTR;
588
589          locked += current->mm->locked_vm;
590          if ((locked > lock_limit) && (!capable(CAP_IPC_LOCK))) {
591                    /*
592                   * It is possible that the regions requested intersect with
593                   * previously mlocked areas, that part area in "mm->locked_vm"
594                   * should not be counted to new mlock increment count. So
check
595                   * and adjust locked count if necessary.
596                     */
597                  locked -= count_mm_mlocked_page_nr(current->mm,
598                                  start, len);
599           }
600
601          /* check against resource limits */
602          if ((locked <= lock_limit) || capable(CAP_IPC_LOCK))
603                  error = apply_vma_lock_flags(start, len, flags);
604
605          mmap_write_unlock(current->mm);
606          if (error)
607                  return error;
608
609          error = __mm_populate(start, len, 0);
610          if (error)
611                  return __mlock_posix_error_return(error);
612          return 0;
613  }
Listing 8-66: mm/mlock.c: do_mlock()
```

在 do_mlock() 中，我们首先获取一个无标签地址（对于本书涵盖的架构而言并不相关），然后通过 can_do_mlock() 执行简单的健全性检查，我们在清单 8-67 中对此进行了检查。

```text
40  bool can_do_mlock(void)
41  {
42          if (rlimit(RLIMIT_MEMLOCK) != 0)
43                  return true;
44          if (capable(CAP_IPC_LOCK))
45                  return true;
46          return false;
47  }
```

<!-- page: 625 -->

```text
Listing 8-67: mm/mlock.c: can_do_mlock()
```

在 can_do_mlock() 中，我们检查以确保 RLIMIT_MEMLOCK 资源限制未被设置为指示完全不能指定任何锁定，如果情况并非如此，我们可以继续执行。

然而，如果情况确实如此，我们还会检查进程是否具有 CAP_IPC_LOCK 能力，该能力会覆盖此限制，并赋予进程无论如何修改内存锁定的权限。

回到清单 8-66 中的 do_mlock()，如果这些基本检查失败，我们返回错误，然后调整指定范围的长度和起始位置，使其页对齐，从而确保涵盖包含指定范围的所有页。

我们尝试获取 struct mm_struct->mmap_lock 信号量的写锁，并仔细检查 RLIMIT_MEMLOCK 限制，如果进程具有 CAP_IPC_LOCK 能力，则覆盖该限制。

在所有检查通过后，调用 apply_vma_lock_flags() 函数（参见清单 8-68）来应用锁定标志。

释放锁后，整个范围被填充，即通过 __mm_populate() 缺页异常进入内存（参见清单 8-61 和第 8.1.9 节）。

重要的是，由 __mm_populate() 调用的 populate_vma_page_range()（参见清单 8-62）将跳过设置了 VM_LOCKONFAULT 标志的 VMA，因此这对通过设置 MLOCK_ONFAULT 的 mlock2() 锁定的范围没有影响。

我们在清单 8-68 中检查被调用的 apply_vma_lock_flags()，省略了调试断言。

```text
468  tatic int apply_vma_lock_flags(unsigned long start, size_t len,
469                                  vm_flags_t flags)
470  {
471          unsigned long nstart, end, tmp;
472          struct vm_area_struct *vma, *prev;
473          int error;
...
477          end = start + len;
478          if (end < start)
479                  return -EINVAL;
480          if (end == start)
481                  return 0;
482          vma = find_vma(current->mm, start);
483          if (!vma || vma->vm_start > start)
484                  return -ENOMEM;
485
486          prev = vma->vm_prev;
487          if (start > vma->vm_start)
488                  prev = vma;
489
490          for (nstart = start ; ; ) {
491                  vm_flags_t newflags = vma->vm_flags & VM_LOCKED_CLEAR_MASK;
```

<!-- page: 626 -->

```text
492
493                  newflags |= flags;
494
495                  /* Here we know that  vma->vm_start <= nstart < vma->vm_end.
*/
496                  tmp = vma->vm_end;
497                  if (tmp > end)
498                          tmp = end;
499                  error = mlock_fixup(vma, &prev, nstart, tmp, newflags);
500                  if (error)
501                          break;
502                  nstart = tmp;
503                  if (nstart < prev->vm_end)
504                          nstart = prev->vm_end;
505                  if (nstart >= end)
506                          break;
507
508                  vma = prev->vm_next;
509                  if (!vma || vma->vm_start != nstart) {
510                          error = -ENOMEM;
511                          break;
512                    }
513           }
514          return error;
515  }
Listing 8-68: mm/mlock.c: apply_vma_lock_flags()
```

apply_vma_lock_flags() 函数首先检查溢出和空范围，然后尝试通过 find_vma()（参见第 4 章的清单 4-24）找到结束于指定范围起始位置之后的第一个 VMA，如果指定起始位置之后不存在 VMA，或者找到的 VMA 起始位置在此之后（两者均指示范围无效），则返回错误。

然后我们遍历指定范围内的每个 VMA，清除由 VM_LOCKED_CLEAR_MASK 指定的锁定标志（定义为 VM_LOCKED 和 VM_LOCKONFAULT 的按位补码），然后应用指定的标志。

以这种方式操作允许同一函数用于锁定和解锁内存范围。

我们将 tmp 指定为当前 VMA 的结束位置或正在修改的整个范围，以先出现者为准，然后调用 mlock_fixup() 来执行繁重的工作。

在此之后，如果出现错误，我们退出，在正确考虑 mlock_fixup() 可能在合并期间修改 prev 这一事实之前，重置所有内容以便进行下一次迭代，或者如果迭代完成，则退出，并处理范围内下一个 VMA 无效的情况。

<!-- page: 627 -->

mlock_fixup() 函数处理由于应用新的 VMA 锁定标志（这些标志会被正确设置）而导致的 VMA 拆分/合并，然后通过 mlock_vma_pages_range() 设置页簇级标志。

为了简洁起见，我们将不会详细检查这些函数。

### 8.2.2 mprotect()

mprotect() 系统调用允许用户更改描述一段虚拟内存的保护标志，例如调整该内存范围是否允许读、写或执行访问（以及一些架构/栈特定的标志）。

mprotect() 系统调用最终会调用 do_mprotect_pkey() 来执行修改，该函数遵循典型的模式：在通过 mprotect_fixup() 相应地拆分/合并虚拟内存区域（VMA）之前，先进行检查以确保指定的范围是有效的。

由于 mprotect() 的行为相对直接，但篇幅较长且与本文探讨的其他用户内存操作函数类似，因此我们不会详细检查其内核实现。

### 8.2.3 mremap()

mremap() 系统调用允许扩展、缩小和/或重新定位进程虚拟地址空间（即 VMA 的）中现有的内存映射。

默认情况下，如果没有足够的空闲空间来执行该操作，此操作将失败（例如，当 VMA 需要扩展到的范围的上部已经存在另一个 VMA 时，扩展该 VMA 会失败）。

然而，存在一个 flags 字段，允许指定 MREMAP_MAYMOVE，这允许移动 VMA，此时指向先前映射内存范围的指针将失效。

但是，如果用户要求保留原始映射，则可以使用 MREMAP_DONTUNMAP 标志（如果是这样，必须与 MREMAP_MAYMOVE 标志一起使用）。这只对私有匿名映射有效，结果是原始映射被保留但被清零，即现在指向零页，从而在读取时提供零值，并在写入时导致新的缺页异常。

最后，MREMAP_FIXED 标志允许传入一个额外的参数，其中必须指定一个页对齐的固定地址，以指示内存映射应重新定位到的位置。如果指定了此标志，则还必须同时提供 MREMAP_MAYMOVE。

mremap() 系统调用的内核实现在 mremap() 中非常精细，因为它必须考虑许多不同的情况，因此为了简洁起见，我们不会详细检查它。

<!-- page: 628 -->

### 8.2.4 madvise()

madvise() 系统调用用于修改内存范围的属性（提供“建议”）。它被视为建议性的，因为通过此 API 可以操纵的是广义上影响性能的事项。

因此，通常不保证所请求的操作一定会被执行。

内核暴露此功能的原因是，用户可能比内核拥有更多关于该内存范围预期用途的知识。

我们在清单 8-69 中检查用户态接口。

```text
int madvise(void *addr, size_t length, int advice);
```

清单 8-69: madvise() 用户 API

与所有内核内存接口一样，此操作以页为粒度，因此地址必须按页对齐（否则会产生 -EINVAL 错误），并且长度将向上舍入到页大小。

该函数的行为取决于在 advice 字段中指定了哪个标志。这指定了一个决定 madvise() 将执行何种操作的单一标志：

MADV_RANDOM 指示内存区域将被随机访问，因此应执行最少的预读和预读后操作。设置 VM_RAND_READ VMA 标志。与 MADV_NORMAL 和 MADV_SEQUENTIAL 标志互斥。

MADV_SEQUENTIAL 指示内存区域将被顺序访问，因此激进的预读是合适的。设置 VM_RAND_READ VMA 标志。与 MADV_NORMAL 和 MADV_RANDOM 标志互斥。

```text
MADV_NORMAL Undoes any previously applied MADV_RANDOM or MADV_SEQUENTIAL in a
```

内存区域。

MADV_WILLNEED 如果内存范围是匿名的，则换入该范围内的所有内存，并添加一个 LRU 排水操作，以便任何不在 LRU 批次中的页簇都能被放置到其相应的 LRU 向量中。如果该范围是共享内存（shmem）映射，则同样换入内存。如果内存是文件支持的，则触发对整个范围的预读。有关预读的更多详细信息，请参阅第 9 章和第 9.7 节。这相当于在文件上调用 posix_fadvise() 并指定 POSIX_FADV_WILLNEED。

MADV_DONTNEED 解除整个内存范围的映射，即移除所有页表映射，并丢弃底层页簇的反向映射（从而减少 _mapcount）。这是一个破坏性操作——如果内存是匿名的，则不会将其换出，数据将丢失。如果它是文件支持的且为脏页，则不会立即回写到磁盘。对于被 mlock() 锁定的内存，此操作将失败。底层的 VMA 不会被调整，因此如果再次访问此内存，后备存储将被缺页异常换入（尽管对于匿名页

<!-- page: 629 -->

它将是零页）。此操作用于用户态释放其未来可能需要但现在已知不需要的内存。

```text
MADV_DONTNEED_LOCKED The same as MADV_DONTNEED, however it will also remove
```

mlock() 过的内存的映射。

MADV_FREE（仅限匿名内存）将内存范围标记为延迟释放。这将推迟清除内存的操作，直到内存回收时，但会优先处理此操作。如果内存被交换出去，则映射将被直接移除。如果它在交换缓存中（详见第 12 章），则缓存将被释放。

MADV_REMOVE（仅限文件后备）从文件映射中移除页簇，本质上是在指定范围的映射中“打一个洞”，该范围将被映射到零页。这要求映射是共享且可写的，内存不能被锁定，并且文件系统必须支持 fallocate() 模式 FALLOC_FL_PUNCH_HOLE。

MADV_DONTFORK 指示当进程 fork 时，内存范围不得复制到子进程中。设置 VM_DONTCOPY VMA 标志。

MADV_DOFORK 反转 MADV_DONTFORK 操作的效果，并清除 VM_DONTCOPY VMA 标志。如果设置了 VM_IO VMA 标志，则操作失败。

MADV_WIPEONFORK（仅限匿名内存）标记内存应在 fork 时被清除。内存必须是私有的，即非共享的。设置 VM_WIPEONFORK VMA 标志。

```text
MADV_KEEPONFORK (Anonymous only) Reverses the MADV_WIPEONFORK action.
```

MADV_HWPOISON 是内核中内存故障功能的一部分。

将内存标记为仿佛被硬件损坏，作为一种故障注入形式。本书不涉及此内容。

MADV_SOFT_OFFLINE 是内核中内存故障功能的一部分。通过软件手段将内存从常规使用中移除，仿佛其正在被下线。本书不涉及此内容。

MADV_MERGEABLE 是内核相同页合并（KSM）功能的一部分，指示该内存范围是 KSM 的良好目标。本书不涉及此内容。

```text
MADV_UNMERGEABLE Reverses the MADV_MERGEABLE action.
```

MADV_HUGEPAGE 标记内存范围适合透明大页（THP）合并。通常，除非 /sys/kernel/mm/transparent_hugepage/enabled 可调参数设置为 madvise，否则不需要此操作。大页不在本书范围内。

MADV_NOHUGEPAGE 标记内存范围不适合合并到 THP 中。大页不在本书范围内。

MADV_DONTDUMP 标记内存，使其不会出现在核心转储中。设置

```text
the VM_DONTDUMP VMA flag.
```

MADV_DODUMP 反转 MADV_DONTDUMP 操作，但对于拥有 VM_SPECIAL 位图中标志的非 hugetlb VMA，此操作无效。

<!-- page: 630 -->

MADV_COLD 使内存范围内的页处于非活动状态，导致它们在内存压力下更有可能很快被回收。这用于标记那些不太可能很快被使用的内存。

MADV_PAGEOUT MADV_COLD 的更强版本——立即直接回收该范围内的内存。

MADV_POPULATE_READ 通过 GUP 函数 faultin_vma_page_range() 立即故障引入（Fault-in）内存范围，该函数通过访问内存但不写入来触发，即不会激活写时复制。

```text
MADV_POPULATE_WRITE Similar to MADV_POPULATE_READ, only triggering write faults,
```

即仅在必要时触发写时复制事件。

请注意，除了 madvise() 系统调用外，还有一个 process_madvise() 系统调用，它允许你为远程进程提供内存建议。

madvise() 系统调用在 madvise() 中实现，而 process_madvise() 系统调用在 process_madvise() 中实现。两者最终都调用 do_madvise()，我们在清单 8-70 中对其进行考察（省略了超出范围的块设备热插拔和内存故障逻辑，以及移除与 x86-64 无关的地址标记）。

```text
1371 int do_madvise(struct mm_struct *mm, unsigned long start, size_t len_in, int
behavior)
1372 {
1373          unsigned long end;
1374          int error;
1375          int write;
1376          size_t len;
...
1381          if (!madvise_behavior_valid(behavior))
1382                  return -EINVAL;
1383
1384          if (!PAGE_ALIGNED(start))
1385                  return -EINVAL;
1386          len = PAGE_ALIGN(len_in);
1387
1388          /* Check to see whether len was rounded up from small -ve to zero */
1389          if (len_in && !len)
1390                  return -EINVAL;
1391
1392          end = start + len;
1393          if (end < start)
1394                  return -EINVAL;
1395
1396          if (end == start)
1397                  return 0;
...
1404          write = madvise_need_mmap_write(behavior);
```

<!-- page: 631 -->

```text
1405          if (write) {
1406                  if (mmap_write_lock_killable(mm))
1407                          return -EINTR;
1408          } else {
1409                  mmap_read_lock(mm);
1410           }
...
1413          error = madvise_walk_vmas(mm, start, end, behavior,
1414                          madvise_vma_behavior);
...
1416          if (write)
1417                  mmap_write_unlock(mm);
1418           else
1419                  mmap_read_unlock(mm);
1420
1421          return error;
1422 }
Listing 8-70: mm/madvise.c: do_madvise()
```

我们可以看到，在 do_madvise()（清单 8-70）中，无论请求的操作是什么，我们都通过 madvise_behavior_valid()（我们在清单 8-71 中对其进行考察）确保行为有效，并确保起始地址是页对齐的，如果这两个检查中的任何一个失败，则返回 EINVAL 错误代码。

此外，我们执行一些检查，以确保指定的范围值不会大到导致溢出，并且如果范围结果为空，我们简单地指示操作成功。

```text
1131 static bool
1132 madvise_behavior_valid(int behavior)
1133 {
1134          switch (behavior) {
1135          case MADV_DOFORK:
1136          case MADV_DONTFORK:
1137          case MADV_NORMAL:
1138          case MADV_SEQUENTIAL:
1139          case MADV_RANDOM:
1140          case MADV_REMOVE:
1141          case MADV_WILLNEED:
1142          case MADV_DONTNEED:
1143          case MADV_DONTNEED_LOCKED:
1144          case MADV_FREE:
1145          case MADV_COLD:
1146          case MADV_PAGEOUT:
1147          case MADV_POPULATE_READ:
1148          case MADV_POPULATE_WRITE:
1149 #ifdef CONFIG_KSM
1150          case MADV_MERGEABLE:
```

<!-- page: 632 -->

```text
1151          case MADV_UNMERGEABLE:
1152 #endif
1153 #ifdef CONFIG_TRANSPARENT_HUGEPAGE
1154          case MADV_HUGEPAGE:
1155          case MADV_NOHUGEPAGE:
1156 #endif
1157          case MADV_DONTDUMP:
1158          case MADV_DODUMP:
1159          case MADV_WIPEONFORK:
1160          case MADV_KEEPONFORK:
1161 #ifdef CONFIG_MEMORY_FAILURE
1162          case MADV_SOFT_OFFLINE:
1163          case MADV_HWPOISON:
1164 #endif
1165                  return true;
1166
1167          default:
1168                  return false;
1169           }
1170 }
Listing 8-71: mm/madvise.c: madvise_behavior_valid()
```

这确保了指定的 madvise 标志是有效的（即已知的标志），并且如果指定了特定功能的标志，则该功能必须在内核配置中启用。

然后我们调用 madvise_need_mmap_write() 来确定正在执行的操作是否需要获取 struct mm_struct->mmap_lock 读写信号量以进行写入。其余操作只需获取读锁，以确保遍历的 VMA 在整个过程中保持稳定（有关此关键锁的更多详细信息，请参阅第 4 章中的第 4.3.4 节）。我们在清单 8-72 中考察此函数。

```text
45  /*
46   * Any behaviour which results in changes to the vma->vm_flags needs to
47   * take mmap_lock for writing. Others, which simply traverse vmas, need
48   * to only take it for reading.
49   */
50  static int madvise_need_mmap_write(int behavior)
51  {
52          switch (behavior) {
53          case MADV_REMOVE:
54          case MADV_WILLNEED:
55          case MADV_DONTNEED:
56          case MADV_DONTNEED_LOCKED:
57          case MADV_COLD:
58          case MADV_PAGEOUT:
59          case MADV_FREE:
60          case MADV_POPULATE_READ:
```

<!-- page: 633 -->

```text
61          case MADV_POPULATE_WRITE:
62                  return 0;
63          default:
64                  /* be safe, default to 1. list exceptions explicitly */
65                  return 1;
66           }
67  }
Listing 8-72: mm/madvise.c: madvise_need_mmap_write()
```

为了保守起见并避免在没有足够锁的情况下执行写入，除非像此处列出的命令那样明确将读锁列入白名单，否则该函数假定需要锁。

一旦确定是否需要锁，我们就获取该锁，并使用 madvise_walk_vmas()（我们在清单 8-73 中对其进行考察）执行所需的行为，该函数进而使用 madvise_vma_behavior() 访问每个 VMA 并执行所需的操作。

```text
1193 static
1194 int madvise_walk_vmas(struct mm_struct *mm, unsigned long start,
1195                        unsigned long end, unsigned long arg,
1196                        int (*visit)(struct vm_area_struct *vma,
1197                                     struct vm_area_struct **prev, unsigned long
start,
1198                                     unsigned long end, unsigned long arg))
1199 {
1200          struct vm_area_struct *vma;
1201          struct vm_area_struct *prev;
1202          unsigned long tmp;
1203          int unmapped_error = 0;
1204
1205           /*
1206           * If the interval [start,end) covers some unmapped address
1207           * ranges, just ignore them, but return -ENOMEM at the end.
1208           * - different from the way of handling in mlock etc.
1209            */
1210          vma = find_vma_prev(mm, start, &prev);
1211          if (vma && start > vma->vm_start)
1212                  prev = vma;
1213
1214          for (;;) {
1215                  int error;
1216
1217                  /* Still start < end. */
1218                  if (!vma)
1219                          return -ENOMEM;
1220
1221                  /* Here start < (end|vma->vm_end). */
1222                  if (start < vma->vm_start) {
```

<!-- page: 634 -->

```text
1223                          unmapped_error = -ENOMEM;
1224                          start = vma->vm_start;
1225                          if (start >= end)
1226                                  break;
1227                    }
1228
1229                  /* Here vma->vm_start <= start < (end|vma->vm_end) */
1230                  tmp = vma->vm_end;
1231                  if (end < tmp)
1232                          tmp = end;
1233
1234                  /* Here vma->vm_start <= start < tmp <= (end|vma->vm_end). */
1235                  error = visit(vma, &prev, start, tmp, arg);
1236                  if (error)
1237                          return error;
1238                  start = tmp;
1239                  if (prev && start < prev->vm_end)
1240                          start = prev->vm_end;
1241                  if (start >= end)
1242                          break;
1243                  if (prev)
1244                          vma = prev->vm_next;
1245                  else    /* madvise_remove dropped mmap_lock */
1246                          vma = find_vma(mm, start);
1247           }
1248
1249          return unmapped_error;
1250 }
Listing 8-73: mm/madvise.c: madvise_walk_vmas()
```

madvise_walk_vmas() 函数遍历指定范围内的所有 VMA，并对每个 VMA 执行 visit() 函数。如果在任何阶段发现间隙，返回的错误值将被设置为 ENOMEM，但该操作仍会在范围内的所有有效 VMA 上执行。

我们首先使用 find_vma_prev() 来定位第一个 struct vm_area_struct->vm_end 超过 start 的 VMA，并定位前一个 VMA（如果存在的话）。

如果起始地址超过了所定位 VMA 的开头，我们将 prev 设置为同一个 VMA，因为 prev 旨在跟踪范围开始之前的第一个 VMA。

然后我们进入一个循环，在遍历指定范围内的 VMA 时更新 start。

如果找不到任何 VMA，这表明 start 超出了已映射 VMA 的范围，因此我们简单地返回 ENOMEM 并退出，因为不可能再有更多的 VMA 可供检查。

由于 find_vma_prev()（以及它调用的 find_vma()，我们在第 4 章的 Listing 4-24 中对其进行了考察）找到的是第一个结束地址超过

<!-- page: 635 -->

指定地址的 VMA，这可能导致返回一个起始地址位于该地址之后的 VMA。

madvise_walk_vmas() 通过检查这种情况来解决此问题，将错误条件标记为 ENOMEM（因为我们跨越了一个间隙），并将 start 重置为该 VMA 的起始位置。如果这超过了指定范围的结束位置，则范围无效，没有更多的 VMA 可供检查，我们退出。

然后我们将 tmp 设置为当前 VMA 的结束位置（或范围的结束位置，取较小者），从而获得我们需要在其上应用 visit() 函数的 VMA 内的范围，并调用它。如果此操作出现错误，我们返回该错误值。

请注意，我们传递了一个指向 prev 值的指针，如果调用者使用该值，它将被更新。

在此时，我们将 start 重置为 tmp 值，这是当前检查的 VMA 的排他边界，因此将位于我们刚刚检查的 VMA 的末尾之后。

由于 prev 值可能会被调用者更新为刚刚检查的 VMA，并且可能发生了 VMA 合并，这可能将该 VMA 与其后的一个 VMA 合并，因此我们必须考虑 start 值位于 prev 结束位置之前的情况，并将其调整为该 VMA 的排他结束值。

我们检查是否已完成遍历（由 start 等于或超过 end 指示），如果是，则退出循环。

最后，我们要么使用 prev（如果存在）来定位下一个要检查的 VMA，要么如果不可用，则使用 find_vma()（参见 Listing 4-24）来定位下一个 VMA。

有关 VMA 遍历的更多信息，请参见第 4 章的 Section 4.4.5。在使用 madvise() 系统调用时，madvise_walk_vmas() 函数将被调用，其中 visit 设置为 madvise_vma_behavior()，我们在 Listing 8-74 中对其进行了考察。

可能提供给 madvise_walk_vmas() 的另一个函数是 madvise_vma_anon_name()，然而这是由 prctl() 在设置 PR_SET_VMA_ANON_NAME 时调用的，因此不在本文讨论范围内。

```text
987  /*
988   * Apply an madvise behavior to a region of a vma.  madvise_update_vma
989   * will handle splitting a vm area into separate areas, each area with its own
990   * behavior.
991   */
992  static int madvise_vma_behavior(struct vm_area_struct *vma,
993                                  struct vm_area_struct **prev,
994                                  unsigned long start, unsigned long end,
995                                  unsigned long behavior)
996  {
997          int error;
998          struct anon_vma_name *anon_name;
999          unsigned long new_flags = vma->vm_flags;
1000
1001          switch (behavior) {
```

<!-- page: 636 -->

```text
1002          case MADV_REMOVE:
1003                  return madvise_remove(vma, prev, start, end);
1004          case MADV_WILLNEED:
1005                  return madvise_willneed(vma, prev, start, end);
1006          case MADV_COLD:
1007                  return madvise_cold(vma, prev, start, end);
1008          case MADV_PAGEOUT:
1009                  return madvise_pageout(vma, prev, start, end);
1010          case MADV_FREE:
1011          case MADV_DONTNEED:
1012          case MADV_DONTNEED_LOCKED:
1013                  return madvise_dontneed_free(vma, prev, start, end, behavior);
1014          case MADV_POPULATE_READ:
1015          case MADV_POPULATE_WRITE:
1016                  return madvise_populate(vma, prev, start, end, behavior);
1017          case MADV_NORMAL:
1018                  new_flags = new_flags & ~VM_RAND_READ & ~VM_SEQ_READ;
1019                  break;
1020          case MADV_SEQUENTIAL:
1021                  new_flags = (new_flags & ~VM_RAND_READ) | VM_SEQ_READ;
1022                  break;
1023          case MADV_RANDOM:
1024                  new_flags = (new_flags & ~VM_SEQ_READ) | VM_RAND_READ;
1025                  break;
1026          case MADV_DONTFORK:
1027                  new_flags |= VM_DONTCOPY;
1028                  break;
1029          case MADV_DOFORK:
1030                  if (vma->vm_flags & VM_IO)
1031                          return -EINVAL;
1032                  new_flags &= ~VM_DONTCOPY;
1033                  break;
1034          case MADV_WIPEONFORK:
1035                  /* MADV_WIPEONFORK is only supported on anonymous memory. */
1036                  if (vma->vm_file || vma->vm_flags & VM_SHARED)
1037                          return -EINVAL;
1038                  new_flags |= VM_WIPEONFORK;
1039                  break;
1040          case MADV_KEEPONFORK:
1041                  new_flags &= ~VM_WIPEONFORK;
1042                  break;
1043          case MADV_DONTDUMP:
1044                  new_flags |= VM_DONTDUMP;
1045                  break;
1046          case MADV_DODUMP:
1047                  if (!is_vm_hugetlb_page(vma) && new_flags & VM_SPECIAL)
1048                          return -EINVAL;
```

<!-- page: 637 -->

```text
1049                  new_flags &= ~VM_DONTDUMP;
1050                  break;
1051          case MADV_MERGEABLE:
1052          case MADV_UNMERGEABLE:
1053                  error = ksm_madvise(vma, start, end, behavior, &new_flags);
1054                  if (error)
1055                          goto out;
1056                  break;
1057          case MADV_HUGEPAGE:
1058          case MADV_NOHUGEPAGE:
1059                  error = hugepage_madvise(vma, &new_flags, behavior);
1060                  if (error)
1061                          goto out;
1062                  break;
1063           }
1064
1065          anon_name = anon_vma_name(vma);
1066          anon_vma_name_get(anon_name);
1067          error = madvise_update_vma(vma, prev, start, end, new_flags,
1068                                         anon_name);
1069          anon_vma_name_put(anon_name);
1070
1071 out:
1072           /*
1073           * madvise() returns EAGAIN if kernel resources, such as
1074           * slab, are temporarily unavailable.
1075            */
1076          if (error == -ENOMEM)
1077                  error = -EAGAIN;
1078          return error;
1079 }
Listing 8-74: mm/madvise.c: madvise_vma_behavior()
```

我们不会深入探讨 madvise_vma_behavior() 支持的每种行为（behaviour）的细节，但请注意，如果在某些情况下 VMA 被修改，且这些情况并未委托给辅助函数来完全执行请求的操作，我们将调用 madvise_update_vma() 以在 VMA 中应用更改，我们将在清单 8-75 中对此进行考察。

```text
133  /*
134   * Update the vm_flags on region of a vma, splitting it or merging it as
135   * necessary.  Must be called with mmap_sem held for writing;
136   * Caller should ensure anon_name stability by raising its refcount even when
137   * anon_name belongs to a valid vma because this function might free that vma.
138   */
139  static int madvise_update_vma(struct vm_area_struct *vma,
140                                struct vm_area_struct **prev, unsigned long
start,
```

<!-- page: 638 -->

```text
141                                unsigned long end, unsigned long new_flags,
142                                struct anon_vma_name *anon_name)
143  {
144          struct mm_struct *mm = vma->vm_mm;
145          int error;
146          pgoff_t pgoff;
147
148          if (new_flags == vma->vm_flags && anon_vma_name_eq(anon_vma_name(vma),
anon_name)) {
149                  *prev = vma;
150                  return 0;
151           }
152
153          pgoff = vma->vm_pgoff + ((start - vma->vm_start) >> PAGE_SHIFT);
154          *prev = vma_merge(mm, *prev, start, end, new_flags, vma->anon_vma,
155                            vma->vm_file, pgoff, vma_policy(vma),
156                            vma->vm_userfaultfd_ctx, anon_name);
157          if (*prev) {
158                  vma = *prev;
159                  goto success;
160           }
161
162          *prev = vma;
163
164          if (start != vma->vm_start) {
165                  if (unlikely(mm->map_count >= sysctl_max_map_count))
166                          return -ENOMEM;
167                  error = __split_vma(mm, vma, start, 1);
168                  if (error)
169                          return error;
170           }
171
172          if (end != vma->vm_end) {
173                  if (unlikely(mm->map_count >= sysctl_max_map_count))
174                          return -ENOMEM;
175                  error = __split_vma(mm, vma, end, 0);
176                  if (error)
177                          return error;
178           }
179
180  success:
181           /*
182           * vm_flags is protected by the mmap_lock held in write mode.
183            */
184          vma->vm_flags = new_flags;
185          if (!vma->vm_file) {
186                  error = replace_anon_vma_name(vma, anon_name);
```

<!-- page: 639 -->

```text
187                  if (error)
188                          return error;
189           }
190
191          return 0;
192  }
Listing 8-75: mm/madvise.c: madvise_update_vma()
```

madvise_update_vma() 函数假定只有标志（flags）或匿名 VMA 名称可能会发生变化，因此首先检查这两者中是否有任何一个发生了变化——如果没有，我们无需执行任何操作并退出。

否则，我们需要确定是否可以将该 VMA 与其紧邻的前一个或后一个 VMA 进行合并。这是通过 VMA 合并（VMA merging）完成的，如果合并失败，则当被修改的范围不与 VMA 的整个长度对齐时，需要拆分该 VMA（请记住，VMA 的定义是具有相同的特性，因此如果 VMA 的标志或名称被更改，这意味着需要一个新的 VMA）。

VMA 的合并由 vma_merge() 执行，我们从第 5.1.1 节和第 5 章的清单 ?? 开始对此进行探讨。VMA 拆分由 __split_vma() 处理，我们在同一章的清单 5-47 和第 5.1.4 节中对此进行了探讨。

至此，我们已经探讨了 madvise() 系统调用实现的一般结构，为了简洁起见，未深入探讨各种操作的详细实现。然而，探讨 madvise_vma_behavior() 引用的函数以及清单 8-74 中显示的函数，将表明这些操作是如何实现的。
