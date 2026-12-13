from __future__ import annotations

from typing import Any


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def bad_request(message: str, details: Any | None = None) -> AppError:
    return AppError(400, "BAD_REQUEST", message, details)


def unauthorized(message: str = "Authentication required") -> AppError:
    return AppError(401, "UNAUTHORIZED", message)


def forbidden(message: str = "You do not have access to this resource") -> AppError:
    return AppError(403, "FORBIDDEN", message)


def not_found(message: str = "Not found") -> AppError:
    return AppError(404, "NOT_FOUND", message)


def conflict(message: str, details: Any | None = None) -> AppError:
    return AppError(409, "CONFLICT", message, details)


def unprocessable(message: str, details: Any | None = None) -> AppError:
    return AppError(422, "UNPROCESSABLE", message, details)


def payment_required(message: str, details: Any | None = None) -> AppError:
    return AppError(402, "PAYMENT_REQUIRED", message, details)


def upstream_error(message: str, details: Any | None = None) -> AppError:
    return AppError(502, "UPSTREAM_ERROR", message, details)
