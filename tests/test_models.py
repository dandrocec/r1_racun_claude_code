"""
test_models.py — Direktno testiranje baze podataka:
  - Kreiranje svakog entiteta
  - Provjera FK relacija i integriteta
  - Izracun ukupnog iznosa racuna
  - Generiranje / jedinstvenost broja racuna
"""
import pytest
import sqlite3
from tests.conftest import seed_ids


# ══════════════════════════════════════════════════════════════════════════════
# Kreiranje entiteta
# ══════════════════════════════════════════════════════════════════════════════

class TestKreiranjeEntiteta:

    def test_kreiranje_jedinice_mjere(self, db):
        db.execute("INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES (?)", ('tona',))
        db.commit()
        row = db.execute("SELECT * FROM jedinica_mjere WHERE naziv_jedinice_mjere = 'tona'").fetchone()
        assert row is not None
        assert row['naziv_jedinice_mjere'] == 'tona'

    def test_kreiranje_kupca_sva_polja(self, db):
        db.execute(
            "INSERT INTO kupac (naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES (?, ?, ?, ?)",
            ('Test d.o.o.', 'Testna 1, Sarajevo', '061 100 200', 'BA3912003920392039')
        )
        db.commit()
        row = db.execute("SELECT * FROM kupac WHERE naziv = 'Test d.o.o.'").fetchone()
        assert row['adresa'] == 'Testna 1, Sarajevo'
        assert row['broj_telefona'] == '061 100 200'
        assert row['broj_ziro_racuna'] == 'BA3912003920392039'

    def test_kreiranje_kupca_samo_naziv(self, db):
        db.execute("INSERT INTO kupac (naziv) VALUES (?)", ('Minimalni kupac',))
        db.commit()
        row = db.execute("SELECT * FROM kupac WHERE naziv = 'Minimalni kupac'").fetchone()
        assert row is not None
        assert row['adresa'] is None

    def test_kreiranje_zaposlenika(self, db):
        db.execute(
            "INSERT INTO zaposlenik (ime_i_prezime, kontakt_telefon) VALUES (?, ?)",
            ('Testica Testovic', '063 500 600')
        )
        db.commit()
        row = db.execute("SELECT * FROM zaposlenik WHERE ime_i_prezime = 'Testica Testovic'").fetchone()
        assert row is not None
        assert row['kontakt_telefon'] == '063 500 600'

    def test_kreiranje_artikla_s_jedinicom(self, db):
        ids = seed_ids(db)
        db.execute(
            "INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere) VALUES (?, ?, ?, ?)",
            ('Novi artikl', 'Elektronika', 249.99, ids['jedinica_id'])
        )
        db.commit()
        row = db.execute("SELECT * FROM artikl WHERE naziv = 'Novi artikl'").fetchone()
        assert row['jedinicna_cijena'] == 249.99
        assert row['id_jedinice_mjere'] == ids['jedinica_id']

    def test_kreiranje_racuna(self, db):
        ids = seed_ids(db)
        db.execute(
            "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
            ('2026-08-01', ids['kupac_id'], ids['zaposlenik_id'])
        )
        db.commit()
        row = db.execute("SELECT * FROM r1_racun WHERE datum_dospijeca = '2026-08-01'").fetchone()
        assert row is not None
        assert row['storniran'] == 0
        assert row['datum_storna'] is None
        assert row['razlog_storna'] is None

    def test_kreiranje_stavke_racuna(self, db):
        ids = seed_ids(db)
        db.execute(
            "INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (?, ?, ?)",
            (ids['racun_id'], ids['artikl_id'], 7.5)
        )
        db.commit()
        row = db.execute(
            "SELECT * FROM stavka_racuna WHERE id_racuna = ? AND kolicina = 7.5",
            (ids['racun_id'],)
        ).fetchone()
        assert row is not None
        assert row['kolicina'] == 7.5

    def test_seed_podaci_postoje(self, db):
        assert db.execute("SELECT COUNT(*) FROM kupac").fetchone()[0] >= 5
        assert db.execute("SELECT COUNT(*) FROM zaposlenik").fetchone()[0] >= 4
        assert db.execute("SELECT COUNT(*) FROM artikl").fetchone()[0] >= 8
        assert db.execute("SELECT COUNT(*) FROM r1_racun").fetchone()[0] >= 6
        assert db.execute("SELECT COUNT(*) FROM stavka_racuna").fetchone()[0] >= 10


# ══════════════════════════════════════════════════════════════════════════════
# FK relacije i integritet
# ══════════════════════════════════════════════════════════════════════════════

class TestFKRelacije:

    def test_artikl_zahtijeva_postojecu_jedinicu(self, db):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO artikl (naziv, jedinicna_cijena, id_jedinice_mjere) VALUES (?, ?, ?)",
                ('Nevaljan', 10.0, 99999)
            )
            db.commit()

    def test_racun_zahtijeva_postojeceg_kupca(self, db):
        ids = seed_ids(db)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
                ('2026-09-01', 99999, ids['zaposlenik_id'])
            )
            db.commit()

    def test_racun_zahtijeva_postojeceg_zaposlenika(self, db):
        ids = seed_ids(db)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
                ('2026-09-01', ids['kupac_id'], 99999)
            )
            db.commit()

    def test_stavka_zahtijeva_postojeci_racun(self, db):
        ids = seed_ids(db)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (?, ?, ?)",
                (99999, ids['artikl_id'], 1.0)
            )
            db.commit()

    def test_stavka_zahtijeva_postojeci_artikl(self, db):
        ids = seed_ids(db)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (?, ?, ?)",
                (ids['racun_id'], 99999, 1.0)
            )
            db.commit()

    def test_join_racun_kupac_zaposlenik(self, db):
        row = db.execute("""
            SELECT r.id_racuna, k.naziv AS kupac, z.ime_i_prezime AS zaposlenik
            FROM r1_racun r
            JOIN kupac k ON r.id_kupca = k.id_kupca
            JOIN zaposlenik z ON r.id_zaposlenika = z.id_zaposlenika
            LIMIT 1
        """).fetchone()
        assert row is not None
        assert row['kupac'] is not None
        assert row['zaposlenik'] is not None

    def test_join_stavka_artikl_jedinica(self, db):
        row = db.execute("""
            SELECT s.kolicina, a.naziv AS artikl, j.naziv_jedinice_mjere
            FROM stavka_racuna s
            JOIN artikl a ON s.id_artikla = a.id_artikla
            JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
            LIMIT 1
        """).fetchone()
        assert row is not None
        assert row['artikl'] is not None

    def test_ne_moze_obrisati_kupca_s_racunima(self, db):
        ids = seed_ids(db)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM kupac WHERE id_kupca = ?", (ids['kupac_id'],))
            db.commit()


# ══════════════════════════════════════════════════════════════════════════════
# Izracun ukupnog iznosa racuna
# ══════════════════════════════════════════════════════════════════════════════

class TestUkupniIznos:

    def test_iznos_jedne_stavke(self, db):
        row = db.execute("""
            SELECT s.kolicina, a.jedinicna_cijena,
                   ROUND(s.kolicina * a.jedinicna_cijena, 2) AS iznos
            FROM stavka_racuna s
            JOIN artikl a ON s.id_artikla = a.id_artikla
            LIMIT 1
        """).fetchone()
        assert row['iznos'] == round(row['kolicina'] * row['jedinicna_cijena'], 2)

    def test_ukupni_iznos_racuna_pozitivan(self, db):
        ids = seed_ids(db)
        ukupno = db.execute("""
            SELECT COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
            FROM stavka_racuna s
            JOIN artikl a ON s.id_artikla = a.id_artikla
            WHERE s.id_racuna = ?
        """, (ids['racun_id'],)).fetchone()['ukupno']
        assert ukupno > 0

    def test_racun_bez_stavki_ima_iznos_nula(self, db):
        ids = seed_ids(db)
        db.execute(
            "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
            ('2026-12-01', ids['kupac_id'], ids['zaposlenik_id'])
        )
        db.commit()
        id_praznog = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        ukupno = db.execute("""
            SELECT COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
            FROM stavka_racuna s
            JOIN artikl a ON s.id_artikla = a.id_artikla
            WHERE s.id_racuna = ?
        """, (id_praznog,)).fetchone()['ukupno']
        assert ukupno == 0.0

    def test_ukupni_iznos_vise_stavki(self, db):
        ids = seed_ids(db)
        artikli = db.execute(
            "SELECT id_artikla, jedinicna_cijena FROM artikl LIMIT 2"
        ).fetchall()
        assert len(artikli) >= 2

        db.execute(
            "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
            ('2026-11-01', ids['kupac_id'], ids['zaposlenik_id'])
        )
        db.commit()
        id_r = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        kol1, kol2 = 3.0, 5.0
        db.execute(
            "INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (?, ?, ?)",
            (id_r, artikli[0]['id_artikla'], kol1)
        )
        db.execute(
            "INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (?, ?, ?)",
            (id_r, artikli[1]['id_artikla'], kol2)
        )
        db.commit()

        ocekivano = round(
            kol1 * artikli[0]['jedinicna_cijena'] +
            kol2 * artikli[1]['jedinicna_cijena'], 2
        )
        stvarno = db.execute("""
            SELECT ROUND(SUM(s.kolicina * a.jedinicna_cijena), 2) AS ukupno
            FROM stavka_racuna s JOIN artikl a ON s.id_artikla = a.id_artikla
            WHERE s.id_racuna = ?
        """, (id_r,)).fetchone()['ukupno']
        assert stvarno == ocekivano

    def test_ukupni_iznos_svih_racuna(self, db):
        ukupno = db.execute("""
            SELECT COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
            FROM stavka_racuna s JOIN artikl a ON s.id_artikla = a.id_artikla
        """).fetchone()['ukupno']
        assert ukupno > 0


# ══════════════════════════════════════════════════════════════════════════════
# Generiranje broja racuna
# ══════════════════════════════════════════════════════════════════════════════

class TestBrojRacuna:

    def test_autoincrement_je_rastuci(self, db):
        ids = seed_ids(db)
        db.execute(
            "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
            ('2026-07-01', ids['kupac_id'], ids['zaposlenik_id'])
        )
        db.commit()
        id1 = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        db.execute(
            "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
            ('2026-07-02', ids['kupac_id'], ids['zaposlenik_id'])
        )
        db.commit()
        id2 = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        assert id2 == id1 + 1

    def test_id_racuna_jedinstven(self, db):
        ids = [r['id_racuna'] for r in db.execute("SELECT id_racuna FROM r1_racun").fetchall()]
        assert len(ids) == len(set(ids))

    def test_id_racuna_je_primarni_kljuc(self, db):
        ids = seed_ids(db)
        with pytest.raises(sqlite3.IntegrityError):
            existing_id = db.execute("SELECT id_racuna FROM r1_racun LIMIT 1").fetchone()['id_racuna']
            db.execute(
                "INSERT INTO r1_racun (id_racuna, datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?, ?)",
                (existing_id, '2026-10-01', ids['kupac_id'], ids['zaposlenik_id'])
            )
            db.commit()

    def test_storno_polja_defaultno_prazna(self, db):
        ids = seed_ids(db)
        db.execute(
            "INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
            ('2026-09-15', ids['kupac_id'], ids['zaposlenik_id'])
        )
        db.commit()
        id_r = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        row = db.execute("SELECT storniran, datum_storna, razlog_storna FROM r1_racun WHERE id_racuna = ?", (id_r,)).fetchone()
        assert row['storniran'] == 0
        assert row['datum_storna'] is None
        assert row['razlog_storna'] is None

    def test_storniranje_racuna(self, db):
        ids = seed_ids(db)
        db.execute(
            "UPDATE r1_racun SET storniran=1, datum_storna=?, razlog_storna=? WHERE id_racuna=?",
            ('2026-04-21', 'Test razlog storna', ids['racun_id'])
        )
        db.commit()
        row = db.execute("SELECT * FROM r1_racun WHERE id_racuna = ?", (ids['racun_id'],)).fetchone()
        assert row['storniran'] == 1
        assert row['datum_storna'] == '2026-04-21'
        assert row['razlog_storna'] == 'Test razlog storna'
