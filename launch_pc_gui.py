"""
Simple launcher for the PC Tk GUI (one-click exe entrypoint).

Usage:
  python launch_pc_gui.py [HOST] [PORT]

When packaged with PyInstaller this script becomes the exe entrypoint.
"""
import sys

def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    host = argv[0] if len(argv) >= 1 else "192.168.11.41"
    try:
        port = int(argv[1]) if len(argv) >= 2 else 8000
    except Exception:
        port = 8000

    # Import here so sys.path and working dir are the same when run from exe
    # Prefer the `ichecker` variant (contains the 'Script' tab); fall back to `gui`.
    try:
        from ichecker.gui.pc.mf_tab_tk import MFTabApp
    except Exception:
        try:
            from gui.pc.mf_tab_tk import MFTabApp
        except Exception as e:
            print("Failed to import GUI module:", e)
            raise

    app = MFTabApp(host=host, port=port)
    app.mainloop()


if __name__ == "__main__":
    main()
