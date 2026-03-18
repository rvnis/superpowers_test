# Claude Code + Superpowers DevContainer テンプレート

## 概要

Claude Code と Superpowers プラグインが使える DevContainer テンプレートです。
各プロジェクトの `.devcontainer/` にコピーして使います。

## ファイル構成

```
.devcontainer/
├── devcontainer.json    # DevContainer設定（メイン）
├── setup-claude.sh      # Superpowers初回セットアップスクリプト
└── README.md            # このファイル
```

## 新しいプロジェクトでの使い方

### 1. テンプレートをコピー

```bash
# プロジェクトルートで
mkdir -p .devcontainer
cp /path/to/template/devcontainer.json .devcontainer/
cp /path/to/template/setup-claude.sh .devcontainer/
```

### 2. devcontainer.json をカスタマイズ

最低限 `name` を変更してください。

```jsonc
"name": "your-project-name",
```

プロジェクトに応じて以下も変更：

| 項目 | 説明 | 例 |
|------|------|-----|
| `features` | 言語・ツール | Go, Rust, Java等を追加 |
| `postCreateCommand` | 依存インストール | `npm install`, `pip install -r requirements.txt` |
| `forwardPorts` | 開発サーバーポート | `[3000, 8000, 5432]` |

### 3. DevContainerを起動

VS Codeで「Reopen in Container」、または：

```bash
devcontainer up --workspace-folder .
devcontainer exec --workspace-folder . bash
```

### 4. 初回セットアップ（コンテナ内で1回だけ）

```bash
# まずClaude Codeにログイン
claude
# → ブラウザでログイン → exit

# セットアップスクリプト実行
bash .devcontainer/setup-claude.sh
```

これで Superpowers + 公式プラグイン（commit-commands, pr-review-toolkit, security-guidance）がインストールされます。

### 5. 開発開始

```bash
# 通常モード（権限確認あり）
claude

# 自律モード（DevContainer内なので安全）
claude --dangerously-skip-permissions
```

## プロジェクト別の設定例

### stockNote（Node.js + Python）

```jsonc
{
  "name": "stockNote",
  "postCreateCommand": "npm install",
  "forwardPorts": [3000]
}
```

### Quant-JP（React + FastAPI + PostgreSQL）

```jsonc
{
  "name": "quant-jp",
  "postCreateCommand": "cd frontend && npm install && cd ../backend && pip install -r requirements.txt",
  "forwardPorts": [3000, 8000, 5432]
}
```

docker-compose.yml でDBを追加する場合は、devcontainer.jsonを以下のように変更：

```jsonc
{
  "name": "quant-jp",
  "dockerComposeFile": "docker-compose.yml",
  "service": "app",
  "workspaceFolder": "/workspaces/quant-jp",
  // ... 他の設定はそのまま
}
```

### MeigaraNote（Python中心）

```jsonc
{
  "name": "meigara-note",
  "features": {
    "ghcr.io/devcontainers/features/python:1": { "version": "3.11" },
    "ghcr.io/anthropics/devcontainer-features/claude-code:1.0": {}
  },
  "postCreateCommand": "pip install -r requirements.txt"
}
```

## Remote Control（スマホ操作）

```bash
# Claude Code内で
/rc

# QRコードが表示される → スマホのClaudeアプリでスキャン
# 以降スマホから監視・操作可能
```

## Agent Teams（実験的機能）

devcontainer.json の `containerEnv` で以下のコメントを外す：

```jsonc
"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"
```

## 認証について

- 認証情報は `claude-code-config-${devcontainerId}` という名前付きvolumeに保存
- `${devcontainerId}` はプロジェクト（ワークスペースフォルダ）ごとに異なる一意のID
- コンテナをリビルドしても認証は維持される
- `docker volume rm` すると再ログインが必要

## トラブルシューティング

### Superpowersが起動しない

```bash
# プラグインの状態確認（Claude Code内で）
/plugin

# 再インストール
/plugin uninstall superpowers
/plugin install superpowers@superpowers-marketplace --scope user
/reload-plugins
```

### 認証が毎回要求される

mountsの設定を確認してください。named volumeが正しく設定されていれば、
コンテナリビルド後も認証は維持されます。

### --dangerously-skip-permissions でも権限確認が出る

初回起動時のBypass Permissionsの確認ダイアログで「Yes, I accept」を選択してください。
一度承認すれば以降は出なくなります。
