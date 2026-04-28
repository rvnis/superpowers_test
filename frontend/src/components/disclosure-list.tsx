import { DisclosureCard } from "./disclosure-card";
import type { Disclosure } from "@/lib/api";

interface Props {
  disclosures: Disclosure[];
}

export function DisclosureList({ disclosures }: Props) {
  const grouped = new Map<string, Disclosure[]>();
  for (const d of disclosures) {
    const key = d.stock?.code || "unknown";
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key)!.push(d);
  }

  const entries = [...grouped.entries()].sort((a, b) => {
    const aWatch = a[1][0]?.stock?.is_watchlist ? 0 : 1;
    const bWatch = b[1][0]?.stock?.is_watchlist ? 0 : 1;
    return aWatch - bWatch;
  });

  return (
    <div className="space-y-4">
      {entries.map(([code, items]) => (
        <div key={code}>
          <h3 className="text-sm font-medium text-muted-foreground mb-2">
            {items[0]?.stock?.code} {items[0]?.stock?.name}
          </h3>
          <div className="space-y-2">
            {items.map((d) => (
              <DisclosureCard key={d.id} disclosure={d} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
