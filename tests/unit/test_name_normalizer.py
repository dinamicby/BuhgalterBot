from buhgalterbot.core.services.name_normalizer import normalize_name


def test_strips_opf_and_lowercases():
    assert normalize_name("ООО Ромашка") == "ромашка"
    assert normalize_name("ЧУП «Лютик»") == "лютик"
    assert normalize_name("ИП Иванов И.И.") == "иванов и и"


def test_collapses_whitespace_and_punct():
    assert normalize_name("  ООО   Ромашка-два  ") == "ромашка два"


def test_preserves_unicode_letters():
    assert normalize_name("УП «Подсолнух»") == "подсолнух"


def test_returns_empty_for_only_opf():
    assert normalize_name("ООО") == ""
