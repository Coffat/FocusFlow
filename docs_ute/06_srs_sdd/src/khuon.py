"""Sinh .docx theo đúng khuôn của 302_23110192_23110329_BaoCao.docx (style, bìa, mục lục, bảng, hình)."""
import glob, os, re, shutil, struct, subprocess, sys, tempfile, zipfile
from xml.sax.saxutils import escape
SRC = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(SRC); HINH = OUT + "/hinh"
BC = os.path.abspath(OUT + "/../04_bao_cao/302_23110192_23110329_BaoCao.docx"); LOGO = os.path.abspath(OUT + "/../04_bao_cao/logo-hcmute.png")
CM = 360000
PG = '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1701" w:header="567" w:footer="567" w:gutter="0"/>'
DOC, LAND = '<w:pgSz w:w="11906" w:h="16838"/>', '<w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'


def clean(s):
    return re.sub(r"[`]", "", s or "").replace("\\|", "|")


def runs(s, sz=None, bold=False):
    out = []
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", clean(s))):
        if not part: continue
        rp = ("<w:b/>" if bold or i % 2 else "") + (f'<w:sz w:val="{sz}"/>' if sz else "")
        out.append(f'<w:r>{"<w:rPr>" + rp + "</w:rPr>" if rp else ""}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def para(s, style=None, ppr="", sz=None, bold=False):
    st = f'<w:pStyle w:val="{style}"/>' if style else ""
    return f"<w:p><w:pPr>{st}{ppr}</w:pPr>{runs(s, sz, bold)}</w:p>"


class Doc:
    def __init__(self, ten, loai):
        self.so = {}   # tên hình → số hình, để trích dẫn bằng {hinh:tên}
        self.ten, self.loai, self.b, self.toc, self.figs, self.tabs = ten, loai, [], [], [], []
        self.ch = self.h2n = self.h3n = self.fn = self.tn = 0; self.media = []; self.land_on = False; self.pages = {}; self.front = []; self.pre = ""

    # --- tiêu đề
    def h1(self, t, so=True, nhan="CHƯƠNG"):
        self.port()
        if so:
            self.ch += 1; self.pre = str(self.ch); t = f"CHƯƠNG {self.ch}. {t}"
        elif nhan != "CHƯƠNG": self.pre = nhan
        self.h2n = self.h3n = self.fn = self.tn = 0
        self.toc.append((1, t)); self.b.append(para(t, 898))

    def h2(self, t):
        self.h2n += 1; self.h3n = 0; t = f"{self.pre}.{self.h2n}. {t.upper()}"; self.toc.append((2, t)); self.b.append(para(t, 899))

    def h3(self, t):
        self.h3n += 1; t = f"{self.pre}.{self.h2n}.{self.h3n}. {t}"; self.toc.append((3, t)); self.b.append(para(t, 900))

    def p(self, *ts, giu=False):
        for t in ts: self.b.append(para(t, None, ("<w:keepNext/>" if giu else "") + '<w:jc w:val="both"/>'))

    def ul(self, *ts):
        for t in ts: self.b.append(para(t, 928, '<w:jc w:val="both"/>'))

    # --- hướng trang
    def _sect(self, land):
        self.b.append(f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/><w:sectPr><w:type w:val="nextPage"/>{LAND if land else DOC}{PG}'
                      f'{"" if self._started() else "<w:pgNumType w:start=%s1%s/>" % (chr(34), chr(34))}<w:cols w:space="720"/></w:sectPr></w:pPr></w:p>')
        self.st = True

    def _started(self): return getattr(self, "st", False)

    def land(self):
        if not self.land_on: self._sect(False); self.land_on = True

    def port(self):
        if self.land_on: self._sect(True); self.land_on = False

    # --- bảng
    def table(self, cap, head, rows, w, sz=24, split=False, center=()):
        W = 14003 if self.land_on else 9072
        if cap:
            self.tn += 1; n = f"Bảng {self.pre}.{self.tn}. "; self.tabs.append((n + cap)); self.b.append(para(f"**{n}**{cap}", 1057))
        k = W / sum(w); w = [round(x * k) for x in w]; w[-1] += W - sum(w)
        x = ['<w:tbl><w:tblPr><w:tblStyle w:val="958"/><w:tblW w:w="%d" w:type="dxa"/><w:jc w:val="center"/><w:tblLayout w:type="fixed"/><w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr><w:tblGrid>' % W,
             "".join(f'<w:gridCol w:w="{c}"/>' for c in w), "</w:tblGrid>"]
        pp = lambda j, keep="": f'{keep}<w:spacing w:before="40" w:after="40" w:line="240" w:lineRule="auto"/><w:jc w:val="{j}"/>'
        if head:
            x.append('<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>' + "".join(f'<w:tc><w:tcPr><w:tcW w:w="{c}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>{para(h, None, pp("center", "<w:keepNext/>"), sz, True)}</w:tc>' for c, h in zip(w, head)) + "</w:tr>")
        for r in rows:
            tr = "<w:trPr>" + ("" if split else "<w:cantSplit/>") + "</w:trPr>"
            if len(r) == 1:
                x.append(f'<w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="{W}" w:type="dxa"/><w:gridSpan w:val="{len(w)}"/></w:tcPr>{para(r[0], None, pp("left", "<w:keepNext/>"), sz, True)}</w:tc></w:tr>'); continue
            cs = []
            for i, (c, v) in enumerate(zip(w, r)):
                ls = v if isinstance(v, list) else [v]
                cs.append(f'<w:tc><w:tcPr><w:tcW w:w="{c}" w:type="dxa"/></w:tcPr>' + "".join(para(l, None, pp("center" if i in center else "left"), sz) for l in (ls or [""])) + "</w:tc>")
            x.append(f'<w:tr>{tr.replace("<w:trPr></w:trPr>", "")}' + "".join(cs) + "</w:tr>")
        x.append("</w:tbl>"); self.b.append("".join(x)); self.b.append('<w:p><w:pPr><w:spacing w:before="0" w:after="120" w:line="240" w:lineRule="auto"/></w:pPr></w:p>')

    # --- hình
    @staticmethod
    def size(f):
        with open(f, "rb") as h: d = h.read(24)
        return struct.unpack(">II", d[16:24])

    @staticmethod
    def co_tn(f):
        """Số cm mỗi pixel ở kích thước tự nhiên: theo mật độ ghi trong PNG của ve_uml.py, còn lại coi như 150 dpi."""
        with open(f, "rb") as h: d = h.read(400)
        i = d.find(b"pHYs"); p = struct.unpack(">I", d[i + 4:i + 8])[0] if i > 0 else 0
        return 100 / p if abs(p - 11339) < 9 else 2.54 / 150

    def _img(self, f, cx, cy):
        if f not in self.media: self.media.append(f)
        i = self.media.index(f) + 1; n = os.path.basename(f); self.did = getattr(self, "did", 0) + 1
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{self.did}" name="{n}" descr="{n}"/>'
                f'<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="{self.did}" name="{n}"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="rIdH{i}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    def fig(self, name, cap, maxh=20.0, maxw=None):
        f = f"{HINH}/{name}.png"; W, H = self.size(f); mw = maxw or (24.4 if self.land_on else 15.9)
        if self.land_on: maxh = min(maxh, 14.6)
        k = min(mw / W, maxh / H, self.co_tn(f)); self.fn += 1; n = f"Hình {self.pre}.{self.fn}. "; self.so[name] = f"{self.pre}.{self.fn}"; self.figs.append(n + cap)
        self.b.append(f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>{self._img(f, int(W * k * CM), int(H * k * CM))}</w:p>')
        self.b.append(para(f"**{n}**{cap}", 1058))

    def figp(self, name, cap, title=None, desc=(), ngang=True, tru=0):
        """Hình kèm tiêu đề và mô tả; tự chuyển trang ngang khi hình đọc rõ hơn hẳn."""
        ph = [os.path.basename(f)[:-4] for f in sorted(glob.glob(f"{HINH}/{name}-[0-9].png"))] or [name]
        hl = 15.6 - (1.0 if title else 0) - 0.78 * sum(-(-len(x) // 125) + .3 for x in desc); hp = 22.6 - (1.0 if title else 0) - 0.78 * sum(-(-len(x) // 82) + .3 for x in desc)
        ti = lambda w, h: min(min(w / W, h / H, self.co_tn(f"{HINH}/{p}.png")) / self.co_tn(f"{HINH}/{p}.png") for p in ph for W, H in [self.size(f"{HINH}/{p}.png")])
        kp, kl = ti(15.9, hp), ti(24.4, hl)   # các phần của một hình dùng chung hướng trang
        if ngang and kl > 1.12 * kp: self.land(); mh = hl
        else: self.port(); mh = hp
        if title: self.h3(title)
        self.p(*desc, giu=True); self.fig(ph[0], cap + (f" (phần 1/{len(ph)})" if ph[1:] else ""), mh - tru); self.so[name] = self.so[ph[0]]
        for i, p in enumerate(ph[1:], 2): self.fig(p, f"{cap} (phần {i}/{len(ph)})", 14.6 if self.land_on else 22.6)

    # --- xuất
    def cover(self):
        c = lambda t, sz, bf=0, b=True, j="center": f'<w:p><w:pPr><w:spacing w:before="{bf}" w:after="0" w:line="276" w:lineRule="auto"/><w:jc w:val="{j}"/></w:pPr>{runs(t, sz, b)}</w:p>'
        logo = f'<w:p><w:pPr><w:spacing w:before="400" w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>{self._img(LOGO, 1224000, 1482000)}</w:p>'
        return (c("TRƯỜNG ĐẠI HỌC CÔNG NGHỆ KỸ THUẬT TP. HỒ CHÍ MINH", 28) + c("KHOA CÔNG NGHỆ THÔNG TIN", 28) + c("BỘ MÔN CÔNG NGHỆ PHẦN MỀM", 28) + logo
                + c("VŨ TOÀN THẮNG – 23110329", 28, 560) + c("PHAN ĐÌNH DUẨN – 23110192", 28) + c("ĐỀ TÀI:", 26, 480, True, "left")
                + c("FOCUSFLOW – HỆ THỐNG HỖ TRỢ LẬP KẾ HOẠCH VÀ THỰC THI LỘ TRÌNH TỰ HỌC THÍCH ỨNG TÍCH HỢP AI", 34, 160)
                + "".join(c(t, 28, 480 if i == 0 else 40) for i, t in enumerate(self.loai)) + c("GIẢNG VIÊN HƯỚNG DẪN", 26, 480) + c("ThS. VŨ ĐÌNH BẢO", 28, 80) + c("KHÓA 2023 – 2027", 26, 760) + c("TP. HỒ CHÍ MINH, THÁNG 12 NĂM 2026", 26, 40, False)
                + f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/><w:sectPr><w:footerReference w:type="default" r:id="rId9"/><w:type w:val="nextPage"/>{DOC}{PG}<w:pgBorders w:zOrder="front" w:display="firstPage" w:offsetFrom="page">'
                + "".join(f'<w:{s} w:val="single" w:sz="12" w:space="24" w:color="000000"/>' for s in ("top", "left", "bottom", "right")) + '</w:pgBorders><w:cols w:space="720"/></w:sectPr></w:pPr></w:p>')

    def _list(self, title, items, instr):
        o = [para(title, 1059)]
        for i, (lv, t) in enumerate(items):
            r = f'<w:r><w:fldChar w:fldCharType="begin" w:dirty="false"/></w:r><w:r><w:instrText xml:space="preserve"> {instr} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>' if i == 0 else ""
            e = '<w:r><w:fldChar w:fldCharType="end"/></w:r>' if i == len(items) - 1 else ""
            o.append(f'<w:p><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9061"/></w:tabs><w:spacing w:before="{60 if lv == 1 else 0}" w:after="40" w:line="{288 if lv < 3 else 264}" w:lineRule="auto"/><w:ind w:left="{(lv - 1) * 284}" w:right="567"/><w:jc w:val="left"/></w:pPr>{r}{runs(t, 26 if lv < 3 else 24, lv == 1 and instr.startswith("TOC \\o"))}<w:r><w:tab/></w:r>{runs(str(self.pages.get(t, "…")), 26 if lv < 3 else 24)}{e}</w:p>')
        return "".join(o)

    def xml(self):
        with zipfile.ZipFile(BC) as z: d = z.read("word/document.xml").decode()
        head = d[: d.find("<w:body>") + 8]; self.did = 0; body = re.sub(r"\{hinh:([\w-]+)\}", lambda m: self.so[m[1]], "".join(self.b))
        front = self._list("MỤC LỤC", self.toc, r'TOC \o "1-3" \h \z \u') + self._list("DANH MỤC HÌNH", [(1, x) for x in self.figs], r'TOC \h \z \t "FigureCaption,1"') + self._list("DANH MỤC BẢNG", [(1, x) for x in self.tabs], r'TOC \h \z \t "TableCaption,1"')
        front += "".join(self.front) + f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/><w:sectPr><w:footerReference w:type="default" r:id="rId10"/><w:type w:val="nextPage"/>{DOC}{PG}<w:pgNumType w:fmt="lowerRoman" w:start="1"/><w:cols w:space="720"/></w:sectPr></w:pPr></w:p>'
        end = f'<w:sectPr><w:type w:val="nextPage"/>{LAND if self.land_on else DOC}{PG}{"" if self._started() else chr(60) + "w:pgNumType w:start=" + chr(34) + "1" + chr(34) + "/>"}<w:cols w:space="720"/></w:sectPr>'
        x = head + self.cover() + front + body + end + "</w:body></w:document>"
        n = iter(range(1, 10 ** 6)); return re.sub(r'<wp:docPr id="\d+"', lambda m: f'<wp:docPr id="{next(n)}"', x)

    def save(self, path):
        x = self.xml()
        with zipfile.ZipFile(BC) as z, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as o:
            for n in z.namelist():
                if n.endswith("/") or n.startswith("word/media/") or n == "word/document.xml": continue
                b = z.read(n)
                if n == "word/_rels/document.xml.rels":
                    s = re.sub(r'<Relationship Id="rIdImg[^>]*/>', "", b.decode())
                    s = s.replace("</Relationships>", "".join(f'<Relationship Id="rIdH{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/h{i}.png"/>' for i in range(1, len(self.media) + 1)) + "</Relationships>"); b = s.encode()
                elif n == "docProps/core.xml":
                    s = b.decode(); s = re.sub(r"<dc:title>.*?</dc:title>|<dc:title/>", f"<dc:title>{escape(self.ten)}</dc:title>", s); b = s.encode()
                o.writestr(n, b)
            o.writestr("word/document.xml", x)
            for i, f in enumerate(self.media, 1): o.write(f, f"word/media/h{i}.png")

    def build(self, name):
        """Dựng 2 lượt: lượt đầu lấy số trang thật từ PDF rồi điền vào mục lục và danh mục."""
        path = f"{OUT}/{name}.docx"
        for luot in range(3):
            self.save(path); tmp = tempfile.mkdtemp()
            subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp}/lo", "--headless", "--convert-to", "pdf", "--outdir", OUT, path], check=True, capture_output=True)
            pg = subprocess.run(["pdftotext", "-layout", f"{OUT}/{name}.pdf", "-"], capture_output=True, text=True).stdout.split("\f")
            shutil.rmtree(tmp, ignore_errors=True)
            nm = lambda s: re.sub(r"\s+", "", clean(s).replace("\u2011", "-")); P = [nm(p) for p in pg]
            a = next(i for i, p in enumerate(P) if p.startswith(nm(self.toc[0][1])) and "....." not in p); new = {}
            for lst in ([t for _, t in self.toc], self.figs, self.tabs):
                cur = a
                for t in lst:
                    k = nm(t); j = next((i for i in range(cur, len(P)) if k in P[i]), None)
                    if j is None: j = next((i for i in range(cur, len(P)) if k[:28] in P[i]), None)
                    if j is None: print("KHÔNG THẤY", t); continue
                    cur = j; new[t] = j - a + 1
            if new == self.pages: break
            self.pages = new
        print(name, "trang:", len(pg) - 1, "| thân:", len(pg) - 1 - a, "| hình", len(self.figs), "| bảng", len(self.tabs), "| lượt", luot + 1)
