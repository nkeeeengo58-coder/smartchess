import time
import tkinter as tk
from tkinter import ttk

from gui.pc.mf_tab_tk import MFTabApp, MemobusFrame


def find_mem_frame(root):
    # recursive walk to find instance of MemobusFrame
    def walk(widget):
        for w in widget.winfo_children():
            if isinstance(w, MemobusFrame):
                return w
            res = walk(w)
            if res is not None:
                return res
        return None

    return walk(root)


def run_auto():
    app = MFTabApp('127.0.0.1', 8000)

    def do_actions():
        mem = find_mem_frame(app)
        if mem is None:
            print('MemobusFrame not found')
            app.quit()
            return
        # add a row and find the created row frame
        mem._add_row()
        time.sleep(0.1)
        if not getattr(mem, '_rows', None):
            print('No rows present')
            app.quit()
            return
        row = mem._rows[-1]
        addr_entry = None
        data_entry = None
        high_lbl = None
        low_lbl = None
        read_btn = None
        for child in row.winfo_children():
            info = child.grid_info()
            col = info.get('column')
            cls = child.__class__.__name__
            # identify by column
            if cls == 'Entry' and str(col) == '0':
                addr_entry = child
            if cls == 'Entry' and str(col) == '3':
                data_entry = child
            if cls == 'Label' and str(col) == '4':
                high_lbl = child
            if cls == 'Label' and str(col) == '5':
                low_lbl = child
            if cls == 'Button' and str(col) == '1':
                read_btn = child
        if addr_entry is None or read_btn is None:
            print('Could not locate widgets in the new row')
            app.quit()
            return
        print('Row children:')
        for child in row.winfo_children():
            info = child.grid_info()
            try:
                text = child.get() if child.__class__.__name__ == 'Entry' else (child.cget('text') if child.__class__.__name__ == 'Label' else '')
            except Exception:
                text = ''
            print(' ', child, child.__class__.__name__, 'col=', info.get('column'), 'text=', repr(text))
        # set address and invoke read
        addr_entry.delete(0, 'end')
        addr_entry.insert(0, '32')
        # invoke read button
        read_btn.invoke()

        # check values after a short delay
        def check():
            d = data_entry.get() if data_entry else '-'
            h = high_lbl.cget('text') if high_lbl else '-'
            l = low_lbl.cget('text') if low_lbl else '-'
            print('Auto-check result: Data=', d, 'High=', h, 'Low=', l)
            # close app
            app.quit()

        app.after(2000, check)

    app.after(500, do_actions)
    app.mainloop()


if __name__ == '__main__':
    run_auto()
