import threading
import tkinter as tk
from tkinter.scrolledtext import ScrolledText
import tkinter.ttk as ttk
from gui.settings import *
from gui.tk.utils import select_folder
from publisher.base_logger import logger
from publisher.settings import STORE_FOLDER
from publisher.utils import fix_merged_pdf_from_folder, create_pdf_from_folder_with_index


class CreatePdfFromImageFolderForm:
    def __init__(self, form_frame):
        self.folder = tk.StringVar()
        self.title = tk.StringVar()

        form_title = ttk.Label(form_frame, text="Create PDF from image folder with TOC", font=LABEL_FONT)
        folder_label = ttk.Label(form_frame, text="Folder:")
        folder_button = ttk.Button(form_frame, text="Select folder",
                                   command=lambda: select_folder(self.folder, "Images"))
        title_label = ttk.Label(form_frame, text="Title:")
        title_entry = ttk.Entry(form_frame, textvariable=self.title, width=40)
        toc_label = ttk.Label(form_frame, text="Table of contents:")
        self.toc_entry = ScrolledText(form_frame, wrap=tk.WORD, width=30, height=8,
                                      bd=5, background="#2b2b2b", foreground="#bbbbbb")
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=TITLE_PADX, pady=TITLE_PADY)
        folder_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        folder_button.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        title_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        title_entry.grid(row=2, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY, ipadx=2, ipady=2)
        toc_label.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.toc_entry.grid(row=3, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        self.warning.grid(row=4, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=5, column=0, sticky="w", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=5, column=1, sticky="e", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=2)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=2)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def accept(self):
        if self.folder.get() in [STORE_FOLDER, '']:
            self.warning.config(text="Error: you must select a folder containing a list of images",
                                foreground="#ffc66d")
        else:
            args = [r"%s" % self.folder.get().replace("/", "\\"),
                    self.title.get(),
                    eval(self.toc_entry.get("1.0", "end-1c"))]
            logger.info("Invoking pdf creator from folder with args=%s" % args)
            t = threading.Thread(target=create_pdf_from_folder_with_index, args=args)
            t.start()

    def cancel(self):
        self.folder.set(STORE_FOLDER)
        self.title.set("")
        self.toc_entry.delete('1.0', tk.END)
        self.warning.config(text="")


class FixMergedPdfForm:
    def __init__(self, form_frame):
        self.folder = tk.StringVar()

        form_title = ttk.Label(form_frame, text="Merged PDF fixer", font=LABEL_FONT)
        folder_label = ttk.Label(form_frame, text="Folder:", width=30)
        folder_button = ttk.Button(form_frame, text="Select folder",
                                   command=lambda: select_folder(self.folder, "PDFs"))
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=TITLE_PADX, pady=TITLE_PADY)
        folder_label.grid(row=1, column=0, sticky="e", padx=LABEL_PADX, pady=LABEL_PADY)
        folder_button.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        self.warning.grid(row=2, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=3, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=3, column=1, sticky="E", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=3)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=3)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def accept(self):
        if self.folder.get() in [STORE_FOLDER, '']:
            self.warning.config(text="Error: you must select a folder containing a list of PDFs",
                                foreground="#ffc66d")
        else:
            args = [self.folder.get()]
            logger.info("Invoking merged PDFs fixer with args=%s" % args)
            self.warning.config(text="")
            t = threading.Thread(target=fix_merged_pdf_from_folder, args=args)
            t.start()

    def cancel(self):
        self.folder.set(STORE_FOLDER)
        self.warning.config(text="")
