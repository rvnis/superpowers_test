"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { CategoryTabs } from "@/components/category-tabs";
import { DisclosureList } from "@/components/disclosure-list";
import { api, type Disclosure } from "@/lib/api";

export default function SearchPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [stockCode, setStockCode] = useState("");
  const [category, setCategory] = useState("");
  const [keyword, setKeyword] = useState("");
  const [results, setResults] = useState<Disclosure[]>([]);
  const [searched, setSearched] = useState(false);

  const handleSearch = async () => {
    const params: Record<string, string> = {};
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (category) params.category = category;
    if (stockCode) params.stock_code = stockCode;
    if (keyword) params.q = keyword;

    const data = await api.getDisclosures(params);
    setResults(data.items);
    setSearched(true);
  };

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">履歴検索</h1>
      <div className="space-y-3 mb-4">
        <div className="flex gap-2 items-center">
          <label className="text-sm w-20">期間</label>
          <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="border rounded px-3 py-1.5 text-sm" />
          <span>〜</span>
          <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="border rounded px-3 py-1.5 text-sm" />
        </div>
        <div className="flex gap-2 items-center">
          <label className="text-sm w-20">銘柄</label>
          <Input placeholder="銘柄コード" value={stockCode} onChange={(e) => setStockCode(e.target.value)} className="max-w-40" />
        </div>
        <div className="flex gap-2 items-center">
          <label className="text-sm w-20">キーワード</label>
          <Input placeholder="フリーワード" value={keyword} onChange={(e) => setKeyword(e.target.value)} />
        </div>
        <CategoryTabs value={category} onChange={setCategory} />
        <Button onClick={handleSearch}>検索</Button>
      </div>
      {searched && (
        results.length === 0 ? (
          <p className="text-muted-foreground">該当する開示はありません</p>
        ) : (
          <DisclosureList disclosures={results} />
        )
      )}
    </main>
  );
}
