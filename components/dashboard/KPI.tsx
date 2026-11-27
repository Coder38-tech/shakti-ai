import { ReactNode } from 'react';

interface KPICardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: ReactNode;
  trend?: 'up' | 'down' | 'neutral';
}

export function KPICard({ title, value, subtitle, icon, trend }: KPICardProps) {
  return (
    <div className="bg-white p-5 rounded-lg border border-slate-200 shadow-sm flex flex-col h-full">
      <div className="flex justify-between items-start mb-2">
        <h3 className="text-sm font-medium text-slate-500">{title}</h3>
        {icon && <div className="text-blue-600">{icon}</div>}
      </div>
      <div className="mt-auto">
        <div className="text-2xl font-bold text-slate-900">{value}</div>
        {subtitle && (
          <div className={`text-xs mt-1 ${
            trend === 'up' ? 'text-red-500' : trend === 'down' ? 'text-emerald-500' : 'text-slate-400'
          }`}>
            {subtitle}
          </div>
        )}
      </div>
    </div>
  );
}
