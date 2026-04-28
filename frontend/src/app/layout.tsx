import type { Metadata } from "next";
import { Inter } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "TDNET適時開示まとめ",
  description: "TDNETの適時開示情報を自動取得・分類・要約",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja" className="dark" suppressHydrationWarning>
      <body className={inter.className}>
        <nav className="border-b bg-background px-4 py-3 sticky top-0 z-10 shadow-sm">
          <div className="container mx-auto max-w-4xl flex items-center gap-6 text-sm">
            <Link href="/" className="font-bold text-foreground text-base tracking-tight">TDNET まとめ</Link>
            <Link href="/watchlist" className="text-muted-foreground hover:text-foreground transition-colors">ウォッチリスト</Link>
            <Link href="/search" className="text-muted-foreground hover:text-foreground transition-colors">履歴検索</Link>
            <Link href="/twitter" className="text-muted-foreground hover:text-foreground transition-colors">Twitter要約</Link>
            <Link href="/segments" className="text-muted-foreground hover:text-foreground transition-colors">セグメント分析</Link>
          </div>
        </nav>
        {children}
      </body>
    </html>
  );
}
