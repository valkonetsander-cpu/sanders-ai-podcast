#!/usr/bin/env python3
"""Laat Gemini tekst inspreken. Draait in GitHub Actions (.github/workflows/stem.yml).

Leest de opdracht uit OPDRACHT (JSON: stem, stijl, blokken, optioneel model) en de sleutel uit
GEMINI_API_KEY. Schrijft per blok een audiobestand en verslag.json in de opgegeven map.
"""
import base64, json, os, pathlib, sys, time, urllib.error, urllib.request

MAX_BLOKKEN, MAX_AANVRAGEN = 20, 30
MODELLEN = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
uit = pathlib.Path(sys.argv[1]); uit.mkdir(parents=True, exist_ok=True)
sleutel = os.environ.get("GEMINI_API_KEY", "").strip()
verslag = {"blokken": [], "aanvragen": 0}


def klaar(code):
    (uit / "verslag.json").write_text(json.dumps(verslag, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(verslag, ensure_ascii=False, indent=1))
    sys.exit(code)


if not sleutel:
    verslag["fout"] = "geheim GEMINI_API_KEY ontbreekt of is leeg"
    klaar(1)
opdracht = json.loads(os.environ["OPDRACHT"])
model, blokken = opdracht.get("model", MODELLEN[0]), opdracht["blokken"]
if model not in MODELLEN or not 0 < len(blokken) <= MAX_BLOKKEN:
    verslag["fout"] = "onbekend model of verkeerd aantal blokken"
    klaar(1)

for i, blok in enumerate(blokken):
    tekst, stijl = (blok, opdracht["stijl"]) if isinstance(blok, str) else (blok["tekst"], blok.get("stijl", opdracht["stijl"]))
    # De stijl hoort in speech_metadata; in de tekst zelf wordt alles letterlijk voorgelezen.
    inhoud = {"type": "text", "text": tekst}
    if stijl:
        inhoud["annotations"] = [{"type": "speech_metadata", "style": stijl}]
    body = json.dumps({"model": model, "input": [{"type": "user_input", "content": [inhoud]}],
                       "response_format": {"type": "audio"},
                       "generation_config": {"speech_config": [{"voice": opdracht.get("stem", "Charon")}]}}).encode()
    r = {"blok": i, "tekens": len(tekst)}
    for poging in range(3):
        if verslag["aanvragen"] >= MAX_AANVRAGEN:
            r["fout"] = "maximum aantal aanvragen bereikt"
            break
        verslag["aanvragen"] += 1
        try:
            q = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions",
                                       body, {"Content-Type": "application/json", "x-goog-api-key": sleutel})
            antwoord = json.load(urllib.request.urlopen(q, timeout=600))
            d = [c for stap in antwoord["steps"] for c in stap.get("content", []) if c.get("type") == "audio"]
            data = base64.b64decode(d[0]["data"])
            if len(d) > 1:
                r["let_op"] = f"{len(d)} audiodelen, alleen het eerste bewaard"
            r.pop("fout", None)
            r |= {"bestand": f"{i:02d}." + ("wav" if data[:4] == b"RIFF" else "pcm"), "soort": d[0].get("mime_type"), "bytes": len(data)}
            (uit / r["bestand"]).write_bytes(data)
            break
        except urllib.error.HTTPError as e:
            r["fout"] = f"HTTP {e.code}: " + e.read().decode("utf-8", "replace").replace(sleutel, "***")[:1500]
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (KeyError, IndexError, OSError, ValueError) as e:
            r["fout"] = f"{type(e).__name__}: {e}".replace(sleutel, "***")[:500]
        time.sleep(30 * (poging + 1))
    verslag["blokken"].append(r)
klaar(1 if any("fout" in b for b in verslag["blokken"]) else 0)
