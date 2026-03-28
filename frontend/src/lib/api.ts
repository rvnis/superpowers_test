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

// --- Twitter types ---

export interface TwitterAccount {
  id: number;
  username: string;
  display_name: string;
  is_active: boolean;
  created_at: string;
}

export interface TwitterTweet {
  id: number;
  tweet_id: string;
  text: string;
  like_count: number;
  retweet_count: number;
  reply_count: number;
  view_count: number;
  tweeted_at: string;
}

export interface TwitterSummary {
  id: number;
  account: TwitterAccount;
  period_start: string;
  period_end: string;
  tweet_count: number;
  summary_text: string;
  created_at: string;
}

export interface TwitterSummaryDetail extends TwitterSummary {
  tweets: TwitterTweet[];
}

export interface TwitterSummaryList {
  items: TwitterSummary[];
  total: number;
}

function adminHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const twitterApi = {
  getAccounts: () => fetchApi<TwitterAccount[]>("/api/twitter/accounts"),

  addAccount: (username: string, token: string) =>
    fetchApi<TwitterAccount>("/api/twitter/accounts", {
      method: "POST",
      body: JSON.stringify({ username }),
      headers: adminHeaders(token),
    }),

  deleteAccount: (id: number, token: string) =>
    fetchApi<{ ok: boolean }>(`/api/twitter/accounts/${id}`, {
      method: "DELETE",
      headers: adminHeaders(token),
    }),

  getSummaries: (params: { account_id?: number; page?: number; per_page?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.account_id) qs.set("account_id", String(params.account_id));
    if (params.page) qs.set("page", String(params.page));
    if (params.per_page) qs.set("per_page", String(params.per_page));
    return fetchApi<TwitterSummaryList>(`/api/twitter/summaries?${qs}`);
  },

  getSummary: (id: number) =>
    fetchApi<TwitterSummaryDetail>(`/api/twitter/summaries/${id}`),

  refresh: (token: string, accountId?: number) => {
    const qs = accountId ? `?account_id=${accountId}` : "";
    return fetchApi<{ accounts_processed: number; new_tweets: number; summaries_created: number }>(
      `/api/twitter/summaries/refresh${qs}`,
      { method: "POST", headers: adminHeaders(token) },
    );
  },
};

// --- Segment types ---

export interface SegmentData {
  segment_name: string;
  revenue: number | null;
  operating_profit: number | null;
  revenue_yoy: number | null;
  operating_profit_yoy: number | null;
  operating_margin: number | null;
}

export interface SegmentReport {
  fiscal_year: string;
  quarter: number;
  is_cumulative: boolean;
  period_label: string;
  segments: SegmentData[];
}

export interface SegmentStock {
  stock_code: string;
  stock_name: string;
  reports: SegmentReport[];
}

export interface SegmentStockListItem {
  stock_code: string;
  stock_name: string;
  latest_quarter: string;
}

export interface SegmentChartSeries {
  segments: string[];
  revenue: Record<string, unknown>[];
  operating_profit: Record<string, unknown>[];
  operating_margin: Record<string, unknown>[];
}

export const segmentApi = {
  getStocks: () => fetchApi<SegmentStockListItem[]>("/api/segments/stocks"),

  getStock: (stockCode: string, params: { fiscal_year?: string; is_cumulative?: boolean } = {}) => {
    const qs = new URLSearchParams();
    if (params.fiscal_year) qs.set("fiscal_year", params.fiscal_year);
    if (params.is_cumulative !== undefined) qs.set("is_cumulative", String(params.is_cumulative));
    return fetchApi<SegmentStock>(`/api/segments/${stockCode}?${qs}`);
  },

  getQuarterly: (stockCode: string, fiscalYear?: string) => {
    const qs = fiscalYear ? `?fiscal_year=${fiscalYear}` : "";
    return fetchApi<SegmentStock>(`/api/segments/${stockCode}/quarterly${qs}`);
  },

  getChart: (stockCode: string, fiscalYear: string, excludeSegments?: string) => {
    const qs = new URLSearchParams({ fiscal_year: fiscalYear });
    if (excludeSegments) qs.set("exclude_segments", excludeSegments);
    return fetchApi<SegmentChartSeries>(`/api/segments/${stockCode}/chart?${qs}`);
  },
};
