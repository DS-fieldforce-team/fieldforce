"""Shared per-client rate limiter for sensitive endpoints (technical-design §6, #41).

The key is the real client address. In Docker and behind Tailscale the API's TCP peer is the nginx
container, so the peer alone would put every user in one bucket. nginx appends the address it saw to
X-Forwarded-For, so we may read that header, but only when the peer is one of our own proxies. A
direct client can send any X-Forwarded-For it likes and it is ignored.
"""

import ipaddress
from typing import Final

from fastapi import Request
from slowapi import Limiter

LOGIN_LIMIT_PER_MINUTE: Final = 5
RESET_PASSWORD_LIMIT_PER_MINUTE: Final = 5
LOGIN_LIMIT: Final = f"{LOGIN_LIMIT_PER_MINUTE}/minute"
RESET_PASSWORD_LIMIT: Final = f"{RESET_PASSWORD_LIMIT_PER_MINUTE}/minute"
CHANGE_PASSWORD_LIMIT: Final = f"{RESET_PASSWORD_LIMIT_PER_MINUTE}/minute"
# /auth/login and the development-only /auth/token check the same passwords, so they share one count
LOGIN_SCOPE: Final = "login"

# Addresses of our own proxies: loopback (dev server) and private ranges (Docker network, Tailscale
# sidecar). Tailnet clients (100.64.0.0/10) are not listed, so they are counted as themselves.
TRUSTED_PROXY_NETWORKS: Final = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
        "fc00::/7",
    )
)
IPV6_PREFIX_LENGTH: Final = 64  # one household or site holds a whole /64


def _parse(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


def _is_trusted_proxy(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return any(address in network for network in TRUSTED_PROXY_NETWORKS)


def _bucket(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str:
    if isinstance(address, ipaddress.IPv6Address):
        network = ipaddress.ip_network(f"{address}/{IPV6_PREFIX_LENGTH}", strict=False)
        return str(network.network_address)
    return str(address)


def client_key(request: Request) -> str:
    """The address to count this request against: the real client, never a forged one."""
    peer_host = request.client.host if request.client else "unknown"
    current = _parse(peer_host)
    if current is None:
        return peer_host
    if not _is_trusted_proxy(current):
        return _bucket(current)  # a direct client: its headers are not believed
    # Walk X-Forwarded-For from the right. Each proxy added the address it saw, so the first entry
    # that is not one of our proxies is the real client; anything left of it is client-supplied.
    for entry in reversed(request.headers.get("x-forwarded-for", "").split(",")):
        address = _parse(entry)
        if address is None:
            break  # junk: count it with the proxy rather than trust it
        current = address
        if not _is_trusted_proxy(address):
            break
    return _bucket(current)


limiter = Limiter(key_func=client_key)
