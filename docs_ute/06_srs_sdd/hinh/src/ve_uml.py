"""Vẽ sơ đồ lớp, ERD, trạng thái, use case từ các tệp .puml với đường nối vuông góc, không đè khối, ký pháp UML 2.5.

PlantUML vẫn là nguồn nội dung; tệp này chỉ thay phần dàn trang (ELK layered) và nét vẽ.
Sơ đồ hoạt động và tuần tự: PlantUML dàn trang, ở đây thêm nền trắng cho nhãn nằm trên đường nối.

Chạy:  ELKJS=<thư mục có node_modules/elkjs> python3 ve_uml.py [tên hình ...]
Cần: Pillow, Node, Java + ~/.plantuml/plantuml.jar (biến PLANTUML), Chrome headless (biến CHROME).
"""
import glob, json, math, os, re, struct, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor
from html import escape
from PIL import ImageFont

S = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(S)
CHROME = os.environ.get("CHROME") or next(iter(sorted(glob.glob(os.path.expanduser("~/Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")), reverse=True)), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
JAR = os.environ.get("PLANTUML") or os.path.expanduser("~/.plantuml/plantuml.jar")
FD = "/System/Library/Fonts/Supplemental/Arial"
INK, LINE, MUTED = "#0F172A", "#334155", "#475569"
MAU = {"UseCase": ("#FDEFDD", "#B8651B"), "Port": ("#F0E8FB", "#7446A8"), "Service": ("#E3EDFB", "#2B5CA8"), "Domain": ("#E4F5E9", "#2E7D4F"),
       "Adapter": ("#EEF2F6", "#64748B"), "enumeration": ("#FEF9DB", "#A16207"), "external": ("#EEF2F6", "#94A3B8"), "": ("#E3EDFB", "#2B5CA8")}
_f = {}


def tw(s, z, b=False, i=False):
    k = (b, i)
    if k not in _f: _f[k] = ImageFont.truetype(FD + {(0, 0): "", (1, 0): " Bold", (0, 1): " Italic", (1, 1): " Bold Italic"}[(int(b), int(i))] + ".ttf", 200)
    return _f[k].getlength(s) * z / 200


def text(x, y, s, z=11, b=False, i=False, a="start", c=INK):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{z}" text-anchor="{a}" fill="{c}"{" font-weight=\'700\'" if b else ""}{" font-style=\'italic\'" if i else ""} xml:space="preserve">{escape(s)}</text>'


def rect(x, y, w, h, fill="#fff", st=LINE, r=0, sw=1.1, dash=""):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" stroke="{st}" stroke-width="{sw}"{f" stroke-dasharray=\'{dash}\'" if dash else ""}/>'


def wrap(s, z, w, b=False, can=False):
    """Ngắt dòng; can: ngắt cân đối để không còn từ lẻ loi ở dòng cuối."""
    s = re.sub(r"(?<=[\d−+=≥≤<>]) (?=[\d]|s\\b|h\\b|phút|ngày|lộ)", "\u00a0", s)   # không tách số khỏi đơn vị
    if can:
        out = []
        for ln in s.split("\n"):
            n = len(wrap(ln, z, w, b)); k = w
            while k > 40 and len(wrap(ln, z, k - 4, b)) == n and max(tw(x, z, b) for x in wrap(ln, z, k - 4, b)) <= w: k -= 4
            out += wrap(ln, z, k, b)
        return out
    out = []
    for ln in s.split("\n"):
        cur = ""
        for t in ln.split(" "):
            if cur and tw(cur + " " + t, z, b) > w: out.append(cur); cur = t
            else: cur = (cur + " " + t) if cur else t
        out.append(cur)
    return out


# ---------------------------------------------------------------- đọc .puml
def doc(name):
    s = open(f"{S}/{name}.puml", encoding="utf8").read()
    s = re.sub(r"<style>.*?</style>", "", s, flags=re.S); s = re.sub(r"skinparam [^\n{]*\{.*?\n\}", "", s, flags=re.S)
    leg = [m.strip() for m in re.findall(r"legend[^\n]*\n(.*?)\nendlegend", s, re.S)]; s = re.sub(r"legend.*?endlegend", "", s, flags=re.S)
    leg = [re.sub(r"</?[bi]>|\*\*", "", re.sub(r"\s*\n\s*", "\n", x)) for x in leg]
    notes = [(a, d, re.sub(r"\n\s*", "\n", t.strip())) for d, a, t in re.findall(r"^note (\w+) of (\w+)\n(.*?)\nend note", s, re.S | re.M)]
    s = re.sub(r"^note (\w+) of (\w+)\n(.*?)\nend note", "", s, flags=re.S | re.M)
    notes += [(a, d, t.replace("\\n", "\n")) for d, a, t in re.findall(r"^note (\w+) of (\w+) : (.*)$", s, re.M)]
    s = re.sub(r"^note .*$", "", s, flags=re.M)
    ls = [l.strip() for l in s.split("\n") if l.strip() and not re.match(r"\s*('|@|!|skinparam|hide|set |left to|top to)", l)]
    return ls, notes, leg


# ---------------------------------------------------------------- khối
class Hop:
    """Khối phân ngăn: tên, ngăn thuộc tính, ngăn phương thức."""
    def __init__(self, ten, st, ngan, erd=False, z=10.5, mau=None):
        self.ten, self.st, self.erd, self.z = ten, st, erd, z
        self.ngan = [n for n in ngan if n]; self.lh = z * 1.45
        self.nhan = {"UseCase": "use case", "Port": "interface", "AggregateRoot": "aggregate root", "DomainService": "domain service", "ValueObject": "value object", "Service": "service", "Domain": "domain", "Adapter": "adapter", "external": "external", "": "" if erd else "class"}.get(st, st)
        if st == "external" and erd: self.nhan = ""
        self.nh = 36 if self.nhan else 24
        ws = [tw(ten, 11.5, True) + 40] + ([tw(f"«{self.nhan}»", 11, True) + 40] if self.nhan else [])
        ws += [tw(l, z) + (26 if erd else 16) for n in self.ngan for l in n]
        self.w = max(ws); self.h = self.nh + sum(len(n) * self.lh + 4 for n in self.ngan)

    def svg(self, x, y):
        ext = self.st == "external"; c = "#8a96a8" if ext else "#000"; dash = "4 3" if ext else ""
        dau_ = "#eef2f8" if self.st in ("enumeration", "Port", "external") else "#fff"
        o = [rect(x, y, self.w, self.h, "#fff", c, 0, 1, dash), rect(x, y, self.w, self.nh, dau_, c, 0, 1, dash)]
        o.append(f'<rect x="{x+3:.1f}" y="{y+3:.1f}" width="8" height="8" fill="#fff" stroke="#666" stroke-width=".7"/><path d="M{x+5:.1f},{y+7:.1f}h4" stroke="#333" stroke-width=".8"/>')
        m = x + self.w / 2
        if self.nhan: o += [text(m, y + 15, f"«{self.nhan}»", 11, True, a="middle"), text(m, y + 29, self.ten, 11.5, True, self.st == "Port", "middle")]
        else: o.append(text(m, y + 16, self.ten, 11.5, True, a="middle"))
        yy = y + self.nh
        for k, n in enumerate(self.ngan):
            if k: o.append(f'<path d="M{x:.1f},{yy:.1f}h{self.w:.1f}" stroke="{c}" stroke-width=".8"/>')
            yy += 2
            for l in n:
                yy += self.lh
                if self.erd:
                    key = "PK" if "«PK" in l else "FK" if "FK" in l else ""
                    s = l.replace("* ", "", 1); o.append(text(x + 17, yy - 4, s, self.z, key == "PK"))
                    if l.startswith("* "): o.append(f'<circle cx="{x+9:.1f}" cy="{yy-7.5:.1f}" r="2" fill="#000"/>')
                else: o.append(text(x + 8, yy - 4, l, self.z))
            yy += 2
        return "".join(o)


class Note:
    def __init__(self, t, w=190): self.ls = wrap(re.sub(r'(?<![.;:])\n(?!—)', ' ', t), 10, w, can=True); self.w = max(tw(l, 10) for l in self.ls) + 20; self.h = len(self.ls) * 13 + 10
    def svg(self, x, y):
        w, h = self.w, self.h
        return (f'<path d="M{x:.1f},{y:.1f}h{w-9:.1f}l9,9v{h-9:.1f}h{-w:.1f}z" fill="#FFFBEB" stroke="#B45309" stroke-width="1"/><path d="M{x+w-9:.1f},{y:.1f}v9h9" fill="none" stroke="#B45309" stroke-width="1"/>'
                + "".join(text(x + 8, y + 14.5 + 13 * i, l, 10) for i, l in enumerate(self.ls)))


class TT:
    """Trạng thái, trạng thái đầu, trạng thái cuối."""
    def __init__(self, t):
        self.t = t; self.w, self.h = (16, 16) if t in ("i", "f") else (max(84, tw(t, 11.5, True) + 26), 32)
    def svg(self, x, y):
        if self.t == "i": return f'<circle cx="{x+8:.1f}" cy="{y+8:.1f}" r="7.5" fill="{INK}"/>'
        if self.t == "f": return f'<circle cx="{x+8:.1f}" cy="{y+8:.1f}" r="7.5" fill="#fff" stroke="{INK}" stroke-width="1.3"/><circle cx="{x+8:.1f}" cy="{y+8:.1f}" r="4.4" fill="{INK}"/>'
        return rect(x, y, self.w, self.h, "#E3EDFB", "#2B5CA8", 9, 1.3) + text(x + self.w / 2, y + 20, self.t, 11.5, True, a="middle")


# ---------------------------------------------------------------- đầu mút đường nối (vẽ tại p, hướng từ q tới p)
def dau(kind, p, q, c=LINE):
    x, y = p; L = math.hypot(p[0] - q[0], p[1] - q[1]) or 1; ux, uy = (p[0] - q[0]) / L, (p[1] - q[1]) / L
    P = lambda a, b: f"{x-ux*a-uy*b:.1f},{y-uy*a+ux*b:.1f}"
    s = f'stroke="{c}" stroke-width="1.3"'
    if kind == "mo": return f'<path d="M{P(8,4)}L{P(0,0)}L{P(8,-4)}" fill="none" {s}/>'
    if kind == "dac": return f'<path d="M{P(8,3.6)}L{P(0,0)}L{P(8,-3.6)}z" fill="{c}"/>'
    if kind == "tam": return f'<path d="M{P(11,5.5)}L{P(0,0)}L{P(11,-5.5)}z" fill="#fff" {s}/>'
    if kind == "thoi_dac": return f'<path d="M{P(0,0)}L{P(7,4)}L{P(14,0)}L{P(7,-4)}z" fill="{c}" {s}/>'
    if kind == "thoi": return f'<path d="M{P(0,0)}L{P(7,4)}L{P(14,0)}L{P(7,-4)}z" fill="#fff" {s}/>'
    v = f'<path d="M{P(4,4.5)}L{P(4,-4.5)}" {s}/>'; v2 = f'<path d="M{P(8,4.5)}L{P(8,-4.5)}" {s}/>'
    o = lambda a: f'<circle cx="{x-ux*a:.1f}" cy="{y-uy*a:.1f}" r="3.2" fill="#fff" {s}/>'
    cr = f'<path d="M{P(0,5)}L{P(9,0)}L{P(0,-5)}" fill="none" {s}/>'
    return {"||": v + v2, "|o": v + o(10.5), "o{": cr + o(12.3), "|{": cr + f'<path d="M{P(11,4.5)}L{P(11,-4.5)}" {s}/>', None: ""}[kind]


def duong(pts, dash=False, c=LINE, r=0):
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(1, len(pts) - 1):
        a, b, e = pts[i - 1], pts[i], pts[i + 1]; l1, l2 = math.dist(a, b), math.dist(b, e); k = min(r, l1 / 2, l2 / 2)
        if not l1 or not l2: continue
        d += f"L{b[0]+(a[0]-b[0])*k/l1:.1f},{b[1]+(a[1]-b[1])*k/l1:.1f}Q{b[0]:.1f},{b[1]:.1f} {b[0]+(e[0]-b[0])*k/l2:.1f},{b[1]+(e[1]-b[1])*k/l2:.1f}"
    return f'<path d="{d}L{pts[-1][0]:.1f},{pts[-1][1]:.1f}" fill="none" stroke="{c}" stroke-width="1.25"{" stroke-dasharray=\'5 3.5\'" if dash else ""}/>'


def cat(pts, net):
    """Cắt đường tại điểm đầu tiên chạm vào mạng đã vẽ, để đoạn chung chỉ vẽ một lần."""
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        best = None
        for c, d in net:
            for t in [c, d, (c[0], a[1]) if abs(a[1] - b[1]) < .5 else (a[0], c[1])]:
                on = lambda p, u, v: min(u[0], v[0]) - .4 <= p[0] <= max(u[0], v[0]) + .4 and min(u[1], v[1]) - .4 <= p[1] <= max(u[1], v[1]) + .4
                if on(t, a, b) and on(t, c, d) and (best is None or math.dist(a, t) < math.dist(a, best)): best = t
        if best and (i or math.dist(a, best) > .5): return pts[: i + 1] + [best]
    return pts


# ---------------------------------------------------------------- đồ thị chung
class DoThi:
    def __init__(self, name, opt=None):
        self.name, self.n, self.nhom, self.e, self.leg = name, {}, {}, [], []; self.opt = opt or {}; self.cha = {}; self.tu = []

    def canh(self, a, b, dash=False, da=None, db=None, nhan="", gop=None, z=10, dao=False, c=LINE, w=170, uu=0):
        """a→b theo thứ tự dàn trang; dao: đảo chiều dàn trang nhưng giữ đầu mút. gop: 'b' gộp thân tại b, 'a' gộp tại a."""
        if dao: a, b, da, db = b, a, db, da; gop = {"a": "b", "b": "a"}.get(gop)
        self.e.append(dict(a=a, b=b, dash=dash, da=da, db=db, nhan=wrap(nhan, z, w, can=True) if nhan else [], gop=gop, z=z, c=c, uu=uu))

    def elk(self):
        o = {"elk.algorithm": "layered", "elk.direction": "RIGHT", "elk.edgeRouting": "ORTHOGONAL", "elk.hierarchyHandling": "INCLUDE_CHILDREN", "elk.spacing.nodeNode": "16", "elk.layered.spacing.nodeNodeBetweenLayers": "34",
             "elk.spacing.edgeEdge": "9", "elk.spacing.edgeNode": "12", "elk.layered.spacing.edgeEdgeBetweenLayers": "9", "elk.layered.spacing.edgeNodeBetweenLayers": "17", "elk.layered.thoroughness": "80", "elk.json.shapeCoords": "ROOT", "elk.json.edgeCoords": "ROOT",
             "elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX", "elk.layered.nodePlacement.favorStraightEdges": "true", "elk.edgeLabels.inline": "true", "elk.spacing.edgeLabel": "3", "elk.padding": "[top=4,left=4,bottom=4,right=4]", "elk.separateConnectedComponents": "false", "elk.spacing.nodeSelfLoop": "18", "elk.randomSeed": "7"}
        o.update({"elk." + k: str(v) for k, v in self.opt.get("elk", {}).items()})
        ports = {}; ph = self.opt.get("phan", {}); ed = []
        def port(n, k): ports.setdefault(n, {})[k] = 1; return k
        for i, e in enumerate(self.e):
            tag = f"{e['da']}{e['db']}{e['dash']}"
            pa = port(e["a"], f"{e['a']}.s.{tag}" if e["gop"] == "a" else f"{e['a']}.s{i}"); pb = port(e["b"], f"{e['b']}.t.{tag}" if e["gop"] == "b" else f"{e['b']}.t{i}")
            x = {"id": f"e{i}", "sources": [pa], "targets": [pb]}
            if e["uu"]: x["layoutOptions"] = {"elk.layered.priority.straightness": str(e["uu"])}
            if e["nhan"]: x["labels"] = [{"text": "x", "width": max(tw(l, e["z"]) for l in e["nhan"]) + 8, "height": len(e["nhan"]) * e["z"] * 1.25 + 4}]
            ed.append(x)
        def node(k):
            v = self.n[k]; r = {"id": k, "width": v.w, "height": v.h, "ports": [{"id": p, "width": 0, "height": 0} for p in ports.get(k, {})], "layoutOptions": {"elk.portConstraints": "FREE", "elk.spacing.portPort": "11"}}
            if k in ph: r["layoutOptions"]["elk.partitioning.partition"] = str(ph[k])
            return r
        ch = []
        for g, t in self.nhom.items():
            r = {"id": g, "children": [node(k) for k in self.n if self.cha.get(k) == g], "ports": [{"id": p, "width": 0, "height": 0} for p in ports.get(g, {})], "layoutOptions": {"elk.padding": "[top=32,left=14,bottom=14,right=14]", **{"elk." + k: str(v) for k, v in self.opt.get("elk", {}).items() if k != "aspectRatio"}}}
            if g in ph: r["layoutOptions"]["elk.partitioning.partition"] = str(ph[g])
            ch.append(r)
        ch += [node(k) for k in self.n if k not in self.cha]
        tt = self.opt.get("thu_tu") or self.tu
        if tt: ch.sort(key=lambda c: tt.index(c["id"]) if c["id"] in tt else 99); [c.get("children", []).sort(key=lambda c: tt.index(c["id"]) if c["id"] in tt else 99) for c in ch]; o["elk.layered.considerModelOrder.strategy"] = self.opt.get("mo", "NODES_AND_EDGES")
        if ph: o["elk.partitioning.activate"] = "true"
        return {"id": "root", "layoutOptions": o, "children": ch, "edges": ed}

    def svg(self, g):
        o, top = [], []; pos = {}; mang = {}
        def di(c):
            pos[c["id"]] = c
            if c["id"] in self.nhom:
                x, y, w, h = c["x"], c["y"], c["width"], c["height"]; t = self.nhom[c["id"]]
                if self.opt.get("composite"):
                    o.append(rect(x, y, w, h, "#F5F9FF", "#2B5CA8", 10, 1.3) + f'<path d="M{x:.1f},{y+21:.1f}h{w:.1f}" stroke="#2B5CA8"/>' + text(x + w / 2, y + 15, t, 11.5, True, a="middle"))
                else:  # vùng kiểu draw.io
                    o.append(rect(x, y, w, h, "#f6f8fb", "#8a96a8", 10, 1) + text(x + 12, y + 20, t, 13.5, True, c="#2b3442"))
            for k in c.get("children", []): di(k)
        for c in g["children"]: di(c)
        ds = {e["id"]: e for e in self._edges(g)}
        for i, e in enumerate(self.e):
            r = ds[f"e{i}"]; s = r["sections"][0]; pts = [(p["x"], p["y"]) for p in [s["startPoint"], *s.get("bendPoints", []), s["endPoint"]]]
            pts = [p for j, p in enumerate(pts) if j == 0 or math.dist(p, pts[j - 1]) > .3]
            ve = pts
            if e["gop"]:
                net = mang.setdefault((e["gop"], e[e["gop"]], e["da"], e["db"], e["dash"]), []); q = pts if e["gop"] == "b" else pts[::-1]; ve = cat(q, net); net += list(zip(ve, ve[1:])); ve = ve if e["gop"] == "b" else ve[::-1]
            o.append(duong(ve, e["dash"], e["c"], 5 if self.opt.get("composite") else 0))
            for so, p, q in ((e.get("ma"), pts[0], pts[1]), (e.get("mb"), pts[-1], pts[-2])):
                if so:
                    L = math.dist(p, q) or 1; ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L; X, Y = p[0] + ux * 22, p[1] + uy * 22
                    top.append(text(X + (5 if abs(uy) > .5 else 0), Y - (5 if abs(ux) > .5 else -4), so, 10, a="start" if abs(uy) > .5 else "middle"))
            top.append(dau(e["da"], pts[0], pts[1], e["c"]) + dau(e["db"], pts[-1], pts[-2], e["c"]))
            for l in r.get("labels", []):
                top.append(f'<rect x="{l["x"]:.1f}" y="{l["y"]:.1f}" width="{l["width"]:.1f}" height="{l["height"]:.1f}" fill="{self._nen(l, pos)}"/>' + "".join(text(l["x"] + l["width"] / 2, l["y"] + e["z"] * (1.05 + 1.25 * j) + 1, t, e["z"], a="middle") for j, t in enumerate(e["nhan"])))
        for k, v in self.n.items(): top.append(v.svg(pos[k]["x"], pos[k]["y"]))
        return "".join(o + top), g["width"], g["height"]

    def _nen(self, l, pos):
        if self.opt.get("composite"):
            for g in self.nhom:
                c = pos[g]
                if c["x"] <= l["x"] and c["y"] <= l["y"] and l["x"] + l["width"] <= c["x"] + c["width"] and l["y"] + l["height"] <= c["y"] + c["height"]: return "#F5F9FF"
        return "#fff"

    def _edges(self, g):
        r = list(g.get("edges", []))
        for c in g.get("children", []): r += self._edges(c)
        return r


# ---------------------------------------------------------------- từng loại
def lop(name, opt):
    """Sơ đồ lớp. Tên có đuôi -1 chỉ vẽ quan hệ với port, -2 vẽ các quan hệ còn lại; mỗi quan hệ xuất hiện đúng một lần."""
    m0 = re.fullmatch(r"(.+)-([12])", name); ls, notes, leg = doc(m0[1] if m0 else name); d = DoThi(name, opt); g = None; cur = None; kind = {}
    for l in ls:
        if m := re.match(r'package "(.*)" \{', l): g = m[1]; d.nhom[g] = g
        elif m := re.match(r"(?:class|interface|enum) (\w+) <<(\w+)>> \{", l): cur = (m[1], m[2], [], [])
        elif l == "}":
            if cur:
                d.n[cur[0]] = Hop(cur[0], cur[1], [cur[2], cur[3]]); d.cha[cur[0]] = g; kind[cur[0]] = cur[1]; cur = None
            else: g = None
        elif cur: (cur[3] if l.startswith(("+", "{method}")) else cur[2]).append(l.replace("{method} ", ""))
        elif m := re.match(r'(\w+) (\S+) (\w+)(?: : (.*))?$', l):
            a, r, b, t = m[1], m[2], m[3], m[4] or ""; dao = r in ("..|>", "--|>") and opt.get("dao", True) or (a, b) in opt.get("dao_canh", ())
            if r in ("..|>", "--|>"): d.canh(a, b, r[0] == ".", None, "tam", t, "b", dao=dao)
            elif r == "o--": d.canh(a, b, False, "thoi", "mo", t)
            else: d.canh(a, b, r == "..>", None, "mo", t, "b", dao=dao)
    if m0:
        cg = lambda x: kind.get(x) == "Port"; le = {x for x in d.n if not any(x in (e["a"], e["b"]) for e in d.e) and cg(x) == (m0[2] == "1")}   # lớp không có quan hệ
        d.e = [e for e in d.e if (cg(e["a"]) or cg(e["b"])) == (m0[2] == "1")]
        giu = {x for e in d.e for x in (e["a"], e["b"])} | le; d.n = {k: v for k, v in d.n.items() if k in giu}; d.cha = {k: v for k, v in d.cha.items() if k in giu}
        d.nhom = {k: v for k, v in d.nhom.items() if k in d.cha.values()}; notes = [t for t in notes if t[0] in giu]
    d.leg = []; return d


def erd(name, opt):
    ls, notes, leg = doc(opt.get("nguon", name)); d = DoThi(name, opt); cur = None; chi, gon = opt.get("chi"), opt.get("gon", ())
    for l in ls:
        if m := re.match(r'entity (?:"(.*?)" as )?(\w+)(?: <<(\w+)>>)?(?: (#\w+))? \{', l): cur = (m[2], m[1] or m[2], m[3] or "", [[]], m[4])
        elif l == "}" and (chi and cur[0] not in chi): cur = None
        elif l == "}" and cur[0] in gon: d.n[cur[0]] = Hop(cur[1], "external", cur[3][:1], erd=True, z=opt.get("z", 10)); cur = None
        elif l == "}": d.n[cur[0]] = Hop(cur[1], cur[2], cur[3], erd=True, z=opt.get("z", 10)); cur = None
        elif cur is not None:
            if l == "--": cur[3].append([])
            elif l.startswith(".."): cur[3].append(["UK (" + l.strip(". ").replace("UK: ", "") + ")"])
            else: cur[3][-1].append(l.replace("<<", "«").replace(">>", "»").replace("**", ""))
        elif "hidden" in l: pass
        elif m := re.match(r'(\w+) ([|}o{]{2})(--|\.\.|-\w+-)([|}o{]{2}) (\w+)(?: : "(.*)")?$', l):
            a, x, k, y, b, t = m.groups(); x = {"}o": "o{", "o|": "|o", "}|": "|{"}.get(x, x); y = {"o|": "|o"}.get(y, y); t = re.sub(r"\s*\\n\s*", "\n", t or "").strip()
            if "{" in x and "{" not in y or (x, y) == ("|o", "||"): a, b, x, y = b, a, y, x   # luôn dàn cha → con
            if chi and not {a, b} <= set(chi): continue
            d.canh(a, b, k == "..", x, y, t, None if t else "a", dao=(b in opt.get("trai", ()) or (a, b) in opt.get("dao_canh", ())), w=230)
        else: print("  ERD bỏ qua:", name, l)
    d.leg = []; return d


def tt(name, opt):
    ls, notes, leg = doc(name); d = DoThi(name, {"composite": True, **opt}); g = None; k = 0
    def nut(t, dau_, g):
        key = f"{g or ''}:{'i' if dau_ else 'f'}" if t == "[*]" else t
        if t == "[*]" and key not in d.n: d.n[key] = TT("i" if dau_ else "f")
        elif key not in d.n and key not in d.nhom: d.n[key] = TT(t)
        if g and key not in d.cha: d.cha[key] = g
        for q in (g, key):
            if q and q not in d.tu: d.tu.append(q)
        return key
    for l in ls:   # khai báo trạng thái ghép trước
        if m := re.match(r'state (?:"(.*)" as )?(\w+) \{', l): d.nhom[m[2]] = m[1] or m[2]
    for l in ls:
        if m := re.match(r'state (?:"(.*)" as )?(\w+) \{', l): g = m[2]
        elif l == "}": g = None
        elif m := re.match(r"(\S+) --> (\S+)(?: : (.*))?$", l):
            a, b = nut(m[1], True, g), nut(m[2], False, g)
            d.canh(a, b, False, None, "mo", (m[3] or "").replace("\\n", "\n"), "b" if m[2] == "[*]" and not m[3] else None, w=opt.get("w", 165), dao=(m[1], m[2]) in opt.get("dao_canh", ()), uu=opt.get("uu", {}).get((m[1], m[2]), 0))
        else: print("  TT bỏ qua:", name, l)
    if opt.get("note_chan"): leg = leg + [n[2] for n in notes]
    else:
        for i, (a, _, t) in enumerate(notes): d.n[f"note{i}"] = Note(t, 210); d.canh(a, f"note{i}", True, c="#B45309")
    d.leg = leg; return d


class UC:
    """Use case: tác nhân, elip, nét thẳng; tọa độ cột đặt tay trong bo_cuc, đường nối đi từ mép elip nên không cắt elip kề."""
    A, B = 104, 24

    def __init__(self, name, bc):
        self.o, self.top, self.p, self.bc, self.name = [], [], {}, bc, name; ls, _, self.leg = doc(name); self.t = {}; self.sub = None
        for l in ls:
            if m := re.match(r'(actor|usecase|rectangle) "(.*?)" as (\w+)(?: <<(\w+)>>)?', l): self.t[m[3]] = (m[1], m[2].replace("\\n", "\n"), m[4])
            elif m := re.match(r'rectangle "(.*)" \{', l): self.sub = m[1]
        self.r = [m.groups() for l in ls if "hidden" not in l and (m := re.match(r"(\w+) (\S+) (\w+)(?: : <<(\w+)>>)?$", l))]

    def cao(self, k):
        t = self.t[k][1].split("\n"); return 36 if "--" in t else max(23, 9 + 7.2 * len(t))

    def bien(self, k, q):
        """Điểm bám của khối k nhìn về điểm q."""
        x, y = self.p[k]; loai = self.t[k][0]; phai = q[0] > x
        if loai == "usecase":
            if abs(q[0] - x) < 30: return (x, y + math.copysign(self.cao(k), q[1] - y))
            return (x + (self.A if phai else -self.A), y)
        if loai == "actor": return (x + (26 if phai else -26), y)
        w, h = self.hop(k); dx, dy = q[0] - x, q[1] - y; f = min(w / 2 / abs(dx) if dx else 9e9, h / 2 / abs(dy) if dy else 9e9); return (x + dx * f, y + dy * f)

    def hop(self, k): t = self.t[k][1].split("\n"); return max(tw(l, 11.5, True) for l in t) + 24, 24 + 14.5 * len(t)

    def ve(self):
        bc = self.bc; self.p = bc["p"]; us = [k for k in self.p if self.t[k][0] == "usecase"]
        thieu = set(self.t) - set(self.p); assert not thieu, (self.name, thieu)
        x0 = min(self.p[k][0] for k in us) - self.A - 22; x1 = max(self.p[k][0] for k in us) + self.A + 22; y0 = min(self.p[k][1] - self.cao(k) for k in us) - 36; y1 = max(self.p[k][1] + self.cao(k) for k in us) + 16
        o = [rect(x0, y0, x1 - x0, y1 - y0, "#FBFCFE", LINE, 0, 1.3), text((x0 + x1) / 2, y0 + 19, self.sub, 12.5, True, a="middle")]; top = []
        for a, r, b, st in self.r:
            pa, pb = self.p[a], self.p[b]
            if "|>" in r:   # tổng quát hóa giữa tác nhân
                if abs(pa[0] - pb[0]) < 5: s = 1 if pb[1] > pa[1] else -1; u, v = (pa[0], pa[1] + (54 if s > 0 else -34)), (pb[0], pb[1] + (-46 if s > 0 else 56))
                else: u, v = self.bien(a, pb), self.bien(b, pa); d = 1 if pa[1] < pb[1] else -1; v = (pb[0] + 26 * (1 if pa[0] > pb[0] else -1), pb[1] - 12 * d)
                o.append(duong([u, v])); top.append(dau("tam", v, u)); continue
            u, v = self.bien(a, pb), self.bien(b, pa)
            if st:
                o.append(duong([u, v], True)); top.append(dau("mo", v, u)); f = bc.get("f", {}).get((a, b), .5); m = (u[0] + (v[0] - u[0]) * f, u[1] + (v[1] - u[1]) * f); t = f"«{st}»"; w = tw(t, 10) + 6
                top.append(f'<rect x="{m[0]-w/2:.1f}" y="{m[1]-7:.1f}" width="{w:.1f}" height="14" fill="#FBFCFE"/>' + text(m[0], m[1] + 3.5, t, 10, a="middle"))
            elif (a, b) in bc.get("goc", ()): h = self.hop(b)[1] / 2; o.append(duong([u, (pb[0], u[1]), (pb[0], pb[1] + math.copysign(h, u[1] - pb[1]))]))
            else: o.append(duong([u, v]))
        for k, (x, y) in self.p.items():
            loai, t, st = self.t[k]; ls = t.split("\n")
            if loai == "actor":
                top.append(f'<g fill="none" stroke="{INK}" stroke-width="1.5"><circle cx="{x}" cy="{y-20}" r="7.5" fill="#fff"/><path d="M{x},{y-12.5}V{y+7}M{x-14},{y-5}H{x+14}M{x},{y+7}L{x-11},{y+22}M{x},{y+7}L{x+11},{y+22}"/></g>')
                yy = y + 36
                for l in ls: top.append(text(x, yy, l, 11.5, True, st == "abstract", "middle")); yy += 14
                if st: top.append(text(x, y - 33, f"«{st}»", 9.5, a="middle", c=MUTED))
            elif loai == "usecase":
                h = self.cao(k); sub = st == "subfunction"
                top.append(f'<ellipse cx="{x}" cy="{y}" rx="{self.A}" ry="{h}" fill="{"#EEF2F6" if sub else "#E3EDFB"}" stroke="{"#64748B" if sub else "#2B5CA8"}" stroke-width="1.3"/>')
                if "--" in ls:   # ngăn extension points
                    i = ls.index("--"); q = self.A * math.sqrt(1 - (5 / h) ** 2); top.append(f'<path d="M{x-q:.1f},{y-2}H{x+q:.1f}" stroke="#2B5CA8"/>')
                    for j, l in enumerate(ls[:i]): top.append(text(x, y - 19 + 13 * j, l, 10.5 if j else 10, j == 0, a="middle"))
                    for j, l in enumerate(ls[i + 1:]): top.append(text(x, y + 11 + 12 * j, l, 9.5, j == 0, a="middle"))
                else:
                    ls = ([f"«{st}»"] if sub else []) + ls; b0 = y - 6.6 * len(ls) + 10.2
                    for j, l in enumerate(ls): top.append(text(x, b0 + 13.2 * j, l, 10.5, "UC-" in l and "(" not in l, a="middle", c=MUTED if "«" in l else INK))
            else:
                w, h = self.hop(k); top.append(rect(x - w / 2, y - h / 2, w, h, "#EEF2F6", "#64748B", 0, 1.3) + text(x, y - h / 2 + 14, "«system»", 9.5, a="middle", c=MUTED))
                for j, l in enumerate(ls): top.append(text(x, y - h / 2 + 29 + 14 * j, l, 11.5, True, a="middle"))
        X = max([x1] + [self.p[k][0] + self.hop(k)[0] / 2 for k in self.p if self.t[k][0] == "rectangle"]) + 4; return "".join(o + top), X, max(y1, max(self.p[k][1] + 62 for k in self.p if self.t[k][0] == "actor"))


def uc(name): u = UC(name, OPT[name]); b, w, h = u.ve(); return xuat(name, b, w, h, u.leg)


OPT = {}
HAI = ()   # sơ đồ lớp vẽ thành hai góc nhìn: với port và với miền/service
TACH = {"erd-01-account": ["erd-01a-account-ho-so", "erd-01b-account-han-ngach"], "erd-02-planning": ["erd-02a-planning-muc-tieu", "erd-02b-planning-lich"]}   # ERD lớn tách hai hình cho chữ đọc được
exec(open(f"{S}/ve_uml_bo_cuc.py", encoding="utf8").read()) if os.path.exists(f"{S}/ve_uml_bo_cuc.py") else None


# ---------------------------------------------------------------- xuất
def chan(leg, w):
    o, y = [], 0
    for t in leg:
        t = t.replace("* = NOT NULL", "● = NOT NULL")
        for l in wrap(t, 10, w - 8): y += 13.5; o.append((y, l))
    return o


def xuat(name, body, w, h, leg=(), scale=3):
    w = max(w, 300); c = chan(leg, w)
    if c: body += "".join(text(4, h + 10 + y, l, 10, i=False, c=MUTED) for y, l in c); h += 14 + c[-1][0] + 4
    w, h = math.ceil(w + 2), math.ceil(h + 2)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Arial, Helvetica, sans-serif"><rect width="100%" height="100%" fill="#fff"/>{body}</svg>'
    chup(name, svg, w, h, scale); return w, h


def chup(name, svg, w, h, scale):
    with tempfile.TemporaryDirectory() as t:
        open(t + "/a.html", "w", encoding="utf8").write(f"<!doctype html><meta charset=utf8><style>body{{margin:0}}svg{{display:block}}</style>{svg}")
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={t}/p", f"--force-device-scale-factor={scale}", f"--window-size={w},{h}", f"--screenshot={t}/a.png", f"file://{t}/a.html"], check=True, capture_output=True, timeout=120)
        b = open(t + "/a.png", "rb").read()
    ppm = round(96 * scale / 0.0254); ch = b"pHYs" + struct.pack(">IIB", ppm, ppm, 1)   # ghi DPI để khuôn tài liệu biết cỡ thật
    open(f"{OUT}/{name}.png", "wb").write(b[:33] + struct.pack(">I", 9) + ch + struct.pack(">I", zlib.crc32(ch)) + b[33:])


def plantuml(ten):
    """PlantUML → SVG → co khoảng trống → thêm nền cho nhãn đè đường → PNG."""
    with tempfile.TemporaryDirectory() as t:
        open(t + "/_style.iuml", "w").write(open(S + "/_style.iuml").read()); ban = {}
        phan = [p for n in ten for p in cat_phan(n, open(f"{S}/{n}.puml", encoding="utf8").read())]; ten = [n for n, _ in phan]
        for n, s in phan:
            z, ws = next(v for k, v in PL.items() if n.startswith(k)); ban[n] = ws
            s = re.sub(r"\nskinparam (defaultFontSize|activityFontSize|arrowFontSize|wrapWidth|dpi) [^\n]*", "", s)
            s = "\n".join(l if re.match(r"(actor|boundary|control|participant|queue|database) ", l) else l.replace("\\n", " ") for l in s.split("\n"))   # để PlantUML tự ngắt đều
            for w in ws:
                kieu = f"!include _style.iuml\nskinparam dpi 96\nskinparam defaultFontName Arial\nskinparam defaultFontSize {z}\nskinparam activityFontSize {z}\nskinparam activityDiamondFontSize {z}\nskinparam arrowFontSize {z}\nskinparam noteFontSize {z-1}\nskinparam swimlaneTitleFontSize {z+1}\nskinparam wrapWidth {w}\nskinparam sequenceGroupBodyBackgroundColor #FFFFFF"
                open(f"{t}/{n}.{w}.puml", "w").write(re.sub(r"@startuml[^\n]*", "@startuml", s).replace("!include _style.iuml", kieu, 1))
        subprocess.run(["java", "-Djava.awt.headless=true", "-jar", JAR, "-tsvg", "-nbthread", "auto", "-charset", "UTF-8", *[f"{t}/{n}.{w}.puml" for n in ten for w in ban[n]]], check=True)
        bo = {n: "fork" for n, s in phan if re.search(r"end fork\s*(@enduml|$)", s)}
        def f(n):
            best = None
            for w in ban[n]:
                g = open(f"{t}/{n}.{w}.svg", encoding="utf8").read()
                if "fork" in bo.get(n, ""): i = max(re.finditer(r'<rect\b[^>]*height="6"[^>]*>', g), key=lambda m: float(re.search(r'\sy="([\d.]+)', m[0])[1])); g = g[:i.start()] + g[i.end():]   # mọi nhánh đều đã kết thúc nên không có thanh join
                g = co(co(g, 1, 11 if n.startswith("act") else 7), 0, 12); W, H = kt(g)
                k = min(601 / W, 780 / H, 1) if n.startswith("act") else max(min(601 / W, 750 / H, 1), min(922 / W, 470 / H, 1))
                if best is None or k > best[0] + .005: best = (k, g, W, H)
            k, g, W, H = best; chup(n, nen_chu(g), math.ceil(W), math.ceil(H), 3); return n, W, H, k
        with ThreadPoolExecutor(6) as ex:
            for n, w, h, k in ex.map(f, ten): print(f"{n}: {w:.0f}x{h:.0f} tỉ lệ in {k:.2f}")


def cat_phan(n, s):
    """Cắt một .puml theo CAT thành [(tên-1, puml), …]; nội dung giữ nguyên, chỉ thêm connector hoặc số thứ tự tiếp theo."""
    if n not in CAT: return [(n, s)]
    L = [l for l in s.split("\n") if not l.startswith(("@startuml", "@enduml", "!include"))]; tt = n.startswith("tt-")
    dau = [l for l in L if re.match(r"(hide|skinparam)\b", l)]; vai = [l for l in L if tt and re.match(r"(actor|boundary|control|participant|queue|database) ", l)]
    L = [l for l in L if l not in dau and l not in vai and l != "autonumber"]; cat = [0]
    for m in CAT[n]:
        if isinstance(m, tuple): i = L.index(m[0]); L[i:i + 1] = ["end", m[1]]; cat.append(i + 1); continue
        c = [i for i, l in enumerate(L) if l.startswith(m)]; assert len(c) == 1, (n, m, c); cat.append(c[0])
    o, stt, cu, bat = [], 1, None, []
    lan = list(dict.fromkeys(l.strip() for l in L if re.match(r"\s*\|.*\|$", l)))
    for i, (a, b) in enumerate(zip(cat, cat[1:] + [len(L)])):
        P = L[a:b]
        if tt:
            t = "\n".join(P); v = [x for x in vai if re.search(rf"\b{x.split(' as ')[-1].strip()}\b", "\n".join([re.sub(r"(?<=\S) ?:.*", "", l) for l in P] + bat))]
            Q = v + [f"autonumber {stt}"] + [f"activate {x}" for x in bat] + P
            for l in P:
                q = l.split()
                if q and q[0] == "activate": bat.append(q[1])
                if q and q[0] == "deactivate": bat.reverse(); bat.remove(q[1]); bat.reverse()
            stt += sum(bool(re.match(r"\s*\w+ -{1,2}>{1,2} \w+ ?:", l)) for l in P)
        else:
            while P and re.match(r"\s*\|.*\|$", P[-1]): P = P[:-1]   # đổi làn ngay trước mốc thuộc về phần sau
            dung = {l.strip() for l in P if re.match(r"\s*\|.*\|$", l)} | ({cu} if cu else set())
            Q = [x for x in lan if x in dung] + ([cu, f"({chr(64 + i)})"] if i else []) + P + ([f"({chr(65 + i)})", "detach"] if b < len(L) else [])
            for l in L[a:b]:
                if re.match(r"\s*\|.*\|$", l): cu = l.strip()
        o.append((f"{n}-{i + 1}", "\n".join(["@startuml", "!include _style.iuml", *dau, *Q, "@enduml"])))
    if os.path.exists(f"{OUT}/{n}.png"): os.remove(f"{OUT}/{n}.png")   # hình một mảnh cũ đã được thay
    return o


def kt(g): return tuple(float(x) for x in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', g).groups())


def co(g, truc, ho):
    """Co các dải trống theo một trục (0: ngang, 1: dọc) về tối đa `ho` px. Khối, chữ, đầu mũi tên giữ nguyên kích thước."""
    g = re.sub(r"<\?.*?\?>|<!DOCTYPE[^>]*>|<defs/>", "", g, flags=re.S); U = "xy"[truc]; L = ("width", "height")[truc]; ban = []
    at = lambda e, k, d="0": (re.search(rf'\s{k}="([^"]*)"', e) or [0, d])[1]
    the = re.compile(r"<(rect|polygon|path|ellipse|line|text)\b[^>]*>")
    def diem(d):   # các vị trí tọa độ tuyệt đối trong path: (chỉ số số thứ mấy là trục đang xét)
        out, cmd, i = [], "", 0
        for m in re.finditer(r"[A-Za-z]|-?\d+\.?\d*(?:e-?\d+)?", d):
            if m[0].isalpha() and "e" != m[0]: cmd, i = m[0], 0; continue
            if cmd == "A": q = i % 7; ok = q == 5 + truc
            else: ok = i % 2 == truc
            if ok: out.append((m.start(), m.end(), float(m[0])))
            i += 1
        return out
    for m in the.finditer(g):
        e, k = m[0], m[1]
        if k == "rect": u, v = float(at(e, U)), float(at(e, U)) + float(at(e, L)); lon = v - u > (90 if truc else 260) or at(e, "fill", "none") == "none"; ban += [(u - 3, u + 3), (v - 3, v + 3)] if lon else [(u, v)]
        elif k == "ellipse": c, r = float(at(e, "c" + U)), float(at(e, "r" + U)); ban.append((c - r, c + r))
        elif k == "line":
            u, v = sorted((float(at(e, U + "1")), float(at(e, U + "2")))); ban += [(u, v)] if v - u < 1 else [(u, u), (v, v)]
        elif k == "text":
            z = float(at(e, "font-size", "12")); ban.append((float(at(e, "x")), float(at(e, "x")) + float(at(e, "textLength"))) if truc == 0 else (float(at(e, "y")) - z, float(at(e, "y")) + z * .3))
        else:
            v = [p[2] for p in diem(at(e, "points") if k == "polygon" else at(e, "d"))]
            if v: u, w = min(v), max(v); ban += [(u - 3, u + 3), (w - 3, w + 3)] if w - u > (90 if truc else 260) else [(u, w)]
    ban.sort(); gop = [list(ban[0])]
    for u, v in ban[1:]:
        if u <= gop[-1][1]: gop[-1][1] = max(gop[-1][1], v)
        else: gop.append([u, v])
    y = max(gop[0][0], 4); moc = [(gop[0][0], y)]
    for i, (u, v) in enumerate(gop):
        if i: y += min(u - gop[i - 1][1], ho); moc.append((u, y))
        y += v - u; moc.append((v, y))
    def F(p):
        if p <= moc[0][0]: return p - moc[0][0] + moc[0][1]
        for (a, b), (c, d) in zip(moc, moc[1:]):
            if p <= c: return b + (p - a) * ((d - b) / (c - a) if c > a else 0)
        return p - moc[-1][0] + moc[-1][1]
    def sua(m):
        e, k = m[0], m[1]; dat = lambda e, a, v: re.sub(rf'(\s{a}=")[^"]*"', lambda q: f'{q[1]}{v:.2f}"', e, count=1)
        if k == "rect": u, h = float(at(e, U)), float(at(e, L)); return dat(dat(e, U, F(u)), L, F(u + h) - F(u))
        if k == "ellipse": return dat(e, "c" + U, F(float(at(e, "c" + U))))
        if k == "line": return dat(dat(e, U + "1", F(float(at(e, U + "1")))), U + "2", F(float(at(e, U + "2"))))
        if k == "text": return dat(e, U, F(float(at(e, U))))
        a = "points" if k == "polygon" else "d"; d = at(e, a)
        for i, j, v in reversed(diem(d)): d = d[:i] + f"{F(v):.2f}" + d[j:]
        return re.sub(rf'(\s{a}=")[^"]*"', lambda q: f'{q[1]}{d}"', e, count=1)
    W, H = kt(g); n = [W, H]; n[truc] = moc[-1][1] + 6; g = the.sub(sua, g)
    return re.sub(r"<svg\b[^>]*>", f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{n[0]:.0f}" height="{n[1]:.0f}" viewBox="0 0 {n[0]:.0f} {n[1]:.0f}" style="background:#fff">', g, count=1)


def nen_chu(g):
    """Nhãn không nằm trong hình tô màu được đưa lên trên cùng, kèm nền trắng, để đường nối không gạch qua chữ."""
    g = re.sub(r"<\?.*?\?>|<!DOCTYPE[^>]*>", "", g, flags=re.S); hop = []
    at = lambda e, k, d="0": (re.search(rf'\b{k}="([^"]*)"', e) or [0, d])[1]
    for m in re.finditer(r"<(rect|polygon|path|ellipse)\b[^>]*>", g):
        e = m[0]; fill = at(e, "fill", "none")
        if fill.lower() in ("none", "#ffffff", "#fff") or fill.lower().endswith("00") and len(fill) == 9: continue
        if m[1] == "rect": x, y, w, h = (float(at(e, k)) for k in ("x", "y", "width", "height")); b = (x, y, x + w, y + h)
        else:
            v = [float(q) for q in re.findall(r"-?\d+\.?\d*", re.sub(r"A[^A-Z]*?(-?[\d.]+,-?[\d.]+)(?=\s|$|[A-Z])", r"L\1", at(e, "points", "") or at(e, "d", "")))]
            if len(v) < 6: continue
            b = (min(v[::2]), min(v[1::2]), max(v[::2]), max(v[1::2]))
        if b[2] - b[0] > 16: hop.append(b)
    cuoi, nen, bv = [], [], [None]
    def f(m):
        e = m[0]; x, y, w, z = float(at(e, "x")), float(at(e, "y")), float(at(e, "textLength")), float(at(e, "font-size", "12")); cx, cy = x + w / 2, y - z * .35
        ch = re.sub("<[^>]*>", "", e); vong = ch.startswith("[") or bv[0] == y; bv[0] = y if vong and not ch.rstrip().endswith("]") else None
        if not vong and any(a <= cx <= c and b <= cy <= d for a, b, c, d in hop): return e
        nen.append(f'<rect x="{x-1.5:.1f}" y="{y-z*.86:.1f}" width="{w+3:.1f}" height="{z*1.08:.1f}" fill="#fff"/>'); cuoi.append(e); return ""
    g = re.sub(r"<text\b.*?</text>", f, g, flags=re.S)
    return re.sub(r"</g>\s*</svg>\s*$", lambda _: "".join(nen + cuoi) + "</g></svg>", g.strip())


def main():
    ten = sys.argv[1:] or [os.path.basename(f)[:-5] for f in sorted(glob.glob(S + "/*.puml"))]
    ten = [m for n in ten for m in (TACH.get(n) or ([n + "-1", n + "-2"] if n in HAI else [n]))]
    ds = [(lop if n.startswith("lop") else erd if n.startswith("erd") else tt)(n, OPT.get(n, {})) for n in ten if n.startswith(("lop-", "erd-", "st-"))]
    if ds:
        r = subprocess.run(["node", S + "/elk_chay.mjs"], input=json.dumps([d.elk() for d in ds]), capture_output=True, text=True)
        if r.returncode: sys.exit(r.stderr[-1500:])
        def f(p):
            d, g = p
            if "loi" in g: return d.name, ("LỖI ELK", g["loi"])
            b, w, h = d.svg(g); return d.name, xuat(d.name, b, w, h, d.leg)
        with ThreadPoolExecutor(6) as ex:
            for n, (w, h) in ex.map(f, zip(ds, json.loads(r.stdout))): print(f"{n}: {w}x{h}")
    from_uc = [n for n in ten if n.startswith("uc-")]
    for n in from_uc: print(n, uc(n))
    pl = [n for n in ten if n.startswith(("act-", "tt-"))]
    if pl: plantuml(pl)


if __name__ == "__main__": main()
