"""生成 1 页 A4 中文 PDF：Claude AI 在 PPI ΔΔG 实验中的能力与边界（给李哥的简明指南）。"""
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ----------------------------- 字体 -----------------------------
pdfmetrics.registerFont(TTFont("Han", "/System/Library/Fonts/STHeiti Medium.ttc"))
pdfmetrics.registerFont(TTFont("HanLight", "/Library/Fonts/Arial Unicode.ttf"))
pdfmetrics.registerFont(TTFont("Mono", "/System/Library/Fonts/Menlo.ttc"))

# ----------------------------- 颜色 -----------------------------
PRIMARY = colors.HexColor("#1f4e79")
ACCENT  = colors.HexColor("#c0504d")
GREEN   = colors.HexColor("#548235")
ORANGE  = colors.HexColor("#bf8f00")
MUTED   = colors.HexColor("#7f7f7f")
TBL_HDR = colors.HexColor("#dce6f0")
TBL_ALT = colors.HexColor("#f6f8fb")
RULE    = colors.HexColor("#bfbfbf")
BANNER  = colors.HexColor("#e8eef5")

# ----------------------------- 样式 -----------------------------
TITLE       = ParagraphStyle("title", fontName="HanLight", fontSize=18, leading=22, textColor=PRIMARY, alignment=1, spaceAfter=2)
SUBTITLE    = ParagraphStyle("subtitle", fontName="HanLight", fontSize=10, leading=14, textColor=MUTED, alignment=1, spaceAfter=8)
TAGLINE     = ParagraphStyle("tagline", fontName="HanLight", fontSize=9.5, leading=13, alignment=1, textColor=PRIMARY, backColor=BANNER, borderPadding=6, spaceAfter=8)
H2          = ParagraphStyle("h2", fontName="Han", fontSize=10.5, leading=13, textColor=PRIMARY, spaceBefore=2, spaceAfter=2)
BODY        = ParagraphStyle("body", fontName="HanLight", fontSize=8.5, leading=11, alignment=0)
TBL_TXT     = ParagraphStyle("tbl_txt", fontName="HanLight", fontSize=7.8, leading=10)
TBL_TXT_C   = ParagraphStyle("tbl_txt_c", fontName="HanLight", fontSize=7.8, leading=10, alignment=1)
TBL_HDR_TXT = ParagraphStyle("tbl_hdr_txt", fontName="Han", fontSize=8, leading=10, textColor=PRIMARY, alignment=1)
NOTE        = ParagraphStyle("note", fontName="HanLight", fontSize=8, leading=11, textColor=MUTED, alignment=1, spaceBefore=4)

# ----------------------------- 工具 -----------------------------
def p(text, style=BODY):
    return Paragraph(text, style)

def table(header, rows, col_widths, hdr_align=1, body_styles=None):
    """body_styles: list of style per column; default TBL_TXT"""
    if body_styles is None:
        body_styles = [TBL_TXT] * len(header)
    data = [[Paragraph(c, TBL_HDR_TXT) for c in header]]
    for row in rows:
        new_row = [Paragraph(str(c), body_styles[i]) for i, c in enumerate(row)]
        data.append(new_row)
    t = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), TBL_HDR),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, PRIMARY),
        ("LINEABOVE", (0, 0), (-1, 0), 0.5, PRIMARY),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, PRIMARY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for i in range(1, len(rows) + 1):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), TBL_ALT))
    t.setStyle(TableStyle(style))
    return t

# ----------------------------- 内容 -----------------------------
def build_story():
    story = []

    # 标题
    story.append(p("Claude AI 在 PPI ΔΔG 实验中的能力与边界", TITLE))
    story.append(p("给李哥的简明使用指南 · Chester · 2026-04-26", SUBTITLE))

    # 定位 banner
    story.append(p(
        '<b>定位</b>：AI 是 Chester 的"第二只执行手"，能消除 75-80% 的科研体力劳动；'
        '研究品味（idea / 方向 / claim 把关）仍由您和 Chester 主导。', TAGLINE))

    # §1 能与不能
    story.append(p("一、能与不能", H2))
    body_c = [TBL_TXT, TBL_TXT, TBL_TXT]
    story.append(table(
        header=["✓ 接近全自动", "▲ 必须人主导", "✗ 完全做不到"],
        rows=[
            ["复现 baseline 论文", "提出新 idea 的方向", "物理操作（重启服务器）"],
            ["跑 ablation / 超参矩阵", "决定试什么超参 / 消融", "学术 networking"],
            ["出实验报告 PDF（含图表）", "看结果决定下一步走向", "替代领域直觉（生物学）"],
            ["写代码 / 改代码 / 加测试", "把关论文 claim 的强度", "申请资源 / 投稿确认"],
            ["起草论文 draft / 维护 GitHub", "与 reviewer 思维博弈", "—"],
        ],
        col_widths=[5.7 * cm, 5.7 * cm, 5.6 * cm],
        body_styles=body_c,
    ))

    # §2 各环节自动化程度
    story.append(p("二、各环节自动化程度", H2))
    body_lvl = [TBL_TXT, TBL_TXT_C, TBL_TXT]
    story.append(table(
        header=["环节", "自动化程度", "您 / Chester 介入点"],
        rows=[
            ["数据准备", "95%", "出错时介入"],
            ["环境管理", "95%", "无"],
            ["代码开发", "85%", "review 关键改动"],
            ["实验设计", "60%", "<b>决定试什么</b>"],
            ["训练执行", "95%", "无"],
            ["评估分析", "90%", "看图判断异常"],
            ["结果记录", "100%", "无"],
            ["<b>方向决策</b>", "<b>30%</b>", "<b>您主导</b>"],
            ["论文写作", "50%", "把关 claim"],
        ],
        col_widths=[4.0 * cm, 3.0 * cm, 10.0 * cm],
        body_styles=body_lvl,
    ))

    # §3 效率对比
    story.append(p("三、效率对比（5090 接入后）", H2))
    body_eff = [TBL_TXT, TBL_TXT_C, TBL_TXT_C]
    story.append(table(
        header=["任务", "纯人手", "AI + 5090"],
        rows=[
            ["复现一个 baseline", "1-2 周", "<b>半天</b>"],
            ["完整 ablation（5 seed × 4 model）", "3-5 天", "<b>1 天</b>"],
            ["Paper-quality 实验报告 PDF", "2 天", "<b>1 小时</b>"],
            ["论文 draft（实验做完后）", "2 周", "<b>2 天</b>"],
            ["<b>从 idea 到投稿</b>", "<b>3-6 月</b>", "<b>1-2 月</b>"],
        ],
        col_widths=[8.0 * cm, 4.5 * cm, 4.5 * cm],
        body_styles=body_eff,
    ))

    # §4 推荐协作模式
    story.append(p("四、推荐协作模式", H2))
    body_role = [TBL_TXT, TBL_TXT]
    story.append(table(
        header=["角色", "职责"],
        rows=[
            ["<b>李哥</b>", "给 research direction · 把关 claim 和论文质量 · 决定资源调度优先级"],
            ["<b>Chester</b>", "日常实验决策（继续 / 调整 / 停止）· review AI 输出 · 与李哥讨论 · 论文定稿"],
            ["<b>AI</b>", "一切执行：跑实验 / 画图 / 写代码 / 起草报告 · 监控训练 / 出告警 · 维护仓库"],
        ],
        col_widths=[2.8 * cm, 14.2 * cm],
        body_styles=body_role,
    ))

    # §5 典型一天
    story.append(p("五、典型一天", H2))
    story.append(p(
        "<b>早晨 30 min</b>：Chester 看 AI 夜里推的进展 → 与李哥同步 → 给方向 &nbsp;|&nbsp; "
        "<b>白天</b>：AI 在 5090 执行 &nbsp;|&nbsp; "
        "<b>晚上</b>：AI 监控 + 自动启动下一个实验。"
        "<b>净效果</b>：每天 30-60 分钟介入，等于 <b>3-5 个全职研究员的执行产出</b>。", BODY))

    # §6 红线
    story.append(p("六、四条红线", H2))
    body_red = [TBL_TXT_C, TBL_TXT]
    story.append(table(
        header=["#", "原则"],
        rows=[
            ["1", "<b>不让 AI 做方向决策</b>——容易在错的方向上跑 1000 个实验"],
            ["2", "<b>AI 输出必须人 review</b>——代码、claim、figure 都要把关"],
            ["3", "<b>长跑训练必须配告警</b>——W&B alerts + 邮件，AI 不能 7×24 在线"],
            ["4", "<b>高 stakes 动作必须人确认</b>——投稿 / 发布 / 合作授权 AI 不该自动做"],
        ],
        col_widths=[0.8 * cm, 16.2 * cm],
        body_styles=body_red,
    ))

    # 底线
    story.append(Spacer(1, 4))
    story.append(p(
        '<b>底线</b>：AI 把"做研究"中重复、机械、可程式化的部分降到接近 0 成本。'
        '节省下来的时间，应该全部还给您和 Chester 用于<b>思考、讨论、判断</b>。', NOTE))

    return story

# ----------------------------- 主入口 -----------------------------
def main():
    out_path = Path(__file__).resolve().parent.parent / "docs" / "reproduction" / "AI_capability_brief.pdf"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=1.2 * cm, bottomMargin=1.2 * cm,
        title="Claude AI 在 PPI ΔΔG 实验中的能力与边界",
        author="Chester (liucg9923)",
        subject="给李哥的简明使用指南",
    )
    doc.build(build_story())
    size_kb = out_path.stat().st_size / 1024
    print(f"[gen_ai_capability_brief] OK -> {out_path}  ({size_kb:.1f} KB)")
    return out_path


if __name__ == "__main__":
    main()
