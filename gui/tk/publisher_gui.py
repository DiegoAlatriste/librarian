import logging
import sys
import threading
import tkinter as tk
from tkinter import ttk
from tkinter.messagebox import showinfo
from tkinter.scrolledtext import ScrolledText
from gui.settings import *
from gui.tk.book_form import BookScraperForm, GenerateIndexForm
from gui.tk.newspaper_form import NewspaperScraperForm
from gui.tk.pdf_form import FixMergedPdfForm, CreatePdfFromImageFolderForm
from gui.tk.texthandler import TextHandler
from gui.tk.utils_form import ResizingImagesFromFolderForm, MoveFullBackupForm, MoveBookBackup, \
    ChangeFileExtensionInFolderForm, FixTrackNameWithTrackNumberForm, WelcomeContent
from publisher.base_logger import logger
from publisher.book_scraper import bookmarks_explorer


class PublisherGui:
    def __init__(self):
        self.root = self.build_main_window()
        self.load_widget_styles()
        self.menu = self.build_menu()
        self.menu.configure(bg="blue")
        self.root.config(menu=self.menu)
        self.user_entry_form = None
        self.notify_progress = False
        self.area_logs_popup = None
        self.log_widget = None
        self.main_frame, self.logs_frame = self.build_frames()
        self.show_related_form(WelcomeContent)

    @staticmethod
    def build_main_window():
        root = tk.Tk()
        root.title("Publisher GUI")
        # root.overrideredirect(True)  # Remove Title bar

        # Workaround to show an icon within the title bar
        from ctypes import windll
        myappid = 'mycompany.myproduct.subproduct.version'  # arbitrary string
        windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        app_icon = tk.PhotoImage(file=r"../images/icon-bw.png")
        root.iconphoto(False, app_icon)

        # build_title_bar(root)
        # root.rowconfigure(0, weight=1)
        # root.rowconfigure(1, weight=10)
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=8)
        root.config(background='#313335')
        root.resizable(True, False)
        root.minsize(1200, 490)
        return root

    def load_widget_styles(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure("TLabel", background="#3c3f41", foreground="#bbbbbb", anchor="center")
        style.configure("TEntry", foreground="#bbbbbb", fieldbackground="#2b2b2b")
        style.configure("TButton", background="#bbbbbb", foreground="#3c3f41")
        style.configure("TSpinbox", fieldbackground="#2b2b2b", foreground="#bbbbbb", background="#777777")
        style.configure("TMenubutton", background="#3c3f41", foreground="#bbbbbb", anchor="center")

    def build_menu(self):
        menu_bar = tk.Menu(background='#3c3f41', fg='#bbbbbb')

        menu_book = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb',
                            borderwidth=1, activeborderwidth=1)
        menu_book.add_command(label="Book scraper",
                              command=lambda: self.show_related_form(BookScraperForm))
        menu_book.add_command(label="Generate index",
                              command=lambda: self.show_related_form(GenerateIndexForm))
        menu_bar.add_cascade(label="Book", menu=menu_book)

        menu_newspaper = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_newspaper.add_command(label="Newspaper scraper",
                                   command=lambda: self.show_related_form(NewspaperScraperForm))
        menu_bar.add_cascade(label="Newspaper", menu=menu_newspaper)

        menu_pdf = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_pdf.add_command(label="Create PDF from image folder",
                             command=lambda: self.show_related_form(CreatePdfFromImageFolderForm))
        menu_pdf.add_command(label="Fix merged PDFs",
                             command=lambda: self.show_related_form(FixMergedPdfForm))
        menu_bar.add_cascade(label="PDF", menu=menu_pdf)

        menu_image = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_image.add_command(label="Resizing images from folder",
                               command=lambda: self.show_related_form(ResizingImagesFromFolderForm))
        menu_bar.add_cascade(label="Image", menu=menu_image)

        menu_bookmark = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_bookmark.add_command(label="Bookmark scraper", command=self.scrape_bookmarks)
        menu_bar.add_cascade(label="Bookmark", menu=menu_bookmark)

        menu_utils = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')

        menu_audio = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_audio.add_command(label="Change extensions in folder",
                               command=lambda: self.show_related_form(ChangeFileExtensionInFolderForm))
        menu_audio.add_command(label="Fix track name",
                               command=lambda: self.show_related_form(FixTrackNameWithTrackNumberForm))
        menu_utils.add_cascade(label="Audiobook", menu=menu_audio)
        menu_backup = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_backup.add_command(label="Move full backup",
                                command=lambda: self.show_related_form(MoveFullBackupForm))
        menu_backup.add_command(label="Move EPUB backup",
                                command=lambda: self.show_related_form(MoveBookBackup))
        menu_utils.add_cascade(label="Backup", menu=menu_backup)
        menu_test = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_test.add_command(label="Generate UUID", command=self.generate_uuid)
        menu_test.add_command(label="Transformers")
        menu_test.add_command(label="Template manager")
        menu_test.add_command(label="Generate EPUB", command=self.show_epub_generator)
        menu_utils.add_cascade(label="Tests", menu=menu_test)
        menu_bar.add_cascade(label="Utils", menu=menu_utils)

        # img = PhotoImage(file="../images/salir.gif")
        # menu_archivo.add_command(label="Salir", image=img, compound="left", command=exit_app)
        # barra_menus.add_cascade(label="Archivo", menu=menu_archivo)

        menu_help = tk.Menu(tearoff=0, background='#3c3f41', fg='#bbbbbb')
        menu_help.add_command(label="Welcome message", command=self.show_welcome_message)
        menu_help.add_command(label="Clean log panel", command=self.clear_log_panel)
        menu_help.add_command(label="User manual", command=self.show_manual)
        menu_help.add_command(label="About Publisher App", command=self.show_about)
        menu_bar.add_cascade(label="Help", menu=menu_help)

        return menu_bar

    def build_menu_popup(self, event):
        try:
            self.area_logs_popup.tk_popup(event.x_root, event.y_root, 0)
        finally:
            self.area_logs_popup.grab_release()

    def build_frames(self):
        frame_form = tk.Frame(self.root, background="#3c3f41")
        frame_logs = tk.Frame(self.root)

        frame_form.grid(row=0, column=0, sticky="news", padx=20, pady=FRAME_PADY)
        # area_form = Text(frame_form, padx=2, pady=2, bd=5)
        # area_form.pack(expand=True, fill="both")
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)

        frame_logs.grid(row=0, column=1, sticky="NEWS", padx=(0, 20), pady=FRAME_PADY)
        # Color scheme:  INFO   WARNING ERROR  PROCESS_END
        # Bright scheme: ffc66d fefb5c  f23300 64be32
        # Soft scheme:   e9c46a f4a261  e76f51 2a9d8f
        # Solid scheme:  f5bb00 d76a03  bf3100 8ea604  [INFO2: ec9f05]
        self.log_widget = ScrolledText(frame_logs, padx=10, pady=2, state="disabled",
                                       bd=5, background="#2b2b2b", foreground="#f5bb00")
        self.log_widget.tag_config(TAG_PROCESS_END, foreground=COLOR_PROCESS_END)
        self.log_widget.tag_config(TAG_WARNING, foreground=COLOR_WARNING)
        self.log_widget.tag_config(TAG_ERROR, foreground=COLOR_ERROR)
        self.area_logs_popup = tk.Menu(self.log_widget, tearoff=0)
        self.area_logs_popup.add_command(label="Clear", command=self.clear_log_panel)
        self.area_logs_popup.add_separator()
        self.area_logs_popup.add_command(label="Remove selection", command=self.remove_selection_log_panel)
        self.area_logs_popup.add_separator()
        self.area_logs_popup.add_command(label="Copy", command=self.copy_log_panel_to_clipboard)
        self.log_widget.bind('<<Change>>', self.on_log_viewer_changed)
        self.log_widget.bind("<Button-3>", self.build_menu_popup)
        self.log_widget.pack(expand=True, fill="both", side="left")
        logger.debug("Logs widget created: <%s>" % self.log_widget.winfo_class())

        # Add the handler to logger
        text_handler = TextHandler(self.log_widget)
        gui_logger = logging.getLogger()
        text_handler.formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
        gui_logger.addHandler(text_handler)

        return frame_form, frame_logs

    @staticmethod
    def scrape_bookmarks():
        t = threading.Thread(target=bookmarks_explorer)
        t.daemon = True
        t.start()

    @staticmethod
    def generate_uuid():
        def invoke_uuid():
            import uuid
            logger.info("Function <xxx> took <...> seconds")
            logger.info(uuid.uuid1().urn)
            logger.warning(uuid.uuid1().urn)
            logger.error(uuid.uuid1().urn)

        t = threading.Thread(target=invoke_uuid)
        t.start()

    def start(self):
        self.root.mainloop()

    def stop(self):
        self.root.destroy()

    def update_notify_progress(self):
        self.notify_progress = callable(getattr(self.user_entry_form, "notify_progress", None))

    def show_related_form(self, form_class):
        destroy_all_widgets_in_component(self.main_frame)
        inner_frame_form = tk.Frame(self.main_frame, background="#3c3f41")
        inner_frame_form.pack(expand=True, fill="both")
        self.user_entry_form = form_class(inner_frame_form)
        self.update_notify_progress()

    @staticmethod
    def show_about():
        showinfo("About Publisher GUI", "Pending...")

    @staticmethod
    def show_manual():
        for thread in threading.enumerate():
            if "Thread-" in thread.name:
                print(thread.name)

        showinfo("User manual", "Pending...")

    def show_welcome_message(self):
        self.show_related_form(WelcomeContent)

    def clear_log_panel(self):
        self.log_widget.configure(state='normal')
        self.log_widget.delete('1.0', tk.END)
        self.log_widget.configure(state='disabled')

    def remove_selection_log_panel(self):
        self.log_widget.configure(state='normal')
        self.log_widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
        self.log_widget.configure(state='disabled')

    def copy_log_panel_to_clipboard(self):
        content = self.log_widget.get(1.0, tk.END)
        self.root.clipboard_clear()
        self.root.clipboard_append(content)

    @staticmethod
    def show_epub_generator():
        showinfo("EPUB generator", "Require book, template and output folders.\nPending...")

    def on_log_viewer_changed(self, e):
        current_log_content = e.widget.get("end-2c linestart", "end-2c lineend")
        # log_widget.configure(state='normal')
        # log_widget.delete('1.0', tk.END)
        # log_widget.configure(state='disabled')

        import re
        regex = r"Progress: <(\d+\.\d+)%>"
        matches = re.search(regex, current_log_content)
        if matches:
            if self.notify_progress:
                self.user_entry_form.notify_progress(matches.group(1))


def destroy_all_widgets_in_component(component):
    for x in component.winfo_children():
        x.destroy()


if __name__ == "__main__":
    import os
    args = [x for x in sys.argv if '=' not in x]
    kwargs = {x.split('=')[0]: x.split('=')[1] for x in sys.argv if '=' in x}
    logger.info("Invoking PublisherGui [Tk] with args <%s> and kwargs <%s>" % (args, kwargs))
    # logger.info("Invoking PublisherGui using env_vars <%s>" % os.environ.items())
    if "working_dir" in kwargs:
        os.chdir(r"%s" % kwargs['working_dir'])
        logger.info("Setting working dir @ <%s>" % os.getcwd())
    app = PublisherGui()
    app.start()
