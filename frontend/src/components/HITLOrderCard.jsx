import React, { useState } from 'react';
import { CheckCircle2, Sparkles, Truck, XCircle } from 'lucide-react';

const STATUS_BADGE = {
  PENDING_APPROVAL: 'bg-amber-50 text-amber-700 border-amber-200',
  AUTO_APPROVED: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  APPROVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
};

export default function HITLOrderCard({ order, onDecide, busy }) {
  const [feedback, setFeedback] = useState('');
  const isPending = order.status === 'PENDING_APPROVAL';

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-slate-300">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="tabular-nums text-sm font-bold text-slate-900">{order.po_id}</span>
            <span
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                STATUS_BADGE[order.status] || 'bg-slate-100 text-slate-700'
              }`}
            >
              {order.status.replace('_', ' ')}
            </span>
          </div>
          <h4 className="mt-1.5 text-base font-semibold text-slate-900">
            {order.sku_id} — {order.sku_name}
          </h4>
          <p className="mt-0.5 text-xs text-slate-500">
            Selected Vendor: <strong className="text-slate-700">{order.supplier_name}</strong> · Runner-up:{' '}
            <span className="text-slate-600">{order.runner_up_supplier}</span>
          </p>
        </div>

        <div className="text-right">
          <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">Total Cost</p>
          <p className="tabular-nums text-xl font-bold text-slate-900">
            ${Number(order.total_cost).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </p>
          <p className="tabular-nums text-xs text-slate-500">
            {order.quantity} units @ ${Number(order.unit_cost).toFixed(2)}/u
          </p>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-4 rounded-lg bg-slate-50 px-3.5 py-2 text-xs text-slate-600">
        <span className="flex items-center gap-1.5">
          <Truck className="h-3.5 w-3.5 text-indigo-600" />
          Expected Delivery: <strong className="tabular-nums text-slate-900">{order.expected_delivery}</strong>
        </span>
        <span className="tabular-nums ml-auto text-[11px] text-slate-400">
          {order.created_at ? new Date(order.created_at).toLocaleString() : ''}
        </span>
      </div>

      <div className="mt-3 rounded-lg border border-indigo-100 bg-indigo-50/60 p-3">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-indigo-800">
          <Sparkles className="h-3.5 w-3.5" />
          Chain-of-Thought Rationale
        </div>
        <p className="mt-1 text-xs leading-relaxed text-slate-700">{order.cot_rationale}</p>
      </div>

      {isPending ? (
        <div className="mt-4 flex flex-wrap items-center gap-2.5 border-t border-slate-100 pt-3.5">
          <input
            type="text"
            placeholder="Manager approval / rejection note (optional)..."
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            className="min-w-[220px] flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
          />
          <button
            disabled={busy}
            onClick={() => onDecide(order.po_id, { decision: 'APPROVE', manager_feedback: feedback || null })}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-50"
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            Approve
          </button>
          <button
            disabled={busy}
            onClick={() => onDecide(order.po_id, { decision: 'REJECT', manager_feedback: feedback || null })}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-1.5 text-xs font-semibold text-rose-700 transition hover:bg-rose-100 disabled:opacity-50"
          >
            <XCircle className="h-3.5 w-3.5" />
            Reject
          </button>
        </div>
      ) : (
        order.manager_feedback && (
          <p className="mt-3 border-t border-slate-100 pt-2.5 text-xs text-slate-500">
            Manager Note: <span className="text-slate-700">{order.manager_feedback}</span>
          </p>
        )
      )}
    </div>
  );
}
