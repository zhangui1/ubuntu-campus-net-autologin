"""Project-specific exceptions and exit codes."""

from __future__ import annotations

from dataclasses import dataclass


class ExitCode:
    OK = 0
    GENERAL_ERROR = 1
    CONFIG_ERROR = 2
    NETWORK_ERROR = 3
    PORTAL_UNREACHABLE = 4
    CHALLENGE_FAILED = 5
    LOGIN_FAILED = 6
    LOGOUT_FAILED = 7


@dataclass(slots=True)
class CampusNetError(Exception):
    message: str
    exit_code: int = ExitCode.GENERAL_ERROR

    def __str__(self) -> str:
        return self.message


class ConfigError(CampusNetError):
    def __init__(self, message: str) -> None:
        super().__init__(message, ExitCode.CONFIG_ERROR)


class NetworkInfoError(CampusNetError):
    def __init__(self, message: str) -> None:
        super().__init__(message, ExitCode.NETWORK_ERROR)


class PortalRequestError(CampusNetError):
    def __init__(self, message: str) -> None:
        super().__init__(message, ExitCode.PORTAL_UNREACHABLE)


class ChallengeError(CampusNetError):
    def __init__(self, message: str) -> None:
        super().__init__(message, ExitCode.CHALLENGE_FAILED)


class LoginError(CampusNetError):
    def __init__(self, message: str) -> None:
        super().__init__(message, ExitCode.LOGIN_FAILED)


class LogoutError(CampusNetError):
    def __init__(self, message: str) -> None:
        super().__init__(message, ExitCode.LOGOUT_FAILED)
