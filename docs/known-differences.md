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
