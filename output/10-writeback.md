<!-- page: 810 -->

# 10

## 回写

回写，顾名思义，是 Linux 最终将数据从页缓存写回磁盘的过程。内核必须在内存中缓存写入和写回磁盘之间保持权衡，并处理脏页生成速度超过回写带宽的场景。我们将在本章中讨论所有这些操作是如何执行的。

为了跟踪哪些页缓存页簇需要回写，我们需要跟踪自上次与磁盘同步以来哪些页簇发生了更改。这些页被称为脏页。那些与磁盘同步（且为最新状态，即已成功从磁盘读取）的页被称为干净页（clean page）。我们将在第 10.1 节中讨论跟踪脏页的过程。

实际的回写过程通过两种方式之一执行——在后台定期执行，或在触发显式同步时执行。当页簇被标记为脏时，它们会自动成为后台回写的对象。具体细节如下：

Linux 中的回写分为几个不同的阶段：

脏页跟踪 我们首先需要知道页缓存中的数据已发生变化，这发生在数据被写入页缓存时。正如第 10.1 节所述，被写入的页簇和描述该文件的 inode 都会被标记为脏。

<!-- page: 811 -->

脏页平衡 每次数据被标记为脏时，内核都会检查脏数据量是否超过 vm.dirty_bytes，或者该数据与可用内存的比例是否超过 vm.dirty_ratio。如果是这种情况，I/O 操作将被阻塞，并立即执行回写，如第 10.14 节所述。

后台脏页平衡 如果不需要直接平衡，内核会检查脏数据量是否超过 vm.dirty_background_bytes，或者该数据与可用内存的比例是否超过 vm.dirty_background_ratio（这两者是互斥的，如果设置了一个可调参数，另一个会被清除）。在这两种情况下，回写工作队列线程会立即被唤醒以执行后台回写。同样，有关此过程的详细信息，请参阅第 10.14 节。

同步 用户还可以选择通过多个系统调用（例如 sync()）手动触发向磁盘的同步。我们将在第 10.6 节中研究内核中如何执行向磁盘的手动同步。

后台回写 如果没有立即被唤醒，回写内核线程将在上次执行此检查后的 vm.dirty_writeback_centisecs（以“厘秒”表示，即百分之一秒）后被唤醒。

写回磁盘 要么请求同步，要么回写工作队列线程已识别出需要写回的数据，即数据年龄超过 vm.dirty_expire_centisecs。在这两种情况下，都会开始向磁盘回写，如第 10.10 节所述。

写回块设备 最终，实际的 I/O 必须提交给底层的块设备。我们需要写回的内容由上述层级确定，然后被转换为块操作，我们在第 9.10.4 节中对此进行了研究。

## 10.1 内核中的脏页跟踪

为了跟踪页缓存中哪些内容需要写回磁盘，我们需要跟踪两个独立的部分——脏页簇本身以及支撑它们的 inode。

回顾第 4.5 节中提到的 struct address_space 对象被其描述性的 struct inode 对象所包裹，我们可以从图 10-1 中观察到这种跟踪是如何执行的。

![Vector illustrations or tables on PDF page 811](../images/page-0811-vector-snapshot.png)

<!-- page: 812 -->

```text
bdi_writeback                     inode
address_space
b_dirty
i_pages
xarray
```

Dirty

Dirty

```text
folio
folio      folio
```

图 10-1：脏页和 inode 跟踪

每个“支撑”页缓存中存储数据的设备都被称为“后备设备”（Backing Device），与之相关的数据被称为“后备设备信息”（Backing Device Information）或简称 BDI。BDI 通常被互换使用来描述后备设备本身，我们也是如此。这些由 struct backing_dev_info 类型描述。

每个 BDI 上的回写状态使用 struct bdi_writeback 对象进行跟踪，脏 inode 在其 b_dirty 列表中跟踪，如图 10-1 所示。

我们使用 xas_set_mark() 在 struct address_space->i_pages xarray 中标记脏页簇，该函数利用 xarray 标记功能设置 PAGECACHE_TAG_DIRTY 标记。

这使我们能够使用 xas_for_each_marked() 非常快速地遍历 struct address_space 中的所有脏页。

一旦我们标记了脏页，我们还需要跟踪哪些 inode 拥有附带脏页的 struct address_space 对象。这些被称为“脏 inode”。

如果未设置内核配置选项 CONFIG_CGROUP_WRITEBACK，该对象可以通过 struct backing_dev_info->wb 字段简单访问，我们只需为每个 BDI 维护一个回写对象。

这是合理的，因为回写受每个后备设备可用 I/O 带宽的限制，所以状态应与这些设备中的每一个绑定。

然而，如果使用 cgroups，BDI 中的可用带宽可能在 cgroups 之间进行细分。cgroups 的讨论超出了本书的范围，但值得注意的是，如果设置了 CONFIG_CGROUP_WRITEBACK，

![Vector illustrations or tables on PDF page 812](../images/page-0812-vector-snapshot.png)

<!-- page: 813 -->

### 否则，指向相关 struct bdi_writeback 对象的指针将存储在 struct inode->i_wb 字段中。

### 在这两种情况下，我们都通过 inode_to_wb() 获取相关的 BDI 回写对象。

维护此列表是我们跟踪哪些 inode 的页是脏页以及哪些页需要回写的方式。我们将在第 10.10 节中研究这最终是如何执行的。

将 inode 放入脏列表并将页标记为脏，通常是通过写操作（例如通过 write() 系统调用完成的操作，详见第 10.12 节）或发生在基于文件的内存映射页上的缺页异常（详见第 10.12 节）来触发的。

## 10.2 将页簇标记为脏

无论是什么导致页变脏，我们都会在 __folio_mark_dirty() 中相应地标记 xarray，如清单 10-1 所示。

```text
2594 /*
2595   * Mark the folio dirty, and set it dirty in the page cache, and mark
2596   * the inode dirty.
2597   *
2598   * If warn is true, then emit a warning if the folio is not uptodate and has
2599   * not been truncated.
2600   *
2601   * The caller must hold lock_page_memcg().  Most callers have the folio
2602   * locked.  A few have the folio blocked from truncation through other
2603   * means (eg zap_page_range() has it mapped and is holding the page table
2604   * lock).  This can also be called from mark_buffer_dirty(), which I
2605   * cannot prove is always protected against truncate.
2606   */
2607 void __folio_mark_dirty(struct folio *folio, struct address_space *mapping,
2608                               int warn)
2609 {
2610          unsigned long flags;
2611
2612          xa_lock_irqsave(&mapping->i_pages, flags);
2613          if (folio->mapping) {   /* Race with truncate? */
2614                  WARN_ON_ONCE(warn && !folio_test_uptodate(folio));
2615                  folio_account_dirtied(folio, mapping);
2616                  __xa_set_mark(&mapping->i_pages, folio_index(folio),
2617                                  PAGECACHE_TAG_DIRTY);
2618           }
2619          xa_unlock_irqrestore(&mapping->i_pages, flags);
2620 }
Listing 10-1: mm/page-writeback.c: __folio_mark_dirty()
```

<!-- page: 814 -->

这里在锁保护下将该页簇的标记设置为 PAGECACHE_TAG_DIRTY，并小心避免与截断操作发生竞争（有关此操作的更多信息，请参见第 9.9 节），截断操作自然会清除 struct folio->mapping 字段。

统计信息在 folio_account_dirtied() 中更新，如果 struct inode->i_wb 字段尚未通过 inode_attach_wb() 设置，该函数也会对其进行赋值。

## 10.3 将 inode 标记为脏

现在我们已经将脏页簇标记在 xarray 中，我们需要将相关的脏 inode 添加到 BDI 脏列表中，以便我们知道何时需要回写什么。

这是在 __mark_inode_dirty() 中执行的，该函数同样在通过 write() 系统调用执行回写或发生缺页异常时被调用。

页缓存代码必须处理两种情况：既要回写 inode 元数据本身的更改，也要回写底层的页簇。我们将只研究回写底层数据。但请注意，inode 标志 I_DIRTY_SYNC 和 I_DIRTY_DATASYNC 组合成的掩码 I_DIRTY_INODE 表示需要回写此元数据。

此外，内核还处理文件时间元数据更改的特殊情况，对于以 lazytime 选项挂载的文件系统，这种情况通过 I_DIRTY_TIME 指定。同样，这超出了我们的讨论范围，但值得注意的是这些情况是被处理的。

N O T E Linux 提供与文件元数据相关的三个时间戳，封装在文件的 inode 中——atime、ctime 和 mtime。它们分别指定文件最后一次被访问的时间、其元数据最后一次被更改的时间以及底层文件数据最后一次被修改的时间。通常，文件系统被挂载为仅在 mtime 或 ctime 最近被更新时才更新访问时间（relatime 模式），或者仅在绝对必要时才将其写入磁盘（lazytime 模式）。

I_DIRTY_PAGES 标志指定底层文件数据已变脏，这是我们要关注的重点。因此，我们在清单 10-2 中研究 __mark_inode_dirty() 中专门针对此情况的逻辑，省略所有无关代码。

```text
2363 void __mark_inode_dirty(struct inode *inode, int flags)
2364 {
2365          struct super_block *sb = inode->i_sb;
...
2367          struct bdi_writeback *wb = NULL;
...
2406          spin_lock(&inode->i_lock);
...
2409          if ((inode->i_state & flags) != flags) {
2410                  const int was_dirty = inode->i_state & I_DIRTY;
2411
```

<!-- page: 815 -->

```text
2412                  inode_attach_wb(inode, NULL);
...
2417                  inode->i_state |= flags;
2418
2419                    /*
2420                   * Grab inode's wb early because it requires dropping i_lock
and we
2421                   * need to make sure following checks happen atomically with
dirty
2422                   * list handling so that we don't move inodes under flush
worker's
2423                   * hands.
2424                     */
2425                  if (!was_dirty) {
2426                          wb = locked_inode_to_wb_and_lock_list(inode);
2427                          spin_lock(&inode->i_lock);
2428                    }
2429
2430                    /*
2431                   * If the inode is queued for writeback by flush worker, just
2432                   * update its dirty state. Once the flush worker is done with
2433                   * the inode it will place it on the appropriate superblock
2434                   * list, based upon its state.
2435                     */
2436                  if (inode->i_state & I_SYNC_QUEUED)
2437                          goto out_unlock;
2438
2439                    /*
2440                   * Only add valid (hashed) inodes to the superblock's
2441                   * dirty list.  Add blockdev inodes as well.
2442                     */
2443                  if (!S_ISBLK(inode->i_mode)) {
2444                          if (inode_unhashed(inode))
2445                                  goto out_unlock;
2446                    }
2447                  if (inode->i_state & I_FREEING)
2448                          goto out_unlock;
2449
2450                    /*
2451                   * If the inode was already on b_dirty/b_io/b_more_io, don't
2452                   * reposition it (that would break b_dirty time-ordering).
2453                     */
2454                  if (!was_dirty) {
2455                          struct list_head *dirty_list;
2456                          bool wakeup_bdi = false;
2457
2458                          inode->dirtied_when = jiffies;
```

<!-- page: 816 -->

```text
...
2462                          if (inode->i_state & I_DIRTY)
2463                                  dirty_list = &wb->b_dirty;
...
2467                          wakeup_bdi = inode_io_list_move_locked(inode, wb,
2468                                                                        dirty_list);
2469
2470                          spin_unlock(&wb->list_lock);
2471                          spin_unlock(&inode->i_lock);
...
2474                            /*
2475                           * If this is the first dirty inode for this bdi,
2476                           * we have to wake-up the corresponding bdi thread
2477                           * to make sure background write-back happens
2478                           * later.
2479                              */
2480                          if (wakeup_bdi &&
2481                              (wb->bdi->capabilities & BDI_CAP_WRITEBACK))
2482                                  wb_wakeup_delayed(wb);
2483                          return;
2484                    }
2485           }
2486 out_unlock:
2487          if (wb)
2488                  spin_unlock(&wb->list_lock);
2489 out_unlock_inode:
2490          spin_unlock(&inode->i_lock);
2491 }
Listing 10-2: fs/fs-writeback.c: __mark_inode_dirty()
```

脏化操作所指定的标志由 flags 参数提供。如前所述，我们只关心 I_DIRTY_PAGES 标志，但请注意 I_DIRTY 掩码包含此标志。

对 struct inode 字段的交互是在其 i_lock 自旋锁保护下进行的，我们首先仅当此次脏化代表 inode 状态发生变化时才继续执行，该状态维护在其 struct inode->i_state 字段中——如果没有变化，则无需执行任何操作。

接下来，我们在 was_dirty 谓词中确定该节点之前是否已处于脏状态。只有当标志发生变化，但 inode、页或 lazytime 脏标志的设置情况有所不同时，此谓词才会被设置为 true。

如果 inode 已从干净状态转变为脏状态，我们通过 locked_inode_to_wb_and_lock_list() 提前获取相关的 struct bdi_writeback 对象。

这处理了 CONFIG_CGROUP_WRITEBACK 情况，使用 inode_to_wb() 并考虑竞态条件，确保引用计数正确执行，并获取 struct bdi_writeback->list_lock 自旋锁。

我们提前执行此操作，因为最终将数据刷回磁盘的内核线程（参见第 10.10 节）如果

<!-- page: 817 -->

```text
acquire this at this stage. We must re-lock struct inode->i_lock as
locked_inode_to_wb_and_lock_list() releases it.
```

如果 inode 已经排队等待回写，如 struct inode->i_state 中设置的 I_SYNC_QUEUED 标志所示，则我们中止操作，因为无需采取任何行动。

接下来，我们检查该 inode 是否已哈希到 inode 缓存中，该缓存是一个由 VFS 维护用于快速访问的哈希表。如果没有，则说明该 inode 不处于可以正确跟踪脏状态的状态，因此我们中止操作。我们对 blockdev inode 做出例外处理（参见第 9.10.2 节）。

最后，如果该 inode 正在被释放，如 I_FREEING 所示，则我们无需继续将其标记为脏。

我们始终通过其 struct inode->dirtied_when 字段跟踪 inode 何时被标记为脏，这对于做出回写决策至关重要（有关此机制如何发挥作用，请参见第 10.10 节以获取更多细节），然后通过 inode_io_list_move_locked() 将 inode 放置在 struct bdi_writeback->b_dirty 脏列表上。

这里需要注意的一个重要细微差别是，在弄脏页时，传递给该函数的 inode 是 struct address_space->host 中的那个。例如，在通过 /dev/sda1 直接访问块设备的情况下，这里存在的是一个特殊的 blockdev inode，而不是单个设备文件的 inode，这保持了弄脏时间的一致性。

有关 blockdev 以及通过设备文件直接访问块设备的更多细节，请参见第 9.10.2 节。

N O T E 内核以 jiffies 为单位计算时间，jiffies 是一个内核内部字段，每秒更新特定次数。

```text
inode_io_list_move_locked() proceeds to place the inode on the BDI’s dirty
list struct bdi_writeback->b_dirty using its struct inode->i_io_list list node.
```

每个块设备都有一个回写刷新内核线程，它基于可调配置执行后台回写（有关细节，请参见第 10.11 节），当第一个脏 inode 被放置在其关联的 struct bdi_writeback 脏列表上时，该线程会被唤醒。

我们通过首先在 inode_io_list_move_locked() 中检查是否需要执行唤醒来实现这一点，该函数使用 wb_io_lists_populated() 函数来完成此检查，如果情况属实，该函数会设置 struct bdi_writeback->state 字段中的 WB_has_dirty_io 标志以跟踪此状态。

然后，如果 BDI 具备回写能力，我们就使用该调用的结果，通过调用 wb_wakeup_delayed() 来实现，我们在第 10.10 节的清单 10-32 中对此进行了探讨。

<!-- page: 818 -->

## 10.4 缺页异常脏页跟踪

```text
handle_pte_fault()
do_wp_page()
wp_page_shared()
fault_dirty_shared_page()
do_page_mkwrite()
balance_dirty_pages_ratelimited()
vm_ops->page_mkwrite()
filemap_page_mkwrite()
folio_mark_dirty()
a_op->dirty_folio()
```

通常

```text
block_dirty_folio()
__folio_mark_dirty()                     __mark_inode_dirty()
```

图 10-2：典型的写缺页异常脏页跟踪

我们已经在上面的第 9.4 节中讨论了如何从磁盘读取页簇，但我们尚未探讨当内存映射文件被修改时，数据是如何回写到磁盘的，我们将在此处进行探讨。

我们利用硬件内存管理来确定何时写入了文件支持的映射（file-backed mapping）：当映射是干净的时，将其设为只读；当发生写入时，触发文件系统特定的钩子。

这由 wp_page_shared() 处理，该函数在第 6.9 节和清单 6-39 中进行了讨论。这最终会调用 do_page_mkwrite()（在清单 6-31 中讨论），该函数调用 VMA 结构体 vm_area_struct->vm_ops 字段中指定的 struct vm_operations_struct->page_mkwrite 回调。

如第 9.1 节所述，当虚拟内存区域（VMA）被内存映射时，struct file->f_op 中的 struct file_operations->mmap 会被调用，正是它指定了 struct vm_area_struct->vm_ops 回调，其中包含了 page_mkwrite 的指定。

大多数文件系统在使用内存映射时，会使用一个通用函数 generic_file_mmap()，如清单 10-3 所示。

```text
3431 /* This is used for a general mmap of a disk file */
3432
3433 int generic_file_mmap(struct file *file, struct vm_area_struct *vma)
```

![Vector illustrations or tables on PDF page 818](../images/page-0818-vector-snapshot.png)

<!-- page: 819 -->

```text
3434 {
3435          struct address_space *mapping = file->f_mapping;
3436
3437          if (!mapping->a_ops->read_folio)
3438                  return -ENOEXEC;
3439           file_accessed(file);
3440          vma->vm_ops = &generic_file_vm_ops;
3441          return 0;
3442 }
Listing 10-3: mm/filemap.c: generic_file_mmap()
```

该函数将 struct vm_area_struct->vm_ops 设置为 generic_file_vm_ops 对象，该对象指定了 fault、map_pages 和 page_mkwrite 回调，如清单 10-4 所示。

```text
3425 const struct vm_operations_struct generic_file_vm_ops = {
3426          .fault          = filemap_fault,
3427          .map_pages      = filemap_map_pages,
3428          .page_mkwrite   = filemap_page_mkwrite,
3429 };
Listing 10-4: mm/filemap.c: generic_file_vm_ops
```

### 我们已经在上面的第 9.4 节中的清单 9-35 讨论了 filemap_fault()，并在清单 9-84 中讨论了 filemap_map_pages()。

然而，我们尚未检查 filemap_page_mkwrite()，该函数决定了页簇脏化（dirtying）是如何发生的，如清单 10-5 所示。

```text
3399 vm_fault_t filemap_page_mkwrite(struct vm_fault *vmf)
3400 {
3401          struct address_space *mapping = vmf->vma->vm_file->f_mapping;
3402          struct folio *folio = page_folio(vmf->page);
3403          vm_fault_t ret = VM_FAULT_LOCKED;
3404
3405          sb_start_pagefault(mapping->host->i_sb);
3406          file_update_time(vmf->vma->vm_file);
3407          folio_lock(folio);
3408          if (folio->mapping != mapping) {
3409                  folio_unlock(folio);
3410                  ret = VM_FAULT_NOPAGE;
3411                  goto out;
3412           }
3413           /*
3414           * We mark the folio dirty already here so that when freeze is in
3415           * progress, we are guaranteed that writeback during freezing will
3416           * see the dirty folio and writeprotect it again.
3417            */
3418          folio_mark_dirty(folio);
3419          folio_wait_stable(folio);
```

<!-- page: 820 -->

```text
3420 out:
3421          sb_end_pagefault(mapping->host->i_sb);
3422          return ret;
3423 }
Listing 10-5: mm/filemap.c: filemap_page_mkwrite()
```

这首先调用 sb_start_pagefault()，该函数增加一个特定于缺页异常的 struct sb_writers 读写信号量，该信号量的存在是为了允许冻结文件系统以保持其稳定，如清单 10-6 所示。sb_end_pagefault() 会撤销此锁。

```text
1909 /**
1910   * sb_start_pagefault - get write access to a superblock from a page fault
1911   * @sb: the super we write to
1912   *
1913   * When a process starts handling write page fault, it should embed the
1914   * operation into sb_start_pagefault() - sb_end_pagefault() pair to get
1915   * exclusion against file system freezing. This is needed since the page fault
1916   * is going to dirty a page. This function increments number of running page
1917   * faults preventing freezing. If the file system is already frozen, the
1918   * function waits until the file system is thawed.
1919   *
1920   * Since page fault freeze protection behaves as a lock, users have to
preserve
1921   * ordering of freeze protection and other filesystem locks. It is advised to
1922   * put sb_start_pagefault() close to mmap_lock in lock ordering. Page fault
1923   * handling code implies lock dependency:
1924   *
1925   * mmap_lock
1926   *   -> sb_start_pagefault
1927   */
1928 static inline void sb_start_pagefault(struct super_block *sb)
1929 {
1930          __sb_start_write(sb, SB_FREEZE_PAGEFAULT);
1931 }
Listing 10-6: include/linux/fs.h: sb_start_pagefault()
```

文件的 mtime 和 ctime 通过 file_update_time() 更新，然后通过 folio_lock() 获取页簇锁。与缺页异常处理逻辑中的典型情况一样，这返回已加锁的页簇，并期望调用者根据需要解锁。

一旦获取了锁，按照惯例，我们通过确保映射符合预期来检查页簇是否已被截断。

一旦我们获得了正确的、已加锁的页簇，我们就在 folio_mark_dirty() 中将页簇标记为脏，如清单 10-8 所示。

我们将很快检查这个函数，但在这样做之前，我们将检查剩余的部分，特别是 folio_wait_stable()，我们在清单 10-7 中对其进行探讨。

<!-- page: 821 -->

```text
3065 /**
3066   * folio_wait_stable() - wait for writeback to finish, if necessary.
3067   * @folio: The folio to wait on.
3068   *
3069   * This function determines if the given folio is related to a backing
3070   * device that requires folio contents to be held stable during writeback.
3071   * If so, then it will wait for any pending writeback to complete.
3072   *
3073   * Context: Sleeps.  Must be called in process context and with
3074   * no spinlocks held.  Caller should hold a reference on the folio.
3075   * If the folio is not locked, writeback may start again after writeback
3076   * has finished.
3077   */
3078 void folio_wait_stable(struct folio *folio)
3079 {
3080          if (folio_inode(folio)->i_sb->s_iflags & SB_I_STABLE_WRITES)
3081                  folio_wait_writeback(folio);
3082 }
Listing 10-7: mm/page-writeback.c: folio_wait_stable()
```

一旦缺页异常完成并且页簇被解锁，映射的用户空间（userland）代码就可以随意写入该页簇。如果该页簇正在被回写到底层块设备，用户可能会与此代码产生竞争，从而导致撕裂写（torn write）。考虑一个包含 AAAAAA 的缓冲区。假设前三个字节已经回写到块设备，但随后用户在回写完成之前向缓冲区写入 BBBBBB，允许从新的缓冲区状态写入最后三个字节。发生这种情况后，磁盘上将包含：AAABBB。这将是可观察到的数据损坏，并且内核会将页簇标记为干净且最新（uptodate），就好像它反映了磁盘内容一样，尽管事实并非如此。

无论内核采取什么措施来缓解这种情况，当发生第二次写入时，页簇将被标记为脏，磁盘上的表示最终会被写出，并与页缓存保持一致。

对于许多现代文件系统和后备设备而言，这就足够了。用户必须预期，在这样的系统中，尽管竞争条件发生的可能性极低，但写入操作仍有可能导致数据损坏，因此断电可能会导致可观察到的损坏。

然而，在某些情况下，我们无法容忍这种可能性。例如，NFS 文件系统允许其他系统观察到已写入的数据。此外，某些块设备可能无法容忍写入过程中途出现的这种竞争条件，或者块设备或文件系统可能依赖于校验和保持一致性。

<!-- page: 822 -->

在这些情况下，要么文件系统自行建立维护一致性的机制，要么块设备或文件系统设置一个标志，指示写入必须是稳定的，即我们必须等待任何并行的回写完成后再继续。

这是通过设置在 `struct super_block->s_iflags` 中的 `SB_I_STABLE_WRITES` 超级块标志来实现的。该标志要么由文件系统本身设置，要么由块设备在 `set_bdev_super()` 中通过检查 `QUEUE_FLAG_STABLE_WRITES` 标志的 `bdev_stable_writes()` 谓词来确定。

例如，RAID 5 阵列需要此功能，因为它确保跨磁盘的奇偶校验，如果写入不稳定，则无法保证这一点。

如果需要稳定写入，则我们通过 `folio_wait_writeback()` 等待任何剩余的回写完成。这构成了页簇等待逻辑的一部分，因此在第 9.11 节和清单 9-146 中进行了讨论。

### 另请参阅第 10.10 节和清单 10-26，以获取关于此问题的进一步讨论。

### 回到页簇脏化（dirtying），我们可以在清单 10-8 中观察到此函数。

```text
2717 /**
2718   * folio_mark_dirty - Mark a folio as being modified.
2719   * @folio: The folio.
2720   *
2721   * The folio may not be truncated while this function is running.
2722   * Holding the folio lock is sufficient to prevent truncation, but some
2723   * callers cannot acquire a sleeping lock.  These callers instead hold
2724   * the page table lock for a page table which contains at least one page
2725   * in this folio.  Truncation will block on the page table lock as it
2726   * unmaps pages before removing the folio from its mapping.
2727   *
2728   * Return: True if the folio was newly dirtied, false if it was already dirty.
2729   */
2730 bool folio_mark_dirty(struct folio *folio)
2731 {
2732          struct address_space *mapping = folio_mapping(folio);
2733
2734          if (likely(mapping)) {
2735                    /*
2736                   * readahead/lru_deactivate_page could remain
2737                   * PG_readahead/PG_reclaim due to race with
folio_end_writeback
2738                   * About readahead, if the folio is written, the flags would
be
2739                   * reset. So no problem.
2740                   * About lru_deactivate_page, if the folio is redirtied,
2741                   * the flag will be reset. So no problem. but if the
2742                   * folio is used by readahead it will confuse readahead
2743                   * and make it restart the size rampup process. But it's
2744                   * a trivial problem.
2745                     */
```

<!-- page: 823 -->

```text
2746                  if (folio_test_reclaim(folio))
2747                          folio_clear_reclaim(folio);
2748                  return mapping->a_ops->dirty_folio(mapping, folio);
2749           }
2750
2751          return noop_dirty_folio(mapping, folio);
2752 }
Listing 10-8: mm/page-writeback.c: folio_mark_dirty()
```

我们首先处理一个竞争条件，然后委托给文件系统特定的 `struct address_space->a_ops->dirty_folio` 函数，该函数位于其 `struct address_space_operations` 回调对象中。

同样，这可以按文件系统定制，但许多文件系统会将此委托给通用库函数 `block_dirty_folio()`，如清单 10-9 所示（省略了作用域外的 cgroup 逻辑）。

```text
591  /*
592   * Add a page to the dirty page list.
593   *
594   * It is a sad fact of life that this function is called from several places
595   * deeply under spinlocking.  It may not sleep.
596   *
597   * If the page has buffers, the uptodate buffers are set dirty, to preserve
598   * dirty-state coherency between the page and the buffers.  It the page does
599   * not have buffers then when they are later attached they will all be set
600   * dirty.
601   *
602   * The buffers are dirtied before the page is dirtied.  There's a small race
603   * window in which a writepage caller may see the page cleanness but not the
604   * buffer dirtiness.  That's fine.  If this code were to set the page dirty
605   * before the buffers, a concurrent writepage caller could clear the page
dirty
606   * bit, see a bunch of clean buffers and we'd end up with dirty buffers/clean
607   * page on the dirty page list.
608   *
609   * We use private_lock to lock against try_to_free_buffers while using the
610   * page's buffer list.  Also use this to protect against clean buffers being
611   * added to the page after it was set dirty.
612   *
613   * FIXME: may need to call ->reservepage here as well.  That's rather up to
the
614   * address_space though.
615   */
616  bool block_dirty_folio(struct address_space *mapping, struct folio *folio)
617  {
618          struct buffer_head *head;
619          bool newly_dirty;
620
```

<!-- page: 824 -->

```text
621          spin_lock(&mapping->private_lock);
622          head = folio_buffers(folio);
623          if (head) {
624                  struct buffer_head *bh = head;
625
626                  do {
627                          set_buffer_dirty(bh);
628                          bh = bh->b_this_page;
629                  } while (bh != head);
630           }
...
636          newly_dirty = !folio_test_set_dirty(folio);
637          spin_unlock(&mapping->private_lock);
638
639          if (newly_dirty)
640                  __folio_mark_dirty(folio, mapping, 1);
...
639          if (newly_dirty)
640                  __mark_inode_dirty(mapping->host, I_DIRTY_PAGES);
641
642          return newly_dirty;
643  }
Listing 10-9: fs/buffer.c: block_dirty_folio()
```

这首先执行一些块逻辑，将任何附加的 `struct buffer_head` 对象标记为脏。有关缓冲区头（buffer heads）的更多信息，请参阅第 9.10.1 节，简而言之，这通过 `folio_buffers()` 检索将磁盘块映射到页簇的附加缓冲区头，并遍历每个缓冲区头以设置脏标志。

此操作是在获取 `struct address_space->private_lock` 自旋锁的情况下执行的，因为任何附加的缓冲区头都放置在 `struct folio->private` 字段中。

页簇的实际脏化相对简单，调用如清单 10-1 附近讨论的 `__folio_mark_dirty()`，该函数在 xarray 中标记页簇为脏，以及如列表 10-2 所示的 `__mark_inode_dirty()`，该函数标记实际的 inode 为脏，并将其添加到 `struct bdi_writeback` 脏列表中，如上文所述。

这些操作仅在页簇尚未标记为脏时执行，并且该函数返回一个布尔值以指示这种情况是否发生，以便使用。

在页簇脏化完成后，缺页异常处理程序执行各种维护任务，然后在 `wp_page_shared()`（参见第 6.9 节和清单 6-39）中调用 `fault_dirty_shared_page()`（参见清单 6-40），该函数执行重要的 `balance_dirty_pages_ratelimited()` 函数，我们在下面的第 10.14 节和列表 ?? 中对此进行了介绍。

<!-- page: 825 -->

这种平衡操作在页簇被标记为脏时始终执行，是回写机制的关键部分。由于这总是发生的，我们将对此的描述推迟到第 10.14 节。

## 10.5 文件写入脏页跟踪

```text
write() syscall
ksys_write()
vfs_write()
new_sync_write()
call_write_iter()
f_op->write_iter()
generic_write_sync()
generic_file_write_iter()
```

如果同步

```text
vfs_fsync_range()
__generic_file_write_iter()
generic_perform_write()
balance_dirty_pages_ratelimited()
a_ops->write_begin()               copy_page_from_iter_atomic()                a_ops->write_end()
```

通常 通常

```text
__block_write_begin()
block_write_begin()
generic_write_end()
__block_write_begin_int()
grab_cache_page_write_begin()
block_write_end()
```

### 将不存在的页簇读入

```text
pagecache_get_page()
__block_commit_write()
```

### 页缓存（如必要）

```text
__filemap_get_folio()
mark_buffer_dirty()
__set_page_dirty()                    __mark_inode_dirty()
__folio_mark_dirty()
```

## 图 10-3：典型的文件写入脏页跟踪

我们已经在第 9.3 节中讨论了如何使用 read() 系统调用从页缓存读取文件。在写入时，我们执行的任务本质上与写入缺页异常（discussed in Section 10.12 above）所做的相同，只是跨越

![Vector illustrations or tables on PDF page 825](../images/page-0825-vector-snapshot.png)

<!-- page: 826 -->

### 整个写入范围，并将数据从输入用户缓冲区复制到页缓存页簇中。

```text
Assuming a file system exposes the struct file->f_op->write_iter call-
back, then the write system call will call ksys_write(), which calls vfs_write()
and new_sync_write() in turn which invokes struct file->f_op->write_iter in
call_write_iter().
```

同样，文件系统可以自由地执行其所需的操作，但在很多情况下，文件系统使用库函数 generic_file_write_iter()。这进而调用 __generic_file_write_iter() 来执行繁重的工作（持有 struct inode->i_rwsem 读写信号量用于写），并在写入被配置为同步时调用 generic_write_sync() 将数据同步到磁盘。

### 我们在第 10.6 节中讨论写入同步，并在该节的清单 10-14 中检查 generic_write_sync()。

### 我们在清单 10-10 中检查 __generic_file_write_iter()，省略了范围外的直接写入逻辑。

```text
3779 /**
3780   * __generic_file_write_iter - write data to a file
3781   * @iocb:       IO state structure (file, offset, etc.)
3782   * @from:       iov_iter with data to write
3783   *
3784   * This function does all the work needed for actually writing data to a
3785   * file. It does all basic checks, removes SUID from the file, updates
3786   * modification times and calls proper subroutines depending on whether we
3787   * do direct IO or a standard buffered write.
3788   *
3789   * It expects i_rwsem to be grabbed unless we work on a block device or
similar
3790   * object which does not need locking at all.
3791   *
3792   * This function does *not* take care of syncing data in case of O_SYNC write.
3793   * A caller has to handle it. This is mainly due to the fact that we want to
3794   * avoid syncing under i_rwsem.
3795   *
3796   * Return:
3797   * * number of bytes written, even for truncated writes
3798   * * negative error code if no data has been written at all
3799   */
3800 ssize_t __generic_file_write_iter(struct kiocb *iocb, struct iov_iter *from)
3801 {
3802          struct file *file = iocb->ki_filp;
3803          struct address_space *mapping = file->f_mapping;
3804          struct inode    *inode = mapping->host;
3805          ssize_t         written = 0;
3806          ssize_t         err;
3807          ssize_t         status;
3808
```

<!-- page: 827 -->

```text
3809          /* We can write back this queue in page reclaim */
3810          current->backing_dev_info = inode_to_bdi(inode);
3811          err = file_remove_privs(file);
3812          if (err)
3813                  goto out;
3814
3815          err = file_update_time(file);
3816          if (err)
3817                  goto out;
...
3866                  written = generic_perform_write(iocb, from);
3867                  if (likely(written > 0))
3868                          iocb->ki_pos += written;
...
3870 out:
3871          current->backing_dev_info = NULL;
3872          return written ? written : err;
3873 }
Listing 10-10: mm/filemap.c: __generic_file_write_iter()
```

该函数首先将当前线程的后备设备字段设置为通过 inode_to_bdi() 获取的 inode 的后备设备对象，通过 file_remove_privs() 移除可能存在的特殊文件权限（如 suid 或 capabilities），通过 file_update_time() 相应地更新 mtime 和 ctime，然后委托给 generic_perform_write() 执行写入。

写入完成后，迭代器的写入位置会相应更新，并且当前线程的后备设备字段被清除。

写入的实际“核心”部分在 generic_perform_write() 中执行，我们在清单 10-11 中对其进行检查（省略了范围外的实时内核逻辑和与 x86-64 无关的 dcache 刷新）。

```text
3701 ssize_t generic_perform_write(struct kiocb *iocb, struct iov_iter *i)
3702 {
3703          struct file *file = iocb->ki_filp;
3704          loff_t pos = iocb->ki_pos;
3705          struct address_space *mapping = file->f_mapping;
3706          const struct address_space_operations *a_ops = mapping->a_ops;
3707          long status = 0;
3708          ssize_t written = 0;
3709
3710          do {
3711                  struct page *page;
3712                  unsigned long offset;   /* Offset into pagecache page */
3713                  unsigned long bytes;    /* Bytes to write to page */
3714                  size_t copied;          /* Bytes copied from user */
3715                  void *fsdata;
3716
3717                  offset = (pos & (PAGE_SIZE - 1));
```

<!-- page: 828 -->

```text
3718                  bytes = min_t(unsigned long, PAGE_SIZE - offset,
3719                                                  iov_iter_count(i));
3720
3721 again:
3722                    /*
3723                   * Bring in the user page that we will copy from _first_.
3724                   * Otherwise there's a nasty deadlock on copying from the
3725                   * same page as we're writing to, without it being marked
3726                   * up-to-date.
3727                     */
3728                  if (unlikely(fault_in_iov_iter_readable(i, bytes) == bytes)) {
3729                          status = -EFAULT;
3730                          break;
3731                    }
3732
3733                  if (fatal_signal_pending(current)) {
3734                          status = -EINTR;
3735                          break;
3736                    }
3737
3738                  status = a_ops->write_begin(file, mapping, pos, bytes,
3739                                                  &page, &fsdata);
3740                  if (unlikely(status < 0))
3741                          break;
...
3746                  copied = copy_page_from_iter_atomic(page, offset, bytes, i);
...
3749                  status = a_ops->write_end(file, mapping, pos, bytes, copied,
3750                                                  page, fsdata);
3751                  if (unlikely(status != copied)) {
3752                          iov_iter_revert(i, copied - max(status, 0L));
3753                          if (unlikely(status < 0))
3754                                  break;
3755                    }
...
3758                  if (unlikely(status == 0)) {
3759                            /*
3760                           * A short copy made ->write_end() reject the
3761                           * thing entirely.  Might be memory poisoning
3762                           * halfway through, might be a race with munmap,
3763                           * might be severe memory pressure.
3764                              */
3765                          if (copied)
3766                                  bytes = copied;
3767                          goto again;
3768                    }
3769                  pos += status;
```

<!-- page: 829 -->

```text
3770                  written += status;
3771
3772                  balance_dirty_pages_ratelimited(mapping);
3773          } while (iov_iter_count(i));
3774
3775          return written ? written : status;
3776 }
Listing 10-11: mm/filemap.c: generic_perform_write()
```

为了简洁起见，我们将跳过此处一些迭代器（iterator）的维护工作，因为我们在第 9.3 节中已经针对读取情况详细检查过这些内容，并将重点放在该函数中特定于写操作的部分。

如图 10-3 中高亮所示，该函数分为三个关键区域——“写入开始”（write begin）操作、通过 copy_page_from_iter_atomic() 将数据从用户缓冲区复制到页缓存页簇的操作，以及“写入结束”（write end）操作，后者最终会在 struct address_space->i_pages xarray 中标记脏页簇（dirty folios），并将脏 inode 添加到 struct bdi_writeback->b_dirty 脏列表中。

通常，写入开始操作 struct address_space->a_ops->write_begin（struct address_space_operations 回调对象的一部分）可以由文件系统自定义，但通常会被委托给通用库函数 block_write_begin()，我们将在清单 10-12 中对其进行检查。

```text
2100 /*
2101   * block_write_begin takes care of the basic task of block allocation and
2102   * bringing partial write blocks uptodate first.
2103   *
2104   * The filesystem needs to handle block truncation upon failure.
2105   */
2106 int block_write_begin(struct address_space *mapping, loff_t pos, unsigned len,
2107                  struct page **pagep, get_block_t *get_block)
2108 {
2109          pgoff_t index = pos >> PAGE_SHIFT;
2110          struct page *page;
2111          int status;
2112
2113          page = grab_cache_page_write_begin(mapping, index);
2114          if (!page)
2115                  return -ENOMEM;
2116
2117          status = __block_write_begin(page, pos, len, get_block);
2118          if (unlikely(status)) {
2119                  unlock_page(page);
2120                  put_page(page);
2121                  page = NULL;
2122           }
2123
```

<!-- page: 830 -->

```text
2124          *pagep = page;
2125          return status;
2126 }
Listing 10-12: fs/buffer.c: block_write_begin()
```

这首先通过 grab_cache_page_write_begin() 实际地从页缓存中获取页缓存页簇，如清单 ?? 所示。

```text
111  struct page *grab_cache_page_write_begin(struct address_space *mapping,
112                                          pgoff_t index)
113  {
114          unsigned fgp_flags = FGP_LOCK | FGP_WRITE | FGP_CREAT | FGP_STABLE;
115
116          return pagecache_get_page(mapping, index, fgp_flags,
117                          mapping_gfp_mask(mapping));
118  }
Listing 10-13: mm/folio-compat.c: grab_cache_page_write_begin()
```

该函数委托给 pagecache_get_page()，后者最终封装了我们在第 9.5.3 节和从 ?? 开始的清单中检查过的 __filemap_get_folio() 函数。

这设置了 FGP_LOCK、FGP_WRITE、FGP_CREAT 和 FGP_STABLE 标志，这些标志导致返回的页簇被锁定、可写、如果不存在则被创建，并且在获取后运行了 folio_wait_stable()（有关此稳定性含义的更多详细信息，请参阅清单 10-7）。

这意味着该函数应该返回页缓存条目，或者如果我们无法分配新条目则返回 NULL。因此，如果失败，block_write_begin() 将以 ENOMEM 错误退出。

```text
block_write_begin() defers its heavy lifting to __block_write_begin() which,
in turn, defers its heavy lifting to __block_write_begin_int().
```

__block_write_begin_int() 函数设置 struct buffer_head 对象（在第 9.10.1 节中描述），这些对象将磁盘块映射到页簇，并在继续之前读取任何之前未读取到页缓存中的数据。

此函数非常特定于块 I/O，因此对此的讨论超出了范围。但是，请参阅第 9.10.4 节，其中简要讨论了块写入。

现在，所有页缓存页簇都已存在于内存中，我们可以安全地通过 copy_page_from_iter_atomic() 从用户缓冲区复制到页缓存条目中。完成此操作后，是时候将页簇和 inode 标记为脏，以便进行回写。

同样，文件系统对此有很大的控制权，写入结束回调在 struct address_space->a_ops->write_end 中指定。然而，文件系统通常将此委托给库函数 generic_write_end()。

generic_write_end() 函数执行一般的维护工作，但将繁重的工作委托给 block_write_end()，后者又将关键逻辑委托给 __block_commit_write()。

__block_commit_write() 函数相当特定于块 I/O，因此我们将对此的检查推迟到第 9.10.4 节和清单 9-132。

<!-- page: 831 -->

然而，需要注意的是，在首次将页簇标记为脏时，该函数会调用 mark_buffer_dirty()。我们再次将对此的讨论推迟到下面的第 9.10.4 节以及清单 9-133。但是，无论如何，我们观察到一个关键事实：如果是新变脏的，相关页簇会通过 mark_buffer_dirty() 使用 __set_page_dirty() 被标记为脏（这仅仅是 __folio_mark_dirty() 的封装，如清单 10-1 附近所讨论的那样）。这会在其相关的 xarray 中标记页簇为脏。

mark_buffer_dirty() 还通过 __mark_inode_dirty() 将 inode 标记为脏，如上面的清单 10-2 所示，该函数将实际的 inode 标记为脏，并将其添加到 struct bdi_writeback 脏列表中，如前所述。

这清楚地解释了写入文件如何导致页缓存中的页簇被正确标记为脏页。然而，generic_perform_write() 还执行了另一项任务，即通过 balance_dirty_pages_ratelimited() 执行脏页平衡，如第 10.14 节和清单 10-79 中所述。

## 10.6 同步到磁盘

有时，用户需要手动确保页缓存同步到磁盘，这最终会调用第 10.10 节中描述的核心回写逻辑。这可以通过图 10-4 中所示的各种系统调用来实现（我们在此省略了 sync_file_range() 和 sync_file_range2() 系统调用，因为这些被认为是有风险的）。

```text
fsync() syscall             fdatasync() syscall              sync() syscall                syncfs() syscall
do_fsync()                 sync_bdevs()                 ksys_sync()              sync_filesystem()
vfs_fsync()
wakeup_flusher_threads()        sync_fs_one_sb()          sync_inodes_one_sb()
s_op->sync_fs()             sync_inodes_sb()
vfs_fsync_range()             msync() syscall
filemap_write_and_wait()
writeback_inodes_sb()
f_op->fsync()           generic_write_sync()*
sync_blockdev()
generic_file_fsync()        blkdev_issue_flush()
sync_blockdev_nowait()
__generic_file_fsync()       sync_inode_metadata()
filemap_flush()
sync_mapping_buffers()     file_write_and_wait_range()
```

图 10-4：页缓存同步

图例：

![Vector illustrations or tables on PDF page 831](../images/page-0831-vector-snapshot.png)

<!-- page: 832 -->

A

表示 A 是同步过程的入口点。

B

A

表示 B 是构成第 10.10 节中描述的实际回写过程的一部分的函数。

B

*注意，我们还包含了 generic_write_sync() 调用，我们在第 10-3 节中讨论过它。如果文件以指定同步选项打开（并且文件系统选择使用此通用库函数），则由 generic_file_write_iter() 调用它。我们在清单 10-14 中检查此函数。

```text
2861 /*
2862   * Sync the bytes written if this was a synchronous write.  Expect ki_pos
2863   * to already be updated for the write, and will return either the amount
2864   * of bytes passed in, or an error if syncing the file failed.
2865   */
2866 static inline ssize_t generic_write_sync(struct kiocb *iocb, ssize_t count)
2867 {
2868          if (iocb_is_dsync(iocb)) {
2869                  int ret = vfs_fsync_range(iocb->ki_filp,
2870                                  iocb->ki_pos - count, iocb->ki_pos - 1,
2871                                  (iocb->ki_flags & IOCB_SYNC) ? 0 : 1);
2872                  if (ret)
2873                          return ret;
2874           }
2875
2876          return count;
2877 }
Listing 10-14: include/linux/fs.h: generic_write_sync()
```

这最终将操作委托给 vfs_fsync_range()，我们在下面的清单 10-19 中对其进行描述。当由 struct kiocb 描述的迭代器被配置为同步时（由 iocb_is_dsync() 检查），将执行该操作。

## 10.7 sync

将页缓存同步到磁盘的最通用方法是通过 sync() 系统调用，大多数 Linux 用户通过 sync CLI 工具熟悉它，如果没有指定参数，该工具会调用此系统调用来执行通用文件系统同步。我们在清单 10-15 中检查 sync() 系统调用。

```text
111  SYSCALL_DEFINE0(sync)
112  {
113          ksys_sync();
```

![Vector illustrations or tables on PDF page 832](../images/page-0832-vector-snapshot.png)

<!-- page: 833 -->

```text
114          return 0;
115  }
Listing 10-15: fs/sync.c: sync() system call
```

### 这将操作的核心委托给 ksys_sync()，我们在清单 10-16 中对其进行检查。

注意，我们使用 enum wb_reason 枚举类型来跟踪回写的原因。我们在此通过 WB_REASON_SYNC 指示我们正在进行回写以执行同步。

```text
87  /*
88   * Sync everything. We start by waking flusher threads so that most of
89   * writeback runs on all devices in parallel. Then we sync all inodes reliably
90   * which effectively also waits for all flusher threads to finish doing
91   * writeback. At this point all data is on disk so metadata should be stable
92   * and we tell filesystems to sync their metadata via ->sync_fs() calls.
93   * Finally, we writeout all block devices because some filesystems (e.g. ext2)
94   * just write metadata (such as inodes or bitmaps) to block device page cache
95   * and do not sync it on their own in ->sync_fs().
96   */
97  void ksys_sync(void)
98  {
99          int nowait = 0, wait = 1;
100
101          wakeup_flusher_threads(WB_REASON_SYNC);
102          iterate_supers(sync_inodes_one_sb, NULL);
103          iterate_supers(sync_fs_one_sb, &nowait);
104          iterate_supers(sync_fs_one_sb, &wait);
105          sync_bdevs(false);
106          sync_bdevs(true);
107          if (unlikely(laptop_mode))
108                  laptop_sync_completion();
109  }
Listing 10-16: fs/sync.c: ksys_sync()
```

该函数通过流水线方式执行同步，首先确保为所有待处理的回写请求提交 I/O，然后同步每个 I/O 操作，并等待每个操作逐一完成。过程如下：

### 唤醒刷写线程 我们首先通过 wakeup_flusher_threads() 唤醒后台回写刷写内核线程。我们将在下文第 10.10 节中考察这些线程的行为。这应当会为所有脏 inode 提交 I/O 操作。

### 同步回写 遍历每个超级块，使用 iterate_supers() 执行遍历，并通过 sync_inodes_one_sb() 同步数据和文件系统元数据。这封装了对 sync_inodes_sb() 的调用，我们将在第 10.10 节和列表

<!-- page: 834 -->

### 10-39。这是实际执行同步回写的关键函数。

### 同步超级块元数据 确保超级块元数据已同步

该操作由超级块操作（在类型为 struct super_operations 的回调对象中提供）实现，具体指定于 struct super_block->s_op->sync_fs。此操作由 sync_fs_one_sb() 封装。由于这涉及文件系统元数据，我们不再详细探讨。

### 同步块设备 同步由文件系统I/O操作引发的

元数据写入（有关原始块设备文件系统的更多信息，请参见第 9.10.2 节）通过 sync_bdevs() 实现，这超出了本书的讨论范围。

### 笔记本模式处理 这是一种特殊模式，超出了

### 书。

## 10.8 syncfs

syncfs() 系统调用执行与 sync() 相同的任务，但它仅作用于包含指定文件的文件系统。syncfs() 系统调用封装了对 sync_filesystem() 的调用，该函数在清单 10-17 中进行了描述。

```text
25  /*
26   * Write out and wait upon all dirty data associated with this
27   * superblock.  Filesystem data as well as the underlying block
28   * device.  Takes the superblock lock.
29   */
30  int sync_filesystem(struct super_block *sb)
31  {
32          int ret = 0;
33
34           /*
35           * We need to be protected against the filesystem going from
36           * r/o to r/w or vice versa.
37            */
38          WARN_ON(!rwsem_is_locked(&sb->s_umount));
39
40           /*
41           * No point in syncing out anything if the filesystem is read-only.
42            */
43          if (sb_rdonly(sb))
44                  return 0;
45
46           /*
47           * Do the filesystem syncing work.  For simple filesystems
48           * writeback_inodes_sb(sb) just dirties buffers with inodes so we have
49           * to submit I/O for these buffers via sync_blockdev().  This also
50           * speeds up the wait == 1 case since in that case write_inode()
51           * methods call sync_dirty_buffer() and thus effectively write one
block
```

<!-- page: 835 -->

```text
52           * at a time.
53            */
54          writeback_inodes_sb(sb, WB_REASON_SYNC);
55          if (sb->s_op->sync_fs) {
56                  ret = sb->s_op->sync_fs(sb, 0);
57                  if (ret)
58                          return ret;
59           }
60          ret = sync_blockdev_nowait(sb->s_bdev);
61          if (ret)
62                  return ret;
63
64          sync_inodes_sb(sb);
65          if (sb->s_op->sync_fs) {
66                  ret = sb->s_op->sync_fs(sb, 1);
67                  if (ret)
68                          return ret;
69           }
70          return sync_blockdev(sb->s_bdev);
71  }
Listing 10-17: fs/sync.c: sync_filesystem()
```

仅当超级块为 read/write（这是理所当然的）时，此操作才会继续，该条件由 sb_rdonly() 进行检查。它遵循 ksys_sync() 所确立的模式，即在执行阻塞式回写之前先启动后台回写。

发起页簇回写 我们通过 writeback_inodes_sb）。此操作是异步执行的。参见清单 10-40 在 10.10 详见

发起超级块同步 与 ksys_sync() 中一样，超级块元数据同步通过 s_op->sync_fs 执行，但在此情况下不会等待该进程完成。

启动块设备同步。以原始数据形式直接写入块设备的文件系统元数据和数据，会存储在块设备文件系统中，详见第  节 9.10.2。 sync_blockdev_nowait() 函数封装了对 filemap_flush在块设备 inode 上调用 () 以触发该数据的异步回写。参见清单 10-68 在 10.10 详见

等待页簇回写 我们现在执行脏页簇的回写，并在 sync_inodes_sb() 中等待每个操作完成，如清单 10-39 和第 10.10 节所示。

等待超级块同步 我们再次调用 s_op->sync_fs()，仅指定应同步执行并等待每个操作完成。这会同步超级块元数据。

等待块设备同步 最后，我们通过 sync_blockdev() 等待挂载了描述该块设备的超级块的块设备文件系统的回写。这最终会调用

<!-- page: 836 -->

filemap_write_and_wait()，它针对整个地址范围调用 filemap_write_and_wait_range()。我们将在清单 10-71 和第 10.10 节中探讨此函数。

## 10.9 fsync

同步操作可以在文件级别以及通用或文件系统级别执行。这是通过 fsync() 或 fdatasync() 系统调用实现的，其内核实现分别为 fsync() 和 fdatasync()。

这两个函数最终都会调用 do_fsync()，如清单 10-18 所示，其中前者将 datasync 设置为 0（即 false），后者将其设置为 1（即 true）。这表明是否应该将文件系统元数据与数据页簇一起回写（前者的情况），或者不一起回写（后者的情况）。

```text
206  static int do_fsync(unsigned int fd, int datasync)
207  {
208          struct fd f = fdget(fd);
209          int ret = -EBADF;
210
211          if (f.file) {
212                  ret = vfs_fsync(f.file, datasync);
213                  fdput(f);
214           }
215          return ret;
216  }
Listing 10-18: fs/sync.c: do_fsync()
```

如果提供的 fd 有效，这会增加与之关联的 struct file 的引用计数，并将操作推迟给 vfs_fsync()，在此完成后降低引用计数并返回任何出现的错误。

vfs_fsync() 函数是 vfs_fsync_range() 的简单封装，它传递一个输入范围，指定应同步整个文件。我们在清单 10-19 中检查此函数（省略了超出范围的脏时间逻辑）。

```text
169  /**
170   * vfs_fsync_range - helper to sync a range of data & metadata to disk
171   * @file:               file to sync
172   * @start:              offset in bytes of the beginning of data range to sync
173   * @end:                offset in bytes of the end of data range (inclusive)
174   * @datasync:           perform only datasync
175   *
176   * Write back data in range @start..@end and metadata for @file to disk.  If
177   * @datasync is set only metadata needed to access modified file data is
178   * written.
179   */
180  int vfs_fsync_range(struct file *file, loff_t start, loff_t end, int datasync)
```

<!-- page: 837 -->

```text
181  {
182          struct inode *inode = file->f_mapping->host;
183
184          if (!file->f_op->fsync)
185                  return -EINVAL;
...
188          return file->f_op->fsync(file, start, end, datasync);
189  }
Listing 10-19: fs/sync.c: vfs_fsync_range()
```

这将 fsync 操作推迟给其 struct file_operations 回调对象中的 struct file->f_op->fsync 函数。

一如既往，文件系统可以按自己的选择实现各种功能，但通常它们会调用为此操作提供的库函数，即清单 ?? 中显示的 generic_file_fsync()。

```text
1140 /**
1141   * generic_file_fsync - generic fsync implementation for simple filesystems
1142   *                      with flush
1143   * @file:       file to synchronize
1144   * @start:      start offset in bytes
1145   * @end:        end offset in bytes (inclusive)
1146   * @datasync:   only synchronize essential metadata if true
1147   *
1148   */
1149
1150 int generic_file_fsync(struct file *file, loff_t start, loff_t end,
1151                         int datasync)
1152 {
1153          struct inode *inode = file->f_mapping->host;
1154          int err;
1155
1156          err = __generic_file_fsync(file, start, end, datasync);
1157          if (err)
1158                  return err;
1159          return blkdev_issue_flush(inode->i_sb->s_bdev);
1160 }
Listing 10-20: fs/libfs.c: generic_file_fsync()
```

这将操作的主要工作推迟给 __generic_file_fsync()，随后通过 blkdev_issue_flush() 在底层块设备上发出块设备刷新操作，如清单 9-134 所示，并在第 9.10.5 节中描述。我们在清单 10-21 中检查 __generic_file_fsync()。

```text
1096 /**
1097   * __generic_file_fsync - generic fsync implementation for simple filesystems
1098   *
```

<!-- page: 838 -->

```text
1099   * @file:       file to synchronize
1100   * @start:      start offset in bytes
1101   * @end:        end offset in bytes (inclusive)
1102   * @datasync:   only synchronize essential metadata if true
1103   *
1104   * This is a generic implementation of the fsync method for simple
1105   * filesystems which track all non-inode metadata in the buffers list
1106   * hanging off the address_space structure.
1107   */
1108 int __generic_file_fsync(struct file *file, loff_t start, loff_t end,
1109                                   int datasync)
1110 {
1111          struct inode *inode = file->f_mapping->host;
1112          int err;
1113          int ret;
1114
1115          err = file_write_and_wait_range(file, start, end);
1116          if (err)
1117                  return err;
1118
1119          inode_lock(inode);
1120          ret = sync_mapping_buffers(inode->i_mapping);
1121          if (!(inode->i_state & I_DIRTY_ALL))
1122                  goto out;
1123          if (datasync && !(inode->i_state & I_DIRTY_DATASYNC))
1124                  goto out;
1125
1126          err = sync_inode_metadata(inode, 1);
1127          if (ret == 0)
1128                  ret = err;
1129
1130 out:
1131          inode_unlock(inode);
1132          /* check and advance again to catch errors after syncing out buffers
*/
1133          err = file_check_and_advance_wb_err(file);
1134          if (ret == 0)
1135                  ret = err;
1136          return ret;
1137 }
Listing 10-21: fs/libfs.c: __generic_file_fsync()
```

### 这通过 file_write_and_wait_range() 执行写入，我们将在清单 10-74 和第 10.10 节中对其进行考察。

我们获取 inode 锁并提交任何未完成的 I/O 通过 sync_mapping_buffers，这超出了本书的范围。

<!-- page: 839 -->

现在我们已经获取了 inode 锁，接下来可以检查 inode 的当前状态，以确定是否通过 sync_inode_metadata() 回写 inode 特定的元数据——如果 inode 根本未处于脏状态，则无需回写；同样，如果用户未指定仅回写数据页（由 datasync 参数指定），我们也会执行回写。

我们还涵盖了这样一种边缘情况：调用者指定仅回写数据页，但 inode 仍被标记为数据页脏状态，此时将此类元数据回写到磁盘是合适的。

最后，我们获取操作过程中出现的任何错误，并通过 file_check_and_advance_wb_err() 将其返回给调用者。

## 10.10 回写到磁盘

执行最终回写到磁盘操作的代码路径如图 10-5 所示。

![Vector illustrations or tables on PDF page 839](../images/page-0839-vector-snapshot.png)

<!-- page: 840 -->

```text
do_writepages()
a_ops->writepages()
```

通常

```text
generic_writepages()
write_cache_pages()                clear_page_dirty_for_io()
__writepage()                   folio_clear_dirty_for_io()
```

将页簇标记为干净，并使

```text
a_ops->writepage()
```

映射变为只读

通常

```text
block_write_full_page()
```

异步 I/O 完成

```text
set_page_writeback()
__block_write_full_page()
end_page_writeback()
```

有关块级回写，请参阅第 9.10.4 节。

```text
folio_start_writeback()
folio_end_writeback()
__folio_start_writeback()
__folio_end_writeback()
Clear folio PG_writeback flag,
Clear PAGECACHE_TAG_WRITEBACK flag,
```

从

```text
i_sb->s_inodes_wb.
Set folio PG_writeback flag,
Clear PAGECACHE_TAG_DIRTY flag,
Set PAGECACHE_TAG_WRITEBACK flag,
Add inode to i_sb->s_inodes_wb.
```

中移除 inode

图 10-5：核心回写代码路径

数据最终写回磁盘主要有两种方式——由后台刷新线程定期执行，或通过刷新操作直接执行（有关如何通过系统调用执行此操作的详细信息，请参阅第 10.6 节）。

然而，从内核的角度来看，有一个更重要的区别——那些跨越文件系统、由后台刷新线程处理的操作（令人困惑的是，它同时涵盖了后台回写和通用同步），我们在第 10.11 节中对此进行了探讨；以及那些由文件同步产生的操作，我们在第 10.13 节中对此进行了探讨。

然而，两者都必须与块设备（BDI）脏页跟踪进行交互。回顾图 10-1，每个 BDI 都关联有一个或多个 struct bdi_writeback 对象，每个对象独立地表示待处理的

![Vector illustrations or tables on PDF page 840](../images/page-0840-vector-snapshot.png)

<!-- page: 841 -->

### 回写工作，可根据块设备当前的 I/O 带宽进行限速。

唯一会出现 struct bdi_writeback 对象数量多于 BDI 数量的情况，是利用内存 cgroup 进行回写时。这超出了本书的讨论范围。

我们在清单 10-22 中考察 struct bdi_writeback 类型，省略了超出范围的 cgroup 逻辑和脏页时间戳跟踪。

```text
83  /*
84   * Each wb (bdi_writeback) can perform writeback operations, is measured
85   * and throttled, independently.  Without cgroup writeback, each bdi
86   * (bdi_writeback) is served by its embedded bdi->wb.
...
104   */
105  struct bdi_writeback {
106          struct backing_dev_info *bdi;   /* our parent bdi */
107
108          unsigned long state;            /* Always use atomic bitops on this */
109          unsigned long last_old_flush;   /* last old data flush */
110
111          struct list_head b_dirty;       /* dirty inodes */
112          struct list_head b_io;          /* parked for writeback */
113          struct list_head b_more_io;     /* parked for more writeback */
...
115          spinlock_t list_lock;           /* protects the b_* lists */
116
117          atomic_t writeback_inodes;      /* number of inodes under writeback */
118          struct percpu_counter stat[NR_WB_STAT_ITEMS];
119
120          unsigned long bw_time_stamp;    /* last time write bw is updated */
121          unsigned long dirtied_stamp;
122          unsigned long written_stamp;    /* pages written at bw_time_stamp */
123          unsigned long write_bandwidth;  /* the estimated write bandwidth */
124          unsigned long avg_write_bandwidth; /* further smoothed write bw, > 0
*/
125
126           /*
127           * The base dirty throttle rate, re-calculated on every 200ms.
128           * All the bdi tasks' dirty rate will be curbed under it.
129           * @dirty_ratelimit tracks the estimated @balanced_dirty_ratelimit
130           * in small steps and is much more smooth/stable than the latter.
131            */
132          unsigned long dirty_ratelimit;
133          unsigned long balanced_dirty_ratelimit;
134
135          struct fprop_local_percpu completions;
136          int dirty_exceeded;
137          enum wb_reason start_all_reason;
```

<!-- page: 842 -->

```text
138
139          spinlock_t work_lock;           /* protects work_list & dwork
scheduling */
140          struct list_head work_list;
141          struct delayed_work dwork;      /* work item used for writeback */
142          struct delayed_work bw_dwork;   /* work item used for bandwidth
estimate */
143
144          unsigned long dirty_sleep;      /* last wait */
145
146          struct list_head bdi_node;      /* anchored at bdi->wb_list */
...
163  };
Listing 10-22: include/linux/backing-dev-defs.h: struct bdi_writeback
```

我们已在第 10.1 节中讨论过 b_dirty 列表，它是用于跟踪所有需要回写的脏 inode 的关键列表。

我们还维护大量统计数据，用于维持刷盘线程的行为，如第 ?? 节开头所述。我们将在稍后讨论后台回写时，以及在下文第 10.14 节中整体讨论脏页写入的平衡过程时，对此进行详细探讨。

后台回写的关键字段是 b_io 和 b_more_io，它们分别跟踪已立即安排回写的 inode，以及将在下一个后台刷新间隔内处理的 inode。有关后台回写过程的详细分析，请参阅第 10.11 节。

最终，回写是针对特定 inode 执行的，关于如何执行回写的详细信息通过 struct writeback_control 对象来表达（参见清单 10-24），位于 do_writepages() 中（参见清单 10-23）。

然而，当指定针对具有特定行为的脏 inode 子集的回写时（例如我们在后台回写（参见第 10.11 节）和同步（参见第 10.6 节）中所做的那样），我们需要仅使用 struct writeback_control 字段的一个子集来指定所需的回写行为。

这是通过 struct wb_writeback_work 类型实现的（我们将在第 10.11 节中对此进行探讨，参见清单 10-38），该类型最终被传入 wb_writeback()（参见同一节中的清单 10-55）。

除了第  节中描述的后台回写之外，当 10.11 需要执行（例如通过同步机制）时，这些操作在 struct bdi_writeback->work_list 字段中指定，并由 wb_do_writeback()（参见清单 10-50 在 10.11）当后台刷盘线程被唤醒时。

无论采用哪种路径，回写的实际过程都在 do_writepages() 中执行，如清单 10-23 所示。

```text
2457 int do_writepages(struct address_space *mapping, struct writeback_control *wbc
)
2458 {
```

<!-- page: 843 -->

```text
2459          int ret;
2460          struct bdi_writeback *wb;
2461
2462          if (wbc->nr_to_write <= 0)
2463                  return 0;
2464          wb = inode_to_wb_wbc(mapping->host, wbc);
2465          wb_bandwidth_estimate_start(wb);
2466          while (1) {
2467                  if (mapping->a_ops->writepages)
2468                          ret = mapping->a_ops->writepages(mapping, wbc);
2469                    else
2470                          ret = generic_writepages(mapping, wbc);
2471                  if ((ret != -ENOMEM) || (wbc->sync_mode != WB_SYNC_ALL))
2472                          break;
2473
2474                    /*
2475                   * Lacking an allocation context or the locality or writeback
2476                   * state of any of the inode's pages, throttle based on
2477                   * writeback activity on the local node. It's as good a
2478                   * guess as any.
2479                     */
2480                  reclaim_throttle(NODE_DATA(numa_node_id()),
2481                          VMSCAN_THROTTLE_WRITEBACK);
2482           }
2483           /*
2484           * Usually few pages are written by now from those we've just
submitted
2485           * but if there's constant writeback being submitted, this makes sure
2486           * writeback bandwidth is updated once in a while.
2487            */
2488          if (time_is_before_jiffies(READ_ONCE(wb->bw_time_stamp) +
2489                                     BANDWIDTH_INTERVAL))
2490                  wb_update_bandwidth(wb);
2491          return ret;
2492 }
Listing 10-23: mm/page-writeback.c: do_writepages()
```

我们首先使用 `inode_to_wb_wbc()` 获取与此 `struct address_space` 页缓存对象关联的 `struct bdi_writeback` 对象。

我们使用每 CPU 统计信息来维护回写带宽的估计值，这些统计信息记录了脏页和已写入基础页的数量，并维护在 `struct bdi_writeback->stat` 数组中。

在回写之前，我们通过 `wb_bandwidth_estimate_start()` 将当前的脏页和已写入基础页设置到 `dirtied_stamp` 和 `written_stamp` 字段中，并设置最后更新时间戳字段 `bw_time_stamp`。

### 然后我们进入一个循环，其中实际的写操作被委托给 `struct address_space->a_ops->writepages` 处理程序（来自页缓存条目的 `struct address_space_operations` 回调对象），或者如果文件系统未指定该处理程序，则委托给 `generic_writepages()`。

<!-- page: 844 -->

### 仅当 `writepages` 操作因内存不足而失败，且 `struct writeback_control` 指定的同步模式设置为 `WB_SYNC_ALL`（即表示调用者期望操作在返回时已完成）时，循环才会继续。

在这种情况下，`reclaim_throttle()` 会调整内存回收行为以考虑此场景（有关此操作的更多详细信息，请参阅内存回收章节）。

最后，如果我们在带宽间隔 `BANDWIDTH_INTERVAL`（硬编码为 200ms）内，我们通过 `wb_update_bandwidth()` 更新带宽统计信息。

无论使用 `generic_writepages()` 还是文件系统提供的回调，普通文件系统都会调用清单 10-25 中显示的 `write_cache_pages()`，并传入一个函数类型为 `writepage_t` 的回调，即 `writepage(struct page *page, struct writeback_control *wbc, void *data)`，该回调用于写入每个页。

在检查 `write_cache_pages()` 之前，让我们先查看清单 10-24 中的 `struct writeback_control`（省略了作用域外的 cgroup 和交换空间插桩逻辑）。

```text
45  /*
46   * A control structure which tells the writeback code what to do.  These are
47   * always on the stack, and hence need no locking.  They are always
initialised
48   * in a manner such that unspecified fields are set to zero.
49   */
50  struct writeback_control {
51          long nr_to_write;               /* Write this many pages, and
decrement
52                                             this for each page written */
53          long pages_skipped;             /* Pages which were not written */
54
55           /*
56           * For a_ops->writepages(): if start or end are non-zero then this is
57           * a hint that the filesystem need only write out the pages inside
that
58           * byterange.  The byte at `end' is included in the writeout request.
59            */
60          loff_t range_start;
61          loff_t range_end;
62
63          enum writeback_sync_modes sync_mode;
64
65          unsigned for_kupdate:1;         /* A kupdate writeback */
66          unsigned for_background:1;      /* A background writeback */
67          unsigned tagged_writepages:1;   /* tag-and-write to avoid livelock */
68          unsigned for_reclaim:1;         /* Invoked from the page allocator */
69          unsigned range_cyclic:1;        /* range_start is cyclic */
70          unsigned for_sync:1;            /* sync(2) WB_SYNC_ALL writeback */
```

<!-- page: 845 -->

```text
71          unsigned unpinned_fscache_wb:1; /* Cleared I_PINNING_FSCACHE_WB */
...
102  };
Listing 10-24: include/linux/writeback.h: struct writeback_control
```

检查每个字段：

`nr_to_write` 要写入的页的数量，或者如果应该写入所有脏页，则为 `LONG_MAX`。如果同步模式设置为 `WB_SYNC_NONE` 以外的任何值（即如果每次回写都需要同步），则忽略此字段。

`pages_skipped` 在回写操作过程中累积的未能写入的页的数量。

`range_start` 要写入的范围的起始位置，或者如果应该写入 inode 中的所有脏页，则为 0。

`range_end` 范围的包含性结束位置，或者如果应该写入 inode 中的所有脏页，则为 `LLONG_MAX`。

`sync_mode` 指示内核是否应该等待每次写入。此字段的类型为 `enum writeback_sync_modes`。如果设置为 `WB_SYNC_NONE`，则不执行同步；否则，如果设置为 `WB_SYNC_ALL`，内核将在每次回写后等待。

`for_kupdate` 位标志，指示这是一个普通的后台刷新，定期回写早于 `vm.dirty_expire_centisecs` 的 inode。参见第 10.11 节。

`for_background` 位标志，指示脏页与可用内存之间的比率已超过 `vm.dirty_background_ratio`，或者脏字节总数已超过 `vm.dirty_background_bytes`，因此需要回写直到此问题得到解决。

`tagged_writepages` 位字段，用于避免活锁情况，即页被标记为脏的速度快于我们回写它们的速度。这会导致 `struct address_space->i_pages` xarray 中所有标记为 `PAGECACHE_TAG_DIRTY` 的条目都被标记为 `PAGECACHE_TAG_TOWRITE`，并且 `write_cache_pages()` 查找这些条目而不是标记为脏的页。

`for_reclaim` 位字段，指示回写是由 `pageout()` 中的内存回收触发的。有关更多详细信息，请参阅内存回收章节。

`range_cyclic` 位字段，指示我们不是在 `range_start` 和 `range_end` 中指定扫描范围，而是在 `struct address_space` 内的整个页范围内循环操作，使用其 `writeback_index` 字段存储下一个要回写的页的偏移量。

`for_sync` 位字段，指示正在执行完全同步。在作为后台回写过程的一部分通过 `queue_io()` 排队 I/O 时，如果设置了此标志，则不考虑过期时间。此外，`__writeback_single_inode()` 不会等待写入完成，因为调用函数会单独处理此问题。这在 `sync_inodes_sb()` 中设置，并指示用户已调用 `sync()` 系统调用。

<!-- page: 846 -->

### unpinned_fscache_wb 指示底层页簇被文件系统固定。

### 此内容不在本书讨论范围内。

现在我们已经检查了 struct writeback_control 类型，我们可以检查它如何在 write_cache_pages() 中用于回写，如清单 10-25 所示（省略了超出范围的跟踪逻辑）。

```text
2250 /**
2251   * write_cache_pages - walk the list of dirty pages of the given address space
and write all of them.
2252   * @mapping: address space structure to write
2253   * @wbc: subtract the number of written pages from *@wbc->nr_to_write
2254   * @writepage: function called for each page
2255   * @data: data passed to writepage function
2256   *
2257   * If a page is already under I/O, write_cache_pages() skips it, even
2258   * if it's dirty.  This is desirable behaviour for memory-cleaning writeback,
2259   * but it is INCORRECT for data-integrity system calls such as fsync().  fsync
()
2260   * and msync() need to guarantee that all the data which was dirty at the time
2261   * the call was made get new I/O started against them.  If wbc->sync_mode is
2262   * WB_SYNC_ALL then we were called for data integrity and we must wait for
2263   * existing IO to complete.
2264   *
2265   * To avoid livelocks (when other process dirties new pages), we first tag
2266   * pages which should be written back with TOWRITE tag and only then start
2267   * writing them. For data-integrity sync we have to be careful so that we do
2268   * not miss some pages (e.g., because some other process has cleared TOWRITE
2269   * tag we set). The rule we follow is that TOWRITE tag can be cleared only
2270   * by the process clearing the DIRTY tag (and submitting the page for IO).
2271   *
2272   * To avoid deadlocks between range_cyclic writeback and callers that hold
2273   * pages in PageWriteback to aggregate IO until write_cache_pages() returns,
2274   * we do not loop back to the start of the file. Doing so causes a page
2275   * lock/page writeback access order inversion - we should only ever lock
2276   * multiple pages in ascending page->index order, and looping back to the
start
2277   * of the file violates that rule and causes deadlocks.
2278   *
2279   * Return: %0 on success, negative error code otherwise
2280   */
2281 int write_cache_pages(struct address_space *mapping,
2282                        struct writeback_control *wbc, writepage_t writepage,
2283                        void *data)
2284 {
2285          int ret = 0;
```

<!-- page: 847 -->

```text
2286          int done = 0;
2287          int error;
2288          struct pagevec pvec;
2289          int nr_pages;
2290          pgoff_t index;
2291          pgoff_t end;            /* Inclusive */
2292          pgoff_t done_index;
2293          int range_whole = 0;
2294          xa_mark_t tag;
2295
2296          pagevec_init(&pvec);
2297          if (wbc->range_cyclic) {
2298                  index = mapping->writeback_index; /* prev offset */
2299                  end = -1;
2300          } else {
2301                  index = wbc->range_start >> PAGE_SHIFT;
2302                  end = wbc->range_end >> PAGE_SHIFT;
2303                  if (wbc->range_start == 0 && wbc->range_end == LLONG_MAX)
2304                          range_whole = 1;
2305           }
2306          if (wbc->sync_mode == WB_SYNC_ALL || wbc->tagged_writepages) {
2307                  tag_pages_for_writeback(mapping, index, end);
2308                  tag = PAGECACHE_TAG_TOWRITE;
2309          } else {
2310                  tag = PAGECACHE_TAG_DIRTY;
2311           }
2312          done_index = index;
Listing 10-25: mm/page-writeback.c: write_cache_pages() initialisation
```

请注意，该函数通过 data 参数接收一个 void * 字段，其中包含用户定义的数据，执行此函数自定义调用的文件系统可以使用该数据将值传递到 writepage 函数。在 generic_writepages() 中，struct address_space mapping 对象被放置在该字段中。

该函数利用 struct pagevec 类型对页的批次进行操作。这是 struct folio_batch 类型的遗留版本（有关该类型的更多详细信息，请参阅第 11.7 节），除了存储 struct page 对象而不是 struct folio 对象外，其行为完全相同。我们通过 pagevec_init() 对其进行初始化，它包含最多 PAGEVEC_SIZE（硬编码为 15）个页。

然后，我们分别在 index 和 end 中设置我们要探索的范围的起始页索引和结束页索引（注意 end 是一个包含边界）。

如果操作是循环的，我们使用 struct address_space->writeback_index 来获取最后成功写入的页索引，并将 unsigned long end 对象设置为 -1，该值会被转换为该类型能表示的最大值，表示我们应该检查整个范围。

### 在非循环模式下，我们使用 struct writeback_control 参数的 range_start 和 range_end 字段来确定要跨越哪些页索引，

<!-- page: 848 -->

### 如果这意味着扫描整个页缓存对象，则将 range_whole 设置为 true。

最后，我们确定如何识别用于回写的脏页——如果设置了 struct writeback_control->tagged_writepages，或者要执行完全同步（这将很慢，因为我们要等待每次写出完成），我们会立即更新所有当前处于脏状态的页簇，通过 tag_pages_for_writeback() 设置 PAGECACHE_TAG_TOWRITE xarray 标签，并将 tag 设置为我们应该查找的那个标签。

### 如前所述，我们这样做是为了避免活锁，即进程弄脏页面的速度比我们能回写的速度更快。

### 接下来，我们在清单 10-26 中检查此函数的核心循环。

```text
2313          while (!done && (index <= end)) {
2314                  int i;
2315
2316                  nr_pages = pagevec_lookup_range_tag(&pvec, mapping, &index,
end,
2317                                     tag);
2318                  if (nr_pages == 0)
2319                          break;
2320
2321                  for (i = 0; i < nr_pages; i++) {
2322                          struct page *page = pvec.pages[i];
2323
2324                          done_index = page->index;
2325
2326                          lock_page(page);
2327
2328                            /*
2329                           * Page truncated or invalidated. We can freely skip
it
2330                           * then, even for data integrity operations: the page
2331                           * has disappeared concurrently, so there could be no
2332                           * real expectation of this data integrity operation
2333                           * even if there is now a new, dirty page at the same
2334                           * pagecache address.
2335                              */
2336                          if (unlikely(page->mapping != mapping)) {
2337 continue_unlock:
2338                                  unlock_page(page);
2339                                  continue;
2340                            }
2341
2342                          if (!PageDirty(page)) {
2343                                  /* someone wrote it for us */
2344                                  goto continue_unlock;
2345                            }
2346
```

<!-- page: 849 -->

```text
2347                          if (PageWriteback(page)) {
2348                                  if (wbc->sync_mode != WB_SYNC_NONE)
2349                                          wait_on_page_writeback(page);
2350                                     else
2351                                          goto continue_unlock;
2352                            }
2353
2354                          BUG_ON(PageWriteback(page));
2355                          if (!clear_page_dirty_for_io(page))
2356                                  goto continue_unlock;
...
2359                          error = (*writepage)(page, wbc, data);
2360                          if (unlikely(error)) {
2361                                     /*
2362                                   * Handle errors according to the type of
2363                                   * writeback. There's no need to continue for
2364                                   * background writeback. Just push done_index
2365                                   * past this page so media errors won't choke
2366                                   * writeout for the entire file. For integrity
2367                                   * writeback, we must process the entire dirty
2368                                   * set regardless of errors because the fs may
2369                                   * still have state to clear for each page. In
2370                                   * that case we continue processing and return
2371                                   * the first error.
2372                                      */
2373                                  if (error == AOP_WRITEPAGE_ACTIVATE) {
2374                                          unlock_page(page);
2375                                          error = 0;
2376                                  } else if (wbc->sync_mode != WB_SYNC_ALL) {
2377                                          ret = error;
2378                                          done_index = page->index + 1;
2379                                          done = 1;
2380                                          break;
2381                                     }
2382                                  if (!ret)
2383                                          ret = error;
2384                            }
2385
2386                            /*
2387                           * We stop writing back only if we are not doing
2388                           * integrity sync. In case of integrity sync we have
to
2389                           * keep going until we have written all the pages
2390                           * we tagged for writeback prior to entering this loop
.
2391                              */
2392                          if (--wbc->nr_to_write <= 0 &&
```

<!-- page: 850 -->

```text
2393                              wbc->sync_mode == WB_SYNC_NONE) {
2394                                  done = 1;
2395                                  break;
2396                            }
2397                    }
2398                  pagevec_release(&pvec);
2399                  cond_resched();
2400           }
Listing 10-26: mm/page-writeback.c: write_cache_pages() main loop
```

这首先通过 pagevec_lookup_range_tag() 在指定范围内查找页缓存条目，该函数封装了对 find_get_pages_range_tag() 的调用，后者通过 find_get_entry() 检索带有指定标签的页，如清单 9-41 和第 9.5.1 节所示，并将 index 设置为下一次搜索应开始的下界。

如果没有检索到任何页，我们退出循环；否则，我们遍历每个检索到的页，并在过程中对它们加锁。我们执行典型的检查，因为在加锁之前，页可能已被截断（我们检查的 struct page 可能已被用于其他目的），通过确保 struct page->mapping 等于预期的页缓存映射来验证。如果不相等，我们解锁该页并继续处理下一个页。

请注意，由于我们已经更新了 index 字段，我们在 done_index 字段中跟踪最后完成的页索引。

我们即将将页簇标记为回写干净状态，因此如果它当前已被标记为干净，说明写入已由其他人执行，我们可以简单地跳到下一个页。

同样，如果页簇被标记了回写标志（该标志在 writepage 提交后由块 I/O 逻辑设置），则意味着有一个并行的回写正在进行。

然而，页簇在回写操作中途被重新弄脏是可能的，因此我们必须正确处理这种情况。

如果这是一个同步操作，我们通过 wait_on_page_writeback() 等待其完成（有关等待页簇的更多详细信息，请参阅第 9.11 节），因为我们需要确保该操作已成功完成。否则，我们简单地继续处理下一个页，并依赖新弄脏的页在过期时被回写。

在进行健全性检查以确保页不再具有回写标志后，我们进入操作中最关键的部分之一。为了维护第 10.1 节中描述的脏页跟踪，在清除页簇的脏标志之前，我们必须将所有正在被写入的已映射页的页映射标记为只读，一旦回写开始。

这样，如果在此期间发生文件写入或文件支持的缺页异常，我们会重新弄脏该页簇，并在稍后的时间点正确标记其用于回写。这是通过 clear_page_dirty_for_io() 实现的，该函数封装了 folio_clear_dirty_for_io()，我们将在清单 10-30 中很快详细探讨。

**注意** 当发生缺页异常时，大多数现代文件系统和块设备不会等待正在回写的页簇完成。相反，它们依赖于这样一个事实，即任何

<!-- page: 851 -->

对页簇的后续写入将导致其被标记为脏页，从而在稍后再次被回写。这意味着不幸的竞争条件可能导致撕裂写入（torn writes），即可观察到的数据损坏。我们在第 10.12 节和清单 10-7 中结合缺页异常讨论过这一点，但这同样适用于 write() 操作。

请注意，在缺页异常时，会调用 folio_wait_stable()（参见清单 10-7）以检查文件系统或块设备是否需要在 filemap_page_mkwrite() 中等待回写，并且在 write() 调用时也会通过 grab_cache_page_write_begin() 进行检查（参见清单 10-5）。

这使得在 folio_clear_dirty_for_io() 中对要写入的页簇进行正确的“清理”变得至关重要。缺页异常和 write() 操作将被阻止干扰此操作，直到该操作完成，因为此操作受页簇锁（folio lock）保护。

如果我们无法将页簇标记为 I/O 干净状态（例如，如果它已经被标记为脏页），那么我们就简单地继续处理下一个页簇。

否则，我们调用传入的 writepage 函数来执行底层的页回写。这当然因文件系统而异，并在块级别操作。常用于此操作的函数是 __mpage_writepage()，但对此的讨论超出了本书的范围。我们将 struct writeback_control 状态传递给此函数，以便它知道如何处理指定的同步要求。

请注意，重要的是，传递给 writepage() 的页在传递时是加锁的，但一旦操作完成就会解锁，除非返回值为 AOP_WRITEPAGE_ACTIVATE 的特定错误情况。这表明页回写已完成，这实际上不是错误，而是表明页已加锁且必须由我们解锁。

无论 writepage() 回调的实现如何，该函数最终都会在回写开始时调用 folio_start_writeback()（后者封装了 __folio_start_writeback()），如果尚未设置，则设置页簇回写标志，并在页缓存对象的 xarray 中的相关条目中标记该标签。详情请参见清单 10-28。

同样，当 I/O 操作完成时，会调用 folio_end_writeback()，进而调用 __folio_end_writeback()（参见清单 10-29），该函数清除页簇的回写标志及其 xarray 中的标签。

接下来是一些相当脆弱的错误处理。正如注释所建议的那样，在必须同步写入（“完整性回写”情况）以外的情况下，我们可以简单地中止回写并返回错误。

然而，在同步写入的情况下，我们只是记录第一个错误并继续执行。

最后，如果我们已达到或超过指定的 struct writeback_control->nr_to_write 限制且未进行同步，则我们已完成并可以中止操作。

循环完成后，我们处理一些循环范围边缘情况，如清单 10-27 所示。

```text
2402           /*
2403           * If we hit the last page and there is more work to be done: wrap
```

<!-- page: 852 -->

```text
2404           * back the index back to the start of the file for the next
2405           * time we are called.
2406            */
2407          if (wbc->range_cyclic && !done)
2408                  done_index = 0;
2409          if (wbc->range_cyclic || (range_whole && wbc->nr_to_write > 0))
2410                  mapping->writeback_index = done_index;
2411
2412          return ret;
2413 }
Listing 10-27: mm/page-writeback.c: write_cache_pages() cyclic edge cases
```

如果范围是循环的，且我们无法处理所有脏页（例如，如果 struct writeback_control->nr_pages 被设置为扫描整个文件且未发生错误），我们将索引重置为从 struct address_space->writeback_index 中页缓存条目的开头开始，以便在下一次循环时使用。

如果范围是循环的，且指定了 struct writeback_control->nr_pages，并且处理了该数量的页，我们将 struct address_space->writeback_index 设置为应恢复回写的下一个索引。

最后，我们有非循环回写的边缘情况，但需要回写页缓存条目的整个范围，而仍有页待写入（或指定了无限数量的页要写入），在这种情况下，我们也设置此偏移量，以便循环写入可以从上次停止的地方继续。

通过这样做，我们避免了页缓存条目开头的页簇不断被弄脏并回写，而后续页簇未被回写的情况。

我们在清单 10-28 中检查 __folio_start_writeback()，省略了统计更新、超出范围的 cgroup 逻辑以及分散该函数核心内容的细节。

```text
2955 bool __folio_start_writeback(struct folio *folio, bool keep_write)
2956 {
2957          long nr = folio_nr_pages(folio);
2958          struct address_space *mapping = folio_mapping(folio);
2959          bool ret;
2960          int access_ret;
...
2964                  XA_STATE(xas, &mapping->i_pages, folio_index(folio));
2965                  struct inode *inode = mapping->host;
2966                  struct backing_dev_info *bdi = inode_to_bdi(inode);
2967                  unsigned long flags;
2968
2969                  xas_lock_irqsave(&xas, flags);
2970                  xas_load(&xas);
2971                  ret = folio_test_set_writeback(folio);
```

<!-- page: 853 -->

```text
2972                  if (!ret) {
2973                          bool on_wblist;
2974
2975                          on_wblist = mapping_tagged(mapping,
2976                                                     PAGECACHE_TAG_WRITEBACK);
2977
2978                          xas_set_mark(&xas, PAGECACHE_TAG_WRITEBACK);
...
2992                          if (mapping->host && !on_wblist)
2993                                  sb_mark_inode_writeback(mapping->host);
2994                    }
2995                  if (!folio_test_dirty(folio))
2996                          xas_clear_mark(&xas, PAGECACHE_TAG_DIRTY);
2997                  if (!keep_write)
2998                          xas_clear_mark(&xas, PAGECACHE_TAG_TOWRITE);
2999                  xas_unlock_irqrestore(&xas, flags);
...
3015          return ret;
3016 }
Listing 10-28: mm/page-writeback.c: __folio_start_writeback()
```

如果尚未设置，这将设置页簇的回写标志，并在相关的 xarray 条目中将其标记为 PAGECACHE_TAG_WRITEBACK，清除任何现有标志以表明 I/O 已提交。

除了特定于 ext4 文件系统的边缘情况外，keep_write 标志将为 false，因此任何现有的 PAGECACHE_TAG_TOWRITE 也将被清除该标记（有关如何利用此功能的详细信息，请参见清单 10-25 中关于 write_cache_pages() 的讨论）。

它还针对映射中的第一个回写页簇调用 sb_mark_inode_writeback()，这将 inode 放置在超级块的回写列表 struct super_block->i_wb_list 上。当回写操作完成时，这将被反转。

当回写完成时，将调用 folio_end_writeback()（最有可能通过 page_endio()，参见页缓存章节中的清单 9-58），在执行一些超出本章范围的内存回收特定逻辑之前，调用清单 10-29 中显示的 __folio_end_writeback()，然后通过清单 9-145 中显示的 folio_wake() 唤醒任何等待回写的实体，如第 9.11 节所示。同样，我们省略无关细节，以关注其核心功能。

```text
2910 bool __folio_end_writeback(struct folio *folio)
2911 {
2912          long nr = folio_nr_pages(folio);
2913          struct address_space *mapping = folio_mapping(folio);
2914          bool ret;
...
2918                  struct inode *inode = mapping->host;
2919                  struct backing_dev_info *bdi = inode_to_bdi(inode);
```

<!-- page: 854 -->

```text
2920                  unsigned long flags;
2921
2922                  xa_lock_irqsave(&mapping->i_pages, flags);
2923                  ret = folio_test_clear_writeback(folio);
2924                  if (ret) {
2925                          __xa_clear_mark(&mapping->i_pages, folio_index(folio),
2926                                                  PAGECACHE_TAG_WRITEBACK);
...
2932                                  if (!mapping_tagged(mapping,
2933                                                      PAGECACHE_TAG_WRITEBACK))
2934                                          wb_inode_writeback_end(wb);
...
2936                    }
2937
2938                  if (mapping->host && !mapping_tagged(mapping,
2939                                                       PAGECACHE_TAG_WRITEBACK))
2940                          sb_clear_inode_writeback(mapping->host);
2941
2942                  xa_unlock_irqrestore(&mapping->i_pages, flags);
...
2952          return ret;
2953 }
Listing 10-29: mm/page-writeback.c: __folio_end_writeback()
```

这大致是 __folio_start_writeback() 的逆过程，用于清除页簇的回写标志并移除 xarray 标签。有两个重要的注意点——如果这是最后一个清除其标签的页簇，则会执行两项额外任务——通过 wb_inode_writeback_end() 调度一个工作线程来更新 struct bdi_writeback 对象中的带宽估计值（有关这些值如何使用的更多细节，请参阅第 10.14 节），并且 sb_clear_inode_writeback() 会将包含该 inode 的超级块从超级块的回写列表 block’s writeback list, struct super_block->i_wb_list 中移除。

最后，我们检查清单 10-30 中的关键函数 folio_clear_dirty_for_io()，其中省略了关于统计信息更新和调试检查的次要逻辑。

```text
2812 /*
2813   * Clear a folio's dirty flag, while caring for dirty memory accounting.
2814   * Returns true if the folio was previously dirty.
2815   *
2816   * This is for preparing to put the folio under writeout.  We leave
2817   * the folio tagged as dirty in the xarray so that a concurrent
2818   * write-for-sync can discover it via a PAGECACHE_TAG_DIRTY walk.
2819   * The ->writepage implementation will run either folio_start_writeback()
2820   * or folio_mark_dirty(), at which stage we bring the folio's dirty flag
2821   * and xarray dirty tag back into sync.
2822   *
2823   * This incoherency between the folio's dirty flag and xarray tag is
2824   * unfortunate, but it only exists while the folio is locked.
```

<!-- page: 855 -->

```text
2825   */
2826 bool folio_clear_dirty_for_io(struct folio *folio)
2827 {
2828          struct address_space *mapping = folio_mapping(folio);
2829          bool ret = false;
...
2833          if (mapping && mapping_can_writeback(mapping)) {
2834                  struct inode *inode = mapping->host;
2835                  struct bdi_writeback *wb;
...
2838                    /*
2839                   * Yes, Virginia, this is indeed insane.
2840                     *
2841                   * We use this sequence to make sure that
2842                   *  (a) we account for dirty stats properly
2843                   *  (b) we tell the low-level filesystem to
2844                   *      mark the whole folio dirty if it was
2845                   *      dirty in a pagetable. Only to then
2846                   *  (c) clean the folio again and return 1 to
2847                   *      cause the writeback.
2848                     *
2849                   * This way we avoid all nasty races with the
2850                   * dirty bit in multiple places and clearing
2851                   * them concurrently from different threads.
2852                     *
2853                   * Note! Normally the "folio_mark_dirty(folio)"
2854                   * has no effect on the actual dirty bit - since
2855                   * that will already usually be set. But we
2856                   * need the side effects, and it can help us
2857                   * avoid races.
2858                     *
2859                   * We basically use the folio "master dirty bit"
2860                   * as a serialization point for all the different
2861                   * threads doing their things.
2862                     */
2863                  if (folio_mkclean(folio))
2864                          folio_mark_dirty(folio);
2865                    /*
2866                   * We carefully synchronise fault handlers against
2867                   * installing a dirty pte and marking the folio dirty
2868                   * at this point.  We do this by having them hold the
2869                   * page lock while dirtying the folio, and folios are
2870                   * always locked coming in here, so we get the desired
2871                   * exclusion.
2872                     */
...
2874                  if (folio_test_clear_dirty(folio)) {
```

<!-- page: 856 -->

```text
...
2879                          ret = true;
2880                    }
...
2882                  return ret;
2883           }
2884          return folio_test_clear_dirty(folio);
2885 }
Listing 10-30: mm/page-writeback.c: folio_clear_dirty_for_io()
```

该函数首先通过 mapping_can_writeback() 检查 struct address_space 页缓存对象是否具备回写能力，该函数根据底层的 BDI 来确定这一点。

如果不具备回写能力，则操作很简单，我们使用 folio_test_clear_dirty() 检查页簇是否被标记为脏，如果是，则简单地清除该标志并返回，指示我们已执行此操作。

正如从色彩丰富的注释中可以判断的那样，回写情况要复杂得多。

我们执行了该函数最关键的任务，即使用反向映射通过 folio_mkclean() 将所有指向该页簇的页映射标记为只读，该函数返回被标记为只读的页表映射数量。有关如何实现此操作的详细信息，请参阅第 7 章关于反向映射的内容。

在此时点，任何对该页簇内存映射的写入操作都会导致缺页异常，从而重新将该页簇标记为脏。当 folio_clear_dirty_for_io() 函数正在执行时，这种情况不会发生，因为此时持有页簇锁，而缺页异常也会获取此锁，因此我们在此进行串行化（有关缺页异常中脏页跟踪的更多信息，请参阅第 10.12 节）。

通过 write() 进行的写入是安全的，因为这些操作始终正确地将被写入的页簇标记为脏（有关 write() 操作中脏页跟踪的详细信息，请参阅第 10.12 节）。

这提供了一个保证，即对该页簇的任何进一步写入都会导致这些写入被正确计为将该页簇标记为脏，并导致后续的回写。这对于回写的正确运行至关重要，因为它消除了回写竞争条件导致写入被“遗漏”的可能性。

然而，正如注释所暗示的那样，在确保所有状态正确串行化以及统计信息正确更新方面存在一些细微之处。在 folio_mkclean() 执行的页表映射清理将至少一个映射标记为干净之后，会调用 folio_mark_dirty() 函数（请参阅第 10.12 节和清单 10-8）。

这串行化了多个线程并发清除页簇脏标志之间可能存在的竞争条件，并确保页簇处于正确的脏状态以被回写处理。

完成此操作后，我们可以简单地调用 folio_test_clear_dirty() 来清除页簇脏标志并开始回写，前提是此时没有其他线程已经清除了该页簇。

<!-- page: 857 -->

正如注释所述，我们在缺页异常时持有页簇锁这一事实，防止了安装脏页表项与将页簇翻转为脏状态之间的竞争条件。

## 10.11 文件系统与后台回写

当页簇在文件系统中被弄脏时，我们必须跟踪哪些页簇和 inode 是脏的，以便稍后可以将它们回写。这是通过将脏页簇存储在 struct bdi_writeback 和 struct address_space->i_pages xarray 中来实现的，如第 10.12 节所述。

这是内核中大多数回写的执行方式，包括周期性后台回写以及通过 sync() 和 syncfs() 系统调用进行文件系统同步，如第 10.6 节所述。

这一规则的例外是通过例如 fsync() 进行文件同步，它直接调用针对单个文件的回写。我们将在第 10.13 节中探讨这一点。

我们在图 10-6 中考察文件系统回写过程是如何发生的。

计划在 vm.dirty_writeback_centisecs 间隔时执行。

...

```text
bdi_wq
bdi_writeback
Each bdi_writeback
```

在

```text
bdi_wq using its dwork
```

字段中调度工作。

```text
dwork
b_io
b_dirty
Move from b_dirty to b_io
via queue_io()
inode
inode
inode
inode
```

...

...

```text
i_io_list
i_io_list
i_io_list
i_io_list
Older than vm.dirty_expire_centisecs
```

图 10-6：文件系统回写

文件系统级别的回写过程是通过工作队列（work queue）完成的，工作队列是一种内核 API，它抽象了在 内核线程中执行一系列任务的能力。

```text
All struct bdi_writeback objects share the same struct workqueue_struct
work queue object, bdi_wq.
```

**注意** 工作队列是内核异步执行工作并在进程上下文中使用内核管理的线程池的一种通用机制。

![Vector illustrations or tables on PDF page 857](../images/page-0857-vector-snapshot.png)

<!-- page: 858 -->

### bdi_wq 工作队列在 default_bdi_init() 中初始化，如清单 10-31 所示。

```text
234  static int __init default_bdi_init(void)
235  {
236          bdi_wq = alloc_workqueue("writeback", WQ_MEM_RECLAIM | WQ_UNBOUND |
237                                   WQ_SYSFS, 0);
238          if (!bdi_wq)
239                  return -ENOMEM;
240          return 0;
241  }
Listing 10-31: mm/backing-dev.c: default_bdi_init()
```

此函数通过 alloc_workqueue() 分配一个工作队列，值得注意的是设置了 WQ_UNBOUND 以指示工作可以在任何核心上调度，并设置了 WQ_MEM_RECLAIM 以指示该工作队列可能在内存回收过程中使用，因此可能在极低内存条件下运行。

在任何页簇被弄脏之前，此队列是空的。然而，当在 __mark_inode_dirty() 中弄脏一个页簇时（参见第 10.1 节中的清单 10-2），我们会检查关联的 struct bdi_writeback 是否有任何附着的脏页簇。如果没有，则通过 wb_wakeup_delayed() 将 struct bdi_writeback->dwork 中的 struct delayed_work 任务入队到 bdi_wq，如清单 10-32 所示。

我们通过 wb_io_lists_populated() 跟踪 struct bdi_writeback 是否有相关的脏页簇，该函数在 wb_has_dirty_io() 中检查此条件，而 wb_has_dirty_io() 检查 struct bdi_writeback->status 字段是否设置了 WB_has_dirty_io 位。如果此位之前不存在，则在此处立即设置，并在没有剩余脏页簇时由 wb_io_lists_depopulated() 清除。

因此，当块设备没有脏页簇时，实际上不会执行任何回写工作，换句话说，只有当有工作要做时，工作队列任务才会被“唤醒”。

```text
244  /*
245   * This function is used when the first inode for this wb is marked dirty. It
246   * wakes-up the corresponding bdi thread which should then take care of the
247   * periodic background write-out of dirty inodes. Since the write-out would
248   * starts only 'dirty_writeback_interval' centisecs from now anyway, we just
249   * set up a timer which wakes the bdi thread up later.
250   *
251   * Note, we wouldn't bother setting up the timer, but this function is on the
252   * fast-path (used by '__mark_inode_dirty()'), so we save few context switches
253   * by delaying the wake-up.
254   *
255   * We have to be careful not to postpone flush work if it is scheduled for
256   * earlier. Thus we use queue_delayed_work().
257   */
```

<!-- page: 859 -->

```text
258  void wb_wakeup_delayed(struct bdi_writeback *wb)
259  {
260          unsigned long timeout;
261
262          timeout = msecs_to_jiffies(dirty_writeback_interval * 10);
263          spin_lock_irq(&wb->work_lock);
264          if (test_bit(WB_registered, &wb->state))
265                  queue_delayed_work(bdi_wq, &wb->dwork, timeout);
266          spin_unlock_irq(&wb->work_lock);
267  }
Listing 10-32: mm/backing-dev.c: wb_wakeup_delayed()
```

这检查对象是否已通过 WB_registered 标志正确初始化和注册，然后通过工作队列实用函数 queue_delayed_work() 将工作入队。

时间间隔基于 vm.dirty_writeback_centisecs 可调参数，内核通过 dirty_writeback_interval 全局值获知该参数。

当每个 struct bdi_writeback 对象在 wb_init() 中初始化时，其 dwork 字段被设置为调用 wb_workfn()，这是执行文件系统回写的核心函数。

我们将在清单 10-44 中考察这一点，但首先我们将更详细地考察内核如何与这些工作队列任务交互。在此阶段需要注意的一点是，每次排队的延迟工作队列项完成时，即在这种情况下调用 wb_workfn()，它会被完全从队列中移除，因此我们必须重新调度，该函数正是这样做的。

周期性后台回写只是需要执行回写的场景之一，另一个场景例如是当执行文件同步时，此时需要立即执行回写。

当同步唤醒刷盘线程，或者在回写发生后仍需要执行除周期性回写以外的回写工作时，这最终由 wb_wakeup() 执行，我们在清单 10-33 中考察它。

```text
135  static void wb_wakeup(struct bdi_writeback *wb)
136  {
137          spin_lock_irq(&wb->work_lock);
138          if (test_bit(WB_registered, &wb->state))
139                  mod_delayed_work(bdi_wq, &wb->dwork, 0);
140          spin_unlock_irq(&wb->work_lock);
141  }
Listing 10-33: fs/fs-writeback.c: wb_wakeup()
```

此函数使用 mod_delayed_work() 将延迟设置为零，有效地导致任务立即执行，即立即为指定的 struct bdi_writeback 调用 wb_workfn()。

<!-- page: 860 -->

当需要显式同步文件系统超级块时，这是通过将 struct wb_writeback_work 对象（参见清单 10-38）添加到 struct bdi_writeback->work_list，然后立即通过 wb_queue_work() 唤醒 struct bdi_writeback 的回写工作队列线程来完成的，我们在清单 10-34 中考察它（省略了超出范围的跟踪逻辑）。

```text
159  static void wb_queue_work(struct bdi_writeback *wb,
160                            struct wb_writeback_work *work)
161  {
...
164          if (work->done)
165                  atomic_inc(&work->done->cnt);
166
167          spin_lock_irq(&wb->work_lock);
168
169          if (test_bit(WB_registered, &wb->state)) {
170                  list_add_tail(&work->list, &wb->work_list);
171                  mod_delayed_work(bdi_wq, &wb->dwork, 0);
172          } else
173                  finish_writeback_work(wb, work);
174
175          spin_unlock_irq(&wb->work_lock);
176  }
Listing 10-34: fs/fs-writeback.c: wb_queue_work()
```

这首先通过递增存储在 struct wb_writeback_work->done 中的 struct wb_completion 字段的原子计数器开始，如果该字段已设置。该字段由调用者用于跟踪指定的工作任务何时完成。

如果 struct bdi_writeback 对象已注册，即未被移除或正处于移除过程中，那么工作任务会被简单地添加到 struct bdi_writeback->work_list 中，并且 mod_delayed_work() 技巧，如 wb_wakeup() 用于唤醒关联的回写等待队列任务。

如果 struct bdi_writeback 未注册，则会调用 finish_writeback_work() 来执行清理任务。

请注意，当注销 BDI 设备或相关的 cgroup 结构时，内核会调用 wb_shutdown()，该函数也会触发立即执行回写，但出于篇幅考虑，我们将忽略这一点。

在深入探讨文件系统和后台回写的实现之前，我们先来看看 wb_wakeup(), wb_wakeup_delayed() 和 wb_queue_work如图 10-7 （省略了超出范围的脏页时间、cgroup 以及笔记本模式处理）。

![Vector illustrations or tables on PDF page 860](../images/page-0860-vector-snapshot.png)

<!-- page: 861 -->

```text
vm.dirty_writeback_centisecs
```

由内存回收触发的回写 来自 sync() 系统调用，参见图 10-4

```text
ksys_sync()
dirty_writeback_centisecs_handler()
shrink_inactive_list()
```

脏页比例超限，

```text
wakeup_flusher_threads()
```

参见第 10.14 节

```text
balance_dirty_pages()                                                       __mark_inode_dirty()
__wakeup_flusher_threads_bdi()
wb_start_background_writeback()
wb_start_writeback()
wb_workfn()
wb_queue_work()                         wb_wakeup()                      wb_wakeup_delayed()
From sync() / syncfs()
bdi_split_work_to_wbs()                   sync_inodes_sb()
```

系统调用，参见图 10-4

```text
__writeback_inodes_sb_nr()             writeback_inodes_sb_nr()
writeback_inodes_sb()
```

来自 syncfs() 系统调用，参见图 10-4

图 10-7：文件系统回写唤醒

该图展示了唤醒 struct bdi_writeback 回写工作队列线程以执行实际回写的所有方式，换句话说，即执行文件系统级回写的所有方式。

我们在第 10.6 节中探讨了执行文件系统同步的各种方式，在这里我们看到文件系统级同步系统调用 sync() 和 syncfs() 最终如何通过 wakeup_flusher_threads() 唤醒文件系统，我们将在下文清单 10-35 中对其进行考察。当同步启动时，对 inode 执行回写的请求由 writeback_inodes_sb() 异步执行，由 sync_inodes_sb() 同步执行，我们分别在下面的清单 10-40 和 10-39 中对其进行考察。

刷盘线程还会被 shrink_inactive_list() 中的内存回收唤醒，我们将在专门的内存回收章节中详细探讨这一点。当 vm.dirty_writeback_centisecs 被修改时，也会通过 dirty_writeback_centisecs_handler() 立即唤醒刷盘线程。

当我们将页簇标记为脏时，如果违反了 vm.dirty_background_ratio 或 vm.dirty_background_bytes 限制，则触发后台回写；如果违反了 vm.dirty_ratio 或 vm.dirty_bytes 限制，则执行此操作的进程会等待该操作完成。这一切均在

![Vector illustrations or tables on PDF page 861](../images/page-0861-vector-snapshot.png)

<!-- page: 862 -->

balance_dirty_pages()，我们将在第 10.14 节中详细讨论，调用 wb_start_background_writeback() 中的后台回写，该函数只是对 wb_wakeup() 的简单封装。

我们之前还探讨过，与 struct bdi_writeback 关联的第一个脏 inode 如何触发标准的后台回写流程（该流程以 vm.dirty_writeback_centisecs 为间隔被调用），如清单 10-2 和第 10.1 节所示，我们在此处观察到它也调用了 wb_wakeup_delayed()。

我们注意到，当工作队列被唤醒时实际执行的 worker 函数 wb_workfn() 必须通过 wb_wakeup_delayed() 重新调度自身；同时也要注意，如果它有立即要处理的工作，它会通过 wb_wakeup() 立即重新调用自身。我们将在下面的清单 10-44 中详细分析该函数。

我们考察用于唤醒每个 struct bdi_writeback 的刷写线程的函数 wakeup_flusher_threads()，见清单 10-35。

```text
2266 /*
2267   * Wakeup the flusher threads to start writeback of all currently dirty pages
2268   */
2269 void wakeup_flusher_threads(enum wb_reason reason)
2270 {
2271          struct backing_dev_info *bdi;
2272
2273           /*
2274           * If we are expecting writeback progress we must submit plugged IO.
2275            */
2276          blk_flush_plug(current->plug, true);
2277
2278          rcu_read_lock();
2279          list_for_each_entry_rcu(bdi, &bdi_list, bdi_list)
2280                  __wakeup_flusher_threads_bdi(bdi, reason);
2281          rcu_read_unlock();
2282 }
Listing 10-35: fs/fs-writeback.c: wakeup_flusher_threads()
```

在此处，我们忽略 blk_flush_plug() 函数，因为这是块层的一种超出范围的扩展优化，同样，RCU 特定的优化锁定逻辑也超出了范围。

这里需要注意的是，我们遍历全局变量 bdi_list 中的每个块设备，并对每个设备调用 __wakeup_flusher_threads_bdi()，如清单 10-36 所示。

```text
2246 static void __wakeup_flusher_threads_bdi(struct backing_dev_info *bdi,
2247                                           enum wb_reason reason)
2248 {
2249          struct bdi_writeback *wb;
2250
2251          if (!bdi_has_dirty_io(bdi))
2252                  return;
```

<!-- page: 863 -->

```text
2253
2254          list_for_each_entry_rcu(wb, &bdi->wb_list, bdi_node)
2255                  wb_start_writeback(wb, reason);
2256 }
Listing 10-36: fs/fs-writeback.c: __wakeup_flusher_threads_bdi()
```

该函数首先调用 bdi_has_dirty_io() 以确定任何关联的 struct bdi_writeback 对象是否存在未完成的脏 I/O 执行，就好像不唤醒线程没有用一样。然后，它遍历 BDI 的每个 struct bdi_writeback 对象，这些对象以列表形式存储在 struct backing_dev_info->wb_list 中，并调用 wb_start_writeback() 在每个上，我们在清单 10-37.

```text
1188 static void wb_start_writeback(struct bdi_writeback *wb, enum wb_reason reason
)
1189 {
1190          if (!wb_has_dirty_io(wb))
1191                  return;
1192
1193           /*
1194           * All callers of this function want to start writeback of all
1195           * dirty pages. Places like vmscan can call this at a very
1196           * high frequency, causing pointless allocations of tons of
1197           * work items and keeping the flusher threads busy retrieving
1198           * that work. Ensure that we only allow one of them pending and
1199           * inflight at the time.
1200            */
1201          if (test_bit(WB_start_all, &wb->state) ||
1202              test_and_set_bit(WB_start_all, &wb->state))
1203                  return;
1204
1205          wb->start_all_reason = reason;
1206          wb_wakeup(wb);
1207 }
Listing 10-37: fs/fs-writeback.c: wb_start_writeback()
```

如果 struct bdi_writeback 对象没有脏 I/O 与之关联（即位于其 b_dirty、b_io 或 b_more_io 列表之一上的条目），则无需执行任何操作，我们将中止。此检查通过 wb_has_dirty_io() 用于检查 WB_has_dirty_io 标志，该标志由 wb_io_lists_populated() 并条件性地清除 wb_io_lists_depopulated，两者分别在向列表中添加或删除条目时被调用。

正如注释所示，为了在需要回写所有脏页簇时提高效率并防止重复调用，我们维护了一个特定的标志，即在此处同时设置和清除的 WB_start_all 标志。

最后，我们调用 wb_wakeup()，如清单 10-33 所述。为了向回写机制表明，除了定期回写那些年龄超过 vm.dirty_expire_centisecs 的页簇之外，我们还有需要执行的工作，

<!-- page: 864 -->

我们维护 `struct bdi_writeback->work_list`，其中保存了一个 `struct wb_writeback_work` 对象列表，该类型本质上是 `struct writeback_control` 的一个子集。我们在清单 10-38 中对此进行了说明。

```text
39  /*
40   * Passed into wb_writeback(), essentially a subset of writeback_control
41   */
42  struct wb_writeback_work {
43          long nr_pages;
44          struct super_block *sb;
45          enum writeback_sync_modes sync_mode;
46          unsigned int tagged_writepages:1;
47          unsigned int for_kupdate:1;
48          unsigned int range_cyclic:1;
49          unsigned int for_background:1;
50          unsigned int for_sync:1;        /* sync(2) WB_SYNC_ALL writeback */
51          unsigned int auto_free:1;       /* free on completion */
52          enum wb_reason reason;          /* why was writeback initiated? */
53
54          struct list_head list;          /* pending work list */
55          struct wb_completion *done;     /* set if the caller waits */
56  };
Listing 10-38: fs/fs-writeback.c: struct wb_writeback_work
```

这是 `struct writeback_control` 的一个子集（参见清单 10-24），但包含了一些额外的字段：

nr_pages 该字段指示要写入的页数量，类似于

```text
struct writeback_control->nr_to_write, though accounted separately.
```

sb 正在执行回写的 `struct super_block`，如果为 NULL，则表示所有超级块。

```text
list A struct list_head node used to place struct wb_writeback_work objects in
struct bdi_writeback->work_list.
```

done 一个 `struct wb_completion` 对象，用于通知等待者工作已完成。 item auto_free 一个标志，指示当回写由 finish_writeback_work() 完成时，是否应自动释放该工作对象。这是必需的，因为 bdi_split_work_to_wbs() 可能会使用 slab 分配器分配一个 `struct wb_writeback_work` 对象，该对象需要被释放。其他调用使用栈上分配的对象，因此不需要此操作，也就不会设置此标志。

重要的是，尽管第 10.10 节中描述的实际底层回写是基于 `struct writeback_control` 对象执行的，但文件系统回写——无论是由同步函数调用的特定回写，还是周期性后台回写——都是使用 `struct wb_writeback_work` 对象执行的。

<!-- page: 865 -->

我们来研究一下 struct bdi_writeback->work_list 是如何被填充的。sync() 和 syncfs() 系统调用需要这一机制，以便指定哪些数据应立即回写，而不是等待周期性回写。周期性回写分两个阶段执行：由 sync_inodes_sb() 执行的同步回写，以及由 writeback_inodes_sb() 执行的异步回写。

### 让我们首先来考察 sync_inodes_sb() 在清单 10-39.

```text
2660 /**
2661   * sync_inodes_sb       -       sync sb inode pages
2662   * @sb: the superblock
2663   *
2664   * This function writes and waits on any dirty inode belonging to this
2665   * super_block.
2666   */
2667 void sync_inodes_sb(struct super_block *sb)
2668 {
2669          struct backing_dev_info *bdi = sb->s_bdi;
2670          DEFINE_WB_COMPLETION(done, bdi);
2671          struct wb_writeback_work work = {
2672                  .sb             = sb,
2673                  .sync_mode      = WB_SYNC_ALL,
2674                  .nr_pages       = LONG_MAX,
2675                  .range_cyclic   = 0,
2676                  .done           = &done,
2677                  .reason         = WB_REASON_SYNC,
2678                  .for_sync       = 1,
2679           };
2680
2681           /*
2682           * Can't skip on !bdi_has_dirty() because we should wait for !dirty
2683           * inodes under writeback and I_DIRTY_TIME inodes ignored by
2684           * bdi_has_dirty() need to be written out too.
2685            */
2686          if (bdi == &noop_backing_dev_info)
2687                  return;
2688          WARN_ON(!rwsem_is_locked(&sb->s_umount));
2689
2690          /* protect against inode wb switch, see inode_switch_wbs_work_fn() */
2691          bdi_down_write_wb_switch_rwsem(bdi);
2692          bdi_split_work_to_wbs(bdi, &work, false);
2693          wb_wait_for_completion(&done);
2694          bdi_up_write_wb_switch_rwsem(bdi);
2695
2696          wait_sb_inodes(sb);
2697 }
Listing 10-39: fs/fs-writeback.c: sync_inodes_sb()
```

<!-- page: 866 -->

这建立了一个 struct wb_writeback_work 对象，该对象涵盖所有脏页簇（通过将 nr_pages 设置为 LONG_MAX 来指示），用于描述正在同步的文件系统的 struct super_block 对象。该对象被标记，以指示应执行同步操作。

通过 DEFINE_WB_COMPLETION() 宏建立了一个 struct wb_completion 对象，该对象用于等待操作完成，并通过 wb_wait_for_completion() 进行等待。为简洁起见，此处省略了相关细节的讨论。

如果未指定块设备，则不采取任何操作；如果此操作与超级块卸载之间发生意外竞争，则提供内核警告。

在获取适当的锁之后，实际的工作入队操作被延迟到 bdi_split_work_to_wbs()，我们将在清单 10-43 中稍后对其进行考察。最后，调用 wait_sb_inodes() 以同步并发的同步操作。同样，为简洁起见，我们不对此进行详细考察。

### 我们考察由 writeback_inodes_sb() 执行的此操作的异步版本，如清单 10-40 所示。

```text
2628 /**
2629   * writeback_inodes_sb  -       writeback dirty inodes from given super_block
2630   * @sb: the superblock
2631   * @reason: reason why some writeback work was initiated
2632   *
2633   * Start writeback on some inodes on this super_block. No guarantees are made
2634   * on how many (if any) will be written, and this function does not wait
2635   * for IO completion of submitted IO.
2636   */
2637 void writeback_inodes_sb(struct super_block *sb, enum wb_reason reason)
2638 {
2639          return writeback_inodes_sb_nr(sb, get_nr_dirty_pages(), reason);
2640 }
Listing 10-40: fs/fs-writeback.c: writeback_inodes_sb()
```

该函数通过 get_nr_dirty_inodes() 获取脏页数量的上限，并使用此值在 writeback_inodes_sb_nr() 中定义要写入的页数，该函数将操作委托给后者，如清单 10-41 所示。

```text
2610 /**
2611   * writeback_inodes_sb_nr -     writeback dirty inodes from given super_block
2612   * @sb: the superblock
2613   * @nr: the number of pages to write
2614   * @reason: reason why some writeback work initiated
2615   *
2616   * Start writeback on some inodes on this super_block. No guarantees are made
2617   * on how many (if any) will be written, and this function does not wait
```

<!-- page: 867 -->

```text
2618   * for IO completion of submitted IO.
2619   */
2620 void writeback_inodes_sb_nr(struct super_block *sb,
2621                              unsigned long nr,
2622                              enum wb_reason reason)
2623 {
2624          __writeback_inodes_sb_nr(sb, nr, reason, false);
2625 }
Listing 10-41: fs/fs-writeback.c: writeback_inodes_sb_nr()
```

### 这在 __writeback_inodes_sb_nr() 函数中执行无同步的回写，如清单 10-42 所示。

```text
2588 static void __writeback_inodes_sb_nr(struct super_block *sb, unsigned long nr,
2589                                       enum wb_reason reason, bool skip_if_busy)
2590 {
2591          struct backing_dev_info *bdi = sb->s_bdi;
2592          DEFINE_WB_COMPLETION(done, bdi);
2593          struct wb_writeback_work work = {
2594                  .sb                     = sb,
2595                  .sync_mode              = WB_SYNC_NONE,
2596                  .tagged_writepages      = 1,
2597                  .done                   = &done,
2598                  .nr_pages               = nr,
2599                  .reason                 = reason,
2600           };
2601
2602          if (!bdi_has_dirty_io(bdi) || bdi == &noop_backing_dev_info)
2603                  return;
2604          WARN_ON(!rwsem_is_locked(&sb->s_umount));
2605
2606          bdi_split_work_to_wbs(sb->s_bdi, &work, skip_if_busy);
2607          wb_wait_for_completion(&done);
2608 }
Listing 10-42: fs/fs-writeback.c: __writeback_inodes_sb_nr()
```

这类似于 sync_inodes_sb()（参见清单 10-39），区别在于未指定同步，且此处未执行同步调用时进行的仔细加锁操作。

### 在每种情况下，繁重的工作都由 bdi_split_work_to_wbs() 执行，我们在清单 10-43 中对其进行考察。

```text
925  /**
926   * bdi_split_work_to_wbs - split a wb_writeback_work to all wb's of a bdi
927   * @bdi: target backing_dev_info
928   * @base_work: wb_writeback_work to issue
929   * @skip_if_busy: skip wb's which already have writeback in progress
930   *
```

<!-- page: 868 -->

```text
931   * Split and issue @base_work to all wb's (bdi_writeback's) of @bdi which
932   * have dirty inodes.  If @base_work->nr_page isn't %LONG_MAX, it's
933   * distributed to the busy wbs according to each wb's proportion in the
934   * total active write bandwidth of @bdi.
935   */
936  static void bdi_split_work_to_wbs(struct backing_dev_info *bdi,
937                                    struct wb_writeback_work *base_work,
938                                    bool skip_if_busy)
939  {
940          struct bdi_writeback *last_wb = NULL;
941          struct bdi_writeback *wb = list_entry(&bdi->wb_list,
942                                                struct bdi_writeback, bdi_node);
943
944          might_sleep();
945  restart:
946          rcu_read_lock();
947          list_for_each_entry_continue_rcu(wb, &bdi->wb_list, bdi_node) {
948                  DEFINE_WB_COMPLETION(fallback_work_done, bdi);
949                  struct wb_writeback_work fallback_work;
950                  struct wb_writeback_work *work;
951                  long nr_pages;
952
953                  if (last_wb) {
954                          wb_put(last_wb);
955                          last_wb = NULL;
956                    }
957
958                  /* SYNC_ALL writes out I_DIRTY_TIME too */
959                  if (!wb_has_dirty_io(wb) &&
960                      (base_work->sync_mode == WB_SYNC_NONE ||
961                       list_empty(&wb->b_dirty_time)))
962                          continue;
963                  if (skip_if_busy && writeback_in_progress(wb))
964                          continue;
965
966                  nr_pages = wb_split_bdi_pages(wb, base_work->nr_pages);
967
968                  work = kmalloc(sizeof(*work), GFP_ATOMIC);
969                  if (work) {
970                          *work = *base_work;
971                          work->nr_pages = nr_pages;
972                          work->auto_free = 1;
973                          wb_queue_work(wb, work);
974                          continue;
975                    }
976
```

<!-- page: 869 -->

```text
977                  /* alloc failed, execute synchronously using on-stack fallback
*/
978                  work = &fallback_work;
979                  *work = *base_work;
980                  work->nr_pages = nr_pages;
981                  work->auto_free = 0;
982                  work->done = &fallback_work_done;
983
984                  wb_queue_work(wb, work);
985
986                    /*
987                   * Pin @wb so that it stays on @bdi->wb_list.  This allows
988                   * continuing iteration from @wb after dropping and
989                   * regrabbing rcu read lock.
990                     */
991                  wb_get(wb);
992                  last_wb = wb;
993
994                  rcu_read_unlock();
995                  wb_wait_for_completion(&fallback_work_done);
996                  goto restart;
997           }
998          rcu_read_unlock();
999
1000          if (last_wb)
1001                  wb_put(last_wb);
1002 }
Listing 10-43: fs/fs-writeback.c: bdi_split_work_to_wbs()
```

仅当使用 cgroup 回写时，该函数才有意义，这意味着多个 struct bdi_writeback 对象可以绑定到单个 BDI。因此，这个话题有点超出范围，但由于这是一个关键函数，尽管如此，简要考察它仍然很重要。

这最终调用了上文清单 10-34 中描述的 wb_queue_work()，并使用 wb_split_bdi_pages() 将工作拆分到 struct bdi_writeback 对象上，以基于回写带宽公平地执行此操作。

这里值得注意的一个有趣点是，该函数尝试异步执行操作，使用 GFP_ATOMIC 分配其 struct wb_writeback_work 对象（因为我们处于无法获取 GFP_KERNEL 分配所需锁的上下文中，有关 GFP 标志的更多详细信息，请参见第 2.6 节）。如果失败，则使用栈上分配的 struct wb_writeback_work 对象并同步执行。

<!-- page: 870 -->

## 10.12 回写线程操作

我们现在已经详细探讨了回写线程（flusher thread）最终是如何被调用的，是时候检查它实际执行的操作了。回写线程调用的函数是 wb_workfn()，如清单 10-44 所示（省略了跟踪钩子）。

```text
2201 /*
2202   * Handle writeback of dirty data for the device backed by this bdi. Also
2203   * reschedules periodically and does kupdated style flushing.
2204   */
2205 void wb_workfn(struct work_struct *work)
2206 {
2207          struct bdi_writeback *wb = container_of(to_delayed_work(work),
2208                                                  struct bdi_writeback, dwork);
2209          long pages_written;
2210
2211          set_worker_desc("flush-%s", bdi_dev_name(wb->bdi));
2212
2213          if (likely(!current_is_workqueue_rescuer() ||
2214                     !test_bit(WB_registered, &wb->state))) {
2215                    /*
2216                   * The normal path.  Keep writing back @wb until its
2217                   * work_list is empty.  Note that this path is also taken
2218                   * if @wb is shutting down even when we're running off the
2219                   * rescuer as work_list needs to be drained.
2220                     */
2221                  do {
2222                          pages_written = wb_do_writeback(wb);
...
2224                  } while (!list_empty(&wb->work_list));
2225          } else {
2226                    /*
2227                   * bdi_wq can't get enough workers and we're running off
2228                   * the emergency worker.  Don't hog it.  Hopefully, 1024 is
2229                   * enough for efficient IO.
2230                     */
2231                  pages_written = writeback_inodes_wb(wb, 1024,
2232                                                      WB_REASON_FORKER_THREAD);
...
2234           }
2235
2236          if (!list_empty(&wb->work_list))
2237                  wb_wakeup(wb);
2238          else if (wb_has_dirty_io(wb) && dirty_writeback_interval)
2239                  wb_wakeup_delayed(wb);
2240 }
Listing 10-44: fs/fs-writeback.c: wb_workfn()
```

<!-- page: 871 -->

回写线程被实现为等待队列线程（wait queue thread），如第 10.11 节开头所述。它是在设置了 WQ_MEM_RECLAIM 标志的情况下建立的（参见清单 10-31 中显示的 default_bdi_init()），其细节超出了本书的范围，但通常这意味着始终存在一个“救援者”（rescuer）线程，以确保即使在极端的内存压力下，该函数也能执行。

如果你检查正在运行的进程，你会观察到一个 [writeback] 内核线程。这就是正在运行的救援者线程，可以通过 procfs 观察到，如清单 10-45 所示。

```text
$ sudo cat /proc/$(pidof -sw "writeback")/stack
[<0>] rescuer_thread+0x2b0/0x3b0
[<0>] kthread+0xe5/0x120
[<0>] ret_from_fork+0x31/0x50
[<0>] ret_from_fork_asm+0x1b/0x30
```

Listing 10-45: procfs Output of Writeback Rescuer Thread Call Stack

除了极端内存压力情况外，不使用此线程，通常执行回写的是 kworker 线程，它们由内核的等待队列实现调用，并被 bdi_wq 使用。这些线程具有相当通用的名称，类似于 kworker/u32:0-writeback。这表明该线程是非绑定（unbound，意味着它可以在任何核心上运行）调用的，位于池 32 上，并且恰好被分配给 CPU 0 以处理回写事件。

这些内核线程仅在实际操作期间保证存在，并且由于其本质是短暂的。然而，为了协助识别这些线程（如果它们持续时间较长），wb_workfn() 使用 set_worker_desc() 为运行中的线程添加额外的描述。

以 kworker/u32:0-events_unbound 为例，该线程将被重命名为 kworker/u32:0-flush-259:0，假设正在回写的 BDI 的主版本号和次版本号分别为 259 和 0。

由于这种救援者线程机制，我们可以观察到清单 10-44 中，wb_workfn() 通过 current_is_workqueue_rescuer() 特别小心地处理这种情况。

如果不是救援者线程，或者该操作所属的 struct bdi_writeback 已注销（deregistered）因此需要在常规路径上进行清理（即排空工作列表），则通过 wb_do_writeback() 中的核心路径调用回写，我们将在下面的清单 10-50 中检查该函数。

我们至少调用一次 wb_do_writeback()，如果 struct bdi_writeback->work_list 上仍有工作，则重复该操作，这表明需要执行立即同步工作。

如果使用救援者线程，则采取特殊路径以防止占用这一极其有限的资源。调用 writeback_inodes_wb() 函数并在后台回写 1,024 个页。我们在清单 10-49 中检查此函数。

最后，该函数必须重新调度自身，因为一旦分配给 bdi_wq 的延迟工作项执行完毕（即调用此函数后），它也会从工作队列中完全移除。

<!-- page: 872 -->

如果尽管循环执行回写，struct bdi_writeback->work_list 仍然非空，则我们通过 wb_wakeup() 立即重新调用该函数；否则，仅当我们有待处理的 I/O 或需要处理的脏页簇（dirty folios）时，我们通过 wb_wakeup_delayed() 在 vm.dirty_writeback_centisecs 之后调度下一次调用。我们可以依赖 __mark_inode_dirty() 在所有 inode 都已提交回写后，如果发生新的脏化，再次唤醒回写线程。

我们在图 10-8 中检查由 wb_workfn() 调用的代码路径。

```text
wb_workfn()
writeback_inodes_wb()
wb_do_writeback()
wb_check_background_flush()          wb_check_old_data_flush()          wb_check_start_all()
queue_io()                        wb_writeback()
__writeback_inodes_wb()              writeback_sb_inodes()
__writeback_single_inode()
do_writepages()
```

See Section 10.10

Figure 10-8: wb_workfn() Code Paths

N O T E queue_io() 由 writeback_inodes_wb() 和 wb_writeback() 调用，在调用 writeback_sb_inodes() 之前。我们用虚线轮廓表示这一点，但由于 queue_io() 是一个如此关键的函数，在这里突出显示它很重要。

最终，图 10-8 中显示的函数的任务是准备 struct wb_writeback_work 对象，以定义由 writeback_sb_inodes() 执行的实际回写工作，并在通过 do_writepages() 执行实际回写之前（如第 10.10 节所述），将脏化的 inode 从 struct bdi_writeback->b_dirty 移动到 struct bdi_writeback->b_io（以及可能的 struct bdi_writeback->b_more_io，我们稍后将探讨）。__writeback_inodes_wb() 和 wb_writeback() 都使用 queue_io()。这是一个关键函数，它将脏 inode 从 struct bdi_writeback->b_dirty 列表转移到 b_io 列表，我们在清单 10-46 中检查它（省略了超出范围的脏时间处理和跟踪回调）。

![Vector illustrations or tables on PDF page 872](../images/page-0872-vector-snapshot.png)

<!-- page: 873 -->

脏化的 inode 通过三个不同的列表进行转换——b_dirty、b_io 和 b_more_io。关键的移动是从 b_dirty 到 b_io，这决定了哪些 inode 将由 writeback_sb_inodes() 处理（参见清单 10-57），并由 queue_io() 放置在那里（参见清单 10-46）。

我们在图 10-9 中检查这些转换（省略了超出范围的 cgroup 逻辑和由 writeback_single_inode() 执行的列表移动）。

```text
inode
__mark_inode_dirty()
b_dirty
queue_io()
redirty_tail()*
bdi_writeback
queue_io()
b_io                                                        b_more_io
requeue_io()
inode_cgwb_move_to_attached()
via requeue_inode()
*Also redirty_tail_locked(),
```

Removed from lists

```text
which redirty_tail() invokes.
Figure 10-9: struct bdi_writeback lifecycle in writeback_sb_inodes()
```

在文件系统级别（即不由 fsync() 或类似系统调用同步）被回写的页簇经历以下生命周期（如图 10-9 所示）：

脏化 当一个 inode 首次被标记为脏时，它会通过 __mark_inode_dirty() 被添加到 struct bdi_writeback->b_dirty 列表中（参见关于通过 write() 进行脏页跟踪的章节，以及关于通过缺页异常进行脏页跟踪的章节，这两者最终都会调用 __mark_inode_dirty()）。

入队 当针对某个 struct bdi_writeback 对象的回写刷新线程被调用时（如图 10-8 所示），它最终会通过 queue_io() 将 b_dirty 列表中符合条件的 inode 放入 b_io 列表（参见清单 10-46）。此外，queue_io() 还会将之前未完成的 I/O 从 b_more_io 列表移回 b_io（我们将详细讨论这一点，简而言之，如果由于带宽或其他限制无法提交 inode 进行回写，它们会被添加到 b_more_io 中，以便在下一次调用时重新入队）。

提交 如图 10-8 所示，一旦 inode 被排入 I/O 队列，writeback_sb_inodes()（参见清单 10-57）就会被调用，用于所有文件系统

![Vector illustrations or tables on PDF page 873](../images/page-0873-vector-snapshot.png)

<!-- page: 874 -->

的回写。该函数遍历属于指定 struct super_block 和 struct bdi_writeback 的所有 inode，并尝试将它们提交进行 I/O。

重新入队 如果 writeback_sb_inodes() 无法将 inode 提交到块层进行回写（在 9.10.4 节中讨论过），则必须重新入队这些 inode，即要么通过 redirty_tail_locked() 或 redirty_tail() 将其放回 b_dirty，要么通过 requeue_io() 将其放入 b_more_io 以便在刷新线程下次被调用时处理。当我们在清单 10-57 中检查该函数时，将讨论这两种情况。

出队 如果在 writeback_sb_inodes() 中一切正常且尚未需要重新入队，则会调用 requeue_inode()，该函数检查 inode 可能处于的每种状态，并在必要时进行重新入队；但如果一切按计划进行且 inode 已正确提交进行 I/O，则会通过 inode_cgwb_move_to_attached() 将其完全从 b_io 列表中移除，该函数具有 cgroup 特定的处理逻辑，但也会将 inode 从列表中删除。

**注** 这里需要注意的一个重要点是，b_dirty 列表是按从最新到最旧的顺序排列的。因此，__mark_inode_dirty() 使用 inode_io_list_move_locked() 将新变脏的页簇放置在 struct bdi_writeback->b_dirty 的头部，然而 writeback_sb_inodes() 处理从 b_dirty 移动到 b_io 的 inode 时是反向进行的，因为最近最少更新的 inode 必须首先被回写。

在探索这个生命周期时，我们将首先检查由清单 10-46 中的 queue_io() 执行的入队步骤。

```text
1405 /*
1406   * Queue all expired dirty inodes for io, eldest first.
1407   * Before
1408   *         newly dirtied     b_dirty    b_io    b_more_io
1409   *         =============>    gf         edc     BA
1410   * After
1411   *         newly dirtied     b_dirty    b_io    b_more_io
1412   *         =============>    g          fBAedc
1413   *                                           |
1414   *                                           +--> dequeue for IO
1415   */
1416 static void queue_io(struct bdi_writeback *wb, struct wb_writeback_work *work,
1417                       unsigned long dirtied_before)
1418 {
1419          int moved;
...
1422          assert_spin_locked(&wb->list_lock);
1423          list_splice_init(&wb->b_more_io, &wb->b_io);
1424          moved = move_expired_inodes(&wb->b_dirty, &wb->b_io, dirtied_before);
...
1429          if (moved)
```

<!-- page: 875 -->

```text
1430                  wb_io_lists_populated(wb);
...
1432 }
Listing 10-46: fs/fs-writeback.c: queue_io()
```

请注意，该函数由 dirtied_before 参数化，该参数指定了 struct inode->dirtied_when 的时间点（或之前），在此时间点或之前变脏的 inode 将被考虑进行回写。

这取决于调用者——writeback_inodes_wb() 简单地基于当前时间回写 inode，无论具体情况如何（参见下面的清单 10-49），而 wb_writeback() 如果 struct wb_writeback_work 对象指定回写是周期性背景回写，则指定当前时间减去 vm.dirty_expire_centisecs（我们在清单 10-55 中检查这一点）。该函数首先调用 list_splice_init()，它获取第一个参数中指定的列表（struct bdi_writeback->b_more_io），将其放置在第二个参数中指定的列表（struct bdi_writeback->b_io）的前面，并清空原始列表。

重要的是，queue_io() 仅在 struct bdi_writeback->b_io 为空时被调用，因此，如果 b_more_io 非空，它总是优先于任何其他 I/O 入队之前被处理，并且这种入队操作不会在 writeback_sb_inodes() 处理完所有条目之前重复进行。

请注意，writeback_sb_inodes() 反向处理 struct bdi_writeback->b_io 中的 inode，因此 inode 的现有顺序得以保留。

接下来，比 dirtied_before 更旧的 inode 通过 move_expired_inodes() 从 struct bdi_writeback->b_dirty 移动到 b_io，我们在清单 10-47 中检查该函数。

```text
1350 /*
1351   * Move expired (dirtied before dirtied_before) dirty inodes from
1352   * @delaying_queue to @dispatch_queue.
1353   */
1354 static int move_expired_inodes(struct list_head *delaying_queue,
1355                                 struct list_head *dispatch_queue,
1356                                 unsigned long dirtied_before)
1357 {
1358          LIST_HEAD(tmp);
1359          struct list_head *pos, *node;
1360          struct super_block *sb = NULL;
1361          struct inode *inode;
1362          int do_sb_sort = 0;
1363          int moved = 0;
1364
1365          while (!list_empty(delaying_queue)) {
1366                  inode = wb_inode(delaying_queue->prev);
1367                  if (inode_dirtied_after(inode, dirtied_before))
1368                          break;
```

<!-- page: 876 -->

```text
1369                  spin_lock(&inode->i_lock);
1370                  list_move(&inode->i_io_list, &tmp);
1371                    moved++;
1372                  inode->i_state |= I_SYNC_QUEUED;
1373                  spin_unlock(&inode->i_lock);
1374                  if (sb_is_blkdev_sb(inode->i_sb))
1375                          continue;
1376                  if (sb && sb != inode->i_sb)
1377                          do_sb_sort = 1;
1378                  sb = inode->i_sb;
1379           }
1380
1381          /* just one sb in list, splice to dispatch_queue and we're done */
1382          if (!do_sb_sort) {
1383                  list_splice(&tmp, dispatch_queue);
1384                  goto out;
1385           }
1386
1387           /*
1388           * Although inode's i_io_list is moved from 'tmp' to 'dispatch_queue',
1389           * we don't take inode->i_lock here because it is just a pointless
overhead.
1390           * Inode is already marked as I_SYNC_QUEUED so writeback list handling
is
1391           * fully under our control.
1392            */
1393          while (!list_empty(&tmp)) {
1394                  sb = wb_inode(tmp.prev)->i_sb;
1395                  list_for_each_prev_safe(pos, node, &tmp) {
1396                          inode = wb_inode(pos);
1397                          if (inode->i_sb == sb)
1398                                  list_move(&inode->i_io_list, dispatch_queue);
1399                    }
1400           }
1401 out:
1402          return moved;
1403 }
Listing 10-47: fs/fs-writeback.c: move_expired_inodes()
The delaying_queue parameter is set to struct bdi_writeback->b_dirty and
dispatch_queue is set to struct bdi_writeback->b_io.
```

该函数反向遍历脏 inode，通过 wb_inode() 获取与每个条目关联的 struct inode 对象，如果 inode 的脏化时间早于或等于 dirtied_before（由 inode_dirtied_after() 检查），则将该 inode 移动到 tmp 列表的头部。

### 此遍历假设 b_dirty 按照从最年轻的 inode 到最年长的 inode 的顺序维护，这是正确的，因为在每次被弄脏时，

<!-- page: 877 -->

inode 会被放置在列表的前端。这使得该列表成为一个队列，尽管顺序是相反的。

CD BCD ABCD 因此，顺序按预期得到维护。

inode 设置了 I_SYNC_QUEUED 标志，表明它已排队等待 I/O，一旦 inode 被重新排队或出队，该标志就会被清除。

最后，在此循环中，我们检查包含该 inode 的超级块（superblock）是否为特殊的块设备超级块，如果不是，循环会更新 do_sb_sort 变量以指示 inode 是否跨越多个超级块，在这种情况下，它们必须按超级块进行排序。

如果我们处理的是单个超级块中的 inode，则不需要排序，我们只需直接转移所有 inode。否则，writeback_sb_inodes() 期望 inode 按超级块分组。

最后一个循环反向遍历 b_dirty 中的每个条目，检查与最后一个条目具有相同超级块的每个 inode，并将这些 inode 从 tmp 列表相应地移动到输出队列中。

考虑一个由来自 3 个超级块 a、b 和 c 的 inode 组成的 b_dirty 列表。这些 inode 在 b_dirty 中按从最年轻到最年长的顺序存在，但不同超级块的 inode 会交错排列。用下标表示顺序，考虑以下 b_dirty（因此也是 tmp，假设全部已过期）列表：a1a2b1a3c1c2b2a4 在第一次迭代中，最后一个条目是 a4，因此我们为超级块 a 累积条目到 b_io，如下所示：a4 a3a4 a2a3a4 a1a2a3a4 这使 tmp 变为如下状态：b1c1c2b2 接下来，我们为超级块 b 追加条目到 b_io，如下所示：b2a1a2a3a4 b1b2a1a2a3a4 最后，tmp 剩下如下状态：

c1c2 这被简单地前置到 b_io，从而得到：c2b1b2a1a2a3a4

```text
c1c2b1b2a1a2a3a4
```

<!-- page: 878 -->

当我们检查清单 10-57 中的 writeback_sb_inodes() 时，我们将看到这种顺序如何被依赖以正确按预期处理超级块。

最后，该函数返回一个布尔值，指示 inode 是否被移动。

回到清单 10-46 中显示的 queue_io()，我们注意到在移动发生后，我们调用 wb_io_lists_populated()，我们在清单 10-48 中检查它。

```text
85  static bool wb_io_lists_populated(struct bdi_writeback *wb)
86  {
87          if (wb_has_dirty_io(wb)) {
88                  return false;
89          } else {
90                  set_bit(WB_has_dirty_io, &wb->state);
91                  WARN_ON_ONCE(!wb->avg_write_bandwidth);
92                  atomic_long_add(wb->avg_write_bandwidth,
93                                     &wb->bdi->tot_write_bandwidth);
94                  return true;
95           }
96  }
Listing 10-48: fs/fs-writeback.c: wb_io_lists_populated()
```

此函数返回一个布尔值，指示这是添加到 struct bdi_writeback->b_dirty 列表中的第一个脏 inode，该值被 inode_io_list_move_locked() 使用，进而被 __mark_inode_dirty()（参见清单 10-2）使用，以便在首次变脏时唤醒 flusher 线程。

然而，queue_io() 忽略返回值，而是使用它来设置 struct bdi_writeback->flags 中的 WB_has_dirty_io 标志，并更新回写带宽统计信息（我们在第 10.14 节中讨论带宽和限速）。wb_io_lists_populated() 的姊妹函数 wb_io_lists_depopulated() 在 inode 从 I/O 列表中移除时被调用，如果 b-lists（脏列表或 I/O 列表）中没有任何 inode，则清除此标志。

N O T E 我们可以从这些钩子函数观察到，回写 flusher 线程是一个完全按需的设施。WB_has_dirty_io 标志序列化任何正在进行的 flusher 线程回写和页簇变脏的过程，确保如果有需要刷出的脏页簇，线程总是被唤醒，如果没有，则不唤醒。

现在我们已经检查了 inode 排队，在深入核心 wb_do_writeback() 函数（该函数分派各种形式的回写，从而分派不同形式的 I/O 排队）之前，我们检查 writeback_inodes_wb()，该函数在内存严重不足且使用“rescuer”线程时被 wb_workfn() 调用。我们在清单 10-49 中检查此函数，省略了超出范围的块设备 plug 逻辑。

```text
1951 static long writeback_inodes_wb(struct bdi_writeback *wb, long nr_pages,
1952                                  enum wb_reason reason)
```

<!-- page: 879 -->

```text
1953 {
1954          struct wb_writeback_work work = {
1955                  .nr_pages       = nr_pages,
1956                  .sync_mode      = WB_SYNC_NONE,
1957                  .range_cyclic   = 1,
1958                  .reason         = reason,
1959           };
...
1963          spin_lock(&wb->list_lock);
1964          if (list_empty(&wb->b_io))
1965                  queue_io(wb, &work, jiffies);
1966          __writeback_inodes_wb(wb, &work);
1967          spin_unlock(&wb->list_lock);
...
1970          return nr_pages - work.nr_pages;
1971 }
Listing 10-49: fs/fs-writeback.c: writeback_inodes_wb()
```

此函数建立 struct wb_writeback_work，禁用同步并启用循环范围（意味着 nr_pages 页的块围绕每个超级块中每个 inode 的页缓存条目循环回写）。

我们获取 struct bdi_writeback->list_lock 以修改 b_lists，然后调用 queue_io() 将具有未完成 I/O 的 inode 从 b_more_io 转移到 b_io，并无条件地排队所有 b_dirty inode，无论它们是否已过期，因为这是针对极端内存压力的紧急措施，且必须回写脏 inode 以便内存回收能够继续。

在这种情况下，实际的回写由 __writeback_inodes_wb() 执行，我们将在清单 10-56 中返回讨论它。

在检查了这种紧急回写模式后，我们回到常规流程，并在清单 10-50 中检查 wb_do_writeback()（省略超出范围的跟踪钩子）。

```text
2171 /*
2172   * Retrieve work items and do the writeback they describe
2173   */
2174 static long wb_do_writeback(struct bdi_writeback *wb)
2175 {
2176          struct wb_writeback_work *work;
2177          long wrote = 0;
2178
2179          set_bit(WB_writeback_running, &wb->state);
2180          while ((work = get_next_work_item(wb)) != NULL) {
...
2182                  wrote += wb_writeback(wb, work);
2183                  finish_writeback_work(wb, work);
2184           }
```

<!-- page: 880 -->

```text
2185
2186           /*
2187           * Check for a flush-everything request
2188            */
2189          wrote += wb_check_start_all(wb);
2190
2191           /*
2192           * Check for periodic writeback, kupdated() style
2193            */
2194          wrote += wb_check_old_data_flush(wb);
2195          wrote += wb_check_background_flush(wb);
2196          clear_bit(WB_writeback_running, &wb->state);
2197
2198          return wrote;
2199 }
Listing 10-50: fs/fs-writeback.c: wb_do_writeback()
During core writeback in wb_do_writeback(), the
struct bdi_writeback->state field has the WB_writeback_running flag set,
which is used by the writeback_in_progress() to determine whether a write-
back is in progress, used by balance_dirty_pages() and bdi_split_work_to_wbs()
to avoid unnecessary work.
```

该函数首先循环遍历所有回写工作项以及标准的周期性回写，使用 get_next_work_item() 从 struct bdi_writeback->work_list 中弹出下一个条目。我们在列表 ?? 中检查此内容。

```text
2078 /*
2079   * Return the next wb_writeback_work struct that hasn't been processed yet.
2080   */
2081 static struct wb_writeback_work *get_next_work_item(struct bdi_writeback *wb)
2082 {
2083          struct wb_writeback_work *work = NULL;
2084
2085          spin_lock_irq(&wb->work_lock);
2086          if (!list_empty(&wb->work_list)) {
2087                  work = list_entry(wb->work_list.next,
2088                                    struct wb_writeback_work, list);
2089                  list_del_init(&work->list);
2090           }
2091          spin_unlock_irq(&wb->work_lock);
2092          return work;
2093 }
Listing 10-51: fs/fs-writeback.c: get_next_work_item()
```

这是 wb_queue_work()（如清单 10-34 所示）的镜像操作，后者将 struct wb_writeback_work 条目放置在列表的尾部（即末尾），因此这里我们每次从列表的头部（即第一个条目）弹出。这使得该机制成为一个工作队列。

<!-- page: 881 -->

每次检索一个条目时，都会获取 work_lock，并通过 list_del_init() 将工作条目从工作列表中删除并重新初始化。

然后，每个单独的工作条目会直接传递给 wb_writeback()（核心回写函数），作为优先级高于任何周期性工作的任务。

这一点至关重要，因为该工作将由同步操作指定，并指明必须立即执行的回写工作。

在处理完每个工作项后，会调用 finish_writeback_work()，该函数负责处理释放工作对象（如果指定了 struct wb_writeback_work->auto_free）以及回调任何正在等待 struct wb_writeback_work->done 的调用者。

一旦这些工作列表项处理完毕，我们将继续处理常规的周期性情况，这些情况由三个不同的函数处理——wb_check_start_all()、wb_check_old_data_flush() 和 wb_check_background_flush()。

wb_check_start_all() 函数是最终执行由 wb_start_writeback() 调度的回写的函数（参见清单 10-37）。我们在清单 10-52 中对此进行考察。

```text
2147 static long wb_check_start_all(struct bdi_writeback *wb)
2148 {
2149          long nr_pages;
2150
2151          if (!test_bit(WB_start_all, &wb->state))
2152                  return 0;
2153
2154          nr_pages = get_nr_dirty_pages();
2155          if (nr_pages) {
2156                  struct wb_writeback_work work = {
2157                          .nr_pages       = wb_split_bdi_pages(wb, nr_pages),
2158                          .sync_mode      = WB_SYNC_NONE,
2159                          .range_cyclic   = 1,
2160                          .reason         = wb->start_all_reason,
2161                    };
2162
2163                  nr_pages = wb_writeback(wb, &work);
2164           }
2165
2166          clear_bit(WB_start_all, &wb->state);
2167          return nr_pages;
2168 }
Listing 10-52: fs/fs-writeback.c: wb_check_start_all()
```

该函数使用 get_nr_dirty_pages() 获取脏页数量的估计值，建立一个 struct wb_writeback_work 对象，并通过 wb_split_bdi_pages() 指定页数应根据描述回写的 struct bdi_writeback 对象的写带宽进行缩放。这是专门为实现 cgroup 介导的回写而设计的，超出了本书的范围，因此我们不会对此进行深入考察。

<!-- page: 882 -->

该工作是循环的，因此我们将每个相关页缓存条目的 struct address_space->writeback_index 设置为应恢复回写的下一个索引（有关更多细节，参见清单 10-25 周围的讨论）。

只有当 struct bdi_writeback->state 中设置了 WB_start_all 标志时，才会执行该工作，并在完成后清除该标志。我们已经确保在任何时刻只有一个这样的操作在进行中（有关细节，参见清单 10-37 周围的讨论）。

最终，该函数与每个发起文件系统回写的函数一样，委托给 wb_writeback()（参见清单 10-55）。

wb_check_background_flush() 函数检查是否超过了由 vm.dirty_background_bytes 或 vm.dirty_background_ratio 建立的后台回写限制。我们在清单 ?? 中对此进行考察。

```text
2095 static long wb_check_background_flush(struct bdi_writeback *wb)
2096 {
2097          if (wb_over_bg_thresh(wb)) {
2098
2099                  struct wb_writeback_work work = {
2100                          .nr_pages       = LONG_MAX,
2101                          .sync_mode      = WB_SYNC_NONE,
2102                          .for_background = 1,
2103                          .range_cyclic   = 1,
2104                          .reason         = WB_REASON_BACKGROUND,
2105                    };
2106
2107                  return wb_writeback(wb, &work);
2108           }
2109
2110          return 0;
2111 }
Listing 10-53: fs/fs-writeback.c: wb_check_background_flush()
```

该函数通过 wb_over_bg_thresh() 确定是否超过了后台回写阈值。我们在第 10.14 节和清单 10-103 中对此进行考察。如果超过了限制，我们将对附加到该 struct bdi_writeback 的所有脏页执行后台回写。

我们通过设置 for_background 标志来指示该操作是用于后台回写的。

上述函数仅在请求同步或触发后台回写时运行，而回写真正的主力是 wb_check_old_data_flush()，它执行普通的周期性回写。我们在清单 ?? 中对此进行考察。

```text
2113 static long wb_check_old_data_flush(struct bdi_writeback *wb)
2114 {
2115          unsigned long expired;
2116          long nr_pages;
2117
```

<!-- page: 883 -->

```text
2118           /*
2119           * When set to zero, disable periodic writeback
2120            */
2121          if (!dirty_writeback_interval)
2122                  return 0;
2123
2124          expired = wb->last_old_flush +
2125                          msecs_to_jiffies(dirty_writeback_interval * 10);
2126          if (time_before(jiffies, expired))
2127                  return 0;
2128
2129          wb->last_old_flush = jiffies;
2130          nr_pages = get_nr_dirty_pages();
2131
2132          if (nr_pages) {
2133                  struct wb_writeback_work work = {
2134                          .nr_pages       = nr_pages,
2135                          .sync_mode      = WB_SYNC_NONE,
2136                          .for_kupdate    = 1,
2137                          .range_cyclic   = 1,
2138                          .reason         = WB_REASON_PERIODIC,
2139                    };
2140
2141                  return wb_writeback(wb, &work);
2142           }
2143
2144          return 0;
2145 }
Listing 10-54: fs/fs-writeback.c: wb_check_old_data_flush()
```

vm.dirty_expire_centisecs 可调参数维护在全局变量 dirty_writeback_interval 中。如果将其设置为零，这意味着周期性回写被禁用，因此该函数直接退出。

否则，在继续执行周期性回写之前，我们会检查 struct bdi_writeback->last_old_flush 是否比 vm.dirty_expire_centisecs 更新。如果是，我们中止该操作，这有助于我们避免无谓地检查那些尚未达到过期条件的 inode。

我们通过设置 for_kupdate 标志来指示该回写是标准的过期 inode 周期性回写。出于历史原因，这种形式的回写可以被称为“kupdate”回写。

同样，我们发起对所有脏页的循环回写，并将繁重的工作委托给 wb_writeback()，我们在清单 10-55 中对此进行考察（省略了超出范围的跟踪和块设备 plug 钩子）。

```text
1973 /*
1974   * Explicit flushing or periodic writeback of "old" data.
1975   *
```

<!-- page: 884 -->

```text
1976   * Define "old": the first time one of an inode's pages is dirtied, we mark
the
1977   * dirtying-time in the inode's address_space.  So this periodic writeback
code
1978   * just walks the superblock inode list, writing back any inodes which are
1979   * older than a specific point in time.
1980   *
1981   * Try to run once per dirty_writeback_interval.  But if a writeback event
1982   * takes longer than a dirty_writeback_interval interval, then leave a
1983   * one-second gap.
1984   *
1985   * dirtied_before takes precedence over nr_to_write.  So we'll only write back
1986   * all dirty pages if they are all attached to "old" mappings.
1987   */
1988 static long wb_writeback(struct bdi_writeback *wb,
1989                           struct wb_writeback_work *work)
1990 {
1991          long nr_pages = work->nr_pages;
1992          unsigned long dirtied_before = jiffies;
1993          struct inode *inode;
1994          long progress;
...
1998          spin_lock(&wb->list_lock);
1999          for (;;) {
2000                    /*
2001                   * Stop writeback when nr_pages has been consumed
2002                     */
2003                  if (work->nr_pages <= 0)
2004                          break;
2005
2006                    /*
2007                   * Background writeout and kupdate-style writeback may
2008                   * run forever. Stop them if there is other work to do
2009                   * so that e.g. sync can proceed. They'll be restarted
2010                   * after the other works are all done.
2011                     */
2012                  if ((work->for_background || work->for_kupdate) &&
2013                      !list_empty(&wb->work_list))
2014                          break;
2015
2016                    /*
2017                   * For background writeout, stop when we are below the
2018                   * background dirty threshold
2019                     */
2020                  if (work->for_background && !wb_over_bg_thresh(wb))
2021                          break;
2022
```

<!-- page: 885 -->

```text
2023                    /*
2024                   * Kupdate and background works are special and we want to
2025                   * include all inodes that need writing. Livelock avoidance is
2026                   * handled by these works yielding to any other work so we are
2027                   * safe.
2028                     */
2029                  if (work->for_kupdate) {
2030                          dirtied_before = jiffies -
2031                                  msecs_to_jiffies(dirty_expire_interval * 10);
2032                  } else if (work->for_background)
2033                          dirtied_before = jiffies;
...
2036                  if (list_empty(&wb->b_io))
2037                          queue_io(wb, work, dirtied_before);
2038                  if (work->sb)
2039                          progress = writeback_sb_inodes(work->sb, wb, work);
2040                    else
2041                          progress = __writeback_inodes_wb(wb, work);
...
2044                    /*
2045                   * Did we write something? Try for more
2046                     *
2047                   * Dirty inodes are moved to b_io for writeback in batches.
2048                   * The completion of the current batch does not necessarily
2049                   * mean the overall work is done. So we keep looping as long
2050                   * as made some progress on cleaning pages or inodes.
2051                     */
2052                  if (progress)
2053                          continue;
2054                    /*
2055                   * No more inodes for IO, bail
2056                     */
2057                  if (list_empty(&wb->b_more_io))
2058                          break;
2059                    /*
2060                   * Nothing written. Wait for some inode to
2061                   * become available for writeback. Otherwise
2062                   * we'll just busyloop.
2063                     */
...
2065                  inode = wb_inode(wb->b_more_io.prev);
2066                  spin_lock(&inode->i_lock);
2067                  spin_unlock(&wb->list_lock);
2068                  /* This function drops i_lock... */
2069                  inode_sleep_on_writeback(inode);
2070                  spin_lock(&wb->list_lock);
2071           }
```

<!-- page: 886 -->

```text
2072          spin_unlock(&wb->list_lock);
...
2075          return nr_pages - work->nr_pages;
2076 }
Listing 10-55: fs/fs-writeback.c: wb_writeback()
```

**注** 从现在开始，我们将把标准的周期性后台回写称为 kupdate，以将其与因超过 vm.background_ratio 或 vm.background_bytes 后台脏页限制而执行的后台回写明确区分开来。

该函数循环执行，直到满足以下任一条件：struct wb_writeback_work->nr_pages 字段小于或等于零，表明工作已完成；任务是后台或 kupdate 回写，但存在更高优先级的待处理工作；任务正在执行后台回写，但已达到阈值；或者最后，没有取得任何进展。

我们在图 10-10 中考察了该函数逻辑的细节。

![Vector illustrations or tables on PDF page 886](../images/page-0886-vector-snapshot.png)

<!-- page: 887 -->

当满足以下条件时，工作完成：

```text
struct wb_writeback_work->nr_pages ≤0.
```

是

完成？退出

否

其他

工作类型？

```text
Background                      kupdate
```

存在其他更高优先级的工作

```text
if struct bdi_writeback->work_list
```

非空。

```text
Exit, wb_workfn()
```

是 将立即

有其他工作？

退出 重新调度

否

```text
No, Background
No, kupdate
wb_over_bg_thresh()?
Yes, update
dirtied_before
```

检查所有 inode

```text
Examine all inodes older
than vm.dirty_expire_centisecs
```

如果

```text
struct bdi_writeback->b_io is non-empty.
```

则存在待处理 I/O

否

```text
queue_io()                  Pending I/O?
```

是

如果

Superblock?

```text
struct wb_writeback_work->sb is non-NULL.
```

则指定了超级块

否 是

Per-SB

```text
writeback_sb_inodes()           __writeback_inodes_wb()
```

是

有进展？

否

否 是

```text
b_more_io?              Exit
struct bdi_writeback->b_more_io
inode_sleep_on_writeback() on eldest
```

inode 可能已设置 I_SYNC。

```text
b_more_io inode to wait for I_SYNC.
Figure 10-10: wb_writeback() Logic
```

![Vector illustrations or tables on PDF page 887](../images/page-0887-vector-snapshot.png)

<!-- page: 888 -->

**注** 这里需要注意的一个重要细微差别是，dirtied_before 参数在循环开始之前被设置。因此，循环开始后变脏的任何 inode 都会被处理，从而避免新 inode 导致循环无限继续而引发的活锁。然而，如果这是后台或 kupdate 回写，如下所述，该值会被更新。

该函数在循环中运行，处理由 wb_workfn() 调用的函数所指定的所有待处理工作（参见清单 10-44），其调用图可在图 10-8 中观察到。

请注意，当该函数在 struct bdi_writeback->work_list 中遇到待处理工作项时，它会依赖于此并退出，以便 wb_workfn() 可以立即重新调用 flusher 线程来处理待处理工作，并将其优先级置于任何后台或 kupdate 回写之上。

同样，writeback_sb_inodes() 和 __writeback_inodes_wb() 会定期退出，以检查终止条件，例如对于后台回写任务，后台回写阈值不再被超过（通过 wb_over_bg_thresh() 检查，我们在第 10.14 节和清单 10-103 中对此进行了考察）。

如果这是后台回写，dirtied_when 参数会被重置为当前时间，从而允许对 newly dirtied inodes（新变脏的 inode）进行回写，直到脏页数量降低到后台脏页阈值以下。同样，kupdate 回写调用会检查 inode 是否早于当前时间减去 vm.dirty_expire_centisecs，并在每次循环中更新此时间。其他形式的回写不会重置此时间。

正是在这里执行 queue_io() 的核心调用（参见清单 10-46），随后调用 writeback_sb_inodes()（参见清单 10-57）或 __writeback_inodes_wb()（参见清单 10-56）。前者是向特定超级块进行回写的关键函数，后者会为每个 inode 的超级块单独调用前者。

我们按超级块对 inode 进行分区，因为在回写操作期间，我们需要锁定每个超级块以防止其被卸载。__writeback_inodes_wb() 会为每个 inode 的超级块获取此锁，我们将在清单 10-56 中对此进行考察。

正如在 move_expired_inodes()（由 queue_io() 调用）的清单（清单 10-47）周围所讨论的那样，排队的 inode 列表是按超级块排序的，因此我们在处理 inode 时已经自然地拥有这种顺序。

由于在此操作期间可能有更多 inode 变脏，只要 writeback_sb_inodes() 取得进展，此函数就会继续循环。

如果没有取得进展，那么我们会检查一种边缘情况：由于各种原因（我们将在探索 writeback_sb_inodes() 时很快考察这些原因）导致 inode 无法被处理，因此它们被追加到 struct bdi_writeback->b_more_io 中。

这可能是由于并发回写进程已被启动所致。当 inode 被提交给 writeback_sb_inodes() 时，其 i_state 字段会被更新并设置 I_SYNC 标志，该标志只有在 inode 的所有脏页簇都已提交给底层块设备进行回写后才会被清除。

![Vector illustrations or tables on PDF page 888](../images/page-0888-vector-snapshot.png)

<!-- page: 889 -->

如果上述情况未发生，导致 inode 被转移到 struct bdi_writeback->b_more_io，那么等待我们计划处理的下一个 inode 的 I/O 被提交是合理的，以避免在 wb_writeback() 中潜在地陷入忙循环。

这是通过 inode_sleep_on_writeback() 实现的，该函数会使进程睡眠，直到该标志被清除（如果它确实当前被设置）。

接下来，我们考察执行所有已调度回写的 inode 所拥有的所有超级块回写的函数 __writeback_inodes_wb()，我们在清单 10-56 中对其进行考察。

```text
1917 static long __writeback_inodes_wb(struct bdi_writeback *wb,
1918                                    struct wb_writeback_work *work)
1919 {
1920          unsigned long start_time = jiffies;
1921          long wrote = 0;
1922
1923          while (!list_empty(&wb->b_io)) {
1924                  struct inode *inode = wb_inode(wb->b_io.prev);
1925                  struct super_block *sb = inode->i_sb;
1926
1927                  if (!trylock_super(sb)) {
1928                            /*
1929                           * trylock_super() may fail consistently due to
1930                           * s_umount being grabbed by someone else. Don't use
1931                           * requeue_io() to avoid busy retrying the inode/sb.
1932                              */
1933                          redirty_tail(inode, wb);
1934                          continue;
1935                    }
1936                  wrote += writeback_sb_inodes(sb, wb, work);
1937                  up_read(&sb->s_umount);
1938
1939                  /* refer to the same tests at the end of writeback_sb_inodes
*/
1940                  if (wrote) {
1941                          if (time_is_before_jiffies(start_time + HZ / 10UL))
1942                                  break;
1943                          if (work->nr_pages <= 0)
1944                                  break;
1945                    }
1946           }
1947          /* Leave any unwritten inodes on b_io */
1948          return wrote;
1949 }
Listing 10-56: fs/fs-writeback.c: __writeback_inodes_wb()
```

<!-- page: 890 -->

此函数简单地遍历 struct bdi_writeback->b_io 中的每个 inode，反向工作，因此从最旧的 inode 到最新的 inode 进行处理。

然后，它尝试通过 trylock_super() 获取 inode 的 struct super_block->s_umount 锁。它不会等待此锁，如果锁不能立即获得，inode 会立即被“重新变脏”，即通过 redirty_tail() 放置在 struct bdi_writeback->b_dirty 列表上（我们将在清单 10-59 中稍后考察这一点）。

然后，每个 inode 都会通过核心函数 writeback_sb_inodes() 进行回写（参见清单 10-57）。此函数返回成功调度回写的页数，我们累加这些页数并最终返回给调用者。

此函数受到速率限制（类似于 writeback_sb_inodes()），假设至少回写了 1 页，则每次迭代之间的间隔硬编码为最大十分之一秒（即我们处理所有 inode，直到至少取得 1 页的进展）。此外，我们手动检查工作任务是否已完成，如果是，则提前退出。

这允许该函数定期退出到其调用者，以检查是否出现了任何会终止回写的条件。

既然我们已经考察了最终调用 writeback_sb_inodes() 的函数，现在是时候详细考察这个函数了，我们在清单 10-57 中这样做（省略了无关的跟踪钩子和实时调度器重新调度逻辑）。

```text
1763 /*
1764   * Write a portion of b_io inodes which belong to @sb.
1765   *
1766   * Return the number of pages and/or inodes written.
1767   *
1768   * NOTE! This is called with wb->list_lock held, and will
1769   * unlock and relock that for each inode it ends up doing
1770   * IO for.
1771   */
1772 static long writeback_sb_inodes(struct super_block *sb,
1773                                  struct bdi_writeback *wb,
1774                                  struct wb_writeback_work *work)
1775 {
1776          struct writeback_control wbc = {
1777                  .sync_mode              = work->sync_mode,
1778                  .tagged_writepages      = work->tagged_writepages,
1779                  .for_kupdate            = work->for_kupdate,
1780                  .for_background         = work->for_background,
1781                  .for_sync               = work->for_sync,
1782                  .range_cyclic           = work->range_cyclic,
1783                  .range_start            = 0,
1784                  .range_end              = LLONG_MAX,
1785           };
1786          unsigned long start_time = jiffies;
```

<!-- page: 891 -->

```text
1787          long write_chunk;
1788          long total_wrote = 0;  /* count both pages and inodes */
Listing 10-57: fs/fs-writeback.c: writeback_sb_inodes() preface
```

如第 10.10 节所述，回写核心使用 struct writeback_control 对象来管理该过程（在清单 10-24 中探索），我们必须基于 struct wb_writeback_work 参数生成该对象。

我们通过适当设置 range_start 和 range_end 来始终指定脏 inode 的整个范围。对于仅跨越属于某个 inode 的页簇子集的回写，必须使用由 fsync() 和相关 API 执行的写文件回写（参见第 10.13 节）。

在此阶段，我们不指定 nr_to_write 参数，我们将在函数后面基于经验确定的“块大小”来指定该参数，我们将在下面讨论这一点。

我们在继续执行从清单 10-58 开始的核心回写循环之前，使用全局 jiffies 值记录开始时间。

```text
1790          while (!list_empty(&wb->b_io)) {
1791                  struct inode *inode = wb_inode(wb->b_io.prev);
1792                  struct bdi_writeback *tmp_wb;
1793                  long wrote;
1794
1795                  if (inode->i_sb != sb) {
1796                          if (work->sb) {
1797                                     /*
1798                                   * We only want to write back data for this
1799                                   * superblock, move all inodes not belonging
1800                                   * to it back onto the dirty list.
1801                                      */
1802                                  redirty_tail(inode, wb);
1803                                  continue;
1804                            }
1805
1806                            /*
1807                           * The inode belongs to a different superblock.
1808                           * Bounce back to the caller to unpin this and
1809                           * pin the next superblock.
1810                              */
1811                          break;
1812                    }
1813
1814                    /*
1815                   * Don't bother with new inodes or inodes being freed, first
1816                   * kind does not need periodic writeout yet, and for the
latter
1817                   * kind writeout is handled by the freer.
1818                     */
```

<!-- page: 892 -->

```text
1819                  spin_lock(&inode->i_lock);
1820                  if (inode->i_state & (I_NEW | I_FREEING | I_WILL_FREE)) {
1821                          redirty_tail_locked(inode, wb);
1822                          spin_unlock(&inode->i_lock);
1823                          continue;
1824                    }
1825                  if ((inode->i_state & I_SYNC) && wbc.sync_mode != WB_SYNC_ALL)
{
1826                            /*
1827                           * If this inode is locked for writeback and we are
not
1828                           * doing writeback-for-data-integrity, move it to
1829                           * b_more_io so that writeback can proceed with the
1830                           * other inodes on s_io.
1831                              *
1832                           * We'll have another go at writing back this inode
1833                           * when we completed a full scan of b_io.
1834                              */
1835                          requeue_io(inode, wb);
1836                          spin_unlock(&inode->i_lock);
...
1838                          continue;
1839                    }
1840                  spin_unlock(&wb->list_lock);
1841                    /*
1842                   * We already requeued the inode if it had I_SYNC set and we
1843                   * are doing WB_SYNC_NONE writeback. So this catches only the
1844                   * WB_SYNC_ALL case.
1845                     */
1846                  if (inode->i_state & I_SYNC) {
1847                          /* Wait for I_SYNC. This function drops i_lock... */
1848                          inode_sleep_on_writeback(inode);
1849                          /* Inode may be gone, start again */
1850                          spin_lock(&wb->list_lock);
1851                          continue;
1852                    }
Listing 10-58: fs/fs-writeback.c: writeback_sb_inodes() initial checks
```

我们遍历 struct bdi_writeback->b_io 列表中的每个 struct inode，从列表的尾部向前遍历，因此首先获取最旧的 inode，这是合适的顺序，因为目的是最小化磁盘上数据表示与其在页缓存中的状态相比的过时程度。

然后我们执行一系列初始检查，首先确保 inode 属于超级块。这一点很重要，因为我们进入此函数时超级块已锁定以防止卸载，因此必须绝对限制自己只处理属于指定超级块的 inode。

<!-- page: 893 -->

为了将此检查置于上下文中，我们查看 writeback_sb_inodes() 是从哪里调用的。它要么由 __writeback_inodes_wb() 调用（参见清单 10-56），要么由 wb_writeback() 调用（参见清单 10-55）。

在前一种情况下，__writeback_inodes_wb() 由 writeback_inodes_wb() 调用，后者指定一个未指定 sb 的 struct wb_writeback_work 对象，并反向遍历 inode，调用 writeback_sb_inodes() 并指定 struct inode->i_sb 的超级块；或者通过 wb_writeback() 调用，同样仅在未指定 struct wb_writeback_work->sb 时发生。

当我们通过 move_expired_inodes() 将 inode 入队时（参见清单 10-47，注意此函数由清单 10-46 中显示的 queue_io() 调用），我们确保 inode 按超级块分组。

因此，在通过 __writeback_inodes_wb() 产生的回写情况下，对 work->sb 的测试并不适用，此检查简单地跳出循环（从而退出函数），这导致 __writeback_inodes_wb() 迭代到下一个已锁定以防止卸载的超级块。

剩下的情况是从 wb_writeback() 调用（参见清单 10-55），其中指定了 struct wb_writeback_work->sb。struct wb_writeback_work->sb 参数在两个地方设置——__writeback_inodes_sb_nr()（参见清单 10-42）和 sync_inodes_sb()（参见清单 10-39），它们分别由 sync() 或 syncfs() 系统调用引发，前者遍历所有超级块，后者限制为单个超级块。

我们可以从图 10-7 中观察到这些函数如何入队工作并唤醒回写刷新线程。

在这些实例中的每一个中，当通过 queue_io() 入队工作时，属于另一个超级块的 inode 确实可能被入队进行回写，我们只是将它们追加到 struct bdi_writeback->b_dirty 列表中。

由于我们可以依赖 inode 按超级块分区，通过每次遇到不相关的 inode 时简单地继续循环，我们最终会到达需要回写的 inode。

由于我们不断“重新弄脏”这些 inode，它们最终会被再次拾取。如果它们是属于同步指定的 struct wb_writeback_work 任务的 inode，该任务位于 struct bdi_writeback->work_list 中，它们将被简单地调度为稍后由 wb_workfn() 处理（参见清单 10-44）；如果它们特定于后台或 kupdate 刷新，它们将由 wb_workfn() 最后处理，因此会被稍后入队。我们可以从图 10-10 中看到此逻辑如何融入 wb_writeback()。

“重新弄脏”过程由清单 10-59 中显示的 redirty_tail() 执行。

```text
1308 static void redirty_tail(struct inode *inode, struct bdi_writeback *wb)
1309 {
1310          spin_lock(&inode->i_lock);
1311          redirty_tail_locked(inode, wb);
1312          spin_unlock(&inode->i_lock);
1313 }
Listing 10-59: fs/fs-writeback.c: redirty_tail()
```

![Vector illustrations or tables on PDF page 893](../images/page-0893-vector-snapshot.png)

<!-- page: 894 -->

### 这会锁定 inode，并将实际的重新弄脏操作推迟到 Listing 10-60 中展示的 redirty_tail_locked() 函数中执行。

```text
1284 /*
1285   * Redirty an inode: set its when-it-was dirtied timestamp and move it to the
1286   * furthest end of its superblock's dirty-inode list.
1287   *
1288   * Before stamping the inode's ->dirtied_when, we check to see whether it is
1289   * already the most-recently-dirtied inode on the b_dirty list.  If that is
1290   * the case then the inode must have been redirtied while it was being written
1291   * out and we don't reset its dirtied_when.
1292   */
1293 static void redirty_tail_locked(struct inode *inode, struct bdi_writeback *wb)
1294 {
1295          assert_spin_locked(&inode->i_lock);
1296
1297          if (!list_empty(&wb->b_dirty)) {
1298                  struct inode *tail;
1299
1300                  tail = wb_inode(wb->b_dirty.next);
1301                  if (time_before(inode->dirtied_when, tail->dirtied_when))
1302                          inode->dirtied_when = jiffies;
1303           }
1304          inode_io_list_move_locked(inode, wb, &wb->b_dirty);
1305          inode->i_state &= ~I_SYNC_QUEUED;
1306 }
Listing 10-60: fs/fs-writeback.c: redirty_tail_locked()
```

最终，该函数使用 inode_io_list_move_locked() 将 inode 移动到 struct bdi_writeback->b_dirty 列表的尾部，并清除其 I_SYNC_QUEUED 标志，以表明该 inode 不再排队等待回写（该标志由 Listing 10-47 中展示的 move_expired_inodes() 设置）。

**注意** 尽管名为 redirty_tail_locked()，但 inode_io_list_move_locked() 函数最终调用的是 list_move() 而不是 list_move_tail()，这意味着 inode 实际上被放置在 struct bdi_writeback->b_dirty 的头部，而不是尾部。然而，由于我们是反向处理 inode 的，因此该 inode 实际上被放置在这个列表的末尾，所以在概念上确实是其尾部。

我们必须小心处理这里的 inode 时间戳，保持 struct bdi_writeback->b_dirty 上 inode 按年龄顺序排列至关重要，因此在将 inode 放置在该列表头部之前，我们会检查现有的头部。如果它比当前 inode 更旧（即它是该列表中之前最年轻的条目），我们会将其重新标记为当前时间。

回到我们在 Listing 10-58 中检查的 writeback_sb_inodes() 初始检查逻辑，接下来我们获取 struct inode->i_lock，因为我们希望在检查后续状态时保持 inode 稳定。

<!-- page: 895 -->

我们检查 inode 是否是新创建的、正在释放或即将被释放。正如注释所暗示的，这些情况都不表示当前需要回写。由于我们已经持有 inode 的锁，我们直接使用 redirty_tail_locked() 重新弄脏该 inode，然后解锁并继续处理下一个 inode。

最后，我们检查 inode 已经正在被处理回写的情况。如果 writeback_single_inode() 被触发以立即回写某个 inode，则可能发生这种情况。

为了简洁起见，我们不详细检查 writeback_single_inode()，但大体上它模仿 writeback_sb_inodes()，只是明确地仅回写单个 inode，并使用用户指定的 struct writeback_control 对象。

在这些调用之间，inode 通过 I_SYNC 状态标志进行序列化，该标志在此检查成功完成后立即设置。

我们必须考虑这种情况的两种变体——一种是需要同步的情况，即回写完成意味着数据实际上已写回磁盘，而不仅仅是被调度为写回；另一种是不需要同步的情况。这由 struct wb_writeback_work->sync_mode 被设置为 enum writeback_sync_mode 值 WB_SYNC_ALL 来指示。

在不需要同步的情况下，我们可以简单地使用 requeue_io() 将 inode 重新排队以便稍后处理，将其放置在 struct bdi_writeback->b_more_io 列表中，requeue_io() 非常简单地将 inode 移动到该列表，如 Listing ?? 所示。

```text
1315 /*
1316   * requeue inode for re-scanning after bdi->b_io list is exhausted.
1317   */
1318 static void requeue_io(struct inode *inode, struct bdi_writeback *wb)
1319 {
1320          inode_io_list_move_locked(inode, wb, &wb->b_more_io);
1321 }
Listing 10-61: fs/fs-writeback.c: requeue_io()
```

您可以在 Figure 10-10 中观察 struct bdi_writeback->b_more_io 列表在 wb_writeback()（参见 Listing 10-55）中是如何被处理的。请注意，该列表中的所有条目都会在下次调用 queue_io()（参见 Listing 10-46）时立即被排队。

然而，如果我们确实需要同步，我们不会移动 inode，而是通过 inode_sleep_on_writeback() 等待回写过程完成。

完成这些检查后，我们准备在 writeback_sb_inodes() 中继续调度实际的回写，我们在 Listing 10-62 中对此进行检查。

```text
1854                  inode->i_state |= I_SYNC;
1855                  wbc_attach_and_unlock_inode(&wbc, inode);
1856
1857                  write_chunk = writeback_chunk_size(wb, work);
1858                  wbc.nr_to_write = write_chunk;
1859                  wbc.pages_skipped = 0;
```

![Vector illustrations or tables on PDF page 895](../images/page-0895-vector-snapshot.png)

<!-- page: 896 -->

```text
1860
1861                    /*
1862                   * We use I_SYNC to pin the inode in memory. While it is set
1863                   * evict_inode() will wait so the inode cannot be freed.
1864                     */
1865                  __writeback_single_inode(inode, &wbc);
1866
1867                  wbc_detach_inode(&wbc);
1868                  work->nr_pages -= write_chunk - wbc.nr_to_write;
1869                  wrote = write_chunk - wbc.nr_to_write - wbc.pages_skipped;
1870                  wrote = wrote < 0 ? 0 : wrote;
1871                  total_wrote += wrote;
...
Listing 10-62: fs/fs-writeback.c: writeback_sb_inodes() writeback
```

我们通过 I_SYNC 标记正在被处理回写的 inode，防止内核的其他部分同时尝试回写（即 writeback_single_inode()），也防止尝试从内存中驱逐 inode 元数据。

该函数调用 wbc_attach-and_unlock_inode()，由于这与 cgroup 调节的回写有关，超出了我们这里的讨论范围，但请注意，正如函数名所暗示的那样，它会释放 inode 锁。

正是在这一点，我们通过 writeback_chunk_size() 确定要回写多少页。这确定了一次操作尝试回写的页数。请注意，对于同步的回写工作（即 struct wb_writeback_work->sync_mode 设置为 WB_SYNC_ALL）或那些设置了 struct wb_writeback_work->tagged_writeback 的任务，这种分块不适用（这适用于 __writeback_inodes_sb_nr() 和 sync_inodes_wb()，两者都由 sync() 和/或 syncfs() 系统调用触发）。

我们将 writeback_chunk_size() 的描述推迟到 Section 10.14 中的 Listing 10-102，因为这直接涉及内核中的脏页写入限速逻辑。

同样，wbc_detach_inode() 函数与 cgroup 回写功能有关，因此超出了本书的范围。最后，实际的回写在 __writeback_single_inode() 中执行，我们在下面的 Listing 10-67 中对此进行检查。在回写启动后，统计信息会相应更新——struct wb_writeback_work->nr_pages 会减去已回写或跳过的页数，而实际写入的总页数会加到 total_write 计数器中，该计数器最终返回给调用者。

最后，我们在 Listing 10-63 中检查核心循环末尾的回写后处理。

```text
1886                    /*
1887                   * Requeue @inode if still dirty.  Be careful as @inode may
1888                   * have been switched to another wb in the meantime.
1889                     */
1890                  tmp_wb = inode_to_wb_and_lock_list(inode);
```

<!-- page: 897 -->

```text
1891                  spin_lock(&inode->i_lock);
1892                  if (!(inode->i_state & I_DIRTY_ALL))
1893                            total_wrote++;
1894                  requeue_inode(inode, tmp_wb, &wbc);
1895                  inode_sync_complete(inode);
1896                  spin_unlock(&inode->i_lock);
1897
1898                  if (unlikely(tmp_wb != wb)) {
1899                          spin_unlock(&tmp_wb->list_lock);
1900                          spin_lock(&wb->list_lock);
1901                    }
1902
1903                    /*
1904                   * bail out to wb_writeback() often enough to check
1905                   * background threshold and other termination conditions.
1906                     */
1907                  if (total_wrote) {
1908                          if (time_is_before_jiffies(start_time + HZ / 10UL))
1909                                  break;
1910                          if (work->nr_pages <= 0)
1911                                  break;
1912                    }
1913           }
1914          return total_wrote;
1915 }
Listing 10-63: fs/fs-writeback.c: writeback_sb_inodes() suffix
```

我们首先查找与 inode 关联的当前 struct bdi_writeback 对象。如果启用了 cgroup 中介的回写（cgroup-mediate writeback），该对象可能会发生变化，我们会对此进行相应的处理（尽管本书不讨论此主题）。此外，如果 inode 元数据本身被回写，我们也会递增 total_wrote。

在此处调用了两个关键函数——requeue_inode()，它确定 inode 是否需要重新入队，或者其回写是否已完成，我们将在清单 10-64 中对其进行考察；以及 inode_sync_complete()，其核心任务是清除 inode 的 I_SYNC 标志，唤醒任何等待该标志被清除的实体。

完成上述操作后，该函数会检查自上次存储的操作开始时间以来，硬编码的十分之一秒间隔周期是否已过期。如果是，我们将跳出循环并返回到 wb_writeback()（参见清单 10-55），以便按照图 10-10 所示继续执行，以防出现导致回写终止的条件。

requeue_inode() 中的重新入队逻辑至关重要，它检查 inode 是否已完全写出、是否仍有工作剩余以及应将 inode 放置在哪里。我们将在清单 10-64 中对其进行考察（省略超出范围的脏时间处理）。

![Vector illustrations or tables on PDF page 897](../images/page-0897-vector-snapshot.png)

<!-- page: 898 -->

```text
1497 /*
1498   * Find proper writeback list for the inode depending on its current state and
1499   * possibly also change of its state while we were doing writeback.  Here we
1500   * handle things such as livelock prevention or fairness of writeback among
1501   * inodes. This function can be called only by flusher thread - noone else
1502   * processes all inodes in writeback lists and requeueing inodes behind
flusher
1503   * thread's back can have unexpected consequences.
1504   */
1505 static void requeue_inode(struct inode *inode, struct bdi_writeback *wb,
1506                            struct writeback_control *wbc)
1507 {
1508          if (inode->i_state & I_FREEING)
1509                  return;
1510
1511           /*
1512           * Sync livelock prevention. Each inode is tagged and synced in one
1513           * shot. If still dirty, it will be redirty_tail()'ed below.  Update
1514           * the dirty time to prevent enqueue and sync it again.
1515            */
1516          if ((inode->i_state & I_DIRTY) &&
1517              (wbc->sync_mode == WB_SYNC_ALL || wbc->tagged_writepages))
1518                  inode->dirtied_when = jiffies;
1519
1520          if (wbc->pages_skipped) {
1521                    /*
1522                   * writeback is not making progress due to locked
1523                   * buffers. Skip this inode for now.
1524                     */
1525                  redirty_tail_locked(inode, wb);
1526                  return;
1527           }
1528
1529          if (mapping_tagged(inode->i_mapping, PAGECACHE_TAG_DIRTY)) {
1530                    /*
1531                   * We didn't write back all the pages.  nfs_writepages()
1532                   * sometimes bales out without doing anything.
1533                     */
1534                  if (wbc->nr_to_write <= 0) {
1535                          /* Slice used up. Queue for next turn. */
1536                          requeue_io(inode, wb);
1537                  } else {
1538                            /*
1539                           * Writeback blocked by something other than
1540                           * congestion. Delay the inode for some time to
1541                           * avoid spinning on the CPU (100% iowait)
1542                           * retrying writeback of the dirty page/inode
```

<!-- page: 899 -->

```text
1543                           * that cannot be performed immediately.
1544                              */
1545                          redirty_tail_locked(inode, wb);
1546                    }
1547          } else if (inode->i_state & I_DIRTY) {
1548                    /*
1549                   * Filesystems can dirty the inode during writeback operations
,
1550                   * such as delayed allocation during submission or metadata
1551                   * updates after data IO completion.
1552                     */
1553                  redirty_tail_locked(inode, wb);
...
1558          } else {
1559                  /* The inode is clean. Remove from writeback lists. */
1560                  inode_cgwb_move_to_attached(inode, wb);
1561           }
1562 }
Listing 10-64: fs/fs-writeback.c: requeue_inode()
```

此函数处理每个 inode，确定是通过 redirty_tail_locked()（参见清单 10-60）将其重新放置回 struct bdi_writeback->b_dirty 列表，通过 requeue_io()（参见清单 ??）将其重新入队到 struct bdi_writeback->b_more_io 列表，还是通过 inode_cgwb_move_to_attached()（参见清单 10-65）将其完全从这些列表中移除。

### 我们在图 10-11 中探讨了该函数的逻辑。

![Vector illustrations or tables on PDF page 899](../images/page-0899-vector-snapshot.png)

<!-- page: 900 -->

是

```text
inode is I_FREEING?
Leave on b_io,
```

evictor will handle.

否

如果这是一个同步更新（WB_SYNC_ALL

```text
or work->tagged_writepages
```

is specified），则存在活锁风险。

是

同步更新？将 dirtied_when 更新为当前时间。

否

是

跳过的页？通过

```text
redirty_tail_locked()
```

重新标记为脏

否

否

是 inode 脏页？

```text
wbc->nr_to_write≤0?
```

否

是

是

```text
Requeue via requeue_io()
```

脏 inode？

否

通过

```text
inode_cgwb_move_to_attached()
Figure 10-11: requeue_inode() Logic
```

从列表移除

我们首先检查 inode 是否正在被释放，如果是，则我们无需做任何事情，因为它最终会被驱逐。此外，回写代码其他地方的逻辑会跳过正在释放的 inode，因此这对回写没有实质性影响。

然后我们涵盖了一个特殊情况，即在执行同步回写时，我们试图避免活锁，因为在同步回写过程中，inode 可能会被不断重新标记为脏并被再次处理。我们通过将 struct inode->dirtied_when 时间戳重置为当前时间来避免这种情况，这导致这些 inode 在 wb_writeback() 的下一轮循环中不会被再次加入队列（参见清单 10-55），如图 10-10 所示。

接下来，我们确定在回写过程中是否有任何页因文件系统拒绝执行回写而被跳过，该计数维护在 struct writeback_control->pages_skipped 中。如果是，则我们此时无法在该 inode 上取得进一步进展（可能需要先释放锁才能继续），因此我们通过 redirty_tail_locked() 将相关 inode 重新标记为脏（参见清单 10-60）。

然后我们考虑 inode 仍然为脏的情况——在这种情况下，我们必须重新加入该 inode 的队列，因为它尚未完成其回写 I/O。

我们首先使用与 inode 的 struct address_space 关联的 xarray，通过 mapping_tagged() 确定是否有任何 inode 页簇仍然为脏。如果是，则我们基于脏数据仍然存在的前提继续处理。

![Vector illustrations or tables on PDF page 900](../images/page-0900-vector-snapshot.png)

<!-- page: 901 -->

在这种情况下，如果我们只是写入达到或超过当前指定的块大小，我们通过 requeue_io() 将 I/O 重新加入队列以便后续运行（参见清单 ??）。

如果并非因为被回写的‘切片’数据不足以回写整个 inode，我们采取安全路线，简单地通过 redirty_tail_locked() 将 inode 重新标记为脏。

如果与 inode 关联的页簇没有脏页，但 inode 仍被标记为脏，则这表明 inode 元数据本身需要回写，因此在这种情况下我们也通过 redirty_tail_locked() 将其重新标记为脏。

最后，如果认为不需要重新加入队列，我们使用 inode_cgwb_move_to_attached() 将 inode 从所有列表中移除，如清单 10-65 所示。

```text
270  /**
271   * inode_cgwb_move_to_attached - put the inode onto wb->b_attached list
272   * @inode: inode of interest with i_lock held
273   * @wb: target bdi_writeback
274   *
275   * Remove the inode from wb's io lists and if necessarily put onto b_attached
276   * list.  Only inodes attached to cgwb's are kept on this list.
277   */
278  static void inode_cgwb_move_to_attached(struct inode *inode,
279                                          struct bdi_writeback *wb)
280  {
281          assert_spin_locked(&wb->list_lock);
282          assert_spin_locked(&inode->i_lock);
283
284          inode->i_state &= ~I_SYNC_QUEUED;
285          if (wb != &wb->bdi->wb)
286                  list_move(&inode->i_io_list, &wb->b_attached);
287           else
288                  list_del_init(&inode->i_io_list);
289          wb_io_lists_depopulated(wb);
290  }
Listing 10-65: fs/fs-writeback.c: inode_cgwb_move_to_attached()
```

该函数首先清除 inode 的 I_SYNC_QUEUED 标志，以表明它不再位于任何队列中。移动逻辑特定于 cgroup 回写，其中 inode 的 struct bdi_writeback 可能已更改。这超出了本书的范围，因此我们更倾向于考虑它简单地从其所在的列表中移除并通过 list_del_init() 重置其列表节点的情况。

这也调用了 wb_io_lists_depopulated()，它执行 wb_io_lists_populated()（参见清单 10-48）的逆操作，并清除 struct bdi_writeback->state 字段中的 WB_has_dirty_io 标志，如清单 10-66 所示。

```text
98  static void wb_io_lists_depopulated(struct bdi_writeback *wb)
99  {
100          if (wb_has_dirty_io(wb) && list_empty(&wb->b_dirty) &&
```

<!-- page: 902 -->

```text
101              list_empty(&wb->b_io) && list_empty(&wb->b_more_io)) {
102                  clear_bit(WB_has_dirty_io, &wb->state);
103                  WARN_ON_ONCE(atomic_long_sub_return(wb->avg_write_bandwidth,
104                                          &wb->bdi->tot_write_bandwidth) < 0);
105           }
106  }
Listing 10-66: fs/fs-writeback.c: wb_io_lists_depopulated()
```

### 如果所有 struct bdi_writeback 列表都为空，这将重置 WB_has_dirty_io 标志，并更新带宽统计信息。

回到 writeback_sb_inodes()，特别是调用 writeback 的部分，如清单 10-62 所示，这会调用 __writeback_single_inode()，进而调用实际的 writeback（回写），我们在清单 10-67 中对其进行考察（省略了无关的跟踪钩子点以及超出范围的脏时间处理和 fscache 固定逻辑）。

```text
1564 /*
1565   * Write out an inode and its dirty pages (or some of its dirty pages,
depending
1566   * on @wbc->nr_to_write), and clear the relevant dirty flags from i_state.
1567   *
1568   * This doesn't remove the inode from the writeback list it is on, except
1569   * potentially to move it from b_dirty_time to b_dirty due to timestamp
1570   * expiration.  The caller is otherwise responsible for writeback list
handling.
1571   *
1572   * The caller is also responsible for setting the I_SYNC flag beforehand and
1573   * calling inode_sync_complete() to clear it afterwards.
1574   */
1575 static int
1576 __writeback_single_inode(struct inode *inode, struct writeback_control *wbc)
1577 {
1578          struct address_space *mapping = inode->i_mapping;
1579          long nr_to_write = wbc->nr_to_write;
1580          unsigned dirty;
1581          int ret;
1582
1583          WARN_ON(!(inode->i_state & I_SYNC));
...
1587          ret = do_writepages(mapping, wbc);
1588
1589           /*
1590           * Make sure to wait on the data before writing out the metadata.
1591           * This is important for filesystems that modify metadata on data
1592           * I/O completion. We don't do it for sync(2) writeback because it has
a
1593           * separate, external IO completion path and ->sync_fs for
guaranteeing
```

<!-- page: 903 -->

```text
1594           * inode metadata is written back correctly.
1595            */
1596          if (wbc->sync_mode == WB_SYNC_ALL && !wbc->for_sync) {
1597                  int err = filemap_fdatawait(mapping);
1598                  if (ret == 0)
1599                          ret = err;
1600           }
...
1615           /*
1616           * Get and clear the dirty flags from i_state.  This needs to be done
1617           * after calling writepages because some filesystems may redirty the
1618           * inode during writepages due to delalloc.  It also needs to be done
1619           * after handling timestamp expiration, as that may dirty the inode
too.
1620            */
1621          spin_lock(&inode->i_lock);
1622          dirty = inode->i_state & I_DIRTY;
1623          inode->i_state &= ~dirty;
1624
1625           /*
1626           * Paired with smp_mb() in __mark_inode_dirty().  This allows
1627           * __mark_inode_dirty() to test i_state without grabbing i_lock -
1628           * either they see the I_DIRTY bits cleared or we see the dirtied
1629           * inode.
1630            *
1631           * I_DIRTY_PAGES is always cleared together above even if @mapping
1632           * still has dirty pages.  The flag is reinstated after smp_mb() if
1633           * necessary.  This guarantees that either __mark_inode_dirty()
1634           * sees clear I_DIRTY_PAGES or we see PAGECACHE_TAG_DIRTY.
1635            */
1636          smp_mb();
1637
1638          if (mapping_tagged(mapping, PAGECACHE_TAG_DIRTY))
1639                  inode->i_state |= I_DIRTY_PAGES;
...
1648          spin_unlock(&inode->i_lock);
1649
1650          /* Don't write the inode if only I_DIRTY_PAGES was set */
1651          if (dirty & ~I_DIRTY_PAGES) {
1652                  int err = write_inode(inode, wbc);
1653                  if (ret == 0)
1654                          ret = err;
1655           }
...
1658          return ret;
1659 }
Listing 10-67: fs/fs-writeback.c: __writeback_single_inode()
```

<!-- page: 904 -->

该函数立即调用清单 10-23 和第 10.10 节中所示的 do_writepages()，以执行实际的回写。函数的其余部分在执行完成后执行维护任务。

接下来，我们讨论同步回写（synchronised writeback）的情况，且该回写并非源自 sync() 或 syncfs() 等同步系统调用。在这些情况下，等待由调用函数处理（writeback_inodes_sb()，参见清单 10-40 和 sync_inodes_sb()，参见清单 10-39），因此在这些实例中，__writeback_single_inode() 无需执行等待。对于其他同步情况，情况并非如此，我们必须显式等待，这通过 filemap_fdatawait() 实现，我们将在后续的文件回写第 10.13 节的清单 10-72 中对其进行考察。

在该函数的所有调用中，无论操作结果如何，inode 的脏标志都会在 struct inode->i_lock 下被清除。

如果我们随后发现包含该 inode 数据的至少一个页缓存页簇仍然处于脏状态，我们无论如何都会更新 inode 状态，并通过仔细的锁协商，将内存屏障与 __mark_inode_dirty()（参见清单 10-2）配对，以允许后者在无锁的情况下检查 struct inode->i_state。

最后，如果 inode 元数据是脏的，则通过 write_inode() 回写该 inode，但这超出了本书的范围。

## 10.13 文件回写

我们已经了解了回写如何以文件系统粒度进行，但还存在另一种回写方式——以文件粒度进行。

用户可以通过 fsync() 或 fdatasync() 系统调用请求将打开的文件描述符同步到磁盘，并通过 msync() 请求将 mmap() 内存映射文件的单个页同步。

**注意** 用户还可以通过 sync_file_range() 指定打开的文件描述符中单个页的同步，但由于该系统调用的使用被强烈反对（因其具有危险性），因此我们不会详细探讨它。无论如何，该系统调用最终调用的都是我们在本节中考察的相同函数。

在第 10.6 节和图 10-4 中，我们考察了这些同步方法，每种方法最终都会调用内核函数 filemap_flush()（参见清单 10-68）、file_write_and_wait_range()（参见清单 10-74）和 file_write_and_wait_range()（参见清单 10-74）。此外，我们还观察到 __writeback_single_inode()（参见清单 10-67）调用了 filemap_fdatawait()（参见清单 10-72）。

我们将逐一考察这些函数，但这里需要观察的关键点是，最终所有这些函数以及其他任何以文件粒度执行回写的函数，最终都会调用两个核心函数—— __filemap_fdatawrite_range() 和 __filemap_fdatawait_range()。

我们在图 10-12 中观察到上述每个调用最终如何调用这一对函数。

![Vector illustrations or tables on PDF page 904](../images/page-0904-vector-snapshot.png)

<!-- page: 905 -->

```text
fsync() and fdatasync()
file_write_and_wait_range()
syncfs() for blockdev                                            __writeback_single_inode()
```

syncfs() for blockdev

```text
filemap_fdatawait()
filemap_flush()
filemap_write_and_wait()
filemap_fdatawait_range()
filemap_write_and_wait_range()
__filemap_fdatawrite()
__filemap_fdatawait_range()
__filemap_fdatawrite_range()
```

图 10-12：文件回写调用栈

### 让我们逐一考察此处引用的每个函数，从清单 10-68 中的 filemap_flush() 开始。

```text
443  /**
444   * filemap_flush - mostly a non-blocking flush
445   * @mapping:    target address_space
446   *
447   * This is a mostly non-blocking flush.  Not suitable for data-integrity
448   * purposes - I/O may not be started against all dirty pages.
449   *
450   * Return: %0 on success, negative error code otherwise.
451   */
452  int filemap_flush(struct address_space *mapping)
453  {
454          return __filemap_fdatawrite(mapping, WB_SYNC_NONE);
455  }
Listing 10-68: mm/filemap.c: filemap_flush()
```

该函数简单地将其操作委托给 __filemap_fdatawrite()，并指定 WB_SYNC_NONE 以表明不应应用任何同步。我们在清单 10-69 中对此进行考察。

```text
424  static inline int __filemap_fdatawrite(struct address_space *mapping,
425          int sync_mode)
426  {
427          return __filemap_fdatawrite_range(mapping, 0, LLONG_MAX, sync_mode);
428  }
Listing 10-69: mm/filemap.c: __filemap_fdatawrite()
```

![Vector illustrations or tables on PDF page 905](../images/page-0905-vector-snapshot.png)

<!-- page: 906 -->

这仅仅是将其操作委托给核心函数 __filemap_fdatawrite，并指定回写整个文件。我们在清单 10-69 中对此进行考察。接下来，我们在 ?? 中考察 filemap_write_and_wait()。

```text
58  static inline int filemap_write_and_wait(struct address_space *mapping)
59  {
60          return filemap_write_and_wait_range(mapping, 0, LLONG_MAX);
61  }
Listing 10-70: /include/linux/pagemap.h: filemap_write_and_wait()
```

这仅仅是将繁重的工作委托给 filemap_write_and_wait_range()，并指定整个范围（参见清单 10-71）。

```text
654  **
655   * filemap_write_and_wait_range - write out & wait on a file range
656   * @mapping:    the address_space for the pages
657   * @lstart:     offset in bytes where the range starts
658   * @lend:       offset in bytes where the range ends (inclusive)
659   *
660   * Write out and wait upon file offsets lstart->lend, inclusive.
661   *
662   * Note that @lend is inclusive (describes the last byte to be written) so
663   * that this function can be used to write to the very end-of-file (end = -1).
664   *
665   * Return: error status of the address space.
666   */
667  int filemap_write_and_wait_range(struct address_space *mapping,
668                                   loff_t lstart, loff_t lend)
669  {
670          int err = 0, err2;
671
672          if (mapping_needs_writeback(mapping)) {
673                  err = __filemap_fdatawrite_range(mapping, lstart, lend,
674                                                   WB_SYNC_ALL);
675                    /*
676                   * Even if the above returned error, the pages may be
677                   * written partially (e.g. -ENOSPC), so we wait for it.
678                   * But the -EIO is special case, it may indicate the worst
679                   * thing (e.g. bug) happened, so we avoid waiting for it.
680                     */
681                  if (err != -EIO)
682                          __filemap_fdatawait_range(mapping, lstart, lend);
683           }
684          err2 = filemap_check_errors(mapping);
685          if (!err)
686                  err = err2;
687          return err;
```

<!-- page: 907 -->

```text
688  }
Listing 10-71: mm/filemap.c: filemap_write_and_wait_range()
```

该函数使用 mapping_needs_writeback() 来确定是否继续，该函数简单地检查 struct address_space->nrpages 是否非零。该字段指示此页缓存条目在页缓存中存在多少页，如果不存在任何页，则回写不可能进行，因此尝试这样做没有意义。

在此之后，实际的写入由 __filemap_fdatawrite_range()（参见清单 10-75）执行，并指定 WB_SYNC_ALL 以表明所有写入都将被同步。

除了出现 EIO 错误的情况（表明存在通常会阻止回写的错误）外，我们通过 __filemap_fdatawait_range()（显示在清单 10-77 中）等待操作完成。

这看起来是多余的，因为我们已经指定了 WB_SYNC_ALL，然而该标志仅导致在上述描述的文件系统回写逻辑中等待回写；对于文件回写，我们必须自己执行等待，而该标志只是向底层逻辑提供上下文，表明操作将以同步方式继续。

最后，它检查在回写期间发生的错误，这些错误将被放置在 struct address_space->flags 字段中。这是通过 filemap_check_errors() 完成的，该函数清除这些标志并报告相关错误（优先报告由 __filemap_fdatawrite_range() 直接返回的错误）。

接下来，我们在清单 10-72 中考察 filemap_fdatawait()。

```text
41  static inline int filemap_fdatawait(struct address_space *mapping)
42  {
43          return filemap_fdatawait_range(mapping, 0, LLONG_MAX);
44  }
Listing 10-72: include/linux/pagemap.h: filemap_fdatawait()
```

该函数将其操作委托给 filemap_fdatawait_range()，并指定应等待整个文件的回写。这显示在清单 10-73 中。

```text
532  /**
533   * filemap_fdatawait_range - wait for writeback to complete
534   * @mapping:            address space structure to wait for
535   * @start_byte:         offset in bytes where the range starts
536   * @end_byte:           offset in bytes where the range ends (inclusive)
537   *
538   * Walk the list of under-writeback pages of the given address space
539   * in the given range and wait for all of them.  Check error status of
540   * the address space and return it.
541   *
542   * Since the error status of the address space is cleared by this function,
543   * callers are responsible for checking the return value and handling and/or
```

<!-- page: 908 -->

```text
544   * reporting the error.
545   *
546   * Return: error status of the address space.
547   */
548  int filemap_fdatawait_range(struct address_space *mapping, loff_t start_byte,
549                              loff_t end_byte)
550  {
551          __filemap_fdatawait_range(mapping, start_byte, end_byte);
552          return filemap_check_errors(mapping);
553  }
Listing 10-73: mm/filemap.c: filemap_fdatawait_range()
```

此函数将主要工作委托给 `__filemap_fdatawait_range()`（如清单 10-77 所示），然后运行 `filemap_check_errors()` 以获取附加到 `struct address_space` 对象的任何错误。

### 最后，我们考察 `file_write_and_wait_range()`，如清单 10-74 所示。

```text
751  /**
752   * file_write_and_wait_range - write out & wait on a file range
753   * @file:       file pointing to address_space with pages
754   * @lstart:     offset in bytes where the range starts
755   * @lend:       offset in bytes where the range ends (inclusive)
756   *
757   * Write out and wait upon file offsets lstart->lend, inclusive.
758   *
759   * Note that @lend is inclusive (describes the last byte to be written) so
760   * that this function can be used to write to the very end-of-file (end = -1).
761   *
762   * After writing out and waiting on the data, we check and advance the
763   * f_wb_err cursor to the latest value, and return any errors detected there.
764   *
765   * Return: %0 on success, negative error code otherwise.
766   */
767  int file_write_and_wait_range(struct file *file, loff_t lstart, loff_t lend)
768  {
769          int err = 0, err2;
770          struct address_space *mapping = file->f_mapping;
771
772          if (mapping_needs_writeback(mapping)) {
773                  err = __filemap_fdatawrite_range(mapping, lstart, lend,
774                                                   WB_SYNC_ALL);
775                  /* See comment of filemap_write_and_wait() */
776                  if (err != -EIO)
777                          __filemap_fdatawait_range(mapping, lstart, lend);
778           }
779          err2 = file_check_and_advance_wb_err(file);
780          if (!err)
781                  err = err2;
```

<!-- page: 909 -->

```text
782          return err;
783  }
Listing 10-74: mm/filemap.c: file_write_and_wait_range()
```

此函数将写入和等待操作委托给 `__filemap_fdatawrite_range()`（参见清单 10-75）和 `__filemap_fdatawait_range()`（参见清单 10-77），类似于上文清单 10-71 中所示的 `filemap_write_and_wait_range()`。然而，这里的一个关键区别在于，该函数调用的是 `file_check_and_advance_wb_err()` 而不是 `filemap_check_errors()`。这以 `struct file` 的粒度跟踪最后一次写入错误。为简洁起见，我们将省略对此逻辑的深入考察。

现在，我们已经考察了到达 `__filemap_fdatawrite_range()` 和 `__filemap_fdatawait_range()` 的核心途径，我们将详细考察这些函数。

### 我们从清单 10-75 中的 `__filemap_fdatawrite_range()` 开始考察。

```text
394  /**
395   * __filemap_fdatawrite_range - start writeback on mapping dirty pages in
range
396   * @mapping:    address space structure to write
397   * @start:      offset in bytes where the range starts
398   * @end:        offset in bytes where the range ends (inclusive)
399   * @sync_mode:  enable synchronous operation
400   *
401   * Start writeback against all of a mapping's dirty pages that lie
402   * within the byte offsets <start, end> inclusive.
403   *
404   * If sync_mode is WB_SYNC_ALL then this is a "data integrity" operation, as
405   * opposed to a regular memory cleansing writeback.  The difference between
406   * these two operations is that if a dirty page/buffer is encountered, it must
407   * be waited upon, and not just skipped over.
408   *
409   * Return: %0 on success, negative error code otherwise.
410   */
411  int __filemap_fdatawrite_range(struct address_space *mapping, loff_t start,
412                                  loff_t end, int sync_mode)
413  {
414          struct writeback_control wbc = {
415                  .sync_mode = sync_mode,
416                  .nr_to_write = LONG_MAX,
417                  .range_start = start,
418                  .range_end = end,
419           };
420
421          return filemap_fdatawrite_wbc(mapping, &wbc);
422  }
Listing 10-75: mm/filemap.c: __filemap_fdatawrite_range()
```

<!-- page: 910 -->

此函数建立一个 `struct writeback_control` 对象用于继续执行回写，并将其传递给 `filemap_fdatawrite_wbc()` 以执行回写，如清单 10-76 所示。

```text
368  /**
369   * filemap_fdatawrite_wbc - start writeback on mapping dirty pages in range
370   * @mapping:    address space structure to write
371   * @wbc:        the writeback_control controlling the writeout
372   *
373   * Call writepages on the mapping using the provided wbc to control the
374   * writeout.
375   *
376   * Return: %0 on success, negative error code otherwise.
377   */
378  int filemap_fdatawrite_wbc(struct address_space *mapping,
379                             struct writeback_control *wbc)
380  {
381          int ret;
382
383          if (!mapping_can_writeback(mapping) ||
384              !mapping_tagged(mapping, PAGECACHE_TAG_DIRTY))
385                  return 0;
386
387          wbc_attach_fdatawrite_inode(wbc, mapping->host);
388          ret = do_writepages(mapping, wbc);
389          wbc_detach_inode(wbc);
390          return ret;
391  }
Listing 10-76: mm/filemap.c: filemap_fdatawrite_wbc()
```

此函数首先通过 `mapping_can_writeback()` 检查映射是否在页缓存中有任何页，并通过 `mapping_tagged()` 检查是否有任何页被标记为脏页。如果这两种情况均不成立，则表明没有需要执行的回写，此时我们直接提前退出。

否则，我们在核心回写函数 `do_writepages()`（参见清单 10-23）周围调用 `wbc_attach_fdatawrite_inode()` 和 `wbc_detach_inode()` 来执行 cgroup 特定的回写逻辑。

cgroup 回写逻辑超出了本书的范围，而核心回写逻辑在第 10.10 节中有详细描述。

### 我们现在将检查清单 10-77 中的核心 __filemap_fdatawait_range() 函数。

```text
501  static void __filemap_fdatawait_range(struct address_space *mapping,
502                                       loff_t start_byte, loff_t end_byte)
503  {
504          pgoff_t index = start_byte >> PAGE_SHIFT;
505          pgoff_t end = end_byte >> PAGE_SHIFT;
506          struct pagevec pvec;
```

<!-- page: 911 -->

```text
507          int nr_pages;
508
509          if (end_byte < start_byte)
510                  return;
511
512          pagevec_init(&pvec);
513          while (index <= end) {
514                  unsigned i;
515
516                  nr_pages = pagevec_lookup_range_tag(&pvec, mapping, &index,
517                                  end, PAGECACHE_TAG_WRITEBACK);
518                  if (!nr_pages)
519                          break;
520
521                  for (i = 0; i < nr_pages; i++) {
522                          struct page *page = pvec.pages[i];
523
524                          wait_on_page_writeback(page);
525                          ClearPageError(page);
526                    }
527                  pagevec_release(&pvec);
528                  cond_resched();
529           }
530  }
Listing 10-77: mm/filemap.c: __filemap_fdatawait_range()
```

该函数每次迭代处理一批带有 PAGECACHE_TAG_WRITEBACK 标签的页簇（它使用的是页簇批次的传统形式，即 struct pagevec。其行为与页簇批次相同，后者在第 11.7 节中有描述）。

它使用 pagevec_lookup_range_tag()（进而调用 find_get_pages_range_tag()）来获取带有 PAGECACHE_TAG_WRITEBACK 标签的页簇，即那些正在被回写的页簇，然后使用 wait_on_page_writeback() 等待此操作完成。

wait_on_page_writeback() 函数封装了 folio_wait_writeback()，我们在第 9.11 节和清单 9-146 中对此进行了检查。这会导致进程休眠，直到每个页簇的回写标志被清除，表明该页簇已被回写。

在每次等待期间之后，如果页簇曾使用 PG_error 标志标记了错误，则使用 ClearPageError() 标志将其清除。

在处理完每个批次后，通过 pagevec_release() 释放该批次，并且实时内核调度模式能够使用 cond_resched() 进行重新调度（这超出了本书的范围）。

最终结果是，所有正在回写到磁盘的页簇都按要求被等待。

<!-- page: 912 -->

## 10.14 脏页写入限速

在执行回写的过程中，至关重要的是确保系统不会因回写请求过多而变得不稳定。

在这种情况下，系统可能会变得不稳定，因为诸如交换空间等关键功能会陷入停滞，导致计算机完全无法正常运行。

此外，如果脏页数量达到使页缓存与其缓存的磁盘状态严重不一致的程度，那么如果回写不能迅速解决这种情况，数据损坏的风险将大大增加。

在正常情况下，无需施加任何限制，页可以被弄脏然后正常回写。然而，一旦一定比例的页变脏，内核必须采取措施来缓解这种情况。

```text
The primary means by which this is mediated is through the
vm.dirty_background_ratio (or alternatively vm.dirty_background_bytes) and
vm.dirty_ratio (or vm.dirty_bytes) tunables.
```

这些参数指定了系统累积脏页的最大程度，其中比率值表示在采取某些内核操作之前，可用的“可弄脏”内存（即可能被弄脏的内存）的比例：

后台脏页限制 vm.dirty_background_ratio（或者，表示为 vm.dirty_background_bytes）决定了内核何时通过发起回写来解决页缓存状态与磁盘状态严重不一致的问题，正如名称所暗示的那样，这种回写在后台发生，利用第 10.11 节中描述的文件系统回写。默认情况下，使用 vm.dirty_background_ratio 等于可弄脏内存的 10%。

前台脏页限制 vm.dirty_ratio（或者 vm.dirty_bytes）决定了进程在弄脏页时阻塞的硬限制，直到回写能够确保脏页比例再次降至该阈值以下。默认情况下，使用 vm.dirty_ratio 等于可弄脏内存的 20%。

然而，这并没有讲述完整的故事。在这两个限制之间，重要的是确保我们根据每个块设备利用的带宽水平来限制页的弄脏，采取主动措施以避免全局达到硬限制的最坏情况发生。

还值得注意的是，由于脏页写入限速而实际发生的所有回写都是通过后台回写执行的，我们通过简单地“暂停”需要它的进程来保持可接受的弄脏速率。

激活后台回写并阻塞进程以管理回写的整体过程被称为脏页写入限速。

我们将详细检查其工作原理，但在此之前，我们将检查上述可调参数的比率版本是相对于什么的。

<!-- page: 913 -->

这就是所谓的全球（即系统范围）可弄脏页计数。

这由 global_dirtyable_memory() 函数确定，如清单 10-78 所示（省略了超出范围的 32 位系统高内存逻辑）。

```text
338  /**
339   * global_dirtyable_memory - number of globally dirtyable pages
340   *
341   * Return: the global number of pages potentially available for dirty
342   * page cache.  This is the base value for the global dirty limits.
343   */
344  static unsigned long global_dirtyable_memory(void)
345  {
346          unsigned long x;
347
348          x = global_zone_page_state(NR_FREE_PAGES);
349           /*
350           * Pages reserved for the kernel should not be considered
351           * dirtyable, to prevent a situation where reclaim has to
352           * clean pages in order to balance the zones.
353            */
354          x -= min(x, totalreserve_pages);
355
356          x += global_node_page_state(NR_INACTIVE_FILE);
357          x += global_node_page_state(NR_ACTIVE_FILE);
...
362          return x + 1;   /* Ensure that we never return 0 */
363  }
Listing 10-78: mm/page-writeback.c: global_dirtyable_memory()
```

这使用内核统计数据来确定系统中有多少可用空闲页，因为每个空闲页最终都可能映射到页缓存条目并变脏。它将此与文件页的总数相加，减去全局 totalreserve_pages 计数，该计数由所有内存区的高水位线和最坏情况下的低内存保留组成（有关此计算方式的详细信息，请参阅第 2.4.2 节）。

应用脏页写入限速的方式是，每次页缓存对象被弄脏时都调用 balance_dirty_pages_ratelimited() 函数，我们在清单 10-79 中对此进行了检查。

任何弄脏页缓存条目的函数都应在弄脏发生后调用此函数。因此，这由许多文件系统特定的函数调用，也由通用回写功能调用，特别是在 generic_perform_write() 中作为文件写入脏页跟踪的一部分（参见第 10.12 节和清单 10-11），以及在 fault_dirty_shared_page() 中作为内存映射缺页异常处理的一部分（参见第 6.9 节中的清单 6-40）。

```text
1937 /**
1938   * balance_dirty_pages_ratelimited - balance dirty memory state.
```

<!-- page: 914 -->

```text
1939   * @mapping: address_space which was dirtied.
1940   *
1941   * Processes which are dirtying memory should call in here once for each page
1942   * which was newly dirtied.  The function will periodically check the system's
1943   * dirty state and will initiate writeback if needed.
1944   *
1945   * Once we're over the dirty memory limit we decrease the ratelimiting
1946   * by a lot, to prevent individual processes from overshooting the limit
1947   * by (ratelimit_pages) each.
1948   */
1949 void balance_dirty_pages_ratelimited(struct address_space *mapping)
1950 {
1951          balance_dirty_pages_ratelimited_flags(mapping, 0);
1952 }
Listing 10-79: mm/page-writeback.c: balance_dirty_pages_ratelimited()
```

这进而调用了 balance_dirty_pages_ratelimited_flags()，我们将在下面的清单 10-81 中对其进行考察。在此之前，我们应该考察脏页平衡功能在概念上是如何工作的。

最终目的是防止系统中的脏页数量超过所有“可弄脏”页（vm.dirty_ratio）的一定比例，或超过明确的字节数（vm.dirty_bytes）。

然而，具体如何实现这一点至关重要。最不合理的方法是等待系统达到全局脏页限制，然后让所有弄脏页的线程休眠，直到回写使脏页数量回落到限制以下。

想象一下，单个线程以超过其回写能力的速率向慢速介质写入数据——如果内核阻止所有块设备的所有回写，直到脏页数量降至限制以下，这将导致所有写入线程停滞，直到慢速介质上的所有数据都写入完毕，从而导致系统不稳定。

在这种场景下，确定等待多长时间也很困难，如果判断错误，可能会导致系统完全锁死。

因此，这显然不是合理的做法，但过早地限制线程也不合理——在脏页数量低于脏页阈值的情况下，仅仅因为弄脏页就无必要地让任何线程休眠，这只会造成浪费。

**注意** 为了避免反复提及 vm.dirty_background_ratio 或 vm.dirty_background_bytes，以及 vm.dirty_ratio 或 vm.dirty_bytes，从这一点开始，我们将分别称之为“后台阈值”和“脏页阈值”。

因此，我们必须找到一种性能更好的解决方案。最终，内核对抗过多脏页的手段是让线程休眠，使它们无法再弄脏页。所有的脏页写入限速逻辑都试图以合理的方式做到这一点，具体如下：

<!-- page: 915 -->

**提前限制线程** 不仅仅是在达到脏页阈值时才让线程休眠，而是在达到该限制之前就开始这样做，以避免不必要的长时间停滞。

**将弄脏操作划分为范围** 指定两个不同的“范围”，在这些范围内可以发生弄脏操作——一个是自由运行范围，在此范围内完全不让任何弄脏线程休眠；另一个是全局脏页控制范围，在此范围内，线程会被暂停适当的时间，直到达到脏页阈值。

**跟踪回写带宽** 为了确定暂停线程的程度，我们跟踪每个 struct bdi_writeback 的写带宽，即平均每秒回写的脏页数量，存储在 struct bdi_writeback->avg_write_bandwidth 中。

**根据脏页速率缩放线程** 一个线程对脏页数量的贡献程度等于自上次暂停以来弄脏的页数，因此我们使用此指标来按线程缩放限速。

**跟踪每个线程弄脏的页** 为了以这种方式缩放线程，至关重要的是要跟踪每个线程弄脏了多少页。这是在 struct task_struct->nr_dirtied 中完成的，它统计自上次由 balance_dirty_pages()（我们将在下面的清单 10-97 中对其进行考察）检查以来弄脏的页数，检查时间点记录在 struct task_struct->dirty_paused_when 中。

**建立每块设备、每线程的脏页速率限制** 理想情况下，每个线程的限制弄脏速率应等于回写带宽除以正在回写的线程数。我们无法精确确定在任何给定时刻有多少线程正在回写（而且这个数字可能变化巨大），但我们可以推断出来。确定的脏页速率存储在 struct bdi_writeback->dirty_ratelimit 中。

**建立全局脏页的理想设定点** 我们希望在线程休眠过多和达到脏页阈值之间取得平衡，因此将这两者之间的中点建立为全局脏页的设定点，这是我们旨在在弄脏速率超过回写带宽期间维持的水平。

**平滑调整脏页速率限制以维持设定点** 至关重要的是要“平滑”我们暂停线程的程度，我们通过平滑调整 struct bdi_writeback->dirty_ratelimit 的速率来实现这一点。我们通过按位置比率缩放每线程脏页速率来实现，该比率是一个从 0 到 2 的系数，经过调整最终收敛到值 1，此时脏页数量将等于设定点。

**根据与脏页速率的距离缩放线程暂停** 一旦我们建立了平滑的每线程、每块设备目标脏页速率，我们就可以使用它来缩放暂停，使我们能够暂停每个线程较短或较长的时间，使脏页速率趋向于设定点。

<!-- page: 916 -->

**维持最小和最大线程暂停时间** 为了避免暂停时间过短而对脏页速率没有实质影响，或者暂停时间过长导致线程无响应，使用 wb_min_pause() 和 wb_max_pause()（上限为 MAX_PAUSE，硬编码为 200ms）来维持最小和最大暂停时间。

我们从自由运行范围过渡到全局脏页控制范围的点由 dirty_freerun_ceiling() 决定，我们在清单 10-80 中对其进行考察，该值被确定为后台阈值和脏页阈值之间的中点。

```text
701  static unsigned long dirty_freerun_ceiling(unsigned long thresh,
702                                             unsigned long bg_thresh)
703  {
704          return (thresh + bg_thresh) / 2;
705  }
Listing 10-80: mm/page-writeback.c: dirty_freerun_ceiling()
```

这种实现导致大量弄脏操作如图 10-13 所示进行。

脏页阈值 全局脏页控制范围

设定点

自由运行上限

脏页

后台阈值

时间

图 10-13: 脏页限速示例

在这里，弄脏线程导致脏页数量急剧增加，直到达到后台阈值，此时回写开始减缓情况。然而，这不足以遏制页被弄脏的速率，因此弄脏操作超过了自由运行上限，然后线程开始被减速，在设定点周围建立平衡。

![Vector illustrations or tables on PDF page 916](../images/page-0916-vector-snapshot.png)

<!-- page: 917 -->

## 10.15 限速脏页写入 (Rate-Limited Dirty Throttling)

即使该平衡操作最终未采取任何行动，执行它本身也相对昂贵，因此除了执行此平衡操作外，我们还对该操作本身进行限速。我们可以在 balance_dirty_pages_ratelimited_flags() 中观察到这一点，我们在清单 10-81 中对其进行了检查。

```text
1863 /**
1864   * balance_dirty_pages_ratelimited_flags - Balance dirty memory state.
1865   * @mapping: address_space which was dirtied.
1866   * @flags: BDP flags.
1867   *
1868   * Processes which are dirtying memory should call in here once for each page
1869   * which was newly dirtied.  The function will periodically check the system's
1870   * dirty state and will initiate writeback if needed.
1871   *
1872   * See balance_dirty_pages_ratelimited() for details.
1873   *
1874   * Return: If @flags contains BDP_ASYNC, it may return -EAGAIN to
1875   * indicate that memory is out of balance and the caller must wait
1876   * for I/O to complete.  Otherwise, it will return 0 to indicate
1877   * that either memory was already in balance, or it was able to sleep
1878   * until the amount of dirty memory returned to balance.
1879   */
1880 int balance_dirty_pages_ratelimited_flags(struct address_space *mapping,
1881                                          unsigned int flags)
1882 {
1883          struct inode *inode = mapping->host;
1884          struct backing_dev_info *bdi = inode_to_bdi(inode);
1885          struct bdi_writeback *wb = NULL;
1886          int ratelimit;
1887          int ret = 0;
1888          int *p;
1889
1890          if (!(bdi->capabilities & BDI_CAP_WRITEBACK))
1891                  return ret;
1892
1893          if (inode_cgwb_enabled(inode))
1894                  wb = wb_get_create_current(bdi, GFP_KERNEL);
1895          if (!wb)
1896                  wb = &bdi->wb;
1897
1898          ratelimit = current->nr_dirtied_pause;
1899          if (wb->dirty_exceeded)
1900                  ratelimit = min(ratelimit, 32 >> (PAGE_SHIFT - 10));
1901
1902          preempt_disable();
1903           /*
```

<!-- page: 918 -->

```text
1904           * This prevents one CPU to accumulate too many dirtied pages without
1905           * calling into balance_dirty_pages(), which can happen when there are
1906           * 1000+ tasks, all of them start dirtying pages at exactly the same
1907           * time, hence all honoured too large initial task->nr_dirtied_pause.
1908            */
1909          p =  this_cpu_ptr(&bdp_ratelimits);
1910          if (unlikely(current->nr_dirtied >= ratelimit))
1911                  *p = 0;
1912          else if (unlikely(*p >= ratelimit_pages)) {
1913                  *p = 0;
1914                  ratelimit = 0;
1915           }
1916           /*
1917           * Pick up the dirtied pages by the exited tasks. This avoids lots of
1918           * short-lived tasks (eg. gcc invocations in a kernel build) escaping
1919           * the dirty throttling and livelock other long-run dirtiers.
1920            */
1921          p = this_cpu_ptr(&dirty_throttle_leaks);
1922          if (*p > 0 && current->nr_dirtied < ratelimit) {
1923                  unsigned long nr_pages_dirtied;
1924                  nr_pages_dirtied = min(*p, ratelimit - current->nr_dirtied);
1925                  *p -= nr_pages_dirtied;
1926                  current->nr_dirtied += nr_pages_dirtied;
1927           }
1928          preempt_enable();
1929
1930          if (unlikely(current->nr_dirtied >= ratelimit))
1931                  ret = balance_dirty_pages(wb, current->nr_dirtied, flags);
1932
1933          wb_put(wb);
1934          return ret;
1935 }
Listing 10-81: mm/page-writeback.c: balance_dirty_pages_ratelimited_flags()
```

我们首先检查底层块设备是否具备回写 能力。如果没有，则无需执行任何操作。接下来，我们获取与此映射关联的 struct bdi_writeback 对象。这里的逻辑是特定于回写 cgroup 的，因此不在讨论范围内。

在此之后，我们检查与此线程和此 CPU 上次执行的脏页写入限速操作相关的状态。

我们查询与当前进程关联的 struct task_struct->nr_dirtied_pause 字段，该字段指示在调用 balance_dirty_pages() 逻辑（参见清单 10-97）中的实际脏页写入限速逻辑之前，可以弄脏多少页。

当弄脏的页数仍在自由运行区域（这可能相对较大）内时，balance_dirty_pages() 会将此值设置为从 dirty_poll_interval()（参见清单 10-91）获得的值；或者，如果低于此值，则设置为在达到最小暂停间隔之前将被弄脏的页数（因为在这种情况下尝试平衡脏页是没有意义的），该值由 wb_min_pause()（参见清单 10-96）确定，这将是一个相对较小的值。

<!-- page: 919 -->

如果我们之前超过了脏页阈值（由 struct bdi_writeback->dirty_exceeded 确定），我们会将此值限制为一个硬编码值，等于 32 KiB 的数据（即对于 4 KiB 页大小，为 8 页），以触发更早的脏页写入限速，从而确保我们快速将情况控制在可接受范围内。

在此之后，我们执行仔细的检查，以查看为此 CPU 弄脏的页数（使用每 CPU 的 bdp_ratelimits 静态值）是否超过了速率限制（如果当前进程的脏页数尚未超过该限制）。

此检查是针对硬编码的 ratelimit_pages 值（设置为 32 页）执行的，该值设置了每个 CPU 的最大脏页数，超过此值后必须调用 balance_dirty_pages() 以执行脏页写入限速。

这样做是为了避免一种场景：在自由运行机制下，大量进程同时弄脏页面，导致 struct task_struct->nr_dirtied_pause 值相对较大，它们的组合弄脏行为可能会使我们超过脏页阈值，或者至少会延迟我们将情况重新控制在可接受范围内。

因此，我们使用此每 CPU 检查来设置一个硬性上限，无论进程数量多少，在发生脏页写入限速之前可以弄脏的页数都不得超过此上限。

如果确实出现这种边缘情况，则 ratelimit 值被设置为零，这意味着 struct task_struct->nr_dirtied 和 ratelimit 之间的后续比较将始终导致发生平衡操作。

每个 CPU 的 bdp_ratelimits 值在 folio_account_dirtied() 中弄脏页簇 时更新，每个进程的 struct task_struct->nr_dirtied 也是如此。

在此之后，我们执行另一个边缘情况检查，其中我们考虑那些在脏页写入限速能够考虑进程的 struct task_struct->nr_dirtied 之前退出的进程。

在线程退出时的 do_exit() 中，每 CPU 的值 dirty_throttle_leaks 被更新，累积“剩余”的 nr_dirtied 值。

然后，该值简单地加到当前线程的 struct task_struct->nr_dirtied 值上，以确保线程被正确缩放。

这是专门实现的，以避免一种最坏情况场景：一些进程退出时，其 struct task_struct->nr_dirtied 值接近但不等于 struct task_struct->nr_dirtied_pause，否则这可能会显著延迟脏页写入限速的执行。

最后，我们执行核心检查——确定线程的 struct task_struct->nr_dirtied 值是否等于或超过确定的速率限制值。如果是，我们调用 balance_dirty_pages()（参见清单 10-97）函数以执行脏页写入限速。

<!-- page: 920 -->

我们将很快检查 balance_dirty_pages()，但在这样做之前，让我们检查脏页写入限速逻辑中使用的各种统计信息以及它们是如何更新的。

我们需要的主要参数是弄脏和写入的页数，以及页面被弄脏/写入的速率。对于线程，我们还希望跟踪自上次暂停线程以来弄脏的页数，以及何时按线程评估同样的情况。

## 10.16 脏页写入限速统计

让我们逐一检查我们定期更新的每个字段：

- struct bdi_writeback->stats[WB_DIRTIED] – 测量在此 struct bdi_writeback 下被弄脏的页簇数量。此参数使用 struct percpu_counter 进行跟踪，每 CPU 的值以批次形式累加 WB_STAT_BATCH 页簇 wb_stat_mod() 在 folio_account_dirtied当页簇被置为脏页时，由 __folio_mark_dirty()（参见清单 10- 1 在 10.1）。它也会减少 folio_account_redirty如果文件系统拒绝将页簇标记为脏，本书将不讨论此问题。

- struct bdi_writeback->stats[WB_WRITTEN] – 测量在此 struct bdi_writeback 下回写的页簇数量。此值由 __wb_writeout_add() 由 __folio_end_writeback（）当回写完成时（参见清单 10-29 在 10.10）。相同的每 CPU 批处理逻辑也适用于 WB_WRITTEN 与 WB_DIRTIED.

- struct bdi_writeback->dirtied_stamp – stats[WB_DIRTIED] 的副本，在 bw_time_stamp 时刻与 written_stamp 同时获取，以便这两个值可以配合使用。此操作在 __wb_update_bandwidth() 中执行（如果回写已变为空闲状态，则在 wb_bandwidth_estimate_start() 中执行）。__wb_update_bandwidth() 函数以 BANDWIDTH_INTERVAL（200ms）间隔定期调用，并由 balance_dirty_pages() 和 do_writepages() 调用（在这些调用点，实际情况可能已发生变化）。

```text
• struct bdi_writeback->written_stamp – A copy of stats[WB_WRITTEN],
updated alongside stats[WB_DIRTIED] in __wb_update_bandwidth() or
wb_bandwidth_estimate_start().
• struct bdi_writeback->bw_time_stamp – The time at which
__wb_update_bandwidth() or wb_bandwidth_estimate_start() was last executed.
• struct bdi_writeback->write_bandwidth – The number of pages writ-
ten per second for this struct bdi_writeback. This is updated in
wb_update_write_bandwidth() by __wb_update_bandwidth().
```

- struct bdi_writeback->avg_write_bandwidth – 由 write_bandwidth 推导出的平滑平均值，用于消除写入带宽数值的短期波动。

<!-- page: 921 -->

- struct bdi_writeback->balanced_dirty_ratelimit – 针对此 struct bdi_writeback 的每线程每秒脏页数量限制，在 wb_update_dirty_ratelimit由 __wb_update_bandwidth）但重要的是，仅当指定了 update_ratelimit 参数时才会执行，而周期性带宽更新并不会指定该参数，该参数仅由 balance_dirty_pages在利用该速率限制做出脏页写入限速决策之前，会立即执行（）。该值会根据位置比例系数进行缩放，以实现合理的脏页写入限速，我们稍后将讨论其细节。

- struct bdi_writeback->dirty_ratelimit – 在逻辑上等同于 balanced_dirty_ratelimit，但通过小步长更新，以提供方差更低的平滑平均脏页写入限速。

- struct bdi_writeback->bw_dwork – 一个 struct delayed_work 对象，为带宽更新操作提供工作队列。带宽更新最终在 __wb_update_bandwidth如上所述，工作队列定期调用 wb_update_bandwidth_workfn）来执行此操作。该工作队列以及由此触发的带宽更新（注意，不包括脏页写入限速的更新）由 wb_inode_writeback_end() 在延迟 BANDWIDTH_INTERVAL (200ms），由 __folio_end_writeback（）当回写完成时（参见清单 10-29 在第 10.10）。因此，只有在实际发生写入时才会调用此函数。

- struct bdi_writeback->completions – 维护已成功完成回写的页的数量计数，针对此 struct bdi_writeback。该值以易于计算其相对于整体回写完成率的占比的方式存储。此值在 wb_domain_writeout_add() 进而被 __wb_writeout_add() 和 __folio_end_writeback（）当回写完成时（参见清单 10-29 在 10.10).

- struct wb_domain->completions – struct wb_domain 对象用于描述回写域。我们唯一考虑的域是全局域（其他域仅与基于 cgroup 的回写相关，而这超出了本书的范围），该域维护在全局变量 global_wb_domain 中。其 Completions 字段是 struct bdi_writeback->completions 的系统级对应项，并以类似的方式存储（在 wb_domain_writeout_add() 中完全相同的位置进行更新）。

- struct task_struct->nr_dirtied – 自上次因脏页写入限速而暂停线程以来，已弄脏的页的数量。此值在 folio_account_dirtied当页簇被标记为脏时，由 __folio_mark_dirty()（参见清单 10-1 在 10.1）。它也会减少 folio_account_redirty如果文件系统拒绝将页簇标记为脏，则返回 ()。当线程被暂停时，该值会被重置为零 balance_dirty_pages().

- struct task_struct->dirty_paused_when – 一个时间戳，指示线程最后一次被暂停（或允许自由运行）的时间。

<!-- page: 922 -->

- struct task_struct->nr_dirtied_pause – 在 balance_dirty_pages() 中应用脏页写入限速之前，该线程必须弄脏的页数。如果线程曾被暂停，则确定为其最小暂停时间；如果线程处于自由运行状态，则由 dirty_poll_interval() 确定（参见列表 ??）。

## 10.17 带宽更新

让我们考察一下这里提到的函数，从 __wb_update_bandwidth() 中的带宽更新开始，我们在清单 10-82 中对其进行探讨（省略了范围之外的 cgroup 回写逻辑）。

```text
1330 static void __wb_update_bandwidth(struct dirty_throttle_control *gdtc,
1331                                    struct dirty_throttle_control *mdtc,
1332                                    bool update_ratelimit)
1333 {
1334          struct bdi_writeback *wb = gdtc->wb;
1335          unsigned long now = jiffies;
1336          unsigned long elapsed;
1337          unsigned long dirtied;
1338          unsigned long written;
1339
1340          spin_lock(&wb->list_lock);
1341
1342           /*
1343           * Lockless checks for elapsed time are racy and delayed update after
1344           * IO completion doesn't do it at all (to make sure written pages are
1345           * accounted reasonably quickly). Make sure elapsed >= 1 to avoid
1346           * division errors.
1347            */
1348          elapsed = max(now - wb->bw_time_stamp, 1UL);
1349          dirtied = percpu_counter_read(&wb->stat[WB_DIRTIED]);
1350          written = percpu_counter_read(&wb->stat[WB_WRITTEN]);
1351
1352          if (update_ratelimit) {
1353                  domain_update_dirty_limit(gdtc, now);
1354                  wb_update_dirty_ratelimit(gdtc, dirtied, elapsed);
...
1364           }
1365          wb_update_write_bandwidth(wb, elapsed, written);
1366
1367          wb->dirtied_stamp = dirtied;
1368          wb->written_stamp = written;
1369          WRITE_ONCE(wb->bw_time_stamp, now);
1370          spin_unlock(&wb->list_lock);
1371 }
Listing 10-82: mm/page-writeback.c: __wb_update_bandwidth()
```

<!-- page: 923 -->

这使用了 struct dirty_throttle_control 对象来在函数中传递状态（在脏页写入限速的其他地方也使用了该对象）。我们只关心所谓的 gdtc，它指的是全局脏页写入限速控制（mdtc 值指的是范围之外的 cgroup 回写脏页写入限速控制）。

我们稍后将在清单 10-84 中考察此类型。就目前而言，我们可以简单地观察到，它被传递给被调用的函数，并且我们从中获取其 wb 字段所关联的 struct bdi_writeback 对象。

该函数推导出自上次更新带宽以来经过的时间（如果结果为零，则将其赋值为 1，以避免潜在的后续除以零错误）。

```text
The dirtied and written values are derived from
struct bdi_writeback->stats as described above.
```

如果从 balance_dirty_pages() 调用且设置了 update_ratelimit，我们通过 wb_update_dirty_ratelimit() 更新 struct bdi_writeback 对象的脏页限制（参见清单 10-92）。我们还使用 domain_update_dirty_limit() 更新全局 struct wb_domain 脏页限制，但这实际上仅对 cgroup 回写相关，因此我们不会详细考察它。

```text
Finally we always update struct bdi_writeback write bandwidth statis-
tics via wb_update_write_bandwidth() (see Listing 10-85), as well as setting
struct bdi_writeback->dirtied_stamp and written_stamp values as well as the
bw_time_stamp.
```

当此函数以 BANDWIDTH_INTERVAL（200ms）间隔定期调用时，这是通过 wb_update_bandwidth() 完成的，我们在清单 10-83 中对其进行考察。

```text
1373 void wb_update_bandwidth(struct bdi_writeback *wb)
1374 {
1375          struct dirty_throttle_control gdtc = { GDTC_INIT(wb) };
1376
1377          __wb_update_bandwidth(&gdtc, NULL, false);
1378 }
Listing 10-83: mm/page-writeback.c: wb_update_bandwidth()
```

重要的是，这建立了一个本地 struct dirty_throttle_control 对象，其 wb 字段设置为适当的 struct bdi_writeback 对象，并使用 GDTC_INIT() 对其进行初始化，然后传递给 __wb_update_bandwidth()。

现在我们回到 struct dirty_throttle_control 类型，在清单 10-84 中对其进行考察，省略范围之外的 cgroup 回写字段。

```text
122  /* consolidated parameters for balance_dirty_pages() and its subroutines */
123  struct dirty_throttle_control {
...
128          struct bdi_writeback    *wb;
129          struct fprop_local_percpu *wb_completions;
130
131          unsigned long           avail;          /* dirtyable */
132          unsigned long           dirty;          /* file_dirty + write + nfs */
```

<!-- page: 924 -->

```text
133          unsigned long           thresh;         /* dirty threshold */
134          unsigned long           bg_thresh;      /* dirty background threshold
*/
135
136          unsigned long           wb_dirty;       /* per-wb counterparts */
137          unsigned long           wb_thresh;
138          unsigned long           wb_bg_thresh;
139
140          unsigned long           pos_ratio;
141  };
Listing 10-84: mm/page-writeback.c: struct dirty_throttle_control
```

每次在需要引用 struct bdi_writeback 的上下文中使用此对象时，调用函数会在 wb 字段中设置它，并将 wb_completions 设置为 struct bdi_writeback->completions 字段。

avail 字段表示由 global_dirtyable_memory() 确定的可脏页总数（参见清单 10-78），而 dirty 字段设置为全局脏页和回写页的总和。

thresh 和 bg_thresh 值在 domain_dirty_limits() 中设置为脏页阈值和后台脏页阈值系统值。

```text
The struct bdi_writeback-specific wb_dirty value is set in wb_dirty_limits()
(see Listing 10-89), along side wb_thresh and wb_bg_thresh.
```

最后，pos_ratio 字段指定位置比率系数，该系数作为脏页写入限速机制的一部分被仔细计算，并在 wb_position_ratio() 中设置（参见清单 10-86），我们稍后对其进行考察。

一般来说，对 struct dirty_throttle_control 对象所做的更改最终由核心脏页写入限速函数 balance_dirty_pages() 调用（参见清单 10-97）。

回到 __wb_update_bandwidth()（参见清单 10-82），我们将首先考察清单 10-85 中 wb_update_write_bandwidth() 中的通用写带宽更新逻辑。

```text
1068 static void wb_update_write_bandwidth(struct bdi_writeback *wb,
1069                                        unsigned long elapsed,
1070                                        unsigned long written)
1071 {
1072          const unsigned long period = roundup_pow_of_two(3 * HZ);
1073          unsigned long avg = wb->avg_write_bandwidth;
1074          unsigned long old = wb->write_bandwidth;
1075          u64 bw;
1076
1077           /*
1078           * bw = written * HZ / elapsed
1079            *
1080           *                   bw * elapsed + write_bandwidth * (period -
elapsed)
1081           * write_bandwidth =
---------------------------------------------------
```

<!-- page: 925 -->

```text
1082           *                                          period
1083            *
1084           * @written may have decreased due to folio_account_redirty().
1085           * Avoid underflowing @bw calculation.
1086            */
1087          bw = written - min(written, wb->written_stamp);
1088          bw *= HZ;
1089          if (unlikely(elapsed > period)) {
1090                  bw = div64_ul(bw, elapsed);
1091                  avg = bw;
1092                  goto out;
1093           }
1094          bw += (u64)wb->write_bandwidth * (period - elapsed);
1095          bw >>= ilog2(period);
1096
1097           /*
1098           * one more level of smoothing, for filtering out sudden spikes
1099            */
1100          if (avg > old && old >= (unsigned long)bw)
1101                  avg -= (avg - old) >> 3;
1102
1103          if (avg < old && old <= (unsigned long)bw)
1104                  avg += (old - avg) >> 3;
1105
1106 out:
1107          /* keep avg > 0 to guarantee that tot > 0 if there are dirty wbs */
1108          avg = max(avg, 1LU);
1109          if (wb_has_dirty_io(wb)) {
1110                  long delta = avg - wb->avg_write_bandwidth;
1111                  WARN_ON_ONCE(atomic_long_add_return(delta,
1112                                          &wb->bdi->tot_write_bandwidth) <= 0);
1113           }
1114          wb->write_bandwidth = bw;
1115          WRITE_ONCE(wb->avg_write_bandwidth, avg);
1116 }
Listing 10-85: mm/page-writeback.c: wb_update_write_bandwidth()
```

**注** 从这一点开始，我们将探讨的脏页写入限速逻辑涉及一些相当精细的数学运算。我们不会在这些细节上停留太久，而是将检查所研究函数的核心部分，并展示其余部分，以便将细节的进一步数学考察作为读者的练习。

请注意，在此函数以及许多其他函数中，围绕如何执行整数数学运算进行了仔细的选择，例如在此处通过 `roundup_pow_of_two()` 使用 2 的幂次值。为了简洁起见，我们不会对这些细节进行过于深入的考察，而是继续引用该值最终所代表的含义。

<!-- page: 926 -->

```text
Note that this function is passed struct bdi_writeback->stats[WB_WRITTEN]
via the written parameter.
```

我们减去上次获取带宽时该值的大小（该值存储在 `struct bdi_writeback->written_stamp` 字段中，调用者 `__wb_update_bandwidth()` 函数将在本函数完成后更新该字段），从而得到自上次更新带宽值以来已写入的页数。

我们尝试在一个硬编码的 3 秒周期内获取滚动平均值（此函数中值与 HZ 的乘法是为了将它们转换为内核内部时间度量单位 jiffies）。

如果经过的时间恰好超过此周期，则我们简单地取写带宽（以及平滑后的平均写带宽）等于 $\frac{\Delta written}{elapsed}$ 并提前退出函数。否则，我们计算写带宽等于 $\frac{\Delta written}{period} + \frac{old \times (period - elapsed)}{period}$，从而在硬编码的 3 秒周期内提供滚动平均值。

从 `struct bdi_writeback->write_bandwidth` 获取此值后，我们针对前一个平均值进行一些仔细的平滑处理，并将其赋值给 `struct bdi_writeback->avg_write_bandwidth`。

## 10.18 脏页位置控制比率

在检查脏页速率计算之前，让我们回顾一下脏页位置控制比率（dirty position control ratio），该比率维护在 `struct dirty_throttle_control->pos_ratio` 中。该值由 `wb_position_ratio()` 确定，我们将在清单 10-86 中对其进行考察。如前所述，这是一个系数，我们用它来缩放脏页速率限制，使得每个单独的线程在回写压力下都能收敛到期望的设定点，该比率被限制在最小值零和最大值二之间，允许在脏页生成速率过低时将脏页速率最多加倍，或者在脏页速率高到足以压倒块设备时将其变为硬性限制。

我们在图 10-14 中考察了该值预期如何被维护。

![Vector illustrations or tables on PDF page 926](../images/page-0926-vector-snapshot.png)

<!-- page: 927 -->

# 2 全局脏页控制范围

1

位置比率 自由运行 设定点 限制 0

脏页

图 10-14: 脏页位置控制比率示例

将此图与图 10-13 中预期的影响进行比较。其意图是保持位置比率为 1，并且仅在线程脏页速率与按线程数缩放的写带宽不同时才改变该比率。

脏页位置控制比率由 `wb_position_ratio()` 确定，我们将在清单 10-86 中对其进行考察。请注意，为了简洁起见，我们省略了块设备严格限制逻辑的处理（由 `BDI_CAP_STRICTLIMIT` 指定），以及会使函数过长的许多注释。

```text
889  static void wb_position_ratio(struct dirty_throttle_control *dtc)
890  {
891          struct bdi_writeback *wb = dtc->wb;
892          unsigned long write_bw = READ_ONCE(wb->avg_write_bandwidth);
893          unsigned long freerun = dirty_freerun_ceiling(dtc->thresh, dtc->
bg_thresh);
894          unsigned long limit = hard_dirty_limit(dtc_dom(dtc), dtc->thresh);
895          unsigned long wb_thresh = dtc->wb_thresh;
896          unsigned long x_intercept;
897          unsigned long setpoint;         /* dirty pages' target balance point
*/
898          unsigned long wb_setpoint;
899          unsigned long span;
900          long long pos_ratio;            /* for scaling up/down the rate limit
*/
901          long x;
902
903          dtc->pos_ratio = 0;
904
```

![Vector illustrations or tables on PDF page 927](../images/page-0927-vector-snapshot.png)

<!-- page: 928 -->

```text
905          if (unlikely(dtc->dirty >= limit))
906                  return;
...
913          setpoint = (freerun + limit) / 2;
914          pos_ratio = pos_ratio_polynom(setpoint, dtc->dirty, limit);
...
987           /*
988           * We have computed basic pos_ratio above based on global situation.
If
989           * the wb is over/under its share of dirty pages, we want to scale
990           * pos_ratio further down/up. That is done by the following mechanism.
991            */
...
1018          if (unlikely(wb_thresh > dtc->thresh))
1019                  wb_thresh = dtc->thresh;
1020           /*
1021           * It's very possible that wb_thresh is close to 0 not because the
1022           * device is slow, but that it has remained inactive for long time.
1023           * Honour such devices a reasonable good (hopefully IO efficient)
1024           * threshold, so that the occasional writes won't be blocked and
active
1025           * writes can rampup the threshold quickly.
1026            */
1027          wb_thresh = max(wb_thresh, (limit - dtc->dirty) / 8);
1028           /*
1029           * scale global setpoint to wb's:
1030           *      wb_setpoint = setpoint * wb_thresh / thresh
1031            */
1032          x = div_u64((u64)wb_thresh << 16, dtc->thresh | 1);
1033          wb_setpoint = setpoint * (u64)x >> 16;
1034           /*
1035           * Use span=(8*write_bw) in single wb case as indicated by
1036           * (thresh - wb_thresh ~= 0) and transit to wb_thresh in JBOD case.
1037            *
1038           *        wb_thresh                    thresh - wb_thresh
1039           * span = --------- * (8 * write_bw) + ------------------ * wb_thresh
1040           *         thresh                           thresh
1041            */
1042          span = (dtc->thresh - wb_thresh + 8 * write_bw) * (u64)x >> 16;
1043          x_intercept = wb_setpoint + span;
1044
1045          if (dtc->wb_dirty < x_intercept - span / 4) {
1046                  pos_ratio = div64_u64(pos_ratio * (x_intercept - dtc->wb_dirty
),
1047                                        (x_intercept - wb_setpoint) | 1);
1048          } else
1049                  pos_ratio /= 4;
```

<!-- page: 929 -->

```text
1050
1051           /*
1052           * wb reserve area, safeguard against dirty pool underrun and disk
idle
1053           * It may push the desired control point of global dirty pages higher
1054           * than setpoint.
1055            */
1056          x_intercept = wb_thresh / 2;
1057          if (dtc->wb_dirty < x_intercept) {
1058                  if (dtc->wb_dirty > x_intercept / 8)
1059                          pos_ratio = div_u64(pos_ratio * x_intercept,
1060                                                   dtc->wb_dirty);
1061                    else
1062                          pos_ratio *= 8;
1063           }
1064
1065          dtc->pos_ratio = pos_ratio;
1066 }
Listing 10-86: mm/page-writeback.c: wb_position_ratio()
```

我们不会在这里深入探讨数学细节，而是对逻辑进行一些简单的观察。

如果全局脏页数量超过脏页阈值（由 limit 指定），则我们不需要计算比率，而是将其设置为零，从而获得最大的进程暂停。

我们注意到，设定点（setpoint）被确定为由 dirty_freerun_ceiling() 确定的 freerun 值（参见清单 10-80）和由 hard_dirty_limit() 确定的脏页阈值之间的中点（由于 cgroup 回写不在本书范围内，我们仅考虑该值等于全局脏页阈值的情况）。

dirty_freerun_ceiling() 函数确定 freerun 区域，使其起始于背景阈值和脏页阈值之间的中点，因此这将设定点确立为该值与脏页阈值之间的中点。

默认情况下，vm.dirty_background_ratio 设置为可脏化内存的 10%，vm.dirty_ratio 设置为 20%。因此，这意味着默认情况下（即不尝试进行脏页写入限速）freerun 适用于可脏化内存的 15%，设定点为 17.5%。

虽然我们不打算研究数学细节，但观察清单 10-87 中的 pos_ratio_polynom() 是有启发性的。

```text
783  /*
784   *                           setpoint - dirty 3
785   *        f(dirty) := 1.0 + (----------------)
786   *                           limit - setpoint
787   *
788   * it's a 3rd order polynomial that subjects to
789   *
```

<!-- page: 930 -->

```text
790   * (1) f(freerun)  = 2.0 => rampup dirty_ratelimit reasonably fast
791   * (2) f(setpoint) = 1.0 => the balance point
792   * (3) f(limit)    = 0   => the hard limit
793   * (4) df/dx      <= 0   => negative feedback control
794   * (5) the closer to setpoint, the smaller |df/dx| (and the reverse)
795   *     => fast response on large errors; small oscillation near setpoint
796   */
797  static long long pos_ratio_polynom(unsigned long setpoint,
798                                            unsigned long dirty,
799                                            unsigned long limit)
800  {
801          long long pos_ratio;
802          long x;
803
804          x = div64_s64(((s64)setpoint - (s64)dirty) << RATELIMIT_CALC_SHIFT,
805                        (limit - setpoint) | 1);
806          pos_ratio = x;
807          pos_ratio = pos_ratio * x >> RATELIMIT_CALC_SHIFT;
808          pos_ratio = pos_ratio * x >> RATELIMIT_CALC_SHIFT;
809          pos_ratio += 1 << RATELIMIT_CALC_SHIFT;
810
811          return clamp(pos_ratio, 0LL, 2LL << RATELIMIT_CALC_SHIFT);
812  }
Listing 10-87: mm/page-writeback.c: pos_ratio_polynom()
```

重要的是，请注意，为了保持此计算使用整数（内核无法合理地执行浮点运算），我们采取了措施，因此为了规避该比率必然是线程脏页速率的浮点乘数这一事实，我们将计算结果按 RATELIMIT_CALC_SHIFT（10 位）进行位左移，并在计算完成后再次右移回去。

该函数计算的比率为 1 + ( setpoint−dirty limit−setpoint)3，其中 dirty 是脏页总数，limit 是脏页阈值。

该函数的结果被显式地限制在零和二之间，与该值的所需范围相匹配。

该比率指示脏页数量与设定点之间的偏差，作为全局脏页控制范围中设定点与脏页阈值之间部分的比例，即如果该部分相对于整体较小，则比例较高；如果较大，则比例较低。

如果脏页数量超过设定点，该方程的第二部分将为负值，导致脏页速率被降低；否则，该部分将为正值，导致脏页写入限速速率被提高。

回到上述清单 10-86 中的 wb_position_ratio()，我们观察到，一旦获得此全局 pos_ratio 值，我们必须考虑 struct bdi_writeback 特定的脏页阈值 struct dirty_throttle_control->wb_thresh 与全局脏页阈值 struct dirty_throttle_control->thresh 的比例。

<!-- page: 931 -->

### 因此，我们得到一个针对 struct bdi_writeback 的缩放后的特定设定点 wb_setpoint，其值等于 setpoint × wb_thresh

### thresh ，随后用于相应地缩放位置比率。

### 同样，我们不会深入探讨此函数的数学细节，因为它们略微超出了本书的范围。

## 10.19 脏页限制

既然我们已经考察了全局阈值和 struct bdi_writeback 特定的阈值，让我们来看看这些值是如何计算的。全局值在 domain_dirty_limits() 中计算，如清单 10-88 所示（省略了超出范围的 cgroup 回写和跟踪逻辑）。

```text
365  /**
366   * domain_dirty_limits - calculate thresh and bg_thresh for a wb_domain
367   * @dtc: dirty_throttle_control of interest
368   *
369   * Calculate @dtc->thresh and ->bg_thresh considering
370   * vm_dirty_{bytes|ratio} and dirty_background_{bytes|ratio}.  The caller
371   * must ensure that @dtc->avail is set before calling this function.  The
372   * dirty limits will be lifted by 1/4 for real-time tasks.
373   */
374  static void domain_dirty_limits(struct dirty_throttle_control *dtc)
375  {
376          const unsigned long available_memory = dtc->avail;
...
378          unsigned long bytes = vm_dirty_bytes;
379          unsigned long bg_bytes = dirty_background_bytes;
380          /* convert ratios to per-PAGE_SIZE for higher precision */
381          unsigned long ratio = (vm_dirty_ratio * PAGE_SIZE) / 100;
382          unsigned long bg_ratio = (dirty_background_ratio * PAGE_SIZE) / 100;
383          unsigned long thresh;
384          unsigned long bg_thresh;
385          struct task_struct *tsk;
...
407          if (bytes)
408                  thresh = DIV_ROUND_UP(bytes, PAGE_SIZE);
409           else
410                  thresh = (ratio * available_memory) / PAGE_SIZE;
411
412          if (bg_bytes)
413                  bg_thresh = DIV_ROUND_UP(bg_bytes, PAGE_SIZE);
414           else
415                  bg_thresh = (bg_ratio * available_memory) / PAGE_SIZE;
416
417          if (bg_thresh >= thresh)
418                  bg_thresh = thresh / 2;
419          tsk = current;
```

<!-- page: 932 -->

```text
420          if (rt_task(tsk)) {
421                  bg_thresh += bg_thresh / 4 + global_wb_domain.dirty_limit /
32;
422                  thresh += thresh / 4 + global_wb_domain.dirty_limit / 32;
423           }
424          dtc->thresh = thresh;
425          dtc->bg_thresh = bg_thresh;
...
430  }
Listing 10-88: mm/page-writeback.c: domain_dirty_limits()
This retrieves the vm.dirty_bytes from the vm_dirty_bytes global variable
and places it in bytes, vm.dirty_background_bytes from dirty_background_bytes
and places it in bg_bytes, vm.dirty_ratio from vm_dirty_ratio and places it in
ratio and vm.dirty_background_ratio from dirty_background_ratio and places it
in bg_ratio.
```

随后，代码应用这些可调参数——如果指定了 vm.dirty_bytes，则阈值（以页为单位表示）的计算方法很简单，即将该值除以页大小并进行对齐。否则，如果指定的是 vm.dirty_ratio，则采用该比率，并将其乘以 struct dirty_throttle_control->avail（该值先前已设置为由 Listing 10-78 中所示的 global_dirtyable_memory() 计算得出的可用且可弄脏的字节数），然后除以页大小，从而获得存储在 thresh 中的阈值页数。

同样，对存储在 bg_thresh 中的后台阈值应用相同的处理过程。

最后，我们考虑后台阈值错误地高于脏页阈值的情况，这是不允许的。在这种情况下，我们将后台阈值设置为脏页阈值的一半，作为一个合理的折中方案。

对于具有实时优先级的线程，有一些特殊处理，在将 domain_dirty_limits() 的 thresh 和 bg_thresh 字段赋值为上述计算得出的值之前，阈值会被增加。

我们在 wb_dirty_limits() 中确定 struct bdi_writeback 特定的阈值值，我们在 Listing 10-89 中对此进行了探讨。

```text
1509 static inline void wb_dirty_limits(struct dirty_throttle_control *dtc)
1510 {
1511          struct bdi_writeback *wb = dtc->wb;
1512          unsigned long wb_reclaimable;
1513
1514           /*
1515           * wb_thresh is not treated as some limiting factor as
1516           * dirty_thresh, due to reasons
1517           * - in JBOD setup, wb_thresh can fluctuate a lot
1518           * - in a system with HDD and USB key, the USB key may somehow
1519           *   go into state (wb_dirty >> wb_thresh) either because
1520           *   wb_dirty starts high, or because wb_thresh drops low.
```

<!-- page: 933 -->

```text
1521           *   In this case we don't want to hard throttle the USB key
1522           *   dirtiers for 100 seconds until wb_dirty drops under
1523           *   wb_thresh. Instead the auxiliary wb control line in
1524           *   wb_position_ratio() will let the dirtier task progress
1525           *   at some rate <= (write_bw / 2) for bringing down wb_dirty.
1526            */
1527          dtc->wb_thresh = __wb_calc_thresh(dtc);
1528          dtc->wb_bg_thresh = dtc->thresh ?
1529                  div_u64((u64)dtc->wb_thresh * dtc->bg_thresh, dtc->thresh) :
0;
1530
1531           /*
1532           * In order to avoid the stacked BDI deadlock we need
1533           * to ensure we accurately count the 'dirty' pages when
1534           * the threshold is low.
1535            *
1536           * Otherwise it would be possible to get thresh+n pages
1537           * reported dirty, even though there are thresh-m pages
1538           * actually dirty; with m+n sitting in the percpu
1539           * deltas.
1540            */
1541          if (dtc->wb_thresh < 2 * wb_stat_error()) {
1542                  wb_reclaimable = wb_stat_sum(wb, WB_RECLAIMABLE);
1543                  dtc->wb_dirty = wb_reclaimable + wb_stat_sum(wb, WB_WRITEBACK)
;
1544          } else {
1545                  wb_reclaimable = wb_stat(wb, WB_RECLAIMABLE);
1546                  dtc->wb_dirty = wb_reclaimable + wb_stat(wb, WB_WRITEBACK);
1547           }
1548 }
Listing 10-89: mm/page-writeback.c: wb_dirty_limits()
```

这将指定 struct bdi_writeback 的脏页阈值（dirty threshold）的计算推迟到 __wb_calc_thresh()，我们稍后将在清单 10-90 中对其进行考察。完成此操作后，我们简单地计算背景等效值，使 struct dirty_throttle_control->wb_bg_thresh 等于全局背景阈值与脏页阈值之间的比例乘以 wb_thresh。

在此之后，我们使用与 `struct bdi_writeback` 对象关联的脏页数量，该数量是通过将 `WB_RECLAIMABLE` 统计量中与回写对象关联的已弄脏页簇数量，与正在回写的页数量相加而得出的（这与全局计算方式一致），并使用 `WB_WRITEBACK`。

如果阈值特别低，我们会保持谨慎，在这种情况下，我们不接受与这些统计量相关的批处理误差，因为这些统计量是以 `WB_STAT_BATCH` 的增量进行更新的（如 `wb_stat_error()` 所示）。如果是这种情况，我们使用 `wb_stat_sum()` 而不是 `wb_stat()`，以强制对每个每 CPU值进行求和，而不是采用典型的批处理更新值。

<!-- page: 934 -->

我们将此脏页计数存储在 struct dirty_throttle_control->wb_dirty 中。现在让我们检查 __wb_calc_thresh()，该函数执行实际的 per-struct bdi_writeback 脏页阈值计算，如清单 10-90 所示。

```text
728  /**
729   * __wb_calc_thresh - @wb's share of dirty throttling threshold
730   * @dtc: dirty_throttle_context of interest
731   *
732   * Note that balance_dirty_pages() will only seriously take it as a hard limit
733   * when sleeping max_pause per page is not enough to keep the dirty pages
under
734   * control. For example, when the device is completely stalled due to some
error
735   * conditions, or when there are 1000 dd tasks writing to a slow 10MB/s USB
key.
736   * In the other normal situations, it acts more gently by throttling the tasks
737   * more (rather than completely block them) when the wb dirty pages go high.
738   *
739   * It allocates high/low dirty limits to fast/slow devices, in order to
prevent
740   * - starving fast devices
741   * - piling up dirty pages (that will take long time to sync) on slow devices
742   *
743   * The wb's share of dirty limit will be adapting to its throughput and
744   * bounded by the bdi->min_ratio and/or bdi->max_ratio parameters, if set.
745   *
746   * Return: @wb's dirty limit in pages. The term "dirty" in the context of
747   * dirty balancing includes all PG_dirty and PG_writeback pages.
748   */
749  static unsigned long __wb_calc_thresh(struct dirty_throttle_control *dtc)
750  {
751          struct wb_domain *dom = dtc_dom(dtc);
752          unsigned long thresh = dtc->thresh;
753          u64 wb_thresh;
754          unsigned long numerator, denominator;
755          unsigned long wb_min_ratio, wb_max_ratio;
756
757           /*
758           * Calculate this BDI's share of the thresh ratio.
759            */
760          fprop_fraction_percpu(&dom->completions, dtc->wb_completions,
761                                &numerator, &denominator);
762
763          wb_thresh = (thresh * (100 - bdi_min_ratio)) / 100;
764          wb_thresh *= numerator;
765          wb_thresh = div64_ul(wb_thresh, denominator);
766
767          wb_min_max_ratio(dtc->wb, &wb_min_ratio, &wb_max_ratio);
```

<!-- page: 935 -->

```text
768
769          wb_thresh += (thresh * wb_min_ratio) / 100;
770          if (wb_thresh > (thresh * wb_max_ratio) / 100)
771                  wb_thresh = thresh * wb_max_ratio / 100;
772
773          return wb_thresh;
774  }
Listing 10-90: mm/page-writeback.c: __wb_calc_thresh()
```

这获取了一个分数，表示 `struct dirty_throttle_control->wb_completions` 相对于 `struct wb_domain->completions` 的比例，并获取该分数的分子和分母。同样，我们忽略 cgroup 逻辑，因此在这里假设 `dtc_dom()` 返回 `global_wb_domain`，它代表整个系统的统计信息。

### 我们基本确定 `struct bdi_writeback` 特定的脏页阈值为 wb_thresh = thresh × wb_completions

completions ，其中 `thresh` 是系统范围的脏页阈值，`wb_completions` 是此 `struct bdi_writeback` 完成回写的页数，`completions` 是系统中完成回写的页数。

此值还会根据 `Documentation/ABI/testing/sysfs-class-bdi` 可调参数文档中描述的 BDI 最小和最大比例 sysfs 可调参数进行修改。最小和最大比例默认分别为 0% 和 100%，因此除非指定了其他值，否则这将没有影响。

## 10.20 脏页轮询间隔

让我们简要查看 `dirty_poll_interval()`，它确定自由运行线程的 `struct task_struct->nr_dirtied_pause` 值。这显示在清单 10-91 中。

```text
1398 /*
1399   * After a task dirtied this many pages, balance_dirty_pages_ratelimited()
1400   * will look to see if it needs to start dirty throttling.
1401   *
1402   * If dirty_poll_interval is too low, big NUMA machines will call the
expensive
1403   * global_zone_page_state() too often. So scale it near-sqrt to the safety
margin
1404   * (the number of pages we may dirty without exceeding the dirty limits).
1405   */
1406 static unsigned long dirty_poll_interval(unsigned long dirty,
1407                                           unsigned long thresh)
1408 {
1409          if (thresh > dirty)
1410                  return 1UL << (ilog2(thresh - dirty) >> 1);
1411
```

<!-- page: 936 -->

```text
1412          return 1;
1413 }
Listing 10-91: mm/page-writeback.c: dirty_poll_interval()
```

这确定了在 $2^{\lg(\text{thresh}-\text{dirty})/2}$ 之前要弄脏的页数，这等同于 $\sqrt{\text{thresh} - \text{dirty}}$，尽管受限于此的整数计算形式。如果阈值在此时以某种方式超过了脏页阈值，我们将结果默认为 1，以鼓励几乎立即发生脏页写入限速。

## 10.21 脏页速率限制

我们现在已经检查了脏页写入限速所依赖的许多参数的获取方式。最后剩下的此类参数是脏页速率限制，它在脏页写入限速时由 `wb_update_dirty_ratelimit()` 确定，我们在清单 10-92 中对其进行探索（省略了超出范围的 BDI 严格限制模式和跟踪逻辑以及一些多余的注释）。

```text
1166 /*
1167   * Maintain wb->dirty_ratelimit, the base dirty throttle rate.
1168   *
1169   * Normal wb tasks will be curbed at or below it in long term.
1170   * Obviously it should be around (write_bw / N) when there are N dd tasks.
1171   */
1172 static void wb_update_dirty_ratelimit(struct dirty_throttle_control *dtc,
1173                                        unsigned long dirtied,
1174                                        unsigned long elapsed)
1175 {
1176          struct bdi_writeback *wb = dtc->wb;
1177          unsigned long dirty = dtc->dirty;
1178          unsigned long freerun = dirty_freerun_ceiling(dtc->thresh, dtc->
bg_thresh);
1179          unsigned long limit = hard_dirty_limit(dtc_dom(dtc), dtc->thresh);
1180          unsigned long setpoint = (freerun + limit) / 2;
1181          unsigned long write_bw = wb->avg_write_bandwidth;
1182          unsigned long dirty_ratelimit = wb->dirty_ratelimit;
1183          unsigned long dirty_rate;
1184          unsigned long task_ratelimit;
1185          unsigned long balanced_dirty_ratelimit;
1186          unsigned long step;
1187          unsigned long x;
1188          unsigned long shift;
1189
1190           /*
1191           * The dirty rate will match the writeout rate in long term, except
1192           * when dirty pages are truncated by userspace or re-dirtied by FS.
1193            */
```

<!-- page: 937 -->

```text
1194          dirty_rate = (dirtied - wb->dirtied_stamp) * HZ / elapsed;
1195
1196           /*
1197           * task_ratelimit reflects each dd's dirty rate for the past 200ms.
1198            */
1199          task_ratelimit = (u64)dirty_ratelimit *
1200                                          dtc->pos_ratio >> RATELIMIT_CALC_SHIFT
;
1201          task_ratelimit++; /* it helps rampup dirty_ratelimit from tiny values
*/
1202
1203           /*
1204           * A linear estimation of the "balanced" throttle rate. The theory is,
1205           * if there are N dd tasks, each throttled at task_ratelimit, the wb's
1206           * dirty_rate will be measured to be (N * task_ratelimit). So the
below
1207           * formula will yield the balanced rate limit (write_bw / N).
1208            *
1209           * Note that the expanded form is not a pure rate feedback:
1210           *      rate_(i+1) = rate_(i) * (write_bw / dirty_rate)
(1)
1211           * but also takes pos_ratio into account:
1212           *      rate_(i+1) = rate_(i) * (write_bw / dirty_rate) * pos_ratio
(2)
...
1226           * So we end up using (2) to always keep
1227           *      rate_(i+1) ~= (write_bw / N)
(8)
1228           * regardless of the value of pos_ratio. As long as (8) is satisfied,
1229           * pos_ratio is able to drive itself to 1.0, which is not only where
1230           * the dirty count meet the setpoint, but also where the slope of
1231           * pos_ratio is most flat and hence task_ratelimit is least fluctuated
.
1232            */
1233          balanced_dirty_ratelimit = div_u64((u64)task_ratelimit * write_bw,
1234                                             dirty_rate | 1);
1235           /*
1236           * balanced_dirty_ratelimit ~= (write_bw / N) <= write_bw
1237            */
1238          if (unlikely(balanced_dirty_ratelimit > write_bw))
1239                  balanced_dirty_ratelimit = write_bw;
1240
1241           /*
1242           * We could safely do this and return immediately:
1243            *
1244           *      wb->dirty_ratelimit = balanced_dirty_ratelimit;
1245            *
```

<!-- page: 938 -->

```text
Listing 10-92: mm/page-writeback.c: wb_update_dirty_ratelimit() basic
calculation
```

我们首先检查核心的脏页速率逻辑。该函数由 __wb_update_bandwidth()（参见清单 10-82）调用，而后者又由 balance_dirty_pages() 调用，此时 update_ratelimit 参数已设置，并且 struct dirty_throttle_control 对象中的相应字段（包括 struct bdi_writeback 对象及相关阈值）已设置完毕。

我们首先执行一个简单的计算以获得 dirty_rate——我们计算 dirtied−dirtied_stamp elapsed ，其中 dirtied 等于在 __wb_update_bandwidth() 中快照的 struct bdi_writeback->stats[WB_DIRTIED] 参数，dirtied_stamp 等于 struct bdi_writeback->dirtied_stamp，因此是上一次的 dirtied 时间戳，而 elapsed 是自上次更新脏页速率以来的时间段。因此，这给我们提供了一个自上次更新以来的原始线性脏页速率。

请注意，我们还乘以全局值 HZ，这将 elapsed 时间从内核内部的 jiffies 时间度量转换为秒，使得该速率的单位为每秒脏页数。

请注意，重要的是，这是每个 struct bdi_writeback 的脏页速率，而不是全局脏页速率。

**注意** 这里我特意使用“线程”一词，以区分可能拥有多个线程且每个线程分别进行回写的进程，以及实际运行并受此脏页写入限速影响的线程（同样，全局 current 宏也指代这些线程）。在内核中，没有进程抽象，而是任务抽象，体现为 struct task_struct 类型。每个任务处于线程粒度，而非进程粒度。

dirty_ratelimit 变量被设置为 struct bdi_writeback->dirty_ratelimit，即之前的每线程脏页速率限制。

在获得该值后，我们将其乘以位置比率（position ratio），该比率先前在 wb_position_ratio()（参见清单 10-86）中计算得出，我们将结果放入 task_ratelimit，并递增 1 以防止出现极小的速率限制。

位置比率是一个修饰因子，用于调整脏页速率限制，使其收敛到设定点（setpoint），因此这个 task_ratelimit 值代表了目标的每线程脏页速率。

请注意，这是之前的脏页速率，现在经过调整以收敛到设定点，我们需要一种合理的方法来获取得应用于每线程的当前脏页速率。

这就是进行神奇推断的地方。理想情况下，一旦达到设定点，我们将使用块设备提供的全部可用写带宽（该带宽可能随时间变化）。

因此，如果我们拥有 N 个进程和 write_bw 平均写带宽（从 struct bdi_writeback->avg_write_bandwidth 获得），我们将旨在维持 write_bw

N 的每线程脏页限制。问题在于我们不知道 N。相反，我们对其进行推断——如果我们假设 dirty_rate 中表达的脏页速率正在实现这一目标，那么我们可以推断

<!-- page: 939 -->

### 即 dirty_rate = N × task_ratelimit，因为每个正在执行回写的线程都会以该速率限制运行。

由于这是应用了位置比率的 task_ratelimit 字段，随着比率系数调整脏页生成速率以达到稳态设定点，这一假设将逐渐趋近于真实。

### 因此，我们可以确定新的在（各线程间）平衡的脏页限制为：

task_ratelimit×write_bw

### dirty_rate 由于我们推断出 dirty_rate = N × task_ratelimit（或者我们至少正在向此收敛），这简化为：

task_ratelimit×write_bw

### task_ratelimit×N = write_bw

N 因此，将脏页速率限制匹配到均分后的每线程写带宽值。这构成了我们计算新脏页速率的核心。

然而，保持该值的平滑等效值也很有用，因为该值可能会大幅波动，而平滑值可以减少这种波动，从而简化可能包含大量方差的计算，因此我们采取步骤这样做，如清单 10-93 所示。

```text
1246           * However to get a more stable dirty_ratelimit, the below elaborated
1247           * code makes use of task_ratelimit to filter out singular points and
1248           * limit the step size.
1249            *
1250           * The below code essentially only uses the relative value of
1251            *
1252           *      task_ratelimit - dirty_ratelimit
1253           *      = (pos_ratio - 1) * dirty_ratelimit
1254            *
1255           * which reflects the direction and size of dirty position error.
1256            */
1257
1258           /*
1259           * dirty_ratelimit will follow balanced_dirty_ratelimit iff
1260           * task_ratelimit is on the same side of dirty_ratelimit, too.
1261           * For example, when
1262           * - dirty_ratelimit > balanced_dirty_ratelimit
1263           * - dirty_ratelimit > task_ratelimit (dirty pages are above setpoint)
1264           * lowering dirty_ratelimit will help meet both the position and rate
1265           * control targets. Otherwise, don't update dirty_ratelimit if it will
1266           * only help meet the rate target. After all, what the users
ultimately
1267           * feel and care are stable dirty rate and small position error.
1268            *
1269           * |task_ratelimit - dirty_ratelimit| is used to limit the step size
1270           * and filter out the singular points of balanced_dirty_ratelimit.
Which
1271           * keeps jumping around randomly and can even leap far away at times
1272           * due to the small 200ms estimation period of dirty_rate (we want to
```

<!-- page: 940 -->

```text
1273           * keep that period small to reduce time lags).
1274            */
1275          step = 0;
...
1296          if (dirty < setpoint) {
1297                  x = min3(wb->balanced_dirty_ratelimit,
1298                           balanced_dirty_ratelimit, task_ratelimit);
1299                  if (dirty_ratelimit < x)
1300                          step = x - dirty_ratelimit;
1301          } else {
1302                  x = max3(wb->balanced_dirty_ratelimit,
1303                           balanced_dirty_ratelimit, task_ratelimit);
1304                  if (dirty_ratelimit > x)
1305                          step = dirty_ratelimit - x;
1306           }
1307
1308           /*
1309           * Don't pursue 100% rate matching. It's impossible since the balanced
1310           * rate itself is constantly fluctuating. So decrease the track speed
1311           * when it gets close to the target. Helps eliminate pointless tremors
.
1312            */
1313          shift = dirty_ratelimit / (2 * step + 1);
1314          if (shift < BITS_PER_LONG)
1315                  step = DIV_ROUND_UP(step >> shift, 8);
1316           else
1317                  step = 0;
1318
1319          if (dirty_ratelimit < balanced_dirty_ratelimit)
1320                  dirty_ratelimit += step;
1321           else
1322                  dirty_ratelimit -= step;
Listing 10-93: mm/page-writeback.c: wb_update_dirty_ratelimit() refinement
```

照例，为了简洁起见，我们不会深入探讨其中的数学细节，但我们可以看到这里采取的步骤以平滑地调整 dirty_ratelimit 值。

### 最后，我们在清单 10-94 中查看这些速率限制值是如何输出的。

```text
1246          WRITE_ONCE(wb->dirty_ratelimit, max(dirty_ratelimit, 1UL));
1247          wb->balanced_dirty_ratelimit = balanced_dirty_ratelimit;
...
1328 }
Listing 10-94: mm/page-writeback.c: wb_update_dirty_ratelimit() suffix
Here we store the raw balanced dirty rate balanced_dirty_ratelimit in
struct bdi_writeback->balanced_dirty_ratelimit and the smoothed dirty rate
dirty_ratelimit in struct bdi_writeback->dirty_ratelimit.
```

<!-- page: 941 -->

## 10.22 最大暂停时间与最小暂停时间

为了防止线程完全冻结，并避免休眠时间过长导致回写完全停止，我们指定了最大任务暂停周期，该周期在 wb_max_pause() 中计算，我们将在列表 ?? 中对其进行探讨。

```text
1415 static unsigned long wb_max_pause(struct bdi_writeback *wb,
1416                                    unsigned long wb_dirty)
1417 {
1418          unsigned long bw = READ_ONCE(wb->avg_write_bandwidth);
1419          unsigned long t;
1420
1421           /*
1422           * Limit pause time for small memory systems. If sleeping for too long
1423           * time, a small pool of dirty/writeback pages may go empty and disk
go
1424           * idle.
1425            *
1426           * 8 serves as the safety ratio.
1427            */
1428          t = wb_dirty / (1 + bw / roundup_pow_of_two(1 + HZ / 8));
1429           t++;
1430
1431          return min_t(unsigned long, t, MAX_PAUSE);
1432 }
Listing 10-95: mm/page-writeback.c: wb_max_pause()
```

这始终受 MAX_PAUSE 限制，而该值被硬编码为 200ms，因此我们保证暂停时间永远不会超过此时长。

该函数接收 wb_dirty 参数，该参数派生自 struct dirty_throttle_control->wb_dirty，其值等于与 struct bdi_writeback 对象关联的脏页和回写页的数量。

```text
The bw variable is set to the struct bdi_writeback->avg_write_bandwidth
value, determined in wb_update_write_bandwidth() (see Listing 10-85).
```

请注意，偏移量 1 的存在是为了避免此处出现除以零的情况。忽略这些偏移量后，我们可以看到该值最终相当于一个 125ms 的时间段，并按 wb_dirty bw 进行缩放，即按此 struct bdi_writeback 的写带宽缩放的脏内存比例。

这处理了内存非常小的机器，否则它们可能会暂停很长时间，导致块设备进入空闲状态。

同样，使用 HZ 常量的目的是将该值转换为内核内部的 jiffies 单位。

与最小暂停时间的计算相比，此计算较为简单。最小暂停时间由 wb_min_pause() 确定，我们将在清单 10-96 中对其进行考察（省略了一些较长的注释，这些注释虽然有用，但占据了相当多的篇幅）。

```text
1434 static long wb_min_pause(struct bdi_writeback *wb,
```

<!-- page: 942 -->

```text
1435                           long max_pause,
1436                           unsigned long task_ratelimit,
1437                           unsigned long dirty_ratelimit,
1438                           int *nr_dirtied_pause)
1439 {
1440          long hi = ilog2(READ_ONCE(wb->avg_write_bandwidth));
1441          long lo = ilog2(READ_ONCE(wb->dirty_ratelimit));
1442          long t;         /* target pause */
1443          long pause;     /* estimated next pause */
1444          int pages;      /* target nr_dirtied_pause */
1445
1446          /* target for 10ms pause on 1-dd case */
1447          t = max(1, HZ / 100);
...
1455          if (hi > lo)
1456                  t += (hi - lo) * (10 * HZ) / 1024;
...
1476          t = min(t, 1 + max_pause / 2);
1477          pages = dirty_ratelimit * t / roundup_pow_of_two(HZ);
...
1487          if (pages < DIRTY_POLL_THRESH) {
1488                  t = max_pause;
1489                  pages = dirty_ratelimit * t / roundup_pow_of_two(HZ);
1490                  if (pages > DIRTY_POLL_THRESH) {
1491                          pages = DIRTY_POLL_THRESH;
1492                          t = HZ * DIRTY_POLL_THRESH / dirty_ratelimit;
1493                    }
1494           }
1495
1496          pause = HZ * pages / (task_ratelimit + 1);
1497          if (pause > max_pause) {
1498                  t = max_pause;
1499                  pages = task_ratelimit * t / roundup_pow_of_two(HZ);
1500           }
1501
1502          *nr_dirtied_pause = pages;
1503           /*
1504           * The minimal pause time will normally be half the target pause time.
1505            */
1506          return pages >= DIRTY_POLL_THRESH ? 1 + t / 2 : t;
1507 }
Listing 10-96: mm/page-writeback.c: wb_min_pause()
```

我们确立了 10ms 的基线，最初使用对数进行扩展，使得在 2M 个并发线程的情况下，该时间乘以 M，从而确保每个线程都有足够的时间使页变脏，同时

<!-- page: 943 -->

以这种方式实现，以免拖慢系统。我们将此值限制为先前确定的最大暂停时间的一半。

接下来，我们使用传入的每线程脏页写入限速值 dirty_ratelimit（同样利用 HZ 常量在速率值中将 jiffies 转换为秒），计算如果该线程未被暂停，本应被弄脏的页数，并将该值存入 pages。

我们维护一个最低脏页阈值为 DIRTY_POLL_THRESH 页，该值被硬编码为 128 KiB，即 32 用于具有 4 KiB 页大小。

这是为了防止回写速度极慢的线程过于频繁地触发脏页写入限速逻辑。如果未超过该阈值，则恢复为最大暂停时间，以便让该线程在再次触发限速之前弄脏更多的页。

我们输出页数，该函数随后将其存入 struct task_struct->nr_dirtied_pause，该字段由 balance_dirty_pages_ratelimited() 使用（参见清单 10-79），用于对 balance_dirty_pages() 的调用进行限速，我们将在下面的清单 10-97 中对其进行探讨。

最后，如果我们已超过 DIRTY_POLL_THRESH 页对应的暂停时间，该函数通常只会返回目标暂停时间的一半。

这使得进程能够在一段时间内运行而不触发脏页写入限速（因为它们会受到速率限制），从而降低延迟。

## 10.23 核心脏页写入限速

迄今为止讨论的所有机制都是为了服务于核心脏页写入限速机制，并且主要由该机制调用。该机制实现在 `balance_dirty_pages()` 中，我们从清单 10-97 开始对其进行考察（省略了超出范围的 cgroup、跟踪、严格 BDI 限制、标志处理逻辑以及 `PF_LOCAL_THROTTLE` 逻辑）。

该函数在页被弄脏后由 `balance_dirty_pages_ratelimited()` 调用（我们在上面的清单 10-79 中考察过），并传入相关的 `struct bdi_writeback` 对象、刚刚弄脏的页数（等于当前线程的 `struct task_struct->nr_dirtied`）以及标志（这些标志仅由超出范围的调用者使用，因此我们可以忽略它们）。

```text
1550 /*
1551   * balance_dirty_pages() must be called by processes which are generating
dirty
1552   * data.  It looks at the number of dirty pages in the machine and will force
1553   * the caller to wait once crossing the (background_thresh + dirty_thresh) /
2.
1554   * If we're over `background_thresh' then the writeback threads are woken to
1555   * perform some writeout.
1556   */
1557 static int balance_dirty_pages(struct bdi_writeback *wb,
1558                                 unsigned long pages_dirtied, unsigned int flags
)
1559 {
```

<!-- page: 944 -->

```text
1560          struct dirty_throttle_control gdtc_stor = { GDTC_INIT(wb) };
...
1562          struct dirty_throttle_control * const gdtc = &gdtc_stor;
...
1565          struct dirty_throttle_control *sdtc;
1566          unsigned long nr_reclaimable;   /* = file_dirty */
1567          long period;
1568          long pause;
1569          long max_pause;
1570          long min_pause;
1571          int nr_dirtied_pause;
1572          bool dirty_exceeded = false;
1573          unsigned long task_ratelimit;
1574          unsigned long dirty_ratelimit;
1575          struct backing_dev_info *bdi = wb->bdi;
...
1577          unsigned long start_time = jiffies;
1578          int ret = 0;
Listing 10-97: mm/page-writeback.c: balance_dirty_pages() Prelude
```

我们首先建立一个 `struct dirty_throttle_control` 对象，用于在脏页写入限速过程中传递状态，该对象由 `GDTC_INIT()` 初始化。

### 请注意，我们还在 `start_time` 参数中记录了进程开始的时间。

在此之后，我们启动一个无限循环，该循环通常在不重复的情况下退出。我们在清单 10-98 中探索这个循环的开始部分。

```text
1580          for (;;) {
1581                  unsigned long now = jiffies;
1582                  unsigned long dirty, thresh, bg_thresh;
...
1587                  nr_reclaimable = global_node_page_state(NR_FILE_DIRTY);
1588                  gdtc->avail = global_dirtyable_memory();
1589                  gdtc->dirty = nr_reclaimable + global_node_page_state(
NR_WRITEBACK);
1590
1591                  domain_dirty_limits(gdtc);
...
1600                          dirty = gdtc->dirty;
1601                          thresh = gdtc->thresh;
1602                          bg_thresh = gdtc->bg_thresh;
...
1631                    /*
1632                   * In laptop mode, we wait until hitting the higher threshold
1633                   * before starting background writeout, and then write out all
1634                   * the way down to the lower threshold.  So slow writers cause
1635                   * minimal disk activity.
```

<!-- page: 945 -->

```text
1636                     *
1637                   * In normal mode, we start background writeout at the lower
1638                   * background_thresh, to keep the amount of dirty memory low.
1639                     */
1640                  if (!laptop_mode && nr_reclaimable > gdtc->bg_thresh &&
1641                      !writeback_in_progress(wb))
1642                          wb_start_background_writeback(wb);
Listing 10-98: mm/page-writeback.c: balance_dirty_pages() Initial Checks
```

我们将 `struct dirty_throttle_control->avail` 字段设置为通过 `global_dirtyable_memory()` 获得的总全局可弄脏内存页数值（如清单 10-78 所示），并将脏页和回写页的总数设置在 `dirty` 字段中。

### 然后，我们如清单 10-88 中所述，通过 `domain_dirty_limits()` 建立全局脏页阈值和背景阈值。

我们将 `dirty`、`thresh` 和 `bg_thresh` 参数设置为刚刚建立的 `struct dirty_throttle_control` 中同名字段的值。

在此之后，如果未处于笔记本模式、脏页数量超过了刚刚建立的背景阈值变量且回写尚未进行，我们通过 `wb_start_background_writeback()` 启动背景回写，如第 10.11 节所述。

请注意，我们没有详细考察笔记本模式，但正如这里所见，这可选地延迟了笔记本电脑的背景回写以延长电池寿命，并可通过 `vm.laptop_mode` 可调参数启用。

接下来，我们收集之前讨论过的统计数据，以便能够执行脏页写入限速，我们在清单 10-99 中对其进行考察。

```text
1644                    /*
1645                   * Throttle it only when the background writeback cannot
1646                   * catch-up. This avoids (excessively) small writeouts
1647                   * when the wb limits are ramping up in case of !strictlimit.
...
1655                     */
1656                  if (dirty <= dirty_freerun_ceiling(thresh, bg_thresh) &&
...
1659                          unsigned long intv;
...
1662 free_running:
1663                          intv = dirty_poll_interval(dirty, thresh);
...
1666                          current->dirty_paused_when = now;
1667                          current->nr_dirtied = 0;
...
1670                          current->nr_dirtied_pause = min(intv, m_intv);
1671                          break;
1672                    }
1673
1674                  /* Start writeback even when in laptop mode */
```

<!-- page: 946 -->

```text
1675                  if (unlikely(!writeback_in_progress(wb)))
1676                          wb_start_background_writeback(wb);
...
1680                    /*
1681                   * Calculate global domain's pos_ratio and select the
1682                   * global dtc by default.
1683                     */
...
1685                          wb_dirty_limits(gdtc);
...
1698                  dirty_exceeded = (gdtc->wb_dirty > gdtc->wb_thresh) &&
1699                          ((gdtc->dirty > gdtc->thresh) || strictlimit);
1700
1701                  wb_position_ratio(gdtc);
1702                  sdtc = gdtc;
...
1733                  if (dirty_exceeded != wb->dirty_exceeded)
1734                          wb->dirty_exceeded = dirty_exceeded;
1735
1736                  if (time_is_before_jiffies(READ_ONCE(wb->bw_time_stamp) +
1737                                             BANDWIDTH_INTERVAL))
1738                          __wb_update_bandwidth(gdtc, mdtc, true);
Listing 10-99: mm/page-writeback.c: balance_dirty_pages() Gather Statistics
```

我们首先确定全局脏页数量是否处于自由运行（freerun）区域（见图 10-13）。在这种情况下，我们完全不会暂停线程。这是系统通常大部分时间运行的区域。

在这种情况下，我们通过 `dirty_poll_interval()` 确定用于对线程进行速率限制的轮询间隔（参见清单 ??）。然后将其赋值给 `struct task_struct->nr_dirtied_pause` 以实现此速率限制。

然后，我们重置 `struct task_struct->dirty_paused_when` 和 `struct task_struct->nr_dirtied` 字段，以表明我们现在考虑暂停线程，并重置自上次暂停以来弄脏的页数。

在此之后，自由运行情况退出循环并返回。如果我们不处于自由运行区域，那么我们就处于全局脏页控制范围内，必须应用某些限速。因此，我们基于此继续执行。

我们首先通过 wb_dirty_limits() 确定 struct bdi_writeback 特定的脏页限制，该函数我们之前已在清单 10-89 中探讨过。

在此之后，我们确定是否同时超出了 struct bdi_writeback 和全局的脏页阈值，并将此结果存入 dirty_exceeded，我们也在 struct bdi_writeback->dirty_exceeded 中设置该值，以便用于速率限制。

我们通过 wb_position_ratio() 计算全局 struct dirty_throttle_control 对象的位置比率（参见清单

<!-- page: 947 -->

### 10-86)，并在 sdtc 中获取指向全局脏页写入限速控制对象的指针副本。

最后，如果带宽更新并非处于空闲状态（即通过检查当前时间是否小于带宽更新工作队列计划运行的下一个时间点，即 struct bdi_writeback->bw_time_stamp + BANDWIDTH_INTERVAL，来确定 struct bdi_writeback 仍在经历足够规律的回写），

在此情况下，将调用 __wb_update_bandwidth()（参见清单 10-82，其中设置了 update_ratelimit，导致调用 wb_update_dirty_ratelimit()（参见清单 10-92），以更新写带宽和脏页速率限制统计信息。

### 接下来，我们执行对调用线程的实际暂停操作，详见清单 10-100。

```text
1740                  /* throttle according to the chosen dtc */
1741                  dirty_ratelimit = READ_ONCE(wb->dirty_ratelimit);
1742                  task_ratelimit = ((u64)dirty_ratelimit * sdtc->pos_ratio) >>
1743                                                          RATELIMIT_CALC_SHIFT;
1744                  max_pause = wb_max_pause(wb, sdtc->wb_dirty);
1745                  min_pause = wb_min_pause(wb, max_pause,
1746                                           task_ratelimit, dirty_ratelimit,
1747                                               &nr_dirtied_pause);
1748
1749                  if (unlikely(task_ratelimit == 0)) {
1750                          period = max_pause;
1751                          pause = max_pause;
1752                          goto pause;
1753                    }
1754                  period = HZ * pages_dirtied / task_ratelimit;
1755                  pause = period;
1756                  if (current->dirty_paused_when)
1757                          pause -= now - current->dirty_paused_when;
1758                    /*
1759                   * For less than 1s think time (ext3/4 may block the dirtier
1760                   * for up to 800ms from time to time on 1-HDD; so does xfs,
1761                   * however at much less frequency), try to compensate it in
1762                   * future periods by updating the virtual time; otherwise just
1763                   * do a reset, as it may be a light dirtier.
1764                     */
1765                  if (pause < min_pause) {
...
1778                          if (pause < -HZ) {
1779                                  current->dirty_paused_when = now;
1780                                  current->nr_dirtied = 0;
1781                          } else if (period) {
1782                                  current->dirty_paused_when += period;
1783                                  current->nr_dirtied = 0;
1784                          } else if (current->nr_dirtied_pause <= pages_dirtied)
```

<!-- page: 948 -->

```text
1785                                  current->nr_dirtied_pause += pages_dirtied;
1786                          break;
1787                    }
1788                  if (unlikely(pause > max_pause)) {
1789                          /* for occasional dropped task_ratelimit */
1790                          now += min(pause - max_pause, max_pause);
1791                          pause = max_pause;
1792                    }
1793
1794 pause:
...
1811                  __set_current_state(TASK_KILLABLE);
1812                  wb->dirty_sleep = now;
1813                  io_schedule_timeout(pause);
Listing 10-100: mm/page-writeback.c: balance_dirty_pages() Thread Pausing
```

我们建立 struct bdi_writeback 的脏页写入限速（dirty rate limit），并将其放置在 dirty_ratelimit 中，然后根据先前确定的位置比例对其进行缩放，并将该值放置在 task_ratelimit 中。

然后，我们使用这些值来确定允许的最大和最小线程暂停时间，分别使用 wb_max_pause()（参见 Listing ??）和 wb_min_pause()（参见 Listing 10-96）。

如果我们发现自己处于限速为零的不太可能的场景中，我们会立即设置最大暂停时间并立即进入应用该暂停的流程。这是唯一一种我们实际上会在循环中继续执行，并在必要时立即再次暂停的情况，如果某个线程失控到以需要如此处理的速率弄脏页面。

否则，我们将 period 设置为 pages_dirtied 除以 task_ratelimit。pages_dirtied 参数被设置为当前线程的 struct task_struct->nr_dirtied 字段，即自上次暂停以来弄脏的页数。我们将此结果乘以 HZ，以便从秒转换为 jiffies（时钟节拍）。

因此，该值（以 jiffies 为单位）继续表示以限速弄脏这些页面所需的时间。

然后，我们通过减去当前线程的 struct task_struct->dirty_paused_when 时间戳来获得暂停时间，因为如果我们弄脏页面的速度超过了限速允许的范围，这个数字将为正，否则将为负。

然后，我们检查暂停时间小于最小值的情况——如果我们写入的速度慢于一秒内弄脏页面的速度，我们简单地重置该值以及 struct task_struct->dirty_paused_when 时间戳为当前时间，因为该线程慢到值得被视为处于自由运行（freerun）状态。

接下来，如果 period 非零，表明与脏页限制相比，弄脏的页数相对较多，我们将其加到 struct task_struct->dirty_paused_when 字段上并重置弄脏的页数，本质上“跳过”这些页面。

<!-- page: 949 -->

最后，如果脏页数量非常少，但高于上次确定的最小暂停周期，我们会增加该值以实现更大的限速效果。

以上所有内容（与内核中的许多部分一样）都是谨慎的启发式步骤，旨在调整算法设计以适应实际工作负载。并且每种情况都会在完成后导致循环退出。请注意，当前线程的 struct task_struct->nr_dirtied_pause 字段仅在最后一种情况下才会更新，尽管我们已经获取了该值应设置为何值的本地副本。

接下来，我们考虑确定的暂停周期超过最大暂停值的情况。在这种情况下，我们会用暂停时间的差值（最大不超过指定的最大暂停时间）来偏移 now 变量，该值将在睡眠时分配给 struct bdi_writeback->dirty_sleep 时间戳。这是一个用于内部目的的启发式步骤，并且会影响 wb_recent_wait() 的调用者，但这超出了本书的范围。

最后，我们实际执行进程的暂停，将其标记为可被杀死（killable），以便睡眠能够正确处理 SIGKILL 信号，并通过 io_schedule_timeout() 执行睡眠。

在此之后，我们执行一些清理工作，并确定是否继续循环，如清单 10-101 所示。

```text
1740                  current->dirty_paused_when = now + pause;
1741                  current->nr_dirtied = 0;
1742                  current->nr_dirtied_pause = nr_dirtied_pause;
1743
1744                    /*
1745                   * This is typically equal to (dirty < thresh) and can also
1746                   * keep "1000+ dd on a slow USB stick" under control.
1747                     */
1748                  if (task_ratelimit)
1749                          break;
1750
1751                    /*
1752                   * In the case of an unresponsive NFS server and the NFS dirty
1753                   * pages exceeds dirty_thresh, give the other good wb's a pipe
1754                   * to go through, so that tasks on them still remain
responsive.
1755                     *
1756                   * In theory 1 page is enough to keep the consumer-producer
1757                   * pipe going: the flusher cleans 1 page => the task dirties 1
1758                   * more page. However wb_dirty has accounting errors.  So use
1759                   * the larger and more IO friendly wb_stat_error.
1760                     */
1761                  if (sdtc->wb_dirty <= wb_stat_error())
1762                          break;
1763
1764                  if (fatal_signal_pending(current))
```

<!-- page: 950 -->

```text
1765                          break;
1766           }
1767          return ret;
1768 }
Listing 10-101: mm/page-writeback.c: balance_dirty_pages() Suffix
```

最后，我们重置当前线程的 struct task_struct->dirty_paused_when 和 nr_dirtied 字段，因为刚刚发生了一次暂停，并设置 nr_dirtied_pause 字段。其值由 wb_min_pause() 确定（参见 Listing 10-96）。

接下来，我们检查 task_ratelimit 值是否非零——如果是（这几乎总是会发生的情况），我们退出循环，操作完成。

如果它确实为零，那么我们就有一个线程，其脏页速率相对于设定点非常高，从而获得了零的位置比率值（由 wb_position_ratio() 确定，参见 Listing 10-86）。

我们首先检查 struct dirty_throttle_control->wb_dirty 字段是否指示脏页数量非常少，如果是，我们提前退出循环。同样，如果有致命信号挂起（使得包含该线程的进程面临被终止的风险），我们也退出。在这两种情况下，我们都退出。

否则，在极端脏页的情况下，我们重复该过程，直到能够使线程恢复正常。

## 10.24 回写块大小

在进行回写时，我们通过 writeback_chunk_size() 确定“块大小”，即在一次批量操作中要回写的页数，该函数在 writeback_sb_inodes() 中被调用（参见 Listing 10-62），我们在 Listing 10-102 中对其进行探讨。

```text
1732 static long writeback_chunk_size(struct bdi_writeback *wb,
1733                                   struct wb_writeback_work *work)
1734 {
1735          long pages;
1736
1737           /*
1738           * WB_SYNC_ALL mode does livelock avoidance by syncing dirty
1739           * inodes/pages in one big loop. Setting wbc.nr_to_write=LONG_MAX
1740           * here avoids calling into writeback_inodes_wb() more than once.
1741            *
1742           * The intended call sequence for WB_SYNC_ALL writeback is:
1743            *
1744           *      wb_writeback()
1745           *          writeback_sb_inodes()       <== called only once
1746           *              write_cache_pages()     <== called once for each inode
1747           *                   (quickly) tag currently dirty pages
1748           *                   (maybe slowly) sync all tagged pages
1749            */
1750          if (work->sync_mode == WB_SYNC_ALL || work->tagged_writepages)
1751                  pages = LONG_MAX;
```

<!-- page: 951 -->

```text
1752          else {
1753                  pages = min(wb->avg_write_bandwidth / 2,
1754                              global_wb_domain.dirty_limit / DIRTY_SCOPE);
1755                  pages = min(pages, work->nr_pages);
1756                  pages = round_down(pages + MIN_WRITEBACK_PAGES,
1757                                     MIN_WRITEBACK_PAGES);
1758           }
1759
1760          return pages;
1761 }
Listing 10-102: fs/fs-writeback.c: writeback_chunk_size()
```

如果用户指定回写应该是同步的，那么我们不施加任何限制，并尽可能多地回写。这样做部分是为了避免活锁，正如注释所描述的那样。

否则，我们将任何单次操作限制为 struct bdi_writeback 的平均写带宽的一半（即需要 1/2 秒的回写时间），或者如果更小，则是按 DIRTY_SCOPE 缩放的脏页阈值，即限制为可用脏页数的 1/8。这进一步限制为 struct wb_writeback_work->nr_pages 中指定的要写入的页数，然后向下舍入到 MIN_WRITEBACK_PAGES 限制，该限制被设置为 4 MiB 的数据量（对于页大小为 4 KiB 的系统，即 1,024 页）。

### 所有这些设计都是为了启发式地避免锁问题并提高性能。

## 10.25 后台回写阈值

在检查以确定当前的 struct bdi_writeback 对象是否超过了后台脏页阈值时，我们使用 wb_over_bg_thresh()，该函数由 wb_check_background_flush() 和 wb_writeback() 调用。

### 我们在清单 10-103 中对此进行了检查，省略了作用域外的 cgroup 处理。

```text
1955 /**
1956   * wb_over_bg_thresh - does @wb need to be written back?
1957   * @wb: bdi_writeback of interest
1958   *
1959   * Determines whether background writeback should keep writing @wb or it's
1960   * clean enough.
1961   *
1962   * Return: %true if writeback should continue.
1963   */
1964 bool wb_over_bg_thresh(struct bdi_writeback *wb)
1965 {
1966          struct dirty_throttle_control gdtc_stor = { GDTC_INIT(wb) };
...
1968          struct dirty_throttle_control * const gdtc = &gdtc_stor;
...
```

<!-- page: 952 -->

```text
1971          unsigned long reclaimable;
1972          unsigned long thresh;
1973
1974           /*
1975           * Similar to balance_dirty_pages() but ignores pages being written
1976           * as we're trying to decide whether to put more under writeback.
1977            */
1978          gdtc->avail = global_dirtyable_memory();
1979          gdtc->dirty = global_node_page_state(NR_FILE_DIRTY);
1980          domain_dirty_limits(gdtc);
1981
1982          if (gdtc->dirty > gdtc->bg_thresh)
1983                  return true;
1984
1985          thresh = wb_calc_thresh(gdtc->wb, gdtc->bg_thresh);
1986          if (thresh < 2 * wb_stat_error())
1987                  reclaimable = wb_stat_sum(wb, WB_RECLAIMABLE);
1988           else
1989                  reclaimable = wb_stat(wb, WB_RECLAIMABLE);
1990
1991          if (reclaimable > thresh)
1992                  return true;
...
2015          return false;
2016 }
Listing 10-103: mm/page-writeback.c: wb_over_bg_thresh()
```

这个函数类似于一个迷你版的 balance_dirty_pages()（参见上面的清单 10-97），只是进行了精简，以便简单地确定是否超过了后台阈值。

建立了一个全局的 struct dirty_throttle_control 状态对象 gdtc，并通过 global_dirtyable_memory()（参见清单 10-78）将可脏化内存分配给 avail，同时将脏页数量设置为全局脏文件计数。这里不考虑正在回写的文件，因为在一般的脏页写入限速逻辑中会考虑它们，因为我们试图查看是否需要回写更多的脏页。

我们按照清单 10-88 中描述的那样，通过 domain_dirty_limits() 建立阈值，然后简单地查看 struct dirty_throttle_control->dirty 值是否超过了刚刚计算出的后台阈值。如果是，则返回指示阈值已被突破，因为全局脏页确实超过了全局后台阈值。

### 如果情况并非如此，我们在 struct bdi_writeback 对象的粒度上执行额外的检查。

我们调用 wb_calc_thresh() 来确定 struct bdi_writeback 指定的脏页阈值，我们在清单 10-104 中对此进行了检查。

```text
776  unsigned long wb_calc_thresh(struct bdi_writeback *wb, unsigned long thresh)
777  {
```

<!-- page: 953 -->

```text
778          struct dirty_throttle_control gdtc = { GDTC_INIT(wb),
779                                                 .thresh = thresh };
780          return __wb_calc_thresh(&gdtc);
781  }
Listing 10-104: mm/page-writeback.c: wb_calc_thresh()
```

这仅仅是 __wb_calc_thresh()（参见清单 10-90）的一个包装器，使用一个局部栈变量作为 struct dirty_throttle_control 对象来传递状态。

我们检索的 WB_RECLAIMABLE 统计信息（注意低计数以避免不准确）指示了脏页的数量（尽管尚未开始回写）。

如果这超过了 struct bdi_writeback 对象的硬脏页阈值，我们启发式地认为这值得进行后台回写，因此返回指示阈值已被突破；否则则不返回该指示。
