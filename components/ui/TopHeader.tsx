/* eslint-disable @typescript-eslint/no-explicit-any */
"use client";

import { Bell, UserCircle, CheckCircle2, AlertTriangle, History, Radio, LogOut, Settings, Info, X } from 'lucide-react';
import { useMode } from '@/app/context/ModeContext';
import { useAuth } from '@/app/context/AuthContext';
import { useEffect, useState, useRef } from 'react';
import { apiClient } from '@/lib/api/client';

export function TopHeader() {
  const { mode, setMode, replayStormId, setReplayStormId, replayTime, setReplayTime } = useMode();
  const { user, logout } = useAuth();
  const [historicalStorms, setHistoricalStorms] = useState<any[]>([]);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [showLimitations, setShowLimitations] = useState(false);
  
  const notifRef = useRef<HTMLDivElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (mode === 'REPLAY') {
      apiClient.getHistoricalStorms().then(setHistoricalStorms).catch(console.error);
    }
  }, [mode]);

  // Handle outside clicks for dropdowns
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (notifRef.current && !notifRef.current.contains(event.target as Node)) {
        setShowNotifications(false);
      }
      if (profileRef.current && !profileRef.current.contains(event.target as Node)) {
        setShowProfile(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const notifications = [
    { id: 1, title: "BOB-01-2026 Intensification", desc: "System upgraded to Very Severe Cyclonic Storm", time: "10 min ago", unread: true },
    { id: 2, title: "Data Source Synced", desc: "IMD Best Track data successfully synchronized", time: "1 hour ago", unread: false },
    { id: 3, title: "System Alert", desc: "High compute load detected on ML cluster", time: "2 hours ago", unread: false },
  ];

  return (
    <header className="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-6 shrink-0 relative z-50">
      <div className="flex items-center space-x-4">
        {/* Mode Toggle */}
        <div className="flex bg-slate-100 rounded-lg p-1">
          <button
            onClick={() => setMode('LIVE')}
            className={`flex items-center px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
              mode === 'LIVE' ? 'bg-white text-blue-600 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            <Radio className="w-4 h-4 mr-1.5" />
            LIVE
          </button>
          <button
            onClick={() => setMode('REPLAY')}
            className={`flex items-center px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
              mode === 'REPLAY' ? 'bg-white text-amber-600 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            <History className="w-4 h-4 mr-1.5" />
            REPLAY
          </button>
        </div>

        {mode === 'REPLAY' && (
          <div className="flex items-center space-x-2">
            <select
              className="text-sm border border-slate-300 rounded-md px-2 py-1.5 outline-none focus:border-blue-500"
              value={replayStormId || ""}
              onChange={(e) => {
                setReplayStormId(e.target.value);
                const storm = historicalStorms.find(s => s.storm_id === e.target.value);
                if (storm) {
                  // Add 24 hours to start_time to ensure we have enough observations (min 8) for ML models
                  const startTime = new Date(storm.start_time + "Z"); // ensure UTC parsing
                  startTime.setHours(startTime.getHours() + 24);
                  setReplayTime(startTime.toISOString());
                }
              }}
            >
              <option value="" disabled>Select historical storm...</option>
              {historicalStorms.map(storm => (
                <option key={storm.storm_id} value={storm.storm_id}>
                  {storm.name} ({storm.storm_id})
                </option>
              ))}
            </select>
            
            {replayStormId && (
              <input 
                type="datetime-local" 
                className="text-sm border border-slate-300 rounded-md px-2 py-1.5 outline-none focus:border-blue-500"
                value={replayTime ? replayTime.substring(0, 16) : ""}
                onChange={(e) => setReplayTime(e.target.value + ":00Z")}
              />
            )}
          </div>
        )}
      </div>
      <div className="flex items-center space-x-6">
        <div className="hidden md:flex items-center text-sm">
          <span className="text-slate-500 mr-2">System Status:</span>
          {mode === 'LIVE' ? (
            <span className="flex items-center text-emerald-600 font-medium">
              <CheckCircle2 className="w-4 h-4 mr-1" />
              Operational
            </span>
          ) : (
            <span className="flex items-center text-amber-600 font-medium">
              <AlertTriangle className="w-4 h-4 mr-1" />
              Replay Mode
            </span>
          )}
        </div>
        <div className="hidden md:flex items-center text-sm text-slate-500">
          Last update: <span className="text-slate-900 font-medium ml-1">Just now</span>
        </div>
        
        {/* Notification Center */}
        <div className="relative" ref={notifRef}>
          <button 
            onClick={() => setShowNotifications(!showNotifications)}
            className="text-slate-400 hover:text-slate-600 relative focus:outline-none"
          >
            <Bell className="w-5 h-5" />
            <span className="absolute -top-1 -right-1 w-2 h-2 bg-red-500 rounded-full"></span>
          </button>
          
          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 bg-white rounded-lg shadow-lg border border-slate-200 py-2">
              <div className="px-4 py-2 border-b border-slate-100 flex justify-between items-center">
                <h3 className="font-semibold text-slate-800">Notifications</h3>
                <span className="text-xs text-blue-600 cursor-pointer hover:underline">Mark all read</span>
              </div>
              <div className="max-h-96 overflow-y-auto">
                {notifications.map(notif => (
                  <div key={notif.id} className={`px-4 py-3 hover:bg-slate-50 border-b border-slate-50 last:border-0 ${notif.unread ? 'bg-blue-50/50' : ''}`}>
                    <div className="flex justify-between items-start">
                      <p className={`text-sm font-medium ${notif.unread ? 'text-slate-900' : 'text-slate-700'}`}>{notif.title}</p>
                      {notif.unread && <span className="w-2 h-2 bg-blue-600 rounded-full mt-1.5 flex-shrink-0"></span>}
                    </div>
                    <p className="text-xs text-slate-500 mt-1">{notif.desc}</p>
                    <p className="text-xs text-slate-400 mt-1">{notif.time}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* System Limitations */}
        <button
          onClick={() => setShowLimitations(true)}
          className="text-slate-400 hover:text-slate-600 focus:outline-none flex items-center text-sm ml-2 mr-2"
          title="System Limitations & Compliance"
        >
          <Info className="w-5 h-5" />
        </button>

        {/* User Profile */}
        <div className="relative" ref={profileRef}>
          <button 
            onClick={() => setShowProfile(!showProfile)}
            className="flex items-center focus:outline-none"
          >
            {user?.avatar ? (
              /* eslint-disable-next-line @next/next/no-img-element */
              <img src={user.avatar} alt="User avatar" className="w-8 h-8 rounded-full border border-slate-200" />
            ) : (
              <UserCircle className="w-6 h-6 text-slate-400 hover:text-slate-600" />
            )}
          </button>

          {showProfile && (
            <div className="absolute right-0 mt-2 w-56 bg-white rounded-lg shadow-lg border border-slate-200 py-1">
              <div className="px-4 py-3 border-b border-slate-100">
                <p className="text-sm font-semibold text-slate-900 truncate">{user?.name}</p>
                <p className="text-xs text-slate-500 truncate">{user?.email}</p>
                <span className="inline-block mt-1 px-2 py-0.5 bg-blue-100 text-blue-800 text-[10px] font-medium rounded-full uppercase tracking-wider">
                  {user?.role}
                </span>
              </div>
              <div className="py-1">
                <a href="/settings" className="flex items-center px-4 py-2 text-sm text-slate-700 hover:bg-slate-50">
                  <Settings className="w-4 h-4 mr-2 text-slate-400" />
                  Account Settings
                </a>
              </div>
              <div className="py-1 border-t border-slate-100">
                <button 
                  onClick={logout}
                  className="w-full flex items-center px-4 py-2 text-sm text-red-600 hover:bg-red-50 text-left"
                >
                  <LogOut className="w-4 h-4 mr-2" />
                  Sign out
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* System Limitations Modal */}
      {showLimitations && (
        <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-[100] flex items-center justify-center p-4">
          <div className="bg-white rounded-xl shadow-2xl max-w-2xl w-full overflow-hidden flex flex-col max-h-[90vh]">
            <div className="bg-slate-50 border-b border-slate-200 p-4 flex items-center justify-between">
              <div className="flex items-center text-slate-800">
                <Info className="w-5 h-5 mr-2" />
                <h2 className="font-bold">System Limitations & Compliance (SIH Prototype)</h2>
              </div>
              <button onClick={() => setShowLimitations(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-6 overflow-y-auto space-y-4 text-sm text-slate-600">
              <div className="p-3 bg-blue-50 border border-blue-100 rounded text-blue-800 font-medium">
                This is a prototype system developed for the Smart India Hackathon (SIH). It is NOT an operational disaster management tool.
              </div>
              
              <h3 className="font-bold text-slate-800 mt-4">1. Data Sources & Provenance</h3>
              <p>While the system consumes real historical INSAT-3D and Scatterometer data for replay modes, live data feeds are heavily rate-limited or stubbed via curated fixtures to ensure demo stability. &quot;Live&quot; mode uses static snapshots.</p>
              
              <h3 className="font-bold text-slate-800 mt-4">2. AI/ML Models</h3>
              <p>The intensity estimation and rapid intensification models are simplified proxy networks. Track forecasting uses a deterministic path generator based on historical tracks rather than a full dynamic numerical weather prediction (NWP) ensemble.</p>
              
              <h3 className="font-bold text-slate-800 mt-4">3. Simulated Services</h3>
              <p>Alert delivery mechanisms (SMS, WhatsApp, API broadcasts) are entirely simulated. The system does not possess actual integration with the NDMA AP-CAP network.</p>
              
              <h3 className="font-bold text-slate-800 mt-4">4. Uncertainty & Confidence</h3>
              <p>Always review the &quot;Model Uncertainty&quot; panels and data quality flags. Model outputs lacking sufficient observational data (e.g., missing scatterometer passes) will degrade gracefully and reduce reported confidence.</p>
            </div>
            <div className="p-4 bg-slate-50 border-t border-slate-200 flex justify-end">
              <button onClick={() => setShowLimitations(false)} className="px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-200 rounded-md transition-colors">
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
