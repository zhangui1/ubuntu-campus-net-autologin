"""SRun portal client implementation."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter

from campus_net.config import Config
from campus_net.crypto import build_chksum, build_info, build_login_artifacts_js, build_logout_sign, hmac_md5_hex
from campus_net.exceptions import ChallengeError, LoginError, LogoutError, PortalRequestError
from campus_net.netinfo import get_interface_ipv4
from campus_net.parsers import extract_message, is_online_response, parse_jsonp


@dataclass(slots=True)
class StatusResult:
    online: bool
    ip: str
    username: str = ""
    raw: dict[str, Any] | None = None
    message: str = ""


class SourceAddressAdapter(HTTPAdapter):
    def __init__(self, source_ip: str, *args: Any, **kwargs: Any) -> None:
        self.source_ip = source_ip
        super().__init__(*args, **kwargs)

    def init_poolmanager(self, connections: int, maxsize: int, block: bool = False, **pool_kwargs: Any) -> None:
        pool_kwargs["source_address"] = (self.source_ip, 0)
        super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)


class PortalClient:
    def __init__(self, config: Config, logger: logging.Logger) -> None:
        self.config = config
        self.logger = logger
        self.session = requests.Session()
        self.session.trust_env = False
        self.failure_count = 0

    def _bind_source_ip(self, ip: str) -> None:
        adapter = SourceAddressAdapter(ip)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def _callback(self) -> str:
        return f"jQuery1124_{int(time.time() * 1000)}"

    def _request(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        url = urljoin(self.config.portal_base.rstrip("/") + "/", path.lstrip("/"))
        request_params = {"callback": self._callback(), "_": int(time.time() * 1000), **params}
        timeout = self.config.timeout
        last_exc: Exception | None = None
        request_ip = str(params.get("ip") or "")
        if request_ip:
            self._bind_source_ip(request_ip)

        for attempt in range(1, self.config.retries + 2):
            try:
                self.logger.info(
                    "portal request interface=%s ip=%s endpoint=%s attempt=%s",
                    self.config.interface,
                    params.get("ip", ""),
                    path,
                    attempt,
                )
                response = self.session.get(url, params=request_params, timeout=timeout)
                response.raise_for_status()
                return parse_jsonp(response.text)
            except requests.RequestException as exc:
                last_exc = exc
                self.logger.warning("portal request failed endpoint=%s attempt=%s error=%s", path, attempt, exc)

        self.failure_count += 1
        raise PortalRequestError(f"门户不可达: {path}: {last_exc}")

    def _current_ip(self) -> str:
        return get_interface_ipv4(self.config.interface)

    def status(self) -> StatusResult:
        ip = self._current_ip()
        data = self._request("/cgi-bin/rad_user_info", {"ip": ip})
        online = is_online_response(data)
        username = str(data.get("user_name") or data.get("user_name") or "")
        message = extract_message(data)
        self.logger.info(
            "status result interface=%s ip=%s online=%s username=%s message=%s",
            self.config.interface,
            ip,
            online,
            username,
            message,
        )
        return StatusResult(online=online, ip=ip, username=username, raw=data, message=message)

    def get_challenge(self, ip: str) -> str:
        data = self._request("/cgi-bin/get_challenge", {"username": self.config.username, "ip": ip})
        token = str(data.get("challenge") or data.get("token") or "")
        if not token:
            raise ChallengeError(f"challenge 获取失败: {extract_message(data) or data}")
        return token

    def login(self) -> StatusResult:
        current = self.status()
        if current.online:
            return current

        ip = current.ip
        token = self.get_challenge(ip)
        try:
            artifacts = build_login_artifacts_js(
                username=self.config.username,
                password=self.config.password,
                ip=ip,
                ac_id=self.config.ac_id,
                token=token,
                n=self.config.n,
                type_=self.config.type,
            )
            hmd5 = artifacts["hmd5"]
            info = artifacts["info"]
            chksum = artifacts["chksum"]
        except Exception as exc:
            self.logger.warning("js helper failed, falling back to python crypto implementation: %s", exc)
            hmd5 = hmac_md5_hex(self.config.password, token)
            info = build_info(self.config.username, self.config.password, ip, self.config.ac_id, token)
            chksum = build_chksum(token, self.config.username, hmd5, self.config.ac_id, ip, self.config.n, self.config.type, info)

        mac = self.config.mac
        payload = {
            "action": "login",
            "username": self.config.username,
            "password": "{MD5}" + hmd5,
            "os": self.config.os,
            "name": self.config.name,
            "double_stack": self.config.double_stack,
            "chksum": chksum,
            "info": info,
            "ac_id": self.config.ac_id,
            "ip": ip,
            "n": self.config.n,
            "type": self.config.type,
        }
        optional_payload = {
            "nas_ip": self.config.nas_ip,
            "captchaVal": self.config.captchaVal,
            "ap_id": self.config.ap_id,
            "ap_ip": self.config.ap_ip,
            "mac": mac,
        }
        payload.update({key: value for key, value in optional_payload.items() if value not in ("", None)})
        data = self._request("/cgi-bin/srun_portal", payload)
        self.logger.info(
            "login response interface=%s ip=%s username=%s payload_keys=%s mac=%r hmd5=%s info_prefix=%s chksum=%s raw=%s",
            self.config.interface,
            ip,
            self.config.username,
            sorted(payload.keys()),
            mac,
            hmd5,
            info[:32],
            chksum,
            data,
        )
        ok = str(data.get("error", "")).lower() in {"ok", "success"} or str(data.get("res", "")).lower() == "ok"
        if not ok:
            self.failure_count += 1
            raise LoginError(f"登录失败: {extract_message(data) or data}")

        verified = self.status()
        if not verified.online:
            self.failure_count += 1
            raise LoginError(f"登录请求已返回成功，但二次校验仍离线: {extract_message(data) or data}")

        self.failure_count = 0
        self.logger.info(
            "login success interface=%s ip=%s username=%s failure_count=%s",
            self.config.interface,
            verified.ip,
            self.config.username,
            self.failure_count,
        )
        return verified

    def logout(self) -> StatusResult:
        current = self.status()
        if not current.online:
            return current

        ip = current.ip
        active_username = current.username or self.config.username
        if current.username and current.username != self.config.username:
            self.logger.warning(
                "portal username differs from configured username: portal=%s configured=%s; logout will use portal username",
                current.username,
                self.config.username,
            )
        timestamp = str(int(time.time()))
        data = self._request(
            "/cgi-bin/rad_user_dm",
            {
                "ip": ip,
                "username": active_username,
                "time": timestamp,
                "unbind": "1",
                "sign": build_logout_sign(timestamp, active_username, ip),
            },
        )
        error = str(data.get("error", "")).lower()
        ok = error in {"ok", "success", ""} or "logout_ok" in extract_message(data).lower()
        self.logger.info(
            "logout response interface=%s ip=%s username=%s raw=%s",
            self.config.interface,
            ip,
            active_username,
            data,
        )
        verified = self.status()
        if verified.online or not ok:
            self.failure_count += 1
            raise LogoutError(f"注销失败: {extract_message(data) or data}")

        self.failure_count = 0
        self.logger.info(
            "logout success interface=%s ip=%s username=%s failure_count=%s",
            self.config.interface,
            ip,
            active_username,
            self.failure_count,
        )
        return verified
