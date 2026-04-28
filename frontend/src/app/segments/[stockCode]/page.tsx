"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import type { SegmentStock, SegmentChartSeries } from "@/lib/api";
import { segmentApi } from "@/lib/api";
import { SegmentTable } from "@/components/segment-table";
import { SegmentCharts } from "@/components/segment-charts";

export default function SegmentDetailPage() {
  const params = useParams<{ stockCode: string }>();
  const stockCode = params.stockCode;

  const [data, setData] = useState<SegmentStock | null>(null);
  const [chartData, setChartData] = useState<SegmentChartSeries | null>(null);
  const [showCumulative, setShowCumulative] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const stock = await segmentApi.getStock(stockCode);
        setData(stock);
      } catch (e) {
        console.error("Failed to load segment data", e);
      }
      setLoading(false);
    };
    load();
  }, [stockCode]);

  useEffect(() => {
    if (!data) return;

    // Fetch chart data for ALL fiscal years and merge
    const years = Array.from(new Set(data.reports.map((r) => r.fiscal_year))).sort();
    const exclude = "調整額,その他";

    Promise.all(years.map((fy) => segmentApi.getChart(stockCode, fy, exclude)))
      .then((results) => {
        // Merge all years into one chart series
        const allSegments = new Set<string>();
        const allRevenue: Record<string, unknown>[] = [];
        const allProfit: Record<string, unknown>[] = [];
        const allMargin: Record<string, unknown>[] = [];

        for (const r of results) {
          r.segments.forEach((s) => allSegments.add(s));
          allRevenue.push(...r.revenue);
          allProfit.push(...r.operating_profit);
          allMargin.push(...r.operating_margin);
        }

        // Take last 8 quarters
        setChartData({
          segments: Array.from(allSegments),
          revenue: allRevenue.slice(-8),
          operating_profit: allProfit.slice(-8),
          operating_margin: allMargin.slice(-8),
        });
      })
      .catch(console.error);
  }, [stockCode, data]);

  if (loading) return <main className="container mx-auto px-4 py-6 max-w-6xl"><p className="text-muted-foreground text-sm">読み込み中...</p></main>;
  if (!data) return null;

  const filteredReports = data.reports.filter((r) => r.is_cumulative === showCumulative);

  return (
    <main className="container mx-auto px-4 py-6 max-w-6xl">
      <Link href="/segments" className="text-xs text-muted-foreground hover:text-foreground mb-3 block">
        ← 一覧に戻る
      </Link>
      <h1 className="text-xl font-bold mb-1">
        <span className="font-mono">{stockCode}</span> {data.stock_name}
      </h1>

      <div className="flex items-center gap-3 my-3">
        <div className="flex gap-0.5 border rounded overflow-hidden text-xs">
          <button
            onClick={() => setShowCumulative(false)}
            className={`px-2.5 py-1 ${!showCumulative ? "bg-foreground text-background" : "bg-background text-foreground"}`}
          >
            四半期
          </button>
          <button
            onClick={() => setShowCumulative(true)}
            className={`px-2.5 py-1 ${showCumulative ? "bg-foreground text-background" : "bg-background text-foreground"}`}
          >
            累計
          </button>
        </div>
      </div>

      <section className="mb-6">
        <SegmentTable reports={filteredReports} maxQuarters={8} />
      </section>

      {chartData && !showCumulative && (
        <section>
          <h2 className="text-sm font-semibold mb-2">チャート</h2>
          <SegmentCharts data={chartData} />
        </section>
      )}
    </main>
  );
}
