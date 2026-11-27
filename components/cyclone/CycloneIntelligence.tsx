import { Cyclone } from '@/types/cyclone';
import { formatWindSpeed } from '@/lib/format';
import { Wind, Thermometer, Navigation, Activity, BrainCircuit, Loader2, Database, Clock, ShieldCheck, AlertTriangle } from 'lucide-react';
import { useState } from 'react';
import { apiClient } from '@/lib/api/client';

export function CycloneIntelligence({ cyclone }: { cyclone: Cyclone }) {
  const [aiAnalysis, setAiAnalysis] = useState<string | null>(null);
  const [loadingAi, setLoadingAi] = useState(false);

  const generateAiAnalysis = async () => {
    setLoadingAi(true);
    try {
      const response = await apiClient.chat(
        `Provide a concise but detailed AI analysis and summarize all critical information and risks for the cyclone ${cyclone.name || cyclone.id}.`,
        { cyclone }
      );
      setAiAnalysis(response.answer);
    } catch (e) {
      console.error(e);
      setAiAnalysis("Failed to generate AI analysis. Please check your AI service connection.");
    } finally {
      setLoadingAi(false);
    }
  };

  return (
    <div className="bg-white rounded-lg border border-slate-200 shadow-sm flex flex-col h-full overflow-hidden">
      <div className="bg-slate-50 border-b border-slate-200 p-4">
        <h2 className="text-lg font-bold text-slate-900 flex items-center">
          <Wind className="w-5 h-5 mr-2 text-blue-600" />
          {cyclone.name || 'Unnamed Cyclone'}
        </h2>
        <div className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-800 mt-2">
          {cyclone.currentCategory}
        </div>
      </div>
      
      <div className="p-4 pb-8 space-y-4 flex-1 overflow-y-auto min-h-0">
        <div className="grid grid-cols-2 gap-4">
          <div className="p-3 bg-slate-50 rounded-md">
            <div className="text-xs text-slate-500 mb-1 flex items-center"><Wind className="w-3 h-3 mr-1"/> Wind Speed</div>
            <div className="text-lg font-semibold text-slate-900">{formatWindSpeed(cyclone.windSpeed)}</div>
          </div>
          <div className="p-3 bg-slate-50 rounded-md">
            <div className="text-xs text-slate-500 mb-1 flex items-center"><Thermometer className="w-3 h-3 mr-1"/> Pressure</div>
            <div className="text-lg font-semibold text-slate-900">{cyclone.pressure !== null ? `${cyclone.pressure} hPa` : 'Unavailable'}</div>
          </div>
          <div className="p-3 bg-slate-50 rounded-md">
            <div className="text-xs text-slate-500 mb-1 flex items-center"><Navigation className="w-3 h-3 mr-1"/> Coordinates</div>
            <div className="text-sm font-semibold text-slate-900">{cyclone.coordinates ? `${cyclone.coordinates.lat}°N, ${cyclone.coordinates.lon}°E` : 'Unavailable'}</div>
          </div>
          <div className="p-3 bg-slate-50 rounded-md">
            <div className="text-xs text-slate-500 mb-1 flex items-center"><Activity className="w-3 h-3 mr-1"/> Movement</div>
            <div className="text-sm font-semibold text-slate-900">{cyclone.movementSpeed !== null && cyclone.movementDirection !== null ? `${cyclone.movementSpeed} km/h @ ${cyclone.movementDirection}°` : 'Unavailable'}</div>
          </div>
        </div>

        <div className="mt-4 p-4 border border-slate-200 bg-slate-50 rounded-md">
          <h4 className="text-sm font-semibold text-slate-700 mb-3 flex items-center"><Database className="w-4 h-4 mr-1.5" /> Data Telemetry</h4>
          <div className="grid grid-cols-2 gap-y-2 text-xs">
            <div className="text-slate-500">Quality Status</div>
            <div className={`font-medium flex items-center ${cyclone.dataQuality === 'High' ? 'text-emerald-600' : cyclone.dataQuality === 'Degraded' ? 'text-amber-600' : 'text-red-600'}`}>
              {cyclone.dataQuality === 'High' ? <ShieldCheck className="w-3 h-3 mr-1" /> : <AlertTriangle className="w-3 h-3 mr-1" />}
              {cyclone.dataQuality}
            </div>
            <div className="text-slate-500">Source</div>
            <div className="font-medium text-slate-700">{cyclone.source}</div>
            <div className="text-slate-500">Freshness</div>
            <div className="font-medium text-slate-700">{cyclone.freshnessLabel}</div>
            <div className="text-slate-500">Last Processed</div>
            <div className="font-medium text-slate-700 flex items-center">
              <Clock className="w-3 h-3 mr-1" />
              {new Date(cyclone.processingTimestamp || new Date()).toLocaleTimeString()}
            </div>
          </div>
        </div>

        {cyclone.modelConfidence !== null && (
          <div className="mt-4 p-4 border border-blue-100 bg-blue-50 rounded-md">
            <h4 className="text-sm font-semibold text-blue-900 mb-2">Model Intelligence</h4>
            <div className="flex justify-between items-center mb-1">
              <span className="text-xs text-blue-800">Confidence</span>
              <span className="text-xs font-bold text-blue-900">{cyclone.modelConfidence}%</span>
            </div>
            <div className="w-full bg-blue-200 rounded-full h-1.5 mb-3">
              <div className="bg-blue-600 h-1.5 rounded-full" style={{ width: `${cyclone.modelConfidence}%` }}></div>
            </div>
            
            <div className="flex justify-between items-center">
              <span className="text-xs text-blue-800">Rapid Intensification</span>
              <span className={`text-xs font-bold ${cyclone.rapidIntensification ? 'text-red-600' : 'text-emerald-600'}`}>
                {cyclone.rapidIntensification ? 'High Risk' : 'Low Risk'}
              </span>
            </div>
          </div>
        )}

        {/* AI Analysis Section */}
        <div className="mt-4">
          {!aiAnalysis && !loadingAi ? (
            <button 
              onClick={generateAiAnalysis}
              className="w-full py-2.5 px-4 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-sm font-medium rounded-md border border-indigo-200 flex items-center justify-center transition-colors"
            >
              <BrainCircuit className="w-4 h-4 mr-2" />
              Generate AI Analysis
            </button>
          ) : loadingAi ? (
            <div className="w-full py-4 flex flex-col items-center justify-center text-indigo-600">
              <Loader2 className="w-6 h-6 animate-spin mb-2" />
              <span className="text-xs font-medium">Generating AI Analysis...</span>
            </div>
          ) : (
            <div className="p-4 bg-indigo-50 border border-indigo-100 rounded-md">
              <h4 className="text-sm font-bold text-indigo-900 mb-2 flex items-center">
                <BrainCircuit className="w-4 h-4 mr-2" />
                AI Analysis
              </h4>
              <p className="text-sm text-indigo-800 whitespace-pre-wrap leading-relaxed">{aiAnalysis}</p>
              <button 
                onClick={generateAiAnalysis}
                className="mt-3 text-xs font-medium text-indigo-600 hover:text-indigo-800 flex items-center"
              >
                <Activity className="w-3 h-3 mr-1" />
                Regenerate
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
