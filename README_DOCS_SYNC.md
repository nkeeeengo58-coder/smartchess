Docs sync: pre-commit behavior
=================================

This repository includes a helper that keeps `doc_myself/host_client_docs` in
sync with the `host_client/` Python code before each commit.

How it works
- `tools/sync_docs.py` scans `host_client/` modules and generates/updates:
  - `doc_myself/host_client_docs/<module>.md` (auto-generated API block)
  - `doc_myself/host_client_docs/assets/<module>_class.mmd` (Mermaid class diagram)
- A Git pre-commit hook under `.githooks/pre-commit` runs the script and
  stages any modified files so they are included in the commit.

Install (one-time, per clone)
1. Ensure Python is on your PATH.
2. From the repository root run (PowerShell):

```powershell
.
\scripts\install_hooks.ps1
```

Notes
- The sync script is intentionally conservative and only modifies Markdown and
  Mermaid assets. It does not attempt to author human-facing descriptions.
- If you prefer not to use the hook, you can run the sync script manually:

```powershell
python tools\sync_docs.py
```

If you want the workflow to auto-commit rendered SVGs, we can add that as a
separate feature (requires careful permission/branch-protection handling).
