# Privacy, scope and field provenance

## Capture boundary

`@plugin.on(turn.before_start)` maps to the installed Hermes `pre_llm_call`
lifecycle event. The installed call site in `agent/turn_context.py`,
`_collect_pre_llm_call_context`, passes `original_user_message`, session/turn IDs,
requested model, platform and parent-session ID. It also passes history, but
this plugin never accesses or serializes that history. The SDK may project the
whole event before the callback; the ledger intentionally persists only its
allowlisted fields. It does not hook raw API bodies or stream deltas.

Capture requires boolean `capture: true`, platform exactly `cli`, `tui` or
`desktop`, no parent-session ID, and nonempty session/turn IDs. Unknown platforms
are skipped rather than inferred from process environment. Only string user
messages or `text`/`input_text` blocks are accepted. Other blocks/media are
omitted. Blank and over-100,000-character extracted turns are skipped, not
truncated. A leading `/ledger-private` skips the entire entry.

The hook cannot establish that every root local event came from a human:
automation/cron/retry routed by Hermes as a local root user turn may be captured.
It is not an all-input/keystroke logger. `/steer` has a separate hook deliberately
not subscribed here; pre-turn slash commands may not reach this hook. Hermes
persist-disabled/safe-worker paths can suppress dispatch. Fallback models,
compressed-session transitions and retries depend on Hermes's supplied IDs.
Duplicate `(session_id, turn_id)` events are ignored; equal text with a new
turn ID is a separate turn. Other plugins may alter messages before dispatch.

## Stored schema (version 0.1.0)

SQLite `turns`: `id`, `session_id`, `turn_id`, `captured_at`, `prompt`, `metadata`.
`metadata` is JSON. Each fact has a `value` and `source`; unavailable labels
have null value and source `unavailable`.

| Field | Meaning and source |
| --- | --- |
| `prompt` | Extracted `turn.before_start.user_message`, redacted before storage; not guaranteed byte-identical raw input. |
| `agent` | `Hermes Agent`, static identity of this runtime integration, not proof of a particular person/instance. |
| `agent_label` | Optional explicit operator `settings.agent_label`; no auto-detected instance identity. |
| `project` | Optional explicit operator `settings.project`; no cwd, repository or transcript inspection. |
| `model` | Hook model at turn start: requested model, not verified response/fallback model. |
| `platform` | Hook platform, not independently authenticated surface identity. |
| `session`, `turn` | Hook IDs; do not imply globally unique IDs across independent installations. |
| `time` / `captured_at` | UTC local wall clock when insertion was attempted, not original sent time or provider time. |

Source strings are recorded with every row. Metadata strings also pass through
redaction. No user/sender ID, full cwd/path, task instruction, assistant response,
tool arguments/results, reasoning, full event dump or conversation history is
stored. Deliberately pasted reasoning/tool text inside a user prompt cannot be
semantically distinguished from other user text; avoid submitting sensitive text.

## Redaction and operational boundaries

Hermes's redaction service is mandatory; a failure skips capture. Additional
local patterns mask common token shapes, credential assignments, bearer tokens
and PEM private-key blocks. Neither layer is an exhaustive secret/PII detector.
Do not paste secrets. Names, personal data, prose passwords, unusual credentials
and encoded secrets may remain. No secrets are deliberately fetched or copied.
No environment values are enumerated and no credential store is opened by this
plugin. The installer/search CLI uses only `HERMES_HOME` for profile selection.

An exception produces a generic warning with no prompt/exception detail, returns
no directive, and does not block the turn. Capture can therefore have gaps on
permission, disk, SQLite lock or redaction errors. No retries/background queue
are created; there is no upload/export endpoint or automatic backfill.

The private directory/file modes are not encryption, inter-user authorization,
or protection from same-user plugins. Obvious symlink/hardlink ledger paths are
refused, but hostile same-user concurrent path replacement is outside the threat
model. Keep storage out of shared/synced folders and public web roots. No retention
policy runs automatically. Search output itself contains private user text; the
operator must authorize any display, export or use in a model context.

Skill/plugin removal does not erase the ledger, backups, normal Hermes session
logs or provider copies. `/ledger-private` suppresses this plugin only, not those
other systems. Do not claim otherwise.
