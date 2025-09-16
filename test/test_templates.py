import json
import os
import re
import shutil
from publisher.book_info import BookInfo, SectionTree
from publisher.template_manager import *
from test.test_pipeline import read_file


class TestTemplateManager:

    @classmethod
    def setup_class(cls):
        print("Creating temporal directory OEBPS...")
        folder_path = r"./OEBPS"
        if os.path.exists(folder_path):
            shutil.rmtree(folder_path)
        os.mkdir(folder_path)
        os.mkdir(r"%s/Text" % folder_path)
        json_book_info = """{
           "metadata":{
              "title":"La verdad de la tribu",
              "language":"es-ES",
              "identifier":"9788499929330",
              "creator":"Ricardo Dudda",
              "source":"Penguin Random House Grupo Editorial, S.A.U.",
              "publisher":"Debate",
              "date":"Marzo 2019",
              "pages":40,
              "Sigil version": "0.9.10",
              "cover": "$cover",
               "size":581328,
               "token":"574fc5de-5f15-4ce7-a5bf-da26a3b7c744",
               "deadline":"82928728"
           },
           "files":[
              "Text/cover.xhtml",
              "Text/portadilla.xhtml",
              "Text/publirandom.xhtml",
              "Text/cap-1.xhtml",
              "Text/cap-2.xhtml",
              "Text/cap-3.xhtml",
              "Text/cap-4.xhtml",
              "Text/cap-5.xhtml",
              "Text/cap-6.xhtml",
              "Text/cap-7.xhtml",
              "Text/cap-8.xhtml",
              "Text/cap-9.xhtml",
              "Text/cap-10.xhtml",
              "Text/cap-11.xhtml",
              "Text/cap-12.xhtml",
              "Text/cap-13.xhtml",
              "Text/cap-14.xhtml",
              "Text/cap-15.xhtml",
              "Text/notas.xhtml",
              "Text/sinopsis.xhtml",
              "Text/bio.xhtml",
              "Text/copyright.xhtml",
              "Text/captacion.xhtml",
              "Text/content.xhtml",
              "Styles/coverstyle.css",
              "Styles/debate.css",
              "Styles/corporativa.css",
              "Styles/templatecubierta.css",
              "Images/penguin.jpg",
              "Images/cover.jpg",
              "Images/sello.jpg",
              "Images/captacionEbooks.jpg",
              "Images/Image_001.jpg",
              "Images/Image_002.jpg",
              "Images/Image_003.jpg",
              "Images/Image_004.jpg",
              "Images/Image_005.jpg"
           ],
           "toc":[
              {
                 "title":"La verdad de la tribu",
                 "src":"Text/portadilla.xhtml"
              },
              {
                 "title":"Introducción. Punkis y puritanos",
                 "src":"Text/cap-1.xhtml#toc_marker-2"
              },
              {
                 "title":"1. Crisis e incertidumbre",
                 "src":"Text/cap-2.xhtml#toc_marker-3"
              },
              {
                 "title":"2. La rebelión de los auténticos",
                 "src":"Text/cap-3.xhtml#toc_marker-4"
              },
              {
                 "title":"3. ¿Existe la corrección política? La tiranía de las etiquetas",
                 "src":"Text/cap-4.xhtml#toc_marker-5"
              },
              {
                 "title":"4. La cultura de la queja",
                 "src":"Text/cap-5.xhtml#toc_marker-6"
              },
              {
                 "title":"5. Yo sé lo que mejor te conviene. Psicología del políticamente correcto",
                 "src":"Text/cap-6.xhtml#toc_marker-7"
              },
              {
                 "title":"6. Cambiar el lenguaje para cambiar la realidad",
                 "src":"Text/cap-7.xhtml#toc_marker-8"
              },
              {
                 "title":"7. La libertad de expresión. Entre una derecha trol y una izquierda iliberal",
                 "src":"Text/cap-8.xhtml#toc_marker-9"
              },
              {
                 "title":"8. Bajo los adoquines, la corrección política",
                 "src":"Text/cap-9.xhtml#toc_marker-10"
              },
              {
                 "title":"9. La trampa de la identidad",
                 "src":"Text/cap-10.xhtml#toc_marker-11"
              },
              {
                 "title":"10. La conspiración de todo lo que no me gusta",
                 "src":"Text/cap-11.xhtml#toc_marker-12"
              },
              {
                 "title":"11. Instrucciones para ser disidente",
                 "src":"Text/cap-12.xhtml#toc_marker-13"
              },
              {
                 "title":"12. Los conservadores contra la ideología",
                 "src":"Text/cap-13.xhtml#toc_marker-14"
              },
              {
                 "title":"13. Ante todo, no hagas daño. Una defensa parcial de la corrección política",
                 "src":"Text/cap-14.xhtml#toc_marker-15"
              },
              {
                 "title":"Agradecimientos",
                 "src":"Text/cap-15.xhtml#toc_marker-16"
              },
              {
                 "title":"Notas",
                 "src":"Text/notas.xhtml#toc_marker-17"
              },
              {
                 "title":"Sobre este libro",
                 "src":"Text/sinopsis.xhtml"
              },
              {
                 "title":"Sobre el autor",
                 "src":"Text/bio.xhtml"
              },
              {
                 "title":"Créditos",
                 "src":"Text/copyright.xhtml"
              }
           ]
        }   
            """
        book_info_dict = json.loads(json_book_info)
        metadata = book_info_dict["metadata"]
        list_of_files = book_info_dict["files"]
        list_of_files3 = book_info_dict["files"].copy()
        if "toc.ncx" in list_of_files3:
            list_of_files3.remove("toc.ncx")
        print(list_of_files3)
        toc = [SectionTree(x["title"], x["src"]) for x in book_info_dict["toc"]]
        book_info = BookInfo(metadata, folder_path, toc, list_of_files)
        cls.manager = TemplateManager("../Templates", ".", book_info)
        book_info3 = BookInfo(metadata, folder_path, toc, list_of_files3, fixed_format=True)
        print(book_info3.files)
        cls.manager3 = TemplateManager("../Templates", ".", book_info3)

    @classmethod
    def teardown_class(cls):
        print("Removing temporal directory OEBPS...")
        shutil.rmtree('./OEBPS')

    def test_template_generation_ncx(self):
        relative_path = "OEBPS/toc.ncx"
        self.manager.generate_content(relative_path)
        file_content = read_file(relative_path)
        file_content = re.sub(r"(urn:uuid:[^\"]+)", '', file_content)
        expected_content = read_file('../cases/toc.ncx')
        expected_content = re.sub(r"(urn:uuid:[^\"]+)", '', expected_content)
        assert file_content == expected_content

    def test_template_generation_opf(self):
        relative_path = "OEBPS/content.opf"
        self.manager.generate_content(relative_path)
        file_content = read_file(relative_path)
        file_content = re.sub(r"(urn:uuid:[^<]+)", '', file_content)
        file_content = re.sub(r"(opf:event=\"modification\">)(\d{4}-\d{2}-\d{2})</dc:date>", '\1', file_content)
        expected_content = read_file('../cases/content.opf')
        expected_content = re.sub(r"(urn:uuid:[^<]+)", '', expected_content)
        expected_content = re.sub(r"(opf:event=\"modification\">)(\d{4}-\d{2}-\d{2})</dc:date>", '\1', expected_content)
        assert file_content == expected_content

    def test_template_generation_opf_3_0(self):
        relative_path = "OEBPS/content.opf"
        self.manager3.generate_content(relative_path)
        file_content = read_file(relative_path)
        file_content = re.sub(r"(urn:uuid:[^<]+)", '', file_content)
        file_content = re.sub(r"(opf:event=\"modification\">)(\d{4}-\d{2}-\d{2})</dc:date>", '\1', file_content)
        expected_content = read_file('../cases/content.opf_3_0')
        expected_content = re.sub(r"(urn:uuid:[^<]+)", '', expected_content)
        expected_content = re.sub(r"(opf:event=\"modification\">)(\d{4}-\d{2}-\d{2})</dc:date>", '\1', expected_content)
        assert file_content == expected_content

    def test_navigation_page_3_0(self):
        relative_path = "OEBPS/Text/%s" % NAVIGATION_FILE
        self.manager3.generate_content(relative_path)
        file_content = read_file(relative_path)
        expected_content = read_file('../cases/nav.xhtml_3_0.html')
        assert file_content == expected_content
