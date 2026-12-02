from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app import main


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


@pytest.fixture
def client(monkeypatch):
    """The API over a fake database: NVDA has 50 days of 10M shares before the rated date, MRNA only 20."""
    db = {"volumes": {"NVDA": [10e6] * 50, "MRNA": [5e6] * 20}}

    def leader(ticker):
        return {
            "ticker": ticker,
            "name": f"{ticker} Inc.",
            "sector": "Health Care",
            "close": 50.0,
            "rs_rating": 90,
            "rs_score": 1.2,
            "ret_3m": 0.1,
            "ret_12m": 0.3,
            "rs_new_high": False,
            "rating_change_1w": None,
        }

    class Conn:
        def execute(self, sql, params=()):
            if "MAX(date) FROM rs_ratings" in sql:
                return Cursor([("2026-11-26",)])
            if "SELECT DISTINCT date FROM rs_ratings" in sql:
                return Cursor([("2026-11-19",)])
            if "ROW_NUMBER()" in sql:
                tickers, rated = params
                assert rated == "2026-11-26"
                return Cursor([{"ticker": t, "volume": v} for t in tickers for v in db["volumes"].get(t, [])])
            if "FROM rs_ratings r" in sql:
                return Cursor([leader("NVDA"), leader("MRNA")])
            if "FROM blurbs b" in sql:
                ticker = params[0]
                return Cursor([{"ticker": ticker, "date": "2026-11-20", "blurb": {}, "headlines": [], "market": None}])
            raise AssertionError(sql)

    class Pool:
        @contextmanager
        def connection(self):
            yield Conn()

    monkeypatch.setattr(main, "pool", lambda: Pool())
    return TestClient(main.app)


def test_leaders_have_their_50_day_average_volume_or_null(client):
    by_ticker = {l["ticker"]: l for l in client.get("/api/rs/leaders").json()}
    assert by_ticker["NVDA"]["vol_50d"] == pytest.approx(10e6)
    assert by_ticker["MRNA"]["vol_50d"] is None


def test_blurb_has_the_high_volume_threshold_on_the_rated_date(client):
    assert client.get("/api/rs/NVDA/blurb").json()["high_volume"] == pytest.approx(14e6)


def test_blurb_high_volume_is_null_without_50_days(client):
    assert client.get("/api/rs/MRNA/blurb").json()["high_volume"] is None
