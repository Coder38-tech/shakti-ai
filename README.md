# 🌪️ SHAKTI AI - Cyclone Intelligence System (SIH Prototype)

SHAKTI AI is a comprehensive disaster management prototype developed for the Smart India Hackathon (SIH). It focuses on multi-source satellite fusion, rapid intensification detection, and operational advisory workflows to aid disaster management agencies in the Indian Ocean Region.

---

## 🎯 SIH Problem Statement Compliance Checklist

The following features have been implemented to satisfy the core requirements of the hackathon:

- [x] **Satellite Data Fusion**: Demonstrates fusion of INSAT-3D thermal infrared imagery and Scatterometer surface-wind data to improve confidence in center detection and intensity estimation.
- [x] **Cyclone Centre Identification**: Uses ML proxies to detect and plot the storm center based on satellite features, distinguishing between model-estimated vs observed values.
- [x] **Intensity Classification**: Classifies storms strictly adhering to the IMD (India Meteorological Department) categorization scale (e.g., Severe Cyclonic Storm, Super Cyclonic Storm).
- [x] **Rapid Intensification (RI) Risk**: Elevates RI to a first-class feature, tracking temporal pressure/wind trends to output a probability score and risk level (Low, Moderate, High, Critical) with dashboard alerting.
- [x] **Track Forecasting**: Generates a 48-hour forward track (12h/24h/36h/48h) with calculated uncertainty cones and landfall prediction (estimated time and affected coastal districts).
- [x] **Operational Workflow**: A complete, secure Role-Based Access Control (RBAC) workflow allowing Duty Officers to draft multi-lingual advisories (English, Hindi, Bengali) and Administrators to approve and issue them.
- [x] **Data Provenance**: Explicit tracking of data sources, latency, and "missing data" handling. The UI clearly differentiates between *Live*, *Historical Replay*, and *Simulated/Demo* data.

---

## 🏗️ Architecture & Stack

This project is a Next.js App Router application built for high performance and rapid iteration.

* **Frontend**: Next.js 15 (React 19), TailwindCSS, Lucide Icons, Leaflet (Mapping)
* **Authentication**: Edge-middleware secured HTTP-only JWTs using `jose`
* **Data Layer**: Robust fixture-driven API mimicking a production FastAPI/Postgres backend.
* **Hosting**: Designed for Vercel/Node edge deployments.

---

## 💻 Setup & Demo Instructions

### 1. Installation
Ensure you have Node.js 18+ installed.

```bash
git clone https://github.com/Harshit3018/SHAKTI-AI-Ai-based-cyclone-detector.git
cd SHAKTI-AI-Ai-based-cyclone-detector
npm install
```

### 2. Environment Variables
Copy `.env.example` to `.env.local`. The system uses securely configured environment variables for authentication to avoid hardcoded credentials in the client.

```bash
JWT_SECRET=super_secret_prototype_key_32_chars_minimum_here_123
DEMO_ADMIN_PASSWORD=admin
DEMO_MEMBER_PASSWORD=member
```

### 3. Run the Development Server
```bash
npm run dev
```
Navigate to `http://localhost:3000`.

### 4. Demo Flow
1. **Login**: Enter the passcode `admin` to log in as an Administrator (full access), or `member` to log in as a Duty Officer (restricted access).
2. **Dashboard**: View the active system alerts and map overview. Note the Rapid Intensification alert banner for active storms.
3. **Replay Mode**: Use the top-right header to switch from "Live" to "Historical Replay". Select a storm like AMPHAN to see historical tracking.
4. **Satellite Analysis**: Navigate to the Satellite page. Toggle off "Scatterometer" data to see how missing data degrades the model's confidence rating.
5. **Alerts & Advisories**: Go to Alerts. Try to draft an advisory. If logged in as an admin, approve and issue the advisory to see the simulated AP-CAP network delivery.

---

## ⚠️ Known Limitations & Disclaimers

**This is a hackathon prototype. It is NOT an operational disaster management tool.**

1. **Simulated Models**: The ML inference (Center Detection, Intensity, Track Forecasting) currently utilizes curated static fixtures and proxy algorithms to ensure demo stability. True PyTorch/TensorFlow execution is isolated in the `backend/` directory but the frontend consumes predictable demo payloads.
2. **Live Data**: "Live" mode uses static snapshots. Real-time integration with IMD APIs or satellite feeds is stubbed due to rate limits and API access restrictions.
3. **Delivery Mechanisms**: SMS, WhatsApp, and CAP broadcast mechanisms are purely visual simulations. No actual messages are dispatched.
4. **Usage**: Under no circumstances should this software be used for real-world life-safety or meteorological decision making.
