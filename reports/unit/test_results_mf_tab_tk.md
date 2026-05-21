# Test Results — `tests/test_mf_tab_tk.py`

Run: pytest -q

Summary:

- Total tests: 9
- Passed: 8
- Skipped: 1
- Failed: 0

Notes:
- Tests were adapted to run headless (no Tk root required) and to invoke write synchronously in tests by setting `f._sync_write = True`.
- The suite was executed in the project virtual environment on Windows.

Full output (truncated):

```
8 passed, 1 skipped in 5.42s
```
