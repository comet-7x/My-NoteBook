import asyncio

HOST = "127.0.0.1"
PORT = 8765


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    try:
        while True:
            data = await reader.read(1024)
            if not data:
                break

            message = data.decode().strip()
            print(f"[server] 收到：{message}")

            if message == "slow":
                # 模拟一个耗时较长的请求
                await asyncio.sleep(5)
                writer.write(b"slow done\n")
            elif message == "fail":
                await asyncio.sleep(0.2)
                writer.write(b"server error\n")
            else:
                writer.write(b"ok\n")

            await writer.drain()
    except asyncio.CancelledError:
        print("[server] 连接处理任务被取消")
        raise
    except Exception as exc:
        print(f"[server] 连接处理异常：{exc!r}")
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


async def main():
    server = await asyncio.start_server(handle_client, HOST, PORT)
    print(f"[server] 已启动：{HOST}:{PORT}")

    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
