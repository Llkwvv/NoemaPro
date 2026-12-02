"""Optional analysis organization and report snapshots for the local Noema experiment.

All access checks are delegated to server.py. No model call, no external network.
"""
from __future__ import annotations
from datetime import datetime, timezone
from html import escape
from io import BytesIO
import json
import re
import uuid
from xml.sax.saxutils import escape as xml_escape
from zipfile import ZipFile, ZIP_DEFLATED


def now():
    return datetime.now(timezone.utc).isoformat()


def migrate(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL,
            created TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS report_snapshots (
            id TEXT PRIMARY KEY, analysis_id TEXT NOT NULL,
            owner TEXT NOT NULL, created TEXT NOT NULL, payload TEXT NOT NULL
        );
    ''')
    cols = {r[1] for r in db.execute('PRAGMA table_info(results)')}
    for name, sqltype in [('analysis_id','TEXT'),('depends_on_id','TEXT'),('depends_on_version','INTEGER')]:
        if name not in cols:
            db.execute(f'ALTER TABLE results ADD COLUMN {name} {sqltype}')
    db.commit()


def analysis(db, owner, aid, fail):
    if not isinstance(aid, str) or not re.fullmatch(r'[a-f0-9]{32}',aid):
        raise fail(404,'not_found','没有可访问的分析。')
    r=db.execute('SELECT id,title,created FROM analyses WHERE id=? AND owner=?',(aid,owner)).fetchone()
    if not r:raise fail(404,'not_found','没有可访问的分析。')
    return dict(r)


def create_analysis(db, owner, title, fail):
    if not isinstance(title,str) or not 1<=len(title.strip())<=80:
        raise fail(422,'clarify','分析名称应为1至80字。')
    a={'id':uuid.uuid4().hex,'title':title.strip(),'created':now()}
    with db:db.execute('INSERT INTO analyses VALUES (?,?,?,?)',(a['id'],owner,a['title'],a['created']))
    return a


def item_stale(db, owner, rid, fail, seen=None):
    seen=seen or set()
    if rid in seen:return True
    seen.add(rid)
    item=db.execute('SELECT owner,depends_on_id,depends_on_version FROM results WHERE id=?',(rid,)).fetchone()
    if not item or item['owner']!=owner:return True
    if not item['depends_on_id']:return False
    parent=db.execute('SELECT owner,current_version FROM results WHERE id=?',(item['depends_on_id'],)).fetchone()
    if not parent or parent['owner']!=owner or parent['current_version']!=item['depends_on_version']:
        return True
    return item_stale(db,owner,item['depends_on_id'],fail,seen)


def list_analysis_results(db, owner, aid, get_result, fail):
    analysis(db,owner,aid,fail)
    out=[]
    for r in db.execute('SELECT id,depends_on_id,depends_on_version FROM results WHERE analysis_id=? AND owner=? ORDER BY created,id',(aid,owner)):
        item=get_result(db,owner,r['id'])
        item['depends_on_id']=r['depends_on_id']
        item['depends_on_version']=r['depends_on_version']
        item['stale']=item_stale(db,owner,r['id'],fail)
        out.append(item)
    return out


def list_analyses(db, owner):
    return [dict(r) for r in db.execute('''SELECT a.id,a.title,a.created,COUNT(r.id) AS steps
        FROM analyses a LEFT JOIN results r ON r.analysis_id=a.id AND r.owner=a.owner
        WHERE a.owner=? GROUP BY a.id ORDER BY a.created DESC,a.id DESC''',(owner,))]


def snapshot(db, owner, aid, get_result, fail):
    db.execute('BEGIN IMMEDIATE')
    target=analysis(db,owner,aid,fail)
    steps=list_analysis_results(db,owner,aid,get_result,fail)
    active=[r for r in steps if not r['stale']]
    if not active:
        db.rollback()
        raise fail(422,'no_valid_result','没有可纳入报告的有效成功结果。')
    result={
        'analysis':target, 'created':now(), 'synthetic':True,
        'source_notice':'仅使用合成零售样例，不代表真实企业经营事实。',
        'results':[{
            'id':s['id'],'version':s['version'],'label':s['label'],'scope':s['scope'],
            'unit':s['unit'],'current':s['current'],'previous':s['previous'],
            'delta':s['delta'],'pct':s['pct'],'source':s['source'],
            'formula':s['formula'],'created':s['created'],
            'row_count':len(s['rows']),'row_preview':s['rows'][:8],
        } for s in active],
        'unfinished':[{'id':s['id'],'label':s['label'],'reason':'依赖的上游分析版本已变化，待重新核查'} for s in steps if s['stale']],
        'limitations':['合成数据，不构成业务结论','仅涵盖当前已验证的零售查询','报告明细节选不等于全量导出；完整数据请从单结果CSV导出','缺乏实际人员、真实数据库及模型授权'],
    }
    key=uuid.uuid4().hex
    db.execute('INSERT INTO report_snapshots VALUES (?,?,?,?,?)',(key,aid,owner,result['created'],json.dumps(result,ensure_ascii=False)))
    db.commit()
    return {'id':key,'analysis_id':aid, 'created':result['created'],'steps':len(active),'unfinished':len(result['unfinished'])}


def get_report(db,owner,rid,fail):
    r=db.execute('SELECT * FROM report_snapshots WHERE id=? AND owner=?',(rid,owner)).fetchone()
    if not r:raise fail(404,'not_found','没有可访问的报告。')
    return {'id':rid,**json.loads(r['payload'])}


def list_reports(db,owner,aid,fail):
    analysis(db,owner,aid,fail)
    return [{'id':r['id'],'created':r['created'],'steps':len(json.loads(r['payload'])['results'])} for r in db.execute('SELECT * FROM report_snapshots WHERE owner=? AND analysis_id=? ORDER BY created DESC',(owner,aid))]


def money(v,unit):
    return '—' if v is None else f'{v:,}' if unit=='条' else f'{v/100:,.2f} 元'


def render_html(data):
    title=escape(data['analysis']['title'])
    r=['<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
      '<title>Noema · 分析报告</title><style>body{font-family:system-ui,"Microsoft YaHei",sans-serif;max-width:850px;margin:50px auto;line-height:1.8;color:#202b25;padding:0 20px}h1{font-size:30px}h2{margin-top:40px}table{border-collapse:collapse;width:100%}th,td{padding:8px;text-align:left;border-bottom:1px solid #ddd}small{color:#555}@media print{body{margin:16px auto}}</style>',
      f'<h1>{title}</h1><p>生成时间：{escape(data["created"])} · <b>合成样例，不代表真实企业数据</b></p>']
    for i,s in enumerate(data['results'],1):
        r.extend([f'<h2>{i}. {escape(s["label"])}</h2>',
          f'<p>门店：{escape(s["scope"]["store"])}；期间：{escape(s["scope"]["month"])}；比较期：{escape(s["scope"]["baseline"] or "无")}</p>',
          f'<p>本期：<b>{money(s["current"],s["unit"])}</b>；比较期：{money(s["previous"],s["unit"])}；差额：{money(s["delta"],s["unit"])}；变化率：{str(s["pct"])+"%" if s["pct"] is not None else "不适用"}</p>',
          f'<p>公式：{escape(s["formula"])}；来源：{escape(s["source"])}；执行版本：v{s["version"]}</p>',
          f'<small>共{s["row_count"]}行来源记录；仅展示前{len(s["row_preview"])}行</small>',
          '<table><thead><tr><th>来源行</th><th>门店</th><th>月份</th><th>类型</th><th>金额(分)</th></tr></thead><tbody>'])
        for row in s['row_preview']:
            r.append('<tr>'+''.join(f'<td>{escape(str(row[k]))}</td>' for k in ['id','store','month','kind','cents'])+'</tr>')
        r.append('</tbody></table>')
    if data['unfinished']:
        r.extend(['<h2>未完成事项</h2>']+[f'<p>{escape(v["label"])}：{escape(v["reason"])}</p>' for v in data['unfinished']])
    r.extend(['<h2>数据限制</h2>']+[f'<p>• {escape(x)}</p>' for x in data['limitations']]+['</html>'])
    return ''.join(r).encode('utf-8')


def render_docx(data):
    """Produce a valid, editable minimal DOCX using only the Python standard library."""
    def p(content,style=None):
        prop=f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ''
        return '<w:p>'+prop+f'<w:r><w:t xml:space="preserve">{xml_escape(str(content))}</w:t></w:r></w:p>'
    parts=[p('Noema · 分析报告','Title'),p(data['analysis']['title'],'Heading1'),p('生成时间：'+data['created']),p('合成样例，不代表真实企业数据。')]
    for i,s in enumerate(data['results'],1):
        parts.extend([p(f'{i}. {s["label"]}','Heading2'),p('门店：'+s['scope']['store']+'；本期：'+s['scope']['month']+'；比较期：'+(s['scope']['baseline'] or '无')),
          p('本期：'+money(s['current'],s['unit'])+'；基期：'+money(s['previous'],s['unit'])),
          p('差额：'+money(s['delta'],s['unit'])+'；变化率：'+(str(s['pct'])+'%' if s['pct'] is not None else '无定义')),
          p('计算：'+s['formula']+'；来源：'+s['source']+'；版本：v'+str(s['version'])),
          p(f'来源记录共{s["row_count"]}条；本报告节选前{len(s["row_preview"])}条。')])
        for r in s['row_preview']:
            parts.append(p('来源行 '+str(r['id'])+'；'+r['store']+'；'+r['month']+'；'+str(r['cents'])+' 分'))
    if data['unfinished']:
        parts.append(p('未完成事项','Heading2'))
        for a in data['unfinished']:parts.append(p(a['label']+'：'+a['reason']))
    parts.append(p('限制','Heading2'))
    for line in data['limitations']:parts.append(p('• '+line))
    body=''.join(parts)
    doc=f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/></w:sectPr></w:body></w:document>'''
    styles='''<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:rPr><w:sz w:val="38"/><w:b/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="Heading 1"/><w:rPr><w:sz w:val="30"/><w:b/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="Heading 2"/><w:rPr><w:sz w:val="25"/><w:b/></w:rPr></w:style></w:styles>'''
    content_types='''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>'''
    relationships='''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'''
    wordrels='''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'''
    b=BytesIO()
    with ZipFile(b,'w',ZIP_DEFLATED) as z:
        for name,value in {'[Content_Types].xml':content_types,'_rels/.rels':relationships,'word/document.xml':doc,'word/styles.xml':styles,'word/_rels/document.xml.rels':wordrels}.items():z.writestr(name,value)
    return b.getvalue()


def render_pdf(data):
    """Optional vector, selectable-text PDF; requires reportlab (not runtime core)."""
    try:
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    except ImportError as exc:raise RuntimeError('PDF 导出需安装 reportlab（参见 requirements-reports.txt）。') from exc
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    buf=BytesIO();canvas=Canvas(buf,pagesize=(595.28,841.89));canvas.setTitle('Noema Analysis Report')
    width,height=595.28,841.89;y=height-62
    def line(text,size=11,leading=20):
        nonlocal y
        if y<75:canvas.showPage();y=height-55
        canvas.setFont('STSong-Light',size);canvas.drawString(48,y,str(text)[:90]);y-=leading
    line('Noema  分析报告',19,30);line(data['analysis']['title'],15,26)
    line('生成时间：'+data['created'],9,22);line('合成样例，仅用于工程验证，不代表真实经营数据。',10,30)
    for i,s in enumerate(data['results'],1):
        line(f'{i}. {s["label"]}',14,26)
        line('门店：'+s['scope']['store']+'；本期：'+s['scope']['month']+'；基期：'+(s['scope']['baseline'] or '无'))
        line('本期：'+money(s['current'],s['unit'])+'；基期：'+money(s['previous'],s['unit']))
        line('差额：'+money(s['delta'],s['unit'])+'；变化率：'+(str(s['pct'])+'%' if s['pct'] is not None else '无定义'))
        line('计算依据：'+s['formula']+'；来源：'+s['source']+'；v'+str(s['version']))
        line(f'来源行数：{s["row_count"]}；节选：{len(s["row_preview"])}。',10,26)
        for row in s['row_preview']:
            line(f'来源行 {row["id"]}   {row["store"]}   {row["month"]}   {row["cents"]} 分',9,16)
        y-=10
    if data['unfinished']:
        line('未完成事项',14,25)
        for s in data['unfinished']:line(s['label']+'：'+s['reason'])
    line('限制',14,25)
    for v in data['limitations']:line('- '+v,10)
    canvas.save();return buf.getvalue()
