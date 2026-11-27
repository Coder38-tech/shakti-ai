"use client";

import { ShieldAlert, ArrowLeft } from "lucide-react";
import Link from "next/link";

export default function AccessDeniedPage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] text-center px-4">
      <div className="w-20 h-20 bg-red-100 text-red-600 rounded-full flex items-center justify-center mb-6">
        <ShieldAlert className="w-10 h-10" />
      </div>
      <h1 className="text-3xl font-extrabold text-slate-900 mb-2">Access Denied</h1>
      <p className="text-slate-500 max-w-md mb-8">
        You do not have the required permissions to view this page or perform this action. 
        This area is restricted to administrators.
      </p>
      <Link 
        href="/dashboard" 
        className="inline-flex items-center justify-center px-6 py-3 border border-transparent text-base font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 transition-colors"
      >
        <ArrowLeft className="w-5 h-5 mr-2" />
        Return to Dashboard
      </Link>
    </div>
  );
}
