"""Vẽ 08-design-class, 09-erd và context map theo kiểu draw.io (đường vuông góc, ELK).

Chạy từ gốc repo:  ELKJS=<thư mục có node_modules/elkjs> uv run --no-project --with pillow python docs/uml/_style/ve_so_do.py [tên ...]
Dùng chung bộ vẽ với docs_ute/06_srs_sdd/hinh/src/ve_uml.py.
"""
import glob, importlib.util, json, math, os, re, shutil, subprocess, sys

UML = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(UML, "../../docs_ute/06_srs_sdd/hinh/src")
BAO_CAO = os.path.join(UML, "../../docs_ute/04_bao_cao/hinh")
spec = importlib.util.spec_from_file_location("ve", os.path.join(SRC, "ve_uml.py")); ve = importlib.util.module_from_spec(spec); spec.loader.exec_module(ve)

END = r'(?:"([^"]*)"\s+)?'
REL = re.compile(rf'^(\w+)\s+{END}(<\|\.\.|<\|--|\*-+|o-+|-(?:right|left|up|down)?->|\.\.>|--)\s+{END}(\w+)(?:\s*:\s*(.*))?$')
DECL = re.compile(r'^(class|interface|enum)\s+(?:"([^"]+)"\s+as\s+)?(\w+)(?:\s+<<(\w+)>>)?\s*(\{)?\s*(\})?$')


def lop(path):
    s = open(path, encoding="utf8").read()
    s = re.sub(r"<style>.*?</style>|legend.*?endlegend|^note\b[^\n:]*$.*?^end note$|^note\b[^\n]*:[^\n]*$|skinparam [^\n{]*\{.*?\n\}", "", s, flags=re.S | re.M)
    d = ve.DoThi(os.path.basename(path)[:-5]); g = cur = None; rels = []
    for l in (x.strip() for x in s.split("\n")):
        if not l or re.match(r"('|@|!|skinparam|hide|show|title|left to|top to)", l): continue
        if cur:
            if l == "}": cur = None
            elif l not in ("--", "..", "=="):
                box = cur; box[3 if "(" in l else 2].append(l.replace("{method} ", ""))
            continue
        if m := re.match(r'package "([^"]+)"(?:\s+as\s+(\w+))?\s*\{', l): g = m[2] or m[1]; d.nhom[g] = m[1]
        elif l == "}": g = None
        elif m := DECL.match(l):
            kind, label, key, st = m[1], m[2], m[3], m[4] or {"interface": "Port", "enum": "enumeration"}.get(m[1], "")
            box = [label or key, st, [], []]; d.n[key] = box
            if g: d.cha[key] = g
            if m[5] and not m[6]: cur = box
        elif m := REL.match(l): rels.append(m.groups())
        else: print("  bỏ qua:", d.name, l)
    for k, v in list(d.n.items()):
        ten, st, attrs, meths = v; ten = " ".join(ten.split("\\n"))
        d.n[k] = ve.Hop(ten, st, [attrs, meths])
    for a, ma, r, mb, b, t in rels:
        t = (t or "").replace("\\n", " "); dash = ".." in r; kw = {}
        if r.startswith("<|"): a, b, ma, mb = b, a, mb, ma; da, db = None, "tam"
        elif r.startswith("*"): da, db = "thoi_dac", None
        elif r.startswith("o"): da, db = "thoi", None
        elif r.endswith(">"): da, db = None, "mo"
        else: da, db = None, None
        for x in (a, b):
            if x not in d.n and x not in d.nhom: d.n[x] = ve.Hop(x, "", [])
        d.canh(a, b, dash, da, db, t, "b" if db == "tam" else None)
        d.e[-1].update(ma=ma, mb=mb, c="#000")
    return d


def erd(path):
    ve.S = os.path.dirname(path); name = os.path.basename(path)[:-5]; d = ve.erd(name, {})
    ctx = name.split("-", 2)[-1]
    own = [k for k, v in d.n.items() if v.st != "external"]
    if ctx != "overview" and len(own) < len(d.n):
        d.nhom["ctx"] = ctx.replace("-", "_")
        for k in own: d.cha[k] = "ctx"
    for e in d.e: e["c"] = "#000"
    if ctx == "overview": d.opt["elk"] = {"direction": "DOWN", "spacing.nodeNode": 30}
    return d


def ve_do_thi(ds):
    r = subprocess.run(["node", SRC + "/elk_chay.mjs"], input=json.dumps([d.elk() for d, _ in ds]), capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-1500:])
    for (d, out), g in zip(ds, json.loads(r.stdout)):
        if "loi" in g: print("LỖI ELK", d.name, g["loi"]); continue
        body, w, h = d.svg(g); ve.OUT = out
        print(d.name, ve.xuat(d.name, f'<g transform="translate(8,8)">{body}</g>', w + 16, h + 16, scale=2))


def context_map():
    W, H = 1080, 1210
    T = lambda x, y, s, z=13, b=False, a="middle", c="#000": ve.text(x, y, s, z, b, a=a, c=c)
    pos = {"account": (540, 70), "planning": (160, 940), "evaluation": (920, 940), "execution": (540, 565)}
    info = {
        "account": ("Account", "Người học là ai, học thế nào", "User · LearnerProfile · AIQuota · Availability"),
        "planning": ("Planning", "Học gì, học khi nào", "Goal · Roadmap · Milestone · Schedule"),
        "execution": ("Execution", "Học hôm nay", "Task · StudySession · StudyNote"),
        "evaluation": ("Evaluation", "Đã hiểu chưa, cần chỉnh gì", "MilestoneProof · AIReview · PauseRecord"),
    }
    ten = {k: v[0] for k, v in info.items()}
    # (a, b, a→b: (đọc, sự kiện), b→a: (đọc, sự kiện), vị trí thẻ)
    qh = [
        ("account", "planning", ("giờ rảnh, hạn ngạch, Learner Model", "AvailabilityUpdated, UserDowngradedToFree, AccountDeleted"), ("số lộ trình đang học", "OfficialScheduleApplied"), (178, 385)),
        ("account", "execution", ("người dùng, giờ rảnh, hạn ngạch", "AccountDeleted"), ("số liệu phiên học", "StudySessionCompleted, OverdueTaskAlert"), (540, 300)),
        ("account", "evaluation", ("Learner Model, hạn ngạch", "AccountDeleted"), ("", ""), (902, 385)),
        ("planning", "execution", ("lộ trình, cột mốc", ""), ("tiến độ Task, đồng bộ lịch", ""), (330, 755)),
        ("evaluation", "execution", ("nhật ký đổi lịch", "MilestoneProofGraded"), ("phiên học, số liệu tuần", ""), (750, 755)),
        ("planning", "evaluation", ("cột mốc, số liệu lộ trình", ""), ("Domino Shift, ôn bù", "MilestoneProofOpened, MilestoneProofGraded, WeeklyReviewCompleted"), (540, 975)),
    ]
    o = []
    for a, b, *_, (cx, cy) in qh:
        p, q = pos[a], pos[b]
        o.append(f'<path d="M{p[0]},{p[1]}L{cx},{cy}L{q[0]},{q[1]}" fill="none" stroke="#5b6577" stroke-width="1.6"/>')
    for a, b, ab, ba, (cx, cy) in qh:
        rows = []
        for x, y, (doc, sk) in ((a, b, ab), (b, a, ba)):
            if not (doc or sk): continue
            rows.append((f"{ten[x]}  →  {ten[y]}", "h"))
            if doc: rows += [(l, "d") for l in ve.wrap("đọc: " + doc, 16, 310, can=True)]
            if sk: rows += [(l, "e") for l in ve.wrap("sự kiện: " + sk.replace(", ", ",\n"), 16, 330)]
        h = 16 + 21 * len(rows); w = max(ve.tw(t, 16 if k != "h" else 16.5, k == "h") for t, k in rows) + 22; y = cy - h / 2
        o.append(ve.rect(cx - w / 2, y, w, h, "#fff", "#8a96a8", 6, 1))
        for i, (t, k) in enumerate(rows):
            o.append(T(cx, y + 23 + 21 * i, t, 16.5 if k == "h" else 16, k == "h", c="#1d4ed8" if k == "e" else "#000"))
    for k, (x, y) in pos.items():
        n, vai, lop_ = info[k]; w, h = 300, 122
        o.append(ve.rect(x - w / 2, y - h / 2, w, h, "#fff", "#000", 0, 1.3) + ve.rect(x - w / 2, y - h / 2, w, 46, "#eef2f8", "#000", 0, 1.3))
        o.append(T(x, y - h / 2 + 19, "«bounded context»", 13, True) + T(x, y - h / 2 + 39, n, 18, True) + T(x, y + 8, vai, 15))
        o += [T(x, y + 30 + 15 * i, s, 11.5, c="#475569") for i, s in enumerate(ve.wrap(lop_, 11.5, 285, can=True))]
    o.append(ve.rect(20, 1105, W - 40, 82, "#f6f8fb", "#8a96a8", 10, 1))
    o.append(T(W / 2, 1138, "Shared Kernel (cả 4 context dùng chung)", 17, True) + T(W / 2, 1167, "Outbox và Unit of Work  ·  AI Harness  ·  cấu hình nhà cung cấp AI  ·  audit log", 15))
    ve.OUT = UML + "/05-domain"
    print("context map", ve.xuat("domain-00-context-map", "".join(o), W, H, scale=2))
    shutil.copy(UML + "/05-domain/domain-00-context-map.png", BAO_CAO + "/hinh-4-3-ban-do-ngu-canh.png")


if __name__ == "__main__":
    fs = sorted(glob.glob(UML + "/08-design-class/*.puml")) + sorted(glob.glob(UML + "/09-erd/*.puml"))
    chon = sys.argv[1:]
    if chon: fs = [f for f in fs if os.path.basename(f)[:-5] in chon]
    ve_do_thi([((lop if "/08-" in f else erd)(f), os.path.dirname(f)) for f in fs])
    if not chon or "context" in chon: context_map()
    if not chon or "erd-00-overview" in chon: shutil.copy(UML + "/09-erd/erd-00-overview.png", BAO_CAO + "/hinh-4-6-erd-tong-quan.png")
