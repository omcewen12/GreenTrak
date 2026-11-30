from greentrak import theme


def test_outside_text_is_escaped_in_every_component():
    evil = '<script>alert("x")</script>'
    pieces = [
        theme.company_title(evil, [evil]),
        theme.rag_card(evil, "RED", [evil]),
        theme.verdict_card("SUPPORTED", evil, evil),
        theme.note_card(evil),
        theme.share_bar(evil, 0.5, "#fff", evil),
        theme.stat_card(evil, evil, "#fff"),
        theme.run_header(3, evil, evil, [evil]),
        theme.step_card(evil, evil, evil),
    ]
    for html in pieces:
        assert "<script>" not in html


def test_bar_width_is_clamped():
    assert "width:100.0%" in theme.share_bar("x", 4.2, "#fff")
    assert "width:0.0%" in theme.share_bar("x", -1, "#fff")


def test_brand_present():
    assert "GreenTrak" in theme.hero() and "by OSH Ventures" in theme.hero()
