import base64
from bs4 import BeautifulSoup as bs
from publisher.settings import REGEX_ALLOWED_FOR_INDEX_GENERATOR, REGEX_INDEX_GENERATOR_P
from publisher.pipeline import Pipeline
from publisher.utils import *


"""
1*. Add headers
    <?xml version="1.0" encoding="utf-8"?>
    <!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
2.* Remove style from html tag
    style="height: 627px; position: relative; margin: 0px; padding: 0px; column-gap: 100px;
           font-size: 100%; min-height: 627px; max-height: 627px; border: 0px none; width: 700px;
           columns: 700px auto; column-fill: auto; left: 0px; top: 0px;"
3.* Remove base from head
    <base href="https://nubereader.odilotk.es/nubereader/component/OEBPS/cover.xhtml">
4.* Remove script from head
    <script type="text/javascript">
    (function c(){navigator.epubReadingSystem=window.parent.navigator.epubReadingSystem})()</script>
5.? Remove style from head?
6.* Remove style attribute from body: style="position: relative; margin: 0px; padding: 0px;"
7.* Replace path in css and img tags to ../Styles and ../Images respectively
8.* Remove tailing html code from source
    <div dir="ltr" class="resize-sensor"
         style="position: absolute; inset: -10px 0px 0px -10px; overflow: hidden; z-index: -1;
         visibility: hidden;">
         <div class="resize-sensor-expand" style="position: absolute; left: -10px; top: -10px;
              right: 0; bottom: 0; overflow: hidden; z-index: -1; visibility: hidden;">
            <div style="position: absolute; left: 0px; top: 0px; transition: all 0s ease 0s;
            width: 100000px; height: 100000px;" class="resize-sensor-inner">
            </div>
        </div>
        <div class="resize-sensor-shrink" style="position: absolute; left: -10px; top: -10px;
             right: 0; bottom: 0; overflow: hidden; z-index: -1; visibility: hidden;">
             <div style="position: absolute; left: 0; top: 0; transition: 0s; width: 200%;
                  height: 200%" class="resize-sensor-inner">
             </div>
        </div>
    </div>
9.* Replace link path in notes
10. Replace link path in anchors
11. Check notes. They should be:
    <a class="footnote-link" href="../Text/notas.xhtml#footnote-2-331-1"
       id="footnote-2-331-1-backlink" data-original-font-size="16" data-original-line-height="24"
       style="font-size: 16px; line-height: 24px;">[1]</a>
    wrong format:
    <span id="footnote-000-backlink" data-original-font-size="15" data-original-line-height="21"
          style="font-size: 15px; line-height: 21px;">
        <a class="_idFootnoteLink _idGenColorInherit"
           href="../Text/T-9788449335686_NOTAS_CAST.xhtml#footnote-000" data-original-font-size="12"
           data-original-line-height="12" style="font-size: 12px; line-height: 12px;">1</a>
    </span>
"""


class Transformer(object):

    def __init__(self, options):
        self.options = options

    def transform(self, input_content):
        pass


class AddHeaders(Transformer):

    def transform(self, html):
        output = '<?xml version="1.0" encoding="utf-8"?>\n'
        output += '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">\n'
        output += html
        return output


class RemoveElement(Transformer):

    def transform(self, html):
        tag = self.options['tag']
        regex_simple = r"<%s.*?>" % tag
        regex_compound = r"<%s.*?</%s>" % (tag, tag)
        html = re.sub(regex_compound, '', html)
        html = re.sub(regex_simple, '', html)
        return html


class RemoveElementMultiLine(Transformer):

    def transform(self, html):
        tag = self.options['tag']
        regex_compound = r"<%s[^<]*?</%s>" % (tag, tag)
        html = re.sub(regex_compound, '', html, re.MULTILINE)
        return html


class RemoveAttributeFromElement(Transformer):

    def transform(self, html):
        tag = self.options['tag']
        attribute = self.options['attribute']
        regex = r"(<%s.*?)(%s=\".*?\")(.*?>)" % (tag, attribute)
        html = re.sub(regex, r'\1\3', html)
        return html


class ChangePath(Transformer):
    def get_resource_url(self, matching):
        resources = self.options['resource_dict']
        resource_uuid = matching.group(2)
        if resource_uuid in resources:
            return '%s"../%s"%s' % (matching.group(1), resources[resource_uuid], matching.group(3))
        else:
            logger.info("UUID <%s> not found in resource dict <%s>" % (resource_uuid, resources))
            return resource_uuid

    def transform(self, html):
        tag = self.options['tag']
        attribute = self.options['attribute']
        reader_url = self.options['reader_url']
        regex = r"(<%s.*?%s=)\"blob:%s/(.*?)\"(.*?>)" % (tag, attribute, reader_url)
        html = re.sub(regex, self.get_resource_url, html)
        return html


class FixPath(Transformer):

    def transform(self, html):
        tag = self.options['tag']
        attribute = self.options['attribute']
        folder = self.options['folder']
        regex = r"(<%s.*?)%s=\"(?:.*?)+([^/\">]+)\"(.*?>)" % (tag, attribute)
        html = re.sub(regex, r'\1%s="../%s/\2"\3' % (attribute, folder), html)
        return html


class RemoveSelections(Transformer):

    def transform(self, html):
        regex = r"<div\sdir=\"ltr\".*</div>"
        return re.sub(regex, '', html)


class ChangeNotes(Transformer):

    def replace_func(self, matching):
        folder = self.options['folder']
        if matching.group(2).startswith('#'):
            return "%s%s%s%s" % (matching.group(1), matching.group(2), matching.group(3), matching.group(4))
        else:
            return "%s../%s/%s%s%s" % (matching.group(1), folder, matching.group(2),
                                       matching.group(3), matching.group(4))

    def transform(self, html):
        regex = r"(<a.*?ootnote.*?href=\")(?:/.*?)+?/([^/]*?\")(.*?>)(.*?</a>)"
        html = re.sub(regex, self.replace_func, html)
        return html


class ReformatCode(Transformer):

    def transform(self, html):
        return bs(html, features="lxml").prettify()


class ChangeLinks(Transformer):

    def transform(self, html):
        folder = self.options['folder']
        regex = r"(<a.*?href=\")(?:/.*?)+?/([^/]*?\")(.*?>)([\w\W].*?</a>)"
        html = re.sub(regex, r'\1../%s/\2\3\4' % folder, html)
        return html


class RemoveElementByAttribute(Transformer):

    def transform(self, html):
        tag = self.options['tag']
        attribute = self.options['attribute']
        value = re.escape(self.options['value'])
        matching = re.escape(self.options['match']) if 'match' in self.options else 'exact'
        regex_simple = r"<%s.*?%s=['|\"]%s.*?>" if matching == "start" else r"<%s.*?%s=['|\"]%s['|\"].*?>"
        regex_simple = regex_simple % (tag, attribute, value)
        regex_compound = r"<%s.*?%s=['|\"]%s.*?</%s>" if matching == "start" \
            else r"<%s.*?%s=['|\"]%s['|\"].*?</%s>"
        regex_compound = regex_compound % (tag, attribute, value, tag)
        html = re.sub(regex_compound, '', html)
        html = re.sub(regex_simple, '', html)
        return html


class StoreBase64FileAndChangePath(Transformer):

    def store_and_replace(self, matching):
        mime_type = matching.group(2)
        str_base64 = matching.group(3)
        mime_type_parts = mime_type.split('/')
        file_type = mime_type_parts[0].lower()
        extension = mime_type_parts[1].lower()
        if file_type == 'image' and extension in ['png', 'jpg', 'jpeg']:
            destination_path = r"%s\%s\%s.%s" % (self.options['folder'],
                                                 self.options['subfolder'],
                                                 generate_id(),
                                                 extension)
            save_base64_as_bin(str_base64, destination_path)
            logger.info("Resource in base64 stored in <%s>" % destination_path)
            return "<%s%ssrc=\"/%s/%s\"%s>" % (self.options['tag'],
                                               matching.group(1),
                                               self.options['subfolder'],
                                               os.path.basename(destination_path),
                                               matching.group(4))
        else:
            logger.info("Mime type unknown: <%s>" % mime_type)
            raise TypeError("Mime type unknown: %s" % mime_type)

    def transform(self, html):
        attribute = self.options['tag']
        regex = r"<%s(.*?)src=[\"|']data:(.*?);base64,(.*)[\"|']([^>]*?)>" % attribute
        html = re.sub(regex, self.store_and_replace, html)
        return html


class AddNewLines(Transformer):

    def transform(self, html):
        regular_expression = self.options['regex']
        regex = r"%s" % regular_expression
        html = re.sub(regex, r'\n\1\n', html)
        return html


class ChangeElementContent(Transformer):

    def transform(self, html):
        tag = self.options['tag']
        new_content = self.options['content']
        just_empty = self.options['just_empty']
        if just_empty:
            regex_find = r"<%s.*?>(.*?)</%s>" % (tag, tag)
            matches = re.match(regex_find, html)
            if matches:
                if matches.group(1).strip() != "":
                    return html
        regex_replace = r"<%s(.*?)>.*?</%s>" % (tag, tag)
        return re.sub(regex_replace, r"<%s\1>%s</%s>" % (tag, new_content, tag), html)


class ReplaceStyles(Transformer):

    def transform(self, html):
        styles = self.options['styles']
        styles_html = "\n\t".join(['<link href="../Styles/%s" rel="stylesheet" />' % style
                                   for style in styles])
        regex = r"(?:<link.*?href=\"blob:(.*?)\".*?>)+"
        html = re.sub(regex, styles_html, html)
        return html


class Cleaner(object):

    def __init__(self, resource_folder=None, just_paths=False, fix_title=None, fixed_format=False):
        # reformat_code = ReformatCode(None)
        if just_paths:
            self.pipeline = Pipeline([AddHeaders(None),
                                      StoreBase64FileAndChangePath({'tag': 'img',
                                                                    'folder': resource_folder,
                                                                    'subfolder': 'Images'}),
                                      AddNewLines({'regex': r'(<div\s+id=\"ImageContainer.*?</div>)'}),
                                      ChangePath({'tag': 'link', 'attribute': 'href', 'folder': 'Styles'}),
                                      ChangePath({'tag': 'img', 'attribute': 'src', 'folder': 'Images'}),
                                      ChangePath({'tag': 'image', 'attribute': 'href', 'folder': 'Images'}),
                                      ChangeNotes({'folder': 'Text'}),
                                      ChangeLinks({'folder': 'Text'})])
        else:
            # style_fixer = ReplaceStyles({'styles': styles}) if styles else \
            #     ChangePath({'tag': 'link', 'attribute': 'href',
            #                 'reader_url': reader_url, 'resource_dict': resource_dict})
            filters = [AddHeaders(None), RemoveElement({'tag': 'base'}), RemoveElement({'tag': 'script'})]
            if not fixed_format:
                filters.append(RemoveElement({'tag': 'meta'}))
            filters.append(RemoveElement({'tag': 'anchor-observer'}))
            filters.append(RemoveElementMultiLine({'tag': 'style'}))
            filters.append(RemoveElementByAttribute({'tag': 'link', 'attribute': 'href',
                                                     'value': 'blob', 'match': 'start'}))
            filters.append(RemoveAttributeFromElement({'tag': 'html', 'attribute': 'style'}))
            filters.append(RemoveAttributeFromElement({'tag': 'html', 'attribute': 'oncopy'}))
            if not fixed_format:
                filters.append(RemoveAttributeFromElement({'tag': 'body', 'attribute': 'style'}))
            filters.append(RemoveAttributeFromElement({'tag': 'img',
                                                       'attribute': 'data-colibrio-image-src'}))
            filters.append(RemoveAttributeFromElement({'tag': 'a',
                                                       'attribute': 'data-colibrio-anchor-target'}))
            filters.append(StoreBase64FileAndChangePath({'tag': 'img', 'folder': resource_folder,
                                                         'subfolder': 'Images'}))
            filters.append(FixPath({'tag': 'link', 'attribute': 'href', 'folder': 'Styles'}))
            filters.append(FixPath({'tag': 'img', 'attribute': 'src', 'folder': 'Images'}))
            filters.append(RemoveSelections(None))
            filters.append(ChangeNotes({'folder': 'Text'}))
            filters.append(ChangeLinks({'folder': 'Text'}))
            filters.append(ChangeElementContent({'tag': 'title', 'content': fix_title, 'just_empty': True}))
            filters.append(RemoveElementByAttribute({'tag': 'link', 'attribute': 'type',
                                                     'value': 'application/vnd.adobe-page-template+xml'}))
            self.pipeline = Pipeline(filters)

    def clean(self, input_content):
        return self.pipeline.transform(input_content)


def save_base64_as_bin(str_base64, file_path):
    with open(file_path, "wb") as file_handler:
        file_handler.write(base64.b64decode(str_base64))


def generate_id():
    return uuid.uuid4().hex


@timeit
def generate_index(index_file_path, style_list, regex_key=REGEX_INDEX_GENERATOR_P, start_index_from=1):
    # book_folder = "D:\\Libros\\ePub\\MCKAY, Sinclair - Dresde\\Text"
    # pages = range(41, 47)
    # html_file = "doc-%d.%s"
    # print("Book text content folder : %s\n" % book_folder)
    # for page in pages:
    #     file_name = html_file % (page, DEFAULT_TEXT_FILE_EXTENSION)
    #     print("Original page: %s.raw" % file_name)
    #     input_file = "%s\\%s.raw" % (book_folder, file_name)
    #     with open(input_file, "r", encoding="utf-8") as content_file:
    #         html = content_file.read()
    #
    #     prettify_code = Cleaner(resource_folder=book_folder).clean(html)
    #     output_file = "%s\\%s" % (book_folder, file_name)
    #     with open(output_file, "w", encoding="utf-8") as f:
    #         f.write(prettify_code)
    #     print("Prettify page: %s\n" % file_name)
    if regex_key in REGEX_ALLOWED_FOR_INDEX_GENERATOR:
        # regex = r"<p\sclass=\"indi-(.*?)-p\"><a\shref=\"(?:\.\./Text/)?(.*?)\".*?>(.*?)<\/a>"
        regex = rf"<{regex_key}(?:\sclass=\"(.*?)\")?>\s*.*?<a.*?href=\"(?:\.\./Text/)?(.*?)\".*?>(?:<b>)?(.*?)(?:</b>)?<\/a>"
        descriptor = ""
        with open(index_file_path, "r", encoding="utf-8") as content_file:
            html = content_file.read()
            ncx = """
            <navPoint id="navPoint-%COUNTER%" playOrder="%COUNTER%">
              <navLabel>
                <text>%TEXT%</text>
              </navLabel>
              <content src="Text/%HREF%"/>
            """
            end_ncx_entry = "    </navPoint>"
            counter = start_index_from
            last_level = -1
            for match in re.finditer(regex, html, re.MULTILINE):
                found = False
                for style_level in range(len(style_list)):
                    if match.group(1) in style_list[style_level]:
                        level = style_level
                        found = True
                if not found:
                    continue
                # level = 1 if match.group(1) == 'index-indent' else 0
                if level == last_level or level < last_level:
                    descriptor += end_ncx_entry
                    for i in range(0, last_level - level):
                        descriptor += end_ncx_entry
                href = match.group(2)
                text = clean_html_tag_from_text(match.group(3))
                element = ncx.replace("%COUNTER%", str(counter)).replace("%TEXT%", text).replace("%HREF%",
                                                                                                 href)
                descriptor += element
                counter += 1
                last_level = level
            descriptor += end_ncx_entry
        # print(descriptor)
        soup = bs("<root>%s</root>" % descriptor, "xml")
        logger.info(soup.prettify())


if __name__ == '__main__':
    index_file = r"<YOUR_TOC_XHTML_FILE_PATH>"
    style_list_asc_order = [[None, "txt-sanfr", "index-p", "txt-sanfr-1em-cpmas", "toc-1-level",
                             "sgc-toc-level-1", "IndiParte", "indice-sin-margen", "indi-parte-p", "indice1",
                             "indice2"],
                            ["txt-sanfr-1em", "index-indent", "txt-sanfr-2em-cpmas", "toc-2-level",
                             "sgc-toc-level-2", "indentleft", "indice-1", "indi-capit2-p"],
                            ["txt-sanfr-3em-cpmas", "indentleft2"]]
    generate_index(index_file, style_list_asc_order, regex_key=REGEX_INDEX_GENERATOR_P, start_index_from=1)
