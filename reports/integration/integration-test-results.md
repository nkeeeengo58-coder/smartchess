# Integration Test Results — mock_server scenarios

Run: pytest --junitxml=reports/integration/junit_integration.xml

Summary:

- Total tests run: 11
- Passed: 11
- Failed: 0
- Warnings: 1 (NotAppKeyWarning from aiohttp usage in mock_server)

Executed tests:
- SC-TST-101: Modbus read via HTTP — PASS
- SC-TST-102: AO set and WS broadcast — PASS

Notes:
- Tests spin up the bundled `host_client.mock_server` in-process on port 9000 (module-scoped fixture). The server's broadcast loop emits `status.update` messages every 1 second; tests wait up to 4 seconds for a broadcast.
- A single aiohttp warning was emitted (`NotAppKeyWarning`) due to app dict usage in mock_server; this is non-fatal.

Artifacts:
- JUnit XML: `reports/integration/junit_integration.xml`

Full pytest summary:
```
11 passed, 1 warning in 6.80s
```
