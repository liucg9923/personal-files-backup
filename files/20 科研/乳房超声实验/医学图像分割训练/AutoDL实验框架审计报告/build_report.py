from pathlib import Path
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


BASE = Path("/Users/liucg/Downloads/科研相关/1.8 科研训练/AutoDL实验框架审计报告")
ASSETS = BASE / "assets"
TEMP = Path("/private/tmp/autodl-report.65aqRu")
MD_PATH = BASE / "乳腺超声分割实验环境与代码框架理解报告.md"
DOCX_PATH = BASE / "乳腺超声分割实验环境与代码框架理解报告.docx"

FONT = "Arial Unicode MS"
MONO = "Menlo"
BLUE = "2E74B5"
DARK_BLUE = "1F4D78"
INK = "16324F"
MUTED = "5E6B75"
LIGHT_BLUE = "E8EEF5"
LIGHT_GRAY = "F2F4F7"
CALLOUT = "F4F6F9"
RED = "9B1C1C"
RED_FILL = "FDECEC"
GOLD = "7A5A00"
GOLD_FILL = "FFF6DA"
GREEN = "256D5B"
WHITE = "FFFFFF"
BLACK = "1D252C"


def rgb(hex_color):
    return RGBColor.from_string(hex_color)


def set_run_font(run, name=FONT, size=11, color=BLACK, bold=None, italic=None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.font.color.rgb = rgb(color)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def shade_cell(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_cell_width(cell, width_dxa):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(width_dxa))
    tc_w.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths):
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), "9360")
    tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")
    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")

    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)

    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
        for cell, width in zip(row.cells, widths):
            set_cell_width(cell, width)
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    tr_pr.append(repeat)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("Page ")
    set_run_font(run, size=9, color=MUTED)
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.extend([fld_char1, instr_text, fld_char2])


def configure_document(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = FONT
    normal._element.rPr.rFonts.set(qn("w:ascii"), FONT)
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.font.size = Pt(11)
    normal.font.color.rgb = rgb(BLACK)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for name, size, color, before, after in (
        ("Heading 1", 16, BLUE, 18, 10),
        ("Heading 2", 13, BLUE, 14, 7),
        ("Heading 3", 12, DARK_BLUE, 10, 5),
    ):
        style = styles[name]
        style.font.name = FONT
        style._element.rPr.rFonts.set(qn("w:ascii"), FONT)
        style._element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = rgb(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    for name in ("List Bullet", "List Number"):
        style = styles[name]
        style.font.name = FONT
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        style.font.size = Pt(11)
        style.paragraph_format.left_indent = Inches(0.375)
        style.paragraph_format.first_line_indent = Inches(-0.188)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.line_spacing = 1.25

    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    hp.paragraph_format.space_after = Pt(0)
    hr = hp.add_run("乳腺超声分割实验  |  环境与代码框架审计")
    set_run_font(hr, size=9, color=MUTED)

    footer = section.footer
    add_page_number(footer.paragraphs[0])


def paragraph_border(paragraph, color=BLUE, size="12"):
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "6")
    bottom.set(qn("w:color"), color)
    p_bdr.append(bottom)


def add_cover(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(72)
    p.paragraph_format.space_after = Pt(14)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("研究代码与实验环境审计")
    set_run_font(r, size=11, color=GOLD, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("乳腺超声分割实验")
    set_run_font(r, size=28, color=INK, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(28)
    r = p.add_run("环境、代码框架与可信度理解报告")
    set_run_font(r, size=15, color=DARK_BLUE)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("面向医学图像分割科研入门")
    set_run_font(r, size=11, color=MUTED)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    r = p.add_run("AutoDL 只读审计快照  |  2026-08-05")
    set_run_font(r, size=10.5, color=MUTED)

    rule = doc.add_paragraph()
    paragraph_border(rule, color=BLUE, size="18")

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(26)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run("本报告帮你回答三个问题")
    set_run_font(r, size=12, color=INK, bold=True)

    for text in (
        "这套代码从数据到实验结果是怎样运转的？",
        "四个分割模型各自在整个系统中扮演什么角色？",
        "现有结果哪些可以参考，哪些必须修正后重做？",
    ):
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(text)
        set_run_font(r)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(24)
    p.paragraph_format.space_after = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("审计过程未修改服务器代码和数据，未启动任何训练。")
    set_run_font(r, size=9.5, color=MUTED, italic=True)

    doc.add_page_break()


def apply_paragraph_shading(paragraph, fill, left_border=None):
    p_pr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    p_pr.append(shd)
    if left_border:
        p_bdr = OxmlElement("w:pBdr")
        left = OxmlElement("w:left")
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), "18")
        left.set(qn("w:space"), "8")
        left.set(qn("w:color"), left_border)
        p_bdr.append(left)
        p_pr.append(p_bdr)


def add_rich_text(paragraph, text, base_size=11, base_color=BLACK):
    pattern = re.compile(r"(\*\*.*?\*\*|`.*?`)")
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            run = paragraph.add_run(text[pos:match.start()])
            set_run_font(run, size=base_size, color=base_color)
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            set_run_font(run, size=base_size, color=base_color, bold=True)
        else:
            run = paragraph.add_run(token[1:-1])
            set_run_font(run, name=MONO, size=9.5, color=DARK_BLUE)
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), LIGHT_GRAY)
            run._r.get_or_add_rPr().append(shd)
        pos = match.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        set_run_font(run, size=base_size, color=base_color)


def add_code_block(doc, lines):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.18)
    p.paragraph_format.right_indent = Inches(0.08)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.05
    apply_paragraph_shading(p, "F5F7F9", left_border=DARK_BLUE)
    for idx, line in enumerate(lines):
        run = p.add_run(line)
        set_run_font(run, name=MONO, size=8.6, color="243746")
        if idx < len(lines) - 1:
            run.add_break()


def table_widths(headers):
    n = len(headers)
    joined = "|".join(headers)
    if n == 2:
        return [3300, 6060]
    if n == 3:
        return [2200, 1900, 5260]
    if n == 5:
        return [2300, 1765, 1765, 1765, 1765]
    return [9360 // n] * n


def add_markdown_table(doc, rows):
    headers = [x.strip() for x in rows[0].strip().strip("|").split("|")]
    data_rows = []
    for raw in rows[2:]:
        data_rows.append([x.strip() for x in raw.strip().strip("|").split("|")])
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    widths = table_widths(headers)
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        shade_cell(cell, LIGHT_BLUE)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(header)
        set_run_font(r, size=9.5, color=INK, bold=True)
    set_repeat_table_header(table.rows[0])
    for row_idx, values in enumerate(data_rows):
        cells = table.add_row().cells
        for i, value in enumerate(values):
            if row_idx % 2:
                shade_cell(cells[i], "FAFBFC")
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 or len(value) > 28 else WD_ALIGN_PARAGRAPH.CENTER
            add_rich_text(p, value, base_size=9.3)
    set_table_geometry(table, widths)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(1)


def choose_cjk_font():
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    matches = font_manager.findSystemFonts(fontpaths=None, fontext="ttf")
    for path in matches:
        if "NotoSansCJK" in path or "NotoSans" in path:
            return path
    return None


def configure_matplotlib():
    font_path = choose_cjk_font()
    if font_path:
        font_manager.fontManager.addfont(font_path)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font_path).get_name()
    plt.rcParams["axes.unicode_minus"] = False


def create_workflow_figure():
    configure_matplotlib()
    fig, ax = plt.subplots(figsize=(12, 3.1), dpi=180)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 3.1)
    ax.axis("off")
    labels = [
        "BUS-UCLM\n原图+掩膜",
        "Dataset\n缩放/填充/增强",
        "DataLoader\n分批",
        "分割模型\n4 选 1",
        "CE + Dice\n损失",
        "AdamW\n参数更新",
        "验证/测试\n指标",
        "CSV/图像\n结果",
    ]
    colors = ["#E8EEF5", "#EAF4F1", "#F2F4F7", "#E8EEF5", "#FFF6DA", "#EAF4F1", "#FDECEC", "#F2F4F7"]
    xs = np.linspace(0.15, 10.65, len(labels))
    for i, (x, label, color) in enumerate(zip(xs, labels, colors)):
        rect = plt.Rectangle((x, 1.05), 1.2, 1.05, facecolor=color, edgecolor="#49657A", linewidth=1.2)
        ax.add_patch(rect)
        ax.text(x + 0.6, 1.575, label, ha="center", va="center", fontsize=8.6, color="#16324F")
        if i < len(labels) - 1:
            ax.annotate("", xy=(xs[i + 1] - 0.05, 1.575), xytext=(x + 1.25, 1.575),
                        arrowprops=dict(arrowstyle="->", color="#6A7F8E", lw=1.4))
    ax.text(6, 2.72, "当前训练系统的端到端主线", ha="center", va="center", fontsize=13, weight="bold", color="#16324F")
    fig.tight_layout(pad=0.4)
    out = ASSETS / "workflow.png"
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def create_mask_bug_figure():
    configure_matplotlib()
    items = [
        ("SHST_005（良性）", TEMP / "SHST_005_mask.png"),
        ("SIBA_000（恶性）", TEMP / "SIBA_000_mask.png"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(9.4, 5.6), dpi=180)
    for row, (name, path) in enumerate(items):
        raw = np.array(Image.open(path).convert("RGB"))
        gray = np.array(Image.open(path).convert("L"))
        binary = (gray > 127).astype(np.uint8) * 255
        axes[row, 0].imshow(raw)
        axes[row, 1].imshow(gray, cmap="gray", vmin=0, vmax=255)
        axes[row, 2].imshow(binary, cmap="gray", vmin=0, vmax=255)
        axes[row, 0].set_ylabel(name, fontsize=10.5, color="#16324F", weight="bold")
        for col in range(3):
            axes[row, col].set_xticks([])
            axes[row, col].set_yticks([])
    for ax, title in zip(axes[0], ["原始彩色掩膜", "转灰度", "当前 >127 结果"]):
        ax.set_title(title, fontsize=11.5, color="#16324F", weight="bold")
    axes[0, 1].text(0.5, -0.11, "绿色灰度约 150", transform=axes[0, 1].transAxes, ha="center", fontsize=9, color="#256D5B")
    axes[1, 1].text(0.5, -0.11, "红色灰度约 76", transform=axes[1, 1].transAxes, ha="center", fontsize=9, color="#9B1C1C")
    axes[0, 2].text(0.5, -0.11, "良性病灶被保留", transform=axes[0, 2].transAxes, ha="center", fontsize=9, color="#256D5B")
    axes[1, 2].text(0.5, -0.11, "恶性病灶被清空", transform=axes[1, 2].transAxes, ha="center", fontsize=9, color="#9B1C1C", weight="bold")
    fig.suptitle("当前掩膜二值化对良性和恶性标注的不同影响", fontsize=14, color="#16324F", weight="bold", y=0.99)
    fig.tight_layout(rect=(0, 0.02, 1, 0.95), h_pad=1.8)
    out = ASSETS / "mask_threshold_bug.png"
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def create_metrics_figure():
    configure_matplotlib()
    models = ["SwinUNet", "EGEUNet", "MaskUNet", "EfficientViM"]
    dice = [0.608976, 0.655223, 0.708207, 0.733174]
    iou = [0.437790, 0.487236, 0.548235, 0.578749]
    x = np.arange(len(models))
    width = 0.34
    fig, ax = plt.subplots(figsize=(8.6, 4.6), dpi=180)
    bars1 = ax.bar(x - width / 2, dice, width, label="Foreground Dice", color="#2E74B5")
    bars2 = ax.bar(x + width / 2, iou, width, label="Foreground IoU", color="#D49A2A")
    ax.set_ylim(0, 0.82)
    ax.set_xticks(x, models)
    ax.set_ylabel("指标值")
    ax.set_title("历史前景指标（仅作待复核线索）", fontsize=13, color="#16324F", weight="bold")
    ax.grid(axis="y", alpha=0.2)
    ax.legend(frameon=False, ncol=2, loc="upper left")
    for bars in (bars1, bars2):
        for bar in bars:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.012,
                    f"{bar.get_height():.3f}", ha="center", va="bottom", fontsize=8.5)
    ax.text(0.5, -0.19, "注：恶性标注丢失、测试集复用和指标实现问题尚未修复，不能解读为最终模型排名。",
            transform=ax.transAxes, ha="center", va="center", fontsize=8.8, color="#9B1C1C")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    out = ASSETS / "historical_metrics.png"
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def add_figure(doc, path, caption, width=6.15):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run()
    run.add_picture(str(path), width=Inches(width))
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(9)
    r = cp.add_run(caption)
    set_run_font(r, size=9, color=MUTED, italic=True)


def add_navigation(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run("阅读方法")
    set_run_font(r, size=15, color=INK, bold=True)
    paragraph_border(p, color=BLUE, size="12")
    p = doc.add_paragraph()
    apply_paragraph_shading(p, CALLOUT, left_border=BLUE)
    p.paragraph_format.left_indent = Inches(0.12)
    p.paragraph_format.right_indent = Inches(0.06)
    p.paragraph_format.space_after = Pt(12)
    add_rich_text(p, "先读第 0、6、10、11 节得到结论；再读第 3、4、7、8 节建立代码地图；最后按第 12 节的顺序学习。遇到术语时可查第 14 节。")


def render_markdown(doc, workflow, mask_bug, metrics):
    lines = MD_PATH.read_text(encoding="utf-8").splitlines()
    i = 0
    skipped_title = False
    while i < len(lines):
        line = lines[i]
        if not skipped_title and line.startswith("# "):
            skipped_title = True
            i += 1
            continue
        if line.startswith("> "):
            # The opening blockquote is cover metadata; later blockquotes are
            # substantive callouts and should remain in the report.
            if i > 5:
                p = doc.add_paragraph()
                apply_paragraph_shading(p, CALLOUT, left_border=BLUE)
                p.paragraph_format.left_indent = Inches(0.12)
                p.paragraph_format.right_indent = Inches(0.06)
                add_rich_text(p, line[2:])
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code_lines.append(lines[i])
                i += 1
            add_code_block(doc, code_lines)
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("|"):
            rows = [line, lines[i + 1]]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            add_markdown_table(doc, rows)
            continue
        if line.startswith("### "):
            text = line[4:]
            p = doc.add_paragraph(style="Heading 3")
            add_rich_text(p, text, base_size=12, base_color=DARK_BLUE)
            i += 1
            continue
        if line.startswith("## "):
            text = line[3:]
            if text.startswith("6. ") or text.startswith("11. "):
                doc.add_page_break()
            p = doc.add_paragraph(style="Heading 1")
            add_rich_text(p, text, base_size=16, base_color=BLUE)
            if text.startswith("4. "):
                add_figure(doc, workflow, "图 1　当前训练系统的主数据流")
            elif text.startswith("6. "):
                add_figure(doc, mask_bug, "图 2　原始彩色掩膜经当前灰度阈值处理后，恶性病灶被系统性清空")
            elif text.startswith("9. "):
                add_figure(doc, metrics, "图 3　四组历史前景指标，必须在修正数据和评价后重新验证")
            i += 1
            continue
        if line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            add_rich_text(p, line[2:])
            i += 1
            continue
        if re.match(r"^\d+\. ", line):
            p = doc.add_paragraph(style="List Number")
            add_rich_text(p, re.sub(r"^\d+\. ", "", line))
            i += 1
            continue

        paragraph_lines = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if (not nxt.strip() or nxt.startswith(("#", "- ", "> ", "```", "|"))
                    or re.match(r"^\d+\. ", nxt)):
                break
            paragraph_lines.append(nxt)
            i += 1
        text = " ".join(x.strip() for x in paragraph_lines)
        p = doc.add_paragraph()
        if "**结论：" in text:
            apply_paragraph_shading(p, RED_FILL, left_border=RED)
            p.paragraph_format.left_indent = Inches(0.12)
            p.paragraph_format.right_indent = Inches(0.06)
        elif text.startswith("本报告基于"):
            apply_paragraph_shading(p, CALLOUT, left_border=MUTED)
            p.paragraph_format.left_indent = Inches(0.12)
            p.paragraph_format.right_indent = Inches(0.06)
        add_rich_text(p, text)


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    workflow = ASSETS / "workflow.png"
    mask_bug = ASSETS / "mask_threshold_bug.png"
    metrics = ASSETS / "historical_metrics.png"
    for path in (workflow, mask_bug, metrics):
        if not path.exists():
            raise FileNotFoundError(f"Missing generated figure: {path}")

    doc = Document()
    configure_document(doc)
    add_cover(doc)
    add_navigation(doc)
    render_markdown(doc, workflow, mask_bug, metrics)

    # Prevent isolated headings where possible.
    for paragraph in doc.paragraphs:
        if paragraph.style.name.startswith("Heading"):
            paragraph.paragraph_format.keep_with_next = True
            paragraph.paragraph_format.keep_together = True

    doc.core_properties.title = "乳腺超声分割实验环境与代码框架理解报告"
    doc.core_properties.subject = "AutoDL 环境、数据、训练管线、历史结果与可信度审计"
    doc.core_properties.author = "Codex"
    doc.core_properties.keywords = "BUS-UCLM, medical image segmentation, AutoDL, Swin-Unet, EGE-UNet, MaskUNet, EfficientViM"
    doc.save(DOCX_PATH)
    print(DOCX_PATH)


if __name__ == "__main__":
    main()
