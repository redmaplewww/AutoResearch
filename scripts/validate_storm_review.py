from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "paper-projects/md-metal-ductile-fracture-review"
sys.path.insert(0, str(ROOT / "src"))

from autoresearch.storm_review import (  # noqa: E402
    load_review_corpus,
    render_quality_report,
    review_quality_report,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    corpus_path = PROJECT / "02_literature/REVIEW_CORPUS.json"
    manuscript_path = PROJECT / "05_writing/MANUSCRIPT_REVIEW.md"
    source_map_path = PROJECT / "05_writing/CITATION_SOURCE_MAP.json"
    receipt_path = PROJECT / "05_writing/STORM_GLM_RECEIPT.json"
    quality_json_path = PROJECT / "06_review/QUALITY_REPORT.json"
    quality_md_path = PROJECT / "06_review/QUALITY_REPORT.md"
    sources = load_review_corpus(corpus_path)
    references = {
        "url_to_unified_index": {
            source.canonical_url: index
            for index, source in enumerate(sources, start=1)
        }
    }
    manuscript = manuscript_path.read_text(encoding="utf-8")
    quality = review_quality_report(manuscript, references, sources)
    quality_json_path.write_text(
        json.dumps(quality, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    quality_md_path.write_text(render_quality_report(quality), encoding="utf-8")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["quality_status"] = quality["status"]
    receipt["status"] = (
        "completed" if quality["status"] == "pass" else "quality_gate_failed"
    )
    article_dir = ROOT / receipt["untracked_runtime"]["storm_output_directory"]
    conversation_log = json.loads(
        (article_dir / "conversation_log.json").read_text(encoding="utf-8")
    )
    receipt["retrieval"]["query_count"] = sum(
        len(turn.get("search_queries") or [])
        for conversation in conversation_log
        for turn in conversation.get("dlg_turns", [])
    )
    tracked = (
        corpus_path,
        PROJECT / "05_writing/STORM_OUTLINE.md",
        PROJECT / "05_writing/STORM_DRAFT.md",
        manuscript_path,
        source_map_path,
        quality_json_path,
        quality_md_path,
        PROJECT / "06_review/CLAIM_AUDIT.md",
    )
    receipt["artifacts"] = {
        str(path.relative_to(ROOT)).replace("\\", "/"): _sha256(path)
        for path in tracked
    }
    receipt_path.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(quality, ensure_ascii=False, indent=2))
    if quality["status"] != "pass":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
