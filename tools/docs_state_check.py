#!/usr/bin/env python3
"""
Simple checker: compare canonical state names (docs/04_architecture/state_names.md)
with occurrences in docs/*.md and docs/**/*.mmd/.md to find unknown state-like tokens.

Usage:
  python tools/docs_state_check.py

Exit code: 0 = no unknown tokens found, 1 = unknown tokens reported
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / 'docs' / '04_architecture' / 'state_names.md'
CONSTANTS_FILE = ROOT / 'docs' / '04_architecture' / 'constants.md'

def load_canonical():
    text = STATE_FILE.read_text(encoding='utf-8')
    names = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('--') or line.startswith('Usage'):
            continue
        # accept list markers like '- NAME' or '+- NAME'
        if line.startswith('+- '):
            names.add(line[3:].strip())
        elif line.startswith('- '):
            names.add(line[2:].strip())
    # also load constants as allowed tokens (if file exists)
    if CONSTANTS_FILE.exists():
        ctext = CONSTANTS_FILE.read_text(encoding='utf-8')
        for line in ctext.splitlines():
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('用途'):
                continue
            if line.startswith('+- '):
                names.add(line[3:].split('#',1)[0].strip())
            elif line.startswith('- '):
                names.add(line[2:].split('#',1)[0].strip())
    return names

def gather_tokens():
    files = list((ROOT / 'docs').rglob('*.md')) + list((ROOT / 'docs').rglob('*.mmd'))
    token_re = re.compile(r'\b[A-Z][A-Z0-9_]{2,}\b')
    found = {}
    for p in files:
        try:
            txt = p.read_text(encoding='utf-8')
        except Exception:
            continue
        for m in token_re.findall(txt):
            found.setdefault(m, set()).add(str(p.relative_to(ROOT)))
    return found

def main():
    canonical = load_canonical()
    found = gather_tokens()
    # Filter tokens to likely state names by prefix/explicit names to reduce noise
    prefixes = ('CAP_', 'OUT_', 'DI_', 'VF_', 'INIT_',)
    explicit = set(('BOOT', 'READY', 'SHUTDOWN', 'STOP_ALL', 'STOP_ACK'))
    candidates = {t: locs for t, locs in found.items() if any(t.startswith(p) for p in prefixes) or t in explicit}
    unknown = {t:locs for t,locs in candidates.items() if t not in canonical}

    if not unknown:
        print('OK: no unknown state-like tokens found.')
        return 0

    print('Unknown state-like tokens found:')
    for t, locs in sorted(unknown.items()):
        print(f'- {t}:')
        for l in sorted(locs):
            print(f'    {l}')
    return 1

if __name__ == "__main__":
    rc = main()
    sys.exit(rc)
