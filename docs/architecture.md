# SHAKTI AI Architecture

The system consists of independent layers communicating via REST APIs.

## Components
1. **Frontend**: Next.js 14 providing interactive visualizations of the cyclones and AI responses.
2. **Backend**: FastAPI. Routes traffic to ML models, PostgreSQL (cyclone observations), and AI pipeline.
3. **ML Pipeline**: PyTorch based modules. Loaded into memory on backend startup.
4. **AI Pipeline**: LangGraph orchestration with GPT models for contextual awareness and advisory generation.
