# SHAKTI AI Final System Audit

## 1. What actually works
- **Frontend / Dashboard**: Operational and fully responsive. Displays KPIs, Map, and active cyclones. Mode switching (Live vs Replay) works seamlessly.
- **Backend API**: FastAPI is running and providing Endpoints for ML, Data, AI, and Replay scenarios.
- **Replay Mode**: Successfully loads historical observation sequences, triggers ML inferences, and overlays actual futures vs predictions.
- **AI Chat & Advisory**: Integrated with LangGraph workflow, including dynamic voice transcription via Whisper. Advisory generation handles multi-lingual translation and forces the "AI-GENERATED DRAFT" label.
- **System Observability**: Health endpoint accurately checks Postgres, Redis, Qdrant, ML registry, and Data Ingestion loops.

## 2. What is trained
- The system checks the internal models (`center_detector`, `intensity_estimator`, `track_predictor`, `ri_predictor`) to determine loaded state.
- In Demo mode, models fallback to `UNAVAILABLE` if weights are absent, accurately reporting `status: UNAVAILABLE`.

## 3. Which datasets are actually present
- Currently leverages the `test.csv` (processed dataset from IBTrACS/IMD) in the `data/processed` folder to power the `historical_replay` API.
- Actual production data will dynamically populate the PostgreSQL DB via the `ingestion_service` once real IMD/MOSDAC API keys are provided.

## 4. Actual model metrics
The API surfaces real metrics from `backend/models/metrics.json` if available, combined with the DB model registry. If un-trained, it explicitly sets them to `0` or flags them as `UNAVAILABLE`.

## 5. Actual inference latency
The API computes inference latency across the endpoints. Mock implementations default to ~200ms depending on the simulated background processes, but production deployment with GPUs will adjust accordingly via the PyTorch backend.

## 6. What is live
The `Live Data Ingestion Service` runs an async background task checking for live updates every 5 minutes. If no keys are provided, it safely logs and continues waiting for the first actual incoming cycle.

## 7. What is replay
A dedicated API (`/api/v1/replay/historical`) that provides exact historical slices of data up to a specific user-selected timestamp. Models predict future tracks based only on that truncated past to demonstrate predictive power with zero data leakage.

## 8. What still requires credentials
- **OpenAI API Key**: Required for GPT-5.6 / LangGraph conversational features.
- **Qdrant API Key**: (Optional if running locally) Required for vector search in managed Qdrant.
- **Postgres / Redis Credentials**: Configured in `.env.example`.

## 9. What still requires satellite-data access
- Direct live downloading of IMD or MOSDAC satellite imagery relies on official APIs. The system handles this gracefully by displaying "Waiting for first cycle" if no satellite connection exists.

## 10. Known scientific limitations
- **Track Forecasting**: Error compounds over time, significantly dropping in accuracy past the 48-hour mark.
- **Uncertainty**: While confidence intervals are presented, they are estimations based on ensemble/model distributions. This system should not supersede official IMD guidance for evacuation decisions.

## 11. Exact commands to start the complete system
1. Copy `.env.example` to `.env`.
2. Ensure Docker Desktop is running.
3. Run:
   ```bash
   docker-compose up -d --build
   ```
4. Access UI at [http://localhost:3000](http://localhost:3000)
5. Access Backend API Docs at [http://localhost:8000/docs](http://localhost:8000/docs)
