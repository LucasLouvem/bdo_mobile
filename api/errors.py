"""Erros da API: um tipo por classe, com os textos mostrados no app."""

from typing import ClassVar

from pydantic import BaseModel

MAX_ITEM_ID = 2_147_483_647
MAX_QUERY_LENGTH = 100


class ErrorResponse(BaseModel):
    # Código estável: clientes decidem por ele. Os textos podem mudar.
    type: str
    message: str
    action: str
    statusCode: int


class ApiError(Exception):
    """Base. A causa real fica em `__cause__` e só vai para o log."""

    type: ClassVar[str]
    message: ClassVar[str]
    action: ClassVar[str]
    status_code: int
    headers: dict[str, str] | None = None

    def __str__(self) -> str:
        return self.type

    def to_response(self) -> ErrorResponse:
        return ErrorResponse(
            type=self.type,
            message=self.message,
            action=self.action,
            statusCode=self.status_code,
        )


class UpstreamTimeout(ApiError):
    type = "UPSTREAM_TIMEOUT"
    message = "A fonte demorou demais para responder."
    action = "Tente de novo em instantes."
    status_code = 504


class UpstreamUnavailable(ApiError):
    type = "UPSTREAM_UNAVAILABLE"
    message = "A fonte dos dados está indisponível no momento."
    action = "Tente de novo em instantes."
    status_code = 502


class UpstreamNotFound(UpstreamUnavailable):
    """A fonte respondeu 404. Só interessa a quem distingue ausência de falha."""


class UpstreamInvalidResponse(ApiError):
    type = "UPSTREAM_INVALID_RESPONSE"
    message = "A fonte enviou uma resposta inválida."
    action = "Tente de novo em instantes."
    status_code = 502


class UpstreamRateLimited(ApiError):
    type = "UPSTREAM_RATE_LIMITED"
    message = "A fonte recebeu consultas demais."
    action = "Aguarde um minuto e tente de novo."
    status_code = 503


class GameDataUnavailable(ApiError):
    """O banco não respondeu ou ainda não tem a importação."""

    type = "GAME_DATA_UNAVAILABLE"
    message = "Os dados do jogo não estão disponíveis no momento."
    action = "Consulte os preços ou volte mais tarde."
    status_code = 503


class ItemNotFound(ApiError):
    type = "ITEM_NOT_FOUND"
    message = "Este item não foi encontrado."
    action = "Volte e escolha outro item."
    status_code = 404


class ItemNotTraded(ItemNotFound):
    """No mercado, a fonte não distingue item inexistente de não negociável."""

    message = "Este item não é negociado no Mercado Central."
    action = "Veja os outros dados na ficha do item."


class IconNotFound(ItemNotFound):
    message = "Este item não tem imagem."
    action = "Veja os outros dados na ficha do item."


class InvalidItemId(ApiError):
    type = "INVALID_ITEM_ID"
    message = f"O ID deve ser um inteiro entre 1 e {MAX_ITEM_ID}."
    action = "Corrija o ID e consulte de novo."
    status_code = 422


class InvalidQuery(ApiError):
    type = "INVALID_QUERY"
    message = f"O nome deve ter de 1 a {MAX_QUERY_LENGTH} caracteres."
    action = "Corrija o nome e busque de novo."
    status_code = 422


class InvalidCategory(ApiError):
    type = "INVALID_CATEGORY"
    message = "Esta categoria não existe."
    action = "Escolha outra categoria."
    status_code = 422


class InvalidOffset(ApiError):
    type = "INVALID_OFFSET"
    message = "Esta posição da lista é inválida."
    action = "Volte ao início da lista."
    status_code = 422


class InvalidSource(ApiError):
    type = "INVALID_SOURCE"
    message = "Este item não tem essa forma de obtenção."
    action = "Volte à ficha e escolha outra."
    status_code = 422


class RouteNotFound(ApiError):
    type = "ROUTE_NOT_FOUND"
    message = "Este endereço não existe na API."
    action = "Confira o endereço e a versão do app."
    status_code = 404


class MethodNotAllowed(ApiError):
    type = "METHOD_NOT_ALLOWED"
    message = "A API só aceita consultas."
    action = "Use o método GET."
    status_code = 405


class InvalidRequest(ApiError):
    type = "INVALID_REQUEST"
    message = "A API recusou esta consulta."
    action = "Confira os dados enviados."
    status_code = 400


class InternalError(ApiError):
    type = "INTERNAL_ERROR"
    message = "Algo deu errado na API."
    action = "Tente de novo em instantes."
    status_code = 500


INVALID_PARAMETERS: dict[str, type[ApiError]] = {
    "id": InvalidItemId,
    "q": InvalidQuery,
    "category": InvalidCategory,
    "sub": InvalidCategory,
    "offset": InvalidOffset,
    "method": InvalidSource,
}
HTTP_ERRORS: dict[int, type[ApiError]] = {404: RouteNotFound, 405: MethodNotAllowed}
