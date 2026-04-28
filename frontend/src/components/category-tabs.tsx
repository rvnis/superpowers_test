"use client";

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

const CATEGORIES = [
  { value: "", label: "全て" },
  { value: "決算短信", label: "決算短信" },
  { value: "業績予想", label: "業績予想" },
  { value: "配当", label: "配当" },
  { value: "説明資料", label: "説明資料" },
  { value: "その他", label: "その他" },
];

interface Props {
  value: string;
  onChange: (value: string) => void;
}

export function CategoryTabs({ value, onChange }: Props) {
  return (
    <Tabs value={value} onValueChange={onChange}>
      <TabsList>
        {CATEGORIES.map((cat) => (
          <TabsTrigger key={cat.value} value={cat.value}>
            {cat.label}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  );
}
