#!/usr/bin/env python3
"""Read-only search and explicit, inactive plugin copy. Python stdlib only."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'plugin' / 'prompt-ledger'
spec = importlib.util.spec_from_file_location('prompt_ledger_core', SOURCE / 'ledger.py')
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    s = sub.add_parser('search', help='Read local ledger, never session history')
    s.add_argument('query', nargs='?', default='')
    s.add_argument('--db', type=Path, help='Explicit ledger path')
    for name in ('session', 'project', 'model', 'since'):
        s.add_argument('--' + name)
    s.add_argument('--limit', type=int, default=20)
    i = sub.add_parser('install', help='Copy plugin only; does NOT activate capture')
    i.add_argument('--hermes-home', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'install':
            target = args.hermes_home.expanduser().absolute() / 'plugins' / 'prompt-ledger'
            if target.exists() or target.is_symlink():
                raise ValueError('Target exists; inspect and remove it explicitly before reinstalling')
            for p in (target, *target.parents):
                if p.is_symlink():
                    raise ValueError('Symlinked installation path refused')
            target.mkdir(parents=True, mode=0o700)
            for name in ('__init__.py', 'ledger.py', 'plugin.yaml'):
                shutil.copyfile(SOURCE / name, target / name)
            print(json.dumps({'installed': str(target), 'capture_enabled': False, 'next': 'Read README opt-in configuration; restart Hermes only after consent'}))
        else:
            home = Path(os.environ.get('HERMES_HOME', '~/.hermes')).expanduser()
            db = args.db or home / 'plugin-data' / 'prompt-ledger' / 'ledger.sqlite3'
            print(json.dumps(core.search(db, args.query, session=args.session, model=args.model,
                                         project=args.project, since=args.since, limit=args.limit), ensure_ascii=False, indent=2))
    except (ValueError, OSError, core.sqlite3.Error) as exc:
        parser.exit(2, f'prompt-ledger: {type(exc).__name__}; check arguments and local storage\n')


if __name__ == '__main__':
    main()
