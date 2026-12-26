"""Central semantic versioning loader and CLI reporter for KaliOS Sonoma Edition."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

VERSION_FILE = Path(__file__).resolve().parent.parent / "VERSION"
SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>[0-9A-Za-z.-]+))?(?:\+(?P<build>[0-9A-Za-z.-]+))?$"
)


@dataclass(frozen=True)
class VersionInfo:
    version: str
    major: int
    minor: int
    patch: int
    prerelease: str
    is_prerelease: bool
    git_branch: Optional[str] = None
    git_commit: Optional[str] = None


def read_version(version_file: Path = VERSION_FILE) -> str:
    try:
        text = version_file.read_text(encoding="utf-8").strip()
        if text and SEMVER_RE.match(text):
            return text
    except OSError:
        pass
    return "0.0.0-dev"


def parse_semver(ver: str) -> Optional[VersionInfo]:
    m = SEMVER_RE.match(ver.strip())
    if not m:
        return None
    pre = m.group("prerelease") or ""
    return VersionInfo(
        version=ver.strip(),
        major=int(m.group("major")),
        minor=int(m.group("minor")),
        patch=int(m.group("patch")),
        prerelease=pre,
        is_prerelease=bool(pre),
    )


def _git_meta(repo_root: Path) -> tuple[Optional[str], Optional[str]]:
    if not (repo_root / ".git").exists():
        return None, None
    try:
        branch = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--abbrev-ref", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout.strip() or None
        commit = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout.strip() or None
        return branch, commit
    except (OSError, subprocess.SubprocessError):
        return None, None


def get_version_info(version_file: Path = VERSION_FILE) -> VersionInfo:
    raw = read_version(version_file)
    parsed = parse_semver(raw) or VersionInfo(
        version=raw, major=0, minor=0, patch=0, prerelease="dev", is_prerelease=True
    )
    branch, commit = _git_meta(version_file.parent)
    return VersionInfo(
        version=parsed.version,
        major=parsed.major,
        minor=parsed.minor,
        patch=parsed.patch,
        prerelease=parsed.prerelease,
        is_prerelease=parsed.is_prerelease,
        git_branch=branch,
        git_commit=commit,
    )


def is_upgrade_compatible(current_ver: str, target_ver: str) -> tuple[bool, str]:
    """Enforce SemVer upgrade rules (major bumps require explicit migration)."""
    cur = parse_semver(current_ver)
    tgt = parse_semver(target_ver)
    if cur is None or tgt is None:
        return False, f"invalid semver ({current_ver!r} -> {target_ver!r})"
    if (tgt.major, tgt.minor, tgt.patch) < (cur.major, cur.minor, cur.patch):
        return False, f"downgrade blocked ({current_ver} -> {target_ver})"
    if tgt.major > cur.major:
        return False, f"major upgrade ({current_ver} -> {target_ver}) requires manual migration"
    return True, f"compatible ({current_ver} -> {target_ver})"


def main() -> int:
    parser = argparse.ArgumentParser(description="KaliOS Sonoma Edition version reporter")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args()
    info = get_version_info()
    if args.json:
        print(json.dumps(asdict(info), indent=2))
    else:
        meta = f" ({info.git_branch}@{info.git_commit})" if info.git_commit else ""
        channel = "pre-release" if info.is_prerelease else "stable"
        print(f"KaliOS Sonoma Edition {info.version} [{channel}]{meta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
