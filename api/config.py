"""Configuração lida do ambiente e validada na inicialização."""

import os
import re
from pathlib import Path

_ORIGIN = re.compile(r"https?://[a-z0-9.-]+(:\d{1,5})?")
_CACHE_SOURCES = frozenset({"arsha"})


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


def cache_sources() -> frozenset[str]:
    """Fontes cujos dados podem ir para o banco, separadas por vírgula em CACHE_SOURCES.

    Vazia por padrão. Hoje só a Arsha é aceita.
    """
    raw = os.environ.get("CACHE_SOURCES", "")
    sources = frozenset(source.strip() for source in raw.split(",") if source.strip())
    if unknown := sources - _CACHE_SOURCES:
        raise ValueError(
            f"CACHE_SOURCES: fonte desconhecida {sorted(unknown)}. "
            f"Use {', '.join(sorted(_CACHE_SOURCES))}, separadas por vírgula."
        )
    return sources


def database_url() -> str | None:
    return os.environ.get("DATABASE_URL") or None


def icons_folder() -> Path | None:
    """Imagens do jogo, na pasta da extração. Sem ela, os itens ficam sem essas imagens."""
    data = os.environ.get("GAME_DATA_DIR")
    folder = Path(data, "icons") if data else None
    return folder if folder and folder.is_dir() else None
