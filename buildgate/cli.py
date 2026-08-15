"""``buildgate`` CLI — gate a project directory, exit 0 (pass) / 1 (fail).

Examples::

    buildgate ./myproj
    buildgate ./myproj --json
    buildgate ./myproj --judge-model glm-5.2:cloud
    buildgate ./myproj --judge-model glm-5.2 --judge-url https://ollama.com/v1

The judge API key is taken from ``$OLLAMA_API_KEY`` (or ``--judge-key-env``)
when set; a local Ollama needs none.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys

from .gate import GateResult, gate
from .judge import OllamaJudge

__all__ = ["main"]


def _render(res: GateResult) -> str:
    lines = [f"buildgate: {res.verdict.upper()}"]
    v = res.verify
    lines.append(f"  [{'ok' if v.ok else 'FAIL'}] verify   {v.reason}"
                 + (f" ({v.tests_passed} passed via {v.runner})"
                    if v.tests_passed is not None else ""))
    m = res.monitor
    lines.append(f"  [{'ok' if m.ok else 'FAIL'}] monitor  "
                 + (f"{m.real_asserts} real asserts across {m.test_files} "
                    f"test file(s)" if m.ok else "; ".join(m.issues)))
    if res.judge is not None:
        j = res.judge
        lines.append(f"  [{'ok' if j.ok else 'FAIL'}] judge    {j.reason}")
    else:
        lines.append(f"  [--] judge    skipped ({res.judge_skipped})")
    if res.secrets is not None:
        s = res.secrets
        lines.append(f"  [{'ok' if s.ok else 'FAIL'}] secrets  "
                     + ("clean" if s.ok else f"hits: {', '.join(s.hits[:5])}"))
    if res.reasons:
        lines.append("reasons:")
        lines.extend(f"  - {r}" for r in res.reasons)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="buildgate",
        description="Anti-gaming build gate for AI-generated code: "
                    "deterministic verify + tautology/no-import monitor + "
                    "fail-closed cross-model judge.")
    ap.add_argument("project_dir", help="project directory to gate")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit the machine-readable verdict as JSON")
    ap.add_argument("--min-asserts", type=int, default=3,
                    help="minimum non-trivial assertions (default 3)")
    ap.add_argument("--allow-no-tests", action="store_true",
                    help="do not fail projects that have no test files")
    ap.add_argument("--require-readme", action="store_true",
                    help="fail when the project has no README")
    ap.add_argument("--no-secrets", action="store_true",
                    help="skip the secret-scan layer")
    ap.add_argument("--spec", default=None,
                    help="project spec/description shown to the judge")
    ap.add_argument("--judge-model", default=None, metavar="MODEL",
                    help="enable the LLM judge layer with this Ollama model "
                         "(e.g. glm-5.2:cloud)")
    ap.add_argument("--judge-url", default="http://localhost:11434",
                    help="Ollama base URL, native or OpenAI-style /v1 "
                         "(default: http://localhost:11434)")
    ap.add_argument("--judge-key-env", default="OLLAMA_API_KEY",
                    metavar="ENVVAR",
                    help="env var holding the judge API key, if any "
                         "(default: OLLAMA_API_KEY)")
    ap.add_argument("--min-quality", type=float, default=0.5,
                    help="judge quality threshold (default 0.5)")
    ap.add_argument("--fail-open", action="store_true",
                    help="EXPLICITLY let an unavailable judge pass the gate "
                         "(default is fail-closed; this is loudly logged)")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")

    d = args.project_dir
    if not os.path.isdir(d):
        print(f"buildgate: not a directory: {d}", file=sys.stderr)
        return 2

    judge_fn = None
    if args.judge_model:
        judge_fn = OllamaJudge(args.judge_model, base_url=args.judge_url,
                               api_key=os.environ.get(args.judge_key_env))

    res = gate(d, judge_fn,
               min_asserts=args.min_asserts,
               allow_no_tests=args.allow_no_tests,
               require_readme=args.require_readme,
               min_quality=args.min_quality,
               judge_mode="fail_open" if args.fail_open else "fail_closed",
               spec=args.spec,
               scan_secrets=not args.no_secrets)

    print(json.dumps(res.to_dict(), indent=2) if args.as_json else _render(res))
    return 0 if res.ok else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
