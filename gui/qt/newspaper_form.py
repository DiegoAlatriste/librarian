from PyQt5.QtWidgets import QApplication, QLineEdit, QSpinBox, QComboBox, QCalendarWidget
from gui.qt.base_form import BaseForm
from gui.qt.utils import get_main_window_reference
from publisher.base_logger import logger
from publisher.settings import PUBLICATIONS
from publisher.newspaper_scraper import download_newspaper


class NewspaperScraperForm(BaseForm):
    def __init__(self, title):
        self.usual_publications = None
        self.publication = None
        self.supplement = None
        self.page_pattern_prefix = None
        self.starting_at = None
        self.publication_date = None
        super().__init__(title)

    def initializeUI(self):
        """
        Initialize the window and display its contents to the screen
        """
        self.setGeometry(100, 100, 300, 400)
        self.setWindowTitle('Newspaper scraper form')
        self.formWidgets()
        self.show()

    def complete_form(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        self.usual_publications = QComboBox()
        self.usual_publications.addItems(list(PUBLICATIONS.keys()))
        self.usual_publications.currentIndexChanged.connect(self.option_changed)
        self.publication = QLineEdit()
        self.publication.resize(100, 100)
        self.supplement = QLineEdit()
        self.supplement.resize(100, 100)
        self.page_pattern_prefix = QLineEdit()
        self.page_pattern_prefix.resize(100, 100)
        publication = self.usual_publications.currentText()
        supplement, page_pattern_prefix = PUBLICATIONS[publication]
        if publication in PUBLICATIONS:
            self.publication.setText(publication)
            self.supplement.setText(supplement)
            self.page_pattern_prefix.setText(page_pattern_prefix)
        self.starting_at = QSpinBox()
        self.starting_at.setRange(1, 99)
        self.publication_date = QCalendarWidget()
        self.publication_date.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        # self.publication_date.setFixedHeight(200)
        # self.publication_date.adjustSize()

        self.app_form_layout.insertRow(1, "Regular titles:", self.usual_publications)
        self.app_form_layout.insertRow(2, "Publication:", self.publication)
        self.app_form_layout.insertRow(3, "Supplement:", self.supplement)
        self.app_form_layout.insertRow(4, "Pattern prefix:", self.page_pattern_prefix)
        self.app_form_layout.insertRow(5, "Starting at page:", self.starting_at)
        self.app_form_layout.insertRow(6, "Publication date:", self.publication_date)

    def option_changed(self, ix):
        combo = self.sender()
        text = combo.itemText(ix)
        supplement, page_pattern_prefix = PUBLICATIONS[text]
        if text in PUBLICATIONS:
            self.publication.setText(text)
            self.supplement.setText(supplement)
            self.page_pattern_prefix.setText(page_pattern_prefix)

    def validate(self):
        validations = [self.publication.text(), self.page_pattern_prefix.text()]
        return all(validations)

    def submit(self):
        calendar_value = self.publication_date.selectedDate().toString("yyyy/MM/dd")
        supplement_value = self.supplement.text() if self.supplement.text() else None

        if self.validate():
            self.warning.setText("")
            kwargs = {'newspaper': self.publication.text(), 'supplement': supplement_value,
                      'page_pattern_prefix': self.page_pattern_prefix.text(),
                      'starting_page': self.starting_at.value(), 'date': calendar_value}
            logger.info("Invoking newspaper scraper with %s" % kwargs)
            self.warning.setText("")
            running = get_main_window_reference(self).invoke_long_running_process(download_newspaper,
                                                                                  kwargs=kwargs)
            if not running:
                self.warning.setText("There is another process running right now")
        else:
            self.warning.setText("Error: you must select a publication")

    def cancel(self):
        self.supplement.setText("")
        self.warning.setText("")


if __name__ == '__main__':
    import sys
    app = QApplication(sys.argv)
    window = NewspaperScraperForm("Newspaper scraper")
    sys.exit(app.exec_())
