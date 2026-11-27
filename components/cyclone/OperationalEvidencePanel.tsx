import { ModelMetrics } from "@/types/cyclone";
import { AlertCircle, FileCheck, BrainCircuit, Activity, Database, Scale, Thermometer, Wind, CheckCircle2 } from "lucide-react";

export function OperationalEvidencePanel({ metrics }: { metrics: ModelMetrics | null }) {
  if (!metrics) return null;

  const isValidated = metrics.type === 'VALIDATED';

  return (
    <div className="bg-white rounded-lg border border-slate-200 shadow-sm mt-6 overflow-hidden">
      <div className="bg-slate-50 border-b border-slate-200 px-5 py-4 flex items-center justify-between">
        <div className="flex items-center">
          <FileCheck className="w-5 h-5 text-slate-700 mr-2" />
          <h3 className="text-lg font-bold text-slate-900">Model Evidence & Provenance</h3>
        </div>
        {!isValidated ? (
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200">
            <AlertCircle className="w-3.5 h-3.5 mr-1" />
            Not yet validated
          </span>
        ) : (
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-200">
            <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
            Validated for Operations
          </span>
        )}
      </div>

      <div className="p-5">
        <div className="bg-slate-50 rounded p-4 mb-6 text-sm text-slate-700 border border-slate-100">
          <p className="font-semibold mb-1 flex items-center text-slate-800">
            <BrainCircuit className="w-4 h-4 mr-2 text-blue-600" />
            Model Architecture
          </p>
          <p>
            Shakti Ai utilizes a multi-modal Late Fusion Attention Network combining Convolutional Neural Networks (CNN) for visual feature extraction from satellite imagery, and Transformer encoders for time-series meteorological data.
          </p>
        </div>

        {!isValidated ? (
          <div className="text-center py-8">
            <AlertCircle className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <p className="text-slate-600 font-medium">Operational evidence unavailable.</p>
            <p className="text-sm text-slate-500 mt-1">This model iteration is currently in demonstration mode and lacks formal validation against historical datasets.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-6">
            {/* Validation Metadata */}
            <div className="space-y-4">
              <h4 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2 flex items-center">
                <Database className="w-4 h-4 mr-2 text-slate-500" /> Validation Metadata
              </h4>
              <ul className="space-y-2 text-sm">
                <li className="flex justify-between">
                  <span className="text-slate-500">Dataset Reference:</span>
                  <span className="font-medium text-slate-900 text-right">INSAT-3D Archive (2014-2023)</span>
                </li>
                <li className="flex justify-between">
                  <span className="text-slate-500">Sample Size:</span>
                  <span className="font-medium text-slate-900">45,210 images</span>
                </li>
                <li className="flex justify-between">
                  <span className="text-slate-500">Evaluation Date:</span>
                  <span className="font-medium text-slate-900">15-Aug-2026</span>
                </li>
              </ul>
            </div>

            {/* Performance Metrics */}
            <div className="space-y-4">
              <h4 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2 flex items-center">
                <Activity className="w-4 h-4 mr-2 text-slate-500" /> Performance Metrics
              </h4>
              <ul className="space-y-2 text-sm">
                <li className="flex justify-between items-center">
                  <span className="text-slate-500">Center Detection Accuracy:</span>
                  <span className="font-medium text-slate-900">{metrics.centerDetectionAccuracy}%</span>
                </li>
                <li className="flex justify-between items-center">
                  <span className="text-slate-500">Mean Distance Error:</span>
                  <span className="font-medium text-slate-900">{metrics.centerDistanceError} km</span>
                </li>
                <li className="flex justify-between items-center">
                  <span className="text-slate-500">Intensity MAE:</span>
                  <span className="font-medium text-slate-900">{metrics.intensityMAE} kts</span>
                </li>
                <li className="flex justify-between items-center">
                  <span className="text-slate-500">Intensity RMSE:</span>
                  <span className="font-medium text-slate-900">{metrics.intensityRMSE} kts</span>
                </li>
              </ul>
            </div>
          </div>
        )}

        {/* Limitations Disclaimer */}
        <div className="mt-6 border-t border-slate-100 pt-5">
          <h4 className="text-sm font-bold text-slate-800 flex items-center mb-2">
            <Scale className="w-4 h-4 mr-2 text-slate-500" /> Known Limitations & Uncertainty
          </h4>
          <p className="text-xs text-slate-500 leading-relaxed">
            Estimations derived from visual patterns may degrade under high shear conditions or when the center is obscured by deep convection. Intensity estimations (MAE) are trained on best-track historical records which inherently contain observational uncertainty. Always cross-reference with official IMD bulletins for operational decision-making.
          </p>
        </div>
      </div>
    </div>
  );
}
