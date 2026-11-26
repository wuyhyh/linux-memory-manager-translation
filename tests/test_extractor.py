from pathlib import Path

from book_translator.extractor import _page_markdown, _text_block_to_markdown, chapters_from_toc


class FakeDocument:
    def get_toc(self, simple=True):
        return [
            [1, "Preface", 2],
            [2, "Who Is This For?", 3],
            [1, "I Introduction", 10],
            [2, "Introduction to Widgets", 11],
            [3, "Widget Basics", 12],
            [2, "Using the Toolchain", 20],
            [1, "II Advanced Topics", 30],
            [2, "Interrupts", 31],
        ]


def test_infers_numbered_chapters_from_part_bookmarks():
    chapters = chapters_from_toc(FakeDocument())
    assert [chapter.number for chapter in chapters] == [1, 2, 3]
    assert chapters[0].filename == "01-introduction-to-widgets.md"
    assert chapters[2].start_page == 31


class LinuxMemoryManagerBookmarks:
    def get_toc(self, simple=True):
        return [
            [1, "Cover", 1],
            [1, "Contents in Detail", 8],
            [1, "Introduction", 16],
            [1, "Chapter 2: Physical Memory", 20],
            [1, "Chapter 3: Virtual Memory", 138],
        ]


def test_early_access_bookmarks_assign_first_chapter():
    chapters = chapters_from_toc(LinuxMemoryManagerBookmarks())
    assert [(chapter.number, chapter.start_page) for chapter in chapters] == [
        (1, 16), (2, 20), (3, 138),
    ]
    assert chapters[0].filename == "01-introduction.md"


class HeaderOnlyPage:
    def get_text(self, fmt, sort=False):
        if fmt == "text":
            return "The Linux Memory Manager (Early Access) © 2025 by Lorenzo Stoakes"
        return {"blocks": [{
            "type": 0, "bbox": (0, 10, 500, 30),
            "lines": [{"spans": [{
                "text": "The Linux Memory Manager (Early Access) © 2025 by Lorenzo Stoakes",
                "size": 9, "font": "Roman",
            }]}],
        }]}

    def get_drawings(self):
        return []


def test_header_only_page_keeps_explicit_anomaly(tmp_path: Path):
    markdown, images, characters, vectors, tables, error = _page_markdown(
        HeaderOnlyPage(), 19, tmp_path,
    )
    assert "<!-- page: 19 -->" in markdown
    assert "[原文提取异常，第19页]" in markdown
    assert "The Linux Memory Manager (Early Access)" not in markdown
    assert (images, characters, vectors, tables, error) == ([], 0, 0, 0, "")


def test_numbered_monospace_listing_line_stays_in_code():
    block = {"lines": [
        {"spans": [{"text": "27", "font": "Mono", "size": 9,
                      "origin": (108, 55), "bbox": (108, 49, 115, 57)}]},
        {"spans": [{"text": "return 0;", "font": "Mono", "size": 9,
                      "origin": (155, 55), "bbox": (155, 49, 195, 57)}]},
    ]}
    result = _text_block_to_markdown(block, 10)
    assert result.startswith("```text\n27")
    assert "return 0;\n```" in result
    assert result.count("\n") == 2
