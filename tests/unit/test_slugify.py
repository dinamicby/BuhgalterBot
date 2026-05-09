from buhgalterbot.bot.handlers.admin.companies import _slugify


def test_slugify_handles_cyrillic():
    assert _slugify("ООО Ромашка") == "ooo_romashka"  # noqa: RUF001


def test_slugify_handles_punctuation():
    assert _slugify("ИП «Иванов» И.И.") == "ip_ivanov_ii"


def test_slugify_fallback_for_empty():
    assert _slugify("???") == "company"
