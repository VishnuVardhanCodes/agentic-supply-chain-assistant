import React from 'react';
import { Bot } from 'lucide-react';

function badgeStyle(agentName = '') {
  if (agentName.includes('IMA')) return 'bg-sky-50 text-sky-700 border-sky-200';
  if (agentName.includes('DFA')) return 'bg-violet-50 text-violet-700 border-violet-200';
  if (agentName.includes('ROA')) return 'bg-indigo-50 text-indigo-700 border-indigo-200';
  if (agentName.includes('SPA')) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (agentName.includes('HITL')) return 'bg-amber-50 text-amber-700 border-amber-200';
  return 'bg-slate-100 text-slate-700 border-slate-200';
}

export default function AgentLogFeed({ logs = [] }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-indigo-600" />
          <h3 className="text-sm font-semibold text-slate-900">Live Multi-Agent Chain-of-Thought Feed</h3>
        </div>
        <span className="tabular-nums rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
          {logs.length} logs
        </span>
      </div>

      <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
        {logs.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-400">
            No agent execution logs yet. Click &ldquo;Run Multi-Agent Cycle&rdquo; to begin.
          </div>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="px-5 py-3 transition hover:bg-slate-50/70">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${badgeStyle(log.agent_name)}`}>
                  {log.agent_name}
                </span>
                {log.sku_id && (
                  <span className="tabular-nums rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                    {log.sku_id}
                  </span>
                )}
                <span className="tabular-nums ml-auto text-[11px] text-slate-400">
                  {log.timestamp ? new Date(log.timestamp).toLocaleTimeString() : ''}
                </span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{log.message}</p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
