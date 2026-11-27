"use client";

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { 
  LayoutDashboard, 
  Wind, 
  Navigation, 
  Satellite, 
  AlertTriangle, 
  History, 
  BarChart3, 
  Database, 
  Server,
  ShieldCheck
} from 'lucide-react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

const mainRoutes = [
  { href: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/cyclones', label: 'Cyclone Intelligence', icon: Wind },
  { href: '/track-forecast', label: 'Track Forecast', icon: Navigation },
  { href: '/satellite-analysis', label: 'Satellite Analysis', icon: Satellite },
  { href: '/alerts', label: 'Alerts & Risk', icon: AlertTriangle },
  { href: '/historical', label: 'Historical Analysis', icon: History },
  { href: '/model-performance', label: 'Model Validation', icon: BarChart3 },
  { href: '/data-sources', label: 'Data Sources', icon: Database },
];

const secondaryRoutes = [
  { href: '/system-status', label: 'System Status', icon: Server },
];

export function Sidebar({ className }: { className?: string }) {
  const pathname = usePathname();

  return (
    <div className={twMerge("flex flex-col h-full bg-white border-r border-slate-200 w-64 shrink-0 justify-between", className)}>
      <div>
        {/* Brand Header */}
        <div className="flex items-center h-16 px-5 border-b border-slate-200">
          <div className="p-1.5 bg-blue-600 rounded-lg text-white mr-2.5 shadow-xs">
            <Wind className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center space-x-1.5">
              <span className="text-base font-black text-slate-900 tracking-tight">SHAKTI AI</span>
              <span className="text-[9px] font-bold px-1.5 py-0.2 bg-blue-100 text-blue-800 rounded">SIH 2026</span>
            </div>
            <p className="text-[10px] text-slate-400 font-medium -mt-0.5">Tropical Cyclone Intelligence</p>
          </div>
        </div>

        {/* Main Product Flow Navigation */}
        <div className="py-3 px-3">
          <div className="px-2 pb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
            Operational Intelligence
          </div>
          <nav className="space-y-0.5">
            {mainRoutes.map((route) => {
              const isActive = pathname === route.href || (route.href !== '/' && pathname.startsWith(route.href));
              return (
                <Link
                  key={route.href}
                  href={route.href}
                  className={clsx(
                    "flex items-center px-3 py-2 text-xs font-semibold rounded-md transition-colors",
                    isActive 
                      ? "bg-blue-50 text-blue-700 shadow-2xs font-bold" 
                      : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                  )}
                >
                  <route.icon className={clsx("w-4 h-4 mr-2.5 shrink-0", isActive ? "text-blue-600" : "text-slate-400")} />
                  <span className="truncate">{route.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>
      </div>

      {/* Secondary System Navigation */}
      <div className="p-3 border-t border-slate-100 bg-slate-50/50">
        <div className="px-2 pb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
          System & Platform
        </div>
        <nav className="space-y-0.5">
          {secondaryRoutes.map((route) => {
            const isActive = pathname === route.href || (route.href !== '/' && pathname.startsWith(route.href));
            return (
              <Link
                key={route.href}
                href={route.href}
                className={clsx(
                  "flex items-center px-3 py-1.5 text-xs font-semibold rounded-md transition-colors",
                  isActive 
                    ? "bg-blue-50 text-blue-700 font-bold" 
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                )}
              >
                <route.icon className={clsx("w-4 h-4 mr-2.5 shrink-0", isActive ? "text-blue-600" : "text-slate-400")} />
                <span className="truncate">{route.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-3 px-2 pt-2 border-t border-slate-200/60 flex items-center justify-between text-[10px] text-slate-400">
          <span className="flex items-center">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mr-1.5 animate-pulse"></span>
            SHAKTI Core v2.1
          </span>
          <span className="font-mono">SIH 2026</span>
        </div>
      </div>
    </div>
  );
}
