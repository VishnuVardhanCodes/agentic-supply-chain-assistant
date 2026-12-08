import React from 'react';
import { AlertTriangle, ClipboardList, DollarSign, Warehouse } from 'lucide-react';
import KPICard from '../components/KPICard';
import AgentLogFeed from '../components/AgentLogFeed';
import { CostBreakdownChart, StockVsROPChart } from '../components/Charts';

export default function Dashboard({ statusData, onSelectSku }) {
  const kpis = statusData?.kpis || {};
  const skus = statusData?.skus || [];
  const categoryCosts = statusData?.category_costs || [];
  const logs = statusData?.logs || [];

  const prioritySkus = [...skus].sort((a, b) => {
    const rank = (s) => (s.status === 'CRITICAL' ? 0 : s.status === 'LOW_STOCK' ? 1 : 2);
    return rank(a) - rank(b) || a.on_hand_stock - b.on_hand_stock;
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Command Center</h1>
        <p className="mt-1 text-xs text-slate-500">
          Real-time MARLIM inventory posture, deterministic ROP thresholds, and multi-agent CoT telemetry.
        </p>
      </div>

      {/* 4 KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KPICard
          title="Total Inventory Value"
          value={`$${Number(kpis.total_inventory_value || 0).toLocaleString()}`}
          subtitle={`${kpis.total_skus || 0} active SKUs across 5 categories`}
          icon={DollarSign}
          tone="indigo"
          badge={`${kpis.healthy_count || 0} Healthy`}
        />
        <KPICard
          title="Stockout Risk Alerts"
          value={`${kpis.critical_count || 0} Critical / ${kpis.low_stock_count || 0} Low`}
          subtitle={`Shortage exposure: $${Number(kpis.total_shortage_exposure || 0).toLocaleString()}`}
          icon={AlertTriangle}
          tone={(kpis.critical_count || 0) > 0 ? 'rose' : 'emerald'}
          badge="IP <= ROP"
        />
        <KPICard
          title="Pending HITL POs"
          value={`${kpis.pending_hitl_pos || 0} Orders`}
          subtitle={`$${Number(kpis.pending_po_value || 0).toLocaleString()} awaiting approval`}
          icon={ClipboardList}
          tone="amber"
          badge=">$1,000 Gate"
        />
        <KPICard
          title="Warehouse Utilization"
          value={`${kpis.warehouse_utilization_pct || 0}%`}
          subtitle="MARLIM shared capacity limit: 5,000 units"
          icon={Warehouse}
          tone="emerald"
          badge="Lambda_k"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900">Stock vs. Reorder Point (Priority SKUs)</h3>
          <p className="mb-3 text-xs text-slate-500">On-hand units compared against ROP and Safety Stock</p>
          <StockVsROPChart skus={prioritySkus} />
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900">Category Cost Breakdown</h3>
          <p className="mb-3 text-xs text-slate-500">Holding cost vs. active shortage penalty exposure</p>
          <CostBreakdownChart categoryCosts={categoryCosts} />
        </div>
      </div>

      {/* Priority SKU Snapshot + Live AgentLogFeed */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-5">
        <div className="rounded-xl border border-slate-200 bg-white shadow-xs lg:col-span-2">
          <div className="border-b border-slate-100 px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-900">Flagged SKUs (Click to Inspect)</h3>
          </div>
          <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
            {prioritySkus.slice(0, 12).map((sku) => (
              <button
                key={sku.sku_id}
                onClick={() => onSelectSku(sku.sku_id)}
                className="flex w-full items-center justify-between px-5 py-3 text-left transition hover:bg-indigo-50/50"
              >
                <div>
                  <span className="tabular-nums text-xs font-bold text-indigo-600">{sku.sku_id}</span>
                  <p className="text-xs font-medium text-slate-800">{sku.name}</p>
                </div>
                <div className="text-right">
                  <span className="tabular-nums block text-xs font-bold text-slate-900">
                    {sku.on_hand_stock} / ROP {sku.rop}
                  </span>
                  <span
                    className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      sku.status === 'CRITICAL'
                        ? 'bg-rose-100 text-rose-700'
                        : sku.status === 'LOW_STOCK'
                        ? 'bg-amber-100 text-amber-700'
                        : 'bg-emerald-100 text-emerald-700'
                    }`}
                  >
                    {sku.status}
                  </span>
                </div>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-3">
          <AgentLogFeed logs={logs} />
        </div>
      </div>
    </div>
  );
}
