# Qodely-Cheap — Vollständige Befehlsreferenz (`COMMAND_REFERENCE.md`)

> **Modus:** Python (`python`)  
> **Version:** 0.1.1  
> **Gesamtanzahl Befehle:** 131 (Klassen `A`–`M` + Literalklasse `N`)

---

## Übersicht der Klassen (`N` und `A`–`M`)

| Klasse | Titel | Befehle | Beschreibung |
|---|---|---|---|
| `N` | Namen und Text | Literal `N"..."` | Sonderklasse für Bezeichner- und Textliterale in der Form N"...". N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen. |
| `A` | Programmsteuerung & Laufzeit | 10 | Kontrolle über Programmausführung, Kontextmanager, Scope-Deklarationen und Objekt-Metadaten. |
| `B` | Variablen, Typkonvertierung & String-Operationen | 18 | Variablenzuweisungen, Rechenzuweisungen, Typumwandlungen und Zeichenkettenmethoden. |
| `C` | Bedingungen & Verzweigungen | 4 | Bedingte Ausführung mit if/elif/else-Blöcken sowie bedingter Ausdruck (Ternary). |
| `D` | Schleifen & Iteration | 8 | for- und while-Schleifen, Schleifensteuerung sowie Python-Iterationshelfer. |
| `E` | Funktionen, Lambdas & funktionale Helfer | 8 | Funktionsdefinitionen, Rückgaben, Generatoren, Aufrufe, Keyword-Argumente und map/filter. |
| `F` | Ein-/Ausgabe & Formatierung | 6 | Standardausgabe, Benutzereingabe, Fehlerausgabe und String-/Wertformatierung. |
| `G` | Datenstrukturen & Collections | 18 | Listen, Dictionaries, Sets, Tupel, Indizierung, Slicing, Listenmethoden und Comprehensions. |
| `H` | Datei- & Verzeichnisoperationen | 7 | Lesen, Schreiben, Anhängen, Zeilenlesen und Verzeichnisverwaltung über pathlib/open. |
| `I` | Fehlerbehandlung (Exceptions) | 5 | Strukturierte try/except/else/finally-Ketten sowie Auslösen von Ausnahmen mit raise. |
| `J` | Module, Imports & Modulaufrufe | 6 | Importieren von Modulen und Symbolen sowie Aufruf und Zugriff auf Modulmitglieder. |
| `K` | Mathematik & Arithmetik | 16 | Grundrechenarten, Potenz, Rundung, math-Funktionen sowie min/max/sum. |
| `L` | Vergleiche & Logik | 15 | Vergleichs-, Logik-, Zugehörigkeits- und Identitätsoperatoren sowie all/any. |
| `M` | Klassen & Objektorientierung (OOP) | 10 | Klassendefinitionen, Instanziierung, Attribut- und Methodenzugriff, super() und Introspektion. |

---

## Sonderklasse `N` — Namen und Text

Sonderklasse für Bezeichner- und Textliterale in der Form N"...". N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen.

- Gültig: `N"mein_name"`, `N"Hallo Welt"`, `N"Zeile 1\nZeile 2"`
- Verboten: `N(10)`, `N1`, Rohstrings `"Hallo"`, sowie `N"10"` für numerische Parameter.

---

## Klasse `A` — Programmsteuerung & Laufzeit (10 Befehle)

Kontrolle über Programmausführung, Kontextmanager, Scope-Deklarationen und Objekt-Metadaten.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `A1` | `sleep` | `statement` | `A1(seconds: number)` | `time.sleep({seconds})` | Pausiert die Programmausführung für die angegebene Dauer in Sekunden. |
| `A2` | `pass` | `statement` | `A2()` | `pass` | Leere Platzhalter-Anweisung ohne Wirkung. |
| `A3` | `exit` | `statement` | `A3(code?: expr)` | `sys.exit({code?})` | Beendet das Programm optional mit einem Exit-Code oder einer Meldung. |
| `A4` | `assert` | `statement` | `A4(cond: expr, msg?: expr)` | `assert {cond}[, {msg}]` | Prüft eine Bedingung und löst bei Falschheit einen AssertionError aus. |
| `A5` | `del` | `statement` | `A5(target: identifier)` | `del {target}` | Löscht eine Variable aus dem aktuellen Namensraum. |
| `A6` | `global` | `statement` | `A6(name: identifier)` | `global {name}` | Deklariert eine Variable als global im umgebenden Modul-Scope. |
| `A7` | `nonlocal` | `statement` | `A7(name: identifier)` | `nonlocal {name}` | Deklariert eine Variable als nonlocal für umschließende Funktions-Scopes. |
| `A8` | `with` | `statement` | `A8(ctx: expr, alias?: identifier) { ... }` | `with {ctx}[ as {alias}]:` | Öffnet einen Kontextmanager-Block optional mit Alias-Variable. |
| `A9` | `type` | `expression` | `A9(val: expr)` | `type({val})` | Liefert den Laufzeittyp eines Wertes. |
| `A10` | `id` | `expression` | `A10(val: expr)` | `id({val})` | Liefert die eindeutige Objekt-Identität (Speicher-ID) eines Wertes. |

### `A1` — `sleep`

Pausiert die Programmausführung für die angegebene Dauer in Sekunden.

- **Rolle:** `statement`
- **Signatur:** `A1(seconds: number)`
- **Python-Vorlage:** `time.sleep({seconds})`
- **Auto-Imports:** `import time`
- **Beispiel (Qodely-Cheap):** `A1(0.5)`
- **Beispiel (Python):** `import time ;  ; time.sleep(0.5)`

### `A2` — `pass`

Leere Platzhalter-Anweisung ohne Wirkung.

- **Rolle:** `statement`
- **Signatur:** `A2()`
- **Python-Vorlage:** `pass`
- **Beispiel (Qodely-Cheap):** `A2`
- **Beispiel (Python):** `pass`

### `A3` — `exit`

Beendet das Programm optional mit einem Exit-Code oder einer Meldung.

- **Rolle:** `statement`
- **Signatur:** `A3(code?: expr)`
- **Python-Vorlage:** `sys.exit({code?})`
- **Auto-Imports:** `import sys`
- **Beispiel (Qodely-Cheap):** `A3(0)`
- **Beispiel (Python):** `import sys ;  ; sys.exit(0)`

### `A4` — `assert`

Prüft eine Bedingung und löst bei Falschheit einen AssertionError aus.

- **Rolle:** `statement`
- **Signatur:** `A4(cond: expr, msg?: expr)`
- **Python-Vorlage:** `assert {cond}[, {msg}]`
- **Beispiel (Qodely-Cheap):** `A4(L3(x, 0), N"x muss positiv sein")`
- **Beispiel (Python):** `assert x > 0, "x muss positiv sein"`

### `A5` — `del`

Löscht eine Variable aus dem aktuellen Namensraum.

- **Rolle:** `statement`
- **Signatur:** `A5(target: identifier)`
- **Python-Vorlage:** `del {target}`
- **Beispiel (Qodely-Cheap):** `A5(N"temp")`
- **Beispiel (Python):** `del temp`

### `A6` — `global`

Deklariert eine Variable als global im umgebenden Modul-Scope.

- **Rolle:** `statement`
- **Signatur:** `A6(name: identifier)`
- **Python-Vorlage:** `global {name}`
- **Beispiel (Qodely-Cheap):** `A6(N"zaehler")`
- **Beispiel (Python):** `global zaehler`

### `A7` — `nonlocal`

Deklariert eine Variable als nonlocal für umschließende Funktions-Scopes.

- **Rolle:** `statement`
- **Signatur:** `A7(name: identifier)`
- **Python-Vorlage:** `nonlocal {name}`
- **Beispiel (Qodely-Cheap):** `A7(N"status")`
- **Beispiel (Python):** `nonlocal status`

### `A8` — `with`

Öffnet einen Kontextmanager-Block optional mit Alias-Variable.

- **Rolle:** `statement`
- **Signatur:** `A8(ctx: expr, alias?: identifier) { ... }`
- **Python-Vorlage:** `with {ctx}[ as {alias}]:`
- **Beispiel (Qodely-Cheap):** `A8(E3(N"open", N"demo.txt"), N"f"){ A2 }`
- **Beispiel (Python):** `with open("demo.txt") as f: ;     pass`

### `A9` — `type`

Liefert den Laufzeittyp eines Wertes.

- **Rolle:** `expression`
- **Signatur:** `A9(val: expr)`
- **Python-Vorlage:** `type({val})`
- **Beispiel (Qodely-Cheap):** `F1(A9(42))`
- **Beispiel (Python):** `print(type(42))`

### `A10` — `id`

Liefert die eindeutige Objekt-Identität (Speicher-ID) eines Wertes.

- **Rolle:** `expression`
- **Signatur:** `A10(val: expr)`
- **Python-Vorlage:** `id({val})`
- **Beispiel (Qodely-Cheap):** `F1(A10(x))`
- **Beispiel (Python):** `print(id(x))`

---

## Klasse `B` — Variablen, Typkonvertierung & String-Operationen (18 Befehle)

Variablenzuweisungen, Rechenzuweisungen, Typumwandlungen und Zeichenkettenmethoden.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `B1` | `assign` | `statement` | `B1(name: identifier, val: expr)` | `{name} = {val}` | Weist einer Variable einen Wert zu. |
| `B2` | `add_assign` | `statement` | `B2(name: identifier, val: expr)` | `{name} += {val}` | Erhöht eine Variable per += um einen Wert. |
| `B3` | `sub_assign` | `statement` | `B3(name: identifier, val: expr)` | `{name} -= {val}` | Verringert eine Variable per -= um einen Wert. |
| `B4` | `mul_assign` | `statement` | `B4(name: identifier, val: expr)` | `{name} *= {val}` | Multipliziert eine Variable per *= mit einem Wert. |
| `B5` | `div_assign` | `statement` | `B5(name: identifier, val: number)` | `{name} /= {val}` | Dividiert eine Variable per /= durch einen numerischen Wert. |
| `B6` | `to_int` | `expression` | `B6(val: expr)` | `int({val})` | Konvertiert einen Wert in eine Ganzzahl (int). |
| `B7` | `to_float` | `expression` | `B7(val: expr)` | `float({val})` | Konvertiert einen Wert in eine Gleitkommazahl (float). |
| `B8` | `to_str` | `expression` | `B8(val: expr)` | `str({val})` | Konvertiert einen Wert in eine Zeichenkette (str). |
| `B9` | `to_bool` | `expression` | `B9(val: expr)` | `bool({val})` | Konvertiert einen Wert in einen Wahrheitswert (bool). |
| `B10` | `str_upper` | `expression` | `B10(s: expr)` | `{s}.upper()` | Wandelt eine Zeichenkette in Großbuchstaben um. |
| `B11` | `str_lower` | `expression` | `B11(s: expr)` | `{s}.lower()` | Wandelt eine Zeichenkette in Kleinbuchstaben um. |
| `B12` | `str_strip` | `expression` | `B12(s: expr, chars?: expr)` | `{s}.strip({chars?})` | Entfernt führende und abschließende Leer- oder angegebene Zeichen. |
| `B13` | `str_split` | `expression` | `B13(s: expr, sep?: expr)` | `{s}.split({sep?})` | Teilt eine Zeichenkette in eine Liste von Teilstrings. |
| `B14` | `str_join` | `expression` | `B14(sep: expr, items: expr)` | `{sep}.join({items})` | Verbindet eine Sequenz von Strings mit einem Trennzeichen. |
| `B15` | `str_replace` | `expression` | `B15(s: expr, old: expr, new: expr)` | `{s}.replace({old}, {new})` | Ersetzt alle Vorkommen eines Teilstrings durch einen neuen Teilstring. |
| `B16` | `str_startswith` | `expression` | `B16(s: expr, pre: expr)` | `{s}.startswith({pre})` | Prüft, ob eine Zeichenkette mit einem bestimmten Präfix beginnt. |
| `B17` | `str_endswith` | `expression` | `B17(s: expr, suf: expr)` | `{s}.endswith({suf})` | Prüft, ob eine Zeichenkette mit einem bestimmten Suffix endet. |
| `B18` | `str_find` | `expression` | `B18(s: expr, sub: expr)` | `{s}.find({sub})` | Sucht den ersten Index eines Teilstrings (-1 falls nicht gefunden). |

### `B1` — `assign`

Weist einer Variable einen Wert zu.

- **Rolle:** `statement`
- **Signatur:** `B1(name: identifier, val: expr)`
- **Python-Vorlage:** `{name} = {val}`
- **Beispiel (Qodely-Cheap):** `B1(N"x", 10)`
- **Beispiel (Python):** `x = 10`

### `B2` — `add_assign`

Erhöht eine Variable per += um einen Wert.

- **Rolle:** `statement`
- **Signatur:** `B2(name: identifier, val: expr)`
- **Python-Vorlage:** `{name} += {val}`
- **Beispiel (Qodely-Cheap):** `B2(N"x", 5)`
- **Beispiel (Python):** `x += 5`

### `B3` — `sub_assign`

Verringert eine Variable per -= um einen Wert.

- **Rolle:** `statement`
- **Signatur:** `B3(name: identifier, val: expr)`
- **Python-Vorlage:** `{name} -= {val}`
- **Beispiel (Qodely-Cheap):** `B3(N"x", 2)`
- **Beispiel (Python):** `x -= 2`

### `B4` — `mul_assign`

Multipliziert eine Variable per *= mit einem Wert.

- **Rolle:** `statement`
- **Signatur:** `B4(name: identifier, val: expr)`
- **Python-Vorlage:** `{name} *= {val}`
- **Beispiel (Qodely-Cheap):** `B4(N"x", 3)`
- **Beispiel (Python):** `x *= 3`

### `B5` — `div_assign`

Dividiert eine Variable per /= durch einen numerischen Wert.

- **Rolle:** `statement`
- **Signatur:** `B5(name: identifier, val: number)`
- **Python-Vorlage:** `{name} /= {val}`
- **Beispiel (Qodely-Cheap):** `B5(N"x", 2)`
- **Beispiel (Python):** `x /= 2`

### `B6` — `to_int`

Konvertiert einen Wert in eine Ganzzahl (int).

- **Rolle:** `expression`
- **Signatur:** `B6(val: expr)`
- **Python-Vorlage:** `int({val})`
- **Beispiel (Qodely-Cheap):** `B1(N"n", B6(N"42"))`
- **Beispiel (Python):** `n = int("42")`

### `B7` — `to_float`

Konvertiert einen Wert in eine Gleitkommazahl (float).

- **Rolle:** `expression`
- **Signatur:** `B7(val: expr)`
- **Python-Vorlage:** `float({val})`
- **Beispiel (Qodely-Cheap):** `B1(N"f", B7(N"3.5"))`
- **Beispiel (Python):** `f = float("3.5")`

### `B8` — `to_str`

Konvertiert einen Wert in eine Zeichenkette (str).

- **Rolle:** `expression`
- **Signatur:** `B8(val: expr)`
- **Python-Vorlage:** `str({val})`
- **Beispiel (Qodely-Cheap):** `B1(N"s", B8(123))`
- **Beispiel (Python):** `s = str(123)`

### `B9` — `to_bool`

Konvertiert einen Wert in einen Wahrheitswert (bool).

- **Rolle:** `expression`
- **Signatur:** `B9(val: expr)`
- **Python-Vorlage:** `bool({val})`
- **Beispiel (Qodely-Cheap):** `B1(N"flag", B9(1))`
- **Beispiel (Python):** `flag = bool(1)`

### `B10` — `str_upper`

Wandelt eine Zeichenkette in Großbuchstaben um.

- **Rolle:** `expression`
- **Signatur:** `B10(s: expr)`
- **Python-Vorlage:** `{s}.upper()`
- **Beispiel (Qodely-Cheap):** `F1(B10(N"hallo"))`
- **Beispiel (Python):** `print("hallo".upper())`

### `B11` — `str_lower`

Wandelt eine Zeichenkette in Kleinbuchstaben um.

- **Rolle:** `expression`
- **Signatur:** `B11(s: expr)`
- **Python-Vorlage:** `{s}.lower()`
- **Beispiel (Qodely-Cheap):** `F1(B11(N"HALLO"))`
- **Beispiel (Python):** `print("HALLO".lower())`

### `B12` — `str_strip`

Entfernt führende und abschließende Leer- oder angegebene Zeichen.

- **Rolle:** `expression`
- **Signatur:** `B12(s: expr, chars?: expr)`
- **Python-Vorlage:** `{s}.strip({chars?})`
- **Beispiel (Qodely-Cheap):** `F1(B12(N"  hi  "))`
- **Beispiel (Python):** `print("  hi  ".strip())`

### `B13` — `str_split`

Teilt eine Zeichenkette in eine Liste von Teilstrings.

- **Rolle:** `expression`
- **Signatur:** `B13(s: expr, sep?: expr)`
- **Python-Vorlage:** `{s}.split({sep?})`
- **Beispiel (Qodely-Cheap):** `B1(N"teile", B13(N"a,b,c", N","))`
- **Beispiel (Python):** `teile = "a,b,c".split(",")`

### `B14` — `str_join`

Verbindet eine Sequenz von Strings mit einem Trennzeichen.

- **Rolle:** `expression`
- **Signatur:** `B14(sep: expr, items: expr)`
- **Python-Vorlage:** `{sep}.join({items})`
- **Beispiel (Qodely-Cheap):** `F1(B14(N"-", teile))`
- **Beispiel (Python):** `print("-".join(teile))`

### `B15` — `str_replace`

Ersetzt alle Vorkommen eines Teilstrings durch einen neuen Teilstring.

- **Rolle:** `expression`
- **Signatur:** `B15(s: expr, old: expr, new: expr)`
- **Python-Vorlage:** `{s}.replace({old}, {new})`
- **Beispiel (Qodely-Cheap):** `F1(B15(N"abc", N"b", N"X"))`
- **Beispiel (Python):** `print("abc".replace("b", "X"))`

### `B16` — `str_startswith`

Prüft, ob eine Zeichenkette mit einem bestimmten Präfix beginnt.

- **Rolle:** `expression`
- **Signatur:** `B16(s: expr, pre: expr)`
- **Python-Vorlage:** `{s}.startswith({pre})`
- **Beispiel (Qodely-Cheap):** `F1(B16(name, N"Qo"))`
- **Beispiel (Python):** `print(name.startswith("Qo"))`

### `B17` — `str_endswith`

Prüft, ob eine Zeichenkette mit einem bestimmten Suffix endet.

- **Rolle:** `expression`
- **Signatur:** `B17(s: expr, suf: expr)`
- **Python-Vorlage:** `{s}.endswith({suf})`
- **Beispiel (Qodely-Cheap):** `F1(B17(datei, N".py"))`
- **Beispiel (Python):** `print(datei.endswith(".py"))`

### `B18` — `str_find`

Sucht den ersten Index eines Teilstrings (-1 falls nicht gefunden).

- **Rolle:** `expression`
- **Signatur:** `B18(s: expr, sub: expr)`
- **Python-Vorlage:** `{s}.find({sub})`
- **Beispiel (Qodely-Cheap):** `F1(B18(N"qodely", N"del"))`
- **Beispiel (Python):** `print("qodely".find("del"))`

---

## Klasse `C` — Bedingungen & Verzweigungen (4 Befehle)

Bedingte Ausführung mit if/elif/else-Blöcken sowie bedingter Ausdruck (Ternary).

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `C1` | `if` | `statement` | `C1(cond: expr) { ... }` | `if {cond}:` | Startet eine bedingte Verzweigung (if-Block). |
| `C2` | `elif` | `statement` | `C2(cond: expr) { ... }` | `elif {cond}:` | Fügt eine weitere Bedingung an eine C1/C2-Verzweigung an. |
| `C3` | `else` | `statement` | `C3() { ... }` | `else:` | Definiert den Alternativzweig einer C1/C2-Verzweigung. |
| `C4` | `ternary` | `expression` | `C4(cond: expr, if_t: expr, if_f: expr)` | `({if_t} if {cond} else {if_f})` | Bedingter Ausdruck (if_t if cond else if_f). |

### `C1` — `if`

Startet eine bedingte Verzweigung (if-Block).

- **Rolle:** `statement`
- **Signatur:** `C1(cond: expr) { ... }`
- **Python-Vorlage:** `if {cond}:`
- **Beispiel (Qodely-Cheap):** `C1(L3(x, 0)){ F1(N"positiv") }`
- **Beispiel (Python):** `if x > 0: ;     print("positiv")`

### `C2` — `elif`

Fügt eine weitere Bedingung an eine C1/C2-Verzweigung an.

- **Rolle:** `statement`
- **Signatur:** `C2(cond: expr) { ... }`
- **Python-Vorlage:** `elif {cond}:`
- **Kette nach:** `C1`, `C2`
- **Beispiel (Qodely-Cheap):** `C1(L3(x, 0)){ A2 } C2(L1(x, 0)){ A2 }`
- **Beispiel (Python):** `if x > 0: ;     pass ; elif x == 0: ;     pass`

### `C3` — `else`

Definiert den Alternativzweig einer C1/C2-Verzweigung.

- **Rolle:** `statement`
- **Signatur:** `C3() { ... }`
- **Python-Vorlage:** `else:`
- **Kette nach:** `C1`, `C2`
- **Beispiel (Qodely-Cheap):** `C1(flag){ A2 } C3{ A2 }`
- **Beispiel (Python):** `if flag: ;     pass ; else: ;     pass`

### `C4` — `ternary`

Bedingter Ausdruck (if_t if cond else if_f).

- **Rolle:** `expression`
- **Signatur:** `C4(cond: expr, if_t: expr, if_f: expr)`
- **Python-Vorlage:** `({if_t} if {cond} else {if_f})`
- **Beispiel (Qodely-Cheap):** `B1(N"label", C4(L3(x, 0), N"pos", N"nonpos"))`
- **Beispiel (Python):** `label = "pos" if x > 0 else "nonpos"`

---

## Klasse `D` — Schleifen & Iteration (8 Befehle)

for- und while-Schleifen, Schleifensteuerung sowie Python-Iterationshelfer.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `D1` | `for` | `statement` | `D1(var: identifier, it: expr) { ... }` | `for {var} in {it}:` | Iteriert über ein Iterable und bindet jedes Element an eine Laufvariable. |
| `D2` | `while` | `statement` | `D2(cond: expr) { ... }` | `while {cond}:` | Wiederholt einen Block solange die Bedingung wahr ist. |
| `D3` | `range` | `expression` | `D3(a: number, b?: number, step?: number)` | `range({a}[, {b}[, {step}]])` | Erzeugt einen Zahlenbereich range(a[, b[, step]]). |
| `D4` | `break` | `statement` | `D4()` | `break` | Bricht die unmittelbar umschließende Schleife ab. |
| `D5` | `continue` | `statement` | `D5()` | `continue` | Springt unmittelbar zur nächsten Iteration der umschließenden Schleife. |
| `D6` | `enumerate` | `expression` | `D6(it: expr, start?: number)` | `enumerate({it}[, {start}])` | Liefert Index-Element-Paare eines Iterables. |
| `D7` | `zip` | `expression` | `D7(i1: expr, i2: expr, *more: expr)` | `zip({i1}, {i2}[, ...])` | Kombiniert zwei oder mehr Iterables elementweise zu Tupeln. |
| `D8` | `reversed` | `expression` | `D8(it: expr)` | `reversed({it})` | Liefert einen umgekehrten Iterator über eine Sequenz. |

### `D1` — `for`

Iteriert über ein Iterable und bindet jedes Element an eine Laufvariable.

- **Rolle:** `statement`
- **Signatur:** `D1(var: identifier, it: expr) { ... }`
- **Python-Vorlage:** `for {var} in {it}:`
- **Beispiel (Qodely-Cheap):** `D1(N"i", D3(5)){ F1(i) }`
- **Beispiel (Python):** `for i in range(5): ;     print(i)`

### `D2` — `while`

Wiederholt einen Block solange die Bedingung wahr ist.

- **Rolle:** `statement`
- **Signatur:** `D2(cond: expr) { ... }`
- **Python-Vorlage:** `while {cond}:`
- **Beispiel (Qodely-Cheap):** `D2(L5(n, 3)){ B2(N"n", 1) }`
- **Beispiel (Python):** `while n < 3: ;     n += 1`

### `D3` — `range`

Erzeugt einen Zahlenbereich range(a[, b[, step]]).

- **Rolle:** `expression`
- **Signatur:** `D3(a: number, b?: number, step?: number)`
- **Python-Vorlage:** `range({a}[, {b}[, {step}]])`
- **Beispiel (Qodely-Cheap):** `D1(N"i", D3(0, 10, 2)){ F1(i) }`
- **Beispiel (Python):** `for i in range(0, 10, 2): ;     print(i)`

### `D4` — `break`

Bricht die unmittelbar umschließende Schleife ab.

- **Rolle:** `statement`
- **Signatur:** `D4()`
- **Python-Vorlage:** `break`
- **Nur innerhalb von:** `D1`, `D2`
- **Beispiel (Qodely-Cheap):** `D1(N"i", D3(5)){ C1(L1(i, 3)){ D4 } }`
- **Beispiel (Python):** `for i in range(5): ;     if i == 3: ;         break`

### `D5` — `continue`

Springt unmittelbar zur nächsten Iteration der umschließenden Schleife.

- **Rolle:** `statement`
- **Signatur:** `D5()`
- **Python-Vorlage:** `continue`
- **Nur innerhalb von:** `D1`, `D2`
- **Beispiel (Qodely-Cheap):** `D1(N"i", D3(5)){ C1(L1(i, 2)){ D5 } }`
- **Beispiel (Python):** `for i in range(5): ;     if i == 2: ;         continue`

### `D6` — `enumerate`

Liefert Index-Element-Paare eines Iterables.

- **Rolle:** `expression`
- **Signatur:** `D6(it: expr, start?: number)`
- **Python-Vorlage:** `enumerate({it}[, {start}])`
- **Beispiel (Qodely-Cheap):** `B1(N"paare", D6(xs, 1))`
- **Beispiel (Python):** `paare = enumerate(xs, 1)`

### `D7` — `zip`

Kombiniert zwei oder mehr Iterables elementweise zu Tupeln.

- **Rolle:** `expression`
- **Signatur:** `D7(i1: expr, i2: expr, *more: expr)`
- **Python-Vorlage:** `zip({i1}, {i2}[, ...])`
- **Beispiel (Qodely-Cheap):** `B1(N"z", D7(a, b))`
- **Beispiel (Python):** `z = zip(a, b)`

### `D8` — `reversed`

Liefert einen umgekehrten Iterator über eine Sequenz.

- **Rolle:** `expression`
- **Signatur:** `D8(it: expr)`
- **Python-Vorlage:** `reversed({it})`
- **Beispiel (Qodely-Cheap):** `D1(N"x", D8(xs)){ F1(x) }`
- **Beispiel (Python):** `for x in reversed(xs): ;     print(x)`

---

## Klasse `E` — Funktionen, Lambdas & funktionale Helfer (8 Befehle)

Funktionsdefinitionen, Rückgaben, Generatoren, Aufrufe, Keyword-Argumente und map/filter.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `E1` | `def` | `statement` | `E1(name: identifier, *params: identifier) { ... }` | `def {name}({params}):` | Definiert eine Funktion mit Namen und optionalen Parametern. |
| `E2` | `return` | `statement` | `E2(val?: expr)` | `return[ {val}]` | Gibt optional einen Wert aus einer Funktion zurück. |
| `E3` | `call` | `both` | `E3(name: identifier, *args: expr)` | `{name}({args})` | Ruft eine Funktion mit beliebigen Positions- und Keyword-Argumenten auf. |
| `E4` | `yield` | `statement` | `E4(val: expr)` | `yield {val}` | Erzeugt einen Wert innerhalb einer Generator-Funktion. |
| `E5` | `lambda` | `expression` | `E5(param: identifier, body: expr)` | `(lambda {param}: {body})` | Erzeugt eine anonyme einparametrige Lambda-Funktion. |
| `E6` | `kwarg` | `expression` | `E6(name: identifier, val: expr)` | `{name}={val}` | Benanntes Keyword-Argument (name=val) für Funktions-, Methoden- und Modulaufrufe. |
| `E7` | `map_list` | `expression` | `E7(fn: expr, it: expr)` | `list(map({fn}, {it}))` | Wendet eine Funktion auf jedes Element an und gibt das Ergebnis als Liste zurück. |
| `E8` | `filter_list` | `expression` | `E8(fn: expr, it: expr)` | `list(filter({fn}, {it}))` | Filtert Elemente eines Iterables anhand einer Prädikatfunktion als Liste. |

### `E1` — `def`

Definiert eine Funktion mit Namen und optionalen Parametern.

- **Rolle:** `statement`
- **Signatur:** `E1(name: identifier, *params: identifier) { ... }`
- **Python-Vorlage:** `def {name}({params}):`
- **Beispiel (Qodely-Cheap):** `E1(N"add", N"a", N"b"){ E2(K1(a, b)) }`
- **Beispiel (Python):** `def add(a, b): ;     return a + b`

### `E2` — `return`

Gibt optional einen Wert aus einer Funktion zurück.

- **Rolle:** `statement`
- **Signatur:** `E2(val?: expr)`
- **Python-Vorlage:** `return[ {val}]`
- **Nur innerhalb von:** `E1`
- **Beispiel (Qodely-Cheap):** `E1(N"f"){ E2(42) }`
- **Beispiel (Python):** `def f(): ;     return 42`

### `E3` — `call`

Ruft eine Funktion mit beliebigen Positions- und Keyword-Argumenten auf.

- **Rolle:** `both`
- **Signatur:** `E3(name: identifier, *args: expr)`
- **Python-Vorlage:** `{name}({args})`
- **Beispiel (Qodely-Cheap):** `F1(E3(N"add", 2, 3))`
- **Beispiel (Python):** `print(add(2, 3))`

### `E4` — `yield`

Erzeugt einen Wert innerhalb einer Generator-Funktion.

- **Rolle:** `statement`
- **Signatur:** `E4(val: expr)`
- **Python-Vorlage:** `yield {val}`
- **Nur innerhalb von:** `E1`
- **Beispiel (Qodely-Cheap):** `E1(N"gen"){ E4(1) }`
- **Beispiel (Python):** `def gen(): ;     yield 1`

### `E5` — `lambda`

Erzeugt eine anonyme einparametrige Lambda-Funktion.

- **Rolle:** `expression`
- **Signatur:** `E5(param: identifier, body: expr)`
- **Python-Vorlage:** `(lambda {param}: {body})`
- **Beispiel (Qodely-Cheap):** `B1(N"sq", E5(N"x", K3(x, x)))`
- **Beispiel (Python):** `sq = lambda x: x * x`

### `E6` — `kwarg`

Benanntes Keyword-Argument (name=val) für Funktions-, Methoden- und Modulaufrufe.

- **Rolle:** `expression`
- **Signatur:** `E6(name: identifier, val: expr)`
- **Python-Vorlage:** `{name}={val}`
- **Beispiel (Qodely-Cheap):** `F1(N"a", N"b", E6(N"sep", N"-"))`
- **Beispiel (Python):** `print("a", "b", sep="-")`

### `E7` — `map_list`

Wendet eine Funktion auf jedes Element an und gibt das Ergebnis als Liste zurück.

- **Rolle:** `expression`
- **Signatur:** `E7(fn: expr, it: expr)`
- **Python-Vorlage:** `list(map({fn}, {it}))`
- **Beispiel (Qodely-Cheap):** `B1(N"ys", E7(E5(N"x", K3(x, 2)), xs))`
- **Beispiel (Python):** `ys = list(map(lambda x: x * 2, xs))`

### `E8` — `filter_list`

Filtert Elemente eines Iterables anhand einer Prädikatfunktion als Liste.

- **Rolle:** `expression`
- **Signatur:** `E8(fn: expr, it: expr)`
- **Python-Vorlage:** `list(filter({fn}, {it}))`
- **Beispiel (Qodely-Cheap):** `B1(N"pos", E8(E5(N"x", L3(x, 0)), xs))`
- **Beispiel (Python):** `pos = list(filter(lambda x: x > 0, xs))`

---

## Klasse `F` — Ein-/Ausgabe & Formatierung (6 Befehle)

Standardausgabe, Benutzereingabe, Fehlerausgabe und String-/Wertformatierung.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `F1` | `print` | `statement` | `F1(*vals: expr)` | `print({vals})` | Gibt null oder mehr Werte auf der Standardausgabe aus. |
| `F2` | `input` | `expression` | `F2(prompt?: expr)` | `input({prompt?})` | Liest eine Textzeile von der Standardeingabe ein. |
| `F3` | `str_format` | `expression` | `F3(tmpl: expr, *args: expr)` | `{tmpl}.format({args})` | Formatiert eine Vorlagen-Zeichenkette mittels str.format(...). |
| `F4` | `repr` | `expression` | `F4(val: expr)` | `repr({val})` | Liefert die offizielle String-Repräsentation eines Objekts. |
| `F5` | `format_val` | `expression` | `F5(val: expr, spec: expr)` | `format({val}, {spec})` | Formatiert einen einzelnen Wert gemäß Python-Format-Spezifikation. |
| `F6` | `stderr_write` | `statement` | `F6(text: expr)` | `sys.stderr.write(str({text}) + "\n")` | Schreibt eine Textzeile auf den Standardfehlerstrom (sys.stderr). |

### `F1` — `print`

Gibt null oder mehr Werte auf der Standardausgabe aus.

- **Rolle:** `statement`
- **Signatur:** `F1(*vals: expr)`
- **Python-Vorlage:** `print({vals})`
- **Beispiel (Qodely-Cheap):** `F1(N"Hallo", 42)`
- **Beispiel (Python):** `print("Hallo", 42)`

### `F2` — `input`

Liest eine Textzeile von der Standardeingabe ein.

- **Rolle:** `expression`
- **Signatur:** `F2(prompt?: expr)`
- **Python-Vorlage:** `input({prompt?})`
- **Beispiel (Qodely-Cheap):** `B1(N"name", F2(N"Name: "))`
- **Beispiel (Python):** `name = input("Name: ")`

### `F3` — `str_format`

Formatiert eine Vorlagen-Zeichenkette mittels str.format(...).

- **Rolle:** `expression`
- **Signatur:** `F3(tmpl: expr, *args: expr)`
- **Python-Vorlage:** `{tmpl}.format({args})`
- **Beispiel (Qodely-Cheap):** `F1(F3(N"Hallo {}", name))`
- **Beispiel (Python):** `print("Hallo {}".format(name))`

### `F4` — `repr`

Liefert die offizielle String-Repräsentation eines Objekts.

- **Rolle:** `expression`
- **Signatur:** `F4(val: expr)`
- **Python-Vorlage:** `repr({val})`
- **Beispiel (Qodely-Cheap):** `F1(F4(N"hi"))`
- **Beispiel (Python):** `print(repr("hi"))`

### `F5` — `format_val`

Formatiert einen einzelnen Wert gemäß Python-Format-Spezifikation.

- **Rolle:** `expression`
- **Signatur:** `F5(val: expr, spec: expr)`
- **Python-Vorlage:** `format({val}, {spec})`
- **Beispiel (Qodely-Cheap):** `F1(F5(3.14159, N".2f"))`
- **Beispiel (Python):** `print(format(3.14159, ".2f"))`

### `F6` — `stderr_write`

Schreibt eine Textzeile auf den Standardfehlerstrom (sys.stderr).

- **Rolle:** `statement`
- **Signatur:** `F6(text: expr)`
- **Python-Vorlage:** `sys.stderr.write(str({text}) + "\n")`
- **Auto-Imports:** `import sys`
- **Beispiel (Qodely-Cheap):** `F6(N"Warnung")`
- **Beispiel (Python):** `import sys ;  ; sys.stderr.write(str("Warnung") + "\n")`

---

## Klasse `G` — Datenstrukturen & Collections (18 Befehle)

Listen, Dictionaries, Sets, Tupel, Indizierung, Slicing, Listenmethoden und Comprehensions.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `G1` | `list_literal` | `expression` | `G1(*items: expr)` | `[{items}]` | Erstellt eine Python-Liste aus beliebigen Elementen. |
| `G2` | `dict_literal` | `expression` | `G2(*kv_pairs: expr)` | `{{{k1}: {v1}, ...}}` | Erstellt ein Python-Dictionary aus abwechselnden Schlüssel-Wert-Paaren. |
| `G3` | `set_literal` | `expression` | `G3(*items: expr)` | `set() / {{{items}}}` | Erstellt ein Python-Set (set() bei 0 Argumenten, sonst {a, b, ...}). |
| `G4` | `tuple_literal` | `expression` | `G4(*items: expr)` | `() / ({a},) / ({items})` | Erstellt ein Python-Tupel ((), (a,) oder (a, b, ...)). |
| `G5` | `index_get` | `expression` | `G5(col: expr, idx: expr)` | `{col}[{idx}]` | Liest ein Element über Index oder Schlüssel aus einer Collection. |
| `G6` | `index_set` | `statement` | `G6(col: expr, idx: expr, val: expr)` | `{col}[{idx}] = {val}` | Setzt ein Element über Index oder Schlüssel in einer veränderlichen Collection. |
| `G7` | `slice` | `expression` | `G7(col: expr, start: expr, stop: expr, step?: expr)` | `{col}[{start}:{stop}[:{step}]]` | Schneidet eine Teilsequenz aus (None erzeugt ein offenes Slice-Segment). |
| `G8` | `len` | `expression` | `G8(col: expr)` | `len({col})` | Liefert die Anzahl der Elemente einer Collection. |
| `G9` | `list_append` | `statement` | `G9(lst: expr, item: expr)` | `{lst}.append({item})` | Hängt ein einzelnes Element an das Ende einer Liste an. |
| `G10` | `list_extend` | `statement` | `G10(lst: expr, items: expr)` | `{lst}.extend({items})` | Erweitert eine Liste um alle Elemente eines Iterables. |
| `G11` | `list_pop` | `both` | `G11(lst: expr, idx?: expr)` | `{lst}.pop({idx?})` | Entfernt das letzte oder das indizierte Element einer Liste und liefert es zurück. |
| `G12` | `list_remove` | `statement` | `G12(lst: expr, item: expr)` | `{lst}.remove({item})` | Entfernt das erste Vorkommen eines Elements aus einer Liste. |
| `G13` | `sorted` | `expression` | `G13(it: expr, rev?: bool)` | `sorted({it}[, reverse={rev}])` | Gibt eine sortierte Kopie eines Iterables zurück. |
| `G14` | `dict_get` | `expression` | `G14(d: expr, key: expr, default?: expr)` | `{d}.get({key}[, {default}])` | Liest einen Schlüssel sicher aus einem Dictionary optional mit Standardwert. |
| `G15` | `dict_keys` | `expression` | `G15(d: expr)` | `list({d}.keys())` | Liefert alle Schlüssel eines Dictionaries als Liste. |
| `G16` | `dict_values` | `expression` | `G16(d: expr)` | `list({d}.values())` | Liefert alle Werte eines Dictionaries als Liste. |
| `G17` | `dict_items` | `expression` | `G17(d: expr)` | `list({d}.items())` | Liefert alle Schlüssel-Wert-Paare eines Dictionaries als Liste. |
| `G18` | `list_comp` | `expression` | `G18(var: identifier, it: expr, body: expr, cond?: expr)` | `[{body} for {var} in {it}[ if {cond}]]` | Erzeugt eine Listenabstraktion (List Comprehension) mit optionaler Filterbedingung. |

### `G1` — `list_literal`

Erstellt eine Python-Liste aus beliebigen Elementen.

- **Rolle:** `expression`
- **Signatur:** `G1(*items: expr)`
- **Python-Vorlage:** `[{items}]`
- **Beispiel (Qodely-Cheap):** `B1(N"xs", G1(1, 2, 3))`
- **Beispiel (Python):** `xs = [1, 2, 3]`

### `G2` — `dict_literal`

Erstellt ein Python-Dictionary aus abwechselnden Schlüssel-Wert-Paaren.

- **Rolle:** `expression`
- **Signatur:** `G2(*kv_pairs: expr)`
- **Python-Vorlage:** `{{{k1}: {v1}, ...}}`
- **Beispiel (Qodely-Cheap):** `B1(N"d", G2(N"a", 1, N"b", 2))`
- **Beispiel (Python):** `d = {"a": 1, "b": 2}`

### `G3` — `set_literal`

Erstellt ein Python-Set (set() bei 0 Argumenten, sonst {a, b, ...}).

- **Rolle:** `expression`
- **Signatur:** `G3(*items: expr)`
- **Python-Vorlage:** `set() / {{{items}}}`
- **Beispiel (Qodely-Cheap):** `B1(N"s", G3(1, 2, 3))`
- **Beispiel (Python):** `s = {1, 2, 3}`

### `G4` — `tuple_literal`

Erstellt ein Python-Tupel ((), (a,) oder (a, b, ...)).

- **Rolle:** `expression`
- **Signatur:** `G4(*items: expr)`
- **Python-Vorlage:** `() / ({a},) / ({items})`
- **Beispiel (Qodely-Cheap):** `B1(N"t", G4(1, 2))`
- **Beispiel (Python):** `t = (1, 2)`

### `G5` — `index_get`

Liest ein Element über Index oder Schlüssel aus einer Collection.

- **Rolle:** `expression`
- **Signatur:** `G5(col: expr, idx: expr)`
- **Python-Vorlage:** `{col}[{idx}]`
- **Beispiel (Qodely-Cheap):** `F1(G5(xs, 0))`
- **Beispiel (Python):** `print(xs[0])`

### `G6` — `index_set`

Setzt ein Element über Index oder Schlüssel in einer veränderlichen Collection.

- **Rolle:** `statement`
- **Signatur:** `G6(col: expr, idx: expr, val: expr)`
- **Python-Vorlage:** `{col}[{idx}] = {val}`
- **Beispiel (Qodely-Cheap):** `G6(xs, 0, 99)`
- **Beispiel (Python):** `xs[0] = 99`

### `G7` — `slice`

Schneidet eine Teilsequenz aus (None erzeugt ein offenes Slice-Segment).

- **Rolle:** `expression`
- **Signatur:** `G7(col: expr, start: expr, stop: expr, step?: expr)`
- **Python-Vorlage:** `{col}[{start}:{stop}[:{step}]]`
- **Beispiel (Qodely-Cheap):** `B1(N"teil", G7(xs, 1, None))`
- **Beispiel (Python):** `teil = xs[1:]`

### `G8` — `len`

Liefert die Anzahl der Elemente einer Collection.

- **Rolle:** `expression`
- **Signatur:** `G8(col: expr)`
- **Python-Vorlage:** `len({col})`
- **Beispiel (Qodely-Cheap):** `F1(G8(xs))`
- **Beispiel (Python):** `print(len(xs))`

### `G9` — `list_append`

Hängt ein einzelnes Element an das Ende einer Liste an.

- **Rolle:** `statement`
- **Signatur:** `G9(lst: expr, item: expr)`
- **Python-Vorlage:** `{lst}.append({item})`
- **Beispiel (Qodely-Cheap):** `G9(xs, 4)`
- **Beispiel (Python):** `xs.append(4)`

### `G10` — `list_extend`

Erweitert eine Liste um alle Elemente eines Iterables.

- **Rolle:** `statement`
- **Signatur:** `G10(lst: expr, items: expr)`
- **Python-Vorlage:** `{lst}.extend({items})`
- **Beispiel (Qodely-Cheap):** `G10(xs, G1(4, 5))`
- **Beispiel (Python):** `xs.extend([4, 5])`

### `G11` — `list_pop`

Entfernt das letzte oder das indizierte Element einer Liste und liefert es zurück.

- **Rolle:** `both`
- **Signatur:** `G11(lst: expr, idx?: expr)`
- **Python-Vorlage:** `{lst}.pop({idx?})`
- **Beispiel (Qodely-Cheap):** `B1(N"last", G11(xs))`
- **Beispiel (Python):** `last = xs.pop()`

### `G12` — `list_remove`

Entfernt das erste Vorkommen eines Elements aus einer Liste.

- **Rolle:** `statement`
- **Signatur:** `G12(lst: expr, item: expr)`
- **Python-Vorlage:** `{lst}.remove({item})`
- **Beispiel (Qodely-Cheap):** `G12(xs, 2)`
- **Beispiel (Python):** `xs.remove(2)`

### `G13` — `sorted`

Gibt eine sortierte Kopie eines Iterables zurück.

- **Rolle:** `expression`
- **Signatur:** `G13(it: expr, rev?: bool)`
- **Python-Vorlage:** `sorted({it}[, reverse={rev}])`
- **Beispiel (Qodely-Cheap):** `B1(N"s", G13(xs, True))`
- **Beispiel (Python):** `s = sorted(xs, reverse=True)`

### `G14` — `dict_get`

Liest einen Schlüssel sicher aus einem Dictionary optional mit Standardwert.

- **Rolle:** `expression`
- **Signatur:** `G14(d: expr, key: expr, default?: expr)`
- **Python-Vorlage:** `{d}.get({key}[, {default}])`
- **Beispiel (Qodely-Cheap):** `F1(G14(d, N"x", 0))`
- **Beispiel (Python):** `print(d.get("x", 0))`

### `G15` — `dict_keys`

Liefert alle Schlüssel eines Dictionaries als Liste.

- **Rolle:** `expression`
- **Signatur:** `G15(d: expr)`
- **Python-Vorlage:** `list({d}.keys())`
- **Beispiel (Qodely-Cheap):** `F1(G15(d))`
- **Beispiel (Python):** `print(list(d.keys()))`

### `G16` — `dict_values`

Liefert alle Werte eines Dictionaries als Liste.

- **Rolle:** `expression`
- **Signatur:** `G16(d: expr)`
- **Python-Vorlage:** `list({d}.values())`
- **Beispiel (Qodely-Cheap):** `F1(G16(d))`
- **Beispiel (Python):** `print(list(d.values()))`

### `G17` — `dict_items`

Liefert alle Schlüssel-Wert-Paare eines Dictionaries als Liste.

- **Rolle:** `expression`
- **Signatur:** `G17(d: expr)`
- **Python-Vorlage:** `list({d}.items())`
- **Beispiel (Qodely-Cheap):** `F1(G17(d))`
- **Beispiel (Python):** `print(list(d.items()))`

### `G18` — `list_comp`

Erzeugt eine Listenabstraktion (List Comprehension) mit optionaler Filterbedingung.

- **Rolle:** `expression`
- **Signatur:** `G18(var: identifier, it: expr, body: expr, cond?: expr)`
- **Python-Vorlage:** `[{body} for {var} in {it}[ if {cond}]]`
- **Beispiel (Qodely-Cheap):** `B1(N"sq", G18(N"x", D3(5), K3(x, x), L3(x, 1)))`
- **Beispiel (Python):** `sq = [x * x for x in range(5) if x > 1]`

---

## Klasse `H` — Datei- & Verzeichnisoperationen (7 Befehle)

Lesen, Schreiben, Anhängen, Zeilenlesen und Verzeichnisverwaltung über pathlib/open.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `H1` | `file_read` | `expression` | `H1(path: expr, enc?: expr)` | `Path({path}).read_text(encoding={enc\|"utf-8"})` | Liest den gesamten Textinhalt einer Datei. |
| `H2` | `file_write` | `statement` | `H2(path: expr, content: expr, enc?: expr)` | `Path({path}).write_text(str({content}), encoding={enc\|"utf-8"})` | Schreibt Textinhalt in eine Datei (überschreibt vorhandenen Inhalt). |
| `H3` | `file_append` | `statement` | `H3(path: expr, content: expr, enc?: expr)` | `with open({path}, "a", encoding={enc\|"utf-8"}) as _qc_file: \n     _qc_file.write(str({content}))` | Hängt Textinhalt an eine bestehende oder neue Datei an. |
| `H4` | `file_readlines` | `expression` | `H4(path: expr, enc?: expr)` | `Path({path}).read_text(encoding={enc\|"utf-8"}).splitlines()` | Liest eine Datei zeilenweise als Liste von Strings (ohne Zeilenumbrüche). |
| `H5` | `path_exists` | `expression` | `H5(path: expr)` | `Path({path}).exists()` | Prüft, ob eine Datei oder ein Verzeichnis existiert. |
| `H6` | `dir_mkdir` | `statement` | `H6(path: expr)` | `Path({path}).mkdir(parents=True, exist_ok=True)` | Erstellt ein Verzeichnis inklusive fehlender Elternverzeichnisse. |
| `H7` | `dir_list` | `expression` | `H7(path: expr)` | `[str(p) for p in Path({path}).iterdir()]` | Listet alle Einträge eines Verzeichnisses als Liste von Pfad-Strings auf. |

### `H1` — `file_read`

Liest den gesamten Textinhalt einer Datei.

- **Rolle:** `expression`
- **Signatur:** `H1(path: expr, enc?: expr)`
- **Python-Vorlage:** `Path({path}).read_text(encoding={enc|"utf-8"})`
- **Auto-Imports:** `from pathlib import Path`
- **Beispiel (Qodely-Cheap):** `B1(N"txt", H1(N"daten.txt"))`
- **Beispiel (Python):** `from pathlib import Path ;  ; txt = Path("daten.txt").read_text(encoding="utf-8")`

### `H2` — `file_write`

Schreibt Textinhalt in eine Datei (überschreibt vorhandenen Inhalt).

- **Rolle:** `statement`
- **Signatur:** `H2(path: expr, content: expr, enc?: expr)`
- **Python-Vorlage:** `Path({path}).write_text(str({content}), encoding={enc|"utf-8"})`
- **Auto-Imports:** `from pathlib import Path`
- **Beispiel (Qodely-Cheap):** `H2(N"out.txt", N"Hallo")`
- **Beispiel (Python):** `from pathlib import Path ;  ; Path("out.txt").write_text(str("Hallo"), encoding="utf-8")`

### `H3` — `file_append`

Hängt Textinhalt an eine bestehende oder neue Datei an.

- **Rolle:** `statement`
- **Signatur:** `H3(path: expr, content: expr, enc?: expr)`
- **Python-Vorlage:** `with open({path}, "a", encoding={enc|"utf-8"}) as _qc_file: /     _qc_file.write(str({content}))`
- **Beispiel (Qodely-Cheap):** `H3(N"log.txt", N"Zeile\n")`
- **Beispiel (Python):** `with open("log.txt", "a", encoding="utf-8") as _qc_file: ;     _qc_file.write(str("Zeile\n"))`

### `H4` — `file_readlines`

Liest eine Datei zeilenweise als Liste von Strings (ohne Zeilenumbrüche).

- **Rolle:** `expression`
- **Signatur:** `H4(path: expr, enc?: expr)`
- **Python-Vorlage:** `Path({path}).read_text(encoding={enc|"utf-8"}).splitlines()`
- **Auto-Imports:** `from pathlib import Path`
- **Beispiel (Qodely-Cheap):** `B1(N"zeilen", H4(N"daten.txt"))`
- **Beispiel (Python):** `from pathlib import Path ;  ; zeilen = Path("daten.txt").read_text(encoding="utf-8").splitlines()`

### `H5` — `path_exists`

Prüft, ob eine Datei oder ein Verzeichnis existiert.

- **Rolle:** `expression`
- **Signatur:** `H5(path: expr)`
- **Python-Vorlage:** `Path({path}).exists()`
- **Auto-Imports:** `from pathlib import Path`
- **Beispiel (Qodely-Cheap):** `C1(H5(N"daten.txt")){ A2 }`
- **Beispiel (Python):** `from pathlib import Path ;  ; if Path("daten.txt").exists(): ;     pass`

### `H6` — `dir_mkdir`

Erstellt ein Verzeichnis inklusive fehlender Elternverzeichnisse.

- **Rolle:** `statement`
- **Signatur:** `H6(path: expr)`
- **Python-Vorlage:** `Path({path}).mkdir(parents=True, exist_ok=True)`
- **Auto-Imports:** `from pathlib import Path`
- **Beispiel (Qodely-Cheap):** `H6(N"ausgabe/berichte")`
- **Beispiel (Python):** `from pathlib import Path ;  ; Path("ausgabe/berichte").mkdir(parents=True, exist_ok=True)`

### `H7` — `dir_list`

Listet alle Einträge eines Verzeichnisses als Liste von Pfad-Strings auf.

- **Rolle:** `expression`
- **Signatur:** `H7(path: expr)`
- **Python-Vorlage:** `[str(p) for p in Path({path}).iterdir()]`
- **Auto-Imports:** `from pathlib import Path`
- **Beispiel (Qodely-Cheap):** `B1(N"eintraege", H7(N"."))`
- **Beispiel (Python):** `from pathlib import Path ;  ; eintraege = [str(p) for p in Path(".").iterdir()]`

---

## Klasse `I` — Fehlerbehandlung (Exceptions) (5 Befehle)

Strukturierte try/except/else/finally-Ketten sowie Auslösen von Ausnahmen mit raise.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `I1` | `try` | `statement` | `I1() { ... }` | `try:` | Beginnt einen Fehlerbehandlungsblock (benötigt mindestens I2 oder I3). |
| `I2` | `except` | `statement` | `I2(exc_type?: identifier, alias?: identifier) { ... }` | `except[ {exc_type}[ as {alias}]]:` | Fängt Ausnahmen aus einem vorangehenden I1-Block ab. |
| `I3` | `finally` | `statement` | `I3() { ... }` | `finally:` | Definiert einen Aufräumblock, der nach try/except/else immer ausgeführt wird. |
| `I4` | `try_else` | `statement` | `I4() { ... }` | `else:` | Wird ausgeführt, wenn im I1-Block keine Ausnahme aufgetreten ist. |
| `I5` | `raise` | `statement` | `I5(exc_type?: identifier, msg?: expr)` | `raise[ {exc_type}([{msg}])]` | Löst eine Ausnahme aus oder wirft die aktuelle Ausnahme erneut. |

### `I1` — `try`

Beginnt einen Fehlerbehandlungsblock (benötigt mindestens I2 oder I3).

- **Rolle:** `statement`
- **Signatur:** `I1() { ... }`
- **Python-Vorlage:** `try:`
- **Beispiel (Qodely-Cheap):** `I1{ A2 } I2(N"Exception", N"e"){ F1(e) }`
- **Beispiel (Python):** `try: ;     pass ; except Exception as e: ;     print(e)`

### `I2` — `except`

Fängt Ausnahmen aus einem vorangehenden I1-Block ab.

- **Rolle:** `statement`
- **Signatur:** `I2(exc_type?: identifier, alias?: identifier) { ... }`
- **Python-Vorlage:** `except[ {exc_type}[ as {alias}]]:`
- **Kette nach:** `I1`, `I2`
- **Beispiel (Qodely-Cheap):** `I1{ A2 } I2(N"ValueError", N"err"){ F1(err) }`
- **Beispiel (Python):** `try: ;     pass ; except ValueError as err: ;     print(err)`

### `I3` — `finally`

Definiert einen Aufräumblock, der nach try/except/else immer ausgeführt wird.

- **Rolle:** `statement`
- **Signatur:** `I3() { ... }`
- **Python-Vorlage:** `finally:`
- **Kette nach:** `I1`, `I2`, `I4`
- **Beispiel (Qodely-Cheap):** `I1{ A2 } I3{ A2 }`
- **Beispiel (Python):** `try: ;     pass ; finally: ;     pass`

### `I4` — `try_else`

Wird ausgeführt, wenn im I1-Block keine Ausnahme aufgetreten ist.

- **Rolle:** `statement`
- **Signatur:** `I4() { ... }`
- **Python-Vorlage:** `else:`
- **Kette nach:** `I2`
- **Beispiel (Qodely-Cheap):** `I1{ A2 } I2(N"Exception"){ A2 } I4{ A2 }`
- **Beispiel (Python):** `try: ;     pass ; except Exception: ;     pass ; else: ;     pass`

### `I5` — `raise`

Löst eine Ausnahme aus oder wirft die aktuelle Ausnahme erneut.

- **Rolle:** `statement`
- **Signatur:** `I5(exc_type?: identifier, msg?: expr)`
- **Python-Vorlage:** `raise[ {exc_type}([{msg}])]`
- **Beispiel (Qodely-Cheap):** `I5(N"ValueError", N"ungueltig")`
- **Beispiel (Python):** `raise ValueError("ungueltig")`

---

## Klasse `J` — Module, Imports & Modulaufrufe (6 Befehle)

Importieren von Modulen und Symbolen sowie Aufruf und Zugriff auf Modulmitglieder.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `J1` | `import` | `statement` | `J1(module: module_name)` | `import {module}` | Importiert ein Python-Modul. |
| `J2` | `import_as` | `statement` | `J2(module: module_name, alias: identifier)` | `import {module} as {alias}` | Importiert ein Python-Modul unter einem Aliasnamen. |
| `J3` | `from_import` | `statement` | `J3(module: module_name, symbol: identifier)` | `from {module} import {symbol}` | Importiert ein einzelnes Symbol direkt aus einem Modul. |
| `J4` | `from_import_as` | `statement` | `J4(module: module_name, symbol: identifier, alias: identifier)` | `from {module} import {symbol} as {alias}` | Importiert ein Symbol aus einem Modul unter einem Aliasnamen. |
| `J5` | `module_call` | `both` | `J5(module: identifier, func: identifier, *args: expr)` | `{module}.{func}({args})` | Ruft eine Funktion eines importierten Moduls auf. |
| `J6` | `module_attr` | `expression` | `J6(module: identifier, attr: identifier)` | `{module}.{attr}` | Greift auf ein Attribut oder eine Konstante eines Moduls zu. |

### `J1` — `import`

Importiert ein Python-Modul.

- **Rolle:** `statement`
- **Signatur:** `J1(module: module_name)`
- **Python-Vorlage:** `import {module}`
- **Beispiel (Qodely-Cheap):** `J1(N"json")`
- **Beispiel (Python):** `import json`

### `J2` — `import_as`

Importiert ein Python-Modul unter einem Aliasnamen.

- **Rolle:** `statement`
- **Signatur:** `J2(module: module_name, alias: identifier)`
- **Python-Vorlage:** `import {module} as {alias}`
- **Beispiel (Qodely-Cheap):** `J2(N"datetime", N"dt")`
- **Beispiel (Python):** `import datetime as dt`

### `J3` — `from_import`

Importiert ein einzelnes Symbol direkt aus einem Modul.

- **Rolle:** `statement`
- **Signatur:** `J3(module: module_name, symbol: identifier)`
- **Python-Vorlage:** `from {module} import {symbol}`
- **Beispiel (Qodely-Cheap):** `J3(N"math", N"pi")`
- **Beispiel (Python):** `from math import pi`

### `J4` — `from_import_as`

Importiert ein Symbol aus einem Modul unter einem Aliasnamen.

- **Rolle:** `statement`
- **Signatur:** `J4(module: module_name, symbol: identifier, alias: identifier)`
- **Python-Vorlage:** `from {module} import {symbol} as {alias}`
- **Beispiel (Qodely-Cheap):** `J4(N"math", N"sqrt", N"wurzel")`
- **Beispiel (Python):** `from math import sqrt as wurzel`

### `J5` — `module_call`

Ruft eine Funktion eines importierten Moduls auf.

- **Rolle:** `both`
- **Signatur:** `J5(module: identifier, func: identifier, *args: expr)`
- **Python-Vorlage:** `{module}.{func}({args})`
- **Beispiel (Qodely-Cheap):** `B1(N"raw", J5(N"json", N"dumps", d))`
- **Beispiel (Python):** `raw = json.dumps(d)`

### `J6` — `module_attr`

Greift auf ein Attribut oder eine Konstante eines Moduls zu.

- **Rolle:** `expression`
- **Signatur:** `J6(module: identifier, attr: identifier)`
- **Python-Vorlage:** `{module}.{attr}`
- **Beispiel (Qodely-Cheap):** `F1(J6(N"math", N"pi"))`
- **Beispiel (Python):** `print(math.pi)`

---

## Klasse `K` — Mathematik & Arithmetik (16 Befehle)

Grundrechenarten, Potenz, Rundung, math-Funktionen sowie min/max/sum.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `K1` | `add` | `expression` | `K1(a: expr, b: expr, *more: expr)` | `({a} + {b}[ + ...])` | Addiert zwei oder mehr Ausdrücke (oder verkettet Strings/Listen). |
| `K2` | `sub` | `expression` | `K2(a: number, b: number)` | `({a} - {b})` | Subtrahiert den zweiten numerischen Ausdruck vom ersten. |
| `K3` | `mul` | `expression` | `K3(a: expr, b: expr, *more: expr)` | `({a} * {b}[ * ...])` | Multipliziert zwei oder mehr Ausdrücke. |
| `K4` | `div` | `expression` | `K4(a: number, b: number)` | `({a} / {b})` | Führt eine Gleitkomma-Division (/) durch. |
| `K5` | `floordiv` | `expression` | `K5(a: number, b: number)` | `({a} // {b})` | Führt eine Ganzzahl-Division (//) durch. |
| `K6` | `mod` | `expression` | `K6(a: number, b: number)` | `({a} % {b})` | Berechnet den Divisionsrest (%). |
| `K7` | `pow` | `expression` | `K7(base: number, exp: number)` | `({base} ** {exp})` | Berechnet die Potenz (base ** exp). |
| `K8` | `neg` | `expression` | `K8(val: number)` | `(-{val})` | Negiert einen numerischen Wert (-val). |
| `K9` | `abs` | `expression` | `K9(val: number)` | `abs({val})` | Berechnet den Absolutbetrag einer Zahl. |
| `K10` | `round` | `expression` | `K10(val: number, digits?: number)` | `round({val}[, {digits}])` | Rundet eine Zahl auf ganze Zahlen oder angegebene Nachkommastellen. |
| `K11` | `sqrt` | `expression` | `K11(val: number)` | `math.sqrt({val})` | Berechnet die Quadratwurzel mittels math.sqrt. |
| `K12` | `floor` | `expression` | `K12(val: number)` | `math.floor({val})` | Rundet eine Zahl ab (math.floor). |
| `K13` | `ceil` | `expression` | `K13(val: number)` | `math.ceil({val})` | Rundet eine Zahl auf (math.ceil). |
| `K14` | `min` | `expression` | `K14(a: expr, *more: expr)` | `min({a}[, ...])` | Liefert das Minimum eines Iterables oder mehrerer Werte. |
| `K15` | `max` | `expression` | `K15(a: expr, *more: expr)` | `max({a}[, ...])` | Liefert das Maximum eines Iterables oder mehrerer Werte. |
| `K16` | `sum` | `expression` | `K16(it: expr)` | `sum({it})` | Summiert alle Elemente eines numerischen Iterables. |

### `K1` — `add`

Addiert zwei oder mehr Ausdrücke (oder verkettet Strings/Listen).

- **Rolle:** `expression`
- **Signatur:** `K1(a: expr, b: expr, *more: expr)`
- **Python-Vorlage:** `({a} + {b}[ + ...])`
- **Beispiel (Qodely-Cheap):** `B1(N"s", K1(1, 2, 3))`
- **Beispiel (Python):** `s = 1 + 2 + 3`

### `K2` — `sub`

Subtrahiert den zweiten numerischen Ausdruck vom ersten.

- **Rolle:** `expression`
- **Signatur:** `K2(a: number, b: number)`
- **Python-Vorlage:** `({a} - {b})`
- **Beispiel (Qodely-Cheap):** `B1(N"d", K2(10, 4))`
- **Beispiel (Python):** `d = 10 - 4`

### `K3` — `mul`

Multipliziert zwei oder mehr Ausdrücke.

- **Rolle:** `expression`
- **Signatur:** `K3(a: expr, b: expr, *more: expr)`
- **Python-Vorlage:** `({a} * {b}[ * ...])`
- **Beispiel (Qodely-Cheap):** `B1(N"p", K3(K1(2, 3), 4))`
- **Beispiel (Python):** `p = (2 + 3) * 4`

### `K4` — `div`

Führt eine Gleitkomma-Division (/) durch.

- **Rolle:** `expression`
- **Signatur:** `K4(a: number, b: number)`
- **Python-Vorlage:** `({a} / {b})`
- **Beispiel (Qodely-Cheap):** `B1(N"q", K4(7, 2))`
- **Beispiel (Python):** `q = 7 / 2`

### `K5` — `floordiv`

Führt eine Ganzzahl-Division (//) durch.

- **Rolle:** `expression`
- **Signatur:** `K5(a: number, b: number)`
- **Python-Vorlage:** `({a} // {b})`
- **Beispiel (Qodely-Cheap):** `B1(N"q", K5(7, 2))`
- **Beispiel (Python):** `q = 7 // 2`

### `K6` — `mod`

Berechnet den Divisionsrest (%).

- **Rolle:** `expression`
- **Signatur:** `K6(a: number, b: number)`
- **Python-Vorlage:** `({a} % {b})`
- **Beispiel (Qodely-Cheap):** `B1(N"r", K6(7, 2))`
- **Beispiel (Python):** `r = 7 % 2`

### `K7` — `pow`

Berechnet die Potenz (base ** exp).

- **Rolle:** `expression`
- **Signatur:** `K7(base: number, exp: number)`
- **Python-Vorlage:** `({base} ** {exp})`
- **Beispiel (Qodely-Cheap):** `B1(N"p", K7(2, 8))`
- **Beispiel (Python):** `p = 2 ** 8`

### `K8` — `neg`

Negiert einen numerischen Wert (-val).

- **Rolle:** `expression`
- **Signatur:** `K8(val: number)`
- **Python-Vorlage:** `(-{val})`
- **Beispiel (Qodely-Cheap):** `B1(N"y", K8(x))`
- **Beispiel (Python):** `y = -x`

### `K9` — `abs`

Berechnet den Absolutbetrag einer Zahl.

- **Rolle:** `expression`
- **Signatur:** `K9(val: number)`
- **Python-Vorlage:** `abs({val})`
- **Beispiel (Qodely-Cheap):** `F1(K9(-7))`
- **Beispiel (Python):** `print(abs(-7))`

### `K10` — `round`

Rundet eine Zahl auf ganze Zahlen oder angegebene Nachkommastellen.

- **Rolle:** `expression`
- **Signatur:** `K10(val: number, digits?: number)`
- **Python-Vorlage:** `round({val}[, {digits}])`
- **Beispiel (Qodely-Cheap):** `F1(K10(3.14159, 2))`
- **Beispiel (Python):** `print(round(3.14159, 2))`

### `K11` — `sqrt`

Berechnet die Quadratwurzel mittels math.sqrt.

- **Rolle:** `expression`
- **Signatur:** `K11(val: number)`
- **Python-Vorlage:** `math.sqrt({val})`
- **Auto-Imports:** `import math`
- **Beispiel (Qodely-Cheap):** `F1(K11(9))`
- **Beispiel (Python):** `import math ;  ; print(math.sqrt(9))`

### `K12` — `floor`

Rundet eine Zahl ab (math.floor).

- **Rolle:** `expression`
- **Signatur:** `K12(val: number)`
- **Python-Vorlage:** `math.floor({val})`
- **Auto-Imports:** `import math`
- **Beispiel (Qodely-Cheap):** `F1(K12(3.7))`
- **Beispiel (Python):** `import math ;  ; print(math.floor(3.7))`

### `K13` — `ceil`

Rundet eine Zahl auf (math.ceil).

- **Rolle:** `expression`
- **Signatur:** `K13(val: number)`
- **Python-Vorlage:** `math.ceil({val})`
- **Auto-Imports:** `import math`
- **Beispiel (Qodely-Cheap):** `F1(K13(3.2))`
- **Beispiel (Python):** `import math ;  ; print(math.ceil(3.2))`

### `K14` — `min`

Liefert das Minimum eines Iterables oder mehrerer Werte.

- **Rolle:** `expression`
- **Signatur:** `K14(a: expr, *more: expr)`
- **Python-Vorlage:** `min({a}[, ...])`
- **Beispiel (Qodely-Cheap):** `F1(K14(3, 1, 2))`
- **Beispiel (Python):** `print(min(3, 1, 2))`

### `K15` — `max`

Liefert das Maximum eines Iterables oder mehrerer Werte.

- **Rolle:** `expression`
- **Signatur:** `K15(a: expr, *more: expr)`
- **Python-Vorlage:** `max({a}[, ...])`
- **Beispiel (Qodely-Cheap):** `F1(K15(3, 1, 2))`
- **Beispiel (Python):** `print(max(3, 1, 2))`

### `K16` — `sum`

Summiert alle Elemente eines numerischen Iterables.

- **Rolle:** `expression`
- **Signatur:** `K16(it: expr)`
- **Python-Vorlage:** `sum({it})`
- **Beispiel (Qodely-Cheap):** `F1(K16(G1(1, 2, 3)))`
- **Beispiel (Python):** `print(sum([1, 2, 3]))`

---

## Klasse `L` — Vergleiche & Logik (15 Befehle)

Vergleichs-, Logik-, Zugehörigkeits- und Identitätsoperatoren sowie all/any.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `L1` | `eq` | `expression` | `L1(a: expr, b: expr)` | `({a} == {b})` | Prüft Wertgleichheit (==). |
| `L2` | `ne` | `expression` | `L2(a: expr, b: expr)` | `({a} != {b})` | Prüft Wertungleichheit (!=). |
| `L3` | `gt` | `expression` | `L3(a: expr, b: expr)` | `({a} > {b})` | Prüft ob links größer als rechts ist (>). |
| `L4` | `ge` | `expression` | `L4(a: expr, b: expr)` | `({a} >= {b})` | Prüft ob links größer oder gleich rechts ist (>=). |
| `L5` | `lt` | `expression` | `L5(a: expr, b: expr)` | `({a} < {b})` | Prüft ob links kleiner als rechts ist (<). |
| `L6` | `le` | `expression` | `L6(a: expr, b: expr)` | `({a} <= {b})` | Prüft ob links kleiner oder gleich rechts ist (<=). |
| `L7` | `and` | `expression` | `L7(a: expr, b: expr, *more: expr)` | `({a} and {b}[ and ...])` | Logisches UND über zwei oder mehr Ausdrücke. |
| `L8` | `or` | `expression` | `L8(a: expr, b: expr, *more: expr)` | `({a} or {b}[ or ...])` | Logisches ODER über zwei oder mehr Ausdrücke. |
| `L9` | `not` | `expression` | `L9(a: expr)` | `(not {a})` | Logische Negation (not a). |
| `L10` | `in` | `expression` | `L10(item: expr, cont: expr)` | `({item} in {cont})` | Prüft Zugehörigkeit (item in cont). |
| `L11` | `not_in` | `expression` | `L11(item: expr, cont: expr)` | `({item} not in {cont})` | Prüft Nicht-Zugehörigkeit (item not in cont). |
| `L12` | `is` | `expression` | `L12(a: expr, b: expr)` | `({a} is {b})` | Prüft Objektidentität (is). |
| `L13` | `is_not` | `expression` | `L13(a: expr, b: expr)` | `({a} is not {b})` | Prüft Objekt-Nichtidentität (is not). |
| `L14` | `all` | `expression` | `L14(it: expr)` | `all({it})` | Prüft, ob alle Elemente eines Iterables wahr sind. |
| `L15` | `any` | `expression` | `L15(it: expr)` | `any({it})` | Prüft, ob mindestens ein Element eines Iterables wahr ist. |

### `L1` — `eq`

Prüft Wertgleichheit (==).

- **Rolle:** `expression`
- **Signatur:** `L1(a: expr, b: expr)`
- **Python-Vorlage:** `({a} == {b})`
- **Beispiel (Qodely-Cheap):** `C1(L1(x, 10)){ A2 }`
- **Beispiel (Python):** `if x == 10: ;     pass`

### `L2` — `ne`

Prüft Wertungleichheit (!=).

- **Rolle:** `expression`
- **Signatur:** `L2(a: expr, b: expr)`
- **Python-Vorlage:** `({a} != {b})`
- **Beispiel (Qodely-Cheap):** `C1(L2(x, 0)){ A2 }`
- **Beispiel (Python):** `if x != 0: ;     pass`

### `L3` — `gt`

Prüft ob links größer als rechts ist (>).

- **Rolle:** `expression`
- **Signatur:** `L3(a: expr, b: expr)`
- **Python-Vorlage:** `({a} > {b})`
- **Beispiel (Qodely-Cheap):** `C1(L3(x, 5)){ A2 }`
- **Beispiel (Python):** `if x > 5: ;     pass`

### `L4` — `ge`

Prüft ob links größer oder gleich rechts ist (>=).

- **Rolle:** `expression`
- **Signatur:** `L4(a: expr, b: expr)`
- **Python-Vorlage:** `({a} >= {b})`
- **Beispiel (Qodely-Cheap):** `C1(L4(x, 5)){ A2 }`
- **Beispiel (Python):** `if x >= 5: ;     pass`

### `L5` — `lt`

Prüft ob links kleiner als rechts ist (<).

- **Rolle:** `expression`
- **Signatur:** `L5(a: expr, b: expr)`
- **Python-Vorlage:** `({a} < {b})`
- **Beispiel (Qodely-Cheap):** `C1(L5(x, 5)){ A2 }`
- **Beispiel (Python):** `if x < 5: ;     pass`

### `L6` — `le`

Prüft ob links kleiner oder gleich rechts ist (<=).

- **Rolle:** `expression`
- **Signatur:** `L6(a: expr, b: expr)`
- **Python-Vorlage:** `({a} <= {b})`
- **Beispiel (Qodely-Cheap):** `C1(L6(x, 5)){ A2 }`
- **Beispiel (Python):** `if x <= 5: ;     pass`

### `L7` — `and`

Logisches UND über zwei oder mehr Ausdrücke.

- **Rolle:** `expression`
- **Signatur:** `L7(a: expr, b: expr, *more: expr)`
- **Python-Vorlage:** `({a} and {b}[ and ...])`
- **Beispiel (Qodely-Cheap):** `C1(L7(L3(x, 0), L5(x, 10))){ A2 }`
- **Beispiel (Python):** `if (x > 0) and (x < 10): ;     pass`

### `L8` — `or`

Logisches ODER über zwei oder mehr Ausdrücke.

- **Rolle:** `expression`
- **Signatur:** `L8(a: expr, b: expr, *more: expr)`
- **Python-Vorlage:** `({a} or {b}[ or ...])`
- **Beispiel (Qodely-Cheap):** `C1(L8(a, b)){ A2 }`
- **Beispiel (Python):** `if a or b: ;     pass`

### `L9` — `not`

Logische Negation (not a).

- **Rolle:** `expression`
- **Signatur:** `L9(a: expr)`
- **Python-Vorlage:** `(not {a})`
- **Beispiel (Qodely-Cheap):** `C1(L9(fertig)){ A2 }`
- **Beispiel (Python):** `if not fertig: ;     pass`

### `L10` — `in`

Prüft Zugehörigkeit (item in cont).

- **Rolle:** `expression`
- **Signatur:** `L10(item: expr, cont: expr)`
- **Python-Vorlage:** `({item} in {cont})`
- **Beispiel (Qodely-Cheap):** `C1(L10(N"a", xs)){ A2 }`
- **Beispiel (Python):** `if "a" in xs: ;     pass`

### `L11` — `not_in`

Prüft Nicht-Zugehörigkeit (item not in cont).

- **Rolle:** `expression`
- **Signatur:** `L11(item: expr, cont: expr)`
- **Python-Vorlage:** `({item} not in {cont})`
- **Beispiel (Qodely-Cheap):** `C1(L11(N"z", xs)){ A2 }`
- **Beispiel (Python):** `if "z" not in xs: ;     pass`

### `L12` — `is`

Prüft Objektidentität (is).

- **Rolle:** `expression`
- **Signatur:** `L12(a: expr, b: expr)`
- **Python-Vorlage:** `({a} is {b})`
- **Beispiel (Qodely-Cheap):** `C1(L12(x, None)){ A2 }`
- **Beispiel (Python):** `if x is None: ;     pass`

### `L13` — `is_not`

Prüft Objekt-Nichtidentität (is not).

- **Rolle:** `expression`
- **Signatur:** `L13(a: expr, b: expr)`
- **Python-Vorlage:** `({a} is not {b})`
- **Beispiel (Qodely-Cheap):** `C1(L13(x, None)){ A2 }`
- **Beispiel (Python):** `if x is not None: ;     pass`

### `L14` — `all`

Prüft, ob alle Elemente eines Iterables wahr sind.

- **Rolle:** `expression`
- **Signatur:** `L14(it: expr)`
- **Python-Vorlage:** `all({it})`
- **Beispiel (Qodely-Cheap):** `F1(L14(G1(True, True)))`
- **Beispiel (Python):** `print(all([True, True]))`

### `L15` — `any`

Prüft, ob mindestens ein Element eines Iterables wahr ist.

- **Rolle:** `expression`
- **Signatur:** `L15(it: expr)`
- **Python-Vorlage:** `any({it})`
- **Beispiel (Qodely-Cheap):** `F1(L15(G1(False, True)))`
- **Beispiel (Python):** `print(any([False, True]))`

---

## Klasse `M` — Klassen & Objektorientierung (OOP) (10 Befehle)

Klassendefinitionen, Instanziierung, Attribut- und Methodenzugriff, super() und Introspektion.

| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `M1` | `class_def` | `statement` | `M1(name: identifier, *bases: identifier) { ... }` | `class {name}[({bases})]:` | Definiert eine Klasse optional mit einer oder mehreren Basisklassen. |
| `M2` | `instantiate` | `expression` | `M2(cls: identifier, *args: expr)` | `{cls}({args})` | Erzeugt eine neue Instanz einer Klasse. |
| `M3` | `attr_get` | `expression` | `M3(obj: expr, attr: identifier)` | `{obj}.{attr}` | Liest ein benanntes Attribut eines Objekts. |
| `M4` | `attr_set` | `statement` | `M4(obj: expr, attr: identifier, val: expr)` | `{obj}.{attr} = {val}` | Setzt ein benanntes Attribut eines Objekts. |
| `M5` | `method_call` | `both` | `M5(obj: expr, method: identifier, *args: expr)` | `{obj}.{method}({args})` | Ruft eine Methode auf einem Objekt auf. |
| `M6` | `super_call` | `both` | `M6(method: identifier, *args: expr)` | `super().{method}({args})` | Ruft eine Methode der Oberklasse über super() auf. |
| `M7` | `isinstance` | `expression` | `M7(obj: expr, cls: identifier)` | `isinstance({obj}, {cls})` | Prüft, ob ein Objekt eine Instanz der angegebenen Klasse ist. |
| `M8` | `hasattr` | `expression` | `M8(obj: expr, attr: expr)` | `hasattr({obj}, {attr})` | Prüft dynamisch, ob ein Objekt ein Attribut mit dem gegebenen Namen besitzt. |
| `M9` | `getattr` | `expression` | `M9(obj: expr, attr: expr, default?: expr)` | `getattr({obj}, {attr}[, {default}])` | Liest ein Attribut dynamisch anhand seines Namens optional mit Standardwert. |
| `M10` | `setattr` | `statement` | `M10(obj: expr, attr: expr, val: expr)` | `setattr({obj}, {attr}, {val})` | Setzt ein Attribut dynamisch anhand seines Namens. |

### `M1` — `class_def`

Definiert eine Klasse optional mit einer oder mehreren Basisklassen.

- **Rolle:** `statement`
- **Signatur:** `M1(name: identifier, *bases: identifier) { ... }`
- **Python-Vorlage:** `class {name}[({bases})]:`
- **Beispiel (Qodely-Cheap):** `M1(N"Punkt"){ E1(N"__init__", N"self", N"x"){ M4(self, N"x", x) } }`
- **Beispiel (Python):** `class Punkt: ;     def __init__(self, x): ;         self.x = x`

### `M2` — `instantiate`

Erzeugt eine neue Instanz einer Klasse.

- **Rolle:** `expression`
- **Signatur:** `M2(cls: identifier, *args: expr)`
- **Python-Vorlage:** `{cls}({args})`
- **Beispiel (Qodely-Cheap):** `B1(N"p", M2(N"Punkt", 5))`
- **Beispiel (Python):** `p = Punkt(5)`

### `M3` — `attr_get`

Liest ein benanntes Attribut eines Objekts.

- **Rolle:** `expression`
- **Signatur:** `M3(obj: expr, attr: identifier)`
- **Python-Vorlage:** `{obj}.{attr}`
- **Beispiel (Qodely-Cheap):** `F1(M3(p, N"x"))`
- **Beispiel (Python):** `print(p.x)`

### `M4` — `attr_set`

Setzt ein benanntes Attribut eines Objekts.

- **Rolle:** `statement`
- **Signatur:** `M4(obj: expr, attr: identifier, val: expr)`
- **Python-Vorlage:** `{obj}.{attr} = {val}`
- **Beispiel (Qodely-Cheap):** `M4(p, N"x", 10)`
- **Beispiel (Python):** `p.x = 10`

### `M5` — `method_call`

Ruft eine Methode auf einem Objekt auf.

- **Rolle:** `both`
- **Signatur:** `M5(obj: expr, method: identifier, *args: expr)`
- **Python-Vorlage:** `{obj}.{method}({args})`
- **Beispiel (Qodely-Cheap):** `M5(p, N"verschiebe", 3)`
- **Beispiel (Python):** `p.verschiebe(3)`

### `M6` — `super_call`

Ruft eine Methode der Oberklasse über super() auf.

- **Rolle:** `both`
- **Signatur:** `M6(method: identifier, *args: expr)`
- **Python-Vorlage:** `super().{method}({args})`
- **Beispiel (Qodely-Cheap):** `M6(N"__init__", x)`
- **Beispiel (Python):** `super().__init__(x)`

### `M7` — `isinstance`

Prüft, ob ein Objekt eine Instanz der angegebenen Klasse ist.

- **Rolle:** `expression`
- **Signatur:** `M7(obj: expr, cls: identifier)`
- **Python-Vorlage:** `isinstance({obj}, {cls})`
- **Beispiel (Qodely-Cheap):** `F1(M7(p, N"Punkt"))`
- **Beispiel (Python):** `print(isinstance(p, Punkt))`

### `M8` — `hasattr`

Prüft dynamisch, ob ein Objekt ein Attribut mit dem gegebenen Namen besitzt.

- **Rolle:** `expression`
- **Signatur:** `M8(obj: expr, attr: expr)`
- **Python-Vorlage:** `hasattr({obj}, {attr})`
- **Beispiel (Qodely-Cheap):** `F1(M8(p, N"x"))`
- **Beispiel (Python):** `print(hasattr(p, "x"))`

### `M9` — `getattr`

Liest ein Attribut dynamisch anhand seines Namens optional mit Standardwert.

- **Rolle:** `expression`
- **Signatur:** `M9(obj: expr, attr: expr, default?: expr)`
- **Python-Vorlage:** `getattr({obj}, {attr}[, {default}])`
- **Beispiel (Qodely-Cheap):** `F1(M9(p, N"y", 0))`
- **Beispiel (Python):** `print(getattr(p, "y", 0))`

### `M10` — `setattr`

Setzt ein Attribut dynamisch anhand seines Namens.

- **Rolle:** `statement`
- **Signatur:** `M10(obj: expr, attr: expr, val: expr)`
- **Python-Vorlage:** `setattr({obj}, {attr}, {val})`
- **Beispiel (Qodely-Cheap):** `M10(p, N"y", 20)`
- **Beispiel (Python):** `setattr(p, "y", 20)`
