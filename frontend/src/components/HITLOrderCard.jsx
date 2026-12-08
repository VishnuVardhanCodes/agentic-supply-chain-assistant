import React, { useState } from 'react';
import { CheckCircle2, Edit3, ShieldAlert, Sparkles, Truck, XCircle } from 'lucide-react';

const URGENCY_BADGES = {
  CRITICAL: 'bg-rose-100 text-rose-700 border-rose-200',
  HIGH: 'bg-amber-100 text-amber-700 border-amber-200',
  MEDIUM: 'bg-sky-100 text-sky-700 border-sky-200',
};

const STATUS_BADGES = {
  PENDING_APPROVAL: 'bg-amber-50 text-amber-700 border-amber-200',
  APPROVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
};

export default function HITLOrderCard({ order, onDecide, busy }) {
  const [editing, setEditing] = useState(false);
  const [customQty, setCustomQty] = useState(order.recommended_qty);
  const [note, setNote] = useState('');

  const isPending = order.status === 'PENDING_APPROVAL';
  const confidencePct = Math.round((order.confidence_score || 0.85) * 100);

  const handleAction = (decision) => {
    onDecide(order.id, {
      decision,
      approved_qty: decision === 'MODIFY' ? Number(customQty) : undefined,
      reviewer_note: note.trim() || undefined,
      reviewed_by: 'Supply Chain Manager',
    });
    setEditing(false);
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-slate-300">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-bold text-slate-900">{order.po_number}</span>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${URGENCY_BADGES[order.urgency] || URGENCY_BADGES.MEDIUM}`}>
              {order.urgency} URGENCY
            </span>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${STATUS_BADGES[order.status] || ''}`}>
              {order.status.replace('_', ' ')}
            </span>
          </div>
          <h4 className="mt-1.5 text-base font-semibold text-slate-900">
            {order.sku_code} — {order.sku_name}
          </h4>
          <p className="text-xs text-slate-500">
            Supplier: <span className="font-medium text-slate-700">{order.supplier_name}</span> · Category: {order.category}
          </p>
        </div>

        <div className="text-right">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">Order Total</p>
          <p className="text-xl font-bold text-slate-900">
            ${Number(order.total_cost).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </p>
          <p className="text-xs text-slate-500">
            {order.approved_qty ?? order.recommended_qty} units @ ${Number(order.unit_cost).toFixed(2)}
          </p>
        </div>
      </div>

      {/* Stock Context Bar */}
      <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3 text-xs sm:grid-cols-4">
        <div>
          <span className="text-slate-500">Current Stock</span>
          <p className="mt-0.5 font-semibold text-slate-900">{order.current_stock} units</p>
        </div>
        <div>
          <span className="text-slate-500">Reorder Point</span>
          <p className="mt-0.5 font-semibold text-slate-900">{order.reorder_point} units</p>
        </div>
        <div>
          <span className="text-slate-500">Lead Time</span>
          <p className="mt-0.5 flex items-center gap-1 font-semibold text-slate-900">
            <Truck className="h-3.5 w-3.5 text-slate-400" />
            {order.expected_delivery_days} days
          </p>
        </div>
        <div>
          <span className="text-slate-500">AI Confidence</span>
          <p className="mt-0.5 font-semibold text-indigo-600">{confidencePct}%</p>
        </div>
      </div>

      {/* AI Rationale */}
      <div className="mt-3 rounded-lg border border-indigo-100 bg-indigo-50/50 p-3">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-indigo-800">
          <Sparkles className="h-3.5 w-3.5" />
          Procurement Strategist Rationale
        </div>
        <p className="mt-1 text-xs leading-relaxed text-slate-700">{order.ai_rationale}</p>
      </div>

      {/* Risk Flags */}
      {order.risk_flags && order.risk_flags.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {order.risk_flags.map((flag) => (
            <span
              key={flag}
              className="inline-flex items-center gap-1 rounded-md bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700 ring-1 ring-rose-200/70"
            >
              <ShieldAlert className="h-3 w-3" />
              {flag.replaceAll('_', ' ')}
            </span>
          ))}
        </div>
      )}

      {/* Action Area */}
      {isPending ? (
        <div className="mt-4 border-t border-slate-100 pt-4">
          {editing && (
            <div className="mb-3 grid grid-cols-1 gap-3 rounded-lg bg-slate-50 p-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-700">Adjusted Order Qty</label>
                <input
                  type="number"
                  min={1}
                  value={customQty}
                  onChange={(e) => setCustomQty(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Manager Note (Optional)</label>
                <input
                  type="text"
                  placeholder="Reason for qty override..."
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            {!editing && (
              <input
                type="text"
                placeholder="Optional audit note before decision..."
                value={note}
                onChange={(e) => setNote(e.target.value)}
                className="min-w-[200px] flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
              />
            )}
            <div className="flex flex-wrap items-center gap-2">
              {editing ? (
                <>
                  <button
                    disabled={busy || Number(customQty) < 1}
                    onClick={() => handleAction('MODIFY')}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Confirm Modified Qty ({customQty})
                  </button>
                  <button
                    onClick={() => setEditing(false)}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <>
                  <button
                    disabled={busy}
                    onClick={() => handleAction('APPROVE')}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Approve PO
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => setEditing(true)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    Modify Qty
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => handleAction('REJECT')}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    Reject
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500">
          <span>
            Reviewed by <strong className="text-slate-700">{order.reviewed_by || 'Manager'}</strong>
            {order.reviewer_note ? ` — "${order.reviewer_note}"` : ''}
          </span>
          <span>{order.reviewed_at ? new Date(order.reviewed_at).toLocaleString() : ''}</span>
        </div>
      )}
    </div>
  );
}
