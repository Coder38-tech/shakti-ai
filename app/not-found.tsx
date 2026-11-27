import Link from 'next/link';

export default function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-slate-900 text-white text-center p-4">
      <h2 className="text-4xl font-bold mb-4">404</h2>
      <p className="text-lg text-slate-300 mb-8">Page Not Found</p>
      <Link href="/dashboard" className="px-6 py-3 bg-blue-600 hover:bg-blue-700 rounded-lg font-medium transition-colors">
        Return to Dashboard
      </Link>
    </div>
  );
}
