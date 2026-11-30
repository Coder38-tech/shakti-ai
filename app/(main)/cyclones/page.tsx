"use client";

import { useEffect, useState, useMemo } from "react";
import Link from "next/link";
import { apiClient } from "@/lib/api/client";
import { useMode } from "@/app/context/ModeContext";
import { Cyclone, IngestionTelemetry, ModelMetrics, RIPrediction, TrackForecast, UnifiedForecastResponse } from "@/types/cyclone";
import { formatWindSpeed } from "@/lib/format";
import { MapView } from "@/components/maps/MapView";
import { CycloneTrendChart } from "@/components/charts/CycloneTrendChart";
import {
  Wind,
  MapPin,
  Gauge,
  Clock,
  TrendingUp,
  AlertTriangle,
  ShieldCheck,
  Activity,
  BrainCircuit,
  Database,
  ArrowRight,
  Layers,
  Compass,
  Radio,
  History,
  CheckCircle2,
  AlertOctagon,
  ChevronRight,
  Thermometer,
  Waves
} from "lucide-react";

const CATEGORY_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  "Depression": { bg: "bg-emerald-50", text: "text-emerald-700", border: "border-emerald-200" },
  "Deep Depression": { bg: "bg-teal-50", text: "text-teal-700", border: "border-teal-200" },
  "Cyclonic Storm": { bg: "bg-yellow-50", text: "text-yellow-800", border: "border-yellow-200" },
  "Severe Cyclonic Storm": { bg: "bg-orange-50", text: "text-orange-800", border: "border-orange-200" },
  "Very Severe Cyclonic Storm": { bg: "bg-rose-50", text: "text-rose-800", border: "border-rose-200" },
  "Extremely Severe Cyclonic Storm": { bg: "bg-rose-100", text: "text-rose-900", border: "border-rose-300" },
  "Super Cyclonic Storm": { bg: "bg-purple-100", text: "text-purple-900", border: "border-purple-300" },
};

function getCompassDirection(deg: number | null): string {
  if (deg === null || deg === undefined) return 'Unavailable';
  const directions = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
  const index = Math.round(((deg % 360) / 22.5)) % 16;
  return directions[index];
}

export default function CycloneIntelligencePage() {
  const [cyclones, setCyclones] = useState<Cyclone[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Cyclone | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null);
  const [ingestionTelemetry, setIngestionTelemetry] = useState<IngestionTelemetry | null>(null);
  const [unifiedForecast, setUnifiedForecast] = useState<UnifiedForecastResponse | null>(null);
  const [riPrediction, setRiPrediction] = useState<RIPrediction | null>(null);
  const [trackForecast, setTrackForecast] = useState<TrackForecast | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');

  const { mode } = useMode();

  useEffect(() => {
    setLastUpdated(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
  }, []);

  useEffect(() => {
    async function load() {
      setLoadError(null);
      try {
        const [data, metricsData, telemetry] = await Promise.all([
          apiClient.getCyclones(),
          apiClient.getMetrics().catch(() => null),
          apiClient.getIngestionTelemetry().catch(() => null),
        ]);
        setCyclones(data);
        setIngestionTelemetry(telemetry);
        setMetrics(metricsData);
        if (data.length > 0) {
          setSelected(data[0]);
          await fetchUnifiedIntelligence(data[0].id, data[0], telemetry, metricsData);
        }
        setLastUpdated(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
      } catch (e: unknown) {
        console.error("Failed to load cyclones:", e);
        setLoadError(e instanceof Error ? e.message : "Failed to load cyclones from backend.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  async function fetchUnifiedIntelligence(
    id: string,
    baseCyclone?: Cyclone | null,
    telemetryOverride?: IngestionTelemetry | null,
    metricsOverride?: ModelMetrics | null
  ) {
    try {
      const unified = await apiClient.getUnifiedForecast(id);
      setUnifiedForecast(unified);

      const activeTelemetry = telemetryOverride ?? ingestionTelemetry;
      const activeRiMetrics = (metricsOverride ?? metrics)?.riDetails ?? null;
      const riResult = unified.rapid_intensification;

      if (!riResult || riResult.risk_probability === null || riResult.risk_probability === undefined) {
        const riReason =
          (unified.warnings || []).find((w) => w.toLowerCase().includes('ri')) ||
          unified.provenance?.rapid_intensification ||
          'RI prediction unavailable — observed wind speed missing.';
        setRiPrediction({
          cycloneId: id,
          isAvailable: false,
          unavailableReason: riReason,
          riskLevel: 'Unavailable',
          probability: null,
          rawProbability: null,
          calibratedProbability: null,
          decisionThreshold: null,
          isExpected: null,
          calibrationStatus: 'UNAVAILABLE',
          classification: 'RI Unavailable',
          leadTime: '24h',
          thresholdDefinition: '≥30 knots increase in 24 hours (IMD/JTWC standard definition)',
          signals: {
            windSpeedChange: baseCyclone?.windSpeed ? `${Math.round(baseCyclone.windSpeed)} km/h (Current Obs)` : 'Unavailable',
            pressureTrend: baseCyclone?.pressure ? `${baseCyclone.pressure} hPa (Current Obs)` : 'Unavailable',
            seaSurfaceTemp: 'Environmental data: Not available',
            oceanHeatContent: 'Environmental data: Not available',
            temporalSatelliteFeatures: activeTelemetry
              ? `Ingestion: ${activeTelemetry.operational_status}${activeTelemetry.last_processed_product ? ` (${activeTelemetry.last_processed_product})` : ''}`
              : 'Satellite telemetry unavailable',
          },
          modelMetrics: {
            precision: activeRiMetrics ? activeRiMetrics.precision : null,
            recall: activeRiMetrics ? activeRiMetrics.recall : null,
            evaluationDate: activeRiMetrics
              ? `Test Set Benchmark (Raw Classifier, N=${activeRiMetrics.sampleCount})`
              : 'Test benchmark metrics unavailable',
            limitationNote: riReason,
          },
        });
      } else {
        const calProbPct = Math.round(riResult.risk_probability * 1000) / 10;
        const rawProbPct =
          riResult.raw_probability !== null && riResult.raw_probability !== undefined
            ? Math.round(riResult.raw_probability * 1000) / 10
            : null;
        let riskLevel: 'Low' | 'Moderate' | 'High' | 'Critical' = 'Low';
        if (calProbPct >= 50) riskLevel = 'Critical';
        else if (calProbPct >= 20) riskLevel = 'High';
        else if (riResult.is_ri_expected) riskLevel = 'Moderate';

        setRiPrediction({
          cycloneId: id,
          isAvailable: true,
          unavailableReason: null,
          riskLevel,
          probability: calProbPct,
          rawProbability: rawProbPct,
          calibratedProbability: calProbPct,
          decisionThreshold:
            riResult.decision_threshold !== null && riResult.decision_threshold !== undefined
              ? Math.round(riResult.decision_threshold * 1000) / 10
              : null,
          isExpected: riResult.is_ri_expected ?? null,
          calibrationStatus: riResult.confidence_status || 'PLATT_SCALED_VAL_SET',
          classification:
            riResult.classification ||
            (riResult.is_ri_expected ? 'Rapid Intensification Expected' : 'No Rapid Intensification'),
          leadTime: `${riResult.lead_time_hours ?? 24}h`,
          thresholdDefinition: '≥30 knots increase in 24 hours (IMD/JTWC standard definition)',
          signals: {
            windSpeedChange:
              unified.intensity?.maximum_sustained_wind_kmh !== null &&
                unified.intensity?.maximum_sustained_wind_kmh !== undefined
                ? `${Math.round(unified.intensity.maximum_sustained_wind_kmh)} km/h (Model)`
                : (baseCyclone?.windSpeed ? `${Math.round(baseCyclone.windSpeed)} km/h (Obs)` : 'Unavailable'),
            pressureTrend: baseCyclone?.pressure ? `${baseCyclone.pressure} hPa (Current Obs)` : 'Unavailable',
            seaSurfaceTemp: 'Environmental data: Not available',
            oceanHeatContent: 'Environmental data: Not available',
            temporalSatelliteFeatures: activeTelemetry
              ? `Ingestion: ${activeTelemetry.operational_status}${activeTelemetry.last_processed_product ? ` (${activeTelemetry.last_processed_product})` : ''}`
              : 'Satellite telemetry unavailable',
          },
          modelMetrics: {
            precision: activeRiMetrics ? activeRiMetrics.precision : null,
            recall: activeRiMetrics ? activeRiMetrics.recall : null,
            evaluationDate: activeRiMetrics
              ? `Test Set Benchmark (Raw Classifier, N=${activeRiMetrics.sampleCount})`
              : 'Test benchmark metrics unavailable',
            limitationNote: riResult.calibration_note || 'Model confidence is uncalibrated.',
          },
        });
      }

      const isDemo = id.includes('TEST') || id.startsWith('BOB-01-2026') || (baseCyclone?.name && baseCyclone.name.includes('TEST'));
      const points = (unified.track_forecast?.forecast || []).map((pt) => ({
        hour: pt.lead_hours,
        forecastTimestamp: pt.forecast_timestamp,
        coordinates: { lat: Number(pt.latitude.toFixed(2)), lon: Number(pt.longitude.toFixed(2)) },
        windSpeed: null,
        category: null,
        uncertaintyRadius: null,
      }));

      setTrackForecast({
        cycloneId: id,
        points,
        landfall: null,
        confidence: {
          track: null,
          intensity: null,
          overall: null,
        },
        baseTimestamp: unified.track_forecast?.base_timestamp || null,
        provenance: unified.provenance?.track_forecast || 'UNAVAILABLE',
        warnings: unified.warnings || [],
        unavailableReason:
          points.length === 0
            ? (unified.warnings || []).find((w) => w.toLowerCase().includes('track')) ||
            'Track forecast unavailable — insufficient valid observations.'
            : null,
        isDemo: Boolean(isDemo),
        issuedAt: unified.track_forecast?.generated_at || unified.timestamp,
      });
    } catch (e) {
      console.error("Failed to fetch unified forecast:", e);
      setUnifiedForecast(null);
      setRiPrediction(null);
      setTrackForecast(null);
    }
  }

  const handleSelect = async (c: Cyclone) => {
    setSelected(c);
    await fetchUnifiedIntelligence(c.id, c);
  };

  // Derive real historical observed points (if any) and verified predicted track from backend
  const { historicalTrack, predictedTrack } = useMemo(() => {
    if (!selected || !selected.coordinates) return { historicalTrack: [], predictedTrack: [] };

    const { lat, lon } = selected.coordinates;

    // Only display historical track if actual past observations exist (otherwise empty to not fabricate past track)
    const history: [number, number][] = [];

    // Real forward track from backend Track Prediction API (+3h to +48h)
    let future: [number, number][] = [];
    if (trackForecast && trackForecast.points && trackForecast.points.length > 0) {
      future = [
        [lat, lon],
        ...trackForecast.points.map(p => [p.coordinates.lat, p.coordinates.lon] as [number, number])
      ];
    } else {
      future = [[lat, lon]];
    }

    return { historicalTrack: history, predictedTrack: future };
  }, [selected, trackForecast]);

  const categoryStyle = selected?.currentCategory && CATEGORY_COLORS[selected.currentCategory]
    ? CATEGORY_COLORS[selected.currentCategory]
    : { bg: "bg-slate-100", text: "text-slate-800", border: "border-slate-200" };

  const isRiHighRisk = useMemo(() => {
    if (!riPrediction || riPrediction.isAvailable === false) return false;
    return riPrediction.riskLevel === 'High' || riPrediction.riskLevel === 'Critical';
  }, [riPrediction]);

  if (loading) {
    return (
      <div className="space-y-4 max-w-7xl mx-auto">
        <div className="h-14 bg-slate-200 rounded-lg animate-pulse" />
        <div className="h-20 bg-slate-200 rounded-lg animate-pulse" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-6 h-96 bg-slate-100 rounded-lg animate-pulse" />
          <div className="lg:col-span-6 h-96 bg-slate-100 rounded-lg animate-pulse" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col space-y-4 max-w-7xl mx-auto pb-6">

      {/* 1. PAGE HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white px-5 py-3.5 rounded-lg border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center space-x-2.5">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">Cyclone Intelligence</h1>
            {mode === 'LIVE' ? (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mr-1.5 animate-pulse"></span>
                LIVE
              </span>
            ) : (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                <History className="w-3 h-3 mr-1" />
                REPLAY
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            AI-powered analysis of detected tropical cyclone systems
          </p>
        </div>

        <div className="flex items-center space-x-3 text-xs">
          <div className="flex items-center text-slate-600 bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
            <Clock className="w-3.5 h-3.5 text-slate-400 mr-1.5" />
            <span className="text-slate-400 mr-1 font-medium">Analysis Time:</span>
            <span className="font-semibold text-slate-800">{lastUpdated || 'Real-time'}</span>
          </div>
        </div>
      </div>

      {/* 2. CYCLONE SELECTOR (Compact horizontal selection tabs) */}
      <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-sm">
        <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-2 px-1">
          Select Tracked Cyclone System ({cyclones.length})
        </div>
        <div className="flex items-center space-x-2.5 overflow-x-auto pb-1 scrollbar-thin">
          {cyclones.map((c) => {
            const isSelected = selected?.id === c.id;
            return (
              <button
                key={c.id}
                onClick={() => handleSelect(c)}
                className={`shrink-0 text-left p-2.5 rounded-md border transition-all min-w-[200px] flex items-center justify-between ${isSelected
                  ? "bg-blue-50/90 border-blue-600 shadow-xs ring-1 ring-blue-600/20"
                  : "bg-slate-50 border-slate-200 hover:bg-slate-100/80 hover:border-slate-300"
                  }`}
              >
                <div>
                  <div className="flex items-center space-x-1.5">
                    <Wind className={`w-3.5 h-3.5 ${isSelected ? 'text-blue-600' : 'text-slate-500'}`} />
                    <span className="text-xs font-bold text-slate-900">{c.name || c.id}</span>
                  </div>
                  <div className="text-[11px] font-medium text-slate-600 mt-0.5">
                    {formatWindSpeed(c.windSpeed, '--')}
                  </div>
                </div>

                <div className="flex flex-col items-end">
                  {isRiHighRisk ? (
                    <span className="px-1.5 py-0.5 text-[10px] font-bold rounded bg-rose-100 text-rose-800 border border-rose-200">
                      HIGH RISK
                    </span>
                  ) : (
                    <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
                      NOMINAL
                    </span>
                  )}
                  <span className="text-[9px] text-slate-400 mt-1 uppercase">
                    {c.modelConfidence ? `${c.modelConfidence}% AI` : 'Uncalibrated'}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {selected ? (
        <>
          {/* 3 & 4. PRIMARY CYCLONE INTELLIGENCE CARD (50%) + CYCLONE MAP / TRACK VIEW (50%) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">

            {/* PRIMARY CYCLONE INTELLIGENCE CARD (approx 45-50% width) */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between overflow-hidden">
              {/* Card Header */}
              <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between shrink-0">
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="text-lg font-bold text-slate-900">{selected.name || selected.id}</h2>
                    <span className="text-xs text-slate-400 font-mono">({selected.id})</span>
                  </div>
                  <span className={`inline-block mt-1 px-2 py-0.5 text-[11px] font-bold rounded border ${categoryStyle.bg} ${categoryStyle.text} ${categoryStyle.border}`}>
                    {selected.currentCategory || 'Cyclonic Storm'}
                  </span>
                </div>

                <div className="text-right">
                  <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 bg-amber-100 text-amber-800 border border-amber-200 rounded">
                    {selected.isDemo ? 'TEST / DEMO (DB Seed)' : 'Operational Feed'}
                  </span>
                </div>
              </div>

              {/* Card Body with explicit Data Provenance Demarcation */}
              <div className="p-4 space-y-3.5 flex-1 flex flex-col justify-between">

                {/* 2x3 Grid of Primary Metrics with Provenance Tags */}
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                  {/* Metric 1: Center Coordinates */}
                  <div className="bg-slate-50 p-2.5 rounded border border-slate-100 flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] text-slate-500 font-medium">Center Fix</span>
                      <span className="text-[9px] font-bold px-1 bg-blue-100 text-blue-800 rounded">
                        {unifiedForecast?.center?.source === 'MODEL_PREDICTED_ANCHORED'
                          ? 'ANCHORED MODEL'
                          : unifiedForecast?.center?.status === 'SATELLITE_UNAVAILABLE'
                            ? 'SATELLITE UNAVAILABLE'
                            : unifiedForecast?.center?.source === 'FALLBACK_NO_ANCHOR'
                              ? 'NO PRIOR ANCHOR'
                              : 'OBSERVED'}
                      </span>
                    </div>
                    <div className="text-xs font-bold text-slate-900 font-mono">
                      {unifiedForecast?.center?.latitude !== null && unifiedForecast?.center?.latitude !== undefined && unifiedForecast?.center?.longitude !== null && unifiedForecast?.center?.longitude !== undefined
                        ? `${unifiedForecast.center.latitude.toFixed(2)}°N, ${unifiedForecast.center.longitude.toFixed(2)}°E`
                        : (selected.coordinates ? `${selected.coordinates.lat.toFixed(2)}°N, ${selected.coordinates.lon.toFixed(2)}°E` : 'Unavailable')}
                    </div>
                    <span className="text-[9px] text-slate-400 mt-0.5">
                      {unifiedForecast?.provenance?.center || (unifiedForecast?.center?.source === 'MODEL_PREDICTED_ANCHORED' ? 'Model Predicted (Anchored)' : 'Database Observation')}
                    </span>
                  </div>

                  {/* Metric 2: AI Detection Confidence */}
                  <div className="bg-slate-50 p-2.5 rounded border border-slate-100 flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] text-slate-500 font-medium">AI Confidence</span>
                      <span className="text-[9px] font-bold px-1 bg-slate-200 text-slate-700 rounded">MODEL</span>
                    </div>
                    <div className="text-xs font-bold text-slate-700 mt-1">
                      {selected.modelConfidence !== null ? `${selected.modelConfidence}%` : 'Unavailable'}
                    </div>
                    <span className="text-[9px] text-slate-400 mt-0.5">Uncalibrated Confidence</span>
                  </div>

                  {/* Metric 3: Current Intensity */}
                  <div className="bg-slate-50 p-2.5 rounded border border-slate-100 flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] text-slate-500 font-medium">Intensity</span>
                      <span className="text-[9px] font-bold px-1 bg-purple-100 text-purple-800 rounded">
                        {unifiedForecast?.provenance?.intensity || 'ESTIMATED'}
                      </span>
                    </div>
                    <div className="text-sm font-bold text-slate-900">
                      {formatWindSpeed(unifiedForecast?.intensity?.maximum_sustained_wind_kmh || selected.windSpeed, '--')}
                    </div>
                    <span className="text-[9px] text-slate-400 mt-0.5">Max Sustained Wind</span>
                  </div>

                  {/* Metric 4: Central Pressure */}
                  <div className="bg-slate-50 p-2.5 rounded border border-slate-100 flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] text-slate-500 font-medium">Pressure</span>
                      <span className="text-[9px] font-bold px-1 bg-slate-200 text-slate-700 rounded">OBSERVED</span>
                    </div>
                    <div className="text-sm font-bold text-slate-900 font-mono">
                      {unifiedForecast?.intensity?.central_pressure_hpa || selected.pressure !== null ? `${unifiedForecast?.intensity?.central_pressure_hpa || selected.pressure} hPa` : 'Unavailable'}
                    </div>
                    <span className="text-[9px] text-slate-400 mt-0.5">Barometric Minimum</span>
                  </div>

                  {/* Metric 5: Movement Vector */}
                  <div className="bg-slate-50 p-2.5 rounded border border-slate-100 flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] text-slate-500 font-medium">Movement</span>
                      <span className="text-[9px] font-bold px-1 bg-amber-100 text-amber-800 rounded">DERIVED</span>
                    </div>
                    <div className="text-xs font-bold text-slate-900 truncate">
                      {selected.movementSpeed !== null && selected.movementDirection !== null
                        ? `${getCompassDirection(selected.movementDirection)} • ${selected.movementSpeed} km/h`
                        : 'Unavailable'}
                    </div>
                    <span className="text-[9px] text-slate-400 mt-0.5">Forward Vector</span>
                  </div>

                  {/* Metric 6: Observation Timestamp */}
                  <div className="bg-slate-50 p-2.5 rounded border border-slate-100 flex flex-col justify-between">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] text-slate-500 font-medium">Observed Time</span>
                      <span className="text-[9px] font-bold px-1 bg-slate-200 text-slate-700 rounded">OBSERVED</span>
                    </div>
                    <div className="text-[11px] font-semibold text-slate-800 truncate">
                      {new Date(selected.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                    <span className="text-[9px] text-slate-400 mt-0.5">{new Date(selected.timestamp).toLocaleDateString()}</span>
                  </div>
                </div>

                {/* Audit & Provenance Strip */}
                <div className="p-2.5 bg-slate-50 rounded border border-slate-200 text-[11px] space-y-1">
                  <div className="flex justify-between items-center text-slate-600">
                    <span className="font-medium text-slate-500">Data Provenance:</span>
                    <span className="font-semibold text-slate-800">
                      {unifiedForecast ? `Unified Intelligence (${Object.entries(unifiedForecast.provenance || {}).map(([k, v]) => `${k}:${v}`).join(', ') || 'Active'})` : (selected.source || 'Database Record')}
                    </span>
                  </div>
                  <div className="flex justify-between items-center text-slate-600">
                    <span className="font-medium text-slate-500">Ingestion Status:</span>
                    <span className="font-semibold text-slate-800">
                      {ingestionTelemetry
                        ? `${ingestionTelemetry.operational_status}${ingestionTelemetry.last_processed_product ? ` (${ingestionTelemetry.last_processed_product})` : ''}`
                        : 'Telemetry Unavailable'}
                    </span>
                  </div>
                </div>

              </div>

              {/* Primary Action Buttons */}
              <div className="p-3 bg-slate-50 border-t border-slate-200 flex items-center gap-2 shrink-0">
                <Link
                  href="/track-forecast"
                  className="flex-1 py-2 px-3 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded shadow-sm transition-colors flex items-center justify-center space-x-1.5"
                >
                  <span>View Track Forecast</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
                <Link
                  href="/satellite-analysis"
                  className="py-2 px-3 bg-white hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded border border-slate-300 shadow-sm transition-colors flex items-center justify-center space-x-1.5"
                >
                  <Layers className="w-3.5 h-3.5 text-slate-500" />
                  <span>Satellite Analysis</span>
                </Link>
              </div>
            </div>

            {/* CYCLONE MAP / TRACK VIEW (approx 50-55% width) */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col overflow-hidden h-[420px] lg:h-auto min-h-[380px]">
              <div className="px-3.5 py-2 bg-slate-900 text-white flex items-center justify-between border-b border-slate-800 shrink-0">
                <div className="flex items-center space-x-2">
                  <MapPin className="w-3.5 h-3.5 text-blue-400" />
                  <span className="text-xs font-bold tracking-wide uppercase">Cyclone Track & Center Map</span>
                </div>
                <span className="text-[10px] text-slate-400 font-mono">
                  {selected.coordinates ? `${selected.coordinates.lat.toFixed(1)}°N, ${selected.coordinates.lon.toFixed(1)}°E` : ''}
                </span>
              </div>

              <div className="flex-1 relative w-full h-full bg-slate-100 min-h-0">
                <MapView
                  cyclones={[selected]}
                  center={selected.coordinates ? [selected.coordinates.lat, selected.coordinates.lon] : [15.0, 85.0]}
                  zoom={6}
                  historicalTrack={historicalTrack}
                  predictedTrack={predictedTrack}
                />

                {/* Map Legend Overlay */}
                <div className="absolute bottom-2.5 left-2.5 bg-white/95 backdrop-blur-sm border border-slate-200 rounded p-2 shadow-sm z-[400] text-[10px] space-y-1">
                  <div className="font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-0.5">
                    Track Legend
                  </div>
                  <div className="flex items-center space-x-1.5 text-slate-700">
                    <span className="w-2 h-2 rounded-full bg-red-600 inline-block"></span>
                    <span>Observed Center</span>
                  </div>
                  <div className="flex items-center space-x-1.5 text-slate-700">
                    <span className="w-3.5 h-0.5 bg-indigo-600 inline-block border-t border-dashed"></span>
                    <span>AI Predicted Track (+48h)</span>
                  </div>
                </div>
              </div>
            </div>

          </div>

          {/* 5 & 6. AI DETECTION & CLASSIFICATION (50%) + INTENSITY TREND ANALYSIS (50%) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">

            {/* 5. AI Detection & Classification */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm p-4 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
                  <div className="flex items-center space-x-2">
                    <BrainCircuit className="w-4 h-4 text-indigo-600" />
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                      AI Detection & Classification
                    </h3>
                  </div>
                  <span className="text-[10px] font-bold px-1.5 py-0.5 bg-indigo-50 text-indigo-700 rounded border border-indigo-200">
                    Neural Output
                  </span>
                </div>

                <div className="space-y-2.5 text-xs">
                  <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                    <span className="text-slate-500 font-medium">Detection Fix Status:</span>
                    <span className="font-bold text-emerald-700 flex items-center">
                      <CheckCircle2 className="w-3.5 h-3.5 mr-1 text-emerald-600" />
                      {unifiedForecast?.center?.source === 'MODEL_PREDICTED_ANCHORED'
                        ? 'Model Predicted (Anchored Overpass)'
                        : unifiedForecast?.center?.source === 'FALLBACK_NO_ANCHOR'
                          ? 'Initial Fix (No Prior Anchor)'
                          : 'Database Record (Active)'}
                    </span>
                  </div>

                  <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                    <span className="text-slate-500 font-medium">Model Classification:</span>
                    <span className="font-bold text-slate-900">{unifiedForecast?.intensity?.classification || selected.currentCategory || 'Very Severe Cyclonic Storm'}</span>
                  </div>

                  <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                    <span className="text-slate-500 font-medium">Estimated Center:</span>
                    <span className="font-mono font-bold text-slate-900">
                      {unifiedForecast?.center?.latitude !== null && unifiedForecast?.center?.latitude !== undefined && unifiedForecast?.center?.longitude !== null && unifiedForecast?.center?.longitude !== undefined
                        ? `${unifiedForecast.center.latitude.toFixed(2)}°N, ${unifiedForecast.center.longitude.toFixed(2)}°E`
                        : (selected.coordinates ? `${selected.coordinates.lat.toFixed(2)}°N, ${selected.coordinates.lon.toFixed(2)}°E` : 'Unavailable')}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500">Estimated Wind</div>
                      <div className="text-sm font-bold text-slate-900 mt-0.5">{formatWindSpeed(unifiedForecast?.intensity?.maximum_sustained_wind_kmh || selected.windSpeed, '--')}</div>
                    </div>
                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500">Central Pressure</div>
                      <div className="text-sm font-bold text-slate-900 mt-0.5 font-mono">{unifiedForecast?.intensity?.central_pressure_hpa || selected.pressure ? `${unifiedForecast?.intensity?.central_pressure_hpa || selected.pressure} hPa` : '--'}</div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="mt-3 pt-2 border-t border-slate-100 text-[11px] text-slate-500 flex justify-between items-center">
                <span>Validation metrics: <strong className="text-slate-700">Not available (Offline evaluation pending)</strong></span>
              </div>
            </div>

            {/* 6. Intensity Trend Analysis Chart */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm p-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-2">
                <div className="flex items-center space-x-2">
                  <TrendingUp className="w-4 h-4 text-blue-600" />
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                    Intensity Trend Analysis
                  </h3>
                </div>
                <span className="text-[10px] text-slate-400">Database telemetry series</span>
              </div>

              {/* Chart Component */}
              <div className="w-full">
                <CycloneTrendChart cyclone={selected} />
              </div>
            </div>

          </div>

          {/* 7 & 8. KEY ENVIRONMENTAL SIGNALS (50%) + RAPID INTENSIFICATION STATUS (50%) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">

            {/* 7. Key Environmental Signals */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm p-4 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
                  <div className="flex items-center space-x-2">
                    <Activity className="w-4 h-4 text-emerald-600" />
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                      Key Environmental Signals
                    </h3>
                  </div>
                  <span className="text-[10px] text-slate-400">Precursor Ingestion</span>
                </div>

                <div className="space-y-2 text-xs">
                  <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                    <span className="text-slate-500 font-medium">Sea Surface Temp (SST):</span>
                    <span className="text-slate-600 font-medium italic">
                      Environmental data: Not available
                    </span>
                  </div>

                  <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                    <span className="text-slate-500 font-medium">Ocean Heat Content (OHC):</span>
                    <span className="text-slate-600 font-medium italic">
                      Environmental data: Not available
                    </span>
                  </div>

                  <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                    <span className="text-slate-500 font-medium">Central Pressure:</span>
                    <span className="font-bold text-slate-900">
                      {selected.pressure ? `${selected.pressure} hPa (Current Obs)` : 'Not available'}
                    </span>
                  </div>

                  <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                    <span className="text-slate-500 font-medium">Max Sustained Wind:</span>
                    <span className="font-bold text-slate-900">
                      {selected.windSpeed ? `${formatWindSpeed(selected.windSpeed)} (Current Obs)` : 'Not available'}
                    </span>
                  </div>

                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="text-[10px] text-slate-500 font-medium uppercase mb-0.5">Satellite Ingestion Telemetry</div>
                    <div className="text-[11px] text-slate-700 leading-snug">
                      {riPrediction?.signals?.temporalSatelliteFeatures ||
                        (ingestionTelemetry
                          ? `${ingestionTelemetry.operational_status} (${ingestionTelemetry.dataset_id})`
                          : 'Telemetry unavailable')}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* 8. Rapid Intensification Status */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm p-4 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
                  <div className="flex items-center space-x-2">
                    <AlertOctagon className="w-4 h-4 text-rose-600" />
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                      Rapid Intensification (RI) Status
                    </h3>
                  </div>
                  <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded uppercase ${!riPrediction || riPrediction.isAvailable === false
                    ? 'bg-slate-100 text-slate-700'
                    : isRiHighRisk
                      ? 'bg-rose-100 text-rose-800'
                      : 'bg-emerald-100 text-emerald-800'
                    }`}>
                    {!riPrediction || riPrediction.isAvailable === false
                      ? 'RI UNAVAILABLE'
                      : (riPrediction.classification
                        ? riPrediction.classification.toUpperCase()
                        : (isRiHighRisk ? 'RAPID INTENSIFICATION EXPECTED' : 'NO RAPID INTENSIFICATION EXPECTED'))}
                  </span>
                </div>

                <div className="space-y-3">
                  <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                    <div className="flex justify-between items-baseline mb-1.5">
                      <span className="text-xs font-semibold text-slate-700">RI Probability (24h Window, Platt-Calibrated)</span>
                      <span className={`text-xl font-black ${!riPrediction || riPrediction.isAvailable === false || riPrediction.probability === null ? 'text-slate-500' : (isRiHighRisk ? 'text-rose-700' : 'text-emerald-700')}`}>
                        {riPrediction && riPrediction.isAvailable !== false && riPrediction.probability !== null ? `${riPrediction.probability}%` : 'Unavailable'}
                      </span>
                    </div>
                    <div className="w-full bg-slate-200 rounded-full h-2">
                      <div
                        className={`h-2 rounded-full ${isRiHighRisk ? 'bg-rose-600' : 'bg-emerald-500'}`}
                        style={{ width: `${riPrediction?.isAvailable !== false && riPrediction?.probability !== null ? Math.min(100, riPrediction?.probability || 0) : 0}%` }}
                      ></div>
                    </div>
                    <div className="flex justify-between items-center text-[10px] text-slate-500 mt-2">
                      <span>Lead Time: <strong>{riPrediction?.leadTime || '24h'}</strong></span>
                      <span>
                        {riPrediction?.decisionThreshold !== null && riPrediction?.decisionThreshold !== undefined
                          ? `Cal. Threshold: ${riPrediction.decisionThreshold}%`
                          : 'Threshold: ≥30 kts in 24h'}
                      </span>
                    </div>
                  </div>

                  <div className="p-2 bg-amber-50/70 border border-amber-200 rounded text-[11px] text-amber-800 leading-snug">
                    <strong className="block mb-0.5">Model-derived risk estimate:</strong>
                    {riPrediction?.isAvailable === false
                      ? (riPrediction.unavailableReason || 'RI unavailable — missing observed wind speed.')
                      : 'RI probability is Platt-calibrated on validation data using latitude, longitude, wind speed, and month features (low precision proxy).'}
                  </div>
                </div>
              </div>

              <div className="mt-2 text-[10px] text-slate-400 italic">
                * Cross-reference official IMD storm bulletins before advisory dispatch.
              </div>
            </div>

          </div>

          {/* 9. MODEL INTELLIGENCE SUMMARY (Bottom Strip) */}
          <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <div className="flex items-center">
                <BrainCircuit className="w-3.5 h-3.5 mr-1 text-slate-400" />
                <span className="text-slate-400 mr-1">Model Engine:</span>
                <span className="font-semibold text-slate-700">
                  {unifiedForecast?.metadata?.models_invoked && unifiedForecast.metadata.models_invoked.length > 0
                    ? `PyTorch ML Models — ${unifiedForecast.metadata.models_invoked.join(' + ')}`
                    : 'PyTorch ML Models'}
                </span>
              </div>

              <div className="hidden sm:inline text-slate-300">•</div>

              <div className="flex items-center">
                <Database className="w-3.5 h-3.5 mr-1 text-slate-400" />
                <span className="text-slate-400 mr-1">Input Source:</span>
                <span className="font-semibold text-slate-700">{selected.source || 'Database'}</span>
              </div>
            </div>

            <div className="flex items-center gap-x-3">
              <div>
                <span className="text-slate-400 mr-1">Ingestion:</span>
                <span className="font-semibold text-slate-700">
                  {ingestionTelemetry ? ingestionTelemetry.operational_status : 'Unavailable'}
                </span>
              </div>

              <div className="hidden sm:inline text-slate-300">•</div>

              <div className="flex items-center text-slate-600 font-semibold">
                <ShieldCheck className="w-3.5 h-3.5 mr-1 text-slate-500" />
                <span>Confidence: Uncalibrated</span>
              </div>
            </div>
          </div>
        </>
      ) : loadError ? (
        <div className="bg-rose-50 rounded-lg border border-rose-200 shadow-sm p-8 text-center text-rose-800">
          <AlertTriangle className="w-10 h-10 text-rose-500 mx-auto mb-2" />
          <h3 className="text-sm font-bold">Failed to Load Cyclones</h3>
          <p className="text-xs mt-1">{loadError}</p>
        </div>
      ) : (
        <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-12 text-center">
          <Wind className="w-12 h-12 text-slate-300 mx-auto mb-3" />
          <h3 className="text-base font-bold text-slate-800">No Active Cyclone Selected</h3>
          <p className="text-xs text-slate-500 mt-1">Select a cyclone system from the top bar to inspect intelligence telemetry.</p>
        </div>
      )}

    </div>
  );
}
