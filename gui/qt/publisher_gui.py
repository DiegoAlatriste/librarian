import html
import logging
import re
import sys
import time
from playsound3 import playsound
from PyQt5.QtCore import QSize, pyqtSlot, pyqtSignal, QThread, QMutex, Qt
from PyQt5.QtGui import QIcon, QPixmap, QCursor
from PyQt5.QtWidgets import (QApplication, QMainWindow, QStatusBar, QAction, QToolBar, QStackedWidget,
                             QGridLayout, QWidget, QPlainTextEdit, QMessageBox, QToolButton, QActionGroup)
import qdarktheme
from gui.settings import *
from gui.qt.book_form import BookScraperForm, GenerateIndexForm, NewResourcesRadarForm
from gui.qt.newspaper_form import NewspaperScraperForm
from gui.qt.pdf_form import CreatePdfFromImageFolderForm, FixMergedPdfForm, CreatePdfFromImageFolderWithWatermarkForm
from gui.qt.texthandler import QPlainTextEditLogger
from gui.qt.utils import create_monospace_font, Worker
from gui.qt.utils_form import (WelcomeContentForm, ResizingImagesFromFolderForm,
                               ChangeFileExtensionInFolderForm, FixTrackNameWithTrackNumberForm,
                               MoveAudioBookBackup, MoveEbookBackupForm, GenerateIndexForMarkdownForm)
from publisher.base_logger import logger
from publisher.book_scraper import bookmarks_explorer, history_explorer
from publisher.settings import USERS
from publisher.utils import generate_random_urn, find_matching_files_in_folder_and_subfolders


class PublisherGUI(QMainWindow):
    progressSignal = pyqtSignal(str)

    def __init__(self):
        # enable_hi_dpi() must be called before the instantiation of QApplication.
        # For Qt6 bindings, HiDPI “just works” without using this function.
        # qdarktheme.enable_hi_dpi()
        super().__init__()
        self.stacked_panel = QStackedWidget()
        self.logger_widget = None
        self.log_handler = None
        self.mutex = QMutex()
        self.thread = None
        self.worker = None
        self.status_icon = None
        self.status_icon_ok = None
        self.status_icon_busy = None
        self.user = USERS[0]
        # Long process status tuple = (STATUS_ID, function, args, kwargs)
        self.long_process_status = (LONG_RUNNING_PROCESS_STATUS_IDLE, None, None, None)
        self.forms = []
        self.initializeUI()

    def initializeUI(self):
        """
        Initialize the window and display its contents to the screen
        """
        # qdarktheme.setup_theme()
        # qdarktheme.setup_theme("light")
        qss = """
        #title {
            background-color: black;
            /*border: 2px solid #818181 ;*/
            padding: 5px;
            color: white;/*#818181;*/
            font-family: "Monotype Corsiva"; /*Lucida Calligraphy - Harlow Solid Italic*/
            font-size: 20px;
            /*font-weight: bold;*/
        }
        #calendar {
            background-color: orange;
        }
        #warning {
            color: %s
        }
        """ % COLOR_WARNING
        qdarktheme.setup_theme(additional_qss=qss)
        # Customize accent color: https://pyqtdarktheme.readthedocs.io/en/latest/reference/theme_color.html
        # qdarktheme.setup_theme(custom_colors={"primary": "#D0BCFF"})  # blue -> purple
        # You can change the corner style. Default is "rounded":
        # stylesheet = qdarktheme.setup_theme(corner_shape="sharp")
        # You can also only load QPalette and stylesheet. qdarktheme.setup_theme uses the next functions internally:
        # palette = qdarktheme.load_palette(theme="dark")
        # stylesheet = qdarktheme.load_stylesheet(theme="dark")
        # To check all Qt widgets, run:
        # python -m qdarktheme.widget_gallery

        self.setGeometry(100, 100, 350, 350)  # x, y, width, height
        self.setMaximumHeight(500)
        self.setWindowTitle('Publisher GUI')
        self.setWindowIcon(QIcon('../images/kindle.png'))
        # TODO: Workaround to show an taskbar icon in Windows10
        from ctypes import windll
        my_app_id = 'publisher.gui.qt'  # arbitrary string
        windll.shell32.SetCurrentProcessExplicitAppUserModelID(my_app_id)
        # Set central widget for main window
        self.create_logger_widget()
        self.create_central_widget()
        self.create_logger_handler()
        self.create_menu()
        self.create_status_icons()
        self.create_status_bar()

        # self.create_tool_bar()
        # self.create_stacked_widget()
        # self.show()
        self.showMaximized()

    def create_logger_widget(self):
        self.logger_widget = QPlainTextEdit()
        self.logger_widget.setFont(create_monospace_font())
        self.logger_widget.setReadOnly(True)
        self.logger_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.logger_widget.customContextMenuRequested.connect(self.create_context_menu)

    def create_context_menu(self, position):
        standard_menu = self.logger_widget.createStandardContextMenu()
        standard_menu.addSeparator()
        clean_log_action = standard_menu.addAction("Clean log panel")
        clean_log_action.setShortcut('Ctrl+L')
        clean_log_action.triggered.connect(self.clean_log_panel)
        standard_menu.exec_(QCursor.pos())
        standard_menu.deleteLater()

    def create_logger_handler(self):
        self.log_handler = QPlainTextEditLogger(self.on_log_message_received)
        gui_logger = logging.getLogger()
        log_line_format = '%(asctime)s,%(msecs)03d %(message)s'
        # log_line_format = '%(asctime)s %(levelname)s %(message)s'
        self.log_handler.formatter = logging.Formatter(log_line_format, datefmt='%H:%M:%S')
        gui_logger.addHandler(self.log_handler)

    def create_central_widget(self):
        central_widget = QWidget()
        central_layout = QGridLayout()
        central_layout.setContentsMargins(5, 5, 5, 5)
        self.stacked_panel.setFixedWidth(400)
        self.setup_stacked_widget()
        central_layout.addWidget(self.stacked_panel, 0, 0)
        central_layout.addWidget(self.logger_widget, 0, 1)
        central_widget.setLayout(central_layout)
        self.setCentralWidget(central_widget)

    def create_menu(self):
        """
        Create menubar and menu actions
        """
        # Create actions for file menu
        exit_act = QAction(QIcon('../images/icon.png'), 'Exit', self)
        exit_act.setShortcut('Ctrl+Q')
        exit_act.setStatusTip('Quit program')
        exit_act.triggered.connect(self.close)

        # Create actions for view menu
        full_screen_act = QAction('Full Screen', self, checkable=True)
        full_screen_act.setStatusTip('Switch to full screen mode')
        full_screen_act.triggered.connect(self.switch_to_full_screen)

        # Create menubar
        menu_bar = self.menuBar()
        menu_bar.setNativeMenuBar(False)

        # Create book menu and add actions
        book_menu = menu_bar.addMenu('Book')
        book_scraper_action = QAction(QIcon('../images/ebiblio.png'), 'Book scraper', self)
        book_scraper_action.triggered.connect(lambda: self.show_form(1))
        book_menu.addAction(book_scraper_action)
        new_titles_radar_action = QAction(QIcon('../images/ebiblio.png'), 'New resources radar', self)
        new_titles_radar_action.triggered.connect(lambda: self.show_form(2))
        book_menu.addAction(new_titles_radar_action)
        index_generator_action = QAction('Generate index', self)
        index_generator_action.triggered.connect(lambda: self.show_form(3))
        book_menu.addAction(index_generator_action)

        newspaper_menu = menu_bar.addMenu('Newspaper')
        newspaper_scraper_action = QAction(QIcon('../images/ebiblio.png'), 'Newspaper scraper', self)
        newspaper_scraper_action.triggered.connect(lambda: self.show_form(4))
        newspaper_menu.addAction(newspaper_scraper_action)

        pdf_menu = menu_bar.addMenu('PDF')
        pdf_from_folder_action = QAction('Create PDF from image folder', self)
        pdf_from_folder_action.triggered.connect(lambda: self.show_form(5))
        pdf_menu.addAction(pdf_from_folder_action)
        pdf_from_folder_watermark_action = QAction('Create PDF from image folder with watermark', self)
        pdf_from_folder_watermark_action.triggered.connect(lambda: self.show_form(6))
        pdf_menu.addAction(pdf_from_folder_watermark_action)
        fix_merged_pdfs_action = QAction('Fix merged PDFs', self)
        fix_merged_pdfs_action.triggered.connect(lambda: self.show_form(7))
        pdf_menu.addAction(fix_merged_pdfs_action)

        image_menu = menu_bar.addMenu('Image')
        image_resizing_action = QAction('Resizing images from folder', self)
        image_resizing_action.triggered.connect(lambda: self.show_form(8))
        image_menu.addAction(image_resizing_action)

        profile_menu = menu_bar.addMenu('Profile')
        bookmark_scraper_action = QAction(QIcon('../images/ebiblio.png'), 'Bookmark scraper', self)
        bookmark_scraper_action.triggered.connect(lambda: self.do_profile_action(bookmarks_explorer))
        profile_menu.addAction(bookmark_scraper_action)
        history_scraper_action = QAction(QIcon('../images/ebiblio.png'), 'History scraper', self)
        history_scraper_action.triggered.connect(lambda: self.do_profile_action(history_explorer))
        profile_menu.addAction(history_scraper_action)

        select_user_sub_menu = profile_menu.addMenu('Select user')
        user_group = QActionGroup(select_user_sub_menu)
        for user in USERS:
            select_user_action = QAction(f'{user[2]}', self)
            select_user_action.setCheckable(True)
            if user[2] == self.user[2]:
                select_user_action.setChecked(True)
            select_user_sub_menu.addAction(select_user_action)
            user_group.addAction(select_user_action)
        user_group.setExclusive(True)
        user_group.triggered.connect(self.set_user)
        profile_menu.addMenu(select_user_sub_menu)

        utils_menu = menu_bar.addMenu('Utils')
        audiobook_submenu = utils_menu.addMenu('Audiobook')
        audiobook_change_extensions_action = QAction("Change extensions in folder", self)
        audiobook_change_extensions_action.triggered.connect(lambda: self.show_form(9))
        audiobook_submenu.addAction(audiobook_change_extensions_action)
        audiobook_fix_track_name_scraper_action = QAction("Fix track name", self)
        audiobook_fix_track_name_scraper_action.triggered.connect(lambda: self.show_form(10))
        audiobook_submenu.addAction(audiobook_fix_track_name_scraper_action)

        backup_submenu = utils_menu.addMenu('Backup')
        move_epub_backup_action = QAction("Move EPUB backup", self)
        move_epub_backup_action.triggered.connect(lambda: self.show_form(11))
        backup_submenu.addAction(move_epub_backup_action)
        move_audiobook_backup_action = QAction("Move Audiobook backup", self)
        move_audiobook_backup_action.triggered.connect(lambda: self.show_form(12))
        backup_submenu.addAction(move_audiobook_backup_action)

        misc_submenu = utils_menu.addMenu('Misc')
        md_index_generator_action = QAction('Generate ToC for Markdown alike file', self)
        md_index_generator_action.triggered.connect(lambda: self.show_form(13))
        misc_submenu.addAction(md_index_generator_action)

        tests_submenu = utils_menu.addMenu('Tests')
        uuid_generator_action = QAction('Generate UUID', self)
        uuid_generator_action.triggered.connect(self.generate_uuid)
        tests_submenu.addAction(uuid_generator_action)
        play_tunes_action = QAction('Play all the tunes', self)
        play_tunes_action.triggered.connect(self.play_tunes)
        tests_submenu.addAction(play_tunes_action)

        help_menu = menu_bar.addMenu('Help')
        show_welcome_action = QAction("Welcome message", self)
        show_welcome_action.triggered.connect(lambda: self.show_form(0))
        help_menu.addAction(show_welcome_action)
        clean_log_action = QAction("Clean log panel", self)
        clean_log_action.setShortcut('Ctrl+L')
        clean_log_action.triggered.connect(self.clean_log_panel)
        help_menu.addAction(clean_log_action)
        exit_action = QAction('Exit', self)
        exit_action.setShortcut('Ctrl+Q')
        exit_action.triggered.connect(self.close)
        help_menu.addAction(exit_action)

        # Create view menu, Appearance submenu, and add actions
        # view_menu = menu_bar.addMenu('View')
        # appearance_submenu = view_menu.addMenu('Appearance')
        # appearance_submenu.addAction(full_screen_act)
        # appearance_submenu.addAction(next_form_act)

    def create_status_icons(self):
        self.status_icon_ok = QIcon()
        self.status_icon_ok.addPixmap(QPixmap("../images/circle-green.png"), QIcon.Normal, QIcon.Off)
        self.status_icon_busy = QIcon()
        self.status_icon_busy.addPixmap(QPixmap("../images/circle-red.png"), QIcon.Normal, QIcon.Off)

    def create_status_bar(self):
        # Display info about tools, menu, and view in the status bar
        self.setStatusBar(QStatusBar(self))
        self.status_icon = QToolButton()
        self.status_icon.setIcon(self.status_icon_ok)
        self.status_icon.setStyleSheet("margin: 0px")
        self.statusBar().addPermanentWidget(self.status_icon)
        self.statusBar().showMessage("App initialized")

    def create_tool_bar(self):
        """
        Create toolbar for GUI
        """
        # Set up toolbar
        tool_bar = QToolBar("Main Toolbar")
        tool_bar.setIconSize(QSize(16, 16))
        self.addToolBar(tool_bar)
        # Add actions to toolbar
        tool_bar.addAction(self.exit_act)

    def show_form(self, index):
        if index < self.stacked_panel.count():
            self.stacked_panel.setCurrentIndex(index)

    def set_user(self, action):
        for user in USERS:
            if user[2] == action.text():
                self.user = user
                logger.info(f"Setting current user as <{action.text()}>")
                break

    def setup_stacked_widget(self):
        """
        Create stacked widget
        """
        self.forms = [WelcomeContentForm(),
                      BookScraperForm("Book scraper"), NewResourcesRadarForm("New resources radar"),
                      GenerateIndexForm("Book index generator"),
                      NewspaperScraperForm("Newspaper scraper"),
                      CreatePdfFromImageFolderForm("Create PDF from image folder with ToC"),
                      CreatePdfFromImageFolderWithWatermarkForm("Create PDF from image folder with watermark"),
                      FixMergedPdfForm("Merged PDF fixer"),
                      ResizingImagesFromFolderForm("Image resizer"),
                      ChangeFileExtensionInFolderForm("Change file extension in folder"),
                      FixTrackNameWithTrackNumberForm("Track name fixer with track #"),
                      MoveEbookBackupForm("Epub backup mover"), MoveAudioBookBackup("AudioBook backup mover"),
                      GenerateIndexForMarkdownForm("Markdown index generator")]
        for form in self.forms:
            self.stacked_panel.addWidget(form)
            if hasattr(form, "on_progress_change"):
                if callable(form.on_progress_change):
                    self.progressSignal.connect(form.on_progress_change)

    def switch_to_full_screen(self, state):
        """
        If state is True, then display the main window in full screen.
        Otherwise, return the window to normal.
        """
        if state:
            self.showFullScreen()
        else:
            self.showNormal()

        # self.setGeometry(350, 100, 300, 300)
        # self.setWindowTitle("First example of GUI using PyQt")
        # exit_button = QtWidgets.QPushButton("Exit", self)
        # exit_button.setGeometry(100, 100, 100, 100)
        # exit_button.clicked.connect(self.close)

    def generate_uuid(self):
        logger.info("Function <xxx> took <...> seconds")
        logger.info(generate_random_urn())
        logger.warning(generate_random_urn())
        logger.error(generate_random_urn())
        logger.info(
            "New resource found in <Fiction>: <Una familia moderna (Helga Flatland)> <https://madrid.ebiblio.es/resources/666703c8ba8e20e678115296>")
        logger.info(
            "New catalogue entry found in <Ebooks>: <Lengua y estudios literarios (473) Libros electronicos>. Delta: <Lengua y estudios literarios (-1) Libros electronicos>")
        logger.info("New sections detected at home page: ['SEMANA DE LA CIENCIA']")
        logger.info(
            "File to store: <https://r.cantook.com/_proxy/Z3M6Ly9odWItYXNzZXRzLWxpYnItcHJvZC1ub3J0aGFtZXJpY2EvYjMvNjAyOTEwNzg0MzkxN2I3ODY3ZmZmYjJkYTJlZGNkYmQ4MjQ0NmYuZXB1Yg/OEBPS/css/catedra_2023.css>")
        logger.info("File to store: <https://market.feedbooks.com/item/5705964/preview>")

    def play_tunes(self):
        audios = find_matching_files_in_folder_and_subfolders(AUDIO_FOLDER, "*.mp3")
        for audio in audios:
            logger.info(f"Audio found <{audio}>")
            playsound(audio, block=False)
            time.sleep(1)

    def do_profile_action(self, fn):
        invoked = self.invoke_long_running_process(fn)
        if invoked:
            self.show_form(0)
        else:
            QMessageBox.warning(self, "Warning", "Long running process currently in execution. Wait a minute")

    def clean_log_panel(self):
        self.logger_widget.setPlainText("")

    def invoke_long_running_process(self, func, args=[], kwargs={}):
        if self.can_run_long_process():
            kwargs["user"] = self.user
            self.__set_status__(LONG_RUNNING_PROCESS_STATUS_STARTED, None,
                                func=func, args=args, kwargs=kwargs)
            self.thread = QThread()
            self.worker = Worker(func, args=args, kwargs=kwargs)
            self.worker.moveToThread(self.thread)
            self.thread.started.connect(self.worker.run)
            self.worker.signals.finished.connect(self.on_finished_long_running_process)
            self.worker.signals.finished.connect(self.worker.deleteLater)
            self.thread.finished.connect(self.thread.deleteLater)
            self.status_icon.setIcon(self.status_icon_busy)
            self.thread.start()
            return True
        else:
            return False

    def on_finished_long_running_process(self, function_name):
        self.thread.quit()
        self.__set_status__(LONG_RUNNING_PROCESS_STATUS_FINISHED, function_name)
        self.statusBar().showMessage("Finished long process <%s>" % function_name)
        self.status_icon.setIcon(self.status_icon_ok)

    @pyqtSlot(str, logging.LogRecord)
    def on_log_message_received(self, status, record):
        msg = self.log_handler.format(record)

        # Detect progress notification
        matches = re.search(r"Progress: <(\d+\.\d+)%>", msg)
        if matches:
            self.notify_progress(matches.group(1))

        if record.levelno == logging.WARNING:
            msg = "<font style='color: %s'>%s</font>" % (COLOR_WARNING,
                                                         html.escape(msg).replace(' ', '&nbsp;'))
        elif record.levelno == logging.ERROR:
            msg = "<font style='color: %s'>%s</font>" % (COLOR_ERROR,
                                                         html.escape(msg).replace(' ', '&nbsp;'))
        elif re.search(r"Function.*?took.*?seconds", record.message, re.MULTILINE):
            msg = "<font style='color: %s'>%s</font>" % (COLOR_PROCESS_END,
                                                         html.escape(msg).replace(' ', '&nbsp;'))
        elif re.search(r"New resource found in.*?", record.message, re.MULTILINE) or \
                re.search(r"New catalogue entry found in.*?", record.message, re.MULTILINE) or \
                re.search(r"New sections detected at home page.*?", record.message, re.MULTILINE):
            msg = "<font style='color: %s'>%s</font>" % (COLOR_BREAKING_NEWS,
                                                         html.escape(msg).replace(' ', '&nbsp;'))
        else:
            msg = "<font style='color: %s'>%s</font>" % (COLOR_DEFAULT,
                                                         html.escape(msg).replace(' ', '&nbsp;'))

        # Detect URL pattern
        url_pattern = r"&lt;(https?:\/\/(?:www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b(?:[-a-zA-Z0-9()@:%_\+.~#?&\/=]*))&gt;"
        msg = re.sub(url_pattern, '&lt;<a href="\\1">\\1</a>&gt;', msg)

        self.logger_widget.appendHtml(msg.replace('\n', '<br>').replace('\t', '&nbsp;' * 4))

    def notify_progress(self, last_progress):
        self.progressSignal.emit(last_progress)

    def __set_status__(self, status_id, function_name, func=None, args=None, kwargs=None):
        self.mutex.lock()
        if status_id in [LONG_RUNNING_PROCESS_STATUS_ERROR, LONG_RUNNING_PROCESS_STATUS_STARTED,
                         LONG_RUNNING_PROCESS_STATUS_IDLE, LONG_RUNNING_PROCESS_STATUS_FINISHED]:
            self.long_process_status = (status_id, func if func else function_name, args, kwargs)
        self.mutex.unlock()

    def can_run_long_process(self):
        return self.long_process_status[0] in [LONG_RUNNING_PROCESS_STATUS_IDLE, LONG_RUNNING_PROCESS_STATUS_FINISHED]

    def closeEvent(self, event):
        message = "" if self.can_run_long_process() else "There is a long running process in execution."
        message += "\nAre you sure you want to close the application?"
        confirmation = QMessageBox.question(self, "Confirmation", message, QMessageBox.Yes | QMessageBox.No)
        if confirmation == QMessageBox.Yes:
            for form in self.forms:
                if isinstance(form, NewResourcesRadarForm):
                    logger.info("Canceling any NewTitlesRadar running...")
                    form.cancel()
                    time.sleep(2)
                    break
            event.accept()
        else:
            event.ignore()


if __name__ == "__main__":
    import os

    args = [x for x in sys.argv if '=' not in x]
    kwargs = {x.split('=')[0]: x.split('=')[1] for x in sys.argv if '=' in x}
    logger.info("Invoking PublisherGui [Qt] with args <%s> and kwargs <%s>" % (args, kwargs))
    if "working_dir" in kwargs:
        os.chdir(r"%s" % kwargs['working_dir'])
        logger.info("Setting working dir @ <%s>" % os.getcwd())

    app = QApplication(sys.argv)
    window = PublisherGUI()
    sys.exit(app.exec_())
