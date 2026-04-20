"""Portal response parsers."""

from __future__ import annotations

import json
import re
from typing import Any

from campus_net.exceptions import PortalRequestError


JSONP_PATTERN = re.compile(r"^[^(]+\((.*)\)\s*;?\s*$", re.DOTALL)


def parse_jsonp(payload: str) -> dict[str, Any]:
    match = JSONP_PATTERN.match(payload.strip())
    if not match:
        raise PortalRequestError(f"无法解析 JSONP 响应: {payload[:200]}")

    body = match.group(1)
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise PortalRequestError(f"JSONP 中的 JSON 无法解析: {payload[:200]}") from exc


def extract_message(data: dict[str, Any]) -> str:
    for key in ("error_msg", "error", "message", "msg", "res"):
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def is_online_response(data: dict[str, Any]) -> bool:
    online_keys = ("error", "error_msg", "online_ip", "user_name", "sum_bytes")
    if any(data.get(key) for key in online_keys if key in data):
        error_text = str(data.get("error", "")).lower()
        error_msg = str(data.get("error_msg", "")).lower()
        if "not_online" in error_text or "not_online" in error_msg:
            return False
        return bool(data.get("online_ip") or data.get("user_name") or data.get("sum_bytes") is not None)
    return False
