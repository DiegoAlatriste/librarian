import ast
import json
import urllib
from collections import Counter
from collections.abc import Iterable
from datetime import datetime
from email.mime.text import MIMEText
import filecmp
from functools import wraps
import glob
import humanfriendly as hf
import iso8601
import locale
import magic
import mutagen
import mutagen.mp4
import ntpath
import pathlib
from PIL import Image, ImageDraw, ImageFont, ImageOps
# from PIL.Image import Resampling
from pypdf import PdfReader, PdfWriter, PdfMerger
import os
import re
import shutil
import smtplib
import ezgmail
import sys
import time
from urllib import parse
import uuid
import zipfile
from publisher.base_logger import logger
from publisher.settings import CSS_SUBFOLDER, RENAMED_CSS_PREFIX, RENAMED_IMAGE_PREFIX, PLAIN_MIME_TYPE, \
    CSS_MIME_TYPE, MAX_FILE_PATH_ALLOWED, ALBUM_TAG, AUTHOR_TAG, TRACK_NAME_TAG, TRACK_NUMBER_TAG, COVER_TAG, \
    PNG_FORMAT, STORE_FOLDER, ROOT_SUBFOLDER, STATE_FILE, SENDER_EMAIL, RECIPIENT_EMAIL, \
    SMTP_SERVER, SMTP_PORT, SMTP_USERNAME


def timeit(func):
    @wraps(func)
    def timeit_wrapper(*args, **kwargs):
        start_time = time.perf_counter()
        result = func(*args, **kwargs)
        end_time = time.perf_counter()
        total_time = end_time - start_time
        logger.info(f'Function <{func.__name__}> with args={args} and kwargs={kwargs} took '
                    f'{total_time:.4f} seconds')
        return result
    return timeit_wrapper


def get_file_name_and_uri_from_content(html):
    matches = re.search(r'<base\shref=\"(.*?)\"', html)
    if matches and len(matches.groups()) == 1:
        return get_file_name_from_url(matches.group(1)), matches.group(1)
    return generate_random_urn(), None


def generate_random_urn():
    return uuid.uuid1().urn


def get_file_name_from_url(uri):
    return parse.unquote(uri.split('/')[-1])


def clean_url(url):
    return re.sub(r"/\w*/\.\.", '', url)


def get_protocol_from_uri(uri):
    return uri.split(':')[0].lower()


def shorten_string(literal, limit=75):
    if len(literal) > 75:
        return literal[:literal[:limit].rfind(' ')]
    else:
        return literal


def download_resource(uri, session):
    resource_url = clean_url(uri)
    response = session.get(resource_url, stream=True)
    if response.status_code == 200:
        return response.content
    else:
        logger.warning("Response for <download_resource>: {code: %s, content: %s}" % (response.status_code,
                                                                                      response.content))
        logger.debug("Headers sent to the server: <%s>" % response.request.headers)
        logger.debug("Headers received from the server: <%s>" % response.headers)
        if ROOT_SUBFOLDER not in resource_url:
            # Retry using the standard root subfolder
            prefix = "/".join(resource_url.split('/')[:-2])
            suffix = "/".join(resource_url.split('/')[-2:])
            new_resource_url = "%s/%s/%s" % (prefix, ROOT_SUBFOLDER, suffix)
            logger.info("Retrying <download_resource> with a fix url: <%s>" % new_resource_url)
            return download_resource(new_resource_url, session)
    return None


def unzip_file_in_folder(file_path, folder_path):
    with zipfile.ZipFile(file_path, 'r') as zip_ref:
        zip_ref.extractall(folder_path)


def copy_files_from_folder_to_folder(source_folder, destination_folder):
    file_names = os.listdir(source_folder)

    for file_name in file_names:
        copy_file_to_folder(os.path.join(source_folder, file_name), destination_folder)


def copy_file_to_folder(file_path, destination_folder):
    shutil.copy(file_path, destination_folder)


def scan_subfolder_in_folder(root_folder, folder_name):
    sub_folders = list(filter(lambda x: x.is_dir(), os.scandir(root_folder)))
    for sub_folder in list(sub_folders):
        sub_folders.extend(scan_subfolder_in_folder(sub_folder.path, folder_name))
    return filter(lambda x: x.name == folder_name, sub_folders)


def get_matching_subfolders_path_in_folder(folder, matching_name):
    matching_subfolders = scan_subfolder_in_folder(folder, matching_name)
    return [f.path for f in matching_subfolders]


def get_mime_type_from_file_headers(file_path):
    with open(file_path, 'rb') as reader:
        buffer = reader.read()
    return get_mime_type_from_bytes(buffer)


def get_mime_type_from_bytes(file_bytes):
    mime_type = magic.from_buffer(file_bytes, mime=True)
    if PLAIN_MIME_TYPE == mime_type:
        mime_type = CSS_MIME_TYPE
    return mime_type


def are_files_content_equal(file_path_1, file_path_2):
    return filecmp.cmp(file_path_1, file_path_2)


def find_file_in_folder_by_content(file_path, folder):
    files_in_folder = ["%s\\%s" % (path, f) for (path, _, files) in os.walk(folder) for f in files]
    files_in_folder.remove(file_path)
    for file in files_in_folder:
        if are_files_content_equal(file, file_path):
            return "%s\\%s" % (folder, ntpath.basename(file))
    return None


def check_if_stored_resource_exists(file_path):
    # Check if file already exists by its content
    folder_path = os.path.dirname(file_path)
    folder = os.path.basename(folder_path)
    file_name = os.path.basename(file_path)
    matched_file = find_file_in_folder_by_content(file_path, folder_path)
    if not matched_file:
        logger.info("File <%s> doesn't exist in folder <%s>" % (file_name, folder))
        if '.' not in file_name:
            new_file_name = generate_new_file_name(file_path)
            rename_file(file_path, new_file_name)
            logger.info("Renaming file <%s> to <%s>" % (file_name, new_file_name))
            return False, new_file_name
        else:
            logger.info("Keeping its name")
            return False, file_name
    else:
        logger.info("File <%s> content already exists in folder <%s>. Deleting..." % (file_name,
                                                                                      matched_file))
        os.remove(file_path)
        return True, matched_file


def generate_new_file_name(file_path):
    folder_path = os.path.dirname(file_path)
    folder_name = os.path.basename(folder_path)
    mime_type = get_mime_type_from_file_headers(file_path)
    extension = mime_type.split('/')[1]
    template = RENAMED_CSS_PREFIX if folder_name == CSS_SUBFOLDER else RENAMED_IMAGE_PREFIX
    counter = count_matching_files_in_folder(folder_path, "%s*" % template)
    return "%s_%s.%s" % (template, counter+1, extension)


def count_matching_files_in_folder(folder_path, template):
    matching_files = glob.glob('%s\\%s' % (folder_path, template))
    return len(matching_files)


def find_matching_files_in_folder_and_subfolders(folder_path, template):
    return [path.as_posix() for path in pathlib.Path(folder_path).rglob(template)]


def rename_file(file_path, new_name):
    new_file_path = "%s\\%s" % (os.path.dirname(file_path), new_name)
    os.rename(file_path, new_file_path)


def reformat_special_characters_text(text):
    return text.strip().replace(':', '').replace('?', '').replace('¿', '').replace('\n', '').replace('"', '')\
        .replace('*', '_x_').replace('<', '').replace('>', '').replace('|', '') \
        .replace('\\', '').replace('/', '').replace('&', '_and_').replace('«', '').replace('«', '»') \
        .replace('...', '')


def flatten(lis):
    return flatten(lis[0]) + (flatten(lis[1:]) if len(lis) > 1 else []) if type(lis) is list else [lis]


def count_different_values_in_list(lis):
    return len(Counter(lis).keys())


def get_keys_in_dict_matching_value(dictionary, value):
    return [k for k, v in dictionary.items() if v == value]


def get_single_match_in_dict_by_value(dictionary, value, parent):
    matches = get_keys_in_dict_matching_value(dictionary, (value, parent))
    return matches[0] if len(matches) == 1 else None


def __flatten_all_levels_of_list__(lis):
    for item in lis:
        if isinstance(item, Iterable) and not isinstance(item, str):
            for x in __flatten_all_levels_of_list__(item):
                yield x
        else:
            yield item


def flatten_list(input_list):
    return list(__flatten_all_levels_of_list__(input_list))


def cut_file_name_if_required(root, sub_folder, file_name):
    destination_path = "%s\\%s\\%s" % (root, sub_folder, file_name)
    filename_parts = file_name.split('.')
    name = '.'.join(filename_parts[:-1])
    extension = filename_parts[-1]
    if len(destination_path) > MAX_FILE_PATH_ALLOWED:
        number_of_characters_to_remove = len(destination_path) - MAX_FILE_PATH_ALLOWED
        name = name[:-number_of_characters_to_remove]
    return "%s.%s" % (name, extension)


def check_file_name_validity(root, sub_folder, file_name):
    new_name = cut_file_name_if_required(root, sub_folder, file_name)
    return new_name


def resize_image(image_file_path, resize_factor=0.3, filter_type=Image.HAMMING, remove_backup=False):
    image_file = os.path.basename(image_file_path)
    folder_path = os.path.dirname(image_file_path)
    logger.info("Resizing image <%s>..." % image_file)

    logger.info("Initial size: <%s>" % hf.format_size(os.stat(image_file_path).st_size, binary=False))
    image_extension = image_file.split('.')[-1]
    image_name = image_file.split('.%s' % image_extension)[0]

    in_cover_file_path = r"%s\%s_backup.%s" % (folder_path, image_name, image_extension)
    out_cover_file_path = image_file_path
    os.rename(image_file_path, in_cover_file_path)

    picture = Image.open(in_cover_file_path)
    if image_extension == "png":
        picture = picture.convert('RGB')
    picture_resized = ImageOps.scale(picture, resize_factor, filter_type)
    if image_extension == "png":
        out_cover_file_path = "%s\\%s.jpg" % (folder_path, image_name)
        picture_resized.save(out_cover_file_path, "jpeg")
    else:
        picture_resized.save(out_cover_file_path)
    if remove_backup:
        os.remove(in_cover_file_path)

    # in_cover = imread(in_cover_file_path)
    # in_h, in_w, in_c = in_cover.shape
    # out_h = round(resize_factor*in_h)
    # out_w = round(resize_factor*in_w)
    # cover_resized = resize(in_cover, (out_h, out_w, in_c))
    # #imsave(out_cover_file_path, img_as_ubyte(cover_resized))
    # imsave(out_cover_file_path, (cover_resized * 255).astype(np.uint8))

    logger.info("Final size:   <%s>" % hf.format_size(os.stat(out_cover_file_path).st_size, binary=False))
    return out_cover_file_path


@timeit
def resize_images_in_folder(folder_path, resize_factor=0.3, size_limit=-1,
                            extensions=('jpeg', 'jpg', 'png', 'gif')):
    for extension in extensions:
        for image in find_matching_files_in_folder_and_subfolders(folder_path, "*.%s" % extension):
            file_size = float(os.stat(image).st_size / 1024)
            if size_limit <= 0 or file_size >= size_limit:
                resize_image(image, resize_factor)
            else:
                logger.info("Image <%s> is not big enough <%.2f> to be resized" % (os.path.basename(image),
                                                                                   file_size))


@timeit
def undo_resize_images_in_folder(folder_path):
    for image in find_matching_files_in_folder_and_subfolders(folder_path, "*_backup.*"):
        image_file = os.path.basename(image)
        image_extension = image_file.split('.')[-1]
        folder_path = os.path.dirname(image)
        old_image_name = image_file.replace('_backup', '')
        image_file_path = "%s\\%s" % (folder_path, old_image_name)
        if os.path.exists(image_file_path):
            os.remove(image_file_path)
        elif image_extension == "png":
            os.remove(image_file_path.replace('.png', '.jpg'))
        os.rename(image, image_file_path)
        logger.info("Recovered image: <%s>" % old_image_name)


def save_audio_tags(book_folder, file, counter, book, author, cover):
    audio_file_path = "%s\\%s" % (book_folder, file)
    audio_info = mutagen.File(audio_file_path)
    author_content = "Anonymous" if author is None else author
    metadata = {ALBUM_TAG: [book],
                AUTHOR_TAG: [author_content],
                TRACK_NAME_TAG: ["{:02d}.{}".format(counter, book)],
                TRACK_NUMBER_TAG: [(counter, 0)]}
    if cover is not None:
        metadata[COVER_TAG] = [mutagen.mp4.MP4Cover(cover, imageformat=mutagen.mp4.MP4Cover.FORMAT_JPEG)]
    audio_info.update(metadata)
    audio_info.save()
    logger.info("Updated ID3 Tags for file <%s>" % file)


def save_bytes(resource_bytes, destination_path):
    with open(destination_path, 'wb') as f:
        f.write(resource_bytes)


def conv_rgba_to_rgb(_rgba, size=None):
    try:
        _rgba = Image.open(_rgba)
        _rgb = Image.new('RGB', _rgba.size if size is None else size, (255, 255, 255))
        if len(_rgba.split()) > 3:
            _rgb.paste(_rgba, mask=_rgba.split()[3])
        else:
            _rgb.paste(_rgba)
        return _rgb
    except Exception as e:
        logger.error("Exception converting image file <%s> from RGBA to RGB" % _rgba)
        raise e


def set_page_layout_pdf(pdf_file_path, layout="/TwoPageRight"):
    pdf_in = PdfReader(pdf_file_path)
    with PdfWriter() as pdf_out:
        pdf_out.clone_document_from_reader(pdf_in)
        pdf_out.set_page_layout(layout)
        file_path_parts = pdf_file_path.split('.')
        tmp_pdf_filepath = "%s_tmp.%s" % (".".join(file_path_parts[:-1]), file_path_parts[-1])
        pdf_out.write(tmp_pdf_filepath)
        os.remove(pdf_file_path)
        os.rename(tmp_pdf_filepath, pdf_file_path)


def create_pdf_from_folder(folder, title, image_format, size=None):
    pdf_filepath = (r"%s\%s.pdf" % (folder, title)).replace('/', '-')
    list_of_image_names = os.listdir(folder)
    list_of_image_names = [f for f in list_of_image_names if f.lower().endswith('.%s' % image_format.lower())]
    list_of_images = [conv_rgba_to_rgb(r"%s\%s" % (folder, im), size) for im in list_of_image_names]
    cover = list_of_images[0]
    images = list_of_images[1:]
    cover.save(pdf_filepath, "PDF", resolution=100.0, save_all=True, append_images=images)
    set_page_layout_pdf(pdf_filepath)
    cover.close()


def insert_toc_and_metadata_to_pdf(pdf_path, table_of_contents, metadata={}):
    path_items = pdf_path.split(".")
    output_pdf_file_path = "%s.toc.%s" % ('.'.join(path_items[:-1]), path_items[-1])
    with open(pdf_path, "rb") as input_stream:
        input_pdf = PdfReader(input_stream)
        output_pdf = PdfWriter()
        output_pdf.set_page_layout('/TwoPageRight')
        output_pdf.append_pages_from_reader(input_pdf)
        if len(table_of_contents) > 0:
            for section in table_of_contents:
                if section.link is not None:
                    parent = output_pdf.add_outline_item(u"%s" % section.name, section.link)
                    for child_section in section.children:
                        if child_section.link is not None:
                            child = output_pdf.add_outline_item(u"%s" % child_section.name,
                                                                child_section.link,
                                                                parent)
                            for grandchild in child_section.children:
                                if grandchild.link is not None:
                                    output_pdf.add_outline_item(u"%s" % grandchild.name, grandchild.link, child)
        if len(metadata.keys()) > 0:
            output_pdf.add_metadata(metadata)
        with open(output_pdf_file_path, "wb") as out_file:
            output_pdf.write(out_file)


@timeit
def change_file_extension_in_folder(target_folder, old_extension, new_extension):
    files = find_matching_files_in_folder_and_subfolders(target_folder, "*.%s" % old_extension)
    for file_path in files:
        file_name = file_path.split('/')[-1]
        new_file_name = "%s%s" % (file_name[:-len(old_extension)], new_extension)
        logger.info("<%s> -> <%s>" % (file_path, new_file_name))
        rename_file(file_path, new_file_name)


@timeit
def fix_track_name_with_track_number(folder, extension="m4a"):
    files = find_matching_files_in_folder_and_subfolders(folder, "*.%s" % extension)
    number_of_audio_files = len(files)
    for file_path in files:
        audio_info = mutagen.File(file_path)
        track_number = audio_info.tags[TRACK_NUMBER_TAG][0][0]
        file_name = file_path.split('/')[-1]
        new_file_name = '{id:0{pad}d}.{name}'.format(pad=len(str(number_of_audio_files)),
                                                     id=track_number,
                                                     name=file_name)
        logger.info('<{}> -> <{}>'.format(file_path, new_file_name))
        rename_file(file_path, new_file_name)


@timeit
def move_ebooks_backup(epub_folder=r"D:\Libros\ePub",
                       backup_folder=r"M:\ePub",
                       epub_library_folder=r"D:\Libros\Library",
                       simulate=True):
    for book_folder in glob.iglob(r"%s\* - *" % epub_folder):
        if os.path.isdir(book_folder):
            try:
                move_book_backup(book_folder, backup_folder, epub_library_folder, simulate)
            except FileNotFoundError as fnfe:
                logger.warning(f"Epub folder <{book_folder}> hasn't the right format")
                logger.debug(fnfe, exc_info=True)


def move_book_backup(book_folder, backup_folder, epub_library_folder, simulate):
    # Find pretty epub in book folder
    matches = find_matching_files_in_folder_and_subfolders(book_folder, "*[!raw]].epub")
    if len(matches) != 1:
        raise FileNotFoundError(f"Pretty epub not found in folder <{book_folder}>")

    # Copy pretty epub to library folder
    book_folder_name = os.path.basename(book_folder)
    if os.path.exists(r"%s\%s" % (backup_folder, book_folder_name)):
        logger.warning(f"Book folder <{book_folder_name}> already exists in backup destination <{backup_folder}>")
        return
    pretty_epub = matches[0]
    logger.info(f"Moving pretty epub <{os.path.basename(pretty_epub)}>")
    if not simulate:
        copy_file_to_folder(pretty_epub, epub_library_folder)

    # Move book folder to new backup target folder
    logger.info(f"Moving book folder <{book_folder}> content to backup destination <{backup_folder}>")
    if not simulate:
        shutil.move(book_folder, backup_folder)


@timeit
def move_audiobooks_backup(audiobook_folder=r"E:\Audiolibros",
                           backup_folder=r"M:\Audiolibros",
                           audio_book_completed_file="COMPLETED.txt",
                           simulate=True):
    if not os.path.exists(backup_folder) and not simulate:
        os.mkdir(backup_folder)
    with open(r"%s\%s" % (audiobook_folder, audio_book_completed_file), encoding='utf-8') as f:
        audio_books = f.readlines()
    audio_books = [book_data.split(';')[0] for book_data in audio_books]
    for audio_book in audio_books:
        audio_book_name = audio_book.rstrip('\n')
        audio_book_path = r"%s\%s" % (audiobook_folder, audio_book_name)
        if os.path.isdir(audio_book_path):
            logger.info(f"Moving audiobook folder <{audio_book_path}> to backup folder <{backup_folder}>")
            if not simulate:
                shutil.move(audio_book_path, backup_folder)
        else:
            if not os.path.exists(r"%s\%s" % (backup_folder, audio_book_name)):
                logger.info(f"Book <{audio_book_name}> not found neither in source nor in destination")
            else:
                logger.info(f"Audio book <{audio_book_name}> already moved")


def watermark_text(input_image_path, text="", output="."):
    photo = Image.open(input_image_path)
    # make the image editable
    drawing = ImageDraw.Draw(photo)
    font = ImageFont.truetype("impact.ttf", 40)
    pos = (3, 3)
    drawing.text(pos, text, fill=(255, 0, 0), font=font)
    # photo.show()
    photo.save(r"%s\%s" % (output, input_image_path))


def create_blank_pdf(parent_folder, file_name, width=612, height=792):
    pdf = PdfWriter()
    file_path = r"%s\%s" % (parent_folder, file_name)
    pdf.add_blank_page(width, height)
    pdf.write(file_path)


def get_height_and_width(pdf_file_path):
    with open(pdf_file_path, 'rb') as f:
        pdf = PdfReader(f)
        first_page = pdf.pages[0]
        box = first_page['/MediaBox']
        height = box[2] if first_page.get('/Rotate', 0) in [90, 270] else box[3]
        width = box[3] if first_page.get('/Rotate', 0) in [90, 270] else box[2]
    return round(height), round(width)


def read_dict_from_file(file_path):
    if os.path.exists(file_path):
        with open(file_path, encoding='utf-8', errors='ignore') as f:
            file_content = f.read()
        return ast.literal_eval(file_content)
    else:
        return None


def fix_merged_pdf_from_folder(pdf_folder):
    list_of_pdfs = find_matching_files_in_folder_and_subfolders(pdf_folder, "*.pdf")
    state = read_dict_from_file(r"%s\state.json" % pdf_folder)
    toc_dict = state['toc']
    empty_pages_to_exclude = state['empty_pages']
    merger = PdfMerger()  # strict=False
    merger.set_page_layout('/TwoPageRight')
    for pdf in list_of_pdfs:
        pdf_file_name = os.path.basename(pdf)
        if pdf_file_name not in empty_pages_to_exclude:
            if pdf_file_name in toc_dict:
                pdf_bookmark = toc_dict[pdf_file_name]
                logger.info("PDF file to merge <%s> with title <%s>" % (pdf, pdf_bookmark))
                merger.append(pdf, outline_item=pdf_bookmark)
            else:
                logger.info("PDF file to merge <%s>: page not in TOC" % pdf)
                merger.append(pdf)
    pdf_title = "%s_%s" % (os.path.basename(os.path.dirname(pdf_folder)).replace(' ', '_'),
                           os.path.basename(pdf_folder).replace('-', '_'))
    logger.info(r"%s\%s.pdf" % (os.path.dirname(pdf_folder), pdf_title))
    merger.write(r"%s\%s.pdf" % (os.path.dirname(pdf_folder), pdf_title))
    merger.close()


def is_int(s):
    try:
        int(s)
    except ValueError:
        return False
    else:
        return True


def format_date(input_datetime, date_format="%Y{0}%m{0}%d", separator="/"):
    return input_datetime.strftime(date_format.format(separator))


def format_current_date(separator="/"):
    return format_date(datetime.today(), separator=separator)


def format_localized_date(localized_date, localized_format="%B %Y", locale_key="es_ES", separator="-"):
    saved = locale.getlocale(locale.LC_TIME)
    locale.setlocale(locale.LC_TIME, locale_key)
    localized_datetime = datetime.strptime(localized_date, localized_format)
    output = format_date(localized_datetime, separator=separator)
    locale.setlocale(locale.LC_TIME, saved)
    return output


@timeit
def create_pdf_from_folder_with_index(image_folder, doc_title, toc_list, extension=PNG_FORMAT):
    create_pdf_from_folder(image_folder, doc_title, extension)
    logger.info("PDF from image folder created")
    pdf_path = (r"%s\%s.pdf" % (image_folder, doc_title)).replace('/', '-')
    tree_toc = build_section_tree_from_toc_list(toc_list)
    insert_toc_and_metadata_to_pdf(pdf_path, tree_toc)
    logger.info("Table of contents inserted into the PDF")


def build_section_tree_from_toc_list(list_of_tuples):
    from publisher.book_info import SectionTree
    global parent_node
    parent_node = None

    def build_section(toc_tuple):
        name, _, page_idx, children_list = toc_tuple
        leaf = SectionTree(name, page_idx, [])
        global parent_node
        leaf.parent = parent_node
        parent_node = leaf
        for child_tuple in children_list:
            child = build_section(child_tuple)
            leaf.add_child(child)
        return leaf
    return [build_section(item) for item in list_of_tuples]


def create_pdf_from_folder_with_watermark(image_folder, doc_title="Analíticas", extension=PNG_FORMAT):
    output_folder = r"%s\%s" % (image_folder, "out")
    os.chdir(image_folder)
    for img in glob.glob("*.%s" % extension.lower()):
        logger.info("Image <%s> to be added with watermark" % img)
        watermark_text(img, text=img, output=output_folder)
    create_pdf_from_folder(output_folder, doc_title, extension)


def load_state(folder, new_state=(('toc', {}), ('empty_pages', []))):
    scraper_state_file_path = r"%s\%s" % (folder, STATE_FILE)
    if os.path.exists(scraper_state_file_path):
        state = read_dict_from_file(scraper_state_file_path)
        logger.info("Loaded state from disk: %s" % state)
    else:
        state = {}
        for k, v in new_state:
            state[k] = v
        logger.info("Created a new blank state: %s" % state)
    return state


def save_state(folder, state):
    scraper_state_file_path = r"%s\%s" % (folder, STATE_FILE)
    if os.path.exists(scraper_state_file_path):
        shutil.copyfile(scraper_state_file_path, "%s.backup" % scraper_state_file_path)
    with open(scraper_state_file_path, 'w', encoding='utf-8') as f:
        f.write(str(state))
    logger.info("Saved state to disk: %s" % state)


def send_smtp_message(sender, sender_pass, recipient, subject, body):
    try:
        html_message = MIMEText(body, 'html')
        html_message['Subject'] = subject
        html_message['From'] = sender
        html_message['To'] = recipient
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.set_debuglevel(1)
            server.starttls()
            server.login(SMTP_USERNAME, sender_pass)
            server.sendmail(sender, recipient, html_message.as_string())
            server.quit()
        return True
    except Exception as smtpe:
        logger.warning("Error sending an email")
        logger.error(smtpe, exc_info=True)
        return False


def send_mail_by_gmail_api(recipient, subject, body):
    try:
        ezgmail.init()
        ezgmail.send(recipient, subject, body, mimeSubtype="html")
        return True
    except Exception as mailexc:
        logger.warning("Error sending an email")
        logger.error(mailexc, exc_info=True)
        return False


def get_href_from_html_base_header(html):
    regex = r"<base href=\"(.*?)\"[^>]*?/>"
    match = re.search(regex, html)
    if match:
        return match.group(1)
    return "."


def is_valid_folder(folder):
    return folder is not None and folder != STORE_FOLDER and folder != ""


def clean_html_tag_from_text(input_text):
    return re.compile(r'<[^>]+>').sub('', input_text)


def parse_date_time_repr(dt_str):
    return iso8601.parse_date(dt_str)


def is_markdown(cell_type):
    return "markdown" == cell_type


def generate_toc_for_markdown(notebook_path, indent_char="&emsp;"):
    file_extension = notebook_path.split(".")[-1].lower()
    with open(notebook_path, 'r', encoding="utf-8") as in_f:
        if file_extension == "md":
            markdown_cells = [{"source": in_f.read()}]
        else:
            nb_content = json.load(in_f)
            markdown_cells = [cell for cell in nb_content["cells"] if is_markdown(cell["cell_type"])]
    toc = "\n# Table of contents\n"
    for cell in markdown_cells:
        for level, title in get_levels_and_titles_after_removing_code_snippets(cell["source"]):
            indent = indent_char * level
            out_line = f"{indent}[{title}](#{format_title_for_url(title)})<br>\n"
            toc += out_line
    logger.info(f"Generated ToC: {toc}")


def get_levels_and_titles_after_removing_code_snippets(cell_source):
    regex = r"`{3}([^`]+)`{3}"
    clean_source = re.sub(regex, '', "".join(cell_source))
    for line in clean_source.split('\n'):
        matching = re.match(r"(#+)\s+(.*?)\r?$", line)
        if matching:
            yield len(matching.group(1)), matching.group(2)


def format_title_for_url(title):
    clean_title = re.sub(r"\$\\mathcal\{(.*?)}\$", r"\1", title)
    return urllib.parse.quote(clean_title.replace(" ", "-").replace('`', ''))  # .replace("%E2%80", "")
