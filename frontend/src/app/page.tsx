"use client";

import { useEffect, useState } from "react";
import { api, type Disclosure, type DailyStats as DailyStatsType } from "@/lib/api";
import { CategoryTabs } from "@/components/category-tabs";
import { DailyStats } from "@/components/daily-stats";
import { DisclosureList } from "@/components/disclosure-list";

export default function Home() {
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [category, setCategory] = useState("");
  const [disclosures, setDisclosures] = useState<Disclosure[]>([]);
  const [stats, setStats] = useState<DailyStatsType | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params: Record<string, string> = { date };
    if (category) params.category = category;

    Promise.all([
      api.getDisclosures(params),
      api.getDailyStats(date),
    ]).then(([disclosureData, statsData]) => {
      setDisclosures(disclosureData.items);
      setStats(statsData);
      setLoading(false);
    });
  }, [date, category]);

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">TDNET 適時開示まとめ</h1>
      <div className="flex items-center gap-4 mb-4">
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className="border rounded px-3 py-1.5 text-sm"
        />
      </div>
      {stats && <DailyStats stats={stats.by_category} total={stats.total} />}
      <CategoryTabs value={category} onChange={setCategory} />
      <div className="mt-4">
        {loading ? (
          <p className="text-muted-foreground">読み込み中...</p>
        ) : disclosures.length === 0 ? (
          <p className="text-muted-foreground">該当する開示はありません</p>
        ) : (
          <DisclosureList disclosures={disclosures} />
        )}
      </div>
    </main>
  );
}
