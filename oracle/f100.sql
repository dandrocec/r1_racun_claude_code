prompt --application/set_environment
set define off verify off feedback off
whenever sqlerror exit sql.sqlcode rollback
--
-- R1 Racun (Faktura) - Oracle APEX 24.2 MINIMAL SHELL
-- ====================================================
-- Ovaj f100.sql kreira PRAZNU APEX aplikaciju s:
--   - Aplikacija ID 100, alias FAKTURA, tema 42 (Universal Theme)
--   - Authentication: No Authentication (NATIVE_OPEN_DOOR)
--   - Globalna stranica 0 + prazna Pocetna stranica 1
-- Sve ostale stranice (Kupci, Artikli, Racuni ...) rade se
-- kroz App Builder > Create Page Wizard (upute u upute.txt).
--
-- Preduvjet: 01_schema.sql + 02_seed_data.sql vec pokrenuti.
-- Import:    App Builder > Import > odaberi ovaj file > Install.
--
prompt --application/set_environment
begin
wwv_flow_imp.import_begin(
 p_version_yyyy_mm_dd=>'2024.11.30'
,p_release=>'24.2.14'
,p_default_workspace_id=>0
,p_default_application_id=>777
,p_default_id_offset=>0
,p_default_owner=>wwv_flow_application_install.get_schema
);
end;
/
prompt --application/create_flow
begin
wwv_flow_imp.create_flow(
 p_id=>wwv_flow_imp.id(777)
,p_owner=>wwv_flow_application_install.get_schema
,p_alias=>'R1RACUN777'
,p_name=>'R1 Racun'
);
end;
/
prompt --application/shared_components/security/authentications/no_authentication
begin
wwv_flow_imp.create_authentication(
 p_id=>wwv_flow_imp.id(1000)
,p_name=>'No_Authentication'
,p_scheme_type=>'NATIVE_OPEN_DOOR'
);
end;
/
prompt --application/pages/page_00000
begin
wwv_flow_imp_page.create_page(
 p_id=>0
,p_name=>'Global Page'
,p_page_mode=>'NORMAL'
,p_step_title=>'Global Page'
,p_reload_on_submit=>'A'
,p_warn_on_unsaved_changes=>'N'
,p_autocomplete_on_off=>'OFF'
);
end;
/
prompt --application/pages/page_00001
begin
wwv_flow_imp_page.create_page(
 p_id=>1
,p_name=>'Pocetna'
,p_step_title=>'Pocetna'
,p_reload_on_submit=>'A'
,p_warn_on_unsaved_changes=>'N'
,p_autocomplete_on_off=>'OFF'
);
end;
/
prompt --application/end_environment
begin
wwv_flow_imp.import_end(p_auto_install_sup_obj=>nvl(wwv_flow_application_install.get_auto_install_sup_obj,false));
commit;
end;
/
