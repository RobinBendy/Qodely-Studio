# Beispiel 03: Listen, Schleifen und Funktionen
# Demonstriert Funktionen (E1-E3, E5, E8), Listen (G1, G8, G9, G13, G18) und Schleifen (D1-D5)

E1(N"berechne_statistik", N"werte") {
    B1(N"anzahl", G8(werte))
    C1(L1(anzahl, 0)) {
        E2(G2(N"anzahl", 0, N"summe", 0, N"durchschnitt", 0))
    }
    B1(N"gesamt", K16(werte))
    B1(N"schnitt", K10(K4(gesamt, anzahl), 2))
    E2(G2(N"anzahl", anzahl, N"summe", gesamt, N"durchschnitt", schnitt, N"min", K14(werte), N"max", K15(werte)))
}

# Liste per Schleife aufbauen (Ueberspringe 0, breche ab bei > 8)
B1(N"messwerte", G1())
D1(N"i", D3(0, 12)) {
    C1(L1(i, 0)) {
        D5()
    }
    C1(L3(i, 8)) {
        D4()
    }
    G9(messwerte, K3(i, 2))
}

# List Comprehension fuer Quadrate gerader Zahlen und Filter mit Lambda
B1(N"quadrate", G18(N"x", messwerte, K7(x, 2), L4(x, 8)))
B1(N"grosse_werte", E8(E5(N"v", L3(v, 10)), messwerte))
B1(N"absteigend", G13(grosse_werte, True))

B1(N"stats", E3(N"berechne_statistik", messwerte))
F1(N"Messwerte:", messwerte)
F1(N"Quadrate (x >= 8):", quadrate)
F1(N"Werte > 10 (absteigend):", absteigend)
F1(F3(N"Anzahl: {}, Summe: {}, Durchschnitt: {}", G14(stats, N"anzahl"), G14(stats, N"summe"), G14(stats, N"durchschnitt")))

# Countdown mit while-Schleife
B1(N"zaehler", 3)
D2(L3(zaehler, 0)) {
    F1(F3(N"Countdown: {}", zaehler))
    B3(N"zaehler", 1)
}
F1(N"Fertig!")
