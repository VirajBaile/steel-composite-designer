"""Write symbols the way the codes print them: Zp -> Z<sub>p</sub>, beff -> b<sub>eff</sub>, Md,LT -> M<sub>d,LT</sub>.

Returns markup with <sub> tags, which both reportlab Paragraphs and the HTML pages understand.
"""
from __future__ import annotations

import re

WORDS = {"min", "max", "and", "for", "the", "if", "of", "to", "at", "in", "on", "or", "by", "is", "not", "from", "tan",
         "sin", "cos", "mm", "kN", "kNm", "MPa", "Case", "Status", "pitch", "height", "dia", "bolts", "rows", "columns",
         "flange", "hole", "holes", "limit", "margin", "plates", "stoppers", "studs", "vertical", "horizontal", "centrifugal",
         "bottom", "top", "outer", "thicker", "wind", "pairs", "Result", "Capacity", "Value", "used", "across", "along",
         "per", "bolt", "weld", "welds", "plate", "line", "row", "frame", "part", "plate", "lim", "long", "short", "term", "live", "steel", "stage", "total",
         "permanent", "added", "loads", "shrinkage", "transverse", "provided", "required", "deck", "girder", "Hence",
         "Since", "lies", "Design", "value", "Required", "Provided", "Ratio", "web", "slab", "Plastic", "Compact", "Semi", "where", "with", "than", "less", "more", "applies"}
TOKEN = re.compile(r"(?<![\w&#])([A-Za-zα-ωΑ-Ω])([a-z0-9]{1,4}(?:,[A-Za-z]{1,5})?|LT|cr|LT,?[a-z]*)(?![A-Za-z0-9_α-ωΑ-Ω])")


# Symbols the codes always print with a subscript, wherever they appear (headings, labels, notes).
COMMON = {"fy", "fu", "fyw", "fyf", "fck", "fcd", "fbd", "fub", "fwd", "γm0", "γm1", "γmw", "γmb", "γmf", "γmv", "γm", "γc",
          "Vd", "Vp", "Vcr", "Vn", "Vsd", "Vnsf", "Vdsf", "Md", "Mdv", "Mp", "Mcr", "Mfd", "Mu", "Qu", "Qr", "Zp", "Ze", "Zpz",
          "tw", "tf", "bf", "beff", "ds", "dc", "xu", "yt", "yc", "Fq", "Fqd", "Fd", "Fh", "Ah", "As", "Af", "Av", "Ae", "An",
          "Ag", "Iw", "Lw", "Fc", "CD", "Vb", "wo", "wi", "Fh,long", "Fh,trans", "Vtf", "τb", "fv", "wtf", "Vd,tf", "Vd,cr", "τcr,e", "λw", "Kv", "Kw", "LLT", "yg", "yj", "c1", "c2", "c3", "Vcr", "Vn", "Fh", "Pz", "Pf", "Iy", "Iz", "It", "Iw", "Mcr", "Ky", "Kz", "LLT", "ry", "hf", "tp", "Asp", "Pz(33)", "λLT", "αLT", "φLT", "χLT", "Md,LT", "τb", "τcr", "fb", "fe", "fa", "fp", "Tdn", "Tdg", "Tdb"}


def sub(text: str, only: set[str] | None = None) -> str:
    """Subscript every symbol-like token in already-escaped text; with `only`, just those tokens."""
    def rep(m: re.Match) -> str:
        tok = m.group(0)
        if tok in WORDS or (only is not None and tok not in only):
            return tok
        return f"{m.group(1)}<sub>{m.group(2)}</sub>"
    out = TOKEN.sub(rep, text)
    if only is None or "CD" in only:
        out = re.sub(r"(?<![\w>])CD(?!\w)", "C<sub>D</sub>", out)
    return out


def symbols_of(rec) -> set[str]:
    out = set()
    for k in list(rec.values) + [s.sym for s in rec.steps if s.sym]:
        out.update(k.replace("/", " ").split())
    return {t for t in out if t not in WORDS and not _plain_word(t)} | COMMON


def _own(k: str) -> set[str]:
    return {t for t in k.replace("/", " ").split() if t not in WORDS and not _plain_word(t)}


def _plain_word(t: str) -> bool:
    """'inner', 'outer', 'flange': a lowercase word of 5+ letters is prose, not a symbol."""
    return len(t) >= 5 and t.isalpha() and t.islower() and t not in COMMON


def text(t: str) -> str:
    """Escape prose (a heading, a note) and subscript the well-known symbols in it."""
    return sub(_sci_text(esc(t)), COMMON - {"As", "An", "Ae", "Ag", "Af", "Av"})


# ------------------------------------------------------------------ worked sample, shared by the app and the PDF
UNITS = {"mm2": "mm²", "mm3": "mm³", "mm4": "mm⁴", "mm6": "mm⁶", "-": ""}


def esc(t) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def num(v: float | None, unit: str = "") -> str:
    """5.177 × 10<sup>7</sup> for large values, 1,471,410 / 18.66 / 0.718 otherwise."""
    if v is None:
        return "-"
    import math
    if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
        return "∞" if math.isinf(v) else "-"
    if abs(v) < 1e-9:          # round-off such as -1e-15 printed as "-0." (device QA v0.17.5)
        return "0"
    a = abs(v)
    if unit in ("mm3", "mm4", "mm6") or a >= 1e7:
        if a == 0:
            return "0"
        import math
        e = int(math.floor(math.log10(a)))
        return f"{v / 10 ** e:.3f} × 10<sup>{e}</sup>"
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 100:
        return f"{v:,.1f}".rstrip("0").rstrip(".")
    return f"{v:.3f}".rstrip("0").rstrip(".") if a >= 1 or a == 0 else f"{v:.4f}".rstrip("0")


def _sci_text(t: str) -> str:
    """5.1767E+07 inside an expression -> 5.177 × 10<sup>7</sup>."""
    return re.sub(r"(-?\d+\.\d+)E([+-]\d+)", lambda m: f"{float(m.group(1)):.3f} × 10<sup>{int(m.group(2))}</sup>", t)


def unit(u: str) -> str:
    return UNITS.get(u) if u in UNITS else re.sub(r"m([234])\b", lambda m: "m" + "²³⁴"[int(m.group(1)) - 2], u or "")


def fml(text: str, syms: set[str]) -> str:
    return sub(_sci_text(esc(text)).replace(" x ", " × "), syms)


def formula_lines(rec) -> list[str]:
    rs, ls = rec.syms()
    syms = symbols_of(rec) | {t for t in (rs + " " + ls).split() if t not in WORDS}
    return [fml(x.strip(), syms) for x in str(rec.formula or "").split(";") if x.strip()]


def _rhs(sym: str, f: str) -> str:
    h = f"{sym} ="
    return f[len(h):].strip() if sym and f.startswith(h) else f


def sample(rec, module: str = "") -> list[dict]:
    """Rows of the worked sample: {"sym", "desc", "parts", and for the Excel-style columns (v0.17) "fx" (formula and
    substitution), "val", "unit"} (sym = description = part = part = value, one line per
    variable, Viraj 2026-12-16) or {"text"}; markup with <sub>/<sup>."""
    from scd.core.symbols import describe
    rs, ls = rec.syms()
    syms = symbols_of(rec) | {t for t in (rs + " " + ls).split() if t not in WORDS}
    rows = []
    stepsyms = {s.sym for s in rec.steps}
    # a value whose formula is one of the record's formula lines ("Kv = ...") carries it on its own row (v0.17)
    flines = {}
    for x in str(rec.formula or "").split(";"):
        x = x.strip()
        if " = " in x:
            flines.setdefault(x.split(" = ", 1)[0].strip(), x.split(" = ", 1)[1].strip())
    for k, (v, u) in rec.values.items():
        if k not in stepsyms:
            fx = [fml(flines[k], syms)] if k in flines and k != rs else []
            rows.append({"sym": sub(esc(k), syms | _own(k)), "desc": esc(describe(k, module)),
                         "parts": [f"{num(v, u)} {unit(u)}".strip()], "fx": fx, "val": num(v, u), "unit": unit(u)})
    for st in rec.steps:
        if st.text:
            t = st.text
            rows.append({"text": fml("Hence, " + t.split("hence ", 1)[1] if "hence " in t else t, syms)})
            continue
        parts = [fml(_rhs(st.sym, st.formula), syms)] if st.formula else []
        if st.subst and st.subst != st.formula:
            parts.append(fml(st.subst, syms))
        if st.value is not None:
            parts.append(f"<b>{num(st.value, st.unit)}</b> {unit(st.unit)}".strip())
        fx = [p for p in parts[:-1 if st.value is not None else None] if p]
        rows.append({"sym": sub(esc(st.sym), syms | _own(st.sym)), "desc": esc(st.desc or describe(st.sym, module)),
                     "parts": [p for p in parts if p], "fx": fx,
                     "val": num(st.value, st.unit) if st.value is not None else "", "unit": unit(st.unit) if st.value is not None else ""})
    if not rec.steps and rs not in rec.values and not (rec.limit is None and rs in WORDS | {"Result"}):
        first = str(rec.formula or "").split(";")[0].strip()
        for line in str(rec.formula or "").split(";"):
            if line.strip().startswith(rs + " ="):
                first = line.strip()
                break
        first = re.split(r",\s+[^\s,=]+ =", first.split("≤")[0].split("≥")[0])[0].strip()
        parts = [fml(_rhs(rs, first), syms)] if first.startswith(rs + " =") else []
        rows.append({"sym": sub(esc(rs), syms | {rs}), "desc": esc(describe(rs, module)),
                     "parts": parts + [f"<b>{num(rec.result)}</b> {unit(rec.unit)}".strip()], "fx": parts,
                     "val": num(rec.result), "unit": unit(rec.unit)})
    if rec.limit is not None:
        ok = rec.result <= rec.limit
        verdict = rec.verdict.value
        rows.append({"text": f"Hence, {sub(esc(rs), syms | {rs})} = {num(rec.result)} {unit(rec.unit)} "
                             f"{'≤' if ok else '&gt;'} {sub(esc(ls), syms | {ls})} = {num(rec.limit)} {unit(rec.unit)}, "
                             f"ratio {rec.result / rec.limit:.2f}: <b>{verdict}</b>" if rec.limit else f"Hence <b>{verdict}</b>"})
    return rows
