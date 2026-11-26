<!-- page: 286 -->

# 5

内存映射

正如第 3 章“虚拟内存”中所探讨的，现代操作系统的一项关键能力是能够随心所欲地映射虚拟内存，并赋予其所需的属性。这种做法被称为内存映射，我们将在本章中详细探讨这一主题。

考察图 5-1 中所示的进程在内存中的布局。

![Vector illustrations or tables on PDF page 286](../images/page-0286-vector-snapshot.png)

<!-- page: 287 -->

栈

程序断点

堆

```text
.bss
.data
.rodata
```

虚拟

```text
.text
```

地址

图 5-1：内存中简化的 ELF 映像布局

进程分配内存主要有两种手段——brk() 系统调用和 mmap() 系统调用。

进程的代码存储在 .text 段中，只读静态数据存储在 .rodata 中，已初始化的静态数据存储在 .data 中，未初始化的数据存储在 .bss 中。

任何非平凡的程序都需要动态分配的内存，这有两种形式——自动扩展的栈，以及对于大多数架构（包括 x86-64）向下增长的内存区域。栈的扩展和收缩通过缺页异常自动发生（参见 6.10 节），无需程序作者显式执行任何操作*。然而，如果所需的内存对于栈来说太大，或者其生命周期超出了当前正在运行的函数的范围，则必须从堆中分配。

程序员熟悉的用于从堆中分配内存的两个主要函数是 malloc() 和 mmap()，其中前者更为常见。

### 5.0.1 程序断点

扩展进程使用的动态内存的经典方法是扩展程序断点（program break）。它从 .bss 节的上界开始（并初始化为该值），代表被称为堆的进程内存部分。

malloc() 分配器根据用户态的分配请求扩展和缩小该区域，这通常用于较小的分配，而较大的分配则推迟到 mmap() 处理。

*. 尽管它可以在运行时通过变长数组（VLAs）或使用如 alloca() 之类的函数进行操纵。

![Vector illustrations or tables on PDF page 287](../images/page-0287-vector-snapshot.png)

<!-- page: 288 -->

程序断点通常由标准 C 库函数 sbrk() 操纵，该函数根据指定的偏移量递增或递减程序断点，通过调用 sbrk(0) 可以获取当前的程序断点。一个不太有用的版本是 brk() 函数，它将程序断点设置为特定地址。

这两个函数底层都是 brk() 系统调用，它调整程序断点并调整虚拟内存区域（VMA）以标记新的堆为有效。我们在清单 5-1 中对其进行考察。

```text
153  SYSCALL_DEFINE1(brk, unsigned long, brk)
154  {
155          unsigned long newbrk, oldbrk, origbrk;
156          struct mm_struct *mm = current->mm;
157          struct vm_area_struct *next;
158          unsigned long min_brk;
159          bool populate;
160          bool downgraded = false;
161          LIST_HEAD(uf);
162
163          if (mmap_write_lock_killable(mm))
164                  return -EINTR;
165
166          origbrk = mm->brk;
...
179          min_brk = mm->start_brk;
...
181          if (brk < min_brk)
182                  goto out;
183
184           /*
185           * Check against rlimit here. If this check is done later after the
test
186           * of oldbrk with newbrk then it can escape the test and let the data
187           * segment grow beyond its set limit the in case where the limit is
188           * not page aligned -Ram Gupta
189            */
190          if (check_data_rlimit(rlimit(RLIMIT_DATA), brk, mm->start_brk,
191                                mm->end_data, mm->start_data))
192                  goto out;
193
194          newbrk = PAGE_ALIGN(brk);
195          oldbrk = PAGE_ALIGN(mm->brk);
196          if (oldbrk == newbrk) {
197                  mm->brk = brk;
198                  goto success;
199           }
200
201           /*
```

<!-- page: 289 -->

```text
202           * Always allow shrinking brk.
203           * __do_munmap() may downgrade mmap_lock to read.
204            */
205          if (brk <= mm->brk) {
206                  int ret;
207
208                    /*
209                   * mm->brk must to be protected by write mmap_lock so update
it
210                   * before downgrading mmap_lock. When __do_munmap() fails,
211                   * mm->brk will be restored from origbrk.
212                     */
213                  mm->brk = brk;
214                  ret = __do_munmap(mm, newbrk, oldbrk-newbrk, &uf, true);
215                  if (ret < 0) {
216                          mm->brk = origbrk;
217                          goto out;
218                  } else if (ret == 1) {
219                          downgraded = true;
220                    }
221                  goto success;
222           }
223
224          /* Check against existing mmap mappings. */
225          next = find_vma(mm, oldbrk);
226          if (next && newbrk + PAGE_SIZE > vm_start_gap(next))
227                  goto out;
228
229          /* Ok, looks good - let it rip. */
230          if (do_brk_flags(oldbrk, newbrk-oldbrk, 0, &uf) < 0)
231                  goto out;
232          mm->brk = brk;
233
234  success:
235          populate = newbrk > oldbrk && (mm->def_flags & VM_LOCKED) != 0;
236          if (downgraded)
237                  mmap_read_unlock(mm);
238           else
239                  mmap_write_unlock(mm);
240          userfaultfd_unmap_complete(mm, &uf);
241          if (populate)
242                  mm_populate(oldbrk, newbrk - oldbrk);
243          return brk;
244
245  out:
246          mmap_write_unlock(mm);
247          return origbrk;
```

<!-- page: 290 -->

```text
248  }
Listing 5-1: mm/mmap.c: syscall: brk()
```

我们在系统调用周围获取 struct mm_struct->mmap_lock 信号量的写锁，因为我们可能会操纵 VMA。

然后我们执行一系列健全性检查——确保请求的程序断点不小于堆的起始位置（mm->start_brk），并且未超过 RLIMIT_DATA 资源限制（通过 check_data_rlimit() 检查）。

我们将现有的和候选的页断点值进行页对齐，然后检查断点保持不变这一简单情况。在这些初步检查完成后，我们就能执行实际操作：

- 如果调用者试图缩小程序断点，这总是成功的，并通过 __do_munmap() 利用共享的 munmap() 代码路径。在此过程中，它可能会将写 mmap_lock 降级为读锁。

- 否则，我们调用关键的 VMA 函数 find_vma() 来查找跟随或包含此地址的第一个 VMA（如果存在），并通过 vm_start_gap() 检查我们是否与任何后续 VMA 之间至少保留了一页的空间（该函数考虑了如果下一个 VMA 向下增长则需要栈保护间隙的情况），如果没有，我们中止操作。

- 最后，我们通过 do_brk_flags() 执行实际的程序断点调整，我们将在下文详细考察该函数。

在成功执行程序断点调整后，我们执行一些清理任务，并通过 mm_populate() “填充”（即触发缺页异常以调入）内存范围，如果页断点被扩展了，除非调用了 mlockall() 并设置了 MCL_FUTURE 标志，这表明所有未来的内存都应该被 mlock 锁定，因此必须在内存被使用时允许缺页调入。

执行页断点扩展繁重工作的核心函数是 do_brk_flags()，如清单 5-2 所示。

```text
2968 /*
2969   *  this is really a simplified "do_mmap".  it only handles
2970   *  anonymous maps.  eventually we may be able to do some
2971   *  brk-specific accounting here.
2972   */
2973 static int do_brk_flags(unsigned long addr, unsigned long len, unsigned long
flags, struct list_head *uf)
2974 {
2975          struct mm_struct *mm = current->mm;
2976          struct vm_area_struct *vma, *prev;
2977          struct rb_node **rb_link, *rb_parent;
2978          pgoff_t pgoff = addr >> PAGE_SHIFT;
2979          int error;
2980          unsigned long mapped_addr;
2981
```

<!-- page: 291 -->

```text
2982          /* Until we need other flags, refuse anything except VM_EXEC. */
2983          if ((flags & (~VM_EXEC)) != 0)
2984                  return -EINVAL;
2985          flags |= VM_DATA_DEFAULT_FLAGS | VM_ACCOUNT | mm->def_flags;
2986
2987          mapped_addr = get_unmapped_area(NULL, addr, len, 0, MAP_FIXED);
2988          if (IS_ERR_VALUE(mapped_addr))
2989                  return mapped_addr;
2990
2991          error = mlock_future_check(mm, mm->def_flags, len);
2992          if (error)
2993                  return error;
2994
2995          /* Clear old maps, set up prev, rb_link, rb_parent, and uf */
2996          if (munmap_vma_range(mm, addr, len, &prev, &rb_link, &rb_parent, uf))
2997                  return -ENOMEM;
2998
2999          /* Check against address space limits *after* clearing old maps... */
3000          if (!may_expand_vm(mm, flags, len >> PAGE_SHIFT))
3001                  return -ENOMEM;
3002
3003          if (mm->map_count > sysctl_max_map_count)
3004                  return -ENOMEM;
3005
3006          if (security_vm_enough_memory_mm(mm, len >> PAGE_SHIFT))
3007                  return -ENOMEM;
3008
3009          /* Can we just expand an old private anonymous mapping? */
3010          vma = vma_merge(mm, prev, addr, addr + len, flags,
3011                          NULL, NULL, pgoff, NULL, NULL_VM_UFFD_CTX, NULL);
3012          if (vma)
3013                  goto out;
3014
3015           /*
3016           * create a vma struct for an anonymous mapping
3017            */
3018          vma = vm_area_alloc(mm);
3019          if (!vma) {
3020                  vm_unacct_memory(len >> PAGE_SHIFT);
3021                  return -ENOMEM;
3022           }
3023
3024          vma_set_anonymous(vma);
3025          vma->vm_start = addr;
3026          vma->vm_end = addr + len;
3027          vma->vm_pgoff = pgoff;
3028          vma->vm_flags = flags;
```

<!-- page: 292 -->

```text
3029          vma->vm_page_prot = vm_get_page_prot(flags);
3030          vma_link(mm, vma, prev, rb_link, rb_parent);
3031 out:
3032          perf_event_mmap(vma);
3033          mm->total_vm += len >> PAGE_SHIFT;
3034          mm->data_vm += len >> PAGE_SHIFT;
3035          if (flags & VM_LOCKED)
3036                  mm->locked_vm += (len >> PAGE_SHIFT);
3037          vma->vm_flags |= VM_SOFTDIRTY;
3038          return 0;
3039 }
Listing 5-2: mm/mmap.c: do_brk_flags()
```

为了避免重复，我们将在此处检查逻辑，但不会深入探讨，因为该方法与 mmap() 大体相同，我们将在 5.0.2 节中检查底层细节。

我们从一个检查开始——如果设置了 flags 参数，则只有 VM_EXEC vmap 标志是有效的。在通常的 brk() 系统调用代码路径中，此值为零到 0，因此我们可以忽略这一点。

然后，flags 被默认设置为 struct mm_struct->def_flags 指定的默认标志，VM_ACCOUNT 表示内存应被计为被该进程的用户态部分使用，以及 VM_DATA_DEFAULT_FLAGS 指定所有数据页的默认标志集。

对于 x86-64，这被别名为 VM_DATA_FLAGS_TSK_EXEC，它设置 VM_READ、VM_WRITE、VM_MAYREAD、VM_MAYWRITE、VM_MAYEXEC（如果用户指定可执行堆，它可以被设置为 VM_EXEC，但这将是不寻常的！）。

然后我们执行以下步骤：

1. 通过调用 get_unmapped_area()（参见 5.0.5 节）来确认我们希望扩展程序断点（program break）进入的内存是有效的，指定 MAP_FIXED 以表明仅指定的地址是可接受的。请注意，在 x86-64 上，尽管函数名称如此，它仅检查大小增加不超过最大允许值，并且不执行进一步检查，因此地址实际上可能已被映射（尽管执行 brk() 系统调用时不应出现这种情况，因为我们已经断言该范围是清晰的）。

```text
2. Check that we don’t exceed the RLIMIT_MEMLOCK limit if mlockall() has been
called with MCL_FUTURE set via mlock_future_check().
```

3. 通过 munmap_vma_range() 解除该范围内所有现有映射——对于 brk() 系统调用，这将没有影响，因为我们已经断言，在锁下，不存在这样的映射。然而，vm_brk_flags()，它也调用 do_brk_flags()，并不做出这样的保证，因此此检查更适用于该调用者。

4. 通过 may_expand_vm() 检查我们是否被允许基于地址空间限制 RLIMIT_AS 和数据限制 RLIMIT_DATA 扩展我们的 vm 空间。

5. 检查由 vm.max_map_count 可调参数设置的总映射计数是否未超过。

<!-- page: 293 -->

6. 通过 security_vm_enough_memory_mm() 检查以确保我们有足够的内存，并且我们的内存使用不违反系统中的任何安全规则。

7. 尝试通过 vma_merge() 简单地扩展前一个或后一个 VMA 以包含新区域。

8. 如果这不可能，我们通过 vm_area_alloc() 分配一个新的 VMA，通过 vma_set_anonymous() 将其标记为匿名，设置其核心标志，并通过 vma_link() 将其链接到周围的 VMA。

无论是否合并，我们都会更新 mmap 统计信息并设置 VMA 的 VM_SOFTDIRTY 标志。

请注意，我们将在下面更详细地检查其中一些被调用的函数，因为这大量借用了更广泛的 mmap() 功能。

重要的是要注意，brk() 和 sbrk() 都不是用户应直接使用的函数，而应仅由 malloc() 和 free() 实现中的用户态分配器使用。

事实上，如果你尝试自己使用这些函数，你很可能会破坏用户态分配器的操作，当然你不能期望程序断点不会被它移动。

在绝大多数情况下，用户无需关心任何内核内存接口。然而，在某些情况下，需要内存映射文件，或者需要对映射进行更细粒度的控制，这时 mmap() 就派上用场了：

### 5.0.2 mmap()

mmap() 可以说是用户态与内核之间用于映射内存的关键接口，因此值得进行详尽的考察。让我们首先通过清单 5.0.2 来考察用户态接口本身。

```text
void *mmap(void *addr, size_t length, int prot, int flags,
int fd, off_t offset);
```

该函数根据这些参数将内存映射到虚拟地址空间（virtual address space），返回映射区域的页对齐（page-aligned）虚拟地址，或者返回 MAP_FAILED（即 (void *)-1），并将 errno 设置为出现的错误。

考察每个参数：

- addr – 如果返回的地址不重要（这是调用此函数的典型方式），则此值为 NULL；否则，它是映射应起始的虚拟地址。如果设置了 MAP_FIXED 标志，则在此地址进行映射是硬性要求（如果无法在此处映射，函数将返回错误）。否则，它是一个提示（hint），内核会尽力满足，但可能无法做到。

<!-- page: 294 -->

内核映射的所有内存都是页对齐的，因此如果指定的提示地址未对齐，内核会将其页对齐。如果指定了 MAP_FIXED 且地址未页对齐，则会发生错误。

- length – 要映射的内存大小，以字节为单位。映射的实际大小将是页对齐的，因此该值将向上舍入到最近的基页（base page）。

- prot – 这决定了内存的预期访问方式，并映射到 VMA 标志。PROT_NONE（作为单个值而非标志设置）表示内存完全不可访问*，PROT_READ、PROT_WRITE 和 PROT_EXEC 可以组合使用，以指示内存是否可读、可写或可执行。PROT_READ、PROT_WRITE 和 PROT_EXEC 分别通过 calc_vm_prot_bits() 转换为 VM_READ、VM_WRITE 和 VM_EXEC。

- flags – 这些决定了分配的特性，我们将在下文进行考察。

- fd – 如果映射是匿名的，则此值应设置为 -1。否则，它指定要映射的文件描述符。在映射完成后，可以安全地关闭此文件描述符。

- offset – 这仅在映射文件时有意义，并确定从文件中的哪个偏移量（以字节为单位）开始映射。它必须是页对齐的，否则将返回 -EINVAL 错误。在映射时，偏移量可以超出文件的大小，因为文件大小未来可能会变化，从而使映射变得有效。然而，如果在偏移量无效时访问文件，将引发缺页异常。

### 5.0.3 mmap 映射标志

改变映射行为的标志通过 flags 字段传递（每个标志都可以按位组合）。

这些标志要么在内核中被直接引用，要么通过 calc_vm_flag_bits() 直接转换为 VMA 标志（适用于 MAP_GROWSDOWN、MAP_LOCKED 和 MAP_SYNC）（注意 _calc_vm_trans() 只是确定标志是否设置的一种优化手段），如清单 5-3 所示。

```text
146  /*
147   * Combine the mmap "flags" argument into "vm_flags" used internally.
148   */
149  static inline unsigned long
150  calc_vm_flag_bits(unsigned long flags)
151  {
```

*. 虽然这看起来可能有些无意义，但 PROT_NONE 在保留稍后使用 MAP_FIXED 覆盖的虚拟内存范围（有关此功能的更多详细信息，见下文）或在用户态中实现保护页（guard pages）时可能很有用，即如果触碰该内存，就会生成缺页异常。这些保护页可以放置在有效内存范围的末尾，以保护免受缓冲区溢出或其他超出范围的内存访问的影响，从而缓解利用或错误代码。

<!-- page: 295 -->

```text
152          return _calc_vm_trans(flags, MAP_GROWSDOWN,  VM_GROWSDOWN ) |
153                 _calc_vm_trans(flags, MAP_LOCKED,     VM_LOCKED    ) |
154                 _calc_vm_trans(flags, MAP_SYNC,       VM_SYNC      ) |
155                 arch_calc_vm_flag_bits(flags);
156  }
Listing 5-3: include/linux/mman.h: calc_vm_flag_bits()
```

考察可以通过 flags 字段传递的每个可能标志：

- MAP_PRIVATE – 与 MAP_SHARED 互斥。表示应获取写时复制（Copy On Write, COW）映射。这可以用于匿名映射和文件后备映射。通常，它与 MAP_ANONYMOUS 组合使用，以指示需要非共享的匿名映射。然而，它也可以用于文件后备映射，在这种情况下，它具有非常具体的语义——成为对底层页缓存条目的写时复制只读映射。如果对此映射进行写入，则触发写时复制，映射表现得就像匿名映射一样，只是用映射文件的内容进行初始化。然而，如果在此之后文件中的页被截断（如果文件被删除、覆盖或缩小大小，可能会发生这种情况），匿名页将被释放，并恢复为写时复制页缓存映射（如果访问的页在文件中不存在数据，则触发 SIGBUS）。有关此功能如何工作的更多详细信息，请参见第 6.6 节。

- MAP_SHARED – 表示多个进程可能映射相同的底层物理内存。这可以用于匿名映射和文件后备映射，后者意味着映射相同文件的每个进程也映射相同的页缓存页。共享匿名内存对于在 fork 出的进程之间共享内存很有用，因为它防止映射采用写时复制语义。在幕后，内存实际上被映射为 /dev/zero 的已删除副本，有效地驻留在 tmpfs 中（通过 shmem_zero_setup() 设置），然而就所有意图和目的而言，它是一个匿名映射。

- MAP_SHARED_VALIDATE – 出于遗留兼容性原因，MAP_SHARED 标志不会确认 flags 参数仅包含有效标志。如果需要检查，请使用 MAP_SHARED_VALIDATE 代替。

- MAP_ANON/MAP_ANONYMOUS – 表示底层映射应仅由 RAM 支持，并且在缺页调入时，应分配物理内存来支持它。

- MAP_POPULATE – 使用内核的 GUP 功能立即调入映射的内存（参见第 8.1.2 节）。这会调用 mm_populate() 函数（进而调用 __mm_populate()）。注意，这种调入是尽力而为的，如果在调入过程中发生错误，它将被忽略，因此

<!-- page: 296 -->

以这种方式映射的内存仍可能导致缺页异常。

- MAP_FIXED – 表示 addr 参数不是提示，而是硬性要求。指定的地址必须适合该架构的虚拟映射，这通常意味着它必须是页对齐的，否则将导致错误。重要的是要注意，此标志会导致 mmap() 解除映射在指定地址处已经存在的任何映射，因此这是一个相当危险的标志，在典型用法中，应仅用于覆盖已经存在的映射（可能是 PROT_NONE 映射），以确保映射不会被意外覆盖。

- MAP_FIXED_NOREPLACE – 这与 MAP_FIXED 标志等效，只是避免了危险的解除映射（即替换）行为，如果映射会这样做，则返回错误。

- MAP_GROWSDOWN – 指示该映射是一个栈，并且应该向下增长（这是一个用户定义的栈，因此不受架构相关的程序栈增长方向约束）。以这种方式映射的内存具有栈的特殊性质，即有效的 VMA 范围不一定是静态的。当访问栈起始地址下方的未映射内存时，不会引发段错误（segfault），而是调用 expand_downwards()，该函数将 VMA 的起始地址扩展以涵盖直到并包括引发缺页异常的地址的范围（有关此操作的详细信息，请参见第 6.10 节）。栈扩展由 RLIMIT_STACK 限制控制，该限制在缺页异常时进行检查，可以将其设置为无限制，在这种情况下，栈扩展仅受过度提交设置（参见第 4.1 节）以及用户指定的 RLIMIT_AS 和 RLIMIT_DATA 限制约束。内核通过在栈底部和紧邻的前一个映射*之间维护一个 stack_guard_gap 字节的间隙来避免与其他映射发生冲突。这可以通过内核命令行参数 stack_guard_gap 进行配置，但默认值为 256 个基本页，对于 x86-64 架构而言，这意味着 1 MiB。

- MAP_LOCKED – 指示为此映射调入的所有内存都应被 mlock()（有关此操作的更多信息，请参见第 8.2.1 节）。这相当于设置 VM_LOCKED VMA 标志。像这样锁定内存的目的是防止其被内存回收或交换出去。这对于用户要求必须严格驻留在内存中的内存区域是必要的，尽管这样做会增加内存压力。如果指定了此标志，则隐含 MAP_POPULATE（在 do_mmap() 中进行检查）。由于该函数忽略在

*. 对于程序栈向上增长的架构，它们在栈上方维护此间隙，但这与讨论无关，因为通过 mmap() 创建的栈只能向下增长。无论架构如何，该间隙在两个方向上都被强制执行。

<!-- page: 297 -->

调入内存时发生的任何错误，因此这并不保证不会发生进一步的缺页异常。正如 mmap() 文档所指出的，如果不希望出现这种缺页行为，则应单独使用 mlock() 来保证内存已被调入。

- MAP_NORESERVE – 指示不应为映射保留交换空间。其实际影响如下：

– 包含该映射的 VMA 将设置 VM_NORESERVE 标志，除非过度提交模式（参见第 4.1 节）设置为 OVERCOMMIT_NEVER，后者会覆盖此设置*。 – 否则，包含该映射的 VMA 被 accountable_mapping() 判定为不可记账，导致 VMA 标志 VM_ACCOUNT 未被设置。 – 因此，在 OVERCOMMIT_GUESS 过度提交模式下映射非栈内存时，__vm_enough_memory() 中的空闲内存检查不会执行（在此模式下，该检查仅验证映射大小不超过已安装的物理内存总量与交换空间之和）。由 security_vm_enough_memory_mm() 调用的安全钩子也不会运行。 – 对于 OVERCOMMIT_ALWAYS 模式也是如此，但该模式始终允许过度提交，因此通常没有影响，除非安全钩子原本会禁止该映射。 – 因此，对于除 OVERCOMMIT_NEVER 以外的过度提交模式，在 /proc/meminfo 中看到的 Committed_AS 统计信息不会更新（在映射/取消映射时不会调用 vm_acct_memory()）。 – 无论如何，只有可写的私有映射才是可记账的，因此此映射标志仅对私有匿名映射或 MAP_PRIVATE 文件后备映射有意义。

- MAP_SYNC – 这仅对共享映射有意义，并且要求同时指定 MAP_SHARED_VALIDATE，因为如果仅指定 MAP_SHARED，该标志会在 do_mmap() 中通过应用 LEGACY_MAP_MASK 被显式屏蔽。该标志仅对 DAX（提供对类内存设备的直接访问，不经过页缓存中介）有意义，导致在写缺页异常时刷新脏元数据，由 dax_fault_is_synchronous() 检查。DAX 超出了本书的范围。该标志由 calc_vm_flag_bits() 映射为 VM_SYNC。

- MAP_UNINITIALIZED – 出于安全原因，由 mmap() 映射的匿名页始终会被清零。然而，仅在无 MMU 系统上，且仅当设置了 CONFIG_MMAP_ALLOWED_UNINITIALIZED 时，如果设置了 MMAP_UNINITIALIZED 标志，则允许未初始化的匿名映射。由于这会引入巨大的安全漏洞，因此这仅用于嵌入式设备，并且实际上仅限于那些不具备 MMU 的设备，因此在 x86-64 等现代架构上，这根本不被允许。

*. 除了 hugetlb，但这超出了本次讨论的范围。

<!-- page: 298 -->

- MAP_32BIT – 仅针对 x86 架构实现。指示映射应仅映射到虚拟地址空间的前 32 位中。这由 arch_get_unmapped_area() 检查，该函数使用传统的自底向上 mmap 布局，起始地址和结束地址由 find_start_end() 约束以适配 32 位范围。如果映射未指定为传统模式，则调用 arch_get_unmapped_area_topdown()，但该函数会显式检查 MAP_32BIT，如果存在则回退到传统模式。

- MAP_HUGETLB, MAP_HUGE_2MB, MAP_HUGE_1GB – MAP_HUGETLB 指定应使用 hugetlb 大页，大页的大小由后两个标志指定。这由 hugetlb 逻辑处理，超出了本文范围。

- MAP_NONBLOCK – 一个遗留标志，目前会导致一种奇怪的行为：如果同时设置了 MAP_POPULATE，则取消 MAP_POPULATE 操作。这在遥远的过去曾做过更多事情。

- MAP_STACK – 不起作用。未来可能会起作用。

- MAP_FILE – 已弃用并被忽略。

- MAP_DENYWRITE – 已弃用并被忽略。

- MAP_EXECUTABLE – 已弃用并被忽略。

### 5.0.4 mmap 内核实现

mmap() 系统调用的实现是特定于架构的。我们在清单 5-4 中考察 x86-64 版本。

```text
86  SYSCALL_DEFINE6(mmap, unsigned long, addr, unsigned long, len,
87                  unsigned long, prot, unsigned long, flags,
88                  unsigned long, fd, unsigned long, off)
89  {
90          if (off & ~PAGE_MASK)
91                  return -EINVAL;
92
93          return ksys_mmap_pgoff(addr, len, prot, flags, fd, off >> PAGE_SHIFT);
94  }
Listing 5-4: arch/x86/kernel/sys_x86_64.c: syscall:mmap()
```

这会调用 ksys_mmap_pgoff()，该函数具有与 mmap() 函数相同的参数，只是偏移量以页为单位表示，而不是以字节为单位*（排除范围之外的大页处理），如清单 5-5 所示。

```text
1548 unsigned long ksys_mmap_pgoff(unsigned long addr, unsigned long len,
1549                                unsigned long prot, unsigned long flags,
```

*. 这被 mmap2() 系统调用所利用，该系统调用允许在 off_t 为 32 位且需要能够进行更大偏移量的系统上避免溢出。该系统调用被别名为 mmap_pgoff()，后者直接调用 ksys_mmap_pgoff()。

<!-- page: 299 -->

```text
1550                                unsigned long fd, unsigned long pgoff)
1551 {
1552          struct file *file = NULL;
1553          unsigned long retval;
1554
1555          if (!(flags & MAP_ANONYMOUS)) {
1556                  audit_mmap_fd(fd, flags);
1557                  file = fget(fd);
1558                  if (!file)
1559                          return -EBADF;
...
1584           }
1585
1586          retval = vm_mmap_pgoff(file, addr, len, prot, flags, pgoff);
...
1588          if (file)
1589                  fput(file);
1590          return retval;
1591 }
Listing 5-5: mm/mmap.c: ksys_mmap_pgoff()
```

这基本上是对 vm_mmap_pgoff() 的透传，获取用于文件后备映射的 struct file，并通过 fget() 增加其引用计数。考察 vm_mmap_pgoff()（省略范围之外的 userfaultfd 逻辑），如清单 5-6 所示。

```text
539  unsigned long vm_mmap_pgoff(struct file *file, unsigned long addr,
540          unsigned long len, unsigned long prot,
541          unsigned long flag, unsigned long pgoff)
542  {
543          unsigned long ret;
544          struct mm_struct *mm = current->mm;
545          unsigned long populate;
546          LIST_HEAD(uf);
547
548          ret = security_mmap_file(file, prot, flag);
549          if (!ret) {
550                  if (mmap_write_lock_killable(mm))
551                          return -EINTR;
552                  ret = do_mmap(file, addr, len, prot, flag, pgoff, &populate,
553                                   &uf);
554                  mmap_write_unlock(mm);
...
556                  if (populate)
557                          mm_populate(ret, populate);
558           }
559          return ret;
560  }
```

<!-- page: 300 -->

```text
Listing 5-6: mm/util.c: vm_mmap_pgoff()
```

该函数首先调用 security_mmap_file() 为文件的内存映射提供安全钩子，然后获取进程地址空间的 struct mm_struct->mmap_lock 信号量以进行写操作，并在 do_mmap() 中执行主要工作。

如果指定了 populate（例如用户指定了 MAP_POPULATE），该函数最后通过 mm_populate() 填充（即预缺页）该范围。这最终会调用 __mm_populate()，该函数在第 8.1.9 节中描述。

### 我们从清单 5-7 开始考察关键的 do_mmap() 函数。

```text
1366 /*
1367   * The caller must write-lock current->mm->mmap_lock.
1368   */
1369 unsigned long do_mmap(struct file *file, unsigned long addr,
1370                          unsigned long len, unsigned long prot,
1371                          unsigned long flags, unsigned long pgoff,
1372                          unsigned long *populate, struct list_head *uf)
1373 {
1374          struct mm_struct *mm = current->mm;
1375          vm_flags_t vm_flags;
1376          int pkey = 0;
1377
1378          *populate = 0;
1379
1380          if (!len)
1381                  return -EINVAL;
1382
1383           /*
1384           * Does the application expect PROT_READ to imply PROT_EXEC?
1385            *
1386           * (the exception is when the underlying filesystem is noexec
1387           *  mounted, in which case we dont add PROT_EXEC.)
1388            */
1389          if ((prot & PROT_READ) && (current->personality & READ_IMPLIES_EXEC))
1390                  if (!(file && path_noexec(&file->f_path)))
1391                          prot |= PROT_EXEC;
1392
1393          /* force arch specific MAP_FIXED handling in get_unmapped_area */
1394          if (flags & MAP_FIXED_NOREPLACE)
1395                  flags |= MAP_FIXED;
Listing 5-7: mm/mmap.c: do_mmap() parameter filtering
```

我们从一些简单的初始化和参数过滤开始。如果没有指定长度，我们退出并返回错误；否则，如果 PROT_READ 隐含 PROT_EXEC（在某些架构上如此，或者通过进程的 personality() 指定）。

<!-- page: 301 -->

最后，如果设置了 MAP_FIXED_NOREPLACE，我们确保始终设置 MAP_FIXED，以确保仅在存在前者标志时才运行的 get_unmapped_area() 中的特定于架构的逻辑被正确调用。

### 我们检查 Listing 5-8 中函数的下一部分。

```text
1397          if (!(flags & MAP_FIXED))
1398                  addr = round_hint_to_min(addr);
1399
1400          /* Careful about overflows.. */
1401          len = PAGE_ALIGN(len);
1402          if (!len)
1403                  return -ENOMEM;
1404
1405          /* offset overflow? */
1406          if ((pgoff + (len >> PAGE_SHIFT)) < pgoff)
1407                  return -EOVERFLOW;
1408
1409          /* Too many mappings? */
1410          if (mm->map_count > sysctl_max_map_count)
1411                  return -ENOMEM;
1412
1413          /* Obtain the address to map to. we verify (or select) it and ensure
1414           * that it represents a valid section of the address space.
1415            */
1416          addr = get_unmapped_area(file, addr, len, pgoff, flags);
1417          if (IS_ERR_VALUE(addr))
1418                  return addr;
1419
1420          if (flags & MAP_FIXED_NOREPLACE) {
1421                  if (find_vma_intersection(mm, addr, addr + len))
1422                          return -EEXIST;
1423           }
...
1431          /* Do simple checking here so the lower-level routines won't have
1432           * to. we assume access permissions have been handled by the open
1433           * of the memory object, so we don't do any here.
1434            */
1435          vm_flags = calc_vm_prot_bits(prot, pkey) | calc_vm_flag_bits(flags) |
1436                          mm->def_flags | VM_MAYREAD | VM_MAYWRITE | VM_MAYEXEC;
1437
1438          if (flags & MAP_LOCKED)
1439                  if (!can_do_mlock())
1440                          return -EPERM;
1441
1442          if (mlock_future_check(mm, vm_flags, len))
1443                  return -EAGAIN;
Listing 5-8: mm/mmap.c: do_mmap() initial checks and setup
```

<!-- page: 302 -->

首先，我们确保作为 addr 传入的任何指定提示地址（即未指定 MAP_FIXED 标志的情况）通过 Listing 5-9 中所示的 round_hint_to_min() 正确地进行页对齐，并且大于 mmap_min_addr 允许的最小值。

```text
1304 /*
1305   * If a hint addr is less than mmap_min_addr change hint to be as
1306   * low as possible but still greater than mmap_min_addr
1307   */
1308 static inline unsigned long round_hint_to_min(unsigned long hint)
1309 {
1310          hint &= PAGE_MASK;
1311          if (((void *)hint != NULL) &&
1312              (hint < mmap_min_addr))
1313                  return PAGE_ALIGN(mmap_min_addr);
1314          return hint;
1315 }
Listing 5-9: mm/mmap.c: round_hint_to_min()
```

然后，我们检查 len 和 pgoff 参数，以确保它们不会过于接近其类型的最大值而导致溢出。

接下来，我们测试 struct mm_struct->map_count 参数（统计进程地址空间中的虚拟映射数量）是否超过了 vm.max_map_count 可调参数。如果是，则返回错误。

该映射在虚拟内存中的具体位置由关键函数 get_unmapped_area() 确定。由于该函数是一个相当庞大的主题，我们将对其讨论推迟到第 5.0.5 节。

如果指定了 MAP_FIXED_NOREPLACE，我们通过 find_vma_intersection() 确定是否有任何现有的 VMA 与输入地址范围相交，如果是，则返回错误。

VMA 标志始终默认为 VM_MAYREAD、VM_MAYWRITE 和 VM_MAYEXEC – 如果确定其中任何标志不适用，我们将清除这些标志。此外，prot 和 flags 还隐含了进一步的 VMA 标志，这通过 calc_vm_prot_bits()（简单地将 PROT_xxx 映射到 VM_xxx）和 calc_vm_flag_bits()（如上文 Listing 5-3 中所述）进行映射，并与 struct mm_struct->def_flags 中指定的默认进程地址空间标志相结合。

然后我们应用两个特定的 mlock() 检查。第一个是 can_do_mlock()，它检查以确保 RLIMIT_MEMLOCK 非零（或者线程拥有覆盖此限制的 CAP_IPC_LOCK 能力*）。第二个是 mlock_future_check()，如果设置了 VM_LOCKED（即通过 MAP_LOCKED），则确保锁定此映射的长度不会导致超过 RLIMIT_MEMLOCK 用户限制（同样，除非线程拥有 CAP_IPC_LOCK 能力）。

*. 能力（Capabilities）是一种细粒度的机制，用于按线程分配权限。

<!-- page: 303 -->

完成这些检查后，我们继续检查 flags 字段是否有效，并根据需要调整 VMA 标志。对于基于文件的映射和匿名映射有独立的逻辑，首先从基于文件的情况开始，如 Listing 5-10 所示。

```text
1445          if (file) {
1446                  struct inode *inode = file_inode(file);
1447                  unsigned long flags_mask;
1448
1449                  if (!file_mmap_ok(file, inode, pgoff, len))
1450                          return -EOVERFLOW;
1451
1452                  flags_mask = LEGACY_MAP_MASK | file->f_op->
mmap_supported_flags;
1453
1454                  switch (flags & MAP_TYPE) {
1455                  case MAP_SHARED:
1456                            /*
1457                           * Force use of MAP_SHARED_VALIDATE with non-legacy
1458                           * flags. E.g. MAP_SYNC is dangerous to use with
1459                           * MAP_SHARED as you don't know which consistency
model
1460                           * you will get. We silently ignore unsupported flags
1461                           * with MAP_SHARED to preserve backward compatibility.
1462                              */
1463                          flags &= LEGACY_MAP_MASK;
1464                          fallthrough;
1465                  case MAP_SHARED_VALIDATE:
1466                          if (flags & ~flags_mask)
1467                                  return -EOPNOTSUPP;
1468                          if (prot & PROT_WRITE) {
1469                                  if (!(file->f_mode & FMODE_WRITE))
1470                                          return -EACCES;
1471                                  if (IS_SWAPFILE(file->f_mapping->host))
1472                                          return -ETXTBSY;
1473                            }
1474
1475                            /*
1476                           * Make sure we don't allow writing to an append-only
1477                           * file..
1478                              */
1479                          if (IS_APPEND(inode) && (file->f_mode & FMODE_WRITE))
1480                                  return -EACCES;
1481
1482                          vm_flags |= VM_SHARED | VM_MAYSHARE;
1483                          if (!(file->f_mode & FMODE_WRITE))
1484                                  vm_flags &= ~(VM_MAYWRITE | VM_SHARED);
1485                          fallthrough;
```

<!-- page: 304 -->

```text
1486                  case MAP_PRIVATE:
1487                          if (!(file->f_mode & FMODE_READ))
1488                                  return -EACCES;
1489                          if (path_noexec(&file->f_path)) {
1490                                  if (vm_flags & VM_EXEC)
1491                                          return -EPERM;
1492                                  vm_flags &= ~VM_MAYEXEC;
1493                            }
1494
1495                          if (!file->f_op->mmap)
1496                                  return -ENODEV;
1497                          if (vm_flags & (VM_GROWSDOWN|VM_GROWSUP))
1498                                  return -EINVAL;
1499                          break;
1500
1501                  default:
1502                          return -EINVAL;
1503                    }
Listing 5-10: mm/mmap.c: do_mmap() file-backed flag checks
```

### 我们首先通过 file_mmap_ok() 检查映射文件的大小是否合理，如清单 5-11 所示。

```text
1353 static inline bool file_mmap_ok(struct file *file, struct inode *inode,
1354                                  unsigned long pgoff, unsigned long len)
1355 {
1356          u64 maxsize = file_mmap_size_max(file, inode);
1357
1358          if (maxsize && len > maxsize)
1359                  return false;
1360          maxsize -= len;
1361          if (pgoff > maxsize >> PAGE_SHIFT)
1362                  return false;
1363          return true;
1364 }
Listing 5-11: mm/mmap.c: file_mmap_ok()
```

这检查了映射的长度（len 参数）是否小于或等于最大允许大小，并且映射内的偏移量（pgoff 参数，以基本页为单位表示）是否不会导致超出最大大小的文件偏移量。

最大大小由 file_mmap_size_max() 确定。该函数的主要目的是避免在 32 位系统上发生溢出，因为文件大小是 64 位的，但我们必须确保即使对于可能行为不正确的驱动程序，对该区域的索引也是正确的。对于 64 位系统，这不是一个问题。此逻辑是在提交 be83bbf80682: mmap: introduce sane default mmap limits 中添加的。

<!-- page: 305 -->

执行此检查后，我们通过将 LEGACY_MAP_MASK 与文件系统额外支持的标志组合起来，建立接受的映射标志掩码，这些额外支持的标志由 struct file->f_op->mmap_supported_flags 中的 struct file_operations 处理程序确定。

```text
The LEGACY_MAP_MASK consists of the key mapping flags. Excluding dep-
recated and hugetlb flags this consists of MAP_SHARED, MAP_PRIVATE, MAP_FIXED,
MAP_ANONYMOUS, MAP_UNINITIALIZED, MAP_GROWSDOWN MAP_LOCKED, MAP_NORESERVE,
MAP_POPULATE and MAP_32BIT.
```

映射类型由 MAP_TYPE 掩码处理，该掩码涵盖 MAP_PRIVATE、MAP_SHARED 和 MAP_SHARED_VALIDATE，我们按如下方式处理这些标志：

- MAP_SHARED – 出于遗留原因，当指定此标志时，我们允许指定未识别或无效的标志，这些标志通过简单地与 LEGACY_MAP_MASK 进行掩码操作而被静默忽略。通过这样做，我们既保持了不验证标志的遗留行为，同时又防止了那些如果无意中使用可能会很危险的标志（例如 MAP_SHARED）的使用。现在标志已被掩码为有效子集，我们可以简单地落入 MAP_SHARED_VALIDATE 情况，并在两种情况之间共享后续逻辑。

- MAP_SHARED_VALIDATE – 既然已经确定有效标志集是由 LEGACY_MAP_MASK 和 file->f_op->mmap_supported_flags 指定的那些标志，那么如果标志指定了除这些之外的任何标志，我们只需返回一个错误。如果映射是可读/写的（即指定了 PROT_WRITE），则我们确保文件是以写权限打开的，并且该文件未被指定为交换文件，如果这两种情况中任何一种不成立，我们返回一个错误。此外，如果文件是仅追加的，我们不能允许调用者以写模式内存映射该文件，因为这显然不是仅追加的，因此如果尝试这样做，我们同样会引发错误。最后，我们指定共享映射特定的 VMA 标志 – VM_MAYSHARE，如果文件可写则指定 VM_SHARED，否则清除 VM_MAYWRITE 标志。同样，我们通过在此点落入 MAP_PRIVATE 情况来在不同模式之间共享逻辑。

- MAP_PRIVATE – 如果文件未以读模式打开，那么自然地我们会报错。同样，如果文件挂载在不允许执行的文件系统上（通过 path_noexec() 检查），如果设置了 VM_EXEC（由 PROT_EXEC 隐含），我们要么报错，要么清除 VM_MAYEXEC VMA 标志。然后我们执行一个绝对关键的检查 – 如果 struct file->f_op->mmap 中的 struct file_operations 处理程序未指定（这是文件系统必须提供的），那么内存映射此文件 simply 不被支持，因此我们必须报错。

<!-- page: 306 -->

最后，如果此内存将被映射为栈（由 VM_GROWSDOWN* 隐含），则我们报错，因为将内存映射为文件支持且作为栈 simply 没有意义。

在检查了文件支持的逻辑之后，让我们考虑清单 5-12 中简单得多的匿名映射逻辑

```text
1504          } else {
1505                  switch (flags & MAP_TYPE) {
1506                  case MAP_SHARED:
1507                          if (vm_flags & (VM_GROWSDOWN|VM_GROWSUP))
1508                                  return -EINVAL;
1509                            /*
1510                           * Ignore pgoff.
1511                              */
1512                          pgoff = 0;
1513                          vm_flags |= VM_SHARED | VM_MAYSHARE;
1514                          break;
1515                  case MAP_PRIVATE:
1516                            /*
1517                           * Set pgoff according to addr for anon_vma.
1518                              */
1519                          pgoff = addr >> PAGE_SHIFT;
1520                          break;
1521                  default:
1522                          return -EINVAL;
1523                    }
1524           }
Listing 5-12: mm/mmap.c: do_mmap() anonymous flag checks
```

如果映射是共享的，则我们检查以确保此映射不是栈（共享栈没有意义）。如果是共享的，则我们重置由 pgoff 指定的映射内偏移量，因为共享匿名映射实际上是通过映射 /dev/zero 的 tmpfs 副本的一个已删除 inode 来实现的，对此进行偏移没有意义。

我们额外设置 VM_SHARED 和 VM_MAYSHARE 以指示这是一个共享映射。

如果映射是私有的，那么重要的是，我们指定一个虚拟页偏移量（同样忽略用户可能错误指定的任何偏移量） – 这 simply 是虚拟地址移位基本页大小。这对于 fork 很有用，有关此如何利用的更多信息，请参阅反向映射（第 7 章）的讨论。

最后，如果未指定 MAP_SHARED 或 MAP_PRIVATE，我们报错。注意 MAP_SHARED_VALIDATE 不是匿名映射的有效标志。

检查 do_mmap() 的最后部分，如清单 5-13 所示。

*. 某些体系结构可能指定 VM_GROWSUP 标志以指示向上增长的栈，然而我们在此不考虑此类体系结构。

<!-- page: 307 -->

```text
1526           /*
1527           * Set 'VM_NORESERVE' if we should not account for the
1528           * memory use of this mapping.
1529            */
1530          if (flags & MAP_NORESERVE) {
1531                  /* We honor MAP_NORESERVE if allowed to overcommit */
1532                  if (sysctl_overcommit_memory != OVERCOMMIT_NEVER)
1533                          vm_flags |= VM_NORESERVE;
1534
1535                  /* hugetlb applies strict overcommit unless MAP_NORESERVE */
1536                  if (file && is_file_hugepages(file))
1537                          vm_flags |= VM_NORESERVE;
1538           }
1539
1540          addr = mmap_region(file, addr, len, vm_flags, pgoff, uf);
1541          if (!IS_ERR_VALUE(addr) &&
1542              ((vm_flags & VM_LOCKED) ||
1543               (flags & (MAP_POPULATE | MAP_NONBLOCK)) == MAP_POPULATE))
1544                  *populate = len;
1545          return addr;
1546 }
Listing 5-13: mm/mmap.c: do_mmap() shared mapping logic
```

我们首先处理 MAP_NORESERVE 情况。如果过度提交模式（参见 4.1 节）不是 OVERCOMMIT_NEVER，或者这是一个大页文件，则设置 VM_NORESERVE 标志（有关此的更多讨论，请参阅上文关于映射标志的讨论）。

最后，在所有标志设置和检查执行完毕后，实际映射由 mmap_region() 执行，我们将在下文对其进行检查。

如果此操作成功，则会检查 MAP_POPULATE 语义 – 如果该区域未被锁定（这意味着它已经被填充），并且指定了 MAP_POPULATE 但未指定 MAP_NONBLOCK，则执行填充操作。

### 我们从清单 5-14 开始检查 mmap_region()。

```text
1681 unsigned long mmap_region(struct file *file, unsigned long addr,
1682                  unsigned long len, vm_flags_t vm_flags, unsigned long pgoff,
1683                  struct list_head *uf)
1684 {
1685          struct mm_struct *mm = current->mm;
1686          struct vm_area_struct *vma, *prev, *merge;
1687          int error;
1688          struct rb_node **rb_link, *rb_parent;
1689          unsigned long charged = 0;
1690
1691          /* Check against address space limit. */
1692          if (!may_expand_vm(mm, vm_flags, len >> PAGE_SHIFT)) {
1693                  unsigned long nr_pages;
```

<!-- page: 308 -->

```text
1694
1695                    /*
1696                   * MAP_FIXED may remove pages of mappings that intersects with
1697                   * requested mapping. Account for the pages it would unmap.
1698                     */
1699                  nr_pages = count_vma_pages_range(mm, addr, addr + len);
1700
1701                  if (!may_expand_vm(mm, vm_flags,
1702                                          (len >> PAGE_SHIFT) - nr_pages))
1703                          return -ENOMEM;
1704           }
1705
1706          /* Clear old maps, set up prev, rb_link, rb_parent, and uf */
1707          if (munmap_vma_range(mm, addr, len, &prev, &rb_link, &rb_parent, uf))
1708                  return -ENOMEM;
1709           /*
1710           * Private writable mapping: check memory availability
1711            */
1712          if (accountable_mapping(file, vm_flags)) {
1713                  charged = len >> PAGE_SHIFT;
1714                  if (security_vm_enough_memory_mm(mm, charged))
1715                          return -ENOMEM;
1716                  vm_flags |= VM_ACCOUNT;
1717           }
1718
1719           /*
1720           * Can we just expand an old mapping?
1721            */
1722          vma = vma_merge(mm, prev, addr, addr + len, vm_flags,
1723                          NULL, file, pgoff, NULL, NULL_VM_UFFD_CTX, NULL);
1724          if (vma)
1725                  goto out;
Listing 5-14: mm/mmap.c: mmap_region() initialisation and early exit
```

我们首先通过 may_expand_vm() 检查地址空间限制，该函数确保遵守 RLIMIT_AS 和 RLIMIT_DATA 限制。如果这显然被违反，我们将执行一项昂贵的任务，使用 count_vma_pages_range() 计算任何重叠映射的页数，并从检查的总数中减去该值，然后再尝试一次。

请注意，映射范围内的任何 VMA 重叠都必须意味着指定了 MAP_FIXED，否则调用代码此时已经报错退出，因此我们可以简单地继续通过 munmap_vma_range() 解除范围内已存在的任何内存映射。为了方便起见，这会调用 find_vma_links() 以找到前一个 VMA、父节点以及新插入的 VMA 应被引用的位置（即指向其父节点的左或右节点字段的指针）。

<!-- page: 309 -->

### 请参阅下文第 5.0.6 节，以详细了解内存是如何被解除映射的。

最后，如果我们可以通过 vma_merge() 将候选的新 VMA 与其紧邻的前一个现有 VMA 合并，我们就这样做，从而避免必须分配和设置一个新的 VMA。

### 我们在清单 5-15 中检查分配和初始化新 VMA 的代码。

/*

```text
* Determine the object being mapped and call the appropriate
* specific mapper. the address has already been validated, but
* not unmapped, but the maps are removed from the list.
*/
vma = vm_area_alloc(mm);
if (!vma) {
error = -ENOMEM;
goto unacct_error;
}
vma->vm_start = addr;
vma->vm_end = addr + len;
vma->vm_flags = vm_flags;
vma->vm_page_prot = vm_get_page_prot(vm_flags);
vma->vm_pgoff = pgoff;
if (file) {
if (vm_flags & VM_SHARED) {
error = mapping_map_writable(file->f_mapping);
if (error)
goto free_vma;
}
vma->vm_file = get_file(file);
error = call_mmap(file, vma);
if (error)
goto unmap_and_free_vma;
/* Can addr have changed??
*
* Answer: Yes, several device drivers can do it in their
*         f_op->mmap method. -DaveM
* Bug: If addr is changed, prev, rb_link, rb_parent should
*      be updated for vma_link()
*/
WARN_ON_ONCE(addr != vma->vm_start);
addr = vma->vm_start;
```

<!-- page: 310 -->

```text
/* If vm_flags changed after call_mmap(), we should try merge vma again
* as we may succeed this time.
*/
if (unlikely(vm_flags != vma->vm_flags && prev)) {
merge = vma_merge(mm, prev, vma->vm_start, vma->vm_end, vma->vm_flags,
NULL, vma->vm_file, vma->vm_pgoff, NULL, NULL_VM_UFFD_CTX, NULL
);
if (merge) {
/* ->mmap() can change vma->vm_file and fput the original file.
So
* fput the vma->vm_file here or we would add an extra fput for
file
* and cause general protection fault ultimately.
*/
fput(vma->vm_file);
vm_area_free(vma);
vma = merge;
/* Update vm_flags to pick up the change. */
vm_flags = vma->vm_flags;
goto unmap_writable;
}
}
vm_flags = vma->vm_flags;
} else if (vm_flags & VM_SHARED) {
error = shmem_zero_setup(vma);
if (error)
goto free_vma;
} else {
vma_set_anonymous(vma);
}
/* Allow architectures to sanity-check the vm_flags */
if (!arch_validate_flags(vma->vm_flags)) {
error = -EINVAL;
if (file)
goto unmap_and_free_vma;
else
goto free_vma;
}
vma_link(mm, vma, prev, rb_link, rb_parent);
Listing 5-15: mm/mmap.c: mmap_region() VMA allocation and initialisation
```

我们通过 vm_area_alloc() 分配并初始化一个新的 VMA（有关此操作的更多详细信息，请参阅第 4.4.2 节），然后使用输入参数分配 VMA 的 vm_start、vm_end、vm_flags 和 vm_pgoff。

<!-- page: 311 -->

适用于该 VMA 的保护标志通过架构特定的 vm_get_page_prot() 函数确定，该函数在第 3.1.3 节的虚拟内存章节中有详细描述。

通常，基于文件的映射情况比匿名映射更复杂 – 如果是共享的，我们首先通过 mapping_map_writable() 指示我们有一个新的可写映射（内核有争议地假设 VM_SHARED 隐含映射是可写的）。

接下来，我们增加与映射关联的 struct file 的引用计数，然后通过 call_mmap() 调用文件系统的自定义 struct file_operations 处理程序 file->f_op->mmap，如果失败则报错退出。

我们断言没有有缺陷的驱动程序对地址做疯狂的事情，然后检查一个边缘情况 – 上述对文件系统内存映射钩子的调用可能已更改 VMA 标志，这可能导致之前失败的合并现在成功，因此我们通过 vma_merge() 再次尝试合并，如果成功则清理自身并退出。

暂时跳过匿名共享的情况，我们稍后会回到这一点 – 如果 VMA 是私有且匿名的，我们调用 vma_set_anonymous()，该函数清除 vm_area_alloc()->vm_ops 字段以显式指示该 VMA 是匿名的（注意，在分配时，VMA 的字段由 vma_init() 初始化，默认将 vm_ops 设置为静态的空 dummy_vm_ops 对象）。

对于共享匿名映射（即用户同时指定了 MAP_ANONYMOUS 和 MAP_SHARED 的映射），需要特殊处理，因为内核并不真正支持共享匿名映射，而是必须通过基于 RAM 的基于文件的处理来绕过此问题。这在清单 5-16 所示的 shmem_zero_setup() 中完成。

```text
4222 /**
4223   * shmem_zero_setup - setup a shared anonymous mapping
4224   * @vma: the vma to be mmapped is prepared by do_mmap
4225   */
4226 int shmem_zero_setup(struct vm_area_struct *vma)
4227 {
4228          struct file *file;
4229          loff_t size = vma->vm_end - vma->vm_start;
4230
4231           /*
4232           * Cloning a new file under mmap_lock leads to a lock ordering
conflict
4233           * between XFS directory reading and selinux: since this file is only
4234           * accessible to the user through its mapping, use S_PRIVATE flag to
4235           * bypass file security, in the same way as shmem_kernel_file_setup().
4236            */
4237          file = shmem_kernel_file_setup("dev/zero", size, vma->vm_flags);
4238          if (IS_ERR(file))
4239                  return PTR_ERR(file);
4240
```

<!-- page: 312 -->

```text
4241          if (vma->vm_file)
4242                  fput(vma->vm_file);
4243          vma->vm_file = file;
4244          vma->vm_ops = &shmem_vm_ops;
4245
4246          return 0;
4247 }
Listing 5-16: mm/shmem.c: shmem_zero_setup()
```

这建立了一个指定大小的 /dev/zero 副本，作为一个未链接的 tmpfs 文件*（即绑定到一个新生成的 tmpfs inode，该 inode 实际上已从文件系统中删除，但通过引用计数我们将其保留），并相应地设置 vm_file 和 vm_ops。此操作的主要工作由 shmem_kernel_file_setup() 执行，其描述不在本文讨论范围内。

一旦为文件后备、匿名共享和匿名私有这三种情况中的每一种都建立了这种设置，我们就调用 arch_validate_flags() 函数，该函数为某些需要在创建 VMA 时验证 VMA 标志的体系结构提供了钩子。

然后，我们通过 vma_link() 将这个新分配且已设置好的 VMA 链接到 VMA 链表和红黑树中（参见清单 4-21）。

最后，让我们检查 mmap_region() 的错误处理和共享代码（省略了不在讨论范围内的大页、uprobe 和性能事件逻辑），如清单 5-17 所示。

```text
1806
...
1813          /* Once vma denies write, undo our temporary denial count */
1814 unmap_writable:
1815          if (file && vm_flags & VM_SHARED)
1816                  mapping_unmap_writable(file->f_mapping);
1817          file = vma->vm_file;
1818 out:
...
1821          vm_stat_account(mm, vm_flags, len >> PAGE_SHIFT);
1822          if (vm_flags & VM_LOCKED) {
1823                  if ((vm_flags & VM_SPECIAL) || vma_is_dax(vma) ||
1824                                          is_vm_hugetlb_page(vma) ||
1825                                          vma == get_gate_vma(current->mm))
1826                          vma->vm_flags &= VM_LOCKED_CLEAR_MASK;
1827                    else
1828                          mm->locked_vm += (len >> PAGE_SHIFT);
1829           }
...
1834           /*
```

### *. 注意 ‘shmem’ 实现了基于 RAM 的文件系统，其中最著名的是 tmpfs。

<!-- page: 313 -->

```text
1835           * New (or expanded) vma always get soft dirty status.
1836           * Otherwise user-space soft-dirty page tracker won't
1837           * be able to distinguish situation when vma area unmapped,
1838           * then new mapped in-place (which must be aimed as
1839           * a completely new data area).
1840            */
1841          vma->vm_flags |= VM_SOFTDIRTY;
1842
1843          vma_set_page_prot(vma);
1844
1845          return addr;
1846
1847 unmap_and_free_vma:
1848          fput(vma->vm_file);
1849          vma->vm_file = NULL;
1850
1851          /* Undo any partial mapping done by a device driver. */
1852          unmap_region(mm, vma, prev, vma->vm_start, vma->vm_end);
1853          if (vm_flags & VM_SHARED)
1854                  mapping_unmap_writable(file->f_mapping);
1855 free_vma:
1856          vm_area_free(vma);
1857 unacct_error:
1858          if (charged)
1859                  vm_unacct_memory(charged);
1860          return error;
1861 }
Listing 5-17: mm/mmap.c: mmap_region() error handling and shared logic
```

每个错误处理情况都会有效地撤销现有的操作，这符合预期，因此我们不会深入检查这些情况，而是专注于 out 情况，即所有情况的共享逻辑。

我们首先通过 vm_stat_account() 更新统计信息，然后执行一些围绕 mlock() 逻辑的检查——如果映射是特殊的（例如 vm_normal_page() 会返回 NULL 的情况，即那些没有关联 struct page（因此也没有 struct folio）的映射），或者由于是（不在讨论范围内的）直接访问、hugetlb 或门映射的实例而成为特殊的，VM_LOCKED 将被静默清除。

### 如果允许锁定映射，则进程地址空间的 struct mm_struct->locked_vm 字段将相应更新。

我们始终设置软脏 VMA 标志 VM_SOFTDIRTY，否则，正如注释所示，用户态无法正确计算内存被取消映射后又在原地新映射的情况。

最后，VMA 的 struct vm_area_struct->vm_page_prot 字段，用于确定用于映射此映射的 PTE 条目的保护位，由 vma_set_page_prot() 设置，如清单 5-18 所示。

```text
89  /* Update vma->vm_page_prot to reflect vma->vm_flags. */
```

<!-- page: 314 -->

```text
90  void vma_set_page_prot(struct vm_area_struct *vma)
91  {
92          unsigned long vm_flags = vma->vm_flags;
93          pgprot_t vm_page_prot;
94
95          vm_page_prot = vm_pgprot_modify(vma->vm_page_prot, vm_flags);
96          if (vma_wants_writenotify(vma, vm_page_prot)) {
97                  vm_flags &= ~VM_SHARED;
98                  vm_page_prot = vm_pgprot_modify(vm_page_prot, vm_flags);
99           }
100          /* remove_protection_ptes reads vma->vm_page_prot without mmap_lock */
101          WRITE_ONCE(vma->vm_page_prot, vm_page_prot);
102  }
Listing 5-18: mm/mmap.c: vma_set_page_prot()
```

这建立了由 vm_pgprot_modify() 确定的页保护标志，该函数再次根据体系结构特定的 vm_get_page_prot() 函数设置标志（同样，在虚拟内存章节的 3.1.3 节中详细描述了这一点），但也建立了对于需要写通知的共享可写页的文件系统，将发生只读缺页异常，这通过 vma_wants_writenotify() 进行检查。

这一点至关重要，因为大多数基于物理内存的文件系统必须意识到脏页被写入，以便知道在稍后的某个时间点将它们回写到磁盘。这个过程被称为脏页跟踪，在这里通过设置标志来实现，就好像未指定 VM_SHARED 一样，这默认为只读映射（这是为写时复制映射设计的，但在这里也有效地用于写通知共享映射）。

### 检查如清单 5-19 所示的 vma_wants_writenotify()。

```text
1624 /*
1625   * Some shared mappings will want the pages marked read-only
1626   * to track write events. If so, we'll downgrade vm_page_prot
1627   * to the private version (using protection_map[] without the
1628   * VM_SHARED bit).
1629   */
1630 int vma_wants_writenotify(struct vm_area_struct *vma, pgprot_t vm_page_prot)
1631 {
1632          vm_flags_t vm_flags = vma->vm_flags;
1633          const struct vm_operations_struct *vm_ops = vma->vm_ops;
1634
1635          /* If it was private or non-writable, the write bit is already clear
*/
1636          if ((vm_flags & (VM_WRITE|VM_SHARED)) != ((VM_WRITE|VM_SHARED)))
1637                  return 0;
1638
1639          /* The backer wishes to know when pages are first written to? */
1640          if (vm_ops && (vm_ops->page_mkwrite || vm_ops->pfn_mkwrite))
1641                  return 1;
```

<!-- page: 315 -->

```text
1642
1643          /* The open routine did something to the protections that
pgprot_modify
1644           * won't preserve? */
1645          if (pgprot_val(vm_page_prot) !=
1646              pgprot_val(vm_pgprot_modify(vm_page_prot, vm_flags)))
1647                  return 0;
1648
1649           /*
1650           * Do we need to track softdirty? hugetlb does not support softdirty
1651           * tracking yet.
1652            */
1653          if (vma_soft_dirty_enabled(vma) && !is_vm_hugetlb_page(vma))
1654                  return 1;
1655
1656          /* Specialty mapping? */
1657          if (vm_flags & VM_PFNMAP)
1658                  return 0;
1659
1660          /* Can the mapping track the dirty pages? */
1661          return vma->vm_file && vma->vm_file->f_mapping &&
1662                  mapping_can_writeback(vma->vm_file->f_mapping);
1663 }
Listing 5-19: mm/mmap.c: vma_wants_writenotify()
```

写通知（write notify）仅适用于可写共享映射，因此我们仅在映射为可写共享时才继续进行检查。在所有由文件系统提供的、拥有 struct vm_operations_struct 的 page_mkwrite 或 pfn_mkwrite（用于特殊映射）处理程序的可写共享映射实例中，写通知自然必须启用。

该函数的其余部分处理各种边缘情况——如果只读标志根本无法保留，则我们无法启用写通知；否则，我们通过 vma_soft_dirty_enabled() 检查是否启用了软脏（soft-dirty）（令人困惑的是，该函数检查 VM_SOFTDIRTY 是否被清除——因为这意味着页不是软脏的，我们需要写通知来确定它何时变为脏页）。我们在 hugetlb 情况下不执行此操作，因为 hugetlb 不支持软脏。

如果映射是特殊的，即其映射的底层内存不由 struct page 对象描述，且未指定 pfn_mkwrite，则我们不需要写通知。

最后，如果映射是文件支持的，且映射关联的 struct file 对象能够进行回写（有关此内容的更多信息，请参阅页缓存章节），我们假设需要写通知。

### 5.0.5 选择映射位置

为了确定在哪个未映射区域中放置新映射，清单 5-20 中调用了函数 get_unmapped_area()。

<!-- page: 316 -->

```text
2208 unsigned long
2209 get_unmapped_area(struct file *file, unsigned long addr, unsigned long len,
2210                  unsigned long pgoff, unsigned long flags)
2211 {
2212          unsigned long (*get_area)(struct file *, unsigned long,
2213                                    unsigned long, unsigned long, unsigned long)
;
2214
2215          unsigned long error = arch_mmap_check(addr, len, flags);
2216          if (error)
2217                  return error;
2218
2219          /* Careful about overflows.. */
2220          if (len > TASK_SIZE)
2221                  return -ENOMEM;
2222
2223          get_area = current->mm->get_unmapped_area;
2224          if (file) {
2225                  if (file->f_op->get_unmapped_area)
2226                          get_area = file->f_op->get_unmapped_area;
2227          } else if (flags & MAP_SHARED) {
2228                    /*
2229                   * mmap_region() will call shmem_zero_setup() to create a file
,
2230                   * so use shmem's get_unmapped_area in case it can be huge.
2231                   * do_mmap() will clear pgoff, so match alignment.
2232                     */
2233                  pgoff = 0;
2234                  get_area = shmem_get_unmapped_area;
2235           }
2236
2237          addr = get_area(file, addr, len, pgoff, flags);
2238          if (IS_ERR_VALUE(addr))
2239                  return addr;
2240
2241          if (addr > TASK_SIZE - len)
2242                  return -ENOMEM;
2243          if (offset_in_page(addr))
2244                  return -EINVAL;
2245
2246          error = security_mmap_addr(addr);
2247          return error ? error : addr;
2248 }
Listing 5-20: mm/mmap.c: get_unmapped_area()
```

### 此函数要么返回一个虚拟地址，用于放置一个目标地址为 addr（如果未提供特定地址提示，则等于零）的映射，该映射大小为 len 字节，在映射中的页偏移量为 pgoff，mmap() 标志通过 flags 参数提供；要么返回一个错误值。

<!-- page: 317 -->

通过 arch_mmap_check() 执行架构特定的检查，但对于 x86-64，这是一个空操作。在检查以确保指定的长度合理之后，我们确定要使用哪个函数：

- 如果是文件支持的，并且 struct file->f_op（类型为 struct file_operations）文件操作对象包含一个 get_unmapped_area 函数，我们就使用它。这通常是一个最终调用通用未映射区域处理器的函数，但针对特定文件系统目的进行了增强。

- 如果不是文件支持的，但指定了 MAP_SHARED（即这是一个匿名的共享映射），则调用 shmem*-特定的函数 shmem_get_unmapped_area()，该函数最终调用下面的通用未映射区域处理器，并对大页进行一些额外处理。

- 否则，调用通用未映射区域处理器，该处理器在 struct mm_struct->get_unmapped_area 字段中指定。

通用未映射区域处理器在进程生命周期的早期由 setup_new_exec() 确定，该函数调用 arch_pick_mmap_layout()。顾名思义，这是架构特定的。对于 x86-64，除非是由 mmap_is_legacy() 确定的遗留 mmap() 调用，否则指定使用 arch_get_unmapped_area_topdown()，在这种情况下则使用 arch_get_unmapped_area()。

检查如清单 5-21 所示的 mmap_is_legacy()。

```text
62  static int mmap_is_legacy(void)
63  {
64          if (current->personality & ADDR_COMPAT_LAYOUT)
65                  return 1;
66
67          return sysctl_legacy_va_layout;
68  }
Listing 5-21: arch/x86/mm/mmap.c: mmap_is_legacy()
```

如果进程的人格（personality）指定了 ADDR_COMPAT_LAYOUT，或者设置了 sysctl 可调参数 vm.legacy_va_layout，这将导致遗留 mmap。可以使用 setarch CLI 工具进行设置。

检查用于除遗留情况外所有情况的通用未映射区域处理器 arch_get_unmapped_area_topdown()（这是架构特定的，因此为了简洁起见，我们通常只限于 x86-64 情况），如清单 5-22 所示。

```text
160  unsigned long
161  arch_get_unmapped_area_topdown(struct file *filp, const unsigned long addr0,
162                            const unsigned long len, const unsigned long pgoff,
```

*. shmem 是 tmpfs 和 ramfs 底层使用的文件系统。

<!-- page: 318 -->

```text
163                            const unsigned long flags)
164  {
165          struct vm_area_struct *vma;
166          struct mm_struct *mm = current->mm;
167          unsigned long addr = addr0;
168          struct vm_unmapped_area_info info;
169
170          /* requested length too big for entire address space */
171          if (len > TASK_SIZE)
172                  return -ENOMEM;
173
174          /* No address checking. See comment at mmap_address_hint_valid() */
175          if (flags & MAP_FIXED)
176                  return addr;
177
178          /* for MAP_32BIT mappings we force the legacy mmap base */
179          if (!in_32bit_syscall() && (flags & MAP_32BIT))
180                  goto bottomup;
181
182          /* requesting a specific address */
183          if (addr) {
184                  addr &= PAGE_MASK;
185                  if (!mmap_address_hint_valid(addr, len))
186                          goto get_unmapped_area;
187
188                  vma = find_vma(mm, addr);
189                  if (!vma || addr + len <= vm_start_gap(vma))
190                          return addr;
191           }
192  get_unmapped_area:
193
194          info.flags = VM_UNMAPPED_AREA_TOPDOWN;
195          info.length = len;
196          info.low_limit = PAGE_SIZE;
197          info.high_limit = get_mmap_base(0);
198
199           /*
200           * If hint address is above DEFAULT_MAP_WINDOW, look for unmapped area
201           * in the full address space.
202            *
203           * !in_32bit_syscall() check to avoid high addresses for x32
204           * (and make it no op on native i386).
205            */
206          if (addr > DEFAULT_MAP_WINDOW && !in_32bit_syscall())
207                  info.high_limit += TASK_SIZE_MAX - DEFAULT_MAP_WINDOW;
208
209          info.align_mask = 0;
```

<!-- page: 319 -->

```text
210          info.align_offset = pgoff << PAGE_SHIFT;
211          if (filp) {
212                  info.align_mask = get_align_mask();
213                  info.align_offset += get_align_bits();
214           }
215          addr = vm_unmapped_area(&info);
216          if (!(addr & ~PAGE_MASK))
217                  return addr;
218          VM_BUG_ON(addr != -ENOMEM);
219
220  bottomup:
221           /*
222           * A failed mmap() very likely causes application failure,
223           * so fall back to the bottom-up function here. This scenario
224           * can happen with large stack limits and large mmap()
225           * allocations.
226            */
227          return arch_get_unmapped_area(filp, addr0, len, pgoff, flags);
228  }
Listing 5-22: x86-64-specific arch/x86/kernel/sys_x86_64.c: x86-64-specific
arch_get_unmapped_area_topdown()
```

我们首先执行基本的健全性检查——如果长度超过了整个允许的虚拟地址范围，那么该映射显然是无效的，我们就会报错。这种检查对于损坏的输入非常有用，因为正常工作的用户永远不会指定如此严重错误的参数。

如果用户指定了 MAP_FIXED，则无需执行任何操作，因此我们直接退出。同样，如果这是一个通过 MAP_32BIT 限制为 32 位的映射，我们强制使用遗留的自底向上方法。

然后我们处理提供提示的情况（即调用 mmap() 函数时 addr 参数为非 NULL，但未指定 MAP_FIXED）。首先，我们对地址进行页对齐，因为这是任何 mmap() 映射的严格要求。

接下来，调用 mmap_address_hint_valid() 以确保提示是合理的——这检查以确保映射不会超过最大可寻址虚拟范围，并且映射不会跨越 4 级和 5 级 x86-64 映射范围，因为这可能导致难以发现的 bug。

最后，我们检查提示是否会与 VMA（包括任何栈保护间隙）重叠——如果是，我们简单地使用未映射区域逻辑获取适当的地址，就好像未指定提示一样。否则，如果没有重叠，我们使用提供的（页对齐的）提示。

最终，我们指定一个有效范围——从虚拟地址空间的最小 1 页（以允许 NULL 指针指向地址 0 的功能）到由 get_mmap_base() 获取的基础 mmap 地址，该函数简单地检索进程地址空间的 struct mm_struct->mmap_base 值。

<!-- page: 320 -->

这个 mmap_base 参数由 arch_pick_mmap_layout() 确定，该函数在进程最初执行时由 setup_new_exec() 调用。

arch_pick_mmap_base() 函数被调用来获取此基础值，最终调用如清单 5-23 所示的 mmap_base()。

```text
82  static unsigned long mmap_base(unsigned long rnd, unsigned long task_size,
83                                 struct rlimit *rlim_stack)
84  {
85          unsigned long gap = rlim_stack->rlim_cur;
86          unsigned long pad = stack_maxrandom_size(task_size) + stack_guard_gap;
87          unsigned long gap_min, gap_max;
88
89          /* Values close to RLIM_INFINITY can overflow. */
90          if (gap + pad > gap)
91                  gap += pad;
92
93           /*
94           * Top of mmap area (just below the process stack).
95           * Leave an at least ~128 MB hole with possible stack randomization.
96            */
97          gap_min = SIZE_128M;
98          gap_max = (task_size / 6) * 5;
99
100          if (gap < gap_min)
101                  gap = gap_min;
102          else if (gap > gap_max)
103                  gap = gap_max;
104
105          return PAGE_ALIGN(task_size - gap - rnd);
106  }
Listing 5-23: arch/x86/mm/mmap.c: x86-64 mmap_base()
```

这会在最大虚拟地址的顶部下方建立一个间隙，该间隙将决定我们为新的内存映射分配未映射空间时的最大地址。

该值始终被限制在 128 MiB 和 5

# 6 最大虚拟地址空间之间，以便在映射的末尾与可用地址空间的顶部之间提供一个合理的间隙。

出于安全目的，该基础值会补充一个随机值，既用于映射本身（由 rnd 表示），也用于栈，后者会根据 stack_maxrandom_size() 确定的其可能达到的最大大小进行偏移（对于 64 位系统，该值为 1 GiB）。

最终结果由最大栈大小和随机化、栈保护间隙（在栈与其他映射之间维持的间隙，以确保它们不会相互碰撞）以及由 mmap_rnd_bits 确定的最大熵量范围内的随机字节数共同决定，后者由 CONFIG_ARCH_MMAP_RAND_BITS 指定，对于 x86-64 默认为 28 位（256 MiB），但也可以通过 vm.mmap_rnd_bits 可调参数进行调整。

<!-- page: 321 -->

设置该值后，一个 struct vm_unmapped_area_info 对象将根据架构要求填充这些边界和对齐设置，然后调用 vm_unmapped_area() 来执行确定映射放置位置的主要工作。对于自顶向下情况（此处仅考虑此情况），最终会调用 unmapped_area_topdown()（省略了与 x86-64 无关的对齐掩码检查），如清单 5-24 所示。

```text
1966 static unsigned long unmapped_area_topdown(struct vm_unmapped_area_info *info)
1967 {
1968          struct mm_struct *mm = current->mm;
1969          struct vm_area_struct *vma;
1970          unsigned long length, low_limit, high_limit, gap_start, gap_end;
...
1977           /*
1978           * Adjust search limits by the desired length.
1979           * See implementation comment at top of unmapped_area().
1980            */
1981          gap_end = info->high_limit;
1982          if (gap_end < length)
1983                  return -ENOMEM;
1984          high_limit = gap_end - length;
1985
1986          if (info->low_limit > high_limit)
1987                  return -ENOMEM;
1988          low_limit = info->low_limit + length;
1989
1990          /* Check highest gap, which does not precede any rbtree node */
1991          gap_start = mm->highest_vm_end;
1992          if (gap_start <= high_limit)
1993                  goto found_highest;
1994
1995          /* Check if rbtree root looks promising */
1996          if (RB_EMPTY_ROOT(&mm->mm_rb))
1997                  return -ENOMEM;
1998          vma = rb_entry(mm->mm_rb.rb_node, struct vm_area_struct, vm_rb);
1999          if (vma->rb_subtree_gap < length)
2000                  return -ENOMEM;
2001
2002          while (true) {
2003                  /* Visit right subtree if it looks promising */
2004                  gap_start = vma->vm_prev ? vm_end_gap(vma->vm_prev) : 0;
2005                  if (gap_start <= high_limit && vma->vm_rb.rb_right) {
2006                          struct vm_area_struct *right =
2007                                  rb_entry(vma->vm_rb.rb_right,
2008                                           struct vm_area_struct, vm_rb);
2009                          if (right->rb_subtree_gap >= length) {
2010                                  vma = right;
2011                                  continue;
```

<!-- page: 322 -->

```text
2012                            }
2013                    }
2014
2015 check_current:
2016                  /* Check if current node has a suitable gap */
2017                  gap_end = vm_start_gap(vma);
2018                  if (gap_end < low_limit)
2019                          return -ENOMEM;
2020                  if (gap_start <= high_limit &&
2021                      gap_end > gap_start && gap_end - gap_start >= length)
2022                          goto found;
2023
2024                  /* Visit left subtree if it looks promising */
2025                  if (vma->vm_rb.rb_left) {
2026                          struct vm_area_struct *left =
2027                                  rb_entry(vma->vm_rb.rb_left,
2028                                           struct vm_area_struct, vm_rb);
2029                          if (left->rb_subtree_gap >= length) {
2030                                  vma = left;
2031                                  continue;
2032                            }
2033                    }
2034
2035                  /* Go back up the rbtree to find next candidate node */
2036                  while (true) {
2037                          struct rb_node *prev = &vma->vm_rb;
2038                          if (!rb_parent(prev))
2039                                  return -ENOMEM;
2040                          vma = rb_entry(rb_parent(prev),
2041                                         struct vm_area_struct, vm_rb);
2042                          if (prev == vma->vm_rb.rb_right) {
2043                                  gap_start = vma->vm_prev ?
2044                                          vm_end_gap(vma->vm_prev) : 0;
2045                                  goto check_current;
2046                            }
2047                    }
2048           }
2049
2050 found:
2051          /* We found a suitable gap. Clip it with the original high_limit. */
2052          if (gap_end > info->high_limit)
2053                  gap_end = info->high_limit;
2054
2055 found_highest:
2056          /* Compute highest gap address at the desired alignment */
2057          gap_end -= info->length;
...
```

<!-- page: 323 -->

```text
2060          VM_BUG_ON(gap_end < info->low_limit);
2061          VM_BUG_ON(gap_end < gap_start);
2062          return gap_end;
2063 }
Listing 5-24: mm/mmap.c: unmapped_area_topdown()
```

首先，值得从自底向上版本的函数 unmapped_area() 中引用的注释入手，如清单 5-25 所示。

```text
1865           /*
1866           * We implement the search by looking for an rbtree node that
1867           * immediately follows a suitable gap. That is,
1868           * - gap_start = vma->vm_prev->vm_end <= info->high_limit - length;
1869           * - gap_end   = vma->vm_start        >= info->low_limit  + length;
1870           * - gap_end - gap_start >= length
1871            */
Listing 5-25: mm/mmap.c: unmapped_area() comment
```

因此，重要的是要记住，我们并不是在寻找一个具有足够空间以容纳我们要插入的 VMA 的地址，而是在寻找一个具有足够大的间隙以放置它的节点。

因此，我们首先将 high_limit 设置为等于最大地址（gap_end）减去映射长度，将 low_limit 设置为等于最小地址（info->low_limit）加上映射长度。

我们使用缓存值 `struct mm_struct->highest_vm_end` 来判断是否可以直接插入到已映射值的末尾，如果是，则可以继续执行到 `found_highest` 标签（注意，该值考虑了由 `vm_end_gap()` 确定的栈保护间隙）。

如果此检查失败，则意味着地址空间末尾没有足够的空间，因此我们必须找到另一个 VMA 之后的位置来插入。

因此，我们必须遍历树以找到放置新映射的位置。在我们遍历的每个 VMA 中，我们完全依赖于存储在 `struct vm_area_struct->rb_subtree_gap` 字段中的元数据。该字段维护了此 VMA 与其前一个 VMA 之间，或树中位于其下方的任何 VMA 之间的最大间隙的记录。

在整个遍历过程中，我们维护 `gap_start` 和 `gap_end` 作为我们发现的每个间隙的边界，并随着遍历进行调整。我们使用 `vm_start_gap()` 和 `vm_end_gap()`（针对正在检查的 VMA 之前的那个 VMA）来获取 VMA 的起始/结束地址，如果 VMA 是栈，则偏移栈保护间隙，并注意溢出问题。

我们首先确保红黑树的根节点有效，并且树中至少有一个节点具有足够的间隙（通过检查根节点的 `rb_subtree_gap`，我们可以立即确定这一点）。

由于我们在寻找可能的最大值，因此我们总是从遍历右节点开始（作为一个平衡搜索树，这将始终导致地址更高的 VMA

<!-- page: 324 -->

），直到到达没有右子树的节点，此时声明 `check_current` 标签。

如果 `gap_end` 低于下限，这意味着我们正在检查的 VMA 之前的间隙不足以容纳候选映射，因此我们必须报错退出。否则，我们检查此 VMA 之前是否有足够的间隙。

请注意，我们要将条目放置在最高节点之前（因为否则我们将把 VMA 放置在进程地址空间的末尾，而我们已经对此进行了检查），因此我们将 `gap_start` 和 `gap_end` 设置为前一个 VMA 的（经过栈保护调整的）结束地址和此 VMA 的（同样经过栈保护调整的）开始地址 – 如果这可以容纳 VMA，则继续执行到 `found` 标签。

否则，我们必须遍历任何存在的左节点，并再次循环 – 当我们恢复循环时，我们将优先遍历我们在每个已遍历的左节点实例处的右节点，因此将始终趋向于具有足够间隙以容纳映射的最大地址 VMA。

如果当前正在检查的 VMA 是树中的叶节点，并且其间隙不足以存储 VMA，我们沿树向上遍历，寻找第一个此节点大于（即在树的右侧）的父 VMA 实例，然后继续检查该父节点的左子节点。如果找不到这样的父节点，则搜索失败，我们报错退出。

当我们最终找到足够的间隙时，我们使用 `gap_end` 存储间隙的结束地址（考虑栈保护间隙），将其限制在指定的原始最大限制内，减去映射的长度，并返回此值。

为了说明这个过程，让我们检查一个最终不包含足够间隙的树，以及节点遍历的顺序，如图 5-2 所示。

```text
6
8                                  4
9                7                5                1
2
3
```

图 5-2: VMA 树间隙遍历示例

如您所见，`unmapped_area_topdown()` 中实现的算法导致从“最右侧”节点（即具有最大地址的节点）到最左侧节点（即具有最小地址的节点）的遍历。

![Vector illustrations or tables on PDF page 324](../images/page-0324-vector-snapshot.png)

<!-- page: 325 -->

### 5.0.6 解除内存映射

可以通过 `munmap()` 解除由 `mmap()`（或其他方式）分配的内存映射，它接受一个虚拟地址和长度，在该范围内所有 VMA 将被移除，并且所有底层页的引用计数将减少。这通过 `munmap` 系统调用实现，如清单 5-26 所示。

```text
2881 SYSCALL_DEFINE2(munmap, unsigned long, addr, size_t, len)
2882 {
2883          addr = untagged_addr(addr);
2884          return __vm_munmap(addr, len, true);
2885 }
Listing 5-26: mm/mmap.c: munmap() system call
```

这将解除映射操作委托给 `__vm_munmap()`*，后者在调用 `__do_munmap()` 进行繁重工作之前获取 `struct mm_struct->mmap_lock` 的写锁（省略了超出范围的 userfaultfd 逻辑），如清单 5-27 所示。

```text
2850 static int __vm_munmap(unsigned long start, size_t len, bool downgrade)
2851 {
2852          int ret;
2853          struct mm_struct *mm = current->mm;
2854          LIST_HEAD(uf);
2855
2856          if (mmap_write_lock_killable(mm))
2857                  return -EINTR;
2858
2859          ret = __do_munmap(mm, start, len, &uf, downgrade);
2860           /*
2861           * Returning 1 indicates mmap_lock is downgraded.
2862           * But 1 is not legal return value of vm_munmap() and munmap(), reset
2863           * it to 0 before return.
2864            */
2865          if (ret == 1) {
2866                  mmap_read_unlock(mm);
2867                  ret = 0;
2868          } else
2869                  mmap_write_unlock(mm);
...
2872          return ret;
2873 }
Listing 5-27: mm/mmap.c: __vm_munmap()
```

### 检查 __do_munmap如清单 5-28.

*. untagged_addr() 调用仅与那些为特定目的对虚拟地址进行标记的特定体系结构相关，此处不作讨论。

<!-- page: 326 -->

```text
2754 int __do_munmap(struct mm_struct *mm, unsigned long start, size_t len,
2755                  struct list_head *uf, bool downgrade)
2756 {
2757          unsigned long end;
2758          struct vm_area_struct *vma, *prev, *last;
2759
2760          if ((offset_in_page(start)) || start > TASK_SIZE || len > TASK_SIZE-
start)
2761                  return -EINVAL;
2762
2763          len = PAGE_ALIGN(len);
2764          end = start + len;
2765          if (len == 0)
2766                  return -EINVAL;
2767
2768           /*
2769           * arch_unmap() might do unmaps itself.  It must be called
2770           * and finish any rbtree manipulation before this code
2771           * runs and also starts to manipulate the rbtree.
2772            */
2773          arch_unmap(mm, start, end);
2774
2775          /* Find the first overlapping VMA where start < vma->vm_end */
2776          vma = find_vma_intersection(mm, start, end);
2777          if (!vma)
2778                  return 0;
2779          prev = vma->vm_prev;
2780
2781           /*
2782           * If we need to split any vma, do it now to save pain later.
2783            *
2784           * Note: mremap's move_vma VM_ACCOUNT handling assumes a partially
2785           * unmapped vm_area_struct will remain in use: so lower split_vma
2786           * places tmp vma above, and higher split_vma places tmp vma below.
2787            */
2788          if (start > vma->vm_start) {
2789                  int error;
2790
2791                    /*
2792                   * Make sure that map_count on return from munmap() will
2793                   * not exceed its limit; but let map_count go just above
2794                   * its limit temporarily, to help free resources as expected.
2795                     */
2796                  if (end < vma->vm_end && mm->map_count >= sysctl_max_map_count
)
2797                          return -ENOMEM;
2798
```

<!-- page: 327 -->

```text
2799                  error = __split_vma(mm, vma, start, 0);
2800                  if (error)
2801                          return error;
2802                  prev = vma;
2803           }
2804
2805          /* Does it split the last one? */
2806          last = find_vma(mm, end);
2807          if (last && end > last->vm_start) {
2808                  int error = __split_vma(mm, last, end, 1);
2809                  if (error)
2810                          return error;
2811           }
2812          vma = vma_next(mm, prev);
...
2829          /* Detach vmas from rbtree */
2830          if (!detach_vmas_to_be_unmapped(mm, vma, prev, end))
2831                  downgrade = false;
2832
2833          if (downgrade)
2834                  mmap_write_downgrade(mm);
2835
2836          unmap_region(mm, vma, prev, start, end);
2837
2838          /* Fix up all other VM information */
2839          remove_vma_list(mm, vma);
2840
2841          return downgrade ? 1 : 0;
2842 }
Listing 5-28: mm/mmap.c: __do_munmap()
```

首先，我们通过 offset_in_page() 检查起始值是否页对齐，并通过与 TASK_SIZE 的比较检查其是否为有效的虚拟地址；若无效则报错退出。随后，我们检查以确保对起始值和长度求和时不会发生溢出。

### 某些架构可能会通过 arch_unmap() 挂钩解除映射操作，但目前这仅对 powerpc 有意义。

我们通过 find_vma_intersection() 识别位于指定范围内的第一个 struct vm_area_struct（VMA）（有关 VMA 遍历的更多信息，请参阅 4.4.5），如果未能找到则提前退出。

在释放范围内的内存时，我们允许用户自由指定地址范围——该范围内可能包含多个 VMA，所有这些 VMA 都必须被释放；此外，该范围可能与 VMA 重叠，如图 5-3 所示。

![Vector illustrations or tables on PDF page 327](../images/page-0327-vector-snapshot.png)

<!-- page: 328 -->

```text
start                                                            start + len
```

图 5-3：munmap() VMA 情形

我们使用 __split_vma() 处理重叠的 VMA（有关 VMA 拆分的详细探讨，请参见第 5.1.4 节），并仔细检查以确保以这种方式拆分不会导致映射的 VMA 数量超过 vm.max_map_count 可调参数（如果指定范围内仅包含一个 VMA，而我们正在对其进行拆分，则此操作会使映射的 VMA 数量净增加一个）。

现在我们已经拆分了所有重叠的 VMA，必须隔离该范围内的 VMA，以便遍历并移除其中的每一个，我们通过 detach_vmas_to_be_unmapped() 来实现这一点（下文将详述）。如果此函数返回 true，则表明我们不再需要对 struct mm_struct->mmap_lock 信号量持有写锁，因此可以降级为读锁。

最后，我们通过 unmap_region() 执行 TLB 失效、引用计数递减以及可能的底层物理页释放（有关此过程的深入描述，请参见第 7.1.1 节），然后调用 remove_vma_list() 以更新统计信息和已记账内存（我们稍后将对此进行考察）。

```text
Examining detach_vmas_to_be_unmapped() as shown in Listing 5-29.
2628 /*
2629   * Create a list of vma's touched by the unmap, removing them from the mm's
2630   * vma list as we go..
2631   */
2632 static bool
2633 detach_vmas_to_be_unmapped(struct mm_struct *mm, struct vm_area_struct *vma,
2634          struct vm_area_struct *prev, unsigned long end)
2635 {
2636          struct vm_area_struct **insertion_point;
2637          struct vm_area_struct *tail_vma = NULL;
2638
2639          insertion_point = (prev ? &prev->vm_next : &mm->mmap);
2640          vma->vm_prev = NULL;
2641          do {
2642                  vma_rb_erase(vma, &mm->mm_rb);
2643                  if (vma->vm_flags & VM_LOCKED)
2644                          mm->locked_vm -= vma_pages(vma);
2645                    mm->map_count--;
2646                  tail_vma = vma;
2647                  vma = vma->vm_next;
2648          } while (vma && vma->vm_start < end);
2649          *insertion_point = vma;
2650          if (vma) {
```

![Vector illustrations or tables on PDF page 328](../images/page-0328-vector-snapshot.png)

<!-- page: 329 -->

```text
2651                  vma->vm_prev = prev;
2652                  vma_gap_update(vma);
2653          } else
2654                  mm->highest_vm_end = prev ? vm_end_gap(prev) : 0;
2655          tail_vma->vm_next = NULL;
2656
2657          /* Kill the cache */
2658          vmacache_invalidate(mm);
2659
2660           /*
2661           * Do not downgrade mmap_lock if we are next to VM_GROWSDOWN or
2662           * VM_GROWSUP VMA. Such VMAs can change their size under
2663           * down_read(mmap_lock) and collide with the VMA we are about to unmap
.
2664            */
2665          if (vma && (vma->vm_flags & VM_GROWSDOWN))
2666                  return false;
2667          if (prev && (prev->vm_flags & VM_GROWSUP))
2668                  return false;
2669          return true;
2670 }
Listing 5-29: mm/mmap.c: detach_vmas_to_be_unmapped()
```

首先，我们确定“插入点”，即为了反映这些虚拟内存区域的移除而必须更新的指针。如果被移除的范围并非从进程地址空间的起始位置开始，那么该指针指向的是前一个虚拟内存区域的 struct vm_area_struct->vm_next 字段；否则，它指向 struct mm_struct->mmap 字段，该字段是地址空间中虚拟内存区域列表的起始位置。

接下来，我们开始执行分离该范围内虚拟内存区域的过程：将第一个虚拟内存区域的 vm_prev 设置为 NULL，并通过 tail_vma 跟踪该范围内的最后一个虚拟内存区域，以便最终将其 vm_next 字段也设置为 NULL。

然后，我们遍历该范围内的每个 VMA（虚拟内存区域），通过 vma_rb_erase() 将其从进程地址空间的红黑树中移除（有关此操作的更多信息，请参见第 4.4.4 节），并递减进程地址空间的 map_count。

当此操作完成后，我们将紧随被移除范围之后的 VMA 放置在插入点，更新与红黑树相关的间隙元数据，并将尾部 VMA 从树的其余部分中隔离出来。

现在，我们已从红黑树和 VMA 链表中移除了这些 VMA，它们实际上已不再存在。因此，我们通过 vmacache_invalidate() 使 VMA 缓存失效（有关 VMA 缓存的更多信息，请参见第 4.4.5.1 节）。

最后，我们确定是否可以将 struct mm_struct->mmap_lock 信号量上的写锁降级为读锁——如果紧随其后的 VMA 是一个向下增长的栈，而前一个 VMA 是一个向上增长的栈，则我们不进行降级，因为栈可能会改变其 vm_start（如果是向下增长的栈）或 vm_end（如果是向上增长的栈），这可能会

<!-- page: 330 -->

### 导致意外访问尚未针对被移除范围失效的 TLB（快表）缓存条目。

### 最后，考察如清单 5-30 所示的 remove_vma_list()。

```text
2583 /*
2584   * Ok - we have the memory areas we should free on the vma list,
2585   * so release them, and do the vma updates.
2586   *
2587   * Called with the mm semaphore held.
2588   */
2589 static void remove_vma_list(struct mm_struct *mm, struct vm_area_struct *vma)
2590 {
2591          unsigned long nr_accounted = 0;
2592
2593          /* Update high watermark before we lower total_vm */
2594          update_hiwater_vm(mm);
2595          do {
2596                  long nrpages = vma_pages(vma);
2597
2598                  if (vma->vm_flags & VM_ACCOUNT)
2599                          nr_accounted += nrpages;
2600                  vm_stat_account(mm, vma->vm_flags, -nrpages);
2601                  vma = remove_vma(vma);
2602          } while (vma);
2603          vm_unacct_memory(nr_accounted);
2604          validate_mm(mm);
2605 }
Listing 5-30: mm/mmap.c: remove_vma_list()
```

我们首先通过 update_hiwater_vm() 更新 struct mm_struct->hiwater_vm 统计信息（因为我们即将减少 total_vm，所以确保保持其一致性）。

然后，对于每个要移除的 VMA，我们通过 vm_stat_account() 更新 mm_struct 的 exec_vm、stack_vm 和 data_vm 统计信息，并统计那些实际上被计数的 VMA 的页数。最后，我们通过 remove_vma() 关闭并释放每个 struct vm_area_struct 对象（我们将很快对此进行考察）。

在处理完每个 VMA 后，我们通过 vm_unacct_memory() 更新每 CPU 的 Committed_AS 统计信息，并且如果指定了 CONFIG_DEBUG_VM_RB，则通过 validate_mm() 验证进程地址空间。

### 考察如清单 5-31 所示的 remove_vma()。

```text
134  /*
135   * Close a vm structure and free it, returning the next.
136   */
137  static struct vm_area_struct *remove_vma(struct vm_area_struct *vma)
138  {
139          struct vm_area_struct *next = vma->vm_next;
```

<!-- page: 331 -->

```text
140
141          might_sleep();
142          if (vma->vm_ops && vma->vm_ops->close)
143                  vma->vm_ops->close(vma);
144          if (vma->vm_file)
145                  fput(vma->vm_file);
146          mpol_put(vma_policy(vma));
147          vm_area_free(vma);
148          return next;
149  }
Listing 5-31: mm/mmap.c: remove_vma()
```

如果该 VMA 由文件支持，并且文件系统指定了一个在 VMA 被移除时调用的 close 函数，则调用该函数。同样，如果与该 VMA 关联了一个 struct file 对象，则其引用计数会减少，任何关联的 NUMA 内存策略的引用计数也会减少，之后通过 vm_area_free() 释放 VMA 本身（参见清单 5-45）。

## 5.1 VMA 合并与拆分

### 5.1.1 VMA 合并

用户态内存的虚拟区域，由 struct vm_area_struct（VMA）表示，既由其在内存中的位置分隔，也由它们的属性分隔（由 can_vma_merge_before() 和 can_vma_merge_after() 确定——我们将很快考察这两个函数）。当通过 mmap()、mremap() 或 brk() 系统调用映射/重新映射 VMA，或者通过例如 mprotect() 更改其属性时，我们可能能够合并它们。此合并操作由 vma_merge() 执行（持有 struct mm_struct->mmap_lock 信号量的写锁），其主要*参数为：

- mm – 与进程关联的 mm_struct。

- prev – 紧邻要合并的虚拟范围之前的 VMA（如果插入的 VMA 将是地址空间中的第一个 VMA，则为 NULL）。

- addr – 要插入地址空间的 VMA 的第一个地址，或者是属性正在被更改的范围的第一个地址。

- end – 此范围的排他上界（即位于该范围之上但不属于该范围的第一个虚拟地址）。

- vm_flags – 正在合并的区域的 VMA 标志。

存在八种可能发生合并的情况（其中 prev、area 和 next 分别是前一个、相邻和下一个 VMA）：

1. 新映射，合并两者 – prev->vm_end 等于 addr，end 等于 next->vm_start，且两者均可合并。

*. 还有更多参数，当我们详细查看该函数时再考察。

<!-- page: 332 -->

2. 新映射，合并前一个 – prev->vm_end 等于 addr，且 prev 可合并。

3. 新映射，合并下一个 – end 等于 next->vm_start，且 next 可合并。

4. 调整映射，合并下一个，缩小前一个 – addr 等于 area->vm_start，end 等于 prev->vm_end 和 next->vm_start，但仅 next 可合并。

5. 调整映射，合并前一个，缩小当前 – addr 等于 area->vm_start 和 prev->vm_end，但仅 prev 可合并。

6. 调整映射，合并两者 – addr 等于 area->vm_start 和 prev->vm_end，end 等于 next->vm_start，且 prev 和 next 均可合并。

7. 调整映射，合并前一个 – addr 等于 area->vm_start 和 prev->vm_end，end 等于 area->vm_end，且仅 prev 可合并。

8. 调整映射，合并下一个 – addr 等于 area->vm_start，end 等于 next->vm_start，且仅 next 可合并。

我们在图 5-4 中对此进行了可视化展示。

![Vector illustrations or tables on PDF page 332](../images/page-0332-vector-snapshot.png)

<!-- page: 333 -->

1. 新映射合并两者

2. 新映射合并前一个

3. 新映射合并下一个

4. 调整映射合并下一个，缩小前一个

5. 调整映射合并前一个，缩小当前

6. 调整映射合并两者

7. 调整映射合并前一个

8. 调整映射合并下一个

Figure 5-4: vma_merge() 合并情况

这些情况在代码中均被明确引用，并按上述编号排列。请注意，输入范围仅指定了我们尝试扩展现有 VMA 以覆盖的范围，要么跨越一个空的内存“空洞”（情况 1 - 3），要么是在调整现有 VMA 的属性之后（情况 4-8）。

VMA 合并由 vma_merge() 执行。省略掉作用域外的 userfaultfd，它从以下位置被调用：

![Vector illustrations or tables on PDF page 333](../images/page-0333-vector-snapshot.png)

<!-- page: 334 -->

- mmap_region() – 当通过 mmap() 首次映射内存时，我们尝试扩展现有 VMA 以覆盖映射的范围。这避免了我们需要分配一个新的 VMA，并保持了紧邻的 VMA 必须具有不同属性的不变量（情况 1 - 3）。

- do_brk_flags() – 类似于 mmap() 的情况，如果可能，我们尝试将映射的范围与现有 VMA 合并，而不是分配一个新的 VMA（情况 1 - 3）。

- copy_vma() – 由 remap() 用于将 VMA 复制到新位置。我们确定新的 VMA 是否可以与其被重定位到的位置进行合并（情况 1 - 3）。

- mprotect_fixup() – 由 mprotect() 使用，用于更改 VMA 的一部分的保护标志。它尝试将新调整的内存范围与相邻范围合并，如果无法合并，则现有的 VMA 将被拆分（情况 4 - 8）。

- madvise_update_vma() – 在 VMA 标志可能已更改的情况下由 madvise() 调用，在这种情况下，必须尝试将现有的 VMA 与相邻 VMA 合并，如果无法合并，则现有的 VMA 将被拆分（情况 4 - 8）。

- mlock_fixup() – 当 mlock() 系统调用可能导致 VM_LOCKED 标志被设置或清除时（通过 apply_vma_lock_flags() 或 apply_mlockall_flags()），我们必须尝试将调整后的范围与相邻 VMA 合并，否则拆分调整后的区域（情况 4 - 8）。

- mbind_range() – 决定 VMA 属性的部分因素是其 NUMA 内存策略（有关 NUMA 整体的更多信息，请参阅 NUMA 章节）。鉴于此，当调用 mbind() 系统调用时，我们必须像其他 VMA 调整情况一样，检查是否可以将调整后的区域与相邻 VMA 合并，否则我们必须将其拆分（情况 4 - 8）。

这里需要注意的一个重要细微差别是，对于调整映射的函数（即指定跨越现有 VMA 的地址范围），输入地址 (addr) 要么等于某个 VMA（将被指定为 area）的 va_start，在这种情况下 prev 将是跨越的那个 VMA 之前的 VMA；要么如果存在偏移，prev 将指定被跨越且仅在情况 4 中可合并的 VMA。

现在我们已经检查了每个合并情况，让我们来看看 Listing 5-32 中显示的 vma_merge() 函数本身。

```text
1122 struct vm_area_struct *vma_merge(struct mm_struct *mm,
1123                          struct vm_area_struct *prev, unsigned long addr,
1124                          unsigned long end, unsigned long vm_flags,
1125                          struct anon_vma *anon_vma, struct file *file,
1126                          pgoff_t pgoff, struct mempolicy *policy,
1127                          struct vm_userfaultfd_ctx vm_userfaultfd_ctx,
1128                          struct anon_vma_name *anon_name)
1129 {
```

<!-- page: 335 -->

```text
1130          pgoff_t pglen = (end - addr) >> PAGE_SHIFT;
1131          struct vm_area_struct *area, *next;
1132          int err;
1133
1134           /*
1135           * We later require that vma->vm_flags == vm_flags,
1136           * so this tests vma->vm_flags & VM_SPECIAL, too.
1137            */
1138          if (vm_flags & VM_SPECIAL)
1139                  return NULL;
1140
1141          next = vma_next(mm, prev);
1142          area = next;
1143          if (area && area->vm_end == end)                /* cases 6, 7, 8 */
1144                  next = next->vm_next;
1145
1146          /* verify some invariant that must be enforced by the caller */
1147          VM_WARN_ON(prev && addr <= prev->vm_start);
1148          VM_WARN_ON(area && end > area->vm_end);
1149          VM_WARN_ON(addr >= end);
1150
1151           /*
1152           * Can it merge with the predecessor?
1153            */
1154          if (prev && prev->vm_end == addr &&
1155                          mpol_equal(vma_policy(prev), policy) &&
1156                          can_vma_merge_after(prev, vm_flags,
1157                                              anon_vma, file, pgoff,
1158                                              vm_userfaultfd_ctx, anon_name)) {
1159                    /*
1160                   * OK, it can.  Can we now merge in the successor as well?
1161                     */
1162                  if (next && end == next->vm_start &&
1163                                  mpol_equal(policy, vma_policy(next)) &&
1164                                  can_vma_merge_before(next, vm_flags,
1165                                                       anon_vma, file,
1166                                                             pgoff+pglen,
1167                                                             vm_userfaultfd_ctx,
anon_name) &&
1168                                  is_mergeable_anon_vma(prev->anon_vma,
1169                                                        next->anon_vma, NULL)) {
1170                                                          /* cases 1, 6 */
1171                          err = __vma_adjust(prev, prev->vm_start,
1172                                           next->vm_end, prev->vm_pgoff, NULL,
1173                                               prev);
1174                  } else                                  /* cases 2, 5, 7 */
1175                          err = __vma_adjust(prev, prev->vm_start,
```

<!-- page: 336 -->

```text
1176                                           end, prev->vm_pgoff, NULL, prev);
1177                  if (err)
1178                          return NULL;
1179                  khugepaged_enter_vma(prev, vm_flags);
1180                  return prev;
1181           }
Listing 5-32: mm/mmap.c: vma_merge() preface and predecessor merge
```

请注意，此函数的调用者将持有 struct mm_struct->mmap_lock 写锁。此函数的调用者保证由 addr 和 end 指定的地址范围满足以下标准之一：

- addr - end 将跨越一个空洞，即未映射的内存（如果可合并，这将是情况 1 - 3 之一）。

- addr - end 将跨越 prev 的一部分（如果 end 等于 prev->end，则如果另一个 VMA 紧邻，则可能适用情况 4）。

- 在所有其他情况下，addr 将等于 area->vm_start（如果可合并，则这将是情况 5 - 8 之一）。

我们使用 vma_next() 获取 prev 之后的 VMA。如果 prev 为 NULL（意味着输入内存范围跨越地址空间中的第一个 VMA 或第一个 VMA 之前的内存空洞），则它简单地通过 mm_struct->mmap 获取第一个 VMA。

然后我们将 area 分配给此 VMA，仅当 addr 和 end 完全跨越 area VMA 时（情况 6 - 8），才更新 next 以指向其后的 VMA。

最后，在检查可合并性之前，我们断言一些基本原则 – 如果输入 addr 在 prev 之前开始，在 area->vm_end 之后结束，或者无意义地 addr 和 end 不代表有效的内存范围，那么一定出了严重错误。

我们首先检查是否可以与 prev 合并 – 这涵盖了情况 1、2、5 - 7。prev 的一般可合并性由 mpol_equal() 确定，该函数确定 NUMA 内存策略是否相等（有关内存策略的更多信息，请参阅 NUMA 章节），并将所有其他可合并性检查委托给 can_vma_merge_after()。

然后我们需要通过检查 next 是否以相同方式可合并来区分情况 1 和 6（prev 和 next 都合并）与其他情况 – 检查内存策略和可合并性，只是这次通过 can_vma_merge_before()。

一个区别是，struct anon_vma 的可合并性通过 is_mergeable_anon_vma() 在 prev 和 next 之间进行检查。我们稍后将详细研究此函数（你可以在第 7 章中阅读更多关于 anon_vma 对象和反向映射的内容），但这是当 prev 和 next 都被确定与输入地址范围可合并时，唯一不能保证在 prev 和 next 之间兼容的标准。

最后，合并的重活被委托给 __vma_adjust()。我们稍后也将研究此函数及其参数化方式。

<!-- page: 337 -->

如果在调整时发生错误，我们返回 NULL 以表示无法合并；否则，由于我们将地址范围折叠到 prev 中，我们将其作为新合并的 VMA 返回。

### 让我们检查无法与 prev 合并的情况，如清单 5-33 所示。

```text
1183           /*
1184           * Can this new request be merged in front of next?
1185            */
1186          if (next && end == next->vm_start &&
1187                          mpol_equal(policy, vma_policy(next)) &&
1188                          can_vma_merge_before(next, vm_flags,
1189                                               anon_vma, file, pgoff+pglen,
1190                                               vm_userfaultfd_ctx, anon_name)) {
1191                  if (prev && addr < prev->vm_end)        /* case 4 */
1192                          err = __vma_adjust(prev, prev->vm_start,
1193                                           addr, prev->vm_pgoff, NULL, next);
1194                  else {                                  /* cases 3, 8 */
1195                          err = __vma_adjust(area, addr, next->vm_end,
1196                                           next->vm_pgoff - pglen, NULL, next);
1197                            /*
1198                           * In case 3 area is already equal to next and
1199                           * this is a noop, but in case 8 "area" has
1200                           * been removed and next was expanded over it.
1201                              */
1202                          area = next;
1203                    }
1204                  if (err)
1205                          return NULL;
1206                  khugepaged_enter_vma(area, vm_flags);
1207                  return area;
1208           }
1209
1210          return NULL;
1211 }
Listing 5-33: mm/mmap.c: vma_merge() successor merge only
```

我们首先检查是否根本可以与 next 合并，如上所述（只是不执行额外的 is_mergeable_anon_vma() 检查）——如果无法合并，则完全不可能进行合并，我们通过返回 NULL 来指示这一点。

否则，我们检查地址范围是否跨越 prev 的末尾（情况 4），在这种情况下，我们返回 area，它将与 next 合并，并由从 prev 末尾切出的新合并 VMA 和 next 的全部组成。

否则，在情况 3 中，我们已经将 area 赋值为 next；在情况 8 中，我们将消除 area 并调整 next 以包含它，因此在两种情况下我们都返回 next。

<!-- page: 338 -->

### 在这两种情况下，我们再次在 __vma_adjust() 中执行繁重的工作，我们将在第 5.1.3 节中对其进行研究。

### 5.1.2 可合并性

一旦确定 VMA 是相邻的，我们通过 can_vma_merge_after() 确定 VMA 是否可以与另一个 VMA 合并，当检查候选 VMA 是否可以合并到 prev 之后时；或者通过 can_vma_merge_before()，当检查候选 VMA 是否可以合并到 next 之前时，如清单 5-34 所示。

```text
1055 /*
1056   * Return true if we can merge this (vm_flags,anon_vma,file,vm_pgoff)
1057   * beyond (at a higher virtual address and file offset than) the vma.
1058   *
1059   * We cannot merge two vmas if they have differently assigned (non-NULL)
1060   * anon_vmas, nor if same anon_vma is assigned but offsets incompatible.
1061   */
1062 static int
1063 can_vma_merge_after(struct vm_area_struct *vma, unsigned long vm_flags,
1064                      struct anon_vma *anon_vma, struct file *file,
1065                      pgoff_t vm_pgoff,
1066                      struct vm_userfaultfd_ctx vm_userfaultfd_ctx,
1067                      struct anon_vma_name *anon_name)
1068 {
1069          if (is_mergeable_vma(vma, file, vm_flags, vm_userfaultfd_ctx,
anon_name) &&
1070              is_mergeable_anon_vma(anon_vma, vma->anon_vma, vma)) {
1071                  pgoff_t vm_pglen;
1072                  vm_pglen = vma_pages(vma);
1073                  if (vma->vm_pgoff + vm_pglen == vm_pgoff)
1074                          return 1;
1075           }
1076          return 0;
1077 }
Listing 5-34: mm/mmap.c: can_vma_merge_after()
```

这将繁重的工作委托给辅助函数 is_mergeable_vma() 和 is_mergeable_anon_vma()，我们将很快对其进行研究。

除了这些检查之外，我们还执行最后一项检查——候选 VMA 的虚拟页偏移量必须等于前一个 VMA（作为 vma 传入）的虚拟页偏移量。

can_vma_merge_before() 类似，但 vm_pgoff 检查更简单，因为我们只需要检查相等性，如清单 5-35 所示。

```text
1029 /*
1030   * Return true if we can merge this (vm_flags,anon_vma,file,vm_pgoff)
1031   * in front of (at a lower virtual address and file offset than) the vma.
```

<!-- page: 339 -->

```text
1032   *
1033   * We cannot merge two vmas if they have differently assigned (non-NULL)
1034   * anon_vmas, nor if same anon_vma is assigned but offsets incompatible.
1035   *
1036   * We don't check here for the merged mmap wrapping around the end of
pagecache
1037   * indices (16TB on ia32) because do_mmap() does not permit mmap's which
1038   * wrap, nor mmaps which cover the final page at index -1UL.
1039   */
1040 static int
1041 can_vma_merge_before(struct vm_area_struct *vma, unsigned long vm_flags,
1042                       struct anon_vma *anon_vma, struct file *file,
1043                       pgoff_t vm_pgoff,
1044                       struct vm_userfaultfd_ctx vm_userfaultfd_ctx,
1045                       struct anon_vma_name *anon_name)
1046 {
1047          if (is_mergeable_vma(vma, file, vm_flags, vm_userfaultfd_ctx,
anon_name) &&
1048              is_mergeable_anon_vma(anon_vma, vma->anon_vma, vma)) {
1049                  if (vma->vm_pgoff == vm_pgoff)
1050                          return 1;
1051           }
1052          return 0;
1053 }
Listing 5-35: mm/mmap.c: can_vma_merge_before()
```

VMA 的可合并性从根本上由谓词函数 is_mergeable_vma() 决定，如清单 5-36 所示。

```text
985  /*
986   * If the vma has a ->close operation then the driver probably needs to
release
987   * per-vma resources, so we don't attempt to merge those.
988   */
989  static inline int is_mergeable_vma(struct vm_area_struct *vma,
990                                  struct file *file, unsigned long vm_flags,
991                                  struct vm_userfaultfd_ctx vm_userfaultfd_ctx,
992                                  struct anon_vma_name *anon_name)
993  {
994           /*
995           * VM_SOFTDIRTY should not prevent from VMA merging, if we
996           * match the flags but dirty bit -- the caller should mark
997           * merged VMA as dirty. If dirty bit won't be excluded from
998           * comparison, we increase pressure on the memory system forcing
999           * the kernel to generate new VMAs when old one could be
1000           * extended instead.
1001            */
1002          if ((vma->vm_flags ^ vm_flags) & ~VM_SOFTDIRTY)
```

<!-- page: 340 -->

```text
1003                  return 0;
1004          if (vma->vm_file != file)
1005                  return 0;
1006          if (vma->vm_ops && vma->vm_ops->close)
1007                  return 0;
1008          if (!is_mergeable_vm_userfaultfd_ctx(vma, vm_userfaultfd_ctx))
1009                  return 0;
1010          if (!anon_vma_name_eq(anon_vma_name(vma), anon_name))
1011                  return 0;
1012          return 1;
1013 }
Listing 5-36: mm/mmap.c: is_mergeable_vma()
```

请注意，此检查基本上是在确定两个 VMA 是否实质上相同。我们在每个 VMA 中维护这种状态，以便我们可以使用尽可能少的空间来描述虚拟内存范围，这就是我们首先合并相同 VMA 的原因。

检查这些标准中的每一项（除了范围之外的 userfaultfd 处理）：

1. vm_flags 必须相等，但 VM_SOFTDIRTY 除外。正如注释所描述的那样，不值得为了将 VM_SOFTDIRTY 作为区分其他方面完全相同的虚拟内存区域（VMA）的依据而增加额外的内存压力。例如，在通过 mmap_region() 或 do_brk_flags() 初始映射内存时，VM_SOFTDIRTY 标志会被无条件设置，因此该标志会被正确维护。

2. vm_file – 如果是文件支持的映射，这些 VMA 必须由同一个文件支持。

3. vm_ops->close – 如果提供了 VMA 操作（即这是一个非匿名映射），存在 close() 处理程序意味着，正如注释所述，实现此功能的驱动程序可能具有独特的每 VMA 状态，因此合并是不安全的。如果指定了此函数，它将在 remove_vma() 中被调用（该函数最终在取消映射或进程内存被拆除时被调用）。

4. anon_vma_name – 当区域服务于特定目的时，匿名 VMA 可以被具体命名，例如栈、堆（在 /proc/$pid/maps 和 /proc/$pid/smaps 中以方括号显示）。自然，如果名称不同，匿名 VMA 之间是不可合并的。

最后，我们有特定的处理逻辑，以确保与每个 VMA 关联的反向映射 struct anon_vma 对象（参见第 7 章）是等价的，通过 is_mergeable_anon_vma() 实现（参见清单 7-19）。这在反向映射部分 7.0.11 中有详细讨论。

### 5.1.3 VMA 调整

__vma_adjust() 函数的参数如表 5-1 所示。

<!-- page: 341 -->

表 5-1: __vma_adjust() 参数

```text
vma               prev       next                         prev                 area
start        prev->vm_start  addr                    prev->vm_start            addr
end         next->vm_end end next->vm_end addr end next->vm_end area->vm_end next->vm_end
pgoff        prev->vm_pgoff  ⋆                      prev->vm_pgoff            ⋆
insert                                           NULL
expand            prev              next                     prev              next
⋆ next->vm_pgoff - (end - addr) >> PAGE_SHIFT
```

### 检查每个参数：

### - vma – 将被调整以成为新合并后的 VMA 的 VMA。

### - start – 新合并映射开始的地址（即合并后 VMA 的 vm_start）。

### - end – 新合并映射的排他上界（即合并后 VMA 的 vm_end）。

### - pgoff – 合并后 VMA 的 vm_pgoff。

### - insert – 要插入的 VMA。在合并逻辑中未使用。

### - expand – 要扩展（向前或向后）以获取新合并 VMA 的 VMA。

__vma_adjust() 函数非常庞大，因此让我们逐段查看它（省略超出范围的 uprobe 和大页处理）。

我们首先确定在不是插入 VMA 的情况下（即合并情况），如何处理跟随 vma 的 VMA。让我们先看看代码，然后尽力拆解它，如清单 5-37 所示。

```text
692  /*
693   * We cannot adjust vm_start, vm_end, vm_pgoff fields of a vma that
694   * is already present in an i_mmap tree without adjusting the tree.
695   * The following helper function should be used when such adjustments
696   * are necessary.  The "insert" vma (if any) is to be inserted
697   * before we drop the necessary locks.
698   */
699  int __vma_adjust(struct vm_area_struct *vma, unsigned long start,
700          unsigned long end, pgoff_t pgoff, struct vm_area_struct *insert,
701          struct vm_area_struct *expand)
702  {
703          struct mm_struct *mm = vma->vm_mm;
704          struct vm_area_struct *next = vma->vm_next, *orig_vma = vma;
705          struct address_space *mapping = NULL;
706          struct rb_root_cached *root = NULL;
707          struct anon_vma *anon_vma = NULL;
```

![Vector illustrations or tables on PDF page 341](../images/page-0341-vector-snapshot.png)

<!-- page: 342 -->

```text
708          struct file *file = vma->vm_file;
709          bool start_changed = false, end_changed = false;
710          long adjust_next = 0;
711          int remove_next = 0;
712
713          if (next && !insert) {
714                  struct vm_area_struct *exporter = NULL, *importer = NULL;
715
716                  if (end >= next->vm_end) {
717                            /*
718                           * vma expands, overlapping all the next, and
719                           * perhaps the one after too (mprotect case 6).
720                           * The only other cases that gets here are
721                           * case 1, case 7 and case 8.
722                              */
723                          if (next == expand) {
724                                     /*
725                                   * The only case where we don't expand "vma"
726                                   * and we expand "next" instead is case 8.
727                                      */
728                                  VM_WARN_ON(end != next->vm_end);
729                                     /*
730                                   * remove_next == 3 means we're
731                                   * removing "vma" and that to do so we
732                                   * swapped "vma" and "next".
733                                      */
734                                  remove_next = 3;
735                                  VM_WARN_ON(file != next->vm_file);
736                                  swap(vma, next);
737                          } else {
738                                  VM_WARN_ON(expand != vma);
739                                     /*
740                                   * case 1, 6, 7, remove_next == 2 is case 6,
741                                   * remove_next == 1 is case 1 or 7.
742                                      */
743                                  remove_next = 1 + (end > next->vm_end);
744                                  VM_WARN_ON(remove_next == 2 &&
745                                             end != next->vm_next->vm_end);
746                                  /* trim end to next, for case 6 first pass */
747                                  end = next->vm_end;
748                            }
749
750                          exporter = next;
751                          importer = vma;
752
753                            /*
```

<!-- page: 343 -->

```text
754                           * If next doesn't have anon_vma, import from vma
after
755                           * next, if the vma overlaps with it.
756                              */
757                          if (remove_next == 2 && !next->anon_vma)
758                                  exporter = next->vm_next;
759
760                  } else if (end > next->vm_start) {
761                            /*
762                           * vma expands, overlapping part of the next:
763                           * mprotect case 5 shifting the boundary up.
764                              */
765                          adjust_next = (end - next->vm_start);
766                          exporter = next;
767                          importer = vma;
768                          VM_WARN_ON(expand != importer);
769                  } else if (end < vma->vm_end) {
770                            /*
771                           * vma shrinks, and !insert tells it's not
772                           * split_vma inserting another: so it must be
773                           * mprotect case 4 shifting the boundary down.
774                              */
775                          adjust_next = -(vma->vm_end - end);
776                          exporter = vma;
777                          importer = next;
778                          VM_WARN_ON(expand != importer);
779                    }
Listing 5-37: mm/mmap.c: __vma_adjust() initialisation
```

在此函数中，我们声明了以下局部变量（令人沮丧的是，`next` 在此处被声明，并且在某些情况下与 `vma_merge()` 中的 `next` 不同；在以下所有描述中，`next` 均指 `__vma_adjust()` 中的 `next`）：

- `next` – 紧随 `vma` 之后的 VMA（重要的是，请注意这并不总是等于在 `vma_merge()` 中声明的下一个 VMA，我们将在下文讨论这一点）。

- `adjust_next` – 我们偏移 `next->vm_start` 的字节数（在情况 4 中减少该值，在情况 5 中增加该值），以及等效地更新 `next->vm_pgoff` 中的页偏移量。仅在情况 4 和 5 中相关。

- `remove_next` 表示以下内容：
  - 0 – 不会发生 VMA 移除（情况 2 - 5）。
  - 1 – `next` 将被移除（情况 1, 7）
  - 2 – `next` 和 `next->vm_next` 将被移除（情况 6）。
  - 3 – `vma` 和 `next` 已交换。原始的 `next` 将被移

### 除（情况 8）。

<!-- page: 344 -->

这相当复杂且令人困惑，事实是 `next` 的定义与 `vma_merge()` 中的 `next` 不同，并且在情况 8 中我们交换了 `vma` 和 `next`，这使情况更加复杂。

在尝试理解这段代码时，不断参考图 5-4 是个好主意，因为代码（以及因此本书）反复引用编号情况。

为了简化生活，让我们看一下图 5-1 的扩展版本，移除始终为 NULL 的 `insert` 参数以及 `pgoff`，并添加 `next`、`adjust_next` 和 `remove_next`（注意在情况 8 中 `vma` 和 `next` 被交换。我们显示交换后的状态）。我们在表 5-2 中对此进行考察。

表 5-2: `__vma_adjust()` 内部变量（相对于 `vma_merge()`）

变量 情况 1 2 3 4 5 6 7 8

```text
vma                 prev       next                           prev                  next ∗
Internal next       next       next->vm_next next               area               area ∗
adjust_next                 0                ∗∗   †                        0
remove_next   1                          0               2              1            3
start          prev->vm_start  addr                      prev->vm_start             addr
end           next->vm_end end next->vm_end  addr end  next->vm_end ‡ area->vm_end next->vm_end
expand              prev              next                      prev               next
exporter      next                NULL        prev area area ††                   area
importer      prev                NULL        next               prev               next
```

请注意，表中对 `next` 的引用是指 `vma_merge()` 中声明的 `next`。

图例：

- ∗– 情况 8 – 表示 `vma`（原始为 `area`）和 `next`（原始为 `next`）参数已被交换。

- ∗∗– 情况 4 – 负值 `addr - prev->vm_end` 表示必须偏移 `next->vm_start` 的字节数以扩展下一个 VMA。`next->vm_pgoff` 也相应更新。

- † – 情况 5 – 正值 `end - area->vm_start` 表示必须偏移 `area->vm_start` 的字节数（即缩小）以容纳扩展后的 `prev` VMA。`next->vm_pgoff` 也相应更新。

- ‡ – 情况 6 – 操作分两次执行 – 第一次将 `end` 设置为 `area->vm_end`，第二次将其设置为 `next->vm_end`。

- †† – 情况 6 – 如果 `area` 没有 `anon_vma` 字段，则 `exporter` 设置为 `next`。

上述代码的目的是在没有发生插入的情况下（合并即为这种情况）且内部 `next` 值不为 NULL 时初始化这些值。

`exporter` 和 `importer` 变量用于处理如清单 5-38 所示的边缘情况。

```text
781                    /*
782                   * Easily overlooked: when mprotect shifts the boundary,
```

![Vector illustrations or tables on PDF page 344](../images/page-0344-vector-snapshot.png)

<!-- page: 345 -->

```text
783                   * make sure the expanding vma has anon_vma set if the
784                   * shrinking vma had, to cover any anon pages imported.
785                     */
786                  if (exporter && exporter->anon_vma && !importer->anon_vma) {
787                          int error;
788
789                          importer->anon_vma = exporter->anon_vma;
790                          error = anon_vma_clone(importer, exporter);
791                          if (error)
792                                  return error;
793                    }
794           }
Listing 5-38: mm/mmap.c: __vma_adjust() importer/exporter
```

这确保了 `struct anon_vma` 对象的状态从合并源（`exporter`）传播到合并目标（`importer`）。有关这些对象及其与反向映射关系的更多信息，请参阅第 7 章。

现在我们已经确定了 VMA 调整的初始状态，是时候执行繁重的工作了，如清单 5-39 所示。

```text
795  again:
...
798          if (file) {
799                  mapping = file->f_mapping;
800                  root = &mapping->i_mmap;
...
806                  i_mmap_lock_write(mapping);
807                  if (insert) {
808                            /*
809                           * Put into interval tree now, so instantiated pages
810                           * are visible to arm/parisc __flush_dcache_page
811                           * throughout; but we cannot insert into address
812                           * space until vma start or end is updated.
813                              */
814                          __vma_link_file(insert);
815                    }
816           }
817
818          anon_vma = vma->anon_vma;
819          if (!anon_vma && adjust_next)
820                  anon_vma = next->anon_vma;
821          if (anon_vma) {
822                  VM_WARN_ON(adjust_next && next->anon_vma &&
823                             anon_vma != next->anon_vma);
824                  anon_vma_lock_write(anon_vma);
825                  anon_vma_interval_tree_pre_update_vma(vma);
826                  if (adjust_next)
```

<!-- page: 346 -->

```text
827                          anon_vma_interval_tree_pre_update_vma(next);
828           }
829
830          if (file) {
831                  flush_dcache_mmap_lock(mapping);
832                  vma_interval_tree_remove(vma, root);
833                  if (adjust_next)
834                          vma_interval_tree_remove(next, root);
835           }
836
837          if (start != vma->vm_start) {
838                  vma->vm_start = start;
839                  start_changed = true;
840           }
841          if (end != vma->vm_end) {
842                  vma->vm_end = end;
843                  end_changed = true;
844           }
845          vma->vm_pgoff = pgoff;
846          if (adjust_next) {
847                  next->vm_start += adjust_next;
848                  next->vm_pgoff += adjust_next >> PAGE_SHIFT;
849           }
850
851          if (file) {
852                  if (adjust_next)
853                          vma_interval_tree_insert(next, root);
854                  vma_interval_tree_insert(vma, root);
855                  flush_dcache_mmap_unlock(mapping);
856           }
Listing 5-39: mm/mmap.c: __vma_adjust() VMA update
```

这以 `again` 标签为前缀，该标签用于在情况 6 中执行多次遍历以合并前一个和后一个 VMA。

### 让我们来看看这里发生了什么：

- 如果 vma 是文件支持的（file-backed），我们将该文件的 struct address_space 页缓存对象放入 mapping，将 VMA 区间树的根放入 root，然后通过 i_mmap_lock_write() 获取其锁（获取 mapping->i_mmap_rwsem 信号量的写锁）。如果这是插入而不是合并，我们会覆盖特定架构的一个角落情况。

- 当 VMA 被调整时，我们必须重建与之关联的区间树，这些树用于作为页簇与 VMA 之间反向映射的一部分，从页簇查找 VMA（有关此主题的深入讨论，请参见第 7 章）。这是必要的，因为这些树以 vm_start 为键，而 vm_start 即将改变。struct anon_vma 对象跟踪匿名映射，并且

<!-- page: 347 -->

因此，在调整之前，我们通过 anon_vma_interval_tree_pre_update_vma() 移除 anon_vma 区间树中的所有条目。还通过 anon_vma_lock_write() 获取 anon_vma 树的写锁（该树用于维护以记录分叉产生的写时复制映射）。如果前一段代码设置了 adjust_next，表明（内部的）下一个 VMA 将被调整，那么我们也对这个 VMA 执行相同的操作。我们还覆盖了一个角落情况：vma 缺少任何目标 anon_vma 对象，但 adjust_next 表明（内部的）下一个 VMA 将被更新并拥有非空的 anon_vma——在这种情况下，我们将 anon_vma 设置为该对象。

- 同样，我们必须对与文件支持的 VMA 关联的 address_space 页缓存对象执行等效操作（注意 MAP_PRIVATE 映射可能同时存在于这两个区间树中）。这是通过 vma_interval_tree_remove()* 执行的。与匿名情况类似，如果 adjust_next 非零，我们对（内部的）下一个 VMA 执行相同的操作。

- 此时，我们继续对 vma 进行更改——如果 vm_start 被更新，我们设置 start_changed；同样，如果 vm_end 被更改，我们设置 end_changed。我们还更新 vm_pgoff。

- 如果 adjust_next 已被设置，我们通过简单地偏移 next->vm_start 和 next->vm_pgoff 来执行此调整。

- 最后，我们将 vma（如果 adjust_next 表明也在调整该 VMA，则还包括 next）重新插入到页缓存 struct address_space 对象的 i_mmap 区间树中。

注意，零散的 *dcache*() 函数用于那些在映射更改时需要手动更新硬件缓存的架构。x86-64 不属于这种情况，因此我们不考虑它，但请注意，这影响了此处做出的一些排序决策。

此过程完成后，我们处理 VMA 的移除或（非合并）插入，如清单 5-40 所示。

```text
858          if (remove_next) {
859                    /*
860                   * vma_merge has merged next into vma, and needs
861                   * us to remove next before dropping the locks.
862                     */
863                  if (remove_next != 3)
864                          __vma_unlink(mm, next, next);
865                    else
866                            /*
867                           * vma is not before next if they've been
868                           * swapped.
869                              *
```

*. 注意，此函数是通过 mm/interval_tree.c 中的 INTERVAL_TREE_DEFINE() 宏生成的。

<!-- page: 348 -->

```text
870                           * pre-swap() next->vm_start was reduced so
871                           * tell validate_mm_rb to ignore pre-swap()
872                           * "next" (which is stored in post-swap()
873                           * "vma").
874                              */
875                          __vma_unlink(mm, next, vma);
876                  if (file)
877                          __remove_shared_vm_struct(next, file, mapping);
878          } else if (insert) {
879                    /*
880                   * split_vma has split insert from vma, and needs
881                   * us to insert it before dropping the locks
882                   * (it may either follow vma or precede it).
883                     */
884                  __insert_vm_struct(mm, insert);
885          } else {
886                  if (start_changed)
887                          vma_gap_update(vma);
888                  if (end_changed) {
889                          if (!next)
890                                  mm->highest_vm_end = vm_end_gap(vma);
891                          else if (!adjust_next)
892                                  vma_gap_update(next);
893                    }
894           }
895
896          if (anon_vma) {
897                  anon_vma_interval_tree_post_update_vma(vma);
898                  if (adjust_next)
899                          anon_vma_interval_tree_post_update_vma(next);
900                  anon_vma_unlock_write(anon_vma);
901           }
902
903          if (file) {
904                  i_mmap_unlock_write(mapping);
...
909           }
Listing 5-40: mm/mmap.c: __vma_adjust() VMA removal/insertion
```

### 我们使用 __vma_unlink() 来执行下一个 VMA* 的实际移除操作，如清单 5-41 所示。

```text
682  static __always_inline void __vma_unlink(struct mm_struct *mm,
683                                                  struct vm_area_struct *vma,
```

*. 请注意，针对 remove_next 等于 3 的特殊情况处理（即交换了 vma 和 next 参数后的情况 8）会改变传递给 ignore 参数的值，而这仅在指定了 CONFIG_DEBUG_VM_RB 时才相关。

<!-- page: 349 -->

```text
684                                                  struct vm_area_struct *ignore)
685  {
686          vma_rb_erase_ignore(vma, &mm->mm_rb, ignore);
687          __vma_unlink_list(mm, vma);
688          /* Kill the cache */
689          vmacache_invalidate(mm);
690  }
Listing 5-41: mm/mmap.c: __vma_unlink()
```

vma_rb_erase_ignore() 调用最终通过 __vma_rb_erase() 执行从 VMA 红黑树中的移除操作。vmacache_invalidate() 使当前的 VMA 缓存失效，而 __vma_unlink_list() 则从链表中移除该 VMA，如清单 5-42 所示。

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
Listing 5-42: mm/util.c: __vma_unlink_list()
```

这正确处理了 vm_next 或 vm_prev 为 NULL 的情况。如果该 VMA 是文件映射的，则通过 __remove_shared_vm_struct() 将其从区间树中移除，如清单 7-82 所示。

```text
104  /*
105   * Requires inode->i_mapping->i_mmap_rwsem
106   */
107  static void __remove_shared_vm_struct(struct vm_area_struct *vma,
108                  struct file *file, struct address_space *mapping)
109  {
110          if (vma->vm_flags & VM_SHARED)
111                  mapping_unmap_writable(mapping);
112
113          flush_dcache_mmap_lock(mapping);
114          vma_interval_tree_remove(vma, &mapping->i_mmap);
115          flush_dcache_mmap_unlock(mapping);
116  }
Listing 5-43: mm/mmap.c: __remove_shared_vm_struct()
```

<!-- page: 350 -->

*dcache*() 操作用于那些在映射时需要手动进行数据缓存维护的架构，但对于 x86-64 等架构，这是一个空操作（no-op）。调用 mapping_unmap_writable() 是为了跟踪页缓存对象的可写映射（基于这样的假设：任何共享映射都可能随时被写入*）。

```text
The actual removal from the struct address_space->i_mmap interval tree is
performed by vma_interval_tree_remove().
```

如果操作是插入而不是合并，则改为调用 __insert_vm_struct()。我们将在第 5.1.4 节中作为关于拆分 VMA 讨论的一部分来考察这个函数。

如果我们既不删除也不插入 VMA，我们会执行一些记账操作 – vma_gap_update() 更新红黑树内部使用的状态，以跟踪 VMA 与最近子树 VMA 之间的间隙，使用通用的增强型红黑树内核代码，并根据需要更新 struct mm_struct->highest_vm_end 字段。

最后，如果我们更新了一个 struct anon_vma 对象，我们在通过 anon_vma_unlock_write() 解锁 anon_vma 之前，通过 anon_vma_interval_tree_post_update_vma() 重新建立 vma 和 next（如果 adjust_next 非零）的区间树链接。

最后，如果 vma 是文件支持的，我们需要通过 i_mmap_unlock_write() 解锁页缓存对象的区间树。

在此处执行的任何移除操作完成后，在最终调用 validate_mm() 以确保 struct mm_struct 对象处于有效状态之前，我们必须处理一些最终的清理任务，如清单 5-44 所示。

```text
911          if (remove_next) {
...
916                  if (next->anon_vma)
917                          anon_vma_merge(vma, next);
918                    mm->map_count--;
919                  mpol_put(vma_policy(next));
920                  vm_area_free(next);
921                    /*
922                   * In mprotect's case 6 (see comments on vma_merge),
923                   * we must remove another next too. It would clutter
924                   * up the code too much to do both in one go.
925                     */
926                  if (remove_next != 3) {
927                            /*
928                           * If "next" was removed and vma->vm_end was
929                           * expanded (up) over it, in turn
930                           * "next->vm_prev->vm_end" changed and the
931                           * "vma->vm_next" gap must be updated.
```

*. 此功能主要用作那些需要此功能的架构的缓存维护的一部分，但也用于通过 memfd_create() 创建的 memfd 对象的写密封（write sealing）。

<!-- page: 351 -->

```text
932                              */
933                          next = vma->vm_next;
934                  } else {
935                            /*
936                           * For the scope of the comment "next" and
937                           * "vma" considered pre-swap(): if "vma" was
938                           * removed, next->vm_start was expanded (down)
939                           * over it and the "next" gap must be updated.
940                           * Because of the swap() the post-swap() "vma"
941                           * actually points to pre-swap() "next"
942                           * (post-swap() "next" as opposed is now a
943                           * dangling pointer).
944                              */
945                          next = vma;
946                    }
947                  if (remove_next == 2) {
948                          remove_next = 1;
949                          end = next->vm_end;
950                          goto again;
951                    }
952                  else if (next)
953                          vma_gap_update(next);
954                  else {
955                            /*
956                           * If remove_next == 2 we obviously can't
957                           * reach this path.
958                              *
959                           * If remove_next == 3 we can't reach this
960                           * path because pre-swap() next is always not
961                           * NULL. pre-swap() "next" is not being
962                           * removed and its next->vm_end is not altered
963                           * (and furthermore "end" already matches
964                           * next->vm_end in remove_next == 3).
965                              *
966                           * We reach this only in the remove_next == 1
967                           * case if the "next" vma that was removed was
968                           * the highest vma of the mm. However in such
969                           * case next->vm_end == "end" and the extended
970                           * "vma" has vma->vm_end == next->vm_end so
971                           * mm->highest_vm_end doesn't need any update
972                           * in remove_next == 1 case.
973                              */
974                          VM_WARN_ON(mm->highest_vm_end != vm_end_gap(vma));
975                    }
976           }
...
980          validate_mm(mm);
```

<!-- page: 352 -->

```text
981
982          return 0;
983  }
Listing 5-44: mm/mmap.c: __vma_adjust() VMA post-removal housekeeping and VMA
validation
```

我们首先通过 anon_vma_merge() 将（现已解除链接的）下一个 VMA 的 struct anon_vma 对象与当前对象合并。有关此操作以及反向映射整体的深入探讨，请参阅第 7 章。

struct mm_struct->map_count 字段会递减，以反映已移除的 VMA（虚拟内存区域），NUMA VMA 策略的引用计数会通过（有关此内容的更多信息，请参阅 NUMA 章节）递减，并且 VMA 实际上会通过 vm_area_free() 释放，如清单 5-45 所示。

```text
484  void vm_area_free(struct vm_area_struct *vma)
485  {
486          free_anon_vma_name(vma);
487          kmem_cache_free(vm_area_cachep, vma);
488  }
Listing 5-45: kernel/fork.c: vm_area_free()
```

这通过 free_anon_vma_name() 释放任何存在的匿名 VMA 名称，然后简单地调用 slab 缓存释放函数 kmem_cache_free() 来释放 VMA 对象本身。

接下来，为了涵盖情况 8（其中 remove_next 为 3），需要进行某种“舞蹈”操作——在这种情况下，我们希望确保正确更新内部 VMA 子树的间隙值，我们随后会根据所有情况相应地执行此操作。

在情况 6 中，由 remove_next 等于 2 表示，我们必须循环回到 again 标签并再次执行，递减 remove_next 以指示我们正在循环。

回顾图 5-2（在下面的关键部分中具体讨论），我们最初在第一次遍历时将 end 设置为 area->vm_end，因为内部变量 next 实际上在 vma_merge() 中被设置为 area。在这里，在刚刚移除 area VMA 之后，end 被重置为 next->vm_end，然后我们在下一次迭代中将新合并的 prev 和 area VMA 与 next 合并，我们在图 5-5 中对此进行了检查。

![Vector illustrations or tables on PDF page 352](../images/page-0352-vector-snapshot.png)

<!-- page: 353 -->

```text
prev
area                           next
```

Iteration 2

```text
next
```

Figure 5-5: Case 6 iterations

在更新 VMA 间隙（一个之前讨论过的内部实现细节）之后，我们还会在内部 next 变量未指定的情况下执行额外的检查，以确保如果我们到达进程地址空间中的最后一个 VMA，mm_struct->highest_vm_end 字段被正确设置。

最后，如果且仅当定义了 CONFIG_DEBUG_VM_RB 时，我们通过 validate_mm() 执行一些完整性检查。

需要注意的是，在上述过程中，我们实际上并没有调整 VMA 在红黑树中的位置（当然，除了我们移除或插入 VMA 的情况）。这是因为任何此类边界的变化，其性质上不会改变顺序，只会改变 VMA 之间的间隙，而我们会对此进行计算。

### 5.1.4 VMA 拆分

我们现在已经研究了 VMA 是如何合并在一起的，然而我们也必须研究 VMA 的一部分被移除从而导致 VMA 拆分的情况。

省略超出范围的 userfaultfd，它从以下位置调用：

- mbind_range() – 当通过 mbind() 更改地址范围上的 NUMA 策略时，根据被调整的范围，这也可能导致 VMA 拆分以及合并。

- mlock_fixup() – 当锁定内存范围时，同样，根据被锁定/解锁的范围，我们可能会拆分以及合并。

- mprotect_fixup() – 当在地址范围上调用 mprotect() 时，类似地，我们可能需要合并或拆分 VMA 以考虑保护级别的变化。

- madvise_update_vma() – 当在地址范围上执行 madvise() 以调整该范围的属性时，这可能导致 VMA 拆分。注意，在这种情况下我们调用内部 __split_vma() 函数。

- __do_munmap() – 当解除映射内存范围时，这可能导致 VMA 内部出现“空洞”，从而需要拆分它。这使用内部 __split_vma() 函数。

![Vector illustrations or tables on PDF page 353](../images/page-0353-vector-snapshot.png)

<!-- page: 354 -->

实现此操作的一种方法是通过包装函数 split_vma()，上述前 3 种情况如清单 5-46 所示调用它。

```text
2736 /*
2737   * Split a vma into two pieces at address 'addr', a new vma is allocated
2738   * either for the first part or the tail.
2739   */
2740 int split_vma(struct mm_struct *mm, struct vm_area_struct *vma,
2741                unsigned long addr, int new_below)
2742 {
2743          if (mm->map_count >= sysctl_max_map_count)
2744                  return -ENOMEM;
2745
2746          return __split_vma(mm, vma, addr, new_below);
2747 }
Listing 5-46: mm/mmap.c: split_vma()
```

虽然繁重的工作被推迟到 __split_vma()，但这有用地添加了对 vm.max_map_count 可调参数的检查，以确保拆分不会超过此限制。

### 检查如清单 5-47 所示的 __split_vma()。

```text
2672 /*
2673   * __split_vma() bypasses sysctl_max_map_count checking.  We use this where it
2674   * has already been checked or doesn't make sense to fail.
2675   */
2676 int __split_vma(struct mm_struct *mm, struct vm_area_struct *vma,
2677                  unsigned long addr, int new_below)
2678 {
2679          struct vm_area_struct *new;
2680          int err;
2681
2682          if (vma->vm_ops && vma->vm_ops->may_split) {
2683                  err = vma->vm_ops->may_split(vma, addr);
2684                  if (err)
2685                          return err;
2686           }
2687
2688          new = vm_area_dup(vma);
2689          if (!new)
2690                  return -ENOMEM;
2691
2692          if (new_below)
2693                  new->vm_end = addr;
2694          else {
2695                  new->vm_start = addr;
2696                  new->vm_pgoff += ((addr - vma->vm_start) >> PAGE_SHIFT);
2697           }
```

<!-- page: 355 -->

```text
2698
2699          err = vma_dup_policy(vma, new);
2700          if (err)
2701                  goto out_free_vma;
2702
2703          err = anon_vma_clone(new, vma);
2704          if (err)
2705                  goto out_free_mpol;
2706
2707          if (new->vm_file)
2708                  get_file(new->vm_file);
2709
2710          if (new->vm_ops && new->vm_ops->open)
2711                  new->vm_ops->open(new);
2712
2713          if (new_below)
2714                  err = vma_adjust(vma, addr, vma->vm_end, vma->vm_pgoff +
2715                          ((addr - new->vm_start) >> PAGE_SHIFT), new);
2716           else
2717                  err = vma_adjust(vma, vma->vm_start, addr, vma->vm_pgoff, new)
;
2718
2719          /* Success. */
2720          if (!err)
2721                  return 0;
2722
2723          /* Clean everything up if vma_adjust failed. */
2724          if (new->vm_ops && new->vm_ops->close)
2725                  new->vm_ops->close(new);
2726          if (new->vm_file)
2727                  fput(new->vm_file);
2728          unlink_anon_vmas(new);
2729   out_free_mpol:
2730          mpol_put(vma_policy(new));
2731   out_free_vma:
2732          vm_area_free(new);
2733          return err;
2734 }
Listing 5-47: mm/mmap.c: __split_vma()
```

这首先检查 struct vm_area_struct (VMA) 的 struct vm_operations_struct vm_ops 字段是否定义了 may_split() 谓词，对于非匿名映射，可能会出现这种情况。这给了文件系统确定是否允许拆分的机会。

接下来我们复制 VMA，这将形成由拆分引起的 VMA 的拆分副本，在 vm_area_dup() 中，如清单 5-48 所示。

```text
465  struct vm_area_struct *vm_area_dup(struct vm_area_struct *orig)
```

<!-- page: 356 -->

```text
466  {
467          struct vm_area_struct *new = kmem_cache_alloc(vm_area_cachep,
GFP_KERNEL);
468
469          if (new) {
470                  ASSERT_EXCLUSIVE_WRITER(orig->vm_flags);
471                  ASSERT_EXCLUSIVE_WRITER(orig->vm_file);
472                    /*
473                   * orig->shared.rb may be modified concurrently, but the clone
474                   * will be reinitialized.
475                     */
476                  *new = data_race(*orig);
477                  INIT_LIST_HEAD(&new->anon_vma_chain);
478                  new->vm_next = new->vm_prev = NULL;
479                  dup_anon_vma_name(orig, new);
480           }
481          return new;
482  }
Listing 5-48: kernel/fork.c: vm_area_dup()
```

这主要通过赋值来复制现有的 VMA，但也会重置 anon_vma_chain 字段（需要将其重新添加到此结构中），并清除 vm_prev 和 vm_next，以便稍后重新插入到正确的位置。任何匿名 VMA 名称也会通过 dup_anon_vma_name() 进行复制。

### 请注意，vm_rb 节点条目并未被修改，当我们把这个 VMA 链接到树中时，它会正确设置。

### new_below 参数决定了新复制的 VMA 是从 addr 开始还是结束于 addr，如图 5-6 所示。

```text
vma->vm_start                       addr                        vma->vm_end
!new_below
new
```

Post-split vma

```text
new_below
new
```

Post-split vma

Figure 5-6: Split VMA cases

我们相应地更新新 VMA 的 vm_start/vm_end 和 vm_pgoff 字段。我们通过 vma_dup_policy() 复制 VMA 策略（详见 NUMA 章节），通过 anon_vma_clone() 复制 struct anon_vma 对象（关于反向映射中这些对象的详细信息，请参见第 7 章），如果 VMA 是文件支持的，则增加与之关联的 struct file 对象的引用计数，并且如果指定了 struct vm_operations_struct vm_ops->open() 回调，则调用该回调（即希望收到此通知的非匿名映射）。

![Vector illustrations or tables on PDF page 356](../images/page-0356-vector-snapshot.png)

<!-- page: 357 -->

完成这些清理工作后，我们准备好执行实际的拆分。这是通过 vma_adjust() 完成的，如清单 5-49 所示。

```text
2581 static inline int vma_adjust(struct vm_area_struct *vma, unsigned long start,
2582          unsigned long end, pgoff_t pgoff, struct vm_area_struct *insert)
2583 {
2584          return __vma_adjust(vma, start, end, pgoff, insert, NULL);
2585 }
Listing 5-49: include/linux/mm.h: vma_adjust()
```

最终，它调用了上文 5.1.3 节中描述的 __vma_adjust()，只是指定了 insert 参数，并根据 new_below 设置 start 和 end。

__vma_adjust() 的 insert 版本在调整现有 VMA 的边界后，调用 __insert_vm_struct() 来执行新 VMA 的插入，如清单 5-50 所示。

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
Listing 5-50: mm/mmap.c: __insert_vm_struct()
```

这使用 find_vma_links() 找到我们要插入的 VMA 之前的 VMA，以及红黑树中父节点的 rb_parent 和新节点将驻留的位置 rb_link。我们使用这些在 __vma_link() 中执行链接，并增加 struct mm_struct->mmap_count 字段，以指示已添加了一个新的 VMA。

### 检查清单 5-51 中显示的 __vma_link()。

```text
636  static void
637  __vma_link(struct mm_struct *mm, struct vm_area_struct *vma,
638          struct vm_area_struct *prev, struct rb_node **rb_link,
639          struct rb_node *rb_parent)
640  {
641          __vma_link_list(mm, vma, prev);
```

<!-- page: 358 -->

```text
642          __vma_link_rb(mm, vma, rb_link, rb_parent);
643  }
Listing 5-51: mm/mmap.c: __vma_link()
```

这通过 __vma_link_list() 将新 VMA 链接到链表中，并通过 __vma_link_rb() 链接到红黑树中。

最后，__split_vma() 在拆分失败的情况下执行清理。总体而言，拆分比合并简单得多——每次拆分的实例都是相同的，唯一的变量因素是我们是将新复制的拆分 VMA 放置在指定地址之上还是之下。

<!-- page: 359 -->

[原文提取异常，第359页]
