"use client";

import { useState, useEffect } from 'react';
import { UploadCloud, FileImage, Loader2, AlertCircle, Target, BrainCircuit } from 'lucide-react';
import { PredictionResult, ModelMetrics } from '@/types/cyclone';
import { apiClient } from '@/lib/api/client';
import { PredictionResultCard } from '@/components/cyclone/PredictionResultCard';
import { OperationalEvidencePanel } from '@/components/cyclone/OperationalEvidencePanel';

export default function LiveAnalysisPage() {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [status, setStatus] = useState<'idle' | 'uploading' | 'processing' | 'success' | 'error'>('idle');
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null);

  useEffect(() => {
    async function loadMetrics() {
      try {
        const metricsData = await apiClient.getMetrics();
        setMetrics(metricsData);
      } catch (e) {
        console.error("Failed to load metrics", e);
      }
    }
    loadMetrics();
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) {
      setFile(selected);
      setPreviewUrl(URL.createObjectURL(selected));
      setStatus('idle');
      setResult(null);
      setErrorMsg(null);
    }
  };

  const handleAnalyze = async () => {
    if (!file) return;

    setStatus('processing');
    const formData = new FormData();
    formData.append('file', file);

    try {
      // Calls our API client service abstraction
      const prediction = await apiClient.predictAll(formData);
      setResult(prediction);
      setStatus('success');
    } catch (err) {
      console.error(err);
      setStatus('error');
      setErrorMsg('Failed to process image. Make sure the operational backend service is running.');
    }
  };

  return (
    <div className="max-w-5xl mx-auto h-full flex flex-col space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Live Satellite Analysis</h1>
        <p className="text-sm text-slate-500 mt-1">Upload INSAT-3D/3DR or other satellite imagery for AI-powered operational cyclone detection.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Upload Column */}
        <div className="bg-white p-6 rounded-lg border border-slate-200 shadow-sm flex flex-col">
          <h2 className="text-lg font-semibold text-slate-900 mb-4">Imagery Upload</h2>
          
          <div className="flex-1 border-2 border-dashed border-slate-300 rounded-lg flex flex-col items-center justify-center p-6 text-center hover:bg-slate-50 transition-colors relative min-h-[300px]">
            <input 
              type="file" 
              className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              accept=".jpg,.jpeg,.png,.tif,.tiff"
              onChange={handleFileChange}
              disabled={status === 'processing'}
            />
            {previewUrl ? (
              <div className="flex flex-col items-center w-full h-full justify-center">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={previewUrl} alt="Satellite Preview" className="max-h-48 object-contain rounded mb-4 shadow-sm" />
                <div className="flex items-center text-sm text-slate-600 bg-white px-3 py-1 rounded-full border border-slate-200">
                  <FileImage className="w-4 h-4 mr-2" /> {file?.name}
                </div>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center h-full">
                <UploadCloud className="w-12 h-12 text-blue-500 mb-3" />
                <h3 className="text-sm font-medium text-slate-900">Drop imagery here or click to upload</h3>
                <p className="text-xs text-slate-500 mt-1">Supports PNG, JPG, JPEG, and GeoTIFF</p>
              </div>
            )}
          </div>

          <button
            onClick={handleAnalyze}
            disabled={!file || status === 'processing'}
            className="mt-6 w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white rounded-md font-medium transition-colors disabled:opacity-50 flex items-center justify-center"
          >
            {status === 'processing' ? (
              <><Loader2 className="w-5 h-5 mr-2 animate-spin" /> Processing with Shakti Ai...</>
            ) : (
              'Run Operational Analysis'
            )}
          </button>

          {status === 'error' && (
            <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-md flex items-start text-red-700 text-sm">
              <AlertCircle className="w-5 h-5 mr-2 shrink-0" />
              <p>{errorMsg}</p>
            </div>
          )}
        </div>

        {/* Results Column */}
        <div className="flex flex-col space-y-6">
          {status === 'processing' && (
            <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-12 flex flex-col items-center justify-center text-center h-full">
              <div className="relative mb-6">
                <div className="w-16 h-16 border-4 border-slate-100 rounded-full"></div>
                <div className="w-16 h-16 border-4 border-blue-500 border-t-transparent rounded-full animate-spin absolute top-0 left-0"></div>
                <Target className="w-6 h-6 text-blue-600 absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900">Analyzing Satellite Imagery</h3>
              <p className="text-sm text-slate-500 mt-2 max-w-xs">
                Running CNN visual feature extraction and cross-referencing meteorological priors...
              </p>
            </div>
          )}

          {status === 'idle' && !previewUrl && (
            <div className="bg-slate-50 rounded-lg border border-slate-200 border-dashed p-12 flex flex-col items-center justify-center text-center text-slate-400 h-full">
              <BrainCircuit className="w-16 h-16 mb-4 opacity-50" />
              <p>Upload an image to see Shakti Ai operational analysis results</p>
            </div>
          )}

          {status === 'success' && result && (
            <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 space-y-6">
              <PredictionResultCard result={result} />
              <OperationalEvidencePanel metrics={metrics} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
