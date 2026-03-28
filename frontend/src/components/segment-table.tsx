// frontend/src/components/segment-table.tsx
"use client";

import React from "react";
import type { SegmentReport } from "@/lib/api";

/** Format a number with locale separators, or "-" if null. */
function fmt(n: number | null): string {
  if (n === null || n === undefined) return "-";
  return n.toLocaleString();
}

/** Format a percentage with sign prefix, or "-" if null. */
function fmtPct(n: number | null): string {
  if (n === null || n === undefined) return "-";
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toFixed(1)}%`;
}

/** Format an operating margin percentage, or "-" if null. */
function fmtMargin(n: number | null): string {
  if (n === null || n === undefined) return "-";
  return `${n.toFixed(1)}%`;
}

interface Props {
  reports: SegmentReport[];
}

/** Horizontally scrollable table showing segment × quarter matrix. */
export function SegmentTable({ reports }: Props) {
  if (reports.length === 0) return <p className="text-muted-foreground">データがありません</p>;

  // Collect all unique segment names preserving order of first appearance
  const segmentNames = Array.from(
    new Set(reports.flatMap((r) => r.segments.map((s) => s.segment_name)))
  );

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm border-collapse">
        <thead>
          <tr className="border-b">
            <th className="text-left p-2 sticky left-0 bg-background">セグメント</th>
            {reports.map((r) => (
              <th key={`${r.quarter}-${r.is_cumulative}`} className="text-right p-2 min-w-[120px]" colSpan={3}>
                {r.period_label}
              </th>
            ))}
          </tr>
          <tr className="border-b text-xs text-muted-foreground">
            <th className="text-left p-2 sticky left-0 bg-background"></th>
            {reports.map((r) => (
              <React.Fragment key={`h-${r.quarter}-${r.is_cumulative}`}>
                <th className="text-right p-2">売上</th>
                <th className="text-right p-2">営業利益</th>
                <th className="text-right p-2">利益率</th>
              </React.Fragment>
            ))}
          </tr>
        </thead>
        <tbody>
          {segmentNames.map((segName) => (
            <tr key={segName} className="border-b hover:bg-muted/50">
              <td className="p-2 font-medium sticky left-0 bg-background whitespace-nowrap">{segName}</td>
              {reports.map((r) => {
                const seg = r.segments.find((s) => s.segment_name === segName);
                return (
                  <React.Fragment key={`${r.quarter}-${r.is_cumulative}-${segName}`}>
                    <td className="text-right p-2 tabular-nums">
                      {fmt(seg?.revenue ?? null)}
                      {seg?.revenue_yoy != null && (
                        <div className={`text-xs ${seg.revenue_yoy >= 0 ? "text-green-500" : "text-red-500"}`}>
                          {fmtPct(seg.revenue_yoy)}
                        </div>
                      )}
                    </td>
                    <td className="text-right p-2 tabular-nums">
                      {fmt(seg?.operating_profit ?? null)}
                      {seg?.operating_profit_yoy != null && (
                        <div className={`text-xs ${seg.operating_profit_yoy >= 0 ? "text-green-500" : "text-red-500"}`}>
                          {fmtPct(seg.operating_profit_yoy)}
                        </div>
                      )}
                    </td>
                    <td className="text-right p-2 tabular-nums">{fmtMargin(seg?.operating_margin ?? null)}</td>
                  </React.Fragment>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
