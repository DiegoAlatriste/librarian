from publisher.book_info import *


class TestBookInfo:

    def test_get_file_type_info_html(self):
        folder, media_type = get_file_type_info('html')
        assert folder == 'Text/'
        assert media_type == 'application/xhtml+xml'
        folder, media_type = get_file_type_info('htm')
        assert folder == 'Text/'
        assert media_type == 'application/xhtml+xml'
        folder, media_type = get_file_type_info('Html')
        assert folder == 'Text/'
        assert media_type == 'application/xhtml+xml'

    def test_get_file_type_info_css(self):
        folder, media_type = get_file_type_info('css')
        assert folder == 'Styles/'
        assert media_type == 'text/css'
        folder, media_type = get_file_type_info('CSS')
        assert folder == 'Styles/'
        assert media_type == 'text/css'

    def test_get_file_type_info_images(self):
        folder, media_type = get_file_type_info('jpeg')
        assert folder == 'Images/'
        assert media_type == 'image/jpeg'
        folder, media_type = get_file_type_info('jpg')
        assert folder == 'Images/'
        assert media_type == 'image/jpeg'
        folder, media_type = get_file_type_info('png')
        assert folder == 'Images/'
        assert media_type == 'image/png'
        folder, media_type = get_file_type_info('PNG')
        assert folder == 'Images/'
        assert media_type == 'image/png'

    def test_get_file_type_info_ncx(self):
        folder, media_type = get_file_type_info('ncx')
        assert folder == ''
        assert media_type == 'application/x-dtbncx+xml'
        folder, media_type = get_file_type_info('nCX')
        assert folder == ''
        assert media_type == 'application/x-dtbncx+xml'

    def test_get_file_type_info_unknown(self):
        folder, media_type = get_file_type_info('ico')
        assert folder is None
        assert media_type is None

    def test_clean_isbn_urn(self):
        isbn = 'urn:isbn:978-84-9998-248-9'
        cleaned_isbn = clean_isbn(isbn)
        assert cleaned_isbn == '9788499982489'

    def test_clean_isbn(self):
        isbn = '978-84-9998-248-9'
        cleaned_isbn = clean_isbn(isbn)
        assert cleaned_isbn == '9788499982489'

    def test_get_book_info_from_google(self):
        response = get_book_info_from_google("9788499929330")
        # print(json.dumps(response, indent=4, sort_keys=True))
        assert 'authors' in response
        assert 'categories' in response
        assert 'description' in response
        assert 'textSnippet' in response
        assert 'industryIdentifiers' in response

    def test_get_book_info_from_google_no_isbn(self):
        response = get_book_info_from_google("9788430622849_")
        print(json.dumps(response, indent=4, sort_keys=True))
        assert response is None
