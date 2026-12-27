"""Montagem de dados grandes, como o catálogo, sem travar as consultas em andamento."""

import asyncio
import gc
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

# Uma por vez: juntas, gastariam a cota de CPU de uma instância pequena de uma vez só, e o
# servidor congelaria a API inteira até a cota voltar.
_worker = ThreadPoolExecutor(1, "building")
_running = 0


async def build[**P, T](function: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    """Roda em outra thread, com o coletor de lixo pausado.

    Ele para todas as threads enquanto percorre os objetos, e aqui nascem centenas de milhares
    que não são lixo. Prontos, eles saem da conta dele; quando ninguém mais os usa, a memória
    volta do mesmo jeito.

    Só para o que se monta poucas vezes por dia: o lixo que existir no fim também sai da conta.
    """
    global _running
    _running += 1
    gc.disable()
    try:
        return await asyncio.get_running_loop().run_in_executor(
            _worker, partial(function, *args, **kwargs)
        )
    finally:
        _running -= 1
        if not _running:
            gc.freeze()
            gc.enable()
