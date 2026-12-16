"""Everything the whole-bridge 3D view draws, in mm, from the layout, the sections and the check inputs (v0.13).
The view is for understanding the structure; nothing here feeds the design."""
from __future__ import annotations

from scd.modules.checks.splice import flange_plates
from .layout import girder_plan


def _dims(g) -> dict:
    return {"bf": g.top[0].b, "tf": sum(p.t for p in g.top), "bb": g.bottom[0].b, "tb": sum(p.t for p in g.bottom),
            "dw": g.web_d, "tw": g.web_t}


def splice_type(x: float, supports: list[float], length: float) -> int:
    """Splice I near a support, Splice II in the middle part of the span (the design note's Splice I / II)."""
    near = min(abs(x - s) for s in supports)
    return 1 if near < length / 4 else 2


def bridge_spec(p) -> dict:
    lay, d, c = p.layout, p.design, p.checks
    plan = girder_plan(p)
    span = max(lay.spans) if lay.spans else plan["length"]
    splices = []
    for x in lay.splices:
        k = splice_type(x, plan["supports"], span)
        tw = next(iter(p.sections.values())).web_t
        top, bot = flange_plates(c, k, "top", tw), flange_plates(c, k, "bot", tw)
        pre = f"s{k}_"
        nc, nr, pw, ew = (getattr(c, pre + "web_nc"), getattr(c, pre + "web_nr"), getattr(c, pre + "web_p"),
                          getattr(c, pre + "web_e"))
        splices.append({"x": x, "type": k,
                        "top": {"wo": top["wo"], "wi": top["wi"], "L": top["L"], "tp": getattr(c, pre + "top_tp")},
                        "bot": {"wo": bot["wo"], "wi": bot["wi"], "L": bot["L"], "tp": getattr(c, pre + "bot_tp")},
                        "web": {"L": 2 * ((nc - 1) * pw + 2 * ew) + 10, "h": (nr - 1) * pw + 2 * ew,
                                "tp": getattr(c, pre + "web_tp")},
                        "bolts": {"d": c.bolt_d, "e": c.splice_e, "pl": c.splice_p_long, "c": c.splice_web_gap,
                                  "top": {"nl": top["nl"], "per_side": top["per_side"], "pt": top["pt"]},
                                  "bot": {"nl": bot["nl"], "per_side": bot["per_side"], "pt": bot["pt"]},
                                  "web": {"nc": nc, "nr": nr, "p": pw, "e": ew}}})
    return {
        "kind": "bridge", "n": d.n_girders, "spacing": d.spacing, "cantilever": d.cantilever, "deck_width": d.deck_width,
        "slab_t": d.slab_t, "bearing_to_end": d.bearing_to_end, "bearing_to_ej": d.bearing_to_ej,
        "plan": plan, "zones": plan["zones"], "supports": plan["supports"],
        "sections": {k: _dims(g) for k, g in p.sections.items()},
        "splices": splices, "bracing_x": list(lay.bracing_x),
        "alignment": lay.alignment, "radius": lay.radius,
        "bearings_under": lay.bearings_under, "n_bearings": lay.n_bearings, "end_diaphragm": lay.end_diaphragm,
        "cg": {"D": c.cg_D, "bt": c.cg_bt, "tt": c.cg_tt, "tw": c.cg_tw, "bb": c.cg_bb, "tb": c.cg_tb},
        "br": {"type": c.br_type, "ab": c.br_angle_b, "at": c.br_angle_t, "h": c.br_frame_h},
        "stiff": {"vs": lay.vstiff_spacing, "b": c.int_stiff_b, "t": c.int_stiff_t, "cs_b": c.br_cs_b, "cs_t": c.br_cs_t,
                  "brg_b": c.brg_stiff_b, "brg_t": c.brg_stiff_t, "pairs": lay.bstiff_pairs},
        "long": {"n": lay.n_long_stiff, "b": lay.long_stiff_b, "t": lay.long_stiff_t, "pos": lay.long_stiff_pos,
                 "type": lay.long_stiff_type},
        "stoppers": {"girders": list(lay.long_stopper_girders), "bays": list(lay.trans_stopper_bays),
                     # steel plate boxes per drawing 02 (R0): Detail 1 longitudinal, Detail 5 transverse. Size, depth,
                     # width and central plate from Check inputs; end plate 25, bottom plate 20, stiffeners and the
                     # 25 gap to the pedestal are drawing placeholders
                     "l": {"e": c.st_l_e, "d": c.st_l_d, "b": c.st_l_b, "tw": c.st_l_tw, "tf": c.st_l_tf,
                           "L": c.st_l_L, "flat": c.st_l_L / 2, "te": 25, "tp": 20, "nst": 1, "tst": 16, "gap": 25},
                     "t": {"e": c.st_t_e, "d": c.st_t_d, "b": c.st_t_b, "tw": c.st_t_tw, "tf": c.st_t_tf,
                           "L": c.st_t_L, "flat": c.st_t_L / 2, "te": 25, "tp": 20, "nst": 2, "tst": 12, "gap": 25}},
        "bolt_d": c.bolt_d,
        "studs": {"d": c.stud_dia, "h": c.stud_height, "n": c.studs_per_row, "pt": c.stud_pitch_trans,
                  "s_end": c.stud_spacing_end, "s_mid": c.stud_spacing_mid},
    }
