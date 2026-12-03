"""Verify a local release file against a trusted SHA-256 digest."""

import argparse
import hashlib
import hmac
from pathlib import Path
import re
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('expected_sha256')
    args = parser.parse_args()
    expected = args.expected_sha256.lower()
    if not re.fullmatch(r'[0-9a-f]{64}', expected):
        parser.error('expected_sha256 must contain exactly 64 hexadecimal characters')
    digest = hashlib.sha256()
    try:
        with args.file.open('rb') as source:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                digest.update(block)
    except OSError as exc:
        print(f'Unable to read release file: {exc}', file=sys.stderr)
        return 2
    actual = digest.hexdigest()
    if not hmac.compare_digest(actual, expected):
        print(f'SHA-256 mismatch: {actual}', file=sys.stderr)
        return 1
    print(f'SHA-256 verified: {actual}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
