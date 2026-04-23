-- =============================================================================
-- R1 Račun — Testni podaci (seed data)
-- Pokrenuti NAKON 01_schema.sql
-- Oracle APEX cloud 24.2 (apex.oracle.com)
-- =============================================================================

-- Jedinice mjere
INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES ('komad');
INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES ('kilogram');
INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES ('litra');
INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES ('metar');
INSERT INTO jedinica_mjere (naziv_jedinice_mjere) VALUES ('sat');

-- Kupci
INSERT INTO kupac (naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES
  ('Tehnomedia d.o.o.', 'Ilica 10, Zagreb',          '01 234 5678',  'HR1210010051863000160');
INSERT INTO kupac (naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES
  ('Gradnja Plus d.d.', 'Vukovarska 50, Split',       '021 345 6789', 'HR6823400091110547672');
INSERT INTO kupac (naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES
  ('Eko Vrt j.d.o.o.', 'Kapucinska 12, Osijek',      '031 456 7890', 'HR3324840081105681243');
INSERT INTO kupac (naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES
  ('Auto Servis Krešo', 'Varaždinska 3, Varaždin',   '042 567 8901', 'HR7625000091101234567');
INSERT INTO kupac (naziv, adresa, broj_telefona, broj_ziro_racuna) VALUES
  ('Restoran Dubrovnik', 'Stradun 1, Dubrovnik',      '020 678 9012', 'HR9124840081234567890');

-- Zaposlenici
INSERT INTO zaposlenik (ime_i_prezime, kontakt_telefon) VALUES ('Ana Horvat',       '091 111 2233');
INSERT INTO zaposlenik (ime_i_prezime, kontakt_telefon) VALUES ('Marko Kovačević',  '092 222 3344');
INSERT INTO zaposlenik (ime_i_prezime, kontakt_telefon) VALUES ('Petra Novak',       '098 333 4455');
INSERT INTO zaposlenik (ime_i_prezime, kontakt_telefon) VALUES ('Ivan Babić',        '099 444 5566');

-- Artikli (referenca na jedinice po nazivu)
INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Laptop Dell Inspiron', 'Elektronika', 4999.00, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'komad';

INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Miš bežični Logitech', 'Elektronika', 149.00, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'komad';

INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Papir A4 500 listova', 'Uredski materijal', 29.50, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'komad';

INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Cementni mort', 'Građevinski materijal', 18.00, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'kilogram';

INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Motorno ulje 5W-40', 'Automobilski dijelovi', 85.00, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'litra';

INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Bakrena cijev 22mm', 'Instalacijski materijal', 45.00, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'metar';

INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Servisni sat tehničara', 'Usluga', 250.00, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'sat';

INSERT INTO artikl (naziv, vrsta_artikla, jedinicna_cijena, id_jedinice_mjere)
    SELECT 'Monitor 24" Full HD', 'Elektronika', 1899.00, id_jedinice_mjere
    FROM   jedinica_mjere WHERE naziv_jedinice_mjere = 'komad';

-- =============================================================================
-- Računi i stavke (DECLARE blok radi RETURNING)
-- =============================================================================
DECLARE
    v_r1  NUMBER;  v_r2  NUMBER;  v_r3  NUMBER;
    v_r4  NUMBER;  v_r5  NUMBER;  v_r6  NUMBER;

    -- ID-evi artikala
    v_laptop   NUMBER;  v_mis      NUMBER;  v_papir   NUMBER;
    v_cement   NUMBER;  v_ulje     NUMBER;  v_cijev   NUMBER;
    v_servis   NUMBER;  v_monitor  NUMBER;
BEGIN
    -- Dohvat ID-eva artikala
    SELECT id_artikla INTO v_laptop  FROM artikl WHERE naziv = 'Laptop Dell Inspiron';
    SELECT id_artikla INTO v_mis     FROM artikl WHERE naziv = 'Miš bežični Logitech';
    SELECT id_artikla INTO v_papir   FROM artikl WHERE naziv = 'Papir A4 500 listova';
    SELECT id_artikla INTO v_cement  FROM artikl WHERE naziv = 'Cementni mort';
    SELECT id_artikla INTO v_ulje    FROM artikl WHERE naziv = 'Motorno ulje 5W-40';
    SELECT id_artikla INTO v_cijev   FROM artikl WHERE naziv = 'Bakrena cijev 22mm';
    SELECT id_artikla INTO v_servis  FROM artikl WHERE naziv = 'Servisni sat tehničara';
    SELECT id_artikla INTO v_monitor FROM artikl WHERE naziv = 'Monitor 24" Full HD';

    -- ── Račun 1: Tehnomedia — Laptop x2, Miš x3, Papir x10
    INSERT INTO r1_racun (datum_izdavanja, datum_dospijeca, id_kupca, id_zaposlenika)
    VALUES (DATE '2026-04-01', DATE '2026-05-01', 1, 1)
    RETURNING id_racuna INTO v_r1;

    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r1, v_laptop,  2);
    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r1, v_mis,     3);
    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r1, v_papir,  10);

    -- ── Račun 2: Gradnja Plus — Cement x50, Bakrena cijev x20
    INSERT INTO r1_racun (datum_izdavanja, datum_dospijeca, id_kupca, id_zaposlenika)
    VALUES (DATE '2026-04-05', DATE '2026-05-10', 2, 2)
    RETURNING id_racuna INTO v_r2;

    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r2, v_cement, 50);
    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r2, v_cijev,  20);

    -- ── Račun 3: Eko Vrt — Papir x5, Servis x8
    INSERT INTO r1_racun (datum_izdavanja, datum_dospijeca, id_kupca, id_zaposlenika)
    VALUES (DATE '2026-04-10', DATE '2026-05-15', 3, 1)
    RETURNING id_racuna INTO v_r3;

    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r3, v_papir,   5);
    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r3, v_servis,  8);

    -- ── Račun 4: Auto Servis Krešo — Ulje x4, Servis x2
    INSERT INTO r1_racun (datum_izdavanja, datum_dospijeca, id_kupca, id_zaposlenika)
    VALUES (DATE '2026-04-12', DATE '2026-05-20', 4, 3)
    RETURNING id_racuna INTO v_r4;

    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r4, v_ulje,    4);
    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r4, v_servis,  2);

    -- ── Račun 5: Restoran Dubrovnik — Laptop x1, Monitor x2
    INSERT INTO r1_racun (datum_izdavanja, datum_dospijeca, id_kupca, id_zaposlenika)
    VALUES (DATE '2026-04-15', DATE '2026-06-01', 5, 4)
    RETURNING id_racuna INTO v_r5;

    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r5, v_laptop,  1);
    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r5, v_monitor, 2);

    -- ── Račun 6: Tehnomedia — Miš x5, Papir x20
    INSERT INTO r1_racun (datum_izdavanja, datum_dospijeca, id_kupca, id_zaposlenika)
    VALUES (DATE '2026-04-20', DATE '2026-06-05', 1, 2)
    RETURNING id_racuna INTO v_r6;

    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r6, v_mis,    5);
    INSERT INTO stavka_racuna (id_racuna, id_artikla, kolicina) VALUES (v_r6, v_papir, 20);

    COMMIT;
    DBMS_OUTPUT.PUT_LINE('Seed podaci uspješno uneseni.');
END;
/

-- =============================================================================
-- Provjera
-- =============================================================================
SELECT 'jedinica_mjere' AS tablica, COUNT(*) AS ukupno FROM jedinica_mjere UNION ALL
SELECT 'kupac',          COUNT(*) FROM kupac           UNION ALL
SELECT 'zaposlenik',     COUNT(*) FROM zaposlenik       UNION ALL
SELECT 'artikl',         COUNT(*) FROM artikl           UNION ALL
SELECT 'r1_racun',       COUNT(*) FROM r1_racun         UNION ALL
SELECT 'stavka_racuna',  COUNT(*) FROM stavka_racuna
ORDER BY 1;
