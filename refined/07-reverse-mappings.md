<!-- page: 450 -->

<!-- src: P0450-01..P0450-02; chapter number and heading combined -->
# 第 7 章 反向映射

<!-- src: P0450-03 -->
尝试回收或迁移内存时，我们以页簇为单位操作。为了确保映射能正确反映为其提供后备的物理页所发生的变化，需要能够高效查找映射该内存的 VMA。从页簇反向找到 VMA 的机制称为“反向映射”，本章将探讨它。

<!-- src: P0450-04 -->
内核的一项关键操作，是找出映射某个给定页簇的 VMA。以回收机制试图从引用某个已释放页的 VMA 中解除该页的映射为例（通过 `try_to_unmap()`）：在回收过程中，我们手里只有页簇，因此必须查明它映射到了哪些 VMA（要记得，执行 `fork()` 后，同一个匿名页可能以写时复制映射的形式映射到多个进程）。这称为页簇的反向映射；与之相对，“正向”映射是从虚拟地址到物理地址的页表映射。

<!-- src: P0450-05 -->
VMA 天生是短暂而可变的：它们可以拆分、合并，也可以随进程派生而复制，因此会形成跨进程地址空间的多对多关系。本节重点讨论如何在 VMA 的生命周期中，从页簇回溯到对应的 VMA。

<!-- page: 451 -->

<!-- src: P0451-01 -->
### 7.0.1 匿名反向映射

<!-- src: P0451-02 -->
这一主题容易令人困惑，所以先从基本原理出发。设想让每个页簇直接指向单个 VMA：马上就会发现行不通，因为进程 `fork()` 后，同一页簇由两个进程中的两个不同 VMA 引用，而两者都设为写时复制。

<!-- src: P0451-03 -->
那么，让每个页簇维护相关 VMA 的列表如何？这同样行不通：不仅会产生大量重复信息，执行拆分、合并和派生操作的效率也会低到无法接受。

<!-- src: P0451-04 -->
因此，必须保留一个供页簇指向的中间对象，通过 `struct folio->mapping` 字段访问。若页簇属于页缓存，该字段指向描述页缓存对象（通常是文件）的 `struct address_space`；否则，它指向描述一组匿名页簇的 `struct anon_vma`。

<!-- src: P0451-05 -->
先看新初始化的 `struct anon_vma` 对象如何与相关的 `struct anon_vma_chain`（AVC）和 `struct vm_area_struct`（VMA）对象相互关联。图中记号含义如下：

<!-- src: P0451-06 -->
- A 与 B 之间的列表关系表示：B 是 A 中声明的某个链表的成员。

<!-- src: P0451-07 -->
- A 与 B 之间的树关系表示：B 是以 A 为根的红黑树中的一个节点。

<!-- src: P0451-08 -->
图 7-1 中，VMA 的 `.anon_vma` 与 `.anon_vma_chain` 分别关联匿名 VMA 对象和 AVC；AVC 的 `.vma`、`.anon_vma`、`.same_vma`、`.rb` 连接相应对象及其链表／树节点。初始 `anon_vma` 的 `.root`、`.parent` 指向自身，`.num_children = 1`、`.num_active_vmas = 1`，并以 `.rb_root` 保存区间树的根。各连线以原页图为准。

<!-- src: P0451-09 -->
图 7-1：`struct anon_vma` 的初始状态

![PDF 物理页 451 的图示快照](../images/page-0451-vector-snapshot.png)

<!-- page: 452 -->

<!-- src: P0452-01 -->
必须注意，新初始化的 VMA 对象在匿名页簇因缺页而被载入之前，不会分配或附着 `struct anon_vma` 对象。稍后详细考察相关代码时，还会进一步讨论这一点。

<!-- src: P0452-02 -->
`struct anon_vma_chain`（AVC）对象位于 `struct vm_area_struct`（VMA）与 `anon_vma` 对象之间，使每个 VMA 都能维护一份 `anon_vma` 对象列表；这些对象包含映射到该 VMA 的页簇。通过更多例子，它的用途会逐渐清楚。

<!-- src: P0452-03 -->
每个 `anon_vma` 与 `anon_vma_chain` 对象之间维护一棵区间树*，树根是 `anon_vma.rb_root` 字段，各节点保存在 `anon_vma_chain.rb` 字段中。树以 `folio->index` 字段为键；该字段通过 `__page_set_anon_rmap()` 设为页簇所映射地址的虚拟页偏移†，决定页簇在映射中的偏移。

<!-- src: P0452-04 -->
这至关重要：VMA 拆分之后，不同页簇可能依其在映射中的偏移而映射到不同 VMA；若要找出与某页簇关联的 VMA，就必须能够高效完成这项工作。此外，我们会尽量合并相邻的 `anon_vma` 对象，因此单个对象能跨越多个映射也十分有用。

<!-- src: P0452-05 -->
每个 `anon_vma` 都维护指向父 `anon_vma` 和根 `anon_vma` 的指针；它们在进程 `fork()` 时更新，定义派生层级。整个层级中的对象均使用根 `anon_vma` 的 `rwsem` 信号量加锁。

<!-- src: P0452-06 -->
`num_children` 字段记录有多少个 `anon_vma` 对象的 `parent` 字段指向当前对象；它主要用于允许复用空的 `anon_vma` 对象。

<!-- src: P0452-07 -->
每个以匿名内存为后备的 VMA 都指向一个 `anon_vma`，新载入的页簇会映射到该对象。`num_active_vmas` 字段记录指向某个 `anon_vma` 的 VMA 数量，也可用于允许复用空的 `anon_vma` 对象。

<!-- src: P0452-08 -->
初始化时，`root` 和 `parent` 字段都指向 `struct anon_vma` 自身：我们需要使用此时唯一可用的锁；解除此根对象的链接时，减少父对象的 `num_children`，也确实应减少它自己的计数。初始情况很简单；进程派生之后会更有意思：

<!-- src: P0452-09; footnote -->
* 区间树是便于遍历有序区间范围的红黑搜索树。

<!-- src: P0452-10; footnote -->
† 页簇的虚拟页偏移，是映射它的虚拟地址除以页大小。如果把所有基本页的虚拟内存想成一个数组，它就是某个条目的索引。注意，若 VMA 通过 `mremap()` 移动，原来的虚拟页偏移仍会保留。

<!-- page: 453 -->

<!-- src: P0453-01 -->
图 7-2 将父进程和子进程的 `vm_area_struct`、`anon_vma_chain` 与 `anon_vma` 对象并列展示。父进程的 `anon_vma` 具有 `.num_children = 2`、`.num_active_vmas = 1`；新建的子进程 `anon_vma` 具有 `.num_children = 0`、`.num_active_vmas = 1`。各个 `.anon_vma`、`.anon_vma_chain`、`.same_vma`、`.rb`、`.root`、`.parent` 和 `.rb_root` 的指向见原页快照。

<!-- src: P0453-02 -->
图 7-2：进程派生后的 `struct anon_vma`

![PDF 物理页 453 的图示快照](../images/page-0453-vector-snapshot.png)

<!-- src: P0453-03 -->
进程派生后，需要跟踪两组页簇：属于父进程、以写时复制方式映射到子进程的页簇，以及已被写入、因而已经复制的页簇。

<!-- src: P0453-04 -->
为管理这两组页簇，必须维护两个独立的 `struct anon_vma` 对象：现有的父进程对象代表写时复制页簇；另一个新对象代表已复制的页簇，并连接到子进程。

<!-- src: P0453-05 -->
由于子进程的 VMA 可以引用父进程的写时复制页簇，必须把父进程的 `anon_vma` 连到子进程的 VMA，使这些页簇能够反向找到两个 VMA；同时还要提供反方向的链接，以便正确执行两个 VMA 的操作。

<!-- src: P0453-06 -->
但是，一旦页簇被复制到子进程（因而不再是写时复制页簇），它就只能与子进程的 VMA 关联，所以新 `anon_vma` 只需连接子进程的 VMA。

<!-- src: P0453-07 -->
上述情况表明，每个 `anon_vma` 都必须有独立的 VMA 区间树，每个 VMA 也必须有独立的 `anon_vma` 列表；这是因为写时复制使父子进程地址空间对彼此的匿名页簇产生不对称的依赖。

<!-- page: 454 -->

<!-- src: P0454-01 -->
一个节点不能同时存在于多棵树中，一个链表节点也不能同时存在于多条链表中*；因此，必须为每个 `anon_vma` 维护完全独立的树，为每个 VMA 维护完全独立的列表。

<!-- src: P0454-02 -->
为此引入 `struct anon_vma_chain`（AVC）类型：它只是连接 VMA 与 `anon_vma` 对象的节点，每个 AVC 代表特定 VMA 与特定 `anon_vma` 之间的一条连接。每个 VMA 拥有自己的 AVC，将它们存入其 `anon_vma_chain` 链表；这些 AVC 均可引用任意 `anon_vma` 对象。

<!-- src: P0454-03 -->
请注意，共享同一 `anon_vma` 的父子 VMA，其区间树条目具有相同的键；因此，在相应地址范围内查找页簇时，`anon_vma_interval_tree_foreach()` 会返回两个 VMA。

<!-- src: P0454-04 -->
反向映射还会因 VMA 拆分与合并而变化（详见 5.1 节）；这些机制对这种情形同样有用。

<!-- src: P0454-05 -->
设想一组页簇均与某个 VMA 关联，不久后该 VMA 中间的一段被解除映射。此时 VMA 被拆成两个，但若要逐个调整页簇，使其指向不同的 `anon_vma` 对象，效率会很低。

<!-- src: P0454-06 -->
这正是区间树结构发挥作用之处：只需从 `anon_vma` 的区间树移除与原 VMA 关联的所有 AVC，创建新的 VMA 及对应 AVC，再依据 `struct folio->index` 字段连接到合适的 AVC：

<!-- src: P0454-07; footnote -->
* 原因可从这些数据结构的组成看出：链表节点只能引用前后节点，所以无法把两条链表连接起来而不使它们成为一条合并的链表；二叉树节点同样只能引用下方最多两个节点，无法从一棵树遍历到另一棵树。

<!-- page: 455 -->

<!-- src: P0455-01 -->
图 7-3 展示 VMA 拆分后的状态：两个 `vm_area_struct` 分别有自己的 `anon_vma_chain`，两个 AVC 都指向同一个 `anon_vma`；该对象的 `.num_children = 1`、`.num_active_vmas = 2`。各个列表及区间树节点的连线见原页快照。

<!-- src: P0455-02 -->
图 7-3：VMA 拆分后的 `struct anon_vma` 状态

![PDF 物理页 455 的图示快照](../images/page-0455-vector-snapshot.png)

<!-- src: P0455-03 -->
这里仅为新拆出的 VMA 创建一个新的 `anon_vma_chain` 对象，把两个 VMA 都连到 `struct anon_vma` 对象（因为两者都会在此对象中放入新页簇），再于区间树中把 `anon_vma` 对象连到两个 AVC，使拆分范围的各部分分别映射到相应 VMA。

<!-- src: P0455-04 -->
AVC 再次体现为 VMA 与 `anon_vma` 对象之间的一条连接，充当两者的“黏合剂”。由此可见，这个结构支持任意 VMA 操作和进程派生。

<!-- src: P0455-05 -->
值得注意的是，每次需要创建新 AVC 对象时，我们都至少复制了一条与既有 `anon_vma` 对象的连接。

<!-- src: P0455-06 -->
派生出的子进程 VMA 必须引用写时复制页；拆出的 VMA 必须引用共享的 `anon_vma`。注意，若被复制的 VMA 有不止一个 AVC，就应复制所有 AVC，因为每个 AVC 都引用了新 VMA 也必须引用的对象。

<!-- src: P0455-07 -->
稍后还会回到这一点：克隆 `anon_vma` 正是实现这项功能的方法。

<!-- src: P0455-08 -->
下面看图 7-3 所示拆分结构重新合并后会怎样：

<!-- page: 456 -->

<!-- src: P0456-01 -->
图 7-4 中，合并后只剩一个 `vm_area_struct`、一个 AVC 和一个 `anon_vma`；后者恢复为 `.num_children = 1`、`.num_active_vmas = 1`。其连接关系见原页快照。

<!-- src: P0456-02 -->
图 7-4：拆分出的 VMA 合并后的 `struct anon_vma` 状态

![PDF 物理页 456 的图示快照](../images/page-0456-vector-snapshot.png)

<!-- src: P0456-03 -->
可见，这与图 7-1 完全相同，即恢复了原始状态。内核力求使每个 `struct anon_vma_chain` 对象都表示一对不同的 `struct vm_area_struct`（VMA）与 `struct anon_vma` 对象之间的连接。

<!-- src: P0456-04 -->
若要合并两个各有独立 `anon_vma` 对象的 VMA 呢？这种合并被禁止，相邻的 VMA 仍保持独立。这是因为一个 VMA 只能指定一个 `anon_vma` 对象，供新载入的页簇映射；把现有页簇重新映射到单一 `anon_vma` 的代价高到无法接受。`is_mergeable_anon_vma()` 会检查这一条件；稍后详细考察：

<!-- page: 457 -->

<!-- src: P0457-01 -->
图 7-5 中，尝试合并的两个 `vm_area_struct` 仍各自连接独立的 AVC 与 `anon_vma`，每个 `anon_vma` 的 `.num_children = 1`、`.num_active_vmas = 1`。原页快照保留其连接关系。

<!-- src: P0457-02 -->
图 7-5：尝试合并后仍具有独立 `struct anon_vma` 的 VMA

![PDF 物理页 457 的图示快照](../images/page-0457-vector-snapshot.png)

<!-- src: P0457-03 -->
### 7.0.2 要点

<!-- src: P0457-04 -->
由于这个主题十分复杂且容易混淆，下面列出一些有助于理解匿名反向映射的要点：

<!-- src: P0457-05 -->
- 反向映射的目的，就是找出映射某个给定页簇的全部 VMA。

<!-- src: P0457-06 -->
- 每个 `struct anon_vma` 对象代表一组用于匿名映射的页簇。它存在的原因是 VMA 经常变化，若每次变化都重新查找页簇，速度会很慢；因此改为让页簇映射到此对象。

<!-- src: P0457-07 -->
- `struct anon_vma_chain`（AVC）对象表示 VMA 与 `anon_vma` 之间的一条连接。

<!-- src: P0457-08 -->
- 任意一对不同的 VMA 与 `anon_vma` 对象之间，有且只有一个 AVC 对象相连。

<!-- src: P0457-09 -->
- 每个 AVC 都提供双向连接：VMA 通过以其 `anon_vma_chain` 字段为头的链表，确定自己可能映射的 `anon_vma` 对象；`anon_vma` 则通过以 `rb_root` 字段为根的区间树确定对应 VMA。

<!-- src: P0457-10 -->
- 每个 `anon_vma` 对象都能通过 AVC 连接多个不同 VMA，所用的是以 `rb_root` 为根的区间树。

<!-- src: P0457-11; item continues on next physical page -->
- 要确定某个页簇属于哪个 VMA，需使用页簇的 `index` 字段；对匿名映射，它表示页簇的虚拟页偏移。再以此索引查询以

<!-- page: 458 -->

<!-- src: P0458-01; continuation of P0457-11 -->
`anon_vma` 的 `rb_root` 为根的区间树，取得 AVC，从而确定 VMA。

<!-- src: P0458-02 -->
- 之所以如此复杂，是因为内存的映射、解除映射以及通过 `mprotect()` 等方式修改会使 VMA 拆分和合并；最棘手的还有进程派生。

<!-- src: P0458-03 -->
- 如果 VMA 的 `anon_vma_chain` 链表中不止一个条目，就说明它映射的内存派生自父进程。因此，可以通过该链表长度判断 VMA 是否为“子 VMA”。

<!-- src: P0458-04 -->
- 进程派生的存在意味着，一个 `anon_vma` 可以引用来自多个不同进程的 VMA。

<!-- src: P0458-05 -->
- VMA 可拆分，且我们尽量复用相邻 VMA 的 `anon_vma` 对象，因此一个 `anon_vma` 也能引用同一进程中的多个 VMA。

<!-- src: P0458-06 -->
- `anon_vma` 对象本身形成一棵树（严格说来并非树，因为根会连接自身，但内核中称之为树）。这用于跟踪子节点数量，以便可能复用 `anon_vma`；并将每个 `anon_vma` 连到其根，以便整个派生层级共享一个 `anon_vma` 锁，同时跟踪尚未执行写时复制的共享页簇。

<!-- src: P0458-07 -->
- 进程派生后，通过反向映射查找 VMA 时，所得的 VMA 可能只是“可能包含”所找页簇：该页簇后来可能已写时复制到子进程。因此，遍历反向映射的代码（见 9.9.3 节）还需判断页簇是否确实存在于该 VMA。映射随时可能变化，通常都必须这样检查。更多内容见 7.0.16 节。

<!-- src: P0458-08 -->
### 7.0.3 文件反向映射

<!-- src: P0458-09 -->
第 ?? 章简要谈到页缓存，页缓存章节会详细介绍它；不过文件反向映射的逻辑较直接，所以这里先考察。

<!-- src: P0458-10 -->
对共享文件后备反向映射来说，情况简单得多：VMA 拆分／合并和进程派生，都不改变它们根本上引用同一底层对象这一事实，因此无须使用匿名反向映射所需的复杂机制。

<!-- src: P0458-11 -->
与前述 `anon_vma` 对应的页缓存对象是 `struct address_space`。它代表页缓存中的对象，通常是文件；VMA 经 `struct file` 对象（表示进程打开的文件）在 `vm_file` 字段中引用它。

<!-- src: P0458-12 -->
与匿名反向映射类似，页缓存页簇通过自身的 `mapping` 字段指向对应的 `address_space`；其在映射中的偏移由 `index` 字段指定。

<!-- src: P0458-13; paragraph continues on next physical page -->
取得可能映射某个缓存条目的 VMA 很直接：`i_mmap` 字段是一棵红黑区间树，其中的 VMA 节点保存在

<!-- page: 459 -->

<!-- src: P0459-01; continuation of P0458-13 -->
每个 VMA 的联合体 `shared.rb` 字段中。无须写时复制，也就不需要 `anon_vma_chain` 那样的中间对象。

<!-- src: P0459-02 -->
图 7-6：页缓存后备的反向映射

<!-- src: P0459-03 -->
图 7-6 中，多个 VMA 的 `.shared.rb` 进入各 `address_space` 的 `.i_mmap`，VMA 经 `.vm_file` 和 `struct file` 的 `.f_mapping` 指向其 `address_space`；页簇的 `.mapping` 反指该对象，后者还通过 `.i_pages` 持有页簇。具体对象数量和连线见原页快照。

![PDF 物理页 459 的图示快照](../images/page-0459-vector-snapshot.png)

<!-- src: P0459-04 -->
每个页缓存后备页簇通过其 `mapping` 字段指向代表页缓存条目的 `struct address_space` 对象，从而提供反向映射。

<!-- src: P0459-05 -->
每个 `address_space` 的 `i_mmap` 字段是一棵红黑区间树的根，树中包含 `struct vm_area_struct`（VMA）对象；树的键使用各 `struct folio` 的 `index` 字段，表示页簇在页缓存条目内的页偏移（匿名页簇则在此字段保存虚拟页偏移）。这样做可行，因为这些页簇只会属于单个页缓存条目。

<!-- src: P0459-06 -->
文件后备 VMA 和匿名 VMA 一样可以拆分、合并；区别在于它们始终引用同一 `address_space`。另一方面，每个 `struct file` 引用的是一个具有特定偏移的已打开文件，本质上是短暂存在的。

<!-- src: P0459-07 -->
同一进程中的不同 VMA 可能引用同一个文件对象（例如，解除文件后备 VMA 中间一页的映射后，该 VMA 被拆分），也可能引用完全不同的文件对象（例如通过不同的文件描述符建立映射）。

<!-- src: P0459-08 -->
派生后，共享文件映射的底层仍引用同一个 `address_space`；因此，无须在该对象与 VMA 之间增设数据结构，就能直接从 `i_mmap` 区间树引用 VMA。

<!-- src: P0459-09 -->
值得注意的是，`address_space` 对象确实会在 `i_pages` 中引用其页簇。该字段是一种 eXtensible array（可扩展数组），用巧妙的方法存放可扩展的指针数组；这里存放的就是指向页簇的指针。

<!-- page: 460 -->

<!-- src: P0460-01 -->
这样就能高效查找与某个页缓存条目关联的页簇（例如 `filemap_get_folios()`）；匿名映射无法、也无须执行这项操作。

<!-- src: P0460-02 -->
从 `struct address_space` 引用页簇至关重要：文件可能发生变化，要求驱逐其底层页簇，而这些事件以文件为单位发生（不同于以页簇为单位驱逐匿名内存）。例如，`filemap_read()` 允许在没有映射的情况下从页缓存读取。

<!-- src: P0460-03 -->
一个棘手的边界情形，是私有映射的文件后备区域（例如传入文件描述符映射文件，但设置 `MAP_PRIVATE`）。6.6 节详细介绍了它；简言之，这类 VMA 可以同时出现在 `address_space` 的 `i_mmap` 树中，以及经 `struct anon_vma_chain` 对象连接的 `anon_vma` 的 `rb_root` 树中。

<!-- src: P0460-04 -->
这类映射很特别：它最初是指向相应页缓存条目的写时复制映射，写入后则变为完全匿名的映射。不过，它们同时属于文件后备和匿名反向映射树，因此即使写时复制已发生，也不能完全按匿名映射的方式运作。

<!-- src: P0460-05 -->
文件映射页被截断（例如文件被覆盖或缩小）时，内核使用 `i_mmap` 查找 VMA 并清除页表映射（此边界情形详见 6.6 节；文件映射页的详细运作见页缓存章节）。

<!-- src: P0460-06 -->
因此，仍存在于相关 `i_mmap` 树中的 `MAP_PRIVATE` 文件映射，即使已经发生写时复制，也会被这样处理；对匿名后备页簇所作的全部修改都会丢失。

<!-- src: P0460-07 -->
`address_space` 类型及页缓存的广泛讨论，详见专门论述该主题的章节。

<!-- src: P0460-08 -->
### 7.0.4 匿名反向映射的类型

<!-- src: P0460-09 -->
#### 7.0.4.1 相关的 VMA 字段

<!-- src: P0460-10 -->
快速浏览反向映射之后，先退一步详细考察各数据类型，从 `struct vm_area_struct` 中与 `anon_vma` 对象有关的字段开始：

<!-- src: P0460-11; Listing 7-1 begins; exact source code -->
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

<!-- src: P0461-01; continuation of Listing 7-1; exact source code -->
```text
462          struct anon_vma *anon_vma;      /* Serialized by page_table_lock */
...
483  } __randomize_layout;
```

<!-- src: P0461-02 -->
清单 7-1：`include/linux/mm_types.h`：`struct vm_area_struct` 中的 `anon_vma` 字段

<!-- src: P0461-03; extractor misclassified introduction as heading -->
逐项考察这些字段：

<!-- src: P0461-04; extractor misclassified list item as heading -->
- `anon_vma_chain`：它是与此 VMA 相关的 AVC 对象链表的表头；各对象由 `same_vma` 字段连接。

<!-- src: P0461-05 -->
- `anon_vma`：指向新载入的匿名页簇将映射到的 `anon_vma` 对象，称为该 VMA 的活动 `anon_vma`。尤其要注意，如果尚未载入任何页簇，该字段为 `NULL`。

<!-- src: P0461-06 -->
#### 7.0.4.2 `struct anon_vma`

<!-- src: P0461-07 -->
现在考察匿名反向映射的核心数据结构 `struct anon_vma`：

<!-- src: P0461-08; Listing 7-2 begins; exact source code; PDF text layer wraps comments -->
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

<!-- src: P0462-01; continuation of Listing 7-2; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0462-02 -->
清单 7-2：`include/linux/rmap.h`：`struct anon_vma`

<!-- src: P0462-03; extractor misclassified introduction as heading -->
逐项考察这些字段：

<!-- src: P0462-04 -->
- `root`：指向本 `anon_vma` 所属进程之上的整个派生层级最顶端的 `struct anon_vma` 对象。主要用于让所有派生对象共用根对象的 `rwsem` 锁。

<!-- src: P0462-05 -->
- `rwsem`：读写信号量，用于同步访问所有 `anon_vma` 对象及 `struct anon_vma_chain` 内的 `rb` 节点。注意，加锁的粒度并非单个 `anon_vma`，而是通过只锁定根 `anon_vma`（即由 `root` 字段指向的、所有下层派生节点的最终父对象），锁住整棵 `anon_vma` 树。读写信号量允许多个读锁共存，但写锁具有排他性。通常使用 `anon_vma_lock_read()`、`anon_vma_lock_write()` 获取锁，使用 `anon_vma_unlock_read()`、`anon_vma_unlock_write()` 释放；读锁还有尝试获取的变体 `anon_vma_trylock_read()`。

<!-- src: P0462-06; item continues on next physical page -->
- `refcount`：原子引用计数，表示此对象被引用的次数。`get_anon_vma()` 增加计数，`put_anon_vma()` 减少计数（它在

<!-- page: 463 -->

<!-- src: P0463-01; continuation of P0462-06; extractor misclassified as heading -->
`__put_anon_vma()` 中完成主要工作）。内部反向映射函数也会在其他地方直接操作该计数。

<!-- src: P0463-02 -->
- `num_children`：统计 `parent` 字段指向本 `anon_vma` 的 `anon_vma` 对象数；与 `num_active_vmas` 一起用于 `anon_vma_clone()` 判断能否复用对象。

<!-- src: P0463-03 -->
- `num_active_vmas`：统计 `anon_vma` 字段指向此对象的 VMA 数量；与 `num_children` 配合决定能否复用 `anon_vma`。

<!-- src: P0463-04 -->
- `parent`：指向派生出此对象的父进程的 `anon_vma`；用于维护正确的 `num_children` 计数，在 `anon_vma_fork()` 中增加，在 `unlink_anon_vmas()` 中减少。

<!-- src: P0463-05 -->
- `rb_root`：红黑区间树的根，树中 `anon_vma_chain` 节点把 `anon_vma` 连到映射其页簇的 VMA。树以页簇的 `index` 字段为键；对于匿名内存，该字段通过 `__page_set_anon_rmap()` 设为页簇最初所映射地址的虚拟页偏移*。每个 VMA 的 `vm_pgoff` 字段指定其起始虚拟页偏移。同一区间范围内可能存在多个 VMA（例如派生后两个进程的 VMA），不同 VMA 也可能映射到不同虚拟页偏移（例如拆分后的 VMA），两者还可能同时发生。

<!-- src: P0463-06 -->
#### 7.0.4.3 `struct anon_vma_chain`

<!-- src: P0463-07 -->
下面考察 `struct anon_vma_chain` 对象：

<!-- src: P0463-08; Listing 7-3 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0463-09; footnote -->
* 若 `mremap()` 移动 VMA，原来的虚拟页偏移会保留。详细讨论见 8.2.3 节。

<!-- page: 464 -->

<!-- src: P0464-01; continuation of Listing 7-3; exact source code; PDF text layer wraps comment -->
```text
86          struct rb_node rb;                      /* locked by anon_vma->rwsem
*/
87          unsigned long rb_subtree_last;
88  #ifdef CONFIG_DEBUG_VM_RB
89          unsigned long cached_vma_start, cached_vma_last;
90  #endif
91  };
```

<!-- src: P0464-02 -->
清单 7-3：`include/linux/rmap.h`：`struct anon_vma_chain`

<!-- src: P0464-03 -->
逐项考察这些字段：

<!-- src: P0464-04 -->
- `vma`：此对象连接到 `anon_vma` 对象的那个 `struct vm_area_struct`（VMA）。

<!-- src: P0464-05 -->
- `anon_vma`：被连接到 VMA 的 `struct anon_vma` 对象。

<!-- src: P0464-06 -->
- `same_vma`：`struct list_head` 节点，把此对象连到所属 VMA 的 `anon_vma_chain` 字段，以及列表中的其他 `struct anon_vma_chain` 对象。

<!-- src: P0464-07 -->
- `rb`：红黑区间树的节点；该树以相关 `struct anon_vma` 的 `rb_root` 字段为根。

<!-- src: P0464-08 -->
- `rb_subtree_last`：保存此子树中各区间最大的排他式终止边界。区间树实现需要此字段（实现细节见 `include/linux/interval_tree_generic.h` 和 `mm/interval_tree.c`）。

<!-- src: P0464-09 -->
- `cached_vma_start`：在由 `CONFIG_DEBUG_VM_RB` 标志启用的 VM 红黑树调试功能中使用，用以确认所引用 VMA 起点的虚拟页偏移正确。

<!-- src: P0464-10 -->
- `cached_vma_last`：同一调试功能用它确认所引用 VMA 终点的虚拟页偏移正确。

<!-- src: P0464-11 -->
### 7.0.5 匿名反向映射的初始化

<!-- src: P0464-12 -->
已经考察了反向映射如何运作，以及其匿名形式所依赖的数据类型，下面来看它们最初如何初始化。

<!-- src: P0464-13 -->
每个 `struct vm_area_struct`（VMA）在 `anon_vma` 字段中引用新分配的匿名页簇将映射到的 `struct anon_vma`。重要的是，该字段默认设为 `NULL`；只有匿名内存经缺页载入并需要 `anon_vma` 时才填充。

<!-- src: P0464-14 -->
`anon_vma` 对象由 `anon_vma_prepare()` 初次设置。会载入匿名页的函数调用它，包括 `do_anonymous_page()`、`wp_page_copy()`、`do_cow_fault()`，以及栈扩展函数 `expand_downwards()` 和 `expand_upwards()`；大页与迁移函数也会调用，但这里不讨论。见清单 7-4。

<!-- src: P0464-15; Listing 7-4 begins; exact source code -->
```text
154  static inline int anon_vma_prepare(struct vm_area_struct *vma)
```

<!-- page: 465 -->

<!-- src: P0465-01; continuation of Listing 7-4; exact source code -->
```text
155  {
156          if (likely(vma->anon_vma))
157                  return 0;
158
159          return __anon_vma_prepare(vma);
160  }
```

<!-- src: P0465-02 -->
清单 7-4：`include/linux/rmap.h`：`anon_vma_prepare()`

<!-- src: P0465-03 -->
该函数会无条件被调用；只有尚无 `anon_vma` 对象时，才真正分配和初始化它，而此事由清单 7-5 所示的 `__anon_vma_prepare()` 完成。

<!-- src: P0465-04; Listing 7-5 begins; exact source code -->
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

<!-- src: P0466-01; continuation of Listing 7-5; exact source code -->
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
```

<!-- src: P0466-02 -->
清单 7-5：`mm/rmap.c`：`__anon_vma_prepare()`

<!-- src: P0466-03 -->
这里有许多细节要分析；先来看 `struct anon_vma` 与 `struct anon_vma_chain` 对象实际如何分配。

<!-- src: P0466-04; paragraph continues on next physical page -->
首先，为候选 `anon_vma` 分配对应的 `struct anon_vma_chain` 对象。注意，这样做只是因为

<!-- page: 467 -->

<!-- src: P0467-01; continuation of P0466-04 -->
VMA 尚无可指向的 `anon_vma`；我们未必需要分配新的 `anon_vma`，也许能复用已有对象。

<!-- src: P0467-02 -->
但无论如何，确实必须分配新的 `anon_vma_chain`，因为它表示 VMA 与 `anon_vma` 之间的连接。清单 7-6 所示的 `anon_vma_chain_alloc()` 负责分配。

<!-- src: P0467-03; exact source code -->
```text
139  static inline struct anon_vma_chain *anon_vma_chain_alloc(gfp_t gfp)
140  {
141          return kmem_cache_alloc(anon_vma_chain_cachep, gfp);
142  }
```

<!-- src: P0467-04 -->
清单 7-6：`mm/rmap.c`：`anon_vma_chain_alloc()`

<!-- src: P0467-05 -->
实际分配由 slab 函数 `kmem_cache_alloc()` 完成。slab 章节会详细讨论；从根本上说，此函数能够高效分配特定类型的对象。

<!-- src: P0467-06; extractor misclassified ordinary text as heading -->
这里用 `anon_vma_chain_cachep` 对象作为对象模板；它在 `anon_vma_init()` 中于早期初始化。

<!-- src: P0467-07; extractor placed introduction inside code fence -->
释放 `anon_vma_chain` 对象时使用清单 7-7 所示的 `anon_vma_chain_free()`。

<!-- src: P0467-08; exact source code -->
```text
144  static void anon_vma_chain_free(struct anon_vma_chain *anon_vma_chain)
145  {
146          kmem_cache_free(anon_vma_chain_cachep, anon_vma_chain);
147  }
```

<!-- src: P0467-09 -->
清单 7-7：`mm/rmap.c`：`anon_vma_chain_free()`

<!-- src: P0467-10 -->
它只是调用标准的 slab 释放函数 `kmem_cache_free()`。现在转向清单 7-8 所示的 `anon_vma_alloc()`，看看如何分配 `anon_vma` 对象。

<!-- src: P0467-11; Listing 7-8 begins; exact source code -->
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

<!-- src: P0468-01; continuation of Listing 7-8; exact source code -->
```text
106          return anon_vma;
107  }
```

<!-- src: P0468-02 -->
清单 7-8：`mm/rmap.c`：`anon_vma_alloc()`

<!-- src: P0468-03 -->
同样使用 `kmem_cache_alloc()` 分配对象，这次用的是 `anon_vma_cachep` slab 缓存对象。与 `anon_vma_chain` 的分配不同，这个缓存被设置为在分配时调用构造函数 `anon_vma_ctor()`，见清单 7-9。

<!-- src: P0468-04; exact source code -->
```text
450  static void anon_vma_ctor(void *data)
451  {
452          struct anon_vma *anon_vma = data;
453
454          init_rwsem(&anon_vma->rwsem);
455          atomic_set(&anon_vma->refcount, 0);
456          anon_vma->rb_root = RB_ROOT_CACHED;
457  }
```

<!-- src: P0468-05 -->
清单 7-9：`mm/rmap.c`：`anon_vma_ctor()`

<!-- src: P0468-06 -->
综合构造函数与 `anon_vma_alloc()`，`struct anon_vma` 对象在初始化时各字段如下：

<!-- src: P0468-07 -->
- `root`：指向自身。整个 `anon_vma` 树的 `rwsem` 加锁都发生在根上；树刚初始化时只有一个 `anon_vma`，因此必须锁自身。此外，换入或迁移时，该字段还用于把所有非独占映射的页簇归到 `anon_vma` 树的根（详见 7.0.12 节）。

<!-- src: P0468-08 -->
- `rwsem`：通过 `init_rwsem()` 初始化为未加锁状态。

<!-- src: P0468-09 -->
- `refcount`：在缓存内分配时原子地初始化为 0；但 `anon_vma_alloc()` 从缓存取得该对象时，原子地设为 1，因为分配它就意味着持有一个引用。

<!-- src: P0468-10 -->
- `num_children`：初始设为 0，但 `__anon_vma_prepare()` 会将它加到 1。之所以如此，是因为准备时尚不确定能否与已有 `anon_vma` 合并；更通用的做法是先设为 0，在准备阶段增加。

<!-- src: P0468-11 -->
- `num_active_vmas`：分配时同样设为 0；当 `__anon_vma_prepare()` 让 VMA 指向它时增加。

<!-- src: P0468-12 -->
- `parent`：与 `root` 类似，指向 `anon_vma` 自身。该字段用于更新派生后 `anon_vma` 的父对象的子节点计数；单个 `anon_vma` 以自身为根，逻辑上其父对象也就是自身。

<!-- src: P0468-13 -->
- `rb_root`：像内核中其他红黑树一样，设为 `RB_ROOT_CACHED` 定义的默认 `NULL` 状态。

<!-- page: 469 -->

<!-- src: P0469-01 -->
### 7.0.6 复用相邻 VMA 的 `anon_vma` 对象

<!-- src: P0469-02 -->
回到清单 7-5 的 `__anon_vma_prepare()`，可以看到它试图让当前 VMA 共用一个已有的 `struct anon_vma`。原因是：匿名映射的页簇以最初映射时的虚拟页偏移建立索引（文件映射则使用文件页偏移），而该偏移又用于在以 `rb_root` 为根的区间树中查找 VMA。因此，一个 `anon_vma` 很容易引用多个 VMA，合并具有相同属性的相邻虚拟映射非常可行。

<!-- src: P0469-03 -->
理论上，由于有虚拟页偏移，也可以合并其他兼容的 `anon_vma` 对象（下文讨论何谓兼容）；但这样做很耗时，而且 `mremap()` 移动页时会保留原虚拟页偏移，使问题更加复杂（`mremap()` 的深入讨论见 8.2.3 节）。

<!-- src: P0469-04 -->
因此，我们确实尝试复用以降低内核开销；具体由清单 7-10 所示的 `find_mergeable_anon_vma()` 完成。

<!-- src: P0469-05; Listing 7-10 begins; exact source code -->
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

<!-- src: P0470-01; continuation of Listing 7-10; exact source code -->
```text
1299           * not trying to minimize memory used for anon_vmas.
1300            */
1301          return anon_vma;
1302 }
```

<!-- src: P0470-02 -->
清单 7-10：`mm/mmap.c`：`find_mergeable_anon_vma()`

<!-- src: P0470-03 -->
它只尝试判断前一个或后一个 VMA 是否有兼容的 VMA；若有，就返回其 `struct anon_vma` 对象，供当前 VMA 使用，而无须新分配。

<!-- src: P0470-04; extractor misclassified introduction as heading -->
是否可合并 `anon_vma`，由清单 7-11 所示的 `reusable_anon_vma()` 检查。

<!-- src: P0470-05; exact source code; PDF text layer wraps signature -->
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
```

<!-- src: P0470-06 -->
清单 7-11：`mm/mmap.c`：`reusable_anon_vma()`

<!-- page: 471 -->

<!-- src: P0471-01 -->
根本的兼容性检查由稍后考察的 `anon_vma_compatible()` 执行。不过，还要求候选 `anon_vma` 所在的 `struct vm_area_struct->anon_vma_chain` 链表只有一个条目，即该 VMA 不能派生自进程 `fork()`。为便于说明，下面把它与 `anon_vma_compatible()` 的条件合在一起，见清单 7-12。

<!-- src: P0471-02; exact source code; PDF text layer wraps signature and expressions -->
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
```

<!-- src: P0471-03 -->
清单 7-12：`mm/mmap.c`：`anon_vma_compatible()`

<!-- src: P0471-04 -->
合起来看，`reusable_anon_vma()` 与 `anon_vma_compatible()` 要求两个 VMA 满足以下条件，才能共用 `struct anon_vma`。下文把前一个 VMA 记为 A，后一个记为 B：

<!-- src: P0471-05; extractor misclassified list item as heading -->
1. A 的虚拟映射终点必须恰好等于 B 的起点，即两个 VMA 必须相邻。

<!-- src: P0471-06 -->
2. 两个 VMA 的 NUMA 内存策略必须等价，由 `mpol_equal()` 检查。此主题不在本章范围内；内存策略详见 NUMA 章节。

<!-- src: P0471-07 -->
3. A、B 的 `vm_file` 必须等价：要么两者都是匿名映射，要么都是映射同一文件的 `MAP_PRIVATE` 映射（普通文件映射没有 `anon_vma` 对象，因此不适用）。

<!-- page: 472 -->

<!-- src: P0472-01 -->
4. A、B 的 VMA 标志必须相同，但基本访问标志 `VM_ACCESS_FLAGS`（包括 `VM_READ`、`VM_WRITE` 和 `VM_EXEC`）可以不同。从匿名页簇反向映射的角度看，页表映射建立的访问权限，以及不同访问权限要求不同 VMA 的事实，都无关紧要。此外，`VM_SOFTDIRTY` 也忽略，因为它纯粹提供信息，并不表示 VMA 的行为真正不同。

<!-- src: P0472-02 -->
5. 后一个 VMA 的 `vm_pgoff`，必须等于前一个 VMA 的 `vm_pgoff` 加上两个 VMA 的 `vm_start` 之差所对应的页偏移。换句话说，若映射的是文件，后一个 VMA 在文件中的偏移必须恰好接在前一个 VMA 之后；若为匿名 VMA，这就等价于两者紧邻。

<!-- src: P0472-03 -->
6. 已指向该 `anon_vma` 的相邻 VMA，其 `anon_vma_chain` 链表不能多于一个条目；也就是不能属于从父进程继承此映射的派生子进程。

<!-- src: P0472-04 -->
仔细看最后一项要求：它由 Linus 在提交 `d0e9fe1758f2: Simplify and comment on anon_vma re-use for anon_vma_prepare` 中引入，为的是简化映射了 `struct anon_vma` 对象的 VMA 的合并。

<!-- src: P0472-05 -->
这建立了一条不变式：若两个 VMA 的 `anon_vma` 字段指定同一个对象，那么它们的 `struct anon_vma_chain` 连接在意义上相同，即各自只有一个 AVC，且都把相同的 `anon_vma` 连接到自己。

<!-- src: P0472-06 -->
内核本已要求：只有关联了同一个 `anon_vma` 的两个 VMA 才能合并（由 `is_mergeable_anon_vma()` 检查）。再增加一条要求：仅当指向候选 `anon_vma` 的 VMA 未映射到父 `anon_vma` 对象时才能复用它，就使合并变得简单——只要在 `anon_vma_merge()` 中解除被移除 VMA 与其 `anon_vma` 的连接即可。

<!-- src: P0472-07 -->
若没有这项要求，就必须仔细检查并移动所有指向父 `anon_vma` 对象的映射，同时始终谨慎处理加锁。

<!-- src: P0472-08 -->
注意，复用 `anon_vma` 对象还有另一条路径：在 `anon_vma_clone()` 中克隆现有 VMA 的 `anon_vma` 结构。下文将讨论。

<!-- src: P0472-09 -->
### 7.0.7 连接 `anon_vma` 对象

<!-- src: P0472-10; extractor placed introduction inside code fence -->
通过 `anon_vma_chain_link()` 将 `struct anon_vma` 对象与 `struct vm_area_struct`（VMA）对象相连：

<!-- src: P0472-11; Listing 7-13 begins; exact source code -->
```text
149  static void anon_vma_chain_link(struct vm_area_struct *vma,
150                                  struct anon_vma_chain *avc,
151                                  struct anon_vma *anon_vma)
152  {
153          avc->vma = vma;
```

<!-- page: 473 -->

<!-- src: P0473-01; continuation of Listing 7-13; exact source code -->
```text
154          avc->anon_vma = anon_vma;
155          list_add(&avc->same_vma, &vma->anon_vma_chain);
156          anon_vma_interval_tree_insert(avc, &anon_vma->rb_root);
157  }
```

<!-- src: P0473-02 -->
清单 7-13：`mm/rmap.c`：`anon_vma_chain_link()`

<!-- src: P0473-03 -->
这是一个便利函数：将 AVC 的 `vma` 和 `anon_vma` 字段分别设为它所连接的 VMA 与 `anon_vma`；通过 `list_add()` 把 AVC 加入 VMA 的 `anon_vma_chain` 链表表头，并通过 `anon_vma_interval_tree_insert()` 加入以 `rb_root` 为根的 `anon_vma` 区间树。

<!-- src: P0473-04 -->
注意，`__anon_vma_prepare()` 会调用它来连接新分配的 `anon_vma` 和 `struct anon_vma_chain`；还有其他多个调用者。

<!-- src: P0473-05 -->
### 7.0.8 克隆 `anon_vma` 对象

<!-- src: P0473-06 -->
或许有些出乎意料，拆分和派生 `struct anon_vma` 结构所依赖的基本操作，是克隆现有 VMA 与 `anon_vma` 对象之间的连接。

<!-- src: P0473-07 -->
但仔细想就合理了：若与 `anon_vma` 对象的连接不止一条，说明该 VMA 曾随进程派生，因此无论如何都必须保留所有现有连接。

<!-- src: P0473-08 -->
拆分 VMA 时，会共享现有 `anon_vma`，新拆出的 VMA 必须保留此连接（见图 7-3）；进程派生时，当然也要先把与父进程的连接导入子 VMA，再为写时复制后的页加入子进程自己的新 `anon_vma`。

<!-- src: P0473-09; extractor misclassified introduction as heading -->
克隆操作由清单 7-14 所示的 `anon_vma_clone()` 完成。

<!-- src: P0473-10; Listing 7-14 begins; exact source code -->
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

<!-- src: P0474-01; continuation of Listing 7-14; exact source code; PDF text layer wraps comments -->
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

<!-- src: P0475-01; continuation of Listing 7-14; exact source code -->
```text
325          return -ENOMEM;
326  }
```

<!-- src: P0475-02 -->
清单 7-14：`mm/rmap.c`：`anon_vma_clone()`

<!-- src: P0475-03 -->
该函数复制现有 `struct vm_area_struct`（VMA）与 `struct anon_vma` 对象的连接：逆序遍历源 VMA 的 `anon_vma_chain` 链表*，逐个分配新 AVC，并通过 `anon_vma_chain_link()` 将其连接到源 VMA 所连接的每个 `anon_vma`，以及目标 VMA。

<!-- src: P0475-04 -->
遍历过程中，通过便利函数 `lock_anon_vma_root()` 获取相应根 `struct anon_vma` 的锁；若所连接的 `anon_vma` 位于另一棵树，该函数会先解锁再重新加锁。

<!-- src: P0475-05 -->
若在进程派生时调用此函数，目标 VMA 的 `anon_vma` 字段为 `NULL`；该条件用于区分派生专用逻辑与非派生逻辑。

<!-- src: P0475-06 -->
若克隆并非由缺页异常引起（即目标 VMA 已有一个指定的 `struct anon_vma`），就增加该对象的 `num_active_vmas`：克隆现有 VMA 的 `anon_vma` 结构，表示正为目标 `anon_vma` 指定一个新的 VMA。

<!-- src: P0475-07 -->
`anon_vma_clone()` 的调用者包括：调整 VMA（包括合并）时使用的 `__vma_adjust()`，拆分 VMA 时使用的 `__split_vma()`，执行 `mremap()` 时使用的 `copy_vma()`，以及 VMA 进程派生时使用的 `anon_vma_fork()`。

<!-- src: P0475-08 -->
### 7.0.9 进程派生时复用 `anon_vma` 对象

<!-- src: P0475-09 -->
与 7.0.6 节所述的 `__anon_vma_prepare()` 类似，进程派生时，`anon_vma_clone()` 会尽可能复用已有的 `anon_vma` 对象。

<!-- src: P0475-10 -->
先检查目标 VMA 未设置 `anon_vma`，以确定这是派生操作；随后检查以下条件：

<!-- src: P0475-11 -->
1. 存在源 `anon_vma`。

<!-- src: P0475-12 -->
2. 其子对象数为零或一个（即它不是已经发生过派生的 `anon_vma` 树根）。

<!-- src: P0475-13 -->
3. 至关重要的是，`num_active_vmas` 为 0，即这是没有任何 VMA 指向它的“僵尸”对象。

<!-- src: P0475-14 -->
这会在什么情况下发生？如果进程反复派生，而每个子进程都很快退出（于是各自调用 `unlink_anon_vmas()`），就会留下空的 `anon_vma` 对象；它们只指向子 AVC，导致 `anon_vma` 对象不必要地增长。

<!-- src: P0475-15; footnote -->
* 之所以逆序遍历，是因为较新的 `struct anon_vma_chain` 对象加在列表头部而非尾部；向目标 VMA 列表加入对象时也会加在头部，因此必须逆序遍历才能维持相同顺序。

<!-- page: 476 -->

<!-- src: P0476-01 -->
### 7.0.10 派生 `anon_vma` 对象

<!-- src: P0476-02 -->
进程派生是任何 Unix 系统的关键操作：从“父”进程克隆出“子”进程，子进程仅以写时复制语义映射父进程内存，从而高效完成克隆。

<!-- src: P0476-03 -->
进程派生时，调用 `dup_mmap()` 复制所有现有内存映射；它再调用清单 7-15 所示的 `anon_vma_fork()`，完成与 `anon_vma` 对象有关的派生工作。

<!-- src: P0476-04; Listing 7-15 begins; exact source code -->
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

<!-- src: P0477-01; continuation of Listing 7-15; exact source code -->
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
```

<!-- src: P0477-02 -->
清单 7-15：`mm/rmap.c`：`anon_vma_fork()`

<!-- src: P0477-03 -->
首先检查原有 VMA 是否指向 `struct anon_vma`；若没有，无须操作。

<!-- src: P0477-04; extractor misclassified introduction as heading -->
否则，该函数：

<!-- src: P0477-05; extractor misclassified list item as heading -->
1. 调用上述 `anon_vma_clone()`，复制与父进程 `anon_vma` 对象的连接。

<!-- src: P0477-06; extractor misclassified list item as heading -->
2. 检查是否复用了一个 `anon_vma`；若是，函数直接返回。

<!-- src: P0477-07; extractor misclassified list item as code -->
3. 若未复用，就通过 `anon_vma_alloc()` 分配新对象，再通过 `anon_vma_chain_alloc()` 分配一个 `struct anon_vma_chain`。

<!-- src: P0477-08 -->
4. 从父进程 `anon_vma` 的根确定新对象的 `root`，设置 `parent`，再增加对根 `anon_vma` 的一个引用。

<!-- src: P0477-09 -->
5. 让此 VMA 指向新分配的 `anon_vma`，作为写时复制的新目标；再通过 `anon_vma_chain_link()` 把所有对象连接起来。

<!-- src: P0477-10; paragraph continues on next physical page -->
在 `do_wp_page()` 中，页不再写时复制时，或者通过 `page_add_new_anon_rmap()` 创建新 `anon_vma` 映射；或者若现在只有单一进程独占该页，就通过

<!-- page: 478 -->

<!-- src: P0478-01; continuation of P0477-10 -->
`page_move_anon_rmap()` 将页从父进程 `anon_vma` 移出。下文 7.0.12 节会考察这些操作及其他页簇反向映射操作。

<!-- src: P0478-02 -->
注意，已存在的共享页簇若通过 `page_add_anon_rmap()` 换入或迁移，会指向根 `anon_vma`。同样详见 7.0.12 节。

<!-- src: P0478-03 -->
重要的是：`anon_vma` 对象映射到派生子进程的 VMA，并不一定意味着该 VMA 仍映射着这个页簇。子进程可能已对页簇写时复制；事实上，映射随时可能在我们操作期间消失。

<!-- src: P0478-04 -->
反向映射只负责找出可能存在映射的候选 VMA；遍历反向映射时，仍必须检查映射是否实际存在。其具体做法见 7.0.16 节。

<!-- src: P0478-05 -->
### 7.0.11 VMA 的拆分与合并

<!-- src: P0478-06 -->
发生 `anon_vma` 克隆的函数有两个：`__vma_adjust()` 是修改 VMA 时使用的核心函数；`__split_vma()` 在拆分 VMA 时调用，随后还会调用 `__vma_adjust()` 以反映 VMA 结构变化。

<!-- src: P0478-07 -->
前者只在某些情况下克隆，例如 `mprotect()` 改变 VMA 的一部分的保护属性（如一部分可读写，另一部分只读），导致 VMA 边界变化，且其中一部分需要导入另一部分的 `anon_vma` 对象时。

<!-- src: P0478-08 -->
后者总会克隆，因为它创建了新的 `struct vm_area_struct`（VMA），必须导入现有的 `anon_vma` 层级。

<!-- src: P0478-09 -->
不过，还需说明：这些变化发生后，究竟由什么将 `rb_root` 区间树条目更新为指向正确的 AVC 对象？

<!-- src: P0478-10 -->
答案是 `__vma_adjust()`：在调整 VMA 的 `vm_start`、`vm_end` 和 `vm_pgoff` 字段之前（区间树用这三个字段判断映射到哪个 VMA），它先调用清单 7-16 所示的 `anon_vma_interval_tree_pre_update_vma()`。

<!-- src: P0478-11; Listing 7-16 begins; exact source code -->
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

<!-- src: P0479-01; continuation of Listing 7-16; exact source code -->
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
```

<!-- src: P0479-02 -->
清单 7-16：`mm/mmap.c`：`anon_vma_interval_tree_pre_update_vma()`

<!-- src: P0479-03 -->
它遍历与 VMA 相连的所有 `struct anon_vma`，通过 `anon_vma_interval_tree_remove()` 移除指向此 VMA 的全部引用。调整完成后，调用清单 7-17 所示的 `anon_vma_interval_tree_post_update_vma()`，按修正后的 VMA 区间恢复这些引用。

<!-- src: P0479-04; exact source code -->
```text
479  static inline void
480  anon_vma_interval_tree_post_update_vma(struct vm_area_struct *vma)
481  {
482          struct anon_vma_chain *avc;
483
484          list_for_each_entry(avc, &vma->anon_vma_chain, same_vma)
485                  anon_vma_interval_tree_insert(avc, &avc->anon_vma->rb_root);
486  }
```

<!-- src: P0479-05 -->
清单 7-17：`mm/mmap.c`：`anon_vma_interval_tree_post_update_vma()`

<!-- src: P0479-06 -->
`__vma_adjust()` 合并两个允许合并的 VMA 时，还会执行另一项任务（稍后详述）：通过 `anon_vma_merge()` 真正完成合并。正如 7.0.6 节所述，它只需移除被吸收 VMA 的 AVC 状态即可，见清单 7-18。

<!-- src: P0479-07; exact source code -->
```text
162  static inline void anon_vma_merge(struct vm_area_struct *vma,
163                                    struct vm_area_struct *next)
164  {
165          VM_BUG_ON_VMA(vma->anon_vma != next->anon_vma, vma);
166          unlink_anon_vmas(next);
167  }
```

<!-- src: P0479-08 -->
清单 7-18：`include/linux/rmap.h`：`anon_vma_merge()`

<!-- src: P0479-09; extractor misclassified ordinary text as heading -->
被吸收 VMA 的 `struct anon_vma` 对象由 `unlink_anon_vmas()` 移除；下文将讨论此函数。

<!-- src: P0479-10 -->
实际合并由 `vma_merge()` 完成；它最终通过清单 7-19 所示的 `is_mergeable_anon_vma()` 判断 `anon_vma` 对象是否可以合并。

<!-- src: P0479-11; Listing 7-19 begins; exact source code -->
```text
1015 static inline int is_mergeable_anon_vma(struct anon_vma *anon_vma1,
```

<!-- page: 480 -->

<!-- src: P0480-01; continuation of Listing 7-19; exact source code -->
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
```

<!-- src: P0480-02 -->
清单 7-19：`mm/mmap.c`：`is_mergeable_anon_vma()`

<!-- src: P0480-03 -->
若两个 VMA 都有 `anon_vma` 对象，检查很简单：两者必须把新分配的页簇交给同一个 `anon_vma`，即它们的 `anon_vma` 字段必须指向同一对象。

<!-- src: P0480-04 -->
若任一 VMA 没有 `anon_vma`，检查就简化为确保该 VMA 不是派生的产物；把非派生 VMA 指向派生的 `anon_vma` 会造成误导。

<!-- src: P0480-05 -->
注意，`vma` 是否为 `NULL` 的检查，是 `vma_merge()` 判断前后两个 VMA 是否可合并 `anon_vma` 时专门使用的；此时不需要前述检查。

<!-- src: P0480-06 -->
### 7.0.12 页簇的 `anon_vma` 操作

<!-- src: P0480-07 -->
将页簇连到 `struct anon_vma` 的主要方法是 `page_add_new_anon_rmap()`。它在页簇新分配时调用，因此无须对既有状态格外谨慎：

<!-- src: P0480-08; Listing 7-20 begins; exact source code -->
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

<!-- src: P0481-01; continuation of Listing 7-20; exact source code -->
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
```

<!-- src: P0481-02 -->
清单 7-20：`mm/rmap.c`：`page_add_new_anon_rmap()`

<!-- src: P0481-03 -->
函数设置页簇的 `PG_swapbacked` 标志，因为该页簇现在已确立为匿名页簇；初始化关键的 `_mapcount` 字段（分配时为 -1，故设为 0 相当于增加一次，表示页簇现在已被映射）；更新统计；并处理复合页簇的透明大页（THP）情形（详见大页章节）。

<!-- src: P0481-04 -->
最后，真正将页簇指定给 `struct anon_vma` 的操作在 `__page_set_anon_rmap()` 中完成；稍后考察。

<!-- src: P0481-05 -->
通常的缺页处理逻辑都会调用此函数：`do_anonymous_page()` 载入新匿名页时；`do_swap_page()` 载入新交换页时；`wp_page_copy()` 为写时复制映射复制页时；进程派生后、已执行 `anon_vma_fork()` 的 `copy_present_page()`；以及 `MAP_PRIVATE` 文件后备映射写时复制后使用的 `do_set_pte()`。

<!-- src: P0481-06 -->
迁移、大页、uprobe、交换文件和 `userfaultfd()` 逻辑也引用该函数，但这些内容不在本节讨论范围内。

<!-- src: P0481-07 -->
若要为已有映射的页簇增加新映射，就须更谨慎一些，见清单 7-21。

<!-- src: P0481-08; Listing 7-21 begins; exact source code -->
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

<!-- src: P0482-01; continuation of Listing 7-21; exact source code -->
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

<!-- src: P0483-01; continuation of Listing 7-21; exact source code -->
```text
1243           else
1244                  __page_check_anon_rmap(page, vma, address);
1245
1246          mlock_vma_page(page, vma, compound);
1247 }
```

<!-- src: P0483-02 -->
清单 7-21：`mm/rmap.c`：`page_add_anon_rmap()`

<!-- src: P0483-03 -->
总体上，这与 `page_add_new_anon_rmap()` 相似，但增加了若干检查及内核同页合并（KSM）处理（后者不在本书范围内）；它增加映射计数，而非直接设置计数；只在首次建立映射时更新统计，由 `atomic_inc_and_test()` 判定——该函数在递增后值为零时返回真。

<!-- src: P0483-04 -->
另一个区别是以 `rmap_t` 传递描述映射特征的标志：

<!-- src: P0483-05 -->
- `RMAP_NONE`：无特殊处理；若 `struct page *page` 实际指向复合页簇的子页，该页在 PTE 层映射，而不是作为大页映射。

<!-- src: P0483-06 -->
- `RMAP_EXCLUSIVE`：表示该页簇由单一进程独占映射。

<!-- src: P0483-07 -->
- `RMAP_COMPOUND`：表示该页簇作为大页映射。

<!-- src: P0483-08 -->
还调用 `mlock_vma_page()`：若 VMA 设置了 `VM_LOCKED`（通常是用户指定 `MCL_FUTURE`），就把页簇标为经 `mlock()` 锁定。更多内容见 8.2.1 节。

<!-- src: P0483-09 -->
`page_add_anon_rmap()` 由 KSM 和大页逻辑调用（前者不在本书范围内，后者专门在大页章节讨论）；还会在进程派生后恢复独占 PTE 条目时由 `restore_exclusive_pte()` 以 `RMAP_NONE` 调用，在 `do_swap_page()` 换入时调用，在 `remove_migration_pte()` 迁移时调用，并在 `unuse_pte()` 中使换出后的 PTE 不再使用时调用。

<!-- src: P0483-10 -->
对 `page_add_anon_rmap()` 和 `page_add_new_anon_rmap()` 而言，真正建立页簇映射的都是清单 7-22 所示的 `__page_set_anon_rmap()`。

<!-- src: P0483-11; Listing 7-22 begins; exact source code -->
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

<!-- src: P0484-01; continuation of Listing 7-22; exact source code -->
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
```

<!-- src: P0484-02 -->
清单 7-22：`mm/rmap.c`：`__page_set_anon_rmap()`

<!-- src: P0484-03; extractor misclassified introduction as heading -->
该函数的逻辑如下：

<!-- src: P0484-04 -->
1. 通过 `PageAnon()` 检查页簇是否已标为匿名；它是 `folio_test_anon()` 的简单包装，而后者只检查 `mapping` 字段是否设置 `PAGE_MAPPING_ANON`（详见下文）。

<!-- src: P0484-05 -->
2. 重要的是：如果页不是通过 `RMAP_EXCLUSIVE` 独占映射，就要映射到根 `struct anon_vma`，而非 `struct vm_area_struct`（VMA）所指向的对象。对于派生的进程，这很合理：其 `root` 可能不指向自身，这些页簇仍处于写时复制状态，只有发生写时复制之后才会移到专属 `anon_vma`。常见用途是在 `do_swap_page()` 中换入，以及在 `remove_migration_pte()` 中迁移。

<!-- src: P0484-06 -->
3. 将页簇的 `mapping` 字段设为 `anon_vma` 对象地址加 `PAGE_MAPPING_ANON` 偏移；该标记说明此映射指向的是 `anon_vma`，而非 `struct address_space`。

<!-- src: P0484-07; extractor misclassified list item as heading -->
4. 通过 `linear_page_index()` 将页簇的 `index` 设为其在 VMA 内的虚拟页偏移。

<!-- src: P0484-08; extractor misclassified list item as heading -->
5. 若映射为独占映射，就设置页簇标志 `PG_anon_exclusive`。

<!-- page: 485 -->

<!-- src: P0485-01; extractor misclassified introduction as heading -->
下面考察清单 7-23 所示的 `linear_page_index()`。

<!-- src: P0485-02; exact source code -->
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
```

<!-- src: P0485-03 -->
清单 7-23：`include/linux/pagemap.h`：`linear_page_index()`

<!-- src: P0485-04 -->
略去讨论范围外的大页边界情形，该函数求出指定地址在 VMA 内的页偏移，再加上 VMA 的 `vm_pgoff`。对于匿名映射，后者是映射的虚拟页偏移。

<!-- src: P0485-05 -->
这里还谨慎处理一种特殊情况：`mremap()` 可以移动 VMA，但为避免更新相关页簇的 `index` 字段，`vm_pgoff` 会保持不变。因此，计算地址相对于 VMA 起点的页偏移，再加 `vm_pgoff`，而非简单地将地址除以页大小。`mremap()` 详见 8.2.3 节。若页簇曾处于写时复制状态，但如今只剩唯一实例，就不将它新加入 `anon_vma`，而是通过清单 7-24 所示的 `page_move_anon_rmap()` 移动它。

<!-- src: P0485-06; Listing 7-24 begins; exact source code -->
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

<!-- src: P0486-01; continuation of Listing 7-24; exact source code -->
```text
1113           /*
1114           * Ensure that anon_vma and the PAGE_MAPPING_ANON bit are written
1115           * simultaneously, so a concurrent reader (eg folio_referenced()'s
1116           * folio_test_anon()) will not see one without the other.
1117            */
1118          WRITE_ONCE(page->mapping, (struct address_space *) anon_vma);
1119          SetPageAnonExclusive(subpage);
1120 }
```

<!-- src: P0486-02 -->
清单 7-24：`mm/rmap.c`：`page_move_anon_rmap()`

<!-- src: P0486-03 -->
它只设置 `mapping` 和页簇标志 `PG_anon_exclusive`。从页簇移除 `anon_vma` 映射由清单 7-73 所示的 `page_remove_rmap()` 完成。

<!-- src: P0486-04; Listing 7-25 begins; exact source code -->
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

<!-- src: P0487-01; continuation of Listing 7-25; exact source code -->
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
```

<!-- src: P0487-02 -->
清单 7-25：`mm/rmap.c`：`page_remove_rmap()`

<!-- src: P0487-03 -->
若是文件映射，函数委托给 `page_remove_file_rmap()`；若为复合映射，则委托给 `page_remove_anon_compound_rmap()`（用于透明大页，不在本节范围内）；否则只减少页簇的 `_mapcount`，若它达到 -1，就减少匿名已映射页数的统计值。

<!-- src: P0487-04 -->
在某些不在本节范围内的 THP 和 cgroup 处理之后，调用 `munlock_vma_page()`：若 VMA 设置了 `VM_LOCKED`，就移除页簇已有的 `mlock()` 状态（详见 8.2.1 节）。

<!-- src: P0487-05 -->
调用此移除函数的包括：`zap_pte_range()`；释放旧页时的 `wp_page_copy()`；解除映射时遍历反向映射的 `try_to_unmap_one()`（下文 9.9.3 节详述）；反向映射遍历函数 `try_to_migrate_one()` 和 `page_make_device_exclusive_one()`；以及不在讨论范围内的一些 KSM 和大页函数。

<!-- src: P0487-06 -->
注意页簇的 `_mapcount` 非常重要：页簇被映射时增加，像这里解除映射时减少。此字段在这里及其他地方用于判断页簇是否仍有映射、是否为独占映射，或者是否属于共享映射。

<!-- src: P0487-07 -->
### 7.0.13 文件后备页簇的反向映射操作

<!-- src: P0487-08 -->
文件后备页簇也通过 `_mapcount` 统计映射它的 VMA 数；通过 `page_add_file_rmap()` 将映射加入页簇反向映射：

<!-- src: P0487-09; Listing 7-26 begins; exact source code -->
```text
1285 /**
1286   * page_add_file_rmap - add pte mapping to a file page
1287   * @page:       the page to add the mapping to
```

<!-- page: 488 -->

<!-- src: P0488-01; continuation of Listing 7-26; exact source code -->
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
```

<!-- src: P0488-02 -->
清单 7-26：`mm/rmap.c`：`page_add_file_rmap()`

<!-- src: P0488-03 -->
略去讨论范围外的大页处理，这里只增加 `_mapcount`，并调用 `mlock_vma_page()` 处理通过 `mlock()` 锁定的 VMA。

<!-- src: P0488-04 -->
文件后备页簇映射通过 `page_remove_rmap()` 移除，后者再调用清单 7-74 所示的 `page_remove_file_rmap()`。

<!-- src: P0488-05; exact source code -->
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
```

<!-- src: P0488-06 -->
清单 7-27：`mm/rmap.c`：`page_remove_file_rmap()`

<!-- src: P0488-07; extractor misclassified ordinary text as heading -->
略去讨论范围外的大页情况，该函数只是减少页簇的映射计数。

<!-- page: 489 -->

<!-- src: P0489-01 -->
### 7.0.14 解除 `anon_vma` 对象的连接

<!-- src: P0489-02; extractor misclassified ordinary text as heading -->
当 `struct vm_area_struct`（VMA）需要解除所有已附着的 `struct anon_vma` 映射时，相关代码调用 `unlink_anon_vmas()`：

<!-- src: P0489-03; Listing 7-28 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0490-01; Listing 7-28 continued; exact source code; PDF text layer wraps identifier -->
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
```

<!-- src: P0490-02 -->
清单 7-28：`mm/rmap.c`：`unlink_anon_vmas()`

<!-- src: P0490-03 -->
该函数遍历 `struct vm_area_struct`（VMA）的 `anon_vma_chain` 链表，通过每个 `struct anon_vma_chain` 对象找到与之连接的各个 `struct anon_vma` 对象，并从底层 `anon_vma` 中移除这个 VMA。

<!-- src: P0490-04 -->
这个操作在根 `anon_vma` 的锁保护下进行。`lock_anon_vma_root()` 是一个便利函数，它获取读写信号量的写锁；如果遇到指向另一棵 `anon_vma` 树的 AVC，就释放先前的锁并获取新的锁。

<!-- src: P0490-05 -->
如果因此有 `anon_vma` 变为空，就递减其 `num_children` 计数，并将其留在 `anon_vma_chain` 上供稍后处理。原因是我们需要调用 `put_anon_vma()` 来递减该 `anon_vma` 的引用计数，并在计数到零时释放它；这一操作本身需要获取根对象读写信号量的写锁，因此必须先处理链表并释放当前锁，才能处理这些对象。

<!-- src: P0490-06 -->
如果条目并未变空，我们只需将该条目从链表中删除，并通过 `anon_vma_chain_free()` 释放 AVC。注意，这意味着 `anon_vma` 对象可能继续留存；如果它们是某棵 `anon_vma` 树的一部分，甚至可能成为“僵尸”对象。不过，如 7.0.9 节所述，我们有重用这些对象的机制。这一过程结束后，递减 VMA 的目标 `anon_vma->num_active_vmas` 字段，并将其目标 `anon_vma` 设为 `NULL`。

<!-- src: P0490-07; source says ABC where AVC is expected -->
完成上述操作后，释放锁，终于可以清理那些空的 `anon_vma`。清理时先调用 `put_anon_vma()`，然后从 VMA 的 `anon_vma_chain` 链表中移除 ABC，并像前面一样通过 `anon_vma_chain_free()` 释放 AVC。

<!-- src: P0490-08 -->
下面查看清单 7-29 所示的 `put_anon_vma()`。

<!-- src: P0490-09; Listing 7-29 begins; exact source code -->
```text
113  static inline void put_anon_vma(struct anon_vma *anon_vma)
114  {
115          if (atomic_dec_and_test(&anon_vma->refcount))
116                  __put_anon_vma(anon_vma);
```

<!-- page: 491 -->

<!-- src: P0491-01; Listing 7-29 continued; exact source code -->
```text
117  }
```

<!-- src: P0491-02 -->
清单 7-29：`include/linux/rmap.h`：`put_anon_vma()`

<!-- src: P0491-03; extractor misclassified ordinary text as heading -->
引用计数递减；如果减至零，就调用清单 7-30 所示的 `__put_anon_vma()`。

<!-- src: P0491-04; Listing 7-30; exact source code -->
```text
2343 void __put_anon_vma(struct anon_vma *anon_vma)
2344 {
2345          struct anon_vma *root = anon_vma->root;
2346
2347          anon_vma_free(anon_vma);
2348          if (root != anon_vma && atomic_dec_and_test(&root->refcount))
2349                  anon_vma_free(root);
2350 }
```

<!-- src: P0491-05 -->
清单 7-30：`mm/rmap.c`：`__put_anon_vma()`

<!-- src: P0491-06; extractor misclassified ordinary text as heading -->
该函数释放 `anon_vma`；如果根对象的引用计数为 1，也将其释放。

<!-- src: P0491-07 -->
### 7.0.15 遍历反向映射

<!-- src: P0491-08 -->
我们已经详细考察了反向映射的结构和维护方式，但还没有看到它在实际操作中的运用，也就是如何用它对一个页簇的 VMA 执行操作。

<!-- src: P0491-09; extractor misclassified ordinary text as heading -->
执行此操作的关键函数是清单 7-31 所示的 `rmap_walk()`。

<!-- src: P0491-10; Listing 7-31; exact source code -->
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
```

<!-- src: P0491-11 -->
清单 7-31：`mm/rmap.c`：`rmap_walk()`

<!-- src: P0491-12 -->
另一个能够完成同一操作的函数是 `rmap_walk_locked()`。它假定调用方已持有相应的反向映射锁：匿名页对应根 `struct anon_vma->rwsem` 锁，文件后备页对应 `struct address_space->i_mmap_rwsem` 锁，见清单 7-32。

<!-- src: P0491-13; Listing 7-32 begins; exact source code -->
```text
2504 /* Like rmap_walk, but caller holds relevant rmap lock */
2505 void rmap_walk_locked(struct folio *folio, struct rmap_walk_control *rwc)
2506 {
2507          /* no ksm support for now */
```

<!-- page: 492 -->

<!-- src: P0492-01; Listing 7-32 continued; exact source code -->
```text
2508          VM_BUG_ON_FOLIO(folio_test_ksm(folio), folio);
2509          if (folio_test_anon(folio))
2510                  rmap_walk_anon(folio, rwc, true);
2511           else
2512                  rmap_walk_file(folio, rwc, true);
2513 }
```

<!-- src: P0492-02 -->
清单 7-32：`mm/rmap.c`：`rmap_walk_locked()`

<!-- src: P0492-03 -->
内核同页合并（Kernel Same-page Merging，KSM）的处理不在讨论范围内，因此这里略过。深入各个遍历函数之前，先看清单 7-33 所示的 `struct rmap_walk_control`。

<!-- src: P0492-04; Listing 7-33; exact source code -->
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
```

<!-- src: P0492-05 -->
清单 7-33：`include/linux/rmap.h`：`struct rmap_walk_control`

<!-- src: P0492-06; extractor misclassified ordinary text as heading -->
该结构让调用方指定遍历参数，以及一组在遍历过程中特定时点调用的函数：

<!-- src: P0492-07 -->
- `arg`：任意的用户自定义值；遍历期间调用 `rmap_one()` 和 `invalid_vma()` 时会传入它，`anon_lock()` 也可通过 `rwc` 对象访问它。如果遍历需要随过程传递某种状态，这个字段便有用处。

<!-- page: 493 -->

<!-- src: P0493-01 -->
- `try_lock`：指示在根 `struct anon_vma` 读写信号量发生争用时是否中止遍历。如果发生争用，`contended` 字段会设为 `true`。当应优先使用 `anon_vma_trylock_read()` 这一锁定变体而非 `anon_vma_lock_read()`，从而不等待获取锁时，就使用此字段。

<!-- src: P0493-02; extractor misclassified list item as heading -->
- `contended`：见上文。

<!-- src: P0493-03 -->
- `rmap_one`：对找到的每个映射此页簇的 `struct vm_area_struct`（VMA）对象调用的函数。如果该函数返回 `false`，遍历就中止。

<!-- src: P0493-04 -->
- `done`：检查每个 VMA 后调用；它以页簇为参数，用来判断操作是否已经完成。如果此函数非 `NULL` 且返回 `true`，遍历即终止。

<!-- src: P0493-05 -->
- `anon_lock`：可选函数。如果调用方能够确定更高效的办法，就用它替代默认的锁定机制 `rmap_walk_anon_lock()`。

<!-- src: P0493-06; extractor misclassified list item as heading -->
- `invalid_vma`：用于判断某个 VMA 是否值得关注；返回 `true` 时跳过该 VMA。

<!-- src: P0493-07; extractor misclassified ordinary text as heading -->
下面查看清单 7-34 所示的 `rmap_walk_anon()` 函数。

<!-- src: P0493-08; Listing 7-34 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0494-01; Listing 7-34 continued; exact source code -->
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
```

<!-- src: P0494-02 -->
清单 7-34：`mm/rmap.c`：`rmap_walk_anon()`

<!-- src: P0494-03 -->
如果锁已在别处持有（即调用的是 `rmap_walk_locked()`），就通过清单 7-35 所示的辅助函数 `folio_anon_vma()` 取得 `struct anon_vma` 对象。

<!-- src: P0494-04; Listing 7-35; exact source code -->
```text
778  struct anon_vma *folio_anon_vma(struct folio *folio)
779  {
780          unsigned long mapping = (unsigned long)folio->mapping;
781
782          if ((mapping & PAGE_MAPPING_FLAGS) != PAGE_MAPPING_ANON)
783                  return NULL;
784          return (void *)(mapping - PAGE_MAPPING_ANON);
785  }
```

<!-- src: P0494-05 -->
清单 7-35：`mm/util.c`：`folio_anon_vma()`

<!-- src: P0494-06 -->
该函数从页簇提取其 `anon_vma` 映射。页簇的 `mapping` 字段可能被复用，包含 `PAGE_MAPPING_ANON`（表示匿名映射）、`PAGE_MAPPING_MOVABLE` 或 `PAGE_MAPPING_KSM`（前两者的组合），因此必须将 `PAGE_MAPPING_FLAGS` 掩码后的位与 `PAGE_MAPPING_ANON` 精确比较，才能判定它是匿名映射。

<!-- src: P0494-07; extractor misclassified ordinary text as heading -->
随后，该函数仅从此字段提取 `struct anon_vma` 并将其返回。

<!-- src: P0494-08; extractor misclassified ordinary text as heading -->
下面查看清单 7-36 所示的 `rmap_walk_anon_lock()`。

<!-- page: 495 -->

<!-- src: P0495-01; Listing 7-36; exact source code -->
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
```

<!-- src: P0495-02 -->
清单 7-36：`mm/rmap.c`：`rmap_walk_anon_lock()`

<!-- src: P0495-03 -->
如果提供了自定义 `anon_lock()` 函数，就使用它。否则，按照前述方式，通过 `folio_anon_vma()` 从页簇确定 `anon_vma` 对象。

<!-- src: P0495-04 -->
然后，通过 `anon_vma_trylock_read()` 尝试获取 `anon_vma` 树根对象的读锁。如果未能成功且指定了 `try_lock` 字段，就标记锁发生争用并中止。否则，通过 `anon_vma_lock_read()` 等待锁可用。

<!-- src: P0495-05; source says rmap_walk_anon_lock() here -->
回到 `rmap_walk_anon_lock()`，接下来通过 `folio_pgoff()` 确定将 `anon_vma` 对象映射到 VMA 的 `struct anon_vma_chain` 对象范围；对于非大页映射，`folio_pgoff()` 只是使用页簇的 `index` 字段。

<!-- src: P0495-06 -->
我们通过清单 7-37 所示的 `anon_vma_interval_tree_foreach()` 宏，确定哪些 AVC 覆盖这一范围。

<!-- src: P0495-07; Listing 7-37 begins; exact source code -->
```text
2572 #define anon_vma_interval_tree_foreach(avc, root, start, last)           \
```

<!-- page: 496 -->

<!-- src: P0496-01; Listing 7-37 continued; exact source code -->
```text
2573          for (avc = anon_vma_interval_tree_iter_first(root, start, last); \
2574               avc; avc = anon_vma_interval_tree_iter_next(avc, start, last))
```

<!-- src: P0496-02 -->
清单 7-37：`include/linux/mm.h`：`anon_vma_interval_tree_foreach()`

<!-- src: P0496-03 -->
该宏通过连接用的 `struct anon_vma_chain` 对象，遍历与此页簇的 `struct anon_vma` 字段连接的所有 `struct vm_area_struct`（VMA）。

<!-- src: P0496-04 -->
在 `rmap_walk_anon()` 执行的这轮循环的每次迭代中，我们通过 `vma_address()`（进而通过 `vma_pgoff_address()`）确定页簇在 VMA 中的地址，然后按上述语义依次将它交给所提供的 `invalid_vma()`、`rmap_one()` 和 `done()` 函数处理。

<!-- src: P0496-05; extractor misclassified ordinary text as heading -->
下面查看文件后备页簇的对应遍历函数，即清单 7-38 所示的 `rmap_walk_file()`。

<!-- src: P0496-06; Listing 7-38 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0497-01; Listing 7-38 continued; exact source code -->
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
```

<!-- src: P0497-02 -->
清单 7-38：`mm/rmap.c`：`rmap_walk_file()`

<!-- src: P0497-03; extractor misclassified ordinary text as heading -->
这个函数与 `rmap_walk_anon()` 对应，只是执行文件后备映射所需的相应操作。

<!-- src: P0497-04; extractor misclassified ordinary text as heading -->
两种情况下，我们都通过清单 7-39 所示的 `vma_address()` 确定页簇的虚拟地址。

<!-- src: P0497-05; Listing 7-39; exact source code -->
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
```

<!-- src: P0497-06 -->
清单 7-39：`mm/internal.h`：`vma_address()`

<!-- page: 498 -->

<!-- src: P0498-01 -->
其工作方式是先通过 `page_to_pgoff()` 确定页簇在映射中的页偏移（对于非大页，这就是 `struct folio` 的 `index` 字段），再将该值传给清单 7-40 所示的 `vma_pgoff_address()`，由后者完成主要计算。

<!-- src: P0498-02; Listing 7-40; exact source code -->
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
```

<!-- src: P0498-03 -->
清单 7-40：`mm/internal.h`：`vma_pgoff_address()`

<!-- src: P0498-04 -->
对于非复合页（在此情形下即非大页），计算只需取给定页偏移减去 `struct vm_area_struct`（VMA）的 `vm_pgoff` 字段，乘以基本页大小，再加上 `vm_start` 字段。换言之，所得正是所需的页簇在映射中的虚拟地址。

<!-- src: P0498-05 -->
注意，对于匿名后备映射，页偏移是虚拟页偏移；对于文件后备映射，页偏移是页缓存对象中从零开始计数的偏移。

<!-- src: P0498-06 -->
这里的附加逻辑处理复合页在 32 位系统上发生回绕的情况；当然，如果页簇不在 VMA 范围内，就返回错误。

<!-- src: P0498-07; extractor misclassified ordinary text as heading -->
与 `folio_anon_vma()` 对应的是清单 7-41 所示的 `folio_mapping()`。

<!-- src: P0498-08; Listing 7-41 begins; exact source code -->
```text
787  /**
788   * folio_mapping - Find the mapping where this folio is stored.
789   * @folio: The folio.
790   *
```

<!-- page: 499 -->

<!-- src: P0499-01; Listing 7-41 continued; exact source code -->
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
```

<!-- src: P0499-02 -->
清单 7-41：`mm/util.c`：`folio_mapping()`

<!-- src: P0499-03 -->
该函数先检查与内核 slab 机制的一种竞争情况（详见 slab 一章），接着检查交换缓存（内核交换机制将在交换空间一章讨论，此处不在讨论范围内）；最后检查是否设置了任何 `PAGE_MAPPING_FLAGS`。如果设置了，映射无效，函数返回 `NULL`；否则返回指向相应 `struct address_space` 对象的指针。

<!-- src: P0499-04; source says 'not locked' despite assertion of locked state -->
接着，`rmap_walk_file()` 进行检查，以确保页簇未被锁定（页簇锁将在页缓存一章进一步讨论）；如果找不到 `address_space` 对象，就中止。

<!-- src: P0499-05 -->
随后，以与 `rmap_walk_anon()` 完全相同的方式确定待搜索的偏移，再进行尝试加锁／加锁的处理；只是这次针对的是 `i_mmap_rwsem` 锁，使用 `i_mmap_trylock_read()` 和 `i_mmap_lock_read()`。

<!-- src: P0499-06; extractor misclassified ordinary text as heading -->
我们使用清单 7-42 所示的 `vma_interval_tree_foreach()` 遍历映射。

<!-- src: P0499-07; Listing 7-42; exact source code -->
```text
2555 #define vma_interval_tree_foreach(vma, root, start, last)               \
2556          for (vma = vma_interval_tree_iter_first(root, start, last);     \
2557               vma; vma = vma_interval_tree_iter_next(vma, start, last))
```

<!-- src: P0499-08 -->
清单 7-42：`include/linux/mm.h`：`vma_interval_tree_foreach()`

<!-- page: 500 -->

<!-- src: P0500-01 -->
这个宏遍历 `i_mmap`，返回所有相关的 `struct vm_area_struct`（VMA）。对它们执行的操作与 `rmap_walk_anon()` 所执行的操作相对应。

<!-- src: P0500-02 -->
最后，如果并非通过 `rmap_walk_locked()` 调用，就通过 `i_mmap_unlock_read()` 释放 `i_mmap_rwsem` 读锁。

<!-- src: P0500-03 -->
这一机制有许多使用者，每一个都以复杂的方式运用其功能。为了简洁起见，我们不逐个细查，而只列出几个核心例子：

<!-- src: P0500-04 -->
- `folio_referenced()`：内存回收中极为关键的函数，用于确定引用指定页簇的映射数量。

<!-- src: P0500-05 -->
- `try_to_unmap()`：另一个极为关键的函数，也是本节开头讨论的动机案例。它尝试从映射指定页簇的全部 VMA 中解除该页簇的映射。根据传入的标志，它可以调用遍历函数的未加锁版本或已加锁版本。

<!-- src: P0500-06 -->
- `folio_mkclean()`：通过 `folio_clear_dirty_for_io()`，在回写过程中清除指定页簇的脏标志，并将映射标记为写保护。

<!-- src: P0500-07 -->
- `try_to_migrate()`：用于迁移过程的一部分（有关这一主题的完整讨论见迁移一章），将映射替换为交换缓存条目（交换缓存详见交换空间一章）。根据传入的标志，它可以调用遍历函数的未加锁版本或已加锁版本。

<!-- src: P0500-08 -->
- `folio_make_device_exclusive()`：用于将页簇标记为由特定设备独占；它由 `make_device_exclusive_range()` 调用，属于 `CONFIG_DEVICE_PRIVATE` 提供的功能。

<!-- src: P0500-09 -->
- `remove_migration_ptes()`：在迁移过程中移除迁移条目，并设置实际页映射。根据其 `locked` 参数，它可以调用遍历函数的未加锁版本或已加锁版本。

<!-- src: P0500-10 -->
### 7.0.16 遍历 VMA

<!-- src: P0500-11 -->
回想一下，反向映射可能引用实际上并不映射当前遍历页簇的 VMA：该页簇可能已经因写时复制进入子进程，而父进程的 `struct anon_vma` 仍然映射到子进程的 VMA。

<!-- src: P0500-12 -->
从反向映射取得 VMA 后，必须检查这一情况。此外，如果没有锁住 PTE，映射随时可能在我们脚下消失，我们根本无法确定它是否仍存在，因此这项检查绝对必要。

<!-- src: P0500-13 -->
因此，我们必须遍历页表，核实该页簇确实在特定地址由这个 VMA 映射，并在此过程中获取其 PTE 锁。这由 `page_vma_mapped_walk()` 完成，并通过 `struct page_vma_mapped_walk` 对象管理。我们先看清单 7-43 所示的这个对象。

<!-- page: 501 -->

<!-- src: P0501-01; Listing 7-43; exact source code -->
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
```

<!-- src: P0501-02 -->
清单 7-43：`include/linux/rmap.h`：`struct page_vma_mapped_walk`

<!-- src: P0501-03 -->
逐项查看各字段：

<!-- src: P0501-04 -->
- `pfn`（必需）：正在检查其映射的页簇的页框号（PFN）。它等于该页簇的物理地址除以基本页大小，可通过 `folio_pfn()` 取得。

<!-- src: P0501-05 -->
- `nr_pages`（必需）：从该 PFN 起需要遍历的基本页数量。通常等于 1，大页或 `pfn_mkclean_range()` 这种遍历一段页簇范围的操作除外。

<!-- src: P0501-06 -->
- `pgoff`（必需）：页簇的页偏移。对于非大页，它等于 `struct folio->index` 字段。

<!-- src: P0501-07 -->
- `vma`（必需）：其页表映射将被遍历的 `struct vm_area_struct`（VMA）。

<!-- src: P0501-08 -->
- `address`（必需）：要检查其是否存在于 VMA 内的虚拟地址。通常从反向映射遍历中调用此遍历函数时，该地址已经通过 `vma_address()` 确定。

<!-- src: P0501-09 -->
- `pmd`（输出）：指向与该映射相关的 PMD 条目的指针。

<!-- src: P0501-10 -->
- `pte`（输出）：指向与该映射相关的 PTE 条目的指针。

<!-- src: P0501-11 -->
- `ptl`（输出）：发现映射时将获取的页表锁。

<!-- src: P0501-12 -->
- `flags`（必需，可为零）：修改遍历行为的标志。如果没有特殊要求，可为零；若要避免可能造成竞争条件的检查，可设为 `PVMW_SYNC`；若寻找的是迁移条目而非 PTE，可设为 `PVMW_MIGRATION`（详见迁移一章）。

<!-- src: P0501-13 -->
这些参数通常由宏设置，具体是 `DEFINE_FOLIO_VMA_WALK` 及其 `struct page` 对应宏 `DEFINE_PAGE_VMA_WALK`。下面查看清单 7-44 所示的前者。

<!-- src: P0501-14; Listing 7-44 begins; exact source code -->
```text
338  #define DEFINE_FOLIO_VMA_WALK(name, _folio, _vma, _address, _flags)     \
339          struct page_vma_mapped_walk name = {                            \
```

<!-- page: 502 -->

<!-- src: P0502-01; Listing 7-44 continued; exact source code -->
```text
340                  .pfn = folio_pfn(_folio),                               \
341                  .nr_pages = folio_nr_pages(_folio),                     \
342                  .pgoff = folio_pgoff(_folio),                           \
343                  .vma = _vma,                                            \
344                  .address = _address,                                    \
345                  .flags = _flags,                                        \
346           }
```

<!-- src: P0502-02 -->
清单 7-44：`include/linux/rmap.h`：`DEFINE_FOLIO_VMA_WALK`

<!-- src: P0502-03; extractor misclassified ordinary text as heading -->
该宏通过 `folio_pfn()` 确定 PFN，通过 `folio_nr_pages()` 确定页数，通过 `folio_pgoff()` 确定页偏移。

<!-- src: P0502-04 -->
`page_vma_mapped_walk()` 函数本身接受单个 `struct page_vma_mapped_walk` 对象作为参数。若找到了有效映射，就返回 `true`，并设置 `pmd`、`pte` 和 `ptl`；若已无映射，则返回 `false`，同时释放 `ptl` 锁。

<!-- src: P0502-05 -->
因此，通常在 `while` 循环中调用该函数，以处理大页情形。如果需要提前退出这一过程，可以调用 `page_vma_mapped_walk_done()`；它会释放页表锁，从而中止该过程，见清单 7-45。

<!-- src: P0502-06; Listing 7-45; exact source code; PDF text layer breaks signature and comment -->
```text
348  static inline void page_vma_mapped_walk_done(struct page_vma_mapped_walk *pvmw
)
349  {
350          /* HugeTLB pte is set to the relevant page table entry without
pte_mapped. */
351          if (pvmw->pte && !is_vm_hugetlb_page(pvmw->vma))
352                  pte_unmap(pvmw->pte);
353          if (pvmw->ptl)
354                  spin_unlock(pvmw->ptl);
355  }
```

<!-- src: P0502-07 -->
清单 7-45：`include/linux/rmap.h`：`page_vma_mapped_walk_done()`

<!-- src: P0502-08; extractor misclassified ordinary text as heading -->
对于任何称得上现代的系统，`pte_unmap()` 都是空操作，因此这里实际上只释放 PTE 页表锁 `ptl`。

<!-- src: P0502-09; extractor misclassified ordinary text as heading -->
下面查看清单 7-46 所示的 `page_vma_mapped_walk()`，略去不在讨论范围内的大页和 `devmap` 逻辑。

<!-- src: P0502-10; Listing 7-46 begins; exact source code; PDF text layer wraps comments -->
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

<!-- src: P0503-01; Listing 7-46 continued; exact source code -->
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

<!-- src: P0504-01; Listing 7-46 continued; exact source code -->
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

<!-- src: P0505-01; Listing 7-46 continued; exact source code -->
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
```

<!-- src: P0505-02 -->
清单 7-46：`mm/page_vma_mapped.c`：`page_vma_mapped_walk()`

<!-- src: P0505-03 -->
该函数使用辅助函数 `not_found()` 和 `step_forward()` 调整 `struct page_vma_mapped_walk` 对象的状态。前者仅调用 `page_vma_mapped_walk_done()` 并返回 `false`，从而中止操作。下面查看清单 7-47 所示的后者。

<!-- src: P0505-04; Listing 7-47; exact source code; PDF text layer wraps signature -->
```text
120  static void step_forward(struct page_vma_mapped_walk *pvmw, unsigned long size
)
121  {
122          pvmw->address = (pvmw->address + size) & ~(size - 1);
123          if (!pvmw->address)
124                  pvmw->address = ULONG_MAX;
125  }
```

<!-- src: P0505-05 -->
清单 7-47：`mm/page_vma_mapped.c`：`step_forward()`

<!-- src: P0505-06 -->
该函数将 `address` 字段按指定大小向前推进，同时清除其低位。如果数值发生回绕，就将其设为 `ULONG_MAX`，即把地址置于可能的最大值，使操作在下一次迭代时中止。

<!-- src: P0505-07 -->
辅助函数 `vma_address_end()` 在此至关重要：它确定页簇所覆盖地址范围之后的第一个地址，即不包含在范围内的上界。下面查看清单 7-48。

<!-- src: P0505-08; Listing 7-48 begins; exact source code -->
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

<!-- src: P0506-01; Listing 7-48 continued; exact source code -->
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
```

<!-- src: P0506-02 -->
清单 7-48：`mm/internal.h`：`vma_address_end()`

<!-- src: P0506-03 -->
对于单页页簇（即非大页），它只返回 `address` 字段加上基本页大小的结果。否则，它将返回值限制在 `struct vm_area_struct`（VMA）的末尾地址以内。

<!-- src: P0506-04 -->
PTE 通过 `map_pte()` 映射。略去不在讨论范围内的交换和迁移情形后，该函数相当简单，如清单 7-49 所示。

<!-- src: P0506-05; Listing 7-49; exact source code -->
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
```

<!-- src: P0506-06 -->
清单 7-49：`mm/page_vma_mapped.c`：`map_pte()`

<!-- src: P0506-07 -->
通过 `pte_offset_map()`，从先前取得的 PMD 条目得到 PTE 条目；再通过 `pte_lockptr()` 取得 PTE 锁，将其放入 `ptl` 字段并加锁。

<!-- src: P0506-08 -->
返回候选 PTE 前，会调用 `check_pte()`。略去本节讨论范围外的迁移和交换情形后，该函数相对简单，如清单 7-50 所示。

<!-- src: P0506-09; Listing 7-50 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0507-01; Listing 7-50 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0507-02 -->
清单 7-50：`mm/page_vma_mapped.c`：`check_pte()`

<!-- src: P0507-03 -->
该函数通过 `pte_present()` 检查 PTE 条目的存在位是否已设置，通过 `pte_pfn()` 取得 PTE 条目指定的 PFN，并检查该 PFN 是否处于指定的 `nr_pages` 范围内。

<!-- src: P0507-04; extractor misclassified ordinary text as heading -->
现在已看过这些辅助函数，可以回到 `page_vma_mapped_walk()` 的逻辑：

<!-- src: P0507-05 -->
1. 通过 `pgd_offset()` 确定目标地址的 PGD 条目，再通过 `pgd_present()` 确认其存在位已设置；否则，向前推进到下一个 PGD 条目。

<!-- src: P0507-06 -->
2. 通过 `p4d_offset()` 确定目标地址的 P4D 条目，再通过 `p4d_present()` 确认其存在位已设置；否则，向前推进到下一个 P4D 条目。

<!-- src: P0507-07 -->
3. 通过 `pud_offset()` 确定目标地址的 PUD 条目，再通过 `pud_present()` 确认其存在位已设置；否则，向前推进到下一个 PUD 条目。

<!-- page: 508 -->

<!-- src: P0508-01 -->
4. 通过 `pmd_offset()` 确定目标地址的 PMD 条目，并将它放入 `pvmw` 对象的 `pmd` 字段。然后通过 `pmd_present()` 检查其存在位是否已设置；否则，向前推进到下一个 PMD 条目。

<!-- src: P0508-02 -->
5. 如果此前各级条目均存在，就尝试如上所述通过 `map_pte()` 映射该 PMD 条目引用的 PTE；如果无法映射，就转入 `next_pte` 逻辑。

<!-- src: P0508-03 -->
6. 如果映射成功，再如上所述调用 `check_pte()`。若检查通过，就返回 `true`，表示已找到有效 PTE。注意，此时 PTE 锁仍被持有，因此调用方可以操作该映射，而不必担心它消失。

<!-- src: P0508-04 -->
7. 如果映射或检查失败，就进入 `next_pte` 逻辑。它尝试在页簇范围内找出第一个非空 PTE，然后对其执行同样的检查，并在整个范围内重复这一过程。只有大页需要这样做；普通映射仅覆盖一页，会调用 `not_found()` 并迅速退出。

<!-- src: P0508-05 -->
### 7.0.17 小结

<!-- src: P0508-06 -->
反向映射功能在页簇与上层 VMA 之间提供了关键联系。没有它，内核的核心功能就无法实现。

<!-- src: P0508-07 -->
匿名映射和文件后备映射两个版本的反向映射所具有的对等性至关重要；内核因而能够查找映射，而无须顾及特定页簇的后备来源。

<!-- src: P0508-08 -->
这一主题复杂而令人困惑，但将它拆解为维护映射的动机，以及机制中更为繁复的细节——VMA 的变化和派生——之后，就能看出这些复杂性发挥着重要作用。

<!-- src: P0508-09 -->
必须强调，反向映射找到的是可能映射目标页簇的 VMA；仍须通过 `page_vma_mapped_walk()` 检查“正向”映射。

<!-- src: P0508-10 -->
## 7.1 释放用户态内存与 TLB

<!-- src: P0508-11; original calls TLB Transaction Lookaside Buffer -->
由于现代内存管理硬件，释放映射到用户态的页比表面上更加复杂。具体而言，原文称为 Transaction Lookaside Buffer（TLB）的硬件在每个 CPU 核心上维护虚拟地址与物理地址之间的缓存。

<!-- src: P0508-12 -->
我们在虚拟内存一章简要谈过这一主题。如今我们对用户态内存在内核中的工作方式已有良好基础，接下来便看看实际如何与这种硬件交互。

<!-- src: P0508-13a; paragraph continues on next physical page -->
内核内存本质上需要的维护工作少得多：内核映射只有一份；由 slab 分配器或页分配器分配的内存经直接映射来映射，因而只需要很少的

<!-- page: 509 -->

<!-- src: P0508-13b; continuation of paragraph -->
TLB 维护*；像 `vmalloc` 那样实际执行映射和解除映射的情况又足够少见，因此也不需要多少特殊处理。

<!-- src: P0509-01 -->
相比之下，用户态极为复杂：存在多个地址空间，每一个都可能同时在多个 CPU 上运行，并且在释放内存之际正积极使用各核心的 TLB 缓存。

<!-- src: P0509-02 -->
因此，必须特别小心地与 TLB 交互；只有在共享同一地址空间的所有核心上的 TLB 都确定失效后，才能释放用户态页。

<!-- src: P0509-03 -->
收集待执行 TLB 操作的过程称为 MMU-gather，在通用汇编头文件 `include/asm-generic/tlb.h` 中有详细说明。

<!-- src: P0509-04 -->
操作按如下顺序执行：

<!-- src: P0509-05 -->
1. 移除页表映射（但 TLB 条目可能仍留在多个 CPU 缓存中）。

<!-- src: P0509-06 -->
2. 使 TLB 缓存失效（此时应已无对象访问这些页）。

<!-- src: P0509-07 -->
3. （如果要释放内存）最后释放底层页。

<!-- src: P0509-08 -->
### 7.1.1 解除内存映射区域的映射

<!-- src: P0509-09 -->
内存映射的整体说明见第 5 章。

<!-- src: P0509-10 -->
考察 TLB 功能如何运作时，研究一个动机案例很有帮助。MMU-gather 功能的一个主要使用者是解除通过 `mmap()` 映射的内存范围的代码。这个操作最终由清单 7-51 所示的 `unmap_region()` 完成。

<!-- src: P0509-11; Listing 7-51 begins; exact source code -->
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

<!-- src: P0509-12; source footnote -->
\* 直接映射中的映射在大多数情况下总是映射到相同的物理内存（但也有少数会更新直接映射的情况，例如内存热插拔）。

<!-- page: 510 -->

<!-- src: P0510-01; Listing 7-51 continued; exact source code; PDF text layer wraps argument -->
```text
2622          unmap_vmas(&tlb, vma, start, end);
2623          free_pgtables(&tlb, vma, prev ? prev->vm_end : FIRST_USER_ADDRESS,
2624                                   next ? next->vm_start : USER_PGTABLES_CEILING
);
2625          tlb_finish_mmu(&tlb);
2626 }
```

<!-- src: P0510-02 -->
清单 7-51：`mm/mmap.c`：`unmap_region()`

<!-- src: P0510-03 -->
首先调用 `tlb_gather_mmu()`，初始化一个贯穿整个操作使用的 `struct mmu_gather` 对象。执行缓存失效的主要工作由 `unmap_vmas()` 处理；在通过 `tlb_finish_mmu()` 执行 TLB 操作（使缓存失效并释放内存）之前，先由 `free_pgtables()` 释放页表。

<!-- src: P0510-04 -->
需要注意，在调用此函数之前，`vma` 要么没有连接到进程地址空间中它后面的任何 VMA，要么已经与这些后续 VMA 断开连接。

<!-- src: P0510-05; extractor misclassified ordinary text as heading -->
这一点很重要，因为随后我们会依靠它遍历受影响的 VMA（见 7.1.5 节）。

<!-- src: P0510-06 -->
### 7.1.2 初始化 MMU-gather

<!-- src: P0510-07; extractor misclassified ordinary text as heading -->
`struct mmu_gather` 数据结构在整个 TLB 操作期间维护状态：

<!-- src: P0510-08; Listing 7-52 begins; exact source code -->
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

<!-- src: P0511-01; Listing 7-52 continued; exact source code -->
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
```

<!-- src: P0511-02 -->
清单 7-52：`include/asm-generic/tlb.h`：`struct mmu_gather`

<!-- src: P0511-03 -->
`mm` 保存指向 `struct mm_struct` 的指针，该结构描述其 TLB 状态正在被修改的进程地址空间；`start` 和 `end` 保存所操作范围的起点和不包含在范围内的终点。

<!-- src: P0511-04 -->
MMU 操作被分成多个批次，这些批次由稍后会考察的 `struct mmu_gather_batch` 类型描述。批次总数由 `batch_count` 字段记录，当前批次的指针保存在 `active` 中。

<!-- src: P0511-05 -->
`local` 和 `__pages` 字段彼此重叠，因为 `struct mmu_gather_batch` 对象的最后一个字段是可变数组；它们组成初始批次（后续批次另行分配）。

<!-- page: 512 -->

<!-- src: P0512-01 -->
最后，还有一些文档说明明确的标志、`batch` 字段引用的用于释放页表的 `struct mmu_table_batch` 对象，以及存于 `page_size` 字段中用于容纳大页的页表大小。

<!-- src: P0512-02 -->
是否对操作进行批处理由 `CONFIG_MMU_GATHER_NO_GATHER` 决定，是否存储可变页大小由 `CONFIG_MMU_GATHER_PAGE_SIZE` 决定，是否批量处理页表 TLB 操作则由 `CONFIG_MMU_GATHER_TABLE_FREE` 决定。现代体系结构通常会指定所有这些选项，x86-64 肯定如此，因此下文假定它们均已设置。

<!-- src: P0512-03 -->
下面查看清单 7-53 所示的 `struct mmu_gather_batch`。

<!-- src: P0512-04; Listing 7-53; exact source code -->
```text
241  struct mmu_gather_batch {
242          struct mmu_gather_batch *next;
243          unsigned int            nr;
244          unsigned int            max;
245          struct page             *pages[];
246  };
```

<!-- src: P0512-05 -->
清单 7-53：`include/asm-generic/tlb.h`：`struct mmu_gather_batch`

<!-- src: P0512-06 -->
一个批次包含 `pages`，即一组正在使 TLB 缓存失效的 `struct page` 对象；它是紧接其他字段之后放置的可变长度数组。当前有 `nr` 个页，最多为 `max` 个；如有下一批次，则由 `next` 指向它。

<!-- src: P0512-07 -->
对于这个对象最初的 `local` 副本（通常位于栈上），`max` 设为 `MMU_GATHER_BUNDLE`（硬编码为 8）。此后，每个新批次都会分配一个基本页，并相应调整这些字段。

<!-- src: P0512-08 -->
我们在清单 7-54 中查看 `tlb_gather_mmu()`。

<!-- src: P0512-09; Listing 7-54; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0512-10 -->
清单 7-54：`mm/mmu_gather.c`：`tlb_gather_mmu()`

<!-- src: P0512-11 -->
还应注意，另有一个对此进程的整个地址空间执行同一操作的函数 `tlb_gather_mmu_fullmm()`，见清单 7-55。

<!-- page: 513 -->

<!-- src: P0513-01; Listing 7-55; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0513-02 -->
清单 7-55：`mm/mmu_gather.c`：`tlb_gather_mmu_fullmm`

<!-- src: P0513-03 -->
这两个函数仅在传给承担主要工作的 `__tlb_gather_mmu()` 的布尔参数 `fullmm` 上有所区别，见清单 7-56。

<!-- src: P0513-04; Listing 7-56; exact source code -->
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
```

<!-- src: P0513-05 -->
清单 7-56：`mm/mmu_gather.c`：`__tlb_gather_mmu()`

<!-- page: 514 -->

<!-- src: P0514-01 -->
该函数初始化 `struct mmu_gather` 对象中的全部字段，并先将 `active` 指向栈上的 `local` 对象，再对它进行初始化。

<!-- src: P0514-02 -->
`tlb_table_init()` 只将 `batch` 设为 `NULL`；`__tlb_reset_range()` 则把标志以及 `start`、`end` 值重置为预设初值，如清单 7-57 所示。

<!-- src: P0514-03; Listing 7-57; exact source code -->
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
```

<!-- src: P0514-04 -->
清单 7-57：`include/asm-generic/tlb.h`：`__tlb_reset_range()`

<!-- src: P0514-05 -->
最后，调用 `inc_tlb_flush_pending()`，递增 `struct mm_struct->tlb_flush_pending` 原子计数器，表示有一次 TLB 冲刷待执行*。冲刷完成后，通过 `dec_tlb_flush_pending()` 递减该值；`mm_tlb_flush_pending()` 会检查此值，嵌套情形则由 `mm_tlb_flush_nested()` 检查。

<!-- src: P0514-06 -->
### 7.1.3 解除 VMA 映射

<!-- src: P0514-07; extractor misclassified ordinary text as heading -->
建立好 `struct mmu_gather` 对象、使其准备承载 TLB 操作后，我们通过 `unmap_vmas()` 执行这些操作：

<!-- src: P0514-08; Listing begins; exact source code -->
```text
1698 /**
1699   * unmap_vmas - unmap a range of memory covered by a list of vma's
1700   * @tlb: address of the caller's struct mmu_gather
1701   * @vma: the starting vma
1702   * @start_addr: virtual address at which to start unmapping
```

<!-- src: P0514-09; source footnote -->
\* 此值的主要用途之一是在 x86-64 专有的 `pte_accessible()` 中，判断 `ptep_clear_flush()` 所用的未映射条目是否可访问。它是为避免并发 NUMA 平衡引发的数据竞争而引入的，见提交 `20841405940e7`：`mm: fix TLB flush race between migration, and change_protection_range`。

<!-- page: 515 -->

<!-- src: P0515-01; Listing 7-58 continued; exact source code -->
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
```

<!-- src: P0515-02 -->
清单 7-58：`mm/memory.c`：`unmap_vmas()`

<!-- src: P0515-03 -->
MMU 通知器逻辑不在讨论范围内。简而言之，它提供一种机制，让相关各方得知关键的内存管理事件，例如供虚拟化功能管理客户机内存。

<!-- src: P0515-04 -->
除此之外，我们建立一个 `struct zap_details` 状态，用于清除地址范围中的映射。清除地址范围内的页会移除其页表条目，递减底层的 `struct folio->_mapcount`，并执行相关清理。

<!-- src: P0515-05 -->
`ZAP_FLAG_DROP_MARKER` 标志专属于 `userfaultfd`，因此超出本书范围。这里还将 `even_cows` 选项设为 `true`，因为本例执行的是无条件解除映射。

<!-- src: P0515-06 -->
注意，输入参数 `vma` 只是该范围中的第一个 VMA。我们遍历范围内的 VMA，把每一个传给清单 7-59 所示的 `unmap_single_vma()`，此处略去大页和 `uprobe` 的处理，因为它们不在讨论范围内。

<!-- page: 516 -->

<!-- src: P0516-01; Listing 7-59; exact source code -->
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
```

<!-- src: P0516-02 -->
清单 7-59：`mm/memory.c`：`unmap_single_vma()`

<!-- src: P0516-03 -->
针对 PFN 映射的 `untrack_pfn()` 处理取决于体系结构，不在本书讨论范围内。除此之外，将 `start` 和 `end` 限定在当前 VMA 内后，每个 VMA 的解除映射操作转交给 `unmap_page_range()`；它清除指定 VMA 中这一页范围的映射。

<!-- src: P0516-04 -->
### 7.1.4 清除内存范围的映射

<!-- src: P0516-05; extractor incorrectly included intro in code fence -->
下面查看 `unmap_page_range()`：

<!-- src: P0516-06; Listing 7-60 begins; exact source code -->
```text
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

<!-- src: P0517-01; Listing 7-60 continued; exact source code -->
```text
1644                  if (pgd_none_or_clear_bad(pgd))
1645                          continue;
1646                  next = zap_p4d_range(tlb, vma, pgd, addr, next, details);
1647          } while (pgd++, addr = next, addr != end);
1648          tlb_end_vma(tlb, vma);
1649 }
```

<!-- src: P0517-02 -->
清单 7-60：`mm/memory.c`：`unmap_page_range()`

<!-- src: P0517-03 -->
它遵循典型的页表遍历模式：先通过 `pgd_offset()` 取得映射 `addr` 的 PGD 条目指针，再通过 `pgd_addr_end()` 找到下一个 PGD 条目。

<!-- src: P0517-04 -->
稍有不同的是，它使用 `pgd_none_or_clear_bad()`：这个函数通过 `pgd_none()` 检查 PGD 条目是否为空，通过 `pgd_bad()` 检查它是否不符合预期，并在此处清除该条目。清除条目时这样做是合理的：既然条目已损坏，而且我们打算清除它所代表范围的至少一部分，那么修复它的最佳办法，就是至少在已知目标状态的那部分范围内使其保持一致。

<!-- src: P0517-05 -->
页表层级中的下一层由 `zap_p4d_range()` 处理，我们很快会回到它。

<!-- src: P0517-06 -->
就 MMU-gather 逻辑而言，此处可以看到两个关键函数的实际使用：`tlb_start_vma()` 和 `tlb_end_vma()`。

<!-- src: P0517-07 -->
它们分别表示 TLB 冲刷操作即将开始和即将结束。先看清单 7-61 所示的 `tlb_start_vma()`。

<!-- src: P0517-08; Listing 7-61; exact source code; PDF text layer wraps signature -->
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
```

<!-- src: P0517-09 -->
清单 7-61：`include/asm-generic/tlb.h`：`tlb_start_vma()`

<!-- src: P0517-10 -->
如果设置了 `fullmm` 标志，那么该操作无论如何都会覆盖整个进程地址空间，无须逐个考虑 VMA，因此函数直接返回。当然，在 `unmap_region()` 操作的上下文中，这个标志不会设置。

<!-- page: 518 -->

<!-- src: P0518-01 -->
`flush_cache_range()` 用于确保 VMA 范围的 TLB 缓存在那些需要手工执行缓存维护的体系结构上保持一致；本书聚焦的 x86-64 体系结构不需要这样做。

<!-- src: P0518-02 -->
无论如何，都会调用 `tlb_update_vma_flags()`，根据 VMA 的状态更新 `struct mmu_gather` 对象中的状态，如清单 7-62 所示。

<!-- src: P0518-03; Listing 7-62; exact source code -->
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
```

<!-- src: P0518-04 -->
清单 7-62：`include/asm-generic/tlb.h`：`tlb_update_vma_flags()`

<!-- src: P0518-05 -->
为使分析顺序与内核中的实际执行顺序一致，我们将在清除映射的操作调用 `tlb_end_vma()` 时再回到这个函数。

<!-- src: P0518-06; extractor misclassified ordinary text as heading -->
回到清单 7-63 所示的页表遍历。

<!-- src: P0518-07; Listing 7-63 begins; exact source code -->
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

<!-- src: P0519-01; Listing 7-63 continued; exact source code -->
```text
1627
1628          return addr;
1629 }
```

<!-- src: P0519-02 -->
清单 7-63：`mm/memory.c`：`zap_p4d_range()`

<!-- src: P0519-03 -->
该函数与 `unmap_page_range()`（见清单 7-60）相对应，只是改用 P4D 层的对应函数：`p4d_offset()`、`p4d_addr_end()` 和 `p4d_none_or_clear_bad()`。

<!-- src: P0519-04; extractor misclassified ordinary text as heading -->
下面查看清单 7-64 所示的 PUD 层对应函数，略去不在讨论范围内的大页和设备映射处理。

<!-- src: P0519-05; Listing 7-64; exact source code -->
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
```

<!-- src: P0519-06 -->
清单 7-64：`mm/memory.c`：`zap_pud_range()`

<!-- src: P0519-07 -->
它与上面两层的处理方式相似，只是使用 PUD 层对应的 `pud_offset()`、`pud_addr_end()` 和 `pud_none_or_clear_bad()`。

<!-- src: P0519-08 -->
下面查看清单 7-65 所示的 PMD 层对应函数，略去讨论范围外的交换、大页和设备映射处理。

<!-- src: P0519-09; Listing 7-65 begins; exact source code -->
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

<!-- src: P0520-01; Listing 7-65 continued; exact source code -->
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
```

<!-- src: P0520-02 -->
清单 7-65：`mm/memory.c`：`zap_pmd_range()`

<!-- src: P0520-03 -->
该函数保留了前述逻辑的大部分内容，不同之处在于 `pmd_none_or_trans_huge_or_clear_bad()` 包含大页逻辑，而这不在本节范围内。其余的 `pmd_offset()` 和 `pmd_addr_end()` 则遵循已有的模式。

<!-- src: P0520-04 -->
最后来到真正执行操作的关键函数 `zap_pte_range()`。略去不在讨论范围内的交换、迁移、`userfaultfd` 和硬件中毒逻辑后，它如清单 7-66 所示。

<!-- src: P0520-05; Listing 7-66 begins; exact source code -->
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

<!-- src: P0521-01 -->
清单 7-66：`mm/memory.c`：`zap_pte_range()` 前半部分

<!-- src: P0521-02; extractor misclassified ordinary text as heading -->
首先通过 `tlb_change_page_size()` 将页大小设为 `PAGE_SIZE`；这一点只与大页处理有关。

<!-- src: P0521-03 -->
通过 `init_rss_vec()` 将 `rss` 数组清零；同时获取 PTE 锁并通过 `pte_offset_map_lock()` 把起始地址 `addr` 对应的 PTE 条目赋给 `start_pte`，然后也将其赋给 `pte`。

<!-- src: P0521-04 -->
最后调用两个值得关注的函数：`arch_enter_lazy_mmu_mode()` 仅与 x86 半虚拟化及 PowerPC、SPARC 体系结构有关，因此不在本书讨论范围内；`flush_tlb_batched_pending()` 则如清单 7-67 所示。

<!-- src: P0521-05; Listing 7-67 begins; exact source code; PDF text layer wraps comment and expression -->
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

<!-- src: P0522-01 -->
清单 7-67：`mm/rmap.c`：`flush_tlb_batched_pending()`

<!-- src: P0522-02 -->
顾名思义，该函数冲刷任何待处理的批量 TLB 操作。这些操作通过 `struct mm_struct->tlb_flush_batched` 字段跟踪。

<!-- src: P0522-03 -->
此字段用于跟踪内存回收期间通过 `try_to_unmap()` 的反向映射所产生的待处理和已冲刷的 TLB 操作。我们将在内存回收一章详细探讨。实际冲刷由 `flush_tlb_mm()` 执行，它冲刷整个进程地址空间的 TLB。该函数最终将操作交给体系结构专有的 `flush_tlb_mm_range()`，稍后会讨论它。

<!-- src: P0522-04; original has Listing ?? placeholder -->
回到 `zap_pte_range()`，我们进入其主循环。略去不在讨论范围内的 `userfaultfd`、交换、迁移和硬件中毒逻辑后，见清单 ??。

<!-- src: P0522-05; Listing 7-68 begins; exact source code -->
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

<!-- src: P0523-01; Listing 7-68 continued; exact source code -->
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
```

<!-- src: P0523-02 -->
清单 7-68：`mm/memory.c`：`zap_pte_range()` 主循环

<!-- src: P0523-03 -->
这里的顶层逻辑通过 `pte_none()` 检查 PTE 条目是否为空，并通过 `pte_present()` 检查它是否存在；若出现上述任一种情况，就无须采取行动。此外，解除映射可能耗时很长，因此这里还调用 `need_resched()` 判断是否适合重新调度；若适合，就跳出循环。

<!-- src: P0523-04 -->
通过 `vm_normal_page()` 取得与映射相关的页（该函数及其返回 `NULL` 的特殊映射情形详见 6.12 节）。

<!-- src: P0523-05; extractor misclassified ordinary text as heading -->
接下来调用 `should_zap_page()`，判断是否能清除这个 `struct page` 对象的映射，见清单 7-69。

<!-- src: P0523-06; Listing 7-69; exact source code; PDF text layer wraps signature -->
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
```

<!-- src: P0523-07 -->
清单 7-69：`mm/memory.c`：`should_zap_page()`

<!-- src: P0523-08 -->
该函数主要判断目标是否为写时复制页（即匿名页）。除非设置了 `struct zap_details->even_cows` 标志（由 `should_zap_cows()` 检查；注意，如果未提供 `details`，默认也会清除），否则不清除这类页的映射。

<!-- src: P0523-09a; paragraph continues on next page -->
下一步颇为微妙：`ptep_get_and_clear_full()` 再次取得 PTE 并清除该条目。这很重要，因为在执行 TLB 操作之前，必须确保页表条目不再指向我们正在清除其条目的页，

<!-- page: 524 -->

<!-- src: P0523-09b; continuation of paragraph -->
否则 TLB 可能立即重新装入那个陈旧条目。

<!-- src: P0524-01; extractor misclassified ordinary text as heading -->
通过清单 7-70 所示的 `tlb_remove_tlb_entry()` 标记 TLB 条目已移除。

<!-- src: P0524-02; Listing 7-70; exact source code -->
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
```

<!-- src: P0524-03 -->
清单 7-70：`include/asm-generic/tlb.h`：`tlb_remove_tlb_entry()`

<!-- src: P0524-04 -->
`__tlb_remove_tlb_entry()` 供需要手工维护 TLB 缓存的体系结构使用，用来表示有一个条目待移除；但在 x86-64 上，它是空操作。

<!-- src: P0524-05; extractor misclassified ordinary text as heading -->
下面查看清单 7-71 所示的 `tlb_flush_pte_range()`。

<!-- src: P0524-06; Listing 7-71; exact source code; PDF text layer wraps signature -->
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
```

<!-- src: P0524-07 -->
清单 7-71：`include/asm-generic/tlb.h`：`tlb_flush_pte_range()`

<!-- src: P0524-08 -->
它标记 PTE 已被清除，并通过清单 7-72 所示的 `__tlb_adjust_range()` 更新 `struct mmu_gather` 的范围参数。

<!-- src: P0524-09; Listing 7-72 begins; exact source code -->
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

<!-- src: P0525-01 -->
清单 7-72：`include/asm-generic/tlb.h`：`__tlb_adjust_range()`

<!-- src: P0525-02 -->
遍历每个 PTE 条目时，我们会调整 `start` 和 `end` 值，使遍历结束时它们恰好构成覆盖所有待移除映射的范围（其中可能还包含一些空隙）。

<!-- src: P0525-03 -->
此时要检查是否正在处理特殊映射，也就是不存在 `struct page` 的映射（更多说明仍见 6.12 节）。如果是，就无须再操作；否则，继续处理页对象：

<!-- src: P0525-04a; source list item spans extraction paragraph break -->
- 如果页不是匿名页（即不满足 `PageAnon()`）：须特别注意，借助 `set_page_dirty()`，最终调用 `folio_mark_dirty()`，确保底层页簇被正确标为脏页，使脏页必定得到正确回写（详见页缓存一章）。还要设置 `force_flush` 标志，使 TLB 在 PTE 锁仍被持有时立即冲刷，而不是批量延后。否则，并发回写可能尝试冲刷 TLB，看到空的 PTE 条目，因而在开始回写之前没有正确等待陈旧 TLB 条目失效。

<!-- src: P0525-04b; continuation of same list item -->
  同样，如果 `pte_young()` 检查的 `_PAGE_ACCESSED` 页表标志表明该页最近被访问过，而且 VMA 没有设置 `VM_SEQ_READ` 标志，说明该页可能很快再次被访问（虽然并非通过当前映射），就通过 `mark_page_accessed()` 更新底层页簇；该函数最终调用 `folio_mark_accessed()`。

<!-- src: P0525-05 -->
之后，更新记录各类页统计数据的 `rss` 字段，通过 `mm_counter()` 确定要递减哪项统计值。

<!-- src: P0525-06 -->
通过 `page_remove_rmap()` 将页标记为从反向映射中移除。这对于拆除虚拟映射以及正在解除映射的 PTE 与底层页之间的联系十分重要。略去不在讨论范围内的 cgroup 和大页逻辑后，见清单 7-73。

<!-- src: P0525-07; Listing 7-73 begins; exact source code -->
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

<!-- src: P0526-01; Listing 7-73 continued; exact source code -->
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
```

<!-- src: P0526-02 -->
清单 7-73：`mm/rmap.c`：`page_remove_rmap()`

<!-- src: P0526-03 -->
必须注意，实际上此时并未清除 `mapped` 字段。还要注意，反向映射本身并不提供连接 VMA 与页的数据结构（这一关系必须通过遍历页表来确定）；相反，页簇通过各自的 `mapping` 字段连接到页缓存条目或 `struct anon_vma` 对象。

<!-- src: P0526-04 -->
这里的关键操作是递减 `struct folio->_mapcount` 字段。尤其要注意，该字段初次分配时初始化为 -1，因此 0 表示由一个映射映射，1 表示由两个映射映射，依此类推。这里调用 `atomic_add_negative()` 减去 1，并在结果为负数时返回 `true`；否则说明该页仍由其他对象映射。

<!-- src: P0526-05 -->
如果不再由其他对象映射，就更新统计数据；如果先前通过 `mlock()` 锁住了该页，还会通过 `munlock_vma_page()` 为其解锁。

<!-- src: P0526-06 -->
如果实际上并非匿名页，则改为调用清单 7-74 所示的 `page_remove_file_rmap()`；此处略去讨论范围外的大页逻辑。

<!-- src: P0526-07; Listing 7-74 begins; exact source code -->
```text
1342 static void page_remove_file_rmap(struct page *page, bool compound)
1343 {
```

<!-- page: 527 -->

<!-- src: P0527-01; Listing 7-74 continued; exact source code -->
```text
1344          int i, nr = 0;
...
1372                  if (atomic_add_negative(-1, &page->_mapcount))
1373                            nr++;
...
1376          if (nr)
1377                  __mod_lruvec_page_state(page, NR_FILE_MAPPED, -nr);
1378 }
```

<!-- src: P0527-02 -->
清单 7-74：`mm/rmap.c`：`page_remove_file_rmap()`

<!-- src: P0527-03 -->
它实际上执行相同的操作。回到 `zap_pte_range()`（清单 7-68），检查映射计数有效后（注意，`page_mapcount()` 返回 `_mapcount` 字段加 1 的值），调用 `__tlb_remove_page()` 实施页移除。如果失败，就强制执行完整冲刷并中止循环。

<!-- src: P0527-04; extractor misclassified ordinary text as code -->
`__tlb_remove_page()` 又调用 `__tlb_remove_page_size()`，并以 `PAGE_SIZE` 作为 `page_size` 参数。

<!-- src: P0527-05; extractor misclassified ordinary text as heading -->
该函数将页加入活动的 `struct mmu_gather_batch` 批次对象，如清单 7-75 所示。

<!-- src: P0527-06; Listing 7-75; exact source code -->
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
```

<!-- src: P0527-07 -->
清单 7-75：`mm/mmu_gather.c`：`__tlb_remove_page_size()`

<!-- page: 528 -->

<!-- src: P0528-01 -->
我们只是将页加入活动批次的 `pages` 数组，然后检查该批次是否已满。如果已满，就调用 `tlb_next_batch()` 尝试取得下一批次，并据其返回值判断是否成功。

<!-- src: P0528-02; extractor misclassified ordinary text as heading -->
下面查看清单 7-76 所示的 `tlb_next_batch()`。

<!-- src: P0528-03; Listing 7-76; exact source code -->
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
```

<!-- src: P0528-04 -->
清单 7-76：`mm/mmu_gather.c`：`tlb_next_batch()`

<!-- src: P0528-05 -->
该函数先检查当前批次是否已有下一批次对象可用，有则启用它；还检查 `struct mmu_gather` 对象的 `batch_count` 是否超过 `MAX_GATHER_BATCH_COUNT`。后者表示可容纳 10,000 个页的批次数量（x86-64 上为 19）。

<!-- src: P0528-06 -->
每个批次能容纳的最大页数由一个用于存储批次及页指针数组的页中剩余的空间决定，即 `MAX_GATHER_BATCH`；在 x86-64 上，这个值为 509。

<!-- src: P0528-07 -->
最后一次回到 `zap_pte_range()`（清单 7-68），其操作在清单 7-77 所示的代码中完成收尾。

<!-- src: P0528-08; Listing 7-77 begins; exact source code -->
```text
1510          add_mm_rss_vec(mm, rss);
1511          arch_leave_lazy_mmu_mode();
1512
1513          /* Do the actual TLB flush before dropping ptl */
```

<!-- page: 529 -->

<!-- src: P0529-01; Listing 7-77 continued; exact source code -->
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
```

<!-- src: P0529-02 -->
清单 7-77：`mm/memory.c`：`zap_pte_range()` 收尾部分

<!-- src: P0529-03 -->
首先通过 `add_mm_rss_vec()` 记录 RSS 统计变化，并通过 `arch_leave_lazy_mmu_mode()` 退出体系结构专有的惰性 MMU 模式（仅与 SPARC 相关）。

<!-- src: P0529-04 -->
如果必须强制冲刷，就在通过 `pte_unmap_unlock()` 释放 PTE 锁之前调用 `tlb_flush_mmu_tlbonly()`（我们会在下面的 7.1.6 节回到这个函数），以免与回写发生竞争（如前所述）。注意，它只冲刷范围，不释放底层页。

<!-- src: P0529-05; extractor misclassified ordinary text as heading -->
最后，在释放锁之后，通过 `tlb_flush_mmu()` 执行冲刷并释放页。

<!-- src: P0529-06 -->
如果先前不得不跳出循环，就通过 `cond_resched()` 有条件地重新调度，以便处理可能更紧急的任务，然后跳回 `again` 标签。

<!-- src: P0529-07; extractor misclassified ordinary text as heading -->
回到 `unmap_page_range()`：每个 VMA 的冲刷完成后，该函数调用清单 7-78 所示的 `tlb_end_vma()`。

<!-- src: P0529-08; Listing 7-78 begins; exact source code; PDF text layer wraps signature -->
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

<!-- src: P0530-01; Listing 7-78 continued; exact source code; PDF text layer wraps comments -->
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
```

<!-- src: P0530-02 -->
清单 7-78：`include/asm-generic/tlb.h`：`tlb_end_vma()`

<!-- src: P0530-03 -->
它特别注意避免仅有 PFN 的映射发生竞争（更多说明见 6.12 节）。最后，`unmap_region()` 调用 `free_pgtables()` 清除页表（见下面的 7.1.5 节），然后调用清单 7-79 所示的 `tlb_finish_mmu()`，结束批量 TLB 操作。

<!-- src: P0530-04; Listing 7-79 begins; exact source code -->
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

<!-- src: P0531-01; Listing 7-79 continued; exact source code -->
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
```

<!-- src: P0531-02 -->
清单 7-79：`mm/mmu_gather.c`：`tlb_finish_mmu()`

<!-- src: P0531-03 -->
该函数调用谓词函数 `mm_tlb_flush_nested()`，检查是否有另一次 TLB 冲刷已启动。该谓词只检查 `struct mm_struct->tlb_flush_pending` 是否大于 1；若是，就改为冲刷整个进程地址空间。

<!-- src: P0531-04; extractor misclassified ordinary text as heading -->
实际的冲刷和内存释放由 `tlb_flush_mmu()` 执行，我们将在 7.1.6 节讨论它。

<!-- src: P0531-05 -->
完成后，通过 `tlb_batch_list_free()` 释放批次链表；最后通过 `dec_tlb_flush_pending()` 递减并发 TLB 冲刷的数量。

<!-- src: P0531-06 -->
### 7.1.5 释放页表

<!-- src: P0531-07; extractor misclassified ordinary text as heading -->
通过 `free_pgtables()` 释放页表，此处略去讨论范围外的大页逻辑：

<!-- src: P0531-08; Listing 7-80 begins; exact source code -->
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

<!-- src: P0532-01; Listing 7-80 continued; exact source code; PDF text layer wraps expression -->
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
```

<!-- src: P0532-02 -->
清单 7-80：`mm/memory.c`：`free_pgtables()`

<!-- src: P0532-03 -->
该函数既移除页表，又通过 `unlink_anon_vmas()` 解除反向映射连接（见 7.0.14 节），并通过清单 7-81 所示的 `unlink_file_vma()` 解除文件映射对象的连接。

<!-- src: P0532-04; Listing 7-81; exact source code -->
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
```

<!-- src: P0532-05 -->
清单 7-81：`mm/mmap.c`：`unlink_file_vma()`

<!-- src: P0532-06 -->
该函数通过 `__remove_shared_vm_struct()` 从 `struct address_space` 的区间树中移除 VMA 对象；此处略去与 x86-64 无关、超出讨论范围的手工缓存维护逻辑。见清单 7-82。

<!-- src: P0532-07; Listing 7-82 begins; exact source code -->
```text
104  /*
105   * Requires inode->i_mapping->i_mmap_rwsem
106   */
```

<!-- page: 533 -->

<!-- src: P0533-01; Listing 7-82 continued; exact source code -->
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
```

<!-- src: P0533-02 -->
清单 7-82：`mm/mmap.c`：`__remove_shared_vm_struct()`

<!-- src: P0533-03 -->
如果是共享映射，该函数通过 `mapping_unmap_writable()` 以原子方式递减 `struct address_space->i_mmap_writable` 计数器，表示一个可能可写的页缓存对象已解除映射。无论如何，它都会从页缓存对象的区间树中移除该 VMA。

<!-- src: P0533-04 -->
这里值得退一步想想我们正在做什么：我们从传给该函数的 VMA（即待解除映射范围内的第一个 VMA）及其后的所有 VMA 中，移除这些反向映射连接。

<!-- src: P0533-05 -->
这看起来似乎会影响无关的 VMA。不过，此调用隐含地假定：正在处理的这些 VMA，以 `vma` 为首，已经过拆分；该范围内的所有 VMA 都只覆盖待释放的范围，并且不与进程地址空间中的其他 VMA 相连。

<!-- src: P0533-06 -->
对于解除映射，`unmap_region()` 由 `__do_munmap()` 调用；后者通过 `detach_vmas_to_be_unmapped()` 完成上述断连（内存映射的一般说明见第 5 章）。

<!-- src: P0533-07 -->
因此，可以优化此操作，对各个 VMA 的页表移除与反向映射连接解除进行批处理。

<!-- src: P0533-08 -->
注意，由于每个映射的 PTE 条目此前已清除，此处无须再处理这项任务。释放页表的粒度始终是 PMD 层，因为每个 PMD 条目都覆盖整整一个 PTE 目录页，例如在 x86-64 上覆盖 2 MiB 的映射。只有确定能释放这样的范围时，才释放底层 PTE 目录。

<!-- src: P0533-09 -->
我们将 PMD 层的地址范围传给 `free_pgd_range()`；略去大页逻辑后，见清单 7-83。

<!-- src: P0533-10; Listing 7-83 begins; exact source code -->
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

<!-- src: P0534-01; Listing 7-83 continued; exact source code -->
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

<!-- src: P0535-01; Listing 7-83 continued; exact source code -->
```text
401                  free_p4d_range(tlb, pgd, addr, next, floor, ceiling);
402          } while (pgd++, addr = next, addr != end);
403  }
```

<!-- src: P0535-02 -->
清单 7-83：`mm/memory.c`：`free_pgd_range()`

<!-- src: P0535-03 -->
正如那段很长的注释所表明的，初始操作相当复杂：

<!-- src: P0535-04 -->
- 在此而非更深层进行检查，确保范围在 PMD 粒度上有效——特别要注意，页表解除映射操作无论如何也是在这一粒度上执行的——从而对无事可做的情况快速退出。

<!-- src: P0535-05 -->
- 地址范围的底端和顶端都用零表示。因此，为正确比较，必须从上界减去 1；所有与 `end` 和 `ceiling` 的此类比较都要减 1。

<!-- src: P0535-06 -->
- 在 `addr < floor` 分支为 `addr` 加上 `PMD_SIZE` 时，显式检查是否溢出；若发生溢出就返回。这种情况意味着 `addr` 小于 `floor`，但按 PMD 对齐后的 `floor` 却位于地址空间末端。

<!-- src: P0535-07 -->
- 如果按 PMD 大小对齐后的 `ceiling`（并非表示地址空间顶端的零）会等于零，说明该范围连一个 PTE 目录所覆盖的映射量都不够，因而无法确定在 PMD 层释放是否安全，必须中止。

<!-- src: P0535-08 -->
- 如果此时按 PMD 对齐后的 `ceiling` 会超过 `end` 值，就必须把 `end` 向下取整，使其保持在 `ceiling` 之下。如果这样会使 `addr` 不再位于范围内，就退出。

<!-- src: P0535-09 -->
此后执行相当典型的页表遍历，将下一层的操作交给 `free_p4d_range()`。注意，上一层的条目由下一层清除：也就是说，释放 P4D 的函数清除 PGD 条目，释放 PUD 的函数清除 P4D 条目，以此类推。

<!-- src: P0535-10; Listing 7-84 begins; exact source code -->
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

<!-- src: P0536-01; Listing 7-84 continued; exact source code -->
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
```

<!-- src: P0536-02 -->
清单 7-84：`mm/memory.c`：`free_p4d_range()`

<!-- src: P0536-03 -->
该函数先在 PUD 层执行页表释放，然后清除容纳它的 PGD 条目。具体做法是先通过 `p4d_offset()` 取得 P4D 条目，再通过 `pgd_clear()` 清除 PGD 条目，最后通过 `p4d_free_tlb()` 更新 TLB 状态。注意，只有输入范围覆盖一个 P4D 时才会这样做。

<!-- src: P0536-04 -->
这一操作设置 `struct mmu_gather->freed_tables` 标志，将范围调整为包含整个 P4D 条目，并通过 `__p4d_free_tlb()` 执行体系结构专有的操作；在 x86-64 上，这只是通知半虚拟化宿主发生了这一操作。

<!-- src: P0536-05; extractor misclassified ordinary text as heading -->
下面查看清单 7-85 所示的 PUD 层。

<!-- src: P0536-06; Listing 7-85 begins; exact source code -->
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

<!-- src: P0537-01; Listing 7-85 continued; exact source code -->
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
```

<!-- src: P0537-02 -->
清单 7-85：`mm/memory.c`：`free_pud_range()`

<!-- src: P0537-03 -->
它与 P4D 层的函数几乎完全相同，唯一的区别是调用 `mm_dec_nr_puds()`，相应递减 `struct mm_struct->pgtables_bytes` 字段。

<!-- src: P0537-04; extractor misclassified ordinary text as heading -->
PMD 层如清单 7-86 所示。

<!-- src: P0537-05; Listing 7-86 begins; exact source code -->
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

<!-- src: P0538-01; Listing 7-86 continued; exact source code; extractor also included following prose in code fence -->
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
```

<!-- src: P0538-02 -->
清单 7-86：`mm/memory.c`：`free_pmd_range()`

<!-- src: P0538-03; extractor misclassified ordinary text as code -->
这里同样遵循相同模式，并调用 `mm_dec_nr_pmds()` 更新 `struct mm_struct->pgtables_bytes`。

<!-- src: P0538-04 -->
`__pmd_free_tlb()` 在此有所不同：除了调用半虚拟化函数，它最终还调用 `___pmd_free_tlb()`，由后者处理一些体系结构专有的逻辑，并调用 PMD 页表析构函数 `pgtable_pmd_page_dtor()`；该析构函数释放锁、更新统计数据，并从底层页簇移除 `PG_table` 标志。

<!-- src: P0538-05; extractor misclassified ordinary text as heading -->
最后查看清单 7-87 所示的 PTE 层函数。

<!-- src: P0538-06; Listing 7-87; exact source code -->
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
```

<!-- src: P0538-07 -->
清单 7-87：`mm/memory.c`：`free_pte_range()`

<!-- src: P0538-08 -->
它涉及的操作少得多，因为我们已经确定是在 PMD 粒度上执行清除，因此不需要在这里做检查。与其他层类似，`pte_free_tlb()` 标记 `struct mmu_gather->freed_tables`，并调整 TLB 范围。

<!-- src: P0538-09 -->
它还会调用 `__pte_free_tlb()`，后者再调用 `___pte_free_tlb()`。除了半虚拟化调用，最后还会通过 `pgtable_pte_page_dtor()` 调用 PTE 析构函数；与 PMD 层一样，该函数释放页表锁、清除页簇标志并调整统计数据。

<!-- page: 539 -->

<!-- src: P0539-01 -->
### 7.1.6 冲刷 TLB

<!-- src: P0539-02 -->
前述 TLB 机制提供两组数据：一段需要使其 TLB 缓存失效的虚拟地址范围*，以及一个 `struct page` 对象数组。这些对象的引用计数需要递减，并且可能需要被释放。

<!-- src: P0539-03 -->
注意，冲刷逻辑依赖体系结构；不过，为简洁起见，我们照例全程只研究 x86-64 的情况。

<!-- src: P0539-04; extractor misclassified ordinary text as heading -->
冲刷 TLB 并释放页的关键函数是清单 7-88 所示的 `tlb_flush_mmu()`。

<!-- src: P0539-05; Listing 7-88; exact source code -->
```text
259  void tlb_flush_mmu(struct mmu_gather *tlb)
260  {
261          tlb_flush_mmu_tlbonly(tlb);
262          tlb_flush_mmu_free(tlb);
263  }
```

<!-- src: P0539-06 -->
清单 7-88：`mm/mmu_gather.c`：`tlb_flush_mmu()`

<!-- src: P0539-07 -->
其中，`tlb_flush_mmu_tlbonly()` 执行 TLB 冲刷，`tlb_flush_mmu_free()` 则可能释放页。注意，在适当的场合也会分别调用这两个函数。

<!-- src: P0539-08; extractor misclassified ordinary text as heading -->
下面查看清单 7-89 所示的 `tlb_flush_mmu_tlbonly()`，略去讨论范围外的一次 MMU 通知器调用。

<!-- src: P0539-09; Listing 7-89; exact source code -->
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

426          tlb_flush(tlb);
...
428          __tlb_reset_range(tlb);
429  }
```

<!-- src: P0539-10 -->
清单 7-89：`include/asm-generic/tlb.h`：`tlb_flush_mmu_tlbonly()`

<!-- src: P0539-11; source reads Not that -->
注意，像 `cleared_ptes` 这样表示某一页表层级已被清除的字段只与大页表有关，不在讨论范围内。

<!-- src: P0539-12; source footnote -->
\* 此处“使失效”和“冲刷”交替使用。通常二者的区别在于，前者只把缓存标为无效，后者还会把缓存内容写入后备存储；但对 TLB 来说，这种区别并无意义，因此二者可视为等价。

<!-- page: 540 -->

<!-- src: P0540-01 -->
如果范围内发生了变化，就调用 `tlb_flush()`，再由 `__tlb_reset_range()` 重置范围，标记冲刷已经发生。下面查看清单 7-90 所示的冲刷函数。

<!-- src: P0540-02; Listing 7-90; exact source code; PDF text layer wraps expression -->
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
```

<!-- src: P0540-03 -->
清单 7-90：`arch/x86/include/asm/tlb.h`：`tlb_flush()`

<!-- src: P0540-04 -->
注意，对于非大页，`stride_shift` 设为 `PAGE_SHIFT`。`start` 和 `end` 要么覆盖 `struct mmu_gather` 对象指定的范围；要么在设置了 `fullmm` 或 `need_flush_all` 任一标志时，覆盖直到 `TLB_FLUSH_ALL` 的整个范围（该值硬编码为无符号长整数可表示的最大值）。

<!-- src: P0540-05; extractor misclassified ordinary text as heading -->
主要工作由清单 7-91 所示的 `flush_tlb_mm_range()` 完成。

<!-- src: P0540-06; Listing 7-91 begins; exact source code -->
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

<!-- src: P0541-01; Listing 7-91 continued; exact source code; PDF text layer wraps comment -->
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
```

<!-- src: P0541-02 -->
清单 7-91：`arch/x86/mm/tlb.c`：`flush_tlb_mm_range()`

<!-- src: P0541-03; extractor misclassified ordinary text as heading -->
首先通过 `get_cpu()` 禁用抢占并取得处理器 CPU。

<!-- src: P0541-04 -->
然后判断是否应该冲刷整个范围：调用方可以显式要求；或者当待冲刷的页数超过 `tlb_single_page_flush_ceiling` 时也会如此处理。该阈值硬编码为 33 页。

<!-- src: P0541-05 -->
这是一项优化，因为按范围冲刷最终可能比直接执行一次全局 TLB 冲刷效率更低。

<!-- src: P0541-06 -->
接着调用 `inc_mm_tlb_gen()`，用它记录当前执行的是哪一代 TLB 操作，并据此让这些操作与上下文切换同步。

<!-- src: P0541-07 -->
TLB 操作的代数是一个通过原子方式访问、单调递增的简单计数器，用来跟踪 CPU 当前拥有哪一代 TLB 状态。

<!-- src: P0541-08 -->
`get_flush_tlb_info()` 建立新的 `struct flush_tlb_info` 对象，并在后续逻辑中传递它，见清单 7-92。

<!-- src: P0541-09; Listing 7-92 begins; exact source code -->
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

<!-- src: P0542-01; Listing 7-92 continued; exact source code -->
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
```

<!-- src: P0542-02 -->
清单 7-92：`arch/x86/include/asm/tlbflush.h`：`struct flush_tlb_info`

<!-- src: P0542-03 -->
接下来进入逻辑的重要部分，也是 TLB 冲刷机制绝对关键的一环。如果不止一个 CPU 访问所讨论的内存，就需要执行远程 TLB 击落操作。

<!-- src: P0542-04 -->
远程 TLB 击落发生在我们发起处理器间中断（IPI），通知其他 CPU 必须冲刷各自的 TLB 时。这是昂贵的操作，最好避免。因此，如果只需冲刷当前 CPU，就仅在本地执行。

<!-- src: P0542-05 -->
真正执行硬件 TLB 冲刷的基础函数是 `flush_tlb_func()`，稍后会回到它。无需远程击落时直接调用它；否则由每个受影响的 CPU 调用。

<!-- src: P0542-06 -->
如何确定哪些 CPU 可以访问 `struct mm_struct` 对象描述的内存？通过 `mm_cpumask()` 查询跟踪这项信息的 `cpu_bitmap` 字段。

<!-- src: P0542-07 -->
最后，操作完成后调用 `put_cpu()` 重新启用抢占（注意，除调试模式外，`info` 对象不需要任何“put”操作）。

<!-- page: 543 -->

<!-- src: P0543-01 -->
需要远程击落时调用的函数是 `flush_tlb_multi()`；它又调用 `__flush_tlb_multi()` 和 `native_flush_tlb_multi()`。略去不在讨论范围内的跟踪逻辑后，见清单 7-93。

<!-- src: P0543-02; Listing 7-93; exact source code -->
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
```

<!-- src: P0543-03 -->
清单 7-93：`arch/x86/mm/tlb.c`：`native_flush_tlb_multi()`

<!-- src: P0543-04 -->
IPI 的主要工作通过 `on_each_cpu_mask()` 和 `on_each_cpu_cond_mask()` 完成，但对它们的讨论不在本书范围内。

<!-- src: P0543-05 -->
如果没有释放页表，就跳过当前标记为惰性 TLB 模式的进程（详见 7.1.8 节）。

<!-- src: P0543-06 -->
远程和本地击落的变体最终都会调用真正执行冲刷的 `flush_tlb_func()`；略去跟踪、统计和 ASID 逻辑后，见清单 7-94。

<!-- src: P0543-07; Listing 7-94 begins; exact source code -->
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

<!-- src: P0544-01; Listing 7-94 continued; exact source code; PDF text layer wraps field access -->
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

<!-- src: P0545-01; Listing 7-94 continued; exact source code; PDF text layer wraps comments -->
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
```

<!-- src: P0545-02 -->
清单 7-94：`arch/x86/mm/tlb.c`：`flush_tlb_func()` 的初始化和守卫条件

<!-- src: P0545-03 -->
首先，从每 CPU 状态 `cpu_tlbstate` 取得当前装载的 `struct mm_struct` 对象并存入 `loaded_mm`，取得本地 TLB 代数并存入 `local_tlb_gen`，再确定操作是否为本地操作并存入 `local`。

<!-- src: P0545-04 -->
我们断言 IRQ 已禁用；如果当前 TLB 批次所指定的进程地址空间与这个 CPU 的地址空间不同，就中止操作；还要确保当前并非运行在初始内核空间 `init_mm` 的上下文中。

<!-- src: P0545-05 -->
如果当前 CPU 处于惰性 TLB 模式（详见 7.1.8 节），即内核线程“借用”了先前运行进程的页表映射，此时最简单的做法是通过 `switch_mm_irqs_off()` 切换到初始进程。

<!-- src: P0545-06; original wording conflicts with code guard -->
如果代数无效，就中止；否则，最后读取当前装载的进程地址空间的当前代数，将其放入 `mm_tlb_gen`。如果它与当前 CPU 的代数（存于 `local_tlb_gen`）相同，就无须再操作。

<!-- src: P0545-07 -->
最后，对 TLB 代数做一些合理性检查，然后进入清单 7-95 所示的 TLB 冲刷。

<!-- page: 546 -->

<!-- src: P0546-01; Listing 7-95 begins; exact source code; PDF text layer wraps comment -->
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

<!-- src: P0547-01; Listing 7-95 continued; exact source code -->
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
```

<!-- src: P0547-02 -->
清单 7-95：`arch/x86/mm/tlb.c`：`flush_tlb_func()` 的冲刷操作

<!-- src: P0547-03 -->
此时要么通过 `flush_tlb_one_user()` 按每个步长执行冲刷（按范围冲刷），要么通过 `flush_tlb_local()` 执行全局冲刷。

<!-- src: P0547-04 -->
按范围冲刷最终调用 `native_flush_tlb_one_user()`，由后者使用 x86-64 的 `invlpg` 指令执行冲刷。

<!-- src: P0547-05 -->
全局冲刷最终调用 `native_flush_tlb_local()`，由后者通过替换 x86-64 的 `cr3` 控制寄存器内容来执行冲刷。

<!-- src: P0547-06; extractor misclassified ordinary text as heading -->
冲刷完成后，更新该 CPU 的 TLB 代数。

<!-- src: P0547-07 -->
### 7.1.7 释放页

<!-- src: P0547-08; extractor misclassified ordinary text as code -->
通过 `tlb_flush_mmu_free()` 释放 `struct page` 对象；该函数又调用 `tlb_batch_pages_flush()`：

<!-- src: P0547-09; Listing 7-96 begins; exact source code -->
```text
45  static void tlb_batch_pages_flush(struct mmu_gather *tlb)
46  {
47          struct mmu_gather_batch *batch;
48
49          for (batch = &tlb->local; batch && batch->nr; batch = batch->next) {
50                  struct page **pages = batch->pages;
```

<!-- page: 548 -->

<!-- src: P0548-01; Listing 7-96 continued; exact source code -->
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
```

<!-- src: P0548-02 -->
清单 7-96：`mm/mmu_gather.c`：`tlb_batch_pages_flush()`

<!-- src: P0548-03; extractor misclassified ordinary text as heading -->
该函数遍历全部 `struct mmu_gather_batch` 对象，借助清单 7-97 所示的 `free_pages_and_swap_cache()` 释放页。

<!-- src: P0548-04; Listing 7-97; exact source code -->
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
```

<!-- src: P0548-05 -->
清单 7-97：`mm/swap_state.c`：`free_pages_and_swap_cache()`

<!-- src: P0548-06 -->
该函数先通过 `lru_add_drain()` 排空页簇批次，确保随后释放页时无需处理不寻常的非 LRU 情况（页簇批次详见 11.7 节），再通过 `free_swap_cache()` 释放相关的交换缓存（详见交换空间一章）。

<!-- src: P0548-07 -->
实际递减页引用计数并在可能时释放页的操作由 `release_pages()` 完成。略去不在讨论范围内的大页、内存区设备、cgroup 和统计逻辑后，见清单 7-98。

<!-- src: P0548-08; Listing 7-98 begins; exact source code -->
```text
926  /**
927   * release_pages - batched put_page()
928   * @pages: array of pages to release
```

<!-- page: 549 -->

<!-- src: P0549-01; Listing 7-98 continued; exact source code; PDF text layer wraps expression -->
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

<!-- src: P0550-01; Listing 7-98 continued; exact source code -->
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
```

<!-- src: P0550-02 -->
清单 7-98：`mm/swap.c`：`release_pages()`

<!-- src: P0550-03 -->
这里不作详细讨论，因为这属于物理内存一章的范围。不过，关键在于调用 `folio_put_testzero()`：它递减页簇的引用计数，如果计数仍非零，就移向下一个页簇。

<!-- src: P0550-04; extractor misclassified ordinary text as heading -->
实际的物理分配最终由 `free_unref_page_list()` 执行。

<!-- src: P0550-05 -->
注意，这里没有检查页簇的映射计数。原因是每个映射都会使页簇的引用计数递增。引用计数可以超过映射计数（内核可能需要持有引用），但绝不会低于它。

<!-- src: P0550-06 -->
### 7.1.8 惰性 TLB 模式

<!-- src: P0550-07 -->
惰性 TLB 模式是内核的一项特性：从用户态进程切换到内核线程时，内核线程可以直接“借用”先前运行进程的地址空间，而不必执行代价高昂的上下文切换。

<!-- src: P0550-08; extractor misclassified ordinary text as heading -->
进程进入惰性 TLB 模式这一事实由清单 7-99 所示的 `enter_lazy_tlb()` 设置。

<!-- src: P0550-09; Listing 7-99 begins; exact source code -->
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

<!-- src: P0551-01; Listing 7-99 continued; exact source code -->
```text
663  void enter_lazy_tlb(struct mm_struct *mm, struct task_struct *tsk)
664  {
665          if (this_cpu_read(cpu_tlbstate.loaded_mm) == &init_mm)
666                  return;
667
668          this_cpu_write(cpu_tlbstate_shared.is_lazy, true);
669  }
```

<!-- src: P0551-02 -->
清单 7-99：`arch/x86/mm/tlb.c`：`enter_lazy_tlb()`

<!-- src: P0551-03; source sentence is grammatically incomplete -->
该函数记录进程处于惰性模式，使 TLB 逻辑知道不会因此出现问题。此外，这样做也可能使内核模式下的 TLB 发生损坏，这是预期中的副作用；`spurious_kernel_fault()` 函数明确处理这种情况（参见 6.1 节关于硬件缺页异常的讨论）。

<!-- src: P0551-04 -->
当进程发生切换，不再适合维持惰性 TLB 模式时，就在 `switch_mm_irqs_off()` 中完成切换。


