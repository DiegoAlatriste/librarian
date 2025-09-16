from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QFormLayout, QGroupBox, QRadioButton, QHBoxLayout,
                             QPushButton, QFileDialog, QSlider, QLineEdit, QCheckBox)
from gui.qt.base_form import BaseForm
from gui.qt.utils import get_main_window_reference
from publisher.base_logger import logger
from publisher.settings import STORE_FOLDER, AUDIOBOOKS_FOLDER, LIBRARY_FOLDER, DATA_SCIENCE_FOLDER
from publisher.utils import (resize_images_in_folder, undo_resize_images_in_folder,
                             move_ebooks_backup, move_audiobooks_backup, is_valid_folder,
                             change_file_extension_in_folder, fix_track_name_with_track_number,
                             generate_toc_for_markdown)


class ResizingImagesFromFolderForm(BaseForm):
    def __init__(self, title):
        self.directory = None
        self.resize_factor_label = None
        self.resize_factor = None
        self.size_limit_label = None
        self.size_limit = None
        self.undo_resizing = False
        self.undo_resizing_no = None
        self.undo_resizing_yes = None
        super().__init__(title)

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        folder = QPushButton('...')
        folder.setToolTip("Select image directory.")
        folder.clicked.connect(self.setDirectory)
        self.resize_factor_label = QLabel()
        self.resize_factor = QSlider(Qt.Horizontal, self)
        self.resize_factor.setMinimum(50)
        self.resize_factor.setValue(50)
        self.resize_factor.setMaximum(99)
        self.resize_factor_update(self.resize_factor.value())
        self.resize_factor.valueChanged.connect(self.resize_factor_update)
        self.size_limit_label = QLabel()
        self.size_limit = QSlider(Qt.Horizontal, self)
        self.size_limit.setMinimum(25)
        self.size_limit.setMaximum(100)
        self.size_limit.setValue(50)
        self.size_limit_update(self.size_limit.value())
        self.size_limit.valueChanged.connect(self.size_limit_update)
        self.undo_resizing = QGroupBox("Undo resizing?")
        self.undo_resizing_no = QRadioButton("No (resizing)")
        self.undo_resizing_no.setChecked(True)
        self.undo_resizing_yes = QRadioButton("Yes (undoing resize)")
        h_box = QHBoxLayout()
        h_box.addWidget(self.undo_resizing_no)
        h_box.addWidget(self.undo_resizing_yes)
        self.undo_resizing.setLayout(h_box)

        self.app_form_layout.insertRow(1, "Folder:", folder)
        self.app_form_layout.insertRow(2, self.resize_factor_label, self.resize_factor)
        self.app_form_layout.insertRow(3, self.size_limit_label, self.size_limit)
        self.app_form_layout.insertRow(4, self.undo_resizing)

    def validate(self):
        return not (self.directory in [STORE_FOLDER, None])

    def submit(self):
        if self.validate():
            args = [r"%s" % self.directory]
            app_reference = get_main_window_reference(self)
            if self.undo_resizing_yes.isChecked():
                logger.info("Invoking undo image resizer with args=%s" % args)
                self.warning.setText("")
                running = app_reference.invoke_long_running_process(undo_resize_images_in_folder, args=args)
                if not running:
                    self.warning.setText("There is another process running right now")
            else:
                kwargs = {'resize_factor': self.resize_factor.value()/100.0,
                          'size_limit': self.size_limit.value()}
                logger.info("Invoking image resizer with args=%s kwargs=%s" % (args, kwargs))
                self.warning.setText("")
                running = app_reference.invoke_long_running_process(resize_images_in_folder,
                                                                    args=args, kwargs=kwargs)
                if not running:
                    self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a folder containing a list of images")

    def cancel(self):
        self.directory = STORE_FOLDER
        self.resize_factor.setValue(50)
        self.size_limit.setValue(50)
        self.undo_resizing_no.setChecked(True)
        self.warning.setText("")

    def setDirectory(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        self.directory = file_dialog.getExistingDirectory(self, "Open Directory", STORE_FOLDER,
                                                          QFileDialog.ShowDirsOnly)

    def resize_factor_update(self, value):
        self.resize_factor_label.setText("Resize factor: %d%%" % value)

    def size_limit_update(self, value):
        self.size_limit_label.setText("Size limit: %d KB" % value)


class ChangeFileExtensionInFolderForm(BaseForm):
    def __init__(self, title):
        self.directory = None
        self.old_extension = None
        self.new_extension = None
        self.warning = None
        super().__init__(title)

    def complete_form(self):
        folder = QPushButton('...')
        folder.setToolTip("Select file directory.")
        folder.clicked.connect(self.setDirectory)

        self.old_extension = QLineEdit("mp4")
        self.old_extension.resize(100, 100)
        self.new_extension = QLineEdit("m4a")
        self.new_extension.resize(100, 100)
        self.warning = QLabel("")
        self.warning.setAlignment(Qt.AlignCenter)

        self.app_form_layout.insertRow(1, "Folder:", folder)
        self.app_form_layout.insertRow(2, "Old extension:", self.old_extension)
        self.app_form_layout.insertRow(3, "New extension:", self.new_extension)

    def validate(self):
        return (not (self.directory in [STORE_FOLDER, None])) or self.old_extension.text() == "" or \
            self.new_extension.text() == ""

    def submit(self):
        if self.validate():
            args = [self.directory, self.old_extension.text(), self.new_extension.text()]
            logger.info("Invoking file extension changer in folder with args=%s" % args)
            self.warning.setText("")
            app_reference = get_main_window_reference(self)
            running = app_reference.invoke_long_running_process(change_file_extension_in_folder, args=args)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a folder containing files and the extensions")

    def cancel(self):
        self.directory = STORE_FOLDER
        self.old_extension.setText()
        self.new_extension.setText()
        self.warning.setText("")

    def setDirectory(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        self.directory = file_dialog.getExistingDirectory(self, "Open Directory", STORE_FOLDER,
                                                          QFileDialog.ShowDirsOnly)


class FixTrackNameWithTrackNumberForm(BaseForm):
    def __init__(self, title):
        self.directory = None
        super().__init__(title)

    def complete_form(self):
        folder = QPushButton('...')
        folder.setToolTip("Select file directory.")
        folder.clicked.connect(self.setDirectory)

        self.app_form_layout.insertRow(1, "Folder:", folder)

    def validate(self):
        return not (self.directory in [STORE_FOLDER, None])

    def submit(self):
        if self.validate():
            args = [self.directory]
            logger.info("Invoking track number fixer with args=%s" % args)
            self.warning.setText("")
            app_reference = get_main_window_reference(self)
            running = app_reference.invoke_long_running_process(fix_track_name_with_track_number, args=args)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a folder containing audio tracks")

    def cancel(self):
        self.directory = STORE_FOLDER
        self.warning.setText("")

    def setDirectory(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        self.directory = file_dialog.getExistingDirectory(self, "Open Directory", STORE_FOLDER,
                                                          QFileDialog.ShowDirsOnly)


class MoveAudioBookBackup(BaseForm):
    def __init__(self, title):
        self.audiobooks_directory = None
        self.backup_directory = None
        self.simulate = None
        super().__init__(title)

    def complete_form(self):
        audiobooks_folder = QPushButton('...')
        audiobooks_folder.setToolTip("Select audiobooks directory.")
        audiobooks_folder.clicked.connect(lambda: self.setDirectory("audiobooks_directory", AUDIOBOOKS_FOLDER))
        backup_folder = QPushButton('...')
        backup_folder.setToolTip("Select backup directory.")
        backup_folder.clicked.connect(lambda: self.setDirectory("backup_directory", STORE_FOLDER))
        self.simulate = QCheckBox("Simulate")
        self.simulate.setChecked(True)

        self.app_form_layout.insertRow(1, "AudioBook folder:", audiobooks_folder)
        self.app_form_layout.insertRow(2, "Backup folder:", backup_folder)
        self.app_form_layout.insertRow(3, "Execution:", self.simulate)

    def validate(self):
        args = [self.audiobooks_directory, self.backup_directory]
        return all([is_valid_folder(f) for f in args])

    def submit(self):
        if self.validate():
            kwargs = {"audiobook_folder": self.audiobooks_directory,
                      "backup_folder": self.backup_directory,
                      "simulate": self.simulate.isChecked()}
            logger.info(f"Invoking audiobooks backup mover with kwargs={kwargs}")
            self.warning.setText("")
            app_reference = get_main_window_reference(self)
            running = app_reference.invoke_long_running_process(move_audiobooks_backup, kwargs=kwargs)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select two folders")

    def cancel(self):
        self.audiobooks_directory = AUDIOBOOKS_FOLDER
        self.backup_directory = STORE_FOLDER
        self.warning.setText("")

    def setDirectory(self, destination_variable, default_folder):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        folder = file_dialog.getExistingDirectory(self, "Open Directory", default_folder, QFileDialog.ShowDirsOnly)
        self.__dict__[destination_variable] = folder


class MoveEbookBackupForm(BaseForm):
    def __init__(self, title):
        self.book_directory = None
        self.backup_directory = None
        self.library_directory = None
        self.simulate = None
        super().__init__(title)

    def complete_form(self):
        book_folder = QPushButton('...')
        book_folder.setToolTip("Select book directory.")
        book_folder.clicked.connect(lambda: self.setDirectory("book_directory", STORE_FOLDER))
        backup_folder = QPushButton('...')
        backup_folder.setToolTip("Select backup directory.")
        backup_folder.clicked.connect(lambda: self.setDirectory("backup_directory", STORE_FOLDER))
        library_folder = QPushButton('...')
        library_folder.setToolTip("Select library directory.")
        library_folder.clicked.connect(lambda: self.setDirectory("library_directory", LIBRARY_FOLDER))
        self.simulate = QCheckBox("Simulate")
        self.simulate.setChecked(True)

        self.app_form_layout.insertRow(1, "Book folder:", book_folder)
        self.app_form_layout.insertRow(2, "Backup folder:", backup_folder)
        self.app_form_layout.insertRow(3, "Library folder:", library_folder)
        self.app_form_layout.insertRow(4, "Execution:", self.simulate)

    def validate(self):
        args = [self.book_directory, self.backup_directory, self.library_directory]
        return all([is_valid_folder(f) for f in args])

    def submit(self):
        if self.validate():
            kwargs = {"epub_folder": self.book_directory,
                      "backup_folder": self.backup_directory,
                      "epub_library_folder": self.library_directory,
                      "simulate": self.simulate.isChecked()}
            logger.info(f"Invoking ebooks backup mover with kwargs={kwargs}")
            self.warning.setText("")
            app_reference = get_main_window_reference(self)
            running = app_reference.invoke_long_running_process(move_ebooks_backup, kwargs=kwargs)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select three folders")

    def cancel(self):
        self.book_directory = STORE_FOLDER
        self.backup_directory = STORE_FOLDER
        self.library_directory = LIBRARY_FOLDER
        self.warning.setText("")

    def setDirectory(self, destination_variable, default_folder):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        folder = file_dialog.getExistingDirectory(self, "Open Directory", default_folder, QFileDialog.ShowDirsOnly)
        self.__dict__[destination_variable] = folder


class WelcomeContentForm(QWidget):
    def __init__(self):
        super().__init__()
        self.initializeUI()

    def initializeUI(self):
        """
        Initialize the window and display its contents to the screen
        """
        self.setGeometry(100, 100, 300, 400)
        self.setWindowTitle('Welcome message')
        self.formWidgets()
        self.show()

    def formWidgets(self):
        title = QLabel("Welcome to Publisher App")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)

        label = QLabel(self)
        pixmap = QPixmap('../images/welcome.png')
        label.setPixmap(pixmap)
        label.setAlignment(Qt.AlignCenter)

        # Create form layout
        app_form_layout = QFormLayout()

        # Add all widgets to form layout
        app_form_layout.addRow(title)
        app_form_layout.addRow(label)
        self.setLayout(app_form_layout)


class GenerateIndexForMarkdownForm(BaseForm):
    def __init__(self, title):
        self.file = None
        super().__init__(title)

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        md_file = QPushButton('...')
        md_file.setToolTip("Select markdown alike file.")
        md_file.clicked.connect(self.setFile)

        self.app_form_layout.insertRow(1, "File:", md_file)

    def validate(self):
        return not (self.file in [DATA_SCIENCE_FOLDER, '', None])

    def submit(self):
        if self.validate():
            args = [self.file]
            logger.info("Invoking markdown index generator with args=%s" % args)
            self.warning.setText("")
            running = get_main_window_reference(self).invoke_long_running_process(generate_toc_for_markdown,
                                                                                  args=args)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a file with a compatible extension: md, ipynb...")

    def cancel(self):
        self.file = DATA_SCIENCE_FOLDER
        self.warning.setText("")

    def setFile(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.ExistingFile)
        self.file, _ = file_dialog.getOpenFileName(self, "Open File", DATA_SCIENCE_FOLDER,
                                                   "Notebooks(*.ipynb);;MD Files(*.md);;All Files(*)")


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    window = WelcomeContentForm()
    sys.exit(app.exec_())
