"""
test_routes.py — HTTP testovi svih ruta:
  - CRUD za svaki entitet
  - Dodavanje stavki na racun
  - Kaskadna zastita (FK brisanje)
  - Autentifikacija i autorizacija
  - Storno racuna
  - REST API endpointi
"""
import json
import pytest
from tests.conftest import seed_ids


# ══════════════════════════════════════════════════════════════════════════════
# Autentifikacija
# ══════════════════════════════════════════════════════════════════════════════

class TestAutentifikacija:

    def test_anonimni_pristup_preusmjerava_na_login(self, anon_client):
        r = anon_client.get('/')
        assert r.status_code == 302
        assert '/login' in r.headers['Location']

    def test_login_stranica_dostupna_bez_prijave(self, anon_client):
        r = anon_client.get('/login')
        assert r.status_code == 200

    def test_uspjesna_prijava(self, anon_client):
        r = anon_client.post('/login', data={
            'korisnicko_ime': 'admin',
            'lozinka': 'admin123',
            'next': '/'
        })
        assert r.status_code == 302

    def test_pogresna_lozinka_ostaje_na_loginu(self, anon_client):
        r = anon_client.post('/login', data={
            'korisnicko_ime': 'admin',
            'lozinka': 'pogresna',
            'next': ''
        })
        assert r.status_code == 200
        assert b'Pogre' in r.data or b'pogre' in r.data

    def test_odjava_preusmjerava_na_login(self, client):
        r = client.get('/logout')
        assert r.status_code == 302
        assert '/login' in r.headers['Location']

    def test_admin_stranica_blokirana_za_obicnog_korisnika(self, client_korisnik):
        r = client_korisnik.get('/admin/korisnici')
        assert r.status_code == 302

    def test_admin_stranica_dostupna_adminu(self, client):
        r = client.get('/admin/korisnici')
        assert r.status_code == 200

    def test_api_bez_prijave_vraca_401(self, anon_client):
        r = anon_client.get('/api/statistike')
        assert r.status_code == 401
        data = json.loads(r.data)
        assert 'greska' in data


# ══════════════════════════════════════════════════════════════════════════════
# CRUD — Jedinice mjere
# ══════════════════════════════════════════════════════════════════════════════

class TestJediniceRoutes:

    def test_lista_jedinica(self, client):
        r = client.get('/jedinice')
        assert r.status_code == 200
        assert 'komad'.encode() in r.data

    def test_forma_nova_jedinica(self, client):
        r = client.get('/jedinice/nova')
        assert r.status_code == 200

    def test_dodavanje_jedinice(self, client, db):
        r = client.post('/jedinice/nova', data={'naziv_jedinice_mjere': 'decilitar'})
        assert r.status_code == 302
        row = db.execute("SELECT * FROM jedinica_mjere WHERE naziv_jedinice_mjere = 'decilitar'").fetchone()
        assert row is not None

    def test_dodavanje_jedinice_bez_naziva_ostaje_na_formi(self, client):
        r = client.post('/jedinice/nova', data={'naziv_jedinice_mjere': ''})
        assert r.status_code == 200

    def test_uređivanje_jedinice(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/jedinice/{ids["jedinica_id"]}/uredi',
                        data={'naziv_jedinice_mjere': 'IZMIJENJENO'})
        assert r.status_code == 302
        row = db.execute("SELECT naziv_jedinice_mjere FROM jedinica_mjere WHERE id_jedinice_mjere = ?",
                         (ids['jedinica_id'],)).fetchone()
        assert row['naziv_jedinice_mjere'] == 'IZMIJENJENO'

    def test_brisanje_slobodne_jedinice(self, client, db):
        db.execute("INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES ('slobodna')")
        db.commit()
        id_sl = db.execute("SELECT id_jedinice_mjere FROM jedinica_mjere WHERE naziv_jedinice_mjere = 'slobodna'").fetchone()['id_jedinice_mjere']
        r = client.post(f'/jedinice/{id_sl}/obrisi')
        assert r.status_code == 302
        row = db.execute("SELECT * FROM jedinica_mjere WHERE id_jedinice_mjere = ?", (id_sl,)).fetchone()
        assert row is None

    def test_brisanje_jedinice_u_upotrebi_ne_uspijeva(self, client, db):
        ids = seed_ids(db)
        client.post(f'/jedinice/{ids["jedinica_id"]}/obrisi')
        row = db.execute("SELECT * FROM jedinica_mjere WHERE id_jedinice_mjere = ?",
                         (ids['jedinica_id'],)).fetchone()
        assert row is not None  # Jedinica i dalje postoji


# ══════════════════════════════════════════════════════════════════════════════
# CRUD — Kupci
# ══════════════════════════════════════════════════════════════════════════════

class TestKupciRoutes:

    def test_lista_kupaca(self, client):
        r = client.get('/kupci')
        assert r.status_code == 200

    def test_dodavanje_kupca(self, client, db):
        r = client.post('/kupci/novi', data={
            'naziv': 'Novi Kupac d.o.o.',
            'adresa': 'Nova ulica 5',
            'broj_telefona': '061 999 888',
            'broj_ziro_racuna': 'BA123456'
        })
        assert r.status_code == 302
        row = db.execute("SELECT * FROM kupac WHERE naziv = 'Novi Kupac d.o.o.'").fetchone()
        assert row is not None
        assert row['adresa'] == 'Nova ulica 5'

    def test_dodavanje_kupca_bez_naziva_ostaje_na_formi(self, client):
        r = client.post('/kupci/novi', data={
            'naziv': '', 'adresa': '', 'broj_telefona': '', 'broj_ziro_racuna': ''
        })
        assert r.status_code == 200

    def test_uredivanje_kupca(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/kupci/{ids["kupac_id"]}/uredi', data={
            'naziv': 'Izmijenjeni Kupac',
            'adresa': 'Izmijenjenja adresa',
            'broj_telefona': '062 111 111',
            'broj_ziro_racuna': 'BA999'
        })
        assert r.status_code == 302
        row = db.execute("SELECT naziv FROM kupac WHERE id_kupca = ?", (ids['kupac_id'],)).fetchone()
        assert row['naziv'] == 'Izmijenjeni Kupac'

    def test_brisanje_kupca_bez_racuna(self, client, db):
        db.execute("INSERT INTO kupac (naziv) VALUES ('Kupac za brisanje')")
        db.commit()
        id_k = db.execute("SELECT id_kupca FROM kupac WHERE naziv = 'Kupac za brisanje'").fetchone()['id_kupca']
        r = client.post(f'/kupci/{id_k}/obrisi')
        assert r.status_code == 302
        assert db.execute("SELECT * FROM kupac WHERE id_kupca = ?", (id_k,)).fetchone() is None

    def test_kaskadna_zastita_brisanja_kupca_s_racunima(self, client, db):
        """Kupac koji ima racune ne smije se moci obrisati."""
        ids = seed_ids(db)
        # Provjeri da kupac ima racune
        br_racuna = db.execute(
            "SELECT COUNT(*) FROM r1_racun WHERE id_kupca = ?", (ids['kupac_id'],)
        ).fetchone()[0]
        assert br_racuna > 0

        client.post(f'/kupci/{ids["kupac_id"]}/obrisi')

        # Kupac mora i dalje postojati
        assert db.execute(
            "SELECT * FROM kupac WHERE id_kupca = ?", (ids['kupac_id'],)
        ).fetchone() is not None


# ══════════════════════════════════════════════════════════════════════════════
# CRUD — Zaposlenici
# ══════════════════════════════════════════════════════════════════════════════

class TestZaposleniciRoutes:

    def test_lista_zaposlenika(self, client):
        r = client.get('/zaposlenici')
        assert r.status_code == 200

    def test_dodavanje_zaposlenika(self, client, db):
        r = client.post('/zaposlenici/novi', data={
            'ime_i_prezime': 'Novi Zaposlenik',
            'kontakt_telefon': '063 700 800'
        })
        assert r.status_code == 302
        row = db.execute("SELECT * FROM zaposlenik WHERE ime_i_prezime = 'Novi Zaposlenik'").fetchone()
        assert row is not None

    def test_uredivanje_zaposlenika(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/zaposlenici/{ids["zaposlenik_id"]}/uredi', data={
            'ime_i_prezime': 'Izmijenjeni Zaposlenik',
            'kontakt_telefon': '065 000 111'
        })
        assert r.status_code == 302
        row = db.execute("SELECT ime_i_prezime FROM zaposlenik WHERE id_zaposlenika = ?",
                         (ids['zaposlenik_id'],)).fetchone()
        assert row['ime_i_prezime'] == 'Izmijenjeni Zaposlenik'

    def test_brisanje_zaposlenika_bez_racuna(self, client, db):
        db.execute("INSERT INTO zaposlenik (ime_i_prezime) VALUES ('Slobodni Zaposlenik')")
        db.commit()
        id_z = db.execute("SELECT id_zaposlenika FROM zaposlenik WHERE ime_i_prezime = 'Slobodni Zaposlenik'").fetchone()['id_zaposlenika']
        client.post(f'/zaposlenici/{id_z}/obrisi')
        assert db.execute("SELECT * FROM zaposlenik WHERE id_zaposlenika = ?", (id_z,)).fetchone() is None

    def test_kaskadna_zastita_zaposlenika_s_racunima(self, client, db):
        ids = seed_ids(db)
        client.post(f'/zaposlenici/{ids["zaposlenik_id"]}/obrisi')
        assert db.execute(
            "SELECT * FROM zaposlenik WHERE id_zaposlenika = ?", (ids['zaposlenik_id'],)
        ).fetchone() is not None


# ══════════════════════════════════════════════════════════════════════════════
# CRUD — Artikli
# ══════════════════════════════════════════════════════════════════════════════

class TestArtikliRoutes:

    def test_lista_artikala(self, client):
        r = client.get('/artikli')
        assert r.status_code == 200

    def test_dodavanje_artikla(self, client, db):
        ids = seed_ids(db)
        r = client.post('/artikli/novi', data={
            'naziv': 'Test Artikl',
            'vrsta_artikla': 'Elektronika',
            'jedinicna_cijena': '149.99',
            'id_jedinice_mjere': str(ids['jedinica_id'])
        })
        assert r.status_code == 302
        row = db.execute("SELECT * FROM artikl WHERE naziv = 'Test Artikl'").fetchone()
        assert row is not None
        assert row['jedinicna_cijena'] == 149.99

    def test_dodavanje_artikla_bez_obaveznih_polja(self, client, db):
        ids = seed_ids(db)
        r = client.post('/artikli/novi', data={
            'naziv': '',
            'vrsta_artikla': '',
            'jedinicna_cijena': '',
            'id_jedinice_mjere': str(ids['jedinica_id'])
        })
        assert r.status_code == 200

    def test_uredivanje_artikla(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/artikli/{ids["artikl_id"]}/uredi', data={
            'naziv': 'Uredeni Artikl',
            'vrsta_artikla': 'Nova vrsta',
            'jedinicna_cijena': '999.00',
            'id_jedinice_mjere': str(ids['jedinica_id'])
        })
        assert r.status_code == 302
        row = db.execute("SELECT naziv, jedinicna_cijena FROM artikl WHERE id_artikla = ?",
                         (ids['artikl_id'],)).fetchone()
        assert row['naziv'] == 'Uredeni Artikl'
        assert row['jedinicna_cijena'] == 999.0

    def test_brisanje_artikla_bez_stavki(self, client, db):
        ids = seed_ids(db)
        db.execute(
            "INSERT INTO artikl (naziv, jedinicna_cijena, id_jedinice_mjere) VALUES (?, ?, ?)",
            ('Artikl za brisanje', 1.0, ids['jedinica_id'])
        )
        db.commit()
        id_a = db.execute("SELECT id_artikla FROM artikl WHERE naziv = 'Artikl za brisanje'").fetchone()['id_artikla']
        client.post(f'/artikli/{id_a}/obrisi')
        assert db.execute("SELECT * FROM artikl WHERE id_artikla = ?", (id_a,)).fetchone() is None

    def test_kaskadna_zastita_artikla_u_stavkama(self, client, db):
        ids = seed_ids(db)
        br_stavki = db.execute(
            "SELECT COUNT(*) FROM stavka_racuna WHERE id_artikla = ?", (ids['artikl_id'],)
        ).fetchone()[0]
        assert br_stavki > 0
        client.post(f'/artikli/{ids["artikl_id"]}/obrisi')
        assert db.execute(
            "SELECT * FROM artikl WHERE id_artikla = ?", (ids['artikl_id'],)
        ).fetchone() is not None


# ══════════════════════════════════════════════════════════════════════════════
# CRUD — Racuni i stavke
# ══════════════════════════════════════════════════════════════════════════════

class TestRacuniRoutes:

    def test_lista_racuna(self, client):
        r = client.get('/racuni')
        assert r.status_code == 200

    def test_lista_racuna_filter_od(self, client):
        r = client.get('/racuni?datum_od=2026-05-01')
        assert r.status_code == 200

    def test_lista_racuna_filter_period(self, client):
        r = client.get('/racuni?datum_od=2026-05-01&datum_do=2026-05-31')
        assert r.status_code == 200

    def test_detalj_racuna(self, client, db):
        ids = seed_ids(db)
        r = client.get(f'/racuni/{ids["racun_id"]}')
        assert r.status_code == 200

    def test_detalj_nepostojeci_racun(self, client):
        r = client.get('/racuni/99999', follow_redirects=True)
        assert r.status_code == 200

    def test_dodavanje_racuna(self, client, db):
        ids = seed_ids(db)
        r = client.post('/racuni/novi', data={
            'datum_dospijeca': '2026-09-01',
            'id_kupca': str(ids['kupac_id']),
            'id_zaposlenika': str(ids['zaposlenik_id'])
        })
        assert r.status_code == 302
        row = db.execute("SELECT * FROM r1_racun WHERE datum_dospijeca = '2026-09-01'").fetchone()
        assert row is not None

    def test_dodavanje_racuna_bez_obaveznih_polja(self, client, db):
        ids = seed_ids(db)
        r = client.post('/racuni/novi', data={
            'datum_dospijeca': '',
            'id_kupca': str(ids['kupac_id']),
            'id_zaposlenika': str(ids['zaposlenik_id'])
        })
        assert r.status_code == 200

    def test_uredivanje_racuna(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/racuni/{ids["racun_id"]}/uredi', data={
            'datum_dospijeca': '2026-10-10',
            'id_kupca': str(ids['kupac_id']),
            'id_zaposlenika': str(ids['zaposlenik_id'])
        })
        assert r.status_code == 302
        row = db.execute("SELECT datum_dospijeca FROM r1_racun WHERE id_racuna = ?",
                         (ids['racun_id'],)).fetchone()
        assert row['datum_dospijeca'] == '2026-10-10'

    def test_brisanje_racuna_brise_i_stavke(self, client, db):
        ids = seed_ids(db)
        br_stavki = db.execute(
            "SELECT COUNT(*) FROM stavka_racuna WHERE id_racuna = ?", (ids['racun_id'],)
        ).fetchone()[0]
        assert br_stavki > 0

        client.post(f'/racuni/{ids["racun_id"]}/obrisi')

        assert db.execute("SELECT * FROM r1_racun WHERE id_racuna = ?",
                          (ids['racun_id'],)).fetchone() is None
        assert db.execute("SELECT COUNT(*) FROM stavka_racuna WHERE id_racuna = ?",
                          (ids['racun_id'],)).fetchone()[0] == 0

    def test_excel_export_svi_racuni(self, client):
        r = client.get('/racuni/export-excel')
        assert r.status_code == 200
        assert 'spreadsheetml' in r.content_type
        assert r.data[:4] == b'PK\x03\x04'  # ZIP/XLSX magic bytes

    def test_excel_export_s_filterom(self, client):
        r = client.get('/racuni/export-excel?datum_od=2026-05-01&datum_do=2026-05-31')
        assert r.status_code == 200
        assert 'spreadsheetml' in r.content_type
        assert 'racuni_2026-05-01_2026-05-31.xlsx' in r.headers['Content-Disposition']


class TestStavkeRoutes:

    def test_dodavanje_stavke_na_racun(self, client, db):
        ids = seed_ids(db)
        pocetni_br = db.execute(
            "SELECT COUNT(*) FROM stavka_racuna WHERE id_racuna = ?", (ids['racun_id'],)
        ).fetchone()[0]

        r = client.post(f'/racuni/{ids["racun_id"]}/stavke/nova', data={
            'id_artikla': str(ids['artikl_id']),
            'kolicina': '4.0'
        })
        assert r.status_code == 302
        novi_br = db.execute(
            "SELECT COUNT(*) FROM stavka_racuna WHERE id_racuna = ?", (ids['racun_id'],)
        ).fetchone()[0]
        assert novi_br == pocetni_br + 1

    def test_uredivanje_stavke(self, client, db):
        ids = seed_ids(db)
        r = client.post(
            f'/racuni/{ids["racun_id"]}/stavke/{ids["stavka_id"]}/uredi',
            data={'id_artikla': str(ids['artikl_id']), 'kolicina': '99.0'}
        )
        assert r.status_code == 302
        row = db.execute("SELECT kolicina FROM stavka_racuna WHERE id_stavke = ?",
                         (ids['stavka_id'],)).fetchone()
        assert row['kolicina'] == 99.0

    def test_brisanje_stavke(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/racuni/{ids["racun_id"]}/stavke/{ids["stavka_id"]}/obrisi')
        assert r.status_code == 302
        assert db.execute(
            "SELECT * FROM stavka_racuna WHERE id_stavke = ?", (ids['stavka_id'],)
        ).fetchone() is None


# ══════════════════════════════════════════════════════════════════════════════
# Storno racuna
# ══════════════════════════════════════════════════════════════════════════════

class TestStornoRoutes:

    def test_storno_forma_dostupna(self, client, db):
        ids = seed_ids(db)
        r = client.get(f'/racuni/{ids["racun_id"]}/storno')
        assert r.status_code == 200

    def test_storniranje_racuna(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/racuni/{ids["racun_id"]}/storno', data={
            'datum_storna': '2026-04-21',
            'razlog_storna': 'Kupac odustao'
        })
        assert r.status_code == 302
        row = db.execute("SELECT storniran, datum_storna, razlog_storna FROM r1_racun WHERE id_racuna = ?",
                         (ids['racun_id'],)).fetchone()
        assert row['storniran'] == 1
        assert row['datum_storna'] == '2026-04-21'
        assert row['razlog_storna'] == 'Kupac odustao'

    def test_storno_bez_razloga_ne_uspijeva(self, client, db):
        ids = seed_ids(db)
        r = client.post(f'/racuni/{ids["racun_id"]}/storno', data={
            'datum_storna': '2026-04-21',
            'razlog_storna': ''
        })
        assert r.status_code == 200
        row = db.execute("SELECT storniran FROM r1_racun WHERE id_racuna = ?",
                         (ids['racun_id'],)).fetchone()
        assert row['storniran'] == 0

    def test_blokada_uredivanja_storniranog_racuna(self, client, db):
        ids = seed_ids(db)
        db.execute(
            "UPDATE r1_racun SET storniran=1, datum_storna='2026-04-21', razlog_storna='Test' WHERE id_racuna=?",
            (ids['racun_id'],)
        )
        db.commit()
        r = client.get(f'/racuni/{ids["racun_id"]}/uredi', follow_redirects=False)
        assert r.status_code == 302

    def test_blokada_dodavanja_stavke_na_stornirani(self, client, db):
        ids = seed_ids(db)
        db.execute(
            "UPDATE r1_racun SET storniran=1, datum_storna='2026-04-21', razlog_storna='Test' WHERE id_racuna=?",
            (ids['racun_id'],)
        )
        db.commit()
        r = client.get(f'/racuni/{ids["racun_id"]}/stavke/nova', follow_redirects=False)
        assert r.status_code == 302

    def test_ponovni_storno_nije_dozvoljen(self, client, db):
        ids = seed_ids(db)
        db.execute(
            "UPDATE r1_racun SET storniran=1, datum_storna='2026-04-21', razlog_storna='Test' WHERE id_racuna=?",
            (ids['racun_id'],)
        )
        db.commit()
        r = client.get(f'/racuni/{ids["racun_id"]}/storno', follow_redirects=False)
        assert r.status_code == 302


# ══════════════════════════════════════════════════════════════════════════════
# REST API endpointi
# ══════════════════════════════════════════════════════════════════════════════

class TestRestAPI:

    def test_api_racuni_vraca_listu(self, client):
        r = client.get('/api/racuni')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert isinstance(data, list)
        assert len(data) > 0
        assert 'id_racuna' in data[0]
        assert 'ukupno' in data[0]

    def test_api_racun_detalj(self, client, db):
        ids = seed_ids(db)
        r = client.get(f'/api/racuni/{ids["racun_id"]}')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert data['id_racuna'] == ids['racun_id']
        assert 'stavke' in data
        assert isinstance(data['stavke'], list)
        assert 'ukupno' in data

    def test_api_racun_nepostojeci_vraca_404(self, client):
        r = client.get('/api/racuni/99999')
        assert r.status_code == 404
        data = json.loads(r.data)
        assert 'greska' in data

    def test_api_kupci_vraca_listu(self, client):
        r = client.get('/api/kupci')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert isinstance(data, list)
        assert len(data) > 0
        assert 'naziv' in data[0]
        assert 'ukupna_potrosnja' in data[0]

    def test_api_artikli_vraca_listu(self, client):
        r = client.get('/api/artikli')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert isinstance(data, list)
        assert 'naziv' in data[0]
        assert 'jedinicna_cijena' in data[0]

    def test_api_statistike_sva_polja(self, client):
        r = client.get('/api/statistike')
        assert r.status_code == 200
        data = json.loads(r.data)
        for polje in ['broj_kupaca', 'broj_zaposlenika', 'broj_artikala',
                      'broj_racuna', 'ukupna_vrijednost_racuna']:
            assert polje in data
        assert data['broj_racuna'] > 0

    def test_api_top_kupci_defaultno_5(self, client):
        r = client.get('/api/top-kupci')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert isinstance(data, list)
        assert len(data) <= 5

    def test_api_top_kupci_parametar_n(self, client):
        r = client.get('/api/top-kupci?n=3')
        assert r.status_code == 200
        data = json.loads(r.data)
        assert len(data) <= 3

    def test_api_top_kupci_sortirani_po_potrosnji(self, client):
        r = client.get('/api/top-kupci?n=10')
        data = json.loads(r.data)
        if len(data) > 1:
            potrosnje = [k['ukupna_potrosnja'] for k in data]
            assert potrosnje == sorted(potrosnje, reverse=True)
