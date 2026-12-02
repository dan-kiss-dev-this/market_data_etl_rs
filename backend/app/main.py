from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from itertools import chain

import anthropic
import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from app import chat_with_ai, rs
from app.blurbs import current_blurb
from app.chat_with_ai import Conversation, LimitReached
from app.config import ANTHROPIC_API_KEY, BACKEND_DIR, BENCHMARK, BENCHMARK_NAME, CHAT_VISITOR_DAILY, LEADER_COUNT
from app.db import Row, init_schema, pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    # The only place production's schema changes: Render starts this after the tests pass
    with pool().connection() as conn:
        init_schema(conn)
    yield
    pool().close()


app = FastAPI(lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/hello")
def hello(name: str = "world"):
    return {"message": f"Hello, {name}"}


@app.get("/api/rs/status")
def rs_status():
    with pool().connection() as conn:
        first, last, days = conn.execute(
            "SELECT MIN(date), MAX(date), COUNT(*) FROM daily_bars WHERE ticker = %s", (BENCHMARK,)
        ).fetchone()
        rated = conn.execute("SELECT MAX(date) FROM rs_ratings").fetchone()[0]
        tickers = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    return {
        "first_date": first,
        "latest_date": last,
        "rated_date": rated,
        "trading_days": days,
        "tickers": tickers,
        "benchmark": BENCHMARK,
    }


@app.get("/api/rs/sectors")
def rs_sectors():
    with pool().connection() as conn:
        rows = conn.execute("SELECT DISTINCT sector FROM companies ORDER BY sector").fetchall()
    return [r["sector"] for r in rows]


@app.get("/api/rs/leaders")
def rs_leaders(limit: int = LEADER_COUNT, sector: str | None = None):
    with pool().connection() as conn:
        latest = conn.execute("SELECT MAX(date) FROM rs_ratings").fetchone()[0]
        if latest is None:
            return []
        # The rated day 5 trading days before the latest, for the 1-week change
        prev = conn.execute(
            "SELECT DISTINCT date FROM rs_ratings WHERE date < %s ORDER BY date DESC LIMIT 1 OFFSET 4",
            (latest,),
        ).fetchone()
        rows = conn.execute(
            """SELECT r.ticker, c.name, c.sector, b.close, r.rs_rating, r.rs_score,
                      r.ret_3m, r.ret_12m, r.rs_new_high,
                      r.rs_rating - p.rs_rating AS rating_change_1w
               FROM rs_ratings r
               JOIN companies c USING (ticker)
               JOIN daily_bars b ON b.ticker = r.ticker AND b.date = r.date
               LEFT JOIN rs_ratings p ON p.ticker = r.ticker AND p.date = %(prev)s
               WHERE r.date = %(latest)s AND (%(sector)s::text IS NULL OR c.sector = %(sector)s)
               ORDER BY r.rs_rating DESC, r.rs_score DESC
               LIMIT %(limit)s""",
            {"latest": latest, "prev": prev[0] if prev else None, "sector": sector, "limit": limit},
        ).fetchall()
        vols = volume_averages(conn, [r["ticker"] for r in rows], latest)
    return [{**dict(r), "rs_new_high": bool(r["rs_new_high"]), "vol_50d": vols[r["ticker"]]} for r in rows]


def volume_averages(conn: psycopg.Connection[Row], tickers: list[str], rated: str) -> dict[str, float | None]:
    """Each ticker's 50-day average volume on the rated date, from the 50 bars before it."""
    rows = conn.execute(
        f"""SELECT ticker, volume FROM (
                SELECT ticker, volume, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY date DESC) AS n
                FROM daily_bars WHERE ticker = ANY(%s) AND date < %s
            ) recent
            WHERE n <= {rs.VOLUME_WINDOW}""",
        (tickers, rated),
    ).fetchall()
    volumes: dict[str, list[float]] = {t: [] for t in tickers}
    for r in rows:
        volumes[r["ticker"]].append(r["volume"])
    return {t: rs.avg_volume_50d(v, len(v)) for t, v in volumes.items()}


# Declared before /api/rs/{ticker}, which would otherwise take "benchmark" as a ticker
@app.get("/api/rs/benchmark")
def rs_benchmark():
    """The benchmark's close and returns on the rated date, to compare the Leaders' with."""
    with pool().connection() as conn:
        rated = conn.execute("SELECT MAX(date) FROM rs_ratings").fetchone()[0]
        if rated is None:
            raise HTTPException(404, "No RS ratings yet")
        rows = conn.execute(
            "SELECT close FROM daily_bars WHERE ticker = %s AND date <= %s ORDER BY date", (BENCHMARK, rated)
        ).fetchall()
        vol_50d = volume_averages(conn, [BENCHMARK], rated)[BENCHMARK]
    closes = [r["close"] for r in rows]
    return {
        "ticker": BENCHMARK,
        "name": BENCHMARK_NAME,
        "date": rated,
        "close": closes[-1],
        **rs.period_returns(closes, len(closes) - 1),
        "vol_50d": vol_50d,
    }


@app.get("/api/rs/{ticker}/blurb")
def rs_blurb(ticker: str):
    ticker = ticker.upper()
    try:
        with pool().connection() as conn:
            blurb = current_blurb(conn, ticker)
            if blurb is not None:
                # On the latest rated date, like the Market condition, so it matches the table's 50DayVol
                rated = conn.execute("SELECT MAX(date) FROM rs_ratings").fetchone()[0]
                avg = volume_averages(conn, [ticker], rated)[ticker]
                blurb["high_volume"] = None if avg is None else avg * rs.HIGH_VOLUME_MULTIPLE
    # The Blurb run creates the tables, so a database it hasn't run against has none yet
    except psycopg.errors.UndefinedTable:
        blurb = None
    if blurb is None:
        raise HTTPException(404, f"No Blurb for {ticker}")
    return blurb


def chat_day() -> date:
    return datetime.now(UTC).date()


# The Daily refresh creates chat_usage, so a database it hasn't run against since can't chat yet
CHAT_UNAVAILABLE = HTTPException(503, "Chat isn't available right now")


@app.get("/api/chat/allowance")
def chat_allowance(request: Request):
    if not ANTHROPIC_API_KEY:
        raise CHAT_UNAVAILABLE
    day = chat_day()
    try:
        with pool().connection() as conn:
            allowance = chat_with_ai.allowance(conn, chat_with_ai.visitor_key(request, day), day.isoformat())
    except psycopg.errors.UndefinedTable:
        raise CHAT_UNAVAILABLE
    return {"remaining": allowance.remaining, "limit": CHAT_VISITOR_DAILY, "reason": allowance.reason}


@app.post("/api/rs/{ticker}/chat")
def rs_chat(ticker: str, conversation: Conversation, request: Request):
    if not ANTHROPIC_API_KEY:
        raise CHAT_UNAVAILABLE
    ticker = ticker.upper()
    day = chat_day()
    visitor = chat_with_ai.visitor_key(request, day)
    try:
        with pool().connection() as conn:
            blurb = current_blurb(conn, ticker)
            if blurb is None:
                raise HTTPException(404, "Chat only works for Leaders")
            context = chat_with_ai.leader_context(conn, blurb)
            allowance = chat_with_ai.take_message(conn, visitor, day.isoformat())
    except psycopg.errors.UndefinedTable:
        raise CHAT_UNAVAILABLE
    except LimitReached as e:
        raise HTTPException(429, {"reason": e.reason})

    chunks = chat_with_ai.reply(chat_with_ai.ai_client(), context, conversation.messages)
    # Wait for the first text so a failed call is a clean error, and the message isn't used up
    try:
        first = next(chunks, "")
    except anthropic.APIError:
        with pool().connection() as conn:
            chat_with_ai.refund(conn, visitor, day.isoformat())
        raise HTTPException(502, "The AI Researcher couldn't answer. Try again.")
    return StreamingResponse(
        chain([first], chunks),
        media_type="text/plain; charset=utf-8",
        headers={"X-Chat-Remaining": str(allowance.remaining), "Cache-Control": "no-store"},
    )


@app.get("/api/rs/{ticker}")
def rs_ticker(ticker: str):
    ticker = ticker.upper()
    with pool().connection() as conn:
        company = conn.execute("SELECT * FROM companies WHERE ticker = %s", (ticker,)).fetchone()
        # The benchmark isn't an S&P 500 company, but its prices are stored with theirs
        if ticker == BENCHMARK:
            company = {"ticker": BENCHMARK, "name": BENCHMARK_NAME, "sector": "Benchmark"}
        if company is None:
            raise HTTPException(404, f"{ticker} is not in the S&P 500 list")
        series = conn.execute(
            """SELECT b.date, b.close, b.close / s.close AS rs_line, r.rs_rating
               FROM daily_bars b
               JOIN daily_bars s ON s.ticker = %s AND s.date = b.date
               LEFT JOIN rs_ratings r ON r.ticker = b.ticker AND r.date = b.date
               WHERE b.ticker = %s
               ORDER BY b.date""",
            (BENCHMARK, ticker),
        ).fetchall()
    return {**dict(company), "series": [dict(r) for r in series]}


# The built React app (npm run build), served at / so the site and API share one origin.
# Mounted last so the /api routes above win. Absent in local dev, where Vite serves it.
FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
