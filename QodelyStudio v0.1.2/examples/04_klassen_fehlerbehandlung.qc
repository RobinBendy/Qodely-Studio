# Beispiel 04: Klassen, Vererbung und strukturierte Fehlerbehandlung
# Demonstriert OOP (M1-M7) sowie try/except/else/finally/raise (I1-I5)

M1(N"Konto") {
    E1(N"__init__", N"self", N"inhaber", N"startguthaben") {
        M4(self, N"inhaber", inhaber)
        M4(self, N"saldo", startguthaben)
    }

    E1(N"einzahlen", N"self", N"betrag") {
        C1(L6(betrag, 0)) {
            I5(N"ValueError", N"Einzahlungsbetrag muss positiv sein")
        }
        M4(self, N"saldo", K1(M3(self, N"saldo"), betrag))
        E2(M3(self, N"saldo"))
    }

    E1(N"abheben", N"self", N"betrag") {
        C1(L6(betrag, 0)) {
            I5(N"ValueError", N"Abhebungsbetrag muss positiv sein")
        }
        C1(L3(betrag, M3(self, N"saldo"))) {
            I5(N"ValueError", N"Nicht genug Guthaben vorhanden")
        }
        M4(self, N"saldo", K2(M3(self, N"saldo"), betrag))
        E2(M3(self, N"saldo"))
    }
}

M1(N"Sparkonto", N"Konto") {
    E1(N"__init__", N"self", N"inhaber", N"startguthaben", N"zinssatz") {
        M6(N"__init__", inhaber, startguthaben)
        M4(self, N"zinssatz", zinssatz)
    }

    E1(N"zinsen_gutschreiben", N"self") {
        B1(N"zinsen", K10(K3(M3(self, N"saldo"), M3(self, N"zinssatz")), 2))
        M4(self, N"saldo", K1(M3(self, N"saldo"), zinsen))
        E2(zinsen)
    }
}

B1(N"konto", M2(N"Sparkonto", N"Ada", 100, 0.05))
F1(N"Ist Konto-Instanz:", M7(konto, N"Konto"))

# Erfolgreiche Transaktion mit try/except/else/finally
I1 {
    B1(N"neu", M5(konto, N"einzahlen", 50))
    B1(N"zins", M5(konto, N"zinsen_gutschreiben"))
    F1(F3(N"Einzahlung ok (Zwischenstand: {}, Zinsen: {})", neu, zins))
} I2(N"ValueError", N"err") {
    F1(N"Unerwarteter Fehler:", err)
} I4 {
    F1(F3(N"Aktueller Kontostand von {}: {}", M3(konto, N"inhaber"), M3(konto, N"saldo")))
} I3 {
    F1(N"Transaktion 1 abgeschlossen.")
}

# Fehlerfall: Ueberziehung sauber abfangen
I1 {
    M5(konto, N"abheben", 500)
} I2(N"ValueError", N"err") {
    F1(F3(N"Abgefangener Fehler: {}", err))
} I3 {
    F1(N"Transaktion 2 abgeschlossen.")
}
