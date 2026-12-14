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
    Splice II (1.09) and Mid span (1.13) during construction, with LTB length 6 m. **Needs Viraj's review**: options are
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
23. **Intermediate stiffener threshold.** IRC:24 cl. 509.7.2.4 is c/d ≥ √2 (the √ is lost in the PDF text); app, Excel and
    SP:120 agree.
24. **Bearing stiffener.** Fpsd = Aq fyq / (0.8 γm0) per IRC:24 cl. 509.7.5.2.
25. **Deflection.** The app takes deflections from the analysis when entered (Check inputs); otherwise it estimates
    5 M L² / (48 E I) per stage (UDL shape, conservative for vehicle loads).
