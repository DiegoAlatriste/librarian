from inspect import signature
from playsound3 import playsound
import sys
import traceback
from publisher.base_logger import logger
from gui.settings import AUDIO_FOLDER
from PyQt5 import QtCore
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QWidget, QMainWindow


# This example uses QThreads, which means that the threads at the Python level
# are named something like "Dummy-1". The function below gets the Qt name of the
# current thread.
def get_current_thread_name():
    return QtCore.QThread.currentThread().objectName()


def create_monospace_font():
    font = QFont("Courier")
    font.setStyleHint(QFont.Monospace)
    font.setPointSize(8)
    font.setFixedPitch(True)
    return font


def get_main_window_reference(reference):

    def search_recursively(obj):
        if isinstance(obj, QMainWindow):
            return obj
        elif isinstance(obj, QWidget):
            return search_recursively(obj.parent())
        else:
            return None

    return search_recursively(reference)


def play_sound_alert(sound_name):
    sound_path = rf"{AUDIO_FOLDER}\{sound_name}"
    logger.info(f"Playing audio <{sound_path}>")
    playsound(sound_path, block=False)


class WorkerSignals(QObject):
    '''
    Defines the signals available from a running worker thread.

    Supported signals are:

    finished
    No data

    error
    `tuple` (exctype, value, traceback.format_exc() )

    result
    `object` data returned from processing, anything

    '''
    started = pyqtSignal(str, list, dict)
    finished = pyqtSignal(str)
    error = pyqtSignal(tuple)
    result = pyqtSignal(object)


class Worker(QObject):
    """
    Worker thread

    :param callback: The function callback to run on this worker
    :thread. Supplied args and kwargs will be passed through to the runner.
    :type callback: function
    :param args: Arguments to pass to the callback function
    :param kwargs: Keywords to pass to the callback function
    :
    """

    def __init__(self, fn, args=[], kwargs={}):
        super(Worker, self).__init__()
        # Store constructor arguments (re-used for processing)
        self.fn = fn
        self.args = args
        if "user" in kwargs and "user" not in signature(fn).parameters:
            del kwargs["user"]
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    @pyqtSlot()
    def run(self):
        """
        Initialise the runner function with passed args, kwargs.
        """

        # Retrieve args/kwargs here; and fire processing using them
        try:
            result = self.fn(*self.args, **self.kwargs)
            self.signals.started.emit(self.fn.__name__, self.args, self.kwargs)
        except:
            traceback.print_exc()
            exctype, value = sys.exc_info()[:2]
            self.signals.error.emit((exctype, value, traceback.format_exc()))
        else:
            self.signals.result.emit(result)  # Return the result of the proces sing
        finally:
            self.signals.finished.emit(self.fn.__name__)  # Done
