import { CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';

interface StatusBadgeProps {
  status: 'operational' | 'degraded' | 'down';
  label: string;
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  const config = {
    operational: {
      bg: 'bg-emerald-50',
      border: 'border-emerald-200',
      text: 'text-emerald-700',
      icon: <CheckCircle2 className="w-5 h-5 text-emerald-500 mr-3" />,
      label: 'Operational'
    },
    degraded: {
      bg: 'bg-amber-50',
      border: 'border-amber-200',
      text: 'text-amber-700',
      icon: <AlertTriangle className="w-5 h-5 text-amber-500 mr-3" />,
      label: 'Degraded'
    },
    down: {
      bg: 'bg-red-50',
      border: 'border-red-200',
      text: 'text-red-700',
      icon: <XCircle className="w-5 h-5 text-red-500 mr-3" />,
      label: 'Down'
    }
  };

  const current = config[status];

  return (
    <div className={`flex items-center justify-between p-4 rounded-lg border shadow-sm bg-white ${current.border}`}>
      <span className="font-medium text-slate-800">{label}</span>
      <div className={`flex items-center px-3 py-1 rounded-full text-xs font-medium ${current.bg} ${current.text} border ${current.border}`}>
        {current.icon}
        {current.label}
      </div>
    </div>
  );
}
