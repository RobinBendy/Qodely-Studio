# Beispiel 02: Rechner, Mathematik und Bedingungen
# Demonstriert Arithmetik (K1-K4, K10, K11), Vergleiche/Logik (L1-L7) und if/elif/else (C1-C4)

B1(N"a", 15)
B1(N"b", 4)

B1(N"summe", K1(a, b))
B1(N"differenz", K2(a, b))
B1(N"produkt", K3(a, b))
B1(N"quotient", K10(K4(a, b), 2))
B1(N"hypotenuse", K10(K11(K1(K7(3, 2), K7(4, 2))), 2))

F1(F3(N"{} + {} = {}", a, b, summe))
F1(F3(N"{} - {} = {}", a, b, differenz))
F1(F3(N"{} * {} = {}", a, b, produkt))
F1(F3(N"{} / {} = {}", a, b, quotient))
F1(F3(N"Hypotenuse (3, 4) = {}", hypotenuse))

C1(L7(L3(summe, 15), L5(summe, 25))) {
    F1(N"Bewertung: Summe liegt im Zielbereich (16..24).")
} C2(L1(summe, 15)) {
    F1(N"Bewertung: Summe ist exakt 15.")
} C3 {
    F1(N"Bewertung: Summe liegt ausserhalb des Zielbereichs.")
}

B1(N"paritaet", C4(L1(K6(a, 2), 0), N"gerade", N"ungerade"))
F1(F3(N"Die Zahl {} ist {}.", a, paritaet))
