import React, { useEffect, useState } from 'react';
import { Activity, AlertOctagon, Play, Zap } from 'lucide-react';
import { api } from '../api/client';
import { BenchmarkTrajectoryChart } from '../components/Charts';

export default function Simulator({ suppliers = [], onToast, onRefreshGlobal }) {
  const [selectedSupplier, setSelectedSupplier] = useState(suppliers[0]?.supplier_id || 'SUP-01');
  const [delayDays, setDelayDays] = useState(5);
  const [demandSurge, setDemandSurge] = useState(40);
  const [periods, setPeriods] = useState(30);
  const [disruptionResult, setDisruptionResult] = useState(null);
  const [benchmark, setBenchmark] = useState(null);
  const [busyDisruption, setBusyDisruption] = useState(false);
  const [busyBenchmark, setBusyBenchmark] = useState(false);

  const runBench = async (p = periods, surge = demandSurge, delay = delayDays) => {
    setBusyBenchmark(true);
    try {
      const res = await api.runBenchmark({
        periods: p,
        demand_surge_pct: surge,
        lead_time_shock: delay,
      });
      setBenchmark(res);
    } finally {
      setBusyBenchmark(false);
    }
  };

  useEffect(() => {
    runBench(30, 40, 5);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleInjectDisruption = async () => {
    setBusyDisruption(true);
    try {
      const res = await api.simulateDisruption({
        supplier_id: selectedSupplier,
        delay_days: Number(delayDays),
        demand_surge_pct: Number(demandSurge),
      });
      setDisruptionResult(res);
      onToast?.(res.summary);
      await onRefreshGlobal?.();
    } catch (err) {
      onToast?.(err?.response?.data?.detail || 'Disruption simulation failed.');
    } finally {
      setBusyDisruption(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Disruption Simulator & Agentic Benchmark
        </h1>
        <p className="mt-1 text-xs text-slate-500">
          Inject live supplier lead-time delays + demand surges, or benchmark Agentic AI (InvAgent + AIM-RM) vs. Static ROP.
        </p>
      </div>

      {/* Disruption Injection Panel */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex items-center gap-2">
          <AlertOctagon className="h-4 w-4 text-rose-600" />
          <h3 className="text-sm font-semibold text-slate-900">Interactive Supply Chain Disruption Injection</h3>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="block text-xs font-medium text-slate-700">Disrupted Supplier</label>
            <select
              value={selectedSupplier}
              onChange={(e) => setSelectedSupplier(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
            >
              {suppliers.map((sup) => (
                <option key={sup.supplier_id} value={sup.supplier_id}>
                  {sup.supplier_id} — {sup.name} ({sup.category})
                </option>
              ))}
            </select>
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Supplier Lead-Time Delay</span>
              <span className="tabular-nums font-bold text-rose-600">+{delayDays}d</span>
            </div>
            <input
              type="range"
              min="0"
              max="20"
              value={delayDays}
              onChange={(e) => setDelayDays(Number(e.target.value))}
              className="mt-3 w-full accent-rose-600"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Demand Surge</span>
              <span className="tabular-nums font-bold text-indigo-600">+{demandSurge}%</span>
            </div>
            <input
              type="range"
              min="-20"
              max="120"
              step="5"
              value={demandSurge}
              onChange={(e) => setDemandSurge(Number(e.target.value))}
              className="mt-3 w-full accent-indigo-600"
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button
            onClick={handleInjectDisruption}
            disabled={busyDisruption}
            className="inline-flex items-center gap-2 rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-rose-700 disabled:opacity-50"
          >
            <Zap className="h-4 w-4" />
            {busyDisruption ? 'Rerouting & Optimizing...' : `Inject +${delayDays}d Delay & +${demandSurge}% Surge`}
          </button>

          <button
            onClick={() => runBench(periods, demandSurge, delayDays)}
            disabled={busyBenchmark}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {busyBenchmark ? 'Running Benchmark...' : `Run ${periods}-Day Benchmark`}
          </button>

          <div className="ml-auto flex items-center gap-2 text-xs">
            <span className="text-slate-500">Horizon:</span>
            {[12, 30].map((p) => (
              <button
                key={p}
                onClick={() => {
                  setPeriods(p);
                  runBench(p, demandSurge, delayDays);
                }}
                className={`tabular-nums rounded-md px-2.5 py-1 font-semibold ${
                  periods === p ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-700'
                }`}
              >
                {p} Periods
              </button>
            ))}
          </div>
        </div>

        {disruptionResult && (
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
            <strong>Disruption Response:</strong> {disruptionResult.summary}
          </div>
        )}
      </div>

      {/* Benchmark Comparison */}
      {benchmark && (
        <div className="space-y-5">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-indigo-600" />
                <h3 className="text-sm font-semibold text-slate-900">
                  {benchmark.periods}-Period Agentic AI (InvAgent + AIM-RM) vs. Static ROP Cost Trajectory
                </h3>
              </div>
              <span className="tabular-nums rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
                Agentic Cost Savings: {benchmark.cost_savings_pct}%
              </span>
            </div>
            <BenchmarkTrajectoryChart trajectory={benchmark.trajectory} />
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3">Policy Strategy</th>
                  <th className="px-5 py-3 text-right">Total Cost</th>
                  <th className="px-5 py-3 text-right">Holding Cost</th>
                  <th className="px-5 py-3 text-right">Shortage Cost</th>
                  <th className="px-5 py-3 text-right">Stockout Rate</th>
                  <th className="px-5 py-3 text-right">Inventory Turnover</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                <tr className="bg-indigo-50/40 font-semibold text-slate-900">
                  <td className="px-5 py-3.5 text-indigo-700">Agentic AI (InvAgent + AIM-RM)</td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    ${Number(benchmark.agentic_summary.total_cost).toLocaleString()}
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    ${Number(benchmark.agentic_summary.holding_cost).toLocaleString()}
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    ${Number(benchmark.agentic_summary.shortage_cost).toLocaleString()}
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right text-emerald-700">
                    {benchmark.agentic_summary.stockout_rate_pct}%
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    {benchmark.agentic_summary.inventory_turnover}x
                  </td>
                </tr>
                <tr className="text-slate-700">
                  <td className="px-5 py-3.5 font-medium">Static ROP Baseline</td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    ${Number(benchmark.static_summary.total_cost).toLocaleString()}
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    ${Number(benchmark.static_summary.holding_cost).toLocaleString()}
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    ${Number(benchmark.static_summary.shortage_cost).toLocaleString()}
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right text-rose-600">
                    {benchmark.static_summary.stockout_rate_pct}%
                  </td>
                  <td className="tabular-nums px-5 py-3.5 text-right">
                    {benchmark.static_summary.inventory_turnover}x
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
