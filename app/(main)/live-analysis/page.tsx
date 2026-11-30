"use client";

import { useState, useEffect } from 'react';
import { UploadCloud, FileCheck2, Loader2, AlertCircle, Target, BrainCircuit, Wind, ShieldAlert, Database } from 'lucide-react';
import { Cyclone, UnifiedForecastResponse, ModelMetrics, SatelliteUploadResponse } from '@/types/cyclone';
import { apiClient } from '@/lib/api/client';
import { formatWindSpeed, formatMetricPercent } from '@/lib/format';
import { OperationalEvidencePanel } from '@/components/cyclone/OperationalEvidencePanel';

export default function LiveAnalysisPage() {
  const [cyclones, setCyclones] = useState<Cyclone[]>([]);
  const [selectedCycloneId, setSelectedCycloneId] = useState<string>('');
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<'idle' | 'uploading' | 'processing' | 'success' | 'error'>('idle');
  const [uploadMeta, setUploadMeta] = useState<SatelliteUploadResponse | null>(null);
  const [forecast, setForecast] = useState<UnifiedForecastResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null);
  const [loadingInit, setLoadingInit] = useState(true);

  useEffect(() => {
    async function loadInit() {
      try {
        const [cycloneList, metricsData] = await Promise.all([
          apiClient.getCyclones().catch(() => [] as Cyclone[]),
          apiClient.getMetrics().catch(() => null),
        ]);
        setCyclones(cycloneList);
        if (cycloneList.length > 0) {
          setSelectedCycloneId(cycloneList[0].id);
        }
        setMetrics(metricsData);
      } catch (e) {
        console.error("Failed to load initial live analysis metadata", e);
      } finally {
        setLoadingInit(false);
      }
    }
    loadInit();
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) {
      setFile(selected);
      setStatus('idle');
      setUploadMeta(null);
      setForecast(null);
      setErrorMsg(null);
    }
  };

  const handleAnalyze = async () => {
    if (!file) return;
    if (!selectedCycloneId) {
      setStatus('error');
      setErrorMsg('No active cyclone anchor selected. Anchored center detection requires an active storm in the database.');
      return;
    }

    setErrorMsg(null);
    setStatus('uploading');
    try {
      const uploaded = await apiClient.uploadSatelliteProduct(file);
      setUploadMeta(uploaded);

      setStatus('processing');
      const unified = await apiClient.getUnifiedForecast({
        cyclone_id: selectedCycloneId,
        satellite_source: 'UPLOADED_MOSDAC_INSAT3DS',
        satellite_file_path: uploaded.file_path,
        crop_size_km: 500.0,
      });
      setForecast(unified);
      setStatus('success');
    } catch (err: unknown) {
      console.error(err);
      setStatus('error');
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'Failed to analyze INSAT-3DS product. Ensure the backend service is running and the .h5 file is valid.'
      );
    }
  };

  const isBusy = status === 'uploading' || status === 'processing';
  const center = forecast?.center;
  const intensity = forecast?.intensity;
  const ri = forecast?.rapid_intensification;

  return (
    <div className="max-w-5xl mx-auto h-full flex flex-col space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Live Satellite Analysis</h1>
        <p className="text-sm text-slate-500 mt-1">
          Upload a calibrated INSAT-3DS L1B Standard HDF5 (.h5 / .hdf5) product to run the supported SHAKTI AI unified forecast pipeline.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Upload Column */}
        <div className="bg-white p-6 rounded-lg border border-slate-200 shadow-sm flex flex-col space-y-4">
          <h2 className="text-lg font-semibold text-slate-900">INSAT-3DS Product Upload</h2>

          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">
              Target Storm Anchor
            </label>
            {loadingInit ? (
              <div className="h-9 bg-slate-100 rounded animate-pulse" />
            ) : cyclones.length === 0 ? (
              <div className="p-2.5 bg-amber-50 border border-amber-200 rounded text-xs text-amber-800 flex items-center">
                <Database className="w-4 h-4 mr-2 shrink-0" />
                No active cyclones in database. Cannot run anchored center detection without a storm record.
              </div>
            ) : (
              <select
                value={selectedCycloneId}
                onChange={(e) => setSelectedCycloneId(e.target.value)}
                disabled={isBusy}
                className="w-full text-sm bg-slate-50 border border-slate-200 rounded-md px-3 py-2 text-slate-900"
              >
                {cyclones.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name || c.id} ({c.id})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex-1 border-2 border-dashed border-slate-300 rounded-lg flex flex-col items-center justify-center p-6 text-center hover:bg-slate-50 transition-colors relative min-h-[240px]">
            <input
              type="file"
              className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              accept=".h5,.hdf5"
              onChange={handleFileChange}
              disabled={isBusy}
            />
            {file ? (
              <div className="flex flex-col items-center w-full h-full justify-center space-y-2">
                <FileCheck2 className="w-10 h-10 text-blue-600" />
                <div className="text-sm font-medium text-slate-900">{file.name}</div>
                <div className="text-xs text-slate-500">
                  {(file.size / (1024 * 1024)).toFixed(2)} MB — INSAT-3DS L1B HDF5
                </div>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center h-full">
                <UploadCloud className="w-12 h-12 text-blue-500 mb-3" />
                <h3 className="text-sm font-medium text-slate-900">Drop INSAT-3DS HDF5 file here or click to upload</h3>
                <p className="text-xs text-slate-500 mt-1">Supports official .h5 / .hdf5 L1B Standard products</p>
              </div>
            )}
          </div>

          <button
            onClick={handleAnalyze}
            disabled={!file || !selectedCycloneId || isBusy}
            className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white rounded-md font-medium transition-colors disabled:opacity-50 flex items-center justify-center"
          >
            {isBusy ? (
              <>
                <Loader2 className="w-5 h-5 mr-2 animate-spin" />
                {status === 'uploading' ? 'Uploading & Validating HDF5...' : 'Running Unified Forecast...'}
              </>
            ) : (
              'Run Operational Analysis'
            )}
          </button>

          {status === 'error' && (
            <div className="p-3 bg-red-50 border border-red-200 rounded-md flex items-start text-red-700 text-sm">
              <AlertCircle className="w-5 h-5 mr-2 shrink-0 mt-0.5" />
              <p>{errorMsg}</p>
            </div>
          )}
        </div>

        {/* Results Column */}
        <div className="flex flex-col space-y-6">
          {isBusy && (
            <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-12 flex flex-col items-center justify-center text-center h-full">
              <div className="relative mb-6">
                <div className="w-16 h-16 border-4 border-slate-100 rounded-full"></div>
                <div className="w-16 h-16 border-4 border-blue-500 border-t-transparent rounded-full animate-spin absolute top-0 left-0"></div>
                <Target className="w-6 h-6 text-blue-600 absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900">
                {status === 'uploading' ? 'Validating Satellite HDF5' : 'Analyzing INSAT-3DS Imagery'}
              </h3>
              <p className="text-sm text-slate-500 mt-2 max-w-xs">
                Extracting calibrated IR/WV/VIS channels around the database anchor and running unified inference...
              </p>
            </div>
          )}

          {status === 'idle' && (
            <div className="bg-slate-50 rounded-lg border border-slate-200 border-dashed p-12 flex flex-col items-center justify-center text-center text-slate-400 h-full">
              <BrainCircuit className="w-16 h-16 mb-4 opacity-50" />
              <p>Upload a validated INSAT-3DS .h5 product to view unified SHAKTI AI analysis results</p>
            </div>
          )}

          {status === 'success' && forecast && (
            <div className="space-y-6">
              <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-5 space-y-4">
                <div className="flex justify-between items-center border-b border-slate-100 pb-2">
                  <h3 className="text-lg font-bold text-slate-900">Unified Analysis Results</h3>
                  <span className="text-[10px] bg-blue-100 text-blue-800 px-2 py-0.5 rounded border border-blue-200 font-semibold uppercase tracking-wider">
                    {forecast.provenance?.center || center?.status || 'UNKNOWN'}
                  </span>
                </div>

                {uploadMeta && (
                  <div className="text-xs text-slate-600 bg-slate-50 p-2.5 rounded border border-slate-100">
                    <div>
                      Product: <strong>{uploadMeta.filename}</strong> ({uploadMeta.satellite} / {uploadMeta.sensor})
                    </div>
                    <div className="font-mono text-[11px] text-slate-500 mt-0.5">
                      SHA-256: {uploadMeta.sha256.slice(0, 16)}...
                    </div>
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                  <div className="p-3 bg-slate-50 rounded border border-slate-100">
                    <div className="flex items-center text-xs text-slate-500 font-medium mb-1">
                      <Target className="w-4 h-4 mr-1.5 text-blue-600" /> Center Detection
                    </div>
                    {center?.data_available &&
                      center.latitude !== null &&
                      center.latitude !== undefined &&
                      center.longitude !== null &&
                      center.longitude !== undefined ? (
                      <div className="font-bold text-slate-900">
                        {center.latitude.toFixed(2)}°N, {center.longitude.toFixed(2)}°E
                      </div>
                    ) : (
                      <div className="text-xs font-semibold text-amber-700">
                        {center?.status || 'UNAVAILABLE'} — {center?.reason || 'No anchor or imagery available'}
                      </div>
                    )}
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      Confidence: {center?.confidence !== null && center?.confidence !== undefined ? `${center.confidence}%` : (center?.confidence_status || 'UNCALIBRATED')}
                    </div>
                  </div>

                  <div className="p-3 bg-slate-50 rounded border border-slate-100">
                    <div className="flex items-center text-xs text-slate-500 font-medium mb-1">
                      <Wind className="w-4 h-4 mr-1.5 text-blue-600" /> Intensity Estimate
                    </div>
                    {intensity ? (
                      <>
                        <div className="font-bold text-slate-900">
                          {formatWindSpeed(intensity.maximum_sustained_wind_kmh)} ({intensity.classification || 'N/A'})
                        </div>
                        <div className="text-[11px] text-slate-500 mt-0.5">
                          {intensity.maximum_sustained_wind_knots ?? 'N/A'} kt • Confidence: {intensity.confidence_status || 'UNCALIBRATED'}
                        </div>
                      </>
                    ) : (
                      <div className="text-xs font-semibold text-amber-700">
                        Unavailable ({forecast.provenance?.intensity || 'UNAVAILABLE'})
                      </div>
                    )}
                  </div>

                  <div className="p-3 bg-slate-50 rounded border border-slate-100 md:col-span-2">
                    <div className="flex items-center text-xs text-slate-500 font-medium mb-1">
                      <ShieldAlert className="w-4 h-4 mr-1.5 text-blue-600" /> Rapid Intensification (24h)
                    </div>
                    {ri && ri.risk_probability !== null ? (
                      <div className="space-y-1 text-xs">
                        <div className="font-bold text-slate-900">
                          {ri.classification} — Calibrated: {(ri.risk_probability * 100).toFixed(1)}%
                          {ri.raw_probability !== null && ri.raw_probability !== undefined
                            ? ` (Raw: ${(ri.raw_probability * 100).toFixed(1)}%)`
                            : ''}
                        </div>
                        <div className="text-slate-500">
                          Calibration: {ri.confidence_status || 'PLATT_SCALED_VAL_SET'} • Threshold:{' '}
                          {ri.decision_threshold !== null && ri.decision_threshold !== undefined
                            ? `${(ri.decision_threshold * 100).toFixed(1)}%`
                            : 'N/A'}
                        </div>
                        {metrics?.riDetails && (
                          <div className="text-slate-500">
                            Raw Test Benchmark: P={formatMetricPercent(metrics.riDetails.precision)}, R={formatMetricPercent(metrics.riDetails.recall)}
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="text-xs font-semibold text-amber-700">
                        Unavailable ({forecast.provenance?.rapid_intensification || 'MISSING_WIND_SPEED'})
                      </div>
                    )}
                  </div>
                </div>

                {forecast.warnings && forecast.warnings.length > 0 && (
                  <div className="p-3 bg-amber-50 border border-amber-200 rounded text-xs text-amber-800 space-y-1">
                    {forecast.warnings.map((w, i) => (
                      <div key={i}>• {w}</div>
                    ))}
                  </div>
                )}
              </div>

              <OperationalEvidencePanel metrics={metrics} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
