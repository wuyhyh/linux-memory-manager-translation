<!-- page: 552 -->

<!-- src: P0552-01..P0552-03; chapter number and split title combined from PDF -->
# 第 8 章 操作用户态内存

<!-- src: P0552-04 -->
在许多情况下，内核和用户态都需要操作用户态内存。本章首先考察内核完成这一任务的方式，即直接访问用户内存（uaccess）和获取用户页（Get User Pages，GUP）机制；然后讨论若干用于操作用户态内存属性的用户态 API：`mremap()`、`madvise()`、`mlock()` 和 `mprotect()`。

<!-- src: P0552-05 -->
## 8.1 从内核访问用户内存

<!-- src: P0552-06 -->
内核有时需要访问用户态内存。这远没有访问内核内存那么直接：后者只需通过 `__pa()`、`__va()`、`virt_to_folio()` 等函数，使用直接映射（或内核文本映射）来寻址，而且只需考虑内核内部的同步。

<!-- src: P0552-07a; paragraph continues on next physical page -->
相比之下，用户态映射远没有这么容易访问：每个映射都有独立的页表；若需要确定与之关联的页簇，就必须遍历这些页表；它们也可能在任何时候被用户态访问

<!-- page: 553 -->

<!-- src: P0552-07b; continuation of paragraph -->
和操作；随着用户态进程映射或解除映射内存，映射甚至可能在操作过程中从我们脚下完全消失。

<!-- src: P0553-01 -->
内核中有两个不同的部分使内核能够访问用户内存：用户访问（简称 uaccess）和获取用户页（GUP）接口。我们将分别考察。

<!-- src: P0553-02 -->
用户访问函数供当前进程在内核模式下使用，以尽力在内核内存和用户内存之间传送数据；它们不尝试获取任何锁，也不调整任何引用计数。

<!-- src: P0553-03 -->
与此不同，GUP 可以固定页簇（即递增底层页簇的引用计数，使其在解除固定前不会被释放），可以选择返回页簇和 VMA 对象，并允许细粒度控制整个操作如何执行。

<!-- src: P0553-04 -->
### 8.1.1 用户访问

<!-- src: P0553-05 -->
许多内核系统调用从用户态映射读取数据，或向其写入数据。这些操作在当前进程的上下文中、以其内核模式执行。因此，如果指定的用户态虚拟地址有效，其用户态映射要么已经就位，要么可以按需触发缺页处理以建立映射（即该地址会在某个 VMA 中标为有效）。

<!-- src: P0553-06 -->
uaccess 功能利用这一点，从内核模式执行一种经过极为仔细编排、针对该场景定制的 `memcpy()`。

<!-- src: P0553-07 -->
这样做的根本问题，也是绝不能在内核中直接访问用户内存的原因，是源于内核模式而未经处理的缺页异常通常无法恢复，因而会导致内核 oops。

<!-- src: P0553-08 -->
注意，从内核访问用户态内存时，如果发生缺页异常且得到了正确处理（即通过缺页处理建立映射），整个过程就像内存由用户态触发缺页而建立映射一样。缺页处理逻辑详见第 6 节。

<!-- src: P0553-09 -->
不过，一些内核函数被赋予特殊标记，允许它们发生缺页异常。它们使用所谓的“异常表”标出内核虚拟内存中允许访问的区域，并提供如何从错误中恢复的信息。

<!-- src: P0553-10 -->
关键的用户访问函数 `copy_from_user()` 和 `copy_to_user()` 正是使用这一机制执行这些操作。下面分别查看：

<!-- src: P0553-11; Listing 8-1; exact source code -->
```text
148  static __always_inline unsigned long __must_check
149  copy_from_user(void *to, const void __user *from, unsigned long n)
150  {
151          if (check_copy_size(to, n, false))
152                  n = _copy_from_user(to, from, n);
153          return n;
154  }
```

<!-- src: P0553-12 -->
清单 8-1：`include/linux/uaccess.h`：`copy_from_user()`

<!-- src: P0553-13; Listing 8-2 begins; exact source code -->
```text
156  static __always_inline unsigned long __must_check
```

<!-- page: 554 -->

<!-- src: P0554-01; Listing 8-2 continued; exact source code -->
```text
157  copy_to_user(void __user *to, const void *from, unsigned long n)
158  {
159          if (check_copy_size(from, n, true))
160                  n = _copy_to_user(to, from, n);
161          return n;
162  }
```

<!-- src: P0554-02 -->
清单 8-2：`include/linux/uaccess.h`：`copy_to_user()`

<!-- src: P0554-03 -->
注意，`__must_check` 是编译器指令：若未使用返回值，就产生警告。`__user` 是静态分析标记，用来断言传入的指针指向用户态。

<!-- src: P0554-04 -->
两个函数都以 `from` 和 `to` 分别指定源缓冲区和目标缓冲区，`n` 指定要复制的字节数；返回值表示未能复制的字节数。返回值非零通常意味着发生了缺页异常，因此可作为错误指示：结果为零表示操作成功，否则表示失败。失败时，末尾未复制的字节会被清零。

<!-- src: P0554-05 -->
这两个函数的实际实现分别由 `_copy_from_user()` 和 `_copy_to_user()` 提供。它们是否内联取决于体系结构；但在本书聚焦的 x86-64 上，并不内联。下面查看：

<!-- src: P0554-06; Listing 8-3; exact source code; PDF text layer wraps signature -->
```text
10  unsigned long _copy_from_user(void *to, const void __user *from, unsigned long
n)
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
```

<!-- src: P0554-07 -->
清单 8-3：`lib/usercopy.c`：`_copy_from_user()`

<!-- src: P0554-08; Listing 8-4 begins; exact source code; PDF text layer wraps signature -->
```text
26  unsigned long _copy_to_user(void __user *to, const void *from, unsigned long n
)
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

<!-- src: P0555-01; Listing 8-4 continued; exact source code -->
```text
36  }
```

<!-- src: P0555-02 -->
清单 8-4：`lib/usercopy.c`：`_copy_to_user()`

<!-- src: P0555-03; extractor misclassified ordinary text as heading -->
注意：

<!-- src: P0555-04 -->
- `might_fault()` 用于内核锁和原子上下文休眠的调试，仅在配置了 `CONFIG_PROVE_LOCKING` 或 `CONFIG_DEBUG_ATOMIC_SLEEP` 时才有意义。

<!-- src: P0555-05 -->
- `should_fail_usercopy()` 属于故障注入逻辑（仅在配置了 `CONFIG_FAULT_INJECTION_USERCOPY` 时才有意义），不在本书讨论范围内。

<!-- src: P0555-06 -->
- `instrument_copy_from_user()` 和 `instrument_copy_to_user()` 供 KASAN 和 KCSAN 使用；两者均不在本书讨论范围内。

<!-- src: P0555-07 -->
`access_ok()` 宏判断指定地址能否用于用户态访问。在 x86-64 上，它使用通用的 `__access_ok()` 处理函数，后者仅检查地址是否低于允许的最大用户态虚拟地址 `TASK_SIZE_MAX`。

<!-- src: P0555-08; extractor misclassified ordinary text as heading -->
主要工作留给这两个函数的 `raw` 版本。下面查看：

<!-- src: P0555-09; Listing 8-5; exact source code -->
```text
49  static __always_inline __must_check unsigned long
50  raw_copy_from_user(void *dst, const void __user *src, unsigned long size)
51  {
52          return copy_user_generic(dst, (__force void *)src, size);
53  }
```

<!-- src: P0555-10 -->
清单 8-5：`arch/x86/include/asm/uaccess_64.h`：`raw_copy_from_user()`

<!-- src: P0555-11; Listing 8-6; exact source code -->
```text
55  static __always_inline __must_check unsigned long
56  raw_copy_to_user(void __user *dst, const void *src, unsigned long size)
57  {
58          return copy_user_generic((__force void *)dst, src, size);
59  }
```

<!-- src: P0555-12 -->
清单 8-6：`arch/x86/include/asm/uaccess_64.h`：`raw_copy_to_user()`

<!-- src: P0555-13 -->
注意，`__force` 是静态分析提示，对普通构建没有影响；它表示不应检查该指针的地址空间一致性。

<!-- src: P0555-14; extractor misclassified ordinary text as heading -->
这两个函数都调用实际执行复制的 `copy_user_generic()`：

<!-- src: P0555-15; Listing 8-7 begins; exact source code -->
```text
27  static __always_inline __must_check unsigned long
28  copy_user_generic(void *to, const void *from, unsigned len)
29  {
30          unsigned ret;
31
32           /*
```

<!-- page: 556 -->

<!-- src: P0556-01; Listing 8-7 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0556-02 -->
清单 8-7：`arch/x86/include/asm/uaccess_64.h`：`copy_user_generic()`

<!-- src: P0556-03 -->
这段 x86-64 专有例程根据可用的 CPU 特性，调用不同的汇编例程执行实际复制。为简洁起见，我们只考察其中的 `copy_user_enhanced_fast_string()`：

<!-- src: P0556-04; Listing 8-8 begins; exact source code; PDF text layer wraps instruction -->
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

<!-- src: P0557-01; Listing 8-8 continued; exact source code -->
```text
174          _ASM_EXTABLE_CPY(1b, 12b)
175  SYM_FUNC_END(copy_user_enhanced_fast_string)
```

<!-- src: P0557-02 -->
清单 8-8：`arch/x86/lib/copy_user_64.S`：`copy_user_enhanced_fast_string()`

<!-- src: P0557-03 -->
实际如何复制不在讨论范围内；这里只需观察到，它直接操作给定地址，没有进一步的抽象。这里的关键是调用汇编宏 `_ASM_EXTABLE_CPY()`。该宏在编译时指定：异常表应包含标号 1 处指令（实际执行复制的指令）的地址；如果执行这条指令期间发生未处理的缺页异常，就从标号 12 处恢复执行。这个操作通过 `_ASM_EXTABLE_TYPE()` 完成：

<!-- src: P0557-04; Listing 8-9; exact source code -->
```text
135  # define _ASM_EXTABLE_TYPE(from, to, type)                      \
136          .pushsection "__ex_table","a" ;                         \
137          .balign 4 ;                                             \
138          .long (from) - . ;                                      \
139          .long (to) - . ;                                        \
140          .long type ;                                            \
141          .popsection
```

<!-- src: P0557-05 -->
清单 8-9：`arch/x86/include/asm/asm.h`：`_ASM_EXTABLE_TYPE()`

<!-- src: P0557-06 -->
这会在异常表中建立一个 `struct exception_table_entry` 类型的条目，以相对于异常表条目的偏移保存允许发生异常的地址（此处记为 `from`）及修复地址（此处记为 `to`），从而节省空间。

<!-- src: P0557-07 -->
如果在读取或写入的内存范围内发生缺页异常，并得到成功处理，操作就如同在用户态执行一样继续。若访问了无效地址，或缺页处理期间出现其他错误，则会得到特殊处理。

<!-- src: P0557-08 -->
在 x86-64 上，判断内核模式中的无效缺页异常是否可处理，还是应导致内核 oops（进而可能使系统锁死）的函数是 `kernelmode_fixup_or_oops()`。略去无关细节后：

<!-- src: P0557-09; Listing 8-10 begins; exact source code -->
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

<!-- src: P0558-01; Listing 8-10 continued; exact source code -->
```text
760          page_fault_oops(regs, error_code, address);
761  }
```

<!-- src: P0558-02 -->
清单 8-10：`arch/x86/mm/fault.c`：`kernelmode_fixup_or_oops()`

<!-- src: P0558-03 -->
该函数调用 `fixup_exception()`，检查引发异常的地址是否在异常表中被引用；若在，则执行修复。若不在，就调用 `page_fault_oops()`。

<!-- src: P0558-04; extractor misclassified ordinary text as heading -->
下面查看这个函数：

<!-- src: P0558-05; Listing 8-11; exact source code; PDF text layer wraps signature -->
```text
205  int fixup_exception(struct pt_regs *regs, int trapnr, unsigned long error_code
,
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
```

<!-- src: P0558-06 -->
清单 8-11：`arch/x86/mm/extable.c`：`fixup_exception()`

<!-- src: P0558-07 -->
这里的关键函数是 `search_exception_tables()`：它在内核、模块及 BPF 的各个异常表中搜索引发异常的地址。对于 uaccess，关键的是由 `search_kernel_exception_table()` 搜索的内核表；该函数又调用 `search_extable()` 完成主要工作。

<!-- src: P0558-08; extractor misclassified ordinary text as heading -->
它对异常表按地址执行二分查找，并通过 `ex_to_insn()` 从保存的相对地址得到引发异常的指令：

<!-- src: P0558-09; Listing 8-12 code; exact source code -->
```text
18  static inline unsigned long ex_to_insn(const struct exception_table_entry *x)
19  {
20          return (unsigned long)&x->insn + x->insn;
21  }
```

<!-- page: 559 -->

<!-- src: P0559-01 -->
清单 8-12：`lib/extable.c`：`ex_to_insn()`

<!-- src: P0559-02 -->
它以异常表条目的位置为基点加上偏移，得到正确的地址，以便与引发异常的地址比较。

<!-- src: P0559-03 -->
找到条目后，调用 `ex_handler_copy()` 执行修复。该函数又调用 `ex_handler_fault()`，后者调用 `ex_handler_default()`，最终通过 `ex_fixup_addr()` 修正引发异常的指令指针：

<!-- src: P0559-04; Listing 8-13; exact source code -->
```text
26  static inline unsigned long
27  ex_fixup_addr(const struct exception_table_entry *x)
28  {
29          return (unsigned long)&x->fixup + x->fixup;
30  }
```

<!-- src: P0559-05 -->
清单 8-13：`arch/x86/mm/extable.c`：`ex_fixup_addr()`

<!-- src: P0559-06 -->
这里同样使用相对偏移，让指令指针指向指定的修复地址，从而使缺页异常得以清除。由于并非所有字节都已复制，函数会返回非零值，调用方因此能够判断发生了错误。

<!-- src: P0559-07 -->
在内核与用户空间之间复制内存时，如果源或目标用户态缓冲区已有内核虚拟地址，就使用 `copy_from_user_page()` 和 `copy_to_user_page()`。

<!-- src: P0559-08 -->
这些函数仔细执行缓存操作，以保证在经直接映射访问内存可能导致用户态不一致的体系结构上，恰当地使缓存行失效。这不适用于 x86-64。

<!-- src: P0559-09 -->
### 8.1.2 获取用户页（GUP）

<!-- src: P0559-10 -->
获取用户页（Get User Pages，GUP）接口由一组函数组成，用于在内核中遍历用户态映射，并且在大多数情况下固定底层页簇（递增引用计数，使其无法被释放）。其中大多数函数导出供驱动使用。

<!-- src: P0559-11 -->
固定内存时，GUP 函数取得与指定用户内存范围相关的一组 `struct page` 对象；在某些情况下，还可选择取得一组 `struct vm_area_struct` 对象。

<!-- src: P0559-12 -->
注意，这里不讨论大页（所有相关讨论留给专门章节），也不讨论 DAX 等非常具体的特性。

<!-- src: P0559-13 -->
GUP 还可用于固定页以外的操作，例如通过缺页处理建立页映射、将页标记为脏页，或对页执行各种检查。这些功能通常由专门的辅助函数导出，我们将在 8.1.9 节简要考察。

<!-- src: P0559-14 -->
GUP 如何处理输入的内存范围由 GUP 标志决定；我们很快会逐个查看这些标志。首先，看看核心 GUP API 及其辅助函数：

<!-- page: 560 -->

<!-- src: P0560-01 -->
表 8-1：核心 GUP 函数

<!-- src: P0560-02; table checked against PDF; original page snapshot retained -->
| GUP 函数 | 必须持有 `mmap_lock`？ | 设置 `FOLL_GET`？ | 设置 `FOLL_PIN`？* | 设置 `FOLL_TOUCH`？ | 必须输出 `pages`？ | 可输出 `vmas`？ |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| `get_user_pages()` | • | 若设置 `pages` |  | • | 若设置 `FOLL_GET` | • |
| `pin_user_pages()` | • |  | • |  | • | • |
| `get_user_pages_unlocked()` |  | 若设置 `pages` |  | • | 若设置 `FOLL_GET` |  |
| `pin_user_pages_unlocked()` |  |  | • |  | • |  |
| `get_user_pages_fast()` |  | • |  |  |  |  |
| `get_user_pages_fast_only()` |  | • |  |  |  |  |
| `pin_user_pages_fast()` |  |  | • |  | • |  |
| `pin_user_pages_fast_only()` |  |  | • |  | • |  |
| `get_user_pages_remote()` | • | 若设置 `pages` |  | • | 若设置 `FOLL_GET` | • |
| `pin_user_pages_remote()` | • |  | • | • | • | • |

![PDF 物理页 560 的表 8-1 原页快照](../images/page-0560-vector-snapshot.png)

<!-- src: P0560-03; source table footnote -->
\* 并允许使用 `FOLL_LONGTERM`。

<!-- src: P0560-04 -->
我们很快会解释 `FOLL_GET`、`FOLL_PIN` 和 `FOLL_LONGTERM` 的含义。只有 `_remote()` 变体允许访问当前运行进程以外的进程的 `mm_struct`；而只有部分函数，尤其是要求持有 `mmap_lock` 读信号量的函数，会返回 VMA 数组。

<!-- src: P0560-05 -->
这些核心函数的大部分参数相同，另有一些参数只属于特定函数。逐项查看：

<!-- src: P0560-06 -->
- `start`（全部函数）：按页对齐的起始虚拟地址。

<!-- src: P0560-07 -->
- `nr_pages`（全部函数）：要处理的基本页数量。

<!-- src: P0560-08 -->
- `gup_flags`（全部函数）：GUP 标志，用于改变内存的遍历方式、所执行的操作及其他行为。

<!-- src: P0560-09 -->
- `pages`（全部函数）：指向可选输出数组的指针，数组元素为与映射页相关的 `struct page` 对象（至少须有 `nr_pages` 个条目）。所有使用 `FOLL_GET` 或 `FOLL_PIN` 的函数都应指定此参数，以便之后有对象可以解除固定。不过，`get_user_pages_fast()` 和 `get_user_pages_fast_only()` 并不强制这一要求。

<!-- src: P0560-10 -->
- `vmas`（`get_user_pages[_remote]()`、`pin_user_pages[_remote]()`）：指向可选输出数组的指针，数组元素为 `struct vm_area_struct` 对象（至少须有 `nr_pages` 个条目）。支持该参数的 GUP 函数要求调用方持有 `struct mm_struct->mmap_lock` 读信号量；锁一旦释放，这些 VMA 就不再有效。因此，若 `_remote` 变体要求返回 VMA，就不能指定 `locked` 参数（参见下面对该参数的说明）。

<!-- src: P0560-11 -->
- `mm`（`get_user_pages_remote()`、`pin_user_pages_remote()`）：指定在哪个进程地址空间执行 GUP 操作的 `struct mm_struct` 对象。

<!-- src: P0560-12a; list item continues on next physical page; extractor misclassified as code -->
- `locked`（`get_user_pages_remote()`、`pin_user_pages_remote()`）：指向可选输出布尔值的指针，表示是否因 `VM_FAULT_RETRY` 而释放了 `mmap_lock` 读

<!-- page: 561 -->

<!-- src: P0560-12b; continuation of list item -->
  信号量。如果指定了该参数，就不能使用 `vmas` 参数，因为锁一旦释放，VMA 就不再有效。

<!-- src: P0561-01 -->
所有函数都返回已应用操作的基本页数量；如果发生错误，则返回负错误码。

<!-- src: P0561-02 -->
### 8.1.3 固定页簇

<!-- src: P0561-03 -->
固定用户态内存的页簇，就是递增底层页簇的引用计数，保证在解除固定前不会释放它们。匿名内存和文件后备内存都可以这样处理。

<!-- src: P0561-04 -->
页簇被固定，并不能保证返回时其用户态映射仍然存在，甚至不能保证它从用户态角度看仍有任何意义。因此，能够给出的最强保证只是：这些页簇曾经在某一时刻有效。相关背景详见“固定用户页”文档。

<!-- src: P0561-05 -->
固定页簇有两种方式：`FOLL_GET` 只能通过 `get_*()` 函数族使用；`FOLL_PIN` 则仅由 `pin_*()` 函数使用，而且这些函数无条件使用它。两种操作都要求指定输出参数 `pages`，以返回 `struct page` 对象。

<!-- src: P0561-06 -->
前者只是递增底层页簇的引用计数，以确保它不会释放，并要求使用者调用 `folio_put()` 或 `put_page()` 递减引用计数。后者使用另一种称为 GUP 固定的方式（下文将讨论）实现相同目的，必须通过 `unpin_user_page()`、`unpin_user_pages()`、`unpin_user_pages_dirty_lock()` 或 `unpin_user_page_range_dirty_lock()` 解除固定。

<!-- src: P0561-07 -->
选择使用哪种接口时，标准如下*：

<!-- src: P0561-08 -->
- 在用户内存访问持续时间很短时使用 `get_*_user_pages*()`：即所有操作都在持有 `mmap_lock` 的固定期间执行（或根本不固定）。可以操作数据（例如 `__access_remote_vm()`），也可以只操作 `struct page`／`struct folio` 或 `struct vm_area_struct`（VMA）元数据。注意，锁释放后，这些内存仍会受到回收、迁移影响，也可能在 `fork()` 时变成写时复制映射。

<!-- src: P0561-09 -->
- 若内存需要固定超过持有 `mmap_lock` 的时间，则使用 `pin_*_user_pages*()`。内存可以短暂保持固定，以便执行某项操作（例如 DMA 回写）；也可以长期固定，此时应指定 `FOLL_LONGTERM` 标志，以防止内存碎片化（这会将内存迁移到不可移动页块，详见下文）。无论哪种情况，该内存都不能被回收，也不能在 `fork()` 时变为写时复制映射；任何已有的写时复制映射即使只读，也会立即解除共享。

<!-- src: P0561-10; source footnote -->
\* 关于这一点，“固定用户页”文档提供了更多细节。

<!-- page: 562 -->

<!-- src: P0562-01 -->
`pin_*()` 函数的主要使用者是利用用户态内存执行 DMA* 操作的例程；其他最终会接触页簇数据的使用者，如直接 I/O，也使用这类函数。

<!-- src: P0562-02; original grammar is broken -->
进行这一检查，是为了让内核其他部分判断这些页簇是否可能用于 DMA，或其数据是否可能以其他方式被操作。检查由 `folio_maybe_dma_pinned()` 和 `page_maybe_dma_pinned()` 执行。进行检查的场合包括：

<!-- src: P0562-03; extractor misclassified final word as code -->
- **内存回收**：`shrink_page_list()` 跳过以这种方式标记的页簇，不回收它们。

<!-- src: P0562-04 -->
- **procfs**：`/proc/$pid/clear_refs` 在用于清除软脏位时，会在 `clear_soft_dirty()` 调用的 `pte_is_pinned()` 中使用这一检查。结果是 GUP 固定的页簇会被跳过（也取决于其他条件）。

<!-- src: P0562-05 -->
- **反向映射，清除匿名独占状态**：`page_try_share_anon_rmap()` 使用该检查；当页簇可能即将共享时，该函数试图去掉其匿名独占标志。如果页簇已由 GUP 固定，就不会执行这一操作。

<!-- src: P0562-06 -->
- **派生，避免对 GUP 固定页执行写时复制**：`page_try_dup_anon_rmap()` 使用 `page_needs_cow_for_dma()`。若页簇已由 GUP 固定，该函数返回错误码。最重要的使用场合是最终经 `copy_page_range()`（由 `dup_mmap()` 调用）进入的派生逻辑，它借此强制执行复制。大页逻辑也以相同方式使用它。

<!-- src: P0562-07 -->
使用 `FOLL_PIN` 时，`mm_set_has_pinned_flag()` 会在 `struct mm_struct` 上设置 `MMF_HAS_PINNED` 标志，并在该 `mm_struct` 的整个生命周期内保留它；为提高效率，上述 `page_needs_cow_for_dma()` 将它用作提前退出的条件。

<!-- src: P0562-08 -->
GUP 固定页簇的固定和解除固定情况由 `/proc/vmstat` 中的 `nr_foll_pin_acquired` 与 `nr_foll_pin_released` 统计项跟踪。

<!-- src: P0562-09 -->
非复合页簇实际由 `try_grab_page()` 或 `try_grab_folio()` 固定。两种情况下，`FOLL_GET` 都使每个固定页簇的引用计数加 1；而 `FOLL_PIN` 则使每个固定页簇的计数增加 `GUP_PIN_COUNTING_BIAS`。解除 `FOLL_PIN` 固定时，最终调用执行相反操作的 `gup_put_folio()`。

<!-- src: P0562-10; superscript restored from PDF image -->
这里，`FOLL_PIN` 的引用计数增减量都乘以 `GUP_PIN_COUNTING_BIAS`，其值规定为 `2¹⁰`。这个数值既便于调试时一眼辨认，也不太可能使原有引用计数的变化难以判断，因此易于识别。

<!-- src: P0562-11 -->
不过，对于复合页簇，第二个子页上有足够空间保存精确的 GUP 固定计数 `compound_pincount`，可通过 `compound_pincount_ptr()` 或 `folio_pincount_ptr()` 访问。下面的 `folio_maybe_dma_pinned()` 展示了其用法：

<!-- src: P0562-12; source footnote -->
\* DMA 即直接内存访问（Direct Memory Access），指设备无需经 CPU 处理内存访问，就能直接读取或写入内存的能力。

<!-- page: 563 -->

<!-- src: P0563-01; Listing 8-14; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0563-02 -->
清单 8-14：`include/linux/mm.h`：`folio_maybe_dma_pinned()`

<!-- src: P0563-03; extractor misclassified ordinary text as heading -->
注意这里对引用计数溢出的谨慎处理。

<!-- page: 564 -->

<!-- src: P0564-01 -->
与 `FOLL_PIN` 密切相关、且只有设置了它才能使用的标志是 `FOLL_LONGTERM`。这是一个提示，表示该映射会无限期存在，而且其数据在使用期间很可能被操作。

<!-- src: P0564-02 -->
使用 `FOLL_LONGTERM` 时，会通过 `is_longterm_pinnable_page()` 检查每个页簇能否长期固定（即不在 `ZONE_MOVABLE` 中，且没有其他使其无法长期保留的原因）；若不能，就解除固定。快速路径在 `try_grab_folio()` 中检查，其他路径在 `check_and_migrate_movable_pages()` 中检查。

<!-- src: P0564-03 -->
它还会执行额外检查，以顾及 GUP 固定内存的预期用途。例如，标记为 DAX 的 VMA 不允许使用这种模式：DAX 即绕过页缓存的直接访问，不在本书讨论范围内。

<!-- src: P0564-04 -->
### 8.1.4 遍历标志

<!-- src: P0564-05 -->
实际如何处理这些映射由 `gup_flags` 字段决定，具体通过以 `FOLL_` 为前缀、在 `include/linux/mm.h` 中声明的“遍历”标志控制。逐项查看：

<!-- src: P0564-06 -->
- `FOLL_GET`：两个核心固定标志之一，详见上一节关于固定的说明。

<!-- src: P0564-07 -->
- `FOLL_PIN`：两个核心固定标志之一，详见上一节关于固定的说明。

<!-- src: P0564-08 -->
- `FOLL_LONGTERM`：提示经 GUP 固定的页簇会有较长生命周期，详见上一节关于固定的说明。

<!-- src: P0564-09; extractor misclassified list item as code -->
- `FOLL_TOUCH`：在 `follow_page_pte()` 和 `follow_pfn_pte()` 中，通过 `pte_mkyoung()` 设置页簇的 `PG_accessed` 标志；如果还设置了 `FOLL_WRITE`，也会将其标为脏页（见下文对该标志的说明）。`get_user_pages()`、`__get_user_pages_remote()`（因而也包括 `get_user_pages_remote()` 和 `pin_user_pages_remote()`）以及 `get_user_pages_unlocked()` 会隐式设置它。

<!-- src: P0564-10 -->
- `FOLL_HWPOISON`：遍历内存范围时，如果在缺页处理期间发现硬件中毒内存（即被硬件标为不可用），就让 `vm_fault_to_errno()` 明确返回 `-EHWPOISON`，而非 `-EFAULT`。仅供 KVM 虚拟化逻辑使用。

<!-- src: P0564-11 -->
- `FOLL_DUMP`：顾名思义，用于 `get_dump_page()` 中的核心转储功能，不过也用于其他地方。该标志检查不可用页簇最终是否会导致对零页的引用，并阻止通过缺页处理建立这些页的映射。`no_page_table()` 和 `follow_page_pte()` 中会检查它。

<!-- src: P0564-12 -->
- `FOLL_FORCE`：覆盖 VMA 的 `VM_READ` 和 `VM_WRITE` 标志，允许访问任何 VMA。`can_follow_write_pte()` 和 `check_vma_flags()` 中会检查它。该标志功能很强，也很危险，应谨慎而少量使用。`ptrace` 通常用它访问原本不可访问的内存。

<!-- page: 565 -->

<!-- src: P0565-01 -->
- `FOLL_NOWAIT`：表示不应释放 `mmap_lock`，重试缺页异常时也不应等待。它对应 `FAULT_FLAG_RETRY_NOWAIT` 标志。若指定了它，还隐含设置 `FAULT_FLAG_ALLOW_RETRY`。`faultin_page()` 中会检查该标志。它对缺页处理的影响详见第 6 节。

<!-- src: P0565-02 -->
- `FOLL_NOFAULT`：表示不应通过缺页处理建立内存映射；如果本来需要触发缺页，就应返回 `-EFAULT` 错误。`faultin_page()` 中会检查它。

<!-- src: P0565-03 -->
- `FOLL_MIGRATION`：若页表映射无效，则调用迁移逻辑，不立即尝试通过缺页处理建立页簇映射；若还指定了 `FOLL_NOFAULT`，也不立即返回错误，而是尝试等待迁移中的页簇就位。内核同页合并（KSM）功能使用该标志；此功能不在本书讨论范围内。

<!-- src: P0565-04 -->
- `FOLL_REMOTE`：表示在远程 `mm_struct` 上执行 GUP 操作。由 `get_user_pages_remote()` 和 `pin_user_pages_remote()` 设置。设置后，`check_vma_flags()` 调用的体系结构专有访问检查会启用远程访问；缺页异常也会带上 `FAULT_FLAG_REMOTE` 标志。

<!-- src: P0565-05 -->
- `FOLL_ANON`：要求固定的只能是匿名页簇。`check_vma_flags()` 中会检查该标志；若 VMA 不是匿名的（由 `vma_is_anonymous()` 判断），就返回 `-EFAULT`。

<!-- src: P0565-06 -->
- `FOLL_SPLIT_PMD`：用于大页功能，使 PMD 层的大页拆分为基本页。`make_device_exclusive_range()` 使用它，并从 `follow_pmd_mask()` 调用 `split_huge_pmd()`。为保持篇幅简洁，此处刻意不涉及 GUP 中的大页逻辑；页拆分的更多说明见大页支持一章。

<!-- src: P0565-07 -->
- `FOLL_WRITE`：检查内存范围是否可写，并通过缺页处理建立映射；如果 `FOLL_FORCE` 覆盖了权限检查，则无论如何都继续。若还指定 `FOLL_TOUCH`，则在 `follow_page_pte()` 或 `follow_pfn_pte()` 中设置页表脏标志。

<!-- src: P0565-08 -->
- `FOLL_NUMA`：如果某个页映射表明正在对其映射的内存执行 NUMA 平衡，就把它当作未映射，以触发缺页异常（NUMA 平衡详见 NUMA 一章）。`follow_page_pte()` 和 `follow_pmd_mask()` 中会检查此标志。除指定 `FOLL_FORCE` 的情况外，`__get_user_pages()` 总会设置它。

<!-- src: P0565-09 -->
- `FOLL_TRIED`：对应缺页标志 `FAULT_FLAG_TRIED`；通过缺页处理建立页映射时，若 `mmap_lock` 已释放（表示发生 `VM_FAULT_RETRY` 或 `VM_FAULT_COMPLETED`），就设置它，并在 `__get_user_pages_locked()` 中重试缺页处理。

<!-- src: P0565-10 -->
- `FOLL_FAST_ONLY`：由 `get_user_pages_fast_only()` 和 `pin_user_pages_fast_only()` 设置。如果需要触发缺页异常，它阻止这些函数回退到非快速版本。

<!-- page: 566 -->

<!-- src: P0566-01; Figure 8-1 checked against PDF page snapshot; extracted labels are contained in the image -->
![图 8-1：GUP 函数及快速、慢速调用路径的原页图像](../images/page-0566-vector-snapshot.png)

<!-- src: P0566-02 -->
图 8-1：GUP 函数

<!-- src: P0566-03; extractor misclassified ordinary text as heading -->
注意：

<!-- src: P0566-04; source figure legend symbol lost in text extraction; original image retained -->
- 图中一种标记表示非静态 GUP 函数。

<!-- src: P0566-05; source figure legend symbol lost in text extraction; original image retained -->
- 图中另一种标记表示关键函数。

<!-- src: P0566-06 -->
### 8.1.5 GUP 函数

<!-- src: P0566-07 -->
我们将沿图 8-1 的各条代码路径逐一考察，了解获取用户页功能的逻辑实际上如何运作。

<!-- src: P0566-08 -->
所有 GUP 函数都走两条关键代码路径之一：`_fast()` 函数经过 `lockless_pages_from_mm()`，非快速函数则经过 `__get_user_pages_locked()`。先来看非快速 GUP 函数：

<!-- src: P0566-09; Listing 8-15 begins; exact source code -->
```text
2229 /**
```

<!-- page: 567 -->

<!-- src: P0567-01; Listing 8-15 continued; exact source code -->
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
```

<!-- src: P0567-02 -->
清单 8-15：`mm/gup.c`：`get_user_pages()`

<!-- src: P0567-03 -->
调用此函数时必须已持有 `mmap_lock` 读信号量。它先检查标志是否符合 `get_*()` 核心函数的要求，再设置 `FOLL_TOUCH`，调用 `__gup_longterm_locked()` 完成主要工作。下面查看检查函数 `is_valid_gup_flags()`：

<!-- src: P0567-04; Listing 8-16 begins; exact source code -->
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

<!-- src: P0568-01; Listing 8-16 continued; exact source code -->
```text
2105          return true;
2106 }
```

<!-- src: P0568-02 -->
清单 8-16：`mm/gup.c`：`is_valid_gup_flags()`

<!-- src: P0568-03; extractor misclassified ordinary text as heading -->
这强制规定：`FOLL_PIN` 和 `FOLL_LONGTERM` 标志只能由 `pin_*()` 函数设置。

<!-- src: P0568-04; extractor misclassified ordinary text as heading -->
下面查看 `pin_user_pages()` 变体：

<!-- src: P0568-05; Listing 8-17; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0568-06 -->
清单 8-17：`mm/gup.c`：`pin_user_pages()`

<!-- src: P0568-07 -->
该函数检查 `FOLL_GET` 未被设置，然后设置 `FOLL_PIN`，再次调用共用的 `__gup_longterm_locked()` 完成主要工作。

<!-- src: P0568-08; extractor misclassified ordinary text as heading -->
下面查看远程变体 `get_user_pages_remote()`：

<!-- page: 569 -->

<!-- src: P0569-01; Listing 8-18 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0570-01; Listing 8-18 continued; exact source code -->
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
```

<!-- src: P0570-02 -->
清单 8-18：`mm/gup.c`：`get_user_pages_remote()`

<!-- src: P0570-03 -->
该函数也通过 `is_valid_gup_flags()` 检查标志是否符合 `get_*()` 这一组 GUP 函数的要求，然后调用共用的远程函数 `__get_user_pages_remote()`。

<!-- src: P0570-04; extractor misclassified ordinary text as heading -->
下面查看对应的固定页变体 `pin_user_pages_remote()`：

<!-- src: P0570-05; Listing 8-19 begins; exact source code -->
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

<!-- src: P0571-01; Listing 8-19 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0571-02 -->
清单 8-19：`mm/gup.c`：`pin_user_pages_remote()`

<!-- src: P0571-03 -->
该函数检查无效的 `FOLL_GET` 未被设置、已指定 `pages`，随后设置 `FOLL_PIN`，调用共用的远程函数 `__get_user_pages_remote()`。

<!-- src: P0571-04; extractor misclassified ordinary text as heading -->
现在查看这个函数：

<!-- src: P0571-05; Listing 8-20 begins; exact source code; PDF text layer wraps signature -->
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

<!-- src: P0572-01; Listing 8-20 continued; exact source code -->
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
```

<!-- src: P0572-02 -->
清单 8-20：`mm/gup.c`：`__get_user_pages_remote()`

<!-- src: P0572-03 -->
如果设置了 `FOLL_LONGTERM`，该函数调用 `__gup_longterm_locked()`；否则调用 `__get_user_pages_locked()`。两种情况下都会设置 `FOLL_TOUCH` 和 `FOLL_REMOTE`，分别表示应将页簇标记为已访问，以及正在访问远程 `mm_struct`。

<!-- src: P0572-04; extractor misclassified ordinary text as heading -->
此函数和此前考察的其他函数都引用 `__gup_longterm_locked()`，所以现在来看它（`__get_user_pages_locked()` 稍后讨论）：

<!-- src: P0572-05; Listing 8-21 begins; exact source code; PDF text layer wraps expression -->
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

<!-- src: P0573-01; Listing 8-21 continued; exact source code -->
```text
2081                          break;
2082                  rc = check_and_migrate_movable_pages(rc, pages, gup_flags);
2083          } while (!rc);
2084          memalloc_pin_restore(flags);
2085
2086          return rc;
2087 }
```

<!-- src: P0573-02 -->
清单 8-21：`mm/gup.c`：`__gup_longterm_locked()`

<!-- src: P0573-03 -->
注意，所有对 `__get_user_pages_locked()` 的调用都将 `locked` 参数传为 `NULL`。这意味着，如果页簇需要通过缺页处理建立映射，就不能在释放 `mmap_lock` 后进行重试。

<!-- src: P0573-04 -->
若未设置 `FOLL_LONGTERM`，只需调用 `__get_user_pages_locked()`；若设置了该标志，则先调用 `memalloc_pin_save()`，设置进程分配标志 `PF_MEMALLOC_PIN`。

<!-- src: P0573-05 -->
`current_gfp_context()` 使用此标志，为该进程的所有物理分配屏蔽 `__GFP_MOVABLE` 分配标志；这意味着因缺页异常而建立的页簇将来自不可移动内存的页块。循环结束后，通过 `memalloc_pin_restore()` 再次清除该标志。

<!-- src: P0573-06 -->
每次循环迭代中，如果未能固定任何页簇（没有向前推进），或发生错误，就直接以相应结果退出。否则调用 `check_and_migrate_movable_pages()`；略去不在讨论范围内的大页和设备一致性内存页代码后，见下文：

<!-- src: P0573-07; Listing 8-22 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0574-01; Listing 8-22 continued; exact source code; PDF text layer wraps expression -->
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
```

<!-- src: P0574-02 -->
清单 8-22：`mm/gup.c`：`check_and_migrate_movable_pages()` 取得可移动页

<!-- src: P0574-03; source says nonmovable folios where movable is expected -->
该函数用于确定实际上有多少页簇可以长期固定；若有页簇不能，就先将它们全部解除固定，再尝试迁移所有不可移动页簇。

<!-- src: P0574-04 -->
该函数有三种可能的返回值：`nr_pages`，即传入的页簇数量（也就是 `__get_user_pages_locked()` 能够固定的数量）；迁移成功时返回 0；发生错误时返回负数。

<!-- src: P0574-05 -->
因此，若页簇迁移成功，就在下一轮循环中再次尝试固定它们。

<!-- src: P0574-06 -->
该函数的第一部分试图确定有多少页簇需要迁移，将它们放入 `movable_page_list`，并执行以下步骤（只考察各个不同的页簇）：

<!-- src: P0574-07 -->
1. 通过 `folio_is_longterm_pinnable()` 检查页簇能否长期固定；若能，就检查下一个页簇。

<!-- src: P0574-08 -->
2. 如果页簇尚不在 LRU 上，即仍位于等待列入 LRU 的页簇批次中，就触发 LRU 排空（见 11.7.12 节）。在本次迭代中只执行一次，以限制这一高成本操作的发生频率。

<!-- page: 575 -->

<!-- src: P0575-01 -->
3. 通过 `folio_isolate_lru()`* 尝试隔离页簇（将其从所有现有 LRU 链表中移除）；如果隔离失败（即该页簇在排空后变成非 LRU 页簇），就递增 `isolation_error_count`。

<!-- src: P0575-02; extractor misclassified list item as heading -->
4. 将页簇追加到 `movable_page_list`，并更新统计数据。

<!-- src: P0575-03 -->
如果这一过程中没有发现任何未通过 `folio_is_longterm_pinnable()` 检查的页簇，就直接返回 `nr_pages`，表示未执行任何操作。否则继续解除固定。

<!-- src: P0575-04; extractor misclassified intro as code -->
下面查看 `folio_is_longterm_pinnable()`：

<!-- src: P0575-05; Listing 8-23; exact source code -->
```text
1565 static inline bool folio_is_longterm_pinnable(struct folio *folio)
1566 {
1567          return is_longterm_pinnable_page(&folio->page);
1568 }
```

<!-- src: P0575-06 -->
清单 8-23：`include/linux/mm.h`：`folio_is_longterm_pinnable()`

<!-- src: P0575-07; extractor misclassified ordinary text as heading -->
它调用 `is_longterm_pinnable_page()`；略去不在讨论范围内的 CMA 处理后：

<!-- src: P0575-08; Listing 8-24; exact source code -->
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
```

<!-- src: P0575-09 -->
清单 8-24：`include/linux/mm.h`：`is_longterm_pinnable_page()`

<!-- src: P0575-10 -->
默认情况下，零页可以固定，因为它本来就不会移动。设备一致性内存（不在本书讨论范围内）绝对不能固定。最后只剩下 `is_zone_movable_page()`：

<!-- src: P0575-11; Listing 8-25 code; exact source code -->
```text
811  static inline bool is_zone_movable_page(const struct page *page)
812  {
813          return page_zonenum(page) == ZONE_MOVABLE;
814  }
```

<!-- src: P0575-12; source footnote -->
\* `folio_isolate_lru()` 的更多说明见内存回收一章；总体而言，它会将页从当前 LRU 链表中取出，以便转移到另一条链表。LRU 概念详见 11.2 节。

<!-- page: 576 -->

<!-- src: P0576-01 -->
清单 8-25：`include/linux/mmzone.h`：`is_zone_movable_page()`

<!-- src: P0576-02 -->
对于检查的大多数页，是否需要迁移到不可移动页块，取决于它们是否位于 `ZONE_MOVABLE`。

<!-- src: P0576-03; extractor misclassified ordinary text as heading -->
在 `movable_page_list` 中建立可移动页链表后，就开始尝试迁移它们：

<!-- src: P0576-04; Listing 8-26; exact source code; PDF text layer wraps signature -->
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
```

<!-- src: P0576-05 -->
清单 8-26：`mm/gup.c`：`check_and_migrate_movable_pages()` 解除固定

<!-- src: P0576-06 -->
首先，放弃调用 `__get_user_pages_locked()` 时取得的每个页引用；若页是经 GUP 固定的，就通过 `unpin_user_page()` 解除固定。接下来要迁移这些页，而迁移要求它们不再被固定。

<!-- page: 577 -->

<!-- src: P0577-01 -->
如果至少有一些页需要移动，就调用 `migrate_pages()` 执行迁移（其工作方式详见迁移一章）。最后，如果迁移出错，就通过 `putback_movable_pages()` 将页放回原处。

<!-- src: P0577-02; heading and prose merged in extraction; separated by PDF layout -->
#### 8.1.5.1 未加锁的 GUP 函数

<!-- src: P0577-03 -->
我们已经考察 GUP 功能的主要非快速接口，但还有少数函数进入时并未持有 `struct mm_struct->mmap_lock`。其中第一个是 `__gup_longterm_unlocked()`；快速路径无法使用时，`internal_get_user_pages_fast()` 会调用它：

<!-- src: P0577-04; Listing 8-27; exact source code; PDF text layer wraps signature -->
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
```

<!-- src: P0577-05 -->
清单 8-27：`mm/gup.c`：`__gup_longterm_unlocked()`

<!-- src: P0577-06 -->
如果设置了 `FOLL_LONGTERM`，该函数新获取 `mmap_lock` 信号量的读锁后，调用 `__gup_longterm_locked()`（见清单 8-21）；否则调用更通用的导出函数 `get_user_pages_unlocked()`：

<!-- src: P0577-07; Listing 8-28 begins; exact source code -->
```text
2257 /*
2258   * get_user_pages_unlocked() is suitable to replace the form:
2259   *
2260   *      mmap_read_lock(mm);
2261   *      get_user_pages(mm, ..., pages, NULL);
```

<!-- page: 578 -->

<!-- src: P0578-01; Listing 8-28 continued; exact source code -->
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
```

<!-- src: P0578-02 -->
清单 8-28：`mm/gup.c`：`get_user_pages_unlocked()`

<!-- src: P0578-03 -->
这里同样先检查未设置 `FOLL_LONGTERM`（因为应由 `__gup_longterm_unlocked()` 处理），再把主要工作交给 `__get_user_pages_locked()`。注意，缺页处理可能使 `mmap_lock` 被释放，因此该状态会被跟踪；只有锁仍被持有时才尝试解锁（缺页处理详见第 6 节）。

<!-- src: P0578-04 -->
最后，GUP 固定版 `pin_user_pages_unlocked()` 与其加锁版 `pin_user_pages()` 相对应：它断言必须指定 `pages`，不能指定 `FOLL_GET`；如果尚未设置 `FOLL_PIN`，就设置它，然后调用 `get_user_pages_unlocked()` 完成主要工作：

<!-- src: P0578-05; Listing 8-29 begins; exact source code -->
```text
3238 /*
3239   * pin_user_pages_unlocked() is the FOLL_PIN variant of
3240   * get_user_pages_unlocked(). Behavior is the same, except that this one sets
```

<!-- page: 579 -->

<!-- src: P0579-01; Listing 8-29 continued; exact source code -->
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
```

<!-- src: P0579-02 -->
清单 8-29：`mm/gup.c`：`pin_user_pages_unlocked()`

<!-- src: P0579-03; heading and prose merged in extraction; separated by PDF layout -->
#### 8.1.5.2 核心非快速 GUP 函数

<!-- src: P0579-04 -->
所有非快速 GUP 函数最终都会调用 `__get_user_pages_locked()`。该函数的大部分代码用于处理缺页重试逻辑，发生在 `locked` 参数非 `NULL` 时。先看函数开头；如果调用方不希望重试，这也是其全部逻辑：

<!-- src: P0579-05; Listing 8-30 begins; exact source code -->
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

<!-- src: P0580-01; Listing 8-30 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0580-02 -->
清单 8-30：`mm/gup.c`：`__get_user_pages_locked()` 不重试逻辑

<!-- src: P0580-03 -->
该函数先做若干合理性检查；若指定了 `pages` 却未设置 `FOLL_GET`，就补设该标志，然后由 `__get_user_pages()` 完成主要工作。若要固定页簇，还会如前所述在 `struct mm_struct` 对象上设置 `MMF_HAS_PINNED` 标志。

<!-- src: P0580-04 -->
`locked` 参数决定能否处理缺页机制返回的 `VM_FAULT_RETRY` 或 `VM_FAULT_COMPLETED`。当向缺页处理函数指定 `FAULT_FLAG_ALLOW_RETRY` 时，它们可能被返回（缺页处理详见第 6 节，这一特定行为详见页缓存一章）；此时文件后备页簇通常因回写而被锁住。

<!-- src: P0580-05; original has typo 't make' -->
设置该标志而又无法取得页簇锁时，会释放 `struct mm_struct->mmap_lock`，以免因回写操作而阻塞，并使操作能够继续推进，而无须等待锁被释放，从而降低 `mmap_lock` 的争用。

<!-- src: P0580-06 -->
只有能够处理锁被释放的函数才可以这样做，具体是 `__get_user_pages_remote()`、`get_user_pages_unlocked()` 及其调用方；哪些函数属于这一类见图 8-1。其他函数直接将 `locked` 参数传为 `NULL`，从而跳过此逻辑。

<!-- src: P0580-07 -->
下面查看函数余下部分（为清楚起见再次给出循环开头），它处理这种情况：

<!-- src: P0580-08; Listing 8-31 begins; exact source code -->
```text
1422          for (;;) {
1423                  ret = __get_user_pages(mm, start, nr_pages, flags, pages,
```

<!-- page: 581 -->

<!-- src: P0581-01; Listing 8-31 continued; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0582-01; Listing 8-31 continued; exact source code -->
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
```

<!-- src: P0582-02 -->
清单 8-31：`mm/gup.c`：`__get_user_pages_locked()` 重试逻辑

<!-- src: P0582-03; extractor misclassified ordinary text as heading -->
逻辑如下：

<!-- src: P0582-04; extractor misclassified list item as heading -->
1. 通过 `__get_user_pages()`，尝试处理从地址 `start` 开始的 `nr_pages` 个页。

<!-- page: 583 -->

<!-- src: P0583-01 -->
2. 断言没有发生错误，而且处理的页数没有超过预期（`__get_user_pages()` 返回已处理页数的正值，或负错误码）。

<!-- src: P0583-02 -->
3. 更新 `nr_pages` 和 `pages_done` 计数；若已处理足够的页，就退出循环。

<!-- src: P0583-03 -->
4. 现在仍有页待处理。如果锁并未释放，说明不在重试逻辑中，因此必须退出。

<!-- src: P0583-04 -->
5. 如果提供了 `struct page` 指针数组 `pages`，就根据已处理页数更新指针，指向相应偏移处。无论是否提供该数组，都要推进 `start`，并设置 `lock_dropped`。这样返回前就能释放锁，使调用方知道锁至少被释放过一次，即使后来重新取得了锁。

<!-- src: P0583-05 -->
6. 通过 `fatal_signal_pending()` 检查是否有致命信号待处理。如果有，继续此操作便无益处，应退出循环。

<!-- src: P0583-06 -->
7. 通过 `mmap_read_lock_killable()` 尝试重新取得 `struct mm_struct->mmap_lock` 信号量的读锁。如果失败，就返回错误码。

<!-- src: P0583-07 -->
8. 设置 `FOLL_TRIED`，表示已重试一次，然后通过 `__get_user_pages()` 尝试处理一个页（从而通过缺页处理建立其映射）。如果还需重试（即锁又被释放），就从第 6 步反复进行，直到成功或发生错误。

<!-- src: P0583-08 -->
9. 成功后相应更新计数和偏移；若已完成，就退出循环。否则从第 1 步重新执行整个操作，直至全部完成或发生错误。

<!-- src: P0583-09 -->
接下来考察核心非快速处理函数 `__get_user_pages()`，先看相当完整的说明注释，以及开头的检查和初始化：

<!-- src: P0583-10; Listing 8-32 begins; exact source code -->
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

<!-- src: P0584-01; Listing 8-32 continued; exact source code -->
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

<!-- src: P0585-01; Listing 8-32 continued; exact source code -->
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
```

<!-- src: P0585-02 -->
清单 8-32：`mm/gup.c`：`__get_user_pages()` 初始化

<!-- src: P0585-03 -->
该函数先初始化局部变量，并处理 `nr_pages` 为零的简单情况。`untagged_addr()` 仅与为地址添加标签的体系结构有关；本书考察的 x86-64 不使用它。

<!-- src: P0585-04 -->
关键点是：如果指定了 `pages`，就必须指定 `FOLL_GET` 或 `FOLL_PIN`；同样，如果指定了这两个标志中的任何一个，也必须指定 `pages`（没有页的引用，就无法解除固定）。

<!-- src: P0585-05 -->
最后，除 `FOLL_FORCE` 外的所有情况都会指定 `FOLL_NUMA`；当存在 NUMA 平衡迹象时，它会使 GUP 代码触发完整缺页处理*。下面查看由主循环构成的其余部分；略去不在讨论范围内的门区、大页、设备页映射及手工缓存维护逻辑：

<!-- src: P0585-06; Listing 8-33 begins; exact source code -->
```text
1164          do {
1165                  struct page *page;
1166                  unsigned int foll_flags = gup_flags;
1167                  unsigned int page_increm;
1168
1169                  /* first iteration or cross vma bound */
1170                  if (!vma || start >= vma->vm_end) {
```

<!-- src: P0585-07; source footnote -->
\* NUMA 平衡是内核定期解除内存映射，并在原本不位于本地节点的情况下，将其重新映射到本地节点的过程。

<!-- page: 586 -->

<!-- src: P0586-01; Listing 8-33 continued; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0587-01; Listing 8-33 continued; exact source code -->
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
```

<!-- src: P0587-02 -->
清单 8-33：`mm/gup.c`：`__get_user_pages()` 主循环

<!-- src: P0587-03 -->
逻辑如下：

<!-- src: P0587-04 -->
1. 必要时通过 `find_extend_vma()` 取得包含 `start` 的当前 VMA。它会找到包含该地址的 VMA，或者在地址位于栈范围内时扩展栈。随后通过 `check_vma_flags()` 检查 VMA 标志是否符合要求；该函数稍后讨论。如果找不到 VMA，或检查失败，就返回错误。

<!-- src: P0587-05 -->
2. 若有致命信号待处理，就通过 `fatal_signal_pending()` 检查，并提前以 `EINTR` 错误码退出。此外，还通过 `cond_resched()` 表示调度器此时可以让更高优先级的任务运行，因为在这里切出较为合适；在内核未启用完全抢占时，这一点尤其重要。

<!-- src: P0587-06 -->
3. 通过 `follow_page_mask()` 遍历指定地址的页表。它返回指向相应 `struct page` 对象的指针；如果页尚未通过缺页处理建立映射，则返回 `NULL`；若发生错误则返回错误。该函数的细节见下面的 8.1.6 节。

<!-- page: 588 -->

<!-- src: P0588-01 -->
4. 如果页尚未通过缺页处理建立映射，或发生 `EMLINK` 错误（表示必须解除共享映射的共享状态，详见 8.1.6 节），就通过 `faultin_page()` 尝试建立该页映射，详见下面的 8.1.7 节。

<!-- src: P0588-02 -->
5. 若缺页处理成功，就回到第 2 步重复过程。注意，从交换空间取回页、迁移、NUMA 平衡或任何类似操作与此 GUP 函数之间可能发生竞争，因此这里可能循环多次。

<!-- src: P0588-03 -->
6. 如果缺页处理以 `EBUSY` 失败，表示缺页逻辑返回了 `VM_FAULT_RETRY`；若以 `EAGAIN` 失败，表示返回了 `VM_FAULT_COMPLETED`。这时直接退出，让调用方重试整个过程；否则把返回值设为相应错误码。

<!-- src: P0588-04 -->
7. 如果 `follow_page_mask()` 返回 `EEXIST`，表示页表条目有效，但没有关联的 `struct page`。如果使用者要求返回 `pages`，我们此时已无法满足，就报错退出；否则直接移向下一页（此类映射详见 6.12 节）。

<!-- src: P0588-05 -->
8. 如果遍历操作直接产生错误，就将返回值设为该错误码并退出。

<!-- src: P0588-06 -->
9. 如果成功取得页，且存在 `pages` 数组，就将该页放入数组。

<!-- src: P0588-07 -->
10. 如果使用者要求返回 VMA，就将 VMA 指针放入所提供的数组。注意，这些指针仅在持有 `struct mm_struct->mmap_lock` 信号量锁期间有效。

<!-- src: P0588-08 -->
11. 将已处理基本页数 `i` 加 1。注意，即使略去部分代码，此处的逻辑看起来仍较复杂；这是为了处理大页，而我们为保持篇幅简洁，不在这里讨论。非大页情况下，`page_increm` 始终为 1。还要将 `start` 增加一个基本页大小，将 `nr_pages` 减去 1。

<!-- src: P0588-09 -->
12. 最后，如果已处理任何页，就返回页数；否则，如果发生错误，就返回错误，若只是无法推进则返回零。这里优先告知调用方有多少页已固定或已执行操作，让它能按预期重试，或以其他方式处理剩余页未被处理的情况。

<!-- src: P0588-10 -->
回到 `check_vma_flags()`；略去不在讨论范围内的 DAX 和秘密内存逻辑后：

<!-- src: P0588-11; Listing 8-34 begins; exact source code; PDF text layer wraps signature -->
```text
1027 static int check_vma_flags(struct vm_area_struct *vma, unsigned long gup_flags
)
1028 {
1029          vm_flags_t vm_flags = vma->vm_flags;
1030          int write = (gup_flags & FOLL_WRITE);
1031          int foreign = (gup_flags & FOLL_REMOTE);
```

<!-- page: 589 -->

<!-- src: P0589-01; Listing 8-34 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0589-02 -->
清单 8-34：`mm/gup.c`：`check_vma_flags()`

<!-- src: P0589-03 -->
该函数根据指定的 GUP 标志，对 `struct vm_area_struct`（VMA）的标志执行合理性检查，包括权限检查。

<!-- src: P0589-04; extractor misclassified ordinary text as heading -->
在以下情况下返回错误：

<!-- page: 590 -->

<!-- src: P0590-01 -->
- 指定了 `VM_IO` 或 `VM_PFNMAP`，分别表示这是设备内存的原始映射或来自内核内存的映射。此类内存区域无法通过 GUP 合理地交互。

<!-- src: P0590-02; extractor misclassified list item as heading -->
- 指定了 GUP 标志 `FOLL_ANON`，但 VMA 不是匿名的。

<!-- src: P0590-03 -->
- VMA 只读（即未设置 `VM_WRITE`），却指定了 `FOLL_WRITE`，除非 `FOLL_FORCE` 覆盖这一限制。如果这是可能可写的共享映射（由 `is_cow_mapping()` 判断），那么即使有 `FOLL_FORCE` 也会忽略它并报错退出，如注释所述。

<!-- src: P0590-04 -->
- VMA 不允许读取（即已清除 `VM_READ`），而且未指定 `FOLL_FORCE`。如果指定了 `FOLL_FORCE`，但该映射永远不能变得可读（即未设置 `VM_MAYREAD`），仍然报错退出。

<!-- src: P0590-05; extractor misclassified list item as heading -->
- 体系结构专有检查 `arch_vma_access_permitted()` 失败。

<!-- src: P0590-06 -->
### 8.1.6 遍历页表

<!-- src: P0590-07 -->
要取得用户态页表范围底层的物理页，就必须手工遍历页表的每一层。这一过程由逐级操作的一系列函数完成，先从 PGD 层的 `follow_page_mask()` 开始；此处略去不在讨论范围内的大页和 `ZONE_DEVICE` 内存：

<!-- src: P0590-08; Listing 8-35 begins; exact source code -->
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

<!-- src: P0591-01; Listing 8-35 continued; exact source code -->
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
```

<!-- src: P0591-02 -->
清单 8-35：`mm/gup.c`：`follow_page_mask()`

<!-- src: P0591-03 -->
每当找不到页表条目时，就调用 `no_page_table()`。它处理核心转储的一个边界情况：

<!-- src: P0591-04; Listing 8-36; exact source code -->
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
```

<!-- src: P0591-05 -->
清单 8-36：`mm/gup.c`：`no_page_table()`

<!-- src: P0591-06 -->
页表的各层在找不到条目时都会调用该函数（这表示需要通过缺页处理建立内存映射）。

<!-- src: P0591-07; extractor misclassified ordinary text as heading -->
下面查看 `follow_p4d_mask()`；略去大页处理：

<!-- src: P0591-08; Listing 8-37 begins; exact source code -->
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

<!-- src: P0592-01; Listing 8-37 continued; exact source code -->
```text
803          if (p4d_none(*p4d))
804                  return no_page_table(vma, flags);
...
806          if (unlikely(p4d_bad(*p4d)))
807                  return no_page_table(vma, flags);
...
817          return follow_pud_mask(vma, address, p4d, flags, ctx);
818  }
```

<!-- src: P0592-02 -->
清单 8-37：`mm/gup.c`：`follow_p4d_mask()`

<!-- src: P0592-03 -->
与其他所有页表遍历逻辑一样，它只通过 `p*d_offset()` 函数访问各级页表（详见虚拟内存一章）。`follow_pud_mask()` 也类似；略去不在讨论范围内的大页与设备映射逻辑后：

<!-- src: P0592-04; Listing 8-38; exact source code -->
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
```

<!-- src: P0592-05 -->
清单 8-38：`mm/gup.c`：`follow_pud_mask()`

<!-- src: P0592-06; extractor misclassified ordinary text as heading -->
下面查看 `follow_pmd_mask()`；略去不在讨论范围内的大页逻辑、大页迁移逻辑和设备映射逻辑：

<!-- src: P0592-07; Listing 8-39 begins; exact source code -->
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

<!-- src: P0593-01; Listing 8-39 continued; exact source code -->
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
```

<!-- src: P0593-02 -->
清单 8-39：`mm/gup.c`：`follow_pmd_mask()`

<!-- src: P0593-03; extractor misclassified ordinary text as heading -->
注意，`pmd_bad()` 检查延后到 `follow_page_pte()` 才进行。现在查看该函数，略去不在讨论范围内的内核同页合并（KSM）和设备映射逻辑：

<!-- src: P0593-04; Listing 8-40 begins; exact source code -->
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

<!-- src: P0594-01; Listing 8-40 continued; exact source code -->
```text
560          page = vm_normal_page(vma, address, pte);
```

<!-- src: P0594-02 -->
清单 8-40：`mm/gup.c`：`follow_page_pte()` 查找页

<!-- src: P0594-03 -->
首先断言不能同时指定 `FOLL_PIN` 和 `FOLL_GET`，再执行此前延后的 `pmd_bad()` 检查，通过 `pte_offset_map_lock()` 获取 PTE 锁（详见虚拟内存一章），然后检查 PTE 条目是否存在；若不存在则退出，此处略去不在讨论范围内的迁移逻辑。

<!-- src: P0594-04 -->
然后考虑由 `pte_protnone()` 检查的 NUMA 提示情形。在这种情况下不应执行 GUP，而应将其视为找不到该页。

<!-- src: P0594-05 -->
最后，通过 `vm_normal_page()` 取得底层页（详见 6.12 节）。接下来对该页执行一系列检查：

<!-- src: P0594-06; Listing 8-41 code; exact source code -->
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

<!-- src: P0595-01 -->
清单 8-41：`mm/gup.c`：`follow_page_pte()` 页检查

<!-- src: P0595-02 -->
首先，若设置了 GUP 写入标志 `FOLL_WRITE`，就判断是否允许对该内存触发写入缺页异常。这通过 `can_follow_write_pte()` 完成：

<!-- src: P0595-03; Listing 8-42; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0595-04 -->
清单 8-42：`mm/gup.c`：`can_follow_write_pte()`

<!-- page: 596 -->

<!-- src: P0596-01 -->
该函数首先检查页表是否已将该页映射为可读写；如果是，就不会发生写入缺页异常，因此无须表明应通过缺页处理建立该页映射。

<!-- src: P0596-02; source says 'not exclusively anonymous' contrary to code -->
其余所有情况仅在指定 `FOLL_FORCE` 时适用：页必须是私有的、可能可写的（由 `VM_MAYWRITE` 判断）、尚不可写的（若已可写，写入缺页异常会解决，即未指定 `VM_WRITE`）、普通页（不是 PFN 映射等）、不是独占匿名页，并且无须为了满足软脏状态而发生写入缺页异常。

<!-- src: P0596-03 -->
这是为处理一种边界情况而设计的：匿名页簇曾因进程派生而在多处共享，如今却成为独占映射，但仍是写时复制映射（此时执行写时复制只会将它映射为独占）。例如，对以 `PROT_READ` 映射、但文件描述符可读写的内存范围执行 `MAP_POPULATE`，需要触及这些页时，就会用到这一逻辑。

<!-- src: P0596-04 -->
最后考虑特殊映射，即 `vm_normal_page()` 返回 `NULL` 的情况（详见 6.12 节）。如果正在进行核心转储，即指定了 `FOLL_DUMP`，就报错退出，因为此时不应出现这类页；否则，如果是零页，就直接返回该页；其他情况则交给 `follow_pfn_pte()`：

<!-- src: P0596-05; Listing 8-43; exact source code -->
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
```

<!-- src: P0596-06 -->
清单 8-43：`mm/gup.c`：`follow_pfn_pte()`

<!-- src: P0596-07 -->
如果同时设置了 `FOLL_TOUCH` 和 `FOLL_WRITE`，该函数就在返回 `EEXIST` 之前将 PTE 条目标为脏。这个返回值告知 `__get_user_pages()`：该地址无法关联 `struct page`；若调用方要求页数组，就返回错误，否则没有问题。

<!-- src: P0596-08 -->
回到 `follow_page_pte()` 的页检查：需要判断当前页映射是否标为只读，却又必须解除共享，才能处理一个棘手的边界情况。这个条件由 `gup_must_unshare()` 检查：

<!-- page: 597 -->

<!-- src: P0597-01; Listing 8-44; exact source code -->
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
```

<!-- src: P0597-02 -->
清单 8-44：`include/linux/mm.h`：`gup_must_unshare()`

<!-- src: P0597-03 -->
GUP 解除共享*处理的是这样一种情形：一个因进程派生而产生的写时复制页以只读方式被固定，同时又映射到多个进程。此时一旦发生派生，被固定的页就不再是所关注进程映射的页，而调用方很可能并不期望如此。

<!-- src: P0597-04 -->
*. 此机制由提交 `a7f226604170: mm/gup: trigger FAULT_FLAG_UNSHARE when R/O-pinning` 引入。

<!-- page: 598 -->

<!-- src: P0598-01 -->
这个问题通过“解除共享”解决，即使用 `FAULT_FLAG_UNSHARE` 标志触发写时复制（详见第 6 章的缺页异常部分）。如上所示，其判定条件是：以只读方式进行 GUP 访问、设置了 `FOLL_PIN`，并且目标是非独占的匿名页。

<!-- src: P0598-02 -->
最后，完成这些检查后，函数断言没有本应由 GUP 解除共享的内存漏过检查。随后便实际固定页并执行清理工作：

<!-- src: P0598-03; Listing 8-45 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0599-01 -->
清单 8-45：`mm/gup.c`：`follow_page_pte()` 中的页固定与清理

<!-- src: P0599-02; source prose says FOLL_DIRTY, code tests FOLL_WRITE -->
实际的固定操作由 `try_grab_page()` 完成，稍后会考察该函数。若设置了 `FOLL_PIN`，还要调用 `arch_make_page_accessible()` 使该页可访问；这仅与 s390 体系结构有关。若设置了 `FOLL_TOUCH`，则通过 `mark_page_accessed()` 将页标记为已访问；若同时设置了 `FOLL_DIRTY`，还通过 `set_page_dirty()` 将其标记为脏页。

<!-- src: P0599-03; extractor misclassified prose as heading -->
最后，调用 `pte_unmap_unlock()` 释放 PTE 锁，并返回指向 `struct page` 对象的指针。

<!-- src: P0599-04; extractor placed introduction inside code fence -->
接下来考察 `try_grab_page()`：

<!-- src: P0599-05; Listing 8-46 begins; exact source code; PDF text layer wraps comments -->
```text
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

<!-- src: P0600-01; Listing 8-46 continued; exact source code -->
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
```

<!-- src: P0600-02 -->
清单 8-46：`mm/gup.c`：`try_grab_page()`

<!-- src: P0600-03 -->
该函数先取得与页关联的 `struct folio`，检查 `FOLL_GET` 与 `FOLL_PIN` 是否错误地同时设置，并确认页簇的引用计数为正。

<!-- src: P0600-04 -->
`FOLL_GET` 的处理很简单：只需增加页簇的引用计数。`FOLL_PIN` 则更复杂：大页簇的第一个尾页有一个 `compound_pincount` 字段，可以用来记录固定次数。

<!-- src: P0600-05; PDF text layer loses exponent in 2¹⁰ -->
对于 0 阶页簇，只能采用一种变通办法：将引用计数增加 `GUP_PIN_COUNTING_BIAS`，其值设为 2¹⁰，即 1,024。这个值选得远高于预期的普通引用计数，因而可在前述清单 8-14 的 `folio_maybe_dma_pinned()` 中识别已固定的页。

<!-- src: P0600-06 -->
### 8.1.7 触发缺页以调入页

<!-- src: P0600-07; extractor misclassified introduction as heading -->
真正触发缺页以调入页的操作由 `faultin_page()` 完成；每当 GUP 需要执行这一操作，就会调用该函数：

<!-- src: P0600-08; Listing 8-47 begins; exact source code -->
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

<!-- src: P0601-01; Listing 8-47 continued; exact source code; PDF text layer wraps flag expression -->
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

<!-- src: P0602-01; Listing 8-47 continued; exact source code -->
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
```

<!-- src: P0602-02 -->
清单 8-47：`mm/gup.c`：`faultin_page()`

<!-- src: P0602-03 -->
函数首先检查是否设置了 `FOLL_NOFAULT`；如果设置了，就不执行缺页处理，因为显然不应发生缺页异常，并以返回错误码 `EFAULT` 表示这一点。

<!-- src: P0602-04; extractor misclassified prose as code -->
`FAULT_FLAG_WRITE` 和 `FAULT_FLAG_REMOTE` 分别由对应的 `FOLL_WRITE` 和 `FOLL_REMOTE` 标志传入。

<!-- src: P0602-05 -->
如果 `locked` 参数非 `NULL`，便表示调用方允许为了 I/O 而释放 `struct mm_struct->mmap_lock`，随后重试缺页处理，因此会设置 `FAULT_FLAG_ALLOW_RETRY` 和 `FAULT_FLAG_KILLABLE`。

<!-- src: P0602-06 -->
若指定 `FOLL_NOWAIT`，便允许因 I/O 而重试，但不会释放锁；对应设置的是 `FAULT_FLAG_ALLOW_RETRY` 与 `FAULT_FLAG_RETRY_NOWAIT`。

<!-- src: P0602-07 -->
最后，如果为处理读取缺页时需要对页执行写时复制的情况而将 `unshare` 参数设为 `true`，函数便设置 `FAULT_FLAG_UNSHARE`。它还检查缺页操作确实是只读的。

<!-- src: P0602-08 -->
完成上述设置后，实际缺页异常由 `handle_mm_fault()` 处理。有关该函数的详细分析，参见第 6 章的缺页异常部分。

<!-- src: P0602-09 -->
实际的页调入完成后，函数按以下方式处理返回值：

<!-- src: P0602-10 -->
- `VM_FAULT_COMPLETED`：表示锁已为了 I/O 而释放，操作也已完成。函数相应更新 `locked`，并返回 `EAGAIN` 表明发生了这种情况。

<!-- src: P0602-11 -->
- `VM_FAULT_ERROR`：发生了错误。函数通过 `vm_fault_to_errno()` 将其转换为错误码后退出；如果无法将缺页异常转换为错误码，就触发内核 oops。

<!-- src: P0602-12; source says 'retrieved', likely typo for 'retried' -->
- `VM_FAULT_RETRY`：缺页处理需要重试。函数以 `EBUSY` 表示这一点，并相应更新 `locked`。

<!-- src: P0602-13 -->
### 8.1.8 快速 GUP 函数

<!-- src: P0602-14 -->
快速 GUP 路径试图执行与非快速路径相同的操作，同时尽量避免获取 `struct mm_struct->mmap_lock` 信号量上的锁。

<!-- src: P0602-15 -->
它们与对应的非快速函数有以下几处不同：

<!-- page: 603 -->

<!-- src: P0603-01 -->
- 无法返回 `struct vm_area_struct`（VMA）对象数组，因为这类对象只有在持有 `mmap_lock` 信号量时才有效，而快速路径函数恰恰试图避免获取这把锁。

<!-- src: P0603-02; extractor misclassified list item as heading -->
- `get_*()` 变体会显式设置 `FOLL_GET`，所以 `pages` 参数也必须非 `NULL`。

<!-- src: P0603-03 -->
- 除非使用 `*_user_pages_fast_only()` 变体，否则快速路径若无法以无锁方式完成操作，函数会回退到非快速路径。

<!-- src: P0603-04; extractor misclassified list item as heading -->
- 只允许使用一部分标志，见下表：

<!-- src: P0603-05 -->
表 8-2：GUP 标志的有效范围

<!-- src: P0603-06; table checked against PDF snapshot; original page snapshot retained -->
| GUP 标志 | 非快速路径 | 快速路径 |
|---|:---:|:---:|
| `FOLL_WRITE` | • | • |
| `FOLL_TOUCH` | • |  |
| `FOLL_GET` | • | • |
| `FOLL_DUMP` | • |  |
| `FOLL_FORCE` | • | • |
| `FOLL_NOWAIT` | • |  |
| `FOLL_NOFAULT` | • | • |
| `FOLL_HWPOISON` | • |  |
| `FOLL_NUMA` | • |  |
| `FOLL_MIGRATION` | • |  |
| `FOLL_TRIED` | • |  |
| `FOLL_REMOTE` | • |  |
| `FOLL_ANON` | • |  |
| `FOLL_LONGTERM` | • | • |
| `FOLL_SPLIT_PMD` | • |  |
| `FOLL_PIN` | • | • |
| `FOLL_FAST_ONLY` |  | • |

![PDF 物理页 603 的表 8-2 原页快照](../images/page-0603-vector-snapshot.png)

<!-- src: P0603-07; extractor placed introduction inside code fence -->
下面考察 `get_user_pages_fast()`：

<!-- src: P0603-08; Listing 8-48 begins; exact source code; PDF text layer wraps comment -->
```text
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

<!-- page: 604 -->

<!-- src: P0604-01; Listing 8-48 continued; exact source code; PDF text layer wraps comments and expression -->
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
```

<!-- src: P0604-02 -->
清单 8-48：`mm/gup.c`：`get_user_pages_fast()`

<!-- src: P0604-03 -->
与非快速的 `get_user_pages*()` 函数一样（见清单 8-16），该函数先调用 `is_valid_gup_flags()` 检查标志，然后无条件设置 `FOLL_GET`，再调用共用的 `internal_get_user_pages_fast()`。

<!-- src: P0604-04 -->
注意，如果无法固定全部请求的页，该形式的函数会回退到非快速路径。若不需要这种行为，可用 `get_user_pages_fast_only()`，它只采用快速方法固定页：

<!-- src: P0604-05; Listing 8-49 begins; exact source code; PDF text layer wraps comments -->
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

<!-- src: P0605-01; Listing 8-49 continued; exact source code; PDF text layer wraps comments -->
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
```

<!-- src: P0605-02 -->
清单 8-49：`mm/gup.c`：`get_user_pages_fast_only()`

<!-- src: P0605-03 -->
该函数设置 `FOLL_FAST_ONLY`，并返回固定的页数；若发生错误则返回零。它不会回退到非快速路径，因此适用于无法获取 `mmap_lock` 的情形。

<!-- src: P0605-04; extractor misclassified introduction as heading -->
同样，GUP 的 `pin` 变体与上述函数类似，只是设置 `FOLL_PIN` 而非 `FOLL_GET`：

<!-- src: P0605-05; Listing 8-50 begins; exact source code -->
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

<!-- src: P0606-01; Listing 8-50 continued; exact source code; PDF text layer wraps comments and expression -->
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
```

<!-- src: P0606-02 -->
清单 8-50：`mm/gup.c`：`pin_user_pages_fast()`

<!-- src: P0606-03; extractor misclassified introduction as heading -->
下面是仅使用快速路径的对应函数：

<!-- src: P0606-04; Listing 8-51 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0607-01; Listing 8-51 continued; exact source code -->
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
```

<!-- src: P0607-02 -->
清单 8-51：`mm/gup.c`：`pin_user_pages_fast_only()`

<!-- src: P0607-03 -->
以上各函数最终都会调用 `internal_get_user_pages_fast()`。它在某种程度上相当于非快速路径的 `__get_user_pages()`，只是增加了快速路径所需的一些处理：

<!-- src: P0607-04; Listing 8-52 begins; exact source code -->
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

<!-- src: P0608-01; Listing 8-52 continued; exact source code -->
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
```

<!-- src: P0608-02 -->
清单 8-52：`mm/gup.c`：`internal_get_user_pages_fast()`

<!-- src: P0608-03; source says figure 8-2, nearby item is table 8-2 -->
该函数先断言所用标志均被允许，如图 8-2 所述；若要固定页，则如前所述通过 `mm_set_has_pinned_flag()` 设置 `struct mm_struct` 的 `MMF_HAS_PINNED` 标志。

<!-- src: P0608-04 -->
然后，如果未设置 `FOLL_FAST_ONLY`，就表明这里可能获取锁（因为可能退回非快速路径）；接着通过 `check_add_overflow()` 检查溢出，通过 `access_ok()` 检查内存范围是否可访问，最后把主要工作交给 `lockless_pages_from_mm()`。

<!-- src: P0608-05; source says __gup_longterm_locked, code invokes __gup_longterm_unlocked -->
如果返回的页少于预期，且指定了 `FOLL_FAST_ONLY`，就直接返回该数量；否则，在调整偏移以跳过已处理的页后，调用 `__gup_longterm_locked()`，对剩余页采用非快速路径。

<!-- src: P0608-06 -->
若确实回退到这条代码路径，则与 `__get_user_pages()` 类似，只有在一个页都未固定时才返回错误；只要已固定了一些页，就只报告已固定的数量。

<!-- src: P0608-07; extractor placed introduction inside code fence -->
下面考察 `lockless_pages_from_mm()`：

<!-- src: P0608-08; Listing 8-53 begins; exact source code -->
```text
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

<!-- src: P0609-01; Listing 8-53 continued; exact source code; PDF text layer wraps comments and expression -->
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
```

<!-- src: P0609-02 -->
清单 8-53：`mm/gup.c`：`lockless_pages_from_mm()`

<!-- src: P0609-03a; paragraph continues on next physical page; extractor misclassified as heading -->
这里的核心思路是乐观地尝试增加该范围内各页的引用计数，前提是假定这些页没有在操作期间从我们脚下被

<!-- page: 610 -->

<!-- src: P0609-03b; continuation of previous paragraph -->
释放。与非快速路径一样，最终也是从 `gup_pgd_range()` 开始遍历页表后完成这件事。

<!-- src: P0610-01 -->
由于我们没有持有 `struct mm_struct->mmap_lock`——为了降低争用，快速路径正是要避免获取它——因此必须谨慎处理竞争。

<!-- src: P0610-02 -->
我们检查 `mm_struct->write_protect_seq` 锁的状态，以避免进程派生与页固定之间、对新写时复制映射进行写保护时的竞争（因为派生逻辑会根据 `page_maybe_dma_pinned()` 分支处理）*。

<!-- src: P0610-03 -->
详情参见序列计数器的加锁文档。简而言之，它是一个原子序列号：临界区正在更新时为奇数，否则为偶数。因此，如果其值为奇数，操作就立即中止；否则，通过 `raw_read_seqcount()` 读取并保存该序列号。

<!-- src: P0610-04 -->
`gup_pgd_range()` 完成后，再用 `read_seqcount_retry()` 检查序列号是否自操作开始以来发生变化；若发生变化，就表明可能出现了竞争，于是报错退出。注意，未发生竞争时调用的 `sanity_check_pinned_pages()` 只在指定 `CONFIG_DEBUG_VM` 时有意义。

<!-- src: P0610-05 -->
撇开这一竞争条件不谈，调用 `gup_pgd_range()` 时会禁用中断，以防页表在操作期间消失。该函数更新随后要返回的 `nr_pinned`。

<!-- src: P0610-06 -->
在此之前，还会调用体系结构专用的 `gup_fast_permitted()`，判断这项操作是否允许进行；在 x86-64 上，它只检查范围终点是否为有效虚拟地址。

<!-- src: P0610-07 -->
与非快速路径类似，必须从 PGD 开始逐级遍历页表。这里同样省略不属于本书讨论范围的大页处理：

<!-- src: P0610-08; Listing 8-54 begins; exact source code; PDF text layer wraps expression -->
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
```

<!-- src: P0610-09 -->
*. 参见提交 `57efa1fe5957: mm/gup: prevent gup_fast from racing with COW during fork`。

<!-- page: 611 -->

<!-- src: P0611-01; Listing 8-54 continued; exact source code -->
```text
2872          } while (pgdp++, addr = next, addr != end);
2873 }
```

<!-- src: P0611-02 -->
清单 8-54：`mm/gup.c`：`gup_pgd_range()`

<!-- src: P0611-03 -->
该函数遍历输入范围，必要时跨越 PGD 条目边界，并通过 `gup_p4d_range()` 转到下一层；后者的返回值表示操作是否在某个阶段失败：

<!-- src: P0611-04; Listing 8-55; exact source code; PDF text layer wraps expressions -->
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
```

<!-- src: P0611-05 -->
清单 8-55：`mm/gup.c`：`gup_p4d_range()`

<!-- src: P0611-06 -->
这里的一个区别是，页表偏移函数使用了 `p4d_offset_lockless()` 变体。除 s390 外，在所有体系结构上它与非无锁变体完全相同。有关这些函数的一般说明，参见虚拟内存一章。

<!-- src: P0611-07; extractor misclassified introduction as heading -->
接下来考察下一层的对应函数 `gup_pud_range()`：

<!-- src: P0611-08; Listing 8-56 begins; exact source code; PDF text layer wraps signature -->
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

<!-- src: P0612-01; Listing 8-56 continued; exact source code; PDF text layer wraps expression -->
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
```

<!-- src: P0612-02 -->
清单 8-56：`mm/gup.c`：`gup_pud_range()`

<!-- src: P0612-03; extractor misclassified introduction as heading -->
接下来是 PMD 层：

<!-- src: P0612-04; Listing 8-57; exact source code; PDF text layer wraps signature and expression -->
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
```

<!-- src: P0612-05 -->
清单 8-57：`mm/gup.c`：`gup_pmd_range()`

<!-- src: P0612-06; extractor misclassified introduction as heading -->
最后来到 `gup_pte_range()`；这里省略了不属于本书讨论范围的大页、设备映射、秘密内存逻辑以及 s390 专用的页可访问性处理：

<!-- src: P0612-07; Listing 8-58 begins; exact source code -->
```text
2348 /*
2349   * Fast-gup relies on pte change detection to avoid concurrent pgtable
2350   * operations.
2351   *
2352   * To pin the page, fast-gup needs to do below in order:
```

<!-- page: 613 -->

<!-- src: P0613-01; Listing 8-58 continued; exact source code -->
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

<!-- src: P0614-01; Listing 8-58 continued; exact source code -->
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
```

<!-- src: P0614-02 -->
清单 8-58：`mm/gup.c`：`gup_pte_range()`

<!-- src: P0614-03 -->
该函数与上面各级页表的遍历一样，遵循逐项遍历的通常模式；不过，无锁算法的一个关键部分在这里发挥作用：函数接收包含当前 PTE 引用的 PMD 条目的值及其指针，在处理前读取 PTE 的值（PMD 检查主要与本书未讨论的透明大页合并有关）。

<!-- src: P0614-04 -->
再次注意，在 x86-64 和其他现代 64 位体系结构上，映射和解除映射 PTE 实际上不执行操作；由于本书不讨论 32 位体系结构，通常可以忽略这些操作。

<!-- src: P0614-05 -->
凡是无法继续以无锁方式固定底层页的情况，函数都会直接退出。由于固定每个页时都会更新 `nr_Pages`，因此已经成功固定哪些页的进度会传回调用方。

<!-- src: P0614-06 -->
如果 PTE 条目表明正在进行 NUMA 提示（由 `pte_protnone()` 检查），或者映射为特殊映射（由 `pte_special()` 检查；详见 6.12 节），函数就会以这种方式退出。

<!-- src: P0614-07 -->
由于这里不能通过缺页异常调入页（毕竟是快速路径），函数明确调用体系结构专用的 `pte_access_permitted()`，检查页表标志是否符合预期。

<!-- page: 615 -->

<!-- src: P0615-01 -->
这里最关键的检查是：如果指定了 `FOLL_WRITE`，条目是否可写。若不可写，函数便提前退出，并且（除非指定了 `FOLL_FAST_ONLY`）回退到慢速路径，通过缺页处理调入该页。

<!-- src: P0615-02 -->
函数通过 `pfn_valid()` 断言 PTE 引用的 PFN 有效；在执行到这一步时，前面的检查本应已保证这一点。

<!-- src: P0615-03; extractor misclassified prose as heading -->
随后便可通过 `pte_page()` 取得指向底层 `struct page` 的指针。

<!-- src: P0615-04 -->
接着通过 `try_grab_folio()` 实际固定页簇；稍后会详细考察这个函数。若固定失败，就中止操作。

<!-- src: P0615-05 -->
固定该页后，函数进行一致性检查：固定期间，PTE（在大页情形下还有 PMD）是否发生了变化？方法是比较操作前后的 PMD 和 PTE 值；若有差异，就用 `gup_put_folio()` 解除刚才的固定，并中止操作。

<!-- src: P0615-06 -->
然后，函数检查该页是否实际上需要解除共享；若需要，就再次通过 `gup_put_folio()` 撤销乐观执行的固定。

<!-- src: P0615-07 -->
最后，函数设置页簇的 `PG_referenced` 已引用标志，因为 GUP 操作显然意味着已经发生一次引用，并将页加入 `pages` 数组。

<!-- src: P0615-08; extractor placed introduction inside code fence -->
现在回到 `try_grab_folio()`：

<!-- src: P0615-09; Listing 8-59 begins; exact source code; PDF text layer wraps comments -->
```text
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

<!-- src: P0616-01; Listing 8-59 continued; exact source code; PDF text layer wraps comments -->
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
```

<!-- src: P0616-02 -->
清单 8-59：`mm/gup.c`：`try_grab_folio()`

<!-- page: 617 -->

<!-- src: P0617-01 -->
`FOLL_GET` 的处理很简单：实际增加页簇引用计数的工作直接交给 `try_get_folio()`（稍后会考察它）。

<!-- src: P0617-02 -->
对于 `FOLL_PIN`，先检查是否指定了 `FOLL_LONGTERM`。若指定了，快速路径不会将长期固定的页迁移到不可移动页块，而只会通过 `is_longterm_pinnable_page()` 检查它们是否已经处于这种状态（见清单 8-24）；若不是，就中止操作。

<!-- src: P0617-03 -->
与 `FOLL_GET` 一样，函数通过 `try_get_folio()` 尝试增加引用计数；若不能增加，就中止，以便在下一步骤中保持该页存活。

<!-- src: P0617-04 -->
最后，与 `try_grab_page()` 类似，函数施加 `GUP_PIN_COUNTING_BIAS`（减去一，以计入刚才为保持页存活而增加的一次引用计数）；对于大页，则增加其 `compound_pincount`。

<!-- src: P0617-05; extractor misclassified introduction as heading -->
下面考察 `try_get_folio()`（省略不属于本书讨论范围的设备映射逻辑）：

<!-- src: P0617-06; Listing 8-60; exact source code -->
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
```

<!-- src: P0617-07 -->
清单 8-60：`mm/gup.c`：`try_get_folio()`

<!-- page: 618 -->

<!-- src: P0618-01 -->
这里的关键操作是 `folio_ref_try_add_rcu()`；它最终调用 `folio_ref_add_unless()`，只要页簇当前的引用计数不为零，就增加该计数。

<!-- src: P0618-02 -->
透明大页的功能不属于这里的讨论范围，但可简要提及：它有时会把一个高阶页簇拆成多个 0 阶页簇。此时，输入页所关联的页簇可能不再是刚才增加了引用计数的那个页簇，因此必须重试。

<!-- src: P0618-03 -->
### 8.1.9 GUP 辅助函数

<!-- src: P0618-04 -->
内核中有不少地方并非通过这里讨论的基本 GUP 函数调用 GUP 逻辑，而是接入 GUP 的不同部分，最显著的是缺页处理逻辑。

<!-- src: P0618-05 -->
头文件 `include/linux/mm.h` 列出了这些导出函数；下面将特别考察其中的 `__mm_populate()`。这个函数很重要，因为当映射逻辑因调用 `MAP_POPULATE` 而需要通过缺页处理调入页时，用的就是它：

<!-- src: P0618-06; Listing 8-61 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0619-01; Listing 8-61 continued; exact source code -->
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
```

<!-- src: P0619-02 -->
清单 8-61：`mm/gup.c`：`__mm_populate()`

<!-- src: P0619-03 -->
该函数获取 `struct mm_struct->mmap_lock` 信号量上的读锁，逐个遍历 VMA，并通过 `populate_vma_page_range()` 对各 VMA 中的页实际触发缺页以调入内存。它还注意对写时复制映射触发写入缺页异常，并把实际执行这项工作的任务交给 `__get_user_pages()`：

<!-- src: P0619-04; Listing 8-62 begins; exact source code -->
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

<!-- src: P0620-01; Listing 8-62 continued; exact source code -->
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

<!-- src: P0621-01; Listing 8-62 continued; exact source code -->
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
```

<!-- src: P0621-02 -->
清单 8-62：`mm/gup.c`：`populate_vma_page_range()`

<!-- src: P0621-03 -->
这里同样不作过细分析，但有几项关键点：函数采用定制逻辑，总是触及这些页，确保对写时复制映射触发写入缺页异常，并使用 `FOLL_FORCE` 确保过程成功。最后通过 `lru_add_drain()` 排空页簇批次，保证页簇紧接着就进入 LRU 链表（关于页簇批次，详见 11.7 节）。

<!-- src: P0621-04 -->
## 8.2 用户态内存操作 API

<!-- src: P0621-05 -->
### 8.2.1 `mlock()`

<!-- src: P0621-06 -->
`mlock()` 系统调用允许用户指定一段内存范围不得被回收，而应固定在内存中。它接受一个地址和一段要施加此操作的长度作为参数。

<!-- src: P0621-07 -->
实际效果是：指定范围中的页簇不会进入任何 LRU 链表（在概念上，它们被放在 `LRU_UNEVICTABLE` 链表中，但这条链表实际上并不存在，只是一个标记，表示根本不应将这些页簇放进链表）。详见 11.2 节。

<!-- src: P0621-08 -->
`mlock2()` 系统调用提供相同的功能，只是增加一个 `flags` 参数，允许指定 `MLOCK_ONFAULT`：该标志表示应锁定该范围，今后所有映射只要因缺页而调入内存，也应立即锁定。

<!-- src: P0621-09; source says all memory in the system -->
`munlock()` 系统调用撤销这一操作。此外还有 `mlockall()` 和 `munlockall()` 系统调用，分别锁定和解锁系统中的全部内存。

<!-- src: P0621-10 -->
`mlockall()` 系统调用可指定标志，而且必须至少指定一个：`MCL_CURRENT` 表示锁定当前的所有映射，`MCL_FUTURE` 表示锁定今后的所有映射；最后，`MCL_ONFAULT` 相当于 `mlockall()` 的 `MLOCK_ONFAULT`，使尚未驻留内存的映射在发生缺页异常时被锁定。

<!-- src: P0621-11a; paragraph continues on next physical page -->
默认情况下，以这种方式锁定内存会先将尚未驻留的内存调入，使其驻留，然后再锁定。`MLOCK_ONFAULT`

<!-- page: 622 -->

<!-- src: P0621-11b; continuation of previous paragraph -->
和 `MCL_ONFAULT` 标志会改变这种行为：它们锁定当前所有已驻留的内存，并将其余内存的锁定推迟到发生缺页异常时。

<!-- src: P0622-01 -->
锁定功能在 `struct vm_area_struct`（VMA）层面通过 `VM_LOCKED` 标志实现，并利用页簇标志 `PG_mlocked` 和 `PG_unevictable` 表示这些内存不得被回收。

<!-- src: P0622-02 -->
`mlock()` 系统调用由 `mlock()` 实现，如清单 8-63 所示。

<!-- src: P0622-03; Listing 8-63; exact source code -->
```text
615  SYSCALL_DEFINE2(mlock, unsigned long, start, size_t, len)
616  {
617          return do_mlock(start, len, VM_LOCKED);
618  }
```

<!-- src: P0622-04 -->
清单 8-63：`mm/mlock.c`：`mlock()` 系统调用

<!-- src: P0622-05 -->
`mlock()` 将实际锁定机制交给 `do_mlock()`（见清单 8-66），并指定对这段内存设置 `VM_LOCKED`。因此，范围内的所有内存都将设置 `PG_mlocked` 和 `PG_unevictable` 标志，从 LRU 链表移除，避免被回收。

<!-- src: P0622-06 -->
`mlock2()` 系统调用与此类似，由 `mlock2()` 实现，如清单 8-64 所示。

<!-- src: P0622-07; Listing 8-64; exact source code -->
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
```

<!-- src: P0622-08 -->
清单 8-64：`mm/mlock.c`：`mlock2()` 系统调用

<!-- src: P0622-09 -->
`mlock2()` 的行为与 `mlock()` 类似，但它还检查 `MLOCK_ONFAULT` 标志（如果设置了其他标志也会报错）；若提供该标志，就向 `do_mlock()`（见清单 8-66）同时传入 `VM_LOCKED` 和 `VM_LOCKONFAULT`。若未指定任何标志（即 `flags` 为零），则仅向 `do_mlock()` 传入 `VM_LOCKED`，此时该系统调用与 `mlock()` 的行为相同。

<!-- src: P0622-10 -->
`munlock()` 系统调用由 `munlock()` 实现，如清单 8-65 所示。

<!-- page: 623 -->

<!-- src: P0623-01; Listing 8-65; exact source code -->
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
```

<!-- src: P0623-02 -->
清单 8-65：`mm/mlock.c`：`munlock()` 系统调用

<!-- src: P0623-03 -->
`munlock()` 首先取得所给起始地址的去标记等效地址（这只与本书讨论范围之外的体系结构有关）。

<!-- src: P0623-04; extractor misclassified prose as heading -->
然后将整个范围按页对齐，以便解锁操作覆盖该范围触及的所有基本页。

<!-- src: P0623-05 -->
接着获取并最终释放 `struct mm_struct->mmap_lock` 信号量上的写锁。在临界区内，函数通过 `apply_vma_lock_flags()`（见清单 8-68）执行解锁，向 `flags` 参数传入零，表示清除所有锁定相关的 VMA 标志（并相应更新底层页簇标志，清除锁定状态，将内存重新放回用于回收的 LRU 链表）。

<!-- src: P0623-06 -->
为简洁起见，这里不分析 `mlockall()` 和 `munlockall()` 系统调用的实现；它们只是同一做法的变体。

<!-- src: P0623-07; Listing 8-66 begins; exact source code; PDF text layer wraps signature -->
```text
568  tatic __must_check int do_mlock(unsigned long start, size_t len, vm_flags_t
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

<!-- src: P0624-01; Listing 8-66 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0624-02 -->
清单 8-66：`mm/mlock.c`：`do_mlock()`

<!-- src: P0624-03 -->
`do_mlock()` 首先取得去标记地址（与本书讨论的体系结构无关），再通过 `can_do_mlock()` 进行简单的合理性检查；清单 8-67 将考察该函数。

<!-- src: P0624-04; Listing 8-67; exact source code -->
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

<!-- src: P0625-01 -->
清单 8-67：`mm/mlock.c`：`can_do_mlock()`

<!-- src: P0625-02 -->
`can_do_mlock()` 检查 `RLIMIT_MEMLOCK` 资源限制是否被设为完全不允许锁定内存；若并非如此，就可以继续。

<!-- src: P0625-03 -->
但若它确实禁止锁定，函数还会检查进程是否具备 `CAP_IPC_LOCK` 权限；有此权限便可覆盖限制，使进程仍获准改变内存的锁定状态。

<!-- src: P0625-04 -->
回到清单 8-66 的 `do_mlock()`：若这些基本检查失败就返回错误；通过后调整指定范围的长度和起点，使之按页对齐，从而覆盖包含所指定范围的所有页。

<!-- src: P0625-05 -->
函数尝试获取 `struct mm_struct->mmap_lock` 信号量上的写锁，并谨慎检查 `RLIMIT_MEMLOCK` 限制；若进程拥有 `CAP_IPC_LOCK` 权限，就覆盖该限制。

<!-- src: P0625-06 -->
所有检查都通过后，调用 `apply_vma_lock_flags()`（见清单 8-68）设置锁定标志。

<!-- src: P0625-07 -->
释放锁后，通过 `__mm_populate()`（见清单 8-61 和 8.1.9 节）填充整个范围，也就是通过缺页处理将其调入内存。

<!-- src: P0625-08 -->
需要注意的是，由 `__mm_populate()` 调用的 `populate_vma_page_range()`（见清单 8-62）会跳过设置了 `VM_LOCKONFAULT` 标志的 VMA，因此不会影响通过 `mlock2()` 并指定 `MLOCK_ONFAULT` 锁定的范围。

<!-- src: P0625-09 -->
下面考察被调用的 `apply_vma_lock_flags()`，见清单 8-68；省略调试断言。

<!-- src: P0625-10; Listing 8-68 begins; exact source code; source has 'tatic' -->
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

<!-- src: P0626-01; Listing 8-68 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0626-02 -->
清单 8-68：`mm/mlock.c`：`apply_vma_lock_flags()`

<!-- src: P0626-03 -->
`apply_vma_lock_flags()` 先检查范围溢出和空范围，然后通过 `find_vma()` 尝试找到第一个终点位于指定范围起点之后的 VMA（见第 4 章清单 4-24）。如果指定起点之后没有 VMA，或者找到的 VMA 起点仍在指定起点之后，均表示该范围无效，函数返回错误。

<!-- src: P0626-04 -->
随后逐个遍历指定范围中的 VMA，先用 `VM_LOCKED_CLEAR_MASK`（定义为 `VM_LOCKED` 和 `VM_LOCKONFAULT` 的按位补集）清除锁定标志，再设置指定标志。

<!-- src: P0626-05 -->
这样一来，同一个函数既可用于锁定，也可用于解锁内存范围。

<!-- src: P0626-06 -->
函数将 `tmp` 设为当前 VMA 的终点与整个待修改范围终点中较早的一个，然后调用 `mlock_fixup()` 完成主要工作。

<!-- src: P0626-07 -->
之后若发生错误便退出；否则还要正确处理 `mlock_fixup()` 在合并 VMA 过程中可能修改 `prev` 的情况。接着重新设置状态以供下一轮迭代；如果遍历已完成，或范围内下一个 VMA 无效，就退出。

<!-- page: 627 -->

<!-- src: P0627-01 -->
`mlock_fixup()` 处理应用新的 VMA 锁定标志所引发的 VMA 拆分或合并，相应设置这些标志，然后通过 `mlock_vma_pages_range()` 设置页簇层面的标志。

<!-- src: P0627-02 -->
为简洁起见，这里不详细考察这些函数。

<!-- src: P0627-03 -->
### 8.2.2 `mprotect()`

<!-- src: P0627-04 -->
`mprotect()` 系统调用允许用户修改描述一段虚拟内存范围的保护标志，例如调整该范围是否允许读取、写入或执行（以及一些与体系结构或栈有关的标志）。

<!-- src: P0627-05 -->
`mprotect()` 最终调用 `do_mprotect_pkey()` 执行修改。后者按照通常模式先检查指定范围是否有效，再通过 `mprotect_fixup()` 相应拆分或合并 VMA。

<!-- src: P0627-06 -->
由于 `mprotect()` 的行为相对直接，但内核实现冗长，且与这里考察的其他用户内存操作函数相似，因此不详细分析。

<!-- src: P0627-07 -->
### 8.2.3 `mremap()`

<!-- src: P0627-08 -->
`mremap()` 系统调用允许扩展、缩小及／或重新定位进程虚拟地址空间中已有的内存映射（即 VMA 的映射）。

<!-- src: P0627-09; source has unmatched parenthesis -->
默认情况下，如果空闲空间不足以执行该操作，它就会失败（例如，要扩展某个 VMA，而目标范围的上部已经存在另一个 VMA）。

<!-- src: P0627-10 -->
不过，`flags` 字段允许指定 `MREMAP_MAYMOVE`，从而允许移动 VMA；此时，指向原先映射内存范围的指针就会失效。

<!-- src: P0627-11 -->
如果用户还要求保留原映射，可以使用 `MREMAP_DONTUNMAP`（而且使用时必须同时指定 `MREMAP_MAYMOVE`）。它仅对私有匿名映射有效；其效果是保留但清零原映射，即原映射现在指向零页，所以读取时得到零，写入时则重新触发缺页异常。

<!-- src: P0627-12 -->
最后，`MREMAP_FIXED` 允许传入额外参数，指定一个按页对齐的固定地址，表明应将内存映射重新定位到哪里。指定该标志时，还必须同时指定 `MREMAP_MAYMOVE`。

<!-- src: P0627-13 -->
内核中由 `mremap()` 实现的 `mremap()` 系统调用十分精细，因为它必须考虑大量不同情形；为简洁起见，这里不作详细分析。

<!-- page: 628 -->

<!-- src: P0628-01 -->
### 8.2.4 `madvise()`

<!-- src: P0628-02 -->
`madvise()` 系统调用用于修改一段内存范围的属性，即提供“建议”。它被视为建议性质的接口，因为这个 API 能调整的内容，从总体上说主要影响性能。

<!-- src: P0628-03 -->
因此，通常不能保证所请求的操作一定会执行。

<!-- src: P0628-04 -->
内核之所以提供这一能力，是因为用户可能比内核更了解这段内存打算如何使用。

<!-- src: P0628-05 -->
清单 8-69 展示用户态接口。

<!-- src: P0628-06; Listing 8-69; exact source code -->
```text
int madvise(void *addr, size_t length, int advice);
```

<!-- src: P0628-07 -->
清单 8-69：`madvise()` 用户 API

<!-- src: P0628-08 -->
与所有内核内存接口一样，该函数以页为粒度操作，因此 `addr` 必须按页对齐（否则会产生 `-EINVAL` 错误），而 `length` 会向上取整到页大小的整数倍。

<!-- src: P0628-09 -->
函数的行为取决于 `advice` 字段指定的标志。该字段只指定一个标志，由它决定 `madvise()` 要做什么：

<!-- src: P0628-10 -->
- `MADV_RANDOM`：表示将随机访问这段内存，因此应尽量减少预读和后向读取。设置 VMA 标志 `VM_RAND_READ`。与 `MADV_NORMAL`、`MADV_SEQUENTIAL` 互斥。

<!-- src: P0628-11; source says VM_RAND_READ, likely typo -->
- `MADV_SEQUENTIAL`：表示将顺序访问这段内存，因此适合积极预读。设置 VMA 标志 `VM_RAND_READ`。与 `MADV_NORMAL`、`MADV_RANDOM` 互斥。

<!-- src: P0628-12; extractor split prose across code fence -->
- `MADV_NORMAL`：撤销此前对一段内存应用的 `MADV_RANDOM` 或 `MADV_SEQUENTIAL`。

<!-- src: P0628-13 -->
- `MADV_WILLNEED`：如果范围是匿名内存，就将其中全部内存从交换空间调入，并排空 LRU 批次，使尚在非 LRU 批次中的页簇进入适当的 LRU 向量。若是 shmem 映射，也将其从交换空间调入。若为文件后备内存，就触发对整个范围的预读。预读详情见第 9 章和 9.7 节。这等同于对文件调用 `posix_fadvise()` 并指定 `POSIX_FADV_WILLNEED`。

<!-- src: P0628-14a; list item continues on next physical page -->
- `MADV_DONTNEED`：解除整段内存范围的映射，即移除全部页表映射，并从底层页簇撤销反向映射（因而减少其 `_mapcount`）。这是一项会丢失数据的操作：若内存是匿名的，它不会被换出，数据会丢失；若为文件后备且已变脏，也不会立即写回磁盘。对通过 `mlock()` 锁定的内存，这项操作会失败。底层 VMA 不作调整，因此若再次访问这段内存，后备存储内容会再次通过缺页处理调入（不过匿名页

<!-- page: 629 -->

<!-- src: P0628-14b; continuation of previous list item -->
  将变为零页）。当用户态知道当前不需要某段内存、但将来可能还需要时，这项操作可用于释放它。

<!-- src: P0629-01; extractor split prose across code fence -->
- `MADV_DONTNEED_LOCKED`：与 `MADV_DONTNEED` 相同，但还会移除通过 `mlock()` 锁定的内存的映射。

<!-- src: P0629-02 -->
- `MADV_FREE`（仅限匿名内存）：将内存范围标为延迟释放。实际清除推迟到内存回收时进行，但回收会优先处理它。若内存已换出，映射就直接移除；若它位于交换缓存中（详见第 12 章），则释放缓存。

<!-- src: P0629-03 -->
- `MADV_REMOVE`（仅限文件后备内存）：从文件映射中移除页簇，本质上是在指定范围的文件映射中“打洞”，该范围随后映射到零页。要求映射为共享且可写，内存不得被锁定，文件系统还必须支持 `fallocate()` 的 `FALLOC_FL_PUNCH_HOLE` 模式。

<!-- src: P0629-04 -->
- `MADV_DONTFORK`：表示进程派生时不得将这段内存复制给子进程。设置 VMA 标志 `VM_DONTCOPY`。

<!-- src: P0629-05 -->
- `MADV_DOFORK`：撤销 `MADV_DONTFORK` 的效果，并清除 VMA 标志 `VM_DONTCOPY`。若设置了 VMA 标志 `VM_IO`，则会失败。

<!-- src: P0629-06 -->
- `MADV_WIPEONFORK`（仅限匿名内存）：标记这段内存应在进程派生时清零。内存必须为私有映射，而非共享映射。设置 VMA 标志 `VM_WIPEONFORK`。

<!-- src: P0629-07; extractor misclassified prose as code -->
- `MADV_KEEPONFORK`（仅限匿名内存）：撤销 `MADV_WIPEONFORK` 的效果。

<!-- src: P0629-08 -->
- `MADV_HWPOISON`：属于内核的内存故障功能；它通过将内存标记成仿佛被硬件损坏的状态来注入故障。本书不讨论该功能。

<!-- src: P0629-09 -->
- `MADV_SOFT_OFFLINE`：属于内核的内存故障功能；它通过软件手段使内存退出一般用途，效果如同将其下线。本书不讨论该功能。

<!-- src: P0629-10 -->
- `MADV_MERGEABLE`：属于内核同页合并（Kernel Same page Merging，KSM）功能，表示该内存范围适合 KSM 处理。本书不讨论该功能。

<!-- src: P0629-11; extractor misclassified prose as code -->
- `MADV_UNMERGEABLE`：撤销 `MADV_MERGEABLE` 的效果。

<!-- src: P0629-12 -->
- `MADV_HUGEPAGE`：标记这段内存适合透明大页（THP）合并。通常只有在 `/sys/kernel/mm/transparent_hugepage/enabled` 可调参数设为 `madvise` 时才需要指定它。大页不属于本书讨论范围。

<!-- src: P0629-13 -->
- `MADV_NOHUGEPAGE`：标记一段内存不适合合并为 THP。大页不属于本书讨论范围。

<!-- src: P0629-14; extractor split prose across code fence -->
- `MADV_DONTDUMP`：标记这段内存不得出现在核心转储中。设置 VMA 标志 `VM_DONTDUMP`。

<!-- src: P0629-15 -->
- `MADV_DODUMP`：撤销 `MADV_DONTDUMP` 的效果；不过，对于带有 `VM_SPECIAL` 位图中标志的非 hugetlb VMA，这项操作无效。

<!-- page: 630 -->

<!-- src: P0630-01 -->
- `MADV_COLD`：使内存范围中的页失活，因此在内存压力下它们更可能很快被回收。该标志用于标记近期不太可能使用的内存。

<!-- src: P0630-02 -->
- `MADV_PAGEOUT`：比 `MADV_COLD` 更强；立即直接回收该范围中的内存。

<!-- src: P0630-03 -->
- `MADV_POPULATE_READ`：通过 GUP 函数 `faultin_vma_page_range()` 立即对内存范围触发缺页异常，在触及内存时不对其写入，即不会触发写时复制。

<!-- src: P0630-04; extractor split prose across code fence -->
- `MADV_POPULATE_WRITE`：类似于 `MADV_POPULATE_READ`，但会触发写入缺页异常，即在需要时发生写时复制。

<!-- src: P0630-05 -->
注意，除 `madvise()` 系统调用外，还有 `process_madvise()` 系统调用，允许对远程进程提供内存使用建议。

<!-- src: P0630-06 -->
`madvise()` 系统调用由 `madvise()` 实现，`process_madvise()` 系统调用由 `process_madvise()` 实现。两者最终都调用 `do_madvise()`，如清单 8-70 所示（省略不属于本书讨论范围的块设备热插拔和内存故障逻辑，也省略与 x86-64 无关的地址标记去除操作）。

<!-- src: P0630-07; Listing 8-70 begins; exact source code; PDF text layer wraps signature -->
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

<!-- src: P0631-01; Listing 8-70 continued; exact source code -->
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
```

<!-- src: P0631-02 -->
清单 8-70：`mm/madvise.c`：`do_madvise()`

<!-- src: P0631-03 -->
可以看到，无论请求执行哪种操作，`do_madvise()`（清单 8-70）都会通过 `madvise_behavior_valid()`（见清单 8-71）确认该行为有效，并检查起始地址按页对齐；任一检查失败都返回错误码 `EINVAL`。

<!-- src: P0631-04 -->
此外，函数还检查指定范围的值是否大到可能溢出；如果范围为空，就直接报告操作成功。

<!-- src: P0631-05; Listing 8-71 begins; exact source code -->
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

<!-- src: P0632-01; Listing 8-71 continued; exact source code -->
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
```

<!-- src: P0632-02 -->
清单 8-71：`mm/madvise.c`：`madvise_behavior_valid()`

<!-- src: P0632-03 -->
这既能确认指定的 `madvise` 标志有效（即内核认识该标志），也能保证：若标志依赖特定功能，则该功能已在内核配置中启用。

<!-- src: P0632-04 -->
随后调用 `madvise_need_mmap_write()`，判断执行该操作是否需要以写方式获取 `struct mm_struct->mmap_lock` 读写信号量。其余操作只需以读方式获取这把锁，以保证遍历期间 VMA 保持稳定（关于这把关键的锁，详见第 4 章 4.3.4 节）。清单 8-72 将考察该函数。

<!-- src: P0632-05; Listing 8-72 begins; exact source code -->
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

<!-- src: P0633-01; Listing 8-72 continued; exact source code -->
```text
61          case MADV_POPULATE_WRITE:
62                  return 0;
63          default:
64                  /* be safe, default to 1. list exceptions explicitly */
65                  return 1;
66           }
67  }
```

<!-- src: P0633-02 -->
清单 8-72：`mm/madvise.c`：`madvise_need_mmap_write()`

<!-- src: P0633-03 -->
为谨慎起见，并避免在加锁不足的情况下执行写操作，除非某项命令被明确列入只需读锁的白名单（如这里列出的命令），否则该函数默认要求写锁。

<!-- src: P0633-04 -->
确定所需锁类型后，函数获取相应的锁，再通过 `madvise_walk_vmas()` 执行请求的行为（见清单 8-73）。后者又调用 `madvise_vma_behavior()` 逐个访问 VMA，并执行所需操作。

<!-- src: P0633-05; Listing 8-73 begins; exact source code; PDF text layer wraps signature -->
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

<!-- src: P0634-01; Listing 8-73 continued; exact source code -->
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
```

<!-- src: P0634-02 -->
清单 8-73：`mm/madvise.c`：`madvise_walk_vmas()`

<!-- src: P0634-03 -->
`madvise_walk_vmas()` 遍历指定范围内的所有 VMA，对每个 VMA 执行 `visit()` 函数。如果在任何阶段发现空隙，就将最终返回的错误值设为 `ENOMEM`，但仍会对范围内全部有效 VMA 执行操作。

<!-- src: P0634-04 -->
首先使用 `find_vma_prev()` 找到第一个 `struct vm_area_struct->vm_end` 大于 `start` 的 VMA，并找出它前面的 VMA（如果存在）。

<!-- src: P0634-05 -->
如果起始地址超过所找到 VMA 的起点，就将 `prev` 设为同一个 VMA，因为 `prev` 用于跟踪范围起点之前的第一个 VMA。

<!-- src: P0634-06 -->
然后进入循环，在遍历指定范围内的各个 VMA 时不断更新 `start`。

<!-- src: P0634-07 -->
若找不到 VMA，就表示 `start` 已超过已映射 VMA 的范围，因而后面不可能还有可考察的 VMA；函数直接返回 `ENOMEM` 并退出。

<!-- src: P0634-08a; paragraph continues on next physical page -->
由于 `find_vma_prev()`（以及它调用的 `find_vma()`；后者见第 4 章清单 4-24）找到的是第一个终点超过

<!-- page: 635 -->

<!-- src: P0634-08b; continuation of previous paragraph -->
指定地址的 VMA，因此返回的 VMA 起点可能位于该地址之后。

<!-- src: P0635-01 -->
`madvise_walk_vmas()` 会检查这种情况：由于范围跨过了一个空隙，它将错误状态记为 `ENOMEM`，并把 `start` 重设为该 VMA 的起点。若该起点已超过指定范围的终点，就说明范围无效，而且后面没有更多 VMA 可考察，于是退出。

<!-- src: P0635-02 -->
接下来把 `tmp` 设为当前 VMA 的终点与指定范围的终点中较小的一个，从而得到该 VMA 中需要应用 `visit()` 的范围，然后调用它。若这一操作发生错误，就返回相应错误值。

<!-- src: P0635-03 -->
注意，函数会传入一个指向 `prev` 的指针；如果调用方使用这一参数，`prev` 就会被更新。

<!-- src: P0635-04 -->
此时将 `start` 重设为 `tmp`。`tmp` 是当前所考察 VMA 的独占上界，因此指向刚考察完的 VMA 终点之后的位置。

<!-- src: P0635-05 -->
由于调用方可能更新 `prev`，将其设为刚考察的 VMA，而且 VMA 合并可能将该 VMA 与后继 VMA 合为一体，因此必须考虑 `start` 落在 `prev` 终点之前的情形；若发生这种情况，就把 `start` 调整到该 VMA 的独占终点。

<!-- src: P0635-06 -->
接着检查遍历是否已经完成：若 `start` 等于或超过 `end`，就退出循环。

<!-- src: P0635-07 -->
最后，若 `prev` 存在，就用它找到下一个待考察的 VMA；否则调用 `find_vma()`（见清单 4-24）寻找下一个 VMA。

<!-- src: P0635-08 -->
有关 VMA 遍历的更多内容，参见第 4 章 4.4.5 节。由 `madvise()` 系统调用使用时，`madvise_walk_vmas()` 的 `visit` 参数设为 `madvise_vma_behavior()`；清单 8-74 将考察它。

<!-- src: P0635-09 -->
还可能传给 `madvise_walk_vmas()` 的另一个函数是 `madvise_vma_anon_name()`；不过，它由设置了 `PR_SET_VMA_ANON_NAME` 的 `prctl()` 调用，因此不在这里的讨论范围内。

<!-- src: P0635-10; Listing 8-74 begins; exact source code -->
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

<!-- src: P0636-01; Listing 8-74 continued; exact source code -->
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

<!-- src: P0637-01; Listing 8-74 continued; exact source code -->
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
```

<!-- src: P0637-02 -->
清单 8-74：`mm/madvise.c`：`madvise_vma_behavior()`

<!-- src: P0637-03 -->
这里不逐一考察 `madvise_vma_behavior()` 支持的每种行为的细节。不过要注意：对于未将所请求操作全部交由辅助函数执行、而是要修改 VMA 的情况，函数调用 `madvise_update_vma()` 对 VMA 应用改动；清单 8-75 将考察它。

<!-- src: P0637-04; Listing 8-75 begins; exact source code; PDF text layer wraps signature -->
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

<!-- src: P0638-01; Listing 8-75 continued; exact source code; PDF text layer wraps expression -->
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

<!-- src: P0639-01; Listing 8-75 continued; exact source code -->
```text
187                  if (error)
188                          return error;
189           }
190
191          return 0;
192  }
```

<!-- src: P0639-02 -->
清单 8-75：`mm/madvise.c`：`madvise_update_vma()`

<!-- src: P0639-03 -->
`madvise_update_vma()` 假定可能发生变化的只有标志或匿名 VMA 名称，因此先检查两者是否改变；若均未改变，就没有事情要做，直接退出。

<!-- src: P0639-04 -->
否则，必须判断该 VMA 能否与紧邻其前或其后的 VMA 合并。函数先尝试合并 VMA；若合并失败，而且待修改范围并未覆盖整个 VMA，就拆分该 VMA（记住，同一 VMA 内的内存具有相同属性，因此改变标志或名称就要求建立新的 VMA）。

<!-- src: P0639-05; source has Listing ?? placeholder -->
VMA 合并由 `vma_merge()` 完成；本书从第 5 章 5.1.1 节的清单 ?? 开始考察它。VMA 拆分由 `__split_vma()` 处理；同一章的清单 5-47 和 5.1.4 节对此作了分析。

<!-- src: P0639-06 -->
至此，我们已考察 `madvise()` 系统调用实现的一般结构。为简洁起见，各种操作的详细实现尚未展开。不过，进一步分析清单 8-74 中 `madvise_vma_behavior()` 所引用的函数，就能了解这些操作各自如何实现。
