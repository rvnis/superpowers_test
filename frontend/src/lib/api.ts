const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options?.headers },
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export interface Stock {
  id: number;
  code: string;
  name: string;
  is_watchlist: boolean;
}

export interface Disclosure {
  id: number;
  tdnet_doc_id: string | null;
  stock: Stock | null;
  title: string;
  category: string;
  pdf_url: string | null;
  pdf_text: string | null;
  summary: Record<string, unknown> | null;
  disclosed_at: string;
}

export interface DisclosureList {
  items: Disclosure[];
  total: number;
}

export interface DailyStats {
  date: string;
  total: number;
  by_category: Record<string, number>;
}

export const api = {
  getDisclosures: (params: Record<string, string>) => {
    const qs = new URLSearchParams(params).toString();
    return fetchApi<DisclosureList>(`/api/disclosures?${qs}`);
  },
  getDisclosure: (id: number) => fetchApi<Disclosure>(`/api/disclosures/${id}`),
  getDailyStats: (date?: string) => {
    const qs = date ? `?date=${date}` : "";
    return fetchApi<DailyStats>(`/api/stats/daily${qs}`);
  },
  getWatchlist: () => fetchApi<Stock[]>("/api/watchlist"),
  addToWatchlist: (stockCode: string) =>
    fetchApi<Stock>("/api/watchlist", {
      method: "POST",
      body: JSON.stringify({ stock_code: stockCode }),
    }),
  removeFromWatchlist: (stockId: number) =>
    fetchApi<void>(`/api/watchlist/${stockId}`, { method: "DELETE" }),
  searchStocks: (q: string) => fetchApi<Stock[]>(`/api/stocks/search?q=${q}`),
  extractPdfText: (id: number) =>
    fetchApi<{ id: number; pdf_text: string; cached: boolean }>(
      `/api/disclosures/${id}/extract-pdf`,
      { method: "POST" }
    ),
  extractAllPdfs: (date?: string) => {
    const qs = date ? `?date=${date}` : "";
    return fetchApi<{ extracted: number; errors: number; remaining: number }>(
      `/api/disclosures/extract-all${qs}`,
      { method: "POST" }
    );
  },
};
