#!/bin/bash
# Laat Gemini een opdracht inspreken via GitHub Actions en haal de audio op.
#   stem_ophalen.sh <opdracht.json> <uitvoermap>
# opdracht.json: {"stem": "Charon", "stijl": "...", "blokken": ["tekst", {"tekst": "...", "stijl": "..."}]}
set -u
R=repos/valkonetsander-cpu/sanders-ai-podcast; mkdir -p "$2"
laatste() { gh api "$R/actions/workflows/stem.yml/runs?per_page=1" --jq '.workflow_runs[0]|"\(.id) \(.status) \(.conclusion)"'; }
oud=$(laatste | cut -d' ' -f1)
python3 -c 'import json,sys; o=json.load(open(sys.argv[1])); print(json.dumps({"ref":"main","inputs":{"opdracht":json.dumps(o,ensure_ascii=False)}}))' "$1" > "$2/verzoek.json" || exit 1
gh api -X POST $R/actions/workflows/stem.yml/dispatches --input "$2/verzoek.json" || exit 1
id=; for i in $(seq 45); do sleep 12; read -r id st uitslag <<< "$(laatste)"; [ "$id" != "$oud" ] && [ "$st" = completed ] && break; done
echo "run $id: $st $uitslag"
a=$(gh api $R/releases/tags/stem --jq '.assets[]|select(.name=="stem.zip").id') || exit 1
gh api -H "Accept: application/octet-stream" "$R/releases/assets/$a" > "$2/stem.zip" && python3 -I -m zipfile -e "$2/stem.zip" "$2" || exit 1
[ "$(cat "$2/run_id.txt")" = "$id" ] || { echo "Opname hoort niet bij deze run"; exit 1; }
cat "$2/verslag.json"; [ "$uitslag" = success ]
