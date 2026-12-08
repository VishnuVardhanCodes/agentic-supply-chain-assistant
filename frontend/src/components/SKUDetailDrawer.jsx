import React, { useEffect, useState } from 'react';
import { Activity, Calculator, Calendar, Package, TrendingUp, X } from 'lucide-react';
import { api } from '../api/client';
import { SKUForecastChart } from './Charts';

export default function SKUDetailDrawer({ skuCode, onClose }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!skuCode) return;
    setLoading(true);
    setError('');
    api
      .getSkuDetail(skuCode, 30)
      .then((res) => setDetail(res))
      .catch((err) => setError(err?.response?.data?.detail || 'Failed to load SKU details.'))
      .finally(() => setLoading(false));
  }, [skuCode]);

  if (!skuCode) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <span className="font-mono text-xs font-semibold text-indigo-600">{skuCode}</span>
            <h2 className="text-lg font-bold text-slate-900">
              {detail?.sku?.name || 'Loading SKU Telemetry...'}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6">
          {loading && <p className="text-sm text-slate-500">Computing 30-day Holt-Winters forecast...</p>}
          {error && <p className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}

          {detail && !loading && (
            <div className="space-y-6">
              {/* Top Stats */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-[11px] font-medium text-slate-500">On-Hand Stock</p>
                  <p className="mt-1 text-lg font-bold text-slate-900">{detail.sku.current_stock}</p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-[11px] font-medium text-slate-500">Reorder Point</p>
                  <p className="mt-1 text-lg font-bold text-indigo-600">{detail.sku.reorder_point}</p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-[11px] font-medium text-slate-500">Safety Stock</p>
                  <p className="mt-1 text-lg font-bold text-slate-900">{detail.sku.safety_stock}</p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-[11px] font-medium text-slate-500">Days of Supply</p>
                  <p className="mt-1 text-lg font-bold text-slate-900">{detail.sku.days_of_supply}d</p>
                </div>
              </div>

              {/* Forecast Chart */}
              <div className="rounded-xl border border-slate-200 p-4">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <TrendingUp className="h-4 w-4 text-indigo-600" />
                    <h3 className="text-sm font-semibold text-slate-900">
                      Demand History & 30-Day Forecast
                    </h3>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="rounded bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700">
                      Trend: {detail.trend_direction}
                    </span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                      MAPE: {detail.mape}%
                    </span>
                  </div>
                </div>
                <SKUForecastChart data={detail.history_and_forecast} />
              </div>

              {/* Optimization Math Breakdown */}
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <div className="mb-3 flex items-center gap-2">
                  <Calculator className="h-4 w-4 text-indigo-600" />
                  <h3 className="text-sm font-semibold text-slate-900">Inventory Policy Math</h3>
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
                  <div>
                    <span className="text-slate-500">Service Level Z-Score</span>
                    <p className="font-semibold text-slate-900">{detail.math_breakdown.z_score}</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Lead-Time Demand</span>
                    <p className="font-semibold text-slate-900">{detail.math_breakdown.lead_time_demand} units</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Economic Order Qty (EOQ)</span>
                    <p className="font-semibold text-slate-900">{detail.math_breakdown.eoq} units</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Inventory Position</span>
                    <p className="font-semibold text-slate-900">{detail.math_breakdown.inventory_position} units</p>
                  </div>
                  <div>
                    <span className="text-slate-500">Data Quality Score</span>
                    <p className="font-semibold text-emerald-700">
                      {Math.round(detail.math_breakdown.data_quality_score * 100)}%
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Recommended Order</span>
                    <p className="font-bold text-indigo-700">{detail.recommended_order_qty} units</p>
                  </div>
                </div>
                {detail.projected_stockout_date && (
                  <div className="mt-3 flex items-center gap-2 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                    <Calendar className="h-4 w-4 shrink-0" />
                    Projected stockout date if unreplenished: <strong>{detail.projected_stockout_date}</strong>
                  </div>
                )}
              </div>

              {/* Recent POs */}
              <div>
                <div className="mb-2 flex items-center gap-2">
                  <Package className="h-4 w-4 text-slate-600" />
                  <h3 className="text-sm font-semibold text-slate-900">Recent Purchase Orders</h3>
                </div>
                {detail.recent_orders.length === 0 ? (
                  <p className="text-xs text-slate-500">No purchase orders logged for this SKU.</p>
                ) : (
                  <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                    {detail.recent_orders.map((po) => (
                      <div key={po.po_number} className="flex items-center justify-between px-4 py-2.5 text-xs">
                        <div>
                          <span className="font-mono font-semibold text-slate-800">{po.po_number}</span>
                          <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                            {po.status}
                          </span>
                        </div>
                        <div className="text-right">
                          <span className="font-semibold text-slate-900">
                            {po.approved_qty ?? po.recommended_qty} units
                          </span>{' '}
                          <span className="text-slate-500">(${Number(po.total_cost).toLocaleString()})</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Activity className="h-3.5 w-3.5" />
                Forecast Engine: {detail.model_used}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
