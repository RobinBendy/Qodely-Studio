# Qodely-Cheap — Agent-Richtlinien (`AGENT_GUIDELINES.md`)

Verbindliche Arbeitsregeln für den Chief Orchestrator und alle spezialisierten Subagents.

---

## 1. Entscheidungshierarchie

1. Bestätigte Entscheidungen des Entwicklers
2. Offizielle Qodely-Cheap-Spezifikation (`PROJECT_SPEC.md`)
3. Gemeinsame Architekturentscheidungen (`DECISIONS.md` / `ARCHITECTURE.md`)
4. Vorschläge des Orchestrators
5. Vorschläge einzelner Subagents

Kein Subagent darf bestätigte Regeln stillschweigend abändern.

---

## 2. Rollen & Dateigrenzen

- Subagents teilen sich in Antigravity denselben Workspace (`Workspace: "inherit"`).
- **Verbot paralleler Schreibzugriffe auf dieselbe Datei**: Der Orchestrator weist jedem schreibenden Subagent exakte Dateien/Verzeichnisse zu.
- Jeder Subagent darf nur innerhalb seiner zugewiesenen Dateien schreiben. Werden Änderungen an geteilten Verträgen benötigt, meldet der Subagent dies an den Orchestrator.

---

## 3. Pflichtangaben in jedem Subagent-Bericht

Jeder Subagent beendet seine Aufgabe mit einer kompakten, nachvollziehbaren Rückmeldung:
1. **Ergebnis / geänderte Dateien** (mit exakten Pfaden)
2. **Getroffene Annahmen** (unbestätigte Punkte als `[VORSCHLAG]` markiert)
3. **Offene Fragen / Risiken** (für `OPEN_QUESTIONS.md`)
4. **Verifikation** (tatsächlich ausgeführte Befehle & reale Ergebnisse — niemals erfunden)

---

## 4. Qualitäts- & Sicherheitsdisziplin

- **Determinismus**: Keine zufälligen IDs, Zeitstempel oder nicht-deterministischen Iterationsergebnisse im generierten Python-Code.
- **Testpflicht**: Kein Befehl und kein Feature gilt ohne reale Tests als fertig.
- **Dokumentationspflicht**: Code-Änderungen ohne angepasste Dokumentation und Befehlsregister sind unvollständig.
- **Sicherheit**: Syntaxvalidität != Sicherheit. KI-Ausgaben sind immer nicht vertrauenswürdig.
