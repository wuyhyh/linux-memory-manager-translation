# 00-front-matter 原文段落对应表

编号以 `work/pages/` 的空行分隔单元为准；页码为 PDF 物理页。译文中的 `src` 注释引用这些编号。

## PDF 物理页 1

### P0001-01

# EARLY

### P0001-02

# ACCESS

### P0001-03

![Image from PDF page 1](../images/page-0001-image-01.png)

### P0001-04

![Image from PDF page 1](../images/page-0001-image-02.jpeg)

### P0001-05

![Image from PDF page 1](../images/page-0001-image-03.jpeg)

### P0001-06

![Image from PDF page 1](../images/page-0001-image-04.jpeg)

### P0001-07

![Image from PDF page 1](../images/page-0001-image-05.jpeg)

### P0001-08

![Image from PDF page 1](../images/page-0001-image-06.jpeg)

### P0001-09

# M E M O RY M A N AG E R

### P0001-10

L O R E N Z O S T O A K E S

### P0001-11

### placeholder not final

### P0001-12

®

### P0001-13

![Vector illustrations or tables on PDF page 1](../images/page-0001-vector-snapshot.png)

## PDF 物理页 2

### P0002-01

# NO S TA RCH PR E S S E A R LY ACCE S S PROG R A M:

### P0002-02

# F E E DBACK W E L COM E !

### P0002-03

The Early Access program lets you read significant portions of an upcoming book while it’s still in the editing and production phases, so you may come across errors or other issues you want to comment on. But while we sincerely appreciate your feedback during a book’s EA phase, please use your best dis-cretion when deciding what to report.

### P0002-04

At the EA stage, we’re most interested in feedback related to content— general comments to the writer, technical errors, versioning concerns, or other high-level issues and observations. As these titles are still in draft form, we already know there may be typos, grammatical mistakes, missing images or captions, layout issues, and instances of placeholder text. No need to report these—they will all be corrected later, during the copyediting, proofreading, and typesetting processes. Please note that any online resources may not be available until the book is complete.

### P0002-05

If you encounter any errors (“errata”) you’d like to report, please fill out this Google form so we can review your comments.

## PDF 物理页 3

### P0003-01

### THE LINUX MEMORY MANAGER.

### P0003-02

### Lorenzo Stoakes

### P0003-03

### Early Access edition, 2/7/25

### P0003-04

Copyright © 2025 by Lorenzo Stoakes.

### P0003-05

All rights reserved. No part of this work may be reproduced or transmitted in any form or by any means, electronic or mechanical, including photocopying, recording, or by any information storage or retrieval system, without the prior written permission of the copyright owner and the publisher.

### P0003-06

ISBN-13: 978-1-7185-0446-2(print) ISBN-13: 978-1-7185-0447-9 (ebook)

### P0003-07

®

### P0003-08

Published by No Starch Press®, Inc. 245 8th Street, San Francisco, CA 94103 phone: +1.415.863.9900 www​.­nostarch​.­com; info@nostarch​.­com

### P0003-09

Publisher: William Pollock Managing Editor: Jill Franklin

### P0003-10

For customer service inquiries, please contact info@nostarch​.­com. For information on distribution, bulk sales, corporate sales, or translations: sales@nostarch​.­com. For permission to translate this work: rights@nostarch​.­com. To report counterfeit copies or piracy: counterfeit@nostarch​.­com.

### P0003-11

No Starch Press and the No Starch Press iron logo are registered trademarks of No Starch Press, Inc. Other product and company names mentioned herein may be the trademarks of their respective owners. Rather than use a trademark symbol with every occurrence of a trademarked name, we are using the names only in an editorial fashion and to the benefit of the trademark owner, with no intention of infringement of the trademark.

### P0003-12

The information in this book is distributed on an “As Is” basis, without warranty. While every precaution has been taken in the preparation of this work, neither the author(s) nor No Starch Press, Inc. shall have any liability to any person or entity with respect to any loss or damage caused or alleged to be caused directly or indirectly by the information contained in it.

## PDF 物理页 4

### P0004-01

For Sabina, my lovely wife, without whose support this book would not have been possible.

### P0004-02

For Cherry, Mary, Linus and Jim the cats, who were no help at all*.

### P0004-03

*. Their emotional support, however, was indispensable.

## PDF 与提取文本差异

- 封面 PDF 文字层有 `THE LINUX`，但现有 `P0001-09` 只抽出 `MEMORY MANAGER`；译文依据 PDF 封面补全书名。
- 封面标题和第 2 页标题被排版拆成多个字母间隔块；译文合并为可读标题。
- 第 3 页网站和邮箱在 PDF 中混有不可见断字字符；译文按可见地址规范化。

## 目录页源单元说明

物理页 5、7 仅有运行页眉；页 6、8–15 的 PDF 目录按每个可见条目重新划分稳定源单元。`work/pages/` 在这些页面把多条目录压成单行，故目录编号以 PDF 版面逐项建立。原书页码照录，未换算成 PDF 物理页码。


## PDF 物理页 5

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|

## PDF 物理页 6

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0006-01 | BRIEF CONTENTS | 同号 `src` |
| P0006-02 | Chapter 1: Introduction ... 1 | 同号 `src` |
| P0006-03 | Chapter 2: Physical Memory ... 5 | 同号 `src` |
| P0006-04 | Chapter 3: Virtual Memory ... 123 | 同号 `src` |
| P0006-05 | Chapter 4: Process Memory ... 209 | 同号 `src` |
| P0006-06 | Chapter 5: Memory Mapping ... 271 | 同号 `src` |
| P0006-07 | Chapter 6: Page Faults ... 345 | 同号 `src` |
| P0006-08 | Chapter 7: Reverse Mappings ... 435 | 同号 `src` |
| P0006-09 | Chapter 8: Manipulating Userland Memory ... 537 | 同号 `src` |
| P0006-10 | Chapter 9: The Page Cache ... 625 | 同号 `src` |
| P0006-11 | Chapter 10: Writeback ... 795 | 同号 `src` |
| P0006-12 | Chapter 11: Reclaim and Memory Pressure ... 939 | 同号 `src` |
| P0006-13 | Chapter 12: Swap Memory ... 1113 | 同号 `src` |
| P0006-14 | Chapter 13: The Out Of Memory (OOM) Killer ... 1177 | 同号 `src` |
| P0006-15 | Chapter 14: Practical Memory Management ... 1217 | 同号 `src` |
| P0006-16 | Index ... 1287 | 同号 `src` |

## PDF 物理页 7

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|

## PDF 物理页 8

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0008-01 | CONTENTS IN DETAIL | 同号 `src` |
| P0008-02 | 1 INTRODUCTION ... 1 | 同号 `src` |
| P0008-03 | 1.1 Approach ... 1 | 同号 `src` |
| P0008-04 | 1.2 Who Is This Book For? ... 2 | 同号 `src` |
| P0008-05 | 1.3 Book Overview ... 2 | 同号 `src` |
| P0008-06 | 2 PHYSICAL MEMORY ... 5 | 同号 `src` |
| P0008-07 | 2.1 struct page ... 8 | 同号 `src` |
| P0008-08 | 2.1.1 Metadata ... 11 | 同号 `src` |
| P0008-09 | 2.1.2 struct slab ... 24 | 同号 `src` |
| P0008-10 | 2.1.3 Page flags ... 28 | 同号 `src` |
| P0008-11 | 2.2 struct folio ... 32 | 同号 `src` |
| P0008-12 | 2.3 Physical memory model ... 39 | 同号 `src` |
| P0008-13 | 2.3.1 Sections ... 40 | 同号 `src` |
| P0008-14 | 2.3.2 PFN validity ... 42 | 同号 `src` |
| P0008-15 | 2.3.3 Converting between PFN and section ... 42 | 同号 `src` |
| P0008-16 | 2.3.4 Page block flags ... 43 | 同号 `src` |
| P0008-17 | 2.3.5 Looking up struct page/struct folio objects ... 45 | 同号 `src` |
| P0008-18 | 2.4 Nodes and Zones ... 46 | 同号 `src` |
| P0008-19 | 2.4.1 Low memory reserve ... 53 | 同号 `src` |
| P0008-20 | 2.4.2 Total reserved pages ... 57 | 同号 `src` |
| P0008-21 | 2.5 Migrate types ... 59 | 同号 `src` |
| P0008-22 | 2.6 GFP flags ... 61 | 同号 `src` |
| P0008-23 | 2.6.1 Physical address zone modifiers ... 61 | 同号 `src` |
| P0008-24 | 2.6.2 Page mobility and placement hints ... 62 | 同号 `src` |
| P0008-25 | 2.6.3 Watermark modifiers ... 63 | 同号 `src` |
| P0008-26 | 2.6.4 Reclaim modifiers ... 63 | 同号 `src` |
| P0008-27 | 2.6.5 Action modifiers ... 64 | 同号 `src` |
| P0008-28 | 2.6.6 Predefined GFP flag combinations ... 65 | 同号 `src` |
| P0008-29 | 2.6.7 Memalloc Flags ... 66 | 同号 `src` |
| P0008-30 | 2.7 Buddy allocator ... 67 | 同号 `src` |
| P0008-31 | 2.7.1 Algorithm ... 67 | 同号 `src` |
| P0008-32 | 2.7.2 Free lists ... 69 | 同号 `src` |
| P0008-33 | 2.7.3 Per-CPU free Pages (PCPs)/Pagesets ... 70 | 同号 `src` |
| P0008-34 | 2.8 Allocator implementation ... 72 | 同号 `src` |
| P0008-35 | 2.8.1 Visualising the allocator ... 72 | 同号 `src` |
| P0008-36 | 2.8.2 __alloc_pages() ... 79 | 同号 `src` |
| P0008-37 | 2.8.3 rmqueue() ... 91 | 同号 `src` |

## PDF 物理页 9

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0009-01 | 2.8.4 rmqueue_buddy() ... 92 | 同号 `src` |
| P0009-02 | 2.8.5 rmqueue_pcplist() ... 93 | 同号 `src` |
| P0009-03 | 2.8.6 Migrate type fallback ... 96 | 同号 `src` |
| P0009-04 | 2.8.7 New page preparation ... 109 | 同号 `src` |
| P0009-05 | 2.9 Freeing pages ... 110 | 同号 `src` |
| P0009-06 | 2.9.1 __free_one_page() ... 117 | 同号 `src` |
| P0009-07 | 3 VIRTUAL MEMORY ... 123 | 同号 `src` |
| P0009-08 | 3.1 Page Tables ... 125 | 同号 `src` |
| P0009-09 | 3.1.1 Page Table Operations ... 128 | 同号 `src` |
| P0009-10 | 3.1.2 Page Table Flags ... 135 | 同号 `src` |
| P0009-11 | 3.1.3 Page Flag Combinations ... 139 | 同号 `src` |
| P0009-12 | 3.1.4 Page Table Traversal ... 141 | 同号 `src` |
| P0009-13 | 3.1.5 Page Table Locking ... 142 | 同号 `src` |
| P0009-14 | 3.2 The Address Space ... 143 | 同号 `src` |
| P0009-15 | 3.3 Direct Mapping ... 147 | 同号 `src` |
| P0009-16 | 3.3.1 Bootstrapping ... 148 | 同号 `src` |
| P0009-17 | 3.3.2 Direct Mapping Initialization ... 149 | 同号 `src` |
| P0009-18 | 3.4 An Introduction to the Transaction Lookaside Buffer ... 175 | 同号 `src` |
| P0009-19 | 3.5 The Kernel Virtual Memory Allocator (vmalloc) ... 176 | 同号 `src` |
| P0009-20 | 3.5.1 Finding a Free Block ... 182 | 同号 `src` |
| P0009-21 | 3.5.2 Inserting a Newly Allocated Block ... 195 | 同号 `src` |
| P0009-22 | 3.5.3 Physical Allocation ... 197 | 同号 `src` |
| P0009-23 | 3.5.4 Virtual Mapping ... 203 | 同号 `src` |
| P0009-24 | 4 PROCESS MEMORY ... 209 | 同号 `src` |
| P0009-25 | 4.1 Overcommit ... 211 | 同号 `src` |
| P0009-26 | 4.2 Userland memory from 50,000 feet ... 214 | 同号 `src` |
| P0009-27 | 4.2.1 Describing userland memory ... 214 | 同号 `src` |
| P0009-28 | 4.3 The process address space ... 216 | 同号 `src` |
| P0009-29 | 4.3.1 mm_struct reference counting ... 221 | 同号 `src` |
| P0009-30 | 4.3.2 The initial process address space ... 222 | 同号 `src` |
| P0009-31 | 4.3.3 Kernel PGD maintenance ... 224 | 同号 `src` |
| P0009-32 | 4.3.4 Process address space locking ... 228 | 同号 `src` |
| P0009-33 | 4.3.5 Process address space flags ... 240 | 同号 `src` |
| P0009-34 | 4.4 Virtual Memory Areas (VMAs) ... 243 | 同号 `src` |
| P0009-35 | 4.4.1 VMA flags ... 247 | 同号 `src` |
| P0009-36 | 4.4.2 Allocation and freeing ... 251 | 同号 `src` |
| P0009-37 | 4.4.3 VMA layout ... 252 | 同号 `src` |
| P0009-38 | 4.4.4 VMA insertion/removal ... 253 | 同号 `src` |
| P0009-39 | 4.4.5 VMA traversal ... 259 | 同号 `src` |
| P0009-40 | 4.5 An introduction to the page cache ... 263 | 同号 `src` |
| P0009-41 | 4.6 Per-process memory management statistical counters ... 267 | 同号 `src` |

## PDF 物理页 10

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0010-01 | 5 MEMORY MAPPING ... 271 | 同号 `src` |
| P0010-02 | 5.0.1 Program break ... 272 | 同号 `src` |
| P0010-03 | 5.0.2 mmap() ... 278 | 同号 `src` |
| P0010-04 | 5.0.3 mmap map flags ... 279 | 同号 `src` |
| P0010-05 | 5.0.4 mmap kernel implementation ... 283 | 同号 `src` |
| P0010-06 | 5.0.5 Choosing where to map ... 300 | 同号 `src` |
| P0010-07 | 5.0.6 Unmapping memory ... 310 | 同号 `src` |
| P0010-08 | 5.1 VMA merge and split ... 316 | 同号 `src` |
| P0010-09 | 5.1.1 VMA merge ... 316 | 同号 `src` |
| P0010-10 | 5.1.2 Mergeability ... 323 | 同号 `src` |
| P0010-11 | 5.1.3 VMA adjust ... 325 | 同号 `src` |
| P0010-12 | 5.1.4 VMA split ... 338 | 同号 `src` |
| P0010-13 | 6 PAGE FAULTS ... 345 | 同号 `src` |
| P0010-14 | 6.1 Hardware page fault handling ... 346 | 同号 `src` |
| P0010-15 | 6.1.1 Kernel page faults ... 348 | 同号 `src` |
| P0010-16 | 6.1.2 Userland page faults ... 356 | 同号 `src` |
| P0010-17 | 6.1.3 Success conditions ... 363 | 同号 `src` |
| P0010-18 | 6.1.4 Informational ... 364 | 同号 `src` |
| P0010-19 | 6.1.5 Error conditions ... 364 | 同号 `src` |
| P0010-20 | 6.2 Page fault handling ... 367 | 同号 `src` |
| P0010-21 | 6.2.1 Edge cases ... 377 | 同号 `src` |
| P0010-22 | 6.2.2 Page flags ... 378 | 同号 `src` |
| P0010-23 | 6.3 Anonymous page fault ... 378 | 同号 `src` |
| P0010-24 | 6.3.1 Zero page ... 381 | 同号 `src` |
| P0010-25 | 6.3.2 anon_vma preparation ... 382 | 同号 `src` |
| P0010-26 | 6.3.3 Physical page allocation ... 383 | 同号 `src` |
| P0010-27 | 6.3.4 Setting up the PTE entry ... 384 | 同号 `src` |
| P0010-28 | 6.3.5 Adding to the reverse mapping and LRU and setting the PTE ... 385 | 同号 `src` |
| P0010-29 | 6.4 Non-anonymous page fault ... 385 | 同号 `src` |
| P0010-30 | 6.4.1 Folio locks ... 387 | 同号 `src` |
| P0010-31 | 6.5 Non-anonymous read page fault ... 388 | 同号 `src` |
| P0010-32 | 6.6 Non-anonymous MAP_PRIVATE Copy on Write page fault ... 393 | 同号 `src` |
| P0010-33 | 6.7 Non-anonymous shared write fault ... 394 | 同号 `src` |
| P0010-34 | 6.8 Shared non-anonymous fault logic ... 397 | 同号 `src` |
| P0010-35 | 6.9 Write-protected page fault ... 402 | 同号 `src` |
| P0010-36 | 6.9.1 Non-anonymous folios ... 406 | 同号 `src` |
| P0010-37 | 6.9.2 Anonymous folios ... 406 | 同号 `src` |
| P0010-38 | 6.9.3 Folio/PFN sharing ... 408 | 同号 `src` |
| P0010-39 | 6.9.4 Page reuse ... 413 | 同号 `src` |
| P0010-40 | 6.9.5 Folio copying ... 414 | 同号 `src` |
| P0010-41 | 6.10 Stack expansion ... 420 | 同号 `src` |
| P0010-42 | 6.11 Userland bad area handling ... 424 | 同号 `src` |
| P0010-43 | 6.12 Special mappings ... 427 | 同号 `src` |

## PDF 物理页 11

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0011-01 | 7 REVERSE MAPPINGS ... 435 | 同号 `src` |
| P0011-02 | 7.0.1 Anonymous reverse mappings ... 436 | 同号 `src` |
| P0011-03 | 7.0.2 Key points ... 442 | 同号 `src` |
| P0011-04 | 7.0.3 File reverse mappings ... 443 | 同号 `src` |
| P0011-05 | 7.0.4 Anonymous reverse mapping types ... 445 | 同号 `src` |
| P0011-06 | 7.0.5 Anonymous reverse mapping initialisation ... 449 | 同号 `src` |
| P0011-07 | 7.0.6 Reusing adjacent VMA’s anon_vma objects ... 454 | 同号 `src` |
| P0011-08 | 7.0.7 Connecting anon_vma objects ... 457 | 同号 `src` |
| P0011-09 | 7.0.8 Cloning anon_vma objects ... 458 | 同号 `src` |
| P0011-10 | 7.0.9 Reusing anon_vma objects on fork ... 460 | 同号 `src` |
| P0011-11 | 7.0.10 Forking anon_vma objects ... 461 | 同号 `src` |
| P0011-12 | 7.0.11 VMA split and merge ... 463 | 同号 `src` |
| P0011-13 | 7.0.12 Folio anon_vma operations ... 465 | 同号 `src` |
| P0011-14 | 7.0.13 File-backed reverse mapping folio operations ... 472 | 同号 `src` |
| P0011-15 | 7.0.14 Unlinking anon_vma objects ... 474 | 同号 `src` |
| P0011-16 | 7.0.15 Walking the reverse mapping ... 476 | 同号 `src` |
| P0011-17 | 7.0.16 Walking the VMA ... 485 | 同号 `src` |
| P0011-18 | 7.0.17 Summary ... 493 | 同号 `src` |
| P0011-19 | 7.1 Freeing userland memory and the TLB ... 493 | 同号 `src` |
| P0011-20 | 7.1.1 Unmapping memory mapped regions ... 494 | 同号 `src` |
| P0011-21 | 7.1.2 MMU gather initialisation ... 495 | 同号 `src` |
| P0011-22 | 7.1.3 VMA unmapping ... 499 | 同号 `src` |
| P0011-23 | 7.1.4 Zapping memory ranges ... 501 | 同号 `src` |
| P0011-24 | 7.1.5 Freeing page tables ... 516 | 同号 `src` |
| P0011-25 | 7.1.6 Flushing the TLB ... 524 | 同号 `src` |
| P0011-26 | 7.1.7 Freeing pages ... 532 | 同号 `src` |
| P0011-27 | 7.1.8 Lazy TLB mode ... 535 | 同号 `src` |
| P0011-28 | 8 MANIPULATING USERLAND MEMORY ... 537 | 同号 `src` |
| P0011-29 | 8.1 Accessing User Memory from the Kernel ... 537 | 同号 `src` |
| P0011-30 | 8.1.1 User Access ... 538 | 同号 `src` |
| P0011-31 | 8.1.2 Get User Pages (GUP) ... 544 | 同号 `src` |
| P0011-32 | 8.1.3 Pinning Folios ... 546 | 同号 `src` |
| P0011-33 | 8.1.4 Follow Flags ... 549 | 同号 `src` |
| P0011-34 | 8.1.5 GUP Functions ... 551 | 同号 `src` |
| P0011-35 | 8.1.6 Walking Page Tables ... 575 | 同号 `src` |
| P0011-36 | 8.1.7 Faulting in Pages ... 585 | 同号 `src` |
| P0011-37 | 8.1.8 Fast GUP Functions ... 587 | 同号 `src` |
| P0011-38 | 8.1.9 GUP Helper Functions ... 603 | 同号 `src` |
| P0011-39 | 8.2 Userland Memory Manipulation APIs ... 606 | 同号 `src` |
| P0011-40 | 8.2.1 mlock() ... 606 | 同号 `src` |
| P0011-41 | 8.2.2 mprotect() ... 612 | 同号 `src` |
| P0011-42 | 8.2.3 mremap() ... 612 | 同号 `src` |
| P0011-43 | 8.2.4 madvise() ... 613 | 同号 `src` |

## PDF 物理页 12

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0012-01 | 9 THE PAGE CACHE ... 625 | 同号 `src` |
| P0012-02 | 9.1 The Virtual File System (VFS) ... 626 | 同号 `src` |
| P0012-03 | 9.2 A Brief Digression: eXtensible Arrays (xarrays) ... 629 | 同号 `src` |
| P0012-04 | 9.2.1 API ... 641 | 同号 `src` |
| P0012-05 | 9.2.2 The Rest ... 645 | 同号 `src` |
| P0012-06 | 9.3 Reading From a File ... 646 | 同号 `src` |
| P0012-07 | 9.4 File-Backed Read Faults ... 656 | 同号 `src` |
| P0012-08 | 9.5 Reading Page Cache Entries ... 670 | 同号 `src` |
| P0012-09 | 9.5.1 Reading a Batch of Folios From the Page Cache ... 671 | 同号 `src` |
| P0012-10 | 9.5.2 Reading a Batch of Folios Into the Page Cache ... 676 | 同号 `src` |
| P0012-11 | 9.5.3 Reading a Single Folio From the Page Cache ... 684 | 同号 `src` |
| P0012-12 | 9.5.4 Reading a Single Folio Into the Page Cache ... 692 | 同号 `src` |
| P0012-13 | 9.5.5 Adding Folios to the Page Cache ... 695 | 同号 `src` |
| P0012-14 | 9.6 Reading Folios From Disk ... 698 | 同号 `src` |
| P0012-15 | 9.7 Readahead ... 701 | 同号 `src` |
| P0012-16 | 9.7.1 Synchronous Readahead ... 706 | 同号 `src` |
| P0012-17 | 9.7.2 Asynchronous Readahead ... 713 | 同号 `src` |
| P0012-18 | 9.7.3 On-Demand Readahead ... 715 | 同号 `src` |
| P0012-19 | 9.7.4 Common Readahead Code ... 724 | 同号 `src` |
| P0012-20 | 9.7.5 Physical Readahead ... 729 | 同号 `src` |
| P0012-21 | 9.8 Fault-Around ... 731 | 同号 `src` |
| P0012-22 | 9.9 Removing Page Cache Entries and Truncation ... 738 | 同号 `src` |
| P0012-23 | 9.9.1 Removing Folios from the Page Cache ... 739 | 同号 `src` |
| P0012-24 | 9.9.2 Folio Truncation ... 743 | 同号 `src` |
| P0012-25 | 9.9.3 Unmapping Folios ... 754 | 同号 `src` |
| P0012-26 | 9.9.4 Dropping Caches ... 759 | 同号 `src` |
| P0012-27 | 9.9.5 Folio Eviction ... 765 | 同号 `src` |
| P0012-28 | 9.10 Buffers and Block I/O ... 766 | 同号 `src` |
| P0012-29 | 9.10.1 An Introduction to Buffer Heads ... 766 | 同号 `src` |
| P0012-30 | 9.10.2 blockdev ... 769 | 同号 `src` |
| P0012-31 | 9.10.3 Accessing Blocks ... 772 | 同号 `src` |
| P0012-32 | 9.10.4 Block Writes ... 777 | 同号 `src` |
| P0012-33 | 9.10.5 Block I/O (BIO) Operations ... 779 | 同号 `src` |
| P0012-34 | 9.10.6 Buffer Head I/O Operations ... 780 | 同号 `src` |
| P0012-35 | 9.11 Folio Locking and Waiting ... 781 | 同号 `src` |
| P0012-36 | 10 WRITEBACK ... 795 | 同号 `src` |
| P0012-37 | 10.1 Dirty Tracking in the Kernel ... 796 | 同号 `src` |
| P0012-38 | 10.2 Marking the Folio Dirty ... 798 | 同号 `src` |
| P0012-39 | 10.3 Marking the inode Dirty ... 799 | 同号 `src` |
| P0012-40 | 10.4 Page Fault Dirty Tracking ... 803 | 同号 `src` |
| P0012-41 | 10.5 File Write Dirty Tracking ... 810 | 同号 `src` |
| P0012-42 | 10.6 Synchronising to Disk ... 816 | 同号 `src` |
| P0012-43 | 10.7 sync ... 817 | 同号 `src` |

## PDF 物理页 13

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0013-01 | 10.8 syncfs ... 819 | 同号 `src` |
| P0013-02 | 10.9 fsync ... 821 | 同号 `src` |
| P0013-03 | 10.10 Writing Back to Disk ... 824 | 同号 `src` |
| P0013-04 | 10.11 File System and Background Writeback ... 842 | 同号 `src` |
| P0013-05 | 10.12 Flusher Thread Operation ... 855 | 同号 `src` |
| P0013-06 | 10.13 File Writeback ... 889 | 同号 `src` |
| P0013-07 | 10.14 Dirty Throttling ... 897 | 同号 `src` |
| P0013-08 | 10.15 Rate-Limited Dirty Throttling ... 902 | 同号 `src` |
| P0013-09 | 10.16 Dirty Throttle Statistics ... 905 | 同号 `src` |
| P0013-10 | 10.17 Bandwidth Updates ... 907 | 同号 `src` |
| P0013-11 | 10.18 Dirty Position Control Ratio ... 911 | 同号 `src` |
| P0013-12 | 10.19 Dirty Limits ... 916 | 同号 `src` |
| P0013-13 | 10.20 Dirty Poll Interval ... 920 | 同号 `src` |
| P0013-14 | 10.21 Dirty Rate Limit ... 921 | 同号 `src` |
| P0013-15 | 10.22 Maximum and Minimum Pause Time ... 926 | 同号 `src` |
| P0013-16 | 10.23 Core Dirty Throttling ... 928 | 同号 `src` |
| P0013-17 | 10.24 Writeback Chunk Size ... 935 | 同号 `src` |
| P0013-18 | 10.25 Background Writeback Threshold ... 936 | 同号 `src` |
| P0013-19 | 11 RECLAIM AND MEMORY PRESSURE ... 939 | 同号 `src` |
| P0013-20 | 11.1 Physical Allocation Slow Path ... 941 | 同号 `src` |
| P0013-21 | 11.2 LRU Vectors ... 956 | 同号 `src` |
| P0013-22 | 11.2.1 struct lruvec ... 961 | 同号 `src` |
| P0013-23 | 11.2.2 lruvec Operations ... 963 | 同号 `src` |
| P0013-24 | 11.3 Direct Reclaim ... 967 | 同号 `src` |
| P0013-25 | 11.4 Indirect Reclaim ... 976 | 同号 `src` |
| P0013-26 | 11.4.1 Initialisation ... 976 | 同号 `src` |
| P0013-27 | 11.4.2 kswapd Thread ... 979 | 同号 `src` |
| P0013-28 | 11.4.3 kswapd Sleeping ... 983 | 同号 `src` |
| P0013-29 | 11.4.4 Node Balancing ... 987 | 同号 `src` |
| P0013-30 | 11.5 The Reclaim Mechanism ... 998 | 同号 `src` |
| P0013-31 | 11.5.1 The Scan Control Object ... 999 | 同号 `src` |
| P0013-32 | 11.5.2 A Brief Overview of the Working Set ... 1004 | 同号 `src` |
| P0013-33 | 11.5.3 Shrinking the Node ... 1007 | 同号 `src` |
| P0013-34 | 11.5.4 Determining Scan Balance ... 1020 | 同号 `src` |
| P0013-35 | 11.5.5 Shrinking LRU Vectors ... 1029 | 同号 `src` |
| P0013-36 | 11.5.6 Shrinking an Individual LRU List ... 1037 | 同号 `src` |
| P0013-37 | 11.5.7 Shrinking the Active List ... 1038 | 同号 `src` |
| P0013-38 | 11.5.8 Isolating LRU Folios ... 1042 | 同号 `src` |
| P0013-39 | 11.5.9 Shrinking the Inactive List ... 1048 | 同号 `src` |
| P0013-40 | 11.5.10 Reclaim Folio Reference Checking ... 1065 | 同号 `src` |
| P0013-41 | 11.5.11 Reclaim Page Out ... 1067 | 同号 `src` |
| P0013-42 | 11.5.12 Reclaim Mapping Removal ... 1070 | 同号 `src` |
| P0013-43 | 11.6 Reclaim Throttling ... 1072 | 同号 `src` |
| P0013-44 | 11.6.1 General Reclaim Throttling ... 1072 | 同号 `src` |

## PDF 物理页 14

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0014-01 | 11.6.2 Direct Reclaim Throttling ... 1077 | 同号 `src` |
| P0014-02 | 11.7 Folio Batches ... 1082 | 同号 `src` |
| P0014-03 | 11.7.1 CPU Folio Batches ... 1083 | 同号 `src` |
| P0014-04 | 11.7.2 LRU Rotation ... 1084 | 同号 `src` |
| P0014-05 | 11.7.3 mlock ... 1084 | 同号 `src` |
| P0014-06 | 11.7.4 Folio Operations ... 1085 | 同号 `src` |
| P0014-07 | 11.7.5 Adding Folios to a Batch ... 1088 | 同号 `src` |
| P0014-08 | 11.7.6 Folio Activation ... 1093 | 同号 `src` |
| P0014-09 | 11.7.7 Folio Rotation ... 1094 | 同号 `src` |
| P0014-10 | 11.7.8 Folio Deactivation ... 1096 | 同号 `src` |
| P0014-11 | 11.7.9 File Folio Deactivation ... 1097 | 同号 `src` |
| P0014-12 | 11.7.10 Folio Lazy Free ... 1099 | 同号 `src` |
| P0014-13 | 11.7.11 mlock Folio Batch ... 1101 | 同号 `src` |
| P0014-14 | 11.7.12 Folio Batch Drain ... 1106 | 同号 `src` |
| P0014-15 | 12 SWAP MEMORY ... 1113 | 同号 `src` |
| P0014-16 | 12.1 The Swap Cache ... 1114 | 同号 `src` |
| P0014-17 | 12.1.1 Swapper Initialisation ... 1116 | 同号 `src` |
| P0014-18 | 12.1.2 Assigning Folios to the Swap Cache ... 1118 | 同号 `src` |
| P0014-19 | 12.1.3 Page Table Mappings ... 1119 | 同号 `src` |
| P0014-20 | 12.2 Swapping Out ... 1122 | 同号 `src` |
| P0014-21 | 12.2.1 Adding a Folio to the Swap Cache ... 1127 | 同号 `src` |
| P0014-22 | 12.2.2 Setting Page Table Swap Entries ... 1132 | 同号 `src` |
| P0014-23 | 12.2.3 Swapping Out to Disk ... 1137 | 同号 `src` |
| P0014-24 | 12.2.4 Freeing a Swapped Out Folio ... 1140 | 同号 `src` |
| P0014-25 | 12.3 Swapping In ... 1144 | 同号 `src` |
| P0014-26 | 12.3.1 Page Fault on a Swapped Out Page ... 1145 | 同号 `src` |
| P0014-27 | 12.3.2 Looking Up a Folio in the Swap Cache ... 1155 | 同号 `src` |
| P0014-28 | 12.3.3 Reading Swapped Out Folios From Disk ... 1157 | 同号 `src` |
| P0014-29 | 12.3.4 Swap Cluster Readahead ... 1163 | 同号 `src` |
| P0014-30 | 12.3.5 Swap VMA Readahead ... 1168 | 同号 `src` |
| P0014-31 | 13 THE OUT OF MEMORY (OOM) KILLER ... 1177 | 同号 `src` |
| P0014-32 | 13.1 Causes of Out of Memory Conditions ... 1178 | 同号 `src` |
| P0014-33 | 13.1.1 Memory Allocation ... 1178 | 同号 `src` |
| P0014-34 | 13.1.2 sysrq-f ... 1180 | 同号 `src` |
| P0014-35 | 13.2 OOM Killer Score Adjustment ... 1180 | 同号 `src` |
| P0014-36 | 13.2.1 OOM Score ... 1181 | 同号 `src` |
| P0014-37 | 13.3 OOM Killer Alternative Behaviours ... 1182 | 同号 `src` |
| P0014-38 | 13.3.1 vm.panic_on_oom ... 1182 | 同号 `src` |
| P0014-39 | 13.3.2 vm.oom_kill_allocating_task ... 1182 | 同号 `src` |
| P0014-40 | 13.4 Kernel Interface ... 1182 | 同号 `src` |
| P0014-41 | 13.4.1 Allocating Memory at Risk of OOM ... 1185 | 同号 `src` |

## PDF 物理页 15

| 单元 | PDF 目录条目（按页面排版拆分） | 译文位置 |
|---|---|---|
| P0015-01 | 13.4.2 Manual OOM Killer Invocation Via sysrq-f ... 1188 | 同号 `src` |
| P0015-02 | 13.4.3 The Out of Memory Killer ... 1189 | 同号 `src` |
| P0015-03 | 13.4.4 Victim Selection ... 1196 | 同号 `src` |
| P0015-04 | 13.4.5 Victim Killing ... 1201 | 同号 `src` |
| P0015-05 | 13.4.6 OOM Reaper ... 1207 | 同号 `src` |
| P0015-06 | 14 PRACTICAL MEMORY MANAGEMENT ... 1217 | 同号 `src` |
| P0015-07 | 14.1 Measuring free memory ... 1219 | 同号 `src` |
| P0015-08 | 14.1.1 Kernel implementation of MemAvailable ... 1221 | 同号 `src` |
| P0015-09 | 14.1.2 Higher order folios ... 1223 | 同号 `src` |
| P0015-10 | 14.1.3 Summary ... 1224 | 同号 `src` |
| P0015-11 | 14.2 Measuring the memory usage of a process ... 1224 | 同号 `src` |
| P0015-12 | 14.2.1 Proportional Set Size ... 1226 | 同号 `src` |
| P0015-13 | 14.2.2 Summary ... 1226 | 同号 `src` |
| P0015-14 | 14.3 Memory mapping using mmap() ... 1226 | 同号 `src` |
| P0015-15 | 14.3.1 Mapping anonymous memory ... 1227 | 同号 `src` |
| P0015-16 | 14.3.2 Mapping a file ... 1228 | 同号 `src` |
| P0015-17 | 14.3.3 Private file mapping ... 1230 | 同号 `src` |
| P0015-18 | 14.3.4 Fixed mappings ... 1232 | 同号 `src` |
| P0015-19 | 14.4 Interpreting Out Of Memory reports ... 1233 | 同号 `src` |
| P0015-20 | 14.4.1 Failed allocation statistics ... 1237 | 同号 `src` |
| P0015-21 | 14.4.2 Stack trace ... 1238 | 同号 `src` |
| P0015-22 | 14.4.3 Global free page statistics ... 1239 | 同号 `src` |
| P0015-23 | 14.4.4 Per-node statistics ... 1242 | 同号 `src` |
| P0015-24 | 14.4.5 Zone-specific statistics ... 1243 | 同号 `src` |
| P0015-25 | 14.4.6 Zone buddy page statistics ... 1246 | 同号 `src` |
| P0015-26 | 14.4.7 Global statistics ... 1248 | 同号 `src` |
| P0015-27 | 14.4.8 Out of memory killer report ... 1249 | 同号 `src` |
| P0015-28 | 14.5 procfs memory interfaces ... 1251 | 同号 `src` |
| P0015-29 | 14.5.1 A quick tour: Physical memory ... 1254 | 同号 `src` |
| P0015-30 | 14.5.2 A quick tour: Virtual memory ... 1259 | 同号 `src` |
| P0015-31 | 14.5.3 A quick tour: Page table introspection ... 1265 | 同号 `src` |
| P0015-32 | 14.6 Memory tunables ... 1270 | 同号 `src` |
| P0015-33 | 14.7 Sharing memory ... 1276 | 同号 `src` |
| P0015-34 | 14.7.1 System V shared memory ... 1276 | 同号 `src` |
| P0015-35 | 14.7.2 POSIX shared memory ... 1279 | 同号 `src` |
| P0015-36 | 14.7.3 Anonymous shared memory across forked processes ... 1281 | 同号 `src` |
| P0015-37 | 14.7.4 Sharing memory via memfd ... 1283 | 同号 `src` |
| P0015-38 | INDEX ... 1287 | 同号 `src` |
