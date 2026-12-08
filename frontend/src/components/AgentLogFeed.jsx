import React from 'react';
import { Bot, AlertTriangle, CheckCircle2, Info } from 'lucide-react';

const SEVERITY_STYLE = {
  ERROR: {
    badge: 'bg-rose-100 text-rose-700 border-rose-200',
    icon: AlertTriangle,
    iconColor: 'text-rose-600',
  },
  WARN: {
    badge: 'bg-amber-100 text-amber-700 border-amber-200',
    icon: AlertTriangle,
    iconColor: 'text-amber-600',
  },
  INFO: {
    badge: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    icon: Info,
    iconColor: 'text-indigo-600',
  },
  SUCCESS: {
    badge: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
  },
};

export default function AgentLogFeed({ logs = [], maxHeight = 'max-h-96' }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-indigo-600" />
          <h3 className="text-sm font-semibold text-slate-900">Multi-Agent Audit Stream</h3>
        </div>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
          {logs.length} events
        </span>
      </div>

      <div className={`divide-y divide-slate-100 overflow-y-auto ${maxHeight}`}>
        {logs.length === 0 ? (
          <div className="p-6 text-center text-sm text-slate-400">
            No agent logs recorded yet. Run the Multi-Agent Pipeline to generate traces.
          </div>
        ) : (
          logs.map((log) => {
            const style = SEVERITY_STYLE[log.severity] || SEVERITY_STYLE.INFO;
            const SevIcon = style.icon;
            return (
              <div key={log.id} className="flex items-start gap-3 px-5 py-3 transition hover:bg-slate-50/80">
                <SevIcon className={`mt-0.5 h-4 w-4 shrink-0 ${style.iconColor}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-slate-800">{log.agent_name}</span>
                    <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${style.badge}`}>
                      {log.severity}
                    </span>
                    {log.sku_code && (
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-medium text-slate-700">
                        {log.sku_code}
                      </span>
                    )}
                    <span className="ml-auto text-[11px] text-slate-400">
                      {log.created_at ? new Date(log.created_at).toLocaleTimeString() : ''}
                    </span>
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">{log.message}</p>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
