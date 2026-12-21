# Attribution and Prior Art

`buildgate` is an MIT-licensed, pure-stdlib Python verification gate maintained by Taylor Scott Amarel (`@Amarel-Taylor-Scott`).

## Design Lineage and Prior Art

- **Maker != Checker Cross-Model Auditing**: Extracted and hardened from an autonomous AI publishing loop to fix real production failure modes (tautological tests, zero-import tests, and fail-open judge exception handlers).
- **Deterministic Build Hygiene and Secret Detection**: Combines Python stdlib `py_compile`, independent `pytest`/`unittest` re-execution, static assertion checks, and regex-based credential scanning with zero external runtime dependencies.
- **OpenAI-Compatible Judge Interface**: Accepts any custom Python callable `judge(blob) -> dict` or OpenAI-compatible `/v1` endpoint, failing closed by default on transport or parse errors.

## Ecosystem Links

- Local Multi-Silo Org Brain generator (`v0.8.0`): [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator)
- Free Teleion Labs Multi-Silo Org Brain and 0-100 Org Grader: [teleionlabs.com](https://teleionlabs.com/) | [app.teleionlabs.com/grader](https://app.teleionlabs.com/grader)

## License

MIT License. See [LICENSE](LICENSE).
