"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from typing import Any

from campus_net.client import PortalClient
from campus_net.config import ensure_local_config, load_config
from campus_net.exceptions import CampusNetError, ExitCode
from campus_net.logging_utils import setup_logging


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="campus-net", description="Ubuntu wired campus network auto-auth CLI")
    parser.add_argument("--config", default=None, help="Path to YAML config file")
    parser.add_argument("--interface", default=None, help="Override network interface")
    parser.add_argument("--portal-base", default=None, help="Override portal base URL")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")

    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="Check current portal auth status")
    subparsers.add_parser("up", help="Login if offline")
    subparsers.add_parser("down", help="Logout current session")
    subparsers.add_parser("check", help="Check status and auto-login if offline")
    subparsers.add_parser("print-config", help="Print effective config with password redacted")
    return parser


def _make_client(args: argparse.Namespace) -> PortalClient:
    ensure_local_config()
    overrides: dict[str, Any] = {
        "interface": args.interface,
        "portal_base": args.portal_base,
    }
    config = load_config(args.config, overrides=overrides)
    logger = setup_logging(config.log_file, verbose=args.verbose)
    return PortalClient(config, logger)


def _print_status(result: dict[str, Any], exit_code: int = ExitCode.OK) -> int:
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code


def run_command(args: argparse.Namespace) -> int:
    client = _make_client(args)
    config = client.config

    if args.command == "print-config":
        payload = asdict(config)
        payload["password"] = "***REDACTED***"
        return _print_status(payload)

    if args.command == "status":
        result = client.status()
        payload = {
            "online": result.online,
            "ip": result.ip,
            "username": result.username or config.username,
            "message": result.message,
        }
        return _print_status(payload, ExitCode.OK if result.online else ExitCode.GENERAL_ERROR)

    if args.command == "up":
        result = client.login()
        return _print_status(
            {
                "result": "online",
                "online": result.online,
                "ip": result.ip,
                "username": result.username or config.username,
            }
        )

    if args.command == "down":
        result = client.logout()
        return _print_status(
            {
                "result": "offline",
                "online": result.online,
                "ip": result.ip,
                "username": config.username,
            }
        )

    if args.command == "check":
        status = client.status()
        if status.online:
            return _print_status(
                {
                    "result": "already-online",
                    "online": True,
                    "ip": status.ip,
                    "username": status.username or config.username,
                }
            )
        result = client.login()
        return _print_status(
            {
                "result": "reconnected",
                "online": result.online,
                "ip": result.ip,
                "username": result.username or config.username,
            }
        )

    raise CampusNetError(f"未知命令: {args.command}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        raise SystemExit(run_command(args))
    except CampusNetError as exc:
        print(json.dumps({"error": str(exc), "exit_code": exc.exit_code}, ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(exc.exit_code) from exc
    except KeyboardInterrupt:
        print(json.dumps({"error": "用户中断"}, ensure_ascii=False, indent=2), file=sys.stderr)
        raise SystemExit(ExitCode.GENERAL_ERROR)
