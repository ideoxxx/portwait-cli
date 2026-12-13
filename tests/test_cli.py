import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from portwait.cli import build_parser, main
from portwait.waiter import WaitResult


class ParserTests(unittest.TestCase):
    def test_defaults(self):
        args = build_parser().parse_args(['127.0.0.1:5432'])
        self.assertEqual(args.target, '127.0.0.1:5432')
        self.assertEqual(args.timeout, 30.0)
        self.assertEqual(args.interval, 0.5)
        self.assertEqual(args.connect_timeout, 1.0)
        self.assertEqual(args.backoff, 1.5)
        self.assertEqual(args.max_interval, 5.0)
        self.assertFalse(args.json)
        self.assertFalse(args.quiet)
        self.assertIsNone(args.log_file)

    def test_log_file_path(self):
        args = build_parser().parse_args(['127.0.0.1:5432', '--log-file', 'logs/wait.jsonl'])
        self.assertEqual(args.log_file, Path('logs/wait.jsonl'))


class MainTests(unittest.TestCase):
    def _result(self, connected: bool = True) -> WaitResult:
        return WaitResult(
            target='127.0.0.1:5432',
            connected=connected,
            attempts=2,
            elapsed_seconds=0.5,
            last_error=None if connected else 'refused',
        )

    def test_success_prints_summary(self):
        output = io.StringIO()
        with mock.patch('portwait.cli.wait_for_port', return_value=self._result()):
            with contextlib.redirect_stdout(output):
                code = main(['127.0.0.1:5432'])
        self.assertEqual(code, 0)
        self.assertIn('connected: 127.0.0.1:5432', output.getvalue())

    def test_timeout_returns_one(self):
        output = io.StringIO()
        with mock.patch('portwait.cli.wait_for_port', return_value=self._result(False)):
            with contextlib.redirect_stdout(output):
                code = main(['127.0.0.1:5432'])
        self.assertEqual(code, 1)
        self.assertIn('timeout: 127.0.0.1:5432', output.getvalue())
        self.assertIn('refused', output.getvalue())

    def test_json_output(self):
        output = io.StringIO()
        with mock.patch('portwait.cli.wait_for_port', return_value=self._result()):
            with contextlib.redirect_stdout(output):
                code = main(['127.0.0.1:5432', '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertTrue(payload['connected'])
        self.assertEqual(payload['attempts'], 2)

    def test_invalid_target_returns_two(self):
        error = io.StringIO()
        with mock.patch('portwait.cli.wait_for_port', side_effect=ValueError('target must be host:port')):
            with contextlib.redirect_stderr(error):
                code = main(['bad-target'])
        self.assertEqual(code, 2)
        self.assertIn('portwait: target must be host:port', error.getvalue())

    def test_log_file_appends_json_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / 'wait.jsonl'
            with mock.patch('portwait.cli.wait_for_port', return_value=self._result()):
                with contextlib.redirect_stdout(io.StringIO()):
                    code = main(['127.0.0.1:5432', '--quiet', '--log-file', str(log_path)])
            self.assertEqual(code, 0)
            payload = json.loads(log_path.read_text(encoding='utf-8'))
            self.assertTrue(payload['connected'])
            self.assertEqual(payload['target'], '127.0.0.1:5432')


if __name__ == '__main__':
    unittest.main()
