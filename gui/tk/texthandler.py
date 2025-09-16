import logging
import re
import tkinter
from gui.settings import TAG_PROCESS_END, TAG_ERROR, TAG_WARNING


class TextHandler(logging.Handler):
    """This class allows you to log to a Tkinter Text or ScrolledText widget"""
    def __init__(self, text):
        # run the regular Handler __init__
        logging.Handler.__init__(self)
        # Store a reference to the Text it will log to
        self.text = text

    def emit(self, record):
        msg = self.format(record)
        if record.levelno == logging.WARNING:
            tag = TAG_WARNING
        elif record.levelno == logging.ERROR:
            tag = TAG_ERROR
        elif re.search(r"Function.*?took.*?seconds", record.message, re.MULTILINE):
            tag = TAG_PROCESS_END
        else:
            tag = None

        def append():
            self.text.configure(state='normal')
            if tag:
                self.text.insert(tkinter.END, msg + '\n', tag)
            else:
                self.text.insert(tkinter.END, msg + '\n')
            self.text.configure(state='disabled')
            # Autoscroll to the bottom
            self.text.yview(tkinter.END)
            self.text.event_generate('<<Change>>', data=msg)

        # This is necessary because we can't modify the Text from other threads
        self.text.after(0, append)
