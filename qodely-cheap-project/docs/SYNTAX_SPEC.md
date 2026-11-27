# Qodely-Cheap — Verbindliche Syntax-Spezifikation (`SYNTAX_SPEC.md`)

> **Modus:** Python (`python`)  
> **Version:** 1.0.0  
> **Status:** Verbindlich (auf Basis von Master-Prompt & bestätigten Entscheidungen `DEC-001`–`DEC-011`)

---

## 1. Lexikalische Regeln (Tokenisierung)

Der Lexer zerlegt UTF-8-Quelltext deterministisch in eine Token-Folge mit exakten Zeilen- und Spaltenangaben (1-basiert).

| Token-Typ | Muster / Regel | Beispiele | Bedeutung |
|---|---|---|---|
| `COMMAND` | `[A-M][1-9][0-9]*` | `A1`, `B3`, `C12`, `F1`, `M10` | Befehls-ID (Buchstabenklasse `A`–`M` + positive Ganzzahl) |
| `N_LITERAL` | `N"([^"\\]|\\["\\ntr])*"` | `N"Hallo Welt"`, `N"summe"` | Namen- oder Textliteral (`N` ist niemals für Zahlen!) |
| `NUMBER` | `-?[0-9]+(\.[0-9]+)?` | `0`, `10`, `-5`, `3.14` | Numerischer Ganz- oder Gleitkommawert |
| `BOOL` | `True` \| `False` | `True`, `False` | Boolesches Literal |
| `NONE` | `None` | `None` | Python-`None`-Literal |
| `IDENT` | `[a-z_][a-zA-Z0-9_]*` | `x`, `summe`, `mein_wert`, `self` | Variablen-/Bezeichnerreferenz in Ausdrucksposition |
| `LPAREN` / `RPAREN` | `(` / `)` | `(`, `)` | Parameterliste eines Befehls |
| `LBRACE` / `RBRACE` | `{` / `}` | `{`, `}` | Beginn / Ende eines Code-Blocks |
| `COMMA` | `,` | `,` | Parametertrennzeichen |
| `SEMI` | `;` | `;` | Optionales Anweisungstrennzeichen (zusätzlich zu Zeilenumbruch) |
| `COMMENT` | `#[^\n]*` | `# Berechnung` | Zeilenkommentar (wird in Python übernommen) |

### Verbotene Schreibweisen (werden vom Lexer/Validator mit klarer Fehlermeldung abgewiesen)
- `N(10)`, `N1`, `N"10"` als Zahl, wenn ein numerischer Typ erwartet wird (`N` steht ausschließlich für Namen/Text).
- Rohstrings ohne `N`-Präfix wie `"Hallo"` (Text erfordert immer `N"..."`).
- Unbekannte Klassenbuchstaben außerhalb `A`–`M` (z. B. `Z1`).

---

## 2. Grammatik (EBNF)

```ebnf
program        = { item } EOF ;
item           = statement | comment ;
statement      = command_stmt [ ";" ] ;

command_stmt   = COMMAND [ "(" [ arg_list ] ")" ] [ block ] [ chain_clause* ] ;
chain_clause   = COMMAND [ "(" [ arg_list ] ")" ] block ;
block          = "{" { item } "}" ;

arg_list       = expr { "," expr } ;
expr           = command_expr
               | N_LITERAL
               | NUMBER
               | BOOL
               | NONE
               | IDENT ;

command_expr   = COMMAND [ "(" [ arg_list ] ")" ] ;
```

### Semantische Trennung: Statements vs. Expressions
- **Statements** stehen auf Anweisungsebene (Top-Level oder innerhalb `{ ... }`): z. B. `B1` (Zuweisung), `C1`/`C2`/`C3` (`if`/`elif`/`else`), `D1`/`D2` (`for`/`while`), `E1` (`def`), `F1` (`print`), `I1`/`I2`/`I3` (`try`/`except`/`finally`), `J1` (`import`), `M1` (`class`).
- **Expressions** liefern Werte und dürfen beliebig tief in Parameterlisten verschachtelt werden: z. B. `K1(2, 3)` (`2 + 3`), `L1(x, 10)` (`x == 10`), `E3(N"add", 2, 3)` (`add(2, 3)`), `G1(1, 2, 3)` (`[1, 2, 3]`).
- **Dual-Befehle** (z. B. Funktionsaufruf `E3`, Methodenaufruf `M5`, Modulaufruf `J5`, `F1` als Statement) sind klar in der Registry als `statement`, `expression` oder `both` gekennzeichnet.

---

## 3. Regeln für `N"..."`, Variablen & Verschachtelung

1. **Text vs. Bezeichner (`DEC-007`):**
   - Parameter vom Typ `identifier` (z. B. 1. Argument in `B1(N"x", 10)`, Funktionsname in `E1(N"add", N"a", N"b")`, Schleifenvariable in `D1(N"i", ...)`, Klassenname in `M1(N"Auto")`) erwarten `N"..."` und validieren einen gültigen Python-Bezeichner (kein Python-Keyword wie `for`/`class`).
   - Parameter vom Typ `text` oder `expr` interpretieren `N"..."` als Python-Stringliteral (`"..."`) mit sauberem Escaping.
   - Variablenwerte in Ausdrucksposition werden direkt per `IDENT` geschrieben (`x`, `summe`, `self`).
2. **Blockketten (`DEC-008`):**
   - `C2` (`elif`) und `C3` (`else`) dürfen nur unmittelbar nach `C1` (`if`) bzw. `C2` stehen (entweder direkt nach `}` oder in der nächsten Zeile).
   - `I2` (`except`), `I3` (`finally`) und `I4` (`try-else`) dürfen nur unmittelbar nach `I1` (`try`) bzw. vorangehenden `I2`/`I4`-Klauseln stehen.
   - Leere Blöcke `{}` werden deterministisch zu `pass` transpiliert (oder gemäß Validierung erlaubt).
3. **Klammerung & Operator-Präzedenz:**
   - Verschachtelte Rechen- und Logikbefehle (`K3(K1(2, 3), 4)`) werden deterministisch korrekt geklammert (`(2 + 3) * 4`).
4. **Automatische Imports:**
   - Befehle, die Python-Standardmodule benötigen (z. B. `K11` = `math.sqrt`), fügen `import math` deterministisch und dedupliziert am Dateianfang hinzu.

---

## 4. Vollständiges Beispiel

**Qodely-Cheap:**
```text
# Berechnet Summe und klassifiziert das Ergebnis
E1(N"klassifiziere", N"a", N"b"){
  B1(N"summe", K1(a, b))
  C1(L3(summe, 10)){
    E2(N"gross")
  } C2(L1(summe, 10)){
    E2(N"gleich")
  } C3{
    E2(N"klein")
  }
}
F1(E3(N"klassifiziere", 7, 5))
```

**Deterministisch erzeugter Python-Code:**
```python
# Berechnet Summe und klassifiziert das Ergebnis
def klassifiziere(a, b):
    summe = a + b
    if summe > 10:
        return "gross"
    elif summe == 10:
        return "gleich"
    else:
        return "klein"
print(klassifiziere(7, 5))
```
