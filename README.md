# Prompt Ledger

Prompt Ledger remembers **what you asked Hermes**, even after Hermes shortens the conversation or you delete the chat. It keeps a separate, searchable file on the computer that runs Hermes. It doesn’t save the answer or the work Hermes produced.

**The plugin writes the log. The skill helps you search it.** You need the plugin to record new prompts. Downloading this project or installing the skill does **not** turn recording on.

## What does that look like?

Suppose you tell Hermes: “Compare the two backup options before we buy anything.” If recording is on, the plugin saves that message. Months later, even if the chat is gone, you can ask:

> Search my Prompt Ledger for “backup options.” What did I ask?

Hermes can show you the matching prompt and when it was saved. Use words you remember typing: the ledger matches text, not ideas. Searching for “storage plans” won’t find “backup options.”

## What gets saved?

Each entry includes your prompt text, the time it was saved, the chat it came from, and the model Hermes was asked to use. You can give the recorder a project name and an agent name; it won’t guess them for you.

Version 0.1.0 was tested on Linux. It records ordinary messages from the local Hermes command line, terminal chat, and Desktop. It doesn’t import old chats or save replies, attachments, or messages from remote messaging apps. Commands and instructions sent while Hermes is already working may not appear.

## Before you turn it on

The recorder does not upload your log, but the file is **not encrypted**. It tries to hide common secrets and can miss them. Don’t put passwords or API keys in a prompt. To leave one message out of **this ledger**, start it with `/ledger-private`. That does not make the message private from Hermes or your model provider.

## How to start

If you use Hermes in chat, you can ask it to walk you through setup:

> Help me set up Prompt Ledger from https://github.com/plausiblehuman/Prompt-Ledger. Show me which Hermes profile will record and where the file will live. Ask before turning recording on.

After you turn it on, send a harmless message with a distinctive phrase, such as “Remember the blue teapot test.” Then ask Hermes to search the ledger for “blue teapot.” Look for the **original message**, not the later search request.

<details>
<summary>Manual setup on Linux</summary>

These commands assume Python 3.10 or later, a compatible Hermes installation, and the default Hermes profile. If you use a named profile, use that profile’s directory instead of `~/.hermes` throughout.

1. Put the skill in your profile’s skills folder. For a first install:

   ```sh
   git clone https://github.com/plausiblehuman/Prompt-Ledger.git ~/.hermes/skills/prompt-ledger
   cd ~/.hermes/skills/prompt-ledger
   python3 scripts/prompt_ledger.py install --hermes-home ~/.hermes
   ```

   This copies the recorder into place. It is still off. If a destination already exists, stop and check what’s installed rather than overwriting it.

2. When you want recording to start, edit `~/.hermes/config.yaml`. Add `prompt-ledger` to your existing list of enabled plugins and set `capture: true` as shown. **Keep your other plugins and settings**; don’t paste a second `plugins:` section.

   ```yaml
   plugins:
     enabled: [prompt-ledger]
     entries:
       prompt-ledger:
         settings:
           capture: true
   ```

   If you want labels, add `project: my-project` or `agent_label: my-agent` underneath `capture`, at the same indentation.

3. Restart the Hermes instance that uses this profile. Send the test message above. From the skill folder, you can also search without asking a model:

   ```sh
   python3 scripts/prompt_ledger.py search 'blue teapot'
   ```

   Results appear newest first. `[]` means nothing matched in the selected ledger. For a named profile, pass `--db` followed by the path to its ledger file.

</details>

## Where is my log? How do I stop?

For the default profile, the file is `~/.hermes/plugin-data/prompt-ledger/ledger.sqlite3`. For a named profile, look under `plugin-data/prompt-ledger/` inside that profile’s directory.

To stop recording, change `capture: true` to `capture: false` and restart that Hermes instance. You can still search what you saved. Uninstalling the plugin does **not** erase the log. If you want to erase it, stop recording first, then remove only that profile’s `plugin-data/prompt-ledger/` folder. Backups may still contain copies.

[Privacy details](references/privacy.md) · [Tests and compatibility](references/verification.md) · [Skill instructions](SKILL.md) · [MIT license](LICENSE)
