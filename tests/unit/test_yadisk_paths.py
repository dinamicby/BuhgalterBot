from datetime import date

from buhgalterbot.core.services.yadisk_paths import (
    final_path,
    manual_path,
    sanitize_filename,
    unprocessed_path,
)


def test_sanitize_strips_forbidden_chars():
    assert sanitize_filename('a/b\\c:d*e?f"g<h>i|j.pdf') == "a_b_c_d_e_f_g_h_i_j.pdf"


def test_sanitize_truncates_long():
    assert len(sanitize_filename("x" * 500)) == 200


def test_unprocessed_path():
    p = unprocessed_path("/B", "r", date(2026, 4, 1), 142, "ttn 137.pdf")
    assert p == "/B/r/2026-04/_unprocessed/142__ttn 137.pdf"


def test_final_path_with_all_fields():
    p = final_path(
        "/B", "r", date(2026, 4, 1), "TTN1", 142,
        "137", date(2026, 4, 12), "ИП Иванов И.И.", ".pdf",
    )
    assert p == "/B/r/2026-04/TTN1/142__137__2026-04-12__ИП Иванов И.И..pdf"


def test_final_path_with_missing_fields():
    p = final_path("/B", "r", date(2026, 4, 1), "OTHER", 99, None, None, None, ".jpg")
    assert p == "/B/r/2026-04/OTHER/99.jpg"


def test_manual_path():
    p = manual_path("/B", "r", date(2026, 4, 1), 178, "photo.jpg")
    assert p == "/B/r/2026-04/_manual/178__photo.jpg"
