<!-- page: 1 -->

<!-- src: P0001-01..P0001-02 -->
# 早期访问版

<!-- src: P0001-03..P0001-08 -->
![Image from PDF page 1](../images/page-0001-image-01.png)

![Image from PDF page 1](../images/page-0001-image-02.jpeg)

![Image from PDF page 1](../images/page-0001-image-03.jpeg)

![Image from PDF page 1](../images/page-0001-image-04.jpeg)

![Image from PDF page 1](../images/page-0001-image-05.jpeg)

![Image from PDF page 1](../images/page-0001-image-06.jpeg)

<!-- src: P0001-09; PDF text layer additionally contains THE LINUX -->
# 《The Linux Memory Manager》（Linux 内存管理器）

<!-- src: P0001-10 -->
Lorenzo Stoakes

<!-- src: P0001-11 -->
### 占位文字，非最终版本

<!-- src: P0001-12 -->
®

<!-- src: P0001-13 -->
![Vector illustrations or tables on PDF page 1](../images/page-0001-vector-snapshot.png)

<!-- page: 2 -->

<!-- src: P0002-01..P0002-02 -->
# No Starch Press 早期访问计划：欢迎反馈！

<!-- src: P0002-03 -->
早期访问计划使你能够在一本即将出版的书仍处于编辑和制作阶段时，阅读其中相当多的内容；因此，你可能会发现想要提出意见的错误或其他问题。不过，尽管我们衷心感谢你在本书早期访问阶段提供反馈，在决定报告哪些问题时，仍请审慎判断。

<!-- src: P0002-04 -->
在早期访问阶段，我们最希望收到与内容有关的反馈，包括给作者的一般意见、技术错误、版本方面的疑虑，以及其他较高层次的问题和观察。由于这些书尚处于草稿阶段，我们已经知道其中可能有拼写错误、语法错误、缺失的图片或图注、版面问题，以及占位文字。无须报告这些问题；它们都会在之后的文字编辑、校对和排版过程中得到纠正。另请注意，在本书完成之前，任何在线资源都可能尚未开放。

<!-- src: P0002-05 -->
如果你遇到想要报告的错误（勘误），请填写本 Google 表单，以便我们审阅你的意见。

<!-- page: 3 -->

<!-- src: P0003-01 -->
### 《The Linux Memory Manager》（Linux 内存管理器）

<!-- src: P0003-02 -->
### Lorenzo Stoakes

<!-- src: P0003-03 -->
### 早期访问版，2025 年 2 月 7 日

<!-- src: P0003-04 -->
版权所有 © 2025 Lorenzo Stoakes。

<!-- src: P0003-05 -->
保留所有权利。未经版权所有者和出版商事先书面许可，不得以任何形式或任何方式复制或传播本作品的任何部分；这些方式包括电子或机械方式、影印、录音，以及任何信息存储或检索系统。

<!-- src: P0003-06 -->
ISBN-13：978-1-7185-0446-2（纸质版）；ISBN-13：978-1-7185-0447-9（电子版）。

<!-- src: P0003-07 -->
®

<!-- src: P0003-08 -->
出版：No Starch Press®, Inc.，245 8th Street, San Francisco, CA 94103。电话：+1.415.863.9900；网站：www.nostarch.com；电子邮件：info@nostarch.com。

<!-- src: P0003-09 -->
出版人：William Pollock。责任编辑：Jill Franklin。

<!-- src: P0003-10 -->
客户服务咨询请联系 info@nostarch.com。关于发行、批量销售、企业销售或翻译的信息，请联系 sales@nostarch.com。申请翻译本作品的许可，请联系 rights@nostarch.com。举报盗版或侵权复制品，请联系 counterfeit@nostarch.com。

<!-- src: P0003-11 -->
No Starch Press 和 No Starch Press 的铁质标志是 No Starch Press, Inc. 的注册商标。本书提及的其他产品名和公司名可能是其各自所有者的商标。我们并未在每次出现商标名称时都加上商标符号，而是仅出于编辑用途，并为商标所有者的利益使用这些名称；我们无意侵犯商标权。

<!-- src: P0003-12 -->
本书中的信息按“原样”提供，不附带任何保证。尽管在编写本作品时已采取一切预防措施，作者及 No Starch Press, Inc. 对任何个人或实体因本书所含信息直接或间接导致、或被声称导致的任何损失或损害，均不承担责任。

<!-- page: 4 -->

<!-- src: P0004-01 -->
献给我亲爱的妻子 Sabina；没有她的支持，这本书就不可能写成。

<!-- src: P0004-02 -->
献给 Cherry、Mary、Linus 和 Jim 这几只猫：它们一点忙也没帮上*。

<!-- src: P0004-03 -->
* 然而，它们提供的情感支持不可或缺。
