'''Command-line interface for portwait.'''
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .waiter import WaitResult, wait_for_port


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='portwait',
        description='Wait until a TCP port accepts connections.',
    )
    parser.add_argument('target', help='host:port or [ipv6]:port')
    parser.add_argument('--timeout', type=float, default=30.0, help='total seconds to wait (default: 30)')
    parser.add_argument('--interval', type=float, default=0.5, help='initial retry delay in seconds (default: 0.5)')
    parser.add_argument('--connect-timeout', type=float, default=1.0, help='per-attempt socket timeout (default: 1.0)')
    parser.add_argument('--backoff', type=float, default=1.5, help='retry delay multiplier (default: 1.5)')
    parser.add_argument('--max-interval', type=float, default=5.0, help='maximum retry delay (default: 5.0)')
    parser.add_argument('--log-file', type=Path, help='append one JSON result line to this file')
    parser.add_argument('--json', action='store_true', help='print the result as JSON')
    parser.add_argument('--quiet', action='store_true', help='suppress human-readable output')
    return parser


def _write_log(path: Path, result: WaitResult) -> None:
    with path.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(result.to_dict(), sort_keys=True) + '\n')


def _format_human(result: WaitResult) -> str:
    if result.connected:
        return f'connected: {result.target} after {result.attempts} attempts in {result.elapsed_seconds:.2f}s'
    suffix = f' (last error: {result.last_error})' if result.last_error else ''
    return f'timeout: {result.target} after {result.attempts} attempts in {result.elapsed_seconds:.2f}s{suffix}'


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = wait_for_port(
            args.target,
            timeout=args.timeout,
            interval=args.interval,
            connect_timeout=args.connect_timeout,
            backoff=args.backoff,
            max_interval=args.max_interval,
        )
    except ValueError as exc:
        print(f'portwait: {exc}', file=sys.stderr)
        return 2
    if args.log_file is not None:
        try:
            _write_log(args.log_file, result)
        except OSError as exc:
            print(f'portwait: could not write log file: {exc}', file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(result.to_dict(), sort_keys=True))
    elif not args.quiet:
        print(_format_human(result))
    return 0 if result.connected else 1


if __name__ == '__main__':
    raise SystemExit(main())
