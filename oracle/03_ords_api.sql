-- =============================================================================
-- R1 Račun — ORDS REST API definicija
-- Oracle APEX cloud 24.2 (apex.oracle.com)
-- Pokrenuti u: SQL Workshop > SQL Scripts
--
-- Nakon pokretanja, endpointu se pristupa na:
-- https://apex.oracle.com/ords/<workspace>/<schema>/r1racun/<endpoint>
-- =============================================================================

-- Brisanje modula ako već postoji
BEGIN
  ORDS.DELETE_MODULE(p_module_name => 'r1racun');
EXCEPTION
  WHEN OTHERS THEN NULL;
END;
/

BEGIN
  -- ══════════════════════════════════════════════════════════════════════════
  -- MODULE
  -- ══════════════════════════════════════════════════════════════════════════
  ORDS.DEFINE_MODULE(
    p_module_name    => 'r1racun',
    p_base_path      => '/r1racun/',
    p_items_per_page => 50,
    p_status         => 'PUBLISHED',
    p_comments       => 'R1 Račun REST API v1.0'
  );

  -- ══════════════════════════════════════════════════════════════════════════
  -- GET /r1racun/racuni[?datum_od=YYYY-MM-DD&datum_do=YYYY-MM-DD]
  -- Lista računa s opcionalnim filtrom po datumu
  -- ══════════════════════════════════════════════════════════════════════════
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'r1racun',
    p_pattern     => 'racuni',
    p_comments    => 'Lista svih računa'
  );
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'r1racun',
    p_pattern        => 'racuni',
    p_method         => 'GET',
    p_source_type    => ORDS.source_type_collection_feed,
    p_items_per_page => 50,
    p_source         => q'[
      SELECT
        r.id_racuna,
        TO_CHAR(r.datum_izdavanja, 'YYYY-MM-DD')           AS datum_izdavanja,
        TO_CHAR(r.datum_dospijeca, 'YYYY-MM-DD')           AS datum_dospijeca,
        k.naziv                                             AS kupac,
        k.adresa                                            AS kupac_adresa,
        z.ime_i_prezime                                     AS zaposlenik,
        ROUND(NVL(SUM(s.kolicina * a.jedinicna_cijena),0), 2) AS ukupno_eur,
        r.storniran,
        TO_CHAR(r.datum_storna, 'YYYY-MM-DD')              AS datum_storna,
        r.razlog_storna
      FROM r1_racun r
      JOIN kupac              k  ON r.id_kupca       = k.id_kupca
      JOIN zaposlenik         z  ON r.id_zaposlenika = z.id_zaposlenika
      LEFT JOIN stavka_racuna s  ON s.id_racuna      = r.id_racuna
      LEFT JOIN artikl        a  ON s.id_artikla     = a.id_artikla
      WHERE (:datum_od IS NULL
             OR r.datum_izdavanja >= TO_DATE(:datum_od, 'YYYY-MM-DD'))
        AND (:datum_do IS NULL
             OR r.datum_izdavanja <= TO_DATE(:datum_do, 'YYYY-MM-DD'))
      GROUP BY r.id_racuna, r.datum_izdavanja, r.datum_dospijeca,
               k.naziv, k.adresa, z.ime_i_prezime,
               r.storniran, r.datum_storna, r.razlog_storna
      ORDER BY r.datum_izdavanja DESC
    ]',
    p_comments => 'Vraća listu računa; query params: datum_od, datum_do (YYYY-MM-DD)'
  );

  -- ══════════════════════════════════════════════════════════════════════════
  -- GET /r1racun/racuni/:id
  -- Detalj jednog računa s stavkama (nested cursor)
  -- ══════════════════════════════════════════════════════════════════════════
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'r1racun',
    p_pattern     => 'racuni/:id',
    p_comments    => 'Detalj računa po ID-u'
  );
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'r1racun',
    p_pattern        => 'racuni/:id',
    p_method         => 'GET',
    p_source_type    => ORDS.source_type_collection_item,
    p_source         => q'[
      SELECT
        r.id_racuna,
        TO_CHAR(r.datum_izdavanja, 'DD.MM.YYYY')            AS datum_izdavanja,
        TO_CHAR(r.datum_dospijeca, 'DD.MM.YYYY')            AS datum_dospijeca,
        k.naziv                                              AS kupac,
        k.adresa                                             AS kupac_adresa,
        k.broj_telefona,
        k.broj_ziro_racuna,
        z.ime_i_prezime                                      AS zaposlenik,
        z.kontakt_telefon                                    AS zaposlenik_tel,
        ROUND(NVL(
          (SELECT SUM(s2.kolicina * a2.jedinicna_cijena)
           FROM stavka_racuna s2 JOIN artikl a2 ON s2.id_artikla = a2.id_artikla
           WHERE s2.id_racuna = r.id_racuna), 0), 2)         AS ukupno_eur,
        r.storniran,
        TO_CHAR(r.datum_storna, 'DD.MM.YYYY')               AS datum_storna,
        r.razlog_storna,
        CURSOR(
          SELECT
            s.id_stavke,
            a.naziv                                          AS artikl,
            a.vrsta_artikla,
            j.naziv_jedinice_mjere,
            s.kolicina,
            a.jedinicna_cijena                               AS cijena_eur,
            ROUND(s.kolicina * a.jedinicna_cijena, 2)        AS iznos_eur
          FROM stavka_racuna  s
          JOIN artikl         a ON s.id_artikla       = a.id_artikla
          JOIN jedinica_mjere j ON a.id_jedinice_mjere = j.id_jedinice_mjere
          WHERE s.id_racuna = r.id_racuna
          ORDER BY s.id_stavke
        ) AS stavke
      FROM r1_racun    r
      JOIN kupac       k ON r.id_kupca       = k.id_kupca
      JOIN zaposlenik  z ON r.id_zaposlenika = z.id_zaposlenika
      WHERE r.id_racuna = :id
    ]',
    p_comments => 'Vraća jedan račun s listom stavki'
  );

  -- ══════════════════════════════════════════════════════════════════════════
  -- GET /r1racun/kupci
  -- Lista kupaca s agregiranom statistikom
  -- ══════════════════════════════════════════════════════════════════════════
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'r1racun',
    p_pattern     => 'kupci',
    p_comments    => 'Lista kupaca s potrošnjom'
  );
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'r1racun',
    p_pattern        => 'kupci',
    p_method         => 'GET',
    p_source_type    => ORDS.source_type_collection_feed,
    p_source         => q'[
      SELECT
        k.id_kupca,
        k.naziv,
        k.adresa,
        k.broj_telefona,
        k.broj_ziro_racuna,
        COUNT(DISTINCT r.id_racuna)                          AS broj_racuna,
        ROUND(NVL(SUM(s.kolicina * a.jedinicna_cijena), 0), 2) AS ukupna_potrosnja_eur
      FROM kupac k
      LEFT JOIN r1_racun       r ON r.id_kupca   = k.id_kupca AND r.storniran = 0
      LEFT JOIN stavka_racuna  s ON s.id_racuna  = r.id_racuna
      LEFT JOIN artikl         a ON s.id_artikla = a.id_artikla
      GROUP BY k.id_kupca, k.naziv, k.adresa, k.broj_telefona, k.broj_ziro_racuna
      ORDER BY ukupna_potrosnja_eur DESC
    ]',
    p_comments => 'Kupci sortirani po ukupnoj potrošnji'
  );

  -- ══════════════════════════════════════════════════════════════════════════
  -- GET /r1racun/artikli
  -- Lista artikala s prodajnom statistikom
  -- ══════════════════════════════════════════════════════════════════════════
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'r1racun',
    p_pattern     => 'artikli',
    p_comments    => 'Lista artikala s prihodom'
  );
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'r1racun',
    p_pattern        => 'artikli',
    p_method         => 'GET',
    p_source_type    => ORDS.source_type_collection_feed,
    p_source         => q'[
      SELECT
        a.id_artikla,
        a.naziv,
        a.vrsta_artikla,
        a.jedinicna_cijena                                   AS cijena_eur,
        j.naziv_jedinice_mjere,
        ROUND(NVL(SUM(s.kolicina), 0), 3)                   AS ukupno_prodano,
        ROUND(NVL(SUM(s.kolicina * a.jedinicna_cijena), 0), 2) AS ukupni_prihod_eur
      FROM artikl         a
      JOIN jedinica_mjere j  ON a.id_jedinice_mjere = j.id_jedinice_mjere
      LEFT JOIN stavka_racuna s ON s.id_artikla     = a.id_artikla
      LEFT JOIN r1_racun       r ON s.id_racuna     = r.id_racuna AND r.storniran = 0
      GROUP BY a.id_artikla, a.naziv, a.vrsta_artikla,
               a.jedinicna_cijena, j.naziv_jedinice_mjere
      ORDER BY ukupni_prihod_eur DESC
    ]',
    p_comments => 'Artikli sortirani po ukupnom prihodu'
  );

  -- ══════════════════════════════════════════════════════════════════════════
  -- GET /r1racun/statistike
  -- Opće statistike sustava
  -- ══════════════════════════════════════════════════════════════════════════
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'r1racun',
    p_pattern     => 'statistike',
    p_comments    => 'Opće statistike aplikacije'
  );
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'r1racun',
    p_pattern        => 'statistike',
    p_method         => 'GET',
    p_source_type    => ORDS.source_type_collection_item,
    p_source         => q'[
      SELECT
        (SELECT COUNT(*) FROM r1_racun)                      AS ukupno_racuna,
        (SELECT COUNT(*) FROM r1_racun WHERE storniran = 0)  AS aktivnih_racuna,
        (SELECT COUNT(*) FROM r1_racun WHERE storniran = 1)  AS storniranih_racuna,
        (SELECT COUNT(*) FROM kupac)                         AS ukupno_kupaca,
        (SELECT COUNT(*) FROM zaposlenik)                    AS ukupno_zaposlenika,
        (SELECT COUNT(*) FROM artikl)                        AS ukupno_artikala,
        ROUND(
          (SELECT NVL(SUM(s.kolicina * a.jedinicna_cijena), 0)
           FROM stavka_racuna s
           JOIN artikl   a ON s.id_artikla = a.id_artikla
           JOIN r1_racun r ON s.id_racuna  = r.id_racuna
           WHERE r.storniran = 0), 2)                        AS ukupni_prihod_eur,
        ROUND(
          (SELECT NVL(AVG(iznos), 0) FROM (
             SELECT SUM(s.kolicina * a.jedinicna_cijena) AS iznos
             FROM stavka_racuna s
             JOIN artikl   a ON s.id_artikla = a.id_artikla
             JOIN r1_racun r ON s.id_racuna  = r.id_racuna
             WHERE r.storniran = 0
             GROUP BY s.id_racuna
           )), 2)                                            AS prosjek_racuna_eur
      FROM dual
    ]',
    p_comments => 'Agregirne statistike cijelog sustava'
  );

  -- ══════════════════════════════════════════════════════════════════════════
  -- GET /r1racun/top-kupci[?n=5]
  -- Top N kupaca po potrošnji
  -- ══════════════════════════════════════════════════════════════════════════
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'r1racun',
    p_pattern     => 'top-kupci',
    p_comments    => 'Top N kupaca po potrošnji (query param n, default 5)'
  );
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'r1racun',
    p_pattern        => 'top-kupci',
    p_method         => 'GET',
    p_source_type    => ORDS.source_type_collection_feed,
    p_source         => q'[
      SELECT *
      FROM (
        SELECT
          k.naziv,
          COUNT(DISTINCT r.id_racuna)                          AS broj_racuna,
          ROUND(NVL(SUM(s.kolicina * a.jedinicna_cijena), 0), 2) AS ukupna_potrosnja_eur
        FROM kupac k
        LEFT JOIN r1_racun       r ON r.id_kupca   = k.id_kupca AND r.storniran = 0
        LEFT JOIN stavka_racuna  s ON s.id_racuna  = r.id_racuna
        LEFT JOIN artikl         a ON s.id_artikla = a.id_artikla
        GROUP BY k.naziv
        ORDER BY ukupna_potrosnja_eur DESC
      )
      WHERE ROWNUM <= NVL(:n, 5)
    ]',
    p_comments => 'Vraća top N kupaca (query param n=5)'
  );

  COMMIT;
  DBMS_OUTPUT.PUT_LINE('ORDS REST modul r1racun uspješno kreiran.');
END;
/

-- =============================================================================
-- Provjera kreiranih endpointa
-- =============================================================================
SELECT
    m.module_name,
    m.uri_prefix,
    m.status,
    t.uri_template,
    h.method
FROM user_ords_modules   m
JOIN user_ords_templates t ON t.module_id = m.id
JOIN user_ords_handlers  h ON h.template_id = t.id
WHERE m.module_name = 'r1racun'
ORDER BY t.uri_template, h.method;
