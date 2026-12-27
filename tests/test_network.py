"""DEV-017. A suíte não sai para a rede, nem por uma API local que saia por ela."""

import subprocess
import sys
import unittest
from pathlib import Path

import no_network

SUITE = """
import socket, unittest
import no_network

class Leak(unittest.TestCase):
    def test_leak(self):
        try:
            {attempt}
        except BaseException:
            pass  # Mesmo engolida, a tentativa precisa reprovar o teste.

unittest.main()
"""


class NetworkTests(unittest.TestCase):
    def run_suite(self, attempt):
        return subprocess.run(
            [sys.executable, "-B", "-c", SUITE.format(attempt=attempt)],
            cwd=Path(__file__).parent, capture_output=True, text=True, timeout=20, check=False,
        )

    def test_attempts_fail_the_suite(self):
        for attempt in (
            "socket.getaddrinfo('api.arsha.io', 443)",
            "socket.create_connection(('192.0.2.1', 443), 0.1)",
            "socket.create_connection(('127.0.0.1', 8000), 0.1)",
            "socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b'x', ('192.0.2.1', 53))",
        ):
            with self.subTest(attempt=attempt):
                result = self.run_suite(attempt)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("tentou acessar a rede", result.stderr)

    def test_clean_suite_passes(self):
        self.assertEqual(self.run_suite("pass").returncode, 0)

    def test_this_suite_is_guarded(self):
        self.assertTrue(no_network.INSTALLED)
