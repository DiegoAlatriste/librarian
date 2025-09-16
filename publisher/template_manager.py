from string import Template
from publisher.base_logger import logger
from publisher.settings import NAVIGATION_FILE


class TemplateManager(object):

    def __init__(self, template, output, info):
        self.template_folder = template
        self.output_folder = output
        self.book_info = info

    def apply_templates(self):
        if not self.book_info.fixed_format:
            self.generate_content(r"OEBPS\toc.ncx")
        else:
            self.generate_content(r"OEBPS\Text\%s" % NAVIGATION_FILE)
        self.generate_content(r"OEBPS\content.opf")

    def generate_content(self, template_relative_path):
        suffix = "_3_0" if self.book_info.fixed_format else ""
        template_path = r"%s\%s.template%s" % (self.template_folder, template_relative_path, suffix)
        dst_path = r"%s\%s" % (self.output_folder, template_relative_path)
        template_content = read_template(template_path)
        content = self.substitute(template_content)
        save_content(dst_path, content)
        logger.info("Saving generated file in <%s>" % dst_path)

    def substitute(self, content):
        return Template(content).safe_substitute(self.book_info.convert_to_dict())


def read_template(template_path):
    # template_content = ""
    with open(template_path, 'r', encoding="utf-8") as f:
        template_content = f.read()
    return template_content


def save_content(file_path, content):
    with open(file_path, 'w', encoding="utf-8") as f:
        f.write(content)
