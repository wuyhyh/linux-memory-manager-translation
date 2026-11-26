import threading
import time
from pathlib import Path

from book_translator.chunker import Chunk
from book_translator.pipeline import rebuild_chapter_files
from book_translator.progress import ProgressStore
from book_translator.translator import BackendResponse, _translate_with_auto_split, _validate_translation, translate_chunks
import pytest


class FakeBackend:
    name = "fake"

    def __init__(self):
        self.active = 0
        self.maximum_active = 0
        self.lock = threading.Lock()

    def chat(self, model, messages, temperature):
        with self.lock:
            self.active += 1
            self.maximum_active = max(self.maximum_active, self.active)
        time.sleep(0.01)
        source = messages[-1]["content"].split("SOURCE MARKDOWN:\n", 1)[1]
        with self.lock:
            self.active -= 1
        return BackendResponse(source, model, 10, 8, False, 0, "stop", self.name)

    def close(self):
        pass


def test_bounded_concurrent_translation_and_atomic_progress(tmp_path: Path):
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text("terms: {}\n", encoding="utf-8")
    chunks = [
        Chunk(str(i), str(i), f"<!-- page: {i + 1} -->\n\nText {i}\n", [i + 1], 1, "Intro", "01-intro.md", i)
        for i in range(8)
    ]
    progress = ProgressStore(tmp_path / "progress.json")
    progress.register(chunks, tmp_path / "translated", tmp_path / "chunks")
    backend = FakeBackend()
    result = translate_chunks(
        chunks, progress, "http://unused", "key", "model", glossary,
        tmp_path / "errors.jsonl", workers=4, backend=backend,
        on_completed=lambda _result: rebuild_chapter_files(progress, tmp_path / "output", glossary),
    )
    assert result.completed == 8
    assert result.failed == 0
    assert backend.maximum_active == 4
    assert len(progress.completed_pages()) == 8
    assert all((tmp_path / "translated" / f"{i}.md").exists() for i in range(8))
    assert (tmp_path / "output" / "01-intro.md").read_text().count("<!-- page:") == 8


def test_completed_chunk_is_not_requested_again(tmp_path: Path):
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text("terms: {}\n", encoding="utf-8")
    chunk = Chunk("done", "done", "<!-- page: 1 -->\n\nText\n", [1], 1, "Intro", "01-intro.md", 0)
    progress = ProgressStore(tmp_path / "progress.json")
    progress.register([chunk], tmp_path / "translated", tmp_path / "chunks")
    (tmp_path / "translated").mkdir()
    (tmp_path / "translated" / "done.md").write_text(chunk.text, encoding="utf-8")
    progress.set_status("done", "completed")
    backend = FakeBackend()
    result = translate_chunks(
        [chunk], progress, "http://unused", "key", "model", glossary,
        tmp_path / "errors.jsonl", workers=1, backend=backend,
    )
    assert result.completed == 0
    assert backend.maximum_active == 0


def test_code_listing_must_be_exact():
    source = "<!-- page: 1 -->\n\n```c\nint main(void) { return 0; }\n```\n"
    changed = source.replace("return 0", "return 1")
    with pytest.raises(ValueError, match="代码块内容不一致"):
        _validate_translation(source, changed)
    _validate_translation(source, source)


def test_integrity_error_splits_large_chunk_at_safe_boundaries():
    class DropsLastPageOnLongInputs:
        name = "fake"

        def chat(self, model, messages, temperature):
            source = messages[-1]["content"].split("SOURCE MARKDOWN:\n", 1)[1]
            if len(source) > 2200:
                source = source.rsplit("<!-- page:", 1)[0]
            return BackendResponse(source, model, 10, 8, False, 0, "stop", self.name)

    source = "".join(
        f"<!-- page: {page} -->\n\n{'Paragraph text. ' * 65}\n\n"
        for page in (1, 2, 3)
    )
    result = _translate_with_auto_split(DropsLastPageOnLongInputs(), "model", "terms", source, 0.1, 8000)
    _validate_translation(source, result.content)
    assert result.requests > 1
    assert result.splits > 0


def test_missing_second_page_is_retried_per_page_even_for_small_chunk():
    class DropsSecondPage:
        name = "fake"

        def chat(self, model, messages, temperature):
            source = messages[-1]["content"].split("SOURCE MARKDOWN:\n", 1)[1]
            if source.count("<!-- page:") > 1:
                source = source.split("<!-- page: 2 -->", 1)[0]
            return BackendResponse(source, model, 10, 8, False, 0, "stop", self.name)

    source = "<!-- page: 1 -->\n\nFirst paragraph.\n\n<!-- page: 2 -->\n\nSecond paragraph.\n"
    result = _translate_with_auto_split(DropsSecondPage(), "model", "terms", source, 0.1, 8000)
    _validate_translation(source, result.content)
    assert result.requests == 3


def test_blank_page_is_preserved_without_model_request():
    class MustNotCall:
        name = "fake"

        def chat(self, model, messages, temperature):
            raise AssertionError("blank page must not be sent to model")

    source = "<!-- page: 5 -->\n\n[原文提取异常，第5页]\n"
    result = _translate_with_auto_split(MustNotCall(), "model", "terms", source, 0.1, 8000)
    assert result.content == source
    assert result.requests == 0
