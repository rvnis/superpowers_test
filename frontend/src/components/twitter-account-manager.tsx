"use client";

import { useState } from "react";
import type { TwitterAccount } from "@/lib/api";
import { twitterApi } from "@/lib/api";

interface Props {
  accounts: TwitterAccount[];
  adminToken: string | null;
  onUpdate: () => void;
}

export function TwitterAccountManager({ accounts, adminToken, onUpdate }: Props) {
  const [username, setUsername] = useState("");
  const [adding, setAdding] = useState(false);

  const handleAdd = async () => {
    if (!username.trim() || !adminToken) return;
    setAdding(true);
    try {
      await twitterApi.addAccount(username.trim().replace(/^@/, ""), adminToken);
      setUsername("");
      onUpdate();
    } catch (e) {
      console.error("Failed to add account", e);
      alert("アカウントの追加に失敗しました");
    }
    setAdding(false);
  };

  const handleDelete = async (id: number) => {
    if (!adminToken || !confirm("このアカウントの監視を停止しますか？")) return;
    try {
      await twitterApi.deleteAccount(id, adminToken);
      onUpdate();
    } catch (e) {
      console.error("Failed to delete account", e);
      alert("削除に失敗しました");
    }
  };

  return (
    <div className="mb-6">
      <div className="flex flex-wrap gap-2 mb-3">
        {accounts.map((a) => (
          <div key={a.id} className="flex items-center gap-1 border rounded-full px-3 py-1 text-sm">
            <span>@{a.username}</span>
            {adminToken && (
              <button
                onClick={() => handleDelete(a.id)}
                className="text-muted-foreground hover:text-red-500 ml-1"
                title="監視停止"
              >
                ×
              </button>
            )}
          </div>
        ))}
      </div>
      {adminToken && (
        <div className="flex gap-2">
          <input
            type="text"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="ユーザー名を入力 (例: paurooteri)"
            className="border rounded px-3 py-1.5 text-sm bg-background text-foreground flex-1"
            onKeyDown={(e) => e.key === "Enter" && handleAdd()}
          />
          <button
            onClick={handleAdd}
            disabled={adding || !username.trim()}
            className="border rounded px-3 py-1.5 text-sm bg-background text-foreground hover:bg-muted transition-colors disabled:opacity-50"
          >
            追加
          </button>
        </div>
      )}
    </div>
  );
}
