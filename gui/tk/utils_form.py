import threading
import tkinter as tk
import tkinter.ttk as ttk
from gui.settings import *
from gui.tk.utils import select_folder
from publisher.base_logger import logger
from publisher.settings import STORE_FOLDER
from publisher.utils import resize_images_in_folder, undo_resize_images_in_folder, is_valid_folder


class ResizingImagesFromFolderForm:
    def __init__(self, form_frame):
        self.folder = tk.StringVar()
        self.folder.set(STORE_FOLDER)
        self.resize_factor = tk.IntVar()
        self.resize_factor.set(75)
        self.size_limit = tk.IntVar()
        self.size_limit.set(50)
        self.undo = tk.BooleanVar()
        self.undo.set(False)

        form_title = ttk.Label(form_frame, text="Image resizer", font=LABEL_FONT)
        folder_label = ttk.Label(form_frame, text="Folder:")
        folder_button = ttk.Button(form_frame, text="Folder",
                                   command=lambda: select_folder(self.folder, "Images"))
        self.resize_factor_label = ttk.Label(form_frame, text="Resize factor (0-99%):")
        self.resize_factor_scale = ttk.Scale(form_frame, variable=self.resize_factor, from_=50, to=99,
                                             command=self.change_resize_factor)
        self.size_limit_label = ttk.Label(form_frame, text="Size limit (in KB):")
        self.size_limit = ttk.Scale(form_frame, variable=self.size_limit, from_=25, to=100,
                                    command=self.change_size_limit)
        undo_label = ttk.Label(form_frame, text="Undo resizing?")
        self.undo_check = ttk.Checkbutton(form_frame, variable=self.undo, command=self.change_undo_resize)
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=TITLE_PADX, pady=TITLE_PADY)
        folder_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        folder_button.grid(row=1, column=1, sticky="w", padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY)
        self.resize_factor_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.resize_factor_scale.grid(row=2, column=1, sticky="ew",
                                      padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY)
        self.size_limit_label.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.size_limit.grid(row=3, column=1, sticky="ew", padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY)
        undo_label.grid(row=4, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        self.undo_check.grid(row=4, column=1, sticky="w", padx=INPUT_JUST_RIGHT_PADX, pady=INPUT_PADY,
                             ipadx=2, ipady=2)
        self.warning.grid(row=5, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=6, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=6, column=1, sticky="E", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        self.change_resize_factor(None)
        self.change_size_limit(None)

        form_frame.grid_rowconfigure(0, weight=2)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=1)
        form_frame.grid_rowconfigure(6, weight=2)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

        self.change_undo_resize()

    def change_size_limit(self, e):
        logger.debug("Event <%s>" % e)
        self.size_limit_label.config(text="Size limit (%d KB):" % self.size_limit.get())

    def change_resize_factor(self, e):
        logger.debug("Event <%s>" % e)
        self.resize_factor_label.config(text="Resize factor (%d%%):" % self.resize_factor.get())

    def change_undo_resize(self):
        check_text = "Yes (undoing)" if self.undo.get() else "No (resizing)"
        self.undo_check.config(text=check_text)

    def accept(self):
        if self.folder.get() == STORE_FOLDER:
            self.warning.config(text="Error: you must select a folder containing images",
                                foreground="#ffc66d")
        else:
            args = [r"%s" % self.folder.get()]
            if self.undo.get():
                logger.info("Invoking undo image resizer with args=%s" % args)
                self.warning.config(text="")
                t = threading.Thread(target=undo_resize_images_in_folder, args=args)
                t.start()
            else:
                self.size_limit.set(int(self.size_limit.get()))
                kwargs = {'resize_factor': self.resize_factor.get()/100.0,
                          'size_limit': int(self.size_limit.get())}
                logger.info("Invoking image resizer with args=%s kwargs=%s" % (args, kwargs))
                self.warning.config(text="")
                t = threading.Thread(target=resize_images_in_folder, args=args, kwargs=kwargs)
                t.start()

    def cancel(self):
        self.folder.set(STORE_FOLDER)
        self.resize_factor.set(75)
        self.size_limit.set(50)
        self.warning.config(text="")


class ChangeFileExtensionInFolderForm:
    def __init__(self, form_frame):
        self.folder = tk.StringVar()
        self.folder.set(STORE_FOLDER)
        self.old_extension = tk.StringVar()
        self.old_extension.set("mp4")
        self.new_extension = tk.StringVar()
        self.new_extension.set("m4a")

        form_title = ttk.Label(form_frame, text="Change file extension in folder", font=LABEL_FONT)
        folder_label = ttk.Label(form_frame, text="Folder:")
        folder_button = ttk.Button(form_frame, text="Select folder",
                                   command=lambda: select_folder(self.folder, "Files to rename"))
        old_extension_label = ttk.Label(form_frame, text="Old extension:")
        old_extension_entry = ttk.Entry(form_frame, textvariable=self.old_extension)
        new_extension_label = ttk.Label(form_frame, text="New extension:")
        new_extension_entry = ttk.Entry(form_frame, textvariable=self.new_extension)
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=LABEL_PADX, pady=LABEL_PADY)
        folder_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        folder_button.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        old_extension_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        old_extension_entry.grid(row=2, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        new_extension_label.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        new_extension_entry.grid(row=3, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        self.warning.grid(row=4, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=5, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=5, column=1, sticky="E", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=2)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=2)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def accept(self):
        if self.folder.get() == STORE_FOLDER or self.old_extension.get() == "" or \
                self.new_extension.get() == "":
            self.warning.config(text="Error: you must select a folder containing files and the extensions",
                                foreground="#ffc66d")
        else:
            args = [self.folder.get(), self.old_extension.get(), self.new_extension.get()]
            logger.info("Invoking file extension changer in folder with args=%s" % args)
            self.warning.config(text="")
            # t = threading.Thread(target=change_file_extension_in_folder, args=args)
            # t.start()

    def cancel(self):
        self.folder.set(STORE_FOLDER)
        self.old_extension.set("")
        self.new_extension.set("")
        self.warning.config(text="")


class FixTrackNameWithTrackNumberForm:
    def __init__(self, form_frame):
        self.folder = tk.StringVar()
        self.folder.set(STORE_FOLDER)

        form_title = ttk.Label(form_frame, text="Track name fixer with track number", font=LABEL_FONT)
        folder_label = ttk.Label(form_frame, text="Folder:", width=20)
        folder_button = ttk.Button(form_frame, text="Select folder",
                                   command=lambda: select_folder(self.folder, "Audio files"))
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=LABEL_PADX, pady=LABEL_PADY)
        folder_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        folder_button.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        self.warning.grid(row=2, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=3, column=0, sticky="w", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=3, column=1, sticky="e", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=3)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=3)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def accept(self):
        if self.folder.get() == STORE_FOLDER:
            self.warning.config(text="Error: you must select a folder containing audio tracks",
                                foreground="#ffc66d")
        else:
            args = [self.folder.get()]
            logger.info("Invoking track number fixer with args=%s" % args)
            self.warning.config(text="")
            # t = threading.Thread(target=fix_track_name_with_track_number, args=args)
            # t.start()

    def cancel(self):
        self.folder.set(STORE_FOLDER)
        self.warning.config(text="")


class MoveBookBackup:
    def __init__(self, form_frame):
        self.book_folder = tk.StringVar()
        self.book_folder.set(STORE_FOLDER)
        self.backup_folder = tk.StringVar()
        self.backup_folder.set(STORE_FOLDER)
        self.library_folder = tk.StringVar()
        self.library_folder.set(STORE_FOLDER)

        form_title = ttk.Label(form_frame, text="Book backup mover", font=LABEL_FONT)
        book_folder_label = ttk.Label(form_frame, text="Book folder:", width=20)
        book_folder_button = ttk.Button(form_frame, text="Select folder",
                                        command=lambda: select_folder(self.book_folder, "Book"))
        backup_folder_label = ttk.Label(form_frame, text="Backup folder:")
        backup_folder_button = ttk.Button(form_frame, text="Select folder",
                                          command=lambda: select_folder(self.book_folder, "Backup"))
        library_folder_label = ttk.Label(form_frame, text="Library folder:")
        library_folder_button = ttk.Button(form_frame, text="Select folder",
                                           command=lambda: select_folder(self.book_folder, "Library"))
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=LABEL_PADX, pady=LABEL_PADY)
        book_folder_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        book_folder_button.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        backup_folder_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        backup_folder_button.grid(row=2, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        library_folder_label.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        library_folder_button.grid(row=3, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        self.warning.grid(row=4, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=5, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=5, column=1, sticky="E", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=2)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=2)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def accept(self):
        if not is_valid_folder(self.book_folder.get()) or not is_valid_folder(self.backup_folder.get()) or \
           not is_valid_folder(self.library_folder.get()):
            self.warning.config(text="Error: you must select three folders", foreground="#ffc66d")
        else:
            args = [self.book_folder.get(), self.backup_folder.get(), self.library_folder.get()]
            logger.info("Invoking book backup mover with args=%s" % args)
            self.warning.config(text="")
            # t = threading.Thread(target=move_book_backup, args=args)
            # t.start()

    def cancel(self):
        self.book_folder.set(STORE_FOLDER)
        self.backup_folder.set(STORE_FOLDER)
        self.library_folder.set(STORE_FOLDER)
        self.warning.config(text="")


class MoveFullBackupForm:
    def __init__(self, form_frame):
        self.epub_folder = tk.StringVar()
        self.epub_folder.set(STORE_FOLDER)
        self.backup_folder = tk.StringVar()
        self.backup_folder.set(STORE_FOLDER)
        self.epub_library_folder = tk.StringVar()
        self.epub_library_folder.set(STORE_FOLDER)
        self.audiobook_folder = tk.StringVar()
        self.audiobook_folder.set(STORE_FOLDER)

        form_title = ttk.Label(form_frame, text="Full backup mover", font=LABEL_FONT)
        epub_folder_label = ttk.Label(form_frame, text="EPUB folder:", width=20)
        epub_folder_button = ttk.Button(form_frame, text="Select folder",
                                        command=lambda: select_folder(self.epub_folder, "EPUB"))
        backup_folder_label = ttk.Label(form_frame, text="Backup folder:")
        backup_folder_button = ttk.Button(form_frame, text="Select folder",
                                          command=lambda: select_folder(self.backup_folder, "Backup"))
        library_folder_label = ttk.Label(form_frame, text="Library folder:")
        library_folder_button = ttk.Button(form_frame, text="Select folder",
                                           command=lambda: select_folder(self.epub_library_folder,
                                                                         "EPUB library"))
        audiobook_folder_label = ttk.Label(form_frame, text="Audiobooks folder:")
        audiobook_folder_button = ttk.Button(form_frame, text="Select folder",
                                             command=lambda: select_folder(self.audiobook_folder,
                                                                           "Audiobook"))
        self.warning = ttk.Label(form_frame, text="", justify="left")
        accept_button = ttk.Button(form_frame, text="ACCEPT", command=self.accept)
        cancel_button = ttk.Button(form_frame, text="CANCEL", command=self.cancel)

        form_title.grid(row=0, column=0, columnspan=2, sticky="news", padx=LABEL_PADX, pady=LABEL_PADY)
        epub_folder_label.grid(row=1, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        epub_folder_button.grid(row=1, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        backup_folder_label.grid(row=2, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        backup_folder_button.grid(row=2, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        library_folder_label.grid(row=3, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        library_folder_button.grid(row=3, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        audiobook_folder_label.grid(row=4, column=0, sticky="w", padx=LABEL_PADX, pady=LABEL_PADY)
        audiobook_folder_button.grid(row=4, column=1, sticky="w", padx=INPUT_PADX, pady=INPUT_PADY)
        self.warning.grid(row=5, column=0, columnspan=2, sticky="ew", padx=WARNING_PADX, pady=WARNING_PADY)
        accept_button.grid(row=6, column=0, sticky="W", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)
        cancel_button.grid(row=6, column=1, sticky="E", padx=FINAL_BUTTON_PADX, pady=FINAL_BUTTON_PADY)

        form_frame.grid_rowconfigure(0, weight=2)
        form_frame.grid_rowconfigure(1, weight=1)
        form_frame.grid_rowconfigure(2, weight=1)
        form_frame.grid_rowconfigure(3, weight=1)
        form_frame.grid_rowconfigure(4, weight=1)
        form_frame.grid_rowconfigure(5, weight=1)
        form_frame.grid_rowconfigure(6, weight=2)
        form_frame.grid_columnconfigure(0, weight=3)
        form_frame.grid_columnconfigure(1, weight=7)

    def accept(self):
        if not is_valid_folder(self.epub_folder.get()) or \
           not is_valid_folder(self.backup_folder.get()) or \
           not is_valid_folder(self.epub_library_folder.get()) or \
           not is_valid_folder(self.audiobook_folder.get()):
            self.warning.config(text="Error: you must select four folders",
                                foreground="#ffc66d")
        else:
            kwargs = {"epub_folder": self.epub_folder.get(),
                      "backup_folder": self.backup_folder.get(),
                      "epub_library_folder": self.epub_library_folder.get(),
                      "audiobook_folder": self.audiobook_folder.get()}
            logger.info("Invoking full backup mover with kwargs=%s" % kwargs)
            # t = threading.Thread(target=move_full_backup, kwargs=kwargs)
            # t.start()

    def cancel(self):
        self.warning.config(text="")


class WelcomeContent:
    def __init__(self, content_frame):
        content_title = ttk.Label(content_frame, text="Welcome to Publisher GUI", font=LABEL_FONT)
        app_image = tk.PhotoImage(file=r"../images/welcome.png")
        content_image = ttk.Label(content_frame, image=app_image, padding=5)
        content_title.grid(row=0, column=0, sticky="news", padx=LABEL_PADX, pady=LABEL_PADY)
        content_image.grid(row=1, column=0, sticky="news", padx=LABEL_PADX, pady=(0, 40))
        # TODO: Workaround to keep frame content centered after maximizing the window
        content_frame.grid_rowconfigure(0, weight=1)
        content_frame.grid_rowconfigure(0, weight=8)
        content_frame.grid_columnconfigure(0, weight=1)
        # TODO: Workaround to force the image in Label to be visible
        content_image.img_ref = app_image


class GenerateEpubForm:
    def __init__(self, form_frame):
        """
    template_folder = "D:\\Libros\\ePub\\Templates"
    output_folder = "D:\\Libros\\ePub\\92ddfc38-73f4-11e9-b8e8-b8ac6f0c4454"
    book_folder = "D:\\Libros\\ePub\\LAKOFF, George - No pienses en un elefante Lenguaje y debate político"
    book_info = BookInfo(None, None, None) # TODO: Fix it
    generator = EpubGenerator(template_folder, output_folder, book_folder, book_info)
    # generator.write_book()
    generator.clean()
        :param form_frame:
        """
        pass
