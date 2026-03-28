// frontend/src/app/segments/[stockCode]/page.tsx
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
  const [fiscalYear, setFiscalYear] = useState<string>("");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const stock = await segmentApi.getStock(stockCode);
        setData(stock);
        // Get unique fiscal years
        const years = Array.from(new Set(stock.reports.map((r) => r.fiscal_year)));
        const latestYear = years.sort().reverse()[0] || "";
        setFiscalYear(latestYear);
      } catch (e) {
        console.error("Failed to load segment data", e);
      }
      setLoading(false);
    };
    load();
  }, [stockCode]);

  useEffect(() => {
    if (!fiscalYear) return;
    segmentApi.getChart(stockCode, fiscalYear, "調整額").then(setChartData).catch(console.error);
  }, [stockCode, fiscalYear]);

  if (loading) return <main className="container mx-auto px-4 py-6 max-w-4xl"><p className="text-muted-foreground">読み込み中...</p></main>;
  if (!data) return null;

  const fiscalYears = Array.from(new Set(data.reports.map((r) => r.fiscal_year))).sort().reverse();
  const filteredReports = data.reports.filter(
    (r) => r.fiscal_year === fiscalYear && r.is_cumulative === showCumulative
  );

  return (
    <main className="container mx-auto px-4 py-6 max-w-5xl">
      <Link href="/segments" className="text-sm text-muted-foreground hover:text-foreground mb-4 block">
        ← 一覧に戻る
      </Link>
      <h1 className="text-2xl font-bold mb-1">
        <span className="font-mono">{stockCode}</span> {data.stock_name}
      </h1>

      <div className="flex items-center gap-4 my-4 flex-wrap">
        <select
          value={fiscalYear}
          onChange={(e) => setFiscalYear(e.target.value)}
          className="border rounded px-3 py-1.5 text-sm bg-background text-foreground"
        >
          {fiscalYears.map((fy) => (
            <option key={fy} value={fy}>{fy.replace("-", "年")}月期</option>
          ))}
        </select>

        <div className="flex gap-1 border rounded overflow-hidden">
          <button
            onClick={() => setShowCumulative(false)}
            className={`px-3 py-1.5 text-sm ${!showCumulative ? "bg-foreground text-background" : "bg-background text-foreground"}`}
          >
            四半期
          </button>
          <button
            onClick={() => setShowCumulative(true)}
            className={`px-3 py-1.5 text-sm ${showCumulative ? "bg-foreground text-background" : "bg-background text-foreground"}`}
          >
            累計
          </button>
        </div>
      </div>

      <section className="mb-8">
        <h2 className="text-lg font-semibold mb-2">データテーブル</h2>
        <SegmentTable reports={filteredReports} />
      </section>

      {chartData && !showCumulative && (
        <section>
          <h2 className="text-lg font-semibold mb-2">チャート</h2>
          <SegmentCharts data={chartData} />
        </section>
      )}
    </main>
  );
}
