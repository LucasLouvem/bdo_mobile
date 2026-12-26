"""Fica entre a API e o banco de teste e imita um banco que dorme. Roda em processo próprio.

Uso: slow_database.py HOST PORTA. Escreve a porta em que atende e lê um modo por linha:
pass, delay SEGUNDOS, hang (aceita e não responde), refuse, e freeze (as conexões abertas até aqui
não respondem mais, e as novas funcionam).
"""

import asyncio
import os
import sys


async def main(host, port):
    mode, frozen, open_now = ["pass"], set(), set()

    async def relay(reader, writer, client):
        try:
            while data := await reader.read(65536):
                if client not in frozen:
                    writer.write(data)
                    await writer.drain()
        except OSError:
            pass
        finally:
            if client not in frozen:
                writer.close()

    async def serve(reader, writer):
        if mode[0] == "refuse":
            return writer.close()
        if mode[0] == "hang":
            return await asyncio.sleep(60)
        if mode[0] == "delay":
            await asyncio.sleep(float(mode[1]))
        up_reader, up_writer = await asyncio.open_connection(host, port)
        open_now.add(writer)
        await asyncio.gather(relay(reader, up_writer, writer), relay(up_reader, writer, writer))

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    print(server.sockets[0].getsockname()[1], flush=True)
    while line := (await asyncio.to_thread(sys.stdin.readline)).split():
        if line[0] == "freeze":
            frozen.update(open_now)
            line = ["pass"]
        mode[:] = line
        print("ok", flush=True)
    # As conexões presas não terminam sozinhas.
    os._exit(0)


asyncio.run(main(sys.argv[1], int(sys.argv[2])))
