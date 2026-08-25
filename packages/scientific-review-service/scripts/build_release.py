from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = "0.1.0"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    for existing in (
        *DIST.glob(f"autoresearch_scientific_review-{VERSION}-*.whl"),
        DIST / f"autoresearch-scientific-review-{VERSION}.zip",
        DIST / "SHA256SUMS.json",
    ):
        if existing.is_file():
            existing.unlink()
    subprocess.run(
        [sys.executable, "-m", "pip", "wheel", ".", "--no-deps", "--wheel-dir", str(DIST)],
        cwd=ROOT,
        check=True,
    )
    wheels = sorted(DIST.glob(f"autoresearch_scientific_review-{VERSION}-*.whl"))
    if len(wheels) != 1:
        raise RuntimeError(f"expected exactly one wheel, found {len(wheels)}")
    wheel = wheels[0]
    archive = DIST / f"autoresearch-scientific-review-{VERSION}.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(wheel, wheel.name)
        bundle.write(ROOT / "README.md", "README.md")
        bundle.write(ROOT / "CAPABILITY_CONTRACT.md", "CAPABILITY_CONTRACT.md")
    manifest = {
        "schema_version": 1,
        "version": VERSION,
        "artifacts": {
            wheel.name: f"sha256:{sha256(wheel)}",
            archive.name: f"sha256:{sha256(archive)}",
        },
    }
    (DIST / "SHA256SUMS.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
