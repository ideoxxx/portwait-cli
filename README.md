# portwait-cli

Small Python CLI for waiting until a TCP port accepts connections. It is useful in shell scripts that start a service and need a bounded wait before running checks. No third-party packages; standard library only.

## What it does
- Parses `host:port`, including bracketed IPv6 targets like `[::1]:5432`.
- Tries a connection, then sleeps with capped exponential backoff.
- Stops at `--timeout` seconds and exits nonzero if the port never opens.
- Prints a short human summary, or JSON with `--json`.
- Can append one JSON line per run to `--log-file`.

## Usage
```sh
python -m portwait.cli 127.0.0.1:5432 --timeout 30 --interval 0.5
```
Successful output:
```text
connected: 127.0.0.1:5432 after 2 attempts in 0.51s
```
For scripts:
```sh
python -m portwait.cli db.internal:5432 --timeout 15 --json
```

## Edge cases
- Timeout `0` still makes one immediate attempt.
- Backoff never grows beyond `--max-interval`; the final sleep is clipped to the remaining timeout.
- Invalid targets, ports, or negative timings return exit code `2`.
- Connection errors are retried; they are not printed unless the wait times out.
- Log files are appended to, not truncated. Parent directories must already exist.

## Limits
The tool only checks whether a TCP handshake succeeds. It does not speak application protocols, validate TLS, or prove that a service is ready for traffic. Use it as a startup gate, not a health check.

## Tests
```sh
python -m unittest discover -s tests -v
```
