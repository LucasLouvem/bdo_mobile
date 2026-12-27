"""Bloqueia a rede nos testes. Só o banco de TEST_DATABASE_URL, se for local, é liberado.

O bloqueio inclui 127.0.0.1: uma API local consultaria as fontes reais no lugar do teste.
"""

import os
import sys
import unittest
from urllib.parse import urlsplit

LOCAL = {"127.0.0.1", "::1", "localhost"}
attempts: list[str] = []


class NetworkBlocked(BaseException):
    """Fora de Exception, para o código testado não a tratar como falha da fonte."""


def _is_test_database(target: tuple) -> bool:
    url = urlsplit(os.environ.get("TEST_DATABASE_URL", ""))
    # localhost pode virar 127.0.0.1 ou ::1 ao conectar.
    return url.hostname in LOCAL and target[0] in LOCAL and target[1] == (url.port or 5432)


def _guard(event: str, args: tuple) -> None:
    if event in ("socket.connect", "socket.sendto"):
        address = args[1]
        # Soquete Unix, usado dentro do próprio processo.
        if not isinstance(address, tuple):
            return
        target = address[:2]
    elif event == "socket.getaddrinfo":
        target = args[:2]
        if target[0] is None:
            return
    else:
        return
    if not _is_test_database(target):
        attempts.append(f"{event} {target}")
        raise NetworkBlocked(attempts[-1])


def _run(self: unittest.TestCase, result: unittest.TestResult | None = None):
    before = len(attempts)
    outcome = _original_run(self, result)
    if result is not None and len(attempts) > before:
        message = f"O teste tentou acessar a rede: {attempts[before:]}"
        result.addFailure(self, (AssertionError, AssertionError(message), None))
    return outcome


_original_run = unittest.TestCase.run
unittest.TestCase.run = _run
sys.addaudithook(_guard)
INSTALLED = True
