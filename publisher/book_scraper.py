import os.path
import pandas as pd
import requests
import random
from urllib.parse import urljoin
from selenium.common.exceptions import (NoSuchElementException, ElementClickInterceptedException, TimeoutException,
                                        MoveTargetOutOfBoundsException, SessionNotCreatedException)
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from seleniumwire import webdriver
from publisher.book_info import BookInfo, SectionTree
from publisher.bookmark_info import BookmarkInfo
from publisher.settings import *
from publisher.epub_generator import EpubGenerator
from publisher.transformers import *
from publisher.utils import *


class BookAgent(object):
    def __init__(self, *args, **kwargs):
        logger.debug("BookAgent constructor invoked with args <%s>, kwargs <%s>" % (args, kwargs))
        self.url = kwargs["url"]
        self.counter_pages = 0
        self.book_format = kwargs["book_format"]
        self.alt_preview_url = kwargs["preview_url"]
        self.crop_pdf = "crop_rectangle" in kwargs and kwargs["crop_rectangle"] is not None
        self.crop_rectangle = kwargs["crop_rectangle"]
        self.multi_book = "multi_book" in kwargs and kwargs["multi_book"]
        self.waiting_time_between_pages = kwargs["waiting_time"]
        self.starting_at = kwargs["start_index"]
        self.first_shift_at_page = kwargs["first_shift_at_page"] if "first_shift_at_page" in kwargs else None
        self.user = kwargs["user"] if "user" in kwargs else USERS[0]
        self.state = {}
        self.book_title = None
        self.book_author = None
        self.is_journal = False
        self.book_url = None
        self.book_folder = None
        self.session = None
        self.book_info = None
        self.comic_viewer = False
        self.is_settings_fixed = False
        self.no_progress_attempts = 0
        self.last_progress = 0
        self.current_page = 0
        self.total_pages = 0
        self.preview_file = None
        self.preview_style_files = []
        self.ignore_toc = False
        self.table_of_contents = []  # List of SectionTree objects
        self.section_link_mapping = {}  # Dictionary <Section>: <relative link href> get from Index page
        self.last_section_created = None
        self.metadata = {}  # Dictionary extracted from the menu bar
        self.bookmarks = defaultdict(lambda: [])
        self.loans_timeseries = {}
        self.driver = self.build_web_driver(kwargs["book_format"])
        self.driver.delete_all_cookies()
        self.driver.set_page_load_timeout(120)
        self.driver.maximize_window()
        self.driver.get(self.url)
        self.user_agent = self.driver.execute_script("return navigator.userAgent")
        if self.book_format in [FIXED_FORMAT_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            self.iframe_xpath_query = "//iframe[contains(@class, 'readium-navigator-iframe')" \
                                      " and contains(@class, 'loaded')]"
        else:
            self.iframe_xpath_query = "//div[@id='content']/div/" \
                                      "iframe[@class='readium-navigator-iframe'" \
                                      " and not(contains(@style, 'visibility: hidden'))]"
        self.pdf_container_id = "pageContainer"
        self.scroll_javascript = """for (i=0; i<window.frames.length;i++) {
                window.frames[i].scrollTo(0, window.frames[i].document.body.scrollHeight)
        }"""

    def set_or_create_folder(self):
        """
        Store the book folder tree and create it if it doesn't exist
        The book folder tree contains:
            - a root folder called SURNAME, Name - Book title
            - Sub-folders:
                - Images
                - Preview
                - Styles
                - Text
        :return:
        """
        # print("Creating or setting book folder")
        reformat_title = reformat_special_characters_text(self.book_title)
        reformat_title = shorten_string(reformat_title)
        root_folder = AUDIOBOOKS_FOLDER if self.book_format == AUDIO_BOOK else STORE_FOLDER
        if self.is_journal:
            book_folder = "%s\\%s" % (root_folder, reformat_title)
        else:
            if ' ' in self.book_author:
                author_split = self.book_author.split(' ')
                author = "%s, %s" % (author_split[-1].upper(), ' '.join(author_split[:-1]))
            else:
                author = self.book_author
            author = author.replace('/', "&")
            book_folder = "%s\\%s - %s" % (root_folder, author, reformat_title)
        if not os.path.exists(book_folder):
            os.makedirs(book_folder)
            logger.info("Book folder created at <%s>" % book_folder)
            if self.book_format not in [AUDIO_BOOK, PDF_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
                folders = [FONTS_SUBFOLDER, IMAGES_SUBFOLDER, PREVIEW_SUBFOLDER, CSS_SUBFOLDER,
                           HTML_SUBFOLDER, MISC_SUBFOLDER]
                for folder in folders:
                    os.makedirs("%s\\%s" % (book_folder, folder))
        self.book_folder = book_folder

    def clean_before_read(self):
        extension = "epub" if self.book_format in [STANDARD_BOOK, FIXED_FORMAT_BOOK] else "pdf"
        previous_output_files = [filename for filename in os.listdir(self.book_folder)
                                 if filename.lower().endswith('.%s' % extension)]
        for f in previous_output_files:
            os.remove(r"%s\%s" % (self.book_folder, f))
            logger.info("Deleting previous file <%s>" % f)

    def fix_folder(self):
        if self.book_title != self.book_info.title.strip():
            reformat_title = reformat_special_characters_text(self.book_info.title)
            if self.is_journal:
                book_folder = "%s\\%s" % (STORE_FOLDER, reformat_title)
            else:
                author_split = self.book_author.split(' ')
                author = "%s, %s" % (author_split[-1].upper(), ' '.join(author_split[:-1]))
                book_folder = "%s\\%s - %s" % (STORE_FOLDER, author, reformat_title)
            if not os.path.exists(book_folder):
                logger.info("Folder name fixed from <%s> to <%s>" % (self.book_folder, book_folder))
                os.rename(self.book_folder, book_folder)
                self.book_folder = book_folder
            else:
                logger.info("Fixed folder name already exists")
        else:
            logger.debug("Book folder renaming is not required")

    @staticmethod
    def build_web_driver(resource_format):
        # 0 – To save all files downloaded via the browser on the user’s desktop.
        # 1 – To save all files downloaded via the browser on the Downloads folder
        # 2 – To save all files downloaded via the browser on the folder specified for the most recent downld.
        # options.set_preference("browser.download.folderList", 2)
        # # This setting allows the user to specify whether the Download Manager window
        # # # should be displayed or not when file downloading starts.
        # options.set_preference("browser.download.manager.showWhenStarting", False)
        # # The directory name to save the downloaded files.
        # options.set_preference("browser.download.dir", self.book_folder)
        # # A comma-separated list of MIME types to save to disk without asking what to use to open the file.
        # # CSS       – text/css
        # # GIF       – image/gif
        # # JPG, JPEG – image/jpeg
        # # TIF, TIFF – image/tiff
        # # Others    – image/png, image/bmp, image/webp
        # options.set_preference("browser.helperApps.neverAsk.saveToDisk",
        #                        "text/css,image/gif,image/jpeg,image/tiff,image/png,image/bmp,image/webp")
        # # popup window at bottom right corner of the screen will not appear once all downloads are finished
        # options.set_preference("browser.download.manager.showAlertOnComplete", False)
        # if resource_format == FIXED_FORMAT_AS_PDF_BOOK:
        #     from selenium.webdriver.firefox.service import Service
        #     from selenium.webdriver.firefox.options import Options
        #     options = Options()
        #     profile_path = r"D:\Data Science\Applications\Projects\Books\webprofile"
        #     options.set_preference('profile', profile_path)
        #     firefox_service = Service(r"C:\dev\webdrivers\geckodriver.exe")
        #     return webdriver.Firefox(service=firefox_service, options=options)
        # else:
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        options = Options()
        # caps = webdriver.DesiredCapabilities.CHROME.copy()
        # caps['acceptInsecureCerts'] = True
        options.add_experimental_option("excludeSwitches", ['enable-automation'])
        options.add_argument("--disable-search-engine-choice-screen")
        chrome_service = Service(r"C:\dev\webdrivers\chromedriver.exe")
        wire_opts = {
            'disable_capture': False,       # Intercept/store any requests.
            'request_storage': 'memory',    # Store requests and responses in memory only
            'request_storage_max_size': 10  # Store no more than 10 requests in memory
        }
        try:
            configured_driver = webdriver.Chrome(service=chrome_service, options=options,
                                                 seleniumwire_options=wire_opts)
            return configured_driver
        except SessionNotCreatedException as snce:
            logger.error(f"Error creating web driver. Probable driver upgrade required. Error message: <{snce.msg}>")
            raise snce

    def login(self):
        login_href = WebDriverWait(self.driver, 20, poll_frequency=0.5)\
            .until(EC.visibility_of_element_located((By.PARTIAL_LINK_TEXT, 'Mi Cuenta')))
        login_href.click()
        login = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
            .until(EC.visibility_of_element_located((By.NAME, 'login')))
        password = self.driver.find_element(By.NAME, "password")
        login.send_keys(self.user[0])
        password.send_keys(self.user[1])
        submit = login.find_element(By.XPATH, "//button[text()='Conectarse']")
        submit.click()
        error_in_logging, message = self.check_if_error_is_shown()
        if error_in_logging:
            logger.warning("Logging can't be done: <%s>" % message)
            raise Exception("Logging can't be done: <%s>" % message)
        else:
            logger.info(f"Logging done as user <{self.user[2]}>")

    def load_profile(self):
        profile = WebDriverWait(self.driver, 20, poll_frequency=0.5)\
                     .until(EC.visibility_of_element_located((By.ID, "account-menu-controller")))
        # profile.click()
        self.driver.execute_script("arguments[0].click();", profile)
        logger.info("Profile options displayed")

    def load_profile_section(self, section):
        my_books = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
                   .until(EC.visibility_of_element_located((By.XPATH, f"//a[text()='{section}']")))
        my_books.click()
        logger.info(f"Profile section <{section}> loaded")

    def load_bookshelf(self):
        self.load_profile_section("Préstamos y reservas")

    def load_history(self):
        self.load_profile_section("Historial")

    def load_bookmarks(self):
        self.load_profile_section("Favoritos")

    def capture_page(self):
        try:
            xpath_query = "//nav[@class='pagination']/span[@class='page current']"
            page = WebDriverWait(self.driver, 20, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            self.counter_pages = int(page.text.strip())
        except TimeoutException as te:
            logger.warning("Impossible to capture the bookmark page number. Retrying...")
            if self.check_loading_page_error():
                self.driver.refresh()
                waiting_time = 10
                logger.debug(f"Just before waiting <{waiting_time}> seconds")
                time.sleep(waiting_time)
                self.capture_page()
            else:
                raise te

    def check_loading_page_error(self):
        try:
            self.driver.find_element(By.XPATH, "//title[text()='502 Bad Gateway']")
            return True
        except NoSuchElementException:
            return False

    def capture_bookmark(self, bookmark_type=WAITING_LIST_BOOKMARK):
        xpath_query = "//article/div/div/div"
        if bookmark_type == AVAILABLE_BOOKMARK:
            xpath_query += "/form[starts-with(@action,'/media')]"
        elif bookmark_type == WAITING_LIST_BOOKMARK:
            xpath_query += "/p[@class='next-availability']/span[@class='date']/.."
        elif bookmark_type == UNAVAILABLE_BOOKMARK:
            xpath_query += "/p[@class='next-availability'"\
                           "   and text()='En este momento no hay reservas libres. Inténtelo más adelante']"
        xpath_query += "/../../../.."
        number_of_bookmark = 0
        try:
            selected_bookmarks = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                .until(EC.visibility_of_all_elements_located((By.XPATH, xpath_query)))
            for bookmark in selected_bookmarks:
                next_date = None
                resource_format = bookmark.get_attribute("itemtype")
                if bookmark_type == WAITING_LIST_BOOKMARK:
                    self.driver.execute_script("arguments[0].scrollIntoView();", bookmark)
                    waiting_time = 2
                    logger.debug(f"Just before waiting <{waiting_time}> seconds")
                    time.sleep(waiting_time)  # TODO: Find a more elegant solution to this
                    move_action = ActionChains(self.driver).move_to_element(bookmark)
                    move_action.perform()
                    xpath_date = ".//p[@class='next-availability']/span[@class='date']"
                    next_date = bookmark.find_element(By.XPATH, xpath_date).text.strip()
                    try:
                        resource_format = bookmark.find_element(By.XPATH, ".//span[@class='nature']").text
                        resource_format = resource_format.strip()
                    except NoSuchElementException:
                        logger.info("Error capturing resource format. It might be a pending reserved book")

                title = bookmark.find_element(By.XPATH, ".//h3[@class='display-cover-content__title']").text
                title = title.strip()
                try:
                    xpath_author = ".//p[@class='display-cover-content__author']/a"\
                                   "/span/span[@itemprop='name']"
                    author = bookmark.find_element(By.XPATH, xpath_author).text.strip()
                except NoSuchElementException:
                    author = "UNKNOWN"
                xpath_uri = ".//div[@class='display-cover-content__group']/header/a"
                uri = bookmark.find_element(By.XPATH, xpath_uri).get_attribute("href")
                self.bookmarks[bookmark_type].append(BookmarkInfo(title, author, resource_format, uri,
                                                                  next_date))
            number_of_bookmark = len(selected_bookmarks)
        except TimeoutException:
            logger.debug("No bookmarks of type <%s> here" % bookmark_type)
        except NoSuchElementException as e:
            logger.error("Error <%s> capturing bookmark's info" % e)
            logger.debug(e, exc_info=True)
        logger.info("Bookmark page <%02d> contains <%02d> bookmarks of type <%s>" % (self.counter_pages,
                                                                                     number_of_bookmark,
                                                                                     bookmark_type))

    def capture_history(self, tag):
        xpath_query = "//h3[@class='line-desc-title']/span[@class='line-desc-title__suptitle' and text()='%s']"\
                      "/../../p/time" % tag
        logger.info(f"Capturing history items labeled as <{tag}>")
        for loan in self.driver.find_elements(By.XPATH, xpath_query):
            # dt = parse_date_time_repr(loan.get_attribute("datetime"))
            dt = loan.get_attribute("datetime")
            title = loan.find_element(By.XPATH, "./../../h3").text.strip().split('\n')[1]
            try:
                resource_type = loan.find_element(By.XPATH, "./../../../div/div/div/div/span").text.strip()
            except NoSuchElementException:
                resource_type = "Book"
            self.loans_timeseries[dt] = (title, resource_type, tag)

    def is_history_dates_out_of_scope(self):
        history_dates = [parse_date_time_repr(k) for k, v in self.loans_timeseries.items()]
        return (pd.Timestamp("now", tz="Europe/Madrid") - min(history_dates)).days >= DAYS_IN_PERIOD * 2

    def process_history(self):
        timeseries = {parse_date_time_repr(k): {"title": v[0], "format": v[1], "action": v[2]}
                      for k, v in self.loans_timeseries.items()}
        df = pd.DataFrame.from_dict(timeseries, orient="index")

        # Reservation is not a Loan
        """
        df_grouped = df.groupby(['title', 'format']).count()
        df_excluded = df_grouped.reset_index()
        df_excluded = df_excluded[df_excluded.action > 1][["title", "format"]]

        mask = df.merge(df_excluded[["title", "format"]], indicator=True, how='left')['_merge'].eq('left_only')
        mask.index = df.index

        selection = df.index > pd.Timestamp("now", tz="Europe/Madrid") - pd.Timedelta(days=DAYS_IN_PERIOD)

        loans_after_a_month = df[mask & selection & df['action'].eq(HISTORY_ACTION_LOAN)].index + pd.Timedelta(days=30)
        """

        # Reservation is a Loan
        selection = df.index > pd.Timestamp("now", tz="Europe/Madrid") - pd.Timedelta(days=DAYS_IN_PERIOD)
        loans_after_a_month = df[selection & df['action'].eq(HISTORY_ACTION_LOAN)].index + pd.Timedelta(days=30)

        loans_after_a_month_series = loans_after_a_month.sort_values().to_series()
        # Previously working code: next_releases = loans_after_a_month_series.dt.strftime('%Y-%m-%d %H:%M:%S')
        next_releases = [x.strftime('%Y-%m-%d %H:%M:%S') for x in loans_after_a_month_series]
        output = '\n\t'.join(["%03d. %s" % (idx, x) for idx, x in enumerate(next_releases, start=1)])
        logger.info(f"Loans used in the last month: {len(next_releases)}")
        logger.info(f"Available loans:              {MAX_NUMBER_LOANS_IN_PERIOD-len(next_releases)}")
        logger.info(f"Next loan release dates:\n\t{output}")

    def next_page_link(self):
        try:
            xpath_query = "//nav[@class='pagination']/span[@class='next']/a"
            next_link = WebDriverWait(self.driver, 10, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            # next_link.click()
            self.driver.execute_script("arguments[0].click();", next_link)
            return True
        except TimeoutException:
            logger.debug("No Next pagination link available")
        return False

    def select_book(self, book_index):
        xpath_query = "//section[@id='active-loans']/ul/li"
        books = WebDriverWait(self.driver, 15, poll_frequency=0.5)\
            .until(EC.visibility_of_all_elements_located((By.XPATH, xpath_query)))
        total = len(books)
        if book_index < total:
            book = books[book_index]
            book_title = book.find_element(By.XPATH, ".//header/a/h4").text.strip()
            try:
                # TODO: Permanent? book_xpath_query = ".//div[@class='contributors']/span/a/span/span"
                book_xpath_query = ".//div[@class='contributors']/a/span/span"
                book_author = book.find_element(By.XPATH, book_xpath_query).text.strip()
            except NoSuchElementException:
                logger.error("Book author couldn't be scrapped")
                try:
                    xpath_content_type = ".//ul/li/div/div[contains(@class, 'media__img')]"
                    content_type = book.find_element(By.XPATH, xpath_content_type).text.strip()
                    book_author = None
                    if content_type == "Periódico/Revista:":
                        logger.info("The loan is a newspaper/journal/magazine")
                        self.is_journal = True
                except NoSuchElementException:
                    book_author = "Author Unknown"
            self.book_title = book_title
            self.book_author = book_author
            logger.info("Book <%s> found" % book_title)
            self.set_or_create_folder()
            return book
        else:
            return IndexError("The book index %d not found in your bookshelf that has %d books" % (book_index,
                                                                                                   total))

    def load_book(self, book_index):
        book_element = self.select_book(book_index)
        action = "Escuchar" if self.book_format == AUDIO_BOOK else "Leer"
        load_book = book_element.find_element(By.PARTIAL_LINK_TEXT, '%s en línea' % action)
        time_to_sleep = 2
        logger.debug(f"Just before waiting <{time_to_sleep}> seconds")
        time.sleep(time_to_sleep)
        self.driver.execute_script("arguments[0].click();", load_book)  # TODO: Working in Firefox & Chrome
        # load_book.click()  # Code working just in Firefox webdriver

    def show_settings(self, time_to_sleep=10):
        self.move_to_more_options()
        logger.debug(f"Just before waiting <{time_to_sleep}> seconds")
        time.sleep(time_to_sleep)
        settings = WebDriverWait(self.driver, 20, poll_frequency=0.5) \
            .until(EC.element_to_be_clickable((By.XPATH, "//button[@aria-label='Configuración']")))
        settings.click()

    def hide_settings(self):
        try:
            xpath_query = "//button[@aria-label='Cerrar Sección de configuración']"
            settings = WebDriverWait(self.driver, 20, poll_frequency=0.5) \
                .until(EC.element_to_be_clickable((By.XPATH, xpath_query)))
            settings.click()
        except TimeoutException:
            logger.warning("Impossible to hide settings section. Not shown?")

    def check_error_loading_resource(self):
        try:
            self.driver.find_element(By.XPATH, "//i[@aria-label='error']")
            logger.warning("Error <Failed authorizing> detected. Reloading...")
            self.driver.refresh()
            self.fix_settings(after_reloading=True)
        except NoSuchElementException:
            logger.error("Failure reloading the content")

    def fix_settings(self, after_reloading=False):
        time_wait_in_seconds = 20
        try:
            self.show_settings()
        except ElementClickInterceptedException:
            logger.info("Error showing settings...second try")
            self.show_settings(5)
        except TimeoutException:
            if not after_reloading:
                self.check_error_loading_resource()

        if self.book_format in [PDF_BOOK, FIXED_FORMAT_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            settings_option = "Single"  # Full content -> [Single Page, Single]
            xpath_query = "//label[contains(@title, '%s')]" % settings_option
        else:
            settings_option = "Habilitar/Deshabilitar vista en scroll"  # Now this is duplicated
            for_attr = "--USER__scroll-readium-scroll-on"
            xpath_query = f"//label[@for='{for_attr}' and @title='{settings_option}']"

        if not self.is_settings_fixed:
            setting_element = WebDriverWait(self.driver, time_wait_in_seconds, poll_frequency=0.5) \
                .until(EC.element_to_be_clickable((By.XPATH, xpath_query)))
            setting_element.click()
            logger.info(f"Settings fixed as <{settings_option}>")
            self.is_settings_fixed = True
            self.hide_settings()
        else:
            logger.info(f"Settings already fixed as <{settings_option}>")

    def change_tab(self, index):
        waiting_time = 5
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)
        self.driver.switch_to.window(self.driver.window_handles[index])

    def change_to_secondary_tab(self):
        WebDriverWait(self.driver, timeout=20, poll_frequency=0.5).until(
            lambda x: len(self.driver.window_handles) > 1)
        self.change_tab(1)
        self.driver.maximize_window()

    def change_to_main_tab(self):
        if len(self.driver.window_handles) > 1:
            self.change_tab(0)
        else:
            self.driver.switch_to.window(self.driver.window_handles[0])

    def set_book_url_if_necessary(self, current_url=None):
        """
        Extract the domain part of the current_url (assuming the driver is reading an ebook)
        Example: https://nubereader.odilotk.es/nubereader/component/OEBPS/Text/portadilla.xhtml
        :return: <protocol>://<domain>
        """
        if self.book_url is None:
            if current_url:
                self.book_url = "/".join(current_url.split('/')[:-1])
            else:
                regex = r"(https*://(?:\w+\.*)+)/"
                match = re.match(regex, self.driver.current_url)
                if match:
                    self.book_url = match.group(1)
            logger.info("Book url set <%s>" % self.book_url)
        logger.debug("Book url already set <%s>. Ignored" % self.book_url)

    def move_to_more_options(self, show=False):
        if self.book_format == FIXED_FORMAT_AS_PDF_BOOK:
            self.driver.switch_to.default_content()
        waiting_time_header, waiting_time_options = (30, 10) if self.book_format == STANDARD_BOOK else (10, 2)

        # More options icon showing Menu icon
        header = WebDriverWait(self.driver, waiting_time_header, poll_frequency=1) \
            .until(EC.presence_of_element_located((By.TAG_NAME, "header")))
        action = ActionChains(self.driver)
        more_options_icon = WebDriverWait(self.driver, waiting_time_options, poll_frequency=1) \
            .until(EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Más opciones']")))
        # more_options_icon = self.driver.find_element(By.XPATH, "//button[@aria-label='Más opciones']")
        action.move_to_element(more_options_icon)
        action.move_to_element(header)

        if self.book_format in [PDF_BOOK, FIXED_FORMAT_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            action.click(more_options_icon)
            if not show:
                action.click(more_options_icon)
        action.perform()

    def show_menu(self):
        """
        Display the menu containing the table of contents
        :return:
        """
        self.move_to_more_options()
        time_waiting_toc = 40 if self.book_format == STANDARD_BOOK else 4
        # Menu with TOC
        menu = WebDriverWait(self.driver, time_waiting_toc, poll_frequency=1) \
            .until(EC.element_to_be_clickable((By.XPATH, "//button[@title='Tabla de contenido']")))
        menu.click()
        # TODO: Workaround to fix issue parsing the progress in fixed epub format
        xpath_query = "//nav[contains(@class, 'table-contents__container')]"
        xpath_query = "//aside[@id='componentTableOfContents']/h2"
        nav = self.driver.find_element(By.XPATH, xpath_query)
        click_action = ActionChains(self.driver).move_to_element(nav).click()
        click_action.perform()

    def check_toc_availability(self):
        try:
            self.show_menu()
            waiting_time = 1
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            self.hide_menu()
            # self.ignore_toc = self.is_journal
        except TimeoutException:
            logger.warning("ToC not available for document")
            self.ignore_toc = True

    def hide_menu(self):
        xpath_query = "//button[@aria-label='Cerrar Tabla de contenido']"
        settings = WebDriverWait(self.driver, 30, poll_frequency=0.5) \
            .until(EC.element_to_be_clickable((By.XPATH, xpath_query)))
        settings.click()

    def get_and_set_toc(self):
        """
        Parse menu entry for Table of Contents and creates the list of SectionTree
        """
        xpath_query = "//ul[contains(@class, 'show-nav')]"
        menu = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
            .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
        toc_items = menu.find_elements(By.XPATH, ".//li[contains(@class, 'items-list')]/button")
        for toc_item in toc_items:
            title = toc_item.text.strip()
            if title != '':
                if any([section.exists_section(title) for section in self.table_of_contents]):
                    continue
                self.table_of_contents.append(SectionTree(title))
        logger.info("Table of contents: <%s>" % self.trace_table_of_contents())

    def trace_table_of_contents(self):
        return "\n\t".join([x.__str__() for x in self.table_of_contents])

    def get_and_set_metadata(self):
        """
        Metadata keys: publisher, genre, datePublished, numberOfPages, inLanguage, isbn
          <div>
            <dt>ISBN  <span itemprop="bookFormat">EPUB</span></dt>
            <dd itemprop="isbn">9788412716634</dd>
          </div>
          <div>
            <dt>ISBN  <span itemprop="bookFormat">Papel</span></dt>
            <dd itemprop="isbn">9788412658873</dd>
          </div>
        :return:
        """
        metadata_key_mapping = {'publisher': 'publisher', 'genre': 'subject', 'datePublished': 'date',
                                'numberOfPages': 'pages', 'inLanguage': 'language', 'isbn': 'identifier'}
        items = self.driver.find_elements(By.XPATH, "//dl[contains(@class, 'dl-metadata')]/dd")
        for metadata_item in items:
            try:
                metadata_item_tag = metadata_item.find_element(By.XPATH, ".//a/span|.//span")
            except NoSuchElementException:
                metadata_item_tag = None
            if metadata_item_tag is None:
                metadata_item_tag = metadata_item
            elif metadata_item_tag.get_attribute("itemprop") == 'isbn':
                book_format = metadata_item.find_element(By.XPATH, "../dt/span").text.lower()
                if book_format == "papel":
                    continue

            if metadata_item_tag.get_attribute("itemprop") in metadata_key_mapping:
                metadata_key = metadata_key_mapping[metadata_item_tag.get_attribute("itemprop")]
            else:
                metadata_key = metadata_item_tag.get_attribute("itemprop")
            metadata_value = metadata_item_tag.text

            self.metadata[metadata_key] = metadata_value
        if "creator" not in self.metadata and self.book_author is not None:
            self.metadata["creator"] = self.book_author
        logger.info(f"Metadata <{self.metadata}> from the book page <{self.driver.current_url}>")

    def download_preview(self):
        # Assume book page already loaded
        logger.info("Downloading preview...")
        epub_uri = None
        try:
            xpath_query = "//div[contains(@class, 'overview-cover__action')]"
            preview = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            preview.click()
            epub_link = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
                .until(EC.visibility_of_element_located((By.LINK_TEXT, 'Descargar EPUB')))
            epub_uri = epub_link.get_attribute("href")
        except Exception as e:
            logger.warning("There is no preview available for this book in ebiblio")
            logger.debug(e, exc_info=True)
            if self.alt_preview_url is not None:
                epub_uri = self.alt_preview_url
                logger.info("Downloading the preview from <%s>" % self.alt_preview_url)
        finally:
            if epub_uri is not None:
                session = self.create_or_get_session()
                self.store_resource(epub_uri, PREVIEW_SUBFOLDER, session)
                self.preview_file = r"%s\%s\%s" % (self.book_folder, PREVIEW_SUBFOLDER,
                                                   get_file_name_from_url(epub_uri))
                logger.info("...preview downloaded")

    def unzip_preview(self):
        preview_folder = r"%s\%s" % (self.book_folder, PREVIEW_SUBFOLDER)
        if os.path.exists(self.preview_file):
            unzip_file_in_folder(self.preview_file, preview_folder)
            self.preview_style_files = [os.path.basename(style) for style in
                                        find_matching_files_in_folder_and_subfolders(preview_folder, "*.css")]
            logger.info("Preview unzipped")
        else:
            logger.warning("Preview file doesn't exist in <%s>" % self.preview_file)

    def get_progress(self):
        current_progress = -1
        if self.book_format not in [PDF_BOOK, FIXED_FORMAT_BOOK]:
            self.move_to_more_options()
            xpath_query = "//div[@id='slide-tooltip']"
            slider_ball = self.driver.find_element(By.XPATH, xpath_query)
            style = slider_ball.get_attribute("style")
            matches = re.search(r"calc\((\d+\.?\d*)%", style)
            if matches and len(matches.groups()) == 1:
                current_progress = float(matches.group(1))
                if current_progress == self.last_progress and self.last_progress < 98.0:
                    timeout = 10
                    logger.info("Waiting %d more seconds to check whether next page is loaded or not" % timeout)
                    logger.debug(f"Just before waiting <{timeout}> seconds")
                    time.sleep(timeout)
        else:
            current_progress = self.__parse_progress_bar_content__()
        return current_progress

    def __get_progress_bar_content__(self):
        try:
            xpath_query = "//span[contains(@class, 'position-text%s')]" % ("-pdf"
                                                                           if self.book_format == PDF_BOOK
                                                                           else "")
            progress_bar_content = self.driver.find_element(By.XPATH, xpath_query).text.strip()
        except NoSuchElementException:
            self.move_to_more_options()
            xpath_query = "//div[contains(@class, 'bottombar__slider-container')]/span"
            progress_bar_content = self.driver.find_element(By.XPATH, xpath_query).text.strip()

        matches = re.search(r"(\d+)\s+de\s+(\d+)", progress_bar_content)
        if not (matches and len(matches.groups()) == 2):
            xpath_query = "//div[@id='content']/div[contains(@class, 'position w-full absolute')]" \
                          "/span[@class='position__text']"
            progress_bar_content = self.driver.find_element(By.XPATH, xpath_query).text.strip()
        return progress_bar_content

    def __parse_progress_bar_content__(self):
        progress_bar_content = self.__get_progress_bar_content__()
        matches = re.search(r"(\d+)\s+de\s+(\d+)", progress_bar_content)
        current_progress = 0.0
        if matches and len(matches.groups()) == 2:
            self.current_page = int(matches.group(1))
            self.total_pages = int(matches.group(2))
            logger.info(f"Current page <{self.current_page}> of <{self.total_pages}>")
            if int(self.current_page) > 1:
                current_progress = float(self.current_page) * 100.0 / float(self.total_pages)
        # TODO: Workaround
        elif self.book_format == FIXED_FORMAT_BOOK:
            self.current_page += 1
            current_progress = float(self.current_page) * 100.0 / float(self.total_pages)
            logger.warning(f"Impossible to parse the current page: incrementing by hand, set <{self.current_page}>")

        return current_progress

    def go_to_starting_page(self):
        if self.starting_at is None or self.starting_at == 0:
            logger.info("Moving to the cover page")
            self.go_cover_page()
        else:
            logger.info("Jumping to the starting page <%d>" % self.starting_at)
            self.move_to_more_options(show=True)
            waiting_time = 1
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            go_to_location = WebDriverWait(self.driver, 10, poll_frequency=1) \
                .until(EC.presence_of_element_located((By.ID, "text-for-location_searching")))
            go_to_location.click()
            xpath_query = "//aside[@id='componentGoToPosition']/div/input"
            input_location = WebDriverWait(self.driver, 10, poll_frequency=1) \
                .until(EC.presence_of_element_located((By.XPATH, xpath_query)))
            input_location.send_keys(self.starting_at)
            xpath_query = "//aside[@id='componentGoToPosition']/div/button"
            go_button = WebDriverWait(self.driver, 10, poll_frequency=1) \
                .until(EC.presence_of_element_located((By.XPATH, xpath_query)))
            go_button.click()
            waiting_time = 1
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            self.move_to_more_options(show=True)

    def go_cover_page(self):
        """
        Keep clicking back button until slider is at 0%
        """
        waiting_time = 3
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)
        self.last_progress = self.get_progress()
        if self.last_progress <= 0:
            logger.info('Already in the cover page')
            self.check_if_modal_windows_must_be_closed()
            return True
        try:
            if self.book_format not in [PDF_BOOK, FIXED_FORMAT_BOOK]:
                xpath_query = "//button[contains(@class, 'go-to-previous-section')]"
                back_button = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
                    .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
                back_button.click()
            else:
                xpath_query = "//nav[contains(@class, 'side-arrow--left')]/button"
                back_button = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
                    .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
                back_button.click()
        except ElementClickInterceptedException as ecie:
            logger.debug(ecie)
            self.check_if_modal_windows_must_be_closed()
        except Exception as e:
            logger.warning(e, exc_info=True)

        logger.info('Going back and waiting a few seconds. Progress: <%.2f%%>' % self.last_progress)
        return self.go_cover_page()

    def check_if_modal_windows_must_be_closed(self):
        logger.warning("Function <check_if_modal_windows_must_be_closed> to be updated.")
        try:
            xpath_query = "//div[contains(@class,'colibrio-dialog-actions')]" \
                          "/button[@aria-label='Close dialog']/div"
            modal = WebDriverWait(self.driver, 2, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            modal.click()
            logger.info("Modal window open. Closing it...")
            waiting_time = 1
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            return True
        except TimeoutException:
            logger.debug("Error closing a modal window")
            # logger.debug(e, exc_info=True)
        return False

    def check_if_modal_windows_after_login_must_be_closed(self, wait=True):
        try:
            xpath_query = "//div[contains(@class,'modal__window')]" \
                          "/article/div/div[@class='modal__footer']/div/button[text()='Entendido']"
            modal = WebDriverWait(self.driver, 2, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query))) if wait else \
                self.driver.find_elements(By.XPATH, xpath_query)[-1]
            modal.click()
            logger.info("Modal window open. Closing it...")
            waiting_time = 1
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            return self.check_if_modal_windows_after_login_must_be_closed(wait=False)
        except Exception as e:
            logger.debug(e, exc_info=True)
        return False

    def check_if_error_is_shown(self):
        try:
            xpath_query = "//p[@id='flash-alert']/span[@class='text']"
            error_message = WebDriverWait(self.driver, 2, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            return True, "The following error is shown: %s" % error_message.text.strip()
        except Exception as e:
            logger.debug(e, exc_info=True)
        return False, None

    def try_go_next(self):
        if self.book_format not in [PDF_BOOK, FIXED_FORMAT_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            xpath_query = "//button[contains(@class, 'go-to-next-section')]"
            try:
                self.driver.execute_script(self.scroll_javascript)
                self.driver.switch_to.parent_frame()
                next_button = self.driver.find_element(By.XPATH, xpath_query)
                move_action = ActionChains(self.driver).move_to_element(next_button)
                move_action.perform()
                next_button.click()
            except Exception:
                logger.warning("Unable to click on next section link. Trying right arrow key press...")
                return self.press_right_arrow_key()
        else:
            xpath_query = "//nav[contains(@class, 'side-arrow--right')]/button"
            next_button = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            next_button.click()
        return True
        # finally:
        #     self.check_if_modal_windows_must_be_closed()

    def press_right_arrow_key(self):
        try:
            self.driver.find_element(By.TAG_NAME, "html").send_keys(Keys.ARROW_RIGHT)
            return True
        except Exception as e:
            logger.warning(e)
            return False

    def go_next_page(self):
        """
        Trying to move to the next page
        :return: True if the next button click has been succeeded or
                 False if that action has no effect
        """
        waiting_time = random.choice([2, 3])
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)
        success = self.try_go_next()
        progress = self.get_progress()
        attempt = 1
        while progress == self.last_progress and progress < 100.0:
            logger.info("Clicking on the next button has no effect.")
            if attempt > NUMBER_OF_ATTEMPTS_BEFORE_ESCAPE:
                progress = 100.0
                break
            attempt += 1
            success = self.try_go_next()
            waiting_time = 5
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            progress = self.get_progress()

        logger.info('Going to the next page and waiting %ds. Progress: <%.2f%%>' % (self.waiting_time_between_pages,
                                                                                    progress))
        logger.debug(f"Just before waiting <{self.waiting_time_between_pages}> seconds")
        time.sleep(self.waiting_time_between_pages)  # For pages taking a lot to load: Use 10 for these cases
        self.last_progress = progress
        # if progress > 6.0:
        #     progress = 100.0
        return progress < 100.0

    def read_book(self):
        """
        Read a book fully. This is a multiple steps process:
        1. Process the page:
            3.1. Read the HTML code
            3.2. Store the resources linked into the HTML code: css, images
            3.3. Clean the code and store it
        2. Keep pushing forward button until a new page is loaded
        3. Redo steps 2 and 3 until forward button is disabled
        """
        self.create_or_get_session(force_creation=True)

        while True:
            self.process_current_chapter()
            if not self.go_next_page():
                break
        self.process_current_chapter()

    def wait_until_loading_message_disappears(self):
        """
        <span data-v-0595b5e8="" class="error-message w-full text-center mt-5 px-5">
        Intentando cargar recurso, por favor espere un momento. Si el problema persiste, contacte a soporte.
        </span>
        :return:
        """
        waiting_time = 3
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)
        try:
            xpath_query = "//span[contains(@class, 'error-message') and "\
                          "contains(text(), 'Intentando cargar recurso, por favor espere un momento')]"
            WebDriverWait(self.driver, 20, poll_frequency=0.5) \
                .until(EC.invisibility_of_element_located((By.XPATH, xpath_query)))
            logger.info("Message <Intentando cargar recurso, por favor espere un momento...> disappeared")
        except TimeoutException:
            logger.warning("Message <Intentando cargar recurso, por favor espere...> keeps after 20 sec")

    def get_visible_iframes(self):
        iframes = []
        max_waiting_time_in_sec = 120
        try:
            iframes = WebDriverWait(self.driver, max_waiting_time_in_sec, poll_frequency=0.5) \
                .until(EC.visibility_of_any_elements_located((By.XPATH, self.iframe_xpath_query)))
        except TimeoutException:
            logger.warning("Unable to find <iframes> after <%d> seconds" % max_waiting_time_in_sec)
        return iframes

    def get_screenshot_container(self):
        try:
            if self.book_format == FIXED_FORMAT_AS_PDF_BOOK:
                iframes = self.get_visible_iframes()
                logger.debug(f"Number of iframes visible: {len(iframes)}")
                self.driver.switch_to.frame(iframes[0])
                # page_container = self.driver.find_element(By.XPATH, "//html[@style]")
                return None
            else:
                page_container = WebDriverWait(self.driver, 10, poll_frequency=0.5) \
                    .until(EC.visibility_of_element_located((By.ID, self.pdf_container_id)))
            return page_container
        except TimeoutException:
            logger.warning("An error has occurred searching for a canvas element. Trying an alternative")
            self.pdf_container_id = "Page"
            self.iframe_xpath_query = "//iframe[contains(@class, 'readium-navigator-iframe')" \
                                      " and contains(@class, 'loaded')]"
            try:
                iframes = self.get_visible_iframes()
                self.driver.switch_to.frame(iframes[0])
                page_container = self.driver.find_element(By.XPATH, "//html[@style]")
                return page_container
            except NoSuchElementException:
                logger.warning("The alternative failed too")

    def get_visible_canvas(self):
        try:
            screenshot_container = self.get_screenshot_container()
            return screenshot_container
        except TimeoutException:
            logger.warning("Alternative failed too")

    def get_html_from_iframe(self, iframe):
        self.driver.switch_to.frame(iframe)
        WebDriverWait(self.driver, 40, poll_frequency=0.5) \
            .until(lambda x: self.driver.page_source != '')
        return self.driver.page_source

    def process_current_chapter(self):
        iframes = self.get_visible_iframes()
        for iframe in iframes:
            try:
                html = self.get_html_from_iframe(iframe)
                logger.debug("HTML iframe content: <%s>" % html)
                book_section_filename, section_url = get_file_name_and_uri_from_content(html)
                self.set_book_url_if_necessary(current_url=section_url)

                # Multi book fix
                folder = section_url.split('/')[-2] if self.multi_book else HTML_SUBFOLDER
                folder = HTML_SUBFOLDER if folder == ROOT_SUBFOLDER else folder
                new_folder = r"%s\%s" % (self.book_folder, folder)
                if not os.path.exists(new_folder):
                    logger.info("Creating a new HTML container folder <%s>" % new_folder)
                    os.makedirs(new_folder)

                file_path = r"%s\%s\%s" % (self.book_folder, folder, book_section_filename)
                if not os.path.exists(file_path):
                    logger.info("File: %s" % book_section_filename)
                    self.store_resources(html)
                    self.driver.switch_to.default_content()
                    toc_entry = self.get_and_set_section_entry_in_toc(book_section_filename, folder=folder)
                    new_title = toc_entry.name if toc_entry is not None else book_section_filename
                    self.refactor_and_save_code(html, book_section_filename, new_title, folder)
            except Exception as e:
                logger.warning("Error processing current chapter.")
                logger.error(e, exc_info=True)

    def convert_blob_to_base64(self, uri):
        # TODO: Why does it work? - Presleep, postsleep or FirefoxProfile
        waiting_time = 1
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)
        result = self.driver.execute_async_script("""
        var uri = arguments[0];
        var callback = arguments[1];
        var toBase64 = function(buffer){for(var r,n=new Uint8Array(buffer),t=n.length,a=new Uint8Array(4*Math.ceil(t/3)),i=new Uint8Array(64),o=0,c=0;64>c;++c)i[c]="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".charCodeAt(c);for(c=0;t-t%3>c;c+=3,o+=4)r=n[c]<<16|n[c+1]<<8|n[c+2],a[o]=i[r>>18],a[o+1]=i[r>>12&63],a[o+2]=i[r>>6&63],a[o+3]=i[63&r];return t%3===1?(r=n[t-1],a[o]=i[r>>2],a[o+1]=i[r<<4&63],a[o+2]=61,a[o+3]=61):t%3===2&&(r=(n[t-2]<<8)+n[t-1],a[o]=i[r>>10],a[o+1]=i[r>>4&63],a[o+2]=i[r<<2&63],a[o+3]=61),new TextDecoder("ascii").decode(a)};
        var xhr = new XMLHttpRequest();
        xhr.responseType = 'arraybuffer';
        xhr.onload = function(){ callback(toBase64(xhr.response)) };
        xhr.onerror = function(){ callback(xhr.status) };
        xhr.open('GET', uri);
        xhr.send();
        """, uri)
        waiting_time = 1
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)
        if type(result) == int:
            raise Exception("Request failed with status %s" % result)
        return base64.b64decode(result)

    def store_resource(self, uri, folder, session):
        resource_url = uri if uri.startswith('http') else "%s/%s" % (self.book_url, uri)
        resource_url = clean_url(resource_url)
        file_name = get_file_name_from_url(resource_url)
        folder_path = "%s\\%s" % (self.book_folder, folder)
        destination_path = "%s\\%s" % (folder_path, file_name)
        if not os.path.exists(destination_path):
            logger.info("File to store: <%s>" % resource_url)
            protocol = get_protocol_from_uri(resource_url)
            resource_bytes = None
            if protocol == BLOB_PROTOCOL:
                try:
                    resource_bytes = self.convert_blob_to_base64(uri)
                    if len(resource_bytes) == 0:
                        logger.info("Empty file. Ignored!")
                        return True, None
                except Exception as e:
                    logger.error("Error storing blob resource: <%s>" % str(e))
                    return True, None
            elif protocol in HTTP_PROTOCOLS:
                resource_bytes = download_resource(resource_url, session)
            else:
                logger.info("Resource protocol unknown: <%s>. File ignored" % protocol)
                return True, None
            if resource_bytes:
                with open(destination_path, 'wb') as f:
                    f.write(resource_bytes)
            else:
                logger.warning("Error storing resource: <%s>" % file_name)
                return True, None

            if protocol == BLOB_PROTOCOL:
                # TODO: to be removed
                return check_if_stored_resource_exists(destination_path)
            else:
                return False, file_name
        else:
            logger.info('File <%s> already exists' % file_name)
            return True, file_name

    def build_headers_dict(self):
        """
        Host: nubereader.odilotk.es
        User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:66.0) Gecko/20100101 Firefox/66.0
        Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8
        Accept-Language: es-ES,es;q=0.8,en-US;q=0.5,en;q=0.3
        Accept-Encoding: gzip, deflate, br
        DNT: 1
        Connection: keep-alive
        Upgrade-Insecure-Requests: 1
        #Cookie:
        token=db8132b7-1da8-4b93-b97a-0b1deadc24f6;
        AWSELB=B331DBBF1CB0A026D8873BCBC89CC5B288B505232FC632CA8688494B15C1B22736243DDCA48FF2D4A6130D9036CC1725FA91282FA1BC0E79460D946C06E6503D3FAED5E7FE
        """
        headers = {"User-Agent": self.user_agent,
                   "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                   "Accept-Language": "es-ES,es;q=0.8,en-US;q=0.5,en;q=0.3",
                   "Accept-Encoding": "gzip, deflate, br",
                   "DNT": "1",
                   "Connection": "keep-alive",
                   "Upgrade-Insecure-Requests": "1"}
        return headers

    def create_or_get_session(self, force_creation=False):
        if force_creation:
            session = requests.sessions.Session()
            for store_request in self.driver.iter_requests():
                cookies = store_request.headers['Cookie']
                is_valid = cookies is not None and "refresh_token" in cookies and "access_token" in cookies
                if is_valid:
                    new_headers = store_request.headers
                    if "Request URL" in new_headers:
                        del new_headers['Request URL']
                    if ":path" in new_headers:
                        del new_headers[':path']
                    session.headers.update(new_headers)
                    logger.info("Created session with headers <%s>" % new_headers)
                    break
            self.session = session
        elif self.session is None:
            headers = self.build_headers_dict()
            session = requests.sessions.Session()
            session.headers.update(headers)
            session.cookies.update({c['name']: c['value'] for c in self.driver.get_cookies()})
            self.session = session
        return self.session

    def store_resources(self, html):
        """
        Search any css linked in the HTML code and stored in the Styles folder
        Search any images linked in the HTML code and store in the Images folder
        :param html: the raw HTML code as is displayed in the online book reader
        """
        css_regex = r"<link.*?href=[\"|'](.*?)[\"|'].*?/?>"
        image_regex = r"<(?:svg:)?image.*?href=[\"|'](.*?)[\"|']"
        img_regex = r"<img.*?\ssrc=[\"|'](.*?)[\"|'].*?/?>"
        base64_regex = r"data:(.*?);base64,(.*)"
        session = self.create_or_get_session()
        base_href = get_href_from_html_base_header(html)
        for match in re.finditer(css_regex, html, re.MULTILINE):
            resource_uri = match.group(1)
            if "blob:" in resource_uri:
                logger.debug("CSS found ignored: <%s>" % resource_uri)
            else:
                logger.info("CSS found: <%s>" % resource_uri)
                extension = resource_uri.split('.')[-1]
                css_folder_relative_path = "/".join(resource_uri.split('/')[:-1])
                if extension.lower() == "xpgt":  # adobe-page-template
                    self.store_resource(resource_uri, MISC_SUBFOLDER, session)
                else:
                    resource_full_uri = urljoin(base_href, resource_uri)
                    existed, css_file_name = self.store_resource(resource_full_uri, CSS_SUBFOLDER, session)
                    if not existed:
                        self.download_resources_in_css(css_file_name, css_folder_relative_path, session)
        for match in re.finditer(image_regex, html, re.MULTILINE):
            resource_uri = match.group(1)
            resource_full_uri = urljoin(base_href, resource_uri)
            self.store_resource(resource_full_uri, IMAGES_SUBFOLDER, session)
        for match in re.finditer(img_regex, html, re.MULTILINE):
            resource_uri = match.group(1)
            logger.info("Image found: <%s>" % resource_uri)
            match_base64 = re.match(base64_regex, resource_uri)
            if match_base64:
                logger.info("Resource in base64 found. Type: <%s>" % match_base64.group(1))
            else:
                resource_full_uri = urljoin(base_href, resource_uri)
                self.store_resource(resource_full_uri, IMAGES_SUBFOLDER, session)

    def save_code(self, html, folder, file_name):
        destination_path = "%s\\%s\\%s" % (self.book_folder, folder, file_name)
        if not os.path.exists(destination_path):
            logger.info("Storing HTML code into: <%s>" % file_name)
            with open(destination_path, "w", encoding="utf-8") as f:
                f.write(html)

    def refactor_and_save_code(self, html, file_name, new_title, folder):
        self.counter_pages += 1
        self.save_code(html, folder, "%s.%s" % (file_name, ORIGINAL_FILE_EXTENSION))
        prettify_code = Cleaner(resource_folder=self.book_folder,
                                fix_title=new_title,
                                fixed_format=self.book_format == FIXED_FORMAT_BOOK).clean(html)
        self.save_code(prettify_code, folder, file_name)

    def insert_or_create_section_in_toc(self, new_section, toc_element):
        matches_tree = [new_section]

        def recursive_search(parent_element):
            try:
                xpath_query = ".//parent::li/parent::ul/parent::ul/parent::li/button"
                matched = parent_element.find_element(By.XPATH, xpath_query)
                matches_tree.append(matched.text.strip())
                if matched:
                    recursive_search(matched)
            except Exception as e:
                logger.debug("Table of contents entry with no children <%s>" % e)

        recursive_search(toc_element)
        matches_tree.reverse()  # Reordering from top level to lowest: Part > Chapter > Section...

        section_created = SectionTree(name=new_section)
        if len(matches_tree) == 1:  # New first-level entry is created
            self.table_of_contents.append(section_created)
        elif len(matches_tree) > 2 and self.book_format in [PDF_BOOK, FIXED_FORMAT_BOOK]:
            logger.debug("Too deep section in ToC. Ignoring...")
            return None
        else:
            for section_tree in self.table_of_contents:
                if section_tree.id == matches_tree[0]:
                    subsection_matched = section_tree.find_branch(matches_tree[1:])
                    subsection_matched.add_child(section_created)
                    section_created.parent = subsection_matched
        return section_created

    def get_and_set_section_entry_in_toc(self, file_name_from_html=None, page_index=-1,
                                         folder=HTML_SUBFOLDER):
        toc_entry = None
        if not self.ignore_toc:
            try:
                self.show_menu()
                # Search the item selected in the Table of Contents
                xpath_query = "//ul[contains(@class, 'show-nav')]/li[contains(@class, 'items-list')" \
                              " and contains(@class, 'active')]/button"
                item_selected = None
                waiting_time_toc_entry = 10 if self.book_format == STANDARD_BOOK else 3
                try:
                    item_selected = WebDriverWait(self.driver, waiting_time_toc_entry, poll_frequency=0.5)\
                        .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
                except Exception as e:
                    logger.info("None item selected in toc. The current section may not have index entry")
                    logger.debug(e, exc_info=True)

                if item_selected is not None:
                    toc_entry_title = item_selected.text.strip()
                    if self.book_format == PDF_BOOK and toc_entry_title == self.last_section_created:
                        logger.info("The section <%s> won't be added to the ToC. Already done" % toc_entry_title)
                    else:
                        toc_entry = self.insert_or_create_section_in_toc(toc_entry_title, item_selected)
                        self.last_section_created = toc_entry_title
                        if toc_entry:
                            if page_index > -1:
                                toc_entry.link = page_index
                            else:
                                toc_entry.link = "%s/%s" % (folder, file_name_from_html)
                            logger.info("Inserting in ToC a new section <%s: %s>" % (toc_entry.show_tree(),
                                                                                     toc_entry.link))

                self.hide_menu()
            except TimeoutException:
                logger.warning("Error reading the table of content section in book reader page")
        return toc_entry

    def close_book(self):
        logger.info("Closing the open book")
        if len(self.driver.window_handles) > 1:
            logger.info("The book can be closed")
            if self.driver.window_handles[1] == self.driver.current_window_handle:
                self.driver.close()
                logger.info("Book <%s> closed" % self.book_title)
                self.change_to_main_tab()
                logger.info("Returning to the main tab")

    def get_book_info(self):
        self.book_info = BookInfo(self.metadata, self.book_folder, self.table_of_contents,
                                  multi_book=self.multi_book,
                                  fixed_format=self.book_format == FIXED_FORMAT_BOOK)
        logger.debug(self.book_info.convert_to_dict())

    def generate_epub(self):
        output_folder = "%s\\%s" % (STORE_FOLDER, self.book_info.uuid.split(':')[-1])
        generator = EpubGenerator("%s\\%s" % (STORE_FOLDER, TEMPLATES_SUBFOLDER), output_folder,
                                  self.book_folder, self.book_info)
        generator.write_book()
        generator.clean()

    def show_book_page(self, book_index):
        logger.info("Getting book info...")
        self.load_profile()
        self.load_bookshelf()
        book_element = self.select_book(book_index)
        title_link = book_element.find_element(By.XPATH, ".//header/a/h4")
        waiting_time = 2
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)

        # title_link = WebDriverWait(self.driver, 2, poll_frequency=0.5) \
        #     .until(EC.element_to_be_clickable((By.XPATH, ".//header/a/h4")))
        # title_link.click() # TODO: Working just in Firefox
        self.driver.execute_script("arguments[0].click();", title_link)  # TODO: Working in Firefox & Chrome

    def download_resources_in_css(self, css_file_name, css_folder_relative_path, session):
        css_path = r"%s\%s\%s" % (self.book_folder, CSS_SUBFOLDER, css_file_name)
        with open(css_path, 'r', encoding="utf8") as reader:
            css_content = reader.read()
        # Remove comments in CSS
        css_content = re.sub(r"/\*[^*]*\*+([^/*][^*]*\*+)*/", "", css_content, 0, re.MULTILINE)

        # Fonts
        regex = r"@import\s+url\(['|\"]?([^\)]*?)['|\"]?\);"
        for template_match in re.finditer(regex, css_content, re.MULTILINE):
            template_uri = template_match.group(1)
            if template_uri.strip() == "":
                logger.info("Empty url. Ignoring...")
                continue
            logger.info("Template found in CSS: <%s>" % template_uri)
            template_uri = "%s/%s" % (css_folder_relative_path, template_uri) \
                if css_folder_relative_path != '' else template_uri
            self.store_resource(template_uri, MISC_SUBFOLDER, session)

        # Template
        regex = r"@font-face\s*{(?:[^}]*)src\s*:\s*url\s*\(\"?([^\)]*?)\"?\)"
        for font_match in re.finditer(regex, css_content, re.MULTILINE):
            font_uri = font_match.group(1)
            if font_uri.strip() == "":
                logger.info("Empty url. Ignoring...")
                continue
            logger.info("Font found in CSS: <%s>" % font_uri)
            font_uri = "%s/%s" % (css_folder_relative_path, font_uri) if css_folder_relative_path != '' \
                else font_uri
            self.store_resource(font_uri, FONTS_SUBFOLDER, session)

    def store_audio_book_element(self, uri, session, name):
        resource_bytes = download_resource(uri, session)
        safe_name = name.replace('/', '-')
        file_path = r"%s\%s" % (self.book_folder, safe_name)
        if os.path.exists(file_path):
            file_name, extension = os.path.splitext(safe_name)
            matches = count_matching_files_in_folder(self.book_folder, "%s_*%s" % (file_name, extension))
            safe_name = "%s_%d%s" % (file_name, matches+2, extension)
            file_path = r"%s\%s" % (self.book_folder, safe_name)
        with open(file_path, 'wb') as f:
            f.write(resource_bytes)
        return safe_name

    def download_cover_audio_book(self, session):
        # Download cover image
        cover_bytes = None
        try:
            cover_image_container = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, "//div[@class='cover__img']")))
            style = cover_image_container.get_attribute("style")
            matches = re.findall(r"\"(.*?)\"", style)
            if len(matches) > 0:
                cover_image_url = matches[0]
                extension = cover_image_url.split('.')[-1]
                logger.info("Downloading cover image from: <%s>" % cover_image_url)
                cover_name = "cover.%s" % extension
                self.store_audio_book_element(cover_image_url, session, cover_name)
                cover_path = r"%s\%s" % (self.book_folder, cover_name)
                resize_image(cover_path, 0.2)
                with open(cover_path, 'rb') as albumart:
                    cover_bytes = albumart.read()
        except Exception as e:
            logger.warning("Cover not found")
            logger.debug(e, exc_info=True)
        return cover_bytes

    def download_audio_book(self):
        session = self.create_or_get_session()

        cover = self.download_cover_audio_book(session)

        old_track_name = None

        # Make sure the track loaded is the first one
        # <button title="Seleccionar el capítulo" class="s-vam">
        track_select = self.driver.find_element(By.XPATH, "//button[@title='Seleccionar el capítulo']")
        track_select.click()
        # <ul class="modal-menu"><li>
        tracks_menu = self.driver.find_elements(By.XPATH, "//ul[@class='modal-menu']/li")
        number_of_tracks = len(tracks_menu)
        if number_of_tracks > 0:
            tracks_menu[0].click()

        track_name = self.driver.find_element(By.XPATH, "//button[@class='s-vam']/span").text
        track_name = track_name.replace(':', ',')
        # while Press next track do something
        counter = 0
        while old_track_name != track_name:
            tracks = self.driver.find_elements(By.XPATH, "//div[@class='controls']/audio/source")
            for track in tracks:
                track_url = track.get_attribute("src")
                extension = track_url.split('.')[-1]
                if extension.lower() == "mp4":
                    counter += 1
                    # To play tracks in smartphone
                    file_name = '{id:0{pad}d}.{name}.m4a'.format(pad=len(str(number_of_tracks)),
                                                                 id=counter,
                                                                 name=track_name)
                    # To play tracks in iPod
                    # file_name = "%s.%s" % (track_name, extension.lower())
                    file_name = file_name.replace('?', '').replace(':', '.')
                    logger.info("Downloading track <%s> from: <%s>" % (track_name, track_url))
                    file_name = self.store_audio_book_element(track_url, session, file_name)
                    try:
                        save_audio_tags(self.book_folder, file_name, counter,
                                        self.book_title, self.book_author, cover)
                    except Exception as e:
                        logger.warning("Error saving audio tags")
                        logger.error(e, exc_info=True)

            self.last_progress = 100.0*counter/number_of_tracks
            logger.info('Progress: <%.2f%%>' % self.last_progress)

            next_track = WebDriverWait(self.driver, 2, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.ID, "next-track")))
            next_track.click()

            old_track_name = track_name
            new_track = WebDriverWait(self.driver, 2, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, "//button[@class='s-vam']/span")))
            track_name = new_track.text

            waiting_time = random.choice([1, 2])
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)

    def zoom_in(self):
        try:
            zoom = WebDriverWait(self.driver, 2, poll_frequency=1) \
                .until(EC.invisibility_of_element_located((By.XPATH, "//button/div/i[text()='zoom_in']")))
            zoom.click()
            action = ActionChains(self.driver)
            action.move_to_element_with_offset(zoom, 0, -100)
            action.click()
            action.perform()
            logger.info("Zoom-in activated")
        except Exception as e:
            logger.warning("Error zooming-in")
            logger.warning(e, exc_info=True)

    def zoom_out(self):
        try:
            zoom = WebDriverWait(self.driver, 2, poll_frequency=1) \
                .until(EC.invisibility_of_element_located((By.XPATH, "//button[@aria-label='zoom_out']")))
            zoom.click()
            logger.info("Zoom-out activated")
        except Exception as e:
            logger.warning("Error zooming-out")
            logger.warning(e, exc_info=True)

    def check_activation_error(self):
        try:
            xpath_query = "//div[@class='dl-content__body']/ul/" \
                          "li[contains(text(), 'La activación del préstamo ha fallado')]"
            WebDriverWait(self.driver, 10, poll_frequency=1) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            logger.error("The loan activation has failed")
            return True
        except TimeoutException:
            return False

    def show_full_screen(self):
        full_screen = WebDriverWait(self.driver, 10, poll_frequency=0.5) \
            .until(EC.element_to_be_clickable((By.XPATH, "//button[@aria-label='Pantalla completa']")))
        full_screen.click()

    @staticmethod
    def get_element_rectangle(webelement):
        location = webelement.location
        size = webelement.size
        x = location['x']
        y = location['y']
        width = location['x'] + size['width']
        height = location['y'] + size['height']
        return int(x), int(y), int(width), int(height)

    @staticmethod
    def crop_screenshot(screenshot_path, x, y, w, h):
        capture = Image.open(screenshot_path)
        # to crop the captured image to size of that element
        capture = capture.crop((x, y, w, h))
        capture.save(screenshot_path)
        logger.info("Cropping screenshot <%s> to (x=%d, y=%d, w=%d, h=%d)" % (screenshot_path, x, y, w, h))

    def capture_screenshots(self, image_format=PNG_FORMAT):
        if self.starting_at == 0:
            logger.info("Moving to the cover page")
            self.go_cover_page()
            page = 1
        else:
            # page = count_matching_files_in_folder(self.book_folder, "page_*.png")+1
            page = self.starting_at

        waiting_time = 10
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)  # Waiting for a heavy first page
        close_after_capture = False
        # shooter = Screenshot.Screenshot()
        while True:
            # iframes = self.get_visible_iframes()
            capture_name = r"page_{:03d}.png".format(page)
            screenshot_path = r"{}\{}".format(self.book_folder, capture_name)
            if not os.path.exists(screenshot_path):
                logger.info("Saving screenshot...  <%s>" % screenshot_path)
                if self.book_format == FIXED_FORMAT_AS_PDF_BOOK:
                    self.hide_header_and_footer()
                    self.driver.save_screenshot(screenshot_path)
                else:
                    canvas = self.get_visible_canvas()
                    self.click_on_the_middle_of_the_element(canvas)
                    # x, y, w, h = self.get_element_rectangle(canvas)
                    # save_bytes(canvas.screenshot_as_png, screenshot_path)
                    canvas = self.get_visible_canvas() if canvas is None else canvas
                    canvas.screenshot(screenshot_path)
                if self.crop_pdf:
                    x, y, w, h = self.crop_rectangle
                    if self.book_format == FIXED_FORMAT_AS_PDF_BOOK:
                        horizontal_delta = int((page - self.first_shift_at_page) / 64 + 1)
                        x -= horizontal_delta
                        w -= horizontal_delta
                    self.crop_screenshot(screenshot_path, x, y, w, h)
                    # self.crop_screenshot(screenshot_path, *self.crop_rectangle)

                if image_format == JPEG_FORMAT:
                    screenshot_path = resize_image(screenshot_path, resize_factor=1.0, remove_backup=True)
                    logger.info("Screenshot size: <%d>" % os.path.getsize(screenshot_path))
                self.get_and_set_section_entry_in_toc(capture_name, page - 1)
                page += 1
            if close_after_capture:
                break
            elif not self.go_next_page():
                close_after_capture = True
            # waiting_time = 5
            # logger.debug(f"Just before waiting <{waiting_time}> seconds")
            # time.sleep(waiting_time)  # Just for very special cases
        self.create_pdf_from_images(image_format)

    def hide_header_and_footer(self):
        if self.check_if_header_and_footer_are_visible():
            # TODO: Workaround to capture ToC for FIXED_FORMAT_AS_PDF_BOOK
            self.show_full_screen()
            self.move_to_more_options()
            self.show_full_screen()
            waiting_time = 5
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            # try:
            #     element_name = "article"
            #     element_to_click = WebDriverWait(self.driver, 20).until(
            #         EC.element_to_be_clickable((By.TAG_NAME, element_name)))
            #     if element_to_click:
            #         x, y, w, h = self.crop_rectangle
            #         delta_x = 40-int(w/2)  # 60
            #         delta_y = 85-int(h/2)  # 150
            #         actions = ActionChains(self.driver)
            #         actions.move_to_element_with_offset(element_to_click, delta_x, 0).double_click().perform()
            #         actions.move_to_element(element_to_click).double_click().perform()
            #         logger.info(f"Click on the middle of the <{element_name}> element done")
            # except TimeoutException:
            #     logger.warning("Timeout on hiding header and footer")

    def check_if_header_and_footer_are_visible(self):
        try:
            self.driver.switch_to.default_content()
            # self.driver.switch_to.parent_frame()
            xpath_query = "//header[@aria-label='Navegación y opciones principales del lector']"
            WebDriverWait(self.driver, 5).until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            # xpath_query = "//aside[@aria-label='Controles para moverse a diferentes posiciones']"
            # WebDriverWait(self.driver, 5).until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            logger.info("Header and footer are visible")
            return True
        except TimeoutException:
            logger.info("Header and footer are invisible")
            return False

    def click_on_the_middle_of_the_element(self, element=None):
        element_to_click, actions = None, None
        try:
            if element is None:
                element_to_click = WebDriverWait(self.driver, 20).until(
                    EC.element_to_be_clickable((By.TAG_NAME, "body")))
            else:
                element_to_click = element
            actions = ActionChains(self.driver)
            actions.move_to_element(element_to_click).click().perform()

            if self.book_format == PDF_BOOK:
                xpath_query = "//div[@id='content']/div/span[@class='position__text'"\
                              " and contains(text(), '%s de %s')]" % (self.current_page, self.total_pages)
                pagination = self.driver.find_element(By.XPATH, xpath_query)
                logger.info("Pagination element found containing: <%s>" % pagination.text.strip())
                pagination_parent = pagination.find_element(By.XPATH, "./..")
                old_class_value = pagination_parent.get_attribute("class")
                new_class_value = old_class_value.replace(" text-center ", "")
                javascript = "arguments[0].setAttribute('class', '%s')" % new_class_value
                self.driver.execute_script(javascript, pagination_parent)
        except (NoSuchElementException, MoveTargetOutOfBoundsException):
            logger.warning("Error clicking at the middle of an element. Trying an alternative...")
            try:
                body_element = self.driver.find_element(By.TAG_NAME, "body")
                self.driver.execute_script("arguments[0].click();", body_element)
                logger.warning("The alternative seems to work")
            except ElementClickInterceptedException:
                logger.warning("Alternative failed too")
        finally:
            waiting_time = 3
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)

    def create_blank_image(self, model_image_path, image_name, image_format):
        size = Image.open(model_image_path).size
        blank_image = Image.new("RGB", size, (255, 255, 255))
        blank_image.save(r"%s\%s.%s" % (self.book_folder, image_name, image_format.lower()), image_format)

    def create_pdf_from_images(self, image_format):
        logger.info("Generating PDF from images in book folder")
        reformat_title = reformat_special_characters_text(self.book_title)
        reformat_title = shorten_string(reformat_title)
        pdf_filepath = (r"%s\%s.pdf" % (self.book_folder, reformat_title)).replace('/', '-')
        create_pdf_from_folder(self.book_folder, reformat_title, image_format)
        logger.info("Adding table of contents to the pdf")
        logger.info("Table of contents:")
        logger.info("\t%s" % self.trace_table_of_contents())
        insert_toc_and_metadata_to_pdf(pdf_filepath, self.table_of_contents, self.metadata)

    def load_state(self):
        if self.book_format in [PDF_BOOK, FIXED_FORMAT_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            new_state = (("toc", []), ("last_progress", 0.0), ("current_page", 0), ("total_pages", 0))
            self.state = load_state(self.book_folder, new_state=new_state)
            self.table_of_contents = build_section_tree_from_toc_list(self.state["toc"])
            self.last_progress = self.state["last_progress"]
            self.current_page = self.state["current_page"]
            self.total_pages = self.state["total_pages"]
            if self.book_format == PDF_BOOK:
                screenshot_path = r"{}\{}".format(self.book_folder,
                                                  r"page_{:03d}.png".format(self.current_page))
                if os.path.exists(screenshot_path):
                    self.current_page += 1
                    logger.info("Updated current page from %d to %d" % (self.state["current_page"],
                                                                        self.current_page))
            # else:
            #     self.current_page += 1
            self.starting_at = self.current_page

    def save_state(self):
        if self.book_format in [PDF_BOOK, FIXED_FORMAT_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            tree_desc_as_list = [str(section) for section in self.table_of_contents]
            if PDF_BOOK:
                screenshot_path = r"{}\{}".format(self.book_folder,
                                                  r"page_{:03d}.png".format(self.current_page))
                if os.path.exists(screenshot_path):
                    self.current_page += 1
            else:
                self.current_page += 1
            last_state = """{'toc': [%s], 
                             'last_progress': %f, 
                             'current_page': %d, 
                             'total_pages': %d}""" % (", ".join(tree_desc_as_list),
                                                      self.last_progress,
                                                      self.current_page,
                                                      self.total_pages)
            save_state(self.book_folder, last_state)

    def logoff(self):
        self.change_to_main_tab()
        logoff_button = self.driver.find_element(By.XPATH, "//a[text()='Salir']")
        # logoff_button.click()
        self.driver.execute_script("arguments[0].click();", logoff_button)
        logger.info("Logoff done")

    def quit(self):
        self.driver.quit()
        logger.info("Browser closed")


@timeit
def bookmarks_explorer(user=USERS[0]):
    web_browser = BookAgent(url=LIBRARY_URL, start_index=None, book_format=None, preview_url=None,
                            crop_rectangle=None, waiting_time=0, user=user)
    web_browser.login()
    web_browser.check_if_modal_windows_after_login_must_be_closed()
    try:
        web_browser.load_profile()
        web_browser.load_bookmarks()
        while True:
            web_browser.capture_page()
            web_browser.capture_bookmark(bookmark_type=AVAILABLE_BOOKMARK)
            web_browser.capture_bookmark(bookmark_type=WAITING_LIST_BOOKMARK)
            web_browser.capture_bookmark(bookmark_type=UNAVAILABLE_BOOKMARK)
            if not web_browser.next_page_link():
                break
        for bookmark_type in web_browser.bookmarks.keys():
            if bookmark_type == WAITING_LIST_BOOKMARK:
                web_browser.bookmarks[bookmark_type].sort(key=lambda x: x.date, reverse=False)
            else:
                web_browser.bookmarks[bookmark_type].sort(key=lambda x: (x.author, x.title), reverse=False)
            logger.info("%s\n\t%s" % (bookmark_type,
                                      '\n\t'.join(["%04d. %s" % (idx, x) for idx, x in
                                                   enumerate(web_browser.bookmarks[bookmark_type], start=1)])))
    except Exception as e:
        logger.error(e, exc_info=True)
    finally:
        web_browser.load_profile()
        web_browser.logoff()
        web_browser.quit()


@timeit
def history_explorer(user=USERS[0]):
    web_browser = BookAgent(url=LIBRARY_URL, start_index=None, book_format=None, preview_url=None,
                            crop_rectangle=None, waiting_time=0, user=user)
    web_browser.login()
    web_browser.check_if_modal_windows_after_login_must_be_closed()
    try:
        web_browser.load_profile()
        web_browser.load_history()
        record_per_page = HISTORY_RECORDS_PER_PAGE
        while True:
            requested_url = f"https://madrid.ebiblio.es/my_profile/history?page=1&per_page={record_per_page}"
            logger.info(f"Getting history from <{requested_url}>")
            web_browser.driver.get(requested_url)
            web_browser.capture_history(HISTORY_ACTION_LOAN)
            # Uncomment if Reservation is not a Loan: web_browser.capture_history(HISTORY_ACTION_RESERVATION)
            if web_browser.is_history_dates_out_of_scope():
                web_browser.process_history()
                break
            else:
                logger.info("History interval is not large enough. Widening the time range...")
                record_per_page += 100
    except Exception as e:
        logger.error(e, exc_info=True)
    finally:
        web_browser.load_profile()
        web_browser.logoff()
        web_browser.quit()


@timeit
def download_book(book_index=0, start_index=0, book_format=STANDARD_BOOK, preview_url=None, crop_rectangle=None,
                  multi_book=False, waiting_time=10, first_shift_at_page=0, user=USERS[0]):
    if book_format not in VALID_FORMATS:
        raise ValueError("format parameter must be one of %r." % VALID_FORMATS)
    web_browser = BookAgent(url=LIBRARY_URL, start_index=start_index, book_format=book_format,
                            preview_url=preview_url, crop_rectangle=crop_rectangle, multi_book=multi_book,
                            waiting_time=waiting_time, first_shift_at_page=first_shift_at_page, user=user)
    try:
        web_browser.login()
        web_browser.check_if_modal_windows_after_login_must_be_closed()

        if book_format in [STANDARD_BOOK, FIXED_FORMAT_BOOK]:
            web_browser.show_book_page(book_index)
            web_browser.get_and_set_metadata()
            web_browser.download_preview()

        web_browser.load_profile()
        web_browser.load_bookshelf()
        web_browser.load_book(book_index)
        web_browser.change_to_secondary_tab()

        if book_format not in [AUDIO_BOOK]:
            web_browser.fix_settings()

        web_browser.set_or_create_folder()
        web_browser.wait_until_loading_message_disappears()
        web_browser.load_state()

        if book_format not in [AUDIO_BOOK]:
            web_browser.clean_before_read()
            web_browser.go_to_starting_page()

        if book_format in [STANDARD_BOOK, FIXED_FORMAT_BOOK]:
            web_browser.read_book()
            web_browser.get_book_info()
            web_browser.fix_folder()
            web_browser.generate_epub()
        elif book_format in [PDF_BOOK, FIXED_FORMAT_AS_PDF_BOOK]:
            web_browser.check_toc_availability()
            web_browser.show_full_screen()
            web_browser.capture_screenshots()
        elif book_format == AUDIO_BOOK:
            web_browser.download_audio_book()
        logger.info("Progress reached: <%.2f%%>" % web_browser.last_progress)
    except Exception as e:
        if web_browser.check_activation_error():
            logger.warning("Impossible to process the loan")
        else:
            logger.error(e, exc_info=True)
    finally:
        try:
            web_browser.save_state()
            web_browser.close_book()
            web_browser.load_profile()
            web_browser.logoff()
        except Exception as fe:
            logger.info("Ignoring error in finally block: <%s>" % fe)
    web_browser.quit()


def main():
    if sys.argv[1] == "bookmarks_explorer":
        bookmarks_explorer(USERS[0])
    elif sys.argv[1] == "history_explorer":
        history_explorer(USERS[0])
    else:
        download_book(book_index=0, book_format=STANDARD_BOOK)
        # preview_url='https://market.feedbooks.com/item/2111842/preview')


if __name__ == '__main__':
    main()
