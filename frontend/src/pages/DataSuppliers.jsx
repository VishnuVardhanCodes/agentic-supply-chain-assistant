import React, { useEffect, useState } from 'react';
import { Building2, FileSpreadsheet, Plus, RefreshCw, Search, Upload } from 'lucide-react';
import { api } from '../api/client';

const STATUS_BADGE = {
  CRITICAL: 'bg-rose-100 text-rose-700',
  LOW: 'bg-amber-100 text-amber-700',
  HEALTHY: 'bg-emerald-100 text-emerald-700',
  OVERSTOCK: 'bg-indigo-100 text-indigo-700',
};

export default function DataSuppliers({ onSelectSku }) {
  const [skus, setSkus] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [uploadMsg, setUploadMsg] = useState('');
  const [showAddSupplier, setShowAddSupplier] = useState(false);
  const [newSupplier, setNewSupplier] = useState({
    code: '',
    name: '',
    region: '',
    contact_email: '',
    avg_lead_time_days: 7,
    lead_time_std_days: 1.5,
    reliability_score: 0.95,
    on_time_rate: 0.94,
    payment_terms: 'Net 30',
  });

  const loadAll = async () => {
    const [skuList, supList] = await Promise.all([
      api.getSkus({ status: statusFilter, search }),
      api.getSuppliers(),
    ]);
    setSkus(skuList);
    setSuppliers(supList);
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, search]);

  const handleCsvUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadMsg('Validating & ingesting CSV...');
    try {
      const res = await api.uploadSkusCsv(file);
      setUploadMsg(`CSV ingested: ${res.created} created, ${res.updated} updated.`);
      await loadAll();
    } catch (err) {
      setUploadMsg(err?.response?.data?.detail || 'CSV validation failed.');
    }
  };

  const handleCreateSupplier = async (e) => {
    e.preventDefault();
    try {
      await api.createSupplier({
        ...newSupplier,
        avg_lead_time_days: Number(newSupplier.avg_lead_time_days),
        lead_time_std_days: Number(newSupplier.lead_time_std_days),
        reliability_score: Number(newSupplier.reliability_score),
        on_time_rate: Number(newSupplier.on_time_rate),
      });
      setShowAddSupplier(false);
      setNewSupplier({
        code: '',
        name: '',
        region: '',
        contact_email: '',
        avg_lead_time_days: 7,
        lead_time_std_days: 1.5,
        reliability_score: 0.95,
        on_time_rate: 0.94,
        payment_terms: 'Net 30',
      });
      await loadAll();
    } catch (err) {
      alert(err?.response?.data?.detail || 'Failed to add supplier.');
    }
  };

  const handleReseed = async () => {
    await api.reseedDemoData();
    setUploadMsg('Database reset to clean enterprise demo dataset.');
    await loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Inventory Master & Supplier Directory
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Browse all SKUs, upload bulk CSV updates, and monitor vendor lead times & reliability.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
            <Upload className="h-4 w-4 text-indigo-600" />
            Upload SKU CSV
            <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
          </label>
          <button
            onClick={handleReseed}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            Reset Demo Data
          </button>
        </div>
      </div>

      {uploadMsg && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-xs font-medium text-indigo-900">
          {uploadMsg}
        </div>
      )}

      {/* SKU Catalog Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-indigo-600" />
            <h3 className="text-sm font-semibold text-slate-900">SKU Master Catalog ({skus.length})</h3>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search SKU or name..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="rounded-lg border border-slate-200 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
            >
              <option value="ALL">All Statuses</option>
              <option value="CRITICAL">Critical</option>
              <option value="LOW">Low</option>
              <option value="HEALTHY">Healthy</option>
              <option value="OVERSTOCK">Overstock</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">SKU / Name</th>
                <th className="px-4 py-2.5">ABC</th>
                <th className="px-4 py-2.5">Supplier</th>
                <th className="px-4 py-2.5 text-right">Stock</th>
                <th className="px-4 py-2.5 text-right">ROP / EOQ</th>
                <th className="px-4 py-2.5 text-right">Demand/d</th>
                <th className="px-4 py-2.5 text-right">DoS</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {skus.map((sku) => (
                <tr
                  key={sku.sku_code}
                  onClick={() => onSelectSku(sku.sku_code)}
                  className="cursor-pointer hover:bg-indigo-50/40"
                >
                  <td className="px-4 py-3">
                    <span className="font-mono font-semibold text-indigo-600">{sku.sku_code}</span>
                    <span className="block text-slate-800">{sku.name}</span>
                  </td>
                  <td className="px-4 py-3 font-semibold text-slate-700">{sku.abc_class}</td>
                  <td className="px-4 py-3 text-slate-600">{sku.supplier_name}</td>
                  <td className="px-4 py-3 text-right font-semibold text-slate-900">{sku.current_stock}</td>
                  <td className="px-4 py-3 text-right text-slate-600">
                    {sku.reorder_point} / {sku.eoq}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-700">{sku.avg_daily_demand}</td>
                  <td className="px-4 py-3 text-right font-medium text-slate-900">{sku.days_of_supply}d</td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${STATUS_BADGE[sku.stock_status] || ''}`}>
                      {sku.stock_status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Suppliers Section */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-indigo-600" />
            <h3 className="text-sm font-semibold text-slate-900">Approved Global Suppliers ({suppliers.length})</h3>
          </div>
          <button
            onClick={() => setShowAddSupplier(!showAddSupplier)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Supplier
          </button>
        </div>

        {showAddSupplier && (
          <form onSubmit={handleCreateSupplier} className="mb-4 grid grid-cols-1 gap-3 rounded-xl bg-slate-50 p-4 sm:grid-cols-3">
            <input
              required
              placeholder="Code (e.g. SUP-KR-06)"
              value={newSupplier.code}
              onChange={(e) => setNewSupplier({ ...newSupplier, code: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            />
            <input
              required
              placeholder="Supplier Name"
              value={newSupplier.name}
              onChange={(e) => setNewSupplier({ ...newSupplier, name: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            />
            <input
              required
              placeholder="Region"
              value={newSupplier.region}
              onChange={(e) => setNewSupplier({ ...newSupplier, region: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            />
            <input
              required
              type="email"
              placeholder="Contact Email"
              value={newSupplier.contact_email}
              onChange={(e) => setNewSupplier({ ...newSupplier, contact_email: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            />
            <input
              required
              type="number"
              step="0.5"
              placeholder="Lead Time Days"
              value={newSupplier.avg_lead_time_days}
              onChange={(e) => setNewSupplier({ ...newSupplier, avg_lead_time_days: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            />
            <button
              type="submit"
              className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Save Supplier
            </button>
          </form>
        )}

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {suppliers.map((sup) => (
            <div key={sup.id} className="rounded-xl border border-slate-200 p-4">
              <div className="flex items-start justify-between">
                <div>
                  <span className="font-mono text-[11px] font-semibold text-indigo-600">{sup.code}</span>
                  <h4 className="text-sm font-bold text-slate-900">{sup.name}</h4>
                  <p className="text-xs text-slate-500">{sup.region}</p>
                </div>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                  {sup.sku_count} SKUs
                </span>
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-100 pt-3 text-xs">
                <div>
                  <span className="text-slate-400">Lead Time</span>
                  <p className="font-semibold text-slate-900">{sup.avg_lead_time_days}d</p>
                </div>
                <div>
                  <span className="text-slate-400">Reliability</span>
                  <p className="font-semibold text-emerald-700">{(sup.reliability_score * 100).toFixed(0)}%</p>
                </div>
                <div>
                  <span className="text-slate-400">Terms</span>
                  <p className="font-semibold text-slate-900">{sup.payment_terms}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
