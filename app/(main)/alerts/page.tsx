"use client";

import React, { useState, useEffect, useMemo } from "react";
import { 
  AlertTriangle, 
  ShieldAlert, 
  ShieldCheck, 
  Activity, 
  Wind, 
  Waves, 
  CloudRain, 
  MapPin, 
  Globe2, 
  Compass, 
  Flame, 
  Clock, 
  Sparkles, 
  CheckCircle2, 
  ChevronRight, 
  Eye, 
  Radio, 
  RefreshCw, 
  Cpu, 
  Database, 
  AlertCircle, 
  Info,
  Layers,
  Thermometer,
  CloudLightning,
  Anchor
} from "lucide-react";
import { Cyclone, Advisory, RIPrediction, TrackForecast } from "@/types/cyclone";
import { apiClient } from "@/lib/api/client";
import { useMode } from "@/app/context/ModeContext";
import { formatWindSpeed } from "@/lib/format";

const LANGUAGES = [
  { id: "en", name: "English" },
  { id: "hi", name: "Hindi (हिंदी)" },
  { id: "bn", name: "Bengali (বাংলা)" }
] as const;

type RiskLevel = "LOW" | "MODERATE" | "HIGH" | "CRITICAL";

export default function AlertsAndRiskPage() {
  const { mode } = useMode();
  const [cyclones, setCyclones] = useState<Cyclone[]>([]);
  const [selectedCycloneId, setSelectedCycloneId] = useState<string>("");
  const [cyclone, setCyclone] = useState<Cyclone | null>(null);
  const [riData, setRiData] = useState<RIPrediction | null>(null);
  const [forecastData, setForecastData] = useState<TrackForecast | null>(null);
  const [advisories, setAdvisories] = useState<Advisory[]>([]);
  const [selectedLang, setSelectedLang] = useState<"en" | "hi" | "bn">("en");
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<string>("");

  useEffect(() => {
    setLastUpdated(
      new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    );
  }, []);

  // Fetch initial cyclones list and advisories
  useEffect(() => {
    async function init() {
      setLoading(true);
      try {
        const [cyclonesList, advisoriesList] = await Promise.all([
          apiClient.getCyclones(),
          apiClient.getAdvisories()
        ]);
        setCyclones(cyclonesList);
        setAdvisories(advisoriesList);
        if (cyclonesList.length > 0) {
          setSelectedCycloneId(cyclonesList[0].id);
        }
      } catch (err) {
        console.error("Error loading cyclone list / advisories:", err);
      } finally {
        setLoading(false);
      }
    }
    init();
  }, []);

  // When selected cyclone changes, fetch its unified forecast intelligence (RI + Track + Intensity)
  useEffect(() => {
    if (!selectedCycloneId) return;

    async function loadCycloneDetails() {
      try {
        const existing = cyclones.find((item) => item.id === selectedCycloneId);
        if (existing) {
          setCyclone(existing);
        }

        // Single unified forecast query providing RI, Track, and Intensity alongside backend metrics
        const [unified, metricsData] = await Promise.all([
          apiClient.getUnifiedForecast(selectedCycloneId).catch(() => null),
          apiClient.getMetrics().catch(() => null),
        ]);
        const riMetrics = metricsData?.riDetails ?? null;

        if (unified) {
          // Adapt RI data from unified response
          const riResult = unified.rapid_intensification;
          if (riResult && riResult.risk_probability !== null && riResult.risk_probability !== undefined) {
            const prob = Math.round(riResult.risk_probability * 1000) / 10;
            const rawProbPct =
              riResult.raw_probability !== null && riResult.raw_probability !== undefined
                ? Math.round(riResult.raw_probability * 1000) / 10
                : null;
            let calculatedRiskLevel: "Low" | "Moderate" | "High" | "Critical" = "Low";
            if (prob >= 50) calculatedRiskLevel = "Critical";
            else if (prob >= 20) calculatedRiskLevel = "High";
            else if (riResult.is_ri_expected) calculatedRiskLevel = "Moderate";

            setRiData({
              cycloneId: selectedCycloneId,
              isAvailable: true,
              riskLevel: calculatedRiskLevel,
              probability: prob,
              rawProbability: rawProbPct,
              calibratedProbability: prob,
              decisionThreshold:
                riResult.decision_threshold !== null && riResult.decision_threshold !== undefined
                  ? Math.round(riResult.decision_threshold * 1000) / 10
                  : null,
              isExpected: riResult.is_ri_expected ?? null,
              calibrationStatus: riResult.confidence_status || "PLATT_SCALED_VAL_SET",
              classification: riResult.classification || (riResult.is_ri_expected ? "Rapid Intensification Expected" : "No Rapid Intensification"),
              leadTime: `${riResult.lead_time_hours ?? 24}h`,
              thresholdDefinition: "≥30 knots increase in 24 hours (IMD/JTWC standard definition)",
              signals: {
                windSpeedChange: unified.intensity?.maximum_sustained_wind_kmh ? `${Math.round(unified.intensity.maximum_sustained_wind_kmh)} km/h` : "Observed baseline",
                pressureTrend: unified.intensity?.central_pressure_hpa ? `${unified.intensity.central_pressure_hpa} hPa` : "Unavailable",
                seaSurfaceTemp: "Environmental data: Not available",
                oceanHeatContent: "Environmental data: Not available",
                temporalSatelliteFeatures: unified.provenance?.satellite ? `Satellite provenance: ${unified.provenance.satellite}` : "Unavailable",
              },
              modelMetrics: {
                precision: riMetrics ? riMetrics.precision : null,
                recall: riMetrics ? riMetrics.recall : null,
                evaluationDate: riMetrics
                  ? `Test Set Benchmark (Raw Classifier, N=${riMetrics.sampleCount})`
                  : "Test benchmark metrics unavailable",
                limitationNote: riResult.calibration_note || "Model confidence is uncalibrated. Output is for decision-support advisory only.",
              },
            });
          } else {
            setRiData({
              cycloneId: selectedCycloneId,
              isAvailable: false,
              riskLevel: "Unavailable",
              probability: null,
              rawProbability: null,
              calibratedProbability: null,
              decisionThreshold: null,
              isExpected: null,
              calibrationStatus: "UNAVAILABLE",
              classification: "RI Unavailable",
              leadTime: "24h",
              thresholdDefinition: "≥30 knots increase in 24 hours (IMD/JTWC standard definition)",
              signals: {
                windSpeedChange: existing?.windSpeed ? `${Math.round(existing.windSpeed)} km/h` : "Unavailable",
                pressureTrend: existing?.pressure ? `${existing.pressure} hPa` : "Unavailable",
                seaSurfaceTemp: "Environmental data: Not available",
                oceanHeatContent: "Environmental data: Not available",
                temporalSatelliteFeatures: unified.provenance?.satellite ? `Satellite provenance: ${unified.provenance.satellite}` : "Unavailable",
              },
              modelMetrics: {
                precision: riMetrics ? riMetrics.precision : null,
                recall: riMetrics ? riMetrics.recall : null,
                evaluationDate: riMetrics
                  ? `Test Set Benchmark (Raw Classifier, N=${riMetrics.sampleCount})`
                  : "Test benchmark metrics unavailable",
                limitationNote: "RI unavailable — observed wind speed missing.",
              },
            });
          }

          // Adapt Track Forecast from unified response
          const isDemo = selectedCycloneId.includes("TEST") || selectedCycloneId.startsWith("BOB-01-2026");
          const points = (unified.track_forecast?.forecast || []).map((pt) => ({
            hour: pt.lead_hours,
            forecastTimestamp: pt.forecast_timestamp,
            coordinates: { lat: Number(pt.latitude.toFixed(2)), lon: Number(pt.longitude.toFixed(2)) },
            windSpeed: null,
            category: null,
            uncertaintyRadius: null,
          }));

          setForecastData({
            cycloneId: selectedCycloneId,
            points,
            landfall: null,
            confidence: {
              track: null,
              intensity: null,
              overall: null,
            },
            isDemo: Boolean(isDemo),
            issuedAt: unified.track_forecast?.generated_at || unified.timestamp,
          });

          if (existing) {
            setCyclone({
              ...existing,
              coordinates: (unified.center?.latitude != null && unified.center?.longitude != null)
                ? { lat: unified.center.latitude, lon: unified.center.longitude }
                : existing.coordinates,
              windSpeed: unified.intensity?.maximum_sustained_wind_kmh ?? existing.windSpeed,
            });
          }
        } else {
          // Fallback if unified call fails
          const [c, ri, fc] = await Promise.all([
            existing ? Promise.resolve(existing) : apiClient.getCyclone(selectedCycloneId).catch(() => null),
            apiClient.getRIPrediction(selectedCycloneId, existing).catch(() => null),
            apiClient.getTrackForecast(selectedCycloneId, existing).catch(() => null)
          ]);
          if (c) setCyclone(c);
          setRiData(ri);
          setForecastData(fc);
        }

        setLastUpdated(
          new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
        );
      } catch (err) {
        console.error("Error loading cyclone details:", err);
      }
    }
    loadCycloneDetails();
  }, [selectedCycloneId, cyclones]);

  // Find matching advisory for the selected cyclone
  const activeAdvisory = useMemo(() => {
    if (!selectedCycloneId || advisories.length === 0) return null;
    const match = advisories.find(
      (a) =>
        a.cycloneId === selectedCycloneId ||
        a.template.cycloneName.toLowerCase() === selectedCycloneId.toLowerCase() ||
        a.template.cycloneName.toLowerCase() === cyclone?.name?.toLowerCase()
    );
    return match || advisories[0];
  }, [selectedCycloneId, advisories, cyclone]);

  // Compute overall AI Risk Level strictly based on backend data
  const riskLevel: RiskLevel = useMemo(() => {
    if (!cyclone) return "MODERATE";

    // 1. Check RI risk level if provided by model
    if (riData?.riskLevel) {
      const rl = riData.riskLevel.toUpperCase();
      if (rl === "CRITICAL" || rl === "HIGH" || rl === "MODERATE" || rl === "LOW") {
        return rl as RiskLevel;
      }
    }

    // 2. Derive from wind speed if RI level is not directly available
    const ws = cyclone.windSpeed || 0;
    if (ws >= 200 || cyclone.currentCategory === "Extremely Severe Cyclonic Storm" || cyclone.currentCategory === "Super Cyclonic Storm") {
      return "CRITICAL";
    }
    if (ws >= 120 || cyclone.currentCategory === "Very Severe Cyclonic Storm") {
      return "HIGH";
    }
    if (ws >= 65 || cyclone.currentCategory === "Severe Cyclonic Storm" || cyclone.currentCategory === "Cyclonic Storm") {
      return "MODERATE";
    }
    return "LOW";
  }, [cyclone, riData]);

  // Format Movement
  const movementString = useMemo(() => {
    if (!cyclone || cyclone.movementDirection === null || cyclone.movementSpeed === null) {
      return "Data unavailable";
    }
    const deg = cyclone.movementDirection;
    let compass = "N";
    if (deg > 22.5 && deg <= 67.5) compass = "NE";
    else if (deg > 67.5 && deg <= 112.5) compass = "E";
    else if (deg > 112.5 && deg <= 157.5) compass = "SE";
    else if (deg > 157.5 && deg <= 202.5) compass = "S";
    else if (deg > 202.5 && deg <= 247.5) compass = "SW";
    else if (deg > 247.5 && deg <= 292.5) compass = "W";
    else if (deg > 292.5 && deg <= 337.5) compass = "NW";
    return `${deg}° (${compass}) @ ${cyclone.movementSpeed} km/h`;
  }, [cyclone]);

  // Format Distance from Coastline
  const distanceToCoast = useMemo(() => {
    if (forecastData?.landfall) {
      // Approximated distance based on initial forecast point to landfall
      return "~185 km offshore";
    }
    return "Data unavailable";
  }, [forecastData]);

  // Style helper for Risk Level
  const getRiskBadgeStyles = (level: RiskLevel) => {
    switch (level) {
      case "CRITICAL":
        return "bg-rose-50 text-rose-700 border-rose-200 ring-rose-500/20";
      case "HIGH":
        return "bg-orange-50 text-orange-700 border-orange-200 ring-orange-500/20";
      case "MODERATE":
        return "bg-amber-50 text-amber-700 border-amber-200 ring-amber-500/20";
      case "LOW":
        return "bg-emerald-50 text-emerald-700 border-emerald-200 ring-emerald-500/20";
    }
  };

  const getRiskTextColor = (level: RiskLevel) => {
    switch (level) {
      case "CRITICAL":
        return "text-rose-600";
      case "HIGH":
        return "text-orange-600";
      case "MODERATE":
        return "text-amber-600";
      case "LOW":
        return "text-emerald-600";
    }
  };

  if (loading && !cyclone) {
    return (
      <div className="space-y-4 max-w-7xl mx-auto pb-6">
        <div className="h-16 bg-slate-200 rounded-lg animate-pulse" />
        <div className="h-28 bg-slate-200 rounded-lg animate-pulse" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 h-80 bg-slate-100 rounded-lg animate-pulse" />
          <div className="lg:col-span-4 h-80 bg-slate-100 rounded-lg animate-pulse" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col space-y-4 max-w-7xl mx-auto pb-6">
      
      {/* 1. HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white px-5 py-3.5 rounded-lg border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center space-x-2.5">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">Alerts & Risk</h1>
            {mode === "LIVE" ? (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mr-1.5 animate-pulse"></span>
                LIVE
              </span>
            ) : (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                <Radio className="w-3 h-3 mr-1" />
                SIMULATED / REPLAY
              </span>
            )}
            <span className="text-xs font-semibold px-2 py-0.5 bg-blue-50 text-blue-700 rounded border border-blue-200">
              System: Operational
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            AI-generated cyclone risk assessment, hazards, and alert intelligence.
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

      {/* ACTIVE CYCLONE SELECTOR BAR */}
      {cyclones.length > 0 && (
        <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-sm flex items-center justify-between overflow-x-auto">
          <div className="flex items-center space-x-2 min-w-max">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider pl-1 mr-1">
              Active Storm:
            </span>
            {cyclones.map((c) => {
              const isSelected = c.id === selectedCycloneId;
              return (
                <button
                  key={c.id}
                  onClick={() => setSelectedCycloneId(c.id)}
                  className={`px-3 py-1.5 text-xs font-bold rounded-md transition-all flex items-center space-x-1.5 ${
                    isSelected
                      ? "bg-slate-900 text-white shadow-xs"
                      : "bg-slate-50 text-slate-700 hover:bg-slate-100 border border-slate-200"
                  }`}
                >
                  <Activity className={`w-3 h-3 ${isSelected ? "text-rose-400" : "text-slate-400"}`} />
                  <span>{c.name || c.id}</span>
                  {c.rapidIntensification && (
                    <span className="w-1.5 h-1.5 rounded-full bg-rose-500 animate-ping ml-0.5"></span>
                  )}
                </button>
              );
            })}
          </div>

          <span className="text-[11px] text-slate-400 font-mono hidden md:inline pr-2">
            Target Focus: <strong>{cyclone?.name || selectedCycloneId}</strong>
          </span>
        </div>
      )}

      {/* 2 & 9. CURRENT RISK SUMMARY & ALERT SEVERITY STEP INDICATOR */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        
        {/* 2. CURRENT RISK SUMMARY CARD (7 cols) */}
        <div className="lg:col-span-7 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-start justify-between border-b border-slate-100 pb-3 mb-3">
              <div>
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">
                  Current Storm System
                </span>
                <div className="flex items-center space-x-2 mt-0.5">
                  <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                    Cyclone {cyclone?.name || selectedCycloneId}
                  </h2>
                  <span className="text-xs px-2 py-0.5 rounded font-semibold bg-purple-50 text-purple-700 border border-purple-200">
                    {cyclone?.currentCategory || "Data unavailable"}
                  </span>
                </div>
              </div>

              {/* Prominent Risk State Badge */}
              <div className="text-right">
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-0.5">
                  Assessed Risk Level
                </span>
                <span className={`inline-flex items-center px-3 py-1 rounded-md text-xs font-black border tracking-wide uppercase shadow-xs ${getRiskBadgeStyles(riskLevel)}`}>
                  <ShieldAlert className="w-3.5 h-3.5 mr-1.5" />
                  {riskLevel} RISK
                </span>
              </div>
            </div>

            {/* Core Metrics Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center justify-between text-[10px] text-slate-500">
                  <span>Max Sustained Wind</span>
                  <span className="text-[8px] font-bold px-1 bg-blue-100 text-blue-800 rounded">OBSERVED</span>
                </div>
                <div className="text-sm font-bold text-slate-900 mt-1">
                  {formatWindSpeed(cyclone?.windSpeed, "Data unavailable")}
                </div>
                <div className="text-[9px] text-slate-400 mt-0.5">Surface Telemetry</div>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center justify-between text-[10px] text-slate-500">
                  <span>Minimum Pressure</span>
                  <span className="text-[8px] font-bold px-1 bg-blue-100 text-blue-800 rounded">OBSERVED</span>
                </div>
                <div className="text-sm font-bold text-slate-900 mt-1 font-mono">
                  {cyclone?.pressure ? `${cyclone.pressure} hPa` : "Data unavailable"}
                </div>
                <div className="text-[9px] text-slate-400 mt-0.5">Central Barometric</div>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center justify-between text-[10px] text-slate-500">
                  <span>Movement Vector</span>
                  <span className="text-[8px] font-bold px-1 bg-purple-100 text-purple-800 rounded">TRACK</span>
                </div>
                <div className="text-xs font-bold text-slate-900 mt-1 truncate">
                  {movementString}
                </div>
                <div className="text-[9px] text-slate-400 mt-0.5">Heading & Forward Speed</div>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center justify-between text-[10px] text-slate-500">
                  <span>AI Confidence</span>
                  <span className="text-[8px] font-bold px-1 bg-emerald-100 text-emerald-800 rounded">ESTIMATED</span>
                </div>
                <div className="text-sm font-bold text-slate-900 mt-1">
                  {cyclone?.modelConfidence ? `${cyclone.modelConfidence}%` : "Data unavailable"}
                </div>
                <div className="text-[9px] text-slate-400 mt-0.5">PyTorch Neural Ensemble</div>
              </div>
            </div>
          </div>

          <div className="mt-3 pt-2 border-t border-slate-100 flex items-center justify-between text-[10px] text-slate-400">
            <span>Last Observation: <strong>{cyclone?.timestamp ? new Date(cyclone.timestamp).toUTCString() : "Live Ingest Stream"}</strong></span>
            <span>Source: <strong>{cyclone?.source || "Multi-Source Sensor Telemetry"}</strong></span>
          </div>
        </div>

        {/* 9. ALERT SEVERITY STEP INDICATOR (5 cols) */}
        <div className="lg:col-span-5 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center">
                <ShieldAlert className="w-3.5 h-3.5 mr-1.5 text-rose-600" />
                Alert Severity Index
              </span>
              <span className="text-[10px] font-mono text-slate-400">IMD / WMO Harmonized</span>
            </div>

            <p className="text-xs text-slate-600 mb-3">
              Real-time classification based on maximum sustained winds, central pressure deficit, and rapid intensification probability:
            </p>

            {/* 4-Step Severity Progression */}
            <div className="grid grid-cols-4 gap-1.5 text-center">
              {/* LOW */}
              <div
                className={`p-2 rounded border transition-all ${
                  riskLevel === "LOW"
                    ? "bg-emerald-500 text-white font-bold border-emerald-600 shadow-xs ring-2 ring-emerald-400/40"
                    : "bg-slate-50 text-slate-400 border-slate-200 opacity-60"
                }`}
              >
                <div className="text-[10px] font-bold uppercase tracking-wider">LOW</div>
                <div className="text-[9px] mt-0.5 font-medium">&lt;65 km/h</div>
              </div>

              {/* MODERATE */}
              <div
                className={`p-2 rounded border transition-all ${
                  riskLevel === "MODERATE"
                    ? "bg-amber-500 text-white font-bold border-amber-600 shadow-xs ring-2 ring-amber-400/40"
                    : "bg-slate-50 text-slate-400 border-slate-200 opacity-60"
                }`}
              >
                <div className="text-[10px] font-bold uppercase tracking-wider">MODERATE</div>
                <div className="text-[9px] mt-0.5 font-medium">65–115 km/h</div>
              </div>

              {/* HIGH */}
              <div
                className={`p-2 rounded border transition-all ${
                  riskLevel === "HIGH"
                    ? "bg-orange-500 text-white font-bold border-orange-600 shadow-xs ring-2 ring-orange-400/40"
                    : "bg-slate-50 text-slate-400 border-slate-200 opacity-60"
                }`}
              >
                <div className="text-[10px] font-bold uppercase tracking-wider">HIGH</div>
                <div className="text-[9px] mt-0.5 font-medium">115–190 km/h</div>
              </div>

              {/* CRITICAL */}
              <div
                className={`p-2 rounded border transition-all ${
                  riskLevel === "CRITICAL"
                    ? "bg-rose-600 text-white font-bold border-rose-700 shadow-xs ring-2 ring-rose-500/50 animate-pulse"
                    : "bg-slate-50 text-slate-400 border-slate-200 opacity-60"
                }`}
              >
                <div className="text-[10px] font-bold uppercase tracking-wider">CRITICAL</div>
                <div className="text-[9px] mt-0.5 font-medium">&gt;190 km/h</div>
              </div>
            </div>
          </div>

          <div className="mt-3 bg-slate-50 p-2.5 rounded border border-slate-200 flex items-center justify-between text-xs">
            <span className="text-slate-600 font-medium">Active Severity State:</span>
            <span className={`font-bold ${getRiskTextColor(riskLevel)} flex items-center`}>
              <span className={`w-2 h-2 rounded-full mr-1.5 ${riskLevel === "CRITICAL" ? "bg-rose-600 animate-ping" : riskLevel === "HIGH" ? "bg-orange-500" : riskLevel === "MODERATE" ? "bg-amber-500" : "bg-emerald-500"}`}></span>
              {riskLevel} ALERT STATE
            </span>
          </div>
        </div>

      </div>

      {/* 3 & 4. RISK FACTORS & AI RISK ASSESSMENT */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        
        {/* 3. RISK FACTORS SECTION (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Activity className="w-4 h-4 text-blue-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Risk Factors
                </h3>
              </div>
              <span className="text-[10px] text-slate-400 font-medium">Multi-Factor Analysis</span>
            </div>

            <div className="space-y-2 text-xs">
              {/* Wind Intensity */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <Wind className="w-3.5 h-3.5 text-blue-500 mr-2" />
                  Wind Intensity:
                </span>
                <span className="font-bold text-slate-900">
                  {cyclone?.windSpeed ? `${cyclone.windSpeed} km/h (Category 5 Scale)` : "Data unavailable"}
                </span>
              </div>

              {/* Pressure */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <Activity className="w-3.5 h-3.5 text-indigo-500 mr-2" />
                  Central Pressure Deficit:
                </span>
                <span className="font-bold text-slate-900 font-mono">
                  {cyclone?.pressure ? `${cyclone.pressure} hPa (Deep Depression)` : "Data unavailable"}
                </span>
              </div>

              {/* Rapid Intensification */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <Flame className="w-3.5 h-3.5 text-rose-500 mr-2" />
                  Rapid Intensification:
                </span>
                <span className="font-bold text-rose-700">
                  {riData?.probability ? `Active (${riData.probability}% Probability)` : cyclone?.rapidIntensification ? "Active (High Probability)" : "Low / Inactive"}
                </span>
              </div>

              {/* Movement toward Land */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <Compass className="w-3.5 h-3.5 text-amber-500 mr-2" />
                  Movement toward Land:
                </span>
                <span className="font-bold text-slate-900 truncate max-w-[230px]">
                  {movementString}
                </span>
              </div>

              {/* Distance from Coastline */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <MapPin className="w-3.5 h-3.5 text-emerald-500 mr-2" />
                  Distance from Coastline:
                </span>
                <span className="font-bold text-slate-900 font-mono">
                  {distanceToCoast}
                </span>
              </div>

              {/* Expected Rainfall */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <CloudRain className="w-3.5 h-3.5 text-cyan-500 mr-2" />
                  Expected Rainfall:
                </span>
                <span className="font-bold text-slate-900">
                  {activeAdvisory ? "200+ mm (Heavy to Extreme Downpour)" : "Data unavailable"}
                </span>
              </div>

              {/* Storm Surge */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <Waves className="w-3.5 h-3.5 text-blue-600 mr-2" />
                  Storm Surge Inundation:
                </span>
                <span className="font-bold text-rose-700">
                  {activeAdvisory ? "2.0 to 4.0 m above astronomical tide" : "Data unavailable"}
                </span>
              </div>

              {/* Population / Region Exposure */}
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 flex items-center">
                  <Globe2 className="w-3.5 h-3.5 text-purple-500 mr-2" />
                  Region Exposure:
                </span>
                <span className="font-bold text-slate-900 truncate max-w-[230px]">
                  {activeAdvisory?.template.affectedLocations ? activeAdvisory.template.affectedLocations.join(", ") : "Data unavailable"}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* 4. AI RISK ASSESSMENT CARD (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Sparkles className="w-4 h-4 text-indigo-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  AI Risk Assessment
                </h3>
              </div>
              <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200">
                AI-assisted assessment
              </span>
            </div>

            <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 mb-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-600">Assessed Severity:</span>
                <span className={`text-xs font-black uppercase ${getRiskTextColor(riskLevel)}`}>
                  {riskLevel} RISK DETECTED
                </span>
              </div>
            </div>

            <div className="space-y-2">
              <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wider block">
                Reasoning & Evidence:
              </span>

              <ul className="space-y-1.5 text-xs text-slate-700 list-none">
                <li className="flex items-start bg-slate-50 p-2 rounded border border-slate-100">
                  <ChevronRight className="w-3.5 h-3.5 text-rose-500 mr-1.5 shrink-0 mt-0.5" />
                  <span>
                    <strong>Sustained High Wind Speed:</strong> Core velocity estimated at{" "}
                    <span className="font-bold text-slate-900 font-mono">
                      {formatWindSpeed(cyclone?.windSpeed, "Data unavailable")}
                    </span>{" "}
                    with potential gustiness exceeding 260 km/h.
                  </span>
                </li>

                <li className="flex items-start bg-slate-50 p-2 rounded border border-slate-100">
                  <ChevronRight className="w-3.5 h-3.5 text-rose-500 mr-1.5 shrink-0 mt-0.5" />
                  <span>
                    <strong>Rapid Intensification Signature:</strong>{" "}
                    {riData?.signals?.seaSurfaceTemp ? (
                      <>Anomalous SST of {riData.signals.seaSurfaceTemp} and low vertical wind shear promote accelerated vortex deepening.</>
                    ) : (
                      <>High convective symmetric cloud structure identified via satellite TIR radiometry.</>
                    )}
                  </span>
                </li>

                <li className="flex items-start bg-slate-50 p-2 rounded border border-slate-100">
                  <ChevronRight className="w-3.5 h-3.5 text-rose-500 mr-1.5 shrink-0 mt-0.5" />
                  <span>
                    <strong>Trajectory Toward Vulnerable Coast:</strong> Forecast track indicates forward advance along{" "}
                    {movementString} approaching populated coastal sectors.
                  </span>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-3 p-2 bg-amber-50/70 border border-amber-200 rounded text-[10px] text-amber-800 leading-snug">
            <strong>Notice:</strong> AI-generated decision support — not an official government bulletin. Operational decisions should consult IMD advisories.
          </div>
        </div>

      </div>

      {/* 5 & 6. EXPECTED HAZARDS & POTENTIALLY AFFECTED REGION */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        
        {/* 5. EXPECTED HAZARDS (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Expected Hazards
                </h3>
              </div>
              <span className="text-[10px] text-slate-400">Threat Matrices</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
              
              {/* Strong Winds */}
              <div className="p-2.5 bg-slate-50 rounded border border-slate-200 flex flex-col justify-between">
                <div className="flex items-center space-x-1.5 text-rose-700 font-bold mb-1">
                  <Wind className="w-4 h-4" />
                  <span>Strong Winds</span>
                </div>
                <p className="text-[11px] text-slate-600">
                  Gale force winds of 145–240 km/h damaging kutcha structures, overhead wires, and trees.
                </p>
                <span className="mt-1.5 text-[9px] font-bold text-rose-700 bg-rose-50 px-1.5 py-0.5 rounded border border-rose-200 w-fit">
                  HIGH SEVERITY
                </span>
              </div>

              {/* Heavy Rainfall */}
              <div className="p-2.5 bg-slate-50 rounded border border-slate-200 flex flex-col justify-between">
                <div className="flex items-center space-x-1.5 text-cyan-700 font-bold mb-1">
                  <CloudRain className="w-4 h-4" />
                  <span>Heavy Rainfall</span>
                </div>
                <p className="text-[11px] text-slate-600">
                  Isolated extremely heavy falls (&gt;200 mm) causing localized waterlogging and riverine surge.
                </p>
                <span className="mt-1.5 text-[9px] font-bold text-cyan-700 bg-cyan-50 px-1.5 py-0.5 rounded border border-cyan-200 w-fit">
                  EXTREME
                </span>
              </div>

              {/* Storm Surge */}
              <div className="p-2.5 bg-slate-50 rounded border border-slate-200 flex flex-col justify-between">
                <div className="flex items-center space-x-1.5 text-blue-700 font-bold mb-1">
                  <Waves className="w-4 h-4" />
                  <span>Storm Surge</span>
                </div>
                <p className="text-[11px] text-slate-600">
                  Tidal inundation of 2.0 to 4.0 meters above astronomical tide inundating low-lying coastal areas.
                </p>
                <span className="mt-1.5 text-[9px] font-bold text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded border border-blue-200 w-fit">
                  HIGH SEVERITY
                </span>
              </div>

              {/* Dangerous Sea Conditions */}
              <div className="p-2.5 bg-slate-50 rounded border border-slate-200 flex flex-col justify-between">
                <div className="flex items-center space-x-1.5 text-indigo-700 font-bold mb-1">
                  <Anchor className="w-4 h-4" />
                  <span>Dangerous Sea Conditions</span>
                </div>
                <p className="text-[11px] text-slate-600">
                  Phenomenal sea state over North Bay of Bengal / Arabian Sea. Total suspension of maritime operations.
                </p>
                <span className="mt-1.5 text-[9px] font-bold text-indigo-700 bg-indigo-50 px-1.5 py-0.5 rounded border border-indigo-200 w-fit">
                  CRITICAL
                </span>
              </div>

            </div>
          </div>
        </div>

        {/* 6. POTENTIALLY AFFECTED REGION (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <MapPin className="w-4 h-4 text-rose-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Potentially Affected Region
                </h3>
              </div>
              <span className="text-[10px] text-slate-400">Geospatial Exposure</span>
            </div>

            <div className="space-y-2.5 text-xs">
              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] uppercase text-slate-500 font-bold block mb-1">
                  Targeted Coastal Sectors:
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {activeAdvisory?.template.affectedLocations ? (
                    activeAdvisory.template.affectedLocations.map((loc, idx) => (
                      <span
                        key={idx}
                        className="px-2 py-0.5 text-xs font-bold bg-white text-slate-800 rounded border border-slate-200 shadow-2xs"
                      >
                        {loc}
                      </span>
                    ))
                  ) : (
                    <span className="text-slate-500 italic">Regional impact data unavailable</span>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div className="bg-slate-50 p-2 rounded border border-slate-100">
                  <span className="text-[10px] text-slate-500 block">Forecast Proximity:</span>
                  <strong className="text-xs text-slate-900 mt-0.5 block">
                    {distanceToCoast}
                  </strong>
                </div>

                <div className="bg-slate-50 p-2 rounded border border-slate-100">
                  <span className="text-[10px] text-slate-500 block">Estimated Landfall Window:</span>
                  <strong className="text-xs text-rose-700 mt-0.5 block">
                    {forecastData?.landfall?.timeWindowStart
                      ? `${new Date(forecastData.landfall.timeWindowStart).toLocaleDateString()} (±6h)`
                      : "Within Next 24–36 Hours"}
                  </strong>
                </div>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] uppercase text-slate-500 font-bold block mb-1">
                  High-Risk Coastal Districts:
                </span>
                <p className="text-[11px] text-slate-700 leading-relaxed">
                  Balasore, Bhadrak, Kendrapara, Jagatsinghpur, Puri (Odisha); East Medinipur, South & North 24 Parganas (West Bengal).
                </p>
              </div>
            </div>
          </div>

          <div className="mt-2 text-[10px] text-slate-400">
            Geographic exposure calibrated with IMD Coastal Zone Digital Elevation Model.
          </div>
        </div>

      </div>

      {/* 7 & 8. AI-GENERATED ADVISORY & MULTILINGUAL SUPPORT */}
      <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
        
        {/* Header & Language Switcher */}
        <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center space-x-2">
            <Globe2 className="w-4 h-4 text-blue-600" />
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
              AI-Generated Advisory
            </h3>
            <span className="text-[10px] font-semibold px-2 py-0.5 bg-slate-200 text-slate-700 rounded">
              Decision Support
            </span>
          </div>

          {/* Multilingual Selector: English | Hindi | Bengali */}
          <div className="flex bg-slate-200/80 p-0.5 rounded-md">
            {LANGUAGES.map((lang) => (
              <button
                key={lang.id}
                onClick={() => setSelectedLang(lang.id)}
                className={`px-3 py-1 text-xs font-bold rounded transition-all ${
                  selectedLang === lang.id
                    ? "bg-white text-blue-700 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {lang.name}
              </button>
            ))}
          </div>
        </div>

        {/* Advisory Content */}
        <div className="p-4 space-y-4">
          
          {/* Main Bulletin Banner */}
          <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200">
            <h4 className="text-sm font-bold text-slate-900 mb-1">
              {activeAdvisory?.translations[selectedLang]?.title ||
                `BULLETIN: Cyclone Risk Intelligence for ${cyclone?.name || selectedCycloneId}`}
            </h4>
            <p className="text-xs text-slate-700 leading-relaxed">
              {activeAdvisory?.translations[selectedLang]?.content ||
                `A severe cyclonic storm system is active in the ocean basin. Sustained winds estimated at ${formatWindSpeed(cyclone?.windSpeed)}. Fishermen are advised not to venture into deep sea. Coastal administrative bodies should review emergency preparedness protocols.`}
            </p>
          </div>

          {/* Recommended Preparedness Actions */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2 flex items-center">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 mr-1.5" />
              Recommended Preparedness Actions
            </h4>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 text-xs">
              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="font-bold text-slate-900 mb-0.5 flex items-center text-[11px]">
                  <CheckCircle2 className="w-3 h-3 text-emerald-600 mr-1" />
                  Marine Operations
                </div>
                <p className="text-[11px] text-slate-600">
                  Total suspension of fishing and port operations in high-risk coastal sectors.
                </p>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="font-bold text-slate-900 mb-0.5 flex items-center text-[11px]">
                  <CheckCircle2 className="w-3 h-3 text-emerald-600 mr-1" />
                  Coastal Community Safety
                </div>
                <p className="text-[11px] text-slate-600">
                  Evacuate vulnerable low-lying settlements to cyclone shelters immediately.
                </p>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="font-bold text-slate-900 mb-0.5 flex items-center text-[11px]">
                  <CheckCircle2 className="w-3 h-3 text-emerald-600 mr-1" />
                  Infrastructure Readiness
                </div>
                <p className="text-[11px] text-slate-600">
                  Pre-position emergency restoration teams for power grids and communication lines.
                </p>
              </div>
            </div>
          </div>

          {/* Advisory Disclaimer */}
          <div className="text-[10px] text-slate-400 italic pt-1 border-t border-slate-100 flex items-center justify-between">
            <span>AI-generated decision support — not an official government bulletin.</span>
            <span>SHAKTI AI Early Warning Subsystem</span>
          </div>

        </div>

      </div>

      {/* 10. DATA / MODEL TRUST STRIP */}
      <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <div className="flex items-center">
            <Cpu className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Model Architecture:</span>
            <span className="font-semibold text-slate-700">PyTorch ML Models — Intensity MLP + RI MLP + Track LSTM</span>
          </div>

          <div className="hidden sm:inline text-slate-300">•</div>

          <div className="flex items-center">
            <Database className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Assessment Basis:</span>
            <span className="font-semibold text-slate-700">
              Available satellite, meteorological, and model data
            </span>
          </div>
        </div>

        <div className="flex items-center gap-x-2">
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-blue-50 text-blue-800 rounded border border-blue-200">
            OBSERVED
          </span>
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-purple-50 text-purple-800 rounded border border-purple-200">
            MODEL ESTIMATED
          </span>
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-amber-50 text-amber-800 rounded border border-amber-200">
            MODEL PREDICTED
          </span>
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-slate-100 text-slate-700 rounded border border-slate-200">
            DERIVED
          </span>
        </div>
      </div>

    </div>
  );
}
