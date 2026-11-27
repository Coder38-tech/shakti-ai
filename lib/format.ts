import * as React from 'react';

export function formatWindSpeed(
  value: number | string | null | undefined,
  fallback: string | React.ReactNode = 'Unavailable',
  unit: string = 'km/h'
): string | React.ReactNode {
  if (value === null || value === undefined) return fallback;

  const num = typeof value === 'number' ? value : parseFloat(value as string);

  if (isNaN(num)) {
    return typeof value === 'string' && value.trim() !== '' ? value : fallback;
  }

  const rounded = Math.round(num);
  return unit ? `${rounded} ${unit}` : `${rounded}`;
}
