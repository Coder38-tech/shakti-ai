"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Area,
  ComposedChart,
} from "recharts";
import { Cyclone } from "@/types/cyclone";
import { formatWindSpeed } from "@/lib/format";

interface CycloneTrendChartProps {
  cyclone: Cyclone;
}

// Generate simulated historical observation data points for the active cyclone
function generateTrendData(cyclone: Cyclone) {
  if (cyclone.windSpeed === null || cyclone.pressure === null) return [];

  const baseWind = cyclone.windSpeed;
  const basePressure = cyclone.pressure;
  const now = new Date();

  // 8 observation points, every 6 hours going back
  const data = [];
  for (let i = 7; i >= 0; i--) {
    const time = new Date(now.getTime() - i * 6 * 3600000);
    const progress = (7 - i) / 7; // 0 → 1 as we approach "now"

    // Simulate intensification: wind ramps up, pressure drops
    const windNoise = Math.round((Math.random() - 0.5) * 12);
    const pressureNoise = Math.round((Math.random() - 0.5) * 6);

    data.push({
      time: time.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      fullTime: time.toLocaleString(),
      windSpeed: Math.max(
        30,
        Math.round(baseWind * (0.55 + 0.45 * progress) + windNoise)
      ),
      pressure: Math.min(
        1013,
        Math.round(basePressure + (1013 - basePressure) * (1 - progress) * 0.6 + pressureNoise)
      ),
      modelConfidence: cyclone.modelConfidence !== null ? Math.min(
        100,
        Math.round(cyclone.modelConfidence * (0.7 + 0.3 * progress) + (Math.random() - 0.5) * 5)
      ) : null,
    });
  }
  return data;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="bg-white border border-slate-200 rounded-lg shadow-lg p-3 text-xs">
      <p className="font-semibold text-slate-700 mb-1.5">{payload[0]?.payload?.fullTime}</p>
      {payload.map((entry: { name: string; value: number; color: string }, idx: number) => (
        <div key={idx} className="flex items-center justify-between gap-4">
          <span className="flex items-center">
            <span
              className="w-2.5 h-2.5 rounded-full mr-1.5 inline-block"
              style={{ backgroundColor: entry.color }}
            />
            {entry.name}
          </span>
          <span className="font-semibold text-slate-900">
            {entry.name === "Wind Speed" ? formatWindSpeed(entry.value, '--', '') : entry.value}
            {entry.name === "Wind Speed" ? " km/h" : entry.name === "Pressure" ? " hPa" : "%"}
          </span>
        </div>
      ))}
    </div>
  );
}

export function CycloneTrendChart({ cyclone }: CycloneTrendChartProps) {
  if (cyclone.windSpeed === null || cyclone.pressure === null) {
    return (
      <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-5 flex flex-col items-center justify-center h-[340px]">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">Intensity Trend</h3>
        <p className="text-slate-500 text-sm">Historical trend data is unavailable for this cyclone.</p>
      </div>
    );
  }

  const data = generateTrendData(cyclone);

  return (
    <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-5">
      <h3 className="text-sm font-semibold text-slate-800 mb-4">
        Intensity Trend — {cyclone.name || cyclone.id}
      </h3>
      <div className="h-[280px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 5, right: 10, left: -10, bottom: 5 }}>
            <defs>
              <linearGradient id="windGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.15} />
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis
              dataKey="time"
              tick={{ fontSize: 11, fill: "#64748b" }}
              tickLine={false}
              axisLine={{ stroke: "#e2e8f0" }}
            />
            <YAxis
              yAxisId="wind"
              orientation="left"
              tick={{ fontSize: 11, fill: "#3b82f6" }}
              tickFormatter={(value) => formatWindSpeed(value, '--', '') as string}
              tickLine={false}
              axisLine={false}
              label={{
                value: "Wind (km/h)",
                angle: -90,
                position: "insideLeft",
                offset: 20,
                style: { fontSize: 10, fill: "#3b82f6" },
              }}
            />
            <YAxis
              yAxisId="pressure"
              orientation="right"
              domain={["dataMin - 10", "dataMax + 10"]}
              tick={{ fontSize: 11, fill: "#ef4444" }}
              tickLine={false}
              axisLine={false}
              label={{
                value: "Pressure (hPa)",
                angle: 90,
                position: "insideRight",
                offset: 20,
                style: { fontSize: 10, fill: "#ef4444" },
              }}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend
              iconType="circle"
              iconSize={8}
              wrapperStyle={{ fontSize: 11, paddingTop: 8 }}
            />
            <Area
              yAxisId="wind"
              type="monotone"
              dataKey="windSpeed"
              stroke="transparent"
              fill="url(#windGradient)"
              name="Wind Speed"
            />
            <Line
              yAxisId="wind"
              type="monotone"
              dataKey="windSpeed"
              stroke="#3b82f6"
              strokeWidth={2.5}
              dot={{ fill: "#3b82f6", r: 3 }}
              activeDot={{ r: 5, strokeWidth: 2, stroke: "#fff" }}
              name="Wind Speed"
            />
            <Line
              yAxisId="pressure"
              type="monotone"
              dataKey="pressure"
              stroke="#ef4444"
              strokeWidth={2.5}
              strokeDasharray="5 3"
              dot={{ fill: "#ef4444", r: 3 }}
              activeDot={{ r: 5, strokeWidth: 2, stroke: "#fff" }}
              name="Pressure"
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
