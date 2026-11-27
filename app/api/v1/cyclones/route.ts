import { NextResponse } from 'next/server';

export const liveCyclones = [
  {
    id: 'AMPHAN-2020',
    name: 'AMPHAN',
    current_category: 'Extremely Severe Cyclonic Storm',
    wind_speed: 240,
    pressure: 920,
    latitude: 16.8,
    longitude: 87.3,
    movement_direction: 330,
    movement_speed: 18,
    model_confidence: 92,
    rapid_intensification: true,
    created_at: new Date().toISOString()
  },
  {
    id: 'MOCHA-2023',
    name: 'MOCHA',
    current_category: 'Extremely Severe Cyclonic Storm',
    wind_speed: 215,
    pressure: 942,
    latitude: 18.9,
    longitude: 89.7,
    movement_direction: 320,
    movement_speed: 16,
    model_confidence: 90,
    rapid_intensification: true,
    created_at: new Date().toISOString()
  },
  {
    id: 'BIPARJOY-2023',
    name: 'BIPARJOY',
    current_category: 'Very Severe Cyclonic Storm',
    wind_speed: 185,
    pressure: 958,
    latitude: 19.1,
    longitude: 66.8,
    movement_direction: 10,
    movement_speed: 11,
    model_confidence: 85,
    rapid_intensification: false,
    created_at: new Date().toISOString()
  },
  {
    id: 'TAUKTAE-2021',
    name: 'TAUKTAE',
    current_category: 'Extremely Severe Cyclonic Storm',
    wind_speed: 185,
    pressure: 950,
    latitude: 17.5,
    longitude: 70.2,
    movement_direction: 350,
    movement_speed: 14,
    model_confidence: 85,
    rapid_intensification: false,
    created_at: new Date().toISOString()
  }
];

export async function GET() {
  return NextResponse.json(liveCyclones);
}
