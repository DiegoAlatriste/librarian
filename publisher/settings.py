from collections import defaultdict

LIBRARY_URL = "https://madrid.ebiblio.es/"
NEW_FICTION_BOOK_SECTION = "Novedades ficción"
NEW_NON_FICTION_BOOK_SECTION = "Novedades no ficción"
NEW_AUDIOBOOK_SECTION = "Nuevos audiolibros"
STORE_FOLDER = r"<GENERATED_CONTENT_ROOT_FOLDER_PATH>"
DATA_SCIENCE_FOLDER = r"<JUPYTER_NOTEBOOKS_FOLDER_PATH>"
AUDIOBOOKS_FOLDER = r"<AUDIOBOOKS_ROOT_FOLDER_PATH>"
LIBRARY_FOLDER = r"<PERMANENT_STORAGE_ROOT_FOLDER_PATH>"
STATE_FILE = "state.json"
NAVIGATION_FILE = "nav.xhtml"
FONTS_SUBFOLDER = "Fonts"
IMAGES_SUBFOLDER = "Images"
PREVIEW_SUBFOLDER = "Preview"
CSS_SUBFOLDER = "Styles"
HTML_SUBFOLDER = "Text"
MISC_SUBFOLDER = "Misc"
ROOT_SUBFOLDER = "OEBPS"
TEMPLATES_SUBFOLDER = "templates"
USERS = [("<USERNAME_USER1>", "<PASSWORD_USER1>", "<DISPLAY_NAME_USER1>"), 
         ("<USERNAME_USER2>", "<PASSWORD_USER2>", "<DISPLAY_NAME_USER2>")]
BLOB_PROTOCOL = "blob"
HTTP_PROTOCOLS = ['http', 'https']
RENAMED_CSS_PREFIX = "renamed_style"
RENAMED_IMAGE_PREFIX = "renamed_image"
RENAMED_TEXT_PREFIX = "renamed_text"
PLAIN_MIME_TYPE = "text/plain"
CSS_MIME_TYPE = "text/css"
ORIGINAL_FILE_EXTENSION = "raw"
DEFAULT_TEXT_FILE_EXTENSION = "xhtml"
TEXT_FILE_EXTENSIONS = [DEFAULT_TEXT_FILE_EXTENSION, "html", "htm"]
TOC_NAMES = ["indice", "contenido", "contenidos", "índice", "tabla de contenidos", "sumario"]
MAX_FILE_PATH_ALLOWED = 260-len(ORIGINAL_FILE_EXTENSION)-5  # minus added extension and digits
EXCLUDED_TOC_NAMES = {"indice de mapas", "indice de ilustraciones", "indice de fotografias",
                      "indice de dudas", "indice onomastico", "indice alfabetico de recetas",
                      "indice analitico", "índice de abreviaturas"}
STANDARD_BOOK = "standard"
FIXED_FORMAT_BOOK = "fixed_format"
PDF_BOOK = "pdf"
AUDIO_BOOK = "audio_book"
FIXED_FORMAT_AS_PDF_BOOK = "fixed_format_as_pdf"
VALID_FORMATS = [STANDARD_BOOK, FIXED_FORMAT_BOOK, PDF_BOOK, AUDIO_BOOK, FIXED_FORMAT_AS_PDF_BOOK]
ALBUM_TAG = "©alb"
AUTHOR_TAG = "©ART"
TRACK_NAME_TAG = "©nam"
TRACK_NUMBER_TAG = "trkn"
COVER_TAG = "covr"
PNG_FORMAT = "PNG"
JPEG_FORMAT = "JPEG"
JPG_FORMAT = "JPG"
GIF_FORMAT = "GIF"
TIF_FORMAT = "TIF"
AVAILABLE_BOOKMARK = "AVAILABLE"
WAITING_LIST_BOOKMARK = "WAITING"
UNAVAILABLE_BOOKMARK = "UNAVAILABLE"
NUMBER_OF_ATTEMPTS_BEFORE_ESCAPE = 3
REGEX_INDEX_GENERATOR_P = "p"
REGEX_INDEX_GENERATOR_LI = "li"
REGEX_INDEX_GENERATOR_DIV = "div"
REGEX_INDEX_GENERATOR_SPAN = "span"
REGEX_ALLOWED_FOR_INDEX_GENERATOR = (REGEX_INDEX_GENERATOR_P,
                                     REGEX_INDEX_GENERATOR_LI,
                                     REGEX_INDEX_GENERATOR_DIV,
                                     REGEX_INDEX_GENERATOR_SPAN)
SENDER_EMAIL = "SENDER_DISPLAY_NAME <SENDER_EMAIL_ADDRESS>>"
RECIPIENT_EMAIL = "<YOUR_EMAIL_ADDRESS>"
SMTP_SERVER = "<YOUR_SMTP_SERVER>"
SMTP_PORT = 2525
SMTP_USERNAME = "<YOUR_SMTP_USERNAME>"
PUBLICATIONS = defaultdict(lambda: (None, "G"), {
                "El Mundo": ("Suplementos", "MZ"),
                "El País": ("Babelia", "B"),
                "ABC": ("Cultural", "CU"),
                "La Vanguardia": ("Cultura", "C")})
HISTORY_ACTION_LOAN = "Préstamo"
HISTORY_ACTION_RESERVATION = "Reserva"
HISTORY_RECORDS_PER_PAGE = 500
MAX_NUMBER_LOANS_IN_PERIOD = 60
DAYS_IN_PERIOD = 30
EBOOK_CATALOGUE_URL = "https://madrid.ebiblio.es/resources?audience=adult&language=spa&nature=ebook&sort_by=created_at_desc"
AUDIO_CATALOGUE_URL = "https://madrid.ebiblio.es/resources?audience=adult&language=spa&nature=audio&sort_by=created_at_desc"
EXCLUDED_SECTIONS = (NEW_FICTION_BOOK_SECTION, NEW_NON_FICTION_BOOK_SECTION, NEW_AUDIOBOOK_SECTION,
                     "Recomendados", "Colección de recursos musicales", "Recursos multimedia", "Recursos educativos",
                     "Últimas revistas publicadas", "Últimos periódicos publicados", "Selecciones de tu biblioteca")
NEW_FICTION_RADAR_KEY = "Fiction"
NEW_NONFICTION_RADAR_KEY = "Non-fiction"
NEW_AUDIOBOOK_RADAR_KEY = "Audio"
NEW_SECTION_RADAR_KEY = "New-sections"
EBOOK_CATALOGUE_RADAR_KEY = "Ebooks"
AUDIOBOOK_CATALOGUE_RADAR_KEY = "Audiobooks"
RADAR_CATEGORIES_DICT = {NEW_FICTION_RADAR_KEY: NEW_FICTION_BOOK_SECTION,
                         NEW_NONFICTION_RADAR_KEY: NEW_NON_FICTION_BOOK_SECTION,
                         NEW_AUDIOBOOK_RADAR_KEY: NEW_AUDIOBOOK_SECTION,
                         NEW_SECTION_RADAR_KEY: "Nueva sección en Inicio",
                         EBOOK_CATALOGUE_RADAR_KEY: "Libros electrónicos",
                         AUDIOBOOK_CATALOGUE_RADAR_KEY: "Audiolibros"}
HOME_CATEGORIES = (NEW_FICTION_RADAR_KEY, NEW_NONFICTION_RADAR_KEY, NEW_AUDIOBOOK_RADAR_KEY, NEW_SECTION_RADAR_KEY)
CATALOGUE_CATEGORIES = (EBOOK_CATALOGUE_RADAR_KEY, AUDIOBOOK_CATALOGUE_RADAR_KEY)
