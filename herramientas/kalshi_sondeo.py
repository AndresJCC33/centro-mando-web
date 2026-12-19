"""Sondeo de Kalshi y Polymarket (solo lectura): qué series deportivas hay, qué traen y cómo se nombran los juegos.
Uso: python herramientas/kalshi_sondeo.py"""
import json
import sys
import urllib.request

BASES = ["https://api.elections.kalshi.com/trade-api/v2", "https://external-api.kalshi.com/trade-api/v2"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "centro-mando/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def kalshi():
    base = None
    for b in BASES:
        try:
            d = get(b + "/markets?limit=1")
            print("Kalshi responde en", b, "| claves:", list(d.keys()))
            base = b
            break
        except Exception as e:  # noqa: BLE001
            print("Kalshi NO responde en", b, type(e).__name__, e)
    if not base:
        return
    # series de deportes
    try:
        d = get(base + "/series?category=Sports")
        ss = d.get("series") or []
        print("series de deportes:", len(ss))
        juegos = [s for s in ss if "GAME" in s.get("ticker", "") or "game" in (s.get("title") or "").lower()]
        for s in juegos[:200]:
            print("  ", s.get("ticker"), "|", s.get("title"), "|", s.get("frequency"), "|", ",".join(s.get("tags") or []))
    except Exception as e:  # noqa: BLE001
        print("series:", type(e).__name__, e)
    for t in ["KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAMBGAME", "KXNCAAFGAME", "KXNCAABGAME", "KXEPLGAME", "KXLALIGAGAME",
              "KXUCLGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME", "KXUELGAME", "KXMLSGAME", "KXEFLCHAMPIONSHIPGAME"]:
        try:
            d = get(base + f"/markets?series_ticker={t}&status=open&limit=200")
            ms = d.get("markets") or []
            ev = sorted({m.get("event_ticker") for m in ms})
            print(f"{t}: {len(ms)} mercados abiertos, {len(ev)} eventos; ej.: {ev[:4]}")
            if ms:
                m = ms[0]
                print("   campos:", sorted(m.keys()))
                for m in ms[:3]:
                    print("   ", {k: m.get(k) for k in ("ticker", "event_ticker", "title", "subtitle", "yes_sub_title", "no_sub_title", "yes_bid",
                                                     "yes_ask", "yes_bid_dollars", "yes_ask_dollars", "last_price", "volume", "volume_fp", "volume_24h",
                                                     "volume_24h_fp", "open_interest", "open_interest_fp", "liquidity", "liquidity_dollars",
                                                     "expected_expiration_time", "close_time", "occurrence_datetime")})
        except Exception as e:  # noqa: BLE001
            print(t, type(e).__name__, e)
    try:
        d = get(base + "/events?series_ticker=KXNBAGAME&status=open&limit=5")
        for e in (d.get("events") or [])[:3]:
            print("evento:", {k: e.get(k) for k in ("event_ticker", "title", "sub_title", "strike_date", "category", "series_ticker")})
    except Exception as e:  # noqa: BLE001
        print("events:", type(e).__name__, e)


def polymarket():
    try:
        d = get("https://gamma-api.polymarket.com/sports")
        print("Polymarket /sports:", len(d), [x.get("sport") for x in d][:80])
        nba = next((x for x in d if x.get("sport") == "nba"), None)
        print("  nba:", nba)
    except Exception as e:  # noqa: BLE001
        print("Polymarket sports:", type(e).__name__, e)
    try:
        d = get("https://gamma-api.polymarket.com/events?series_id=10345&closed=false&limit=5")
        for e in d[:3]:
            print("  evento:", {k: e.get(k) for k in ("slug", "title", "startDate", "endDate", "volume", "liquidity", "closed")})
    except Exception as e:  # noqa: BLE001
        print("Polymarket events:", type(e).__name__, e)
    try:
        d = get("https://gamma-api.polymarket.com/events?slug=nba-orl-atl-2026-12-19")
        for e in d[:1]:
            print("  ORL-ATL:", {k: e.get(k) for k in ("slug", "title", "volume", "volume24hr", "liquidity", "startTime", "gameStartTime")})
            for m in (e.get("markets") or [])[:4]:
                print("    mercado:", {k: m.get(k) for k in ("question", "sportsMarketType", "outcomes", "outcomePrices", "volume", "volumeNum", "liquidityNum", "bestBid", "bestAsk", "gameStartTime")})
    except Exception as e:  # noqa: BLE001
        print("Polymarket ORL-ATL:", type(e).__name__, e)


def series_todas():
    b = BASES[0]
    d = get(b + "/series?category=Sports")
    ss = d.get("series") or []
    import re
    pat = re.compile(r"(GAME|MATCH)$")
    for s in sorted(ss, key=lambda s: s.get("ticker", "")):
        t = s.get("ticker", "")
        tags = ",".join(s.get("tags") or [])
        if pat.search(t) and any(k in tags for k in ("Soccer", "Basketball", "Football", "Hockey", "Baseball")):
            print("S", t, "|", s.get("title"), "|", tags)


if __name__ == "__main__":
    if "series" in sys.argv[1:]:
        series_todas()
        sys.exit(0)
    kalshi()
    if "poly" in sys.argv[1:] or not sys.argv[1:]:
        polymarket()
