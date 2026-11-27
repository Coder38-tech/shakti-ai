"use client";

import dynamic from 'next/dynamic';

const MapClient = dynamic(() => import('./MapClient'), { 
  ssr: false,
  loading: () => (
    <div className="w-full h-full bg-slate-100 animate-pulse flex items-center justify-center rounded-lg">
      <span className="text-slate-400 font-medium">Loading Map...</span>
    </div>
  )
});

export function MapView(props: React.ComponentProps<typeof MapClient>) {
  return <MapClient {...props} />;
}
