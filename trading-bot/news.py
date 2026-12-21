"""Resumen de noticias crypto para Telegram (ligero: solo usa requests).

Uso:
  python news.py            # titulares de las últimas 4h y envío a Telegram
  python news.py --dry-run  # muestra el mensaje sin enviar
"""
from __future__ import annotations

import argparse
import html
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

RSS_FEEDS = [
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
    "https://www.theblock.co/rss.xml",
    "https://decrypt.co/feed",
]
# Palabras que hacen un titular más relevante para el mercado.
KEYWORDS = {
    "bitcoin": 3, "btc": 3, "ether": 3, "eth": 2, "solana": 3, "sol ": 1,
    "hyperliquid": 4, "hype": 2, "etf": 3, "fed": 3, "powell": 3, "rate": 2,
    "cpi": 3, "inflation": 2, "sec": 2, "liquidat": 3, "hack": 3,
    "exploit": 3, "tariff": 2, "regulat": 2, "stablecoin": 1, "blackrock": 2,
    "whale": 1, "funding": 1, "open interest": 2, "treasury": 1,
}
UA = {"User-Agent": "perps-analysis-bot/1.0"}

def get_news(hours: float = 14, limit: int = 7, strict: bool = False) -> list[tuple[str, str, str]]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    items, seen = [], set()
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=UA, timeout=15)
            root = ET.fromstring(r.content)
        except Exception:
            continue
        src = re.sub(r"^www\.", "", url.split("/")[2])
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            pub = it.findtext("pubDate")
            try:
                when = parsedate_to_datetime(pub) if pub else None
            except Exception:
                when = None
            if when and when.tzinfo and when < cutoff:
                continue
            if strict and not (when and when.tzinfo):
                continue  # sin fecha fiable: evitar repetirlo en cada resumen
            key = title.lower()[:60]
            if not title or key in seen:
                continue
            seen.add(key)
            t = f" {title.lower()} "
            score = sum(w for k, w in KEYWORDS.items() if k in t)
            items.append((score, title, link, src))
    items.sort(key=lambda x: -x[0])
    return [(t, l, s) for sc, t, l, s in items[:limit] if sc > 0]


def news_message(news: list) -> str:
    if not news:
        return "📰 Sin titulares relevantes en las últimas horas."
    lines = ["📰 <b>Noticias clave</b>"]
    for t, l, s in news:
        lines.append(f"• <a href=\"{html.escape(l, quote=True)}\">{html.escape(t)}</a> "
                     f"<i>({html.escape(s)})</i>")
    return "\n".join(lines)


def tg(method: str, token: str, data: dict, files: dict | None = None) -> None:
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}",
                      data=data, files=files, timeout=30)
    if not r.ok:
        print(f"Telegram {method} error: {r.status_code} {r.text[:200]}", file=sys.stderr)
        r.raise_for_status()


def find_chat_id(token: str) -> str:
    """Si no hay TELEGRAM_CHAT_ID, usa el último chat que escribió al bot."""
    r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30)
    r.raise_for_status()
    for u in reversed(r.json().get("result", [])):
        m = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
        if m.get("chat", {}).get("id"):
            return str(m["chat"]["id"])
    sys.exit("No encuentro tu chat: escribe cualquier mensaje a tu bot en "
             "Telegram y vuelve a lanzar el workflow.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--hours", type=float, default=float(os.getenv("NEWS_HOURS", 4)))
    args = ap.parse_args()
    # Ventana exacta de N horas: cada resumen solo trae titulares nuevos.
    news = get_news(hours=args.hours, limit=8, strict=True)
    now = datetime.now(timezone.utc)
    head = f"🗞 <b>Noticias últimas {args.hours:g}h</b> · {now:%H:%M} UTC"
    if not news:
        print("Sin titulares relevantes nuevos: no se envía nada.")
        return
    text = head + "\n" + news_message(news).split("\n", 1)[1]
    if args.dry_run:
        print(text)
        return
    token = os.environ["TELEGRAM_TOKEN"]
    chat = os.getenv("TELEGRAM_CHAT_ID") or find_chat_id(token)
    night = now.hour in (22, 23, 0, 1, 2, 3, 4, 5)  # silencioso de noche
    tg("sendMessage", token, {"chat_id": chat, "text": text, "parse_mode": "HTML",
                              "disable_web_page_preview": "true",
                              "disable_notification": str(night).lower()})
    print(f"Enviado: {len(news)} titulares")


if __name__ == "__main__":
    main()
