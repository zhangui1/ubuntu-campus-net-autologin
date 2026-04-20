"""Network interface inspection."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from campus_net.exceptions import NetworkInfoError


def _run_ip_json(args: list[str]) -> list[dict]:
    cmd = ["ip", "-j", *args]
    try:
        completed = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise NetworkInfoError("系统缺少 `ip` 命令，请安装 iproute2。") from exc
    except subprocess.CalledProcessError as exc:
        raise NetworkInfoError(f"`{' '.join(cmd)}` 执行失败: {exc.stderr.strip()}") from exc

    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise NetworkInfoError("解析 `ip` 命令输出失败。") from exc


def get_interface_ipv4(interface: str) -> str:
    links = _run_ip_json(["link", "show", "dev", interface])
    if not links:
        raise NetworkInfoError(f"网卡不存在: {interface}")

    operstate = links[0].get("operstate", "").upper()
    if operstate not in {"UP", "UNKNOWN"}:
        raise NetworkInfoError(f"网卡 {interface} 未连接或未启用，当前状态: {operstate or 'UNKNOWN'}")

    addrs = _run_ip_json(["addr", "show", "dev", interface])
    if not addrs:
        raise NetworkInfoError(f"无法读取网卡地址信息: {interface}")

    for addr_info in addrs[0].get("addr_info", []):
        if addr_info.get("family") == "inet" and addr_info.get("local"):
            return str(addr_info["local"])

    raise NetworkInfoError(f"网卡 {interface} 当前没有 IPv4 地址。")


def get_interface_mac(interface: str) -> str:
    address_path = Path("/sys/class/net") / interface / "address"
    try:
        return address_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise NetworkInfoError(f"读取网卡 MAC 地址失败: {interface}: {exc}") from exc
