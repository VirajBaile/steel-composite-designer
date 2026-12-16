# Known differences from Design Note PP83-PP84-A (sheet 3A)

Each item needs Viraj's confirmation. The app does not copy these Excel behaviours silently.

1. **End section, steel only, original I.** Excel 6.8213e10 mm4; app 6.5503e10 mm4. Excel cells I140:I146
   take lever arms from the mid-span section's neutral axis (907.588 mm) instead of the end section's own
   (1091.071 mm). Area and neutral axis agree. The revised end section (rows 476-479) is computed correctly.
2. **Flange outstand limits.** Excel uses IRC:24 Table 2 *Rolled* limits (9.4e/10.5e/15.7e). Plate girders are
   welded (8.4e/9.4e/13.6e). App default: Welded, selectable per section.
3. **Outstand width b.** Excel uses 287.5 (top), 362.5 (mid bottom), 412.5 (end bottom). App uses
   b = (bf - tw)/2 per IRC:24 cl. 503.7.3(b).
4. **Deck sheet.** Excel ignores the 75 mm deck sheet in composite properties. App has a haunch input,
   default 0, to match.
5. **End section, composite m = 7.5, revised.** Excel rows 606-608 position the slab and web as if the
   girder were 2350 mm deep (the mid-span depth); its ybot + ytop = 2350 mm, but the end girder is
   2325 mm deep. Excel I = 1.2983e11 mm4; app 1.2684e11 mm4 (Excel 2.4% higher, unconservative).
   All other revised values in the summary (rows 724-731) match the app to better than 1e-9.

## Sheet 2, Design Data (Module 1)

6. **Weld strength.** H136 shows weld fu = 330 MPa, but H139 (189.37 MPa) is 410/(sqrt3 x 1.25). The app takes
   weld fu as an input (default 410 MPa) and uses the smaller of weld and parent metal fu, per IRC:24
   cl. 512.4.5.1.1.
7. **Effective widths.** Excel H85/H86 (2.625 m, 2.25 m) are typed values. The app computes them per IRC:22
   cl. 603.2.1 (inner min(Lo/4, B); outer min(Lo/8, B/2) + min(B0, Lo/8)) and gets the same numbers for
   PP83-PP84. A user override is available.
8. **Slab thickness labels.** Rows 67-68 are labelled "over girders" 0.200 m and "in between girders" 0.275 m,
   but the 0.275 m is used over the top flange (slab + 75 mm deck sheet, Q59). The app labels these
   "slab thickness" and "slab thickness over the top flange". The average (row 69) is not used anywhere.

## Code references (v0.4.1)

Every clause the app prints comes from one register, `scd/core/references.py`, and each entry records where it was
checked. IRC:22-2015 itself is not in the book bank (only its scanned amendments), so IRC:22 clause numbers were
confirmed through IRC:SP:120-2018, which quotes them. Corrections made while checking:

9. **Modular ratio** was cited as IRC:22 cl. 603.2.2. That clause covers the effective width of continuous girders.
   The correct clause is cl. 604.3 (IRC:SP:120 C.4.3).
10. **Classification** cited only IRC:24-2010 Table 2. A composite girder is classified under IRC:22-2015
    cl. 603.1.4, Fig. 5 and Table 2. IRC:24 cl. 503.7 is kept for the steel girder alone during construction.

## Modules 4 to 10, design checks (v0.6.0)

Validated against sheets 5, 6A, 7A, 8A, 9A and 10A of PP83-PP84-A and the IRC:SP:120-2018 worked example
(`tests/modules/checks`). Values that agree: shear Vp 8357.89 kN, Vd 4488.15 kN, tension field 5585.5 kN; composite
plastic moment End 27819.9 kNm (xu 843.689) and Mid 35988.4 kNm (xu 1312.44, with fy 330); Mcr 88157 kNm; stage
stresses at mid span (63.57 + 102.16 + 19.30 + 44.68 MPa); fatigue ffd 99.89 MPa and τfd 88.40 MPa; Table 7 and 8 values;
transverse shear limits 1165.89 and 1710.12 kN/m; stiffener outstand and minimum Is formulas.

11. **Mid-span construction stage (design finding).** Excel 6A row 547 checks the mid-span steel girder with the
    END construction moment (11507.4 kNm). Its own Midas sheet gives 16841.2 kNm at MID (sheet 5 F178) and 16283.7 kNm
    at Splice II. The app checks each location with its own moment and finds the steel girder over-stressed at
    Mid span during construction, with LTB length 6 m: 1.02 from v0.7.0 (Splice II 0.98), where λLT < 0.4 means no LTB
    reduction (IRC:24 cl. 509.2.2(c)); it was 1.13 / 1.09 in v0.6.0. With K = 1.2 (second sentence of IRC:24
    cl. 509.3.1) Mid span is 1.15 and Splice II 1.11. **Needs Viraj's review**: options are
    temporary bracing at closer centres (shorter LLT), propping, or a heavier top flange.
12. **Steel-stage Md formula.** Excel H207 = MIN(βb Zp fy/γm0, βb Ze fy/γm0): βb is applied to Ze as well and the 1.2
    factor dropped. IRC:24 cl. 509.2.1.2 gives Md = βb Zp fy/γm0 ≤ 1.2 Ze fy/γm0. Excel also uses the gross End section
    (and its Zp leaves out the bottom flange: 58.09e6 vs 65.82e6 mm3) for both End and Mid. The app uses each section's
    revised properties (ineffective web removed).
13. **χLT above 1.** Excel H268 gives χLT = 1.0545 (missing bracket); χLT cannot exceed 1. App 0.88 (End).
14. **LTB flange spacing.** Excel takes d' from the revised web depth (2193 mm); the flanges are still 2275 + 25 mm
    apart, which the app uses.
15. **fy by plate thickness.** Excel uses one fy = 330 MPa. The app takes fy per plate from IS 2062 (the 50 mm mid-span
    bottom flange is 320 MPa; 16 mm stiffeners are 350 MPa).
16. **SLS limit.** Excel limits steel stress to 0.87 fy; IRC:22 cl. 604.3.1 gives fy/γm,ser with γm,ser = 1.0.
17. **Slab stress under live load.** Excel 7A G183 divides the live-load slab stress by m = 15 instead of 7.5, halving it.
18. **Differential shrinkage sign.** Excel 7A J185 subtracts the shrinkage stress at the top of the girder; slab shrinkage
    compresses the top of the steel and the app adds it. Excel also uses the gross deck area 0.495 m2 (slab + deck sheet);
    the app uses beff × slab thickness.
19. **ULS design shear at End.** Excel 6A H367 checks the End section with the Splice I shear (1568 kN); the End shear is
    2290 kN (sheet 5 G175). The app uses each location's own forces.
20. **Fatigue section.** Excel 8A divides the mid-span fatigue moment by the End section's long-term Zbot. Fatigue loads
    are transient, so the app uses the short-term composite section of the location checked.
21. **Full shear connection SL2.** IRC:SP:120 prints SL2 = ΣQu / H (per metre). The code text (606.4.1.1) spreads H over
    the shear span L: the app uses SL2 = ΣQu L / H with L = half the span, H = min(As fy/γm, 0.36 fck beff ds). Excel uses
    Aec = beff ds/15 in H2 and the bottom flange area in H1.
22. **SL1 sections.** Excel 9A takes Y and I for the dead load from the steel-only section. The app uses the long-term
    composite section for permanent shear and the short-term section for live load (IRC:SP:120 Appendix IV).
23. **Intermediate stiffener threshold.** The IRC:24 PDF text of cl. 509.7.2.4 reads c/d ≥ 2; the app uses √2 as IS 800
    cl. 8.7.2.4 and the IRC:SP:120 worked example 9(A). Excel agrees with the app.
24. **Bearing stiffener.** Fpsd = Aq fyq / (0.8 γm0) per IRC:24 cl. 509.7.5.2, compared with the reaction less the web
    capacity Fw (cl. 509.7.6, as the SP:120 worked example 9(B)); buckling uses the full reaction.
25. **Deflection.** The app takes deflections from the analysis when entered (Check inputs); otherwise it estimates
    5 M L² / (48 E I) per stage (UDL shape, conservative for vehicle loads).

## v0.7.0 codal alignment

26. **Shear area.** Excel 6A takes Av on the revised web depth (2193 mm), and so does the app by default (Vd End
    4488 kN). The IRC:SP:120 worked example 7.2(B) uses the full web (1700 mm, not the revised 1316 mm); the Check Inputs
    switch "Shear area on the revised web" = 0 follows it (Vd End 4421 kN: the deeper panel buckles at a lower τb).
27. **High shear, Semi-Compact.** IRC:22 cl. 603.3.3.3 (SP:120 C.3.3.3.3) gives Mdv = Ze fy/γm0 for a Semi-Compact
    section and caps Plastic/Compact Mdv at 1.2 Ze fy/γm0. v0.6.0 applied the β reduction to every class. The PP83 forces
    stay below 0.6 Vd, so no result changes.
28. **Construction stage high shear.** IRC:24 cl. 509.2.1.3 / 510.2 now also reduce the steel girder's capacity when the
    construction shear exceeds 0.6 Vd (not the case for PP83).
29. **Checks added that the Excel note does not have:** web thickness (IRC:24 cl. 509.6.1), stiffener-to-web weld
    (509.7.2.6), torsional restraint by the bearing stiffeners (509.7.9: Is 5.86e8 against 6.41e8 mm4 needed at End,
    shown as a WARNING because the end cross girder can provide the restraint, cl. 509.3.1(c)), stud detailing (IRC:22
    cl. 606.6), edge distance to the nearest stud (606.9(3)), minimum transverse reinforcement (606.11), frequent stress
    range (604.3.1), quasi-permanent concrete stress (IRC:112 cl. 12.2.1(2)), fatigue shear range limit (605.4), μr on
    the web, and the minimum fillet size (IRC:24 cl. 512.4.4.1).
30. **Edge distance to studs.** With 3 studs at 150 mm across a 600 mm flange the clear edge distance is 140 mm, more than
    min(9 tf ε, 50) = 50 mm of IRC:22 cl. 606.9(3), and the top flange alone is Semi-Compact, so the Class 1 assumption
    for the composite flange is shown as a WARNING. A pitch of 240 mm satisfies it. The actual pitch is to be confirmed.
31. **Concrete stress limit.** 0.48 fck is now cited to IRC:112-2020 cl. 12.2.1(1) (rare combination), where it is stated.

## v0.8.0 Modules 11 to 15

32. **Splice flange force.** Excel takes the stress at the extreme fibre and adds a V·Aȳ/I × width term, and includes the
    deck in the area. The app uses the stress at the flange centroid × flange area, summed over the stages (IRC:24
    cl. 512.5.2(b)), with Fd = max(1.10 F, 0.8 × flange capacity).
33. **Long joint length.** Excel takes lj as twice the splice plate length; the app uses (n−1) × pitch between the end
    bolts (IRC:24 cl. 512.5.8). Grip in Excel is the sum of all plates; the app uses flange + plates (cl. 512.5.9).
34. **Web splice bolt group.** Excel computes Σr² over the bolts on both sides of the joint with x measured from the
    joint. The app takes one side's bolt group about its own centroid, which is what carries the eccentric force.
    This is why the web splice bolts at Splice I (1.01) and Splice II (1.09) show NOT OK on slip, while Excel passes.
35. **Construction stage splice.** Checked with the factored construction forces against the ULS bolt value (bearing),
    not the slip value.
36. **Tension flange at the splice.** Excel uses fy = fu and Aef = Anf. The app applies IRC:24 cl. 509.2.1.4 with the
    real fy/fu: Splice II net flange then fails the construction check (1.13).
37. **Cross frame.** Excel takes the diagonal force as F·sinθ, labels 110 angles but uses 100×100×10 properties, uses
    fu = 250 MPa and 0.87 fy. The app uses F/(n cosθ), ISA 100×100×10, fy 250 / fu 410, IRC:24 cl. 507, 506.
38. **End cross girder.** Excel's LTB carries an unexplained factor "102"; the app uses Mcr from IRC:24 cl. 509.3.2.
    The slender top flange outstand is cut back to 13.6 ε tf each side.
39. **Seismic stoppers.** Excel is working stress (+40%). The app uses limit state with γ = 1.5 (IRC:6 Table B.1):
    longitudinal stopper shear 1.26 and transverse stopper weld 1.66 show NOT OK. To be confirmed by Viraj.
40. **Slip resistance γmf.** The app uses γmf = 1.10 at SLS (IS 800 Table 5, as Excel). IRC:24 lists 1.25 at ULS.
41. **Stud strength Qu (IRC:22-2015 Table 7).** Excel sheet 9A uses a table that is not the code's: 20 mm studs give
    65/75/93/110 kN for M25/30/40/50 against 72/80/95/100 kN in IRC:22-2015 Table 7 (25 mm: 125 vs 112 kN at M25,
    unsafe). The app now uses Table 7 with the stud height (note 5) and 12 mm studs; PP83-PP84 (20 mm, M45):
    Qu = 97.5 kN instead of 101.5 kN. The 18 mm stud is not in Table 7 and is removed. Correct the Excel as well.
42. **Transverse shear (IRC:22-2015 cl. 606.10).** Eq. 6.14 uses fyk; the design note used fy/1.15 (conservative).
    The minimum transverse steel is "in the bottom of the slab": the app now counts the bottom bars only (it had
    counted top + bottom).
43. Splice II top flange inner plates: the design note uses wi = 260 mm, but its own bolt layout (6 bolts across, 3 per inner plate at 100 mm pitch, e = 40) needs (3 - 1) x 100 + 2 x 40 = 280 mm. From v0.12 the plate widths follow the bolt layout (wi = (nt/2 - 1) pt + 2e, wo = 2 wi + tw + 2c, c = 10 mm), which reproduces the other three flange splices of the note exactly (600/280, 600/280, 710/335). A typed width still overrides.
44. **Slender web (2026-12-16, Viraj).** The app follows IRC:22 Amendment No. 1 (2017) cl. 603.1.3(4), Fig. 4b:
    dc(eff) = 120 e tw / [(1 + (fcw - ftw)/fyw)(1 + ftw/fcw)] with fcw = fyw on the gross section; 0.6 dc(eff) above
    the NA of the effective section (iterated). Ineffective web End 263.9 mm, Mid 584.9 mm (Excel / SP:120 Annexure
    2: 81.6 mm both). The SP:120 working remains a Design data option.
45. **Composite Mp, Fig. 4a (2026-12-16, Viraj).** With the plastic NA in a web that is not Plastic/Compact, the web in
    compression counts 20 e tw next to the top flange and 20 e tw next to the plastic NA (cl. 603.1.3(3)). Mid Mp
    32,803 kNm (fy 330) against 35,988 kNm in the Excel closed form.
46. **LTB, construction (2026-12-16, Viraj).** Wet concrete acts on the top flange: yg = load point to shear centre
    (IRC:24 Annex C); Excel/SP:120 took the centroid (option ltb_load_top = 0). LLT = 1.2 x largest cross-frame bay
    = 1.2 x 5 104 = 6 125 mm (IRC:24 cl. 509.3.2); Excel 6 000 mm.
47. **Flange fy by plate (2026-12-16).** A flange entered as stacked plates takes fy for each plate's own thickness:
    Mid bottom flange 2 x 25 mm -> 330 MPa (the app had taken 320 for the 50 mm stack; Excel uses 330). Enter one
    50 mm plate for 320 MPa.
