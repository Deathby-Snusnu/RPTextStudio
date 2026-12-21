"""Verify a source-identified Windows package and optionally prepare a GitHub draft."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from app_build_info import APP_VERSION


def validate_version(version: str) -> str:
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version):
        raise ValueError("Expected an exact numeric version X.Y.Z (without v).")
    if version != APP_VERSION:
        raise ValueError(f"Requested version {version} does not match APP_VERSION {APP_VERSION}.")
    return f"v{version}"


def validate_commit(commit: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Expected a complete lowercase Git commit SHA.")


def verify_package(package: Path, version: str, commit: str) -> tuple[Path, ...]:
    """Accept only the three actual CI outputs for this version and commit."""
    validate_version(version)
    validate_commit(commit)
    name = f"RPTextStudio-Setup-{version}.exe"
    expected = {name, "build_info.json", "SHA256SUMS.txt"}
    if not package.is_dir() or package.is_symlink() or {p.name for p in package.iterdir()} != expected:
        raise ValueError("Unexpected or missing package entries.")
    installer, metadata, checksum = (package / p for p in (name, "build_info.json", "SHA256SUMS.txt"))
    for path in (installer, metadata, checksum):
        if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Missing, empty or non-regular package file: {path.name}")
    info = json.loads(metadata.read_text(encoding="utf-8"))
    if not isinstance(info, dict) or info.get("version") != version or info.get("commit") != commit:
        raise ValueError("Build metadata does not match the requested version and source.")
    with installer.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if checksum.read_text(encoding="ascii").splitlines() != [f"{digest}  {name}"]:
        raise ValueError("Installer SHA-256 or checksum filename mismatch.")
    return installer, metadata, checksum


def check_dispatch(version: str) -> tuple[str, str, str]:
    """A write-capable operation is only allowed on explicit main dispatch."""
    tag = validate_version(version)
    if (os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("DRAFT_RELEASE_REQUESTED") != "true"):
        raise ValueError("Draft creation requires explicit workflow_dispatch from main.")
    commit = os.environ.get("GITHUB_SHA", "")
    validate_commit(commit)
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("Invalid GitHub repository.")
    head = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    if head != commit:
        raise ValueError("Checked-out source differs from the workflow commit.")
    return tag, commit, repo


def create_draft(package: Path, version: str) -> None:
    tag, commit, repo = check_dispatch(version)
    assets = verify_package(package, version, commit)
    # Both queries must succeed. Never treat an API/auth/network error as absence.
    tags = subprocess.run(
        ["gh", "api", f"repos/{repo}/git/matching-refs/tags/{tag}", "--jq", ".[].ref"],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    releases = subprocess.run(
        ["gh", "api", "--paginate", f"repos/{repo}/releases?per_page=100", "--jq", ".[].tag_name"],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    if f"refs/tags/{tag}" in tags or tag in releases:
        raise ValueError(f"{tag} already exists as a tag or release/draft; no overwrite.")
    # No publish, delete, tag movement or --clobber operation is provided.
    # gh may leave a partial draft if an upload fails; a maintainer must review it.
    subprocess.run(
        ["gh", "release", "create", tag, *(str(p) for p in assets),
         "--repo", repo, "--draft", "--target", commit,
         "--title", f"RPTextStudio {version}", "--generate-notes"],
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("request", "verify", "draft"):
        p = sub.add_parser(action)
        p.add_argument("--version", required=True)
        if action != "request":
            p.add_argument("--package", required=True, type=Path)
        if action == "verify":
            p.add_argument("--commit", required=True)
    args = parser.parse_args()
    if args.action == "request":
        tag, commit, _ = check_dispatch(args.version)
        print(f"Draft requested for {tag} at {commit}")
    elif args.action == "verify":
        verify_package(args.package, args.version, args.commit)
        print("Package version, source identity and SHA-256 verified.")
    else:
        create_draft(args.package, args.version)


if __name__ == "__main__":
    main()
