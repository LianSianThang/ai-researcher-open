from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx

from app.core.errors import AppError, bad_request, upstream_error


def _is_forbidden_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return True
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


async def assert_safe_http_url(raw_url: str, allow_localhost: bool = False) -> str:
    try:
        parsed = urlparse(raw_url)
    except ValueError as exc:
        raise bad_request("Invalid URL") from exc

    if parsed.scheme not in {"http", "https"}:
        raise bad_request("Only http(s) URLs are allowed")
    if parsed.username or parsed.password:
        raise bad_request("URLs with embedded credentials are not allowed")
    if not parsed.hostname:
        raise bad_request("URL must include a hostname")
    if parsed.hostname.lower() == "metadata.google.internal":
        raise bad_request("Host is not allowed")

    hostname = parsed.hostname
    local_names = {"localhost", "127.0.0.1", "::1"}
    if hostname.lower() in local_names and not allow_localhost:
        raise bad_request("Local and private hosts are not allowed")

    try:
        literal = ipaddress.ip_address(hostname)
        if _is_forbidden_ip(str(literal)) and not allow_localhost:
            raise bad_request("Local and private hosts are not allowed")
        return raw_url
    except ValueError:
        pass

    try:
        infos = await asyncio.get_running_loop().getaddrinfo(
            hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM
        )
    except socket.gaierror as exc:
        raise bad_request("Could not resolve host") from exc

    if not infos:
        raise bad_request("Could not resolve host")
    for info in infos:
        address = info[4][0]
        if _is_forbidden_ip(address) and not allow_localhost:
            raise bad_request("Local and private hosts are not allowed")
    return raw_url


async def safe_fetch(
    raw_url: str,
    *,
    max_bytes: int = 20 * 1024 * 1024,
    timeout_seconds: float = 25.0,
    allow_localhost: bool = False,
    headers: dict[str, str] | None = None,
) -> tuple[bytes, str, str]:
    current = raw_url
    default_headers = {
        "user-agent": "AI-Researcher/0.1 (research assistant)",
        "accept": "text/html,application/pdf,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
    }
    if headers:
        default_headers.update(headers)

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(timeout_seconds),
        follow_redirects=False,
        headers=default_headers,
    ) as client:
        for _hop in range(4):
            await assert_safe_http_url(current, allow_localhost=allow_localhost)
            try:
                async with client.stream("GET", current) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        location = response.headers.get("location")
                        if not location:
                            raise upstream_error("Redirect without a location header")
                        current = urljoin(current, location)
                        continue

                    if response.status_code >= 400:
                        raise upstream_error(
                            f"Fetch failed with status {response.status_code}",
                            {"status": response.status_code},
                        )

                    content_length = response.headers.get("content-length")
                    if content_length and int(content_length) > max_bytes:
                        raise AppError(413, "TOO_LARGE", "Source is larger than the allowed size")

                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > max_bytes:
                            raise AppError(
                                413, "TOO_LARGE", "Source is larger than the allowed size"
                            )
                        chunks.append(chunk)

                    return (
                        b"".join(chunks),
                        response.headers.get("content-type", ""),
                        str(response.url),
                    )
            except httpx.HTTPError as exc:
                raise upstream_error("Could not fetch URL", {"cause": str(exc)}) from exc

    raise upstream_error("Too many redirects")
