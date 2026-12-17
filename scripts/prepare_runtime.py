"""Download the verified public Runtime wheel; never substitute a source build."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def main(root=None):
    """Require the reviewed Runtime version and wheel hash from public PyPI."""
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    source = json.loads((root / "runtime-source.json").read_text(encoding="utf-8"))
    version, digest = source["version"], source["wheel_sha256"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", version) or not re.fullmatch(
        r"[0-9a-f]{64}", digest
    ):
        raise ValueError("Invalid public Runtime version or wheel SHA-256")
    artifacts = root / ".runtime-dist"
    artifacts.mkdir(exist_ok=True)
    for stale in artifacts.glob("hermes_plugin_qdrant_memory-*.whl"):
        stale.unlink()
    with tempfile.TemporaryDirectory(prefix="public-runtime-") as tmp:
        requirements = Path(tmp) / "runtime.txt"
        requirements.write_text(
            f"hermes-plugin-qdrant-memory=={version} --hash=sha256:{digest}\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                sys.executable, "-I", "-m", "pip", "--isolated", "download",
                "--index-url", "https://pypi.org/simple", "--no-cache-dir",
                "--no-deps", "--only-binary=:all:", "--require-hashes",
                "--dest", str(artifacts), "-r", str(requirements),
            ],
            check=True,
        )
    print(f"Verified public Runtime {version} wheel from PyPI")


if __name__ == "__main__":
    main()
