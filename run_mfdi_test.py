"""
Small launcher for the MFDIControls GUI used for manual testing.
Usage:
  - Set environment variable SMARTCHECKER_PI (optional), e.g.
      set SMARTCHECKER_PI=http://192.168.1.50:8000/api/v1  (Windows cmd)
      $env:SMARTCHECKER_PI="http://192.168.1.50:8000/api/v1"  (PowerShell)
  - Or pass PI base url as first CLI arg:
      python run_mfdi_test.py http://192.168.1.50:8000/api/v1

This script creates a small Tk window with the MFDIControls frame for quick manual testing.
"""
import sys
import os

PI_DEFAULT = os.environ.get("SMARTCHECKER_PI", "http://127.0.0.1:8000/api/v1")
base_url = sys.argv[1] if len(sys.argv) > 1 else PI_DEFAULT

try:
    import tkinter as tk
    from gui.pc.mf_tab_tk import MFDIControls
except Exception as e:
    print("Failed to import GUI modules:", e)
    raise

root = tk.Tk()
root.title("MFDI Test - SmartChecker")
ctrl = MFDIControls(root, base_url=base_url)
ctrl.pack(fill='both', expand=True)

print(f"Starting MFDI test GUI with base_url={base_url}")
root.mainloop()
