"""buildgate — anti-gaming build gate for AI-generated code.

Three layers, deterministic first, extracted from a production autonomous
publishing loop:

1. :func:`verify` — re-compile + re-run the tests yourself; never trust the
   builder's claim.
2. :func:`monitor` — reject tautological tests, tests that never import the
   project, and suites with too few real assertions (this blocked real gamed
   builds in production).
3. :func:`judge` — a *different* model audits code + tests against the spec,
   **failing closed** when the judge is unavailable (the production source
   failed open; this extraction fixes that).

Plus an optional fourth deterministic layer, :func:`secretscan`.
Run them all at once with :func:`gate`.
"""

from .gate import GateResult, gate
from .judge import (JUDGE_SYSTEM_PROMPT, Judge, JudgeResult, OllamaJudge,
                    build_blob, judge)
from .monitor import TRIVIAL_ASSERT_RE, MonitorResult, monitor
from .secretscan import SECRET_RE, SecretScanResult, secretscan
from .verify import VerifyResult, verify

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "gate", "GateResult",
    "verify", "VerifyResult",
    "monitor", "MonitorResult", "TRIVIAL_ASSERT_RE",
    "judge", "Judge", "JudgeResult", "OllamaJudge", "build_blob",
    "JUDGE_SYSTEM_PROMPT",
    "secretscan", "SecretScanResult", "SECRET_RE",
]
