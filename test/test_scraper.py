from lxml.html import fromstring
from publisher.book_scraper import get_file_name_from_url, clean_url
from publisher.new_titles_scraper import (scrape_new_section_in_home, scrape_catalogue_items_by_subject,
                                          get_diff_and_update_catalogues, scrape_new_resource_in_section,
                                          get_and_update_new_elements_from_home)
from publisher.settings import EBOOK_CATALOGUE_RADAR_KEY, AUDIOBOOK_CATALOGUE_RADAR_KEY, NEW_FICTION_RADAR_KEY


class TestScraper:

    def test_get_file_name_from_url_css(self):
        resource_url = "/nubereader/file/E0344/00320115/OEBPS/template.css"
        resource_filename = get_file_name_from_url(resource_url)
        assert resource_filename == 'template.css'

    def test_get_file_name_from_url_image(self):
        resource_url = "/nubereader/file/E0344/00320115/OEBPS/images/001.jpg"
        resource_filename = get_file_name_from_url(resource_url)
        assert resource_filename == '001.jpg'

    def test_get_file_name_from_url_escaped(self):
        resource_url = "/nubereader/file/E0344/00119010/OEBPS/Text/../Text/genio%20mates_0001.html"
        resource_filename = get_file_name_from_url(resource_url)
        assert resource_filename == 'genio mates_0001.html'

    def test_clean_url(self):
        resource_url = "/nubereader/file/E0344/00119010/OEBPS/Text/../Images/fig4_1_fmt.jpeg"
        resource_url_clean = clean_url(resource_url)
        assert resource_url_clean == '/nubereader/file/E0344/00119010/OEBPS/Images/fig4_1_fmt.jpeg'

    def test_scrape_new_section_in_home(self):
        html_content = read_file("../cases/Inicio.AntesNovedades.html")
        parsed_html = fromstring(html_content)
        sections = scrape_new_section_in_home(parsed_html)
        print(f"\nNew sections found BEFORE: {sections}")
        html_content = read_file("../cases/Inicio.DespuesNovedades.html")
        parsed_html = fromstring(html_content)
        current_sections = scrape_new_section_in_home(parsed_html)
        print(f"\nNew sections found AFTER:  {sections}")
        new_sections = list(set(current_sections) - set(sections))
        print(f"Diff: {new_sections}")
        assert set(new_sections) == {'Conflicto árabe  israelí', 'Egipto fascinante', 'El poder de la palabra',
                                     'La hora del adiós', 'Oscuro, casi negro'}

    def test_scrape_catalogue_items_by_subject(self):
        html_content = read_file("../cases/Catálogo.Libros.Antes.html")
        parsed_html = fromstring(html_content)
        old_catalogue = {EBOOK_CATALOGUE_RADAR_KEY: scrape_catalogue_items_by_subject(EBOOK_CATALOGUE_RADAR_KEY,
                                                                                      parsed_html)}
        print(f"\nEbooks catalogue BEFORE: {old_catalogue}")
        html_content = read_file("../cases/Catálogo.Libros.Despues.html")
        parsed_html = fromstring(html_content)
        new_catalogue = {EBOOK_CATALOGUE_RADAR_KEY: scrape_catalogue_items_by_subject(EBOOK_CATALOGUE_RADAR_KEY,
                                                                                      parsed_html)}
        print(f"\nEbooks catalogue AFTER:  {new_catalogue}")
        updated = get_diff_and_update_catalogues(old_catalogue, new_catalogue)
        changes = updated[EBOOK_CATALOGUE_RADAR_KEY]
        print(f"\nEbooks catalogue DIFF:  {changes}")
        assert len(changes) > 0

    def test_scrape_new_content_in_home(self):
        html_content = read_file("../cases/Inicio.AntesNovedades.html")
        parsed_html = fromstring(html_content)
        old_added_content = scrape_new_resource_in_section(NEW_FICTION_RADAR_KEY, parsed_html)
        print(f"\nNew content at home page BEFORE: {old_added_content}")
        html_content = read_file("../cases/Inicio.DespuesNovedades.html")
        parsed_html = fromstring(html_content)
        new_added_content = scrape_new_resource_in_section(NEW_FICTION_RADAR_KEY, parsed_html)
        print(f"\nNew content at home page AFTER: {new_added_content}")
        assert set(old_added_content) == set(new_added_content)


def read_file(file_path):
    with open(file_path, 'r', encoding="utf-8") as f:
        html = f.read()
        html = html.replace(u'\xa0', u'')
    return html
