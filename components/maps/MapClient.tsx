"use client";

import { useEffect, Fragment } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polyline, Circle, useMap } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import { Cyclone } from '@/types/cyclone';
import { formatWindSpeed } from '@/lib/format';

// Fix for default marker icons in Leaflet with Next.js
// eslint-disable-next-line @typescript-eslint/no-explicit-any
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

// Custom Icon for Cyclone Center
const cycloneIcon = new L.Icon({
  iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-red.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41]
});

interface MapClientProps {
  cyclones?: Cyclone[];
  center?: [number, number];
  zoom?: number;
  historicalTrack?: [number, number][];
  predictedTrack?: [number, number][];
  predictedTracks?: [number, number][][];
  forecastCones?: { lat: number; lon: number; radius: number; hour?: number }[];
  selectedTimePoint?: number | null;
  onCycloneSelect?: (id: string) => void;
}

function MapUpdater({ center, zoom }: { center: [number, number], zoom: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, zoom);
  }, [center, zoom, map]);
  return null;
}

export default function MapClient({ 
  cyclones = [], 
  center = [15.0, 85.0], // Bay of Bengal default
  zoom = 5,
  historicalTrack = [],
  predictedTrack = [],
  predictedTracks = undefined,
  forecastCones = [],
  selectedTimePoint = null,
  onCycloneSelect
}: MapClientProps) {
  return (
    <MapContainer 
      center={center} 
      zoom={zoom} 
      className="w-full h-full rounded-lg shadow-sm border border-slate-200 z-0"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <MapUpdater center={center} zoom={zoom} />
      
      {/* Render Historical Track */}
      {historicalTrack.length > 0 && (
        <Polyline positions={historicalTrack} color="#64748b" weight={3} dashArray="5, 10" />
      )}

      {/* Render Predicted Tracks */}
      {predictedTracks ? predictedTracks.map((track, trackIdx) => (
        <Polyline key={`track-${trackIdx}`} positions={track} color="#4f46e5" weight={3} dashArray="5, 5" />
      )) : predictedTrack.length > 0 && (
        <Polyline positions={predictedTrack} color="#4f46e5" weight={3} dashArray="5, 5" />
      )}

      {/* Explicit Uncertainty Cones */}
      {forecastCones.length > 0 ? (
        forecastCones.map((cone, idx) => {
          const isSelected = selectedTimePoint === cone.hour;
          return (
            <Fragment key={`explicit-cone-${idx}`}>
              <Circle 
                center={[cone.lat, cone.lon]}
                radius={cone.radius}
                pathOptions={{ 
                  color: isSelected ? '#2563eb' : '#4f46e5', 
                  fillColor: isSelected ? '#3b82f6' : '#4f46e5', 
                  fillOpacity: isSelected ? 0.3 : 0.1, 
                  weight: isSelected ? 2 : 1, 
                  dashArray: "2, 4" 
                }}
              />
              {cone.hour !== undefined && cone.hour > 0 && (
                <Marker 
                  position={[cone.lat, cone.lon]}
                  icon={L.divIcon({
                    className: 'bg-white border-2 border-indigo-200 text-indigo-700 text-[10px] font-bold px-1.5 py-0.5 rounded shadow-sm whitespace-nowrap',
                    html: `+${cone.hour}h`,
                    iconAnchor: [-10, 10], // Offset to not overlap the line
                  })}
                />
              )}
            </Fragment>
          );
        })
      ) : (
        /* Fallback Uncertainty Cone (Mock approximation using Circles on predicted track) */
        predictedTracks ? predictedTracks.map((track, trackIdx) => (
          track.map((pos, idx) => (
            <Circle 
              key={`cone-${trackIdx}-${idx}`}
              center={pos}
              radius={50000 + (idx * 20000)} // Cone gets wider
              pathOptions={{ color: '#4f46e5', fillColor: '#4f46e5', fillOpacity: 0.1, weight: 0 }}
            />
          ))
        )) : predictedTrack.map((pos, idx) => (
          <Circle 
            key={idx}
            center={pos}
            radius={50000 + (idx * 20000)} // Cone gets wider
            pathOptions={{ color: '#4f46e5', fillColor: '#4f46e5', fillOpacity: 0.1, weight: 0 }}
          />
        ))
      )}

      {/* Render Active Cyclones */}
      {cyclones.map((cyclone) => (
        cyclone.coordinates ? (
          <Marker 
            key={cyclone.id} 
            position={[cyclone.coordinates.lat, cyclone.coordinates.lon]}
            icon={cycloneIcon}
            eventHandlers={{
              click: () => onCycloneSelect?.(cyclone.id)
            }}
          >
            <Popup>
              <div className="font-sans">
                <h3 className="font-bold text-slate-800">{cyclone.name || 'Unnamed Cyclone'}</h3>
                <p className="text-sm text-slate-600 m-0">{cyclone.currentCategory || 'Unknown Category'}</p>
                <div className="mt-2 text-xs">
                  <div>Wind: <strong>{formatWindSpeed(cyclone.windSpeed)}</strong></div>
                  <div>Pressure: <strong>{cyclone.pressure !== null ? `${cyclone.pressure} hPa` : 'Unavailable'}</strong></div>
                </div>
              </div>
            </Popup>
          </Marker>
        ) : null
      ))}
    </MapContainer>
  );
}
