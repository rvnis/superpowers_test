"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { StockSearch } from "@/components/stock-search";
import { api, type Stock } from "@/lib/api";

export default function WatchlistPage() {
  const [stocks, setStocks] = useState<Stock[]>([]);

  const loadWatchlist = () => { api.getWatchlist().then(setStocks); };
  useEffect(loadWatchlist, []);

  const handleRemove = async (stockId: number) => {
    await api.removeFromWatchlist(stockId);
    loadWatchlist();
  };

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">ウォッチリスト管理</h1>
      <div className="mb-6">
        <h2 className="text-lg font-medium mb-2">銘柄を追加</h2>
        <StockSearch onAdd={loadWatchlist} />
      </div>
      <h2 className="text-lg font-medium mb-2">登録済み銘柄</h2>
      {stocks.length === 0 ? (
        <p className="text-muted-foreground">ウォッチリストは空です</p>
      ) : (
        <div className="space-y-2">
          {stocks.map((s) => (
            <Card key={s.id}>
              <CardContent className="flex items-center justify-between py-3">
                <span>{s.code} {s.name}</span>
                <Button size="sm" variant="destructive" onClick={() => handleRemove(s.id)}>削除</Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </main>
  );
}
