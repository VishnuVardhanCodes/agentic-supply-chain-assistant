import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  DollarSign,
  Download,
  Package,
  Play,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api/client';
import KPICard from '../components/KPICard';
import AgentLogFeed from '../components/AgentLogFeed';
import { CategoryValueBarChart, DemandTrendChart, StockStatusPieChart } from '../components/Charts';

const STATUS_PILL = {
  CRITICAL: 'bg-rose-100 text-rose-700',
  LOW: 'bg-amber-100 text-amber-700',
  HEALTHY: 'bg-emerald-100 text-emerald-700',
  OVERSTOCK: 'bg-indigo-100 text-indigo-700',
};

export default function Dashboard({ onSelectSku, onNavigate }) {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [runningAgents, setRunningAgents] = useState(false);
  const [runBanner, setRunBanner] = useState('');

  const loadSummary = async () => {
    setLoading(true);
    try {
      const data = await api.getDashboardSummary();
      setSummary(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSummary();
  }, []);

  const handleRunPipeline = async () => {
    setRunningAgents(true);
    setRunBanner('');
    try {
      const res = await api.runAgents({ auto_approve_low_risk: false, trigger_source: 'executive_dashboard' });
      setRunBanner(res.summary);
      await loadSummary();
    } catch (err) {
      setRunBanner(err?.response?.data?.detail || 'Failed to execute multi-agent pipeline.');
    } finally {
      setRunningAgents(false);
    }
  };

  if (loading && !summary) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-500">
        Loading supply chain telemetry...
      </div>
    );
  }

  const kpis = summary?.kpis || {};

  return (
    <div className="space-y-6">
      {/* Header Actions */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Executive Supply Chain Control Tower
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Real-time inventory posture, probabilistic safety stock, and autonomous LangGraph procurement.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <a
            href={api.exportInventoryCsvUrl}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50"
          >
            <Download className="h-4 w-4" />
            Export Inventory CSV
          </a>
          <button
            onClick={loadSummary}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            onClick={handleRunPipeline}
            disabled={runningAgents}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
          >
            <Play className="h-4 w-4" />
            {runningAgents ? 'Running 4-Agent Pipeline...' : 'Run Multi-Agent Sync'}
          </button>
        </div>
      </div>

      {runBanner && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-xs text-indigo-900">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-indigo-600" />
            <span>{runBanner}</span>
          </div>
          <button
            onClick={() => onNavigate('hitl')}
            className="font-semibold text-indigo-700 underline hover:text-indigo-900"
          >
            Review HITL Queue →
          </button>
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KPICard
          title="On-Hand Inventory Value"
          value={`$${Number(kpis.total_inventory_value || 0).toLocaleString()}`}
          subtitle={`${kpis.total_skus || 0} active SKUs · Avg ${kpis.avg_days_of_supply || 0}d supply`}
          icon={DollarSign}
          tone="indigo"
          badge="Live Valuation"
        />
        <KPICard
          title="Stockout Risk Exposure"
          value={`${kpis.critical_skus || 0} Critical / ${kpis.low_skus || 0} Low`}
          subtitle={`${kpis.overstock_skus || 0} overstocked ($${Number(kpis.excess_working_capital || 0).toLocaleString()} excess)`}
          icon={AlertTriangle}
          tone={(kpis.critical_skus || 0) > 0 ? 'rose' : 'emerald'}
          badge="Action Required"
        />
        <KPICard
          title="Pending HITL PO Queue"
          value={`${kpis.pending_hitl_orders || 0} Orders`}
          subtitle={`$${Number(kpis.pending_po_value || 0).toLocaleString()} awaiting human sign-off`}
          icon={ClipboardList}
          tone="amber"
          badge={`${kpis.approved_po_count || 0} Approved`}
        />
        <KPICard
          title="Projected Service Level"
          value={`${kpis.estimated_service_level || 95.0}%`}
          subtitle="Weighted fill-rate across active distribution centers"
          icon={ShieldCheck}
          tone="emerald"
          badge="SLA Target 95%"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-900">14-Day Aggregate Portfolio Demand</h3>
          <p className="mb-3 text-xs text-slate-500">Daily units shipped vs. baseline portfolio run-rate</p>
          <DemandTrendChart data={summary?.demand_vs_stock_series || []} />
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">SKU Health Distribution</h3>
          <p className="mb-3 text-xs text-slate-500">Inventory posture across all SKUs</p>
          <StockStatusPieChart data={summary?.status_breakdown || []} />
        </div>
      </div>

      {/* Priority Watchlist + Category Value */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <div className="flex items-center gap-2">
              <Package className="h-4 w-4 text-indigo-600" />
              <h3 className="text-sm font-semibold text-slate-900">Priority SKU Watchlist</h3>
            </div>
            <span className="text-xs text-slate-500">Click any row for 30-day forecast & math</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">SKU</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5 text-right">Stock</th>
                  <th className="px-4 py-2.5 text-right">ROP / SS</th>
                  <th className="px-4 py-2.5 text-right">DoS</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(summary?.critical_skus || []).map((sku) => (
                  <tr
                    key={sku.sku_code}
                    onClick={() => onSelectSku(sku.sku_code)}
                    className="cursor-pointer transition hover:bg-indigo-50/50"
                  >
                    <td className="px-4 py-3">
                      <p className="font-mono font-semibold text-indigo-600">{sku.sku_code}</p>
                      <p className="text-slate-700">{sku.name}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{sku.category}</td>
                    <td className="px-4 py-3 text-right font-semibold text-slate-900">
                      {sku.current_stock}
                      {sku.in_transit_stock > 0 && (
                        <span className="block text-[10px] font-normal text-indigo-600">
                          +{sku.in_transit_stock} in transit
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600">
                      {sku.reorder_point} / {sku.safety_stock}
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-slate-800">
                      {sku.days_of_supply}d
                    </td>
                    <td className="px-4 py-3">
                      <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${STATUS_PILL[sku.stock_status] || ''}`}>
                        {sku.stock_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">Capital Allocation by Category</h3>
          <p className="mb-3 text-xs text-slate-500">Current on-hand cost valuation</p>
          <CategoryValueBarChart data={summary?.category_value_breakdown || []} />
        </div>
      </div>

      {/* Live Multi-Agent Logs */}
      <AgentLogFeed logs={summary?.recent_logs || []} />
    </div>
  );
}
