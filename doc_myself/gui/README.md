GUI docs
========

This folder contains auto-generated documentation for `gui/` Python files.

What is generated
- `*.md` — per-Python-file Markdown containing an auto-generated API block
  (between <!-- AUTO-API-START:... --> and <!-- AUTO-API-END:... -->).
- `assets/*_class.mmd` — Mermaid class diagrams for classes found in the
  corresponding Python modules.

Render locally
- To render Mermaid `.mmd` files to SVG locally you need Node.js + npm.
- From repository root (PowerShell):

```powershell
# install node/npm if you don't have it
npx @mermaid-js/mermaid-cli -v
npx mmdc -i doc_myself/gui/assets/<module>_class.mmd -o doc_myself/gui/assets/<module>_class.svg --puppeteerConfigFile ./.puppeteer-config.json
```

CI
- The repository uses the `render-mermaid.yml` workflow to render assets from
  `doc_myself/*/assets/*.mmd` and upload them as artifacts. If you add new
  `.mmd` files, the workflow will pick them up on the next run.

Notes
- The generated docs are updated automatically by the pre-commit hook when
  committing changes (after you enable hooks with `scripts/install_hooks.ps1`).
