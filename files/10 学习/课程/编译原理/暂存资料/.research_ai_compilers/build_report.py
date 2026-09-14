from pathlib import Path
import re
from xml.sax.saxutils import escape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, Preformatted
from reportlab.lib.enums import TA_LEFT

ROOT=Path('/Users/liucg/Downloads/编译原理/AI与编译器小组汇报')
pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
font='STSong-Light'
styles={
 'body':ParagraphStyle('body',fontName=font,fontSize=10.3,leading=16.5,spaceAfter=7,wordWrap='CJK'),
 'title':ParagraphStyle('title',fontName=font,fontSize=22,leading=30,spaceAfter=18,wordWrap='CJK'),
 'h2':ParagraphStyle('h2',fontName=font,fontSize=15,leading=22,spaceBefore=15,spaceAfter=9,keepWithNext=True,wordWrap='CJK'),
 'h3':ParagraphStyle('h3',fontName=font,fontSize=12,leading=18,spaceBefore=11,spaceAfter=6,keepWithNext=True,wordWrap='CJK'),
 'cell':ParagraphStyle('cell',fontName=font,fontSize=8.3,leading=12.2,wordWrap='CJK'),
 'code':ParagraphStyle('code',fontName=font,fontSize=9,leading=14,wordWrap='CJK',spaceAfter=1),
 'ascii':ParagraphStyle('ascii',fontName='Courier',fontSize=9,leading=14,spaceAfter=1),
}

def inline(s):
    s=re.sub(r'\[\^(\d+)\]',r'[\1]',s)
    parts=[]
    def link(m):
        parts.append('<link href="'+escape(m.group(2),{'"':'&quot;'})+'" color="#204e76">'+escape(m.group(1))+'</link>')
        return f'ZZLINK{len(parts)-1}ZZ'
    s=re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',link,s)
    s=escape(s)
    s=re.sub(r'\*\*(.*?)\*\*',r'<b>\1</b>',s)
    s=re.sub(r'`([^`]+)`',r'\1',s)
    for i,p in enumerate(parts):s=s.replace(f'ZZLINK{i}ZZ',p)
    return s

def para(s,kind='body'):
    return Paragraph(inline(s),styles[kind])

lines=(ROOT/'00_选题与研究报告.md').read_text().splitlines()
story=[]
i=0
while i<len(lines):
    line=lines[i].strip()
    if not line:
        i+=1;continue
    if line.startswith('```'):
        lang=line[3:];i+=1;code=[]
        while i<len(lines) and not lines[i].startswith('```'):
            code.append(lines[i]);i+=1
        if lang=='mermaid':
            code=['AI → 生成编译器实现、选择优化策略、生成测试',
                  '编译器 → 优化张量程序、生成硬件代码 → 高效执行 AI',
                  '文法与类型检查 → 约束输出、诊断错误 → 反馈给 AI']
        if lang=='mermaid':
            content=[Paragraph(escape(c),styles['code']) for c in code]
        elif code and code[0].startswith('正确优化'):
            pairs=[re.split(r' {2,}',c,maxsplit=1) for c in code]
            content=Table([[para(c,'code') for c in pair] for pair in pairs],colWidths=[230,230])
        else:
            content=Preformatted('\n'.join(code),styles['ascii'])
        box=Table([[content]],colWidths=[491])
        box.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#f3f3f3')),('LEFTPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
        story.extend([box,Spacer(1,10)])
        i+=1;continue
    if line.startswith('|'):
        rows=[]
        while i<len(lines) and lines[i].strip().startswith('|'):
            cells=[s.strip() for s in lines[i].strip().strip('|').split('|')]
            if not all(re.fullmatch(r'[:\- ]+',s) for s in cells):rows.append(cells)
            i+=1
        n=len(rows[0])
        if n==3:ratios=[.33,.34,.33]
        elif n==4:ratios=[.21,.26,.25,.28]
        elif n==5:ratios=[.23,.17,.21,.23,.16]
        else:ratios=[1/n]*n
        widths=[491*r for r in ratios]
        table=Table([[para(c,'cell') for c in row] for row in rows],colWidths=widths,repeatRows=1,hAlign='LEFT')
        table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#ececec')),('LINEBELOW',(0,0),(-1,0),.6,colors.grey),('LINEBELOW',(0,1),(-1,-1),.25,colors.HexColor('#cccccc')),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        story.extend([table,Spacer(1,10)])
        continue
    if line.startswith('# '):story.append(para(line[2:],'title'))
    elif line.startswith('## '):story.append(para(line[3:],'h2'))
    elif line.startswith('### '):story.append(para(line[4:],'h3'))
    else:
        if line.startswith('- '):line='- '+line[2:]
        p=para(line)
        if line.endswith('：'):
            p.keepWithNext=True
        story.append(p)
    i+=1

out=ROOT/'AI与编译器_选题研究报告.pdf'
def page_number(canvas,doc):
    canvas.setFont(font,9);canvas.setFillColor(colors.grey)
    canvas.drawRightString(543,27,str(doc.page))
doc=SimpleDocTemplate(str(out),pagesize=(595,842),rightMargin=52,leftMargin=52,topMargin=48,bottomMargin=48,title='AI 与编译器：小组汇报选题与研究报告',author='')
doc.build(story,onFirstPage=page_number,onLaterPages=page_number)
print(out)
