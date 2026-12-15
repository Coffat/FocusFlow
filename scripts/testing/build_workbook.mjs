// Run with the bundled Node runtime; ARTIFACT_NODE_MODULES points to bundled packages.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';

const root = process.argv[2] || process.cwd();
const packages = process.env.ARTIFACT_NODE_MODULES;
if (!packages) throw new Error('Set ARTIFACT_NODE_MODULES to the bundled node_modules directory.');
const require = createRequire(path.join(packages, '../package.json'));
const { Workbook, SpreadsheetFile } = await import(require.resolve('@oai/artifact-tool'));
const catalog = JSON.parse(await fs.readFile(path.join(root, 'docs/testing/catalog/test-catalog.json'), 'utf8'));
const defects = JSON.parse(await fs.readFile(path.join(root, 'docs/testing/catalog/defects.json'), 'utf8'));
const cleanup = JSON.parse(await fs.readFile(path.join(root, 'docs/testing/catalog/cleanup-manifest.json'), 'utf8'));
const legacyPath = process.env.LEGACY_TEMPLATE || '/Users/vuthang/Downloads/Final testing project.xlsx';
const outputDir = path.join(root, 'docs/testing/outputs/focusflow-qa-2026-12-13');
const previews = path.join(root, 'artifacts/quality/test-audit/workbook-previews');
await fs.mkdir(outputDir, { recursive: true });
await fs.mkdir(previews, { recursive: true });
const wb = Workbook.create();
const { FileBlob } = await import(require.resolve('@oai/artifact-tool'));
const legacyWb = await SpreadsheetFile.importXlsx(await FileBlob.load(legacyPath));
const template = legacyWb.worksheets.getItem('Testcase_01');
const templateMerges = ['A1:B1','D1:E1','F1:K1','A2:B2','D2:E2','F2:G2','H2:I2','J2:K2','A4:B4','A6:B6','D6:E6','F6:G6','H6:I6','J6:K6','B8:D8','G8:K8','B9:D9','G9:K9','B10:D10','G10:K10','B11:D11','G11:K11','B12:D12','G12:K12','B13:D13','G13:K13','A14:B14','A16:A17','B16:C17','D16:E17','F16:H17','I16:K17','B18:C18','D18:E18','F18:H18','I18:K20','B19:C19','D19:E19','F19:H19','B20:C20','D20:E20','F20:H20','B21:C21','D21:E21','F21:H21','I21:K21','B22:C22','D22:E22','F22:H22','I22:K22','B23:C23','D23:E23','F23:H23','I23:K23'];
const names = ['Tong quan', 'Blackbox', 'NFR va UAT', 'Whitebox paths', 'CFG va DU', 'Truy vet', 'Truy vet UC', 'Automated tests', 'Defects', 'Don dep', 'Lan chay', 'Phan cong va Review', 'Bang chung Automation', 'Bang chung chi tiet'];
for (const name of names) wb.worksheets.add(name);
const col = index => {
  let value = index + 1;
  let result = '';
  while (value > 0) { value--; result = String.fromCharCode(65 + value % 26) + result; value = Math.floor(value / 26); }
  return result;
};

function sheetTable(name, title, headers, rows, widths, statusColumn) {
  const sheet = wb.worksheets.getItem(name);
  sheet.showGridLines = false;
  const last = col(headers.length);
  const bottom = Math.max(7, rows.length + 6);
  const used = sheet.getRange(`B2:${last}${bottom}`);
  used.format.font = { name: 'Helvetica Neue', size: 10, color: '#1F2937' };
  used.format.verticalAlignment = 'center';
  used.format.wrapText = true;
  sheet.getRange('B2').values = [[title]];
  sheet.getRange('B2').format.font = { name: 'Helvetica Neue', size: 14, bold: true, color: '#233B50' };
  sheet.getRange(`B2:${last}2`).format.borders = { bottom: { style: 'thin', color: '#B8C9D5' } };
  sheet.getRange('B2').format.rowHeight = 23;
  sheet.getRange('B2').format.wrapText = false;
  sheet.getRange('B3').values = [[name]];
  sheet.getRange('B3').format.font.color = '#64748B';
  sheet.getRange('B3').format.rowHeight = 14;
  sheet.getRange(`B6:${last}6`).values = [headers];
  sheet.getRange(`B6:${last}6`).format.fill = '#F2F2F2';
  sheet.getRange(`B6:${last}6`).format.font.bold = true;
  sheet.getRange(`B6:${last}6`).format.horizontalAlignment = 'center';
  sheet.getRange(`B6:${last}6`).format.rowHeight = 30;
  if (rows.length) sheet.getRange(`B7:${last}${bottom}`).values = rows;
  headers.forEach((_, i) => { sheet.getRange(`${col(i + 1)}2:${col(i + 1)}${bottom}`).format.columnWidth = widths[i] || 28; });
  sheet.getRange(`A1:A${bottom}`).format.columnWidth = 2.83203125;
  // Fit each authored narrative row at final widths. No source text is silently clipped.
  for (let i = 0; i < rows.length; i++) {
    const lines = Math.max(...rows[i].map((value, j) => {
      const text = value == null ? '' : String(value);
      return text.split('\n').reduce((total, line) => total + Math.max(1, Math.ceil(line.length / Math.max(10, (widths[j] || 28) - 3))), 0);
    }));
    sheet.getRange(`B${i + 7}:${last}${i + 7}`).format.rowHeight = Math.max(14, Math.min(409, 14 * lines + 6));
    if (i % 2 === 1) sheet.getRange(`B${i + 7}:${last}${i + 7}`).format.fill = '#F8FAFC';
  }
  if (rows.length) {
    const table = sheet.tables.add(`B6:${last}${bottom}`, true, name.replaceAll(' ', '') + 'Table');
    table.style = 'TableStyleLight1';
  }
  sheet.freezePanes.freezeRows(6);
  sheet.freezePanes.freezeColumns(3);
  if (statusColumn) {
    const range = sheet.getRange(`${statusColumn}7:${statusColumn}${bottom}`);
    range.dataValidation = { rule: { type: 'list', values: ['NOT RUN', 'PASS', 'FAIL', 'BLOCKED', 'SKIPPED', 'OPEN', 'FIXED', 'ERROR'] } };
    range.conditionalFormats.addCustom(`=OR(${statusColumn}7="FAIL",${statusColumn}7="OPEN",${statusColumn}7="ERROR")`, { fill: '#FEE2E2', font: { color: '#991B1B', bold: true } });
    range.conditionalFormats.addCustom(`=OR(${statusColumn}7="NOT RUN",${statusColumn}7="BLOCKED",${statusColumn}7="SKIPPED")`, { fill: '#FEF3C7', font: { color: '#854D0E' } });
  }
  return sheet;
}

const caseHeaders = ['Test Case ID', 'Yêu cầu', 'UC hiện hành', 'Tên testcase', 'Kỹ thuật', 'Ưu tiên', 'Tiền điều kiện và dữ liệu', 'Các bước thực hiện', 'Kết quả mong đợi', 'Trạng thái', 'Kết quả thực tế', 'Bằng chứng', 'Nguồn testcase', 'UC SRS cũ'];
const caseRows = cases => cases.map(c => [c.id, c.requirement, c.uc, c.title, c.technique, c.priority, c.preconditions_data, c.steps, c.expected, c.status, c.actual, c.evidence, c.source, c.legacy_uc]);
const functional = catalog.blackbox.filter(c => c.requirement.startsWith('FR-'));
const other = catalog.blackbox.filter(c => !c.requirement.startsWith('FR-'));
sheetTable('Blackbox', 'Testcase chức năng theo baseline 47 UC', caseHeaders, caseRows(functional), [38, 23, 17, 42, 22, 12, 62, 62, 90, 16, 42, 40, 55, 15], 'K');
sheetTable('NFR va UAT', 'Testcase phi chức năng và đánh giá thực tế', caseHeaders, caseRows(other), [38, 23, 17, 42, 22, 12, 62, 62, 90, 16, 42, 40, 55, 15], 'K');
const vectors = catalog.whitebox_cfg.flatMap(g => (g.witnesses || []).map(w => ({id:w.id, requirement:'WHITEBOX', uc:'Whitebox', title:`${g.symbol} — ${w.path}`, technique:'Basis path', preconditions_data:w.preconditions, steps:`Thực thi vector ${JSON.stringify(w.inputs)} qua test ${w.test}; trace node sequence.`, expected:JSON.stringify(w.expected), actual:JSON.stringify(w.actual), status:w.status, evidence:`test=${w.test}; path=${w.path}; nodes=${w.node_sequence.join(' -> ')}`, source:g.source, legacy_uc:''})));
const playwrightEvidence = [];
for(const [artifact,runLabel] of [['artifacts/quality/test-audit/e2e-latest.xml','Playwright full run'],['artifacts/quality/test-audit/e2e-signals-final.xml','Playwright retest']]){const xml=await fs.readFile(path.join(root,artifact),'utf8');for(const match of xml.matchAll(/<testcase\b([^>]*)>([\s\S]*?)<\/testcase>/g)){const attrs=Object.fromEntries([...match[1].matchAll(/([\w-]+)="([^"]*)"/g)].map(x=>[x[1],x[2]]));const body=match[2];playwrightEvidence.push([runLabel,attrs.classname||'',attrs.name||'',body.includes('<failure')?'FAIL':body.includes('<skipped')?'SKIPPED':'PASS',artifact]);}}
const backendEvidence = [];
for(const match of (await fs.readFile(path.join(root,'artifacts/quality/test-audit/integration-verified.xml'),'utf8')).matchAll(/<testcase\b([^>]*)>([\s\S]*?)<\/testcase>/g)){const attrs=Object.fromEntries([...match[1].matchAll(/([\w-]+)="([^"]*)"/g)].map(x=>[x[1],x[2]]));const body=match[2];backendEvidence.push(['Backend integration',attrs.classname||'',attrs.name||'',body.includes('<failure')?'FAIL':body.includes('<skipped')?'SKIPPED':'PASS','artifacts/quality/test-audit/integration-verified.xml']);}
sheetTable('Whitebox paths', 'Input vectors, expected outputs và đường đi đã trace', ['Vector ID', 'Hàm', 'Path', 'Dữ liệu', 'Expected', 'Actual', 'Trạng thái', 'Automated test', 'Node sequence', 'Mã nguồn', 'Tiền điều kiện'], catalog.whitebox_cfg.flatMap(g => (g.witnesses || []).map(w => [w.id,g.symbol,w.path,JSON.stringify(w.inputs),JSON.stringify(w.expected),JSON.stringify(w.actual),w.status,w.test,w.node_sequence.join(' → '),g.source,w.preconditions])), [22, 60, 12, 52, 38, 38, 16, 90, 65, 85, 90], 'H');
sheetTable('CFG va DU', 'Đồ thị mức statement và phân tích biến', ['Hàm', 'Mã nguồn', 'N', 'E', 'V(G)', 'Definitions tại entry và assignments', 'Uses', 'Paths có trace / tổng', 'Giới hạn'], catalog.whitebox_cfg.map(g => [g.symbol, g.source, g.N, g.E, g.V_G, JSON.stringify({ entry: g.entry_definitions, assignments: g.definitions }), JSON.stringify(g.uses).slice(0, 2200), `${g.verified_paths.length}/${g.structural_paths.length}`, 'AND/OR gộp trong predicate; callee opaque. D/U là inventory, chưa chứng minh all-DU-paths. Xem whitebox-analysis.md.']), [60, 90, 10, 10, 12, 100, 120, 24, 85]);
sheetTable('Truy vet', 'Ma trận yêu cầu và bộ testcase thiết kế', ['Yêu cầu', 'Nội dung', 'Nguồn SRS', 'Số ca thiết kế', 'Test Case IDs', 'Thiết kế', 'Thực thi'], catalog.requirements.map(r => [r.id, r.title, r.source, r.cases.length, r.cases.join('\n'), r.design_status, r.execution_status]), [24, 95, 55, 18, 80, 18, 85]);
sheetTable('Truy vet UC', 'Ma trận 47 Use Cases lõi hiện hành', ['Use Case', 'Tên Use Case', 'Nguồn đặc tả', 'Số ca thiết kế', 'Test Case IDs', 'Thiết kế'], catalog.use_cases.map(u => [u.id, u.title, u.source, u.cases.length, u.cases.join('\n'), u.design_status]), [22, 80, 65, 18, 90, 20]);
sheetTable('Automated tests', 'Inventory automated tests và kết quả JUnit ghép đúng node', ['Inventory ID', 'Phân loại', 'Test node', 'Assertion hoặc oracle trích từ source', 'Parameterization', 'Kết quả executions', 'Bằng chứng', 'Mã nguồn'], catalog.automated_inventory.map(t => [t.id, t.classification, t.nodeid, t.oracle.length > 1200 ? t.oracle.slice(0, 1200) + '\n[Trích 1200 ký tự; xem đầy đủ trong test-catalog.json và source.]' : t.oracle, t.parameterization.slice(0, 600), JSON.stringify(t.results), [...new Set(t.executions.map(e => e.evidence))].join('\n'), t.source]), [22, 27, 100, 130, 80, 24, 65, 90]);
sheetTable('Defects', 'Defect sản phẩm, mâu thuẫn baseline và lỗi test', ['ID', 'Loại', 'Mức độ', 'Trạng thái', 'Vấn đề', 'Yêu cầu', 'Tiền điều kiện', 'Tái hiện', 'Expected', 'Actual', 'Bằng chứng', 'Nguồn'], defects.map(d => [d.id, d.kind, d.severity, d.status, d.title, d.requirement, d.preconditions, d.steps, d.expected, d.actual, d.evidence, d.source]), [20, 15, 12, 16, 65, 65, 70, 90, 85, 95, 80, 85], 'E');
sheetTable('Don dep', 'Truy vết di chuyển, tách và gộp test', ['File hoặc hàm cũ', 'Vị trí mới', 'Thao tác', 'Lý do'], cleanup.map(c => [c.old, c.new, c.action, c.reason]), [120, 120, 18, 110]);
sheetTable('Lan chay', 'Bằng chứng JUnit của các lần chạy được chọn', ['Artifact', 'PASS', 'FAIL', 'ERROR', 'SKIPPED'], catalog.executions.map(r => [r.artifact, r.PASS || 0, r.FAIL || 0, r.ERROR || 0, r.SKIPPED || 0]), [100, 18, 18, 18, 18]);

const assignments = new Map();
const orderedCases = [...catalog.blackbox, ...vectors].sort((a,b)=>`${a.uc}|${a.requirement}|${a.id}`.localeCompare(`${b.uc}|${b.requirement}|${b.id}`));
orderedCases.forEach((item,index)=>assignments.set(item.id,{tester:index%2===0?'Thắng':'Duẩn',reviewer:index%2===0?'Duẩn':'Thắng'}));
function addDetailedCase(item, index) {
  const sheet = wb.worksheets.add(`Case_${String(index + 1).padStart(3,'0')}`);
  sheet.showGridLines = false;
  for (const merge of templateMerges) sheet.mergeCells(merge);
  const assignment=assignments.get(item.id);
  const cells = {
    A1:'Test Case ID',C1:item.id,D1:'Test Case Description',F1:item.title,
    A2:'Created By',C2:'FocusFlow QA',D2:'Reviewed By',F2:assignment.reviewer,H2:'Version',J2:'1.0',
    A4:'QA Tester’s Log',A6:"Tester's Name",C6:assignment.tester,D6:'Date Tested',F6:null,
    H6:'Test Case (Pass/Fail/Not Executed)',J6:'Not Executed',
    A8:'S #',B8:'Prerequisites:',F8:'S #',G8:'Test Data Requirement',
    A9:1,B9:item.preconditions_data,F9:1,
    G9:`${item.preconditions_data}\nRequirement: ${item.requirement}\nUse Case: ${item.uc}\nLegacy UC: ${item.legacy_uc||'N/A'}`,
    A14:'Test Conditions',A16:'Step #',B16:'Step Details',D16:'Expected Results',F16:'Actual Results',
    I16:'Pass / Fail / Not executed / Suspended',
  };
  for(const [address,value] of Object.entries(cells)) sheet.getRange(address).values=[[value]];
  const steps=String(item.steps||'').split(/\n|; /).filter(Boolean);
  const visibleSteps=steps.slice(0,6);
  for(let i=0;i<6;i++){
    const row=18+i;
    if(i<visibleSteps.length){
      sheet.getRange(`A${row}`).values=[[i+1]];
      sheet.getRange(`B${row}`).values=[[visibleSteps[i]]];
      sheet.getRange(`D${row}`).values=[[item.expected]];
      sheet.getRange(`F${row}`).values=[[null]];
      sheet.getRange(`I${row}`).values=[['Not Executed']];
    }
  }
  if(steps.length>6){
    const extra=sheet.getRange('A24:K24');
    extra.merge();
    extra.values=[[`Additional steps ${JSON.stringify(steps.slice(6))} | Expected: ${item.expected} | Actual: pending manual execution | Status: Not Executed`]];
    extra.format=template.getRange('A23:K23').format;
    extra.format.wrapText=true;
    extra.format.rowHeight=60;
  }
  sheet.getRange('J6').dataValidation={rule:{type:'list',values:['Not Executed','Pass','Fail','Blocked','Suspended']}};
  sheet.getRange('I18:I23').dataValidation={rule:{type:'list',values:['Not Executed','Pass','Fail','Blocked','Suspended']}};
}
for(let i=0;i<orderedCases.length;i++)addDetailedCase(orderedCases[i],i);
const allocation = [...assignments.entries()].map(([id,a])=>[id,a.tester,a.reviewer]);
sheetTable('Bang chung chi tiet','Kết quả test tự động, độc lập với nhật ký thao tác tay',['Loại chạy','Module','Test node','Kết quả','JUnit evidence'],[...playwrightEvidence,...backendEvidence],[28,48,105,18,85]);
sheetTable('Phan cong va Review','Phân công xen kẽ và kiểm tra chéo',['Test Case ID','Người thực hiện','Người review'],allocation,[48,28,28]);
sheetTable('Bang chung Automation','Kết quả automation độc lập với nhật ký chạy tay',['Artifact','PASS','FAIL','ERROR','SKIPPED'],catalog.executions.map(r=>[r.artifact,r.PASS||0,r.FAIL||0,r.ERROR||0,r.SKIPPED||0]),[110,18,18,18,18]);

const summary = sheetTable('Tong quan', 'FocusFlow — bộ kiểm thử và báo cáo QA', ['Hạng mục', 'Số lượng / trạng thái', 'Cách hiểu'], [
  ['Baseline', '2026-12-13', '47 UC từ docs/uml/use-case-specifications.md; yêu cầu FR/BUSR từ SRS cũ để đối chiếu. AGENTS.md/skill còn ghi 28 UC, cần cập nhật.'],
  ['FR', catalog.requirements.filter(r => r.id.startsWith('FR-')).length, 'Thiết kế truy vết; không đồng nghĩa đã nghiệm thu đủ mọi nhánh chấp nhận.'],
  ['Use Cases', catalog.use_cases.length, 'UC-ACC/PLAN/EXEC/ADAPT/ADM; xem Truy vet UC. Mã UC-01..28 chỉ là tham chiếu cũ.'],
  ['Blackbox chức năng', null, 'Testcase thiết kế; trạng thái NOT RUN cho tới khi có evidence đủ các bước.'],
  ['NFR và UAT', null, 'UAT/uptime/cost/LLM thật cần dữ liệu thực; chưa suy từ stub.'],
  ['Whitebox input vectors', null, 'Xem expected/actual, trace path và pytest node trong Whitebox paths.'],
  ['CFG được phân tích', catalog.whitebox_cfg.length, 'Statement-level; không mở rộng short-circuit, callee hay async exception.'],
  ['Automated inventory', catalog.automated_inventory.length, 'Python hàm test + TS literal test inventory; không bằng số executions khi parameterized.'],
  ['Defect sản phẩm đang mở', defects.filter(d => d.kind === 'PRODUCT' && d.status === 'OPEN').length, 'Không sửa code sản phẩm trong đợt QA.'],
  ['Nguồn mẫu', 'Group10 FinalProjectSubmission.docx', 'Áp dụng phương pháp blackbox/whitebox; không dùng nghiệp vụ hoặc số PASS/FAIL của mẫu.'],
  ['Đọc bằng chứng', 'Lan chay / Automated tests', 'Một test xanh không tự chứng minh toàn bộ UC/FR. ERROR là lỗi thực thi; kiểm nguyên nhân trước khi ghi product defect.'],
  ['Tái tạo bản xuất', 'scripts/testing/', 'Sửa PSV/JSON nguồn, chạy build_catalog.py và verify_basis_paths.py, rồi build_workbook.mjs và build_summary.py.'],
], [42, 58, 120]);
summary.freezePanes.unfreeze();
summary.getRange('C10').formulas = [[`=COUNTA(Blackbox!B7:B${functional.length + 6})`]];
summary.getRange('C11').formulas = [[`=COUNTA('NFR va UAT'!B7:B${other.length + 6})`]];
summary.getRange('C12').formulas = [[`=COUNTA('Whitebox paths'!B7:B${vectors.length + 6})`]];
summary.getRange('B21:D21').values = [['Blackbox PASS đã ghi nhận', null, 'Chỉ tính trạng thái PASS nhập ở các sheet testcase; hiện chưa ghi nhận thực thi thủ công.']];
summary.getRange('C21').formulas = [[`=COUNTIF(Blackbox!K7:K${functional.length + 6},"PASS")+COUNTIF('NFR va UAT'!K7:K${other.length + 6},"PASS")`]];
summary.getRange('B21:D21').format.font = { name: 'Helvetica Neue', size: 10 };
summary.getRange('B21:D21').format.wrapText = true;
summary.getRange('B21:D21').format.rowHeight = 42;
wb.recalculate();
// Verify that changing a status actually changes the formula, then restore the input.
const blackbox = wb.worksheets.getItem('Blackbox');
blackbox.getRange('K7').values = [['PASS']];
wb.recalculate();
if (summary.getRange('C21').values[0][0] !== 1) throw new Error('Status summary does not recalculate.');
blackbox.getRange('K7').values = [['NOT RUN']];
wb.recalculate();
if (summary.getRange('C21').values[0][0] !== 0) throw new Error('Status summary was not restored.');
const errors = await wb.inspect({ kind: 'match', searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!', options: { useRegex: true, maxResults: 20 }, maxChars: 1000 });
console.log(errors.ndjson);
for (const name of names) {
  const preview = await wb.render({ sheetName: name, range: name === 'Tong quan' ? 'B2:D21' : 'B2:F8', scale: 1, format: 'png' });
  await fs.writeFile(path.join(previews, `${name.replaceAll(' ', '-')}.png`), new Uint8Array(await preview.arrayBuffer()));
}
const xlsx = await SpreadsheetFile.exportXlsx(wb);
await xlsx.save(path.join(outputDir, 'FocusFlow-Testcases.xlsx'));
console.log(JSON.stringify({ outputDir, functional: functional.length, other: other.length, vectors: vectors.length, manualSheets:orderedCases.length, sheets: names.length+3, testerCounts:[...assignments.values()].reduce((a,x)=>(a[x.tester]=(a[x.tester]||0)+1,a),{}) }));
