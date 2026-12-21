"""Basis of design: each method or assumption the app uses, the clause behind it and why.

Printed as Annex A of the design note and shown on the Basis of design page. `source` says where the rule comes
from: "Code" (clause text checked in the book bank, IRC:22 through IRC:SP:120), "Design note" (taken from the
PP83-PP84-A note because the IRC:22 text itself is not in the book bank) or "Assumption" (an engineering choice
for Viraj to confirm).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Basis:
    topic: str
    item: str
    clause: str
    justification: str
    source: str = "Code"


BASIS: list[Basis] = [
    # ---------------------------------------------------------------- general
    Basis("General", "Limit state method; IRC:22 for the composite girder, IRC:24 for steel-only items",
          "IRC:22-2015 cl. 601, 602; IRC:SP:120-2018",
          "IRC:22 covers steel-concrete composite girders and calls up IRC:24 for the steel girder, stiffeners and welds. "
          "IRC:22 clause numbers are confirmed through IRC:SP:120, which quotes them (IRC:22-2015 is not in the book bank)."),
    Basis("General", "Partial safety factors γm0 = 1.10, γc = 1.50, γmw = 1.25 (shop), γm,ser = 1.0",
          "IRC:22-2015 cl. 601.4, Table 1; IRC:SP:120 C.4.3.1",
          "Material factors for ULS from Table 1; IRC:SP:120 C.4.3.1(b) sets γm = 1.0 for the serviceability stress checks."),
    Basis("General", "Steel yield stress by plate thickness", "IS 2062:2011 Table 2",
          "fy falls with thickness, so each plate uses its own fy; strength checks use the least fy of the plates."),
    # ---------------------------------------------------------------- section
    Basis("Section", "Effective width of the deck slab", "IRC:22-2015 cl. 603.2.1",
          "Simply supported girder (IRC:SP:120 C.3.2.1): inner girder min(L0/4, B); outer girder min(L0/8, B/2) + "
          "min(B0, L0/8), with L0 the effective span, B the girder spacing and B0 the cantilever."),
    Basis("Section", "Modular ratio m = Es/Ec ≥ 7.5 short term; long term m/kc with kc = 0.5",
          "IRC:22-2015 cl. 604.3",
          "Entered in Design Data (7.5 and 15 for PP83-PP84-A, as IRC:SP:120 Annexure 1). Creep and shrinkage are "
          "allowed for through the long-term modular ratio (IRC:SP:120 C.4.3)."),
    Basis("Section", "Classification of the steel and composite sections", "IRC:22-2015 cl. 603.1, Table 2; IRC:24-2010 Table 2",
          "Flange outstand and web d/tw limits. A compression flange restrained by the deck through connectors spaced to "
          "cl. 606.9 may be taken as Class 1 (cl. 603.1.3(1)); this needs the edge distance of cl. 606.9(3), which is "
          "checked in Module 8."),
    Basis("Section", "Slender web: remove the ineffective part, then treat the section as Semi-Compact",
          "IRC:22-2015 cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017); IRC:SP:120 Annexure 2",
          "As IRC:SP:120 worked example 7.1: the excess web width over the Class 3 limit is removed starting at 0.4 of the "
          "compression depth. The revised section is used for bending and, by default, for the shear area too."),
    # ---------------------------------------------------------------- forces
    Basis("Forces", "Load history: steel stage, long-term composite, short-term composite", "IRC:22-2015 cl. 604.3, 603.3.3",
          "Each load acts on the section existing when it is applied and the effects are added (IRC:SP:120 C.3.3.3, C.4.3). "
          "The permanent rows of each location split the moment by stage; the rest of a combination is live load."),
    Basis("Forces", "Combinations ULS, Seismic, Construction, Rare, Frequent, Quasi-permanent, Fatigue",
          "IRC:6-2017 Annex B, Tables B.3, B.4; cl. 204.6",
          "Combinations are formed in the analysis model and imported per location; the app applies the load factors of "
          "the permanent rows to split the stages. IRC:6 is not in the book bank, so its clause numbers are as commonly "
          "cited.", "Assumption"),
    # ---------------------------------------------------------------- ULS
    Basis("ULS flexure", "Construction stage on the steel girder alone, with lateral torsional buckling",
          "IRC:22-2015 cl. 603.3.3.1; IRC:24-2010 cl. 509.2.2, Annex C",
          "The top flange is unrestrained until the concrete hardens (IRC:SP:120 C.3.3.3.1). Md = βb Zp χLT fy/γm0, "
          "αLT = 0.49 (welded); no reduction when λLT < 0.4 (cl. 509.2.2(c))."),
    Basis("ULS flexure", "LTB effective length LLT = K × spacing of cross frames, K = 1.0 by default",
          "IRC:24-2010 cl. 509.3.1",
          "Cl. 509.3.1 takes LLT as the segment between lateral restraints, then adds that it 'shall be equal to 1.2 times' "
          "that length. The design note uses 1.0; set K = 1.2 in Check Inputs to follow the second sentence.", "Assumption"),
    Basis("ULS flexure", "Composite sagging strength by the plastic method with full shear connection",
          "IRC:22-2015 Annex I.1.1 Table I.1; Annex I.2",
          "Table I.1 cases 1 to 3 by the position of the plastic neutral axis. A Semi-Compact steel section uses the same "
          "method on the effective (revised) section (Annex I.2, IRC:SP:120 C.I.2)."),
    Basis("ULS flexure", "High shear: no reduction while V ≤ 0.6 Vd; above it Mdv",
          "IRC:22-2015 cl. 603.3.3.3; IRC:24-2010 cl. 510.2",
          "Plastic/Compact: Mdv = Md − β(Md − Mfd) ≤ 1.2 Ze fy/γm0, β = (2V/Vd − 1)², Mfd without the shear area. "
          "Semi-Compact: Mdv = Ze fy/γm0, Ze of the whole (short-term composite) section at the steel fibre."),
    Basis("ULS flexure", "Hogging moment not designed in this version", "IRC:22-2015 Annex I.3",
          "The girders are simply supported; a hogging moment is flagged as a WARNING to check the sign convention.",
          "Assumption"),
    # ---------------------------------------------------------------- shear
    Basis("ULS shear", "Vd = min(Vp, Vcr)/γm0 with Av = d tw", "IRC:22-2015 cl. 603.3.3.2; IRC:24-2010 cl. 509.4",
          "Plastic shear or the simple post-critical method. Tension field strength is shown but not relied on, so the "
          "end panel anchorage of IRC:24 cl. 509.5 is not needed."),
    Basis("ULS shear", "Shear area and shear buckling on the full web depth d", "IRC:24-2010 cl. 509.4.1.1",
          "IRC:SP:120 worked example 7.2(B) and EN 1994-2 cl. 6.2.2.3 / EN 1993-1-5 cl. 5 take the whole web (Eurocode "
          "bridge worked examples, support P1: web reduced for bending, shear on the full 2,560 mm); the effective web of "
          "IRC:22 cl. 603.1.3(4) (for Ze,eff) / EN 1993-1-5 cl. 4 is for direct "
          "stresses only. Check Inputs has a switch for the revised web of the Excel design note.",
          "Code"),
    # ---------------------------------------------------------------- SLS
    Basis("SLS", "Steel stresses fb ≤ fy/γm,ser, τ ≤ fy/(√3 γm,ser), √(fb² + 3τ²) ≤ fy/γm,ser under the Rare combination",
          "IRC:22-2015 cl. 604.3.1", "IRC:SP:120 C.4.3.1; plate buckling ignored at SLS."),
    Basis("SLS", "Nominal stress range of the frequent combination ≤ 1.5 fy/γm,ser", "IRC:22-2015 cl. 604.3.1",
          "Range of the live (short-term) part of the frequent rows, measured from the unloaded state."),
    Basis("SLS", "Concrete compression ≤ 0.48 fck (rare); ≤ 0.36 fck quasi-permanent for linear creep",
          "IRC:112-2020 cl. 12.2.1", "The deck slab is a concrete element designed to IRC:112, as IRC:22 refers."),
    Basis("SLS", "Differential shrinkage, primary effect, SLS only", "IRC:SP:120-2018 Appendix IV section 5(B)",
          "F = εsh Ec kc Ac at the slab centroid of the long-term section; εsh = 0.0002 and kc = 0.5 by default."),
    Basis("SLS", "Temperature difference stresses entered by the user", "IRC:22-2015 cl. 604.5; IRC:6 cl. 215",
          "Worked out separately for the IRC:6 temperature profile and added at each level.", "Assumption"),
    Basis("SLS", "Deflection L/800 live load; L/600 total unless offset by camber", "IRC:22-2015 cl. 604.3.2",
          "Analysis values are used when entered; otherwise 5ML²/48EI per stage (simply supported, UDL)."),
    # ---------------------------------------------------------------- fatigue
    Basis("Fatigue", "Stress range on the short-term composite section", "IRC:22-2015 cl. 605.2, 604.3",
          "The fatigue vehicle is a moving load (m short); elastic stresses, γfft = 1.0."),
    Basis("Fatigue", "Low fatigue test, S-N strength, μr, γmft and stress range limits",
          "IRC:22-2015 cl. 605.2, 605.3, 605.4, Table 3",
          "f ≤ 27/γmft or NSC ≤ 5×10⁶(27/γmft/f)³; ffd = μr ff/γmft, τfd = μr τf/γmft; range ≤ 1.5 fy and 1.5 fy/√3. "
          "Detail category and γmft are inputs (IRC:22 Tables 3 to 6)."),
    # ---------------------------------------------------------------- connectors
    Basis("Shear connectors", "SL1, SL2, SR and the least of them", "IRC:22-2015 cl. 606.4.1, 606.4.1.1, 606.4.2",
          "VL = V Aec Y/I per stage; SL2 over the shear span L/2 (zero to maximum moment); SR with Table 8 Qr."),
    Basis("Shear connectors", "Steel-stage shear included in VL (switch in Check Inputs)", "IRC:SP:120-2018 Appendix IV",
          "As the SP:120 worked example and the design note; it is conservative because that shear acts before "
          "composite action.", "Design note"),
    Basis("Shear connectors", "H1 = As fy/1.25, H2 = 0.36 fck beff ds", "IRC:22-2015 cl. 606.4.1.1",
          "γm = 1.25 on H1 as the design note; H2 on the gross slab area.", "Design note"),
    Basis("Shear connectors", "Maximum spacing 600 mm, 3 ds, 4 hs, 21 tf ε; minimum 75 mm", "IRC:22-2015 cl. 606.9",
          "21 tf √(250/fy) is eqn 6.11 (IRC:SP:120 C.6.9). 600 mm, 3 ds, 4 hs and 75 mm are as the design note.",
          "Design note"),
    Basis("Shear connectors", "Stud detailing: d ≤ 2 tf, h ≥ 4d and 100 mm, edge clearance ≥ 25 mm, edge to nearest "
          "stud ≤ min(9 tf ε, 50 mm)", "IRC:22-2015 cl. 606.6, 606.9(3)", "IRC:SP:120 C.6.6, C.6.9."),
    Basis("Shear connectors", "Transverse shear VL ≤ 0.632 L√fck and ≤ 0.232 L√fck + 0.1 Ast fyd n; Ast ≥ 2.5 VL/fy",
          "IRC:22-2015 cl. 606.10, 606.11",
          "Formulas and fyd = fy/1.15 as the design note (sheet 9A); full VL on each plane (conservative). Plane b-b "
          "length 2hs + (n − 1)p + 1.5d.", "Design note"),
    # ---------------------------------------------------------------- stiffeners
    Basis("Stiffeners", "Web thickness for serviceability and flange buckling", "IRC:24-2010 cl. 509.6.1, 509.7.2.2",
          "Also sets the allowed spacing of intermediate stiffeners."),
    Basis("Stiffeners", "Intermediate stiffeners: outstand, Is, buckling under Fq = V − Vcr/γm0, weld to web",
          "IRC:24-2010 cl. 509.7.1.2, 509.7.2.4, 509.7.2.5, 509.7.2.6",
          "Core section with 14 tq ε outstand; strut curve c with 20 tw of web each side, KL = 0.7 L (cl. 509.7.1.5). "
          "The Is threshold c/d = √2 follows IS 800 cl. 8.7.2.4 and IRC:SP:120 example 9(A); the IRC:24 PDF text reads 2."),
    Basis("Stiffeners", "Bearing stiffeners: web capacity Fw, buckling under the reaction, bearing under Fx − Fw",
          "IRC:24-2010 cl. 509.7.4, 509.7.5, 509.7.6",
          "KL = 0.7 L as the end cross girder restrains the flange (IRC:SP:120 example 9(B)); web strip 20 tw each side "
          "assumes the girder extends past the bearing.", "Assumption"),
    Basis("Stiffeners", "Torsional restraint at the support", "IRC:24-2010 cl. 509.7.9, 509.3.1(c)",
          "If the bearing stiffeners are too flexible a WARNING points to the end cross girder as the restraint."),
    # ---------------------------------------------------------------- welds
    Basis("Welds", "Web-flange fillet welds for the shear flow q = V A ȳ/I, stage by stage",
          "IRC:24-2010 cl. 512.4.3.2, 512.4.5.1.1",
          "fwd = fu/(√3 γmw), fu the smaller of weld and parent metal, throat 0.7 s, two fillets."),
    Basis("Welds", "Minimum fillet size by the thicker part joined", "IRC:24-2010 cl. 512.4.4.1; IS 9595",
          "3, 5, 6, 10 mm for thicker part up to 10, 20, 32, 50 mm (as IS 800:2007 Table 21)."),
    # ---------------------------------------------------------------- splices (Module 11)
    Basis("Splices", "Flange cover plates: area ≥ 1.05 Af, outer plate plus two inner plates",
          "IRC:24-2010 cl. 512.5.2(b)(2), 509.6.3.3",
          "Splice plates at least the flange area with their centroid on the flange; 5 percent added for the load to be "
          "developed, as the design note."),
    Basis("Splices", "Flange force = stress at the flange centroid x flange area, stage by stage", "IRC:22-2015 cl. 604.3",
          "The design note takes the extreme-fibre stress, adds the deck area to the top flange and adds V Aȳ/I x plate "
          "width; the clause asks for the force in the flange, so the steel flange alone at its centroid is used.",
          "Assumption"),
    Basis("Splices", "ULS bolts for max(1.10 F, 0.80 x weaker flange capacity); net section for the tension flange",
          "IRC:24-2010 cl. 512.5.2(b)(2), 506.1.2", "Capacity 0.9 Anet fu/γm1 in tension, Af fy/γm0 in compression."),
    Basis("Splices", "HSFG bolts: no slip at service (rare); bearing-type value after slip at ULS and construction",
          "IRC:24-2010 cl. 512.6.1, 512.6.3; IS 800:2007 cl. 10.4.3",
          "Slip resistance μf ne Kh Fo/γmf with γmf = 1.10 at service (IS 800, as the design note; IRC:24 Table 1 lists "
          "1.25 for friction bolts without a service value). The construction forces are factored, so they are checked "
          "against the ULS bolt value.", "Design note"),
    Basis("Splices", "Long joint length lj = first to last bolt row on one side; bearing thickness = thinner of plate "
          "and the two cover plates", "IRC:24-2010 cl. 512.5.8, 512.5.5.4",
          "The design note takes lj as twice the plate length and t as the sum of all plates; the clause wording is used."),
    Basis("Splices", "Web splice: web share M Iw/I per stage + V e; polar distribution over the bolts on one side",
          "IRC:24-2010 cl. 512.5.2(c)",
          "The moment and shear cross the joint through the bolts on one side of it, so the polar inertia is of that "
          "group about its own centroid (the design note uses both sides about the joint)."),
    Basis("Splices", "Splice detail sets: first location named 'Splice' uses set I, the others set II", "-",
          "Matches the design note's Splice Type I (end section) and Type II (mid section).", "Assumption"),
    # ---------------------------------------------------------------- tension flange (Module 12)
    Basis("Tension flange", "Holes ignored if Anf/Agf ≥ (fy/fu)(γm1/γm0)/0.9, else Aef", "IRC:24-2010 cl. 509.2.1.4",
          "fy and fu of the flange plate (the design note uses fy = fu, which always reduces); the flange width is scaled "
          "to Aef and the Module 4 checks are repeated on the revised section."),
    # ---------------------------------------------------------------- end cross girder (Module 13)
    Basis("End cross girder", "ULS in service γg (DL + SIDL) + γq LL; jacking γg (DL + SIDL) + γq construction load",
          "IRC:6-2017 Annex B, Table B.1",
          "No live load while the deck is jacked (design note). Forces from the grillage, entered unfactored.", "Design note"),
    Basis("End cross girder", "Shear min(plastic, post-critical); bending βb Zp fy/γm0 with LTB over the frame spacing",
          "IRC:24-2010 cl. 509.4, 509.2.1.2, 509.2.2, Annex C",
          "Slender flange outstands are cut back to the Semi-Compact limit 13.6 ε tf."),
    Basis("End cross girder", "Jacking stiffeners: Fw, bearing on R − Fw, buckling under R, minimum Is",
          "IRC:24-2010 cl. 509.7.4, 509.7.5, 509.7.6, 509.7.2.4", "Same method as the bearing stiffeners of Module 9."),
    # ---------------------------------------------------------------- bracing (Module 14)
    Basis("Bracing", "Lateral force per frame: γr x 2.5 % of Af fy/γm0 + γw x wind + centrifugal",
          "IRC:24-2010 cl. 509.3.4, 508.11.4; IRC:6-2017 cl. 209.3",
          "The maximum compression flange force is bounded by the flange capacity; the design note uses 0.87 fy. "
          "Wind pressure scaled by (Vb/33)² from IRC:6 Table 12; factors 1.15 and 1.5 as the design note.", "Design note"),
    Basis("Bracing", "Diagonal force F/(n cos θ), n = 2 for an X frame", "-",
          "Statics of the frame; the design note takes F sin θ, which is lower.", "Assumption"),
    Basis("Bracing", "Double angles: buckling class c, K = 1.0; tension α An fu/γm1", "IRC:24-2010 cl. 507.1.2, 507.2, 506.1.2.3",
          "Angle properties from leg and thickness, root radius ignored."),
    # ---------------------------------------------------------------- seismic stoppers (Module 15)
    Basis("Seismic stoppers", "Ah = (Z/2)(Sa/g) I with Sa/g = 2.5, no response reduction", "IRC:6-2017 cl. 219.5.1, 219.10",
          "Stoppers must stay elastic; 'Max' option of the design note.", "Design note"),
    Basis("Seismic stoppers", "Limit state with γ = 1.5 on the seismic force: shear, bending, weld", "IRC:6-2017 Table B.1; "
          "IRC:24-2010 cl. 509.4, 509.2, 512.4.8.1",
          "The design note uses permissible stresses (IS 800:1984) with a 40 percent increase; IRC:24-2010 is limit state, "
          "so the limit state checks are used.", "Assumption"),
]

# Questions for Viraj that change results (shown in the app and the report)
TO_CONFIRM: list[str] = [
    "IRC:22-2015 itself is not in the book bank (only its scanned amendments). Items marked 'Design note' follow the "
    "PP83-PP84-A note; please add the IRC:22-2015 PDF so their clause text can be checked.",
    "LTB effective length factor K (IRC:24 cl. 509.3.1): 1.0 as the design note, or 1.2 as the clause's second sentence.",
    "Stud pitch across the top flange: the edge distance check of cl. 606.9(3) needs the actual pitch (default 150 mm).",
    "IRC:6-2017 and IS 800:2007 are not in the book bank: the wind, load factor, seismic and HSFG slip clauses follow "
    "the design note; please add them so the clause text can be checked.",
    "HSFG slip at service: γmf = 1.10 (IS 800, design note) or 1.25 (IRC:24 Table 1 lists only 1.25 for friction bolts).",
    "Seismic stoppers: limit state with γ = 1.5 on the seismic force (used) or the design note's permissible stresses.",
    "Splice and cross-frame forces from the main-girder combinations: enter the end cross girder and stopper inputs "
    "(Check inputs) for this bridge; the defaults are the PP83-PP84 values.",
]
