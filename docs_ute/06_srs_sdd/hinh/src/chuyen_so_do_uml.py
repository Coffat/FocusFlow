"""Lấy sơ đồ từ docs/uml, đổi sang kiểu của tài liệu và sửa các điểm lệch với code (không ghi ngược docs/uml)."""
import glob, os, re
S = os.path.dirname(os.path.abspath(__file__)); U = os.path.abspath(S + "/../../../../docs/uml")
CORE = "ACC-01 ACC-02 ACC-06 PLAN-01 PLAN-03 PLAN-04 PLAN-05 PLAN-07 PLAN-09 EXEC-01 EXEC-03 EXEC-04 EXEC-05 EVAL-01 EVAL-02 EVAL-04 ADAPT-01 ADAPT-02 ADAPT-03 ADAPT-05 ADM-04".split()
FIX = {}
TO_CHU = {"act-UC-PLAN-01", "act-UC-PLAN-04", "act-UC-PLAN-09", "act-UC-EVAL-02", "act-UC-EVAL-04", "st-01-roadmap", "st-02-task", "st-03-study-session"}  # hình rộng: tăng cỡ chữ
fs = glob.glob(U + "/02-use-case/uc-*.puml") + [glob.glob(f"{U}/04-activity/*/act-UC-{c}.puml")[0] for c in CORE] + glob.glob(U + "/09-erd/erd-*.puml") + glob.glob(U + "/10-state-architecture/st-*.puml") + [U + "/05-domain/domain-00-context-map.puml"]
for f in fs:
    b = os.path.basename(f)[:-5]; s = open(f, encoding="utf8").read()
    s = re.sub(r"!include .*focusflow\.iuml", "!include _style.iuml", s); s = re.sub(r"\n(title|mainframe) [^\n]*", "", s)
    for a, r in FIX.get(b, []):
        if a in s: s = s.replace(a, r)
        elif re.search(a, s, re.S): s = re.sub(a, r if r.startswith("\\1") else lambda m, r=r: r, s, flags=re.S)
        else: print("KHÔNG KHỚP", b, a[:70])
    if b in TO_CHU: s = s.replace("!include _style.iuml", "!include _style.iuml\nskinparam defaultFontSize 20\nskinparam activityFontSize 20\nskinparam arrowFontSize 20\nskinparam wrapWidth 330", 1)
    open(f"{S}/{b}.puml", "w").write(s)
print(len(fs))
