"""Stdlib tests. Optional Hermes dispatch tests run with --hermes-integration."""
import concurrent.futures
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ledger', ROOT / 'plugin/prompt-ledger/ledger.py')
ledger = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ledger)
INTEGRATION = '--hermes-integration' in sys.argv
if INTEGRATION:
    sys.argv.remove('--hermes-integration')


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='prompt-ledger-test-')
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.db = self.home / 'private/ledger.sqlite3'

    def add(self, turn='one', text='Synthetic cactus fixture'):
        return ledger.append(self.db, session_id='synthetic-session', turn_id=turn, prompt=text,
                             metadata={'project': {'value': 'synthetic-project'}, 'model': {'value': 'synthetic/model'}})

    def test_dedupe_and_filters(self):
        self.assertTrue(self.add())
        self.assertFalse(self.add())
        self.assertTrue(self.add('two'))
        self.assertEqual(len(ledger.search(self.db, 'CACTUS', project='synthetic-project')), 2)
        self.assertEqual(len(ledger.search(self.db, model='synthetic/model', limit=1)), 1)
        self.assertEqual(ledger.search(self.db, session='missing'), [])
        self.assertEqual(ledger.search(self.db, "%' OR 1=1 --"), [])
        self.assertEqual(ledger.search(self.db, since='2100-01-01T00:00:00Z'), [])
        self.assertEqual(len(ledger.search(self.db, since='2000-01-01T00:00:00-06:00')), 2)
        self.assertRaises(ValueError, ledger.search, self.db, since='2000-01-01')
        self.assertRaises(ValueError, ledger.search, self.db, limit=0)

    def test_read_only_missing(self):
        self.assertEqual(ledger.search(self.db), [])
        self.assertFalse(self.db.parent.exists())

    def test_multimodal_and_redaction(self):
        self.assertIsNone(ledger.user_text({'role': 'assistant', 'content': 'not a user turn'}))
        self.assertEqual(ledger.user_text([{'type': 'text', 'text': 'synthetic'}, {'type': 'image', 'text': 'omit'}]), 'synthetic')
        self.assertNotIn('fixture-secret', ledger.sanitize('password=fixture-secret'))
        self.assertNotIn('fixture-token', ledger.sanitize('Authorization: Bearer fixture-token'))
        kind = 'PRIVATE KEY'
        pem = f'-----BEGIN {kind}-----\nfixture-material\n-----END {kind}-----'
        self.assertNotIn('fixture-material', ledger.sanitize(pem))

    def test_modes_and_symlinks(self):
        self.add()
        self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.db.parent.stat().st_mode & 0o777, 0o700)
        link = self.home / 'link.sqlite3'
        link.symlink_to(self.db)
        self.assertRaises(ValueError, ledger.search, link)
        hard = self.home / 'hard.sqlite3'
        os.link(self.db, hard)
        self.assertRaises(ValueError, ledger.search, hard)

    def test_concurrent_dedupe(self):
        self.add('init')
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            inserted = list(pool.map(lambda _: self.add('same'), range(10)))
        self.assertEqual(sum(inserted), 1)
        self.assertEqual(len(ledger.search(self.db)), 2)

    def test_cli_install_and_search(self):
        cli = [sys.executable, str(ROOT / 'scripts/prompt_ledger.py')]
        out = subprocess.run(cli + ['install', '--hermes-home', str(self.home)], text=True, capture_output=True, check=True)
        self.assertFalse(json.loads(out.stdout)['capture_enabled'])
        self.assertFalse((self.home / 'config.yaml').exists())
        target = self.home / 'plugins/prompt-ledger'
        self.assertEqual(sorted(p.name for p in target.iterdir()), ['__init__.py', 'ledger.py', 'plugin.yaml'])
        self.assertNotEqual(subprocess.run(cli + ['install', '--hermes-home', str(self.home)], capture_output=True).returncode, 0)
        self.add()
        out = subprocess.run(cli + ['search', 'cactus', '--db', str(self.db)], text=True, capture_output=True, check=True)
        self.assertEqual(len(json.loads(out.stdout)), 1)

    @unittest.skipUnless(INTEGRATION, 'requires installed Hermes; pass --hermes-integration')
    def test_capture_fail_closed_and_unknown_metadata(self):
        from types import SimpleNamespace
        package = ROOT / 'plugin/prompt-ledger'
        spec = importlib.util.spec_from_file_location('prompt_ledger_probe_package', package / '__init__.py', submodule_search_locations=[str(package)])
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        self.addCleanup(sys.modules.pop, spec.name, None)
        event = SimpleNamespace(platform='cli', parent_session_id='', session_id='synthetic-session',
                                turn_id='synthetic-turn', user_message='Synthetic aloe fixture', model=None)
        services = SimpleNamespace(settings={}, data_dir=self.db.parent,
                                   redaction=SimpleNamespace(redact=lambda text: text))
        ctx = SimpleNamespace(services=services)
        module.capture(ctx, event)
        self.assertFalse(self.db.parent.exists(), 'Absent capture setting must do nothing')
        services.settings = {'capture': 'true'}
        module.capture(ctx, event)
        self.assertFalse(self.db.parent.exists(), 'String true must not enable capture')
        services.settings = {'capture': True}
        def fail(text):
            raise ValueError('DO_NOT_COPY_EXCEPTION_FIXTURE')
        services.redaction = SimpleNamespace(redact=fail)
        with self.assertLogs(module.log, level='WARNING') as logs:
            module.capture(ctx, event)
        self.assertNotIn('DO_NOT_COPY_EXCEPTION_FIXTURE', str(logs.output))
        self.assertFalse(self.db.parent.exists(), 'Redaction failure must not store raw text')
        services.redaction = SimpleNamespace(redact=lambda text: text)
        module.capture(ctx, event)
        rows = ledger.search(self.db.parent / 'ledger.sqlite3')
        self.assertEqual(len(rows), 1)
        for key in ('project', 'agent_label', 'model'):
            self.assertEqual(rows[0]['metadata'][key], {'value': None, 'source': 'unavailable'})

    @unittest.skipUnless(INTEGRATION, 'requires installed Hermes; pass --hermes-integration')
    def test_actual_hermes_dispatch(self):
        for mode, capture in [('in_process', True), ('in_process', False), ('host', True)]:
            with self.subTest(mode=mode, capture=capture), tempfile.TemporaryDirectory(prefix='prompt-ledger-test-') as tmp:
                home = Path(tmp)
                shutil.copytree(ROOT / 'plugin/prompt-ledger', home / 'plugins/prompt-ledger', ignore=shutil.ignore_patterns('__pycache__'))
                # Own disposable config only. No live profile is read or modified.
                (home / 'config.yaml').write_text('plugins:\n  isolation: ' + mode + '\n  enabled: [prompt-ledger]\n  entries:\n    prompt-ledger:\n      settings:\n        capture: ' + str(capture).lower() + '\n        project: synthetic-project\n        agent_label: synthetic-agent\n', encoding='utf-8')
                # Explicit non-secret environment allowlist; do not inherit credentials/profile pins.
                env = {'PATH': os.environ.get('PATH', ''), 'HOME': str(home),
                       'TMPDIR': os.environ.get('TMPDIR', tempfile.gettempdir()),
                       'HERMES_HOME': str(home), 'PROBE_CAPTURE': 'on' if capture else 'off',
                       'HERMES_ENABLE_PROJECT_PLUGINS': '0', 'PYTHONDONTWRITEBYTECODE': '1'}
                run = subprocess.run([sys.executable, str(ROOT / 'tests/dispatch_probe.py')], env=env,
                                     cwd=home, text=True, capture_output=True, timeout=90)
                print(run.stdout, flush=True)
                if run.returncode:
                    print(run.stderr, flush=True)
                self.assertEqual(run.returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
