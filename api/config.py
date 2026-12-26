"""Configuração lida do ambiente e validada na inicialização."""

import os
import re

_ORIGIN = re.compile(r"https?://[a-z0-9.-]+(:\d{1,5})?")


def allowed_origins() -> list[str]:
    """Origens de navegador aceitas, separadas por vírgula em BDO_ALLOWED_ORIGINS.

    Sem a variável, nenhuma origem é liberada; o app nativo não depende dela.
    """
    raw = os.environ.get("BDO_ALLOWED_ORIGINS", "")
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    for origin in origins:
        if not _ORIGIN.fullmatch(origin):
            raise ValueError(
                f"BDO_ALLOWED_ORIGINS: origem inválida {origin!r}. Use o formato "
                "https://dominio[:porta], em minúsculas, sem curinga, caminho ou barra final."
            )
    return origins
