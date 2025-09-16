import logging
import logging.handlers as handlers
import os
import sys
from publisher.settings import STORE_FOLDER

logger = logging
logger.basicConfig(format='%(asctime)s,%(msecs)03d %(filename)s::%(funcName)s %(levelname)s - %(message)s',
                   datefmt='%H:%M:%S', level=logging.INFO)

# create logger
logger = logging.getLogger('book_scraper')
logger.setLevel(logging.INFO)

selenium_wire_logger = logging.getLogger('seleniumwire')
selenium_wire_logger.setLevel(logging.WARNING)

# create file handler which logs even debug messages
log_file_name = 'newspapers.log' if os.path.basename(sys.argv[0]) == 'newspaper_scraper.py' else 'ebooks.log'
log_file_name = r"%s\%s" % (STORE_FOLDER, log_file_name)
# fh = logging.FileHandler(log_file_name, encoding='utf-8')
fh = handlers.TimedRotatingFileHandler(log_file_name, when="midnight", interval=1, encoding='utf-8')
fh.suffix = "%Y%m%d"
fh.setLevel(logging.INFO)

# create console handler with a higher log level
# ch = logging.StreamHandler()
# ch.setLevel(logging.DEBUG)

# create formatter and add it to the handlers
"""
args, asctime, created, exc_info, filename, funcName, levelname, levelno, lineno, message, module, msecs
msg, name, pathname, process, processName, relativeCreated, stack_info, thread, threadName
"""
line_format = '%(asctime)s %(filename)s::%(funcName)s %(levelname)s %(message)s'
formatter = logging.Formatter(line_format)
fh.setFormatter(formatter)
# ch.setFormatter(formatter)

# add the handlers to the logger
logger.addHandler(fh)
# logger.addHandler(ch)

invocation_script = sys.argv[0].split("\\")[-1]
if invocation_script == "publisher_gui.py":
    logger.debug("Paned log viewer configured")
else:
    logger.debug("Paned log viewer not required")
