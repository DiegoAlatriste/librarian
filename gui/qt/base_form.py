from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QLabel, QFormLayout, QDialogButtonBox)


class BaseForm(QWidget):
    def __init__(self, title_header):
        super().__init__()
        self.title_header = title_header
        self.title = None
        self.warning = None
        self.submit_cancel_button = None
        self.app_form_layout = None
        self.initializeUI()

    def initializeUI(self):
        """
        Initialize the window and display its contents to the screen
        """
        self.setGeometry(100, 100, 300, 400)
        self.setWindowTitle(self.title_header)
        self.formWidgets()
        self.show()

    def formWidgets(self):
        """
        Create widgets that will be used in the application form.
        """
        # Create widgets
        self.title = QLabel(self.title_header)
        self.title.setObjectName("title")
        self.title.setAlignment(Qt.AlignCenter)
        self.warning = QLabel("")
        self.warning.setObjectName("warning")
        self.warning.setAlignment(Qt.AlignCenter)
        self.submit_cancel_button = QDialogButtonBox()
        self.submit_cancel_button.addButton("Accept", QDialogButtonBox.AcceptRole)
        self.submit_cancel_button.addButton("Cancel", QDialogButtonBox.RejectRole)
        self.submit_cancel_button.accepted.connect(self.submit)
        self.submit_cancel_button.rejected.connect(self.cancel)

        # Create form layout
        self.app_form_layout = QFormLayout()

        # Add all widgets to form layout
        self.app_form_layout.addRow(self.title)
        self.app_form_layout.addRow(self.warning)
        self.app_form_layout.addRow(self.submit_cancel_button)

        self.complete_form()
        self.setLayout(self.app_form_layout)

    def complete_form(self):
        pass

    def validate(self):
        pass

    def submit(self):
        pass

    def cancel(self):
        pass
