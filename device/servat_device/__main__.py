"""CLI entrypoint for `python3 -m servat_device`."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .config import ServatConfig
from .server import ServatHub


def main() -> None:
    parser = argparse.ArgumentParser(description="Servat Smart Fridge Hub Daemon")
    parser.add_argument("--host", default=None, help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="HTTP port (default: 8088)")
    parser.add_argument("--data-dir", type=Path, default=None, help="SQLite & snapshot directory")
    parser.add_argument("--demo", action="store_true", help="Run with synthetic DemoCamera")
    parser.add_argument("--no-mdns", action="store_true", help="Disable mDNS advertisement")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    cfg = ServatConfig.from_env()
    if args.host is not None:
        cfg.host = args.host
    if args.port is not None:
        cfg.port = args.port
    if args.data_dir is not None:
        cfg.data_dir = args.data_dir
    if args.demo:
        cfg.demo_mode = True
    if args.no_mdns:
        cfg.enable_mdns = False

    hub = ServatHub(cfg)
    hub.start()


if __name__ == "__main__":
    main()
