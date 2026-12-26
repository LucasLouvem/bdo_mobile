"""Reject private files even when force-added to Git."""
import sys
from pathlib import PurePosixPath


def forbidden(path):
    name = path.name.lower()
    return (
        (name == ".env" or name.startswith(".env.") and name != ".env.example")
        or name.endswith((".pem", ".key", ".p12", ".pfx", ".jks", ".keystore"))
        or name in {"id_rsa", "id_ed25519", ".npmrc", ".pypirc"}
        or "mega-brain" in path.parts
    )


if __name__ == "__main__":
    if any(forbidden(PurePosixPath(p)) for p in sys.argv[1:]):
        sys.exit("Arquivo privado bloqueado. Use apenas exemplos sem credenciais.")
