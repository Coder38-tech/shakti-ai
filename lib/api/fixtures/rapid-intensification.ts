import { RIPrediction } from "@/types/cyclone";

export const MOCK_RI_PREDICTIONS: Record<string, RIPrediction> = {
  "AMPHAN-2020": {
    cycloneId: "AMPHAN-2020",
    riskLevel: "Critical",
    probability: 92,
    leadTime: "24h",
    thresholdDefinition: "≥30 knots (55 km/h) increase in 24 hours",
    signals: {
      windSpeedChange: "+45kt / 24h",
      pressureTrend: "-32 hPa / 24h",
      seaSurfaceTemp: "31.2°C (Anomalously High)",
      oceanHeatContent: "Very High (>110 kJ/cm²)",
      temporalSatelliteFeatures: "Rapid eye clearing and symmetric CDO consolidation observed in 37GHz microwave imagery.",
    },
    modelMetrics: {
      precision: 88.5,
      recall: 82.1,
      evaluationDate: "2024-01-15",
      limitationNote: "Model precision degrades slightly during complex eyewall replacement cycles. Operator review strongly recommended.",
    },
  },
  "MICHAUNG-2023": {
    cycloneId: "MICHAUNG-2023",
    riskLevel: "Low",
    probability: 15,
    leadTime: "24h",
    thresholdDefinition: "≥30 knots (55 km/h) increase in 24 hours",
    signals: {
      windSpeedChange: "+10kt / 24h",
      pressureTrend: "-8 hPa / 24h",
      seaSurfaceTemp: "28.5°C",
      oceanHeatContent: "Moderate (60 kJ/cm²)",
      temporalSatelliteFeatures: "Asymmetric convection; dry air entrainment visible in water vapor imagery.",
    },
    modelMetrics: {
      precision: 88.5,
      recall: 82.1,
      evaluationDate: "2024-01-15",
      limitationNote: "Model precision degrades slightly during complex eyewall replacement cycles. Operator review strongly recommended.",
    },
  },
  "FANI-2019": {
    cycloneId: "FANI-2019",
    riskLevel: "High",
    probability: 78,
    leadTime: "24h",
    thresholdDefinition: "≥30 knots (55 km/h) increase in 24 hours",
    signals: {
      windSpeedChange: "+35kt / 24h",
      pressureTrend: "-22 hPa / 24h",
      seaSurfaceTemp: "30.8°C",
      oceanHeatContent: "High (>95 kJ/cm²)",
      temporalSatelliteFeatures: "Deepening convection core, establishing outflow channels.",
    },
    modelMetrics: {
      precision: 88.5,
      recall: 82.1,
      evaluationDate: "2024-01-15",
      limitationNote: "Model precision degrades slightly during complex eyewall replacement cycles. Operator review strongly recommended.",
    },
  }
};

export function generateGenericRIPrediction(cycloneId: string, currentCategory: string | null | undefined): RIPrediction {
  // Simple heuristic: if it's already a severe storm, we just mark it moderate/low in generic fallback
  const riskLevel = currentCategory?.includes('Severe') ? 'Moderate' : 'Low';
  const prob = riskLevel === 'Moderate' ? 45 : 12;

  return {
    cycloneId,
    riskLevel,
    probability: prob,
    leadTime: "24h",
    thresholdDefinition: "≥30 knots (55 km/h) increase in 24 hours",
    signals: {
      windSpeedChange: "Stable (+5kt / 24h)",
      pressureTrend: "Stable (-2 hPa / 24h)",
      seaSurfaceTemp: "Environmental data: Not available",
      oceanHeatContent: "Environmental data: Not available",
      temporalSatelliteFeatures: "Satellite Feed: Not Connected",
    },
    modelMetrics: {
      precision: 0,
      recall: 0,
      evaluationDate: "Pending Calibration",
      limitationNote: "Model confidence is uncalibrated. Operator review required.",
    },
  };
}
