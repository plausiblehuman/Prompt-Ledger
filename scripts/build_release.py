#!/usr/bin/env python3
"""Build a clean deterministic skill ZIP; never recursively archive a workdir."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = (
    'LICENSE',
    'README.md',
    'SKILL.md',
    'plugin/prompt-ledger/__init__.py',
    'plugin/prompt-ledger/ledger.py',
    'plugin/prompt-ledger/plugin.yaml',
    'references/privacy.md',
    'references/verification.md',
    'scripts/build_release.py',
    'scripts/prompt_ledger.py',
    'tests/dispatch_probe.py',
    'tests/test_ledger.py',
)


def build():
    expected = set(ALLOWLIST)
    actual = set()
    for path in ROOT.rglob('*'):
        if path.is_symlink():
            raise ValueError('Symlink in source tree: ' + str(path.relative_to(ROOT)))
        if path.is_file():
            rel = path.relative_to(ROOT).as_posix()
            # Python caches never ship, and are the only tolerated generated files.
            if '__pycache__' in path.parts and path.suffix == '.pyc':
                continue
            actual.add(rel)
    if actual != expected:
        raise ValueError(f'Source allowlist mismatch; missing={sorted(expected-actual)}, unexpected={sorted(actual-expected)}')
    out = ROOT.parent / 'prompt-ledger.zip'
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for rel in sorted(ALLOWLIST):
            path = ROOT / rel
            if path.stat().st_nlink != 1:
                raise ValueError('Hardlinked source refused: ' + rel)
            payload = path.read_bytes()
            payload.decode('utf-8')  # No opaque/binary payloads in this release.
            item = zipfile.ZipInfo('prompt-ledger/' + rel, date_time=(2026, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            item.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(item, payload)
    with zipfile.ZipFile(out) as archive:
        assert set(archive.namelist()) == {'prompt-ledger/' + r for r in expected}
        assert archive.testzip() is None
        for rel in expected:
            assert archive.read('prompt-ledger/' + rel) == (ROOT / rel).read_bytes()
    print(json.dumps({'artifact': str(out), 'files': len(expected), 'bytes': out.stat().st_size,
                      'sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'verified': True}, indent=2))


if __name__ == '__main__':
    build()
