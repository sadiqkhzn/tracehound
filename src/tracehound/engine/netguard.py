"""Keep scans from being steered at private infrastructure.

A scan fetches URLs built from a site catalogue, and later may follow links taken
from the pages themselves. Any address that is not strictly validated turns the
scanner into a request generator aimed wherever an attacker-controlled page
points: a cloud metadata endpoint, an intranet host, a service on the analyst's
own loopback.

Three guarantees are needed, and checking only the first URL gives none of them:

* **Scheme** - http and https only; never ``file://`` or similar.
* **Every redirect hop** - a public URL can answer ``302`` to a private one, so
  each hop is validated before it is requested.
* **The address finally connected to** - resolving a name to validate it and then
  letting the client resolve it again to connect leaves a window a hostile DNS
  server can exploit (answer public, then private). :class:`PublicOnlyResolver`
  validates inside the connector so the checked address is the connected one.

None of this applies through a proxy: there the proxy resolves and connects.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from aiohttp.abc import AbstractResolver, ResolveResult
from aiohttp.resolver import DefaultResolver

ALLOWED_SCHEMES = frozenset({"http", "https"})


class BlockedAddressError(Exception):
    """A URL, or a hop it redirects to, is not one this process may fetch."""


def host_of(url: str) -> str | None:
    """The host of an http(s) URL, or ``None`` if it may not be fetched at all."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return None
    return parsed.hostname or None


def is_public_address(address: str) -> bool:
    """Whether a literal IP is globally routable (not private/loopback/link-local)."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.is_global and not any(
        (ip.is_private, ip.is_loopback, ip.is_link_local, ip.is_multicast, ip.is_reserved)
    )


def all_public(addresses: list[str]) -> bool:
    """True only if there is at least one address and every one is public."""
    return bool(addresses) and all(is_public_address(a) for a in addresses)


def resolve_host(host: str) -> list[str]:
    """Every address ``host`` resolves to, or an empty list on failure."""
    try:
        infos = socket.getaddrinfo(host, None)
    except (OSError, UnicodeError):
        return []
    return [str(info[4][0]) for info in infos]


def host_is_public(host: str) -> bool:
    return all_public(resolve_host(host))


def url_is_fetchable(url: str, *, allow_private: bool = False) -> bool:
    """Whether ``url`` is an http(s) URL that resolves to a public address.

    ``allow_private`` skips the resolution check, for deliberately scanning a
    network you control.
    """
    host = host_of(url)
    if host is None:
        return False
    return True if allow_private else host_is_public(host)


def refusal_reason(url: str) -> str:
    """Why :func:`url_is_fetchable` said no, phrased for an actionable error."""
    host = host_of(url)
    if host is None:
        return "not an http(s) address"
    addresses = resolve_host(host)
    if not addresses:
        return "host does not resolve"
    if not all_public(addresses):
        return "host resolves to a non-public address"
    return "refused"


class PublicOnlyResolver(AbstractResolver):
    """A resolver that rejects any name with a non-public address.

    Installed on the connector so the addresses it approves are exactly the ones
    the socket connects to - there is no second, unchecked lookup to race.
    """

    def __init__(self, inner: AbstractResolver | None = None) -> None:
        self._inner = inner or DefaultResolver()

    async def resolve(
        self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET
    ) -> list[ResolveResult]:
        results = await self._inner.resolve(host, port, family)
        if not results or not all(is_public_address(r["host"]) for r in results):
            raise OSError(f"{host} does not resolve to a public address")
        return results

    async def close(self) -> None:
        await self._inner.close()
