export interface SatelliteSource {
  id: string;
  name: string;
  type: 'TIR' | 'Scatterometer' | 'Microwave';
  status: 'Active' | 'Delayed' | 'Unavailable';
  acquisitionTime: string;
  latencyMs: number;
  coverage: string;
}

export interface FusionMetrics {
  centerDetectionRadiusKm: number;
  intensityMAE: number;
  confidenceScore: number; // 0-100
  windRadiiConfidence: number; // 0-100
  primaryContributors: string[];
}

export interface FusionDemoScenario {
  id: string;
  title: string;
  description: string;
  sources: SatelliteSource[];
  tirOnlyMetrics: FusionMetrics;
  scatterometerOnlyMetrics: FusionMetrics;
  fusedMetrics: FusionMetrics;
  isDemo: boolean;
}

const now = new Date();

export const FUSION_SCENARIOS: Record<string, FusionDemoScenario> = {
  optimal: {
    id: 'optimal',
    title: 'Optimal Fusion (INSAT-3D + Scatterometer)',
    description: 'Both high-resolution Thermal Infrared and surface wind scatterometer data are available, providing the highest confidence in center fixing and intensity estimation.',
    sources: [
      {
        id: 'INSAT3D-TIR1',
        name: 'INSAT-3D (TIR1)',
        type: 'TIR',
        status: 'Active',
        acquisitionTime: new Date(now.getTime() - 15 * 60000).toISOString(),
        latencyMs: 120,
        coverage: 'Full Disk',
      },
      {
        id: 'SCAT-OCEANSAT3',
        name: 'OceanSat-3 Scatterometer',
        type: 'Scatterometer',
        status: 'Active',
        acquisitionTime: new Date(now.getTime() - 45 * 60000).toISOString(),
        latencyMs: 340,
        coverage: 'Orbital Swath over System',
      }
    ],
    tirOnlyMetrics: {
      centerDetectionRadiusKm: 18.5,
      intensityMAE: 12.4,
      confidenceScore: 82,
      windRadiiConfidence: 65,
      primaryContributors: ['Cloud Top Temperature', 'Eye Pattern'],
    },
    scatterometerOnlyMetrics: {
      centerDetectionRadiusKm: 25.0,
      intensityMAE: 15.2,
      confidenceScore: 78,
      windRadiiConfidence: 92,
      primaryContributors: ['Surface Wind Vectors', 'Outer Core Winds'],
    },
    fusedMetrics: {
      centerDetectionRadiusKm: 8.2,
      intensityMAE: 6.8,
      confidenceScore: 96,
      windRadiiConfidence: 94,
      primaryContributors: ['TIR Eye Detection', 'Scatterometer Wind Field'],
    },
    isDemo: true,
  },
  scatterometer_unavailable: {
    id: 'scatterometer_unavailable',
    title: 'Degraded Fusion (Scatterometer Unavailable)',
    description: 'Scatterometer data is delayed or out of swath. The system gracefully degrades to rely primarily on INSAT-3D TIR and historical priors. Wind radii confidence drops significantly.',
    sources: [
      {
        id: 'INSAT3D-TIR1',
        name: 'INSAT-3D (TIR1)',
        type: 'TIR',
        status: 'Active',
        acquisitionTime: new Date(now.getTime() - 15 * 60000).toISOString(),
        latencyMs: 125,
        coverage: 'Full Disk',
      },
      {
        id: 'SCAT-OCEANSAT3',
        name: 'OceanSat-3 Scatterometer',
        type: 'Scatterometer',
        status: 'Unavailable',
        acquisitionTime: 'N/A',
        latencyMs: 0,
        coverage: 'Out of Swath',
      }
    ],
    tirOnlyMetrics: {
      centerDetectionRadiusKm: 18.5,
      intensityMAE: 12.4,
      confidenceScore: 82,
      windRadiiConfidence: 65,
      primaryContributors: ['Cloud Top Temperature', 'Eye Pattern'],
    },
    scatterometerOnlyMetrics: {
      centerDetectionRadiusKm: 0,
      intensityMAE: 0,
      confidenceScore: 0,
      windRadiiConfidence: 0,
      primaryContributors: [],
    },
    fusedMetrics: {
      centerDetectionRadiusKm: 18.5,
      intensityMAE: 13.0,
      confidenceScore: 80,
      windRadiiConfidence: 65,
      primaryContributors: ['TIR Eye Detection (Fallback)'],
    },
    isDemo: true,
  }
};
