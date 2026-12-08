import React, { useMemo, useState } from 'react';
import { Building2, CheckCircle2, FileSpreadsheet, Search, UploadCloud, XCircle } from 'lucide-react';
import { api } from '../api/client';

export default function DataSuppliers({ skus = [], suppliers = [], onSelectSku, onRefreshGlobal, onToast }) {
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const [inventoryFile, setInventoryFile] = useState(null);
  const [salesFile, setSalesFile] = useState(null);
  const [suppliersFile, setSuppliersFile] = useState(null);
  const [validationResult, setValidationResult] = useState(null);
  const [uploading, setUploading] = useState(false);

  const filteredSkus = useMemo(() => {
    const q = search.toLowerCase().trim();
    return skus.filter((s) => {
      if (categoryFilter !== 'ALL' && s.category !== categoryFilter) return false;
      if (statusFilter !== 'ALL' && s.status !== statusFilter) return false;
      if (q && !s.sku_id.toLowerCase().includes(q) && !s.name.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [skus, search, categoryFilter, statusFilter]);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!inventoryFile && !salesFile && !suppliersFile) {
      onToast?.('Select at least one CSV file before uploading.');
      return;
    }
    setUploading(true);
    try {
      const res = await api.uploadDatasets({ inventoryFile, salesFile, suppliersFile });
      setValidationResult(res);
      if (res.ingested) {
        onToast?.('CSV datasets validated and ingested successfully.');
        await onRefreshGlobal?.();
      }
    } catch (err) {
      onToast?.(err?.response?.data?.detail || 'CSV upload failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Data Ingestion & Suppliers</h1>
        <p className="mt-1 text-xs text-slate-500">
          Upload validated CSV datasets, inspect the 50-SKU inventory ledger (click any row for ChromaDB memory), and monitor vendor SLAs.
        </p>
      </div>

      {/* Multi-File CSV Uploader */}
      <form
        onSubmit={handleUpload}
        className="rounded-xl border border-dashed border-slate-300 bg-white p-5 shadow-xs"
      >
        <div className="mb-3 flex items-center gap-2">
          <UploadCloud className="h-4 w-4 text-indigo-600" />
          <h3 className="text-sm font-semibold text-slate-900">Multi-File CSV Validator & Ingestion</h3>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <label className="block rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <span className="font-semibold text-slate-700">inventory_data.csv</span>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setInventoryFile(e.target.files?.[0] || null)}
              className="mt-1.5 block w-full text-[11px] text-slate-500"
            />
          </label>
          <label className="block rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <span className="font-semibold text-slate-700">sales_history.csv</span>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setSalesFile(e.target.files?.[0] || null)}
              className="mt-1.5 block w-full text-[11px] text-slate-500"
            />
          </label>
          <label className="block rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <span className="font-semibold text-slate-700">suppliers.csv</span>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setSuppliersFile(e.target.files?.[0] || null)}
              className="mt-1.5 block w-full text-[11px] text-slate-500"
            />
          </label>
        </div>

        <div className="mt-3 flex items-center justify-between gap-3">
          <p className="text-[11px] text-slate-500">
            Validates required columns, nulls, duplicate sku_ids, negative stocks, and lead_time &lt;= 0.
          </p>
          <button
            type="submit"
            disabled={uploading}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {uploading ? 'Validating...' : 'Validate & Ingest CSVs'}
          </button>
        </div>

        {validationResult?.validation && (
          <div
            className={`mt-3 rounded-lg border p-3 text-xs ${
              validationResult.validation.valid
                ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                : 'border-rose-200 bg-rose-50 text-rose-900'
            }`}
          >
            <div className="flex items-center gap-1.5 font-semibold">
              {validationResult.validation.valid ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              ) : (
                <XCircle className="h-4 w-4 text-rose-600" />
              )}
              Validation {validationResult.validation.valid ? 'Passed' : 'Failed'} — Counts:{' '}
              {JSON.stringify(validationResult.validation.record_counts)}
            </div>
            {validationResult.validation.errors?.length > 0 && (
              <ul className="mt-1 list-disc pl-5">
                {validationResult.validation.errors.map((e, i) => (
                  <li key={i}>{e}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </form>

      {/* 50-SKU Inventory Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-indigo-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              SKU Inventory Ledger ({filteredSkus.length})
            </h3>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search SKU ID or name..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="rounded-lg border border-slate-200 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="ALL">All Categories</option>
              <option value="Electronics">Electronics</option>
              <option value="Perishables">Perishables</option>
              <option value="Apparel">Apparel</option>
              <option value="Industrial">Industrial</option>
              <option value="Home Goods">Home Goods</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="ALL">All Statuses</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="LOW_STOCK">LOW_STOCK</option>
              <option value="HEALTHY">HEALTHY</option>
            </select>
          </div>
        </div>

        <div className="max-h-[420px] overflow-x-auto overflow-y-auto">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">SKU</th>
                <th className="px-4 py-2.5">Category</th>
                <th className="px-4 py-2.5 text-right">On Hand</th>
                <th className="px-4 py-2.5 text-right">Incoming</th>
                <th className="px-4 py-2.5 text-right">mu_d</th>
                <th className="px-4 py-2.5 text-right">SS / ROP / EOQ</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredSkus.map((s) => (
                <tr
                  key={s.sku_id}
                  onClick={() => onSelectSku(s.sku_id)}
                  className="cursor-pointer hover:bg-indigo-50/40"
                >
                  <td className="px-4 py-2.5">
                    <span className="tabular-nums font-semibold text-indigo-600">{s.sku_id}</span>
                    <span className="block text-slate-800">{s.name}</span>
                  </td>
                  <td className="px-4 py-2.5 text-slate-600">{s.category}</td>
                  <td className="tabular-nums px-4 py-2.5 text-right font-semibold text-slate-900">
                    {s.on_hand_stock}
                  </td>
                  <td className="tabular-nums px-4 py-2.5 text-right text-indigo-600">
                    +{s.incoming_stock}
                  </td>
                  <td className="tabular-nums px-4 py-2.5 text-right text-slate-700">{s.mu_d}/d</td>
                  <td className="tabular-nums px-4 py-2.5 text-right text-slate-600">
                    {s.safety_stock} / {s.rop} / {s.eoq}
                  </td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        s.status === 'CRITICAL'
                          ? 'bg-rose-100 text-rose-700'
                          : s.status === 'LOW_STOCK'
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-emerald-100 text-emerald-700'
                      }`}
                    >
                      {s.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 10-Supplier SLA Reliability Matrix */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-3.5">
          <Building2 className="h-4 w-4 text-indigo-600" />
          <h3 className="text-sm font-semibold text-slate-900">
            Supplier SLA Reliability Matrix ({suppliers.length})
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Supplier</th>
                <th className="px-4 py-2.5">Category</th>
                <th className="px-4 py-2.5 text-right">Unit Price</th>
                <th className="px-4 py-2.5 text-right">Lead Time</th>
                <th className="px-4 py-2.5 text-right">MOQ</th>
                <th className="px-4 py-2.5 text-right">SLA Reliability</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {suppliers.map((sup) => (
                <tr key={sup.supplier_id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5">
                    <span className="tabular-nums font-semibold text-indigo-600">{sup.supplier_id}</span>
                    <span className="ml-2 font-medium text-slate-800">{sup.name}</span>
                  </td>
                  <td className="px-4 py-2.5 text-slate-600">{sup.category}</td>
                  <td className="tabular-nums px-4 py-2.5 text-right text-slate-800">
                    ${Number(sup.unit_price).toFixed(2)}
                  </td>
                  <td className="tabular-nums px-4 py-2.5 text-right text-slate-700">{sup.lead_time}d</td>
                  <td className="tabular-nums px-4 py-2.5 text-right text-slate-700">{sup.moq}</td>
                  <td className="tabular-nums px-4 py-2.5 text-right font-semibold text-emerald-700">
                    {(sup.reliability_score * 100).toFixed(0)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
