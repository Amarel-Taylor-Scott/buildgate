"""The gate — verify → monitor → judge (→ secret scan), one verdict.

This is the composition the autopilot ran inline before every publish
(``run_once()``), extracted as a single call with a machine-readable result:

* **Layer 1 — verify** (deterministic): ``py_compile`` everything, re-run the
  tests. The builder's word is never trusted.
* **Layer 2 — monitor** (deterministic): reject tautological tests, tests that
  never import the project, suites with too few real assertions.
* **Layer 3 — judge** (cross-model LLM veto, optional): a *different* model
  audits code + tests against the spec. Fail-closed by default.
* **Layer 4 — secret scan** (deterministic, on by default): refuse anything
  containing credential-shaped strings.

The judge runs only when the deterministic layers pass (as in production —
no LLM spend on an already-failed build) and only when a ``judge_fn`` is
given. Deterministic layers all run and all report, so one gate call gives
the complete picture.
"""

from __future__ import annotations

from dataclasses import dataclass

from .judge import Judge, JudgeResult, judge
from .monitor import MonitorResult, monitor
from .secretscan import SecretScanResult, secretscan
from .verify import VerifyResult, verify

__all__ = ["GateResult", "gate"]


@dataclass
class GateResult:
    """Machine-readable gate verdict.

    ``verdict`` is ``"pass"`` or ``"fail"``; ``reasons`` lists every layer
    failure (empty on pass). ``judge`` is ``None`` when the judge layer was
    skipped (no ``judge_fn``, or a deterministic layer already failed).
    """

    ok: bool
    verdict: str
    reasons: list[str]
    verify: VerifyResult
    monitor: MonitorResult
    judge: JudgeResult | None = None
    secrets: SecretScanResult | None = None
    judge_skipped: str | None = None   # why the judge layer did not run

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "verdict": self.verdict,
            "reasons": list(self.reasons),
            "layers": {
                "verify": self.verify.to_dict(),
                "monitor": self.monitor.to_dict(),
                "judge": self.judge.to_dict() if self.judge else None,
                "secrets": self.secrets.to_dict() if self.secrets else None,
            },
            "judge_skipped": self.judge_skipped,
        }


def gate(project_dir: str, judge_fn: Judge | None = None, *,
         min_asserts: int = 3, allow_no_tests: bool = False,
         require_readme: bool = False, min_quality: float = 0.5,
         judge_mode: str = "fail_closed", judge_retries: int = 1,
         spec: str | None = None, scan_secrets: bool = True,
         timeout: int = 300) -> GateResult:
    """Run the full gate over ``project_dir`` and return one verdict.

    Args mirror the individual layers: :func:`buildgate.verify.verify`,
    :func:`buildgate.monitor.monitor`, :func:`buildgate.judge.judge`,
    :func:`buildgate.secretscan.secretscan`.
    """
    reasons: list[str] = []

    vres = verify(project_dir, require_readme=require_readme, timeout=timeout)
    if not vres.ok:
        reasons.append(f"verify: {vres.reason}")

    mres = monitor(project_dir, min_asserts=min_asserts,
                   allow_no_tests=allow_no_tests)
    if not mres.ok:
        reasons.append("monitor: " + "; ".join(mres.issues))

    jres: JudgeResult | None = None
    judge_skipped: str | None = None
    if judge_fn is None:
        judge_skipped = "no judge_fn configured"
    elif reasons:
        judge_skipped = "deterministic layers already failed"
    else:
        jres = judge(project_dir, judge_fn, min_quality=min_quality,
                     mode=judge_mode, retries=judge_retries, spec=spec)
        if not jres.ok:
            reasons.append(f"judge: {jres.reason}")

    sres: SecretScanResult | None = None
    if scan_secrets:
        sres = secretscan(project_dir)
        if not sres.ok:
            reasons.append(f"secrets: credential-shaped content in "
                           f"{', '.join(sres.hits[:5])}")

    ok = not reasons
    return GateResult(ok=ok, verdict="pass" if ok else "fail",
                      reasons=reasons, verify=vres, monitor=mres, judge=jres,
                      secrets=sres, judge_skipped=judge_skipped)
