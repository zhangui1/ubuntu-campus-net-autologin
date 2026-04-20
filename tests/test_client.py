import logging

from campus_net.client import PortalClient, StatusResult
from campus_net.config import Config
from campus_net.exceptions import LogoutError


def test_logout_uses_portal_username(monkeypatch) -> None:
    config = Config(username="configured_user", password="pass")
    client = PortalClient(config, logging.getLogger("test"))

    calls: list[tuple[str, dict]] = []

    def fake_status() -> StatusResult:
        if calls:
            return StatusResult(online=False, ip="10.0.0.2", username="portal_user")
        return StatusResult(online=True, ip="10.0.0.2", username="portal_user")

    def fake_request(path: str, params: dict):
        calls.append((path, params))
        return {"error": "ok"}

    monkeypatch.setattr(client, "status", fake_status)
    monkeypatch.setattr(client, "_request", fake_request)

    result = client.logout()

    assert result.online is False
    assert calls[0][0] == "/cgi-bin/rad_user_dm"
    assert calls[0][1]["username"] == "portal_user"


def test_logout_failure_raises(monkeypatch) -> None:
    config = Config(username="configured_user", password="pass")
    client = PortalClient(config, logging.getLogger("test"))

    states = [
        StatusResult(online=True, ip="10.0.0.2", username="portal_user"),
        StatusResult(online=True, ip="10.0.0.2", username="portal_user"),
    ]

    def fake_status() -> StatusResult:
        return states.pop(0)

    monkeypatch.setattr(client, "status", fake_status)
    monkeypatch.setattr(client, "_request", lambda path, params: {"error": "some_parameter_error"})

    try:
        client.logout()
        raise AssertionError("expected LogoutError")
    except LogoutError:
        pass


def test_login_uses_configured_mac_without_auto_fallback(monkeypatch) -> None:
    config = Config(username="configured_user", password="pass", mac="")
    client = PortalClient(config, logging.getLogger("test"))

    calls: list[tuple[str, dict]] = []

    statuses = [
        StatusResult(online=False, ip="10.0.0.2", username="configured_user"),
        StatusResult(online=True, ip="10.0.0.2", username="configured_user"),
    ]

    monkeypatch.setattr(client, "status", lambda: statuses.pop(0))
    monkeypatch.setattr(client, "get_challenge", lambda ip: "token")

    def fake_request(path: str, params: dict):
        calls.append((path, params))
        return {"error": "ok", "res": "ok"}

    monkeypatch.setattr(client, "_request", fake_request)

    result = client.login()

    assert result.online is True
    assert calls[0][0] == "/cgi-bin/srun_portal"
    assert "mac" not in calls[0][1]
    assert "captchaVal" not in calls[0][1]
    assert "ap_id" not in calls[0][1]
    assert "ap_ip" not in calls[0][1]
