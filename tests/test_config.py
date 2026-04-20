from pathlib import Path

from campus_net.config import load_config


def test_load_config(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text(
        'username: "user"\npassword: "pass"\ninterface: "eno2"\n',
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.username == "user"
    assert config.password == "pass"
    assert config.interface == "eno2"
