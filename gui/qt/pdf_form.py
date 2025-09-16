from PyQt5.QtWidgets import QApplication, QLineEdit, QPushButton, QFileDialog, QPlainTextEdit, QComboBox
from gui.qt.base_form import BaseForm
from gui.qt.utils import create_monospace_font, get_main_window_reference
from publisher.base_logger import logger
from publisher.settings import STORE_FOLDER, PNG_FORMAT, JPEG_FORMAT, JPG_FORMAT, GIF_FORMAT, TIF_FORMAT
from publisher.utils import (fix_merged_pdf_from_folder, create_pdf_from_folder_with_index,
                             create_pdf_from_folder_with_watermark)


class CreatePdfFromImageFolderForm(BaseForm):
    def __init__(self, title):
        self.formats = {PNG_FORMAT: "png", JPEG_FORMAT: "jpeg", JPG_FORMAT: "jpg", GIF_FORMAT: "gif", TIF_FORMAT: "tif"}
        self.list_of_formats = list(self.formats.values())
        self.directory = None
        self.name = None
        self.toc = None
        self.format = None
        super().__init__(title)

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        folder = QPushButton('...')
        folder.setToolTip("Select file directory.")
        folder.clicked.connect(self.setDirectory)
        self.name = QLineEdit()
        self.name.resize(100, 100)
        self.format = QComboBox()
        self.format.addItems(self.list_of_formats)
        self.toc = QPlainTextEdit()
        self.toc.setFont(create_monospace_font())

        # Add all widgets to form layout
        self.app_form_layout.insertRow(1, "Folder:", folder)
        self.app_form_layout.insertRow(2, "Title:", self.name)
        self.app_form_layout.insertRow(3, "Format:", self.format)
        self.app_form_layout.insertRow(4, "Table of contents:", self.toc)

    def validate(self):
        valid_format = len([k for k, v in self.formats.items() if v == self.format.currentText()]) == 1
        valid_folder = not (self.directory in [STORE_FOLDER, '', None])
        return valid_format and valid_folder

    def submit(self):
        if self.validate():
            args = [self.directory, self.name.text(), eval(self.toc.toPlainText())]
            extensions = [k for k, v in self.formats.items() if v == self.format.currentText()]
            kwargs = {'extension': extensions[0]}
            logger.info("Invoking pdf creator from folder with args=%s and kwargs=%s" % (args, kwargs))
            self.warning.setText("")
            app_reference = get_main_window_reference(self)
            running = app_reference.invoke_long_running_process(create_pdf_from_folder_with_index,
                                                                args=args, kwargs=kwargs)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a folder containing a list of images")

    def cancel(self):
        self.directory = STORE_FOLDER
        self.name.setText("")
        self.toc.setText("")
        self.warning.setText("")

    def setDirectory(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        self.directory = file_dialog.getExistingDirectory(self, "Open Directory", STORE_FOLDER,
                                                          QFileDialog.ShowDirsOnly)
        self.directory = r"%s" % self.directory.replace('/', '\\')


class CreatePdfFromImageFolderWithWatermarkForm(BaseForm):
    def __init__(self, title):
        self.directory = None
        self.name = None
        self.extension = None
        super().__init__(title)

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        folder = QPushButton('...')
        folder.setToolTip("Select file directory.")
        folder.clicked.connect(self.setDirectory)
        self.name = QLineEdit()
        self.name.resize(100, 100)
        self.extension = QComboBox()
        self.extension.addItems([PNG_FORMAT, JPEG_FORMAT])

        # Add all widgets to form layout
        self.app_form_layout.insertRow(1, "Folder:", folder)
        self.app_form_layout.insertRow(2, "Title:", self.name)
        self.app_form_layout.insertRow(3, "Extension:", self.extension)

    def validate(self):
        return not (self.directory in [STORE_FOLDER, '', None] or self.name.text() in ['', None])

    def submit(self):
        if self.validate():
            args = [self.directory]
            kwargs = {'doc_title': self.name.text(), 'extension': self.extension.currentText()}
            logger.info("Invoking pdf creator from folder with args=%s and kwargs=%s" % (args, kwargs))
            self.warning.setText("")
            app_reference = get_main_window_reference(self)
            running = app_reference.invoke_long_running_process(create_pdf_from_folder_with_watermark,
                                                                args=args, kwargs=kwargs)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a folder containing a list of images and a title")

    def cancel(self):
        self.directory = STORE_FOLDER
        self.name.setText("")
        self.warning.setText("")

    def setDirectory(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        self.directory = file_dialog.getExistingDirectory(self, "Open Directory", STORE_FOLDER,
                                                          QFileDialog.ShowDirsOnly)
        self.directory = r"%s" % self.directory.replace('/', '\\')


class FixMergedPdfForm(BaseForm):
    def __init__(self, title):
        self.directory = None
        super().__init__(title)

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        folder = QPushButton('...')
        folder.setToolTip("Select file directory.")
        folder.clicked.connect(self.setDirectory)

        self.app_form_layout.insertRow(1, "Folder:", folder)

    def validate(self):
        return not (self.directory in [STORE_FOLDER, '', None])

    def submit(self):
        if self.validate():
            args = [self.directory]
            logger.info("Invoking merged PDFs fixer with args=%s" % args)
            self.warning.setText("")
            running = get_main_window_reference(self).invoke_long_running_process(fix_merged_pdf_from_folder,
                                                                                  args=args)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a folder containing a list of PDFs")

    def cancel(self):
        self.directory = STORE_FOLDER
        self.warning.setText("")

    def setDirectory(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.Directory)
        self.directory = file_dialog.getExistingDirectory(self, "Open Directory", STORE_FOLDER,
                                                          QFileDialog.ShowDirsOnly)


if __name__ == '__main__':
    import sys
    app = QApplication(sys.argv)
    window = CreatePdfFromImageFolderForm("Create PDF from image folder with ToC")
    sys.exit(app.exec_())
