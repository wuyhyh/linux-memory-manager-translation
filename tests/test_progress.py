from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from book_translator.chunker import Chunk
from book_translator.progress import ProgressStore
from book_translator.status import progress_status


def test_running_chunk_is_reset_on_restart(tmp_path: Path):
    path = tmp_path / "progress.json"
    store = ProgressStore(path)
    store.data["chunks"]["abc"] = {"status": "running"}
    store.save()
    restarted = ProgressStore(path)
    assert restarted.data["chunks"]["abc"]["status"] == "pending"


def test_read_only_progress_snapshot_does_not_reset_active_worker(tmp_path: Path):
    path = tmp_path / "progress.json"
    store = ProgressStore(path)
    store.data["chunks"]["abc"] = {"status": "running"}
    store.save()
    before = path.read_bytes()
    reader = ProgressStore(path, recover_interrupted=False)
    assert reader.data["chunks"]["abc"]["status"] == "running"
    assert path.read_bytes() == before


def test_concurrent_progress_writes_remain_valid_json(tmp_path: Path):
    path = tmp_path / "progress.json"
    store = ProgressStore(path)
    chunks = [
        Chunk(str(i), str(i), f"<!-- page: {i + 1} -->\ntext", [i + 1], 1, "Intro", "01-intro.md", i)
        for i in range(12)
    ]
    store.register(chunks, tmp_path / "translated", tmp_path / "chunks")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda chunk: store.set_status(chunk.chunk_id, "completed"), chunks))
    restarted = ProgressStore(path)
    assert len(restarted.completed_pages()) == 12


def test_status_hides_eta_before_full_run(tmp_path: Path):
    progress = ProgressStore(tmp_path / "progress.json")
    benchmark = tmp_path / "benchmark.json"
    benchmark.write_text('{"recommendation":{"throughput_pages_per_minute":10}}', encoding="utf-8")
    status = progress_status(progress, 100, benchmark)
    assert status["task_state"] == "stopped"
    assert status["rate_source"] == "benchmark"
    assert status["estimated_remaining_seconds"] is None


def test_status_reports_finished_with_failures_without_eta(tmp_path: Path):
    progress = ProgressStore(tmp_path / "progress.json")
    progress.data["chunks"] = {
        "good": {"status": "completed", "pages": [1]},
        "bad": {"status": "failed", "pages": [2]},
    }
    progress.save()
    status = progress_status(progress, 2)
    assert status["task_state"] == "completed_with_failures"
    assert status["estimated_remaining_seconds"] is None


def test_status_reports_running_with_eta(tmp_path: Path):
    progress = ProgressStore(tmp_path / "progress.json")
    progress.data["chunks"] = {"work": {"status": "running", "pages": [1]}}
    progress.data["runs"] = [{"pages_completed": 1, "wall_seconds": 60}]
    progress.save()
    status = progress_status(progress, 2)
    assert status["task_state"] == "running"
    assert status["estimated_remaining_seconds"] == 120.0


def test_status_reports_repair_running_without_full_book_eta(tmp_path: Path):
    progress = ProgressStore(tmp_path / "progress.json")
    progress.data["chunks"] = {"bad": {"status": "failed", "pages": [1]}}
    progress.data["current_run"] = {"kind": "repair", "started_at": "2026-11-26T00:00:00+00:00"}
    progress.data["runs"] = [{"pages_completed": 1, "wall_seconds": 60}]
    progress.save()
    status = progress_status(progress, 2)
    assert status["task_state"] == "running"
    assert status["estimated_remaining_seconds"] is None


def test_status_distinguishes_stopped_and_completed(tmp_path: Path):
    progress = ProgressStore(tmp_path / "progress.json")
    progress.data["chunks"] = {"one": {"status": "pending", "pages": [1]}}
    progress.save()
    assert progress_status(progress, 1)["task_state"] == "stopped"
    progress.set_status("one", "completed")
    finished = progress_status(progress, 1)
    assert finished["task_state"] == "completed"
    assert finished["estimated_remaining_seconds"] is None
    assert progress_status(progress, 2)["task_state"] == "stopped"
