# mf_tab_tk.py


<!-- AUTO-API-START:mf_tab_tk -->

### Auto-generated API (from code)

- Class `LEDIndicator`
  - `__init__(self, parent, label)`
  - `set_on(self, on)`
- Class `MFDIControls`
  - `__init__(self, parent, base_url)`
  - `_run_in_bg(self, fn, *args, on_done)`
  - `_assemble_bits(self)`
  - `_do_reflect(self)`
  - `_do_stop(self)`
  - `_do_set_ai(self, channel, mode, raw_value)`
- Class `MFDOIndicators`
  - `__init__(self, parent, ws_url)`
  - `on_status(self, data)`
  - `_apply_status(self, data)`
  - `stop(self)`
- Class `MemobusFrame`
  - `__init__(self, parent, base_url)`
  - `_insert_log_line(self, kind, text)`
  - `_list_com_ports(self)`
  - `_populate_com_tabs(self)`
  - `_get_selected_com(self)`
  - `_get_slave_addr(self)`
  - `_parse_int_allow_hex(self, s)`
  - `_refresh_com_ports(self)`
  - `_open_serial(self, port, baud)`
  - `_close_serial(self)`
  - `_modbus_crc16(self, data)`
  - `_modbus_rtu_request(self, unit, function, address, quantity)`
  - `_modbus_rtu_read_response(self, resp, quantity)`
  - `_log(self, kind, text)`
  - `_render_logs(self)`
  - `_toggle_online(self)`
  - `_add_row(self)`
  - `_call_read(self, addr, on_done)`
  - `_do_connect(self)`
  - `_do_disconnect(self)`
  - `_call_write(self, addr, val_or_vals, on_done)`
- Class `TestFrame`
  - `__init__(self, parent, base_url)`
  - `_log(self, text)`
  - `_start(self)`
  - `_stop(self)`
  - `_simulate_step(self)`
  - `_export_csv(self)`
  - `_run_script(self)`
- Class `MFTabApp`
  - `__init__(self, host, port)`
  - `_on_close(self)`

- Functions:
  - `_friendly_error_message(e)`

<!-- AUTO-API-END:mf_tab_tk -->