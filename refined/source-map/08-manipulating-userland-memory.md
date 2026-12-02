# 第八章《操作用户态内存》原文对应表

PDF 物理页 552–639；译文位置均由同号 `src` 注释定位。PDF 为权威源文，`work/pages/` 为提取辅助。

## PDF 物理页 552

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0552-01 | `8` | 与标题合并为 `P0552-01..P0552-03` |
| P0552-02 | `MANIPULATING USERLAND` | 与章号及续行合并；提取器断词 |
| P0552-03 | `MEMORY` | 与章号及前行合并；提取器断词 |
| P0552-04 | `There are a number of situations` | 同号 `src`；原文 `need to manipulation` 疑为语法错误，按可确认语义译出 |
| P0552-05 | `8.1 Accessing User Memory from the Kernel` | 同号 `src` |
| P0552-06 | `Sometimes the kernel needs to access userland memory` | 同号 `src` |
| P0552-07a | `Userland mappings, on the other hand` | 同号 `src`；跨页段落上半 |

## PDF 物理页 553

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0552-07b | `and manipulated at any time` | 同号 `src`；跨页段落下半 |
| P0553-01 | `There are two separate parts` | 同号 `src` |
| P0553-02 | `User access functions are used` | 同号 `src` |
| P0553-03 | `GUP on the other hand allow` | 同号 `src` |
| P0553-04 | `8.1.1 User Access` | 同号 `src` |
| P0553-05 | `Many kernel system calls read data` | 同号 `src` |
| P0553-06 | `The uaccess functionality takes advantage` | 同号 `src` |
| P0553-07 | `The fundamental issue with doing this` | 同号 `src` |
| P0553-08 | `Note that when userland memory is accessed` | 同号 `src` |
| P0553-09 | `However, some kernel functions` | 同号 `src` |
| P0553-10 | `The key user access function` | 同号 `src` |
| P0553-11 | Listing 8-1, lines 148–154 | 同号 `src`；代码原文 |
| P0553-12 | `Listing 8-1: include/linux/uaccess.h` | 同号 `src` |
| P0553-13 | Listing 8-2, line 156 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 554

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0554-01 | Listing 8-2, lines 157–162 | 同号 `src`；代码原文 |
| P0554-02 | `Listing 8-2: include/linux/uaccess.h` | 同号 `src` |
| P0554-03 | `Note that __must_check is a compiler directive` | 同号 `src` |
| P0554-04 | `Each are parameterised by from and to` | 同号 `src`；原文将末尾字节清零的行为概称为两个函数，具体实现仅见 `_copy_from_user()`，照译待复核 |
| P0554-05 | `The actual implementation of these functions` | 同号 `src` |
| P0554-06 | Listing 8-3, lines 10–21 | 同号 `src`；代码原文；PDF 文字层函数签名折行 |
| P0554-07 | `Listing 8-3: lib/usercopy.c` | 同号 `src` |
| P0554-08 | Listing 8-4, lines 26–35 | 同号 `src`；代码原文，下页续；PDF 文字层函数签名折行 |

## PDF 物理页 555

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0555-01 | Listing 8-4, line 36 | 同号 `src`；代码原文 |
| P0555-02 | `Listing 8-4: lib/usercopy.c` | 同号 `src` |
| P0555-03 | `Note that` | 同号 `src`；提取器误标标题 |
| P0555-04 | `might_fault()` | 同号 `src` |
| P0555-05 | `should_fail_usercopy()` | 同号 `src` |
| P0555-06 | `instrument_copy_from_user()` | 同号 `src` |
| P0555-07 | `The access_ok() macro determines` | 同号 `src` |
| P0555-08 | `The heavy lifting is left to` | 同号 `src`；提取器误标标题 |
| P0555-09 | Listing 8-5, lines 49–53 | 同号 `src`；代码原文 |
| P0555-10 | `Listing 8-5: arch/x86/include/asm/uaccess_64.h` | 同号 `src` |
| P0555-11 | Listing 8-6, lines 55–59 | 同号 `src`；代码原文 |
| P0555-12 | `Listing 8-6: arch/x86/include/asm/uaccess_64.h` | 同号 `src` |
| P0555-13 | `Note that __force is a static analysis hint` | 同号 `src` |
| P0555-14 | `These both invoke copy_user_generic()` | 同号 `src`；提取器误标标题 |
| P0555-15 | Listing 8-7, lines 27–32 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 556

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0556-01 | Listing 8-7, lines 33–47 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0556-02 | `Listing 8-7: arch/x86/include/asm/uaccess_64.h` | 同号 `src` |
| P0556-03 | `This x86-64-specific routine invokes` | 同号 `src` |
| P0556-04 | Listing 8-8, lines 149–173 | 同号 `src`；代码原文，下页续；PDF 文字层指令折行 |

## PDF 物理页 557

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0557-01 | Listing 8-8, lines 174–175 | 同号 `src`；代码原文 |
| P0557-02 | `Listing 8-8: arch/x86/lib/copy_user_64.S` | 同号 `src` |
| P0557-03 | `A description of how the actual copy` | 同号 `src` |
| P0557-04 | Listing 8-9, lines 135–141 | 同号 `src`；代码原文 |
| P0557-05 | `Listing 8-9: arch/x86/include/asm/asm.h` | 同号 `src` |
| P0557-06 | `This sets up an entry in the exception table` | 同号 `src` |
| P0557-07 | `If a page fault within the memory range` | 同号 `src` |
| P0557-08 | `The function which determines whether` | 同号 `src` |
| P0557-09 | Listing 8-10, lines 711–751 | 同号 `src`；代码原文，下页续；含原书省略号 |

## PDF 物理页 558

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0558-01 | Listing 8-10, lines 760–761 | 同号 `src`；代码原文 |
| P0558-02 | `Listing 8-10: arch/x86/mm/fault.c` | 同号 `src` |
| P0558-03 | `This invokes fixup_exception()` | 同号 `src` |
| P0558-04 | `Examining this function` | 同号 `src`；提取器误标标题 |
| P0558-05 | Listing 8-11, lines 205–277 | 同号 `src`；代码原文；PDF 文字层函数签名折行，含原书省略号 |
| P0558-06 | `Listing 8-11: arch/x86/mm/extable.c` | 同号 `src` |
| P0558-07 | `The key function here is search_exception_tables()` | 同号 `src` |
| P0558-08 | `This performs a binary search` | 同号 `src`；提取器误标标题 |
| P0558-09 | Listing 8-12, lines 18–21 | 同号 `src`；代码原文，标题下页续 |

## PDF 物理页 559

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0559-01 | `Listing 8-12: lib/extable.c` | 同号 `src` |
| P0559-02 | `Which offsets from the location` | 同号 `src` |
| P0559-03 | `Once an entry is located` | 同号 `src` |
| P0559-04 | Listing 8-13, lines 26–30 | 同号 `src`；代码原文 |
| P0559-05 | `Listing 8-13: arch/x86/mm/extable.c` | 同号 `src` |
| P0559-06 | `This again uses the relative offset` | 同号 `src` |
| P0559-07 | `When memory is copied between kernel and userspace` | 同号 `src` |
| P0559-08 | `These perform careful cache operations` | 同号 `src` |
| P0559-09 | `8.1.2 Get User Pages (GUP)` | 同号 `src` |
| P0559-10 | `The Get User Pages (GUP) interface` | 同号 `src` |
| P0559-11 | `When pinning memory, the GUP functions` | 同号 `src` |
| P0559-12 | `Note that we exclude discussions of huge pages` | 同号 `src` |
| P0559-13 | `GUP can be used for operations other than pinning` | 同号 `src` |
| P0559-14 | `What GUP does with the input memory range` | 同号 `src` |

## PDF 物理页 560

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0560-01 | `Table 8-1: Core GUP functions` | 同号 `src` |
| P0560-02 | Table 8-1, all six columns and ten data rows | 同号 `src`；按 PDF 表格逐格核对，保留原页快照 |
| P0560-03 | `* and allows the use of FOLL_LONGTERM` | 同号 `src`；表格脚注 |
| P0560-04 | `We’ll get into what FOLL_GET` | 同号 `src` |
| P0560-05 | `These core functions share` | 同号 `src` |
| P0560-06 | `start – (all functions)` | 同号 `src` |
| P0560-07 | `nr_pages – (all functions)` | 同号 `src` |
| P0560-08 | `gup_flags – (all functions)` | 同号 `src` |
| P0560-09 | `pages – (all functions)` | 同号 `src`；原文 `at last` 疑为 `at least`，按上下文译出 |
| P0560-10 | `vmas – get_user_pages[_remote]()` | 同号 `src`；原文 `at last` 疑为 `at least`，按上下文译出 |
| P0560-11 | `mm – get_user_pages_remote()` | 同号 `src` |
| P0560-12a | `locked – get_user_pages_remote()` | 同号 `src`；跨页列表项上半；提取器误置代码围栏 |

## PDF 物理页 561

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0560-12b | `semaphore has been dropped` | 同号 `src`；跨页列表项下半 |
| P0561-01 | `All of the functions return` | 同号 `src` |
| P0561-02 | `8.1.3 Pinning Folios` | 同号 `src` |
| P0561-03 | `Pinning folios of userland memory` | 同号 `src` |
| P0561-04 | `If a folio is pinned there is no guarantee` | 同号 `src` |
| P0561-05 | `There are two means of pinning folios` | 同号 `src` |
| P0561-06 | `The former simply increments` | 同号 `src` |
| P0561-07 | `When deciding which interface` | 同号 `src` |
| P0561-08 | `Use get_*_user_pages*()` | 同号 `src` |
| P0561-09 | `Use pin_*_user_pages*()` | 同号 `src` |
| P0561-10 | `*. See the pin user pages documentation` | 同号 `src`；原文脚注 |

## PDF 物理页 562

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0562-01 | `The key users of the pin_*() functions` | 同号 `src` |
| P0562-02 | `THis is checked permit other parts` | 同号 `src`；原文语法残缺，谨慎按上下文译出 |
| P0562-03 | `Reclaim – Skips memory reclaim` | 同号 `src`；提取器误将末尾函数名置代码围栏 |
| P0562-04 | `procfs – The /proc/$pid/clear_refs logic` | 同号 `src` |
| P0562-05 | `Reverse mapping, clear anonymous exclusive` | 同号 `src` |
| P0562-06 | `Fork, avoid CoW on GUP pinned` | 同号 `src` |
| P0562-07 | `When FOLL_PIN is used` | 同号 `src` |
| P0562-08 | `The pinning and unpinning of GUP pinned folios` | 同号 `src` |
| P0562-09 | `The actual pinning of non-compound folios` | 同号 `src` |
| P0562-10 | `In this case, reference count increments/decrements` | 同号 `src`；PDF 原页确认 `2¹⁰`，提取文本丢上标 |
| P0562-11 | `However for compound folios` | 同号 `src` |
| P0562-12 | `*. DMA refers to Direct Memory Access` | 同号 `src`；原文脚注 |

## PDF 物理页 563

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0563-01 | Listing 8-14, lines 1473–1513 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0563-02 | `Listing 8-14: include/linux/mm.h` | 同号 `src` |
| P0563-03 | `Note the careful handling` | 同号 `src`；提取器误标标题 |

## PDF 物理页 564

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0564-01 | `A flag that is closely related to FOLL_PIN` | 同号 `src` |
| P0564-02 | `When FOLL_LONGTERM is used` | 同号 `src` |
| P0564-03 | `This also invokes some additional checks` | 同号 `src` |
| P0564-04 | `8.1.4 Follow Flags` | 同号 `src` |
| P0564-05 | `What we actually do with these mappings` | 同号 `src` |
| P0564-06 | `FOLL_GET` | 同号 `src` |
| P0564-07 | `FOLL_PIN` | 同号 `src` |
| P0564-08 | `FOLL_LONGTERM` | 同号 `src` |
| P0564-09 | `FOLL_TOUCH` | 同号 `src`；提取器误置代码围栏 |
| P0564-10 | `FOLL_HWPOISON` | 同号 `src` |
| P0564-11 | `FOLL_DUMP` | 同号 `src` |
| P0564-12 | `FOLL_FORCE` | 同号 `src` |

## PDF 物理页 565

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0565-01 | `FOLL_NOWAIT` | 同号 `src` |
| P0565-02 | `FOLL_NOFAULT` | 同号 `src` |
| P0565-03 | `FOLL_MIGRATION` | 同号 `src` |
| P0565-04 | `FOLL_REMOTE` | 同号 `src` |
| P0565-05 | `FOLL_ANON` | 同号 `src` |
| P0565-06 | `FOLL_SPLIT_PMD` | 同号 `src` |
| P0565-07 | `FOLL_WRITE` | 同号 `src` |
| P0565-08 | `FOLL_NUMA` | 同号 `src` |
| P0565-09 | `FOLL_TRIED` | 同号 `src` |
| P0565-10 | `FOLL_FAST_ONLY` | 同号 `src` |

## PDF 物理页 566

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0566-01 | Figure 8-1 flowchart and all labels | 同号 `src`；原页快照保留，辅助提取无法可靠恢复图例符号 |
| P0566-02 | `Figure 8-1: GUP functions` | 同号 `src` |
| P0566-03 | `Note that` | 同号 `src`；提取器误标标题 |
| P0566-04 | `Denotes non-static GUP functions` | 同号 `src`；图例符号见原页快照 |
| P0566-05 | `Denotes key functions` | 同号 `src`；图例符号见原页快照 |
| P0566-06 | `8.1.5 GUP Functions` | 同号 `src` |
| P0566-07 | `We will examine all of the code paths` | 同号 `src` |
| P0566-08 | `There are two key code paths` | 同号 `src` |
| P0566-09 | Listing 8-15, line 2229 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 567

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0567-01 | Listing 8-15, lines 2230–2254 | 同号 `src`；代码原文 |
| P0567-02 | `Listing 8-15: mm/gup.c` | 同号 `src` |
| P0567-03 | `This requires the mmap_lock read semaphore` | 同号 `src` |
| P0567-04 | Listing 8-16, lines 2089–2104 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 568

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0568-01 | Listing 8-16, lines 2105–2106 | 同号 `src`；代码原文 |
| P0568-02 | `Listing 8-16: mm/gup.c` | 同号 `src` |
| P0568-03 | `This enforces the rule` | 同号 `src`；提取器误标标题 |
| P0568-04 | `Examining the pin variant` | 同号 `src`；提取器误标标题 |
| P0568-05 | Listing 8-17, lines 3204–3235 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0568-06 | `Listing 8-17: mm/gup.c` | 同号 `src` |
| P0568-07 | `This performs a check to ensure` | 同号 `src` |
| P0568-08 | `Examining the remote variant` | 同号 `src`；提取器误标标题 |

## PDF 物理页 569

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0569-01 | Listing 8-18, lines 2138–2183 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 570

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0570-01 | Listing 8-18, lines 2184–2208 | 同号 `src`；代码原文 |
| P0570-02 | `Listing 8-18: mm/gup.c` | 同号 `src` |
| P0570-03 | `This again checks the flags` | 同号 `src` |
| P0570-04 | `Examining its pin equivalent` | 同号 `src`；提取器误标标题 |
| P0570-05 | Listing 8-19, lines 3164–3178 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 571

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0571-01 | Listing 8-19, lines 3179–3201 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0571-02 | `Listing 8-19: mm/gup.c` | 同号 `src` |
| P0571-03 | `This checks to ensure that` | 同号 `src` |
| P0571-04 | `Let’s examine it now` | 同号 `src`；提取器误标标题 |
| P0571-05 | Listing 8-20, lines 2109–2121 | 同号 `src`；代码原文，下页续；PDF 文字层函数签名折行 |

## PDF 物理页 572

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0572-01 | Listing 8-20, lines 2122–2136 | 同号 `src`；代码原文 |
| P0572-02 | `Listing 8-20: mm/gup.c` | 同号 `src` |
| P0572-03 | `If the FOLL_LONGTERM flag is set` | 同号 `src` |
| P0572-04 | `Since this function, as well as the others` | 同号 `src`；提取器误标标题 |
| P0572-05 | Listing 8-21, lines 2059–2080 | 同号 `src`；代码原文，下页续；PDF 文字层表达式折行 |

## PDF 物理页 573

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0573-01 | Listing 8-21, lines 2081–2087 | 同号 `src`；代码原文 |
| P0573-02 | `Listing 8-21: mm/gup.c` | 同号 `src` |
| P0573-03 | `Note that all invocations` | 同号 `src` |
| P0573-04 | `If the FOLL_LONGTERM flag is not set` | 同号 `src` |
| P0573-05 | `This is used by current_gfp_context()` | 同号 `src` |
| P0573-06 | `In each loop iterate` | 同号 `src` |
| P0573-07 | Listing 8-22, lines 1929–1950 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 574

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0574-01 | Listing 8-22, lines 1982–2017 | 同号 `src`；代码原文；含原书省略号与 PDF 文字层表达式折行 |
| P0574-02 | `Listing 8-22: mm/gup.c` | 同号 `src` |
| P0574-03 | `This is used to determine how many folios` | 同号 `src`；原书说迁移 `nonmovable folios`，与前后逻辑的可移动页矛盾，照录待复核 |
| P0574-04 | `This function has 3 different possible return values` | 同号 `src` |
| P0574-05 | `Therefore, if we succeed at migrating` | 同号 `src` |
| P0574-06 | `The first part of this function` | 同号 `src` |
| P0574-07 | `1. Check whether the folio` | 同号 `src` |
| P0574-08 | `2. If the folio is non-LRU` | 同号 `src` |

## PDF 物理页 575

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0575-01 | `3. Try to isolate the folio` | 同号 `src` |
| P0575-02 | `4. Append the folio` | 同号 `src`；提取器误标标题 |
| P0575-03 | `If, in this process no folios` | 同号 `src` |
| P0575-04 | `Examining folio_is_longterm_pinnable()` | 同号 `src`；提取器误置代码围栏 |
| P0575-05 | Listing 8-23, lines 1565–1568 | 同号 `src`；代码原文 |
| P0575-06 | `Listing 8-23: include/linux/mm.h` | 同号 `src` |
| P0575-07 | `Which invokes is_longterm_pinnable_page()` | 同号 `src`；提取器误标标题 |
| P0575-08 | Listing 8-24, lines 1539–1557 | 同号 `src`；代码原文，含原书省略号 |
| P0575-09 | `Listing 8-24: include/linux/mm.h` | 同号 `src` |
| P0575-10 | `By default, the zero page` | 同号 `src` |
| P0575-11 | Listing 8-25, lines 811–814 | 同号 `src`；代码原文，标题下页续 |
| P0575-12 | `*. See the reclaim chapter` | 同号 `src`；原文脚注 |

## PDF 物理页 576

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0576-01 | `Listing 8-25: include/linux/mmzone.h` | 同号 `src` |
| P0576-02 | `For the majority of examined pages` | 同号 `src` |
| P0576-03 | `Once the list of movable pages is established` | 同号 `src`；提取器误标标题 |
| P0576-04 | Listing 8-26, lines 2019–2049 | 同号 `src`；代码原文；PDF 文字层函数调用折行 |
| P0576-05 | `Listing 8-26: mm/gup.c` | 同号 `src` |
| P0576-06 | `This starts by relinquishing` | 同号 `src` |

## PDF 物理页 577

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0577-01 | `If we have at least some pages to move` | 同号 `src` |
| P0577-02 | `8.1.5.1 Unlocked GUP Functions` | 同号 `src`；提取器将标题与正文并作一段 |
| P0577-03 | `We have now examined the key non-fast interfaces` | 同号 `src` |
| P0577-04 | Listing 8-27, lines 2892–2913 | 同号 `src`；代码原文；PDF 文字层函数签名折行 |
| P0577-05 | `Listing 8-27: mm/gup.c` | 同号 `src` |
| P0577-06 | `This simply invokes __gup_longterm_locked()` | 同号 `src` |
| P0577-07 | Listing 8-28, lines 2257–2261 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 578

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0578-01 | Listing 8-28, lines 2262–2294 | 同号 `src`；代码原文 |
| P0578-02 | `Listing 8-28: mm/gup.c` | 同号 `src` |
| P0578-03 | `Again, this defers the heavy lifting` | 同号 `src` |
| P0578-04 | `Finally, the GUP-pinned variant` | 同号 `src` |
| P0578-05 | Listing 8-29, lines 3238–3240 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 579

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0579-01 | Listing 8-29, lines 3241–3255 | 同号 `src`；代码原文 |
| P0579-02 | `Listing 8-29: mm/gup.c` | 同号 `src` |
| P0579-03 | `8.1.5.2 Core Non-Fast GUP Functions` | 同号 `src`；提取器将标题与正文并作一段 |
| P0579-04 | `All non-fast GUP functions eventually` | 同号 `src` |
| P0579-05 | Listing 8-30, lines 1383–1405 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 580

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0580-01 | Listing 8-30, lines 1406–1427 | 同号 `src`；代码原文；PDF 文字层注释折行 |
| P0580-02 | `Listing 8-30: mm/gup.c` | 同号 `src` |
| P0580-03 | `We perform some sanity checks` | 同号 `src` |
| P0580-04 | `The lock parameter determines` | 同号 `src` |
| P0580-05 | `When this flag is set` | 同号 `src`；原书 `t make` 疑为 `to make`，按可核实含义译出 |
| P0580-06 | `Only functions which can handle` | 同号 `src` |
| P0580-07 | `Examining the remainder of the function` | 同号 `src` |
| P0580-08 | Listing 8-31, lines 1422–1423 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 581

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0581-01 | Listing 8-31, lines 1424–1472 | 同号 `src`；代码原文，下页续；PDF 文字层注释折行 |

## PDF 物理页 582

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0582-01 | Listing 8-31, lines 1473–1513 | 同号 `src`；代码原文 |
| P0582-02 | `Listing 8-31: mm/gup.c` | 同号 `src` |
| P0582-03 | `The logic is as follows` | 同号 `src`；提取器误标标题 |
| P0582-04 | `1. Attempt to process nr_pages` | 同号 `src`；提取器误标标题 |

## PDF 物理页 583

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0583-01 | `2. Assert that neither an error occurred` | 同号 `src` |
| P0583-02 | `3. Update nr_pages and pages_done` | 同号 `src` |
| P0583-03 | `4. We are now in the position` | 同号 `src` |
| P0583-04 | `5. If the pages array` | 同号 `src` |
| P0583-05 | `6. Check to see if a fatal signal` | 同号 `src` |
| P0583-06 | `7. Attempt to reacquire` | 同号 `src` |
| P0583-07 | `8. Try to process` | 同号 `src` |
| P0583-08 | `9. On success` | 同号 `src` |
| P0583-09 | `Now we will examine` | 同号 `src` |
| P0583-10 | Listing 8-32, lines 1080–1094 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 584

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0584-01 | Listing 8-32, lines 1095–1141 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 585

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0585-01 | Listing 8-32, lines 1142–1162 | 同号 `src`；代码原文 |
| P0585-02 | `Listing 8-32: mm/gup.c` | 同号 `src` |
| P0585-03 | `This starts by initialising local variables` | 同号 `src` |
| P0585-04 | `The key points here are` | 同号 `src` |
| P0585-05 | `Finally, FOLL_NUMA is specified` | 同号 `src` |
| P0585-06 | Listing 8-33, lines 1164–1170 | 同号 `src`；代码原文，下页续 |
| P0585-07 | `*. NUMA balancing is a process` | 同号 `src`；原文脚注 |

## PDF 物理页 586

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0586-01 | Listing 8-33, lines 1171–1240 | 同号 `src`；代码原文，下页续；含原书省略号与 PDF 文字层注释折行 |

## PDF 物理页 587

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0587-01 | Listing 8-33, lines 1241–1272 | 同号 `src`；代码原文，含原书省略号 |
| P0587-02 | `Listing 8-33: mm/gup.c` | 同号 `src` |
| P0587-03 | `The logic is as follows` | 同号 `src` |
| P0587-04 | `1. If necessary, retrieve` | 同号 `src` |
| P0587-05 | `2. If a fatal signal is pending` | 同号 `src` |
| P0587-06 | `3. We walk the page tables` | 同号 `src` |

## PDF 物理页 588

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0588-01 | `4. If either the page` | 同号 `src` |
| P0588-02 | `5. If the faulting in succeeds` | 同号 `src` |
| P0588-03 | `6. If the faulting in fails` | 同号 `src` |
| P0588-04 | `7. If follow_page_mask() returned` | 同号 `src` |
| P0588-05 | `8. If the follow operation` | 同号 `src` |
| P0588-06 | `9. If we succeeded in retrieving` | 同号 `src` |
| P0588-07 | `10. If the user requires` | 同号 `src` |
| P0588-08 | `11. We increment i` | 同号 `src` |
| P0588-09 | `12. Finally, if any pages` | 同号 `src` |
| P0588-10 | `Returning to check_vma_flags()` | 同号 `src` |
| P0588-11 | Listing 8-34, lines 1027–1031 | 同号 `src`；代码原文，下页续；PDF 文字层函数签名折行 |

## PDF 物理页 589

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0589-01 | Listing 8-34, lines 1032–1078 | 同号 `src`；代码原文；原书省略号及 PDF 文字层注释折行 |
| P0589-02 | `Listing 8-34: mm/gup.c` | 同号 `src` |
| P0589-03 | `This performs sanity checks` | 同号 `src` |
| P0589-04 | `An error is returned if` | 同号 `src`；提取器误标标题 |

## PDF 物理页 590

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0590-01 | `Either VM_IO or VM_PFNMAP` | 同号 `src` |
| P0590-02 | `The FOLL_ANON GUP flag` | 同号 `src`；提取器误标标题 |
| P0590-03 | `The VMA is read-only` | 同号 `src` |
| P0590-04 | `The VMA does not permit reading` | 同号 `src` |
| P0590-05 | `The architecture-specific check` | 同号 `src`；提取器误标标题 |
| P0590-06 | `8.1.6 Walking Page Tables` | 同号 `src` |
| P0590-07 | `In order to obtain the underlying` | 同号 `src` |
| P0590-08 | Listing 8-35, lines 820–846 | 同号 `src`；代码原文，下页续；含原书省略号 |

## PDF 物理页 591

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0591-01 | Listing 8-35, lines 847–882 | 同号 `src`；代码原文，含原书省略号 |
| P0591-02 | `Listing 8-35: mm/gup.c` | 同号 `src` |
| P0591-03 | `On each occasion when a page table entry` | 同号 `src` |
| P0591-04 | Listing 8-36, lines 444–459 | 同号 `src`；代码原文 |
| P0591-05 | `Listing 8-36: mm/gup.c` | 同号 `src` |
| P0591-06 | `At each of the page table levels` | 同号 `src` |
| P0591-07 | `Examining follow_p4d_mask()` | 同号 `src`；提取器误标标题 |
| P0591-08 | Listing 8-37, lines 794–802 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 592

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0592-01 | Listing 8-37, lines 803–818 | 同号 `src`；代码原文 |
| P0592-02 | `Listing 8-37: mm/gup.c` | 同号 `src` |
| P0592-03 | `As you can see` | 同号 `src` |
| P0592-04 | Listing 8-38, lines 754–792 | 同号 `src`；代码原文，含原书省略号 |
| P0592-05 | `Listing 8-38: mm/gup.c` | 同号 `src` |
| P0592-06 | `Finally, follow_pmd_mask()` | 同号 `src`；提取器误标标题 |
| P0592-07 | Listing 8-39, lines 646–654 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 593

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0593-01 | Listing 8-39, lines 655–752 | 同号 `src`；代码原文，含原书省略号 |
| P0593-02 | `Listing 8-39: mm/gup.c` | 同号 `src` |
| P0593-03 | `Here we defer` | 同号 `src`；提取器误标标题 |
| P0593-04 | Listing 8-40, lines 519–559 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 594

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0594-01 | Listing 8-40, line 560 | 同号 `src`；代码原文 |
| P0594-02 | `Listing 8-40: mm/gup.c` | 同号 `src` |
| P0594-03 | `We first assert` | 同号 `src` |
| P0594-04 | `Should the PTE` | 同号 `src` |
| P0594-05 | `If we have got this far` | 同号 `src` |
| P0594-06 | Listing 8-41, lines 562–605 | 同号 `src`；代码原文，含原书省略号 |

## PDF 物理页 595

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0595-01 | `Listing 8-41: mm/gup.c` | 同号 `src` |
| P0595-02 | `Firstly, if the FOLL_WRITE` | 同号 `src` |
| P0595-03 | Listing 8-42, lines 481–517 | 同号 `src`；代码原文；PDF 文字层折行 |
| P0595-04 | `Listing 8-42: mm/gup.c` | 同号 `src` |

## PDF 物理页 596

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0596-01 | `This starts by checking` | 同号 `src` |
| P0596-02 | `All other cases apply` | 同号 `src`；原书称 `not exclusively anonymous`，与清单中 `PageAnonExclusive(page)` 条件相反，忠实译出待复核 |
| P0596-03 | `This is a corner case` | 同号 `src` |
| P0596-04 | `Finally we consider` | 同号 `src` |
| P0596-05 | Listing 8-43, lines 461–479 | 同号 `src`；代码原文 |
| P0596-06 | `Listing 8-43: mm/gup.c` | 同号 `src` |
| P0596-07 | `This marks the PTE` | 同号 `src` |
| P0596-08 | `Returning to the follow_page_pte()` | 同号 `src` |

## PDF 物理页 597

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0597-01 | Listing 8-44, lines 2968–3005 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0597-02 | `Listing 8-44: include/linux/mm.h` | 同号 `src` |
| P0597-03 | `GUP sharing* deals` | 同号 `src` |
| P0597-04 | `*. Added in commit a7f226604170` | 同号 `src`；脚注 |

## PDF 物理页 598

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0598-01 | `This issue is resolved by` | 同号 `src` |
| P0598-02 | `Finally, once this is complete` | 同号 `src` |
| P0598-03 | Listing 8-45, lines 607–644 | 同号 `src`；代码原文，PDF 文字层折行 |

## PDF 物理页 599

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0599-01 | `Listing 8-45: mm/gup.c` | 同号 `src` |
| P0599-02 | `The actual pinning is performed` | 同号 `src`；原书称 `FOLL_DIRTY`，而清单检验 `FOLL_WRITE`，照录待复核 |
| P0599-03 | `Finally, the PTE lock` | 同号 `src`；提取器误标标题 |
| P0599-04 | `Examining try_grab_page()` | 同号 `src`；提取器误置代码围栏 |
| P0599-05 | Listing 8-46, lines 184–216 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 600

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0600-01 | Listing 8-46, lines 217–229 | 同号 `src`；代码原文 |
| P0600-02 | `Listing 8-46: mm/gup.c` | 同号 `src` |
| P0600-03 | `This starts by obtaining` | 同号 `src` |
| P0600-04 | `The FOLL_GET case is simple` | 同号 `src` |
| P0600-05 | `For order-0 folios` | 同号 `src`；PDF 文字层 `2¹⁰` 丢上标，按原页确认 |
| P0600-06 | `8.1.7 Faulting in Pages` | 同号 `src` |
| P0600-07 | `The actual faulting in` | 同号 `src`；提取器误标标题 |
| P0600-08 | Listing 8-47, lines 955–969 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 601

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0601-01 | Listing 8-47, lines 970–1015 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 602

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0602-01 | Listing 8-47, lines 1016–1025 | 同号 `src`；代码原文 |
| P0602-02 | `Listing 8-47: mm/gup.c` | 同号 `src` |
| P0602-03 | `This starts by checking whether` | 同号 `src` |
| P0602-04 | `The FAULT_FLAG_WRITE and` | 同号 `src`；提取器误置代码围栏 |
| P0602-05 | `If the locked parameter` | 同号 `src` |
| P0602-06 | `if the FOLL_NOWAIT flag` | 同号 `src` |
| P0602-07 | `Finally, if the unshare` | 同号 `src` |
| P0602-08 | `With all of this set up` | 同号 `src` |
| P0602-09 | `Once the actual faulting in` | 同号 `src` |
| P0602-10 | `VM_FAULT_COMPLETED` | 同号 `src`；列表项 |
| P0602-11 | `VM_FAULT_ERROR` | 同号 `src`；列表项 |
| P0602-12 | `VM_FAULT_RETRY` | 同号 `src`；列表项；原书 `retrieved` 疑为 `retried` |
| P0602-13 | `8.1.8 Fast GUP Functions` | 同号 `src` |
| P0602-14 | `The fast GUP path` | 同号 `src` |
| P0602-15 | `These differ from` | 同号 `src` |

## PDF 物理页 603

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0603-01 | `There is no means` | 同号 `src`；列表项 |
| P0603-02 | `The get_*() variants` | 同号 `src`；提取器误标标题 |
| P0603-03 | `Unless the *_user_pages_fast_only()` | 同号 `src`；列表项 |
| P0603-04 | `Only a subset of flags` | 同号 `src`；提取器误标标题 |
| P0603-05 | `Table 8-2: GUP flag validity` | 同号 `src` |
| P0603-06 | Table 8-2, 17 flag rows | 同号 `src`；对照 PDF 快照，保留原页图像引用 |
| P0603-07 | `Examining get_user_pages_fast()` | 同号 `src`；提取器误置代码围栏 |
| P0603-08 | Listing 8-48, lines 3061–3074 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 604

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0604-01 | Listing 8-48, lines 3075–3091 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0604-02 | `Listing 8-48: mm/gup.c` | 同号 `src` |
| P0604-03 | `This checks is_valid_gup_flags()` | 同号 `src` |
| P0604-04 | `Note that this form` | 同号 `src` |
| P0604-05 | Listing 8-49, lines 3012–3028 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 605

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0605-01 | Listing 8-49, lines 3029–3058 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0605-02 | `Listing 8-49: mm/gup.c` | 同号 `src` |
| P0605-03 | `This sets FOLL_FAST_ONLY` | 同号 `src` |
| P0605-04 | `Similarly, the GUP pin variants` | 同号 `src`；提取器误标标题 |
| P0605-05 | Listing 8-50, lines 3094–3103 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 606

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0606-01 | Listing 8-50, lines 3104–3122 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0606-02 | `Listing 8-50: mm/gup.c` | 同号 `src` |
| P0606-03 | `And the fast path only equivalent` | 同号 `src`；提取器误标标题 |
| P0606-04 | Listing 8-51, lines 3125–3147 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 607

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0607-01 | Listing 8-51, lines 3148–3161 | 同号 `src`；代码原文 |
| P0607-02 | `Listing 8-51: mm/gup.c` | 同号 `src` |
| P0607-03 | `Each of these ultimately invoke` | 同号 `src` |
| P0607-04 | Listing 8-52, lines 2964–2991 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 608

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0608-01 | Listing 8-52, lines 2992–3010 | 同号 `src`；代码原文 |
| P0608-02 | `Listing 8-52: mm/gup.c` | 同号 `src` |
| P0608-03 | `This asserts that the flags` | 同号 `src`；原书称图 8-2，附近是表 8-2，照录待复核 |
| P0608-04 | `Then we indicate that a lock` | 同号 `src` |
| P0608-05 | `If fewer than expected pages` | 同号 `src`；原书称 `__gup_longterm_locked()`，代码调用 `__gup_longterm_unlocked()`，照录待复核 |
| P0608-06 | `If we do fall back` | 同号 `src` |
| P0608-07 | `Examining lockless_pages_from_mm()` | 同号 `src`；提取器误置代码围栏 |
| P0608-08 | Listing 8-53, lines 2915–2925 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 609

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0609-01 | Listing 8-53, lines 2926–2962 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0609-02 | `Listing 8-53: mm/gup.c` | 同号 `src` |
| P0609-03a | `The whole idea here` (first part) | 同号 `src`；下页续同一段；提取器误标标题 |

## PDF 物理页 610

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0609-03b | `freed beneath us` | 同号 `src`；接续上页同一段 |
| P0610-01 | `Given we do not possess` | 同号 `src` |
| P0610-02 | `We check the state` | 同号 `src` |
| P0610-03 | `See the sequence counter` | 同号 `src` |
| P0610-04 | `Once gup_pgd_range() is complete` | 同号 `src` |
| P0610-05 | `This race condition aside` | 同号 `src` |
| P0610-06 | `Prior to this` | 同号 `src` |
| P0610-07 | `Similar to the non-fast path` | 同号 `src` |
| P0610-08 | Listing 8-54, lines 2849–2871 | 同号 `src`；代码原文，下页续，含原书省略号 |
| P0610-09 | `*. See commit 57efa1fe5957` | 同号 `src`；脚注 |

## PDF 物理页 611

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0611-01 | Listing 8-54, lines 2872–2873 | 同号 `src`；代码原文 |
| P0611-02 | `Listing 8-54: mm/gup.c` | 同号 `src` |
| P0611-03 | `This iterates through the input range` | 同号 `src` |
| P0611-04 | Listing 8-55, lines 2824–2847 | 同号 `src`；代码原文，含原书省略号 |
| P0611-05 | `Listing 8-55: mm/gup.c` | 同号 `src` |
| P0611-06 | `One difference here` | 同号 `src` |
| P0611-07 | `Examining the same function` | 同号 `src`；提取器误标标题 |
| P0611-08 | Listing 8-56, lines 2796–2804 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 612

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0612-01 | Listing 8-56, lines 2805–2822 | 同号 `src`；代码原文，含原书省略号 |
| P0612-02 | `Listing 8-56: mm/gup.c` | 同号 `src` |
| P0612-03 | `And for PMD` | 同号 `src`；提取器误标标题 |
| P0612-04 | Listing 8-57, lines 2753–2794 | 同号 `src`；代码原文，含原书省略号 |
| P0612-05 | `Listing 8-57: mm/gup.c` | 同号 `src` |
| P0612-06 | `And finally we arrive` | 同号 `src`；提取器误标标题 |
| P0612-07 | Listing 8-58, lines 2348–2352 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 613

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0613-01 | Listing 8-58, lines 2353–2408 | 同号 `src`；代码原文，下页续；含原书省略号 |

## PDF 物理页 614

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0614-01 | Listing 8-58, lines 2415–2451 | 同号 `src`；代码原文，含原书省略号 |
| P0614-02 | `Listing 8-58: mm/gup.c` | 同号 `src` |
| P0614-03 | `This follows the typical pattern` | 同号 `src` |
| P0614-04 | `Note, again, that mapping` | 同号 `src` |
| P0614-05 | `In all cases where` | 同号 `src`；原书 `nr_Pages` 照录 |
| P0614-06 | `The function will exit` | 同号 `src` |
| P0614-07 | `Since we cannot fault pages in` | 同号 `src` |

## PDF 物理页 615

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0615-01 | `The most pertinent check` | 同号 `src` |
| P0615-02 | `We assert that the PFN` | 同号 `src` |
| P0615-03 | `We then are able` | 同号 `src`；提取器误标标题 |
| P0615-04 | `We then perform` | 同号 `src` |
| P0615-05 | `After we pinned this page` | 同号 `src` |
| P0615-06 | `After this, we check` | 同号 `src` |
| P0615-07 | `Finally, we set` | 同号 `src` |
| P0615-08 | `Coming back to try_grab_folio()` | 同号 `src`；提取器误置代码围栏 |
| P0615-09 | Listing 8-59, lines 98–125 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 616

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0616-01 | Listing 8-59, lines 126–168 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0616-02 | `Listing 8-59: mm/gup.c` | 同号 `src` |

## PDF 物理页 617

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0617-01 | `The FOLL_GET case` | 同号 `src` |
| P0617-02 | `In the case of a FOLL_PIN` | 同号 `src` |
| P0617-03 | `As with FOLL_GET` | 同号 `src` |
| P0617-04 | `Finally, similar, to try_grab_page()` | 同号 `src` |
| P0617-05 | `Examining try_get_folio()` | 同号 `src`；提取器误标标题 |
| P0617-06 | Listing 8-60, lines 65–96 | 同号 `src`；代码原文，含原书省略号 |
| P0617-07 | `Listing 8-60: mm/gup.c` | 同号 `src` |

## PDF 物理页 618

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0618-01 | `The key operation here` | 同号 `src` |
| P0618-02 | `It's out of scope here` | 同号 `src` |
| P0618-03 | `8.1.9 GUP Helper Functions` | 同号 `src` |
| P0618-04 | `There are a number of parts` | 同号 `src` |
| P0618-05 | `The header file include/linux/mm.h` | 同号 `src` |
| P0618-06 | Listing 8-61, lines 1645–1672 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 619

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0619-01 | Listing 8-61, lines 1673–1703 | 同号 `src`；代码原文 |
| P0619-02 | `Listing 8-61: mm/gup.c` | 同号 `src` |
| P0619-03 | `This acquires a read lock` | 同号 `src` |
| P0619-04 | Listing 8-62, lines 1515–1523 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 620

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0620-01 | Listing 8-62, lines 1524–1570 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 621

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0621-01 | Listing 8-62, lines 1571–1580 | 同号 `src`；代码原文 |
| P0621-02 | `Listing 8-62: mm/gup.c` | 同号 `src` |
| P0621-03 | `We won't examine this too closely` | 同号 `src` |
| P0621-04 | `8.2 Userland Memory Manipulation APIs` | 同号 `src` |
| P0621-05 | `8.2.1 mlock()` | 同号 `src` |
| P0621-06 | `The mlock() system call allows` | 同号 `src` |
| P0621-07 | `The practical upshot` | 同号 `src` |
| P0621-08 | `The mlock2() system call` | 同号 `src` |
| P0621-09 | `The munlock() system call` | 同号 `src`；原书称 `mlockall()` 锁定系统全部内存，照录待复核 |
| P0621-10 | `The mlockall() system call can` | 同号 `src` |
| P0621-11a | `By default, locking memory` | 同号 `src`；下页续同一段 |

## PDF 物理页 622

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0621-11b | `and MCL_ONFAULT flags` | 同号 `src`；接续上页同一段 |
| P0622-01 | `The locking functionality` | 同号 `src` |
| P0622-02 | `The mlock() system call is implemented` | 同号 `src` |
| P0622-03 | Listing 8-63, lines 615–618 | 同号 `src`；代码原文 |
| P0622-04 | `Listing 8-63: mm/mlock.c` | 同号 `src` |
| P0622-05 | `The mlock() system call defers` | 同号 `src` |
| P0622-06 | `The mlock2() system call is similar` | 同号 `src` |
| P0622-07 | Listing 8-64, lines 620–631 | 同号 `src`；代码原文 |
| P0622-08 | `Listing 8-64: mm/mlock.c` | 同号 `src` |
| P0622-09 | `The mlock2() system call behaves` | 同号 `src` |
| P0622-10 | `The munlock() system call is implemented` | 同号 `src` |

## PDF 物理页 623

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0623-01 | Listing 8-65, lines 633–648 | 同号 `src`；代码原文 |
| P0623-02 | `Listing 8-65: mm/mlock.c` | 同号 `src` |
| P0623-03 | `The munlock() system call first` | 同号 `src` |
| P0623-04 | `The entire range is page-aligned` | 同号 `src`；提取器误标标题 |
| P0623-05 | `A write lock on` | 同号 `src` |
| P0623-06 | `For the sake of brevity` | 同号 `src` |
| P0623-07 | Listing 8-66, lines 568–581 | 同号 `src`；代码原文，下页续；原书 `tatic` 照录 |

## PDF 物理页 624

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0624-01 | Listing 8-66, lines 582–613 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0624-02 | `Listing 8-66: mm/mlock.c` | 同号 `src` |
| P0624-03 | `In do_mlock() we start` | 同号 `src` |
| P0624-04 | Listing 8-67, lines 40–47 | 同号 `src`；代码原文 |

## PDF 物理页 625

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0625-01 | `Listing 8-67: mm/mlock.c` | 同号 `src` |
| P0625-02 | `In can_do_mlock()` | 同号 `src` |
| P0625-03 | `However if this is the case` | 同号 `src` |
| P0625-04 | `Returning to do_mlock()` | 同号 `src` |
| P0625-05 | `We attempt to acquire` | 同号 `src` |
| P0625-06 | `With all checks passing` | 同号 `src` |
| P0625-07 | `With the lock relinquished` | 同号 `src` |
| P0625-08 | `Importantly, populate_vma_page_range()` | 同号 `src` |
| P0625-09 | `We examine the invoked` | 同号 `src` |
| P0625-10 | Listing 8-68, lines 468–491 | 同号 `src`；代码原文，下页续；原书 `tatic` 照录 |

## PDF 物理页 626

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0626-01 | Listing 8-68, lines 492–515 | 同号 `src`；代码原文，PDF 文字层折行 |
| P0626-02 | `Listing 8-68: mm/mlock.c` | 同号 `src` |
| P0626-03 | `The apply_vma_lock_flags()` | 同号 `src` |
| P0626-04 | `We then iterate` | 同号 `src` |
| P0626-05 | `Doing it this way` | 同号 `src` |
| P0626-06 | `We specify tmp` | 同号 `src` |
| P0626-07 | `After this, we exit` | 同号 `src` |

## PDF 物理页 627

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0627-01 | `The mlock_fixup() function` | 同号 `src` |
| P0627-02 | `For brevity` | 同号 `src` |
| P0627-03 | `8.2.2 mprotect()` | 同号 `src` |
| P0627-04 | `The mprotect() system call` | 同号 `src` |
| P0627-05 | `The mprotect() system call ultimately` | 同号 `src` |
| P0627-06 | `As the behaviour of mprotect()` | 同号 `src` |
| P0627-07 | `8.2.3 mremap()` | 同号 `src` |
| P0627-08 | `The mremap() system call` | 同号 `src` |
| P0627-09 | `By default, this operation` | 同号 `src`；原句括号未闭合 |
| P0627-10 | `However, there is a flags field` | 同号 `src` |
| P0627-11 | `If, however, the user` | 同号 `src` |
| P0627-12 | `Finally, the MREMAP_FIXED flag` | 同号 `src` |
| P0627-13 | `The kernel implementation` | 同号 `src` |

## PDF 物理页 628

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0628-01 | `8.2.4 madvise()` | 同号 `src` |
| P0628-02 | `The madvise() system call is used` | 同号 `src` |
| P0628-03 | `As a result` | 同号 `src` |
| P0628-04 | `The reason the kernel exposes` | 同号 `src` |
| P0628-05 | `We examine the userland interface` | 同号 `src` |
| P0628-06 | Listing 8-69, API declaration | 同号 `src`；代码原文 |
| P0628-07 | `Listing 8-69: madvise()` | 同号 `src` |
| P0628-08 | `As with all kernel memory interfaces` | 同号 `src` |
| P0628-09 | `What the function does depends` | 同号 `src` |
| P0628-10 | `MADV_RANDOM` | 同号 `src` |
| P0628-11 | `MADV_SEQUENTIAL` | 同号 `src`；原书称设置 `VM_RAND_READ`，照录待复核 |
| P0628-12 | `MADV_NORMAL` | 同号 `src`；提取器错分代码围栏 |
| P0628-13 | `MADV_WILLNEED` | 同号 `src` |
| P0628-14a | `MADV_DONTNEED` (first part) | 同号 `src`；下页续 |

## PDF 物理页 629

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0628-14b | `it will be the zero page` | 同号 `src`；接续上页 |
| P0629-01 | `MADV_DONTNEED_LOCKED` | 同号 `src`；提取器错分代码围栏 |
| P0629-02 | `MADV_FREE` | 同号 `src` |
| P0629-03 | `MADV_REMOVE` | 同号 `src` |
| P0629-04 | `MADV_DONTFORK` | 同号 `src` |
| P0629-05 | `MADV_DOFORK` | 同号 `src` |
| P0629-06 | `MADV_WIPEONFORK` | 同号 `src` |
| P0629-07 | `MADV_KEEPONFORK` | 同号 `src`；提取器错分代码围栏 |
| P0629-08 | `MADV_HWPOISON` | 同号 `src` |
| P0629-09 | `MADV_SOFT_OFFLINE` | 同号 `src` |
| P0629-10 | `MADV_MERGEABLE` | 同号 `src` |
| P0629-11 | `MADV_UNMERGEABLE` | 同号 `src`；提取器错分代码围栏 |
| P0629-12 | `MADV_HUGEPAGE` | 同号 `src` |
| P0629-13 | `MADV_NOHUGEPAGE` | 同号 `src` |
| P0629-14 | `MADV_DONTDUMP` | 同号 `src`；提取器错分代码围栏 |
| P0629-15 | `MADV_DODUMP` | 同号 `src` |

## PDF 物理页 630

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0630-01 | `MADV_COLD` | 同号 `src` |
| P0630-02 | `MADV_PAGEOUT` | 同号 `src` |
| P0630-03 | `MADV_POPULATE_READ` | 同号 `src` |
| P0630-04 | `MADV_POPULATE_WRITE` | 同号 `src`；提取器错分代码围栏 |
| P0630-05 | `Note that in addition` | 同号 `src` |
| P0630-06 | `The madvise() system call is implemented` | 同号 `src` |
| P0630-07 | Listing 8-70, lines 1371–1404 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 631

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0631-01 | Listing 8-70, lines 1405–1422 | 同号 `src`；代码原文，含原书省略号 |
| P0631-02 | `Listing 8-70: mm/madvise.c` | 同号 `src` |
| P0631-03 | `We can see that in do_madvise()` | 同号 `src` |
| P0631-04 | `In addition, we perform` | 同号 `src` |
| P0631-05 | Listing 8-71, lines 1131–1150 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 632

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0632-01 | Listing 8-71, lines 1151–1170 | 同号 `src`；代码原文 |
| P0632-02 | `Listing 8-71: mm/madvise.c` | 同号 `src` |
| P0632-03 | `This ensures that the specified` | 同号 `src` |
| P0632-04 | `We then invoke madvise_need_mmap_write()` | 同号 `src` |
| P0632-05 | Listing 8-72, lines 45–60 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 633

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0633-01 | Listing 8-72, lines 61–67 | 同号 `src`；代码原文 |
| P0633-02 | `Listing 8-72: mm/madvise.c` | 同号 `src` |
| P0633-03 | `In order to be conservative` | 同号 `src` |
| P0633-04 | `Once we've determined` | 同号 `src` |
| P0633-05 | Listing 8-73, lines 1193–1222 | 同号 `src`；代码原文，下页续；PDF 文字层折行 |

## PDF 物理页 634

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0634-01 | Listing 8-73, lines 1223–1250 | 同号 `src`；代码原文 |
| P0634-02 | `Listing 8-73: mm/madvise.c` | 同号 `src` |
| P0634-03 | `The madvise_walk_vmas() function iterates` | 同号 `src` |
| P0634-04 | `We start by using find_vma_prev()` | 同号 `src` |
| P0634-05 | `If the start address exceeds` | 同号 `src` |
| P0634-06 | `We then enter a loop` | 同号 `src` |
| P0634-07 | `If no VMA can be found` | 同号 `src` |
| P0634-08a | `Since find_vma_prev()` (first part) | 同号 `src`；下页续同一段 |

## PDF 物理页 635

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0634-08b | `the specified address` | 同号 `src`；接续上页同一段 |
| P0635-01 | `madvise_walk_vmas() addresses this` | 同号 `src` |
| P0635-02 | `We then set tmp` | 同号 `src` |
| P0635-03 | `Note that we pass` | 同号 `src` |
| P0635-04 | `At this point we reset` | 同号 `src` |
| P0635-05 | `Since the prev value` | 同号 `src` |
| P0635-06 | `We check whether we have completed` | 同号 `src` |
| P0635-07 | `Finally, we either use prev` | 同号 `src` |
| P0635-08 | `For more on VMA traversal` | 同号 `src` |
| P0635-09 | `The only other function` | 同号 `src` |
| P0635-10 | Listing 8-74, lines 987–1001 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 636

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0636-01 | Listing 8-74, lines 1002–1048 | 同号 `src`；代码原文，下页续 |

## PDF 物理页 637

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0637-01 | Listing 8-74, lines 1049–1079 | 同号 `src`；代码原文 |
| P0637-02 | `Listing 8-74: mm/madvise.c` | 同号 `src` |
| P0637-03 | `We won't examine the details` | 同号 `src` |
| P0637-04 | Listing 8-75, lines 133–140 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 638

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0638-01 | Listing 8-75, lines 141–186 | 同号 `src`；代码原文，下页续，PDF 文字层折行 |

## PDF 物理页 639

| 单元 | 原文起始／内容 | 译文位置 |
|---|---|---|
| P0639-01 | Listing 8-75, lines 187–192 | 同号 `src`；代码原文 |
| P0639-02 | `Listing 8-75: mm/madvise.c` | 同号 `src` |
| P0639-03 | `The madvise_update_vma() function assumes` | 同号 `src` |
| P0639-04 | `Otherwise, we need to determine` | 同号 `src` |
| P0639-05 | `The merging of the VMA` | 同号 `src`；原书 `Listing ??` 占位符照录待复核 |
| P0639-06 | `At this stage we have explored` | 同号 `src` |
