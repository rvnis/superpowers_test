"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { api, type Stock } from "@/lib/api";

interface Props {
  onAdd: () => void;
}

export function StockSearch({ onAdd }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Stock[]>([]);

  const handleSearch = async () => {
    if (query.length < 1) return;
    const stocks = await api.searchStocks(query);
    setResults(stocks);
  };

  const handleAdd = async (code: string) => {
    await api.addToWatchlist(code);
    setResults([]);
    setQuery("");
    onAdd();
  };

  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <Input
          placeholder="銘柄コード or 銘柄名"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSearch()}
        />
        <Button onClick={handleSearch}>検索</Button>
      </div>
      {results.length > 0 && (
        <div className="border rounded p-2 space-y-1">
          {results.map((s) => (
            <div key={s.id} className="flex items-center justify-between py-1">
              <span className="text-sm">{s.code} {s.name}</span>
              <Button size="sm" variant="outline" onClick={() => handleAdd(s.code)}>追加</Button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
