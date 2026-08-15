"""Layer 4 (optional) — refuse to ship files containing credential material.

Ported from ``dev_loop/autopilot/autopilot.py`` (``SECRET_RE`` +
``secret_hits()``): the pattern set the autopilot ran before every publish.
Covers GitHub tokens (classic, OAuth, fine-grained), ``sk-`` API keys, AWS
access key ids, PEM private-key headers, Slack tokens and Google API keys.

This is a pre-ship tripwire, not a full secret scanner — pair it with GitHub
push protection / gitleaks for depth. It exists in the gate because a
generated project that embeds a live credential must never pass, no matter how
good its tests are.
"""

from __future__ import annotations

import glob
import os
import re
from dataclasses import dataclass, field

__all__ = ["SECRET_RE", "SecretScanResult", "secretscan"]

#: Exact production pattern set (mirrors publish_to_github.sh).
SECRET_RE = re.compile(
    r"ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|sk-[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,}")


@dataclass
class SecretScanResult:
    """``ok`` iff no file matched any secret pattern."""

    ok: bool
    hits: list[str] = field(default_factory=list)  # relpaths of matching files

    def to_dict(self) -> dict:
        return {"ok": self.ok, "hits": list(self.hits)}


def secretscan(project_dir: str) -> SecretScanResult:
    """Scan every file (``.git/`` excluded) for known secret formats."""
    d = project_dir
    hits: list[str] = []
    for p in glob.glob(os.path.join(d, "**", "*"), recursive=True):
        rel = os.path.relpath(p, d)
        if not os.path.isfile(p) or ".git" in rel.split(os.sep):
            continue
        try:
            with open(p, encoding="utf-8", errors="ignore") as f:
                if SECRET_RE.search(f.read()):
                    hits.append(rel)
        except OSError:
            pass
    return SecretScanResult(not hits, hits)
