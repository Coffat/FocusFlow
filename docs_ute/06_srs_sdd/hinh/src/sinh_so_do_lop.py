"""Sinh sơ đồ lớp thiết kế trực tiếp từ mã nguồn backend (AST), không viết tay tên lớp/phương thức.

Chạy tại thư mục backend/:  python3 ../docs_ute/06_srs_sdd/hinh/src/sinh_so_do_lop.py
Port chỉ hiện phương thức mà các lớp trong cùng sơ đồ thật sự gọi.
"""
import ast, glob, os, re

OUT = os.path.dirname(os.path.abspath(__file__))
C = {}
for f in sorted(glob.glob("src/**/*.py", recursive=True)):
    for n in ast.parse(open(f, encoding="utf8").read()).body:
        if isinstance(n, ast.ClassDef):
            C.setdefault(n.name, (f, n))
FN = (ast.FunctionDef, ast.AsyncFunctionDef)

def lineage(cn, seen=()):
    """Lớp và các lớp cha trong src (để lấy __init__/phương thức kế thừa)."""
    if cn not in C or cn in seen: return []
    r = [cn]
    for b in C[cn][1].bases:
        r += lineage(ast.unparse(b).split("[")[0], (*seen, cn))
    return r

def deps(cn):
    out = {}
    for c in lineage(cn):
        for m in C[c][1].body:
            if isinstance(m, FN) and m.name == "__init__":
                ann = {a.arg: ast.unparse(a.annotation) if a.annotation else "" for a in m.args.args + m.args.kwonlyargs}
                for s in ast.walk(m):
                    tg = s.targets[0] if isinstance(s, ast.Assign) else s.target if isinstance(s, ast.AnnAssign) else None
                    if isinstance(tg, ast.Attribute) and s.value:
                        for x in ast.walk(s.value):
                            if isinstance(x, ast.Name) and x.id in ann: out.setdefault(tg.attr, ann[x.id])
        if any("dataclass" in ast.unparse(d) for d in C[c][1].decorator_list):
            for s in C[c][1].body:
                if isinstance(s, ast.AnnAssign): out.setdefault(s.target.id, ast.unparse(s.annotation))
    return out

def short(t, n=34):
    t = re.sub(r"\b(uuid|datetime|collections\.abc)\.", "", t).replace("'", "").replace('"', "")
    t = re.sub(r" \| None", "?", t); t = re.sub(r"Sequence\[", "list[", t)
    t = t.replace("dict[str, Any]", "dict").replace("Mapping[str, Any]", "dict")
    while len(t) > n and "[" in t.replace("[…]", ""):  # rút gọn từ trong ra, không cắt giữa tên kiểu
        t = re.sub(r"\[(?!…\])[^\[\]]*(?:\[…\][^\[\]]*)*\](?!.*\[(?!…\]))", "[…]", t, count=1)
    return t

def sig(m, maxp=2):
    ps = [a.arg for a in m.args.args + m.args.kwonlyargs if a.arg not in ("self", "cls")]
    r = short(ast.unparse(m.returns), 24) if m.returns else "None"
    for k in range(maxp, -1, -1):  # bớt tham số cho vừa bề ngang, không cắt chữ
        p = ", ".join(ps[:k] + (["…"] if len(ps) > k else [])); t = f"+{m.name}({p}) : {r}"
        if len(t) <= 44: break
    return t

def methods(cn):
    r = {}
    for c in lineage(cn):
        for m in C[c][1].body:
            if isinstance(m, FN): r.setdefault(m.name, m)
    return r

def called(users, port):
    """Phương thức của port được các lớp trong sơ đồ gọi qua thuộc tính tiêm vào."""
    names = set()
    for u in users:
        d = deps(u); attrs = {a for a, t in d.items() if re.search(rf"\b{port}\b", t)}
        for c in lineage(u):
            for x in ast.walk(C[c][1]):
                if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Attribute) and x.value.attr in attrs: names.add(x.attr)
                if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and ("_" + x.value.id in attrs or x.value.id in attrs): names.add(x.attr)
    return names

def refs(cn):
    return {x.id for c in lineage(cn) for x in ast.walk(C[c][1]) if isinstance(x, ast.Name)}

def draw(name, groups, maxf=5, maxm=4, extra=(), domdep=True, direction="left to right direction"):
    L = [f"@startuml {name}", "!include _style.iuml", "set separator none", "skinparam classAttributeIconSize 0", "skinparam nodesep 12", "skinparam ranksep 45", "hide empty members"]
    if direction: L.append(direction)
    kind = {c: k for k, _, cs in groups for c in cs}
    missing = [c for c in kind if c not in C]
    assert not missing, (name, missing)
    users = [c for c, k in kind.items() if k in ("UseCase", "Service")]
    for k, title, cs in groups:
        L.append(f'package "{title}" {{')
        for c in cs:
            node = C[c][1]; enum = any("Enum" in ast.unparse(b) for b in node.bases)
            kw = "enum" if enum else "interface" if k == "Port" else "class"
            L.append(f"  {kw} {c} <<{'enumeration' if enum else k}>> {{")
            if enum:
                L += [f"    {s.targets[0].id}" for s in node.body if isinstance(s, ast.Assign)]
            elif k == "Domain":
                fs = {}
                for cc in lineage(c):
                    for s in C[cc][1].body:
                        if isinstance(s, ast.AnnAssign) and not s.target.id.startswith("_") and "ClassVar" not in ast.unparse(s.annotation): fs.setdefault(s.target.id, ast.unparse(s.annotation))
                if not fs:
                    for cc in lineage(c):
                        for m in C[cc][1].body:
                            if isinstance(m, FN) and m.name == "__init__":
                                for a in m.args.args + m.args.kwonlyargs:
                                    if a.arg != "self" and a.annotation: fs.setdefault(a.arg, ast.unparse(a.annotation))
                items = list(fs.items())
                L += [f"    {a} : {short(t, 22)}" for a, t in items[:maxf]]
                if len(items) > maxf: L.append(f"    … và {len(items) - maxf} thuộc tính khác")
            if not enum:
                ms = methods(c)
                pub = [m for n, m in ms.items() if not n.startswith("_") and not any("property" in ast.unparse(d) or "validator" in ast.unparse(d) for d in m.decorator_list)]
                if k in ("Port", "Adapter") and users:
                    used = called(users, c)
                    if k == "Adapter":
                        used = set().union(*[called(users, b) for b in lineage(c)] or [set()])
                    pub = [m for m in pub if m.name in used] or (pub if k == "Port" else [])
                if k == "Domain": pub = [m for m in pub if m.name in {x.name for x in C[c][1].body if isinstance(x, FN)}]
                L += ["    " + sig(m) for m in pub[:maxm]]
                if len(pub) > maxm: L.append(f"    {{method}} … và {len(pub) - maxm} phương thức khác")
            L.append("  }")
        L.append("}")
    rel = set()
    for c, k in kind.items():
        for b in lineage(c)[1:]:
            if b in kind: rel.add((c, "..|>" if kind[b] == "Port" else "--|>", b))
        ts = " ".join(deps(c).values())
        for o in kind:
            is_enum = any("Enum" in ast.unparse(b) for b in C[o][1].bases)
            if is_enum and k != "Domain": continue
            if not domdep and k == "Domain" and kind[o] == "Domain" and not re.search(rf"\b{o}\b", ts): continue
            if o == c or any(r[0] == c and r[2] == o for r in rel): continue
            if re.search(rf"\b{o}\b", ts): rel.add((c, "o--" if k == "Domain" else "-->", o))
            elif o in refs(c) and k in ("UseCase", "Service", "Domain", "Adapter") and kind[o] in ("Domain", "Service", "UseCase") and not is_enum: rel.add((c, "..>", o))
    for o in kind:  # lớp miền chỉ xuất hiện trong chữ ký của port
        if kind[o] == "Domain" and not any(o in (a, b) for a, _, b in rel):
            for c, k in kind.items():
                if k == "Port" and re.search(rf"\b{o}\b", ast.unparse(C[c][1])): rel.add((c, "..>", o))
    L += [f"{a} {r} {b}" for a, r, b in sorted(rel)] + list(extra) + ["@enduml"]
    open(f"{OUT}/{name}.puml", "w").write("\n".join(L) + "\n")
    for c in kind:
        if not any(c in (a, b) for a, _, b in rel) and c not in " ".join(extra): print("  lớp không có quan hệ:", name, c)
    print(name, len(kind), "lớp", len(rel), "quan hệ")

U, P, S, D, A = "UseCase", "Port", "Service", "Domain", "Adapter"
draw("lop-01-account-xac-thuc", [
    (U, "account.application.use_cases", ["VerifyRegisterOtpUseCase", "LoginUseCase", "RefreshTokenUseCase", "ConfirmPasswordResetUseCase"]),
    (P, "account.application.ports", ["UserRepositoryPort", "OtpRepositoryPort", "TokenProviderPort", "RefreshTokenRepositoryPort"]),
    (D, "account.domain", ["User", "PasswordHasher"]),
    (A, "account.infrastructure", ["SqlAlchemyUserRepository", "JwtTokenProvider", "RefreshTokenRepository"])],
    extra=["SqlAlchemyUserRepository ..|> UserRepositoryPort", "JwtTokenProvider ..|> TokenProviderPort", "RefreshTokenRepository ..|> RefreshTokenRepositoryPort"])
draw("lop-02a-account-thoi-gian-ranh", [
    (U, "account.application", ["UpdateAvailabilityUseCase", "GetAvailabilityUseCase"]),
    (P, "account.application.ports", ["AvailabilityRepositoryPort"]),
    (D, "account.domain", ["AvailabilityProfile", "WeeklySchedule", "DaySchedule", "TimeSlot", "HybridAvailabilityRuleEngine"])], direction="", domdep=False,
    extra=["AvailabilityProfile ..> HybridAvailabilityRuleEngine : ủy quyền kiểm tra"])
draw("lop-02b-account-bo-nho", [
    (U, "account.application.use_cases", ["ListLearnerMemoryUseCase", "UpdateLearnerMemoryUseCase", "ResetLearnerMemoryUseCase", "AggregateSrlProfileUseCase"]),
    (P, "account.application.ports", ["LearnerMemoryRepositoryPort", "LearnerProfileRepositoryPort"]),
    (D, "account.domain", ["LearnerMemoryItem", "LearnerConceptMastery"])], domdep=False)
draw("lop-03-account-thanh-toan", [
    (U, "account.application.use_cases", ["CreateBillingCheckoutUseCase", "SettlePaymentTransactionUseCase", "AdminGatewayReconcileUseCase", "DowngradeExpiredPremiumUsersUseCase"]),
    (P, "account.application.ports", ["PaymentTransactionRepositoryPort", "PaymentGatewayRegistryPort", "PaymentGatewayPort", "BillingCatalogPort", "UserRepositoryPort"]),
    (D, "account.domain", ["PaymentTransaction"]),
    (A, "account.infrastructure (Strategy + Registry)", ["ConfiguredPaymentGatewayRegistry", "PayOSPaymentAdapter", "SqlAlchemyPaymentTransactionRepository"])])
draw("lop-04-planning-muc-tieu-cot-moc", [
    (U, "planning.application.use_cases", ["CreateGoalAndRoadmapUseCase", "GenerateClarificationQuestionsUseCase", "ExecuteMilestoneGenerationUseCase", "ApproveMilestonesUseCase"]),
    (S, "planning.application.services", ["InformationGapAnalyzer", "GetEffectiveAvailabilityUseCase"]),
    (P, "planning.application.ports", ["GoalRepositoryPort", "RoadmapRepositoryPort", "MilestoneRepositoryPort"]),
    (D, "planning.domain", ["Goal", "Roadmap", "Milestone", "MilestoneStatus"])])
draw("lop-05a-planning-sinh-de-xuat", [
    (U, "planning.application.use_cases", ["ExecuteScheduleProposalGenerationUseCase"]),
    (S, "planning.application.services", ["MilestoneScopedTaskDecomposer", "ProposalValidationGateOrchestrator"]),
    (P, "planning.application.ports", ["ScheduleProposalRepositoryPort", "MilestoneRepositoryPort"]),
    (D, "domain", ["ScheduleProposal", "ScheduleProposalStatus", "SpatioTemporalRuleEngine", "DagCycleValidator"])], direction="",
    extra=["ProposalValidationGateOrchestrator ..> DagCycleValidator : Tầng 2"])
draw("lop-05b-planning-ap-dung", [
    (U, "planning.application.use_cases", ["ApplyScheduleProposalUseCase", "ReoptimizeScheduleProposalUseCase", "IncrementalRevisionApplier"]),
    (P, "planning.application.ports", ["ScheduleProposalRepositoryPort", "OfficialScheduleRepositoryPort", "ScheduleBlockRepositoryPort", "ExecutionScheduleSyncPort"]),
    (D, "planning.domain", ["ScheduleProposal", "OfficialSchedule", "ScheduleBlock"])], domdep=False)
draw("lop-06-planning-tam-dung-phuc-hoi", [
    (U, "planning.application.use_cases", ["PauseRoadmapUseCase", "ResumeRoadmapUseCase", "ExecuteOverdueRecoveryUseCase"]),
    (S, "planning.application.services", ["DominoShiftOrchestrator"]),
    (P, "cổng dùng chung (public_api)", ["RoadmapRepositoryPort", "PauseRecordPort", "ScheduleChangeLogPort", "DominoShiftEnginePort", "ExecutionScheduleSyncPort"]),
    (D, "domain", ["Roadmap", "RoadmapStatus", "DominoShiftEngine"])],
    extra=["DominoShiftEngine ..|> DominoShiftEnginePort"])
draw("lop-06b-planning-kich-ban", [
    (U, "planning.application.use_cases", ["SimulateWhatIfUseCase", "InitiateResetRitualUseCase", "ExecuteResetRitualUseCase"]),
    (S, "planning.application.services", ["ScheduleScenario", "ScenarioOutcome", "RoadmapDormancyReader", "DormancyDTO", "ResetChoice"]),
    (P, "cổng dùng chung", ["ScheduleProposalRepositoryPort", "ExecutionScheduleSyncPort", "PauseRecordPort", "QuotaFacadePort", "SseJobPort"])],
    extra=["ExecuteResetRitualUseCase ..> ScheduleScenario : build_reset_scenario()"])
draw("lop-07b-execution-chia-nho", [
    (U, "execution.application.use_cases", ["SuggestMicroStepsUseCase", "SplitTaskUseCase"]),
    (P, "cổng dùng chung", ["TaskRepositoryPort", "PlanningExecutionBridgePort", "ScheduleChangeLogPort", "LLMProviderPort", "QuotaFacadePort"]),
    (D, "execution.domain", ["Task", "TaskDependency", "StudySlot"])])
draw("lop-07-execution-nhiem-vu", [
    (U, "execution.application.use_cases", ["GetTodayFocusUseCase", "RescheduleTaskUseCase", "CompleteTaskUseCase", "AddTaskDependencyUseCase", "GetBacklogTasksUseCase"]),
    (P, "execution.application.ports", ["TaskRepositoryPort", "PlanningExecutionBridgePort"]),
    (D, "execution.domain", ["Task", "TaskStatus", "TaskDependency", "BacklogPriorityRanker", "DagCycleValidator"])])
draw("lop-08-execution-phien-hoc", [
    (U, "execution.application.use_cases", ["StartStudySessionUseCase", "HeartbeatStudySessionUseCase", "FinalizeStudySessionUseCase", "ResolvePendingTakeawayUseCase"]),
    (P, "execution.application.ports", ["StudySessionRepositoryPort", "TaskRepositoryPort"]),
    (D, "execution.domain", ["StudySession", "SessionStatus", "SessionTask", "StudyNote", "DailyCheckin", "TakeawayGuard"])])
draw("lop-09-evaluation-kiem-tra", [
    (U, "evaluation.application.use_cases", ["GenerateMilestoneProofUseCase", "SubmitMilestoneProofUseCase"]),
    (P, "cổng", ["EvaluationIntelligenceRepositoryPort", "MilestoneEvidenceQueryPort", "MilestoneOwnershipQueryPort"]),
    (D, "evaluation.domain", ["MilestoneProof", "ProveAttemptPolicy", "ProveScoringPolicy", "ProvePolicyConfig", "ProveVerdict", "ProveVerdictStatus"])])
draw("lop-10-evaluation-danh-gia", [
    (U, "evaluation.application.use_cases", ["GenerateWeeklyReviewUseCase", "GenerateMonthlyReviewUseCase", "RunScheduledPeriodicReviewsUseCase"]),
    (S, "đường ống dùng chung", ["_PeriodicReviewPipeline"]),
    (P, "cổng", ["EvaluationIntelligenceRepositoryPort", "WeeklyExecutionMetricsQueryPort"]),
    (D, "evaluation.domain", ["WeeklyReview", "ReviewInsights", "QuantitativeFaithfulnessValidator"])])
draw("lop-11-ai-harness", [
    (S, "shared_kernel.application.harness", ["AIExecutionManager", "ContextEngine", "PromptRegistry", "OutputEngine", "ToolRegistry", "AIConfigResolver"]),
    (S, "planning.application.services", ["RoadmapContextBuilder", "KnowledgeToolDispatcher"]),
    (P, "cổng", ["LLMProviderPort", "AIQuotaPort", "WorkflowRepositoryPort"]),
    (A, "shared_kernel.infrastructure", ["CircuitBreakingLLMProvider", "LiteLLMAdapter", "SqlAlchemyWorkflowRepository", "QuotaFacadeAdapter"])],
    extra=["KnowledgeToolDispatcher ..> ToolRegistry : đăng ký công cụ", "CircuitBreakingLLMProvider o-- LLMProviderPort : bọc", "QuotaFacadeAdapter ..> AIQuotaPort : dùng làm quota adapter", 'note bottom of AIConfigResolver : provider_config_runtime.py gọi để chọn\\ncấu hình AI đang hiệu lực', 'note bottom of PromptRegistry : roadmap_skills.py và evaluation/prompts.py\\nđăng ký prompt có phiên bản'])
draw("lop-12-uow-outbox", [
    (P, "shared_kernel.application", ["AsyncUnitOfWork", "OutboxRepositoryPort", "EmbeddingProviderPort"]),
    (D, "shared_kernel.domain", ["AggregateRoot", "Entity", "DomainEvent"]),
    (A, "shared_kernel.infrastructure", ["SqlAlchemyUnitOfWork", "SqlAlchemyOutboxRepository", "LiteLLMEmbeddingAdapter", "LocalEmbeddingAdapter"])])
