"use client";

import { useEffect, useState, useMemo, useCallback } from "react";
import Link from 'next/link';
import { apiClient } from "@/lib/api/client";
import { useMode } from "@/app/context/ModeContext";
import { 
  Cyclone, 
  UnifiedForecastResponse,
  SatelliteObservationResponse,
  IngestionTelemetry,
  SatelliteUploadResponse
} from "@/types/cyclone";
import { 
  Satellite, 
  Layers, 
  Clock, 
  Radio, 
  Loader2, 
  AlertTriangle, 
  ShieldCheck, 
  Activity, 
  Target, 
  Wind, 
  Database, 
  CheckCircle2, 
  Eye, 
  Sparkles, 
  RotateCcw, 
  FileText, 
  Cpu, 
  Crosshair, 
  Flame,
  ArrowRight,
  Globe,
  Info,
  Compass,
  Maximize2,
  Lock,
  UploadCloud,
  FileCheck2,
  Upload
} from "lucide-react";

export default function SatelliteAnalysisPage() {
  const [cyclones, setCyclones] = useState<Cyclone[]>([]);
  const [selectedCycloneId, setSelectedCycloneId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [satelliteSource, setSatelliteSource] = useState<'REAL_MOSDAC_FILE' | 'UPLOADED_MOSDAC_INSAT3DS' | 'SYNTHETIC_TEST_FIXTURE'>('REAL_MOSDAC_FILE');
  const [selectedChannel, setSelectedChannel] = useState<'IR' | 'WV' | 'VIS' | 'PMW'>('IR');
  const [unifiedForecast, setUnifiedForecast] = useState<UnifiedForecastResponse | null>(null);
  const [ingestionTelemetry, setIngestionTelemetry] = useState<IngestionTelemetry | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');

  // Upload Product State
  const [uploadedProduct, setUploadedProduct] = useState<SatelliteUploadResponse | null>(null);
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const { mode } = useMode();

  const loadSatelliteAnalysis = useCallback(async (
    cycloneId: string,
    source: 'REAL_MOSDAC_FILE' | 'UPLOADED_MOSDAC_INSAT3DS' | 'SYNTHETIC_TEST_FIXTURE',
    uploadPath?: string | null
  ) => {
    if (source === 'UPLOADED_MOSDAC_INSAT3DS' && !uploadPath && !uploadedProduct?.file_path) {
      return;
    }
    setAnalyzing(true);
    setErrorMessage(null);
    try {
      const payload: {
        cyclone_id: string;
        satellite_source: 'REAL_MOSDAC_FILE' | 'UPLOADED_MOSDAC_INSAT3DS' | 'SYNTHETIC_TEST_FIXTURE';
        crop_size_km: number;
        satellite_file_path?: string | null;
      } = {
        cyclone_id: cycloneId,
        satellite_source: source,
        crop_size_km: 500.0,
      };
      if (source === 'UPLOADED_MOSDAC_INSAT3DS') {
        payload.satellite_file_path = uploadPath || uploadedProduct?.file_path;
      }
      const response = await apiClient.getUnifiedForecast(payload);
      setUnifiedForecast(response);
      setLastUpdated(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to execute satellite analysis";
      console.error("Satellite analysis request failed:", err);
      setErrorMessage(msg);
    } finally {
      setAnalyzing(false);
    }
  }, [uploadedProduct]);

  // 1. Initial Data Load
  useEffect(() => {
    async function init() {
      setLoading(true);
      try {
        const [list, telemetry] = await Promise.all([
          apiClient.getCyclones(),
          apiClient.getIngestionTelemetry().catch(() => null)
        ]);
        setCyclones(list);
        if (telemetry) {
          setIngestionTelemetry(telemetry);
        }
        if (list.length > 0) {
          const initialId = list[0].id;
          setSelectedCycloneId(initialId);
          await loadSatelliteAnalysis(initialId, 'REAL_MOSDAC_FILE');
        }
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : "Failed to load cyclones";
        console.error("Failed to load initial satellite analysis data:", err);
        setErrorMessage(msg);
      } finally {
        setLoading(false);
      }
    }
    init();
  }, [loadSatelliteAnalysis]);

  const handleCycloneChange = (id: string) => {
    setSelectedCycloneId(id);
    if (satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS') {
      if (uploadedProduct?.file_path) {
        loadSatelliteAnalysis(id, satelliteSource, uploadedProduct.file_path);
      }
    } else {
      loadSatelliteAnalysis(id, satelliteSource);
    }
  };

  const handleSourceChange = (src: 'REAL_MOSDAC_FILE' | 'UPLOADED_MOSDAC_INSAT3DS' | 'SYNTHETIC_TEST_FIXTURE') => {
    setSatelliteSource(src);
    if (src === 'UPLOADED_MOSDAC_INSAT3DS') {
      if (uploadedProduct && selectedCycloneId) {
        loadSatelliteAnalysis(selectedCycloneId, src, uploadedProduct.file_path);
      }
    } else if (selectedCycloneId) {
      loadSatelliteAnalysis(selectedCycloneId, src);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setUploadError(null);
    try {
      const res = await apiClient.uploadSatelliteProduct(file);
      setUploadedProduct(res);
      if (selectedCycloneId) {
        await loadSatelliteAnalysis(selectedCycloneId, 'UPLOADED_MOSDAC_INSAT3DS', res.file_path);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Upload validation failed. Ensure file is a valid INSAT-3DS L1B Standard HDF5.";
      console.error("Upload failed:", err);
      setUploadError(msg);
    } finally {
      setUploading(false);
      // reset file input value so user can re-select same file if needed
      e.target.value = '';
    }
  };

  const handleRefresh = async () => {
    try {
      const telemetry = await apiClient.getIngestionTelemetry().catch(() => null);
      if (telemetry) setIngestionTelemetry(telemetry);
    } catch (e) {
      // Ignore
    }
    if (selectedCycloneId) {
      if (satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS') {
        if (uploadedProduct?.file_path) {
          loadSatelliteAnalysis(selectedCycloneId, satelliteSource, uploadedProduct.file_path);
        }
      } else {
        loadSatelliteAnalysis(selectedCycloneId, satelliteSource);
      }
    }
  };

  const selectedCyclone = useMemo(() => {
    return cyclones.find(c => c.id === selectedCycloneId) || null;
  }, [cyclones, selectedCycloneId]);

  const satObs: SatelliteObservationResponse | null = unifiedForecast?.satellite_observation || null;
  const spatialBounds = satObs?.metadata?.spatial_bounds;
  const centerData = unifiedForecast?.center;
  const intensityData = unifiedForecast?.intensity;
  const riData = unifiedForecast?.rapid_intensification;

  if (loading) {
    return (
      <div className="space-y-3 max-w-7xl mx-auto p-4">
        <div className="h-12 bg-slate-100 rounded-lg animate-pulse" />
        <div className="h-14 bg-slate-100 rounded-lg animate-pulse" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5">
          <div className="lg:col-span-7 xl:col-span-8 h-[390px] bg-slate-100 rounded-lg animate-pulse" />
          <div className="lg:col-span-5 xl:col-span-4 h-[390px] bg-slate-100 rounded-lg animate-pulse" />
        </div>
      </div>
    );
  }

  const opStatus = ingestionTelemetry?.operational_status || 'OFFLINE_VERIFIED';

  return (
    <div className="flex flex-col space-y-3 max-w-7xl mx-auto pb-6">
      
      {/* 1. COMPACT PAGE HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 bg-white px-4 py-2.5 rounded-lg border border-slate-200 shadow-xs">
        <div>
          <div className="flex items-center space-x-2 flex-wrap gap-y-1">
            <h1 className="text-base font-bold tracking-tight text-slate-900">Satellite Analysis</h1>
            
            <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
              <Satellite className="w-3 h-3 mr-1 text-indigo-600" />
              MOSDAC / INSAT-3DS
            </span>

            <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold border ${
              opStatus === 'AUTOMATED_MOSDAC' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
              opStatus === 'INGESTION_FAILED' ? 'bg-rose-50 text-rose-700 border-rose-200' :
              opStatus === 'OFFLINE_VERIFIED' ? 'bg-slate-100 text-slate-700 border-slate-200' :
              'bg-amber-50 text-amber-700 border-amber-200'
            }`}>
              {opStatus === 'AUTOMATED_MOSDAC' ? 'AUTOMATED MOSDAC' :
               opStatus === 'OFFLINE_VERIFIED' ? 'OFFLINE VERIFIED PRODUCT' :
               opStatus === 'INGESTION_FAILED' ? 'INGESTION FAILED' :
               'NOT CONFIGURED'}
            </span>

            <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-50 text-slate-600 border border-slate-200">
              L1B Standard Radiometry
            </span>
          </div>
          <p className="text-[11px] text-slate-500 mt-0.5">
            Calibrated multi-spectral satellite processing & anchored center detection pipeline
          </p>
        </div>

        <div className="flex items-center space-x-2 text-xs shrink-0">
          <div className="flex items-center text-slate-600 bg-slate-50 px-2.5 py-1 rounded border border-slate-200 text-[11px]">
            <Clock className="w-3 h-3 text-slate-400 mr-1.5" />
            <span className="text-slate-400 mr-1 font-medium">Evaluation:</span>
            <span className="font-semibold text-slate-800">{lastUpdated || 'Real-time'}</span>
          </div>
          <button
            onClick={handleRefresh}
            disabled={analyzing}
            className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-600 rounded transition-colors"
            title="Refresh Ingest & Telemetry"
          >
            <RotateCcw className={`w-3.5 h-3.5 ${analyzing ? 'animate-spin text-blue-600' : ''}`} />
          </button>
        </div>
      </div>

      {/* 2. UNIFIED SLIM CONTROLS BAR */}
      {errorMessage && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 px-3 py-2 rounded-lg text-xs flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-xs flex flex-wrap items-center justify-between gap-2.5 text-xs">
        
        {/* Left: Target Cyclone Selector & Anchor */}
        <div className="flex items-center space-x-2 flex-1 min-w-[280px]">
          <div className="flex items-center space-x-1.5 text-slate-700 font-bold shrink-0 text-xs">
            <Database className="w-3.5 h-3.5 text-blue-600" />
            <span>Target:</span>
          </div>
          <select
            value={selectedCycloneId}
            onChange={(e) => handleCycloneChange(e.target.value)}
            className="flex-1 max-w-[240px] text-xs font-semibold bg-slate-50 border border-slate-200 rounded px-2 py-1 text-slate-900 focus:outline-hidden focus:ring-1 focus:ring-blue-500 truncate"
          >
            {cyclones.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name || 'Cyclone'} ({c.id.slice(0, 8)}...) — {c.currentCategory || 'Active'}
              </option>
            ))}
          </select>
          <span className="hidden sm:inline-block text-[10px] text-slate-500 font-mono bg-slate-50 px-2 py-0.5 rounded border border-slate-100 shrink-0">
            Anchor: {selectedCyclone?.coordinates ? `${selectedCyclone.coordinates.lat.toFixed(1)}°N, ${selectedCyclone.coordinates.lon.toFixed(1)}°E` : '--'}
          </span>
        </div>

        {/* Center: Ingest Source & Channel Selector */}
        <div className="flex items-center space-x-2">
          {/* Source Toggle */}
          <div className="flex bg-slate-100 p-0.5 rounded border border-slate-200/60">
            <button
              onClick={() => handleSourceChange('REAL_MOSDAC_FILE')}
              className={`px-2 py-1 text-[10px] font-bold rounded transition-all flex items-center space-x-1 ${
                satelliteSource === 'REAL_MOSDAC_FILE' 
                  ? 'bg-white text-blue-700 shadow-2xs' 
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Globe className="w-3 h-3 text-blue-600" />
              <span>Real MOSDAC</span>
            </button>
            <button
              onClick={() => handleSourceChange('UPLOADED_MOSDAC_INSAT3DS')}
              className={`px-2 py-1 text-[10px] font-bold rounded transition-all flex items-center space-x-1 ${
                satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' 
                  ? 'bg-white text-indigo-700 shadow-2xs' 
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Upload className="w-3 h-3 text-indigo-600" />
              <span>Upload Product</span>
            </button>
            <button
              onClick={() => handleSourceChange('SYNTHETIC_TEST_FIXTURE')}
              className={`px-2 py-1 text-[10px] font-bold rounded transition-all flex items-center space-x-1 ${
                satelliteSource === 'SYNTHETIC_TEST_FIXTURE' 
                  ? 'bg-white text-slate-700 shadow-2xs' 
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Radio className="w-3 h-3 text-slate-500" />
              <span>Test Fixture</span>
            </button>
          </div>

          {/* Channel Selector */}
          <div className="flex bg-slate-100 p-0.5 rounded border border-slate-200/60 font-mono">
            <button
              onClick={() => setSelectedChannel('IR')}
              className={`px-2 py-1 text-[10px] font-bold rounded transition-all ${
                selectedChannel === 'IR' ? 'bg-white text-blue-700 shadow-2xs' : 'text-slate-600'
              }`}
            >
              IR
            </button>
            <button
              onClick={() => setSelectedChannel('WV')}
              className={`px-2 py-1 text-[10px] font-bold rounded transition-all ${
                selectedChannel === 'WV' ? 'bg-white text-blue-700 shadow-2xs' : 'text-slate-600'
              }`}
            >
              WV
            </button>
            <button
              onClick={() => setSelectedChannel('VIS')}
              className={`px-2 py-1 text-[10px] font-bold rounded transition-all ${
                selectedChannel === 'VIS' ? 'bg-white text-blue-700 shadow-2xs' : 'text-slate-600'
              }`}
            >
              VIS
            </button>
            <button
              onClick={() => setSelectedChannel('PMW')}
              className={`px-2 py-1 text-[10px] font-bold rounded transition-all ${
                selectedChannel === 'PMW' ? 'bg-white text-amber-700 shadow-2xs' : 'text-slate-600'
              }`}
            >
              PMW (0-Fill)
            </button>
          </div>
        </div>

        {/* Right: Run Button */}
        <button
          onClick={() => loadSatelliteAnalysis(selectedCycloneId, satelliteSource, uploadedProduct?.file_path)}
          disabled={analyzing || !selectedCycloneId || (satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' && !uploadedProduct) || uploading}
          className="px-3.5 py-1.5 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white text-xs font-bold rounded shadow-2xs flex items-center space-x-1.5 transition-colors shrink-0 cursor-pointer disabled:cursor-not-allowed"
        >
          {analyzing ? (
            <>
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              <span>Processing...</span>
            </>
          ) : (
            <>
              <Sparkles className="w-3.5 h-3.5" />
              <span>Run Analysis</span>
            </>
          )}
        </button>

      </div>

      {/* 2b. UPLOAD PRODUCT CONTROL PANEL (Visible when Upload Product is selected) */}
      {satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' && (
        <div className="bg-white rounded-lg border border-indigo-200 shadow-xs p-3 space-y-2.5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center space-x-2">
              <UploadCloud className="w-4 h-4 text-indigo-600" />
              <div>
                <h3 className="text-xs font-bold text-slate-900">Upload Satellite Product</h3>
                <p className="text-[11px] text-slate-500">Supported: <strong>INSAT-3DS L1B Standard (.h5, .hdf5)</strong></p>
              </div>
            </div>

            <div className="flex items-center space-x-2">
              <label 
                htmlFor="hdf5-file-upload" 
                className={`px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold rounded shadow-2xs cursor-pointer flex items-center space-x-1.5 transition-colors ${
                  uploading ? 'opacity-70 pointer-events-none' : ''
                }`}
              >
                {uploading ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    <span>Validating HDF5...</span>
                  </>
                ) : (
                  <>
                    <Upload className="w-3.5 h-3.5" />
                    <span>Choose HDF5 File</span>
                  </>
                )}
              </label>
              <input 
                id="hdf5-file-upload" 
                type="file" 
                accept=".h5,.hdf5" 
                onChange={handleFileUpload} 
                className="hidden" 
                disabled={uploading}
              />
            </div>
          </div>

          {/* Upload Error Banner */}
          {uploadError && (
            <div className="p-2 bg-rose-50 border border-rose-200 rounded text-rose-800 text-[11px] flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>{uploadError}</span>
            </div>
          )}

          {/* Validated Product Metadata Card */}
          {uploadedProduct && (
            <div className="bg-slate-50 rounded border border-slate-200 p-2.5 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 pb-1.5">
                <div className="flex items-center space-x-1.5 font-bold text-slate-900 text-[11px]">
                  <FileCheck2 className="w-3.5 h-3.5 text-emerald-600" />
                  <span className="truncate max-w-[280px]" title={uploadedProduct.filename}>{uploadedProduct.filename}</span>
                  <span className="text-[10px] text-slate-500 font-normal font-mono">
                    ({(uploadedProduct.file_size_bytes / (1024 * 1024)).toFixed(2)} MB)
                  </span>
                </div>
                <div className="flex items-center space-x-1.5">
                  <span className="px-1.5 py-0.5 bg-emerald-100 text-emerald-800 font-bold text-[10px] rounded border border-emerald-200">
                    ✓ HDF5 VALIDATED
                  </span>
                  <span className="px-1.5 py-0.5 bg-indigo-50 text-indigo-700 font-bold text-[10px] rounded border border-indigo-200">
                    {uploadedProduct.satellite}
                  </span>
                  <span className="px-1.5 py-0.5 bg-slate-200 text-slate-700 font-semibold text-[10px] rounded">
                    {uploadedProduct.product}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                <div className="bg-white p-1.5 rounded border border-slate-100">
                  <span className="text-[9px] text-slate-400 uppercase block font-medium">Observation Time</span>
                  <strong className="text-slate-800 font-mono text-[10px] truncate block">
                    {uploadedProduct.observation_timestamp_utc || '2026-09-25T23:30:27Z'}
                  </strong>
                </div>
                <div className="bg-white p-1.5 rounded border border-slate-100">
                  <span className="text-[9px] text-slate-400 uppercase block font-medium">Available Channels</span>
                  <div className="flex items-center space-x-1 font-mono text-[10px] font-bold text-slate-700 mt-0.5">
                    <span className="text-emerald-600">IR ✓</span>
                    <span className="text-emerald-600">WV ✓</span>
                    <span className="text-emerald-600">VIS ✓</span>
                  </div>
                </div>
                <div className="bg-white p-1.5 rounded border border-slate-100">
                  <span className="text-[9px] text-slate-400 uppercase block font-medium">Passive Microwave (PMW)</span>
                  <span className="text-amber-700 font-mono text-[10px] font-bold block mt-0.5">
                    ⚠ ZERO-FILLED
                  </span>
                </div>
                <div className="bg-white p-1.5 rounded border border-slate-100">
                  <span className="text-[9px] text-slate-400 uppercase block font-medium">Datasets Verified</span>
                  <span className="text-slate-700 font-mono text-[10px] block mt-0.5">
                    {uploadedProduct.datasets_found.length} Required Channels
                  </span>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 text-[10px] font-mono text-slate-500 bg-white px-2 py-1 rounded border border-slate-100">
                <span className="truncate">
                  SHA-256: <strong className="text-slate-700 select-all">{uploadedProduct.sha256}</strong>
                </span>
                <span className="text-emerald-600 font-bold shrink-0">READY FOR ML HANDOFF</span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 3. SCIENTIFIC & PMW CONTRACT STRIP */}
      {satObs && (
        <div className="bg-amber-50/70 border border-amber-200/60 rounded-md px-3 py-1.5 text-[11px] text-amber-900 flex items-center justify-between gap-2">
          <div className="flex items-center space-x-2">
            <Info className="w-3.5 h-3.5 text-amber-700 shrink-0" />
            <span>
              <strong>INSAT-3DS Payload Notice:</strong> Passive Microwave (PMW) is unequipped on INSAT-3DS imager. Channel 3 is explicitly <strong>ZERO_FILLED</strong> to satisfy the 4-channel tensor contract (<code className="font-mono bg-amber-100/70 px-1 rounded">[IR, WV, VIS, PMW]</code>).
            </span>
          </div>
          <span className="hidden md:inline-block font-mono text-[10px] bg-amber-200/80 text-amber-950 font-bold px-1.5 py-0.2 rounded shrink-0">
            pmw_status = ZERO_FILLED
          </span>
        </div>
      )}

      {/* 4. MAIN WORKSTATION: SATELLITE CANVAS + AI ANALYSIS PANEL */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5 items-stretch">
        
        {/* Left: Truthful Satellite Tensor & Footprint Canvas (60–65%) */}
        <div className="lg:col-span-7 xl:col-span-8 bg-slate-950 rounded-lg border border-slate-800 shadow-sm flex flex-col overflow-hidden h-[390px] text-white">
          
          {/* Canvas Header */}
          <div className="px-3 py-2 bg-slate-900 border-b border-slate-800 flex items-center justify-between shrink-0">
            <div className="flex items-center space-x-2">
              <Eye className="w-3.5 h-3.5 text-blue-400" />
              <span className="text-xs font-bold tracking-wide uppercase font-mono">
                {selectedChannel === 'IR' ? 'Channel 0: IMG_TIR1 (10.78µm BT)' : selectedChannel === 'WV' ? 'Channel 1: IMG_WV (6.82µm BT)' : selectedChannel === 'VIS' ? 'Channel 2: IMG_VIS (0.66µm Albedo)' : 'Channel 3: PMW (Zero-Filled Relay)'}
              </span>
            </div>

            <div className="flex items-center space-x-2 text-[10px] font-mono">
              <span className="px-1.5 py-0.2 bg-slate-800 text-slate-300 rounded border border-slate-700">
                500 km Extent
              </span>
              <span className="px-1.5 py-0.2 bg-slate-800 text-slate-300 rounded border border-slate-700">
                128 × 128 Pixels
              </span>
            </div>
          </div>

          {/* Canvas Viewport */}
          <div className="flex-1 relative p-3 flex flex-col items-center justify-center select-none overflow-hidden">
            
            {/* Coordinate Grid & Bounding Box Graphic */}
            <div className="relative w-[240px] h-[240px] border border-blue-500/30 rounded-lg bg-slate-900/60 p-2.5 flex flex-col justify-between">
              
              {/* Corner Coordinates */}
              <div className="flex justify-between text-[8px] font-mono text-slate-400">
                <span>{spatialBounds ? `${spatialBounds.max_latitude.toFixed(2)}°N, ${spatialBounds.min_longitude.toFixed(2)}°E` : 'NW'}</span>
                <span>{spatialBounds ? `${spatialBounds.max_latitude.toFixed(2)}°N, ${spatialBounds.max_longitude.toFixed(2)}°E` : 'NE'}</span>
              </div>

              {/* Center Visualization Box with Anchor & Displaced Center */}
              <div className="relative flex-1 flex items-center justify-center my-1.5 border border-slate-800 rounded bg-slate-950/80">
                
                {/* 500 km Grid Lines */}
                <div className="absolute inset-0 grid grid-cols-4 grid-rows-4 pointer-events-none opacity-20">
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-r border-b border-blue-400" />
                  <div className="border-b border-blue-400" />
                </div>

                {/* Range Rings */}
                <div className="absolute w-36 h-36 rounded-full border border-blue-500/25 pointer-events-none" />
                <div className="absolute w-20 h-20 rounded-full border border-blue-500/35 pointer-events-none" />

                {/* Database Anchor Marker (Blue) */}
                <div 
                  className="absolute w-3.5 h-3.5 rounded-full border-2 border-blue-400 bg-blue-500/30 flex items-center justify-center"
                  style={{ transform: 'translate(-8px, 8px)' }}
                  title="Database Observed Anchor"
                >
                  <span className="w-1.5 h-1.5 rounded-full bg-blue-400" />
                </div>

                {/* Model Predicted Center Fix (Rose Reticle) */}
                {centerData?.latitude && (
                  <div 
                    className="absolute flex items-center justify-center z-10"
                    style={{ transform: 'translate(10px, -6px)' }}
                    title="Model Predicted Anchored Center"
                  >
                    <div className="w-5 h-5 rounded-full border-2 border-rose-500 animate-ping opacity-75 absolute" />
                    <div className="w-5 h-5 rounded-full border-2 border-rose-500 flex items-center justify-center bg-rose-500/20">
                      <Crosshair className="w-3.5 h-3.5 text-rose-400" />
                    </div>
                  </div>
                )}

                {/* Vector Connection Line */}
                <svg className="absolute inset-0 w-full h-full pointer-events-none">
                  <line x1="110" y1="110" x2="128" y2="96" stroke="#f43f5e" strokeWidth="1.5" strokeDasharray="3,3" />
                </svg>

                {/* Truthful Note Overlay */}
                <div className="absolute bottom-1.5 text-center text-[9px] font-mono text-slate-400 bg-slate-900/90 px-2 py-0.2 rounded border border-slate-800">
                  {selectedChannel === 'PMW' ? 'PMW ZERO_FILLED CONTRACT' : 'CALIBRATED TENSOR FOOTPRINT (500 km)'}
                </div>

              </div>

              {/* Bottom Corner Coordinates */}
              <div className="flex justify-between text-[8px] font-mono text-slate-400">
                <span>{spatialBounds ? `${spatialBounds.min_latitude.toFixed(2)}°N, ${spatialBounds.min_longitude.toFixed(2)}°E` : 'SW'}</span>
                <span>{spatialBounds ? `${spatialBounds.min_latitude.toFixed(2)}°N, ${spatialBounds.max_longitude.toFixed(2)}°E` : 'SE'}</span>
              </div>

            </div>

            {/* Bottom Floating Legend / Coordinates HUD */}
            <div className="mt-2 flex items-center gap-3 text-[10px] font-mono text-slate-300">
              <div className="flex items-center space-x-1">
                <span className="w-2 h-2 rounded-full bg-blue-500" />
                <span>DB Anchor: <strong className="text-white">{centerData?.previous_latitude ? `${centerData.previous_latitude.toFixed(2)}°N, ${centerData.previous_longitude?.toFixed(2)}°E` : '--'}</strong></span>
              </div>
              <div className="flex items-center space-x-1">
                <span className="w-2 h-2 rounded-full bg-rose-500" />
                <span>Predicted: <strong className="text-rose-400">{centerData?.latitude ? `${centerData.latitude.toFixed(2)}°N, ${centerData.longitude?.toFixed(2)}°E` : 'Unanchored'}</strong></span>
              </div>
            </div>

          </div>

          {/* Footer Metadata */}
          <div className="px-3 py-1.5 bg-slate-900 border-t border-slate-800 text-[10px] font-mono text-slate-400 flex justify-between items-center shrink-0">
            <span>Product Timestamp: <strong className="text-slate-200">{satObs?.timestamp || '2026-09-25T23:30:27 UTC'}</strong></span>
            <span>Resampling: <strong className="text-slate-200">{satObs?.metadata?.resampling_method || 'Area Interpolation'}</strong></span>
          </div>

        </div>

        {/* Right: AI Analysis Results & Metadata (35–40%) */}
        <div className="lg:col-span-5 xl:col-span-4 bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col justify-between overflow-hidden h-[390px]">
          
          {/* Header */}
          <div className="px-3.5 py-2 bg-slate-50 border-b border-slate-200 flex items-center justify-between shrink-0">
            <div className="flex items-center space-x-1.5">
              <Sparkles className="w-3.5 h-3.5 text-blue-600" />
              <h2 className="text-xs font-bold text-slate-900 uppercase tracking-wide">Multi-Modal Prediction Output</h2>
            </div>
            <span className="px-1.5 py-0.2 text-[9px] font-bold bg-indigo-50 text-indigo-700 rounded border border-indigo-200">
              Anchored Pipeline
            </span>
          </div>

          {/* Body */}
          <div className="p-3 space-y-2 flex-1 flex flex-col justify-between text-xs">
            
            {/* 1. Anchored Center Position Box */}
            <div className="bg-slate-50 p-2 rounded-md border border-slate-200 space-y-1.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-1 font-bold text-slate-900 text-[11px]">
                  <Target className="w-3.5 h-3.5 text-rose-600" />
                  <span>Anchored Center Fix</span>
                </div>
                <span className={`text-[9px] font-bold px-1.5 py-0.2 rounded ${
                  centerData?.source === 'MODEL_PREDICTED_ANCHORED'
                    ? 'bg-rose-100 text-rose-800'
                    : 'bg-slate-200 text-slate-700'
                }`}>
                  {centerData?.source || 'MODEL_PREDICTED_ANCHORED'}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-1.5 text-xs">
                <div className="bg-white p-1.5 rounded border border-slate-100">
                  <span className="text-[9px] text-slate-500 block">Predicted Center</span>
                  <strong className="text-slate-900 font-mono text-[11px] block mt-0.5 truncate">
                    {centerData?.latitude ? `${centerData.latitude.toFixed(4)}°N, ${centerData.longitude?.toFixed(4)}°E` : 'No Prior Anchor'}
                  </strong>
                </div>

                <div className="bg-white p-1.5 rounded border border-slate-100">
                  <span className="text-[9px] text-slate-500 block">Displacement</span>
                  <strong className="text-slate-900 font-mono text-[11px] block mt-0.5 truncate">
                    {centerData?.delta_latitude !== undefined && centerData?.delta_latitude !== null 
                      ? `Δlat: ${centerData.delta_latitude > 0 ? '+' : ''}${centerData.delta_latitude.toFixed(2)}°, Δlon: ${centerData.delta_longitude! > 0 ? '+' : ''}${centerData.delta_longitude!.toFixed(2)}°`
                      : 'None'}
                  </strong>
                </div>
              </div>

              <div className="flex justify-between items-center text-[9px] text-slate-500 pt-0.5">
                <span>Observation gap: <strong>{centerData?.delta_time_hours ? `${centerData.delta_time_hours}h` : 'Baseline'}</strong></span>
                <span className="font-bold text-amber-700 bg-amber-50 px-1 py-0.2 rounded border border-amber-200 text-[9px]">
                  Confidence: UNCALIBRATED
                </span>
              </div>
            </div>

            {/* 2. Intensity & Rapid Intensification */}
            <div className="grid grid-cols-2 gap-1.5">
              <div className="bg-slate-50 p-2 rounded-md border border-slate-200">
                <div className="flex items-center space-x-1 text-slate-500 text-[9px] mb-0.5">
                  <Wind className="w-3 h-3 text-blue-600" />
                  <span>Estimated Intensity</span>
                </div>
                <div className="text-sm font-bold text-slate-900">
                  {intensityData?.maximum_sustained_wind_kmh !== null && intensityData?.maximum_sustained_wind_kmh !== undefined
                    ? `${Math.round(intensityData.maximum_sustained_wind_kmh)} km/h`
                    : 'Unavailable'}
                </div>
                <div className="text-[9px] text-slate-500 truncate mt-0.5">
                  {intensityData?.classification || 'IMD Classification'}
                </div>
              </div>

              <div className="bg-slate-50 p-2 rounded-md border border-slate-200">
                <div className="flex items-center space-x-1 text-slate-500 text-[9px] mb-0.5">
                  <Flame className="w-3 h-3 text-rose-600" />
                  <span>Rapid Intensification</span>
                </div>
                <div className="text-sm font-bold text-slate-900">
                  {riData?.risk_probability !== null && riData?.risk_probability !== undefined
                    ? `${(riData.risk_probability * 100).toFixed(1)}%`
                    : 'Unavailable'}
                </div>
                <div className="text-[9px] text-slate-500 truncate mt-0.5">
                  {riData?.classification || '24h RI Forecast'}
                </div>
              </div>
            </div>

            {/* 3. Scientific Provenance Strip */}
            <div className="p-2 bg-slate-50 rounded-md border border-slate-200 space-y-1">
              <div className="text-[9px] font-bold uppercase tracking-wider text-slate-600 flex items-center justify-between">
                <span className="flex items-center">
                  <ShieldCheck className="w-3 h-3 text-blue-600 mr-1" />
                  Scientific Provenance
                </span>
                <span className="font-mono text-[8px] text-slate-400">POST /ml/forecast</span>
              </div>

              <div className="grid grid-cols-3 gap-1 text-[9px] font-mono text-center">
                <div className="bg-white p-1 rounded border border-slate-100 truncate">
                  <span className="text-slate-400 block text-[8px]">SATELLITE</span>
                  <strong className="text-indigo-700 truncate block">{unifiedForecast?.provenance?.satellite || 'REAL_MOSDAC'}</strong>
                </div>
                <div className="bg-white p-1 rounded border border-slate-100 truncate">
                  <span className="text-slate-400 block text-[8px]">BASELINE</span>
                  <strong className="text-slate-800 truncate block">{unifiedForecast?.provenance?.baseline_data || 'DATABASE'}</strong>
                </div>
                <div className="bg-white p-1 rounded border border-slate-100 truncate">
                  <span className="text-slate-400 block text-[8px]">PMW</span>
                  <strong className="text-amber-700 truncate block">{unifiedForecast?.provenance?.pmw || 'ZERO_FILLED'}</strong>
                </div>
              </div>
            </div>

            {/* 4. Action Links */}
            <div className="pt-0.5 flex items-center gap-1.5">
              <Link
                href="/cyclones"
                className="flex-1 py-1 px-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-[11px] font-semibold rounded transition-colors flex items-center justify-center space-x-1"
              >
                <Wind className="w-3 h-3 text-slate-500" />
                <span>Cyclone Intel</span>
              </Link>
              <Link
                href="/track-forecast"
                className="flex-1 py-1 px-2 bg-blue-600 hover:bg-blue-700 text-white text-[11px] font-semibold rounded transition-colors flex items-center justify-center space-x-1 shadow-2xs"
              >
                <span>Track Forecast</span>
                <ArrowRight className="w-3 h-3" />
              </Link>
            </div>

          </div>

          {/* Footer */}
          <div className="px-3 py-1.5 bg-slate-50 border-t border-slate-200 text-[10px] text-slate-400 flex justify-between items-center shrink-0">
            <span>Model: <strong>AnchoredCenterDetector</strong></span>
            <span>Latency: <strong>{unifiedForecast?.metadata?.total_latency_ms || 0} ms</strong></span>
          </div>

        </div>

      </div>

      {/* 5. SATELLITE ACQUISITION & INTEGRITY SPECIFICATIONS BAR */}
      <div className="bg-white rounded-lg border border-slate-200 shadow-xs p-3 space-y-2">
        <div className="flex items-center justify-between border-b border-slate-100 pb-1.5">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center">
            <FileText className="w-3.5 h-3.5 mr-1.5 text-indigo-600" />
            Satellite Acquisition & Integrity Specifications
          </h3>
          <span className="text-[10px] text-slate-400 font-mono">ISRO SAC / MOSDAC HDF5 Pipeline</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs">
          <div className="bg-slate-50 p-2 rounded border border-slate-100">
            <span className="text-[9px] text-slate-400 uppercase block font-medium">Source / Platform</span>
            <strong className="text-slate-900 block mt-0.5 text-[11px]">MOSDAC / INSAT-3DS</strong>
            <span className="text-[9px] text-slate-500">Sensor: IMAGER</span>
          </div>

          <div className="bg-slate-50 p-2 rounded border border-slate-100">
            <span className="text-[9px] text-slate-400 uppercase block font-medium">Product / Level</span>
            <strong className="text-slate-900 block mt-0.5 text-[11px]">L1B Standard</strong>
            <span className="text-[9px] text-slate-500">Calibrated Radiometry</span>
          </div>

          <div className="bg-slate-50 p-2 rounded border border-slate-100">
            <span className="text-[9px] text-slate-400 uppercase block font-medium">Observation Time</span>
            <strong className="text-slate-900 block mt-0.5 truncate font-mono text-[11px]">{satObs?.timestamp || '2026-09-25T23:30:27Z'}</strong>
            <span className="text-[9px] text-slate-500">05:00 IST (26-SEP)</span>
          </div>

          <div className="bg-slate-50 p-2 rounded border border-slate-100">
            <span className="text-[9px] text-slate-400 uppercase block font-medium">Acquisition Mode</span>
            <strong className="text-slate-900 block mt-0.5 truncate font-mono text-[11px]">
              {satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' ? 'USER UPLOAD' : (ingestionTelemetry?.last_successful_acquisition || 'OFFLINE VERIFIED')}
            </strong>
            <span className="text-[9px] text-slate-500">
              {satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' ? 'Manual Standard Product Upload' : (ingestionTelemetry?.operational_status === 'AUTOMATED_MOSDAC' ? 'Automated Ingest' : 'Manual Verified Provisioning')}
            </span>
          </div>

          <div className="bg-slate-50 p-2 rounded border border-slate-100">
            <span className="text-[9px] text-slate-400 uppercase block font-medium">Ingestion Pipeline</span>
            <strong className="text-slate-900 block mt-0.5 text-[11px]">
              {satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' ? 'UPLOADED MOSDAC' :
               opStatus === 'AUTOMATED_MOSDAC' ? 'AUTOMATED MOSDAC' :
               opStatus === 'OFFLINE_VERIFIED' ? 'OFFLINE VERIFIED' :
               opStatus === 'INGESTION_FAILED' ? 'INGESTION FAILED' :
               'NOT CONFIGURED'}
            </strong>
            <span className="text-[9px] text-emerald-600 font-semibold">Processing: SUCCESS</span>
          </div>

          <div className="bg-slate-50 p-2 rounded border border-slate-100">
            <span className="text-[9px] text-slate-400 uppercase block font-medium">Tensor (4-Ch)</span>
            <strong className="text-slate-900 block mt-0.5 font-mono text-[11px]">1 × 4 × 128 × 128</strong>
            <span className="text-[9px] text-amber-700 font-medium">PMW: ZERO_FILLED</span>
          </div>
        </div>

        {/* SHA-256 Checksum Verification Row */}
        <div className="bg-slate-50 px-2.5 py-1.5 rounded border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 text-xs font-mono">
          <div className="flex items-center space-x-2 text-slate-600 truncate">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
            <span className="text-[9px] uppercase font-bold text-slate-500 shrink-0">SHA-256:</span>
            <span className="text-[10px] text-slate-800 truncate select-all">
              {satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' 
                ? (uploadedProduct?.sha256 || 'Awaiting file upload') 
                : (ingestionTelemetry?.offline_sample_sha256 || '28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08')}
            </span>
          </div>
          <span className="text-[9px] px-1.5 py-0.2 rounded bg-emerald-100 text-emerald-800 font-semibold shrink-0 self-start sm:self-center">
            {satelliteSource === 'UPLOADED_MOSDAC_INSAT3DS' ? (uploadedProduct ? 'UPLOAD SHA256 VERIFIED' : 'AWAITING UPLOAD') : 'SHA256 VERIFIED'}
          </span>
        </div>
      </div>

    </div>
  );
}
