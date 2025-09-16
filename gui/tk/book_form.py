import threading
import tkinter as tk
from tkinter import filedialog, simpledialog
import tkinter.ttk as ttk
from gui.settings import *
from publisher.base_logger import logger
from publisher.book_scraper import download_book
from publisher.settings import STANDARD_BOOK, AUDIO_BOOK, PDF_BOOK, FIXED_FORMAT_BOOK, STORE_FOLDER, \
    REGEX_ALLOWED_FOR_INDEX_GENERATOR
from publisher.transformers import generate_index



class BookScraperForm:
    def __init__(self, form_frame):
        position_min = 1
        position_max = 6
        self.formats = {STANDARD_BOOK: "EPUB", AUDIO_BOOK: "AUDIOBOOK", PDF_BOOK: "PDF",
                        FIXED_FORMAT_BOOK: "FIXED FORMAT EPUB"}
        self.format = tk.StringVar()
        self.format_key = None
        self.format.set("Select a book format first")
        self.preview_enabled = tk.StringVar()
        self.preview_enabled.set("Disabled")
        self.preview = tk.StringVar()
        self.position = tk.IntVar()
        self.position.set(1)
        self.progress = tk.DoubleVar()
        self.progress.set(0.0)

        form_title = ttk.Label(form_frame, text="Book scraper", font=LABEL_FONT)
        format_label = ttk.Label(form_frame, text="Format:")
        self.format_menu = tk.OptionMenu(form_frame, self.format, *tuple(self.formats.values()),
                                         command=self.option_changed)
        self.format_menu.config(width=20)
        self.format_menu.config(background="#2b2b2b", foreground="#bbbbbb", highlightthickness=1)
        position_label = ttk.Label(form_frame, text="Position:")
        self.position_entry = ttk.Spinbox(form_frame, from_=position_min, to=position_max,
                                          textvariable=self.position, width=3)
        self.preview_entry = ttk.Entry(form_frame, state="disabled", textvariable=self.preview)
        preview_menu = ttk.Menubutton(form_frame, text="Preview:")
        preview_menu.menu = tk.Menu(preview_menu, tearoff=0)
        preview_menu.menu.add_command(label="Enabled", command=self.enable)
        preview_menu.menu.add_command(label="Disabled", command=self.disable)
        preview_menu["menu"] = preview_menu.menu
        self.progress_bar = ttk.Progressbar(form_frame, variable=self.progress)
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="wens", padx=TITLE_PADX, pady=TITLE_PADY)
        format_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.format_menu.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY, ipadx=2)
        position_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.position_entry.grid(row=2, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        preview_menu.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.preview_entry.grid(row=3, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY,
                                ipadx=5, ipady=5)
        self.progress_bar.grid(row=4, column=0, columnspan=2, sticky="news",
                               padx=PROGRESS_PADX, pady=PROGRESS_PADY)
        self.progress_bar.grid_forget()  # TODO: Workaround?
        self.warning.grid(row=5, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=6, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=6, column=1, sticky="E", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=3)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=2)
        form_frame.grid_rowconfigure(6, weight=3)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def option_changed(self, *args):
        keys = [key for key, val in self.formats.items() if val == self.format.get()]
        self.format_key = keys[0] if len(keys) == 1 else None

    def notify_progress(self, progress):
        self.progress.set(float(progress))

    def accept(self):
        if self.format.get() not in self.formats.values():
            self.warning.config(text="Error: you must select a book format", foreground="#ffc66d")
        else:
            self.progress.set(0)
            kwargs = {'book_index': self.position.get() - 1, 'book_format': self.format_key}
            if self.preview_enabled.get() == "Enabled":
                kwargs['preview_url'] = self.preview.get()

            self.progress_bar.grid(row=4, column=0, columnspan=2, sticky="news", padx=10, pady=10)
            logger.info("Invoking book scraper with %s" % kwargs)
            self.warning.config(text="")
            t = threading.Thread(target=download_book, kwargs=kwargs)
            t.start()

    def cancel(self):
        self.format.set("Select a book format first")
        self.format_key = None
        self.progress.set(0)
        self.warning.config(text="")

    def enable(self):
        self.preview_enabled.set("Enabled")
        self.preview_entry.configure(state="normal")

    def disable(self):
        self.preview_enabled.set("Disabled")
        self.preview_entry.configure(state="disabled")


class GenerateIndexForm:
    def __init__(self, form_frame):
        starting_min = 1
        starting_max = 10

        self.index_file_path = tk.StringVar()
        self.index_file_path.set(STORE_FOLDER)
        self.starting_from = tk.IntVar()
        self.starting_from.set(1)
        self.regex_element = tk.StringVar()
        self.regex_element.set("Select a HTML tag first")
        self.plus_ico = tk.PhotoImage(file=r'../images/plus-grey.png')

        form_title = ttk.Label(form_frame, text="Book index generator", font=LABEL_FONT)
        file_label = ttk.Label(form_frame, text="Index file:")
        self.file_button = ttk.Button(form_frame, text="Select file", command=self.select_index_file)
        starting_label = ttk.Label(form_frame, text="Starting index from:")
        self.starting_entry = ttk.Spinbox(form_frame, textvariable=self.starting_from, from_=starting_min,
                                          to=starting_max)
        regex_element_label = ttk.Label(form_frame, text="Regex element tag:")
        self.regex_element_menu = tk.OptionMenu(form_frame, self.regex_element,
                                                *REGEX_ALLOWED_FOR_INDEX_GENERATOR)
        self.regex_element_menu.config(width=20)
        self.regex_element_menu.config(background="#2b2b2b", foreground="#bbbbbb", highlightthickness=1)
        style_level1_label = ttk.Label(form_frame, text="Styles for level 1:", image=self.plus_ico,
                                       compound=tk.RIGHT)
        self.style_level1 = tk.Listbox(form_frame, selectmode="multiple", height=3, exportselection=0)
        scrollbar1 = tk.Scrollbar(form_frame)
        scrollbar1.config(command=self.style_level1.yview)
        self.style_level1.config(background="#2b2b2b", foreground="#bbbbbb", yscrollcommand=scrollbar1.set)
        style_level1_label.bind("<Button-1>", lambda e: self.add_style(self.style_level1))
        style_level2_label = ttk.Label(form_frame, text="Styles for level 2:", image=self.plus_ico,
                                       compound=tk.RIGHT)
        self.style_level2 = tk.Listbox(form_frame, selectmode="multiple", height=3, exportselection=0)
        scrollbar2 = tk.Scrollbar(form_frame)
        scrollbar2.config(command=self.style_level2.yview)
        self.style_level2.config(background="#2b2b2b", foreground="#bbbbbb", yscrollcommand=scrollbar2.set)
        style_level2_label.bind("<Button-1>", lambda e: self.add_style(self.style_level2))
        style_level3_label = ttk.Label(form_frame, text="Styles for level 3:", image=self.plus_ico,
                                       compound=tk.RIGHT)
        self.style_level3 = tk.Listbox(form_frame, selectmode="multiple", height=3, exportselection=0)
        scrollbar3 = tk.Scrollbar(form_frame)
        scrollbar3.config(command=self.style_level3.yview)
        self.style_level3.config(background="#2b2b2b", foreground="#bbbbbb", yscrollcommand=scrollbar3.set)
        style_level3_label.bind("<Button-1>", lambda e: self.add_style(self.style_level3))
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=3, sticky="news", padx=TITLE_PADX, pady=TITLE_PADY)
        file_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.file_button.grid(row=1, column=1, columnspan=2, sticky="w", pady=INPUT_PADY)
        starting_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.starting_entry.grid(row=2, column=1, columnspan=2, sticky="w", pady=INPUT_PADY)
        regex_element_label.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.regex_element_menu.grid(row=3, column=1, columnspan=2, sticky="w",
                                     padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY)

        style_level1_label.grid(row=4, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.style_level1.grid(row=4, column=1, sticky="ew", pady=INPUT_PADY, ipadx=2)
        scrollbar1.grid(row=4, column=2, sticky="w", padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY)
        style_level2_label.grid(row=5, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.style_level2.grid(row=5, column=1, sticky="ew", pady=INPUT_PADY, ipadx=2)
        scrollbar2.grid(row=5, column=2, sticky="w", padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY)
        style_level3_label.grid(row=6, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.style_level3.grid(row=6, column=1, sticky="ew", pady=INPUT_PADY, ipadx=2)
        scrollbar3.grid(row=6, column=2, sticky="w", padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY)

        self.warning.grid(row=7, column=0, columnspan=3, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=8, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=8, column=1, columnspan=2, sticky="E",
                           padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=1)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=1)
        form_frame.grid_rowconfigure(6, weight=1)
        form_frame.grid_rowconfigure(7, weight=1)
        form_frame.grid_rowconfigure(8, weight=1)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=6)
        form_frame.grid_columnconfigure(2, weight=1)

        for style in DEFAULT_LEVEL_1_STYLES:
            self.style_level1.insert(tk.END, style)
        for style in DEFAULT_LEVEL_2_STYLES:
            self.style_level2.insert(tk.END, style)
        for style in DEFAULT_LEVEL_3_STYLES:
            self.style_level3.insert(tk.END, style)

    def select_index_file(self):
        filetypes = (('HTML file', ('*.html', '*.htm', '*.xhtml')), ('All files', '*.*'))
        selected_file = filedialog.askopenfilename(initialdir=STORE_FOLDER, filetypes=filetypes,
                                                   defaultextension=".xhtml",
                                                   title="Select the HTML file containing the index")
        self.index_file_path.set(selected_file)

    def accept(self):
        if not self.index_file_path.get() or len(self.style_level1.curselection()) == 0:
            self.warning.config(text="Error: you must select at least an index file and a first level style",
                                foreground="#ffc66d")
        else:
            kwargs = {'start_index_from': self.starting_from.get(), 'regex_key': self.regex_element.get()}
            styles = []
            if len(self.style_level1.curselection()) > 0:
                styles.append([self.style_level1.get(i) if self.style_level1.get(i) != 'NONE' else None
                               for i in self.style_level1.curselection()])
            if len(self.style_level2.curselection()) > 0:
                styles.append([self.style_level2.get(i) if self.style_level2.get(i) != 'NONE' else None
                               for i in self.style_level2.curselection()])
            if len(self.style_level3.curselection()) > 0:
                styles.append([self.style_level3.get(i) if self.style_level3.get(i) != 'NONE' else None
                               for i in self.style_level3.curselection()])
            args = [self.index_file_path.get(), styles]
            logger.info("Invoking book index generator with args=%s and kargs=%s" % (args, kwargs))
            self.warning.config(text="")
            t = threading.Thread(target=generate_index, args=args, kwargs=kwargs)
            t.start()

    def cancel(self):
        # self.format.set("Select a book format first")
        # self.format_key = None
        # self.progress.set(0)
        self.warning.config(text="")

    @staticmethod
    def add_style(widget):
        user_entry = simpledialog.askstring("Adding styles", "Enter new style:")
        values = widget.get(0, tk.END)
        if user_entry not in values:
            widget.insert(0, user_entry)
