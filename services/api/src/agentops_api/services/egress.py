from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import ParseResult, urlparse, urlunparse

from agentops_api.core.config import get_settings

BLOCKED_HOSTS = {"localhost", "metadata.google.internal"}
BLOCKED_IPS = {ipaddress.ip_address("169.254.169.254")}
SAFE_TEST_SUFFIX = ".test"


@dataclass(frozen=True)
class ValidatedHttpTarget:
    url: str
    connect_url: str
    headers: dict[str, str]
    extensions: dict[str, str]


def validate_http_egress_url(url: str) -> None:
    prepare_http_egress_target(url, {})


def prepare_http_egress_target(url: str, headers: dict[str, str]) -> ValidatedHttpTarget:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("HTTP target URL must use http or https")
    if not parsed.hostname:
        raise ValueError("HTTP target URL requires a hostname")

    hostname = parsed.hostname.rstrip(".").lower()
    allowed_mode = _allowlist_mode(parsed, hostname)
    if allowed_mode is None:
        raise ValueError("HTTP target host is not in the egress allowlist")
    if hostname in BLOCKED_HOSTS and allowed_mode != "local-exact":
        raise ValueError("HTTP target host is blocked")
    if allowed_mode == "safe-test":
        return ValidatedHttpTarget(url=url, connect_url=url, headers=headers, extensions={})
    if allowed_mode == "local-exact":
        if get_settings().deployment_environment == "production":
            raise ValueError("Local HTTP eval targets are not allowed in production")
        return ValidatedHttpTarget(url=url, connect_url=url, headers=headers, extensions={})

    resolved_ips = _resolve_host(hostname)
    for resolved_ip in resolved_ips:
        if _ip_blocked(resolved_ip):
            raise ValueError("HTTP target resolves to a blocked network")
    pinned_ip = resolved_ips[0]
    return ValidatedHttpTarget(
        url=url,
        connect_url=_replace_hostname(parsed, pinned_ip),
        headers={**headers, "Host": _host_header(parsed, hostname)},
        extensions={"sni_hostname": hostname} if parsed.scheme == "https" else {},
    )


def _allowlist_mode(parsed: ParseResult, hostname: str) -> str | None:
    if (
        hostname.endswith(SAFE_TEST_SUFFIX)
        and get_settings().deployment_environment != "production"
    ):
        return "safe-test"
    allowlist = _allowlist()
    if not allowlist:
        return None
    for entry in allowlist:
        if entry.startswith("http://") or entry.startswith("https://"):
            allowed = urlparse(entry)
            if _same_exact_url(parsed, allowed):
                return "local-exact" if _hostname_is_local(hostname) else "exact"
            continue
        allowed_host = entry.rstrip(".").lower()
        if hostname == allowed_host or hostname.endswith(f".{allowed_host}"):
            return "host"
    return None


def _same_exact_url(left: ParseResult, right: ParseResult) -> bool:
    return (
        left.scheme == right.scheme
        and (left.hostname or "").rstrip(".").lower() == (right.hostname or "").rstrip(".").lower()
        and (left.port or _default_port(left.scheme)) == (right.port or _default_port(right.scheme))
        and (left.path or "/") == (right.path or "/")
        and not left.params
        and not right.params
        and left.query == right.query
        and not left.fragment
        and not right.fragment
    )


def _default_port(scheme: str) -> int:
    return 443 if scheme == "https" else 80


def _allowlist() -> set[str]:
    raw_hosts = get_settings().eval_http_target_allowlist
    return {host.strip().lower().rstrip(".") for host in raw_hosts.split(",") if host.strip()}


def _resolve_host(hostname: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    try:
        entries = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError("HTTP target host could not be resolved") from exc
    resolved: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    for entry in entries:
        ip = ipaddress.ip_address(entry[4][0])
        if ip not in resolved:
            resolved.append(ip)
    if not resolved:
        raise ValueError("HTTP target host could not be resolved")
    return resolved


def _hostname_is_local(hostname: str) -> bool:
    try:
        return _ip_blocked(ipaddress.ip_address(hostname))
    except ValueError:
        return hostname in BLOCKED_HOSTS


def _ip_blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip in BLOCKED_IPS
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _host_header(parsed: ParseResult, hostname: str) -> str:
    port = parsed.port
    if port is None or port == _default_port(parsed.scheme):
        return hostname
    return f"{hostname}:{port}"


def _replace_hostname(
    parsed: ParseResult,
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> str:
    host = f"[{ip}]" if ip.version == 6 else str(ip)
    port = parsed.port
    netloc = f"{host}:{port}" if port is not None else host
    return urlunparse((parsed.scheme, netloc, parsed.path or "/", "", parsed.query, ""))
