#!/usr/bin/env python3
"""Generate ORIGINAL low-poly glTF 2.0 models (authored here; no third-party assets). Output: experimental/web/assets/*.gltf (self-contained, embedded buffers).
Models are illustrative only: not a specific aircraft, not a certified or proposed design. Licence of these generated files: Apache-2.0 (same as the project)."""
import base64, json, math, struct
from pathlib import Path
OUT = Path(__file__).resolve().parents[1] / "web" / "assets"
class Mesh:
    def __init__(s): s.pos, s.nrm, s.idx = [], [], []
    def _add(s, quad_pts, n):
        snap = lambda t: tuple(0.0 if abs(v) < 1e-9 else v for v in t)   # trig rounding residue (~1e-16) differs between platforms' libm; the true value is 0
        quad_pts = [snap(q) for q in quad_pts]; n = snap(n)
        b = len(s.pos); s.pos += quad_pts; s.nrm += [n] * len(quad_pts); s.idx += [b, b + 1, b + 2, b, b + 2, b + 3]
    def box(s, cx, cy, cz, sx, sy, sz):
        x0, x1, y0, y1, z0, z1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2
        F = [((1, 0, 0), [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)]), ((-1, 0, 0), [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)]),
             ((0, 1, 0), [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)]), ((0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
             ((0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]), ((0, 0, -1), [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)])]
        for n, q in F: s._add(q, n)
    def loft(s, secs, seg=14):
        """Smooth elliptical hull along z. secs: [(z, rx, ry, cy)]; end sections may have rx=ry=0 (a point). Normals are per-quad, outward."""
        ring = lambda z, rx, ry, cy, a: (rx * math.cos(a), cy + ry * math.sin(a), z)
        for k in range(len(secs) - 1):
            for i in range(seg):
                a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg; am = (a0 + a1) / 2
                q = [ring(*secs[k], a0), ring(*secs[k], a1), ring(*secs[k + 1], a1), ring(*secs[k + 1], a0)]
                s._add(q, (math.cos(am), math.sin(am), 0))
    def disc(s, cx, cy, cz, r, h, seg=12):  # vertical cylinder (axis = y)
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg; c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            nm = ((c0 + c1) / 2, 0, (s0 + s1) / 2)
            s._add([(cx + r * c0, cy, cz + r * s0), (cx + r * c1, cy, cz + r * s1), (cx + r * c1, cy + h, cz + r * s1), (cx + r * c0, cy + h, cz + r * s0)], nm)
            b = len(s.pos); s.pos += [(cx, cy + h, cz), (cx + r * c0, cy + h, cz + r * s0), (cx + r * c1, cy + h, cz + r * s1)]; s.nrm += [(0, 1, 0)] * 3; s.idx += [b, b + 2, b + 1]
def gltf(name, parts):
    """parts: list of (Mesh, rgba). One primitive and material per part; all share one embedded buffer."""
    buf = bytearray(); bv, acc, prims, mats = [], [], [], []
    def push(data, target):
        while len(buf) % 4: buf.append(0)
        bv.append(dict(buffer=0, byteOffset=len(buf), byteLength=len(data), target=target)); buf.extend(data); return len(bv) - 1
    for part in parts:
        mesh, col = part[0], part[1]; opt = part[2] if len(part) > 2 else None
        P = b"".join(struct.pack("<3f", *p) for p in mesh.pos); N = b"".join(struct.pack("<3f", *n) for n in mesh.nrm); I = struct.pack(f"<{len(mesh.idx)}H", *mesh.idx)
        mn = [min(p[i] for p in mesh.pos) for i in range(3)]; mx = [max(p[i] for p in mesh.pos) for i in range(3)]
        a = len(acc); acc.append(dict(bufferView=push(P, 34962), componentType=5126, count=len(mesh.pos), type="VEC3", min=mn, max=mx))
        acc.append(dict(bufferView=push(N, 34962), componentType=5126, count=len(mesh.nrm), type="VEC3")); acc.append(dict(bufferView=push(I, 34963), componentType=5123, count=len(mesh.idx), type="SCALAR"))
        pr = dict(metal=0.1, rough=0.8, emit=None); pr.update(opt or {})
        m = dict(pbrMetallicRoughness=dict(baseColorFactor=col, metallicFactor=pr["metal"], roughnessFactor=pr["rough"]), doubleSided=True)
        if pr["emit"]: m["emissiveFactor"] = pr["emit"]
        if col[3] < 1: m["alphaMode"] = "BLEND"
        mats.append(m); prims.append(dict(attributes=dict(POSITION=a, NORMAL=a + 1), indices=a + 2, material=len(mats) - 1))
    return dict(asset=dict(version="2.0", generator="aerocivic experimental/scripts/make_models.py", copyright="Apache-2.0, original low-poly illustration"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0, name=name)],
                meshes=[dict(name=name, primitives=prims)], materials=mats, accessors=acc, bufferViews=bv, buffers=[dict(byteLength=len(buf), uri="data:application/octet-stream;base64," + base64.b64encode(bytes(buf)).decode())],
                extras=dict(label="Illustrative model, not a specific aircraft or certified design; not a proposed site."))

def pad():
    """Vertiport pad, about 30 m across (illustrative size class): concrete slab, safety-area ring, H marking, perimeter lights, windsock."""
    base, ring, mark, lights, pole, sock = Mesh(), Mesh(), Mesh(), Mesh(), Mesh(), Mesh()
    base.disc(0, 0, 0, 15, 0.5, 40); ring.disc(0, 0.5, 0, 13.6, 0.04, 40); base.disc(0, 0.5, 0, 12.8, 0.03, 40)
    for b in ((-2.6, 0, 1.0, 0.06, 9.0), (2.6, 0, 1.0, 0.06, 9.0), (0, 0, 5.2, 0.06, 1.0)): mark.box(b[0], 0.56, b[1], b[2], b[3], b[4])
    for i in range(16): a = 2 * math.pi * i / 16; lights.box(14.4 * math.cos(a), 0.62, 14.4 * math.sin(a), 0.5, 0.25, 0.5)
    pole.box(17.5, 3.0, 12.0, 0.14, 6.0, 0.14); sock.box(17.5, 5.7, 11.0, 0.5, 0.5, 2.0)
    edge, chev, apron = Mesh(), Mesh(), Mesh()
    apron.disc(0, -0.02, 0, 19, 0.06, 40)            # surrounding apron plate so the pad reads against any imagery
    edge.disc(0, 0.5, 0, 9.0, 0.035, 40)             # inner touchdown circle (painted ring, illustrative)
    for i in range(8): a = 2 * math.pi * i / 8; chev.box(11.2 * math.cos(a), 0.56, 11.2 * math.sin(a), 0.9, 0.05, 0.25)
    base.disc(0, 0.5, 0, 9.0 - 0.35, 0.04, 40)       # hides the centre of the ring so only a ring shows
    return gltf("vertiport_pad_illustrative", [(apron, [0.30, 0.31, 0.33, 1], dict(rough=0.95)), (base, [0.55, 0.57, 0.59, 1], dict(rough=0.9)), (ring, [0.96, 0.78, 0.08, 1], dict(rough=0.6)), (edge, [1, 1, 1, 1], dict(rough=0.5)), (mark, [1, 1, 1, 1], dict(rough=0.5)), (chev, [0.96, 0.78, 0.08, 1], dict(rough=0.5)), (lights, [1.0, 0.85, 0.3, 1], dict(emit=[1.0, 0.8, 0.2], rough=0.3)), (pole, [0.7, 0.7, 0.72, 1], dict(metal=0.7, rough=0.4)), (sock, [0.95, 0.4, 0.1, 1])])
def evtol():
    """Generic eVTOL size class: about 12 m span, 9 m long, lift rotors on booms, glass canopy, landing gear. Sits on the pad (origin at ground contact). Not a specific aircraft."""
    hull, wing, boom, rot, glass, gear = Mesh(), Mesh(), Mesh(), Mesh(), Mesh(), Mesh()
    hull.loft([(-4.5, 0, 0, 1.35), (-3.6, 0.55, 0.55, 1.35), (-1.2, 0.85, 0.8, 1.4), (1.6, 0.8, 0.75, 1.4), (3.8, 0.45, 0.45, 1.5), (4.5, 0, 0, 1.5)], 14)
    glass.loft([(-3.7, 0, 0, 1.75), (-3.0, 0.5, 0.35, 1.78), (-1.6, 0.72, 0.45, 1.85), (-0.6, 0.55, 0.3, 1.85), (-0.2, 0, 0, 1.8)], 12)
    wing.box(0, 1.95, 0.4, 12.0, 0.14, 1.7); wing.box(0, 2.35, 4.0, 3.6, 0.1, 0.8); wing.box(-1.2, 2.0, 4.2, 0.1, 1.0, 0.8); wing.box(1.2, 2.0, 4.2, 0.1, 1.0, 0.8)
    for sx in (-1, 1):
        boom.box(sx * 3.0, 2.0, 0.4, 0.22, 0.2, 7.0)
        for z in (-2.6, 0.4, 3.4): rot.disc(sx * 3.0, 2.15, z, 1.45, 0.04, 20); boom.box(sx * 3.0, 2.0, z, 0.35, 0.3, 0.35)
        gear.box(sx * 0.9, 0.55, -0.6, 0.12, 1.1, 0.12); gear.box(sx * 0.9, 0.55, 2.4, 0.12, 1.1, 0.12); gear.box(sx * 0.9, 0.04, 0.9, 0.18, 0.08, 4.4)
    nav = Mesh(); nav.box(-6.0, 2.0, 0.4, 0.2, 0.2, 0.2); nav.box(6.0, 2.0, 0.4, 0.2, 0.2, 0.2)
    return gltf("evtol_illustrative", [(hull, [0.94, 0.95, 0.97, 1], dict(metal=0.35, rough=0.35)), (glass, [0.08, 0.16, 0.28, 0.85], dict(metal=0.6, rough=0.1)), (wing, [0.2, 0.36, 0.62, 1], dict(metal=0.3, rough=0.4)), (boom, [0.28, 0.3, 0.34, 1], dict(metal=0.6, rough=0.4)), (rot, [0.1, 0.1, 0.12, 0.7]), (gear, [0.15, 0.15, 0.17, 1], dict(metal=0.5)), (nav, [1, 0.2, 0.2, 1], dict(emit=[1, 0.1, 0.1]))])
def terminal():
    """Conceptual passenger terminal, about 24 x 14 m footprint, 5.5 m high with a canopy. Illustrative massing only."""
    shell, glass, roof, door, slab = Mesh(), Mesh(), Mesh(), Mesh(), Mesh()
    slab.box(0, 0.1, 0, 28, 0.2, 18); shell.box(0, 2.9, 0, 24, 5.4, 14); glass.box(0, 2.4, 7.05, 18, 3.0, 0.12); glass.box(-12.05, 2.4, 0, 0.12, 3.0, 9); roof.box(0, 5.8, 1.5, 26, 0.35, 19); door.box(0, 1.4, 7.1, 2.6, 2.4, 0.16)
    col, sign, fin = Mesh(), Mesh(), Mesh()
    for x in (-9, -3, 3, 9): col.box(x, 2.9, 8.2, 0.35, 5.4, 0.35)          # canopy columns
    sign.box(0, 5.1, 7.1, 6.0, 0.55, 0.1); fin.box(0, 0.3, 8.6, 26, 0.12, 2.0)  # lit sign band and walkway apron
    glass.box(9, 2.4, 7.05, 5, 3.0, 0.12); glass.box(-9, 2.4, 7.05, 5, 3.0, 0.12)
    for x in range(-11, 12, 2): col.box(x, 2.4, 7.12, 0.08, 3.0, 0.1)          # window mullions
    for x in (-6, 0, 6): shell.box(x, 6.3, -2, 3.0, 0.9, 2.4)                    # rooftop plant (massing only)
    return gltf("terminal_conceptual", [(slab, [0.58, 0.58, 0.6, 1], dict(rough=0.95)), (shell, [0.86, 0.87, 0.9, 1], dict(rough=0.7)), (glass, [0.22, 0.42, 0.6, 0.8], dict(metal=0.6, rough=0.1, emit=[0.05, 0.12, 0.2])), (roof, [0.22, 0.25, 0.32, 1], dict(metal=0.4, rough=0.5)), (door, [0.12, 0.17, 0.27, 1]), (col, [0.8, 0.82, 0.86, 1], dict(metal=0.5, rough=0.4)), (sign, [0.2, 0.55, 0.9, 1], dict(emit=[0.1, 0.4, 0.8])), (fin, [0.7, 0.7, 0.72, 1], dict(rough=0.9))])
def charging():
    """Conceptual charging bay: slab, two charging pylons with cable housings, small canopy. Illustrative only; no electrical design implied."""
    slab, pylon, head, canopy, stripe = Mesh(), Mesh(), Mesh(), Mesh(), Mesh()
    slab.box(0, 0.08, 0, 12, 0.16, 8); stripe.box(0, 0.18, 0, 11.4, 0.03, 0.2)
    for x in (-3, 3): pylon.box(x, 1.1, -2.4, 0.5, 2.2, 0.4); head.box(x, 1.9, -2.1, 0.7, 0.5, 0.25)
    canopy.box(0, 3.4, -2.2, 10, 0.2, 2.6); pylon.box(-4.8, 1.7, -3.2, 0.18, 3.4, 0.18); pylon.box(4.8, 1.7, -3.2, 0.18, 3.4, 0.18)
    led = Mesh(); led.box(-3, 2.2, -1.95, 0.5, 0.08, 0.05); led.box(3, 2.2, -1.95, 0.5, 0.08, 0.05)
    return gltf("charging_conceptual", [(slab, [0.5, 0.52, 0.55, 1], dict(rough=0.95)), (stripe, [0.2, 0.75, 0.4, 1], dict(emit=[0.05, 0.3, 0.12])), (pylon, [0.88, 0.9, 0.93, 1], dict(metal=0.6, rough=0.35)), (head, [0.2, 0.75, 0.4, 1], dict(emit=[0.05, 0.35, 0.15])), (canopy, [0.26, 0.29, 0.36, 1], dict(metal=0.5, rough=0.5)), (led, [0.3, 1, 0.5, 1], dict(emit=[0.2, 1, 0.4]))])
def ground_access():
    """Conceptual access road (about 7 m wide) and a small parking apron with stall lines. Illustrative only; no traffic design implied."""
    road, dash, lot, line = Mesh(), Mesh(), Mesh(), Mesh()
    road.box(0, 0.05, 0, 90, 0.1, 7); lot.box(0, 0.05, -12.5, 30, 0.1, 18)
    for i in range(-8, 9): dash.box(i * 5, 0.11, 0, 2.2, 0.02, 0.2)
    for i in range(-7, 8): line.box(i * 2, 0.11, -12.5, 0.1, 0.02, 12)
    curb = Mesh(); curb.box(0, 0.1, 3.7, 90, 0.2, 0.3); curb.box(0, 0.1, -3.7, 90, 0.2, 0.3)
    cars = [Mesh() for _ in range(3)]; cc = [[0.75, 0.12, 0.12, 1], [0.15, 0.3, 0.55, 1], [0.85, 0.85, 0.87, 1]]
    for k, xz in enumerate([(-12, -9.5), (-8, -9.5), (-4, -15.5), (0, -9.5), (4, -15.5), (8, -9.5), (12, -15.5), (-12, -15.5)]):
        m = cars[k % 3]; m.box(xz[0], 0.55, xz[1], 1.8, 0.9, 4.2); m.box(xz[0], 1.15, xz[1], 1.6, 0.5, 2.2)
    xw = Mesh()
    for i in range(7): xw.box(-3.0 + i * 1.0, 0.11, 5.6, 0.5, 0.02, 3.2)    # pedestrian crossing stripes (illustrative)
    return gltf("ground_access_conceptual", [(road, [0.17, 0.18, 0.2, 1], dict(rough=0.95)), (dash, [0.95, 0.9, 0.3, 1], dict(rough=0.6)), (lot, [0.21, 0.22, 0.25, 1], dict(rough=0.95)), (line, [1, 1, 1, 1], dict(rough=0.6)), (curb, [0.65, 0.65, 0.66, 1], dict(rough=0.9)), (cars[0], [0.75, 0.12, 0.12, 1], dict(metal=0.5, rough=0.35)), (cars[1], [0.15, 0.3, 0.55, 1], dict(metal=0.5, rough=0.35)), (cars[2], [0.85, 0.85, 0.87, 1], dict(metal=0.5, rough=0.35)), (xw, [1, 1, 1, 1], dict(rough=0.6))])
PADS_N = [0, 45, -45, 90]
def site_context(padn, surface=False):
    """Connected-site context for N pads: lawn, paved apron, taxi spine + connectors, walkways, road, light poles, trees and hedges. Coordinates mirror web/wb_core.js siteLayout (x = east, z = -north).
    Illustrative site surface only: not terrain, imagery, a survey, or a design."""
    ns = PADS_N[:padn]; nmin, nmax = min(ns), max(ns); lown = min(ns[0:1] + ns) if padn < 3 else -45; ng = lown - 45
    lawn, pave, taxi, line, walk, asph, pole, lamp, trunk, leaf1, leaf2, hedge, mark = [Mesh() for _ in range(13)]
    def B(m, e0, e1, n0, n1, y0, y1): m.box((e0 + e1) / 2, (y0 + y1) / 2, -(n0 + n1) / 2, e1 - e0, y1 - y0, n1 - n0)
    B(lawn, -75, 130, ng - 40, nmax + 75, -0.4, -0.08); B(pave, -24, 92, ng + 3, nmax + 26, -0.08, -0.03)
    B(taxi, 22, 30, nmin - 12, nmax + 12, -0.03, 0.03); B(line, 25.9, 26.1, nmin - 10, nmax + 10, 0.03, 0.045)
    for n in ns: B(taxi, 15, 22, n - 3, n + 3, -0.03, 0.03); B(line, 15, 22, n - 0.1, n + 0.1, 0.03, 0.045)
    B(walk, 46, 61, -1.25, 1.25, -0.03, 0.04); B(walk, 54, 56.5, ng + 21.5, 1.25, -0.03, 0.04); B(walk, 46, 48.5, -12, 36 if padn >= 3 else 18, -0.03, 0.04)
    B(asph, -140, 0, ng - 3.5, ng + 3.5, -0.03, 0.05); B(asph, 90, 200, ng - 3.5, ng + 3.5, -0.03, 0.05)   # the road runs off the lawn edge in both directions, so it reads as connected to the wider network
    for e in range(-136, 196, 12):
        if not 0 < e < 90 and not -4 < e < 4: B(mark, e, e + 5, ng - 0.1, ng + 0.1, 0.05, 0.06)
    for n in range(int(nmin - 12), int(nmax + 13), 24): pole.box(32, 3.5, -n, 0.22, 7, 0.22); lamp.box(32, 7.1, -n, 0.9, 0.18, 0.5)
    for e in range(10, 91, 30): pole.box(e, 3.0, -(ng + 5.2), 0.2, 6, 0.2); lamp.box(e, 6.1, -(ng + 5.2), 0.8, 0.16, 0.45)
    for n in (-9, 9): pole.box(60, 2.5, -n, 0.18, 5, 0.18); lamp.box(60, 5.1, -n, 0.7, 0.14, 0.4)
    for sgn in (-1, 1):
        for n in range(-12, 13, 6): hedge.box(51, 0.4, -(n if abs(n) > 3 else sgn * 4), 4, 0.8, 0.7) if abs(n) > 3 and n * sgn > 0 else None
    B(hedge, 30, 60, ng + 22.5, ng + 23.4, -0.03, 0.9)
    spots = [(e, ng - 14) for e in range(-60, 121, 15) if not 40 < e < 80] + [(e, nmax + 48) for e in range(-60, 121, 15)] + [(-48, n) for n in range(int(ng), int(nmax + 40), 16)] + [(124, n) for n in range(int(ng + 14), int(nmax + 40), 16)]
    keep = [(-30, 30, n - 30, n + 30) for n in ns] + [(50, 90, -20, 20), (28, 52, -22, 42), (84, 128, -30, 40), (-6, 100, ng - 10, ng + 26)]   # pad + taxiway, terminal, charging bays, energy yards, road + parking: no tree may stand here (min clearance incl. crown)
    spots = [(e, n) for e, n in spots if not any(a - 2 <= e <= b + 2 and c - 2 <= n <= d + 2 for a, b, c, d in keep)]
    for k, (e, n) in enumerate(spots):
        trunk.disc(e, 0, -n, 0.25, 2.2, 6); L = leaf1 if k % 2 else leaf2; L.disc(e, 1.8, -n, 1.9, 1.0, 8); L.disc(e, 2.6, -n, 1.35, 1.0, 8); L.disc(e, 3.4, -n, 0.8, 0.9, 8)
    if surface: return gltf(f"site_surface_p{padn}", [(lawn, [0.36, 0.52, 0.28, 1], dict(rough=1.0)), (pave, [0.66, 0.67, 0.69, 1], dict(rough=0.95))])
    return gltf(f"site_context_p{padn}", [(taxi, [0.42, 0.44, 0.47, 1], dict(rough=0.95)), (line, [0.96, 0.82, 0.12, 1], dict(rough=0.6)), (walk, [0.84, 0.8, 0.7, 1], dict(rough=0.9)),
                (asph, [0.17, 0.18, 0.2, 1], dict(rough=0.95)), (mark, [0.95, 0.95, 0.95, 1], dict(rough=0.6)), (pole, [0.25, 0.27, 0.3, 1], dict(metal=0.5, rough=0.5)), (lamp, [1, 0.92, 0.7, 1], dict(emit=[0.9, 0.8, 0.45])),
                (trunk, [0.35, 0.24, 0.14, 1], dict(rough=1.0)), (leaf1, [0.18, 0.42, 0.2, 1], dict(rough=1.0)), (leaf2, [0.25, 0.5, 0.22, 1], dict(rough=1.0)), (hedge, [0.14, 0.34, 0.17, 1], dict(rough=1.0))])

def electrical():
    """Conceptual electrical yard: pad-mounted transformer, switchgear cabinet, fenced. Massing only; no electrical design implied."""
    slab, tx, cab, fence, stripe = Mesh(), Mesh(), Mesh(), Mesh(), Mesh()
    slab.box(0, 0.08, 0, 12, 0.16, 9); stripe.box(0, 0.18, 4.2, 11.4, 0.03, 0.2)
    tx.box(-2.6, 0.95, 0, 2.4, 1.6, 2.0); tx.box(-2.6, 1.85, 0, 2.0, 0.3, 1.7)
    cab.box(2.2, 1.1, 0, 1.8, 2.0, 1.2); cab.box(4.3, 1.1, 0, 1.6, 2.0, 1.2)
    for x in (-5.8, 5.8):
        for z in (-4.2, 4.2): fence.box(x, 1.0, z, 0.12, 2.0, 0.12)
    fence.box(0, 1.9, -4.2, 11.6, 0.08, 0.08); fence.box(0, 1.9, 4.2, 11.6, 0.08, 0.08); fence.box(-5.8, 1.9, 0, 0.08, 0.08, 8.4); fence.box(5.8, 1.9, 0, 0.08, 0.08, 8.4)
    return gltf("electrical_conceptual", [(slab, [0.5, 0.52, 0.55, 1], dict(rough=0.95)), (stripe, [0.95, 0.78, 0.1, 1], dict(emit=[0.3, 0.24, 0.02])), (tx, [0.55, 0.62, 0.58, 1], dict(metal=0.4, rough=0.5)), (cab, [0.72, 0.74, 0.78, 1], dict(metal=0.5, rough=0.4)), (fence, [0.3, 0.32, 0.36, 1], dict(metal=0.6, rough=0.5))])
def bess():
    """Conceptual battery energy storage: three container-style enclosures on a slab. Massing only; capacity and safety design not implied."""
    slab, box, vent, door = Mesh(), Mesh(), Mesh(), Mesh()
    slab.box(0, 0.08, 0, 16, 0.16, 8)
    for i, x in enumerate((-5.2, 0, 5.2)):
        box.box(x, 1.4, 0, 4.6, 2.5, 2.4); vent.box(x, 2.45, 0, 4.0, 0.1, 1.8); door.box(x, 1.3, 1.22, 1.6, 2.0, 0.05)
    return gltf("bess_conceptual", [(slab, [0.5, 0.52, 0.55, 1], dict(rough=0.95)), (box, [0.9, 0.92, 0.94, 1], dict(metal=0.3, rough=0.5)), (vent, [0.35, 0.38, 0.42, 1], dict(metal=0.5, rough=0.5)), (door, [0.2, 0.55, 0.9, 1], dict(emit=[0.05, 0.2, 0.4]))])
def solar():
    """Conceptual solar canopy: flat array on four posts. Illustrative; generation not implied."""
    post, pan, grid = Mesh(), Mesh(), Mesh()
    for x in (-8, 8):
        for z in (-4.5, 4.5): post.box(x, 1.9, z, 0.3, 3.8, 0.3)
    pan.box(0, 3.95, 0, 18, 0.12, 11)
    for i in range(-8, 9, 2): grid.box(i, 4.03, 0, 0.06, 0.02, 10.8)
    for j in (-3.6, -1.8, 0, 1.8, 3.6): grid.box(0, 4.03, j, 17.8, 0.02, 0.06)
    return gltf("solar_canopy_conceptual", [(post, [0.75, 0.77, 0.8, 1], dict(metal=0.6, rough=0.4)), (pan, [0.1, 0.16, 0.32, 1], dict(metal=0.5, rough=0.25)), (grid, [0.7, 0.78, 0.9, 1], dict(metal=0.6, rough=0.4))])
MODELS = (("electrical_conceptual", electrical), ("bess_conceptual", bess), ("solar_canopy_conceptual", solar), ("vertiport_pad_illustrative", pad), ("evtol_illustrative", evtol), ("terminal_conceptual", terminal), ("charging_conceptual", charging), ("ground_access_conceptual", ground_access)) + tuple((f"site_context_p{k}", (lambda k=k: site_context(k))) for k in (1, 2, 3, 4)) + tuple((f"site_surface_p{k}", (lambda k=k: site_context(k, True))) for k in (1, 2, 3, 4))
if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n, f in MODELS: (OUT / (n + ".gltf")).write_text(json.dumps(f())); print("wrote", n)
