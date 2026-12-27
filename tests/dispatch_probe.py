"""Run in a fresh subprocess with isolated HERMES_HOME; synthetic content only."""
import json
import os
from pathlib import Path
import sys

home = Path(os.environ.get('HERMES_HOME', ''))
assert home.name.startswith('prompt-ledger-test-'), 'Refuse non-test profile'
from hermes_cli.plugins import discover_plugins, get_plugin_manager
from hermes_cli.lifecycle import invoke_hook

# This is the actual installed Hermes discovery + lifecycle dispatcher, not a mock.
discover_plugins()
pm = get_plugin_manager()
print(json.dumps({'plugins': [p for p in pm.list_plugins() if p.get('name') == 'prompt-ledger']}, default=str))
assert any(p.get('name') == 'prompt-ledger' and p.get('enabled') for p in pm.list_plugins())

def emit(turn_id, **override):
    payload = dict(session_id='synthetic-session', task_id='synthetic-task', turn_id=turn_id,
                   user_message='Synthetic cactus search fixture',
                   conversation_history=[{'role': 'assistant', 'content': 'DO_NOT_COPY_REASONING_FIXTURE'},
                                         {'role': 'tool', 'content': 'DO_NOT_COPY_TOOL_FIXTURE'}],
                   is_first_turn=True, model='synthetic/model', platform='cli',
                   parent_session_id='', sender_id='DO_NOT_COPY_SENDER_FIXTURE')
    payload.update(override)
    result = invoke_hook('pre_llm_call', **payload)
    assert not any(x for x in result), result

emit('turn-1')
emit('turn-1')  # Same event twice must remain a single row.
emit('turn-remote', platform='discord')
emit('turn-unknown', platform='')
emit('turn-child', parent_session_id='synthetic-parent')
emit('turn-private', user_message='/ledger-private Synthetic not for ledger')
emit('turn-multimodal', user_message=[{'type': 'text', 'text': 'Synthetic fern fixture'},
                                    {'type': 'image_url', 'image_url': {'url': 'DO_NOT_COPY_IMAGE_FIXTURE'}},
                                    {'type': 'reasoning', 'text': 'DO_NOT_COPY_HIDDEN_FIXTURE'}])
emit('turn-secret', user_message='Synthetic password=fixture-secret-value and Bearer fixture-token-value')
emit('turn-oversize', user_message='x' * 100001)

import sqlite3
path = home / 'plugin-data' / 'prompt-ledger' / 'ledger.sqlite3'
if os.environ.get('PROBE_CAPTURE') == 'off':
    assert not path.exists(), 'Disabled capture wrote a ledger'
    print('PASS: actual dispatch with capture off wrote no ledger')
else:
    assert path.exists(), 'Hook did not create ledger'
    with sqlite3.connect(path) as db:
        rows = db.execute('SELECT prompt,metadata FROM turns ORDER BY id').fetchall()
    assert len(rows) == 3, len(rows)
    blob = json.dumps(rows)
    for marker in ['DO_NOT_COPY', 'fixture-secret-value', 'fixture-token-value', 'synthetic-parent']:
        assert marker not in blob, marker
    assert rows[0][0] == 'Synthetic cactus search fixture', rows[0]
    meta = json.loads(rows[0][1])
    assert meta['project']['value'] == 'synthetic-project'
    assert meta['agent_label']['value'] == 'synthetic-agent'
    assert meta['model']['value'] == 'synthetic/model'
    assert 'requested' in meta['model']['source']
    assert meta['session']['value'] == 'synthetic-session'
    assert meta['project']['source'] == 'operator settings.project'
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    print('PASS: actual dispatch captured 3 synthetic rows; duplicate/exclusion/redaction/provenance/modes verified')

from hermes_cli.config import load_config
mode = load_config().get('plugins', {}).get('isolation', 'in_process')
host = getattr(pm, '_plugin_host_instance', None)
if mode == 'host':
    assert host is not None and host.alive and host.pid != os.getpid(), 'Host mode did not use a child process'
    print('PASS: host isolation uses a live separate process')
else:
    assert host is None, 'Unexpected host in in-process mode'

# Stop only this disposable manager's child, never a running user's plugin host.
if host is not None:
    host.shutdown()
