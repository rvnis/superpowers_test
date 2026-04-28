// frontend/src/app/segments/page.tsx
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { SegmentStockListItem } from "@/lib/api";
import { segmentApi } from "@/lib/api";

/** Page listing all stocks that have segment data. */
export default function SegmentsPage() {
  const [stocks, setStocks] = useState<SegmentStockListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    segmentApi.getStocks().then(setStocks).finally(() => setLoading(false));
  }, []);

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">セグメント分析</h1>
      {loading ? (
        <p className="text-muted-foreground">読み込み中...</p>
      ) : stocks.length === 0 ? (
        <p className="text-muted-foreground">セグメントデータがありません。CLIからデータをインポートしてください。</p>
      ) : (
        <div className="grid gap-3">
          {stocks.map((s) => (
            <Link
              key={s.stock_code}
              href={`/segments/${s.stock_code}`}
              className="border rounded-lg p-4 hover:bg-muted/50 transition-colors block"
            >
              <div className="flex items-center justify-between">
                <div>
                  <span className="font-mono font-bold">{s.stock_code}</span>
                  <span className="ml-2">{s.stock_name}</span>
                </div>
                <span className="text-sm text-muted-foreground">{s.latest_quarter}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </main>
  );
}
