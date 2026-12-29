"""Narrow RFC-00D0 draft seed: Base-81 service descriptors & deterministic resolver.

Scope boundary (per RFC-00D0 & AGENTS.md):
  - Pure descriptor loading, canonical Base-81 identity derivation, integrity
    verification, and deterministic resolution from static/recorded inputs.
  - Zero network sockets, zero TCP/IP stack claims, zero claims of
    deterministic real-world network outcomes.
  - Standard TCP/IP wire endpoints (`host`, `port`, `tcp`/`udp`/`quic`) are
    preserved as-is while Base-81 provides canonical identity and observability.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Mapping, Sequence

SCHEMA_SERVICE_DESCRIPTOR_V1 = "t81.rfc00d0-service-descriptor.v1"
SCHEMA_RESOLUTION_TRACE_V1 = "t81.rfc00d0-resolution-trace.v1"

# Canonical 81-symbol printable ASCII Base-81 alphabet (no whitespace or quotes).
BASE81_ALPHABET = (
    "0123456789"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "-_.~!$&()*+,;=@^:|?"
)
assert len(BASE81_ALPHABET) == 81 and len(set(BASE81_ALPHABET)) == 81

VALID_PROTOCOLS = frozenset(("tcp", "udp", "quic"))


def encode_base81(data: bytes, *, width: int = 24) -> str:
    """Deterministically encode big-endian bytes into fixed-width Base-81."""
    if width < 1:
        raise ValueError("width must be >= 1")
    val = int.from_bytes(data, "big")
    chars: list[str] = []
    for _ in range(width):
        val, rem = divmod(val, 81)
        chars.append(BASE81_ALPHABET[rem])
    return "".join(reversed(chars))


def derive_base81_service_id(service_name: str, namespace: str = "default") -> str:
    """Derive a canonical `b81:<24-char>` identity from SHA3-512(namespace/name)."""
    if not service_name.strip() or not namespace.strip():
        raise ValueError("service_name and namespace must be non-empty")
    digest = hashlib.sha3_512(f"{namespace.strip()}/{service_name.strip()}".encode("utf-8")).digest()
    return "b81:" + encode_base81(digest[:20], width=24)


def is_valid_base81_service_id(service_id: str) -> bool:
    if not service_id.startswith("b81:"):
        return False
    body = service_id[4:]
    return len(body) == 24 and all(ch in BASE81_ALPHABET for ch in body)


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha3_512_prefixed(text: str) -> str:
    return "sha3-512:" + hashlib.sha3_512(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ServiceEndpoint:
    host: str
    port: int
    protocol: str = "tcp"
    priority: int = 10
    weight: int = 100

    def __post_init__(self) -> None:
        if not isinstance(self.host, str) or not self.host.strip():
            raise ValueError("endpoint host must be a non-empty string")
        if isinstance(self.port, bool) or not isinstance(self.port, int) or not (1 <= self.port <= 65535):
            raise ValueError(f"endpoint port must be in [1, 65535] (got {self.port!r})")
        if self.protocol not in VALID_PROTOCOLS:
            raise ValueError(f"protocol must be one of {sorted(VALID_PROTOCOLS)}")
        if isinstance(self.priority, bool) or not isinstance(self.priority, int) or self.priority < 0:
            raise ValueError("priority must be a non-negative integer")
        if isinstance(self.weight, bool) or not isinstance(self.weight, int) or self.weight < 0:
            raise ValueError("weight must be a non-negative integer")

    def sort_key(self) -> tuple[int, int, str, int, str]:
        # Lower priority wins; higher weight wins; then host, port, protocol lexicographically.
        return (self.priority, -self.weight, self.host, self.port, self.protocol)

    def to_dict(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "port": self.port,
            "protocol": self.protocol,
            "priority": self.priority,
            "weight": self.weight,
        }


@dataclass(frozen=True)
class ServiceDescriptor:
    service_name: str
    namespace: str
    service_id: str
    endpoints: tuple[ServiceEndpoint, ...]
    ttl_seconds: int = 60
    issued_tick: int = 0
    descriptor_sha3_512: str = ""

    @classmethod
    def create(
        cls,
        service_name: str,
        endpoints: Sequence[ServiceEndpoint],
        *,
        namespace: str = "default",
        ttl_seconds: int = 60,
        issued_tick: int = 0,
    ) -> "ServiceDescriptor":
        if not endpoints:
            raise ValueError("service descriptor requires at least one endpoint")
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds must be >= 1")
        sid = derive_base81_service_id(service_name, namespace)
        ordered = tuple(sorted(endpoints, key=lambda ep: ep.sort_key()))
        body = {
            "schema": SCHEMA_SERVICE_DESCRIPTOR_V1,
            "service_name": service_name,
            "namespace": namespace,
            "service_id": sid,
            "ttl_seconds": int(ttl_seconds),
            "issued_tick": int(issued_tick),
            "endpoints": [ep.to_dict() for ep in ordered],
        }
        digest = _sha3_512_prefixed(_canonical_json(body))
        return cls(
            service_name=service_name,
            namespace=namespace,
            service_id=sid,
            endpoints=ordered,
            ttl_seconds=int(ttl_seconds),
            issued_tick=int(issued_tick),
            descriptor_sha3_512=digest,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_SERVICE_DESCRIPTOR_V1,
            "service_name": self.service_name,
            "namespace": self.namespace,
            "service_id": self.service_id,
            "ttl_seconds": self.ttl_seconds,
            "issued_tick": self.issued_tick,
            "endpoints": [ep.to_dict() for ep in self.endpoints],
            "descriptor_sha3_512": self.descriptor_sha3_512,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ServiceDescriptor":
        if data.get("schema") != SCHEMA_SERVICE_DESCRIPTOR_V1:
            raise ValueError(f"unsupported descriptor schema: {data.get('schema')!r}")
        service_name = str(data.get("service_name", ""))
        namespace = str(data.get("namespace", "default"))
        service_id = str(data.get("service_id", ""))
        expected_id = derive_base81_service_id(service_name, namespace)
        if not is_valid_base81_service_id(service_id) or service_id != expected_id:
            raise ValueError("service_id does not match canonical Base-81 derivation")
        raw_eps = data.get("endpoints")
        if not isinstance(raw_eps, list) or not raw_eps:
            raise ValueError("endpoints must be a non-empty list")
        endpoints = tuple(
            ServiceEndpoint(
                host=ep["host"],
                port=ep["port"],
                protocol=ep.get("protocol", "tcp"),
                priority=ep.get("priority", 10),
                weight=ep.get("weight", 100),
            )
            for ep in raw_eps
        )
        ttl_seconds = int(data.get("ttl_seconds", 0))
        issued_tick = int(data.get("issued_tick", 0))
        rebuilt = cls.create(
            service_name,
            endpoints,
            namespace=namespace,
            ttl_seconds=ttl_seconds,
            issued_tick=issued_tick,
        )
        claimed = str(data.get("descriptor_sha3_512", ""))
        if claimed != rebuilt.descriptor_sha3_512:
            raise ValueError("descriptor_sha3_512 integrity check failed")
        return rebuilt


class DeterministicResolver:
    """Offline, fail-closed RFC-00D0 service descriptor resolver."""

    def __init__(self) -> None:
        self._by_id: dict[str, ServiceDescriptor] = {}
        self._by_name: dict[tuple[str, str], ServiceDescriptor] = {}

    def register(self, descriptor: ServiceDescriptor) -> None:
        # Re-validate via canonical round-trip before admitting into table.
        verified = ServiceDescriptor.from_dict(descriptor.to_dict())
        self._by_id[verified.service_id] = verified
        self._by_name[(verified.namespace, verified.service_name)] = verified

    def load_dict(self, payload: Mapping[str, Any]) -> ServiceDescriptor:
        desc = ServiceDescriptor.from_dict(payload)
        self.register(desc)
        return desc

    def resolve(
        self,
        query: str,
        *,
        namespace: str = "default",
        now_tick: int = 0,
    ) -> dict[str, Any]:
        """Deterministically resolve a service_id or service_name at logical tick `now_tick`."""
        desc = (
            self._by_id.get(query)
            if query.startswith("b81:")
            else self._by_name.get((namespace, query))
        )
        if desc is None:
            return self._trace(query, now_tick, ok=False, trit=-1, code="ERR_SERVICE_NOT_FOUND")
        if now_tick < desc.issued_tick or (now_tick - desc.issued_tick) > desc.ttl_seconds:
            return self._trace(
                query,
                now_tick,
                ok=False,
                trit=-1,
                code="ERR_DESCRIPTOR_EXPIRED",
                service_id=desc.service_id,
            )
        ordered = tuple(sorted(desc.endpoints, key=lambda ep: ep.sort_key()))
        return self._trace(
            query,
            now_tick,
            ok=True,
            trit=1,
            code="OK",
            service_id=desc.service_id,
            descriptor_sha3_512=desc.descriptor_sha3_512,
            selected=ordered[0].to_dict(),
            candidates=[ep.to_dict() for ep in ordered],
        )

    @staticmethod
    def _trace(
        query: str,
        now_tick: int,
        *,
        ok: bool,
        trit: int,
        code: str,
        service_id: str = "",
        descriptor_sha3_512: str = "",
        selected: dict[str, Any] | None = None,
        candidates: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "schema": SCHEMA_RESOLUTION_TRACE_V1,
            "ok": ok,
            "trit": trit,
            "code": code,
            "query": query,
            "now_tick": int(now_tick),
            "service_id": service_id,
            "descriptor_sha3_512": descriptor_sha3_512,
            "selected": selected,
            "candidates": candidates or [],
        }
        body["trace_sha3_512"] = _sha3_512_prefixed(_canonical_json(body))
        return body
