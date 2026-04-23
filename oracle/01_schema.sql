-- =============================================================================
-- R1 Račun — Oracle shema
-- Oracle APEX cloud 24.2 (apex.oracle.com)
-- Pokrenuti u: SQL Workshop > SQL Scripts  (ili SQL Commands)
-- =============================================================================

-- Sigurno brisanje postojećih tablica (redoslijed: child → parent)
BEGIN
  FOR t IN (
    SELECT table_name FROM user_tables
    WHERE  table_name IN (
             'STAVKA_RACUNA','R1_RACUN','ARTIKL',
             'KUPAC','ZAPOSLENIK','JEDINICA_MJERE')
    ORDER BY CASE table_name
               WHEN 'STAVKA_RACUNA'  THEN 1
               WHEN 'R1_RACUN'       THEN 2
               WHEN 'ARTIKL'         THEN 3
               WHEN 'KUPAC'          THEN 4
               WHEN 'ZAPOSLENIK'     THEN 5
               WHEN 'JEDINICA_MJERE' THEN 6
             END
  ) LOOP
    EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name
                      || ' CASCADE CONSTRAINTS PURGE';
  END LOOP;
END;
/

-- =============================================================================
-- T A B L I C E
-- =============================================================================

CREATE TABLE jedinica_mjere (
    id_jedinice_mjere     NUMBER          GENERATED ALWAYS AS IDENTITY
                                          CONSTRAINT pk_jedinica_mjere PRIMARY KEY,
    naziv_jedinice_mjere  VARCHAR2(50)    NOT NULL
);

-- ----------------------------------------------------------------------------

CREATE TABLE kupac (
    id_kupca              NUMBER          GENERATED ALWAYS AS IDENTITY
                                          CONSTRAINT pk_kupac PRIMARY KEY,
    naziv                 VARCHAR2(200)   NOT NULL,
    adresa                VARCHAR2(300),
    broj_telefona         VARCHAR2(50),
    broj_ziro_racuna      VARCHAR2(50)
);

-- ----------------------------------------------------------------------------

CREATE TABLE zaposlenik (
    id_zaposlenika        NUMBER          GENERATED ALWAYS AS IDENTITY
                                          CONSTRAINT pk_zaposlenik PRIMARY KEY,
    ime_i_prezime         VARCHAR2(200)   NOT NULL,
    kontakt_telefon       VARCHAR2(50)
);

-- ----------------------------------------------------------------------------

CREATE TABLE artikl (
    id_artikla            NUMBER          GENERATED ALWAYS AS IDENTITY
                                          CONSTRAINT pk_artikl PRIMARY KEY,
    naziv                 VARCHAR2(200)   NOT NULL,
    vrsta_artikla         VARCHAR2(100),
    jedinicna_cijena      NUMBER(10,2)    NOT NULL,
    id_jedinice_mjere     NUMBER          NOT NULL,
    CONSTRAINT fk_artikl_jedinica FOREIGN KEY (id_jedinice_mjere)
        REFERENCES jedinica_mjere(id_jedinice_mjere)
);

-- ----------------------------------------------------------------------------

CREATE TABLE r1_racun (
    id_racuna             NUMBER          GENERATED ALWAYS AS IDENTITY
                                          CONSTRAINT pk_r1_racun PRIMARY KEY,
    datum_izdavanja       DATE            DEFAULT SYSDATE NOT NULL,
    datum_dospijeca       DATE,
    id_kupca              NUMBER          NOT NULL,
    id_zaposlenika        NUMBER          NOT NULL,
    storniran             NUMBER(1)       DEFAULT 0 NOT NULL,
    datum_storna          DATE,
    razlog_storna         VARCHAR2(500),
    CONSTRAINT chk_storniran     CHECK (storniran IN (0,1)),
    CONSTRAINT fk_racun_kupac    FOREIGN KEY (id_kupca)
        REFERENCES kupac(id_kupca),
    CONSTRAINT fk_racun_zaposlenik FOREIGN KEY (id_zaposlenika)
        REFERENCES zaposlenik(id_zaposlenika)
);

-- ----------------------------------------------------------------------------

CREATE TABLE stavka_racuna (
    id_stavke             NUMBER          GENERATED ALWAYS AS IDENTITY
                                          CONSTRAINT pk_stavka_racuna PRIMARY KEY,
    id_racuna             NUMBER          NOT NULL,
    id_artikla            NUMBER          NOT NULL,
    kolicina              NUMBER(10,3)    NOT NULL,
    CONSTRAINT fk_stavka_racun   FOREIGN KEY (id_racuna)
        REFERENCES r1_racun(id_racuna) ON DELETE CASCADE,
    CONSTRAINT fk_stavka_artikl  FOREIGN KEY (id_artikla)
        REFERENCES artikl(id_artikla)
);

-- =============================================================================
-- I N D E K S I
-- =============================================================================

CREATE INDEX idx_artikl_jedinica  ON artikl(id_jedinice_mjere);
CREATE INDEX idx_racun_kupac      ON r1_racun(id_kupca);
CREATE INDEX idx_racun_zaposlenik ON r1_racun(id_zaposlenika);
CREATE INDEX idx_racun_datum      ON r1_racun(datum_izdavanja);
CREATE INDEX idx_stavka_racun     ON stavka_racuna(id_racuna);
CREATE INDEX idx_stavka_artikl    ON stavka_racuna(id_artikla);

-- =============================================================================
-- V I E W S  (koriste APEX izvještaji i grafikoni)
-- =============================================================================

CREATE OR REPLACE VIEW v_racun_pregled AS
SELECT
    r.id_racuna,
    TO_CHAR(r.datum_izdavanja,  'DD.MM.YYYY')  AS datum_izdavanja,
    TO_CHAR(r.datum_dospijeca,  'DD.MM.YYYY')  AS datum_dospijeca,
    r.datum_izdavanja                           AS datum_izdavanja_raw,
    k.naziv                                     AS kupac,
    k.adresa                                    AS kupac_adresa,
    k.broj_ziro_racuna,
    z.ime_i_prezime                             AS zaposlenik,
    NVL(SUM(s.kolicina * a.jedinicna_cijena),0) AS ukupno_eur,
    r.storniran,
    CASE r.storniran WHEN 1 THEN 'Da' ELSE 'Ne' END AS storno_oznaka,
    TO_CHAR(r.datum_storna, 'DD.MM.YYYY')       AS datum_storna,
    r.razlog_storna
FROM r1_racun r
JOIN kupac              k ON r.id_kupca       = k.id_kupca
JOIN zaposlenik         z ON r.id_zaposlenika = z.id_zaposlenika
LEFT JOIN stavka_racuna s ON s.id_racuna      = r.id_racuna
LEFT JOIN artikl        a ON s.id_artikla     = a.id_artikla
GROUP BY
    r.id_racuna, r.datum_izdavanja, r.datum_dospijeca,
    k.naziv, k.adresa, k.broj_ziro_racuna,
    z.ime_i_prezime, r.storniran,
    r.datum_storna, r.razlog_storna;

-- ----------------------------------------------------------------------------

CREATE OR REPLACE VIEW v_stavka_detalj AS
SELECT
    s.id_stavke,
    s.id_racuna,
    s.id_artikla,
    a.naziv                                       AS artikl,
    a.vrsta_artikla,
    j.naziv_jedinice_mjere,
    s.kolicina,
    a.jedinicna_cijena,
    ROUND(s.kolicina * a.jedinicna_cijena, 2)     AS iznos_eur
FROM stavka_racuna  s
JOIN artikl         a ON s.id_artikla       = a.id_artikla
JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere;

-- ----------------------------------------------------------------------------

CREATE OR REPLACE VIEW v_prodaja_po_kupcu AS
SELECT
    k.id_kupca,
    k.naziv                                              AS kupac,
    COUNT(DISTINCT r.id_racuna)                          AS broj_racuna,
    NVL(SUM(s.kolicina * a.jedinicna_cijena), 0)         AS ukupno_eur,
    ROUND(NVL(AVG(sub.iznos_racuna), 0), 2)              AS prosjek_racuna_eur
FROM kupac k
LEFT JOIN r1_racun       r   ON r.id_kupca    = k.id_kupca   AND r.storniran = 0
LEFT JOIN stavka_racuna  s   ON s.id_racuna   = r.id_racuna
LEFT JOIN artikl         a   ON s.id_artikla  = a.id_artikla
LEFT JOIN (
    SELECT s2.id_racuna, SUM(s2.kolicina * a2.jedinicna_cijena) AS iznos_racuna
    FROM stavka_racuna s2 JOIN artikl a2 ON s2.id_artikla = a2.id_artikla
    GROUP BY s2.id_racuna
) sub ON sub.id_racuna = r.id_racuna
GROUP BY k.id_kupca, k.naziv
ORDER BY ukupno_eur DESC;

-- ----------------------------------------------------------------------------

CREATE OR REPLACE VIEW v_prodaja_po_artiklu AS
SELECT
    a.id_artikla,
    a.naziv                                               AS artikl,
    a.vrsta_artikla,
    a.jedinicna_cijena,
    j.naziv_jedinice_mjere,
    NVL(SUM(s.kolicina), 0)                               AS ukupno_prodano,
    NVL(SUM(s.kolicina * a.jedinicna_cijena), 0)          AS ukupni_prihod_eur
FROM artikl         a
JOIN jedinica_mjere j  ON a.id_jedinice_mjere = j.id_jedinice_mjere
LEFT JOIN stavka_racuna s ON s.id_artikla = a.id_artikla
LEFT JOIN r1_racun       r ON s.id_racuna = r.id_racuna AND r.storniran = 0
GROUP BY a.id_artikla, a.naziv, a.vrsta_artikla, a.jedinicna_cijena, j.naziv_jedinice_mjere
ORDER BY ukupni_prihod_eur DESC;

-- ----------------------------------------------------------------------------

CREATE OR REPLACE VIEW v_prihod_po_mjesecu AS
SELECT
    TO_CHAR(r.datum_izdavanja, 'YYYY-MM')          AS mjesec,
    TO_CHAR(r.datum_izdavanja, 'MM/YYYY')          AS oznaka,
    COUNT(DISTINCT r.id_racuna)                     AS broj_racuna,
    NVL(SUM(s.kolicina * a.jedinicna_cijena), 0)   AS ukupno_eur
FROM r1_racun        r
LEFT JOIN stavka_racuna s ON s.id_racuna  = r.id_racuna
LEFT JOIN artikl        a ON s.id_artikla = a.id_artikla
WHERE r.storniran = 0
GROUP BY TO_CHAR(r.datum_izdavanja,'YYYY-MM'), TO_CHAR(r.datum_izdavanja,'MM/YYYY')
ORDER BY 1;

-- =============================================================================
-- K O M E N T A R I
-- =============================================================================

COMMENT ON TABLE  jedinica_mjere IS 'Jedinice mjere (komad, kg, litra, ...)';
COMMENT ON TABLE  kupac           IS 'Kupci — poslovni partneri';
COMMENT ON TABLE  zaposlenik      IS 'Zaposlenici koji izdaju račune';
COMMENT ON TABLE  artikl          IS 'Artikli i usluge s jediničnim cijenama u EUR';
COMMENT ON TABLE  r1_racun        IS 'R1 računi — nije dopušteno brisanje, samo storno';
COMMENT ON TABLE  stavka_racuna   IS 'Stavke pojedinog računa; CASCADE DELETE';

COMMIT;
