"""Bot de análisis de perps: BTC, ETH, SOL, HYPE.

Saca velas, funding y open interest de la API pública de Hyperliquid,
calcula soportes/resistencias, EMAs y RSI, lee titulares por RSS y lo
envía todo a Telegram con un gráfico por moneda.

Uso:
  python bot.py            # análisis real y envío a Telegram
  python bot.py --dry-run  # análisis real, guarda en out/ sin enviar
  python bot.py --demo     # datos sintéticos (sin red), guarda en out/
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import requests  # noqa: E402

from news import find_chat_id, get_news, news_message, tg  # noqa: E402

OUT = Path(__file__).parent / "out"

COINS = os.getenv("COINS", "BTC,ETH,SOL,HYPE").split(",")
INTERVAL = os.getenv("INTERVAL", "4h")
HL_URL = "https://api.hyperliquid.xyz/info"


# ---------------------------------------------------------------- datos
def hl_post(payload: dict) -> object:
    for attempt in range(3):
        try:
            r = requests.post(HL_URL, json=payload, timeout=20)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def get_candles(coin: str, interval: str = INTERVAL, n: int = 300) -> pd.DataFrame:
    hours = {"1h": 1, "4h": 4, "1d": 24}[interval]
    end = int(time.time() * 1000)
    start = end - n * hours * 3600 * 1000
    raw = hl_post({"type": "candleSnapshot",
                   "req": {"coin": coin, "interval": interval,
                           "startTime": start, "endTime": end}})
    df = pd.DataFrame(raw)
    df = df.rename(columns={"t": "time", "o": "open", "h": "high",
                            "l": "low", "c": "close", "v": "volume"})
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = df[c].astype(float)
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    return df[["time", "open", "high", "low", "close", "volume"]].reset_index(drop=True)


def get_contexts() -> dict:
    meta, ctxs = hl_post({"type": "metaAndAssetCtxs"})
    out = {}
    for asset, ctx in zip(meta["universe"], ctxs):
        out[asset["name"]] = ctx
    return out


def demo_candles(coin: str, n: int = 300) -> pd.DataFrame:
    base = {"BTC": 95000, "ETH": 3400, "SOL": 190, "HYPE": 28}.get(coin, 100)
    rng = np.random.default_rng(abs(hash(coin)) % 2**32)
    rets = rng.normal(0, 0.012, n) + 0.004 * np.sin(np.arange(n) / 25)
    close = base * np.exp(np.cumsum(rets))
    open_ = np.r_[close[0], close[:-1]]
    spread = np.abs(rng.normal(0, 0.006, n)) * close
    high = np.maximum(open_, close) + spread
    low = np.minimum(open_, close) - spread
    t = pd.date_range(end=datetime.now(timezone.utc), periods=n, freq="4h")
    return pd.DataFrame({"time": t, "open": open_, "high": high, "low": low,
                         "close": close, "volume": rng.uniform(1, 5, n) * 1e3})


def demo_context(df: pd.DataFrame) -> dict:
    px = df["close"].iloc[-1]
    return {"markPx": str(px), "funding": "0.0000125", "openInterest": "1000",
            "prevDayPx": str(df["close"].iloc[-7]), "dayNtlVlm": "500000000"}


# ---------------------------------------------------------- indicadores
def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(),
                    (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def levels(df: pd.DataFrame, window: int = 5, max_each: int = 3) -> tuple[list, list]:
    """Soportes y resistencias a partir de pivots (fractales) agrupados.

    Un nivel con más toques pesa más. Devuelve (soportes, resistencias)
    ordenados por cercanía al precio actual: [(precio, toques), ...].
    """
    h, l = df["high"].values, df["low"].values
    piv = []
    for i in range(window, len(df) - window):
        if h[i] == h[i - window:i + window + 1].max():
            piv.append(h[i])
        if l[i] == l[i - window:i + window + 1].min():
            piv.append(l[i])
    if not piv:
        return [], []
    tol = float(atr(df).iloc[-1]) * 0.6
    piv.sort()
    clusters: list[list[float]] = [[piv[0]]]
    for p in piv[1:]:
        if p - np.mean(clusters[-1]) <= tol:
            clusters[-1].append(p)
        else:
            clusters.append([p])
    lv = [(float(np.mean(c)), len(c)) for c in clusters]
    px = float(df["close"].iloc[-1])
    sup = sorted([x for x in lv if x[0] < px], key=lambda x: px - x[0])[:max_each]
    res = sorted([x for x in lv if x[0] > px], key=lambda x: x[0] - px)[:max_each]
    return sup, res


def analyze(coin: str, df: pd.DataFrame, ctx: dict) -> dict:
    c = df["close"]
    df["ema20"], df["ema50"], df["ema200"] = ema(c, 20), ema(c, 50), ema(c, 200)
    df["rsi"] = rsi(c)
    px = float(c.iloc[-1])
    e20, e50, e200 = (float(df[k].iloc[-1]) for k in ("ema20", "ema50", "ema200"))
    r = float(df["rsi"].iloc[-1])
    a = float(atr(df).iloc[-1])
    sup, res = levels(df)

    funding = float(ctx.get("funding", 0))  # por hora en Hyperliquid
    funding_apr = funding * 24 * 365 * 100
    oi_usd = float(ctx.get("openInterest", 0)) * float(ctx.get("markPx", px))
    prev = float(ctx.get("prevDayPx", px)) or px
    chg24 = (px / prev - 1) * 100

    score = 0
    score += 1 if px > e50 else -1
    score += 1 if px > e200 else -1
    score += 1 if e20 > e50 else -1
    score += 1 if df["ema20"].iloc[-1] > df["ema20"].iloc[-6] else -1
    if r > 70:
        score -= 1
    elif r < 30:
        score += 1
    if funding_apr > 30:   # longs muy cargados: riesgo de squeeze bajista
        score -= 1
    elif funding_apr < -10:  # shorts cargados: riesgo de squeeze alcista
        score += 1

    bias = "ALCISTA" if score >= 2 else "BAJISTA" if score <= -2 else "NEUTRAL"
    return {"coin": coin, "px": px, "chg24": chg24, "ema20": e20, "ema50": e50,
            "ema200": e200, "rsi": r, "atr": a, "sup": sup, "res": res,
            "funding_apr": funding_apr, "oi_usd": oi_usd, "bias": bias,
            "score": score}


# ------------------------------------------------------------- formato
def fp(x: float) -> str:
    if x >= 1000:
        return f"{x:,.0f}"
    if x >= 10:
        return f"{x:,.2f}"
    return f"{x:,.4f}"


def scenarios(a: dict, tf: str = INTERVAL) -> list[str]:
    px, sup, res, atr_ = a["px"], a["sup"], a["res"], a["atr"]
    lines = []
    if res:
        r1 = res[0][0]
        tgt = res[1][0] if len(res) > 1 else r1 + 2 * atr_
        lines.append(f"🟢 Cierre {tf} por encima de {fp(r1)} → objetivo {fp(tgt)}")
    if sup:
        s1 = sup[0][0]
        tgt = sup[1][0] if len(sup) > 1 else s1 - 2 * atr_
        lines.append(f"🔴 Pérdida de {fp(s1)} → objetivo {fp(tgt)}")
    if a["bias"] == "ALCISTA" and sup:
        lines.append(f"Idea long: en retroceso a {fp(sup[0][0])}, stop bajo "
                     f"{fp(sup[0][0] - atr_)} (1 ATR)")
    elif a["bias"] == "BAJISTA" and res:
        lines.append(f"Idea short: en rebote a {fp(res[0][0])}, stop sobre "
                     f"{fp(res[0][0] + atr_)} (1 ATR)")
    else:
        lines.append("Sin ventaja clara: esperar ruptura confirmada o no operar.")
    return lines


def caption(a: dict) -> str:
    e = {"ALCISTA": "🟢", "BAJISTA": "🔴", "NEUTRAL": "⚪"}[a["bias"]]
    sup = " / ".join(f"{fp(p)} ({n}x)" for p, n in a["sup"]) or "—"
    res = " / ".join(f"{fp(p)} ({n}x)" for p, n in a["res"]) or "—"
    fund_note = ""
    if a["funding_apr"] > 30:
        fund_note = " ⚠️ longs pagan caro"
    elif a["funding_apr"] < -10:
        fund_note = " ⚠️ shorts pagan"
    txt = [
        f"<b>{a['coin']}-PERP</b>  {fp(a['px'])}  ({a['chg24']:+.2f}% 24h)",
        f"Sesgo {INTERVAL}: {e} <b>{a['bias']}</b> (score {a['score']:+d})",
        f"Resistencias: {res}",
        f"Soportes: {sup}",
        f"RSI {a['rsi']:.0f} · ATR {fp(a['atr'])} · "
        f"EMA200 {'por encima' if a['px'] > a['ema200'] else 'por debajo'}",
        f"Funding {a['funding_apr']:+.1f}% APR{fund_note} · OI ${a['oi_usd'] / 1e6:,.0f}M",
        "",
        *scenarios(a),
    ]
    return "\n".join(txt)


def chart(df: pd.DataFrame, a: dict, path: Path, tf: str = INTERVAL) -> None:
    d = df.tail(150).reset_index(drop=True)
    plt.style.use("dark_background")
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True,
                                  gridspec_kw={"height_ratios": [3.2, 1]})
    fig.patch.set_facecolor("#0e1117")
    for x in (ax, ax2):
        x.set_facecolor("#0e1117")
        x.grid(alpha=0.12)
    up = d["close"] >= d["open"]
    col = np.where(up, "#26a69a", "#ef5350")
    ax.vlines(d.index, d["low"], d["high"], color=col, linewidth=0.8)
    ax.bar(d.index, (d["close"] - d["open"]).abs().clip(lower=d["close"] * 1e-4),
           bottom=np.minimum(d["open"], d["close"]), color=col, width=0.7)
    for k, c in (("ema20", "#f5c542"), ("ema50", "#42a5f5"), ("ema200", "#ab47bc")):
        ax.plot(d.index, d[k], color=c, linewidth=1.1, label=k.upper())
    for p, n in a["res"]:
        ax.axhline(p, color="#ef5350", linestyle="--", linewidth=0.9, alpha=0.8)
        ax.text(len(d) + 0.5, p, f"R {fp(p)}", color="#ef5350", va="center", fontsize=8)
    for p, n in a["sup"]:
        ax.axhline(p, color="#26a69a", linestyle="--", linewidth=0.9, alpha=0.8)
        ax.text(len(d) + 0.5, p, f"S {fp(p)}", color="#26a69a", va="center", fontsize=8)
    ax.axhline(a["px"], color="white", linewidth=0.6, alpha=0.5)
    name = a.get("name", f"{a['coin']}-PERP")
    ax.set_title(f"{name} · {tf} · {fp(a['px'])} · sesgo {a['bias']}",
                 loc="left", fontsize=12)
    ax.legend(loc="upper left", fontsize=8, framealpha=0.2)
    ax.set_xlim(-1, len(d) + 8)
    ax2.plot(d.index, d["rsi"], color="#f5c542", linewidth=1)
    ax2.axhline(70, color="#ef5350", linewidth=0.6, linestyle=":")
    ax2.axhline(30, color="#26a69a", linewidth=0.6, linestyle=":")
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("RSI")
    ticks = list(range(0, len(d), 25))
    ax2.set_xticks(ticks)
    ax2.set_xticklabels([d["time"][i].strftime("%d %b") for i in ticks], fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor=fig.get_facecolor())
    plt.close(fig)


def summary_message(results: list[dict]) -> str:
    now = datetime.now(timezone.utc).strftime("%d/%m %H:%M UTC")
    lines = [f"📊 <b>Resumen perps · {now}</b>"]
    for a in results:
        e = {"ALCISTA": "🟢", "BAJISTA": "🔴", "NEUTRAL": "⚪"}[a["bias"]]
        lines.append(f"{e} {a['coin']}: {fp(a['px'])} ({a['chg24']:+.1f}%) · "
                     f"funding {a['funding_apr']:+.0f}% APR")
    lines += ["",
              "🛡 <b>Reglas</b>: apalancamiento ≤3x · riesgo ≤1% por operación · "
              "stop al abrir · margen aislado.",
              "<i>Análisis técnico automático, no consejo financiero. "
              "Ningún sistema predice el precio.</i>"]
    return "\n".join(lines)


# --------------------------------------------------------------- telegram
def send_all(token: str, chat: str, summary: str, posts: list, news: str) -> None:
    tg("sendMessage", token, {"chat_id": chat, "text": summary, "parse_mode": "HTML"})
    for img, cap in posts:
        rest = ""
        if len(cap) > 1024:  # límite de Telegram: el resto va en un mensaje aparte
            cut = cap.rfind("\n\n", 0, 1024)
            cap, rest = cap[:cut], cap[cut + 2:]
        with open(img, "rb") as f:
            tg("sendPhoto", token, {"chat_id": chat, "caption": cap,
                                    "parse_mode": "HTML"}, {"photo": f})
        if rest:
            tg("sendMessage", token, {"chat_id": chat, "text": rest, "parse_mode": "HTML"})
    tg("sendMessage", token, {"chat_id": chat, "text": news, "parse_mode": "HTML",
                              "disable_web_page_preview": "true"})


# ------------------------------------------------------------------ macro
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{}"
MACRO = {"ES=F": "S&P 500 (fut.)", "NQ=F": "Nasdaq 100 (fut.)",
         "^VIX": "VIX", "DX-Y.NYB": "DXY (dólar)"}


def yahoo(symbol: str, interval: str = "1d", rng: str = "2y") -> pd.DataFrame:
    r = requests.get(YAHOO.format(symbol), params={"interval": interval, "range": rng},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({"time": pd.to_datetime(res["timestamp"], unit="s", utc=True),
                       "open": q["open"], "high": q["high"], "low": q["low"],
                       "close": q["close"], "volume": q.get("volume")})
    return df.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)


def macro_report(demo: bool = False) -> tuple[Path, str] | None:
    """S&P 500 con niveles y sesgo diario + Nasdaq, VIX, DXY y correlación con BTC."""
    try:
        if demo:
            es = demo_candles("ES", 300)
            es[["open", "high", "low", "close"]] *= 6000 / es["close"].iloc[-1]
            others = {k: demo_candles(k, 60) for k in ("NQ=F", "^VIX", "DX-Y.NYB")}
            btc = demo_candles("BTC", 60)
        else:
            es = yahoo("ES=F")
            others = {k: yahoo(k, rng="3mo") for k in ("NQ=F", "^VIX", "DX-Y.NYB")}
            btc = get_candles("BTC", "1d", 90)
    except Exception as e:
        print(f"macro: error {e}", file=sys.stderr)
        return None
    prev = float(es["close"].iloc[-2])
    a = analyze("SPX", es, {"prevDayPx": prev})
    a["name"] = "S&P 500 (futuros ES)"
    img = OUT / "SPX.png"
    chart(es, a, img, tf="1d")

    def chg(df: pd.DataFrame) -> float:
        return (df["close"].iloc[-1] / df["close"].iloc[-2] - 1) * 100

    vix = float(others["^VIX"]["close"].iloc[-1])
    vix_txt = "calma" if vix < 15 else "normal" if vix < 20 else "tensión" if vix < 30 else "pánico"
    dxy_chg = chg(others["DX-Y.NYB"])
    # Correlación 30 días de rendimientos diarios BTC vs S&P (por fecha).
    b = btc.groupby(btc["time"].dt.date)["close"].last().pct_change()
    e_ = es.groupby(es["time"].dt.date)["close"].last().pct_change()
    j = pd.concat([b, e_], axis=1, join="inner").dropna().tail(30)
    corr = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) > 10 else float("nan")
    corr_txt = ("sin datos suficientes" if np.isnan(corr) else "alta: BTC sigue a la bolsa" if corr > 0.5 else
                "media" if corr > 0.2 else "baja: BTC va por libre")

    risk = a["score"] + (1 if vix < 18 else -1 if vix > 22 else 0) + (-1 if dxy_chg > 0.3 else 1 if dxy_chg < -0.3 else 0)
    lectura = ("🟢 Risk-on: viento a favor para BTC" if risk >= 2 else
               "🔴 Risk-off: viento en contra para BTC" if risk <= -2 else
               "⚪ Macro neutral: manda el propio flujo de crypto")
    e = {"ALCISTA": "🟢", "BAJISTA": "🔴", "NEUTRAL": "⚪"}[a["bias"]]
    sup = " / ".join(fp(p) for p, _ in a["sup"]) or "—"
    res = " / ".join(fp(p) for p, _ in a["res"]) or "—"
    cap = "\n".join([
        f"<b>🏛 S&amp;P 500 (futuros ES)</b>  {fp(a['px'])}  ({a['chg24']:+.2f}%)",
        f"Sesgo diario: {e} <b>{a['bias']}</b> (score {a['score']:+d}) · RSI {a['rsi']:.0f}",
        f"Resistencias: {res}",
        f"Soportes: {sup}",
        f"Nasdaq {chg(others['NQ=F']):+.2f}% · VIX {vix:.1f} ({vix_txt}) · DXY {dxy_chg:+.2f}%",
        f"Correlación BTC–S&amp;P 30d: {corr:+.2f} ({corr_txt})",
        "",
        *scenarios(a, tf="diario"),
        "",
        f"<b>Lectura para BTC:</b> {lectura}",
    ])
    return img, cap


# -------------------------------------------------------------- posiciones
POS_FILE = Path(__file__).parent / "positions.json"


def load_positions() -> dict:
    if not POS_FILE.exists():
        return {}
    import json
    data = json.loads(POS_FILE.read_text(encoding="utf-8"))
    return {p["coin"]: p for p in data.get("positions", [])}


def position_text(a: dict, p: dict) -> str:
    """Estado de una posición long y sugerencias (contexto, no órdenes)."""
    px, entry, size, liq = a["px"], p["entry"], p["size"], p["liq"]
    sign = 1 if p.get("side", "long") == "long" else -1
    pnl = (px - entry) * size * sign
    pnl_pct = pnl / p["collateral"] * 100
    dist_liq = (px - liq) / px * 100 * sign
    notional = px * size
    lines = [f"💼 <b>Tu {p['side']} {p['leverage']}x</b> ({p.get('venue', '')}): "
             f"PnL ≈ {pnl:+,.2f}$ ({pnl_pct:+.0f}% s/colateral)",
             f"Liquidación {fp(liq)} → a {dist_liq:.1f}% del precio"]
    if a["sup"]:
        s1 = a["sup"][0][0]
        stop = s1 - a["atr"]
        lines.append(f"Nivel que invalida el hold: cierre 4h bajo {fp(s1)}")
        if stop > liq:
            risk = (px - stop) * size
            lines.append(f"Stop técnico posible: {fp(stop)} (arriesgas ≈ {risk:,.0f}$ "
                         f"de lo actual, pero proteges el resto)")
    if p["leverage"] > 5:
        extra = notional / 3 - p["collateral"]
        lines.append(f"⚠️ {p['leverage']}x es alto para holdear: con ≈ {extra:,.0f}$ "
                     f"más de colateral bajarías a 3x y alejarías la liquidación.")
    lines.append("<i>Sugerencias como contexto; la decisión es tuya.</i>")
    return "\n".join(lines)


def bearish_signals(coin: str, df: pd.DataFrame, ctx: dict, p: dict | None,
                    spx_chg: float | None) -> list[str]:
    """Señales muy bajistas en la última vela 4h CERRADA."""
    d = df.iloc[:-1].copy()  # la última vela de la API aún está abierta
    c = d["close"]
    d["ema20"], d["ema50"], d["ema200"] = ema(c, 20), ema(c, 50), ema(c, 200)
    d["rsi"] = rsi(c)
    last, prev = d.iloc[-1], d.iloc[-2]
    sig = []
    sup, _ = levels(d.iloc[:-1])  # niveles previos a la vela que acaba de cerrar
    below = [x for x in sup if x[0] < prev["close"]]
    if below and last["close"] < below[0][0] <= prev["close"]:
        sig.append(f"Cierre 4h bajo el soporte {fp(below[0][0])} ({below[0][1]} toques)")
    if prev["ema20"] >= prev["ema50"] and last["ema20"] < last["ema50"] and last["rsi"] < 45:
        sig.append(f"Cruce bajista EMA20/50 con RSI débil ({last['rsi']:.0f})")
    if prev["close"] >= prev["ema200"] and last["close"] < last["ema200"]:
        sig.append(f"Pierde la EMA200 4h ({fp(last['ema200'])})")
    apr = float(ctx.get("funding", 0)) * 24 * 365 * 100
    if apr > 50:
        sig.append(f"Funding extremo +{apr:.0f}% APR: longs saturados, riesgo de barrida")
    if spx_chg is not None and spx_chg < -2:
        sig.append(f"S&amp;P 500 cae {spx_chg:.1f}% hoy: risk-off fuerte")
    if p:
        dist = (last["close"] - p["liq"]) / last["close"] * 100
        if dist < 10:
            sig.insert(0, f"🚨 Precio a solo {dist:.1f}% de tu liquidación ({fp(p['liq'])})")
    return sig


def alerts_main(demo: bool, dry: bool) -> None:
    positions = load_positions()
    if not positions:
        print("Sin posiciones en positions.json")
        return
    ctxs = {} if demo else get_contexts()
    spx_chg = None
    if not demo:
        try:
            es = yahoo("ES=F", rng="5d")
            spx_chg = (es["close"].iloc[-1] / es["close"].iloc[-2] - 1) * 100
        except Exception as e:
            print(f"S&P: error {e}", file=sys.stderr)
    blocks = []
    for coin, p in positions.items():
        try:
            df = demo_candles(coin) if demo else get_candles(coin, "4h", 300)
            if demo:  # fuerza un caso cercano a liquidación para probar
                p = {**p, "liq": float(df["close"].iloc[-2]) * 0.95}
            ctx = demo_context(df) if demo else ctxs.get(coin, {})
            sig = bearish_signals(coin, df, ctx, p, spx_chg)
        except Exception as e:
            print(f"{coin}: error {e}", file=sys.stderr)
            continue
        if sig:
            a = analyze(coin, df, ctx)
            blocks.append(f"<b>{coin}</b> {fp(a['px'])}\n" + "\n".join(f"• {x}" for x in sig)
                          + "\n" + position_text(a, p))
    if not blocks:
        print("Sin señales muy bajistas: no se envía nada.")
        return
    text = ("🚨 <b>ALERTA BAJISTA en tus posiciones</b>\n\n" + "\n\n".join(blocks)
            + "\n\n<i>Señal técnica, no certeza. Si tu idea es holdear, revisa al menos "
              "stop y apalancamiento.</i>")
    if demo or dry:
        print(text)
        return
    token = os.environ["TELEGRAM_TOKEN"]
    chat = os.getenv("TELEGRAM_CHAT_ID") or find_chat_id(token)
    tg("sendMessage", token, {"chat_id": chat, "text": text, "parse_mode": "HTML"})
    print(f"Alerta enviada: {len(blocks)} posiciones")


# ------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--alerts", action="store_true", help="solo alertas de posiciones")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.alerts:
        alerts_main(args.demo, args.dry_run)
        return
    positions = load_positions()

    ctxs = {} if args.demo else get_contexts()
    results, posts = [], []
    for coin in COINS:
        coin = coin.strip()
        try:
            df = demo_candles(coin) if args.demo else get_candles(coin)
            ctx = demo_context(df) if args.demo else ctxs.get(coin, {})
            a = analyze(coin, df, ctx)
        except Exception as e:  # una moneda que falla no tumba el resto
            print(f"{coin}: error {e}", file=sys.stderr)
            continue
        img = OUT / f"{coin}.png"
        chart(df, a, img)
        results.append(a)
        cap = caption(a)
        if coin in positions:
            cap += "\n\n" + position_text(a, positions[coin])
        posts.append((img, cap))

    try:
        macro = macro_report(args.demo)
    except Exception as e:  # la macro nunca bloquea el informe crypto
        print(f"macro: error {e}", file=sys.stderr)
        macro = None
    if macro:
        posts.insert(0, macro)
    news = news_message([] if args.demo else get_news())
    summary = summary_message(results)

    if args.demo or args.dry_run:
        text = summary + "\n\n" + "\n\n".join(c for _, c in posts) + "\n\n" + news
        (OUT / "report.txt").write_text(text, encoding="utf-8")
        print(text)
        return

    token = os.environ["TELEGRAM_TOKEN"]
    chat = os.getenv("TELEGRAM_CHAT_ID") or find_chat_id(token)
    send_all(token, chat, summary, posts, news)
    print(f"Enviado: {len(posts)} gráficos")


if __name__ == "__main__":
    main()
