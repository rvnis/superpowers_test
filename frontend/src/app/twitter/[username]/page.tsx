"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import type { TwitterAccount, TwitterSummary } from "@/lib/api";
import { twitterApi } from "@/lib/api";
import { TwitterSummaryCard } from "@/components/twitter-summary-card";

export default function TwitterAccountPage() {
  const params = useParams<{ username: string }>();
  const username = params.username;

  const [accounts, setAccounts] = useState<TwitterAccount[]>([]);
  const [summaries, setSummaries] = useState<TwitterSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const perPage = 20;

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const accs = await twitterApi.getAccounts();
        setAccounts(accs);
        const account = accs.find((a) => a.username === username);
        if (account) {
          const data = await twitterApi.getSummaries({
            account_id: account.id,
            page,
            per_page: perPage,
          });
          setSummaries(data.items);
          setTotal(data.total);
        }
      } catch (e) {
        console.error("Failed to load account data", e);
      }
      setLoading(false);
    };
    load();
  }, [username, page]);

  const account = accounts.find((a) => a.username === username);
  const totalPages = Math.ceil(total / perPage);

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <Link href="/twitter" className="text-sm text-muted-foreground hover:text-foreground mb-4 block">
        ← 一覧に戻る
      </Link>
      <h1 className="text-2xl font-bold mb-1">@{username}</h1>
      {account && (
        <p className="text-muted-foreground text-sm mb-4">{account.display_name}</p>
      )}

      {loading ? (
        <p className="text-muted-foreground">読み込み中...</p>
      ) : summaries.length === 0 ? (
        <p className="text-muted-foreground">このアカウントの要約はまだありません。</p>
      ) : (
        <>
          {summaries.map((s) => (
            <TwitterSummaryCard key={s.id} summary={s} />
          ))}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-4 mt-4">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="text-sm text-muted-foreground hover:text-foreground disabled:opacity-50"
              >
                ← 前へ
              </button>
              <span className="text-sm text-muted-foreground">{page} / {totalPages}</span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="text-sm text-muted-foreground hover:text-foreground disabled:opacity-50"
              >
                次へ →
              </button>
            </div>
          )}
        </>
      )}
    </main>
  );
}
