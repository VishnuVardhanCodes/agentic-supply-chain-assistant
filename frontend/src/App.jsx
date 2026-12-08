import React, { useEffect, useState } from 'react';
import {
  Bot,
  Boxes,
  CheckCircle2,
  ClipboardCheck,
  Database,
  FlaskConical,
  LayoutDashboard,
  Play,
  RotateCcw,
  Sparkles,
} from 'lucide-react';
import { api } from './api/client';
import Dashboard from './pages/Dashboard';
import HITLQueue from './pages/HITLQueue';
import Simulator from './pages/Simulator';
import DataSuppliers from './pages/DataSuppliers';
import CopilotChat from './pages/CopilotChat';
import SKUDetailDrawer from './components/SKUDetailDrawer';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Command Center', icon: LayoutDashboard },
  { id: 'hitl', label: 'HITL Approval Queue', icon: ClipboardCheck },
  { id: 'simulator', label: 'Disruption Simulator', icon: FlaskConical },
  { id: 'data', label: 'Data & Suppliers', icon: Database },
  { id: 'copilot', label: 'AI Copilot & Export', icon: Bot },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [health, setHealth] = useState(null);
  const [statusData, setStatusData] = useState(null);
  const [selectedSku, setSelectedSku] = useState(null);
  const [runningCycle, setRunningCycle] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [toast, setToast] = useState('');

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 5000);
  };

  const refreshGlobal = async () => {
    try {
      const [h, inv] = await Promise.all([api.getHealth(), api.getInventoryStatus()]);
      setHealth(h);
      setStatusData(inv);
    } catch {
      showToast('Backend API unreachable on http://localhost:8000.');
    }
  };

  useEffect(() => {
    refreshGlobal();
  }, []);

  const handleRunCycle = async () => {
    setRunningCycle(true);
    try {
      const res = await api.runReplenishment();
      showToast(res.summary);
      await refreshGlobal();
    } catch (err) {
      showToast(err?.response?.data?.detail || 'Multi-agent cycle failed.');
    } finally {
      setRunningCycle(false);
    }
  };

  const handleResetDemo = async () => {
    setResetting(true);
    try {
      await api.loadDemoData();
      showToast('Demo data reset: 50 SKUs, 12,000 sales records, 10 suppliers loaded.');
      await refreshGlobal();
    } catch {
      showToast('Failed to reset demo data.');
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50 font-sans text-slate-900">
      {/* Fixed Left SaaS Sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-slate-800 bg-slate-950 text-slate-200 md:flex">
        <div className="flex items-center gap-2.5 border-b border-slate-800 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
            <Boxes className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-white">ChainPulse AI</p>
            <p className="text-[11px] text-slate-400">MARLIM + InvAgent</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3.5 py-2.5 text-xs font-semibold transition ${
                  active
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'text-slate-400 hover:bg-slate-900 hover:text-white'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.id === 'hitl' && health?.pending_orders > 0 && (
                  <span className="tabular-nums rounded-full bg-amber-400 px-2 py-0.5 text-[10px] font-bold text-slate-950">
                    {health.pending_orders}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-4 text-[11px] text-slate-400">
          <p className="font-medium text-slate-300">HITL Gate: $1,000.00</p>
          <p className="mt-0.5 text-slate-500">Capacity Limit: 5,000 units</p>
        </div>
      </aside>

      {/* Main Layout */}
      <div className="flex min-w-0 flex-1 flex-col md:pl-64">
        {/* Sticky Top Header */}
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-6 py-3 backdrop-blur-xs">
          <div className="flex items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-semibold ${
                health?.groq_connected
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                  : 'border-indigo-200 bg-indigo-50 text-indigo-700'
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              {health?.groq_connected
                ? `Groq ${health.groq_model} Live`
                : 'Groq Fallback Mode (Deterministic Safe)'}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              onClick={handleResetDemo}
              disabled={resetting}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
            >
              <RotateCcw className={`h-3.5 w-3.5 ${resetting ? 'animate-spin' : ''}`} />
              Reset Demo Data
            </button>
            <button
              onClick={handleRunCycle}
              disabled={runningCycle}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {runningCycle ? 'Running Agents...' : 'Run Multi-Agent Cycle'}
            </button>
          </div>
        </header>

        {/* Active Toast */}
        {toast && (
          <div className="fixed bottom-5 right-5 z-50 flex max-w-md items-center gap-2.5 rounded-xl bg-slate-900 px-4 py-3 text-xs font-medium text-white shadow-xl">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>{toast}</span>
          </div>
        )}

        <main className="mx-auto w-full max-w-7xl flex-1 p-6">
          {activeTab === 'dashboard' && (
            <Dashboard statusData={statusData} onSelectSku={setSelectedSku} />
          )}
          {activeTab === 'hitl' && (
            <HITLQueue onToast={showToast} onRefreshGlobal={refreshGlobal} />
          )}
          {activeTab === 'simulator' && (
            <Simulator
              suppliers={statusData?.suppliers || []}
              onToast={showToast}
              onRefreshGlobal={refreshGlobal}
            />
          )}
          {activeTab === 'data' && (
            <DataSuppliers
              skus={statusData?.skus || []}
              suppliers={statusData?.suppliers || []}
              onSelectSku={setSelectedSku}
              onRefreshGlobal={refreshGlobal}
              onToast={showToast}
            />
          )}
          {activeTab === 'copilot' && <CopilotChat />}
        </main>
      </div>

      {/* Right Slide-Over SKU + ChromaDB Drawer */}
      <SKUDetailDrawer skuId={selectedSku} onClose={() => setSelectedSku(null)} />
    </div>
  );
}
