import os.path
import os.path
from pypdf.errors import PdfReadError  # TODO: PyPDF2
import requests
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait, Select
# from selenium.webdriver import FirefoxProfile
# from selenium.webdriver.firefox.options import Options
from publisher.settings import LIBRARY_URL, PUBLICATIONS, USERS
from publisher.utils import *


class NewspaperAgent(object):
    def __init__(self, *args, **kwargs):
        logger.debug("NewspaperAgent constructor invoked with args <%s>, kwargs <%s>" % (args, kwargs))
        self.url = kwargs["library"]
        self.counter_pages = 0
        self.newspaper = kwargs["newspaper"]
        self.supplement = kwargs["supplement"]
        self.starting_page = kwargs["starting_page"]
        if self.newspaper == "El Mundo":
            self.supplement_actual_name = "La Lectura"
        elif self.newspaper == "El Periódico de España":
            self.supplement_actual_name = "Abril"
        else:
            self.supplement_actual_name = self.supplement
        self.date = kwargs["date"]
        self.page_pattern_prefix = kwargs["page_pattern_prefix"] if kwargs["page_pattern_prefix"] \
            else PUBLICATIONS[self.newspaper][1]
        self.user = kwargs["user"] if "user" in kwargs else USERS[0]
        self.state = {}
        self.book_title = None
        self.is_journal = True
        self.reader_url = None
        self.book_folder = None
        self.session = None
        self.book_info = None
        self.driver = self.create_web_driver()
        self.driver.set_page_load_timeout(120)
        self.driver.maximize_window()
        self.driver.get(LIBRARY_URL)
        self.user_agent = self.driver.execute_script("return navigator.userAgent")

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
        reformat_date = self.date.replace('/', '-')
        root_folder = self.newspaper if self.supplement_actual_name is None \
            else "%s %s" % (self.newspaper, self.supplement_actual_name)
        book_folder = "%s\\%s\\%s" % (STORE_FOLDER, root_folder, reformat_date)
        if not os.path.exists(book_folder):
            os.makedirs(book_folder)
            logger.info("Newspaper folder created at: <%s>" % book_folder)
        self.book_folder = book_folder
        format_date_replaced = self.date.replace('/', '_')
        if self.supplement_actual_name is None:
            self.book_title = "%s_%s" % (self.newspaper.replace(' ', '_'), format_date_replaced)
        else:
            self.book_title = "%s_%s_%s" % (self.newspaper.replace(' ', '_'),
                                            self.supplement_actual_name.replace(' ', '_'),
                                            format_date_replaced)

    def create_web_driver(self):
        options = Options()
        options.add_experimental_option("excludeSwitches", ['enable-automation'])
        options.add_argument("--disable-search-engine-choice-screen")
        chrome_service = Service(r"C:\dev\webdrivers\chromedriver.exe")
        return webdriver.Chrome(service=chrome_service, options=options)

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
        logger.info(f"Logging done as user <{self.user[2]}>")

    def load_library(self):
        self.driver.get("https://madrid.ebiblio.es/resources/633eb5ea26e0b50001b2b3a4")
        library = WebDriverWait(self.driver, 20, poll_frequency=0.5)\
            .until(EC.visibility_of_element_located((By.PARTIAL_LINK_TEXT, "Acceso en línea")))
        library.click()
        logger.info("Newspaper library DB loading...")

    def load_search_page(self):
        search = WebDriverWait(self.driver, 20, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.PARTIAL_LINK_TEXT, "Buscador Avanzado")))
        search.click()
        logger.info("Search page loading...")

    def set_search_filters(self):
        self.set_newspaper_filter()
        self.set_date_filter()
        # self.set_page_filter(1)

    def click_media_or_fail(self):
        submit = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.ID, 'enviarPublicacions')))
        waiting_time = 3
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)
        if submit.get_attribute("value") == "Seleccionar 1 medios":
            submit.click()
            return True
        else:
            return False

    def wait_until_media_are_shown(self):
        attempts = 0
        while attempts < 3:
            xpath_query = "//div[@id='selectPublisAll']/div/div/span[@class='numPublisSelect']"
            media_all_selector = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            media_count = int(media_all_selector.text.strip())
            if media_count > 0:
                logger.info("Media list contains: <%d>" % media_count)
                break
            else:
                attempts += 1
                logger.info("Media list is empty. Attempts: <%d>" % attempts)
                xpath_query = "//div[@id='selectorMitjansDesktop']/div/img[contains(@class, 'tancarModal')]"
                close_modal = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                    .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
                close_modal.click()
                waiting_time = 1
                logger.debug(f"Just before waiting <{waiting_time}> seconds")
                time.sleep(waiting_time)
                self.show_select_media()

    def show_select_media(self):
        media_selector = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.ID, "selectorMitjans")))
        media_selector.click()

    def set_newspaper_filter(self):
        self.show_select_media()
        self.wait_until_media_are_shown()
        media = self.newspaper if self.supplement is None else self.supplement
        if media is not None:
            media_search = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.NAME, 'cercaMitja')))
            media_search.send_keys(media)
            if self.click_media_or_fail():
                logger.info("Set media filter as <%s>" % media)
            else:
                # Search input id="selector_check_all" and click to deselect all
                matching_results = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                    .until(EC.visibility_of_element_located((By.ID, 'selector_check_all')))
                waiting_time = 1
                logger.debug(f"Just before waiting <{waiting_time}> seconds")
                time.sleep(waiting_time)
                matching_results.click()
                # Search label containing text "El Mundo   Suplementos" and click to select
                if self.supplement is None:
                    xpath_query = "//label[starts-with(text(),'%s')]" % self.newspaper
                else:
                    xpath_query = "//label[normalize-space(text())='%s %s']" % (self.newspaper, self.supplement)
                media_found = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                    .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
                waiting_time = 1
                logger.debug(f"Just before waiting <{waiting_time}> seconds")
                time.sleep(waiting_time)
                media_found.click()
                if self.click_media_or_fail():
                    logger.info(f"Set media filter <{self.newspaper if self.supplement is None else self.supplement}>")
                else:
                    logger.info("Media search filter doesn't retrieve a unique result")

    def set_page_filter(self, number_of_page):
        xpath_query = "//div[@id='cercadorAvancatRegles']/div/div/input[@attr='cerca']"
        page_selector = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
        page_filter = self.format_page_filter(number_of_page)
        page_selector.click()
        page_selector.clear()
        page_selector = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
        page_selector.send_keys(page_filter)
        logger.info("Set page filter as <%s>" % page_filter)

    def format_page_filter(self, number_of_page):
        return f"{self.page_pattern_prefix}{number_of_page:03}"

    def set_date_filter(self):
        today = time.strftime("%Y/%m/%d")
        year, month, day = self.date.split("/")
        month = int(month)
        day = int(day)
        if self.date == today:
            logger.info("Already set date filter as <TODAY>")
        else:
            date_selector = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.ID, "selectorDatesButton")))
            date_selector.click()
            date_selector = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, "//div[contains(@class, 'sel_date_1')]")))
            date_selector.click()
            # Set day  -> id="data_time_2_day"
            day_selector = Select(self.driver.find_element(By.NAME, "data_time_2_day"))
            day_selector.select_by_value(str(day))
            # Set moth -> id="data_time_2_month"
            month_selector = Select(self.driver.find_element(By.NAME, "data_time_2_month"))
            month_selector.select_by_value(str(month))
            # Set year -> id="data_time_2_year"
            year_selector = Select(self.driver.find_element(By.NAME, "data_time_2_year"))
            year_selector.select_by_value(year)
            done_button = self.driver.find_element(By.XPATH, "//div[text()='Aplicar']")
            done_button.click()
            logger.info("Set date filter as <%s>" % self.date)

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

    def hide_overlay(self):
        overlay = WebDriverWait(self.driver, 10, poll_frequency=0.5)\
            .until(EC.visibility_of_element_located((By.XPATH, "//div[contains(@class, 'v-overlay')]")))
        action = ActionChains(self.driver)
        overlay_width, overlay_height = (int(overlay.size['width']/2), int(overlay.size['height']/2))
        action.move_to_element_with_offset(overlay, overlay_width, overlay_height)
        action.click()
        action.perform()

    def check_if_modal_windows_after_login_must_be_closed(self):
        try:
            xpath_query = "//div[contains(@class,'modal__window')]" \
                          "/article/div/div[@class='modal__footer']/div/button[text()='Entendido']"
            modal = WebDriverWait(self.driver, 2, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.XPATH, xpath_query)))
            modal.click()
            logger.info("Modal window open. Closing it...")
            waiting_time = 1
            logger.debug(f"Just before waiting <{waiting_time}> seconds")
            time.sleep(waiting_time)
            return True
        except Exception as e:
            logger.debug(e, exc_info=True)
        return False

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

    def create_or_get_session(self, force=False, verify=False):  # TODO: verify=True|False
        if self.session is None or force:
            headers = self.build_headers_dict()
            session = requests.session()
            session.verify = verify
            session.headers.update(headers)
            session.cookies.update({c['name']: c['value'] for c in self.driver.get_cookies()})
            self.session = session
        return self.session

    def search(self):
        search_button = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.ID, "search_button")))
        search_button.click()

    def get_result_data(self):
        # <div class="cell titolNoticia"><a class="preview_pdf">ABC</a></div>
        # <span class="dataNoticia">08/10/2022</span>
        # <span class="rellevancia">RELEVANCIA 100%</span>
        # <div class="grid-x grid-padding-x text-left align-middle metaDades">
        #   <div class="cell shrink">Página CU001</div>
        #   <div class="cell shrink">350 caracteres</div>
        #   <div class="cell medium-auto large-shrink">Edición: ABC CULTURA</div>
        # </div>
        # <span id="selectPaginaOut">Mostrando 0 de 0 noticias</span> # Deprecated
        # <span id="selectPaginaOut">Mostrando 1 de 2 noticias</span>
        try:
            results_element = WebDriverWait(self.driver, 15, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.ID, "paginationNoResultats")))
            results_element = results_element.find_element(By.TAG_NAME, "h2")
            results = results_element.text.strip()
        except TimeoutException:
            results_element = WebDriverWait(self.driver, 15, poll_frequency=0.5) \
                .until(EC.visibility_of_element_located((By.ID, "selectPaginaOut")))
            results = results_element.text.strip()
        if results in ["Ups! No hemos encontrado nada…", "Ups! No hemos encontrado nada...",
                       "Mostrando 0 de 0 noticias", ]:
            return None
        else:
            xpath_query = "//span[@class='dataNoticia']"
            date_metadata = self.driver.find_element(By.XPATH, xpath_query).text.strip()
            xpath_query = "//span[@class='rellevancia']"
            relevance_metadata = self.driver.find_element(By.XPATH, xpath_query).text.strip()
            xpath_query = "//div[contains(@class, 'titolNoticia')]/a"
            title_metadata = self.driver.find_element(By.XPATH, xpath_query).text.strip()
            xpath_query = "//div[contains(@class, 'metaDades')]/div"
            others_metadata = [x.text.strip() for x in self.driver.find_elements(By.XPATH, xpath_query)]
            return {'date': date_metadata, 'relevance': relevance_metadata, 'title': title_metadata,
                    'rest': others_metadata}

    def download_pdf(self, new_file_name, session):
        file_path = r"%s\%s" % (self.book_folder, new_file_name)
        if not os.path.exists(file_path):
            xpath_query = "//div[@id='llistaNoticies']/div/div/div/div/div/div"
            pages = [x.text.strip() for x in self.driver.find_elements(By.XPATH, xpath_query)
                     if "Página" in x.text]  # Workaround
            pdf_links = self.driver.find_elements(By.PARTIAL_LINK_TEXT, "Ver PDF")
            if len(pdf_links) == 0 or len(pages) != len(pdf_links):
                logger.info("There is no link for <%s>" % new_file_name)
                return 0
            else:
                idx = "Not assigned yet"
                try:
                    multiple_pages = [(idx, x) for idx, x in enumerate(pages) if len(x.split(',')) > 1]
                    idx = multiple_pages[0][0] if len(multiple_pages) > 0 else 0
                    resource_bytes = download_resource(pdf_links[idx].get_attribute("href"), session)
                    with open(file_path, 'wb') as f:
                        f.write(resource_bytes)
                    logger.info("PDF <%s> downloaded at <%s>" % (pages[idx], file_path))
                except TypeError as te:
                    logger.warning("An error has occurred downloading a PDF file <%s>. "
                                   "Type error: <%s>" % (pdf_links[idx].text, str(te)))
                    raise te
        else:
            logger.info("PDF already exists at <%s>" % file_path)

        try:
            with open(file_path, 'rb') as f:
                pdf_reader = PdfReader(f)
                num_of_pages = len(pdf_reader.pages)
        except PdfReadError as pdferror:
            logger.warning("PDF file <%s> downloaded has a wrong format" % os.path.basename(file_path))
            raise pdferror
        return num_of_pages

    def show_filter_options(self):
        filter_element = WebDriverWait(self.driver, 5, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.ID, "editarCerca")))
        filter_element.click()
        waiting_time = 2
        logger.debug(f"Just before waiting <{waiting_time}> seconds")
        time.sleep(waiting_time)

    def merge_pdfs(self):
        list_of_pdfs = find_matching_files_in_folder_and_subfolders(self.book_folder, "*.pdf")
        merger = PdfWriter()
        merger.set_page_layout('/TwoPageRight')
        for pdf in list_of_pdfs:
            pdf_file_name = os.path.basename(pdf)
            if pdf_file_name not in self.state['empty_pages']:
                if pdf_file_name in self.state['toc']:
                    pdf_bookmark = self.state['toc'][pdf_file_name]
                    logger.info("PDF file to merge <%s> with title <%s>" % (pdf, pdf_bookmark))
                    merger.append(pdf, outline_item=pdf_bookmark)
                else:
                    logger.info("PDF file to merge <%s>: empty page" % pdf)
                    merger.append(pdf)
        merger.write(r"%s/%s.pdf" % (os.path.dirname(self.book_folder), self.book_title))
        merger.close()

    def close_library(self):
        logger.info("Closing the Newspaper library DB")
        if len(self.driver.window_handles) > 1:
            logger.info("The book can be closed")
            if self.driver.window_handles[1] == self.driver.current_window_handle:
                self.driver.close()
                logger.info("Newspaper library DB closed")
                self.change_to_main_tab()
                logger.info("Returning to the main tab")

    def load_profile(self):
        profile = WebDriverWait(self.driver, 20, poll_frequency=0.5) \
            .until(EC.visibility_of_element_located((By.ID, "account-menu-controller")))
        profile.click()
        logger.info("Profile options displayed")

    def logoff(self):
        self.change_to_main_tab()
        logoff_button = self.driver.find_element(By.XPATH, "//a[text()='Salir']")
        logoff_button.click()
        logger.info("Logoff done")

    def quit(self):
        self.driver.quit()
        logger.info("Browser closed")

    def load_state(self):
        self.state = load_state(self.book_folder)

    def save_state(self):
        save_state(self.book_folder, self.state)


def process_download(newspaper, date, supplement, starting_page, page_pattern_prefix, library, user):
    web_browser = NewspaperAgent(newspaper=newspaper, supplement=supplement, date=date, starting_page=starting_page,
                                 page_pattern_prefix=page_pattern_prefix, library=library, user=user)
    web_browser.login()
    web_browser.check_if_modal_windows_after_login_must_be_closed()
    last_page = starting_page
    failed = False
    try:
        web_browser.load_library()
        web_browser.change_to_secondary_tab()
        web_browser.set_or_create_folder()
        web_browser.load_state()
        web_browser.load_search_page()
        web_browser.set_search_filters()
        session = web_browser.create_or_get_session()
        missing = 0
        skipping = 0
        # TODO: Try to find the number of pages in supplement
        logger.info("Starting to scrape from page: <%d>" % starting_page)
        for page in range(starting_page, 250):
            if skipping > 0:
                skipping -= 1
                logger.info("Skipping page <%d>" % page)
                continue
            web_browser.set_page_filter(page)
            web_browser.search()
            result_dict = web_browser.get_result_data()
            pdf_file_name = "page_%03d.pdf" % page
            if result_dict is not None:
                waiting_time = 2
                logger.debug(f"Just before waiting <{waiting_time}> seconds")
                time.sleep(waiting_time)
                last_page = page
                pdf_pages = web_browser.download_pdf(pdf_file_name, session)
                if pdf_pages > 0:
                    if page == 1:
                        web_browser.state['toc'][pdf_file_name] = "Portada (%s)" % result_dict["title"]
                        height, width = get_height_and_width(r"%s\%s" % (web_browser.book_folder,
                                                                         pdf_file_name))
                        web_browser.state['height'] = height
                        web_browser.state['width'] = width
                        logger.info("Setting width and height as (%d, %d)" % (width, height))
                    else:
                        web_browser.state['toc'][pdf_file_name] = result_dict["title"]
                    skipping = pdf_pages - 1
                    missing = 0
            else:
                missing += 1
                web_browser.state['empty_pages'].append(page)
                if {'height', 'width'}.issubset(web_browser.state.keys()):
                    create_blank_pdf(web_browser.book_folder, pdf_file_name,
                                     width=web_browser.state['width'],
                                     height=web_browser.state['height'])
                else:
                    logger.info("Inserting blank pdf with default size")
                    create_blank_pdf(web_browser.book_folder, pdf_file_name)
                logger.info("Empty result for page <%d>" % page)
            web_browser.show_filter_options()
            if missing >= 4:
                logger.info("Too many missing page in a row. Assuming supplement end")
                web_browser.state['empty_pages'] = ["page_%03d.pdf" % x
                                                    for x in web_browser.state['empty_pages'][-4:]]
                break
        web_browser.merge_pdfs()
    except TypeError:
        logger.error("The PDF document downloaded is empty. Removing the defective document...")
        os.remove(r"%s\page_%03d.pdf" % (web_browser.book_folder, last_page))
        failed = True
    except PdfReadError:
        logger.error("The PDF document downloaded is defective. Removing...")
        os.remove(r"%s\page_%03d.pdf" % (web_browser.book_folder, last_page))
        failed = True
    except Exception as e:
        logger.error(e, exc_info=True)
    finally:
        web_browser.save_state()
        web_browser.close_library()
        web_browser.load_profile()
        web_browser.logoff()
        web_browser.quit()
    return last_page if failed else 0


@timeit
def download_newspaper(newspaper, date=None, supplement=None, starting_page=1, page_pattern_prefix=None,
                       library="https://madrid.ebiblio.es/resources/633eb5ea26e0b50001b2b3a4", user=USERS[0]):
    date = format_current_date() if date is None else date
    while True:
        page = process_download(newspaper, date, supplement, starting_page, page_pattern_prefix, library, user)
        if page > 0:
            starting_page = page
            logger.info("Restarting the downloading process from the page <%s> on" % starting_page)
        else:
            break


def main():
    t0 = time.time()
    download_newspaper(newspaper="El Mundo", supplement="Suplementos")
    logger.info("Newspaper downloaded in <%s> seconds" % round(time.time()-t0))


if __name__ == '__main__':
    main()
