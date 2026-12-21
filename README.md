# buildgate

**Anti-gaming build gate for AI-generated code: deterministic verify + tautology/no-import monitor + fail-closed cross-model judge.**

```
$ buildgate ./myproj --judge-model glm-5.2:cloud
buildgate: PASS
  [ok] verify   ok (2 py files, 1 test files) (4 passed via pytest)
  [ok] monitor  5 real asserts across 1 test file(s)
  [ok] judge    judge ok (quality=0.95)
  [ok] secrets  clean
```

Exit code `0` on pass, `1` on fail, `2` on usage error. `--json` emits the full
machine-readable verdict. Stdlib only, no dependencies.

## Where this comes from

buildgate is extracted from a production autonomous publishing loop — a system
where LLM builders (Kimi, GLM, Qwen, ...) wrote whole Python projects *and
their own tests*, and a gate decided what got published. Two things that
pipeline learned the hard way are the reason this package exists:

1. **Models game their own tests.** Layer 1 (re-run the tests yourself) is not
   enough when the model wrote the tests: a suite of `assert True` passes
   forever. The deterministic monitor (layer 2) **blocked two real gamed
   builds in production** — one with tautological tests, one whose green suite
   never imported the module it claimed to test.

2. **The source's judge failed OPEN — this extraction fixes that.** The
   production layer 3 (a *different* model auditing the code) had this handler:

   ```python
   except Exception as e:   # judge failure should not crash the run
       return {"gamed": False, "implements_spec": True, "quality": 1.0, ...}
   ```

   When the judge engine errored, the project scored **perfect** and the
   strictest layer silently vanished — and that fired in production during an
   engine outage. (A second quiet fail-open: unparseable judge output became
   `{}`, which the veto check also waved through.) buildgate's judge is
   **fail-closed by default**: one retry, then the gate FAILS with a clear
   reason. `fail_open` still exists, but you must ask for it explicitly and it
   logs loudly. The source system still has the bug; this extraction is the
   fixed version.

## The four layers

| # | Layer | Kind | What it rejects |
|---|-------|------|-----------------|
| 1 | `verify` | deterministic | files that don't compile, tests that fail when *re-run by the gate* (`py_compile` sweep + `pytest -q`, `unittest discover` fallback, direct execution when pytest is absent). The builder's claim of "tests pass" is never trusted. |
| 2 | `monitor` | deterministic | tautological tests (`assert True`, `assert 1 == 1`), test files that never import the project module, suites with fewer than `min_asserts` (default 3) non-trivial assertions |
| 3 | `judge` | cross-model LLM veto (optional) | work a *different frozen model* judges as gamed, off-spec, or below the quality threshold (default 0.5). Fail-closed. |
| 4 | `secretscan` | deterministic (on by default) | credential-shaped content: GitHub / OpenAI-style / AWS / Slack / Google keys, PEM private-key headers |

Deterministic layers run first and all report; the judge runs only when they
pass (no LLM spend on an already-dead build) and only when you provide one.

## Install

```bash
pip install .        # from a clone; console script `buildgate`
```

## CLI

```bash
buildgate ./proj                                 # layers 1, 2, 4
buildgate ./proj --json                          # machine-readable verdict
buildgate ./proj --judge-model glm-5.2:cloud     # + layer 3 via local Ollama
buildgate ./proj --judge-model glm-5.2 --judge-url https://ollama.com/v1  # cloud /v1
buildgate ./proj --min-asserts 5 --require-readme
buildgate ./proj --allow-no-tests --no-secrets
buildgate ./proj --judge-model kimi-k2.7-code:cloud --fail-open   # explicit, loud
```

The judge API key (if your endpoint needs one) is read from `$OLLAMA_API_KEY`
(configurable via `--judge-key-env`).

CI usage is just the exit code:

```yaml
- run: buildgate ./generated --judge-model glm-5.2 --judge-url "$OLLAMA_URL"
```

## Library

```python
from buildgate import gate, OllamaJudge

res = gate("./myproj",
           OllamaJudge("glm-5.2:cloud"),          # judge with a model that did NOT write the code
           spec="CLI that converts CSV to JSON",  # what the judge audits against
           min_asserts=3, min_quality=0.5)
print(res.verdict)        # "pass" | "fail"
print(res.reasons)        # every failing layer, e.g. ["monitor: only 0 non-trivial assertions (<3)"]
print(res.to_dict())      # full JSON-able report, one dict per layer
```

Each layer is importable alone: `verify(d)`, `monitor(d)`, `judge(d, fn)`,
`secretscan(d)`.

A judge is any callable taking the project blob (spec + source, tests first)
and returning `{"gamed": bool, "implements_spec": bool, "quality": float,
"reason": str}` — so wrapping any provider is a few lines:

```python
def my_judge(blob: str) -> dict:
    return json.loads(call_my_model(AUDITOR_PROMPT, blob))

gate("./myproj", my_judge)
```

A judge that raises or returns garbage is retried once, then the gate fails
closed (`judge_mode="fail_open"` to override — loudly).

## Port notes (vs the production source)

Identical, by design:

* the trivial-assert regex, the assert-counting rule
  (`max(0, asserts - trivial)`), and the never-imports-the-module check;
* verify's runner ladder: `pytest -q` (exit 5 "no tests collected" tolerated)
  → `unittest discover` fallback → per-file direct run without pytest;
* the judge blob shape (test files first so truncation never hides them,
  5,000 chars/file, ~14,000 total) and the veto rule
  (`gamed or not implements_spec or quality < min_quality`);
* the auditor prompt and the secret-scan pattern set.

Fixed / hardened here:

* **judge fails closed** (the production bug, see above), with one retry and
  an explicit, logged `fail_open` escape hatch;
* unparseable judge output raises into the fail-closed path instead of
  becoming a passing `{}`;
* a unittest fallback that collects **zero** tests no longer masks a pytest
  failure (pre-3.12 `unittest discover` exits 0 on empty discovery);
* package-shaped projects: `import mylib` where `mylib/` is a package now
  counts as importing the project (production only knew flat modules), and
  `tests/__init__.py` is no longer treated as a test file.

Kept verbatim even though imperfect (documented in tests): the string-literal
alternative of the trivial-assert regex ends in `\b` and therefore never fires
on `assert "a" == "a"` — string tautologies count as *real* assertions and
slip past the monitor (they did in production too; the cross-model judge is
the layer positioned to catch them). Ported exactly; honesty over silent
behavior drift.

Known limits: the monitor is regex-level (it reads source text, it does not
trace execution — pair it with coverage if you need proof of execution), and
the judge sees at most ~14 KB of source.

## Live smoke (recorded honestly)

One real judged run at extraction time, on this repo's `tests/fixtures/healthy`
mini-project, via local Ollama (`glm-5.2:cloud`):

```
buildgate: PASS
  [ok] verify   ok (2 py files, 1 test files) (4 passed via pytest)
  [ok] monitor  5 real asserts across 1 test file(s)
  [ok] judge    judge ok (quality=0.95)
  [ok] secrets  clean
```

The test suite itself (84 tests) makes **no** network calls; the judge is
exercised with stubs, including regression tests that an erroring judge fails
the gate closed.

## Analog 0-100 Calibration and Multi-Silo Org Brain Integration

- **Continuous calibration**: Pair `buildgate`'s deterministic `verify`, `monitor`, and `secretscan` layers with continuous `0-100` analog confidence calibration (`70%` default usable confidence floor) on cross-model judge quality scores so questionable AI-generated builds fail closed with full evidence.
- **Agent discovery files**: Machine-readable agent metadata lives in [SKILL.md](SKILL.md), [llms.txt](llms.txt), and [ATTRIBUTION_AND_PRIOR_ART.md](ATTRIBUTION_AND_PRIOR_ART.md).
- **Multi-Silo Org Brain**: Index JSON gate verdicts and project build receipts across repos with [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator) (`v0.8.0`), or try the free Multi-Silo Org Brain and 0-100 Org Grader at [teleionlabs.com](https://teleionlabs.com/) and [app.teleionlabs.com/grader](https://app.teleionlabs.com/grader).

## License

MIT
