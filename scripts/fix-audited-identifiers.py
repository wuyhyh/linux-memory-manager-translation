"""Restore source identifiers in audited prose without retranslating chunks."""

import hashlib
import json
import re
from pathlib import Path

from book_translator.repair import _validate_exact_code
from book_translator.translator import _validate_translation
from book_translator.util import atomic_write_text, utc_now


CODE_RE = re.compile(r"(```[^\n]*\n[\s\S]*?```)")
REPLACEMENTS = {
    "bf288d291755e7a0": [
        (
            "We examine the parts of try_to_unmap() pertinent to adding swap entries in Listing 12-23 in Section 12.2.2.",
            "我们考察 try_to_unmap() 与在清单中添加交换空间条目相关 12-23 在 12.2.2.",
            "我们在第12.2.2节的清单12-23中，考察了try_to_unmap()中与添加交换项相关的部分。",
            1,
        ),
    ],
    "1dcf035656c808f6": [
        (
            "wb_wakeup() as described in Listing 10-33",
            "最后，我们调用 wb_wakeup如清单中所述 10-33. 为了",
            "最后，我们调用 wb_wakeup()，如清单 10-33 所述。为了",
            1,
        ),
    ],
    "aac2bebc92c94b28": [
        ("power-of-2 chunks", "以 2 的 2 次幂大小的块", "以 2 的幂大小的块", 1),
    ],
    "2af73a3e721f3d40": [
        ("MAP_NONBLOCK", "MAP_NONLOCK", "MAP_NONBLOCK", 1),
    ],
    "5613d27ea772a921": [
        (
            "ex_handler_default()",
            "后者调用 ex_fixup_addr() 来修复出错的指令指针",
            "后者调用 ex_handler_default()，该函数使用 ex_fixup_addr() 来修复出错的指令指针",
            1,
        ),
    ],
    "f78454e18ea8f3b1": [
        ("lock_folio_maybe_drop_mmap()", "lock_folio_mmap()", "lock_folio_maybe_drop_mmap()", 1),
    ],
    "043b07c1f276acc6": [
        ("wbc_attach-and_unlock_inode()", "wbc_attach_and_unlock_inode()", "wbc_attach-and_unlock_inode()", 1),
    ],
    "5e276066a984e0e5": [
        ("swap_cluster_readhead()", "swap_cluster_readahead()", "swap_cluster_readhead()", 2),
    ],
}


def main() -> None:
    progress = json.loads(Path("work/progress.json").read_text(encoding="utf-8"))
    report_path = Path("reports/identifier-corrections.json")
    previous = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    changes = list(previous.get("changes", []))
    for chunk_id, replacements in REPLACEMENTS.items():
        item = progress["chunks"][chunk_id]
        if item["status"] != "completed":
            raise RuntimeError(f"expected completed chunk: {chunk_id}")
        source = Path(item["source_file"]).read_text(encoding="utf-8")
        output_path = Path(item["output_file"])
        original = output_path.read_text(encoding="utf-8")
        parts = CODE_RE.split(original)
        entries = []
        for source_token, target_before, target_after, expected_count in replacements:
            if source_token not in source:
                raise RuntimeError(f"source token missing: {chunk_id} {source_token}")
            count = sum(parts[index].count(target_before) for index in range(0, len(parts), 2))
            if count == 0 and any(target_after in parts[index] for index in range(0, len(parts), 2)):
                continue  # idempotent rerun
            if count != expected_count:
                raise RuntimeError(f"unexpected occurrence count: {chunk_id} {target_before}: {count}")
            for index in range(0, len(parts), 2):
                parts[index] = parts[index].replace(target_before, target_after)
            entries.append({"source_token": source_token, "from": target_before,
                            "to": target_after, "occurrences": count})
        if not entries:
            continue
        translated = "".join(parts)
        _validate_translation(source, translated)
        _validate_exact_code(source, translated)
        atomic_write_text(output_path, translated)
        changes.append({
            "chunk_id": chunk_id, "output_file": str(output_path), "replacements": entries,
            "before_sha256": hashlib.sha256(original.encode()).hexdigest(),
            "after_sha256": hashlib.sha256(translated.encode()).hexdigest(),
        })
    result = {"generated_at_utc": utc_now(), "changed_chunks": len({entry["chunk_id"] for entry in changes}), "changes": changes}
    report_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"changed_chunks": len(changes)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
