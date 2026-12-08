import React, { useEffect, useState } from 'react';
import { AlertTriangle, FlaskConical, Play, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';

const RISK_BADGE = {
  CRITICAL: 'bg-rose-100 text-rose-700',
  ELEVATED: 'bg-amber-100 text-amber-700',
  RESILIENT: 'bg-emerald-100 text-emerald-700',
};

export default function Simulator() {
  const [suppliers, setSuppliers] = useState([]);
  const [form, setForm] = useState({
    scenario_name: 'Q4 Peak Surge + Port Delay',
    demand_multiplier: 1.4,
    lead_time_delta_days: 5,
    service_level_target: 0.97,
    supplier_outage_code: '',
    category_filter: 'ALL',
    budget_cap: 50000,
  });
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    api.getSuppliers().then(setSuppliers).catch(() => {});
    handleRun(null, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRun = async (e, silent = false) => {
    if (e) e.preventDefault();
    setRunning(true);
    try {
      const payload = {
        ...form,
        demand_multiplier: Number(form.demand_multiplier),
        lead_time_delta_days: Number(form.lead_time_delta_days),
        service_level_target: Number(form.service_level_target),
        supplier_outage_code: form.supplier_outage_code || null,
        category_filter: form.category_filter === 'ALL' ? null : form.category_filter,
        budget_cap: form.budget_cap ? Number(form.budget_cap) : null,
      };
      const res = await api.runSimulation(payload);
      setResult(res);
    } catch (err) {
      if (!silent) alert(err?.response?.data?.detail || 'Simulation failed.');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Digital Twin What-If Supply Chain Simulator
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Stress-test demand spikes, port delays, supplier outages, and budget constraints before committing capital.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Controls */}
        <form
          onSubmit={handleRun}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <FlaskConical className="h-4 w-4 text-indigo-600" />
            <h3 className="text-sm font-semibold text-slate-900">Scenario Parameters</h3>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Scenario Name</label>
            <input
              type="text"
              value={form.scenario_name}
              onChange={(e) => setForm({ ...form, scenario_name: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Demand Multiplier</span>
              <span className="font-bold text-indigo-600">{form.demand_multiplier}x</span>
            </div>
            <input
              type="range"
              min="0.5"
              max="3.0"
              step="0.05"
              value={form.demand_multiplier}
              onChange={(e) => setForm({ ...form, demand_multiplier: e.target.value })}
              className="mt-1 w-full accent-indigo-600"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Lead Time Delay Delta</span>
              <span className="font-bold text-indigo-600">+{form.lead_time_delta_days} days</span>
            </div>
            <input
              type="range"
              min="-3"
              max="30"
              step="1"
              value={form.lead_time_delta_days}
              onChange={(e) => setForm({ ...form, lead_time_delta_days: e.target.value })}
              className="mt-1 w-full accent-indigo-600"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Target Service Level (SLA)</span>
              <span className="font-bold text-indigo-600">
                {(Number(form.service_level_target) * 100).toFixed(1)}%
              </span>
            </div>
            <input
              type="range"
              min="0.85"
              max="0.995"
              step="0.005"
              value={form.service_level_target}
              onChange={(e) => setForm({ ...form, service_level_target: e.target.value })}
              className="mt-1 w-full accent-indigo-600"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Simulate Supplier Disruption</label>
            <select
              value={form.supplier_outage_code}
              onChange={(e) => setForm({ ...form, supplier_outage_code: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
            >
              <option value="">None (All Suppliers Normal)</option>
              {suppliers.map((s) => (
                <option key={s.code} value={s.code}>
                  {s.name} ({s.code}) +14d Outage
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Procurement Budget Cap ($)</label>
            <input
              type="number"
              min="1000"
              step="1000"
              value={form.budget_cap}
              onChange={(e) => setForm({ ...form, budget_cap: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={running}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {running ? 'Simulating Stress Test...' : 'Run Stress-Test Simulation'}
          </button>
        </form>

        {/* Results */}
        <div className="space-y-5 lg:col-span-2">
          {result && (
            <>
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">SKUs At Risk</p>
                  <p className="mt-1 text-2xl font-bold text-rose-600">
                    {result.aggregate_metrics.at_risk_skus} / {result.aggregate_metrics.total_skus_evaluated}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Critical SKUs</p>
                  <p className="mt-1 text-2xl font-bold text-amber-600">
                    {result.aggregate_metrics.critical_skus}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Shortfall Units</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">
                    {Number(result.aggregate_metrics.total_shortfall_units).toLocaleString()}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Buffer Spend</p>
                  <p className="mt-1 text-2xl font-bold text-indigo-600">
                    ${Number(result.aggregate_metrics.total_buffer_spend).toLocaleString()}
                  </p>
                </div>
              </div>

              <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-4">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-900">
                  {result.aggregate_metrics.budget_exceeded ? (
                    <AlertTriangle className="h-4 w-4 text-rose-600" />
                  ) : (
                    <ShieldAlert className="h-4 w-4 text-indigo-600" />
                  )}
                  AI Executive Risk Briefing
                </div>
                <p className="mt-2 whitespace-pre-line text-xs leading-relaxed text-slate-800">
                  {result.ai_executive_brief}
                </p>
              </div>

              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="border-b border-slate-100 px-5 py-3">
                  <h3 className="text-sm font-semibold text-slate-900">SKU Impact Breakdown</h3>
                </div>
                <div className="max-h-[420px] overflow-x-auto overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-2.5">SKU</th>
                        <th className="px-4 py-2.5 text-right">Base → Sim ROP</th>
                        <th className="px-4 py-2.5 text-right">Base → Sim DoS</th>
                        <th className="px-4 py-2.5 text-right">Shortfall</th>
                        <th className="px-4 py-2.5 text-right">Buffer Order</th>
                        <th className="px-4 py-2.5">Risk</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {result.sku_impacts.map((row) => (
                        <tr key={row.sku_code} className="hover:bg-slate-50">
                          <td className="px-4 py-2.5">
                            <span className="font-mono font-semibold text-slate-800">{row.sku_code}</span>
                            <span className="block text-slate-500">{row.name}</span>
                          </td>
                          <td className="px-4 py-2.5 text-right text-slate-700">
                            {row.baseline_rop} → <strong className="text-indigo-700">{row.simulated_rop}</strong>
                          </td>
                          <td className="px-4 py-2.5 text-right text-slate-700">
                            {row.baseline_dos}d → <strong>{row.simulated_dos}d</strong>
                          </td>
                          <td className="px-4 py-2.5 text-right font-semibold text-rose-600">
                            {row.projected_shortfall_units}
                          </td>
                          <td className="px-4 py-2.5 text-right text-slate-800">
                            {row.recommended_buffer_order_qty}u (${Number(row.estimated_order_cost).toLocaleString()})
                          </td>
                          <td className="px-4 py-2.5">
                            <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${RISK_BADGE[row.risk_level] || ''}`}>
                              {row.risk_level}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
