"use client";

import { useEffect, useState, useMemo } from 'react';
import Link from 'next/link';
import { MapView } from '@/components/maps/MapView';
import { apiClient } from '@/lib/api/client';
import { useMode } from '@/app/context/ModeContext';
import { Cyclone, RIPrediction, IngestionTelemetry } from '@/types/cyclone';
import { formatWindSpeed } from '@/lib/format';
import { 
  Activity, 
  Wind, 
  AlertOctagon, 
  BrainCircuit, 
  MapPin, 
  History, 
  Radio, 
  ShieldCheck, 
  ArrowRight, 
  Gauge, 
  Satellite, 
  Database, 
  CheckCircle2, 
  AlertTriangle, 
  Clock,
  Lock
} from 'lucide-react';

function getCompassDirection(deg: number | null): string {
  if (deg === null || deg === undefined) return 'Unavailable';
  const directions = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
  const index = Math.round(((deg % 360) / 22.5)) % 16;
  return directions[index];
}

export default function DashboardPage() {
  const [cyclones, setCyclones] = useState<Cyclone[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeCycloneId, setActiveCycloneId] = useState<string | null>(null);
  const [activeRiPrediction, setActiveRiPrediction] = useState<RIPrediction | null>(null);
  const [ingestionTelemetry, setIngestionTelemetry] = useState<IngestionTelemetry | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');

  const { mode, replayStormId, replayTime } = useMode();

  useEffect(() => {
    setLastUpdated(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
  }, []);

  useEffect(() => {
    async function loadData() {
      setLoading(true);
      try {
        let currentCyclones: Cyclone[] = [];
        const telemetry = await apiClient.getIngestionTelemetry();
        setIngestionTelemetry(telemetry);

        if (mode === 'REPLAY' && replayStormId && replayTime) {
          const replayData = await apiClient.getHistoricalReplay(replayStormId, replayTime);

          const latestObs = replayData.past_observations?.[replayData.past_observations.length - 1];
          const mappedCyclone: Cyclone = {
            id: replayData.storm_id,
            name: replayData.storm_id,
            currentCategory: 'Cyclonic Storm',
            windSpeed: latestObs?.WIND || null,
            pressure: latestObs?.PRESSURE || null,
            coordinates: { lat: latestObs?.LAT || 0, lon: latestObs?.LON || 0 },
            movementDirection: null,
            movementSpeed: null,
            modelConfidence: null,
            rapidIntensification: (replayData.predictions?.rapid_intensification?.probability || 0) > 0.5,
            timestamp: replayData.replay_time,
            dataQuality: 'High',
            source: 'Historical Replay',
            processingTimestamp: new Date().toISOString(),
            freshnessLabel: 'Archived',
            isDemo: true,
          };

          currentCyclones = [mappedCyclone];
          setCyclones(currentCyclones);
          setActiveCycloneId(mappedCyclone.id);
        } else if (mode === 'LIVE') {
          currentCyclones = await apiClient.getCyclones();
          setCyclones(currentCyclones);
          setActiveCycloneId(prev => prev || (currentCyclones.length > 0 ? currentCyclones[0].id : null));
        } else {
          setCyclones([]);
          setActiveCycloneId(null);
        }
        
        const targetId = activeCycloneId || (currentCyclones.length > 0 ? currentCyclones[0].id : null);
        if (targetId) {
           try {
             const unified = await apiClient.getUnifiedForecast(targetId);
             const riResult = unified.rapid_intensification;
             const prob = riResult ? Math.round(riResult.risk_probability * 100) : 0;
             let riskLevel: 'Low' | 'Moderate' | 'High' | 'Critical' = 'Low';
             if (prob >= 75) riskLevel = 'Critical';
             else if (prob >= 50) riskLevel = 'High';
             else if (prob >= 25) riskLevel = 'Moderate';

             const activeCycloneObj = currentCyclones.find(c => c.id === targetId);

             setActiveRiPrediction({
               cycloneId: targetId,
               riskLevel,
               probability: prob,
               classification: riResult?.classification || (prob >= 50 ? 'Rapid Intensification Expected' : 'No Rapid Intensification Expected'),
               leadTime: '24h',
               thresholdDefinition: '≥30 knots increase in 24 hours (IMD/JTWC standard definition)',
               signals: {
                 windSpeedChange: unified.intensity?.maximum_sustained_wind_kmh 
                   ? `${Math.round(unified.intensity.maximum_sustained_wind_kmh)} km/h` 
                   : (activeCycloneObj?.windSpeed ? `${Math.round(activeCycloneObj.windSpeed)} km/h` : 'Observed baseline'),
                 pressureTrend: unified.intensity?.central_pressure_hpa 
                   ? `${unified.intensity.central_pressure_hpa} hPa` 
                   : (activeCycloneObj?.pressure ? `${activeCycloneObj.pressure} hPa` : 'Unavailable'),
                 seaSurfaceTemp: 'Environmental data: Not available',
                 oceanHeatContent: 'Environmental data: Not available',
                 temporalSatelliteFeatures: 'Satellite Feed: Not Connected (Awaiting MOSDAC/INSAT API Handshake)',
               },
               modelMetrics: {
                 precision: 0,
                 recall: 0,
                 evaluationDate: 'Pending Calibration',
                 limitationNote: 'Model confidence is uncalibrated. Output is for decision-support advisory only.',
               },
             });
           } catch (e) {
             console.error("Failed to load unified prediction on Dashboard", e);
             setActiveRiPrediction(null);
           }
        } else {
           setActiveRiPrediction(null);
        }

        setLastUpdated(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
      } catch (error) {
        console.error("Failed to load cyclones", error);
        setCyclones([]);
        setActiveRiPrediction(null);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [mode, replayStormId, replayTime, activeCycloneId]);

  // Derived KPIs
  const strongestCyclone = useMemo(() => {
    if (!cyclones.length) return null;
    return [...cyclones].sort((a, b) => (b.windSpeed || 0) - (a.windSpeed || 0))[0];
  }, [cyclones]);

  const highestConfidence = useMemo(() => {
    if (!cyclones.length) return null;
    const validConfidences = cyclones
      .map(c => c.modelConfidence)
      .filter((conf): conf is number => conf !== null && conf > 0);
    return validConfidences.length > 0 ? Math.max(...validConfidences) : null;
  }, [cyclones]);

  const isRiHighRisk = useMemo(() => {
    if (!activeRiPrediction) return false;
    return activeRiPrediction.riskLevel === 'High' || activeRiPrediction.riskLevel === 'Critical' || activeRiPrediction.probability >= 50;
  }, [activeRiPrediction]);

  const highRiskCount = useMemo(() => {
    if (isRiHighRisk) return 1;
    return cyclones.filter(c => c.rapidIntensification).length;
  }, [cyclones, isRiHighRisk]);

  const activeCyclone = useMemo(() => {
    if (activeCycloneId) {
      const found = cyclones.find(c => c.id === activeCycloneId);
      if (found) return found;
    }
    return cyclones.length > 0 ? cyclones[0] : null;
  }, [activeCycloneId, cyclones]);

  const riAlertCyclone = useMemo(() => {
    if (isRiHighRisk) return activeCyclone;
    return cyclones.find(c => c.rapidIntensification) || null;
  }, [cyclones, activeCyclone, isRiHighRisk]);

  return (
    <div className="flex flex-col space-y-4 max-w-7xl mx-auto pb-4">
      
      {/* 1. TOP HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white px-5 py-3.5 rounded-lg border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center space-x-2.5">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">Operational Dashboard</h1>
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
          <p className="text-xs text-slate-500 mt-0.5">Real-time tropical cyclone intelligence</p>
        </div>

        <div className="flex items-center space-x-3 text-xs">
          <div className="flex items-center text-slate-600 bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
            <span className="text-slate-400 mr-1.5 font-medium">Status:</span>
            <span className="flex items-center font-semibold text-emerald-700">
              <CheckCircle2 className="w-3.5 h-3.5 mr-1 text-emerald-600" />
              Operational
            </span>
          </div>

          <div className="flex items-center text-slate-600 bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
            <Clock className="w-3.5 h-3.5 text-slate-400 mr-1.5" />
            <span className="text-slate-400 mr-1 font-medium">Updated:</span>
            <span className="font-semibold text-slate-800">{lastUpdated || 'Just now'}</span>
          </div>
        </div>
      </div>

      {/* 2. KPI SUMMARY ROW (5 Compact Cards - Uniform Height & Alignment) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {/* A. Active Systems */}
        <div className="bg-white p-3 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between h-[88px] hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Active Systems</span>
            <div className="p-1 bg-blue-50 text-blue-600 rounded">
              <Radio className="w-3.5 h-3.5" />
            </div>
          </div>
          <div>
            <div className="text-xl font-bold text-slate-900 leading-none">{cyclones.length}</div>
            <div className="text-[11px] text-slate-500 mt-1">Active Cyclones</div>
          </div>
        </div>

        {/* B. Strongest System */}
        <div className="bg-white p-3 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between h-[88px] hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Strongest System</span>
            <div className="p-1 bg-rose-50 text-rose-600 rounded">
              <Wind className="w-3.5 h-3.5" />
            </div>
          </div>
          <div>
            <div className="text-lg font-bold text-slate-900 leading-none truncate">
              {strongestCyclone?.name || (loading ? '...' : '--')}
            </div>
            <div className="text-[11px] font-semibold text-rose-600 mt-1">
              {formatWindSpeed(strongestCyclone?.windSpeed, '--')}
            </div>
          </div>
        </div>

        {/* C. Highest AI Confidence */}
        <div className="bg-white p-3 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between h-[88px] hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">AI Confidence</span>
            <div className="p-1 bg-indigo-50 text-indigo-600 rounded">
              <BrainCircuit className="w-3.5 h-3.5" />
            </div>
          </div>
          <div>
            <div className="text-base font-bold text-indigo-700 leading-none">
              {highestConfidence !== null ? `${highestConfidence}%` : 'Unavailable'}
            </div>
            <div className="text-[11px] text-slate-500 mt-1">Uncalibrated Model</div>
          </div>
        </div>

        {/* D. High-Risk Systems */}
        <div className="bg-white p-3 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between h-[88px] hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">High-Risk Systems</span>
            <div className="p-1 bg-amber-50 text-amber-600 rounded">
              <AlertTriangle className="w-3.5 h-3.5" />
            </div>
          </div>
          <div>
            <div className="text-xl font-bold text-slate-900 leading-none">{highRiskCount}</div>
            <div className={`text-[11px] font-semibold mt-1 ${highRiskCount > 0 ? 'text-amber-600' : 'text-slate-500'}`}>
              {highRiskCount > 0 ? `${highRiskCount} High Risk` : (cyclones.length > 0 ? 'Nominal Risk' : 'Unavailable')}
            </div>
          </div>
        </div>

        {/* E. Satellite Ingestion Status */}
        <div className="bg-white p-3 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between h-[88px] hover:border-slate-300 transition-colors col-span-2 sm:col-span-1">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Satellite Ingestion</span>
            <div className={`p-1 rounded ${
              ingestionTelemetry?.operational_status === 'AUTOMATED_MOSDAC' ? 'bg-emerald-50 text-emerald-600' :
              ingestionTelemetry?.operational_status === 'INGESTION_FAILED' ? 'bg-rose-50 text-rose-600' :
              ingestionTelemetry?.operational_status === 'OFFLINE_VERIFIED' ? 'bg-indigo-50 text-indigo-600' :
              'bg-slate-100 text-slate-600'
            }`}>
              <Satellite className="w-3.5 h-3.5" />
            </div>
          </div>
          <div>
            <div className="text-xs font-bold text-slate-900 leading-none truncate flex items-center gap-1.5">
              <span className={`w-1.5 h-1.5 rounded-full ${
                ingestionTelemetry?.operational_status === 'AUTOMATED_MOSDAC' ? 'bg-emerald-500' :
                ingestionTelemetry?.operational_status === 'INGESTION_FAILED' ? 'bg-rose-500' :
                ingestionTelemetry?.operational_status === 'OFFLINE_VERIFIED' ? 'bg-indigo-500' :
                'bg-slate-400'
              }`} />
              <span>
                {ingestionTelemetry?.operational_status === 'AUTOMATED_MOSDAC' ? 'AUTOMATED MOSDAC' :
                 ingestionTelemetry?.operational_status === 'OFFLINE_VERIFIED' ? 'OFFLINE VERIFIED' :
                 ingestionTelemetry?.operational_status === 'INGESTION_FAILED' ? 'INGESTION FAILED' :
                 'NOT CONFIGURED'}
              </span>
            </div>
            <div className="text-[10px] text-slate-500 font-medium mt-1 truncate">
              {ingestionTelemetry?.operational_status === 'AUTOMATED_MOSDAC' ? (ingestionTelemetry.last_processed_product || 'Acquired via polling') :
               ingestionTelemetry?.operational_status === 'OFFLINE_VERIFIED' ? 'INSAT-3DS product verified' :
               ingestionTelemetry?.operational_status === 'INGESTION_FAILED' ? (ingestionTelemetry.last_error || 'Poll failed') :
               'Automated polling disabled'}
            </div>
          </div>
        </div>
      </div>

      {/* 6. OPERATIONAL ALERT (If a high-risk system exists) */}
      {riAlertCyclone && (
        <div className="bg-rose-50 border border-rose-200 rounded-lg p-3 shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2.5">
          <div className="flex items-center space-x-2.5">
            <div className="p-1.5 bg-rose-100 text-rose-700 rounded shrink-0">
              <AlertOctagon className="w-4 h-4 animate-pulse" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <span className="text-xs font-bold uppercase tracking-wider text-rose-900">Rapid Intensification Alert</span>
                <span className="px-1.5 py-0.2 text-[10px] font-bold uppercase rounded bg-rose-200 text-rose-900">
                  {activeRiPrediction?.classification 
                    ? activeRiPrediction.classification.toUpperCase() 
                    : (activeRiPrediction?.riskLevel ? `${activeRiPrediction.riskLevel.toUpperCase()} RISK` : 'ELEVATED RISK')}
                </span>
              </div>
              <p className="text-xs text-rose-800 mt-0.5">
                <strong>{riAlertCyclone.name}</strong> shows elevated rapid-intensification risk. Wind: <strong>{formatWindSpeed(riAlertCyclone.windSpeed)}</strong> • Pressure: <strong>{riAlertCyclone.pressure ? `${riAlertCyclone.pressure} hPa` : 'Unavailable'}</strong> • RI Prob: <strong>{activeRiPrediction ? `${activeRiPrediction.probability}%` : 'Elevated'}</strong>
              </p>
            </div>
          </div>
          <Link
            href="/alerts"
            className="shrink-0 px-3 py-1 bg-rose-700 hover:bg-rose-800 text-white text-xs font-semibold rounded shadow-sm transition-colors flex items-center self-end sm:self-center"
          >
            View Analysis
            <ArrowRight className="w-3 h-3 ml-1" />
          </Link>
        </div>
      )}

      {/* 3 & 4. MAIN OPERATIONAL MAP (65%) + CRITICAL INTELLIGENCE PANEL (35%) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        
        {/* MAP CONTAINER (approx 65% width) */}
        <div className="lg:col-span-7 xl:col-span-8 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col overflow-hidden h-[440px]">
          <div className="px-3.5 py-2 bg-slate-900 text-white flex items-center justify-between border-b border-slate-800 shrink-0">
            <div className="flex items-center space-x-2">
              <MapPin className="w-3.5 h-3.5 text-blue-400" />
              <span className="text-xs font-bold tracking-wide uppercase">Operational Geospatial Map</span>
            </div>
            <span className="text-[11px] text-slate-400 font-mono">North Indian Ocean Basin</span>
          </div>

          <div className="flex-1 relative w-full h-full bg-slate-100 min-h-0">
            {loading ? (
              <div className="absolute inset-0 flex items-center justify-center bg-slate-100 animate-pulse text-xs text-slate-500 font-medium">
                Loading geospatial coordinates...
              </div>
            ) : (
              <MapView
                cyclones={cyclones}
                onCycloneSelect={setActiveCycloneId}
                predictedTracks={cyclones
                  .filter(c => c.coordinates && c.movementDirection !== null)
                  .map(c => {
                    const dirRad = (c.movementDirection! * Math.PI) / 180;
                    const dLat = Math.cos(dirRad);
                    const dLon = Math.sin(dirRad);
                    return [
                      [c.coordinates!.lat, c.coordinates!.lon],
                      [c.coordinates!.lat + (dLat * 1.5), c.coordinates!.lon + (dLon * 1.5)],
                      [c.coordinates!.lat + (dLat * 3.0), c.coordinates!.lon + (dLon * 3.0)],
                      [c.coordinates!.lat + (dLat * 5.0), c.coordinates!.lon + (dLon * 5.0)],
                    ] as [number, number][];
                  })}
              />
            )}

            {/* Compact Map Legend Overlay */}
            <div className="absolute bottom-2.5 left-2.5 bg-white/95 backdrop-blur-sm border border-slate-200 rounded p-2 shadow-sm z-[400] text-[10px] space-y-1">
              <div className="font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-0.5">
                Map Legend
              </div>
              <div className="flex items-center space-x-1.5 text-slate-700">
                <span className="w-2 h-2 rounded-full bg-red-600 inline-block"></span>
                <span>Active Cyclone</span>
              </div>
              <div className="flex items-center space-x-1.5 text-slate-700">
                <span className="w-2 h-2 rounded-full bg-amber-500 inline-block"></span>
                <span>High RI Risk</span>
              </div>
              <div className="flex items-center space-x-1.5 text-slate-700">
                <span className="w-2 h-2 rounded-full bg-blue-500 inline-block"></span>
                <span>Moderate Risk</span>
              </div>
              <div className="flex items-center space-x-1.5 text-slate-700">
                <span className="w-3.5 h-0.5 bg-indigo-600 inline-block border-t border-dashed"></span>
                <span>Track Forecast</span>
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT-SIDE "CRITICAL INTELLIGENCE" PANEL (approx 35% width) */}
        <div className="lg:col-span-5 xl:col-span-4 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between overflow-hidden h-[440px]">
          
          {/* Panel Header */}
          <div className="px-3.5 py-2 bg-slate-50 border-b border-slate-200 flex items-center justify-between shrink-0">
            <div className="flex items-center space-x-1.5">
              <Gauge className="w-3.5 h-3.5 text-blue-600" />
              <h2 className="text-xs font-bold text-slate-900 uppercase tracking-wide">Critical Intelligence</h2>
            </div>
            <span className="px-1.5 py-0.5 text-[10px] font-semibold bg-blue-100 text-blue-800 rounded">
              Priority Focus
            </span>
          </div>

          {/* Panel Body */}
          <div className="p-3.5 space-y-3 flex-1 flex flex-col justify-between overflow-y-auto">
            {activeCyclone ? (
              <>
                {/* Cyclone Title & Badges */}
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center space-x-1.5">
                      <h3 className="text-base font-bold text-slate-900 flex items-center">
                        <Wind className="w-4 h-4 text-blue-600 mr-1.5 shrink-0" />
                        {activeCyclone.name || activeCyclone.id}
                      </h3>
                      {activeCyclone.isDemo && (
                        <span className="px-1.5 py-0.2 text-[9px] font-bold uppercase rounded bg-amber-100 text-amber-800 border border-amber-200">
                          Test / Demo
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      {activeCyclone.currentCategory || 'Cyclonic Storm'}
                    </p>
                  </div>

                  {isRiHighRisk ? (
                    <span className="px-2 py-0.5 text-[11px] font-bold rounded bg-rose-100 text-rose-800 border border-rose-200 shrink-0">
                      High Risk
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 text-[11px] font-bold rounded bg-emerald-100 text-emerald-800 border border-emerald-200 shrink-0">
                      Moderate Risk
                    </span>
                  )}
                </div>

                {/* Metrics Grid */}
                <div className="grid grid-cols-2 gap-2">
                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="text-[10px] text-slate-500 font-medium uppercase tracking-wider">Wind Speed</div>
                    <div className="text-sm font-bold text-slate-900 mt-0.5">
                      {formatWindSpeed(activeCyclone.windSpeed, '--')}
                    </div>
                  </div>

                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="text-[10px] text-slate-500 font-medium uppercase tracking-wider">Central Pressure</div>
                    <div className="text-sm font-bold text-slate-900 mt-0.5">
                      {activeCyclone.pressure !== null ? `${activeCyclone.pressure} hPa` : 'Unavailable'}
                    </div>
                  </div>

                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="text-[10px] text-slate-500 font-medium uppercase tracking-wider">AI Confidence</div>
                    <div className="text-xs font-bold text-slate-700 mt-0.5">
                      {activeCyclone.modelConfidence !== null ? `${activeCyclone.modelConfidence}%` : 'Unavailable'}
                    </div>
                  </div>

                  <div className="bg-slate-50 p-2 rounded border border-slate-100">
                    <div className="text-[10px] text-slate-500 font-medium uppercase tracking-wider">Movement</div>
                    <div className="text-xs font-bold text-slate-900 mt-0.5 truncate">
                      {activeCyclone.movementSpeed !== null && activeCyclone.movementDirection !== null
                        ? `${getCompassDirection(activeCyclone.movementDirection)} • ${activeCyclone.movementSpeed} km/h`
                        : 'Unavailable'}
                    </div>
                  </div>
                </div>

                {/* RI & Position Details */}
                <div className="p-2.5 bg-slate-50 rounded border border-slate-200 space-y-1.5 text-xs">
                  <div className="flex justify-between items-center text-[11px]">
                    <span className="text-slate-500">Rapid Intensification:</span>
                    <span className={`font-bold ${isRiHighRisk ? 'text-rose-600' : 'text-emerald-600'}`}>
                      {activeRiPrediction 
                        ? `${activeRiPrediction.classification ? activeRiPrediction.classification.toUpperCase() : `${activeRiPrediction.riskLevel.toUpperCase()} RISK`} (${activeRiPrediction.probability}%)`
                        : (activeCyclone.rapidIntensification !== null ? (activeCyclone.rapidIntensification ? 'HIGH RISK' : 'LOW RISK') : 'Unavailable')}
                    </span>
                  </div>

                  <div className="flex justify-between items-center text-[11px]">
                    <span className="text-slate-500">Estimated Position:</span>
                    <span className="font-semibold text-slate-800">
                      {activeCyclone.coordinates 
                        ? `${activeCyclone.coordinates.lat.toFixed(1)}°N, ${activeCyclone.coordinates.lon.toFixed(1)}°E` 
                        : 'Unavailable'}
                    </span>
                  </div>

                  <div className="flex justify-between items-center text-[11px]">
                    <span className="text-slate-500">Data Provenance:</span>
                    <span className="font-medium text-slate-700">
                      {activeCyclone.source || 'Database Seed'}
                    </span>
                  </div>
                </div>
              </>
            ) : (
              <div className="h-full flex flex-col items-center justify-center text-center p-6 text-slate-400">
                <Wind className="w-8 h-8 mb-2 stroke-1" />
                <p className="text-xs">No active cyclone selected</p>
              </div>
            )}
          </div>

          {/* Primary Action Button */}
          <div className="p-3 bg-slate-50 border-t border-slate-200 shrink-0">
            <Link
              href="/cyclones"
              className="w-full py-2 px-3 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded shadow-sm transition-colors flex items-center justify-center space-x-1.5"
            >
              <span>View Cyclone Intelligence</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </div>

      {/* 5. ACTIVE CYCLONES TABLE */}
      <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">Active Cyclone Systems</h3>
            <p className="text-[11px] text-slate-500">Select a cyclone system to focus geospatial tracking and intelligence</p>
          </div>
          <span className="px-2 py-0.5 text-[11px] font-semibold bg-slate-200 text-slate-700 rounded">
            {cyclones.length} Monitored
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="bg-slate-50/70 border-b border-slate-200 text-slate-500 uppercase tracking-wider font-semibold text-[10px]">
                <th className="px-4 py-2.5">Cyclone</th>
                <th className="px-4 py-2.5">Intensity</th>
                <th className="px-4 py-2.5 text-right">Pressure</th>
                <th className="px-4 py-2.5">Location</th>
                <th className="px-4 py-2.5 text-center">AI Confidence</th>
                <th className="px-4 py-2.5 text-center">RI Risk</th>
                <th className="px-4 py-2.5 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {cyclones.length === 0 && !loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-6 text-center text-slate-400">
                    No active cyclones currently tracked in this basin.
                  </td>
                </tr>
              ) : (
                cyclones.map((c) => {
                  const isSelected = activeCycloneId === c.id;
                  return (
                    <tr
                      key={c.id}
                      onClick={() => setActiveCycloneId(c.id)}
                      className={`cursor-pointer transition-colors hover:bg-blue-50/60 ${
                        isSelected ? 'bg-blue-50/90 font-medium' : ''
                      }`}
                    >
                      <td className="px-4 py-2.5 text-slate-900 font-bold flex items-center">
                        <Wind className="w-3.5 h-3.5 text-blue-600 mr-2 shrink-0" />
                        <span>{c.name || c.id}</span>
                        {isSelected && (
                          <span className="ml-2 w-1.5 h-1.5 rounded-full bg-blue-600"></span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-slate-800">
                        <div className="font-semibold">{formatWindSpeed(c.windSpeed, '--')}</div>
                        <div className="text-[10px] text-slate-500 truncate max-w-[160px]">{c.currentCategory}</div>
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-700 font-mono">
                        {c.pressure !== null ? `${c.pressure} hPa` : '--'}
                      </td>
                      <td className="px-4 py-2.5 text-slate-600">
                        {c.coordinates 
                          ? `${c.coordinates.lat.toFixed(1)}°N, ${c.coordinates.lon.toFixed(1)}°E` 
                          : 'Unavailable'}
                      </td>
                      <td className="px-4 py-2.5 text-center">
                        {c.modelConfidence !== null ? (
                          <span className={`inline-flex items-center px-1.5 py-0.2 rounded text-[10px] font-semibold ${
                            c.modelConfidence >= 85 ? 'bg-indigo-50 text-indigo-700 border border-indigo-200' :
                            c.modelConfidence >= 70 ? 'bg-yellow-50 text-yellow-700 border border-yellow-200' :
                            'bg-slate-100 text-slate-700'
                          }`}>
                            {c.modelConfidence}%
                          </span>
                        ) : (
                          <span className="text-slate-400">--</span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-center">
                        {isRiHighRisk || c.rapidIntensification ? (
                          <span className="inline-flex items-center px-1.5 py-0.2 rounded text-[10px] font-bold bg-rose-100 text-rose-700 border border-rose-200">
                            HIGH
                          </span>
                        ) : (
                          <span className="inline-flex items-center px-1.5 py-0.2 rounded text-[10px] font-semibold bg-emerald-100 text-emerald-700 border border-emerald-200">
                            LOW
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-medium bg-amber-50 text-amber-800 border border-amber-200">
                          {c.isDemo ? 'Test / Demo' : 'Active'}
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 7. DATA / MODEL TRUST INDICATOR (Bottom Compact Strip) */}
      <div className="bg-white px-3.5 py-2 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-2 text-[11px] text-slate-500">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <div className="flex items-center">
            <Database className="w-3 h-3 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Data Provenance:</span>
            <span className="font-semibold text-slate-700">Database Seed (Satellite Awaiting API)</span>
          </div>

          <div className="hidden sm:inline text-slate-300">•</div>

          <div className="flex items-center">
            <BrainCircuit className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Model Engine:</span>
            <span className="font-semibold text-slate-700">Shakti-AI PyTorch Models (Active)</span>
          </div>
        </div>

        <div className="flex items-center gap-x-3">
          <div>
            <span className="text-slate-400 mr-1">Last Processed:</span>
            <span className="font-semibold text-slate-700">{lastUpdated || 'Real-time'}</span>
          </div>

          <div className="hidden sm:inline text-slate-300">•</div>

          <div className="flex items-center text-slate-600 font-semibold">
            <ShieldCheck className="w-3.5 h-3.5 mr-1 text-slate-500" />
            <span>Uncalibrated Confidence</span>
          </div>
        </div>
      </div>

    </div>
  );
}
