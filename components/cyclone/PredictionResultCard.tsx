import { PredictionResult } from '@/types/cyclone';
import { formatWindSpeed } from '@/lib/format';
import { Target, Wind, Thermometer, BrainCircuit, Clock, ShieldCheck } from 'lucide-react';

export function PredictionResultCard({ result }: { result: PredictionResult }) {
  return (
    <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-5">
      <div className="flex justify-between items-center border-b border-slate-100 pb-2 mb-4">
        <h3 className="text-lg font-bold text-slate-900">AI Analysis Results</h3>
        <span className="text-[10px] bg-blue-100 text-blue-800 px-2 py-0.5 rounded border border-blue-200 font-semibold uppercase tracking-wider">
          Model-Estimated
        </span>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="flex items-start">
          <div className="bg-blue-50 p-2 rounded-lg mr-3">
            <Target className="w-5 h-5 text-blue-600" />
          </div>
          <div>
            <div className="text-xs text-slate-500 font-medium">Estimated Center</div>
            <div className="text-sm font-bold text-slate-900">{result.center.lat.toFixed(2)}°N, {result.center.lon.toFixed(2)}°E</div>
          </div>
        </div>

        <div className="flex items-start">
          <div className="bg-blue-50 p-2 rounded-lg mr-3">
            <Wind className="w-5 h-5 text-blue-600" />
          </div>
          <div>
            <div className="text-xs text-slate-500 font-medium">Max Sustained Wind</div>
            <div className="text-sm font-bold text-slate-900">{formatWindSpeed(result.windSpeed)}</div>
          </div>
        </div>

        <div className="flex items-start">
          <div className="bg-blue-50 p-2 rounded-lg mr-3">
            <Thermometer className="w-5 h-5 text-blue-600" />
          </div>
          <div>
            <div className="text-xs text-slate-500 font-medium">Central Pressure</div>
            <div className="text-sm font-bold text-slate-900">{result.pressure} hPa</div>
          </div>
        </div>

        <div className="flex items-start">
          <div className="bg-blue-50 p-2 rounded-lg mr-3">
            <BrainCircuit className="w-5 h-5 text-blue-600" />
          </div>
          <div>
            <div className="text-xs text-slate-500 font-medium">IMD Category Classification</div>
            <div className="text-sm font-bold text-slate-900">{result.category}</div>
          </div>
        </div>
      </div>

      <div className="mt-6 pt-4 border-t border-slate-100">
        <div className="flex justify-between items-center mb-2">
          <div className="text-sm font-medium text-slate-700">Overall Model Confidence</div>
          <div className="text-sm font-bold text-blue-700">{result.confidence}%</div>
        </div>
        <div className="w-full bg-slate-100 rounded-full h-2">
          <div className="bg-blue-600 h-2 rounded-full" style={{ width: `${result.confidence}%` }}></div>
        </div>
      </div>

      <div className="mt-4 flex flex-col md:flex-row justify-between items-center text-xs text-slate-500 bg-slate-50 p-3 rounded-md border border-slate-100 gap-2">
        <div className="flex items-center w-full md:w-auto">
          <Clock className="w-4 h-4 mr-1.5" /> 
          <span>Inference Time: <span className="font-semibold text-slate-700">{new Date().toLocaleString()}</span> ({result.inferenceLatency}ms)</span>
        </div>
        <div className="flex items-center w-full md:w-auto">
          <ShieldCheck className="w-4 h-4 mr-1.5" />
          <span>Model Version: <span className="font-semibold text-slate-700">Shakti-Ai v1.0</span></span>
        </div>
      </div>
    </div>
  );
}
