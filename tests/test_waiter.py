import unittest

from portwait.waiter import parse_target, wait_for_port


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class RecordingSleep:
    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.calls = []

    def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)
        self.clock.advance(seconds)


class SequenceConnector:
    def __init__(self, outcomes) -> None:
        self.outcomes = list(outcomes)
        self.calls = []

    def __call__(self, host: str, port: int, timeout: float) -> None:
        self.calls.append((host, port, timeout))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome


class AlwaysFailConnector:
    def __init__(self) -> None:
        self.calls = []

    def __call__(self, host: str, port: int, timeout: float) -> None:
        self.calls.append((host, port, timeout))
        raise OSError('refused')


class ParseTargetTests(unittest.TestCase):
    def test_host_port(self):
        self.assertEqual(parse_target('127.0.0.1:5432'), ('127.0.0.1', 5432))

    def test_bracketed_ipv6(self):
        self.assertEqual(parse_target('[::1]:5432'), ('::1', 5432))

    def test_rejects_missing_port(self):
        with self.assertRaises(ValueError):
            parse_target('localhost')

    def test_rejects_bad_port(self):
        with self.assertRaises(ValueError):
            parse_target('localhost:70000')

    def test_rejects_whitespace(self):
        with self.assertRaises(ValueError):
            parse_target('local host:80')


class WaitForPortTests(unittest.TestCase):
    def test_immediate_success(self):
        clock = FakeClock()
        sleep = RecordingSleep(clock)
        connector = SequenceConnector([None])
        result = wait_for_port(
            '127.0.0.1:5432',
            timeout=5,
            interval=1,
            sleep=sleep,
            clock=clock,
            connector=connector,
        )
        self.assertTrue(result.connected)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.elapsed_seconds, 0)
        self.assertEqual(sleep.calls, [])

    def test_retries_then_succeeds(self):
        clock = FakeClock()
        sleep = RecordingSleep(clock)
        connector = SequenceConnector([OSError('refused'), None])
        result = wait_for_port(
            '127.0.0.1:5432',
            timeout=5,
            interval=1,
            sleep=sleep,
            clock=clock,
            connector=connector,
        )
        self.assertTrue(result.connected)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(result.elapsed_seconds, 1)
        self.assertEqual(sleep.calls, [1])

    def test_timeout_returns_last_error(self):
        clock = FakeClock()
        sleep = RecordingSleep(clock)
        connector = AlwaysFailConnector()
        result = wait_for_port(
            '127.0.0.1:5432',
            timeout=3,
            interval=1,
            backoff=2,
            max_interval=10,
            sleep=sleep,
            clock=clock,
            connector=connector,
        )
        self.assertFalse(result.connected)
        self.assertEqual(result.attempts, 3)
        self.assertEqual(result.elapsed_seconds, 3)
        self.assertEqual(result.last_error, 'refused')
        self.assertEqual(sleep.calls, [1, 2])

    def test_backoff_is_capped(self):
        clock = FakeClock()
        sleep = RecordingSleep(clock)
        connector = SequenceConnector([OSError('refused'), OSError('refused'), OSError('refused'), None])
        result = wait_for_port(
            '127.0.0.1:5432',
            timeout=100,
            interval=1,
            backoff=3,
            max_interval=4,
            sleep=sleep,
            clock=clock,
            connector=connector,
        )
        self.assertTrue(result.connected)
        self.assertEqual(result.attempts, 4)
        self.assertEqual(sleep.calls, [1, 3, 4])

    def test_timeout_zero_makes_one_attempt(self):
        clock = FakeClock()
        sleep = RecordingSleep(clock)
        connector = AlwaysFailConnector()
        result = wait_for_port(
            '127.0.0.1:5432',
            timeout=0,
            interval=1,
            sleep=sleep,
            clock=clock,
            connector=connector,
        )
        self.assertFalse(result.connected)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(sleep.calls, [])

    def test_rejects_bad_settings(self):
        with self.assertRaises(ValueError):
            wait_for_port('127.0.0.1:5432', timeout=-1)
        with self.assertRaises(ValueError):
            wait_for_port('127.0.0.1:5432', interval=0)
        with self.assertRaises(ValueError):
            wait_for_port('127.0.0.1:5432', interval=2, max_interval=1)


if __name__ == '__main__':
    unittest.main()
