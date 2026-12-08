"""Chequeo estructural minimo de un IFC STEP (sin ifcopenshell)."""
import re
import sys
from collections import Counter

EXPECTED_ATTRS = {
    "IFCPROJECT": 9, "IFCSITE": 14, "IFCBUILDING": 12, "IFCBUILDINGSTOREY": 10,
    "IFCROOF": 9, "IFCBEAM": 9, "IFCCOLUMN": 9, "IFCBUILDINGELEMENTPROXY": 9,
    "IFCTRIANGULATEDFACESET": 5, "IFCSHAPEREPRESENTATION": 4, "IFCPROPERTYSET": 5,
    "IFCRELDEFINESBYPROPERTIES": 6, "IFCRELAGGREGATES": 6, "IFCRELCONTAINEDINSPATIALSTRUCTURE": 6,
    "IFCFACETEDBREP": 1, "IFCSHELLBASEDSURFACEMODEL": 1, "IFCCLOSEDSHELL": 1, "IFCOPENSHELL": 1,
    "IFCFACE": 1, "IFCFACEOUTERBOUND": 2, "IFCPOLYLOOP": 1, "IFCCARTESIANPOINT": 1,
}
B64 = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$")


def top_level_args(s):
    """Split STEP argument string on top-level commas (ignores nested parens and quoted strings)."""
    out, depth, cur, q = [], 0, "", False
    for ch in s:
        if ch == "'":
            q = not q
        if not q:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                out.append(cur)
                cur = ""
                continue
        cur += ch
    out.append(cur)
    return out


def check(path):
    txt = open(path, encoding="utf-8").read()
    errors = []
    if not txt.startswith("ISO-10303-21;") or not txt.rstrip().endswith("END-ISO-10303-21;"):
        errors.append("cabecera/cierre STEP invalidos")
    ents = dict(re.findall(r"^#(\d+)=(.*);$", txt, re.M))
    refs = set(int(r) for r in re.findall(r"#(\d+)", txt))
    missing = sorted(r for r in refs if str(r) not in ents)
    if missing:
        errors.append(f"referencias sin definir: {missing[:10]}")
    types = Counter()
    gids = []
    for eid, body in ents.items():
        m = re.match(r"([A-Z0-9]+)\((.*)\)$", body, re.S)
        if not m:
            errors.append(f"#{eid} mal formada")
            continue
        name, args = m.group(1), m.group(2)
        types[name] += 1
        n = len(top_level_args(args))
        if name in EXPECTED_ATTRS and n != EXPECTED_ATTRS[name]:
            errors.append(f"#{eid} {name}: {n} atributos, esperado {EXPECTED_ATTRS[name]}")
        g = re.match(r"'([^']{22})'", args)
        if g and name.startswith(("IFCPROJECT", "IFCSITE", "IFCBUILDING", "IFCROOF", "IFCBEAM", "IFCCOLUMN", "IFCREL", "IFCPROPERTYSET")):
            gids.append(g.group(1))
    bad = [g for g in gids if set(g) - B64 or g[0] not in "0123"]
    if bad:
        errors.append(f"GlobalId invalidos: {bad[:3]}")
    if len(gids) != len(set(gids)):
        errors.append("GlobalId duplicados")
    ptlists = " ".join(b for b in ents.values() if b.startswith("IFCCARTESIANPOINT"))
    coords = [tuple(map(float, c)) for c in re.findall(r"\((-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\)", ptlists)]
    xs, ys, zs = zip(*coords)
    return errors, types, len(gids), (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


if __name__ == "__main__":
    errors, types, ngid, bb = check(sys.argv[1])
    for t in ("IFCPROJECT", "IFCSITE", "IFCBUILDING", "IFCBUILDINGSTOREY", "IFCROOF", "IFCBEAM",
              "IFCCOLUMN", "IFCBUILDINGELEMENTPROXY", "IFCTRIANGULATEDFACESET", "IFCFACETEDBREP",
              "IFCSHELLBASEDSURFACEMODEL", "IFCFACE", "IFCPROPERTYSET"):
        print(f"{t:26s} {types[t]}")
    print(f"GlobalIds: {ngid} unicos y validos" if not any("GlobalId" in e for e in errors) else "GlobalIds: ERROR")
    print("bbox (m): x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f" % bb)
    print("ERRORES:\n  " + "\n  ".join(errors) if errors else "Sin errores estructurales")
    sys.exit(1 if errors else 0)
