"""Local-only launcher. Capability is read from inherited stdin, never arguments."""
import argparse
import sys
import tempfile
from threading import Thread
from pathlib import Path
from uuid import uuid4

import uvicorn

from backend.app.api import create_app
from backend.app.core.filesystem import TrustedFixtureRoot


def main():
    parser = argparse.ArgumentParser(description='AegisFS local backend')
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--origin', action='append', default=[])
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or not args.database.is_absolute():
        parser.error('absolute database path and valid port required')
    # Supervisor generates a fresh cryptographic secret and passes it through a
    # private inherited pipe. The capability is never printed or logged.
    capability = sys.stdin.readline(257).rstrip('\r\n')
    if len(capability) < 43 or len(capability) > 256 or not capability.isascii():
        raise SystemExit('Invalid private bootstrap capability')
    with tempfile.TemporaryDirectory(prefix='aegisfs-monitored-') as directory:
        identifier = uuid4()
        root = TrustedFixtureRoot(Path(directory), root_id=identifier)
        app = create_app(database_path=args.database, roots={identifier: root}, capability=capability,
                         allowed_origins=tuple(args.origin))
        config = uvicorn.Config(app, host='127.0.0.1', port=args.port, access_log=False, proxy_headers=False,
                                ws_max_size=4096, timeout_graceful_shutdown=5, log_level='warning')
        server = uvicorn.Server(config)
        def control():
            while True:
                command = sys.stdin.readline(65)
                if not command or command.rstrip('\r\n') == 'shutdown':
                    server.should_exit = True
                    return
        Thread(target=control, name='aegisfs-supervisor-control', daemon=True).start()
        server.run()


if __name__ == '__main__':
    main()
