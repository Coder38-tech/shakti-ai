import { NextResponse } from 'next/server';

export async function GET() {
  return NextResponse.json([
    {
      id: 'AMPHAN-2020',
      name: 'Super Cyclonic Storm AMPHAN',
      year: 2020,
      basin: 'North Indian Ocean / Bay of Bengal',
      start_date: '2020-05-16',
      end_date: '2020-05-21',
      max_wind: 260,
      min_pressure: 907,
      category: 'Super Cyclonic Storm'
    },
    {
      id: 'FANI-2019',
      name: 'Extremely Severe Cyclonic Storm FANI',
      year: 2019,
      basin: 'Bay of Bengal',
      start_date: '2019-04-26',
      end_date: '2019-05-04',
      max_wind: 215,
      min_pressure: 932,
      category: 'Extremely Severe Cyclonic Storm'
    },
    {
      id: 'TAUKTAE-2021',
      name: 'Extremely Severe Cyclonic Storm TAUKTAE',
      year: 2021,
      basin: 'Arabian Sea',
      start_date: '2021-05-14',
      end_date: '2021-05-19',
      max_wind: 185,
      min_pressure: 950,
      category: 'Extremely Severe Cyclonic Storm'
    },
    {
      id: 'BIPARJOY-2023',
      name: 'Extremely Severe Cyclonic Storm BIPARJOY',
      year: 2023,
      basin: 'Arabian Sea',
      start_date: '2023-06-06',
      end_date: '2023-06-19',
      max_wind: 165,
      min_pressure: 958,
      category: 'Very Severe Cyclonic Storm'
    },
    {
      id: 'MOCHA-2023',
      name: 'Extremely Severe Cyclonic Storm MOCHA',
      year: 2023,
      basin: 'Bay of Bengal',
      start_date: '2023-05-09',
      end_date: '2023-05-15',
      max_wind: 215,
      min_pressure: 938,
      category: 'Extremely Severe Cyclonic Storm'
    },
    {
      id: 'MICHAUNG-2023',
      name: 'Severe Cyclonic Storm MICHAUNG',
      year: 2023,
      basin: 'Bay of Bengal',
      start_date: '2023-12-01',
      end_date: '2023-12-06',
      max_wind: 110,
      min_pressure: 988,
      category: 'Severe Cyclonic Storm'
    }
  ]);
}
