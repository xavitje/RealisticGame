---
name: gemini
description: Schakel Gemini (Google AI Pro, via de Antigravity CLI `agy`) in als read-only hulp voor grote leesklussen, een tweede mening op een plan of diff, of zoekwerk op internet. Gebruik als Rafi zegt "vraag Gemini ..." of als een taak duidelijk past in de Gemini-kolom hieronder.
---

# Gemini als hulp

Claude blijft de baas. Gemini leest en adviseert alleen; Claude beslist en schrijft alle wijzigingen zelf, zodat er nooit twee agents tegelijk in de repo schrijven.

## Aanroepen

`agy` staat in `C:\Users\rafie\AppData\Local\agy\bin\agy.exe` (versie 1.5.22 getest). Roep hem aan vanuit de Bash-tool, altijd zo:

```bash
AGY="/c/Users/rafie/AppData/Local/agy/bin/agy.exe"
OUT="$TEMP/gemini_$(date +%s).txt"
cd "$TEMP" && timeout 300 "$AGY" -p "<opdracht>" --model gemini-4-neon-high --mode plan --sandbox \
  --add-dir "D:/RealisticGame/<map1>" --add-dir "D:/RealisticGame/<map2>" \
  </dev/null >"$OUT" 2>&1; echo "rc=$?"; cat "$OUT"
```

- **`</dev/null` is verplicht.** Met een open stdin blijft `agy -p` na het antwoord hangen (de bekende subprocess-bug). Met stdin dicht stopt hij netjes.
- **Time-out:** `timeout 300` (5 min) normaal, `timeout 600` voor grote analyses. Zet de Bash-tool-timeout iets hoger. Reken op ±45 s opstarttijd, ook voor een korte vraag.
- **Werkmap `$TEMP`, niet de repo.** Geef alleen de mappen mee die Gemini echt nodig heeft met `--add-dir`. Zo ziet hij de rest van de repo niet.
- **`--model gemini-…` altijd meegeven.** `agy` biedt ook Claude-modellen aan; zonder `--model` weet je niet zeker dat je Gemini krijgt. `agy models` toont de lijst.
- **`--mode plan --sandbox`** houdt hem read-only. Zet daarnaast in elke opdracht: *"Wijzig geen bestanden en voer geen commando's uit, geef alleen je antwoord."*

## Een goede opdracht

Schrijf de opdracht in het Nederlands en noem altijd:
1. welke bestanden of mappen hij moet lezen;
2. wat je precies wilt weten;
3. de vorm van het antwoord (een lijst, een tabel, of maximaal N punten, met bestand:regel waar het kan).

## Nooit meesturen

- Geheimen: `.env`, API-keys, wachtwoorden, tokens, `Saved/` (configs en logs met accountgegevens).
- Grote binaire bestanden: `.uasset`, `.umap`, `.blend`, `.fbx`, textures, HDRI's, renders. Alleen tekst en code (`tools/`, `docs/`, `LAB.md`, `unreal/*/Source/`, `unreal/*/Content/Python/`).
- Geen `unreal/NvidiaUnused/` of plugin-bronnen van derden, tenzij het daar echt over gaat.

## Het antwoord

- Lees het kritisch. Gemini is een tweede mening, geen opdrachtgever. Klopt iets niet met de code of het plan, zeg dat tegen Rafi.
- Check elke bewering over de code zelf (Grep/Read) voordat je erop handelt.
- Bij een quotafout (429, `RESOURCE_EXHAUSTED`), een time-out (rc=124) of een andere fout: doe het zelf en meld in één regel dat Gemini niet beschikbaar was. `agy usage` toont het quotum.
- Vraagt hij om in te loggen: stop en vraag Rafi om één keer `agy` interactief te starten en in te loggen met zijn Google-account.

## Wie doet wat

| Gemini (`agy`) | Claude |
|---|---|
| Veel tekst in één keer lezen en samenvatten: heel `unreal/RealismLab/Source`, alle `tools/`, het volledige `LAB.md` (130 KB), lange Unreal- of Blender-logs, `docs/*_logboek.md` | Alle code schrijven en wijzigen: C++, Python-tools, Unreal-scripts |
| Tweede mening op een niveauplan (`docs/niveauN_plan.md`), een architectuurkeuze of een grote diff, vóór Rafi iets goedkeurt | Werk in Unreal, Blender en de scripts in `tools/`, renders en metingen |
| Zoekwerk op internet: Unreal/MetaHuman-documentatie, licenties van assets (voor `ATTRIBUTION.md`), hoe andere games iets oplossen | Beslissingen nemen en het eindresultaat, ook wat er in `LAB.md` komt |
| Referentiebeelden: **niet** — `agy` heeft geen beeldgeneratie (2-12-2026: geen beeldmodel in `agy models`, geen optie ervoor) | Alles wat binnen een paar minuten klaar is: doorgeven kost door de opstarttijd al snel meer dan het oplevert |

**Regel:** geef alleen werk door als het duidelijk sneller of beter wordt, of als het Rafi's Claude-limiet merkbaar spaart. Twijfel je, doe het zelf.
