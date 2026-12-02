# 04: 50DayVol column and High volume in the AI Researcher

**What to build:** A `50DayVol` column in the leaders table, right after 12M and before Close, showing each row's 50-day average volume: the simple average of daily share volume over the 50 trading days before the rated date (the rated date itself is left out). It's shortened to one decimal (`12.3M`, `850K`, `1.2B`), the SPY row has it too, and it shows `N/A` when there are fewer than 50 bars. It's shown on mobile too. Header tooltip: "Average daily volume over the 50 trading days before the rated date".

The AI Researcher's Market condition badge adds `· High volume > 13.4M` after Breadth, where the number is 1.4 × the ticker's 50-day average volume on the latest rated date, so 1.4 × the table's 50DayVol always equals the badge. Tooltip: "Volume above 1.4× the average of the 50 trading days before <rated date>". It shows `High volume N/A` when there's no average. Everything is worked out when the request comes in from `daily_bars.volume`, so there's no schema change and no new Blurb run, and the Blurb prompt and chat don't change.

Backend: `/api/rs/leaders` and `/api/rs/benchmark` gain `vol_50d` (number or null). `/api/rs/{ticker}/blurb` gains `high_volume` (number or null).

**Blocked by:** None

**Status:** ready-for-agent

- [x] Tests first: `backend/tests/test_rs.py` (`avg_volume_50d`), `backend/tests/test_leaders.py` (`vol_50d`), `backend/tests/test_benchmark.py` (SPY's `vol_50d`, the blurb's `high_volume`), `frontend/src/format.test.ts` (`compactVolume`), `LeadersTable.test.tsx` (column, SPY value, N/A), `AiResearcher.test.tsx` (badge)
- [x] `50DayVol` column after 12M with the shortened value, N/A when null, SPY included
- [x] Badge shows `High volume > …` after Breadth, or `High volume N/A`
- [x] GLOSSARY entry for 50-day average volume
- [x] `uv run pytest`, `ruff check`, `npx vitest run` and `npm run build` pass

## Comments

Covered by `backend/tests/test_rs.py` (`avg_volume_50d`), `backend/tests/test_leaders.py` (leaders' `vol_50d`, the blurb's `high_volume`), `backend/tests/test_benchmark.py` (SPY's `vol_50d`), `frontend/src/format.test.ts`, `LeadersTable.test.tsx` and `AiResearcher.test.tsx`. Each test failed before the code was written.

The three endpoints share `main.volume_averages`, which fetches each ticker's last 50 volumes before the rated date with `ROW_NUMBER()` and averages them with `rs.avg_volume_50d`. That's instead of a SQL `LATERAL` average, so the maths sits in one tested function. `compactVolume` shows thousands as whole numbers (`850K`) and millions and billions with one decimal (`12.3M`), as agreed.

Checked against the local database on 2026-12-01: MRNA's `vol_50d` is 16,075,069, the same as a direct `AVG` over its 50 bars before 2026-11-12, and its `high_volume` is exactly 1.4× that. SPY's is 44.8M. In Chrome the badge reads "Shaky market · Breadth 70% · High volume > 22.5M". Open: with the new column, the table is wider than its half of the layout at a 1422px window, so Close needs a sideways scroll (the scrollbar is hidden). Narrow windows have the same problem.

The owner decided on 2026-12-01 to keep the sideways scroll as it is, with no layout change.
