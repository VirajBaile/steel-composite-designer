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
