"""Nome e ícone de um item, comuns à busca e às categorias."""

import unicodedata

from pydantic import BaseModel

# O mercado só publica ícones de itens negociáveis.
_MARKET_ICON_URL = "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item"


class SearchItem(BaseModel):
    id: int
    name: str
    nameEn: str
    iconUrl: str | None
    # Registros do jogo com estes mesmos nomes, contando este.
    versions: int = 1


def normalize(text: str) -> str:
    """Ignora acentos, caixa, espaços extras e o apóstrofo curvo dos celulares."""
    decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.casefold().split())


def market_icon_url(item_id: int) -> str:
    return f"{_MARKET_ICON_URL}/{item_id}.png"
