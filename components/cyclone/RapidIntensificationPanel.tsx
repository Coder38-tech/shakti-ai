import { RIPrediction } from "@/types/cyclone";
import { formatMetricPercent } from "@/lib/format";
import { AlertTriangle, ShieldAlert, CheckCircle, Activity, Clock } from "lucide-react";

interface RIPanelProps {
  prediction: RIPrediction;
}

const RISK_COLORS: Record<string, { bg: string; text: string; icon: React.ReactNode }> = {
  Low: { bg: "bg-green-100", text: "text-green-800", icon: <CheckCircle className="w-5 h-5 text-green-600" /> },
  Moderate: { bg: "bg-yellow-100", text: "text-yellow-800", icon: <AlertTriangle className="w-5 h-5 text-yellow-600" /> },
  High: { bg: "bg-orange-100", text: "text-orange-800", icon: <ShieldAlert className="w-5 h-5 text-orange-600" /> },
  Critical: { bg: "bg-red-100", text: "text-red-800", icon: <AlertTriangle className="w-5 h-5 text-red-600 animate-pulse" /> },
  Unavailable: { bg: "bg-slate-100", text: "text-slate-700", icon: <AlertTriangle className="w-5 h-5 text-slate-500" /> },
};

export function RapidIntensificationPanel({ prediction }: RIPanelProps) {
  const config = RISK_COLORS[prediction.riskLevel] || RISK_COLORS["Low"];
  const calibratedProb = prediction.calibratedProbability ?? prediction.probability;
  const probValue = calibratedProb ?? 0;

  return (
    <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden mt-6">
      {/* Header */}
      <div className={`${config.bg} px-4 py-3 flex items-center justify-between border-b border-slate-200/50`}>
        <div className="flex items-center">
          {config.icon}
          <h3 className={`font-bold ml-2 ${config.text}`}>Rapid Intensification (RI) Analysis</h3>
        </div>
        <div className={`px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-white/50 border border-white/50 ${config.text}`}>
          {prediction.riskLevel === "Unavailable" ? "UNAVAILABLE" : `${prediction.riskLevel} RISK`}
        </div>
      </div>

      <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Left Column: Core Metrics */}
        <div className="space-y-4">
          <div className="bg-slate-50 p-4 rounded-lg border border-slate-100">
            <div className="flex justify-between items-baseline mb-2">
              <span className="text-sm font-semibold text-slate-700">Calibrated RI Probability</span>
              <span className={`text-2xl font-black ${config.text}`}>
                {calibratedProb !== null && calibratedProb !== undefined ? `${calibratedProb}%` : "Unavailable"}
              </span>
            </div>
            <div className="w-full bg-slate-200 rounded-full h-2">
              <div
                className={`h-2 rounded-full ${probValue >= 50 ? 'bg-red-500' : 'bg-blue-500'}`}
                style={{ width: `${Math.min(100, probValue)}%` }}
              ></div>
            </div>
            <div className="grid grid-cols-2 gap-2 mt-3 pt-2.5 border-t border-slate-200/70 text-xs">
              <div>
                <div className="text-[10px] text-slate-500 uppercase">Raw Sigmoid Output</div>
                <div className="font-semibold text-slate-800">
                  {prediction.rawProbability !== null && prediction.rawProbability !== undefined
                    ? `${prediction.rawProbability}%`
                    : "Unavailable"}
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500 uppercase">Decision Threshold</div>
                <div className="font-semibold text-slate-800">
                  {prediction.decisionThreshold !== null && prediction.decisionThreshold !== undefined
                    ? `${prediction.decisionThreshold}%`
                    : "N/A"}
                </div>
              </div>
              <div className="col-span-2">
                <div className="text-[10px] text-slate-500 uppercase">Calibration Status</div>
                <div className="font-mono text-[11px] text-slate-700">
                  {prediction.calibrationStatus || "Unavailable"}
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-500 mt-3 flex items-center">
              <Clock className="w-3.5 h-3.5 mr-1" /> Lead Time: <span className="font-semibold text-slate-700 ml-1">{prediction.leadTime}</span>
            </p>
          </div>

          <div>
            <h4 className="text-xs font-bold text-slate-800 uppercase tracking-wider mb-2 border-b border-slate-100 pb-1">Threshold Criteria</h4>
            <p className="text-sm text-slate-600 bg-slate-50 p-2 rounded border border-slate-100">
              {prediction.thresholdDefinition}
            </p>
          </div>

          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-1 mb-2">
              <h4 className="text-xs font-bold text-slate-800 uppercase tracking-wider">Model Benchmark Metrics</h4>
              <span className="text-[10px] text-slate-500">{prediction.modelMetrics.evaluationDate}</span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div className="bg-slate-50 p-2 rounded border border-slate-100">
                <div className="text-[10px] text-slate-500 uppercase">Precision</div>
                <div className="text-sm font-bold text-slate-800">
                  {formatMetricPercent(prediction.modelMetrics.precision)}
                </div>
              </div>
              <div className="bg-slate-50 p-2 rounded border border-slate-100">
                <div className="text-[10px] text-slate-500 uppercase">Recall</div>
                <div className="text-sm font-bold text-slate-800">
                  {formatMetricPercent(prediction.modelMetrics.recall)}
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-500 mt-2 bg-slate-50 p-2 rounded italic">
              &quot; {prediction.modelMetrics.limitationNote} &quot;
            </p>
          </div>
        </div>

        {/* Right Column: Trend Signals */}
        <div>
          <h4 className="text-xs font-bold text-slate-800 uppercase tracking-wider mb-3 flex items-center">
            <Activity className="w-4 h-4 mr-1.5 text-blue-600" /> Precursor Signals
          </h4>
          <div className="space-y-3">
            <div className="flex justify-between items-start border-b border-slate-50 pb-2">
              <span className="text-sm text-slate-600">Wind Speed Trend</span>
              <span className="text-sm font-semibold text-slate-900 text-right">{prediction.signals.windSpeedChange}</span>
            </div>
            <div className="flex justify-between items-start border-b border-slate-50 pb-2">
              <span className="text-sm text-slate-600">Pressure Trend</span>
              <span className="text-sm font-semibold text-slate-900 text-right">{prediction.signals.pressureTrend}</span>
            </div>
            <div className="flex justify-between items-start border-b border-slate-50 pb-2">
              <span className="text-sm text-slate-600">Sea Surface Temp</span>
              <span className="text-sm font-semibold text-slate-900 text-right">{prediction.signals.seaSurfaceTemp}</span>
            </div>
            <div className="flex justify-between items-start border-b border-slate-50 pb-2">
              <span className="text-sm text-slate-600">Ocean Heat Content</span>
              <span className="text-sm font-semibold text-slate-900 text-right">{prediction.signals.oceanHeatContent}</span>
            </div>
            <div className="flex flex-col border-b border-slate-50 pb-2">
              <span className="text-sm text-slate-600 mb-1">Temporal Satellite Features</span>
              <span className="text-sm font-semibold text-slate-900 leading-snug">{prediction.signals.temporalSatelliteFeatures}</span>
            </div>
            <div className="mt-4 bg-slate-50 border border-slate-100 rounded p-3 text-xs text-slate-500 italic">
              <span className="font-semibold text-slate-700 not-italic block mb-1">Model Note:</span>
              RI probability is produced by the deployed PyTorch RI model. Satellite telemetry feed is awaiting live API handshake.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
