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
  const [error, setError] = useState<string | null>(null);

  const fetchData = async (currentDate: string, currentCategory: string) => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = { date: currentDate };
      if (currentCategory) params.category = currentCategory;
      const [disclosureData, statsData] = await Promise.all([
        api.getDisclosures(params),
        api.getDailyStats(currentDate),
      ]);
      setDisclosures(disclosureData.items);
      setStats(statsData);
    } catch (e) {
      setError("データの取得に失敗しました。バックエンドが起動しているか確認してください。");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData(date, category);
  }, [date, category]);

  const handleExtractAll = async () => {
    setLoading(true);
    try {
      const result = await api.extractAllPdfs(date);
      alert(`${result.extracted}件のPDFテキストを取得しました (エラー: ${result.errors}件, 残り: ${result.remaining}件)`);
    } catch {}
    await fetchData(date, category);
  };

  const handleRefresh = async () => {
    setLoading(true);
    setError(null);
    try {
      await fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/scrape/trigger`, { method: "POST" });
    } catch {}
    // Re-fetch data after triggering scrape
    try {
      const params: Record<string, string> = { date };
      if (category) params.category = category;
      const [disclosureData, statsData] = await Promise.all([
        api.getDisclosures(params),
        api.getDailyStats(date),
      ]);
      setDisclosures(disclosureData.items);
      setStats(statsData);
    } catch (e) {
      setError("データの取得に失敗しました。バックエンドが起動しているか確認してください。");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">TDNET 適時開示まとめ</h1>
      <div className="flex items-center gap-4 mb-4">
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className="border rounded px-3 py-1.5 text-sm bg-background text-foreground"
        />
        <button
          onClick={handleRefresh}
          disabled={loading}
          className="border rounded px-3 py-1.5 text-sm bg-background text-foreground hover:bg-muted transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          データ更新
        </button>
        <button
          onClick={handleExtractAll}
          disabled={loading}
          className="border rounded px-3 py-1.5 text-sm bg-background text-foreground hover:bg-muted transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          PDF一括取得
        </button>
      </div>
      {error && (
        <div className="mb-4 rounded border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {stats && <DailyStats stats={stats.by_category} total={stats.total} />}
      <CategoryTabs value={category} onChange={setCategory} />
      <div className="mt-4">
        {loading ? (
          <div className="flex items-center gap-2 text-muted-foreground">
            <svg
              className="animate-spin h-4 w-4"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
            </svg>
            <span>読み込み中...</span>
          </div>
        ) : disclosures.length === 0 ? (
          <p className="text-muted-foreground">該当する開示はありません</p>
        ) : (
          <DisclosureList disclosures={disclosures} />
        )}
      </div>
    </main>
  );
}
