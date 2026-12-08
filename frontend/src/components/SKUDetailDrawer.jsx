import React, { useEffect, useState } from 'react';
import { Calculator, Database, X } from 'lucide-react';
import { api } from '../api/client';

export default function SKUDetailDrawer({ skuId, onClose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!skuId) return;
    setLoading(true);
    api
      .getSkuMemory(skuId)
      .then(setData)
      .finally(() => setLoading(false));
  }, [skuId]);

  if (!skuId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <span className="tabular-nums text-xs font-semibold text-indigo-600">{skuId}</span>
            <h2 className="text-lg font-bold text-slate-900">{data?.sku?.name || 'Loading SKU...'}</h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-6">
          {loading && <p className="text-xs text-slate-500">Querying ChromaDB 5D state memory...</p>}

          {data && !loading && (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-[11px] text-slate-500">On-Hand / Incoming</p>
                  <p className="tabular-nums mt-1 text-base font-bold text-slate-900">
                    {data.sku.on_hand_stock} / +{data.sku.incoming_stock}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-[11px] text-slate-500">Forecast (mu_d / sigma_d)</p>
                  <p className="tabular-nums mt-1 text-base font-bold text-slate-900">
                    {data.sku.mu_d} / {data.sku.sigma_d}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-[11px] text-slate-500">Inventory Position</p>
                  <p className="tabular-nums mt-1 text-base font-bold text-indigo-600">
                    {data.formulas.inventory_position}u
                  </p>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="mb-3 flex items-center gap-2">
                  <Calculator className="h-4 w-4 text-indigo-600" />
                  <h3 className="text-sm font-semibold text-slate-900">Deterministic Optimization Formulas</h3>
                </div>
                <div className="space-y-2 text-xs text-slate-700">
                  <div className="flex justify-between">
                    <span>Safety Stock: ceil(z * sigma_D * sqrt(L + 1))</span>
                    <strong className="tabular-nums text-slate-900">{data.formulas.safety_stock} units</strong>
                  </div>
                  <div className="flex justify-between">
                    <span>Reorder Point: ceil(mu_D * L + SS)</span>
                    <strong className="tabular-nums text-indigo-700">{data.formulas.rop} units</strong>
                  </div>
                  <div className="flex justify-between">
                    <span>Economic Order Quantity (EOQ)</span>
                    <strong className="tabular-nums text-slate-900">{data.formulas.eoq} units</strong>
                  </div>
                </div>
              </div>

              <div>
                <div className="mb-3 flex items-center gap-2">
                  <Database className="h-4 w-4 text-indigo-600" />
                  <h3 className="text-sm font-semibold text-slate-900">
                    Top-6 ChromaDB Similar Episodes (Euclidean L2)
                  </h3>
                </div>
                <div className="space-y-2.5">
                  {data.similar_episodes.map((ep) => (
                    <div key={ep.episode_id} className="rounded-lg border border-slate-200 p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-800">{ep.episode_id}</span>
                        <div className="flex items-center gap-2">
                          <span className="tabular-nums rounded bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700">
                            dist: {ep.distance}
                          </span>
                          <span className="tabular-nums rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
                            action: {ep.action}u
                          </span>
                        </div>
                      </div>
                      <p className="mt-1.5 text-slate-600">{ep.rationale}</p>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
