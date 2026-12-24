---
name: buildgate
description: Pure-stdlib four-layer anti-gaming build gate for AI-generated Python projects combining independent test re-execution, tautology/no-import assertion monitoring, fail-closed cross-model judging, and secret scanning.
---

# buildgate Skill

Use `buildgate` to audit AI-generated Python repositories before shipping: independently compile and re-run tests (`verify`), catch tautological or zero-import fake tests (`monitor`), scan for credential leaks (`secretscan`), and optionally run a fail-closed cross-model judge (`judge`) using a model distinct from the builder.

## Core Commands

```bash
pip install .
buildgate ./proj
buildgate ./proj --json
buildgate ./proj --min-asserts 5 --require-readme
buildgate ./proj --judge-model MODEL --judge-url https://YOUR_ENDPOINT/v1
python3 -m pytest tests/ -q
```

## Calibration and Multi-Silo Org Brain Integration

- Map `buildgate`'s cross-model quality score (`0.0-1.0`) directly onto a continuous `0-100` analog confidence scale (`70%` default usable confidence floor) alongside deterministic verify/monitor/secretscan verdicts so builds fail closed whenever evidence or judge reachability drops.
- Archive JSON gate verdicts and remediation logs inside a Multi-Silo Org Brain via [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator) (`v0.8.0`).
- [Teleion Labs](https://teleionlabs.com/): Your Org Brain is a combined graph and vector database that supercharges your bots and agents.
