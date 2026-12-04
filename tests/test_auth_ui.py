from frontend.auth_ui import login_head_html, user_card_html


def test_login_panel_has_the_brand():
    out = login_head_html()
    assert "CampusIntel" in out and "<svg" in out


def test_user_card_escapes_text():
    card = user_card_html("<b>evil</b>", "admin")
    assert "<b>evil</b>" not in card and "&lt;b&gt;" in card