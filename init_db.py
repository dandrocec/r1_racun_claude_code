import sqlite3
import os
from werkzeug.security import generate_password_hash

DB_PATH = os.environ.get('DB_PATH', os.path.join(os.path.dirname(__file__), 'racun.db'))

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    with open(os.path.join(os.path.dirname(__file__), 'schema.sql'), 'r', encoding='utf-8') as f:
        conn.executescript(f.read())

    # Testni podaci - Jedinice mjere
    conn.executemany("INSERT OR IGNORE INTO jedinica_mjere (id_jedinice_mjere, naziv_jedinice_mjere) VALUES (?, ?)", [
        (1, 'komad'),
        (2, 'kilogram'),
        (3, 'litra'),
        (4, 'metar'),
        (5, 'sat'),
    ])

    # Testni podaci - Kupci
    conn.executemany("INSERT OR IGNORE INTO kupac (id_kupca, naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES (?, ?, ?, ?, ?)", [
        (1, 'Tehnomedia d.o.o.', 'Ilica 10, Zagreb', '01 234 5678', 'HR1210010051863000160'),
        (2, 'Gradnja Plus d.d.', 'Vukovarska 50, Split', '021 345 6789', 'HR6823400091110547672'),
        (3, 'Eko Vrt j.d.o.o.', 'Kapucinska 12, Osijek', '031 456 7890', 'HR3324840081105681243'),
        (4, 'Auto Servis Krešo', 'Varaždinska 3, Varaždin', '042 567 8901', 'HR7625000091101234567'),
        (5, 'Restoran Dubrovnik', 'Stradun 1, Dubrovnik', '020 678 9012', 'HR9124840081234567890'),
    ])

    # Testni podaci - Zaposlenici
    conn.executemany("INSERT OR IGNORE INTO zaposlenik (id_zaposlenika, ime_i_prezime, kontakt_telefon) VALUES (?, ?, ?)", [
        (1, 'Ana Horvat', '091 111 2233'),
        (2, 'Marko Kovačević', '092 222 3344'),
        (3, 'Petra Novak', '098 333 4455'),
        (4, 'Ivan Babić', '099 444 5566'),
    ])

    # Testni podaci - Artikli
    conn.executemany("INSERT OR IGNORE INTO artikl (id_artikla, naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere) VALUES (?, ?, ?, ?, ?)", [
        (1, 'Laptop Dell Inspiron', 'Elektronika', 4999.00, 1),
        (2, 'Miš bežični Logitech', 'Elektronika', 149.00, 1),
        (3, 'Papir A4 500 listova', 'Uredski materijal', 29.50, 1),
        (4, 'Cementni mort', 'Građevinski materijal', 18.00, 2),
        (5, 'Motorno ulje 5W-40', 'Automobilski dijelovi', 85.00, 3),
        (6, 'Bakrena cijev 22mm', 'Instalacijski materijal', 45.00, 4),
        (7, 'Servisni sat tehničara', 'Usluga', 250.00, 5),
        (8, 'Monitor 24" Full HD', 'Elektronika', 1899.00, 1),
    ])

    # Testni podaci - R1 Računi
    conn.executemany("INSERT OR IGNORE INTO r1_racun (id_racuna, datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?, ?)", [
        (1, '2026-05-01', 1, 1),
        (2, '2026-05-10', 2, 2),
        (3, '2026-05-15', 3, 1),
        (4, '2026-05-20', 4, 3),
        (5, '2026-06-01', 5, 4),
        (6, '2026-06-05', 1, 2),
    ])

    # Testni podaci - Stavke računa
    conn.executemany("INSERT OR IGNORE INTO stavka_racuna (id_stavke, id_racuna, id_artikla, kolicina) VALUES (?, ?, ?, ?)", [
        (1, 1, 1, 2),
        (2, 1, 2, 3),
        (3, 1, 3, 10),
        (4, 2, 4, 50),
        (5, 2, 6, 20),
        (6, 3, 3, 5),
        (7, 3, 7, 8),
        (8, 4, 5, 4),
        (9, 4, 7, 2),
        (10, 5, 1, 1),
        (11, 5, 8, 2),
        (12, 6, 2, 5),
        (13, 6, 3, 20),
    ])

    # Testni korisnici
    conn.executemany(
        "INSERT OR IGNORE INTO korisnik (id_korisnika, korisnicko_ime, lozinka_hash, uloga, id_zaposlenika) VALUES (?, ?, ?, ?, ?)",
        [
            (1, 'admin',           generate_password_hash('admin123'),   'admin',    None),
            (2, 'ana.horvat',      generate_password_hash('lozinka123'), 'korisnik', 1),
            (3, 'marko.kovacevic', generate_password_hash('lozinka123'), 'korisnik', 2),
            (4, 'petra.novak',     generate_password_hash('lozinka123'), 'korisnik', 3),
            (5, 'ivan.babic',      generate_password_hash('lozinka123'), 'korisnik', 4),
        ]
    )

    conn.commit()
    conn.close()
    print("Baza podataka uspješno inicijalizirana.")


def migrate_db():
    """Dodaje nove tablice i default admina u postojeću bazu."""
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS korisnik (
            id_korisnika INTEGER PRIMARY KEY AUTOINCREMENT,
            korisnicko_ime TEXT NOT NULL UNIQUE,
            lozinka_hash TEXT NOT NULL,
            uloga TEXT NOT NULL DEFAULT 'korisnik',
            id_zaposlenika INTEGER,
            aktivan INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (id_zaposlenika) REFERENCES zaposlenik(id_zaposlenika)
        )
    """)
    # Dodaje storno stupce ako ne postoje
    existing = {r[1] for r in conn.execute("PRAGMA table_info(r1_racun)").fetchall()}
    if 'storniran' not in existing:
        conn.execute("ALTER TABLE r1_racun ADD COLUMN storniran INTEGER NOT NULL DEFAULT 0")
    if 'datum_storna' not in existing:
        conn.execute("ALTER TABLE r1_racun ADD COLUMN datum_storna TEXT")
    if 'razlog_storna' not in existing:
        conn.execute("ALTER TABLE r1_racun ADD COLUMN razlog_storna TEXT")

    if conn.execute("SELECT COUNT(*) FROM korisnik").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO korisnik (korisnicko_ime, lozinka_hash, uloga) VALUES (?, ?, ?)",
            ('admin', generate_password_hash('admin123'), 'admin')
        )
    conn.commit()
    conn.close()


if __name__ == '__main__':
    init_db()
