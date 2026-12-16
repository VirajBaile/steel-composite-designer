# Clause coverage, modules 1 to 5 (v0.15.0)

Checked against the full IRC:22-2015 text, Amendment No. 1 (2017), IRC:24-2010 and IRC:SP:120-2018, on
2026-12-16. Section sizes are inputs; this table is about which clauses the program applies, not about passing.

Status: **Checked** = computed with a verdict; **Stated** = shown as a record with the clause, no verdict needed;
**Partial** = applied with a stated limitation; **Not designed** = flagged as a warning, to be built.

## Module 1: Design data

| Clause | Provision | Status | Where |
|---|---|---|---|
| IRC:22 601.3 | Load combinations to IRC:6 | Stated | Forces are imported factored (Module 3) |
| IRC:22 601.4, Table 1 | γm0 1.10, γm1 1.25, γc 1.5, γs 1.15, studs/bolts/shop welds 1.25, site welds 1.5 | Checked | Check inputs, every module |
| IRC:22 Annex III.1 | Es 2.0e5, G 0.77e5, ν 0.3 | Checked | Design data inputs |
| IRC:22 Annex III.2 | Concrete minimum M25 | Checked (new) | `concrete_min` |
| IRC:22 Table III.1, IRC:112 Table 6.5 | fck, fctm, Ecm; aggregate factor 0.9 / 0.7 / 1.2 | Checked (aggregate new) | `fck`, `Ecm_aggregate` |
| IRC:22 603.2, 603.2.1 | Effective width, inner and outer girders | Checked | `b_eff_*` |
| IRC:22 603.2.2, Fig. 6b | Lo = 0.8 L1, 0.7 L2, 0.25 (L1 + L2), continuous | Stated (new) | `lo_continuous` |
| IRC:22 603.2.3 | Sagging: concrete, no rebar; hogging: rebar, no concrete | Partial | Sagging only; hogging with continuous girders |
| IRC:22 604.3 | m = Es/Ecm ≥ 7.5; Es/(0.5 Ecm) ≥ 15 | Checked (new) | `m_short_code`, `m_long_code` |
| IRC:22 601.1, 604.1.1 | Propped or un-propped construction | Checked (new) | `construction` input; propped skips the bare-steel stage |
| IRC:22 603.3.1 | Overturning 1.30, sliding 1.25 | Not designed | Substructure and bearings, outside this program |
| Scope | Continuous or curved layout | Not designed (warned, new) | `not_designed` |

## Module 2 (forces) and Module 3 (classification, properties)

| Clause | Provision | Status | Where |
|---|---|---|---|
| IRC:22 601.1, 603.3.3(1), 604.3 | Load history: steel, long-term, short-term stages | Checked | Permanent rows by stage |
| IRC:22 603.1 | Hogging: fctk,0.05 check, 15 % cracked length, 40 fct/fck % redistribution | Not designed | Continuous girders (later) |
| IRC:22 603.1.1 (Amd 1) | Class 4: deduct width beyond semi-compact limit, design as Semi-Compact | Checked: web (Fig. 4b) and, new, top flange in construction | `class_top_flange`, `steel_md` |
| IRC:22 603.1.2(1), Table 2 note d | Least favourable element governs | Checked | `classify_section` |
| IRC:22 603.1.3(1) | Flange restrained by studs to 606.9 is Class 1 | Checked | Composite stage; spacing checked in Module 8 |
| IRC:22 603.1.3(3), Fig. 4a | Class 3 web, Class 1/2 flanges: 20εtw + 20εtw | Checked | `plastic_mp` |
| IRC:22 603.1.3(4), Fig. 4b (Amd 1) | Slender web effective depth dc(eff) | Checked | `effective_web` |
| IRC:22 Table 2 | Outstand and web limits | Checked | `class_*` |
| IRC:22 Table 2, IRC:24 Note 5 | Web "generally": r1, r2 from the average axial stress | Partial | N = 0 assumed; any N entered is warned |
| IRC:22 603.4, Annex I.4 | Hybrid sections, Rh | Stated (new) | `hybrid_rh` (one grade, Rh = 1.0) |

## Module 4: ULS flexure

| Clause | Provision | Status | Where |
|---|---|---|---|
| IRC:22 Annex I.1.1, Table I.1 | Mp, PNA cases 1 to 3; η, λ incl. fck > 60 | Checked | `plastic_mp` |
| IRC:22 Annex I.1.2 | Partial shear connection | Stated (new) | `shear_connection`: full connection assumed, Module 8 checks it |
| IRC:22 Annex I.2 | Non-compact (semi-compact) steel section | Checked | Revised section |
| IRC:22 Annex I.3, Tables I.2, I.3 | Hogging capacity | Not designed | Warned when a hogging moment is entered |
| IRC:22 603.3.3.1, Annex I.5 (Amd 1: IRC:24 509.2.2, 509.3) | Construction stage LTB | Checked | `ltb_mcr`, `ltb_md`, `flex_construction` |
| IRC:22 603.3.3.1 | Bottom flange LTB near supports, 2.5 % restraint force | Partial | Restraint force in Module 14; bottom flange with continuous girders |
| IRC:22 603.3.3.3 | Mdv under V > 0.6 Vd, plastic/compact and semi-compact | Checked | `flex_uls`, `flex_seismic`, `flex_construction` |
| IRC:24 510.3 | Axial force with bending | Partial | N warned as not used |

## Module 5: ULS shear

| Clause | Provision | Status | Where |
|---|---|---|---|
| IRC:22 603.3.3.2(1), IRC:24 509.4.1.1 | Vp = Av fyw/(√3 γm0), Av = d tw | Checked | `shear_plastic` |
| IRC:22 603.3.3.2(2)(a) | Simple post-critical, kv | Checked | `shear_buckling` |
| IRC:22 603.3.3.2(2)(b) | Tension field method | Checked (information) | `shear_tension_field` |
| IRC:22 Table 2 note c | Shear buckling when d/tw > 67ε | Stated (new) | `shear_buckling` note |
| IRC:24 509.5 | End panel anchorage | Stated | Not needed: Vd does not use tension field |
| IRC:22 603.3.3.2 | ULS, seismic and construction shear | Checked | `shear_uls`, `shear_seismic`, `shear_construction` |

## Open question for Viraj

Table 2 web "generally": IRC:24 Note 5 defines r1 as the average **axial** stress over the design compressive
stress of the web. The program reads this literally (r1 = 0 when N = 0). Another reading takes the average of
the bending stress over the web, which for a composite section with a high neutral axis gives a negative r1 and a
less strict web limit. Viraj to confirm which one to use.
