"use client";

import { useEffect, useState, useMemo } from "react";
import Link from 'next/link';
import { apiClient } from "@/lib/api/client";
import { useMode } from "@/app/context/ModeContext";
import { Cyclone, TrackForecast, ModelMetrics } from "@/types/cyclone";
import { formatWindSpeed } from "@/lib/format";
import dynamic from 'next/dynamic';
import { 
  Navigation, 
  MapPin, 
  TrendingUp, 
  Clock, 
  BrainCircuit, 
  Database, 
  ShieldCheck, 
  Wind, 
  Radio, 
  History, 
  CheckCircle2, 
  AlertTriangle, 
  Compass, 
  ShieldAlert, 
  Info,
  Layers,
  ChevronRight,
  ArrowRight
} from "lucide-react";

// Dynamically import MapClient to prevent SSR issues
const MapClient = dynamic(() => import('@/components/maps/MapClient'), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full bg-slate-100 animate-pulse flex items-center justify-center text-slate-400 text-xs font-medium">
      Loading Trajectory Map...
    </div>
  )
});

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
  if (deg === null || deg === undefined) return 'N/A';
  const directions = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
  const index = Math.round(((deg % 360) / 22.5)) % 16;
  return directions[index];
}

export default function TrackForecastPage() {
  const [cyclones, setCyclones] = useState<Cyclone[]>([]);
  const [selected, setSelected] = useState<Cyclone | null>(null);
  const [forecast, setForecast] = useState<TrackForecast | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [forecastLoading, setForecastLoading] = useState(false);
  const [forecastError, setForecastError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedTimePoint, setSelectedTimePoint] = useState<number | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');

  const { mode } = useMode();

  useEffect(() => {
    setLastUpdated(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
  }, []);

  useEffect(() => {
    async function load() {
      setLoadError(null);
      try {
        const [data, metricsData] = await Promise.all([
          apiClient.getCyclones(),
          apiClient.getMetrics().catch(() => null)
        ]);
        setCyclones(data);
        setMetrics(metricsData);
        if (data.length > 0) {
          setSelected(data[0]);
          await fetchForecast(data[0].id, data[0]);
        }
        setLastUpdated(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
      } catch (e: unknown) {
        console.error(e);
        setLoadError(e instanceof Error ? e.message : 'Failed to load cyclone data from backend.');
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  async function fetchForecast(id: string, cached?: Cyclone) {
    setForecastLoading(true);
    setForecastError(null);
    try {
      const f = await apiClient.getTrackForecast(id, cached || selected || undefined);
      setForecast(f);
      setSelectedTimePoint(null);
    } catch (e: unknown) {
      console.error(e);
      setForecast(null);
      setForecastError(e instanceof Error ? e.message : 'Failed to retrieve track forecast.');
    } finally {
      setForecastLoading(false);
    }
  }

  const handleSelect = async (cyclone: Cyclone) => {
    setSelected(cyclone);
    await fetchForecast(cyclone.id, cyclone);
  };

  // Derive Map Coordinates and Tracks (never synthesize fake past or future tracks)
  const mapCenter: [number, number] = useMemo(() => {
    return selected?.coordinates 
      ? [selected.coordinates.lat, selected.coordinates.lon] 
      : [15.0, 85.0];
  }, [selected]);

  const { historicalTrack, predictedTrack } = useMemo(() => {
    if (!selected || !selected.coordinates) return { historicalTrack: [], predictedTrack: [] };

    const { lat, lon } = selected.coordinates;

    // Historical polyline omitted unless actual sequence observations are fetched from backend
    const history: [number, number][] = [];

    // Predicted forward track ONLY when real LSTM forecast points exist
    const future: [number, number][] =
      forecast && forecast.points && forecast.points.length > 0
        ? [
            [lat, lon],
            ...forecast.points.map((p) => [p.coordinates.lat, p.coordinates.lon] as [number, number]),
          ]
        : [];

    return { historicalTrack: history, predictedTrack: future };
  }, [selected, forecast]);

  const forecastCones = useMemo(() => {
    return forecast?.points.map(p => ({
      lat: p.coordinates.lat,
      lon: p.coordinates.lon,
      radius: p.uncertaintyRadius,
      hour: p.hour
    })) || [];
  }, [forecast]);

  const activeTimePointData = useMemo(() => {
    if (!forecast || selectedTimePoint === null) return null;
    return forecast.points.find(p => p.hour === selectedTimePoint) || null;
  }, [forecast, selectedTimePoint]);

  if (loading) {
    return (
      <div className="space-y-4 max-w-7xl mx-auto">
        <div className="h-14 bg-slate-200 rounded-lg animate-pulse" />
        <div className="h-20 bg-slate-200 rounded-lg animate-pulse" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 h-[460px] bg-slate-100 rounded-lg animate-pulse" />
          <div className="lg:col-span-4 h-[460px] bg-slate-100 rounded-lg animate-pulse" />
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
            <h1 className="text-lg font-bold tracking-tight text-slate-900">Track Forecast</h1>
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
            {selected && (
              <span className="text-xs font-semibold px-2 py-0.5 bg-blue-50 text-blue-700 rounded border border-blue-200">
                Focus: {selected.name || selected.id}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            AI-powered tropical cyclone trajectory prediction and positional uncertainty
          </p>
        </div>

        <div className="flex items-center space-x-3 text-xs">
          <div className="flex items-center text-slate-600 bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
            <Clock className="w-3.5 h-3.5 text-slate-400 mr-1.5" />
            <span className="text-slate-400 mr-1 font-medium">Forecast Sync:</span>
            <span className="font-semibold text-slate-800">{lastUpdated || 'Real-time'}</span>
          </div>
        </div>
      </div>

      {/* 2. CYCLONE SELECTOR */}
      <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-sm">
        <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-2 px-1">
          Select Cyclone for Trajectory Forecast ({cyclones.length})
        </div>
        <div className="flex items-center space-x-2.5 overflow-x-auto pb-1 scrollbar-thin">
          {cyclones.map((c) => {
            const isSelected = selected?.id === c.id;
            return (
              <button
                key={c.id}
                onClick={() => handleSelect(c)}
                className={`shrink-0 text-left p-2.5 rounded-md border transition-all min-w-[200px] flex items-center justify-between ${
                  isSelected 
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
                  {c.rapidIntensification ? (
                    <span className="px-1.5 py-0.5 text-[10px] font-bold rounded bg-rose-100 text-rose-800 border border-rose-200">
                      HIGH RISK
                    </span>
                  ) : (
                    <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
                      NOMINAL
                    </span>
                  )}
                  <span className="text-[9px] text-slate-400 mt-1 uppercase">
                    {c.modelConfidence && c.modelConfidence > 0 ? `${c.modelConfidence}% AI` : 'Uncalibrated'}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {selected ? (
        <>
          {/* 3 & 4. MAIN FORECAST MAP (70%) + FORECAST SUMMARY PANEL (30%) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
            
            {/* 3. MAIN FORECAST MAP (approx 70% width) */}
            <div className="lg:col-span-8 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col overflow-hidden h-[460px]">
              <div className="px-3.5 py-2 bg-slate-900 text-white flex items-center justify-between border-b border-slate-800 shrink-0">
                <div className="flex items-center space-x-2">
                  <Navigation className="w-3.5 h-3.5 text-blue-400" />
                  <span className="text-xs font-bold tracking-wide uppercase">48-Hour Forward Trajectory & Uncertainty Cone</span>
                </div>
                <span className="text-[10px] text-slate-400 font-mono">
                  Horizon: +48h Window
                </span>
              </div>

              <div className="flex-1 relative w-full h-full bg-slate-100 min-h-0">
                <MapClient 
                  center={mapCenter}
                  zoom={6}
                  cyclones={[selected]}
                  historicalTrack={historicalTrack}
                  predictedTrack={predictedTrack}
                  forecastCones={forecastCones}
                  selectedTimePoint={selectedTimePoint}
                />

                {/* Map Legend Overlay */}
                <div className="absolute bottom-2.5 left-2.5 bg-white/95 backdrop-blur-sm border border-slate-200 rounded p-2.5 shadow-sm z-[400] text-[10px] space-y-1.5">
                  <div className="font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-0.5">
                    Trajectory Legend
                  </div>
                  <div className="flex items-center space-x-1.5 text-slate-700">
                    <span className="w-2.5 h-2.5 rounded-full bg-red-600 inline-block"></span>
                    <span><strong>Current Center</strong> (Observed Fix)</span>
                  </div>
                  <div className="flex items-center space-x-1.5 text-slate-700">
                    <span className="w-3.5 h-0.5 bg-slate-600 inline-block border-t border-dashed"></span>
                    <span><strong>Observed Track</strong> (Past 18h)</span>
                  </div>
                  <div className="flex items-center space-x-1.5 text-slate-700">
                    <span className="w-3.5 h-0.5 bg-indigo-600 inline-block border-t border-dashed"></span>
                    <span><strong>AI Predicted Track</strong> (Model Path)</span>
                  </div>
                  <div className="flex items-center space-x-1.5 text-slate-700">
                    <span className="w-3 h-3 bg-indigo-500/20 border border-indigo-500 border-dashed rounded-full inline-block"></span>
                    <span><strong>Uncertainty Cone Radii</strong> (+12h/+24h/+48h)</span>
                  </div>
                </div>
              </div>
            </div>

            {/* 4. FORECAST SUMMARY PANEL (approx 30% width) */}
            <div className="lg:col-span-4 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between overflow-hidden h-[460px]">
              
              {/* Panel Header */}
              <div className="px-3.5 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between shrink-0">
                <div className="flex items-center space-x-1.5">
                  <TrendingUp className="w-3.5 h-3.5 text-blue-600" />
                  <h2 className="text-xs font-bold text-slate-900 uppercase tracking-wide">Forecast Summary</h2>
                </div>
                <span className="px-1.5 py-0.5 text-[10px] font-semibold bg-blue-100 text-blue-800 rounded">
                  Trajectory AI
                </span>
              </div>

              {/* Panel Body */}
              <div className="p-3.5 space-y-3 flex-1 flex flex-col justify-between overflow-y-auto">
                
                {/* Cyclone Meta */}
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-bold text-slate-900">{selected.name || selected.id}</h3>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                      {forecast?.confidence?.track && forecast.confidence.track > 0 ? `${forecast.confidence.track}% Track Conf` : 'Track Predictor Active'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 mt-0.5">{selected.currentCategory || 'Cyclonic Storm'}</p>
                </div>

                {/* Key Metrics Grid */}
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="flex items-center justify-between text-[10px] text-slate-500">
                      <span>Current Position</span>
                      <span className="text-[8px] font-bold px-1 bg-slate-200 text-slate-700 rounded">OBS</span>
                    </div>
                    <div className="text-xs font-bold text-slate-900 mt-0.5 font-mono">
                      {selected.coordinates ? `${selected.coordinates.lat.toFixed(2)}°N, ${selected.coordinates.lon.toFixed(2)}°E` : '--'}
                    </div>
                  </div>

                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="flex items-center justify-between text-[10px] text-slate-500">
                      <span>Forward Vector</span>
                      <span className="text-[8px] font-bold px-1 bg-slate-200 text-slate-700 rounded">OBS</span>
                    </div>
                    <div className="text-xs font-bold text-slate-900 mt-0.5">
                      {selected.movementSpeed !== null && selected.movementDirection !== null
                        ? `${getCompassDirection(selected.movementDirection)} • ${selected.movementSpeed} km/h`
                        : 'Unavailable'}
                    </div>
                  </div>

                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="flex items-center justify-between text-[10px] text-slate-500">
                      <span>Forecast Horizon</span>
                      <span className="text-[8px] font-bold px-1 bg-indigo-100 text-indigo-800 rounded">MODEL</span>
                    </div>
                    <div className="text-xs font-bold text-indigo-700 mt-0.5">
                      {forecast?.points && forecast.points.length > 0
                        ? '+6h, +12h, +24h, +48h'
                        : 'Unavailable'}
                    </div>
                  </div>

                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="flex items-center justify-between text-[10px] text-slate-500">
                      <span>Confidence</span>
                      <span className="text-[8px] font-bold px-1 bg-slate-200 text-slate-700 rounded">MODEL</span>
                    </div>
                    <div className="text-xs font-bold text-slate-700 mt-0.5">
                      {forecast?.confidence?.overall && forecast.confidence.overall > 0 ? `${forecast.confidence.overall}%` : 'Not calibrated'}
                    </div>
                  </div>
                </div>

                {/* Coastal Threat / Landfall Assessment */}
                <div className="p-2.5 bg-slate-50 rounded border border-slate-200 space-y-1.5 text-xs">
                  <div className="flex items-center space-x-1.5 text-[11px] font-bold text-slate-800 uppercase">
                    <ShieldAlert className="w-3.5 h-3.5 text-amber-600" />
                    <span>Coastal & Landfall Impact</span>
                  </div>

                  {forecast?.landfall ? (
                    <div className="space-y-1 text-[11px] text-slate-700">
                      <div>
                        Target Area: <strong className="text-slate-900">{forecast.landfall.coordinates.lat.toFixed(1)}°N, {forecast.landfall.coordinates.lon.toFixed(1)}°E</strong>
                      </div>
                      <div>
                        Impact Districts: <span className="font-medium text-slate-900">{forecast.landfall.affectedDistricts.join(", ")}</span>
                      </div>
                      <div className="text-[10px] text-amber-700 font-medium">
                        Projected Landfall Window: +36h to +48h
                      </div>
                    </div>
                  ) : (
                    <p className="text-[11px] text-slate-600">
                      No coastal landfall projected within the active 48-hour forward trajectory window. Marine advisories in effect.
                    </p>
                  )}
                </div>

                {/* Active Timepoint Inspector (if user clicks a timeline node) */}
                {activeTimePointData && (
                  <div className="p-2 bg-blue-50 border border-blue-200 rounded text-[11px] text-blue-900 animate-fadeIn">
                    <div className="font-bold flex justify-between items-center">
                      <span>Inspect +{activeTimePointData.hour}h Horizon:</span>
                      <span className="text-[10px] uppercase bg-blue-200 px-1 rounded">Selected</span>
                    </div>
                    <div className="mt-1 grid grid-cols-2 gap-1 text-[10px]">
                      <div>Coordinates: <strong>{activeTimePointData.coordinates.lat.toFixed(2)}°N, {activeTimePointData.coordinates.lon.toFixed(2)}°E</strong></div>
                      <div>Valid Time: <strong>{activeTimePointData.forecastTimestamp ? new Date(activeTimePointData.forecastTimestamp).toUTCString() : 'Unavailable'}</strong></div>
                      <div>Uncertainty: <strong>{activeTimePointData.uncertaintyRadius ? `±${(activeTimePointData.uncertaintyRadius / 1000).toFixed(0)} km` : 'Unavailable'}</strong></div>
                      <div>Wind Forecast: <strong>{formatWindSpeed(activeTimePointData.windSpeed, 'Not predicted')}</strong></div>
                    </div>
                  </div>
                )}

                {/* Cross-Page Action Buttons */}
                <div className="pt-2 border-t border-slate-100 flex items-center gap-2">
                  <Link
                    href="/cyclones"
                    className="flex-1 py-1.5 px-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold rounded transition-colors flex items-center justify-center space-x-1"
                  >
                    <Wind className="w-3.5 h-3.5 text-slate-500" />
                    <span>Cyclone Intelligence</span>
                  </Link>
                  <Link
                    href="/satellite-analysis"
                    className="flex-1 py-1.5 px-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded transition-colors flex items-center justify-center space-x-1 shadow-2xs"
                  >
                    <span>Satellite Analysis</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>

              </div>

              {/* Bottom Metadata */}
              <div className="px-3.5 py-2 bg-slate-50 border-t border-slate-200 text-[10px] text-slate-400 flex justify-between items-center shrink-0">
                <span>Model: <strong>PyTorch Track LSTM</strong></span>
                <span>Updated: <strong>{lastUpdated || 'Real-time'}</strong></span>
              </div>

            </div>

          </div>

          {/* 5. FORECAST TIMELINE (Horizontal interactive step bar) */}
          <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-3.5">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center">
                <Clock className="w-3.5 h-3.5 mr-1.5 text-blue-600" />
                Forecast Horizons Timeline
              </h3>
              <span className="text-[10px] text-slate-400">Click horizon node to inspect uncertainty cone</span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
              {/* Point: NOW */}
              <button
                onClick={() => setSelectedTimePoint(null)}
                className={`p-2.5 rounded-md border text-left transition-all ${
                  selectedTimePoint === null
                    ? "bg-blue-50 border-blue-600 ring-1 ring-blue-600/20 shadow-xs"
                    : "bg-slate-50 border-slate-200 hover:bg-slate-100/70"
                }`}
              >
                <div className="flex justify-between items-center text-xs mb-1">
                  <span className="font-bold text-slate-900">NOW</span>
                  <span className="text-[9px] font-bold px-1 bg-red-100 text-red-700 rounded">CURRENT</span>
                </div>
                <div className="text-[11px] text-slate-600 font-mono">
                  {selected.coordinates ? `${selected.coordinates.lat.toFixed(1)}°N, ${selected.coordinates.lon.toFixed(1)}°E` : '--'}
                </div>
                <div className="text-[10px] text-slate-500 mt-0.5">
                  {formatWindSpeed(selected.windSpeed, '--')}
                </div>
              </button>

              {/* Forecast Points */}
              {forecastLoading ? (
                <div className="col-span-1 sm:col-span-4 p-3 bg-slate-50 rounded border border-slate-200 text-xs text-slate-500 flex items-center justify-center">
                  Loading track forecast...
                </div>
              ) : forecastError ? (
                <div className="col-span-1 sm:col-span-4 p-3 bg-rose-50 rounded border border-rose-200 text-xs text-rose-700 flex items-center justify-center">
                  {forecastError}
                </div>
              ) : forecast?.points && forecast.points.length > 0 ? (
                forecast.points.map((point) => {
                  const isSelected = selectedTimePoint === point.hour;
                  return (
                    <button
                      key={point.hour}
                      onClick={() => setSelectedTimePoint(isSelected ? null : point.hour)}
                      className={`p-2.5 rounded-md border text-left transition-all ${
                        isSelected
                          ? "bg-blue-50 border-blue-600 ring-1 ring-blue-600/20 shadow-xs"
                          : "bg-slate-50 border-slate-200 hover:bg-slate-100/70"
                      }`}
                    >
                      <div className="flex justify-between items-center text-xs mb-1">
                        <span className="font-bold text-slate-900">+{point.hour}h</span>
                        <span className="text-[9px] font-bold px-1 bg-indigo-100 text-indigo-700 rounded">
                          {point.uncertaintyRadius ? `±${(point.uncertaintyRadius / 1000).toFixed(0)}km` : 'LSTM'}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-600 font-mono">
                        {point.coordinates.lat.toFixed(2)}°N, {point.coordinates.lon.toFixed(2)}°E
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5 truncate">
                        {point.forecastTimestamp ? new Date(point.forecastTimestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'Timestamp unavailable'}
                      </div>
                    </button>
                  );
                })
              ) : (
                <div className="col-span-1 sm:col-span-4 p-3 bg-slate-50 rounded border border-slate-200 text-xs text-slate-600 flex items-center justify-center text-center">
                  {forecast?.unavailableReason || 'Track forecast unavailable — insufficient valid observations.'}
                </div>
              )}
            </div>
          </div>

          {/* 6. PREDICTED POSITION TABLE */}
          <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">Predicted Track Trajectory Table</h3>
                <p className="text-[11px] text-slate-500">Coordinate projections at +6h, +12h, +24h, +48h horizons from Track LSTM</p>
              </div>
              <span className="px-2 py-0.5 text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 rounded">
                {forecast?.points && forecast.points.length > 0 ? 'MODEL PREDICTED' : 'UNAVAILABLE'}
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="bg-slate-50/70 border-b border-slate-200 text-slate-500 uppercase tracking-wider font-semibold text-[10px]">
                    <th className="px-4 py-2.5">Horizon</th>
                    <th className="px-4 py-2.5">Forecast Time (UTC)</th>
                    <th className="px-4 py-2.5">Latitude</th>
                    <th className="px-4 py-2.5">Longitude</th>
                    <th className="px-4 py-2.5">Projected Wind</th>
                    <th className="px-4 py-2.5 text-center">Uncertainty Radius</th>
                    <th className="px-4 py-2.5 text-right">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {/* Row: Current Observed */}
                  <tr className="bg-slate-50/50 font-medium">
                    <td className="px-4 py-2.5 font-bold text-slate-900 flex items-center">
                      <span className="w-2 h-2 rounded-full bg-red-600 mr-2"></span>
                      Now (Observed)
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-600 text-[11px]">
                      {selected.timestamp ? new Date(selected.timestamp).toISOString() : 'Unavailable'}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-800">
                      {selected.coordinates ? `${selected.coordinates.lat.toFixed(2)}°N` : '--'}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-800">
                      {selected.coordinates ? `${selected.coordinates.lon.toFixed(2)}°E` : '--'}
                    </td>
                    <td className="px-4 py-2.5 font-semibold text-slate-900">
                      {formatWindSpeed(selected.windSpeed, 'Unavailable')}
                    </td>
                    <td className="px-4 py-2.5 text-center text-slate-500 font-mono text-xs">
                      Database Observation
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800">
                        Observed Fix
                      </span>
                    </td>
                  </tr>

                  {/* Rows: Predicted Horizons */}
                  {forecast?.points && forecast.points.length > 0 ? (
                    forecast.points.map((p) => {
                      const isSelected = selectedTimePoint === p.hour;
                      return (
                        <tr
                          key={p.hour}
                          onClick={() => setSelectedTimePoint(isSelected ? null : p.hour)}
                          className={`cursor-pointer transition-colors hover:bg-blue-50/60 ${
                            isSelected ? 'bg-blue-50/90 font-medium' : ''
                          }`}
                        >
                          <td className="px-4 py-2.5 font-bold text-slate-900 flex items-center">
                            <span className="w-2 h-2 rounded-full bg-indigo-600 mr-2"></span>
                            +{p.hour} Hours
                          </td>
                          <td className="px-4 py-2.5 font-mono text-slate-600 text-[11px]">
                            {p.forecastTimestamp || 'Unavailable'}
                          </td>
                          <td className="px-4 py-2.5 font-mono text-slate-700">
                            {p.coordinates.lat.toFixed(2)}°N
                          </td>
                          <td className="px-4 py-2.5 font-mono text-slate-700">
                            {p.coordinates.lon.toFixed(2)}°E
                          </td>
                          <td className="px-4 py-2.5 text-slate-500 italic">
                            Not predicted by Track LSTM
                          </td>
                          <td className="px-4 py-2.5 text-center text-slate-500 font-mono">
                            {p.uncertaintyRadius ? `±${(p.uncertaintyRadius / 1000).toFixed(0)} km` : 'Unvalidated'}
                          </td>
                          <td className="px-4 py-2.5 text-right">
                            <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                              {forecast.confidence?.track && forecast.confidence.track > 0 ? `${forecast.confidence.track}%` : 'Uncalibrated'}
                            </span>
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td colSpan={7} className="px-4 py-4 text-center text-slate-500 italic">
                        {forecast?.unavailableReason || 'Track forecast unavailable — insufficient valid observations.'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* 7 & 8. FORECAST UNCERTAINTY (50%) + FORECAST PERFORMANCE (50%) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
            
            {/* 7. Forecast Uncertainty */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm p-4 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
                  <div className="flex items-center space-x-2">
                    <Layers className="w-4 h-4 text-indigo-600" />
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                      Forecast Uncertainty Breakdown
                    </h3>
                  </div>
                  <span className="text-[10px] text-amber-700 font-semibold">Uncalibrated</span>
                </div>

                <div className="space-y-2.5 text-xs">
                  <p className="text-[11px] text-slate-600 leading-relaxed">
                    Per-storm error-cone radii are unavailable because the current Track LSTM checkpoint outputs deterministic point coordinates only without a validated uncertainty model.
                  </p>

                  <div className="grid grid-cols-3 gap-2 text-center">
                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500 font-bold uppercase">+12h Cone</div>
                      <div className="text-sm font-bold text-slate-700 mt-0.5">Unavailable</div>
                    </div>

                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500 font-bold uppercase">+24h Cone</div>
                      <div className="text-sm font-bold text-slate-700 mt-0.5">Unavailable</div>
                    </div>

                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500 font-bold uppercase">+48h Cone</div>
                      <div className="text-sm font-bold text-slate-700 mt-0.5">Unavailable</div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="mt-3 pt-2 border-t border-slate-100 text-[10px] text-slate-400 italic">
                * See historical test-set benchmark errors on the right panel for observed error magnitudes.
              </div>
            </div>

            {/* 8. Forecast Performance (Historical Validation) */}
            <div className="lg:col-span-6 bg-white rounded-lg border border-slate-200 shadow-sm p-4 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
                  <div className="flex items-center space-x-2">
                    <ShieldCheck className="w-4 h-4 text-emerald-600" />
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                      Forecast Performance (Test Set Benchmark)
                    </h3>
                  </div>
                  <span className="text-[10px] font-bold px-1.5 py-0.5 bg-slate-100 text-slate-700 rounded border border-slate-200">
                    {metrics?.trackDetails ? 'EVALUATED' : 'UNAVAILABLE'}
                  </span>
                </div>

                <div className="space-y-2 text-xs">
                  <div className="grid grid-cols-3 gap-2 text-center">
                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500 uppercase font-medium">12h Mean Error</div>
                      <div className="text-sm font-bold text-slate-900 mt-0.5">
                        {metrics?.trackDetails ? `${metrics.trackDetails.error12hKm} km` : 'Unavailable'}
                      </div>
                    </div>

                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500 uppercase font-medium">24h Mean Error</div>
                      <div className="text-sm font-bold text-slate-900 mt-0.5">
                        {metrics?.trackDetails ? `${metrics.trackDetails.error24hKm} km` : 'Unavailable'}
                      </div>
                    </div>

                    <div className="bg-slate-50 p-2 rounded border border-slate-100">
                      <div className="text-[10px] text-slate-500 uppercase font-medium">48h Mean Error</div>
                      <div className="text-sm font-bold text-slate-900 mt-0.5">
                        {metrics?.trackDetails ? `${metrics.trackDetails.error48hKm} km` : 'Unavailable'}
                      </div>
                    </div>
                  </div>

                  <div className="p-2 bg-slate-50 rounded border border-slate-100 text-[11px] text-slate-600 space-y-1 mt-2">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Test Sample Count:</span>
                      <span className="font-semibold text-slate-800">
                        {metrics?.trackDetails ? `${metrics.trackDetails.sampleCount} sequences (IBTrACS NI >= 2021)` : 'Unavailable'}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Horizons Evaluated:</span>
                      <span className="font-semibold text-slate-800">+6h, +12h, +24h, +48h</span>
                    </div>
                  </div>
                </div>
              </div>

              <div className="mt-2 text-[10px] text-slate-400 italic">
                * Metrics loaded live from backend /models/metrics evaluation report.
              </div>
            </div>

          </div>

          {/* 9. MODEL INFORMATION STRIP (Bottom Strip) */}
          <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <div className="flex items-center">
                <BrainCircuit className="w-3.5 h-3.5 mr-1 text-slate-400" />
                <span className="text-slate-400 mr-1">Model:</span>
                <span className="font-semibold text-slate-700">PyTorch LSTM Track Predictor (v1.0.0)</span>
              </div>

              <div className="hidden sm:inline text-slate-300">•</div>

              <div className="flex items-center">
                <Database className="w-3.5 h-3.5 mr-1 text-slate-400" />
                <span className="text-slate-400 mr-1">Provenance:</span>
                <span className="font-semibold text-slate-700">{forecast?.provenance || 'UNAVAILABLE'}</span>
              </div>
            </div>

            <div className="flex items-center gap-x-3">
              <div>
                <span className="text-slate-400 mr-1">Forecast Horizons:</span>
                <span className="font-semibold text-slate-700">+6h, +12h, +24h, +48h</span>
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
          <Navigation className="w-12 h-12 text-slate-300 mx-auto mb-3" />
          <h3 className="text-base font-bold text-slate-800">No Active Cyclone Selected</h3>
          <p className="text-xs text-slate-500 mt-1">Select a cyclone system from the top bar to inspect forward trajectory prediction.</p>
        </div>
      )}

    </div>
  );
}
