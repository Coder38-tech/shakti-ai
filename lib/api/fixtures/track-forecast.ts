import { TrackForecast } from "@/types/cyclone";

export const MOCK_FORECASTS: Record<string, TrackForecast> = {
  "AMPHAN-2020": {
    cycloneId: "AMPHAN-2020",
    isDemo: true,
    issuedAt: "2020-05-18T12:00:00Z",
    confidence: {
      overall: 85,
      track: 88,
      intensity: 82,
    },
    landfall: {
      coordinates: { lat: 21.6, lon: 88.3 },
      timeWindowStart: "2020-05-20T10:00:00Z",
      timeWindowEnd: "2020-05-20T14:00:00Z",
      affectedDistricts: ["South 24 Parganas", "North 24 Parganas", "East Midnapore", "Kolkata"],
    },
    points: [
      {
        hour: 12,
        coordinates: { lat: 18.2, lon: 87.1 },
        windSpeed: 230,
        category: "Extremely Severe Cyclonic Storm",
        uncertaintyRadius: 35000,
      },
      {
        hour: 24,
        coordinates: { lat: 19.8, lon: 87.5 },
        windSpeed: 200,
        category: "Extremely Severe Cyclonic Storm",
        uncertaintyRadius: 55000,
      },
      {
        hour: 36,
        coordinates: { lat: 21.0, lon: 88.0 },
        windSpeed: 165,
        category: "Very Severe Cyclonic Storm",
        uncertaintyRadius: 85000,
      },
      {
        hour: 48,
        coordinates: { lat: 22.8, lon: 88.5 },
        windSpeed: 100,
        category: "Severe Cyclonic Storm",
        uncertaintyRadius: 120000,
      },
    ],
  },
  "FANI-2019": {
    cycloneId: "FANI-2019",
    isDemo: true,
    issuedAt: "2019-04-30T06:00:00Z",
    confidence: {
      overall: 90,
      track: 92,
      intensity: 88,
    },
    landfall: {
      coordinates: { lat: 19.8, lon: 85.8 },
      timeWindowStart: "2019-05-03T04:00:00Z",
      timeWindowEnd: "2019-05-03T08:00:00Z",
      affectedDistricts: ["Puri", "Khurda", "Jagatsinghpur", "Cuttack"],
    },
    points: [
      {
        hour: 12,
        coordinates: { lat: 15.5, lon: 84.2 },
        windSpeed: 205,
        category: "Extremely Severe Cyclonic Storm",
        uncertaintyRadius: 30000,
      },
      {
        hour: 24,
        coordinates: { lat: 17.2, lon: 84.8 },
        windSpeed: 195,
        category: "Extremely Severe Cyclonic Storm",
        uncertaintyRadius: 50000,
      },
      {
        hour: 36,
        coordinates: { lat: 18.5, lon: 85.3 },
        windSpeed: 185,
        category: "Extremely Severe Cyclonic Storm",
        uncertaintyRadius: 75000,
      },
      {
        hour: 48,
        coordinates: { lat: 20.2, lon: 86.2 },
        windSpeed: 130,
        category: "Very Severe Cyclonic Storm",
        uncertaintyRadius: 110000,
      },
    ],
  },
};

// Generic fallback generator for mock cyclones that don't have a specific fixture
export function generateGenericForecast(cycloneId: string, currentLat: number, currentLon: number, currentWind: number): TrackForecast {
  return {
    cycloneId,
    isDemo: true,
    issuedAt: new Date().toISOString(),
    confidence: {
      overall: 75,
      track: 78,
      intensity: 70,
    },
    landfall: null, // Unknown landfall
    points: [
      {
        hour: 12,
        coordinates: { lat: currentLat + 1.2, lon: currentLon + 0.5 },
        windSpeed: Math.max(30, currentWind - 10),
        category: "Severe Cyclonic Storm",
        uncertaintyRadius: 40000,
      },
      {
        hour: 24,
        coordinates: { lat: currentLat + 2.5, lon: currentLon + 1.2 },
        windSpeed: Math.max(30, currentWind - 25),
        category: "Cyclonic Storm",
        uncertaintyRadius: 65000,
      },
      {
        hour: 36,
        coordinates: { lat: currentLat + 3.8, lon: currentLon + 1.8 },
        windSpeed: Math.max(30, currentWind - 40),
        category: "Cyclonic Storm",
        uncertaintyRadius: 95000,
      },
      {
        hour: 48,
        coordinates: { lat: currentLat + 5.0, lon: currentLon + 2.5 },
        windSpeed: Math.max(30, currentWind - 60),
        category: "Deep Depression",
        uncertaintyRadius: 130000,
      },
    ],
  };
}
