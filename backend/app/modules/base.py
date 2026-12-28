from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class ProviderCallRecord:
    module_name: str
    provider_name: str
    status: str  # completed | no_results | unavailable | failed
    confidence: float
    latency_ms: int
    normalized_data: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None
    source_url: Optional[str] = None
    http_status: Optional[int] = None
    error_category: Optional[str] = None
    raw_reference: Optional[str] = None
    limitations: Optional[str] = None
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class ModuleOutput:
    module_name: str
    status: str  # completed | no_results | unavailable | failed
    primary_record: Dict[str, Any]
    provider_calls: List[ProviderCallRecord] = field(default_factory=list)
    entities: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    unavailable_fields: List[str] = field(default_factory=list)


class Timer:
    def __init__(self) -> None:
        self._start = time.perf_counter()

    def elapsed_ms(self) -> int:
        return int((time.perf_counter() - self._start) * 1000)
