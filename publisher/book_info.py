import json
import os
import re
import requests
from publisher.base_logger import logger
from publisher.settings import PREVIEW_SUBFOLDER, ORIGINAL_FILE_EXTENSION, TEXT_FILE_EXTENSIONS, \
    HTML_SUBFOLDER, IMAGES_SUBFOLDER, CSS_SUBFOLDER, FONTS_SUBFOLDER, MISC_SUBFOLDER, NAVIGATION_FILE
from publisher.utils import format_current_date, generate_random_urn, format_localized_date, flatten


class BookInfo(object):
    def __init__(self, metadata, book_folder, table_of_contents, list_of_files=(),
                 multi_book=False, fixed_format=False):
        self.uuid = generate_random_urn()  # $uuid
        self.modification_date = format_current_date(separator='-')
        self.book_folder = book_folder
        self.multi_book = multi_book
        self.fixed_format = fixed_format
        # self.uuid = metadata["token"] if "token" in metadata else uuid.uuid1()

        self.title = metadata["title"] if "title" in metadata else book_folder.split(' - ')[-1]
        self.authors = [metadata["creator"]] if "creator" in metadata else "UNKNOWN"
        self.language = metadata["language"] if "language" in metadata else "es"
        self.language = "es" if self.language.lower() == "castellano" else self.language
        self.publication_date = format_localized_date(metadata["date"]) if "date" in metadata else "MISSING"
        self.publisher = metadata["publisher"].title() if "publisher" in metadata else None
        self.cover = metadata["cover"] if "cover" in metadata else "MISSING"
        self.sigil = metadata["Sigil version"] if "Sigil version" in metadata else "MISSING"
        if self.publisher is None and "source" in metadata:
            self.publisher = metadata["source"]
        self.subjects = metadata["subject"] if "subject" in metadata else ["Fiction"]
        self.isbn13 = clean_isbn(metadata["identifier"]) if "identifier" in metadata else "MISSING"
        self.pages = metadata["pages"] if "pages" in metadata else "MISSING"
        self.subtitle = None

        self.files = list(list_of_files)
        self.spine = []
        self.toc = table_of_contents
        # Methods required to run before building descriptors
        self.build_inventory()
        self.build_spine()

        book_data_from_google = get_book_info_from_google(self.isbn13)
        if book_data_from_google is not None:
            if 'authors' in book_data_from_google:
                if len(book_data_from_google['authors']) > 1:
                    self.authors = book_data_from_google['authors']
            if self.publisher is None and 'publisher' in book_data_from_google:
                self.publisher = book_data_from_google['publisher']
            if 'subtitle' in book_data_from_google:
                self.subtitle = book_data_from_google['subtitle']
            if 'categories' in book_data_from_google:
                self.subjects = book_data_from_google['categories']
            else:
                self.subjects = ["Fiction"]
            if 'description' in book_data_from_google:
                self.description = book_data_from_google['description']
            else:
                self.description = "MISSING"
            if 'textSnippet' in book_data_from_google:
                self.description = "%s\n%s" % (self.description, book_data_from_google['textSnippet'])
            if 'publishedDate' in book_data_from_google and self.publication_date == 'MISSING':
                self.publication_date = book_data_from_google['publishedDate']
            for isbn_item in book_data_from_google['industryIdentifiers']:
                if isbn_item['type'] == 'ISBN_10':
                    self.isbn10 = isbn_item['identifier']
                if self.isbn13 == "MISSING" and isbn_item['type'] == 'ISBN_13':
                    self.isbn13 = isbn_item['identifier']
            # $page_count
            if 'pageCount' in book_data_from_google:
                self.pages = book_data_from_google['pageCount']

            if 'publisher' in book_data_from_google:
                self.publisher = book_data_from_google['publisher']  # GoogleBooks is a more reliable source
        else:
            logger.info("ISBN <%s> not found in Google Books API" % self.isbn13)
            self.subtitle = "MISSING"
            self.subjects = ["MISSING"]
            self.description = "MISSING"
            self.isbn10 = "MISSING"

    def generate_navigation_points(self):
        """
        Content for the markup $navigation_points in the template from the table of contents
        :return: Text similar to
            <navPoint id="navPoint-1" playOrder="1">
              <navLabel>
                <text>Cubierta</text>
              </navLabel>
              <content src="Text/cubierta.xhtml"/>
            </navPoint>
        """

        def generate_navigation_point(item, idx, level):
            title = item.name
            src = item.link
            tab = '    '
            template = """\n%s<navPoint id="navPoint-%d" playOrder="%d">
        %s<navLabel><text>%s</text></navLabel>
        %s<content src="%s"/>%s
        %s</navPoint>\n"""
            xml = ""
            new_idx = idx + 1
            for child in item.children:
                content, new_idx = generate_navigation_point(child, new_idx, level + 1)
                xml += content
            return template % (tab * level, idx + 1, idx + 1, (tab * 2) * level, title,
                               (tab * 2) * level, src, xml, tab * level), new_idx

        navigation_points = ""
        counter = 0
        for section in self.toc:
            point_content, counter = generate_navigation_point(section, counter, 1)
            navigation_points += point_content
        return navigation_points

    def generate_toc_as_ordered_list(self):
        """
        Content for the markup $navigation_points in the template from the table of contents
        :return: Text similar to
            <li>
              <a href="Text/A.xhtml">A</a>
              <ol>...</ol>
            </li>
        """

        def generate_toc_as_ordered_list(item, level):
            title = item.name
            src = item.link.split("/")[-1]
            tab = '    '
            template = """\n%s<li>
        %s<a href="%s">%s</a>
        %s%s%s%s
        %s</li>\n"""
            xml = ""
            tag0, tag1 = ("<ol>", "</ol>") if len(item.children) > 0 else ("", "")
            for child in item.children:
                content = generate_toc_as_ordered_list(child, level + 1)
                xml += content
            return template % (tab * level, (tab*2) * level, src, title, (tab*2) * level, tag0, xml, tag1, tab * level)

        toc_as_ordered_list = ""
        for section in self.toc:
            point_content = generate_toc_as_ordered_list(section, 1)
            toc_as_ordered_list += point_content
        return toc_as_ordered_list

    def generate_spine(self):
        """
        Content for the markup $spine in the template from the table of contents
        :return: Text similar to
            <itemref idref="cubierta.xhtml"/>
            <itemref idref="sinopsis.xhtml"/>
            <itemref idref="titulo.xhtml"/>
            <itemref idref="info.xhtml"/>
            <itemref idref="TOC.xhtml"/>
            <itemref idref="dedicatoria.xhtml"/>
            <itemref idref="Section0001.xhtml"/>
            <itemref idref="autor.xhtml"/>
            <itemref idref="notas.xhtml"/>
        """
        spine_xml = ""
        for element in self.spine:
            spine_xml += '    <itemref idref="%s"/>\n' % "/".join(element.split('/')[-2:])
        return spine_xml

    def generate_manifest(self):
        """
        Content for the markup $manifest in the template from the table of contents
        :return: Text similar to
            <item id="Section0001.xhtml" href="Text/Section0001.xhtml" media-type="application/xhtml+xml"/>
            <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
            <item id="asterisco3.png" href="Images/asterisco3.png" media-type="image/png"/>
            <item id="autor.jpg" href="Images/autor.jpg" media-type="image/jpeg"/>
            <item id="style.css" href="Styles/style.css" media-type="text/css"/>
            <item id="nav.xhtml" href="Text/nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        """
        manifest = ""
        for file in self.files:
            item = file.split('/')[-1]
            file_type = item.split('.')[-1]
            folder, media_type = get_file_type_info(file_type)
            if folder is not None and HTML_SUBFOLDER in folder:
                # Fix to consider multi-book case
                actual_folder = "%s/" % file.split('/')[-2]
                if actual_folder != folder:
                    logger.info("Fixing folder in manifest from <%s> to <%s>" % (folder, actual_folder))
                    folder = actual_folder
            if folder is not None:
                key_id = "%s%s" % (folder, item) if self.multi_book else item
                if file_type == 'ncx':
                    key_id = 'ncx'
                item = 'toc.ncx' if file_type == 'ncx' else item
                if item == self.cover:
                    props = "properties=\"cover-image\""
                elif item == NAVIGATION_FILE:
                    props = "properties=\"nav\""
                else:
                    props = ""
                manifest += '    <item id="%s" href="%s%s" media-type="%s" %s/>\n' % (key_id, folder, item,
                                                                                      media_type, props)
        return manifest

    def generate_guide(self):
        # TODO: Check if it can be removed
        return ''

    def convert_to_dict(self):
        book_info_dict = {"uuid": self.uuid,
                          "title": self.title,
                          "author": ', '.join(self.authors),
                          "language": self.language,
                          "cover": self.cover,
                          "sigil": self.sigil,
                          "subjects": ', '.join(self.subjects),
                          "description": self.description,
                          "publication_date": self.publication_date,
                          "publisher": self.publisher,
                          "modification_date": self.modification_date,
                          "manifest": self.generate_manifest(),
                          "spine": self.generate_spine(),
                          "page_count": self.pages,
                          "navigation_points": self.generate_navigation_points(),
                          "guide": self.generate_guide(),
                          "isbn": self.isbn13}
        if self.fixed_format:
            book_info_dict["toc_as_ordered_list"] = self.generate_toc_as_ordered_list()
        return book_info_dict

    def build_inventory(self):
        xhtml_files = []
        if len(self.files) == 0:
            for root, dirs, files in os.walk(self.book_folder):
                for name in files:
                    if "\\%s" % PREVIEW_SUBFOLDER in root or name.split('.')[-1] == ORIGINAL_FILE_EXTENSION:
                        continue
                    xhtml_files.append("%s\\%s" % (root, name))
            # Order by creation time
            xhtml_files.sort(key=os.path.getctime)
            self.files = ["%s/%s" % (os.path.basename(os.path.dirname(f)), os.path.basename(f))
                          for f in xhtml_files]
        if not self.fixed_format:
            self.files.append("toc.ncx")
        else:
            self.files.append(r"%s/%s" % (HTML_SUBFOLDER, NAVIGATION_FILE))

    def build_spine(self):
        if len(self.files) == 0:
            self.build_inventory()
        self.spine = [file.split('/')[-1] for file in self.files if
                      file.split('.')[-1] in TEXT_FILE_EXTENSIONS]


class SectionTree(object):
    def __init__(self, name='root', link=None, children=None, parent=None):
        self.id = name
        self.name = name
        self.link = link
        self.children = []
        self.parent = parent
        if children is not None:
            for child in children:
                self.add_child(child)

    def __repr__(self):
        return self.name

    def __eq__(self, other):
        if isinstance(other, self.__class__):
            return self.id.lower() == other.id.lower()
        return False

    def __str__(self):
        pattern = '("%s", "%s", %s, [%s])' if isinstance(self.link, int) else '("%s", "%s", "%s", [%s])'
        return pattern % (self.id, self.name, self.link, ", ".join([c.__str__() for c in self.children]))

    def exists_section(self, section):
        exists_in_children = any(flatten([c.exists_section(section) for c in self.children])) \
            if len(self.children) > 0 else False
        return self.name.lower() == section.lower() or exists_in_children

    def find_branch(self, branch_list):
        # branch_list is an ordered list of section branch from top level to lowest: Part > Chapter > Section
        for child in self.children:
            if child.id == branch_list[0]:
                found = child
                if len(branch_list) > 1:
                    return found.find_branch(branch_list[1:])
                else:
                    return found
        return self

    def find_section(self, section_id):
        matches = []
        if self.id.lower() == section_id.lower():
            matches.append(self)
        else:
            for child in self.children:
                match = child.find_section(section_id)
                if match:
                    matches.append(match)
        return matches

    def add_child(self, node):
        assert isinstance(node, SectionTree)
        self.children.append(node)

    def show_tree(self):
        def show_parent(current_node):
            if current_node.parent is not None:
                return "%s |- %s" % (show_parent(current_node.parent), current_node.name)
            else:
                return current_node.name
        return show_parent(self)


def get_file_type_info(file_type):
    folder = None
    media_type = None
    clean_file_type = file_type.lower()
    if "htm" in clean_file_type:
        folder = "%s/" % HTML_SUBFOLDER
        media_type = "application/xhtml+xml"
    elif clean_file_type in ["css", "troff"]:
        folder = "%s/" % CSS_SUBFOLDER
        media_type = "text/css"
    elif clean_file_type in ['jpg', 'jpeg']:
        folder = "%s/" % IMAGES_SUBFOLDER
        media_type = "image/jpeg"
    elif "png" == clean_file_type:
        folder = "%s/" % IMAGES_SUBFOLDER
        media_type = "image/png"
    elif "gif" == clean_file_type:
        folder = "%s/" % IMAGES_SUBFOLDER
        media_type = "image/gif"
    elif "svg" == clean_file_type:
        folder = "%s/" % IMAGES_SUBFOLDER
        media_type = "image/svg+xml"
    elif "ttf" == clean_file_type:
        folder = "%s/" % FONTS_SUBFOLDER
        media_type = "application/x-font-truetype"
    elif "otf" == clean_file_type:
        folder = "%s/" % FONTS_SUBFOLDER
        media_type = "application/x-font-opentype"
    elif "ttc" == clean_file_type:
        folder = "%s/" % FONTS_SUBFOLDER
        media_type = "font/collection"
    elif "xpgt" == clean_file_type:
        folder = "%s/" % MISC_SUBFOLDER
        media_type = "application/vnd.adobe-page-template+xml"
    elif "ncx" == clean_file_type:
        folder = ""
        media_type = "application/x-dtbncx+xml"
    else:
        logger.warning("Unknown file type: <%s>" % file_type)
    return folder, media_type


def get_book_info_from_google(isbn):
    api_request_url = "https://www.googleapis.com/books/v1/volumes?q=isbn:%s" % isbn.replace('-', '')
    logger.info("Calling Google Books API: <%s>" % api_request_url)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:66.0) Gecko/2010",
               "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
               "Accept-Language": "es-ES,es;q=0.8,en-US;q=0.5,en;q=0.3",
               "Accept-Encoding": "gzip, deflate, br",
               "DNT": "1",
               "Connection": "keep-alive",
               "Upgrade-Insecure-Requests": "1"}
    session = requests.session()
    session.headers.update(headers)
    response = session.get(api_request_url)
    book_info = None
    if response.status_code == 200:
        book_info_json = json.loads(response.text)
        if book_info_json['totalItems'] == 1:
            book_info = book_info_json['items'][0]['volumeInfo']
            if 'searchInfo' in book_info_json['items'][0]:
                if 'textSnippet' in book_info_json['items'][0]['searchInfo']:
                    book_info['textSnippet'] = book_info_json['items'][0]['searchInfo']['textSnippet']
    session.close()
    return book_info


def clean_isbn(isbn):
    identifier = isbn.replace('-', '')
    match = re.match(r"urn:isbn:([\d|-]+)", identifier)
    if match:
        identifier = match.group(1)
    return identifier


def count_entries_in_toc(toc, just_first_level=False):
    def count_tuples_in_entry(entry):
        return 1 + sum([count_tuples_in_entry(subentry) for subentry in entry.children])

    if just_first_level:
        return len(toc)
    else:
        return sum([count_tuples_in_entry(entry) for entry in toc])


def toc_reader(toc):
    for entry in toc:
        yield entry
        for child in toc_reader(entry.children):
            yield child
