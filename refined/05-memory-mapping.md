<!-- page: 286 -->

<!-- src: P0286-01..P0286-02; chapter number and heading combined -->
# 第 5 章 内存映射

<!-- src: P0286-03 -->
正如第 3 章“虚拟内存”所探讨的，现代操作系统的一项关键能力，是按其意愿并以其期望的属性映射虚拟内存。这样做称为内存映射，本章将详细探讨这一主题。

<!-- src: P0286-04 -->
先来看图 5-1 所示的进程内存布局。

<!-- page: 287 -->

<!-- src: P0287-01; figure labels and layout preserved in snapshot -->
图 5-1 中，从低虚拟地址到高虚拟地址依次为 `.text`、`.rodata`、`.data`、`.bss`、堆与栈；图中还标出了程序断点（Program break）及虚拟地址方向。

![PDF 第 287 页图 5-1 原页快照](../images/page-0287-vector-snapshot.png)

<!-- src: P0287-02 -->
**图 5-1：内存中简化的 ELF 映像布局**

<!-- src: P0287-03 -->
这样的进程分配内存主要有两种方式：`brk()` 系统调用和 `mmap()` 系统调用。

<!-- src: P0287-04 -->
进程代码存储在 `.text` 段中，只读静态数据存储在 `.rodata` 段中，已初始化的静态数据存储在 `.data` 段中，未初始化的数据则存储在 `.bss` 段中。

<!-- src: P0287-05 -->
任何并非微不足道的程序都需要动态分配内存，而这种内存有两种形式：其一是自动扩展的栈，在大多数体系结构（包括 x86-64）上，这片内存区域向下增长。栈通过缺页异常自动扩展和收缩（见 6.10 节），程序作者无须显式执行任何操作*。

<!-- src: P0287-06 -->
不过，如果所需内存对栈而言过大，或者其生存期超过当前正在运行的函数的生存期，就必须从堆中分配。

<!-- src: P0287-07 -->
程序员熟悉的从堆分配内存的两个主要函数是 `malloc()` 和 `mmap()`，而前者通常更为人熟知。

<!-- src: P0287-08 -->
### 5.0.1 程序断点

<!-- src: P0287-09 -->
扩展进程所用动态内存的经典方式，是提高程序断点。它从 `.bss` 段的上界开始（并初始化为该上界），表示进程内存中称为堆的部分。

<!-- src: P0287-10 -->
`malloc()` 分配器响应用户态的分配请求，扩展和收缩这片区域。它通常用于较小的分配；较大的分配则交由 `mmap()` 处理。

<!-- src: P0287-11; footnote * -->
*不过，运行时也可以通过变长数组（Variable Length Arrays，VLA）或 `alloca()` 之类的函数操作栈。

<!-- page: 288 -->

<!-- src: P0288-01 -->
程序断点通常通过标准 C 库函数 `sbrk()` 操作：它按照指定的偏移量增加或减少程序断点；调用 `sbrk(0)` 可以取得当前程序断点。另一个用途较小的版本是 `brk()` 函数，它把程序断点设置为某个指定地址。

<!-- src: P0288-02 -->
这两个函数的底层都是 `brk()` 系统调用。该系统调用调整程序断点，并调整 VMA，以便把新的堆区域标记为有效。清单 5-1 展示了这一调用。

<!-- src: P0288-03; Listing 5-1 code begins; exact source code -->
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

<!-- src: P0289-01; Listing 5-1 continuation; exact source code -->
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

<!-- src: P0290-01; Listing 5-1 final line; exact source code -->
```text
248  }
```

<!-- src: P0290-02 -->
清单 5-1：`mm/mmap.c` 中的系统调用 `brk()`。

<!-- src: P0290-03 -->
我们在系统调用期间获取 `struct mm_struct->mmap_lock` 信号量的写锁，因为这期间可能会操作 VMA。

<!-- src: P0290-04 -->
随后执行一系列合理性检查：确保请求的程序断点不低于堆的起点（`mm->start_brk`），并通过 `check_data_rlimit()` 确保不超过 `RLIMIT_DATA` 资源限制。

<!-- src: P0290-05 -->
我们将现有程序断点和候选程序断点按页对齐，然后检查一种简单情况：断点按页对齐后仍保持原值。完成这些初步检查后，便可以执行实际操作：

<!-- src: P0290-06 -->
- 如果调用者试图降低程序断点，操作总会成功，并通过 `__do_munmap()` 使用与 `munmap()` 共用的代码路径。执行过程中，`mmap_lock` 的写锁可能降级为读锁。

<!-- src: P0290-07 -->
- 否则，调用关键的 VMA 函数 `find_vma()`，查找位于该地址之后或包含该地址的第一个 VMA（如果存在）。再通过 `vm_start_gap()` 检查当前区域与后续 VMA 之间是否至少留有一页的间隔；如果下一个 VMA 向下增长，该函数还会考虑栈保护间隙的需要。不满足间隔条件就中止操作。

<!-- src: P0290-08 -->
- 最后，调用 `do_brk_flags()` 实际调整程序断点；下文将详细考察该函数。

<!-- src: P0290-09 -->
程序断点调整成功后，我们会执行一些清理工作；如果程序断点被提高，还会通过 `mm_populate()` 对该内存范围进行“填充”（即触发缺页以建立映射），但以 `MCL_FUTURE` 标志调用过 `mlockall()` 时除外；该标志表示今后的所有内存都应被 `mlock`，因此必须允许这些内存在使用时触发缺页。

<!-- src: P0290-10 -->
提高程序断点时承担主要工作的核心函数是 `do_brk_flags()`，如清单 5-2 所示。

<!-- src: P0290-11; Listing 5-2 code begins; exact source code -->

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

<!-- src: P0291-01; Listing 5-2 continuation; exact source code -->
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

<!-- src: P0292-01; Listing 5-2 final lines; exact source code -->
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
```

<!-- src: P0292-02 -->
清单 5-2：`mm/mmap.c` 中的 `do_brk_flags()`。

<!-- src: P0292-03 -->
为避免重复，我们会考察这里的逻辑，但不会过于深入，因为其方法与 `mmap()` 大体相同；底层细节将在 5.0.2 节考察。

<!-- src: P0292-04 -->
首先进行检查：如果设置了 `flags` 参数，唯一有效的 VMA 标志是 `VM_EXEC`。在通常的 `brk()` 系统调用路径上，这个值为 0，因此可以不再考虑它。

<!-- src: P0292-05 -->
随后将 `flags` 设为以下标志的组合：`struct mm_struct->def_flags` 指定的默认标志；`VM_ACCOUNT`，表示这部分内存应计入该进程用户态部分的内存使用量；以及 `VM_DATA_DEFAULT_FLAGS`，指定所有数据页默认设置的标志。

<!-- src: P0292-06 -->
在 x86-64 上，后者是 `VM_DATA_FLAGS_TSK_EXEC` 的别名，它设置 `VM_READ`、`VM_WRITE`、`VM_MAYREAD`、`VM_MAYWRITE`、`VM_MAYEXEC`。如果用户指定一个可执行堆，也可以设置 `VM_EXEC`，不过这并不常见！

<!-- src: P0292-07 -->
接下来执行以下步骤：

<!-- src: P0292-08 -->
1. 调用 `get_unmapped_area()`（见 5.0.5 节）确认拟用于提高程序断点的内存有效，并指定 `MAP_FIXED`，表示只有指定地址可以接受。注意，在 x86-64 上，尽管函数名如此，它只检查增加的大小是否超过允许的最大值，不执行其他检查，所以该地址实际上可能已被映射（不过，执行 `brk()` 系统调用时不会出现这种情况，因为我们已经确认该范围为空）。

<!-- src: P0292-09; source extractor misclassified ordinary list item as code -->
2. 如果调用 `mlockall()` 时设置了 `MCL_FUTURE`，则通过 `mlock_future_check()` 检查是否超过 `RLIMIT_MEMLOCK` 限制。

<!-- src: P0292-10 -->
3. 通过 `munmap_vma_range()` 解除该范围内所有现有映射。对于 `brk()` 系统调用，这不会产生效果，因为我们已在持锁情况下确认不存在此类映射。不过，`vm_brk_flags()` 也会调用 `do_brk_flags()`，却不作这样的保证，因此这项检查对该调用者更为重要。

<!-- src: P0292-11 -->
4. 通过 `may_expand_vm()` 检查，在地址空间限制 `RLIMIT_AS` 和数据限制 `RLIMIT_DATA` 下，是否允许扩展虚拟内存空间。

<!-- src: P0292-12 -->
5. 检查是否超过由 `vm.max_map_count` 可调参数设定的映射总数上限。

<!-- page: 293 -->

<!-- src: P0293-01 -->
6. 通过 `security_vm_enough_memory_mm()` 检查内存是否充足，以及内存使用量是否违反系统中的任何安全规则。

<!-- src: P0293-02 -->
7. 尝试通过 `vma_merge()` 直接扩展前一个或后一个 VMA，使其涵盖新区间。

<!-- src: P0293-03 -->
8. 如果无法合并，则通过 `vm_area_alloc()` 分配新的 VMA，以 `vma_set_anonymous()` 将其标记为匿名，设置核心标志，并通过 `vma_link()` 将其链接到周围的 VMA。

<!-- src: P0293-04 -->
无论是否合并，都会更新内存映射统计信息，并设置该 VMA 的 `VM_SOFTDIRTY` 标志。

<!-- src: P0293-05 -->
注意，下面还会更详细地考察其中一些被调用的函数，因为这里大量借用了更一般的 `mmap()` 功能。

<!-- src: P0293-06 -->
必须注意，`brk()` 和 `sbrk()` 都不是用户应当直接使用的函数；它们只应由 `malloc()` 和 `free()` 的用户态分配器实现使用。

<!-- src: P0293-07 -->
事实上，如果你自行使用这些函数，很可能干扰用户态分配器的工作；当然，也不能指望分配器不移动程序断点。

<!-- src: P0293-08 -->
绝大多数情况下，用户根本无须关心任何内核内存接口。不过，有时需要将文件映射到内存中，或者需要更细粒度地控制映射，这时就要用到 `mmap()`：

<!-- src: P0293-09 -->
### 5.0.2 `mmap()`

<!-- src: P0293-10 -->
`mmap()` 可以说是用户态与内核之间用于映射内存的关键接口，因此值得详尽考察。先从清单 5.0.2 所示的用户态接口本身开始。

<!-- src: P0293-11; exact source declaration -->
```text
void *mmap(void *addr, size_t length, int prot, int flags,
int fd, off_t offset);
```

<!-- src: P0293-12 -->
该函数按照这些参数的定义将内存映射到虚拟地址空间，返回映射区域按页对齐的虚拟地址；失败时则返回 `MAP_FAILED`（即 `(void *)-1`），并将 `errno` 设置为所发生的错误。

<!-- src: P0293-13 -->
逐个来看这些参数：

<!-- src: P0293-14; list item continues on next physical page -->
- `addr`：如果返回地址并不重要，则设为 `NULL`（这是调用此函数的典型方式）；否则设为映射应当开始的虚拟地址。如果设置 `MAP_FIXED` 标志，就必须在此地址映射（无法在此映射时，函数会返回错误）。否则，这只是一个提示地址：内核会尽力满足，但未必能够做到。

<!-- page: 294 -->

<!-- src: P0294-01; continuation of P0293-14 -->
内核建立的所有内存映射都会按页对齐，因此，指定的提示地址如果未按页对齐，内核会将其按页对齐。如果指定了 `MAP_FIXED` 而地址未按页对齐，就会发生错误。

<!-- src: P0294-02 -->
- `length`：要映射的内存大小，以字节为单位。映射的实际大小会按页对齐，因此该值会向上取整到最接近的基本页边界。

<!-- src: P0294-03 -->
- `prot`：决定内存预期如何被访问，并映射为 VMA 标志。`PROT_NONE`（作为单独的值而非一个可组合的标志设置）表示完全不能访问这片内存*。`PROT_READ`、`PROT_WRITE` 和 `PROT_EXEC` 可以组合使用，分别表示内存是否可读、可写或可执行。`calc_vm_prot_bits()` 分别将三者转换为 `VM_READ`、`VM_WRITE` 和 `VM_EXEC`。

<!-- src: P0294-04 -->
- `flags`：决定分配的特征；下文将考察这些标志。

<!-- src: P0294-05 -->
- `fd`：如果是匿名映射，应设为 `-1`。否则，它指定待映射文件的文件描述符。完成映射后，可以安全地关闭该文件描述符。

<!-- src: P0294-06 -->
- `offset`：仅在映射文件时有意义，决定映射从文件中的哪个偏移开始，以字节为单位。它必须按页对齐，否则会返回 `-EINVAL` 错误。建立映射时，该偏移可以超出文件当时的大小，因为未来文件大小可能改变，使映射变为有效。但如果访问该文件时偏移仍无效，就会发生缺页异常。

<!-- src: P0294-07 -->
### 5.0.3 `mmap` 映射标志

<!-- src: P0294-08 -->
改变映射行为的标志通过 `flags` 字段传入（各标志可按位组合）。

<!-- src: P0294-09 -->
这些标志要么在内核中被直接引用，要么通过 `calc_vm_flag_bits()` 直接转换为 VMA 标志（适用于 `MAP_GROWSDOWN`、`MAP_LOCKED` 和 `MAP_SYNC`）。注意，`_calc_vm_trans()` 只是用于判定标志是否设置的一种优化方式。清单 5-3 展示了转换函数。

<!-- src: P0294-10; Listing 5-3 code begins; exact source code -->
```text
146  /*
147   * Combine the mmap "flags" argument into "vm_flags" used internally.
148   */
149  static inline unsigned long
150  calc_vm_flag_bits(unsigned long flags)
151  {
```

<!-- src: P0294-11; footnote * -->
*虽然 `PROT_NONE` 看起来可能有些无用，但它可以用来预留随后以 `MAP_FIXED` 覆盖的虚拟内存范围（详见下文），也可以在用户态实现保护页：一旦访问这类内存，就会产生缺页异常。把它们放在有效内存范围的末端，可以防止缓冲区溢出访问或其他越界内存访问，从而减轻漏洞利用或程序错误的影响。

<!-- page: 295 -->

<!-- src: P0295-01; Listing 5-3 final lines; exact source code -->
```text
152          return _calc_vm_trans(flags, MAP_GROWSDOWN,  VM_GROWSDOWN ) |
153                 _calc_vm_trans(flags, MAP_LOCKED,     VM_LOCKED    ) |
154                 _calc_vm_trans(flags, MAP_SYNC,       VM_SYNC      ) |
155                 arch_calc_vm_flag_bits(flags);
156  }
```

<!-- src: P0295-02 -->
清单 5-3：`include/linux/mman.h` 中的 `calc_vm_flag_bits()`。

<!-- src: P0295-03 -->
下面逐一考察可以通过 `flags` 字段传入的标志：

<!-- src: P0295-04 -->
- `MAP_PRIVATE`：与 `MAP_SHARED` 互斥，表示应取得写时复制（Copy On Write，COW）映射。它既可用于匿名映射，也可用于文件后备映射。它通常与 `MAP_ANONYMOUS` 组合，表示需要一块非共享的匿名映射。不过，它也可以用于文件后备映射；此时它具有非常特定的语义：成为底层页缓存条目的只读写时复制映射。如果向该映射写入，就会触发写时复制，此后映射表现得仿佛是一块匿名映射，只是其初始内容来自映射的文件。不过，如果随后文件中的页被截断（文件删除、覆盖或缩小时都可能发生），匿名页会被释放，映射重新变为页缓存的写时复制映射；如果被访问页对应的文件数据不存在，就会触发 `SIGBUS`。关于这一机制的更多细节见 6.6 节。

<!-- src: P0295-05 -->
- `MAP_SHARED`：表示可能有不止一个进程映射相同的底层物理内存。它既可用于匿名映射，也可用于文件后备映射；对于后者，映射同一文件的各进程也会映射相同的页缓存页。共享匿名内存可用于在派生出的进程之间共享内存，因为它使映射不会采用写时复制语义。在幕后，这片内存实际上被映射为 `/dev/zero` 的一个已删除副本，实际上驻留在 tmpfs 中（由 `shmem_zero_setup()` 建立）；但从实际使用的角度看，它仍是匿名映射。

<!-- src: P0295-06 -->
- `MAP_SHARED_VALIDATE`：出于兼容旧行为的原因，`MAP_SHARED` 标志不会确认 `flags` 参数是否只包含有效标志。如果需要这项检查，就应使用 `MAP_SHARED_VALIDATE`。

<!-- src: P0295-07 -->
- `MAP_ANON`／`MAP_ANONYMOUS`：表示底层映射只应由 RAM 提供后备，并且在发生缺页并建立映射时，应分配物理内存作为其后备。

<!-- src: P0295-08; continues on next physical page -->
- `MAP_POPULATE`：利用内核的 GUP 功能（见 8.1.2 节）立即为映射的内存触发缺页并建立映射。这会调用 `mm_populate()`，继而调用 `__mm_populate()`。注意，这种预先建立映射只是尽力而为；如果过程中发生错误，错误会被忽略，

<!-- page: 296 -->

<!-- src: P0296-01; continuation of P0295-08 -->
因此，即使以这种方式映射了内存，以后仍可能发生缺页异常。

<!-- src: P0296-02 -->
- `MAP_FIXED`：表示 `addr` 参数是硬性要求，而不是提示。指定地址必须适合在该体系结构上建立虚拟映射，通常意味着它必须按页对齐；否则会发生错误。务必注意，这个标志会使 `mmap()` 解除指定地址上已有的任何映射，因此使用它相当危险；在典型用法中，只应用它覆盖一个已存在的映射（例如 `PROT_NONE` 映射），以免意外覆盖其他映射。

<!-- src: P0296-03 -->
- `MAP_FIXED_NOREPLACE`：与 `MAP_FIXED` 等价，但避免危险的解除原映射（即替换）行为；如果映射会导致替换，就返回错误。

<!-- src: P0296-04 -->
- `MAP_GROWSDOWN`：表示该映射是一个应向下增长的栈（这是用户定义的栈，因此不受程序栈增长方向的体系结构差异约束）。以这种方式映射的内存具有栈的特殊性质：有效 VMA 范围不一定是静态的。当访问栈起点以下尚未映射的内存时，不会直接发生段错误，而是调用 `expand_downwards()`，把 VMA 起点扩展到覆盖截至发生缺页的地址的整个范围（详见 6.10 节）。栈扩展受 `RLIMIT_STACK` 限制控制，并在发生缺页时检查；它可以设置为无限，此时栈扩展只受超量提交设置（见 4.1 节）以及用户指定的 `RLIMIT_AS` 和 `RLIMIT_DATA` 限制。为了避免与其他映射冲突，内核在栈底部与紧邻的前一个映射*之间维持 `stack_guard_gap` 字节的间隙。该值可通过内核命令行参数 `stack_guard_gap` 配置，但默认是 256 个基本页；在 x86-64 上，这意味着 1 MiB。

<!-- src: P0296-05; continues on next physical page -->
- `MAP_LOCKED`：表示对该映射发生缺页而载入的所有内存都应被 `mlock()` 锁定（更多内容见 8.2.1 节）。这相当于设置 VMA 标志 `VM_LOCKED`。这样锁定内存的目的，是防止其被回收或换出。对于用户要求严格常驻内存的区域，这是必要的，但也会增加内存压力。指定此标志就隐含 `MAP_POPULATE`（由 `do_mmap()` 检查）。由于该函数会忽略为内存触发缺页并建立映射时发生的任何错误，

<!-- src: P0296-06; footnote * -->
*对于程序栈向上增长的体系结构，间隙位于栈的上方。不过，这与此处的讨论无关，因为通过 `mmap()` 建立的栈只能向下增长。无论采用哪种体系结构，内核都会在两个方向上强制保持这一间隙。

<!-- page: 297 -->

<!-- src: P0297-01; continuation of P0296-05 -->
这并不能保证之后不再发生缺页异常。正如 `mmap()` 文档指出的，如果不希望出现这种缺页行为，就应另外使用 `mlock()`，以保证内存已被触发缺页并载入。

<!-- src: P0297-02 -->
- `MAP_NORESERVE`：表示不应为映射预留交换空间。其实际影响如下：

<!-- src: P0297-03 -->
  - 包含该映射的 VMA 会设置 `VM_NORESERVE` 标志；但如果使用 `OVERCOMMIT_NEVER` 超量提交模式（见 4.1 节），该模式会覆盖这一设置*。

<!-- src: P0297-04 -->
  - 在其他情况下，`accountable_mapping()` 会判定包含该映射的 VMA 无须计入内存用量，因此不设置 VMA 标志 `VM_ACCOUNT`。

<!-- src: P0297-05 -->
  - 因而，在 `OVERCOMMIT_GUESS` 超量提交模式下映射非栈内存时，不会执行 `__vm_enough_memory()` 中的可用内存检查（在该模式下，这项检查只是确认映射大小不超过已安装物理内存总量与交换空间之和）。`security_vm_enough_memory_mm()` 所调用的安全钩子也不会运行。

<!-- src: P0297-06 -->
  - 对 `OVERCOMMIT_ALWAYS` 也是如此，不过该模式总是允许超量提交，因此一般没有影响；除非某个安全钩子本来会拒绝该映射。

<!-- src: P0297-07 -->
  - 因而，对 `OVERCOMMIT_NEVER` 以外的超量提交模式，`/proc/meminfo` 中的 `Committed_AS` 统计值不会更新（映射或解除映射时不会调用 `vm_acct_memory()`）。

<!-- src: P0297-08 -->
  - 无论如何，只有可写的私有映射需要计入内存用量，因此该映射标志只对私有匿名映射或文件后备的 `MAP_PRIVATE` 映射有意义。

<!-- src: P0297-09 -->
- `MAP_SYNC`：它只对共享映射有意义，并且还要求指定 `MAP_SHARED_VALIDATE`；如果仅指定 `MAP_SHARED`，`do_mmap()` 会应用 `LEGACY_MAP_MASK`，明确屏蔽此标志。该标志也只对 DAX 有意义。DAX 为类似内存的设备提供不经页缓存中介的直接访问（Direct Access）；此标志会使写缺页时冲刷脏元数据，由 `dax_fault_is_synchronous()` 进行检查。DAX 不在本书讨论范围内。`calc_vm_flag_bits()` 将此标志映射为 `VM_SYNC`。

<!-- src: P0297-10 -->
- `MAP_UNINITIALIZED`：出于安全原因，`mmap()` 映射的匿名页总会被清零。不过，只有在无 MMU 的系统上，并且设置了 `CONFIG_MMAP_ALLOWED_UNINITIALIZED` 时，设置 `MMAP_UNINITIALIZED` 标志才允许未初始化的匿名映射。由于这会造成巨大的安全漏洞，此功能只用于嵌入式设备；实际应用中也只限于不具备 MMU 的设备，所以在 x86-64 等现代体系结构上根本不允许使用。

<!-- src: P0297-11; footnote * -->
*但 hugetlb 是例外；它不在此处的讨论范围内。

<!-- page: 298 -->

<!-- src: P0298-01 -->
- `MAP_32BIT`：仅在 x86 体系结构上实现，表示映射应只位于虚拟地址空间的前 32 位范围内。`arch_get_unmapped_area()` 会检查此标志；它使用传统的自下而上 `mmap` 布局，并通过 `find_start_end()` 限制起始和结束地址，使其落在 32 位范围内。如果映射未指定为传统模式，则会调用 `arch_get_unmapped_area_topdown()`；不过该函数也会明确检查 `MAP_32BIT`，若设置了此标志，就回退到传统模式。

<!-- src: P0298-02 -->
- `MAP_HUGETLB`、`MAP_HUGE_2MB`、`MAP_HUGE_1GB`：`MAP_HUGETLB` 指定使用 hugetlb 大页，后两个标志指定大页的大小。处理它们的 hugetlb 逻辑不在此处讨论范围内。

<!-- src: P0298-03 -->
- `MAP_NONBLOCK`：一个旧标志。目前它造成一种古怪的行为：如果同时设置了 `MAP_POPULATE`，就取消 `MAP_POPULATE` 操作。在遥远的过去，它一度还有其他作用。

<!-- src: P0298-04 -->
- `MAP_STACK`：不起任何作用。将来可能会有作用。

<!-- src: P0298-05 -->
- `MAP_FILE`：已弃用，且会被忽略。

<!-- src: P0298-06 -->
- `MAP_DENYWRITE`：已弃用，且会被忽略。

<!-- src: P0298-07 -->
- `MAP_EXECUTABLE`：已弃用，且会被忽略。

<!-- src: P0298-08 -->
### 5.0.4 `mmap` 的内核实现

<!-- src: P0298-09 -->
`mmap()` 系统调用的实现依体系结构而异。清单 5-4 展示了 x86-64 版本。

<!-- src: P0298-10; exact source code -->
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
```

<!-- src: P0298-11 -->
清单 5-4：`arch/x86/kernel/sys_x86_64.c` 中的系统调用 `mmap()`。

<!-- src: P0298-12 -->
它调用 `ksys_mmap_pgoff()`，后者的参数与 `mmap()` 函数相同，只是偏移量以页而非字节表示*（不计入讨论范围之外的大页处理），如清单 5-5 所示。

<!-- src: P0298-13; Listing 5-5 begins; exact source code -->
```text
1548 unsigned long ksys_mmap_pgoff(unsigned long addr, unsigned long len,
1549                                unsigned long prot, unsigned long flags,
```

<!-- src: P0298-14; footnote * -->
*`mmap2()` 系统调用利用这一点，使 `off_t` 为 32 位、又需要更大偏移量的系统能够避免溢出。该系统调用别名为 `mmap_pgoff()`，它直接调用 `ksys_mmap_pgoff()`。


<!-- page: 299 -->

<!-- src: P0299-01; Listing 5-5 continuation; exact source code -->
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
```

<!-- src: P0299-02 -->
清单 5-5：`mm/mmap.c` 中的 `ksys_mmap_pgoff()`。

<!-- src: P0299-03 -->
这个函数本质上只是把请求传递给 `vm_mmap_pgoff()`；对于文件后备映射，它通过 `fget()` 获取 `struct file` 并增加其引用计数。下面考察清单 5-6 中的 `vm_mmap_pgoff()`，省去不在讨论范围内的 userfaultfd 逻辑。

<!-- src: P0299-04; exact source code -->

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

<!-- src: P0300-01 -->
清单 5-6：`mm/util.c` 中的 `vm_mmap_pgoff()`。

<!-- src: P0300-02 -->
它先调用 `security_mmap_file()`，为文件的内存映射提供安全钩子；然后获取进程地址空间的 `struct mm_struct->mmap_lock` 信号量写锁，由 `do_mmap()` 完成主要工作。

<!-- src: P0300-03 -->
函数结束时，如果指定了预先建立映射（例如用户设置了 `MAP_POPULATE`），就通过 `mm_populate()` 填充该范围，即预先触发缺页。最终调用的 `__mm_populate()` 会在 8.1.9 节介绍。

<!-- src: P0300-04; extractor marked ordinary introductory sentence as heading -->
下面从清单 5-7 开始考察关键函数 `do_mmap()`。

<!-- src: P0300-05; exact source code -->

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
```

<!-- src: P0300-06 -->
清单 5-7：`mm/mmap.c` 中的 `do_mmap()` 参数过滤。

<!-- src: P0300-07 -->
我们首先进行一些简单的初始化和参数过滤。如果没有指定长度，就以错误退出；否则，还要处理 `PROT_READ` 隐含 `PROT_EXEC` 的情况。这种隐含关系存在于某些体系结构，也可以由进程的 `personality()` 设置指定。

<!-- page: 301 -->

<!-- src: P0301-01 -->
最后，如果设置了 `MAP_FIXED_NOREPLACE`，就始终设置 `MAP_FIXED`，以保证正确调用 `get_unmapped_area()` 中的体系结构专用逻辑；该逻辑只在设置 `MAP_FIXED` 时运行。

<!-- src: P0301-02; extractor marked ordinary introductory sentence as heading -->
下面考察清单 5-8 中该函数的下一部分。

<!-- src: P0301-03; exact source code -->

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
```

<!-- src: P0301-04 -->
清单 5-8：`mm/mmap.c` 中的 `do_mmap()` 初始检查与设置。

<!-- page: 302 -->

<!-- src: P0302-01 -->
首先，我们通过 `round_hint_to_min()`，确保作为 `addr` 传入的提示地址（即没有设置 `MAP_FIXED` 标志时）正确地按页对齐，并且高于 `mmap_min_addr` 允许的下限，如清单 5-9 所示。

<!-- src: P0302-02; exact source code -->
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
```

<!-- src: P0302-03 -->
清单 5-9：`mm/mmap.c` 中的 `round_hint_to_min()`。

<!-- src: P0302-04 -->
随后，我们检查 `len` 和 `pgoff` 参数，确保它们没有接近各自类型的最大值到可能发生溢出的程度。

<!-- src: P0302-05 -->
接着，检查 `struct mm_struct->map_count` 参数（进程地址空间中的虚拟映射数）是否超过 `vm.max_map_count` 可调参数；如果超过，就返回错误。

<!-- src: P0302-06 -->
这个映射究竟位于虚拟内存的何处，由关键函数 `get_unmapped_area()` 决定。由于该函数涉及一个相当大的主题，其讨论推迟至 5.0.5 节。

<!-- src: P0302-07 -->
如果指定了 `MAP_FIXED_NOREPLACE`，就通过 `find_vma_intersection()` 判断现有 VMA 是否与输入的地址范围相交；若相交，则返回错误。

<!-- src: P0302-08 -->
VMA 标志总是默认包含 `VM_MAYREAD`、`VM_MAYWRITE` 和 `VM_MAYEXEC`；如果后来认定其中某项不适用，就会清除相应标志。此外，`prot` 和 `flags` 还隐含其他 VMA 标志：前者通过 `calc_vm_prot_bits()` 映射（只是把 `PROT_xxx` 映射为 `VM_xxx`），后者通过 `calc_vm_flag_bits()` 映射（如前文清单 5-3 所述），然后与 `struct mm_struct->def_flags` 指定的进程地址空间默认标志组合。

<!-- src: P0302-09 -->
然后执行两项 `mlock()` 专用检查。第一项是 `can_do_mlock()`，确认 `RLIMIT_MEMLOCK` 不为零（或者线程拥有可覆盖该限制的 `CAP_IPC_LOCK` 权能*）。第二项是 `mlock_future_check()`：如果设置了 `VM_LOCKED`（例如通过 `MAP_LOCKED`），它会确保锁定此映射长度的内存不会超过用户的 `RLIMIT_MEMLOCK` 限制（同样，线程拥有 `CAP_IPC_LOCK` 权能时除外）。

<!-- src: P0302-10; footnote * -->
*权能是一种按线程分配权限的细粒度机制。

<!-- page: 303 -->

<!-- src: P0303-01 -->
完成这些检查后，我们继续检查 `flags` 字段是否有效，并按需调整 VMA 标志。文件后备映射与匿名映射各有独立逻辑；先看清单 5-10 所示的文件后备映射情形。

<!-- src: P0303-02; Listing 5-10 begins; exact source code -->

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

<!-- src: P0304-01; Listing 5-10 continuation; exact source code -->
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
```

<!-- src: P0304-02 -->
清单 5-10：`mm/mmap.c` 中的 `do_mmap()` 文件后备映射标志检查。

<!-- src: P0304-03; extractor marked ordinary introductory sentence as heading -->
首先，通过清单 5-11 所示的 `file_mmap_ok()` 检查被映射文件的大小是否合理。

<!-- src: P0304-04; exact source code -->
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
```

<!-- src: P0304-05 -->
清单 5-11：`mm/mmap.c` 中的 `file_mmap_ok()`。

<!-- src: P0304-06 -->
该函数检查映射长度（`len` 参数）是否不超过允许的最大值，以及映射中的偏移（以基本页为单位的 `pgoff` 参数）会不会使文件内偏移超出最大值。

<!-- src: P0304-07 -->
最大值由 `file_mmap_size_max()` 决定。该函数的主要目标，是在文件大小为 64 位的情况下避免 32 位系统上的溢出；即使某些驱动程序可能无法正确处理，我们也必须确保该区域内的索引正确。对于 64 位系统，这不是一个问题。此逻辑由提交 `be83bbf80682`（`mmap: introduce sane default mmap limits`）加入。

<!-- page: 305 -->

<!-- src: P0305-01 -->
完成这项检查后，我们将 `LEGACY_MAP_MASK` 与文件系统额外支持的标志组合，建立可接受的映射标志掩码。后者由 `struct file_operations` 处理程序中的 `struct file->f_op->mmap_supported_flags` 决定。

<!-- src: P0305-02; extractor misclassified ordinary paragraph as code -->
`LEGACY_MAP_MASK` 包含主要的映射标志。排除已弃用的标志和 hugetlb 标志后，其中包括 `MAP_SHARED`、`MAP_PRIVATE`、`MAP_FIXED`、`MAP_ANONYMOUS`、`MAP_UNINITIALIZED`、`MAP_GROWSDOWN`、`MAP_LOCKED`、`MAP_NORESERVE`、`MAP_POPULATE` 和 `MAP_32BIT`。

<!-- src: P0305-03 -->
映射类型由 `MAP_TYPE` 屏蔽选取，它涵盖 `MAP_PRIVATE`、`MAP_SHARED` 和 `MAP_SHARED_VALIDATE`。这些标志的处理方式如下：

<!-- src: P0305-04 -->
- `MAP_SHARED`：出于兼容旧行为的原因，指定此标志时，允许同时指定未识别或无效的标志；通过与 `LEGACY_MAP_MASK` 进行掩码运算，这些标志会被悄然忽略。这样既保留了不验证标志的旧行为，也防止无意使用可能带来危险的标志（原文举例为 `MAP_SHARED`）。标志被屏蔽为有效子集后，就可以直接落入 `MAP_SHARED_VALIDATE` 分支，让两个分支共用后续逻辑。

<!-- src: P0305-05 -->
- `MAP_SHARED_VALIDATE`：我们已根据 `LEGACY_MAP_MASK` 和 `file->f_op->mmap_supported_flags` 确定了有效标志集合，因此，只要 `flags` 指定了该集合以外的标志，就返回错误。如果映射可读写（即指定 `PROT_WRITE`），就要确保文件以写权限打开，并且没有被指定为交换文件；任一条件不满足都会返回错误。此外，如果文件只允许追加写入，就不能让调用者以写入模式将其映射到内存，因为那显然不再是只追加写入；尝试这样做同样会触发错误。最后，设置共享映射专用的 VMA 标志：`VM_MAYSHARE`，以及在文件可写时设置 `VM_SHARED`；否则清除 `VM_MAYWRITE`。此时再落入 `MAP_PRIVATE` 分支，使不同模式共用逻辑。

<!-- src: P0305-06; continues next physical page -->
- `MAP_PRIVATE`：如果文件没有以读模式打开，自然要返回错误。同样，如果文件所在的文件系统挂载时禁止执行（由 `path_noexec()` 检查），那么当设置了 `VM_EXEC`（由 `PROT_EXEC` 隐含）时就返回错误，否则清除 VMA 标志 `VM_MAYEXEC`。接着进行一项关键检查：如果未指定 `struct file_operations` 处理程序中的 `struct file->f_op->mmap`（文件系统必须提供它），就根本不支持映射此文件，因此必须返回错误。

<!-- page: 306 -->

<!-- src: P0306-01; continuation of P0305-06 -->
最后，如果这片内存将被映射为栈（由 `VM_GROWSDOWN`* 隐含），就返回错误，因为文件后备内存同时又是栈，根本没有意义。

<!-- src: P0306-02 -->
考察完文件后备映射的逻辑后，再来看清单 5-12 中简单得多的匿名映射逻辑。

<!-- src: P0306-03; exact source code -->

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
```

<!-- src: P0306-04 -->
清单 5-12：`mm/mmap.c` 中的 `do_mmap()` 匿名映射标志检查。

<!-- src: P0306-05 -->
如果是共享映射，就要检查它不是栈（共享栈没有意义）。对于共享映射，我们还会重置 `pgoff` 指定的映射偏移，因为共享匿名映射实际上是通过映射 `/dev/zero` 在 tmpfs 中一个已删除的 inode 来实现的，对它使用偏移没有意义。

<!-- src: P0306-06 -->
另外，设置 `VM_SHARED` 和 `VM_MAYSHARE`，表明这是共享映射。

<!-- src: P0306-07 -->
如果是私有映射，重要的是要指定一个虚拟页偏移（同样忽略用户可能误设的任何偏移）：它就是虚拟地址除以基本页大小。这对派生进程很有用；关于它如何被使用，详见第 7 章对反向映射的讨论。

<!-- src: P0306-08 -->
最后，如果既未指定 `MAP_SHARED`，也未指定 `MAP_PRIVATE`，就返回错误。注意，`MAP_SHARED_VALIDATE` 不是匿名映射的有效标志。

<!-- src: P0306-09 -->
清单 5-13 展示了 `do_mmap()` 的最后一部分。

<!-- src: P0306-10; footnote * -->
*一些体系结构可能使用 `VM_GROWSUP` 标志表示向上增长的栈，但此处不讨论这类体系结构。


<!-- page: 307 -->

<!-- src: P0307-01; exact source code -->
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
```

<!-- src: P0307-02 -->
清单 5-13：`mm/mmap.c` 中的 `do_mmap()` 共享映射逻辑。

<!-- src: P0307-03 -->
首先处理 `MAP_NORESERVE` 情形。如果超量提交模式（见 4.1 节）不是 `OVERCOMMIT_NEVER`，或者这是大页文件，就设置 `VM_NORESERVE` 标志（更多内容见上文对映射标志的讨论）。

<!-- src: P0307-04 -->
最后，在所有标志设置完毕、检查完成后，调用 `mmap_region()` 实际建立映射；下文将考察这个函数。

<!-- src: P0307-05 -->
如果调用成功，就检查 `MAP_POPULATE` 的语义：如果区域没有被锁定（锁定的区域此前已经被填充）、指定了 `MAP_POPULATE`，但没有指定 `MAP_NONBLOCK`，就执行填充。

<!-- src: P0307-06; extractor marked ordinary introductory sentence as heading -->
我们从清单 5-14 开始考察 `mmap_region()`。

<!-- src: P0307-07; Listing 5-14 begins; exact source code -->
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

<!-- src: P0308-01; Listing 5-14 continuation; exact extracted source code -->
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
```

<!-- src: P0308-02 -->
清单 5-14：`mm/mmap.c` 中的 `mmap_region()` 初始化及提前退出路径。

<!-- src: P0308-03 -->
首先，通过 `may_expand_vm()` 检查地址空间限制，以确保遵守 `RLIMIT_AS` 和 `RLIMIT_DATA`。如果看起来违反了限制，就执行代价较高的操作：通过 `count_vma_pages_range()` 统计任何重叠映射所占的页数，从待检查总数中扣除，再次尝试检查。

<!-- src: P0308-04 -->
注意，映射范围内若有 VMA 重叠，就必然指定了 `MAP_FIXED`，否则调用方的代码到此时已经返回错误。因此，可以直接通过 `munmap_vma_range()` 解除该范围内已有的任何内存映射。为方便起见，该函数还调用 `find_vma_links()`，找到前一个 VMA、父节点，以及新插入 VMA 的引用应放置的位置的指针（即指向父节点的左子节点字段或右子节点字段的指针）。

<!-- page: 309 -->

<!-- src: P0309-01; extractor marked ordinary sentence as heading -->
关于如何解除内存映射的详细考察，见下文 5.0.6 节。

<!-- src: P0309-02 -->
最后，如果只需将候选的新 VMA 与紧邻其前或紧随其后的现有 VMA 合并，就通过 `vma_merge()` 完成合并，从而避免分配和设置新的 VMA。

<!-- src: P0309-03; extractor marked ordinary sentence as heading -->
清单 5-15 展示了分配并初始化新 VMA 的代码。

<!-- src: P0309-04; Listing 5-15 begins; code restored from PDF page image -->
```text
/*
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

<!-- src: P0310-01; Listing 5-15 continuation; code restored from PDF page image -->
```text
        /* If vm_flags changed after call_mmap(), we should try merge vma again
         * as we may succeed this time.
         */
        if (unlikely(vm_flags != vma->vm_flags && prev)) {
                merge = vma_merge(mm, prev, vma->vm_start, vma->vm_end, vma->vm_flags,
                        NULL, vma->vm_file, vma->vm_pgoff, NULL, NULL_VM_UFFD_CTX, NULL
                );
                if (merge) {
                        /* ->mmap() can change vma->vm_file and fput the original file. So
                         * fput the vma->vm_file here or we would add an extra fput for file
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
```

<!-- src: P0310-02 -->
清单 5-15：`mm/mmap.c` 中的 `mmap_region()` VMA 分配与初始化。

<!-- src: P0310-03 -->
我们先通过 `vm_area_alloc()` 分配并初始化新的 VMA（更多细节见 4.4.2 节），再用输入参数设置 VMA 的 `vm_start`、`vm_end`、`vm_flags` 和 `vm_pgoff`。

<!-- page: 311 -->

<!-- src: P0311-01 -->
适用于该 VMA 的页保护标志由体系结构专用函数 `vm_get_page_prot()` 决定；第 3 章虚拟内存的 3.1.3 节对此有详细说明。

<!-- src: P0311-02 -->
与往常一样，文件后备映射比匿名映射复杂。若为共享映射，我们首先通过 `mapping_map_writable()` 表示出现了一个新的可写映射（内核颇有争议地假定，`VM_SHARED` 隐含该映射可写）。

<!-- src: P0311-03 -->
接着增加与该映射关联的 `struct file` 的引用计数，再通过 `call_mmap()` 调用文件系统在 `file->f_op->mmap` 中定制的 `struct file_operations` 处理程序；如果调用失败，就返回错误。

<!-- src: P0311-04 -->
我们先断言没有错误的驱动程序对地址做出荒谬的修改，再检查一种边缘情况：上述对文件系统内存映射钩子的调用可能改变了 VMA 标志，使先前失败的合并现在能够成功。因此，通过 `vma_merge()` 再尝试一次；若成功，就清理先前分配的对象并退出。

<!-- src: P0311-05 -->
暂时跳过后面会返回讨论的共享匿名映射情形。如果 VMA 是私有且匿名的，就调用 `vma_set_anonymous()`，清除 `vm_area_alloc()->vm_ops` 字段，明确表明该 VMA 是匿名的（注意，分配时 `vma_init()` 已初始化 VMA 的字段，并默认把 `vm_ops` 设为静态的空对象 `dummy_vm_ops`）。

<!-- src: P0311-06 -->
对于共享匿名映射（即用户同时指定 `MAP_ANONYMOUS` 和 `MAP_SHARED`），需要特殊处理：内核并不真正支持共享匿名映射，而是必须借助基于 RAM 的文件后备处理来实现。清单 5-16 所示的 `shmem_zero_setup()` 完成了这项工作。

<!-- src: P0311-07; Listing 5-16 begins; exact extracted source code -->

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

<!-- src: P0312-01; Listing 5-16 continuation; exact extracted source code -->
```text
4241          if (vma->vm_file)
4242                  fput(vma->vm_file);
4243          vma->vm_file = file;
4244          vma->vm_ops = &shmem_vm_ops;
4245
4246          return 0;
4247 }
```

<!-- src: P0312-02 -->
清单 5-16：`mm/shmem.c` 中的 `shmem_zero_setup()`。

<!-- src: P0312-03 -->
它建立一个指定大小的 `/dev/zero` 副本，作为一个未链接的 tmpfs 文件*（即关联到新创建的 tmpfs inode；这个 inode 实际上已从文件系统删除，但我们通过引用计数将其保留），并相应设置 `vm_file` 和 `vm_ops`。主要工作由 `shmem_kernel_file_setup()` 承担，这里不讨论该函数的细节。

<!-- src: P0312-04 -->
分别为文件后备映射、共享匿名映射和私有匿名映射完成上述设置后，调用 `arch_validate_flags()`；它为某些需要在创建 VMA 时验证 VMA 标志的体系结构提供了钩子。

<!-- src: P0312-05 -->
然后通过 `vma_link()` 将这个新分配且已设置好的 VMA 链入 VMA 链表和红黑树（见清单 4-21）。

<!-- src: P0312-06 -->
最后，看清单 5-17 中 `mmap_region()` 的错误处理和共用代码（省去不在讨论范围内的大页、uprobe 和性能事件逻辑）。

<!-- src: P0312-07; Listing 5-17 begins; exact extracted source code -->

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

<!-- src: P0312-08; footnote *, extractor misclassified as heading -->
*注意，`shmem` 实现基于 RAM 的文件系统，其中最著名的是 tmpfs。


<!-- page: 313 -->

<!-- src: P0313-01; Listing 5-17 continuation; exact extracted source code -->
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
```

<!-- src: P0313-02 -->
清单 5-17：`mm/mmap.c` 中的 `mmap_region()` 错误处理与共用逻辑。

<!-- src: P0313-03 -->
各个错误处理分支实际上都按预期撤销了已经执行的操作，因此这里不逐一细究，而把注意力放在 `out` 分支，即所有情形共用的逻辑上。

<!-- src: P0313-04 -->
首先通过 `vm_stat_account()` 更新统计信息，然后执行一些与 `mlock()` 有关的检查。如果映射是特殊映射（例如 `vm_normal_page()` 返回 `NULL` 的映射，也就是没有关联 `struct page`、因而也没有关联 `struct folio` 的映射），或者属于直接访问、hugetlb 或 gate 映射等其他特殊情况（这些不在此处讨论范围内），就会悄然清除 `VM_LOCKED`。

<!-- src: P0313-05; extractor marked ordinary sentence as heading -->
如果允许锁定该映射，就相应更新进程地址空间中的 `struct mm_struct->locked_vm` 字段。

<!-- src: P0313-06 -->
我们总会设置 VMA 的软脏标志 `VM_SOFTDIRTY`；正如代码注释所指出的，否则用户态无法正确识别一块内存先被解除映射、随后又在原处建立了全新映射的情形。

<!-- src: P0313-07 -->
最后，通过清单 5-18 所示的 `vma_set_page_prot()`，设置 VMA 的 `struct vm_area_struct->vm_page_prot` 字段；该字段用于决定映射所使用的 PTE 条目的保护位。

<!-- src: P0313-08; Listing 5-18 first line; exact source code -->
```text
89  /* Update vma->vm_page_prot to reflect vma->vm_flags. */
```


<!-- page: 314 -->

<!-- src: P0314-01; Listing 5-18 continuation; exact extracted source code -->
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
```

<!-- src: P0314-02 -->
清单 5-18：`mm/mmap.c` 中的 `vma_set_page_prot()`。

<!-- src: P0314-03 -->
这会按 `vm_pgprot_modify()` 的结果建立页保护标志。它同样依据体系结构专用函数 `vm_get_page_prot()` 设置标志（第 3 章虚拟内存的 3.1.3 节已有详述）；此外，对于要求对共享可写页提供写入通知的文件系统，它还会安排在只读页上发生缺页异常，由 `vma_wants_writenotify()` 检查这一要求。

<!-- src: P0314-04 -->
这至关重要，因为大多数以物理介质作为后备的文件系统都必须知道脏页何时被写入，以便日后把它们回写到磁盘。这个过程称为脏页跟踪；这里通过设置标志来实现，方式如同没有指定 `VM_SHARED` 一样，使映射默认只读（这本来用于写时复制映射，但在这里也巧妙地服务于需要写入通知的共享映射）。

<!-- src: P0314-05; extractor marked ordinary introductory sentence as heading -->
清单 5-19 展示了 `vma_wants_writenotify()`。

<!-- src: P0314-06; Listing 5-19 begins; exact extracted source code -->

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

<!-- page: 315 -->

<!-- src: P0315-01; Listing 5-19 continuation; exact extracted source code -->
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
```

<!-- src: P0315-02 -->
清单 5-19：`mm/mmap.c` 中的 `vma_wants_writenotify()`。

<!-- src: P0315-03 -->
写入通知只适用于可写共享映射，因此只在映射同时可写且共享时继续检查。对于任何这样的映射，如果文件系统提供的 `struct vm_operations_struct` 中有 `page_mkwrite` 或 `pfn_mkwrite`（用于特殊映射）处理程序，自然必须启用写入通知。

<!-- src: P0315-04 -->
函数余下部分处理各种边缘情况：如果只读标志根本无法保留，就不能启用写入通知；否则，通过 `vma_soft_dirty_enabled()` 检查是否启用了软脏跟踪。令人困惑的是，它实际上检查 `VM_SOFTDIRTY` 是否已清除，因为这表示页尚未变脏，需要写入通知才能判断它何时变脏。hugetlb 不支持软脏跟踪，因此不对它执行这项处理。

<!-- src: P0315-05 -->
如果映射是特殊映射，即其底层内存没有 `struct page` 对象描述，并且没有指定 `pfn_mkwrite`，就无须写入通知。

<!-- src: P0315-06 -->
最后，如果映射以文件为后备，而且关联的 `struct file` 对象能够回写（更多内容见页缓存章节），就假定需要写入通知。

<!-- src: P0315-07 -->
### 5.0.5 选择映射位置

<!-- src: P0315-08 -->
为了决定把新映射放在哪一片未映射区域，会调用清单 5-20 所示的 `get_unmapped_area()` 函数。


<!-- page: 316 -->

<!-- src: P0316-01; exact extracted source code -->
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
```

<!-- src: P0316-02 -->
清单 5-20：`mm/mmap.c` 中的 `get_unmapped_area()`。

<!-- src: P0316-03; sentence continues on next physical page; extractor marked ordinary paragraph as heading -->
该函数要么返回一个用于放置映射的虚拟地址；映射的目标地址为 `addr`（如果没有提供具体的地址提示，

<!-- page: 317 -->

<!-- src: P0317-01; continuation of P0316-03 -->
`addr` 就是零），映射大小为 `len` 字节，映射内的页偏移为 `pgoff`，`mmap()` 标志由 `flags` 参数提供；要么返回一个错误值。

<!-- src: P0317-02 -->
先通过 `arch_mmap_check()` 执行体系结构专用检查；不过，对 x86-64 来说，该函数不执行任何操作。确认指定长度合理后，决定使用哪个函数：

<!-- src: P0317-03 -->
- 如果映射以文件为后备，而且类型为 `struct file_operations` 的 `struct file->f_op` 文件操作对象中包含 `get_unmapped_area` 函数，就使用该函数。通常，它最终会调用通用的未映射区域处理程序，但会为文件系统的具体需要增加一些处理。

<!-- src: P0317-04 -->
- 如果映射不以文件为后备，但指定了 `MAP_SHARED`（即匿名共享映射），就调用 `shmem`* 专用函数 `shmem_get_unmapped_area()`；它最终会调用下文的通用未映射区域处理程序，并附加一些大页处理。

<!-- src: P0317-05 -->
- 否则，调用 `struct mm_struct->get_unmapped_area` 字段指定的通用未映射区域处理程序。

<!-- src: P0317-06 -->
进程生命周期的早期，`setup_new_exec()` 会调用 `arch_pick_mmap_layout()`，确定通用的未映射区域处理程序。顾名思义，它依体系结构而异。对于 x86-64，除非 `mmap_is_legacy()` 判定这是一次传统的 `mmap()` 调用，否则会使用 `arch_get_unmapped_area_topdown()`；若为传统调用，则使用 `arch_get_unmapped_area()`。

<!-- src: P0317-07 -->
清单 5-21 展示了 `mmap_is_legacy()`。

<!-- src: P0317-08; exact source code -->
```text
62  static int mmap_is_legacy(void)
63  {
64          if (current->personality & ADDR_COMPAT_LAYOUT)
65                  return 1;
66
67          return sysctl_legacy_va_layout;
68  }
```

<!-- src: P0317-09 -->
清单 5-21：`arch/x86/mm/mmap.c` 中的 `mmap_is_legacy()`。

<!-- src: P0317-10 -->
如果进程的 `personality` 指定了 `ADDR_COMPAT_LAYOUT`，或者 sysctl 可调参数 `vm.legacy_va_layout` 已设置，就会采用传统的 `mmap` 布局。后者可以使用 `setarch` 命令行工具设置。

<!-- src: P0317-11 -->
下面考察传统布局以外的所有情况所用的通用未映射区域处理程序 `arch_get_unmapped_area_topdown()`；它依体系结构而异，因此照例只讨论 x86-64 情形，见清单 5-22。

<!-- src: P0317-12; Listing 5-22 begins; exact source code -->
```text
160  unsigned long
161  arch_get_unmapped_area_topdown(struct file *filp, const unsigned long addr0,
162                            const unsigned long len, const unsigned long pgoff,
```

<!-- src: P0317-13; footnote * -->
*`shmem` 是 tmpfs 和 ramfs 底层使用的文件系统。


<!-- page: 318 -->

<!-- src: P0318-01; Listing 5-22 continuation; exact extracted source code -->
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

<!-- src: P0319-01; Listing 5-22 continuation; exact extracted source code -->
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
```

<!-- src: P0319-02 -->
清单 5-22：x86-64 专用的 `arch/x86/kernel/sys_x86_64.c` 中的 `arch_get_unmapped_area_topdown()`。

<!-- src: P0319-03 -->
首先进行基本的合理性检查：如果长度超过整个允许的虚拟地址范围，这个映射显然无效，函数会返回错误。这类检查主要用于应对损坏的输入，因为正常工作的用户程序绝不会指定如此离谱的参数。

<!-- src: P0319-04 -->
如果用户指定了 `MAP_FIXED`，就无须做其他工作，可以直接返回。同样，如果通过 `MAP_32BIT` 把映射限制在 32 位地址范围内，就强制采用传统的自下而上方法。

<!-- src: P0319-05 -->
接着处理提供了提示地址的情况（即调用 `mmap()` 时 `addr` 参数不是 `NULL`，但未指定 `MAP_FIXED`）。首先把地址按页对齐，因为这是任何 `mmap()` 映射的严格要求。

<!-- src: P0319-06 -->
然后调用 `mmap_address_hint_valid()`，确认提示地址合理：它检查映射是否会超出可寻址虚拟范围的最大边界，以及映射是否横跨 x86-64 四级与五级页表映射的地址范围；后者可能引发难以排查的错误。

<!-- src: P0319-07 -->
最后检查提示地址是否与某个 VMA 重叠（包括栈保护间隙）。如果重叠，就像没有指定提示地址一样，通过未映射区域查找逻辑取得合适地址；如果不重叠，则使用所提供的、已按页对齐的提示地址。

<!-- src: P0319-08 -->
最终要指定一个有效范围：下界是虚拟地址空间中的第一个页之后，以便地址 0 可用来表示 `NULL` 指针；上界是 `get_mmap_base()` 取得的 `mmap` 基址，该函数只是读取进程地址空间的 `struct mm_struct->mmap_base` 值。

<!-- src: P0319-09; sentence continues on next physical page -->
这个 `mmap_base` 参数由 `arch_pick_mmap_layout()` 决定；进程最初执行时，`setup_new_exec()` 会调用该函数。

<!-- page: 320 -->

<!-- src: P0320-01; continuation of P0319-09 -->
它再调用 `arch_pick_mmap_base()` 获取这个基址，最终调用清单 5-23 所示的 `mmap_base()`。

<!-- src: P0320-02; exact source code -->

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
```

<!-- src: P0320-03 -->
清单 5-23：`arch/x86/mm/mmap.c` 中 x86-64 的 `mmap_base()`。

<!-- src: P0320-04 -->
该函数在最大虚拟地址的顶端之下划出一个间隙，以确定可为新映射分配未映射空间的最高地址。

<!-- src: P0320-05; fraction checked against PDF -->
为了在映射末端与可用地址空间顶端之间提供合理的间隔，这个间隙总是限制在 128 MiB 与最大虚拟地址空间的 5/6 之间。

<!-- src: P0320-06 -->
出于安全目的，这个基址还会结合映射本身的随机值（由 `rnd` 表示），以及栈的随机偏移；栈的偏移由 `stack_maxrandom_size()` 决定其可能的最大值（64 位系统上为 1 GiB）。

<!-- src: P0320-07 -->
最终结果由以下量共同决定：最大栈大小及其随机化值、栈保护间隙（维持在栈与其他映射之间，以确保两者不会碰撞），以及按 `mmap_rnd_bits` 确定的最大熵量生成的随机字节数。`mmap_rnd_bits` 由 `CONFIG_ARCH_MMAP_RAND_BITS` 指定，在 x86-64 上默认为 28 位（256 MiB），也可通过 `vm.mmap_rnd_bits` 可调参数调整。

<!-- page: 321 -->

<!-- src: P0321-01 -->
确定这个值后，就用这些边界以及体系结构要求的对齐方式填充一个 `struct vm_unmapped_area_info` 对象，再调用 `vm_unmapped_area()`，由它承担确定映射位置的主要工作。对于自上而下的情形（此处只考虑这一种），最终会调用清单 5-24 所示的 `unmapped_area_topdown()`；这里省去一项与 x86-64 无关的对齐掩码检查。

<!-- src: P0321-02; Listing 5-24 begins; exact extracted source code -->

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

<!-- src: P0322-01; Listing 5-24 continuation; exact extracted source code -->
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

<!-- src: P0323-01; Listing 5-24 final lines; exact source code -->
```text
2060          VM_BUG_ON(gap_end < info->low_limit);
2061          VM_BUG_ON(gap_end < gap_start);
2062          return gap_end;
2063 }
```

<!-- src: P0323-02 -->
清单 5-24：`mm/mmap.c` 中的 `unmapped_area_topdown()`。

<!-- src: P0323-03 -->
首先值得看一下代码所引用的注释；它来自该函数的自下而上版本 `unmapped_area()`，如清单 5-25 所示。

<!-- src: P0323-04; exact source code -->
```text
1865           /*
1866           * We implement the search by looking for an rbtree node that
1867           * immediately follows a suitable gap. That is,
1868           * - gap_start = vma->vm_prev->vm_end <= info->high_limit - length;
1869           * - gap_end   = vma->vm_start        >= info->low_limit  + length;
1870           * - gap_end - gap_start >= length
1871            */
```

<!-- src: P0323-05 -->
清单 5-25：`mm/mmap.c` 中 `unmapped_area()` 的注释。

<!-- src: P0323-06 -->
因此要记住，我们寻找的并非一个本身有足够空间容纳待插入 VMA 的地址，而是一个前面有足够大间隙、能够放入该 VMA 的节点。

<!-- src: P0323-07 -->
所以，首先把 `high_limit` 设为最大地址（`gap_end`）减去映射长度，把 `low_limit` 设为最小地址（`info->low_limit`）加上映射长度。

<!-- src: P0323-08 -->
利用缓存值 `struct mm_struct->highest_vm_end` 判断能否直接把映射放到已有映射的末端；若可以，就进入 `found_highest` 标签。注意，该缓存值考虑了由 `vm_end_gap()` 决定的栈保护间隙。

<!-- src: P0323-09 -->
如果这项检查失败，说明地址空间末端没有足够的空间，因此必须在其他 VMA 之前寻找插入位置。

<!-- src: P0323-10 -->
为此需要遍历树，寻找新映射的位置。遍历到每个 VMA 时，都完全依赖其 `struct vm_area_struct->rb_subtree_gap` 字段中保存的元数据。该字段记录此 VMA 与前一个 VMA 之间，或树中位于其下的任一 VMA 所对应的最大间隙。

<!-- src: P0323-11 -->
整个遍历过程中，`gap_start` 和 `gap_end` 保存已找到的各个间隙的边界，并随遍历不断调整。我们通过 `vm_start_gap()` 和 `vm_end_gap()`（后者用于正在检查的 VMA 之前的 VMA）对这些边界作偏移；这两个函数分别取得 VMA 的起点和终点，如果 VMA 是栈，还会加上栈保护间隙，并谨慎处理溢出。

<!-- src: P0323-12 -->
首先确认红黑树根节点有效，并且树中至少有一个节点拥有足够大的间隙（查看根节点的 `rb_subtree_gap` 就能立即得知）。

<!-- src: P0323-13; sentence continues on next physical page -->
由于目标是尽可能大的地址值，我们总是优先向右子节点遍历（在平衡搜索树中，这会走向

<!-- page: 324 -->

<!-- src: P0324-01; continuation of P0323-13 -->
地址更高的 VMA）；只要其子树中有足够大的间隙，就继续这样做，直到抵达没有右子树的节点，那里定义了 `check_current` 标签。

<!-- src: P0324-02 -->
如果 `gap_end` 低于下限，就表示正在检查的 VMA 前面的间隙不足以容纳候选映射，因此必须返回错误。否则，继续检查这个 VMA 前面是否有足够大的间隙。

<!-- src: P0324-03 -->
注意，我们要把条目放在地址最高的节点之前（否则就是把 VMA 放到进程地址空间末端，而这一点已检查过）。因此，将 `gap_start` 和 `gap_end` 分别设为前一个 VMA 经栈保护间隙调整后的终点，以及当前 VMA 同样经调整后的起点；如果足以容纳该 VMA，就进入 `found` 标签。

<!-- src: P0324-04 -->
否则，必须遍历现有的左子节点，然后重新循环。循环继续时，在每个已遍历的左子节点上，我们仍优先向右子节点遍历，因此始终趋向于拥有足够大间隙、地址又尽可能高的 VMA。

<!-- src: P0324-05 -->
如果当前检查的 VMA 是树中的叶节点，而它前面的间隙又不足以容纳该 VMA，就沿树向上回溯，寻找第一个其子节点位于右侧（即地址更大）的父 VMA，再继续检查该父 VMA 左侧的节点。如果找不到这样的父节点，查找就失败并返回错误。

<!-- src: P0324-06 -->
最终找到足够大的间隙时，利用 `gap_end` 保存间隙的终点（考虑栈保护间隙），将其限制为不超过原先指定的最大上界，再减去映射长度，返回所得值。

<!-- src: P0324-07 -->
为说明这个过程，来看图 5-2：树中最终没有足够大的间隙，图中标明了节点的遍历顺序。

<!-- src: P0324-08; diagram labels, tree edges and traversal arrows preserved in snapshot -->
图中的红黑树以编号 6 的节点为根，右侧分支含编号 4、5、1、2、3 的节点，左侧分支含编号 8、9、7 的节点；虚线箭头表示遍历顺序，实线表示树边。

![PDF 第 324 页图 5-2 原页快照](../images/page-0324-vector-snapshot.png)

<!-- src: P0324-09 -->
**图 5-2：VMA 树间隙遍历示例**

<!-- src: P0324-10 -->
可以看到，`unmapped_area_topdown()` 实现的算法从“最右侧”节点（即地址最大的节点）遍历到最左侧节点（即地址最小的节点）。

<!-- page: 325 -->

<!-- src: P0325-01 -->
### 5.0.6 解除内存映射

<!-- src: P0325-02 -->
通过 `mmap()`（或其他方式）分配的内存，可以用 `munmap()` 解除映射。它接受一个虚拟地址和长度：指定范围内的全部 VMA 都会被移除，所有底层页的引用计数也会下降。清单 5-26 展示了 `munmap` 系统调用的实现。

<!-- src: P0325-03; exact source code -->
```text
2881 SYSCALL_DEFINE2(munmap, unsigned long, addr, size_t, len)
2882 {
2883          addr = untagged_addr(addr);
2884          return __vm_munmap(addr, len, true);
2885 }
```

<!-- src: P0325-04 -->
清单 5-26：`mm/mmap.c` 中的 `munmap()` 系统调用。

<!-- src: P0325-05 -->
它把解除映射的工作交给 `__vm_munmap()`*。后者取得 `struct mm_struct->mmap_lock` 的写锁，再调用 `__do_munmap()` 完成主要工作；清单 5-27 展示了该函数，并省去不在讨论范围内的 userfaultfd 逻辑。

<!-- src: P0325-06; exact extracted source code -->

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
```

<!-- src: P0325-07 -->
清单 5-27：`mm/mmap.c` 中的 `__vm_munmap()`。

<!-- src: P0325-08; extractor marked ordinary introductory sentence as heading -->
清单 5-28 展示了 `__do_munmap()`。

<!-- src: P0325-09; footnote * -->
*`untagged_addr()` 调用只与某些为特定目的给虚拟地址加标签的体系结构有关，这里不讨论它。


<!-- page: 326 -->

<!-- src: P0326-01; Listing 5-28 begins; exact extracted source code -->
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

<!-- src: P0327-01; Listing 5-28 continuation; exact extracted source code -->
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
```

<!-- src: P0327-02 -->
清单 5-28：`mm/mmap.c` 中的 `__do_munmap()`。

<!-- src: P0327-03 -->
首先通过 `offset_in_page()` 检查 `start` 是否按页对齐，并将它与 `TASK_SIZE` 比较，确认它是有效的虚拟地址；不满足条件就返回错误。然后检查 `start` 与 `len` 相加是否会溢出。

<!-- src: P0327-04; extractor marked ordinary paragraph as heading -->
某些体系结构可能通过 `arch_unmap()` 接入解除映射操作；不过目前这只对 PowerPC 有意义。

<!-- src: P0327-05 -->
接着通过 `find_vma_intersection()` 找出指定范围内的第一个 `struct vm_area_struct`（VMA）；如果找不到，就提前返回。关于 VMA 遍历的更多内容见 4.4.5 节。

<!-- src: P0327-06 -->
虽然我们要释放这个范围内的内存，但用户可以自由指定地址范围：其中可能包含多个必须全部释放的 VMA；此外，该范围也可能只与某些 VMA 部分重叠，如图 5-3 所示。

<!-- page: 328 -->

<!-- src: P0328-01; diagram labels and layout preserved in snapshot -->
图 5-3 以 `start` 和 `start + len` 标出解除映射范围的边界；边界外、边界内以及跨越边界的矩形表示各个 VMA 的相对位置。

![PDF 第 328 页图 5-3 原页快照](../images/page-0328-vector-snapshot.png)

<!-- src: P0328-02 -->
**图 5-3：`munmap()` 的 VMA 情形**

<!-- src: P0328-03 -->
我们通过 `__split_vma()` 处理部分重叠的 VMA（VMA 拆分的详细讨论见 5.1.4 节）。如果指定范围只包含一个 VMA，而我们现在要拆分它，就要谨慎检查，确保拆分后不会超过 `vm.max_map_count` 可调参数设定的上限；拆分在净效果上会使映射的 VMA 数量增加一个。

<!-- src: P0328-04 -->
拆分了任何部分重叠的 VMA 后，必须把范围内的 VMA 隔离出来，才能逐个遍历并移除。我们通过 `detach_vmas_to_be_unmapped()` 完成这项工作（下文将介绍）。如果它返回 `true`，就表示不再需要持有 `struct mm_struct->mmap_lock` 信号量的写锁，因此将其降级为读锁。

<!-- src: P0328-05 -->
最后，通过 `unmap_region()` 使 TLB 条目失效、扣减引用计数，并可能释放底层物理页（此过程详见 7.1.1 节）；然后调用 `remove_vma_list()` 更新统计信息和已计入内存用量的数值（稍后将考察）。

<!-- src: P0328-06; extractor merged introductory sentence into code fence -->
清单 5-29 展示了 `detach_vmas_to_be_unmapped()`。

<!-- src: P0328-07; Listing 5-29 begins; exact extracted source code -->

```text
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

<!-- page: 329 -->

<!-- src: P0329-01; Listing 5-29 continuation; exact extracted source code -->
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
```

<!-- src: P0329-02 -->
清单 5-29：`mm/mmap.c` 中的 `detach_vmas_to_be_unmapped()`。

<!-- src: P0329-03 -->
首先确定“插入点”，即移除这些 VMA 后必须更新的指针。如果被移除范围并非从进程地址空间的最前端开始，这个指针就指向前一个 VMA 的 `struct vm_area_struct->vm_next` 字段；否则，它指向 `struct mm_struct->mmap` 字段，也就是地址空间中 VMA 链表的起点。

<!-- src: P0329-04 -->
随后开始拆离范围内的 VMA：把第一个 VMA 的 `vm_prev` 设为 `NULL`，并通过 `tail_vma` 跟踪范围内的最后一个 VMA，以便最终也把它的 `vm_next` 设为 `NULL`。

<!-- src: P0329-05 -->
然后遍历该范围内的每个 VMA，通过 `vma_rb_erase()` 将其从进程地址空间的红黑树中移除（更多内容见 4.4.4 节），并递减地址空间的 `map_count`。

<!-- src: P0329-06 -->
完成后，把紧接在已移除范围之后的 VMA 放入插入点，更新与红黑树关联的间隙元数据，并把尾部 VMA 与树的其余部分隔离。

<!-- src: P0329-07 -->
至此，这些 VMA 已从红黑树和 VMA 链表中移除，实际上不再存在。因此，通过 `vmacache_invalidate()` 使 VMA 缓存失效（更多内容见 4.4.5.1 节）。

<!-- src: P0329-08; sentence continues on next physical page -->
最后判断能否把 `struct mm_struct->mmap_lock` 信号量的写锁降级为读锁：如果紧接在被移除范围之后的 VMA 是向下增长的栈，或者之前的 VMA 是向上增长的栈，就不降级。因为这类栈可能改变其 `vm_start`（向下增长时）或 `vm_end`（向上增长时），从而可能

<!-- page: 330 -->

<!-- src: P0330-01; continuation of P0329-08; extractor marked ordinary text as heading -->
意外访问尚未因被移除范围而失效的 TLB 缓存条目。

<!-- src: P0330-02; extractor marked ordinary introductory sentence as heading -->
最后，考察清单 5-30 所示的 `remove_vma_list()`。

<!-- src: P0330-03; exact extracted source code -->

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
```

<!-- src: P0330-04 -->
清单 5-30：`mm/mmap.c` 中的 `remove_vma_list()`。

<!-- src: P0330-05 -->
首先通过 `update_hiwater_vm()` 更新 `struct mm_struct->hiwater_vm` 统计值（因为接下来要降低 `total_vm`，必须确保高水位值保持一致）。

<!-- src: P0330-06 -->
然后，对每个待移除 VMA，通过 `vm_stat_account()` 更新 `mm_struct` 的 `exec_vm`、`stack_vm` 和 `data_vm` 统计值；对实际需要计入内存用量的 VMA，统计其应计入的页数。最后通过 `remove_vma()` 关闭并释放每个 `struct vm_area_struct` 对象（稍后考察此函数）。

<!-- src: P0330-07 -->
处理完所有 VMA 后，通过 `vm_unacct_memory()` 更新每 CPU 的 `Committed_AS` 统计值；如果指定了 `CONFIG_DEBUG_VM_RB`，还通过 `validate_mm()` 验证进程地址空间。

<!-- src: P0330-08; extractor marked ordinary introductory sentence as heading -->
清单 5-31 展示了 `remove_vma()`。

<!-- src: P0330-09; Listing 5-31 begins; exact source code -->
```text
134  /*
135   * Close a vm structure and free it, returning the next.
136   */
137  static struct vm_area_struct *remove_vma(struct vm_area_struct *vma)
138  {
139          struct vm_area_struct *next = vma->vm_next;
```


<!-- page: 331 -->

<!-- src: P0331-01; Listing 5-31 continuation; exact source code -->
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
```

<!-- src: P0331-02 -->
清单 5-31：`mm/mmap.c` 中的 `remove_vma()`。

<!-- src: P0331-03 -->
如果 VMA 以文件为后备，而文件系统指定了移除 VMA 时应调用的 `close` 函数，就调用该函数。同样，如果这个 VMA 关联了一个 `struct file` 对象，就降低其引用计数；任何关联的 NUMA 内存策略的引用计数也会降低。最后通过 `vm_area_free()` 释放 VMA 本身（见清单 5-45）。

<!-- src: P0331-04 -->
## 5.1 VMA 合并与拆分

<!-- src: P0331-05 -->
### 5.1.1 VMA 合并

<!-- src: P0331-06 -->
由 `struct vm_area_struct`（VMA）表示的用户态虚拟内存区域，既按其内存位置区分，也按其属性区分（属性由 `can_vma_merge_before()` 和 `can_vma_merge_after()` 判定；下文将考察这两个函数）。当通过 `mmap()`、`mremap()` 或 `brk()` 系统调用映射或重新映射 VMA，或者通过 `mprotect()` 等方式改变其属性时，它们可能可以合并。合并操作由 `vma_merge()` 执行，调用时须持有 `struct mm_struct->mmap_lock` 信号量的写锁。其主要*参数如下：

<!-- src: P0331-07 -->
- `mm`：与进程关联的 `mm_struct`。

<!-- src: P0331-08 -->
- `prev`：紧邻待合并虚拟范围之前的 VMA（如果插入的 VMA 将成为地址空间中的第一个 VMA，则为 `NULL`）。

<!-- src: P0331-09 -->
- `addr`：将被插入地址空间的 VMA 的第一个地址，或者将改变属性的范围的第一个地址。

<!-- src: P0331-10 -->
- `end`：该范围不包含的上界（即位于范围之上、却不属于该范围的第一个虚拟地址）。

<!-- src: P0331-11 -->
- `vm_flags`：待合并区域的 VMA 标志。

<!-- src: P0331-12 -->
共有八种可能发生合并的情形（其中 `prev`、`area` 和 `next` 分别表示前一个、相邻的和后一个 VMA）：

<!-- src: P0331-13 -->
1. 新映射，合并两侧：`prev->vm_end` 等于 `addr`，`end` 等于 `next->vm_start`，且两侧都可以合并。

<!-- src: P0331-14; footnote * -->
*还有其他参数，下文详细考察此函数时会介绍。

<!-- page: 332 -->

<!-- src: P0332-01 -->
2. 新映射，合并前一个：`prev->vm_end` 等于 `addr`，且 `prev` 可以合并。

<!-- src: P0332-02 -->
3. 新映射，合并后一个：`end` 等于 `next->vm_start`，且 `next` 可以合并。

<!-- src: P0332-03 -->
4. 调整映射，合并后一个并缩小前一个：`addr` 等于 `area->vm_start`，`end` 同时等于 `prev->vm_end` 和 `next->vm_start`，但只有 `next` 可以合并。

<!-- src: P0332-04 -->
5. 调整映射，合并前一个并缩小当前 VMA：`addr` 同时等于 `area->vm_start` 和 `prev->vm_end`，但只有 `prev` 可以合并。

<!-- src: P0332-05 -->
6. 调整映射，合并两侧：`addr` 同时等于 `area->vm_start` 和 `prev->vm_end`，`end` 等于 `next->vm_start`，且 `prev` 和 `next` 都可以合并。

<!-- src: P0332-06 -->
7. 调整映射，合并前一个：`addr` 同时等于 `area->vm_start` 和 `prev->vm_end`，`end` 等于 `area->vm_end`，且只有 `prev` 可以合并。

<!-- src: P0332-07 -->
8. 调整映射，合并后一个：`addr` 等于 `area->vm_start`，`end` 等于 `next->vm_start`，且只有 `next` 可以合并。

<!-- src: P0332-08 -->
图 5-4 将这些情形可视化。

<!-- page: 333 -->

<!-- src: P0333-01; diagram labels, arrows and shaded ranges preserved in snapshot -->
图 5-4 依次画出前述八种情形：新映射合并两侧、前侧或后侧，以及调整映射时合并后侧／前侧／两侧并相应缩小原 VMA；灰色区域、箭头与虚线边界的具体位置见原图。

![PDF 第 333 页图 5-4 原页快照](../images/page-0333-vector-snapshot.png)

<!-- src: P0333-02 -->
**图 5-4：`vma_merge()` 的合并情形**

<!-- src: P0333-03 -->
代码中会按上述编号明确引用每一种情形。注意，输入范围只是指定我们尝试让现有 VMA 扩展并覆盖的区域：它可能跨越一片未映射的内存“空洞”（情形 1–3），也可能是在调整现有 VMA 的属性后形成的范围（情形 4–8）。

<!-- src: P0333-04 -->
VMA 合并由 `vma_merge()` 执行。省去不在讨论范围内的 userfaultfd 逻辑，它由以下函数调用：

<!-- page: 334 -->

<!-- src: P0334-01 -->
- `mmap_region()`：通过 `mmap()` 首次映射内存时，尝试扩展现有 VMA 来覆盖新映射的范围。这样无须分配新的 VMA，并维持紧邻的两个 VMA 必须具有不同属性这一不变式（情形 1–3）。

<!-- src: P0334-02 -->
- `do_brk_flags()`：与 `mmap()` 情形相似，如果可能，就尝试把映射范围并入现有 VMA，而非分配新的 VMA（情形 1–3）。

<!-- src: P0334-03 -->
- `copy_vma()`：由 `remap()` 用来把 VMA 复制到新位置。它判断这个新的 VMA 能否与迁移后位置的 VMA 合并（情形 1–3）。

<!-- src: P0334-04 -->
- `mprotect_fixup()`：由 `mprotect()` 用来改变 VMA 某部分的保护标志。它尝试把新调整的内存范围与相邻 VMA 合并；如果不能合并，就拆分现有 VMA（情形 4–8）。

<!-- src: P0334-05 -->
- `madvise_update_vma()`：在 VMA 标志可能发生变化的情形下由 `madvise()` 调用，此时必须尝试将现有 VMA 与相邻 VMA 合并；若不能合并，就拆分现有 VMA（情形 4–8）。

<!-- src: P0334-06 -->
- `mlock_fixup()`：当 `mlock()` 系统调用可能使 `VM_LOCKED` 标志被设置或清除时（通过 `apply_vma_lock_flags()` 或 `apply_mlockall_flags()`），必须尝试将调整后的范围与相邻 VMA 合并，否则就拆分调整后的区域（情形 4–8）。

<!-- src: P0334-07 -->
- `mbind_range()`：VMA 的属性部分取决于其 NUMA 内存策略（关于 NUMA 的整体介绍见 NUMA 章节）。因此，调用 `mbind()` 系统调用时，与其他调整 VMA 的情形一样，必须检查能否将调整后的区域与相邻 VMA 合并；不能合并就必须拆分（情形 4–8）。

<!-- src: P0334-08 -->
对于调整映射的函数（即指定的地址范围跨越一个现有 VMA），这里有个重要的细节：输入地址 `addr` 要么等于某个 VMA 的 `va_start`（此 VMA 称为 `area`），这时 `prev` 是被跨越 VMA 之前的 VMA；要么 `addr` 带有偏移，此时 `prev` 指向被跨越的那个 VMA，而且只可能在情形 4 中合并。

<!-- src: P0334-09 -->
已经看过各类合并情形，接下来考察清单 5-32 所示的 `vma_merge()` 函数本身。

<!-- src: P0334-10; Listing 5-32 begins; exact source code -->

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

<!-- src: P0335-01; Listing 5-32 continuation; exact extracted source code -->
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

<!-- src: P0336-01; Listing 5-32 final lines; exact source code -->
```text
1176                                           end, prev->vm_pgoff, NULL, prev);
1177                  if (err)
1178                          return NULL;
1179                  khugepaged_enter_vma(prev, vm_flags);
1180                  return prev;
1181           }
```

<!-- src: P0336-02 -->
清单 5-32：`mm/mmap.c` 中 `vma_merge()` 的开头及与前驱合并的部分。

<!-- src: P0336-03 -->
注意，此函数的调用者会持有 `struct mm_struct->mmap_lock` 写锁。调用者保证 `addr` 和 `end` 指定的地址范围满足以下条件之一：

<!-- src: P0336-04 -->
- `addr` 至 `end` 跨越一片空洞，即未映射的内存（若可合并，则属于情形 1–3）。

<!-- src: P0336-05 -->
- `addr` 至 `end` 跨越 `prev` 的一部分（如果 `end` 等于 `prev->end`，且另一个 VMA 紧邻其后，则可能属于情形 4）。

<!-- src: P0336-06 -->
- 其他所有情形下，`addr` 等于 `area->vm_start`（若可合并，则属于情形 5–8）。

<!-- src: P0336-07 -->
我们通过 `vma_next()` 取得 `prev` 后面的 VMA。如果 `prev` 为 `NULL`（表示输入内存范围跨越地址空间中的第一个 VMA，或第一个 VMA 之前的内存空洞），该函数就通过 `mm_struct->mmap` 取得第一个 VMA。

<!-- src: P0336-08 -->
随后把 `area` 设为这个 VMA；只有当 `addr` 和 `end` 跨越整个 `area` VMA 时，才把 `next` 更新为它后面的 VMA（情形 6–8）。

<!-- src: P0336-09 -->
最后，在检查能否合并之前，先断言几项基本条件：如果输入的 `addr` 起于 `prev` 之前、`end` 超过 `area->vm_end`，或者 `addr` 和 `end` 根本不构成有效的内存范围，就说明出了严重问题。

<!-- src: P0336-10 -->
首先检查能否与 `prev` 合并，这涵盖情形 1、2、5–7。`prev` 的一般合并条件之一由 `mpol_equal()` 判定，它检查 NUMA 内存策略是否相同（更多内容见 NUMA 章节）；其余合并条件交由 `can_vma_merge_after()` 检查。

<!-- src: P0336-11 -->
接着，需要区分情形 1 和 6（同时合并 `prev` 与 `next`）和其他情形：以同样方式检查 `next` 是否可合并，即检查内存策略与其他合并条件，不过这次使用 `can_vma_merge_before()`。

<!-- src: P0336-12 -->
一个不同之处是，还通过 `is_mergeable_anon_vma()` 检查 `prev` 与 `next` 的 `struct anon_vma` 是否可合并。稍后会详细考察这个函数（关于 `anon_vma` 对象和反向映射，可参阅第 7 章）；当 `prev` 和 `next` 都被判定可与输入地址范围合并时，这是一项仍不能保证二者彼此兼容的唯一条件。

<!-- src: P0336-13 -->
最后，实际的合并工作交给 `__vma_adjust()`。稍后会考察这个函数及其参数设置方式。

<!-- page: 337 -->

<!-- src: P0337-01 -->
如果调整时发生错误，就返回 `NULL`，表示无法合并；否则，因为地址范围已经并入 `prev`，便返回 `prev` 作为新合并的 VMA。

<!-- src: P0337-02; extractor marked ordinary introductory sentence as heading -->
清单 5-33 展示不能与 `prev` 合并的情形。

<!-- src: P0337-03; exact extracted source code -->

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
```

<!-- src: P0337-04 -->
清单 5-33：`mm/mmap.c` 中的 `vma_merge()`，仅与后继合并。

<!-- src: P0337-05 -->
首先像前面一样检查能否与 `next` 合并，只是这里不再执行额外的 `is_mergeable_anon_vma()` 检查。如果不能合并，就根本不可能发生合并，于是返回 `NULL` 表示这一结果。

<!-- src: P0337-06 -->
否则，检查地址范围是否跨越 `prev` 的末端（情形 4）。如果是，就返回 `area`；它已与 `next` 合并，构成一个由 `prev` 末端切出的部分与整个 `next` 组成的新 VMA。

<!-- src: P0337-07 -->
其他情况下，情形 3 中 `area` 已经被赋值为 `next`；情形 8 中则会移除 `area`，并调整 `next` 使其包住 `area`。因此两种情况下都返回 `next`。

<!-- page: 338 -->

<!-- src: P0338-01; extractor marked ordinary paragraph as heading -->
两种情况下，实际的调整工作仍由 `__vma_adjust()` 完成；5.1.3 节将考察这个函数。

<!-- src: P0338-02 -->
### 5.1.2 合并条件

<!-- src: P0338-03 -->
确认 VMA 彼此相邻后，就要判断它们能否合并：检查候选 VMA 能否接在 `prev` 后面时使用 `can_vma_merge_after()`；检查它能否放在 `next` 前面时使用 `can_vma_merge_before()`。清单 5-34 展示了前者。

<!-- src: P0338-04; exact extracted source code -->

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
```

<!-- src: P0338-05 -->
清单 5-34：`mm/mmap.c` 中的 `can_vma_merge_after()`。

<!-- src: P0338-06 -->
它把主要工作交给辅助函数 `is_mergeable_vma()` 和 `is_mergeable_anon_vma()`；稍后将考察这两个函数。

<!-- src: P0338-07 -->
除这些检查外，还进行最后一项检查：候选 VMA 的虚拟页偏移必须等于作为 `vma` 传入的前一个 VMA 的虚拟页偏移。

<!-- src: P0338-08 -->
`can_vma_merge_before()` 与之类似，但 `vm_pgoff` 检查更简单，因为只需检查两者是否相等，如清单 5-35 所示。

<!-- src: P0338-09; Listing 5-35 begins; exact source code -->
```text
1029 /*
1030   * Return true if we can merge this (vm_flags,anon_vma,file,vm_pgoff)
1031   * in front of (at a lower virtual address and file offset than) the vma.
```


<!-- page: 339 -->

<!-- src: P0339-01; Listing 5-35 continuation; exact extracted source code -->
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
```

<!-- src: P0339-02 -->
清单 5-35：`mm/mmap.c` 中的 `can_vma_merge_before()`。

<!-- src: P0339-03 -->
VMA 能否合并，从根本上由清单 5-36 所示的谓词函数 `is_mergeable_vma()` 判定。

<!-- src: P0339-04; Listing 5-36 begins; exact extracted source code -->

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

<!-- src: P0340-01; Listing 5-36 continuation; exact source code -->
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
```

<!-- src: P0340-02 -->
清单 5-36：`mm/mmap.c` 中的 `is_mergeable_vma()`。

<!-- src: P0340-03 -->
注意，这项检查本质上是在判断两个 VMA 是否实际上相同。我们在每个 VMA 中维护这些状态，以便用尽可能少的空间描述虚拟内存范围；这也是一开始就合并相同 VMA 的原因。

<!-- src: P0340-04 -->
逐一考察这些条件（略去不在讨论范围内的 userfaultfd 处理）：

<!-- src: P0340-05 -->
1. `vm_flags` 必须相同，但排除 `VM_SOFTDIRTY`。正如注释所述，如果仅因为这一标志不同，就把其他方面相同的 VMA 分开，所增加的内存压力并不值得。例如，最初在 `mmap_region()` 或 `do_brk_flags()` 中映射内存时，都会无条件设置 `VM_SOFTDIRTY`，因此这一标志仍能得到正确维护。

<!-- src: P0340-06 -->
2. `vm_file`：如果以文件为后备，VMA 必须由同一个文件提供后备。

<!-- src: P0340-07 -->
3. `vm_ops->close`：如果提供了 VMA 操作（即非匿名映射），存在 `close()` 处理程序就意味着，正如注释指出的，实现它的驱动程序很可能为每个 VMA 维护独立状态，因此合并并不安全。如果指定了该函数，`remove_vma()` 会调用它；`remove_vma()` 最终会在解除映射或拆除进程内存时被调用。

<!-- src: P0340-08 -->
4. `anon_vma_name`：匿名 VMA 在区域用于特定目的时可以被专门命名，例如栈、堆；这些名称在 `/proc/$pid/maps` 和 `/proc/$pid/smaps` 中显示于方括号内。显然，名称不同的匿名 VMA 不能互相合并。

<!-- src: P0340-09 -->
最后，还通过 `is_mergeable_anon_vma()`（见清单 7-19）专门检查各 VMA 关联的反向映射 `struct anon_vma` 对象（见第 7 章）是否等价。反向映射的 7.0.11 节将详细讨论这一点。

<!-- src: P0340-10 -->
### 5.1.3 VMA 调整

<!-- src: P0340-11 -->
`__vma_adjust()` 函数的参数设置如表 5-1 所示。

<!-- page: 341 -->

<!-- src: P0341-01 -->
**表 5-1：`__vma_adjust()` 的参数**

<!-- src: P0341-02; table reconstructed from PDF page image -->
| 参数 | 情形 1 | 情形 2 | 情形 3 | 情形 4 | 情形 5 | 情形 6 | 情形 7 | 情形 8 |
|---|---|---|---|---|---|---|---|---|
| `vma` | `prev` | `prev` | `next` | `prev` | `prev` | `prev` | `prev` | `area` |
| `start` | `prev->vm_start` | `prev->vm_start` | `addr` | `prev->vm_start` | `prev->vm_start` | `prev->vm_start` | `prev->vm_start` | `addr` |
| `end` | `next->vm_end` | `end` | `next->vm_end` | `addr` | `end` | `next->vm_end` | `area->vm_end` | `next->vm_end` |
| `pgoff` | `prev->vm_pgoff` | `prev->vm_pgoff` | * | `prev->vm_pgoff` | `prev->vm_pgoff` | `prev->vm_pgoff` | `prev->vm_pgoff` | * |
| `insert` | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` |
| `expand` | `prev` | `prev` | `next` | `prev` | `prev` | `prev` | `prev` | `next` |

*：`next->vm_pgoff - (end - addr) >> PAGE_SHIFT`。

![PDF 第 341 页表 5-1 原页快照](../images/page-0341-vector-snapshot.png)

<!-- src: P0341-03 -->
逐个考察各参数：

<!-- src: P0341-04 -->
- `vma`：将被调整、成为新合并 VMA 的那个 VMA。

<!-- src: P0341-05 -->
- `start`：新合并映射的起始地址（即合并后 VMA 的 `vm_start`）。

<!-- src: P0341-06 -->
- `end`：新合并映射不包含的上界（即合并后 VMA 的 `vm_end`）。

<!-- src: P0341-07 -->
- `pgoff`：合并后 VMA 的 `vm_pgoff`。

<!-- src: P0341-08 -->
- `insert`：待插入的 VMA。合并逻辑中不使用。

<!-- src: P0341-09 -->
- `expand`：为得到新合并 VMA 而向前或向后扩展的 VMA。

<!-- src: P0341-10 -->
`__vma_adjust()` 函数非常庞大，因此分段考察（省去不在讨论范围内的 uprobe 和大页处理）。

<!-- src: P0341-11 -->
首先判断如何处理 `vma` 后面的 VMA，针对的是不插入 VMA 的情形（即合并情形）。先看清单 5-37 中的代码，再尽可能把它梳理清楚。

<!-- src: P0341-12; Listing 5-37 begins; exact extracted source code -->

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

<!-- page: 342 -->

<!-- src: P0342-01; Listing 5-37 continuation; exact extracted source code -->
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

<!-- src: P0343-01; Listing 5-37 continuation; exact extracted source code -->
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
```

<!-- src: P0343-02 -->
清单 5-37：`mm/mmap.c` 中的 `__vma_adjust()` 初始化。

<!-- src: P0343-03 -->
这个函数声明了以下局部变量。令人烦恼的是，`next` 在这里声明，且在某些情形下不同于 `vma_merge()` 中的 `next`；以下所有说明里的 `next` 都指 `__vma_adjust()` 中的 `next`：

<!-- src: P0343-04 -->
- `next`：紧接在 `vma` 之后的 VMA（务必注意，它不总是等于 `vma_merge()` 中声明的 `next`；下文会说明）。

<!-- src: P0343-05 -->
- `adjust_next`：`next->vm_start` 需要偏移的字节数（情形 4 中减小该值，情形 5 中增大该值）；同时，`next->vm_pgoff` 中的页偏移增量也作相应调整。它只与情形 4 和 5 有关。

<!-- src: P0343-06 -->
- `remove_next` 表示以下情形：

<!-- src: P0343-07 -->
  - `0`：不会移除 VMA（情形 2–5）。

<!-- src: P0343-08 -->
  - `1`：移除 `next`（情形 1、7）。

<!-- src: P0343-09 -->
  - `2`：移除 `next` 和 `next->vm_next`（情形 6）。

<!-- src: P0343-10; sentence continues on next physical page -->
  - `3`：`vma` 与 `next` 已交换。原先的 `next` 将被

<!-- page: 344 -->

<!-- src: P0344-01; continuation of P0343-10; extractor marked ordinary text as heading -->
移除（情形 8）。

<!-- src: P0344-02 -->
这里的逻辑相当繁复且容易混淆：`next` 与 `vma_merge()` 中的 `next` 定义不同，而且在情形 8 中还要交换 `vma` 与 `next`，更增加了理解难度。

<!-- src: P0344-03 -->
理解这段代码时，最好不断回看图 5-4，因为代码（因而本书）会反复引用带编号的情形。

<!-- src: P0344-04 -->
为便于理解，来看图 5-1 的一个扩展版本：去掉始终为 `NULL` 的 `insert` 参数和 `pgoff`，增加 `next`、`adjust_next` 和 `remove_next`。注意，情形 8 中 `vma` 与 `next` 已交换；表中展示交换后的状态。见表 5-2。

<!-- src: P0344-05 -->
**表 5-2：`__vma_adjust()` 的内部变量（相对于 `vma_merge()`）**

<!-- src: P0344-06; table reconstructed from PDF page image -->
| 变量 | 情形 1 | 情形 2 | 情形 3 | 情形 4 | 情形 5 | 情形 6 | 情形 7 | 情形 8 |
|---|---|---|---|---|---|---|---|---|
| `vma` | `prev` | `prev` | `next` | `prev` | `prev` | `prev` | `prev` | `next` * |
| 内部 `next` | `next` | `next` | `next->vm_next` | `next` | `area` | `area` | `area` | `area` * |
| `adjust_next` | `0` | `0` | `0` | ** | † | `0` | `0` | `0` |
| `remove_next` | `1` | `0` | `0` | `0` | `0` | `2` | `1` | `3` |
| `start` | `prev->vm_start` | `prev->vm_start` | `addr` | `prev->vm_start` | `prev->vm_start` | `prev->vm_start` | `prev->vm_start` | `addr` |
| `end` | `next->vm_end` | `end` | `next->vm_end` | `addr` | `end` | `next->vm_end` ‡ | `area->vm_end` | `next->vm_end` |
| `expand` | `prev` | `prev` | `next` | `prev` | `prev` | `prev` | `prev` | `next` |
| `exporter` | `next` | `NULL` | `NULL` | `prev` | `area` | `area` †† | `area` | `area` |
| `importer` | `prev` | `NULL` | `NULL` | `next` | `prev` | `prev` | `prev` | `next` |

![PDF 第 344 页表 5-2 原页快照](../images/page-0344-vector-snapshot.png)

<!-- src: P0344-07 -->
注意，表中对 `next` 的引用，指的是 `vma_merge()` 中声明的 `next`。

<!-- src: P0344-08 -->
图例：

<!-- src: P0344-09 -->
- `*`，情形 8：表示 `vma`（原先为 `area`）和 `next`（原先为 `next`）参数已经交换。

<!-- src: P0344-10 -->
- `**`，情形 4：负值 `addr - prev->vm_end` 表示必须将 `next->vm_start` 偏移多少字节，才能扩展 `next` VMA；`next->vm_pgoff` 也随之更新。

<!-- src: P0344-11 -->
- `†`，情形 5：正值 `end - area->vm_start` 表示必须将 `area->vm_start` 偏移（即缩小）多少字节，才能容纳扩展后的 `prev` VMA；`next->vm_pgoff` 也随之更新。

<!-- src: P0344-12 -->
- `‡`，情形 6：操作分两轮完成，第一轮将 `end` 设为 `area->vm_end`，第二轮设为 `next->vm_end`。

<!-- src: P0344-13 -->
- `††`，情形 6：如果 `area` 没有 `anon_vma` 字段，就把 `exporter` 设为 `next`。

<!-- src: P0344-14 -->
上述代码的目的是在没有发生插入（合并就是这种情况）、且内部 `next` 值不为 `NULL` 时，初始化这些值。

<!-- src: P0344-15 -->
`exporter` 和 `importer` 变量用于处理清单 5-38 所示的一种边缘情况。

<!-- src: P0344-16; Listing 5-38 begins; exact source code -->
```text
781                    /*
782                   * Easily overlooked: when mprotect shifts the boundary,
```


<!-- page: 345 -->

<!-- src: P0345-01; Listing 5-38 continuation; exact source code -->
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
```

<!-- src: P0345-02 -->
清单 5-38：`mm/mmap.c` 中的 `__vma_adjust()` 的 `importer`／`exporter` 处理。

<!-- src: P0345-03 -->
这确保 `struct anon_vma` 对象的状态从合并来源（`exporter`）传播到合并目标（`importer`）。关于这些对象及其与反向映射的关系，见第 7 章。

<!-- src: P0345-04 -->
既然已经确定了 VMA 调整的初始状态，现在可以执行主要工作，如清单 5-39 所示。

<!-- src: P0345-05; Listing 5-39 begins; exact extracted source code -->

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

<!-- src: P0346-01; Listing 5-39 continuation; exact extracted source code -->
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
```

<!-- src: P0346-02 -->
清单 5-39：`mm/mmap.c` 中的 `__vma_adjust()` VMA 更新。

<!-- src: P0346-03 -->
这段代码以 `again` 标签开头；情形 6 用它分多轮合并前一个和后一个 VMA。

<!-- src: P0346-04; extractor marked ordinary introductory sentence as heading -->
下面来看这里发生了什么：

<!-- src: P0346-05 -->
- 如果 `vma` 以文件为后备，就把文件的 `struct address_space` 页缓存对象赋给 `mapping`，把 VMA 区间树的根赋给 `root`，然后通过 `i_mmap_lock_write()` 获取该对象的锁（即对 `mapping->i_mmap_rwsem` 信号量加写锁）。如果这里是插入而非合并，还会处理某些体系结构的一种边缘情况。

<!-- src: P0346-06; list item continues on next physical page -->
- 调整 VMA 时，必须重建与其关联的区间树；在页簇与 VMA 的反向映射中，这些树用于从页簇查找 VMA（详见第 7 章）。这是必要的，因为这些树以即将改变的 `vm_start` 为键。`struct anon_vma` 对象跟踪匿名映射，因此

<!-- page: 347 -->

<!-- src: P0347-01; continuation of P0346-06 -->
在调整之前，我们通过 `anon_vma_interval_tree_pre_update_vma()` 从 `anon_vma` 区间树中移除所有相关条目。还通过 `anon_vma_lock_write()` 获取该树的写锁；该树用于处理派生进程的写时复制映射。如果此前代码设置了 `adjust_next`，表示内部的 `next` VMA 也将被调整，就对它执行同样操作。还有一个边缘情况：`vma` 没有目标 `anon_vma` 对象，但 `adjust_next` 表示内部 `next` VMA 将被更新，并且后者有非空 `anon_vma`。此时把 `anon_vma` 设为该对象。

<!-- src: P0347-02 -->
- 同样，对于文件后备 VMA 关联的 `address_space` 页缓存对象，也必须执行相应操作（注意，`MAP_PRIVATE` 映射可能同时存在于两棵区间树中）。这通过 `vma_interval_tree_remove()`* 完成。与匿名映射情形相似，如果 `adjust_next` 非零，也对内部的 `next` VMA 执行同样操作。

<!-- src: P0347-03 -->
- 此时实际修改 `vma`：如果更新了 `vm_start`，就设置 `start_changed`；如果改变了 `vm_end`，同样设置 `end_changed`。还会更新 `vm_pgoff`。

<!-- src: P0347-04 -->
- 如果设置了 `adjust_next`，就直接给 `next->vm_start` 和 `next->vm_pgoff` 加上相应偏移量，完成该调整。

<!-- src: P0347-05 -->
- 最后，把 `vma` 重新插入页缓存的 `struct address_space` 对象的 `i_mmap` 区间树；如果 `adjust_next` 表示还要调整 `next`，也将它重新插入。

<!-- src: P0347-06 -->
注意，代码中零散出现的 `*dcache*()` 函数用于某些体系结构：当映射改变时，它们要求手动更新硬件缓存。x86-64 不需要这样做，因此这里不讨论；不过，这也影响了代码中某些操作的先后顺序。

<!-- src: P0347-07 -->
这一过程完成后，按清单 5-40 处理 VMA 移除或（非合并情况下的）插入。

<!-- src: P0347-08; Listing 5-40 begins; exact extracted source code -->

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

<!-- src: P0347-09; footnote * -->
*注意，这个函数由 `mm/interval_tree.c` 中的 `INTERVAL_TREE_DEFINE()` 宏生成。


<!-- page: 348 -->

<!-- src: P0348-01; Listing 5-40 continuation; exact extracted source code -->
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
```

<!-- src: P0348-02 -->
清单 5-40：`mm/mmap.c` 中的 `__vma_adjust()` VMA 移除／插入。

<!-- src: P0348-03; extractor marked ordinary introductory sentence as heading -->
我们通过 `__vma_unlink()` 实际移除 `next` VMA*，如清单 5-41 所示。

<!-- src: P0348-04; Listing 5-41 begins; exact source code -->
```text
682  static __always_inline void __vma_unlink(struct mm_struct *mm,
683                                                  struct vm_area_struct *vma,
```

<!-- src: P0348-05; footnote * -->
*注意，当 `remove_next` 等于 3（即交换了 `vma` 与 `next` 参数的情形 8）时，特殊处理会改变传给 `ignore` 参数的值；它只有在指定 `CONFIG_DEBUG_VM_RB` 时才有意义。


<!-- page: 349 -->

<!-- src: P0349-01; Listing 5-41 continuation; exact source code -->
```text
684                                                  struct vm_area_struct *ignore)
685  {
686          vma_rb_erase_ignore(vma, &mm->mm_rb, ignore);
687          __vma_unlink_list(mm, vma);
688          /* Kill the cache */
689          vmacache_invalidate(mm);
690  }
```

<!-- src: P0349-02 -->
清单 5-41：`mm/mmap.c` 中的 `__vma_unlink()`。

<!-- src: P0349-03 -->
`vma_rb_erase_ignore()` 调用最终通过 `__vma_rb_erase()` 从 VMA 红黑树中移除该 VMA。`vmacache_invalidate()` 使当前 VMA 缓存失效，`__vma_unlink_list()` 则将 VMA 从链表中移除，如清单 5-42 所示。

<!-- src: P0349-04; exact source code -->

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

<!-- src: P0349-05 -->
清单 5-42：`mm/util.c` 中的 `__vma_unlink_list()`。

<!-- src: P0349-06 -->
这段代码正确处理 `vm_next` 或 `vm_prev` 为 `NULL` 的情况。如果 VMA 映射了文件，就通过 `__remove_shared_vm_struct()` 将它从区间树中移除，如清单 7-82 所示。

<!-- src: P0349-07; exact source code -->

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
```

<!-- src: P0349-08 -->
清单 5-43：`mm/mmap.c` 中的 `__remove_shared_vm_struct()`。

<!-- page: 350 -->

<!-- src: P0350-01 -->
`*dcache*()` 操作用于映射发生变化时需要手动维护数据缓存的体系结构；在 x86-64 等体系结构上，它们不起作用。调用 `mapping_unmap_writable()` 是为了跟踪页缓存对象的可写映射（假定任何共享映射都可能随时被写入*）。

<!-- src: P0350-02; extractor misclassified ordinary paragraph as code -->
真正从 `struct address_space->i_mmap` 区间树移除 VMA 的操作由 `vma_interval_tree_remove()` 完成。

<!-- src: P0350-03 -->
如果操作是插入而非合并，就改为调用 `__insert_vm_struct()`。在 5.1.4 节讨论 VMA 拆分时会考察此函数。

<!-- src: P0350-04 -->
如果既不移除也不插入 VMA，就执行一些记账更新：`vma_gap_update()` 利用内核通用的增强型红黑树代码，更新用于跟踪 VMA 与最近子树 VMA 之间间隙的内部状态；必要时还更新 `struct mm_struct->highest_vm_end` 字段。

<!-- src: P0350-05 -->
最后，如果更新了 `struct anon_vma` 对象，就通过 `anon_vma_interval_tree_post_update_vma()` 为 `vma` 重新建立区间树链接；若 `adjust_next` 非零，也为 `next` 执行同样操作，然后通过 `anon_vma_unlock_write()` 释放 `anon_vma` 的锁。

<!-- src: P0350-06 -->
最后，如果 `vma` 以文件为后备，还需通过 `i_mmap_unlock_write()` 释放页缓存对象区间树的锁。

<!-- src: P0350-07 -->
完成这里的任何移除操作后，在最终调用 `validate_mm()` 确保 `struct mm_struct` 对象处于有效状态之前，还要执行一些收尾工作，如清单 5-44 所示。

<!-- src: P0350-08; Listing 5-44 begins; exact extracted source code -->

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

<!-- src: P0350-09; footnote * -->
*这一功能主要用于需要缓存维护的体系结构，也用于对通过 `memfd_create()` 创建的 memfd 对象施加写入封印。


<!-- page: 351 -->

<!-- src: P0351-01; Listing 5-44 continuation; exact extracted source code -->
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

<!-- src: P0352-01; Listing 5-44 final lines; exact source code -->
```text
981
982          return 0;
983  }
```

<!-- src: P0352-02 -->
清单 5-44：`mm/mmap.c` 中 `__vma_adjust()` 移除 VMA 后的收尾工作及 VMA 验证。

<!-- src: P0352-03 -->
首先通过 `anon_vma_merge()`，把（现在已经解除链接的）`next` VMA 的 `struct anon_vma` 对象与当前 VMA 的对象合并。关于这些对象和整个反向映射机制，见第 7 章的深入讨论。

<!-- src: P0352-04 -->
递减 `struct mm_struct->map_count`，以反映这个已被移除的 VMA；关联的 NUMA VMA 策略的引用计数也会递减（关于这一点见 NUMA 章节）。最后通过清单 5-45 所示的 `vm_area_free()` 实际释放 VMA。

<!-- src: P0352-05; exact source code -->
```text
484  void vm_area_free(struct vm_area_struct *vma)
485  {
486          free_anon_vma_name(vma);
487          kmem_cache_free(vm_area_cachep, vma);
488  }
```

<!-- src: P0352-06 -->
清单 5-45：`kernel/fork.c` 中的 `vm_area_free()`。

<!-- src: P0352-07 -->
该函数通过 `free_anon_vma_name()` 释放已有的匿名 VMA 名称，再调用 slab 缓存释放函数 `kmem_cache_free()`，释放 VMA 对象本身。

<!-- src: P0352-08 -->
接下来，为处理情形 8（`remove_next` 为 3），代码要做一番周折：在这种情况下，必须确保正确更新内部的 VMA 子树间隙值；稍后的代码会对所有情形分别执行相应更新。

<!-- src: P0352-09 -->
情形 6 中，`remove_next` 为 2，必须跳回 `again` 标签，再执行一轮；同时递减 `remove_next`，标记正在重复处理。

<!-- src: P0352-10 -->
还记得图 5-2（特别是下文图例部分的讨论）吗？第一轮把 `end` 设为 `area->vm_end`，因为 `vma_merge()` 中的内部变量 `next` 实际上被设为 `area`。这里刚刚移除了 `area` VMA，随后将 `end` 重设为 `next->vm_end`；下一轮便把已合并的 `prev` 与 `area` VMA 再与 `next` 合并，如图 5-5 所示。

<!-- page: 353 -->

<!-- src: P0353-01; diagram labels, arrows and shaded ranges preserved in snapshot -->
图 5-5 展示情形 6 的两轮操作：第一轮将 `area` 并入 `prev`，第二轮再把 `next` 并入所得 VMA；图中保留了 `prev`、`area`、`next` 的位置、灰色范围、虚线边界与箭头。

![PDF 第 353 页图 5-5 原页快照](../images/page-0353-vector-snapshot.png)

<!-- src: P0353-02 -->
**图 5-5：情形 6 的两轮操作**

<!-- src: P0353-03 -->
更新 VMA 间隙后（这是前面讨论过的内部实现细节），如果没有指定内部 `next` 变量，还会额外检查：当处理到进程地址空间中的最后一个 VMA 时，确保正确设置 `mm_struct->highest_vm_end` 字段。

<!-- src: P0353-04 -->
最后，仅在定义了 `CONFIG_DEBUG_VM_RB` 时，通过 `validate_mm()` 执行一些完整性检查。

<!-- src: P0353-05 -->
需要注意，上述过程中实际上并没有调整 VMA 在红黑树中的位置（当然，移除或插入 VMA 时除外）。因为边界的这类变化本身不会改变排序，只会改变 VMA 之间的间隙，而间隙已经被我们更新。

<!-- src: P0353-06 -->
### 5.1.4 VMA 拆分

<!-- src: P0353-07 -->
我们已经考察 VMA 如何合并，但还必须考察移除 VMA 的一部分、从而导致 VMA 拆分的情况。

<!-- src: P0353-08 -->
略去不在讨论范围内的 userfaultfd 逻辑，这一操作由以下函数调用：

<!-- src: P0353-09 -->
- `mbind_range()`：通过 `mbind()` 改变一个地址范围内的 NUMA 策略时，视调整范围而定，既可能导致 VMA 拆分，也可能导致合并。

<!-- src: P0353-10 -->
- `mlock_fixup()`：对内存范围执行 `mlock()` 时，同样视锁定或解锁的范围而定，可能拆分或合并。

<!-- src: P0353-11 -->
- `mprotect_fixup()`：对一个地址范围调用 `mprotect()` 时，同样可能需要合并或拆分 VMA，以反映保护属性的变化。

<!-- src: P0353-12 -->
- `madvise_update_vma()`：对一个地址范围执行 `madvise()` 以调整其属性时，可能导致 VMA 拆分。注意，此时调用的是内部函数 `__split_vma()`。

<!-- src: P0353-13 -->
- `__do_munmap()`：解除内存范围的映射时，可能在 VMA 内部产生“空洞”，因此需要拆分 VMA。这里也使用内部函数 `__split_vma()`。

<!-- page: 354 -->

<!-- src: P0354-01 -->
一种实现方式是调用包装函数 `split_vma()`；上述前三种情形使用该函数，如清单 5-46 所示。

<!-- src: P0354-02; exact source code -->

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
```

<!-- src: P0354-03 -->
清单 5-46：`mm/mmap.c` 中的 `split_vma()`。

<!-- src: P0354-04 -->
虽然主要工作交给 `__split_vma()`，这个包装函数还提供了一项有用的检查：对照 `vm.max_map_count` 可调参数，确保拆分不会超过映射数量上限。

<!-- src: P0354-05; extractor marked ordinary introductory sentence as heading -->
清单 5-47 展示了 `__split_vma()`。

<!-- src: P0354-06; Listing 5-47 begins; exact extracted source code -->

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

<!-- src: P0355-01; Listing 5-47 continuation; exact extracted source code -->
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
```

<!-- src: P0355-02 -->
清单 5-47：`mm/mmap.c` 中的 `__split_vma()`。

<!-- src: P0355-03 -->
函数首先检查 `struct vm_area_struct`（VMA）的 `struct vm_operations_struct vm_ops` 字段中是否定义了 `may_split()` 谓词；对于非匿名映射，可能会有这个函数。这给文件系统一个机会来判断是否允许拆分。

<!-- src: P0355-04 -->
接着通过 `vm_area_dup()` 复制 VMA，形成拆分后新增的那份 VMA，如清单 5-48 所示。

<!-- src: P0355-05; Listing 5-48 first line; exact source code -->
```text
465  struct vm_area_struct *vm_area_dup(struct vm_area_struct *orig)
```


<!-- page: 356 -->

<!-- src: P0356-01; Listing 5-48 continuation; exact extracted source code -->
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
```

<!-- src: P0356-02 -->
清单 5-48：`kernel/fork.c` 中的 `vm_area_dup()`。

<!-- src: P0356-03 -->
该函数主要通过赋值复制现有 VMA，但还会重置 `anon_vma_chain` 字段（之后需要把它重新加入链中），并清除 `vm_prev` 和 `vm_next`，为在正确位置重新插入作准备。任何匿名 VMA 名称也会通过 `dup_anon_vma_name()` 复制。

<!-- src: P0356-04; extractor marked ordinary paragraph as heading -->
注意，`vm_rb` 节点条目没有改变；将该 VMA 链入树时，会正确设置它。

<!-- src: P0356-05; extractor marked ordinary paragraph as heading -->
`new_below` 参数决定新复制的 VMA 是从 `addr` 开始，还是在 `addr` 结束，如图 5-6 所示。

<!-- src: P0356-06; diagram labels and layout preserved in snapshot -->
图 5-6 以 `vma->vm_start`、`addr` 和 `vma->vm_end` 为边界：`!new_below` 时，新 VMA 位于 `addr` 右侧，拆分后的原 VMA 位于左侧；`new_below` 时二者的位置相反。

![PDF 第 356 页图 5-6 原页快照](../images/page-0356-vector-snapshot.png)

<!-- src: P0356-07 -->
**图 5-6：拆分 VMA 的两种情形**

<!-- src: P0356-08 -->
随后相应更新新 VMA 的 `vm_start`／`vm_end` 与 `vm_pgoff` 字段。通过 `vma_dup_policy()` 复制 VMA 策略（详见 NUMA 章节），通过 `anon_vma_clone()` 复制 `struct anon_vma` 对象（关于这些对象在反向映射中的作用，见第 7 章）；如果 VMA 以文件为后备，就增加关联 `struct file` 对象的引用计数；如果指定了 `struct vm_operations_struct vm_ops->open()` 回调，也调用它（即非匿名映射希望获知这一事件时）。

<!-- page: 357 -->

<!-- src: P0357-01 -->
完成这些收尾准备后，就可以实际拆分 VMA。清单 5-49 展示了调用 `vma_adjust()` 的方式。

<!-- src: P0357-02; exact source code -->
```text
2581 static inline int vma_adjust(struct vm_area_struct *vma, unsigned long start,
2582          unsigned long end, pgoff_t pgoff, struct vm_area_struct *insert)
2583 {
2584          return __vma_adjust(vma, start, end, pgoff, insert, NULL);
2585 }
```

<!-- src: P0357-03 -->
清单 5-49：`include/linux/mm.h` 中的 `vma_adjust()`。

<!-- src: P0357-04 -->
它最终调用上文 5.1.3 节所述的 `__vma_adjust()`，只是指定了 `insert` 参数，并依据 `new_below` 设置 `start` 和 `end`。

<!-- src: P0357-05 -->
`__vma_adjust()` 的插入版本在调整现有 VMA 的边界后，会调用 `__insert_vm_struct()` 插入新 VMA，如清单 5-50 所示。

<!-- src: P0357-06; exact extracted source code -->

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

<!-- src: P0357-07 -->
清单 5-50：`mm/mmap.c` 中的 `__insert_vm_struct()`。

<!-- src: P0357-08 -->
它通过 `find_vma_links()` 找到待插入 VMA 前面的 VMA，并找到红黑树中的父节点（存于 `rb_parent`）以及新节点应在的位置（存于 `rb_link`）。再用这些值在 `__vma_link()` 中完成链接，并递增 `struct mm_struct->mmap_count` 字段，表示新增了一个 VMA。

<!-- src: P0357-09; extractor marked ordinary introductory sentence as heading -->
清单 5-51 展示了 `__vma_link()`。

<!-- src: P0357-10; Listing 5-51 begins; exact source code -->
```text
636  static void
637  __vma_link(struct mm_struct *mm, struct vm_area_struct *vma,
638          struct vm_area_struct *prev, struct rb_node **rb_link,
639          struct rb_node *rb_parent)
640  {
641          __vma_link_list(mm, vma, prev);
```

<!-- page: 358 -->

<!-- src: P0358-01; Listing 5-51 final lines; exact source code -->
```text
642          __vma_link_rb(mm, vma, rb_link, rb_parent);
643  }
```

<!-- src: P0358-02 -->
清单 5-51：`mm/mmap.c` 中的 `__vma_link()`。

<!-- src: P0358-03 -->
这通过 `__vma_link_list()` 将新 VMA 链入链表，再通过 `__vma_link_rb()` 将其链入红黑树。

<!-- src: P0358-04 -->
最后，如果拆分失败，`__split_vma()` 会执行清理。总体而言，拆分比合并简单得多：每一次拆分都是同一种操作，唯一变化的因素是把新复制的拆分 VMA 放在指定地址之上还是之下。

<!-- page: 359 -->

<!-- src: P0359-01; no book body on this physical page -->

