"""Configuration loading and default bootstrap."""

from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

import yaml

from campus_net.exceptions import ConfigError


REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = REPO_ROOT / "config"
DEFAULT_CONFIG_PATH = CONFIG_DIR / "config.yaml"
EXAMPLE_CONFIG_PATH = CONFIG_DIR / "config.example.yaml"


@dataclass(slots=True)
class Config:
    portal_base: str = "http://10.1.1.131"
    ac_id: str = "1"
    username: str = ""
    password: str = ""
    interface: str = "eno2"
    n: str = "200"
    type: str = "1"
    os: str = "Linux"
    name: str = "Linux"
    timeout: float = 5.0
    retries: int = 2
    check_interval: int = 60
    log_file: str = str(REPO_ROOT / "logs" / "campus-net.log")
    nas_ip: str = ""
    double_stack: str = "0"
    captchaVal: str = ""
    ap_id: str = ""
    ap_ip: str = ""
    mac: str = ""


LOCAL_DEFAULT_CONFIG = """portal_base: "http://10.1.1.131"
ac_id: "1"
username: "21141050025022"
password: "ZhengYu20021014@#"
interface: "eno2"
n: "200"
type: "1"
os: "Linux"
name: "Linux"
timeout: 5
retries: 2
check_interval: 60
log_file: "logs/campus-net.log"
nas_ip: ""
double_stack: "0"
captchaVal: ""
ap_id: ""
ap_ip: ""
mac: ""
"""


def ensure_local_config() -> Path:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not DEFAULT_CONFIG_PATH.exists():
        DEFAULT_CONFIG_PATH.write_text(LOCAL_DEFAULT_CONFIG, encoding="utf-8")
    return DEFAULT_CONFIG_PATH


def _normalize_log_path(config: Config) -> Config:
    log_path = Path(config.log_file)
    if not log_path.is_absolute():
        config.log_file = str((REPO_ROOT / log_path).resolve())
    return config


def load_config(config_path: str | Path | None = None, overrides: dict[str, Any] | None = None) -> Config:
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        raise ConfigError(
            f"配置文件不存在: {path}. 请复制 {EXAMPLE_CONFIG_PATH} 或运行脚本生成本地配置。"
        )

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"配置文件 YAML 解析失败: {path}: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"读取配置文件失败: {path}: {exc}") from exc

    merged = {field.name: getattr(Config(), field.name) for field in fields(Config)}
    merged.update(raw)
    if overrides:
        merged.update({key: value for key, value in overrides.items() if value is not None})

    config = Config(**merged)
    if not config.username or not config.password:
        raise ConfigError("配置文件缺少 username 或 password。")
    return _normalize_log_path(config)
