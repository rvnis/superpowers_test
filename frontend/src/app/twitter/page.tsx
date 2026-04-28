"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { TwitterAccount, TwitterSummary } from "@/lib/api";
import { twitterApi } from "@/lib/api";
import { TwitterSummaryCard } from "@/components/twitter-summary-card";
import { TwitterAccountManager } from "@/components/twitter-account-manager";

export default function TwitterPage() {
  const [accounts, setAccounts] = useState<TwitterAccount[]>([]);
  const [summaries, setSummaries] = useState<TwitterSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [adminToken, setAdminToken] = useState<string | null>(null);
  const [showTokenInput, setShowTokenInput] = useState(false);
  const [tokenInput, setTokenInput] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem("twitter_admin_token");
    if (saved) setAdminToken(saved);
  }, []);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [accs, sums] = await Promise.all([
        twitterApi.getAccounts(),
        twitterApi.getSummaries({ per_page: 50 }),
      ]);
      setAccounts(accs);
      setSummaries(sums.items);
    } catch {
      setError("データの取得に失敗しました。");
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleLogin = () => {
    if (tokenInput.trim()) {
      localStorage.setItem("twitter_admin_token", tokenInput.trim());
      setAdminToken(tokenInput.trim());
      setShowTokenInput(false);
      setTokenInput("");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("twitter_admin_token");
    setAdminToken(null);
  };

  const handleRefresh = async () => {
    if (!adminToken) return;
    setRefreshing(true);
    try {
      const result = await twitterApi.refresh(adminToken);
      alert(`${result.summaries_created}件の新しい要約を生成しました`);
      await fetchData();
    } catch {
      alert("更新に失敗しました");
    }
    setRefreshing(false);
  };

  // Group summaries by account
  const summariesByAccount = new Map<string, TwitterSummary[]>();
  for (const s of summaries) {
    const key = s.account.username;
    if (!summariesByAccount.has(key)) summariesByAccount.set(key, []);
    summariesByAccount.get(key)!.push(s);
  }

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">Twitter 要約</h1>
        <div className="flex items-center gap-2">
          {adminToken ? (
            <>
              <button
                onClick={handleRefresh}
                disabled={refreshing}
                className="border rounded px-3 py-1.5 text-sm bg-background text-foreground hover:bg-muted transition-colors disabled:opacity-50"
              >
                {refreshing ? "更新中..." : "今すぐ更新"}
              </button>
              <button
                onClick={handleLogout}
                className="text-xs text-muted-foreground hover:text-foreground"
              >
                管理終了
              </button>
            </>
          ) : (
            <button
              onClick={() => setShowTokenInput(true)}
              className="text-xs text-muted-foreground hover:text-foreground"
            >
              管理
            </button>
          )}
        </div>
      </div>

      {showTokenInput && (
        <div className="mb-4 flex gap-2">
          <input
            type="password"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="管理トークンを入力"
            className="border rounded px-3 py-1.5 text-sm bg-background text-foreground flex-1"
            onKeyDown={(e) => e.key === "Enter" && handleLogin()}
          />
          <button onClick={handleLogin} className="border rounded px-3 py-1.5 text-sm">OK</button>
          <button onClick={() => setShowTokenInput(false)} className="text-sm text-muted-foreground">取消</button>
        </div>
      )}

      {error && (
        <div className="mb-4 rounded border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      <TwitterAccountManager accounts={accounts} adminToken={adminToken} onUpdate={fetchData} />

      {loading ? (
        <p className="text-muted-foreground">読み込み中...</p>
      ) : summaries.length === 0 ? (
        <p className="text-muted-foreground">まだ要約がありません。アカウントを追加して「今すぐ更新」を押してください。</p>
      ) : (
        Array.from(summariesByAccount.entries()).map(([username, acctSummaries]) => (
          <div key={username} className="mb-6">
            <Link
              href={`/twitter/${username}`}
              className="text-lg font-semibold mb-2 block hover:underline"
            >
              @{username}
              <span className="text-sm text-muted-foreground font-normal ml-2">
                ({acctSummaries[0]?.account.display_name})
              </span>
            </Link>
            <TwitterSummaryCard summary={acctSummaries[0]} />
            {acctSummaries.length > 1 && (
              <Link
                href={`/twitter/${username}`}
                className="text-xs text-muted-foreground hover:text-foreground"
              >
                過去の要約を見る →
              </Link>
            )}
          </div>
        ))
      )}
    </main>
  );
}
