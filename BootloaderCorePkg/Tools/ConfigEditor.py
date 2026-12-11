## @ ConfigEditor.py
#
# Copyright (c) 2018 - 2023, Intel Corporation. All rights reserved.<BR>
# SPDX-License-Identifier: BSD-2-Clause-Patent
#
##

import os
import re
import sys
import marshal
import tempfile
from copy import deepcopy
from pathlib import Path

sys.dont_write_bytecode = True

import tkinter
import tkinter.ttk as ttk
import tkinter.messagebox as messagebox
import tkinter.filedialog as filedialog

from GenCfgData import CGenCfgData, bytes_to_value, bytes_to_bracket_str, value_to_bytes

class create_tool_tip(object):
    '''
    create a tooltip for a given widget
    '''
    in_progress = False

    def __init__(self, widget, text=''):
        self.top_win = None
        self.widget = widget
        self.text = text
        self.widget.bind("<Enter>", self.enter)
        self.widget.bind("<Leave>", self.leave)

    def enter(self, event=None):
        if self.in_progress:
            return
        if self.widget.winfo_class() == 'Treeview':
            # Only show help when cursor is on row header.
            rowid  = self.widget.identify_row(event.y)
            if rowid != '':
                return
        else:
            x, y, cx, cy = self.widget.bbox("insert")

        # limit the tooltip window width
        tool_tip_width = self.widget.winfo_width()
        if tool_tip_width < 200:
            tool_tip_width = 200
        if tool_tip_width > 500:
            tool_tip_width = 500

        cursor = self.widget.winfo_pointerxy()
        x = self.widget.winfo_rootx() + 35
        y = self.widget.winfo_rooty() + 20
        if cursor[1] > y and cursor[1] < y + 20:
            y += 20

        # creates a toplevel window
        self.top_win = tkinter.Toplevel(self.widget)
        # Leaves only the label and removes the app window
        self.top_win.wm_overrideredirect(True)
        self.top_win.wm_geometry("+%d+%d" % (x, y))
        label = tkinter.Message(self.top_win,
                      text=self.text,
                      width=tool_tip_width,
                      justify='left',
                      background='bisque',
                      relief='solid',
                      borderwidth=1,
                      font=("times", "10", "normal"))
        label.pack(ipadx=1)
        self.in_progress = True

    def leave(self, event=None):
        if self.top_win:
            self.top_win.destroy()
            self.in_progress = False


class validating_entry(tkinter.Entry):
    def __init__(self, master, **kw):
        tkinter.Entry.__init__(*(self, master), **kw)
        self.parent    = master
        self.old_value  = ''
        self.last_value = ''
        self.variable  = tkinter.StringVar()
        self.variable.trace("w", self.callback)
        self.config(textvariable=self.variable)
        self.config({"background": "#c0c0c0"})
        self.bind("<Return>", self.move_next)
        self.bind("<Tab>", self.move_next)
        for key in ["<Right>", "<Key-Right>"]:
            self.bind(key, self.move_right)
        for key in ["<Left>", "<Key-Left>"]:
            self.bind(key, self.move_left)
        for key in ["<Up>", "<Key-Up>"]:
            self.bind(key, self.move_up)
        for key in ["<Down>", "<Key-Down>"]:
            self.bind(key, self.move_down)
        self.bind("<Escape>", self.cancel)
        for each in ['BackSpace', 'Delete']:
            self.bind("<%s>" % each, self.ignore)
        self.display (None)

    def ignore (self, even):
        return "break"

    def move_next (self, event):
        if self.row < 0:
            return
        row, col = self.row, self.col
        txt, row_id, col_id = self.parent.get_neighbor_cell (row, col, 'right')
        self.display (txt, row_id, col_id)
        return "break"

    def move_right(self, event):
        if self.row < 0:
            return "break"
        txt, row_id, col_id = self.parent.get_neighbor_cell(self.row, self.col, 'right')
        self.display(txt, row_id, col_id)
        return "break"

    def move_left(self, event):
        if self.row < 0:
            return "break"
        txt, row_id, col_id = self.parent.get_neighbor_cell(self.row, self.col, 'left')
        self.display(txt, row_id, col_id)
        return "break"

    def move_up(self, event):
        if self.row < 0:
            return "break"
        txt, row_id, col_id = self.parent.get_neighbor_cell(self.row, self.col, 'up')
        self.display(txt, row_id, col_id)
        return "break"

    def move_down(self, event):
        if self.row < 0:
            return "break"
        txt, row_id, col_id = self.parent.get_neighbor_cell(self.row, self.col, 'down')
        self.display(txt, row_id, col_id)
        return "break"

    def cancel (self, event):
        self.variable.set(self.old_value)
        self.display (None)

    def display (self, txt, row_id = '', col_id = ''):
        if txt is None:
            self.row = -1
            self.col = -1
            self.place_forget()
        else:
            row      = int('0x' + row_id[1:], 0) - 1
            col      = int(col_id[1:]) - 1
            self.row = row
            self.col = col
            self.old_value  = txt
            self.last_value = txt
            x, y, width, height = self.parent.bbox(row_id, col)
            self.place(x=x, y=y, w=width)
            self.variable.set(txt)
            self.focus_set()
            self.icursor(0)

    def callback(self, *Args):
        cur_val = self.variable.get()
        new_val = self.validate(cur_val)
        if new_val is not None and self.row >= 0:
            self.last_value = new_val
            self.parent.set_cell (self.row , self.col, new_val)
        self.variable.set(self.last_value)


    def validate(self, value):
        if not re.fullmatch(r'[0-9a-fA-F]*', value):
            return None
        if self.row < 0 or self.col < 1:
            return value
        digits = self.parent.col_byte_len[self.col - 1] * 2
        if self.index('insert') == digits + 1:
            value = value[-digits:]
        else:
            value = value[:digits]
        return '%0*X' % (digits, int(value or '0', 16))


class custom_table(ttk.Treeview):
    _Padding   = 20
    _Char_width = 6
    _Max_cols_per_row_u8 = 16
    _Max_cols_per_row_other = 8

    @staticmethod
    def expand_col_hdr(col_hdr):
        expanded = []
        for token in col_hdr:
            tok = token.strip()
            match = re.match(r'^((?:0[xX])?[0-9A-Fa-f]+)-((?:0[xX])?[0-9A-Fa-f]+):(\d+):(.+)$', tok)
            if match:
                start = int(match.group(1), 16)
                end = int(match.group(2), 16)
                size = match.group(3)
                fmt = match.group(4)
                if end >= start:
                    for idx in range(start, end + 1):
                        expanded.append(f'{idx:X}:{size}:{fmt}')
                    continue
            expanded.append(tok)
        return expanded

    def __init__(self, parent, col_hdr, bins):
        col_hdr = self.expand_col_hdr(col_hdr)
        cols = len(col_hdr)

        col_byte_len = []
        for col in range(cols):  #Columns
            col_byte_len.append(int(col_hdr[col].split(':')[1]))

        # For very wide uniform tables (typical array fields), wrap into
        # multiple display rows so all elements remain visible/editable.
        # UINT8 arrays show 16 items/row. Other widths show 8 items/row.
        if cols > 1 and len(set(col_byte_len)) == 1:
            elem_len = col_byte_len[0]
            max_cols = custom_table._Max_cols_per_row_u8 if elem_len == 1 else custom_table._Max_cols_per_row_other
            if cols > max_cols:
                cols = max_cols
                col_byte_len = [elem_len] * cols
                col_hdr = [f'{idx:X}:{elem_len}:HEX' for idx in range(cols)]

        byte_len = sum(col_byte_len)
        rows = (len(bins) + byte_len - 1) // byte_len

        self.rows = rows
        self.cols = cols
        self.col_byte_len = col_byte_len
        self.col_hdr = col_hdr

        self.size = len(bins)
        self.last_dir = ''

        style = ttk.Style()
        style.configure("Custom.Treeview.Heading", font=('calibri', 10, 'bold'),  foreground="blue")
        ttk.Treeview.__init__(self, parent, height=rows, columns=[''] + col_hdr, show='headings', style="Custom.Treeview", selectmode='none')
        self.bind("<Button-1>", self.click)
        self.bind("<FocusOut>", self.focus_out)
        # If focus lands on the table widget, forward arrow navigation
        # to the inline editor logic.
        for key, handler in [
            ("<Right>", self.entry_move_right), ("<Key-Right>", self.entry_move_right),
            ("<Left>",  self.entry_move_left),  ("<Key-Left>",  self.entry_move_left),
            ("<Up>",    self.entry_move_up),    ("<Key-Up>",    self.entry_move_up),
            ("<Down>",  self.entry_move_down),  ("<Key-Down>",  self.entry_move_down),
        ]:
            self.bind(key, handler)
        self.entry = validating_entry(self, width=4,  justify=tkinter.CENTER)

        self.heading(0, text='LOAD')
        self.column (0, width=60, stretch=0, anchor=tkinter.CENTER)

        for col in range(cols):  #Columns
            text = col_hdr[col].split(':')[0]
            byte_len  = int(col_hdr[col].split(':')[1])
            self.heading(col+1, text=text)
            self.column(col+1, width=self.to_cell_width(byte_len), stretch=0, anchor=tkinter.CENTER)

        self.tail = bytes(bins)
        idx = 0
        for row in range(rows):  #Rows
            vals = ['%04X:' % idx]
            for col in range(cols):  #Columns
                if idx >= len(bins):
                    break
                byte_len  = int(col_hdr[col].split(':')[1])
                if idx + byte_len > self.size:
                    break
                value = bytes_to_value (bins[idx:idx+byte_len])
                hex = ("%%0%dX" % (byte_len * 2) ) % value
                vals.append (hex)
                idx += byte_len
            self.insert('', 'end', values=tuple(vals))
            if idx >= len(bins):
                break
        self.tail = self.tail[idx:]

    @staticmethod
    def to_cell_width(byte_len):
        return byte_len * 2 * custom_table._Char_width + custom_table._Padding

    def focus_out (self, event):
        # Do not hide the inline editor when focus is transitioning from
        # the table widget to the editor itself.
        cur_focus = self.focus_get()
        if cur_focus == self.entry:
            return
        self.entry.display (None)

    def entry_move_right(self, event):
        return self.entry.move_right(event)

    def entry_move_left(self, event):
        return self.entry.move_left(event)

    def entry_move_up(self, event):
        return self.entry.move_up(event)

    def entry_move_down(self, event):
        return self.entry.move_down(event)

    def refresh_bin(self, bins):
        if bins is None:
            return
        if len(bins) != self.size:
            raise ValueError('Table data has a different size from the field.')
        idx = 0
        for row_id in self.get_children():
            for col, byte_len in enumerate(self.col_byte_len, 1):
                if idx + byte_len > self.size:
                    break
                value = bytes_to_value(bins[idx:idx + byte_len])
                self.set(row_id, col, '%0*X' % (byte_len * 2, value))
                idx += byte_len
        self.tail = bytes(bins[idx:])

    def get_cell (self, row, col):
        iid  = self.get_children()[row]
        txt  = self.item(iid, 'values')[col]
        return txt

    def get_next_cell (self, row, col):
        return self.get_neighbor_cell(row, col, 'right')

    def _is_valid_cell(self, row, col):
        if row < 0 or row >= self.rows or col < 1 or col > self.cols:
            return False
        idx = row * sum(self.col_byte_len) + sum(self.col_byte_len[:col - 1])
        byte_len = self.col_byte_len[col - 1]
        return (idx + byte_len) <= self.size

    def get_neighbor_cell(self, row, col, direction):
        rows = self.get_children()
        new_row = row
        new_col = col
        max_steps = max(1, self.rows * self.cols)

        for _ in range(max_steps):
            if direction == 'right':
                new_col += 1
                if new_col > self.cols:
                    new_col = 1
                    new_row += 1
                    if new_row >= self.rows:
                        new_row = 0
            elif direction == 'left':
                new_col -= 1
                if new_col < 1:
                    new_col = self.cols
                    new_row -= 1
                    if new_row < 0:
                        new_row = self.rows - 1
            elif direction == 'up':
                new_row -= 1
                if new_row < 0:
                    new_row = self.rows - 1
            elif direction == 'down':
                new_row += 1
                if new_row >= self.rows:
                    new_row = 0

            if self._is_valid_cell(new_row, new_col):
                txt = self.get_cell(new_row, new_col)
                row_id = rows[new_row]
                col_id = '#%d' % (new_col + 1)
                return (txt, row_id, col_id)

        txt = self.get_cell(row, col)
        row_id = rows[row]
        col_id = '#%d' % (col + 1)
        return (txt, row_id, col_id)

    def set_cell (self, row, col, val):
        iid  = self.get_children()[row]
        self.set (iid, col, val)

    def load_bin(self):
        path = filedialog.askopenfilename(initialdir=self.last_dir, title='Load binary file',
                                         filetypes=(('Binary files', '*.bin'),))
        if not path:
            return None
        try:
            with open(path, 'rb') as stream:
                data = stream.read(self.size)
        except OSError as exc:
            messagebox.showerror('LOADING ERROR', str(exc), parent=self)
            return None
        self.last_dir = os.path.dirname(path)
        return data.ljust(self.size, b'\x00')

    def click(self, event):
        row_id = self.identify_row(event.y)
        col_id = self.identify_column(event.x)
        if not row_id and col_id == '#1':
            self.refresh_bin(self.load_bin())
        elif row_id and col_id and self.identify('item', event.x, event.y):
            col = int(col_id[1:]) - 1
            if self._is_valid_cell(self.index(row_id), col):
                self.entry.display(self.item(row_id, 'values')[col], row_id, col_id)

    def get(self):
        bins = bytearray()
        for row_id in self.get_children():
            for column, width in enumerate(self.col_byte_len, 1):
                if len(bins) + width > self.size:
                    break
                value = self.set(row_id, column)
                bins.extend(value_to_bytes(int(value, 16), width))
        bins.extend(self.tail)
        return bins


class state:
    def __init__(self):
        self.state = False

    def set(self, value):
        self.state = value

    def get(self):
        return self.state

class application(tkinter.Frame):
    def __init__(self, master=None):
        root = master

        self.current_file = None
        self.debug = True
        self.page_id = ''
        self.page_list = {}
        self.conf_list = {}
        self.cfg_data_obj = None
        self.org_cfg_data_bin = None
        self.saved_cfg_data_bin = None
        self.in_left  = state()
        self.in_right = state()
        self.search_text = ''
        self.search_key  = 0

        self.status = tkinter.Label(master, text="", bd=1, relief=tkinter.SUNKEN, anchor=tkinter.W)
        self.status.pack(side=tkinter.BOTTOM, fill=tkinter.X)

        # Check if current directory contains a file with a .yaml extension
        # if not default self.last_dir to a Platform directory where it is easier to locate *BoardPkg\CfgData\*Def.yaml files
        self.last_dir = '.'
        if not any(fname.endswith('.yaml') for fname in os.listdir('.')):
            platform_path = Path(os.path.realpath(__file__)).parents[2].joinpath('Platform')
            if  platform_path.exists():
                self.last_dir = platform_path

        tkinter.Frame.__init__(self, master, borderwidth=2)

        self.menu_string = [
            'Save Config Data to Binary', 'Load Config Data from Binary',
            'Load Config Changes from Delta File',
            'Save Config Changes to Delta File',
            'Save Full Config Data to Delta File'
        ]

        root.geometry("1200x800")

        # Search string
        fram = tkinter.Frame(root)
        # adding label to search box
        tkinter.Label(fram, text='Text to find:').pack(side=tkinter.LEFT)
        # adding of single line text box
        self.edit = tkinter.Entry(fram, width=30)
        # positioning of text box
        self.edit.pack(
            side=tkinter.LEFT, fill=tkinter.BOTH, expand=1, pady=2, padx=(4, 4))
        self.edit.bind("<Return>", (lambda event: self.search_bar()))
        # setting focus
        self.edit.focus_set()
        # adding of search button
        butt = tkinter.Button(fram, text='Search', relief=tkinter.GROOVE,
                              command=self.search_bar)
        butt.pack(side=tkinter.RIGHT, padx=(4, 4))
        fram.pack(side=tkinter.TOP, anchor=tkinter.SE)

        paned = ttk.Panedwindow(root, orient=tkinter.HORIZONTAL)
        paned.pack(fill=tkinter.BOTH, expand=True, padx=(4, 4))

        frame_left = ttk.Frame(paned, height=800, relief="groove")

        self.left = ttk.Treeview(frame_left, show="tree")

        # Set up tree HScroller
        pady = (10, 10)
        self.tree_scroll = ttk.Scrollbar(frame_left,
                                        orient="vertical",
                                        command=self.left.yview)
        self.left.configure(yscrollcommand=self.tree_scroll.set)
        self.left.bind("<<TreeviewSelect>>", self.on_config_page_select_change)
        self.left.bind("<Enter>",  lambda e: self.in_left.set(True))
        self.left.bind("<Leave>",  lambda e: self.in_left.set(False))
        self.left.bind("<MouseWheel>",  self.on_tree_scroll)

        self.left.pack(side='left',
                       fill=tkinter.BOTH,
                       expand=True,
                       padx=(5, 0),
                       pady=pady)
        self.tree_scroll.pack(side='right', fill=tkinter.Y, pady=pady, padx=(0, 5))

        frame_right = ttk.Frame(paned, relief="groove")
        self.frame_right = frame_right

        self.conf_canvas = tkinter.Canvas(frame_right, highlightthickness=0)
        self.page_scroll = ttk.Scrollbar(frame_right,
                                        orient="vertical",
                                        command=self.conf_canvas.yview)
        self.right_grid = ttk.Frame(self.conf_canvas)
        self.conf_canvas.configure(yscrollcommand=self.page_scroll.set)
        self.conf_canvas.pack(side='left',
                             fill=tkinter.BOTH,
                             expand=True,
                             pady=pady,
                             padx=(5, 0))
        self.page_scroll.pack(side='right', fill=tkinter.Y, pady=pady, padx=(0, 5))
        self.conf_canvas.create_window(0, 0, window=self.right_grid, anchor='nw')
        self.conf_canvas.bind('<Enter>',  lambda e: self.in_right.set(True))
        self.conf_canvas.bind('<Leave>',  lambda e: self.in_right.set(False))
        self.conf_canvas.bind("<Configure>", self.on_canvas_configure)
        self.conf_canvas.bind_all("<MouseWheel>", self.on_page_scroll)

        paned.add(frame_left, weight=2)
        paned.add(frame_right, weight=10)

        style = ttk.Style()
        style.layout("Treeview", [('Treeview.treearea', {'sticky': 'nswe'})])

        menubar = tkinter.Menu(root)
        file_menu = tkinter.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open Config YAML file...",
                             command=self.load_from_yaml)
        file_menu.add_command(label=self.menu_string[0],
                             command=self.save_to_bin,
                             state='disabled')
        file_menu.add_command(label=self.menu_string[1],
                             command=self.load_from_bin,
                             state='disabled')
        file_menu.add_command(label=self.menu_string[2],
                             command=self.load_from_delta,
                             state='disabled')
        file_menu.add_command(label=self.menu_string[3],
                             command=self.save_to_delta,
                             state='disabled')
        file_menu.add_command(label=self.menu_string[4],
                             command=self.save_full_to_delta,
                             state='disabled')
        file_menu.add_command(label="About", command=self.about)
        menubar.add_cascade(label="File", menu=file_menu)
        self.file_menu = file_menu

        root.config(menu=menubar)

        if len(sys.argv) > 1:
            path = sys.argv[1]
            if Path(path).suffix.lower() not in ('.yaml', '.pkl'):
                messagebox.showerror('LOADING ERROR', "Unsupported file '%s' !" % path)
                return
            elif not self.load_cfg_file(path):
                return

        if len(sys.argv) > 2:
            path = sys.argv[2]
            if Path(path).suffix.lower() == '.dlt':
                self.load_delta_file (path)
            elif Path(path).suffix.lower() == '.bin':
                self.load_bin_file (path)
            else:
                messagebox.showerror('LOADING ERROR', "Unsupported file '%s' !" % path)
                return

    def get_widget_from_config (self, cfg_item):
        for widget in self.right_grid.winfo_children():
            item = self.get_config_data_item_from_widget (widget)
            if item is None:
                continue
            if item is not cfg_item:
                continue
            return widget
        return None

    def ensure_config_visible (self, widget, focus = False):
        min, max = self.conf_canvas.yview()
        if max < 0.999:
            fra = (widget.winfo_rooty() - self.right_grid.winfo_rooty() - 32) / self.right_grid.winfo_height()
            self.conf_canvas.yview_moveto (fra)
        if focus:
            widget.focus_set ()

    def ensure_page_visible (self, page_id):
        page_path = self.cfg_data_obj.find_page_path (page_id)

        # expand page from top level to leaf level
        tree      = self.left
        children  = tree.get_children()
        for page_id in page_path:
            for child_id in children:
                if child_id == page_id:
                    tree.selection_set(child_id)
                    tree.focus(child_id)
                    tree.item(child_id, open=True)
                    children = tree.get_children(child_id)
                    break
        self.refresh_config_data_page ()


    def search_bar(self):
        # get data from text box
        new_text = self.edit.get()
        if (not new_text) or (not self.search_text) or (new_text != self.search_text):
            self.search_text = new_text
            self.search_key  = 0

        if not new_text or self.cfg_data_obj is None:
            return
        try:
            self.update_config_data_on_page()
        except (Exception, SystemExit) as exc:
            self.status.config(text=str(exc))
            return

        # find the text
        while True:
            cfg_item  = self.cfg_data_obj.find_item_by_name(self.search_text, self.search_key)
            if cfg_item is None:
                self.search_key  = 0
                messagebox.showerror('SEARCHING INFO', "Could not find more matching !")
                break

            # use key to identify each match
            self.search_key = self.search_key + 1

            # expand the page tree to ensure the required page is visiable
            self.ensure_page_visible (cfg_item['page'])

            widget = self.get_widget_from_config (cfg_item)
            if widget and widget.winfo_ismapped():
                # scroll to item so that the config item is visible
                self.ensure_config_visible (widget, True)
                break

    def set_object_name(self, widget, name):
        self.conf_list[id(widget)] = name

    def get_object_name(self, widget):
        if id(widget) in self.conf_list:
            return self.conf_list[id(widget)]
        else:
            return None

    def on_canvas_configure(self, event):
        self.right_grid.grid_columnconfigure(0, minsize=event.width)

    def on_tree_scroll(self, event):
        if not self.in_left.get() and self.in_right.get():
            # This prevents scroll event from being handled by both left and
            # right frame at the same time.
            self.on_page_scroll (event)
            return 'break'

    def on_page_scroll(self, event):
        if self.in_right.get():
            # Only scroll when it is in active area
            min, max = self.page_scroll.get()
            if not ((min == 0.0) and (max == 1.0)):
                self.conf_canvas.yview_scroll(-1 * int(event.delta / 120), 'units')

    def update_visibility_for_widget(self, widget, args):

        visible = True
        item = self.get_config_data_item_from_widget(widget, True)
        if item is None:
            return visible
        elif not item:
            return visible

        result = 1
        if item['condition']:
            result = self.evaluate_condition(item)
            if result == 2:
                widget.grid()
                if not isinstance(widget, custom_table):
                    widget.configure(state='disabled')
            elif result == 0:
                # Hide
                visible = False
                widget.grid_remove()
            else:
                # Show
                widget.grid()
                if not isinstance(widget, custom_table):
                    widget.configure(state='readonly' if isinstance(widget, ttk.Combobox) else 'normal')


        return visible

    def update_widgets_visibility_on_page(self):
        self.walk_widgets_in_layout(self.right_grid,
                                 self.update_visibility_for_widget)

    def combo_select_changed(self, event):
        self.update_config_data_from_widget(event.widget, None)
        self.update_widgets_visibility_on_page()
        self.update_page_scroll_bar(False)

    def edit_num_finished(self, event):
        try:
            self.update_config_data_from_widget(event.widget, None)
        except ValueError as exc:
            self.status.config(text=str(exc))
        else:
            self.status.config(text='Opened: %s' % self.current_file if self.current_file else '')
            self.update_widgets_visibility_on_page()
        if event.type == tkinter.EventType.KeyPress:
            return 'break'

    def update_page_scroll_bar(self, toTop=True):
        # Update scrollbar
        self.frame_right.update()
        self.conf_canvas.config(scrollregion=self.conf_canvas.bbox("all"))
        if toTop:
            self.conf_canvas.yview_moveto (0)

    def on_config_page_select_change(self, event):
        selection = self.left.selection()
        if not selection or selection[0] == self.page_id:
            return
        try:
            self.update_config_data_on_page()
        except ValueError as exc:
            self.status.config(text=str(exc))
            if self.page_id and self.left.exists(self.page_id):
                self.left.selection_set(self.page_id)
            return
        self.build_config_data_page(selection[0])
        self.update_widgets_visibility_on_page()
        self.update_page_scroll_bar()

    def walk_widgets_in_layout(self, parent, callback_function, args=None):
        for widget in parent.winfo_children():
            callback_function(widget, args)

    def clear_widgets_inLayout(self, parent=None):
        if parent is None:
            parent = self.right_grid

        for widget in parent.winfo_children():
            widget.destroy()

        parent.grid_forget()
        self.conf_list.clear()

    def build_config_page_tree(self, cfg_page, parent):
        for page in cfg_page['child']:
            page_id = next(iter(page))
            # Put CFG items into related page list
            self.page_list[page_id] = self.cfg_data_obj.get_cfg_list (page_id)
            self.page_list[page_id].sort (key=lambda x: x['order'])
            page_name = self.cfg_data_obj.get_page_title(page_id)
            child = self.left.insert(
                parent, 'end',
                iid=page_id, text=page_name,
                value=0)
            if len(page[page_id]) > 0:
                self.build_config_page_tree(page[page_id], child)


    def is_config_data_loaded(self):
        return True if len(self.page_list) else False

    def set_current_config_page(self, page_id):
        self.page_id = page_id

    def get_current_config_page(self):
        return self.page_id

    def get_current_config_data(self):
        page_id = self.get_current_config_page()
        if page_id in self.page_list:
            return self.page_list[page_id]
        else:
            return []

    def build_config_data_page(self, page_id):
        self.clear_widgets_inLayout()
        self.set_current_config_page(page_id)
        disp_list = []
        for item in self.get_current_config_data():
            disp_list.append(item)
        row = 0
        disp_list.sort(key=lambda x:x['order'])
        for item in disp_list:
            self.add_config_item (item, row)
            row += 2

    def load_config_data(self, file_name):
        model = CGenCfgData()
        suffix = Path(file_name).suffix.lower()
        if suffix == '.pkl':
            with open(file_name, 'rb') as stream:
                model.__dict__ = marshal.load(stream)
            model.prepare_marshal(False)
        elif suffix == '.yaml':
            if model.load_yaml(str(file_name)) != 0:
                raise ValueError(model.get_last_error())
        else:
            raise ValueError("Unsupported file '%s'" % file_name)
        return model

    def about(self):
        msg = 'Configuration Editor\n--------------------------------\nVersion 0.8\n2020'
        lines = msg.split('\n')
        width = 30
        text = []
        for line in lines:
            text.append(line.center(width, ' '))
        messagebox.showinfo('Config Editor', '\n'.join(text))

    def update_last_dir (self, path):
        self.last_dir = os.path.dirname(path)

    def get_open_file_name(self, ftype):
        patterns = {'yaml': ('YAML or PKL files', '*.yaml *.pkl'),
                    'bin': ('Binary files', '*.bin'),
                    'dlt': ('Delta files', '*.dlt')}
        return filedialog.askopenfilename(initialdir=self.last_dir, title='Load file',
                                         filetypes=(patterns[ftype], ('All files', '*.*')),
                                         parent=self.master)


    def load_from_delta(self):
        path = self.get_open_file_name('dlt')
        if path and self.confirm_replace_configuration():
            self.load_delta_file(path)

    def load_delta_file(self, path):
        try:
            if self.cfg_data_obj is None:
                raise ValueError('Open the matching YAML or PKL definition first.')
            candidate = deepcopy(self.cfg_data_obj)
            candidate.load_default_from_bin(self.org_cfg_data_bin)
            candidate.override_default_value(path)
            binary = candidate.generate_binary_array()
        except (Exception, SystemExit) as exc:
            messagebox.showerror('LOADING ERROR', str(exc), parent=self.master)
            return False
        self.install_config_values(candidate, binary, path)
        return True

    def load_from_bin(self):
        path = self.get_open_file_name('bin')
        if path and self.confirm_replace_configuration():
            self.load_bin_file(path)

    def load_bin_file(self, path):
        try:
            if self.cfg_data_obj is None:
                raise ValueError('Open the matching YAML or PKL definition first.')
            size = len(self.org_cfg_data_bin)
            with open(path, 'rb') as stream:
                binary = stream.read(size + 1)
            if len(binary) != size:
                raise ValueError('The binary must be exactly %d bytes for this definition.' % size)
            candidate = deepcopy(self.cfg_data_obj)
            candidate.load_default_from_bin(binary)
            if candidate.generate_binary_array() != binary:
                raise ValueError('The definition does not reproduce the input bytes.')
        except (Exception, SystemExit) as exc:
            messagebox.showerror('LOADING ERROR', str(exc), parent=self.master)
            return False
        self.install_config_values(candidate, binary, path)
        return True

    def update_file_display(self, path):
        self.current_file = path
        if path:
            filename = os.path.basename(path)
            self.master.title(f"Config Editor - {filename}")
            self.status.config(text=f"Opened: {path}")
        else:
            self.master.title("Config Editor")
            self.status.config(text="")

    def load_cfg_file(self, path):
        try:
            candidate = self.load_config_data(path)
            baseline = candidate.generate_binary_array()
            page_ids = {''}
            pending = [candidate.get_cfg_page()['root']]
            while pending:
                for page in pending.pop()['child']:
                    page_id = next(iter(page))
                    if page_id in page_ids:
                        raise ValueError("Duplicate page ID '%s'" % page_id)
                    page_ids.add(page_id)
                    pending.append(page[page_id])
        except (Exception, SystemExit) as exc:
            messagebox.showerror('LOADING ERROR', str(exc), parent=self.master)
            return False
        self.clear_widgets_inLayout()
        self.left.delete(*self.left.get_children())
        self.page_list.clear()
        self.page_id = ''
        self.search_key = 0
        self.cfg_data_obj = candidate
        # DLTs are relative to definition defaults even after opening a board BIN.
        self.org_cfg_data_bin = bytes(baseline)
        self.saved_cfg_data_bin = self.org_cfg_data_bin
        self.build_config_page_tree(candidate.get_cfg_page()['root'], '')
        for menu in self.menu_string:
            self.file_menu.entryconfig(menu, state='normal')
        self.update_last_dir(path)
        self.update_file_display(path)
        return True

    def load_from_yaml(self):
        path = self.get_open_file_name('yaml')
        if path and self.confirm_replace_configuration():
            self.load_cfg_file(path)

    def get_save_file_name(self, extension):
        return filedialog.asksaveasfilename(initialdir=self.last_dir, title='Save file',
                                            defaultextension=extension, parent=self.master)

    def save_delta_file(self, full=False):
        path = self.get_save_file_name('.dlt')
        if not path:
            return False
        try:
            self.update_config_data_on_page()
            binary = self.cfg_data_obj.generate_binary_array()
            candidate = deepcopy(self.cfg_data_obj)
            self.write_output(path, lambda temp_path: candidate.generate_delta_file_from_bin(
                temp_path, self.org_cfg_data_bin, binary, full))
        except (Exception, SystemExit) as exc:
            messagebox.showerror('SAVING ERROR', str(exc), parent=self.master)
            return False
        self.saved_cfg_data_bin = bytes(binary)
        self.update_last_dir(path)
        return True

    def save_to_delta(self):
        self.save_delta_file()

    def save_full_to_delta(self):
        self.save_delta_file(True)

    def save_to_bin(self):
        path = self.get_save_file_name('.bin')
        if not path:
            return False
        try:
            self.update_config_data_on_page()
            binary = self.cfg_data_obj.generate_binary_array()
            self.write_output(path, lambda temp_path: Path(temp_path).write_bytes(binary))
        except (Exception, SystemExit) as exc:
            messagebox.showerror('SAVING ERROR', str(exc), parent=self.master)
            return False
        self.saved_cfg_data_bin = bytes(binary)
        self.update_last_dir(path)
        return True


    def refresh_config_data_page(self):
        self.clear_widgets_inLayout()
        self.page_id = ''
        self.on_config_page_select_change(None)

    def set_config_item_value(self, item, value_str):
        model = self.cfg_data_obj
        length = model.get_cfg_item_length(item)
        kind = item['type'].split(',')[0]
        if kind == 'EditText':
            if len(value_str.encode('utf-8')) > (length + 7) // 8:
                raise ValueError('Text exceeds the %d-byte field capacity.' % ((length + 7) // 8))
            if any(char in value_str for char in '\x00\r\n'):
                raise ValueError('Text cannot contain NUL or a line break.')
            new_value = "'%s'" % value_str
        elif kind == 'Table':
            new_value = value_str
        else:
            if not value_str.strip():
                raise ValueError('Enter a number.')
            value = model.parse_value(value_str.strip(), length, False)
            if value < 0 or value.bit_length() > length:
                raise ValueError('Value does not fit in %d bits.' % length)
            if kind == 'EditNum':
                bounds = re.search(r',\s*\(([^,]+),\s*([^()]+)\)\s*$', item['type'])
                if bounds:
                    low, high = (model.eval(text.strip()) for text in bounds.groups())
                    if not low <= value <= high:
                        raise ValueError('Value must be between %s and %s.' % (bounds.group(1), bounds.group(2)))
            new_value = model.format_value_to_str(value, length, item['value'])
        if model.get_value(item['value'], length, False) != model.get_value(new_value, length, False):
            item['value'] = new_value


    def get_config_data_item_from_widget(self, widget, label=False):
        name = self.get_object_name(widget)
        if not name or not len(self.page_list):
            return None

        if name.startswith('LABEL_'):
            if label:
                path = name[6:]
            else:
                return None
        else:
            path = name
        item = self.cfg_data_obj.get_item_by_path (path)
        return item


    def update_config_data_from_widget(self, widget, args):
        item = self.get_config_data_item_from_widget(widget)
        if not item:
            return
        kind = item['type'].split(',')[0]
        if kind == 'Combo':
            index = widget.current()
            options = self.cfg_data_obj.get_cfg_item_options(item)
            if 0 <= index < len(options):
                self.set_config_item_value(item, options[index][0])
        elif kind in ('EditNum', 'EditText'):
            value = widget.get()
            if value == widget.cfg_display_value:
                return
            try:
                self.set_config_item_value(item, value)
            except (Exception, SystemExit) as exc:
                raise ValueError('%s: %s' % (item['path'], exc)) from exc
            widget.cfg_display_value = value
        elif kind == 'Table':
            self.set_config_item_value(item, bytes_to_bracket_str(widget.get()))


    def evaluate_condition(self, item):
        try:
            result = self.cfg_data_obj.evaluate_condition(item)
        except:
            print("WARNING: Condition '%s' is invalid for '%s' !" % (item['condition'], item['path']))
            result = 1
        return result


    def add_config_item(self, item, row):
        parent = self.right_grid

        name = tkinter.Label(parent, text=item['name'], anchor="w")

        parts = item['type'].split(',')
        itype = parts[0]
        widget = None

        if itype == "Combo":
            # Build
            opt_list = self.cfg_data_obj.get_cfg_item_options (item)
            current_value = self.cfg_data_obj.get_cfg_item_value (item, False)
            option_list = []
            current = None

            for idx, option in enumerate(opt_list):
                option_str   = option[0]
                try:
                    option_value = self.cfg_data_obj.get_value(option_str, len(option_str), False)
                except (ValueError, TypeError):
                    option_value = None
                    print('WARNING: Option "%s" has invalid format for "%s" !' % (option_str, item['path']))
                if option_value == current_value:
                    current = idx
                option_list.append(option[1])


            widget = ttk.Combobox(parent, value=option_list, state="readonly")
            widget.bind("<<ComboboxSelected>>", self.combo_select_changed)
            widget.unbind_class("TCombobox", "<MouseWheel>")

            if current is None:
                widget.set('Unlisted value (%s)' % item['value'])
            else:
                widget.current(current)

        elif itype in ["EditNum", "EditText"]:
            txt_val = tkinter.StringVar()
            widget = tkinter.Entry(parent, textvariable=txt_val)
            value = item['value']
            if itype == 'EditText':
                raw = self.cfg_data_obj.parse_value(value, item['length'])
                try:
                    value = raw.rstrip(b'\x00').decode('utf-8')
                    if '\x00' in value:
                        value = bytes_to_bracket_str(raw)
                except UnicodeDecodeError:
                    value = bytes_to_bracket_str(raw)
            else:
                value = value.strip('{}').strip()
            txt_val.set(value)
            widget.cfg_display_value = value
            widget.bind('<FocusOut>', self.edit_num_finished)
            widget.bind('<Return>', self.edit_num_finished)

        elif itype in ["Table"]:
            bins = self.cfg_data_obj.get_cfg_item_value(item, True)
            col_hdr = item['option'].split(',')
            widget = custom_table(parent, col_hdr, bins)

        else:
            if itype and itype not in ["Reserved", "Constant"]:
                print ("WARNING: Type '%s' is invalid for '%s' !" % (itype, item['path']))

        if widget:
            help_txt = '%s:\n%s' % (item['cname'], item['help'])
            ttp = create_tool_tip(widget, help_txt)
            self.set_object_name(name,   'LABEL_' + item['path'])
            self.set_object_name(widget, item['path'])
            name.grid(row=row, column=0, padx=10, pady=5, sticky="nsew")
            widget.grid(row=row + 1, rowspan=1, column=0, padx=10, pady=5, sticky="nsew")

    def update_config_data_on_page(self):
        self.walk_widgets_in_layout(self.right_grid,
                                 self.update_config_data_from_widget)

    def on_closing(self):
        if self.confirm_replace_configuration():
            self.master.destroy()

    @staticmethod
    def write_output(path, writer):
        path = os.path.abspath(path)
        fd, staging = tempfile.mkstemp(prefix='.cfg-', suffix='.tmp', dir=os.path.dirname(path))
        try:
            os.close(fd)
            writer(staging)
            with open(staging, 'r+b') as stream:
                os.fsync(stream.fileno())
            os.replace(staging, path)
        finally:
            if os.path.exists(staging):
                os.unlink(staging)

    def install_config_values(self, candidate, binary, path):
        # Keep the items referenced by the existing page tree.
        for item, new_item in zip(self.cfg_data_obj.get_cfg_list(), candidate.get_cfg_list()):
            item['value'] = new_item['value']
        self.saved_cfg_data_bin = bytes(binary)
        self.refresh_config_data_page()
        self.update_last_dir(path)
        self.update_file_display(path)

    def confirm_replace_configuration(self):
        if self.cfg_data_obj is None:
            return True
        try:
            self.update_config_data_on_page()
            current = self.cfg_data_obj.generate_binary_array()
        except (Exception, SystemExit) as exc:
            prompt = 'The current configuration has an invalid edit.\n\n%s\n\nDiscard the edits?' % exc
        else:
            if current == self.saved_cfg_data_bin:
                return True
            prompt = 'The current configuration has unsaved changes. Discard them?'
        return messagebox.askyesno('Unsaved Configuration', prompt, parent=self.master)



if __name__ == '__main__':
    root = tkinter.Tk()
    root.title("Config Editor")
    app = application(master=root)
    root.protocol('WM_DELETE_WINDOW', app.on_closing)
    root.mainloop()

