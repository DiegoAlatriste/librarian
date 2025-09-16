import datetime
from PyQt5.QtCore import pyqtSlot, Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit, QSpinBox, QComboBox, QProgressBar,
                             QPushButton, QFileDialog, QListWidget, QListWidgetItem, QInputDialog,
                             QAbstractItemView, QHBoxLayout, QGroupBox, QRadioButton, QVBoxLayout,
                             QButtonGroup, QSlider, QCheckBox, QMainWindow)
from gui.settings import *
from gui.qt.base_form import BaseForm
from gui.qt.utils import get_main_window_reference, play_sound_alert
from publisher.base_logger import logger
from publisher.book_scraper import download_book
from publisher.settings import (STANDARD_BOOK, AUDIO_BOOK, FIXED_FORMAT_BOOK, FIXED_FORMAT_AS_PDF_BOOK,
                                PDF_BOOK, STORE_FOLDER, REGEX_ALLOWED_FOR_INDEX_GENERATOR,
                                SENDER_EMAIL, RECIPIENT_EMAIL)
from publisher.new_titles_scraper import NewNessScheduler
from publisher.transformers import generate_index
from publisher.utils import send_smtp_message, send_mail_by_gmail_api


class BookScraperForm(BaseForm):
    def __init__(self, title):
        self.formats = {STANDARD_BOOK: "EPUB", AUDIO_BOOK: "AUDIOBOOK", PDF_BOOK: "PDF",
                        FIXED_FORMAT_BOOK: "FIXED FORMAT EPUB",
                        FIXED_FORMAT_AS_PDF_BOOK: "FIXED FORMAT EPUB AS PDF"}
        self.list_of_formats = list(self.formats.values())
        self.book_format = None
        self.position = None
        self.preview = None
        self.crop_screenshot = False
        self.crop_screenshot_no, self.crop_screenshot_yes = None, None
        self.multi_book = False
        self.multi_book_no, self.multi_book_yes = None, None
        self.x_pos, self.y_pos, self.width, self.height = None, None, None, None
        self.first_shift_at_page = None
        self.warning = None
        self.progress_bar = None
        self.waiting_time_label = None
        self.waiting_time = None
        super().__init__(title)

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets

        self.book_format = QComboBox()
        self.book_format.addItems(self.list_of_formats)
        self.position = QSpinBox()
        self.position.setRange(1, 7)
        self.preview = QLineEdit()
        self.preview.resize(100, 100)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        self.crop_screenshot = QGroupBox("Crop screenshot?")
        self.crop_screenshot_no = QRadioButton("No (keep size)")
        self.crop_screenshot_no.setChecked(True)
        self.crop_screenshot_yes = QRadioButton("Yes (set rectangle below)")
        self.x_pos = QSpinBox()
        self.x_pos.setRange(0, 900)
        self.y_pos = QSpinBox()
        self.y_pos.setRange(0, 1200)
        self.width = QSpinBox()
        self.width.setRange(600, 1500)
        self.width.setValue(904)
        self.height = QSpinBox()
        self.height.setRange(900, 1800)
        self.height.setValue(1080)
        self.first_shift_at_page = QSpinBox()
        self.first_shift_at_page.setRange(0, 150)
        self.first_shift_at_page.setValue(0)
        v_box = QVBoxLayout()
        h_box1 = QHBoxLayout()
        h_box1.addWidget(self.crop_screenshot_no)
        h_box1.addWidget(self.crop_screenshot_yes)
        v_box.addLayout(h_box1)
        h_box2 = QHBoxLayout()
        labelx = QLabel("x")
        labelx.setFont(QFont('Arial', 7))
        h_box2.addWidget(labelx)
        h_box2.addWidget(self.x_pos)
        labely = QLabel("y")
        labely.setFont(QFont('Arial', 7))
        h_box2.addWidget(labely)
        h_box2.addWidget(self.y_pos)
        labelw = QLabel("w")
        labelw.setFont(QFont('Arial', 7))
        h_box2.addWidget(labelw)
        h_box2.addWidget(self.width)
        labelh = QLabel("h")
        labelh.setFont(QFont('Arial', 7))
        h_box2.addWidget(labelh)
        h_box2.addWidget(self.height)
        h_box3 = QHBoxLayout()
        labelfsap = QLabel("First shift at page")
        h_box3.addWidget(labelfsap)
        h_box3.addWidget(self.first_shift_at_page)
        v_box.addLayout(h_box1)
        v_box.addLayout(h_box2)
        v_box.addLayout(h_box3)
        self.crop_screenshot.setLayout(v_box)
        multi_book_group = QButtonGroup(self)
        self.multi_book_no = QRadioButton("No")
        self.multi_book_no.setChecked(True)
        self.multi_book_yes = QRadioButton("Yes (EPUB containing several books)")
        multi_book_group.addButton(self.multi_book_no)
        multi_book_group.addButton(self.multi_book_yes)
        h_box3 = QHBoxLayout()
        h_box3.addWidget(self.multi_book_no)
        h_box3.addWidget(self.multi_book_yes)
        self.waiting_time_label = QLabel()
        self.waiting_time = QSlider(Qt.Horizontal, self)
        self.waiting_time.setMinimum(5)
        self.waiting_time.setMaximum(60)
        self.waiting_time.setValue(10)
        self.waiting_time.setTickInterval(5)
        self.waiting_time_update(self.waiting_time.value())
        self.waiting_time.valueChanged.connect(self.waiting_time_update)

        # Add all widgets to form layout
        self.app_form_layout.insertRow(1, "Format:", self.book_format)
        self.app_form_layout.insertRow(2, "Position:", self.position)
        self.app_form_layout.insertRow(3, "Preview:", self.preview)
        self.app_form_layout.insertRow(4, "Capture:", self.crop_screenshot)
        self.app_form_layout.insertRow(5, "Multiple:", h_box3)
        self.app_form_layout.insertRow(6, self.waiting_time_label, self.waiting_time)
        self.app_form_layout.insertRow(8, self.progress_bar)

    def validate(self):
        valid_format = len([k for k, v in self.formats.items() if v == self.book_format.currentText()]) == 1
        valid_crop_parameters = True
        if not self.get_selected_format_key() in [PDF_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            if self.crop_screenshot_yes.isChecked():
                valid_crop_parameters = False
        return valid_format and valid_crop_parameters

    def submit(self):
        if self.validate():
            self.progress_bar.setVisible(True)
            self.progress_bar.setValue(0)
            book_formats = [k for k, v in self.formats.items() if v == self.book_format.currentText()]
            kwargs = {'book_index': self.position.value() - 1,
                      'book_format': book_formats[0],
                      'waiting_time': self.waiting_time.value()}
            if self.preview.text() != "":
                kwargs['preview_url'] = self.preview.text()
            if self.get_selected_format_key() in [PDF_BOOK, FIXED_FORMAT_AS_PDF_BOOK] and \
                    self.crop_screenshot_yes.isChecked():
                kwargs['crop_rectangle'] = (self.x_pos.value(), self.y_pos.value(),
                                            self.width.value(), self.height.value())
                kwargs['first_shift_at_page'] = self.first_shift_at_page.value()
            if self.multi_book_yes.isChecked():
                kwargs['multi_book'] = True
            logger.info("Invoking book scraper with %s" % kwargs)
            self.warning.setText("")
            running = get_main_window_reference(self).invoke_long_running_process(download_book,
                                                                                  kwargs=kwargs)
            if not running:
                self.warning.setText("There is another process running right now")
            # t = threading.Thread(target=download_book, kwargs=kwargs)
            # t.start()
        else:
            self.warning.setText("Error: Review format (crop parameters only apply to PDF formats)")

    def cancel(self):
        self.preview.setText("")
        self.position.setValue(1)
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)
        self.warning.setText("")

    def get_selected_format_key(self):
        for k, v in self.formats.items():
            if v == self.book_format.currentText():
                return k
        return None

    @pyqtSlot(str)
    def on_progress_change(self, last_progress):
        progress_reached = float(last_progress)
        self.progress_bar.setValue(round(progress_reached))

    def waiting_time_update(self, value):
        self.waiting_time_label.setText("Wait %02ds:" % value)


class GenerateIndexForm(BaseForm):
    def __init__(self, title):
        self.index_file = None
        self.starting_index = None
        self.regex_tag = None
        self.styles_1 = None
        self.styles_2 = None
        self.styles_3 = None
        super().__init__(title)

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        index_file_selector = QPushButton('...')
        index_file_selector.setToolTip("Select index file.")
        index_file_selector.clicked.connect(lambda x: self.setFile())
        self.starting_index = QSpinBox()
        self.starting_index.setRange(1, 10)
        self.regex_tag = QComboBox()
        self.regex_tag.addItems(list(REGEX_ALLOWED_FOR_INDEX_GENERATOR))

        self.styles_1 = self.create_multiple_selection_list(DEFAULT_LEVEL_1_STYLES)
        styles_1_label = QLabel('Styles for level 1:')
        add_button_1 = QPushButton('+')
        add_button_1.mousePressEvent = lambda x: self.addListItem("styles_1")
        hlayout_1 = QHBoxLayout()
        hlayout_1.setContentsMargins(0, 10, 10, 10)
        hlayout_1.setSpacing(0)
        hlayout_1.addWidget(styles_1_label)
        hlayout_1.addWidget(add_button_1)
        container_1 = QWidget()
        container_1.setLayout(hlayout_1)

        self.styles_2 = self.create_multiple_selection_list(DEFAULT_LEVEL_2_STYLES)
        styles_2_label = QLabel('Styles for level 2:')
        add_button_2 = QPushButton('+')
        add_button_2.mousePressEvent = lambda x: self.addListItem("styles_2")
        hlayout_2 = QHBoxLayout()
        hlayout_2.setContentsMargins(0, 10, 10, 10)
        hlayout_2.setSpacing(0)
        hlayout_2.addWidget(styles_2_label)
        hlayout_2.addWidget(add_button_2)
        container_2 = QWidget()
        container_2.setLayout(hlayout_2)

        self.styles_3 = self.create_multiple_selection_list(DEFAULT_LEVEL_3_STYLES)
        styles_3_label = QLabel('Styles for level 3:')
        add_button_3 = QPushButton('+')
        add_button_3.mousePressEvent = lambda x: self.addListItem("styles_3")
        hlayout_3 = QHBoxLayout()
        hlayout_3.setContentsMargins(0, 10, 10, 10)
        hlayout_3.setSpacing(0)
        hlayout_3.addWidget(styles_3_label)
        hlayout_3.addWidget(add_button_3)
        container_3 = QWidget()
        container_3.setLayout(hlayout_3)

        self.app_form_layout.insertRow(1, "Index file:", index_file_selector)
        self.app_form_layout.insertRow(2, "Starting index from:", self.starting_index)
        self.app_form_layout.insertRow(3, "Regex element tag:", self.regex_tag)
        self.app_form_layout.insertRow(4, container_1, self.styles_1)
        self.app_form_layout.insertRow(5, container_2, self.styles_2)
        self.app_form_layout.insertRow(6, container_3, self.styles_3)

    def validate(self):
        selections = [[item.text() for item in styles.selectedItems()]
                      for styles in [self.styles_1, self.styles_2, self.styles_3]]
        return self.index_file is not None and any([len(x) > 0 for x in selections])

    def submit(self):
        if self.validate():
            kwargs = {'start_index_from': self.starting_index.value(),
                      'regex_key': self.regex_tag.currentText()}
            styles = []
            selections = [[item.text() for item in styles.selectedItems()]
                          for styles in [self.styles_1, self.styles_2, self.styles_3]]
            for styles_selected in selections:
                if len(styles_selected) > 0:
                    styles.append([style if style != 'NONE' else None for style in styles_selected])
            args = [self.index_file, styles]
            logger.info("Invoking book index generator with args=%s and kargs=%s" % (args, kwargs))
            self.warning.setText("")
            running = get_main_window_reference(self).invoke_long_running_process(generate_index, args=args,
                                                                                  kwargs=kwargs)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select at least an index file and a first level style")

    def cancel(self):
        self.index_file = None
        self.starting_index.setValue(1)
        self.regex_tag.setCurrentIndex(0)
        self.styles_1.clearSelection()
        self.styles_2.clearSelection()
        self.styles_3.clearSelection()
        self.warning.setText("")

    def setFile(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.ExistingFile)
        self.index_file, _ = file_dialog.getOpenFileName(self, "Open File", STORE_FOLDER,
                                                         "All Files(*);;Text Files(*.txt)")

    @staticmethod
    def create_multiple_selection_list(item_list):
        item_list_widget = QListWidget()
        item_list_widget.setAlternatingRowColors(True)
        item_list_widget.setSelectionMode(QAbstractItemView.ExtendedSelection)
        for item in item_list:
            list_item = QListWidgetItem()
            list_item.setText(item)
            item_list_widget.addItem(list_item)
        return item_list_widget

    def addListItem(self, variable_name):
        """
        Add a single item to the list widget.
        """
        text, ok = QInputDialog.getText(self, "New Item", "Add item:")
        if ok and text != "":
            list_item = QListWidgetItem()
            list_item.setText(text)
            self.__dict__[variable_name].addItem(list_item)


class NewResourcesRadarForm(BaseForm):
    def __init__(self, title):
        self.sections_group = None
        self.sections = None
        self.sections_fiction, self.sections_non_fiction, self.sections_audio = None, None, None
        self.new_section = None
        self.catalogues = None
        self.ebook_catalogue = None
        self.audiobook_catalogue = None
        self.period_label = None
        self.period = None
        self.gmail_group = None
        self.notification_by_email = None
        # self.password = None
        # self.new_titles_box = None
        self.warning = None
        self.scheduler = None
        self.pending_titles_to_be_notified_by_email = []
        super().__init__(title)

    def complete_form(self):
        self.sections_group = QGroupBox("Home page")

        self.sections = QGroupBox()
        self.sections_fiction = QCheckBox("Fiction")
        self.sections_fiction.setChecked(True)
        self.sections_non_fiction = QCheckBox("Non-fiction")
        self.sections_non_fiction.setChecked(True)
        self.sections_audio = QCheckBox("Audiobooks")
        self.sections_audio.setChecked(True)

        self.new_section = QCheckBox("New section")
        self.new_section.setChecked(True)

        self.catalogues = QGroupBox()
        self.ebook_catalogue = QCheckBox("Ebooks")
        self.ebook_catalogue.setChecked(True)
        self.audiobook_catalogue = QCheckBox("Audiobooks")
        self.audiobook_catalogue.setChecked(True)

        self.period_label = QLabel()
        self.period = QSlider(Qt.Horizontal, self)
        self.period.setMinimum(1)
        self.period.setMaximum(60)
        self.period.setValue(5)
        self.period.setTickInterval(5)
        self.period_update(self.period.value())
        self.period.valueChanged.connect(self.period_update)

        self.gmail_group = QGroupBox("GMail API configuration")
        self.notification_by_email = QCheckBox("Email")
        self.notification_by_email.setChecked(True)
        # self.password = QLineEdit()
        # self.password.setEchoMode(QLineEdit.Password)

        # self.new_titles_box = QTextBrowser()
        # self.new_titles_box.setFont(create_monospace_font())
        # self.new_titles_box.setOpenExternalLinks(True)
        # self.new_titles_box.setReadOnly(True)

        v_box = QVBoxLayout()
        h_box1 = QHBoxLayout()
        h_box1.addWidget(self.sections_fiction)
        h_box1.addWidget(self.sections_non_fiction)
        h_box1.addWidget(self.sections_audio)
        h_box2 = QHBoxLayout()
        h_box2.addWidget(self.new_section)
        v_box.addLayout(h_box1)
        v_box.addLayout(h_box2)
        self.sections.setLayout(v_box)
        self.sections_group.setLayout(v_box)

        v_box = QVBoxLayout()
        h_box1 = QHBoxLayout()
        h_box1.addWidget(self.ebook_catalogue)
        h_box1.addWidget(self.audiobook_catalogue)
        v_box.addLayout(h_box1)
        self.catalogues.setLayout(v_box)
        hlayout_1 = QHBoxLayout()
        hlayout_1.setContentsMargins(0, 15, 10, 10)
        hlayout_1.setSpacing(0)
        hlayout_1.addWidget(QLabel("Catalogues:"))
        container_1 = QWidget()
        container_1.setLayout(hlayout_1)

        v_box = QVBoxLayout()
        h_box1 = QHBoxLayout()
        h_box1.addWidget(self.notification_by_email)
        v_box.addLayout(h_box1)
        # h_box2 = QHBoxLayout()
        # label_pwd = QLabel("Password:")
        # h_box2.addWidget(label_pwd)
        # h_box2.addWidget(self.password)
        # v_box.addLayout(h_box2)
        self.gmail_group.setLayout(v_box)

        # Add all widgets to form layout
        self.app_form_layout.insertRow(1, "Sections:", self.sections_group)
        self.app_form_layout.insertRow(2, container_1, self.catalogues)
        self.app_form_layout.insertRow(3, self.period_label, self.period)
        self.app_form_layout.insertRow(4, "Notification:", self.gmail_group)
        # self.app_form_layout.insertRow(4, self.new_titles_box)

    def validate(self):
        observers = [self.sections_fiction, self.sections_non_fiction, self.sections_audio, self.new_section,
                     self.ebook_catalogue, self.audiobook_catalogue]
        if all([not checkbox.isChecked() for checkbox in observers if isinstance(checkbox, QCheckBox)]):
            return False, "Error: You should select at least one section to scan"
        if self.scheduler is not None and self.scheduler.is_alive():
            return False, "Error: A new titles scrapping process is already running"
        # if self.notification_by_email.isChecked() and self.password.text() == "":
        #     return False, "Error: You must write the password of your email account"
        return True, None

    def submit(self):
        is_valid, error_message = self.validate()
        if is_valid:
            self.scheduler = NewNessScheduler(self.sections_fiction.isChecked(),
                                              self.sections_non_fiction.isChecked(),
                                              self.sections_audio.isChecked(),
                                              self.new_section.isChecked(),
                                              self.ebook_catalogue.isChecked(),
                                              self.audiobook_catalogue.isChecked(),
                                              self.period.value(),
                                              self.on_new_title_detect,
                                              self.on_new_section_detect,
                                              self.on_catalogue_changed,
                                              self.on_request_done)
            kwargs = {'fiction': self.sections_fiction.isChecked(),
                      'non_fiction': self.sections_non_fiction.isChecked(),
                      'audio': self.sections_audio.isChecked(),
                      'new_section': self.new_section.isChecked(),
                      'ebook_catalogue': self.ebook_catalogue.isChecked(),
                      'audiobook_catalogue': self.audiobook_catalogue.isChecked(),
                      'period': self.period.value()}
            logger.info(f"Starting new resources radar with args={kwargs}")
            self.scheduler.start()
            logger.info("New resources scheduler started")
        else:
            self.warning.setText(error_message)

    def cancel(self):
        if self.scheduler:
            logger.info("Stopping new titles scheduler")
            self.scheduler.stop()
            if self.scheduler.is_alive():
                self.scheduler = None

    def period_update(self, value):
        self.period_label.setText("Period %02dm:" % value)

    @pyqtSlot(str)
    def on_new_title_detect(self, new_titles):
        if len(new_titles) > 0:
            play_sound_alert(NEW_RESOURCE_AUDIO)
            if self.notification_by_email.isChecked():
                titles_to_notify = new_titles[:] + self.pending_titles_to_be_notified_by_email
                subject = f"Novedad en ebiblio (NUEVO TÍTULO)"
                body_content = ""
                for new_title in titles_to_notify:
                    body_content += f"<p>Añadido en {new_title.get_html_snippet()}</p>\n"
                body = f"""
                <html>
                  <body>
                    {body_content}
                  </body>
                </html>
                """
                # is_ok = send_smtp_message(SENDER_EMAIL, self.password.text(), RECIPIENT_EMAIL, subject, body)
                is_ok = send_mail_by_gmail_api(RECIPIENT_EMAIL, subject, body)
                if not is_ok:
                    self.pending_titles_to_be_notified_by_email += new_titles[:]
                else:
                    self.pending_titles_to_be_notified_by_email = []
                logger.info(f"Email notification sent? {is_ok}")

    @pyqtSlot(str)
    def on_new_section_detect(self, new_sections):
        if len(new_sections) > 0:
            logger.info(f"New sections detected at home page: {new_sections}")
            play_sound_alert(NEW_SECTION_AT_HOME_AUDIO)
            # if self.notification_by_email.isChecked():
            #     subject = f"Novedad en ebiblio (SECCIÓN EN INICIO)"
            #     body_content = ""
            #     for new_section in new_sections:
            #         body_content += f"<p>{new_section}</p>\n"
            #     body = f"""
            #     <html>
            #       <body>
            #         {body_content}
            #       </body>
            #     </html>
            #     """
            #     is_ok = send_smtp_message(SENDER_EMAIL, self.password.text(), RECIPIENT_EMAIL, subject, body)
            #     logger.info(f"Email notification sent? {is_ok}")

    @pyqtSlot(str)
    def on_catalogue_changed(self, catalogue_diff):
        if any([len(changes) > 0 for catalogue, changes in catalogue_diff.items()]):
            logger.debug(f"Catalogue changes: {dict(catalogue_diff)}")
            notifiable = any([entry.counter > 1 for catalogue, changes in catalogue_diff.items()
                              for entry in changes])
            if notifiable:
                play_sound_alert(CATALOGUE_CHANGE_AUDIO)
                # if self.notification_by_email.isChecked() and notifiable:
                #     subject = f"Novedad en ebiblio (CAMBIOS EN CATÁLOGO)"
                #     body_content = ""
                #     for catalogue, changes in catalogue_diff.items():
                #         body_content += f"<p>Catalogue changes in &lt;{catalogue}&gt;:\n<ul>"
                #         for change in changes:
                #             body_content += f"<li>{change.get_html_snippet()}</li>\n"
                #         body_content += "</ul></p>"
                #     body = f"""
                #     <html>
                #       <body>
                #         {body_content}
                #       </body>
                #     </html>
                #     """
                #     is_ok = send_smtp_message(SENDER_EMAIL, self.password.text(), RECIPIENT_EMAIL, subject, body)
                #     logger.info(f"Email notification sent? {is_ok}")
                # else:
                #     logger.info("Change not notifiable by email")

    @pyqtSlot(str)
    def on_request_done(self):
        for widget in QApplication.instance().topLevelWidgets():
            if isinstance(widget, QMainWindow):
                message = (f"New titles request #{self.scheduler.counter} "
                           f"done at {datetime.datetime.now().strftime('%H:%M:%S')}")
                widget.statusBar().showMessage(message)
        logger.debug("New titles request done")


if __name__ == '__main__':
    import sys
    app = QApplication(sys.argv)
    window = GenerateIndexForm("Book index generator")
    sys.exit(app.exec_())
