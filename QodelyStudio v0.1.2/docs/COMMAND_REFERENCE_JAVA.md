# Qodely-Cheap — Java-Befehlsreferenz (`COMMAND_REFERENCE_JAVA.md`)

> **Modus:** Java (`java`, Java 17 / Java 21, ohne Preview-Features)  
> **Version:** 0.1.2-java  
> **Gesamtanzahl Befehle:** 103 (Klassen `A`–`M` + Literalklasse `N`)

---

## Übersicht der Klassen (`N` und `A`–`M`)

| Klasse | Titel | Befehle | Beschreibung |
|---|---|---|---|
| `N` | Namen und Text | Literal `N"..."` | Sonderklasse für Bezeichner- und Textliterale in der Form N"...". N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen. Mit {expr}-Interpolation wird deterministisch Java-String-Verkettung ("..." + (expr)) erzeugt. |
| `A` | Pakete, Importe & Laufzeit | 8 | Paketdeklarationen, Importe (normal & statisch), Platzhalter, Thread.sleep, System.exit, assert und Typname. |
| `B` | Variablen, Konstanten, Zuweisungen & Casts | 11 | Lokale Variablen (var), Konstanten (final var), explizite Zuweisungen, Verbundoperatoren (+=, -=, *=, /=, %=), Typ-Casts und Null-Fallback. |
| `C` | Bedingungen & Verzweigungen | 7 | if / else if / else-Blöcke, Ternär-Ausdruck sowie Java-17-Switch-Blöcke mit Pfeil-Cases (case ... -> { ... }). |
| `D` | Schleifen & Iteration | 6 | Zählende for-Range-Schleifen, for-each über Collections, while, do-while sowie break und continue. |
| `E` | Methoden, Aufrufe & Lambdas | 6 | Statische Methoden (oder Klassenmethoden in M1), return, direkte/explizite Aufrufe sowie Ein- und Zweiparameter-Lambdas. |
| `F` | Ein- und Ausgabe (Console & Scanner) | 5 | Ausgaben über System.out.println/print/printf, Fehlerausgabe über System.err.println sowie Zeileneingabe per Scanner. |
| `G` | Collections & Streams (ArrayList, LinkedHashMap, LinkedHashSet) | 15 | Veränderliche Listen, Maps und Sets, Elementzugriffe, Sortierung sowie Stream-Transformationen (map, filter). |
| `H` | String-Operationen | 12 | Java-String-Methoden: length, toUpperCase, toLowerCase, trim, split, join, replace, contains, startsWith, endsWith, substring und format. |
| `I` | Fehlerbehandlung (try/catch/finally/throw) | 4 | Strukturierte try/catch/finally-Ketten sowie das Auslösen von RuntimeException oder typisierten Exceptions mit throw. |
| `J` | Dateien & NIO.2 (java.nio.file.Files) | 5 | Lesen, Schreiben, Zeilenlesen, Existenzprüfung und Löschen von Dateien über Files und Path.of. |
| `K` | Mathematik (java.lang.Math) | 10 | Standard-Math-Funktionen (abs, round, floor, ceil, sqrt, pow, min, max, random) sowie Math.PI. |
| `L` | Datum/Zeit, UUID & Typkonvertierung | 9 | java.time (LocalDate, LocalTime, LocalDateTime, Instant), UUID sowie String.valueOf, Integer.parseInt, Double.parseDouble und Boolean.parseBoolean. |
| `M` | Klassen & Objektorientierung | 5 | Klassen mit Auto-Konstruktor und Einfachvererbung (extends), new-Instanziierung, Feld-/super-Zugriff, instanceof und Feldzuweisung. |

---

## Sonderklasse `N` — Namen und Text

Sonderklasse für Bezeichner- und Textliterale in der Form N"...". N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen. Mit {expr}-Interpolation wird deterministisch Java-String-Verkettung ("..." + (expr)) erzeugt.

- Gültig: `N"mein_name"`, `N"Hallo Welt"`, `N"{self.owner}: {self.balance}"`
- Verboten: `N(10)`, `N1`, Rohstrings `"Hallo"`, sowie `N"10"` für numerische Parameter.

---

## Klasse `A` — Pakete, Importe & Laufzeit (8 Befehle)

Paketdeklarationen, Importe (normal & statisch), Platzhalter, Thread.sleep, System.exit, assert und Typname.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `A1` | `package` | `statement` | `A1(name)` | `package {name};` | Deklariert das Java-Paket am Dateianfang (package ...;). |
| `A2` | `import` | `statement` | `A2(target)` | `import {target};` | Importiert eine Java-Klasse oder ein Paket (import ...;). |
| `A3` | `import_static` | `statement` | `A3(target)` | `import static {target};` | Importiert ein statisches Mitglied oder alle statischen Mitglieder (import static ...;). |
| `A4` | `pass` | `statement` | `A4()` | `/* pass */` | No-Op-Platzhalteranweisung (/* pass */). |
| `A5` | `sleep_ms` | `statement` | `A5(ms)` | `try { Thread.sleep({ms}); } catch (InterruptedException _e) { Thread.currentThread().interrupt(); }` | Pausiert den aktuellen Thread für die angegebene Dauer in Millisekunden (Thread.sleep). |
| `A6` | `exit` | `statement` | `A6(code?)` | `System.exit({code});` | Beendet die JVM mit einem optionalen Exit-Code (Standard: 0). |
| `A7` | `assert` | `statement` | `A7(cond, msg?)` | `assert {cond} : {msg};` | Prüft eine Java-Zusicherung (assert cond [: msg];). |
| `A8` | `class_name` | `expression` | `A8(val)` | `((Object) ({val})).getClass().getSimpleName()` | Liefert den einfachen Java-Klassennamen eines Werts zur Laufzeit. |

### `A1` — `package`

Deklariert das Java-Paket am Dateianfang (package ...;).

- **Rolle:** `statement`
- **Signatur:** `A1(name)`
- **Java-Ausgabe:** `package {name};`
- **Beispiel (`.qc`):** `A1(demo.app) F1(N"ok")`

### `A2` — `import`

Importiert eine Java-Klasse oder ein Paket (import ...;).

- **Rolle:** `statement`
- **Signatur:** `A2(target)`
- **Java-Ausgabe:** `import {target};`
- **Beispiel (`.qc`):** `A2(java.util.Locale) F1(N"ok")`

### `A3` — `import_static`

Importiert ein statisches Mitglied oder alle statischen Mitglieder (import static ...;).

- **Rolle:** `statement`
- **Signatur:** `A3(target)`
- **Java-Ausgabe:** `import static {target};`
- **Beispiel (`.qc`):** `A3(java.lang.Math.PI) F1(PI)`

### `A4` — `pass`

No-Op-Platzhalteranweisung (/* pass */).

- **Rolle:** `statement`
- **Signatur:** `A4()`
- **Java-Ausgabe:** `/* pass */`
- **Beispiel (`.qc`):** `C1(True) { A4() }`

### `A5` — `sleep_ms`

Pausiert den aktuellen Thread für die angegebene Dauer in Millisekunden (Thread.sleep).

- **Rolle:** `statement`
- **Signatur:** `A5(ms)`
- **Java-Ausgabe:** `try { Thread.sleep({ms}); } catch (InterruptedException _e) { Thread.currentThread().interrupt(); }`
- **Beispiel (`.qc`):** `A5(10)`

### `A6` — `exit`

Beendet die JVM mit einem optionalen Exit-Code (Standard: 0).

- **Rolle:** `statement`
- **Signatur:** `A6(code?)`
- **Java-Ausgabe:** `System.exit({code});`
- **Beispiel (`.qc`):** `C1(False) { A6(0) }`

### `A7` — `assert`

Prüft eine Java-Zusicherung (assert cond [: msg];).

- **Rolle:** `statement`
- **Signatur:** `A7(cond, msg?)`
- **Java-Ausgabe:** `assert {cond} : {msg};`
- **Beispiel (`.qc`):** `B1(x, 5) A7(x > 0, N"x muss positiv sein")`

### `A8` — `class_name`

Liefert den einfachen Java-Klassennamen eines Werts zur Laufzeit.

- **Rolle:** `expression`
- **Signatur:** `A8(val)`
- **Java-Ausgabe:** `((Object) ({val})).getClass().getSimpleName()`
- **Beispiel (`.qc`):** `B1(t, A8(42)) F1(t)`

---

## Klasse `B` — Variablen, Konstanten, Zuweisungen & Casts (11 Befehle)

Lokale Variablen (var), Konstanten (final var), explizite Zuweisungen, Verbundoperatoren (+=, -=, *=, /=, %=), Typ-Casts und Null-Fallback.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `B1` | `var_decl` | `statement` | `B1(name, val)` | `var {name} = {val};` | Deklariert eine lokale Variable mit var (bzw. Object bei None) oder weist einer bestehenden Variable/einem Feld zu. |
| `B2` | `const_decl` | `statement` | `B2(name, val)` | `final var {name} = {val};` | Deklariert eine unveränderliche lokale Konstante mit final var. |
| `B3` | `assign` | `statement` | `B3(target, val)` | `{target} = {val};` | Weist einer bereits deklarierten Variable oder einem Objektfeld einen neuen Wert zu (=). |
| `B4` | `add_assign` | `statement` | `B4(target, val)` | `{target} += {val};` | Addiert oder konkateniert einen Wert direkt auf eine Variable oder ein Feld (+=). |
| `B5` | `sub_assign` | `statement` | `B5(target, val)` | `{target} -= {val};` | Subtrahiert einen numerischen Wert direkt von einer Variable oder einem Feld (-=). |
| `B6` | `mul_assign` | `statement` | `B6(target, val)` | `{target} *= {val};` | Multipliziert eine Variable oder ein Feld direkt mit einem Faktor (*=). |
| `B7` | `div_assign` | `statement` | `B7(target, val)` | `{target} /= {val};` | Dividiert eine Variable oder ein Feld direkt durch einen Divisor (/=). |
| `B8` | `mod_assign` | `statement` | `B8(target, val)` | `{target} %= {val};` | Berechnet den Divisionsrest direkt auf eine Variable oder ein Feld (%=). |
| `B9` | `cast` | `expression` | `B9(expr, type)` | `(({type}) ({expr}))` | Führt einen expliziten Java-Typ-Cast aus (((Type) (expr))). |
| `B10` | `nullish` | `expression` | `B10(val, fallback)` | `Objects.requireNonNullElse({val}, {fallback})` | Liefert einen Ersatzwert, falls der erste Ausdruck null ist (Objects.requireNonNullElse). |
| `B11` | `typed_var` | `statement` | `B11(type, name, val)` | `{type} {name} = {val};` | Deklariert eine explizit typisierte lokale Variable (Type name = val;). |

### `B1` — `var_decl`

Deklariert eine lokale Variable mit var (bzw. Object bei None) oder weist einer bestehenden Variable/einem Feld zu.

- **Rolle:** `statement`
- **Signatur:** `B1(name, val)`
- **Java-Ausgabe:** `var {name} = {val};`
- **Beispiel 1 (`.qc`):** `B1(x, 10) F1(x)`
- **Beispiel 2 (`.qc`):** `B1(empty, None) F1(empty)`

### `B2` — `const_decl`

Deklariert eine unveränderliche lokale Konstante mit final var.

- **Rolle:** `statement`
- **Signatur:** `B2(name, val)`
- **Java-Ausgabe:** `final var {name} = {val};`
- **Beispiel (`.qc`):** `B2(PI, 3.14159) F1(PI)`

### `B3` — `assign`

Weist einer bereits deklarierten Variable oder einem Objektfeld einen neuen Wert zu (=).

- **Rolle:** `statement`
- **Signatur:** `B3(target, val)`
- **Java-Ausgabe:** `{target} = {val};`
- **Beispiel (`.qc`):** `B1(x, 1) B3(x, 42) F1(x)`

### `B4` — `add_assign`

Addiert oder konkateniert einen Wert direkt auf eine Variable oder ein Feld (+=).

- **Rolle:** `statement`
- **Signatur:** `B4(target, val)`
- **Java-Ausgabe:** `{target} += {val};`
- **Beispiel (`.qc`):** `B1(s, 10) B4(s, 5) F1(s)`

### `B5` — `sub_assign`

Subtrahiert einen numerischen Wert direkt von einer Variable oder einem Feld (-=).

- **Rolle:** `statement`
- **Signatur:** `B5(target, val)`
- **Java-Ausgabe:** `{target} -= {val};`
- **Beispiel (`.qc`):** `B1(s, 10) B5(s, 3) F1(s)`

### `B6` — `mul_assign`

Multipliziert eine Variable oder ein Feld direkt mit einem Faktor (*=).

- **Rolle:** `statement`
- **Signatur:** `B6(target, val)`
- **Java-Ausgabe:** `{target} *= {val};`
- **Beispiel (`.qc`):** `B1(s, 4) B6(s, 3) F1(s)`

### `B7` — `div_assign`

Dividiert eine Variable oder ein Feld direkt durch einen Divisor (/=).

- **Rolle:** `statement`
- **Signatur:** `B7(target, val)`
- **Java-Ausgabe:** `{target} /= {val};`
- **Beispiel (`.qc`):** `B1(s, 20) B7(s, 4) F1(s)`

### `B8` — `mod_assign`

Berechnet den Divisionsrest direkt auf eine Variable oder ein Feld (%=).

- **Rolle:** `statement`
- **Signatur:** `B8(target, val)`
- **Java-Ausgabe:** `{target} %= {val};`
- **Beispiel (`.qc`):** `B1(s, 10) B8(s, 3) F1(s)`

### `B9` — `cast`

Führt einen expliziten Java-Typ-Cast aus (((Type) (expr))).

- **Rolle:** `expression`
- **Signatur:** `B9(expr, type)`
- **Java-Ausgabe:** `(({type}) ({expr}))`
- **Beispiel (`.qc`):** `B1(n, B9(3.7, int)) F1(n)`

### `B10` — `nullish`

Liefert einen Ersatzwert, falls der erste Ausdruck null ist (Objects.requireNonNullElse).

- **Rolle:** `expression`
- **Signatur:** `B10(val, fallback)`
- **Java-Ausgabe:** `Objects.requireNonNullElse({val}, {fallback})`
- **Auto-Imports:** `import java.util.Objects;`
- **Beispiel (`.qc`):** `B1(label, B10(None, N"Standard")) F1(label)`

### `B11` — `typed_var`

Deklariert eine explizit typisierte lokale Variable (Type name = val;).

- **Rolle:** `statement`
- **Signatur:** `B11(type, name, val)`
- **Java-Ausgabe:** `{type} {name} = {val};`
- **Beispiel (`.qc`):** `B11(double, ratio, 0.5) F1(ratio)`

---

## Klasse `C` — Bedingungen & Verzweigungen (7 Befehle)

if / else if / else-Blöcke, Ternär-Ausdruck sowie Java-17-Switch-Blöcke mit Pfeil-Cases (case ... -> { ... }).

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `C1` | `if` | `statement` | `C1(cond) { ... }` | `if ({cond}) { \n     ... \n }` | Startet eine bedingte Verzweigung (if). |
| `C2` | `else_if` | `statement` | `C2(cond) { ... }` | `else if ({cond}) { \n     ... \n }` | Fügt eine weitere Bedingungsklausel (else if) an C1 oder C2 an. |
| `C3` | `else` | `statement` | `C3() { ... }` | `else { \n     ... \n }` | Fügt einen abschließenden Alternativzweig (else) an C1 oder C2 an. |
| `C4` | `ternary` | `expression` | `C4(cond, t, f)` | `({cond} ? {t} : {f})` | Bedingter Ternär-Ausdruck ((cond ? t : f)). |
| `C5` | `switch` | `statement` | `C5(expr) { ... }` | `switch ({expr}) { \n     ... \n }` | Startet eine Java-17-Switch-Anweisung mit C6/C7-Zweigen. |
| `C6` | `case` | `statement` | `C6(val) { ... }` | `case {val} -> { \n     ... \n }` | Definiert einen Pfeil-Case-Zweig (case val -> { ... }) innerhalb von C5. |
| `C7` | `default_case` | `statement` | `C7() { ... }` | `default -> { \n     ... \n }` | Definiert den Standardzweig (default -> { ... }) innerhalb von C5. |

### `C1` — `if`

Startet eine bedingte Verzweigung (if).

- **Rolle:** `statement`
- **Signatur:** `C1(cond) { ... }`
- **Java-Ausgabe:** `if ({cond}) { /     ... / }`
- **Beispiel (`.qc`):** `B1(x, 5) C1(x > 0) { F1(N"positiv") }`

### `C2` — `else_if`

Fügt eine weitere Bedingungsklausel (else if) an C1 oder C2 an.

- **Rolle:** `statement`
- **Signatur:** `C2(cond) { ... }`
- **Java-Ausgabe:** `else if ({cond}) { /     ... / }`
- **Kette nach:** `C1`, `C2`
- **Beispiel (`.qc`):** `B1(x, 0) C1(x > 0) { F1(N"+") } C2(x == 0) { F1(N"0") }`

### `C3` — `else`

Fügt einen abschließenden Alternativzweig (else) an C1 oder C2 an.

- **Rolle:** `statement`
- **Signatur:** `C3() { ... }`
- **Java-Ausgabe:** `else { /     ... / }`
- **Kette nach:** `C1`, `C2`
- **Beispiel (`.qc`):** `B1(x, -1) C1(x > 0) { F1(N"+") } C3 { F1(N"-") }`

### `C4` — `ternary`

Bedingter Ternär-Ausdruck ((cond ? t : f)).

- **Rolle:** `expression`
- **Signatur:** `C4(cond, t, f)`
- **Java-Ausgabe:** `({cond} ? {t} : {f})`
- **Beispiel (`.qc`):** `B1(tag, C4(True, N"ja", N"nein")) F1(tag)`

### `C5` — `switch`

Startet eine Java-17-Switch-Anweisung mit C6/C7-Zweigen.

- **Rolle:** `statement`
- **Signatur:** `C5(expr) { ... }`
- **Java-Ausgabe:** `switch ({expr}) { /     ... / }`
- **Beispiel (`.qc`):** `B1(day, 1) C5(day) { C6(1) { F1(N"Mon") } C7 { F1(N"Other") } }`

### `C6` — `case`

Definiert einen Pfeil-Case-Zweig (case val -> { ... }) innerhalb von C5.

- **Rolle:** `statement`
- **Signatur:** `C6(val) { ... }`
- **Java-Ausgabe:** `case {val} -> { /     ... / }`
- **Nur innerhalb von:** `C5`
- **Beispiel (`.qc`):** `B1(code, N"A") C5(code) { C6(N"A") { F1(N"Alpha") } C7 { F1(N"Other") } }`

### `C7` — `default_case`

Definiert den Standardzweig (default -> { ... }) innerhalb von C5.

- **Rolle:** `statement`
- **Signatur:** `C7() { ... }`
- **Java-Ausgabe:** `default -> { /     ... / }`
- **Nur innerhalb von:** `C5`
- **Beispiel (`.qc`):** `B1(n, 9) C5(n) { C6(1) { F1(N"eins") } C7 { F1(N"sonst") } }`

---

## Klasse `D` — Schleifen & Iteration (6 Befehle)

Zählende for-Range-Schleifen, for-each über Collections, while, do-while sowie break und continue.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `D1` | `for_range` | `statement` | `D1(var, start, stop?, step?) { ... }` | `for (int {var} = {start}; {var} < {stop}; {var} += {step}) { \n     ... \n }` | Zählende for-Schleife über (stop), (start, stop) oder (start, stop, step). |
| `D2` | `for_each` | `statement` | `D2(var, iterable) { ... }` | `for (var {var} : {iterable}) { \n     ... \n }` | Iteriert mit Enhanced-for (for (var x : col)) über Liste, Set, Map oder String. |
| `D3` | `while` | `statement` | `D3(cond) { ... }` | `while ({cond}) { \n     ... \n }` | Wiederholt einen Block, solange die Bedingung erfüllt ist (while). |
| `D4` | `do_while` | `statement` | `D4(cond) { ... }` | `do { \n     ... \n } while ({cond});` | Fußgesteuerte Schleife (do { ... } while (cond);). |
| `D5` | `break` | `statement` | `D5()` | `break;` | Bricht die unmittelbar umschließende Schleife ab (break;). |
| `D6` | `continue` | `statement` | `D6()` | `continue;` | Springt unmittelbar zur nächsten Iteration der umschließenden Schleife (continue;). |

### `D1` — `for_range`

Zählende for-Schleife über (stop), (start, stop) oder (start, stop, step).

- **Rolle:** `statement`
- **Signatur:** `D1(var, start, stop?, step?) { ... }`
- **Java-Ausgabe:** `for (int {var} = {start}; {var} < {stop}; {var} += {step}) { /     ... / }`
- **Beispiel 1 (`.qc`):** `D1(i, 3) { F1(i) }`
- **Beispiel 2 (`.qc`):** `D1(i, 0, 6, 2) { F1(i) }`

### `D2` — `for_each`

Iteriert mit Enhanced-for (for (var x : col)) über Liste, Set, Map oder String.

- **Rolle:** `statement`
- **Signatur:** `D2(var, iterable) { ... }`
- **Java-Ausgabe:** `for (var {var} : {iterable}) { /     ... / }`
- **Beispiel (`.qc`):** `D2(x, G1(10, 20, 30)) { F1(x) }`

### `D3` — `while`

Wiederholt einen Block, solange die Bedingung erfüllt ist (while).

- **Rolle:** `statement`
- **Signatur:** `D3(cond) { ... }`
- **Java-Ausgabe:** `while ({cond}) { /     ... / }`
- **Beispiel (`.qc`):** `B1(n, 3) D3(n > 0) { B5(n, 1) }`

### `D4` — `do_while`

Fußgesteuerte Schleife (do { ... } while (cond);).

- **Rolle:** `statement`
- **Signatur:** `D4(cond) { ... }`
- **Java-Ausgabe:** `do { /     ... / } while ({cond});`
- **Beispiel (`.qc`):** `B1(n, 0) D4(n < 2) { B4(n, 1) }`

### `D5` — `break`

Bricht die unmittelbar umschließende Schleife ab (break;).

- **Rolle:** `statement`
- **Signatur:** `D5()`
- **Java-Ausgabe:** `break;`
- **Nur innerhalb von:** `D1`, `D2`, `D3`, `D4`
- **Beispiel (`.qc`):** `D1(i, 5) { C1(i == 2) { D5() } }`

### `D6` — `continue`

Springt unmittelbar zur nächsten Iteration der umschließenden Schleife (continue;).

- **Rolle:** `statement`
- **Signatur:** `D6()`
- **Java-Ausgabe:** `continue;`
- **Nur innerhalb von:** `D1`, `D2`, `D3`, `D4`
- **Beispiel (`.qc`):** `D1(i, 5) { C1(i == 2) { D6() } F1(i) }`

---

## Klasse `E` — Methoden, Aufrufe & Lambdas (6 Befehle)

Statische Methoden (oder Klassenmethoden in M1), return, direkte/explizite Aufrufe sowie Ein- und Zweiparameter-Lambdas.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `E1` | `method` | `statement` | `E1(name, *params) { ... }` | `static <Ret> {name}(<Params>) { \n     ... \n }` | Definiert eine statische Methode in Main oder eine Instanzmethode innerhalb einer M1-Klasse (Typen werden deterministisch inferiert). |
| `E2` | `return` | `statement` | `E2(val?)` | `return {val};` | Gibt optional einen Wert aus einer E1-Methode zurück (return [val];). |
| `E3` | `call` | `both` | `E3(name, *args)` | `{name}({args})` | Ruft eine statische oder lokale Methode explizit mit Argumenten auf. |
| `E4` | `lambda` | `expression` | `E4(param, body)` | `({param} -> {body})` | Erzeugt einen Java-Lambda-Ausdruck mit einem Parameter ((param -> body)). |
| `E5` | `method_call` | `both` | `E5(obj, method, *args)` | `{obj}.{method}({args})` | Ruft eine Methode auf einem Objekt auf (obj.method(args...)). |
| `E6` | `bi_lambda` | `expression` | `E6(p1, p2, body)` | `(({p1}, {p2}) -> {body})` | Erzeugt einen Java-Lambda-Ausdruck mit zwei Parametern (((p1, p2) -> body)). |

### `E1` — `method`

Definiert eine statische Methode in Main oder eine Instanzmethode innerhalb einer M1-Klasse (Typen werden deterministisch inferiert).

- **Rolle:** `statement`
- **Signatur:** `E1(name, *params) { ... }`
- **Java-Ausgabe:** `static <Ret> {name}(<Params>) { /     ... / }`
- **Beispiel (`.qc`):** `E1(add, a, b) { E2(a + b) } F1(add(3, 4))`

### `E2` — `return`

Gibt optional einen Wert aus einer E1-Methode zurück (return [val];).

- **Rolle:** `statement`
- **Signatur:** `E2(val?)`
- **Java-Ausgabe:** `return {val};`
- **Nur innerhalb von:** `E1`
- **Beispiel (`.qc`):** `E1(square, x) { E2(x * x) } F1(square(5))`

### `E3` — `call`

Ruft eine statische oder lokale Methode explizit mit Argumenten auf.

- **Rolle:** `both`
- **Signatur:** `E3(name, *args)`
- **Java-Ausgabe:** `{name}({args})`
- **Beispiel (`.qc`):** `E1(dbl, x) { E2(x * 2) } F1(E3(dbl, 21))`

### `E4` — `lambda`

Erzeugt einen Java-Lambda-Ausdruck mit einem Parameter ((param -> body)).

- **Rolle:** `expression`
- **Signatur:** `E4(param, body)`
- **Java-Ausgabe:** `({param} -> {body})`
- **Beispiel (`.qc`):** `B1(ys, G11(G1(1, 2, 3), E4(x, x * 2))) F1(ys)`

### `E5` — `method_call`

Ruft eine Methode auf einem Objekt auf (obj.method(args...)).

- **Rolle:** `both`
- **Signatur:** `E5(obj, method, *args)`
- **Java-Ausgabe:** `{obj}.{method}({args})`
- **Beispiel (`.qc`):** `B1(u, E5(N"hallo", toUpperCase)) F1(u)`

### `E6` — `bi_lambda`

Erzeugt einen Java-Lambda-Ausdruck mit zwei Parametern (((p1, p2) -> body)).

- **Rolle:** `expression`
- **Signatur:** `E6(p1, p2, body)`
- **Java-Ausgabe:** `(({p1}, {p2}) -> {body})`
- **Beispiel (`.qc`):** `B1(adder, E6(a, b, a + b)) F1(adder.apply(2, 3))`

---

## Klasse `F` — Ein- und Ausgabe (Console & Scanner) (5 Befehle)

Ausgaben über System.out.println/print/printf, Fehlerausgabe über System.err.println sowie Zeileneingabe per Scanner.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `F1` | `println` | `statement` | `F1(*vals)` | `System.out.println({vals});` | Gibt null, einen oder mehrere Werte mit Zeilenumbruch auf System.out aus. |
| `F2` | `print` | `statement` | `F2(val)` | `System.out.print({val});` | Gibt einen Wert ohne Zeilenumbruch auf System.out aus. |
| `F3` | `printf` | `statement` | `F3(fmt, *args)` | `System.out.printf({fmt}, {args});` | Gibt formatierten Text über System.out.printf aus. |
| `F4` | `err_println` | `statement` | `F4(*vals)` | `System.err.println({vals});` | Gibt eine Fehlermeldung mit Zeilenumbruch auf System.err aus. |
| `F5` | `input_line` | `expression` | `F5(prompt?)` | `_readLine({prompt})` | Liest eine Textzeile von System.in mittels Scanner (optional mit Prompt). |

### `F1` — `println`

Gibt null, einen oder mehrere Werte mit Zeilenumbruch auf System.out aus.

- **Rolle:** `statement`
- **Signatur:** `F1(*vals)`
- **Java-Ausgabe:** `System.out.println({vals});`
- **Beispiel 1 (`.qc`):** `F1(N"Hallo Java")`
- **Beispiel 2 (`.qc`):** `F1(N"Summe:", 42)`

### `F2` — `print`

Gibt einen Wert ohne Zeilenumbruch auf System.out aus.

- **Rolle:** `statement`
- **Signatur:** `F2(val)`
- **Java-Ausgabe:** `System.out.print({val});`
- **Beispiel (`.qc`):** `F2(N"Hallo ") F1(N"Welt")`

### `F3` — `printf`

Gibt formatierten Text über System.out.printf aus.

- **Rolle:** `statement`
- **Signatur:** `F3(fmt, *args)`
- **Java-Ausgabe:** `System.out.printf({fmt}, {args});`
- **Beispiel (`.qc`):** `F3(N"%s=%d\n", N"x", 7)`

### `F4` — `err_println`

Gibt eine Fehlermeldung mit Zeilenumbruch auf System.err aus.

- **Rolle:** `statement`
- **Signatur:** `F4(*vals)`
- **Java-Ausgabe:** `System.err.println({vals});`
- **Beispiel (`.qc`):** `F4(N"Fehler aufgetreten")`

### `F5` — `input_line`

Liest eine Textzeile von System.in mittels Scanner (optional mit Prompt).

- **Rolle:** `expression`
- **Signatur:** `F5(prompt?)`
- **Java-Ausgabe:** `_readLine({prompt})`
- **Auto-Imports:** `import java.util.Scanner;`
- **Beispiel (`.qc`):** `C1(False) { B1(line, F5(N"Name: ")) F1(line) }`

---

## Klasse `G` — Collections & Streams (ArrayList, LinkedHashMap, LinkedHashSet) (15 Befehle)

Veränderliche Listen, Maps und Sets, Elementzugriffe, Sortierung sowie Stream-Transformationen (map, filter).

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `G1` | `list` | `expression` | `G1(*items)` | `new ArrayList<>(List.of({items}))` | Erstellt eine veränderliche ArrayList aus null oder mehr Elementen. |
| `G2` | `map` | `expression` | `G2(*kv)` | `new LinkedHashMap<>(Map.of({kv}))` | Erstellt eine veränderliche LinkedHashMap aus abwechselnden Schlüssel-Wert-Paaren. |
| `G3` | `set` | `expression` | `G3(*items)` | `new LinkedHashSet<>(List.of({items}))` | Erstellt ein veränderliches LinkedHashSet (erhält Einfügereihenfolge, dedupliziert sicher). |
| `G4` | `add` | `statement` | `G4(col, item)` | `{col}.add({item});` | Fügt einer Liste oder einem Set ein Element hinzu (col.add(item);). |
| `G5` | `get` | `expression` | `G5(col, key)` | `{col}.get({key})` | Liest ein Element per Index aus einer Liste oder per Schlüssel aus einer Map (col.get(key)). |
| `G6` | `set` | `statement` | `G6(col, key, val)` | `{col}.set({key}, {val});` | Aktualisiert ein Element in einer Liste (col.set(idx, val)) oder Map (col.put(k, val)). |
| `G7` | `remove` | `both` | `G7(col, key)` | `{col}.remove({key})` | Entfernt ein Element per Index/Schlüssel/Wert aus List, Map oder Set (col.remove(arg)). |
| `G8` | `size` | `expression` | `G8(col)` | `{col}.size()` | Liefert die Anzahl der Elemente einer Collection oder Map (col.size()). |
| `G9` | `contains` | `expression` | `G9(col, item)` | `{col}.contains({item})` | Prüft, ob ein Element in List/Set (contains) oder ein Schlüssel in Map (containsKey) enthalten ist. |
| `G10` | `sort` | `statement` | `G10(list)` | `Collections.sort({list});` | Sortiert eine veränderliche Liste in-place in natürlicher Ordnung (Collections.sort). |
| `G11` | `stream_map` | `expression` | `G11(col, fn)` | `{col}.stream().map({fn}).toList()` | Transformiert jedes Element einer Collection per Java Stream API (.stream().map(fn).toList()). |
| `G12` | `stream_filter` | `expression` | `G12(col, pred)` | `{col}.stream().filter({pred}).toList()` | Filtert Elemente einer Collection per Java Stream API (.stream().filter(pred).toList()). |
| `G13` | `map_put` | `statement` | `G13(map, key, val)` | `{map}.put({key}, {val});` | Setzt einen Schlüssel-Wert-Eintrag in einer Map (map.put(key, val);). |
| `G14` | `map_keys` | `expression` | `G14(map)` | `new ArrayList<>({map}.keySet())` | Liefert alle Schlüssel einer Map als neue ArrayList. |
| `G15` | `map_values` | `expression` | `G15(map)` | `new ArrayList<>({map}.values())` | Liefert alle Werte einer Map als neue ArrayList. |

### `G1` — `list`

Erstellt eine veränderliche ArrayList aus null oder mehr Elementen.

- **Rolle:** `expression`
- **Signatur:** `G1(*items)`
- **Java-Ausgabe:** `new ArrayList<>(List.of({items}))`
- **Auto-Imports:** `import java.util.ArrayList;`
- **Beispiel (`.qc`):** `B1(xs, G1(1, 2, 3)) F1(xs)`

### `G2` — `map`

Erstellt eine veränderliche LinkedHashMap aus abwechselnden Schlüssel-Wert-Paaren.

- **Rolle:** `expression`
- **Signatur:** `G2(*kv)`
- **Java-Ausgabe:** `new LinkedHashMap<>(Map.of({kv}))`
- **Auto-Imports:** `import java.util.LinkedHashMap;`
- **Beispiel (`.qc`):** `B1(m, G2(N"a", 1, N"b", 2)) F1(m)`

### `G3` — `set`

Erstellt ein veränderliches LinkedHashSet (erhält Einfügereihenfolge, dedupliziert sicher).

- **Rolle:** `expression`
- **Signatur:** `G3(*items)`
- **Java-Ausgabe:** `new LinkedHashSet<>(List.of({items}))`
- **Auto-Imports:** `import java.util.LinkedHashSet;`
- **Beispiel (`.qc`):** `B1(s, G3(1, 2, 2, 3)) F1(s)`

### `G4` — `add`

Fügt einer Liste oder einem Set ein Element hinzu (col.add(item);).

- **Rolle:** `statement`
- **Signatur:** `G4(col, item)`
- **Java-Ausgabe:** `{col}.add({item});`
- **Beispiel (`.qc`):** `B1(xs, G1(1, 2)) G4(xs, 3) F1(xs)`

### `G5` — `get`

Liest ein Element per Index aus einer Liste oder per Schlüssel aus einer Map (col.get(key)).

- **Rolle:** `expression`
- **Signatur:** `G5(col, key)`
- **Java-Ausgabe:** `{col}.get({key})`
- **Beispiel (`.qc`):** `B1(xs, G1(10, 20)) F1(G5(xs, 1))`

### `G6` — `set`

Aktualisiert ein Element in einer Liste (col.set(idx, val)) oder Map (col.put(k, val)).

- **Rolle:** `statement`
- **Signatur:** `G6(col, key, val)`
- **Java-Ausgabe:** `{col}.set({key}, {val});`
- **Beispiel (`.qc`):** `B1(xs, G1(1, 2)) G6(xs, 0, 99) F1(xs)`

### `G7` — `remove`

Entfernt ein Element per Index/Schlüssel/Wert aus List, Map oder Set (col.remove(arg)).

- **Rolle:** `both`
- **Signatur:** `G7(col, key)`
- **Java-Ausgabe:** `{col}.remove({key})`
- **Beispiel (`.qc`):** `B1(xs, G1(10, 20, 30)) G7(xs, 1) F1(xs)`

### `G8` — `size`

Liefert die Anzahl der Elemente einer Collection oder Map (col.size()).

- **Rolle:** `expression`
- **Signatur:** `G8(col)`
- **Java-Ausgabe:** `{col}.size()`
- **Beispiel (`.qc`):** `B1(n, G8(G1(1, 2, 3))) F1(n)`

### `G9` — `contains`

Prüft, ob ein Element in List/Set (contains) oder ein Schlüssel in Map (containsKey) enthalten ist.

- **Rolle:** `expression`
- **Signatur:** `G9(col, item)`
- **Java-Ausgabe:** `{col}.contains({item})`
- **Beispiel (`.qc`):** `B1(ok, G9(G1(1, 2, 3), 2)) F1(ok)`

### `G10` — `sort`

Sortiert eine veränderliche Liste in-place in natürlicher Ordnung (Collections.sort).

- **Rolle:** `statement`
- **Signatur:** `G10(list)`
- **Java-Ausgabe:** `Collections.sort({list});`
- **Auto-Imports:** `import java.util.Collections;`
- **Beispiel (`.qc`):** `B1(xs, G1(3, 1, 2)) G10(xs) F1(xs)`

### `G11` — `stream_map`

Transformiert jedes Element einer Collection per Java Stream API (.stream().map(fn).toList()).

- **Rolle:** `expression`
- **Signatur:** `G11(col, fn)`
- **Java-Ausgabe:** `{col}.stream().map({fn}).toList()`
- **Beispiel (`.qc`):** `B1(doubled, G11(G1(1, 2, 3), E4(x, x * 2))) F1(doubled)`

### `G12` — `stream_filter`

Filtert Elemente einer Collection per Java Stream API (.stream().filter(pred).toList()).

- **Rolle:** `expression`
- **Signatur:** `G12(col, pred)`
- **Java-Ausgabe:** `{col}.stream().filter({pred}).toList()`
- **Beispiel (`.qc`):** `B1(big, G12(G1(1, 2, 3, 4), E4(x, x > 2))) F1(big)`

### `G13` — `map_put`

Setzt einen Schlüssel-Wert-Eintrag in einer Map (map.put(key, val);).

- **Rolle:** `statement`
- **Signatur:** `G13(map, key, val)`
- **Java-Ausgabe:** `{map}.put({key}, {val});`
- **Beispiel (`.qc`):** `B1(m, G2(N"a", 1)) G13(m, N"b", 2) F1(m)`

### `G14` — `map_keys`

Liefert alle Schlüssel einer Map als neue ArrayList.

- **Rolle:** `expression`
- **Signatur:** `G14(map)`
- **Java-Ausgabe:** `new ArrayList<>({map}.keySet())`
- **Auto-Imports:** `import java.util.ArrayList;`
- **Beispiel (`.qc`):** `B1(m, G2(N"a", 1, N"b", 2)) F1(G14(m))`

### `G15` — `map_values`

Liefert alle Werte einer Map als neue ArrayList.

- **Rolle:** `expression`
- **Signatur:** `G15(map)`
- **Java-Ausgabe:** `new ArrayList<>({map}.values())`
- **Auto-Imports:** `import java.util.ArrayList;`
- **Beispiel (`.qc`):** `B1(m, G2(N"a", 1, N"b", 2)) F1(G15(m))`

---

## Klasse `H` — String-Operationen (12 Befehle)

Java-String-Methoden: length, toUpperCase, toLowerCase, trim, split, join, replace, contains, startsWith, endsWith, substring und format.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `H1` | `str_length` | `expression` | `H1(s)` | `{s}.length()` | Liefert die Zeichenanzahl eines Strings (s.length()). |
| `H2` | `str_upper` | `expression` | `H2(s)` | `{s}.toUpperCase()` | Wandelt eine Zeichenkette in Großbuchstaben um (s.toUpperCase()). |
| `H3` | `str_lower` | `expression` | `H3(s)` | `{s}.toLowerCase()` | Wandelt eine Zeichenkette in Kleinbuchstaben um (s.toLowerCase()). |
| `H4` | `str_trim` | `expression` | `H4(s)` | `{s}.trim()` | Entfernt führende und abschließende Leerzeichen (s.trim()). |
| `H5` | `str_split` | `expression` | `H5(s, sep)` | `new ArrayList<>(Arrays.asList({s}.split(Pattern.quote({sep}))))` | Teilt eine Zeichenkette anhand eines literalen Trennzeichens in eine List<String>. |
| `H6` | `str_join` | `expression` | `H6(sep, items)` | `String.join({sep}, {items})` | Verbindet eine Liste von Strings mit einem Trennzeichen (String.join(sep, items)). |
| `H7` | `str_replace` | `expression` | `H7(s, old, new)` | `{s}.replace({old}, {new})` | Ersetzt alle literalen Vorkommen eines Teilstrings (s.replace(old, new)). |
| `H8` | `str_contains` | `expression` | `H8(s, sub)` | `{s}.contains({sub})` | Prüft, ob ein Teilstring enthalten ist (s.contains(sub)). |
| `H9` | `str_starts_with` | `expression` | `H9(s, prefix)` | `{s}.startsWith({prefix})` | Prüft, ob ein String mit einem Präfix beginnt (s.startsWith(prefix)). |
| `H10` | `str_ends_with` | `expression` | `H10(s, suffix)` | `{s}.endsWith({suffix})` | Prüft, ob ein String mit einem Suffix endet (s.endsWith(suffix)). |
| `H11` | `str_substring` | `expression` | `H11(s, start, end?)` | `{s}.substring({start}, {end})` | Extrahiert einen Teilstring per Start- und optionalem Endindex (s.substring(start[, end])). |
| `H12` | `str_format` | `expression` | `H12(fmt, *args)` | `String.format({fmt}, {args})` | Formatiert eine Zeichenkette mittels String.format(fmt, args...). |

### `H1` — `str_length`

Liefert die Zeichenanzahl eines Strings (s.length()).

- **Rolle:** `expression`
- **Signatur:** `H1(s)`
- **Java-Ausgabe:** `{s}.length()`
- **Beispiel (`.qc`):** `F1(H1(N"Qodely"))`

### `H2` — `str_upper`

Wandelt eine Zeichenkette in Großbuchstaben um (s.toUpperCase()).

- **Rolle:** `expression`
- **Signatur:** `H2(s)`
- **Java-Ausgabe:** `{s}.toUpperCase()`
- **Beispiel (`.qc`):** `F1(H2(N"hallo"))`

### `H3` — `str_lower`

Wandelt eine Zeichenkette in Kleinbuchstaben um (s.toLowerCase()).

- **Rolle:** `expression`
- **Signatur:** `H3(s)`
- **Java-Ausgabe:** `{s}.toLowerCase()`
- **Beispiel (`.qc`):** `F1(H3(N"HALLO"))`

### `H4` — `str_trim`

Entfernt führende und abschließende Leerzeichen (s.trim()).

- **Rolle:** `expression`
- **Signatur:** `H4(s)`
- **Java-Ausgabe:** `{s}.trim()`
- **Beispiel (`.qc`):** `F1(H4(N"  hi  "))`

### `H5` — `str_split`

Teilt eine Zeichenkette anhand eines literalen Trennzeichens in eine List<String>.

- **Rolle:** `expression`
- **Signatur:** `H5(s, sep)`
- **Java-Ausgabe:** `new ArrayList<>(Arrays.asList({s}.split(Pattern.quote({sep}))))`
- **Auto-Imports:** `import java.util.ArrayList;`, `import java.util.Arrays;`, `import java.util.regex.Pattern;`
- **Beispiel (`.qc`):** `B1(parts, H5(N"a,b,c", N",")) F1(parts)`

### `H6` — `str_join`

Verbindet eine Liste von Strings mit einem Trennzeichen (String.join(sep, items)).

- **Rolle:** `expression`
- **Signatur:** `H6(sep, items)`
- **Java-Ausgabe:** `String.join({sep}, {items})`
- **Beispiel (`.qc`):** `F1(H6(N"-", G1(N"a", N"b", N"c")))`

### `H7` — `str_replace`

Ersetzt alle literalen Vorkommen eines Teilstrings (s.replace(old, new)).

- **Rolle:** `expression`
- **Signatur:** `H7(s, old, new)`
- **Java-Ausgabe:** `{s}.replace({old}, {new})`
- **Beispiel (`.qc`):** `F1(H7(N"a-b-c", N"-", N"_"))`

### `H8` — `str_contains`

Prüft, ob ein Teilstring enthalten ist (s.contains(sub)).

- **Rolle:** `expression`
- **Signatur:** `H8(s, sub)`
- **Java-Ausgabe:** `{s}.contains({sub})`
- **Beispiel (`.qc`):** `F1(H8(N"Qodely-Cheap", N"Cheap"))`

### `H9` — `str_starts_with`

Prüft, ob ein String mit einem Präfix beginnt (s.startsWith(prefix)).

- **Rolle:** `expression`
- **Signatur:** `H9(s, prefix)`
- **Java-Ausgabe:** `{s}.startsWith({prefix})`
- **Beispiel (`.qc`):** `F1(H9(N"Java21", N"Java"))`

### `H10` — `str_ends_with`

Prüft, ob ein String mit einem Suffix endet (s.endsWith(suffix)).

- **Rolle:** `expression`
- **Signatur:** `H10(s, suffix)`
- **Java-Ausgabe:** `{s}.endsWith({suffix})`
- **Beispiel (`.qc`):** `F1(H10(N"Main.java", N".java"))`

### `H11` — `str_substring`

Extrahiert einen Teilstring per Start- und optionalem Endindex (s.substring(start[, end])).

- **Rolle:** `expression`
- **Signatur:** `H11(s, start, end?)`
- **Java-Ausgabe:** `{s}.substring({start}, {end})`
- **Beispiel (`.qc`):** `F1(H11(N"Qodely", 0, 4))`

### `H12` — `str_format`

Formatiert eine Zeichenkette mittels String.format(fmt, args...).

- **Rolle:** `expression`
- **Signatur:** `H12(fmt, *args)`
- **Java-Ausgabe:** `String.format({fmt}, {args})`
- **Beispiel (`.qc`):** `F1(H12(N"%s=%d", N"ok", 1))`

---

## Klasse `I` — Fehlerbehandlung (try/catch/finally/throw) (4 Befehle)

Strukturierte try/catch/finally-Ketten sowie das Auslösen von RuntimeException oder typisierten Exceptions mit throw.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `I1` | `try` | `statement` | `I1() { ... }` | `try { \n     ... \n }` | Startet einen try-Block (erfordert mindestens ein anschließendes I2 oder I3). |
| `I2` | `catch` | `statement` | `I2(arg1?, arg2?) { ... }` | `catch ({type} {var}) { \n     ... \n }` | Fängt eine Exception nach I1 (I2(err) -> catch (Exception err), I2(ExcType, err) -> catch (ExcType err)). |
| `I3` | `finally` | `statement` | `I3() { ... }` | `finally { \n     ... \n }` | Definiert einen abschließenden finally-Block nach I1 oder I2. |
| `I4` | `throw` | `statement` | `I4(arg1, msg?)` | `throw new RuntimeException({msg});` | Löst eine RuntimeException (1 Arg.) oder eine angegebene Exception-Klasse (2 Arg.) aus. |

### `I1` — `try`

Startet einen try-Block (erfordert mindestens ein anschließendes I2 oder I3).

- **Rolle:** `statement`
- **Signatur:** `I1() { ... }`
- **Java-Ausgabe:** `try { /     ... / }`
- **Beispiel (`.qc`):** `I1 { I4(N"boom") } I2(err) { F1(err.getMessage()) }`

### `I2` — `catch`

Fängt eine Exception nach I1 (I2(err) -> catch (Exception err), I2(ExcType, err) -> catch (ExcType err)).

- **Rolle:** `statement`
- **Signatur:** `I2(arg1?, arg2?) { ... }`
- **Java-Ausgabe:** `catch ({type} {var}) { /     ... / }`
- **Kette nach:** `I1`, `I2`
- **Beispiel (`.qc`):** `I1 { I4(IllegalArgumentException, N"bad") } I2(IllegalArgumentException, err) { F1(err.getMessage()) }`

### `I3` — `finally`

Definiert einen abschließenden finally-Block nach I1 oder I2.

- **Rolle:** `statement`
- **Signatur:** `I3() { ... }`
- **Java-Ausgabe:** `finally { /     ... / }`
- **Kette nach:** `I1`, `I2`
- **Beispiel (`.qc`):** `I1 { F1(N"try") } I3 { F1(N"done") }`

### `I4` — `throw`

Löst eine RuntimeException (1 Arg.) oder eine angegebene Exception-Klasse (2 Arg.) aus.

- **Rolle:** `statement`
- **Signatur:** `I4(arg1, msg?)`
- **Java-Ausgabe:** `throw new RuntimeException({msg});`
- **Beispiel (`.qc`):** `I1 { I4(N"boom") } I2(err) { F1(err.getMessage()) }`

---

## Klasse `J` — Dateien & NIO.2 (java.nio.file.Files) (5 Befehle)

Lesen, Schreiben, Zeilenlesen, Existenzprüfung und Löschen von Dateien über Files und Path.of.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `J1` | `read_file` | `expression` | `J1(path)` | `Files.readString(Path.of({path}))` | Liest den gesamten Inhalt einer UTF-8-Datei als String (Files.readString(Path.of(path))). |
| `J2` | `write_file` | `statement` | `J2(path, content)` | `Files.writeString(Path.of({path}), String.valueOf({content}));` | Schreibt Text als UTF-8 in eine Datei (Files.writeString(Path.of(path), ...)). |
| `J3` | `file_exists` | `expression` | `J3(path)` | `Files.exists(Path.of({path}))` | Prüft, ob eine Datei oder ein Verzeichnis existiert (Files.exists(Path.of(path))). |
| `J4` | `read_lines` | `expression` | `J4(path)` | `Files.readAllLines(Path.of({path}))` | Liest alle Zeilen einer Datei als List<String> (Files.readAllLines(Path.of(path))). |
| `J5` | `delete_file` | `statement` | `J5(path)` | `Files.deleteIfExists(Path.of({path}));` | Löscht eine Datei, falls sie existiert (Files.deleteIfExists(Path.of(path))). |

### `J1` — `read_file`

Liest den gesamten Inhalt einer UTF-8-Datei als String (Files.readString(Path.of(path))).

- **Rolle:** `expression`
- **Signatur:** `J1(path)`
- **Java-Ausgabe:** `Files.readString(Path.of({path}))`
- **Auto-Imports:** `import java.nio.file.Files;`, `import java.nio.file.Path;`
- **Beispiel (`.qc`):** `C1(False) { B1(txt, J1(N"demo.txt")) F1(txt) }`

### `J2` — `write_file`

Schreibt Text als UTF-8 in eine Datei (Files.writeString(Path.of(path), ...)).

- **Rolle:** `statement`
- **Signatur:** `J2(path, content)`
- **Java-Ausgabe:** `Files.writeString(Path.of({path}), String.valueOf({content}));`
- **Auto-Imports:** `import java.nio.file.Files;`, `import java.nio.file.Path;`
- **Beispiel (`.qc`):** `C1(False) { J2(N"out.txt", N"Hallo") }`

### `J3` — `file_exists`

Prüft, ob eine Datei oder ein Verzeichnis existiert (Files.exists(Path.of(path))).

- **Rolle:** `expression`
- **Signatur:** `J3(path)`
- **Java-Ausgabe:** `Files.exists(Path.of({path}))`
- **Auto-Imports:** `import java.nio.file.Files;`, `import java.nio.file.Path;`
- **Beispiel (`.qc`):** `B1(ex, J3(N"README.md")) F1(ex)`

### `J4` — `read_lines`

Liest alle Zeilen einer Datei als List<String> (Files.readAllLines(Path.of(path))).

- **Rolle:** `expression`
- **Signatur:** `J4(path)`
- **Java-Ausgabe:** `Files.readAllLines(Path.of({path}))`
- **Auto-Imports:** `import java.nio.file.Files;`, `import java.nio.file.Path;`
- **Beispiel (`.qc`):** `C1(False) { B1(lines, J4(N"demo.txt")) F1(lines) }`

### `J5` — `delete_file`

Löscht eine Datei, falls sie existiert (Files.deleteIfExists(Path.of(path))).

- **Rolle:** `statement`
- **Signatur:** `J5(path)`
- **Java-Ausgabe:** `Files.deleteIfExists(Path.of({path}));`
- **Auto-Imports:** `import java.nio.file.Files;`, `import java.nio.file.Path;`
- **Beispiel (`.qc`):** `C1(False) { J5(N"temp.txt") }`

---

## Klasse `K` — Mathematik (java.lang.Math) (10 Befehle)

Standard-Math-Funktionen (abs, round, floor, ceil, sqrt, pow, min, max, random) sowie Math.PI.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `K1` | `math_abs` | `expression` | `K1(x)` | `Math.abs({x})` | Berechnet den Absolutbetrag einer Zahl (Math.abs). |
| `K2` | `math_round` | `expression` | `K2(x)` | `Math.round({x})` | Rundet eine Gleitkommazahl auf die nächste Ganzzahl (Math.round). |
| `K3` | `math_floor` | `expression` | `K3(x)` | `Math.floor({x})` | Rundet eine Zahl ab (Math.floor). |
| `K4` | `math_ceil` | `expression` | `K4(x)` | `Math.ceil({x})` | Rundet eine Zahl auf (Math.ceil). |
| `K5` | `math_sqrt` | `expression` | `K5(x)` | `Math.sqrt({x})` | Berechnet die Quadratwurzel einer Zahl (Math.sqrt). |
| `K6` | `math_pow` | `expression` | `K6(base, exp)` | `Math.pow({base}, {exp})` | Berechnet die Potenz base^exp (Math.pow). |
| `K7` | `math_min` | `expression` | `K7(a, b)` | `Math.min({a}, {b})` | Liefert das Minimum zweier Zahlen (Math.min). |
| `K8` | `math_max` | `expression` | `K8(a, b)` | `Math.max({a}, {b})` | Liefert das Maximum zweier Zahlen (Math.max). |
| `K9` | `math_random` | `expression` | `K9()` | `Math.random()` | Liefert eine zufällige double-Zahl in [0.0, 1.0) (Math.random()). |
| `K10` | `math_pi` | `expression` | `K10()` | `Math.PI` | Liefert die Kreiszahl Pi (Math.PI). |

### `K1` — `math_abs`

Berechnet den Absolutbetrag einer Zahl (Math.abs).

- **Rolle:** `expression`
- **Signatur:** `K1(x)`
- **Java-Ausgabe:** `Math.abs({x})`
- **Beispiel (`.qc`):** `F1(K1(-42))`

### `K2` — `math_round`

Rundet eine Gleitkommazahl auf die nächste Ganzzahl (Math.round).

- **Rolle:** `expression`
- **Signatur:** `K2(x)`
- **Java-Ausgabe:** `Math.round({x})`
- **Beispiel (`.qc`):** `F1(K2(3.6))`

### `K3` — `math_floor`

Rundet eine Zahl ab (Math.floor).

- **Rolle:** `expression`
- **Signatur:** `K3(x)`
- **Java-Ausgabe:** `Math.floor({x})`
- **Beispiel (`.qc`):** `F1(K3(3.9))`

### `K4` — `math_ceil`

Rundet eine Zahl auf (Math.ceil).

- **Rolle:** `expression`
- **Signatur:** `K4(x)`
- **Java-Ausgabe:** `Math.ceil({x})`
- **Beispiel (`.qc`):** `F1(K4(3.1))`

### `K5` — `math_sqrt`

Berechnet die Quadratwurzel einer Zahl (Math.sqrt).

- **Rolle:** `expression`
- **Signatur:** `K5(x)`
- **Java-Ausgabe:** `Math.sqrt({x})`
- **Beispiel (`.qc`):** `F1(K5(16))`

### `K6` — `math_pow`

Berechnet die Potenz base^exp (Math.pow).

- **Rolle:** `expression`
- **Signatur:** `K6(base, exp)`
- **Java-Ausgabe:** `Math.pow({base}, {exp})`
- **Beispiel (`.qc`):** `F1(K6(2, 10))`

### `K7` — `math_min`

Liefert das Minimum zweier Zahlen (Math.min).

- **Rolle:** `expression`
- **Signatur:** `K7(a, b)`
- **Java-Ausgabe:** `Math.min({a}, {b})`
- **Beispiel (`.qc`):** `F1(K7(7, 3))`

### `K8` — `math_max`

Liefert das Maximum zweier Zahlen (Math.max).

- **Rolle:** `expression`
- **Signatur:** `K8(a, b)`
- **Java-Ausgabe:** `Math.max({a}, {b})`
- **Beispiel (`.qc`):** `F1(K8(7, 3))`

### `K9` — `math_random`

Liefert eine zufällige double-Zahl in [0.0, 1.0) (Math.random()).

- **Rolle:** `expression`
- **Signatur:** `K9()`
- **Java-Ausgabe:** `Math.random()`
- **Beispiel (`.qc`):** `B1(r, K9()) F1(r)`

### `K10` — `math_pi`

Liefert die Kreiszahl Pi (Math.PI).

- **Rolle:** `expression`
- **Signatur:** `K10()`
- **Java-Ausgabe:** `Math.PI`
- **Beispiel (`.qc`):** `F1(K10())`

---

## Klasse `L` — Datum/Zeit, UUID & Typkonvertierung (9 Befehle)

java.time (LocalDate, LocalTime, LocalDateTime, Instant), UUID sowie String.valueOf, Integer.parseInt, Double.parseDouble und Boolean.parseBoolean.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `L1` | `date_now` | `expression` | `L1()` | `LocalDate.now()` | Liefert das aktuelle lokale Datum (LocalDate.now()). |
| `L2` | `time_now` | `expression` | `L2()` | `LocalTime.now()` | Liefert die aktuelle lokale Uhrzeit (LocalTime.now()). |
| `L3` | `datetime_now` | `expression` | `L3()` | `LocalDateTime.now()` | Liefert das aktuelle lokale Datum mit Uhrzeit (LocalDateTime.now()). |
| `L4` | `instant_now` | `expression` | `L4()` | `Instant.now()` | Liefert den aktuellen UTC-Zeitstempel (Instant.now()). |
| `L5` | `uuid_random` | `expression` | `L5()` | `UUID.randomUUID().toString()` | Erzeugt eine zufällige UUID v4 als String (UUID.randomUUID().toString()). |
| `L6` | `to_string` | `expression` | `L6(val)` | `String.valueOf({val})` | Konvertiert einen beliebigen Wert in eine Zeichenkette (String.valueOf). |
| `L7` | `parse_int` | `expression` | `L7(text)` | `Integer.parseInt({text})` | Parst eine Zeichenkette als int (Integer.parseInt). |
| `L8` | `parse_double` | `expression` | `L8(text)` | `Double.parseDouble({text})` | Parst eine Zeichenkette als double (Double.parseDouble). |
| `L9` | `parse_bool` | `expression` | `L9(text)` | `Boolean.parseBoolean({text})` | Parst eine Zeichenkette als boolean (Boolean.parseBoolean). |

### `L1` — `date_now`

Liefert das aktuelle lokale Datum (LocalDate.now()).

- **Rolle:** `expression`
- **Signatur:** `L1()`
- **Java-Ausgabe:** `LocalDate.now()`
- **Auto-Imports:** `import java.time.LocalDate;`
- **Beispiel (`.qc`):** `B1(d, L1()) F1(d)`

### `L2` — `time_now`

Liefert die aktuelle lokale Uhrzeit (LocalTime.now()).

- **Rolle:** `expression`
- **Signatur:** `L2()`
- **Java-Ausgabe:** `LocalTime.now()`
- **Auto-Imports:** `import java.time.LocalTime;`
- **Beispiel (`.qc`):** `B1(t, L2()) F1(t)`

### `L3` — `datetime_now`

Liefert das aktuelle lokale Datum mit Uhrzeit (LocalDateTime.now()).

- **Rolle:** `expression`
- **Signatur:** `L3()`
- **Java-Ausgabe:** `LocalDateTime.now()`
- **Auto-Imports:** `import java.time.LocalDateTime;`
- **Beispiel (`.qc`):** `B1(dt, L3()) F1(dt)`

### `L4` — `instant_now`

Liefert den aktuellen UTC-Zeitstempel (Instant.now()).

- **Rolle:** `expression`
- **Signatur:** `L4()`
- **Java-Ausgabe:** `Instant.now()`
- **Auto-Imports:** `import java.time.Instant;`
- **Beispiel (`.qc`):** `B1(ts, L4()) F1(ts)`

### `L5` — `uuid_random`

Erzeugt eine zufällige UUID v4 als String (UUID.randomUUID().toString()).

- **Rolle:** `expression`
- **Signatur:** `L5()`
- **Java-Ausgabe:** `UUID.randomUUID().toString()`
- **Auto-Imports:** `import java.util.UUID;`
- **Beispiel (`.qc`):** `B1(id, L5()) F1(id)`

### `L6` — `to_string`

Konvertiert einen beliebigen Wert in eine Zeichenkette (String.valueOf).

- **Rolle:** `expression`
- **Signatur:** `L6(val)`
- **Java-Ausgabe:** `String.valueOf({val})`
- **Beispiel (`.qc`):** `B1(s, L6(42)) F1(s)`

### `L7` — `parse_int`

Parst eine Zeichenkette als int (Integer.parseInt).

- **Rolle:** `expression`
- **Signatur:** `L7(text)`
- **Java-Ausgabe:** `Integer.parseInt({text})`
- **Beispiel (`.qc`):** `B1(n, L7(N"42")) F1(n)`

### `L8` — `parse_double`

Parst eine Zeichenkette als double (Double.parseDouble).

- **Rolle:** `expression`
- **Signatur:** `L8(text)`
- **Java-Ausgabe:** `Double.parseDouble({text})`
- **Beispiel (`.qc`):** `B1(d, L8(N"3.14")) F1(d)`

### `L9` — `parse_bool`

Parst eine Zeichenkette als boolean (Boolean.parseBoolean).

- **Rolle:** `expression`
- **Signatur:** `L9(text)`
- **Java-Ausgabe:** `Boolean.parseBoolean({text})`
- **Beispiel (`.qc`):** `B1(ok, L9(N"true")) F1(ok)`

---

## Klasse `M` — Klassen & Objektorientierung (5 Befehle)

Klassen mit Auto-Konstruktor und Einfachvererbung (extends), new-Instanziierung, Feld-/super-Zugriff, instanceof und Feldzuweisung.

| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |
|---|---|---|---|---|---|
| `M1` | `class_def` | `statement` | `M1(Name, *base_or_fields) { ... }` | `static class {Name} [extends {Base}] { \n     ... \n }` | Definiert eine Java-Klasse mit optionaler Basisklasse (Großbuchstabe) und Auto-Konstruktorfeldern (Kleinbuchstaben). |
| `M2` | `new_instance` | `expression` | `M2(Cls, *args)` | `new {Cls}({args})` | Erzeugt eine neue Klasseninstanz mit new Cls(args...). |
| `M3` | `field_or_super` | `both` | `M3(target, member?, *args)` | `{target}.{member} / super.{member}({args})` | Greift auf ein Objektfeld zu (M3(obj, field) -> obj.field) oder ruft eine Superklassen-Methode auf (M3(super, method, args...)). |
| `M4` | `instanceof` | `expression` | `M4(obj, Cls)` | `({obj} instanceof {Cls})` | Prüft, ob ein Objekt eine Instanz einer Klasse ist ((obj instanceof Cls)). |
| `M5` | `set_field` | `statement` | `M5(obj, field, val)` | `{obj}.{field} = {val};` | Setzt den Wert eines Objektfelds (obj.field = val;). |

### `M1` — `class_def`

Definiert eine Java-Klasse mit optionaler Basisklasse (Großbuchstabe) und Auto-Konstruktorfeldern (Kleinbuchstaben).

- **Rolle:** `statement`
- **Signatur:** `M1(Name, *base_or_fields) { ... }`
- **Java-Ausgabe:** `static class {Name} [extends {Base}] { /     ... / }`
- **Beispiel 1 (`.qc`):** `M1(Account, owner, balance) { E1(deposit, amount) { B4(self.balance, amount) } E1(summary) { E2(N"{self.owner}: {self.balance}") } } B1(acc, M2(Account, N"Ada", 100)) acc.deposit(50) F1(acc.summary())`
- **Beispiel 2 (`.qc`):** `M1(Animal, name) { E1(speak) { E2(self.name) } } M1(Dog, Animal, breed) { E1(info) { E2(N"{self.name} ({self.breed})") } } B1(d, M2(Dog, N"Rex", N"Collie")) F1(d.info())`

### `M2` — `new_instance`

Erzeugt eine neue Klasseninstanz mit new Cls(args...).

- **Rolle:** `expression`
- **Signatur:** `M2(Cls, *args)`
- **Java-Ausgabe:** `new {Cls}({args})`
- **Beispiel (`.qc`):** `M1(Point, x, y) { A4() } B1(p, M2(Point, 3, 4)) F1(p.x)`

### `M3` — `field_or_super`

Greift auf ein Objektfeld zu (M3(obj, field) -> obj.field) oder ruft eine Superklassen-Methode auf (M3(super, method, args...)).

- **Rolle:** `both`
- **Signatur:** `M3(target, member?, *args)`
- **Java-Ausgabe:** `{target}.{member} / super.{member}({args})`
- **Beispiel 1 (`.qc`):** `M1(Box, value) { A4() } B1(b, M2(Box, 42)) F1(M3(b, value))`
- **Beispiel 2 (`.qc`):** `M1(Base, label) { E1(tag) { E2(self.label) } } M1(Sub, Base) { E1(tag) { E2(N"[{M3(super, tag)}]") } } B1(s, M2(Sub, N"ok")) F1(s.tag())`

### `M4` — `instanceof`

Prüft, ob ein Objekt eine Instanz einer Klasse ist ((obj instanceof Cls)).

- **Rolle:** `expression`
- **Signatur:** `M4(obj, Cls)`
- **Java-Ausgabe:** `({obj} instanceof {Cls})`
- **Beispiel (`.qc`):** `M1(Box) { A4() } B1(b, M2(Box)) F1(M4(b, Box))`

### `M5` — `set_field`

Setzt den Wert eines Objektfelds (obj.field = val;).

- **Rolle:** `statement`
- **Signatur:** `M5(obj, field, val)`
- **Java-Ausgabe:** `{obj}.{field} = {val};`
- **Beispiel (`.qc`):** `M1(Counter, n) { A4() } B1(c, M2(Counter, 1)) M5(c, n, 9) F1(c.n)`
