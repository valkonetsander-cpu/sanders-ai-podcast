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
    prompt = ("Lees alleen de tekst onder TRANSCRIPT hardop voor. Lees de regieaanwijzingen niet voor.\n\n"
              f"### REGIEAANWIJZINGEN\n{stijl}\n\n### TRANSCRIPT\n{tekst}")
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {
        "responseModalities": ["AUDIO"],
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": opdracht.get("stem", "Charon")}}}}}).encode()
    r = {"blok": i, "tekens": len(tekst)}
    for poging in range(3):
        if verslag["aanvragen"] >= MAX_AANVRAGEN:
            r["fout"] = "maximum aantal aanvragen bereikt"
            break
        verslag["aanvragen"] += 1
        try:
            q = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                       body, {"Content-Type": "application/json", "x-goog-api-key": sleutel})
            antwoord = json.load(urllib.request.urlopen(q, timeout=600))
            d = antwoord["candidates"][0]["content"]["parts"][0]["inlineData"]
            data = base64.b64decode(d["data"])
            r.pop("fout", None)
            r |= {"bestand": f"{i:02d}." + ("wav" if data[:4] == b"RIFF" else "pcm"), "soort": d.get("mimeType"), "bytes": len(data)}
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
