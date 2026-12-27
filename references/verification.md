# Verification and compatibility

## Verified release environment

- Linux; Python 3.14.9, SQLite from the active interpreter.
- Installed Hermes reports v1.1.1+3.ga91e8a9, source commit `a91e8a99063`.
- Hermes Python SDK API `0.1.0-beta` (beta API; no untested backward compatibility claim).
- Authoritative docs consulted: https://hermes-agent.nousresearch.com/docs/developer-guide/plugins/
  and installed SDK guide/source. The supported SDK was used, not deprecated
  native `register(ctx)` wiring.

Installed source inspection identified these contracts:

1. `hermes_sdk/hooks.py`: `turn.before_start` maps to `pre_llm_call`.
2. `hermes_sdk/snapshots.py`: `TurnInput` fields include user message, model,
   platform, session/turn IDs and parent-session ID.
3. `agent/turn_context.py::_collect_pre_llm_call_context`: dispatches
   `original_user_message` before inference, once per qualifying turn; skips
   persist-disabled execution. The plugin deliberately ignores supplied history.
4. `hermes_cli/cli_agent_setup_mixin.py`: normal CLI sets platform `cli`.
5. `hermes_cli/lifecycle.py`: real lifecycle dispatch reaches plugin manager.
6. `plugins/plugin_storage.py`: durable per-profile plugin data is separate from
   plugin installation. SDK `services.data_dir` follows the serving profile.
7. `tools/skills_hub_github.py`: current Hub GitHub fetch collects the complete
   skill directory, including noncanonical support directories such as `plugin/`.

Only Linux and the installed SDK were exercised. Search itself uses Python
stdlib only; Python 3.10+ and SQLite JSON functions are prerequisites, not claims
that every Python/OS version was tested. Unknown platform values are skipped.

## Executed checks

From the bundle directory, through the installed Hermes Python environment:

```text
python3 tests/test_ledger.py --hermes-integration
```

Result: **8 tests passed**. The integration test includes three fresh isolated
`HERMES_HOME` subprocess runs:

- `in_process`, capture true: plugin discovered with one hook; three synthetic
  rows stored, with duplicate replay ignored.
- `in_process`, capture false: actual hook dispatched but no ledger created.
- `host`, capture true: same three rows, with a live distinct plugin-host PID
  asserted and then shut down by the disposable manager.

Assertions cover remote/unknown platforms, child sessions, private-prefix skip,
multimodal text-only extraction, oversized-turn skip, redaction, no assistant/
tool/history/sender/media markers, requested-model provenance, project/agent
operator labels, session metadata and Linux file/directory modes. Additional
checks cover missing/string capture setting, redaction-service failure (no raw
write or exception-detail leak), unavailable labels/model, concurrent dedupe,
search filters, SQL-like literal queries, timezones, missing read-only database,
symlink/hardlink refusal and inactive copy/install refusal to overwrite.

This validates **real plugin discovery and lifecycle dispatch**, not just
calling a mock registration context. It does not run a full provider conversation,
exercise a live desktop/gateway UI or send any API/model request. The synthetic
dispatch payload matches the inspected installed call site. Temporary profiles
are deleted after tests; plugin host processes are explicitly shut down.
Test subprocesses inherit only PATH, isolated HOME, TMPDIR and test-specific
Hermes controls, not provider credentials or another profile's agent pins.

Separately executed in disposable homes:

```text
hermes plugins manifest plugin/prompt-ledger --check
hermes plugins validate plugin/prompt-ledger --require-sdk --json
```

Manifest matches declarations. Validator result: `ok: true`, no warnings,
security scan safe, host-ready. Installed skill frontmatter validator accepts
`SKILL.md`. Whole-bundle Skills Guard verdict: **safe**, with four medium
`python_subprocess` findings for intentional local test invocations; no high or
critical findings. These are not silently waived or hidden. Review test execution
before running untrusted releases; temporary profiles are not an OS sandbox.

## Release hygiene and reproducibility

`python3 scripts/build_release.py` creates a sibling `prompt-ledger.zip` containing
exactly the explicit allowlist under a single `prompt-ledger/` prefix. It rejects
unlisted source files, symlinks and hardlinked payloads; `.pyc` cache files are the
only tolerated generated files and are never archived. All payloads must decode
as UTF-8. It checks exact member names, CRC integrity and source-byte equality.
Stable ZIP timestamps/order/modes make repeated builds byte-identical in the
same environment. The builder prints the artifact size, member count and SHA-256.

No runtime database, prompt archive, session file, logs, credential material or
machine-local symlink is in the allowlist. Only new source, docs and synthetic
fixtures are shipped. A release verification should extract the ZIP to a fresh
directory, run the tests there, and compare a second build's SHA-256. Do not put
private test logs or ledgers into the release source tree.

## Limits and remaining operator actions

- Not published or activated on a live profile. Distribution/activation still
  requires explicit operator action and consent.
- Redaction is best effort; the ledger is local plaintext. Read privacy.md.
- Requested model is not proof of actual response model; project/agent labels
  are explicitly asserted, unknown values are null, capture time is local UTC.
- Hook coverage is not all user input; missing rows are not proof of absence.
- No automatic retention, migration/backfill, network sync or historical import.
