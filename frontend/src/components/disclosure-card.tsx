"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { WatchlistBadge } from "./watchlist-badge";
import type { Disclosure } from "@/lib/api";

const CATEGORY_COLORS: Record<string, string> = {
  "決算短信": "bg-blue-100 text-blue-800",
  "業績予想": "bg-orange-100 text-orange-800",
  "配当": "bg-green-100 text-green-800",
  "説明資料": "bg-purple-100 text-purple-800",
  "その他": "bg-gray-100 text-gray-800",
};

interface Props {
  disclosure: Disclosure;
}

export function DisclosureCard({ disclosure }: Props) {
  const [expanded, setExpanded] = useState(false);
  const colorClass = CATEGORY_COLORS[disclosure.category] || CATEGORY_COLORS["その他"];
  const time = new Date(disclosure.disclosed_at).toLocaleTimeString("ja-JP", {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <Card className="cursor-pointer" onClick={() => setExpanded(!expanded)}>
      <CardHeader className="pb-2">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-sm text-muted-foreground">{time}</span>
          <Badge className={colorClass}>{disclosure.category}</Badge>
          {disclosure.stock?.is_watchlist && <WatchlistBadge />}
          <CardTitle className="text-base">{disclosure.title}</CardTitle>
        </div>
        {disclosure.stock && (
          <p className="text-sm text-muted-foreground">
            {disclosure.stock.code} {disclosure.stock.name}
          </p>
        )}
      </CardHeader>
      {expanded && disclosure.summary && (
        <CardContent>
          <div className="text-sm space-y-1 bg-muted p-3 rounded">
            {Object.entries(disclosure.summary).map(([key, value]) => (
              <div key={key} className="flex gap-2">
                <span className="font-medium text-muted-foreground min-w-[120px]">{key}:</span>
                <span>{typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value)}</span>
              </div>
            ))}
          </div>
          {disclosure.pdf_url && (
            <a href={disclosure.pdf_url} target="_blank" rel="noopener noreferrer"
              className="text-sm text-blue-600 underline mt-2 inline-block"
              onClick={(e) => e.stopPropagation()}>
              PDF原文を開く
            </a>
          )}
        </CardContent>
      )}
    </Card>
  );
}
