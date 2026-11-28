# Qodely-Cheap — Offene Fragen (`OPEN_QUESTIONS.md`)

> **Status:** Alle kritischen Phase-1-Fragen (`OQ-001` bis `OQ-005`) wurden vom Entwickler bestätigt und in `DECISIONS.md` (`DEC-007` bis `DEC-011`) sowie `SYNTAX_SPEC.md` festgeschrieben.

---

## Geklärte Entscheidungen

| ID | Thema | Ergebnis | Referenz |
|---|---|---|---|
| `OQ-001` | `N"..."` Textliteral vs. Variablenreferenz | Bestätigt: **Option 1C** (`N"..."` für Text/Deklarationen, `[a-z_][a-zA-Z0-9_]*` für Variablenwerte) | `DEC-007` |
| `OQ-002` | Blockstrukturen | Bestätigt: **Option 2A** (`{ ... }`, optionale `()` bei parameterlosen Blockköpfen) | `DEC-008` |
| `OQ-003` | Booleans, `None`, Kommentare, Escaping | Bestätigt: **Option 3A** (`True`/`False`/`None`, `# ...` übernommen, Standard-Escapes) | `DEC-009` |
| `OQ-004` | Klassenabgrenzung `N`, `A`–`M` | Bestätigt: Scharfe Trennung ohne Überschneidungen; `N` exklusiv für `N"..."` | `DEC-010` |
| `OQ-005` | Implementierungs-Stack | Bestätigt: Python 3.12 (Stdlib + `pytest`) + FastAPI/Vanilla JS für Qodely Studio | `DEC-011` |

---

## Verbleibende langfristige Punkte (nicht blockierend für Python-Modus)

| ID | Bereich | Beschreibung | Zielphase |
|---|---|---|---|
| `OQ-006` | Zielmodi C#, C++, JS | Eigene Syntax-/Befehlsregister für weitere Sprachmodi | Nach Python-Modus (zukünftig) |
| `OQ-007` | Lokale Ollama-Modelle | Optimierung von Few-Shot-Prompts für konkrete kleinere lokale Modelle (z. B. Qwen/Llama/DeepSeek) | Phase 5+ (optional mit realem Ollama-Server) |
