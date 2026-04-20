import pytest

from campus_net.exceptions import PortalRequestError
from campus_net.parsers import is_online_response, parse_jsonp


def test_parse_jsonp() -> None:
    parsed = parse_jsonp('jQuery1124_1({"error":"ok","res":"ok"})')
    assert parsed["error"] == "ok"


def test_parse_jsonp_invalid() -> None:
    with pytest.raises(PortalRequestError):
        parse_jsonp("not jsonp")


def test_online_response_detects_offline() -> None:
    assert is_online_response({"error": "not_online_error"}) is False


def test_online_response_detects_online() -> None:
    assert is_online_response({"online_ip": "10.0.0.2", "user_name": "user"}) is True
