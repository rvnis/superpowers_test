"use client";

import React from "react";
import type { SegmentReport, SegmentData } from "@/lib/api";

/** Format number with locale separators, or "-" if null. */
function fmt(n: number | null | undefined): string {
  if (n === null || n === undefined) return "-";
  return n.toLocaleString();
}

/** Format YoY percentage with sign, colored. Returns null if no data. */
function YoY({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined) return <span className="text-muted-foreground">-</span>;
  const sign = value > 0 ? "+" : "";
  const color = value >= 0 ? "text-green-500" : "text-red-500";
  return <span className={color}>{sign}{value.toFixed(1)}%</span>;
}

/** Format margin percentage. */
function fmtMargin(n: number | null | undefined): string {
  if (n === null || n === undefined) return "-";
  return `${n.toFixed(1)}%`;
}

interface Props {
  /** All quarterly reports to display (should be standalone, sorted by time). */
  reports: SegmentReport[];
  /** Number of quarters to show (default 8). */
  maxQuarters?: number;
}

/**
 * Segment-oriented table: one block per segment,
 * rows = metrics (revenue, YoY, profit, YoY, margin),
 * columns = quarters.
 */
export function SegmentTable({ reports, maxQuarters = 8 }: Props) {
  // Sort by fiscal_year + quarter ascending, take last N
  const sorted = [...reports].sort(
    (a, b) => a.fiscal_year.localeCompare(b.fiscal_year) || a.quarter - b.quarter,
  );
  const visible = sorted.slice(-maxQuarters);

  if (visible.length === 0) return <p className="text-muted-foreground text-xs">データがありません</p>;

  // Collect segments sorted by total revenue (descending), "全社合計" always last
  const segRevTotal: Record<string, number> = {};
  for (const r of visible) {
    for (const s of r.segments) {
      segRevTotal[s.segment_name] = (segRevTotal[s.segment_name] || 0) + Math.abs(s.revenue || 0);
    }
  }
  const segmentNames = Object.keys(segRevTotal)
    .filter((n) => n !== "全社合計")
    .sort((a, b) => (segRevTotal[b] || 0) - (segRevTotal[a] || 0));
  if (segRevTotal["全社合計"] !== undefined) segmentNames.push("全社合計");

  // Period labels: "25/03 2Q" format
  const periodLabels = visible.map((r) => {
    const fy = r.fiscal_year.slice(2).replace("-", "/");
    return `${fy} ${r.quarter}Q`;
  });

  // Helper to find segment data
  const getSeg = (report: SegmentReport, segName: string): SegmentData | undefined =>
    report.segments.find((s) => s.segment_name === segName);

  // Compute simple YoY by matching same quarter from 4 periods ago
  const getYoY = (
    idx: number,
    segName: string,
    field: "revenue" | "operating_profit",
  ): number | null => {
    // Find same quarter in previous year
    const cur = visible[idx];
    const prevIdx = visible.findIndex(
      (r) => r.quarter === cur.quarter && r.fiscal_year < cur.fiscal_year,
    );
    // Take the latest match before current
    let bestIdx = -1;
    for (let i = 0; i < visible.length; i++) {
      if (visible[i].quarter === cur.quarter && visible[i].fiscal_year < cur.fiscal_year) {
        bestIdx = i;
      }
    }
    if (bestIdx < 0) return null;
    const curSeg = getSeg(cur, segName);
    const prevSeg = getSeg(visible[bestIdx], segName);
    const curVal = curSeg?.[field];
    const prevVal = prevSeg?.[field];
    if (curVal == null || prevVal == null || prevVal === 0) return null;
    return ((curVal - prevVal) / Math.abs(prevVal)) * 100;
  };

  const cw = "min-w-[70px] w-[70px]"; // column width
  const headerCw = "min-w-[70px] w-[70px]";

  return (
    <div className="overflow-x-auto">
      {segmentNames.map((segName) => (
        <div key={segName} className="mb-4">
          <div className="text-xs font-bold py-1.5 px-2 bg-muted/50 rounded-t border-b">
            {segName}
          </div>
          <table className="w-full text-[11px] border-collapse tabular-nums">
            <thead>
              <tr>
                <th className="text-left p-1 pl-2 sticky left-0 bg-background w-[60px] text-muted-foreground font-normal"></th>
                {periodLabels.map((p, i) => (
                  <th key={i} className={`text-right p-1 ${headerCw} text-muted-foreground font-normal`}>{p}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {/* Revenue */}
              <tr className="border-b border-dashed">
                <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">売上</td>
                {visible.map((r, i) => {
                  const seg = getSeg(r, segName);
                  return (
                    <td key={i} className={`text-right p-1 ${cw}`}>
                      {fmt(seg?.revenue)}
                    </td>
                  );
                })}
              </tr>
              {/* Revenue YoY */}
              <tr className="border-b">
                <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">前年比</td>
                {visible.map((r, i) => {
                  const yoy = getYoY(i, segName, "revenue");
                  return (
                    <td key={i} className={`text-right p-1 ${cw}`}>
                      <YoY value={yoy} />
                    </td>
                  );
                })}
              </tr>
              {/* Operating Profit */}
              <tr className="border-b border-dashed">
                <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">利益</td>
                {visible.map((r, i) => {
                  const seg = getSeg(r, segName);
                  const val = seg?.operating_profit;
                  return (
                    <td key={i} className={`text-right p-1 ${cw} ${val != null && val < 0 ? "text-red-400" : ""}`}>
                      {fmt(val)}
                    </td>
                  );
                })}
              </tr>
              {/* Profit YoY */}
              <tr className="border-b">
                <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">前年比</td>
                {visible.map((r, i) => {
                  const yoy = getYoY(i, segName, "operating_profit");
                  return (
                    <td key={i} className={`text-right p-1 ${cw}`}>
                      <YoY value={yoy} />
                    </td>
                  );
                })}
              </tr>
              {/* Operating Margin */}
              <tr>
                <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">利益率</td>
                {visible.map((r, i) => {
                  const seg = getSeg(r, segName);
                  return (
                    <td key={i} className={`text-right p-1 ${cw}`}>
                      {fmtMargin(seg?.operating_margin)}
                    </td>
                  );
                })}
              </tr>
            </tbody>
          </table>
        </div>
      ))}
      <p className="text-[10px] text-muted-foreground mt-1">（単位: 百万円）</p>
    </div>
  );
}
