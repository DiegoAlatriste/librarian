from collections import defaultdict
from lxml.html import fromstring
import re
import requests
import schedule
import sys
import threading
import time
from unidecode import unidecode
from publisher.base_logger import logger
from publisher.settings import (LIBRARY_URL, NEW_NON_FICTION_BOOK_SECTION, NEW_FICTION_BOOK_SECTION,
                                NEW_AUDIOBOOK_SECTION, EXCLUDED_SECTIONS, EBOOK_CATALOGUE_URL, AUDIO_CATALOGUE_URL,
                                RADAR_CATEGORIES_DICT, NEW_FICTION_RADAR_KEY, NEW_NONFICTION_RADAR_KEY,
                                NEW_AUDIOBOOK_RADAR_KEY, NEW_SECTION_RADAR_KEY,
                                EBOOK_CATALOGUE_RADAR_KEY, AUDIOBOOK_CATALOGUE_RADAR_KEY,
                                HOME_CATEGORIES, CATALOGUE_CATEGORIES)


class NewResourceInfo(object):
    def __init__(self, title, author, resource_uri, category):
        self.title = unidecode(title, "utf-8")
        self.author = unidecode(author, "utf-8")
        self.uri = resource_uri
        self.category = unidecode(category, "utf-8")

    def get_html_snippet(self):
        html = (f"<a href='{self.uri}' target='_blank'>{self.category.upper()}: "
                f"<i>{self.title}</i> (<b>{self.author}</b>)</a>")
        return html

    def __str__(self):
        return f"<{self.title} ({self.author})> <{self.uri}>"

    def __repr__(self):
        return self.__str__()

    def __hash__(self):
        return hash(self.__repr__())

    def __eq__(self, other):
        if isinstance(other, NewResourceInfo):
            return self.title == other.title and self.author == other.author and self.uri == other.uri
        return False


class CatalogueEntry(object):
    def __init__(self, subject, counter, resource_uri, category):
        self.subject = unidecode(subject, "utf-8")
        self.counter = counter
        self.uri = resource_uri
        self.category = unidecode(category, "utf-8")

    def get_html_snippet(self, with_sign=True):
        if with_sign:
            html = f"<a href='{self.uri}' target='_blank'>{self.subject} ({self.counter:+d})</a>"
        else:
            html = f"<a href='{self.uri}' target='_blank'>{self.subject} ({self.counter})</a>"
        return html

    def __str__(self):
        return f"<{self.subject} ({self.counter}) {self.category}>"

    def __repr__(self):
        return self.__str__()

    def __hash__(self):
        return hash(self.__repr__())

    def __eq__(self, other):
        if isinstance(other, CatalogueEntry):
            return self.subject == other.subject and self.counter == other.counter and self.category == other.category
        return False

    def diff(self, other):
        if isinstance(other, CatalogueEntry):
            if self.subject == other.subject and self.uri == other.uri:
                return CatalogueEntry(self.subject, other.counter - self.counter, self.uri, self.category)
        return self


class NewNessScheduler(threading.Thread):
    def __init__(self, fiction, non_fiction, audio, new_section, ebook_catalogue, audiobook_catalogue, period,
                 callback_new_title, callback_new_section, callback_catalogue_change, callback_request):
        super().__init__()
        self.fiction = fiction
        self.non_fiction = non_fiction
        self.audio = audio
        self.new_section = new_section
        self.ebook_catalogue = ebook_catalogue
        self.audiobook_catalogue = audiobook_catalogue
        self.period = period
        self.library = scrape_sections_at_home(fiction=fiction, non_fiction=non_fiction, audio=audio,
                                               new_section=new_section)
        self.catalogue = scrape_catalogues(ebooks=ebook_catalogue, audiobooks=audiobook_catalogue)
        logger.debug(self.library)
        self.callback = callback_new_title if callable(callback_new_title) else None
        self.callback_section = callback_new_section if callable(callback_new_section) else None
        self.callback_catalogue_change = callback_catalogue_change if callable(callback_catalogue_change) else None
        self.callback_request = callback_request if callable(callback_request) else None
        self.cancel_requested = False
        self.counter = 0
        self.lock = threading.Lock()

    def __job__(self):
        self.counter += 1
        home_state = scrape_sections_at_home(fiction=self.fiction, non_fiction=self.non_fiction, audio=self.audio,
                                             new_section=self.new_section)
        catalogues = scrape_catalogues(ebooks=self.ebook_catalogue, audiobooks=self.audiobook_catalogue)
        logger.debug("New states received from home and catalogues")
        if self.callback_request:
            self.callback_request()
        new_resources_found, new_sections_found = get_and_update_new_elements_from_home(self.library, home_state)
        catalogue_changes_found = get_diff_and_update_catalogues(self.catalogue, catalogues)

        with self.lock:
            if self.callback:
                self.callback(new_resources_found)
            if self.callback_section:
                self.callback_section(new_sections_found)
            if self.callback_catalogue_change:
                self.callback_catalogue_change(catalogue_changes_found)

    def __run_threaded__(self):
        job_thread = threading.Thread(target=self.__job__)
        job_thread.start()

    def run(self):
        scheduler = schedule.every(self.period).minutes.do(self.__run_threaded__)
        while True:
            schedule.run_pending()
            time.sleep(1)
            if self.cancel_requested:
                schedule.cancel_job(scheduler)
                break

    def stop(self):
        self.cancel_requested = True

    def get_diff_catalogue_entry_wrt_stored_catalogue(self, current_catalogue_entry, catalogue_type):
        for catalogue_item in self.catalogue[catalogue_type]:
            if catalogue_item.subject == current_catalogue_entry.subject:
                return catalogue_item.diff(current_catalogue_entry)
        return current_catalogue_entry


def scrape_new_resource_in_section(section_key, html_content):
    section_title = RADAR_CATEGORIES_DICT[section_key]
    xpath_query = f"//article/div/div/header/h2/a[text()[contains(.,'{section_title}')]]/../../../" \
                  "div/div/ul/li/article/div/div[@class='display-cover-content']/"\
                  "div[@class='display-cover-content__group']"

    elements = html_content.xpath(xpath_query)
    output = []
    for element in elements:
        title = element.xpath("./header/a/h3")[0].text
        author = element.xpath("./p/a/span/span[@itemprop='name']")[0].text
        book_url = f'{LIBRARY_URL[:-1]}{element.xpath("./header/a")[0].get("href")}'
        newness = NewResourceInfo(title, author, book_url, section_title)
        output.append(newness)
    return output


def scrape_new_section_in_home(html_content):
    elements = html_content.xpath(f"//article/div/div/header/h2/a")
    output = [element.text.strip() for element in elements if element.text.strip() not in EXCLUDED_SECTIONS]
    return output


def scrape_catalogue_items_by_subject(resource_key, html_content):
    resource_type = RADAR_CATEGORIES_DICT[resource_key]
    output = []
    xpath_query = f"//div[@class='nav-box']//h3[@class='nav-box__title' and text()='Materia']/../ul/li/a"
    elements = html_content.xpath(xpath_query)
    for element in elements:
        subject_url = f'{LIBRARY_URL[:-1]}{element.get("href")}'
        items_counter = element.xpath(f"./span[@class='count']")
        if len(items_counter) == 1:
            matches = re.search(r'\((\d+)\)', items_counter[0].text)
            if matches and len(matches.groups()) == 1:
                output.append(CatalogueEntry(element.text.replace('\xa0', ''), int(matches.group(1)), subject_url,
                                             resource_type))

    xpath_query = f"//div[@class='nav-box']/ul[@class='nav-list']/li/a/strong[text()='{resource_type}']"\
                  "/../span[@class='count']"
    items_counter = html_content.xpath(xpath_query)
    matches = re.search(r'\((\d+)\)', items_counter[0].text)
    if matches and len(matches.groups()) == 1:
        section_url = f'{LIBRARY_URL[:-1]}{items_counter[0].xpath("../.")[0].get("href")}'
        output.append(CatalogueEntry("total", int(matches.group(1)), section_url, resource_type))
    return output


def scrape_sections_at_home(fiction=True, non_fiction=False, audio=False, new_section=False):
    output = {}
    # Home page
    page = requests.get(LIBRARY_URL)
    html_content = fromstring(page.text)
    if fiction:
        output[NEW_FICTION_RADAR_KEY] = scrape_new_resource_in_section(NEW_FICTION_RADAR_KEY, html_content)
    if non_fiction:
        output[NEW_NONFICTION_RADAR_KEY] = scrape_new_resource_in_section(NEW_NONFICTION_RADAR_KEY, html_content)
    if audio:
        output[NEW_AUDIOBOOK_RADAR_KEY] = scrape_new_resource_in_section(NEW_AUDIOBOOK_RADAR_KEY, html_content)
    if new_section:
        output[NEW_SECTION_RADAR_KEY] = scrape_new_section_in_home(html_content)
    return output


def scrape_catalogues(ebooks=False, audiobooks=False):
    output = {}
    if ebooks:
        page = requests.get(EBOOK_CATALOGUE_URL)
        html_content = fromstring(page.text)
        output[EBOOK_CATALOGUE_RADAR_KEY] = scrape_catalogue_items_by_subject(EBOOK_CATALOGUE_RADAR_KEY, html_content)
    if audiobooks:
        page = requests.get(AUDIO_CATALOGUE_URL)
        html_content = fromstring(page.text)
        output[AUDIOBOOK_CATALOGUE_RADAR_KEY] = scrape_catalogue_items_by_subject(AUDIOBOOK_CATALOGUE_RADAR_KEY,
                                                                                  html_content)
    return output


def get_and_update_new_elements_from_home(old_state, new_state):
    new_resources_found = []
    new_sections_found = []
    for section, resources in new_state.items():
        for item in resources:
            if item not in old_state[section]:
                logger.info(f"New resource found in <{section}>: {item}")
                if isinstance(item, NewResourceInfo):
                    new_resources_found.append(item)
                elif isinstance(item, str):
                    new_sections_found.append(item)
                old_state[section].append(item)
    return new_resources_found, new_sections_found


def get_diff_and_update_catalogues(old_state, new_state):
    catalogue_changes_found = defaultdict(lambda: [])
    for section, resources in new_state.items():
        for item in resources:
            if item not in old_state[section]:
                diff = get_diff_catalogue_entry_wrt_stored_catalogue(item, old_state[section])
                catalogue_changes_found[section].append(diff)
                logger.info(f"New catalogue entry found in <{section}>: {item}. Delta: {diff}")
                update_catalogue(item, old_state[section])
    return catalogue_changes_found


def get_diff_catalogue_entry_wrt_stored_catalogue(current_catalogue_entry, stored_catalogue_state):
    for catalogue_item in stored_catalogue_state:
        if catalogue_item.subject == current_catalogue_entry.subject:
            return catalogue_item.diff(current_catalogue_entry)
    return current_catalogue_entry


def update_catalogue(current_catalogue_entry, stored_catalogue_state):
    for catalogue_item in stored_catalogue_state:
        if catalogue_item.subject == current_catalogue_entry.subject:
            catalogue_item.counter = current_catalogue_entry.counter


def main():
    if sys.argv[1] == "new_books":
        found = scrape_new_resource_in_section(NEW_FICTION_BOOK_SECTION)
        found += scrape_new_resource_in_section(NEW_NON_FICTION_BOOK_SECTION)
        logger.debug(f"New titles found: {len(found)}")
    elif sys.argv[1] == "new_audiobooks":
        found = scrape_new_resource_in_section(NEW_AUDIOBOOK_SECTION)
        logger.debug(f"New titles found: {len(found)}")
    else:
        period = 1
        scheduler = NewNessScheduler(True, True, False, period)
        scheduler.start()
        logger.info("Started")
        for i in range(2):
            logger.info("Sleeping")
            time.sleep(3*60*period)
        scheduler.stop()


if __name__ == '__main__':
    main()
