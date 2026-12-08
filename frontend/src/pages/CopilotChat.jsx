import React, { useState } from 'react';
import { Bot, Send, Sparkles, User } from 'lucide-react';
import { api } from '../api/client';

const QUICK_PROMPTS = [
  'Which SKUs are at critical stockout risk right now?',
  'Summarize pending purchase orders in the HITL queue.',
  'Which suppliers have the lowest reliability or longest lead times?',
  'Where is excess working capital tied up in overstock?',
];

export default function CopilotChat({ onSelectSku }) {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hello! I am your grounded Supply Chain AI Copilot. Ask me about live SKU stockout risks, pending HITL purchase orders, supplier reliability, or historical policy memories.',
      referenced_skus: [],
      memory_hits: [],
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
      const res = await api.sendCopilotMessage({ message: query, session_id: 'web_copilot' });
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.reply,
          referenced_skus: res.referenced_skus || [],
          memory_hits: res.memory_hits || [],
          mode: res.mode,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: err?.response?.data?.detail || 'Unable to reach Copilot backend.',
          referenced_skus: [],
          memory_hits: [],
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8.5rem)] flex-col rounded-xl border border-slate-200 bg-white shadow-sm">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900">Supply Chain AI Copilot</h2>
            <p className="text-[11px] text-slate-500">
              Grounded in live SQLite inventory & semantic vector memory
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              onClick={() => sendMessage(q)}
              className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-600 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {/* Transcript */}
      <div className="flex-1 space-y-4 overflow-y-auto p-5">
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex items-start gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            {msg.role === 'assistant' && (
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Bot className="h-4 w-4" />
              </div>
            )}

            <div
              className={`max-w-3xl rounded-xl px-4 py-3 text-xs leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-slate-900 text-white'
                  : 'border border-slate-200 bg-slate-50/70 text-slate-800'
              }`}
            >
              <div className="whitespace-pre-line">{msg.text}</div>

              {msg.referenced_skus && msg.referenced_skus.length > 0 && (
                <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-slate-200/80 pt-2">
                  <span className="text-[10px] font-semibold uppercase text-slate-400">Inspect SKU:</span>
                  {msg.referenced_skus.map((sku) => (
                    <button
                      key={sku}
                      onClick={() => onSelectSku(sku)}
                      className="rounded bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-600 ring-1 ring-indigo-200 hover:bg-indigo-50"
                    >
                      {sku}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {msg.role === 'user' && (
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-slate-700">
                <User className="h-4 w-4" />
              </div>
            )}
          </div>
        ))}
        {sending && <div className="text-xs text-slate-400">Analyzing live inventory & memory...</div>}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage();
        }}
        className="flex items-center gap-2 border-t border-slate-100 p-4"
      >
        <input
          type="text"
          placeholder="Ask about stockouts, reorder quantities, supplier delays, or working capital..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          Send
        </button>
      </form>
    </div>
  );
}
