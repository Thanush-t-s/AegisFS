"""Cancellation regression for active telemetry connections."""
import asyncio

from backend.app.api import create_app


def test_cancelled_websocket_cleans_child_tasks(tmp_path):
    async def exercise():
        token = 'x' * 48
        app = create_app(database_path=tmp_path / 'events.sqlite', capability=token,
                         allowed_origins=('http://localhost:3000',))
        app.state.runtime.initialize()
        incoming, outgoing = asyncio.Queue(), asyncio.Queue()
        scope = {
            'type': 'websocket', 'asgi': {'version': '3.0', 'spec_version': '2.3'},
            'scheme': 'ws', 'path': '/ws/telemetry', 'raw_path': b'/ws/telemetry',
            'query_string': b'', 'root_path': '', 'subprotocols': [],
            'headers': [(b'host', b'127.0.0.1'), (b'origin', b'http://localhost:3000'),
                        (b'x-aegisfs-capability', token.encode())],
            'client': ('127.0.0.1', 12345), 'server': ('127.0.0.1', 8765),
        }
        await incoming.put({'type': 'websocket.connect'})
        handler = asyncio.create_task(app(scope, incoming.get, outgoing.put))
        assert (await asyncio.wait_for(outgoing.get(), 2))['type'] == 'websocket.accept'
        assert (await asyncio.wait_for(outgoing.get(), 2))['type'] == 'websocket.send'
        await asyncio.sleep(0)
        handler.cancel()
        await asyncio.gather(handler, return_exceptions=True)
        await asyncio.sleep(0)
        assert not app.state.runtime.clients
        assert not app.state.runtime.sockets
        children = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()
                    and ('telemetry.<locals>.sender' in task.get_coro().__qualname__
                         or 'telemetry.<locals>.receiver' in task.get_coro().__qualname__)]
        assert not children
        app.state.runtime.close()
    asyncio.run(exercise())
