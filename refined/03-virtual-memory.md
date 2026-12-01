<!-- page: 138 -->

<!-- src: P0138-01..P0138-02; chapter number and spaced heading combined -->
# 第 3 章 虚拟内存

<!-- src: P0138-03 -->
可以说，硬件提供的最重要的内存功能，是完全抽象化内存地址的能力。这构成了现代内存管理的基础：它允许将每个运行中进程的地址空间彼此分离，也允许内核决定各内存范围的权限，以及如何处理无效访问。本章将考察内核如何初始化和管理虚拟内存。

<!-- src: P0138-04 -->
过去，硬件不会限制软件访问机器上所有可用的物理内存。这在多个方面会造成问题：

<!-- src: P0138-05 -->
**稳定性**：程序可以访问任何内存，无论它属于自己、其他程序还是系统。这意味着，如果编程错误导致程序访问了并非预期的内存，就可能造成无法恢复的内存损坏；运气好时系统挂起，运气不好时还会丢失数据，或同时发生这些后果。

<!-- src: P0138-06; item continues on next physical page -->
**复杂性**：加载程序会变得复杂得多。操作系统必须确保将程序装入内存中的某个位置，使它既不与其他程序占用的内存重叠，

<!-- page: 139 -->

<!-- src: P0139-01; continuation of P0138-06 -->
也不与其他程序尚未使用、但以后会使用的内存重叠。

<!-- src: P0139-02 -->
**安全性**：每个进程与其他进程具有同样的权限，可以随意访问数据，无论数据多么敏感；实际上，这意味着程序之间根本不存在安全隔离。

<!-- src: P0139-03 -->
**连续性**：连续内存块是指跨越一段地址范围、其中没有空隙的内存块。如果直接暴露物理内存，取得连续内存块就会成为真正的问题：程序无法控制物理内存布局，碎片化始终是威胁；内存也无法移动，因为任何引用它的程序都持有指向实际内存位置的指针，尝试移动时指针就会失效。合理编写的程序会期望分配到连续内存，因此碎片化引发内存耗尽的可能性就会增大。

<!-- src: P0139-04 -->
**容量**：直接暴露物理内存时，只能访问系统现有的物理内存。这似乎无关紧要，但此时分页等机制无法使用，内存耗尽就会成为严重的系统故障。

<!-- src: P0139-05 -->
在计算机发展史上，人们曾尝试用不同方法解决这些问题，但硬件开发者最终趋同于虚拟内存。

<!-- src: P0139-06 -->
这一概念很简单：不直接暴露物理内存，而是使用虚拟地址，并以页为粒度、按页对齐地将其任意映射到物理地址。一旦建立这种机制，每个进程都可以认为全部内存归自己所有；上述问题也就一举得到解决。

<!-- src: P0139-07 -->
**注意：**这里区分“程序”和“进程”，因为没有虚拟内存时，进程这个概念几乎没有意义。

<!-- src: P0139-08 -->
虚拟内存的概念确实要求将“有特权”的内核代码与“无特权”的用户空间分开：能够将虚拟内存映射到物理内存，就意味着能够访问全部内存，因此只能允许内核执行这种映射。

<!-- src: P0139-09 -->
归根结底，虚拟内存必须得到硬件支持：硬件提供改变虚拟内存映射的能力，并判断当前执行的代码是否有特权（因而是否允许改变映射）。

<!-- src: P0139-10 -->
借助这一机制，内核可以为用户空间进程切换虚拟映射，使每个进程都有独立的虚拟地址空间。内核提供系统调用，以页为粒度向进程地址空间分配内存，从而将获取内存的过程完全抽象化。对内核来说，这包含两个步骤：先分配物理内存，再将它映射进进程。

<!-- src: P0139-11; sentence continues on next physical page -->
当用户空间进程访问未映射的内存或无权访问的内存，或者尝试在某个虚拟内存范围内执行不允许的操作时，

<!-- page: 140 -->

<!-- src: P0140-01; continuation of P0139-11 -->
例如写入只读映射，或在标为不可执行的内存中执行代码，CPU 会产生缺页异常；这是内核可以捕获并响应的一种硬件异常。

<!-- src: P0140-02 -->
进程访问不该访问的任意内存时，内核可以按每位应用程序员都熟悉的方式使它发生段错误。不过，缺页异常还可以用来实现其他有用功能（下列举例并不穷尽）：

<!-- src: P0140-03 -->
**按需分页**：前面说过，从内核角度看，给用户态分配内存分两步：分配物理内存和建立虚拟映射。不过，内核也可以选择“惰性”地执行，把它变成零步操作——只更新一个内部数据结构，表明所分配的内存范围是有效的虚拟内存范围。这样，实际分配和映射就可以推迟到内存被访问、因而产生缺页异常时，而不是在分配请求发生时执行。这是一个很有力的概念，我们将在讨论进程内存的第 4 章和讨论缺页异常的第 6 章再次涉及。

<!-- src: P0140-04 -->
**写时复制（Copy-On-Write，CoW）语义**：Unix 操作系统的一项重要功能是派生进程（fork）：一个进程创建自身的精确副本，作为独立执行的新子进程。虚拟内存使这件事可以高效完成：复制虚拟内存映射（但不复制底层物理内存），并把它们标为只读且“写时复制”。顾名思义，这指示内核只在写入时复制底层物理内存。把映射设为只读后，我们就可以利用由此产生的缺页异常，只复制实际被写入的页。

<!-- src: P0140-05 -->
**NUMA 均衡**：在 NUMA 系统中，核心访问某些非“本地”内存——即物理位置并不靠近它的内存——可能需要更长时间。最终由哪个核心访问某个特定内存页，事先可能并不明显。因此，为了确保内存分配高效地分布，可以周期性地解除用户态内存映射，实现“故障时迁移”语义：如果触发故障的当前核心与该内存页不在同一局部位置，就迁移该页并重新映射。

<!-- src: P0140-06 -->
虚拟内存所依赖的硬件机制不可避免地因架构而异。为简洁起见，在内核代码直接与硬件交互的部分，我选择聚焦 x86-64（如同本书其他部分）。这只涉及这里考察的少部分代码，因此本章大部分内容无论采用何种架构都仍然适用。

<!-- src: P0140-07 -->
## 3.1 页表

<!-- src: P0140-08 -->
在上一章讨论物理内存分配时，我指出，为了合理管理内存，必须将其划分为页。虚拟内存映射也是如此：为了保持可管理性，它们同样必须以页为粒度进行映射。

<!-- page: 141 -->

<!-- src: P0141-01 -->
这留下一个问题：如何把虚拟页映射到物理页？仅仅把内存划分为页，并不能避免内存耗尽，因为 64 位系统最多有 2^64 字节的可用地址空间。如果将内存划分为 4 KiB 页并直接映射，将产生 4,503,599,627,370,496 个页；仅映射元数据就需要 32 PB RAM。把页大小增至任何合理范围内的值，也不足以解决这个问题。

<!-- src: P0141-02 -->
当然，任何现实系统都不需要同时映射所有可能的虚拟内存地址。因此，我们需要一种表示虚拟地址空间中某些部分未被映射的方法。由于虚拟地址空间的大部分始终不会被映射，解决办法是使用稀疏映射：只映射需要的部分，并尽可能减少空映射的元数据。

<!-- src: P0141-03 -->
元数据必须存放在内存中，而可分配内存的最小单位是一个基本页，因此取得稀疏映射最高效的方法是，每次将虚拟地址划分为一页容量的可能映射。我们把这些映射表称为页表。

<!-- src: P0141-04 -->
页表按照页表层级组成层次结构；层级中较低层的一张页表要存在，较高层就必须至少有一个指向它的条目。这意味着只有存在至少一个映射时才分配相应元数据，并使空映射造成的空间浪费最小化。

<!-- src: P0141-05 -->
页表层次结构始于给定进程始终可以访问的一张全局页表，称为页全局目录（page global directory，PGD）。PGD 提供下一粒度层级页表的物理地址；该层页表又提供更低一层页表的物理地址，依此类推，最终提供被映射数据的物理地址。

<!-- src: P0141-06 -->
怎样把虚拟地址对应到各层页表中的条目？我们把地址视为一组相邻的索引，依次用于各页表层级，最后用于页本身。

<!-- src: P0141-07 -->
为说明清楚，下面看具体例子。这里讨论 x86-64 的页表语义，但其他架构的概念相同。页大小为 4 KiB、每个地址占 8 字节时，能设置的最小映射数量是一次 512 页（2 MiB 地址空间）。

<!-- src: P0141-08 -->
由于 512 = 2^9，4,096 = 2^12，因此指向数据页的虚拟地址需要 12 位表示页内偏移，而每个页表层级需要 9 位。现代 x86-64 硬件最多可支持 57 位物理内存。由于对物理上不可能存在的内存进行虚拟寻址毫无意义，这意味着虚拟内存地址只有低 57 位有意义，因此映射虚拟内存最多需要五级页表。

<!-- src: P0141-09 -->
**注意：**在原文所写的 x84-64 中，虚拟地址必须采用规范形式，即所有高位都必须与最高允许位相同。例如，若第 56 位为 0，则第 57 至 63 位也必须为 0；若它为 1，这些位也必须为 1。

<!-- src: P0141-10; sentence continues next physical page -->
事实证明，x86-64 的五级虚拟地址是所有架构中支持的最高级数。大多数消费级 x86-64 系统只支持 48 位

<!-- page: 142 -->

<!-- src: P0142-01; continuation of P0141-10 -->
（四级），其他架构或配置可能支持的位数还要少得多。内核通过定义五级页表，并巧妙地使用宏忽略不存在的层级（将它们折叠到上一层），来处理这种情况。

<!-- src: P0142-02 -->
表 3-1 展示了内核中的页表层级（注意，类型声明因架构而异）。

<!-- src: P0142-03 -->
**表 3-1：页表层级**

<!-- src: P0142-04 -->
| 层级 | 条目类型 | 数量 | 位偏移 | 说明 |
|---|---|---|---|---|
| PGD | `pgd_t` | `PTRS_PER_PGD` | `PGDIR_SHIFT` | 页全局目录 |
| P4D | `p4d_t` | `PTRS_PER_P4D` | `P4D_SHIFT` | 页四级目录 |
| PUD | `pud_t` | `PTRS_PER_PUD` | `PUD_SHIFT` | 页上级目录 |
| PMD | `pmd_t` | `PTRS_PER_PMD` | `PMD_SHIFT` | 页中间目录 |
| PTE | `pte_t` | `PTRS_PER_PTE` | `PAGE_SHIFT` | 页表项目录 |

<!-- src: P0142-05 -->
这些条目类型各自定义相应页表中的一个条目，其中包含层次结构中下一层页表的物理地址（对于 PTE，则包含存放虚拟地址所引用数据的数据页的地址）。因此，PGD 包含 P4D 的物理地址，P4D 包含 PUD 的物理地址，依此类推。

<!-- src: P0142-06 -->
为提供一种基本的类型安全机制，这些类型实现为包装底层值的简单结构体。对于 x86-64，内核用 64 位专用包装类型定义底层基本数据类型，如清单 3-1 所示。

<!-- src: P0142-07 -->
```text
14  typedef unsigned long   pteval_t;
15  typedef unsigned long   pmdval_t;
16  typedef unsigned long   pudval_t;
17  typedef unsigned long   p4dval_t;
18  typedef unsigned long   pgdval_t;
...
21  typedef struct { pteval_t pte; } pte_t;
Listing 3-1: arch/x86/include/asm/pgtable_64_types.h:
page table entry value types
```

<!-- src: P0142-08 -->
随后，这些值类型又被实际的页表类型包装结构体包装，如清单 3-2 所示。

<!-- src: P0142-09 -->
```text
265  typedef struct { pgdval_t pgd; } pgd_t;
...
312  typedef struct { p4dval_t p4d; } p4d_t;
...
338  typedef struct { pudval_t pud; } pud_t;
...
364  typedef struct { pmdval_t pmd; } pmd_t;
Listing 3-2: arch/x86/include/asm/pgtable_types.h: page table entry types
```

<!-- src: P0142-10 -->
![PDF 第 142 页表 3-1 原页快照](../images/page-0142-vector-snapshot.png)

<!-- page: 143 -->

<!-- src: P0143-01 -->
以这种方式声明类型，意味着编译器会检查，确保 PGD 条目绝不会被拿来代替 P4D 条目，P4D 条目也不会代替 PUD 条目，依此类推。

<!-- src: P0143-02 -->
### 3.1.1 页表操作

<!-- src: P0143-03 -->
页表操作有大量辅助函数，其中大多因架构而异。我们将简要考察它们，以了解内核操作的范围。

<!-- src: P0143-04 -->
首先看表 3-2 中 PGD 和 P4D 页表层级专用的页表标志。由于这两层不直接映射页，且通常不会修改其标志，因此为它们定义的操作较少。

<!-- src: P0143-05 -->
**表 3-2：页表辅助函数：PGD 与 P4D**

<!-- src: P0143-06 -->
| 操作 | PGD | P4D |
|---|---|---|
| 获取原始值 | `pgd_val()` | `p4d_val()` |
| 将原始值强制转换 | `__pgd()` | `__p4d()` |
| 获取索引 | `pgd_index()` | `p4d_index()` |
| 获取下一层 | `pgd_offset()`† | `p4d_offset()` |
| 获取标志 | `pgd_flags()` | `p4d_flags()` |
| 获取 PFN | `pgd_pfn()` | `p4d_pfn()` |
| 获取页表的 `struct page` | `pgd_page()` | `p4d_page()` |
| 获取下一个条目地址 | `pgd_addr_end()` | `p4d_addr_end()` |
| 获取细粒度锁（拆分） | — | — |
| 获取细粒度锁（共享） | — | — |
| 获取细粒度锁 | — | — |
| 是否处于错误状态 | `pgd_bad()` | `p4d_bad()` |
| 是否为空 | `pgd_none()` | `p4d_none()` |
| 是否相同 | `pgd_same()` | `p4d_same()` |
| 根据 PFN／标志构造 | — | — |
| 根据 `struct page`／标志构造 | — | — |
| 根据条目／标志构造 | — | — |
| 设置标志 | — | — |
| 清除标志 | — | — |
| 设置条目 | `set_pgd()` | `set_p4d()` |
| 经检查设置条目 | — | — |
| 清除 | `pgd_clear()` | `p4d_clear()` |
| 获取或分配下一层 | `pgd_alloc()` | `p4d_alloc()` |
| 获取／分配并跟踪 | — | `p4d_alloc_track()` |
| 分配 | — | `__p4d_alloc()` |
| 释放 | `pgd_free()` | `p4d_free()` |
| 从 `struct page` 设置 | `pgd_populate()` | `p4d_populate()` |

<!-- src: P0143-07 -->
接下来，表 3-3 列出 PUD、PMD 和 PTE 页表层级的辅助函数。图例：`⋆`——通过 `pte_offset_map_lock()` 获取 PTE 条目的同时，也获取 PTE 锁。`⋆⋆`——对于内核分配，可以通过 `pte_alloc_kernel_track()` 获取或分配 PTE。`†`——对于内核映射，也可以使用 `pgd_offset_k()`。

<!-- src: P0143-08 -->
![PDF 第 143 页表 3-2 原页快照](../images/page-0143-vector-snapshot.png)

<!-- page: 144 -->

<!-- src: P0144-01 -->
**表 3-3：页表辅助函数：PUD、PMD 与 PTE**

<!-- src: P0144-02 -->
| 操作 | PUD | PMD | PTE |
|---|---|---|---|
| 获取原始值 | `pud_val()` | `pmd_val()` | `pte_val()` |
| 将原始值强制转换 | `__pud()` | `__pmd()` | `__pte()` |
| 获取索引 | `pud_index()` | `pmd_index()` | `pte_index()` |
| 获取下一层 | `pud_offset()` | `pmd_offset()` | `pte_offset_map()` |
| 获取标志 | `pud_pgprot()` | `pmd_pgprot()` | `pte_pgprot()` |
| 获取 PFN | `pud_pfn()` | `pmd_pfn()` | `pte_pfn()` |
| 获取页表的 `struct page` | `pud_page()` | `pmd_page()` | `pte_page()` |
| 获取下一个条目地址 | `pud_addr_end()` | `pmd_addr_end()` | — |
| 获取细粒度锁（拆分） | — | `pmd_lockptr()` | `pte_lockptr()` |
| 获取细粒度锁（共享） | `pud_lockptr()` | `pmd_lockptr()` | `pte_lockptr()` |
| 获取细粒度锁 | `pud_lock()` | `pmd_lock()` | ⋆ |
| 是否处于错误状态 | `pud_bad()` | `pmd_bad()` | — |
| 是否为空 | `pud_none()` | `pmd_none()` | `pte_none()` |
| 是否相同 | `pud_same()` | `pmd_same()` | `pte_same()` |
| 根据 PFN／标志构造 | `pfn_pud()` | `pfn_pmd()` | `pfn_pte()` |
| 根据 `struct page`／标志构造 | — | `mk_pmd()` | `mk_pte()` |
| 根据条目／标志构造 | — | `pmd_modify()` | `pte_modify()` |
| 设置标志 | `pud_set_flags()` | `pmd_set_flags()` | `pte_set_flags()` |
| 清除标志 | `pud_clear_flags()` | `pmd_clear_flags()` | `pte_clear_flags()` |
| 设置条目 | `set_pud()` | `set_pmd()` | `set_pte()` |
| 经检查设置条目 | `set_pud_at()` | `set_pmd_at()` | `set_pte_at()` |
| 清除 | `pud_clear()` | `pmd_clear()` | `pte_clear()` |
| 获取或分配下一层 | `pud_alloc()` | `pmd_alloc()` | `pte_alloc()` |
| 获取／分配并跟踪 | `pud_alloc_track()` | `pmd_alloc_track()` | ⋆⋆ |
| 分配 | `__pud_alloc()` | `__pmd_alloc()` | `__pte_alloc()` |
| 释放 | `pud_free()` | `pmd_free()` | `pte_free()` |
| 从 `struct page` 设置 | `pud_populate()` | `pmd_populate()` | — |

<!-- src: P0144-03 -->
在内存管理器中，这些辅助函数用于分配、初始化、修改、清理和释放页表，以及许多其他任务。

<!-- src: P0144-04 -->
x86-64 的页可以设置为三种不同大小：4 KiB、2 MiB 和 1 GiB。内核提供把自然对齐的 4 KiB 页映射改为较大页尺寸映射的能力。这样的映射称为大页；这样做是为了提高缓存效率。

<!-- src: P0144-05 -->
在写作时，大多数市售 x86-64 硬件还不支持五级页表。P4D 页表层级的概念仍然存在，只是它会“折叠”进上一层页表，并被赋予零大小，因此实际上被忽略，编译器也会消除所有冗余代码。

<!-- src: P0144-06 -->
此外，x86-64 实现大页的方式相当直接：只需省去一级页表，并设置适当的页标志。可用的大页大小有两种：2 MiB 和 1 GiB。

<!-- src: P0144-07 -->
先看图 3-1 所示的五级、4 KiB 页配置的布局。

<!-- src: P0144-08 -->
![PDF 第 144 页表 3-3 原页快照](../images/page-0144-vector-snapshot.png)

<!-- page: 145 -->

<!-- src: P0145-01; PDF diagram labels and bit fields -->
图中虚拟地址依次分成 PGD、P4D、PUD、PMD、PTE 的索引以及页内偏移；各级边界分别由 `PGDIR_SHIFT`、`P4D_SHIFT`、`PUD_SHIFT`、`PMD_SHIFT`、`PAGE_SHIFT` 标记。以 `mm->pgd` 为起点，逐级访问 PGD、P4D、PUD、PMD、PTE；得到的物理地址由物理页框地址与原虚拟地址中的页内偏移组成，图中还标有 `MAX_PHYSMEM_BITS`。二进制位值及箭头关系保留于下方原页快照。

<!-- src: P0145-02 -->
**图 3-1：x86-64 五级页表布局，4 KiB 页**

<!-- src: P0145-03 -->
注意，PGD 的地址通过进程的 `struct mm_struct` 对象中的 `pgd` 字段确定（第 4 章将非常详细地考察这个数据类型）。对于 x86-64，高位必须等于最高有意义位，地址才有效；这称为“规范形式”。此外，物理内存中最多有 `MAX_PHYSMEM_BITS` 位；五级页表时这个值是 52 位，即 4 PiB 内存。我们可以移除 PTE 页表层级，得到 2 MiB 大页，如图 3-2 所示。

<!-- src: P0145-04 -->
![PDF 第 145 页图 3-1 原页快照](../images/page-0145-vector-snapshot.png)

<!-- page: 146 -->

<!-- src: P0146-01; diagram bit fields -->
图 3-2 中，虚拟地址按 `PGDIR_SHIFT`、`P4D_SHIFT`、`PUD_SHIFT`、`PMD_SHIFT` 分为 PGD、P4D、PUD、PMD 索引和页内偏移；从 `mm->pgd` 开始逐级取页表条目，物理地址由 `MAX_PHYSMEM_BITS` 范围内的页框地址与页内偏移组合而成。图中的二进制位值和连接关系见原页快照。

<!-- src: P0146-02 -->
**图 3-2：x86-64 五级页表布局，2 MiB 大页**

<!-- src: P0146-03 -->
如图所示，数据页的偏移只是向上扩展，占用了下一个页表层级原本负责的位，而一个页表层级被省去。再这样做一次，就得到五级 x86-64 的 1 GiB 大页页表，如图 3-3 所示。

<!-- src: P0146-04 -->
![PDF 第 146 页图 3-2 原页快照](../images/page-0146-vector-snapshot.png)

<!-- page: 147 -->

<!-- src: P0147-01; diagram bit fields -->
图 3-3 的虚拟地址由 PGD、P4D、PUD 的索引和更长的页内偏移构成；`PGDIR_SHIFT`、`P4D_SHIFT` 和 `PUD_SHIFT` 标出层级边界，从 `mm->pgd` 开始遍历，物理地址仍受 `MAX_PHYSMEM_BITS` 限制。二进制位值和箭头关系见原页快照。

<!-- src: P0147-02 -->
**图 3-3：x86-64 五级页表布局，1 GiB 大页**

<!-- src: P0147-03 -->
这里再次省去一级页表，并相应扩展数据页偏移。

<!-- src: P0147-04 -->
四级页表配置与此十分相似，只是省去了 P4D 层级。图 3-4 展示了 4 KiB 页的情况。

<!-- src: P0147-05 -->
![PDF 第 147 页图 3-3 原页快照](../images/page-0147-vector-snapshot.png)

<!-- page: 148 -->

<!-- src: P0148-01; diagram bit fields -->
图 3-4 中，虚拟地址依次提供 PGD、PUD、PMD、PTE 索引与页内偏移；`PGDIR_SHIFT`、`PUD_SHIFT`、`PMD_SHIFT`、`PAGE_SHIFT` 标出边界。从 `mm->pgd` 开始遍历这四级页表，形成受 `MAX_PHYSMEM_BITS` 限制的物理地址。原图保留了所有二进制位值与连接关系。

<!-- src: P0148-02 -->
**图 3-4：x86-64 四级页表布局，4 KiB 页**

<!-- src: P0148-03 -->
我们省去了 P4D 页表层级；另外还要注意，`MAX_PHYSMEM_BITS` 从 52 位降至 46 位，`PGDIR_SHIFT` 降至 39 位偏移，以适应地址空间的缩小。与前面一样，虚拟地址范围以外的所有高位都必须与虚拟地址最高有效位取值相同，虚拟地址才符合规范形式。

<!-- src: P0148-04 -->
与五级页表一样，可以通过省去最低的页表层级，得到 2 MiB 和 1 GiB 大页页表。图 3-5 展示了四级页表中的 2 MiB 大页情况。

<!-- src: P0148-05 -->
![PDF 第 148 页图 3-4 原页快照](../images/page-0148-vector-snapshot.png)

<!-- page: 149 -->

<!-- src: P0149-01; diagram bit fields -->
图 3-5 中，虚拟地址依次由 PGD、PUD、PMD 索引和扩展后的页内偏移组成；`PGDIR_SHIFT`、`PUD_SHIFT`、`PMD_SHIFT` 为层级边界，物理地址的位宽标为 `MAX_PHYSMEM_BITS`。原页快照保留了位值、`mm->pgd` 起点和各级连接关系。

<!-- src: P0149-02 -->
**图 3-5：x86-64 四级页表布局，2 MiB 大页**

<!-- src: P0149-03 -->
最后，与五级页表情形类似，再省去 PMD 层级，就能得到原文所称的 2 GiB 大页，如图 3-6 所示。

<!-- src: P0149-04 -->
![PDF 第 149 页图 3-5 原页快照](../images/page-0149-vector-snapshot.png)

<!-- page: 150 -->

<!-- src: P0150-01; diagram bit fields -->
图 3-6 中，四级页表配置省去了最低两级，只使用 PGD 和 PUD 索引，页内偏移因此继续延长；`PGDIR_SHIFT`、`PUD_SHIFT`、`mm->pgd` 和 `MAX_PHYSMEM_BITS` 的位置、二进制位值及箭头关系见原页快照。

<!-- src: P0150-02 -->
**图 3-6：x86-64 四级页表布局，1 GiB 大页**

<!-- src: P0150-03 -->
### 3.1.2 页表标志

<!-- src: P0150-04 -->
页表必须按页大小对齐，因此页表项的低位会空出来（x86-64、4 KiB 页时为低 12 位）；物理页地址的位宽也有限（五级页表为 57 位，四级页表为 48 位），所以条目高位还存在冗余。因此，我们（以及硬件）可以在查找物理地址时屏蔽这些位，把它们用于保存描述映射属性的页表标志（例如只读／可读写、可执行、内核／用户等）。

<!-- src: P0150-05 -->
页表标志用 `pgprot_t` 类型表示。与前述页表项类型类似，它也是一个 C 结构体，包装了 `pgprotval_t`（后者是无符号 64 位整数的类型别名）。原始值可通过 `__pgprot()` 或 `__pg()` 转为该类型，并通过 `pgprot_val()` 取出。

<!-- src: P0150-06 -->
页标志因架构而异。如前所述，这里聚焦 x86-64，但所有架构的概念都类似，因此将这些知识应用到所用架构并非难事。

<!-- src: P0150-07 -->
![PDF 第 150 页图 3-6 原页快照](../images/page-0150-vector-snapshot.png)

<!-- page: 151 -->

<!-- src: P0151-01 -->
图 3-7 展示了如何从页表项中提取页表标志。

<!-- src: P0151-02; diagram source preserves bit pattern -->
图中的 64 位条目以箭头对应 `_PAGE_PRESENT`、`_PAGE_RW`、`_PAGE_USER`、`_PAGE_PWT`、`_PAGE_PCD`、`_PAGE_ACCESSED`、`_PAGE_DIRTY`、`_PAGE_PSE`、`_PAGE_PAT`、`_PAGE_GLOBAL`、`_PAGE_SOFTW1`、`_PAGE_SOFTW2`、`_PAGE_SOFTW3`、`_PAGE_PAT_LARGE`、`_PAGE_SOFTW4`、`_PAGE_PKEY_BIT0` 至 `_PAGE_PKEY_BIT3` 以及 `_PAGE_NX`；具体位值和箭头见原页快照。

<!-- src: P0151-03 -->
**图 3-7：x86-64 页表标志**

<!-- src: P0151-04 -->
表 3-4 展示了这些标志分别与哪些页表有关。

<!-- src: P0151-05 -->
**表 3-4：x86-64 页表标志**

<!-- src: P0151-06, P0151-07, P0151-08, P0151-09, P0151-10, P0151-11, P0151-12, P0151-13, P0151-14, P0151-15, P0151-16, P0151-17, P0151-18, P0151-19, P0151-20, P0151-21, P0151-22, P0151-23, P0151-24, P0151-25, P0151-26; table marks restored from PDF -->
| 标志 | 位 | 含义 | PGD | P4D | PUD | PMD | PTE |
|---|---:|---|:---:|:---:|:---:|:---:|:---:|
| `_PAGE_PRESENT` | 0 | 页是否已映射？ | • | • | • | • | • |
| `_PAGE_RW` | 1 | 设置后页可写 | • | • | • | • | • |
| `_PAGE_USER` | 2 | 无特权用户页 | • | • | • | • | • |
| `_PAGE_PWT` | 3 | 直写缓存 | • | • | • | • | • |
| `_PAGE_PCD` | 4 | 禁用缓存 | • | • | • | • | • |
| `_PAGE_ACCESSED` | 5 | 页是否被访问？ | • | • | • | • | • |
| `_PAGE_DIRTY` | 6 | 页是否被写入？ |  |  | 1 GiB | 2 MiB | • |
| `_PAGE_PSE` | 7 | 是否为大页？ |  |  | 1 GiB | 2 MiB |  |
| `_PAGE_PAT` | 7 | 使用页属性表 |  |  | × | × | • |
| `_PAGE_GLOBAL` | 8 | 映射跨上下文切换保留 |  |  | 1 GiB | 2 MiB | • |
| `_PAGE_SOFTW1` | 9 | 软件定义 | • | • | • | • | • |
| `_PAGE_SOFTW2` | 10 | 软件定义 | • | • | • | • | • |
| `_PAGE_SOFTW3` | 11 | 软件定义 | • | • | • | • | • |
| `_PAGE_PAT_LARGE` | 12 | 大页的 PAT 标志 |  |  | 1 GiB | 2 MiB |  |
| `_PAGE_SOFTW4` | 58 | 软件定义 | • | • | • | • | • |
| `_PAGE_PKEY_BIT0` | 59 | 保护密钥 |  |  | 1 GiB | 2 MiB | • |
| `_PAGE_PKEY_BIT1` | 60 | 保护密钥 |  |  | 1 GiB | 2 MiB | • |
| `_PAGE_PKEY_BIT2` | 61 | 保护密钥 |  |  | 1 GiB | 2 MiB | • |
| `_PAGE_PKEY_BIT3` | 62 | 保护密钥 |  |  | 1 GiB | 2 MiB | • |
| `_PAGE_NX` | 63 | 不可执行 | • | • | • | • | • |

<!-- src: P0151-27 -->
![PDF 第 151 页图 3-7 和表 3-4 原页快照](../images/page-0151-vector-snapshot.png)

<!-- page: 152 -->

<!-- src: P0152-01 -->
注意，即使硬件（这里是 x86-64）支持这些标志，内核也未必在每个页表层级都显式暴露或使用它们。

<!-- src: P0152-02 -->
此外，一些标志会因特定目的而复用其他标志（主要是软件定义的标志），如表 3-5 所示。

<!-- src: P0152-03 -->
**表 3-5：x86-64 复用的页表标志**

<!-- src: P0152-04, P0152-05 -->
| 标志 | 复用的标志 | 位 | 说明 |
|---|---|---:|---|
| `_PAGE_PROTNONE` | `_PAGE_GLOBAL` | 8 | `PROT_NONE` 映射页 |
| `_PAGE_SPECIAL` | `_PAGE_SOFTW1` | 9 | 没有 `struct page` |
| `_PAGE_CPA_TEST` | `_PAGE_SOFTW1` | 9 | PAT 测试标志 |
| `_PAGE_UFFD_WP` | `_PAGE_SOFTW2` | 10 | 由 `userfaultfd` 管理的页 |
| `_PAGE_SOFT_DIRTY` | `_PAGE_SOFTW3` | 11 | 软件定义的脏标志 |
| `_PAGE_DEVMAP` | `_PAGE_SOFTW4` | 58 | `ZONE_DEVICE` 页 |

<!-- src: P0152-06 -->
下面逐一说明各标志：

<!-- src: P0152-07 -->
- `_PAGE_PRESENT`：表示所引用的页目录／数据页确实驻留在内存中。若未设置这个标志，任何对该条目所描述地址的内存访问都会触发异常。`pte_present()` 会检查它（但设置了 `_PAGE_PROTNONE` 时也会返回真，见本列表后文）；`pmd_present()` 也会检查它（但设置了 `_PAGE_PROTNONE` 或 `_PAGE_PSE` 时也会返回真；后者是为避免一种边界竞争条件）；此外还有 `pud_present()`、`p4d_present()` 和 `pgd_present()`。

<!-- src: P0152-08; item continues in source unit P0152-09 -->
- `_PAGE_RW`：表示页既可读也可写。如果清除此

<!-- src: P0152-09; continuation of P0152-08, misclassified as code -->
标志，尝试写入该页就会触发异常。通过 `pte_write()`、`pmd_write()` 和 `pud_write()` 检查；通过 `pte_mkwrite()`、`pmd_mkwrite()` 和 `pud_mkwrite()` 设置；通过 `pte_wrprotect()`、`pmd_wrprotect()` 和 `pud_wrprotect()` 清除。

<!-- src: P0152-10 -->
- `_PAGE_USER`：设置后，表示 CPU 处于 ring 3 特权级（即用户模式）时可以访问这段内存。若清除此标志，而用户模式又尝试访问这段内存，就会触发异常。x86-64 没有直接检查此标志的辅助函数；但除了检查 `_PAGE_PRESENT` 及适用时的 `_PAGE_RW`，`pte_access_permitted()`、`pmd_access_permitted()` 和 `pud_access_permitted()` 也会检查它。

<!-- src: P0152-11 -->
- `_PAGE_PWT`：表示内存访问应采用直写方式，即写入不应被缓存，而应立即写回物理总线。它通常用于内存映射设备，其写入不能被缓存。

<!-- src: P0152-12 -->
- `_PAGE_PCD`：表示读取此页时应禁用缓存。同样通常用于内存映射设备，例如必须毫无延迟地读取的寄存器。如果完全不允许任何缓存，可以把它与原文所写的 `__PAGE_PWT` 组合。

<!-- src: P0152-13; item continues next physical page -->
- `_PAGE_ACCESSED`：这是一个“粘性”标志：读取页时硬件会设置它，但硬件从不清除它（这正是它具有粘性的原因）。内核可以清除它，

<!-- src: P0152-14 -->
![PDF 第 152 页表 3-5 原页快照](../images/page-0152-vector-snapshot.png)

<!-- page: 153 -->

<!-- src: P0153-01; continuation of P0152-13 -->
因此可用它判断页是否正在使用（这是一个重要技巧！）。通过 `pte_young()`、`pmd_young()` 和 `pud_young()` 检查；通过 `pte_mkyoung()`、`pmd_mkyoung()` 和 `pud_mkyoung()` 设置；通过 `pte_mkold()`、`pmd_mkold()` 和 `pud_mkold()` 清除。这里的“年轻”和“年老”指映射的年龄：较新、较“年轻”的页往往会被经常访问，而较旧的页则不会。回收一章会进一步讨论这个标志的用法。

<!-- src: P0153-02 -->
- `_PAGE_DIRTY`：另一个“粘性”标志；写入页时硬件会设置它，但硬件从不清除它。内核同样可以清除它，以判断何时应将内存映射页刷新到磁盘。通过 `pte_dirty()`、`pmd_dirty()` 和 `pud_dirty()` 检查；通过 `pte_mkdirty()`、`pmd_mkdirty()` 和 `pud_mkdirty()` 设置（注意，这些函数也会设置后文介绍的 `_PAGE_SOFT_DIRTY`）；通过 `pte_mkclean()`、`pmd_mkclean()` 和 `pud_mkclean()` 清除。

<!-- src: P0153-03 -->
- `_PAGE_PSE`：决定 PMD 指向的是 2 MiB 数据大页而非 PTE，或 PUD 指向的是 1 GiB 数据大页而非 PMD。若设置此标志，硬件会在当前层停止解析页表，并利用条目中适当对齐的数据页确定最终的数据页。通过 `pte_huge()`、`pmd_large()` 和 `pud_large()` 检查；通过 `pte_mkhuge()`、`pmd_mkhuge()` 和 `pud_mkhuge()` 设置；通过 `pte_clrhuge()` 清除。注意，这里涉及 PTE 的函数实际上使用的是强制转换成 PTE 的 PMD／PUD 条目，因为 PTE 条目不能标为大页。

<!-- src: P0153-04 -->
- `_PAGE_PAT`／`_PAGE_PAT_LARGE`：表示此页关联了页属性表（Page Attribute Table，PAT）；其中 `_PAGE_PAT_LARGE` 变体用于大页尺寸。本书不讨论这一主题。

<!-- src: P0153-05; item continues in P0153-06 -->
- `_PAGE_GLOBAL`：设置后，切换上下文不会清除此地址在

<!-- src: P0153-06; continuation of P0153-05 -->
快表（Translation Lookaside Buffer，TLB）中的条目；TLB 是虚拟地址到物理地址映射的缓存，后文将更详细地介绍。对于无论运行哪个进程都应保持映射的内核映射，这很有用。不过，考虑到 Meltdown／Spectre 漏洞，需要谨慎使用。通过 `pte_global()` 检查，通过 `pte_mkglobal()` 设置，通过 `pte_clrglobal()` 清除。

<!-- src: P0153-07 -->
- `_PAGE_SOFTW[1-4]`：这些标志明确只供软件使用，并被复用来表示后文介绍的多种其他标志。

<!-- src: P0153-08 -->
- `_PAGE_PKEY_BIT[0-3]`：这些标志实现 Intel 内存保护密钥；此主题不在本书范围内。

<!-- src: P0153-09 -->
- `_PAGE_NX`：设置后，不允许在此页执行代码。这是一项关键安全措施，可阻止攻击代码在栈或堆分配等用于存储数据的内存区域中执行任意代码。只有明确用于代码的映射才应清除此标志（而那些页应标为只读）。通过 `pte_exec()` 检查，通过 `pte_mkexec()` 设置。

<!-- page: 154 -->

<!-- src: P0154-01, P0154-02; source prose split at code fence -->
- `_PAGE_PROTNONE`：复用 `_PAGE_GLOBAL`，而且只有未设置 `_PAGE_PRESENT` 时才会设置。它表示页已映射，但访问时应始终触发缺页异常。对于放在有缓冲区越界风险的内存区域之后的保护页，这很有用：发生越界时便可触发段错误。通过给 `mmap()` 传入 `PROT_NONE` 参数设置。由 `pte_protnone()` 和 `pmd_protnone()` 检查；二者都断言未设置 `_PAGE_PRESENT`。`pte_present()` 和 `pmd_present()` 则断言 `_PAGE_PRESENT` 或 `_PAGE_PROTNONE` 至少设置了一个。注意，每次设置或清除 `_PAGE_PROTNONE` 时，通过 `pte_modify()` 或 `pmd_modify()` 修改条目，会将条目中编码的物理地址取反。这是为了防止对原本不应读取的内存进行不期望的推测性读取。

<!-- src: P0154-03 -->
- `_PAGE_SPECIAL`：复用 `_PAGE_SOFTW1`。它表示映射不应关联 `struct page`；或者这是设备内存，或者该映射本来就不应参与物理页跟踪。通过 `pte_special()` 检查，通过 `pte_mkspecial()` 设置。

<!-- src: P0154-04 -->
- `_PAGE_CPA_TEST`：复用 `_PAGE_SOFTW1`。PAT 自测使用的标志，不在本书范围内。

<!-- src: P0154-05 -->
- `_PAGE_UFFD_WP`：复用 `_PAGE_SOFTW2`。用于表示由 `userfaultfd` 管理的页，不在本书范围内。

<!-- src: P0154-06 -->
- `_PAGE_SOFT_DIRTY`：复用 `_PAGE_SOFTW3`。软脏 PTE 增加了一层脏页跟踪，用户态可用它记录某个进程从任意指定时间点以来写入过哪些页。用户可以写入 `/proc/$pid/clear_refs`，清除该进程所有页的这些标志，再通过 `/proc/$pid/pagemap` 读回页表标志。清除逻辑由 `clear_soft_dirty()` 执行。通过 `pte_soft_dirty()`、`pmd_soft_dirty()` 和 `pud_soft_dirty()` 检查；通过 `pte_mksoft_dirty()`、`pmd_mksoft_dirty()` 和 `pud_mksoft_dirty()` 设置；通过 `pte_clear_soft_dirty()`、`pmd_clear_soft_dirty()` 和 `pud_clear_soft_dirty()` 清除。

<!-- src: P0154-07, P0154-08; source prose split at code fence -->
- `_PAGE_DEVMAP`：复用 `_PAGE_SOFTW4`。用于表示 `ZONE_DEVICE` 页，不在本书范围内。

<!-- src: P0154-09 -->
### 3.1.3 页标志组合

<!-- src: P0154-10 -->
针对用户页和内核页设置标志等特定用途，定义了一些实用的页表标志组合（不包括本书范围之外的加密内存标志），如表 3-6 所示。

<!-- page: 155 -->

<!-- src: P0155-01 -->
**表 3-6：x86-64 页标志组合**

<!-- src: P0155-02; exact source table data, header translated below -->
```text
标志                     __PP __RW _USR ___A __NX ___D _PSE ___G __WP __NC
__PAGE_KERNEL          •   •       •   •   •       •
__PAGE_KERNEL_IO        •   •       •   •   •       •
__PAGE_KERNEL_EXEC      •   •       •       •       •
__PAGE_KERNEL_RO        •            •   •   •       •
__PAGE_KERNEL_ROX       •            •       •       •
__PAGE_KERNEL_VVAR      •       •   •   •   •       •
__PAGE_KERNEL_LARGE     •   •       •   •   •   •   •
__PAGE_KERNEL_LARGE_EXEC •   •       •       •   •   •
__PAGE_KERNEL_WP        •   •       •   •   •       •   •
__PAGE_KERNEL_NOCACHE   •   •       •   •   •       •       •
__PAGE_KERNEL_IO_NOCACHE •   •       •   •   •       •       •
_PAGE_TABLE            •   •   •   •       •
_KERNPG_TABLE          •   •       •       •
PAGE_NONE                          •                •
PAGE_SHARED            •   •   •   •   •
PAGE_SHARED_EXEC        •   •   •   •
PAGE_COPY_EXEC         •       •   •
PAGE_READONLY_EXEC      •       •   •
PAGE_COPY_NOEXEC        •       •   •   •
PAGE_COPY             •       •   •   •
PAGE_READONLY          •       •   •   •
PAGE_KERNEL            •   •       •   •   •       ⋆
PAGE_KERNEL_RO         •            •   •   •       ⋆
PAGE_KERNEL_EXEC        •   •       •       •       ⋆
PAGE_KERNEL_ROX        •            •       •       ⋆
PAGE_KERNEL_NOCACHE     •   •       •   •   •       ⋆       •
PAGE_KERNEL_LARGE       •   •       •   •   •   •   ⋆
PAGE_KERNEL_LARGE_EXEC   •   •       •       •   •   ⋆
PAGE_KERNEL_VVAR        •       •   •   •   •       ⋆
```

<!-- src: P0155-03 -->
图例：

<!-- src: P0155-04 -->
`__PP` 是 `_PAGE_PRESENT` 的缩写。

<!-- src: P0155-05 -->
`__RW` 是 `_PAGE_RW` 的缩写。

<!-- src: P0155-06 -->
`_USR` 是 `_PAGE_USER` 的缩写。

<!-- src: P0155-07; source prose misclassified as code -->
`___A` 是 `_PAGE_ACCESSED` 的缩写。

<!-- src: P0155-08 -->
`__NX` 是 `_PAGE_NX` 的缩写。

<!-- src: P0155-09 -->
`___D` 是 `_PAGE_DIRTY` 的缩写。

<!-- src: P0155-10 -->
`_PSE` 是 `_PAGE_PSE` 的缩写。

<!-- src: P0155-11 -->
`___G` 是 `_PAGE_GLOBAL` 的缩写。

<!-- src: P0155-12 -->
![PDF 第 155 页表 3-6 原页快照](../images/page-0155-vector-snapshot.png)

<!-- page: 156 -->

<!-- src: P0156-01 -->
`__WP` 是原文所写的 `__PAGE_PWT` 的缩写。

<!-- src: P0156-02; source prose misclassified as code -->
`__NC` 是原文所写的 `__PAGE_PWT` 和 `__PAGE_PCD` 的缩写。

<!-- src: P0156-03 -->
`⋆`：只有存在针对 Meltdown 漏洞的硬件缓解措施时才设置 `_PAGE_GLOBAL`。否则会启用页表隔离（Page Table Isolation，PTI，`X86_FEATURE_PTI`），并且不设置该标志。这个标志在启动时由 `probe_page_size_mask()` 设置。注意，虽然这是一个 CPU 特性标志，但它只供软件使用，并不反映硬件缓解措施。

<!-- src: P0156-04 -->
内核页映射会按需要使用 `PAGE_KERNEL_*` 标志变体之一。对于页表的映射，用户页表使用 `_PAGE_TABLE`，内核页表使用 `_KERNPG_TABLE`。

<!-- src: P0156-05 -->
用户态页标志由 `VM_` 标志（原文写作 `VM_SHRED`、`VM_READ`、`VM_WRITE` 和 `VM_EXEC`）决定，并在 `vm_get_page_prot()` 中映射，如表 3-7 所示。

<!-- src: P0156-06 -->
**表 3-7：x86-64 VM 标志与页标志的映射**

<!-- src: P0156-07; table marks restored from PDF -->
| `VM_SHARED` | `VM_READ` | `VM_WRITE` | `VM_EXEC` | 标志 |
|:---:|:---:|:---:|:---:|---|
|  |  |  |  | `PAGE_NONE` |
|  | • |  |  | `PAGE_READONLY` |
|  |  | • |  | `PAGE_COPY` |
|  | • | • |  | `PAGE_COPY` |
|  |  |  | • | `PAGE_READONLY_EXEC` |
|  | • |  | • | `PAGE_READONLY_EXEC` |
|  |  | • | • | `PAGE_COPY_EXEC` |
|  | • | • | • | `PAGE_COPY_EXEC` |
| • |  |  |  | `PAGE_NONE` |
| • | • |  |  | `PAGE_READONLY` |
| • |  | • |  | `PAGE_SHARED` |
| • | • | • |  | `PAGE_SHARED` |
| • |  |  | • | `PAGE_READONLY_EXEC` |
| • | • |  | • | `PAGE_READONLY_EXEC` |
| • |  | • | • | `PAGE_SHARED_EXEC` |
| • | • | • | • | `PAGE_SHARED_EXEC` |

<!-- src: P0156-08 -->
第 4 章“进程内存”将更详细地介绍这些 `VM_` 标志如何确定。

<!-- src: P0156-09 -->
### 3.1.4 遍历页表

<!-- src: P0156-10 -->
第 6 章“缺页异常”会详细介绍页表项如何管理。不过，为了大致了解如何手动遍历页表，可以看清单 3-3 所示的 `follow_pte()`。

<!-- src: P0156-11; exact code continues next physical page -->
```text
5269 int follow_pte(struct mm_struct *mm, unsigned long address,
5270                 pte_t **ptepp, spinlock_t **ptlp)
5271 {
5272          pgd_t *pgd;
5273          p4d_t *p4d;
```

<!-- src: P0156-12 -->
![PDF 第 156 页表 3-7 原页快照](../images/page-0156-vector-snapshot.png)

<!-- page: 157 -->

<!-- src: P0157-01; exact source code continuation -->
```text
5274          pud_t *pud;
5275          pmd_t *pmd;
5276          pte_t *ptep;
5277
5278          pgd = pgd_offset(mm, address);
5279          if (pgd_none(*pgd) || unlikely(pgd_bad(*pgd)))
5280                  goto out;
5281
5282          p4d = p4d_offset(pgd, address);
5283          if (p4d_none(*p4d) || unlikely(p4d_bad(*p4d)))
5284                  goto out;
5285
5286          pud = pud_offset(p4d, address);
5287          if (pud_none(*pud) || unlikely(pud_bad(*pud)))
5288                  goto out;
5289
5290          pmd = pmd_offset(pud, address);
5291          VM_BUG_ON(pmd_trans_huge(*pmd));
5292
5293          if (pmd_none(*pmd) || unlikely(pmd_bad(*pmd)))
5294                  goto out;
5295
5296          ptep = pte_offset_map_lock(mm, pmd, address, ptlp);
5297          if (!pte_present(*ptep))
5298                  goto unlock;
5299          *ptepp = ptep;
5300          return 0;
5301 unlock:
5302          pte_unmap_unlock(ptep, *ptlp);
5303 out:
5304          return -EINVAL;
5305 }
Listing 3-3: mm/memory.c: follow_pte()
```

<!-- src: P0157-02 -->
这个函数使用地址确定各页表项的索引：用 `pgd_offset()` 确定 PGD 条目，用 `p4d_offset()` 确定 P4D 条目，用 `pud_offset()` 确定 PUD 条目，用 `pmd_offset()` 确定 PMD 条目，再用 `pte_offset_map_lock()` 取得 PTE 条目，同时获取细粒度 PTE 自旋锁。

<!-- src: P0157-03 -->
每次取得条目后，都会通过原文所称的 `pXX_offset()` 确认其非空，并通过 `pXX_bad()` 确认它处于有效状态。

<!-- src: P0157-04 -->
### 3.1.5 页表加锁

<!-- src: P0157-05 -->
修改页表项时，必须获取锁。每个进程有一把自旋锁 `struct mm_struct->page_table_lock`，用于除 PMD 和 PTE 之外的所有页表层级。

<!-- page: 158 -->

<!-- src: P0158-01 -->
例如，`__p4d_alloc()` 分配一个 P4D 页，并将它安装到一个 PGD 条目中；在此过程中会获取 `page_table_lock`。`__pud_alloc()` 和 `__pmd_alloc()` 也分别执行相同的操作：前者将 PUD 安装到 P4D 条目中，后者将 PMD 安装到 PUD 条目中。不过，`__pte_alloc()` 的做法不同：它调用 `pmd_install()`，而后者会获取 `pmd_lock()`；这可能是一把细粒度锁。最后，为修改 PTE 条目而取得它时，`pte_offset_map_lock()` 会调用 `pte_lockptr()`，取得一把可能是细粒度的 PTE 锁。

<!-- src: P0158-02 -->
为什么说锁“可能”是细粒度的？这是因为内核根据 `USE_SPLIT_PTE_PTLOCKS` 定义决定是否为 PTE 使用细粒度自旋锁，并根据 `USE_SPLIT_PMD_PTLOCKS` 决定是否为 PMD 使用细粒度自旋锁。细粒度锁存储在 `struct page->ptl` 字段中（关于 `struct page` 的布局，参见上一章）；根据 `ALLOC_SPLIT_PTLOCKS` 的取值，它们要么是通过 `ptlock_ptr()` 取得的、指向动态分配的自旋锁的指针，要么是通过同名的 `ptlock_ptr()` 取得的内联自旋锁。下面查看清单 3-4 中的这些定义。

<!-- src: P0158-03; exact source code -->
```text
22  #define USE_SPLIT_PTE_PTLOCKS   (NR_CPUS >= CONFIG_SPLIT_PTLOCK_CPUS)
23  #define USE_SPLIT_PMD_PTLOCKS   (USE_SPLIT_PTE_PTLOCKS && \
24                  IS_ENABLED(CONFIG_ARCH_ENABLE_SPLIT_PMD_PTLOCK))
25  #define ALLOC_SPLIT_PTLOCKS     (SPINLOCK_SIZE > BITS_PER_LONG/8)
Listing 3-4: include/linux/mm_types_task.h: Page table locking defines
```

<!-- src: P0158-04 -->
是否拆分锁依据一项启发式判断：如果系统拥有足够多的 CPU，潜在的锁竞争就可能严重到足以使在 PTE 层级（也可能包括 PMD 层级）获取细粒度锁所带来的收益，超过获取和释放更多锁的成本。开始值得采用这种做法的核心数量，以及是否对 PMD 采取同样做法，均可配置。

<!-- src: P0158-05 -->
是否要分配这些细粒度锁，则完全取决于自旋锁能否放进 `struct page->ptl` 所占用的单个 `long` 中；这由 `ALLOC_SPLIT_PTLOCKS` 决定。

<!-- src: P0158-06 -->
关于使用 `page_table_lock` 时的一些细微之处，参见第 4 章“进程内存”的讨论。

<!-- src: P0158-07 -->
## 3.2 地址空间

<!-- src: P0158-08 -->
虚拟地址空间描述了一个系统中所有可能使用的虚拟地址。虚拟内存本质上可以任意安排，因此虚拟地址空间的布局完全由内核决定；用户态进程可以使用哪些虚拟地址，同样由内核决定。

<!-- src: P0158-09 -->
我们必须为内核保留地址空间的一部分。鉴于 64 位地址空间十分庞大，我们直接将地址空间平分：较低的地址分配给用户空间，较高的地址分配给内核。

<!-- src: P0158-10 -->
如前所述，为使虚拟地址符合规范形式，x86-64 要求所有不可用的位都设置为最高有效位的值。因此，如果最高有效位为 0，那么其余更高的位也都为 0；如果它为 1，其余更高的位也同样为 1。所以，用户态地址的最高位总是清零，

<!-- page: 159 -->

<!-- src: P0159-01; continuation of P0158-10 -->
而内核地址的最高位总是置位，因而很容易将两者区分开。

<!-- src: P0159-02 -->
请注意，规范地址形式限制了我们可以使用的地址。对于四级页表，这将我们限制在虚拟地址最低的 48 位（覆盖 256 TiB），其中 128 TiB 分配给内核；对于五级页表，则使用最低的 57 位（覆盖 128 PiB），其中 64 PiB 分配给内核。

<!-- src: P0159-03 -->
我们在内核虚拟地址空间中留出一部分供直接映射使用。直接映射将所有非设备物理地址映射到虚拟地址，使内核能够快速、方便地访问物理内存（下一节将更详细地讨论这一主题）。

<!-- src: P0159-04 -->
为了让直接映射能够放入内核虚拟地址空间，它不能完整覆盖所有可能的物理内存（否则，仅直接映射就会占满整个虚拟地址空间），也不能占据其中的一半（否则会占满所有内核映射空间）。因此，它所能占据的合理最大空间是可用地址空间的四分之一，而这正是为其保留的份额。

<!-- src: P0159-05 -->
这也相应地限制了最大物理内存量，该上限由 `MAX_PHYSMEM_BITS` 限定。对于四级页表，可用的物理内存地址有 48 位；取其中四分之一后，剩下 46 位（64 TiB）。对于五级页表，硬件构成了限制：尽管我们已从 57 位地址中为直接映射保留了 55 位（32 PiB），实际上目前仍只能使用 52 位（4 PiB）的物理地址空间。用户态地址空间始终限于可用地址空间的前半部分，并且完全供当前用户态进程使用。内核空间位于可用地址空间的后半部分，其中映射了特定的区域。内核地址空间布局随机化（Kernel Address Space Layout Randomisation，KASLR）是一项安全缓解机制，其细节超出本书范围；它会使这些区域产生偏移，但区域划分保持不变。

<!-- src: P0159-06 -->
**注意：**内核地址空间布局随机化（KASLR）是一项技术，它通过使内核内存区域发生偏移，防止漏洞利用可靠地瞄准特定内存。

<!-- src: P0159-07 -->
具体地址取决于硬件支持四级还是五级页表。我们先通过图 3-8 考察五级页表的情形。

<!-- src: P0159-08 -->
![PDF 第 159 页矢量图或表格原页快照](../images/page-0159-vector-snapshot.png)

<!-- page: 160 -->

<!-- src: P0160-01 -->
```text
0xffffffffffffffff
```

<!-- src: P0160-02 -->
### （空洞）

<!-- src: P0160-03 -->
```text
0xffffffffffe00000
8MiB    vsyscalls
0xffffffffff600000
```

<!-- src: P0160-04 -->
### 模块映射空间：1 GiB；启用 KASLR 时为 1.5 GiB

<!-- src: P0160-05 -->
```text
0xffffffffc0000000 = MODULES_VADDR
```

<!-- src: P0160-06 -->
### 内核代码映射：1 GiB；启用 KASLR 时为 512 MiB

<!-- src: P0160-07 -->
```text
0xffffffff80000000 = __START_KERNEL_map
```

<!-- src: P0160-08 -->
### （空洞）

<!-- src: P0160-09 -->
```text
0xffffffff00000000 = EFI_VA_START
```

<!-- src: P0160-10 -->
### EFI 区域映射空间：64 GiB

<!-- src: P0160-11 -->
```text
0xffffffef00000000 = EFI_VA_END
```

<!-- src: P0160-12 -->
### （空洞）

<!-- src: P0160-13 -->
```text
0xffffff8000000000
```

<!-- src: P0160-14 -->
### %esp 修正栈：0.5 TiB

<!-- src: P0160-15 -->
```text
0xffffff0000000000 = ESPFIX_BASE_ADDR
```

<!-- src: P0160-16 -->
### （空洞）

<!-- src: P0160-17 -->
```text
0xfffffe8000000000
0.5TiB    cpu_entry_area 映射
0xfffffe0000000000
```

<!-- src: P0160-18 -->
### （空洞）

<!-- src: P0160-19 -->
```text
0xfffffc0000000000
```

<!-- src: P0160-20 -->
### KASAN 影子内存：8 PiB

<!-- src: P0160-21 -->
```text
0xffdf000000000000
```

<!-- src: P0160-22 -->
### （空洞）

<!-- src: P0160-23 -->
```text
0xffd6000000000000
```

<!-- src: P0160-24 -->
### 虚拟内存映射：0.5 PiB

<!-- src: P0160-25 -->
```text
0xffd4000000000000 = VMEMMAP_START
```

<!-- src: P0160-26 -->
### （空洞）

<!-- src: P0160-27 -->
```text
0xffd2000000000000 = VMALLOC_END + 1
```

<!-- src: P0160-28 -->
### vmalloc/ioremap 空间：12.5 PiB

<!-- src: P0160-29 -->
```text
0xffa0000000000000 = VMALLOC_START
```

<!-- src: P0160-30 -->
### （空洞）

<!-- src: P0160-31 -->
```text
0xff91000000000000
```

<!-- src: P0160-32 -->
### 直接映射：32 PiB

<!-- src: P0160-33 -->
```text
0xff11000000000000 = PAGE_OFFSET
```

<!-- src: P0160-34 -->
### 用于 PTI 的 LDT 重映射：0.25 PiB

<!-- src: P0160-35 -->
```text
0xff10000000000000
```

<!-- src: P0160-36 -->
### 虚拟机监控器保留空间：4 PiB

<!-- src: P0160-37 -->
### 虚拟

<!-- src: P0160-38 -->
```text
0xff00000000000000
```

<!-- src: P0160-39 -->
### 地址

<!-- src: P0160-40 -->
**图 3-8：x86-64 五级页表的内核虚拟地址布局**

<!-- src: P0160-41 -->
接下来考察四级页表的情形。其布局与五级页表相似，但受限于 48 位；图 3-9 展示了这种布局。

<!-- src: P0160-42 -->
![PDF 第 160 页矢量图或表格原页快照](../images/page-0160-vector-snapshot.png)


<!-- page: 161 -->

<!-- src: P0161-01 -->
```text
0xffffffffffffffff
```

<!-- src: P0161-02 -->
### （空洞）

<!-- src: P0161-03 -->
```text
0xffffffffffe00000
8MiB    vsyscalls
0xffffffffff600000
```

<!-- src: P0161-04 -->
### 模块映射空间：1 GiB；启用 KASLR 时为 1.5 GiB

<!-- src: P0161-05 -->
```text
0xffffffffc0000000 = MODULES_VADDR
```

<!-- src: P0161-06 -->
### 内核代码映射：1 GiB；启用 KASLR 时为 512 MiB

<!-- src: P0161-07 -->
```text
0xffffffff80000000 = __START_KERNEL_map
```

<!-- src: P0161-08 -->
### （空洞）

<!-- src: P0161-09 -->
```text
0xffffffff00000000 = EFI_VA_START
```

<!-- src: P0161-10 -->
### EFI 区域映射空间：64 GiB

<!-- src: P0161-11 -->
```text
0xffffffef00000000 = EFI_VA_END
```

<!-- src: P0161-12 -->
### （空洞）

<!-- src: P0161-13 -->
```text
0xffffff8000000000
```

<!-- src: P0161-14 -->
### %esp 修正栈：0.5 TiB

<!-- src: P0161-15 -->
```text
0xffffff0000000000 = ESPFIX_BASE_ADDR
```

<!-- src: P0161-16 -->
### （空洞）

<!-- src: P0161-17 -->
```text
0xfffffe8000000000
0.5TiB    cpu_entry_area 映射
0xfffffe0000000000
```

<!-- src: P0161-18 -->
### （空洞）

<!-- src: P0161-19 -->
```text
0xfffffc0000000000
```

<!-- src: P0161-20 -->
### KASAN 影子内存：16 TiB

<!-- src: P0161-21 -->
```text
0xffffec0000000000
```

<!-- src: P0161-22 -->
### （空洞）

<!-- src: P0161-23 -->
```text
0xffffeb0000000000
```

<!-- src: P0161-24 -->
### 虚拟内存映射：1 TiB

<!-- src: P0161-25 -->
```text
0xffffea0000000000 = VMEMMAP_START
```

<!-- src: P0161-26 -->
### （空洞）

<!-- src: P0161-27 -->
```text
0xffffe90000000000 = VMALLOC_END + 1
```

<!-- src: P0161-28 -->
### vmalloc/ioremap 空间：32 TiB

<!-- src: P0161-29 -->
```text
0xffffc90000000000 = VMALLOC_START
```

<!-- src: P0161-30 -->
### （空洞）

<!-- src: P0161-31 -->
```text
0xffffc88000000000
```

<!-- src: P0161-32 -->
### 直接映射：64 TiB

<!-- src: P0161-33 -->
```text
0xffff888000000000 = PAGE_OFFSET
```

<!-- src: P0161-34 -->
### 用于 PTI 的 LDT 重映射：0.5 TiB

<!-- src: P0161-35 -->
```text
0xffff880000000000
```

<!-- src: P0161-36 -->
### 虚拟机监控器保留空间：8 TiB

<!-- src: P0161-37 -->
### 虚拟

<!-- src: P0161-38 -->
```text
0xffff800000000000
```

<!-- src: P0161-39 -->
### 地址

<!-- src: P0161-40 -->
**图 3-9：x86-64 四级页表的内核虚拟地址布局**

<!-- src: P0161-41 -->
![PDF 第 161 页矢量图或表格原页快照](../images/page-0161-vector-snapshot.png)

<!-- page: 162 -->

<!-- src: P0162-01 -->
## 3.3 直接映射

<!-- src: P0162-02 -->
由于我们限制了最大物理内存量，同时又拥有极其庞大的 64 位地址空间，内核便能够直接将所有可访问的物理内存映射到内核地址空间；它确实这样做了，这种映射称为直接映射。

<!-- src: P0162-03 -->
这极为方便：它使虚拟地址与物理地址之间的转换变得异常简单，并使绝大多数内核内存操作都无须操纵页表映射。

<!-- src: P0162-04 -->
我们将考察直接映射，也将考察在内核初始化早期如何引导建立它。如此详细地讨论这一过程，不只是因为了解直接映射如何建立既有趣又重要，还因为它能让我们深入理解虚拟内存与物理内存之间的相互作用，以及二者具体如何映射。

<!-- src: P0162-05 -->
直接映射位于 `PAGE_OFFSET`；在 x86-64 上，它对应于 `__PAGE_OFFSET`。设置 `CONFIG_DYNAMIC_MEMORY_LAYOUT` 时，它会对应到外部定义的变量 `page_offset_base`，该变量可随 KASLR 而变化。

<!-- src: P0162-06 -->
物理地址通过 `__va()`（宏形式）或 `phys_to_virt()`（内联函数形式，作用等同于直接调用 `__va()`）转换为虚拟地址。反向转换则通过 `__pa()` 或 `virt_to_phys()` 完成，如清单 3-5 所示。

<!-- src: P0162-07; exact source code -->
```text
42  #define __pa(x)         __phys_addr((unsigned long)(x))
...
59  #define __va(x)                 ((void *)((unsigned long)(x)+PAGE_OFFSET))
Listing 3-5: arch/x86/include/asm/page.h: __pa() and __va()
```

<!-- src: P0162-08 -->
借助直接映射，从物理地址转换为虚拟地址再简单不过：只需加上 `PAGE_OFFSET` 偏移即可得到结果。

<!-- src: P0162-09 -->
然而，从虚拟地址转换为物理地址更为复杂。该函数允许转换来自直接映射虚拟范围的内核地址，也允许转换来自内核代码映射的内核地址（内核 ELF 映像加载于此），因此必须区分这两种情况。

<!-- src: P0162-10 -->
具体逻辑位于 `__phys_addr_nodebug()`：它首先从地址中减去 `__START_KERNEL_map`。如清单 3-6 所示，`__START_KERNEL_map` 是包含内核代码映射的内核虚拟地址空间的起始位置（此处未计入 KASLR）。

<!-- src: P0162-11; exact source code, continues on physical page 163 -->
```text
19  static __always_inline unsigned long __phys_addr_nodebug(unsigned long x)
20  {
21          unsigned long y = x - __START_KERNEL_map;
22
23          /* use the carry flag to determine if x was < __START_KERNEL_map */
24          x = y + ((x > y) ? phys_base : (__START_KERNEL_map - PAGE_OFFSET));
25
26          return x;
27  }
```

<!-- page: 163 -->

<!-- src: P0163-01; exact listing caption continuation -->
```text
Listing 3-6: arch/x86/include/asm/page_64.h: __phys_addr_nodebug()
```

<!-- src: P0163-02 -->
由于内核将代码映射放在比直接映射更高的地址，`y` 要么为负（意味着该地址不在内核代码映射中），要么为正且等于相对于 `__START_KERNEL_map` 的偏移。然后，我们利用这一点确定该地址在两个区域中的哪一个区域内，并计算相应偏移。如果它位于内核代码映射中，就还要加上 `phys_base` 中设置的任何 KASLR 调整量。

<!-- src: P0163-03 -->
### 3.3.1 引导建立直接映射

<!-- src: P0163-04 -->
在 x86-64 内存初始化的这一早期阶段，我们遇到了某种先有鸡还是先有蛋的问题。要访问页表，必须使用直接映射查找物理地址；但要做到这一点，又必须先把页表映射好。

<!-- src: P0163-05 -->
为解决这一问题，内核在自身的 ELF 映像中预留了一小块内存：`early_pgt_alloc`。这个缓冲区用于存放为直接映射最先分配的页表。PGD 已经作为 `init_mm` 的一部分指定为 `swapper_pg_dir`（而后者又指向 `init_top_pgt`），因此只需要生成其下方的页表。

<!-- src: P0163-06 -->
即使在大页不可用的最坏情况下，这块空间也必须足够。此时，每对齐的 2 MiB 物理内存，都需要分别为 P4D、PUD、PMD 和 PTE 目录分配一个 4 KiB 页。

<!-- src: P0163-07 -->
`early_pgt_alloc` 在早期内核 ELF 映像的 `brk` 节中预留一部分空间；但要访问它，必须通过 `extend_brk()` 请求。这由 `early_alloc_pgt_buf()` 完成：它建立包含这些早期页表的 `pgt_buf`，将 `pgt_buf_start` 设为缓冲区起点，将 `pgt_buf_end` 设为缓冲区当前已使用部分的独占末端，并以 `pgt_buf_top` 表示容量，如清单 3-7 所示。

<!-- src: P0163-08; exact source code -->
```text
187  RESERVE_BRK(early_pgt_alloc, INIT_PGT_BUF_SIZE);
188  void  __init early_alloc_pgt_buf(void)
189  {
190          unsigned long tables = INIT_PGT_BUF_SIZE;
191          phys_addr_t base;
192
193          base = __pa(extend_brk(tables, PAGE_SIZE));
194
195          pgt_buf_start = base >> PAGE_SHIFT;
196          pgt_buf_end = pgt_buf_start;
197          pgt_buf_top = pgt_buf_start + (tables >> PAGE_SHIFT);
198  }
Listing 3-7: arch/x86/mm/init.c: early_alloc_pgt_buf()
```

<!-- src: P0163-09 -->
在 x86-64 上，由于特定于体系结构的原因，我们在进行任何其他操作之前，绝对必须能够访问“ISA”内存范围（即物理内存的第一个兆字节），

<!-- page: 164 -->

<!-- src: P0164-01; continuation of P0163-09 -->
所以这块预留空间必须既能容纳映射该范围所需的页表，也能容纳映射未来页表分配位置所需的页表。

<!-- src: P0164-02 -->
### 3.3.2 初始化直接映射

<!-- src: P0164-03 -->
页表数量由 `INIT_PGD_PAGE_TABLES` 决定：四级页表为 3，五级页表为 4。实际需要预留的页数随后翻倍，并设置为 `INIT_PGD_PAGE_COUNT`，以覆盖 ISA 区域和页表区域。不过，如果应用了 KASLR（即直接映射在虚拟内存中的位置产生随机偏移），还必须考虑一种更坏的情形：偏移使这些映射跨越 PGD 条目边界，此时需要分配两倍数量的页。因此，在这种情况下，`INIT_PGD_PAGE_COUNT` 等于 PGD 以下页表层级数量的四倍，而不是两倍。

<!-- src: P0164-04 -->
直接映射连同其他初始化工作，在引导期间由 `init_mem_mapping()` 建立。该函数使用早期引导内存分配器的 `memblocks` 抽象，确定需要映射的物理内存；清单 3-8 展示了它，省略了 32 位情形和一些与这里讨论无关的代码。

<!-- src: P0164-05; exact source code, continues on physical page 165 -->
```text
738  void __init init_mem_mapping(void)
739  {
740          unsigned long end;
741
742          pti_check_boottime_disable();
743          probe_page_size_mask();
744          setup_pcid();
...
747          end = max_pfn << PAGE_SHIFT;
...
752          /* the ISA range is always mapped regardless of memory holes */
753          init_memory_mapping(0, ISA_END_ADDRESS, PAGE_KERNEL);
754
755          /* Init the trampoline, possibly with KASLR memory offset */
756          init_trampoline();
757
758           /*
759           * If the allocation is in bottom-up direction, we setup direct
mapping
760           * in bottom-up, otherwise we setup direct mapping in top-down.
761            */
762          if (memblock_bottom_up()) {
763                  unsigned long kernel_end = __pa_symbol(_end);
764
765                    /*
766                   * we need two separate calls here. This is because we want to
767                   * allocate page tables above the kernel. So we first map
```

<!-- page: 165 -->

<!-- src: P0165-01; exact source code continuation -->
```text
768                   * [kernel_end, end) to make memory above the kernel be mapped
769                   * as soon as possible. And then use page tables allocated
above
770                   * the kernel to map [ISA_END_ADDRESS, kernel_end).
771                     */
772                  memory_map_bottom_up(kernel_end, end);
773                  memory_map_bottom_up(ISA_END_ADDRESS, kernel_end);
774          } else {
775                  memory_map_top_down(ISA_END_ADDRESS, end);
776           }
...
793  }
Listing 3-8: arch/x86/mm/init.c: Simplified init_mem_mapping()
```

<!-- src: P0165-02 -->
`pti_check_boottime_disable()`、`setup_pcid()` 和 `init_trampoline()` 函数都用于缓解 Meltdown 漏洞，超出了这里的讨论范围。

<!-- src: P0165-03 -->
不过，`probe_page_size_mask()` 与这里有关。它通过一个掩码确定哪些页标志可用，同时确定是否启用了 2 MiB 和 1 GiB 大页。下面看清单 3-9；其中删去了无关的页标志掩码代码。

<!-- src: P0165-04; exact source code -->
```text
225  static void __init probe_page_size_mask(void)
226  {
227           /*
228           * For pagealloc debugging, identity mapping will use small pages.
229           * This will simplify cpa(), which otherwise needs to support
splitting
230           * large pages into small in interrupt context, etc.
231            */
232          if (boot_cpu_has(X86_FEATURE_PSE) && !debug_pagealloc_enabled())
233                  page_size_mask |= 1 << PG_LEVEL_2M;
234           else
235                  direct_gbpages = 0;
236
237          /* Enable PSE if available */
238          if (boot_cpu_has(X86_FEATURE_PSE))
239                  cr4_set_bits_and_update_boot(X86_CR4_PSE);
...
254          /* Enable 1 GB linear kernel mappings if available: */
255          if (direct_gbpages && boot_cpu_has(X86_FEATURE_GBPAGES)) {
256                  printk(KERN_INFO "Using GB pages for direct mapping\n");
257                  page_size_mask |= 1 << PG_LEVEL_1G;
258          } else {
259                  direct_gbpages = 0;
260           }
261  }
```

<!-- page: 166 -->

<!-- src: P0166-01; exact source listing caption -->
```text
Listing 3-9: arch/x86/mm/init.c: Simplified probe_page_size_mask()
```

<!-- src: P0166-02 -->
首先，我们同时检查指示 2 MiB 页可用的 CPU 标志 `X86_FEATURE_PSE`，以及 `debug_pagealloc_enabled()` 函数，后者指示是否设置了 `CONFIG_DEBUG_PAGEALLOC`、以及是否为早期内存初始化启用了这种调试模式，以确定 2 MiB 页是否可用。由于任何稍微现代一些的 x86-64 CPU 都支持 2 MiB 大页，真正决定这些大页能否使用的其实是该调试标志。

<!-- src: P0166-03 -->
接着，如果 2 MiB 页可用（这也是 1 GiB 大页可用的前提），且设置了 `X86_FEATURE_GBPAGES`（即 CPU 支持 1 GiB 大页；同样，任何现代 x86-64 CPU 都支持），我们便启用这种页尺寸。

<!-- src: P0166-04 -->
请注意，该函数会设置全局变量 `direct_gbpages` 和 `page_size_mask`；早期直接映射逻辑的其余部分会使用它们。

<!-- src: P0166-05 -->
我们稍后再看这些页从哪里分配。现在先考察映射是如何执行的。我们有两种选择：

<!-- src: P0166-06 -->
1. 使用 `memory_map_bottom_up()` 自下而上分配：先从全局变量 `_end` 所确定的内核映像映射末端，映射到由全局变量 `max_pfn` 确定的可用物理内存末端；然后从 ISA 映射末端 `ISA_END_ADDRESS`，映射到内核映射末端。

<!-- src: P0166-07 -->
2. 使用 `memory_map_top_down()` 自上而下分配：从可用物理内存末端开始，一直映射到 ISA 映射末端。

<!-- src: P0166-08 -->
**注意：**全局变量 `max_pfn` 明确指示可用物理内存的末端，并设定直接映射的上界。它在引导过程的很早阶段便已确定。

<!-- src: P0166-09 -->
选用哪一种方法，取决于我们希望页表分配在何处。若自下而上分配，它们会紧接在内核映像之后；若自上而下分配（默认方式），它们会分配在内存中尽可能高的位置。方向由 `memblock_bottom_up()` 决定。

<!-- src: P0166-10 -->
**注意：**启用了内存热插拔，且设置了 `movable_node` 内核命令行参数，就是会选择自下而上分配的一个例子。这会将可热插拔内存全部标记为属于 `ZONE_MOVABLE`。因此，为避免不可移动的页表分配落在可热插拔内存中（这种内存的物理地址会高于内核映像），我们会倾向于把页表分配在尽可能低的位置。还要注意，内核映像的加载位置，是高于它的物理内存在总体上可用且不会发生重叠的最低位置）。

<!-- src: P0166-11 -->
下面通过清单 3-10 考察 `memory_map_bottom_up()` 执行的自下而上映射。

<!-- page: 167 -->

<!-- src: P0167-01; exact source code -->
```text
677  static void __init memory_map_bottom_up(unsigned long map_start,
678                                          unsigned long map_end)
679  {
680          unsigned long next, start;
681          unsigned long mapped_ram_size = 0;
682          /* step_size need to be small so pgt_buf from BRK could cover it */
683          unsigned long step_size = PMD_SIZE;
684
685          start = map_start;
686          min_pfn_mapped = start >> PAGE_SHIFT;
...
694          while (start < map_end) {
695                  if (step_size && map_end - start > step_size) {
696                          next = round_up(start + 1, step_size);
697                          if (next > map_end)
698                                  next = map_end;
699                  } else {
700                          next = map_end;
701                    }
702
703                  mapped_ram_size += init_range_memory_mapping(start, next);
704                  start = next;
705
706                  if (mapped_ram_size >= step_size)
707                          step_size = get_new_step_size(step_size);
708           }
709  }
Listing 3-10: arch/x86/mm/init.c: memory_map_bottom_up()
```

<!-- src: P0167-02 -->
我们从 `map_start` 到独占上界 `map_end` 初始化直接映射。每次最多分配 `step_size` 大小的内存。如果起点未按 `step_size` 对齐，就先分配一个块，直到下一个按该步长对齐的物理地址；此后每次分配一个 `step_size` 大小的块，直到与映射末端之间只剩一个步长的距离（注意，步长可以随时间增大！）。

<!-- src: P0167-03 -->
初始步长等于 `PMD_SIZE`，即 2 MiB。正如注释所说，选择这一大小是为了确保前述 `pgt_buf` 有足够空间分配页表。因为在最坏情况下，缓冲区耗尽之前，我们只能映射一个 PTE 目录所能覆盖的、已对齐的映射范围；又因为每次最多分配到下一个按步长对齐的地址，所以步长应为 2 MiB（一个 PTE 目录的 512 个 4 KiB 条目所能映射的地址空间大小）。

<!-- src: P0167-04 -->
这段逻辑位于循环开始处：每个内存块由 `init_range_memory_mapping()` 分配，下一步的步长则由 `get_new_step_size()` 决定。我们很快会讨论实际分配过程。

<!-- page: 168 -->

<!-- src: P0168-01 -->
接下来，通过清单 3-11 考察 `get_new_step_size()` 如何确定下一步的步长。

<!-- src: P0168-02; exact source code -->
```text
583  static unsigned long __init get_new_step_size(unsigned long step_size)
584  {
585           /*
586           * Initial mapped size is PMD_SIZE (2M).
587           * We can not set step_size to be PUD_SIZE (1G) yet.
588           * In worse case, when we cross the 1G boundary, and
589           * PG_LEVEL_2M is not set, we will need 1+1+512 pages (2M + 8k)
590           * to map 1G range with PTE. Hence we use one less than the
591           * difference of page table level shifts.
592            *
593           * Don't need to worry about overflow in the top-down case, on 32bit,
594           * when step_size is 0, round_down() returns 0 for start, and that
595           * turns it into 0x100000000ULL.
596           * In the bottom-up case, round_up(x, 0) returns 0 though too, which
597           * needs to be taken into consideration by the code below.
598            */
599          return step_size << (PMD_SHIFT - PAGE_SHIFT - 1);
600  }
Listing 3-11: arch/x86/mm/init.c: get_new_step_size()
```

<!-- src: P0168-03 -->
正如注释所述，在没有大页支持、且跨越页边界的最坏情况下，映射 1 GiB 地址空间需要分配 512 个 PTE 页，即 2 MiB；此外，还要为每一级更高层页表各分配 4 KiB。这段注释对于五级页表并不正确，因为此时跨越 512 GiB 边界需要新的 P4D、PUD 和 PMD，额外空间总计为 12 KiB。

<!-- src: P0168-04 -->
无论如何，解决方法就是简单地除以 2，使所需空间降为上述最坏情况的一半，从而确保有足够的直接映射空间容纳它。

<!-- src: P0168-05 -->
清单 3-12 展示了反方向的映射，由 `memory_map_top_down()` 执行。

<!-- src: P0168-06; exact source code, continues on physical page 169 -->
```text
612  static void __init memory_map_top_down(unsigned long map_start,
613                                         unsigned long map_end)
614  {
615          unsigned long real_end, last_start;
616          unsigned long step_size;
617          unsigned long addr;
618          unsigned long mapped_ram_size = 0;
619
620           /*
621           * Systems that have many reserved areas near top of the memory,
622           * e.g. QEMU with less than 1G RAM and EFI enabled, or Xen, will
623           * require lots of 4K mappings which may exhaust pgt_buf.
624           * Start with top-most PMD_SIZE range aligned at PMD_SIZE to ensure
```

<!-- page: 169 -->

<!-- src: P0169-01; exact source code continuation -->
```text
625           * there is enough mapped memory that can be allocated from
626           * memblock.
627            */
628          addr = memblock_phys_alloc_range(PMD_SIZE, PMD_SIZE, map_start,
629                                               map_end);
630          memblock_phys_free(addr, PMD_SIZE);
631          real_end = addr + PMD_SIZE;
632
633          /* step_size need to be small so pgt_buf from BRK could cover it */
634          step_size = PMD_SIZE;
635          max_pfn_mapped = 0; /* will get exact value next */
636          min_pfn_mapped = real_end >> PAGE_SHIFT;
637          last_start = real_end;
638
639           /*
640           * We start from the top (end of memory) and go to the bottom.
641           * The memblock_find_in_range() gets us a block of RAM from the
642           * end of RAM in [min_pfn_mapped, max_pfn_mapped) used as new pages
643           * for page table.
644            */
645          while (last_start > map_start) {
646                  unsigned long start;
647
648                  if (last_start > step_size) {
649                          start = round_down(last_start - 1, step_size);
650                          if (start < map_start)
651                                  start = map_start;
652                  } else
653                          start = map_start;
654                  mapped_ram_size += init_range_memory_mapping(start,
655                                                                last_start);
656                  last_start = start;
657                  min_pfn_mapped = last_start >> PAGE_SHIFT;
658                  if (mapped_ram_size >= step_size)
659                          step_size = get_new_step_size(step_size);
660           }
661
662          if (real_end < map_end)
663                  init_range_memory_mapping(real_end, map_end);
664  }
Listing 3-12: arch/x86/mm/init.c: memory_map_top_down()
```

<!-- src: P0169-02 -->
这比 `memory_map_bottom_up()` 复杂得多，虽然总体方法相同，只是按相反方向进行。

<!-- src: P0169-03 -->
首先，该函数做了一件相当不寻常的事：它从 `memblock`（一种早期内存分配器，超出本书范围）分配物理内存，调用 `memblock_phys_alloc_range()`，请求大小为 `PMD_SIZE` 且对齐要求为

<!-- page: 170 -->

<!-- src: P0170-01; continuation of P0169-03 -->
`PMD_SIZE` 的内存，取得分配到的物理地址后，立即通过 `memblock_phys_free()` 将其释放。

<!-- src: P0170-02 -->
这么做并非为了实际分配内存，而是为了找出最后一个大小和对齐均为 `PMD_SIZE`（2 MiB）的物理连续块。这里有一件重要的事：这种分配与直接映射的分配类似，除非 `memblock_bottom_up()` 返回 true，否则将自上而下进行；而如果它确实返回 true，我们就会采用自下而上的方式，因此可以放心地假定这里得到的是自上而下的结果。

<!-- src: P0170-03 -->
正如注释所说，这样做是因为物理内存的高地址端可能存在许多保留内存块。若是如此，我们尝试分配某个内存块时，最终可能只能分配其中一小部分，以致 `pgt_buf` 耗尽，而其中又没有足够空间保存更多页表。预先留出一个已对齐的 2 MiB 页表空间，应该绰绰有余。

<!-- src: P0170-04 -->
此后，流程与 `memory_map_bottom_up()` 相同，只是方向相反；另外还会调用一次 `init_range_memory_mapping()`，映射之前跳过的 `memblock` 分配范围之后的所有内存。

<!-- src: P0170-05 -->
我们已经看过如何决定分配哪些内存范围、按什么顺序分配，以及如何引导建立直接内存映射；现在需要考察映射究竟如何执行。它由 `init_range_memory_mapping()` 完成，而该函数又会调用 `init_memory_mapping()`。

<!-- src: P0170-06; source extraction includes a prose introduction before code -->
清单 3-13 展示了 `init_range_memory_mapping()`。

```text
542  /*
543   * We need to iterate through the E820 memory map and create direct mappings
544   * for only E820_TYPE_RAM and E820_KERN_RESERVED regions. We cannot simply
545   * create direct mappings for all pfns from [0 to max_low_pfn) and
546   * [4GB to max_pfn) because of possible memory holes in high addresses
547   * that cannot be marked as UC by fixed/variable range MTRRs.
548   * Depending on the alignment of E820 ranges, this may possibly result
549   * in using smaller size (i.e. 4K instead of 2M or 1G) page tables.
550   *
551   * init_mem_mapping() calls init_range_memory_mapping() with big range.
552   * That range would have hole in the middle or ends, and only ram parts
553   * will be mapped in init_range_memory_mapping().
554   */
555  static unsigned long __init init_range_memory_mapping(
556                                             unsigned long r_start,
557                                             unsigned long r_end)
558  {
559          unsigned long start_pfn, end_pfn;
560          unsigned long mapped_ram_size = 0;
561          int i;
562
563          for_each_mem_pfn_range(i, MAX_NUMNODES, &start_pfn, &end_pfn, NULL) {
564                  u64 start = clamp_val(PFN_PHYS(start_pfn), r_start, r_end);
```

<!-- page: 171 -->

<!-- src: P0171-01; exact source code continuation -->
```text
565                  u64 end = clamp_val(PFN_PHYS(end_pfn), r_start, r_end);
566                  if (start >= end)
567                          continue;
568
569                    /*
570                   * if it is overlapping with brk pgt, we need to
571                   * alloc pgt buf from memblock instead.
572                     */
573                  can_use_brk_pgt = max(start, (u64)pgt_buf_end<<PAGE_SHIFT) >=
574                                      min(end, (u64)pgt_buf_top<<PAGE_SHIFT);
575                  init_memory_mapping(start, end, PAGE_KERNEL);
576                  mapped_ram_size += end - start;
577                  can_use_brk_pgt = true;
578           }
579
580          return mapped_ram_size;
581  }
Listing 3-13: arch/x86/mm/init.c: init_range_memory_mapping()
```

<!-- src: P0171-02 -->
这是从 `r_start` 到独占上界 `r_end` 映射内存范围的核心方法。关键在于，该函数通过 `for_each_mem_pfn_range()`，只检查指定范围内物理上可用的内存，排除内存空洞。

<!-- src: P0171-03 -->
每个内存块的起止范围通过 `clamp_val()` 限制在输入范围内，也就是保持在 `r_start` 和 `r_end` 之间。由于钳制使用包含端点的范围，而且钳制也可能使起点超过终点，因此紧接着就会检查所得到的范围是否仍然有效。

<!-- src: P0171-04 -->
在调用核心内存映射函数 `init_memory_mapping()` 执行实际映射之前，会根据这块空间是否已耗尽来设置全局变量 `can_use_brk_pgt`，如清单 3-14 所示。

<!-- src: P0171-05; exact source code, continues on physical page 172 -->
```text
519  unsigned long __ref init_memory_mapping(unsigned long start,
520                                          unsigned long end, pgprot_t prot)
521  {
522          struct map_range mr[NR_RANGE_MR];
523          unsigned long ret = 0;
524          int nr_range, i;
525
526          pr_debug("init_memory_mapping: [mem %#010lx-%#010lx]\n",
527                 start, end - 1);
528
529          memset(mr, 0, sizeof(mr));
530          nr_range = split_mem_range(mr, 0, start, end);
531
532          for (i = 0; i < nr_range; i++)
533                  ret = kernel_physical_mapping_init(mr[i].start, mr[i].end,
534                                                          mr[i].page_size_mask,
```

<!-- page: 172 -->

<!-- src: P0172-01; exact source code continuation -->
```text
535                                                          prot);
536
537          add_pfn_range_mapped(start >> PAGE_SHIFT, ret >> PAGE_SHIFT);
538
539          return ret >> PAGE_SHIFT;
540  }
Listing 3-14: arch/x86/mm/init.c: init_memory_mapping()
```

<!-- src: P0172-02 -->
这是执行映射的基础函数。请注意，`init_mem_mapping()` 首先会直接对 ISA 内存范围调用该函数，因为我们知道在 x86-64 体系结构上，整个 ISA 范围都应当可访问。

<!-- src: P0172-03 -->
如果一个范围中的一部分按 2 MiB 或 1 GiB 对齐，我们就能使用大页来映射它；但不能保证整个范围都已对齐，所以可能需要用多种页尺寸完成映射。考虑最坏情况，我们可能需要分配 4 KiB、2 MiB、1 GiB、2 MiB 和 4 KiB 页，即五段不同页尺寸的映射，如图 3-10 所示。

<!-- src: P0172-04; exact figure address labels -->
```text
0x3fdff000
0x80201000
0x3fe00000
0x80200000
0x40000000                            0x80000000
```

<!-- src: P0172-05 -->
起点　终点

<!-- src: P0172-06 -->
1 GiB 边界

<!-- src: P0172-07 -->
2 MiB 边界

<!-- src: P0172-08 -->
4 KiB 边界

<!-- src: P0172-09 -->
**图 3-10：最坏情况下直接映射所用页尺寸的组合**

<!-- src: P0172-10 -->
我们将这种最大映射范围数保存在 `NR_RANGE_MR` 中。我们使用 `struct map_range` 数据类型跟踪这些内存范围，如清单 3-15 所示。

<!-- src: P0172-11; exact source code -->
```text
204  struct map_range {
205          unsigned long start;
206          unsigned long end;
207          unsigned page_size_mask;
208  };
Listing 3-15: arch/x86/mm/init.c: struct map_range
```

<!-- src: P0172-12 -->
对于每一种可能的页尺寸，我们维护 `NR_RANGE_MR` 个这种对象，并通过 `split_mem_range()` 填充它们。随后会使用这些范围执行实际的页映射。因此，该函数把输入范围分成最多五个内存范围，并通过 `save_mr()` 保存每一段，如清单 3-16 所示。

<!-- src: P0172-13 -->
![PDF 第 172 页矢量图或表格原页快照](../images/page-0172-vector-snapshot.png)

<!-- page: 173 -->

<!-- src: P0173-01; exact source code -->
```text
311  static int __meminit save_mr(struct map_range *mr, int nr_range,
312                               unsigned long start_pfn, unsigned long end_pfn,
313                               unsigned long page_size_mask)
314  {
315          if (start_pfn < end_pfn) {
316                  if (nr_range >= NR_RANGE_MR)
317                          panic("run out of range for init_memory_mapping\n");
318                  mr[nr_range].start = start_pfn<<PAGE_SHIFT;
319                  mr[nr_range].end   = end_pfn<<PAGE_SHIFT;
320                  mr[nr_range].page_size_mask = page_size_mask;
321                    nr_range++;
322           }
323
324          return nr_range;
325  }
Listing 3-16: arch/x86/mm/init.c: save_mr()
```

<!-- src: P0173-02 -->
是否确实为有效范围的检查在此进行；无效的内存范围根本不会被保存。这意味着，我们可以直接计算到下一个对齐地址的内存范围并调用 `save_mr()`，而无须每次分别检查。

<!-- src: P0173-03 -->
此外，该函数会检查范围，从而避免原本可能导致缓冲区溢出的编程错误。它返回可能已增加的 `nr_range` 索引，使调用者能够遍历数组中的所有有效范围。

<!-- src: P0173-04 -->
`split_mem_range()` 先按页尺寸从小到大移动，将这部分称为头部页；然后按从大到小移动，将这部分称为尾部页。对于每一段，如果存在相应范围，就调用 `save_mr()` 保存。我们会分别考察该函数的头部和尾部，从清单 3-17 中的头部开始。

<!-- src: P0173-05; exact source code, continues next page -->
```text
386  static int __meminit split_mem_range(struct map_range *mr, int nr_range,
387                                       unsigned long start,
388                                       unsigned long end)
389  {
390          unsigned long start_pfn, end_pfn, limit_pfn;
391          unsigned long pfn;
392          int i;
393
394          limit_pfn = PFN_DOWN(end);
395
396          /* head if not big page alignment ? */
397          pfn = start_pfn = PFN_DOWN(start);
...
410          end_pfn = round_up(pfn, PFN_DOWN(PMD_SIZE));
411
412          if (end_pfn > limit_pfn)
```

<!-- page: 174 -->

<!-- src: P0174-01; exact source code continuation -->
```text
413                  end_pfn = limit_pfn;
414          if (start_pfn < end_pfn) {
415                  nr_range = save_mr(mr, nr_range, start_pfn, end_pfn, 0);
416                  pfn = end_pfn;
417           }
418
419          /* big page (2M) range */
420          start_pfn = round_up(pfn, PFN_DOWN(PMD_SIZE));
...
424          end_pfn = round_up(pfn, PFN_DOWN(PUD_SIZE));
425          if (end_pfn > round_down(limit_pfn, PFN_DOWN(PMD_SIZE)))
426                  end_pfn = round_down(limit_pfn, PFN_DOWN(PMD_SIZE));
...
429          if (start_pfn < end_pfn) {
430                  nr_range = save_mr(mr, nr_range, start_pfn, end_pfn,
431                                  page_size_mask & (1<<PG_LEVEL_2M));
432                  pfn = end_pfn;
433           }
...
436          /* big page (1G) range */
437          start_pfn = round_up(pfn, PFN_DOWN(PUD_SIZE));
438          end_pfn = round_down(limit_pfn, PFN_DOWN(PUD_SIZE));
439          if (start_pfn < end_pfn) {
440                  nr_range = save_mr(mr, nr_range, start_pfn, end_pfn,
441                                  page_size_mask &
442                                   ((1<<PG_LEVEL_2M)|(1<<PG_LEVEL_1G)));
443                  pfn = end_pfn;
444           }
Listing 3-17: arch/x86/mm/init.c: split_mem_range() head pages
```

<!-- src: P0174-02 -->
下面考察头部页的处理逻辑：

<!-- src: P0174-03 -->
**4 KiB 头部页：**将 `pfn` 设为 `start_pfn`，即 `start` 参数对应的 PFN；将 `end_pfn` 设为下一个按 2 MiB 对齐的 PFN（或终点 PFN）。如果范围有效，就保存它，并把 `pfn` 设为 2 MiB 页范围的起点。

<!-- src: P0174-04 -->
**2 MiB 头部页：**将 `start_pfn` 设为范围内第一个按 2 MiB 对齐的 PFN，将 `end_pfn` 设为第一个按 1 GiB 对齐的 PFN。如果所得范围无效，则改将 `end_pfn` 设为最后一个按 2 MiB 对齐的 PFN。如果范围有效，就保存它并将 `pfn` 更新为 `end_pfn`。

<!-- src: P0174-05 -->
**1 GiB 头部页：**将 `start_pfn` 设为第一个按 1 GiB 对齐的 PFN，将 `end_pfn` 设为 `limit_pfn` 之前最后一个按 1 GiB 对齐的 PFN；请注意，`limit_pfn` 是独占上界。因此，这个范围可以包含多个 1 GiB 页。如果范围有效，就保存它，并将 `pfn` 设为 `end_pfn`。同时设置 2 MiB 和 1 GiB 两种页尺寸标志。

<!-- src: P0174-06 -->
下面通过清单 3-18 考察 `split_mem_range()` 的余下部分。

<!-- src: P0174-07; exact source code, continues next page -->
```text
446          /* tail is not big page (1G) alignment */
```

<!-- page: 175 -->

<!-- src: P0175-01; exact source code continuation -->
```text
447          start_pfn = round_up(pfn, PFN_DOWN(PMD_SIZE));
448          end_pfn = round_down(limit_pfn, PFN_DOWN(PMD_SIZE));
449          if (start_pfn < end_pfn) {
450                  nr_range = save_mr(mr, nr_range, start_pfn, end_pfn,
451                                  page_size_mask & (1<<PG_LEVEL_2M));
452                  pfn = end_pfn;
453           }
...
456          /* tail is not big page (2M) alignment */
457          start_pfn = pfn;
458          end_pfn = limit_pfn;
459          nr_range = save_mr(mr, nr_range, start_pfn, end_pfn, 0);
460
461          if (!after_bootmem)
462                  adjust_range_page_size_mask(mr, nr_range);
463
464          /* try to merge same page size and continuous */
465          for (i = 0; nr_range > 1 && i < nr_range - 1; i++) {
466                  unsigned long old_start;
467                  if (mr[i].end != mr[i+1].start ||
468                      mr[i].page_size_mask != mr[i+1].page_size_mask)
469                          continue;
470                  /* move it */
471                  old_start = mr[i].start;
472                  memmove(&mr[i], &mr[i+1],
473                          (nr_range - 1 - i) * sizeof(struct map_range));
474                  mr[i--].start = old_start;
475                    nr_range--;
476           }
477
478          for (i = 0; i < nr_range; i++)
479                  pr_debug(" [mem %#010lx-%#010lx] page %s\n",
480                                  mr[i].start, mr[i].end - 1,
481                                     page_size_string(&mr[i]));
482
483          return nr_range;
484  }
Listing 3-18: arch/x86/mm/init.c: split_mem_range() tail pages and merge
```

<!-- src: P0175-02 -->
尾部页的处理逻辑如下：

<!-- src: P0175-03 -->
**2 MiB 尾部页：**将 `start_pfn` 设为下一个按 2 MiB 对齐的页，将 `end_pfn` 设为最后一个按 2 MiB 对齐的页。如果范围有效，就保存它，并将 `pfn` 设为该范围的末端。

<!-- src: P0175-04 -->
**4 KiB 尾部页：**将 `start_pfn` 设为前一步停下的位置，将 `end_pfn` 设为 `limit_pfn`，以涵盖所有剩余页；如果范围有效，就保存它。

<!-- page: 176 -->

<!-- src: P0176-01 -->
请注意，`PFN_DOWN()` 只是对输入的物理地址向下取整，求出相应 PFN。`round_up()` 向上取整到指定的 2 的幂参数的下一个倍数，即按该参数对齐。相应地，`round_down()` 向下取整到下一个对齐值。

<!-- src: P0176-02 -->
用 `round_up()` 或 `round_down()` 按 `PFN_DOWN(PMD_SIZE)` 或 `PFN_DOWN(PUD_SIZE)` 对齐，会使数值分别向上或向下对齐到 2 MiB 或 1 GiB。这是 `split_mem_range()` 运作的关键：它按每种可能的页尺寸，把范围拆成已对齐的页块。

<!-- src: P0176-03 -->
还要注意，每次调用 `save_mr()` 时都会应用全局变量 `page_size_mask`。因此，最终得到的页可能按大页尺寸对齐，但其 `page_size_mask` 字段却被设置为较小的页尺寸。

<!-- src: P0176-04 -->
提取出所有按页尺寸对齐的内存范围后，还需要再执行几个步骤。第一步是调用 `adjust_range_page_size_mask()`，清单 3-19 展示了该函数。

<!-- src: P0176-05 -->
**注意：**仅当全局标志 `after_bootmem` 未设置时，才会调用 `adjust_range_page_size_mask()`。这个标志表示伙伴分配器已经可用，早期阶段的内存分配器不再使用。不过，在我们所考察的直接映射初始化期间，并非如此，所以可以假定该标志未设置。

<!-- src: P0176-06; exact source code, continues next page -->
```text
331  static void __ref adjust_range_page_size_mask(struct map_range *mr,
332                                                           int nr_range)
333  {
334          int i;
335
336          for (i = 0; i < nr_range; i++) {
337                  if ((page_size_mask & (1<<PG_LEVEL_2M)) &&
338                      !(mr[i].page_size_mask & (1<<PG_LEVEL_2M))) {
339                          unsigned long start = round_down(mr[i].start, PMD_SIZE
);
340                          unsigned long end = round_up(mr[i].end, PMD_SIZE);
...
347                          if (memblock_is_region_memory(start, end - start))
348                                  mr[i].page_size_mask |= 1<<PG_LEVEL_2M;
349                    }
350                  if ((page_size_mask & (1<<PG_LEVEL_1G)) &&
351                      !(mr[i].page_size_mask & (1<<PG_LEVEL_1G))) {
352                          unsigned long start = round_down(mr[i].start, PUD_SIZE
);
353                          unsigned long end = round_up(mr[i].end, PUD_SIZE);
354
355                          if (memblock_is_region_memory(start, end - start))
356                                  mr[i].page_size_mask |= 1<<PG_LEVEL_1G;
357                    }
358           }
```

<!-- page: 177 -->

<!-- src: P0177-01; exact source code continuation -->
```text
359  }
Listing 3-19: arch/x86/mm/init.c: adjust_range_page_size_mask()
```

<!-- src: P0177-02 -->
该函数检查每个内存范围是否与物理内存连续；连续区域可能延伸到输入范围之外。因此，即便到目前为止该范围还未标记为可用大页映射，也有机会使用更大的大页来映射它。这项检查由 `memblock_is_region_memory()` 执行。

<!-- src: P0177-03 -->
如果检查通过，就按相应的大页尺寸重新标记该范围，并假定底层映射逻辑会利用已经存在的大页映射（如果存在的话）。

<!-- src: P0177-04 -->
例如，若将某个 4 KiB 页范围调整为 2 MiB，则下一个内存范围试图映射原范围中如今已重新映射为 2 MiB 的部分时，会发现大页映射已经存在。

<!-- src: P0177-05 -->
最后，我们合并页尺寸掩码相同且相邻的内存范围。当全局页尺寸掩码禁止某些页尺寸，导致头部与尾部页范围彼此相邻时，就可能发生这种情况。例如，若 1 GiB 页不可用，我们可能把头部 2 MiB 页映射到第一个按 1 GiB 对齐的 PFN，而把尾部 2 MiB 页映射到最后一个按 2 MiB 对齐的 PFN。

<!-- src: P0177-06 -->
回到清单 3-14 中的 `init_memory_mapping()`，拆分内存范围并建立 `struct map_range` 数组后，还需要通过 `kernel_physical_mapping_init()` 创建实际映射，如清单 3-20 所示。

<!-- src: P0177-07; exact source code -->
```text
781  unsigned long __meminit
782  kernel_physical_mapping_init(unsigned long paddr_start,
783                               unsigned long paddr_end,
784                               unsigned long page_size_mask, pgprot_t prot)
785  {
786          return __kernel_physical_mapping_init(paddr_start, paddr_end,
787                                                page_size_mask, prot, true);
788  }
Listing 3-20: arch/x86/mm/init_64.c: kernel_physical_mapping_init()
```

<!-- src: P0177-08 -->
它只是以 `init` 参数为 true 来调用 `__kernel_physical_mapping_init()`；执行实际映射的主要工作由后者完成。

<!-- src: P0177-09 -->
请注意，所有这些内核映射都使用全局 `struct mm_struct` 值 `init_mm` 跟踪映射。我们将在第 4 章“进程内存”中相当详细地讨论 `struct mm_struct`；目前只需将它看作保存映射状态的地方。

<!-- src: P0177-10; source extraction includes a prose introduction before code -->
接下来，通过清单 3-21 考察 `__kernel_physical_mapping_init()`。

```text
724  static unsigned long __meminit
725  __kernel_physical_mapping_init(unsigned long paddr_start,
726                                 unsigned long paddr_end,
727                                 unsigned long page_size_mask,
```

<!-- page: 178 -->

<!-- src: P0178-01; exact source code continuation -->
```text
728                                 pgprot_t prot, bool init)
729  {
730          bool pgd_changed = false;
731          unsigned long vaddr, vaddr_start, vaddr_end, vaddr_next, paddr_last;
732
733          paddr_last = paddr_end;
734          vaddr = (unsigned long)__va(paddr_start);
735          vaddr_end = (unsigned long)__va(paddr_end);
736          vaddr_start = vaddr;
737
738          for (; vaddr < vaddr_end; vaddr = vaddr_next) {
739                  pgd_t *pgd = pgd_offset_k(vaddr);
740                  p4d_t *p4d;
741
742                  vaddr_next = (vaddr & PGDIR_MASK) + PGDIR_SIZE;
743
744                  if (pgd_val(*pgd)) {
745                          p4d = (p4d_t *)pgd_page_vaddr(*pgd);
746                          paddr_last = phys_p4d_init(p4d, __pa(vaddr),
747                                                     __pa(vaddr_end),
748                                                          page_size_mask,
749                                                     prot, init);
750                          continue;
751                    }
752
753                  p4d = alloc_low_page();
754                  paddr_last = phys_p4d_init(p4d, __pa(vaddr), __pa(vaddr_end),
755                                             page_size_mask, prot, init);
756
757                  spin_lock(&init_mm.page_table_lock);
758                  if (pgtable_l5_enabled())
759                          pgd_populate_init(&init_mm, pgd, p4d, init);
760                    else
761                          p4d_populate_init(&init_mm, p4d_offset(pgd, vaddr),
762                                            (pud_t *) p4d, init);
763
764                  spin_unlock(&init_mm.page_table_lock);
765                  pgd_changed = true;
766           }
767
768          if (pgd_changed)
769                  sync_global_pgds(vaddr_start, vaddr_end - 1);
770
771          return paddr_last;
772  }
Listing 3-21: arch/x86/mm/init_64.c: __kernel_physical_mapping_init()
```

<!-- page: 179 -->

<!-- src: P0179-01 -->
我们遍历直接映射要覆盖的输入物理范围所对应的虚拟地址范围；每次迭代都推进到下一个 PGD 索引。

<!-- src: P0179-02 -->
对于每个虚拟地址，我们调用 `pgd_offset_k()`，取得包含 P4D 目录地址的 PGD 条目。如果该条目已经填充，就不再分配新页，而是通过 `pgd_page_vaddr()` 取得该页的虚拟地址，再通过 `phys_p4d_init()` 为当前地址范围填充它。

<!-- src: P0179-03 -->
否则，我们通过 `alloc_low_page()` 分配新页，按前面所述进行初始化，再通过 `p4d_populate_init()` 赋值。内存初始化期间，后者会调用 `p4d_populate()` 的 `_safe` 变体 `p4d_populate_safe()`。它与“不安全”版本完成同样的工作，但额外检查页表项是否被不同的内容覆盖。填充方式还取决于页表有五级还是四级：对于四级页表，该层可以当作 PUD，而不是 P4D。

<!-- src: P0179-04 -->
最后，如果 PGD 条目发生改变，就调用 `sync_global_pgds()`。对于内核映射，PGD 的改变是个问题，因为每个进程都有各自独立的 PGD 表；因此，影响 PGD 映射的改变必须同步到所有这些表。

<!-- src: P0179-05 -->
此外，如果启用了 PTI，那么每个 PGD 都是一张独立的内核页表；如果未启用，它们则分别与用户空间映射共享。

<!-- src: P0179-06 -->
**注意：**只有在内核初始化期间才需要考虑 PGD 同步。一旦直接映射建立、内存管理子系统就绪，便无须再次同步 PGD。

<!-- src: P0179-07 -->
建立映射时，我们依次经过每一级页表，执行类似操作。我们将详细考察每一级；不过，先花点时间看看 `sync_global_pgds()` 和 `alloc_low_page()`。首先是清单 3-22 所示的前者。

<!-- src: P0179-08; exact source code -->
```text
208  /*
209   * When memory was added make sure all the processes MM have
210   * suitable PGD entries in the local PGD level page.
211   */
212  static void sync_global_pgds(unsigned long start, unsigned long end)
213  {
214          if (pgtable_l5_enabled())
215                  sync_global_pgds_l5(start, end);
216           else
217                  sync_global_pgds_l4(start, end);
218  }
Listing 3-22: arch/x86/mm/init_64.c: sync_global_pgds()
```

<!-- src: P0179-09 -->
五级和四级页表分别有各自的处理逻辑。由于它们非常相似，我们只考察五级页表的逻辑。所有 PGD 都保存在 `pgd_list` 链表中；通过 `pgd_list_add()` 加入，通过 `pgd_list_del()` 移除。

<!-- page: 180 -->

<!-- src: P0180-01 -->
在 `pgd_ctor()` 构造 PGD 时，会将其加入这些链表；而 `pgd_ctor()` 又由 `pgd_alloc()` 调用。相应地，在 `pgd_dtor()` 析构 PGD 时，会将其移除；而 `pgd_dtor()` 又由 `pgd_free()` 调用。

<!-- src: P0180-02 -->
下面通过清单 3-23 考察 `sync_global_pgds_l5()`。

<!-- src: P0180-03; exact source code -->
```text
127  static void sync_global_pgds_l5(unsigned long start, unsigned long end)
128  {
129          unsigned long addr;
130
131          for (addr = start; addr <= end; addr = ALIGN(addr + 1, PGDIR_SIZE)) {
132                  const pgd_t *pgd_ref = pgd_offset_k(addr);
133                  struct page *page;
134
135                  /* Check for overflow */
136                  if (addr < start)
137                          break;
138
139                  if (pgd_none(*pgd_ref))
140                          continue;
141
142                  spin_lock(&pgd_lock);
143                  list_for_each_entry(page, &pgd_list, lru) {
144                          pgd_t *pgd;
145                          spinlock_t *pgt_lock;
146
147                          pgd = (pgd_t *)page_address(page) + pgd_index(addr);
148                          /* the pgt_lock only for Xen */
149                          pgt_lock = &pgd_page_get_mm(page)->page_table_lock;
150                          spin_lock(pgt_lock);
151
152                          if (!pgd_none(*pgd_ref) && !pgd_none(*pgd))
153                                  BUG_ON(pgd_page_vaddr(*pgd) != pgd_page_vaddr
(*pgd_ref));
154
155                          if (pgd_none(*pgd))
156                                  set_pgd(pgd, *pgd_ref);
157
158                          spin_unlock(pgt_lock);
159                    }
160                  spin_unlock(&pgd_lock);
161           }
162  }
Listing 3-23: arch/x86/mm/init_64.c: sync_global_pgds_l5()
```

<!-- src: P0180-04 -->
该函数以当前内核 PGD 为源，将其中从 `start` 到 `end`（包含两端）的所有映射同步到所有其他 PGD。当前作为参照的 PGD 条目保存在 `pgd_ref` 中。全局锁 `pgd_lock` 用于保护对 `pgd_list` 的访问。

<!-- page: 181 -->

<!-- src: P0181-01 -->
对于存在的条目，我们通过 `page_address()` 取得 PGD 的地址；该函数依次调用 `page_to_virt()` 和 `__va()`。另外，可以通过 `pgd_index()` 确定一个虚拟地址在 PGD 中的偏移。

<!-- src: P0181-02 -->
取得相应的锁后，我们检查源 PGD 条目和目标 PGD 条目都已填充的边界情形。此时，不能允许以另一个 P4D 替换原来引用的 P4D，否则现有映射可能泄漏。因此，若发生的变化不只是标志位变化，就触发一个内核 BUG（在这种情况下很可能导致 panic）。

<!-- src: P0181-03 -->
最后，通过 `set_pgd()` 设置条目，并对该范围内的其他所有条目继续执行这一过程。

<!-- src: P0181-04 -->
回到 `__kernel_physical_mapping_init()`，可以看到它调用 `alloc_low_page()` 实际分配页；后者又以 `num` 等于 1 调用 `alloc_low_pages()`，如清单 3-24 所示。

<!-- src: P0181-05; exact source code, continues next page -->
```text
123  __ref void *alloc_low_pages(unsigned int num)
124  {
125          unsigned long pfn;
126          int i;
127
128          if (after_bootmem) {
129                  unsigned int order;
130
131                  order = get_order((unsigned long)num << PAGE_SHIFT);
132                  return (void *)__get_free_pages(GFP_ATOMIC | __GFP_ZERO, order
);
133           }
134
135          if ((pgt_buf_end + num) > pgt_buf_top || !can_use_brk_pgt) {
136                  unsigned long ret = 0;
137
138                  if (min_pfn_mapped < max_pfn_mapped) {
139                          ret = memblock_phys_alloc_range(
140                                          PAGE_SIZE * num, PAGE_SIZE,
141                                          min_pfn_mapped << PAGE_SHIFT,
142                                          max_pfn_mapped << PAGE_SHIFT);
143                    }
144                  if (!ret && can_use_brk_pgt)
145                          ret = __pa(extend_brk(PAGE_SIZE * num, PAGE_SIZE));
146
147                  if (!ret)
148                          panic("alloc_low_pages: can not alloc memory");
149
150                  pfn = ret >> PAGE_SHIFT;
151          } else {
152                  pfn = pgt_buf_end;
153                  pgt_buf_end += num;
154           }
155
```

<!-- page: 182 -->

<!-- src: P0182-01; exact source code continuation -->
```text
156          for (i = 0; i < num; i++) {
157                  void *adr;
158
159                  adr = __va((pfn + i) << PAGE_SHIFT);
160                  clear_page(adr);
161           }
162
163          return __va(pfn << PAGE_SHIFT);
164  }
Listing 3-24: arch/x86/mm/init.c: alloc_low_pages()
```

<!-- src: P0182-02 -->
同样，由于此时正在初始化直接映射，可以假定 `after_bootmem` 未设置。接着检查是否可以使用 PGT 缓冲区。如果不能，就通过 `memblock`，从全局变量 `min_pfn_mapped` 和 `max_pfn_mapped` 指定的范围中分配。这两个变量会随着直接映射的扩展而更新和扩大。如果无法分配内存，内核就会 panic。

<!-- src: P0182-03 -->
若内存从 `pgt_buf` 分配，只需增大 `pgt_buf_end`。随后通过 `clear_page()` 清零这些页，并返回第一个页的虚拟地址。

<!-- src: P0182-04 -->
现在通过清单 3-25 考察这一过程的下一阶段，即 `phys_p4d_init()`。

<!-- src: P0182-05; exact source code, continues next page -->
```text
673  static unsigned long __meminit
674  phys_p4d_init(p4d_t *p4d_page, unsigned long paddr, unsigned long paddr_end,
675                unsigned long page_size_mask, pgprot_t prot, bool init)
676  {
677          unsigned long vaddr, vaddr_end, vaddr_next, paddr_next, paddr_last;
678
679          paddr_last = paddr_end;
680          vaddr = (unsigned long)__va(paddr);
681          vaddr_end = (unsigned long)__va(paddr_end);
682
683          if (!pgtable_l5_enabled())
684                  return phys_pud_init((pud_t *) p4d_page, paddr, paddr_end,
685                                       page_size_mask, prot, init);
686
687          for (; vaddr < vaddr_end; vaddr = vaddr_next) {
688                  p4d_t *p4d = p4d_page + p4d_index(vaddr);
689                  pud_t *pud;
690
691                  vaddr_next = (vaddr & P4D_MASK) + P4D_SIZE;
692                  paddr = __pa(vaddr);
693
694                  if (paddr >= paddr_end) {
695                          paddr_next = __pa(vaddr_next);
696                          if (!after_bootmem &&
697                              !e820__mapped_any(paddr & P4D_MASK, paddr_next,
```

<!-- page: 183 -->

<!-- src: P0183-01; exact source code continuation -->
```text
698                                               E820_TYPE_RAM) &&
699                              !e820__mapped_any(paddr & P4D_MASK, paddr_next,
700                                               E820_TYPE_RESERVED_KERN))
701                                  set_p4d_init(p4d, __p4d(0), init);
702                          continue;
703                    }
704
705                  if (!p4d_none(*p4d)) {
706                          pud = pud_offset(p4d, 0);
707                          paddr_last = phys_pud_init(pud, paddr, __pa(vaddr_end)
,
708                                          page_size_mask, prot, init);
709                          continue;
710                    }
711
712                  pud = alloc_low_page();
713                  paddr_last = phys_pud_init(pud, paddr, __pa(vaddr_end),
714                                             page_size_mask, prot, init);
715
716                  spin_lock(&init_mm.page_table_lock);
717                  p4d_populate_init(&init_mm, p4d, pud, init);
718                  spin_unlock(&init_mm.page_table_lock);
719           }
720
721          return paddr_last;
722  }
Listing 3-25: arch/x86/mm/init_64.c: phys_p4d_init()
```

<!-- src: P0183-02 -->
它与 `__kernel_physical_mapping_init()` 大体相似，但有若干差别。

<!-- src: P0183-03 -->
如果禁用了五级页表，就直接跳到 PUD 层。否则，遍历虚拟地址范围，每步前进到下一个 P4D 条目。与 `__kernel_physical_mapping_init()` 类似，若已有映射，就复用它。否则，通过 `alloc_low_page()` 分配一个新的 PUD，并在持有共享的 `page_table_lock` 时填充 P4D 条目。

<!-- src: P0183-04 -->
不过，这里有一项关键差异：我们会明确检查物理地址不知为何超出范围的情形。若确实超出范围，当且仅当根据 PC 体系结构的 E820 内存映射，通过 `e820__mapped_any()` 判定该处既没有 RAM，也没有为内核保留的内存时，才清除 P4D 条目。这样做是为了显式清除内存空洞（不存在可访问物理内存的位置）对应的页表项。

<!-- src: P0183-05 -->
**注意：**E820 指一个 BIOS 调用，PC 在引导早期使用它获取物理内存映射。`e820` 指调用该功能时应置于 AX 寄存器中的值。

<!-- page: 184 -->

<!-- src: P0184-01 -->
`phys_p4d_init()` 在任何情况下都会返回已物理映射内存的独占上界；调用 `phys_pud_init()` 初始化下层 PUD 时会更新这一上界。

<!-- src: P0184-02 -->
P4D 初始化有一点不同于其他层级：它通过虚拟地址遍历内存。这是因为在直接映射中用于将物理地址偏移为虚拟地址的 `PAGE_OFFSET` 地址，受 KASLR 最大偏移量限制的影响，并不能保证按 P4D 对齐。

<!-- src: P0184-03 -->
因此，代码在虚拟地址和物理地址之间来回转换，确保处理物理地址时它们总是对齐的，并消除代码中关于对齐的任何隐含假设。这项改动发生在提交 `432c833218dd` 中。

<!-- src: P0184-04 -->
清单 3-26 展示了 `phys_pud_init()` 的开头部分。

<!-- src: P0184-05; exact source code -->
```text
586  static unsigned long __meminit
587  phys_pud_init(pud_t *pud_page, unsigned long paddr, unsigned long paddr_end,
588                unsigned long page_size_mask, pgprot_t _prot, bool init)
589  {
590          unsigned long pages = 0, paddr_next;
591          unsigned long paddr_last = paddr_end;
592          unsigned long vaddr = (unsigned long)__va(paddr);
593          int i = pud_index(vaddr);
594
595          for (; i < PTRS_PER_PUD; i++, paddr = paddr_next) {
Listing 3-26: arch/x86/mm/init_64.c: phys_pud_init() preamble and loop
```

<!-- src: P0184-06 -->
请注意，这里从给定范围的起点开始遍历 PUD 中的所有条目，即使遍历超出了该范围也一样；对于超出范围的部分，有专门的处理。

<!-- src: P0184-07 -->
接下来，初始化若干值并检查是否已超出指定范围。如果超出了，就清除那些可能存在、但对应范围内没有任何可访问内存的条目，也就是清除内存空洞的条目。由于我们按顺序初始化各内存范围，这也是在处理过程中顺便清理可能跨越内存空洞的错误页表项，如清单 3-27 所示。

<!-- src: P0184-08; exact source code, continues next page -->
```text
596                  pud_t *pud;
597                  pmd_t *pmd;
598                  pgprot_t prot = _prot;
599
600                  vaddr = (unsigned long)__va(paddr);
601                  pud = pud_page + pud_index(vaddr);
602                  paddr_next = (paddr & PUD_MASK) + PUD_SIZE;
603
604                  if (paddr >= paddr_end) {
605                          if (!after_bootmem &&
606                              !e820__mapped_any(paddr & PUD_MASK, paddr_next,
607                                               E820_TYPE_RAM) &&
```

<!-- page: 185 -->

<!-- src: P0185-01; exact source code continuation -->
```text
608                              !e820__mapped_any(paddr & PUD_MASK, paddr_next,
609                                               E820_TYPE_RESERVED_KERN))
610                                  set_pud_init(pud, __pud(0), init);
611                          continue;
612                    }
Listing 3-27: arch/x86/mm/init_64.c: phys_pud_init() loop initialisation and PA
check
```

<!-- src: P0185-02 -->
接着，如果复用已有的 PUD 条目，就必须分别考虑 1 GiB 大页以及普通的 2 MiB／4 KiB 情形。如果该 PUD 条目不是大页，就和前面一样继续处理。如果它是大页，则必须检查页尺寸掩码是否允许 1 GiB 大页。若允许，就照常继续；若不允许，就进入一个需要清除大页条目的边界情形。清单 3-28 展示了这一过程。

<!-- src: P0185-03; exact source code -->
```text
614                  if (!pud_none(*pud)) {
615                          if (!pud_large(*pud)) {
616                                  pmd = pmd_offset(pud, 0);
617                                  paddr_last = phys_pmd_init(pmd, paddr,
618                                                                   paddr_end,
619                                                                   page_size_mask,
620                                                             prot, init);
621                                  continue;
622                            }
623                            /*
624                           * If we are ok with PG_LEVEL_1G mapping, then we will
625                           * use the existing mapping.
626                              *
627                           * Otherwise, we will split the gbpage mapping but use
628                           * the same existing protection  bits except for large
629                           * page, so that we don't violate Intel's TLB
630                           * Application note (317080) which says, while
changing
631                           * the page sizes, new and old translations should
632                           * not differ with respect to page frame and
633                           * attributes.
634                              */
635                          if (page_size_mask & (1 << PG_LEVEL_1G)) {
636                                  if (!after_bootmem)
637                                              pages++;
638                                  paddr_last = paddr_next;
639                                  continue;
640                            }
641                          prot = pte_pgprot(pte_clrhuge(*(pte_t *)pud));
642                    }
Listing 3-28: arch/x86/mm/init_64.c: phys_pud_init() existing entry
```

<!-- page: 186 -->

<!-- src: P0186-01 -->
如果尚无条目，就必须将该页标记为大页，或者分配一个新的 PMD 并把它赋给条目。如果 `page_size_mask` 参数指定可以使用 1 GiB 大页，我们会尝试使用，并相应重设 `paddr_last`。若不允许使用大页，就像前面一样分配并赋值，再调用清单 3-31 所示的 `phys_pmd_init()`。

<!-- src: P0186-02 -->
下面看清单 3-29 所示的 `phys_pud_init()` 处理新条目的情形。

<!-- src: P0186-03; exact source code -->
```text
644                  if (page_size_mask & (1<<PG_LEVEL_1G)) {
645                            pages++;
646                          spin_lock(&init_mm.page_table_lock);
647
648                          prot = __pgprot(pgprot_val(prot) | _PAGE_PSE);
649
650                          set_pte_init((pte_t *)pud,
651                                       pfn_pte((paddr & PUD_MASK) >> PAGE_SHIFT,
652                                                    prot),
653                                           init);
654                          spin_unlock(&init_mm.page_table_lock);
655                          paddr_last = paddr_next;
656                          continue;
657                    }
658
659                  pmd = alloc_low_page();
660                  paddr_last = phys_pmd_init(pmd, paddr, paddr_end,
661                                             page_size_mask, prot, init);
662
663                  spin_lock(&init_mm.page_table_lock);
664                  pud_populate_init(&init_mm, pud, pmd, init);
665                  spin_unlock(&init_mm.page_table_lock);
666           }
Listing 3-29: arch/x86/mm/init_64.c: phys_pud_init() new entry
```

<!-- src: P0186-04 -->
最后，我们通过 `pages` 变量记录已分配的 1 GiB 大页数量，并在返回最后映射的物理地址 `paddr_last` 之前，用该数量更新统计数据，如清单 3-30 所示。

<!-- src: P0186-05; exact source code -->
```text
668          update_page_count(PG_LEVEL_1G, pages);
669
670          return paddr_last;
671  }
Listing 3-30: arch/x86/mm/init_64.c: phys_pud_init() after loop
```

<!-- src: P0186-06 -->
如清单 3-31 所示，`phys_pmd_init()` 的结构与 `phys_pud_init()` 非常相似。

<!-- src: P0186-07; exact source code, continues next page -->
```text
501  static unsigned long __meminit
502  phys_pmd_init(pmd_t *pmd_page, unsigned long paddr, unsigned long paddr_end,
```

<!-- page: 187 -->

<!-- src: P0187-01; exact source code continuation -->
```text
503                unsigned long page_size_mask, pgprot_t prot, bool init)
504  {
505          unsigned long pages = 0, paddr_next;
506          unsigned long paddr_last = paddr_end;
507
508          int i = pmd_index(paddr);
509
510          for (; i < PTRS_PER_PMD; i++, paddr = paddr_next) {
511                  pmd_t *pmd = pmd_page + pmd_index(paddr);
512                  pte_t *pte;
513                  pgprot_t new_prot = prot;
514
515                  paddr_next = (paddr & PMD_MASK) + PMD_SIZE;
516                  if (paddr >= paddr_end) {
517                          if (!after_bootmem &&
518                              !e820__mapped_any(paddr & PMD_MASK, paddr_next,
519                                               E820_TYPE_RAM) &&
520                              !e820__mapped_any(paddr & PMD_MASK, paddr_next,
521                                               E820_TYPE_RESERVED_KERN))
522                                  set_pmd_init(pmd, __pmd(0), init);
523                          continue;
524                    }
525
526                  if (!pmd_none(*pmd)) {
527                          if (!pmd_large(*pmd)) {
528                                  spin_lock(&init_mm.page_table_lock);
529                                  pte = (pte_t *)pmd_page_vaddr(*pmd);
530                                  paddr_last = phys_pte_init(pte, paddr,
531                                                             paddr_end, prot,
532                                                                   init);
533                                  spin_unlock(&init_mm.page_table_lock);
534                                  continue;
535                            }
536                            /*
537                           * If we are ok with PG_LEVEL_2M mapping, then we will
538                           * use the existing mapping,
539                              *
540                           * Otherwise, we will split the large page mapping but
541                           * use the same existing protection bits except for
542                           * large page, so that we don't violate Intel's TLB
543                           * Application note (317080) which says, while
changing
544                           * the page sizes, new and old translations should
545                           * not differ with respect to page frame and
546                           * attributes.
547                              */
548                          if (page_size_mask & (1 << PG_LEVEL_2M)) {
```

<!-- page: 188 -->

<!-- src: P0188-01; exact source code continuation -->
```text
549                                  if (!after_bootmem)
550                                              pages++;
551                                  paddr_last = paddr_next;
552                                  continue;
553                            }
554                          new_prot = pte_pgprot(pte_clrhuge(*(pte_t *)pmd));
555                    }
556
557                  if (page_size_mask & (1<<PG_LEVEL_2M)) {
558                            pages++;
559                          spin_lock(&init_mm.page_table_lock);
560                          set_pte_init((pte_t *)pmd,
561                                       pfn_pte((paddr & PMD_MASK) >> PAGE_SHIFT,
562                                               __pgprot(pgprot_val(prot) |
_PAGE_PSE)),
563                                           init);
564                          spin_unlock(&init_mm.page_table_lock);
565                          paddr_last = paddr_next;
566                          continue;
567                    }
568
569                  pte = alloc_low_page();
570                  paddr_last = phys_pte_init(pte, paddr, paddr_end, new_prot,
init);
571
572                  spin_lock(&init_mm.page_table_lock);
573                  pmd_populate_kernel_init(&init_mm, pmd, pte, init);
574                  spin_unlock(&init_mm.page_table_lock);
575           }
576          update_page_count(PG_LEVEL_2M, pages);
577          return paddr_last;
578  }
Listing 3-31: arch/x86/mm/init_64.c: phys_pmd_init()
```

<!-- src: P0188-02 -->
唯一的区别是，这里考虑的是 2 MiB 大页，而且填充命令名为 `pmd_populate_kernel_init()`，其中明确带有 `_kernel_`。

<!-- src: P0188-03 -->
最后，我们来看简单得多的 `phys_pte_init()`，见清单 3-32。

<!-- src: P0188-04; exact source code, continues next page -->
```text
447  static unsigned long __meminit
448  phys_pte_init(pte_t *pte_page, unsigned long paddr, unsigned long paddr_end,
449                pgprot_t prot, bool init)
450  {
451          unsigned long pages = 0, paddr_next;
452          unsigned long paddr_last = paddr_end;
453          pte_t *pte;
454          int i;
```

<!-- page: 189 -->

<!-- src: P0189-01; exact source code continuation -->
```text
455
456          pte = pte_page + pte_index(paddr);
457          i = pte_index(paddr);
458
459          for (; i < PTRS_PER_PTE; i++, paddr = paddr_next, pte++) {
460                  paddr_next = (paddr & PAGE_MASK) + PAGE_SIZE;
461                  if (paddr >= paddr_end) {
462                          if (!after_bootmem &&
463                              !e820__mapped_any(paddr & PAGE_MASK, paddr_next,
464                                               E820_TYPE_RAM) &&
465                              !e820__mapped_any(paddr & PAGE_MASK, paddr_next,
466                                               E820_TYPE_RESERVED_KERN))
467                                  set_pte_init(pte, __pte(0), init);
468                          continue;
469                    }
470
471                    /*
472                   * We will re-use the existing mapping.
473                   * Xen for example has some special requirements, like mapping
474                   * pagetable pages as RO. So assume someone who pre-setup
475                   * these mappings are more intelligent.
476                     */
477                  if (!pte_none(*pte)) {
478                          if (!after_bootmem)
479                                     pages++;
480                          continue;
481                    }
482
483                  if (0)
484                          pr_info("   pte=%p addr=%lx pte=%016lx\n", pte, paddr,
485                                  pfn_pte(paddr >> PAGE_SHIFT, PAGE_KERNEL).pte)
;
486                    pages++;
487                  set_pte_init(pte, pfn_pte(paddr >> PAGE_SHIFT, prot), init);
488                  paddr_last = (paddr & PAGE_MASK) + PAGE_SIZE;
489           }
490
491          update_page_count(PG_LEVEL_4K, pages);
492
493          return paddr_last;
494  }
Listing 3-32: arch/x86/mm/init_64.c: phys_pte_init()
```

<!-- src: P0189-02 -->
它与其他函数类似，只是无须考虑大页，也无须再填充或分配更低层级的页表。

<!-- src: P0189-03; sentence continues on next physical page -->
对于 1 GiB 大页、2 MiB 大页和 4 KiB 非大页这三种情形，最终条目都通过 `set_pte_init()` 初始化（该函数以及其他 `set_*_init` 函数

<!-- page: 190 -->

<!-- src: P0190-01; continuation of P0189-03 -->
由宏生成），并使用 `pfn_pte()` 编码数据页的物理地址和页标志。

<!-- src: P0190-02 -->
本节对直接映射的初始化作了相当详细的说明。这样的考察不仅有助于理解它如何初始化，也让我们得以看到实际的页表操作，因此十分有用。

<!-- src: P0190-03 -->
## 3.4 快表简介

<!-- src: P0190-04 -->
遍历页表的成本很高，因此硬件提供缓存来加速虚拟地址转换。其中最重要的是原文所称的 Transaction Lookaside Buffer（TLB，快表）。它实际上构成虚拟地址与物理地址之间的一种哈希，使硬件查找虚拟地址时能够免于遍历页表。

<!-- src: P0190-05 -->
修改页表时，必须确保清除原有的 TLB 条目，避免产生错误的地址转换。在 x86-64 上，当前 PGD 设置在控制寄存器 CR3 中。改变 CR3 会自动冲刷 TLB，因此进程间的上下文切换也会同时冲刷 TLB；但带有 `_PAGE_GLOBAL` 标志的映射除外。

<!-- src: P0190-06 -->
不过，当单个页的映射失效时，我们更希望只清除它已有的 TLB 条目。在 x86-64 上，这是通过 `invlpg` 指令完成的，最终由清单 3-33 所示的 `native_flush_tlb_one_user()` 执行。

<!-- src: P0190-07 -->
**注意：**这里提到了 x86-64 的进程上下文标识符（Process Context Identifiers，PCID）特性。页表隔离（Page Table Isolation，PTI）利用它缓解 Meltdown 漏洞；对其详细讨论超出本节范围。

<!-- src: P0190-08; exact source code -->
```text
1120 STATIC_NOPV void native_flush_tlb_one_user(unsigned long addr)
1121 {
1122          u32 loaded_mm_asid = this_cpu_read(cpu_tlbstate.loaded_mm_asid);
1123
1124          asm volatile("invlpg (%0)" ::"r" (addr) : "memory");
1125
1126          if (!static_cpu_has(X86_FEATURE_PTI))
1127                  return;
1128
1129           /*
1130           * Some platforms #GP if we call invpcid(type=1/2) before CR4.PCIDE=1.
1131           * Just use invalidate_user_asid() in case we are called early.
1132            */
1133          if (!this_cpu_has(X86_FEATURE_INVPCID_SINGLE))
1134                  invalidate_user_asid(loaded_mm_asid);
1135           else
1136                  invpcid_flush_one(user_pcid(loaded_mm_asid), addr);
1137 }
```

<!-- page: 191 -->

<!-- src: P0191-01; exact source listing caption -->
```text
Listing 3-33: arch/x86/mm/tlb.c: native_flush_tlb_one_user()
```

<!-- src: P0191-02 -->
`native_flush_tlb_one_user()` 由 `__flush_tlb_one_user()` 调用，而后者又由 `flush_tlb_one_user()` 调用。内核态和用户态中许多不同的 TLB 缓存失效调用路径都会调用它。另一种选择是全局冲刷，最终由 `native_flush_tlb_global()` 完成；该函数或者使用 PCID 失效操作，或者写入 CR3，以执行全局冲刷。

<!-- src: P0191-03 -->
使用大页会显著影响 TLB 性能：大页覆盖更广的内存范围，因此 TLB 中缓存的条目所面临的竞争少得多。例如，一个 2 MiB 大页覆盖 512 个 4 KiB 页，这意味着所需的页表遍历次数可能大幅减少。一个 1 GiB 大页覆盖 262,144 个 4 KiB 页；在理想条件下，TLB 竞争还会再降低一个数量级。

<!-- src: P0191-04 -->
这里有意保持讨论简短，因为第 7 章“反向映射”会更详细地讨论 TLB 维护。

<!-- src: P0191-05 -->
## 3.5 内核虚拟内存分配器（vmalloc）

<!-- src: P0191-06 -->
内核通常通过 `kmalloc()` 使用 slab 分配器来分配内存（slab 分配超出本书范围）。不过，它只充当物理内存分配器，并使用直接映射返回虚拟地址。由于连续物理内存十分稀缺，试图通过 slab 分配器分配较大的内存块，可能既不太有效，也不太明智。

<!-- src: P0191-07 -->
内核通过 `vmalloc` 提供一种分配虚拟地址连续内存的机制：通过 `vmalloc()` 分配，通过 `vfree()` 释放。

<!-- src: P0191-08 -->
`vmalloc()` 接受以字节为单位的任意大小参数，为此分配足够的底层页，并生成覆盖该范围的页表。

<!-- src: P0191-09 -->
此外，还可以通过 `vmap()` 和 `vunmap()` 映射与解除映射已有的物理内存。

<!-- src: P0191-10 -->
清单 3-34 展示了 `vmalloc()`。

<!-- src: P0191-11; exact source code, continues next page -->
```text
3280 /**
3281   * vmalloc - allocate virtually contiguous memory
3282   * @size:    allocation size
3283   *
3284   * Allocate enough pages to cover @size from the page level
3285   * allocator and map them into contiguous kernel virtual space.
3286   *
3287   * For tight control over page level allocator and protection flags
3288   * use __vmalloc() instead.
3289   *
3290   * Return: pointer to the allocated memory or %NULL on error
3291   */
```

<!-- page: 192 -->

<!-- src: P0192-01; exact source code continuation -->
```text
3292 void *vmalloc(unsigned long size)
3293 {
3294          return __vmalloc_node(size, 1, GFP_KERNEL, NUMA_NO_NODE,
3295                                  __builtin_return_address(0));
3296 }
Listing 3-34: mm/vmalloc.c: vmalloc()
```

<!-- src: P0192-02 -->
如果调用者希望分配会自动清零的内存，`vzalloc()` 提供了这一功能，如清单 3-35 所示。

<!-- src: P0192-03; exact source code -->
```text
3332 void *vzalloc(unsigned long size)
3333 {
3334          return __vmalloc_node(size, 1, GFP_KERNEL | __GFP_ZERO, NUMA_NO_NODE,
3335                                  __builtin_return_address(0));
3336 }
Listing 3-35: mm/vmalloc.c: vzalloc()
```

<!-- src: P0192-04 -->
这两个函数都会调用清单 3-36 所示的 `__vmalloc_node()`。

<!-- src: P0192-05; exact source code -->
```text
3239 /**
3240   * __vmalloc_node - allocate virtually contiguous memory
3241   * @size:           allocation size
3242   * @align:          desired alignment
3243   * @gfp_mask:       flags for the page level allocator
3244   * @node:           node to use for allocation or NUMA_NO_NODE
3245   * @caller:         caller's return address
3246   *
3247   * Allocate enough pages to cover @size from the page level allocator with
3248   * @gfp_mask flags.  Map them into contiguous kernel virtual space.
3249   *
3250   * Reclaim modifiers in @gfp_mask - __GFP_NORETRY, __GFP_RETRY_MAYFAIL
3251   * and __GFP_NOFAIL are not supported
3252   *
3253   * Any use of gfp flags outside of GFP_KERNEL should be consulted
3254   * with mm people.
3255   *
3256   * Return: pointer to the allocated memory or %NULL on error
3257   */
3258 void *__vmalloc_node(unsigned long size, unsigned long align,
3259                              gfp_t gfp_mask, int node, const void *caller)
3260 {
3261          return __vmalloc_node_range(size, align, VMALLOC_START, VMALLOC_END,
3262                                  gfp_mask, PAGE_KERNEL, 0, node, caller);
3263 }
Listing 3-36: mm/vmalloc.c: __vmalloc_node()
```

<!-- src: P0192-06; sentence continues on next physical page -->
可以看到，`vmalloc()` 调用该函数时，对齐值设为 1，GFP 掩码设为 `GFP_KERNEL`，节点参数设为 `NUMA_NO_NODE`（表示不要求在

<!-- page: 193 -->

<!-- src: P0193-01; continuation of P0192-06 -->
特定节点上分配），`caller` 设为调用函数的返回地址，用于报告。`vzalloc()` 同样传入这些参数，只是额外通过 `__GFP_ZERO` 指定内存范围应清零。

<!-- src: P0193-02 -->
可用于分配内核虚拟内存的函数有很多，但最终都会调用 `__vmalloc_node_range()`。图 3-11 展示了这些分配器。

<!-- src: P0193-03; exact function names from source figure -->
```text
vcalloc()                                       __vcalloc()
vmalloc_array()         __vmalloc_array()
vmalloc()              vzalloc()               __vmalloc()            vmalloc_node()         vzalloc_node()
vmalloc_32()
__vmalloc_node()         vmalloc_user()
__vmalloc_node_range()      vmalloc_huge()
vmalloc_32_user()
```

<!-- src: P0193-04 -->
**图 3-11：vmalloc 分配器**

<!-- src: P0193-05 -->
这些函数最终都会调用 `__vmalloc_node_range()`，即虚拟内存分配器的“核心”。下面考察清单 3-37 中该函数的开头部分（省略超出本书范围的 KASAN 和 kmemleak 逻辑）。

<!-- src: P0193-06; exact source code, continues next page -->
```text
3111 void *__vmalloc_node_range(unsigned long size, unsigned long align,
3112                          unsigned long start, unsigned long end, gfp_t gfp_mask
,
3113                          pgprot_t prot, unsigned long vm_flags, int node,
3114                          const void *caller)
3115 {
3116          struct vm_struct *area;
3117          void *ret;
...
3119          unsigned long real_size = size;
3120          unsigned long real_align = align;
3121          unsigned int shift = PAGE_SHIFT;
3122
3123          if (WARN_ON_ONCE(!size))
3124                  return NULL;
3125
3126          if ((size >> PAGE_SHIFT) > totalram_pages()) {
3127                  warn_alloc(gfp_mask, NULL,
3128                          "vmalloc error: size %lu, exceeds total pages",
3129                            real_size);
3130                  return NULL;
3131           }
```

<!-- src: P0193-07 -->
![PDF 第 193 页矢量图或表格原页快照](../images/page-0193-vector-snapshot.png)

<!-- page: 194 -->

<!-- src: P0194-01; exact source code continuation -->
```text
3132
3133          if (vmap_allow_huge && (vm_flags & VM_ALLOW_HUGE_VMAP)) {
3134                  unsigned long size_per_node;
3135
3136                    /*
3137                   * Try huge pages. Only try for PAGE_KERNEL allocations,
3138                   * others like modules don't yet expect huge pages in
3139                   * their allocations due to apply_to_page_range not
3140                   * supporting them.
3141                     */
3142
3143                  size_per_node = size;
3144                  if (node == NUMA_NO_NODE)
3145                          size_per_node /= num_online_nodes();
3146                  if (arch_vmap_pmd_supported(prot) && size_per_node >= PMD_SIZE
)
3147                          shift = PMD_SHIFT;
3148                    else
3149                          shift = arch_vmap_pte_supported_shift(size_per_node);
3150
3151                  align = max(real_align, 1UL << shift);
3152                  size = ALIGN(real_size, 1UL << shift);
3153           }
Listing 3-37: mm/vmalloc.c: __vmalloc_node_range() preface
```

<!-- src: P0194-02 -->
请注意，`start` 参数和作为独占上界的 `end` 参数指定了可从中取得分配区域的范围。

<!-- src: P0194-03 -->
通常，它们分别设为 `VMALLOC_START` 和 `VMALLOC_END`，表示可以使用 `vmalloc` 空间的任意部分。

<!-- src: P0194-04 -->
在确认指定的 `size` 参数大小合理后，函数检查 `VM_ALLOW_HUGE_VMAP` 标志，以确定是否可使用大页（还要看大小是否足够）。如果未指定特定节点，我们就预期 NUMA 内存策略的最坏情形，即各节点上的页交错分布；因此，在此情形下，所要求的大小必须等于大页尺寸乘以节点数。

<!-- src: P0194-05 -->
随后，函数通过 `arch_vmap_pmd_supported()` 检查是否支持大页，并将 `arch_vmap_pte_supported_shift()` 用于 PowerPC 体系结构的一种边界情形。大小和对齐值据此调整。

<!-- src: P0194-06 -->
清单 3-38 展示了 `__vmalloc_node_range()` 函数的其余部分。

<!-- src: P0194-07; exact source code, continues next page -->
```text
3155 again:
3156          area = __get_vm_area_node(real_size, align, shift, VM_ALLOC |
3157                                    VM_UNINITIALIZED | vm_flags, start, end,
node,
3158                                    gfp_mask, caller);
3159          if (!area) {
3160                  bool nofail = gfp_mask & __GFP_NOFAIL;
3161                  warn_alloc(gfp_mask, NULL,
```

<!-- page: 195 -->

<!-- src: P0195-01; exact source code continuation -->
```text
3162                          "vmalloc error: size %lu, vm_struct allocation failed%
s",
3163                          real_size, (nofail) ? ". Retrying." : "");
3164                  if (nofail) {
3165                          schedule_timeout_uninterruptible(1);
3166                          goto again;
3167                    }
3168                  goto fail;
3169           }
...
3195          /* Allocate physical pages and map them into vmalloc space. */
3196          ret = __vmalloc_area_node(area, gfp_mask, prot, shift, node);
3197          if (!ret)
3198                  goto fail;
...
3215           /*
3216           * In this function, newly allocated vm_struct has VM_UNINITIALIZED
3217           * flag. It means that vm_struct is not fully initialized.
3218           * Now, it is fully initialized, so remove this flag here.
3219            */
3220          clear_vm_uninitialized_flag(area);
3221
3222          size = PAGE_ALIGN(size);
...
3226          return area->addr;
3227
3228 fail:
3229          if (shift > PAGE_SHIFT) {
3230                  shift = PAGE_SHIFT;
3231                  align = real_align;
3232                  size = real_size;
3233                  goto again;
3234           }
3235
3236          return NULL;
3237 }
Listing 3-38: mm/vmalloc.c: __vmalloc_node_range() core
```

<!-- src: P0195-02 -->
通过 `__get_vm_area_node()` 初始化一个 `struct vm_struct` 类型的虚拟内存区域节点（稍后会详细讨论这一数据类型；见清单 3-40）。该函数尝试在可用的 `vmalloc` 地址空间中寻找一段所需大小的合适范围，并更新 `vmalloc` 状态以跟踪该范围。如果失败，而指定了原文所称的 `__GFP_NO_FAIL` 标志，就再次尝试同一操作；否则分配失败。

<!-- src: P0195-03 -->
接着，`__vmalloc_area_node()` 执行实际分配和映射，然后清除生成的 `vm_struct` 中的 `VM_UNINITIALIZED` 标志（这一结构体此时仍在 `vmalloc` 中被引用）。

<!-- page: 196 -->

<!-- src: P0196-01 -->
如果失败，而先前使用了大页，就再次尝试，但这次改用普通页尺寸。

<!-- src: P0196-02 -->
清单 3-39 展示了 `struct vm_struct`。

<!-- src: P0196-03; exact source code -->
```text
48  struct vm_struct {
49          struct vm_struct        *next;
50          void                    *addr;
51          unsigned long           size;
52          unsigned long           flags;
53          struct page             **pages;
54  #ifdef CONFIG_HAVE_ARCH_HUGE_VMALLOC
55          unsigned int            page_order;
56  #endif
57          unsigned int            nr_pages;
58          phys_addr_t             phys_addr;
59          const void              *caller;
60  };
Listing 3-39: include/linux/vmalloc.h: struct vm_struct
```

<!-- src: P0196-04 -->
下面逐个说明其字段：

<!-- src: P0196-05; continuation in P0196-06, extraction split a word and misidentified prose as code -->
- `next`：早期初始化函数使用该字段维护早期 `vmalloc` 区域的链表，链表头位于 `vmlist`；这些区域通过 `vm_area_add_early()`、`vm_area_register_early()` 和 `vmalloc_init()` 操作。

<!-- src: P0196-06; continued original for next field; no separate Chinese text -->

<!-- src: P0196-07 -->
- `addr`：已分配块起点的虚拟地址。

<!-- src: P0196-08 -->
- `size`：已分配块的大小，以字节为单位。

<!-- src: P0196-09 -->
- `flags`：与该块关联的 `vmalloc` 标志。

<!-- src: P0196-10 -->
- `pages`：指向 `struct page` 对象的指针数组；这些对象描述支撑 `vmalloc` 区域的物理内存。

<!-- src: P0196-11 -->
- `page_order`：取值为 0；若使用大页，则为大页的阶。

<!-- src: P0196-12 -->
- `nr_pages`：覆盖已分配块的基本页数量。

<!-- src: P0196-13 -->
- `phys_addr`：表面上是与映射块关联的物理地址，但看起来没有被使用。

<!-- src: P0196-14 -->
- `caller`：包含调用 `vmalloc` 入口函数的返回地址的指针。它用于调试输出（例如 `/proc/vmallocinfo`），以指明每个内存块由哪个函数请求。

<!-- src: P0196-15 -->
`vmalloc` 标志决定如何执行 `vmalloc` 分配。它们或者由用户调用的函数设置，或者在通过 `get_vm_area()` 等函数调用时由调用者指定。标志可以组合使用：

<!-- src: P0196-16 -->
- `VM_IOREMAP`：表示该分配将用于 `ioremap()` 一类的 I/O 操作。此项超出这里的讨论范围。

<!-- src: P0196-17 -->
- `VM_ALLOC`：表示普通的 `vmalloc` 分配。

<!-- page: 197 -->

<!-- src: P0197-01 -->
- `VM_MAP`：表示需要映射这块内存。调用 `vmap()` 时默认使用该标志，但它似乎并不影响 `vmalloc` 的实际行为。

<!-- src: P0197-02 -->
- `VM_USERMAP`：表示这个 `vmalloc` 块可以重新映射到用户态。`remap_vmalloc_range_partial()`（由 `remap_vmalloc_range()` 调用）会检查该标志或 `VM_DMA_COHERENT` 是否设置；如果都未设置，就会中止。`vmalloc_user()` 和 `vmalloc_32_user()` 会设置该标志。

<!-- src: P0197-03 -->
- `VM_DMA_COHERENT`：表示该内存将用于一致性 DMA 分配。此项超出这里的讨论范围。

<!-- src: P0197-04 -->
- `VM_UNINITIALIZED`：区域刚创建时设置该标志，完成设置后通过 `clear_vm_uninitialized_flag()` 清除。它仅供 `show_numa_info()` 使用；后者由 `s_show()` 调用，而 `s_show()` 属于 `/proc/vmallocinfo` 所使用的 `vmalloc_op` 对象。若内存块尚未初始化，这会使它不输出任何数据。

<!-- src: P0197-05 -->
- `VM_NO_GUARD`：用于阻止分配时附加保护页。默认情况下，`__get_vm_area_node()` 会额外将一页标记为 `vmalloc` 已使用，却不映射它。这样，后续的 `vmalloc` 分配就不会占用该页；缓冲区越界不会直接延伸进另一个 `vmalloc` 区域，而是必然触发缺页异常。`vmalloc` 保护页的一个重要用途是内核栈（设置 `CONFIG_VMAP_STACK` 时）：例如，在 `page_fault_oops()` 中，可以检测并处理栈溢出，而不是因为内核态发生缺页异常而导致内核 oops。不建议通过设置该标志来禁用保护页。

<!-- src: P0197-06 -->
- `VM_KASAN`：使用内核地址消毒器；此项超出这里的讨论范围。

<!-- src: P0197-07 -->
- `VM_FLUSH_RESET_PERMS`：确保对这个 `vmalloc` 块的整个内存范围冲刷 TLB，并清除对该范围的所有延迟引用（为摊销这一慢操作的耗时，`vmalloc` 在解除映射时延迟冲刷 TLB 缓存）。指向这些页的直接映射范围也会失效。

<!-- src: P0197-08 -->
- `VM_MAP_PUT_PAGES`：若在调用 `vmap()` 时设置，页的所有权便移交给 `vmalloc`；调用 `vfree()` 时，底层页将被 `put`（并可能释放）。

<!-- src: P0197-09 -->
- `VM_ALLOW_HUGE_VMAP`：允许在 `vmalloc` 分配中使用大页。如果设置了该标志、请求的分配大小足够大，而且系统支持，就会使用大页。

<!-- src: P0197-10 -->
- `VM_DEFER_KMEMLEAK`：延后 `kmemleak` 检查；此项超出这里的讨论范围。

<!-- src: P0197-11 -->
### 3.5.1 寻找空闲块

<!-- src: P0197-12 -->
`__vmalloc_node_range()` 调用 `__get_vm_area_node()` 寻找空闲内存块；清单 3-40 展示了该函数，省略了超出本节范围的 KASAN 和 I/O 重映射逻辑。

<!-- page: 198 -->

<!-- src: P0198-01; exact source code -->
```text
2459 static struct vm_struct *__get_vm_area_node(unsigned long size,
2460                  unsigned long align, unsigned long shift, unsigned long flags,
2461                  unsigned long start, unsigned long end, int node,
2462                  gfp_t gfp_mask, const void *caller)
2463 {
2464          struct vmap_area *va;
2465          struct vm_struct *area;
2466          unsigned long requested_size = size;
2467
2468          BUG_ON(in_interrupt());
2469          size = ALIGN(size, 1ul << shift);
2470          if (unlikely(!size))
2471                  return NULL;
...
2477          area = kzalloc_node(sizeof(*area), gfp_mask & GFP_RECLAIM_MASK, node);
2478          if (unlikely(!area))
2479                  return NULL;
2480
2481          if (!(flags & VM_NO_GUARD))
2482                  size += PAGE_SIZE;
2483
2484          va = alloc_vmap_area(size, align, start, end, node, gfp_mask);
2485          if (IS_ERR(va)) {
2486                  kfree(area);
2487                  return NULL;
2488           }
2489
2490          setup_vmalloc_vm(area, va, flags, caller);
...
2504          return area;
2505 }
Listing 3-40: mm/vmalloc.c: Simplified __get_vm_area_node()
```

<!-- src: P0198-02 -->
函数首先断言当前不在中断上下文中，按照输入的页位移（可能是大页）对大小进行对齐，并确认对齐操作没有使大小溢出。

<!-- src: P0198-03 -->
接着，通过 `kzalloc_node()` 从 slab 分配器为 `vm_struct` 分配内存；`gfp_mask` 会与 `GFP_RECLAIM_MASK` 进行掩码运算，把输入 GFP 标志限制为那些影响水位线检查和回收行为的标志。如果分配失败，函数返回 `NULL`。

<!-- src: P0198-04 -->
如前面介绍 `vmalloc` 标志时所述，若未设置 `VM_NO_GUARD`，就把大小增加 `PAGE_SIZE`，即额外增加一页。这样，`vmalloc` 会把这一页标记为已使用，使其他 `vmalloc` 分配无法占用；但该页实际上不会被映射或分配，所以任何访问它的尝试（例如缓冲区越界）都会导致缺页异常。

<!-- page: 199 -->

<!-- src: P0199-01 -->
可以看到，额外的一页是在此处设置 `vmalloc` 元数据时加入的，而不是在执行实际后备页分配和映射的 `__vmalloc_area_node()` 中加入；并且 `get_vm_area_size()` 在分配后备页时会明确排除保护页。这也证实了上述行为。

<!-- src: P0199-02 -->
然后，我们通过 `alloc_vmap_area()` 分配一个 `struct vmap_area`。如果失败，就释放先前分配的 `vm_struct` 并返回 `NULL`。

<!-- src: P0199-03 -->
否则，通过 `setup_vmalloc_vm()` 将两个对象连接起来。该函数获取自旋锁 `vmap_area_lock`，并调用 `setup_vmalloc_vm_locked()` 为 `vm_struct` 的字段赋初值，如清单 3-41 所示。

<!-- src: P0199-04; exact source code -->
```text
2430 static inline void setup_vmalloc_vm_locked(struct vm_struct *vm,
2431          struct vmap_area *va, unsigned long flags, const void *caller)
2432 {
2433          vm->flags = flags;
2434          vm->addr = (void *)va->va_start;
2435          vm->size = va->va_end - va->va_start;
2436          vm->caller = caller;
2437          va->vm = vm;
2438 }
2439
2440 static void setup_vmalloc_vm(struct vm_struct *vm, struct vmap_area *va,
2441                                unsigned long flags, const void *caller)
2442 {
2443          spin_lock(&vmap_area_lock);
2444          setup_vmalloc_vm_locked(vm, va, flags, caller);
2445          spin_unlock(&vmap_area_lock);
2446 }
Listing 3-41: mm/vmalloc.c: setup_vmalloc_vm() and setup_vmalloc_vm_locked()
```

<!-- src: P0199-05 -->
可以看到，`vm_struct` 对象和 `vmap_area` 对象之间有直接联系：前者包含已分配块的元数据，后者是表示 `vmalloc` 空间的红黑树和链表中的一个节点。

<!-- src: P0199-06 -->
之所以这样构造，是为了高效查找 `vmalloc` 元数据，并确定 `vmalloc` 空间中哪些部分可供分配。

<!-- src: P0199-07 -->
回到 `__get_vm_area_node()`，请注意它通过 `alloc_vmap_area()` 分配 `vmap_area`。清单 3-42 展示了该函数的开头部分（省略超出这里讨论范围的 KASAN 和 kmemleak 逻辑）。

<!-- src: P0199-08; exact source code, continues next page -->
```text
1569 static struct vmap_area *alloc_vmap_area(unsigned long size,
1570                                  unsigned long align,
1571                                  unsigned long vstart, unsigned long vend,
1572                                  int node, gfp_t gfp_mask)
1573 {
1574          struct vmap_area *va;
1575          unsigned long freed;
```

<!-- page: 200 -->

<!-- src: P0200-01; exact source code continuation -->
```text
1576          unsigned long addr;
1577          int purged = 0;
1578          int ret;
1579
1580          BUG_ON(!size);
1581          BUG_ON(offset_in_page(size));
1582          BUG_ON(!is_power_of_2(align));
1583
1584          if (unlikely(!vmap_initialized))
1585                  return ERR_PTR(-EBUSY);
1586
1587          might_sleep();
1588          gfp_mask = gfp_mask & GFP_RECLAIM_MASK;
1589
1590          va = kmem_cache_alloc_node(vmap_area_cachep, gfp_mask, node);
1591          if (unlikely(!va))
1592                  return ERR_PTR(-ENOMEM);
Listing 3-42: mm/vmalloc.c: alloc_vmap_area() preface
```

<!-- src: P0200-02 -->
这里会先确保输入合理，并确认 `vmalloc` 已初始化，然后通过 `kmem_cache_alloc_node()` 从专门用于提供 `struct vmap_area` 对象的 slab 缓存中分配内存。若分配失败，就返回错误。

<!-- src: P0200-03 -->
此时已经分配了 `vmap_area`，但尚未将它插入 `vmalloc` 状态。下面考察清单 3-43 中的核心逻辑。

<!-- src: P0200-04; exact source code, continues next page -->
```text
1600 retry:
1601          preload_this_cpu_lock(&free_vmap_area_lock, gfp_mask, node);
1602          addr = __alloc_vmap_area(&free_vmap_area_root, &free_vmap_area_list,
1603                  size, align, vstart, vend);
1604          spin_unlock(&free_vmap_area_lock);
1605
1606           /*
1607           * If an allocation fails, the "vend" address is
1608           * returned. Therefore trigger the overflow path.
1609            */
1610          if (unlikely(addr == vend))
1611                  goto overflow;
1612
1613          va->va_start = addr;
1614          va->va_end = addr + size;
1615          va->vm = NULL;
1616
1617          spin_lock(&vmap_area_lock);
1618          insert_vmap_area(va, &vmap_area_root, &vmap_area_list);
1619          spin_unlock(&vmap_area_lock);
1620
1621          BUG_ON(!IS_ALIGNED(va->va_start, align));
```

<!-- page: 201 -->

<!-- src: P0201-01; exact source code continuation -->
```text
1622          BUG_ON(va->va_start < vstart);
1623          BUG_ON(va->va_end > vend);
...
1631          return va;
Listing 3-43: mm/vmalloc.c: alloc_vmap_area() core
```

<!-- src: P0201-02 -->
这段逻辑分为两部分：

<!-- src: P0201-03 -->
1. 持有 `free_vmap_area_lock`，通过 `__alloc_vmap_area()`，利用以 `free_vmap_area_root` 为根的红黑二叉搜索树和以 `free_vmap_area_list` 为表头的空闲链表，寻找并分配一块空闲的 `vmalloc` 内存。

<!-- src: P0201-04 -->
2. 持有 `vmap_area_lock`，将新分配的块插入以 `vmap_area_root` 为根、以 `vmap_area_list` 为表头的 `vmalloc` 树中。

<!-- src: P0201-05 -->
我们很快会分别考察这两部分。调用 `__alloc_vmap_area()` 可能失败；此时它返回 `vend` 表示失败，然后代码跳到清单 3-44 所述的 `overflow` 分支。否则，函数妥善设置 `vmap_area` 的字段、插入该区域、执行若干合理性检查，再返回区域对象。

<!-- src: P0201-06 -->
最后，看清单 3-44 中 `alloc_vmap_area()` 如何处理 `overflow`。

<!-- src: P0201-07; exact source code -->
```text
1633 overflow:
1634          if (!purged) {
1635                  purge_vmap_area_lazy();
1636                  purged = 1;
1637                  goto retry;
1638           }
1639
1640          freed = 0;
1641          blocking_notifier_call_chain(&vmap_notify_list, 0, &freed);
1642
1643          if (freed > 0) {
1644                  purged = 0;
1645                  goto retry;
1646           }
1647
1648          if (!(gfp_mask & __GFP_NOWARN) && printk_ratelimit())
1649                  pr_warn("vmap allocation for size %lu failed: use vmalloc=<
size> to increase size\n",
1650                            size);
1651
1652          kmem_cache_free(vmap_area_cachep, va);
1653          return ERR_PTR(-EBUSY);
1654 }
Listing 3-44: mm/vmalloc.c: alloc_vmap_area() overflow handling
```

<!-- page: 202 -->

<!-- src: P0202-01 -->
这段代码试图释放 `vmalloc` 空间：若之前尚未尝试，就先调用 `purge_vmap_area_lazy()`，再重试分配。接着尝试通过 `blocking_notifier_call_chain()` 调用 `vmalloc` 用户注册的所有 shrinker。如果有内存被释放，就再次尝试；否则中止，返回 `EBUSY` 错误码。

<!-- src: P0202-02 -->
**注意：**shrinker 是内核在内存压力下释放 slab 内存的一种机制（超出本书范围）。`blocking_notifier_call_chain()` 引用阻塞通知器 `vmap_notify_list`。`vmalloc` 用户可以分别通过 `register_vmap_purge_notifier()` 和 `unregister_vmap_purge_notifier()` 注册或注销 shrinker，不过目前似乎只有少数 GPU 驱动使用这一机制。

<!-- src: P0202-03 -->
默认情况下，四级页表的 x86-64 系统拥有 32 TiB 的 `vmalloc` 地址空间，五级页表则拥有 12.5 PiB；其他现代体系结构的规模类似。因此，除了在资源受到严重限制的硬件上，空间不足不太可能发生。

<!-- src: P0202-04 -->
为避免过于频繁地冲刷 TLB（这项操作成本很高），释放 `vmalloc` 内存时通常只是将其加入 `purge_vmap_area_list`；只有链表条目数达到 `lazy_max_pages()` 阈值，或者 `vmalloc` 空间耗尽，才真正释放。这两种情况最终都会调用 `__purge_vmap_area_lazy()` 清理内存块。

<!-- src: P0202-05 -->
清单 3-45 展示了核心函数 `__alloc_vmap_area()`。

<!-- src: P0202-06; exact source code, continues next page -->
```text
1471 /*
1472   * Returns a start address of the newly allocated area, if success.
1473   * Otherwise a vend is returned that indicates failure.
1474   */
1475 static __always_inline unsigned long
1476 __alloc_vmap_area(struct rb_root *root, struct list_head *head,
1477          unsigned long size, unsigned long align,
1478          unsigned long vstart, unsigned long vend)
1479 {
1480          bool adjust_search_size = true;
1481          unsigned long nva_start_addr;
1482          struct vmap_area *va;
1483          int ret;
1484
1485           /*
1486           * Do not adjust when:
1487           *   a) align <= PAGE_SIZE, because it does not make any sense.
1488           *      All blocks(their start addresses) are at least PAGE_SIZE
1489           *      aligned anyway;
1490           *   b) a short range where a requested size corresponds to exactly
1491           *      specified [vstart:vend] interval and an alignment > PAGE_SIZE.
1492           *      With adjusted search length an allocation would not succeed.
1493            */
```

<!-- page: 203 -->

<!-- src: P0203-01; exact source code continuation -->
```text
1494          if (align <= PAGE_SIZE || (align > PAGE_SIZE && (vend - vstart) ==
size))
1495                  adjust_search_size = false;
1496
1497          va = find_vmap_lowest_match(root, size, align, vstart,
adjust_search_size);
1498          if (unlikely(!va))
1499                  return vend;
1500
1501          if (va->va_start > vstart)
1502                  nva_start_addr = ALIGN(va->va_start, align);
1503           else
1504                  nva_start_addr = ALIGN(vstart, align);
1505
1506          /* Check the "vend" restriction. */
1507          if (nva_start_addr + size > vend)
1508                  return vend;
1509
1510          /* Update the free vmap_area. */
1511          ret = adjust_va_to_fit_type(root, head, va, nva_start_addr, size);
1512          if (WARN_ON_ONCE(ret))
1513                  return vend;
1514
1515 #if DEBUG_AUGMENT_LOWEST_MATCH_CHECK
1516          find_vmap_lowest_match_check(size, align);
1517 #endif
1518
1519          return nva_start_addr;
1520 }
Listing 3-45: mm/vmalloc.c: __alloc_vmap_area()
```

<!-- src: P0203-02 -->
函数首先通过 `adjust_search_size` 判断是否可以调整搜索大小。正如注释所说，只有当对齐要求不大于一个页，或者所请求的大小正好填满指定范围时，才会禁用调整。

<!-- src: P0203-03 -->
接着调用 `find_vmap_lowest_match()`，这是该函数的主要工作函数。请注意，调用它时没有指定上界，因此之后还需检查。它寻找第一个同时满足大小和对齐要求的空闲块。如果找不到，就提早返回 `vend`。

<!-- src: P0203-04 -->
找到第一个空闲块后，按需要对齐 `vstart` 和返回的 `va->va_start` 中较大的一个，并将结果设为 `nva_start_addr`。请注意，返回块的地址必然大于或等于 `vstart`，因为 `find_vmap_lowest_match()` 调用的 `is_within_this_va()` 会明确断言这一点。

<!-- src: P0203-05 -->
随后，用这个起始地址对 `vend` 执行延后的边界检查；若超出上界，就返回 `vend` 表示失败。

<!-- page: 204 -->

<!-- src: P0204-01 -->
排除一项超出讨论范围的调试检查后，唯一剩下的工作就是调用 `adjust_va_to_fit_type()`，调整空闲 `vmalloc` 空间以反映这次分配。

<!-- src: P0204-02; extraction misidentified prose as code -->
下面通过清单 3-46 考察 `find_vmap_lowest_match()`。

<!-- src: P0204-03; source listing continues through P0205-01 -->
<!-- src: P0204-04; source listing continues through P0205-01 -->
<!-- src: P0204-05; source listing continues through P0205-01 -->
<!-- src: P0204-06; source listing continues through P0205-01 -->
<!-- src: P0204-07; source listing continues through P0205-01 -->
<!-- src: P0204-08; source listing continues through P0205-01 -->
<!-- page: 205 -->

<!-- src: P0205-01; complete Listing 3-46 from PDF text layer; see source map for split extraction -->
```text
/*
 * Find the first free block(lowest start address) in the tree,
 * that will accomplish the request corresponding to passing
 * parameters. Please note, with an alignment bigger than PAGE_SIZE,
 * a search length is adjusted to account for worst case alignment
 * overhead.
 */
static __always_inline struct vmap_area *
find_vmap_lowest_match(struct rb_root *root, unsigned long size,
        unsigned long align, unsigned long vstart, bool adjust_search_size)
{
        struct vmap_area *va;
        struct rb_node *node;
        unsigned long length;

        /* Start from the root. */
        node = root->rb_node;

        /* Adjust the search size for alignment overhead. */
        length = adjust_search_size ? size + align - 1 : size;

        while (node) {
                va = rb_entry(node, struct vmap_area, rb_node);

                if (get_subtree_max_size(node->rb_left) >= length &&
                                vstart < va->va_start) {
                        node = node->rb_left;
                } else {
                        if (is_within_this_va(va, size, align, vstart))
                                return va;

                        /*
                         * Does not make sense to go deeper towards the right
                         * sub-tree if it does not have a free block that is
                         * equal or bigger to the requested search length.
                         */
                        if (get_subtree_max_size(node->rb_right) >= length) {
                                node = node->rb_right;
                                continue;
                        }

                        /*
                         * OK. We roll back and find the first right sub-tree,



                                  * that will satisfy the search criteria. It can happen
                                  * due to "vstart" restriction or an alignment overhead
                                  * that is bigger then PAGE_SIZE.
                                  */
                                 while ((node = rb_parent(node))) {
                                         va = rb_entry(node, struct vmap_area, rb_node);
                                         if (is_within_this_va(va, size, align, vstart))
                                                 return va;

                                         if (get_subtree_max_size(node->rb_right) >= length &&
                                                         vstart <= va->va_start) {
                                                 /*
                                                  * Shift the vstart forward. Please note, we update it
      with
                                                   * parent's start address adding "1" because we do not
      want
                                                   * to enter same sub-tree after it has already been
      checked
                                                   * and no suitable free block found there.
                                                   */
                                                  vstart = va->va_start + 1;
                                                  node = node->rb_right;
                                                  break;
                                         }
                                 }
                      }
          }

          return NULL;
}
Listing 3-46: mm/vmalloc.c: find_vmap_lowest_match()
```

<!-- src: P0205-02 -->
该函数使用两个主要工具遍历红黑搜索树：`get_subtree_max_size()`（安全地访问节点对应 `struct vmap_area` 对象的 `subtree_max_size` 字段），以及 `is_within_this_va()`（判断节点能否容纳所要求的对齐大小）。清单 3-47 展示了后一个函数。

<!-- src: P0205-03; exact source code, continues next page -->
```text
1209 static __always_inline bool
1210 is_within_this_va(struct vmap_area *va, unsigned long size,
1211          unsigned long align, unsigned long vstart)
1212 {
1213          unsigned long nva_start_addr;
1214
1215          if (va->va_start > vstart)
1216                  nva_start_addr = ALIGN(va->va_start, align);
1217           else
1218                  nva_start_addr = ALIGN(vstart, align);
```

<!-- page: 206 -->

<!-- src: P0206-01; exact source code continuation -->
```text
1219
1220          /* Can be overflowed due to big size or alignment. */
1221          if (nva_start_addr + size < nva_start_addr ||
1222                          nva_start_addr < vstart)
1223                  return false;
1224
1225          return (nva_start_addr + size <= va->va_end);
1226 }
Listing 3-47: mm/vmalloc.c: is_within_this_va()
```

<!-- src: P0206-02 -->
**注意：**正如注释所说，对于传入过大的大小或对齐要求的情况，该函数会特别注意避免下溢或溢出。

<!-- src: P0206-03 -->
`find_vmap_lowest_match()` 遍历树，寻找子树最大大小不小于所需长度的最左侧节点。回想二叉搜索树的不变量：左侧所有节点的地址都低于右侧所有节点的地址。因此，我们找到的是地址空间中可能的最小条目。

<!-- src: P0206-04 -->
如果没有更小的左侧子树，就先检查当前节点能否满足要求。若不能，再检查右侧节点。大多数情况下，它应该能够满足，因为从逻辑上说，其子树大小肯定足够；不过，对齐要求可能使它失败（并可能使 `vstart` 下溢）。

<!-- src: P0206-05 -->
此时必须回溯，依次检查每个父节点是否满足要求；若不满足，就尝试此前尚未检查的右侧子节点，并重设 `vstart` 作为最低边界，以表明不大于该边界的所有值都已经检查过。

<!-- src: P0206-06 -->
由此可见，分配采用简单的首次适配算法。这使 `vmalloc` 保持简单且运行较快；在现代硬件上，这也是完全合理的权衡，因为可用虚拟地址空间远远大于实际可能从中分配的量，因此碎片化不应成为显著问题（现代 64 位硬件的虚拟地址空间很充裕，稀缺的是物理内存）。

<!-- src: P0206-07 -->
最后，在通过 `find_vmap_lowest_match()` 找到足以容纳需求的空闲 `struct vmap_area` 块后，`__alloc_vmap_area()` 调用 `adjust_va_to_fit_type()`，从空闲块中取出恰好需要的部分，并相应调整空闲块，如清单 3-48 所示。

<!-- src: P0206-08; listing 3-48 continues through P0208-05 -->
<!-- page: 207 -->
<!-- src: P0207-01; listing 3-48 continuation -->
<!-- src: P0207-02; listing 3-48 continuation -->
<!-- src: P0207-03; listing 3-48 continuation -->
<!-- src: P0207-04; listing 3-48 continuation -->
<!-- src: P0207-05; listing 3-48 continuation -->
<!-- src: P0207-06; listing 3-48 continuation -->
<!-- src: P0207-07; listing 3-48 continuation -->
<!-- src: P0207-08; listing 3-48 continuation -->
<!-- src: P0207-09; listing 3-48 continuation -->
<!-- src: P0207-10; listing 3-48 continuation -->
<!-- page: 208 -->
<!-- src: P0208-01; listing 3-48 continuation -->
<!-- src: P0208-02; listing 3-48 continuation -->
<!-- src: P0208-03; listing 3-48 continuation -->
<!-- src: P0208-04; listing 3-48 continuation -->
<!-- src: P0208-05; complete listing restored from PDF physical pages 206–208 -->
```text
static __always_inline int
adjust_va_to_fit_type(struct rb_root *root, struct list_head *head,
                      struct vmap_area *va, unsigned long nva_start_addr,
                      unsigned long size)
{
        struct vmap_area *lva = NULL;
        enum fit_type type = classify_va_fit_type(va, nva_start_addr, size);

        if (type == FL_FIT_TYPE) {




                 /*
                  * No need to split VA, it fully fits.
                  *
                  * |                |
                  * V       NVA      V
                  * |---------------|
                  */
                 unlink_va_augment(va, root);
                 kmem_cache_free(vmap_area_cachep, va);
         } else if (type == LE_FIT_TYPE) {
                 /*
                  * Split left edge of fit VA.
                  *
                  * |        |
                  * V NVA V      R
                  * |-------|-------|
                  */
                 va->va_start += size;
         } else if (type == RE_FIT_TYPE) {
                 /*
                  * Split right edge of fit VA.
                  *
                  *          |       |
                  *     L    V NVA V
                  * |-------|-------|
                  */
                 va->va_end = nva_start_addr;
         } else if (type == NE_FIT_TYPE) {
                 /*
                  * Split no edge of fit VA.
                  *
                  *     |        |
                  * L V NVA V R
                  * |---|-------|---|
                  */
                 lva = __this_cpu_xchg(ne_fit_preload_node, NULL);
                 if (unlikely(!lva)) {
                          /*
                           * For percpu allocator we do not do any pre-allocation
                           * and leave it as it is. The reason is it most likely
                           * never ends up with NE_FIT_TYPE splitting. In case of
                           * percpu allocations offsets and sizes are aligned to
                           * fixed align request, i.e. RE_FIT_TYPE and FL_FIT_TYPE
                           * are its main fitting cases.
                           *
                           * There are a few exceptions though, as an example it is
                           * a first allocation (early boot up) when we have "one"




                            * big free space that has to be split.
                            *
                            * Also we can hit this path in case of regular "vmap"
                            * allocations, if "this" current CPU was not preloaded.
                            * See the comment in alloc_vmap_area() why. If so, then
                            * GFP_NOWAIT is used instead to get an extra object for
                            * split purpose. That is rare and most time does not
                            * occur.
                            *
                            * What happens if an allocation gets failed. Basically,
                            * an "overflow" path is triggered to purge lazily freed
                            * areas to free some memory, then, the "retry" path is
                            * triggered to repeat one more time. See more details
                            * in alloc_vmap_area() function.
                            */
                           lva = kmem_cache_alloc(vmap_area_cachep, GFP_NOWAIT);
                           if (!lva)
                                   return -1;
                }

                /*
                 * Build the remainder.
                 */
                lva->va_start = va->va_start;
                lva->va_end = nva_start_addr;

                /*
                 * Shrink this VA to remaining size.
                 */
                va->va_start = nva_start_addr + size;
        } else {
                return -1;
        }

        if (type != FL_FIT_TYPE) {
                augment_tree_propagate_from(va);

                if (lva)           /* type == NE_FIT_TYPE */
                           insert_vmap_area_augment(lva, &va->rb_node, root, head);
        }

        return 0;
}
Listing 3-48: mm/vmalloc.c: adjust_va_to_fit_type()
```

<!-- src: P0208-06 -->
这里的注释写得很好，有助于理解正在发生的事。首先，代码通过清单 3-49 所示的 `enum fit_type` 对适配类型进行分类。

<!-- page: 209 -->

<!-- src: P0209-01; exact source code -->
```text
1337 enum fit_type {
1338          NOTHING_FIT = 0,
1339          FL_FIT_TYPE = 1,        /* full fit */
1340          LE_FIT_TYPE = 2,        /* left edge fit */
1341          RE_FIT_TYPE = 3,        /* right edge fit */
1342          NE_FIT_TYPE = 4         /* no edge fit */
1343 };
Listing 3-49: mm/vmalloc.c: enum fit_type
```

<!-- src: P0209-02 -->
这些类型分别是：

<!-- src: P0209-03 -->
- `NOTHING_FIT`：完全无法适配。

<!-- src: P0209-04; continuation in P0209-05 -->
- `FL_FIT_TYPE`：所需内存块与空闲块完全吻合（也就是两者大小和对齐均相同）。

<!-- src: P0209-05; continuation of P0209-04 -->

<!-- src: P0209-06; continuation in P0209-07 -->
- `LE_FIT_TYPE`：空闲块的“右侧”（较高地址）有一些多余空间，但左侧完全吻合。

<!-- src: P0209-07; continuation of P0209-06 -->

<!-- src: P0209-08; continuation in P0209-09 -->
- `RE_FIT_TYPE`：空闲块的“左侧”（较低地址）有一些多余空间，但右侧完全吻合。

<!-- src: P0209-09; continuation of P0209-08 -->

<!-- src: P0209-10; continuation in P0209-11 -->
- `NE_FIT_TYPE`：所需块位于空闲块内部，但两侧都留下“空隙”。

<!-- src: P0209-11; continuation of P0209-10 -->

<!-- src: P0209-12 -->
执行这种分类的逻辑定义在 `classify_va_fit_type()` 中，如清单 3-50 所示。

<!-- src: P0209-13; exact source code, continues next page -->
```text
1345 static __always_inline enum fit_type
1346 classify_va_fit_type(struct vmap_area *va,
1347          unsigned long nva_start_addr, unsigned long size)
1348 {
1349          enum fit_type type;
1350
1351          /* Check if it is within VA. */
1352          if (nva_start_addr < va->va_start ||
1353                          nva_start_addr + size > va->va_end)
1354                  return NOTHING_FIT;
1355
1356          /* Now classify. */
1357          if (va->va_start == nva_start_addr) {
1358                  if (va->va_end == nva_start_addr + size)
1359                          type = FL_FIT_TYPE;
1360                    else
1361                          type = LE_FIT_TYPE;
1362          } else if (va->va_end == nva_start_addr + size) {
1363                  type = RE_FIT_TYPE;
1364          } else {
1365                  type = NE_FIT_TYPE;
1366           }
1367
```

<!-- page: 210 -->

<!-- src: P0210-01; exact source code continuation -->
```text
1368          return type;
1369 }
Listing 3-50: mm/vmalloc.c: classify_va_fit_type()
```

<!-- src: P0210-02 -->
确定适配类型后，也就知道该怎么处理。若为 `NOTHING_FIT`，直接返回错误；若为 `LE_FIT_TYPE` 或 `RE_FIT_TYPE`，只需分别调整空闲块的 `va_start` 和 `va_end` 字段。这两种情况下都无须移除或添加节点。

<!-- src: P0210-03 -->
对于 `FL_FIT_TYPE`，直接通过 `unlink_va_augment()` 从树中移除节点，并通过 `kmem_cache_free()` 释放整个区域。

<!-- src: P0210-04 -->
对于 `NE_FIT_TYPE`，需要分配一个新块，描述拆分后两个独立空闲块中的一个。为此，代码采用一项优化：尝试从每 CPU 变量 `ne_fit_preload_node` 取得该块。这个变量由 `preload_this_cpu_lock()` 填充，而后者在每次分配尝试时由 `alloc_vmap_area()` 调用。新分配的块成为“左侧”块，原有块则被截短为“右侧”块。

<!-- src: P0210-05 -->
最后，对于除 `FL_FIT_TYPE` 外的所有情形，都会通过 `augment_tree_propagate_from()` 更新树并重新计算 `subtree_max_size` 值；若添加了新节点，还会通过 `insert_vmap_area_augment()` 将其插入。

<!-- src: P0210-06 -->
### 3.5.2 插入新分配的内存块

<!-- src: P0210-07 -->
最后来看 `alloc_vmap_area()` 的收尾步骤：对新分配的 `vmap_area` 调用 `insert_vmap_area()`，如清单 3-51 所示。

<!-- src: P0210-08; exact source code -->
```text
1065 static void
1066 insert_vmap_area(struct vmap_area *va,
1067          struct rb_root *root, struct list_head *head)
1068 {
1069          struct rb_node **link;
1070          struct rb_node *parent;
1071
1072          link = find_va_links(va, root, NULL, &parent);
1073          if (link)
1074                  link_va(va, root, parent, link, head);
1075 }
Listing 3-51: mm/vmalloc.c: insert_vmap_area()
```

<!-- src: P0210-09 -->
这里略过 `link_va()`，因为它主要使用内核的红黑树库代码将节点插入树中（同时将其加入节点链表）。我们转而关注 `find_va_links()`：它寻找应插入节点的位置，返回指向父节点空闲左子节点或右子节点位置的指针，以及父节点本身，如清单 3-52 所示。

<!-- src: P0210-10; exact source code, continues next page -->
```text
839  /*
840   * This function returns back addresses of parent node
841   * and its left or right link for further processing.
```

<!-- page: 211 -->

<!-- src: P0211-01; exact source code continuation -->
```text
842   *
843   * Otherwise NULL is returned. In that case all further
844   * steps regarding inserting of conflicting overlap range
845   * have to be declined and actually considered as a bug.
846   */
847  static __always_inline struct rb_node **
848  find_va_links(struct vmap_area *va,
849          struct rb_root *root, struct rb_node *from,
850          struct rb_node **parent)
851  {
852          struct vmap_area *tmp_va;
853          struct rb_node **link;
854
855          if (root) {
856                  link = &root->rb_node;
857                  if (unlikely(!*link)) {
858                          *parent = NULL;
859                          return link;
860                    }
861          } else {
862                  link = &from;
863           }
864
865           /*
866           * Go to the bottom of the tree. When we hit the last point
867           * we end up with parent rb_node and correct direction, i name
868           * it link, where the new va->rb_node will be attached to.
869            */
870          do {
871                  tmp_va = rb_entry(*link, struct vmap_area, rb_node);
872
873                    /*
874                   * During the traversal we also do some sanity check.
875                   * Trigger the BUG() if there are sides(left/right)
876                   * or full overlaps.
877                     */
878                  if (va->va_end <= tmp_va->va_start)
879                          link = &(*link)->rb_left;
880                  else if (va->va_start >= tmp_va->va_end)
881                          link = &(*link)->rb_right;
882                  else {
883                          WARN(1, "vmalloc bug: 0x%lx-0x%lx overlaps with 0x%lx
-0x%lx\n",
884                                  va->va_start, va->va_end, tmp_va->va_start,
tmp_va->va_end);
885
886                          return NULL;
```

<!-- page: 212 -->

<!-- src: P0212-01; exact source code continuation -->
```text
887                    }
888          } while (*link);
889
890          *parent = &tmp_va->rb_node;
891          return link;
892  }
Listing 3-52: mm/vmalloc.c: find_va_links()
```

<!-- src: P0212-02 -->
如果指定了 `root` 参数，就从该处开始搜索，并检查是否至少有一个节点；若没有，则退出。否则，从 `from` 开始。

<!-- src: P0212-03 -->
随后，逻辑只是遍历节点：如果当前节点位于待插入块末端之后，就向左移动；否则向右移动。同时还会检查是否因有缺陷的 `vmalloc` 实现产生意外重叠。最终，当指针指向父节点左侧或右侧的空指针时结束，并返回该指针。

<!-- src: P0212-04 -->
### 3.5.3 物理内存分配

<!-- src: P0212-05 -->
`__vmalloc_node_range()` 的最后部分通过 `__vmalloc_area_node()` 分配并映射底层物理内存。该函数由 `gfp_mask` 和 `prot` 参数控制：前者定义如何分配物理页，后者定义页表标志，因此调用者可以完全控制这些页如何映射。

<!-- src: P0212-06 -->
清单 3-53 展示了该函数的第一部分。

<!-- src: P0212-07; exact source code, continues next page -->
```text
2988 static void *__vmalloc_area_node(struct vm_struct *area, gfp_t gfp_mask,
2989                                   pgprot_t prot, unsigned int page_shift,
2990                                   int node)
2991 {
2992          const gfp_t nested_gfp = (gfp_mask & GFP_RECLAIM_MASK) | __GFP_ZERO;
2993          bool nofail = gfp_mask & __GFP_NOFAIL;
2994          unsigned long addr = (unsigned long)area->addr;
2995          unsigned long size = get_vm_area_size(area);
2996          unsigned long array_size;
2997          unsigned int nr_small_pages = size >> PAGE_SHIFT;
2998          unsigned int page_order;
2999          unsigned int flags;
3000          int ret;
3001
3002          array_size = (unsigned long)nr_small_pages * sizeof(struct page *);
3003          gfp_mask |= __GFP_NOWARN;
3004          if (!(gfp_mask & (GFP_DMA | GFP_DMA32)))
3005                  gfp_mask |= __GFP_HIGHMEM;
3006
3007          /* Please note that the recursion is strictly bounded. */
3008          if (array_size > PAGE_SIZE) {
3009                  area->pages = __vmalloc_node(array_size, 1, nested_gfp, node,
3010                                              area->caller);
```

<!-- page: 213 -->

<!-- src: P0213-01; exact source code continuation -->
```text
3011          } else {
3012                  area->pages = kmalloc_node(array_size, nested_gfp, node);
3013           }
3014
3015          if (!area->pages) {
3016                  warn_alloc(gfp_mask, NULL,
3017                          "vmalloc error: size %lu, failed to allocated page
array size %lu",
3018                          nr_small_pages * PAGE_SIZE, array_size);
3019                  free_vm_area(area);
3020                  return NULL;
3021           }
Listing 3-53: mm/vmalloc.c: __vmalloc_area_node() preface
```

<!-- src: P0213-02 -->
首先，通过 `get_vm_area_size()` 确定需要分配多少个基本页。该函数取得区域大小并减去保护页，如清单 3-54 所示。

<!-- src: P0213-03; exact source code -->
```text
198  static inline size_t get_vm_area_size(const struct vm_struct *area)
199  {
200          if (!(area->flags & VM_NO_GUARD))
201                  /* return actual size without guard page */
202                  return area->size - PAGE_SIZE;
203           else
204                  return area->size;
205
206  }
Listing 3-54: include/linux/vmalloc.h: get_vm_area_size()
```

<!-- src: P0213-04 -->
回到 `__vmalloc_area_node()`，接下来要分配一个数组，用来保存指向 `struct page` 的指针，并将该数组放在 `struct vm_struct->pages` 字段中。如果数组所需空间小于一页，就通过 `kmalloc_node()` 使用 slab 分配器；否则，使用 `__vmalloc_node()` 为这个指针数组进行一次嵌套的 `vmalloc` 分配，同时设置 `__GFP_ZERO` 将其清零。任一分配失败都会报错、清理并返回 `NULL`。代码还通过 `__GFP_NOWARN` 指定分配失败时不输出警告；若未设置 DMA 标志，则设置 `__GFP_HIGHMEM`，但这与 64 位体系结构无关。接下来分配物理页，如清单 3-55 所示。

<!-- src: P0213-05; exact source code, continues next page -->
```text
3023          set_vm_area_page_order(area, page_shift - PAGE_SHIFT);
3024          page_order = vm_area_page_order(area);
3025
3026          area->nr_pages = vm_area_alloc_pages(gfp_mask | __GFP_NOWARN,
3027                  node, page_order, nr_small_pages, area->pages);
3028
3029          atomic_long_add(area->nr_pages, &nr_vmalloc_pages);
3030          if (gfp_mask & __GFP_ACCOUNT) {
```

<!-- page: 214 -->

<!-- src: P0214-01; exact source code continuation -->
```text
3031                  int i;
3032
3033                  for (i = 0; i < area->nr_pages; i++)
3034                          mod_memcg_page_state(area->pages[i], MEMCG_VMALLOC, 1)
;
3035           }
3036
3037           /*
3038           * If not enough pages were obtained to accomplish an
3039           * allocation request, free them via __vfree() if any.
3040            */
3041          if (area->nr_pages != nr_small_pages) {
3042                  warn_alloc(gfp_mask, NULL,
3043                          "vmalloc error: size %lu, page order %u, failed to
allocate pages",
3044                          area->nr_pages * PAGE_SIZE, page_order);
3045                  goto fail;
3046           }
Listing 3-55: mm/vmalloc.c: __vmalloc_area_node() physical allocation
```

<!-- src: P0214-02 -->
我们通过 `set_vm_area_page_order()` 设置 `struct vm_struct->page_order` 字段；该函数断言，除非允许大页分配，否则阶必须为 0。实际分配由 `vm_area_alloc_pages()` 执行（见清单 3-57）；随后进行一些 cgroup 记账，并确认分配成功。若未成功，就退出并报告失败。

<!-- src: P0214-03 -->
最后，按清单 3-56 所示映射内存。

<!-- src: P0214-04; exact source code, continues next page -->
```text
3048           /*
3049           * page tables allocations ignore external gfp mask, enforce it
3050           * by the scope API
3051            */
3052          if ((gfp_mask & (__GFP_FS | __GFP_IO)) == __GFP_IO)
3053                  flags = memalloc_nofs_save();
3054          else if ((gfp_mask & (__GFP_FS | __GFP_IO)) == 0)
3055                  flags = memalloc_noio_save();
3056
3057          do {
3058                  ret = vmap_pages_range(addr, addr + size, prot, area->pages,
3059                            page_shift);
3060                  if (nofail && (ret < 0))
3061                          schedule_timeout_uninterruptible(1);
3062          } while (nofail && (ret < 0));
3063
3064          if ((gfp_mask & (__GFP_FS | __GFP_IO)) == __GFP_IO)
3065                  memalloc_nofs_restore(flags);
3066          else if ((gfp_mask & (__GFP_FS | __GFP_IO)) == 0)
3067                  memalloc_noio_restore(flags);
```

<!-- page: 215 -->

<!-- src: P0215-01; exact source code continuation -->
```text
3068
3069          if (ret < 0) {
3070                  warn_alloc(gfp_mask, NULL,
3071                          "vmalloc error: size %lu, failed to map pages",
3072                          area->nr_pages * PAGE_SIZE);
3073                  goto fail;
3074           }
3075
3076          return area->addr;
3077
3078 fail:
3079          __vfree(area->addr);
3080          return NULL;
3081 }
Listing 3-56: mm/vmalloc.c: __vmalloc_area_node() virtual mapping
```

<!-- src: P0215-02 -->
我们先确保整个映射过程中遵守 `__GFP_FS` 和 `__GFP_IO` 标志，然后通过 `vmap_pages_range()` 执行实际映射。若用户设置了 `__GFP_NOFAIL`，失败后会重试映射；如果分配失败，就发出警告并退出；若成功，则返回新映射的虚拟地址。

<!-- src: P0215-03 -->
下面深入考察 `vm_area_alloc_pages()` 如何执行物理分配，首先看清单 3-57 中该函数的开头部分。

<!-- src: P0215-04; listing 3-57 continues through P0216-03 -->
<!-- src: P0215-05; listing 3-57 continuation -->
<!-- src: P0215-06; listing 3-57 continuation -->
<!-- src: P0215-07; listing 3-57 continuation -->
<!-- src: P0215-08; listing 3-57 continuation -->
<!-- page: 216 -->
<!-- src: P0216-01; listing 3-57 continuation -->
<!-- src: P0216-02; listing 3-57 continuation -->
<!-- src: P0216-03; complete listing restored from PDF physical pages 215–216 -->
```text
static inline unsigned int
vm_area_alloc_pages(gfp_t gfp, int nid,
                unsigned int order, unsigned int nr_pages, struct page **pages)
{
        unsigned int nr_allocated = 0;
        struct page *page;
        int i;

         /*
          * For order-0 pages we make use of bulk allocator, if
          * the page array is partly or not at all populated due
          * to fails, fallback to a single page allocator that is
          * more permissive.
          */
         if (!order) {
                 gfp_t bulk_gfp = gfp & ~__GFP_NOFAIL;

                     while (nr_allocated < nr_pages) {
                             unsigned int nr, nr_pages_request;

                             /*
                              * A maximum allowed request is hard-coded and is 100
                              * pages per call. That is done in order to prevent a



                               * long preemption off scenario in the bulk-allocator
                               * so the range is [1:100].
                               */
                              nr_pages_request = min(100U, nr_pages - nr_allocated);

                              /* memory allocation should consider mempolicy, we can't
                               * wrongly use nearest node when nid == NUMA_NO_NODE,
                               * otherwise memory may be allocated in only one node,
                               * but mempolicy wants to alloc memory by interleaving.
                               */
                              if (IS_ENABLED(CONFIG_NUMA) && nid == NUMA_NO_NODE)
                                      nr = alloc_pages_bulk_array_mempolicy(bulk_gfp,
                                                              nr_pages_request,
                                                              pages + nr_allocated);

                              else
                                      nr = alloc_pages_bulk_array_node(bulk_gfp, nid,
                                                              nr_pages_request,
                                                              pages + nr_allocated);

                              nr_allocated += nr;
                              cond_resched();

                              /*
                               * If zero or pages were obtained partly,
                               * fallback to a single page allocator.
                               */
                              if (nr != nr_pages_request)
                                      break;
                   }
        }
Listing 3-57: mm/vmalloc.c: vm_area_alloc_pages() preface and order-0 allocation
```

<!-- src: P0216-04 -->
若分配的是 0 阶页，就批量分配：在启用 NUMA 且未指定特定节点时，使用 `alloc_pages_bulk_array_mempolicy()`；否则使用 `alloc_pages_bulk_array_node()`。这些函数可以在整个操作期间共用一把锁，因此分配页的效率更高。

<!-- src: P0216-05 -->
我们选择每批最多分配 100 页，以免在页分配器中耗费过长时间而带来阻塞风险。

<!-- src: P0216-06 -->
如果批量分配失败（未能取得所需页数），就落入用于高阶页的代码，作为回退路径逐页分配，如清单 3-58 所示。

<!-- src: P0216-07; exact source code, continues next page -->
```text
2951          /* High-order pages or fallback path if "bulk" fails. */
2952
2953          while (nr_allocated < nr_pages) {
```

<!-- page: 217 -->

<!-- src: P0217-01; exact source code continuation -->
```text
2954                  if (fatal_signal_pending(current))
2955                          break;
2956
2957                  if (nid == NUMA_NO_NODE)
2958                          page = alloc_pages(gfp, order);
2959                    else
2960                          page = alloc_pages_node(nid, gfp, order);
2961                  if (unlikely(!page))
2962                          break;
2963                    /*
2964                   * Higher order allocations must be able to be treated as
2965                   * indepdenent small pages by callers (as they can with
2966                   * small-page vmallocs). Some drivers do their own refcounting
2967                   * on vmalloc_to_page() pages, some use page->mapping,
2968                   * page->lru, etc.
2969                     */
2970                  if (order)
2971                          split_page(page, order);
2972
2973                    /*
2974                   * Careful, we allocate and map page-order pages, but
2975                   * tracking is done per PAGE_SIZE page so as to keep the
2976                   * vm_struct APIs independent of the physical/mapped size.
2977                     */
2978                  for (i = 0; i < (1U << order); i++)
2979                          pages[nr_allocated + i] = page + i;
2980
2981                  cond_resched();
2982                  nr_allocated += 1U << order;
2983           }
2984
2985          return nr_allocated;
2986 }
Listing 3-58: mm/vmalloc.c: vm_area_alloc_pages() higher order allocation
```

<!-- src: P0217-02 -->
通过 `fatal_signal_pending()` 检查是否可能阻塞一个致命信号后，直接分配一个页：未指定节点时通过 `alloc_pages()`，指定节点时通过 `alloc_pages_node()`。

<!-- src: P0217-03 -->
由于分配时未设置 `__GFP_COMP`，即使页的阶较高，也不会标记为复合页。因此，使用 `split_page()` 为每个独立页设置引用计数，使它们成为单独的页。

<!-- src: P0217-04 -->
随后将已分配的页填入 `pages` 数组，并返回分配数量。

<!-- page: 218 -->

<!-- src: P0218-01 -->
### 3.5.4 虚拟映射

<!-- src: P0218-02 -->
`vmalloc` 的关键映射代码由 `vmap_pages_range()` 实现；`__vmalloc_area_node()`（见清单 3-56）以及 `vm_map_ram()`、`vmap()` 都会调用它。

<!-- src: P0218-03 -->
清单 3-59 展示了这个函数。

<!-- src: P0218-04; exact source code -->
```text
604  /**
605   * vmap_pages_range - map pages to a kernel virtual address
606   * @addr: start of the VM area to map
607   * @end: end of the VM area to map (non-inclusive)
608   * @prot: page protection flags to use
609   * @pages: pages to map (always PAGE_SIZE pages)
610   * @page_shift: maximum shift that the pages may be mapped with, @pages must
611   * be aligned and contiguous up to at least this shift.
612   *
613   * RETURNS:
614   * 0 on success, -errno on failure.
615   */
616  static int vmap_pages_range(unsigned long addr, unsigned long end,
617                  pgprot_t prot, struct page **pages, unsigned int page_shift)
618  {
619          int err;
620
621          err = vmap_pages_range_noflush(addr, end, prot, pages, page_shift);
622          flush_cache_vmap(addr, end);
623          return err;
624  }
Listing 3-59: mm/vmalloc.c: vmap_pages_range()
```

<!-- src: P0218-05 -->
该函数先在 `vmap_pages_range_noflush()` 中执行核心映射逻辑，再通过 `flush_cache_vmap()` 冲刷该范围的内存缓存（如果体系结构要求这样做；在 x86-64 和 arm64 上，这一步什么也不做）。清单 3-60 展示了 `vmap_pages_range_noflush()`。

<!-- src: P0218-06; exact source code, continues next page -->
```text
578  int vmap_pages_range_noflush(unsigned long addr, unsigned long end,
579                  pgprot_t prot, struct page **pages, unsigned int page_shift)
580  {
581          unsigned int i, nr = (end - addr) >> PAGE_SHIFT;
582
583          WARN_ON(page_shift < PAGE_SHIFT);
584
585          if (!IS_ENABLED(CONFIG_HAVE_ARCH_HUGE_VMALLOC) ||
586                          page_shift == PAGE_SHIFT)
587                  return vmap_small_pages_range_noflush(addr, end, prot, pages);
588
589          for (i = 0; i < nr; i += 1U << (page_shift - PAGE_SHIFT)) {
590                  int err;
591
```

<!-- page: 219 -->

<!-- src: P0219-01; exact source code continuation -->
```text
592                  err = vmap_range_noflush(addr, addr + (1UL << page_shift),
593                                          __pa(page_address(pages[i])), prot,
594                                              page_shift);
595                  if (err)
596                          return err;
597
598                  addr += 1UL << page_shift;
599           }
600
601          return 0;
602  }
Listing 3-60: mm/vmalloc.c: vmap_pages_range_noflush()
```

<!-- src: P0219-02 -->
如果体系结构不支持大页，或者此次未使用大页，就由 `vmap_small_pages_range_noflush()` 执行映射。否则，每个单独的页都通过 `vmap_range_noflush()` 映射。

<!-- src: P0219-03 -->
为简洁起见，清单 3-61 只考察 `vmap_small_pages_range_noflush()`。

<!-- src: P0219-04; exact source code, continues next page -->
```text
542  static int vmap_small_pages_range_noflush(unsigned long addr, unsigned long
end,
543                  pgprot_t prot, struct page **pages)
544  {
545          unsigned long start = addr;
546          pgd_t *pgd;
547          unsigned long next;
548          int err = 0;
549          int nr = 0;
550          pgtbl_mod_mask mask = 0;
551
552          BUG_ON(addr >= end);
553          pgd = pgd_offset_k(addr);
554          do {
555                  next = pgd_addr_end(addr, end);
556                  if (pgd_bad(*pgd))
557                          mask |= PGTBL_PGD_MODIFIED;
558                  err = vmap_pages_p4d_range(pgd, addr, next, prot, pages, &nr,
&mask);
559                  if (err)
560                          return err;
561          } while (pgd++, addr = next, addr != end);
562
563          if (mask & ARCH_PAGE_TABLE_SYNC_MASK)
564                  arch_sync_kernel_mappings(start, end);
565
566          return 0;
567  }
```

<!-- page: 220 -->

<!-- src: P0220-01; exact source listing caption -->
```text
Listing 3-61: mm/vmalloc.c: vmap_small_pages_range_noflush()
```

<!-- src: P0220-02 -->
代码按类似模式逐级经过每一层页表，并通过 `mask` 跟踪哪些页表项已经更新。每次调用 `pXd_addr_end()`，都会取得该层级下一边界对应的虚拟地址（这里是下一个 PGD 条目）。

<!-- src: P0220-03 -->
这个层级有一项区别：对于需要同步的体系结构，发生需要同步的更新时会调用 `arch_sync_kernel_mappings()`。x86-64 不需要这一步，因为初始化期间会调用 `preallocate_vmalloc_pages()`，确保覆盖 `vmalloc` 空间的共享页表项已经正确分配；所有进程页表都以这些条目为来源。

<!-- src: P0220-04; source extraction includes prose introduction before code -->
清单 3-62 展示了 `vmap_pages_p4d_range()`。

```text
524  static int vmap_pages_p4d_range(pgd_t *pgd, unsigned long addr,
525                  unsigned long end, pgprot_t prot, struct page **pages, int *nr
,
526                  pgtbl_mod_mask *mask)
527  {
528          p4d_t *p4d;
529          unsigned long next;
530
531          p4d = p4d_alloc_track(&init_mm, pgd, addr, mask);
532          if (!p4d)
533                  return -ENOMEM;
534          do {
535                  next = p4d_addr_end(addr, end);
536                  if (vmap_pages_pud_range(p4d, addr, next, prot, pages, nr,
mask))
537                          return -ENOMEM;
538          } while (p4d++, addr = next, addr != end);
539          return 0;
540  }
Listing 3-62: mm/vmalloc.c: vmap_pages_p4d_range()
```

<!-- src: P0220-05 -->
其模式类似，只是使用 `p4d_alloc_track()`。它与 `p4d_alloc()` 作用相同，但还跟踪前面展示的页表是否被修改，例如分配新 P4D、从而修改 PGD 条目时。

<!-- src: P0220-06 -->
每一级页表都为此使用相应的 `pXd_alloc_track()` 函数，使顶层的 `arch_sync_kernel_mappings()` 逻辑能够应用于该体系结构中任何需要触发同步的层级更新。

<!-- src: P0220-07 -->
PUD 页表项的对应函数为 `vmap_pages_pud_range()`，如清单 3-63 所示。

<!-- src: P0220-08; exact source code, continues next page -->
```text
506  static int vmap_pages_pud_range(p4d_t *p4d, unsigned long addr,
```

<!-- page: 221 -->

<!-- src: P0221-01; exact source code continuation -->
```text
507                  unsigned long end, pgprot_t prot, struct page **pages, int *nr
,
508                  pgtbl_mod_mask *mask)
509  {
510          pud_t *pud;
511          unsigned long next;
512
513          pud = pud_alloc_track(&init_mm, p4d, addr, mask);
514          if (!pud)
515                  return -ENOMEM;
516          do {
517                  next = pud_addr_end(addr, end);
518                  if (vmap_pages_pmd_range(pud, addr, next, prot, pages, nr,
mask))
519                          return -ENOMEM;
520          } while (pud++, addr = next, addr != end);
521          return 0;
522  }
Listing 3-63: mm/vmalloc.c: vmap_pages_pud_range()
```

<!-- src: P0221-02 -->
PMD 的对应函数是清单 3-64 所示的 `vmap_pages_pmd_range()`。

<!-- src: P0221-03; exact source code -->
```text
488  static int vmap_pages_pmd_range(pud_t *pud, unsigned long addr,
489                  unsigned long end, pgprot_t prot, struct page **pages, int *nr
,
490                  pgtbl_mod_mask *mask)
491  {
492          pmd_t *pmd;
493          unsigned long next;
494
495          pmd = pmd_alloc_track(&init_mm, pud, addr, mask);
496          if (!pmd)
497                  return -ENOMEM;
498          do {
499                  next = pmd_addr_end(addr, end);
500                  if (vmap_pages_pte_range(pmd, addr, next, prot, pages, nr,
mask))
501                          return -ENOMEM;
502          } while (pmd++, addr = next, addr != end);
503          return 0;
504  }
Listing 3-64: mm/vmalloc.c: vmap_pages_pmd_range()
```

<!-- src: P0221-04 -->
这些函数彼此大体相同；不过，`vmap_pages_pte_range()` 还会执行更多工作，如清单 3-65 所示。

<!-- src: P0221-05; exact source code, continues next page -->
```text
457  static int vmap_pages_pte_range(pmd_t *pmd, unsigned long addr,
```

<!-- page: 222 -->

<!-- src: P0222-01; exact source code continuation -->
```text
458                  unsigned long end, pgprot_t prot, struct page **pages, int *nr
,
459                  pgtbl_mod_mask *mask)
460  {
461          pte_t *pte;
462
463           /*
464           * nr is a running index into the array which helps higher level
465           * callers keep track of where we're up to.
466            */
467
468          pte = pte_alloc_kernel_track(pmd, addr, mask);
469          if (!pte)
470                  return -ENOMEM;
471          do {
472                  struct page *page = pages[*nr];
473
474                  if (WARN_ON(!pte_none(*pte)))
475                          return -EBUSY;
476                  if (WARN_ON(!page))
477                          return -ENOMEM;
478                  if (WARN_ON(!pfn_valid(page_to_pfn(page))))
479                          return -EINVAL;
480
481                  set_pte_at(&init_mm, addr, pte, mk_pte(page, prot));
482                    (*nr)++;
483          } while (pte++, addr += PAGE_SIZE, addr != end);
484          *mask |= PGTBL_PTE_MODIFIED;
485          return 0;
486  }
Listing 3-65: mm/vmalloc.c: vmap_pages_pte_range()
```

<!-- src: P0222-02 -->
该函数不同于前述函数：它既分配 PTE 目录，也给 PTE 条目赋值。代码会确认 PTE 条目为空、后备页已指定、拟使用的 PFN 有效，并通过 `nr` 跟踪已经映射的页数。

<!-- src: P0222-03 -->
如此详细地考察 `vmalloc` 的实现，不仅是为了理解它如何实现，也是为了深入观察虚拟内存和物理内存各自如何管理。

<!-- src: P0222-04 -->
由于 `vmalloc` 使用简单的首次适配分配器（与物理内存分配器不同），这里就不再考察 `vfree()`；它大体遵循类似模式。

<!-- page: 223 -->

<!-- src: P0223-01; PDF physical page 223 has only running copyright header, no book body -->
