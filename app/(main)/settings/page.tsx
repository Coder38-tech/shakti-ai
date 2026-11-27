"use client";

import { useState } from "react";
import { Settings as SettingsIcon, Bell, Palette, Database, Globe, Shield, Save, Check } from "lucide-react";

interface SettingsSection {
  id: string;
  label: string;
  icon: React.ReactNode;
}

const SECTIONS: SettingsSection[] = [
  { id: "general", label: "General", icon: <SettingsIcon className="w-4 h-4" /> },
  { id: "notifications", label: "Notifications", icon: <Bell className="w-4 h-4" /> },
  { id: "display", label: "Display", icon: <Palette className="w-4 h-4" /> },
  { id: "data", label: "Data & API", icon: <Database className="w-4 h-4" /> },
  { id: "localization", label: "Localization", icon: <Globe className="w-4 h-4" /> },
  { id: "security", label: "Security", icon: <Shield className="w-4 h-4" /> },
];

export default function SettingsPage() {
  const [activeSection, setActiveSection] = useState("general");
  const [saved, setSaved] = useState(false);

  // Settings state
  const [settings, setSettings] = useState({
    refreshInterval: "30",
    autoRefresh: true,
    alertsEnabled: true,
    alertThreshold: "Severe Cyclonic Storm",
    emailNotifications: false,
    smsAlerts: false,
    units: "metric",
    windUnit: "kmh",
    pressureUnit: "hpa",
    language: "en",
    timezone: "IST",
    mapStyle: "satellite",
    theme: "light",
    apiEndpoint: "http://localhost:8000/api/v1",
    dataRetention: "90",
  });

  const handleSave = () => {
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  const updateSetting = (key: string, value: string | boolean) => {
    setSettings(prev => ({ ...prev, [key]: value }));
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Settings</h1>
          <p className="text-sm text-slate-500 mt-1">Configure Shakti Ai system preferences</p>
        </div>
        <button
          onClick={handleSave}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-sm font-medium transition-colors flex items-center"
        >
          {saved ? (
            <>
              <Check className="w-4 h-4 mr-2" /> Saved
            </>
          ) : (
            <>
              <Save className="w-4 h-4 mr-2" /> Save Changes
            </>
          )}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Sidebar */}
        <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-2 h-fit">
          {SECTIONS.map((section) => (
            <button
              key={section.id}
              onClick={() => setActiveSection(section.id)}
              className={`w-full text-left px-3 py-2 rounded-md text-sm flex items-center transition-colors ${activeSection === section.id
                  ? "bg-blue-50 text-blue-700 font-medium"
                  : "text-black hover:bg-slate-50"
                }`}
            >
              <span className="mr-2">{section.icon}</span>
              {section.label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="lg:col-span-3 bg-white rounded-lg border border-slate-200 shadow-sm p-6">
          {activeSection === "general" && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-slate-900">General Settings</h2>

              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-black mb-1">
                    Data Refresh Interval (seconds)
                  </label>
                  <select
                    value={settings.refreshInterval}
                    onChange={(e) => updateSetting("refreshInterval", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black focus:ring-blue-500 focus:border-blue-500"
                  >
                    <option value="10">10 seconds</option>
                    <option value="30">30 seconds</option>
                    <option value="60">1 minute</option>
                    <option value="300">5 minutes</option>
                  </select>
                </div>

                <div className="flex items-center justify-between max-w-xs">
                  <label className="text-sm font-medium text-black">Auto-refresh Dashboard</label>
                  <button
                    onClick={() => updateSetting("autoRefresh", !settings.autoRefresh)}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${settings.autoRefresh ? "bg-blue-600" : "bg-slate-300"
                      }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${settings.autoRefresh ? "translate-x-6" : "translate-x-1"
                        }`}
                    />
                  </button>
                </div>

                <div>
                  <label className="block text-sm font-medium text-black mb-1">
                    Data Retention Period
                  </label>
                  <select
                    value={settings.dataRetention}
                    onChange={(e) => updateSetting("dataRetention", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black focus:ring-blue-500 focus:border-blue-500"
                  >
                    <option value="30">30 days</option>
                    <option value="90">90 days</option>
                    <option value="180">180 days</option>
                    <option value="365">1 year</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {activeSection === "notifications" && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-slate-900">Notification Settings</h2>

              <div className="space-y-4">
                <div className="flex items-center justify-between max-w-md">
                  <div>
                    <span className="text-sm font-medium text-black">Cyclone Alerts</span>
                    <p className="text-xs text-slate-500">Get notified when new cyclones are detected</p>
                  </div>
                  <button
                    onClick={() => updateSetting("alertsEnabled", !settings.alertsEnabled)}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${settings.alertsEnabled ? "bg-blue-600" : "bg-slate-300"
                      }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${settings.alertsEnabled ? "translate-x-6" : "translate-x-1"
                        }`}
                    />
                  </button>
                </div>

                <div>
                  <label className="block text-sm font-medium text-black mb-1">
                    Alert Threshold
                  </label>
                  <select
                    value={settings.alertThreshold}
                    onChange={(e) => updateSetting("alertThreshold", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black focus:ring-blue-500 focus:border-blue-500"
                  >
                    <option value="Depression">Depression</option>
                    <option value="Cyclonic Storm">Cyclonic Storm</option>
                    <option value="Severe Cyclonic Storm">Severe Cyclonic Storm</option>
                    <option value="Very Severe Cyclonic Storm">Very Severe Cyclonic Storm</option>
                  </select>
                </div>

                <div className="flex items-center justify-between max-w-md">
                  <div>
                    <span className="text-sm font-medium text-black">Email Notifications</span>
                    <p className="text-xs text-slate-500">Receive email alerts for severe events</p>
                  </div>
                  <button
                    onClick={() => updateSetting("emailNotifications", !settings.emailNotifications)}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${settings.emailNotifications ? "bg-blue-600" : "bg-slate-300"
                      }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${settings.emailNotifications ? "translate-x-6" : "translate-x-1"
                        }`}
                    />
                  </button>
                </div>

                <div className="flex items-center justify-between max-w-md">
                  <div>
                    <span className="text-sm font-medium text-black">SMS Alerts</span>
                    <p className="text-xs text-slate-500">Critical alerts via SMS (disaster management)</p>
                  </div>
                  <button
                    onClick={() => updateSetting("smsAlerts", !settings.smsAlerts)}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${settings.smsAlerts ? "bg-blue-600" : "bg-slate-300"
                      }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${settings.smsAlerts ? "translate-x-6" : "translate-x-1"
                        }`}
                    />
                  </button>
                </div>
              </div>
            </div>
          )}

          {activeSection === "display" && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-slate-900">Display Settings</h2>

              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-black mb-1">Wind Speed Unit</label>
                  <select
                    value={settings.windUnit}
                    onChange={(e) => updateSetting("windUnit", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black"
                  >
                    <option value="kmh">km/h</option>
                    <option value="knots">Knots</option>
                    <option value="mph">mph</option>
                    <option value="ms">m/s</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-black mb-1">Pressure Unit</label>
                  <select
                    value={settings.pressureUnit}
                    onChange={(e) => updateSetting("pressureUnit", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black"
                  >
                    <option value="hpa">hPa</option>
                    <option value="mb">mbar</option>
                    <option value="inhg">inHg</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-black mb-1">Map Style</label>
                  <select
                    value={settings.mapStyle}
                    onChange={(e) => updateSetting("mapStyle", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black"
                  >
                    <option value="satellite">Satellite</option>
                    <option value="terrain">Terrain</option>
                    <option value="dark">Dark</option>
                    <option value="light">Light</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-black mb-1">Theme</label>
                  <select
                    value={settings.theme}
                    onChange={(e) => updateSetting("theme", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black"
                  >
                    <option value="light">Light</option>
                    <option value="dark">Dark</option>
                    <option value="auto">Auto (System)</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {activeSection === "data" && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-slate-900">Data & API Configuration</h2>

              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-black mb-1">Backend API Endpoint</label>
                  <input
                    type="text"
                    value={settings.apiEndpoint}
                    onChange={(e) => updateSetting("apiEndpoint", e.target.value)}
                    className="w-full max-w-md border border-slate-300 rounded-md px-3 py-2 text-sm text-black focus:ring-blue-500 focus:border-blue-500"
                  />
                  <p className="text-xs text-slate-500 mt-1">The base URL of the Shakti Ai FastAPI backend</p>
                </div>

                <div className="bg-slate-50 rounded-lg p-4 max-w-md">
                  <h4 className="text-sm font-medium text-slate-800 mb-2">Connected Services</h4>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-slate-500">PostgreSQL (Supabase)</span>
                      <span className="text-emerald-600 font-medium">Connected</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Redis (Upstash)</span>
                      <span className="text-emerald-600 font-medium">Connected</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Qdrant Vector DB</span>
                      <span className="text-emerald-600 font-medium">Connected</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">OpenAI API</span>
                      <span className="text-amber-600 font-medium">Quota Exhausted</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeSection === "localization" && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-slate-900">Localization</h2>

              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-black mb-1">Language</label>
                  <select
                    value={settings.language}
                    onChange={(e) => updateSetting("language", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black"
                  >
                    <option value="en">English</option>
                    <option value="hi">Hindi (हिंदी)</option>
                    <option value="or">Odia (ଓଡ଼ିଆ)</option>
                    <option value="bn">Bengali (বাংলা)</option>
                    <option value="te">Telugu (తెలుగు)</option>
                    <option value="ta">Tamil (தமிழ்)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-black mb-1">Timezone</label>
                  <select
                    value={settings.timezone}
                    onChange={(e) => updateSetting("timezone", e.target.value)}
                    className="w-full max-w-xs border border-slate-300 rounded-md px-3 py-2 text-sm text-black"
                  >
                    <option value="IST">IST (UTC+5:30)</option>
                    <option value="UTC">UTC</option>
                    <option value="SGT">SGT (UTC+8)</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {activeSection === "security" && (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold text-slate-900">Security</h2>

              <div className="space-y-4">
                <div className="bg-slate-50 rounded-lg p-4 max-w-md">
                  <h4 className="text-sm font-medium text-slate-800 mb-2">Session Information</h4>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Session Status</span>
                      <span className="text-emerald-600 font-medium">Active</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Role</span>
                      <span className="font-medium text-slate-900">Administrator</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Last Login</span>
                      <span className="font-medium text-black">{new Date().toLocaleString()}</span>
                    </div>
                  </div>
                </div>

                <div className="bg-amber-50 border border-amber-200 text-amber-800 p-4 rounded-lg text-sm max-w-md">
                  <strong>Note:</strong> Full authentication and RBAC will be available after
                  integration with the IMD SSO system. Currently running in development mode.
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
