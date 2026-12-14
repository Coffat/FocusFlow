# Whitebox: CFG, basis paths và định nghĩa–sử dụng biến

Nguồn: snapshot code hiện tại. CFG ở mức statement: mỗi if là một predicate; AND/OR/ternary/comprehension nằm trong node, chưa mở thành condition graph. Call và exception từ callee không mở rộng. E−N+2 áp dụng đồ thị liên thông một entry/exit này, không thay số đo branch coverage của coverage.py.

Các đường dưới đây là đường cấu trúc của CFG, không mặc nhiên khả thi. Khi chưa có dữ liệu kích hoạt và execution trace tương ứng, ghi NOT VERIFIED; không tuyên bố basis-path coverage 100%. Các engine lớn, vòng lặp và async exception được kiểm qua automated inventory/golden/property tests; chưa có CFG thủ công đầy đủ cho chúng.

## DailyCheckin.__post_init__

Nguồn `backend/src/execution/domain/models/study_session.py:276`. N=6; E=7; V(G)=E−N+2=3.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L282: if self.focus_level is not None and (not 1 &lt;= self.focus_level &lt;= 5)"]
  N3["L283: raise ExecutionDomainError(message='Mức độ tập trung phải từ 1 đến 5.', code='INVALID_CHECKIN_VALUE')"]
  N4["L277: if self.perceived_difficulty is not None and (not 1 &lt;= self.perceived_difficulty &lt;= 5)"]
  N5["L278: raise ExecutionDomainError(message='Độ khó cảm nhận phải từ 1 đến 5.', code='INVALID_CHECKIN_VALUE')"]
  N3 --> N1
  N2 -->|T| N3
  N2 -->|F| N1
  N5 --> N1
  N4 -->|T| N5
  N4 -->|F| N2
  N0 --> N4
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N4 → N5 → N1 | WB-PATH-011 (PASS) |
| P2 | N0 → N4 → N2 → N3 → N1 | WB-PATH-012 (PASS) |
| P3 | N0 → N4 → N2 → N1 | WB-PATH-013 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-011 | `[0, 3]` | `ExecutionDomainError` | `ExecutionDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-011]` |
| WB-PATH-012 | `[3, 6]` | `ExecutionDomainError` | `ExecutionDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-012]` |
| WB-PATH-013 | `[1, 5]` | `None` | `None` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-013]` |

Định nghĩa tại entry: ['self']

Định nghĩa local/attribute (biến, dòng): []

Sử dụng (biến/thuộc tính, dòng): [('ExecutionDomainError', 278), ('ExecutionDomainError', 283), ('self', 277), ('self', 282), ('self.focus_level', 282), ('self.perceived_difficulty', 277)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## StudySession._resolve_actual_minutes

Nguồn `backend/src/execution/domain/models/study_session.py:417`. N=9; E=10; V(G)=E−N+2=3.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L429: return reported_minutes"]
  N3["L424: if not 0 &lt;= reported_minutes &lt;= maximum"]
  N4["L425: raise ExecutionDomainError(message=f'Thời lượng ghi nhận phải từ 0 đến {maximum} phút.', code='INVALID_SESSION_DURATION')"]
  N5["L421: maximum = min(MAX_REPORTED_SESSION_MINUTES, elapsed_minutes + _SESSION_CLOCK_TOLERANCE_MINUTES)"]
  N6["L419: if reported_minutes is None"]
  N7["L420: return elapsed_minutes"]
  N8["L418: elapsed_minutes = max(0, int((now - self.started_at).total_seconds() // 60))"]
  N2 --> N1
  N4 --> N1
  N3 -->|T| N4
  N3 -->|F| N2
  N5 --> N3
  N7 --> N1
  N6 -->|T| N7
  N6 -->|F| N5
  N8 --> N6
  N0 --> N8
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N8 → N6 → N7 → N1 | WB-PATH-007 (PASS) |
| P2 | N0 → N8 → N6 → N5 → N3 → N4 → N1 | WB-PATH-009 (PASS), WB-PATH-010 (PASS) |
| P3 | N0 → N8 → N6 → N5 → N3 → N2 → N1 | WB-PATH-008 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-007 | `[10, None]` | `10` | `10` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-007]` |
| WB-PATH-008 | `[10, 15]` | `15` | `15` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-008]` |
| WB-PATH-009 | `[10, 16]` | `ExecutionDomainError` | `ExecutionDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-009]` |
| WB-PATH-010 | `[10, -1]` | `ExecutionDomainError` | `ExecutionDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-010]` |

Định nghĩa tại entry: ['self', 'now', 'reported_minutes']

Định nghĩa local/attribute (biến, dòng): [('elapsed_minutes', 418), ('maximum', 421)]

Sử dụng (biến/thuộc tính, dòng): [('(now - self.started_at).total_seconds', 418), ('ExecutionDomainError', 425), ('MAX_REPORTED_SESSION_MINUTES', 422), ('_SESSION_CLOCK_TOLERANCE_MINUTES', 422), ('datetime', 417), ('elapsed_minutes', 420), ('elapsed_minutes', 422), ('int', 417), ('int', 418), ('max', 418), ('maximum', 424), ('maximum', 426), ('min', 421), ('now', 418), ('reported_minutes', 419), ('reported_minutes', 424), ('reported_minutes', 429), ('self', 418), ('self.started_at', 418)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## StudySession.evaluate_early_stop_status

Nguồn `backend/src/execution/domain/models/study_session.py:431`. N=11; E=14; V(G)=E−N+2=5.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L447: return SessionStatus.CANCELLED"]
  N3["L445: if self.actual_minutes &gt;= MVS_MIN_QUALIFYING_MINUTES and has_valid_takeaway"]
  N4["L446: return SessionStatus.PARTIAL_COMPLETED"]
  N5["L440: if self.session_mode == SessionMode.STANDARD"]
  N6["L443: return SessionStatus.CANCELLED"]
  N7["L441: if self.actual_minutes &gt;= STANDARD_PARTIAL_RATIO * self.planned_minutes"]
  N8["L442: return SessionStatus.PARTIAL_COMPLETED"]
  N9["L438: if has_completed_task"]
  N10["L439: return SessionStatus.PARTIAL_COMPLETED"]
  N2 --> N1
  N4 --> N1
  N3 -->|T| N4
  N3 -->|F| N2
  N6 --> N1
  N8 --> N1
  N7 -->|T| N8
  N7 -->|F| N6
  N5 -->|T| N7
  N5 -->|F| N3
  N10 --> N1
  N9 -->|T| N10
  N9 -->|F| N5
  N0 --> N9
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N9 → N10 → N1 | WB-PATH-001 (PASS) |
| P2 | N0 → N9 → N5 → N7 → N8 → N1 | WB-PATH-002 (PASS) |
| P3 | N0 → N9 → N5 → N7 → N6 → N1 | WB-PATH-003 (PASS) |
| P4 | N0 → N9 → N5 → N3 → N4 → N1 | WB-PATH-004 (PASS) |
| P5 | N0 → N9 → N5 → N3 → N2 → N1 | WB-PATH-005 (PASS), WB-PATH-006 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-001 | `['STANDARD', 0, True, False]` | `PARTIAL_COMPLETED` | `PARTIAL_COMPLETED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-001]` |
| WB-PATH-002 | `['STANDARD', 30, False, False]` | `PARTIAL_COMPLETED` | `PARTIAL_COMPLETED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-002]` |
| WB-PATH-003 | `['STANDARD', 29, False, True]` | `CANCELLED` | `CANCELLED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-003]` |
| WB-PATH-004 | `['MVS', 10, False, True]` | `PARTIAL_COMPLETED` | `PARTIAL_COMPLETED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-004]` |
| WB-PATH-005 | `['MVS', 9, False, True]` | `CANCELLED` | `CANCELLED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-005]` |
| WB-PATH-006 | `['MVS', 10, False, False]` | `CANCELLED` | `CANCELLED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-006]` |

Định nghĩa tại entry: ['self', 'has_completed_task', 'has_valid_takeaway']

Định nghĩa local/attribute (biến, dòng): []

Sử dụng (biến/thuộc tính, dòng): [('MVS_MIN_QUALIFYING_MINUTES', 445), ('STANDARD_PARTIAL_RATIO', 441), ('SessionMode', 440), ('SessionMode.STANDARD', 440), ('SessionStatus', 436), ('SessionStatus', 439), ('SessionStatus', 442), ('SessionStatus', 443), ('SessionStatus', 446), ('SessionStatus', 447), ('SessionStatus.CANCELLED', 443), ('SessionStatus.CANCELLED', 447), ('SessionStatus.PARTIAL_COMPLETED', 439), ('SessionStatus.PARTIAL_COMPLETED', 442), ('SessionStatus.PARTIAL_COMPLETED', 446), ('bool', 434), ('bool', 435), ('has_completed_task', 438), ('has_valid_takeaway', 445), ('self', 440), ('self', 441), ('self', 445), ('self.actual_minutes', 441), ('self.actual_minutes', 445), ('self.planned_minutes', 441), ('self.session_mode', 440)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task._validate_duration

Nguồn `backend/src/execution/domain/models/task.py:95`. N=4; E=4; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L96: if not MANUAL_TASK_MIN_MINUTES &lt;= int(minutes) &lt;= MANUAL_TASK_MAX_MINUTES"]
  N3["L97: raise InvalidTaskDurationError()"]
  N3 --> N1
  N2 -->|T| N3
  N2 -->|F| N1
  N0 --> N2
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N2 → N3 → N1 | WB-PATH-021 (PASS), WB-PATH-024 (PASS) |
| P2 | N0 → N2 → N1 | WB-PATH-022 (PASS), WB-PATH-023 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-021 | `[14]` | `InvalidTaskDurationError` | `InvalidTaskDurationError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-021]` |
| WB-PATH-022 | `[15]` | `None` | `None` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-022]` |
| WB-PATH-023 | `[240]` | `None` | `None` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-023]` |
| WB-PATH-024 | `[241]` | `InvalidTaskDurationError` | `InvalidTaskDurationError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-024]` |

Định nghĩa tại entry: ['minutes']

Định nghĩa local/attribute (biến, dòng): []

Sử dụng (biến/thuộc tính, dòng): [('InvalidTaskDurationError', 97), ('MANUAL_TASK_MAX_MINUTES', 96), ('MANUAL_TASK_MIN_MINUTES', 96), ('int', 95), ('int', 96), ('minutes', 96), ('staticmethod', 94)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task._validate_time_bounds

Nguồn `backend/src/execution/domain/models/task.py:100`. N=6; E=7; V(G)=E−N+2=3.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L109: if start is not None and end is not None and (end &lt;= start)"]
  N3["L110: raise ExecutionDomainError(message='Giờ kết thúc phải sau giờ bắt đầu.', code='INVALID_TASK_TIME_BOUNDS')"]
  N4["L104: if (start is None) != (end is None)"]
  N5["L105: raise ExecutionDomainError(message='Cần cung cấp đồng thời cả giờ bắt đầu và giờ kết thúc.', code='INVALID_TASK_TIME_BOUNDS')"]
  N3 --> N1
  N2 -->|T| N3
  N2 -->|F| N1
  N5 --> N1
  N4 -->|T| N5
  N4 -->|F| N2
  N0 --> N4
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N4 → N5 → N1 | WB-PATH-026 (PASS) |
| P2 | N0 → N4 → N2 → N3 → N1 | WB-PATH-027 (PASS) |
| P3 | N0 → N4 → N2 → N1 | WB-PATH-025 (PASS), WB-PATH-028 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-025 | `[None, None]` | `None` | `None` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-025]` |
| WB-PATH-026 | `[0, None]` | `ExecutionDomainError` | `ExecutionDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-026]` |
| WB-PATH-027 | `[0, 0]` | `ExecutionDomainError` | `ExecutionDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-027]` |
| WB-PATH-028 | `[0, 60]` | `None` | `None` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-028]` |

Định nghĩa tại entry: ['start', 'end']

Định nghĩa local/attribute (biến, dòng): []

Sử dụng (biến/thuộc tính, dòng): [('ExecutionDomainError', 105), ('ExecutionDomainError', 110), ('datetime', 101), ('datetime', 102), ('end', 104), ('end', 109), ('start', 104), ('start', 109), ('staticmethod', 99)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task.is_overdue

Nguồn `backend/src/execution/domain/models/task.py:115`. N=3; E=2; V(G)=E−N+2=1.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L117: return self.status in (TaskStatus.TODO, TaskStatus.IN_PROGRESS) and self.scheduled_date is not None and (self.scheduled_date &lt; today)"]
  N2 --> N1
  N0 --> N2
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N2 → N1 | WB-PATH-014 (PASS), WB-PATH-015 (PASS), WB-PATH-016 (PASS), WB-PATH-017 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-014 | `['TODO', -1]` | `True` | `True` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-014]` |
| WB-PATH-015 | `['TODO', 0]` | `False` | `False` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-015]` |
| WB-PATH-016 | `['COMPLETED', -1]` | `False` | `False` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-016]` |
| WB-PATH-017 | `['TODO', None]` | `False` | `False` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-017]` |

Định nghĩa tại entry: ['self', 'today']

Định nghĩa local/attribute (biến, dòng): []

Sử dụng (biến/thuộc tính, dòng): [('TaskStatus', 118), ('TaskStatus.IN_PROGRESS', 118), ('TaskStatus.TODO', 118), ('bool', 115), ('date', 115), ('self', 118), ('self', 119), ('self', 120), ('self.scheduled_date', 119), ('self.scheduled_date', 120), ('self.status', 118), ('today', 120)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task.is_stalled

Nguồn `backend/src/execution/domain/models/task.py:123`. N=3; E=2; V(G)=E−N+2=1.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L125: return self.reschedule_count &gt;= STALLED_RESCHEDULE_THRESHOLD"]
  N2 --> N1
  N0 --> N2
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N2 → N1 | WB-PATH-018 (PASS), WB-PATH-019 (PASS), WB-PATH-020 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-018 | `[2]` | `False` | `False` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-018]` |
| WB-PATH-019 | `[3]` | `True` | `True` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-019]` |
| WB-PATH-020 | `[4]` | `True` | `True` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-020]` |

Định nghĩa tại entry: ['self']

Định nghĩa local/attribute (biến, dòng): []

Sử dụng (biến/thuộc tính, dòng): [('STALLED_RESCHEDULE_THRESHOLD', 125), ('bool', 123), ('self', 125), ('self.reschedule_count', 125)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task.mark_in_progress

Nguồn `backend/src/execution/domain/models/task.py:155`. N=6; E=6; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L161: self.updated_at = now"]
  N3["L160: self.status = TaskStatus.IN_PROGRESS"]
  N4["L156: if self.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)"]
  N5["L157: raise InvalidTaskStateError('Không thể bắt đầu phiên học cho nhiệm vụ đã hoàn thành hoặc đã hủy.')"]
  N2 --> N1
  N3 --> N2
  N5 --> N1
  N4 -->|T| N5
  N4 -->|F| N3
  N0 --> N4
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N4 → N5 → N1 | WB-PATH-030 (PASS) |
| P2 | N0 → N4 → N3 → N2 → N1 | WB-PATH-029 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-029 | `['TODO']` | `IN_PROGRESS` | `IN_PROGRESS` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-029]` |
| WB-PATH-030 | `['COMPLETED']` | `InvalidTaskStateError` | `InvalidTaskStateError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-030]` |

Định nghĩa tại entry: ['self', 'now']

Định nghĩa local/attribute (biến, dòng): [('self.status', 160), ('self.updated_at', 161)]

Sử dụng (biến/thuộc tính, dòng): [('InvalidTaskStateError', 157), ('TaskStatus', 156), ('TaskStatus', 160), ('TaskStatus.CANCELLED', 156), ('TaskStatus.COMPLETED', 156), ('TaskStatus.IN_PROGRESS', 160), ('datetime', 155), ('now', 161), ('self', 156), ('self', 160), ('self', 161), ('self.status', 156)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task.complete

Nguồn `backend/src/execution/domain/models/task.py:163`. N=8; E=8; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L169: self.updated_at = now"]
  N3["L168: self.reschedule_count = 0"]
  N4["L167: self.completed_at = now"]
  N5["L166: self.status = TaskStatus.COMPLETED"]
  N6["L164: if self.status == TaskStatus.CANCELLED"]
  N7["L165: raise InvalidTaskStateError('Không thể hoàn thành nhiệm vụ đã bị hủy.')"]
  N2 --> N1
  N3 --> N2
  N4 --> N3
  N5 --> N4
  N7 --> N1
  N6 -->|T| N7
  N6 -->|F| N5
  N0 --> N6
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N6 → N7 → N1 | WB-PATH-032 (PASS) |
| P2 | N0 → N6 → N5 → N4 → N3 → N2 → N1 | WB-PATH-031 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-031 | `['TODO']` | `COMPLETED` | `COMPLETED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-031]` |
| WB-PATH-032 | `['CANCELLED']` | `InvalidTaskStateError` | `InvalidTaskStateError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-032]` |

Định nghĩa tại entry: ['self', 'now']

Định nghĩa local/attribute (biến, dòng): [('self.completed_at', 167), ('self.reschedule_count', 168), ('self.status', 166), ('self.updated_at', 169)]

Sử dụng (biến/thuộc tính, dòng): [('InvalidTaskStateError', 165), ('TaskStatus', 164), ('TaskStatus', 166), ('TaskStatus.CANCELLED', 164), ('TaskStatus.COMPLETED', 166), ('datetime', 163), ('now', 167), ('now', 169), ('self', 164), ('self', 166), ('self', 167), ('self', 168), ('self', 169), ('self.status', 164)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task.reopen

Nguồn `backend/src/execution/domain/models/task.py:171`. N=7; E=7; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L176: self.updated_at = now"]
  N3["L175: self.completed_at = None"]
  N4["L174: self.status = TaskStatus.TODO"]
  N5["L172: if self.status != TaskStatus.COMPLETED"]
  N6["L173: raise InvalidTaskStateError('Chỉ có thể mở lại nhiệm vụ đã hoàn thành.')"]
  N2 --> N1
  N3 --> N2
  N4 --> N3
  N6 --> N1
  N5 -->|T| N6
  N5 -->|F| N4
  N0 --> N5
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N5 → N6 → N1 | WB-PATH-034 (PASS) |
| P2 | N0 → N5 → N4 → N3 → N2 → N1 | WB-PATH-033 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-033 | `['COMPLETED']` | `TODO` | `TODO` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-033]` |
| WB-PATH-034 | `['TODO']` | `InvalidTaskStateError` | `InvalidTaskStateError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-034]` |

Định nghĩa tại entry: ['self', 'now']

Định nghĩa local/attribute (biến, dòng): [('self.completed_at', 175), ('self.status', 174), ('self.updated_at', 176)]

Sử dụng (biến/thuộc tính, dòng): [('InvalidTaskStateError', 173), ('TaskStatus', 172), ('TaskStatus', 174), ('TaskStatus.COMPLETED', 172), ('TaskStatus.TODO', 174), ('datetime', 171), ('now', 176), ('self', 172), ('self', 174), ('self', 175), ('self', 176), ('self.status', 172)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task.return_to_backlog

Nguồn `backend/src/execution/domain/models/task.py:178`. N=9; E=9; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L187: self.updated_at = now"]
  N3["L186: self.scheduled_end = None"]
  N4["L185: self.scheduled_start = None"]
  N5["L184: self.scheduled_date = None"]
  N6["L183: self.status = TaskStatus.TODO"]
  N7["L179: if self.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)"]
  N8["L180: raise InvalidTaskStateError('Không thể đưa nhiệm vụ đã hoàn thành hoặc đã hủy về danh sách chờ.')"]
  N2 --> N1
  N3 --> N2
  N4 --> N3
  N5 --> N4
  N6 --> N5
  N8 --> N1
  N7 -->|T| N8
  N7 -->|F| N6
  N0 --> N7
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N7 → N8 → N1 | WB-PATH-036 (PASS) |
| P2 | N0 → N7 → N6 → N5 → N4 → N3 → N2 → N1 | WB-PATH-035 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-035 | `['IN_PROGRESS']` | `TODO` | `TODO` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-035]` |
| WB-PATH-036 | `['COMPLETED']` | `InvalidTaskStateError` | `InvalidTaskStateError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-036]` |

Định nghĩa tại entry: ['self', 'now']

Định nghĩa local/attribute (biến, dòng): [('self.scheduled_date', 184), ('self.scheduled_end', 186), ('self.scheduled_start', 185), ('self.status', 183), ('self.updated_at', 187)]

Sử dụng (biến/thuộc tính, dòng): [('InvalidTaskStateError', 180), ('TaskStatus', 179), ('TaskStatus', 183), ('TaskStatus.CANCELLED', 179), ('TaskStatus.COMPLETED', 179), ('TaskStatus.TODO', 183), ('datetime', 178), ('now', 187), ('self', 179), ('self', 183), ('self', 184), ('self', 185), ('self', 186), ('self', 187), ('self.status', 179)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## Task.cancel

Nguồn `backend/src/execution/domain/models/task.py:233`. N=10; E=10; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L241: self.updated_at = now"]
  N3["L240: self.official_schedule_id = None"]
  N4["L239: self.scheduled_end = None"]
  N5["L238: self.scheduled_start = None"]
  N6["L237: self.scheduled_date = None"]
  N7["L236: self.status = TaskStatus.CANCELLED"]
  N8["L234: if self.status == TaskStatus.COMPLETED"]
  N9["L235: raise InvalidTaskStateError('Không thể hủy nhiệm vụ đã hoàn thành.')"]
  N2 --> N1
  N3 --> N2
  N4 --> N3
  N5 --> N4
  N6 --> N5
  N7 --> N6
  N9 --> N1
  N8 -->|T| N9
  N8 -->|F| N7
  N0 --> N8
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N8 → N9 → N1 | WB-PATH-038 (PASS) |
| P2 | N0 → N8 → N7 → N6 → N5 → N4 → N3 → N2 → N1 | WB-PATH-037 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-037 | `['TODO']` | `CANCELLED` | `CANCELLED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-037]` |
| WB-PATH-038 | `['COMPLETED']` | `InvalidTaskStateError` | `InvalidTaskStateError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-038]` |

Định nghĩa tại entry: ['self', 'now']

Định nghĩa local/attribute (biến, dòng): [('self.official_schedule_id', 240), ('self.scheduled_date', 237), ('self.scheduled_end', 239), ('self.scheduled_start', 238), ('self.status', 236), ('self.updated_at', 241)]

Sử dụng (biến/thuộc tính, dòng): [('InvalidTaskStateError', 235), ('TaskStatus', 234), ('TaskStatus', 236), ('TaskStatus.CANCELLED', 236), ('TaskStatus.COMPLETED', 234), ('datetime', 233), ('now', 241), ('self', 234), ('self', 236), ('self', 237), ('self', 238), ('self', 239), ('self', 240), ('self', 241), ('self.status', 234)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## ScheduleProposal.mark_applied

Nguồn `backend/src/planning/domain/models/schedule.py:123`. N=7; E=7; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L131: self.updated_at = now"]
  N3["L130: self.applied_at = now"]
  N4["L129: self.status = ScheduleProposalStatus.APPLIED"]
  N5["L124: if self.status != ScheduleProposalStatus.DRAFT"]
  N6["L125: raise PlanningDomainError(message='Chỉ có thể áp dụng đề xuất lịch học đang ở trạng thái bản nháp.', code='INVALID_PROPOSAL_STATE_TRANSITION')"]
  N2 --> N1
  N3 --> N2
  N4 --> N3
  N6 --> N1
  N5 -->|T| N6
  N5 -->|F| N4
  N0 --> N5
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N5 → N6 → N1 | WB-PATH-040 (PASS) |
| P2 | N0 → N5 → N4 → N3 → N2 → N1 | WB-PATH-039 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-039 | `['DRAFT']` | `APPLIED` | `APPLIED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-039]` |
| WB-PATH-040 | `['APPLIED']` | `PlanningDomainError` | `PlanningDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-040]` |

Định nghĩa tại entry: ['self', 'now']

Định nghĩa local/attribute (biến, dòng): [('self.applied_at', 130), ('self.status', 129), ('self.updated_at', 131)]

Sử dụng (biến/thuộc tính, dòng): [('PlanningDomainError', 125), ('ScheduleProposalStatus', 124), ('ScheduleProposalStatus', 129), ('ScheduleProposalStatus.APPLIED', 129), ('ScheduleProposalStatus.DRAFT', 124), ('datetime', 123), ('now', 130), ('now', 131), ('self', 124), ('self', 129), ('self', 130), ('self', 131), ('self.status', 124)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## ScheduleProposal.mark_discarded

Nguồn `backend/src/planning/domain/models/schedule.py:133`. N=6; E=6; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L140: self.updated_at = now"]
  N3["L139: self.status = ScheduleProposalStatus.DISCARDED"]
  N4["L134: if self.status != ScheduleProposalStatus.DRAFT"]
  N5["L135: raise PlanningDomainError(message='Chỉ có thể hủy đề xuất lịch học đang ở trạng thái bản nháp.', code='INVALID_PROPOSAL_STATE_TRANSITION')"]
  N2 --> N1
  N3 --> N2
  N5 --> N1
  N4 -->|T| N5
  N4 -->|F| N3
  N0 --> N4
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N4 → N5 → N1 | WB-PATH-042 (PASS) |
| P2 | N0 → N4 → N3 → N2 → N1 | WB-PATH-041 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-041 | `['DRAFT']` | `DISCARDED` | `DISCARDED` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-041]` |
| WB-PATH-042 | `['APPLIED']` | `PlanningDomainError` | `PlanningDomainError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-042]` |

Định nghĩa tại entry: ['self', 'now']

Định nghĩa local/attribute (biến, dòng): [('self.status', 139), ('self.updated_at', 140)]

Sử dụng (biến/thuộc tính, dòng): [('PlanningDomainError', 135), ('ScheduleProposalStatus', 134), ('ScheduleProposalStatus', 139), ('ScheduleProposalStatus.DISCARDED', 139), ('ScheduleProposalStatus.DRAFT', 134), ('datetime', 133), ('now', 140), ('self', 134), ('self', 139), ('self', 140), ('self.status', 134)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## compute_extended_premium_expiry

Nguồn `backend/src/account/domain/services/payment_policy.py:25`. N=7; E=7; V(G)=E−N+2=2.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L41: return base + timedelta(days=duration_days)"]
  N3["L38: base = current_expires_at if current_expires_at is not None and current_expires_at &gt; now else now"]
  N4["L35: if duration_days is None"]
  N5["L36: raise InvalidPaymentPlanError(f'Gói đăng ký không hợp lệ: {plan_code}')"]
  N6["L34: duration_days = PLAN_DURATION_DAYS.get(plan_code)"]
  N2 --> N1
  N3 --> N2
  N5 --> N1
  N4 -->|T| N5
  N4 -->|F| N3
  N6 --> N4
  N0 --> N6
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N6 → N4 → N5 → N1 | WB-PATH-043 (PASS) |
| P2 | N0 → N6 → N4 → N3 → N2 → N1 | WB-PATH-044 (PASS), WB-PATH-045 (PASS), WB-PATH-046 (PASS), WB-PATH-047 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-043 | `[None, 'INVALID']` | `InvalidPaymentPlanError` | `InvalidPaymentPlanError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-043]` |
| WB-PATH-044 | `[None, 'PREMIUM_MONTHLY']` | `30` | `30` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-044]` |
| WB-PATH-045 | `[-1, 'PREMIUM_MONTHLY']` | `30` | `30` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-045]` |
| WB-PATH-046 | `[0, 'PREMIUM_MONTHLY']` | `30` | `30` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-046]` |
| WB-PATH-047 | `[1, 'PREMIUM_MONTHLY']` | `31` | `31` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-047]` |

Định nghĩa tại entry: ['current_expires_at', 'plan_code', 'now']

Định nghĩa local/attribute (biến, dòng): [('base', 38), ('duration_days', 34)]

Sử dụng (biến/thuộc tính, dòng): [('InvalidPaymentPlanError', 36), ('PLAN_DURATION_DAYS', 34), ('PLAN_DURATION_DAYS.get', 34), ('base', 41), ('current_expires_at', 39), ('datetime', 26), ('datetime', 28), ('datetime', 29), ('duration_days', 35), ('duration_days', 41), ('now', 39), ('plan_code', 34), ('plan_code', 36), ('str', 27), ('timedelta', 41)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## validate_settlement_transition

Nguồn `backend/src/account/domain/services/payment_policy.py:44`. N=18; E=24; V(G)=E−N+2=8.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L76: raise InvalidPaymentStateTransitionError(f'Không thể hoàn tất giao dịch ở trạng thái '{current_status}'.')"]
  N3["L72: if normalized in ('CANCELLED', 'FAILED') and allow_terminal_recovery"]
  N4["L75: return (False, True)"]
  N5["L73: if manual_reconcile"]
  N6["L74: return (False, False)"]
  N7["L64: if normalized == 'EXPIRED'"]
  N8["L69: raise InvalidPaymentStateTransitionError('Giao dịch đã hết hạn và không được phép ghi nhận thanh toán trễ.')"]
  N9["L67: if allow_late_expired"]
  N10["L68: return (False, True)"]
  N11["L65: if manual_reconcile"]
  N12["L66: return (False, False)"]
  N13["L62: if normalized == 'PENDING'"]
  N14["L63: return (False, False)"]
  N15["L60: if normalized == 'PAID'"]
  N16["L61: return (True, False)"]
  N17["L59: normalized = (current_status or '').strip().upper()"]
  N2 --> N1
  N4 --> N1
  N6 --> N1
  N5 -->|T| N6
  N5 -->|F| N4
  N3 -->|T| N5
  N3 -->|F| N2
  N8 --> N1
  N10 --> N1
  N9 -->|T| N10
  N9 -->|F| N8
  N12 --> N1
  N11 -->|T| N12
  N11 -->|F| N9
  N7 -->|T| N11
  N7 -->|F| N3
  N14 --> N1
  N13 -->|T| N14
  N13 -->|F| N7
  N16 --> N1
  N15 -->|T| N16
  N15 -->|F| N13
  N17 --> N15
  N0 --> N17
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N17 → N15 → N16 → N1 | WB-PATH-048 (PASS) |
| P2 | N0 → N17 → N15 → N13 → N14 → N1 | WB-PATH-049 (PASS) |
| P3 | N0 → N17 → N15 → N13 → N7 → N11 → N12 → N1 | WB-PATH-050 (PASS) |
| P4 | N0 → N17 → N15 → N13 → N7 → N11 → N9 → N10 → N1 | WB-PATH-051 (PASS) |
| P5 | N0 → N17 → N15 → N13 → N7 → N11 → N9 → N8 → N1 | WB-PATH-052 (PASS) |
| P6 | N0 → N17 → N15 → N13 → N7 → N3 → N5 → N6 → N1 | WB-PATH-053 (PASS) |
| P7 | N0 → N17 → N15 → N13 → N7 → N3 → N5 → N4 → N1 | WB-PATH-054 (PASS) |
| P8 | N0 → N17 → N15 → N13 → N7 → N3 → N2 → N1 | WB-PATH-055 (PASS), WB-PATH-056 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-048 | `['PAID', True, False, False]` | `[True, False]` | `[True, False]` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-048]` |
| WB-PATH-049 | `['PENDING', True, False, False]` | `[False, False]` | `[False, False]` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-049]` |
| WB-PATH-050 | `['EXPIRED', True, True, False]` | `[False, False]` | `[False, False]` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-050]` |
| WB-PATH-051 | `['EXPIRED', True, False, False]` | `[False, True]` | `[False, True]` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-051]` |
| WB-PATH-052 | `['EXPIRED', False, False, False]` | `InvalidPaymentStateTransitionError` | `InvalidPaymentStateTransitionError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-052]` |
| WB-PATH-053 | `['CANCELLED', True, True, True]` | `[False, False]` | `[False, False]` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-053]` |
| WB-PATH-054 | `['FAILED', True, False, True]` | `[False, True]` | `[False, True]` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-054]` |
| WB-PATH-055 | `['CANCELLED', True, False, False]` | `InvalidPaymentStateTransitionError` | `InvalidPaymentStateTransitionError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-055]` |
| WB-PATH-056 | `['UNKNOWN', True, False, False]` | `InvalidPaymentStateTransitionError` | `InvalidPaymentStateTransitionError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-056]` |

Định nghĩa tại entry: ['current_status', 'allow_late_expired', 'manual_reconcile', 'allow_terminal_recovery']

Định nghĩa local/attribute (biến, dòng): [('normalized', 59)]

Sử dụng (biến/thuộc tính, dòng): [("(current_status or '').strip", 59), ("(current_status or '').strip().upper", 59), ('InvalidPaymentStateTransitionError', 69), ('InvalidPaymentStateTransitionError', 76), ('allow_late_expired', 67), ('allow_terminal_recovery', 72), ('bool', 47), ('bool', 48), ('bool', 49), ('bool', 50), ('current_status', 59), ('current_status', 77), ('manual_reconcile', 65), ('manual_reconcile', 73), ('normalized', 60), ('normalized', 62), ('normalized', 64), ('normalized', 72), ('str', 45), ('tuple', 50)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## validate_payment_amount

Nguồn `backend/src/account/domain/services/payment_policy.py:81`. N=9; E=11; V(G)=E−N+2=4.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L96: if actual_vnd != expected_vnd"]
  N3["L97: raise PaymentAmountMismatchError(f'Số tiền nhận được ({actual_vnd} VND) không khớp số tiền đơn hàng ({expected_vnd} VND).')"]
  N4["L91: if normalized_currency != 'VND'"]
  N5["L92: raise PaymentAmountMismatchError(f'Đơn vị tiền tệ '{currency}' không hợp lệ; hệ thống chỉ chấp nhận VND.')"]
  N6["L90: normalized_currency = (currency or '').strip().upper()"]
  N7["L87: if expected_vnd &lt;= 0 or actual_vnd &lt;= 0"]
  N8["L88: raise PaymentAmountMismatchError('Số tiền thanh toán phải lớn hơn 0 VND.')"]
  N3 --> N1
  N2 -->|T| N3
  N2 -->|F| N1
  N5 --> N1
  N4 -->|T| N5
  N4 -->|F| N2
  N6 --> N4
  N8 --> N1
  N7 -->|T| N8
  N7 -->|F| N6
  N0 --> N7
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N7 → N8 → N1 | WB-PATH-057 (PASS), WB-PATH-058 (PASS) |
| P2 | N0 → N7 → N6 → N4 → N5 → N1 | WB-PATH-059 (PASS) |
| P3 | N0 → N7 → N6 → N4 → N2 → N3 → N1 | WB-PATH-060 (PASS) |
| P4 | N0 → N7 → N6 → N4 → N2 → N1 | WB-PATH-061 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-057 | `[0, 1, 'VND']` | `PaymentAmountMismatchError` | `PaymentAmountMismatchError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-057]` |
| WB-PATH-058 | `[1, 0, 'VND']` | `PaymentAmountMismatchError` | `PaymentAmountMismatchError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-058]` |
| WB-PATH-059 | `[1, 1, 'USD']` | `PaymentAmountMismatchError` | `PaymentAmountMismatchError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-059]` |
| WB-PATH-060 | `[99000, 98999, 'VND']` | `PaymentAmountMismatchError` | `PaymentAmountMismatchError` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-060]` |
| WB-PATH-061 | `[99000, 99000, 'VND']` | `None` | `None` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-061]` |

Định nghĩa tại entry: ['expected_vnd', 'actual_vnd', 'currency']

Định nghĩa local/attribute (biến, dòng): [('normalized_currency', 90)]

Sử dụng (biến/thuộc tính, dòng): [("(currency or '').strip", 90), ("(currency or '').strip().upper", 90), ('PaymentAmountMismatchError', 88), ('PaymentAmountMismatchError', 92), ('PaymentAmountMismatchError', 97), ('actual_vnd', 87), ('actual_vnd', 96), ('actual_vnd', 98), ('currency', 90), ('currency', 93), ('expected_vnd', 87), ('expected_vnd', 96), ('expected_vnd', 98), ('int', 82), ('int', 83), ('normalized_currency', 91), ('str', 84)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## HybridAvailabilityRuleEngine.validate_daily_ceiling

Nguồn `backend/src/account/domain/services/hybrid_availability_rule_engine.py:48`. N=13; E=15; V(G)=E−N+2=4.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L79: return AvailabilityValidationResult(is_valid=True, overflow_minutes=0)"]
  N3["L69: if total_minutes &gt; ceiling_minutes"]
  N4["L71: return AvailabilityValidationResult(is_valid=False, overflow_minutes=overflow, violation_reasons=(f'Tổng thời gian nhiệm vụ ({total_minutes}m) vượt quá trần cho phép ({ceiling_minutes}m) vào {day_name}.',))"]
  N5["L70: overflow = total_minutes - ceiling_minutes"]
  N6["L68: ceiling_minutes = int(day_schedule.quota_hours * 60)"]
  N7["L57: if not day_schedule or not day_schedule.enabled"]
  N8["L66: return AvailabilityValidationResult(is_valid=True)"]
  N9["L58: if total_minutes &gt; 0"]
  N10["L59: return AvailabilityValidationResult(is_valid=False, overflow_minutes=total_minutes, violation_reasons=(f'Ngày {day_name} đã tắt hoặc không có lịch học nhưng có nhiệm vụ {total_minutes} phút.',))"]
  N11["L55: day_schedule = profile.weekly_schedule.days.get(day_name)"]
  N12["L54: day_name = day_of_week.lower()"]
  N2 --> N1
  N4 --> N1
  N5 --> N4
  N3 -->|T| N5
  N3 -->|F| N2
  N6 --> N3
  N8 --> N1
  N10 --> N1
  N9 -->|T| N10
  N9 -->|F| N8
  N7 -->|T| N9
  N7 -->|F| N6
  N11 --> N7
  N12 --> N11
  N0 --> N12
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N12 → N11 → N7 → N9 → N10 → N1 | WB-PATH-063 (PASS) |
| P2 | N0 → N12 → N11 → N7 → N9 → N8 → N1 | WB-PATH-062 (PASS) |
| P3 | N0 → N12 → N11 → N7 → N6 → N3 → N5 → N4 → N1 | WB-PATH-065 (PASS) |
| P4 | N0 → N12 → N11 → N7 → N6 → N3 → N2 → N1 | WB-PATH-064 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-062 | `['missing', 0]` | `True` | `True` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-062]` |
| WB-PATH-063 | `['missing', 30]` | `False` | `False` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-063]` |
| WB-PATH-064 | `['monday', 120]` | `True` | `True` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-064]` |
| WB-PATH-065 | `['monday', 121]` | `False` | `False` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-065]` |

Định nghĩa tại entry: ['profile', 'day_of_week', 'total_minutes']

Định nghĩa local/attribute (biến, dòng): [('ceiling_minutes', 68), ('day_name', 54), ('day_schedule', 55), ('overflow', 70)]

Sử dụng (biến/thuộc tính, dòng): [('AvailabilityProfile', 49), ('AvailabilityValidationResult', 52), ('AvailabilityValidationResult', 59), ('AvailabilityValidationResult', 66), ('AvailabilityValidationResult', 71), ('AvailabilityValidationResult', 79), ('ceiling_minutes', 69), ('ceiling_minutes', 70), ('ceiling_minutes', 75), ('day_name', 55), ('day_name', 63), ('day_name', 75), ('day_of_week', 54), ('day_of_week.lower', 54), ('day_schedule', 57), ('day_schedule', 68), ('day_schedule.enabled', 57), ('day_schedule.quota_hours', 68), ('int', 51), ('int', 68), ('overflow', 73), ('profile', 55), ('profile.weekly_schedule', 55), ('profile.weekly_schedule.days', 55), ('profile.weekly_schedule.days.get', 55), ('staticmethod', 47), ('str', 50), ('total_minutes', 58), ('total_minutes', 61), ('total_minutes', 63), ('total_minutes', 69), ('total_minutes', 70), ('total_minutes', 75)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.

## HybridAvailabilityRuleEngine.calculate_remaining_capacity

Nguồn `backend/src/account/domain/services/hybrid_availability_rule_engine.py:114`. N=12; E=14; V(G)=E−N+2=4.

```mermaid
flowchart TD
  N0["ENTRY"]
  N1["EXIT"]
  N2["L133: return cls.subtract_intervals(day_schedule.time_slots, occupied_intervals)"]
  N3["L131: if not day_schedule or not day_schedule.enabled"]
  N4["L132: return []"]
  N5["L125: if profile.mode == AvailabilityMode.MODE_A"]
  N6["L129: return max(0, ceiling - allocated_minutes)"]
  N7["L128: ceiling = int(day_schedule.quota_hours * 60)"]
  N8["L126: if not day_schedule or not day_schedule.enabled"]
  N9["L127: return 0"]
  N10["L123: day_schedule = profile.weekly_schedule.days.get(day_name)"]
  N11["L122: day_name = day_of_week.lower()"]
  N2 --> N1
  N4 --> N1
  N3 -->|T| N4
  N3 -->|F| N2
  N6 --> N1
  N7 --> N6
  N9 --> N1
  N8 -->|T| N9
  N8 -->|F| N7
  N5 -->|T| N8
  N5 -->|F| N3
  N10 --> N5
  N11 --> N10
  N0 --> N11
```

| Path | Node sequence | Kiểm chứng |
|---|---|---|
| P1 | N0 → N11 → N10 → N5 → N8 → N9 → N1 | WB-PATH-066 (PASS) |
| P2 | N0 → N11 → N10 → N5 → N8 → N7 → N6 → N1 | WB-PATH-067 (PASS), WB-PATH-068 (PASS) |
| P3 | N0 → N11 → N10 → N5 → N3 → N4 → N1 | WB-PATH-069 (PASS) |
| P4 | N0 → N11 → N10 → N5 → N3 → N2 → N1 | WB-PATH-070 (PASS) |

| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |
|---|---|---|---|---|
| WB-PATH-066 | `['missing', 0, 'MODE_A']` | `0` | `0` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-066]` |
| WB-PATH-067 | `['monday', 30, 'MODE_A']` | `90` | `90` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-067]` |
| WB-PATH-068 | `['monday', 130, 'MODE_A']` | `0` | `0` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-068]` |
| WB-PATH-069 | `['missing', 0, 'MODE_B']` | `0` | `0` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-069]` |
| WB-PATH-070 | `['monday', 0, 'MODE_B']` | `120` | `120` | `backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[WB-PATH-070]` |

Định nghĩa tại entry: ['cls', 'profile', 'day_of_week', 'occupied_intervals', 'allocated_minutes']

Định nghĩa local/attribute (biến, dòng): [('ceiling', 128), ('day_name', 122), ('day_schedule', 123)]

Sử dụng (biến/thuộc tính, dòng): [('AvailabilityMode', 125), ('AvailabilityMode.MODE_A', 125), ('AvailabilityProfile', 116), ('Sequence', 118), ('TimeSlot', 120), ('allocated_minutes', 129), ('ceiling', 129), ('classmethod', 113), ('cls', 133), ('cls.subtract_intervals', 133), ('day_name', 123), ('day_of_week', 122), ('day_of_week.lower', 122), ('day_schedule', 126), ('day_schedule', 128), ('day_schedule', 131), ('day_schedule', 133), ('day_schedule.enabled', 126), ('day_schedule.enabled', 131), ('day_schedule.quota_hours', 128), ('day_schedule.time_slots', 133), ('int', 118), ('int', 119), ('int', 120), ('int', 128), ('list', 120), ('max', 129), ('occupied_intervals', 133), ('profile', 123), ('profile', 125), ('profile.mode', 125), ('profile.weekly_schedule', 123), ('profile.weekly_schedule.days', 123), ('profile.weekly_schedule.days.get', 123), ('str', 117), ('time', 118), ('tuple', 118)]

Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.
