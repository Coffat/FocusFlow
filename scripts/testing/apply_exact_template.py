"""Preserve the supplied XLSX worksheet XML and styles; replace testcase content."""
import argparse
from copy import deepcopy
from pathlib import Path
import json
import re
import zipfile
from lxml import etree as E

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = Path('/Users/vuthang/Downloads/Final testing project.xlsx')
OUTPUT_DIR = ROOT / 'docs/testing/outputs/focusflow-template-qa-01a26fd1'
S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
P = '{http://schemas.openxmlformats.org/package/2006/relationships}'
C = '{http://schemas.openxmlformats.org/package/2006/content-types}'


def set_cell(sheet, address, text):
    cell = sheet.find(f'.//{S}c[@r="{address}"]')
    if cell is None:
        row_num = re.search(r'\d+', address)[0]
        row = sheet.find(f'{S}sheetData/{S}row[@r="{row_num}"]')
        if row is None:
            row = E.SubElement(sheet.find(S+'sheetData'), S+'row', r=row_num)
        cell = E.SubElement(row, S+'c', r=address)
    for child in list(cell):
        cell.remove(child)
    cell.attrib.pop('t', None)
    if text is not None and str(text):
        cell.set('t', 'inlineStr')
        item = E.SubElement(cell, S+'is')
        E.SubElement(item, S+'t', {'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text = str(text)


def normalize_status(raw):
    text = str(raw or '').strip()
    upper = text.upper()
    if upper == 'PASS':
        return 'Pass'
    if upper == 'FAIL':
        return 'Fail'
    if upper in ('', 'NOT RUN', 'NOT_EXECUTED', 'NOT EXECUTED'):
        return 'Not Executed'
    return text


def main():
    parser = argparse.ArgumentParser(description='Generate FocusFlow testcases workbook.')
    parser.add_argument('--output', type=Path, default=None, help='Optional output .xlsx path')
    args = parser.parse_args()

    catalog = json.loads((ROOT/'docs/testing/catalog/test-catalog.json').read_text())
    cases = list(catalog['blackbox'])
    for graph in catalog['whitebox_cfg']:
        for witness in graph['witnesses']:
            cases.append(dict(
                id=witness['id'], uc='Whitebox', requirement='WHITEBOX',
                title=graph['symbol']+' / '+witness['path'], technique='Basis path',
                preconditions_data=witness['preconditions'],
                steps='Chạy '+witness['test'], expected=json.dumps(witness['expected'],ensure_ascii=False),
                status=witness.get('status', 'NOT RUN'),
                overall_status=witness.get('overall_status', ''),
                actual=witness.get('actual', ''),
                date_tested=witness.get('date_tested', ''),
                step_results=witness.get('step_results', []),
                vector=witness, graph=graph,
            ))
    cases.sort(key=lambda c:(c['uc'], c['requirement'], c['id']))
    assert len(cases) > 0
    output_path = args.output or (OUTPUT_DIR / f'FocusFlow-Testcases-{len(cases)}.xlsx')
    with zipfile.ZipFile(TEMPLATE) as source:
        files={name:source.read(name) for name in source.namelist()}
    base=E.fromstring(files['xl/worksheets/sheet1.xml'])
    styles=E.fromstring(files['xl/styles.xml'])
    xfs=styles.find(S+'cellXfs')
    wrapped={}
    wrap_cells = {
        'C1', 'F1', 'F6', 'H6', 'J6', 'G8',
        'B9', 'B10', 'B11', 'B12', 'B13',
        'G9', 'G10', 'G11', 'G12', 'G13',
        'B18', 'B19', 'B20', 'B21', 'B22', 'B23',
        'D18', 'D19', 'D20', 'D21', 'D22', 'D23',
        'F18', 'F19', 'F20', 'F21', 'F22', 'F23',
        'I18', 'I19', 'I20', 'I21', 'I22', 'I23',
    }
    for cell in base.findall('.//'+S+'c'):
        if cell.get('r') in wrap_cells:
            old=cell.get('s','0')
            if old not in wrapped:
                style=deepcopy(xfs[int(old)]);alignment=style.find(S+'alignment')
                if alignment is None:alignment=E.SubElement(style,S+'alignment')
                alignment.set('wrapText','1');wrapped[old]=str(len(xfs));xfs.append(style)
            cell.set('s',wrapped[old])
    xfs.set('count',str(len(xfs)))
    files['xl/styles.xml']=E.tostring(styles,xml_declaration=True,encoding='UTF-8')
    shared=E.fromstring(files['xl/sharedStrings.xml'])
    strings=[''.join(x.itertext()) for x in shared]
    labels={cell.get('r'):strings[int(cell.find(S+'v').text)] for cell in base.findall('.//'+S+'c') if cell.get('t')=='s' and cell.get('r') in ['A1','D1','A2','D2','H2','A4','A6','D6','H6','A8','B8','F8','G8','A14','A16','B16','D16','F16','I16']}
    book=E.fromstring(files['xl/workbook.xml']); sheets=book.find(S+'sheets');sheets.clear()
    names=book.find(S+'definedNames')
    if names is not None: book.remove(names)
    rels=E.fromstring(files['xl/_rels/workbook.xml.rels'])
    for rel in list(rels):
        if rel.get('Type','').endswith('/worksheet'):rels.remove(rel)
    types=E.fromstring(files['[Content_Types].xml'])
    for item in list(types):
        if item.get('PartName','').startswith('/xl/worksheets/'):types.remove(item)
    for name in list(files):
        if name.startswith('xl/worksheets/') or name=='xl/calcChain.xml':del files[name]
    for i,case in enumerate(cases,1):
        sheet=deepcopy(base)
        for cell in sheet.findall('.//'+S+'c'):set_cell(sheet,cell.get('r'),None)
        for address,value in labels.items():set_cell(sheet,address,value)
        tester,reviewer=('Thắng','Duẩn') if i%2 else ('Duẩn','Thắng')
        overall_status = normalize_status(case.get('overall_status') or case.get('status'))
        date_tested = str(case.get('date_tested') or '')
        values={'C1':f'TC_{i:03}','F1':case['title'],'C2':tester,'F2':reviewer,'J2':'2.0',
                'C6':tester,'F6':date_tested,'J6':overall_status}
        prerequisites=[x.strip() for x in case['preconditions_data'].split(';') if x.strip()]
        for n,text in enumerate(prerequisites[:5],9):values['A'+str(n)]=n-8;values['B'+str(n)]=text
        if len(prerequisites)>5:values['B13']='; '.join(prerequisites[4:])
        data=[case['preconditions_data'],f"UC: {case['uc']}; Requirement: {case['requirement']}",f"Technique: {case['technique']}; ID: {case['id']}"]
        if 'vector' in case:data=[json.dumps(case['vector']['inputs'],ensure_ascii=False),case['graph']['source'],case['vector']['test'], 'Path: '+case['vector']['path']+'; '+' → '.join(case['vector']['node_sequence'])]
        for n,text in enumerate(data,9):values['F'+str(n)]=n-8;values['G'+str(n)]=text
        step_results = case.get('step_results') or []
        if isinstance(step_results, list) and step_results and isinstance(step_results[0], dict):
            rows_data = step_results[:6]
            for idx, item in enumerate(rows_data, 1):
                n = 17 + idx
                values['A'+str(n)] = idx
                values['B'+str(n)] = str(item.get('detail') or '')
                values['D'+str(n)] = str(item.get('expected') or '')
                values['F'+str(n)] = str(item.get('actual') or '')
                values['I'+str(n)] = normalize_status(item.get('status') or overall_status)
        else:
            actions=[x.strip() for x in re.split(r';\s*|\n',case['steps']) if x.strip()]
            if 'vector' in case:
                actions=[f"Khởi tạo aggregate với điều kiện: {case['preconditions_data']}",f"Truyền input {json.dumps(case['vector']['inputs'],ensure_ascii=False)} và thực thi {case['vector']['test']}",f"So sánh output/exception với oracle và đối chiếu trace {case['vector']['path']}: "+' → '.join(case['vector']['node_sequence'])]
            else:
                actions += [f"Kiểm tra kết quả của «{case['title']}»"]
            if len(actions)>6:actions=actions[:5]+['; '.join(actions[5:])]
            total_steps = len(actions)
            for idx, action in enumerate(actions, 1):
                n = 17 + idx
                values['A'+str(n)] = idx
                values['B'+str(n)] = action
                if idx == total_steps:
                    values['D'+str(n)] = case['expected']
                    values['F'+str(n)] = str(case.get('actual') or '')
                else:
                    values['D'+str(n)] = f"Thao tác bước {idx} thực hiện thành công không lỗi"
                    values['F'+str(n)] = ''
                values['I'+str(n)] = overall_status
        for address,value in values.items():set_cell(sheet,address,value)
        # Retain the template grid, typography, borders and merged ranges. Fit new narratives vertically.
        for row in sheet.find(S+'sheetData'):
            rn=int(row.get('r'));texts=[str(values.get(c.get('r'),'')) for c in row]
            if rn in [1,6,8,16]:height={1:42,6:34,8:25,16:24}[rn]
            elif rn in range(9,14):height=max(32,min(120,12*(1+max(map(len,texts),default=0)//55)))
            elif rn>=18:height=max(42,min(210,12*(1+max(map(len,texts),default=0)//32)))
            else:continue
            row.set('ht',str(height));row.set('customHeight','1')
        setup=sheet.find(S+'pageSetup')
        if setup is None:setup=E.SubElement(sheet,S+'pageSetup')
        setup.set('orientation','landscape');setup.set('paperSize','9');setup.set('fitToWidth','1');setup.set('fitToHeight','1')
        props=sheet.find(S+'sheetPr')
        if props is None:props=E.Element(S+'sheetPr');sheet.insert(0,props)
        pageprops=props.find(S+'pageSetUpPr')
        if pageprops is None:pageprops=E.SubElement(props,S+'pageSetUpPr')
        pageprops.set('fitToPage','1')
        part=f'xl/worksheets/sheet{i}.xml';files[part]=E.tostring(sheet,xml_declaration=True,encoding='UTF-8',standalone=True)
        rid=f'rIdCase{i}'
        E.SubElement(sheets,S+'sheet',name=f'Testcase_{i:03}',sheetId=str(i),attrib={R+'id':rid})
        E.SubElement(rels,P+'Relationship',Id=rid,Type=R[1:-1]+'/worksheet',Target=f'worksheets/sheet{i}.xml')
        E.SubElement(types,C+'Override',PartName='/'+part,ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml')
    files['xl/workbook.xml']=E.tostring(book,xml_declaration=True,encoding='UTF-8')
    files['xl/_rels/workbook.xml.rels']=E.tostring(rels,xml_declaration=True,encoding='UTF-8')
    files['[Content_Types].xml']=E.tostring(types,xml_declaration=True,encoding='UTF-8')
    output_path.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output_path,'w',zipfile.ZIP_DEFLATED) as target:
        for name,data in files.items():target.writestr(name,data)
    print(output_path)

if __name__=='__main__':main()
