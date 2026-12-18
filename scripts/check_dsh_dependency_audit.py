"""Audit the packed DSH Bundle separately from the floating host probe."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from pack_dsh_bundle import inspect

BUNDLE = "@cnkang/qdrant-memory-dsh-bundle"
HOST = "@deepseek-ai/dsh"
SEVERITIES = ("info", "low", "moderate", "high", "critical")
BLOCKING = {"high", "critical"}
NAME = re.compile(r"(?:@[a-z0-9._-]+/)?[a-z0-9._-]+", re.ASCII)
VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+][a-zA-Z0-9.+-]+)?", re.ASCII)
LOCK = "package-lock.json"
AUDIT = "audit.json"
PRODUCTION = "--omit=dev"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def inventory(lock, expected_root):
    """Map every package-lock v3 node to its resolved package name and version."""
    if not isinstance(lock, dict) or lock.get("lockfileVersion") != 3:
        raise ValueError("expected a version 3 npm lockfile")
    packages = lock.get("packages")
    if not isinstance(packages, dict) or not isinstance(packages.get(""), dict):
        raise ValueError("npm lockfile does not contain a root package map")
    root = packages[""]
    direct = root.get("dependencies", {}) | root.get("devDependencies", {})
    if expected_root == BUNDLE and (set(direct) != {BUNDLE} or not direct[BUNDLE].startswith("file:")):
        raise ValueError("Bundle lock is not from a clean tarball install")
    if expected_root not in direct or f"node_modules/{expected_root}" not in packages:
        raise ValueError(f"npm lockfile does not resolve the expected root {expected_root}")
    return {path: package_identity(path, package) for path, package in packages.items() if path}


def package_identity(path, package):
    if not path.startswith("node_modules/") or not isinstance(package, dict) or package.get("link"):
        raise ValueError(f"invalid or linked package lock entry: {path}")
    name = package.get("name", path.split("node_modules/")[-1])
    version = package.get("version")
    if not NAME.fullmatch(name or "") or not VERSION.fullmatch(version or ""):
        raise ValueError(f"npm lock entry has no exact identity: {path}")
    return name, version


def audit_inputs(report):
    if not isinstance(report, dict) or report.get("auditReportVersion") != 2 or "error" in report:
        raise ValueError("npm did not return a complete v2 audit")
    metadata = report.get("metadata")
    counts = metadata.get("vulnerabilities") if isinstance(metadata, dict) else None
    entries = report.get("vulnerabilities")
    if not isinstance(counts, dict) or not isinstance(entries, dict):
        raise ValueError("npm audit has no counts or findings")
    return counts, entries


def finding_paths(name, finding, resolved):
    if not isinstance(finding, dict) or finding.get("severity") not in SEVERITIES:
        raise ValueError(f"invalid advisory severity: {name}")
    nodes = finding.get("nodes")
    via = finding.get("via")
    if not isinstance(nodes, list) or not nodes or not isinstance(via, list) or not via:
        raise ValueError(f"npm audit finding lacks affected paths or sources: {name}")
    if any(not isinstance(node, str) or resolved.get(node, (None,))[0] != name for node in nodes):
        raise ValueError(f"npm audit finding does not match resolved paths: {name}")
    return via


def direct_advisory(item):
    return (
        isinstance(item, dict) and type(item.get("source")) is int
        and isinstance(item.get("url"), str) and item["url"].startswith("https://")
        and isinstance(item.get("range"), str) and item["range"]
    )


def finding_sources(name, via, entries):
    leaves, references = set(), set()
    for item in via:
        if isinstance(item, str) and item in entries:
            references.add(item)
        elif direct_advisory(item):
            leaves.add((name, item["source"], item["url"]))
        else:
            raise ValueError(f"npm audit has an unresolved source: {name}")
    return leaves, references


def audit_details(report, resolved, status):
    """Reject npm errors, incomplete reports, and advisory nodes absent from the lock."""
    counts, entries = audit_inputs(report)
    pairs = {
        name: finding_sources(name, finding_paths(name, finding, resolved), entries)
        for name, finding in entries.items()
    }
    summary = Counter(entry["severity"] for entry in entries.values())
    expected = {severity: summary[severity] for severity in SEVERITIES} | {"total": len(entries)}
    if counts != expected or type(status) is not int or status != int(bool(entries)):
        raise ValueError("npm audit counts, findings, and exit status do not agree")

    def sources(name, parents=()):
        if name in parents:
            raise ValueError(f"cyclic audit dependency reference: {name}")
        leaves, references = pairs[name]
        direct = leaves.copy()
        for parent in references:
            direct.update(sources(parent, (*parents, name)))
        return direct

    blocking = set()
    for name, finding in entries.items():
        proven = sources(name)
        if finding["severity"] in BLOCKING:
            blocking.update(proven)
    return {
        "counts": expected,
        "advisories": [
            {
                "package": name,
                "source": source,
                "url": url,
                "blocking": (name, source, url) in blocking,
                "affected": {node: resolved[node][1] for node in sorted(entries[name]["nodes"])},
            }
            for name, source, url in sorted(set().union(*(leaves for leaves, _ in pairs.values())))
        ],
    }


def classify(host, bundle, installed):
    """Compare affected exact versions through two independently validated audits."""
    def key(advisory):
        return advisory["package"], advisory["source"], advisory["url"]

    by_product = {key(advisory): advisory for advisory in bundle["advisories"]}
    evidence = {"probe_only": [], "shared": [], "bundle_only": [], "unattributed": []}
    represented = set()
    for advisory in host["advisories"]:
        identity = key(advisory)
        product = by_product.get(identity)
        if product:
            category = "shared"
            represented.add(identity)
        elif any((advisory["package"], version) in installed for version in advisory["affected"].values()):
            # The identical affected version exists on both sides. An inconsistent
            # audit cannot establish that the issue is upstream-only.
            category = "unattributed"
        else:
            category = "probe_only"
        evidence[category].append({"probe": advisory, "bundle": product})
    evidence["bundle_only"] = [
        product for identity, product in by_product.items() if identity not in represented
    ]
    return evidence


def audit_bundle(archive, output):
    source = Path(__file__).resolve().parents[1] / "integrations/dsh/bundle"
    archive_digest = inspect(archive, source)  # Check these exact bytes against the reviewed payload.
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="dsh-bundle-audit-") as work:
        cwd = Path(work)
        subprocess.run([
            "npm", "install", "--ignore-scripts", "--no-audit", "--no-fund",
            PRODUCTION, "--save-exact", str(archive.resolve()),
        ], cwd=cwd, check=True)
        subprocess.run(
            ["npm", "ls", "--all", PRODUCTION, "--json"],
            cwd=cwd, check=True, stdout=subprocess.DEVNULL,
        )
        with (output / AUDIT).open("wb") as report:
            status = subprocess.run(
                ["npm", "audit", "--json", PRODUCTION, "--audit-level=info"],
                cwd=cwd, stdout=report, check=False,
            ).returncode
        shutil.copyfile(cwd / LOCK, output / LOCK)
    write_json(output / "evidence.json", {
        "archive_sha256": archive_digest,
        "audit_exit": status,
        "lock_sha256": sha256(output / LOCK),
        "audit_sha256": sha256(output / AUDIT),
    })
    _, result = load_bundle(output)
    print("Packed Bundle npm audit:", json.dumps(result["counts"], sort_keys=True))
    return 1 if any(result["counts"][name] for name in BLOCKING) else 0


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_bundle(directory):
    status = read_json(directory / "evidence.json")
    if not isinstance(status, dict) or not re.fullmatch(r"[0-9a-f]{64}", status.get("archive_sha256", "")):
        raise ValueError("Bundle audit evidence has no archive identity")
    lock, report = directory / LOCK, directory / AUDIT
    if status.get("lock_sha256") != sha256(lock) or status.get("audit_sha256") != sha256(report):
        raise ValueError("Bundle dependency evidence digest mismatch")
    resolved = inventory(read_json(lock), BUNDLE)
    result = audit_details(read_json(report), resolved, status.get("audit_exit"))
    return resolved, result


def smoke_scope(host, bundle, evidence):
    """Only a clean probe or proven host-exclusive High can reach isolated smoke."""
    if evidence["unattributed"] or host["counts"]["critical"]:
        return "blocked"
    if any(bundle["counts"][level] for level in BLOCKING):
        return "blocked"
    if any(item["probe"]["blocking"] for item in evidence["shared"]):
        return "blocked"
    return "probe-only-high" if host["counts"]["high"] else "clean"


def attribute(host_lock, host_audit, host_status, bundle_dir, output):
    installed, bundle = load_bundle(bundle_dir)
    resolved = inventory(read_json(host_lock), HOST)
    host = audit_details(read_json(host_audit), resolved, host_status)
    evidence = classify(host, bundle, set(installed.values()))
    scope = smoke_scope(host, bundle, evidence)
    write_json(output, evidence)
    if os.environ.get("GITHUB_OUTPUT"):
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as outputs:
            outputs.write(f"smoke_scope={scope}\n")
    counts = {category: len(findings) for category, findings in evidence.items()}
    print("DSH advisory source attribution:", json.dumps(counts, sort_keys=True))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
            summary.write("DSH audit sources (not a release or compatibility decision):\n\n")
            for category, count in counts.items():
                summary.write(f"- `{category}`: {count}\n")
    return 1 if evidence["unattributed"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    bundle = commands.add_parser("bundle")
    bundle.add_argument("archive", type=Path)
    bundle.add_argument("output_dir", type=Path)
    comparison = commands.add_parser("attribute")
    comparison.add_argument("host_lock", type=Path)
    comparison.add_argument("host_audit", type=Path)
    comparison.add_argument("host_status", type=int)
    comparison.add_argument("bundle_dir", type=Path)
    comparison.add_argument("output", type=Path)
    decision = commands.add_parser("decide-smoke")
    decision.add_argument("scope")
    decision.add_argument("policy_exit")
    args = parser.parse_args()
    try:
        if args.command == "decide-smoke":
            permitted = {("clean", "0"), ("probe-only-high", "0"), ("probe-only-high", "3")}
            allowed = (args.scope, args.policy_exit) in permitted
            print(f"run={str(allowed).lower()}")
            return 0
        if args.command == "bundle":
            return audit_bundle(args.archive, args.output_dir)
        return attribute(args.host_lock, args.host_audit, args.host_status, args.bundle_dir, args.output)
    except (OSError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"DSH audit evidence unavailable: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())

