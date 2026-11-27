"use client";

import React, { useEffect, useState } from "react";
import { 
  Database, 
  RefreshCw, 
  CheckCircle2, 
  AlertTriangle, 
  Clock, 
  ExternalLink, 
  Layers, 
  Radio, 
  Cpu, 
  ArrowRight, 
  Globe2, 
  Satellite, 
  Wind, 
  ShieldCheck, 
  Lock,
  FileText
} from "lucide-react";
import { useMode } from "@/app/context/ModeContext";

interface DataSource {
  name: string;
  organization: string;
  type: string;
  role: "BEST TRACK" | "SATELLITE" | "REANALYSIS" | "FORECAST" | "HISTORICAL" | "WARNING";
  status: "ACTIVE" | "DEGRADED" | "OFFLINE" | "NOT CONFIGURED";
  lastSync: string;
  purpose: string;
  url: string;
}

const DATA_SOURCES: DataSource[] = [
  {
    name: "IMD Best Track",
    organization: "India Meteorological Department",
    type: "Cyclone / Best Track Data",
    role: "BEST TRACK",
    status: "ACTIVE",
    lastSync: "15 min ago",
    purpose: "Official historical and observed cyclone track, center fix, and intensity parameters over North Indian Ocean.",
    url: "https://mausam.imd.gov.in/",
  },
  {
    name: "INSAT / MOSDAC",
    organization: "ISRO / MOSDAC",
    type: "Satellite Imagery & Scatterometer",
    role: "SATELLITE",
    status: "DEGRADED",
    lastSync: "Awaiting Government API Handshake",
    purpose: "Multi-spectral INSAT-3D/3DR TIR1/VIS imagery and OceanSat-3 surface wind vectors for multi-source neural fusion.",
    url: "https://www.mosdac.gov.in/",
  },
  {
    name: "ERA5 Reanalysis",
    organization: "ECMWF / Copernicus",
    type: "Atmospheric Reanalysis",
    role: "REANALYSIS",
    status: "ACTIVE",
    lastSync: "Scheduled Daily Batch",
    purpose: "Hourly environmental and atmospheric variables (SST, wind shear, relative humidity, OHC) for AI feature extractors.",
    url: "https://cds.climate.copernicus.eu/",
  },
  {
    name: "GFS Model Data",
    organization: "NOAA / NCEP",
    type: "Numerical Weather Prediction",
    role: "FORECAST",
    status: "ACTIVE",
    lastSync: "6-hourly Cycle",
    purpose: "Global forecast steering flow fields and thermodynamic boundary inputs used by trajectory prediction networks.",
    url: "https://www.nco.ncep.noaa.gov/pmb/products/gfs/",
  },
  {
    name: "NOAA IBTrACS",
    organization: "NOAA / NCEI",
    type: "Global Cyclone Best Track",
    role: "HISTORICAL",
    status: "ACTIVE",
    lastSync: "Archive Synchronized",
    purpose: "Global standardized tropical cyclone best-track repository for offline model training, validation, and historical benchmarking.",
    url: "https://www.ncei.noaa.gov/products/international-best-track-archive",
  },
  {
    name: "JTWC Warnings",
    organization: "Joint Typhoon Warning Center",
    type: "Tropical Cyclone Warning / Track Data",
    role: "WARNING",
    status: "ACTIVE",
    lastSync: "30 min ago",
    purpose: "Operational advisory bulletins and Dvorak technique satellite intensity estimates for secondary cross-validation.",
    url: "https://www.metoc.navy.mil/jtwc/jtwc.html",
  },
];

export default function DataSourcesPage() {
  const { mode } = useMode();
  const [sources, setSources] = useState<DataSource[]>(DATA_SOURCES);
  const [lastUpdated, setLastUpdated] = useState<string>("");

  useEffect(() => {
    setLastUpdated(
      new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    );
  }, []);

  const getStatusBadge = (status: DataSource["status"]) => {
    switch (status) {
      case "ACTIVE":
        return (
          <span className="inline-flex items-center text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3 h-3 mr-1 text-emerald-600" /> ACTIVE
          </span>
        );
      case "DEGRADED":
        return (
          <span className="inline-flex items-center text-[10px] font-bold px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">
            <AlertTriangle className="w-3 h-3 mr-1 text-amber-600" /> DEGRADED
          </span>
        );
      case "NOT CONFIGURED":
        return (
          <span className="inline-flex items-center text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
            <Lock className="w-3 h-3 mr-1 text-slate-500" /> NOT CONFIGURED
          </span>
        );
      case "OFFLINE":
        return (
          <span className="inline-flex items-center text-[10px] font-bold px-2 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200">
            OFFLINE
          </span>
        );
    }
  };

  const getRoleBadge = (role: DataSource["role"]) => {
    switch (role) {
      case "SATELLITE":
        return "bg-blue-50 text-blue-700 border-blue-200";
      case "BEST TRACK":
        return "bg-purple-50 text-purple-700 border-purple-200";
      case "REANALYSIS":
        return "bg-indigo-50 text-indigo-700 border-indigo-200";
      case "FORECAST":
        return "bg-emerald-50 text-emerald-700 border-emerald-200";
      case "HISTORICAL":
        return "bg-slate-100 text-slate-700 border-slate-200";
      case "WARNING":
        return "bg-amber-50 text-amber-700 border-amber-200";
    }
  };

  const activeCount = sources.filter((s) => s.status === "ACTIVE").length;

  return (
    <div className="flex flex-col space-y-4 max-w-7xl mx-auto pb-6">
      
      {/* 1. HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white px-5 py-3.5 rounded-lg border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center space-x-2.5">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">Data Sources</h1>
            {mode === "LIVE" ? (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mr-1.5 animate-pulse"></span>
                LIVE
              </span>
            ) : (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                <Radio className="w-3 h-3 mr-1" />
                SIMULATED INGEST
              </span>
            )}
            <span className="text-xs font-semibold px-2 py-0.5 bg-blue-50 text-blue-700 rounded border border-blue-200">
              System: Operational
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Multi-source satellite, meteorological, and cyclone datasets powering SHAKTI AI.
          </p>
        </div>

        <div className="flex items-center space-x-3 text-xs">
          <div className="flex items-center text-slate-600 bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
            <Clock className="w-3.5 h-3.5 text-slate-400 mr-1.5" />
            <span className="text-slate-400 mr-1 font-medium">Last Updated:</span>
            <span className="font-semibold text-slate-800">{lastUpdated || "Real-time"}</span>
          </div>
        </div>
      </div>

      {/* 2. DATA SOURCE OVERVIEW */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm">
          <div className="flex items-center text-slate-500 mb-1 text-xs">
            <Database className="w-3.5 h-3.5 mr-1.5 text-blue-600" />
            <span className="font-medium uppercase tracking-wider text-[10px]">Total Sources</span>
          </div>
          <div className="text-xl font-bold text-slate-900">{sources.length}</div>
          <div className="text-[10px] text-slate-400 mt-0.5">Multi-source architecture</div>
        </div>

        <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm">
          <div className="flex items-center text-slate-500 mb-1 text-xs">
            <CheckCircle2 className="w-3.5 h-3.5 mr-1.5 text-emerald-600" />
            <span className="font-medium uppercase tracking-wider text-[10px]">Active Sources</span>
          </div>
          <div className="text-xl font-bold text-emerald-700">{activeCount} / {sources.length}</div>
          <div className="text-[10px] text-slate-400 mt-0.5">Connected pipelines</div>
        </div>

        <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm">
          <div className="flex items-center text-slate-500 mb-1 text-xs">
            <Layers className="w-3.5 h-3.5 mr-1.5 text-purple-600" />
            <span className="font-medium uppercase tracking-wider text-[10px]">Data Types</span>
          </div>
          <div className="text-xl font-bold text-slate-900">4 Categories</div>
          <div className="text-[10px] text-slate-400 mt-0.5">Satellite, Track, Reanalysis, NWP</div>
        </div>

        <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm">
          <div className="flex items-center text-slate-500 mb-1 text-xs">
            <RefreshCw className="w-3.5 h-3.5 mr-1.5 text-indigo-600" />
            <span className="font-medium uppercase tracking-wider text-[10px]">Last Synchronization</span>
          </div>
          <div className="text-xs font-bold text-slate-900 mt-1">Operational Sync</div>
          <div className="text-[10px] text-slate-400 mt-0.5">Continuous buffer ingest</div>
        </div>
      </div>

      {/* 5. DATA FLOW PIPELINE (System Architecture) */}
      <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
        <div className="flex items-center justify-between mb-2.5 pb-1.5 border-b border-slate-100">
          <div className="flex items-center space-x-2">
            <Cpu className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
              SHAKTI AI Data Pipeline
            </h3>
          </div>
          <span className="text-[10px] font-semibold px-2 py-0.5 bg-slate-100 text-slate-700 rounded border border-slate-200">
            System Architecture
          </span>
        </div>

        {/* Conceptual Multi-Source Pipeline Flow */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-xs">
          <div className="bg-slate-50 p-2.5 rounded border border-slate-200 flex flex-col justify-between">
            <div>
              <span className="text-[9px] font-bold text-blue-700 block">STAGE 1</span>
              <strong className="text-slate-900 text-xs block mt-0.5">DATA SOURCES</strong>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              INSAT, IMD Track, ERA5, GFS
            </p>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-200 flex flex-col justify-between">
            <div>
              <span className="text-[9px] font-bold text-indigo-700 block">STAGE 2</span>
              <strong className="text-slate-900 text-xs block mt-0.5">DATA INGESTION</strong>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              API, FTP & File Stream Buffer
            </p>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-200 flex flex-col justify-between">
            <div>
              <span className="text-[9px] font-bold text-purple-700 block">STAGE 3</span>
              <strong className="text-slate-900 text-xs block mt-0.5">PREPROCESSING</strong>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              Radiance Calib & Geo-referencing
            </p>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-200 flex flex-col justify-between">
            <div>
              <span className="text-[9px] font-bold text-amber-700 block">STAGE 4</span>
              <strong className="text-slate-900 text-xs block mt-0.5">MULTI-SOURCE FUSION</strong>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              Late Fusion Attention Layer
            </p>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-200 flex flex-col justify-between">
            <div>
              <span className="text-[9px] font-bold text-rose-700 block">STAGE 5</span>
              <strong className="text-slate-900 text-xs block mt-0.5">AI / ML MODELS</strong>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              Deep CNN, Bi-LSTM & RI Classifier
            </p>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-200 flex flex-col justify-between">
            <div>
              <span className="text-[9px] font-bold text-emerald-700 block">STAGE 6</span>
              <strong className="text-slate-900 text-xs block mt-0.5">CYCLONE INTELLIGENCE</strong>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              Fix, Intensity, Track & Risk Alerts
            </p>
          </div>
        </div>
      </div>

      {/* 6. SATELLITE DATA INTEGRATION READY SECTION */}
      <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
        <div className="flex items-center justify-between mb-2.5 pb-1.5 border-b border-slate-100">
          <div className="flex items-center space-x-2">
            <Satellite className="w-4 h-4 text-blue-600" />
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
              Satellite Data
            </h3>
          </div>
          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
            API Access Not Configured
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <span className="text-[10px] text-slate-500 block">Satellite Source</span>
            <strong className="text-slate-900 text-xs block mt-0.5">
              ISRO / MOSDAC (INSAT-3D & OceanSat-3)
            </strong>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <span className="text-[10px] text-slate-500 block">Data Products</span>
            <strong className="text-slate-900 text-xs block mt-0.5">
              Multi-spectral TIR1 (10.8µm) & Scatterometer Winds
            </strong>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <span className="text-[10px] text-slate-500 block">Connection Status</span>
            <strong className="text-amber-800 text-xs block mt-0.5">
              Government/MOSDAC API access not configured
            </strong>
          </div>
        </div>

        <div className="mt-2.5 p-2 bg-slate-50 rounded border border-slate-200 text-[11px] text-slate-600">
          <span className="font-semibold text-slate-800">Integration Architecture:</span> Interface and backend processing pipeline are pre-architected for authenticated government MOSDAC API ingestion upon production deployment. Credentials remain securely isolated on backend.
        </div>
      </div>

      {/* 3 & 4. SOURCE CARDS (6 Existing Sources) */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center">
            <Database className="w-3.5 h-3.5 mr-1.5 text-blue-600" />
            Configured Ingestion Sources ({sources.length})
          </span>
          <span className="text-[10px] text-slate-400 font-mono">
            Ground Truth & Reanalysis Repository
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {sources.map((src) => (
            <div
              key={src.name}
              className="bg-white rounded-lg border border-slate-200 shadow-sm p-3.5 flex flex-col justify-between hover:border-slate-300 transition-colors"
            >
              <div>
                {/* Card Top: Name, Status & Role Badge */}
                <div className="flex items-start justify-between gap-2 mb-2 pb-1.5 border-b border-slate-100">
                  <div>
                    <h3 className="font-bold text-slate-900 text-xs">{src.name}</h3>
                    <div className="text-[10px] text-slate-500 font-medium truncate max-w-[170px] mt-0.5">
                      {src.organization}
                    </div>
                  </div>

                  <div className="flex flex-col items-end space-y-1 shrink-0">
                    {getStatusBadge(src.status)}
                    <span className={`text-[9px] font-bold px-1.5 py-0.2 rounded border uppercase tracking-wider ${getRoleBadge(src.role)}`}>
                      {src.role}
                    </span>
                  </div>
                </div>

                {/* Purpose */}
                <p className="text-[11px] text-slate-600 leading-snug mb-2.5">
                  {src.purpose}
                </p>

                {/* Metadata List */}
                <div className="space-y-1 bg-slate-50 p-2 rounded border border-slate-100 text-[10px]">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Data Type:</span>
                    <span className="font-semibold text-slate-800 truncate max-w-[150px]">{src.type}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Last Sync:</span>
                    <span className="font-mono text-slate-700">{src.lastSync}</span>
                  </div>
                </div>
              </div>

              {/* 8. Source Link (Visually Secondary) */}
              <div className="mt-3 pt-2 border-t border-slate-100 flex items-center justify-between text-[10px]">
                <span className="text-slate-400">Authority Domain</span>
                <a
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center text-slate-600 hover:text-blue-600 transition-colors font-semibold"
                >
                  <span>View Source</span>
                  <ExternalLink className="w-2.5 h-2.5 ml-1" />
                </a>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 9. DATA TRUST / PROVENANCE STRIP */}
      <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <div className="flex items-center">
            <Database className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Data Provenance:</span>
            <span className="font-semibold text-slate-700">
              SHAKTI AI combines multiple observational, historical, satellite, reanalysis, and forecast datasets.
            </span>
          </div>
        </div>

        <div className="flex items-center gap-x-1.5 shrink-0">
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-blue-50 text-blue-800 rounded border border-blue-200">
            OBSERVED
          </span>
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-slate-100 text-slate-700 rounded border border-slate-200">
            HISTORICAL
          </span>
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-indigo-50 text-indigo-800 rounded border border-indigo-200">
            REANALYSIS
          </span>
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-emerald-50 text-emerald-800 rounded border border-emerald-200">
            FORECAST
          </span>
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-purple-50 text-purple-800 rounded border border-purple-200">
            MODEL-DERIVED
          </span>
        </div>
      </div>

    </div>
  );
}
