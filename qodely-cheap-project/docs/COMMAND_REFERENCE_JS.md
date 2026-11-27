# Qodely-Cheap — JavaScript-Befehlsreferenz (`COMMAND_REFERENCE_JS.md`)

> **Modus:** JavaScript (`javascript`, ES2022+)  
> **Version:** 0.1.1-js  
> **Gesamtanzahl Befehle:** 87 (Klassen `A`–`M` + Literalklasse `N`)

---

## Übersicht der Klassen (`N` und `A`–`M`)

| Klasse | Titel | Befehle | Beschreibung |
|---|---|---|---|
| `N` | Namen und Text | Literal `N"..."` | Sonderklasse für Bezeichner- und Textliterale in der Form N"...". N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen. Mit {expr}-Interpolation wird deterministisch ein JS-Template-Literal (`...${expr}...`) erzeugt. |
| `A` | Allgemein & Laufzeit | 5 | Asynchrone Verzögerung, Platzhalter, Typprüfung (typeof) sowie JSON-Serialisierung/-Deserialisierung. |
| `B` | Variablen, Typkonvertierung & String-Operationen | 14 | let/const-Bindungen, Verbundzuweisungen, Typkonvertierungen und ES2022-String-Methoden. |
| `C` | Bedingungen & Verzweigungen | 4 | if / else if / else-Blöcke sowie bedingter Ternär-Ausdruck (cond ? t : f). |
| `D` | Schleifen & Iteration | 5 | for..of- und while-Schleifen, kompakter Array-Range-Ausdruck sowie break/continue. |
| `E` | Funktionen & Async/Await | 6 | Funktions- und Methodendefinitionen, return, Aufrufe, Arrow-Functions sowie async/await. |
| `F` | Ein-/Ausgabe (Console) | 3 | Standard-, Fehler- und Warnungsausgabe über console.log, console.error und console.warn. |
| `G` | Arrays, Objekte & Sets | 12 | Array-/Objekt-/Set-Literale, Indexzugriff, Länge, Array-Transformationen sowie Object.keys/values. |
| `H` | Dateien (Node.js fs) | 3 | Synchrones Lesen, Schreiben und Existenzprüfung von Dateien über node:fs. |
| `I` | Fehlerbehandlung (try/catch/finally/throw) | 4 | Strukturierte try/catch/finally-Ketten sowie Auslösen von Error-Instanzen mit throw. |
| `J` | ES-Module (import/export) | 3 | Standard-Imports, benannte Imports und benannte Exports nach ES-Modul-Standard. |
| `K` | Mathematik & Arithmetik | 13 | Grundrechenarten, Modulo, Potenz sowie Math-Funktionen (abs, round, floor, ceil, sqrt, min, max). |
| `L` | Logik & Vergleiche | 9 | Strikte Gleichheit (=== / !==), Ordnungsvergleiche sowie logisches Und, Oder und Nicht. |
| `M` | Klassen & Objektorientierung | 6 | ES2022-Klassen mit optionalem Auto-Konstruktor, new-Instanziierung, Attribut-/Methodenzugriff und instanceof. |

---

## Sonderklasse `N` — Namen und Text

Sonderklasse für Bezeichner- und Textliterale in der Form N"...". N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen. Mit {expr}-Interpolation wird deterministisch ein JS-Template-Literal (`...${expr}...`) erzeugt.

- Gültig: `N"mein_name"`, `N"Hallo Welt"`, `N"Kontostand: {this.stand} EUR"`
- Verboten: `N(10)`, `N1`, Rohstrings `"Hallo"`, sowie `N"10"` für numerische Parameter.

---

## Klasse `A` — Allgemein & Laufzeit (5 Befehle)

Asynchrone Verzögerung, Platzhalter, Typprüfung (typeof) sowie JSON-Serialisierung/-Deserialisierung.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `A1` | `sleep_ms` | `both` | `A1(ms)` | `await new Promise(r => setTimeout(r, {ms}))` | Pausiert asynchron für die angegebene Dauer in Millisekunden. |
| `A2` | `pass` | `statement` | `A2()` | `/* pass */` | No-Op-Platzhalteranweisung (/* pass */). |
| `A3` | `typeof` | `expression` | `A3(val)` | `(typeof {val})` | Liefert den JavaScript-Typnamen eines Werts als String (typeof). |
| `A4` | `json_stringify` | `expression` | `A4(val)` | `JSON.stringify({val})` | Serialisiert einen Wert deterministisch als JSON-String. |
| `A5` | `json_parse` | `expression` | `A5(text)` | `JSON.parse({text})` | Parst einen JSON-String in einen JavaScript-Wert. |

### `A1` — `sleep_ms`

Pausiert asynchron für die angegebene Dauer in Millisekunden.

- **Rolle:** `both`
- **Signatur:** `A1(ms)`
- **JavaScript-Vorlage:** `await new Promise(r => setTimeout(r, {ms}))`
- **Beispiel (Qodely-Cheap):** `E5(warten) { A1(100) }`
- **Beispiel (JavaScript):** `async function warten() { ;   await new Promise(r => setTimeout(r, 100)); ; }`

### `A2` — `pass`

No-Op-Platzhalteranweisung (/* pass */).

- **Rolle:** `statement`
- **Signatur:** `A2()`
- **JavaScript-Vorlage:** `/* pass */`
- **Beispiel (Qodely-Cheap):** `C1(True) { A2() }`
- **Beispiel (JavaScript):** `if (true) { ;   /* pass */ ; }`

### `A3` — `typeof`

Liefert den JavaScript-Typnamen eines Werts als String (typeof).

- **Rolle:** `expression`
- **Signatur:** `A3(val)`
- **JavaScript-Vorlage:** `(typeof {val})`
- **Beispiel (Qodely-Cheap):** `B2(t, A3(42))`
- **Beispiel (JavaScript):** `const t = (typeof 42);`

### `A4` — `json_stringify`

Serialisiert einen Wert deterministisch als JSON-String.

- **Rolle:** `expression`
- **Signatur:** `A4(val)`
- **JavaScript-Vorlage:** `JSON.stringify({val})`
- **Beispiel (Qodely-Cheap):** `B2(raw, A4(G1(1, 2, 3)))`
- **Beispiel (JavaScript):** `const raw = JSON.stringify([1, 2, 3]);`

### `A5` — `json_parse`

Parst einen JSON-String in einen JavaScript-Wert.

- **Rolle:** `expression`
- **Signatur:** `A5(text)`
- **JavaScript-Vorlage:** `JSON.parse({text})`
- **Beispiel (Qodely-Cheap):** `B2(daten, A5(N"[1, 2]"))`
- **Beispiel (JavaScript):** `const daten = JSON.parse("[1, 2]");`

---

## Klasse `B` — Variablen, Typkonvertierung & String-Operationen (14 Befehle)

let/const-Bindungen, Verbundzuweisungen, Typkonvertierungen und ES2022-String-Methoden.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `B1` | `let_assign` | `statement` | `B1(name, val)` | `let {name} = {val};` | Deklariert eine veränderliche Variable mit let oder weist einem Attribut/bestehenden Bezeichner einen neuen Wert zu. |
| `B2` | `const_assign` | `statement` | `B2(name, val)` | `const {name} = {val};` | Deklariert eine unveränderliche Konstante mit const. |
| `B3` | `add_assign` | `statement` | `B3(target, val)` | `{target} += {val};` | Addiert einen Wert direkt auf eine Variable oder ein Attribut (+=). |
| `B4` | `sub_assign` | `statement` | `B4(target, val)` | `{target} -= {val};` | Subtrahiert einen Wert direkt von einer Variable oder einem Attribut (-=). |
| `B5` | `mul_assign` | `statement` | `B5(target, val)` | `{target} *= {val};` | Multipliziert eine Variable oder ein Attribut direkt mit einem Faktor (*=). |
| `B6` | `to_number` | `expression` | `B6(val)` | `Number({val})` | Konvertiert einen Wert in eine Zahl mit Number(val). |
| `B7` | `to_string` | `expression` | `B7(val)` | `String({val})` | Konvertiert einen Wert in eine Zeichenkette mit String(val). |
| `B8` | `to_boolean` | `expression` | `B8(val)` | `Boolean({val})` | Konvertiert einen Wert in einen Wahrheitswert mit Boolean(val). |
| `B9` | `str_upper` | `expression` | `B9(s)` | `{s}.toUpperCase()` | Wandelt eine Zeichenkette in Großbuchstaben um (toUpperCase). |
| `B10` | `str_lower` | `expression` | `B10(s)` | `{s}.toLowerCase()` | Wandelt eine Zeichenkette in Kleinbuchstaben um (toLowerCase). |
| `B11` | `str_trim` | `expression` | `B11(s)` | `{s}.trim()` | Entfernt führende und abschließende Leerzeichen (trim). |
| `B12` | `str_split` | `expression` | `B12(s, sep)` | `{s}.split({sep})` | Teilt eine Zeichenkette an einem Trennzeichen in ein Array (split). |
| `B13` | `arr_join` | `expression` | `B13(arr, sep)` | `{arr}.join({sep})` | Verbindet die Elemente eines Arrays mit einem Trennzeichen zu einem String (join). |
| `B14` | `str_replace_all` | `expression` | `B14(s, old, new)` | `{s}.replaceAll({old}, {new})` | Ersetzt alle Vorkommen eines Teilstrings durch einen neuen String (replaceAll). |

### `B1` — `let_assign`

Deklariert eine veränderliche Variable mit let oder weist einem Attribut/bestehenden Bezeichner einen neuen Wert zu.

- **Rolle:** `statement`
- **Signatur:** `B1(name, val)`
- **JavaScript-Vorlage:** `let {name} = {val};`
- **Beispiel (Qodely-Cheap):** `B1(x, 10)`
- **Beispiel (JavaScript):** `let x = 10;`

### `B2` — `const_assign`

Deklariert eine unveränderliche Konstante mit const.

- **Rolle:** `statement`
- **Signatur:** `B2(name, val)`
- **JavaScript-Vorlage:** `const {name} = {val};`
- **Beispiel (Qodely-Cheap):** `B2(pi, 3.14159)`
- **Beispiel (JavaScript):** `const pi = 3.14159;`

### `B3` — `add_assign`

Addiert einen Wert direkt auf eine Variable oder ein Attribut (+=).

- **Rolle:** `statement`
- **Signatur:** `B3(target, val)`
- **JavaScript-Vorlage:** `{target} += {val};`
- **Beispiel (Qodely-Cheap):** `B1(s, 5) B3(s, 3)`
- **Beispiel (JavaScript):** `let s = 5; ; s += 3;`

### `B4` — `sub_assign`

Subtrahiert einen Wert direkt von einer Variable oder einem Attribut (-=).

- **Rolle:** `statement`
- **Signatur:** `B4(target, val)`
- **JavaScript-Vorlage:** `{target} -= {val};`
- **Beispiel (Qodely-Cheap):** `B1(s, 10) B4(s, 4)`
- **Beispiel (JavaScript):** `let s = 10; ; s -= 4;`

### `B5` — `mul_assign`

Multipliziert eine Variable oder ein Attribut direkt mit einem Faktor (*=).

- **Rolle:** `statement`
- **Signatur:** `B5(target, val)`
- **JavaScript-Vorlage:** `{target} *= {val};`
- **Beispiel (Qodely-Cheap):** `B1(s, 3) B5(s, 2)`
- **Beispiel (JavaScript):** `let s = 3; ; s *= 2;`

### `B6` — `to_number`

Konvertiert einen Wert in eine Zahl mit Number(val).

- **Rolle:** `expression`
- **Signatur:** `B6(val)`
- **JavaScript-Vorlage:** `Number({val})`
- **Beispiel (Qodely-Cheap):** `B2(n, B6(N"42"))`
- **Beispiel (JavaScript):** `const n = Number("42");`

### `B7` — `to_string`

Konvertiert einen Wert in eine Zeichenkette mit String(val).

- **Rolle:** `expression`
- **Signatur:** `B7(val)`
- **JavaScript-Vorlage:** `String({val})`
- **Beispiel (Qodely-Cheap):** `B2(s, B7(42))`
- **Beispiel (JavaScript):** `const s = String(42);`

### `B8` — `to_boolean`

Konvertiert einen Wert in einen Wahrheitswert mit Boolean(val).

- **Rolle:** `expression`
- **Signatur:** `B8(val)`
- **JavaScript-Vorlage:** `Boolean({val})`
- **Beispiel (Qodely-Cheap):** `B2(flag, B8(1))`
- **Beispiel (JavaScript):** `const flag = Boolean(1);`

### `B9` — `str_upper`

Wandelt eine Zeichenkette in Großbuchstaben um (toUpperCase).

- **Rolle:** `expression`
- **Signatur:** `B9(s)`
- **JavaScript-Vorlage:** `{s}.toUpperCase()`
- **Beispiel (Qodely-Cheap):** `B2(u, B9(N"hallo"))`
- **Beispiel (JavaScript):** `const u = "hallo".toUpperCase();`

### `B10` — `str_lower`

Wandelt eine Zeichenkette in Kleinbuchstaben um (toLowerCase).

- **Rolle:** `expression`
- **Signatur:** `B10(s)`
- **JavaScript-Vorlage:** `{s}.toLowerCase()`
- **Beispiel (Qodely-Cheap):** `B2(l, B10(N"HALLO"))`
- **Beispiel (JavaScript):** `const l = "HALLO".toLowerCase();`

### `B11` — `str_trim`

Entfernt führende und abschließende Leerzeichen (trim).

- **Rolle:** `expression`
- **Signatur:** `B11(s)`
- **JavaScript-Vorlage:** `{s}.trim()`
- **Beispiel (Qodely-Cheap):** `B2(t, B11(N"  hi  "))`
- **Beispiel (JavaScript):** `const t = "  hi  ".trim();`

### `B12` — `str_split`

Teilt eine Zeichenkette an einem Trennzeichen in ein Array (split).

- **Rolle:** `expression`
- **Signatur:** `B12(s, sep)`
- **JavaScript-Vorlage:** `{s}.split({sep})`
- **Beispiel (Qodely-Cheap):** `B2(teile, B12(N"a,b,c", N","))`
- **Beispiel (JavaScript):** `const teile = "a,b,c".split(",");`

### `B13` — `arr_join`

Verbindet die Elemente eines Arrays mit einem Trennzeichen zu einem String (join).

- **Rolle:** `expression`
- **Signatur:** `B13(arr, sep)`
- **JavaScript-Vorlage:** `{arr}.join({sep})`
- **Beispiel (Qodely-Cheap):** `B2(txt, B13(G1(N"a", N"b"), N"-"))`
- **Beispiel (JavaScript):** `const txt = ["a", "b"].join("-");`

### `B14` — `str_replace_all`

Ersetzt alle Vorkommen eines Teilstrings durch einen neuen String (replaceAll).

- **Rolle:** `expression`
- **Signatur:** `B14(s, old, new)`
- **JavaScript-Vorlage:** `{s}.replaceAll({old}, {new})`
- **Beispiel (Qodely-Cheap):** `B2(res, B14(N"a-b-c", N"-", N"_"))`
- **Beispiel (JavaScript):** `const res = "a-b-c".replaceAll("-", "_");`

---

## Klasse `C` — Bedingungen & Verzweigungen (4 Befehle)

if / else if / else-Blöcke sowie bedingter Ternär-Ausdruck (cond ? t : f).

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `C1` | `if` | `statement` | `C1(cond) { ... }` | `if ({cond}) { \n   ... \n }` | Startet eine bedingte Verzweigung (if). |
| `C2` | `else_if` | `statement` | `C2(cond) { ... }` | `else if ({cond}) { \n   ... \n }` | Fügt eine weitere Bedingungsklausel (else if) an C1 oder C2 an. |
| `C3` | `else` | `statement` | `C3() { ... }` | `else { \n   ... \n }` | Fügt einen abschließenden Alternativzweig (else) an C1 oder C2 an. |
| `C4` | `ternary` | `expression` | `C4(cond, t, f)` | `({cond} ? {t} : {f})` | Bedingter Ausdruck (cond ? t : f). |

### `C1` — `if`

Startet eine bedingte Verzweigung (if).

- **Rolle:** `statement`
- **Signatur:** `C1(cond) { ... }`
- **JavaScript-Vorlage:** `if ({cond}) { /   ... / }`
- **Beispiel (Qodely-Cheap):** `B1(x, 5) C1(x > 0) { F1(N"positiv") }`
- **Beispiel (JavaScript):** `let x = 5; ; if (x > 0) { ;   console.log("positiv"); ; }`

### `C2` — `else_if`

Fügt eine weitere Bedingungsklausel (else if) an C1 oder C2 an.

- **Rolle:** `statement`
- **Signatur:** `C2(cond) { ... }`
- **JavaScript-Vorlage:** `else if ({cond}) { /   ... / }`
- **Kette nach:** `C1`, `C2`
- **Beispiel (Qodely-Cheap):** `B1(x, 0) C1(x > 0) { F1(N"+") } C2(x == 0) { F1(N"0") }`
- **Beispiel (JavaScript):** `let x = 0; ; if (x > 0) { ;   console.log("+"); ; } else if (x === 0) { ;   console.log("0"); ; }`

### `C3` — `else`

Fügt einen abschließenden Alternativzweig (else) an C1 oder C2 an.

- **Rolle:** `statement`
- **Signatur:** `C3() { ... }`
- **JavaScript-Vorlage:** `else { /   ... / }`
- **Kette nach:** `C1`, `C2`
- **Beispiel (Qodely-Cheap):** `B1(x, -1) C1(x > 0) { F1(N"+") } C3() { F1(N"-") }`
- **Beispiel (JavaScript):** `let x = -1; ; if (x > 0) { ;   console.log("+"); ; } else { ;   console.log("-"); ; }`

### `C4` — `ternary`

Bedingter Ausdruck (cond ? t : f).

- **Rolle:** `expression`
- **Signatur:** `C4(cond, t, f)`
- **JavaScript-Vorlage:** `({cond} ? {t} : {f})`
- **Beispiel (Qodely-Cheap):** `B2(label, C4(True, N"ja", N"nein"))`
- **Beispiel (JavaScript):** `const label = (true ? "ja" : "nein");`

---

## Klasse `D` — Schleifen & Iteration (5 Befehle)

for..of- und while-Schleifen, kompakter Array-Range-Ausdruck sowie break/continue.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `D1` | `for_of` | `statement` | `D1(var, iter) { ... }` | `for (const {var} of {iter}) { \n   ... \n }` | Iteriert mit for (const item of iter) über ein iterierbares Objekt. |
| `D2` | `while` | `statement` | `D2(cond) { ... }` | `while ({cond}) { \n   ... \n }` | Wiederholt einen Block solange die Bedingung erfüllt ist (while). |
| `D3` | `range` | `expression` | `D3(start, stop?, step?)` | `Array.from({ length: ... }, (_, i) => ...)` | Erzeugt ein kompaktes Zahlen-Array via Array.from(...) für (stop), (start, stop) oder (start, stop, step). |
| `D4` | `break` | `statement` | `D4()` | `break;` | Bricht die unmittelbar umschließende Schleife ab (break;). |
| `D5` | `continue` | `statement` | `D5()` | `continue;` | Springt zur nächsten Iteration der umschließenden Schleife (continue;). |

### `D1` — `for_of`

Iteriert mit for (const item of iter) über ein iterierbares Objekt.

- **Rolle:** `statement`
- **Signatur:** `D1(var, iter) { ... }`
- **JavaScript-Vorlage:** `for (const {var} of {iter}) { /   ... / }`
- **Beispiel (Qodely-Cheap):** `D1(i, D3(3)) { F1(i) }`
- **Beispiel (JavaScript):** `for (const i of Array.from({ length: Math.max(0, 3) }, (_, i) => i)) { ;   console.log(i); ; }`

### `D2` — `while`

Wiederholt einen Block solange die Bedingung erfüllt ist (while).

- **Rolle:** `statement`
- **Signatur:** `D2(cond) { ... }`
- **JavaScript-Vorlage:** `while ({cond}) { /   ... / }`
- **Beispiel (Qodely-Cheap):** `B1(n, 3) D2(n > 0) { B4(n, 1) }`
- **Beispiel (JavaScript):** `let n = 3; ; while (n > 0) { ;   n -= 1; ; }`

### `D3` — `range`

Erzeugt ein kompaktes Zahlen-Array via Array.from(...) für (stop), (start, stop) oder (start, stop, step).

- **Rolle:** `expression`
- **Signatur:** `D3(start, stop?, step?)`
- **JavaScript-Vorlage:** `Array.from({ length: ... }, (_, i) => ...)`
- **Beispiel (Qodely-Cheap):** `B2(nums, D3(1, 5))`
- **Beispiel (JavaScript):** `const nums = Array.from({ length: Math.max(0, (5) - (1)) }, (_, i) => (1) + i);`

### `D4` — `break`

Bricht die unmittelbar umschließende Schleife ab (break;).

- **Rolle:** `statement`
- **Signatur:** `D4()`
- **JavaScript-Vorlage:** `break;`
- **Nur innerhalb von:** `D1`, `D2`
- **Beispiel (Qodely-Cheap):** `D2(True) { D4() }`
- **Beispiel (JavaScript):** `while (true) { ;   break; ; }`

### `D5` — `continue`

Springt zur nächsten Iteration der umschließenden Schleife (continue;).

- **Rolle:** `statement`
- **Signatur:** `D5()`
- **JavaScript-Vorlage:** `continue;`
- **Nur innerhalb von:** `D1`, `D2`
- **Beispiel (Qodely-Cheap):** `D1(i, D3(3)) { D5() }`
- **Beispiel (JavaScript):** `for (const i of Array.from({ length: Math.max(0, 3) }, (_, i) => i)) { ;   continue; ; }`

---

## Klasse `E` — Funktionen & Async/Await (6 Befehle)

Funktions- und Methodendefinitionen, return, Aufrufe, Arrow-Functions sowie async/await.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `E1` | `function` | `statement` | `E1(name, *params) { ... }` | `function {name}({params}) { \n   ... \n }` | Definiert eine Funktion (function name(...)) oder innerhalb von M1 eine Klassenmethode (name(...)). |
| `E2` | `return` | `statement` | `E2(val?)` | `return {val};` | Gibt optional einen Wert aus einer Funktion oder Methode zurück. |
| `E3` | `call` | `both` | `E3(name, *args)` | `{name}({args})` | Ruft eine Funktion mit beliebig vielen Argumenten auf. |
| `E4` | `arrow` | `expression` | `E4(param, body)` | `(({param}) => {body})` | Definiert eine kompakte Arrow-Function mit einem Parameter und Ausdrucksrumpf. |
| `E5` | `async_function` | `statement` | `E5(name, *params) { ... }` | `async function {name}({params}) { \n   ... \n }` | Definiert eine asynchrone Funktion (async function name(...)) oder innerhalb von M1 eine async-Methode. |
| `E6` | `await` | `both` | `E6(expr)` | `(await {expr})` | Wartet auf das Ergebnis einer Promise in einem Ausdruck ((await expr)). |

### `E1` — `function`

Definiert eine Funktion (function name(...)) oder innerhalb von M1 eine Klassenmethode (name(...)).

- **Rolle:** `statement`
- **Signatur:** `E1(name, *params) { ... }`
- **JavaScript-Vorlage:** `function {name}({params}) { /   ... / }`
- **Beispiel (Qodely-Cheap):** `E1(add, a, b) { E2(a + b) }`
- **Beispiel (JavaScript):** `function add(a, b) { ;   return a + b; ; }`

### `E2` — `return`

Gibt optional einen Wert aus einer Funktion oder Methode zurück.

- **Rolle:** `statement`
- **Signatur:** `E2(val?)`
- **JavaScript-Vorlage:** `return {val};`
- **Nur innerhalb von:** `E1`, `E5`
- **Beispiel (Qodely-Cheap):** `E1(eins) { E2(1) }`
- **Beispiel (JavaScript):** `function eins() { ;   return 1; ; }`

### `E3` — `call`

Ruft eine Funktion mit beliebig vielen Argumenten auf.

- **Rolle:** `both`
- **Signatur:** `E3(name, *args)`
- **JavaScript-Vorlage:** `{name}({args})`
- **Beispiel (Qodely-Cheap):** `E1(id, x) { E2(x) } B2(r, E3(id, 42))`
- **Beispiel (JavaScript):** `function id(x) { ;   return x; ; } ; const r = id(42);`

### `E4` — `arrow`

Definiert eine kompakte Arrow-Function mit einem Parameter und Ausdrucksrumpf.

- **Rolle:** `expression`
- **Signatur:** `E4(param, body)`
- **JavaScript-Vorlage:** `(({param}) => {body})`
- **Beispiel (Qodely-Cheap):** `B2(dbl, E4(x, x * 2))`
- **Beispiel (JavaScript):** `const dbl = ((x) => x * 2);`

### `E5` — `async_function`

Definiert eine asynchrone Funktion (async function name(...)) oder innerhalb von M1 eine async-Methode.

- **Rolle:** `statement`
- **Signatur:** `E5(name, *params) { ... }`
- **JavaScript-Vorlage:** `async function {name}({params}) { /   ... / }`
- **Beispiel (Qodely-Cheap):** `E5(lade, x) { E2(x) }`
- **Beispiel (JavaScript):** `async function lade(x) { ;   return x; ; }`

### `E6` — `await`

Wartet auf das Ergebnis einer Promise in einem Ausdruck ((await expr)).

- **Rolle:** `both`
- **Signatur:** `E6(expr)`
- **JavaScript-Vorlage:** `(await {expr})`
- **Beispiel (Qodely-Cheap):** `E5(run, p) { B2(v, E6(p)) E2(v) }`
- **Beispiel (JavaScript):** `async function run(p) { ;   const v = (await p); ;   return v; ; }`

---

## Klasse `F` — Ein-/Ausgabe (Console) (3 Befehle)

Standard-, Fehler- und Warnungsausgabe über console.log, console.error und console.warn.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `F1` | `console_log` | `statement` | `F1(*vals)` | `console.log({vals});` | Gibt einen oder mehrere Werte auf der Standardausgabe aus (console.log). |
| `F2` | `console_error` | `statement` | `F2(*vals)` | `console.error({vals});` | Gibt eine Fehlermeldung über console.error aus. |
| `F3` | `console_warn` | `statement` | `F3(*vals)` | `console.warn({vals});` | Gibt eine Warnung über console.warn aus. |

### `F1` — `console_log`

Gibt einen oder mehrere Werte auf der Standardausgabe aus (console.log).

- **Rolle:** `statement`
- **Signatur:** `F1(*vals)`
- **JavaScript-Vorlage:** `console.log({vals});`
- **Beispiel (Qodely-Cheap):** `F1(N"Hallo Welt")`
- **Beispiel (JavaScript):** `console.log("Hallo Welt");`

### `F2` — `console_error`

Gibt eine Fehlermeldung über console.error aus.

- **Rolle:** `statement`
- **Signatur:** `F2(*vals)`
- **JavaScript-Vorlage:** `console.error({vals});`
- **Beispiel (Qodely-Cheap):** `F2(N"Fehler aufgetreten")`
- **Beispiel (JavaScript):** `console.error("Fehler aufgetreten");`

### `F3` — `console_warn`

Gibt eine Warnung über console.warn aus.

- **Rolle:** `statement`
- **Signatur:** `F3(*vals)`
- **JavaScript-Vorlage:** `console.warn({vals});`
- **Beispiel (Qodely-Cheap):** `F3(N"Achtung")`
- **Beispiel (JavaScript):** `console.warn("Achtung");`

---

## Klasse `G` — Arrays, Objekte & Sets (12 Befehle)

Array-/Objekt-/Set-Literale, Indexzugriff, Länge, Array-Transformationen sowie Object.keys/values.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `G1` | `array` | `expression` | `G1(*items)` | `[{items}]` | Erstellt ein Array-Literal ([...]). |
| `G2` | `object` | `expression` | `G2(*kv)` | `{ {k}: {v}, ... }` | Erstellt ein Objekt-Literal aus abwechselnden Schlüssel-Wert-Paaren ({ k: v, ... }). |
| `G3` | `set` | `expression` | `G3(*items)` | `new Set([{items}])` | Erstellt eine neue Set-Instanz (new Set([...])). |
| `G4` | `index_get` | `expression` | `G4(col, idx)` | `{col}[{idx}]` | Liest ein Element per Index oder Schlüssel aus einem Array oder Objekt (col[idx]). |
| `G5` | `index_set` | `statement` | `G5(col, idx, val)` | `{col}[{idx}] = {val};` | Setzt ein Element per Index oder Schlüssel in einem Array oder Objekt (col[idx] = val;). |
| `G6` | `length` | `expression` | `G6(col)` | `{col}.length` | Liefert die Länge eines Arrays oder Strings (col.length). |
| `G7` | `arr_push` | `statement` | `G7(arr, item)` | `{arr}.push({item});` | Hängt ein Element an das Ende eines Arrays an (arr.push(item);). |
| `G8` | `arr_pop` | `both` | `G8(arr)` | `{arr}.pop()` | Entfernt das letzte Element eines Arrays und gibt es zurück (arr.pop()). |
| `G9` | `arr_map` | `expression` | `G9(arr, fn)` | `{arr}.map({fn})` | Transformiert jedes Element eines Arrays mit einer Callback-Funktion (arr.map(fn)). |
| `G10` | `arr_filter` | `expression` | `G10(arr, fn)` | `{arr}.filter({fn})` | Filtert Elemente eines Arrays anhand einer Prädikatfunktion (arr.filter(fn)). |
| `G11` | `object_keys` | `expression` | `G11(obj)` | `Object.keys({obj})` | Liefert ein Array aller eigenen Schlüssel eines Objekts (Object.keys(obj)). |
| `G12` | `object_values` | `expression` | `G12(obj)` | `Object.values({obj})` | Liefert ein Array aller eigenen Werte eines Objekts (Object.values(obj)). |

### `G1` — `array`

Erstellt ein Array-Literal ([...]).

- **Rolle:** `expression`
- **Signatur:** `G1(*items)`
- **JavaScript-Vorlage:** `[{items}]`
- **Beispiel (Qodely-Cheap):** `B2(arr, G1(1, 2, 3))`
- **Beispiel (JavaScript):** `const arr = [1, 2, 3];`

### `G2` — `object`

Erstellt ein Objekt-Literal aus abwechselnden Schlüssel-Wert-Paaren ({ k: v, ... }).

- **Rolle:** `expression`
- **Signatur:** `G2(*kv)`
- **JavaScript-Vorlage:** `{ {k}: {v}, ... }`
- **Beispiel (Qodely-Cheap):** `B2(user, G2(N"name", N"Ada", N"alter", 36))`
- **Beispiel (JavaScript):** `const user = { "name": "Ada", "alter": 36 };`

### `G3` — `set`

Erstellt eine neue Set-Instanz (new Set([...])).

- **Rolle:** `expression`
- **Signatur:** `G3(*items)`
- **JavaScript-Vorlage:** `new Set([{items}])`
- **Beispiel (Qodely-Cheap):** `B2(s, G3(1, 2, 2))`
- **Beispiel (JavaScript):** `const s = new Set([1, 2, 2]);`

### `G4` — `index_get`

Liest ein Element per Index oder Schlüssel aus einem Array oder Objekt (col[idx]).

- **Rolle:** `expression`
- **Signatur:** `G4(col, idx)`
- **JavaScript-Vorlage:** `{col}[{idx}]`
- **Beispiel (Qodely-Cheap):** `B2(arr, G1(10, 20)) B2(first, G4(arr, 0))`
- **Beispiel (JavaScript):** `const arr = [10, 20]; ; const first = arr[0];`

### `G5` — `index_set`

Setzt ein Element per Index oder Schlüssel in einem Array oder Objekt (col[idx] = val;).

- **Rolle:** `statement`
- **Signatur:** `G5(col, idx, val)`
- **JavaScript-Vorlage:** `{col}[{idx}] = {val};`
- **Beispiel (Qodely-Cheap):** `B1(arr, G1(1, 2)) G5(arr, 0, 99)`
- **Beispiel (JavaScript):** `let arr = [1, 2]; ; arr[0] = 99;`

### `G6` — `length`

Liefert die Länge eines Arrays oder Strings (col.length).

- **Rolle:** `expression`
- **Signatur:** `G6(col)`
- **JavaScript-Vorlage:** `{col}.length`
- **Beispiel (Qodely-Cheap):** `B2(n, G6(G1(1, 2, 3)))`
- **Beispiel (JavaScript):** `const n = [1, 2, 3].length;`

### `G7` — `arr_push`

Hängt ein Element an das Ende eines Arrays an (arr.push(item);).

- **Rolle:** `statement`
- **Signatur:** `G7(arr, item)`
- **JavaScript-Vorlage:** `{arr}.push({item});`
- **Beispiel (Qodely-Cheap):** `B2(arr, G1(1)) G7(arr, 2)`
- **Beispiel (JavaScript):** `const arr = [1]; ; arr.push(2);`

### `G8` — `arr_pop`

Entfernt das letzte Element eines Arrays und gibt es zurück (arr.pop()).

- **Rolle:** `both`
- **Signatur:** `G8(arr)`
- **JavaScript-Vorlage:** `{arr}.pop()`
- **Beispiel (Qodely-Cheap):** `B2(arr, G1(1, 2)) B2(last, G8(arr))`
- **Beispiel (JavaScript):** `const arr = [1, 2]; ; const last = arr.pop();`

### `G9` — `arr_map`

Transformiert jedes Element eines Arrays mit einer Callback-Funktion (arr.map(fn)).

- **Rolle:** `expression`
- **Signatur:** `G9(arr, fn)`
- **JavaScript-Vorlage:** `{arr}.map({fn})`
- **Beispiel (Qodely-Cheap):** `B2(res, G9(G1(1, 2, 3), E4(x, x * 2)))`
- **Beispiel (JavaScript):** `const res = [1, 2, 3].map(((x) => x * 2));`

### `G10` — `arr_filter`

Filtert Elemente eines Arrays anhand einer Prädikatfunktion (arr.filter(fn)).

- **Rolle:** `expression`
- **Signatur:** `G10(arr, fn)`
- **JavaScript-Vorlage:** `{arr}.filter({fn})`
- **Beispiel (Qodely-Cheap):** `B2(res, G10(G1(1, 2, 3, 4), E4(x, x > 2)))`
- **Beispiel (JavaScript):** `const res = [1, 2, 3, 4].filter(((x) => x > 2));`

### `G11` — `object_keys`

Liefert ein Array aller eigenen Schlüssel eines Objekts (Object.keys(obj)).

- **Rolle:** `expression`
- **Signatur:** `G11(obj)`
- **JavaScript-Vorlage:** `Object.keys({obj})`
- **Beispiel (Qodely-Cheap):** `B2(ks, G11(G2(N"a", 1)))`
- **Beispiel (JavaScript):** `const ks = Object.keys({ "a": 1 });`

### `G12` — `object_values`

Liefert ein Array aller eigenen Werte eines Objekts (Object.values(obj)).

- **Rolle:** `expression`
- **Signatur:** `G12(obj)`
- **JavaScript-Vorlage:** `Object.values({obj})`
- **Beispiel (Qodely-Cheap):** `B2(vs, G12(G2(N"a", 1)))`
- **Beispiel (JavaScript):** `const vs = Object.values({ "a": 1 });`

---

## Klasse `H` — Dateien (Node.js fs) (3 Befehle)

Synchrones Lesen, Schreiben und Existenzprüfung von Dateien über node:fs.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `H1` | `read_file` | `expression` | `H1(path)` | `fs.readFileSync({path}, "utf8")` | Liest eine UTF-8-Textdatei synchron über Node.js node:fs. |
| `H2` | `write_file` | `statement` | `H2(path, content)` | `fs.writeFileSync({path}, String({content}), "utf8");` | Schreibt Text synchron als UTF-8 in eine Datei über Node.js node:fs. |
| `H3` | `file_exists` | `expression` | `H3(path)` | `fs.existsSync({path})` | Prüft synchron, ob ein Dateipfad existiert (fs.existsSync). |

### `H1` — `read_file`

Liest eine UTF-8-Textdatei synchron über Node.js node:fs.

- **Rolle:** `expression`
- **Signatur:** `H1(path)`
- **JavaScript-Vorlage:** `fs.readFileSync({path}, "utf8")`
- **Auto-Imports:** `import fs from "node:fs";`
- **Beispiel (Qodely-Cheap):** `B2(txt, H1(N"daten.txt"))`
- **Beispiel (JavaScript):** `import fs from "node:fs"; ;  ; const txt = fs.readFileSync("daten.txt", "utf8");`

### `H2` — `write_file`

Schreibt Text synchron als UTF-8 in eine Datei über Node.js node:fs.

- **Rolle:** `statement`
- **Signatur:** `H2(path, content)`
- **JavaScript-Vorlage:** `fs.writeFileSync({path}, String({content}), "utf8");`
- **Auto-Imports:** `import fs from "node:fs";`
- **Beispiel (Qodely-Cheap):** `H2(N"out.txt", N"Hallo")`
- **Beispiel (JavaScript):** `import fs from "node:fs"; ;  ; fs.writeFileSync("out.txt", String("Hallo"), "utf8");`

### `H3` — `file_exists`

Prüft synchron, ob ein Dateipfad existiert (fs.existsSync).

- **Rolle:** `expression`
- **Signatur:** `H3(path)`
- **JavaScript-Vorlage:** `fs.existsSync({path})`
- **Auto-Imports:** `import fs from "node:fs";`
- **Beispiel (Qodely-Cheap):** `B2(ok, H3(N"daten.txt"))`
- **Beispiel (JavaScript):** `import fs from "node:fs"; ;  ; const ok = fs.existsSync("daten.txt");`

---

## Klasse `I` — Fehlerbehandlung (try/catch/finally/throw) (4 Befehle)

Strukturierte try/catch/finally-Ketten sowie Auslösen von Error-Instanzen mit throw.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `I1` | `try` | `statement` | `I1() { ... }` | `try { \n   ... \n }` | Startet einen geschützten try-Block. |
| `I2` | `catch` | `statement` | `I2(err?) { ... }` | `catch ({err}) { \n   ... \n }` | Fängt Fehler aus einem vorausgehenden try-Block (catch (err) oder catch). |
| `I3` | `finally` | `statement` | `I3() { ... }` | `finally { \n   ... \n }` | Führt Aufräumcode unabhängig von Erfolg oder Fehler nach try/catch aus. |
| `I4` | `throw_error` | `statement` | `I4(msg)` | `throw new Error({msg});` | Wirft eine neue JavaScript-Error-Instanz (throw new Error(msg);). |

### `I1` — `try`

Startet einen geschützten try-Block.

- **Rolle:** `statement`
- **Signatur:** `I1() { ... }`
- **JavaScript-Vorlage:** `try { /   ... / }`
- **Beispiel (Qodely-Cheap):** `I1() { I4(N"oops") } I2(err) { F2(err) }`
- **Beispiel (JavaScript):** `try { ;   throw new Error("oops"); ; } catch (err) { ;   console.error(err); ; }`

### `I2` — `catch`

Fängt Fehler aus einem vorausgehenden try-Block (catch (err) oder catch).

- **Rolle:** `statement`
- **Signatur:** `I2(err?) { ... }`
- **JavaScript-Vorlage:** `catch ({err}) { /   ... / }`
- **Kette nach:** `I1`
- **Beispiel (Qodely-Cheap):** `I1() { F1(N"ok") } I2(e) { F2(e) }`
- **Beispiel (JavaScript):** `try { ;   console.log("ok"); ; } catch (e) { ;   console.error(e); ; }`

### `I3` — `finally`

Führt Aufräumcode unabhängig von Erfolg oder Fehler nach try/catch aus.

- **Rolle:** `statement`
- **Signatur:** `I3() { ... }`
- **JavaScript-Vorlage:** `finally { /   ... / }`
- **Kette nach:** `I1`, `I2`
- **Beispiel (Qodely-Cheap):** `I1() { F1(N"run") } I3() { F1(N"done") }`
- **Beispiel (JavaScript):** `try { ;   console.log("run"); ; } finally { ;   console.log("done"); ; }`

### `I4` — `throw_error`

Wirft eine neue JavaScript-Error-Instanz (throw new Error(msg);).

- **Rolle:** `statement`
- **Signatur:** `I4(msg)`
- **JavaScript-Vorlage:** `throw new Error({msg});`
- **Beispiel (Qodely-Cheap):** `I4(N"Ungültiger Zustand")`
- **Beispiel (JavaScript):** `throw new Error("Ungültiger Zustand");`

---

## Klasse `J` — ES-Module (import/export) (3 Befehle)

Standard-Imports, benannte Imports und benannte Exports nach ES-Modul-Standard.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `J1` | `import_default` | `statement` | `J1(mod, alias)` | `import {alias} from "{mod}";` | Importiert den Default-Export eines ES-Moduls unter einem Alias. |
| `J2` | `import_named` | `statement` | `J2(mod, sym)` | `import { {sym} } from "{mod}";` | Importiert ein benanntes Symbol aus einem ES-Modul. |
| `J3` | `export_named` | `statement` | `J3(sym)` | `export { {sym} };` | Exportiert ein lokales Symbol als benannten ES-Modul-Export. |

### `J1` — `import_default`

Importiert den Default-Export eines ES-Moduls unter einem Alias.

- **Rolle:** `statement`
- **Signatur:** `J1(mod, alias)`
- **JavaScript-Vorlage:** `import {alias} from "{mod}";`
- **Beispiel (Qodely-Cheap):** `J1(N"node:path", path)`
- **Beispiel (JavaScript):** `import path from "node:path";`

### `J2` — `import_named`

Importiert ein benanntes Symbol aus einem ES-Modul.

- **Rolle:** `statement`
- **Signatur:** `J2(mod, sym)`
- **JavaScript-Vorlage:** `import { {sym} } from "{mod}";`
- **Beispiel (Qodely-Cheap):** `J2(N"node:fs", readFileSync)`
- **Beispiel (JavaScript):** `import { readFileSync } from "node:fs";`

### `J3` — `export_named`

Exportiert ein lokales Symbol als benannten ES-Modul-Export.

- **Rolle:** `statement`
- **Signatur:** `J3(sym)`
- **JavaScript-Vorlage:** `export { {sym} };`
- **Beispiel (Qodely-Cheap):** `B2(version, 1) J3(version)`
- **Beispiel (JavaScript):** `const version = 1; ; export { version };`

---

## Klasse `K` — Mathematik & Arithmetik (13 Befehle)

Grundrechenarten, Modulo, Potenz sowie Math-Funktionen (abs, round, floor, ceil, sqrt, min, max).

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `K1` | `add` | `expression` | `K1(a, b, *more)` | `({a} + {b}[ + ...])` | Addiert zwei oder mehr Ausdrücke (a + b + ...). |
| `K2` | `sub` | `expression` | `K2(a, b)` | `({a} - {b})` | Subtrahiert den zweiten numerischen Ausdruck vom ersten (a - b). |
| `K3` | `mul` | `expression` | `K3(a, b, *more)` | `({a} * {b}[ * ...])` | Multipliziert zwei oder mehr Ausdrücke (a * b * ...). |
| `K4` | `div` | `expression` | `K4(a, b)` | `({a} / {b})` | Dividiert den ersten numerischen Ausdruck durch den zweiten (a / b). |
| `K5` | `mod` | `expression` | `K5(a, b)` | `({a} % {b})` | Berechnet den Divisionsrest (a % b). |
| `K6` | `pow` | `expression` | `K6(base, exp)` | `({base} ** {exp})` | Berechnet die Potenz (base ** exp). |
| `K7` | `abs` | `expression` | `K7(val)` | `Math.abs({val})` | Berechnet den Betrag einer Zahl (Math.abs). |
| `K8` | `round` | `expression` | `K8(val)` | `Math.round({val})` | Rundet eine Zahl kaufmännisch zur nächsten Ganzzahl (Math.round). |
| `K9` | `floor` | `expression` | `K9(val)` | `Math.floor({val})` | Rundet eine Zahl ab (Math.floor). |
| `K10` | `ceil` | `expression` | `K10(val)` | `Math.ceil({val})` | Rundet eine Zahl auf (Math.ceil). |
| `K11` | `sqrt` | `expression` | `K11(val)` | `Math.sqrt({val})` | Berechnet die Quadratwurzel einer Zahl (Math.sqrt). |
| `K12` | `min` | `expression` | `K12(a, b, *more)` | `Math.min({a}, {b}[, ...])` | Ermittelt das Minimum aus zwei oder mehr Zahlen (Math.min). |
| `K13` | `max` | `expression` | `K13(a, b, *more)` | `Math.max({a}, {b}[, ...])` | Ermittelt das Maximum aus zwei oder mehr Zahlen (Math.max). |

### `K1` — `add`

Addiert zwei oder mehr Ausdrücke (a + b + ...).

- **Rolle:** `expression`
- **Signatur:** `K1(a, b, *more)`
- **JavaScript-Vorlage:** `({a} + {b}[ + ...])`
- **Beispiel (Qodely-Cheap):** `B2(s, K1(1, 2, 3))`
- **Beispiel (JavaScript):** `const s = (1 + 2 + 3);`

### `K2` — `sub`

Subtrahiert den zweiten numerischen Ausdruck vom ersten (a - b).

- **Rolle:** `expression`
- **Signatur:** `K2(a, b)`
- **JavaScript-Vorlage:** `({a} - {b})`
- **Beispiel (Qodely-Cheap):** `B2(d, K2(10, 4))`
- **Beispiel (JavaScript):** `const d = (10 - 4);`

### `K3` — `mul`

Multipliziert zwei oder mehr Ausdrücke (a * b * ...).

- **Rolle:** `expression`
- **Signatur:** `K3(a, b, *more)`
- **JavaScript-Vorlage:** `({a} * {b}[ * ...])`
- **Beispiel (Qodely-Cheap):** `B2(p, K3(2, 3, 4))`
- **Beispiel (JavaScript):** `const p = (2 * 3 * 4);`

### `K4` — `div`

Dividiert den ersten numerischen Ausdruck durch den zweiten (a / b).

- **Rolle:** `expression`
- **Signatur:** `K4(a, b)`
- **JavaScript-Vorlage:** `({a} / {b})`
- **Beispiel (Qodely-Cheap):** `B2(q, K4(7, 2))`
- **Beispiel (JavaScript):** `const q = (7 / 2);`

### `K5` — `mod`

Berechnet den Divisionsrest (a % b).

- **Rolle:** `expression`
- **Signatur:** `K5(a, b)`
- **JavaScript-Vorlage:** `({a} % {b})`
- **Beispiel (Qodely-Cheap):** `B2(r, K5(7, 2))`
- **Beispiel (JavaScript):** `const r = (7 % 2);`

### `K6` — `pow`

Berechnet die Potenz (base ** exp).

- **Rolle:** `expression`
- **Signatur:** `K6(base, exp)`
- **JavaScript-Vorlage:** `({base} ** {exp})`
- **Beispiel (Qodely-Cheap):** `B2(p, K6(2, 8))`
- **Beispiel (JavaScript):** `const p = (2 ** 8);`

### `K7` — `abs`

Berechnet den Betrag einer Zahl (Math.abs).

- **Rolle:** `expression`
- **Signatur:** `K7(val)`
- **JavaScript-Vorlage:** `Math.abs({val})`
- **Beispiel (Qodely-Cheap):** `B2(a, K7(-5))`
- **Beispiel (JavaScript):** `const a = Math.abs(-5);`

### `K8` — `round`

Rundet eine Zahl kaufmännisch zur nächsten Ganzzahl (Math.round).

- **Rolle:** `expression`
- **Signatur:** `K8(val)`
- **JavaScript-Vorlage:** `Math.round({val})`
- **Beispiel (Qodely-Cheap):** `B2(r, K8(3.6))`
- **Beispiel (JavaScript):** `const r = Math.round(3.6);`

### `K9` — `floor`

Rundet eine Zahl ab (Math.floor).

- **Rolle:** `expression`
- **Signatur:** `K9(val)`
- **JavaScript-Vorlage:** `Math.floor({val})`
- **Beispiel (Qodely-Cheap):** `B2(f, K9(3.9))`
- **Beispiel (JavaScript):** `const f = Math.floor(3.9);`

### `K10` — `ceil`

Rundet eine Zahl auf (Math.ceil).

- **Rolle:** `expression`
- **Signatur:** `K10(val)`
- **JavaScript-Vorlage:** `Math.ceil({val})`
- **Beispiel (Qodely-Cheap):** `B2(c, K10(3.1))`
- **Beispiel (JavaScript):** `const c = Math.ceil(3.1);`

### `K11` — `sqrt`

Berechnet die Quadratwurzel einer Zahl (Math.sqrt).

- **Rolle:** `expression`
- **Signatur:** `K11(val)`
- **JavaScript-Vorlage:** `Math.sqrt({val})`
- **Beispiel (Qodely-Cheap):** `B2(w, K11(16))`
- **Beispiel (JavaScript):** `const w = Math.sqrt(16);`

### `K12` — `min`

Ermittelt das Minimum aus zwei oder mehr Zahlen (Math.min).

- **Rolle:** `expression`
- **Signatur:** `K12(a, b, *more)`
- **JavaScript-Vorlage:** `Math.min({a}, {b}[, ...])`
- **Beispiel (Qodely-Cheap):** `B2(m, K12(3, 1, 5))`
- **Beispiel (JavaScript):** `const m = Math.min(3, 1, 5);`

### `K13` — `max`

Ermittelt das Maximum aus zwei oder mehr Zahlen (Math.max).

- **Rolle:** `expression`
- **Signatur:** `K13(a, b, *more)`
- **JavaScript-Vorlage:** `Math.max({a}, {b}[, ...])`
- **Beispiel (Qodely-Cheap):** `B2(m, K13(3, 1, 5))`
- **Beispiel (JavaScript):** `const m = Math.max(3, 1, 5);`

---

## Klasse `L` — Logik & Vergleiche (9 Befehle)

Strikte Gleichheit (=== / !==), Ordnungsvergleiche sowie logisches Und, Oder und Nicht.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `L1` | `eq` | `expression` | `L1(a, b)` | `({a} === {b})` | Prüft strikte Gleichheit (===). |
| `L2` | `ne` | `expression` | `L2(a, b)` | `({a} !== {b})` | Prüft strikte Ungleichheit (!==). |
| `L3` | `gt` | `expression` | `L3(a, b)` | `({a} > {b})` | Prüft größer als (>). |
| `L4` | `ge` | `expression` | `L4(a, b)` | `({a} >= {b})` | Prüft größer oder gleich (>=). |
| `L5` | `lt` | `expression` | `L5(a, b)` | `({a} < {b})` | Prüft kleiner als (<). |
| `L6` | `le` | `expression` | `L6(a, b)` | `({a} <= {b})` | Prüft kleiner oder gleich (<=). |
| `L7` | `and` | `expression` | `L7(a, b, *more)` | `({a} && {b}[ && ...])` | Logisches Und (&&) für zwei oder mehr Ausdrücke. |
| `L8` | `or` | `expression` | `L8(a, b, *more)` | `({a} \|\| {b}[ \|\| ...])` | Logisches Oder (\|\|) für zwei oder mehr Ausdrücke. |
| `L9` | `not` | `expression` | `L9(a)` | `(!{a})` | Logische Negation (!a). |

### `L1` — `eq`

Prüft strikte Gleichheit (===).

- **Rolle:** `expression`
- **Signatur:** `L1(a, b)`
- **JavaScript-Vorlage:** `({a} === {b})`
- **Beispiel (Qodely-Cheap):** `B2(ok, L1(1, 1))`
- **Beispiel (JavaScript):** `const ok = (1 === 1);`

### `L2` — `ne`

Prüft strikte Ungleichheit (!==).

- **Rolle:** `expression`
- **Signatur:** `L2(a, b)`
- **JavaScript-Vorlage:** `({a} !== {b})`
- **Beispiel (Qodely-Cheap):** `B2(ok, L2(1, 2))`
- **Beispiel (JavaScript):** `const ok = (1 !== 2);`

### `L3` — `gt`

Prüft größer als (>).

- **Rolle:** `expression`
- **Signatur:** `L3(a, b)`
- **JavaScript-Vorlage:** `({a} > {b})`
- **Beispiel (Qodely-Cheap):** `B2(ok, L3(5, 2))`
- **Beispiel (JavaScript):** `const ok = (5 > 2);`

### `L4` — `ge`

Prüft größer oder gleich (>=).

- **Rolle:** `expression`
- **Signatur:** `L4(a, b)`
- **JavaScript-Vorlage:** `({a} >= {b})`
- **Beispiel (Qodely-Cheap):** `B2(ok, L4(5, 5))`
- **Beispiel (JavaScript):** `const ok = (5 >= 5);`

### `L5` — `lt`

Prüft kleiner als (<).

- **Rolle:** `expression`
- **Signatur:** `L5(a, b)`
- **JavaScript-Vorlage:** `({a} < {b})`
- **Beispiel (Qodely-Cheap):** `B2(ok, L5(2, 5))`
- **Beispiel (JavaScript):** `const ok = (2 < 5);`

### `L6` — `le`

Prüft kleiner oder gleich (<=).

- **Rolle:** `expression`
- **Signatur:** `L6(a, b)`
- **JavaScript-Vorlage:** `({a} <= {b})`
- **Beispiel (Qodely-Cheap):** `B2(ok, L6(2, 2))`
- **Beispiel (JavaScript):** `const ok = (2 <= 2);`

### `L7` — `and`

Logisches Und (&&) für zwei oder mehr Ausdrücke.

- **Rolle:** `expression`
- **Signatur:** `L7(a, b, *more)`
- **JavaScript-Vorlage:** `({a} && {b}[ && ...])`
- **Beispiel (Qodely-Cheap):** `B2(ok, L7(True, False))`
- **Beispiel (JavaScript):** `const ok = (true && false);`

### `L8` — `or`

Logisches Oder (||) für zwei oder mehr Ausdrücke.

- **Rolle:** `expression`
- **Signatur:** `L8(a, b, *more)`
- **JavaScript-Vorlage:** `({a} || {b}[ || ...])`
- **Beispiel (Qodely-Cheap):** `B2(ok, L8(False, True))`
- **Beispiel (JavaScript):** `const ok = (false || true);`

### `L9` — `not`

Logische Negation (!a).

- **Rolle:** `expression`
- **Signatur:** `L9(a)`
- **JavaScript-Vorlage:** `(!{a})`
- **Beispiel (Qodely-Cheap):** `B2(ok, L9(False))`
- **Beispiel (JavaScript):** `const ok = (!false);`

---

## Klasse `M` — Klassen & Objektorientierung (6 Befehle)

ES2022-Klassen mit optionalem Auto-Konstruktor, new-Instanziierung, Attribut-/Methodenzugriff und instanceof.

| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |
|---|---|---|---|---|---|
| `M1` | `class` | `statement` | `M1(Name, *bases_or_fields) { ... }` | `class {Name}[ extends {Base}] { \n   ... \n }` | Definiert eine ES2022-Klasse. Großbuchstaben-Argumente ergeben extends Base; Kleinbuchstaben-Argumente erzeugen einen Auto-Konstruktor. |
| `M2` | `new_instance` | `expression` | `M2(Cls, *args)` | `new {Cls}({args})` | Instanziiert eine Klasse mit new Cls(...). |
| `M3` | `get_attr` | `expression` | `M3(obj, attr)` | `{obj}.{attr}` | Liest ein Attribut eines Objekts (obj.attr). |
| `M4` | `set_attr` | `statement` | `M4(obj, attr, val)` | `{obj}.{attr} = {val};` | Setzt ein Attribut eines Objekts (obj.attr = val;). |
| `M5` | `call_method` | `both` | `M5(obj, method, *args)` | `{obj}.{method}({args})` | Ruft eine Methode eines Objekts auf (obj.method(...)). |
| `M6` | `instanceof` | `expression` | `M6(obj, Cls)` | `({obj} instanceof {Cls})` | Prüft, ob ein Objekt eine Instanz einer Klasse ist ((obj instanceof Cls)). |

### `M1` — `class`

Definiert eine ES2022-Klasse. Großbuchstaben-Argumente ergeben extends Base; Kleinbuchstaben-Argumente erzeugen einen Auto-Konstruktor.

- **Rolle:** `statement`
- **Signatur:** `M1(Name, *bases_or_fields) { ... }`
- **JavaScript-Vorlage:** `class {Name}[ extends {Base}] { /   ... / }`
- **Beispiel (Qodely-Cheap):** `M1(Punkt, x, y) { E1(summe) { E2(self.x + self.y) } }`
- **Beispiel (JavaScript):** `class Punkt { ;   constructor(x, y) { ;     this.x = x; ;     this.y = y; ;   } ;   summe() { ;     return this.x + this.y; ;   } ; }`

### `M2` — `new_instance`

Instanziiert eine Klasse mit new Cls(...).

- **Rolle:** `expression`
- **Signatur:** `M2(Cls, *args)`
- **JavaScript-Vorlage:** `new {Cls}({args})`
- **Beispiel (Qodely-Cheap):** `M1(Punkt, x, y) { A2() } B2(p, M2(Punkt, 3, 4))`
- **Beispiel (JavaScript):** `class Punkt { ;   constructor(x, y) { ;     this.x = x; ;     this.y = y; ;   } ;   /* pass */ ; } ; const p = new Punkt(3, 4);`

### `M3` — `get_attr`

Liest ein Attribut eines Objekts (obj.attr).

- **Rolle:** `expression`
- **Signatur:** `M3(obj, attr)`
- **JavaScript-Vorlage:** `{obj}.{attr}`
- **Beispiel (Qodely-Cheap):** `B2(o, G2(N"x", 10)) B2(v, M3(o, x))`
- **Beispiel (JavaScript):** `const o = { "x": 10 }; ; const v = o.x;`

### `M4` — `set_attr`

Setzt ein Attribut eines Objekts (obj.attr = val;).

- **Rolle:** `statement`
- **Signatur:** `M4(obj, attr, val)`
- **JavaScript-Vorlage:** `{obj}.{attr} = {val};`
- **Beispiel (Qodely-Cheap):** `B2(o, G2(N"x", 10)) M4(o, x, 20)`
- **Beispiel (JavaScript):** `const o = { "x": 10 }; ; o.x = 20;`

### `M5` — `call_method`

Ruft eine Methode eines Objekts auf (obj.method(...)).

- **Rolle:** `both`
- **Signatur:** `M5(obj, method, *args)`
- **JavaScript-Vorlage:** `{obj}.{method}({args})`
- **Beispiel (Qodely-Cheap):** `B2(s, M5(N"hi", toUpperCase))`
- **Beispiel (JavaScript):** `const s = "hi".toUpperCase();`

### `M6` — `instanceof`

Prüft, ob ein Objekt eine Instanz einer Klasse ist ((obj instanceof Cls)).

- **Rolle:** `expression`
- **Signatur:** `M6(obj, Cls)`
- **JavaScript-Vorlage:** `({obj} instanceof {Cls})`
- **Beispiel (Qodely-Cheap):** `M1(Box) { A2() } B2(b, M2(Box)) B2(ok, M6(b, Box))`
- **Beispiel (JavaScript):** `class Box { ;   /* pass */ ; } ; const b = new Box(); ; const ok = (b instanceof Box);`
