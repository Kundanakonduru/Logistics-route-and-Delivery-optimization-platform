from unittest.mock import MagicMock

import db

db.get_db = MagicMock()  # no real database needed

from app import app  # noqa: E402
from routing import best_order, distance_km  # noqa: E402
from rules import date_error  # noqa: E402


def test_distance():
    assert 110 < distance_km((0, 0), (1, 0)) < 112


def test_best_order_visits_in_line():
    assert best_order((0, 0), [(0, 3), (0, 1), (0, 2)]) in ([1, 2, 0], [0, 2, 1])


def test_deadline_rule():
    assert date_error("2026-12-20", "2026-12-19")
    assert date_error("2026-12-20", "2026-12-20") is None


def test_post_without_csrf_token_is_rejected():
    assert app.test_client().post("/user/login", data={}).status_code == 400


def test_admin_pages_need_login():
    for path in ("/admin/requests", "/admin/drivers", "/admin/analytics", "/deliveries/1/track"):
        assert app.test_client().get(path).status_code == 302
