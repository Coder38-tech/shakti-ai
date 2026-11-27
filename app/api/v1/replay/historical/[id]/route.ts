import { NextRequest, NextResponse } from 'next/server';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const searchParams = request.nextUrl.searchParams;
  const upToTime = searchParams.get('up_to_time') || new Date().toISOString();

  // Synthetic track observations up to the requested time
  const pastObservations = [
    { LAT: 12.2, LON: 86.5, WIND: 65, PRESSURE: 994, ISO_TIME: '2020-05-16T00:00:00Z' },
    { LAT: 13.0, LON: 86.4, WIND: 90, PRESSURE: 980, ISO_TIME: '2020-05-16T12:00:00Z' },
    { LAT: 14.1, LON: 86.3, WIND: 140, PRESSURE: 955, ISO_TIME: '2020-05-17T06:00:00Z' },
    { LAT: 15.6, LON: 86.7, WIND: 215, PRESSURE: 928, ISO_TIME: '2020-05-17T18:00:00Z' },
    { LAT: 16.8, LON: 87.3, WIND: 240, PRESSURE: 920, ISO_TIME: '2020-05-18T12:00:00Z' }
  ];

  return NextResponse.json({
    storm_id: id,
    replay_time: upToTime,
    past_observations: pastObservations,
    predictions: {
      track_confidence: 0.94,
      predicted_points: [
        { lat: 18.5, lon: 88.0, wind: 220, time_offset_h: 12 },
        { lat: 20.2, lon: 88.5, wind: 195, time_offset_h: 24 },
        { lat: 21.8, lon: 88.8, wind: 165, time_offset_h: 36 },
        { lat: 23.4, lon: 89.2, wind: 110, time_offset_h: 48 }
      ],
      rapid_intensification: {
        probability: 0.88,
        risk_level: 'Critical'
      }
    }
  });
}
