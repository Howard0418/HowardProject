"""MOD-19 System Health Service (Zero-Cycle Probe Registry)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from ims.infrastructure.logging import SensitiveDataMasker


@dataclass(frozen=True)
class HealthProbeResult:
    name: str
    status: str  # HEALTHY | DEGRADED | UNHEALTHY
    details: dict[str, Any] = field(default_factory=dict)


ProbeFn = Callable[[], HealthProbeResult]


class SystemHealthService:
    def __init__(self, environment: str) -> None:
        self._env = environment
        self._probes: dict[str, ProbeFn] = {}

    def register_probe(self, name: str, probe: ProbeFn) -> None:
        self._probes[name] = probe

    def evaluate(self) -> dict[str, Any]:
        components: dict[str, dict[str, Any]] = {}
        overall = "HEALTHY"
        for name, probe in self._probes.items():
            try:
                res = probe()
                components[name] = {
                    "status": res.status,
                    "details": SensitiveDataMasker.mask_value(res.details),
                }
                if res.status == "UNHEALTHY":
                    overall = "UNHEALTHY"
                elif res.status == "DEGRADED" and overall != "UNHEALTHY":
                    overall = "DEGRADED"
            except Exception as exc:  # noqa: BLE001
                overall = "UNHEALTHY"
                components[name] = {
                    "status": "UNHEALTHY",
                    "details": {"error": SensitiveDataMasker.mask_text(str(exc))},
                }
        return {
            "environment": self._env,
            "overall_status": overall,
            "checked_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "components": components,
        }
