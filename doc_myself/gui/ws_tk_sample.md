# ws_tk_sample.py


<!-- AUTO-API-START:ws_tk_sample -->

### Auto-generated API (from code)

- Class `WSApp`
  - `__init__(self, ws_url, on_status)`
  - `_on_message(self, ws, message)`
  - `_on_error(self, ws, err)`
  - `_on_close(self, ws, close_status_code, close_msg)`
  - `_on_open(self, ws)`
  - `start(self)`
  - `stop(self)`
- Class `App`
  - `__init__(self, ws_url)`
  - `on_status_update(self, data)`
  - `_apply_status(self, data)`
  - `_run_in_bg(self, fn, *args, on_done)`
  - `_do_reflect(self)`
  - `_do_stop_button(self)`
  - `_tick(self)`

- Functions:
  - `_friendly_error_message(e)`

<!-- AUTO-API-END:ws_tk_sample -->