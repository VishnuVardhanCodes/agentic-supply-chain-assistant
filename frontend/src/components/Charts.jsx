import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const TOOLTIP_STYLE = {
  borderRadius: '10px',
  border: '1px solid #e2e8f0',
  boxShadow: '0 8px 20px rgba(15, 23, 42, 0.08)',
  fontFamily: 'Poppins, sans-serif',
  fontSize: '12px',
};

export function StockVsROPChart({ skus = [] }) {
  const chartData = skus.slice(0, 14).map((s) => ({
    sku_id: s.sku_id,
    on_hand_stock: s.on_hand_stock,
    rop: s.rop,
    safety_stock: s.safety_stock,
  }));

  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="sku_id" tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'Poppins' }} />
          <YAxis tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'Poppins' }} />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend wrapperStyle={{ fontSize: '12px', fontFamily: 'Poppins' }} />
          <Bar dataKey="on_hand_stock" name="On-Hand Stock" fill="#4f46e5" radius={[4, 4, 0, 0]} />
          <Bar dataKey="rop" name="Reorder Point (ROP)" fill="#f59e0b" radius={[4, 4, 0, 0]} />
          <Bar dataKey="safety_stock" name="Safety Stock (SS)" fill="#10b981" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CostBreakdownChart({ categoryCosts = [] }) {
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={categoryCosts} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'Poppins' }} />
          <YAxis tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'Poppins' }} />
          <Tooltip
            formatter={(val) => [`$${Number(val).toLocaleString()}`, undefined]}
            contentStyle={TOOLTIP_STYLE}
          />
          <Legend wrapperStyle={{ fontSize: '12px', fontFamily: 'Poppins' }} />
          <Bar dataKey="holding_cost" name="Holding Cost ($)" fill="#6366f1" radius={[4, 4, 0, 0]} />
          <Bar dataKey="shortage_exposure" name="Shortage Exposure ($)" fill="#ef4444" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function BenchmarkTrajectoryChart({ trajectory = [] }) {
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={trajectory} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="period" tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'Poppins' }} minTickGap={16} />
          <YAxis tick={{ fontSize: 11, fill: '#64748b', fontFamily: 'Poppins' }} />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend wrapperStyle={{ fontSize: '12px', fontFamily: 'Poppins' }} />
          <Line
            type="monotone"
            dataKey="agentic_cost"
            name="Agentic AI MARLIM Cost ($)"
            stroke="#4f46e5"
            strokeWidth={2.5}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="static_rop_cost"
            name="Static ROP Baseline Cost ($)"
            stroke="#ef4444"
            strokeWidth={2}
            strokeDasharray="4 4"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
