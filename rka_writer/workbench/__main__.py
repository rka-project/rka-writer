"""Start the local Writer Research Workbench. Ctrl-C stops it."""

import argparse
import os
from pathlib import Path

from .core import Core
from .server import Server
from .store import Library


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--library",
        required=True,
        type=Path,
        help="Private directory for local papers outside Git",
    )
    parser.add_argument(
        "--core", default="http://127.0.0.1:9712", help="Loopback Core base URL"
    )
    parser.add_argument(
        "--port", default=8766, type=int, help="Workbench port (0 chooses a free port)"
    )
    args = parser.parse_args()
    os.umask(0o077)
    try:
        library = Library(args.library.expanduser(), Core(args.core))
        with Server(library, args.port) as server:
            print(f"Writer Research Workbench  {server.origin}/", flush=True)
            print(f"Private library  {library.root}", flush=True)
            print(f"Read-only Core  {library.core.origin}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
