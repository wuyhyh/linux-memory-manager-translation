"""Inventory the exact local PDF with PyMuPDF; writes metadata only, no source text."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import fitz

from book_translator.extractor import chapters_from_toc

PDF = Path('The-Linux-Memory-Manager-(Lorenzo-Stoakes).pdf')
REPORT = Path('reports/pdf-structure.md')
DATA = Path('reports/pdf-structure.json')
HEADER = 'The Linux Memory Manager (Early Access) © 2025 by Lorenzo Stoakes'


def main() -> None:
    with fitz.open(PDF) as doc:
        chapters = chapters_from_toc(doc)
        pages = []
        for number, page in enumerate(doc, 1):
            text = page.get_text('text')
            meaningful = text.replace(HEADER, '').strip()
            blocks = page.get_text('dict').get('blocks', [])
            mono_chars = sum(
                len(span.get('text', ''))
                for block in blocks if block.get('type') == 0
                for line in block.get('lines', [])
                for span in line.get('spans', [])
                if re.search(r'mono|courier|typewriter', span.get('font', ''), re.I)
            )
            drawings = len(page.get_drawings())
            table_count = 0
            if hasattr(page, 'find_tables'):
                try:
                    table_count = len(page.find_tables().tables)
                except Exception:
                    table_count = -1
            pages.append({
                'page': number,
                'text_characters': len(text.strip()),
                'body_characters_after_header': len(meaningful),
                'text_blocks': sum(block.get('type') == 0 for block in blocks),
                'embedded_images': len(page.get_images(full=True)),
                'vector_drawings': drawings,
                'monospace_characters': mono_chars,
                'table_caption_mentions': len(re.findall(r'\bTable\s+\d', text)),
                'detected_tables': table_count,
                'figure_caption_mentions': len(re.findall(r'\bFigure\s+\d', text)),
            })
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps({'pdf': str(PDF), 'page_count': len(pages),
                                'chapters': [chapter.__dict__ for chapter in chapters],
                                'pages': pages}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    low = [item['page'] for item in pages if item['body_characters_after_header'] < 20]
    vectors = [item['page'] for item in pages if item['vector_drawings'] >= 2]
    code = [item['page'] for item in pages if item['monospace_characters'] >= 80]
    table = [item['page'] for item in pages if item['detected_tables'] > 0]
    errors = [item['page'] for item in pages if item['detected_tables'] < 0]
    totals = Counter()
    for item in pages:
        for key in ('embedded_images', 'vector_drawings', 'figure_caption_mentions', 'table_caption_mentions', 'detected_tables'):
            totals[key] += max(0, item[key])
    lines = [
        '# PDF 结构解析报告', '',
        '来源：本地 Early Access PDF；使用 PyMuPDF 逐物理页检查。', '',
        f'- 物理页数：{len(pages)}；文字层：{sum(p["body_characters_after_header"] >= 80 for p in pages)} 页有至少 80 字符正文。',
        f'- 少于 20 字符正文的页：{low}。',
        f'- 内嵌位图：{totals["embedded_images"]}；至少 2 条矢量路径的页：{len(vectors)}。',
        f'- 图号提及：{totals["figure_caption_mentions"]}；表号提及：{totals["table_caption_mentions"]}；检测到表格的页：{len(table)}。',
        f'- 等宽字体至少 80 字符的页：{len(code)}（包含技术标识符，不能仅凭此判定为代码块）。',
        f'- 表格检测失败页：{errors}。', '',
        '## 章节（物理页）', '',
        '| 章 | 英文标题 | 起页 | 终页 |', '|---:|---|---:|---:|',
    ]
    for i, chapter in enumerate(chapters):
        end = chapters[i + 1].start_page - 1 if i + 1 < len(chapters) else len(pages)
        lines.append(f'| {chapter.number} | {chapter.title} | {chapter.start_page} | {end} |')
    lines += ['', '## 提取注意事项', '',
              '- 本地 PDF 是 Early Access 版本；目录提及的 Index 不在这 1300 个物理页内，末页仍为第 14 章。',
              '- 第一章正文为物理页 16–18；第 19 页仅有重复页眉，应保留页标记和异常标记。',
              '- 正文图示多为矢量路径；提取器对有图号、检测到表格或矢量路径较多的页附加整页快照，仍需人工确认图文位置。',
              '- 物理页 22 的矢量图、46 的表格、1299 的带行号 C 清单已抽样提取；表格和代码被保护为文本块，表格另附原页快照。',
              '- 表格检测属于启发式结果，可能将图示判为表格；带行号代码的空格缩进为坐标重建，仍需对照原 PDF。',
              '- 公式、脚注和跨页段落需逐章对照 PDF 校验；文本层并不能保证阅读顺序。',
              '- 元数据明细见 `pdf-structure.json`。']
    REPORT.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(REPORT)


if __name__ == '__main__':
    main()
