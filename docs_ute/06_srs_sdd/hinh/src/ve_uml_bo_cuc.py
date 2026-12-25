"""Bố cục riêng từng hình cho ve_uml.py (được exec trong không gian tên của tệp đó)."""
for _t in glob.glob(S + "/st-*.puml"): OPT[os.path.basename(_t)[:-5]] = {"elk": {"direction": "DOWN", "layered.cycleBreaking.strategy": "MODEL_ORDER"}, "w": 140}


def cot(x, ks, y0=60, dy=62, cao=()):
    r, y = {}, y0
    for k in ks: r[k] = (x, y); y += dy + dict(cao).get(k, 0)
    return r


def _y(p, *ks): return sum(p[k][1] for k in ks) / len(ks)


p = cot(320, "S2 S4 S3 S5 S1 S6".split(), 70, 84, {"S3": 34}.items())
OPT["uc-00-overview"] = {"goc": {("S6", "LLM")}, "p": {**p, "L": (138, _y(p, "S4", "S3")), "G": (138, _y(p, "S5", "S1") - 8), "Ad": (138, p["S6"][1] + 10), "RU": (50, p["S1"][1] + 14), "CAL": (528, _y(p, "S3", "S5")), "MAIL": (528, _y(p, "S5", "S1") + 10), "PG": (528, _y(p, "S1", "S6")), "LLM": (740, _y(p, "S3", "S5"))}}
p = cot(270, "A01 A03 A02 A04 A09 A05 A06 A07 A08 A13 A14 A12 A10 A11".split(), 60, 57, {"A14": 6, "A12": 6}.items())
OPT["uc-01-account"] = {"p": {**p, "Guest": (60, p["A01"][1]), "RU": (60, p["A02"][1] + 10), "L": (60, _y(p, "A08", "A07")), "MAIL": (478, p["A02"][1]), "PG": (478, _y(p, "A10", "A11"))}}
p = cot(250, "P08 P07 P10 P05 P04 P06 P03 P02 P01".split(), 60, 62, {"P05": 14, "P04": 22}.items())
OPT["uc-02-planning"] = {"p": {**p, "L": (50, p["P04"][1]), "P09": (520, _y(p, "P10", "P05")), "LLM": (720, p["P03"][1])}}
p = cot(250, "E06 E02 E01 E03 E04 E05 E07 E08 E09 E10".split(), 60, 62, {"E06": 22, "E02": 14}.items())
OPT["uc-03-execution"] = {"p": {**p, "L": (50, p["E04"][1]), "P09": (520, p["E02"][1]), "LLM": (720, p["E06"][1]), "CAL": (720, p["E09"][1])}}
p = cot(250, "V01 V03 V02 V04 V05".split(), 60, 64, {"V03": 24, "V02": 12}.items())
OPT["uc-04-evaluation"] = {"p": {**p, "L": (50, p["V02"][1]), "LLM": (470, p["V04"][1])}}
p = cot(250, "D06 D05 D03 D02 D01 D04".split(), 60, 64)
OPT["uc-05-adaptation"] = {"p": {**p, "L": (50, _y(p, "D03", "D02")), "P09": (520, _y(p, "D02", "D01")), "MAIL": (720, p["D05"][1]), "LLM": (720, _y(p, "D02", "D01"))}}
p = cot(250, "M01 M02 M04 M06 M03 M05".split(), 60, 60)
OPT["uc-06-administration"] = {"p": {**p, "Ad": (50, _y(p, "M04", "M06")), "PG": (470, p["M03"][1]), "LLM": (470, p["M05"][1])}}
OPT["erd-00-overview"] = {"elk": {"direction": "DOWN"}}
OPT["erd-01a-account-ho-so"] = {"nguon": "erd-01-account", "chi": "users learner_profiles learner_memory_items learner_concept_masteries availabilities availability_slots calendar_connections webcal_tokens notifications user_consents".split(),
    "trai": "learner_profiles learner_memory_items learner_concept_masteries availabilities".split(), "chu": "Nét liền: FK nội bộ context account · ● = NOT NULL · created_at / updated_at được giản lược."}
OPT["erd-01b-account-han-ngach"] = {"nguon": "erd-01-account", "chi": "users ai_quotas ai_quota_reservations ai_usage_logs payment_transactions billing_plan_versions".split(), "gon": ("users",),
    "chu": "Nét liền: FK nội bộ context account · ● = NOT NULL · created_at / updated_at được giản lược.\nTrạng thái enum: ai_quota_reservations.status {RESERVED, COMMITTED, RELEASED, EXPIRED};\npayment_transactions.status {PENDING, PAID, FAILED, CANCELLED, EXPIRED, REFUNDED}."}

for _t, _d in {"st-01-roadmap": [("PAUSED", "ACTIVE"), ("Dormant", "Normal")], "st-02-task": [("IN_PROGRESS", "TODO"), ("COMPLETED", "TODO"), ("Backlog", "Scheduled"), ("Overdue", "Scheduled"), ("Stalled", "Scheduled")], "st-05-milestone": [("APPROVED", "PENDING")]}.items():
    OPT[_t] = {"elk": {"direction": "DOWN"}, "w": 128, "dao_canh": _d}
OPT["erd-02a-planning-muc-tieu"] = {"nguon": "erd-02-planning", "chi": "ext_users goals knowledge_sources knowledge_chunks roadmaps learning_concepts concept_prerequisites".split(), "gon": ("roadmaps",),
    "chu": "Nét liền: FK nội bộ context planning · Nét đứt: FK vật lý liên context (không JOIN — ADR-007) · ● = NOT NULL.\nEnum: knowledge_sources.ingestion_status {PENDING, PROCESSING, INDEXED, FAILED, QUARANTINED}."}
OPT["erd-02b-planning-lich"] = {"nguon": "erd-02-planning", "chi": "ext_users ext_tasks goals roadmaps milestones schedule_proposals official_schedules schedule_blocks".split(), "gon": ("goals",),
    "chu": "Nét liền: FK nội bộ context planning · Nét đứt: FK vật lý liên context (không JOIN — ADR-007) · ● = NOT NULL.\nEnum: roadmaps.status {INITIALIZED, ACTIVE, PAUSED, COMPLETED, ARCHIVED}; milestones.status {PENDING, APPROVED, IN_PROGRESS, COMPLETED};\nschedule_blocks.status {PLANNED, COMPLETED, MISSED, RESCHEDULED, CANCELLED}."}

# Cấu hình ELK cho cỡ chữ in lớn nhất và ít giao cắt nhất: hướng, đảo realization, chia tầng, đặt nút, hạt giống
for _t, _h, _d, _l, _n, _s in [
    ("lop-05a-planning-sinh-de-xuat-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-05a-planning-sinh-de-xuat-2", "DOWN", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-07b-execution-chia-nho-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-07b-execution-chia-nho-2", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-11-ai-harness-1", "RIGHT", False, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-11-ai-harness-2", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-01-account-xac-thuc-1", "RIGHT", True, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 3),
    ("lop-01-account-xac-thuc-2", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-04-planning-muc-tieu-cot-moc-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-04-planning-muc-tieu-cot-moc-2", "RIGHT", True, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 7),
    ("lop-05b-planning-ap-dung-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-05b-planning-ap-dung-2", "DOWN", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-06-planning-tam-dung-phuc-hoi-1", "RIGHT", False, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 3),
    ("lop-06-planning-tam-dung-phuc-hoi-2", "DOWN", True, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 7),
    ("lop-06b-planning-kich-ban-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-06b-planning-kich-ban-2", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-07-execution-nhiem-vu-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-07-execution-nhiem-vu-2", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-08-execution-phien-hoc-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-08-execution-phien-hoc-2", "DOWN", True, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 3),
    ("lop-09-evaluation-kiem-tra-1", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-09-evaluation-kiem-tra-2", "DOWN", True, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 7),
    ("lop-10-evaluation-danh-gia-1", "RIGHT", True, "MIN_WIDTH", "BRANDES_KOEPF", 3),
    ("lop-10-evaluation-danh-gia-2", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 3),
    ("lop-02a-account-thoi-gian-ranh", "DOWN", True, "MIN_WIDTH", "NETWORK_SIMPLEX", 7),
    ("lop-02b-account-bo-nho", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-03-account-thanh-toan", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("lop-12-uow-outbox", "RIGHT", False, "MIN_WIDTH", "NETWORK_SIMPLEX", 3),
    ("erd-00-overview", "DOWN", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 7),
    ("erd-01a-account-ho-so", "RIGHT", True, "LONGEST_PATH", "NETWORK_SIMPLEX", 7),
    ("erd-01b-account-han-ngach", "RIGHT", True, "LONGEST_PATH", "NETWORK_SIMPLEX", 3),
    ("erd-02a-planning-muc-tieu", "RIGHT", True, "NETWORK_SIMPLEX", "NETWORK_SIMPLEX", 3),
    ("erd-02b-planning-lich", "RIGHT", True, "LONGEST_PATH", "NETWORK_SIMPLEX", 7),
    ("erd-04-evaluation", "DOWN", True, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 7),
    ("erd-05-shared-kernel", "RIGHT", True, "LONGEST_PATH", "BRANDES_KOEPF", 7),
    ("st-01-roadmap", "DOWN", True, "LONGEST_PATH", "NETWORK_SIMPLEX", 7),
    ("st-03-study-session", "DOWN", True, "LONGEST_PATH", "NETWORK_SIMPLEX", 7),
    ("st-05-milestone", "DOWN", True, "NETWORK_SIMPLEX", "BRANDES_KOEPF", 7),
]:
    _o = OPT.setdefault(_t, {}); _o["dao"] = _d; _o["elk"] = {**_o.get("elk", {}), "direction": _h, "layered.layering.strategy": _l, "layered.nodePlacement.strategy": _n, "randomSeed": _s}
for _i in "12": OPT.setdefault(f"lop-11-ai-harness-{_i}", {})["dao_canh"] = {("AIExecutionManager", "OutputEngine"), ("RoadmapContextBuilder", "ContextEngine"), ("KnowledgeToolDispatcher", "ToolRegistry")}

# PlantUML: cỡ chữ và các bề rộng ngắt dòng được thử (px, 96 dpi); lấy bản in ra chữ to nhất
PL = {"act-": (12, (130, 150, 180, 220, 280)), "tt-": (12, (110, 130, 160, 200))}
# Hình quá dày được cắt trước dòng bắt đầu bằng mốc sau; hoạt động nối bằng connector (A), (B), tuần tự đánh số tiếp
CAT = {
    "act-UC-PLAN-01": [":Tạo Goal(ACTIVE)"], "act-UC-PLAN-04": [":(Taskiq)", ":Phát SSE completed"], "act-UC-PLAN-09": ["if (lịch do AI"],
    "act-UC-EVAL-02": [":Trả lời và nộp bài", "if (tổng ≥ 70"], "act-UC-EXEC-04": [':Chọn "Kết thúc"'],
    "act-UC-EXEC-06": [":Xem, sửa"], "act-UC-PLAN-05": ["partition \"Một giao dịch"],
    "act-UC-ADAPT-03": [":Trả 202"], "act-UC-ADAPT-04": [":RESERVE 1 lượt"],
    "tt-01-dang-nhap": ["== Làm mới"], "tt-02-thoi-gian-ranh": ["== Bất đồng bộ"], "tt-04-tao-muc-tieu": ["U -> R : POST /roadmaps/goals/{id}/clarify-q", "U -> R : POST /roadmaps/goals/{id}/clarify-a"],
    "tt-05-sinh-cot-moc": ["T -> EX", "U -> R : POST /roadmaps/{id}/milestones/approve"], "tt-06-sinh-de-xuat": ["T -> EX"], "tt-09-phien-hoc": ["loop mỗi 60", "U -> R : POST /sessions/{id}/finalize"],
    "tt-11-kiem-tra-cot-moc": ["U -> R : POST .../proofs"], "tt-14-phuc-hoi-qua-han": ["T -> EX"], "tt-17-khoi-dong-lai": ["T -> EX"], "tt-18-chia-nho": ["U -> U : xem"],
    "tt-08-kiem-dinh": ["VG -> VG : gộp"], "tt-10-phien-gian-doan": ["== Lần mở"], "tt-12-danh-gia-tuan": ["O -> H"],
    "tt-07-ap-dung": [("else bản nháp DRAFT", "opt bản nháp DRAFT")], "tt-13-tam-dung": [("else", "opt không có phiên học đang chạy")],   # nhánh cuối của alt thành khung opt cùng điều kiện
}

HAI = (
    "lop-05a-planning-sinh-de-xuat",
    "lop-07b-execution-chia-nho",
    "lop-11-ai-harness",
    "lop-01-account-xac-thuc",
    "lop-04-planning-muc-tieu-cot-moc",
    "lop-05b-planning-ap-dung",
    "lop-06-planning-tam-dung-phuc-hoi",
    "lop-06b-planning-kich-ban",
    "lop-07-execution-nhiem-vu",
    "lop-08-execution-phien-hoc",
    "lop-09-evaluation-kiem-tra",
    "lop-10-evaluation-danh-gia",
)
