"use client";

import { useState } from "react";
import type { TwitterSummary, TwitterSummaryDetail } from "@/lib/api";
import { twitterApi } from "@/lib/api";

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString("ja-JP", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function TwitterSummaryCard({ summary }: { summary: TwitterSummary }) {
  const [expanded, setExpanded] = useState(false);
  const [detail, setDetail] = useState<TwitterSummaryDetail | null>(null);
  const [loading, setLoading] = useState(false);

  const handleExpand = async () => {
    if (expanded) {
      setExpanded(false);
      return;
    }
    if (!detail) {
      setLoading(true);
      try {
        const data = await twitterApi.getSummary(summary.id);
        setDetail(data);
      } catch (e) {
        console.error("Failed to load summary detail", e);
      }
      setLoading(false);
    }
    setExpanded(true);
  };

  return (
    <div className="border rounded-lg p-4 mb-3">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-muted-foreground">
          {formatDate(summary.period_start)} 〜 {formatDate(summary.period_end)} / {summary.tweet_count}件
        </span>
      </div>
      <div className="text-sm whitespace-pre-wrap mb-2">{summary.summary_text}</div>
      <button
        onClick={handleExpand}
        className="text-xs text-muted-foreground hover:text-foreground transition-colors"
      >
        {loading ? "読み込み中..." : expanded ? "ツイートを閉じる ▲" : "元ツイートを見る ▼"}
      </button>
      {expanded && detail && (
        <div className="mt-3 space-y-2 border-t pt-3">
          {detail.tweets.map((tweet) => (
            <div key={tweet.tweet_id} className="text-xs p-2 bg-muted/50 rounded">
              <div className="text-muted-foreground mb-1">
                {formatDate(tweet.tweeted_at)} | ♥{tweet.like_count} RT{tweet.retweet_count}
              </div>
              <div className="whitespace-pre-wrap">{tweet.text}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
