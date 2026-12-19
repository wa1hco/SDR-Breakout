#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""jlc_rotation.py - work out JLCPCB assembly rotation corrections from data.

JLCPCB places every part using the EasyEDA/LCSC footprint that belongs to the
part's LCSC number (C-number).  KiCad footprints often use a different zero
orientation, so the CPL rotation KiCad writes can be wrong by 90/180/270 deg.

This tool, for every footprint on a KiCad board that has an LCSC number:
  1. reads the KiCad pads (footprint-local coordinates) from the .kicad_pcb,
  2. downloads the EasyEDA footprint for the C-number (public EasyEDA API,
     cached in ~/.cache/jlc_rotation),
  3. finds the rotation (and mirror, if any) that lines the pads up by pad
     number, plus a cross-check by pin name where both sides have pin names,
  4. compares that with the rotation in your CPL file (as written by the
     Bouni kicad-jlcpcb-tools plugin, corrections included) and prints the
     correction still needed and the per-part correction value to store.

It only reads files.  It never changes the board, schematic or plugin data.

Footprint data comes from the JLCEDA/EasyEDA official library
(https://easyeda.com, https://lceda.cn).
"""

import argparse
import csv
import glob
import json
import math
import os
import re
import sqlite3
import sys
import time
import urllib.request

EASYEDA_URL = "https://easyeda.com/api/products/{}/components?version=6.4.19.5"
CACHE_DIR = os.path.expanduser("~/.cache/jlc_rotation")
EE_UNIT_MM = 0.254  # EasyEDA standard units are 10 mil
FIT_TOL_MM = 0.15   # RMS pad-centre residual above this is flagged

# ----------------------------------------------------------------- s-expr
_tok = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')


def parse_sexpr(text):
    stack, cur, pos, n = [], [], 0, len(text)
    while pos < n:
        m = _tok.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError("s-expression parse error at %d" % pos)
        pos = m.end()
        if m.group(1):
            stack.append(cur)
            cur = []
        elif m.group(2):
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif m.group(3) is not None:
            cur.append(m.group(3).replace('\\"', '"'))
        else:
            cur.append(m.group(4))
    return cur[0] if len(cur) == 1 else cur


def kids(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def kid(node, name):
    k = kids(node, name)
    return k[0] if k else None


def rot_yd(x, y, deg):
    """Rotate a y-down point visually counter-clockwise by deg (KiCad sense)."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


# ------------------------------------------------------------ KiCad board
def kicad_footprints(pcb_path):
    tree = parse_sexpr(open(pcb_path, encoding="utf-8").read())
    out = []
    for fp in kids(tree, "footprint"):
        libid = fp[1] if len(fp) > 1 and isinstance(fp[1], str) else ""
        layer = (kid(fp, "layer") or [None, "F.Cu"])[1]
        at = kid(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) > 3 else 0.0
        props = {p[1]: p[2] for p in kids(fp, "property") if len(p) > 2}
        attrs = kid(fp, "attr") or []
        pads = []
        for p in kids(fp, "pad"):
            num, ptype = p[1], p[2]
            if ptype == "np_thru_hole" or num == "":
                continue
            layers = (kid(p, "layers") or ["layers"])[1:]
            if not any(l.endswith(".Cu") or l == "*.Cu" for l in layers):
                continue
            pat = kid(p, "at")
            px, py = float(pat[1]), float(pat[2])
            prot = (float(pat[3]) if len(pat) > 3 else 0.0) - frot  # local angle
            sz = kid(p, "size")
            w, h = float(sz[1]), float(sz[2])
            pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
            prim = kid(p, "primitives")
            if prim:
                for g in prim[1:]:
                    if not isinstance(g, list):
                        continue
                    if g[0] == "gr_poly":
                        for xy in kids(kid(g, "pts") or [], "xy"):
                            pts.append((float(xy[1]), float(xy[2])))
                    elif g[0] in ("gr_rect", "gr_line"):
                        for k in ("start", "end"):
                            q = kid(g, k)
                            if q:
                                pts.append((float(q[1]), float(q[2])))
                    elif g[0] == "gr_circle":
                        c, e = kid(g, "center"), kid(g, "end")
                        if c and e:
                            r = math.hypot(float(e[1]) - float(c[1]), float(e[2]) - float(c[2]))
                            cx, cy = float(c[1]), float(c[2])
                            pts += [(cx - r, cy - r), (cx + r, cy + r)]
            pts = [rot_yd(x, y, prot) for x, y in pts]
            pts = [(px + x, py + y) for x, y in pts]
            pf = kid(p, "pinfunction")
            pads.append({"num": num, "pts": pts, "func": pf[1] if pf else ""})
        out.append({
            "ref": props.get("Reference", "?"), "value": props.get("Value", ""),
            "libid": libid, "fpname": libid.split(":")[-1], "layer": layer,
            "x": fx, "y": fy, "rot": frot, "props": props, "pads": pads,
            "dnp": "dnp" in attrs, "exclude_pos": "exclude_from_pos_files" in attrs,
        })
    return out


def lcsc_of(props):
    for k, v in props.items():
        if re.fullmatch(r"(?:lcsc|jlcpcb|jlc)(?:part(?:number|num|no|nr)?|pn|number|code|id)?",
                        re.sub(r"[^a-z0-9]", "", k.casefold())):
            v = v.strip().upper()
            if re.fullmatch(r"C\d+", v):
                return v
    return ""


# --------------------------------------------------------------- EasyEDA
def fetch_easyeda(lcsc, refresh=False, offline=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, lcsc + ".json")
    if os.path.exists(path) and not refresh:
        return json.load(open(path, encoding="utf-8"))
    if offline:
        raise RuntimeError("not in cache and --offline given")
    req = urllib.request.Request(EASYEDA_URL.format(lcsc), headers={
        "User-Agent": "jlc_rotation.py (KiCad JLCPCB rotation check)",
        "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if not data.get("success") or not data.get("result"):
        raise RuntimeError("EasyEDA has no component for %s" % lcsc)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    time.sleep(0.3)
    return data


def easyeda_pads(data):
    res = data["result"]
    pk = res.get("packageDetail") or {}
    ds = pk.get("dataStr") or {}
    head = ds.get("head", {})
    ox, oy = float(head.get("x", 0)), float(head.get("y", 0))
    pads = []
    for s in ds.get("shape", []):
        f = s.split("~")
        if f[0] != "PAD":
            continue
        shape, cx, cy, w, h = f[1], float(f[2]), float(f[3]), float(f[4]), float(f[5])
        num = f[8]
        pts = []
        if len(f) > 10 and f[10].strip():
            v = [float(t) for t in f[10].split()]
            pts = list(zip(v[0::2], v[1::2]))
        if not pts:
            r = float(f[11]) if len(f) > 11 and f[11] else 0.0
            pts = [rot_yd(dx, dy, -r) for dx, dy in
                   ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
            pts = [(cx + x, cy + y) for x, y in pts]
        pts = [((x - ox) * EE_UNIT_MM, (y - oy) * EE_UNIT_MM) for x, y in pts]
        pads.append({"num": num, "pts": pts})
    model3d = ""
    for s in ds.get("shape", []):
        if s.startswith("SVGNODE~"):
            try:
                a = json.loads(s[8:])["attrs"]
                if a.get("c_etype") == "outline3D":
                    model3d = a.get("c_rotation", "")
            except Exception:
                pass
    return pk.get("title", ""), pads, model3d


def easyeda_pin_names(data):
    """Pad number -> pin name from the EasyEDA symbol (all sub-parts)."""
    res = data["result"]
    docs = [res.get("dataStr") or {}] + [sp.get("dataStr") or {} for sp in res.get("subparts", []) or []]
    names = {}
    for d in docs:
        for s in d.get("shape", []) if isinstance(d, dict) else []:
            if not s.startswith("P~"):
                continue
            seg = s.split("^^")
            try:
                settings = seg[0].split("~")
                name = seg[3].split("~")[4]
                number = seg[4].split("~")[4] if len(seg) > 4 else settings[3]
            except IndexError:
                continue
            names[number.strip() or settings[3]] = name
    return names


def easyeda_diode_polarity(data):
    """For a 2-pin diode/LED symbol with unnamed pins, read polarity from the drawing.

    Finds one triangle with a bar through its apex; the pin nearest the apex is
    the cathode.  Returns {pad number: 'K'/'A'} or {}."""
    ds = data["result"].get("dataStr") or {}
    pins, tris, bars = [], [], []
    for s in ds.get("shape", []):
        f = s.split("~")
        if s.startswith("P~"):
            seg = s.split("^^")
            st = seg[0].split("~")
            try:
                num = seg[4].split("~")[4].strip() if len(seg) > 4 else st[3]
                pins.append((num or st[3], float(st[4]), float(st[5])))
            except (IndexError, ValueError):
                return {}
        elif f[0] in ("PG", "PT"):
            v = [float(t) for t in re.findall(r"-?\d+(?:\.\d+)?", f[1])]
            pts = list(zip(v[0::2], v[1::2]))
            if len(pts) >= 4 and pts[0] == pts[-1]:
                pts = pts[:-1]
            if len(pts) == 3:
                tris.append(tuple(pts))
        elif f[0] == "PL":
            try:
                v = [float(t) for t in f[1].split()]
            except ValueError:
                continue
            if len(v) == 4:
                bars.append(((v[0], v[1]), (v[2], v[3])))
    if len(pins) != 2:
        return {}
    hits = set()
    for tri in set(tris):  # arrowheads are triangles too; only a diode has a bar across its apex
        for i, apex in enumerate(tri):
            b1, b2 = [p for j, p in enumerate(tri) if j != i]
            base = ((b1[0] + b2[0]) / 2, (b1[1] + b2[1]) / 2)
            axis = (base[0] - apex[0], base[1] - apex[1])
            width = math.hypot(b2[0] - b1[0], b2[1] - b1[1])
            for (p, q) in bars:
                mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                d = (q[0] - p[0], q[1] - p[1])
                if (math.hypot(mid[0] - apex[0], mid[1] - apex[1]) < 1.5
                        and math.hypot(*d) > 0.6 * width
                        and abs(d[0] * axis[0] + d[1] * axis[1]) < 0.2 * math.hypot(*d) * math.hypot(*axis)):
                    hits.add(apex)
    if len(hits) != 1:
        return {}
    apex = hits.pop()
    k = min(pins, key=lambda pn: math.hypot(pn[1] - apex[0], pn[2] - apex[1]))
    a = [pn for pn in pins if pn is not k][0]
    return {k[0]: "K", a[0]: "A"}


def fit_unlabelled(kpts, epts):
    """Match pad centre sets by shape alone (pad numbers unusable)."""
    if len(kpts) != len(epts) or len(kpts) < 2:
        return None
    kmx = sum(p[0] for p in kpts) / len(kpts); kmy = sum(p[1] for p in kpts) / len(kpts)
    emx = sum(p[0] for p in epts) / len(epts); emy = sum(p[1] for p in epts) / len(epts)
    K0 = [(p[0] - kmx, p[1] - kmy) for p in kpts]
    E0 = [(p[0] - emx, p[1] - emy) for p in epts]
    out = []
    for mirror in (False, True):
        for phi in (0, 90, 180, 270):
            R = [rot_up(((-p[0]) if mirror else p[0], p[1]), phi) for p in K0]
            used, ss = set(), 0.0
            for r in R:
                j = min(range(len(E0)), key=lambda i: math.hypot(E0[i][0] - r[0], E0[i][1] - r[1]))
                used.add(j)
                ss += (E0[j][0] - r[0]) ** 2 + (E0[j][1] - r[1]) ** 2
            rms = math.sqrt(ss / len(R)) if len(used) == len(R) else 99.0
            c = rot_up(((-kmx) if mirror else kmx, kmy), phi)
            out.append({"phi": phi, "mirror": mirror, "rms": rms, "exact": phi,
                        "t": (emx - c[0], emy - c[1]), "keys": []})
    out.sort(key=lambda r: (r["rms"], r["mirror"]))
    return out


def clean(res):
    """Best un-mirrored candidate and whether it clearly beats the other rotations."""
    unm = [x for x in res if not x["mirror"]]
    b = unm[0]
    nxt = unm[1]["rms"] if len(unm) > 1 else 99.0
    return b, (b["rms"] <= 0.6 and b["rms"] <= 0.5 * nxt)


# ----------------------------------------------------------------- fitting
def bbox_center(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


def centres_by(pads, key):
    groups = {}
    for p in pads:
        groups.setdefault(key(p), []).extend(p["pts"])
    return {k: bbox_center(v) for k, v in groups.items() if k}


def to_up(p):
    return (p[0], -p[1])


def rot_up(p, deg):
    a = math.radians(deg)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def fit(kc, ec):
    """kc/ec: key -> (x,y) y-up.  Find phi so that E ~= R(phi)*M(K) + t."""
    keys = sorted(set(kc) & set(ec))
    if len(keys) < 2:
        return None
    results = []
    for mirror in (False, True):
        K = [((-kc[k][0]) if mirror else kc[k][0], kc[k][1]) for k in keys]
        E = [ec[k] for k in keys]
        kmx = sum(p[0] for p in K) / len(K); kmy = sum(p[1] for p in K) / len(K)
        emx = sum(p[0] for p in E) / len(E); emy = sum(p[1] for p in E) / len(E)
        sxx = sxy = 0.0
        for (ax, ay), (bx, by) in zip(K, E):
            ax -= kmx; ay -= kmy; bx -= emx; by -= emy
            sxx += ax * bx + ay * by
            sxy += ax * by - ay * bx
        spread = sum(math.hypot(p[0] - kmx, p[1] - kmy) for p in K)
        exact = math.degrees(math.atan2(sxy, sxx)) if spread > 1e-6 else 0.0
        for phi in (0, 90, 180, 270):
            RK = [rot_up(p, phi) for p in K]
            tx = sum(e[0] - r[0] for e, r in zip(E, RK)) / len(K)
            ty = sum(e[1] - r[1] for e, r in zip(E, RK)) / len(K)
            rms = math.sqrt(sum((e[0] - r[0] - tx) ** 2 + (e[1] - r[1] - ty) ** 2
                                for e, r in zip(E, RK)) / len(K))
            results.append({"phi": phi, "mirror": mirror, "rms": rms, "t": (tx, ty),
                            "exact": exact, "keys": keys})
    results.sort(key=lambda r: (r["rms"], r["mirror"]))
    return results


def norm_name(n):
    n = n.strip().upper().lstrip("~").replace("/", "").replace(".", "")
    n = re.sub(r"_[0-9A-Z]+$", "", n)  # KiCad adds _<pad> to duplicate pin names
    return {"CATHODE": "K", "ANODE": "A"}.get(n, n)


def name_centres(pads_by_num, num_to_name):
    groups = {}
    names = {norm_name(v) for v in num_to_name.values() if v}
    for num, c in pads_by_num.items():
        nm = num_to_name.get(num, "")
        if nm:
            nm = norm_name(nm)
            if nm == "C" and names == {"A", "C"}:
                nm = "K"  # diode written A/C
            groups.setdefault(nm, []).append(c)
    # only names that are unique on this side are usable
    return {k: v[0] for k, v in groups.items() if len(v) == 1}


def ang(a):
    a = a % 360
    return int(round(a)) % 360


def signed(a):
    a = ang(a)
    return a - 360 if a > 180 else a


# ------------------------------------------------------------ plugin data
def plugin_correction_rules(project_dir):
    """Read the kicad-jlcpcb-tools correction rules the plugin would use."""
    local = os.path.join(project_dir, "jlcpcb", "project.db")
    cands = []
    if os.path.exists(local):
        cands.append(local)
    for base in sorted(glob.glob(os.path.expanduser(
            "~/.local/share/kicad/*/3rdparty/plugins/*jlcpcb-tools*/jlcpcb")), reverse=True):
        cands += [os.path.join(base, "global.db"), os.path.join(base, "corrections.db")]
    for db in cands:
        if not os.path.exists(db):
            continue
        try:
            con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
            tables = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
            if "correction" not in tables:
                continue
            pat = [(r[0], float(r[1]), float(r[2] or 0), float(r[3] or 0))
                   for r in con.execute("select regex, rotation, offset_x, offset_y from correction")]
            lc = {}
            if "lcsc_correction" in tables:
                for r in con.execute("select lcsc, rotation, offset_x, offset_y from lcsc_correction"):
                    lc[str(r[0]).upper()] = (float(r[1]), float(r[2] or 0), float(r[3] or 0))
            return db, pat, lc
        except sqlite3.Error:
            continue
    return None, [], {}


def match_rule(pat, lc, ref, value, fpname, lcsc):
    """Same precedence as the plugin: exact LCSC, then longest regex hit on ref, value, footprint."""
    if lcsc and lcsc in lc:
        return ("lcsc " + lcsc,) + lc[lcsc]
    for target in (ref, value, fpname):
        best, blen = None, -1
        for rx, rot, ox, oy in pat:
            try:
                m = re.search(rx, target)
            except re.error:
                continue
            if m and len(m.group(0)) > blen:
                best, blen = (rx, rot, ox, oy), len(m.group(0))
        if best:
            return best
    return None


def read_cpl(path):
    rows = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            d = r.get("Designator") or r.get("Ref") or ""
            rows[d] = r
    return rows


# --------------------------------------------------------------------- main
def find_board(arg):
    if os.path.isdir(arg):
        boards = glob.glob(os.path.join(arg, "*.kicad_pcb"))
        if not boards:
            boards = glob.glob(os.path.join(arg, "*", "*.kicad_pcb"))
        if len(boards) != 1:
            sys.exit("Expected one .kicad_pcb in %s, found %d. Pass the board file itself."
                     % (arg, len(boards)))
        return boards[0]
    if arg.endswith(".kicad_pro"):
        arg = arg[:-len(".kicad_pro")] + ".kicad_pcb"
    if not os.path.exists(arg):
        sys.exit("No such board: %s" % arg)
    return arg


def main():
    ap = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0] + "\n\n" + __doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  jlc_rotation.py ~/ham/SDR-Breakout/hardware
  jlc_rotation.py board.kicad_pcb --cpl jlcpcb/production_files/CPL-board.csv
  jlc_rotation.py board.kicad_pcb --all --json out.json

columns:
  JLCfix    rotation still needed on top of the CPL, counter-clockwise
            (KiCad/JLC sense).  'cw' is the same turn written clockwise.
  names     cross-check by pin name (or diode polarity read from the EasyEDA
            symbol drawing).  DIFF means the two libraries number the pads
            differently and the name-based answer was used.
  store     the total per-part correction to store for this C-number in the
            plugin's Corrections Manager ("part number" rule).  That rule
            replaces any footprint pattern rule, so it is the whole correction,
            not the difference.
  rms       pad-centre fit residual in mm; FLAG lines need a human look.""")
    ap.add_argument("board", nargs="?", help="KiCad project folder, .kicad_pro or .kicad_pcb")
    ap.add_argument("--cpl", help="CPL csv to check (default: newest jlcpcb/production_files/CPL-*.csv)")
    ap.add_argument("--all", action="store_true", help="also list 2-terminal non-polar parts (R, C, L, ...)")
    ap.add_argument("--refs", help="comma list of references to check")
    ap.add_argument("--refresh", action="store_true", help="re-download EasyEDA data instead of using the cache")
    ap.add_argument("--offline", action="store_true", help="use cached EasyEDA data only")
    ap.add_argument("--json", help="also write full results to this JSON file")
    if len(sys.argv) == 1:
        ap.print_help()
        return 0
    a = ap.parse_args()
    if not a.board:
        ap.print_help()
        return 0
    pcb = find_board(a.board)
    pdir = os.path.dirname(os.path.abspath(pcb))
    cpl_path = a.cpl
    if not cpl_path:
        c = sorted(glob.glob(os.path.join(pdir, "jlcpcb", "production_files", "CPL-*.csv")),
                   key=os.path.getmtime)
        cpl_path = c[-1] if c else None
    cpl = read_cpl(cpl_path) if cpl_path else {}
    dbpath, pat, lc = plugin_correction_rules(pdir)
    print("board : %s" % pcb)
    print("CPL   : %s" % (cpl_path or "(none found; predicting plugin output)"))
    print("rules : %s" % (dbpath or "(plugin correction database not found)"))
    print()
    want = set(x.strip() for x in a.refs.split(",")) if a.refs else None
    results = []
    for fp in sorted(kicad_footprints(pcb), key=lambda f: (re.sub(r"\d+", "", f["ref"]),
                                                           int(re.sub(r"\D", "", f["ref"]) or 0))):
        if want and fp["ref"] not in want:
            continue
        lcsc = lcsc_of(fp["props"])
        if not lcsc or fp["dnp"] or fp["exclude_pos"]:
            continue
        r = {"ref": fp["ref"], "lcsc": lcsc, "footprint": fp["fpname"], "flags": [],
             "layer": "bottom" if fp["layer"] == "B.Cu" else "top", "kicad_rot": fp["rot"]}
        results.append(r)
        theta = fp["rot"] if r["layer"] == "top" else (180 - fp["rot"])
        rule = match_rule(pat, lc, fp["ref"], fp["value"], fp["fpname"], lcsc)
        r["plugin_rule"] = rule[0] if rule else ""
        r["plugin_rule_rot"] = rule[1] if rule else 0.0
        row = cpl.get(fp["ref"])
        if row is not None:
            r["cpl_rot"] = float(row["Rotation"])
            pred = ang(theta + r["plugin_rule_rot"])
            if ang(r["cpl_rot"]) != pred:
                r["flags"].append("CPL rotation %g differs from board+rule %d (board changed since CPL?)"
                                  % (r["cpl_rot"], pred))
        else:
            r["cpl_rot"] = ang(theta + r["plugin_rule_rot"])
            if cpl:
                r["flags"].append("not in CPL")
        nums = {p["num"] for p in fp["pads"]}
        r["two_pin_nonpolar"] = (len(nums) <= 2 and fp["ref"][:1] in "RCLF" and fp["ref"][:2] != "CR")
        try:
            data = fetch_easyeda(lcsc, a.refresh, a.offline)
            r["ee_package"], epads, r["ee_3d_rot"] = easyeda_pads(data)
            ee_names = easyeda_pin_names(data)
        except Exception as e:
            r["flags"].append("EasyEDA fetch failed: %s" % e)
            continue
        if not epads:
            r["flags"].append("EasyEDA package has no pads")
            continue
        kc = centres_by(fp["pads"], lambda p: p["num"])
        ec = centres_by(epads, lambda p: p["num"])
        kall = bbox_center([q for p in fp["pads"] for q in p["pts"]])
        eall = bbox_center([q for p in epads for q in p["pts"]])
        only_k = sorted(set(kc) - set(ec)); only_e = sorted(set(ec) - set(kc))
        if only_k or only_e:
            r["flags"].append("pad numbers differ: KiCad-only %s, EasyEDA-only %s" % (only_k, only_e))
        res = fit({k: to_up(v) for k, v in kc.items()}, {k: to_up(v) for k, v in ec.items()})
        r["method"] = "pad numbers"
        if not res or only_k or only_e:
            ures = fit_unlabelled([to_up(v) for v in kc.values()], [to_up(v) for v in ec.values()])
            if ures and clean(ures)[1]:
                res = ures
                r["method"] = "pad shape only"
                r["flags"].append("pad numbers differ; matched by pad layout alone (layout is not symmetric, so the match is unique)")
        if not res:
            if len(kc) == 1 and len(ec) == 1:
                r["method"] = "single pad"
                r["flags"].append("single pad: rotation does not matter for placement")
            else:
                r["flags"].append("fewer than 2 pad numbers in common; cannot fit")
            continue
        best = res[0]
        bu, ok = clean(res)
        r["rms"] = round(bu["rms"], 3)
        r["exact_angle"] = round(bu["exact"] % 360, 1)
        if best["mirror"] and best["rms"] + 0.05 < bu["rms"]:
            r["flags"].append("mirrored pad numbering fits better (rms %.3f vs %.3f): pin order reversed"
                              % (best["rms"], bu["rms"]))
        if not ok:
            r["flags"].append("no clean pad match (best rms %.2f mm); result unreliable" % bu["rms"])
        d = abs(((bu["exact"] - bu["phi"]) + 180) % 360 - 180)
        if d > 5 and bu["rms"] < 1:
            r["flags"].append("best continuous angle %.1f is not a multiple of 90" % (bu["exact"] % 360))
        # pin-name cross check: names say what a pad is, numbers are only labels
        knames = {p["num"]: p["func"] for p in fp["pads"]}
        r["name_check"] = ""
        src = "names"
        kn = name_centres({k: to_up(v) for k, v in kc.items()}, knames)
        en = name_centres({k: to_up(v) for k, v in ec.items()}, ee_names)
        if len(set(kn) & set(en)) < 2 and len(kc) == 2:
            pol = easyeda_diode_polarity(data)
            if pol:
                en = name_centres({k: to_up(v) for k, v in ec.items()}, pol)
                src = "symbol"
        common = set(kn) & set(en)
        if len(common) >= 2 and r["method"] == "pad numbers":
            nres = fit(kn, en)
            nb, nok = clean(nres)
            if nok:
                r["name_check"] = ("ok-" if nb["phi"] == bu["phi"] else "DIFF-") + src
                if nb["phi"] != bu["phi"]:
                    r["flags"].append("pin %s (%s) disagree with pad numbers: the libraries number the pads "
                                      "differently; using the %s (pad-number answer would be store %d)"
                                      % ("names" if src == "names" else "polarity read from the EasyEDA symbol drawing",
                                         ",".join(sorted(common)), "names" if src == "names" else "symbol",
                                         signed(-bu["phi"])))
                    tsave = [x for x in res if x["phi"] == nb["phi"] and not x["mirror"]][0]["t"]
                    bu = dict(nb)
                    bu["t"] = tsave
            else:
                r["name_check"] = "nofit-" + src
        elif len(kc) == 2 and fp["ref"][:1] == "D":
            r["flags"].append("2-pin diode matched by pad number only; polarity not cross-checked")
        r["phi"] = bu["phi"]
        # rotation answer
        need = ang(theta - bu["phi"])                  # rotation JLC needs in the CPL
        r["jlc_fix_ccw"] = signed(need - r["cpl_rot"])  # still to add to the CPL
        r["store"] = signed(-bu["phi"])                 # total per-C-number correction
        # centroid: EasyEDA origin expressed in KiCad local frame vs CPL point
        tx, ty = bu["t"]
        o = rot_up((-tx, -ty), -bu["phi"])               # EasyEDA origin, K frame y-up
        ol = (o[0] - kall[0], -o[1] - kall[1])         # y-down, relative to pad bbox centre
        r["origin_offset"] = (round(ol[0], 3), round(ol[1], 3))
        cc = rot_up(to_up(eall), 0)
        bc = rot_up((cc[0] - tx, cc[1] - ty), -bu["phi"])
        bl = (bc[0] - kall[0], -bc[1] - kall[1])
        r["bbox_offset"] = (round(bl[0], 3), round(bl[1], 3))
        if bu["rms"] <= FIT_TOL_MM and math.hypot(*ol) > 0.1:
            r["flags"].append("EasyEDA origin sits %.2f mm from the KiCad pad centre (local x %.2f, y %.2f)"
                              % (math.hypot(*ol), ol[0], ol[1]))
    # ------------------------------------------------------------ report
    show = [r for r in results if a.all or not r.get("two_pin_nonpolar")]
    hdr = "%-5s %-8s %-30s %6s %5s %6s %5s %6s %8s  %s" % (
        "ref", "LCSC", "KiCad footprint", "CPL", "rms", "JLCfix", "cw", "store", "names", "flags")
    print(hdr)
    print("-" * len(hdr))
    for r in show:
        if "jlc_fix_ccw" in r:
            fix = r["jlc_fix_ccw"]
            print("%-5s %-8s %-30s %6g %5.2f %6d %5d %6d %8s  %s" % (
                r["ref"], r["lcsc"], r["footprint"][:30], r["cpl_rot"], r["rms"], fix,
                signed(-fix), r["store"], r["name_check"] or "-",
                "FLAG" if r["flags"] else ""))
        else:
            print("%-5s %-8s %-30s %6s %5s %6s %5s %6s %8s  FLAG" % (
                r["ref"], r["lcsc"], r["footprint"][:30], r.get("cpl_rot", ""), "-", "?", "?", "?", "-"))
    flagged = [r for r in show if r["flags"]]
    if flagged:
        print("\nflags:")
        for r in flagged:
            for f in r["flags"]:
                print("  %-5s %s" % (r["ref"], f))
    need = [r for r in show if r.get("jlc_fix_ccw")]
    print("\n%d parts checked, %d need a rotation change, %d flagged." % (len(show), len(need), len(flagged)))
    if need:
        print("\nPer-part rules to add in the plugin's Corrections Manager (part number -> rotation,")
        print("counter-clockwise degrees; parts whose current rule is already right are not listed):")
        seen = {}
        for r in show:
            if "store" in r and r.get("jlc_fix_ccw"):
                seen.setdefault(r["lcsc"], (r["store"], []))[1].append(r["ref"])
        for k, (v, refs) in sorted(seen.items()):
            print("  %-9s %4d   (%s)" % (k, v, ", ".join(refs)))
    if a.json:
        with open(a.json, "w") as f:
            json.dump(results, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
