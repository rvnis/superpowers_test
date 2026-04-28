// frontend/src/components/segment-charts.tsx
"use client";

import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer,
} from "recharts";
import type { SegmentChartSeries } from "@/lib/api";

/** Color palette for chart segments. */
const COLORS = ["#3b82f6", "#ef4444", "#22c55e", "#f59e0b", "#8b5cf6", "#ec4899", "#06b6d4"];

interface Props {
  data: SegmentChartSeries;
}

/** Bar charts for revenue and profit, plus a line chart for operating margin. */
export function SegmentCharts({ data }: Props) {
  if (data.revenue.length === 0) return <p className="text-muted-foreground">チャートデータがありません</p>;

  // Exclude consolidated total from individual segment charts
  const segments = data.segments.filter((s) => s !== "全社合計");

  return (
    <div className="space-y-8">
      <div>
        <h3 className="text-sm font-semibold mb-2">営業収益（百万円）</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={data.revenue}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="period" fontSize={12} />
            <YAxis fontSize={12} />
            <Tooltip />
            <Legend />
            {segments.map((seg, i) => (
              <Bar key={seg} dataKey={seg} fill={COLORS[i % COLORS.length]} stackId="revenue" />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div>
        <h3 className="text-sm font-semibold mb-2">営業利益（百万円）</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={data.operating_profit}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="period" fontSize={12} />
            <YAxis fontSize={12} />
            <Tooltip />
            <Legend />
            {segments.map((seg, i) => (
              <Bar key={seg} dataKey={seg} fill={COLORS[i % COLORS.length]} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div>
        <h3 className="text-sm font-semibold mb-2">営業利益率（%）</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={data.operating_margin}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="period" fontSize={12} />
            <YAxis fontSize={12} unit="%" />
            <Tooltip />
            <Legend />
            {segments.map((seg, i) => (
              <Line key={seg} type="monotone" dataKey={seg} stroke={COLORS[i % COLORS.length]} strokeWidth={2} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
