from publisher.transformers import *
import pytest


class TestPipeline:

    def test_cleaner_in_real_case(self):
        html = read_file("../cases/case1.xhtml.raw")
        output = Cleaner().clean(html)
        expected_html = read_file("../cases/case1.xhtml")
        assert output == expected_html

    def test_cleaner_in_mocked_case(self):
        html = read_file("../cases/case2.xhtml.raw")
        output = Cleaner().clean(html)
        expected_html = read_file("../cases/case2.xhtml")
        assert output == expected_html

    def test_pipeline_validation(self):
        with pytest.raises(TypeError):
            Pipeline([AddHeaders(None),
                      RemoveElement({'tag': 'base'}),
                      RemoveElement({'tag': 'script'}),
                      dict()])


def read_file(file_path):
    with open(file_path, 'r', encoding="utf-8") as f:
        html = f.read()
    return html
