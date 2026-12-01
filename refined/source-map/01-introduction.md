# 01-introduction 原文段落对应表

编号以 `work/pages/` 的空行分隔单元为准；页码为 PDF 物理页。译文中的 `src` 注释引用这些编号。

## PDF 物理页 16

### P0016-01

# 1 INTRODUCTION

### P0016-02

The memory management subsystem is arguably the core of the Linux kernel, forming the foundation upon which the rest of the kernel and all of userspace operates. Despite its fundamental nature, it is surprisingly complicated and intricate.

### P0016-03

The Linux Memory Manager explores the Linux kernel’s memory management subsystem in detail. In this chapter we will explore the approach taken, who the book is aimed it,

### P0016-04

## 1.1 Approach

### P0016-05

Many kernel books take the approach of providing an overview and then hand-waving away details, that is a top-down approach..

### P0016-06

The key motivating philosophy of the Linux Memory Manager was to do entirely the opposite—explore each part of the memory management subsystem starting with basic principles, and then work from the bottom-up to form a broader understanding of the topic at hand.

### P0016-07

Within the kernel there can be no better source of truth than the source code itself, so we explore kernel functionality by exploring its code, which is reproduced in extensive snippets.

### P0016-08

In effect, this book tries to combine a source commentary with in depth analysis of concepts explored in both extensive discussions of the concepts

## PDF 物理页 17

### P0017-01

at hand along side a large number of diagrams which aim to put each concept into perspective.

### P0017-02

As the kernel is constantly evolving and this book necessarily must target a static kernel version, the intent is that by taking this approach, not only will the reader acquire understanding of fundamentals which are unlikely to change, but more importantly develop their skills at exploring kernel source so that they can adapt and update their knowledge to the latest version of the code.

### P0017-03

## 1.2 Who Is This Book For?

### P0017-04

This book is aimed at developers who already have some fundamental understanding of the C programming language and operating system basics, and have an interest in exploring under the hood to see how Linux manages memory in as much detail as they may want to do so.

### P0017-05

This spans from that most wonderful of things—a genuinely curious (perhaps aspiring?) kernel hacker to a professional kernel developer, either working with or making use of the memory management subsystem.

### P0017-06

The intent is to bring out the hidden tribal knowledge within this codebase as much as possible and in the spirit of open source software make it more widely available to curious hackers all over the world!

### P0017-07

## 1.3 Book Overview

### P0017-08

Chapter 1: Introduction A description of the contents of the book.

### P0017-09

Chapter 2: Physical Memory A description of how a system’s memory is managed on its most fundamental level—the allocation of its physically installed RAM.

### P0017-10

Chapter 3: Virtual Memory The why, what and how, page tables, page table flags, page table sizes, virtual memory layout, direct mapping, kernel/userland split and a detailed description of vmalloc().

### P0017-11

Chapter 4: Process Memory An overview of how userland memory is structured—mm_struct, Process VMAs, Copy-on-Write and more.

### P0017-12

Chapter 5: Memory Mapping A description of how memory mapping is performed within the kernel - mmap, brk (used by malloc()) and how mappings (via VMAs) are split/merged.

### P0017-13

Chapter 6: Page Faults A detailed examination of how page faults are handled and propagated within the kernel.

### P0017-14

Chapter 7: The Reverse Mapping A detailed look at how the kernel maps raw physical pages of userland memory back to the abstract VMA representation, in addition to how this is used to free memory.

### P0017-15

Chapter 8: Manipulating Userland Memory A detailed examination of how the kernel accesses userland memory. Also a brief look at how memory ranges can be manipulated by madvise().

## PDF 物理页 18

### P0018-01

Chapter 9: The Page Cache A detailed look into the page cache, how it interacts with the Linux virtual file system, read-ahead, read-behind and generally a very focused discussion of how the memory subsystem interacts with VFS.

### P0018-02

Chapter 10: Writeback A description of how writeback proceeds both originating from write() operations and memory-mapped files, how dirty data is tracked, how synchronisation functions within the kernel and how dirty throttling is applied.

### P0018-03

Chapter 11: Reclaim and Memory Pressure A detailed explanation of how reclaim operations, what direct and indirect reclaim are, how it interacts with demand paging, higher order page starvation, etc.

### P0018-04

Chapter 12: Swap Memory A detailed description of how the swap operations in the kernel and how pages are paged out and paged back in again.

### P0018-05

Chapter 13: The Out of Memory (OOM) Killer A deep dive into how it works, how to tune it, the what, why and how.

### P0018-06

Chapter 14: Practical Memory Management A brief overview of practical memory management techniques - procfs interfaces, tuneables, decoding out of memory reports and more. Generally a practical ’how to’ for sysadmins/developers.

## PDF 物理页 19

### P0019-01

[原文提取异常，第19页]

## 跨页与源文问题

- `P0016-08` 与 `P0017-01` 是同一个英文句子在换页处的两段；译文按物理页保留两个标记。
- `P0016-03` 在原 PDF 中以逗号结束，随后直接进入 1.1 节；译文保留未完成的语气，未补写内容。
- 第 19 页 PDF 文字层仅有重复版权页脚，提取器记录异常标记；没有正文可译。
