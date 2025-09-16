import glob
import os
from os import walk
import re
from shutil import copyfile, rmtree
import zipfile
from publisher.base_logger import logger
from publisher.book_info import BookInfo
from publisher.settings import CSS_SUBFOLDER, IMAGES_SUBFOLDER, HTML_SUBFOLDER, MISC_SUBFOLDER, FONTS_SUBFOLDER
from publisher.template_manager import TemplateManager
from publisher.utils import count_matching_files_in_folder, timeit


class EpubGenerator(object):

    def __init__(self, template, output, book, info, file_name=None):
        self.template_folder = template
        self.output_folder = output
        self.book_folder = book
        self.book_info = info
        html_folders = glob.glob("%s*" % HTML_SUBFOLDER, root_dir=self.book_folder)
        self.folders = [IMAGES_SUBFOLDER, CSS_SUBFOLDER] + html_folders
        if file_name:
            self.file_name = file_name
        else:
            year = self.get_year_from_publication_date()
            publisher = self.book_info.publisher
            self.file_name = "%s [%s %s].epub" % (self.book_folder.split('\\')[-1], publisher, year)
            self.file_name = self.file_name.replace('|', '&')

    def write_book(self):
        self.create_folder()
        self.copy_fixed_files()
        self.copy_downloaded_files()
        self.apply_templates()
        self.zip()

    def create_folder(self):
        if count_matching_files_in_folder(r"%s\%s" % (self.book_folder, MISC_SUBFOLDER), "*.xpgt") > 0:
            self.folders.append(MISC_SUBFOLDER)
        if count_matching_files_in_folder(r"%s\%s" % (self.book_folder, FONTS_SUBFOLDER), "*.*") > 0:
            self.folders.append(FONTS_SUBFOLDER)
        if not os.path.exists(self.output_folder):
            os.makedirs(self.output_folder)
            os.makedirs("%s\\META-INF" % self.output_folder)
            os.makedirs("%s\\OEBPS" % self.output_folder)
            for folder in self.folders:
                os.makedirs(r"%s\OEBPS\%s" % (self.output_folder, folder))
            logger.info("Output folder created at <%s>" % self.output_folder)
        else:
            logger.info("Output folder already exists: <%s>" % self.output_folder)

    def copy_fixed_files(self):
        """
        mimetype: from template_folder
        calibre_bookmarks.txt: from template_folder/META_INF
        com.apple.ibooks.display-options.xml: from template_folder/META_INF
        container.xml: from template_folder/META_INF
        """
        files = ['mimetype', 'META-INF\\calibre_bookmarks.txt',
                 'META-INF\\com.apple.ibooks.display-options.xml', 'META-INF\\container.xml']
        logger.info("Copying fixed files")
        for file in files:
            src = "%s\\%s" % (self.template_folder, file)
            dst = "%s\\%s" % (self.output_folder, file)
            logger.debug("\tCopying file from <%s> to <%s>" % (src, dst))
            copyfile(src, dst)

    def copy_downloaded_files(self):
        for folder in self.folders:
            logger.info("Copying files from <%s>" % folder)
            for (dir_path, _, file_names) in walk("%s\\%s" % (self.book_folder, folder)):
                for filename in file_names:
                    if not filename.endswith('.raw'):
                        src = "%s\\%s" % (dir_path, filename)
                        dst = "%s\\OEBPS\\%s\\%s" % (self.output_folder, folder, filename)
                        logger.debug("\tCopying file from <%s> to <%s>" % (src, dst))
                        copyfile(src, dst)

    def apply_templates(self):
        manager = TemplateManager(self.template_folder, self.output_folder, self.book_info)
        manager.apply_templates()

    def zip(self):
        dst = "%s\\%s" % (self.book_folder, self.file_name)
        zip_file = zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED)
        for root, dirs, files in os.walk(self.output_folder):
            for file in files:
                file_path = os.path.join(root, file)
                zip_file.write(file_path, file_path.replace(self.output_folder, '.'))
        zip_file.close()
        logger.info("Zip file generated")

    def clean(self):
        logger.info("Removing the output folder and its content: <%s>" % self.output_folder)
        rmtree(self.output_folder, ignore_errors=True)

    def get_year_from_publication_date(self):
        if self.book_info:
            matches = re.search(r"(\d{4})", self.book_info.publication_date)
            if matches:
                return matches.group(1)
            else:
                return self.book_info.publication_date.split(' ')[-1]
        else:
            return "MISSING"


@timeit
def generate_epub(book_folder,
                  template_folder=r"D:\Libros\ePub\Templates",
                  output_folder=r"D:\Libros\ePub\92ddfc38-73f4-11e9-b8e8-b8ac6f0c4454"):
    book_info = BookInfo(None, None, None)  # TODO: Fix it
    generator = EpubGenerator(template_folder, output_folder, book_folder, book_info)
    # generator.write_book()
    generator.clean()


if __name__ == '__main__':
    generate_epub(r"<EBOOK_GENERATED_FOLDER>")
