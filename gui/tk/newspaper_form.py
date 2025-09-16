from datetime import datetime
import threading
from tkcalendar import Calendar
import tkinter as tk
import tkinter.ttk as ttk
from gui.settings import *
from publisher.base_logger import logger
from publisher.settings import PUBLICATIONS
from publisher.newspaper_scraper import download_newspaper


class NewspaperScraperForm:
    def __init__(self, form_frame):
        page_min = 1
        page_max = 200

        self.newspaper = tk.StringVar()
        self.newspaper.set("See the publications allowed")
        self.supplement = tk.StringVar()
        self.starting_page = tk.IntVar()
        self.starting_page.set(1)
        self.publication_date = tk.StringVar()
        self.publication_date.set("%d-%d-%02d" % (datetime.now().year,
                                                  datetime.now().month,
                                                  datetime.now().day))

        form_title = ttk.Label(form_frame, text="Newspaper scraper", font=LABEL_FONT)
        newspaper_label = ttk.Label(form_frame, text="Publication:")
        self.newspaper_menu = tk.OptionMenu(form_frame, self.newspaper, *tuple(PUBLICATIONS.keys()),
                                            command=self.option_changed)
        self.newspaper_menu.config(background="#2b2b2b", foreground="#bbbbbb", highlightthickness=1, width=28)
        supplement_label = ttk.Label(form_frame, text="Supplement:")
        self.supplement_entry = ttk.Entry(form_frame, textvariable=self.supplement)
        starting_page_label = ttk.Label(form_frame, text="Starting at page:")
        self.starting_page_entry = ttk.Spinbox(form_frame, textvariable=self.starting_page,
                                               from_=page_min, to=page_max, width=3)
        calendar_label = ttk.Label(form_frame, text="Publication date:")
        self.calendar = Calendar(form_frame, textvariable=self.publication_date, selectmode='day',
                                 font="Arial 8", background="#2b2b2b", foreground='#bbbbbb',
                                 disabledbackground="#2b2b2b", bordercolor="#2b2b2b",
                                 headersbackground="#bbbbbb", normalbackground="#2b2b2b",
                                 normalforeground='#bbbbbb', headersforeground='#2b2b2b',
                                 weekendbackground='#313335', weekendforeground='#bbbbbb')
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=TITLE_PADX, pady=TITLE_PADY)
        newspaper_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.newspaper_menu.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        supplement_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.supplement_entry.grid(row=2, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        starting_page_label.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.starting_page_entry.grid(row=3, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        calendar_label.grid(row=4, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.calendar.grid(row=4, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        self.warning.grid(row=5, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=6, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=6, column=1, sticky="E", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=2)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=1)
        form_frame.grid_rowconfigure(6, weight=1)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def option_changed(self, *args):
        self.supplement_entry.delete(0, "end")
        if self.newspaper.get() in PUBLICATIONS and PUBLICATIONS[self.newspaper.get()] is not None:
            self.supplement_entry.insert(0, PUBLICATIONS[self.newspaper.get()])
            self.supplement.set(PUBLICATIONS[self.newspaper.get()])

    def accept(self):
        calendar_value = self.calendar.selection_get().strftime("%Y/%m/%d")
        supplement_value = self.supplement.get() if self.supplement.get() else None

        if self.newspaper.get() == "Click to see the publications allowed":
            self.warning.config(text="Error: you must select a publication", foreground="#ffc66d")
        else:
            self.warning.config(text="")
            kwargs = {'newspaper': self.newspaper.get(), 'supplement': supplement_value,
                      'starting_page': self.starting_page.get(), 'date': calendar_value}
            logger.info("Invoking newspaper scraper with %s" % kwargs)
            self.warning.config(text="")
            t = threading.Thread(target=download_newspaper, kwargs=kwargs)
            t.start()

    def cancel(self):
        self.newspaper.set("Click to see the publications allowed")
        self.supplement_entry.delete(0, "end")
        self.starting_page_entry.delete(0, "end")
        self.starting_page_entry.insert(0, "1")
        self.warning.config(text="")
