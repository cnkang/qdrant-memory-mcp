"""Download the verified public Runtime wheel; never substitute a source build."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def main(root=None):
    """Require the reviewed Runtime version and wheel hash from public PyPI."""
    root = Path(root).resolve() if root is not None else Path(__file__).resolve().parents[1]
    source = json.loads((root / "runtime-source.json").read_text(encoding="utf-8"))
    version, digest = source["version"], source["wheel_sha256"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", version) or not re.fullmatch(
        r"[0-9a-f]{64}", digest
    ):
        raise ValueError("Invalid public Runtime version or wheel SHA-256")
    artifacts = root / ".runtime-dist"
    if artifacts.resolve() != artifacts:
        raise ValueError("Runtime wheel output must be a real staging directory")
    artifacts.mkdir(exist_ok=True)
    output = artifacts / f"hermes_plugin_qdrant_memory-{version}-py3-none-any.whl"
    if any(entry != output for entry in artifacts.iterdir()):
        raise ValueError("Unexpected entries in the Runtime wheel staging directory")
    with tempfile.TemporaryDirectory(prefix="public-runtime-", dir=artifacts) as tmp:
        staging = Path(tmp)
        requirements = staging / "runtime.txt"
        requirements.write_text(
            f"hermes-plugin-qdrant-memory=={version} --hash=sha256:{digest}\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                sys.executable, "-I", "-m", "pip", "--isolated", "download",
                "--index-url", "https://pypi.org/simple", "--no-cache-dir",
                "--no-deps", "--only-binary=:all:", "--require-hashes",
                "--dest", str(staging), "-r", str(requirements),
            ],
            check=True,
        )
        (staging / output.name).replace(output)
    print(f"Verified public Runtime {version} wheel from PyPI")


if __name__ == "__main__":
    main()
