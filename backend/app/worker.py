from __future__ import annotations

import asyncio
from typing import Dict, Optional

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "istaron_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="istaron.run_investigation")
def run_investigation_task(
    investigation_id: str,
    secondary_identifiers: Optional[Dict[str, str]] = None,
    ifsc_code: Optional[str] = None,
) -> str:
    from app.services.orchestrator import execute_investigation

    asyncio.run(execute_investigation(investigation_id, secondary_identifiers, ifsc_code))
    return investigation_id
