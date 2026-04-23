-- Baza podataka: R1 Račun sustav

CREATE TABLE IF NOT EXISTS jedinica_mjere (
    id_jedinice_mjere INTEGER PRIMARY KEY AUTOINCREMENT,
    naziv_jedinice_mjere TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS kupac (
    id_kupca INTEGER PRIMARY KEY AUTOINCREMENT,
    naziv TEXT NOT NULL,
    adresa TEXT,
    broj_telefona TEXT,
    broj_ziro_racuna TEXT
);

CREATE TABLE IF NOT EXISTS zaposlenik (
    id_zaposlenika INTEGER PRIMARY KEY AUTOINCREMENT,
    ime_i_prezime TEXT NOT NULL,
    kontakt_telefon TEXT
);

CREATE TABLE IF NOT EXISTS artikl (
    id_artikla INTEGER PRIMARY KEY AUTOINCREMENT,
    naziv TEXT NOT NULL,
    vrsta_artikla TEXT,
    jedinicna_cijena REAL NOT NULL,
    id_jedinice_mjere INTEGER NOT NULL,
    FOREIGN KEY (id_jedinice_mjere) REFERENCES jedinica_mjere(id_jedinice_mjere)
);

CREATE TABLE IF NOT EXISTS r1_racun (
    id_racuna INTEGER PRIMARY KEY AUTOINCREMENT,
    datum_dospijeca DATE NOT NULL,
    id_kupca INTEGER NOT NULL,
    id_zaposlenika INTEGER NOT NULL,
    storniran INTEGER NOT NULL DEFAULT 0,
    datum_storna TEXT,
    razlog_storna TEXT,
    FOREIGN KEY (id_kupca) REFERENCES kupac(id_kupca),
    FOREIGN KEY (id_zaposlenika) REFERENCES zaposlenik(id_zaposlenika)
);

CREATE TABLE IF NOT EXISTS stavka_racuna (
    id_stavke INTEGER PRIMARY KEY AUTOINCREMENT,
    id_racuna INTEGER NOT NULL,
    id_artikla INTEGER NOT NULL,
    kolicina REAL NOT NULL,
    FOREIGN KEY (id_racuna) REFERENCES r1_racun(id_racuna),
    FOREIGN KEY (id_artikla) REFERENCES artikl(id_artikla)
);

CREATE TABLE IF NOT EXISTS korisnik (
    id_korisnika INTEGER PRIMARY KEY AUTOINCREMENT,
    korisnicko_ime TEXT NOT NULL UNIQUE,
    lozinka_hash TEXT NOT NULL,
    uloga TEXT NOT NULL DEFAULT 'korisnik',
    id_zaposlenika INTEGER,
    aktivan INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (id_zaposlenika) REFERENCES zaposlenik(id_zaposlenika)
);
