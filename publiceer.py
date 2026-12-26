#!/usr/bin/env python3
"""Voegt een aflevering toe aan de podcast en maakt feed.xml en index.html opnieuw.

  python3 publiceer.py --mp3 <bestand.mp3> --info <info.json>   aflevering toevoegen (of die van dezelfde datum vervangen)
  python3 publiceer.py                                          alleen feed.xml en index.html opnieuw maken

info.json:
{"datum": "2026-12-27", "titel": "...", "samenvatting": "één of twee zinnen",
 "stukken": [{"titel": "...", "soort": "feitelijk|opinie van <naam>|verzonnen verhaal|nieuws",
              "bronnen": [{"titel": "...", "url": "https://..."}]}]}

De mp3 wordt omgezet naar mono 64 kbit/s. Alleen de nieuwste MAX_AFLEVERINGEN blijven online.
Alles in deze repository is openbaar.
"""
import argparse, datetime as dt, json, pathlib, re, subprocess, sys
from email.utils import format_datetime
from html import escape
from xml.sax.saxutils import escape as x, quoteattr as qa
from zoneinfo import ZoneInfo

HIER = pathlib.Path(__file__).resolve().parent
BASIS = "https://valkonetsander-cpu.github.io/sanders-ai-podcast/"
NAAM = "Sanders AI Podcast"
OVER = ("Elke dag een Nederlandse aflevering over nieuws, wetenschap, technologie, economie, "
        "geschiedenis en af en toe iets onverwachts. Geschreven en ingesproken door AI, met opening en slot door Sander zelf. Bronnen staan bij elke aflevering.")
MAX_AFLEVERINGEN = 60
LIJST = HIER / "afleveringen.json"
TZ = ZoneInfo("Europe/Amsterdam")


def duur(pad):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(pad)], text=True))


def controleer(info):
    dt.date.fromisoformat(info["datum"])
    for veld in ("titel", "samenvatting"):
        if not info[veld].strip():
            sys.exit(f"{veld} is leeg")
    for s in info["stukken"]:
        s["titel"], s["soort"]
        for b in s.get("bronnen", []):
            b["titel"]
            if not re.match(r"https?://", b["url"]):
                sys.exit(f"ongeldige link: {b['url']}")


def toevoegen(mp3, info):
    controleer(info)
    lijst = [a for a in json.loads(LIJST.read_text("utf-8")) if a["datum"] != info["datum"]]
    doel = HIER / "afleveringen" / f"{info['datum']}.mp3"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-map", "0:a:0", "-map_metadata", "-1", "-ac", "1",
                    "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "64k", "-metadata", f"title={info['titel']}",
                    "-metadata", f"artist={NAAM}", "-metadata", f"album={NAAM}", str(doel)], check=True)
    bron, uit = duur(mp3), duur(doel)
    if abs(bron - uit) > 1:
        sys.exit(f"duur klopt niet: {bron:.1f} s werd {uit:.1f} s")
    lijst.append({k: info[k] for k in ("datum", "titel", "samenvatting", "stukken")} | {
        "seconden": round(uit), "bytes": doel.stat().st_size,
        "gepubliceerd": dt.datetime.now(TZ).isoformat(timespec="seconds")})
    lijst.sort(key=lambda a: a["datum"], reverse=True)
    for oud in lijst[MAX_AFLEVERINGEN:]:
        (HIER / "afleveringen" / f"{oud['datum']}.mp3").unlink(missing_ok=True)
    LIJST.write_text(json.dumps(lijst[:MAX_AFLEVERINGEN], ensure_ascii=False, indent=1) + "\n", "utf-8")


def notities(a):
    h = f"<p>{escape(a['samenvatting'])}</p>"
    for s in a["stukken"]:
        h += f"<p><strong>{escape(s['titel'])}</strong> ({escape(s['soort'])})</p>"
        if s.get("bronnen"):
            h += "<ul>" + "".join(f'<li><a href="{escape(b["url"])}">{escape(b["titel"])}</a></li>'
                                  for b in s["bronnen"]) + "</ul>"
    return h


def bouw():
    lijst = json.loads(LIJST.read_text("utf-8"))
    items = ""
    for a in lijst:
        url = f"{BASIS}afleveringen/{a['datum']}.mp3"
        items += f"""  <item>
   <title>{x(a['titel'])}</title>
   <guid isPermaLink="false">sanders-ai-podcast-{a['datum']}</guid>
   <pubDate>{format_datetime(dt.datetime.fromisoformat(a['gepubliceerd']))}</pubDate>
   <description>{x(notities(a))}</description>
   <enclosure url={qa(url)} length="{a['bytes']}" type="audio/mpeg"/>
   <itunes:duration>{a['seconden']}</itunes:duration>
   <itunes:explicit>false</itunes:explicit>
  </item>
"""
    (HIER / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
 <channel>
  <title>{NAAM}</title>
  <link>{BASIS}</link>
  <atom:link href="{BASIS}feed.xml" rel="self" type="application/rss+xml"/>
  <description>{x(OVER)}</description>
  <language>nl</language>
  <itunes:author>{NAAM}</itunes:author>
  <itunes:image href="{BASIS}logo-uil.jpg"/>
  <image><url>{BASIS}logo-uil.jpg</url><title>{NAAM}</title><link>{BASIS}</link></image>
  <itunes:category text="Education"/>
  <itunes:explicit>false</itunes:explicit>
  <itunes:type>episodic</itunes:type>
{items} </channel>
</rss>
""", "utf-8")
    blokken = "".join(
        f"<article><h2>{escape(a['titel'])}</h2><small>{a['datum']} · {round(a['seconden'] / 60)} min</small>"
        f'<audio controls preload="none" src="afleveringen/{a["datum"]}.mp3"></audio>'
        f"<details><summary>Inhoud en bronnen</summary>{notities(a)}</details></article>" for a in lijst
    ) or "<p>De eerste aflevering komt eraan.</p>"
    (HIER / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{NAAM}</title><link rel="alternate" type="application/rss+xml" title="{NAAM}" href="feed.xml">
<style>body{{font:17px/1.55 system-ui,sans-serif;max-width:40rem;margin:0 auto;padding:1.5rem;background:#0d0d12;color:#fff6e6}}
a{{color:#ffd21f}}header img{{width:9rem;border-radius:1rem}}audio{{width:100%;margin:.6rem 0}}
article{{border-top:1px solid #2c2c3a;padding:1rem 0}}h2{{font-size:1.15rem;margin:0}}code{{word-break:break-all}}</style></head>
<body><header><img src="logo-uil.jpg" alt=""><h1>{NAAM}</h1><p>{escape(OVER)}</p>
<p>Volgen in je podcastapp via deze link:<br><code>{BASIS}feed.xml</code></p></header>
{blokken}</body></html>
""", "utf-8")
    print(f"{len(lijst)} aflevering(en) in de feed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mp3", type=pathlib.Path)
    p.add_argument("--info", type=pathlib.Path)
    a = p.parse_args()
    if bool(a.mp3) != bool(a.info):
        p.error("--mp3 en --info horen bij elkaar")
    if a.mp3:
        toevoegen(a.mp3, json.loads(a.info.read_text("utf-8")))
    bouw()
