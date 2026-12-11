'''Core TCP wait loop for portwait.'''
from __future__ import annotations

import socket
import time
from dataclasses import dataclass
from typing import Callable, Optional

Connector = Callable[[str, int, float], None]
Sleeper = Callable[[float], None]
Clock = Callable[[], float]


@dataclass(frozen=True)
class WaitResult:
    target: str
    connected: bool
    attempts: int
    elapsed_seconds: float
    last_error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            'target': self.target,
            'connected': self.connected,
            'attempts': self.attempts,
            'elapsed_seconds': round(self.elapsed_seconds, 3),
            'last_error': self.last_error,
        }


def parse_target(target: str) -> tuple[str, int]:
    if not target or any(char.isspace() for char in target):
        raise ValueError('target must not be empty or contain whitespace')
    if target.startswith('['):
        end = target.find(']')
        if end == -1 or not target[end + 1 :].startswith(':'):
            raise ValueError('target must be host:port or [ipv6]:port')
        host = target[1:end]
        port_text = target[end + 2 :]
    else:
        if ':' not in target:
            raise ValueError('target must be host:port')
        host, port_text = target.rsplit(':', 1)
    if not host:
        raise ValueError('host must not be empty')
    if not port_text.isdigit():
        raise ValueError('port must be an integer')
    port = int(port_text)
    if port < 1 or port > 65535:
        raise ValueError('port must be between 1 and 65535')
    return host, port


def _connect_once(host: str, port: int, timeout: float) -> None:
    with socket.create_connection((host, port), timeout=timeout):
        return None


def wait_for_port(
    target: str,
    *,
    timeout: float = 30.0,
    interval: float = 0.5,
    connect_timeout: float = 1.0,
    backoff: float = 1.5,
    max_interval: float = 5.0,
    sleep: Sleeper = time.sleep,
    clock: Clock = time.monotonic,
    connector: Connector = _connect_once,
) -> WaitResult:
    host, port = parse_target(target)
    if timeout < 0:
        raise ValueError('timeout must be zero or greater')
    if interval <= 0:
        raise ValueError('interval must be greater than zero')
    if connect_timeout <= 0:
        raise ValueError('connect timeout must be greater than zero')
    if backoff < 1.0:
        raise ValueError('backoff must be at least 1.0')
    if max_interval < interval:
        raise ValueError('max interval must be at least the initial interval')

    start = clock()
    attempts = 0
    delay = interval
    last_error: Optional[str] = None

    while True:
        attempts += 1
        try:
            connector(host, port, connect_timeout)
        except OSError as exc:
            last_error = str(exc) or exc.__class__.__name__
        else:
            return WaitResult(
                target=target,
                connected=True,
                attempts=attempts,
                elapsed_seconds=clock() - start,
            )

        elapsed = clock() - start
        remaining = timeout - elapsed
        if remaining <= 0:
            return WaitResult(
                target=target,
                connected=False,
                attempts=attempts,
                elapsed_seconds=elapsed,
                last_error=last_error,
            )

        sleep(min(delay, remaining))
        delay = min(delay * backoff, max_interval)
