from tests.factories import make_company, make_counterparty, make_document, make_user


def test_make_company_unique_slugs():
    a = make_company()
    b = make_company()
    assert a.slug != b.slug


def test_make_counterparty_links_to_company():
    co = make_company()
    cp = make_counterparty(co)
    assert cp.company_id == co.id
    assert len(cp.unp) == 9


def test_make_document_defaults():
    co = make_company()
    u = make_user()
    d = make_document(co, u)
    assert d.extraction_status == "pending"
    assert d.tg_file_unique_id.startswith("AgAD")
