"""
Pytest konfiguracija: in-memory (temp file) SQLite, seed podaci, test klijenti.
DB_PATH mora biti postavljen PRIJE importa app modula.
"""
import os
import sys
import tempfile
import pytest

# ── Postavi temp DB put PRIJE importa app ─────────────────────────────────────
_fd, _DB_PATH = tempfile.mkstemp(suffix='_test.db')
os.close(_fd)
os.unlink(_DB_PATH)                  # init_db ce ga kreirati
os.environ['DB_PATH'] = _DB_PATH

# Dodaj root projekta u sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import app as _app_module
from init_db import init_db, get_db


# ── Session fixtures ───────────────────────────────────────────────────────────

@pytest.fixture(scope='session', autouse=True)
def inicijalizacija_baze():
    """Kreira svjezu bazu jednom za cijelu test sesiju."""
    _app_module.app.config.update(
        TESTING=True,
        SECRET_KEY='test-tajni-kljuc',
        MAIL_SUPPRESS_SEND=True,
        WTF_CSRF_ENABLED=False,
    )
    _app_module._migrated = True   # preskoči auto-migraciju u before_request
    init_db()
    yield
    # Windows drzi fajl otvoren; pokusaj brisanja, ignoriraj gresku
    try:
        if os.path.exists(_DB_PATH):
            os.unlink(_DB_PATH)
    except OSError:
        pass


@pytest.fixture(scope='session')
def app():
    return _app_module.app


# ── Function fixtures ──────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def reset_baze():
    """Briše sve podatke i ponovo sije seed podatke prije svakog testa."""
    conn = get_db()
    conn.execute('PRAGMA foreign_keys = OFF')
    for tbl in ['stavka_racuna', 'r1_racun', 'korisnik',
                'artikl', 'kupac', 'zaposlenik', 'jedinica_mjere']:
        conn.execute(f'DELETE FROM {tbl}')
    conn.execute('PRAGMA foreign_keys = ON')
    conn.commit()
    conn.close()
    init_db()
    yield


@pytest.fixture
def db():
    """DB konekcija za direktne SQL operacije u testovima."""
    conn = get_db()
    yield conn
    conn.close()


@pytest.fixture
def client(app):
    """Test klijent s prijavljenim admin korisnikom."""
    with app.test_client() as c:
        with c.session_transaction() as s:
            s['korisnik_id'] = 1
            s['korisnicko_ime'] = 'admin'
            s['uloga'] = 'admin'
        yield c


@pytest.fixture
def client_korisnik(app):
    """Test klijent s prijavljenim običnim korisnikom (ne admin)."""
    with app.test_client() as c:
        with c.session_transaction() as s:
            s['korisnik_id'] = 2
            s['korisnicko_ime'] = 'ana.horvat'
            s['uloga'] = 'korisnik'
        yield c


@pytest.fixture
def anon_client(app):
    """Test klijent bez prijave (anonimni)."""
    return app.test_client()


# ── Helper funkcije ────────────────────────────────────────────────────────────

def seed_ids(db):
    """Vraća dict s ID-jevima seed podataka za lakše korištenje u testovima."""
    return {
        'kupac_id':      db.execute('SELECT id_kupca FROM kupac LIMIT 1').fetchone()['id_kupca'],
        'zaposlenik_id': db.execute('SELECT id_zaposlenika FROM zaposlenik LIMIT 1').fetchone()['id_zaposlenika'],
        'artikl_id':     db.execute('SELECT id_artikla FROM artikl LIMIT 1').fetchone()['id_artikla'],
        'jedinica_id':   db.execute('SELECT id_jedinice_mjere FROM jedinica_mjere LIMIT 1').fetchone()['id_jedinice_mjere'],
        'racun_id':      db.execute('SELECT id_racuna FROM r1_racun LIMIT 1').fetchone()['id_racuna'],
        'stavka_id':     db.execute('SELECT id_stavke FROM stavka_racuna LIMIT 1').fetchone()['id_stavke'],
    }
