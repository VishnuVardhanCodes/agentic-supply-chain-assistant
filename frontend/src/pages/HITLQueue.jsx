import React, { useEffect, useState } from 'react';
import { ClipboardCheck, Download, Play, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import HITLOrderCard from '../components/HITLOrderCard';

const TABS = [
  { id: 'PENDING_APPROVAL', label: 'Pending Review' },
  { id: 'APPROVED', label: 'Approved' },
  { id: 'REJECTED', label: 'Rejected' },
  { id: 'ALL', label: 'All Orders' },
];

export default function HITLQueue() {
  const [statusFilter, setStatusFilter] = useState('PENDING_APPROVAL');
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [feedback, setFeedback] = useState('');

  const loadOrders = async (status = statusFilter) => {
    setLoading(true);
    try {
      const data = await api.getOrders(status);
      setOrders(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOrders(statusFilter);
  }, [statusFilter]);

  const handleDecide = async (orderId, payload) => {
    setBusyId(orderId);
    setFeedback('');
    try {
      const updated = await api.decideOrder(orderId, payload);
      setFeedback(
        `PO ${updated.po_number} marked ${updated.status} (${updated.approved_qty} units, $${Number(updated.total_cost).toLocaleString()}).`
      );
      await loadOrders(statusFilter);
    } catch (err) {
      setFeedback(err?.response?.data?.detail || 'Error updating purchase order.');
    } finally {
      setBusyId(null);
    }
  };

  const handleStageFresh = async () => {
    setLoading(true);
    setFeedback('');
    try {
      const res = await api.runAgents({ trigger_source: 'hitl_queue_refresh' });
      setFeedback(res.summary);
      await loadOrders(statusFilter);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Human-in-the-Loop (HITL) Approval Queue
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Review AI-staged replenishment Purchase Orders, inspect confidence & risk flags, or override quantities.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <a
            href={api.exportOrdersCsvUrl}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" />
            Export POs CSV
          </a>
          <button
            onClick={handleStageFresh}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Play className="h-4 w-4" />
            Re-evaluate Stock & Stage POs
          </button>
        </div>
      </div>

      {feedback && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-900">
          {feedback}
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
        <div className="flex flex-wrap gap-2">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
                statusFilter === tab.id
                  ? 'bg-slate-900 text-white'
                  : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <button
          onClick={() => loadOrders(statusFilter)}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Reload
        </button>
      </div>

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading purchase orders...</div>
      ) : orders.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <ClipboardCheck className="mx-auto h-8 w-8 text-slate-400" />
          <p className="mt-2 text-sm font-semibold text-slate-700">No purchase orders in this view</p>
          <p className="mt-1 text-xs text-slate-500">
            Switch filter tabs or click &ldquo;Re-evaluate Stock & Stage POs&rdquo; to check for new replenishments.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {orders.map((order) => (
            <HITLOrderCard
              key={order.id}
              order={order}
              onDecide={handleDecide}
              busy={busyId === order.id}
            />
          ))}
        </div>
      )}
    </div>
  );
}
