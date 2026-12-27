"""Check packaging, ownership, schema and source-free wheel before installation."""

import configparser
import importlib.util
import json
import re
import subprocess
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]


def check_source_layout(paths):
    """Allow plugin skills only in their separate non-PyPI packaging boundary."""
    allowed = {
        f"plugins/qdrant-memory/skills/{name}/SKILL.md"
        for name in ("setup", "memory-migration", "memory-backup", "qdrant-memory")
    }
    if (ROOT / "qdrant_memory").exists():
        raise AssertionError("Runtime source cannot be part of this distribution")
    if not all(
        Path(p).as_posix() in allowed for p in paths if Path(p).name == "SKILL.md"
    ):
        raise AssertionError("Skill source is outside the permitted plugin boundary")


def verify():
    """Validate release metadata, launch configuration and source-free artifacts."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    schema = json.loads(
        (ROOT / "schemas/server.schema.json").read_text(encoding="utf-8")
    )
    jsonschema.Draft7Validator(schema).validate(server)
    package = server["packages"][0]
    assert server["version"] == package["version"] == project["version"]
    assert package["identifier"] == project["name"] == "qdrant-memory-mcp"
    source = json.loads((ROOT / "runtime-source.json").read_text(encoding="utf-8"))
    assert project["dependencies"] == [
        f"hermes-plugin-qdrant-memory[mcp]=={source['version']}"
    ]
    assert len(source["commit"]) == 40 and all(
        c in "0123456789abcdef" for c in source["commit"]
    )
    for artifact in ("wheel_sha256", "sdist_sha256"):
        assert re.fullmatch(r"[0-9a-f]{64}", source[artifact])
    for name in ("README.md", "README.zh-CN.md"):
        active = (ROOT / name).read_text(encoding="utf-8")
        assert f"qdrant-memory-mcp=={project['version']}" in active
        assert "qdrant-memory-mcp==0.1.0" not in active
    assert package["runtimeHint"] == "uvx" and package["transport"] == {"type": "stdio"}
    assert package["packageArguments"][-1] == {"type": "positional", "value": "mcp"}
    assert project["scripts"] == {"qdrant-memory-mcp": "qdrant_memory.standalone:main"}
    marker = f"<!-- mcp-name: {server['name']} -->"
    assert marker in (ROOT / "README.md").read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        "check_release_pins",
        Path(__file__).resolve().with_name("check_release_pins.py"),
    )
    pins = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pins)
    try:
        pins.check(ROOT)
    except SystemExit as error:
        raise AssertionError(str(error)) from error
    tracked = (
        subprocess.check_output(
            [
                "git",
                "-C",
                str(ROOT),
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
            ]
        )
        .decode()
        .split("\0")
    )
    check_source_layout(tracked)
    wheels = list((ROOT / "dist").glob("*.whl"))
    sdists = list((ROOT / "dist").glob("*.tar.gz"))
    assert len(wheels) == len(sdists) == 1
    with zipfile.ZipFile(wheels[0]) as wheel:
        names = wheel.namelist()
        assert all(".dist-info/" in name for name in names), (
            "Wheel must contain metadata only"
        )
        metadata = BytesParser().parsebytes(
            wheel.read(next(n for n in names if n.endswith("/METADATA")))
        )
        assert metadata["Version"] == project["version"]
        from packaging.requirements import Requirement

        actual = [Requirement(r) for r in (metadata.get_all("Requires-Dist") or [])]
        expected = [Requirement(r) for r in project["dependencies"]]
        for group, deps in project.get("optional-dependencies", {}).items():
            for dep in deps:
                expected.append(Requirement(f'{dep}; extra == "{group}"'))
        assert len(actual) == len(expected)
        for req in expected:
            assert any(
                a.name == req.name
                and a.extras == req.extras
                and str(a.specifier) == str(req.specifier)
                and str(a.marker) == str(req.marker)
                for a in actual
            ), f"Missing Requires-Dist entry: {req}"
        assert marker in metadata.get_payload()
        entry = configparser.ConfigParser()
        entry.read_string(
            wheel.read(
                next(n for n in names if n.endswith("entry_points.txt"))
            ).decode()
        )
        assert dict(entry["console_scripts"]) == project["scripts"]
    with tarfile.open(sdists[0]) as archive:
        assert not any("/docs/superpowers/" in n for n in archive.getnames())
        assert not any(
            "/qdrant_memory/" in n or n.endswith("/SKILL.md")
            for n in archive.getnames()
        )
    print(
        "Metadata, pinned dependency, ownership marker, schema and metadata-only artifacts verified"
    )


if __name__ == "__main__":
    verify()
