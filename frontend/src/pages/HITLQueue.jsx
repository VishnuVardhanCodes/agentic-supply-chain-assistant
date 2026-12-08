import React, { useEffect, useState } from 'react';
import { ClipboardCheck, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import HITLOrderCard from '../components/HITLOrderCard';

const TABS = [
  { id: 'PENDING_APPROVAL', label: 'Pending Approval' },
  { id: 'APPROVED_GROUP', label: 'Approved / Auto-Approved' },
  { id: 'REJECTED', label: 'Rejected' },
];

export default function HITLQueue({ onToast, onRefreshGlobal }) {
  const [activeTab, setActiveTab] = useState('PENDING_APPROVAL');
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);

  const fetchOrders = async (tab = activeTab) => {
    setLoading(true);
    try {
      const data = await api.getOrders(tab);
      setOrders(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders(activeTab);
  }, [activeTab]);

  const handleDecide = async (poId, payload) => {
    setBusyId(poId);
    try {
      const res = await api.decideOrder(poId, payload);
      onToast?.(`PO ${res.po_id} marked ${res.status}.`);
      await fetchOrders(activeTab);
      await onRefreshGlobal?.();
    } catch (err) {
      onToast?.(err?.response?.data?.detail || 'Failed to submit PO decision.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">HITL Purchase Order Queue</h1>
          <p className="mt-1 text-xs text-slate-500">
            Orders &gt; $1,000 or rerouted due to supplier disruption require human sign-off before dispatch.
          </p>
        </div>
        <button
          onClick={() => fetchOrders(activeTab)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh Queue
        </button>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`rounded-lg px-4 py-2 text-xs font-semibold transition ${
              activeTab === t.id
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <p className="py-10 text-center text-xs text-slate-500">Loading purchase orders...</p>
      ) : orders.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <ClipboardCheck className="mx-auto h-8 w-8 text-slate-400" />
          <p className="mt-2 text-sm font-semibold text-slate-700">No Purchase Orders in this tab</p>
          <p className="mt-1 text-xs text-slate-500">
            Click &ldquo;Run Multi-Agent Cycle&rdquo; in the top bar to evaluate inventory and generate POs.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <HITLOrderCard
              key={order.po_id}
              order={order}
              onDecide={handleDecide}
              busy={busyId === order.po_id}
            />
          ))}
        </div>
      )}
    </div>
  );
}
