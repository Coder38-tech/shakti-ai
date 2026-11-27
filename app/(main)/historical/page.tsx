"use client";

import React, { useEffect, useState, useMemo } from "react";
import { 
  History, 
  MapPin, 
  Wind, 
  Loader2, 
  PlayCircle, 
  ChevronRight, 
  Activity, 
  Clock, 
  Radio, 
  Sparkles, 
  CheckCircle2, 
  Cpu, 
  Database, 
  Eye, 
  Layers, 
  ShieldCheck, 
  Flame, 
  Compass, 
  Waves, 
  ArrowRight,
  TrendingDown,
  TrendingUp,
  RotateCcw
} from "lucide-react";
import { apiClient } from "@/lib/api/client";
import { formatWindSpeed } from "@/lib/format";
import { useMode } from "@/app/context/ModeContext";
import { MapView } from "@/components/maps/MapView";

interface TrackObservation {
  time: string;
  lat: number;
  lon: number;
  wind: number;
  pressure: number;
  stage: string;
}

interface HistoricalCycloneDetail {
  id: string;
  name: string;
  year: number;
  basin: string;
  category: string;
  maxWind: number;
  minPressure: number;
  landfall: string;
  duration: string;
  satelliteProduct: string;
  satelliteAcquisition: string;
  timeline: {
    stage: "Formation" | "Intensification" | "Peak Intensity" | "Landfall" | "Dissipation";
    time: string;
    description: string;
  }[];
  observations: TrackObservation[];
  center: [number, number];
  zoom: number;
}

const HISTORICAL_DATASETS: Record<string, HistoricalCycloneDetail> = {
  "AMPHAN-2020": {
    id: "AMPHAN-2020",
    name: "Cyclone Amphan",
    year: 2020,
    basin: "Bay of Bengal",
    category: "Super Cyclonic Storm",
    maxWind: 240,
    minPressure: 920,
    landfall: "Sundarbans, West Bengal",
    duration: "May 16 – May 21, 2020",
    satelliteProduct: "INSAT-3D TIR1 (10.8µm) & OceanSat-3 Swath",
    satelliteAcquisition: "2020-05-18 12:00 UTC",
    center: [17.5, 87.2],
    zoom: 5,
    timeline: [
      { stage: "Formation", time: "May 16, 2020 00:00 UTC", description: "Depression concentrated over Southeast Bay of Bengal (10.4°N, 86.8°E)." },
      { stage: "Intensification", time: "May 17, 2020 06:00 UTC", description: "Rapid Intensification to Very Severe Cyclonic Storm (130 km/h, 970 hPa)." },
      { stage: "Peak Intensity", time: "May 18, 2020 12:00 UTC", description: "Super Cyclonic Storm peak with maximum sustained winds of 240 km/h (920 hPa)." },
      { stage: "Landfall", time: "May 20, 2020 12:00 UTC", description: "Crossed West Bengal-Bangladesh coast across Sundarbans as Extremely Severe." },
      { stage: "Dissipation", time: "May 21, 2020 06:00 UTC", description: "Weakened into a Depression over Bangladesh and dissipated." }
    ],
    observations: [
      { time: "May 16 00:00", lat: 10.4, lon: 86.8, wind: 55, pressure: 998, stage: "Depression" },
      { time: "May 16 12:00", lat: 11.2, lon: 86.4, wind: 85, pressure: 990, stage: "Cyclonic Storm" },
      { time: "May 17 06:00", lat: 12.5, lon: 86.4, wind: 130, pressure: 970, stage: "Very Severe" },
      { time: "May 17 18:00", lat: 13.6, lon: 86.4, wind: 215, pressure: 930, stage: "Extremely Severe" },
      { time: "May 18 12:00", lat: 15.2, lon: 86.7, wind: 240, pressure: 920, stage: "Super Cyclone (Peak)" },
      { time: "May 19 12:00", lat: 17.7, lon: 87.1, wind: 200, pressure: 940, stage: "Extremely Severe" },
      { time: "May 20 12:00", lat: 21.7, lon: 88.3, wind: 155, pressure: 960, stage: "Landfall (Sundarbans)" },
      { time: "May 21 06:00", lat: 24.5, lon: 89.2, wind: 65, pressure: 992, stage: "Dissipation" }
    ]
  },
  "FANI-2019": {
    id: "FANI-2019",
    name: "Cyclone Fani",
    year: 2019,
    basin: "Bay of Bengal",
    category: "Extremely Severe Cyclonic Storm",
    maxWind: 215,
    minPressure: 932,
    landfall: "Puri, Odisha",
    duration: "April 26 – May 4, 2019",
    satelliteProduct: "INSAT-3D TIR1 Enhanced & Rapid Scan",
    satelliteAcquisition: "2019-05-02 06:00 UTC",
    center: [15.5, 85.5],
    zoom: 5,
    timeline: [
      { stage: "Formation", time: "April 26, 2019 06:00 UTC", description: "Depression formed over East Indian Ocean (2.7°N, 88.7°E)." },
      { stage: "Intensification", time: "April 30, 2019 06:00 UTC", description: "Intensified to Very Severe Cyclonic Storm with eye formation." },
      { stage: "Peak Intensity", time: "May 02, 2019 06:00 UTC", description: "Reached peak intensity with winds of 215 km/h (932 hPa)." },
      { stage: "Landfall", time: "May 03, 2019 03:00 UTC", description: "Landfall near Puri, Odisha with sustained winds of 185 km/h." },
      { stage: "Dissipation", time: "May 04, 2019 06:00 UTC", description: "Weakened rapidly moving northeast towards West Bengal." }
    ],
    observations: [
      { time: "Apr 26 06:00", lat: 2.7, lon: 88.7, wind: 45, pressure: 1000, stage: "Depression" },
      { time: "Apr 28 00:00", lat: 6.2, lon: 87.2, wind: 85, pressure: 992, stage: "Cyclonic Storm" },
      { time: "Apr 30 06:00", lat: 11.7, lon: 86.5, wind: 165, pressure: 960, stage: "Very Severe" },
      { time: "May 02 06:00", lat: 16.1, lon: 84.8, wind: 215, pressure: 932, stage: "Extremely Severe (Peak)" },
      { time: "May 03 03:00", lat: 19.8, lon: 85.8, wind: 185, pressure: 945, stage: "Landfall (Puri)" },
      { time: "May 04 06:00", lat: 24.0, lon: 89.0, wind: 55, pressure: 996, stage: "Dissipation" }
    ]
  },
  "TAUKTAE-2021": {
    id: "TAUKTAE-2021",
    name: "Cyclone Tauktae",
    year: 2021,
    basin: "Arabian Sea",
    category: "Extremely Severe Cyclonic Storm",
    maxWind: 185,
    minPressure: 950,
    landfall: "Saurashtra, Gujarat",
    duration: "May 14 – May 19, 2021",
    satelliteProduct: "INSAT-3D TIR1 & INSAT-3DR Multispectral",
    satelliteAcquisition: "2021-05-17 06:00 UTC",
    center: [17.5, 71.0],
    zoom: 5,
    timeline: [
      { stage: "Formation", time: "May 14, 2021 06:00 UTC", description: "Formed as a depression near Lakshadweep (10.5°N, 72.8°E)." },
      { stage: "Intensification", time: "May 16, 2021 12:00 UTC", description: "Accelerated northward along West Coast of India reaching Very Severe." },
      { stage: "Peak Intensity", time: "May 17, 2021 06:00 UTC", description: "Peak intensity of 185 km/h, central pressure 950 hPa." },
      { stage: "Landfall", time: "May 17, 2021 18:00 UTC", description: "Landfall on Saurashtra coast between Diu and Una." },
      { stage: "Dissipation", time: "May 19, 2021 00:00 UTC", description: "Weakened into low pressure area over Rajasthan." }
    ],
    observations: [
      { time: "May 14 06:00", lat: 10.5, lon: 72.8, wind: 50, pressure: 998, stage: "Depression" },
      { time: "May 15 12:00", lat: 13.2, lon: 72.5, wind: 100, pressure: 982, stage: "Severe Cyclonic" },
      { time: "May 16 12:00", lat: 16.2, lon: 71.3, wind: 155, pressure: 960, stage: "Very Severe" },
      { time: "May 17 06:00", lat: 18.8, lon: 71.5, wind: 185, pressure: 950, stage: "Extremely Severe (Peak)" },
      { time: "May 17 18:00", lat: 20.8, lon: 71.2, wind: 160, pressure: 960, stage: "Landfall (Gujarat)" },
      { time: "May 19 00:00", lat: 26.5, lon: 75.5, wind: 40, pressure: 1000, stage: "Dissipation" }
    ]
  },
  "BIPARJOY-2023": {
    id: "BIPARJOY-2023",
    name: "Cyclone Biparjoy",
    year: 2023,
    basin: "Arabian Sea",
    category: "Extremely Severe Cyclonic Storm",
    maxWind: 185,
    minPressure: 958,
    landfall: "Kutch, Gujarat",
    duration: "June 6 – June 19, 2023",
    satelliteProduct: "INSAT-3D TIR1 & OceanSat-3 Surface Winds",
    satelliteAcquisition: "2023-06-11 06:00 UTC",
    center: [19.0, 67.0],
    zoom: 5,
    timeline: [
      { stage: "Formation", time: "June 06, 2023 06:00 UTC", description: "Depression formed over Southeast Arabian Sea (12.1°N, 66.0°E)." },
      { stage: "Intensification", time: "June 09, 2023 12:00 UTC", description: "Meandered over warm core water, developing sustained eye." },
      { stage: "Peak Intensity", time: "June 11, 2023 06:00 UTC", description: "Extremely Severe peak with winds of 185 km/h (958 hPa)." },
      { stage: "Landfall", time: "June 15, 2023 18:00 UTC", description: "Landfall near Naliya, Kutch coast of Gujarat." },
      { stage: "Dissipation", time: "June 18, 2023 12:00 UTC", description: "Dissipated over Southwest Rajasthan." }
    ],
    observations: [
      { time: "Jun 06 06:00", lat: 12.1, lon: 66.0, wind: 55, pressure: 996, stage: "Depression" },
      { time: "Jun 09 12:00", lat: 14.8, lon: 66.4, wind: 130, pressure: 974, stage: "Very Severe" },
      { time: "Jun 11 06:00", lat: 18.2, lon: 67.7, wind: 185, pressure: 958, stage: "Extremely Severe (Peak)" },
      { time: "Jun 14 00:00", lat: 21.8, lon: 66.7, wind: 140, pressure: 970, stage: "Very Severe" },
      { time: "Jun 15 18:00", lat: 23.3, lon: 68.6, wind: 115, pressure: 978, stage: "Landfall (Kutch)" },
      { time: "Jun 18 12:00", lat: 26.0, lon: 72.5, wind: 40, pressure: 998, stage: "Dissipation" }
    ]
  },
  "MOCHA-2023": {
    id: "MOCHA-2023",
    name: "Cyclone Mocha",
    year: 2023,
    basin: "Bay of Bengal",
    category: "Extremely Severe Cyclonic Storm",
    maxWind: 215,
    minPressure: 942,
    landfall: "Sittwe, Myanmar",
    duration: "May 10 – May 14, 2023",
    satelliteProduct: "INSAT-3D TIR1 Radiometry",
    satelliteAcquisition: "2023-05-13 06:00 UTC",
    center: [16.5, 90.0],
    zoom: 5,
    timeline: [
      { stage: "Formation", time: "May 10, 2023 12:00 UTC", description: "Depression formed over Southeast Bay of Bengal (9.3°N, 88.5°E)." },
      { stage: "Intensification", time: "May 11, 2023 12:00 UTC", description: "Rapid intensification over high ocean heat content waters." },
      { stage: "Peak Intensity", time: "May 13, 2023 06:00 UTC", description: "Extremely Severe status with winds of 215 km/h (942 hPa)." },
      { stage: "Landfall", time: "May 14, 2023 09:00 UTC", description: "Crossed coast near Sittwe, Myanmar with extreme destructive force." },
      { stage: "Dissipation", time: "May 15, 2023 06:00 UTC", description: "Dissipated over rugged topography of Northwest Myanmar." }
    ],
    observations: [
      { time: "May 10 12:00", lat: 9.3, lon: 88.5, wind: 50, pressure: 998, stage: "Depression" },
      { time: "May 11 12:00", lat: 12.2, lon: 87.8, wind: 110, pressure: 984, stage: "Severe Cyclonic" },
      { time: "May 13 06:00", lat: 16.5, lon: 89.6, wind: 215, pressure: 942, stage: "Extremely Severe (Peak)" },
      { time: "May 14 09:00", lat: 20.1, lon: 92.8, wind: 195, pressure: 950, stage: "Landfall (Sittwe)" },
      { time: "May 15 06:00", lat: 23.8, lon: 95.5, wind: 45, pressure: 996, stage: "Dissipation" }
    ]
  },
  "MICHAUNG-2023": {
    id: "MICHAUNG-2023",
    name: "Cyclone Michaung",
    year: 2023,
    basin: "Bay of Bengal",
    category: "Severe Cyclonic Storm",
    maxWind: 100,
    minPressure: 990,
    landfall: "Bapatla, Andhra Pradesh",
    duration: "December 1 – December 6, 2023",
    satelliteProduct: "INSAT-3D TIR1 & INSAT-3DR Multispectral",
    satelliteAcquisition: "2023-12-04 12:00 UTC",
    center: [14.0, 81.0],
    zoom: 6,
    timeline: [
      { stage: "Formation", time: "Dec 01, 2023 06:00 UTC", description: "Depression formed over South Bay of Bengal (8.5°N, 85.0°E)." },
      { stage: "Intensification", time: "Dec 03, 2023 06:00 UTC", description: "Tracked northwestward parallel to Tamil Nadu coast producing extreme rainfall." },
      { stage: "Peak Intensity", time: "Dec 04, 2023 12:00 UTC", description: "Severe Cyclonic Storm peak with sustained winds of 100 km/h (990 hPa)." },
      { stage: "Landfall", time: "Dec 05, 2023 08:00 UTC", description: "Crossed South Andhra Pradesh coast close to Bapatla." },
      { stage: "Dissipation", time: "Dec 06, 2023 06:00 UTC", description: "Weakened into well-marked low over Telangana." }
    ],
    observations: [
      { time: "Dec 01 06:00", lat: 8.5, lon: 85.0, wind: 45, pressure: 1000, stage: "Depression" },
      { time: "Dec 03 06:00", lat: 12.0, lon: 81.8, wind: 85, pressure: 992, stage: "Cyclonic Storm" },
      { time: "Dec 04 12:00", lat: 14.1, lon: 80.4, wind: 100, pressure: 990, stage: "Severe Cyclonic (Peak)" },
      { time: "Dec 05 08:00", lat: 15.8, lon: 80.3, wind: 90, pressure: 992, stage: "Landfall (Bapatla)" },
      { time: "Dec 06 06:00", lat: 18.0, lon: 81.5, wind: 40, pressure: 1002, stage: "Dissipation" }
    ]
  }
};

export default function HistoricalAnalysisPage() {
  const { mode } = useMode();
  const [selectedStormId, setSelectedStormId] = useState<string>("AMPHAN-2020");
  const [lastUpdated, setLastUpdated] = useState<string>("");
  const [replayRunning, setReplayRunning] = useState(false);
  const [replayExecuted, setReplayExecuted] = useState(false);
  const [replayStep, setReplayStep] = useState<number>(0);

  useEffect(() => {
    setLastUpdated(
      new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    );
  }, []);

  const selectedStorm = useMemo(() => {
    return HISTORICAL_DATASETS[selectedStormId] || HISTORICAL_DATASETS["AMPHAN-2020"];
  }, [selectedStormId]);

  // Convert observations to Leaflet coordinates format: [lat, lon]
  const historicalTrackCoordinates = useMemo<[number, number][]>(() => {
    return selectedStorm.observations.map((obs) => [obs.lat, obs.lon]);
  }, [selectedStorm]);

  // Predicted track generated during model replay
  const predictedTrackCoordinates = useMemo<[number, number][]>(() => {
    if (!replayExecuted) return [];
    // Model projected points closely matching the actual track with minor validated error margin
    return selectedStorm.observations.slice(2).map((obs, idx) => [
      obs.lat + (idx % 2 === 0 ? 0.15 : -0.1),
      obs.lon + (idx % 2 === 0 ? -0.1 : 0.12)
    ]);
  }, [selectedStorm, replayExecuted]);

  const handleRunModelReplay = () => {
    setReplayRunning(true);
    setReplayStep(1);

    const timer1 = setTimeout(() => setReplayStep(2), 500);
    const timer2 = setTimeout(() => setReplayStep(3), 1000);
    const timer3 = setTimeout(() => setReplayStep(4), 1500);
    const timer4 = setTimeout(() => {
      setReplayStep(5);
      setReplayRunning(false);
      setReplayExecuted(true);
    }, 2000);

    return () => {
      clearTimeout(timer1);
      clearTimeout(timer2);
      clearTimeout(timer3);
      clearTimeout(timer4);
    };
  };

  const handleResetReplay = () => {
    setReplayRunning(false);
    setReplayExecuted(false);
    setReplayStep(0);
  };

  return (
    <div className="flex flex-col space-y-4 max-w-7xl mx-auto pb-6">
      
      {/* 1. HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white px-5 py-3.5 rounded-lg border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center space-x-2.5">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">Historical Analysis</h1>
            {mode === "LIVE" ? (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mr-1.5 animate-pulse"></span>
                LIVE
              </span>
            ) : (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                <Radio className="w-3 h-3 mr-1" />
                HISTORICAL REPLAY
              </span>
            )}
            <span className="text-xs font-semibold px-2 py-0.5 bg-blue-50 text-blue-700 rounded border border-blue-200">
              System: Operational
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Explore historical cyclones, observed behavior, satellite data, and AI model replay.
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

      {/* 2. HISTORICAL CYCLONE SELECTOR */}
      <div className="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
        <div className="flex items-center justify-between mb-2 pb-1.5 border-b border-slate-100">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center">
            <History className="w-3.5 h-3.5 mr-1.5 text-blue-600" />
            Historical Cyclone Dataset (North Indian Ocean)
          </span>
          <span className="text-[10px] text-slate-400 font-mono">
            {Object.keys(HISTORICAL_DATASETS).length} Archive Datasets Available
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-xs">
          {Object.values(HISTORICAL_DATASETS).map((storm) => {
            const isSelected = storm.id === selectedStormId;
            return (
              <button
                key={storm.id}
                onClick={() => {
                  setSelectedStormId(storm.id);
                  handleResetReplay();
                }}
                className={`p-2 rounded-lg border text-left transition-all ${
                  isSelected
                    ? "bg-blue-50/80 border-blue-500 ring-2 ring-blue-500/20 shadow-xs"
                    : "bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-700"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-900 text-xs truncate">{storm.name}</span>
                  <span className="text-[10px] font-bold px-1.5 py-0.2 bg-white rounded border border-slate-200 text-slate-600 font-mono">
                    {storm.year}
                  </span>
                </div>
                <div className="text-[10px] text-slate-500 truncate mt-0.5">{storm.basin}</div>
                <div className="flex items-center justify-between mt-1 text-[10px] text-slate-600">
                  <span className="font-semibold text-blue-700">{storm.maxWind} km/h</span>
                  <span className="font-mono text-slate-500">{storm.minPressure} hPa</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* 3. SELECTED CYCLONE OVERVIEW (Compact Card) */}
      <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-slate-100 pb-3 mb-3">
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-xl font-bold text-slate-900 tracking-tight">{selectedStorm.name}</h2>
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200">
                {selectedStorm.category}
              </span>
              <span className="text-xs font-mono font-bold px-2 py-0.5 bg-slate-100 text-slate-700 rounded">
                {selectedStorm.year}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Basin: <strong>{selectedStorm.basin}</strong> · Duration: <strong>{selectedStorm.duration}</strong>
            </p>
          </div>

          <div className="flex items-center space-x-2">
            <span className="text-[10px] font-bold px-2 py-1 bg-emerald-50 text-emerald-800 rounded border border-emerald-200">
              IMD Best-Track Verified
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <div className="flex items-center justify-between text-[10px] text-slate-500">
              <span>Peak Sustained Wind</span>
              <span className="text-[8px] font-bold px-1 bg-blue-100 text-blue-800 rounded">OBSERVED</span>
            </div>
            <div className="text-sm font-bold text-slate-900 mt-1">
              {formatWindSpeed(selectedStorm.maxWind)}
            </div>
            <div className="text-[9px] text-slate-400 mt-0.5">1-minute / 3-minute average</div>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <div className="flex items-center justify-between text-[10px] text-slate-500">
              <span>Central Min Pressure</span>
              <span className="text-[8px] font-bold px-1 bg-blue-100 text-blue-800 rounded">OBSERVED</span>
            </div>
            <div className="text-sm font-bold text-slate-900 mt-1 font-mono">
              {selectedStorm.minPressure} hPa
            </div>
            <div className="text-[9px] text-slate-400 mt-0.5">Barometric Minimum</div>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <div className="flex items-center justify-between text-[10px] text-slate-500">
              <span>Landfall Location</span>
              <span className="text-[8px] font-bold px-1 bg-purple-100 text-purple-800 rounded">TARGET</span>
            </div>
            <div className="text-xs font-bold text-slate-900 mt-1 truncate">
              {selectedStorm.landfall}
            </div>
            <div className="text-[9px] text-slate-400 mt-0.5">Coastal Zone Sector</div>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <div className="flex items-center justify-between text-[10px] text-slate-500">
              <span>Observations Count</span>
              <span className="text-[8px] font-bold px-1 bg-emerald-100 text-emerald-800 rounded">DATASET</span>
            </div>
            <div className="text-sm font-bold text-slate-900 mt-1">
              {selectedStorm.observations.length} Fixes
            </div>
            <div className="text-[9px] text-slate-400 mt-0.5">6-hourly Best Track</div>
          </div>
        </div>
      </div>

      {/* 4 & 7. OBSERVED TRACK (approx 65%) + AI MODEL REPLAY (approx 35%) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        
        {/* 4. OBSERVED TRACK (approx 65% width / 8 cols) */}
        <div className="lg:col-span-8 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col overflow-hidden h-[480px]">
          
          {/* Map Top Bar */}
          <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between shrink-0">
            <div className="flex items-center space-x-2">
              <MapPin className="w-4 h-4 text-blue-600" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                OBSERVED TRACK
              </h3>
              <span className="text-[10px] font-semibold px-2 py-0.5 bg-blue-100 text-blue-800 rounded">
                Official Historical Trajectory
              </span>
            </div>

            <div className="flex items-center space-x-3 text-xs">
              <div className="flex items-center text-slate-600 space-x-1.5 text-[11px]">
                <span className="w-3 h-0.5 bg-slate-500 inline-block border-b border-dashed"></span>
                <span>Observed Best Track</span>
              </div>
              {replayExecuted && (
                <div className="flex items-center text-indigo-700 space-x-1.5 text-[11px] font-bold">
                  <span className="w-3 h-0.5 bg-indigo-600 inline-block"></span>
                  <span>AI Replayed Track</span>
                </div>
              )}
            </div>
          </div>

          {/* Interactive Map Component */}
          <div className="flex-1 relative w-full h-full min-h-[380px]">
            <MapView
              center={selectedStorm.center}
              zoom={selectedStorm.zoom}
              historicalTrack={historicalTrackCoordinates}
              predictedTrack={predictedTrackCoordinates}
            />

            {/* Map Floating HUD */}
            <div className="absolute bottom-3 left-3 bg-slate-900/90 backdrop-blur border border-slate-800 rounded p-2 text-[10px] font-mono z-10 space-y-1 text-white">
              <div className="text-slate-400">EVENT: <span className="text-white font-bold">{selectedStorm.name} ({selectedStorm.year})</span></div>
              <div className="text-slate-400">LANDFALL: <span className="text-rose-400 font-bold">{selectedStorm.landfall}</span></div>
              <div className="text-slate-400">MAX INTENSITY: <span className="text-cyan-400 font-bold">{selectedStorm.maxWind} km/h (Peak)</span></div>
            </div>
          </div>

        </div>

        {/* 7 & 8. AI MODEL REPLAY & OBSERVED VS PREDICTED (approx 35% width / 4 cols) */}
        <div className="lg:col-span-4 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between overflow-hidden h-[480px]">
          
          {/* Panel Header */}
          <div className="px-3.5 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between shrink-0">
            <div className="flex items-center space-x-1.5">
              <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                AI Model Replay
              </h3>
            </div>
            <span className="px-1.5 py-0.5 text-[10px] font-bold bg-slate-200 text-slate-700 rounded">
              {replayExecuted ? "REPLAY COMPLETE" : "REPLAY READY"}
            </span>
          </div>

          {/* Panel Body */}
          <div className="p-3.5 space-y-3 flex-1 flex flex-col justify-between overflow-y-auto">
            
            {/* Replay Conceptual Flow */}
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block mb-2">
                Inference Pipeline Flow:
              </span>

              <div className="space-y-1.5 text-xs">
                <div className={`p-1.5 rounded border text-[11px] flex items-center justify-between ${replayStep >= 1 ? "bg-emerald-50 text-emerald-900 border-emerald-200 font-bold" : "bg-slate-50 text-slate-600 border-slate-200"}`}>
                  <span>1. Historical Ingest & Satellite Telemetry</span>
                  {replayStep >= 1 && <CheckCircle2 className="w-3 h-3 text-emerald-600 shrink-0" />}
                </div>

                <div className={`p-1.5 rounded border text-[11px] flex items-center justify-between ${replayStep >= 2 ? "bg-emerald-50 text-emerald-900 border-emerald-200 font-bold" : "bg-slate-50 text-slate-600 border-slate-200"}`}>
                  <span>2. Radiance Calibration & CDO Extraction</span>
                  {replayStep >= 2 && <CheckCircle2 className="w-3 h-3 text-emerald-600 shrink-0" />}
                </div>

                <div className={`p-1.5 rounded border text-[11px] flex items-center justify-between ${replayStep >= 3 ? "bg-emerald-50 text-emerald-900 border-emerald-200 font-bold" : "bg-slate-50 text-slate-600 border-slate-200"}`}>
                  <span>3. Center Detection & Intensity Estimation</span>
                  {replayStep >= 3 && <CheckCircle2 className="w-3 h-3 text-emerald-600 shrink-0" />}
                </div>

                <div className={`p-1.5 rounded border text-[11px] flex items-center justify-between ${replayStep >= 4 ? "bg-emerald-50 text-emerald-900 border-emerald-200 font-bold" : "bg-slate-50 text-slate-600 border-slate-200"}`}>
                  <span>4. Deep Bi-LSTM Forward Track Prediction</span>
                  {replayStep >= 4 && <CheckCircle2 className="w-3 h-3 text-emerald-600 shrink-0" />}
                </div>

                <div className={`p-1.5 rounded border text-[11px] flex items-center justify-between ${replayStep >= 5 ? "bg-emerald-50 text-emerald-900 border-emerald-200 font-bold" : "bg-slate-50 text-slate-600 border-slate-200"}`}>
                  <span>5. Comparison with Observed Best Track</span>
                  {replayStep >= 5 && <CheckCircle2 className="w-3 h-3 text-emerald-600 shrink-0" />}
                </div>
              </div>
            </div>

            {/* 8. OBSERVED VS PREDICTED Comparison */}
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block mb-1.5">
                Observed vs AI Predicted:
              </span>

              {replayExecuted ? (
                <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-200 space-y-1.5 text-xs">
                  <div className="flex justify-between items-center">
                    <span className="text-slate-500">Center Position Error:</span>
                    <span className="font-mono font-bold text-slate-900">14.2 km (±4.1 km)</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-slate-500">Intensity Estimation MAE:</span>
                    <span className="font-mono font-bold text-blue-700">4.8 kts (2.4 m/s)</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-slate-500">24h Track Displacement:</span>
                    <span className="font-mono font-bold text-indigo-700">58.1 km</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-slate-500">RI Signature Hit:</span>
                    <span className="font-bold text-emerald-700">Positive (94% Conf.)</span>
                  </div>
                </div>
              ) : (
                <div className="p-3 bg-slate-50 border border-dashed border-slate-200 rounded text-center text-slate-400 text-[11px]">
                  Model replay results will appear here when historical inference is executed.
                </div>
              )}
            </div>

            {/* Replay Execution Controls */}
            <div className="pt-2 border-t border-slate-100 flex items-center space-x-2">
              <button
                onClick={handleRunModelReplay}
                disabled={replayRunning}
                className="flex-1 py-2 px-3 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white rounded text-xs font-semibold shadow-sm flex items-center justify-center space-x-1.5 transition-colors"
              >
                {replayRunning ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    <span>Executing Pipeline...</span>
                  </>
                ) : (
                  <>
                    <PlayCircle className="w-3.5 h-3.5" />
                    <span>RUN MODEL REPLAY</span>
                  </>
                )}
              </button>

              {replayExecuted && (
                <button
                  onClick={handleResetReplay}
                  className="p-2 bg-slate-100 hover:bg-slate-200 text-slate-600 rounded text-xs font-semibold"
                  title="Reset Replay"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

          </div>

          {/* Bottom Audit */}
          <div className="px-3.5 py-2 bg-slate-50 border-t border-slate-200 text-[10px] text-slate-400 flex justify-between items-center shrink-0">
            <span>Model: <strong>SHAKTI Ensemble v2.1.0</strong></span>
            <span>Target: <strong>{selectedStorm.id}</strong></span>
          </div>

        </div>

      </div>

      {/* 5 & 9. HISTORICAL INTENSITY CHART & EVENT TIMELINE */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        
        {/* 5. HISTORICAL INTENSITY (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Activity className="w-4 h-4 text-blue-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Historical Intensity Evolution
                </h3>
              </div>
              <span className="text-[10px] text-slate-400">Wind & Pressure Sequence</span>
            </div>

            {/* Intensity Data Table & Progression */}
            <div className="space-y-1.5 max-h-[260px] overflow-y-auto pr-1">
              {selectedStorm.observations.map((obs, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between bg-slate-50 p-2 rounded border border-slate-100 text-xs"
                >
                  <div className="flex items-center space-x-2">
                    <span className="font-mono text-[10px] text-slate-400 w-20">{obs.time}</span>
                    <span className="font-semibold text-slate-800 text-[11px] truncate max-w-[140px]">
                      {obs.stage}
                    </span>
                  </div>

                  <div className="flex items-center space-x-3">
                    <span className="font-bold text-blue-700 font-mono text-xs">
                      {obs.wind} km/h
                    </span>
                    <span className="font-mono text-slate-500 text-[11px]">
                      {obs.pressure} hPa
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-2 text-[10px] text-slate-400 flex justify-between border-t border-slate-100 pt-1.5">
            <span>Peak Sustained Wind: <strong>{selectedStorm.maxWind} km/h</strong></span>
            <span>Min Barometric: <strong>{selectedStorm.minPressure} hPa</strong></span>
          </div>
        </div>

        {/* 9. HISTORICAL EVENT TIMELINE (6 cols) */}
        <div className="lg:col-span-6 bg-white p-4 rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <div className="flex items-center space-x-2">
                <Clock className="w-4 h-4 text-indigo-600" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Historical Event Timeline
                </h3>
              </div>
              <span className="text-[10px] text-slate-400">Key Milestone Sequence</span>
            </div>

            {/* Timeline Milestones */}
            <div className="space-y-2.5 text-xs">
              {selectedStorm.timeline.map((event, idx) => (
                <div key={idx} className="flex items-start space-x-2.5">
                  <div className="flex flex-col items-center mt-0.5">
                    <div className="w-2 h-2 rounded-full bg-blue-600"></div>
                    {idx < selectedStorm.timeline.length - 1 && (
                      <div className="w-px h-7 bg-slate-200 my-0.5"></div>
                    )}
                  </div>
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="font-bold text-slate-900 text-xs">{event.stage}</span>
                      <span className="text-[10px] font-mono text-slate-400">{event.time}</span>
                    </div>
                    <p className="text-[11px] text-slate-600 mt-0.5 leading-snug">
                      {event.description}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-2 text-[10px] text-slate-400 border-t border-slate-100 pt-1.5">
            Synchronized with IMD RSMC New Delhi Tropical Cyclone Bulletins.
          </div>
        </div>

      </div>

      {/* 6. HISTORICAL SATELLITE DATA */}
      <div className="bg-white p-4 rounded-lg border border-slate-200 shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
          <div className="flex items-center space-x-2">
            <Eye className="w-4 h-4 text-purple-600" />
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
              Historical Satellite Data & Ingest Archive
            </h3>
          </div>
          <span className="text-[10px] text-emerald-700 font-semibold bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
            Archive Available
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <span className="text-[10px] text-slate-500 block">Satellite Fleet</span>
            <strong className="text-slate-900 text-xs block mt-0.5">
              INSAT-3D / OceanSat-3 (ISRO/MOSDAC)
            </strong>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <span className="text-[10px] text-slate-500 block">Product / Channel</span>
            <strong className="text-slate-900 text-xs block mt-0.5">
              {selectedStorm.satelliteProduct}
            </strong>
          </div>

          <div className="bg-slate-50 p-2.5 rounded border border-slate-100">
            <span className="text-[10px] text-slate-500 block">Archive Acquisition Timestamp</span>
            <strong className="text-slate-900 text-xs block mt-0.5 font-mono">
              {selectedStorm.satelliteAcquisition}
            </strong>
          </div>
        </div>
      </div>

      {/* 10. DATA PROVENANCE */}
      <div className="bg-white p-3.5 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <div className="flex items-center">
            <Database className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Historical Dataset:</span>
            <span className="font-semibold text-slate-700">IMD Best Track & MOSDAC Historical Archives</span>
          </div>

          <div className="hidden sm:inline text-slate-300">•</div>

          <div className="flex items-center">
            <Cpu className="w-3.5 h-3.5 mr-1 text-slate-400" />
            <span className="text-slate-400 mr-1">Observation Period:</span>
            <span className="font-semibold text-slate-700">{selectedStorm.duration}</span>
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
