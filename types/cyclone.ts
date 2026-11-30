import { z } from 'zod';

export const CycloneCategorySchema = z.enum([
  'Depression',
  'Deep Depression',
  'Cyclonic Storm',
  'Severe Cyclonic Storm',
  'Very Severe Cyclonic Storm',
  'Extremely Severe Cyclonic Storm',
  'Super Cyclonic Storm'
]);

export type CycloneCategory = z.infer<typeof CycloneCategorySchema>;

export const CoordinatesSchema = z.object({
  lat: z.number(),
  lon: z.number(),
});

export type Coordinates = z.infer<typeof CoordinatesSchema>;

export const CycloneSchema = z.object({
  id: z.string(),
  name: z.string().optional(),
  currentCategory: CycloneCategorySchema.nullable().optional(),
  windSpeed: z.number().nullable(), // in km/h or knots
  pressure: z.number().nullable(), // in hPa
  coordinates: CoordinatesSchema.nullable(),
  movementDirection: z.number().nullable(), // degrees
  movementSpeed: z.number().nullable(), // km/h
  modelConfidence: z.number().nullable(), // percentage
  rapidIntensification: z.boolean().nullable(),
  timestamp: z.string(),
  dataQuality: z.enum(['High', 'Degraded', 'Missing']).default('High'),
  source: z.string().default('Unknown'),
  processingTimestamp: z.string().default(''),
  freshnessLabel: z.string().default(''),
  isDemo: z.boolean().default(false),
});

export type Cyclone = z.infer<typeof CycloneSchema>;

export const PredictionResultSchema = z.object({
  center: CoordinatesSchema,
  windSpeed: z.number(),
  pressure: z.number(),
  category: CycloneCategorySchema,
  confidence: z.number(),
  riProbability: z.number(),
  forecastHorizon: z.number(), // hours
  inferenceLatency: z.number(), // ms
});

export type PredictionResult = z.infer<typeof PredictionResultSchema>;

export interface CenterEvaluationDetails {
  label: string;
  modelName: string;
  meanDistanceErrorKm: number;
  medianDistanceErrorKm: number;
  p25DistanceErrorKm: number;
  p75DistanceErrorKm: number;
  minDistanceErrorKm: number;
  maxDistanceErrorKm: number;
  latitudeMaeDeg: number;
  longitudeMaeDeg: number;
  testSamples: number;
  excludedFirstObs: number;
  timeGapStratified?: Record<string, { sample_count: number; mean_haversine_error_km: number; median_haversine_error_km: number }>;
}

export interface IntensityEvaluationDetails {
  mae: number;
  rmse: number;
  r2: number;
  sampleCount: number;
  targetUnit: string;
}

export interface RIEvaluationDetails {
  precision: number;
  recall: number;
  f1: number;
  rocAuc: number;
  prAuc: number;
  confusionMatrix?: number[][];
  sampleCount: number;
}

export interface TrackEvaluationDetails {
  error3hKm: number;
  error6hKm: number;
  error12hKm: number;
  error24hKm: number;
  error48hKm: number;
  median3hKm: number;
  median6hKm: number;
  median12hKm: number;
  median24hKm: number;
  median48hKm: number;
  sampleCount: number;
  unit: string;
}

export interface ModelMetrics {
  centerDetectionAccuracy: number;
  centerDistanceError: number;
  intensityMAE: number;
  intensityRMSE: number;
  classificationAccuracy: number;
  trackError: number;
  forecastError24h: number;
  forecastError48h: number;
  riPrecision: number;
  riRecall: number;
  inferenceLatency: number;
  type: 'VALIDATED' | 'BASELINE' | 'DEMO';
  centerDetails?: CenterEvaluationDetails | null;
  intensityDetails?: IntensityEvaluationDetails | null;
  riDetails?: RIEvaluationDetails | null;
  trackDetails?: TrackEvaluationDetails | null;
  timestamp?: string;
}


export interface SystemStatus {
  frontend: 'operational' | 'degraded' | 'down';
  backend: 'operational' | 'degraded' | 'down';
  postgresql: 'operational' | 'degraded' | 'down';
  redis: 'operational' | 'degraded' | 'down';
  qdrant: 'operational' | 'degraded' | 'down';
  mlModels: 'operational' | 'degraded' | 'down';
  aiService: 'operational' | 'degraded' | 'down';
  dataIngestion: 'operational' | 'degraded' | 'down';
  lastUpdate: string;
}

export interface ForecastPoint {
  hour: number;
  forecastTimestamp?: string;
  coordinates: Coordinates;
  windSpeed: number | null;
  category: CycloneCategory | null;
  uncertaintyRadius: number | null; // null unless supported by validated cone model
}

export interface LandfallPrediction {
  coordinates: Coordinates;
  timeWindowStart: string; // ISO String
  timeWindowEnd: string; // ISO String
  affectedDistricts: string[];
}

export interface TrackForecast {
  cycloneId: string;
  points: ForecastPoint[];
  landfall: LandfallPrediction | null;
  confidence: {
    track: number | null;
    intensity: number | null;
    overall: number | null;
  };
  baseTimestamp?: string | null;
  provenance?: string;
  warnings?: string[];
  unavailableReason?: string | null;
  isDemo: boolean;
  issuedAt: string;
}

export type RIRiskLevel = 'Low' | 'Moderate' | 'High' | 'Critical' | 'Unavailable';

export interface RITrendSignals {
  windSpeedChange: string; // e.g., "+35kt / 24h"
  pressureTrend: string; // e.g., "-42 hPa / 24h"
  seaSurfaceTemp: string; // e.g., "30.5°C"
  oceanHeatContent: string; // e.g., "High (>100 kJ/cm²)"
  temporalSatelliteFeatures: string; // e.g., "Symmetric CDO forming"
}

export interface RIPrediction {
  cycloneId: string;
  isAvailable?: boolean;
  unavailableReason?: string | null;
  riskLevel: RIRiskLevel;
  probability: number | null; // 0-100 calibrated percentage, or null if unavailable
  rawProbability?: number | null; // 0-100 raw sigmoid percentage before Platt scaling
  calibratedProbability?: number | null;
  decisionThreshold?: number | null;
  isExpected?: boolean | null;
  calibrationStatus?: string;
  classification?: string; // Real classification from backend ML model
  leadTime: string; // e.g., "24h"
  thresholdDefinition: string; // e.g., "≥30 knots increase in 24 hours"
  signals: RITrendSignals;
  modelMetrics: {
    precision: number | null;
    recall: number | null;
    evaluationDate: string;
    limitationNote: string;
  };
}

export type AdvisoryStatus = 'Draft' | 'Pending Review' | 'Approved' | 'Issued' | 'Superseded' | 'Expired';

export interface AdvisoryAuditLog {
  action: 'Created' | 'Submitted for Review' | 'Approved' | 'Issued' | 'Superseded' | 'Expired';
  timestamp: string;
  user: string;
  role: string;
  notes?: string;
}

export interface AdvisoryTemplate {
  bulletinNumber: number;
  cycloneName: string;
  category: CycloneCategory;
  issueTime: string; // ISO
  validTime: string; // ISO
  affectedLocations: string[];
  expectedHazards: string[];
  preparednessActions: string[];
  sourceReferences: string[];
  confidence: 'High' | 'Moderate' | 'Low';
}

export interface LocalizedAdvisory {
  language: 'en' | 'hi' | 'bn';
  title: string;
  content: string; // HTML or Markdown representation for preview
}

export interface Advisory {
  id: string;
  cycloneId: string;
  version: number;
  status: AdvisoryStatus;
  template: AdvisoryTemplate;
  translations: Record<'en' | 'hi' | 'bn', LocalizedAdvisory>;
  auditTrail: AdvisoryAuditLog[];
}

// ==========================================
// REAL FASTAPI BACKEND ML & CYCLONE SCHEMAS
// ==========================================

export interface BackendModelStatus {
  name: string;
  version: string;
  status: string;
}

export interface BackendObservation {
  id?: number;
  cyclone_id?: string;
  latitude: number;
  longitude: number;
  wind_speed?: number | null;
  wind_knots?: number | null;
  pressure?: number | null;
  pressure_hpa?: number | null;
  observation_time?: string;
}

export interface BackendCyclone {
  id: string;
  name: string;
  basin?: string | null;
  current_category?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  wind_speed?: number | null;
  pressure?: number | null;
  movement_speed?: number | null;
  movement_direction?: number | null;
  is_active?: boolean;
  source?: string;
  created_at?: string;
  updated_at?: string;
  observations?: BackendObservation[];
  predictions?: Record<string, unknown>[];
}

export interface CenterPredictionResponse {
  cyclone_id?: string | null;
  model: BackendModelStatus | string;
  latitude?: number | null;
  longitude?: number | null;
  delta_latitude?: number | null;
  delta_longitude?: number | null;
  previous_latitude?: number | null;
  previous_longitude?: number | null;
  delta_time_hours?: number | null;
  source: string;
  status: string;
  data_available?: boolean;
  provenance?: string | null;
  confidence: number | null;
  confidence_status?: string;
  reason?: string | null;
  generated_at: string;
  latency_ms: number;
  warnings?: string[] | null;
}

export interface BackendIntensityResponse {
  cyclone_id: string;
  model: BackendModelStatus | string;
  status?: string;
  data_available?: boolean;
  maximum_sustained_wind_kmh: number | null;
  maximum_sustained_wind_knots?: number | null;
  wind_unit?: string;
  classification: string | null;
  central_pressure_hpa: number | null;
  confidence: number | null;
  confidence_status?: string;
  provenance?: string;
  reason?: string | null;
  persistence_status?: string | null;
  generated_at: string;
  latency_ms: number;
}

export interface BackendRIResponse {
  cyclone_id: string;
  model: BackendModelStatus | string;
  status?: string;
  data_available?: boolean;
  risk_probability: number | null;
  raw_probability?: number | null;
  calibrated_probability?: number | null;
  decision_threshold?: number | null;
  is_ri_expected?: boolean | null;
  classification: string | null;
  lead_time_hours?: number;
  confidence: number | null;
  confidence_status?: string;
  calibration_note?: string | null;
  provenance?: string;
  reason?: string | null;
  persistence_status?: string | null;
  generated_at: string;
  latency_ms: number;
}

export interface BackendTrackForecastPoint {
  lead_hours: number;
  forecast_timestamp?: string;
  latitude: number;
  longitude: number;
  confidence: number | null;
  confidence_status?: string;
}

export interface BackendTrackResponse {
  cyclone_id: string;
  model: BackendModelStatus | string;
  status?: string;
  data_available?: boolean;
  horizons_hours?: number[];
  base_timestamp?: string | null;
  forecast: BackendTrackForecastPoint[];
  provenance?: string;
  reason?: string | null;
  warnings?: string[] | null;
  persistence_status?: string | null;
  generated_at: string;
  latency_ms: number;
}

export interface SatelliteRasterMetadata {
  source: string;
  channel_order: string[];
  source_resolutions: Record<string, string>;
  target_resolution: string;
  resampling_method: string;
  pmw_status: string;
  spatial_bounds: {
    min_latitude: number;
    max_latitude: number;
    min_longitude: number;
    max_longitude: number;
  };
  anchor_latitude: number;
  anchor_longitude: number;
  crop_size_km: number;
  timestamp?: string | null;
  provenance: string;
  is_demo_fixture: boolean;
}

export interface SatelliteObservationResponse {
  channels: string[];
  anchor_latitude: number;
  anchor_longitude: number;
  timestamp?: string | null;
  crop_size_km: number;
  pmw_status: string;
  source: string;
  provenance: string;
  metadata: SatelliteRasterMetadata;
  warnings: string[];
}

export interface SatelliteUploadResponse {
  valid: boolean;
  filename: string;
  file_path: string;
  file_size_bytes: number;
  sha256: string;
  satellite: string;
  sensor: string;
  product: string;
  product_type: string;
  observation_timestamp_utc?: string | null;
  channels: {
    IR: string;
    WV: string;
    VIS: string;
    PMW: string;
  };
  datasets_found: string[];
  calibrations_found: string[];
  provenance: string;
  warnings: string[];
}

export interface UnifiedForecastRequest {
  cyclone_id: string;
  current_timestamp?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  wind_knots?: number | null;
  pressure_hpa?: number | null;
  satellite_source?: 'REAL_MOSDAC_FILE' | 'REAL_MOSDAC_INSAT3DS' | 'SYNTHETIC_TEST_FIXTURE' | 'UPLOADED_MOSDAC_INSAT3DS' | 'UPLOAD_PRODUCT' | string | null;
  satellite_file_path?: string | null;
  crop_size_km?: number | null;
  image?: number[][][] | null;
}

export interface UnifiedForecastMetadata {
  evaluation_timestamp: string;
  models_invoked: string[];
  total_latency_ms: number;
  observation_count: number;
  active_cyclone: boolean;
  satellite_source?: string | null;
  persistence_status?: string | null;
}

export interface UnifiedForecastResponse {
  cyclone_id: string;
  timestamp: string;
  center: CenterPredictionResponse;
  intensity?: BackendIntensityResponse | null;
  rapid_intensification?: BackendRIResponse | null;
  track_forecast?: BackendTrackResponse | null;
  satellite_observation?: SatelliteObservationResponse | null;
  metadata: UnifiedForecastMetadata;
  provenance: Record<string, string>;
  warnings: string[];
}

export interface BackendModelInfo {
  name: string;
  version: string;
  status: string;
  loaded: boolean;
  device: string;
  checkpoint?: string;
  metrics?: Record<string, unknown>;
}

export type IngestionOperationalStatus =
  | 'NOT_CONFIGURED'
  | 'OFFLINE_VERIFIED'
  | 'AUTOMATED_MOSDAC'
  | 'INGESTION_FAILED'
  | 'STARTING'
  | 'POLLING'
  | 'IDLE';

export interface IngestionTelemetry {
  enabled: boolean;
  running: boolean;
  status: string;
  operational_status: IngestionOperationalStatus;
  dataset_id: string;
  poll_interval_seconds: number;
  last_poll_time?: string | null;
  last_successful_acquisition?: string | null;
  last_processed_product?: string | null;
  last_observation_timestamp?: string | null;
  products_processed_count: number;
  last_error?: string | null;
  offline_sample_available: boolean;
  offline_sample_filename?: string | null;
  offline_sample_sha256?: string | null;
}

export interface BackendHealthResponse {
  status: string;
  version: string;
  timestamp?: string;
  components: {
    database?: { status: string; details?: Record<string, string> };
    cache?: { status: string; details?: Record<string, string> };
    center_detector?: { status: string; details?: Record<string, string> };
    intensity_estimator?: { status: string; details?: Record<string, string> };
    ri_predictor?: { status: string; details?: Record<string, string> };
    track_predictor?: { status: string; details?: Record<string, string> };
    ingestion_service?: { status: string; details?: Record<string, string> };
    [key: string]: unknown;
  };
}

