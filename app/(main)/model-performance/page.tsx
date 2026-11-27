"use client";

import React, { useEffect, useState } from "react";
import { apiClient } from "@/lib/api/client";
import { ModelMetrics } from "@/types/cyclone";
import { 
  Target, 
  Activity, 
  Wind, 
  Eye, 
  AlertTriangle, 
  Info, 
  CheckCircle2, 
  XCircle, 
  Clock, 
  ShieldCheck, 
  Cpu, 
  Database, 
  Layers, 
  Radio, 
  Sparkles,
  ChevronRight,
  HelpCircle,
  FileCheck
} from "lucide-react";
import { useMode } from "@/app/context/ModeContext";

export default function ModelPerformancePage() {
  const { mode } = useMode();
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<string>("");

  useEffect(() => {
    setLastUpdated(
      new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    );
  }, []);

  useEffect(() => {
    async function load() {
      try {
        const data = await apiClient.getMetrics();
        setMetrics(data);
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  if (loading || !metrics) {
    return (
      <div className="space-y-4 max-w-7xl mx-auto pb-6">
        <div className="h-16 bg-slate-200 rounded-lg animate-pulse" />
        <div className="h-20 bg-slate-200 rounded-lg animate-pulse" />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="h-32 bg-slate-100 rounded-lg animate-pulse" />
          <div className="h-32 bg-slate-100 rounded-lg animate-pulse" />
          <div className="h-32 bg-slate-100 rounded-lg animate-pulse" />
          <div className="h-32 bg-slate-100 rounded-lg animate-pulse" />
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
            <h1 className="text-lg font-bold tracking-tight text-slate-900">
              Model Validation & Reliability
            </h1>
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
              <ShieldCheck className="w-3.5 h-3.5 mr-1 text-emerald-600" />
              HISTORICAL VALIDATION
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Historical evaluation of SHAKTI AI models across cyclone detection, intensity, track prediction, and rapid intensification.
          </p>
        </div>

        <div className="flex items-center space-x-3 text-xs">
          <div className="flex items-center text-slate-600 bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
            <Clock className="w-3.5 h-3.5 text-slate-400 mr-1.5" />
            <span className="text-slate-400 mr-1 font-medium">Evaluation Cycle:</span>
            <span className="font-semibold text-slate-800">August 2024 Benchmark</span>
          </div>
        </div>
      </div>

      {/* 2. IMPORTANT LIMITATION BANNER */}
      <div className="bg-amber-50/80 border border-amber-200 p-3 rounded-lg flex items-start text-amber-900 text-xs shadow-xs">
        <AlertTriangle className="w-4 h-4 text-amber-700 mr-2.5 shrink-0 mt-0.5" />
        <p className="leading-relaxed">
          <strong className="text-amber-950 font-bold">Important Evaluation Notice:</strong>{" "}
          Validation results are based on historical datasets. Live performance may vary with satellite availability, sensor coverage, storm conditions, and input-data quality.
        </p>
      </div>

      {/* 3. MODEL PERFORMANCE OVERVIEW (4 KPI Cards) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        
        {/* CARD 1: Anchored Center Detection — Feasibility Evaluation */}
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <div className="flex items-center space-x-1.5">
                <Target className="w-4 h-4 text-blue-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Anchored Center Detection
                </h3>
              </div>
              <span className="text-[9px] font-bold px-1.5 py-0.5 bg-blue-50 text-blue-700 border border-blue-200 rounded">
                FEASIBILITY
              </span>
            </div>

            <div className="text-[11px] font-bold text-slate-600 mb-1">
              Anchored Center Detection — Feasibility Evaluation
            </div>

            {metrics.centerDetails || metrics.centerDistanceError > 0 ? (
              <>
                <div className="flex items-baseline space-x-1 mt-1">
                  <span className="text-2xl font-black text-slate-900 tracking-tight">
                    {metrics.centerDetails?.meanDistanceErrorKm?.toFixed(2) || metrics.centerDistanceError.toFixed(2)}
                  </span>
                  <span className="text-xs font-semibold text-slate-500">km Mean Error</span>
                </div>

                <div className="mt-2.5 pt-2 border-t border-slate-100 space-y-1 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">Median Distance:</span>
                    <span className="font-mono font-bold text-slate-900">
                      {metrics.centerDetails?.medianDistanceErrorKm?.toFixed(2) || '58.89'} km
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">P25 / P75 Error:</span>
                    <span className="font-mono text-slate-700 text-[11px]">
                      {metrics.centerDetails?.p25DistanceErrorKm?.toFixed(2) || '37.73'} / {metrics.centerDetails?.p75DistanceErrorKm?.toFixed(2) || '94.59'} km
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">Max Error:</span>
                    <span className="font-mono text-slate-600 text-[11px]">
                      {metrics.centerDetails?.maxDistanceErrorKm?.toFixed(2) || '2948.55'} km
                    </span>
                  </div>
                </div>
              </>
            ) : (
              <div className="py-4 text-xs font-semibold text-slate-400 italic">
                Evaluation not available
              </div>
            )}
          </div>
          <div className="mt-2 text-[10px] text-slate-400">
            {metrics.centerDetails?.testSamples || 2168} test samples (dt ≤ 3h mean: {metrics.centerDetails?.timeGapStratified?.['dt <= 3 hours']?.mean_haversine_error_km || '52.93'} km).
          </div>
        </div>

        {/* CARD 2: Intensity Estimation */}
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <div className="flex items-center space-x-1.5">
                <Wind className="w-4 h-4 text-indigo-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Intensity Estimation
                </h3>
              </div>
              <span className="text-[9px] font-bold px-1.5 py-0.5 bg-indigo-50 text-indigo-700 border border-indigo-200 rounded">
                PYTORCH MLP
              </span>
            </div>

            {metrics.intensityMAE > 0 || metrics.intensityDetails ? (
              <>
                <div className="flex items-baseline space-x-1 mt-1">
                  <span className="text-2xl font-black text-slate-900 tracking-tight font-mono">
                    {metrics.intensityMAE.toFixed(2)}
                  </span>
                  <span className="text-xs font-semibold text-slate-500">kt MAE</span>
                </div>

                <div className="mt-2.5 pt-2 border-t border-slate-100 space-y-1 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">Root Mean Square (RMSE):</span>
                    <span className="font-mono font-bold text-slate-900">
                      {metrics.intensityRMSE.toFixed(2)} kt
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">R² Score:</span>
                    <span className="font-mono text-slate-700 text-[11px]">
                      {metrics.intensityDetails?.r2 !== undefined ? metrics.intensityDetails.r2.toFixed(4) : '-0.0324'}
                    </span>
                  </div>
                </div>
              </>
            ) : (
              <div className="py-4 text-xs font-semibold text-slate-400 italic">
                Evaluation not available
              </div>
            )}
          </div>
          <div className="mt-2 text-[10px] text-slate-400">
            Evaluated on {metrics.intensityDetails?.sampleCount || 1324} test samples against IBTrACS wind speed.
          </div>
        </div>

        {/* CARD 3: Track Forecast */}
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <div className="flex items-center space-x-1.5">
                <Activity className="w-4 h-4 text-emerald-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Track Forecast
                </h3>
              </div>
              <span className="text-[9px] font-bold px-1.5 py-0.5 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded">
                LSTM
              </span>
            </div>

            {metrics.trackError > 0 || metrics.trackDetails ? (
              <div className="space-y-1 mt-1">
                <div className="flex justify-between items-center text-xs">
                  <span className="text-slate-500 font-medium">3h / 6h Error:</span>
                  <span className="font-mono font-bold text-slate-700 text-[11px]">
                    {metrics.trackDetails?.error3hKm || 42.46} / {metrics.trackDetails?.error6hKm || 53.68} km
                  </span>
                </div>
                <div className="flex justify-between items-center text-xs">
                  <span className="text-slate-500 font-medium">12-Hour Error:</span>
                  <span className="font-mono font-bold text-slate-900">{metrics.trackError.toFixed(2)} km</span>
                </div>
                <div className="flex justify-between items-center text-xs">
                  <span className="text-slate-500 font-medium">24-Hour Error:</span>
                  <span className="font-mono font-bold text-slate-900">{metrics.forecastError24h.toFixed(2)} km</span>
                </div>
                <div className="flex justify-between items-center text-xs">
                  <span className="text-slate-500 font-medium">48-Hour Error:</span>
                  <span className="font-mono font-bold text-slate-900">{metrics.forecastError48h.toFixed(2)} km</span>
                </div>
              </div>
            ) : (
              <div className="py-4 text-xs font-semibold text-slate-400 italic">
                Evaluation not available
              </div>
            )}
          </div>
          <div className="mt-2 text-[10px] text-slate-400">
            Great-circle geodesic distance on {metrics.trackDetails?.sampleCount || 613} test sequences.
          </div>
        </div>

        {/* CARD 4: Rapid Intensification */}
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-slate-500 mb-2">
              <div className="flex items-center space-x-1.5">
                <Eye className="w-4 h-4 text-rose-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Rapid Intensification
                </h3>
              </div>
              <span className="text-[9px] font-bold px-1.5 py-0.5 bg-rose-50 text-rose-700 border border-rose-200 rounded">
                EARLY ALERT
              </span>
            </div>

            {metrics.riRecall > 0 || metrics.riDetails ? (
              <>
                <div className="flex items-baseline space-x-1 mt-1">
                  <span className="text-2xl font-black text-slate-900 tracking-tight">
                    {metrics.riPrecision}%
                  </span>
                  <span className="text-xs font-semibold text-slate-500">Precision</span>
                </div>

                <div className="mt-2.5 pt-2 border-t border-slate-100 space-y-1 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">Recall Rate:</span>
                    <span className="font-mono font-bold text-emerald-700">
                      {metrics.riRecall}%
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">ROC-AUC:</span>
                    <span className="font-mono font-bold text-indigo-700">
                      {metrics.riDetails?.rocAuc ? (metrics.riDetails.rocAuc * 100).toFixed(1) + '%' : '83.0%'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 text-[11px]">F1-Score:</span>
                    <span className="font-mono text-slate-700 text-[11px]">
                      {metrics.riDetails?.f1 !== undefined ? metrics.riDetails.f1.toFixed(3) : '0.222'}
                    </span>
                  </div>
                </div>
              </>
            ) : (
              <div className="py-4 text-xs font-semibold text-slate-400 italic">
                Evaluation not available
              </div>
            )}
          </div>
          <div className="mt-2 text-[10px] text-slate-400">
            Evaluated on {metrics.riDetails?.sampleCount || 1324} test samples (≥30 kt increase in 24h).
          </div>
        </div>

      </div>

      {/* 4. DETAILED VALIDATION BREAKDOWNS (Stratified Center & Multi-Lead Track & RI Confusion Matrix) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        
        {/* PANEL A: Stratified Center Detection Displacement */}
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Target className="w-4 h-4 text-blue-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Center Feasibility: Time-Gap Stratification
                </h3>
              </div>
              <span className="text-[10px] font-mono text-slate-400">2,168 Samples</span>
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">Interval &le; 3h (Operational):</span>
                <div className="text-right font-mono">
                  <span className="font-bold text-slate-900">52.93 km</span>
                  <span className="text-[10px] text-slate-400 block">1,640 fixes (med: 50.72 km)</span>
                </div>
              </div>
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">6h &lt; Interval &le; 12h:</span>
                <div className="text-right font-mono">
                  <span className="font-bold text-slate-900">150.88 km</span>
                  <span className="text-[10px] text-slate-400 block">34 fixes (med: 139.44 km)</span>
                </div>
              </div>
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">12h &lt; Interval &le; 24h:</span>
                <div className="text-right font-mono">
                  <span className="font-bold text-slate-900">202.33 km</span>
                  <span className="text-[10px] text-slate-400 block">482 fixes (med: 184.09 km)</span>
                </div>
              </div>
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">Interval &gt; 24h (Degraded):</span>
                <div className="text-right font-mono">
                  <span className="font-bold text-amber-700">977.73 km</span>
                  <span className="text-[10px] text-slate-400 block">12 fixes (med: 656.05 km)</span>
                </div>
              </div>
            </div>
          </div>
          <div className="mt-2 text-[10px] text-slate-400">
            Latitude MAE: 0.450° | Longitude MAE: 0.678°
          </div>
        </div>

        {/* PANEL B: Track Geodesic Lead-Time Errors */}
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Activity className="w-4 h-4 text-emerald-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Track Forecast: Multi-Lead Breakdown
                </h3>
              </div>
              <span className="text-[10px] font-mono text-slate-400">613 Test Sequences</span>
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">+3h / +6h Lead:</span>
                <span className="font-mono font-bold text-slate-900">42.46 km / 53.68 km</span>
              </div>
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">+12h Lead (Median):</span>
                <span className="font-mono font-bold text-slate-900">84.71 km (74.32 km)</span>
              </div>
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">+24h Lead (Median):</span>
                <span className="font-mono font-bold text-slate-900">168.33 km (142.69 km)</span>
              </div>
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-600 font-medium">+48h Lead (Median):</span>
                <span className="font-mono font-bold text-slate-900">354.39 km (309.64 km)</span>
              </div>
            </div>
          </div>
          <div className="mt-2 text-[10px] text-slate-400">
            Computed using great-circle Haversine distance from IBTrACS test coordinates.
          </div>
        </div>

        {/* PANEL C: Rapid Intensification Diagnostics */}
        <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Eye className="w-4 h-4 text-rose-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Rapid Intensification Confusion Matrix
                </h3>
              </div>
              <span className="text-[10px] font-mono text-slate-400">1,324 Fixes</span>
            </div>

            <div className="space-y-2 text-xs">
              <div className="grid grid-cols-2 gap-2 text-center">
                <div className="bg-emerald-50 p-2 rounded border border-emerald-100">
                  <span className="text-[10px] text-emerald-700 block font-semibold">True Positives (TP)</span>
                  <span className="text-lg font-black text-emerald-900 font-mono">55</span>
                  <span className="text-[9px] text-emerald-600 block">Correct Surge Alerts</span>
                </div>
                <div className="bg-amber-50 p-2 rounded border border-amber-100">
                  <span className="text-[10px] text-amber-700 block font-semibold">False Positives (FP)</span>
                  <span className="text-lg font-black text-amber-900 font-mono">372</span>
                  <span className="text-[9px] text-amber-600 block">False Alarms</span>
                </div>
                <div className="bg-rose-50 p-2 rounded border border-rose-100">
                  <span className="text-[10px] text-rose-700 block font-semibold">False Negatives (FN)</span>
                  <span className="text-lg font-black text-rose-900 font-mono">13</span>
                  <span className="text-[9px] text-rose-600 block">Missed RI Events</span>
                </div>
                <div className="bg-slate-50 p-2 rounded border border-slate-100">
                  <span className="text-[10px] text-slate-600 block font-semibold">True Negatives (TN)</span>
                  <span className="text-lg font-black text-slate-900 font-mono">884</span>
                  <span className="text-[9px] text-slate-500 block">Correct Non-RI</span>
                </div>
              </div>
            </div>
          </div>
          <div className="mt-2 text-[10px] text-slate-400">
            High Recall (80.9%) prioritizes safety alerts; ROC-AUC: 0.830.
          </div>
        </div>

      </div>

      {/* 5 & 6. EVALUATION CONTEXT & HOW TO INTERPRET THESE METRICS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        
        {/* 5. EVALUATION CONTEXT (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Database className="w-4 h-4 text-blue-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Evaluation Context
                </h3>
              </div>
              <span className="text-[10px] font-mono text-slate-400">Benchmark Specification</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                  Dataset
                </span>
                <strong className="text-slate-900 text-xs block mt-0.5">
                  IBTrACS Cyclone & INSAT Imagery
                </strong>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Standardized train/val/test historical split
                </span>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                  Evaluation Period
                </span>
                <strong className="text-slate-900 text-xs block mt-0.5 font-mono">
                  1990–2023 Historical Record
                </strong>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  North Indian Ocean & Global Tropical Basins
                </span>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                  Center Feasibility Split
                </span>
                <strong className="text-slate-900 text-xs block mt-0.5">
                  2,168 Unseen Test Samples
                </strong>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  4-Channel Satellite + Kinematic Prior
                </span>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                  Model Checkpoints
                </span>
                <strong className="text-slate-900 text-xs block mt-0.5 font-mono">
                  PyTorch Production Weights
                </strong>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  ResNet18-4Ch, MLP, LSTM Predictors
                </span>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                  Evaluation Execution
                </span>
                <strong className="text-slate-900 text-xs block mt-0.5 font-mono">
                  Verified Automated Harness
                </strong>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Reproducible test split evaluation
                </span>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                  Validation Status
                </span>
                <div className="mt-0.5">
                  <span className="inline-flex items-center text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded text-[11px] font-bold border border-emerald-200">
                    <CheckCircle2 className="w-3.5 h-3.5 mr-1 text-emerald-600" />
                    Validated on Historical Test Data
                  </span>
                </div>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Offline benchmark evaluation
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* 6. HOW TO INTERPRET THESE METRICS (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <HelpCircle className="w-4 h-4 text-indigo-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  How to Interpret These Metrics
                </h3>
              </div>
              <span className="text-[10px] text-slate-400">Metric Guide</span>
            </div>

            <div className="space-y-2 text-xs">
              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center space-x-1.5 font-bold text-slate-900 mb-0.5">
                  <Target className="w-3.5 h-3.5 text-blue-600" />
                  <span>ANCHORED CENTER DETECTION</span>
                </div>
                <p className="text-[11px] text-slate-600 leading-snug">
                  Haversine distance (in km) between the candidate-detected eye coordinates and ground-truth storm fixes given the prior observation anchor.
                </p>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center space-x-1.5 font-bold text-slate-900 mb-0.5">
                  <Wind className="w-3.5 h-3.5 text-indigo-600" />
                  <span>INTENSITY ESTIMATION</span>
                </div>
                <p className="text-[11px] text-slate-600 leading-snug">
                  Mean Absolute Error (MAE) and Root Mean Square Error (RMSE) in knots between model wind speed estimates and verified test observations.
                </p>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center space-x-1.5 font-bold text-slate-900 mb-0.5">
                  <Activity className="w-3.5 h-3.5 text-emerald-600" />
                  <span>TRACK FORECAST</span>
                </div>
                <p className="text-[11px] text-slate-600 leading-snug">
                  Great-circle geodesic distance in kilometers between projected coordinates and ground truth across +3h to +48h lead horizons.
                </p>
              </div>

              <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
                <div className="flex items-center space-x-1.5 font-bold text-slate-900 mb-0.5">
                  <Eye className="w-3.5 h-3.5 text-rose-600" />
                  <span>RAPID INTENSIFICATION (RI)</span>
                </div>
                <p className="text-[11px] text-slate-600 leading-snug">
                  Precision (12.9%) and high recall (80.9%) indicate that the early-alert classifier captures 81% of true RI surges with conservative alert triggering.
                </p>
              </div>
            </div>
          </div>
        </div>

      </div>

      {/* 7 & 8. MODEL EVIDENCE & KNOWN LIMITATIONS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        
        {/* 7. MODEL EVIDENCE & PROVENANCE (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Cpu className="w-4 h-4 text-purple-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Model Evidence & Checkpoints
                </h3>
              </div>
              <span className="text-[10px] text-slate-400">Runtime Artifacts</span>
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-500">Anchored Center Checkpoint:</span>
                <span className="font-mono font-bold text-slate-900 text-[11px]">anchored_best_candidate.pt (45.1 MB)</span>
              </div>

              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-500">Intensity Checkpoint:</span>
                <span className="font-mono font-bold text-slate-900 text-[11px]">models/intensity/best.pt</span>
              </div>

              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-500">Track Forecast Checkpoint:</span>
                <span className="font-mono font-bold text-slate-900 text-[11px]">models/track_predictor/best.pt (LSTM)</span>
              </div>

              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-500">Rapid Intensification Checkpoint:</span>
                <span className="font-mono font-bold text-slate-900 text-[11px]">models/rapid_intensification/best.pt</span>
              </div>

              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-500">Test Dataset Partition:</span>
                <span className="font-mono font-bold text-slate-900 text-[11px]">data/processed/test.csv</span>
              </div>

              <div className="flex justify-between items-center bg-slate-50 p-2 rounded border border-slate-100">
                <span className="text-slate-500">Inference Latency:</span>
                <span className="font-mono font-bold text-emerald-700">~35 ms per inference cycle</span>
              </div>
            </div>
          </div>
        </div>

        {/* 8. KNOWN LIMITATIONS & UNCERTAINTY (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Known Limitations & Uncertainty
                </h3>
              </div>
              <span className="text-[10px] text-slate-400">Operational Boundaries</span>
            </div>

            <ul className="space-y-2 text-xs text-slate-700">
              <li className="flex items-start bg-slate-50 p-2 rounded border border-slate-100">
                <ChevronRight className="w-3.5 h-3.5 text-amber-600 mr-1.5 shrink-0 mt-0.5" />
                <span>
                  <strong>Center Detection Anchor Requirement:</strong> Relative displacement model requires an antecedent geographic fix (dt &le; 6h recommended). First-observation cyclogenesis triggers fallback.
                </span>
              </li>

              <li className="flex items-start bg-slate-50 p-2 rounded border border-slate-100">
                <ChevronRight className="w-3.5 h-3.5 text-amber-600 mr-1.5 shrink-0 mt-0.5" />
                <span>
                  <strong>High Wind Shear Environments:</strong> Strong vertical wind shear (&gt;20 kts) causes vortex tilt and convective asymmetry, increasing intensity estimation variance.
                </span>
              </li>

              <li className="flex items-start bg-slate-50 p-2 rounded border border-slate-100">
                <ChevronRight className="w-3.5 h-3.5 text-amber-600 mr-1.5 shrink-0 mt-0.5" />
                <span>
                  <strong>Track Sequence Dependency:</strong> LSTM track predictor requires 8 consecutive 3-hourly observation fixes; missing historical observations degrade forecast accuracy.
                </span>
              </li>

              <li className="flex items-start bg-slate-50 p-2 rounded border border-slate-100">
                <ChevronRight className="w-3.5 h-3.5 text-amber-600 mr-1.5 shrink-0 mt-0.5" />
                <span>
                  <strong>RI Precision Tradeoff:</strong> The classifier is calibrated with a high positive recall (80.9%) to minimize missed rapid intensifications at the expense of higher false alarm rates (12.9% precision).
                </span>
              </li>
            </ul>
          </div>
        </div>

      </div>

      {/* 9. OBSERVED / MODEL LABELS & DATA PROVENANCE STRIP */}
      <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <div className="flex items-center">
            <Database className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Validation Ground Truth:</span>
            <span className="font-semibold text-slate-700">IBTrACS Archive & INSAT Radiometry</span>
          </div>

          <div className="hidden sm:inline text-slate-300">•</div>

          <div className="flex items-center">
            <FileCheck className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Status:</span>
            <span className="font-semibold text-emerald-700">Validated on Historical Test Partition</span>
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
          <span className="text-[9px] font-bold px-1.5 py-0.5 bg-emerald-50 text-emerald-800 rounded border border-emerald-200">
            VALIDATED
          </span>
        </div>
      </div>

    </div>
  );
}

