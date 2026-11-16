from frontend.theme import hero_html, kpi_html


def test_hero_escapes_user_text():
    out = hero_html("Title", "Sub", ["<script>alert(1)</script>"])
    assert "<script>" not in out and "&lt;script&gt;" in out


def test_kpi_cards_render_and_escape():
    out = kpi_html([("Placed", "154", "<b>x</b>", "#2563eb")])
    assert "154" in out and "<b>x</b>" not in out