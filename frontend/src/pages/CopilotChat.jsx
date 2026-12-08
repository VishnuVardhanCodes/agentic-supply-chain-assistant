import React, { useState } from 'react';
import { Bot, Download, FileText, Send, Sparkles, User } from 'lucide-react';
import { api } from '../api/client';

const QUICK_PROMPTS = [
  'Which SKUs are in CRITICAL status right now?',
  'Summarize all pending HITL Purchase Orders.',
  'What is our current warehouse utilization and holding cost?',
];

export default function CopilotChat() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hello! I am ChainPulse AI Copilot. Ask me anything about live SKU levels, pending HITL orders, or agent decisions, or export a full CSV/PDF executive report.',
    },
  ]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const sendMessage = async (textOverride) => {
    const query = (textOverride ?? input).trim();
    if (!query || sending) return;
    setMessages((prev) => [...prev, { role: 'user', text: query }]);
    if (!textOverride) setInput('');
    setSending(true);
    try {
      const res = await api.sendChat(query);
      setMessages((prev) => [...prev, { role: 'assistant', text: res.reply, mode: res.mode }]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: err?.response?.data?.detail || 'Unable to reach AI Copilot.' },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8.5rem)] flex-col rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900">AI Supply Chain Copilot</h2>
            <p className="text-[11px] text-slate-500">Grounded in live SQLite SKUs, POs & Agent Logs</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => api.downloadReport('csv')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>
          <button
            onClick={() => api.downloadReport('pdf')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <FileText className="h-3.5 w-3.5" />
            Export PDF
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5 border-b border-slate-100 bg-slate-50/70 px-5 py-2.5">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            onClick={() => sendMessage(q)}
            className="rounded-full border border-slate-200 bg-white px-3 py-1 text-[11px] font-medium text-slate-600 transition hover:border-indigo-300 hover:text-indigo-700"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-5">
        {messages.map((m, idx) => (
          <div key={idx} className={`flex items-start gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            {m.role === 'assistant' && (
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Bot className="h-4 w-4" />
              </div>
            )}
            <div
              className={`max-w-3xl whitespace-pre-line rounded-xl px-4 py-3 text-xs leading-relaxed ${
                m.role === 'user'
                  ? 'bg-slate-900 text-white'
                  : 'border border-slate-200 bg-slate-50 text-slate-800'
              }`}
            >
              {m.text}
            </div>
            {m.role === 'user' && (
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-slate-700">
                <User className="h-4 w-4" />
              </div>
            )}
          </div>
        ))}
        {sending && <p className="text-xs text-slate-400">Thinking...</p>}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage();
        }}
        className="flex items-center gap-2 border-t border-slate-100 p-4"
      >
        <input
          type="text"
          placeholder="Ask about stockouts, vendor rerouting, or pending POs..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2 text-xs focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
          Send
        </button>
      </form>
    </div>
  );
}
