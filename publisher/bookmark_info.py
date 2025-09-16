import datetime
import locale
import re
from unidecode import unidecode


class BookmarkInfo(object):
    def __init__(self, title, author, resource_format, resource_uri, raw_date=None):
        self.title = title
        # Workarounds to fix sorting of bookmark list using author content
        self.author = author[:].replace('"', '').strip()  # Fixing author like ' "AUTHOR" '
        self.author = unidecode(self.author[0], "utf-8") + self.author[1:]  # Fixing author like "Áutor"
        self.resource_format = resource_format
        self.uri = resource_uri
        if raw_date is None:
            self.date = datetime.date.today().strftime('%Y-%m-%d')
        else:
            # Example: 24 feb 2023 a las 15:53
            saved = locale.getlocale(locale.LC_TIME)
            try:
                locale.setlocale(locale.LC_TIME, 'es_ES')
                formatted_date = raw_date.replace(' a las', '')
                formatted_date = re.sub("([a-z]+)", "\\1.", formatted_date)
                datetime_obj = datetime.datetime.strptime(formatted_date, '%d %b %Y %H:%M')
                self.date = datetime_obj.strftime('%Y-%m-%d %H:%M')
            except ValueError:
                self.date = raw_date
            finally:
                locale.setlocale(locale.LC_TIME, saved)

    def __str__(self):
        author_uni = unidecode(self.author, "utf-8")
        title_uni = unidecode(self.title, "utf-8")
        resource_format = self.resource_format.replace('http://schema.org/', '')
        return "{:<16s} [{:<20.20s} / {:<40.40s}] [{:^9s}] [{:<60s}]".format(self.date,
                                                                             unidecode(author_uni),
                                                                             unidecode(title_uni),
                                                                             resource_format.upper(),
                                                                             self.uri)
