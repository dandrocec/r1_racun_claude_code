from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session, Response
from flask_mail import Mail, Message
from init_db import get_db, init_db, migrate_db
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
from datetime import date
import io
import json
import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_RIGHT, TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

app = Flask(__name__)
app.secret_key = 'r1racun-tajni-kljuc-2026'

# ─── Flask-Mail konfiguracija ─────────────────────────────────────────────────
app.config['MAIL_SERVER']   = os.environ.get('MAIL_SERVER',   'smtp.gmail.com')
app.config['MAIL_PORT']     = int(os.environ.get('MAIL_PORT', 587))
app.config['MAIL_USE_TLS']  = os.environ.get('MAIL_USE_TLS',  'true').lower() == 'true'
app.config['MAIL_USE_SSL']  = os.environ.get('MAIL_USE_SSL',  'false').lower() == 'true'
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', '')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', '')
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@r1racun.local')
mail = Mail(app)

# ─── ReportLab — registracija fonta s podrškom za UTF-8 ──────────────────────
_FONT      = 'Helvetica'
_FONT_BOLD = 'Helvetica-Bold'

_font_candidates = [
    ('Arial',          r'C:\Windows\Fonts\arial.ttf',
     'Arial-Bold',     r'C:\Windows\Fonts\arialbd.ttf'),
    ('DejaVuSans',     '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
     'DejaVuSans-Bold','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    ('Liberation',     '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
     'Liberation-Bold','/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'),
]
for _rn, _rp, _bn, _bp in _font_candidates:
    if os.path.exists(_rp) and os.path.exists(_bp):
        try:
            pdfmetrics.registerFont(TTFont(_rn, _rp))
            pdfmetrics.registerFont(TTFont(_bn, _bp))
            _FONT, _FONT_BOLD = _rn, _bn
            break
        except Exception:
            pass

# ─── Inicijalizacija i migracija ──────────────────────────────────────────────

_migrated = False

@app.before_request
def setup():
    global _migrated
    from init_db import DB_PATH
    if not os.path.exists(DB_PATH):
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        init_db()
    if not _migrated:
        migrate_db()
        _migrated = True

# ─── Autentifikacija ──────────────────────────────────────────────────────────

PUBLIC_ENDPOINTS = {'login', 'logout', 'static'}

@app.before_request
def require_login():
    if request.endpoint in PUBLIC_ENDPOINTS:
        return
    if 'korisnik_id' not in session:
        if request.path.startswith('/api/'):
            return jsonify({'greska': 'Prijava obavezna'}), 401
        return redirect(url_for('login', next=request.path))

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('uloga') != 'admin':
            flash('Ova stranica je dostupna samo administratorima.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'korisnik_id' in session:
        return redirect(url_for('index'))
    if request.method == 'POST':
        ime = request.form['korisnicko_ime'].strip()
        lozinka = request.form['lozinka']
        db = get_db()
        k = db.execute(
            "SELECT * FROM korisnik WHERE korisnicko_ime = ? AND aktivan = 1", (ime,)
        ).fetchone()
        db.close()
        if k and check_password_hash(k['lozinka_hash'], lozinka):
            session.clear()
            session['korisnik_id'] = k['id_korisnika']
            session['korisnicko_ime'] = k['korisnicko_ime']
            session['uloga'] = k['uloga']
            next_url = request.form.get('next') or url_for('index')
            return redirect(next_url)
        flash('Pogrešno korisničko ime ili lozinka.', 'danger')
    return render_template('auth/login.html', next=request.args.get('next', ''))

@app.route('/logout')
def logout():
    session.clear()
    flash('Uspješno ste se odjavili.', 'success')
    return redirect(url_for('login'))

# ─── Admin — upravljanje korisnicima ──────────────────────────────────────────

@app.route('/admin/korisnici')
@admin_required
def admin_korisnici():
    db = get_db()
    korisnici = db.execute("""
        SELECT k.*, z.ime_i_prezime AS zaposlenik_ime
        FROM korisnik k
        LEFT JOIN zaposlenik z ON k.id_zaposlenika = z.id_zaposlenika
        ORDER BY k.uloga DESC, k.korisnicko_ime
    """).fetchall()
    db.close()
    return render_template('admin/korisnici.html', korisnici=korisnici)

@app.route('/admin/korisnici/novi', methods=['GET', 'POST'])
@admin_required
def admin_korisnik_novi():
    db = get_db()
    zaposlenici = db.execute("SELECT * FROM zaposlenik ORDER BY ime_i_prezime").fetchall()
    if request.method == 'POST':
        ime = request.form['korisnicko_ime'].strip()
        lozinka = request.form['lozinka']
        uloga = request.form['uloga']
        id_z = request.form.get('id_zaposlenika') or None
        if not ime or not lozinka:
            flash('Korisničko ime i lozinka su obavezni.', 'danger')
            return render_template('admin/korisnik_forma.html', korisnik=None, zaposlenici=zaposlenici)
        try:
            db.execute(
                "INSERT INTO korisnik (korisnicko_ime, lozinka_hash, uloga, id_zaposlenika) VALUES (?, ?, ?, ?)",
                (ime, generate_password_hash(lozinka), uloga, id_z)
            )
            db.commit()
            flash(f'Korisnik "{ime}" uspješno kreiran.', 'success')
            return redirect(url_for('admin_korisnici'))
        except Exception:
            flash('Korisničko ime već postoji.', 'danger')
    db.close()
    return render_template('admin/korisnik_forma.html', korisnik=None, zaposlenici=zaposlenici)

@app.route('/admin/korisnici/<int:id>/uredi', methods=['GET', 'POST'])
@admin_required
def admin_korisnik_uredi(id):
    db = get_db()
    korisnik = db.execute("SELECT * FROM korisnik WHERE id_korisnika = ?", (id,)).fetchone()
    zaposlenici = db.execute("SELECT * FROM zaposlenik ORDER BY ime_i_prezime").fetchall()
    if not korisnik:
        flash('Korisnik nije pronađen.', 'danger')
        return redirect(url_for('admin_korisnici'))
    if request.method == 'POST':
        ime = request.form['korisnicko_ime'].strip()
        uloga = request.form['uloga']
        id_z = request.form.get('id_zaposlenika') or None
        aktivan = 1 if request.form.get('aktivan') else 0
        nova_lozinka = request.form.get('lozinka', '').strip()
        if not ime:
            flash('Korisničko ime je obavezno.', 'danger')
            return render_template('admin/korisnik_forma.html', korisnik=korisnik, zaposlenici=zaposlenici)
        try:
            if nova_lozinka:
                db.execute(
                    "UPDATE korisnik SET korisnicko_ime=?, lozinka_hash=?, uloga=?, id_zaposlenika=?, aktivan=? WHERE id_korisnika=?",
                    (ime, generate_password_hash(nova_lozinka), uloga, id_z, aktivan, id)
                )
            else:
                db.execute(
                    "UPDATE korisnik SET korisnicko_ime=?, uloga=?, id_zaposlenika=?, aktivan=? WHERE id_korisnika=?",
                    (ime, uloga, id_z, aktivan, id)
                )
            db.commit()
            flash(f'Korisnik "{ime}" uspješno ažuriran.', 'success')
            return redirect(url_for('admin_korisnici'))
        except Exception:
            flash('Korisničko ime već postoji.', 'danger')
    db.close()
    return render_template('admin/korisnik_forma.html', korisnik=korisnik, zaposlenici=zaposlenici)

@app.route('/admin/korisnici/<int:id>/obrisi', methods=['POST'])
@admin_required
def admin_korisnik_obrisi(id):
    if id == session.get('korisnik_id'):
        flash('Ne možete obrisati vlastiti račun.', 'danger')
        return redirect(url_for('admin_korisnici'))
    db = get_db()
    db.execute("DELETE FROM korisnik WHERE id_korisnika = ?", (id,))
    db.commit()
    db.close()
    flash('Korisnik uspješno obrisan.', 'success')
    return redirect(url_for('admin_korisnici'))

# ─── Početna stranica ─────────────────────────────────────────────────────────

@app.route('/')
def index():
    db = get_db()
    stats = {
        'kupci': db.execute("SELECT COUNT(*) FROM kupac").fetchone()[0],
        'zaposlenici': db.execute("SELECT COUNT(*) FROM zaposlenik").fetchone()[0],
        'artikli': db.execute("SELECT COUNT(*) FROM artikl").fetchone()[0],
        'racuni': db.execute("SELECT COUNT(*) FROM r1_racun").fetchone()[0],
        'stavke': db.execute("SELECT COUNT(*) FROM stavka_racuna").fetchone()[0],
        'jedinice': db.execute("SELECT COUNT(*) FROM jedinica_mjere").fetchone()[0],
    }
    db.close()
    return render_template('index.html', stats=stats)

# ─── Jedinice mjere ───────────────────────────────────────────────────────────

@app.route('/jedinice')
def jedinice_lista():
    db = get_db()
    jedinice = db.execute("SELECT * FROM jedinica_mjere ORDER BY naziv_jedinice_mjere").fetchall()
    db.close()
    return render_template('jedinice/lista.html', jedinice=jedinice)

@app.route('/jedinice/nova', methods=['GET', 'POST'])
def jedinica_nova():
    if request.method == 'POST':
        naziv = request.form['naziv_jedinice_mjere'].strip()
        if not naziv:
            flash('Naziv jedinice mjere je obavezan.', 'danger')
            return render_template('jedinice/forma.html', jedinica=None)
        db = get_db()
        db.execute("INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES (?)", (naziv,))
        db.commit()
        db.close()
        flash('Jedinica mjere uspješno dodana.', 'success')
        return redirect(url_for('jedinice_lista'))
    return render_template('jedinice/forma.html', jedinica=None)

@app.route('/jedinice/<int:id>/uredi', methods=['GET', 'POST'])
def jedinica_uredi(id):
    db = get_db()
    jedinica = db.execute("SELECT * FROM jedinica_mjere WHERE id_jedinice_mjere = ?", (id,)).fetchone()
    if not jedinica:
        flash('Jedinica mjere nije pronađena.', 'danger')
        return redirect(url_for('jedinice_lista'))
    if request.method == 'POST':
        naziv = request.form['naziv_jedinice_mjere'].strip()
        if not naziv:
            flash('Naziv jedinice mjere je obavezan.', 'danger')
            return render_template('jedinice/forma.html', jedinica=jedinica)
        db.execute("UPDATE jedinica_mjere SET naziv_jedinice_mjere = ? WHERE id_jedinice_mjere = ?", (naziv, id))
        db.commit()
        db.close()
        flash('Jedinica mjere uspješno ažurirana.', 'success')
        return redirect(url_for('jedinice_lista'))
    db.close()
    return render_template('jedinice/forma.html', jedinica=jedinica)

@app.route('/jedinice/<int:id>/obrisi', methods=['POST'])
def jedinica_obrisi(id):
    db = get_db()
    try:
        db.execute("DELETE FROM jedinica_mjere WHERE id_jedinice_mjere = ?", (id,))
        db.commit()
        flash('Jedinica mjere uspješno obrisana.', 'success')
    except Exception:
        flash('Nije moguće obrisati jedinicu mjere jer se koristi u artiklima.', 'danger')
    db.close()
    return redirect(url_for('jedinice_lista'))

# ─── Kupci ────────────────────────────────────────────────────────────────────

@app.route('/kupci')
def kupci_lista():
    db = get_db()
    kupci = db.execute("SELECT * FROM kupac ORDER BY naziv").fetchall()
    db.close()
    return render_template('kupci/lista.html', kupci=kupci)

@app.route('/kupci/novi', methods=['GET', 'POST'])
def kupac_novi():
    if request.method == 'POST':
        naziv = request.form['naziv'].strip()
        if not naziv:
            flash('Naziv kupca je obavezan.', 'danger')
            return render_template('kupci/forma.html', kupac=None)
        db = get_db()
        db.execute(
            "INSERT INTO kupac (naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES (?, ?, ?, ?)",
            (naziv, request.form['adresa'], request.form['broj_telefona'], request.form['broj_ziro_racuna'])
        )
        db.commit()
        db.close()
        flash('Kupac uspješno dodan.', 'success')
        return redirect(url_for('kupci_lista'))
    return render_template('kupci/forma.html', kupac=None)

@app.route('/kupci/<int:id>/uredi', methods=['GET', 'POST'])
def kupac_uredi(id):
    db = get_db()
    kupac = db.execute("SELECT * FROM kupac WHERE id_kupca = ?", (id,)).fetchone()
    if not kupac:
        flash('Kupac nije pronađen.', 'danger')
        return redirect(url_for('kupci_lista'))
    if request.method == 'POST':
        naziv = request.form['naziv'].strip()
        if not naziv:
            flash('Naziv kupca je obavezan.', 'danger')
            return render_template('kupci/forma.html', kupac=kupac)
        db.execute(
            "UPDATE kupac SET naziv=?, adresa=?, broj_telefona=?, broj_ziro_racuna=? WHERE id_kupca=?",
            (naziv, request.form['adresa'], request.form['broj_telefona'], request.form['broj_ziro_racuna'], id)
        )
        db.commit()
        db.close()
        flash('Kupac uspješno ažuriran.', 'success')
        return redirect(url_for('kupci_lista'))
    db.close()
    return render_template('kupci/forma.html', kupac=kupac)

@app.route('/kupci/<int:id>/obrisi', methods=['POST'])
def kupac_obrisi(id):
    db = get_db()
    try:
        db.execute("DELETE FROM kupac WHERE id_kupca = ?", (id,))
        db.commit()
        flash('Kupac uspješno obrisan.', 'success')
    except Exception:
        flash('Nije moguće obrisati kupca jer ima vezane račune.', 'danger')
    db.close()
    return redirect(url_for('kupci_lista'))

# ─── Zaposlenici ──────────────────────────────────────────────────────────────

@app.route('/zaposlenici')
def zaposlenici_lista():
    db = get_db()
    zaposlenici = db.execute("SELECT * FROM zaposlenik ORDER BY ime_i_prezime").fetchall()
    db.close()
    return render_template('zaposlenici/lista.html', zaposlenici=zaposlenici)

@app.route('/zaposlenici/novi', methods=['GET', 'POST'])
def zaposlenik_novi():
    if request.method == 'POST':
        ime = request.form['ime_i_prezime'].strip()
        if not ime:
            flash('Ime i prezime zaposlenika su obavezni.', 'danger')
            return render_template('zaposlenici/forma.html', zaposlenik=None)
        db = get_db()
        db.execute("INSERT INTO zaposlenik (ime_i_prezime, kontakt_telefon) VALUES (?, ?)",
                   (ime, request.form['kontakt_telefon']))
        db.commit()
        db.close()
        flash('Zaposlenik uspješno dodan.', 'success')
        return redirect(url_for('zaposlenici_lista'))
    return render_template('zaposlenici/forma.html', zaposlenik=None)

@app.route('/zaposlenici/<int:id>/uredi', methods=['GET', 'POST'])
def zaposlenik_uredi(id):
    db = get_db()
    zaposlenik = db.execute("SELECT * FROM zaposlenik WHERE id_zaposlenika = ?", (id,)).fetchone()
    if not zaposlenik:
        flash('Zaposlenik nije pronađen.', 'danger')
        return redirect(url_for('zaposlenici_lista'))
    if request.method == 'POST':
        ime = request.form['ime_i_prezime'].strip()
        if not ime:
            flash('Ime i prezime zaposlenika su obavezni.', 'danger')
            return render_template('zaposlenici/forma.html', zaposlenik=zaposlenik)
        db.execute("UPDATE zaposlenik SET ime_i_prezime=?, kontakt_telefon=? WHERE id_zaposlenika=?",
                   (ime, request.form['kontakt_telefon'], id))
        db.commit()
        db.close()
        flash('Zaposlenik uspješno ažuriran.', 'success')
        return redirect(url_for('zaposlenici_lista'))
    db.close()
    return render_template('zaposlenici/forma.html', zaposlenik=zaposlenik)

@app.route('/zaposlenici/<int:id>/obrisi', methods=['POST'])
def zaposlenik_obrisi(id):
    db = get_db()
    try:
        db.execute("DELETE FROM zaposlenik WHERE id_zaposlenika = ?", (id,))
        db.commit()
        flash('Zaposlenik uspješno obrisan.', 'success')
    except Exception:
        flash('Nije moguće obrisati zaposlenika jer je vezan za račune.', 'danger')
    db.close()
    return redirect(url_for('zaposlenici_lista'))

# ─── Artikli ──────────────────────────────────────────────────────────────────

@app.route('/artikli')
def artikli_lista():
    db = get_db()
    artikli = db.execute("""
        SELECT a.*, j.naziv_jedinice_mjere
        FROM artikl a
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        ORDER BY a.naziv
    """).fetchall()
    db.close()
    return render_template('artikli/lista.html', artikli=artikli)

@app.route('/artikli/novi', methods=['GET', 'POST'])
def artikl_novi():
    db = get_db()
    jedinice = db.execute("SELECT * FROM jedinica_mjere ORDER BY naziv_jedinice_mjere").fetchall()
    if request.method == 'POST':
        naziv = request.form['naziv'].strip()
        cijena = request.form['jedinicna_cijena']
        id_jm = request.form['id_jedinice_mjere']
        if not naziv or not cijena or not id_jm:
            flash('Naziv, cijena i jedinica mjere su obavezni.', 'danger')
            return render_template('artikli/forma.html', artikl=None, jedinice=jedinice)
        db.execute(
            "INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere) VALUES (?, ?, ?, ?)",
            (naziv, request.form['vrsta_artikla'], float(cijena), int(id_jm))
        )
        db.commit()
        db.close()
        flash('Artikl uspješno dodan.', 'success')
        return redirect(url_for('artikli_lista'))
    db.close()
    return render_template('artikli/forma.html', artikl=None, jedinice=jedinice)

@app.route('/artikli/<int:id>/uredi', methods=['GET', 'POST'])
def artikl_uredi(id):
    db = get_db()
    artikl = db.execute("SELECT * FROM artikl WHERE id_artikla = ?", (id,)).fetchone()
    jedinice = db.execute("SELECT * FROM jedinica_mjere ORDER BY naziv_jedinice_mjere").fetchall()
    if not artikl:
        flash('Artikl nije pronađen.', 'danger')
        return redirect(url_for('artikli_lista'))
    if request.method == 'POST':
        naziv = request.form['naziv'].strip()
        cijena = request.form['jedinicna_cijena']
        id_jm = request.form['id_jedinice_mjere']
        if not naziv or not cijena or not id_jm:
            flash('Naziv, cijena i jedinica mjere su obavezni.', 'danger')
            return render_template('artikli/forma.html', artikl=artikl, jedinice=jedinice)
        db.execute(
            "UPDATE artikl SET naziv=?, vrsta_artikla=?, jedinicna_cijena=?, id_jedinice_mjere=? WHERE id_artikla=?",
            (naziv, request.form['vrsta_artikla'], float(cijena), int(id_jm), id)
        )
        db.commit()
        db.close()
        flash('Artikl uspješno ažuriran.', 'success')
        return redirect(url_for('artikli_lista'))
    db.close()
    return render_template('artikli/forma.html', artikl=artikl, jedinice=jedinice)

@app.route('/artikli/<int:id>/obrisi', methods=['POST'])
def artikl_obrisi(id):
    db = get_db()
    try:
        db.execute("DELETE FROM artikl WHERE id_artikla = ?", (id,))
        db.commit()
        flash('Artikl uspješno obrisan.', 'success')
    except Exception:
        flash('Nije moguće obrisati artikl jer se koristi u stavkama računa.', 'danger')
    db.close()
    return redirect(url_for('artikli_lista'))

# ─── R1 Računi ────────────────────────────────────────────────────────────────

def _racuni_query(db, datum_od, datum_do):
    params, where = [], []
    if datum_od:
        where.append("r.datum_dospijeca >= ?")
        params.append(datum_od)
    if datum_do:
        where.append("r.datum_dospijeca <= ?")
        params.append(datum_do)
    sql = """
        SELECT r.id_racuna, r.datum_dospijeca,
               k.naziv AS naziv_kupca, z.ime_i_prezime AS zaposlenik_ime,
               COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
        FROM r1_racun r
        JOIN kupac k ON r.id_kupca = k.id_kupca
        JOIN zaposlenik z ON r.id_zaposlenika = z.id_zaposlenika
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        {where}
        GROUP BY r.id_racuna
        ORDER BY r.datum_dospijeca DESC
    """.format(where="WHERE " + " AND ".join(where) if where else "")
    return db.execute(sql, params).fetchall()

@app.route('/racuni')
def racuni_lista():
    datum_od = request.args.get('datum_od', '').strip()
    datum_do = request.args.get('datum_do', '').strip()
    db = get_db()
    racuni = _racuni_query(db, datum_od, datum_do)
    ukupno_filtrirano = sum(r['ukupno'] for r in racuni)
    db.close()
    return render_template('racuni/lista.html', racuni=racuni,
                           datum_od=datum_od, datum_do=datum_do,
                           ukupno_filtrirano=ukupno_filtrirano)

@app.route('/racuni/export-excel')
def racuni_export_excel():
    datum_od = request.args.get('datum_od', '').strip()
    datum_do = request.args.get('datum_do', '').strip()
    db = get_db()
    racuni = _racuni_query(db, datum_od, datum_do)
    db.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "R1 Računi"

    # Stilovi
    header_fill = PatternFill("solid", fgColor="0D6EFD")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    total_fill  = PatternFill("solid", fgColor="FFF3CD")
    total_font  = Font(bold=True, size=11)
    border_side = Side(style="thin", color="DEE2E6")
    thin_border = Border(left=border_side, right=border_side,
                         top=border_side, bottom=border_side)
    center = Alignment(horizontal="center", vertical="center")

    # Naslov
    ws.merge_cells("A1:F1")
    title_cell = ws["A1"]
    title_cell.value = "R1 Računi — Izvoz podataka"
    title_cell.font = Font(bold=True, size=14)
    title_cell.alignment = center
    ws.row_dimensions[1].height = 28

    # Filter info
    ws.merge_cells("A2:F2")
    filter_text = "Svi računi"
    if datum_od and datum_do:
        filter_text = f"Period: {datum_od} — {datum_do}"
    elif datum_od:
        filter_text = f"Od: {datum_od}"
    elif datum_do:
        filter_text = f"Do: {datum_do}"
    ws["A2"].value = filter_text
    ws["A2"].font = Font(italic=True, color="6C757D")
    ws["A2"].alignment = center

    ws.merge_cells("A3:F3")
    ws["A3"].value = f"Generirano: {date.today()}"
    ws["A3"].font = Font(italic=True, color="6C757D")
    ws["A3"].alignment = center
    ws.row_dimensions[3].height = 6

    # Zaglavlje tablice
    headers = ["Br. računa", "Datum dospijeća", "Kupac", "Zaposlenik", "Ukupno (EUR)", "Br. stavki"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=5, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center
        cell.border = thin_border
    ws.row_dimensions[5].height = 22

    # Podaci
    for row_idx, r in enumerate(racuni, 6):
        values = [r['id_racuna'], r['datum_dospijeca'], r['naziv_kupca'],
                  r['zaposlenik_ime'], round(r['ukupno'], 2), None]
        for col, val in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col, value=val)
            cell.border = thin_border
            if col == 5:
                cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal="right")
            elif col in (1, 2):
                cell.alignment = center
        ws.row_dimensions[row_idx].height = 18

    # Redak ukupno
    total_row = len(racuni) + 6
    ws.merge_cells(f"A{total_row}:D{total_row}")
    tc = ws.cell(row=total_row, column=1, value="UKUPNO")
    tc.font = total_font
    tc.fill = total_fill
    tc.alignment = Alignment(horizontal="right")
    tc.border = thin_border

    sum_cell = ws.cell(row=total_row, column=5, value=round(sum(r['ukupno'] for r in racuni), 2))
    sum_cell.font = total_font
    sum_cell.fill = total_fill
    sum_cell.number_format = '#,##0.00'
    sum_cell.alignment = Alignment(horizontal="right")
    sum_cell.border = thin_border
    ws.cell(row=total_row, column=6).fill = total_fill
    ws.row_dimensions[total_row].height = 20

    # Širine stupaca
    for col, width in zip(range(1, 7), [12, 16, 30, 24, 16, 12]):
        ws.column_dimensions[get_column_letter(col)].width = width

    ws.freeze_panes = "A6"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"racuni_{datum_od or 'sve'}_{datum_do or ''}.xlsx".replace("__", "_").strip("_")
    return Response(
        buf.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.route('/racuni/novi', methods=['GET', 'POST'])
def racun_novi():
    db = get_db()
    kupci = db.execute("SELECT * FROM kupac ORDER BY naziv").fetchall()
    zaposlenici = db.execute("SELECT * FROM zaposlenik ORDER BY ime_i_prezime").fetchall()
    if request.method == 'POST':
        datum = request.form['datum_dospijeca']
        id_k = request.form['id_kupca']
        id_z = request.form['id_zaposlenika']
        if not datum or not id_k or not id_z:
            flash('Sva polja su obavezna.', 'danger')
            return render_template('racuni/forma.html', racun=None, kupci=kupci, zaposlenici=zaposlenici)
        db.execute("INSERT INTO r1_racun (datum_dospijeca, id_kupca, id_zaposlenika) VALUES (?, ?, ?)",
                   (datum, int(id_k), int(id_z)))
        db.commit()
        new_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.close()
        flash('Račun uspješno kreiran.', 'success')
        return redirect(url_for('racun_detalj', id=new_id))
    db.close()
    return render_template('racuni/forma.html', racun=None, kupci=kupci, zaposlenici=zaposlenici)

@app.route('/racuni/<int:id>')
def racun_detalj(id):
    db = get_db()
    racun = db.execute("""
        SELECT r.*, k.naziv AS naziv_kupca, k.adresa, k.broj_ziro_racuna,
               z.ime_i_prezime AS zaposlenik_ime
        FROM r1_racun r
        JOIN kupac k ON r.id_kupca = k.id_kupca
        JOIN zaposlenik z ON r.id_zaposlenika = z.id_zaposlenika
        WHERE r.id_racuna = ?
    """, (id,)).fetchone()
    if not racun:
        flash('Račun nije pronađen.', 'danger')
        return redirect(url_for('racuni_lista'))
    stavke = db.execute("""
        SELECT s.*, a.naziv AS naziv_artikla, a.jedinicna_cijena,
               j.naziv_jedinice_mjere,
               (s.kolicina * a.jedinicna_cijena) AS iznos
        FROM stavka_racuna s
        JOIN artikl a ON s.id_artikla = a.id_artikla
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        WHERE s.id_racuna = ?
    """, (id,)).fetchall()
    ukupno = sum(s['iznos'] for s in stavke)
    db.close()
    return render_template('racuni/detalj.html', racun=racun, stavke=stavke, ukupno=ukupno)

@app.route('/racuni/<int:id>/storno', methods=['GET', 'POST'])
def racun_storno(id):
    db = get_db()
    racun = db.execute("SELECT * FROM r1_racun WHERE id_racuna = ?", (id,)).fetchone()
    if not racun:
        flash('Račun nije pronađen.', 'danger')
        db.close()
        return redirect(url_for('racuni_lista'))
    if racun['storniran']:
        flash('Račun je već storniran.', 'warning')
        db.close()
        return redirect(url_for('racun_detalj', id=id))
    if request.method == 'POST':
        datum = request.form['datum_storna'].strip()
        razlog = request.form['razlog_storna'].strip()
        if not datum or not razlog:
            flash('Datum i razlog storna su obavezni.', 'danger')
            db.close()
            return render_template('racuni/storno.html', racun=racun, danas=date.today())
        db.execute(
            "UPDATE r1_racun SET storniran=1, datum_storna=?, razlog_storna=? WHERE id_racuna=?",
            (datum, razlog, id)
        )
        db.commit()
        db.close()
        flash(f'Račun br. {id} uspješno storniran.', 'success')
        return redirect(url_for('racun_detalj', id=id))
    db.close()
    return render_template('racuni/storno.html', racun=racun, danas=date.today())

@app.route('/racuni/<int:id>/uredi', methods=['GET', 'POST'])
def racun_uredi(id):
    db = get_db()
    racun = db.execute("SELECT * FROM r1_racun WHERE id_racuna = ?", (id,)).fetchone()
    kupci = db.execute("SELECT * FROM kupac ORDER BY naziv").fetchall()
    zaposlenici = db.execute("SELECT * FROM zaposlenik ORDER BY ime_i_prezime").fetchall()
    if not racun:
        flash('Račun nije pronađen.', 'danger')
        return redirect(url_for('racuni_lista'))
    if racun['storniran']:
        flash('Stornirani račun nije moguće uređivati.', 'danger')
        db.close()
        return redirect(url_for('racun_detalj', id=id))
    if request.method == 'POST':
        datum = request.form['datum_dospijeca']
        id_k = request.form['id_kupca']
        id_z = request.form['id_zaposlenika']
        if not datum or not id_k or not id_z:
            flash('Sva polja su obavezna.', 'danger')
            return render_template('racuni/forma.html', racun=racun, kupci=kupci, zaposlenici=zaposlenici)
        db.execute("UPDATE r1_racun SET datum_dospijeca=?, id_kupca=?, id_zaposlenika=? WHERE id_racuna=?",
                   (datum, int(id_k), int(id_z), id))
        db.commit()
        db.close()
        flash('Račun uspješno ažuriran.', 'success')
        return redirect(url_for('racun_detalj', id=id))
    db.close()
    return render_template('racuni/forma.html', racun=racun, kupci=kupci, zaposlenici=zaposlenici)

@app.route('/racuni/<int:id>/obrisi', methods=['POST'])
def racun_obrisi(id):
    db = get_db()
    db.execute("DELETE FROM stavka_racuna WHERE id_racuna = ?", (id,))
    db.execute("DELETE FROM r1_racun WHERE id_racuna = ?", (id,))
    db.commit()
    db.close()
    flash('Račun uspješno obrisan.', 'success')
    return redirect(url_for('racuni_lista'))

# ─── Stavke računa ────────────────────────────────────────────────────────────

@app.route('/racuni/<int:racun_id>/stavke/nova', methods=['GET', 'POST'])
def stavka_nova(racun_id):
    db = get_db()
    racun = db.execute("SELECT * FROM r1_racun WHERE id_racuna = ?", (racun_id,)).fetchone()
    if not racun:
        flash('Račun nije pronađen.', 'danger')
        return redirect(url_for('racuni_lista'))
    if racun['storniran']:
        flash('Stornirani račun nije moguće mijenjati.', 'danger')
        db.close()
        return redirect(url_for('racun_detalj', id=racun_id))
    artikli = db.execute("""
        SELECT a.*, j.naziv_jedinice_mjere FROM artikl a
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        ORDER BY a.naziv
    """).fetchall()
    if request.method == 'POST':
        id_a = request.form['id_artikla']
        kolicina = request.form['kolicina']
        if not id_a or not kolicina:
            flash('Artikl i količina su obavezni.', 'danger')
            return render_template('stavke/forma.html', stavka=None, racun=racun, artikli=artikli)
        db.execute("INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (?, ?, ?)",
                   (racun_id, int(id_a), float(kolicina)))
        db.commit()
        db.close()
        flash('Stavka uspješno dodana.', 'success')
        return redirect(url_for('racun_detalj', id=racun_id))
    db.close()
    return render_template('stavke/forma.html', stavka=None, racun=racun, artikli=artikli)

@app.route('/racuni/<int:racun_id>/stavke/<int:id>/uredi', methods=['GET', 'POST'])
def stavka_uredi(racun_id, id):
    db = get_db()
    stavka = db.execute("SELECT * FROM stavka_racuna WHERE id_stavke = ? AND id_racuna = ?", (id, racun_id)).fetchone()
    racun = db.execute("SELECT * FROM r1_racun WHERE id_racuna = ?", (racun_id,)).fetchone()
    if racun and racun['storniran']:
        flash('Stornirani račun nije moguće mijenjati.', 'danger')
        db.close()
        return redirect(url_for('racun_detalj', id=racun_id))
    artikli = db.execute("""
        SELECT a.*, j.naziv_jedinice_mjere FROM artikl a
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        ORDER BY a.naziv
    """).fetchall()
    if not stavka:
        flash('Stavka nije pronađena.', 'danger')
        return redirect(url_for('racun_detalj', id=racun_id))
    if request.method == 'POST':
        id_a = request.form['id_artikla']
        kolicina = request.form['kolicina']
        if not id_a or not kolicina:
            flash('Artikl i količina su obavezni.', 'danger')
            return render_template('stavke/forma.html', stavka=stavka, racun=racun, artikli=artikli)
        db.execute("UPDATE stavka_racuna SET id_artikla=?, kolicina=? WHERE id_stavke=?",
                   (int(id_a), float(kolicina), id))
        db.commit()
        db.close()
        flash('Stavka uspješno ažurirana.', 'success')
        return redirect(url_for('racun_detalj', id=racun_id))
    db.close()
    return render_template('stavke/forma.html', stavka=stavka, racun=racun, artikli=artikli)

@app.route('/racuni/<int:racun_id>/stavke/<int:id>/obrisi', methods=['POST'])
def stavka_obrisi(racun_id, id):
    db = get_db()
    db.execute("DELETE FROM stavka_racuna WHERE id_stavke = ? AND id_racuna = ?", (id, racun_id))
    db.commit()
    db.close()
    flash('Stavka uspješno obrisana.', 'success')
    return redirect(url_for('racun_detalj', id=racun_id))

# ─── PDF generiranje ──────────────────────────────────────────────────────────

def generiraj_pdf_racun(racun, stavke, ukupno):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=20*mm, rightMargin=20*mm,
                            topMargin=20*mm, bottomMargin=20*mm)

    blue  = colors.HexColor('#0d6efd')
    red   = colors.HexColor('#dc3545')
    lgray = colors.HexColor('#f1f3f5')
    dgray = colors.HexColor('#495057')

    def ps(name, font=_FONT, size=10, color=colors.black, align=TA_LEFT, leading=None):
        return ParagraphStyle(name, fontName=font, fontSize=size,
                              textColor=color, alignment=align,
                              leading=leading or size * 1.35)

    story = []

    # ── Zaglavlje ──
    header_data = [[
        Paragraph('<b>R1 RAČUN</b>', ps('h1', _FONT_BOLD, 22, blue)),
        Paragraph(f'Br. računa: <b>{racun["id_racuna"]}</b><br/>'
                  f'Datum dospijeća: <b>{racun["datum_dospijeca"]}</b><br/>'
                  f'Zaposlenik: {racun["zaposlenik_ime"]}',
                  ps('hr', size=9, align=TA_RIGHT, color=dgray)),
    ]]
    header_tbl = Table(header_data, colWidths=[90*mm, 80*mm])
    header_tbl.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'TOP')]))
    story.append(header_tbl)
    story.append(HRFlowable(width='100%', thickness=2, color=blue, spaceAfter=8))

    # ── Kupac ──
    story.append(Paragraph('KUPAC', ps('lbl', _FONT_BOLD, 8, dgray)))
    story.append(Spacer(1, 2))
    story.append(Paragraph(f'<b>{racun["naziv_kupca"]}</b>', ps('kn', _FONT_BOLD, 12)))
    if racun['adresa']:
        story.append(Paragraph(racun['adresa'], ps('ka', size=9, color=dgray)))
    if racun['broj_ziro_racuna']:
        story.append(Paragraph(f'IBAN: {racun["broj_ziro_racuna"]}', ps('ki', size=9, color=dgray)))
    story.append(Spacer(1, 10))

    # ── Stavke tablica ──
    col_w = [8*mm, 62*mm, 22*mm, 22*mm, 24*mm, 26*mm]
    thead = [['#', 'Artikl', 'Jed. mjere', 'Količina', 'Jed. cijena', 'Iznos (€)']]
    rows = []
    for i, s in enumerate(stavke, 1):
        rows.append([
            str(i),
            s['naziv_artikla'],
            s['naziv_jedinice_mjere'],
            f'{s["kolicina"]:.2f}',
            f'{s["jedinicna_cijena"]:.2f}',
            f'{s["iznos"]:.2f}',
        ])

    tbl_data = thead + rows + [['', '', '', '', 'UKUPNO', f'{ukupno:.2f} €']]
    tbl = Table(tbl_data, colWidths=col_w, repeatRows=1)
    n = len(tbl_data)
    tbl.setStyle(TableStyle([
        ('BACKGROUND',  (0, 0), (-1, 0),    blue),
        ('TEXTCOLOR',   (0, 0), (-1, 0),    colors.white),
        ('FONTNAME',    (0, 0), (-1, 0),    _FONT_BOLD),
        ('FONTSIZE',    (0, 0), (-1, 0),    9),
        ('FONTNAME',    (0, 1), (-1, -2),   _FONT),
        ('FONTSIZE',    (0, 1), (-1, -2),   9),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, lgray]),
        ('BACKGROUND',  (0, n-1), (-1, n-1), colors.HexColor('#fff3cd')),
        ('FONTNAME',    (0, n-1), (-1, n-1), _FONT_BOLD),
        ('FONTSIZE',    (0, n-1), (-1, n-1), 10),
        ('ALIGN',       (3, 0), (-1, -1),   'RIGHT'),
        ('ALIGN',       (0, 0), (0, -1),    'CENTER'),
        ('VALIGN',      (0, 0), (-1, -1),   'MIDDLE'),
        ('GRID',        (0, 0), (-1, -1),   0.5, colors.HexColor('#dee2e6')),
        ('TOPPADDING',  (0, 0), (-1, -1),   4),
        ('BOTTOMPADDING',(0, 0), (-1, -1),  4),
    ]))
    story.append(tbl)

    # ── Storno obavijest ──
    if racun['storniran']:
        story.append(Spacer(1, 10))
        storno_tbl = Table([[
            Paragraph(f'⚠ STORNIRANO — {racun["datum_storna"]}<br/>'
                      f'Razlog: {racun["razlog_storna"]}',
                      ps('st', _FONT_BOLD, 10, colors.white))
        ]], colWidths=[170*mm])
        storno_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), red),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(storno_tbl)

    # ── Footer ──
    story.append(Spacer(1, 14))
    story.append(HRFlowable(width='100%', thickness=0.5, color=dgray))
    story.append(Spacer(1, 4))
    story.append(Paragraph('R1 Račun sustav — Generirano automatski',
                            ps('ft', size=8, color=dgray, align=TA_CENTER)))

    doc.build(story)
    buf.seek(0)
    return buf.read()


# ─── E-mail slanje računa ──────────────────────────────────────────────────────

@app.route('/racuni/<int:id>/email', methods=['GET', 'POST'])
def racun_email(id):
    db = get_db()
    racun = db.execute("""
        SELECT r.*, k.naziv AS naziv_kupca, k.adresa, k.broj_ziro_racuna,
               z.ime_i_prezime AS zaposlenik_ime
        FROM r1_racun r
        JOIN kupac k ON r.id_kupca = k.id_kupca
        JOIN zaposlenik z ON r.id_zaposlenika = z.id_zaposlenika
        WHERE r.id_racuna = ?
    """, (id,)).fetchone()
    if not racun:
        flash('Račun nije pronađen.', 'danger')
        db.close()
        return redirect(url_for('racuni_lista'))

    stavke = db.execute("""
        SELECT s.*, a.naziv AS naziv_artikla, a.jedinicna_cijena,
               j.naziv_jedinice_mjere,
               ROUND(s.kolicina * a.jedinicna_cijena, 2) AS iznos
        FROM stavka_racuna s
        JOIN artikl a ON s.id_artikla = a.id_artikla
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        WHERE s.id_racuna = ?
    """, (id,)).fetchall()
    ukupno = sum(s['iznos'] for s in stavke)
    db.close()

    if request.method == 'POST':
        prima = request.form['prima'].strip()
        subject = request.form.get('subject', '').strip() or f'R1 Račun br. {id}'
        poruka = request.form.get('poruka', '').strip()
        kopija = request.form.get('kopija', '').strip()

        if not prima:
            flash('E-mail adresa primatelja je obavezna.', 'danger')
            return render_template('racuni/email_forma.html', racun=racun, ukupno=ukupno)

        if not app.config.get('MAIL_USERNAME'):
            flash('SMTP nije konfiguriran. Postavite MAIL_USERNAME i MAIL_PASSWORD env varijable.', 'danger')
            return render_template('racuni/email_forma.html', racun=racun, ukupno=ukupno)

        try:
            pdf_bytes = generiraj_pdf_racun(racun, stavke, ukupno)
            filename = f'racun_{id}_{racun["datum_dospijeca"]}.pdf'

            recipients = [prima]
            if kopija:
                recipients.append(kopija)

            html_body = render_template('racuni/email_tijelo.html',
                                        racun=racun, ukupno=ukupno, poruka=poruka)
            msg = Message(subject=subject, recipients=recipients, html=html_body)
            msg.attach(filename, 'application/pdf', pdf_bytes)
            mail.send(msg)

            flash(f'Račun br. {id} uspješno poslan na {prima}.', 'success')
            return redirect(url_for('racun_detalj', id=id))
        except Exception as e:
            flash(f'Greška pri slanju e-maila: {e}', 'danger')

    return render_template('racuni/email_forma.html', racun=racun, ukupno=ukupno)

# ─── Izvještaji ───────────────────────────────────────────────────────────────

@app.route('/izvjestaji')
def izvjestaji():
    return render_template('izvjestaji/index.html')

@app.route('/izvjestaji/prodaja-kupci')
def izvjestaj_prodaja_kupci():
    db = get_db()
    kupci = db.execute("""
        SELECT k.id_kupca, k.naziv, k.adresa, k.broj_ziro_racuna,
               COUNT(DISTINCT r.id_racuna) AS broj_racuna,
               COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
        FROM kupac k
        LEFT JOIN r1_racun r ON k.id_kupca = r.id_kupca
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        GROUP BY k.id_kupca
        ORDER BY ukupno DESC
    """).fetchall()
    racuni_po_kupcu = {}
    for k in kupci:
        racuni_po_kupcu[k['id_kupca']] = db.execute("""
            SELECT r.id_racuna, r.datum_dospijeca, z.ime_i_prezime AS zaposlenik,
                   COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS iznos
            FROM r1_racun r
            JOIN zaposlenik z ON r.id_zaposlenika = z.id_zaposlenika
            LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
            LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
            WHERE r.id_kupca = ?
            GROUP BY r.id_racuna ORDER BY r.datum_dospijeca
        """, (k['id_kupca'],)).fetchall()
    ukupno_sve = sum(k['ukupno'] for k in kupci)
    db.close()
    return render_template('izvjestaji/prodaja_kupci.html',
                           kupci=kupci, racuni_po_kupcu=racuni_po_kupcu,
                           ukupno_sve=ukupno_sve, danas=date.today())

@app.route('/izvjestaji/prodaja-artikli')
def izvjestaj_prodaja_artikli():
    db = get_db()
    artikli = db.execute("""
        SELECT a.id_artikla, a.naziv, a.vrsta_artikla, a.jedinicna_cijena,
               j.naziv_jedinice_mjere,
               COALESCE(SUM(s.kolicina), 0) AS ukupna_kolicina,
               COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupan_prihod,
               COUNT(DISTINCT s.id_racuna) AS broj_racuna
        FROM artikl a
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        LEFT JOIN stavka_racuna s ON a.id_artikla = s.id_artikla
        GROUP BY a.id_artikla
        ORDER BY ukupan_prihod DESC
    """).fetchall()
    ukupno_prihod = sum(a['ukupan_prihod'] for a in artikli)
    db.close()
    return render_template('izvjestaji/prodaja_artikli.html',
                           artikli=artikli, ukupno_prihod=ukupno_prihod, danas=date.today())

@app.route('/izvjestaji/zaposlenici')
def izvjestaj_zaposlenici():
    db = get_db()
    zaposlenici = db.execute("""
        SELECT z.id_zaposlenika, z.ime_i_prezime, z.kontakt_telefon,
               COUNT(DISTINCT r.id_racuna) AS broj_racuna,
               COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupna_vrijednost
        FROM zaposlenik z
        LEFT JOIN r1_racun r ON z.id_zaposlenika = r.id_zaposlenika
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        GROUP BY z.id_zaposlenika
        ORDER BY ukupna_vrijednost DESC
    """).fetchall()
    racuni_po_zaposleniku = {}
    for z in zaposlenici:
        racuni_po_zaposleniku[z['id_zaposlenika']] = db.execute("""
            SELECT r.id_racuna, r.datum_dospijeca, k.naziv AS kupac,
                   COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS iznos
            FROM r1_racun r
            JOIN kupac k ON r.id_kupca = k.id_kupca
            LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
            LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
            WHERE r.id_zaposlenika = ?
            GROUP BY r.id_racuna ORDER BY r.datum_dospijeca
        """, (z['id_zaposlenika'],)).fetchall()
    ukupno_sve = sum(z['ukupna_vrijednost'] for z in zaposlenici)
    db.close()
    return render_template('izvjestaji/zaposlenici_izvjestaj.html',
                           zaposlenici=zaposlenici, racuni_po_zaposleniku=racuni_po_zaposleniku,
                           ukupno_sve=ukupno_sve, danas=date.today())

# ─── Grafikoni ────────────────────────────────────────────────────────────────

@app.route('/grafikoni')
def grafikoni():
    db = get_db()
    top_kupci = db.execute("""
        SELECT k.naziv, COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
        FROM kupac k
        LEFT JOIN r1_racun r ON k.id_kupca = r.id_kupca
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        GROUP BY k.id_kupca ORDER BY ukupno DESC LIMIT 6
    """).fetchall()
    vrste = db.execute("""
        SELECT COALESCE(NULLIF(a.vrsta_artikla,''), 'Ostalo') AS vrsta,
               COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
        FROM artikl a
        LEFT JOIN stavka_racuna s ON a.id_artikla = s.id_artikla
        GROUP BY vrsta ORDER BY ukupno DESC
    """).fetchall()
    prihod_po_mjesecu = db.execute("""
        SELECT strftime('%Y-%m', r.datum_dospijeca) AS mjesec,
               COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno
        FROM r1_racun r
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        GROUP BY strftime('%Y-%m', r.datum_dospijeca)
        ORDER BY mjesec LIMIT 12
    """).fetchall()
    db.close()
    return render_template('grafikoni/index.html',
                           top_kupci=json.dumps([{'naziv': r['naziv'], 'ukupno': round(r['ukupno'], 2)} for r in top_kupci]),
                           vrste=json.dumps([{'vrsta': r['vrsta'], 'ukupno': round(r['ukupno'], 2)} for r in vrste]),
                           prihod_po_mjesecu=json.dumps([{'mjesec': r['mjesec'], 'ukupno': round(r['ukupno'], 2)} for r in prihod_po_mjesecu]))

# ─── REST API ─────────────────────────────────────────────────────────────────

@app.route('/api/racuni')
def api_racuni():
    db = get_db()
    racuni = db.execute("""
        SELECT r.id_racuna, r.datum_dospijeca,
               k.naziv AS kupac, k.adresa AS kupac_adresa,
               z.ime_i_prezime AS zaposlenik,
               COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS ukupno,
               COUNT(s.id_stavke) AS broj_stavki
        FROM r1_racun r
        JOIN kupac k ON r.id_kupca = k.id_kupca
        JOIN zaposlenik z ON r.id_zaposlenika = z.id_zaposlenika
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        GROUP BY r.id_racuna ORDER BY r.datum_dospijeca DESC
    """).fetchall()
    db.close()
    return jsonify([dict(r) for r in racuni])

@app.route('/api/racuni/<int:id>')
def api_racun_detalj(id):
    db = get_db()
    racun = db.execute("""
        SELECT r.id_racuna, r.datum_dospijeca,
               k.id_kupca, k.naziv AS kupac, k.adresa, k.broj_ziro_racuna, k.broj_telefona,
               z.id_zaposlenika, z.ime_i_prezime AS zaposlenik, z.kontakt_telefon
        FROM r1_racun r
        JOIN kupac k ON r.id_kupca = k.id_kupca
        JOIN zaposlenik z ON r.id_zaposlenika = z.id_zaposlenika
        WHERE r.id_racuna = ?
    """, (id,)).fetchone()
    if not racun:
        return jsonify({'greska': 'Račun nije pronađen'}), 404
    stavke = db.execute("""
        SELECT s.id_stavke, a.naziv AS artikl, a.vrsta_artikla,
               j.naziv_jedinice_mjere, s.kolicina, a.jedinicna_cijena,
               ROUND(s.kolicina * a.jedinicna_cijena, 2) AS iznos
        FROM stavka_racuna s
        JOIN artikl a ON s.id_artikla = a.id_artikla
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        WHERE s.id_racuna = ?
    """, (id,)).fetchall()
    db.close()
    result = dict(racun)
    result['stavke'] = [dict(s) for s in stavke]
    result['ukupno'] = round(sum(s['iznos'] for s in stavke), 2)
    return jsonify(result)

@app.route('/api/kupci')
def api_kupci():
    db = get_db()
    kupci = db.execute("""
        SELECT k.id_kupca, k.naziv, k.adresa, k.broj_telefona, k.broj_ziro_racuna,
               COUNT(DISTINCT r.id_racuna) AS broj_racuna,
               ROUND(COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0), 2) AS ukupna_potrosnja
        FROM kupac k
        LEFT JOIN r1_racun r ON k.id_kupca = r.id_kupca
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        GROUP BY k.id_kupca ORDER BY ukupna_potrosnja DESC
    """).fetchall()
    db.close()
    return jsonify([dict(k) for k in kupci])

@app.route('/api/artikli')
def api_artikli():
    db = get_db()
    artikli = db.execute("""
        SELECT a.id_artikla, a.naziv, a.vrsta_artikla, a.jedinicna_cijena,
               j.naziv_jedinice_mjere,
               ROUND(COALESCE(SUM(s.kolicina), 0), 2) AS ukupno_prodano,
               ROUND(COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0), 2) AS ukupan_prihod
        FROM artikl a
        JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
        LEFT JOIN stavka_racuna s ON a.id_artikla = s.id_artikla
        GROUP BY a.id_artikla ORDER BY a.naziv
    """).fetchall()
    db.close()
    return jsonify([dict(a) for a in artikli])

@app.route('/api/statistike')
def api_statistike():
    db = get_db()
    ukupna = db.execute("""
        SELECT ROUND(COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0), 2)
        FROM stavka_racuna s JOIN artikl a ON s.id_artikla = a.id_artikla
    """).fetchone()[0]
    prosjecna = db.execute("""
        SELECT ROUND(COALESCE(AVG(iznos), 0), 2) FROM (
            SELECT COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0) AS iznos
            FROM r1_racun r
            LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
            LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
            GROUP BY r.id_racuna
        )
    """).fetchone()[0]
    stats = {
        'broj_kupaca': db.execute("SELECT COUNT(*) FROM kupac").fetchone()[0],
        'broj_zaposlenika': db.execute("SELECT COUNT(*) FROM zaposlenik").fetchone()[0],
        'broj_artikala': db.execute("SELECT COUNT(*) FROM artikl").fetchone()[0],
        'broj_racuna': db.execute("SELECT COUNT(*) FROM r1_racun").fetchone()[0],
        'broj_stavki': db.execute("SELECT COUNT(*) FROM stavka_racuna").fetchone()[0],
        'ukupna_vrijednost_racuna': ukupna,
        'prosjecna_vrijednost_racuna': prosjecna,
    }
    db.close()
    return jsonify(stats)

@app.route('/api/top-kupci')
def api_top_kupci():
    n = request.args.get('n', 5, type=int)
    db = get_db()
    top = db.execute("""
        SELECT k.id_kupca, k.naziv, k.adresa,
               COUNT(DISTINCT r.id_racuna) AS broj_racuna,
               ROUND(COALESCE(SUM(s.kolicina * a.jedinicna_cijena), 0), 2) AS ukupna_potrosnja
        FROM kupac k
        LEFT JOIN r1_racun r ON k.id_kupca = r.id_kupca
        LEFT JOIN stavka_racuna s ON r.id_racuna = s.id_racuna
        LEFT JOIN artikl a ON s.id_artikla = a.id_artikla
        GROUP BY k.id_kupca ORDER BY ukupna_potrosnja DESC LIMIT ?
    """, (n,)).fetchall()
    db.close()
    return jsonify([dict(t) for t in top])

if __name__ == '__main__':
    if not os.path.exists(os.path.join(os.path.dirname(__file__), 'racun.db')):
        init_db()
    app.run(debug=True, port=5000)
