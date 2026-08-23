from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from autoresearch.storm_review import extract_abstract_from_markdown

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPECS = ROOT / "src/autoresearch/resources/md_ductile_fracture_sources.json"
DEFAULT_OUTPUT = (
    ROOT
    / "paper-projects/md-metal-ductile-fracture-review/02_literature/REVIEW_CORPUS.json"
)


def _jina_url(url: str) -> str:
    return f"https://r.jina.ai/{url}"


def _crossref_metadata(client: httpx.Client, doi: str) -> dict[str, Any]:
    response = client.get(f"https://api.crossref.org/works/{doi}")
    response.raise_for_status()
    return response.json()["message"]


def _year(metadata: dict[str, Any]) -> int:
    for key in ("published-print", "published-online", "issued", "created"):
        parts = metadata.get(key, {}).get("date-parts", [])
        if parts and parts[0]:
            return int(parts[0][0])
    raise ValueError("Crossref record has no publication year")


def _authors(metadata: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for author in metadata.get("author", []):
        name = " ".join(
            item for item in (author.get("given", ""), author.get("family", "")) if item
        )
        if name:
            names.append(name)
    return names


def _update_status(metadata: dict[str, Any]) -> str:
    if metadata.get("update-to"):
        return "crossref_update_record_present_review_required"
    return "no_crossref_update_record_at_retrieval_not_a_retraction_guarantee"


def build(spec_path: Path, output_path: Path, *, min_sources: int) -> dict[str, Any]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    headers = {
        "User-Agent": "AutoResearch/0.2 (evidence-governed literature corpus)",
        "Accept": "application/json, text/markdown, text/plain;q=0.9",
    }
    sources: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    with httpx.Client(headers=headers, timeout=60, follow_redirects=True) as client:
        for item in spec["sources"]:
            try:
                metadata = _crossref_metadata(client, item["doi"])
                abstract = None
                try:
                    page = client.get(_jina_url(item["evidence_url"]))
                    page.raise_for_status()
                    abstract = extract_abstract_from_markdown(page.text)
                except (httpx.HTTPError, ValueError):
                    abstract = None
                if abstract is None and metadata.get("abstract"):
                    abstract = extract_abstract_from_markdown(
                        f"# Abstract\n\n{metadata['abstract']}"
                    )
                if abstract is None:
                    raise ValueError("public abstract could not be extracted")
                sources.append(
                    {
                        "source_id": item["source_id"],
                        "title": metadata.get("title", [item["doi"]])[0],
                        "authors": _authors(metadata),
                        "year": _year(metadata),
                        "journal": (metadata.get("container-title") or [""])[0],
                        "doi": item["doi"].lower(),
                        "canonical_url": f"https://doi.org/{item['doi'].lower()}",
                        "evidence_url": item["evidence_url"],
                        "abstract": abstract,
                        "evidence_scope": "public_abstract",
                        "themes": item["themes"],
                        "crossref_update_status": _update_status(metadata),
                    }
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                failures.append(
                    {
                        "source_id": item["source_id"],
                        "doi": item["doi"],
                        "reason": type(exc).__name__,
                    }
                )
            time.sleep(0.15)
    if len(sources) < min_sources:
        raise RuntimeError(
            f"only {len(sources)} public abstracts were collected; minimum is {min_sources}; "
            f"failures={failures}"
        )
    payload = {
        "schema_version": 1,
        "topic": spec["topic"],
        "retrieved_at": datetime.now(UTC).isoformat(),
        "evidence_policy": spec["evidence_policy"],
        "source_count": len(sources),
        "failed_sources": failures,
        "sources": sources,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPECS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--min-sources", type=int, default=16)
    args = parser.parse_args()
    payload = build(args.spec, args.output, min_sources=args.min_sources)
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "source_count": payload["source_count"],
                "failed_source_count": len(payload["failed_sources"]),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
