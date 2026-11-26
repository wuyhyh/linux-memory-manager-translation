"""Correct unambiguous Listing labels in completed translations without model calls."""

import hashlib
import json
import re
from pathlib import Path

from book_translator.repair import _validate_exact_code
from book_translator.translator import _validate_translation
from book_translator.util import atomic_write_text, utc_now


CODE_RE = re.compile(r"(```[^\n]*\n[\s\S]*?```)")
LISTING_RE = re.compile(r"\bListing\s+(\d+-\d+)(?![\d-])", re.I)


def main() -> None:
    progress = json.loads(Path("work/progress.json").read_text(encoding="utf-8"))
    report_path = Path("reports/cross-reference-corrections.json")
    previous = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    changes = list(previous.get("changes", []))
    ambiguous = []
    for chunk_id, item in progress["chunks"].items():
        if item.get("status") != "completed":
            continue
        source = Path(item["source_file"]).read_text(encoding="utf-8")
        output_path = Path(item["output_file"])
        original = output_path.read_text(encoding="utf-8")
        parts = CODE_RE.split(original)
        replaced = []
        for reference in sorted(set(LISTING_RE.findall(source))):
            if re.search(rf"\b(?:Figure|Table)\s+{re.escape(reference)}(?![\d-])", source, re.I):
                ambiguous.append({"chunk_id": chunk_id, "reference": reference})
                continue
            pattern = re.compile(rf"(?:列表|图)\s*({re.escape(reference)})(?![\d-])")
            reversed_pattern = re.compile(rf"(?:第\s*)?({re.escape(reference)})\s*列表(?![\d-])")
            for index in range(0, len(parts), 2):
                parts[index], count = pattern.subn(lambda match: "清单 " + match.group(1), parts[index])
                if count:
                    replaced.append({"reference": reference, "occurrences": count})
                parts[index], count = reversed_pattern.subn(
                    lambda match: "清单 " + match.group(1), parts[index]
                )
                if count:
                    replaced.append({"reference": reference, "occurrences": count})
        if not replaced:
            continue
        translated = "".join(parts)
        _validate_translation(source, translated)
        _validate_exact_code(source, translated)
        atomic_write_text(output_path, translated)
        changes.append({
            "chunk_id": chunk_id, "output_file": str(output_path), "replacements": replaced,
            "before_sha256": hashlib.sha256(original.encode()).hexdigest(),
            "after_sha256": hashlib.sha256(translated.encode()).hexdigest(),
        })
    result = {"generated_at_utc": utc_now(), "changed_chunks": len({change["chunk_id"] for change in changes}),
              "changed_occurrences": sum(entry["occurrences"] for change in changes for entry in change["replacements"]),
              "changes": changes, "ambiguous_references": ambiguous}
    report_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({key: result[key] for key in ("changed_chunks", "changed_occurrences")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
