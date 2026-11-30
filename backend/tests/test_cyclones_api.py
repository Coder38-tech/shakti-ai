"""
Tests for /api/v1/cyclones endpoints and RepositoryCyclone async queries.
"""

from datetime import datetime, timedelta, timezone
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.main import app
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.repositories.cyclone import cyclone as cyclone_repo


@pytest.fixture
def cyclone_test_client(tmp_path):
    """Create an isolated SQLite DB and override FastAPI's get_db dependency."""
    import asyncio

    db_file = tmp_path / "test_cyclones.db"
    test_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def _create_tables():
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create_tables())

    async def override_get_db():
        async with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, TestSessionLocal, test_engine
    finally:
        app.dependency_overrides.pop(get_db, None)
        asyncio.run(test_engine.dispose())


def _seed_sample_cyclones(session_factory):
    import asyncio

    ids = {
        "active_multi": f"CYC-ACTIVE-{uuid.uuid4().hex[:8]}",
        "active_no_obs": f"CYC-NOOBS-{uuid.uuid4().hex[:8]}",
        "inactive_nullable": f"CYC-INACT-{uuid.uuid4().hex[:8]}",
    }

    async def _seed():
        async with session_factory() as db:
            base_ts = datetime(2026, 5, 10, 0, 0, tzinfo=timezone.utc)

            c1 = CycloneModel(
                id=ids["active_multi"],
                external_id="IMD-2026-01",
                name="SHAKTI-TEST-ALPHA",
                basin="Bay of Bengal",
                season=2026,
                source="IMD Best Track",
                current_category="Very Severe Cyclonic Storm",
                is_active=True,
                status="MONITORING",
            )
            c2 = CycloneModel(
                id=ids["active_no_obs"],
                name="SHAKTI-TEST-NOOBS",
                basin="Arabian Sea",
                season=2026,
                source="MOSDAC INSAT",
                current_category="Depression",
                is_active=True,
                status="MONITORING",
            )
            c3 = CycloneModel(
                id=ids["inactive_nullable"],
                name="SHAKTI-TEST-PAST",
                basin="Bay of Bengal",
                season=2025,
                source="NOAA IBTrACS",
                current_category="Cyclonic Storm",
                is_active=False,
                status="DISSIPATED",
            )
            db.add_all([c1, c2, c3])
            await db.flush()

            # Insert observations out of chronological order to verify timestamp sorting
            obs_old = CycloneObservationModel(
                cyclone_id=ids["active_multi"],
                timestamp=base_ts,
                latitude=12.0,
                longitude=84.0,
                maximum_wind=65.0,
                central_pressure=998.0,
                movement_direction=310.0,
                movement_speed=12.0,
                source="IMD",
            )
            obs_latest = CycloneObservationModel(
                cyclone_id=ids["active_multi"],
                timestamp=base_ts + timedelta(hours=12),
                latitude=14.2,
                longitude=83.1,
                maximum_wind=145.0,
                central_pressure=972.0,
                movement_direction=325.0,
                movement_speed=18.5,
                source="IMD",
            )
            obs_mid = CycloneObservationModel(
                cyclone_id=ids["active_multi"],
                timestamp=base_ts + timedelta(hours=6),
                latitude=13.1,
                longitude=83.6,
                maximum_wind=110.0,
                central_pressure=985.0,
                movement_direction=320.0,
                movement_speed=15.0,
                source="IMD",
            )
            # Inactive cyclone with nullable observation fields set to None
            obs_nullable = CycloneObservationModel(
                cyclone_id=ids["inactive_nullable"],
                timestamp=base_ts - timedelta(days=30),
                latitude=17.5,
                longitude=88.2,
                maximum_wind=85.0,
                central_pressure=None,
                movement_direction=None,
                movement_speed=None,
                source="IBTrACS",
            )
            db.add_all([obs_old, obs_latest, obs_mid, obs_nullable])
            await db.commit()

    asyncio.run(_seed())
    return ids


def test_get_cyclones_all_and_latest_observation(cyclone_test_client):
    client, session_factory, test_engine = cyclone_test_client
    ids = _seed_sample_cyclones(session_factory)

    query_count = 0

    @event.listens_for(test_engine.sync_engine, "before_cursor_execute")
    def _count_queries(conn, cursor, statement, parameters, context, executemany):
        nonlocal query_count
        query_count += 1

    try:
        response = client.get("/api/v1/cyclones/")
    finally:
        event.remove(test_engine.sync_engine, "before_cursor_execute", _count_queries)

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    # Verify no N+1 queries (1 cyclone query + 1 windowed latest-obs query)
    assert query_count <= 2

    by_id = {item["id"]: item for item in data}

    # Cyclone with multiple observations picks the chronologically latest (145.0, 14.2, 83.1)
    c1 = by_id[ids["active_multi"]]
    assert c1["name"] == "SHAKTI-TEST-ALPHA"
    assert c1["basin"] == "Bay of Bengal"
    assert c1["current_category"] == "Very Severe Cyclonic Storm"
    assert c1["is_active"] is True
    assert c1["source"] == "IMD Best Track"
    assert c1["status"] == "MONITORING"
    assert c1["season"] == 2026
    assert c1["external_id"] == "IMD-2026-01"
    assert c1["wind_speed"] == 145.0
    assert c1["pressure"] == 972.0
    assert c1["latitude"] == 14.2
    assert c1["longitude"] == 83.1
    assert c1["movement_direction"] == 325.0
    assert c1["movement_speed"] == 18.5
    assert c1["latest_observation_timestamp"] is not None
    assert c1["created_at"] is not None

    # Cyclone with no observations returns None safely
    c2 = by_id[ids["active_no_obs"]]
    assert c2["wind_speed"] is None
    assert c2["pressure"] is None
    assert c2["latitude"] is None
    assert c2["longitude"] is None
    assert c2["movement_direction"] is None
    assert c2["movement_speed"] is None
    assert c2["latest_observation_timestamp"] is None

    # Cyclone with nullable observation fields returns valid wind/coords and None for nullables
    c3 = by_id[ids["inactive_nullable"]]
    assert c3["is_active"] is False
    assert c3["wind_speed"] == 85.0
    assert c3["pressure"] is None
    assert c3["movement_direction"] is None
    assert c3["movement_speed"] is None


def test_get_cyclones_active_only_filter(cyclone_test_client):
    client, session_factory, _ = cyclone_test_client
    ids = _seed_sample_cyclones(session_factory)

    response = client.get("/api/v1/cyclones/?active_only=true")
    assert response.status_code == 200
    data = response.json()
    returned_ids = {item["id"] for item in data}

    assert ids["active_multi"] in returned_ids
    assert ids["active_no_obs"] in returned_ids
    assert ids["inactive_nullable"] not in returned_ids
    assert all(item["is_active"] is True for item in data)


def test_get_cyclone_by_id_and_no_observations(cyclone_test_client):
    client, session_factory, _ = cyclone_test_client
    ids = _seed_sample_cyclones(session_factory)

    res_multi = client.get(f"/api/v1/cyclones/{ids['active_multi']}")
    assert res_multi.status_code == 200
    body = res_multi.json()
    assert body["id"] == ids["active_multi"]
    assert body["wind_speed"] == 145.0
    assert body["pressure"] == 972.0

    res_no_obs = client.get(f"/api/v1/cyclones/{ids['active_no_obs']}")
    assert res_no_obs.status_code == 200
    body_no_obs = res_no_obs.json()
    assert body_no_obs["id"] == ids["active_no_obs"]
    assert body_no_obs["wind_speed"] is None
    assert body_no_obs["latitude"] is None
    assert body_no_obs["longitude"] is None


def test_get_cyclone_missing_and_invalid_id(cyclone_test_client):
    client, _, _ = cyclone_test_client

    res_missing = client.get("/api/v1/cyclones/does-not-exist-999")
    assert res_missing.status_code == 404
    assert "not found" in res_missing.json()["detail"].lower()

    res_invalid = client.get("/api/v1/cyclones/invalid%20id%21%40%23")
    assert res_invalid.status_code == 400
    assert "invalid cyclone id" in res_invalid.json()["detail"].lower()


def test_get_cyclones_empty_database_returns_empty_list(cyclone_test_client):
    client, _, _ = cyclone_test_client
    response = client.get("/api/v1/cyclones/")
    assert response.status_code == 200
    assert response.json() == []


def test_database_failure_returns_503_not_empty_list(monkeypatch):
    async def failing_list(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    async def failing_single(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(cyclone_repo, "get_cyclones_with_latest_observation", failing_list)
    monkeypatch.setattr(cyclone_repo, "get_with_latest_observation", failing_single)

    async def dummy_db():
        yield object()

    app.dependency_overrides[get_db] = dummy_db
    try:
        with TestClient(app) as client:
            res_list = client.get("/api/v1/cyclones/")
            assert res_list.status_code == 503
            assert "database error" in res_list.json()["detail"].lower()

            res_detail = client.get("/api/v1/cyclones/BOB-01-2026")
            assert res_detail.status_code == 503
            assert "database error" in res_detail.json()["detail"].lower()
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_ai_cyclone_data_node_constant_queries(cyclone_test_client, monkeypatch):
    """Verify AI cyclone_data_node loads active cyclones, latest obs, and total_observations without N+1."""
    import asyncio
    from app.ai import nodes as ai_nodes

    _, session_factory, test_engine = cyclone_test_client
    ids = _seed_sample_cyclones(session_factory)

    monkeypatch.setattr(ai_nodes, "AsyncSessionLocal", session_factory)

    query_count = 0

    @event.listens_for(test_engine.sync_engine, "before_cursor_execute")
    def _count_queries(conn, cursor, statement, parameters, context, executemany):
        nonlocal query_count
        query_count += 1

    state = {
        "user_input": "What is the status of active cyclones?",
        "detected_intent": "status_query",
        "cyclone_data": None,
        "ml_outputs": None,
        "retrieved_context": None,
        "reasoning_trace": None,
        "advisory_draft": None,
        "final_response": None,
        "errors": [],
    }
    try:
        updated_state = asyncio.run(ai_nodes.cyclone_data_node(state))
    finally:
        event.remove(test_engine.sync_engine, "before_cursor_execute", _count_queries)

    assert updated_state["errors"] == []
    cyclone_data = updated_state["cyclone_data"]
    assert cyclone_data["active_cyclone_count"] == 2
    by_id = {c["id"]: c for c in cyclone_data["cyclones"]}
    assert by_id[ids["active_multi"]]["total_observations"] == 3
    assert by_id[ids["active_multi"]]["latest_observation"]["maximum_wind_kmh"] == 145.0
    assert "latest_observation" not in by_id[ids["active_no_obs"]]
    # 1 cyclones + 1 latest_obs + 1 count + 1 model_registry = 4 constant queries regardless of cyclone count
    assert query_count <= 4


def test_ingestion_service_inactive_cyclone_fallback(cyclone_test_client, monkeypatch, tmp_path):
    """Verify IngestionService falls back to cyclone_repo.get_multi when no active cyclones exist."""
    import asyncio
    from app.services import ingestion_service as ing_mod
    from app.services.ingestion_service import IngestionService

    _, session_factory, _ = cyclone_test_client

    async def _seed_inactive_only():
        async with session_factory() as db:
            db.add(
                CycloneModel(
                    id="CYC-INACTIVE-ONLY",
                    name="INACTIVE-TEST",
                    basin="Bay of Bengal",
                    source="IMD",
                    current_category="CS",
                    is_active=False,
                    status="DISSIPATED",
                )
            )
            await db.commit()

    asyncio.run(_seed_inactive_only())
    monkeypatch.setattr(ing_mod, "AsyncSessionLocal", session_factory)

    srv = IngestionService()
    srv.max_retries = 1
    srv.retry_delay_seconds = 0.01

    # Mock acquisition & orchestrator so we isolate Step 4 repository fallback cleanly
    from app.satellite.mosdac_acquisition import AcquisitionMetadata, AcquisitionStatus, MOSDACAcquisitionConfig

    dummy_file = tmp_path / "3SIMG_TEST_FALLBACK.h5"
    dummy_file.write_bytes(b"test")

    monkeypatch.setattr(
        MOSDACAcquisitionConfig,
        "is_configured",
        lambda self: True,
    )
    monkeypatch.setattr(
        ing_mod.mosdac_acquisition_adapter,
        "acquire_product",
        lambda **kwargs: AcquisitionMetadata(
            filename="3SIMG_TEST_FALLBACK.h5",
            file_path=str(dummy_file),
            sha256="a" * 64,
            size_bytes=4,
            acquired_at_utc="2026-09-25T23:30:05Z",
            status=AcquisitionStatus.DOWNLOADED,
            observation_timestamp_utc="2026-09-25T23:30:00Z",
        ),
    )

    called_ids = []

    async def fake_forecast(db, req):
        called_ids.append(req.cyclone_id)
        class _DummyRes:
            center = None
            intensity = None
        return _DummyRes()

    monkeypatch.setattr(srv.orchestrator, "generate_unified_forecast", fake_forecast)

    res = asyncio.run(srv.poll_and_process_cycle(force_run=True))
    assert res["status"] == "processed"
    assert res["cyclone_id"] == "CYC-INACTIVE-ONLY"
    assert called_ids == ["CYC-INACTIVE-ONLY"]
