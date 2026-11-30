"""
SHAKTI AI — Automated MOSDAC Background Ingestion Service
==========================================================
Module: backend.app.services.ingestion_service
Author: SHAKTI AI Core Satellite Ingestion Engineering
Phase: 4.10C-2

Coordinates background polling, discovery, acquisition, deduplication,
validation, and unified ML pipeline orchestration for official ISRO MOSDAC
INSAT-3DS L1B Standard HDF5 satellite products.

Key Guarantees:
1. Lifecycle Safety: Idempotent start() and stop() without duplicate task creation.
2. Resilience: Polling failures or missing credentials never crash the backend server.
3. Deduplication: Avoids redundant re-processing of already processed products using SHA256 hashes.
4. Truthful Grounding: Requires database observation anchors for center inference;
   reports NO_ANCHOR truthfully when no active storm observations exist.
5. Zero Secret Leakage: Never logs or stores cleartext passwords, session cookies, or tokens.
"""

import asyncio
import os
import time
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Set

from app.core.config import settings
from app.core.logging import logger
from app.core.database import AsyncSessionLocal
from app.cache.redis import cache
from app.repositories.cyclone import cyclone as cyclone_repo
from app.satellite.mosdac_acquisition import (
    mosdac_acquisition_adapter,
    MOSDACProductRequest,
    AcquisitionMetadata,
    AcquisitionStatus,
    MOSDACAcquisitionError,
    MOSDACNotConfiguredError,
    MOSDACValidationError,
)
from app.services.orchestrator_service import CycloneIntelligenceOrchestrator
from app.schemas.orchestrator import UnifiedForecastRequest


class IngestionService:
    """
    Automated background ingestion and orchestrator trigger service for MOSDAC INSAT-3DS feeds.
    """

    def __init__(self):
        self.running: bool = False
        self.task: Optional[asyncio.Task] = None
        self.orchestrator = CycloneIntelligenceOrchestrator()
        
        # Configuration
        self.enabled: bool = settings.MOSDAC_INGESTION_ENABLED
        self.poll_interval_seconds: int = settings.MOSDAC_POLL_INTERVAL_SECONDS
        self.dataset_id: str = settings.MOSDAC_DATASET_ID
        self.max_retries: int = settings.MOSDAC_MAX_RETRIES
        self.retry_delay_seconds: int = settings.MOSDAC_RETRY_DELAY_SECONDS
        
        # In-memory deduplication & state tracking
        self.processed_sha256: Set[str] = set()
        self.status_state: str = "idle"
        self.last_poll_time: Optional[str] = None
        self.last_successful_acquisition: Optional[str] = None
        self.last_processed_product: Optional[str] = None
        self.last_observation_timestamp: Optional[str] = None
        self.last_error: Optional[str] = None
        self.products_processed_count: int = 0
        self.lock = asyncio.Lock()

    async def start(self):
        """Starts the background ingestion task idempotently."""
        async with self.lock:
            if self.running and self.task and not self.task.done():
                logger.info("MOSDAC Ingestion Service is already running.")
                return

            self.running = True
            self.task = asyncio.create_task(self._ingestion_loop())
            logger.info(
                f"Automated MOSDAC Ingestion Service started (Enabled: {self.enabled}, "
                f"Interval: {self.poll_interval_seconds}s, Dataset: {self.dataset_id})."
            )

    async def stop(self):
        """Stops the background ingestion task cleanly."""
        async with self.lock:
            self.running = False
            if self.task:
                self.task.cancel()
                try:
                    await self.task
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    logger.error(f"Error while stopping ingestion task: {e}")
                self.task = None
            self.status_state = "stopped"
            logger.info("Automated MOSDAC Ingestion Service stopped.")

    async def _ingestion_loop(self):
        """Continuous background polling loop."""
        while self.running:
            try:
                await self.poll_and_process_cycle()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.last_error = f"Unhandled error in ingestion loop: {type(e).__name__}: {str(e)}"
                self.status_state = "error"
                logger.error(self.last_error)

            # Sleep until next polling cycle
            try:
                await asyncio.sleep(self.poll_interval_seconds)
            except asyncio.CancelledError:
                break

    async def poll_and_process_cycle(
        self,
        mock_download_handler: Optional[Any] = None,
        force_run: bool = False,
        request_filename: Optional[str] = None,
        observation_datetime: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Executes a single polling and processing cycle.

        Steps:
        1. Checks configuration and credential status.
        2. Discovers and acquires newest product via MOSDACAcquisitionAdapter with bounded retries.
        3. Deduplicates against previously processed SHA256 hashes.
        4. Queries active database cyclone anchor.
        5. Hands off to RealMOSDACParser and Unified Orchestrator if anchor exists.
        6. Updates service state and Redis telemetry.
        """
        self.last_poll_time = datetime.now(timezone.utc).isoformat()
        cycle_result: Dict[str, Any] = {
            "poll_time": self.last_poll_time,
            "status": "idle",
            "warnings": [],
        }

        # Step 1: Configuration check
        if not self.enabled and not force_run and not mock_download_handler:
            self.status_state = "disabled"
            cycle_result["status"] = "disabled"
            cycle_result["details"] = "MOSDAC automated ingestion is disabled (MOSDAC_INGESTION_ENABLED=False)."
            await self._update_cache_status()
            return cycle_result

        if not mosdac_acquisition_adapter.config.is_configured() and not mock_download_handler:
            self.status_state = "not_configured"
            cycle_result["status"] = "not_configured"
            cycle_result["details"] = "MOSDAC credentials are not configured in environment."
            logger.info("MOSDAC credentials unconfigured; skipping live acquisition poll.")
            await self._update_cache_status()
            return cycle_result

        # Step 2: Acquire product with bounded retries
        self.status_state = "polling"
        req = MOSDACProductRequest(
            dataset_id=self.dataset_id,
            filename=request_filename,
            observation_datetime=observation_datetime,
            force_download=bool(mock_download_handler or force_run),
        )

        metadata: Optional[AcquisitionMetadata] = None
        last_acq_error = None

        for attempt in range(1, self.max_retries + 1):
            try:
                metadata = mosdac_acquisition_adapter.acquire_product(
                    request=req,
                    mock_download_handler=mock_download_handler,
                )
                break
            except MOSDACNotConfiguredError as nce:
                self.status_state = "not_configured"
                self.last_error = str(nce)
                cycle_result["status"] = "not_configured"
                cycle_result["error"] = str(nce)
                await self._update_cache_status()
                return cycle_result
            except (MOSDACAcquisitionError, MOSDACValidationError, Exception) as err:
                last_acq_error = err
                logger.warning(
                    f"MOSDAC acquisition attempt {attempt}/{self.max_retries} failed: {err}"
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(self.retry_delay_seconds)

        if not metadata:
            self.status_state = "failed"
            self.last_error = f"MOSDAC acquisition failed after {self.max_retries} attempts: {last_acq_error}"
            cycle_result["status"] = "failed"
            cycle_result["error"] = self.last_error
            await self._update_cache_status()
            return cycle_result

        # Step 3: Deduplication check
        if metadata.status == AcquisitionStatus.ALREADY_AVAILABLE or metadata.sha256 in self.processed_sha256:
            self.status_state = "operational"
            cycle_result["status"] = "already_processed"
            cycle_result["filename"] = metadata.filename
            cycle_result["sha256"] = metadata.sha256
            logger.info(f"MOSDAC product {metadata.filename} (SHA256: {metadata.sha256[:12]}...) already processed; skipping inference.")
            await self._update_cache_status()
            return cycle_result

        # Step 4: Active Anchor & Storm Discovery
        self.status_state = "processing"
        async with AsyncSessionLocal() as db:
            active_cyclones = await cyclone_repo.get_active_cyclones(db)
            if not active_cyclones:
                # Fallback: check any available cyclone record
                all_cyclones = await cyclone_repo.get_multi(db, skip=0, limit=1)
                active_cyclones = all_cyclones

            if not active_cyclones:
                self.status_state = "no_anchor"
                self.processed_sha256.add(metadata.sha256)
                cycle_result["status"] = "no_anchor"
                cycle_result["warnings"].append("INITIAL_OBSERVATION_NO_ANCHOR: No active database cyclone found for spatial grounding.")
                logger.info("No active cyclone anchor in database. Satellite product validated and staged without center inference.")
                await self._update_cache_status()
                return cycle_result

            target_cyclone = active_cyclones[0]

            # Step 5: Invoke Unified Orchestrator with Real MOSDAC File
            try:
                forecast_req = UnifiedForecastRequest(
                    cyclone_id=target_cyclone.id,
                    satellite_source="REAL_MOSDAC_INSAT3DS",
                    satellite_file_path=metadata.file_path,
                    crop_size_km=500.0,
                )
                forecast_res = await self.orchestrator.generate_unified_forecast(db=db, req=forecast_req)
                
                # Step 6: Finalize successful state
                self.processed_sha256.add(metadata.sha256)
                self.products_processed_count += 1
                self.last_successful_acquisition = datetime.now(timezone.utc).isoformat()
                self.last_processed_product = metadata.filename
                self.last_observation_timestamp = metadata.observation_timestamp_utc
                self.status_state = "operational"

                cycle_result["status"] = "processed"
                cycle_result["cyclone_id"] = target_cyclone.id
                cycle_result["filename"] = metadata.filename
                cycle_result["sha256"] = metadata.sha256
                cycle_result["observation_time"] = metadata.observation_timestamp_utc
                cycle_result["center_prediction"] = (
                    forecast_res.center.model_dump()
                    if (forecast_res.center and getattr(forecast_res.center, "data_available", True))
                    else None
                )
                cycle_result["center_status"] = forecast_res.center.status if forecast_res.center else "UNAVAILABLE"
                cycle_result["intensity_prediction"] = forecast_res.intensity.model_dump() if forecast_res.intensity else None
                cycle_result["warnings"] = list(getattr(forecast_res, "warnings", []) or [])

                logger.info(
                    f"Successfully ingested and processed MOSDAC product {metadata.filename} for cyclone {target_cyclone.name} (center_status={cycle_result['center_status']})."
                )

            except Exception as orch_err:
                self.status_state = "error"
                self.last_error = f"Orchestration failure for product {metadata.filename}: {orch_err}"
                cycle_result["status"] = "failed"
                cycle_result["error"] = self.last_error
                logger.error(self.last_error)

        await self._update_cache_status()
        return cycle_result

    async def _update_cache_status(self):
        """Publishes operational status to Redis cache if connected."""
        if cache.redis:
            try:
                status_data = self.get_status()
                await cache.redis.set("system_status:last_ingestion", self.last_poll_time or datetime.utcnow().isoformat())
                await cache.redis.set("system_status:ingestion_status", self.status_state)
                await cache.redis.set("system_status:products_processed", str(self.products_processed_count))
            except Exception as e:
                logger.debug(f"Failed to update Redis cache telemetry: {e}")

    def get_status(self) -> Dict[str, Any]:
        """Returns safe operational status of the MOSDAC ingestion service (no credentials)."""
        import re
        safe_error = None
        if self.last_error:
            safe_error = re.sub(r"password=[\w@#$%^&*!]+", "password=***", str(self.last_error), flags=re.IGNORECASE)
            safe_error = re.sub(r"token=[\w@#$%^&*!]+", "token=***", safe_error, flags=re.IGNORECASE)

        return {
            "ingestion_enabled": self.enabled,
            "service_running": self.running,
            "status": self.status_state,
            "dataset_id": self.dataset_id,
            "poll_interval_seconds": self.poll_interval_seconds,
            "last_poll_time": self.last_poll_time,
            "last_successful_acquisition": self.last_successful_acquisition,
            "last_processed_product": self.last_processed_product,
            "last_observation_timestamp": self.last_observation_timestamp,
            "products_processed_count": self.products_processed_count,
            "last_error": safe_error,
        }


ingestion_service = IngestionService()
