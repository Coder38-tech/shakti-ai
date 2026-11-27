import { NextRequest, NextResponse } from 'next/server';
import { liveCyclones } from '../route';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const cyclone = liveCyclones.find(c => c.id.toLowerCase() === id.toLowerCase() || c.name.toLowerCase() === id.toLowerCase());
  
  if (!cyclone) {
    return NextResponse.json({ error: 'Cyclone not found' }, { status: 404 });
  }

  return NextResponse.json(cyclone);
}
