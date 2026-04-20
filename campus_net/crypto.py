"""SRun-compatible crypto helpers."""

from __future__ import annotations

import hashlib
import hmac
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


CUSTOM_B64_ALPHABET = "LVoJPiCN2R8G90yg+hmFHuacZ1OWMnrsSTXkYpUq/3dlbfKwv6xztjI7DeBE45QA"
STANDARD_B64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def hmac_md5_hex(password: str, token: str) -> str:
    return hmac.new(token.encode("utf-8"), password.encode("utf-8"), hashlib.md5).hexdigest()


def sha1_hex(payload: str) -> str:
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _js_char_code(text: str, index: int) -> int:
    if index < 0 or index >= len(text):
        return 0
    return ord(text[index])


def _srun_s(text: str, include_length: bool) -> list[int]:
    values: list[int] = []
    for index in range(0, len(text), 4):
        value = (
            _js_char_code(text, index)
            | (_js_char_code(text, index + 1) << 8)
            | (_js_char_code(text, index + 2) << 16)
            | (_js_char_code(text, index + 3) << 24)
        )
        values.append(_i32(value))
    if include_length:
        values.append(len(text))
    return values


def _srun_l(values: list[int], include_length: bool) -> str:
    result_parts: list[str] = []
    length = (len(values) - 1) << 2
    if include_length:
        message_length = values[-1]
        if message_length < length - 3 or message_length > length:
            return ""
        length = message_length

    for value in values:
        result_parts.append(
            chr(value & 0xFF)
            + chr((value >> 8) & 0xFF)
            + chr((value >> 16) & 0xFF)
            + chr((value >> 24) & 0xFF)
        )

    result = "".join(result_parts)
    return result[:length] if include_length else result


def _u32(value: int) -> int:
    return value & 0xFFFFFFFF


def _i32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value if value < 0x80000000 else value - 0x100000000


def _lshr(value: int, bits: int) -> int:
    return (value & 0xFFFFFFFF) >> bits


def xencode(data: str, key: str) -> str:
    if data == "":
        return ""

    v = _srun_s(data, True)
    k = _srun_s(key, False)
    while len(k) < 4:
        k.append(0)

    n = len(v) - 1
    z = v[n]
    y = v[0]
    c = _i32(0x86014019 | 0x183639A0)
    mask_d = _i32(0x8CE0D9BF | 0x731F2640)
    mask_p = _i32(0xEFB8D130 | 0x10472ECF)
    mask_n = _i32(0xBB390742 | 0x44C6F8BD)
    q = int(6 + 52 / (n + 1))
    d = 0

    while q > 0:
        q -= 1
        d = _i32(_u32(d + c) & _u32(mask_d))
        e = (d >> 2) & 3
        for p in range(n):
            y = v[p + 1]
            m = _i32(_lshr(z, 5) ^ _i32(_u32(y) << 2))
            m = _i32(m + (_lshr(y, 3) ^ _i32(_u32(z) << 4) ^ _i32(_u32(d) ^ _u32(y))))
            m = _i32(m + _i32(_u32(k[(p & 3) ^ e]) ^ _u32(z)))
            z = v[p] = _i32(_u32(v[p] + m) & _u32(mask_p))
        y = v[0]
        m = _i32(_lshr(z, 5) ^ _i32(_u32(y) << 2))
        m = _i32(m + (_lshr(y, 3) ^ _i32(_u32(z) << 4) ^ _i32(_u32(d) ^ _u32(y))))
        m = _i32(m + _i32(_u32(k[(p & 3) ^ e]) ^ _u32(z)))
        z = v[n] = _i32(_u32(v[n] + m) & _u32(mask_n))

    return _srun_l(v, False)


def custom_b64encode(data: bytes | str) -> str:
    if not data:
        return ""

    raw = data.encode("latin1") if isinstance(data, str) else data

    encoded_chars: list[str] = []
    for index in range(0, len(raw), 3):
        chunk = raw[index : index + 3]
        padding = 3 - len(chunk)
        value = int.from_bytes(chunk, "big") << (padding * 8)

        for shift in (18, 12, 6, 0):
            encoded_chars.append(STANDARD_B64_ALPHABET[(value >> shift) & 0x3F])

        if padding:
            encoded_chars[-padding:] = "=" * padding

    translation = str.maketrans(STANDARD_B64_ALPHABET, CUSTOM_B64_ALPHABET)
    return "".join(encoded_chars).translate(translation)


def build_info(username: str, password: str, ip: str, ac_id: str, token: str) -> str:
    payload: dict[str, Any] = {
        "username": username,
        "password": password,
        "ip": ip,
        "acid": ac_id,
        "enc_ver": "srun_bx1",
    }
    raw_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    encrypted = xencode(raw_json, token)
    return "{SRBX1}" + custom_b64encode(encrypted)


def build_chksum(token: str, username: str, hmd5: str, ac_id: str, ip: str, n: str, type_: str, info: str) -> str:
    payload = (
        f"{token}{username}"
        f"{token}{hmd5}"
        f"{token}{ac_id}"
        f"{token}{ip}"
        f"{token}{n}"
        f"{token}{type_}"
        f"{token}{info}"
    )
    return sha1_hex(payload)


def build_logout_sign(timestamp: str, username: str, ip: str, unbind: str = "1") -> str:
    return sha1_hex(f"{timestamp}{username}{ip}{unbind}{timestamp}")


def build_login_artifacts_js(
    username: str,
    password: str,
    ip: str,
    ac_id: str,
    token: str,
    n: str,
    type_: str,
) -> dict[str, str]:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("系统未找到 node，无法运行 SRun 前端兼容加密辅助脚本。")

    helper_path = Path(__file__).with_name("srun_js_helper.js")
    payload = {
        "username": username,
        "password": password,
        "ip": ip,
        "ac_id": ac_id,
        "token": token,
        "n": n,
        "type": type_,
    }
    result = subprocess.run(
        [node, str(helper_path)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(result.stdout)
