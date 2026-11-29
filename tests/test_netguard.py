from __future__ import annotations

import socket

import pytest

from tracehound.engine import netguard


def test_host_of_accepts_http_and_https() -> None:
    assert netguard.host_of("https://example.com/user") == "example.com"
    assert netguard.host_of("http://example.com") == "example.com"


def test_host_of_rejects_other_schemes() -> None:
    assert netguard.host_of("file:///etc/passwd") is None
    assert netguard.host_of("ftp://example.com") is None


@pytest.mark.parametrize(
    ("address", "public"),
    [
        ("8.8.8.8", True),
        ("127.0.0.1", False),
        ("10.0.0.1", False),
        ("192.168.1.1", False),
        ("169.254.0.1", False),
        ("::1", False),
        ("not-an-ip", False),
    ],
)
def test_is_public_address(address: str, public: bool) -> None:
    assert netguard.is_public_address(address) is public


def test_url_is_fetchable_allow_private_skips_resolution() -> None:
    assert netguard.url_is_fetchable("http://127.0.0.1/x", allow_private=True) is True
    assert netguard.url_is_fetchable("file:///x", allow_private=True) is False


def test_refusal_reason_messages() -> None:
    assert netguard.refusal_reason("file:///x") == "not an http(s) address"
    assert netguard.refusal_reason("http://nonexistent.invalid/") == "host does not resolve"


class _FakeInner:
    def __init__(self, hosts: list[str]) -> None:
        self._hosts = hosts

    async def resolve(
        self, host: str, port: int = 0, family: int = socket.AF_INET
    ) -> list[dict[str, object]]:
        return [
            {"hostname": host, "host": h, "port": port, "family": family, "proto": 0, "flags": 0}
            for h in self._hosts
        ]

    async def close(self) -> None:
        return None


async def test_public_only_resolver_allows_public() -> None:
    resolver = netguard.PublicOnlyResolver(_FakeInner(["8.8.8.8"]))  # type: ignore[arg-type]
    results = await resolver.resolve("example.com")
    assert results[0]["host"] == "8.8.8.8"


async def test_public_only_resolver_blocks_private() -> None:
    resolver = netguard.PublicOnlyResolver(_FakeInner(["127.0.0.1"]))  # type: ignore[arg-type]
    with pytest.raises(OSError, match="public address"):
        await resolver.resolve("sneaky.example")


async def test_public_only_resolver_blocks_empty() -> None:
    resolver = netguard.PublicOnlyResolver(_FakeInner([]))  # type: ignore[arg-type]
    with pytest.raises(OSError):
        await resolver.resolve("void.example")
