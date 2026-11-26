<!-- page: 450 -->

# 7

## 反向映射

当我们尝试进行内存回收或迁移时，操作是在页簇层面进行的。我们需要能够高效地查找映射了该内存的虚拟内存区域，以便确保映射能够正确反映其背后物理页的变化。这种从页簇反向映射到虚拟内存区域的机制被称为“反向映射”，我们将在本章中对其进行探讨。

内核中的一个关键操作是查找映射了给定页簇的虚拟内存区域。考虑一个驱动示例：内存回收试图将已释放的页从引用它的虚拟内存区域中解除映射（通过 try_to_unmap()）——在内存回收过程中，我们只有页簇，因此需要能够发现它被映射到了哪些虚拟内存区域（请记住，由于 fork 操作，单个匿名页可能作为写时复制映射被映射到许多进程中）。这被称为页簇的反向映射（“正向”映射则是从虚拟地址到物理地址的页表映射）。

虚拟内存区域本质上是短暂的——它们可以被拆分、合并和 fork，因此在进程地址空间之间具有多对多的关系。在本节中，我们将重点介绍如何在虚拟内存区域的生命周期内追溯页簇到其虚拟内存区域。

<!-- page: 451 -->

### 7.0.1 匿名反向映射

这是一个令人困惑的话题，因此让我们从基本原理入手——考虑一下，如果我们简单地将每个页簇直接映射到单个 VMA，会发生什么？这会立即变得不可行，因为在 fork 时，一个页簇会被两个不同进程中的两个不同 VMA 引用，且每个 VMA 都设置为写时复制。

那么，让每个页簇维护一个相关 VMA 的列表如何？这同样不可行，因为这不仅会产生大量重复，而且执行拆分、合并和 fork 操作时的效率会低到无法接受。

因此，我们必须维护一个中间对象，让页簇可以指向它。我们通过 struct folio->mapping 字段访问该对象。如果该页簇属于页缓存，此字段指向一个 struct address_space 对象，该对象描述一个页缓存对象（通常是一个文件）；否则，它指向一个 struct anon_vma 对象，该对象描述一组匿名页簇。

首先，让我们考察一个新初始化的 struct anon_vma 对象及其相关的 struct anon_vma_chain（AVC）和 struct vm_area_struct（VMA）对象是如何交互的，请注意：

A

表示 B 是 A 中声明的列表的成员。

B

A

表示 B 是根节点为 A 的 red/black 树中的一个节点。

B

```text
vm_area_struct
.anon_vma
.anon_vma_chain
anon_vma_chain
.vma
.anon_vma
.same_vma
.rb
anon_vma
.root
.num_children = 1
.num_active_vmas = 1
.parent
.rb_root
```

图 7-1：struct anon_vma 的初始状态

![Vector illustrations or tables on PDF page 451](../images/page-0451-vector-snapshot.png)

<!-- page: 452 -->

需要注意的是，新初始化的 VMA 对象在匿名页簇被缺页异常调入之前，不会分配或关联 struct anon_vma 对象。我们将在详细分析相关代码时对此进行更深入的探讨。

struct anon_vma_chain（AVC）对象位于 struct vm_area_struct（VMA）和 anon_vma 对象之间，使每个 VMA 能够维护一个包含映射到其中的页簇的 anon_vma 对象列表。随着我们深入更多示例，其用途将变得显而易见。

我们在每个 anon_vma 和 anon_vma_chain 对象之间维护一棵区间树*，其根节点位于 anon_vma.rb_root 字段，每个节点保存在 anon_vma_chain.rb 字段中。该树以 folio->index 字段作为键，该字段被设置为映射地址的虚拟页偏移†（通过 __page_set_anon_rmap() 设置），并决定了每个页簇在映射中的偏移量。

这一点至关重要，因为在 VMA 拆分之后，根据页簇在映射中的偏移量不同，不同的页簇可能映射到不同的 VMA。因此，在尝试确定某个页簇关联的 VMA 时，我们必须能够高效地完成这一操作。此外，我们还会尽可能合并相邻的 anon_vma 对象，因此单个对象能够跨越多个映射的能力非常有用。

每个 anon_vma 都维护指向父级和根级 anon_vma 对象的指针，这些指针在进程 fork 时更新，并定义了 fork 层级结构。层级中所有对象的加锁操作均使用根级 anon_vma 的 rwsem 信号量来实现。

指向此 anon_vma 的父字段所对应的 anon_vma 对象数量记录在 num_children 字段中，该字段主要用于允许重用空的 anon_vma 对象。

每个由匿名内存支持的 VMA 都指向一个 anon_vma 对象，新缺页异常调入的内存将被映射到该对象。指向某个 anon_vma 的 VMA 数量记录在 num_active_vmas 字段中，该字段还可用于允许重用空的 anon_vma 对象。

root 和 parent 字段被初始化为指向 struct anon_vma 自身，因为我们需要使用唯一可用的锁，并且在解除该根对象的链接时，递减父对象的 num_children 计数确实应该递减该对象的计数。初始情况很简单，一旦我们 fork 一个进程，情况就会变得更有意思：-

*. 区间树是一种 red/black 搜索树，便于遍历有序的区间范围。†. 页簇的虚拟页偏移量是其映射的虚拟地址除以页大小所得的值。如果将所有虚拟内存的基页想象成一个数组，那么这就是该条目的索引。请注意，如果通过 mremap() 移动了 VMA，原始的虚拟页偏移量将保持不变。

<!-- page: 453 -->

父进程 子进程

```text
vm_area_struct
vm_area_struct
.anon_vma
.anon_vma_chain
.anon_vma
.anon_vma_chain
anon_vma_chain
anon_vma_chain
anon_vma_chain
.vma
.anon_vma
.same_vma
.rb
.vma
.anon_vma
.same_vma
.rb
.vma
.anon_vma
.same_vma
.rb
anon_vma
anon_vma
.root
.num_children = 2
.num_active_vmas = 1
.parent
.rb_root
.root
.num_children = 0
.num_active_vmas = 1
.parent
.rb_root
Figure 7-2: Forked struct anon_vma
```

进程 fork 之后，我们需要跟踪两组页簇：一组属于父进程，并以写时复制的方式映射到子进程；另一组是已被写入并因此被复制的页簇。

为了管理这两组页簇，我们必须维护两个独立的 struct anon_vma 对象——一个是与父进程关联的现有对象，代表写时复制页簇；另一个是新创建的对象，代表已被复制的页簇，并与子进程关联。

由于子进程的 VMA 可以引用父进程的写时复制页簇，我们需要将父进程的 anon_vma 与子进程的 VMA 连接起来，以便写时复制页簇能够反向引用这两个 VMA，同时提供反向链接，从而确保针对这两个 VMA 的操作都能正确执行。

然而，一旦某个页簇被复制到子进程（此时它不再是写时复制页簇），它就只能与子进程的 VMA 关联，因此我们需要在新 anon_vma 与子进程 VMA 之间维护链接。

上述内容表明，由于写时复制意味着父进程和子进程的地址空间对彼此的匿名页簇存在不对称的依赖关系，我们必须为每个 anon_vma 维护独立的 VMA 区间树，并为每个 VMA 维护独立的 anon_vma 列表。

![Vector illustrations or tables on PDF page 453](../images/page-0453-vector-snapshot.png)

<!-- page: 454 -->

由于任一节点在同一时刻不能存在于多棵树中，任一链表节点在同一时刻也不能存在于多个链表中*，因此我们必须为每个 anon_vma 维护完全独立的树，并为每个 VMA 维护完全独立的链表。

为实现这一点，我们引入了 struct anon_vma_chain（AVC）类型——它仅作为连接 VMA 与 anon_vma 对象的节点，每个节点表示一个特定 VMA 与 anon_vma 之间的连接。每个 VMA 拥有自己的 AVC，并将其存储在自己的 anon_vma_chain 链表中，其中每个 AVC 都可以引用任意 anon_vma 对象。

请注意，共享 anon_vma 的父 VMA 和子 VMA 的区间树条目将具有相同的键，这意味着在地址范围内查找页簇时，将返回这两个 VMA（通过 anon_vma_interval_tree_foreach()）。

反向映射操作发生的另一种方式是 VMA 的分裂和合并（详见第 5.1 节），对于这些机制，上述方法同样有用。

考虑一系列页簇，每个页簇都与一个 VMA 相关联，随后该 VMA 的中间部分被解除映射。我们现在将该 VMA 分裂为两个，但调整每个页簇以指向不同的 anon_vma 对象将是低效的。

这正是区间树结构发挥作用的地方——我们可以简单地从 anon_vma 的区间树中移除与该 VMA 关联的所有 AVC，创建一个新的 VMA 及其关联的 AVC，然后根据 struct folio->index 字段链接到相应的 AVC：

*. 为了理解原因，请考虑这些数据结构由什么组成——链表节点只能引用前一个和后一个节点，因此没有简单的方法将两个链表连接在一起而不使它们成为一个聚合链表；同样，二叉树节点必须引用其下方的最多两个节点，从一个树遍历到另一个树是不可能的。

<!-- page: 455 -->

```text
vm_area_struct
vm_area_struct
.anon_vma
.anon_vma_chain
.anon_vma
.anon_vma_chain
anon_vma_chain
anon_vma_chain
.vma
.anon_vma
.same_vma
.rb
.vma
.anon_vma
.same_vma
.rb
anon_vma
.root
.num_children = 1
.num_active_vmas = 2
.parent
.rb_root
```

图 7-3：VMA 分裂后 struct anon_vma 的状态

在这里，我们简单地为新分裂的 VMA 创建一个新的 anon_vma_chain 对象，将两个 VMA 链接到 struct anon_vma 对象（因为两者都会在此块中放置新的页簇），并将 anon_vma 对象链接到区间树中的两个 AVC 对象，将分裂范围的部分映射到它们各自的 VMA。

同样，AVC 对象代表 VMA 和 anon_vma 对象之间的连接，充当这些对象之间的“胶水”。显然，这种结构允许对 VMA 进行任意操作和进程 fork。

这里值得注意的一点是，在每次我们需要创建新的 AVC 对象时，我们都至少复制了一次到现有 anon_vma 对象的连接。

fork 出的子进程的 VMA 需要引用写时复制（CoW）页，而分裂的 VMA 需要引用共享的 anon_vma。请注意，如果被复制的 VMA 拥有超过 1 个 AVC 对象，那么显然我们希望复制所有这些对象（因为每个对象都引用了正在复制的 VMA 也必须引用的内容）。

我们稍后会回到这一点，因为克隆 anon_vma 正是实现此功能的方式。

让我们看看图 7-3 合并后发生了什么：

![Vector illustrations or tables on PDF page 455](../images/page-0455-vector-snapshot.png)

<!-- page: 456 -->

```text
vm_area_struct
.anon_vma
.anon_vma_chain
anon_vma_chain
.vma
.anon_vma
.same_vma
.rb
anon_vma
.root
.num_children = 1
.num_active_vmas = 1
.parent
.rb_root
```

图 7-4：分裂的 VMA 合并后 struct anon_vma 的状态

如您所见，这与图 7-1 相同，即原始状态已恢复。内核努力确保每个 struct anon_vma_chain 对象表示不同的 struct vm_area_struct (VMA) 和 struct anon_vma 对象之间的连接。

那么，两个具有独立 anon_vma 对象的独立 VMA 的合并呢？这是被禁止的，连续的 VMA 保持分离。这是因为一个 VMA 只能指定一个且仅一个 anon_vma 对象来映射新缺页的页簇，而将页簇重新映射到单个 anon_vma 的成本将高得令人望而却步。这由 is_mergeable_anon_vma()) 检查，我们稍后将详细研究：

![Vector illustrations or tables on PDF page 456](../images/page-0456-vector-snapshot.png)

<!-- page: 457 -->

```text
vm_area_struct
vm_area_struct
.anon_vma
.anon_vma_chain
.anon_vma
.anon_vma_chain
anon_vma_chain
anon_vma_chain
.vma
.anon_vma
.same_vma
.rb
.vma
.anon_vma
.same_vma
.rb
anon_vma
anon_vma
.root
.num_children = 1
.num_active_vmas = 1
.parent
.rb_root
.root
.num_children = 1
.num_active_vmas = 1
.parent
.rb_root
```

图 7-5：尝试合并后具有独立 struct anon_vma 的 VMA

### 7.0.2 关键点

由于这是一个非常复杂且令人困惑的主题，让我们强调一些有助于我们推理匿名反向映射的有用关键点：

- 反向映射的目的仅仅是能够定位映射给定页簇的所有 VMA。

- 每个 struct anon_vma 对象简单地代表用于匿名映射的页簇集合。它们的存在是因为 VMA 经常发生变化，每次发生时查找页簇会很慢，因此我们将页簇映射到此对象。

- struct anon_vma_chain (AVC) 对象简单地代表 VMA 和 anon_vma 之间的连接。

- 存在一个且仅有一个 AVC 对象连接任何不同的 VMA 和 anon_vma 对象对。

- 每个 AVC 双向连接——VMA 能够使用由其 anon_vma_chain 字段引导的列表来确定它们可能映射哪些 anon_vma 对象，而 anon_vma 对象可以通过其根植于 rb_root 字段的区间树来确定 VMA。

- 每个 anon_vma 对象可以使用 AVC 对象作为连接器，通过其根植于 rb_root 的区间树引用多个不同的 VMA。

- 我们使用页簇的 index 字段来确定哪个 VMA 属于哪个页簇，对于匿名映射，该字段指定页簇的虚拟页偏移。然后将其索引到根植于

![Vector illustrations or tables on PDF page 457](../images/page-0457-vector-snapshot.png)

<!-- page: 458 -->

anon_vma 的 rb_root 字段的区间树中，以获取一个 AVC，从而确定 VMA。

- 这种复杂性的全部原因在于，随着内存被映射、解除映射和修改，VMA 可以被分裂和合并，例如由 mprotect() 以及最令人烦恼的——进程 fork 所引起。

- 如果一个 VMA 在其 anon_vma_chain 列表中有一个以上的条目，这意味着它映射的内存是从父进程 fork 而来的，因此你可以通过检查此列表的长度来确定一个 VMA 是否是“子 VMA”。

- fork 的存在意味着 anon_vma 可以引用来自多个不同进程的 VMA。

- 由于 VMA 可以被分裂，并且我们尝试重用相邻 VMA 的 anon_vma 对象，anon_vma 对象也可以引用同一进程中的多个 VMA。

- anon_vma 对象本身存在于一个树中（严格来说它不是一棵树，因为树的根连接自身，但在内核中它被称为树）。这用于跟踪子节点数量，以便潜在地重用 anon_vma，并将每个 anon_vma 链接到其根，以便在整个 fork 层次结构中共享 anon_vma 锁，并让我们能够跟踪未 CoW 的共享页簇。

- 当发生 fork 时，从反向映射中查找 VMA 可能会返回可能包含所寻找页簇的 VMA——因为它可能随后已被 CoW 到子进程。由“遍历”反向映射的代码（见第 9.9.3 节）来确定页簇是否实际存在于该 VMA 中。映射随时可能改变，因此通常必须检查这一点。有关此内容的更多信息，请参见第 7.0.16 节。

### 7.0.3 文件反向映射

我们在第 ?? 章中简要提及了页缓存，并在页缓存章节中进行了详尽的讨论，然而反向映射逻辑相对直接，因此让我们在此处对其进行考察。

对于共享的文件后备（file-backed）反向映射，情况要简单得多，因为虚拟内存区域（virtual memory area, VMA）的拆分/合并以及进程的 fork 操作并不会改变一个根本事实：即引用的始终是同一个底层对象，因此可以避免匿名反向映射所需的复杂机制。

上述描述的 anon_vma 对象在页缓存中的对应物是 struct address_space 对象。它代表页缓存中的一个对象，通常是一个文件，而 VMA 通过其 vm_file 字段引用该对象，该字段指向一个 struct file 对象（该对象代表进程打开的文件）。

类似于匿名反向映射，页缓存中的页簇通过其 mapping 字段映射到其 address_space，并通过其 index 字段指定其在映射中的偏移量。

获取可能映射某个缓存条目的 VMA 是直接的——i_mmap 字段是一个红黑区间树（red/black interval tree），其中包含 VMA 节点，这些节点位于

<!-- page: 459 -->

每个 VMA 的 shared.rb 联合体字段中（由于不存在写时复制，因此无需类似 anon_vma_chain 的中间对象）。

图 7-6：页缓存后备的反向映射

```text
vm_area_struct
vm_area_struct
vm_area_struct
vm_area_struct
.shared.rb
.vm_file
.shared.rb
.vm_file
.shared.rb
.vm_file
.shared.rb
.vm_file
file
file
file
.f_mapping
.f_mapping
.f_mapping
address_space
address_space
.i_mmap
.i_pages
.i_mmap
.i_pages
folio
folio
folio
folio
.mapping
.mapping
.mapping
.mapping
```

每个页缓存后备的页簇通过 mapping 字段提供反向映射，该字段指向代表页缓存条目的 struct address_space 对象。

每个 address_space 都有一个 i_mmap 字段，它是 struct vm_area_struct（VMA）对象红黑区间树的根，这些对象以每个 struct folio 的 index 字段为键，该字段指示该页簇在页缓存条目中的页偏移量（这与匿名页簇不同，后者在此字段中存储虚拟页偏移量）。我们可以这样做，因为这些页簇始终只跨越单个页缓存条目。

文件后备的 VMA 可以像其匿名对应物一样进行拆分和合并，区别在于它们始终引用同一个 address_space。另一方面，每个 struct file 引用一个具有特定偏移量的打开文件，并且由于其性质，是短暂的。

同一进程内的不同 VMA 可能引用同一个 file 对象（例如，如果文件后备的 VMA 因中间的一页被解除映射而拆分），或者引用完全不同的 file 对象（例如，从不同的文件描述符映射）。

fork 出的共享文件映射继续引用底层的同一个 address_space，因此我们不需要在此对象和 VMA 之间放置额外的数据结构来记录这一点，因此可以直接从 i_mmap 区间树引用 VMA。

值得注意的是，address_space 对象实际上通过 i_pages 引用其页簇。该字段是一个可扩展数组（eXtensible array），这是一种巧妙的手段，用于存储指向（在此情况下是）页簇的（当然是可扩展的）指针数组。

![Vector illustrations or tables on PDF page 459](../images/page-0459-vector-snapshot.png)

<!-- page: 460 -->

这使得能够高效地查找与页缓存条目关联的页簇（例如 filemap_get_folios()），这是一个对匿名映射不可能（或不必要）执行的操作。

能够从 struct address_space 引用页簇至关重要，因为文件可能会发生更改，这些更改要求驱逐底层的页簇，这些事件发生在文件粒度上（而不是像匿名内存驱逐那样发生在页簇粒度上）。一个例子是 filemap_read()，它允许即使在不存在映射的情况下也能从页缓存读取。

一个棘手的边缘情况是私有映射的文件后备映射（例如，使用文件描述符调用以映射文件，但设置了 MAP_PRIVATE 标志）。这在第 6.6 节中有详细描述，简而言之——像这样映射的 VMA 可以同时出现在 address_space 的 i_mmap 树和 anon_vma 的 rb_root 树中（通过 struct anon_vma_chain 对象）。

这些是奇怪的生物——它们是对相关页缓存条目的写时复制映射，在写入时变为完全匿名的映射。然而，属于文件后备和匿名反向映射树两者意味着，即使在发生写时复制之后，它们的行为也不完全像匿名映射。

当文件映射的页被截断（例如，被覆盖或减小大小）时，i_mmap 用于查找 VMA 并清除页表映射（有关此边缘情况的更多信息，请参见第 6.6 节），并参见页缓存章节以详细探索文件映射页的功能。

这意味着 MAP_PRIVATE 文件映射，尽管它们已经执行了写时复制，但由于它们仍然存在于相关的 i_mmap 树中，也会对此进行操作，并且对匿名后备页簇的所有更改都会丢失。

有关 address_space 类型的更多细节以及页缓存的更广泛讨论，请参见专门讨论此主题的章节。

### 7.0.4 匿名反向映射类型

#### 7.0.4.1 相关的 VMA 字段 在快速浏览了反向映射之后，让我们退后一步，详细检查每种类型，从 `struct vm_area_struct` 数据类型中与 `anon_vma` 对象相关的字段开始：

```text
403  struct vm_area_struct {
...
454           /*
455           * A file's MAP_PRIVATE vma can be in both i_mmap tree and anon_vma
456           * list, after a COW of one of the file pages.  A MAP_SHARED vma
457           * can only be in the i_mmap tree.  An anonymous MAP_PRIVATE, stack
458           * or brk vma (with NULL file) can only be in an anon_vma list.
459            */
460          struct list_head anon_vma_chain; /* Serialized by mmap_lock &
461                                            * page_table_lock */
```

<!-- page: 461 -->

```text
462          struct anon_vma *anon_vma;      /* Serialized by page_table_lock */
...
483  } __randomize_layout;
Listing 7-1: include/linux/mm_types.h: struct vm_area_struct anon_vma fields
```

### 检查每个字段：-

### - anon_vma_chain – 此字段作为列表的头部，该列表包含与此 VMA 相关的 AVC 对象，并通过 same_vma 字段链接。

- anon_vma – 此字段指向 anon_vma 对象，新缺页异常引入的匿名页簇将被映射到该对象，该对象被称为其活动 VMA。重要的是——如果尚未有任何页簇被缺页异常引入，此字段将为 NULL。

#### 7.0.4.2 struct anon_vma 现在检查 struct anon_vma，这是核心匿名反向映射数据结构：-

```text
17  /*
18   * The anon_vma heads a list of private "related" vmas, to scan if
19   * an anonymous page pointing to this anon_vma needs to be unmapped:
20   * the vmas on the list will be related by forking, or by splitting.
21   *
22   * Since vmas come and go as they are split and merged (particularly
23   * in mprotect), the mapping field of an anonymous page cannot point
24   * directly to a vma: instead it points to an anon_vma, on whose list
25   * the related vmas can be easily linked or unlinked.
26   *
27   * After unlinking the last vma on the list, we must garbage collect
28   * the anon_vma object itself: we're guaranteed no page can be
29   * pointing to this anon_vma once its vma list is empty.
30   */
31  struct anon_vma {
32          struct anon_vma *root;          /* Root of this anon_vma tree */
33          struct rw_semaphore rwsem;      /* W: modification, R: walking the
list */
34           /*
35           * The refcount is taken on an anon_vma when there is no
36           * guarantee that the vma of page tables will exist for
37           * the duration of the operation. A caller that takes
38           * the reference is responsible for clearing up the
39           * anon_vma if they are the last user on release
40            */
41          atomic_t refcount;
42
43           /*
44           * Count of child anon_vmas. Equals to the count of all anon_vmas that
```

<!-- page: 462 -->

```text
45           * have ->parent pointing to this one, including itself.
46            *
47           * This counter is used for making decision about reusing anon_vma
48           * instead of forking new one. See comments in function anon_vma_clone
.
49            */
50          unsigned long num_children;
51          /* Count of VMAs whose ->anon_vma pointer points to this object. */
52          unsigned long num_active_vmas;
53
54          struct anon_vma *parent;        /* Parent of this anon_vma */
55
56           /*
57           * NOTE: the LSB of the rb_root.rb_node is set by
58           * mm_take_all_locks() _after_ taking the above lock. So the
59           * rb_root must only be read/written after taking the above lock
60           * to be sure to see a valid next pointer. The LSB bit itself
61           * is serialized by a system wide lock only visible to
62           * mm_take_all_locks() (mm_all_locks_mutex).
63            */
64
65          /* Interval tree of private "related" vmas */
66          struct rb_root_cached rb_root;
67  };
Listing 7-2: include/linux/rmap.h: struct anon_vma
```

### 检查每个字段：

- root – 指向位于拥有此 anon_vma 的进程之上的所有 fork 进程顶部的 struct anon_vma 对象。这主要用于在所有 fork 对象之间共享根对象的 rwsem 锁。

- rwsem – 一个用于同步访问所有 anon_vma 对象以及包含在 struct anon_vma_chain 对象中的 rb 节点的读写信号量。请注意，我们不是在 anon_vma 粒度上进行加锁，而是通过仅锁定根 anon_vma 对象（即由 root 字段引用的所有 fork 的最终父级，anon_vma 位于其下）来锁定整个 anon_vma 树。作为一个读写信号量，读锁相对于其他读锁是非独占的，但写锁是独占的。此锁通常通过 anon_vma_lock_read() 和 anon_vma_lock_write() 获取，并通过 anon_vma_unlock_read() 和 anon_vma_unlock_write() 释放。还有一个读取的尝试变体 – anon_vma_trylock_read()。

- refcount – 一个原子引用计数，表示此对象被引用的次数。由 get_anon_vma() 递增，由 put_anon_vma() 递减（后者执行繁重的工作

<!-- page: 463 -->

### __put_anon_vma())。此外，它还会在内部反向映射函数中被直接操作。

- num_children – 统计其 parent 字段指向此 anon_vma 的 anon_vma 对象的数量。与 num_active_vmas 一起使用，以确定 anon_vma 对象是否可以在 anon_vma_clone() 中重用。

- num_active_vmas – 统计其 anon_vma 字段指向此对象的 VMA 的数量。与 num_children 配合使用，以允许重用 anon_vma 对象。

- parent – 指向 fork 出当前进程的父进程的 anon_vma 对象。用于维护正确的 num_children 计数，在 anon_vma_fork() 中递增，在 unlink_anon_vmas() 中递减。

- rb_root – 红黑区间树的根，该树通过 anon_vma_chain 节点将 anon_vma 对象与映射了引用该对象的页簇的 VMA 连接起来。区间树以页簇的 index 字段为键，对于匿名内存，该字段被设置为最初映射地址的虚拟页偏移量*（通过 __page_set_anon_rmap() 设置）。每个 VMA 在其 vm_pgoff 字段中指定其起始虚拟页偏移量。同一区间范围内可能存在多个 VMA（例如 fork 出的进程的 VMA），不同的 VMA 可以映射到不同的虚拟页偏移量（例如分裂的 VMA），或者两者兼有。

#### 7.0.4.3 struct anon_vma_chain 检查 struct anon_vma_chain 对象：

```text
69  /*
70   * The copy-on-write semantics of fork mean that an anon_vma
71   * can become associated with multiple processes. Furthermore,
72   * each child process will have its own anon_vma, where new
73   * pages for that process are instantiated.
74   *
75   * This structure allows us to find the anon_vmas associated
76   * with a VMA, or the VMAs associated with an anon_vma.
77   * The "same_vma" list contains the anon_vma_chains linking
78   * all the anon_vmas associated with this VMA.
79   * The "rb" field indexes on an interval tree the anon_vma_chains
80   * which link all the VMAs associated with this anon_vma.
81   */
82  struct anon_vma_chain {
83          struct vm_area_struct *vma;
84          struct anon_vma *anon_vma;
85          struct list_head same_vma;   /* locked by mmap_lock & page_table_lock
*/
```

*. 如果 mremap() 移动 VMA，它会保留原始的虚拟页偏移量。有关此问题的详细讨论，请参见第 8.2.3 节。

<!-- page: 464 -->

```text
86          struct rb_node rb;                      /* locked by anon_vma->rwsem
*/
87          unsigned long rb_subtree_last;
88  #ifdef CONFIG_DEBUG_VM_RB
89          unsigned long cached_vma_start, cached_vma_last;
90  #endif
91  };
Listing 7-3: include/linux/rmap.h: struct anon_vma_chain
```

检查每个字段：

- vma – 这是 struct vm_area_struct (VMA) 对象，此对象将其链接到一个 anon_vma 对象。

- anon_vma – 被链接到 VMA 的 struct anon_vma 对象。

- same_vma – struct list_head 对象，它是连接此对象到拥有它的 VMA 对象中的 anon_vma_chain 字段以及列表中其他 struct anon_vma_chain 对象的节点。

- rb – 红黑区间树的节点，其根位于相关 struct anon_vma 的 rb_root 字段中。

- rb_subtree_last – 存储此子树中元素区间的最大排他上界。这是区间树实现所需的字段（有关实现细节，请参见 include/linux/interval_tree_generic.h 和 mm/interval_tree.c）。

- cached_vma_start – 由 VM 红黑树调试功能（由 CONFIG_DEBUG_VM_RB 标志设置）使用，以确保所引用 VMA 起始处的虚拟页偏移量是正确的。

- cached_vma_last – 由相同的调试功能使用，以确保所引用 VMA 结束处的虚拟页偏移量是正确的。

### 7.0.5 匿名反向映射初始化

既然我们已经检查了反向映射的工作方式以及底层支持匿名反向映射的类型，让我们考虑一下它们最初是如何初始化的。

每个 struct vm_area_struct (VMA) 在其 anon_vma 字段中引用了 struct anon_vma 对象，新分配的匿名页簇将被映射到该对象。重要的是，该字段默认设置为 NULL，只有当匿名内存被缺页异常调入且需要 anon_vma 时才会被填充。

anon_vma 对象的初始设置是在 anon_vma_prepare() 中执行的，该函数由调入匿名页的函数调用，即 do_anonymous_page()、wp_page_copy()、do_cow_fault() 以及栈扩展函数 expand_downwards() 和 expand_upwards()（它也被大页和迁移函数调用，但这些超出了本文范围），如清单 7-4 所示。

```text
154  static inline int anon_vma_prepare(struct vm_area_struct *vma)
```

<!-- page: 465 -->

```text
155  {
156          if (likely(vma->anon_vma))
157                  return 0;
158
159          return __anon_vma_prepare(vma);
160  }
Listing 7-4: include/linux/rmap.h: anon_vma_prepare()
```

此函数被无条件调用，并且仅当不存在 anon_vma 对象时才实际执行 anon_vma 对象的分配和初始化，这是在 __anon_vma_prepare() 中完成的，如清单 7-5 所示。

```text
159  /**
160   * __anon_vma_prepare - attach an anon_vma to a memory region
161   * @vma: the memory region in question
162   *
163   * This makes sure the memory mapping described by 'vma' has
164   * an 'anon_vma' attached to it, so that we can associate the
165   * anonymous pages mapped into it with that anon_vma.
166   *
167   * The common case will be that we already have one, which
168   * is handled inline by anon_vma_prepare(). But if
169   * not we either need to find an adjacent mapping that we
170   * can re-use the anon_vma from (very common when the only
171   * reason for splitting a vma has been mprotect()), or we
172   * allocate a new one.
173   *
174   * Anon-vma allocations are very subtle, because we may have
175   * optimistically looked up an anon_vma in folio_lock_anon_vma_read()
176   * and that may actually touch the rwsem even in the newly
177   * allocated vma (it depends on RCU to make sure that the
178   * anon_vma isn't actually destroyed).
179   *
180   * As a result, we need to do proper anon_vma locking even
181   * for the new allocation. At the same time, we do not want
182   * to do any locking for the common case of already having
183   * an anon_vma.
184   *
185   * This must be called with the mmap_lock held for reading.
186   */
187  int __anon_vma_prepare(struct vm_area_struct *vma)
188  {
189          struct mm_struct *mm = vma->vm_mm;
190          struct anon_vma *anon_vma, *allocated;
191          struct anon_vma_chain *avc;
192
193          might_sleep();
194
```

<!-- page: 466 -->

```text
195          avc = anon_vma_chain_alloc(GFP_KERNEL);
196          if (!avc)
197                  goto out_enomem;
198
199          anon_vma = find_mergeable_anon_vma(vma);
200          allocated = NULL;
201          if (!anon_vma) {
202                  anon_vma = anon_vma_alloc();
203                  if (unlikely(!anon_vma))
204                          goto out_enomem_free_avc;
205                  anon_vma->num_children++; /* self-parent link for new root */
206                  allocated = anon_vma;
207           }
208
209          anon_vma_lock_write(anon_vma);
210          /* page_table_lock to protect against threads */
211          spin_lock(&mm->page_table_lock);
212          if (likely(!vma->anon_vma)) {
213                  vma->anon_vma = anon_vma;
214                  anon_vma_chain_link(vma, avc, anon_vma);
215                    anon_vma->num_active_vmas++;
216                  allocated = NULL;
217                  avc = NULL;
218           }
219          spin_unlock(&mm->page_table_lock);
220          anon_vma_unlock_write(anon_vma);
221
222          if (unlikely(allocated))
223                  put_anon_vma(allocated);
224          if (unlikely(avc))
225                  anon_vma_chain_free(avc);
226
227          return 0;
228
229   out_enomem_free_avc:
230          anon_vma_chain_free(avc);
231   out_enomem:
232          return -ENOMEM;
233  }
Listing 7-5: mm/rmap.c: __anon_vma_prepare()
```

这里有很多内容需要解析，因此让我们首先看看我们实际上是如何执行 `struct anon_vma` 和 `struct anon_vma_chain` 对象的分配的。

我们首先分配与候选 `anon_vma` 关联的 `struct anon_vma_chain` 对象。请注意，我们之所以执行此操作，是因为

<!-- page: 467 -->

VMA 没有指向的 `anon_vma`，因此我们可能不需要分配一个新的 `anon_vma`，而是可能能够重用现有的一个。

然而，无论如何，我们绝对需要分配一个新的 `anon_vma_chain`，因为它代表 VMA 和 `anon_vma` 之间的连接。我们在 `anon_vma_chain_alloc()` 中执行此操作，如清单 7-6 所示。

```text
139  static inline struct anon_vma_chain *anon_vma_chain_alloc(gfp_t gfp)
140  {
141          return kmem_cache_alloc(anon_vma_chain_cachep, gfp);
142  }
Listing 7-6: mm/rmap.c: anon_vma_chain_alloc()
```

实际的分配由 slab 函数 `kmem_cache_alloc()` 执行。我们将在 slab 章节中详细介绍这一点，但从根本上说，该函数允许高效地分配特定类型的对象。

### 在这种情况下，我们使用 `anon_vma_chain_cachep` 对象作为模板，该对象在 `anon_vma_init()` 早期进行初始化。

```text
We free anon_vma_chain objects via anon_vma_chain_free() as shown in List-
ing 7-7.
144  static void anon_vma_chain_free(struct anon_vma_chain *anon_vma_chain)
145  {
146          kmem_cache_free(anon_vma_chain_cachep, anon_vma_chain);
147  }
Listing 7-7: mm/rmap.c: anon_vma_chain_free()
```

它简单地调用标准的 slab 释放函数 `kmem_cache_free()`。现在转向通过 `anon_vma_alloc()` 分配 `anon_vma` 对象，如清单 7-8 所示。

```text
89  static inline struct anon_vma *anon_vma_alloc(void)
90  {
91          struct anon_vma *anon_vma;
92
93          anon_vma = kmem_cache_alloc(anon_vma_cachep, GFP_KERNEL);
94          if (anon_vma) {
95                  atomic_set(&anon_vma->refcount, 1);
96                  anon_vma->num_children = 0;
97                  anon_vma->num_active_vmas = 0;
98                  anon_vma->parent = anon_vma;
99                    /*
100                   * Initialise the anon_vma root to point to itself. If called
101                   * from fork, the root will be reset to the parents anon_vma.
102                     */
103                  anon_vma->root = anon_vma;
104           }
105
```

<!-- page: 468 -->

```text
106          return anon_vma;
107  }
Listing 7-8: mm/rmap.c: anon_vma_alloc()
```

同样，我们使用 `kmem_cache_alloc()` 来分配实际对象，这次使用的是 `anon_vma_cachep` slab 缓存对象。与 `anon_vma_chain` 分配的一个区别是，这里设置为在分配时调用构造函数 `anon_vma_ctor()`，如清单 7-9 所示。

```text
450  static void anon_vma_ctor(void *data)
451  {
452          struct anon_vma *anon_vma = data;
453
454          init_rwsem(&anon_vma->rwsem);
455          atomic_set(&anon_vma->refcount, 0);
456          anon_vma->rb_root = RB_ROOT_CACHED;
457  }
Listing 7-9: mm/rmap.c: anon_vma_ctor()
```

因此，考虑到这一点以及 `anon_vma_alloc()`，在初始化时，`struct anon_vma` 对象被初始化，使其字段初始化如下：

- root – 设置为指向自身。这是必需的，因为所有在 `rwsem` 上执行的锁定都在 `anon_vma` 树的根处执行，因此如果树仅由一个 `anon_vma` 组成（如首次初始化时的情况），我们必须锁定自身。此外，当交换回或迁移时（有关此内容的更多信息，请参见第 7.0.12 节），它用于将所有非独占映射的页簇分配给 `anon_vma` 树的根。

- rwsem – 通过 `init_rwsem()` 初始化为未锁定状态。

- refcount – 在缓存内分配时，它被原子地初始化为零，然而当此对象在 `anon_vma_alloc()` 中从缓存获取时，它被原子地设置为 1，因为根据定义，分配它意味着我们保持对它的引用。

- num_children – 我们最初将其设置为零，但作为 `__anon_vma_prepare()` 的一部分，我们将其递增为 1。我们这样做是因为在准备阶段，我们不知道是否可以合并现有的 `anon_vma`，因此最初将其设置为零并在准备时递增更为通用。

- num_active_vmas – 同样在分配时设置为零，但在 `__anon_vma_prepare()` 中当 VMA 指向它时递增。

- parent – 类似于 root，这被设置为指向 `anon_vma` 对象本身。此字段用于更新分叉的 `anon_vma` 的父级的子计数，由于我们将单个 `anon_vma` 作为根，因此逻辑上也是其自身。

- rb_root – 这通过将其设置为由 `RB_ROOT_CACHED` 定义的空默认状态来初始化，就像内核中的任何红黑树一样。

<!-- page: 469 -->

### 7.0.6 重用相邻 VMA 的 anon_vma 对象

回到 __anon_vma_prepare()（见清单 7-5），我们可以看到，我们尝试将该 VMA 与现有的 struct anon_vma 对象的使用进行合并——因为我们通过匿名映射页簇最初映射的虚拟页偏移量（而非文件映射的文件页偏移量）进行索引，该偏移量进而用于在以 rb_root 为根的区间树中查找 VMA，因此一个 anon_vma 可以轻松地引用多个 VMA，从而使得具有相同属性的相邻虚拟映射之间的合并非常可行。

理论上，我们可以根据虚拟页偏移量合并其他兼容的 anon_vma 对象（我们将在下文讨论什么构成兼容的 anon_vma 对象），但这样做会耗时，而且 mremap() 在移动页面时保留原始虚拟页偏移量这一事实使情况更加复杂（有关 mremap() 的深入讨论，请参见第 8.2.3 节）。

因此，为了最小化内核开销，我们确实尝试这样做，该过程在清单 7-10 所示的 find_mergeable_anon_vma() 中执行。

```text
1268 /*
1269   * find_mergeable_anon_vma is used by anon_vma_prepare, to check
1270   * neighbouring vmas for a suitable anon_vma, before it goes off
1271   * to allocate a new anon_vma.  It checks because a repetitive
1272   * sequence of mprotects and faults may otherwise lead to distinct
1273   * anon_vmas being allocated, preventing vma merge in subsequent
1274   * mprotect.
1275   */
1276 struct anon_vma *find_mergeable_anon_vma(struct vm_area_struct *vma)
1277 {
1278          struct anon_vma *anon_vma = NULL;
1279
1280          /* Try next first. */
1281          if (vma->vm_next) {
1282                  anon_vma = reusable_anon_vma(vma->vm_next, vma, vma->vm_next);
1283                  if (anon_vma)
1284                          return anon_vma;
1285           }
1286
1287          /* Try prev next. */
1288          if (vma->vm_prev)
1289                  anon_vma = reusable_anon_vma(vma->vm_prev, vma->vm_prev, vma);
1290
1291           /*
1292           * We might reach here with anon_vma == NULL if we can't find
1293           * any reusable anon_vma.
1294           * There's no absolute need to look only at touching neighbours:
1295           * we could search further afield for "compatible" anon_vmas.
1296           * But it would probably just be a waste of time searching,
1297           * or lead to too many vmas hanging off the same anon_vma.
1298           * We're trying to allow mprotect remerging later on,
```

<!-- page: 470 -->

```text
1299           * not trying to minimize memory used for anon_vmas.
1300            */
1301          return anon_vma;
1302 }
Listing 7-10: mm/mmap.c: find_mergeable_anon_vma()
```

这仅仅是尝试确定前一个或后一个 VMA 是否具有兼容的 VMA。如果是，则返回其 struct anon_vma 对象，以便使用它而不是新分配的对象。

### 我们通过 reusable_anon_vma() 测试什么构成可合并 anon_vma 的 VMA，如清单 7-11 所示。

```text
1235 /*
1236   * Do some basic sanity checking to see if we can re-use the anon_vma
1237   * from 'old'. The 'a'/'b' vma's are in VM order - one of them will be
1238   * the same as 'old', the other will be the new one that is trying
1239   * to share the anon_vma.
1240   *
1241   * NOTE! This runs with mmap_lock held for reading, so it is possible that
1242   * the anon_vma of 'old' is concurrently in the process of being set up
1243   * by another page fault trying to merge _that_. But that's ok: if it
1244   * is being set up, that automatically means that it will be a singleton
1245   * acceptable for merging, so we can do all of this optimistically. But
1246   * we do that READ_ONCE() to make sure that we never re-load the pointer.
1247   *
1248   * IOW: that the "list_is_singular()" test on the anon_vma_chain only
1249   * matters for the 'stable anon_vma' case (ie the thing we want to avoid
1250   * is to return an anon_vma that is "complex" due to having gone through
1251   * a fork).
1252   *
1253   * We also make sure that the two vma's are compatible (adjacent,
1254   * and with the same memory policies). That's all stable, even with just
1255   * a read lock on the mmap_lock.
1256   */
1257 static struct anon_vma *reusable_anon_vma(struct vm_area_struct *old, struct
vm_area_struct *a, struct vm_area_struct *b)
1258 {
1259          if (anon_vma_compatible(a, b)) {
1260                  struct anon_vma *anon_vma = READ_ONCE(old->anon_vma);
1261
1262                  if (anon_vma && list_is_singular(&old->anon_vma_chain))
1263                          return anon_vma;
1264           }
1265          return NULL;
1266 }
Listing 7-11: mm/mmap.c: reusable_anon_vma()
```

<!-- page: 471 -->

基本检查是通过 anon_vma_compatible() 执行的，我们将在下文对其进行考察，但请注意，我们还要求候选 anon_vma 在其 struct vm_area_struct->anon_vma_chain 列表中仅有一个条目，即它不是源自 fork 的 VMA。为了简单起见，我们将此条件与 anon_vma_compatible() 施加的条件合并，如清单 7-12 所示。

```text
1213 /*
1214   * Rough compatibility check to quickly see if it's even worth looking
1215   * at sharing an anon_vma.
1216   *
1217   * They need to have the same vm_file, and the flags can only differ
1218   * in things that mprotect may change.
1219   *
1220   * NOTE! The fact that we share an anon_vma doesn't _have_ to mean that
1221   * we can merge the two vma's. For example, we refuse to merge a vma if
1222   * there is a vm_ops->close() function, because that indicates that the
1223   * driver is doing some kind of reference counting. But that doesn't
1224   * really matter for the anon_vma sharing case.
1225   */
1226 static int anon_vma_compatible(struct vm_area_struct *a, struct vm_area_struct
*b)
1227 {
1228          return a->vm_end == b->vm_start &&
1229                  mpol_equal(vma_policy(a), vma_policy(b)) &&
1230                  a->vm_file == b->vm_file &&
1231                  !((a->vm_flags ^ b->vm_flags) & ~(VM_ACCESS_FLAGS |
VM_SOFTDIRTY)) &&
1232                  b->vm_pgoff == a->vm_pgoff + ((b->vm_start - a->vm_start) >>
PAGE_SHIFT);
1233 }
Listing 7-12: mm/mmap.c: anon_vma_compatible()
```

总体而言，reusable_anon_vma() 和 anon_vma_compatible() 施加了以下条件，以便两个 VMA 被视为 struct anon_vma 可合并（指定前一个 VMA 为 A，后一个 VMA 为 B：

### 1. A 的虚拟映射（virtual mapping）的结束地址必须恰好等于 B 的开始地址，即这两个虚拟内存区域（VMA）必须是相邻的。

2. 两个 VMA 的 NUMA 内存策略必须等效。这通过 mpol_equal() 进行检查。这超出了本章的范围，但有关内存策略的更多信息，请参阅 NUMA 章节。

3. A 和 B 都必须具有等效的 vm_file —— 要么两者都是匿名的，要么两者都是映射同一文件的 MAP_PRIVATE 映射（简单的文件映射在此处不适用，因为它不会拥有 anon_vma 对象）。

<!-- page: 472 -->

4. A 和 B 的 VMA 标志必须完全相同，除了基本访问标志 VM_ACCESS_FLAGS（包括 VM_READ、VM_WRITE 和 VM_EXEC）。从匿名页簇反向映射的角度来看，由页表映射建立的访问权限以及不同的访问权限需要不同的 VMA 这一事实都是无关紧要的。此外，VM_SOFTDIRTY 标志被忽略，因为它是一个纯粹的信息性标志，并不表示 VMA 行为的实际差异。

5. 后一个 VMA 的 vm_pgoff 必须等于前一个 VMA 的 vm_pgoff 加上它们 vm_start 字段之间的差值，换句话说，如果映射了文件，则后一个 VMA 在文件中的偏移量必须恰好是前一个 VMA 结束的位置。如果 VMA 是匿名的，则这等价于它们立即相邻。

6. 已经映射到该 anon_vma 的相邻 VMA 的 anon_vma_chain 列表长度不得大于一，即它不得是继承自父进程此映射的分叉子进程的一部分。

更仔细地看这个最终要求——这是在提交 d0e9fe1758f2: Simplify and comment on anon_vma re-use for anon_vma_prepare 中由 Linus 引入的，旨在简化当 struct anon_vma 对象被映射时的 VMA 合并。

这建立了一个不变量：如果两个 VMA 在其 anon_vma 字段中指定了相同的 anon_vma 对象，那么它们在意义上将具有相同的 struct anon_vma_chain，即它们将拥有一个单一的 AVC，该 AVC 将相同的 anon_vma 链接到它们自身。

由于内核已经建立了标准，即只有当每个 VMA 指向同一个对象（通过 is_mergeable_anon_vma()）时，具有关联 anon_vma 对象的 VMA 才可以合并，因此添加额外的标准——除非指向它的 VMA 没有到父级 anon_vma 对象的映射，否则不能重用 anon_vma——使得合并变得容易——我们只需将正在移除的 VMA 从其 anon_vma 中解链即可（在 anon_vma_merge() 中）。

如果没有这个标准，我们就必须仔细检查并移动任何到父级 anon_vma 对象的映射，并在整个过程中非常小心地处理锁。

请注意，还有另一个地方我们可以重用 anon_vma 对象——在 anon_vma_clone() 中克隆现有 VMA 的 anon_vma 结构时。我们将在下文讨论这一点。

### 7.0.7 连接 anon_vma 对象

```text
We connect a struct anon_vma object to a struct vm_area_struct (VMA) object
via anon_vma_chain_link():-
149  static void anon_vma_chain_link(struct vm_area_struct *vma,
150                                  struct anon_vma_chain *avc,
151                                  struct anon_vma *anon_vma)
152  {
153          avc->vma = vma;
```

<!-- page: 473 -->

```text
154          avc->anon_vma = anon_vma;
155          list_add(&avc->same_vma, &vma->anon_vma_chain);
156          anon_vma_interval_tree_insert(avc, &anon_vma->rb_root);
157  }
Listing 7-13: mm/rmap.c: anon_vma_chain_link()
```

这是一个便利函数，它将 AVC 的 vma 和 anon_vma 字段分配给它所链接的 anon_vma 和 VMA，通过 list_add() 将 AVC 添加到 VMA 的 anon_vma_chain 列表的前部，并通过 anon_vma_interval_tree_insert() 将其添加到以 rb_root 为根的 anon_vma 的区间树中。

请注意，__anon_vma_prepare() 调用此函数以连接新分配的 anon_vma 和 struct anon_vma_chain，此外还有其他一些调用者。

### 7.0.8 克隆 anon_vma 对象

这看起来可能令人惊讶，但用于拆分和分叉 struct anon_vma 结构的基本函数是克隆现有 VMA 到 anon_vma 对象的连接。

然而，你越想越觉得这很有道理——如果存在多个到 anon_vma 对象的连接，这意味着 VMA 已经被分叉，因此无论如何都必须保持所有现有的此类连接。

在拆分 VMA 时，我们共享现有的 anon_vma，因此必须为新生成的拆分 VMA 保持该连接（见图 7-3），而在分叉时，我们当然会在为我们的子 VMA 添加用于写时复制（CoW）页的新 anon_vma 之前，导入到父级的连接。

### 此克隆操作在 anon_vma_clone() 中执行，如清单 7-14 所示。

```text
261  /*
262   * Attach the anon_vmas from src to dst.
263   * Returns 0 on success, -ENOMEM on failure.
264   *
265   * anon_vma_clone() is called by __vma_adjust(), __split_vma(), copy_vma() and
266   * anon_vma_fork(). The first three want an exact copy of src, while the last
267   * one, anon_vma_fork(), may try to reuse an existing anon_vma to prevent
268   * endless growth of anon_vma. Since dst->anon_vma is set to NULL before call,
269   * we can identify this case by checking (!dst->anon_vma && src->anon_vma).
270   *
271   * If (!dst->anon_vma && src->anon_vma) is true, this function tries to find
272   * and reuse existing anon_vma which has no vmas and only one child anon_vma.
273   * This prevents degradation of anon_vma hierarchy to endless linear chain in
274   * case of constantly forking task. On the other hand, an anon_vma with more
275   * than one child isn't reused even if there was no alive vma, thus rmap
276   * walker has a good chance of avoiding scanning the whole hierarchy when it
277   * searches where page is mapped.
278   */
279  int anon_vma_clone(struct vm_area_struct *dst, struct vm_area_struct *src)
```

<!-- page: 474 -->

```text
280  {
281          struct anon_vma_chain *avc, *pavc;
282          struct anon_vma *root = NULL;
283
284          list_for_each_entry_reverse(pavc, &src->anon_vma_chain, same_vma) {
285                  struct anon_vma *anon_vma;
286
287                  avc = anon_vma_chain_alloc(GFP_NOWAIT | __GFP_NOWARN);
288                  if (unlikely(!avc)) {
289                          unlock_anon_vma_root(root);
290                          root = NULL;
291                          avc = anon_vma_chain_alloc(GFP_KERNEL);
292                          if (!avc)
293                                  goto enomem_failure;
294                    }
295                  anon_vma = pavc->anon_vma;
296                  root = lock_anon_vma_root(root, anon_vma);
297                  anon_vma_chain_link(dst, avc, anon_vma);
298
299                    /*
300                   * Reuse existing anon_vma if it has no vma and only one
301                   * anon_vma child.
302                     *
303                   * Root anon_vma is never reused:
304                   * it has self-parent reference and at least one child.
305                     */
306                  if (!dst->anon_vma && src->anon_vma &&
307                      anon_vma->num_children < 2 &&
308                      anon_vma->num_active_vmas == 0)
309                          dst->anon_vma = anon_vma;
310           }
311          if (dst->anon_vma)
312                    dst->anon_vma->num_active_vmas++;
313          unlock_anon_vma_root(root);
314          return 0;
315
316   enomem_failure:
317           /*
318           * dst->anon_vma is dropped here otherwise its degree can be
incorrectly
319           * decremented in unlink_anon_vmas().
320           * We can safely do this because callers of anon_vma_clone() don't
care
321           * about dst->anon_vma if anon_vma_clone() failed.
322            */
323          dst->anon_vma = NULL;
324          unlink_anon_vmas(dst);
```

<!-- page: 475 -->

```text
325          return -ENOMEM;
326  }
Listing 7-14: mm/rmap.c: anon_vma_clone()
```

此函数获取现有 struct vm_area_struct (VMA) 对 struct anon_vma 对象的链接，并为其创建副本。它通过以反向顺序遍历源 VMA 的 anon_vma_chain 列表*，分配一个新的 AVC，并通过 anon_vma_chain_link() 将它们链接到源 VMA 所链接的每个 anon_vma 对象以及目标 VMA 来实现这一点。

在遍历过程中，我们通过 lock_anon_vma_root() 获取相应的根 struct anon_vma 锁，这是一个便捷函数，如果链接的 anon_vma 位于不同的树中，它会解锁并重新加锁。

如果此函数在 fork 期间被调用，则目标 anon_vma 的 anon_vma 字段将为 NULL，这用于执行特定的 fork 逻辑和非 fork 逻辑。

如果克隆操作不是由缺页异常引起的（即目标 VMA 已经分配了一个 struct anon_vma 对象），其 num_active_vmas 字段会递增，因为克隆现有 VMA 的 anon_vma 结构表明我们正在为目标 anon_vma 分配一个新的 VMA。

anon_vma_clone() 被 __vma_adjust() 使用——该函数在调整 VMA（包括合并它们）时被调用；被 __split_vma() 使用——该函数在拆分 VMA 时被调用；被 copy_vma() 使用——该函数在执行 mremap() 操作时被调用；最后，当 VMA 正在被 fork 时，被 anon_vma_fork() 使用。

### 7.0.9 在 fork 时重用 anon_vma 对象

类似于 7.0.6 节中讨论的 __anon_vma_prepare()，anon_vma_clone() 在执行 fork 时，尽可能尝试重用现有的 anon_vma 对象。

我们首先通过检查目标 VMA 是否未设置 anon_vma 来确定这是一个 fork 操作，然后检查以下标准：

1. 存在源 anon_vma。

2. 它有一个或没有子节点（即它不是已经 fork 过的 anon_vma 树的根）。

3. 至关重要的一点是——它的 num_active_vmas 设置为零——即它是一个僵尸对象，没有任何 VMA 指向它。

在什么情况下会发生这种情况？如果一个进程反复 fork，而每个子进程都快速退出（从而每个都调用 unlink_anon_vmas()），它们会留下空的 anon_vma 对象，这些对象仅仅指向子 AVC 对象，从而导致 anon_vma 对象不必要的增长。

*. 之所以以反向顺序遍历，是因为较新的 struct anon_vma_chain 对象被追加到该列表的前端而不是后端，并且当我们将这些对象添加到目标 VMA 的列表时，我们是追加到前端的，因此为了保持相同的顺序，我们必须反向遍历。

<!-- page: 476 -->

### 7.0.10 Fork anon_vma 对象

Fork 是任何 Unix 系统中的关键操作之一，其中一个进程从“父”进程克隆为“子”进程，后者仅利用写时复制语义来映射父进程的内存，从而高效地实现这一点。

在 fork 进程时，调用 dup_mmap() 来执行所有现有内存映射的复制。这进而调用 anon_vma_fork() 来执行与 anon_vma 对象相关的 fork 操作，如清单 7-15 所示。

```text
328  /*
329   * Attach vma to its own anon_vma, as well as to the anon_vmas that
330   * the corresponding VMA in the parent process is attached to.
331   * Returns 0 on success, non-zero on failure.
332   */
333  int anon_vma_fork(struct vm_area_struct *vma, struct vm_area_struct *pvma)
334  {
335          struct anon_vma_chain *avc;
336          struct anon_vma *anon_vma;
337          int error;
338
339          /* Don't bother if the parent process has no anon_vma here. */
340          if (!pvma->anon_vma)
341                  return 0;
342
343          /* Drop inherited anon_vma, we'll reuse existing or allocate new. */
344          vma->anon_vma = NULL;
345
346           /*
347           * First, attach the new VMA to the parent VMA's anon_vmas,
348           * so rmap can find non-COWed pages in child processes.
349            */
350          error = anon_vma_clone(vma, pvma);
351          if (error)
352                  return error;
353
354          /* An existing anon_vma has been reused, all done then. */
355          if (vma->anon_vma)
356                  return 0;
357
358          /* Then add our own anon_vma. */
359          anon_vma = anon_vma_alloc();
360          if (!anon_vma)
361                  goto out_error;
362           anon_vma->num_active_vmas++;
363          avc = anon_vma_chain_alloc(GFP_KERNEL);
364          if (!avc)
365                  goto out_error_free_anon_vma;
366
```

<!-- page: 477 -->

```text
367           /*
368           * The root anon_vma's rwsem is the lock actually used when we
369           * lock any of the anon_vmas in this anon_vma tree.
370            */
371          anon_vma->root = pvma->anon_vma->root;
372          anon_vma->parent = pvma->anon_vma;
373           /*
374           * With refcounts, an anon_vma can stay around longer than the
375           * process it belongs to. The root anon_vma needs to be pinned until
376           * this anon_vma is freed, because the lock lives in the root.
377            */
378          get_anon_vma(anon_vma->root);
379          /* Mark this anon_vma as the one where our new (COWed) pages go. */
380          vma->anon_vma = anon_vma;
381          anon_vma_lock_write(anon_vma);
382          anon_vma_chain_link(vma, avc, anon_vma);
383           anon_vma->parent->num_children++;
384          anon_vma_unlock_write(anon_vma);
385
386          return 0;
387
388   out_error_free_anon_vma:
389          put_anon_vma(anon_vma);
390   out_error:
391          unlink_anon_vmas(vma);
392          return -ENOMEM;
393  }
Listing 7-15: mm/rmap.c: anon_vma_fork()
```

这首先检查现有的 VMA 是否指向一个 struct anon_vma 对象——如果没有，则无需执行任何操作。

### 否则，该函数会：

### 1. 调用上述描述的 anon_vma_clone() 函数，以克隆其父进程 anon_vma 对象的链接。

### 2. 检查是否复用了 anon_vma – 如果是，该函数返回。

```text
3. If not, allocates a new one via anon_vma_alloc() and a
struct anon_vma_chain object via anon_vma_chain_alloc().
```

4. 根据父进程 anon_vma 的根确定新 anon_vma 的根，并设置其父节点，然后对根 anon_vma 获取一个额外的引用。

5. 将此 VMA 指向新分配的 anon_vma 作为新的写时复制目标，并通过 anon_vma_chain_link() 将所有内容链接在一起。

当在 do_wp_page() 中解除页的写时复制状态时，它要么通过 page_add_new_anon_rmap() 创建一个新的 anon_vma 映射，要么如果该页现在由单个进程独占，则通过

<!-- page: 478 -->

page_move_anon_rmap() 将该页从父 anon_vma 中移动。我们将在下文第 7.0.12 节中检查此操作以及其他页簇反向映射操作。

请注意，任何现有的共享页簇，无论是通过 page_add_anon_rmap() 换入还是迁移，都将指向根 anon_vma。有关更多详细信息，请再次参见下文第 7.0.12 节。

重要提示 – anon_vma 对象映射到 fork 出的子进程的 VMA 这一事实，并不一定意味着该 VMA 映射了它。子进程可能已经对该页簇执行了写时复制，实际上在任何时候，映射都可能从我们脚下消失。

反向映射的目的仅仅是找到可能存在映射的候选 VMA，我们在遍历反向映射时必须检查映射是否实际存在 – 我们在第 7.0.16 节中详细讨论如何做到这一点。

### 7.0.11 VMA 分裂与合并

有两个函数会发生 anon_vma 克隆 – __vma_adjust() 是用于修改 VMA 的核心函数，以及 __split_vma() 在 VMA 分裂时被调用（随后调用 __vma_adjust() 以处理 VMA 结构的变化）。

前者仅在例如 mprotect() 因更改 VMA 部分（例如一个区域可读/写，另一个区域只读）的保护属性而改变 VMA 边界，且其中一个部分需要导入另一个部分的 anon_vma 对象时才进行克隆。

后者在所有情况下都会克隆，因为它当然正在创建一个新的 struct vm_area_struct (VMA)，必须导入现有的 anon_vma 层次结构。

然而，需要澄清的是 – 当进行此类更改时，具体是什么在更改完成后更新 rb_root 区间树条目以指向正确的 AVC 对象？

答案是，这是在 __vma_adjust() 中执行的，该函数在对 VMA 的 vm_start、vm_end 和 vm_pgoff 字段（所有这些字段都被区间树用于确定映射到哪个 VMA）进行调整之前，如清单 7-16 所示，调用 anon_vma_interval_tree_pre_update_vma()。

```text
456  /*
457   * vma has some anon_vma assigned, and is already inserted on that
458   * anon_vma's interval trees.
459   *
460   * Before updating the vma's vm_start / vm_end / vm_pgoff fields, the
461   * vma must be removed from the anon_vma's interval trees using
462   * anon_vma_interval_tree_pre_update_vma().
463   *
464   * After the update, the vma will be reinserted using
465   * anon_vma_interval_tree_post_update_vma().
466   *
467   * The entire update must be protected by exclusive mmap_lock and by
468   * the root anon_vma's mutex.
```

<!-- page: 479 -->

```text
469   */
470  static inline void
471  anon_vma_interval_tree_pre_update_vma(struct vm_area_struct *vma)
472  {
473          struct anon_vma_chain *avc;
474
475          list_for_each_entry(avc, &vma->anon_vma_chain, same_vma)
476                  anon_vma_interval_tree_remove(avc, &avc->anon_vma->rb_root);
477  }
Listing 7-16: mm/mmap.c: anon_vma_interval_tree_pre_update_vma()
```

这简单地遍历所有链接到该 VMA 的 struct anon_vma 对象，并通过 anon_vma_interval_tree_remove() 移除所有对该 VMA 的引用。一旦调整完成，就会调用 anon_vma_interval_tree_post_update_vma() 将这些引用恢复到现在已修正的 VMA 区间中，如清单 7-17 所示。

```text
479  static inline void
480  anon_vma_interval_tree_post_update_vma(struct vm_area_struct *vma)
481  {
482          struct anon_vma_chain *avc;
483
484          list_for_each_entry(avc, &vma->anon_vma_chain, same_vma)
485                  anon_vma_interval_tree_insert(avc, &avc->anon_vma->rb_root);
486  }
Listing 7-17: mm/mmap.c: anon_vma_interval_tree_post_update_vma()
```

在 __vma_adjust() 中执行的另一个任务，当合并两个允许合并的 VMA 时（稍后会有更多说明），实际操作是通过 anon_vma_merge() 执行的，如第 7.0.6 节所述，它能够通过简单地移除被吸收 VMA 的 AVC 状态来执行此操作，如清单 7-18 所示。

```text
162  static inline void anon_vma_merge(struct vm_area_struct *vma,
163                                    struct vm_area_struct *next)
164  {
165          VM_BUG_ON_VMA(vma->anon_vma != next->anon_vma, vma);
166          unlink_anon_vmas(next);
167  }
Listing 7-18: include/linux/rmap.h: anon_vma_merge()
```

### 被吸收的 VMA 的 struct anon_vma 对象的移除由 unlink_anon_vmas() 执行，我们将在下文讨论。

实际的合并操作由 vma_merge() 执行，它最终通过 is_mergeable_anon_vma() 确定 anon_vma 对象是否可以合并，如清单 7-19 所示。

```text
1015 static inline int is_mergeable_anon_vma(struct anon_vma *anon_vma1,
```

<!-- page: 480 -->

```text
1016                                          struct anon_vma *anon_vma2,
1017                                          struct vm_area_struct *vma)
1018 {
1019           /*
1020           * The list_is_singular() test is to avoid merging VMA cloned from
1021           * parents. This can improve scalability caused by anon_vma lock.
1022            */
1023          if ((!anon_vma1 || !anon_vma2) && (!vma ||
1024                  list_is_singular(&vma->anon_vma_chain)))
1025                  return 1;
1026          return anon_vma1 == anon_vma2;
1027 }
Listing 7-19: mm/mmap.c: is_mergeable_anon_vma()
```

如果两个 VMA 都拥有 anon_vma 对象，那么测试很简单——它们必须都将新分配的页簇分配给同一个 anon_vma（即每个 VMA 的 anon_vma 字段必须指向同一个 anon_vma）。

如果其中任何一个缺少 anon_vma，那么测试就简化为确保该 VMA 不是 fork 的产物，因为将非 fork 的 VMA 指向 fork 的 anon_vma 会产生误导。

请注意，对 vma 是否为 NULL 的检查专门用于 vma_merge() 在检查前一个和后一个 VMA 是否可合并 anon_vma 时，在这种情况下该检查不相关。

### 7.0.12 页簇 anon_vma 操作

页簇链接到 struct anon_vma 的主要方式是通过 page_add_new_anon_rmap()。当页簇是新分配时调用此函数，因此无需过多关注现有的页簇状态：

```text
1249 /**
1250   * page_add_new_anon_rmap - add mapping to a new anonymous page
1251   * @page:       the page to add the mapping to
1252   * @vma:        the vm area in which the mapping is added
1253   * @address:    the user virtual address mapped
1254   *
1255   * If it's a compound page, it is accounted as a compound page. As the page
1256   * is new, it's assume to get mapped exclusively by a single process.
1257   *
1258   * Same as page_add_anon_rmap but must only be called on *new* pages.
1259   * This means the inc-and-test can be bypassed.
1260   * Page does not have to be locked.
1261   */
1262 void page_add_new_anon_rmap(struct page *page,
1263          struct vm_area_struct *vma, unsigned long address)
1264 {
1265          const bool compound = PageCompound(page);
```

<!-- page: 481 -->

```text
1266          int nr = compound ? thp_nr_pages(page) : 1;
1267
1268          VM_BUG_ON_VMA(address < vma->vm_start || address >= vma->vm_end, vma);
1269          __SetPageSwapBacked(page);
1270          if (compound) {
1271                  VM_BUG_ON_PAGE(!PageTransHuge(page), page);
1272                  /* increment count (starts at -1) */
1273                  atomic_set(compound_mapcount_ptr(page), 0);
1274                  atomic_set(compound_pincount_ptr(page), 0);
1275
1276                  __mod_lruvec_page_state(page, NR_ANON_THPS, nr);
1277          } else {
1278                  /* increment count (starts at -1) */
1279                  atomic_set(&page->_mapcount, 0);
1280           }
1281          __mod_lruvec_page_state(page, NR_ANON_MAPPED, nr);
1282          __page_set_anon_rmap(page, vma, address, 1);
1283 }
Listing 7-20: mm/rmap.c: page_add_new_anon_rmap()
```

这设置了 PG_swapbacked 页标志，因为该页簇现在被确立为匿名页；初始化关键的 _mapcount 字段（该字段在分配时初始化为 -1，因此将其设置为零表示递增，表明该页簇现在已被映射）；更新统计信息；并处理复合页簇的透明大页（Transparent Huge Page, THP）情况（有关此内容的更多信息，请参阅大页章节）。

最后，对 struct anon_vma 的实际分配在 __page_set_anon_rmap() 中执行，我们将稍后对此进行考察。

此函数由所有常规的缺页异常处理逻辑调用——当新的匿名页被调入时由 do_anonymous_page() 调用，当新的交换页被调入时由 do_swap_page() 调用，当需要为写时复制（CoW）映射复制页时由 wp_page_copy() 调用，在 fork 之后（且在执行 anon_vma_fork() 之后）由 copy_present_page() 调用，以及在 MAP_PRIVATE 文件后备映射被写时复制之后由 do_set_pte() 调用。

该函数还被迁移、大页、uprobe、交换文件和 userfaultfd() 逻辑引用，但对此的讨论超出了本节范围。

如果我们要向一个已经拥有映射的页簇添加新映射，则必须更加小心，如清单 7-21 所示。

```text
1188 /**
1189   * page_add_anon_rmap - add pte mapping to an anonymous page
1190   * @page:       the page to add the mapping to
1191   * @vma:        the vm area in which the mapping is added
1192   * @address:    the user virtual address mapped
1193   * @flags:      the rmap flags
1194   *
1195   * The caller needs to hold the pte lock, and the page must be locked in
```

<!-- page: 482 -->

```text
1196   * the anon_vma case: to serialize mapping,index checking after setting,
1197   * and to ensure that PageAnon is not being upgraded racily to PageKsm
1198   * (but PageKsm is never downgraded to PageAnon).
1199   */
1200 void page_add_anon_rmap(struct page *page,
1201          struct vm_area_struct *vma, unsigned long address, rmap_t flags)
1202 {
1203          bool compound = flags & RMAP_COMPOUND;
1204          bool first;
1205
1206          if (unlikely(PageKsm(page)))
1207                  lock_page_memcg(page);
1208           else
1209                  VM_BUG_ON_PAGE(!PageLocked(page), page);
1210
1211          if (compound) {
1212                  atomic_t *mapcount;
1213                  VM_BUG_ON_PAGE(!PageLocked(page), page);
1214                  VM_BUG_ON_PAGE(!PageTransHuge(page), page);
1215                  mapcount = compound_mapcount_ptr(page);
1216                  first = atomic_inc_and_test(mapcount);
1217          } else {
1218                  first = atomic_inc_and_test(&page->_mapcount);
1219           }
1220          VM_BUG_ON_PAGE(!first && (flags & RMAP_EXCLUSIVE), page);
1221          VM_BUG_ON_PAGE(!first && PageAnonExclusive(page), page);
1222
1223          if (first) {
1224                  int nr = compound ? thp_nr_pages(page) : 1;
1225                    /*
1226                   * We use the irq-unsafe __{inc|mod}_zone_page_stat because
1227                   * these counters are not modified in interrupt context, and
1228                   * pte lock(a spinlock) is held, which implies preemption
1229                   * disabled.
1230                     */
1231                  if (compound)
1232                          __mod_lruvec_page_state(page, NR_ANON_THPS, nr);
1233                  __mod_lruvec_page_state(page, NR_ANON_MAPPED, nr);
1234           }
1235
1236          if (unlikely(PageKsm(page)))
1237                  unlock_page_memcg(page);
1238
1239          /* address might be in next vma when migration races vma_adjust */
1240          else if (first)
1241                  __page_set_anon_rmap(page, vma, address,
1242                                       !!(flags & RMAP_EXCLUSIVE));
```

<!-- page: 483 -->

```text
1243           else
1244                  __page_check_anon_rmap(page, vma, address);
1245
1246          mlock_vma_page(page, vma, compound);
1247 }
Listing 7-21: mm/rmap.c: page_add_anon_rmap()
```

这与 page_add_new_anon_rmap() 大致相似，但包含一些额外的检查、内核同页合并（Kernel Same-page Merging, KSM）处理（超出本书范围）、递增映射计数而不是直接设置它，并且仅当这是第一个映射时才执行统计更新（由 atomic_inc_and_test() 确定，如果递增后的值为零，则返回 true）。

另一个区别在于使用 rmap_t 来传递指定映射特性的标志：

- RMAP_NONE – 无特殊处理，如果 struct page 指针 page 实际上是复合页簇（compound folio）的子页，则它在 PTE 级别被映射，而不是作为大页（huge page）映射。

- RMAP_EXCLUSIVE – 指示该页簇被独占映射到单个进程。

- RMAP_COMPOUND – 指示该页簇被映射为大页。

我们还调用 mlock_vma_page()，如果 VMA 中设置了 VM_LOCKED 标志（通常通过用户指定 MCL_FUTURE 标志），则将页簇标记为已 mlock()。有关此功能的更多信息，请参见第 8.2.1 节。

page_add_anon_rmap() 由 KSM 和大内存逻辑调用（前者不在本书范围内，后者仅在大页章节中讨论），此外还在 fork 时恢复独占 PTE 条目的 restore_exclusive_pte()（指定 RMAP_NONE）、通过 do_swap_page() 换入时、在 remove_migration_pte() 中迁移时，以及在 unuse_pte() 中使 PTE 在换出后变为未使用时被调用。

对于 page_add_anon_rmap() 和 page_add_new_anon_rmap()，页簇的实际映射是在 __page_set_anon_rmap() 中执行的，如清单 7-22 所示。

```text
1122 /**
1123   * __page_set_anon_rmap - set up new anonymous rmap
1124   * @page:       Page or Hugepage to add to rmap
1125   * @vma:        VM area to add page to.
1126   * @address:    User virtual address of the mapping
1127   * @exclusive:  the page is exclusively owned by the current process
1128   */
1129 static void __page_set_anon_rmap(struct page *page,
1130          struct vm_area_struct *vma, unsigned long address, int exclusive)
1131 {
1132          struct anon_vma *anon_vma = vma->anon_vma;
1133
1134          BUG_ON(!anon_vma);
```

<!-- page: 484 -->

```text
1135
1136          if (PageAnon(page))
1137                  goto out;
1138
1139           /*
1140           * If the page isn't exclusively mapped into this vma,
1141           * we must use the _oldest_ possible anon_vma for the
1142           * page mapping!
1143            */
1144          if (!exclusive)
1145                  anon_vma = anon_vma->root;
1146
1147           /*
1148           * page_idle does a lockless/optimistic rmap scan on page->mapping.
1149           * Make sure the compiler doesn't split the stores of anon_vma and
1150           * the PAGE_MAPPING_ANON type identifier, otherwise the rmap code
1151           * could mistake the mapping for a struct address_space and crash.
1152            */
1153          anon_vma = (void *) anon_vma + PAGE_MAPPING_ANON;
1154          WRITE_ONCE(page->mapping, (struct address_space *) anon_vma);
1155          page->index = linear_page_index(vma, address);
1156 out:
1157          if (exclusive)
1158                  SetPageAnonExclusive(page);
1159 }
Listing 7-22: mm/rmap.c: __page_set_anon_rmap()
```

### 该函数的逻辑如下：

1. 检查页簇是否已通过 PageAnon() 标记为匿名，PageAnon() 是 folio_test_anon() 的简单封装，后者仅检查 mapping 字段是否设置了 PAGE_MAPPING_ANON（下文将对此进行更多说明）。

2. 重要 – 如果页没有通过 RMAP_EXCLUSIVE 独占映射，它将映射到根 struct anon_vma，而不是 struct vm_area_struct (VMA) 所指向的那个。这对于 fork 出的进程（其 root 指向自身以外的任何对象）是有意义的，因为这些进程中的页簇将是写时复制页簇，只有在发生 CoW 时才会移动到专用的 anon_vma。这通常用于通过 do_swap_page() 换入以及在 remove_migration_pte() 中迁移时。

3. 页簇的 mapping 字段被设置为偏移了 PAGE_MAPPING_ANON 的 anon_vma 对象，用于指示该映射不是指向 struct address_space，而是指向一个 anon_vma 对象。

### 4. 通过 linear_page_index() 将页簇的 index 设置为该页簇在 VMA 内的虚拟页偏移量。

### 5. 如果映射是独占的，则设置 PG_anon_exclusive 页簇标志。

<!-- page: 485 -->

### 考察清单 7-23 中显示的 linear_page_index()。

```text
845  static inline pgoff_t linear_page_index(struct vm_area_struct *vma,
846                                          unsigned long address)
847  {
848          pgoff_t pgoff;
849          if (unlikely(is_vm_hugetlb_page(vma)))
850                  return linear_hugepage_index(vma, address);
851          pgoff = (address - vma->vm_start) >> PAGE_SHIFT;
852          pgoff += vma->vm_pgoff;
853          return pgoff;
854  }
Listing 7-23: include/linux/pagemap.h: linear_page_index()
```

暂且不提不在范围内的大页边缘情况，该函数确定指定地址在 VMA 内的页偏移量，并将其加到 VMA 的 vm_pgoff 字段上。对于匿名映射，该字段被设置为映射的虚拟页偏移量。

请注意，这里非常谨慎地处理了一个特殊情况 – mremap() 可以移动 VMA，但为了避免更新关联页簇的 index 字段，vm_pgoff 字段保持不变。这解释了为什么我们找到地址相对于 VMA 起始位置的页偏移量，然后加上 vm_pgoff，而不是简单地通过页大小移位地址。有关 mremap() 的深入描述，请参见第 8.2.3 节。如果页簇被 CoW 但它是唯一剩余的实例，我们不会将其添加到 anon_vma，而是通过 page_move_anon_rmap() 移动它，如清单 7-24 所示。

```text
1092 /**
1093   * page_move_anon_rmap - move a page to our anon_vma
1094   * @page:       the page to move to our anon_vma
1095   * @vma:        the vma the page belongs to
1096   *
1097   * When a page belongs exclusively to one process after a COW event,
1098   * that page can be moved into the anon_vma that belongs to just that
1099   * process, so the rmap code will not search the parent or sibling
1100   * processes.
1101   */
1102 void page_move_anon_rmap(struct page *page, struct vm_area_struct *vma)
1103 {
1104          struct anon_vma *anon_vma = vma->anon_vma;
1105          struct page *subpage = page;
1106
1107          page = compound_head(page);
1108
1109          VM_BUG_ON_PAGE(!PageLocked(page), page);
1110          VM_BUG_ON_VMA(!anon_vma, vma);
1111
1112          anon_vma = (void *) anon_vma + PAGE_MAPPING_ANON;
```

<!-- page: 486 -->

```text
1113           /*
1114           * Ensure that anon_vma and the PAGE_MAPPING_ANON bit are written
1115           * simultaneously, so a concurrent reader (eg folio_referenced()'s
1116           * folio_test_anon()) will not see one without the other.
1117            */
1118          WRITE_ONCE(page->mapping, (struct address_space *) anon_vma);
1119          SetPageAnonExclusive(subpage);
1120 }
Listing 7-24: mm/rmap.c: page_move_anon_rmap()
```

这简单地设置了 mapping 和 PG_anon_exclusive 页簇标志。从页簇中移除 anon_vma 映射由 page_remove_rmap() 执行，如清单 7-73 所示。

```text
1421 /**
1422   * page_remove_rmap - take down pte mapping from a page
1423   * @page:       page to remove mapping from
1424   * @vma:        the vm area from which the mapping is removed
1425   * @compound:   uncharge the page as compound or small page
1426   *
1427   * The caller needs to hold the pte lock.
1428   */
1429 void page_remove_rmap(struct page *page,
1430          struct vm_area_struct *vma, bool compound)
1431 {
1432          lock_page_memcg(page);
1433
1434          if (!PageAnon(page)) {
1435                  page_remove_file_rmap(page, compound);
1436                  goto out;
1437           }
1438
1439          if (compound) {
1440                  page_remove_anon_compound_rmap(page);
1441                  goto out;
1442           }
1443
1444          /* page still mapped by someone else? */
1445          if (!atomic_add_negative(-1, &page->_mapcount))
1446                  goto out;
1447
1448           /*
1449           * We use the irq-unsafe __{inc|mod}_zone_page_stat because
1450           * these counters are not modified in interrupt context, and
1451           * pte lock(a spinlock) is held, which implies preemption disabled.
1452            */
1453          __dec_lruvec_page_state(page, NR_ANON_MAPPED);
1454
```

<!-- page: 487 -->

```text
1455          if (PageTransCompound(page))
1456                  deferred_split_huge_page(compound_head(page));
1457
1458           /*
1459           * It would be tidy to reset the PageAnon mapping here,
1460           * but that might overwrite a racing page_add_anon_rmap
1461           * which increments mapcount after us but sets mapping
1462           * before us: so leave the reset to free_unref_page,
1463           * and remember that it's only reliable while mapped.
1464           * Leaving it set also helps swapoff to reinstate ptes
1465           * faster for those pages still in swapcache.
1466            */
1467 out:
1468          unlock_page_memcg(page);
1469
1470          munlock_vma_page(page, vma, compound);
1471 }
Listing 7-25: mm/rmap.c: page_remove_rmap()
```

如果这是一个文件映射，此函数会委托给 `page_remove_file_rmap()`；如果这是一个复合映射（针对透明大页，本节不讨论），则委托给 `page_remove_anon_compound_rmap()`；否则，它简单地递减页簇的 `_mapcount` 字段，如果该值达到 -1，则递减匿名映射页数的统计信息。

在进行一些透明大页（THP）和 cgroup 处理（本节不讨论）之后，调用 `munlock_vma_page()` 以移除页簇上现有的 `mlock()` 条件，前提是 VMA 的 `VM_LOCKED` 标志已设置（有关此功能的更多详细信息，请参见第 8.2.1 节）。

此移除操作由 `zap_pte_range()`、在释放旧页时调用的 `wp_page_copy()`、在解除映射内存时调用的反向映射遍历函数 `try_to_unmap_one()`（将在下文第 9.9.3 节中详细讨论），以及反向映射遍历函数 `try_to_migrate_one()` 和 `page_make_device_exclusive_one()` 调用，此外还涉及一些不在本节范围内的 KSM 和大页函数。

请注意页簇 `_mapcount` 字段的重要性——当页簇被映射时，该字段会递增；当页簇被解除映射时（如此处所示），该字段会递减。它在此处和其他地方用于确定页簇是否被映射、是否被独占映射，或者是共享映射的一部分。

### 7.0.13 基于文件的反向映射页簇操作

基于文件的页簇也通过 `_mapcount` 计算映射 VMA 的数量，并通过 `page_add_file_rmap()` 将映射添加到页簇的反向映射中：

```text
1285 /**
1286   * page_add_file_rmap - add pte mapping to a file page
1287   * @page:       the page to add the mapping to
```

<!-- page: 488 -->

```text
1288   * @vma:        the vm area in which the mapping is added
1289   * @compound:   charge the page as compound or small page
1290   *
1291   * The caller needs to hold the pte lock.
1292   */
1293 void page_add_file_rmap(struct page *page,
1294          struct vm_area_struct *vma, bool compound)
1295 {
1296          int i, nr = 0;
1297
1298          VM_BUG_ON_PAGE(compound && !PageTransHuge(page), page);
1299          lock_page_memcg(page);
...
1331                  if (atomic_inc_and_test(&page->_mapcount))
1332                            nr++;
...
1335          if (nr)
1336                  __mod_lruvec_page_state(page, NR_FILE_MAPPED, nr);
1337          unlock_page_memcg(page);
1338
1339          mlock_vma_page(page, vma, compound);
1340 }
Listing 7-26: mm/rmap.c: page_add_file_rmap()
```

我们省略了不在本节范围内的大页处理。在这里，我们简单地递增 `_mapcount`，并调用 `mlock_vma_page()` 来处理已 `mlock` 的 VMA。

基于文件的页簇映射的移除通过 `page_remove_rmap()` 执行，该函数进而调用 `page_remove_file_rmap()`，如清单 7-74 所示。

```text
1342 static void page_remove_file_rmap(struct page *page, bool compound)
1343 {
1344          int i, nr = 0;
1345
1346          VM_BUG_ON_PAGE(compound && !PageHead(page), page);
...
1372                  if (atomic_add_negative(-1, &page->_mapcount))
1373                            nr++;
...
1376          if (nr)
1377                  __mod_lruvec_page_state(page, NR_FILE_MAPPED, -nr);
1378 }
Listing 7-27: mm/rmap.c: page_remove_file_rmap()
```

### 忽略超出范围的大页（huge page）考量，这仅仅是扣减页簇的 mapcount。

<!-- page: 489 -->

### 7.0.14 解除 anon_vma 对象的链接

### 当一个 struct vm_area_struct（VMA）需要解除所有关联的 struct anon_vma 映射时，执行此操作的代码会调用 unlink_anon_vmas()：

```text
395  void unlink_anon_vmas(struct vm_area_struct *vma)
396  {
397          struct anon_vma_chain *avc, *next;
398          struct anon_vma *root = NULL;
399
400           /*
401           * Unlink each anon_vma chained to the VMA.  This list is ordered
402           * from newest to oldest, ensuring the root anon_vma gets freed last.
403            */
404          list_for_each_entry_safe(avc, next, &vma->anon_vma_chain, same_vma) {
405                  struct anon_vma *anon_vma = avc->anon_vma;
406
407                  root = lock_anon_vma_root(root, anon_vma);
408                  anon_vma_interval_tree_remove(avc, &anon_vma->rb_root);
409
410                    /*
411                   * Leave empty anon_vmas on the list - we'll need
412                   * to free them outside the lock.
413                     */
414                  if (RB_EMPTY_ROOT(&anon_vma->rb_root.rb_root)) {
415                            anon_vma->parent->num_children--;
416                          continue;
417                    }
418
419                  list_del(&avc->same_vma);
420                  anon_vma_chain_free(avc);
421           }
422          if (vma->anon_vma) {
423                    vma->anon_vma->num_active_vmas--;
424
425                    /*
426                   * vma would still be needed after unlink, and anon_vma will
be prepared
427                   * when handle fault.
428                     */
429                  vma->anon_vma = NULL;
430           }
431          unlock_anon_vma_root(root);
432
433           /*
434           * Iterate the list once more, it now only contains empty and unlinked
```

<!-- page: 490 -->

```text
435           * anon_vmas, destroy them. Could not do before due to __put_anon_vma
()
436           * needing to write-acquire the anon_vma->root->rwsem.
437            */
438          list_for_each_entry_safe(avc, next, &vma->anon_vma_chain, same_vma) {
439                  struct anon_vma *anon_vma = avc->anon_vma;
440
441                  VM_WARN_ON(anon_vma->num_children);
442                  VM_WARN_ON(anon_vma->num_active_vmas);
443                  put_anon_vma(anon_vma);
444
445                  list_del(&avc->same_vma);
446                  anon_vma_chain_free(avc);
447           }
448  }
Listing 7-28: mm/rmap.c: unlink_anon_vmas()
```

此函数遍历 struct vm_area_struct（VMA）的 anon_vma_chain 列表，通过每个 struct anon_vma_chain 对象查找其链接到的每个 struct anon_vma 对象，并将该 VMA 从底层的 anon_vma 中移除。

此操作在根 anon_vma 的锁保护下执行，通过 lock_anon_vma_root() 实现。这是一个便捷函数，它获取读写信号量的写锁；如果遇到的 AVC 指向不同的 anon_vma 树，则会释放前一个锁并获取新的锁。

因此，如果某些 anon_vma 因此变为空，其 num_children 计数会被减一，并且它们会保留在 anon_vma_chain 中以供后续处理。这是因为我们需要调用 put_anon_vma() 来递减 anon_vma 的引用计数，并在其达到零时释放它，而 put_anon_vma() 本身需要对根读写信号量获取写锁，因此我们必须先处理列表并释放该锁，然后才能处理这些对象。

如果条目不为空，我们简单地将其从列表中删除，并通过 anon_vma_chain_free() 释放 AVC。请注意，这意味着 anon_vma 对象可能会一直存在，甚至如果它们是 anon_vma 树的一部分，可能会变成“僵尸”（zombies），但我们拥有重用这些对象的机制，如 7.0.9 节所述。在此过程完成后，我们递减 VMA 的目标 anon_vma->num_active_vmas 字段，并将其目标 anon_vma 设置为 NULL。

完成此操作后，锁被释放，然后我们可以最终清理空的 anon_vma。这是通过 put_anon_vma() 完成的，在从 anon_vma_chain VMA 列表中移除 ABC 并通过 anon_vma_chain_free() 释放 AVC 之前执行，如上所述。

查看如清单 7-29 所示的 put_anon_vma()。

```text
113  static inline void put_anon_vma(struct anon_vma *anon_vma)
114  {
115          if (atomic_dec_and_test(&anon_vma->refcount))
116                  __put_anon_vma(anon_vma);
```

<!-- page: 491 -->

```text
117  }
Listing 7-29: include/linux/rmap.h: put_anon_vma()
```

### 引用计数（refcount）被递减，如果它达到零，则调用如清单 7-30 所示的 __put_anon_vma()。

```text
2343 void __put_anon_vma(struct anon_vma *anon_vma)
2344 {
2345          struct anon_vma *root = anon_vma->root;
2346
2347          anon_vma_free(anon_vma);
2348          if (root != anon_vma && atomic_dec_and_test(&root->refcount))
2349                  anon_vma_free(root);
2350 }
Listing 7-30: mm/rmap.c: __put_anon_vma()
```

### 这会释放 anon_vma，并且如果根节点的引用计数为 1，也会释放该根节点。

### 7.0.15 遍历反向映射

我们已经详细考察了反向映射的结构和维护方式——然而，我们尚未考察其在实际运行中的情况，即使用反向映射对页簇的虚拟内存区域（VMA）执行操作。

### 执行此操作的关键函数是 rmap_walk()，如清单 7-31 所示。

```text
2494 void rmap_walk(struct folio *folio, struct rmap_walk_control *rwc)
2495 {
2496          if (unlikely(folio_test_ksm(folio)))
2497                  rmap_walk_ksm(folio, rwc);
2498          else if (folio_test_anon(folio))
2499                  rmap_walk_anon(folio, rwc, false);
2500           else
2501                  rmap_walk_file(folio, rwc, false);
2502 }
Listing 7-31: mm/rmap.c: rmap_walk()
```

或者，可以通过 rmap_walk_locked() 实现相同的功能，该函数假设已持有相关的反向映射锁（如果是匿名映射，则持有根 struct anon_vma->rwsem 锁；如果是文件后备映射，则持有 struct address_space->i_mmap_rwsem 锁），如清单 7-32 所示。

```text
2504 /* Like rmap_walk, but caller holds relevant rmap lock */
2505 void rmap_walk_locked(struct folio *folio, struct rmap_walk_control *rwc)
2506 {
2507          /* no ksm support for now */
```

<!-- page: 492 -->

```text
2508          VM_BUG_ON_FOLIO(folio_test_ksm(folio), folio);
2509          if (folio_test_anon(folio))
2510                  rmap_walk_anon(folio, rwc, true);
2511           else
2512                  rmap_walk_file(folio, rwc, true);
2513 }
Listing 7-32: mm/rmap.c: rmap_walk_locked()
```

内核同页合并（KSM）的处理超出了本文范围，因此我们将省略对此的讨论。在深入各个遍历函数之前，让我们先考察 struct rmap_walk_control，如清单 7-33 所示。

```text
379  /*
380   * rmap_walk_control: To control rmap traversing for specific needs
381   *
382   * arg: passed to rmap_one() and invalid_vma()
383   * try_lock: bail out if the rmap lock is contended
384   * contended: indicate the rmap traversal bailed out due to lock contention
385   * rmap_one: executed on each vma where page is mapped
386   * done: for checking traversing termination condition
387   * anon_lock: for getting anon_lock by optimized way rather than default
388   * invalid_vma: for skipping uninterested vma
389   */
390  struct rmap_walk_control {
391          void *arg;
392          bool try_lock;
393          bool contended;
394           /*
395           * Return false if page table scanning in rmap_walk should be stopped.
396           * Otherwise, return true.
397            */
398          bool (*rmap_one)(struct folio *folio, struct vm_area_struct *vma,
399                                          unsigned long addr, void *arg);
400          int (*done)(struct folio *folio);
401          struct anon_vma *(*anon_lock)(struct folio *folio,
402                                        struct rmap_walk_control *rwc);
403          bool (*invalid_vma)(struct vm_area_struct *vma, void *arg);
404  };
Listing 7-33: include/linux/rmap.h: struct rmap_walk_control
```

### 这允许调用者指定遍历的参数，以及一系列将在遍历过程中的特定点被调用的函数：

- arg – 这是一个任意的用户定义值，将在遍历过程中调用 rmap_one() 和 invalid_vma() 时通过 rwc 对象传递（并且对 anon_lock() 可用）。如果遍历需要贯穿某种状态，这可能很有用。

<!-- page: 493 -->

- try_lock – 指示如果根 struct anon_vma 读写信号量发生竞争，是否中止遍历。如果是，contended 字段将被设置为 true。当应优先使用 anon_vma_trylock_read() 锁的变体（因此我们不尝试等待获取锁）而不是 anon_vma_lock_read() 时，会使用此选项。

### - contended – 见上文。

- rmap_one – 一个函数，针对页簇找到的每个 struct vm_area_struct (VMA) 对象被调用。如果该函数返回 false，则遍历中止。

- done – 在检查完每个 VMA 后进行检查，以页簇为参数，用于确定操作是否完成。如果此函数非 NULL 且返回 true，则遍历终止。

- anon_lock – 一个可选函数，如果调用者能确定更高效的机制，则使用它代替默认的锁定机制 rmap_walk_anon_lock()。

### - invalid_vma – 用于确定某个 VMA 是否感兴趣——如果它返回 true，则跳过此 VMA。

### 考察如清单 7-34 所示的 rmap_walk_anon() 函数。

```text
2384 /*
2385   * rmap_walk_anon - do something to anonymous page using the object-based
2386   * rmap method
2387   * @page: the page to be handled
2388   * @rwc: control variable according to each walk type
2389   *
2390   * Find all the mappings of a page using the mapping pointer and the vma
chains
2391   * contained in the anon_vma struct it points to.
2392   */
2393 static void rmap_walk_anon(struct folio *folio,
2394                  struct rmap_walk_control *rwc, bool locked)
2395 {
2396          struct anon_vma *anon_vma;
2397          pgoff_t pgoff_start, pgoff_end;
2398          struct anon_vma_chain *avc;
2399
2400          if (locked) {
2401                  anon_vma = folio_anon_vma(folio);
2402                  /* anon_vma disappear under us? */
2403                  VM_BUG_ON_FOLIO(!anon_vma, folio);
2404          } else {
2405                  anon_vma = rmap_walk_anon_lock(folio, rwc);
2406           }
2407          if (!anon_vma)
2408                  return;
```

<!-- page: 494 -->

```text
2409
2410          pgoff_start = folio_pgoff(folio);
2411          pgoff_end = pgoff_start + folio_nr_pages(folio) - 1;
2412          anon_vma_interval_tree_foreach(avc, &anon_vma->rb_root,
2413                          pgoff_start, pgoff_end) {
2414                  struct vm_area_struct *vma = avc->vma;
2415                  unsigned long address = vma_address(&folio->page, vma);
2416
2417                  VM_BUG_ON_VMA(address == -EFAULT, vma);
2418                  cond_resched();
2419
2420                  if (rwc->invalid_vma && rwc->invalid_vma(vma, rwc->arg))
2421                          continue;
2422
2423                  if (!rwc->rmap_one(folio, vma, address, rwc->arg))
2424                          break;
2425                  if (rwc->done && rwc->done(folio))
2426                          break;
2427           }
2428
2429          if (!locked)
2430                  anon_vma_unlock_read(anon_vma);
2431 }
Listing 7-34: mm/rmap.c: rmap_walk_anon()
```

如果在其他地方持有锁（即调用了 rmap_walk_locked()），则通过如清单 7-35 所示的 folio_anon_vma() 辅助函数获取 struct anon_vma 对象。

```text
778  struct anon_vma *folio_anon_vma(struct folio *folio)
779  {
780          unsigned long mapping = (unsigned long)folio->mapping;
781
782          if ((mapping & PAGE_MAPPING_FLAGS) != PAGE_MAPPING_ANON)
783                  return NULL;
784          return (void *)(mapping - PAGE_MAPPING_ANON);
785  }
Listing 7-35: mm/util.c: folio_anon_vma()
```

该函数从页簇中提取 anon_vma 映射。由于页簇的 mapping 字段可能被重载为 PAGE_MAPPING_ANON（表示它是匿名映射）、PAGE_MAPPING_MOVABLE 或 PAGE_MAPPING_KSM（前两者的组合），我们必须将经过 PAGE_MAPPING_FLAGS 掩码处理的位与 PAGE_MAPPING_ANON 进行精确比较，以确定这是匿名映射。

### 然后，该函数简单地从此字段中提取 struct anon_vma 并返回它。

### 检查如清单 7-36 所示的 rmap_walk_anon_lock()。

<!-- page: 495 -->

```text
2352 static struct anon_vma *rmap_walk_anon_lock(struct folio *folio,
2353                                              struct rmap_walk_control *rwc)
2354 {
2355          struct anon_vma *anon_vma;
2356
2357          if (rwc->anon_lock)
2358                  return rwc->anon_lock(folio, rwc);
2359
2360           /*
2361           * Note: remove_migration_ptes() cannot use folio_lock_anon_vma_read()
2362           * because that depends on page_mapped(); but not all its usages
2363           * are holding mmap_lock. Users without mmap_lock are required to
2364           * take a reference count to prevent the anon_vma disappearing
2365            */
2366          anon_vma = folio_anon_vma(folio);
2367          if (!anon_vma)
2368                  return NULL;
2369
2370          if (anon_vma_trylock_read(anon_vma))
2371                  goto out;
2372
2373          if (rwc->try_lock) {
2374                  anon_vma = NULL;
2375                  rwc->contended = true;
2376                  goto out;
2377           }
2378
2379          anon_vma_lock_read(anon_vma);
2380 out:
2381          return anon_vma;
2382 }
Listing 7-36: mm/rmap.c: rmap_walk_anon_lock()
```

如果提供了自定义的 anon_lock() 函数，则使用该函数。否则，我们按照前文所述，通过 folio_anon_vma() 从页簇中确定 anon_vma 对象。

然后，我们尝试通过 anon_vma_trylock_read() 获取 anon_vma 树根对象的读锁。如果此操作未成功，且指定了 try_lock 字段，我们将锁标记为存在竞争并中止。否则，我们通过 anon_vma_lock_read() 等待锁可用。

回到 rmap_walk_anon_lock()，接下来我们通过 folio_pgoff() 确定映射我们的 anon_vma 对象到虚拟内存区域（VMA）的 struct anon_vma_chain 对象的范围，对于非大页映射，它仅使用页簇的索引字段。

我们通过清单 7-37 中所示的在 anon_vma_interval_tree_foreach() 中定义的宏来确定哪些 AVC 跨越此范围。

```text
2572 #define anon_vma_interval_tree_foreach(avc, root, start, last)           \
```

<!-- page: 496 -->

```text
2573          for (avc = anon_vma_interval_tree_iter_first(root, start, last); \
2574               avc; avc = anon_vma_interval_tree_iter_next(avc, start, last))
Listing 7-37: include/linux/mm.h: anon_vma_interval_tree_foreach()
```

这遍历了所有通过 struct anon_vma_chain 连接对象连接到该页簇的 struct anon_vma 字段的 struct vm_area_struct (VMA)。

在由 rmap_walk_anon() 执行的此循环的每次迭代中，我们通过 vma_address()（进而通过 vma_pgoff_address()）确定页簇在 VMA 中的地址，然后将其传入提供的 invalid_vma()、rmap_one() 和 done() 函数，其语义如前所述。

### 检查用于文件后备页簇的等效遍历函数 rmap_walk_file()，如清单 7-38 所示。

```text
2433 /*
2434   * rmap_walk_file - do something to file page using the object-based rmap
method
2435   * @page: the page to be handled
2436   * @rwc: control variable according to each walk type
2437   *
2438   * Find all the mappings of a page using the mapping pointer and the vma
chains
2439   * contained in the address_space struct it points to.
2440   */
2441 static void rmap_walk_file(struct folio *folio,
2442                  struct rmap_walk_control *rwc, bool locked)
2443 {
2444          struct address_space *mapping = folio_mapping(folio);
2445          pgoff_t pgoff_start, pgoff_end;
2446          struct vm_area_struct *vma;
2447
2448           /*
2449           * The page lock not only makes sure that page->mapping cannot
2450           * suddenly be NULLified by truncation, it makes sure that the
2451           * structure at mapping cannot be freed and reused yet,
2452           * so we can safely take mapping->i_mmap_rwsem.
2453            */
2454          VM_BUG_ON_FOLIO(!folio_test_locked(folio), folio);
2455
2456          if (!mapping)
2457                  return;
2458
2459          pgoff_start = folio_pgoff(folio);
2460          pgoff_end = pgoff_start + folio_nr_pages(folio) - 1;
2461          if (!locked) {
2462                  if (i_mmap_trylock_read(mapping))
2463                          goto lookup;
2464
```

<!-- page: 497 -->

```text
2465                  if (rwc->try_lock) {
2466                          rwc->contended = true;
2467                          return;
2468                    }
2469
2470                  i_mmap_lock_read(mapping);
2471           }
2472 lookup:
2473          vma_interval_tree_foreach(vma, &mapping->i_mmap,
2474                          pgoff_start, pgoff_end) {
2475                  unsigned long address = vma_address(&folio->page, vma);
2476
2477                  VM_BUG_ON_VMA(address == -EFAULT, vma);
2478                  cond_resched();
2479
2480                  if (rwc->invalid_vma && rwc->invalid_vma(vma, rwc->arg))
2481                          continue;
2482
2483                  if (!rwc->rmap_one(folio, vma, address, rwc->arg))
2484                          goto done;
2485                  if (rwc->done && rwc->done(folio))
2486                          goto done;
2487           }
2488
2489 done:
2490          if (!locked)
2491                  i_mmap_unlock_read(mapping);
2492 }
Listing 7-38: mm/rmap.c: rmap_walk_file()
```

### 这镜像了 rmap_walk_anon()，只是针对文件后备映射执行等效的操作。

### 在这两种情况下，我们都通过 vma_address() 来确定页簇的虚拟地址，如清单 7-39 所示。

```text
573  /*
574   * Return the start of user virtual address of a page within a vma.
575   * Returns -EFAULT if all of the page is outside the range of vma.
576   * If page is a compound head, the entire compound page is considered.
577   */
578  static inline unsigned long
579  vma_address(struct page *page, struct vm_area_struct *vma)
580  {
581          VM_BUG_ON_PAGE(PageKsm(page), page);    /* KSM page->index unusable */
582          return vma_pgoff_address(page_to_pgoff(page), compound_nr(page), vma);
583  }
Listing 7-39: mm/internal.h: vma_address()
```

<!-- page: 498 -->

该函数通过 page_to_pgoff() 确定页簇在映射中的页偏移量（对于非大页，这仅仅是 struct folio 的 index 字段），然后将其传递给 vma_pgoff_address() 以完成主要工作，如清单 7-40 所示。

```text
548  /*
549   * Return the start of user virtual address at the specific offset within
550   * a vma.
551   */
552  static inline unsigned long
553  vma_pgoff_address(pgoff_t pgoff, unsigned long nr_pages,
554                    struct vm_area_struct *vma)
555  {
556          unsigned long address;
557
558          if (pgoff >= vma->vm_pgoff) {
559                  address = vma->vm_start +
560                          ((pgoff - vma->vm_pgoff) << PAGE_SHIFT);
561                  /* Check for address beyond vma (or wrapped through 0?) */
562                  if (address < vma->vm_start || address >= vma->vm_end)
563                          address = -EFAULT;
564          } else if (pgoff + nr_pages - 1 >= vma->vm_pgoff) {
565                  /* Test above avoids possibility of wrap to 0 on 32-bit */
566                  address = vma->vm_start;
567          } else {
568                  address = -EFAULT;
569           }
570          return address;
571  }
Listing 7-40: mm/internal.h: vma_pgoff_address()
```

对于非复合页（即在此场景中，非大页），这仅仅是提供的页偏移量减去 struct vm_area_struct (VMA) 的 vm_pgoff 字段，乘以基础页大小，然后加到 vm_start 字段上——换句话说，这就是所需的页簇在映射中的虚拟地址。

请注意，对于匿名后备，页偏移量是虚拟页偏移量；而对于文件后备，页偏移量是页缓存对象中从 0 开始的偏移量。

这里的额外逻辑处理了复合页在 32 位系统上回绕的情况，当然，如果页簇不位于 VMA 内，它将返回一个错误。

### folio_anon_vma() 的等效函数是 folio_mapping()，如清单 7-41 所示。

```text
787  /**
788   * folio_mapping - Find the mapping where this folio is stored.
789   * @folio: The folio.
790   *
```

<!-- page: 499 -->

```text
791   * For folios which are in the page cache, return the mapping that this
792   * page belongs to.  Folios in the swap cache return the swap mapping
793   * this page is stored in (which is different from the mapping for the
794   * swap file or swap device where the data is stored).
795   *
796   * You can call this for folios which aren't in the swap cache or page
797   * cache and it will return NULL.
798   */
799  struct address_space *folio_mapping(struct folio *folio)
800  {
801          struct address_space *mapping;
802
803          /* This happens if someone calls flush_dcache_page on slab page */
804          if (unlikely(folio_test_slab(folio)))
805                  return NULL;
806
807          if (unlikely(folio_test_swapcache(folio)))
808                  return swap_address_space(folio_swap_entry(folio));
809
810          mapping = folio->mapping;
811          if ((unsigned long)mapping & PAGE_MAPPING_FLAGS)
812                  return NULL;
813
814          return mapping;
815  }
Listing 7-41: mm/util.c: folio_mapping()
```

该函数首先针对内核 slab 机制进行竞态检查（有关此机制的更多信息，请参阅 slab 章节），然后进行交换缓存检查（有关内核交换机制的讨论，请参阅交换章节，这超出了本文范围），最后检查是否设置了任何 PAGE_MAPPING_FLAGS；如果已设置，则映射无效并返回 NULL，否则返回指向相关 struct address_space 对象的指针。

随后，rmap_walk_file() 执行一项检查，以确保页簇未被锁定（有关页簇锁定的更多信息，请参阅页缓存章节），如果找不到 address_space 对象，则中止操作。

接下来，以与 rmap_walk_anon() 完全相同的方式确定要搜索的偏移量，然后执行尝试锁/锁定操作，只不过这次是针对 i_mmap_rwsem 锁，使用 i_mmap_trylock_read() 和 i_mmap_lock_read()。

### 我们使用 vma_interval_tree_foreach() 遍历映射，如清单 7-42 所示。

```text
2555 #define vma_interval_tree_foreach(vma, root, start, last)               \
2556          for (vma = vma_interval_tree_iter_first(root, start, last);     \
2557               vma; vma = vma_interval_tree_iter_next(vma, start, last))
Listing 7-42: include/linux/mm.h: vma_interval_tree_foreach()
```

<!-- page: 500 -->

该宏遍历 i_mmap 并返回所有相关的 struct vm_area_struct (VMA)。对它们执行的操作与 rmap_walk_anon() 执行的操作相对应。

最后，如果这不是通过 rmap_walk_locked() 调用的，则通过 i_mmap_unlock_read() 释放 i_mmap_rwsem 读锁。

该机制有许多使用者，每个使用者都复杂地利用了此功能。为了简洁起见，我们不会详细检查这些使用者，而是列出一些核心示例：

- folio_referenced() – 一个绝对关键的函数，用于在内存回收中确定引用指定页簇的映射数量。

- try_to_unmap() – 另一个绝对关键的函数，实际上也是我们在本节开头讨论的动机案例——它尝试将指定的页簇从所有映射它的 VMA 中解除映射。根据传入的标志，它可以调用遍历函数的未加锁版本或加锁版本。

- folio_mkclean() – 清除指定页簇的脏标志，并作为回写的一部分，通过 folio_clear_dirty_for_io() 将映射标记为写保护。

- try_to_migrate() – 用作迁移过程的一部分（有关此主题的更多整体细节，请参阅相关章节），用交换缓存（swap cache）条目替换映射（有关交换缓存的详细信息，请参阅交换空间章节）。根据传入的标志，它可以调用遍历函数的未加锁版本或加锁版本。

- folio_make_device_exclusive() – 用于将页簇标记为被特定设备独占所有，由 make_device_exclusive_range() 作为 CONFIG_DEVICE_PRIVATE 提供的功能的一部分调用。

- remove_migration_ptes() – 作为迁移过程的一部分，移除迁移条目并设置实际的页映射。根据其 locked 参数，它可以调用遍历函数的未加锁版本或加锁版本。

### 7.0.16 遍历 VMA

回想一下，反向映射可能引用实际上并未映射正在遍历的页簇的 VMA——该页簇可能已经通过写时复制复制到了子进程，但父进程的 struct anon_vma 仍然映射到子进程的 VMA。

一旦从反向映射中获取了 VMA，就必须检查这一点。此外，映射随时都可能从我们脚下消失，如果没有对 PTE 加锁，我们就无法确定映射是否仍然存在，因此这是绝对必要的。

因此，我们必须遍历页表以检查该页簇确实由 VMA 在特定地址处映射，并在执行此操作时获取其 PTE 锁。这是由 page_vma_mapped_walk() 执行的，并由 struct page_vma_mapped_walk 对象中介，我们首先将在清单 7-43 中检查该对象。

<!-- page: 501 -->

```text
316  struct page_vma_mapped_walk {
317          unsigned long pfn;
318          unsigned long nr_pages;
319          pgoff_t pgoff;
320          struct vm_area_struct *vma;
321          unsigned long address;
322          pmd_t *pmd;
323          pte_t *pte;
324          spinlock_t *ptl;
325          unsigned int flags;
326  };
Listing 7-43: include/linux/rmap.h: struct page_vma_mapped_walk
```

检查每个字段：

- pfn – 必需 – 我们正在检查其映射的页簇的页框号（Page Frame Number, PFN）。这是页簇的物理地址除以基础页大小得到的值，可以通过 folio_pfn() 为页簇获取。

- nr_pages – 必需 – 从 PFN 开始要迭代的基础页数量。通常这等于 1，除非是巨大页（huge pages）或像 pfn_mkclean_range() 这样迭代页簇范围的操作。

- pgoff – 必需 – 页簇的页偏移量。对于巨大页以外的任何情况，这将等于 struct folio->index 字段。

- vma – 必需 – 我们正在遍历其页表映射的 struct vm_area_struct (VMA)。

- address – 必需 – 我们正在检查是否存在于 VMA 中的虚拟地址。在通常的情况下，当此遍历是从反向映射遍历内部调用时，这将通过 vma_address() 确定。

- pmd – 输出 – 指向与此映射关联的 PMD 条目的指针。

- pte – 输出 – 指向与此映射关联的 PTE 条目的指针。

- ptl – 输出 – 如果发现映射，将获取的页表锁。

- flags – 必需（可以为零） – 修改遍历行为的标志——如果没有特殊要求，可以为零；如果要避免可能导致竞态条件的检查，则为 PVMW_SYNC；如果我们要查找的是迁移条目而不是 PTE，则为 PVMW_MIGRATION（有关此主题的更多信息，请参阅迁移章节）。

通常，这些参数由宏设置，具体为 DEFINE_FOLIO_VMA_WALK 和 struct page 等效的 DEFINE_PAGE_VMA_WALK。检查前者，如清单 7-44 所示。

```text
338  #define DEFINE_FOLIO_VMA_WALK(name, _folio, _vma, _address, _flags)     \
339          struct page_vma_mapped_walk name = {                            \
```

<!-- page: 502 -->

```text
340                  .pfn = folio_pfn(_folio),                               \
341                  .nr_pages = folio_nr_pages(_folio),                     \
342                  .pgoff = folio_pgoff(_folio),                           \
343                  .vma = _vma,                                            \
344                  .address = _address,                                    \
345                  .flags = _flags,                                        \
346           }
Listing 7-44: include/linux/rmap.h: DEFINE_FOLIO_VMA_WALK
```

### 这通过 folio_pfn() 确定 PFN，通过 folio_nr_pages() 确定页数量，并通过 folio_pgoff() 确定页偏移。

page_vma_mapped_walk() 函数本身接受一个 struct page_vma_mapped_walk 对象作为单个参数，如果接收到有效映射则返回 true，此时 pmd、pte 和 ptl 已设置；如果没有剩余映射则返回 false，此时 ptl 锁已释放。

因此，该函数通常在 while 循环中被调用，以处理大页情况。如果需要提前退出此过程，可以调用 page_vma_mapped_walk_done()，它会解锁页表锁，从而中止该过程，如清单 7-45 所示。

```text
348  static inline void page_vma_mapped_walk_done(struct page_vma_mapped_walk *pvmw
```

)

```text
349  {
350          /* HugeTLB pte is set to the relevant page table entry without
pte_mapped. */
351          if (pvmw->pte && !is_vm_hugetlb_page(pvmw->vma))
352                  pte_unmap(pvmw->pte);
353          if (pvmw->ptl)
354                  spin_unlock(pvmw->ptl);
355  }
Listing 7-45: include/linux/rmap.h: page_vma_mapped_walk_done()
```

### 对于任何类似现代系统的架构，pte_unmap() 是一个空操作（no-op），因此这仅仅是释放 PTE 页表锁 ptl。

### 检查 page_vma_mapped_walk()（省略超出范围的大页和 devmap 逻辑），如清单 7-46 所示。

```text
127  /**
128   * page_vma_mapped_walk - check if @pvmw->pfn is mapped in @pvmw->vma at
129   * @pvmw->address
130   * @pvmw: pointer to struct page_vma_mapped_walk. page, vma, address and flags
131   * must be set. pmd, pte and ptl must be NULL.
132   *
133   * Returns true if the page is mapped in the vma. @pvmw->pmd and @pvmw->pte
point
134   * to relevant page table entries. @pvmw->ptl is locked. @pvmw->address is
135   * adjusted if needed (for PTE-mapped THPs).
136   *
```

<!-- page: 503 -->

```text
137   * If @pvmw->pmd is set but @pvmw->pte is not, you have found PMD-mapped page
138   * (usually THP). For PTE-mapped THP, you should run page_vma_mapped_walk() in
139   * a loop to find all PTEs that map the THP.
140   *
141   * For HugeTLB pages, @pvmw->pte is set to the relevant page table entry
142   * regardless of which page table level the page is mapped at. @pvmw->pmd is
143   * NULL.
144   *
145   * Returns false if there are no more page table entries for the page in
146   * the vma. @pvmw->ptl is unlocked and @pvmw->pte is unmapped.
147   *
148   * If you need to stop the walk before page_vma_mapped_walk() returned false,
149   * use page_vma_mapped_walk_done(). It will do the housekeeping.
150   */
151  bool page_vma_mapped_walk(struct page_vma_mapped_walk *pvmw)
152  {
153          struct vm_area_struct *vma = pvmw->vma;
154          struct mm_struct *mm = vma->vm_mm;
155          unsigned long end;
156          pgd_t *pgd;
157          p4d_t *p4d;
158          pud_t *pud;
159          pmd_t pmde;
160
161          /* The only possible pmd mapping has been handled on last iteration */
162          if (pvmw->pmd && !pvmw->pte)
163                  return not_found(pvmw);
164
165          if (unlikely(is_vm_hugetlb_page(vma))) {
...
181           }
182
183          end = vma_address_end(pvmw);
184          if (pvmw->pte)
185                  goto next_pte;
186  restart:
187          do {
188                  pgd = pgd_offset(mm, pvmw->address);
189                  if (!pgd_present(*pgd)) {
190                          step_forward(pvmw, PGDIR_SIZE);
191                          continue;
192                    }
193                  p4d = p4d_offset(pgd, pvmw->address);
194                  if (!p4d_present(*p4d)) {
195                          step_forward(pvmw, P4D_SIZE);
196                          continue;
197                    }
```

<!-- page: 504 -->

```text
198                  pud = pud_offset(p4d, pvmw->address);
199                  if (!pud_present(*pud)) {
200                          step_forward(pvmw, PUD_SIZE);
201                          continue;
202                    }
203
204                  pvmw->pmd = pmd_offset(pud, pvmw->address);
205                    /*
206                   * Make sure the pmd value isn't cached in a register by the
207                   * compiler and used as a stale value after we've observed a
208                   * subsequent update.
209                     */
210                  pmde = READ_ONCE(*pvmw->pmd);
211
212                  if (pmd_trans_huge(pmde) || is_pmd_migration_entry(pmde) ||
213                      (pmd_present(pmde) && pmd_devmap(pmde))) {
...
238                  } else if (!pmd_present(pmde)) {
...
251                          step_forward(pvmw, PMD_SIZE);
252                          continue;
253                    }
254                  if (!map_pte(pvmw))
255                          goto next_pte;
256  this_pte:
257                  if (check_pte(pvmw))
258                          return true;
259  next_pte:
260                  do {
261                          pvmw->address += PAGE_SIZE;
262                          if (pvmw->address >= end)
263                                  return not_found(pvmw);
264                          /* Did we cross page table boundary? */
265                          if ((pvmw->address & (PMD_SIZE - PAGE_SIZE)) == 0) {
266                                  if (pvmw->ptl) {
267                                          spin_unlock(pvmw->ptl);
268                                          pvmw->ptl = NULL;
269                                     }
270                                  pte_unmap(pvmw->pte);
271                                  pvmw->pte = NULL;
272                                  goto restart;
273                            }
274                            pvmw->pte++;
275                          if ((pvmw->flags & PVMW_SYNC) && !pvmw->ptl) {
276                                  pvmw->ptl = pte_lockptr(mm, pvmw->pmd);
277                                  spin_lock(pvmw->ptl);
278                            }
```

<!-- page: 505 -->

```text
279                  } while (pte_none(*pvmw->pte));
280
281                  if (!pvmw->ptl) {
282                          pvmw->ptl = pte_lockptr(mm, pvmw->pmd);
283                          spin_lock(pvmw->ptl);
284                    }
285                  goto this_pte;
286          } while (pvmw->address < end);
287
288          return false;
289  }
Listing 7-46: mm/page_vma_mapped.c: page_vma_mapped_walk()
```

这使用辅助函数来调整 struct page_vma_mapped_walk 对象的状态 – not_found() 和 step_forward()。前者简单地调用 page_vma_mapped_walk_done() 并返回 false，从而中止操作，让我们检查后者，如清单 7-47 所示。

```text
120  static void step_forward(struct page_vma_mapped_walk *pvmw, unsigned long size
```

)

```text
121  {
122          pvmw->address = (pvmw->address + size) & ~(size - 1);
123          if (!pvmw->address)
124                  pvmw->address = ULONG_MAX;
125  }
Listing 7-47: mm/page_vma_mapped.c: step_forward()
```

这将 address 字段按指定大小向前推进，并在过程中清除低位。如果值发生回绕，则设置为 ULONG_MAX，即将地址置于最大可能值，从而在下一次迭代时中止操作。

vma_address_end() 辅助函数在此处至关重要 – 它确定页簇所跨越范围之后的第一个地址（即排他上界）。检查它，如清单 7-48 所示。

```text
585  /*
586   * Then at what user virtual address will none of the range be found in vma?
587   * Assumes that vma_address() already returned a good starting address.
588   */
589  static inline unsigned long vma_address_end(struct page_vma_mapped_walk *pvmw)
590  {
591          struct vm_area_struct *vma = pvmw->vma;
592          pgoff_t pgoff;
593          unsigned long address;
594
595          /* Common case, plus ->pgoff is invalid for KSM */
596          if (pvmw->nr_pages == 1)
```

<!-- page: 506 -->

```text
597                  return pvmw->address + PAGE_SIZE;
598
599          pgoff = pvmw->pgoff + pvmw->nr_pages;
600          address = vma->vm_start + ((pgoff - vma->vm_pgoff) << PAGE_SHIFT);
601          /* Check for address beyond vma (or wrapped through 0?) */
602          if (address < vma->vm_start || address > vma->vm_end)
603                  address = vma->vm_end;
604          return address;
605  }
Listing 7-48: mm/internal.h: vma_address_end()
```

对于单页页簇（即非大页），这简单地返回地址字段加上基础页大小。否则，这将返回值限制为 struct vm_area_struct (VMA) 的最终地址。

页表项 (PTE) 通过 map_pte() 进行映射，该函数省略了超出范围的交换和迁移情况，如清单 7-49 所示，相当简单。

```text
16  static bool map_pte(struct page_vma_mapped_walk *pvmw)
17  {
18          pvmw->pte = pte_offset_map(pvmw->pmd, pvmw->address);
19          if (!(pvmw->flags & PVMW_SYNC)) {
20                  if (pvmw->flags & PVMW_MIGRATION) {
...
47                          } else if (!pte_present(*pvmw->pte))
48                                  return false;
49                    }
50           }
51          pvmw->ptl = pte_lockptr(pvmw->vma->vm_mm, pvmw->pmd);
52          spin_lock(pvmw->ptl);
53          return true;
54  }
Listing 7-49: mm/page_vma_mapped.c: map_pte()
```

页表项通过 pte_offset_map() 从先前获取的 pmd 项获得，页表锁通过 pte_lockptr() 获得并放置在 ptl 字段中，然后被锁定。

在返回候选页表项之前，会调用 check_pte() 函数。如本节所述，省略了迁移和交换情况，该函数相对简单，如清单 7-50 所示。

```text
56  /**
57   * check_pte - check if @pvmw->page is mapped at the @pvmw->pte
58   * @pvmw: page_vma_mapped_walk struct, includes a pair pte and page for
checking
59   *
60   * page_vma_mapped_walk() found a place where @pvmw->page is *potentially*
61   * mapped. check_pte() has to validate this.
62   *
```

<!-- page: 507 -->

```text
63   * pvmw->pte may point to empty PTE, swap PTE or PTE pointing to
64   * arbitrary page.
65   *
66   * If PVMW_MIGRATION flag is set, returns true if @pvmw->pte contains
migration
67   * entry that points to @pvmw->page or any subpage in case of THP.
68   *
69   * If PVMW_MIGRATION flag is not set, returns true if pvmw->pte points to
70   * pvmw->page or any subpage in case of THP.
71   *
72   * Otherwise, return false.
73   *
74   */
75  static bool check_pte(struct page_vma_mapped_walk *pvmw)
76  {
77          unsigned long pfn;
78
79          if (pvmw->flags & PVMW_MIGRATION) {
...
90          } else if (is_swap_pte(*pvmw->pte)) {
...
100          } else {
101                  if (!pte_present(*pvmw->pte))
102                          return false;
103
104                  pfn = pte_pfn(*pvmw->pte);
105           }
106
107          return (pfn - pvmw->pfn) < pvmw->nr_pages;
108  }
Listing 7-50: mm/page_vma_mapped.c: check_pte()
```

这简单地检查页表项是否通过 pte_present() 设置了存在位，通过 pte_pfn() 获取页表项指定的页框号 (PFN)，并检查该页框号是否在指定的 nr_pages 范围内。

### 既然我们已经检查了辅助函数，我们可以回到 page_vma_mapped_walk() 的逻辑：

1. 通过 pgd_offset() 确定目标地址的 PGD 项，并通过 pgd_present() 确认其存在位已设置，如果没有，则前进到下一个 PGD 项。

2. 通过 p4d_offset() 确定目标地址的 P4D 项，并通过 p4d_present() 确认其存在位已设置，如果没有，则前进到下一个 P4D 项。

3. 通过 pud_offset() 确定目标地址的 PUD 项，并通过 pud_present() 确认其存在位已设置，如果没有，则前进到下一个 PUD 项。

<!-- page: 508 -->

4. 通过 pmd_offset() 确定目标地址的 PMD 项，并将其放置在 pvmw 对象的 pmd 字段中。然后通过 pmd_present() 检查其存在位是否已设置，如果没有，则前进到下一个 PMD 项。

5. 如果我们到达此阶段且所有先前项均有效，我们尝试通过 map_pte() 映射由 PMD 项引用的页表项，如前所述，如果无法映射，则进入 next_pte 逻辑。

6. 如果我们能够映射，然后调用 check_pte()，如前所述 – 如果检查通过，我们返回 true 以表示我们找到了一个有效的页表项。请注意，此时持有页表锁，因此调用者可以操作此映射，而不必担心其消失。

7. 如果映射或检查失败，我们进入 next_pte 逻辑 – 这尝试在页簇范围内找到第一个非空页表项，然后对其进行相同的检查，并在整个范围内重复该过程。这仅对大页是必需的，因为普通映射仅跨越一页，并通过调用 not_found() 快速退出。

### 7.0.17 总结

反向映射功能在页簇和上层虚拟内存区域（VMA）之间提供了关键的链接，没有它，核心内核功能将无法实现。

匿名反向映射和文件支持的反向映射之间的等价性至关重要，因为内核随后可以查找映射，而无需关心特定页簇由什么支持。

这个主题复杂且令人困惑，但一旦将其分解为维护映射的动机原因，并检查机制中更复杂的细节——VMA 的变化和 fork——就会清楚地看到，这种复杂性服务于重要的目的。

重要的是要强调，反向映射查找的是可能映射所寻找页簇的 VMA，但仍然需要通过 page_vma_mapped_walk() 检查“正向”映射。

## 7.1 释放用户态内存与 TLB

由于现代内存管理硬件，特别是每个 CPU 核心上维护虚拟地址和物理地址之间缓存的转换后备缓冲器（translation lookaside buffer, TLB），释放由用户态映射的页比看起来要复杂得多。

我们在虚拟内存章节中简要提到了这个话题，但现在我们对内核中用户态内存的功能有了很好的基础，我们将看看在实践中如何与该硬件交互。

内核内存由于其性质需要少得多的维护——只有一个内核映射，从 slab 分配器或页分配器分配的内存通过直接映射进行映射，这需要非常少的

<!-- page: 509 -->

TLB 维护*，并且像 vmalloc 这样内存实际被映射和取消映射的情况足够不频繁，以至于它们需要很少的特殊处理。

另一方面，用户态极其复杂——存在多个地址空间，每个地址空间都可能同时在多个 CPU 上运行，并在内存被释放时积极利用每个核心的 TLB 缓存。

因此，我们必须特别小心如何与 TLB 交互，并且只有在 TLB 在所有共享相同地址空间的核心上确定被失效后，才释放用户态页。

收集要执行的 TLB 操作的过程被称为 MMU-gather，并在通用汇编头文件 include/asm-generic/tlb.h 中详细描述。

执行操作的顺序如下：

1. 移除页表映射（但 TLB 条目可能仍保留在多个 CPU 缓存中）

2. 使 TLB 缓存失效（此时不应有任何东西访问这些页）

3. （如果正在释放内存）最后，释放底层页

### 7.1.1 取消映射内存映射区域

有关内存映射整体的更多信息，请参阅第 5 章。

在检查 TLB 功能如何工作时，检查一个动机示例是有启发性的。MMU gather 功能的关键用户之一是取消映射 mmap() 内存范围的代码。这最终由 unmap_region() 执行，如清单 7-51 所示。

```text
2607 /*
2608   * Get rid of page table information in the indicated region.
2609   *
2610   * Called with the mm semaphore held.
2611   */
2612 static void unmap_region(struct mm_struct *mm,
2613                  struct vm_area_struct *vma, struct vm_area_struct *prev,
2614                  unsigned long start, unsigned long end)
2615 {
2616          struct vm_area_struct *next = vma_next(mm, prev);
2617          struct mmu_gather tlb;
2618
2619          lru_add_drain();
2620          tlb_gather_mmu(&tlb, mm);
2621          update_hiwater_rss(mm);
```

*. 在那里存在的映射在大多数情况下始终映射到相同的物理内存（尽管存在少数直接映射可能会被更新的情况，如内存热插拔）。

<!-- page: 510 -->

```text
2622          unmap_vmas(&tlb, vma, start, end);
2623          free_pgtables(&tlb, vma, prev ? prev->vm_end : FIRST_USER_ADDRESS,
2624                                   next ? next->vm_start : USER_PGTABLES_CEILING
);
2625          tlb_finish_mmu(&tlb);
2626 }
Listing 7-51: mm/mmap.c: unmap_region()
```

我们通过调用 tlb_gather_mmu() 开始，该函数初始化一个 struct mmu_gather 对象，该对象将在整个操作过程中使用。执行缓存失效的重活由 unmap_vmas() 处理，页表通过 free_pgtables() 释放，然后在通过 tlb_finish_mmu() 执行 TLB 操作（使缓存失效并释放内存）之前完成。

重要的是要注意，在此调用之前，vma 要么未附加到进程地址空间中的任何后续 VMA，要么已从后续 VMA 中分离。

### 这一点很重要，因为后来我们依赖这一事实来遍历受影响的 VMA（在第 7.1.5 节中描述）。

### 7.1.2 MMU gather 初始化

### struct mmu_gather 数据结构在整个 TLB 操作期间维护状态：

```text
263  /*
264   * struct mmu_gather is an opaque type used by the mm code for passing around
265   * any data needed by arch specific code for tlb_remove_page.
266   */
267  struct mmu_gather {
268          struct mm_struct        *mm;
269
270  #ifdef CONFIG_MMU_GATHER_TABLE_FREE
271          struct mmu_table_batch  *batch;
272  #endif
273
274          unsigned long           start;
275          unsigned long           end;
276           /*
277           * we are in the middle of an operation to clear
278           * a full mm and can make some optimizations
279            */
280          unsigned int            fullmm : 1;
281
282           /*
283           * we have performed an operation which
284           * requires a complete flush of the tlb
285            */
```

<!-- page: 511 -->

```text
286          unsigned int            need_flush_all : 1;
287
288           /*
289           * we have removed page directories
290            */
291          unsigned int            freed_tables : 1;
292
293           /*
294           * at which levels have we cleared entries?
295            */
296          unsigned int            cleared_ptes : 1;
297          unsigned int            cleared_pmds : 1;
298          unsigned int            cleared_puds : 1;
299          unsigned int            cleared_p4ds : 1;
300
301           /*
302           * tracks VM_EXEC | VM_HUGETLB in tlb_start_vma
303            */
304          unsigned int            vma_exec : 1;
305          unsigned int            vma_huge : 1;
306          unsigned int            vma_pfn  : 1;
307
308          unsigned int            batch_count;
309
310  #ifndef CONFIG_MMU_GATHER_NO_GATHER
311          struct mmu_gather_batch *active;
312          struct mmu_gather_batch local;
313          struct page             *__pages[MMU_GATHER_BUNDLE];
314
315  #ifdef CONFIG_MMU_GATHER_PAGE_SIZE
316          unsigned int page_size;
317  #endif
318  #endif
319  };
Listing 7-52: include/asm-generic/tlb.h: struct mmu_gather
```

这存储了 mm，一个指向描述我们正在修改其 TLB 状态的进程地址空间的 struct mm_struct 的指针，以及在 start 和 end 中操作的范围的起始和（排他的）结束。

MMU 操作被划分为批次，这些批次由 struct mmu_gather_batch 类型描述，我们稍后将检查它。总批次计数由 batch_count 字段跟踪，当前批次的指针存储在 active 中。

local 和 __pages 字段相互重叠，因为 struct mmu_gather_batch 对象有一个可变数组作为其最后一个字段，这构成了初始批次（进一步分配批次）。

<!-- page: 512 -->

最后，有一些文档完善的标志，以及一个在 batch 字段中引用的 struct mmu_table_batch 对象，用于释放页表。页表大小（以容纳大页）存储在 page_size 字段中。

我们是否进行批量操作由 CONFIG_MMU_GATHER_NO_GATHER 决定，我们是否存储可变页大小由 CONFIG_MMU_GATHER_PAGE_SIZE 决定，我们是否批量处理页表 TLB 操作由 CONFIG_MMU_GATHER_TABLE_FREE 决定。现代架构通常会指定所有这些配置，x86-64 肯定也是如此，因此我们将假设它们都已设置。

检查如清单 7-53 所示的 struct mmu_gather_batch。

```text
241  struct mmu_gather_batch {
242          struct mmu_gather_batch *next;
243          unsigned int            nr;
244          unsigned int            max;
245          struct page             *pages[];
246  };
Listing 7-53: include/asm-generic/tlb.h: struct mmu_gather_batch
```

该批次由页组成，这是一个 struct page 对象数组，这些对象正在进行 TLB 缓存失效操作，被指定为紧随其他字段之后的变长数组。页的数量为 nr，最大不超过 max，如果有下一个批次，则由 next 指向。

对于此对象的初始本地副本（通常位于栈上），max 被设置为 MMU_GATHER_BUNDLE（硬编码为 8）。之后，为每个新批次分配一个基础页，并相应地调整这些字段。

我们在清单 7-54 中检查 tlb_gather_mmu()。

```text
289  /**
290   * tlb_gather_mmu - initialize an mmu_gather structure for page-table tear-
down
291   * @tlb: the mmu_gather structure to initialize
292   * @mm: the mm_struct of the target address space
293   *
294   * Called to initialize an (on-stack) mmu_gather structure for page-table
295   * tear-down from @mm.
296   */
297  void tlb_gather_mmu(struct mmu_gather *tlb, struct mm_struct *mm)
298  {
299          __tlb_gather_mmu(tlb, mm, false);
300  }
Listing 7-54: mm/mmu_gather.c: tlb_gather_mmu()
```

值得注意的是，存在该函数的一个替代版本，它在整个进程地址空间范围内执行此操作，即如清单 7-55 所示的 tlb_gather_mmu_fullmm()。

<!-- page: 513 -->

```text
302  /**
303   * tlb_gather_mmu_fullmm - initialize an mmu_gather structure for page-table
tear-down
304   * @tlb: the mmu_gather structure to initialize
305   * @mm: the mm_struct of the target address space
306   *
307   * In this case, @mm is without users and we're going to destroy the
308   * full address space (exit/execve).
309   *
310   * Called to initialize an (on-stack) mmu_gather structure for page-table
311   * tear-down from @mm.
312   */
313  void tlb_gather_mmu_fullmm(struct mmu_gather *tlb, struct mm_struct *mm)
314  {
315          __tlb_gather_mmu(tlb, mm, true);
316  }
Listing 7-55: mm/mmu_gather.c: tlb_gather_mmu_fullmm
```

这两者仅在向执行主要工作的 __tlb_gather_mmu() 传递 fullmm 布尔参数时有所不同，如清单 7-56 所示。

```text
265  static void __tlb_gather_mmu(struct mmu_gather *tlb, struct mm_struct *mm,
266                               bool fullmm)
267  {
268          tlb->mm = mm;
269          tlb->fullmm = fullmm;
270
271  #ifndef CONFIG_MMU_GATHER_NO_GATHER
272          tlb->need_flush_all = 0;
273          tlb->local.next = NULL;
274          tlb->local.nr   = 0;
275          tlb->local.max  = ARRAY_SIZE(tlb->__pages);
276          tlb->active     = &tlb->local;
277          tlb->batch_count = 0;
278  #endif
279
280          tlb_table_init(tlb);
281  #ifdef CONFIG_MMU_GATHER_PAGE_SIZE
282          tlb->page_size = 0;
283  #endif
284
285          __tlb_reset_range(tlb);
286          inc_tlb_flush_pending(tlb->mm);
287  }
Listing 7-56: mm/mmu_gather.c: __tlb_gather_mmu()
```

<!-- page: 514 -->

这初始化了 struct mmu_gather 对象中的所有字段，在初始化之前将 active 设置为指向本地栈对象。

tlb_table_init() 简单地将 batch 设置为 NULL，__tlb_reset_range() 将标志以及起始和结束值重置为预设的初始值，如清单 7-57 所示。

```text
331  static inline void __tlb_reset_range(struct mmu_gather *tlb)
332  {
333          if (tlb->fullmm) {
334                  tlb->start = tlb->end = ~0;
335          } else {
336                  tlb->start = TASK_SIZE;
337                  tlb->end = 0;
338           }
339          tlb->freed_tables = 0;
340          tlb->cleared_ptes = 0;
341          tlb->cleared_pmds = 0;
342          tlb->cleared_puds = 0;
343          tlb->cleared_p4ds = 0;
344           /*
345           * Do not reset mmu_gather::vma_* fields here, we do not
346           * call into tlb_start_vma() again to set them if there is an
347           * intermediate flush.
348            */
349  }
Listing 7-57: include/asm-generic/tlb.h: __tlb_reset_range()
```

最后，我们调用函数 inc_tlb_flush_pending()，它递增 struct mm_struct->tlb_flush_pending 原子计数器，以指示有一个 TLB 刷新正在等待*。一旦刷新操作完成，该值将通过 dec_tlb_flush_pending() 递减，并通过 mm_tlb_flush_pending() 和 mm_tlb_flush_nested() 进行检查（后者用于嵌套情况）。

### 7.1.3 VMA 解除映射

### 一旦我们建立了 struct mmu_gather 对象，准备在其上执行 TLB 操作，我们就通过 unmap_vmas() 来执行：

```text
1698 /**
1699   * unmap_vmas - unmap a range of memory covered by a list of vma's
1700   * @tlb: address of the caller's struct mmu_gather
1701   * @vma: the starting vma
1702   * @start_addr: virtual address at which to start unmapping
```

*. 利用该值的主要位置之一是在 x86-64 特定的 pte_accessible() 中，用于确定在 ptep_clear_flush() 中使用的未映射条目。引入此函数是为了避免与并发的 NUMA 平衡操作发生数据竞争，该竞争在提交 20841405940e7: mm: fix TLB flush race between migration, and change_protection_range 中被提及。

<!-- page: 515 -->

```text
1703   * @end_addr: virtual address at which to end unmapping
1704   *
1705   * Unmap all pages in the vma list.
1706   *
1707   * Only addresses between `start' and `end' will be unmapped.
1708   *
1709   * The VMA list must be sorted in ascending virtual address order.
1710   *
1711   * unmap_vmas() assumes that the caller will flush the whole unmapped address
1712   * range after unmap_vmas() returns.  So the only responsibility here is to
1713   * ensure that any thus-far unmapped pages are flushed before unmap_vmas()
1714   * drops the lock and schedules.
1715   */
1716 void unmap_vmas(struct mmu_gather *tlb,
1717                  struct vm_area_struct *vma, unsigned long start_addr,
1718                  unsigned long end_addr)
1719 {
1720          struct mmu_notifier_range range;
1721          struct zap_details details = {
1722                  .zap_flags = ZAP_FLAG_DROP_MARKER,
1723                  /* Careful - we need to zap private pages too! */
1724                  .even_cows = true,
1725           };
1726
1727          mmu_notifier_range_init(&range, MMU_NOTIFY_UNMAP, 0, vma, vma->vm_mm,
1728                                  start_addr, end_addr);
1729          mmu_notifier_invalidate_range_start(&range);
1730          for ( ; vma && vma->vm_start < end_addr; vma = vma->vm_next)
1731                  unmap_single_vma(tlb, vma, start_addr, end_addr, &details);
1732          mmu_notifier_invalidate_range_end(&range);
1733 }
Listing 7-58: mm/memory.c: unmap_vmas()
```

MMU 通知器（MMU notifier）逻辑不在本书讨论范围内，但简而言之，它提供了一种机制，允许相关方（例如用于管理客户机内存的虚拟化技术）接收关键内存管理事件的 通知。

除此之外，我们建立一个 `struct zap_details` 状态，用于在清除（zap）地址范围时使用。清除地址范围内的页会移除它们的页表项，递减底层 `struct folio` 的 `->_mapcount`，并执行相关的清理工作。

`ZAP_FLAG_DROP_MARKER` 标志是 userfaultfd 特有的，因此不在本书讨论范围内。此外，我们设置了 `even_cows` 选项，因为在此实例中我们执行的是无条件的解除映射（unmapping）。

请注意，输入参数 `vma` 仅仅是该范围内的第一个 VMA，我们将对其进行迭代，并将每个 VMA 传递给 `unmap_single_vma()`（省略了不在讨论范围内的大页和 uprobe 处理），如清单 7-59 所示。

<!-- page: 516 -->

```text
1652 static void unmap_single_vma(struct mmu_gather *tlb,
1653                  struct vm_area_struct *vma, unsigned long start_addr,
1654                  unsigned long end_addr,
1655                  struct zap_details *details)
1656 {
1657          unsigned long start = max(vma->vm_start, start_addr);
1658          unsigned long end;
1659
1660          if (start >= vma->vm_end)
1661                  return;
1662          end = min(vma->vm_end, end_addr);
1663          if (end <= vma->vm_start)
1664                  return;
...
1669          if (unlikely(vma->vm_flags & VM_PFNMAP))
1670                  untrack_pfn(vma, 0, 0);
1671
1672          if (start != end) {
...
1694                          unmap_page_range(tlb, vma, start, end, details);
1695           }
1696 }
Listing 7-59: mm/memory.c: unmap_single_vma()
```

针对 PFN 映射的 untrack_pfn() 处理是特定于架构的，超出了本书的范围。除此之外，在将 start 和 end 限制在当前 VMA 范围内后，针对每个 VMA 的解除映射操作会被转发给 unmap_page_range()，该函数会清除指定 vma 中的页范围（page rage）。

### 7.1.4 清除内存范围

```text
Examining unmap_page_range():-
1631 void unmap_page_range(struct mmu_gather *tlb,
1632                               struct vm_area_struct *vma,
1633                               unsigned long addr, unsigned long end,
1634                               struct zap_details *details)
1635 {
1636          pgd_t *pgd;
1637          unsigned long next;
1638
1639          BUG_ON(addr >= end);
1640          tlb_start_vma(tlb, vma);
1641          pgd = pgd_offset(vma->vm_mm, addr);
1642          do {
1643                  next = pgd_addr_end(addr, end);
```

<!-- page: 517 -->

```text
1644                  if (pgd_none_or_clear_bad(pgd))
1645                          continue;
1646                  next = zap_p4d_range(tlb, vma, pgd, addr, next, details);
1647          } while (pgd++, addr = next, addr != end);
1648          tlb_end_vma(tlb, vma);
1649 }
Listing 7-60: mm/memory.c: unmap_page_range()
```

这遵循典型的页表遍历模式——通过 pgd_offset() 获取映射 addr 的 PGD 项的指针，然后通过 pgd_addr_end() 找到下一个 PGD 项。

它有一点不同，即使用了 pgd_none_or_clear_bad()，该函数通过 pgd_none() 检查 PGD 项是否为空，通过 pgd_bad() 检查其是否不符合预期，并在本例中清除该项。这在清除项的情况下是有意义的，因为如果该项已损坏，且我们打算清除它所表示的范围的一部分，那么修复它的最佳方式至少是使其在我们已知期望状态的部分保持一致。

页表层次结构中的下一层由 zap_p4d_range() 处理，我们稍后将回到这一点。

关于 MMU 聚集逻辑，我们可以在这里看到两个关键函数——tlb_start_vma() 和 tlb_end_vma()。

它们分别表示 TLB 刷新操作即将开始和即将结束。查看如清单 7-61 所示的 tlb_start_vma()。

```text
484  /*
485   * In the case of tlb vma handling, we can optimise these away in the
486   * case where we're doing a full MM flush.  When we're doing a munmap,
487   * the vmas are adjusted to only cover the region to be torn down.
488   */
489  static inline void tlb_start_vma(struct mmu_gather *tlb, struct vm_area_struct
*vma)
490  {
491          if (tlb->fullmm)
492                  return;
493
494          tlb_update_vma_flags(tlb, vma);
495  #ifndef CONFIG_MMU_GATHER_NO_FLUSH_CACHE
496          flush_cache_range(vma, vma->vm_start, vma->vm_end);
497  #endif
498  }
Listing 7-61: include/asm-generic/tlb.h: tlb_start_vma()
```

如果指定了 fullmm 标志，我们无论如何都在整个进程地址空间上执行此操作，因此无需考虑单独的 VMA，在这种情况下，该函数直接退出。当然，在 unmap_region() 操作的上下文中，此标志不会被设置。

<!-- page: 518 -->

调用 flush_cache_range() 函数是为了确保在那些需要手动执行缓存维护操作的体系结构上，VMA 范围的 TLB 缓存保持一致；而本书重点介绍的 x86-64 体系结构则不需要此操作。

无论如何，都会调用 tlb_update_vma_flags() 函数，该函数会根据 VMA 的状态更新 struct mmu_gather 对象中的状态，如清单 7-62 所示。

```text
397  static inline void
398  tlb_update_vma_flags(struct mmu_gather *tlb, struct vm_area_struct *vma)
399  {
400           /*
401           * flush_tlb_range() implementations that look at VM_HUGETLB (tile,
402           * mips-4k) flush only large pages.
403            *
404           * flush_tlb_range() implementations that flush I-TLB also flush D-TLB
405           * (tile, xtensa, arm), so it's ok to just add VM_EXEC to an existing
406           * range.
407            *
408           * We rely on tlb_end_vma() to issue a flush, such that when we reset
409           * these values the batch is empty.
410            */
411          tlb->vma_huge = is_vm_hugetlb_page(vma);
412          tlb->vma_exec = !!(vma->vm_flags & VM_EXEC);
413          tlb->vma_pfn  = !!(vma->vm_flags & (VM_PFNMAP|VM_MIXEDMAP));
414  }
Listing 7-62: include/asm-generic/tlb.h: tlb_update_vma_flags()
```

为了使本分析的顺序与内核中步骤实际发生的顺序保持一致，我们将回到 `tlb_end_vma()`，即在执行 zap 操作时调用该函数的位置。

### 返回到如清单 7-63 所示的页表遍历过程。

```text
1612 static inline unsigned long zap_p4d_range(struct mmu_gather *tlb,
1613                                  struct vm_area_struct *vma, pgd_t *pgd,
1614                                  unsigned long addr, unsigned long end,
1615                                  struct zap_details *details)
1616 {
1617          p4d_t *p4d;
1618          unsigned long next;
1619
1620          p4d = p4d_offset(pgd, addr);
1621          do {
1622                  next = p4d_addr_end(addr, end);
1623                  if (p4d_none_or_clear_bad(p4d))
1624                          continue;
1625                  next = zap_pud_range(tlb, vma, p4d, addr, next, details);
1626          } while (p4d++, addr = next, addr != end);
```

<!-- page: 519 -->

```text
1627
1628          return addr;
1629 }
Listing 7-63: mm/memory.c: zap_p4d_range()
```

这与 `unmap_page_range()`（参见清单 7-60）类似，只是引用了 P4D 等效函数——`p4d_offset()`、`p4d_addr_end()` 和 `p4d_none_or_clear_bad()`。

### 检查 PUD 等效部分（省略超出范围的大页和设备映射处理），如清单 7-64 所示。

```text
1583 static inline unsigned long zap_pud_range(struct mmu_gather *tlb,
1584                                  struct vm_area_struct *vma, p4d_t *p4d,
1585                                  unsigned long addr, unsigned long end,
1586                                  struct zap_details *details)
1587 {
1588          pud_t *pud;
1589          unsigned long next;
1590
1591          pud = pud_offset(p4d, addr);
1592          do {
1593                  next = pud_addr_end(addr, end);
...
1602                  if (pud_none_or_clear_bad(pud))
1603                          continue;
1604                  next = zap_pmd_range(tlb, vma, pud, addr, next, details);
...
1607          } while (pud++, addr = next, addr != end);
1608
1609          return addr;
1610 }
Listing 7-64: mm/memory.c: zap_pud_range()
```

这与上面两个层级类似，只是引用了 PUD 等效函数——`pud_offset()`、`pud_addr_end()` 和 `pud_none_or_clear_bad()`。

检查 PMD 等效部分（省略超出范围的交换、大页和设备映射处理），如清单 7-65 所示。

```text
1537 static inline unsigned long zap_pmd_range(struct mmu_gather *tlb,
1538                                  struct vm_area_struct *vma, pud_t *pud,
1539                                  unsigned long addr, unsigned long end,
1540                                  struct zap_details *details)
1541 {
1542          pmd_t *pmd;
1543          unsigned long next;
1544
1545          pmd = pmd_offset(pud, addr);
1546          do {
```

<!-- page: 520 -->

```text
1547                  next = pmd_addr_end(addr, end);
...
1566                    /*
1567                   * Here there can be other concurrent MADV_DONTNEED or
1568                   * trans huge page faults running, and if the pmd is
1569                   * none or trans huge it can change under us. This is
1570                   * because MADV_DONTNEED holds the mmap_lock in read
1571                   * mode.
1572                     */
1573                  if (pmd_none_or_trans_huge_or_clear_bad(pmd))
1574                          goto next;
1575                  next = zap_pte_range(tlb, vma, pmd, addr, next, details);
1576 next:
...
1578          } while (pmd++, addr = next, addr != end);
1579
1580          return addr;
1581 }
Listing 7-65: mm/memory.c: zap_pmd_range()
```

这保留了之前看到的大部分逻辑，不同之处在于 `pmd_none_or_trans_huge_or_clear_bad()` 包含了大页逻辑，这超出了本节范围。否则，`pmd_offset()` 和 `pmd_addr_end()` 函数遵循既定模式。

最后，我们到达执行该操作的关键函数 `zap_pte_range()`（省略超出范围的交换、迁移、userfaultfd 和硬件毒化逻辑），如清单 7-66 所示。

```text
1402 static unsigned long zap_pte_range(struct mmu_gather *tlb,
1403                                  struct vm_area_struct *vma, pmd_t *pmd,
1404                                  unsigned long addr, unsigned long end,
1405                                  struct zap_details *details)
1406 {
1407          struct mm_struct *mm = tlb->mm;
1408          int force_flush = 0;
1409          int rss[NR_MM_COUNTERS];
1410          spinlock_t *ptl;
1411          pte_t *start_pte;
1412          pte_t *pte;
1413          swp_entry_t entry;
1414
1415          tlb_change_page_size(tlb, PAGE_SIZE);
1416 again:
1417          init_rss_vec(rss);
1418          start_pte = pte_offset_map_lock(mm, pmd, addr, &ptl);
1419          pte = start_pte;
1420          flush_tlb_batched_pending(mm);
1421          arch_enter_lazy_mmu_mode();
```

<!-- page: 521 -->

```text
Listing 7-66: mm/memory.c: zap_pte_range() preface
```

### 我们首先通过 tlb_change_page_size() 将页大小设置为 PAGE_SIZE，这仅与大页处理相关。

rss 数组通过 init_rss_vec() 清零，与起始地址 addr 关联的页表项（PTE entry）通过 pte_offset_map_lock() 赋值给 start_pte，同时获取 PTE 锁。这也赋值给了 pte。

最后，这里调用了两个有趣的函数——arch_enter_lazy_mmu_mode()，它仅与 x86 半虚拟化以及 powerpc 和 sparc 架构相关（因此不在讨论范围内），以及如清单 7-67 所示的 flush_tlb_batched_pending()。

```text
706  /*
707   * Reclaim unmaps pages under the PTL but do not flush the TLB prior to
708   * releasing the PTL if TLB flushes are batched. It's possible for a parallel
709   * operation such as mprotect or munmap to race between reclaim unmapping
710   * the page and flushing the page. If this race occurs, it potentially allows
711   * access to data via a stale TLB entry. Tracking all mm's that have TLB
712   * batching in flight would be expensive during reclaim so instead track
713   * whether TLB batching occurred in the past and if so then do a flush here
714   * if required. This will cost one additional flush per reclaim cycle paid
715   * by the first operation at risk such as mprotect and mumap.
716   *
717   * This must be called under the PTL so that an access to tlb_flush_batched
718   * that is potentially a "reclaim vs mprotect/munmap/etc" race will
synchronise
719   * via the PTL.
720   */
721  void flush_tlb_batched_pending(struct mm_struct *mm)
722  {
723          int batch = atomic_read(&mm->tlb_flush_batched);
724          int pending = batch & TLB_FLUSH_BATCH_PENDING_MASK;
725          int flushed = batch >> TLB_FLUSH_BATCH_FLUSHED_SHIFT;
726
727          if (pending != flushed) {
728                  flush_tlb_mm(mm);
729                    /*
730                   * If the new TLB flushing is pending during flushing, leave
731                   * mm->tlb_flush_batched as is, to avoid losing flushing.
732                     */
733                  atomic_cmpxchg(&mm->tlb_flush_batched, batch,
734                                 pending | (pending <<
TLB_FLUSH_BATCH_FLUSHED_SHIFT));
735           }
736  }
```

<!-- page: 522 -->

```text
Listing 7-67: mm/rmap.c: flush_tlb_batched_pending()
```

正如该函数名称所暗示的，它刷新任何待处理的批量 TLB 操作。这通过 struct mm_struct->tlb_flush_batched 字段进行跟踪。

该字段用于跟踪在 try_to_unmap() 中通过反向映射进行内存回收时使用的待处理和已刷新的 TLB 操作。我们将在内存回收章节中详细探讨这一点。实际的刷新通过 flush_tlb_mm() 执行，该函数在整个进程地址空间范围内执行 TLB 刷新。这最终将该操作委托给架构特定的 flush_tlb_mm_range()，我们将稍后对其进行研究。

回到 zap_pte_range()，我们进入其主循环（省略了不在范围内的 userfaultfd、交换空间、迁移和硬件中毒逻辑），如清单 ?? 所示。

```text
1422          do {
1423                  pte_t ptent = *pte;
1424                  struct page *page;
1425
1426                  if (pte_none(ptent))
1427                          continue;
1428
1429                  if (need_resched())
1430                          break;
1431
1432                  if (pte_present(ptent)) {
1433                          page = vm_normal_page(vma, addr, ptent);
1434                          if (unlikely(!should_zap_page(details, page)))
1435                                  continue;
1436                          ptent = ptep_get_and_clear_full(mm, addr, pte,
1437                                                                tlb->fullmm);
1438                          tlb_remove_tlb_entry(tlb, pte, addr);
...
1441                          if (unlikely(!page))
1442                                  continue;
1443
1444                          if (!PageAnon(page)) {
1445                                  if (pte_dirty(ptent)) {
1446                                          force_flush = 1;
1447                                          set_page_dirty(page);
1448                                     }
1449                                  if (pte_young(ptent) &&
1450                                      likely(!(vma->vm_flags & VM_SEQ_READ)))
1451                                          mark_page_accessed(page);
1452                            }
1453                          rss[mm_counter(page)]--;
1454                          page_remove_rmap(page, vma, false);
1455                          if (unlikely(page_mapcount(page) < 0))
```

<!-- page: 523 -->

```text
1456                                  print_bad_pte(vma, addr, ptent, page);
1457                          if (unlikely(__tlb_remove_page(tlb, page))) {
1458                                  force_flush = 1;
1459                                  addr += PAGE_SIZE;
1460                                  break;
1461                            }
1462                          continue;
1463                    }
...
1508          } while (pte++, addr += PAGE_SIZE, addr != end);
Listing 7-68: mm/memory.c: zap_pte_range() main loop
```

此处的顶层逻辑通过 pte_none() 检查页表项（PTE entry）是否为空，或通过 pte_present() 检查其是否不存在——如果其中任何一种情况成立，则无需采取任何操作。此逻辑还调用 need_resched() 以确定是否适合重新调度（跳出循环以执行此操作），因为解除映射可能是一个耗时较长的操作。

与映射关联的页通过 vm_normal_page() 获取（有关此函数以及将返回 NULL 的特殊映射的详细信息，请参见第 6.12 节）。

### 接下来，我们调用 should_zap_page() 来确定 struct page 对象是否可以被清除（zap），如清单 7-69 所示。

```text
1364 /* Decides whether we should zap this page with the page pointer specified */
1365 static inline bool should_zap_page(struct zap_details *details, struct page *
page)
1366 {
1367          /* If we can make a decision without *page.. */
1368          if (should_zap_cows(details))
1369                  return true;
1370
1371          /* E.g. the caller passes NULL for the case of a zero page */
1372          if (!page)
1373                  return true;
1374
1375          /* Otherwise we should only zap non-anon pages */
1376          return !PageAnon(page);
1377 }
Listing 7-69: mm/memory.c: should_zap_page()
```

这主要确定该页是否为写时复制（即匿名）页。除非设置了 struct zap_details->even_cows 标志（由 should_zap_cows() 检查——注意，如果未提供 details，则默认会执行此操作），否则不会执行清除操作。

下一步比较微妙——ptep_get_and_clear_full() 会重新获取 PTE 并清除 PTE 项。这一点很重要，因为在 TLB 操作之前，我们必须确保页表项不指向该页的条目

<!-- page: 524 -->

### 我们正在清除，否则 TLB 可能会立即被重新填充过时的条目。

### TLB 条目通过 tlb_remove_tlb_entry() 标记为已移除，如清单 7-70 所示。

```text
556  /**
557   * tlb_remove_tlb_entry - remember a pte unmapping for later tlb invalidation.
558   *
559   * Record the fact that pte's were really unmapped by updating the range,
560   * so we can later optimise away the tlb invalidate.   This helps when
561   * userspace is unmapping already-unmapped pages, which happens quite a lot.
562   */
563  #define tlb_remove_tlb_entry(tlb, ptep, address)                \
564          do {                                                    \
565                  tlb_flush_pte_range(tlb, address, PAGE_SIZE);   \
566                  __tlb_remove_tlb_entry(tlb, ptep, address);     \
567          } while (0)
Listing 7-70: include/asm-generic/tlb.h: tlb_remove_tlb_entry()
```

__tlb_remove_tlb_entry() 函数用于那些需要手动 TLB 缓存维护以指示条目将被移除的架构，然而对于 x86-64 而言，这是一个空操作。

### 检查清单 7-71 中所示的 tlb_flush_pte_range()。

```text
520  /*
521   * tlb_flush_{pte|pmd|pud|p4d}_range() adjust the tlb->start and tlb->end,
522   * and set corresponding cleared_*.
523   */
524  static inline void tlb_flush_pte_range(struct mmu_gather *tlb,
525                                       unsigned long address, unsigned long size
)
526  {
527          __tlb_adjust_range(tlb, address, size);
528          tlb->cleared_ptes = 1;
529  }
Listing 7-71: include/asm-generic/tlb.h: tlb_flush_pte_range()
```

这标记了 PTE 已被清除，并通过 __tlb_adjust_range() 更新 struct mmu_gather 的范围参数，如清单 7-72 所示。

```text
323  static inline void __tlb_adjust_range(struct mmu_gather *tlb,
324                                        unsigned long address,
325                                        unsigned int range_size)
326  {
327          tlb->start = min(tlb->start, address);
328          tlb->end = max(tlb->end, address + range_size);
329  }
```

<!-- page: 525 -->

```text
Listing 7-72: include/asm-generic/tlb.h: __tlb_adjust_range()
```

当我们遍历每个页表项（PTE）时，我们会调整起始值和结束值，以便在遍历结束时，这些值等于一个涵盖所有待移除映射（以及可能的一些间隙）的范围。

在此时，我们检查是否正在处理特殊映射——即不存在 `struct page` 的映射（有关此内容的更多详细信息，请参见第 6.12 节），如果是这样，我们无需执行进一步的操作。否则，我们处理页对象：

- 如果该页不是匿名页（即 `PageAnon()` 为假）：
  - 特别注意确保底层页簇被正确标记为脏页，以保证脏页能够被正确回写，通过 `set_page_dirty()` 最终调用 `folio_mark_dirty()`（有关此内容的更多详细信息，请参见页缓存章节）。设置 `force_flush` 标志以确保在 PTE 锁下立即发生 TLB 刷新，而不是进行批量处理，否则竞争的写回操作可能会尝试刷新 TLB，发现空的 PTE 条目，并在开始写回之前未能正确等待过时的 TLB 条目被失效。
  - 同样，如果页最近被访问过，如由 `pte_young()` 检查的 `_PAGE_ACCESSED` 页表标志所示，并且 VMA 上未设置 `VM_SEQ_READ` 标志，表明该页可能确实很快再次被访问，尽管不是从当前映射访问，则通过 `mark_page_accessed()`（最终调用 `folio_mark_accessed()`）更新底层页簇。

在此之后，使用 `mm_counter()` 来识别要递减的统计项，更新包含各种不同类型页统计信息的 `rss` 字段。

通过 `page_remove_rmap()` 将该页标记为从反向映射中移除，这对于拆除虚拟映射（因此是现在正在解除映射的 PTE）与底层页之间的链接非常重要（省略了超出范围的 cgroup 和大页逻辑），如清单 7-73 所示。

```text
1421 /**
1422   * page_remove_rmap - take down pte mapping from a page
1423   * @page:       page to remove mapping from
1424   * @vma:        the vm area from which the mapping is removed
1425   * @compound:   uncharge the page as compound or small page
1426   *
1427   * The caller needs to hold the pte lock.
1428   */
1429 void page_remove_rmap(struct page *page,
1430          struct vm_area_struct *vma, bool compound)
1431 {
...
1434          if (!PageAnon(page)) {
```

<!-- page: 526 -->

```text
1435                  page_remove_file_rmap(page, compound);
1436                  goto out;
1437           }
...
1444          /* page still mapped by someone else? */
1445          if (!atomic_add_negative(-1, &page->_mapcount))
1446                  goto out;
1447
1448           /*
1449           * We use the irq-unsafe __{inc|mod}_zone_page_stat because
1450           * these counters are not modified in interrupt context, and
1451           * pte lock(a spinlock) is held, which implies preemption disabled.
1452            */
1453          __dec_lruvec_page_state(page, NR_ANON_MAPPED);
...
1458           /*
1459           * It would be tidy to reset the PageAnon mapping here,
1460           * but that might overwrite a racing page_add_anon_rmap
1461           * which increments mapcount after us but sets mapping
1462           * before us: so leave the reset to free_unref_page,
1463           * and remember that it's only reliable while mapped.
1464           * Leaving it set also helps swapoff to reinstate ptes
1465           * faster for those pages still in swapcache.
1466            */
1467 out:
...
1470          munlock_vma_page(page, vma, compound);
1471 }
Listing 7-73: mm/rmap.c: page_remove_rmap()
```

值得注意的是，实际上在此阶段并不会清除 mapped 字段。请注意，反向映射按其性质并不提供连接虚拟内存区域（VMA）与页的数据结构（这必须通过遍历页表来确定），而是页簇通过其 mapping 字段链接到页缓存条目或 struct anon_vma 对象。

这里的关键在于 struct folio->_mapcount 字段被递减。重要的是，该字段在首次分配时初始化为 -1，因此 0 表示它被单个映射映射，1 表示被 2 个映射映射，依此类推。因此，这个 atomic_add_negative() 调用会减去 1，如果结果现在为负数则返回 true。如果不是，则该页被其他人映射。

如果情况并非如此，我们会更新统计信息，并通过 munlock_vma_page() 解锁该页，前提是该页之前是通过 mlock() 加锁的。

如果该页实际上并非匿名页，则会转而调用 page_remove_file_rmap()（此处省略了超出范围的大页逻辑），如清单 7-74 所示。

```text
1342 static void page_remove_file_rmap(struct page *page, bool compound)
1343 {
```

<!-- page: 527 -->

```text
1344          int i, nr = 0;
...
1372                  if (atomic_add_negative(-1, &page->_mapcount))
1373                            nr++;
...
1376          if (nr)
1377                  __mod_lruvec_page_state(page, NR_FILE_MAPPED, -nr);
1378 }
Listing 7-74: mm/rmap.c: page_remove_file_rmap()
```

这实际上执行了相同的功能。回到 zap_pte_range()（清单 7-68），在检查映射计数（mapcount）有效之后（注意 page_mapcount() 返回的是 _mapcount 字段加 1 的值），会调用 __tlb_remove_page() 来执行移除该页的操作。如果此操作失败，则强制进行完全刷新（full flush）并中止循环。

```text
The __tlb_remove_page() function invokes __tlb_remove_page_size() in turn,
passing PAGE_SIZE as the page_size argument.
```

### 这将页添加到活动批次（active batch）的 struct mmu_gather_batch 对象中，如清单 7-75 所示。

```text
79  bool __tlb_remove_page_size(struct mmu_gather *tlb, struct page *page, int
page_size)
80  {
81          struct mmu_gather_batch *batch;
82
83          VM_BUG_ON(!tlb->end);
84
85  #ifdef CONFIG_MMU_GATHER_PAGE_SIZE
86          VM_WARN_ON(tlb->page_size != page_size);
87  #endif
88
89          batch = tlb->active;
90           /*
91           * Add the page and check if we are full. If so
92           * force a flush.
93            */
94          batch->pages[batch->nr++] = page;
95          if (batch->nr == batch->max) {
96                  if (!tlb_next_batch(tlb))
97                          return true;
98                  batch = tlb->active;
99           }
100          VM_BUG_ON_PAGE(batch->nr > batch->max, page);
101
102          return false;
103  }
Listing 7-75: mm/mmu_gather.c: __tlb_remove_page_size()
```

<!-- page: 528 -->

我们只是将页添加到活动批次的 pages 数组中，然后检查该批次是否已满。如果已满，则调用 tlb_next_batch() 以获取下一个批次（如果可能），并指示其是否成功。

### 考察清单 7-76 中所示的 tlb_next_batch()。

```text
17  static bool tlb_next_batch(struct mmu_gather *tlb)
18  {
19          struct mmu_gather_batch *batch;
20
21          batch = tlb->active;
22          if (batch->next) {
23                  tlb->active = batch->next;
24                  return true;
25           }
26
27          if (tlb->batch_count == MAX_GATHER_BATCH_COUNT)
28                  return false;
29
30          batch = (void *)__get_free_pages(GFP_NOWAIT | __GFP_NOWARN, 0);
31          if (!batch)
32                  return false;
33
34           tlb->batch_count++;
35          batch->next = NULL;
36          batch->nr   = 0;
37          batch->max  = MAX_GATHER_BATCH;
38
39          tlb->active->next = batch;
40          tlb->active = batch;
41
42          return true;
43  }
Listing 7-76: mm/mmu_gather.c: tlb_next_batch()
```

这检查了该批次是否已有可用的下一个批次对象，如果有则激活它；否则检查 struct mmu_gather 对象的 batch_count 是否超过 MAX_GATHER_BATCH_COUNT，后者是包含 10,000 个页的批次数量（对于 x86-64 架构为 19）。

每个批次中的最大页数由分配用于存储批次和页数组的页中剩余的大小决定，即 MAX_GATHER_BATCH，在 x86-64 上等于 509。

最后一次回到 zap_pte_range()（清单 7-68），其中 zap_pte_range() 操作的最终处理如清单 7-77 所示。

```text
1510          add_mm_rss_vec(mm, rss);
1511          arch_leave_lazy_mmu_mode();
1512
1513          /* Do the actual TLB flush before dropping ptl */
```

<!-- page: 529 -->

```text
1514          if (force_flush)
1515                  tlb_flush_mmu_tlbonly(tlb);
1516          pte_unmap_unlock(start_pte, ptl);
1517
1518           /*
1519           * If we forced a TLB flush (either due to running out of
1520           * batch buffers or because we needed to flush dirty TLB
1521           * entries before releasing the ptl), free the batched
1522           * memory too. Restart if we didn't do everything.
1523            */
1524          if (force_flush) {
1525                  force_flush = 0;
1526                  tlb_flush_mmu(tlb);
1527           }
1528
1529          if (addr != end) {
1530                  cond_resched();
1531                  goto again;
1532           }
1533
1534          return addr;
1535 }
Listing 7-77: mm/memory.c: zap_pte_range() finalisation
```

首先，这通过 add_mm_rss_vec() 注册 RSS 统计信息的变化，并通过 arch_leave_lazy_mmu_mode() 退出架构特定的懒惰 MMU 模式（仅对 SPARC 相关）。

如果必须强制刷新，则在通过 pte_unmap_unlock() 释放 PTE 锁之前调用 tlb_flush_mmu_tlbonly()（我们将在下文第 7.1.6 节中回到此话题），以避免与回写发生竞争（前文已讨论）。请注意，这仅刷新该范围，并不释放底层页。

### 最后，在释放锁之后，执行刷新操作，并通过 tlb_flush_mmu() 释放页。

如果我们不得不跳出循环，我们会通过 cond_resched() 有条件地重新调度，以防需要执行任何更紧急的任务，然后跳转到 again 标签处。

### 回到 unmap_page_range()，如清单 7-78 所示，在每个 VMA 被刷新后，它会调用 tlb_end_vma()。

```text
500  static inline void tlb_end_vma(struct mmu_gather *tlb, struct vm_area_struct *
vma)
501  {
502          if (tlb->fullmm)
503                  return;
504
505           /*
506           * VM_PFNMAP is more fragile because the core mm will not track the
```

<!-- page: 530 -->

```text
507           * page mapcount -- there might not be page-frames for these PFNs
after
508           * all. Force flush TLBs for such ranges to avoid munmap() vs
509           * unmap_mapping_range() races.
510            */
511          if (tlb->vma_pfn || !IS_ENABLED(CONFIG_MMU_GATHER_MERGE_VMAS)) {
512                    /*
513                   * Do a TLB flush and reset the range at VMA boundaries; this
avoids
514                   * the ranges growing with the unused space between
consecutive VMAs.
515                     */
516                  tlb_flush_mmu_tlbonly(tlb);
517           }
518  }
Listing 7-78: include/asm-generic/tlb.h: tlb_end_vma()
```

这特别小心地避免仅 PFN 映射（参见第 6.12 节以获取更多关于此的信息）中的竞争条件。最后，unmap_region() 调用 free_pgtables() 以清除页表（参见下文第 7.1.5 节），然后调用 tlb_finish_mmu() 以完成批量 TLB 操作，如清单 7-79 所示。

```text
318  /**
319   * tlb_finish_mmu - finish an mmu_gather structure
320   * @tlb: the mmu_gather structure to finish
321   *
322   * Called at the end of the shootdown operation to free up any resources that
323   * were required.
324   */
325  void tlb_finish_mmu(struct mmu_gather *tlb)
326  {
327           /*
328           * If there are parallel threads are doing PTE changes on same range
329           * under non-exclusive lock (e.g., mmap_lock read-side) but defer TLB
330           * flush by batching, one thread may end up seeing inconsistent PTEs
331           * and result in having stale TLB entries.  So flush TLB forcefully
332           * if we detect parallel PTE batching threads.
333            *
334           * However, some syscalls, e.g. munmap(), may free page tables, this
335           * needs force flush everything in the given range. Otherwise this
336           * may result in having stale TLB entries for some architectures,
337           * e.g. aarch64, that could specify flush what level TLB.
338            */
339          if (mm_tlb_flush_nested(tlb->mm)) {
340                    /*
341                   * The aarch64 yields better performance with fullmm by
342                   * avoiding multiple CPUs spamming TLBI messages at the
```

<!-- page: 531 -->

```text
343                   * same time.
344                     *
345                   * On x86 non-fullmm doesn't yield significant difference
346                   * against fullmm.
347                     */
348                  tlb->fullmm = 1;
349                  __tlb_reset_range(tlb);
350                  tlb->freed_tables = 1;
351           }
352
353          tlb_flush_mmu(tlb);
354
355  #ifndef CONFIG_MMU_GATHER_NO_GATHER
356          tlb_batch_list_free(tlb);
357  #endif
358          dec_tlb_flush_pending(tlb->mm);
359  }
Listing 7-79: mm/mmu_gather.c: tlb_finish_mmu()
```

这通过调用谓词函数 mm_tlb_flush_nested()（它简单地检查 struct mm_struct->tlb_flush_pending 是否大于 1）来检查是否已发起另一个 TLB 刷新，如果是这种情况，则切换到刷新整个进程地址空间。

### 实际的刷新和内存释放是通过 tlb_flush_mmu() 执行的，我们在第 7.1.6 节中讨论它。

完成此操作后，通过 tlb_batch_list_free() 释放批量列表，最后通过 dec_tlb_flush_pending() 递减并发 TLB 刷新的数量。

### 7.1.5 释放页表

### 页表通过 free_pgtables() 释放（省略了超出范围的大页逻辑）：

```text
405  void free_pgtables(struct mmu_gather *tlb, struct vm_area_struct *vma,
406                  unsigned long floor, unsigned long ceiling)
407  {
408          while (vma) {
409                  struct vm_area_struct *next = vma->vm_next;
410                  unsigned long addr = vma->vm_start;
411
412                    /*
413                   * Hide vma from rmap and truncate_pagecache before freeing
414                   * pgtables
415                     */
416                  unlink_anon_vmas(vma);
417                  unlink_file_vma(vma);
```

<!-- page: 532 -->

```text
...
423                            /*
424                           * Optimization: gather nearby vmas into one call down
425                              */
426                          while (next && next->vm_start <= vma->vm_end +
PMD_SIZE
427                                 && !is_vm_hugetlb_page(next)) {
428                                  vma = next;
429                                  next = vma->vm_next;
430                                  unlink_anon_vmas(vma);
431                                  unlink_file_vma(vma);
432                            }
433                          free_pgd_range(tlb, addr, vma->vm_end,
434                                  floor, next ? next->vm_start : ceiling);
...
436                  vma = next;
437           }
438  }
Listing 7-80: mm/memory.c: free_pgtables()
```

这既移除了页表，又通过 unlink_anon_vmas()（参见第 7.0.14 节对此的描述）解除反向映射，并通过 unlink_file_vma() 解除文件映射对象，如清单 7-81 所示。

```text
118  /*
119   * Unlink a file-based vm structure from its interval tree, to hide
120   * vma from rmap and vmtruncate before freeing its page tables.
121   */
122  void unlink_file_vma(struct vm_area_struct *vma)
123  {
124          struct file *file = vma->vm_file;
125
126          if (file) {
127                  struct address_space *mapping = file->f_mapping;
128                  i_mmap_lock_write(mapping);
129                  __remove_shared_vm_struct(vma, file, mapping);
130                  i_mmap_unlock_write(mapping);
131           }
132  }
Listing 7-81: mm/mmap.c: unlink_file_vma()
```

这通过 __remove_shared_vm_struct() 从 struct address_space 的区间树中移除 VMA 对象（省略了与 x86-64 无关的、超出范围的手动缓存维护逻辑），如清单 7-82 所示。

```text
104  /*
105   * Requires inode->i_mapping->i_mmap_rwsem
106   */
```

<!-- page: 533 -->

```text
107  static void __remove_shared_vm_struct(struct vm_area_struct *vma,
108                  struct file *file, struct address_space *mapping)
109  {
110          if (vma->vm_flags & VM_SHARED)
111                  mapping_unmap_writable(mapping);
...
114          vma_interval_tree_remove(vma, &mapping->i_mmap);
...
116  }
Listing 7-82: mm/mmap.c: __remove_shared_vm_struct()
```

如果映射是共享的，则通过 mapping_unmap_writable() 原子地递减 struct address_space->i_mmap_writable 计数器，以指示一个潜在可写的页缓存对象已被解除映射。无论如何，它都会从页缓存对象的区间树中移除该 VMA。

重要的是要退后一步，考虑我们在这里做什么——我们正在从所有位于提供给函数的 VMA 及其之后的 VMA（即要解除映射的 VMA 范围中的第一个）中移除这些反向映射链接。

这似乎会影响不相关的 VMA，然而该调用隐含地假设这里正在处理的 VMA（其中 vma 是第一个）已经被拆分，并且范围内的所有 VMA 仅跨越正在释放的范围，并且未附加到进程地址空间中的其他 VMA。

对于解除映射操作，`unmap_region()` 从 `__do_munmap()` 中被调用，后者通过 `detach_vmas_to_be_unmapped()` 执行此分离操作（有关内存映射的更多通用信息，请参阅第 5 章）。

因此，我们可以优化该操作，并为每个 VMA 批量处理页表移除和反向映射解链。

请注意，由于我们已经清除了每个映射的 PTE 条目，因此无需担心此任务。我们释放页表的粒度始终在 PMD 级别，因为每个 PMD 条目跨越整个 PTE 目录页，例如在 x86-64 上，为 2 MiB 的映射。只有当我们确定可以释放这样的范围时，我们才会释放底层的 PTE 目录。

我们将要释放的 PMD 级别地址范围传递给 `free_pgd_range()`（省略了大页逻辑），如清单 7-83 所示。

```text
340  /*
341   * This function frees user-level page tables of a process.
342   */
343  void free_pgd_range(struct mmu_gather *tlb,
344                          unsigned long addr, unsigned long end,
345                          unsigned long floor, unsigned long ceiling)
346  {
347          pgd_t *pgd;
348          unsigned long next;
349
```

<!-- page: 534 -->

```text
350           /*
351           * The next few lines have given us lots of grief...
352            *
353           * Why are we testing PMD* at this top level?  Because often
354           * there will be no work to do at all, and we'd prefer not to
355           * go all the way down to the bottom just to discover that.
356            *
357           * Why all these "- 1"s?  Because 0 represents both the bottom
358           * of the address space and the top of it (using -1 for the
359           * top wouldn't help much: the masks would do the wrong thing).
360           * The rule is that addr 0 and floor 0 refer to the bottom of
361           * the address space, but end 0 and ceiling 0 refer to the top
362           * Comparisons need to use "end - 1" and "ceiling - 1" (though
363           * that end 0 case should be mythical).
364            *
365           * Wherever addr is brought up or ceiling brought down, we must
366           * be careful to reject "the opposite 0" before it confuses the
367           * subsequent tests.  But what about where end is brought down
368           * by PMD_SIZE below? no, end can't go down to 0 there.
369            *
370           * Whereas we round start (addr) and ceiling down, by different
371           * masks at different levels, in order to test whether a table
372           * now has no other vmas using it, so can be freed, we don't
373           * bother to round floor or end up - the tests don't need that.
374            */
375
376          addr &= PMD_MASK;
377          if (addr < floor) {
378                  addr += PMD_SIZE;
379                  if (!addr)
380                          return;
381           }
382          if (ceiling) {
383                  ceiling &= PMD_MASK;
384                  if (!ceiling)
385                          return;
386           }
387          if (end - 1 > ceiling - 1)
388                  end -= PMD_SIZE;
389          if (addr > end - 1)
390                  return;
...
396          pgd = pgd_offset(tlb->mm, addr);
397          do {
398                  next = pgd_addr_end(addr, end);
399                  if (pgd_none_or_clear_bad(pgd))
400                          continue;
```

<!-- page: 535 -->

```text
401                  free_p4d_range(tlb, pgd, addr, next, floor, ceiling);
402          } while (pgd++, addr = next, addr != end);
403  }
Listing 7-83: mm/memory.c: free_pgd_range()
```

初始操作相当复杂，正如那个非常大的注释所暗示的那样：

- 我们在此处（而不是稍后）执行测试，以确保范围在 PMD 粒度上是有效的（值得注意的是，这也是页表解除映射操作实际执行的粒度），以便快速退出无操作（no-op）情况。

- 我们用零表示地址范围的底部和顶部，因此为了执行正确的比较，我们必须从上限中减去 1，因此所有针对 `end` 和 `ceiling` 的比较都必须递减 1。

- 当在 `addr < floor` 分支中将 `PMD_SIZE` 加到 `addr` 时，我们显式检查溢出，如果发生则返回。这表明 `addr` 小于 `floor`，但 PMD 对齐的 `floor` 位于地址空间的末尾。

- 如果 `ceiling`（对齐到 PMD 大小，且不为 0，0 表示地址空间的顶部）等于零，则意味着我们跨越的映射不足一个 PTE 目录的量，因此无法确定在 PMD 级别释放是安全的，所以必须中止。

- 如果现在 PMD 对齐的 `ceiling` 超过 `end` 值，这意味着我们必须向下舍入 `end` 以保持其低于 `ceiling`。如果这导致 `addr` 不再在范围内，我们退出。

在此之后，我们执行相当典型的页表遍历，将下一层级的操作推迟给 `free_p4d_range()`。请注意，上一层级的条目在下一层级被清除，即 P4D 释放函数将清除 PGD 条目，PUD 释放函数将清除 P4D 条目，依此类推。

```text
307  static inline void free_p4d_range(struct mmu_gather *tlb, pgd_t *pgd,
308                                  unsigned long addr, unsigned long end,
309                                  unsigned long floor, unsigned long ceiling)
310  {
311          p4d_t *p4d;
312          unsigned long next;
313          unsigned long start;
314
315          start = addr;
316          p4d = p4d_offset(pgd, addr);
317          do {
318                  next = p4d_addr_end(addr, end);
319                  if (p4d_none_or_clear_bad(p4d))
```

<!-- page: 536 -->

```text
320                          continue;
321                  free_pud_range(tlb, p4d, addr, next, floor, ceiling);
322          } while (p4d++, addr = next, addr != end);
323
324          start &= PGDIR_MASK;
325          if (start < floor)
326                  return;
327          if (ceiling) {
328                  ceiling &= PGDIR_MASK;
329                  if (!ceiling)
330                          return;
331           }
332          if (end - 1 > ceiling - 1)
333                  return;
334
335          p4d = p4d_offset(pgd, start);
336          pgd_clear(pgd);
337          p4d_free_tlb(tlb, p4d, start);
338  }
Listing 7-84: mm/memory.c: free_p4d_range()
```

这首先执行 PUD 级别的页表释放，然后清除包含的 PGD 条目。这是通过 `p4d_offset()` 获取 P4D 条目，在通过 `pgd_clear()` 清除 PGD 条目之前，通过 `p4d_free_tlb()` 执行 TLB 状态更新来实现的。请注意，这仅在输入范围跨越一个 P4D 时发生。

这会设置 `struct mmu_gather->freed_tables` 标志，调整范围以涵盖整个 P4D 条目，并通过 `__p4d_free_tlb()` 执行架构特定的操作（对于 x86-64，这仅仅是通知任何半虚拟化主机发生了此情况）。

### 如清单 7-85 所示，检查 PUD 级别。

```text
273  static inline void free_pud_range(struct mmu_gather *tlb, p4d_t *p4d,
274                                  unsigned long addr, unsigned long end,
275                                  unsigned long floor, unsigned long ceiling)
276  {
277          pud_t *pud;
278          unsigned long next;
279          unsigned long start;
280
281          start = addr;
282          pud = pud_offset(p4d, addr);
283          do {
284                  next = pud_addr_end(addr, end);
285                  if (pud_none_or_clear_bad(pud))
286                          continue;
287                  free_pmd_range(tlb, pud, addr, next, floor, ceiling);
288          } while (pud++, addr = next, addr != end);
```

<!-- page: 537 -->

```text
289
290          start &= P4D_MASK;
291          if (start < floor)
292                  return;
293          if (ceiling) {
294                  ceiling &= P4D_MASK;
295                  if (!ceiling)
296                          return;
297           }
298          if (end - 1 > ceiling - 1)
299                  return;
300
301          pud = pud_offset(p4d, start);
302          p4d_clear(p4d);
303          pud_free_tlb(tlb, pud, start);
304          mm_dec_nr_puds(tlb->mm);
305  }
Listing 7-85: mm/memory.c: free_pud_range()
```

这与 P4D 级别几乎完全相同，唯一的区别在于它调用了 mm_dec_nr_puds()，该函数会相应地递减 struct mm_struct->pgtables_bytes 字段。

### 如清单 7-86 所示，在 PMD 级别。

```text
239  static inline void free_pmd_range(struct mmu_gather *tlb, pud_t *pud,
240                                  unsigned long addr, unsigned long end,
241                                  unsigned long floor, unsigned long ceiling)
242  {
243          pmd_t *pmd;
244          unsigned long next;
245          unsigned long start;
246
247          start = addr;
248          pmd = pmd_offset(pud, addr);
249          do {
250                  next = pmd_addr_end(addr, end);
251                  if (pmd_none_or_clear_bad(pmd))
252                          continue;
253                  free_pte_range(tlb, pmd, addr);
254          } while (pmd++, addr = next, addr != end);
255
256          start &= PUD_MASK;
257          if (start < floor)
258                  return;
259          if (ceiling) {
260                  ceiling &= PUD_MASK;
261                  if (!ceiling)
262                          return;
```

<!-- page: 538 -->

```text
263           }
264          if (end - 1 > ceiling - 1)
265                  return;
266
267          pmd = pmd_offset(pud, start);
268          pud_clear(pud);
269          pmd_free_tlb(tlb, pmd, start);
270          mm_dec_nr_pmds(tlb->mm);
271  }
Listing 7-86: mm/memory.c: free_pmd_range()
This again follows the same pattern, invoking mm_dec_nr_pmds() to update
struct mm_struct->pgtables_bytes.
```

这再次遵循相同的模式，调用 mm_dec_nr_pmds() 来更新 struct mm_struct->pgtables_bytes。

__pmd_free_tlb() 函数在此处的不同之处在于，除了半虚拟化（paravirtualisation）调用外，它最终还会调用 ___pmd_free_tlb()，后者处理一些特定于架构的逻辑，并调用 PMD 页表析构函数 pgtable_pmd_page_dtor()，该函数释放锁、更新统计信息，并从底层页簇中移除 PG_table 标志。

### 最后是如清单 7-87 所示的 PTE 函数。

```text
226  /*
227   * Note: this doesn't free the actual pages themselves. That
228   * has been handled earlier when unmapping all the memory regions.
229   */
230  static void free_pte_range(struct mmu_gather *tlb, pmd_t *pmd,
231                             unsigned long addr)
232  {
233          pgtable_t token = pmd_pgtable(*pmd);
234          pmd_clear(pmd);
235          pte_free_tlb(tlb, token, addr);
236          mm_dec_nr_ptes(tlb->mm);
237  }
Listing 7-87: mm/memory.c: free_pte_range()
```

这要简单得多，因为我们已经确定在 PMD 粒度上进行清除，因此不需要进行任何检查。pte_free_tlb() 标记 struct mmu_gather->freed_tables，并像其他级别一样调整 tlb 范围。

它进而调用 __pte_free_tlb()，后者又调用 ___pte_free_tlb()。除了半虚拟化调用外，它还通过 pgtable_pte_page_dtor() 调用 PTE 析构函数，该函数与 PMD 级别一样，释放页表锁、清除页簇标志并调整统计信息。

<!-- page: 539 -->

### 7.1.6 刷新 TLB

前面描述的 TLB 机制为我们提供了两组数据——一组是需要使其 TLB 缓存失效的虚拟地址范围，以及一组需要递减其引用计数并可能需要释放的 struct page 对象数组。

请注意，刷新逻辑依赖于架构，但为了简洁起见，我们一如既往地直接考察 x86-64 的情况。

### 用于刷新 TLB 并释放页的关键函数是 tlb_flush_mmu()，如清单 7-88 所示。

```text
259  void tlb_flush_mmu(struct mmu_gather *tlb)
260  {
261          tlb_flush_mmu_tlbonly(tlb);
262          tlb_flush_mmu_free(tlb);
263  }
Listing 7-88: mm/mmu_gather.c: tlb_flush_mmu()
```

其中 tlb_flush_mmu_tlbonly() 函数执行 TLB 刷新，而 tlb_flush_mmu_free() 则可能释放页。请注意，在合理的情况下，这些函数也会单独被调用。

### 检查 tlb_flush_mmu_tlbonly()（省略了超出范围的 MMU 通知器调用），如清单 7-89 所示。

```text
416  static inline void tlb_flush_mmu_tlbonly(struct mmu_gather *tlb)
417  {
418           /*
419           * Anything calling __tlb_adjust_range() also sets at least one of
420           * these bits.
421            */
422          if (!(tlb->freed_tables || tlb->cleared_ptes || tlb->cleared_pmds ||
423                tlb->cleared_puds || tlb->cleared_p4ds))
424                  return;
425
426          tlb_flush(tlb);
...
428          __tlb_reset_range(tlb);
429  }
Listing 7-89: include/asm-generic/tlb.h: tlb_flush_mmu_tlbonly()
```

注意，指示各个页表层级已被清除的字段（如 cleared_ptes）是巨大的、特定于表结构的，且超出了本文讨论的范围。

*. 在这里我们互换使用“invalidate”（失效）和“flush”（刷新）。通常两者的区别在于，前者仅将缓存标记为无效，而后者还会将缓存内容写入后备存储；然而对于 TLB 而言，这种区别没有意义，因此两者可以被视为等价。

<!-- page: 540 -->

如果范围内的某些内容发生了变化，则会调用 tlb_flush()，并通过 __tlb_reset_range() 重置该范围，以标记刷新操作已发生。检查刷新函数，如清单 7-90 所示。

```text
10  static inline void tlb_flush(struct mmu_gather *tlb)
11  {
12          unsigned long start = 0UL, end = TLB_FLUSH_ALL;
13          unsigned int stride_shift = tlb_get_unmap_shift(tlb);
14
15          if (!tlb->fullmm && !tlb->need_flush_all) {
16                  start = tlb->start;
17                  end = tlb->end;
18           }
19
20          flush_tlb_mm_range(tlb->mm, start, end, stride_shift, tlb->
freed_tables);
21  }
Listing 7-90: arch/x86/include/asm/tlb.h: tlb_flush()
```

注意，对于非大页，stride_shift 将被设置为 PAGE_SHIFT。start 和 end 值要么跨越 struct mmu_gather 对象指定的范围，要么（如果指定了 fullmm 或 need_flush_all）跨越整个范围至 TLB_FLUSH_ALL（这是硬编码为可能的最大 unsigned long 值）。

### 繁重的工作由 flush_tlb_mm_range() 执行，如清单 7-91 所示。

```text
981  void flush_tlb_mm_range(struct mm_struct *mm, unsigned long start,
982                                  unsigned long end, unsigned int stride_shift,
983                                  bool freed_tables)
984  {
985          struct flush_tlb_info *info;
986          u64 new_tlb_gen;
987          int cpu;
988
989          cpu = get_cpu();
990
991          /* Should we flush just the requested range? */
992          if ((end == TLB_FLUSH_ALL) ||
993              ((end - start) >> stride_shift) > tlb_single_page_flush_ceiling) {
994                  start = 0;
995                  end = TLB_FLUSH_ALL;
996           }
997
998          /* This is also a barrier that synchronizes with switch_mm(). */
999          new_tlb_gen = inc_mm_tlb_gen(mm);
1000
1001          info = get_flush_tlb_info(mm, start, end, stride_shift, freed_tables,
```

<!-- page: 541 -->

```text
1002                                        new_tlb_gen);
1003
1004           /*
1005           * flush_tlb_multi() is not optimized for the common case in which
only
1006           * a local TLB flush is needed. Optimize this use-case by calling
1007           * flush_tlb_func_local() directly in this case.
1008            */
1009          if (cpumask_any_but(mm_cpumask(mm), cpu) < nr_cpu_ids) {
1010                  flush_tlb_multi(mm_cpumask(mm), info);
1011          } else if (mm == this_cpu_read(cpu_tlbstate.loaded_mm)) {
1012                  lockdep_assert_irqs_enabled();
1013                  local_irq_disable();
1014                  flush_tlb_func(info);
1015                  local_irq_enable();
1016           }
1017
1018          put_flush_tlb_info();
1019          put_cpu();
1020 }
Listing 7-91: arch/x86/mm/tlb.c: flush_tlb_mm_range()
```

### 我们首先通过 get_cpu() 禁用抢占并获取处理器 CPU。

然后我们确定是否应该刷新整个范围——这可以由调用者指定来激活，或者如果待刷新的页数量超过 tlb_single_page_flush_ceiling（该值硬编码为 33 页）时激活。

这是一种优化机制，因为基于范围的刷新操作可能最终比简单的全局 TLB 刷新效率更低。

调用 inc_mm_tlb_gen()，它用于跟踪正在执行哪一代 TLB 操作，以便将这些操作与上下文切换进行同步。

TLB 操作的代是一个简单的原子访问、单调递增的计数器，用于跟踪 CPU 当前拥有的 TLB 状态。

get_flush_tlb_info() 函数建立一个新的 struct flush_tlb_info 对象，该对象贯穿剩余逻辑，如清单 7-92 所示。

```text
174  /*
175   * TLB flushing:
176   *
177   *  - flush_tlb_all() flushes all processes TLBs
178   *  - flush_tlb_mm(mm) flushes the specified mm context TLB's
179   *  - flush_tlb_page(vma, vmaddr) flushes one page
180   *  - flush_tlb_range(vma, start, end) flushes a range of pages
181   *  - flush_tlb_kernel_range(start, end) flushes a range of kernel pages
182   *  - flush_tlb_multi(cpumask, info) flushes TLBs on multiple cpus
183   *
```

<!-- page: 542 -->

```text
184   * ..but the i386 has somewhat limited tlb flushing capabilities,
185   * and page-granular flushes are available only on i486 and up.
186   */
187  struct flush_tlb_info {
188           /*
189           * We support several kinds of flushes.
190            *
191           * - Fully flush a single mm.  .mm will be set, .end will be
192           *   TLB_FLUSH_ALL, and .new_tlb_gen will be the tlb_gen to
193           *   which the IPI sender is trying to catch us up.
194            *
195           * - Partially flush a single mm.  .mm will be set, .start and
196           *   .end will indicate the range, and .new_tlb_gen will be set
197           *   such that the changes between generation .new_tlb_gen-1 and
198           *   .new_tlb_gen are entirely contained in the indicated range.
199            *
200           * - Fully flush all mms whose tlb_gens have been updated.  .mm
201           *   will be NULL, .end will be TLB_FLUSH_ALL, and .new_tlb_gen
202           *   will be zero.
203            */
204          struct mm_struct        *mm;
205          unsigned long           start;
206          unsigned long           end;
207          u64                     new_tlb_gen;
208          unsigned int            initiating_cpu;
209          u8                      stride_shift;
210          u8                      freed_tables;
211  };
Listing 7-92: arch/x86/include/asm/tlbflush.h: struct flush_tlb_info
```

然后我们到达逻辑中重要的一部分，也是 TLB 刷新机制中绝对关键的一部分。如果所涉及的内存被多个 CPU 访问，我们需要执行 TLB 远程击落（remote shootdown）操作。

TLB 远程击落发生在我们要发起一个处理器间中断（IPI）以指示其他 CPU 必须刷新它们的 TLB 时。这是一个昂贵的操作，最好避免，因此如果只需要刷新当前 CPU，我们就这样做。

执行实际硬件 TLB 刷新操作的基本函数是 flush_tlb_func()，我们稍后还会回到该函数。如果不需要执行远程 shootdown，则直接调用该函数；否则，由每个受影响的 CPU 调用它。

我们如何确定哪些 CPU 可以访问由 struct mm_struct 对象描述的内存？这通过 mm_cpumask() 确定，该函数查找跟踪此信息的 cpu_bitmap 字段。

最后，当操作完成时，调用 put_cpu() 函数以重新启用抢占（注意，info 对象在调试模式之外不需要任何“put”操作）。

<!-- page: 543 -->

当需要远程 shootdown 时调用的函数是 flush_tlb_multi()，它进而调用 __flush_tlb_multi() 和 native_flush_tlb_multi()（省略了超出范围的跟踪逻辑），如清单 7-93 所示。

```text
889  STATIC_NOPV void native_flush_tlb_multi(const struct cpumask *cpumask,
890                                           const struct flush_tlb_info *info)
891  {
...
904           /*
905           * If no page tables were freed, we can skip sending IPIs to
906           * CPUs in lazy TLB mode. They will flush the CPU themselves
907           * at the next context switch.
908            *
909           * However, if page tables are getting freed, we need to send the
910           * IPI everywhere, to prevent CPUs in lazy TLB mode from tripping
911           * up on the new contents of what used to be page tables, while
912           * doing a speculative memory access.
913            */
914          if (info->freed_tables)
915                  on_each_cpu_mask(cpumask, flush_tlb_func, (void *)info, true);
916           else
917                  on_each_cpu_cond_mask(tlb_is_not_lazy, flush_tlb_func,
918                                  (void *)info, 1, cpumask);
919  }
Listing 7-93: arch/x86/mm/tlb.c: native_flush_tlb_multi()
```

IPI 的主要工作通过 on_each_cpu_mask() 和 on_each_cpu_cond_mask() 执行，但对此的讨论超出了本书的范围。

如果没有释放页表，则跳过当前标记为处于 lazy TLB 模式的进程（有关此模式的更多详细信息，请参见第 7.1.8 节）。

远程和本地 shootdown 变体最终都调用 flush_tlb_func()，实际的刷新操作在此处发生（省略了跟踪、统计和 ASID 逻辑），如清单 7-94 所示。

```text
716  /*
717   * flush_tlb_func()'s memory ordering requirement is that any
718   * TLB fills that happen after we flush the TLB are ordered after we
719   * read active_mm's tlb_gen.  We don't need any explicit barriers
720   * because all x86 flush operations are serializing and the
721   * atomic64_read operation won't be reordered by the compiler.
722   */
723  static void flush_tlb_func(void *info)
724  {
725           /*
726           * We have three different tlb_gen values in here.  They are:
```

<!-- page: 544 -->

```text
727            *
728           * - mm_tlb_gen:     the latest generation.
729           * - local_tlb_gen:  the generation that this CPU has already caught
730           *                   up to.
731           * - f->new_tlb_gen: the generation that the requester of the flush
732           *                   wants us to catch up to.
733            */
734          const struct flush_tlb_info *f = info;
735          struct mm_struct *loaded_mm = this_cpu_read(cpu_tlbstate.loaded_mm);
736          u32 loaded_mm_asid = this_cpu_read(cpu_tlbstate.loaded_mm_asid);
737          u64 local_tlb_gen = this_cpu_read(cpu_tlbstate.ctxs[loaded_mm_asid].
tlb_gen);
738          bool local = smp_processor_id() == f->initiating_cpu;
739          unsigned long nr_invalidate = 0;
740          u64 mm_tlb_gen;
741
742          /* This code cannot presently handle being reentered. */
743          VM_WARN_ON(!irqs_disabled());
744
745          if (!local) {
...
749                  /* Can only happen on remote CPUs */
750                  if (f->mm && f->mm != loaded_mm)
751                          return;
752           }
753
754          if (unlikely(loaded_mm == &init_mm))
755                  return;
...
760          if (this_cpu_read(cpu_tlbstate_shared.is_lazy)) {
761                    /*
762                   * We're in lazy mode.  We need to at least flush our
763                   * paging-structure cache to avoid speculatively reading
764                   * garbage into our TLB.  Since switching to init_mm is barely
765                   * slower than a minimal flush, just switch to init_mm.
766                     *
767                   * This should be rare, with native_flush_tlb_multi() skipping
768                   * IPIs to lazy TLB mode CPUs.
769                     */
770                  switch_mm_irqs_off(NULL, &init_mm, NULL);
771                  return;
772           }
773
774          if (unlikely(f->new_tlb_gen != TLB_GENERATION_INVALID &&
775                       f->new_tlb_gen <= local_tlb_gen)) {
776                    /*
777                   * The TLB is already up to date in respect to f->new_tlb_gen.
```

<!-- page: 545 -->

```text
778                   * While the core might be still behind mm_tlb_gen, checking
779                   * mm_tlb_gen unnecessarily would have negative caching
effects
780                   * so avoid it.
781                     */
782                  return;
783           }
784
785           /*
786           * Defer mm_tlb_gen reading as long as possible to avoid cache
787           * contention.
788            */
789          mm_tlb_gen = atomic64_read(&loaded_mm->context.tlb_gen);
790
791          if (unlikely(local_tlb_gen == mm_tlb_gen)) {
792                    /*
793                   * There's nothing to do: we're already up to date.  This can
794                   * happen if two concurrent flushes happen -- the first flush
to
795                   * be handled can catch us all the way up, leaving no work for
796                   * the second flush.
797                     */
798                  goto done;
799           }
800
801          WARN_ON_ONCE(local_tlb_gen > mm_tlb_gen);
802          WARN_ON_ONCE(f->new_tlb_gen > mm_tlb_gen);
Listing 7-94: arch/x86/mm/tlb.c: flush_tlb_func() initialisation and guard
clauses
```

我们首先从 cpu_tlbstate 中获取每 CPU 状态，其中 loaded_mm 指示当前加载的 struct mm_struct 对象，local_tlb_gen 指示本地 TLB 代际，local 指示操作是否为本地操作。

我们断言 IRQ 已禁用，如果参数化的 TLB 批次未指定与此 CPU 相同的进程地址空间，则中止操作，并确保我们不是在 zygote 内核空间 init_mm 的上下文中运行。

如果当前 CPU 处于 lazy TLB 模式（有关此模式的更多详细信息，请参见第 7.1.8 节），即我们是一个“借用”了先前运行进程的页表映射的内核线程，此时更简单的做法是切换到 zygote 进程，我们通过 switch_mm_irqs_off() 执行此操作。

如果代际号无效，则中止操作；否则，我们最终读取当前加载的进程地址空间的当前代际号，并将其放入 mm_tlb_gen。如果这与当前 CPU 的代际（存储在 local_tlb_gen 中）匹配，则我们无需执行任何操作。

最后，我们对 TLB 代际进行一些健全性检查，然后继续执行 TLB 刷新本身，如清单 7-95 所示。

<!-- page: 546 -->

```text
804           /*
805           * If we get to this point, we know that our TLB is out of date.
806           * This does not strictly imply that we need to flush (it's
807           * possible that f->new_tlb_gen <= local_tlb_gen), but we're
808           * going to need to flush in the very near future, so we might
809           * as well get it over with.
810            *
811           * The only question is whether to do a full or partial flush.
812            *
813           * We do a partial flush if requested and two extra conditions
814           * are met:
815            *
816           * 1. f->new_tlb_gen == local_tlb_gen + 1.  We have an invariant that
817           *    we've always done all needed flushes to catch up to
818           *    local_tlb_gen.  If, for example, local_tlb_gen == 2 and
819           *    f->new_tlb_gen == 3, then we know that the flush needed to bring
820           *    us up to date for tlb_gen 3 is the partial flush we're
821           *    processing.
822            *
823           *    As an example of why this check is needed, suppose that there
824           *    are two concurrent flushes.  The first is a full flush that
825           *    changes context.tlb_gen from 1 to 2.  The second is a partial
826           *    flush that changes context.tlb_gen from 2 to 3.  If they get
827           *    processed on this CPU in reverse order, we'll see
828           *     local_tlb_gen == 1, mm_tlb_gen == 3, and end != TLB_FLUSH_ALL.
829           *    If we were to use __flush_tlb_one_user() and set local_tlb_gen
to
830           *    3, we'd be break the invariant: we'd update local_tlb_gen above
831           *    1 without the full flush that's needed for tlb_gen 2.
832            *
833           * 2. f->new_tlb_gen == mm_tlb_gen.  This is purely an optimization.
834           *    Partial TLB flushes are not all that much cheaper than full TLB
835           *    flushes, so it seems unlikely that it would be a performance win
836           *    to do a partial flush if that won't bring our TLB fully up to
837           *    date.  By doing a full flush instead, we can increase
838           *    local_tlb_gen all the way to mm_tlb_gen and we can probably
839           *    avoid another flush in the very near future.
840            */
841          if (f->end != TLB_FLUSH_ALL &&
842              f->new_tlb_gen == local_tlb_gen + 1 &&
843              f->new_tlb_gen == mm_tlb_gen) {
844                  /* Partial flush */
845                  unsigned long addr = f->start;
846
847                  /* Partial flush cannot have invalid generations */
848                  VM_WARN_ON(f->new_tlb_gen == TLB_GENERATION_INVALID);
849
```

<!-- page: 547 -->

```text
850                  /* Partial flush must have valid mm */
851                  VM_WARN_ON(f->mm == NULL);
852
853                  nr_invalidate = (f->end - f->start) >> f->stride_shift;
854
855                  while (addr < f->end) {
856                          flush_tlb_one_user(addr);
857                          addr += 1UL << f->stride_shift;
858                    }
...
861          } else {
862                  /* Full flush. */
863                  nr_invalidate = TLB_FLUSH_ALL;
864
865                  flush_tlb_local();
...
868           }
869
870          /* Both paths above update our state to mm_tlb_gen. */
871          this_cpu_write(cpu_tlbstate.ctxs[loaded_mm_asid].tlb_gen, mm_tlb_gen);
872
873          /* Tracing is done in a unified manner to reduce the code size */
874  done:
...
879  }
Listing 7-95: arch/x86/mm/tlb.c: flush_tlb_func() flushing
```

至此，刷新操作要么通过 `flush_tlb_one_user()` 按每个步长（stride）执行（用于基于范围的刷新），要么通过 `flush_tlb_local()` 全局执行。

基于范围的方法最终调用 `native_flush_tlb_one_user()`，该函数通过 x86-64 `invlpg` 指令执行刷新。

全局刷新最终调用 `native_flush_tlb_local()`，该函数通过替换 x86-64 `cr3` 控制寄存器的内容来执行刷新。

### 刷新完成后，CPU 的 TLB 代（generation）会被更新。

### 7.1.7 释放页

```text
struct page objects are freed via tlb_flush_mmu_free() which invokes
tlb_batch_pages_flush() in turn:-
45  static void tlb_batch_pages_flush(struct mmu_gather *tlb)
46  {
47          struct mmu_gather_batch *batch;
48
49          for (batch = &tlb->local; batch && batch->nr; batch = batch->next) {
50                  struct page **pages = batch->pages;
```

<!-- page: 548 -->

```text
51
52                  do {
53                            /*
54                           * limit free batch count when PAGE_SIZE > 4K
55                              */
56                          unsigned int nr = min(512U, batch->nr);
57
58                          free_pages_and_swap_cache(pages, nr);
59                          pages += nr;
60                          batch->nr -= nr;
61
62                          cond_resched();
63                  } while (batch->nr);
64           }
65          tlb->active = &tlb->local;
66  }
Listing 7-96: mm/mmu_gather.c: tlb_batch_pages_flush()
```

### 这会遍历所有的 struct mmu_gather_batch 对象，并通过 free_pages_and_swap_cache() 进行释放，如清单 7-97 所示。

```text
299  /*
300   * Passed an array of pages, drop them all from swapcache and then release
301   * them.  They are removed from the LRU and freed if this is their last use.
302   */
303  void free_pages_and_swap_cache(struct page **pages, int nr)
304  {
305          struct page **pagep = pages;
306          int i;
307
308          lru_add_drain();
309          for (i = 0; i < nr; i++)
310                  free_swap_cache(pagep[i]);
311          release_pages(pagep, nr);
312  }
Listing 7-97: mm/swap_state.c: free_pages_and_swap_cache()
```

这会排空页簇批次，以确保在通过 lru_add_drain() 释放这些页时，没有需要处理的非 LRU 特殊情况（有关页簇批次的更多信息，请参见第 11.7 节），然后通过 free_swap_cache() 释放相关的交换缓存（有关交换缓存的更多信息，请参见交换空间章节）。

实际的页引用计数递减和可能的释放是通过 release_pages() 实现的（省略了超出范围的巨大页、设备区、cgroup 和统计逻辑），如清单 7-98 所示。

```text
926  /**
927   * release_pages - batched put_page()
928   * @pages: array of pages to release
```

<!-- page: 549 -->

```text
929   * @nr: number of pages
930   *
931   * Decrement the reference count on all the pages in @pages.  If it
932   * fell to zero, remove the page from the LRU and free it.
933   */
934  void release_pages(struct page **pages, int nr)
935  {
936          int i;
937          LIST_HEAD(pages_to_free);
938          struct lruvec *lruvec = NULL;
939          unsigned long flags = 0;
940          unsigned int lock_batch;
941
942          for (i = 0; i < nr; i++) {
943                  struct folio *folio = page_folio(pages[i]);
944
945                    /*
946                   * Make sure the IRQ-safe lock-holding time does not get
947                   * excessive with a continuous string of pages from the
948                   * same lruvec. The lock is held only if lruvec != NULL.
949                     */
950                  if (lruvec && ++lock_batch == SWAP_CLUSTER_MAX) {
951                          unlock_page_lruvec_irqrestore(lruvec, flags);
952                          lruvec = NULL;
953                    }
...
970                  if (!folio_put_testzero(folio))
971                          continue;
...
982                  if (folio_test_lru(folio)) {
983                          struct lruvec *prev_lruvec = lruvec;
984
985                          lruvec = folio_lruvec_relock_irqsave(folio, lruvec,
986                                                                                  &flags
);
987                          if (prev_lruvec != lruvec)
988                                  lock_batch = 0;
989
990                          lruvec_del_folio(lruvec, folio);
991                          __folio_clear_lru_flags(folio);
992                    }
993
994                    /*
995                   * In rare cases, when truncation or holepunching raced with
996                   * munlock after VM_LOCKED was cleared, Mlocked may still be
997                   * found set here.  This does not indicate a problem, unless
998                   * "unevictable_pgs_cleared" appears worryingly large.
```

<!-- page: 550 -->

```text
999                     */
1000                  if (unlikely(folio_test_mlocked(folio))) {
1001                          __folio_clear_mlocked(folio);
...
1004                    }
1005
1006                  list_add(&folio->lru, &pages_to_free);
1007           }
1008          if (lruvec)
1009                  unlock_page_lruvec_irqrestore(lruvec, flags);
...
1012          free_unref_page_list(&pages_to_free);
1013 }
Listing 7-98: mm/swap.c: release_pages()
```

我们不会在这里深入细节，因为这属于物理内存章节的范畴，但关键在于 folio_put_testzero() 调用，它会递减页簇的引用计数，如果结果非零，则移动到下一个页簇。

### 实际的物理内存分配最终由 free_unref_page_list() 执行。

请注意，我们不对页簇的映射计数进行检查。这是因为每个映射都会导致页簇的引用计数器递增——这可能超过映射计数（内核可能需要获取引用），但绝不会低于它。

### 7.1.8 惰性 TLB 模式

惰性 TLB 模式（Lazy TLB mode）是内核中的一个特性，允许内核线程在从用户态进程切换到内核线程时，简单地“借用”之前运行进程的地址空间，而不是执行代价高昂的上下文切换。

### 进程进入惰性 TLB 模式这一事实由 enter_lazy_tlb() 设置，如清单 7-99 所示。

```text
650  /*
651   * Please ignore the name of this function.  It should be called
652   * switch_to_kernel_thread().
653   *
654   * enter_lazy_tlb() is a hint from the scheduler that we are entering a
655   * kernel thread or other context without an mm.  Acceptable implementations
656   * include doing nothing whatsoever, switching to init_mm, or various clever
657   * lazy tricks to try to minimize TLB flushes.
658   *
659   * The scheduler reserves the right to call enter_lazy_tlb() several times
660   * in a row.  It will notify us that we're going back to a real mm by
661   * calling switch_mm_irqs_off().
662   */
```

<!-- page: 551 -->

```text
663  void enter_lazy_tlb(struct mm_struct *mm, struct task_struct *tsk)
664  {
665          if (this_cpu_read(cpu_tlbstate.loaded_mm) == &init_mm)
666                  return;
667
668          this_cpu_write(cpu_tlbstate_shared.is_lazy, true);
669  }
Listing 7-99: arch/x86/mm/tlb.c: enter_lazy_tlb()
```

这存储了进程处于惰性状态的事实，以便 TLB 逻辑知道由此不会产生问题。此外，这样做可能导致内核模式下的 TLB 损坏，这是一个预期的副作用——spurious_kernel_fault() 函数明确处理了这种情况（有关硬件缺页异常的更多信息，请参见第 6.1 节）。

当进程被切换且不再适合维持惰性 TLB 模式时，这通过 switch_mm_irqs_off() 实现。
