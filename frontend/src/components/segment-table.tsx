"use client";

import React, { useState } from "react";
import type { SegmentReport, SegmentData } from "@/lib/api";

/** Format number with locale separators, or "-" if null. */
function fmt(n: number | null | undefined): string {
  if (n === null || n === undefined) return "-";
  return n.toLocaleString();
}

/** Format YoY percentage with sign, colored. */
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
  reports: SegmentReport[];
  maxQuarters?: number;
}

export function SegmentTable({ reports, maxQuarters = 8 }: Props) {
  const [showYoY, setShowYoY] = useState(true);
  const [showMargin, setShowMargin] = useState(true);

  const sorted = [...reports].sort(
    (a, b) => a.fiscal_year.localeCompare(b.fiscal_year) || a.quarter - b.quarter,
  );
  const visible = sorted.slice(-maxQuarters);

  if (visible.length === 0) return <p className="text-muted-foreground text-sm">データがありません</p>;

  // Segments sorted by revenue, 全社合計 last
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

  const periodLabels = visible.map((r) => {
    const fy = r.fiscal_year.slice(2).replace("-", "/");
    return `${fy} ${r.quarter}Q`;
  });

  const getSeg = (report: SegmentReport, segName: string): SegmentData | undefined =>
    report.segments.find((s) => s.segment_name === segName);

  const getYoY = (idx: number, segName: string, field: "revenue" | "operating_profit"): number | null => {
    const cur = visible[idx];
    let bestIdx = -1;
    for (let i = 0; i < visible.length; i++) {
      if (visible[i].quarter === cur.quarter && visible[i].fiscal_year < cur.fiscal_year) {
        bestIdx = i;
      }
    }
    if (bestIdx < 0) return null;
    const curVal = getSeg(cur, segName)?.[field];
    const prevVal = getSeg(visible[bestIdx], segName)?.[field];
    if (curVal == null || prevVal == null || prevVal === 0) return null;
    return ((curVal - prevVal) / Math.abs(prevVal)) * 100;
  };

  const cw = "min-w-[76px] w-[76px]";

  // Detect fiscal year boundaries: true if column i is a new fiscal year vs i-1
  const isYearBoundary = visible.map((r, i) =>
    i > 0 && r.fiscal_year !== visible[i - 1].fiscal_year
  );
  const borderLeft = (i: number) => isYearBoundary[i] ? "border-l-2 border-l-foreground/30" : "";

  return (
    <div>
      {/* Toggle buttons */}
      <div className="flex gap-3 mb-3 text-xs">
        <label className="flex items-center gap-1 cursor-pointer select-none">
          <input type="checkbox" checked={showYoY} onChange={() => setShowYoY(!showYoY)} className="rounded" />
          前年比
        </label>
        <label className="flex items-center gap-1 cursor-pointer select-none">
          <input type="checkbox" checked={showMargin} onChange={() => setShowMargin(!showMargin)} className="rounded" />
          利益率
        </label>
      </div>

      <div className="overflow-x-auto">
        {segmentNames.map((segName) => (
          <div key={segName} className="mb-4">
            <div className="text-xs font-bold py-1.5 px-2 bg-muted/50 rounded-t border-b">
              {segName}
            </div>
            <table className="w-full text-xs border-collapse tabular-nums">
              <thead>
                <tr>
                  <th className="text-left p-1 pl-2 sticky left-0 bg-background w-[56px] text-muted-foreground font-normal"></th>
                  {periodLabels.map((p, i) => (
                    <th key={i} className={`text-right p-1 ${cw} text-muted-foreground font-normal ${borderLeft(i)}`}>{p}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {/* Revenue */}
                <tr className={showYoY ? "border-b border-dashed" : "border-b"}>
                  <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">売上</td>
                  {visible.map((r, i) => (
                    <td key={i} className={`text-right p-1 ${cw} ${borderLeft(i)}`}>{fmt(getSeg(r, segName)?.revenue)}</td>
                  ))}
                </tr>
                {/* Revenue YoY */}
                {showYoY && (
                  <tr className="border-b">
                    <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground/60">前年比</td>
                    {visible.map((_, i) => (
                      <td key={i} className={`text-right p-1 ${cw} ${borderLeft(i)}`}><YoY value={getYoY(i, segName, "revenue")} /></td>
                    ))}
                  </tr>
                )}
                {/* Operating Profit */}
                <tr className={showYoY ? "border-b border-dashed" : "border-b"}>
                  <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">利益</td>
                  {visible.map((r, i) => {
                    const val = getSeg(r, segName)?.operating_profit;
                    return (
                      <td key={i} className={`text-right p-1 ${cw} ${borderLeft(i)} ${val != null && val < 0 ? "text-red-400" : ""}`}>
                        {fmt(val)}
                      </td>
                    );
                  })}
                </tr>
                {/* Profit YoY */}
                {showYoY && (
                  <tr className="border-b">
                    <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground/60">前年比</td>
                    {visible.map((_, i) => (
                      <td key={i} className={`text-right p-1 ${cw} ${borderLeft(i)}`}><YoY value={getYoY(i, segName, "operating_profit")} /></td>
                    ))}
                  </tr>
                )}
                {/* Operating Margin */}
                {showMargin && (
                  <tr>
                    <td className="p-1 pl-2 sticky left-0 bg-background text-muted-foreground">利益率</td>
                    {visible.map((r, i) => (
                      <td key={i} className={`text-right p-1 ${cw} ${borderLeft(i)}`}>{fmtMargin(getSeg(r, segName)?.operating_margin)}</td>
                    ))}
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        ))}
        <p className="text-[10px] text-muted-foreground mt-1">（単位: 百万円）</p>
      </div>
    </div>
  );
}
