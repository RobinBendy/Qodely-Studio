# Beispiel 01: Hallo Welt, Variablen und Textformatierung
# Demonstriert N"..."-Literale, Variablen (B1), String-Methoden (B10) und Ausgabe (F1/F3)

B1(N"name", N"Qodely-Cheap")
B1(N"version", N"0.1.0")
B1(N"begruessung", F3(N"Hallo Welt aus {} (Version {})!", name, version))

F1(begruessung)
F1(N"Grossgeschrieben:", B10(name))
