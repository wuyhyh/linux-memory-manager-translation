<!-- page: 138 -->

# 3

## 虚拟内存

可以说，硬件提供的最重要的内存特性是能够完全抽象内存地址。这构成了现代内存管理的基础，因为它允许将每个运行进程的地址空间分离开来，并允许内核决定内存范围的权限以及如何访问无效地址。在本章中，我们将研究内核如何初始化和管理虚拟内存。

过去，硬件对软件能够访问机器上所有可用物理内存没有限制。这在几个方面存在问题：

稳定性 程序可以访问内存，无论它是谁的——它自己的、另一个程序的或系统的。这意味着，导致访问非预期内存的编程错误可能导致不可恢复的内存损坏，如果你幸运的话会导致系统挂起，如果你不幸的话会导致数据丢失。

复杂性 加载程序变得非常复杂。操作系统必须确保它以某种方式在内存中加载程序，使得它不

<!-- page: 139 -->

不仅不会与其他程序的地址空间重叠，而且也不会与其尚未使用的内存重叠。

安全性 每个进程的权限都与其他进程相同，并且可以随意访问任何数据，无论其多么敏感，这意味着实际上程序之间根本不存在任何安全性。

连续性 连续的内存块是指跨越一个没有间隙的地址范围的内存块。如果你直接暴露物理内存，那么获取连续的内存块就会成为一个真正的问题；你无法控制物理内存的布局，因此碎片化始终是一个威胁，而且内存无法移动，因为任何引用它的程序都持有指向内存中实际位置的指针，任何移动尝试都会使该指针失效。一个合理的程序会期望被分配连续的内存，因此，由于碎片化导致的内存耗尽变得很有可能发生。

容量 当直接暴露物理内存时，你只能访问系统可用的物理内存。这似乎是一个无关紧要的问题，但由于分页等功能不可用，导致内存耗尽成为一个严重的系统故障。

在计算机发展的历史中，人们尝试过解决这些问题的不同方法，但硬件开发者最终达成一致的是虚拟内存。

这个概念很简单。与其直接暴露物理内存，不如使用虚拟地址，这些虚拟地址可以以页为粒度和对齐方式任意映射到物理地址。一旦这样做，你就可以让每个进程相信它拥有所有可用的内存，从而一举消除上述所有问题。

注 我在这里区分程序和进程，因为没有虚拟内存，进程的概念是相当没有意义的。

虚拟内存的概念确实需要在“特权”内核代码和“非特权”用户空间之间进行分离，因为将虚拟内存映射到物理内存的能力意味着可以访问所有内存，因此只有内核才被允许这样做。

最终，对虚拟内存的支持必须来自硬件，硬件提供了更改虚拟内存映射的能力，并确定当前执行的代码是否具有特权（从而确定是否可以更改映射）。

利用此功能，内核可以为用户空间进程切换虚拟映射，使每个进程拥有自己独立的虚拟地址空间。内核提供系统调用，以页为粒度在其地址空间中分配内存，从而完全抽象了获取内存的过程。从内核的角度来看，这是一个两步过程：分配物理内存，然后将其映射到进程中。

当用户空间进程访问未映射的内存或不允许其访问的内存，或者尝试执行不允许的操作时

<!-- page: 140 -->

在该虚拟内存范围内（例如，在只读映射中写入，或在标记为不可执行的内存中执行代码），CPU 会生成一个缺页异常，这是一种内核可以捕获并响应的硬件异常。

当访问其不应访问的任意内存时，内核可以以每位应用程序开发人员都熟悉的方式使进程发生段错误（segfault）。然而，缺页异常也可以用于促进其他有用的功能（非详尽列表）：

按需分页（Demand paging）我们之前说过，从内核的角度来看，用户态内存分配是一个两步过程：物理分配和虚拟映射。然而，内核也可以选择“懒惰”处理，将其变为零步操作——只需更新一个内部数据结构，以表明已分配的内存范围是一个有效的虚拟内存范围。这样做允许内核将实际的分配和映射推迟到内存被访问时（而不是分配时，此时会引发缺页异常）。这是一个强大的概念，我们将在第 4 章关于进程内存和第 6 章关于缺页异常中重新探讨。

写时复制（Copy-On-Write, CoW）语义 Unix 操作系统的一个重要设施是能够 fork 进程。这是指进程创建一个自身的精确副本，作为新的子进程独立执行。虚拟内存允许一种非常高效的方式来实现这一点：复制虚拟内存映射（但不复制底层的物理内存），并将它们标记为只读和“写时复制”。顾名思义，这指示内核仅在内存被写入时才复制底层的物理内存。通过将映射标记为只读，我们可以利用由此产生的缺页异常来仅复制那些被写入的页。

NUMA 平衡 在 NUMA 系统中，一个核心访问某些非“本地”内存（即物理上不在其附近）可能需要更长的时间。可能并不明显哪个核心最终会访问特定的内存页，因此为了确保内存分配高效分布，用户态内存可以被定期取消映射，从而允许缺页时迁移（migrate-on-fault）语义——也就是说，如果当前在缺页时访问内存的核心并非该内存的本地核心，则进行迁移并重新映射。

由于虚拟内存所依赖的硬件机制不可避免地具有架构特异性，为了简洁起见，我选择专注于 x86-64 架构，针对那些直接与硬件交互的内核代码部分（正如我在整本书中所做的那样）。这仅适用于此处检查的一小部分代码，因此本章的大部分内容无论架构如何都保持相关。

## 3.1 页表

在上一章关于物理内存分配的讨论中，我曾指出，为了能够合理地进行管理，内存必须被划分为页。同样的原则也适用于虚拟内存映射，它们也必须以页为粒度进行映射，才能保持可管理性。

<!-- page: 141 -->

这就引出了一个问题：我们应如何将虚拟页映射到物理页？仅仅将内存划分为页并不能让我们免于内存耗尽，因为一个 64 位系统拥有多达 2^64 字节的可用地址空间。如果内存被划分为 4KiB 的页并采用直接映射，这将产生 4,503,599,627,370,496 个页，仅映射元数据就需要 32 PB 的 RAM。将页大小增加到任何合理范围内，对此问题的解决都微乎其微。

当然，没有任何现实系统会一次性映射所有可能的虚拟内存地址，因此我们需要一种机制来表示部分虚拟地址空间未被映射。鉴于大部分虚拟地址空间在任何时候都将保持未映射状态，解决方案是使用稀疏映射——即仅映射我们所需的部分，并以尽可能消除空映射元数据的方式进行映射。

我们需要在内存中存储元数据，由于可分配的最小内存单位是单个基础页，因此获取稀疏映射的最有效方法是将每个虚拟地址划分为每次一个页大小的可能映射。我们将这些映射表中的每一个称为页表。

页表按页表层级排列；要在层级中的较低层级存在一个页，至少需要在较高层级存在一个指向它的表项。这意味着我们仅在至少有一个映射时才分配元数据，从而最小化在空映射上浪费的空间。

页表层级始于一个全局页表，该页表对给定进程始终可访问，称为页全局目录（PGD）。PGD 提供下一粒度层级页表的物理地址，后者提供再下一层级页表的物理地址，依此类推，直到最终提供被映射数据的物理地址。

我们如何将虚拟地址映射到页表中的表项？我们将地址视为一系列相邻的索引，分别指向每个页表层级，最终指向页本身。

为了清晰起见，让我们考察具体的示例。这里我们将讨论 x86-64 的页表语义，但这些概念在其他架构上保持不变。在页大小为 4KiB 且每个地址为 8 字节的情况下，这意味着我们一次可以设置的最小映射数量是 512 个页（2MiB 的地址空间）。

由于 512 = 2^9 且 4,096 = 2^12，我们需要 12 位用于虚拟地址指向的数据页偏移量，以及每个页表层级 9 位。现代 x86-64 硬件最多支持 57 位的物理内存。由于对物理上不存在的内存进行虚拟寻址毫无意义，这意味着虚拟内存地址只有低 57 位是有意义的，因此我们需要多达五个页表层级来映射虚拟内存。

**注意** 在 x84-64 中，虚拟地址必须为规范形式，这意味着所有高位必须等于最高允许位。例如，如果第 56 位为 0，则第 57 位到第 63 位也必须为 0。如果第 56 位为 1，它们也必须为 1。

事实证明，五级 x86-64 虚拟地址是任何架构支持的最大值。大多数消费级 x86-64 系统仅支持 48 位

<!-- page: 142 -->

（四级），而其他架构或配置可能支持显著更少的位数。内核通过定义五个页表层级并巧妙地使用宏来忽略不存在的层级（将它们折叠到上一层级）来处理这一问题。

表 3-1 展示了内核中的页表（注意类型声明是特定于架构的）。

表 3-1：页表层级

```text
Level Entry type Count       Bit offset   Description
PGD pgd_t      PTRS_PER_PGD PGDIR_SHIFT Page global directory
P4D  p4d_t      PTRS_PER_P4D P4D_SHIFT   Page fourth-level directory
PUD  pud_t      PTRS_PER_PUD PUD_SHIFT   Page upper directory
PMD pmd_t      PTRS_PER_PMD PMD_SHIFT   Page middle directory
PTE   pte_t      PTRS_PER_PTE PAGE_SHIFT  Page table entry directory
```

这些表项类型中的每一个都定义了这些表中的一个单独表项，其中包含层级中下一层级页表的物理地址（或者在 PTE 的情况下，包含由虚拟地址引用的数据所在数据页的地址），因此 PGD 包含 P4D 的物理地址，P4D 包含 PUD 的物理地址，依此类推。

作为一种基本的类型安全形式，这些类型被实现为包装其底层值的裸结构体。内核为 x86-64 定义了底层基本数据类型，如清单 3-1 中所示的 64 位特定包装器。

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

这些值类型随后被清单 3-2 中所示的实际页表类型包装器所包装。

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

![Vector illustrations or tables on PDF page 142](../images/page-0142-vector-snapshot.png)

<!-- page: 143 -->

以这种方式声明这些类型意味着编译器会进行检查，以确保 PGD 表项永远不会被 P4D 取代，P4D 表项永远不会被 PUD 取代，依此类推。

### 3.1.1 页表操作

存在大量主要用于页表操作的辅助函数，其中大多数是特定于架构的。我们将简要考察这些函数，以提供对内核操作范围的一个概念。

首先，我们将考虑特定于 PGD 和 P4D 页表级别的页表标志，如表 3-2 所示。由于这些级别不直接映射页，且通常不会更改其标志，因此为它们定义的操作较少。

表 3-2：页表辅助函数：PGD 和 P4D

```text
PGD       P4D
Get raw value pgd_val()      p4d_val()
Cast raw value __pgd()        __p4d()
Get index pgd_index()    p4d_index()
Get next level pgd_offset()†  p4d_offset()
Get flags pgd_flags()    p4d_flags()
Get PFN pgd_pfn()      p4d_pfn()
Get page table struct page pgd_page()     p4d_page()
Get next entry address pgd_addr_end() p4d_addr_end()
Get fine-grained lock (split) -                     -
Get fine-grained lock (shared) -                     -
Acquire fine-graned lock -                     -
In bad state? pgd_bad()      p4d_bad()
Is empty? pgd_none()     p4d_none()
Are the same? pgd_same()     p4d_same()
From PFN/flags -                     -
From struct page/flags -               -
From entry/flags -                     -
Set flags -                     -
Clear flags -                     -
Set entry set_pgd()      set_p4d()
Set entry with check -                     -
Clear pgd_clear()    p4d_clear()
Get or allocate next level pgd_alloc()    p4d_alloc()
Get/allocate w/tracking -               p4d_alloc_track()
Allocate -               __p4d_alloc()
Free pgd_free()     p4d_free()
Set from struct page pgd_populate() p4d_populate()
```

然后，我们在表 3-3 中考察 PUD、PMD 和 PTE 页表级别的页表辅助函数。图例：⋆– PTE 锁在通过 pte_offset_map_lock() 获取 PTE 项的同时应用。⋆⋆– 对于内核分配，可以通过 pte_alloc_kernel_track() 执行 PTE 的检索或分配。† – 对于内核映射，我们也可以使用 pgd_offset_k()。

![Vector illustrations or tables on PDF page 143](../images/page-0143-vector-snapshot.png)

<!-- page: 144 -->

表 3-3：页表辅助函数：PUD、PMD、PTE

```text
PUD          PMD         PTE
Get raw value pud_val()         pmd_val()         pte_val()
Cast raw value __pud()           __pmd()           __pte()
Get index pud_index()       pmd_index()       pte_index()
Get next level pud_offset()      pmd_offset()      pte_offset_map()
Get flags pud_pgprot()      pmd_pgprot()      pte_pgprot()
Get PFN pud_pfn()         pmd_pfn()         pte_pfn()
Get page table struct page pud_page()        pmd_page()        pte_page()
Get next entry address pud_addr_end()    pmd_addr_end()    -
Get fine-grained lock (split) -                  pmd_lockptr()     pte_lockptr()
Get fine-grained lock (shared) pud_lockptr()     pmd_lockptr()     pte_lockptr()
Acquire fine-graned lock pud_lock()        pmd_lock()        ⋆
In bad state? pud_bad()         pmd_bad()         -
Is empty? pud_none()        pmd_none()        pte_none()
Are the same? pud_same()        pmd_same()        pte_same()
From PFN/flags pfn_pud()         pfn_pmd()         pfn_pte()
From struct page/flags -                  mk_pmd()          mk_pte()
From entry/flags -                  pmd_modify()      pte_modify()
Set flags pud_set_flags()   pmd_set_flags()   pte_set_flags()
Clear flags pud_clear_flags() pmd_clear_flags() pte_clear_flags()
Set entry set_pud()         set_pmd()         set_pte()
Set entry with check set_pud_at()      set_pmd_at()      set_pte_at()
Clear pud_clear()       pmd_clear()       pte_clear()
Get or allocate next level pud_alloc()       pmd_alloc()       pte_alloc()
Get/allocate w/tracking pud_alloc_track() pmd_alloc_track() ⋆⋆
Allocate __pud_alloc()     __pmd_alloc()     __pte_alloc()
Free pud_free()        pmd_free()        pte_free()
Set from struct page pud_populate()    pmd_populate()    -
```

这些辅助函数通过内存管理器用于页表分配、初始化、修改、清理和释放等众多任务。

x86-64 页可以设置为三种不同的大小：4KiB、2MiB 和 1GiB。内核公开了将自然对齐的 4KiB 页映射更改为更大页大小映射的能力。这些映射随后被称为大页。这是为了缓存效率而进行的。

在撰写本文时，大多数 commercially available x86-64 硬件不支持五级页表。P4D 页表级别的概念仍然存在，只是它被“折叠”到上面的页表中并分配零大小，因此实际上被忽略，编译器会消除任何冗余代码。

此外，x86-64 以相当直接的方式实现大页，只需丢弃一个页表并设置适当的页标志。有两种可用大页大小：2 MiB 和 1 GiB。

### 我们首先通过图 3-1 来检查五级、4 KiB 页大小配置的布局。

![Vector illustrations or tables on PDF page 144](../images/page-0144-vector-snapshot.png)

<!-- page: 145 -->

```text
PGDIR_SHIFT    P4D_SHIFT     PUD_SHIFT     PMD_SHIFT    PAGE_SHIFT
Virtual address:  1111111  110101110
PGD
011100110
P4D
011000111
PUD
011110101
PMD
011011011
PTE
111011101111
offset
mm->pgd
PGD               P4D               PUD               PMD               PTE
Physical address:           000000000000 0000000000000000000010111000111010010010 111011101111
MAX_PHYSMEM_BITS
```

图 3-1：x86-64 五级页表布局，4 KiB 页

请注意，PGD 的地址是通过进程的 struct mm_struct 对象中的 pgd 字段确定的（我们将在第 4 章中详细研究此数据类型）。对于 x86-64，高位必须等于最高有效位才能有效（称为“规范形式”）。此外，物理内存中可用的最大 MAX_PHYSMEM_BITS 为 52 位，即 4 PiB 的内存。我们可以移除 PTE 页表级别以获得 2 MiB 大页大小，如图 3-2 所示。

![Vector illustrations or tables on PDF page 145](../images/page-0145-vector-snapshot.png)

<!-- page: 146 -->

```text
PGDIR_SHIFT    P4D_SHIFT     PUD_SHIFT     PMD_SHIFT
Virtual address:  1111111  110101110
PGD
011100110
P4D
011000111
PUD
011110101
PMD
011011011111011101111
offset
mm->pgd
PGD               P4D               PUD               PMD
Physical address:        000000000000 0000000000000000000010111000111 011011011111011101111
MAX_PHYSMEM_BITS
```

图 3-2：x86-64 五级页表布局，2 MiB 大页

如您所见，数据页偏移量简单地扩展以消耗下一个页表级别，并丢弃一个页表级别。我们可以再次这样做以获得五级 x86-64 1 GiB 大页表，如图 3-3 所示。

![Vector illustrations or tables on PDF page 146](../images/page-0146-vector-snapshot.png)

<!-- page: 147 -->

```text
PGDIR_SHIFT    P4D_SHIFT     PUD_SHIFT
Virtual address:  1111111  110101110
PGD
011100110
P4D
011000111
PUD
011110101011011011111011101111
offset
mm->pgd
PGD               P4D               PUD
Physical address:      000000000000 0000000000000000000010 011110101011011011111011101111
MAX_PHYSMEM_BITS
```

图 3-3：x86-64 五级页表布局，1 GiB 大页

### 同样，我们丢弃一个页表级别，并扩展数据页偏移量以适应差异。

四级页表配置非常相似，只是省略了 P4D 级别。图 3-4 显示了 4 KiB 页的情况。

![Vector illustrations or tables on PDF page 147](../images/page-0147-vector-snapshot.png)

<!-- page: 148 -->

```text
PGDIR_SHIFT    PUD_SHIFT     PMD_SHIFT    PAGE_SHIFT
Virtual address:  1111111111111111  110101110
PGD
011000111
PUD
011110101
PMD
011011011
PTE
111011101111
offset
mm->pgd
PGD               PUD               PMD               PTE
Physical address:         000000000000000000 0000000000000010111000111010010010 111011101111
MAX_PHYSMEM_BITS
```

图 3-4：x86-64 四级页表布局，4 KiB 页

我们丢弃了 P4D 页表级别，但也要注意 MAX_PHYSMEM_BITS 从 52 位变为 46 位，并且 PGDIR_SHIFT 降低到 39 位偏移量，以适应地址空间的减少。与之前一样，虚拟地址范围之外的所有高位必须设置为与虚拟地址的最高有效位相同的值，以使虚拟地址成为规范形式。

与五级页表一样，我们可以通过丢弃最低的页表级别来实现 2 MiB 和 1 GiB 大页表。图 3-5 显示了四级 2 MiB 大页的情况。

![Vector illustrations or tables on PDF page 148](../images/page-0148-vector-snapshot.png)

<!-- page: 149 -->

```text
PGDIR_SHIFT    PUD_SHIFT     PMD_SHIFT
Virtual address:  1111111111111111  110101110
PGD
011000111
PUD
011110101
PMD
011011011111011101111
offset
mm->pgd
PGD               PUD               PMD
Physical address:         000000000000000000 0000000000000010111000111011011011111011101111
MAX_PHYSMEM_BITS
```

图 3-5：x86-64 四级页表布局，2 MiB 大页

最后，与五级情况类似，我们也可以通过丢弃 PMD 级别来获得 2 GiB 大页，如图 3-6 所示。

![Vector illustrations or tables on PDF page 149](../images/page-0149-vector-snapshot.png)

<!-- page: 150 -->

```text
PGDIR_SHIFT    PUD_SHIFT
Virtual address:  1111111111111111  110101110
PGD
011000111
PUD
011110101011011011111011101111
offset
mm->pgd
PGD               PUD
Physical address:        000000000000000000 0000000000000010 011110101011011011111011101111
MAX_PHYSMEM_BITS
```

图 3-6：x86-64 四级页表布局，1 GiB 大页

### 3.1.2 页表标志

由于页表必须对齐到页大小，这使得页表项（page table entry）的低位保持清除状态（在 x86-64 且页大小为 4 KiB 的情况下为低 12 位），并且由于物理页地址大小有限（五级为 57 位，四级为 48 位），我们在项的高位有额外的冗余。因此，我们（以及硬件）可以在查找物理地址时屏蔽这些位，并将它们释放出来以存储描述映射属性的页表标志（例如，只读/读写、可执行、内核/用户等）。

页表标志由 pgprot_t 类型表示，该类型与前面描述的页表项类型类似，是一个封装了 pgprotval_t（一个无符号 64 位整数的 typedef）的 C 结构体。原始值通过 __pgprot() 或 __pg() 转换为此类型，并通过 pgprot_val() 提取原始值。

页标志因架构而异。如前所述，我们将重点关注 x86-64，但所有架构的概念都相似，因此将这些概念适配到您正在使用的任何架构都不是主要任务。

![Vector illustrations or tables on PDF page 150](../images/page-0150-vector-snapshot.png)

<!-- page: 151 -->

### 图 3-7 展示了如何从页表项中提取页表标志。

```text
101100  001001000001010110110101101100001001000001010  1101101011010
_PAGE_PRESENT
_PAGE_RW
_PAGE_USER
_PAGE_PWT
_PAGE_PCD
_PAGE_ACCESSED
_PAGE_DIRTY
_PAGE_PSE
_PAGE_PAT
_PAGE_GLOBAL
_PAGE_SOFTW1
_PAGE_SOFTW2
_PAGE_SOFTW3
_PAGE_PAT_LARGE
_PAGE_SOFTW4
_PAGE_PKEY_BIT0
_PAGE_PKEY_BIT1
_PAGE_PKEY_BIT2
_PAGE_PKEY_BIT3
_PAGE_NX
```

图 3-7：x86-64 页表标志

### 表 3-4 展示了这些标志分别对应哪些页表。

表 3-4：x86-64 页表标志

标志 位 描述 PGD P4D PUD PMD PTE

- _PAGE_PRESENT 0 该页是否已映射？

- _PAGE_RW 1 若设置，则页可写

- _PAGE_USER 2 非特权用户页

- _PAGE_PWT 3 写通缓存

- _PAGE_PCD 4 禁用缓存

- _PAGE_ACCESSED 5 该页是否已被访问？

- _PAGE_DIRTY 6 该页是否已被写入？ 1GiB 2 MiB

_PAGE_PSE 7 这是否为大页？ 1GiB 2MiB

- _PAGE_PAT 7 应用页属性表 × ×

- _PAGE_GLOBAL 8 映射在上下文切换后保留 1GiB 2MiB

- _PAGE_SOFTW1 9 软件定义

- _PAGE_SOFTW2 10 软件定义

- _PAGE_SOFTW3 11 软件定义

_PAGE_PAT_LARGE 12 大页的 PAT 标志 1GiB 2MiB

- _PAGE_SOFTW4 58 软件定义

- _PAGE_PKEY_BIT0 59 保护密钥 1GiB 2MiB

- _PAGE_PKEY_BIT1 60 保护密钥 1GiB 2MiB

- _PAGE_PKEY_BIT2 61 保护密钥 1GiB 2MiB

- _PAGE_PKEY_BIT3 62 保护密钥 1GiB 2MiB

- _PAGE_NX 63 不可执行

![Vector illustrations or tables on PDF page 151](../images/page-0151-vector-snapshot.png)

<!-- page: 152 -->

请注意，尽管硬件可能支持这些标志（在此情况下为 x86-64），但内核可能不会在每个页表层级显式暴露或使用这些标志。

此外，一些标志位被重载用于特定目的（主要是软件定义标志），如表 3-5 所示。

表 3-5：x86-64 重载页表标志

标志重载位描述

```text
_PAGE_PROTNONE   _PAGE_GLOBAL 8  PROT_NONE mapped page
_PAGE_SPECIAL    _PAGE_SOFTW1 9   Has no struct page
_PAGE_CPA_TEST   _PAGE_SOFTW1 9   PAT test flag
_PAGE_UFFD_WP    _PAGE_SOFTW2 10 userfaultfd managed page
_PAGE_SOFT_DIRTY _PAGE_SOFTW3 11 Software-defined dirty flag
_PAGE_DEVMAP     _PAGE_SOFTW4 58 ZONE_DEVICE page
```

以下列表描述了每个标志：

_PAGE_PRESENT 表示该页表项所指向的页 directory/data 实际驻留在内存中。如果未设置此标志，则任何尝试访问由该表项描述的地址处的内存都会触发缺页异常。该标志由 pte_present()（如果设置了 _PAGE_PROTNONE，也会返回 true，详见本列表后文的说明）、pmd_present()（如果设置了 _PAGE_PROTNONE 或 _PAGE_PSE，也会返回 true——后者是为了避免一种边缘情况的竞态条件）、pud_present()、p4d_present() 以及 pgd_present() 检查。

_PAGE_RW 表示该页既可写也可读。如果

```text
flag is clear, attempts to write to the page will fault.
Checked by pte_write(), pmd_write(), and pud_write(). Set by pte_mkwrite(),
pmd_mkwrite(), and pud_mkwrite(). Cleared by pte_wrprotect(),
pmd_wrprotect(), and pud_wrprotect().
```

_PAGE_USER 如果已设置，表示当 CPU 处于环 3 特权级（即用户模式）时，可以访问此内存。如果此标志被清除，并且尝试从用户模式访问该内存，则会引发异常。x86-64 没有直接检查此标志的辅助方法，但除了检查 _PAGE_PRESENT 以及（如果适用）_PAGE_RW 之外，pte_access_permitted()、pmd_access_permitted() 和 pud_access_permitted() 也会检查此标志。

_PAGE_PWT 表示内存访问应采用写通方式，即写入操作不应被缓存，而应立即回写到物理总线。通常用于内存映射设备，因为此类设备的写入操作不允许被缓存。

_PAGE_PCD 表示在从此页读取数据时应禁用缓存。同样，这通常用于内存映射设备，例如必须无延迟读取的寄存器。当完全不允许任何缓存时，可与 __PAGE_PWT 组合使用。

_PAGE_ACCESSED 是一个“粘性”标志，当页被读取时由硬件设置但从不清除（这正是其“粘性”的由来）。内核可以将其清除，

![Vector illustrations or tables on PDF page 152](../images/page-0152-vector-snapshot.png)

<!-- page: 153 -->

这意味着它可以用来判断一个页是否处于活跃使用状态（一个重要的技巧！）。该标志通过 pte_young()、pmd_young() 和 pud_young() 进行检查。由 pte_mkyoung()、pmd_mkyoung() 和 pud_mkyoung() 设置。由 pte_mkold()、pmd_mkold() 和 pud_mkold() 清除。“年轻”和“年老”指的是映射的年龄，即较新的“年轻”页更有可能被定期访问，而较老的页则不然。有关此标志用法的更多细节，请参阅内存回收章节。

_PAGE_DIRTY 另一个“粘性”标志，当页被写入时由硬件设置但从不清除。同样，内核可以清除该标志，这可用于确定何时将内存映射页刷新到磁盘。由 pte_dirty()、pmd_dirty() 和 pud_dirty() 检查。由 pte_mkdirty()、pmd_mkdirty() 和 pud_mkdirty() 设置（注意，这些函数还会设置后文描述的 _PAGE_SOFT_DIRTY 标志）。由 pte_mkclean()、pmd_mkclean() 和 pud_mkclean() 清除。

_PAGE_PSE 用于判断 PMD 是指向 2MiB 数据大页而非 PTE，还是 PUD 指向 1GiB 数据大页而非 PMD。如果设置了该标志，硬件将停止在此层级解码页表，并使用该表项中包含的、具有适当对齐方式的数据页来确定最终的数据页。该标志由 pte_huge()、pmd_large() 和 pud_large() 检查，由 pte_mkhuge()、pmd_mkhuge() 和 pud_mkhuge() 设置，并由 pte_clrhuge() 清除。请注意，此处引用 PTE 的函数将使用强制转换的 PMD/PUD 表项，因为 PTE 表项不能被标记为大页。

_PAGE_PAT/_PAGE_PAT_LARGE 表示该页关联有页属性表（PAT）（_PAGE_PAT_LARGE 变体用于大页大小）。本书不讨论此主题。

_PAGE_GLOBAL 如果已设置，则上下文切换不会导致该地址的

快表（Translation Lookaside Buffer，TLB，一种缓存虚拟地址到物理地址映射的机制，后文将详细讨论）被清除。对于无论当前运行哪个进程都应保持映射的内核映射，此操作非常有用。然而，鉴于对 meltdown/spectre 漏洞的担忧，需要谨慎处理。由 pte_global() 检查，由 pte_mkglobal() 设置，并由 pte_clrglobal() 清除。

_PAGE_SOFTW[1-4] 这些标志位是纯软件标志，并被复用为下文所述的多种其他标志。

_PAGE_PKEY_BIT[0-3] 这些标志实现了 Intel 内存保护键，该主题超出了本书的范围。

_PAGE_NX 如果已设置，则无法在此页中执行代码。这是一个至关重要的安全工具，因为它可以防止利用代码在用于存储数据的内存区域（例如栈或堆分配）中执行任意代码。此标志仅应针对显式代码映射进行清除（并且这些页应被标记为只读）。由 pte_exec() 检查，并由 pte_mkexec() 设置。

<!-- page: 154 -->

```text
_PAGE_PROTNONE Overloads _PAGE_GLOBAL, and is only set if _PAGE_PRESENT is not
```

set。表示该页已建立映射，但一旦访问就始终会触发缺页异常。这对于放置在存在缓冲区溢出风险的内存区域之后的保护页非常有用，当发生溢出时，期望能够引发段错误。由 mmap() 作为 PROT_NONE 参数设置。由 pte_protnone() 和 pmd_protnone() 检查。两者均断言 _PAGE_PRESENT 标志未设置。pte_present() 和 pmd_present() 断言 _PAGE_PRESENT 或 _PAGE_PROTNONE 标志之一已设置。请注意，通过 pte_modify() 或 pmd_modify() 修改时，条目中编码的物理地址在每次设置或清除 _PAGE_PROTNONE 时都会取反。这是为了防止对预期不应被读取的内存进行不必要的推测性读取。

_PAGE_SPECIAL 重载 _PAGE_SOFTW1。这表明该映射不应与 struct page 关联；要么它是设备内存，要么该映射不打算与物理页跟踪机制交互。由 pte_special() 检查，并由 pte_mkspecial() 设置。

_PAGE_CPA_TEST 重载 _PAGE_SOFTW1。这是 PAT 用于自检的标志，不在本书讨论范围内。

_PAGE_UFFD_WP 重载 _PAGE_SOFTW2。用于指示由 userfaultfd 管理的页，不在本书讨论范围内。

_PAGE_SOFT_DIRTY 重载 _PAGE_SOFTW3。软脏 PTE 是脏页跟踪的一个附加层，用户态可以利用它来跟踪自任意时间点以来被进程写入过的页。用户可以通过向 /proc/$pid/clear_refs 写入来清除进程所用所有页的这些标志，然后使用 /proc/$pid/pagemap. 读回页表标志。清除逻辑由 clear_soft_dirty() 执行。由 pte_soft_dirty()、pmd_soft_dirty() 和 pud_soft_dirty() 检查。由 pte_mksoft_dirty()、pmd_mksoft_dirty() 和 pud_mksoft_dirty() 设置。由 pte_clear_soft_dirty()、pmd_clear_soft_dirty() 和 pud_clear_soft_dirty() 清除。

```text
_PAGE_DEVMAP Overloads _PAGE_SOFTW4 – Used to indicate a ZONE_DEVICE page,
```

不在本书讨论范围内。

### 3.1.3 页标志组合

为特定目的定义了一些有用的页表标志组合，例如为用户页和内核页设置标志（不包括不在讨论范围内的加密内存标志），如表 3-6 所示。

<!-- page: 155 -->

表 3-6：x86-64 页标志组合

```text
Flag                     __PP __RW _USR ___A __NX ___D _PSE ___G __WP __NC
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

图例：

__PP 是 _PAGE_PRESENT 的缩写。

__RW 是 _PAGE_RW 的缩写。

_USR 是 _PAGE_USER 的缩写。

```text
___A is an abbreviation of _PAGE_ACCESSED.
```

__NX 是 _PAGE_NX 的缩写。

___D 是 _PAGE_DIRTY 的缩写。

_PSE 是 _PAGE_PSE 的缩写。

___G 是 _PAGE_GLOBAL 的缩写。

![Vector illustrations or tables on PDF page 155](../images/page-0155-vector-snapshot.png)

<!-- page: 156 -->

__WP 是 __PAGE_PWT 的缩写。

```text
__NC is an abbreviation of __PAGE_PWT and __PAGE_PCD.
```

⋆– 仅当硬件具备针对 meltdown 漏洞的缓解措施时，才会设置 _PAGE_GLOBAL。否则，将启用页表隔离（PTI）（X86_FEATURE_PTI），并且不会设置此标志。该标志在启动时由 probe_page_size_mask() 设置。请注意，虽然这是一个 CPU 特性标志，但它仅由软件实现，并不反映硬件缓解措施。

内核页映射将根据需求使用 PAGE_KERNEL_* 标志变体之一。页表使用 _PAGE_TABLE 映射用户页表，使用 _KERNPG_TABLE 映射内核页表。

用户态页标志由 VM_ 标志（VM_SHRED、VM_READ、VM_WRITE 和 VM_EXEC）决定，并在 vm_get_page_prot() 中进行映射，如表 3-7 所示。

表 3-7：x86-64 VM 标志到页标志的映射

```text
VM_SHARED        VM_READ          VM_WRITE         VM_EXEC          Flag
PAGE_NONE
•                                                            PAGE_NONE
•                                             PAGE_READONLY
•                             PAGE_COPY
•             •                           PAGE_COPY
•              PAGE_READONLY_EXEC
•                           •             PAGE_READONLY_EXEC
•             •             PAGE_COPY_EXEC
•             •             •             PAGE_COPY_EXEC
•                                                            PAGE_NONE
•             •                                         PAGE_READONLY
•                           •                           PAGE_SHARED
•             •             •                           PAGE_SHARED
•                                         •             PAGE_READONLY_EXEC
•             •                           •             PAGE_READONLY_EXEC
•                           •             •             PAGE_SHARED_EXEC
•             •             •             •             PAGE_SHARED_EXEC
```

第 4 章“进程内存”将详细介绍如何确定这些 VM_ 标志。

### 3.1.4 页表遍历

我们将在第 6 章“缺页异常”中详细介绍页表项的管理方式。然而，为了大致了解如何手动遍历页表，请考虑清单 3-3 中所示的 follow_pte() 函数。

```text
5269 int follow_pte(struct mm_struct *mm, unsigned long address,
5270                 pte_t **ptepp, spinlock_t **ptlp)
5271 {
5272          pgd_t *pgd;
5273          p4d_t *p4d;
```

![Vector illustrations or tables on PDF page 156](../images/page-0156-vector-snapshot.png)

<!-- page: 157 -->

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

该函数使用地址来确定每个页表项的索引，使用 pgd_offset() 确定 PGD 项，使用 p4d_offset() 确定 P4D 项，使用 pud_offset() 确定 PUD 项，使用 pmd_offset() 确定 PMD 项，并使用 pte_offset_map_lock() 获取 PTE 项，同时获取细粒度的 PTE 自旋锁。

### 通过 pXX_offset() 检查每个检索到的项以确保其不为空，并通过 pXX_bad() 检查其是否处于有效状态。

### 3.1.5 页表加锁

当修改页表项时，必须获取锁。存在一个每进程的自旋锁 struct mm_struct->page_table_lock，它用于除 PMD 和 PTE 之外的所有页级别。

<!-- page: 158 -->

例如，__p4d_alloc() 分配一个 P4D 页并将其安装到 PGD 项中，在此过程中获取 page_table_lock；__pud_alloc() 和 __pmd_alloc() 执行类似操作，分别将一个 PUD 安装到 P4D 项中，以及将一个 PMD 安装到 PUD 项中。然而，__pte_alloc() 的做法不同，它调用 pmd_install()，后者获取 pmd_lock()，这可能是细粒度的。最后，当为了修改目的而获取 PTE 项时，pte_offset_map_lock() 调用 pte_lockptr() 以获取可能是细粒度的 PTE 锁。

为什么是“可能”的细粒度锁？这是因为内核根据 USE_SPLIT_PTE_PTLOCKS 定义来决定是否为 PTE 使用细粒度自旋锁，并根据 USE_SPLIT_PMD_PTLOCKS 来决定是否为 PMD 使用细粒度自旋锁。细粒度锁存储在 struct page->ptl 字段中（有关 struct page 布局的更多信息，请参阅前一章），它们要么是通过 ptlock_ptr() 指向动态分配的自旋锁的指针，要么是通过同名函数 ptlock_ptr() 获取的内联自旋锁。这由 ALLOC_SPLIT_PTLOCKS 决定。让我们在清单 3-4 中检查这些定义。

```text
22  #define USE_SPLIT_PTE_PTLOCKS   (NR_CPUS >= CONFIG_SPLIT_PTLOCK_CPUS)
23  #define USE_SPLIT_PMD_PTLOCKS   (USE_SPLIT_PTE_PTLOCKS && \
24                  IS_ENABLED(CONFIG_ARCH_ENABLE_SPLIT_PMD_PTLOCK))
25  #define ALLOC_SPLIT_PTLOCKS     (SPINLOCK_SIZE > BITS_PER_LONG/8)
Listing 3-4: include/linux/mm_types_task.h: Page table locking defines
```

这种拆分基于一种启发式规则：如果系统拥有足够的 CPU，使得潜在的竞争足以让在 PTE（以及可能的 PMD）级别获取细粒度锁的好处超过获取/释放更多锁的成本，则启用细粒度锁。启用此机制的核心数量以及是否对 PMD 执行相同操作是可配置的。

我们是否分配这些细粒度锁，完全取决于我们能否将自旋锁放入 struct page->ptl 占据的单个 long 中，这由 ALLOC_SPLIT_PTLOCKS 决定。

有关 page_table_lock 使用细节的讨论，请参阅第 4 章“进程内存”。

## 3.2 地址空间

虚拟地址空间描述了系统中可能使用的所有虚拟地址。由于虚拟内存本质上是任意的，虚拟地址空间的布局完全由内核决定（用户态进程允许使用哪些虚拟地址也是如此）。

我们必须为内核保留一部分地址空间。鉴于 64 位地址空间的巨大规模，我们简单地将地址空间一分为二，低地址分配给用户空间，高地址分配给内核。

如前所述，x86-64 必须将所有不可用的虚拟地址位设置为最高有效位，才能处于规范形式（canonical form）。因此，如果最高位是 0，则所有剩余的高位也都是 0；如果最高位是 1，则所有剩余的高位也都是 1。因此，用户态地址总是

<!-- page: 159 -->

具有清除的最高位，而内核地址具有设置的最高位，这使得区分两者变得容易。

请注意，这种规范形式限制了我们可以使用的地址范围。对于 4 级页表，这将限制我们使用虚拟地址的最低 48 位（覆盖 256TiB），其中 128TiB 分配给内核；对于 5 级页表，则是最低 57 位（覆盖 128PiB），其中 64PiB 分配给内核。

我们保留内核虚拟地址空间的一部分用于直接映射，其中包含所有非设备物理地址映射到虚拟地址，以便内核能够快速且方便地访问物理内存（关于此主题的更多内容见下一节）。

为了使其适合内核虚拟地址空间，直接映射不能跨越所有可能的物理内存的全部（否则仅直接映射就会占用所有虚拟地址空间），也不能占用一半（因为这会占用所有内核映射）。因此，它可以占用的最大合理空间是可用地址空间的四分之一，这也是预留的量。

因此，这也限制了最大物理内存，其上限为 MAX_PHYSMEM_BITS。对于 4 级页表，有 48 位物理内存可用；如果我们取其中的四分之一，则剩下 46 位（64TiB）。对于 5 级页表，我们受硬件限制，因此虽然我们为直接映射预留了 57 位中的 55 位（32PiB），但实际上目前限制为使用 52 位（4PiB）的物理地址空间。用户态地址空间始终限制在可用地址空间的前半部分，并完全专用于当前用户态进程。然而，内核空间（在可用地址空间的后半部分）具有特定的映射区域。内核地址空间布局随机化（KASLR）是一种安全缓解机制（其细节超出了本书的范围），会导致这些区域的偏移，但子划分保持不变。

N O T E 内核地址空间布局随机化（KASLR）是一种技术，通过偏移内核内存区域来防止攻击者可靠地针对特定内存进行利用。

确切地址取决于硬件是否支持 4 级或 5 级页表。让我们首先在图 3-8 中检查 5 级情况。

![Vector illustrations or tables on PDF page 159](../images/page-0159-vector-snapshot.png)

<!-- page: 160 -->

```text
0xffffffffffffffff
```

### （空洞）

```text
0xffffffffffe00000
8MiB    vsyscalls
0xffffffffff600000
```

### 模块映射空间 1GiB，若启用 KASLR 则为 1.5GiB

```text
0xffffffffc0000000 = MODULES_VADDR
```

### 内核文本映射 1GiB，若启用 KASLR 则为 512MiB

```text
0xffffffff80000000 = __START_KERNEL_map
```

### （空洞）

```text
0xffffffff00000000 = EFI_VA_START
```

### EFI 区域映射空间 64GiB

```text
0xffffffef00000000 = EFI_VA_END
```

### （空洞）

```text
0xffffff8000000000
```

### %esp 修复栈 0.5TiB

```text
0xffffff0000000000 = ESPFIX_BASE_ADDR
```

### （空洞）

```text
0xfffffe8000000000
0.5TiB    cpu_entry_area mapping
0xfffffe0000000000
```

### （空洞）

```text
0xfffffc0000000000
```

### KASAN 影子内存 8PiB

```text
0xffdf000000000000
```

### （空洞）

```text
0xffd6000000000000
```

### 虚拟内存映射 0.5PiB

```text
0xffd4000000000000 = VMEMMAP_START
```

### （空洞）

```text
0xffd2000000000000 = VMALLOC_END + 1
```

### vmalloc/ioremap 空间 12.5PiB

```text
0xffa0000000000000 = VMALLOC_START
```

### （空洞）

```text
0xff91000000000000
```

### 直接映射 32PiB

```text
0xff11000000000000 = PAGE_OFFSET
```

### 用于 PTI 的 LDT 重映射 0.25PiB

```text
0xff10000000000000
```

### Hypervisor 保留空间 4PiB

### 虚拟

```text
0xff00000000000000
```

### 地址

## 图 3-8：x86-64 5 级内核虚拟地址布局

# 接下来，我们考察 4 级的情况，其结构类似，但限制在 48 位，如图 3-9 所示。

![Vector illustrations or tables on PDF page 160](../images/page-0160-vector-snapshot.png)

<!-- page: 161 -->

```text
0xffffffffffffffff
```

### （空洞）

```text
0xffffffffffe00000
8MiB    vsyscalls
0xffffffffff600000
```

### 模块映射空间 1GiB，若启用 KASLR 则为 1.5GiB

```text
0xffffffffc0000000 = MODULES_VADDR
```

### 内核文本映射 1GiB，若启用 KASLR 则为 512MiB

```text
0xffffffff80000000 = __START_KERNEL_map
```

### （空洞）

```text
0xffffffff00000000 = EFI_VA_START
```

### EFI 区域映射空间 64GiB

```text
0xffffffef00000000 = EFI_VA_END
```

### （空洞）

```text
0xffffff8000000000
```

### %esp 修复栈 0.5TiB

```text
0xffffff0000000000 = ESPFIX_BASE_ADDR
```

### （空洞）

```text
0xfffffe8000000000
0.5TiB    cpu_entry_area mapping
0xfffffe0000000000
```

### （空洞）

```text
0xfffffc0000000000
```

### KASAN 影子内存 16TiB

```text
0xffffec0000000000
```

### （空洞）

```text
0xffffeb0000000000
```

### 虚拟内存映射 1TiB

```text
0xffffea0000000000 = VMEMMAP_START
```

### （空洞）

```text
0xffffe90000000000 = VMALLOC_END + 1
```

### vmalloc/ioremap 空间 32TiB

```text
0xffffc90000000000 = VMALLOC_START
```

### （空洞）

```text
0xffffc88000000000
```

### 直接映射 64TiB

```text
0xffff888000000000 = PAGE_OFFSET
```

### 用于 PTI 的 LDT 重映射 0.5TiB

```text
0xffff880000000000
```

### Hypervisor 保留空间 8TiB

### 虚拟

```text
0xffff800000000000
```

### 地址

## 图 3-9：x86-64 4 级内核虚拟地址布局

![Vector illustrations or tables on PDF page 161](../images/page-0161-vector-snapshot.png)

<!-- page: 162 -->

## 3.3 直接映射

在限制最大物理内存的同时，又拥有真正庞大的 64 位地址空间，这使得内核能够简单地将所有可访问的物理内存映射到内核地址空间中，内核正是通过所谓的直接映射来实现这一点的。

这非常方便，因为它使得虚拟地址与物理地址之间的转换极其简单，并且对于绝大多数内核内存任务而言，无需再操作页表映射。

我们将研究直接映射，以及在内核初始化的早期阶段如何引导建立直接映射。我们之所以如此详细地研究这一点，不仅因为理解其建立过程既有趣又重要，还因为它能让我们深入了解虚拟内存与物理内存之间的交互，以及二者在特定细节上如何相互映射。

直接映射位于 PAGE_OFFSET，在 x86-64 上映射到 __PAGE_OFFSET。当设置 CONFIG_DYNAMIC_MEMORY_LAYOUT 时，它映射到一个外部定义的变量 page_offset_base，该值可能根据 KASLR 而变化。

地址通过 __va()（宏版本）或 phys_to_virt()（一个等效的内联函数，它只是调用 __va()）从物理地址转换为虚拟地址。地址的反向转换通过 __pa() 或 virt_to_phys() 完成，如清单 3-5 所示。

```text
42  #define __pa(x)         __phys_addr((unsigned long)(x))
...
59  #define __va(x)                 ((void *)((unsigned long)(x)+PAGE_OFFSET))
Listing 3-5: arch/x86/include/asm/page.h: __pa() and __va()
```

由于直接映射的存在，从物理地址到虚拟地址的转换极其简单——只需加上 PAGE_OFFSET 的偏移量，即可得到结果。

然而，从虚拟地址到物理地址的转换更为复杂。该函数允许将内核地址转换为物理地址，这些内核地址可能来自直接映射的虚拟地址范围，也可能来自内核文本映射（即内核 ELF 映像加载的位置），因此必须区分这两种情况。

该逻辑在 __phys_addr_nodebug() 中应用，其首先从地址中减去 __START_KERNEL_map。这是内核虚拟地址空间的起始位置，其中包含内核文本映射（未考虑 KASLR），如清单 3-6 所示。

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

```text
Listing 3-6: arch/x86/include/asm/page_64.h: __phys_addr_nodebug()
```

由于内核将文本映射放置在比直接映射更高的地址处，这意味着 y 要么为负值（表示该位置不在内核文本映射范围内），要么为正值且等于相对于 __START_KERNEL_map 的偏移量。然后，我们利用该值来确定其在两个区域之一的偏移量。如果该区域是内核文本映射，则需加上 phys_base 中设置的任何 KASLR 调整值。

### 3.3.1 引导初始化

在 x86-64 内存初始化的早期阶段，我们面临一种类似“先有鸡还是先有蛋”的局面。为了访问页表，我们需要使用直接映射来查找物理地址。然而，要做到这一点，我们需要页表已经被映射。

为了解决这个问题，内核在内核 ELF 映像本身中保留了一小块内存区域：early_pgt_alloc。这是一个缓冲区，内核将用于直接映射的第一个分配的页表放置在其中。PGD 已经作为 init_mm 的一部分指定为 swapper_pg_dir（它反过来指向 init_top_pgt），因此我们只需要生成位于其下方的页表。

该空间必须足以处理大页不可用的最坏情况，在这种情况下，对于每个对齐的 2MiB 物理内存，需要为 P4D、PUD、PMD 和 PTE 目录中的每一个分配一个 4KiB 的页。

early_pgt_alloc 在 brk 部分中保留了早期内核 ELF 映像的一部分，但为了访问它，必须通过 extend_brk() 进行请求。这是由 early_alloc_pgt_buf() 完成的，该函数设置了包含这些早期页表的 pgt_buf，其中 pgt_buf_start 设置为缓冲区的起始位置，pgt_buf_end 设置为缓冲区已使用部分的当前独占结束位置，pgt_buf_top 指定容量，如清单 3-7 所示。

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

在 x86-64 上，出于架构特定的原因，我们在做任何其他事情之前绝对必须能够访问“ISA”内存范围（即物理内存的前一兆字节），因此

<!-- page: 164 -->

这个保留空间必须具有足够的空间来容纳映射此范围的页表，以及足够的空间来容纳映射未来页表分配位置的页表。

### 3.3.2 直接映射初始化

页表的数量由 INIT_PGD_PAGE_TABLES 决定：4 级页表为 3，5 级页表为 4。然后，需要保留的实际页数会加倍，并设置为 INIT_PGD_PAGE_COUNT，以覆盖 ISA 区域和页表区域。但是，如果应用了 KASLR（意味着虚拟内存中的直接映射位置被随机偏移量所偏移），我们必须考虑一种更坏的情况，即偏移量导致这些映射跨越 PGD 项边界，这意味着我们需要分配两倍的页数。在这种情况下，INIT_PGD_PAGE_COUNT 等于 PGD 下方页表层数的四倍，而不是两倍。

直接映射在启动期间由 init_mem_mapping() 设置，与其他初始化任务一起进行。该函数使用早期启动内存分配器 memblocks 抽象来确定需要映射的物理内存（省略了 32 位情况以及一些与讨论无关的代码），如清单 3-8 所示。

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

pti_check_boottime_disable()、setup_pcid() 和 init_trampoline() 函数都用于缓解 meltdown 漏洞，超出了本次讨论的范围。

然而，probe_page_size_mask() 是相关的。它通过掩码确定可以使用哪些页标志，以及是否启用了 2MiB 和 1GiB 大页。让我们在清单 3-9 中检查这一点，去掉无关的页标志掩码代码。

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

```text
Listing 3-9: arch/x86/mm/init.c: Simplified probe_page_size_mask()
```

首先，我们通过检查指示此功能的 CPU 标志（X86_FEATURE_PSE）以及指示是否设置了 CONFIG_DEBUG_PAGEALLOC 且此调试模式是否针对早期内存初始化启用的 debug_pagealloc_enabled() 函数，来确定 2MiB 页是否可用。由于任何稍微现代一点的 x86-64 CPU 都会支持 2MiB 大页，因此调试标志实际上是决定这些大页是否可用的决定性因素。

接下来，如果 2MiB 页可用（这也是 1GiB 大页可用的前提条件）并且设置了 X86_FEATURE_GBPAGES（即 CPU 支持 1GiB 大页——同样，任何现代 x86-64 CPU 都支持），则我们启用此页大小。

请注意，该函数设置了全局变量 direct_gbpages 和 page_size_mask，它们在早期直接映射逻辑的其余部分中使用。

我们稍后会看到这些页是从哪里分配的。与此同时，让我们来看看映射是如何执行的。我们有两个选择：

1. 使用 memory_map_bottom_up() 自底向上分配，从由全局变量 _end 确定的内核映像映射的末尾，到由全局变量 max_pfn 确定的可用物理内存的末尾，然后从 ISA 映射的末尾 ISA_END_ADDRESS 到内核映射的末尾。

2. 使用 memory_map_top_down() 自顶向下分配，从可用物理内存的末尾到 ISA 映射的末尾。

**注意** max_pfn 全局变量明确指示了可用物理内存的结束位置，并设置了直接映射的上限。这在启动过程的早期阶段就已确定。

选择使用哪种方法取决于我们希望页表被分配在哪里。如果我们自底向上分配，它们最终会紧接在内核映像之后。如果自顶向下分配（这是默认方式），则它们会被分配在内存中尽可能高的位置。我们采用哪种方式由 memblock_bottom_up() 决定。

**注意** 一个需要自底向上分配的情况示例是：启用了内存热插拔（memory hotplug），并且设置了 movable_node 内核命令行参数。这将标记热插拔内存完全位于 ZONE_MOVABLE 中。因此，为了避免不可移动的页表分配被放置在热插拔内存中（这些内存在物理上位于内核映像之上），我们更倾向于将页表分配在尽可能低的位置。请注意，内核映像加载的位置是物理内存广泛可用且无重叠的最低点之上。

让我们考察一下清单 3-10 中由 memory_map_bottom_up() 执行的自底向上方法。

<!-- page: 167 -->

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

我们从 map_start 初始化直接映射，直到排他边界 map_end。我们每次最多分配 step_size 大小的内存。如果我们的起始点没有对齐到 step_size，那么我们首先分配一个块直到下一个对齐到该步长的物理地址，然后分配 step_size 大小的块，直到距离映射结束处一个步长为止（注意步长可以随时间增加！）。

我们从等于 PMD_SIZE 的步长开始，即 2MiB。正如注释所建议的那样，这是为了确保之前描述的 pgt_buf 有足够的空间用于页表分配。因为在最坏情况下，在空间耗尽之前，我们只能映射一个 PTE 目录大小的对齐映射，并且注意到我们分配直到下一个对齐到步长的地址，那么这应该是 2MiB（一个 PTE 目录可以映射的地址空间量，包含 512 个 4KiB 条目）。

你可以在循环开始时看到这一逻辑，每个内存块由 init_range_memory_mapping() 分配，下一个步长由 get_new_step_size() 确定。我们稍后会讨论实际的分配。

<!-- page: 168 -->

### 接下来，让我们考察一下清单 3-11 中 get_new_step_size() 如何确定下一个步长。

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

正如注释所建议的那样，在最坏情况下，如果没有大页支持且我们跨越页边界来分配 1GiB 的地址空间，我们需要分配 512 个 PTE 页或 2MiB，此外每个更高级别的页表还需要 4KiB。对于 5 级页表，该注释是不正确的，因为在这种情况下，跨越 512 GiB 边界需要新的 P4D、PUD 和 PMD，这相当于额外的 12KiB 空间。

无论如何，解决方案是简单地除以 2，所需空间为此最坏情况的一半，并确保我们有足够的直接映射来容纳它。

### 我们考察 Listing 3-12 中由 memory_map_top_down() 执行的相反方向。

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

这比 memory_map_bottom_up() 复杂得多，尽管它大体上遵循相同的方法，只是反向操作。

首先，该函数做了一件相当不寻常的事情——它从 memblock（一种早期内存分配器，不在本书讨论范围内）中分配物理内存，调用 memblock_phys_alloc_range() 以 PMD_SIZE 大小和对齐

<!-- page: 170 -->

ment，获取已分配的物理地址，并立即通过 memblock_phys_free() 将其释放。

这样做并非为了实际分配内存，而是为了获取最后一个具有 PMD_SIZE（2MiB）大小和对齐的物理连续块。这里需要注意的一个重要事项是，与直接映射分配类似，除非 memblock_bottom_up() 返回 true，否则它将自顶向下分配；但如果它返回 true，我们将自底向上分配，因此我们可以安全地假设这就是我们将得到的结果。

正如注释所建议的那样，我们这样做是因为物理内存的高端可能存在许多保留内存块。如果情况如此，我们可能会尝试分配一块内存，但只能分配其中的一小部分，从而耗尽 pgt_buf，而没有足够的空间来存储更多的页表。通过为页表预留一个对齐的 2MiB 空间，我们应该拥有足够的空间。

从这里开始，事情的处理方式与 memory_map_bottom_up() 相同，只是顺序相反，并额外增加了一步，即调用 init_range_memory_mapping() 来映射之前被跳过的、位于 memblock 分配范围之外的所有内存。

既然我们已经查看了如何确定要分配的内存范围及其顺序，以及直接内存映射是如何引导的，我们需要查看映射实际是如何执行的。这是通过 init_range_memory_mapping() 完成的，它进而调用 init_memory_mapping()。

```text
Let’s examine init_range_memory_mapping() in Listing 3-13.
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

这是将 r_start 到 r_end（不包含 r_end）范围内的内存进行映射的核心方法。这里的要点在于，通过使用 for_each_mem_pfn_range()，该函数仅检查在指定范围内物理上可用的内存，从而排除了内存空洞。

每个块的起始和结束范围通过 clamp_val() 被限制在输入范围内，即保持在 r_start 和 r_end 之间。由于这种限制是针对包含边界的范围进行的，并且限制操作可能导致起始值超过结束值，因此紧接着会检查该范围是否仍然有效。

全局变量 can_use_brk_pgt 根据该空间是否已耗尽进行设置，随后调用核心内存映射函数 init_memory_mapping() 来执行实际的映射，如清单 3-14 所示。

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

```text
535                                                          prot);
536
537          add_pfn_range_mapped(start >> PAGE_SHIFT, ret >> PAGE_SHIFT);
538
539          return ret >> PAGE_SHIFT;
540  }
Listing 3-14: arch/x86/mm/init.c: init_memory_mapping()
```

这是执行映射的基本函数。请注意，init_mem_mapping() 首先直接为 ISA 内存范围调用此函数，因为在 x86-64 架构上，我们知道整个范围都应该是可访问的。

由于当范围的一部分对齐到 2MiB 或 1GiB 时，我们可以使用大页来映射范围，并且该范围不保证是对齐的，因此我们可能需要以多种页大小进行映射。考虑到最坏的情况，我们可能需要分配 4KiB、2MiB、1GiB、2MiB 和 4KiB 的页，即五种不同的页大小，如图 3-10 所示。

```text
0x3fdff000
0x80201000
0x3fe00000
0x80200000
0x40000000                            0x80000000
```

start end

1GiB boundaries

2MiB boundaries

4KiB boundaries

Figure 3-10: Worst-case direct mapping page size combination

我们在 NR_RANGE_MR 中存储这个最大数量的映射范围。我们使用 struct map_range 数据类型来跟踪这些内存范围，如清单 3-15 所示。

```text
204  struct map_range {
205          unsigned long start;
206          unsigned long end;
207          unsigned page_size_mask;
208  };
Listing 3-15: arch/x86/mm/init.c: struct map_range
```

我们为每种可能的页大小维护 NR_RANGE_MR 个此类对象，并通过 split_mem_range() 填充这些对象。这些范围随后将用于实际的页映射。因此，这将输入范围细分为最多五个内存范围，并通过 save_mr() 保存每个范围，如清单 3-16 所示。

![Vector illustrations or tables on PDF page 172](../images/page-0172-vector-snapshot.png)

<!-- page: 173 -->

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

确定范围是否实际有效的检查在此处执行，如果范围无效，则简单地不保存该内存范围。这意味着我们可以计算直到下一个对齐地址的内存范围，并直接调用 save_mr()，而无需每次单独检查。

此外，还执行了范围检查，从而避免了否则会导致缓冲区溢出的编程错误。返回可能已递增的 nr_range 索引，以便调用者可以遍历数组中的所有有效范围。

split_mem_range() 函数从小的页大小开始，指定为头部页（head pages），然后从大的页大小开始，指定为尾部页（tail pages），对每个调用 save_mr() 以保存如果存在这样的范围。我们将分别检查函数的头部和尾部部分，从清单 3-17 中的头部开始。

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

### 检查头部页逻辑：

4KiB 头部页 将 pfn 设置为 start_pfn，即 start 参数的 PFN，并将 end_pfn 设置为下一个 2MiB 对齐的 PFN（或结束 PFN）。如果该范围有效，则保存它，并将 pfn 设置为 2MiB 页范围的起始位置。

2MiB 头部页 将 start_pfn 设置为范围内第一个 2MiB 对齐的 PFN，将 end_pfn 设置为范围内第一个 1GiB 对齐的 PFN。如果这无效，则将 end_pfn 设置为最后一个 2MiB 对齐的 PFN。如果范围有效，保存它并将 pfn 更新为 end_pfn。

1GiB 头部页 将 start_pfn 设置为第一个 1GiB 对齐的 PFN，将 end_pfn 设置为 limit_pfn 的最后一个 1GiB 对齐的 PFN，注意这是一个排他边界。因此，这可能包含多个吉字节大小的页。如果范围有效，则保存它并将 pfn 设置为 end_pfn。同时设置 2MiB 和 1Gib 页大小标志。

### 让我们检查清单 3-18 中 split_mem_range() 的其余部分。

```text
446          /* tail is not big page (1G) alignment */
```

<!-- page: 175 -->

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

### 尾部页逻辑如下：

2MiB 尾部页 我们将 start_pfn 设置为下一个 2MiB 对齐的页，将 end_pfn 设置为最后一个 2MiB 对齐的页，如果有效则保存该范围，并将 pfn 设置为范围的末尾。

4KiB 尾部页 我们将 start_pfn 设置为之前停止的位置，将 end_pfn 设置为 limit_pfn 以获取所有剩余的页，如果有效则保存该范围。

<!-- page: 176 -->

请注意，PFN_DOWN() 仅确定输入物理地址的 PFN，并向下取整。round_up() 向上取整到指定 2 的幂参数的下一个倍数，即与其对齐。同样，round_down() 向下取整到下一个对齐值。

调用 round_up() 或 round_down() 并使其与 PFN_DOWN(PMD_SIZE) 或 PFN_DOWN(PUD_SIZE) 对齐的技术，会导致值对齐到 2MiB 或 1GiB，并向上或向下取整。这是 split_mem_range() 工作原理的关键部分，因为它在每个可能的尺寸上将内存细分为对齐的页块。

还要注意，每次我们调用 save_mr() 时，都会应用全局 page_size_mask，因此我们最终可能会得到对齐到巨大页大小的页，但 page_size_mask 字段被设置为较低的页大小。

一旦我们提取了所有页大小对齐的内存范围，就需要执行几个额外的步骤。第一步涉及调用 adjust_range_page_size_mask()，我们将在清单 3-19 中对其进行检查。

N O T E adjust_range_page_size_mask() 函数仅在全局标志 after_bootmem 未设置时调用。该标志表示伙伴分配器可用，且早期阶段内存分配器不再被使用——然而，当我们正在检查的直接映射初始化时并非如此，因此我们可以假设该标志未设置。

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

```text
359  }
Listing 3-19: arch/x86/mm/init.c: adjust_range_page_size_mask()
```

这检查每个内存范围，看它是否与物理内存连续，可能超出输入范围，这允许我们将它映射为更大的巨大页，即使它目前尚未被标记为此类。此检查由 memblock_is_region_memory() 执行。

如果是这样，我们就会在适当的巨大页大小处重新标记它，并假设底层映射逻辑如果已存在巨大页映射，则会利用这些映射。

例如，在我们将一个 4KiB 页范围调整为 2MiB 的情况下，下一个内存范围尝试映射原始范围中现在已被重新映射为 2MiB 的部分时，会注意到已经存在一个巨大页映射。

最后，我们合并具有相同页大小掩码的相邻内存范围。当全局页大小掩码禁止某些页大小，且头部和尾部页范围最终彼此相邻时，可能会发生这种情况。例如，如果 1GiB 页不可用，我们可能会将头部 2MiB 页映射到第一个 1GiB 对齐的 PFN，将尾部 2MiB 页映射到最后一个 2MiB 对齐的 PFN。

回到清单 3-14 中的 init_memory_mapping()，一旦我们分割了内存范围并设置了 struct map_range 数组，我们就需要通过 kernel_physical_mapping_init() 创建实际的映射，如清单 3-20 所示。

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

这简单地调用 __kernel_physical_mapping_init()，并将 init 参数设置为 true，该函数执行实际映射的重活。

请注意，所有这些内核映射都利用 struct mm_struct 全局值 init_mm 来跟踪映射。我们将在第 4 章“进程内存”中详细讨论 struct mm_struct，但现在可以将其视为包含映射状态的地方。

```text
Next let’s examine __kernel_physical_mapping_init() in Listing 3-21.
724  static unsigned long __meminit
725  __kernel_physical_mapping_init(unsigned long paddr_start,
726                                 unsigned long paddr_end,
727                                 unsigned long page_size_mask,
```

<!-- page: 178 -->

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

我们遍历输入物理地址范围所对应的虚拟地址范围，该范围旨在由直接映射提供，并在每次迭代中递增 PGD 索引。

我们调用 pgd_offset_k() 以获取包含每个虚拟地址对应的 P4D 目录地址的 PGD 项。如果该项已经填充，则我们不进行分配，而是简单地通过 pgd_page_vaddr() 获取该页的虚拟地址，并通过 phys_p4d_init() 为我们的地址范围进行填充。

否则，我们通过 alloc_low_page() 分配一个新页，按照前述方法进行初始化，并通过 p4d_populate_init() 进行赋值，该函数在内存初始化期间调用 p4d_populate() 的 _safe 变体 p4d_populate_safe()。这与“不安全”版本的效果相同，只是它会检查以确保页表项没有被不同的内容覆盖。填充方式取决于存在 5 级还是 4 级页表，因为如果是 4 级，该层级可以被当作 PUD 而不是 P4D 来处理。

最后，如果 PGD 项被修改，则调用 sync_global_pgds()。对于内核映射而言，PGD 变更是一个问题，因为每个进程都有自己独立的 PGD 表，因此影响 PGD 映射的变更必须在所有进程之间进行同步。

此外，如果启用了 PTI，则每个 PGD 将是一个独立的内核页表；如果未启用，则它们各自与用户空间映射共享。

**注意** PGD 同步仅在 Linux 内核初始化期间是一个关注点。一旦直接映射设置完成且内存管理子系统建立，PGD 就不需要再次同步。

在设置映射时，我们遍历每个页表层级并执行类似的操作。我们将详细查看每个层级，但让我们先花些时间考察 sync_global_pgds() 和 alloc_low_page()，从前者开始，如清单 3-22 所示。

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

针对 5 级和 4 级页表有独立的逻辑。由于它们非常相似，我们仅考察 5 级逻辑。所有 PGD 都存储在 pgd_list 链表中，通过 pgd_list_add() 添加，通过 pgd_list_del() 移除。

<!-- page: 180 -->

PGD 在 pgd_ctor() 中构建时被添加到这些列表中（pgd_ctor() 进而由 pgd_alloc() 调用），并在 pgd_dtor() 中析构时被移除（pgd_dtor() 进而由 pgd_free() 调用）。

### 让我们检查清单 3-23 中的 sync_global_pgds_l5()。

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

该函数获取当前的内核 PGD，并将其从 start 到 end（包含两端）范围内的所有映射同步到所有其他 PGD。当前引用的 PGD 项存储在 pgd_ref 中。全局 pgd_lock 用于保护对 pgd_list 的访问。

<!-- page: 181 -->

对于存在的项，我们通过 page_address() 检索 PGD 的地址，该函数进而调用 page_to_virt() 和 __va()。此外，我们可以通过 pgd_index() 确定虚拟地址在 PGD 中的偏移量。

在获取适当的锁之后，我们检查源和目标 PGD 项都已填充的边界情况。在这种情况下，我们不能允许用另一个 P4D 替换被引用的 P4D（从而可能导致现有映射泄漏）。因此，如果除了标志位以外的任何内容发生变化，我们将引发内核错误（在这些情况下，很可能导致 panic）。

### 最后，我们通过 set_pgd() 设置该条目，并继续处理范围内所有其他条目。

回到 __kernel_physical_mapping_init()，我们看到它调用 alloc_low_page() 来执行实际的页分配，而后者又以 num 设置为 1 调用 alloc_low_pages()，如清单 3-24 所示。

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

同样，由于我们正在初始化直接映射，我们可以假设 after_bootmem 未设置。然后我们查看是否可以使用 PGT 缓冲区。如果不能，我们使用 memblock 在全局变量 min_pfn_mapped 和 max_pfn_mapped 指定的范围内进行分配。随着直接映射的扩展，这些值会被更新和扩展。如果无法分配内存，则内核会 panic。

如果内存是从 pgt_buf 分配的，那么只需扩展 pgt_buf_end 即可。之后，我们通过 clear_page() 清除页，并返回第一个页的虚拟地址。

### 现在让我们检查此过程的下一阶段，即 phys_p4d_init()，如清单 3-25 所示。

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

这与 __kernel_physical_mapping_init() 大致相似，但存在许多差异。

如果禁用了 5 级页表，我们简单地跳过到 PUD 级别。否则，我们遍历虚拟地址范围，每一步移动到 P4D 中的下一个条目。与 __kernel_physical_mapping_init() 类似，如果现有映射已就位，我们就复用该映射。否则，我们通过 alloc_low_page() 分配一个新的 PUD，并在持有共享的 page_table_lock 时填充 P4D 条目。

然而，这里的一个关键差异是我们明确检查了物理地址以某种方式超出范围的情况。如果是这种情况，当且仅当通过 e820__mapped_any() 指定的 E820 PC 架构内存映射中没有 RAM 或内核保留内存时，我们才会清除 P4D 条目——这用于显式清除内存空洞（不存在可访问物理内存的地方）的页表项。

**注意** E820 指的是一个 BIOS 调用，用于在 PC 启动早期获取物理内存映射。e820 指的是调用该调用时应放置在 AX 寄存器中的值。

<!-- page: 184 -->

无论何种情况，phys_p4d_init() 函数都返回物理映射内存的排他边界，该边界在调用 phys_pud_init() 初始化底层 PUD 时得到更新。

P4D 初始化中与其他不同的一点是，它使用虚拟地址来遍历内存。这是因为用于在直接映射中偏移物理地址以查找虚拟地址的 PAGE_OFFSET 地址，由于对最大 KASLR 偏移量的限制，并不保证是 P4D 对齐的。

因此，代码使用到虚拟地址和从虚拟地址的转换，以确保在处理物理地址时它们始终是对齐的，并从代码中移除任何关于对齐的隐含假设。这在提交 432c833218dd 中进行了更改。

我们将在清单 3-26 中检查 phys_pud_init() 的初始部分。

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

请注意，这里我们从范围开始处遍历 PUD 中的所有条目，即使我们超出了范围，对此我们有特殊处理。

接下来，我们初始化一些值并检查是否超出了指定范围——如果是，我们清除可能存在的针对没有可访问内存或内存空洞的范围的条目。由于我们按顺序初始化内存范围，我们顺带确保在过程中清除任何可能跨越内存空洞的不正确页表项，如清单 3-27 所示。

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

```text
608                              !e820__mapped_any(paddr & PUD_MASK, paddr_next,
609                                               E820_TYPE_RESERVED_KERN))
610                                  set_pud_init(pud, __pud(0), init);
611                          continue;
612                    }
Listing 3-27: arch/x86/mm/init_64.c: phys_pud_init() loop initialisation and PA
check
```

接下来，如果我们正在复用现有的 PUD 条目，我们必须考虑 1GiB 大页和普通 2MiB/4KiB 的情况。如果 PUD 条目不是大页，我们按之前的方式继续。如果是大页，我们必须检查页大小掩码是否允许 1GiB 大页。如果是，我们简单地按正常方式继续。如果不是，我们进入一个边缘情况，需要清除大页条目。我们在清单 3-28 中检查这一点。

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

如果不存在现有条目，我们必须将页标记为大页，或者分配一个新的 PMD 并对其进行赋值。如果 `page_size_mask` 参数指定要使用 1GiB 大页，我们将尝试使用它，并重置 `paddr_last` 的值以将此考虑在内。如果不允许使用大页，我们将像以前一样进行分配和赋值，调用 `phys_pmd_init()`，如清单 3-31 所示。

### 接下来，让我们检查清单 3-29 中所示的 `phys_pud_init()` 中新条目的情况。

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

最后，我们通过 `pages` 变量跟踪已分配的 1GiB 大页数量，并在返回最后映射的物理地址 `paddr_last` 之前使用它来更新统计信息，如清单 3-30 所示。

```text
668          update_page_count(PG_LEVEL_1G, pages);
669
670          return paddr_last;
671  }
Listing 3-30: arch/x86/mm/init_64.c: phys_pud_init() after loop
```

### `phys_pmd_init()` 的结构与 `phys_pud_init()` 非常相似，如清单 3-31 所示。

```text
501  static unsigned long __meminit
502  phys_pmd_init(pmd_t *pmd_page, unsigned long paddr, unsigned long paddr_end,
```

<!-- page: 187 -->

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

唯一的区别在于考虑了 2MiB 大页，并且填充命令被命名为 pmd_populate_kernel_init()，其中明确标注了 _kernel_。

### 最后，让我们来看看更简单的 phys_pte_init()，如清单 3-32 所示。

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

这与其它函数类似，只是无需考虑大页，也无需填充或分配任何进一步的页表。

### 在 1GiB、2MiB 大页和 4KiB 非大页的每种情况下，我们都通过 set_pte_init() 初始化最终条目（该函数以及其它 set_*_init 函数均由宏生成），使用 pfn_pte() 来编码数据页的物理地址和页标志。

<!-- page: 190 -->

虽然我们在本节中详细解释了直接映射的初始化过程，但这不仅有助于理解其初始化方式，也是一个非常有用的练习，可以让我们看到页表操作的实际过程。

## 3.4 快表简介

遍历页表代价高昂，因此硬件提供了缓存以加速虚拟地址的转换。其中最重要的是快表（Translation Lookaside Buffer, TLB），它实际上是虚拟地址和物理地址之间的哈希表，允许硬件在查找虚拟地址时避免遍历页表。

当我们修改页表时，至关重要的是确保清除任何预先存在的 TLB 条目，以防止发生错误的地址转换。在 x86-64 架构中，当前页全局目录（PGD）设置在 CR3 控制寄存器中。当此寄存器改变时，TLB 会自动刷新，因此在进程之间进行上下文切换时，除了标记有 _PAGE_GLOBAL 标志的映射外，还会伴随 TLB 刷新。

然而，当单个页的映射被失效时，我们更倾向于简单地清除其任何存在的 TLB 条目。在 x86-64 架构中，这是通过 invlpg 指令完成的，最终由 native_flush_tlb_one_user() 执行，如清单 3-33 所示。

**注意** 请注意，这引用了 x86-64 特性进程上下文标识符（Process Context Identifiers, PCIDs），该特性被页表隔离（Page Table Isolation, PTI）功能用于缓解熔毁（meltdown）漏洞。对此的讨论超出了本书的范围。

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

```text
Listing 3-33: arch/x86/mm/tlb.c: native_flush_tlb_one_user()
```

native_flush_tlb_one_user() 函数由 __flush_tlb_one_user() 调用，而后者又由 flush_tlb_one_user() 调用。这被许多不同的调用路径用于内核和用户态的 TLB 缓存失效。另一种选择，即全局刷新，最终由 native_flush_tlb_global() 执行，它要么使用 PCID 失效，要么写入 CR3 以进行全局刷新。

大页的使用可能会对 TLB 性能产生巨大影响——由于大页跨越更广泛的内存范围，TLB 中缓存的条目面临的竞争要少得多。例如，2MiB 大页跨越 512 个 4KiB 页，这意味着所需的页表遍历次数可能会大幅减少。1GiB 大页跨越 262,144 个 4KiB 页，在理想情况下，TLB 竞争会进一步减少一个数量级。

这里的讨论刻意保持简短，因为我们将在第 7 章“反向映射”中更详细地讨论 TLB 维护。

## 3.5 内核虚拟内存分配器 (vmalloc)

在内核中分配内存通常是通过 slab 分配器使用 kmalloc() 完成的（slab 分配不在本书讨论范围内），但这仅作为一个物理内存分配器，并使用直接映射来返回一个虚拟地址。由于连续的物理内存供应短缺，尝试使用 slab 分配器分配更大的内存块可能并不完全有用或明智。

内核提供了一种分配虚拟连续内存的机制，即 vmalloc，通过 vmalloc() 进行分配，通过 vfree() 进行释放。

vmalloc() 函数接受一个以字节为单位的任意大小参数，为其分配足够的底层页，并生成页表以覆盖该范围。

此外，现有的物理内存可以通过 vmap() 和 vunmap() 进行映射和取消映射。

让我们在清单 3-34 中查看 vmalloc()。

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

```text
3292 void *vmalloc(unsigned long size)
3293 {
3294          return __vmalloc_node(size, 1, GFP_KERNEL, NUMA_NO_NODE,
3295                                  __builtin_return_address(0));
3296 }
Listing 3-34: mm/vmalloc.c: vmalloc()
```

如果调用者希望分配自动清零的内存，vzalloc() 提供了此功能，如清单 3-35 所示。

```text
3332 void *vzalloc(unsigned long size)
3333 {
3334          return __vmalloc_node(size, 1, GFP_KERNEL | __GFP_ZERO, NUMA_NO_NODE,
3335                                  __builtin_return_address(0));
3336 }
Listing 3-35: mm/vmalloc.c: vzalloc()
```

### 这些函数中的每一个都调用了 __vmalloc_node()，如清单 3-36 所示。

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

### 可以看到，vmalloc() 调用此函数时，对齐方式设置为 1，GFP 掩码设置为 GFP_KERNEL，节点掩码设置为 NUMA_NO_NODE（指定不需要

<!-- page: 193 -->

在特定节点上进行分配），并且 caller 设置为函数的返回地址，用于报告。同样，vzalloc() 传递相同的参数，只是额外指定通过 __GFP_ZERO 将内存范围清零。

有许多不同的分配函数可用于执行内核虚拟内存分配，但它们最终都调用 __vmalloc_node_range()。图 3-11 说明了这些分配器。

```text
vcalloc()                                       __vcalloc()
vmalloc_array()         __vmalloc_array()
vmalloc()              vzalloc()               __vmalloc()            vmalloc_node()         vzalloc_node()
vmalloc_32()
__vmalloc_node()         vmalloc_user()
__vmalloc_node_range()      vmalloc_huge()
vmalloc_32_user()
```

图 3-11: vmalloc 分配器

这些函数中的每一个最终都调用 __vmalloc_node_range()，它是虚拟分配器的“核心”。让我们在清单 3-37 中查看该函数的开头部分（剥离了范围外的 KASAN 和 kmemleak 逻辑）。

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

![Vector illustrations or tables on PDF page 193](../images/page-0193-vector-snapshot.png)

<!-- page: 194 -->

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

### 注意，起始和（排他的）结束边界参数指定了可以从中获取分配的地址范围。

通常，这些参数分别设置为 VMALLOC_START 和 VMALLOC_END，表示可以使用 vmalloc 空间的任何部分。

在确保指定的 size 参数大小合理后，会检查 VM_ALLOW_HUGE_VMAP 标志，以查看是否可以使用大页（以及大小是否足以支持此操作）。如果没有指定特定的 NUMA 节点，则我们预期最坏情况的 NUMA 内存策略是每个节点交错分配页——因此要求 size 等于大页大小乘以该实例中的节点数。

然后，该函数检查 arch_vmap_pmd_supported() 以查看是否支持大页，并使用 arch_vmap_pte_supported_shift() 处理 Power PC 架构的边缘情况。相应地调整大小和对齐方式。

### 清单 3-38 展示了 __vmalloc_node_range() 函数的其余部分。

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

通过 __get_vm_area_node()（参见清单 3-40）初始化类型为 struct vm_struct 的虚拟内存区域节点（稍后将详细介绍此数据类型）。这试图找到所需大小的可用 vmalloc 地址空间的合适范围，并更新 vmalloc 状态以对其进行跟踪。如果失败，且指定了 __GFP_NO_FAIL 标志，则再次尝试相同操作，否则操作失败。

接下来，由 __vmalloc_area_node() 执行实际的分配和映射，然后清除生成的 vm_struct 中的 VM_UNINITIALIZED 标志（此结构在 vmalloc 中仍被引用）。

<!-- page: 196 -->

如果失败，且之前使用了大页，则我们再次尝试，但这次仅使用普通页大小。

我们在清单 3-39 中检查 struct vm_struct。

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

让我们逐一查看每个字段：

next – 用于早期初始化函数，以维护早期 vmalloc 区域的列表，头部条目位于 vmlist，通过 vm_area_add_early()、vm_area_register_early() 和 vmalloc_init() 进行操作。

```text
loc areas with a head entry at vmlist, manipulated via vm_area_add_early(),
vm_area_register_early(), and vmalloc_init().
```

addr – 分配块起始处的虚拟地址。

size – 分配块的大小（以字节为单位）。

flags – 与该块关联的 vmalloc 标志。

pages – 指向描述支持该 vmalloc 区域的物理内存的 struct page 对象指针的数组。

page_order – 为 0，或者如果使用大页，则为大页的阶数（order）。

nr_pages – 跨越分配块的基础页数量。

phys_addr – 名义上是与映射块关联的物理地址，但似乎未被使用。

caller – 包含调用 vmalloc 入口点的函数的返回地址的指针。这用于调试输出（例如，通过 /proc/vmallocinfo），以指示哪个函数请求了每个块。

vmalloc 标志决定了 vmalloc 分配的执行方式，它们由用户调用的函数设置，或者如果通过类似 get_vm_area() 的方式调用，则可以指定这些标志。标志可以组合使用：

- VM_IOREMAP – 表示该分配将用于类似 ioremap() 的 I/O 操作。这超出了本讨论的范围。

- VM_ALLOC – 表示这是一个普通的 vmalloc 分配。

<!-- page: 197 -->

- VM_MAP – 表示内存将被映射。此字段用作 vmap() 调用中的默认标志，但它似乎对实际的 vmalloc 行为没有任何影响。

- VM_USERMAP – 表示 vmalloc 块可以被重新映射到用户态。remap_vmalloc_range_partial()（由 remap_vmalloc_range() 调用）检查该标志是否已设置（以及 VM_DMA_COHERENT），否则中止。由 vmalloc_user() 和 vmalloc_32_user() 设置。

- VM_DMA_COHERENT – 表示内存将用于一致性 DMA 分配。这超出了本讨论的范围。

- VM_UNINITIALIZED – 当区域首次创建时设置此标志，并在通过 clear_vm_uninitialized_flag() 设置完成后清除。它仅由 show_numa_info() 使用，该函数通过 s_show() 调用，s_show() 是用于 /proc/vmallocinfo 的 vmalloc_op 对象的一部分，导致当块未初始化时不输出任何数据。

- VM_NO_GUARD – 用于防止在分配时添加保护页。默认情况下，__get_vm_area_node() 中标记为被 vmalloc 使用但未映射的额外页。这防止任何后续的 vmalloc 分配分配该页，因此缓冲区溢出不会仅仅融入 vmalloc 的另一个区域，并且溢出肯定会触发缺页异常。vmalloc 保护页的一个显著用途是内核栈（当设置 CONFIG_VMAP_STACK 时），例如在 page_fault_oops() 中，可以检测和处理栈溢出，而不是因为它是内核模式下的缺页异常而导致内核 oops。不建议设置此标志以禁用保护页。

- VM_KASAN – 使用内核地址消毒器（kernel address sanitizer），这超出了本讨论的范围。

- VM_FLUSH_RESET_PERMS – 用于确保完全刷新 vmalloc 块内存范围的 TLB，并且也清除对该内存范围的任何惰性引用（vmalloc 在取消映射时惰性刷新 TLB 缓存，以分摊此慢速操作所需的时间）。指向这些页的直接映射范围也被失效。

- VM_MAP_PUT_PAGES – 如果在 vmap() 调用中设置，则页的所有权传递给 vmalloc，并且底层页将在 vfree() 时释放（put，并可能释放）。

- VM_ALLOW_HUGE_VMAP – 允许在 vmalloc 分配中使用大页。如果设置了此标志，请求的分配大小足够大，并且系统支持，则将使用大页。

- VM_DEFER_KMEMLEAK – 延迟 kmemleak 检查，这超出了本讨论的范围。

### 3.5.1 查找空闲块

__vmalloc_node_range() 函数调用 __get_vm_area_node() 来查找空闲内存块，我们在清单 3-40 中对此进行了检查（去除了范围之外的 KASAN 和 I/O 重映射逻辑）。

<!-- page: 198 -->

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

该函数首先断言我们不在中断上下文中，将大小对齐到输入的页移位量（可能是巨大的），并确保对齐操作没有导致大小溢出。

接下来，我们通过 kzalloc_node() 从 slab 分配器为 vm_struct 分配内存，将 gfp_mask 与 GFP_RECLAIM_MASK 进行掩码操作，这将输入的 GFP 标志限制为那些影响水位线检查和内存回收行为的标志。如果此操作失败，函数返回 NULL。

如前文在描述 vmalloc 标志时所述，如果未设置 VM_NO_GUARD，则大小会增加 PAGE_SIZE，即额外增加 1 页。这将导致 vmalloc 标记多使用了一页，从而使其无法用于其他 vmalloc 分配，但该页实际上不会被映射或分配，因此任何尝试访问它的操作（例如缓冲区溢出）都会导致缺页异常。

<!-- page: 199 -->

你可以看到情况确实如此，因为额外的页是在设置 vmalloc 元数据时在此处添加的，而不是在 __vmalloc_area_node() 中（实际的后端页分配和映射在此处执行），并且 get_vm_area_size() 在后端页分配时明确排除了保护页。

然后，我们通过 alloc_vmap_area() 分配一个 struct vmap_area。如果失败，我们释放之前分配的 vm_struct 并返回 NULL。

否则，我们使用 setup_vmalloc_vm() 将这两个对象连接起来，该函数获取 vmap_area_lock 自旋锁并调用 setup_vmalloc_vm_locked() 来分配初始的 vm_struct 字段，如清单 3-41 所示。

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

如你所见，vm_struct 和 vmap_area 对象之间存在直接关系，前者包含已分配块的元数据，后者作为红黑树和表示 vmalloc 空间的链表中的节点。

我们以这种方式构建对象，以便高效地查找 vmalloc 元数据，并确定 vmalloc 空间的哪些部分可用于分配。

回到 __get_vm_area_node()，注意它通过 alloc_vmap_area() 分配一个 vmap_area。让我们检查清单 3-42 中该函数的初始部分（去除了范围之外的 KASAN 和 kmemleak 逻辑）。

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

在这里，我们确保输入是合理的，确保在调用 kmem_cache_alloc_node() 从专门用于提供 struct vmap_area 对象的 slab 缓存中分配内存之前，vmalloc 已经初始化。如果此分配失败，我们返回一个错误。

此时，我们已经分配了 vmap_area，但尚未将其插入 vmalloc 状态。让我们检查清单 3-43 中的核心逻辑。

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

```text
1622          BUG_ON(va->va_start < vstart);
1623          BUG_ON(va->va_end > vend);
...
1631          return va;
Listing 3-43: mm/vmalloc.c: alloc_vmap_area() core
```

### 此逻辑分为两部分：

1. 在持有 free_vmap_area_lock 的情况下，使用以 free_vmap_area_root 为根的红黑二叉搜索树以及由 free_vmap_area_list 引导的自由列表，通过 __alloc_vmap_area() 查找并分配一块空闲的 vmalloc 内存。

2. 在持有 vmap_area_lock 的情况下，将新分配的块插入到以 vmap_area_root 为根并由 vmap_area_list 引导的 vmalloc 树中。

我们稍后将逐一检查这些部分。__alloc_vmap_area() 的调用可能会失败，在这种情况下，它会返回 vend 以指示此情况，然后我们跳转到清单 3-44 中描述的溢出分支。否则，我们会适当地设置 vmap_area 字段，插入该区域，执行一些健全性检查，并返回该区域对象。

### 最后，我们在清单 3-44 中展示 alloc_vmap_area() 中的溢出处理。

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

这段代码尝试释放 vmalloc 空间，首先如果之前尚未尝试过，则调用 purge_vmap_area_lazy()，然后重试该操作。接下来，尝试调用 blocking_notifier_call_chain() 以调用由 vmalloc 用户注册的收缩器（shrinkers）。如果内存被释放，则重试该操作。如果没有，则中止操作并返回 EBUSY 错误代码。

**注意** 收缩器（Shrinkers）是一种在内存压力下释放内核 slab 内存的机制（这超出了本书的范围）。blocking_notifier_call_chain() 引用了 vmap_notify_list 阻塞通知器。vmalloc 的用户可以通过 register_vmap_purge_notifier() 和 unregister_vmap_purge_notifier() 分别注册或注销收缩器，尽管目前这似乎只被少数 GPU 驱动程序使用。

默认情况下，对于 4 级页表或 5 级页表的 x86-64 以及其他现代架构，vmalloc 地址空间区域的大小分别为 32TiB 或 12.5PiB，因此除非在高度受限的硬件上，否则不太可能发生空间不足的情况。

为了避免过于频繁地刷新快表（TLB）（这是一种昂贵的操作），当 vmalloc 内存被释放时，通常将其添加到 purge_vmap_area_list 中，而只有在列表中的条目数量达到 lazy_max_pages() 阈值或 vmalloc 空间耗尽时才真正释放。两者最终都会调用 __purge_vmap_area_lazy() 来实际清除这些块。

我们在清单 3-45 中检查核心的 __alloc_vmap_area()。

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

该函数首先根据 adjust_search_size 确定是否可以调整搜索大小。正如注释所说，只有小于页大小的对齐方式，或者恰好适合指定范围的对齐方式，才会导致禁用此调整。

接下来，它调用 find_vmap_lowest_match()，这是该函数的主力。请注意，我们在调用此函数时没有指定上限，因此之后需要对此进行检查。这会找到满足大小和对齐要求的第一块空闲块。如果找不到，我们通过返回 vend 提前退出。

一旦确定了第一块空闲块，我们将 nva_start_addr 设置为 vstart 和返回的 va->va_start 中较大的那个，并按需进行对齐。请注意，我们确保返回的块地址大于或等于 vstart，因为 find_vmap_lowest_match() 调用的 is_within_this_va() 明确断言了这一点。

然后，我们使用此起始地址对 vend 执行延迟检查，如果超过此值，则返回 vend 以指示失败并退出。

<!-- page: 204 -->

唯一剩下的任务（不包括超出范围的调试检查）是 adjust_va_to_fit_type()，它调整空闲的 vmalloc 空间以计入此次分配。

```text
We examine find_vmap_lowest_match() in Listing 3-46.
```

/*

```text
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
```

/*

```text
* Does not make sense to go deeper towards the right
* sub-tree if it does not have a free block that is
* equal or bigger to the requested search length.
*/
if (get_subtree_max_size(node->rb_right) >= length) {
node = node->rb_right;
continue;
}
```

/*

```text
* OK. We roll back and find the first right sub-tree,
```

<!-- page: 205 -->

```text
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

此过程遍历红黑搜索树，使用 get_subtree_max_size()（安全地访问节点的 struct vmap_area 对象中的 subtree_max_size 字段）和 is_within_this_va()（确定该节点是否可能包含我们对对齐大小的要求）这两个核心函数，我们将在清单 3-47 中检查后者。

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

**注意** 正如注释所述，此函数特别小心地避免在提供过大的 size 或 align 时发生下溢或上溢。

find_vmap_lowest_match() 函数遍历树，找到子树最大尺寸大于或等于所需长度的最左侧节点。回想一下二叉搜索树的不变量，左侧的所有节点都位于比右侧所有节点更低的地址处。因此，我们正在定位地址空间中尽可能小的条目。

如果没有更小的左侧子树，我们首先检查该节点是否满足我们的要求。如果不满足，我们检查右侧节点是否满足要求。在大多数情况下，它应该满足，因为从逻辑上讲，它肯定具有足够的子树大小，但由于对齐原因（可能导致 vstart 下溢），它可能无法满足要求。

在这种情况下，我们必须执行一些回溯，遍历每个父节点，检查它是否满足我们的要求，如果不满足，我们尝试之前未检查过的右侧子节点，并重置 vstart 以设置一个最低界限，表明我们已经检查了所有小于或等于该值的值。

因此，很明显我们使用简单的首次适应（first-fit）算法进行分配。这使得 vmalloc 保持简单且相对快速，并且在现代硬件上是一个完全合理的权衡，因为可用的虚拟地址空间远远超过我们可能需要从中分配的数量，因此碎片化不应构成重大问题（对于现代 64 位硬件，虚拟地址空间是充足的；稀缺的是物理内存）。

最后，一旦我们从 find_vmap_lowest_match() 中发现了一个足够大的 struct vmap_area 空闲块以容纳我们的要求，__alloc_vmap_area() 就会调用 adjust_va_to_fit_type() 从空闲块中提取所需的部分并按需调整，如清单 3-48 所示。

```text
static __always_inline int
adjust_va_to_fit_type(struct rb_root *root, struct list_head *head,
struct vmap_area *va, unsigned long nva_start_addr,
unsigned long size)
{
struct vmap_area *lva = NULL;
enum fit_type type = classify_va_fit_type(va, nva_start_addr, size);
if (type == FL_FIT_TYPE) {
```

<!-- page: 207 -->

/*

```text
* No need to split VA, it fully fits.
*
* |               |
* V      NVA      V
* |---------------|
*/
unlink_va_augment(va, root);
kmem_cache_free(vmap_area_cachep, va);
} else if (type == LE_FIT_TYPE) {
```

/*

```text
* Split left edge of fit VA.
*
* |       |
* V  NVA  V   R
* |-------|-------|
*/
va->va_start += size;
} else if (type == RE_FIT_TYPE) {
```

/*

```text
* Split right edge of fit VA.
*
*         |       |
*     L   V  NVA  V
* |-------|-------|
*/
va->va_end = nva_start_addr;
} else if (type == NE_FIT_TYPE) {
```

/*

```text
* Split no edge of fit VA.
*
*     |       |
*   L V  NVA  V R
* |---|-------|---|
*/
lva = __this_cpu_xchg(ne_fit_preload_node, NULL);
if (unlikely(!lva)) {
```

/*

```text
* For percpu allocator we do not do any pre-allocation
* and leave it as it is. The reason is it most likely
* never ends up with NE_FIT_TYPE splitting. In case of
* percpu allocations offsets and sizes are aligned to
* fixed align request, i.e. RE_FIT_TYPE and FL_FIT_TYPE
* are its main fitting cases.
*
* There are a few exceptions though, as an example it is
* a first allocation (early boot up) when we have "one"
```

<!-- page: 208 -->

```text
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
```

/*

```text
* Build the remainder.
*/
lva->va_start = va->va_start;
lva->va_end = nva_start_addr;
```

/*

```text
* Shrink this VA to remaining size.
*/
va->va_start = nva_start_addr + size;
} else {
return -1;
}
if (type != FL_FIT_TYPE) {
augment_tree_propagate_from(va);
if (lva)        /* type == NE_FIT_TYPE */
insert_vmap_area_augment(lva, &va->rb_node, root, head);
}
return 0;
}
Listing 3-48: mm/vmalloc.c: adjust_va_to_fit_type()
```

这里的注释非常出色，很好地说明了正在发生的事情。首先，它们通过 enum fit_type 对适配类型进行分类，如清单 3-49 所示。

<!-- page: 209 -->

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

### 这些类型是：

### NOTHING_FIT 完全不适合。

### FL_FIT_TYPE 所需的块完美地适配到空闲块中（即，

### 它们的大小和对齐方式完全相同）。

### LE_FIT_TYPE 空闲块在其“右侧”（较高

### 地址处）有一些多余空间，但左侧完美适配。

### RE_FIT_TYPE 空闲块在其“左侧”（较低

### 地址处）有一些多余空间，但右侧完美适配。

### NE_FIT_TYPE 所需的块位于空闲块内部，但在两侧都

### 留下了“间隙”。

### 执行此分类的逻辑定义在 classify_va_fit_type() 中，如清单 3-50 所示。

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

```text
1368          return type;
1369 }
Listing 3-50: mm/vmalloc.c: classify_va_fit_type()
```

一旦我们确定了适配类型，这就指示了我们需要做什么。如果是 NOTHING_FIT，我们只需报错退出：对于 LE_FIT_TYPE 或 RE_FIT_TYPE，我们只需分别调整空闲块的 va_start 和 va_end 字段。在这些情况下，无需移除或添加任何节点。

对于 FL_FIT_TYPE，我们只需通过 unlink_va_augment() 从树中移除该节点，并通过 kmem_cache_free() 完全释放该区域。

对于 NE_FIT_TYPE，我们需要分配一个新块来描述两个独立空闲块中的一个，我们通过一种优化来实现这一点——尝试从每 CPU 值 ne_fit_preload_node 中获取该块，该值通过 preload_this_cpu_lock() 填充，而后者由 alloc_vmap_area() 在每次分配尝试时调用。新分配的块被指定为“左侧”块，而现有的块被截断为“右侧”块。

最后，对于除 FL_FIT_TYPE 以外的所有情况，树会被更新，使得 subtree_max_size 值通过 augment_tree_propagate_from() 重新计算，如果添加了新节点，则通过 insert_vmap_area_augment() 将其插入。

### 3.5.2 插入新分配的块

最后，我们可以查看 alloc_vmap_area() 的最后一步，即对新分配的 vmap 区域调用 insert_vmap_area()，如清单 3-51 所示。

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

我们将在此略过 link_va()，因为它基本上使用内核的红黑树库代码将节点插入树中（同时也将其添加到节点列表中）。相反，我们将重点关注 find_va_links()，它找到插入节点的位置，返回指向父节点的左或右空闲节点的指针以及父节点本身，如清单 3-52 所示。

```text
839  /*
840   * This function returns back addresses of parent node
841   * and its left or right link for further processing.
```

<!-- page: 211 -->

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

```text
887                    }
888          } while (*link);
889
890          *parent = &tmp_va->rb_node;
891          return link;
892  }
Listing 3-52: mm/vmalloc.c: find_va_links()
```

如果指定了 root 参数，则我们从这里开始搜索，检查是否至少有一个节点，如果没有则退出。否则，我们从 from 开始。

然后，逻辑简单地遍历节点，如果该节点位于正在插入的节点结束之后，则向左移动，否则向右移动（并带有检查以确保没有错误的 vmalloc 实现导致意外的重叠），直到我们获得指向父节点左或右的空指针的指针，然后返回它。

### 3.5.3 物理分配

__vmalloc_node_range() 的最后部分通过 __vmalloc_area_node() 分配并映射底层的物理内存。该函数由 gfp_mask 参数化，它定义了物理页如何分配；并由 prot 参数化，它定义了页表标志，因此调用者可以完全控制这些页如何被映射。

### 让我们通过清单 3-53 检查此函数的第一部分。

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

我们首先通过 get_vm_area_size() 确定需要分配多少个基础页，该函数获取区域的大小减去保护页，如清单 3-54 所示。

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

回到 __vmalloc_area_node()，我们接下来关注分配包含指向 struct page 指针的数组，这些指针将被放置在 struct vm_struct->pages 字段中。如果我们需要的数量少于一页，我们通过 kmalloc_node() 使用 slab 分配器；否则，我们使用设置了 __GFP_ZERO 标志以将其清零的嵌套 vmalloc 分配，通过 __vmalloc_node() 为这些页进行分配。如果其中任何一个失败，我们引发错误，进行清理并返回 NULL。我们还通过 __GFP_NOWARN 指定在分配时不应报告警告，并在未设置 DMA 标志时设置 __GFP_HIGHMEM，不过这与 64 位架构无关。接下来，我们物理分配这些页，如清单 3-55 所示。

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

我们通过 set_vm_area_page_order() 设置 struct vm_struct->page_order 字段，该函数断言除非允许大页分配，否则顺序必须为零。实际的分配通过 vm_area_alloc_pages() 执行（将在清单 3-57 中介绍），之后我们执行一些 cgroup 记账，并检查以确保分配成功，如果未成功则退出并指示失败。

### 最后，我们映射内存，如清单 3-56 所示。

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

我们首先确保在通过 vmap_pages_range() 执行实际映射之前，__GFP_FS 和 __GFP_IO 标志在整个映射过程中得到遵守；如果用户设置了 __GFP_NOFAIL，则重试映射；如果分配失败，则发出警告并失败；如果未失败，则返回新映射的虚拟地址。

让我们深入探讨 vm_area_alloc_pages() 中如何执行物理分配，从清单 3-57 中检查该函数的初始部分开始。

```text
static inline unsigned int
vm_area_alloc_pages(gfp_t gfp, int nid,
unsigned int order, unsigned int nr_pages, struct page **pages)
{
unsigned int nr_allocated = 0;
struct page *page;
int i;
```

/*

```text
* For order-0 pages we make use of bulk allocator, if
* the page array is partly or not at all populated due
* to fails, fallback to a single page allocator that is
* more permissive.
*/
if (!order) {
gfp_t bulk_gfp = gfp & ~__GFP_NOFAIL;
while (nr_allocated < nr_pages) {
unsigned int nr, nr_pages_request;
```

/*

```text
* A maximum allowed request is hard-coded and is 100
* pages per call. That is done in order to prevent a
```

<!-- page: 216 -->

```text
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
```

/*

```text
* If zero or pages were obtained partly,
* fallback to a single page allocator.
*/
if (nr != nr_pages_request)
break;
}
}
Listing 3-57: mm/vmalloc.c: vm_area_alloc_pages() preface and order-0 allocation
```

如果分配的是 0 阶页，那么如果我们启用了 NUMA 且未指定特定节点，我们就简单地使用 alloc_pages_bulk_array_mempolicy() 通过物理内存批量分配页；否则使用 alloc_pages_bulk_array_node()。这些函数允许在整个操作期间共享一把锁，从而更高效地分配页。

我们选择每次最多分配 100 页的批次，以避免在页分配器中花费太长时间，从而冒着阻塞的风险。

如果分配失败（即我们未分配到所需的页数），则我们会落入用于高阶页的代码路径，在那里我们作为后备方案逐页分配，如清单 3-58 所示。

```text
2951          /* High-order pages or fallback path if "bulk" fails. */
2952
2953          while (nr_allocated < nr_pages) {
```

<!-- page: 217 -->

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

在通过 fatal_signal_pending() 检查我们是否可能阻塞致命信号之后，如果未指定节点，我们通过 alloc_pages() 直接分配单个页；如果指定了节点，则通过 alloc_pages_node() 分配。

由于我们在分配时未设置 __GFP_COMP 标志，因此即使页是高阶的，也不会被标记为复合页。因此，我们使用 split_page() 为每个单独的页设置引用计数，从而将它们确立为单个页。

### 随后，pages 数组将被填充为已分配的页，并返回分配的数量。

<!-- page: 218 -->

### 3.5.4 虚拟映射

关键的 vmalloc 映射代码实现在 vmap_pages_range() 中，该函数由 __vmalloc_area_node()（如清单 3-56 所示）调用，同时也由 vm_map_ram() 和 vmap() 调用。

### 我们在清单 3-59 中检查此函数。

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

如果架构要求，这会在通过 flush_cache_vmap() 刷新该范围的内存缓存之前，在 vmap_pages_range_noflush() 中执行核心映射逻辑（在 x86-64 和 arm64 上这是一个空操作）。我们在清单 3-60 中检查 vmap_pages_range_noflush()。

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

如果架构不支持大页，或者尚未使用大页，则映射由 vmap_small_pages_range_noflush() 执行。否则，每个单独的页都通过 vmap_range_noflush() 进行映射。

### 为了简洁起见，我们仅在清单 3-61 中检查 vmap_small_pages_range_noflush()。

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

```text
Listing 3-61: mm/vmalloc.c: vmap_small_pages_range_noflush()
```

这遵循了类似的模式，遍历每个页表层级，并通过 mask 跟踪哪些页表项已被更新。每次调用 pXd_addr_end() 函数都会获取该层级下一个边界关联的虚拟地址（在此情况下，是下一个 PGD 项）。

在此层级上的一个区别是，对于需要该操作的架构，当发生需要该操作的更新时，会调用 arch_sync_kernel_mappings()。对于 x86-64 架构，这不是必需的，因为在初始化期间会调用 preallocate_vmalloc_pages()，以确保跨越 vmalloc 空间的共享页表项被正确分配，所有进程页表都由此派生。

```text
We examine vmap_pages_p4d_range() in Listing 3-62.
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

这遵循了类似的模式，只是使用了 p4d_alloc_track()，它执行与 p4d_alloc() 相同的作用，并跟踪之前显示的页表是否被修改（例如，当必须分配新的 P4D 并因此修改 PGD 项时）。

pXd_alloc_track() 函数用于所有页表层级，以便无论哪个层级的更新触发了该架构的此操作，顶层的 arch_sync_kernel_mappings() 逻辑都可以被应用。

PUD 页表项的等效函数是 vmap_pages_pud_range()，如清单 3-63 所示。

```text
506  static int vmap_pages_pud_range(p4d_t *p4d, unsigned long addr,
```

<!-- page: 221 -->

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

### PMD 的对应函数是 vmap_pages_pmd_range()，如清单 3-64 所示。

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

### 这些函数在功能上大致等价，但 vmap_pages_pte_range() 执行的工作更多，如清单 3-65 所示。

```text
457  static int vmap_pages_pte_range(pmd_t *pmd, unsigned long addr,
```

<!-- page: 222 -->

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

该函数与其他函数的区别在于，它既分配 PTE 目录，又分配 PTE 项。我们确保 PTE 项为空，后备页已分配，提议的 PFN 有效，并通过 nr 跟踪已映射的页数量。

以如此详细的程度检查 vmalloc 实现的目的，不仅是为了理解其实现方式，也是为了深入考察虚拟内存和物理内存是如何被管理的。

由于 vmalloc 使用简单的首次适应分配器（与物理分配器不同），我们将不再检查 vfree()，因为它大体上遵循类似的模式。

<!-- page: 223 -->

[原文提取异常，第223页]
