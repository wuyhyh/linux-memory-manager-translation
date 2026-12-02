<!-- page: 810 -->

<!-- src: P0810-01..P0810-02; chapter number and split title combined from PDF -->
# 第 10 章 回写

<!-- src: P0810-03 -->
顾名思义，回写是 Linux 最终把页缓存中的数据写回磁盘的过程。内核必须在将写入内容缓存于内存和将其写回磁盘之间取得平衡，还必须处理数据变脏的速度超过回写带宽的情况。本章讨论这一切是如何完成的。

<!-- src: P0810-04 -->
为了跟踪页缓存中哪些页簇需要回写，我们要跟踪哪些页簇自上次与磁盘同步以来发生了变化。这些页称为脏页。与磁盘保持同步（并且处于最新状态，即其内容已经成功从磁盘读入）的页则称为干净页。我们在第 10.1 节讨论脏数据跟踪的过程。

<!-- src: P0810-05 -->
实际的回写过程有两种执行方式：定期在后台执行，或在显式触发同步时执行。页簇一旦变脏，就会自动成为后台回写的对象。具体如下：

<!-- src: P0810-06 -->
Linux 中的回写分为几个不同阶段：

<!-- src: P0810-07 -->
**脏数据跟踪** 首先，我们需要知道页缓存中的数据发生了变化；当数据写入页缓存时，就会发生这种变化。如第 10.1 节所述，被写入的页簇和描述该文件的 inode 都会被标记为脏。

<!-- page: 811 -->

<!-- src: P0811-01 -->
**脏页平衡** 每次数据被标记为脏时，内核都会检查脏数据量是否超过 `vm.dirty_bytes`，或者脏数据量与可用内存的比值是否超过 `vm.dirty_ratio`。如果满足其中一个条件，I/O 操作就会阻塞，并立即执行回写，如第 10.14 节所述。

<!-- src: P0811-02 -->
**后台脏页平衡** 如果不需要直接进行平衡，内核便检查脏数据量是否超过 `vm.dirty_background_bytes`，或者脏数据量与可用内存的比值是否超过 `vm.dirty_background_ratio`（这两个可调参数互斥；设置其中一个时，另一个就会被清除）。只要满足任一条件，就会立即唤醒回写工作队列线程来执行后台回写。这一过程的细节同样见第 10.14 节。

<!-- src: P0811-03 -->
**同步** 用户还可以通过若干系统调用（例如 `sync()`）选择手动触发向磁盘同步。第 10.6 节考察内核如何执行手动磁盘同步。

<!-- src: P0811-04 -->
**后台回写** 如果没有被立即唤醒，那么从上次执行这一检查起经过 `vm.dirty_writeback_centisecs` 后，回写内核线程也会被唤醒；该参数以“厘秒”（即百分之一秒）表示。

<!-- src: P0811-05 -->
**写回磁盘** 或者有人请求同步，或者回写工作队列线程已经识别出需要回写的数据，即存在时间超过 `vm.dirty_expire_centisecs` 的数据。无论哪种情况，都会开始向磁盘回写，如第 10.10 节所述。

<!-- src: P0811-06 -->
**写回块设备** 最终，实际 I/O 必须提交给底层块设备。上面的各个阶段决定了必须回写什么，随后这些内容被转换为块操作；第 9.10.4 节考察了这类操作。

<!-- src: P0811-07 -->
## 10.1 内核中的脏数据跟踪

<!-- src: P0811-08 -->
为了跟踪页缓存中哪些内容需要写回磁盘，我们需要分别跟踪两样东西：脏页簇本身，以及为它们提供后备存储的 inode。

<!-- src: P0811-09 -->
回顾第 4.5 节，`struct address_space` 对象包含在描述它的 `struct inode` 对象之中。图 10-1 展示了如何进行这种跟踪。

<!-- page: 812 -->

<!-- src: P0812-01; original figure and labels preserved in PDF snapshot -->
![图 10-1 原书页图：脏页与 inode 的跟踪关系](../images/page-0812-vector-snapshot.png)

<!-- src: P0812-02 -->
图 10-1：脏页与 inode 的跟踪

<!-- src: P0812-03 -->
为页缓存中存储的数据提供“后备”的每个设备都称为“后备设备”（Backing Device），与之关联的数据称为“后备设备信息”（Backing Device Information），简称 BDI。BDI 通常也被用来指代后备设备本身，本书也沿用这一用法。它们由 `struct backing_dev_info` 类型描述。

<!-- src: P0812-04 -->
每个 BDI 上的回写状态由 `struct bdi_writeback` 对象跟踪；如图 10-1 所示，脏 inode 就记录在该对象的 `b_dirty` 链表中。

<!-- src: P0812-05 -->
我们使用 `xas_set_mark()` 在 `struct address_space->i_pages` 可扩展数组中标记脏页簇；该函数利用可扩展数组的标记功能设置 `PAGECACHE_TAG_DIRTY` 标记。

<!-- src: P0812-06 -->
这样，我们就能使用 `xas_for_each_marked()`，非常迅速地遍历一个 `struct address_space` 中所有的脏页。

<!-- src: P0812-07 -->
在标记脏页后，还需要跟踪哪些 inode 拥有附有脏页的 `struct address_space` 对象。这些 inode 称为“脏 inode”。

<!-- src: P0812-08 -->
如果没有设置内核配置选项 `CONFIG_CGROUP_WRITEBACK`，就只需通过 `struct backing_dev_info->wb` 字段访问该对象，并且每个 BDI 只维护一个回写对象。

<!-- src: P0812-09 -->
这是合理的，因为回写受每个后备设备可用 I/O 带宽的限制，所以回写状态应与各设备关联。

<!-- src: P0812-10a -->
不过，如果使用 cgroup，BDI 的可用带宽可能会在各个 cgroup 之间分配。cgroup 的讨论不在本书范围之内，但值得注意的是：如果设置了 `CONFIG_CGROUP_WRITEBACK`，

<!-- page: 813 -->

<!-- src: P0813-01b -->
相关 `struct bdi_writeback` 对象的指针就会转而存储在 `struct inode->i_wb` 字段中。

<!-- src: P0813-02 -->
无论哪种情况，我们都通过 `inode_to_wb()` 获取相关的 BDI 回写对象。

<!-- src: P0813-03 -->
维护这个链表，就能跟踪哪些 inode 的页是脏的，以及哪些 inode 的页需要回写。第 10.10 节考察最终如何完成这一过程。

<!-- src: P0813-04 -->
将 inode 加入脏链表并把页标记为脏，通常发生在写入操作期间，例如第 10.12 节所讨论的 `write()` 系统调用；也可能由内存映射的文件后备页发生缺页异常引起，这同样在第 10.12 节讨论。

<!-- src: P0813-05 -->
## 10.2 将页簇标记为脏

<!-- src: P0813-06 -->
无论是什么使页变脏，我们都会在 `__folio_mark_dirty()` 中相应地标记可扩展数组，如清单 10-1 所示。

<!-- src: P0813-07; Listing 10-1 exact source code -->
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
```

<!-- src: P0813-08 -->
清单 10-1：`mm/page-writeback.c`：`__folio_mark_dirty()`

<!-- page: 814 -->

<!-- src: P0814-01 -->
这里在持锁状态下为页簇设置 `PAGECACHE_TAG_DIRTY` 标记，同时注意避免与截断操作发生竞争（有关该操作的更多信息，见第 9.9 节）；截断自然会清除 `struct folio->mapping` 字段。

<!-- src: P0814-02 -->
`folio_account_dirtied()` 更新统计数据；如果尚未设置 `struct inode->i_wb` 字段，它还会通过 `inode_attach_wb()` 为其赋值。

<!-- src: P0814-03 -->
## 10.3 将 inode 标记为脏

<!-- src: P0814-04 -->
既然已经在可扩展数组中标记了脏页簇，我们还需要把包容它们的脏 inode 加入 BDI 脏链表，以便到时候知道该回写什么。

<!-- src: P0814-05 -->
这由 `__mark_inode_dirty()` 完成；无论是通过 `write()` 系统调用进行写入，还是发生缺页异常，都会调用它。

<!-- src: P0814-06 -->
页缓存代码必须同时处理 inode 元数据本身的变更回写，以及底层页簇的回写。我们只考察底层数据的回写。不过请注意，inode 标志 `I_DIRTY_SYNC` 和 `I_DIRTY_DATASYNC` 合起来构成掩码 `I_DIRTY_INODE`，表示需要回写这些元数据。

<!-- src: P0814-07 -->
此外，对于以 `lazytime` 选项挂载的文件系统，内核还处理文件时间元数据变更的特殊情况，以 `I_DIRTY_TIME` 表示。这也不在我们的讨论范围内，但值得注意的是，内核确实会处理这些情况。

<!-- src: P0814-08 -->
**注意** Linux 提供三个与文件元数据相关、封装在文件 inode 中的时间戳：`atime`、`ctime` 和 `mtime`。它们分别表示上次访问文件、上次更改文件元数据和上次修改底层文件数据的时间。通常，文件系统的挂载方式使访问时间仅在 `mtime` 或 `ctime` 更新得更晚时才更新（`relatime` 模式），或者仅在绝对必要时才写入磁盘（`lazytime` 模式）。

<!-- src: P0814-09 -->
`I_DIRTY_PAGES` 标志表示底层文件数据已变脏，这正是我们关注的内容。因此，清单 10-2 只考察 `__mark_inode_dirty()` 中与这种情况直接相关的逻辑，略去所有无关代码。

<!-- src: P0814-10; Listing 10-2 begins; exact source code -->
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

<!-- page: 815 -->

<!-- src: P0815-01; Listing 10-2 continued; exact source code -->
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

<!-- page: 816 -->

<!-- src: P0816-01; Listing 10-2 continued; exact source code -->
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
```

<!-- src: P0816-02 -->
清单 10-2：`fs/fs-writeback.c`：`__mark_inode_dirty()`

<!-- src: P0816-03 -->
为标脏操作指定的标志由 `flags` 参数提供。如前所述，我们只关心 `I_DIRTY_PAGES` 标志，不过请注意，`I_DIRTY` 掩码也包含这个标志。

<!-- src: P0816-04 -->
对 `struct inode` 字段的访问在其 `i_lock` 自旋锁保护下执行。首先，只有当这次标脏操作改变了 inode 的状态时，我们才继续；该状态保存在 `struct inode->i_state` 字段中。如果没有变化，就无需进行任何操作。

<!-- src: P0816-05 -->
接着，通过 `was_dirty` 条件判断 inode 之前是否已脏。只有 `flags` 所标识的状态发生变化，才会进入这里；但此前可能被设置的脏标志，可能是 inode、页或 `lazytime` 的脏标志中的不同一种。

<!-- src: P0816-06 -->
如果 inode 已从干净状态变为脏状态，我们就提前通过 `locked_inode_to_wb_and_lock_list()` 获取相应的 `struct bdi_writeback` 对象。

<!-- src: P0816-07 -->
这一步通过 `inode_to_wb()` 处理 `CONFIG_CGROUP_WRITEBACK` 的情况，同时考虑竞争，确保正确进行引用计数，并获取 `struct bdi_writeback->list_lock` 自旋锁。

<!-- src: P0816-08a -->
我们之所以提前这么做，是因为最终将数据冲刷回磁盘的内核线程（见第 10.10 节）可能与我们发生竞争；如果此时不

<!-- page: 817 -->

<!-- src: P0817-01b -->
获取该锁，就可能发生这种竞争。由于 `locked_inode_to_wb_and_lock_list()` 会释放 `struct inode->i_lock`，我们必须重新获取它。

<!-- src: P0817-02 -->
如果 `struct inode->i_state` 中设置了 `I_SYNC_QUEUED`，表示 inode 已进入回写队列，那么就无需采取行动，我们会终止处理。

<!-- src: P0817-03 -->
接着检查 inode 是否已加入 inode 缓存的哈希表；该哈希表由 VFS 维护，以便快速访问。若尚未加入，inode 就不处于能够正确跟踪脏状态的状态，因此终止处理。块设备 inode 是一个例外（见第 9.10.2 节）。

<!-- src: P0817-04 -->
最后，如果 `I_FREEING` 表示 inode 正在释放，也无需继续将其标记为脏。

<!-- src: P0817-05 -->
我们总是在 `struct inode->dirtied_when` 字段记录 inode 被标记为脏的时间；这一信息对于决定何时回写至关重要（详见第 10.10 节）。之后，通过 `inode_io_list_move_locked()` 将 inode 加入 `struct bdi_writeback->b_dirty` 脏链表。

<!-- src: P0817-06 -->
这里有一个重要的细节：将页标记为脏时，传给该函数的 inode 是 `struct address_space->host`。如果例如通过 `/dev/sda1` 直接访问块设备，此处出现的是一个特殊的块设备 inode，而非单个设备文件的 inode；这使标脏时间保持一致。

<!-- src: P0817-07 -->
有关块设备以及通过设备文件直接访问块设备的更多细节，见第 9.10.2 节。

<!-- src: P0817-08 -->
**注意** 内核以 `jiffies` 计时；这是内核内部的一个计数值，每秒更新一定次数。

<!-- src: P0817-09 -->
`inode_io_list_move_locked()` 使用 `struct inode->i_io_list` 链表节点，将 inode 放入 BDI 的脏链表 `struct bdi_writeback->b_dirty`。

<!-- src: P0817-10 -->
每个块设备都有一个回写冲刷内核线程，它依据可调配置执行后台回写（详见第 10.11 节）；当第一个脏 inode 加入与它关联的 `struct bdi_writeback` 脏链表时，该线程便会被唤醒。

<!-- src: P0817-11 -->
为此，我们先在 `inode_io_list_move_locked()` 中检查是否需要唤醒。该函数使用 `wb_io_lists_populated()` 进行判断；如果需要唤醒，后者还会在 `struct bdi_writeback->state` 字段设置 `WB_has_dirty_io` 标志，以记录这种状态。

<!-- src: P0817-12 -->
然后，如果 BDI 具备回写能力，我们便根据这个调用的结果执行 `wb_wakeup_delayed()`；第 10.10 节的清单 10-32 将考察该函数。

<!-- page: 818 -->

<!-- src: P0818-01 -->
## 10.4 缺页异常驱动的脏页跟踪

<!-- src: P0818-02; original diagram and labels preserved in PDF snapshot -->
![图 10-2 原书页图：典型的写入缺页脏页跟踪路径](../images/page-0818-vector-snapshot.png)

<!-- src: P0818-03 -->
图 10-2：典型的写入缺页脏页跟踪

<!-- src: P0818-04 -->
上文第 9.4 节已经讨论了如何从磁盘读入页簇，但尚未探讨内存映射文件中的数据被修改后如何写回磁盘；这里就来讨论这个过程。

<!-- src: P0818-05 -->
我们利用硬件内存管理机制来判断文件后备映射何时被写入：在映射内容干净时将其设为只读，一旦发生写入，便触发文件系统专用的钩子。

<!-- src: P0818-06 -->
这一过程由第 6.9 节和清单 6-39 讨论的 `wp_page_shared()` 处理。它最终调用 `do_page_mkwrite()`（见清单 6-31），后者调用 VMA 的 `struct vm_area_struct->vm_ops` 字段所指定的 `struct vm_operations_struct->page_mkwrite` 回调。

<!-- src: P0818-07 -->
如第 9.1 节所述，VMA 被内存映射时，会调用 `struct file->f_op` 中的 `struct file_operations->mmap`；正是这个操作指定了 `struct vm_area_struct->vm_ops` 的各个回调，其中包括 `page_mkwrite`。

<!-- src: P0818-08 -->
大多数文件系统在建立内存映射时使用通用函数 `generic_file_mmap()`，如清单 10-3 所示。

<!-- src: P0818-09; Listing 10-3 begins; exact source code -->
```text
3431 /* This is used for a general mmap of a disk file */
3432
3433 int generic_file_mmap(struct file *file, struct vm_area_struct *vma)

<!-- page: 819 -->

<!-- src: P0819-01; Listing 10-3 continued; exact source code -->
3434 {
3435          struct address_space *mapping = file->f_mapping;
3436
3437          if (!mapping->a_ops->read_folio)
3438                  return -ENOEXEC;
3439           file_accessed(file);
3440          vma->vm_ops = &generic_file_vm_ops;
3441          return 0;
3442 }
```

<!-- src: P0819-02 -->
清单 10-3：`mm/filemap.c`：`generic_file_mmap()`

<!-- src: P0819-03 -->
该函数将 `struct vm_area_struct->vm_ops` 设为 `generic_file_vm_ops` 对象；该对象指定 `fault`、`map_pages` 和 `page_mkwrite` 三个回调，如清单 10-4 所示。

<!-- src: P0819-04; Listing 10-4 exact source code -->
```text
3425 const struct vm_operations_struct generic_file_vm_ops = {
3426          .fault          = filemap_fault,
3427          .map_pages      = filemap_map_pages,
3428          .page_mkwrite   = filemap_page_mkwrite,
3429 };
```

<!-- src: P0819-05 -->
清单 10-4：`mm/filemap.c`：`generic_file_vm_ops`

<!-- src: P0819-06 -->
上文第 9.4 节已在清单 9-35 中讨论 `filemap_fault()`，并在清单 9-84 中讨论 `filemap_map_pages()`。

<!-- src: P0819-07 -->
不过，我们尚未考察 `filemap_page_mkwrite()`；它决定页簇如何被标记为脏，如清单 10-5 所示。

<!-- src: P0819-08; Listing 10-5 begins; exact source code -->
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

<!-- page: 820 -->

<!-- src: P0820-01; Listing 10-5 continued; exact source code -->
3420 out:
3421          sb_end_pagefault(mapping->host->i_sb);
3422          return ret;
3423 }
```

<!-- src: P0820-02 -->
清单 10-5：`mm/filemap.c`：`filemap_page_mkwrite()`

<!-- src: P0820-03 -->
函数首先调用 `sb_start_pagefault()`，递增专用于缺页异常的 `struct sb_writers` 读写信号量；设置这一机制是为了允许冻结文件系统，使其保持稳定，如清单 10-6 所示。`sb_end_pagefault()` 则撤销这项锁定。

<!-- src: P0820-04; Listing 10-6 exact source code -->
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
```

<!-- src: P0820-05 -->
清单 10-6：`include/linux/fs.h`：`sb_start_pagefault()`

<!-- src: P0820-06 -->
`file_update_time()` 更新文件的 `mtime` 和 `ctime`，随后通过 `folio_lock()` 获取页簇锁。和缺页处理逻辑中的常见做法一样，这个函数返回时仍锁定页簇，并由调用者按需要解锁。

<!-- src: P0820-07 -->
获得锁后，我们照例检查映射是否仍与预期一致，以确认页簇未被截断。

<!-- src: P0820-08 -->
取得正确且已锁定的页簇之后，就在 `folio_mark_dirty()` 中将页簇标记为脏，如清单 10-8 所示。

<!-- src: P0820-09 -->
我们很快会考察这个函数，但先看看剩余部分，特别是清单 10-7 中的 `folio_wait_stable()`。

<!-- page: 821 -->

<!-- src: P0821-01; Listing 10-7 exact source code -->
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
```

<!-- src: P0821-02 -->
清单 10-7：`mm/page-writeback.c`：`folio_wait_stable()`

<!-- src: P0821-03 -->
缺页异常处理完成、页簇解锁后，使用该映射的用户态代码就可以随意向页簇写入。如果页簇正被写回底层块设备，用户的写入可能与回写代码发生竞争，造成撕裂写入。设想一个缓冲区包含 `AAAAAA`：前三个字节已经写回块设备，此时用户在回写完成前向缓冲区写入 `BBBBBB`，于是最后三个字节得以从缓冲区的新状态写出。结果，磁盘上的内容变成 `AAABBB`。这是可观察到的数据损坏，而内核仍会将页簇标记为干净且处于最新状态，就好像它反映了磁盘内容一样，尽管事实并非如此。

<!-- src: P0821-04 -->
无论内核采取什么办法缓解这种情况，第二次写入发生时，页簇都会被标记为脏，磁盘上的内容最终也会被写出，与页缓存保持一致。

<!-- src: P0821-05 -->
对许多现代文件系统和后备设备来说，这已经足够。不过，用户必须预料到：在这样的系统中，写入有可能损坏，即使导致损坏的竞争极不可能发生；因此，断电可能造成可观察到的损坏。

<!-- src: P0821-06 -->
然而，在某些情况下，这种可能性无法容忍。例如，NFS 文件系统允许其他系统观察写入的数据。此外，某些块设备可能无法容忍写入中途发生这种竞争，或者块设备或文件系统依赖校验和始终保持一致。

<!-- page: 822 -->

<!-- src: P0822-01 -->
在这些情况下，要么文件系统采用自己的方法保持一致性，要么块设备或文件系统设置一个标志，表明写入必须稳定；也就是说，在继续操作前，必须等待任何并行回写完成。

<!-- src: P0822-02 -->
这通过超级块标志 `SB_I_STABLE_WRITES` 实现，它设置在 `struct super_block->s_iflags` 中。该标志可以由文件系统本身设置，也可以由块设备通过 `set_bdev_super()` 中的 `bdev_stable_writes()` 谓词确定；后者检查 `QUEUE_FLAG_STABLE_WRITES` 标志。

<!-- src: P0822-03 -->
例如，RAID 5 阵列就要求这样做，因为它需要保证各磁盘之间的奇偶校验；如果写入不稳定，就无法保证这一点。

<!-- src: P0822-04 -->
如果要求稳定写入，我们就通过 `folio_wait_writeback()` 等待剩余回写完成。它属于页簇等待逻辑的一部分，因此第 9.11 节和清单 9-146 已讨论过。

<!-- src: P0822-05 -->
有关这一问题的进一步讨论，还可参见第 10.10 节和清单 10-26。

<!-- src: P0822-06 -->
回到页簇标脏，我们在清单 10-8 中考察这个函数。

<!-- src: P0822-07; Listing 10-8 begins; exact source code -->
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

<!-- page: 823 -->

<!-- src: P0823-01; Listing 10-8 continued; exact source code -->
2746                  if (folio_test_reclaim(folio))
2747                          folio_clear_reclaim(folio);
2748                  return mapping->a_ops->dirty_folio(mapping, folio);
2749           }
2750
2751          return noop_dirty_folio(mapping, folio);
2752 }
```

<!-- src: P0823-02 -->
清单 10-8：`mm/page-writeback.c`：`folio_mark_dirty()`

<!-- src: P0823-03 -->
函数首先处理一种竞争情况，然后把操作交给文件系统专用的 `struct address_space->a_ops->dirty_folio` 函数；它位于 `struct address_space_operations` 回调对象中。

<!-- src: P0823-04 -->
同样，各文件系统可以自行定制这个回调，但许多文件系统会把它交给通用库函数 `block_dirty_folio()`。清单 10-9 展示该函数（略去讨论范围之外的 cgroup 逻辑）。

<!-- src: P0823-05; Listing 10-9 begins; exact source code -->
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

<!-- page: 824 -->

<!-- src: P0824-01; Listing 10-9 continued; exact source code -->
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
```

<!-- src: P0824-02 -->
清单 10-9：`fs/buffer.c`：`block_dirty_folio()`

<!-- src: P0824-03 -->
函数首先执行一些块相关的逻辑，将所有已附加的 `struct buffer_head` 对象标记为脏。有关缓冲区头的更多信息见第 9.10.1 节；简而言之，这里通过 `folio_buffers()` 取得把磁盘块映射到页簇的已附加缓冲区头，然后逐个遍历并设置脏标志。

<!-- src: P0824-04 -->
执行这一操作时持有 `struct address_space->private_lock` 自旋锁，因为所有已附加的缓冲区头都放在 `struct folio->private` 字段中。

<!-- src: P0824-05 -->
实际将页簇标记为脏的过程相对简单：调用上文清单 10-1 附近讨论的 `__folio_mark_dirty()`，在可扩展数组中标记脏页簇；再调用清单 10-2 所示的 `__mark_inode_dirty()`，将实际 inode 标记为脏，并按上文所述将它加入 `struct bdi_writeback` 的脏链表。

<!-- src: P0824-06 -->
只有页簇原先尚未标记为脏时，才执行这些操作；为方便起见，函数返回布尔值来表明是否属于这种情况。

<!-- src: P0824-07 -->
页簇标脏完成后，缺页异常处理程序执行各项收尾工作，接着在 `wp_page_shared()` 中（见第 6.9 节和清单 6-39）调用 `fault_dirty_shared_page()`（见清单 6-40）。后者执行关键的 `balance_dirty_pages_ratelimited()` 函数；下文第 10.14 节和清单 ?? 将讨论该函数。

<!-- page: 825 -->

<!-- src: P0825-01 -->
每次页簇被标记为脏，都会进行这种平衡；它是回写机制的关键部分。由于这一过程总会发生，我们把说明留到第 10.14 节。

<!-- src: P0825-02 -->
## 10.5 文件写入时的脏页跟踪

<!-- src: P0825-03; original diagram and labels preserved in PDF snapshot -->
![图 10-3 原书页图：典型的文件写入脏页跟踪路径](../images/page-0825-vector-snapshot.png)

<!-- src: P0825-04 -->
图 10-3：典型的文件写入脏页跟踪

<!-- src: P0825-05a -->
上文第 9.3 节已经讨论了如何通过 `read()` 系统调用从页缓存读取文件。写入时，我们执行的任务与写入缺页异常所执行的基本相同（上文第 10.12 节已讨论），只是这一过程跨越

<!-- page: 826 -->

<!-- src: P0826-01b -->
写入的整个范围，并将数据从输入的用户缓冲区复制到页缓存页簇中。

<!-- src: P0826-02 -->
假设文件系统提供了 `struct file->f_op->write_iter` 回调，那么 `write` 系统调用会调用 `ksys_write()`，后者依次调用 `vfs_write()` 和 `new_sync_write()`，再由 `call_write_iter()` 调用 `struct file->f_op->write_iter`。

<!-- src: P0826-03 -->
文件系统仍然可以自由选择具体实现；不过，许多文件系统使用库函数 `generic_file_write_iter()`。它又调用 `__generic_file_write_iter()` 来完成主要工作（期间以写模式持有 `struct inode->i_rwsem` 读写信号量）；如果此次写入配置为需要同步，它还调用 `generic_write_sync()` 将数据同步到磁盘。

<!-- src: P0826-04 -->
第 10.6 节讨论写入同步，并在其中的清单 10-14 考察 `generic_write_sync()`。

<!-- src: P0826-05 -->
清单 10-10 展示 `__generic_file_write_iter()`，略去不在本书讨论范围内的直接写入逻辑。

<!-- src: P0826-06; Listing 10-10 begins; exact source code -->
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

<!-- page: 827 -->

<!-- src: P0827-01; Listing 10-10 continued; exact source code -->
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
```

<!-- src: P0827-02 -->
清单 10-10：`mm/filemap.c`：`__generic_file_write_iter()`

<!-- src: P0827-03 -->
该函数首先通过 `inode_to_bdi()` 取得 inode 的后备设备对象，并把它设置为当前线程的后备设备字段；随后通过 `file_remove_privs()` 移除文件可能具有的特殊权限，例如 `suid` 或 capabilities；再通过 `file_update_time()` 相应地更新 `mtime` 和 `ctime`；最后将实际写入交给 `generic_perform_write()`。

<!-- src: P0827-04 -->
写入完成后，迭代器的写入位置会相应更新，当前线程的后备设备字段则被清除。

<!-- src: P0827-05 -->
实际的写入主体在 `generic_perform_write()` 中完成，我们在清单 10-11 中考察它（略去讨论范围之外的实时内核逻辑，以及与 x86-64 无关的 dcache 冲刷）。

<!-- src: P0827-06; Listing 10-11 begins; exact source code -->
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

<!-- page: 828 -->

<!-- src: P0828-01; Listing 10-11 continued; exact source code -->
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

<!-- page: 829 -->

<!-- src: P0829-01; Listing 10-11 continued; exact source code -->
3770                  written += status;
3771
3772                  balance_dirty_pages_ratelimited(mapping);
3773          } while (iov_iter_count(i));
3774
3775          return written ? written : status;
3776 }
```

<!-- src: P0829-02 -->
清单 10-11：`mm/filemap.c`：`generic_perform_write()`

<!-- src: P0829-03 -->
为简洁起见，我们略去一些迭代器的收尾工作；读取场景下的这些内容已在第 9.3 节详细考察过。这里重点关注函数中与写入操作有关的部分。

<!-- src: P0829-04 -->
如图 10-3 所突出显示的，该函数可分为三个关键部分：“写入开始”操作、通过 `copy_page_from_iter_atomic()` 将用户缓冲区的数据复制到页缓存页簇，以及“写入结束”操作。最后一个操作最终会在 `struct address_space->i_pages` 可扩展数组中标记脏页簇，并把脏 inode 加入 `struct bdi_writeback->b_dirty` 脏链表。

<!-- src: P0829-05 -->
和往常一样，“写入开始”操作 `struct address_space->a_ops->write_begin`（`struct address_space_operations` 回调对象的一部分）可以由文件系统定制，不过通常会交给通用库函数 `block_write_begin()`；我们在清单 10-12 中考察它。

<!-- src: P0829-06; Listing 10-12 begins; exact source code -->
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

<!-- page: 830 -->

<!-- src: P0830-01; Listing 10-12 continued; exact source code -->
2124          *pagep = page;
2125          return status;
2126 }
```

<!-- src: P0830-02 -->
清单 10-12：`fs/buffer.c`：`block_write_begin()`

<!-- src: P0830-03 -->
它首先通过 `grab_cache_page_write_begin()` 从页缓存中实际取出页缓存页簇，如清单 ?? 所示。

<!-- src: P0830-04; Listing 10-13 exact source code -->
```text
111  struct page *grab_cache_page_write_begin(struct address_space *mapping,
112                                          pgoff_t index)
113  {
114          unsigned fgp_flags = FGP_LOCK | FGP_WRITE | FGP_CREAT | FGP_STABLE;
115
116          return pagecache_get_page(mapping, index, fgp_flags,
117                          mapping_gfp_mask(mapping));
118  }
```

<!-- src: P0830-05 -->
清单 10-13：`mm/folio-compat.c`：`grab_cache_page_write_begin()`

<!-- src: P0830-06 -->
它所委托的 `pagecache_get_page()` 最终包装了我们在第 9.5.3 节及从清单 ?? 开始的一系列清单中考察过的 `__filemap_get_folio()`。

<!-- src: P0830-07 -->
这里设置 `FGP_LOCK`、`FGP_WRITE`、`FGP_CREAT` 和 `FGP_STABLE` 标志，使返回的页簇处于锁定状态、可写、在不存在时被创建，并且在获取后已执行 `folio_wait_stable()`（有关这种稳定性的含义，详见清单 10-7）。

<!-- src: P0830-08 -->
这意味着，该函数要么返回页缓存条目，要么在无法分配新条目时返回 `NULL`。因此，如果失败，`block_write_begin()` 会以 `ENOMEM` 错误退出。

<!-- src: P0830-09 -->
`block_write_begin()` 将主要工作交给 `__block_write_begin()`，后者又将主要工作交给 `__block_write_begin_int()`。

<!-- src: P0830-10 -->
`__block_write_begin_int()` 设置 `struct buffer_head` 对象；第 9.10.1 节已描述这种对象，它将磁盘块映射到页簇，并在继续操作前，把先前尚未读入的数据读进页缓存。

<!-- src: P0830-11 -->
该函数非常专注于块 I/O，因此不在本书讨论范围内。不过，有关块写入的简要讨论可参见第 9.10.4 节。

<!-- src: P0830-12 -->
现在，所有页缓存页簇都已位于内存中，我们可以通过 `copy_page_from_iter_atomic()` 安全地将用户缓冲区数据复制到页缓存条目。完成之后，就该把页簇和 inode 标记为脏，以备回写。

<!-- src: P0830-13 -->
同样，文件系统对这个过程有很大的控制权：“写入结束”回调由 `struct address_space->a_ops->write_end` 指定。不过，文件系统也常常把它交给库函数 `generic_write_end()`。

<!-- src: P0830-14 -->
`generic_write_end()` 执行一般性的收尾工作，而将主要工作交给 `block_write_end()`；后者又把关键逻辑交给 `__block_commit_write()`。

<!-- src: P0830-15 -->
`__block_commit_write()` 相当专注于块 I/O，因此我们把它的考察留在第 9.10.4 节和清单 9-132。

<!-- page: 831 -->

<!-- src: P0831-01 -->
不过，需要注意的关键点是：首次将页簇标记为脏时，该函数会调用 `mark_buffer_dirty()`。同样，这个函数的讨论留在下文第 9.10.4 节和清单 9-133。但无论如何，我们可以看到一个关键事实：如果页簇此前不是脏的，`mark_buffer_dirty()` 就会通过 `__set_page_dirty()` 将相关页簇标记为脏；上文清单 10-1 附近已经讨论过，后者只是 `__folio_mark_dirty()` 的包装。这样，页簇就会在对应的可扩展数组中被标记为脏。

<!-- src: P0831-02 -->
`mark_buffer_dirty()` 还会通过上文清单 10-2 所示的 `__mark_inode_dirty()` 将 inode 标记为脏；如前所述，该函数将实际 inode 标记为脏，并把它加入 `struct bdi_writeback` 脏链表。

<!-- src: P0831-03 -->
这清楚地说明了写入文件如何使页缓存页簇被正确标记为脏。不过，`generic_perform_write()` 还执行一项任务：通过 `balance_dirty_pages_ratelimited()` 进行脏页平衡；下文第 10.14 节和清单 10-79 将对此加以讨论。

<!-- src: P0831-04 -->
## 10.6 同步到磁盘

<!-- src: P0831-05 -->
有时用户需要手动确保页缓存已同步到磁盘；这最终会调用第 10.10 节描述的核心回写逻辑。多种系统调用可以实现这一点，如图 10-4 所示（这里略去 `sync_file_range()` 和 `sync_file_range2()` 系统调用，因为它们被认为是危险的）。

<!-- src: P0831-06; original diagram and labels preserved in PDF snapshot -->
![图 10-4 原书页图：页缓存同步调用路径](../images/page-0831-vector-snapshot.png)

<!-- src: P0831-07 -->
图 10-4：页缓存同步

<!-- src: P0831-08 -->
图例：

<!-- page: 832 -->

<!-- src: P0832-01 -->
`A` 表示同步过程的入口。

<!-- src: P0832-02 -->
`B` 表示实际回写过程中的函数；该过程见第 10.10 节。

<!-- src: P0832-03 -->
*请注意，图中还包括 `generic_write_sync()` 调用；我们在第 10-3 节讨论过它。若打开文件时指定了同步选项（且文件系统选择使用这个通用库函数），`generic_file_write_iter()` 就会调用它。清单 10-14 将考察该函数。

<!-- src: P0832-04; Listing 10-14 exact source code -->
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
```

<!-- src: P0832-05 -->
清单 10-14：`include/linux/fs.h`：`generic_write_sync()`

<!-- src: P0832-06 -->
该函数最终将操作交给 `vfs_fsync_range()`；下文清单 10-19 会描述后者。当 `iocb_is_dsync()` 检查到由 `struct kiocb` 描述的迭代器配置为需要同步时，才执行这一操作。

<!-- src: P0832-07 -->
## 10.7 `sync`

<!-- src: P0832-08 -->
把页缓存同步到磁盘的最通用方式是 `sync()` 系统调用。大多数 Linux 用户都熟悉 `sync` 命令行工具：如果不指定参数，它就会调用该系统调用，执行一般性的文件系统同步。清单 10-15 考察 `sync()` 系统调用。

<!-- src: P0832-09; Listing 10-15 begins; exact source code -->
```text
111  SYSCALL_DEFINE0(sync)
112  {
113          ksys_sync();

<!-- page: 833 -->

<!-- src: P0833-01; Listing 10-15 continued; exact source code -->
114          return 0;
115  }
```

<!-- src: P0833-02 -->
清单 10-15：`fs/sync.c`：`sync()` 系统调用

<!-- src: P0833-03 -->
它把操作的核心交给 `ksys_sync()`；我们在清单 10-16 中考察后者。

<!-- src: P0833-04 -->
请注意，我们用 `enum wb_reason` 枚举类型跟踪回写原因。这里通过 `WB_REASON_SYNC` 表示回写是为了执行同步。

<!-- src: P0833-05; Listing 10-16 exact source code -->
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
```

<!-- src: P0833-06 -->
清单 10-16：`fs/sync.c`：`ksys_sync()`

<!-- src: P0833-07 -->
该函数以流水线方式执行同步：先确保所有待处理的回写请求都已提交 I/O，再逐项同步各个 I/O 操作，依次等待其完成。步骤如下：

<!-- src: P0833-08 -->
**唤醒冲刷线程** 首先通过 `wakeup_flusher_threads()` 唤醒执行后台回写冲刷的内核线程。下文第 10.10 节考察这些线程的行为。这应当使所有脏 inode 的 I/O 操作被提交。

<!-- src: P0833-09a -->
**同步回写** 通过 `iterate_supers()` 遍历每个超级块，使用 `sync_inodes_one_sb()` 同步数据和文件系统元数据。该函数包装了对 `sync_inodes_sb()` 的调用；我们在第 10.10 节和清单

<!-- page: 834 -->

<!-- src: P0834-01b -->
10-39 中考察它。这是实际执行同步回写的关键函数。

<!-- src: P0834-02 -->
**同步超级块元数据** 确保同步超级块元数据，具体操作由超级块操作实现；该操作位于 `struct super_block->s_op->sync_fs` 所指定的 `struct super_operations` 回调对象中。`sync_fs_one_sb()` 包装了这一过程。由于它涉及文件系统元数据，我们不作详细考察。

<!-- src: P0834-03 -->
**同步块设备** 通过 `sync_bdevs()` 同步文件系统元数据写入所产生的 I/O 操作（有关原始块设备文件系统的更多信息，见第 9.10.2 节）。这一函数不在本书讨论范围内。

<!-- src: P0834-04 -->
**笔记本电脑模式处理** 这是一个特殊模式，不在本书讨论范围内。

<!-- src: P0834-05 -->
## 10.8 `syncfs`

<!-- src: P0834-06 -->
`syncfs()` 系统调用与 `sync()` 执行相同的任务，但只作用于包含指定文件的文件系统。`syncfs()` 系统调用包装了对 `sync_filesystem()` 的调用，如清单 10-17 所述。

<!-- src: P0834-07; Listing 10-17 begins; exact source code -->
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

<!-- page: 835 -->

<!-- src: P0835-01; Listing 10-17 continued; exact source code -->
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
```

<!-- src: P0835-02 -->
清单 10-17：`fs/sync.c`：`sync_filesystem()`

<!-- src: P0835-03 -->
显然，只有当超级块可读写时才继续执行；这一点通过 `sb_rdonly()` 检查。它沿用 `ksys_sync()` 建立的模式：先启动后台回写，再执行会阻塞等待的回写。

<!-- src: P0835-04 -->
**启动页簇回写** 首先通过 `writeback_inodes_sb()` 启动这个超级块上的回写过程。这是异步执行的。详见第 10.10 节的清单 10-40。

<!-- src: P0835-05 -->
**启动超级块同步** 与 `ksys_sync()` 一样，超级块元数据的同步通过 `s_op->sync_fs` 执行；此时不等待过程完成。

<!-- src: P0835-06 -->
**启动块设备同步** 文件系统元数据，以及直接写入块设备的数据，存放在第 9.10.2 节描述的块设备文件系统中。`sync_blockdev_nowait()` 包装了对块设备 inode 执行的 `filemap_flush()` 调用，从而触发这些数据的异步回写。详见第 10.10 节的清单 10-68。

<!-- src: P0835-07 -->
**等待页簇回写** 现在通过 `sync_inodes_sb()` 回写脏页簇，并等待每项操作完成，如第 10.10 节和清单 10-39 所示。

<!-- src: P0835-08 -->
**等待超级块同步** 再次调用 `s_op->sync_fs()`，但这次指定同步执行并等待每项操作完成，以同步超级块元数据。

<!-- src: P0835-09a -->
**等待块设备同步** 最后，通过 `sync_blockdev()` 等待承载该超级块的块设备所对应的块设备文件系统完成回写。它最终调用

<!-- page: 836 -->

<!-- src: P0836-01b -->
`filemap_write_and_wait()`；后者对整个地址范围调用 `filemap_write_and_wait_range()`。我们在第 10.10 节和清单 10-71 中考察这一函数。

<!-- src: P0836-02 -->
## 10.9 `fsync`

<!-- src: P0836-03 -->
除了对整个系统或整个文件系统进行同步，还可以按文件同步。`fsync()` 和 `fdatasync()` 系统调用分别实现这种操作，其内核实现分别位于 `fsync()` 和 `fdatasync()` 中。

<!-- src: P0836-04 -->
如清单 10-18 所示，这两个函数最终都调用 `do_fsync()`；前者将 `datasync` 设为 `0`（即假），后者设为 `1`（即真）。该参数表示是否要与数据页簇一同回写文件系统元数据：前者需要，后者不需要。

<!-- src: P0836-05; Listing 10-18 exact source code -->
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
```

<!-- src: P0836-06 -->
清单 10-18：`fs/sync.c`：`do_fsync()`

<!-- src: P0836-07 -->
如果传入的 `fd` 有效，函数会增加与其关联的 `struct file` 的引用计数，再把操作交给 `vfs_fsync()`；操作完成后减少引用计数，并返回出现的错误。

<!-- src: P0836-08 -->
`vfs_fsync()` 只是 `vfs_fsync_range()` 的简单包装，传入的范围指定要同步整个文件。我们在清单 10-19 中考察后者（略去讨论范围之外的脏时间逻辑）。

<!-- src: P0836-09; Listing 10-19 begins; exact source code -->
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

<!-- page: 837 -->

<!-- src: P0837-01; Listing 10-19 continued; exact source code -->
181  {
182          struct inode *inode = file->f_mapping->host;
183
184          if (!file->f_op->fsync)
185                  return -EINVAL;
...
188          return file->f_op->fsync(file, start, end, datasync);
189  }
```

<!-- src: P0837-02 -->
清单 10-19：`fs/sync.c`：`vfs_fsync_range()`

<!-- src: P0837-03 -->
它将 `fsync` 操作交给 `struct file_operations` 回调对象中的 `struct file->f_op->fsync` 函数。

<!-- src: P0837-04 -->
一如既往，文件系统可以自行决定具体实现方式；不过，它们通常会调用为这一操作提供的库函数 `generic_file_fsync()`，如清单 ?? 所示。

<!-- src: P0837-05; Listing 10-20 exact source code -->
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
```

<!-- src: P0837-06 -->
清单 10-20：`fs/libfs.c`：`generic_file_fsync()`

<!-- src: P0837-07 -->
它把主要工作交给 `__generic_file_fsync()`，随后通过 `blkdev_issue_flush()` 对底层块设备执行一次冲刷操作；第 9.10.5 节的清单 9-134 已展示后者。我们在清单 10-21 中考察 `__generic_file_fsync()`。

<!-- src: P0837-08; Listing 10-21 begins; exact source code -->
```text
1096 /**
1097   * __generic_file_fsync - generic fsync implementation for simple filesystems
1098   *

<!-- page: 838 -->

<!-- src: P0838-01; Listing 10-21 continued; exact source code -->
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
```

<!-- src: P0838-02 -->
清单 10-21：`fs/libfs.c`：`__generic_file_fsync()`

<!-- src: P0838-03 -->
它通过 `file_write_and_wait_range()` 执行写入；我们在第 10.10 节和清单 10-74 中考察该函数。

<!-- src: P0838-04 -->
接着获取 inode 锁，再通过 `sync_mapping_buffers()` 提交与文件有关的所有未完成 I/O；这一函数不在本书讨论范围内。

<!-- page: 839 -->

<!-- src: P0839-01 -->
取得 inode 锁后，就可以检查 inode 当前状态，以决定是否通过 `sync_inode_metadata()` 回写 inode 专有元数据。如果 inode 根本不是脏的，自然不必回写；同样，如果用户并未指定只回写数据页（由 `datasync` 参数表示），就会回写这些元数据。

<!-- src: P0839-02 -->
还要处理一个边界情况：调用者要求只回写数据页，但 inode 仍被标记为因数据页而变脏；这时仍应将这些元数据写回磁盘。

<!-- src: P0839-03 -->
最后，通过 `file_check_and_advance_wb_err()` 取得操作期间出现的错误，并将其返回给调用者。

<!-- src: P0839-04 -->
## 10.10 写回磁盘

<!-- src: P0839-05 -->
最终执行向磁盘回写的代码路径如图 10-5 所示。

<!-- page: 840 -->

<!-- src: P0840-01; original diagram and labels preserved in PDF snapshot -->
![图 10-5 原书页图：核心回写代码路径](../images/page-0840-vector-snapshot.png)

<!-- src: P0840-02 -->
图 10-5：核心回写代码路径

<!-- src: P0840-03 -->
数据最终写回磁盘主要有两种方式：后台冲刷线程定期执行，或者由冲刷操作直接触发（有关如何通过系统调用完成后一种操作，见第 10.6 节）。

<!-- src: P0840-04 -->
不过，从内核角度看，还有一种更重要的区分：一类操作跨越文件系统，由后台冲刷线程处理（令人困惑的是，这既包括后台回写，也包括一般性的同步），我们在第 10.11 节考察；另一类操作由文件同步产生，我们在第 10.13 节考察。

<!-- src: P0840-05a -->
不过，这两类操作都必须与块设备（BDI）的脏数据跟踪交互。回顾图 10-1，每个 BDI 都关联一个或多个 `struct bdi_writeback` 对象，每个对象独立表示待执行的

<!-- page: 841 -->

<!-- src: P0841-01b -->
回写工作；这些工作可以按照块设备当前的 I/O 带宽限速。

<!-- src: P0841-02 -->
只有使用内存 cgroup 进行回写时，`struct bdi_writeback` 对象数量才会超过 BDI 数量。这不在本书讨论范围内。

<!-- src: P0841-03 -->
我们在清单 10-22 中考察 `struct bdi_writeback` 类型，略去讨论范围之外的 cgroup 逻辑和脏时间戳跟踪。

<!-- src: P0841-04; Listing 10-22 begins; exact source code -->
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

<!-- page: 842 -->

<!-- src: P0842-01; Listing 10-22 continued; exact source code -->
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
```

<!-- src: P0842-02 -->
清单 10-22：`include/linux/backing-dev-defs.h`：`struct bdi_writeback`

<!-- src: P0842-03 -->
第 10.1 节已经讨论过 `b_dirty` 链表；它是跟踪所有需要回写的脏 inode 的关键链表。

<!-- src: P0842-04 -->
我们还维护许多统计数据，用于控制冲刷线程的行为；本书在第 ?? 节开头描述过这一行为，稍后考察后台回写时还会继续讨论，并将在下文第 10.14 节讨论脏写入的整体平衡过程。

<!-- src: P0842-05 -->
后台回写的关键字段是 `b_io` 和 `b_more_io`：它们分别跟踪已安排立即回写的 inode，以及将在下一次后台冲刷间隔处理的 inode。第 10.11 节将详细考察后台回写过程。

<!-- src: P0842-06 -->
最终，回写针对具体 inode 执行；在 `do_writepages()`（见清单 10-23）中，由 `struct writeback_control` 对象表达具体如何回写（见清单 10-24）。

<!-- src: P0842-07 -->
不过，当我们指定的回写只覆盖一部分脏 inode，且需要特定行为时——后台回写（见第 10.11 节）和同步（见第 10.6 节）就是这样——只需用到 `struct writeback_control` 的部分字段来指定所需的回写行为。

<!-- src: P0842-08 -->
这由 `struct wb_writeback_work` 类型实现（第 10.11 节及清单 10-38 将考察它）；该对象最终传给 `wb_writeback()`（见同一节的清单 10-55）。

<!-- src: P0842-09 -->
如果除第 10.11 节所述的后台回写外，还需执行其他工作（例如同步），就把它们指定在 `struct bdi_writeback->work_list` 字段中；当后台冲刷线程被唤醒时，`wb_do_writeback()`（见第 10.11 节清单 10-50）会处理这些工作。

<!-- src: P0842-10 -->
无论经过哪条路径，实际的回写过程都由 `do_writepages()` 执行，如清单 10-23 所示。

<!-- src: P0842-11; Listing 10-23 begins; exact source code -->
```text
2457 int do_writepages(struct address_space *mapping, struct writeback_control *wbc
)
2458 {

<!-- page: 843 -->

<!-- src: P0843-01; Listing 10-23 continued; exact source code -->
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
```

<!-- src: P0843-02 -->
清单 10-23：`mm/page-writeback.c`：`do_writepages()`

<!-- src: P0843-03 -->
首先通过 `inode_to_wb_wbc()` 取得与这个 `struct address_space` 页缓存对象关联的 `struct bdi_writeback` 对象。

<!-- src: P0843-04 -->
我们利用每 CPU 统计数据，维护对回写带宽的估计；这些统计数据记录变脏和写出的基本页数量，保存在 `struct bdi_writeback->stat` 数组中。

<!-- src: P0843-05 -->
回写前，通过 `wb_bandwidth_estimate_start()` 将当前变脏和写出的基本页数量分别记录到 `dirtied_stamp` 和 `written_stamp` 字段，并设置上次更新时间戳字段 `bw_time_stamp`。

<!-- src: P0843-06a -->
接着进入循环，将实际写入操作交给 `struct address_space->a_ops->writepages` 处理函数（来自页缓存条目的

<!-- page: 844 -->

<!-- src: P0844-01b -->
`struct address_space_operations` 回调对象）；若文件系统没有指定该函数，则使用 `generic_writepages()`。

<!-- src: P0844-02 -->
只有当 `writepages` 因内存不足而失败，并且 `struct writeback_control` 指定的同步模式为 `WB_SYNC_ALL` 时，循环才会继续；这一模式表示调用者期待函数返回时操作已完成。

<!-- src: P0844-03 -->
在这种情况下，`reclaim_throttle()` 会调整回收行为以适应当前情形（更多细节见内存回收章节）。

<!-- src: P0844-04 -->
最后，如果处于带宽间隔 `BANDWIDTH_INTERVAL`（硬编码为 200 毫秒）之内，就通过 `wb_update_bandwidth()` 更新带宽统计数据。

<!-- src: P0844-05 -->
无论使用 `generic_writepages()` 还是文件系统提供的回调，普通文件系统都会调用清单 10-25 所示的 `write_cache_pages()`，并传入一个对每个页执行写入的 `writepage_t` 类型回调，即 `writepage(struct page *page, struct writeback_control *wbc, void *data)`。

<!-- src: P0844-06 -->
在考察 `write_cache_pages()` 前，先看清单 10-24 中的 `struct writeback_control`（略去讨论范围之外的 cgroup 和交换空间 plug 逻辑）。

<!-- src: P0844-07; Listing 10-24 begins; exact source code -->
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

<!-- page: 845 -->

<!-- src: P0845-01; Listing 10-24 continued; exact source code -->
71          unsigned unpinned_fscache_wb:1; /* Cleared I_PINNING_FSCACHE_WB */
...
102  };
```

<!-- src: P0845-02 -->
清单 10-24：`include/linux/writeback.h`：`struct writeback_control`

<!-- src: P0845-03 -->
逐项考察这些字段：

<!-- src: P0845-04 -->
**`nr_to_write`** 要写出的页数；如果要写出全部脏页，则为 `LONG_MAX`。如果同步模式不是 `WB_SYNC_NONE`，即每次回写都要求同步，该字段会被忽略。

<!-- src: P0845-05 -->
**`pages_skipped`** 在回写过程中累积的、无法写出的页数。

<!-- src: P0845-06 -->
**`range_start`** 要写出范围的起点；若要写出 inode 中全部脏页，则为 `0`。

<!-- src: P0845-07 -->
**`range_end`** 范围的包含性终点；若要写出 inode 中全部脏页，则为 `LLONG_MAX`。

<!-- src: P0845-08 -->
**`sync_mode`** 表示内核是否应等待每次写入。该字段的类型为 `enum writeback_sync_modes`。设为 `WB_SYNC_NONE` 时不执行同步；设为 `WB_SYNC_ALL` 时，内核在每次回写后都会等待。

<!-- src: P0845-09 -->
**`for_kupdate`** 位标志，表示这是普通的定期后台冲刷，会回写存在时间超过 `vm.dirty_expire_centisecs` 的 inode。见第 10.11 节。

<!-- src: P0845-10 -->
**`for_background`** 位标志，表示脏页与可用内存的比率已超过 `vm.dirty_background_ratio`，或脏字节总量已超过 `v.dirty_background_bytes`，因此需要回写，直至这一情况消除。

<!-- src: P0845-11 -->
**`tagged_writepages`** 位字段，用于避免新脏页产生速度持续快于回写速度而造成的活锁。它使 `struct address_space->i_pages` 可扩展数组中所有带 `PAGECACHE_TAG_DIRTY` 标记的条目再带上 `PAGECACHE_TAG_TOWRITE` 标记；随后 `write_cache_pages()` 查找这些待写标记的页，而不是按脏标记查找。

<!-- src: P0845-12 -->
**`for_reclaim`** 位字段，表示回写由 `pageout()` 中的回收触发。更多细节见内存回收章节。

<!-- src: P0845-13 -->
**`range_cyclic`** 位字段，表示不按 `range_start` 和 `range_end` 指定的范围扫描，而是在整个 `struct address_space` 页范围内循环操作，并用其 `writeback_index` 字段保存下次回写页的偏移。

<!-- src: P0845-14a -->
**`for_sync`** 位字段，表示正在执行完整同步。作为后台回写过程的一部分，通过 `queue_io()` 排队 I/O 时，若设置该标志，就不考虑过期时间。此外，`__writeback_single_inode()` 不等待写出完成，因为调用它的

<!-- page: 846 -->

<!-- src: P0846-01b -->
函数会单独处理等待。该标志在 `sync_inodes_sb()` 中设置，表示用户调用了 `sync()` 系统调用。

<!-- src: P0846-02 -->
**`unpinned_fscache_wb`** 表示某个底层页簇被文件系统固定。本书不讨论这一字段。

<!-- src: P0846-03 -->
现在已经考察了 `struct writeback_control` 类型，接着可以在清单 10-25 中考察回写时 `write_cache_pages()` 如何使用它（略去讨论范围之外的跟踪逻辑）。

<!-- src: P0846-04; Listing 10-25 begins; exact source code -->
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

<!-- page: 847 -->

<!-- src: P0847-01; Listing 10-25 continued; exact source code -->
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
```

<!-- src: P0847-02 -->
清单 10-25：`mm/page-writeback.c`：`write_cache_pages()` 的初始化部分

<!-- src: P0847-03 -->
请注意，函数通过 `data` 参数接收一个 `void *` 字段，其中可以存放用户定义的数据；自定义调用此函数的文件系统可以借此将一个值传给 `writepage` 函数。在 `generic_writepages()` 中，该字段存放的是 `struct address_space` 映射对象。

<!-- src: P0847-04 -->
函数使用 `struct pagevec` 类型分批处理页。这是 `struct folio_batch` 类型的旧版形式（有关后者的更多细节见第 11.7 节）；两者的行为相同，区别只在于前者存储 `struct page` 对象，后者存储 `struct folio` 对象。我们通过 `pagevec_init()` 初始化它；它最多容纳 `PAGEVEC_SIZE` 个页（硬编码为 15）。

<!-- src: P0847-05 -->
随后，分别在 `index` 和 `end` 中设置要考察范围的起始和结束页索引（注意 `end` 是包含性边界）。

<!-- src: P0847-06 -->
如果采用循环模式，就使用 `struct address_space->writeback_index` 获取上次成功写入的页索引，再把无符号长整型变量 `end` 设为 `-1`；转换后它成为该类型可表示的最大值，表示应考察整个范围。

<!-- src: P0847-07a -->
在非循环模式下，我们使用 `struct writeback_control` 参数的 `range_start` 和 `range_end` 字段来确定要跨越哪些页索引，

<!-- page: 848 -->

<!-- src: P0848-01b -->
如果这意味着要扫描整个页缓存对象，就将 `range_whole` 设为真。

<!-- src: P0848-02 -->
最后，确定如何识别待回写的脏页：如果设置了 `struct writeback_control->tagged_writepages`，或者要执行完整同步（由于需要等待每次写出，这会比较慢），就立即通过 `tag_pages_for_writeback()` 更新所有当前为脏的页簇，设置可扩展数组标记 `PAGECACHE_TAG_TOWRITE`，并将 `tag` 设为后续查找应使用的标记。

<!-- src: P0848-03 -->
如上所述，这样做是为了避免某个进程将页标记为脏的速度快于回写速度而造成活锁。

<!-- src: P0848-04 -->
接下来在清单 10-26 中考察这个函数的核心循环。

<!-- src: P0848-05; Listing 10-26 begins; exact source code -->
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

<!-- page: 849 -->

<!-- src: P0849-01; Listing 10-26 continued; exact source code -->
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

<!-- page: 850 -->

<!-- src: P0850-01; Listing 10-26 continued; exact source code -->
2393                              wbc->sync_mode == WB_SYNC_NONE) {
2394                                  done = 1;
2395                                  break;
2396                            }
2397                    }
2398                  pagevec_release(&pvec);
2399                  cond_resched();
2400           }
```

<!-- src: P0850-02 -->
清单 10-26：`mm/page-writeback.c`：`write_cache_pages()` 的主循环

<!-- src: P0850-03 -->
循环首先通过 `pagevec_lookup_range_tag()` 查找指定范围内的页缓存条目。该函数包装了对 `find_get_pages_range_tag()` 的调用；后者通过 `find_get_entry()` 获取具有指定标记的页，如第 9.5.1 节和清单 9-41 所示，并将 `index` 设为下一次搜索应开始的下界。

<!-- src: P0850-04 -->
如果没有找到任何页，就退出循环；否则逐个遍历取回的页，并依次加锁。在加锁前，页可能已经从我们眼前被截断（而我们正在检查的 `struct page` 可能已用于其他用途），因此照例检查 `struct page->mapping` 是否等于预期的页缓存映射。若不等，就解锁该页，继续处理下一个。

<!-- src: P0850-05 -->
请注意，由于 `index` 字段已经更新，我们用 `done_index` 字段跟踪最后完成处理的页索引。

<!-- src: P0850-06 -->
我们即将把页簇标记为干净，以便回写。因此，如果它现在已标记为干净，就说明别人已经执行了写入，可以直接跳过该页。

<!-- src: P0850-07 -->
同样，如果页簇带有回写标志——块 I/O 逻辑在提交 `writepage` 后会设置这一标志——就意味着正在发生并行回写。

<!-- src: P0850-08 -->
不过，页簇可能在回写进行到一半时再次变脏，因此必须正确处理这一情形。

<!-- src: P0850-09 -->
如果这是同步操作，就通过 `wait_on_page_writeback()` 等待并行回写完成（有关页簇等待的更多细节，见第 9.11 节），因为我们必须确保该操作已成功完成。否则，直接转到下一页，并依赖新近变脏的页在到期后被写回。

<!-- src: P0850-10 -->
在检查确认页已不再带有回写标志后，便进入最关键的操作之一。为了维持第 10.1 节所述的脏数据跟踪，在清除页簇脏标志之前，一旦开始回写，就必须把所有正在写出且已映射的页的页映射设为只读。

<!-- src: P0850-11 -->
这样，如果这段时间发生文件写入或文件后备页的缺页异常，就会再次将页簇标记为脏，使它在稍后正确进入回写。这通过 `clear_page_dirty_for_io()` 实现；它包装了 `folio_clear_dirty_for_io()`，我们稍后将在清单 10-30 中详细考察。

<!-- src: P0850-12a -->
**注意** 发生缺页异常时，多数现代文件系统和块设备不会等待正在回写的页簇完成。它们依赖这样一个事实：任何进一步写入页簇的操作都会使它再次被标记为脏，因而在稍后再次被写回。这确实意味着，

<!-- page: 851 -->

<!-- src: P0851-01b -->
不幸的竞争可能造成撕裂写入，即可观察到的数据损坏。第 10.12 节和清单 10-7 已在缺页异常的语境下讨论过这一点，但它同样适用于 `write()` 操作。

<!-- src: P0851-02 -->
请注意，缺页异常路径会在 `filemap_page_mkwrite()` 中调用 `folio_wait_stable()`（见清单 10-7），检查文件系统或块设备是否要求等待回写；`write()` 路径则通过 `grab_cache_page_write_begin()` 进行同一检查（见清单 10-5）。

<!-- src: P0851-03 -->
这使 `folio_clear_dirty_for_io()` 对待写页簇执行正确的“清理”变得至关重要。页簇锁保护着这项操作，因此在操作完成之前，缺页异常和 `write()` 操作都不能干扰它。

<!-- src: P0851-04 -->
如果无法将页簇标记为适于 I/O 的干净状态（例如页簇已经被标记为脏），就直接处理下一个页簇。

<!-- src: P0851-05 -->
否则，调用传入的 `writepage` 函数执行底层页回写。具体实现当然因文件系统而异，并在块级别运行。一个常用函数是 `__mpage_writepage()`，但它不在本书讨论范围内。我们将 `struct writeback_control` 状态传给此函数，以便它按指定的同步要求处理。

<!-- src: P0851-06 -->
特别要注意，传给 `writepage()` 的页当时处于锁定状态，但操作完成后会解锁；唯一的例外是返回值为 `AOP_WRITEPAGE_ACTIVATE` 的特定情况。它表示页回写已完成，而且实际上不是错误，而是表明页仍被锁定，必须由我们解锁。

<!-- src: P0851-07 -->
无论 `writepage()` 回调如何实现，回写开始时最终都会调用 `folio_start_writeback()`（它又包装 `__folio_start_writeback()`），在尚未设置时设置页簇回写标志，并为页缓存对象的可扩展数组中相应条目加上标记。详见清单 10-28。

<!-- src: P0851-08 -->
同样，I/O 操作完成时会调用 `folio_end_writeback()`，它又调用 `__folio_end_writeback()`（见清单 10-29），清除页簇上的回写标志及其在可扩展数组中的标记。

<!-- src: P0851-09 -->
接下来是一段相当微妙的错误处理。正如注释所说，除必须同步写入（即“完整性回写”）的情况外，我们可以直接终止回写并返回错误。

<!-- src: P0851-10 -->
但如果是同步写入，就只记录第一个错误，并继续处理。

<!-- src: P0851-11 -->
最后，如果已经达到或超过指定的 `struct writeback_control->nr_to_write` 限额，并且不要求同步，就可以结束并终止操作。

<!-- src: P0851-12 -->
循环完成后，我们会处理一些循环范围的边界情况，如清单 10-27 所示。

<!-- src: P0851-13; Listing 10-27 begins; exact source code -->
```text
2402           /*
2403           * If we hit the last page and there is more work to be done: wrap

<!-- page: 852 -->

<!-- src: P0852-01; Listing 10-27 continued; exact source code -->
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
```

<!-- src: P0852-02 -->
清单 10-27：`mm/page-writeback.c`：`write_cache_pages()` 的循环边界情况

<!-- src: P0852-03 -->
如果采用循环范围，而且未能处理所有脏页（例如 `struct writeback_control->nr_pages` 设为扫描整个文件且没有发生错误），就将 `struct address_space->writeback_index` 中记录的下一轮起始索引重置为页缓存条目的开头。

<!-- src: P0852-04 -->
如果采用循环范围，且指定了 `struct writeback_control->nr_pages`，并且已处理完该数量的页，就把 `struct address_space->writeback_index` 设为下次应继续回写的索引。

<!-- src: P0852-05 -->
最后还有一个边界情况：回写虽非循环模式，但要求写回页缓存条目的整个范围，而仍有页待写（或指定写出页数无限）。此时也设置该偏移，使下一次循环回写从上次停止的位置继续。

<!-- src: P0852-06 -->
这样可以避免页缓存条目开头的页簇反复变脏、反复回写，而后面的页簇始终得不到回写。

<!-- src: P0852-07 -->
我们在清单 10-28 中考察 `__folio_start_writeback()`，略去统计数据更新、讨论范围之外的 cgroup 逻辑，以及会分散对函数核心关注的细节。

<!-- src: P0852-08; Listing 10-28 begins; exact source code -->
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

<!-- page: 853 -->

<!-- src: P0853-01; Listing 10-28 continued; exact source code -->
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
```

<!-- src: P0853-02 -->
清单 10-28：`mm/page-writeback.c`：`__folio_start_writeback()`

<!-- src: P0853-03 -->
如果尚未设置，函数就设置页簇的回写标志，并在相关可扩展数组条目中设置 `PAGECACHE_TAG_WRITEBACK`；同时清除已有的标志，表示 I/O 已提交。

<!-- src: P0853-04 -->
除 ext4 文件系统特有的边界情况外，`keep_write` 标志都为假，因此任何已有的 `PAGECACHE_TAG_TOWRITE` 标记也会被清除（有关其用途，见清单 10-25 附近对 `write_cache_pages()` 的讨论）。

<!-- src: P0853-05 -->
如果这是该映射中第一个正在回写的页簇，函数还会调用 `sb_mark_inode_writeback()`，将 inode 放入超级块的回写链表 `struct super_block->i_wb_list`。回写完成后会撤销这一操作。

<!-- src: P0853-06 -->
回写完成时会调用 `folio_end_writeback()`（很可能经由 `page_endio()`；见页缓存章节的清单 9-58）。它先执行一些与回收有关、但不在本章讨论范围内的逻辑，再调用清单 10-29 所示的 `__folio_end_writeback()`；之后通过第 9.11 节清单 9-145 所示的 `folio_wake()` 唤醒等待回写完成的线程。这里同样略去无关细节，聚焦该函数的核心操作。

<!-- src: P0853-07; Listing 10-29 begins; exact source code -->
```text
2910 bool __folio_end_writeback(struct folio *folio)
2911 {
2912          long nr = folio_nr_pages(folio);
2913          struct address_space *mapping = folio_mapping(folio);
2914          bool ret;
...
2918                  struct inode *inode = mapping->host;
2919                  struct backing_dev_info *bdi = inode_to_bdi(inode);

<!-- page: 854 -->

<!-- src: P0854-01; Listing 10-29 continued; exact source code -->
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
```

<!-- src: P0854-02 -->
清单 10-29：`mm/page-writeback.c`：`__folio_end_writeback()`

<!-- src: P0854-03 -->
它大致是 `__folio_start_writeback()` 的逆操作：清除页簇的回写标志，并移除可扩展数组标记。还要注意两点：如果这是最后一个清除回写标记的页簇，就会额外执行两项工作——通过 `wb_inode_writeback_end()` 安排工作线程更新 `struct bdi_writeback` 对象中的带宽估计（有关这些值的用法，详见第 10.14 节）；通过 `sb_clear_inode_writeback()` 从超级块回写链表 `struct super_block->i_wb_list` 中移除所属 inode。

<!-- src: P0854-04 -->
最后在清单 10-30 中考察关键的 `folio_clear_dirty_for_io()`，略去统计数据更新和调试检查等次要逻辑。

<!-- src: P0854-05; Listing 10-30 begins; exact source code -->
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

<!-- page: 855 -->

<!-- src: P0855-01; Listing 10-30 continued; exact source code -->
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

<!-- page: 856 -->

<!-- src: P0856-01; Listing 10-30 continued; exact source code -->
...
2879                          ret = true;
2880                    }
...
2882                  return ret;
2883           }
2884          return folio_test_clear_dirty(folio);
2885 }
```

<!-- src: P0856-02 -->
清单 10-30：`mm/page-writeback.c`：`folio_clear_dirty_for_io()`

<!-- src: P0856-03 -->
首先通过 `mapping_can_writeback()` 检查 `struct address_space` 页缓存对象是否能够回写；该函数依据底层 BDI 作出判断。

<!-- src: P0856-04 -->
如果不能回写，操作就很简单：用 `folio_test_clear_dirty()` 检查页簇是否被标记为脏；若是，直接清除标志，并返回说明已清除。

<!-- src: P0856-05 -->
从那段颇为生动的注释可以看出，能够回写的情况复杂得多。

<!-- src: P0856-06 -->
本函数最关键的工作是使用反向映射，通过 `folio_mkclean()` 将指向页簇的所有页映射设为只读；该函数返回被设为只读的页表映射数量。有关如何实现这一点，见第 7 章反向映射。

<!-- src: P0856-07 -->
此后，对该页簇的内存映射进行任何写入，都会触发缺页异常，使页簇重新变脏。`folio_clear_dirty_for_io()` 执行期间不会发生这种情况，因为此时持有页簇锁，而缺页异常也会获取这把锁，所以两者通过它串行化（有关缺页异常时的脏数据跟踪，见第 10.12 节）。

<!-- src: P0856-08 -->
经由 `write()` 的写入是安全的，因为这类操作总会正确地将写到的页簇标记为脏（有关 `write()` 操作中的脏数据跟踪，见第 10.12 节）。

<!-- src: P0856-09 -->
这保证了此后任何对页簇的写入都会被正确计入页簇的脏状态，并最终触发后续回写。这对回写正常运行至关重要，因为它消除了回写竞争使写入被“漏掉”的可能性。

<!-- src: P0856-10 -->
不过，正如注释所表明的，确保所有状态正确串行化、统计数据正确更新还有一些细节。在 `folio_mkclean()` 至少将一个页表映射清理干净后，会调用 `folio_mark_dirty()`（见第 10.12 节和清单 10-8）。

<!-- src: P0856-11 -->
这使多个线程并发清除页簇脏标志时可能发生的竞争得以串行化，同时确保页簇处于正确的脏状态，以供回写处理。

<!-- src: P0856-12 -->
完成之后，如果此时其他线程尚未清除页簇的脏标志，就可以直接调用 `folio_test_clear_dirty()` 清除该标志并开始回写。

<!-- page: 857 -->

<!-- src: P0857-01 -->
正如注释所述，缺页异常路径持有页簇锁，因而可防止安装脏页表项与将页簇翻转为脏状态之间发生竞争。

<!-- src: P0857-02 -->
## 10.11 文件系统与后台回写

<!-- src: P0857-03 -->
文件系统中的页簇变脏时，必须跟踪哪些页簇和 inode 为脏，以便稍后将其回写。如第 10.12 节所述，这通过 `struct bdi_writeback` 和 `struct address_space->i_pages` 可扩展数组存放脏页簇来实现。

<!-- src: P0857-04 -->
内核中的大多数回写都按这种方式执行，既包括定期后台回写，也包括第 10.6 节所述通过 `sync()` 和 `syncfs()` 系统调用进行的文件系统同步。

<!-- src: P0857-05 -->
这一规则的例外是通过例如 `fsync()` 执行文件同步：它会直接调用单文件回写。第 10.13 节将考察这种路径。

<!-- src: P0857-06 -->
图 10-6 展示文件系统回写过程如何发生。

<!-- src: P0857-07; original diagram and labels preserved in PDF snapshot -->
![图 10-6 原书页图：文件系统回写](../images/page-0857-vector-snapshot.png)

<!-- src: P0857-08 -->
图 10-6：文件系统回写

<!-- src: P0857-09 -->
文件系统级回写通过工作队列完成。工作队列是一种内核 API，它抽象出在内核线程中执行一系列任务的能力。

<!-- src: P0857-10 -->
所有 `struct bdi_writeback` 对象共享同一个 `struct workqueue_struct` 工作队列对象 `bdi_wq`。

<!-- src: P0857-11 -->
**注意** 工作队列是内核使用其管理的线程池，在进程上下文中异步执行工作的通用方式。

<!-- page: 858 -->

<!-- src: P0858-01 -->
`bdi_wq` 工作队列在 `default_bdi_init()` 中初始化，如清单 10-31 所示。

<!-- src: P0858-02; Listing 10-31 exact source code -->
```text
234  static int __init default_bdi_init(void)
235  {
236          bdi_wq = alloc_workqueue("writeback", WQ_MEM_RECLAIM | WQ_UNBOUND |
237                                   WQ_SYSFS, 0);
238          if (!bdi_wq)
239                  return -ENOMEM;
240          return 0;
241  }
```

<!-- src: P0858-03 -->
清单 10-31：`mm/backing-dev.c`：`default_bdi_init()`

<!-- src: P0858-04 -->
该函数通过 `alloc_workqueue()` 分配工作队列。值得注意的是，它设置了 `WQ_UNBOUND`，表示工作可调度到任意 CPU 核；还设置了 `WQ_MEM_RECLAIM`，表示该工作队列可能在内存回收期间使用，因而可能在内存极少的条件下运行。

<!-- src: P0858-05 -->
在任何页簇变脏之前，这个队列是空的。不过，当 `__mark_inode_dirty()` 将某个页簇标记为脏时（见第 10.1 节的清单 10-2），会检查关联的 `struct bdi_writeback` 是否已有脏页簇。若没有，就通过 `wb_wakeup_delayed()` 将 `struct bdi_writeback->dwork` 中的 `struct delayed_work` 任务排入 `bdi_wq`，如清单 10-32 所示。

<!-- src: P0858-06 -->
我们通过 `wb_io_lists_populated()` 跟踪 `struct bdi_writeback` 是否关联脏页簇。它调用 `wb_has_dirty_io()` 检查这一条件；后者检查 `struct bdi_writeback->status` 字段是否设置了 `WB_has_dirty_io` 位。如果此前没有该位，就会立即设置；等到不再有脏页簇时，`wb_io_lists_depopulated()` 会清除它。

<!-- src: P0858-07 -->
因此，如果块设备没有脏页簇，实际上就不会执行任何回写工作。换言之，只有存在工作时才会“唤醒”工作队列任务。

<!-- src: P0858-08; Listing 10-32 begins; exact source code -->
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

<!-- page: 859 -->

<!-- src: P0859-01; Listing 10-32 continued; exact source code -->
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
```

<!-- src: P0859-02 -->
清单 10-32：`mm/backing-dev.c`：`wb_wakeup_delayed()`

<!-- src: P0859-03 -->
该函数通过 `WB_registered` 标志检查对象是否已正确初始化和注册，然后使用工作队列工具函数 `queue_delayed_work()` 将工作排入队列。

<!-- src: P0859-04 -->
时间间隔依据可调参数 `vm.dirty_writeback_centisecs`；内核通过全局变量 `dirty_writeback_interval` 得知它的值。

<!-- src: P0859-05 -->
每个 `struct bdi_writeback` 对象在 `wb_init()` 中初始化时，其 `dwork` 字段都设为调用 `wb_workfn()`；后者是执行文件系统回写的核心函数。

<!-- src: P0859-06 -->
我们将在清单 10-44 中考察该函数。不过，先进一步了解内核如何与这些工作队列任务交互。此处需要注意的是，排入队列的每个延迟任务一旦完成——在这里就是执行 `wb_workfn()`——便会从队列中彻底移除，因此必须重新调度；这个函数会这样做。

<!-- src: P0859-07 -->
定期后台回写只是需要回写的一种情形。另一种例子是文件同步，此时必须立即执行回写。

<!-- src: P0859-08 -->
同步操作唤醒冲刷线程时，或者回写后仍有定期回写之外的工作待执行时，最终会通过 `wb_wakeup()` 完成；我们在清单 10-33 中考察它。

<!-- src: P0859-09; Listing 10-33 exact source code -->
```text
135  static void wb_wakeup(struct bdi_writeback *wb)
136  {
137          spin_lock_irq(&wb->work_lock);
138          if (test_bit(WB_registered, &wb->state))
139                  mod_delayed_work(bdi_wq, &wb->dwork, 0);
140          spin_unlock_irq(&wb->work_lock);
141  }
```

<!-- src: P0859-10 -->
清单 10-33：`fs/fs-writeback.c`：`wb_wakeup()`

<!-- src: P0859-11 -->
它通过 `mod_delayed_work()` 将延迟设为零，实际上让任务立即执行，也就是立即调用指定 `struct bdi_writeback` 的 `wb_workfn()`。

<!-- page: 860 -->

<!-- src: P0860-01 -->
需要显式同步文件系统超级块时，会把 `struct wb_writeback_work` 对象（见清单 10-38）加入 `struct bdi_writeback->work_list`，然后通过 `wb_queue_work()` 立即唤醒 `struct bdi_writeback` 的回写工作队列线程；清单 10-34 展示该函数（略去讨论范围之外的跟踪逻辑）。

<!-- src: P0860-02; Listing 10-34 exact source code -->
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
```

<!-- src: P0860-03 -->
清单 10-34：`fs/fs-writeback.c`：`wb_queue_work()`

<!-- src: P0860-04 -->
函数首先检查 `struct wb_writeback_work->done` 中存放的 `struct wb_completion` 字段是否已设置；如果是，就递增其原子计数。调用者用这个字段跟踪指定的工作任务何时完成。

<!-- src: P0860-05 -->
如果 `struct bdi_writeback` 已注册，也就是尚未被移除且不处于移除过程中，就直接把工作任务加入 `struct bdi_writeback->work_list`，并像 `wb_wakeup()` 一样，利用 `mod_delayed_work()` 立即唤醒相关的回写工作队列任务。

<!-- src: P0860-06 -->
如果 `struct bdi_writeback` 未注册，就调用 `finish_writeback_work()` 执行清理工作。

<!-- src: P0860-07 -->
请注意，BDI 设备或相关 cgroup 结构注销时，内核会调用 `wb_shutdown()`，它也会使回写立即执行；但限于篇幅，我们不讨论这一点。

<!-- src: P0860-08 -->
在深入研究文件系统和后台回写的实现前，图 10-7 展示 `wb_wakeup()`、`wb_wakeup_delayed()` 和 `wb_queue_work()` 如何被调用（略去讨论范围之外的脏时间、cgroup 和笔记本电脑模式处理）。

<!-- page: 861 -->

<!-- src: P0861-01; original diagram and labels preserved in PDF snapshot -->
![图 10-7 原书页图：文件系统回写唤醒路径](../images/page-0861-vector-snapshot.png)

<!-- src: P0861-02 -->
图 10-7：文件系统回写的唤醒

<!-- src: P0861-03 -->
该图展示了唤醒 `struct bdi_writeback` 回写工作队列线程以执行实际回写的所有方式；换言之，也就是执行文件系统级回写的所有方式。

<!-- src: P0861-04 -->
第 10.6 节已经考察了执行文件系统同步的各种方式。这里可以看到，文件系统级同步系统调用 `sync()` 和 `syncfs()` 最终通过 `wakeup_flusher_threads()` 唤醒文件系统；下文清单 10-35 将考察该函数。同步开始时，`writeback_inodes_sb()` 异步请求回写 inode，而 `sync_inodes_sb()` 同步执行；下文清单 10-40 和 10-39 将分别考察这两个函数。

<!-- src: P0861-05 -->
回收过程也会在 `shrink_inactive_list()` 中唤醒冲刷线程；专门讨论内存回收的章节将详细考察这一点。修改 `vm.dirty_writeback_centisecs` 时，也会通过 `dirty_writeback_centisecs_handler()` 立即唤醒冲刷线程。

<!-- src: P0861-06a -->
页簇被标记为脏时，如果超过 `vm.dirty_background_ratio` 或 `vm.dirty_background_bytes` 限制，就会触发后台回写；如果超过 `vm.dirty_ratio` 或 `vm.dirty_bytes` 限制，执行标脏操作的进程则会等待回写完成。这些都由

<!-- page: 862 -->

<!-- src: P0862-01b -->
`balance_dirty_pages()` 完成；我们将在第 10.14 节详细讨论。它通过 `wb_start_background_writeback()` 启动后台回写，而后者只是 `wb_wakeup()` 的包装。

<!-- src: P0862-02 -->
此前在第 10.1 节和清单 10-2 中，我们还考察了与 `struct bdi_writeback` 关联的第一个脏 inode 如何触发标准后台冲刷过程（以 `vm.dirty_writeback_centisecs` 为间隔调用）；这里也可以看到它调用 `wb_wakeup_delayed()`。

<!-- src: P0862-03 -->
请注意，工作队列唤醒后实际执行的工作函数 `wb_workfn()`，必须通过 `wb_wakeup_delayed()` 重新安排自身；不过，如果有立即需要执行的工作，它也会通过 `wb_wakeup()` 立即再次调用自身。下文清单 10-44 将详细考察这个函数。

<!-- src: P0862-04 -->
我们在清单 10-35 中考察唤醒每个 `struct bdi_writeback` 的冲刷线程的函数 `wakeup_flusher_threads()`。

<!-- src: P0862-05; Listing 10-35 exact source code -->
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
```

<!-- src: P0862-06 -->
清单 10-35：`fs/fs-writeback.c`：`wakeup_flusher_threads()`

<!-- src: P0862-07 -->
这里不讨论 `blk_flush_plug()`：它属于块层的一种扩展性优化，不在本书范围之内；RCU 专用的优化加锁逻辑同样不在范围内。

<!-- src: P0862-08 -->
关键点在于，函数遍历全局变量 `bdi_list` 中的每个块设备，并对每个设备调用 `__wakeup_flusher_threads_bdi()`；后者见清单 10-36。

<!-- src: P0862-09; Listing 10-36 begins; exact source code -->
```text
2246 static void __wakeup_flusher_threads_bdi(struct backing_dev_info *bdi,
2247                                           enum wb_reason reason)
2248 {
2249          struct bdi_writeback *wb;
2250
2251          if (!bdi_has_dirty_io(bdi))
2252                  return;

<!-- page: 863 -->

<!-- src: P0863-01; Listing 10-36 continued; exact source code -->
2253
2254          list_for_each_entry_rcu(wb, &bdi->wb_list, bdi_node)
2255                  wb_start_writeback(wb, reason);
2256 }
```

<!-- src: P0863-02 -->
清单 10-36：`fs/fs-writeback.c`：`__wakeup_flusher_threads_bdi()`

<!-- src: P0863-03 -->
函数先调用 `bdi_has_dirty_io()`，判断关联的 `struct bdi_writeback` 对象中是否有待处理的脏 I/O；若没有，唤醒线程毫无意义。随后遍历 BDI 的每个 `struct bdi_writeback` 对象，它们存放在 `struct backing_dev_info->wb_list` 链表中，并逐个调用 `wb_start_writeback()`；我们在清单 10-37 中考察后者。

<!-- src: P0863-04; Listing 10-37 exact source code -->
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
```

<!-- src: P0863-05 -->
清单 10-37：`fs/fs-writeback.c`：`wb_start_writeback()`

<!-- src: P0863-06 -->
如果 `struct bdi_writeback` 对象没有关联脏 I/O（即 `b_dirty`、`b_io` 或 `b_more_io` 链表上没有条目），就没有工作可做，函数会终止。这里通过 `wb_has_dirty_io()` 检查 `WB_has_dirty_io` 标志；向链表添加或从中移除条目时，分别调用 `wb_io_lists_populated()` 有条件地设置该标志，调用 `wb_io_lists_depopulated()` 有条件地清除它。

<!-- src: P0863-07 -->
正如注释所述，为提高效率，我们针对回写所有脏页的情形维护一个专门的 `WB_start_all` 标志，以免重复调用；原文称这里会设置并清除该标志。

<!-- src: P0863-08a -->
最后调用清单 10-33 所述的 `wb_wakeup()`。为了告诉回写机制：除定期回写存在时间超过 `vm.dirty_expire_centisecs` 的页簇外，还有其他工作要执行，

<!-- page: 864 -->

<!-- src: P0864-01b -->
我们维护 `struct bdi_writeback->work_list`，其中保存 `struct wb_writeback_work` 对象链表。该类型基本上是 `struct writeback_control` 的一个子集。我们在清单 10-38 中考察它。

<!-- src: P0864-02; Listing 10-38 exact source code -->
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
```

<!-- src: P0864-03 -->
清单 10-38：`fs/fs-writeback.c`：`struct wb_writeback_work`

<!-- src: P0864-04 -->
它是 `struct writeback_control` 的一个子集（见清单 10-24），但也包含一些额外字段：

<!-- src: P0864-05 -->
**`nr_pages`** 表示要写出的页数，类似于 `struct writeback_control->nr_to_write`，但单独记账。

<!-- src: P0864-06 -->
**`sb`** 正在进行回写的 `struct super_block`；如果为 `NULL`，则表示所有超级块。

<!-- src: P0864-07 -->
**`list`** `struct list_head` 节点，用于将 `struct wb_writeback_work` 对象加入 `struct bdi_writeback->work_list`。

<!-- src: P0864-08 -->
**`done`** `struct wb_completion` 对象，用来通知等待者工作已经完成。

<!-- src: P0864-09 -->
**`auto_free`** 标志，表示回写完成后是否由 `finish_writeback_work()` 自动释放工作对象。之所以需要它，是因为 `bdi_split_work_to_wbs()` 可能使用 slab 分配器分配 `struct wb_writeback_work` 对象，事后必须释放。其他调用使用栈上分配的对象，无需如此，因此不会设置该标志。

<!-- src: P0864-10 -->
重要的是，虽然第 10.10 节所述的底层实际回写以 `struct writeback_control` 对象表达，但文件系统回写——无论是同步函数触发的特定回写，还是定期后台回写——都使用 `struct wb_writeback_work` 对象。

<!-- page: 865 -->

<!-- src: P0865-01 -->
下面考察 `struct bdi_writeback->work_list` 如何得到填充。`sync()` 和 `syncfs()` 系统调用需要通过它指定哪些内容应立即回写，而不是等待定期回写。这个过程分为两个阶段：由 `sync_inodes_sb()` 执行的同步回写，以及由 `writeback_inodes_sb()` 执行的异步回写。

<!-- src: P0865-02 -->
先在清单 10-39 中考察 `sync_inodes_sb()`。

<!-- src: P0865-03; Listing 10-39 exact source code -->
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
```

<!-- src: P0865-04 -->
清单 10-39：`fs/fs-writeback.c`：`sync_inodes_sb()`

<!-- page: 866 -->

<!-- src: P0866-01 -->
这里建立一个 `struct wb_writeback_work` 对象，覆盖描述正在同步的文件系统的 `struct super_block` 对象中的所有脏页簇（通过将 `nr_pages` 设为 `LONG_MAX` 表示）。同时标记该对象，表明应执行同步。

<!-- src: P0866-02 -->
通过 `DEFINE_WB_COMPLETION()` 宏建立 `struct wb_completion` 对象，用它等待操作完成；实际等待由 `wb_wait_for_completion()` 执行。为简洁起见，这里的细节从略。

<!-- src: P0866-03 -->
如果没有指定块设备，就不采取任何行动；如果该操作与超级块卸载之间出现意外竞争，则发出内核警告。

<!-- src: P0866-04 -->
获取适当的锁后，实际排队工作交给 `bdi_split_work_to_wbs()`；稍后清单 10-43 将考察该函数。最后调用 `wait_sb_inodes()`，以同步并发的同步操作。为简洁起见，这里也不详细考察。

<!-- src: P0866-05 -->
清单 10-40 展示由 `writeback_inodes_sb()` 执行的异步版本。

<!-- src: P0866-06; Listing 10-40 exact source code -->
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
```

<!-- src: P0866-07 -->
清单 10-40：`fs/fs-writeback.c`：`writeback_inodes_sb()`

<!-- src: P0866-08 -->
该函数通过 `get_nr_dirty_inodes()` 取得脏页数量的上界，并用它在 `writeback_inodes_sb_nr()` 中指定要写出的页数，再将操作交给后者，如清单 10-41 所示。

<!-- src: P0866-09; Listing 10-41 begins; exact source code -->
```text
2610 /**
2611   * writeback_inodes_sb_nr -     writeback dirty inodes from given super_block
2612   * @sb: the superblock
2613   * @nr: the number of pages to write
2614   * @reason: reason why some writeback work initiated
2615   *
2616   * Start writeback on some inodes on this super_block. No guarantees are made
2617   * on how many (if any) will be written, and this function does not wait

<!-- page: 867 -->

<!-- src: P0867-01; Listing 10-41 continued; exact source code -->
2618   * for IO completion of submitted IO.
2619   */
2620 void writeback_inodes_sb_nr(struct super_block *sb,
2621                              unsigned long nr,
2622                              enum wb_reason reason)
2623 {
2624          __writeback_inodes_sb_nr(sb, nr, reason, false);
2625 }
```

<!-- src: P0867-02 -->
清单 10-41：`fs/fs-writeback.c`：`writeback_inodes_sb_nr()`

<!-- src: P0867-03 -->
它在清单 10-42 所示的 `__writeback_inodes_sb_nr()` 中执行无需同步的回写。

<!-- src: P0867-04; Listing 10-42 exact source code -->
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
```

<!-- src: P0867-05 -->
清单 10-42：`fs/fs-writeback.c`：`__writeback_inodes_sb_nr()`

<!-- src: P0867-06 -->
它类似于 `sync_inodes_sb()`（见清单 10-39），区别在于没有指定同步，而且也没有执行同步调用中那套谨慎的加锁操作。

<!-- src: P0867-07 -->
两种情况下，主要工作都由 `bdi_split_work_to_wbs()` 完成，我们在清单 10-43 中考察它。

<!-- src: P0867-08; Listing 10-43 begins; exact source code -->
```text
925  /**
926   * bdi_split_work_to_wbs - split a wb_writeback_work to all wb's of a bdi
927   * @bdi: target backing_dev_info
928   * @base_work: wb_writeback_work to issue
929   * @skip_if_busy: skip wb's which already have writeback in progress
930   *

<!-- page: 868 -->

<!-- src: P0868-01; Listing 10-43 continued; exact source code -->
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

<!-- page: 869 -->

<!-- src: P0869-01; Listing 10-43 continued; exact source code -->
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
```

<!-- src: P0869-02 -->
清单 10-43：`fs/fs-writeback.c`：`bdi_split_work_to_wbs()`

<!-- src: P0869-03 -->
只有使用 cgroup 回写，即一个 BDI 可以关联多个 `struct bdi_writeback` 对象时，该函数才有意义。因此，这个主题在某种程度上超出本书范围；但它是一个关键函数，仍有必要作简要考察。

<!-- src: P0869-04 -->
它最终调用上文清单 10-34 所述的 `wb_queue_work()`，并使用 `wb_split_bdi_pages()` 按回写带宽公平地将工作分配给各个 `struct bdi_writeback` 对象。

<!-- src: P0869-05 -->
值得注意的是，该函数首先尝试异步执行：用 `GFP_ATOMIC` 分配 `struct wb_writeback_work` 对象（因为此时的上下文不能获取 `GFP_KERNEL` 分配可能需要的那些锁；有关 GFP 标志的更多细节，见第 2.6 节）。如果分配失败，就改用栈上分配的 `struct wb_writeback_work` 对象，同步执行工作。

<!-- page: 870 -->

<!-- src: P0870-01 -->
## 10.12 冲刷线程的运行

<!-- src: P0870-02 -->
我们已经详细考察了冲刷线程最终如何被调用，现在该看看它实际上做什么。冲刷线程调用的函数是 `wb_workfn()`，如清单 10-44 所示（略去跟踪钩子）。

<!-- src: P0870-03; Listing 10-44 exact source code -->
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
```

<!-- src: P0870-04 -->
清单 10-44：`fs/fs-writeback.c`：`wb_workfn()`

<!-- page: 871 -->

<!-- src: P0871-01 -->
如第 10.11 节开头所述，冲刷线程实现为一个等待队列线程。它在建立时设置了 `WQ_MEM_RECLAIM` 标志（见清单 10-31 所示的 `default_bdi_init()`）。具体细节不在本书范围内，但总体而言，这表示总有一个“救援”线程存在，以确保即使在极端内存压力下，这个函数仍能执行。

<!-- src: P0871-02 -->
检查运行中的进程，会看到一个 `[writeback]` 内核线程。它运行的就是救援线程，可以通过 procfs 观察，如清单 10-45 所示。

<!-- src: P0871-03; Listing 10-45 exact command and output -->
```text
$ sudo cat /proc/$(pidof -sw "writeback")/stack
[<0>] rescuer_thread+0x2b0/0x3b0
[<0>] kthread+0xe5/0x120
[<0>] ret_from_fork+0x31/0x50
[<0>] ret_from_fork_asm+0x1b/0x30
```

<!-- src: P0871-04 -->
清单 10-45：通过 procfs 得到的回写救援线程调用栈

<!-- src: P0871-05 -->
只有在极端内存压力下才会使用这个线程；通常执行回写的是 `kworker` 线程，它们由内核等待队列实现调用，供 `bdi_wq` 使用。它们的名字相当通用，例如 `kworker/u32:0-writeback`。这个名字表示线程以不绑定 CPU 的方式调用（可以在任何核上运行），属于编号 32 的线程池，恰好被分配到 CPU 0 处理回写事件。

<!-- src: P0871-06 -->
这些内核线程只保证在实际执行操作时存在，天生是短暂的。不过，为了在它们运行较久时便于识别，`wb_workfn()` 使用 `set_worker_desc()` 为正在运行的线程添加额外描述。

<!-- src: P0871-07 -->
以 `kworker/u32:0-events_unbound` 为例，假设正在回写的 BDI 的主设备号和次设备号分别为 259 和 0，这个线程就会被重命名为 `kworker/u32:0-flush-259:0`。

<!-- src: P0871-08 -->
由于存在这种救援线程机制，如清单 10-44 所示，`wb_workfn()` 会通过 `current_is_workqueue_rescuer()` 特别处理这种情况。

<!-- src: P0871-09 -->
如果当前线程不是救援线程，或者本次操作所属的 `struct bdi_writeback` 已注销，因而需要在通常路径上清理（即清空工作链表），就会通过核心路径 `wb_do_writeback()` 执行回写；下文清单 10-50 将考察它。

<!-- src: P0871-10 -->
我们至少调用一次 `wb_do_writeback()`；如果 `struct bdi_writeback->work_list` 中还有工作，表示仍有立即同步工作待做，就重复调用。

<!-- src: P0871-11 -->
如果正在使用救援线程，则走特殊路径，防止长时间占用这一极其有限的资源。此时调用 `writeback_inodes_wb()` 在后台回写 1,024 页；清单 10-49 将考察该函数。

<!-- src: P0871-12 -->
最后，函数必须重新安排自身，因为分配给 `bdi_wq` 的延迟工作项执行后——即调用此函数后——也会从工作队列中彻底移除。

<!-- page: 872 -->

<!-- src: P0872-01 -->
如果尽管已经循环回写，`struct bdi_writeback->work_list` 仍非空，就通过 `wb_wakeup()` 立即再次调用此函数；否则，只有尚有待处理的 I/O 或脏页簇时，才通过 `wb_wakeup_delayed()` 安排在 `vm.dirty_writeback_centisecs` 后再次调用。如果所有 inode 都已提交回写，而随后又出现新的标脏操作，可以依靠 `__mark_inode_dirty()` 再次唤醒冲刷线程。

<!-- src: P0872-02 -->
图 10-8 展示 `wb_workfn()` 调用的代码路径。

<!-- src: P0872-03; original diagram and labels preserved in PDF snapshot -->
![图 10-8 原书页图：wb_workfn() 的代码路径](../images/page-0872-vector-snapshot.png)

<!-- src: P0872-04 -->
图 10-8：`wb_workfn()` 的代码路径

<!-- src: P0872-05 -->
**注意** `writeback_inodes_wb()` 和 `wb_writeback()` 都会在调用 `writeback_sb_inodes()` 前调用 `queue_io()`。图中以虚线轮廓标示它；由于 `queue_io()` 是关键函数，值得特别突出。

<!-- src: P0872-06 -->
图 10-8 中各函数最终要做的是：准备 `struct wb_writeback_work` 对象，以定义 `writeback_sb_inodes()` 要执行的实际回写工作；在按第 10.10 节所述通过 `do_writepages()` 执行实际回写前，将脏 inode 从 `struct bdi_writeback->b_dirty` 移到 `struct bdi_writeback->b_io`（也可能移到 `struct bdi_writeback->b_more_io`，稍后将考察）。`__writeback_inodes_wb()` 和 `wb_writeback()` 都使用 `queue_io()`。这个关键函数把脏 inode 从 `struct bdi_writeback->b_dirty` 链表转移到 `b_io` 链表，我们在清单 10-46 中考察它（略去讨论范围之外的脏时间处理和跟踪回调）。

<!-- page: 873 -->

<!-- src: P0873-01 -->
脏 inode 会依次经过三个不同的链表：`b_dirty`、`b_io` 和 `b_more_io`。关键转移是从 `b_dirty` 到 `b_io`：这决定哪些 inode 会由 `writeback_sb_inodes()` 处理（见清单 10-57）；它们由 `queue_io()` 放入该链表（见清单 10-46）。

<!-- src: P0873-02 -->
图 10-9 展示这些转移（略去讨论范围之外的 cgroup 逻辑，以及 `writeback_single_inode()` 执行的链表移动）。

<!-- src: P0873-03; original diagram and labels preserved in PDF snapshot -->
![图 10-9 原书页图：bdi_writeback 在 writeback_sb_inodes() 中的生命周期](../images/page-0873-vector-snapshot.png)

<!-- src: P0873-04 -->
图 10-9：`struct bdi_writeback` 在 `writeback_sb_inodes()` 中的生命周期

<!-- src: P0873-05 -->
在文件系统层面回写的页簇（即不是由 `fsync()` 或类似系统调用同步的页簇）会经历以下生命周期（如图 10-9 所示）：

<!-- src: P0873-06 -->
**标脏** inode 首次变脏时，`__mark_inode_dirty()` 将其加入 `struct bdi_writeback->b_dirty` 链表（经由 `write()` 的脏数据跟踪见第 Section 节，经由缺页异常的脏数据跟踪也见第 Section 节；两条路径最终都调用 `__mark_inode_dirty()`）。

<!-- src: P0873-07 -->
**排队** `struct bdi_writeback` 对象的回写冲刷线程被调用后（见图 10-8），最终通过 `queue_io()` 将 `b_dirty` 链表中符合条件的 inode 放入 `b_io` 链表（见清单 10-46）。此外，`queue_io()` 还会将先前尚未完成的 I/O 从 `b_more_io` 移回 `b_io`（稍后将详述；简而言之，如果受带宽或其他限制，inode 无法提交回写，就会被加入 `b_more_io`，等下一次调用时重新排队）。

<!-- src: P0873-08a -->
**提交** 如图 10-8 所示，inode 排入 I/O 队列后，所有文件系统

<!-- page: 874 -->

<!-- src: P0874-01b -->
回写都会调用 `writeback_sb_inodes()`（见清单 10-57）。它遍历属于指定 `struct super_block` 和 `struct bdi_writeback` 的全部 inode，并尝试将它们提交为 I/O。

<!-- src: P0874-02 -->
**重新排队** 如果 `writeback_sb_inodes()` 无法将 inode 提交到块层进行回写（见第 9.10.4 节），这些 inode 就必须重新排队：要么通过 `redirty_tail_locked()` 或 `redirty_tail()` 放回 `b_dirty`，要么通过 `requeue_io()` 放入 `b_more_io`，留待下次调用冲刷线程时处理。考察清单 10-57 中的这个函数时，我们会讨论两种情况。

<!-- src: P0874-03 -->
**出队** 如果 `writeback_sb_inodes()` 一切顺利，尚无必要重新排队，就会调用 `requeue_inode()`。它检查 inode 可能处于的各种状态，必要时重新排队；若一切按计划进行且 inode 已正确提交为 I/O，则通过 `inode_cgwb_move_to_attached()` 将它从 `b_io` 链表彻底移除。该函数处理 cgroup 专用逻辑，也会从链表中删除 inode。

<!-- src: P0874-04 -->
**注意** 这里有一个重要细节：`b_dirty` 链表按从最新到最旧的顺序排列。因此，`__mark_inode_dirty()` 使用 `inode_io_list_move_locked()` 将刚变脏的 inode 放到 `struct bdi_writeback->b_dirty` 表头；但 `writeback_sb_inodes()` 会逆向处理从 `b_dirty` 转到 `b_io` 的 inode，因为最久未更新的 inode 必须先回写。

<!-- src: P0874-05 -->
在考察这个生命周期时，我们先看排队步骤，它由清单 10-46 所示的 `queue_io()` 执行。

<!-- src: P0874-06; Listing 10-46 begins; exact source code -->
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

<!-- page: 875 -->

<!-- src: P0875-01; Listing 10-46 continued; exact source code -->
1430                  wb_io_lists_populated(wb);
...
1432 }
```

<!-- src: P0875-02 -->
清单 10-46：`fs/fs-writeback.c`：`queue_io()`

<!-- src: P0875-03 -->
请注意，此函数接受 `dirtied_before` 参数，它指定一个时间界限：`struct inode->dirtied_when` 不晚于该时刻的 inode 才会被考虑回写。

<!-- src: P0875-04 -->
具体界限因调用者而异：`writeback_inodes_wb()` 只依据当前时间回写 inode，不作其他筛选（见下文清单 10-49）；而如果 `struct wb_writeback_work` 对象表明这是定期后台回写，`wb_writeback()` 就将当前时间减去 `vm.dirty_expire_centisecs` 作为界限（见清单 10-55）。函数首先调用 `list_splice_init()`：它取出第一个参数指定的链表 `struct bdi_writeback->b_more_io`，将其放在第二个参数指定的链表 `struct bdi_writeback->b_io` 前部，并清空原链表。

<!-- src: P0875-05 -->
重要的是，只有 `struct bdi_writeback->b_io` 为空时才会调用 `queue_io()`。因此，若 `b_more_io` 非空，它总会先于其他 I/O 被处理；在 `writeback_sb_inodes()` 处理完全部条目前，也不会重复执行排队。

<!-- src: P0875-06 -->
请注意，`writeback_sb_inodes()` 会逆向处理 `struct bdi_writeback->b_io` 中的 inode，因此原有的 inode 顺序得以保持。

<!-- src: P0875-07 -->
接着，通过 `move_expired_inodes()` 将早于 `dirtied_before` 的 inode 从 `struct bdi_writeback->b_dirty` 移至 `b_io`；我们在清单 10-47 中考察它。

<!-- src: P0875-08; Listing 10-47 begins; exact source code -->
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

<!-- page: 876 -->

<!-- src: P0876-01; Listing 10-47 continued; exact source code -->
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
```

<!-- src: P0876-02 -->
清单 10-47：`fs/fs-writeback.c`：`move_expired_inodes()`

<!-- src: P0876-03 -->
`delaying_queue` 参数设为 `struct bdi_writeback->b_dirty`，`dispatch_queue` 则设为 `struct bdi_writeback->b_io`。

<!-- src: P0876-04 -->
函数逆向遍历脏 inode，通过 `wb_inode()` 取得与每个条目关联的 `struct inode` 对象；如果 inode 的标脏时间不晚于 `dirtied_before`（由 `inode_dirtied_after()` 检查），就将它移到 `tmp` 链表前部。

<!-- src: P0876-05a -->
这种遍历假设 `b_dirty` 按从最新 inode 到最旧 inode 的顺序维护；这一假设成立，因为每次 inode 变脏时，

<!-- page: 877 -->

<!-- src: P0877-01b -->
它都会被放到链表前部。这使该链表成为一个队列，只是顺序相反。

<!-- src: P0877-02 -->
逆向遍历链表，并将条目追加到正在累积的链表前部，可以保持顺序。设输入链表为：

<!-- src: P0877-03 -->
`ABCD`

<!-- src: P0877-04 -->
假设所有 inode 都已足够旧，可以排队，那么在该循环的每次迭代后，链表会依次累积成：

<!-- src: P0877-05 -->
```text
D
CD
BCD
ABCD
```

<!-- src: P0877-06 -->
因此，顺序如预期得到保持。

<!-- src: P0877-07 -->
inode 会设置 `I_SYNC_QUEUED` 标志，表示它已排入 I/O 队列；等 inode 重新排队或出队后会清除该标志。

<!-- src: P0877-08 -->
最后，在这个循环中，我们检查 inode 所属的超级块是否为特殊的块设备超级块。如果不是，就更新 `do_sb_sort` 变量，表示这些 inode 是否跨越多个超级块；如果跨越多个，就必须按超级块排序。

<!-- src: P0877-09 -->
如果处理的 inode 都位于同一个超级块，就无需排序，直接转移全部 inode。否则，`writeback_sb_inodes()` 期望 inode 按超级块分组。

<!-- src: P0877-10 -->
最后一个循环逆向遍历 `b_dirty` 中的各个条目，查找与末尾条目属于同一个超级块的 inode，并相应地将它们从 `tmp` 链表移入输出队列。

<!-- src: P0877-11 -->
设想 `b_dirty` 链表包含来自三个超级块 `a`、`b` 和 `c` 的 inode。它们在 `b_dirty` 中按从最新到最旧排列，但不同超级块的 inode 相互交错。用下标表示顺序，假设下面是 `b_dirty` 链表（如果全部到期，也是 `tmp` 链表）：

<!-- src: P0877-12 -->
`a1 a2 b1 a3 c1 c2 b2 a4`

<!-- src: P0877-13 -->
第一次迭代时，末尾条目是 `a4`，因此我们按以下顺序把超级块 `a` 的条目累积到 `b_io`：

<!-- src: P0877-14 -->
```text
a4
a3 a4
a2 a3 a4
a1 a2 a3 a4
```

<!-- src: P0877-15 -->
这使 `tmp` 余下：`b1 c1 c2 b2`。

<!-- src: P0877-16 -->
接着按以下顺序把超级块 `b` 的条目追加到 `b_io`：

<!-- src: P0877-17 -->
```text
b2 a1 a2 a3 a4
b1 b2 a1 a2 a3 a4
```

<!-- src: P0877-18 -->
最后，`tmp` 余下：`c1 c2`。

<!-- src: P0877-19 -->
它们直接加到 `b_io` 前部，过程如下：

<!-- src: P0877-20 -->
```text
c2 b1 b2 a1 a2 a3 a4
c1 c2 b1 b2 a1 a2 a3 a4
```

<!-- page: 878 -->

<!-- src: P0878-01 -->
等到清单 10-57 中考察 `writeback_sb_inodes()` 时，我们就会看到它如何依赖这种顺序，按预期正确处理各个超级块。

<!-- src: P0878-02 -->
最后，函数返回布尔值，表示是否移动了 inode。

<!-- src: P0878-03 -->
回到清单 10-46 所示的 `queue_io()`，注意移动完成后会调用 `wb_io_lists_populated()`；我们在清单 10-48 中考察它。

<!-- src: P0878-04; Listing 10-48 exact source code -->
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
```

<!-- src: P0878-05 -->
清单 10-48：`fs/fs-writeback.c`：`wb_io_lists_populated()`

<!-- src: P0878-06 -->
该函数返回布尔值，表示这是否为加入 `struct bdi_writeback->b_dirty` 链表的第一个脏 inode。`inode_io_list_move_locked()` 会使用这个返回值，而 `__mark_inode_dirty()` 又会使用前一个函数（见清单 10-2），以便首次变脏时唤醒冲刷线程。

<!-- src: P0878-07 -->
不过，`queue_io()` 忽略该返回值，只利用此函数设置 `struct bdi_writeback->flags` 中的 `WB_has_dirty_io` 标志，并更新回写带宽统计数据（带宽和限速见第 10.14 节）。`wb_io_lists_populated()` 的对应函数 `wb_io_lists_depopulated()` 在 inode 从 I/O 链表移除时调用；如果所有 `b_*` 链表上都已没有 inode，无论是脏链表还是 I/O 链表，它就清除该标志。

<!-- src: P0878-08 -->
**注意** 从这些钩子函数可以看出，回写冲刷线程完全按需运行。`WB_has_dirty_io` 标志使正在进行的冲刷线程回写与页簇标脏过程串行化，确保有脏页簇需要冲刷时线程总会被唤醒；没有脏页簇时则不会唤醒。

<!-- src: P0878-09 -->
已经考察 inode 排队过程，在深入研究分派各种回写形式（因而以不同方式排队 I/O）的核心函数 `wb_do_writeback()` 前，先看 `writeback_inodes_wb()`。内存极少、需要使用“救援”线程时，`wb_workfn()` 会调用它。清单 10-49 展示此函数（略去讨论范围之外的块设备 plug 逻辑）。

<!-- src: P0878-10; Listing 10-49 begins; exact source code -->
```text
1951 static long writeback_inodes_wb(struct bdi_writeback *wb, long nr_pages,
1952                                  enum wb_reason reason)

<!-- page: 879 -->

<!-- src: P0879-01; Listing 10-49 continued; exact source code -->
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
```

<!-- src: P0879-02 -->
清单 10-49：`fs/fs-writeback.c`：`writeback_inodes_wb()`

<!-- src: P0879-03 -->
该函数建立 `struct wb_writeback_work`，关闭同步、启用循环范围（意味着按每个超级块中每个 inode 的页缓存条目循环，每次回写 `nr_pages` 个页组成的分块）。

<!-- src: P0879-04 -->
为了修改 `b_*` 链表，我们获取 `struct bdi_writeback->list_lock`，然后调用 `queue_io()`：先将有未完成 I/O 的 inode 从 `b_more_io` 移到 `b_io`，再不论是否过期，都无条件地把所有 `b_dirty` inode 排队。这是一项应对极端内存压力的紧急措施；只有把脏 inode 回写，内存回收才能继续。

<!-- src: P0879-05 -->
在这里，实际回写由 `__writeback_inodes_wb()` 执行；我们将在清单 10-56 回到它。

<!-- src: P0879-06 -->
考察完这种紧急回写模式，再回到通常流程，在清单 10-50 中考察 `wb_do_writeback()`（略去讨论范围之外的跟踪钩子）。

<!-- src: P0879-07; Listing 10-50 begins; exact source code -->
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

<!-- page: 880 -->

<!-- src: P0880-01; Listing 10-50 continued; exact source code -->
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
```

<!-- src: P0880-02 -->
清单 10-50：`fs/fs-writeback.c`：`wb_do_writeback()`

<!-- src: P0880-03 -->
在 `wb_do_writeback()` 的核心回写期间，`struct bdi_writeback->state` 字段设置了 `WB_writeback_running` 标志。`writeback_in_progress()` 用它判断回写是否正在进行；`balance_dirty_pages()` 和 `bdi_split_work_to_wbs()` 又用这一判断避免不必要的工作。

<!-- src: P0880-04 -->
函数首先循环处理标准定期回写之外的全部回写工作，通过 `get_next_work_item()` 从 `struct bdi_writeback->work_list` 弹出下一个条目。我们在清单 ?? 中考察它。

<!-- src: P0880-05; Listing 10-51 exact source code -->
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
```

<!-- src: P0880-06 -->
清单 10-51：`fs/fs-writeback.c`：`get_next_work_item()`

<!-- src: P0880-07 -->
这与 `wb_queue_work()`（见清单 10-34）正好相反：前者将 `struct wb_writeback_work` 条目放到链表尾部（即末端），这里则每次从链表头部（即第一个条目）弹出。因此它构成一个工作队列。

<!-- page: 881 -->

<!-- src: P0881-01 -->
每次取出条目时都会获取 `work_lock`，并通过 `list_del_init()` 将该工作条目从工作链表删除并重新初始化。

<!-- src: P0881-02 -->
每个单独的工作条目随后直接交给核心回写函数 `wb_writeback()`；这些工作会优先于任何定期工作处理。

<!-- src: P0881-03 -->
这一点至关重要，因为这些工作由同步操作指定，要求立即执行回写。

<!-- src: P0881-04 -->
每个工作项处理完后，调用 `finish_writeback_work()`；如果指定了 `struct wb_writeback_work->auto_free`，它会释放工作对象，并回调正在等待 `struct wb_writeback_work->done` 的调用者。

<!-- src: P0881-05 -->
处理完工作链表上的条目后，就进入通常的定期处理情形；它们由三个不同函数处理：`wb_check_start_all()`、`wb_check_old_data_flush()` 和 `wb_check_background_flush()`。

<!-- src: P0881-06 -->
`wb_check_start_all()` 最终执行由 `wb_start_writeback()` 安排的回写（见清单 10-37）。我们在清单 10-52 中考察它。

<!-- src: P0881-07; Listing 10-52 exact source code -->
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
```

<!-- src: P0881-08 -->
清单 10-52：`fs/fs-writeback.c`：`wb_check_start_all()`

<!-- src: P0881-09 -->
它通过 `get_nr_dirty_pages()` 估计脏页数量，建立 `struct wb_writeback_work` 对象，并通过 `wb_split_bdi_pages()` 按描述本次回写的 `struct bdi_writeback` 对象的写入带宽缩放页数。这是专为通过 cgroup 中介的回写实现的，超出本书范围，因此不再考察。

<!-- page: 882 -->

<!-- src: P0882-01 -->
这项工作采用循环模式，因此将每个相关页缓存条目的 `struct address_space->writeback_index` 设为下次应继续回写的索引（更多细节见清单 10-25 附近的讨论）。

<!-- src: P0882-02 -->
只有 `struct bdi_writeback->state` 中设置了 `WB_start_all` 标志才执行这项工作，完成后清除该标志。我们此前已经确保，同一时刻只有一项此类操作正在进行（详见清单清单 10-37 附近的讨论）。

<!-- src: P0882-03 -->
和其他所有启动文件系统回写的函数一样，它最终把工作交给 `wb_writeback()`（见清单 10-55）。

<!-- src: P0882-04 -->
`wb_check_background_flush()` 检查后台回写是否已超过由 `vm.dirty_background_bytes` 或 `vm.dirty_background_ratio` 设定的限制。我们在清单 ?? 中考察它。

<!-- src: P0882-05; Listing 10-53 exact source code -->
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
```

<!-- src: P0882-06 -->
清单 10-53：`fs/fs-writeback.c`：`wb_check_background_flush()`

<!-- src: P0882-07 -->
它通过 `wb_over_bg_thresh()` 判断是否超过后台回写阈值。我们将在第 10.14 节和清单 10-103 中考察该函数。如果超过限制，就对附属于该 `struct bdi_writeback` 的所有脏页执行后台回写。

<!-- src: P0882-08 -->
这里设置 `for_background` 标志，表明这项操作是后台回写。

<!-- src: P0882-09 -->
前面几个函数只有在有人请求同步或触发后台回写时才运行；真正承担回写主要工作的，是执行普通定期回写的 `wb_check_old_data_flush()`。我们在清单 ?? 中考察它。

<!-- src: P0882-10; Listing 10-54 begins; exact source code -->
```text
2113 static long wb_check_old_data_flush(struct bdi_writeback *wb)
2114 {
2115          unsigned long expired;
2116          long nr_pages;
2117

<!-- page: 883 -->

<!-- src: P0883-01; Listing 10-54 continued; exact source code -->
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
```

<!-- src: P0883-02 -->
清单 10-54：`fs/fs-writeback.c`：`wb_check_old_data_flush()`

<!-- src: P0883-03 -->
可调参数 `vm.dirty_expire_centisecs` 由全局变量 `dirty_writeback_interval` 保存。如果将其设为零，就表示直接禁用定期回写，因此函数退出。

<!-- src: P0883-04 -->
否则，在继续执行定期回写前，我们检查 `struct bdi_writeback->last_old_flush` 距今是否短于 `vm.dirty_expire_centisecs`。如果是，就终止操作；这有助于避免徒劳地检查尚未老到足以过期的 inode。

<!-- src: P0883-05 -->
这里设置 `for_kupdate` 标志，表示这是对过期 inode 执行的标准定期回写。出于历史原因，这种回写也称为“kupdate”回写。

<!-- src: P0883-06 -->
同样，我们对所有脏页启动循环回写，并将主要工作交给 `wb_writeback()`；清单 10-55 展示该函数（略去讨论范围之外的跟踪钩子和块设备 plug 钩子）。

<!-- src: P0883-07; Listing 10-55 begins; exact source code -->
```text
1973 /*
1974   * Explicit flushing or periodic writeback of "old" data.
1975   *

<!-- page: 884 -->

<!-- src: P0884-01; Listing 10-55 continued; exact source code -->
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

<!-- page: 885 -->

<!-- src: P0885-01; Listing 10-55 continued; exact source code -->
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

<!-- page: 886 -->

<!-- src: P0886-01; Listing 10-55 continued; exact source code -->
2072          spin_unlock(&wb->list_lock);
...
2075          return nr_pages - work->nr_pages;
2076 }
```

<!-- src: P0886-02 -->
清单 10-55：`fs/fs-writeback.c`：`wb_writeback()`

<!-- src: P0886-03 -->
**注意** 下文将标准的定期后台回写称为 `kupdate`，以便清楚地把它与因超过 `vm.background_ratio` 或 `vm.background_bytes` 后台脏数据限制而执行的 `inlvboldbackground` 后台回写区分开来。

<!-- src: P0886-04 -->
该函数会一直循环，直至出现以下任一情况：`struct wb_writeback_work->nr_pages` 字段小于或等于零，表示工作完成；任务属于后台回写或 `kupdate` 回写，但有优先级更高的工作等待执行；任务属于后台回写，且脏数据量已降至阈值；或者最终没有取得进展。

<!-- src: P0886-05 -->
图 10-10 展示该函数逻辑的细节。

<!-- page: 887 -->

<!-- src: P0887-01; original flowchart and labels preserved in PDF snapshot -->
![图 10-10 原书页图：wb_writeback() 的判断逻辑](../images/page-0887-vector-snapshot.png)

<!-- src: P0887-02 -->
图 10-10：`wb_writeback()` 的逻辑

<!-- page: 888 -->

<!-- src: P0888-01 -->
**注意** 这里有一个重要细节：`dirtied_before` 参数在循环开始前就已设定。因此，循环开始之后变脏的 inode 会被处理，从而避免新变脏的 inode 使循环无限持续的活锁。不过，如果这是后台回写或 `kupdate` 回写，该值会按下文所述更新。

<!-- src: P0888-02 -->
该函数在循环中运行，处理 `wb_workfn()` 所调用函数指定的全部待处理工作（见清单 10-44）；其调用关系见图 10-8。

<!-- src: P0888-03 -->
请注意，遇到 `struct bdi_writeback->work_list` 中有待处理工作项时，函数依赖这一循环退出，让 `wb_workfn()` 能立即再次调用冲刷线程来处理这些工作，使其优先于任何后台回写或 `kupdate` 回写。

<!-- src: P0888-04 -->
同样，`writeback_sb_inodes()` 和 `__writeback_inodes_wb()` 会定期退出，以便检查终止条件，例如后台回写任务中脏数据量已不再超过后台回写阈值（通过 `wb_over_bg_thresh()` 检查；我们将在第 10.14 节和清单 10-103 中考察）。

<!-- src: P0888-05 -->
如果这是后台回写，就把 `dirtied_when` 参数重置为当前时间，使新变脏的 inode 也能回写，直至脏页数量降至后台脏页阈值以下。同样，`kupdate` 回写会检查比当前时间减去 `vm.dirty_expire_centisecs` 更早的 inode，并在每轮循环更新这一时间。其他回写形式不会重置它。

<!-- src: P0888-06 -->
这里调用了核心函数 `queue_io()`（见清单 10-46），然后调用 `writeback_sb_inodes()`（见清单 10-57）或 `__writeback_inodes_wb()`（见清单 10-56）。前者是针对特定超级块执行回写的关键函数；后者会针对每个 inode 的超级块分别调用前者。

<!-- src: P0888-07 -->
我们按超级块划分 inode，是因为回写期间必须锁住每个超级块，以防卸载。`__writeback_inodes_wb()` 会为每个 inode 所属的超级块获取这把锁；我们在清单 10-56 中考察它。

<!-- src: P0888-08 -->
正如清单 10-47 所示 `move_expired_inodes()`（由 `queue_io()` 调用）附近的讨论，排队的 inode 链表已经按超级块排序，因此处理时自然会采用这种顺序。

<!-- src: P0888-09 -->
由于操作期间可能有更多 inode 变脏，只要 `writeback_sb_inodes()` 不断取得进展，该函数就会继续循环。

<!-- src: P0888-10 -->
如果没有取得进展，就检查一个边界情况：inode 可能因为各种原因无法处理（稍后考察 `writeback_sb_inodes()` 时再分析），因此被加入 `struct bdi_writeback->b_more_io`。

<!-- src: P0888-11 -->
原因之一可能是同时启动了另一项回写。inode 提交给 `writeback_sb_inodes()` 后，其 `i_state` 字段会设置 `I_SYNC` 标志；直到该 inode 的所有脏页簇都已提交给底层块设备回写，才会清除这个标志。

<!-- page: 889 -->

<!-- src: P0889-01 -->
如果这一过程尚未完成，inode 就会被转移到 `struct bdi_writeback->b_more_io`。此时，等待下一待处理 inode 的 I/O 提交是合理的，这可以避免 `wb_writeback()` 忙等循环。

<!-- src: P0889-02 -->
这由 `inode_sleep_on_writeback()` 完成：如果当前确实设置了该标志，它就让进程睡眠，直至标志被清除。

<!-- src: P0889-03 -->
接下来考察对已安排回写的全部 inode 所属的各个超级块执行回写的函数 `__writeback_inodes_wb()`，如清单 10-56 所示。

<!-- src: P0889-04; Listing 10-56 exact source code -->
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
```

<!-- src: P0889-05 -->
清单 10-56：`fs/fs-writeback.c`：`__writeback_inodes_wb()`

<!-- page: 890 -->

<!-- src: P0890-01 -->
该函数只是逆向遍历 `struct bdi_writeback->b_io` 中的每个 inode，因此处理顺序从最旧 inode 到最新 inode。

<!-- src: P0890-02 -->
随后，它通过 `trylock_super()` 尝试获取该 inode 的 `struct super_block->s_umount` 锁。它不会等待这把锁；若无法立即获取，就会马上把 inode“重新标脏”，也就是通过 `redirty_tail()` 将它放回 `struct bdi_writeback->b_dirty` 链表（稍后清单 10-59 将考察该函数）。

<!-- src: P0890-03 -->
接着，核心函数 `writeback_sb_inodes()` 对每个 inode 执行回写（见清单 10-57）。该函数返回成功安排回写的页数；我们累加这个数值，最终返回给调用者。

<!-- src: P0890-04 -->
此函数也像 `writeback_sb_inodes()` 一样受到时间限制：如果至少已经写回一页，即取得了进展，两次退出检查之间的最长时间被硬编码为十分之一秒。此外，还会手动检查工作任务是否完成；若完成，就提前退出。

<!-- src: P0890-05 -->
这让函数能够定期返回调用者，由调用者检查是否出现应当终止回写的条件。

<!-- src: P0890-06 -->
既然已经考察了最终调用 `writeback_sb_inodes()` 的函数，就来详细研究该函数，如清单 10-57 所示（略去无关的跟踪钩子和实时调度器重新调度逻辑）。

<!-- src: P0890-07; Listing 10-57 begins; exact source code -->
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

<!-- page: 891 -->

<!-- src: P0891-01; Listing 10-57 continued; exact source code -->
1787          long write_chunk;
1788          long total_wrote = 0;  /* count both pages and inodes */
```

<!-- src: P0891-02 -->
清单 10-57：`fs/fs-writeback.c`：`writeback_sb_inodes()` 的前置部分

<!-- src: P0891-03 -->
如第 10.10 节所述，回写核心使用 `struct writeback_control` 对象管理过程（见清单 10-24）；我们必须根据传入的 `struct wb_writeback_work` 生成它。

<!-- src: P0891-04 -->
我们把 `range_start` 和 `range_end` 设为适当的值，始终指定脏 inode 的整个范围。若只回写某个 inode 的部分页簇，则必须使用 `fsync()` 及相关 API 的文件回写路径（见第 10.13 节）。

<!-- src: P0891-05 -->
此时尚未指定 `nr_to_write` 参数；稍后会根据经验确定的“分块大小”设置它，下文将讨论这个大小。

<!-- src: P0891-06 -->
在进入清单 10-58 开始的核心回写循环前，先用全局变量 `jiffies` 记录起始时间。

<!-- src: P0891-07; Listing 10-58 begins; exact source code -->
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

<!-- page: 892 -->

<!-- src: P0892-01; Listing 10-58 continued; exact source code -->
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
```

<!-- src: P0892-02 -->
清单 10-58：`fs/fs-writeback.c`：`writeback_sb_inodes()` 的初始检查

<!-- src: P0892-03 -->
我们逆向遍历 `struct bdi_writeback->b_io` 链表中的每个 `struct inode`，所以先取得最旧的 inode。这是恰当的顺序，因为目标是尽量缩短磁盘上的数据表示与页缓存状态之间的滞后。

<!-- src: P0892-04 -->
接着执行一系列初始检查，首先确认 inode 属于当前超级块。这一点很重要：进入该函数时，超级块已被锁定以防卸载，因此我们必须严格限于处理指定超级块的 inode。

<!-- page: 893 -->

<!-- src: P0893-01 -->
为了理解这项检查，需要看看 `writeback_sb_inodes()` 从何处被调用：调用者是 `__writeback_inodes_wb()`（见清单 10-56）或 `wb_writeback()`（见清单 10-55）。

<!-- src: P0893-02 -->
在前一种情况下，`__writeback_inodes_wb()` 或由 `writeback_inodes_wb()` 调用——后者建立不指定 `sb` 的 `struct wb_writeback_work` 对象，逆向遍历 inode，并以 `struct inode->i_sb` 作为超级块参数调用 `writeback_sb_inodes()`；或由 `wb_writeback()` 调用，但同样仅在未指定 `struct wb_writeback_work->sb` 时调用。

<!-- src: P0893-03 -->
通过 `move_expired_inodes()` 排队 inode 时（见清单 10-47；该函数由清单 10-46 所示的 `queue_io()` 调用），我们会确保 inode 按超级块分组。

<!-- src: P0893-04 -->
因此，如果回写由 `__writeback_inodes_wb()` 引发，`work->sb` 检查根本不适用；遇到其他超级块的 inode 时，这项检查只会跳出循环（从而退出函数），使 `__writeback_inodes_wb()` 继续处理下一个已锁定防卸载的超级块。

<!-- src: P0893-05 -->
剩下的是由 `wb_writeback()` 调用、且指定了 `struct wb_writeback_work->sb` 的情况。`struct wb_writeback_work->sb` 参数在两个地方设置：`__writeback_inodes_sb_nr()`（见清单 10-42）和 `sync_inodes_sb()`（见清单 10-39）。两者都由 `sync()` 或 `syncfs()` 系统调用触发；前者遍历所有超级块，后者只处理一个。

<!-- src: P0893-06 -->
图 10-7 展示这些函数如何将工作排队并唤醒回写冲刷线程。

<!-- src: P0893-07 -->
在这些情况下，通过 `queue_io()` 排队工作时，确实可能把属于其他超级块的 inode 一并排入回写队列；我们只需将它们加回 `struct bdi_writeback->b_dirty` 链表。

<!-- src: P0893-08 -->
由于可以确信 inode 已按超级块划分，每次遇到无关 inode 时继续循环，最终就会到达需要回写的 inode。

<!-- src: P0893-09 -->
由于不断将这些 inode“重新标脏”，它们最终还会被再次选中。如果 inode 属于 `struct bdi_writeback->work_list` 中由同步指定的 `struct wb_writeback_work` 任务，`wb_workfn()`（见清单 10-44）会安排它们稍后处理；如果属于后台或 `kupdate` 冲刷，`wb_workfn()` 最后才处理这些工作，所以它们也会在稍后排队。图 10-10 展示这段逻辑在 `wb_writeback()` 中的位置。

<!-- src: P0893-10 -->
“重新标脏”由清单 10-59 所示的 `redirty_tail()` 执行。

<!-- src: P0893-11; Listing 10-59 exact source code -->
```text
1308 static void redirty_tail(struct inode *inode, struct bdi_writeback *wb)
1309 {
1310          spin_lock(&inode->i_lock);
1311          redirty_tail_locked(inode, wb);
1312          spin_unlock(&inode->i_lock);
1313 }
```

<!-- src: P0893-12 -->
清单 10-59：`fs/fs-writeback.c`：`redirty_tail()`

<!-- page: 894 -->

<!-- src: P0894-01 -->
该函数先锁定 inode，再把实际的重新标脏交给清单 10-60 所示的 `redirty_tail_locked()`。

<!-- src: P0894-02; Listing 10-60 exact source code -->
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
```

<!-- src: P0894-03 -->
清单 10-60：`fs/fs-writeback.c`：`redirty_tail_locked()`

<!-- src: P0894-04 -->
它最终通过 `inode_io_list_move_locked()` 将 inode 移到 `struct bdi_writeback->b_dirty` 链表尾部，并清除 `I_SYNC_QUEUED` 标志，表示 inode 已不在回写队列中（该标志由清单 10-47 所示的 `move_expired_inodes()` 设置）。

<!-- src: P0894-05 -->
**注意** 尽管名字叫 `redirty_tail_locked()`，`inode_io_list_move_locked()` 最终调用的是 `list_move()`，而非 `list_move_tail()`，因此 inode 实际上被放在 `struct bdi_writeback->b_dirty` 表头，而不是表尾。不过，由于我们逆向处理 inode，它因而位于这个链表的处理顺序末端，所以在概念上确实是链表尾部。

<!-- src: P0894-06 -->
这里必须谨慎处理 inode 的时间戳：`struct bdi_writeback->b_dirty` 必须按标脏时间排序。因此，在把 inode 放到表头之前，我们检查原有表头。如果该 inode 比原有表头——也就是此前链表中最新变脏的条目——更旧，就把它的时间戳重新设为当前时间。

<!-- src: P0894-07 -->
回到清单 10-58 中 `writeback_sb_inodes()` 的初始检查逻辑：接下来获取 `struct inode->i_lock`，以便在后续状态检查中保持 inode 稳定。

<!-- page: 895 -->

<!-- src: P0895-01 -->
检查 inode 是否为新建、正在释放或即将释放。正如注释所说，这些情况都不表示当前需要写出。我们已经持有 inode 锁，因此直接通过 `redirty_tail_locked()` 将其重新标脏，随后解锁，继续处理下一个 inode。

<!-- src: P0895-02 -->
最后，检查 inode 是否已在回写过程中。例如，`writeback_single_inode()` 可能已被触发，要求立即回写某个 inode。

<!-- src: P0895-03 -->
为简洁起见，这里不考察 `writeback_single_inode()`；大体而言，它与 `writeback_sb_inodes()` 类似，但会使用用户指定的 `struct writeback_control` 对象，只显式写出单个 inode。

<!-- src: P0895-04 -->
这些调用之间通过 `I_SYNC` 状态标志将 inode 串行化；上述检查成功完成后，就会立即设置该标志。

<!-- src: P0895-05 -->
这里必须考虑两种情况：一种要求同步，即只有数据实际写回磁盘，而非仅被安排回写，才算回写完成；另一种不要求同步。`struct wb_writeback_work->sync_mode` 设为 `enum writeback_sync_mode` 值 `WB_SYNC_ALL` 时，表示前一种情况。

<!-- src: P0895-06 -->
如果不要求同步，可以直接通过 `requeue_io()` 把 inode 放入 `struct bdi_writeback->b_more_io` 链表，留待以后处理；这个函数很简单，只是把 inode 移到该链表，如清单 ?? 所示。

<!-- src: P0895-07; Listing 10-61 exact source code -->
```text
1315 /*
1316   * requeue inode for re-scanning after bdi->b_io list is exhausted.
1317   */
1318 static void requeue_io(struct inode *inode, struct bdi_writeback *wb)
1319 {
1320          inode_io_list_move_locked(inode, wb, &wb->b_more_io);
1321 }
```

<!-- src: P0895-08 -->
清单 10-61：`fs/fs-writeback.c`：`requeue_io()`

<!-- src: P0895-09 -->
图 10-10 展示了 `wb_writeback()` 如何处理 `struct bdi_writeback->b_more_io` 链表（见清单 10-55）。请注意，该链表的所有条目都会在下一次调用 `queue_io()` 时立即排队（见清单 10-46）。

<!-- src: P0895-10 -->
如果要求同步，则不移动 inode，而是通过 `inode_sleep_on_writeback()` 等待回写过程完成。

<!-- src: P0895-11 -->
完成这些检查后，便可以继续在 `writeback_sb_inodes()` 中安排实际回写，如清单 10-62 所示。

<!-- src: P0895-12; Listing 10-62 begins; exact source code -->
```text
1854                  inode->i_state |= I_SYNC;
1855                  wbc_attach_and_unlock_inode(&wbc, inode);
1856
1857                  write_chunk = writeback_chunk_size(wb, work);
1858                  wbc.nr_to_write = write_chunk;
1859                  wbc.pages_skipped = 0;

<!-- page: 896 -->

<!-- src: P0896-01; Listing 10-62 continued; exact source code -->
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
```

<!-- src: P0896-02 -->
清单 10-62：`fs/fs-writeback.c`：`writeback_sb_inodes()` 的回写部分

<!-- src: P0896-03 -->
函数首先设置 `I_SYNC`，标记 inode 正在回写，防止内核其他部分同时尝试回写（例如 `writeback_single_inode()`），也防止其将 inode 元数据从内存中逐出。

<!-- src: P0896-04 -->
随后调用 `wbc_attach-and_unlock_inode()`。它专用于 cgroup 介导的回写，不在这里讨论；不过顾名思义，该函数会释放 inode 锁。

<!-- src: P0896-05 -->
此时通过 `writeback_chunk_size()` 确定要回写的页数，即一次操作尝试回写多少页。请注意，如果回写任务要求同步（即 `struct wb_writeback_work->sync_mode` 为 `WB_SYNC_ALL`），或者设置了 `struct wb_writeback_work->tagged_writeback`，就不采用这种分块方式。这适用于 `__writeback_inodes_sb_nr()` 和 `sync_inodes_wb()`；两者都由 `sync()` 和／或 `syncfs()` 系统调用触发。

<!-- src: P0896-06 -->
`writeback_chunk_size()` 直接关联内核中的脏页写入限速逻辑，所以其说明留到第 10.14 节的清单 10-102。

<!-- src: P0896-07 -->
`wbc_detach_inode()` 同样与 cgroup 回写功能有关，因此超出本书范围。最后，实际回写由 `__writeback_single_inode()` 执行；下文清单 10-67 将考察它。回写启动后，相应更新统计数据：`struct wb_writeback_work->nr_pages` 减去已写回或跳过的页数，实际写出的总页数加入 `total_write` 计数器，并最终返回给调用者。

<!-- src: P0896-08 -->
最后，清单 10-63 展示核心循环结尾的回写后处理。

<!-- src: P0896-09; Listing 10-63 begins; exact source code -->
```text
1886                    /*
1887                   * Requeue @inode if still dirty.  Be careful as @inode may
1888                   * have been switched to another wb in the meantime.
1889                     */
1890                  tmp_wb = inode_to_wb_and_lock_list(inode);

<!-- page: 897 -->

<!-- src: P0897-01; Listing 10-63 continued; exact source code -->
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
```

<!-- src: P0897-02 -->
清单 10-63：`fs/fs-writeback.c`：`writeback_sb_inodes()` 的结尾部分

<!-- src: P0897-03 -->
首先查找 inode 当前关联的 `struct bdi_writeback` 对象。如果采用 cgroup 介导的回写，这个关联可能已改变，因此必须加以考虑（不过细节超出本书范围）。如果 inode 元数据本身已被写回，也会递增 `total_wrote`。

<!-- src: P0897-04 -->
此时调用两个关键函数：`requeue_inode()` 判断 inode 是否需要重新排队，或它的回写是否已完成；清单 10-64 将考察它。`inode_sync_complete()` 的核心工作则是清除 inode 的 `I_SYNC` 标志，并唤醒所有等待该标志被清除的线程。

<!-- src: P0897-05 -->
完成后，函数检查自先前记录的操作起始时间起，硬编码的十分之一秒间隔是否已过去。若已过去，就跳出循环并返回 `wb_writeback()`（见清单 10-55），按图 10-10 所示继续，以便检查是否出现应终止回写的条件。

<!-- src: P0897-06 -->
`requeue_inode()` 中的重新排队逻辑至关重要：它检查 inode 是否已全部写出、是否仍有工作，以及应将 inode 放到哪里。我们在清单 10-64 中考察它（略去讨论范围之外的脏时间处理）。

<!-- page: 898 -->

<!-- src: P0898-01; Listing 10-64 begins; exact source code -->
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

<!-- page: 899 -->

<!-- src: P0899-01; Listing 10-64 continued; exact source code -->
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
```

<!-- src: P0899-02 -->
清单 10-64：`fs/fs-writeback.c`：`requeue_inode()`

<!-- src: P0899-03 -->
该函数逐个处理 inode，判定是通过 `redirty_tail_locked()` 将其放回 `struct bdi_writeback->b_dirty` 链表（见清单 10-60），通过 `requeue_io()` 将其重新排入 `struct bdi_writeback->b_more_io` 链表（见清单 ??），还是通过 `inode_cgwb_move_to_attached()` 将其彻底移出这些链表（见清单 10-65）。

<!-- src: P0899-04 -->
我们在图 10-11 中探讨这个函数的逻辑。

<!-- page: 900 -->

<!-- src: P0900-01 -->
![图 10-11：requeue_inode() 的逻辑](../images/page-0900-vector-snapshot.png)

<!-- src: P0900-02 -->
图 10-11：`requeue_inode()` 的逻辑

<!-- src: P0900-03 -->
首先检查 inode 当前是否正在释放；若是，就不需要采取任何操作，因为它最终会被逐出。此外，回写代码的其他逻辑会跳过正在释放的 inode，因此这不会对回写产生实质影响。

<!-- src: P0900-04 -->
接下来处理一个特殊情况：进行同步回写时，inode 可能不断被重新标脏并再次处理，从而引发活锁。为避免这种情况，我们将 `struct inode->dirtied_when` 时间戳重置为当前时间；如图 10-10 所示，这使得这些 inode 不会在 `wb_writeback()` 的下一轮循环中再次排队（见清单 10-55）。

<!-- src: P0900-05 -->
随后判断文件系统拒绝执行回写是否导致本次回写跳过了任何页；跳过页的数量记录在 `struct writeback_control->pages_skipped` 中。若有，则此时无法在该 inode 上取得进一步进展（继续操作前或许需要先释放锁），所以要通过 `redirty_tail_locked()` 将这个 inode 重新标脏（见清单 10-60）。

<!-- src: P0900-06 -->
然后考虑 inode 仍然为脏的情况：此时必须将其重新排队，因为它的回写 I/O 尚未完成。

<!-- src: P0900-07 -->
先通过 `mapping_tagged()`，利用与该 inode 的 `struct address_space` 关联的 xarray，判断是否仍有 inode 页簇为脏。若有，就以仍存在脏数据为前提继续处理。

<!-- page: 901 -->

<!-- src: P0901-01 -->
在这种情况下，如果只是已写入指定的当前分块大小，或者写入量超过该大小，就通过 `requeue_io()` 将 I/O 重新排队，供后续一轮处理（见清单 ??）。

<!-- src: P0901-02 -->
如果并非因为这一“片”数据不足以回写整个 inode，我们就采取稳妥的做法，直接通过 `redirty_tail_locked()` 重新将该 inode 标脏。

<!-- src: P0901-03 -->
如果与 inode 关联的页簇都不脏，而 inode 本身仍被标记为脏，就表明 inode 元数据本身需要回写；此时同样通过 `redirty_tail_locked()` 重新将其标脏。

<!-- src: P0901-04 -->
最后，如果判定不需要重新排队，就用 `inode_cgwb_move_to_attached()` 将 inode 从所有链表中移除，如清单 10-65 所示。

<!-- src: P0901-05; Listing 10-65; exact source code -->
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
```

<!-- src: P0901-06 -->
清单 10-65：`fs/fs-writeback.c`：`inode_cgwb_move_to_attached()`

<!-- src: P0901-07 -->
该函数首先清除 inode 的 `I_SYNC_QUEUED` 标志，表明它已不在任何队列中。移动操作的逻辑专用于 cgroup 回写，其中 inode 所关联的 `struct bdi_writeback` 可能已经改变。这超出了本书范围，因此我们只考虑通过 `list_del_init()` 将 inode 从其所在链表移除，并重置其链表节点的情况。

<!-- src: P0901-08 -->
该函数还调用 `wb_io_lists_depopulated()`；它执行与 `wb_io_lists_populated()` 相反的操作（见清单 10-48），清除 `struct bdi_writeback->state` 字段中的 `WB_has_dirty_io` 标志，如清单 10-66 所示。

<!-- src: P0901-09; Listing 10-66 begins; exact source code -->
```text
98  static void wb_io_lists_depopulated(struct bdi_writeback *wb)
99  {
100          if (wb_has_dirty_io(wb) && list_empty(&wb->b_dirty) &&

<!-- page: 902 -->

<!-- src: P0902-01; Listing 10-66 continued; exact source code -->
101              list_empty(&wb->b_io) && list_empty(&wb->b_more_io)) {
102                  clear_bit(WB_has_dirty_io, &wb->state);
103                  WARN_ON_ONCE(atomic_long_sub_return(wb->avg_write_bandwidth,
104                                          &wb->bdi->tot_write_bandwidth) < 0);
105           }
106  }
```

<!-- src: P0902-02 -->
清单 10-66：`fs/fs-writeback.c`：`wb_io_lists_depopulated()`

<!-- src: P0902-03 -->
如果 `struct bdi_writeback` 的所有链表均为空，此函数便重置 `WB_has_dirty_io` 标志，并更新带宽统计信息。

<!-- src: P0902-04 -->
回到 `writeback_sb_inodes()`，特别是清单 10-62 所示的调用回写的部分：它调用 `__writeback_single_inode()` 执行实际回写。我们在清单 10-67 中考察后者（省略与讨论无关的跟踪钩子，以及超出范围的脏时间处理和 fscache 固定逻辑）。

<!-- src: P0902-05; Listing 10-67 begins; exact source code -->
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

<!-- page: 903 -->

<!-- src: P0903-01; Listing 10-67 continued; exact source code -->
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
```

<!-- src: P0903-02 -->
清单 10-67：`fs/fs-writeback.c`：`__writeback_single_inode()`

<!-- page: 904 -->

<!-- src: P0904-01 -->
该函数立即调用清单 10-23 和第 10.10 节所示的 `do_writepages()`，由它执行实际回写。函数的其余部分在回写完成后执行收尾工作。

<!-- src: P0904-02 -->
接下来讨论并非由 `sync()` 或 `syncfs()` 等同步系统调用发起的同步回写。在由这些系统调用发起的情况下，等待由调用函数负责处理（`writeback_inodes_sb()`，见清单 10-40；`sync_inodes_sb()`，见清单 10-39），因此 `__writeback_single_inode()` 无需自行等待。其他需要同步的情况则不同，必须显式等待；这是通过 `filemap_fdatawait()` 实现的，我们将在后续关于文件回写的第 10.13 节、清单 10-72 中考察它。

<!-- src: P0904-03 -->
无论以何种方式调用该函数，也无论操作结果如何，都会在持有 `struct inode->i_lock` 时清除 inode 的脏标志。

<!-- src: P0904-04 -->
如果随后发现至少还有一个包含该 inode 数据的页缓存页簇为脏，就仍会更新 inode 状态。这里需要仔细协调加锁，并与 `__mark_inode_dirty()`（见清单 10-2）配对使用内存屏障，使后者能够在不加锁的情况下检查 `struct inode->i_state`。

<!-- src: P0904-05 -->
最后，如果 inode 元数据为脏，就通过 `write_inode()` 回写 inode；不过这超出了本书范围。

<!-- src: P0904-06 -->
## 10.13 文件回写

<!-- src: P0904-07 -->
我们已经看到以文件系统为粒度进行的回写，但还有一种方式能进行回写：以文件为粒度。

<!-- src: P0904-08 -->
用户可以通过 `fsync()` 或 `fdatasync()` 系统调用，请求将打开的文件描述符同步到磁盘；也可以通过 `msync()`，请求同步经 `mmap()` 内存映射的文件中的单个页。

<!-- src: P0904-09 -->
**注意** 用户也可以通过 `sync_file_range()` 指定同步打开的文件描述符中的单个页。然而，这个系统调用被强烈劝阻使用，因为它有危险性，因此本书不详细考察。无论如何，该系统调用最终也会调用我们在此考察的相同函数。

<!-- src: P0904-10 -->
在第 10.6 节和图 10-4 中，我们考察了这些同步方法；它们最终分别调用内核函数 `filemap_flush()`（见清单 10-68）、`file_write_and_wait_range()`（见清单 10-74）和 `file_write_and_wait_range()`（见清单 10-74）。此外，我们已看到 `__writeback_single_inode()`（见清单 10-67）调用 `filemap_fdatawait()`（见清单 10-72）。

<!-- src: P0904-11 -->
我们将逐一考察这些函数，但这里的关键是：它们以及其他所有以文件为粒度执行回写的函数，最终都会调用两个核心函数——`__filemap_fdatawrite_range()` 和 `__filemap_fdatawait_range()`。

<!-- src: P0904-12 -->
图 10-12 展示了上述各项调用如何最终到达这一对函数。

<!-- page: 905 -->

<!-- src: P0905-01 -->
![图 10-12：文件回写调用栈](../images/page-0905-vector-snapshot.png)

<!-- src: P0905-02 -->
图 10-12：文件回写调用栈

<!-- src: P0905-03 -->
我们从清单 10-68 中的 `filemap_flush()` 开始，逐一考察这里涉及的函数。

<!-- src: P0905-04; Listing 10-68; exact source code -->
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
```

<!-- src: P0905-05 -->
清单 10-68：`mm/filemap.c`：`filemap_flush()`

<!-- src: P0905-06 -->
该函数只是将操作交给 `__filemap_fdatawrite()`，并指定 `WB_SYNC_NONE`，表示不应施加同步。我们在清单 10-69 中考察后者。

<!-- src: P0905-07; Listing 10-69; exact source code -->
```text
424  static inline int __filemap_fdatawrite(struct address_space *mapping,
425          int sync_mode)
426  {
427          return __filemap_fdatawrite_range(mapping, 0, LLONG_MAX, sync_mode);
428  }
```

<!-- src: P0905-08 -->
清单 10-69：`mm/filemap.c`：`__filemap_fdatawrite()`

<!-- page: 906 -->

<!-- src: P0906-01 -->
该函数只是将操作交给核心函数 `__filemap_fdatawrite`，指定回写整个文件。我们在清单 10-69 中考察它。接着在 ?? 中考察 `filemap_write_and_wait()`。

<!-- src: P0906-02; Listing 10-70; exact source code -->
```text
58  static inline int filemap_write_and_wait(struct address_space *mapping)
59  {
60          return filemap_write_and_wait_range(mapping, 0, LLONG_MAX);
61  }
```

<!-- src: P0906-03 -->
清单 10-70：`/include/linux/pagemap.h`：`filemap_write_and_wait()`

<!-- src: P0906-04 -->
它将主要工作交给 `filemap_write_and_wait_range()`，指定整个范围；见清单 10-71。

<!-- src: P0906-05; Listing 10-71 begins; exact source code -->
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

<!-- page: 907 -->

<!-- src: P0907-01; Listing 10-71 continued; exact source code -->
688  }
```

<!-- src: P0907-02 -->
清单 10-71：`mm/filemap.c`：`filemap_write_and_wait_range()`

<!-- src: P0907-03 -->
该函数用 `mapping_needs_writeback()` 判断是否继续；后者只是检查 `struct address_space->nrpages` 是否非零。这个字段表示该页缓存条目的页缓存中有多少页。如果没有页，就根本不可能进行回写，因而也没有必要尝试。

<!-- src: P0907-04 -->
随后，实际写入由 `__filemap_fdatawrite_range()` 完成（见清单 10-75），并指定 `WB_SYNC_ALL`，表明所有写入都将同步。

<!-- src: P0907-05 -->
除了出现 `EIO` 错误的情况（这种错误表明发生了通常会阻止回写的故障），接着通过 `__filemap_fdatawait_range()` 等待操作完成（见清单 10-77）。

<!-- src: P0907-06 -->
这似乎多余，因为我们已经指定 `WB_SYNC_ALL`；不过，该标志只会在上文介绍的文件系统回写逻辑中导致等待回写。对于文件回写，我们必须自行等待，而这个标志只是向底层逻辑提供操作将同步进行的上下文。

<!-- src: P0907-07 -->
最后，该函数检查回写期间出现且已记录在 `struct address_space->flags` 字段中的错误。它通过 `filemap_check_errors()` 执行检查；此函数清除相应标志并报告相关错误，其中优先采用 `__filemap_fdatawrite_range()` 直接返回的错误。

<!-- src: P0907-08 -->
接着在清单 10-72 中考察 `filemap_fdatawait()`。

<!-- src: P0907-09; Listing 10-72; exact source code -->
```text
41  static inline int filemap_fdatawait(struct address_space *mapping)
42  {
43          return filemap_fdatawait_range(mapping, 0, LLONG_MAX);
44  }
```

<!-- src: P0907-10 -->
清单 10-72：`include/linux/pagemap.h`：`filemap_fdatawait()`

<!-- src: P0907-11 -->
该函数将操作交给 `filemap_fdatawait_range()`，指定等待整个文件的回写完成。后者见清单 10-73。

<!-- src: P0907-12; Listing 10-73 begins; exact source code -->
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

<!-- page: 908 -->

<!-- src: P0908-01; Listing 10-73 continued; exact source code -->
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
```

<!-- src: P0908-02 -->
清单 10-73：`mm/filemap.c`：`filemap_fdatawait_range()`

<!-- src: P0908-03 -->
该函数将主要工作交给 `__filemap_fdatawait_range()`（见清单 10-77），随后运行 `filemap_check_errors()`，取得附着在 `struct address_space` 对象上的所有错误。

<!-- src: P0908-04 -->
最后，考察清单 10-74 中的 `file_write_and_wait_range()`。

<!-- src: P0908-05; Listing 10-74 begins; exact source code -->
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

<!-- page: 909 -->

<!-- src: P0909-01; Listing 10-74 continued; exact source code -->
782          return err;
783  }
```

<!-- src: P0909-02 -->
清单 10-74：`mm/filemap.c`：`file_write_and_wait_range()`

<!-- src: P0909-03 -->
该函数与上文清单 10-71 中的 `filemap_write_and_wait_range()` 类似，分别将写入与等待交给 `__filemap_fdatawrite_range()`（见清单 10-75）和 `__filemap_fdatawait_range()`（见清单 10-77）。但一个关键区别是，这里调用 `file_check_and_advance_wb_err()`，而非 `filemap_check_errors()`。这会以 `struct file` 为粒度跟踪上一次写入错误。为简明起见，我们不细究这部分逻辑。

<!-- src: P0909-04 -->
现在已经考察了到达 `__filemap_fdatawrite_range()` 和 `__filemap_fdatawait_range()` 的主要方式，下面详细研究这两个函数。

<!-- src: P0909-05 -->
先看清单 10-75 中的 `__filemap_fdatawrite_range()`。

<!-- src: P0909-06; Listing 10-75; exact source code -->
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
```

<!-- src: P0909-07 -->
清单 10-75：`mm/filemap.c`：`__filemap_fdatawrite_range()`

<!-- page: 910 -->

<!-- src: P0910-01 -->
该函数建立一个用于回写的 `struct writeback_control` 对象，将其传给 `filemap_fdatawrite_wbc()` 执行回写，如清单 10-76 所示。

<!-- src: P0910-02; Listing 10-76; exact source code -->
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
```

<!-- src: P0910-03 -->
清单 10-76：`mm/filemap.c`：`filemap_fdatawrite_wbc()`

<!-- src: P0910-04 -->
该函数首先通过 `mapping_can_writeback()` 检查映射的页缓存中是否有页，并用 `mapping_tagged()` 检查是否有页被标脏。只要任一条件不成立，就表明没有回写工作可做，因此直接返回。

<!-- src: P0910-05 -->
否则，它在核心回写函数 `do_writepages()`（见清单 10-23）前后分别调用 `wbc_attach_fdatawrite_inode()` 和 `wbc_detach_inode()`，执行与回写 cgroup 有关的逻辑。

<!-- src: P0910-06 -->
cgroup 回写逻辑超出了本书范围；核心回写逻辑已在第 10.10 节详细介绍。

<!-- src: P0910-07 -->
现在考察清单 10-77 中的核心函数 `__filemap_fdatawait_range()`。

<!-- src: P0910-08; Listing 10-77 begins; exact source code -->
```text
501  static void __filemap_fdatawait_range(struct address_space *mapping,
502                                       loff_t start_byte, loff_t end_byte)
503  {
504          pgoff_t index = start_byte >> PAGE_SHIFT;
505          pgoff_t end = end_byte >> PAGE_SHIFT;
506          struct pagevec pvec;

<!-- page: 911 -->

<!-- src: P0911-01; Listing 10-77 continued; exact source code -->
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
```

<!-- src: P0911-02 -->
清单 10-77：`mm/filemap.c`：`__filemap_fdatawait_range()`

<!-- src: P0911-03 -->
该函数每次迭代处理一批带有 `PAGECACHE_TAG_WRITEBACK` 标记的页簇（它使用的是旧式页簇批次形式 `struct pagevec`。其行为与第 11.7 节所述的页簇批次相同）。

<!-- src: P0911-04 -->
它通过 `pagevec_lookup_range_tag()`（后者又调用 `find_get_pages_range_tag()`）获取带有 `PAGECACHE_TAG_WRITEBACK` 标记、也就是正在回写的页簇，再通过 `wait_on_page_writeback()` 等待回写完成。

<!-- src: P0911-05 -->
`wait_on_page_writeback()` 封装了 `folio_wait_writeback()`；我们在第 9.11 节和清单 9-146 中考察过后者。这使进程睡眠，直到每个页簇的回写标志被清除，表示该页簇已经写回。

<!-- src: P0911-06 -->
每次等待结束后，如果页簇曾通过 `PG_error` 标志被标记为出错，就使用 `ClearPageError()` 清除该标志。

<!-- src: P0911-07 -->
每处理完一批，就通过 `pagevec_release()` 释放它；实时内核调度模式还可以借助 `cond_resched()` 重新调度（这超出了本书范围）。

<!-- src: P0911-08 -->
最终结果是：按要求等待所有正在写回磁盘的页簇。

<!-- page: 912 -->

<!-- src: P0912-01 -->
## 10.14 脏页写入限速

<!-- src: P0912-02 -->
在进行回写的过程中，务必确保系统不会被大量回写请求压垮，以致系统不稳定。

<!-- src: P0912-03 -->
在这种情况下，交换空间等关键功能可能陷入阻塞，使计算机甚至无法正常工作。

<!-- src: P0912-04 -->
此外，如果脏页数量达到使页缓存状态与其所缓存的磁盘状态明显不一致的程度，而回写又无法迅速解决这一问题，数据损坏的风险便会急剧增加。

<!-- src: P0912-05 -->
正常情况下不必施加限制：页可以照常被标脏，然后写回。但当脏页达到一定数量时，内核就必须采取措施减轻这种局面。

<!-- src: P0912-06 -->
这主要通过可调参数 `vm.dirty_background_ratio`（或 `vm.dirty_background_bytes`）和 `vm.dirty_ratio`（或 `vm.dirty_bytes`）来调节。

<!-- src: P0912-07 -->
这些参数指定系统可积累的脏页上限；其中 ratio 值表示“可标脏”内存（即可能被标脏的内存）的比例。达到相应限度后，内核会采取特定行动：

<!-- src: P0912-08 -->
- **后台脏页限制** `vm.dirty_background_ratio`（或以 `vm.dirty_background_bytes` 表示）决定了何时由内核启动回写，以处理页缓存状态与磁盘状态已显著不一致的问题。顾名思义，回写在后台进行，使用第 10.11 节介绍的文件系统回写。默认采用 `vm.dirty_background_ratio`，值为可标脏内存的 10%。

<!-- src: P0912-09 -->
- **前台脏页限制** `vm.dirty_ratio`（或 `vm.dirty_bytes`）规定一个硬性上限。达到此限度时，向块设备写入的进程在标脏页时会阻塞，直到回写确保脏页比例重新降到阈值以下。默认采用 `vm.dirty_ratio`，值为可标脏内存的 20%。

<!-- src: P0912-10 -->
然而，这还不是全貌。在两个限制之间，必须根据每个块设备的带宽使用水平限制页的标脏速度，主动避免最坏情况，即全局脏页数量达到硬性上限。

<!-- src: P0912-11 -->
还需注意，因脏页写入限速而实际发生的回写全部由后台回写执行；限速只是让需要受限的进程“暂停”，从而将标脏速率保持在可接受的水平。

<!-- src: P0912-12 -->
为管理回写而启动后台回写、阻塞进程的整个过程，称为脏页写入限速。

<!-- src: P0912-13a -->
我们将详细考察其工作方式。但在此之前，先看上述可调参数的比例形式究竟是相对于什么量而言的：

<!-- page: 913 -->

<!-- src: P0913-01b -->
它就是所谓的全局（即整个系统的）可标脏页数。

<!-- src: P0913-02 -->
这一数值由 `global_dirtyable_memory()` 函数计算，如清单 10-78 所示（省略超出讨论范围的 32 位系统高端内存逻辑）。

<!-- src: P0913-03; Listing 10-78; exact source code -->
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
```

<!-- src: P0913-04 -->
清单 10-78：`mm/page-writeback.c`：`global_dirtyable_memory()`

<!-- src: P0913-05 -->
该函数利用内核统计数据确定系统有多少空闲页，因为每个空闲页最终都可能被映射到页缓存条目并变脏。它将此数量与文件页总数相加，再减去全局的 `totalreserve_pages` 计数；后者由所有内存区的高水位线与最坏情况下的低端内存预留量之和构成（计算方法详见第 2.4.2 节）。

<!-- src: P0913-06 -->
实现脏页写入限速的方法，是在每次页缓存对象被标脏时调用 `balance_dirty_pages_ratelimited()`；我们将在清单 10-79 中考察该函数。

<!-- src: P0913-07 -->
任何将页缓存条目标脏的函数都应在标脏之后调用它。因此，许多文件系统专用函数都会调用它，通用写入功能也会调用：具体包括文件写入脏数据跟踪中的 `generic_perform_write()`（见第 10.12 节和清单 10-11），以及内存映射缺页处理中的 `fault_dirty_shared_page()`（见第 6.9 节清单 6-40）。

<!-- src: P0913-08; Listing 10-79 begins; exact source code -->
```text
1937 /**
1938   * balance_dirty_pages_ratelimited - balance dirty memory state.

<!-- page: 914 -->

<!-- src: P0914-01; Listing 10-79 continued; exact source code -->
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
```

<!-- src: P0914-02 -->
清单 10-79：`mm/page-writeback.c`：`balance_dirty_pages_ratelimited()`

<!-- src: P0914-03 -->
它又调用 `balance_dirty_pages_ratelimited_flags()`，我们将在下文清单 10-81 中考察。先来从概念上了解脏页平衡如何工作。

<!-- src: P0914-04 -->
最终目标是防止系统脏页数超过全部“可标脏”页的一定比例（`vm.dirty_ratio`），或超过明确指定的字节数（`vm.dirty_bytes`）。

<!-- src: P0914-05 -->
但具体如何实现很重要。最不合理的做法是等到系统触及全局脏页上限，才让所有标脏页的线程睡眠，直到回写使脏页数降回上限以下。

<!-- src: P0914-06 -->
设想一个线程向低速介质写入，写入速率超过该介质的回写能力。如果内核让面向所有块设备的全部回写都阻塞，直到脏页数降到上限以下，就会使所有写入线程停滞，直至该低速介质上的数据全部写出，导致系统不稳定。

<!-- src: P0914-07 -->
在这种情形下，等待多久也难以确定；判断错误甚至可能使系统完全锁死。

<!-- src: P0914-08 -->
因此，这种做法显然不合理；但过早限制线程同样不合理：如果脏页数尚未达到脏页阈值，让任何线程在标脏页时无谓地睡眠，只会造成浪费。

<!-- src: P0914-09 -->
**注意** 为避免反复写出 `vm.dirty_background_ratio` 或 `vm.dirty_background_bytes`、`vm.dirty_ratio` 或 `vm.dirty_bytes`，下文将分别简称为“后台阈值”和“脏页阈值”。

<!-- src: P0914-10 -->
因此，必须找到更好的方案。归根结底，内核对付脏页过多的手段是让线程睡眠，使它们无法继续标脏页。所有脏页写入限速逻辑都力图以合理方式做到这一点，具体如下：

<!-- page: 915 -->

<!-- src: P0915-01 -->
- **更早限制线程** 不要只在到达脏页阈值时才让线程睡眠，而要在到达该上限前就开始这样做，以避免不必要的长时间停顿。

<!-- src: P0915-02 -->
- **将标脏划分为不同范围** 设定两个可进行标脏的“范围”：在自由运行范围，所有标脏线程都无需睡眠；在全局脏页控制范围，线程要睡眠适当时长，直至脏页阈值。

<!-- src: P0915-03 -->
- **跟踪回写带宽** 为确定应让线程暂停到何种程度，要跟踪每个 `struct bdi_writeback` 的写入带宽，即平均每秒写回多少脏页，记录在 `struct bdi_writeback->avg_write_bandwidth` 中。

<!-- src: P0915-04 -->
- **根据标脏速率调整线程限速** 线程对脏页数量的贡献程度等于其上次暂停以来标脏的页数，因此用这一指标为每个线程调整限速程度。

<!-- src: P0915-05 -->
- **跟踪每个线程标脏的页数** 要这样调整线程限速，就必须跟踪各线程标脏了多少页。`struct task_struct->nr_dirtied` 负责计数，记录自 `struct task_struct->dirty_paused_when` 处上次由 `balance_dirty_pages()` 检查以来的标脏页数（我们将在下文清单 10-97 中考察该函数）。

<!-- src: P0915-06 -->
- **建立每块设备、每线程的标脏速率上限** 理想情况下，每个线程的标脏速率应限制为回写带宽除以写入线程数。然而，任何时刻正在回写的线程数无法精确确定，而且变化可能极大；但可以推导出这个值。所确定的标脏速率存入 `struct bdi_writeback->dirty_ratelimit`。

<!-- src: P0915-07 -->
- **设定全局脏页数的理想设定点** 我们希望在让线程睡眠过久与触及脏页阈值之间取得平衡。因此，当标脏速率超过回写带宽时，选择两者之间的中点，作为力求维持的全局脏页数设定点。

<!-- src: P0915-08 -->
- **平滑调整标脏速率上限以维持设定点** 对线程暂停程度进行“平滑”至关重要；这是通过平滑调整 `struct bdi_writeback->dirty_ratelimit` 的速度来实现的。具体方法是按位置比率缩放每线程标脏速率；这一系数范围为 0 至 2，经过调整会最终收敛到 1。届时，脏页数将等于设定点。

<!-- src: P0915-09 -->
- **按与标脏速率的距离调整线程暂停时间** 确定经过平滑处理的每线程、每块设备目标标脏速率后，即可据此调整暂停时间，让各线程暂停较短或较长时间，使标脏速率趋向设定点。

<!-- page: 916 -->

<!-- src: P0916-01 -->
- **维持线程暂停时间的最小值和最大值** 为避免暂停太短而对标脏速率没有实质影响，或太长而使线程无响应，使用 `wb_min_pause()` 和 `wb_max_pause()` 维持暂停时间的最小值和最大值（上限为硬编码的 `MAX_PAUSE`，即 200 ms）。

<!-- src: P0916-02 -->
从自由运行范围进入全局脏页控制范围的转换点由 `dirty_freerun_ceiling()` 决定；我们在清单 10-80 中考察该函数。它将转换点设为后台阈值与脏页阈值的中点。

<!-- src: P0916-03; Listing 10-80; exact source code -->
```text
701  static unsigned long dirty_freerun_ceiling(unsigned long thresh,
702                                             unsigned long bg_thresh)
703  {
704          return (thresh + bg_thresh) / 2;
705  }
```

<!-- src: P0916-04 -->
清单 10-80：`mm/page-writeback.c`：`dirty_freerun_ceiling()`

<!-- src: P0916-05 -->
这一实现使大量标脏时的过程如图 10-13 所示。

<!-- src: P0916-06 -->
![图 10-13：脏页写入限速示例](../images/page-0916-vector-snapshot.png)

<!-- src: P0916-07 -->
图 10-13：脏页写入限速示例

<!-- src: P0916-08 -->
这里，标脏线程首先使脏页数量急剧增加；到达后台阈值时，回写开始降低增长速度。然而，这还不足以遏制页被标脏的速率，因此脏页数继续越过自由运行上限；随后线程开始被减速，最终围绕设定点建立平衡。

<!-- page: 917 -->

<!-- src: P0917-01 -->
## 10.15 限频的脏页写入限速

<!-- src: P0917-02 -->
执行这种平衡操作的成本相对较高，即使最终无需采取行动也是如此。因此，除执行平衡外，我们还要限制平衡操作本身的频率。这可以从清单 10-81 中的 `balance_dirty_pages_ratelimited_flags()` 看出。

<!-- src: P0917-03; Listing 10-81 begins; exact source code -->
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

<!-- page: 918 -->

<!-- src: P0918-01; Listing 10-81 continued; exact source code -->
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
```

<!-- src: P0918-02 -->
清单 10-81：`mm/page-writeback.c`：`balance_dirty_pages_ratelimited_flags()`

<!-- src: P0918-03 -->
首先检查底层块设备是否具备回写能力。若不具备，就无事可做。接着取得与该映射关联的 `struct bdi_writeback` 对象。这里的逻辑专用于回写 cgroup，超出了本书范围。

<!-- src: P0918-04 -->
然后检查该线程和该 CPU 上一次脏页限速操作所关联的状态。

<!-- src: P0918-05 -->
查询当前进程的 `struct task_struct->nr_dirtied_pause` 字段；它表示在调用 `balance_dirty_pages()` 中实际的脏页限速逻辑之前（见清单 10-97），允许标脏多少页。

<!-- src: P0918-06 -->
该值由 `balance_dirty_pages()` 设置：如果脏页数仍处于自由运行范围，就使用从 `dirty_poll_interval()` 得到的值（见清单 10-91；它可能相对较大）；否则使用在达到最短暂停间隔前会被标脏的页数，该数由 `wb_min_pause()` 确定（见清单 10-96），通常相对较小，因为低于这个间隔时尝试平衡脏页毫无意义。

<!-- page: 919 -->

<!-- src: P0919-01 -->
如果先前已经超过脏页阈值（由 `struct bdi_writeback->dirty_exceeded` 判定），则把这个值限制在硬编码上限，即 32 KiB 数据（页大小为 4 KiB 时为 8 页），以更早触发脏页限速，确保迅速控制局面。

<!-- src: P0919-02 -->
之后，仔细检查该 CPU 已标脏的页数（使用每 CPU 的静态值 `bdp_ratelimits`）是否超过速率上限，前提是当前进程的脏页数还未超过该上限。

<!-- src: P0919-03 -->
这项检查针对硬编码的 `ratelimit_pages` 值（设为 32 页），规定每个 CPU 的脏页数上限；超过后必须调用 `balance_dirty_pages()` 执行脏页限速。

<!-- src: P0919-04 -->
其目的是避免大量进程在自由运行区间内同时标脏页，使 `struct task_struct->nr_dirtied_pause` 取值相对较大；它们合在一起标脏的页数可能使系统越过脏页阈值，或至少延迟恢复控制。

<!-- src: P0919-05 -->
因此，不论进程数量多少，都通过这项每 CPU 检查，为触发脏页限速前可标脏的页数设定硬性上限。

<!-- src: P0919-06 -->
如果确实出现这一边界情况，就将 `ratelimit` 设为零；于是后续比较 `struct task_struct->nr_dirtied` 与 `ratelimit` 时，总会触发平衡操作。

<!-- src: P0919-07 -->
各 CPU 的 `bdp_ratelimits` 值在 `folio_account_dirtied()` 将页簇标脏时更新；各进程的 `struct task_struct->nr_dirtied` 也在此更新。

<!-- src: P0919-08 -->
接着处理另一种边界情况：有些进程在脏页限速尚未来得及计入该进程的 `struct task_struct->nr_dirtied` 时就退出了，需要补计它们标脏的页数。

<!-- src: P0919-09 -->
线程在 `do_exit()` 中退出时，会更新每 CPU 的 `dirty_throttle_leaks` 值，累积“剩余”的 `nr_dirtied` 值。

<!-- src: P0919-10 -->
随后直接将该值加到当前线程的 `struct task_struct->nr_dirtied`，确保线程受到正确的限速调整。

<!-- src: P0919-11 -->
此机制专为避免一种最坏情况而设：许多进程退出时，其 `struct task_struct->nr_dirtied` 已接近、但尚未等于 `struct task_struct->nr_dirtied_pause`；若无补计，脏页限速的执行可能显著延迟。

<!-- src: P0919-12 -->
最后进行核心检查：线程的 `struct task_struct->nr_dirtied` 是否达到或超过所确定的速率上限。若是，就调用 `balance_dirty_pages()`（见清单 10-97）执行脏页限速。

<!-- page: 920 -->

<!-- src: P0920-01 -->
稍后我们将考察 `balance_dirty_pages()`；在此之前，先看脏页限速逻辑使用的各项统计数据，以及它们如何更新。

<!-- src: P0920-02 -->
所需的关键参数是已标脏和已写出的页数，以及页被标脏和写出的速率。对于线程，还要跟踪自上次让线程暂停以来标脏的页数，以及何时再次按线程评估同一情况。

<!-- src: P0920-03 -->
## 10.16 脏页限速统计数据

<!-- src: P0920-04 -->
下面逐一考察经常更新的字段：

<!-- src: P0920-05 -->
- `struct bdi_writeback->stats[WB_DIRTIED]`：衡量在此 `struct bdi_writeback` 下被标脏的页簇数。它使用 `struct percpu_counter` 跟踪此参数；页簇被标脏时，`folio_account_dirtied()` 中的 `wb_stat_mod()` 将每 CPU 的值按每批 `WB_STAT_BATCH` 个页簇累加，而 `folio_account_dirtied()` 由 `__folio_mark_dirty()` 调用（见第 10.1 节清单 10-1）。如果文件系统拒绝将页簇标脏，`folio_account_redirty()` 还会减少此值；不过这超出了本书讨论范围。

<!-- src: P0920-06 -->
- `struct bdi_writeback->stats[WB_WRITTEN]`：衡量在此 `struct bdi_writeback` 下写回的页簇数。回写完成时，`__folio_end_writeback()` 调用 `__wb_writeout_add()` 更新此值（见第 10.10 节清单 10-29）。与 `WB_DIRTIED` 一样，`WB_WRITTEN` 也采用相同的每 CPU 批量处理逻辑。

<!-- src: P0920-07 -->
- `struct bdi_writeback->dirtied_stamp`：在记录 `written_stamp` 的同时，于 `bw_time_stamp` 所示时刻取得的 `stats[WB_DIRTIED]` 副本，因此两个值可以配合使用。这由 `__wb_update_bandwidth()` 完成（若回写进入空闲状态，则由 `wb_bandwidth_estimate_start()` 完成）。`__wb_update_bandwidth()` 既按 `BANDWIDTH_INTERVAL`（200 ms）的间隔定期调用，也由 `balance_dirty_pages()` 和 `do_writepages()` 在实际情况可能发生变化的时点调用。

<!-- src: P0920-08 -->
- `struct bdi_writeback->written_stamp`：`stats[WB_WRITTEN]` 的副本，在 `__wb_update_bandwidth()` 或 `wb_bandwidth_estimate_start()` 中与 `stats[WB_DIRTIED]` 一起更新。

<!-- src: P0920-09 -->
- `struct bdi_writeback->bw_time_stamp`：上一次执行 `__wb_update_bandwidth()` 或 `wb_bandwidth_estimate_start()` 的时间。

<!-- src: P0920-10 -->
- `struct bdi_writeback->write_bandwidth`：此 `struct bdi_writeback` 每秒写出的页数。由 `__wb_update_bandwidth()` 调用 `wb_update_write_bandwidth()` 更新。

<!-- src: P0920-11 -->
- `struct bdi_writeback->avg_write_bandwidth`：由 `write_bandwidth` 得出的平滑平均值，用于消除写入带宽数值的短期波动。

<!-- page: 921 -->

<!-- src: P0921-01 -->
- `struct bdi_writeback->balanced_dirty_ratelimit`：此 `struct bdi_writeback` 的每线程、每秒可标脏页数上限。它在 `__wb_update_bandwidth()` 调用的 `wb_update_dirty_ratelimit()` 中更新，但关键是只有指定 `update_ratelimit` 参数时才更新；定期带宽更新不会指定它，只有 `balance_dirty_pages()` 即将使用此速率上限做脏页限速决策时才会指定。该值用位置比率系数进行缩放，以实现合理的脏页限速；稍后我们会讨论细节。

<!-- src: P0921-02 -->
- `struct bdi_writeback->dirty_ratelimit`：在逻辑上等同于 `balanced_dirty_ratelimit`，但以小步幅更新，从而得到方差较低、经平滑处理的平均标脏速率上限。

<!-- src: P0921-03 -->
- `struct bdi_writeback->bw_dwork`：提供带宽更新工作队列的 `struct delayed_work` 对象。如上所述，带宽最终在 `__wb_update_bandwidth()` 中更新，工作队列通过定期调用 `wb_update_bandwidth_workfn()` 来执行。回写完成时，`__folio_end_writeback()` 调用 `wb_inode_writeback_end()`，由后者安排工作队列在 `BANDWIDTH_INTERVAL`（200 ms）后运行，从而更新带宽（关键是并不更新标脏速率上限；见第 10.10 节清单 10-29）。因此，只有实际发生写入时才会调用它。

<!-- src: P0921-04 -->
- `struct bdi_writeback->completions`：记录此 `struct bdi_writeback` 已成功完成回写的页数。其存储方式便于计算该值占总体回写完成速率的比例。回写完成时，`__folio_end_writeback()` 经 `__wb_writeout_add()` 调用 `wb_domain_writeout_add()`，由后者更新此值（见第 10.10 节清单 10-29）。

<!-- src: P0921-05 -->
- `struct wb_domain->completions`：`struct wb_domain` 对象描述一个回写域。本书只考虑全局域（其他域仅与超出本书范围的 cgroup 介导回写有关），它保存在全局变量 `global_wb_domain` 中。其 `completions` 字段相当于系统范围的 `struct bdi_writeback->completions`，以类似方式存储，并在 `wb_domain_writeout_add()` 中的完全相同位置更新。

<!-- src: P0921-06 -->
- `struct task_struct->nr_dirtied`：自上次因脏页限速暂停线程以来标脏的页数。页簇被标脏时，由 `__folio_mark_dirty()` 调用的 `folio_account_dirtied()` 更新此值（见第 10.1 节清单 10-1）。若文件系统拒绝将页簇标脏，`folio_account_redirty()` 也会减少该值。线程在 `balance_dirty_pages()` 中暂停时，它重置为零。

<!-- src: P0921-07 -->
- `struct task_struct->dirty_paused_when`：表示线程上次被暂停（或获准自由运行）的时间戳。

<!-- page: 922 -->

<!-- src: P0922-01 -->
- `struct task_struct->nr_dirtied_pause`：在 `balance_dirty_pages()` 中对该线程施加脏页限速之前，线程必须标脏的页数。如果线程曾暂停，则按最短暂停时间确定；如果线程处于自由运行状态，则由 `dirty_poll_interval()` 确定（见清单 ??）。

<!-- src: P0922-02 -->
## 10.17 带宽更新

<!-- src: P0922-03 -->
下面考察刚才提到的函数，从 `__wb_update_bandwidth()` 中的带宽更新开始；我们将在清单 10-82 中探讨它（省略超出范围的 cgroup 回写逻辑）。

<!-- src: P0922-04; Listing 10-82; exact source code -->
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
```

<!-- src: P0922-05 -->
清单 10-82：`mm/page-writeback.c`：`__wb_update_bandwidth()`

<!-- page: 923 -->

<!-- src: P0923-01 -->
该函数用 `struct dirty_throttle_control` 对象传递状态（脏页限速的其他地方也这样使用）。我们只关注所谓的 `gdtc`，它表示全局脏页限速控制；`mdtc` 则表示超出本书范围的 cgroup 回写脏页限速控制。

<!-- src: P0923-02 -->
稍后将在清单 10-84 考察这一类型。目前只需看到，它被传给所调用的函数，而我们从它的 `wb` 字段取得对应的 `struct bdi_writeback` 对象。

<!-- src: P0923-03 -->
函数算出上次更新带宽以来经过的时间；若结果为零，就将其设为一，以免后续除以零。

<!-- src: P0923-04 -->
`dirtied` 和 `written` 值来自上文所述的 `struct bdi_writeback->stats`。

<!-- src: P0923-05 -->
如果 `balance_dirty_pages()` 调用该函数时设置了 `update_ratelimit`，就通过 `wb_update_dirty_ratelimit()` 更新 `struct bdi_writeback` 对象的脏页上限（见清单 10-92）。还会通过 `domain_update_dirty_limit()` 更新全局 `struct wb_domain` 的脏页上限，不过这主要只与 cgroup 回写有关，因此不详细讨论。

<!-- src: P0923-06 -->
最后，总会通过 `wb_update_write_bandwidth()` 更新 `struct bdi_writeback` 的写入带宽统计数据（见清单 10-85），并设置 `struct bdi_writeback->dirtied_stamp`、`written_stamp` 和 `bw_time_stamp`。

<!-- src: P0923-07 -->
该函数按 `BANDWIDTH_INTERVAL`（200 ms）间隔定期调用时，是通过 `wb_update_bandwidth()` 进行的；我们在清单 10-83 中考察它。

<!-- src: P0923-08; Listing 10-83; exact source code -->
```text
1373 void wb_update_bandwidth(struct bdi_writeback *wb)
1374 {
1375          struct dirty_throttle_control gdtc = { GDTC_INIT(wb) };
1376
1377          __wb_update_bandwidth(&gdtc, NULL, false);
1378 }
```

<!-- src: P0923-09 -->
清单 10-83：`mm/page-writeback.c`：`wb_update_bandwidth()`

<!-- src: P0923-10 -->
关键在于，它用 `GDTC_INIT()` 初始化一个局部 `struct dirty_throttle_control` 对象，将其 `wb` 字段设为相应的 `struct bdi_writeback` 对象，再传给 `__wb_update_bandwidth()`。

<!-- src: P0923-11 -->
现在回到 `struct dirty_throttle_control` 类型，在清单 10-84 中考察它，并省略超出范围的 cgroup 回写字段。

<!-- src: P0923-12; Listing 10-84 begins; exact source code -->
```text
122  /* consolidated parameters for balance_dirty_pages() and its subroutines */
123  struct dirty_throttle_control {
...
128          struct bdi_writeback    *wb;
129          struct fprop_local_percpu *wb_completions;
130
131          unsigned long           avail;          /* dirtyable */
132          unsigned long           dirty;          /* file_dirty + write + nfs */

<!-- page: 924 -->

<!-- src: P0924-01; Listing 10-84 continued; exact source code -->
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
```

<!-- src: P0924-02 -->
清单 10-84：`mm/page-writeback.c`：`struct dirty_throttle_control`

<!-- src: P0924-03 -->
每当在需要引用 `struct bdi_writeback` 的场合使用此对象时，调用函数都会在 `wb` 字段中设置该对象，并将 `wb_completions` 设为 `struct bdi_writeback->completions` 字段。

<!-- src: P0924-04 -->
`avail` 字段表示由 `global_dirtyable_memory()` 算出的可标脏页总数（见清单 10-78）；`dirty` 字段设为全局脏页数与正在回写的页数之和。

<!-- src: P0924-05 -->
`thresh` 和 `bg_thresh` 分别在 `domain_dirty_limits()` 中设为系统的脏页阈值和后台脏页阈值。

<!-- src: P0924-06 -->
特定于 `struct bdi_writeback` 的 `wb_dirty` 值在 `wb_dirty_limits()` 中设置（见清单 10-89），`wb_thresh` 和 `wb_bg_thresh` 也一并设置。

<!-- src: P0924-07 -->
最后，`pos_ratio` 字段指定位置比率系数；它是脏页限速机制的一部分，经过精心计算，在 `wb_position_ratio()` 中设置（见清单 10-86），我们稍后会考察。

<!-- src: P0924-08 -->
一般来说，对 `struct dirty_throttle_control` 对象所做的更改，最终由核心脏页限速函数 `balance_dirty_pages()` 调用触发（见清单 10-97）。

<!-- src: P0924-09 -->
回到 `__wb_update_bandwidth()`（见清单 10-82），先考察清单 10-85 中 `wb_update_write_bandwidth()` 执行的通用写入带宽更新逻辑。

<!-- src: P0924-10; Listing 10-85 begins; exact source code -->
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

<!-- page: 925 -->

<!-- src: P0925-01; Listing 10-85 continued; exact source code -->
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
```

<!-- src: P0925-02 -->
清单 10-85：`mm/page-writeback.c`：`wb_update_write_bandwidth()`

<!-- src: P0925-03 -->
**注意** 从这里开始考察的脏页限速逻辑涉及一些相当精细的数学运算。我们不会过久纠缠于此，而是考察所研究函数的核心，同时展示其余部分，把更深入的数学细节留给读者自行研究。

<!-- src: P0925-04 -->
还需注意，在此函数及其他许多函数中，整数运算的实现方式经过仔细选择；例如这里通过 `roundup_pow_of_two()` 使用二的幂。为保持简明，我们不细究这些细节，而是着重说明数值最终代表什么。

<!-- page: 926 -->

<!-- src: P0926-01 -->
注意，传给该函数的 `written` 参数是 `struct bdi_writeback->stats[WB_WRITTEN]`。

<!-- src: P0926-02 -->
我们从它减去上次取得带宽时的数值，该数值保存在 `struct bdi_writeback->written_stamp` 中（调用函数 `__wb_update_bandwidth()` 将在本函数完成后更新该字段），从而得到上次更新带宽以来写出的页数。

<!-- src: P0926-03 -->
这里尝试在硬编码的三秒时间段上计算滚动平均值（函数中将数值乘以 `HZ`，是为了将它们转换为内核内部的时间单位 jiffies）。

<!-- src: P0926-04 -->
如果经过的时间超过该时段，就直接把写入带宽（以及经过平滑的平均写入带宽）设为 $\Delta\mathrm{written}/\mathrm{elapsed}$，并提前退出。否则，计算得到的写入带宽为 $\Delta\mathrm{written}/\mathrm{period}+\mathrm{old}\times(\mathrm{period}-\mathrm{elapsed})/\mathrm{period}$，从而在硬编码的三秒时间段上提供滚动平均值。

<!-- src: P0926-05 -->
从 `struct bdi_writeback->write_bandwidth` 得到此值后，还要与此前的平均值进行细致的平滑处理，再将结果赋给 `struct bdi_writeback->avg_write_bandwidth`。

<!-- src: P0926-06 -->
## 10.18 脏页位置控制比率

<!-- src: P0926-07 -->
在考察标脏速率的计算前，先回顾保存在 `struct dirty_throttle_control->pos_ratio` 中的脏页位置控制比率。其值由清单 10-86 中的 `wb_position_ratio()` 确定。

<!-- src: P0926-08 -->
如前所述，这是一个缩放标脏速率上限的系数，使每个线程在回写压力下趋向期望的设定点。它的最小值限制为零，最大值限制为二：如果标脏速率过低，就允许至多加倍；如果标脏速率高到足以压垮块设备，就可将其变成硬性上限。

<!-- src: P0926-09 -->
图 10-14 展示了这一数值预期如何维持。

<!-- page: 927 -->

<!-- src: P0927-01 -->
![图 10-14：脏页位置控制比率示例](../images/page-0927-vector-snapshot.png)

<!-- src: P0927-02 -->
图 10-14：脏页位置控制比率示例

<!-- src: P0927-03 -->
将此图与图 10-13 中预期产生的效果对比。目标是让位置比率保持为 1，仅当线程的标脏速率不同于按线程数缩放后的回写带宽时才改变它。

<!-- src: P0927-04 -->
脏页位置控制比率在 `wb_position_ratio()` 中确定，我们在清单 10-86 中考察该函数。为简明起见，省略块设备严格限制逻辑（由 `BDI_CAP_STRICTLIMIT` 指定）以及若干会使函数过长的注释。

<!-- src: P0927-05; Listing 10-86 begins; exact source code -->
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

<!-- page: 928 -->

<!-- src: P0928-01; Listing 10-86 continued; exact source code -->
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

<!-- page: 929 -->

<!-- src: P0929-01; Listing 10-86 continued; exact source code -->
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
```

<!-- src: P0929-02 -->
清单 10-86：`mm/page-writeback.c`：`wb_position_ratio()`

<!-- src: P0929-03 -->
这里不深入探讨数学细节，只对逻辑作几点简单观察。

<!-- src: P0929-04 -->
如果全局脏页数达到或超过 `limit` 指定的脏页阈值，就无须计算比率：将其设为零，以使进程暂停时间达到最大值。

<!-- src: P0929-05 -->
设定点取自由运行值与脏页阈值的中点；前者由 `dirty_freerun_ceiling()` 确定（见清单 10-80），后者由 `hard_dirty_limit()` 确定。由于 cgroup 回写超出本书范围，这里只考虑后者等于全局脏页阈值的情形。

<!-- src: P0929-06 -->
`dirty_freerun_ceiling()` 将自由运行范围的起点设为后台阈值和脏页阈值的中点；因此，设定点又是这个值与脏页阈值之间的中点。

<!-- src: P0929-07 -->
默认的 `vm.dirty_background_ratio` 是可标脏内存的 10%，`vm.dirty_ratio` 是 20%。因此默认情况下，自由运行（即不尝试限制标脏速率）适用于最多 15% 的可标脏内存，设定点则为 17.5%。

<!-- src: P0929-08 -->
虽然不研究具体数学推导，但清单 10-87 中的 `pos_ratio_polynom()` 值得一看。

<!-- src: P0929-09; Listing 10-87 begins; exact source code -->
```text
783  /*
784   *                           setpoint - dirty 3
785   *        f(dirty) := 1.0 + (----------------)
786   *                           limit - setpoint
787   *
788   * it's a 3rd order polynomial that subjects to
789   *

<!-- page: 930 -->

<!-- src: P0930-01; Listing 10-87 continued; exact source code -->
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
```

<!-- src: P0930-02 -->
清单 10-87：`mm/page-writeback.c`：`pos_ratio_polynom()`

<!-- src: P0930-03 -->
关键是，为了让计算使用整数（内核无法合理地执行浮点运算），这里对数值的长度作了处理。由于这一比率不可避免地是线程标脏速率的浮点乘数，为解决这个问题，计算时先按 `RATELIMIT_CALC_SHIFT`（10 位）移位，完成后再移回。

<!-- src: P0930-04 -->
该函数按 $1+\left(\frac{\mathrm{setpoint}-\mathrm{dirty}}{\mathrm{limit}-\mathrm{setpoint}}\right)^3$ 计算比率，其中 `dirty` 是脏页总数，`limit` 是脏页阈值。

<!-- src: P0930-05 -->
函数明确将结果限制在零到二之间，与该值所要求的范围一致。

<!-- src: P0930-06 -->
这个比率表示脏页数与设定点的偏离程度，以全局脏页控制范围中设定点至脏页阈值这一段为参照；偏离量相对较小时，比率较高，偏离量相对较大时则较低。

<!-- src: P0930-07 -->
若脏页数超过设定点，公式的第二项为负，标脏速率因而被调低；否则第二项为正，脏页限速的允许速率因而被调高。

<!-- src: P0930-08 -->
回到上文清单 10-86 的 `wb_position_ratio()`：取得全局 `pos_ratio` 后，还必须考虑特定于 `struct bdi_writeback` 的脏页阈值 `struct dirty_throttle_control->wb_thresh` 与全局脏页阈值 `struct dirty_throttle_control->thresh` 的比例。

<!-- page: 931 -->

<!-- src: P0931-01 -->
因此，取得经过缩放的、特定于 `struct bdi_writeback` 的设定点 $\mathrm{wb\_setpoint}=\mathrm{setpoint}\times\frac{\mathrm{wb\_thresh}}{\mathrm{thresh}}$，再用它相应地缩放位置比率。

<!-- src: P0931-02 -->
这里也不深入研究该函数的数学细节，因为它们在某种程度上超出了本书范围。

<!-- src: P0931-03 -->
## 10.19 脏页限制

<!-- src: P0931-04 -->
既然已经考察了全局和特定于 `struct bdi_writeback` 的阈值，下面看看这些值如何计算。全局值在 `domain_dirty_limits()` 中计算，如清单 10-88 所示（省略超出范围的 cgroup 回写与跟踪逻辑）。

<!-- src: P0931-05; Listing 10-88 begins; exact source code -->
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

<!-- page: 932 -->

<!-- src: P0932-01; Listing 10-88 continued; exact source code -->
420          if (rt_task(tsk)) {
421                  bg_thresh += bg_thresh / 4 + global_wb_domain.dirty_limit /
32;
422                  thresh += thresh / 4 + global_wb_domain.dirty_limit / 32;
423           }
424          dtc->thresh = thresh;
425          dtc->bg_thresh = bg_thresh;
...
430  }
```

<!-- src: P0932-02 -->
清单 10-88：`mm/page-writeback.c`：`domain_dirty_limits()`

<!-- src: P0932-03 -->
该函数分别从全局变量 `vm_dirty_bytes`、`dirty_background_bytes`、`vm_dirty_ratio` 和 `dirty_background_ratio` 取得 `vm.dirty_bytes`、`vm.dirty_background_bytes`、`vm.dirty_ratio` 和 `vm.dirty_background_ratio`，存入 `bytes`、`bg_bytes`、`ratio` 和 `bg_ratio`。

<!-- src: P0932-04 -->
随后应用这些可调参数：若指定 `vm.dirty_bytes`，就将此值除以页大小并向上对齐，得到以页为单位的阈值。否则，若指定的是 `vm.dirty_ratio`，就将该比例乘以 `struct dirty_throttle_control->avail`（此前已根据清单 10-78 中 `global_dirtyable_memory()` 算出的可用、可标脏字节数设置），再除以页大小，得到存入 `thresh` 的阈值页数。

<!-- src: P0932-05 -->
后台阈值也采用相同过程，结果保存在 `bg_thresh` 中。

<!-- src: P0932-06 -->
最后，还要考虑后台阈值错误地高于脏页阈值的情况，这是不允许的。此时，作为合理折中，将后台阈值设为脏页阈值的一半。

<!-- src: P0932-07 -->
对具有实时优先级的线程有特殊处理，会提高两个阈值；之后将前述计算结果分别赋给 `domain_dirty_limits()` 的 `thresh` 和 `bg_thresh` 字段。

<!-- src: P0932-08 -->
特定于 `struct bdi_writeback` 的阈值在 `wb_dirty_limits()` 中确定；我们在清单 10-89 中探讨它。

<!-- src: P0932-09; Listing 10-89 begins; exact source code -->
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

<!-- page: 933 -->

<!-- src: P0933-01; Listing 10-89 continued; exact source code -->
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
```

<!-- src: P0933-02 -->
清单 10-89：`mm/page-writeback.c`：`wb_dirty_limits()`

<!-- src: P0933-03 -->
该函数将特定于 `struct bdi_writeback` 的脏页阈值计算交给 `__wb_calc_thresh()`，稍后将在清单 10-90 中考察它。随后，按全局后台阈值与全局脏页阈值的比例乘以 `wb_thresh`，直接算出对应的后台阈值 `struct dirty_throttle_control->wb_bg_thresh`。

<!-- src: P0933-04 -->
接着确定该 `struct bdi_writeback` 对象关联的脏页数量：将 `WB_RECLAIMABLE` 统计项中的已标脏页簇数，与 `WB_WRITEBACK` 中正在回写的页数相加，这与全局计算方式一致。

<!-- src: P0933-05 -->
如果阈值特别低，就要格外谨慎，不能接受这些统计项以 `WB_STAT_BATCH` 为增量更新时产生的批量误差（由 `wb_stat_error()` 指示）。此时使用 `wb_stat_sum()` 而不是 `wb_stat()`，强制求和每个 CPU 的值，而非采用通常按批次更新的数值。

<!-- page: 934 -->

<!-- src: P0934-01 -->
脏页数保存在 `struct dirty_throttle_control->wb_dirty` 中。现在考察清单 10-90 中实际计算每个 `struct bdi_writeback` 脏页阈值的 `__wb_calc_thresh()`。

<!-- src: P0934-02; Listing 10-90 begins; exact source code -->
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

<!-- page: 935 -->

<!-- src: P0935-01; Listing 10-90 continued; exact source code -->
768
769          wb_thresh += (thresh * wb_min_ratio) / 100;
770          if (wb_thresh > (thresh * wb_max_ratio) / 100)
771                  wb_thresh = thresh * wb_max_ratio / 100;
772
773          return wb_thresh;
774  }
```

<!-- src: P0935-02 -->
清单 10-90：`mm/page-writeback.c`：`__wb_calc_thresh()`

<!-- src: P0935-03 -->
该函数取得一个分数，表示 `struct dirty_throttle_control->wb_completions` 占 `struct wb_domain->completions` 的比例，并得到分子与分母。仍然不考虑 cgroup 逻辑，因此这里假设 `dtc_dom()` 返回表示整个系统统计数据的 `global_wb_domain`。

<!-- src: P0935-04 -->
根本上，特定于 `struct bdi_writeback` 的脏页阈值按 $\mathrm{wb\_thresh}=\mathrm{thresh}\times\frac{\mathrm{wb\_completions}}{\mathrm{completions}}$ 确定。其中 `thresh` 是系统范围的脏页阈值，`wb_completions` 是这个 `struct bdi_writeback` 完成回写的页数，而 `completions` 是整个系统完成回写的页数。

<!-- src: P0935-05 -->
该值还会按 `Documentation/ABI/testing/sysfs-class-bdi` 文档所述的 BDI 最小与最大比例 sysfs 可调参数修正。两个比例的默认值分别为 0% 和 100%；除非将它们指定为其他值，否则不会产生影响。

<!-- src: P0935-06 -->
## 10.20 脏页轮询间隔

<!-- src: P0935-07 -->
简要考察 `dirty_poll_interval()`：它确定自由运行线程的 `struct task_struct->nr_dirtied_pause` 值，如清单 10-91 所示。

<!-- src: P0935-08; Listing 10-91 begins; exact source code -->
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

<!-- page: 936 -->

<!-- src: P0936-01; Listing 10-91 continued; exact source code -->
1412          return 1;
1413 }
```

<!-- src: P0936-02 -->
清单 10-91：`mm/page-writeback.c`：`dirty_poll_interval()`

<!-- src: P0936-03 -->
该函数在轮询前允许标脏的页数取为 $2^{\operatorname{lg}(\mathrm{thresh}-\mathrm{dirty})/2}$，相当于 $\sqrt{\mathrm{thresh}-\mathrm{dirty}}$，但以整数计算形式限制这一数值。如果此时阈值不知何故超过脏页阈值，就将结果默认为 1，以促使脏页限速几乎立即发生。

<!-- src: P0936-04 -->
## 10.21 标脏速率上限

<!-- src: P0936-05 -->
至此，我们已考察脏页限速所依赖的大量参数如何取得。最后一类参数是标脏速率上限，它们在进行脏页限速时由 `wb_update_dirty_ratelimit()` 确定；我们在清单 10-92 中探讨该函数（省略超出范围的 BDI 严格限制模式、跟踪逻辑及一些多余注释）。

<!-- src: P0936-06; Listing 10-92 begins; exact source code -->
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

<!-- page: 937 -->

<!-- src: P0937-01; Listing 10-92 continued; exact source code -->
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

<!-- page: 938 -->

<!-- src: P0938-01 -->
```

<!-- src: P0938-02 -->
清单 10-92：`mm/page-writeback.c`：`wb_update_dirty_ratelimit()` 的基本计算

<!-- src: P0938-03 -->
先考察核心标脏速率逻辑。`balance_dirty_pages()` 设置 `update_ratelimit` 参数并调用 `__wb_update_bandwidth()`（见清单 10-82）；后者再调用此函数，此时 `struct dirty_throttle_control` 对象中的相应字段（包括 `struct bdi_writeback` 对象及其阈值）都已设置。

<!-- src: P0938-04 -->
先通过简单计算得到 `dirty_rate`，即 $(\mathrm{dirtied}-\mathrm{dirtied\_stamp})/\mathrm{elapsed}$。其中，`dirtied` 是 `__wb_update_bandwidth()` 中取得的 `struct bdi_writeback->stats[WB_DIRTIED]` 快照，`dirtied_stamp` 是此前的 `struct bdi_writeback->dirtied_stamp`，而 `elapsed` 是上次更新标脏速率以来经过的时间。因此，结果是自上次更新以来未经平滑处理的线性标脏速率。

<!-- src: P0938-05 -->
还需注意，计算中乘以全局值 `HZ`，将经过的时间从内核内部的 jiffies 单位转换为秒，使速率的单位成为每秒标脏页数。

<!-- src: P0938-06 -->
关键还在于，这是每个 `struct bdi_writeback` 的标脏速率，而非全局标脏速率。

<!-- src: P0938-07 -->
**注意** 这里我特意使用“线程”一词，以区别可能包含多个各自执行回写的线程的进程，与脏页限速实际施加于其上的运行线程（全局宏 `current` 也指向后者）。内核中没有进程抽象，而是由 `struct task_struct` 类型体现的任务抽象。每个任务对应的是线程粒度，而不是进程粒度。

<!-- src: P0938-08 -->
变量 `dirty_ratelimit` 设为 `struct bdi_writeback->dirty_ratelimit`，即此前的每线程标脏速率上限。

<!-- src: P0938-09 -->
取得该值后，将它乘以此前由 `wb_position_ratio()` 计算的位置比率（见清单 10-86），把结果存入 `task_ratelimit`，并加一以避免极小的速率上限。

<!-- src: P0938-10 -->
位置比率是用于调整标脏速率上限、使其收敛到设定点的修正系数，因此 `task_ratelimit` 表示目标每线程标脏速率。

<!-- src: P0938-11 -->
注意，这仍是此前的标脏速率，只是现在经过调整以趋向设定点；我们还需要以合理方式取得当前应施加于每个线程的标脏速率。

<!-- src: P0938-12 -->
这里需要作一个巧妙推断。理想情况下，达到设定点后，我们希望用足块设备提供的全部可用写入带宽（它可能随时间变化）。

<!-- src: P0938-13a -->
因此，若有 $N$ 个进程，平均写入带宽为 `write_bw`（取自 `struct bdi_writeback->avg_write_bandwidth`），目标就是将每线程标脏上限维持在 $\mathrm{write\_bw}/N$。问题是我们不知道 $N$，所以要推断：假设 `dirty_rate` 所表示的标脏速率正在达到这一目标，就可以推断……

<!-- page: 939 -->

<!-- src: P0939-01b -->
`dirty_rate = N × task_ratelimit`，因为每个正在回写的线程都会以这一速率上限运行。

<!-- src: P0939-02 -->
由于 `task_ratelimit` 已应用位置比率，随着这一系数调整标脏速率、达到稳定的设定点，这个假设会逐渐成为事实。

<!-- src: P0939-03 -->
因此，可以把新的、在线程之间取得平衡的标脏上限确定为 $\frac{\mathrm{task\_ratelimit}\times\mathrm{write\_bw}}{\mathrm{dirty\_rate}}$。

<!-- src: P0939-04 -->
既然推断出 `dirty_rate = N × task_ratelimit`（或者至少正在趋向这一关系），上述公式就化为 $\frac{\mathrm{task\_ratelimit}\times\mathrm{write\_bw}}{\mathrm{task\_ratelimit}\times N}=\frac{\mathrm{write\_bw}}{N}$。

<!-- src: P0939-05 -->
这样便使标脏速率上限与平均分配给每个线程的写入带宽相匹配，构成计算新标脏速率的核心。

<!-- src: P0939-06 -->
不过，还应维持该值的平滑版本，以降低它可能出现的大幅波动，方便进行否则可能方差很大的计算。因此，如清单 10-93 所示，还要采取一些措施。

<!-- src: P0939-07; Listing 10-93 begins; exact source code -->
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

<!-- page: 940 -->

<!-- src: P0940-01; Listing 10-93 continued; exact source code -->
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
```

<!-- src: P0940-02 -->
清单 10-93：`mm/page-writeback.c`：`wb_update_dirty_ratelimit()` 的细化处理

<!-- src: P0940-03 -->
为简明起见，这里也不深入研究数学细节，但可以看到函数如何逐步平滑调整 `dirty_ratelimit` 值。

<!-- src: P0940-04 -->
最后，清单 10-94 展示这些速率上限值如何输出。

<!-- src: P0940-05; Listing 10-94; exact source code -->
```text
1246          WRITE_ONCE(wb->dirty_ratelimit, max(dirty_ratelimit, 1UL));
1247          wb->balanced_dirty_ratelimit = balanced_dirty_ratelimit;
...
1328 }
```

<!-- src: P0940-06 -->
清单 10-94：`mm/page-writeback.c`：`wb_update_dirty_ratelimit()` 的结尾部分

<!-- src: P0940-07 -->
这里将未经平滑处理的均衡标脏速率 `balanced_dirty_ratelimit` 存入 `struct bdi_writeback->balanced_dirty_ratelimit`，将经过平滑的标脏速率 `dirty_ratelimit` 存入 `struct bdi_writeback->dirty_ratelimit`。

<!-- page: 941 -->

<!-- src: P0941-01 -->
## 10.22 最长与最短暂停时间

<!-- src: P0941-02 -->
为防止线程完全停住，也避免睡眠太久以至回写完全停止，我们指定任务的最长暂停时间。它由 `wb_max_pause()` 计算；我们在清单 ?? 中探讨该函数。

<!-- src: P0941-03; Listing 10-95; exact source code -->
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
```

<!-- src: P0941-04 -->
清单 10-95：`mm/page-writeback.c`：`wb_max_pause()`

<!-- src: P0941-05 -->
它始终受到 `MAX_PAUSE` 的限制，该常量被硬编码为 200 ms，因此暂停时间保证不会超过此值。

<!-- src: P0941-06 -->
传入函数的 `wb_dirty` 参数取自 `struct dirty_throttle_control->wb_dirty`，等于与该 `struct bdi_writeback` 对象关联的脏页和正在回写的页数。

<!-- src: P0941-07 -->
变量 `bw` 设为 `struct bdi_writeback->avg_write_bandwidth`，其值由 `wb_update_write_bandwidth()` 确定（见清单 10-85）。

<!-- src: P0941-08 -->
注意，给相关值加一是为了避免除以零。忽略这些加一项，最终得到的时间大致相当于 125 ms 乘以 $\mathrm{wb\_dirty}/\mathrm{bw}$，即此 `struct bdi_writeback` 的脏内存数量相对于写入带宽的比例。

<!-- src: P0941-09 -->
这照顾了内存非常少的机器，否则它们可能暂停过久，导致块设备空闲。

<!-- src: P0941-10 -->
再次说明，常量 `HZ` 用于将该值换算成内核内部的 jiffies 单位。

<!-- src: P0941-11 -->
与此相比，最短暂停时间的计算更复杂。它由 `wb_min_pause()` 确定；我们在清单 10-96 中考察该函数（省略一些虽有用却占据大量篇幅的长注释）。

<!-- src: P0941-12; Listing 10-96 begins; exact source code -->
```text
1434 static long wb_min_pause(struct bdi_writeback *wb,

<!-- page: 942 -->

<!-- src: P0942-01; Listing 10-96 continued; exact source code -->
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
```

<!-- src: P0942-02 -->
清单 10-96：`mm/page-writeback.c`：`wb_min_pause()`

<!-- src: P0942-03 -->
首先以 10 ms 为基准，再用对数将它放大，使并发线程数为 $2^M$ 时，此时间乘以 $M$；这样既保证每个线程有足够时间标脏页，又以不会拖慢整体速度的方式进行缩放。之后，将其限制在先前确定的最长暂停时间的一半以内。

<!-- page: 943 -->

<!-- src: P0943-01 -->
接着用传入的每线程标脏速率上限 `dirty_ratelimit` 计算若线程未暂停本会标脏多少页（同样使用 `HZ` 在速率值的 jiffies 与秒之间换算），并将结果存入 `pages`。

<!-- src: P0943-02 -->
我们维持最小标脏阈值 `DIRTY_POLL_THRESH` 页；它被硬编码为 128 KiB，即页大小为 4 KiB 的系统中的 32 页。

<!-- src: P0943-03 -->
这是为了防止写回极慢的线程过于频繁地触发脏页限速逻辑。若未达到此阈值，就改用最长暂停时间，让线程在再次触发限速前标脏更多页。

<!-- src: P0943-04 -->
函数输出页数，随后将其存入 `struct task_struct->nr_dirtied_pause`；`balance_dirty_pages_ratelimited()` 用它限制调用 `balance_dirty_pages()` 的频率（见清单 10-79），下文清单 10-97 将探讨后者。

<!-- src: P0943-05 -->
最后，通常只有当暂停时间对应的页数超过 `DIRTY_POLL_THRESH` 时，该函数才返回目标暂停时间的一半。

<!-- src: P0943-06 -->
这样进程可以运行一段时间而不触发脏页限速（因为调用已经限频），并降低延迟。

<!-- src: P0943-07 -->
## 10.23 核心脏页写入限速

<!-- src: P0943-08 -->
迄今讨论的全部机制都是为核心脏页限速机制服务的，且大多由后者调用。这个机制在 `balance_dirty_pages()` 中实现，我们从清单 10-97 开始考察（省略超出范围的 cgroup、跟踪、BDI 严格限制、标志处理和 `PF_LOCAL_THROTTLE` 逻辑）。

<!-- src: P0943-09 -->
在页被标脏之后，`balance_dirty_pages_ratelimited()` 调用该函数（上文清单 10-79 已考察），传入相关的 `struct bdi_writeback` 对象、刚标脏的页数（等于当前线程的 `struct task_struct->nr_dirtied`）以及标志（这些标志只由超出讨论范围的调用者使用，因此可以忽略）。

<!-- src: P0943-10; Listing 10-97 begins; exact source code -->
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

<!-- page: 944 -->

<!-- src: P0944-01; Listing 10-97 continued; exact source code -->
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
```

<!-- src: P0944-02 -->
清单 10-97：`mm/page-writeback.c`：`balance_dirty_pages()` 的前置部分

<!-- src: P0944-03 -->
首先建立一个 `struct dirty_throttle_control` 对象，用于在脏页限速过程中传递状态，并通过 `GDTC_INIT()` 初始化。

<!-- src: P0944-04 -->
注意，还通过 `start_time` 参数记录这一过程的开始时间。

<!-- src: P0944-05 -->
随后进入一个无限循环；通常无需重复便会退出。清单 10-98 探讨循环的开头。

<!-- src: P0944-06; Listing 10-98 begins; exact source code -->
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

<!-- page: 945 -->

<!-- src: P0945-01; Listing 10-98 continued; exact source code -->
1636                     *
1637                   * In normal mode, we start background writeout at the lower
1638                   * background_thresh, to keep the amount of dirty memory low.
1639                     */
1640                  if (!laptop_mode && nr_reclaimable > gdtc->bg_thresh &&
1641                      !writeback_in_progress(wb))
1642                          wb_start_background_writeback(wb);
```

<!-- src: P0945-02 -->
清单 10-98：`mm/page-writeback.c`：`balance_dirty_pages()` 的初始检查

<!-- src: P0945-03 -->
将 `struct dirty_throttle_control->avail` 设为 `global_dirtyable_memory()` 得到的全局可标脏内存页数（见清单 10-78），将脏页与正在回写的页总数设到 `dirty` 字段。

<!-- src: P0945-04 -->
随后用 `domain_dirty_limits()` 建立全局脏页阈值与后台阈值，如清单 10-88 所述。

<!-- src: P0945-05 -->
再把 `dirty`、`thresh` 和 `bg_thresh` 参数设为刚刚建立的 `struct dirty_throttle_control` 同名字段。

<!-- src: P0945-06 -->
之后，如果没有进入笔记本模式、脏页数超过现已确立的后台阈值，而且回写尚未进行，就通过 `wb_start_background_writeback()` 启动后台回写，如第 10.11 节所述。

<!-- src: P0945-07 -->
注意，本书不详细考察笔记本模式；不过从这里可以看出，为延长电池续航，它可以选择推迟笔记本电脑上的后台回写，并可通过 `vm.laptop_mode` 可调参数启用。

<!-- src: P0945-08 -->
接着收集前面讨论的统计数据，以便进行脏页限速；我们在清单 10-99 中考察这一过程。

<!-- src: P0945-09; Listing 10-99 begins; exact source code -->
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

<!-- page: 946 -->

<!-- src: P0946-01; Listing 10-99 continued; exact source code -->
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
```

<!-- src: P0946-02 -->
清单 10-99：`mm/page-writeback.c`：`balance_dirty_pages()` 收集统计数据

<!-- src: P0946-03 -->
首先判断全局脏页数是否处于自由运行范围（见图 10-13）。如果是，完全不暂停线程；系统通常大部分时间都在这个范围内运行。

<!-- src: P0946-04 -->
此时用 `dirty_poll_interval()` 确定对线程调用频率施加限制的轮询间隔（见清单 ??），再将其赋给 `struct task_struct->nr_dirtied_pause`，实现这种限频。

<!-- src: P0946-05 -->
随后重置 `struct task_struct->dirty_paused_when` 与 `struct task_struct->nr_dirtied`，表示此时已经考虑是否暂停线程，并重置上次暂停以来的标脏页数。

<!-- src: P0946-06 -->
自由运行情形接着退出循环并返回。若不在自由运行范围，就位于全局脏页控制范围，必须施加一定限速，因此继续处理。

<!-- src: P0946-07 -->
先通过此前在清单 10-89 中考察的 `wb_dirty_limits()`，确定特定于 `struct bdi_writeback` 的脏页限制。

<!-- src: P0946-08 -->
接着判断 `struct bdi_writeback` 和全局的脏页阈值是否都已超出，将结果存入 `dirty_exceeded`，并为限频目的也设置 `struct bdi_writeback->dirty_exceeded`。

<!-- src: P0946-09 -->
通过 `wb_position_ratio()` 计算全局 `struct dirty_throttle_control` 对象的位置比率（见清单 10-86），并将指向全局脏页限速控制对象的指针复制给 `sdtc`。

<!-- page: 947 -->

<!-- src: P0947-01 -->
最后，如果带宽更新未处于空闲状态（即该 `struct bdi_writeback` 仍在足够频繁地进行回写），便检查当前时间是否早于下一次安排带宽更新工作队列运行的时间，即 `struct bdi_writeback->bw_time_stamp + BANDWIDTH_INTERVAL`，以作判断。

<!-- src: P0947-02 -->
此时调用 `__wb_update_bandwidth()`（见清单 10-82），并设置 `update_ratelimit`；这会调用 `wb_update_dirty_ratelimit()`（见清单 10-92），更新写入带宽和标脏速率上限统计数据。

<!-- src: P0947-03 -->
接下来实际暂停调用线程，见清单 10-100。

<!-- src: P0947-04; Listing 10-100 begins; exact source code -->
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

<!-- page: 948 -->

<!-- src: P0948-01; Listing 10-100 continued; exact source code -->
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
```

<!-- src: P0948-02 -->
清单 10-100：`mm/page-writeback.c`：`balance_dirty_pages()` 暂停线程

<!-- src: P0948-03 -->
先取得 `struct bdi_writeback` 的标脏速率上限，存入 `dirty_ratelimit`；再用此前计算的位置比率对其缩放，把结果存入 `task_ratelimit`。

<!-- src: P0948-04 -->
随后用这些值，通过 `wb_max_pause()`（见清单 ??）和 `wb_min_pause()`（见清单 10-96）确定线程允许的最长与最短暂停时间。

<!-- src: P0948-05 -->
若出现速率上限为零这一不太可能的情况，就立即设为最长暂停时间，并直接跳至施加暂停的代码。只有在这种情况下，如果线程的标脏速率仍高到需要继续限制，循环才会继续、立即再次暂停。

<!-- src: P0948-06 -->
否则，将 `period` 设为 `pages_dirtied / task_ratelimit`。参数 `pages_dirtied` 取当前线程的 `struct task_struct->nr_dirtied` 字段，即上次暂停以来标脏的页数。将结果乘以 `HZ`，把秒转换为 jiffies。

<!-- src: P0948-07 -->
因此，该值表示按速率上限标脏这些页本应花费的时间，以 jiffies 为单位。

<!-- src: P0948-08 -->
接着从 `period` 中减去当前时间与该线程 `struct task_struct->dirty_paused_when` 时间戳之间经过的时间，求得应暂停的时长：若标脏速度快于允许上限，该数为正；否则为负。

<!-- src: P0948-09 -->
然后考虑暂停时间短于最短值的情况：如果写入速度慢于相当于一秒标脏量的速度，就直接重置此值及 `struct task_struct->dirty_paused_when` 时间戳，将后者设为当前时间，因为该线程慢到可以按自由运行状态处理。

<!-- src: P0948-10 -->
接下来，如果 `period` 非零，表明标脏页数相对于脏页上限较为可观，就将其加到 `struct task_struct->dirty_paused_when`，并重置标脏页数，实际上“跳过”这些页。

<!-- page: 949 -->

<!-- src: P0949-01 -->
最后，如果标脏页数很少，但高于上次确定的最短暂停时间，就增大这个值，以便进一步限制速率。

<!-- src: P0949-02 -->
以上各项（和内核中的许多做法一样）都是精心设计的启发式步骤，用来调整算法，使其适合实际工作负载。每种情况在处理完成后都会使循环退出。注意，尽管已取得此字段应设置的值的局部副本，当前线程的 `struct task_struct->nr_dirtied_pause` 仍只有在最后一种情况才会更新。

<!-- src: P0949-03 -->
接着考虑计算出的暂停时间超过最长暂停时间的情况。此时将 `now` 变量增加暂停时间的差额（增量最多为所指定的最长暂停时间）；线程睡眠时，会将它赋给 `struct bdi_writeback->dirty_sleep` 时间戳。这是供内部使用的启发式步骤，会影响 `wb_recent_wait()` 的调用者，但超出了本书范围。

<!-- src: P0949-04 -->
最后，实际暂停进程：将其状态设为可被杀死，使睡眠能够正确处理 `SIGKILL` 信号，再通过 `io_schedule_timeout()` 进入睡眠。

<!-- src: P0949-05 -->
之后执行一些收尾工作，判断是否继续循环，如清单 10-101 所示。

<!-- src: P0949-06; Listing 10-101 begins; exact source code -->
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

<!-- page: 950 -->

<!-- src: P0950-01; Listing 10-101 continued; exact source code -->
1765                          break;
1766           }
1767          return ret;
1768 }
```

<!-- src: P0950-02 -->
清单 10-101：`mm/page-writeback.c`：`balance_dirty_pages()` 的结尾部分

<!-- src: P0950-03 -->
最后，由于刚发生暂停，要重置当前线程的 `struct task_struct->dirty_paused_when` 和 `nr_dirtied` 字段，并将 `nr_dirtied_pause` 设为 `wb_min_pause()` 所确定的值（见清单 10-96）。

<!-- src: P0950-04 -->
随后检查 `task_ratelimit` 是否非零。如果非零（几乎肯定如此），就退出循环，操作完成。

<!-- src: P0950-05 -->
若它确实为零，则表明有一个线程相对于设定点以极高的速率标脏页，因此其位置比率为零（由 `wb_position_ratio()` 确定，见清单 10-86）。

<!-- src: P0950-06 -->
先检查 `struct dirty_throttle_control->wb_dirty` 是否表明脏页数非常少；若是，就提前退出循环。同样，如果有致命信号待处理（意味着所在进程即将被拆除），也退出循环。

<!-- src: P0950-07 -->
否则，在极端标脏的情况下重复这一过程，直到线程受到约束。

<!-- src: P0950-08 -->
## 10.24 回写分块大小

<!-- src: P0950-09 -->
进行回写时，要在 `writeback_sb_inodes()` 中通过 `writeback_chunk_size()`（见清单 10-62）确定“分块大小”，即一次批量操作中回写的页数；我们在清单 10-102 中探讨它。

<!-- src: P0950-10; Listing 10-102 begins; exact source code -->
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

<!-- page: 951 -->

<!-- src: P0951-01; Listing 10-102 continued; exact source code -->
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
```

<!-- src: P0951-02 -->
清单 10-102：`fs/fs-writeback.c`：`writeback_chunk_size()`

<!-- src: P0951-03 -->
如果用户指定回写应当同步，就不施加限制，尽可能多地回写。这样做的部分目的是避免活锁，如注释所述。

<!-- src: P0951-04 -->
否则，单次操作最多写入此 `struct bdi_writeback` 平均写入带宽的一半（即需要半秒完成回写的数量）；如果由 `DIRTY_SCOPE` 缩放后的脏页阈值更小，则取后者，即限制在可标脏页数量的八分之一。随后再以 `struct wb_writeback_work->nr_pages` 所指定的待写页数为上限，最后按 `MIN_WRITEBACK_PAGES` 限值向下取整。该限值设为 4 MiB 数据（页大小为 4 KiB 的系统中为 1,024 页）。

<!-- src: P0951-05 -->
所有这些设计都旨在以启发式方法避免加锁问题，并提升性能。

<!-- src: P0951-06 -->
## 10.25 后台回写阈值

<!-- src: P0951-07 -->
判断当前 `struct bdi_writeback` 对象是否超过后台脏页阈值时，使用由 `wb_check_background_flush()` 和 `wb_writeback()` 调用的 `wb_over_bg_thresh()`。

<!-- src: P0951-08 -->
我们在清单 10-103 中考察该函数，省略超出范围的 cgroup 处理。

<!-- src: P0951-09; Listing 10-103 begins; exact source code -->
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

<!-- page: 952 -->

<!-- src: P0952-01; Listing 10-103 continued; exact source code -->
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
```

<!-- src: P0952-02 -->
清单 10-103：`mm/page-writeback.c`：`wb_over_bg_thresh()`

<!-- src: P0952-03 -->
这个函数有点像精简的 `balance_dirty_pages()`（见上文清单 10-97），只是为了判断后台阈值是否已被超出。

<!-- src: P0952-04 -->
先建立一个全局状态对象 `struct dirty_throttle_control`，名为 `gdtc`；通过 `global_dirtyable_memory()` 将可标脏内存赋给 `avail`（见清单 10-78），并将脏页数设为全局脏文件页数。这里不计入正在回写的文件页，尽管一般脏页限速逻辑会计入，因为此处要判断是否还需回写更多脏页。

<!-- src: P0952-05 -->
随后如清单 10-88 所述，通过 `domain_dirty_limits()` 建立阈值，再直接检查 `struct dirty_throttle_control->dirty` 是否超过刚算出的后台阈值。若超过，就返回表示该阈值已被越过，因为全局脏页数确实超过了全局后台阈值。

<!-- src: P0952-06 -->
若未超过，就以 `struct bdi_writeback` 对象为粒度再检查一次。

<!-- src: P0952-07 -->
调用 `wb_calc_thresh()` 确定特定于 `struct bdi_writeback` 的脏页阈值；我们在清单 10-104 中考察它。

<!-- src: P0952-08; Listing 10-104 begins; exact source code -->
```text
776  unsigned long wb_calc_thresh(struct bdi_writeback *wb, unsigned long thresh)
777  {

<!-- page: 953 -->

<!-- src: P0953-01; Listing 10-104 continued; exact source code -->
778          struct dirty_throttle_control gdtc = { GDTC_INIT(wb),
779                                                 .thresh = thresh };
780          return __wb_calc_thresh(&gdtc);
781  }
```

<!-- src: P0953-02 -->
清单 10-104：`mm/page-writeback.c`：`wb_calc_thresh()`

<!-- src: P0953-03 -->
它只是 `__wb_calc_thresh()`（见清单 10-90）的封装，使用一个局部栈变量作为 `struct dirty_throttle_control` 对象来传递状态。

<!-- src: P0953-04 -->
取得的 `WB_RECLAIMABLE` 统计值（低计数时要谨慎处理，避免不准确）表示已标脏但尚未开始回写的页数。

<!-- src: P0953-05 -->
如果该值超过 `struct bdi_writeback` 对象的硬性脏页阈值，就启发式地判定需要进行后台回写，返回表示阈值已被越过；否则返回表示未越过。
