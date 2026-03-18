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
    <html lang="ja">
      <body className={inter.className}>
        <nav className="border-b px-4 py-3">
          <div className="container mx-auto max-w-4xl flex gap-6 text-sm">
            <Link href="/" className="font-bold">TDNET まとめ</Link>
            <Link href="/watchlist" className="text-muted-foreground hover:text-foreground">ウォッチリスト</Link>
            <Link href="/search" className="text-muted-foreground hover:text-foreground">履歴検索</Link>
          </div>
        </nav>
        {children}
      </body>
    </html>
  );
}
