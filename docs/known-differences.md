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
