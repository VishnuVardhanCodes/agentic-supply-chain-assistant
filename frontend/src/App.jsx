import React, { useEffect, useState } from 'react';
import {
  Activity,
  Bot,
  Boxes,
  ClipboardCheck,
  Database,
  FlaskConical,
  LayoutDashboard,
} from 'lucide-react';
import { api } from './api/client';
import Dashboard from './pages/Dashboard';
import HITLQueue from './pages/HITLQueue';
import Simulator from './pages/Simulator';
import DataSuppliers from './pages/DataSuppliers';
import CopilotChat from './pages/CopilotChat';
import SKUDetailDrawer from './components/SKUDetailDrawer';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Control Tower', icon: LayoutDashboard },
  { id: 'hitl', label: 'HITL PO Queue', icon: ClipboardCheck },
  { id: 'simulator', label: 'What-If Simulator', icon: FlaskConical },
  { id: 'data', label: 'SKUs & Suppliers', icon: Database },
  { id: 'copilot', label: 'AI Copilot', icon: Bot },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [selectedSku, setSelectedSku] = useState(null);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => {});
  }, [activeTab]);

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col bg-slate-950 text-slate-200 md:flex">
        <div className="flex items-center gap-2.5 border-b border-slate-800 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Boxes className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-white">ChainPulse AI</p>
            <p className="text-[11px] text-slate-400">Supply Chain Copilot</p>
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
                  <span className="rounded-full bg-amber-500 px-2 py-0.5 text-[10px] font-bold text-slate-950">
                    {health.pending_orders}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-4 text-[11px] text-slate-400">
          <div className="flex items-center gap-2">
            <Activity className={`h-3.5 w-3.5 ${health ? 'text-emerald-400' : 'text-amber-400'}`} />
            <span>API: {health ? 'Connected' : 'Connecting...'}</span>
          </div>
          {health && (
            <p className="mt-1 text-slate-500">
              Mode: {health.llm_mode === 'openai' ? 'OpenAI LLM' : 'Deterministic + LangGraph'}
            </p>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile Nav */}
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          <div className="flex items-center gap-2">
            <Boxes className="h-5 w-5 text-indigo-600" />
            <span className="text-sm font-bold text-slate-900">ChainPulse AI</span>
          </div>
          <div className="flex gap-1 overflow-x-auto">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-semibold ${
                  activeTab === item.id ? 'bg-indigo-600 text-white' : 'text-slate-600'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-5 sm:p-7">
          {activeTab === 'dashboard' && (
            <Dashboard onSelectSku={setSelectedSku} onNavigate={setActiveTab} />
          )}
          {activeTab === 'hitl' && <HITLQueue />}
          {activeTab === 'simulator' && <Simulator />}
          {activeTab === 'data' && <DataSuppliers onSelectSku={setSelectedSku} />}
          {activeTab === 'copilot' && <CopilotChat onSelectSku={setSelectedSku} />}
        </main>
      </div>

      {/* SKU Analytics Slide-Over Drawer */}
      <SKUDetailDrawer skuCode={selectedSku} onClose={() => setSelectedSku(null)} />
    </div>
  );
}
