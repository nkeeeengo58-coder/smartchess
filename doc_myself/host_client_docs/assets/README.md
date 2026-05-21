# Mermaid assets

This folder contains Mermaid source files (.mmd) used to produce class and flow diagrams for `host_client` documentation.

Render locally (PowerShell):

```powershell
# from repository root
powershell -ExecutionPolicy Bypass -File .\doc_myself\host_client_docs\assets\render_mermaid.ps1
```

Render locally (Unix / WSL / Git Bash):

```bash
# ensure Node.js installed
npm install -g @mermaid-js/mermaid-cli
mkdir -p doc_myself/host_client_docs/assets/svg
for f in doc_myself/host_client_docs/assets/*.mmd; do
  npx --yes mmdc -i "$f" -o "${f%.mmd}.svg" || echo "failed $f"
done
```

CI integration:
- A GitHub Actions workflow `.github/workflows/render-mermaid.yml` is included. It runs on push to any `.mmd` path and uploads rendered SVGs as an artifact named `mermaid-svgs`.

Embedding images in Markdown:
- After rendering, files like `client_class.svg` will appear next to `client_class.mmd`. In Markdown you can reference them relative to the doc file, for example:

```markdown
![Client class](assets/client_class.svg)
```
# host_client_docs/assets

このフォルダには Mermaid ソース（.mmd）を格納しています。CI 環境やローカルで図を画像にレンダリングするには `mermaid-cli`（mmdc）が便利です。

推奨レンダリング手順（PowerShell / Windows 環境）

1. Node + npm がインストールされていることを確認してください。
2. mermaid-cli をインストールします（グローバル推奨）:

```powershell
npm install -g @mermaid-js/mermaid-cli
```

3. 各 .mmd を SVG/PNG にレンダリングします。例:

```powershell
mmdc -i mock_server_class.mmd -o mock_server_class.svg
mmdc -i mock_server_flow.mmd -o mock_server_flow.svg
```

4. 生成した SVG/PNG をこのフォルダに置き、Markdown 側で参照してください（例: `![](assets/mock_server_class.svg)`)。

注意:
- CI 上で自動レンダリングするなら、ワークフローで Node をセットアップして `npm install -g @mermaid-js/mermaid-cli` を実行し、上記コマンドを走らせてアーティファクトとして添付するのが簡単です。
- 環境によっては mermaid-cli の依存で Puppeteer/Chromium をダウンロードするため、ネットワーク制限に注意してください。