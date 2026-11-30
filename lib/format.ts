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

export function formatMetricPercent(
  value: number | null | undefined,
  digits: number = 1
): string {
  if (value === null || value === undefined || !Number.isFinite(value) || value < 0) {
    return 'N/A';
  }
  // Fractional metrics in [0, 1] are scaled to percentages; existing percentages (> 1) are preserved.
  const pct = value <= 1 ? value * 100 : value;
  return `${pct.toFixed(digits)}%`;
}
