'''Target parsing for portwait.'''
from __future__ import annotations

import socket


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
