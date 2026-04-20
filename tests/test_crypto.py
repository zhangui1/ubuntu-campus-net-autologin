from campus_net.crypto import build_chksum, build_info, build_logout_sign, custom_b64encode, hmac_md5_hex


def test_hmac_md5_hex_output_length() -> None:
    result = hmac_md5_hex("password", "token")
    assert len(result) == 32


def test_custom_b64encode_padding() -> None:
    assert custom_b64encode(b"a").endswith("==")
    assert custom_b64encode(b"ab").endswith("=")


def test_build_info_prefix() -> None:
    result = build_info("user", "pass", "10.0.0.2", "1", "token")
    assert result.startswith("{SRBX1}")
    assert len(result) > len("{SRBX1}")


def test_build_chksum_sha1_length() -> None:
    checksum = build_chksum("token", "user", "abcd" * 8, "1", "10.0.0.2", "200", "1", "{SRBX1}abc")
    assert len(checksum) == 40


def test_build_logout_sign_sha1_length() -> None:
    assert len(build_logout_sign("1234567890", "user", "10.0.0.2")) == 40
