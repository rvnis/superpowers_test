interface Props {
  stats: Record<string, number>;
  total: number;
}

export function DailyStats({ stats, total }: Props) {
  return (
    <div className="flex items-center gap-4 text-sm text-muted-foreground py-2">
      <span className="font-medium">計 {total}件</span>
      {Object.entries(stats).map(([cat, count]) => (
        <span key={cat}>{cat}: {count}件</span>
      ))}
    </div>
  );
}
