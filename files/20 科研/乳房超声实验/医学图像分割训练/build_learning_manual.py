from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUT_DIR = Path("学习方法文稿")
DOCX_PATH = OUT_DIR / "计算机专业课AI时代高效学习手册.docx"

BLUE = RGBColor(46, 116, 181)
DARK_BLUE = RGBColor(31, 77, 120)
INK = RGBColor(25, 25, 25)
MUTED = RGBColor(90, 90, 90)
LIGHT_BLUE = "E8EEF5"
LIGHT_GRAY = "F4F6F9"
BORDER = "D9E2EF"

LATIN_FONT = "Calibri"
CJK_FONT = "PingFang SC"


def set_run_font(run, size=None, color=None, bold=None, italic=None, name=LATIN_FONT):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:ascii"), name)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), name)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_paragraph_spacing(paragraph, before=0, after=6, line=1.25):
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    fmt.line_spacing = line


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in [("top", top), ("start", start), ("bottom", bottom), ("end", end)]:
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_width(table, widths):
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths)))
    tbl_w.set(qn("w:type"), "dxa")

    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")

    grid = table._tbl.tblGrid
    if grid is None:
        grid = OxmlElement("w:tblGrid")
        table._tbl.insert(0, grid)
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)

    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            cell.width = Inches(widths[idx] / 1440)
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(widths[idx]))
            tc_w.set(qn("w:type"), "dxa")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_table_borders(table, color="D0D7DE"):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        tag = f"w:{edge}"
        node = borders.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "4")
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)


def prevent_row_splits(table):
    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = tr_pr.find(qn("w:cantSplit"))
        if cant_split is None:
            tr_pr.append(OxmlElement("w:cantSplit"))


def add_para(doc, text="", style=None, size=11, color=INK, bold=False, italic=False, align=None, before=0, after=6, line=1.25):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    set_paragraph_spacing(p, before, after, line)
    if text:
        run = p.add_run(text)
        set_run_font(run, size=size, color=color, bold=bold, italic=italic)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    if level == 1:
        set_run_font(run, size=16, color=BLUE, bold=True)
        set_paragraph_spacing(p, before=18, after=10, line=1.25)
    elif level == 2:
        set_run_font(run, size=13, color=BLUE, bold=True)
        set_paragraph_spacing(p, before=14, after=7, line=1.25)
    else:
        set_run_font(run, size=12, color=DARK_BLUE, bold=True)
        set_paragraph_spacing(p, before=10, after=5, line=1.25)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    set_paragraph_spacing(p, before=0, after=4, line=1.25)
    p.paragraph_format.left_indent = Inches(0.375)
    p.paragraph_format.first_line_indent = Inches(-0.188)
    run = p.add_run(text)
    set_run_font(run, size=11, color=INK)
    return p


def add_number(doc, text):
    p = doc.add_paragraph(style="List Number")
    set_paragraph_spacing(p, before=0, after=4, line=1.25)
    p.paragraph_format.left_indent = Inches(0.375)
    p.paragraph_format.first_line_indent = Inches(-0.188)
    run = p.add_run(text)
    set_run_font(run, size=11, color=INK)
    return p


def add_callout(doc, title, body, fill=LIGHT_GRAY):
    table = doc.add_table(rows=1, cols=1)
    set_table_width(table, [9360])
    set_table_borders(table, color=BORDER)
    prevent_row_splits(table)
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    p = cell.paragraphs[0]
    set_paragraph_spacing(p, before=0, after=4, line=1.25)
    r = p.add_run(title)
    set_run_font(r, size=11, color=DARK_BLUE, bold=True)
    p2 = cell.add_paragraph()
    set_paragraph_spacing(p2, before=0, after=0, line=1.25)
    r2 = p2.add_run(body)
    set_run_font(r2, size=10.5, color=INK)
    add_para(doc, "", after=4)


def add_simple_table(doc, headers, rows, widths, header_fill=LIGHT_BLUE):
    table = doc.add_table(rows=1, cols=len(headers))
    set_table_width(table, widths)
    set_table_borders(table)
    for idx, header in enumerate(headers):
        cell = table.cell(0, idx)
        set_cell_shading(cell, header_fill)
        p = cell.paragraphs[0]
        set_paragraph_spacing(p, before=0, after=0, line=1.15)
        r = p.add_run(header)
        set_run_font(r, size=10.5, color=DARK_BLUE, bold=True)
    for row_data in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            p = cells[idx].paragraphs[0]
            set_paragraph_spacing(p, before=0, after=0, line=1.2)
            r = p.add_run(value)
            set_run_font(r, size=10.3, color=INK)
    prevent_row_splits(table)
    add_para(doc, "", after=4)
    return table


def add_hyperlink(paragraph, text, url):
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(color)
    r_pr.append(underline)
    new_run.append(r_pr)
    text_node = OxmlElement("w:t")
    text_node.text = text
    new_run.append(text_node)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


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
    normal.font.name = LATIN_FONT
    normal._element.rPr.rFonts.set(qn("w:ascii"), LATIN_FONT)
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), LATIN_FONT)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for style_name, size, color, before, after in [
        ("Heading 1", 16, BLUE, 18, 10),
        ("Heading 2", 13, BLUE, 14, 7),
        ("Heading 3", 12, DARK_BLUE, 10, 5),
    ]:
        style = styles[style_name]
        style.font.name = LATIN_FONT
        style._element.rPr.rFonts.set(qn("w:ascii"), LATIN_FONT)
        style._element.rPr.rFonts.set(qn("w:hAnsi"), LATIN_FONT)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
        style.font.size = Pt(size)
        style.font.color.rgb = color
        style.font.bold = True
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.25

    header = section.header.paragraphs[0]
    header.text = ""
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_paragraph_spacing(header, before=0, after=0, line=1)
    hr = header.add_run("计算机专业课高效学习手册")
    set_run_font(hr, size=9, color=MUTED)

    footer = section.footer.paragraphs[0]
    footer.text = ""
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_spacing(footer, before=0, after=0, line=1)
    fr = footer.add_run("学习目标：能讲清楚、能推导出来、能做题、能落到代码与实验")
    set_run_font(fr, size=9, color=MUTED)


def add_cover(doc):
    add_para(doc, "学习手册", size=12, color=BLUE, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=92, after=18)
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_spacing(title, before=0, after=8, line=1.15)
    r = title.add_run("计算机专业课 AI 时代\n高效学习系统升级手册")
    set_run_font(r, size=28, color=RGBColor(32, 55, 72), bold=True)
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_spacing(subtitle, before=0, after=28, line=1.25)
    sr = subtitle.add_run("面向大二计算机专业学生的长期学习方法、课程训练流程与执行清单")
    set_run_font(sr, size=13, color=MUTED)

    add_simple_table(
        doc,
        ["定位", "使用方式"],
        [
            ("读者", "985 本科计算机专业大二学生，已有基础，但希望更高效地学 PPT、实验、代码和作业。"),
            ("目标", "从“看懂材料”升级为“能解释、能推导、能做题、能实现、能复盘”。"),
            ("建议", "把本文作为每门课的学习流程模板，配合 PPT/PDF、代码、实验输出和错题记录反复使用。"),
        ],
        [1800, 7560],
    )
    add_para(doc, "版本：2026-06-14  |  适用课程：数据结构、算法、操作系统、OOP、汇编、概率统计等", size=9.5, color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER, before=10, after=0)
    doc.add_page_break()


def build_document():
    OUT_DIR.mkdir(exist_ok=True)
    doc = Document()
    configure_document(doc)
    add_cover(doc)

    add_heading(doc, "一、先把学习目标从“看懂”改成“可验证掌握”", 1)
    add_para(doc, "你现在最值得升级的不是再多找几个工具，而是把学习从被动接收改造成一个可验证、可复盘、可迁移的训练系统。普通学习流程通常是：看 PPT、听懂一点、问 AI、复制总结、做作业、考前突击。高级学习流程则应该是：建立地图、暴露问题、主动推导、做题验证、代码/实验落地、错误复盘、间隔复习。")
    add_callout(
        doc,
        "判断是否真正学会的四个标准",
        "一个知识点如果只能让你产生“好像懂了”的感觉，还不算掌握。至少要能做到：能讲清楚、能推导出来、能做题、能在代码或实验现象里认出来。",
    )
    add_para(doc, "计算机专业课尤其不适合只背 PPT。PPT 是入口，题目是检验，代码和实验是落地，复盘才会把知识变成能力。")

    add_heading(doc, "二、你的高级学习闭环", 1)
    add_simple_table(
        doc,
        ["阶段", "你要做什么", "产出物"],
        [
            ("1. 建图", "先判断本章在整门课中的位置、前置知识、后续用途和核心概念关系。", "一张知识地图"),
            ("2. 诊断", "用 5 个小问题暴露自己的前置缺口，不要直接冲复杂题。", "薄弱点列表"),
            ("3. 深讲", "每个概念按直觉层、形式层、代码/实验层、考试层理解。", "四层理解笔记"),
            ("4. 验证", "立刻做概念题、推导题、迁移题，检查是否只是听懂。", "练习与错因"),
            ("5. 落地", "把知识对应到代码、实验输出、系统现象或手推过程。", "代码/实验映射"),
            ("6. 复盘", "记录错题、误区、主动回忆问题，并安排间隔复习。", "复习卡片和计划"),
        ],
        [1200, 5200, 2960],
    )
    add_para(doc, "这套闭环的核心是：每一轮学习都必须产生可检查的输出。没有输出，就很容易把“熟悉感”误判为“掌握”。")

    add_heading(doc, "三、每次学 PPT/PDF/代码前的准备", 1)
    add_para(doc, "正式学习前，不要从第一页一路划到最后。先做 10 到 20 分钟的预处理。")
    for item in [
        "扫一遍标题和目录，判断本章属于哪条主线。",
        "标出 3 到 5 个陌生概念，先不要急着查答案。",
        "找出最重要的图、表、公式、伪代码或代码片段。",
        "写下 3 个想弄懂的问题，例如“这个公式怎么来”“这个结构在代码里在哪里”。",
        "判断本章最终应该能做什么题、解释什么实验、读懂什么代码。",
    ]:
        add_bullet(doc, item)
    add_callout(
        doc,
        "学习前的关键提问",
        "不要问“这章讲了什么”。要问：这一章解决什么问题？核心模型是什么？考试怎么考？代码或实验里怎么出现？我最可能在哪里误解？",
    )

    doc.add_page_break()
    add_heading(doc, "四、四层理解法：每个概念都要穿透", 1)
    add_para(doc, "计算机课的概念不能只停在定义层。每个核心知识点都建议用下面四层处理。")
    add_simple_table(
        doc,
        ["层次", "要回答的问题", "例子：信号量"],
        [
            ("直觉层", "它解决什么实际问题？为什么需要它？", "限制多个进程对共享资源的访问，避免竞争和混乱。"),
            ("形式层", "定义、公式、算法步骤、状态转移或系统机制是什么？", "P/V 操作、计数器、等待队列、阻塞与唤醒。"),
            ("代码/实验层", "它在程序、内核、终端输出或实验现象中如何体现？", "sem_wait / sem_post，运行时出现阻塞、同步顺序或死锁。"),
            ("考试层", "老师会怎么考？易错点是什么？", "生产者消费者、互斥顺序、死锁判断、同步关系设计。"),
        ],
        [1300, 3900, 4160],
    )
    add_para(doc, "如果一个概念无法通过这四层，你就应该暂停，补例子或补题，而不是继续堆新内容。")

    add_heading(doc, "五、主动学习：让自己暴露问题", 1)
    add_para(doc, "高级学习不是听更多解释，而是更快发现自己哪里不会。你每学完一个小节，都应该强迫自己做一次小测。")
    for item in [
        "概念题：我能不能用自己的话定义它？",
        "预测题：给一个输入、状态或代码片段，我能不能预测下一步？",
        "推导题：我能不能把公式、递推式或结论从头推出来？",
        "变式题：换一个场景后，我还能不能认出同一模型？",
        "口头解释：我能不能讲给同学或老师听，不依赖原文？",
    ]:
        add_bullet(doc, item)
    add_callout(
        doc,
        "最有价值的错误",
        "做错题不是浪费时间。错误暴露的是你大脑里真正缺失的连接。每个错题都要记录：我当时怎么想的、错在哪里、正确入口是什么、下次如何识别。",
    )

    add_heading(doc, "六、按课程类型调整打法", 1)
    add_heading(doc, "1. 算法与数据结构", 2)
    add_para(doc, "算法课的核心不是背算法名，而是学会建模、推导和证明。每个算法都按这个模板拆。")
    for item in [
        "问题是什么，输入输出是什么，暴力法是什么？",
        "算法相比暴力法改进在哪里？",
        "核心不变量、递推关系或贪心选择是什么？",
        "正确性为什么成立？有没有反例能推翻它？",
        "复杂度是怎样逐层推出来的，而不是直接背结论？",
        "能否手推一个最小样例，并把每一步对应到代码？",
    ]:
        add_bullet(doc, item)
    add_para(doc, "遇到分治、递归、动态规划时，必须追问“问题规模是什么、子问题是什么、边界是什么、每一层代价是什么”。例如不要只记归并排序是 O(nlogn)，而要能说清楚：每层总合并代价是 n，一共有 log n 层。")

    add_heading(doc, "2. 操作系统", 2)
    add_para(doc, "操作系统要用“三线并行”学习：抽象概念、内核机制、实验现象。只背定义会很快失效。")
    for item in [
        "抽象概念：进程、线程、同步、调度、内存、文件、I/O。",
        "内核机制：表、队列、状态、锁、页表、inode、缓冲区。",
        "实验代码：C 程序或 xv6 里哪个变量/函数体现这个机制。",
        "运行现象：终端输出、阻塞顺序、调度顺序、缺页或文件映射结果。",
    ]:
        add_bullet(doc, item)
    add_para(doc, "每学一个机制都问：它解决什么资源冲突？内核维护了什么数据结构？如果没有它会发生什么错误？实验输出如何证明它生效？")

    add_heading(doc, "3. C++ / OOP", 2)
    add_para(doc, "OOP 学习要抓对象生命周期和资源管理，不要只停在封装、继承、多态的口号上。")
    for item in [
        "对象什么时候构造、什么时候析构？",
        "拷贝时发生浅拷贝还是深拷贝？",
        "引用和指针谁拥有资源，谁只是观察？",
        "是否需要自定义析构、拷贝构造、赋值运算符？",
        "const 函数限制了什么，重载改变了什么语义？",
        "运算符重载是否保持了对象直觉？",
    ]:
        add_bullet(doc, item)
    add_para(doc, "看 PPT 上的函数签名时，最好配一个最小 C++ 文件跑一遍。OOP 的很多理解来自运行顺序、拷贝次数和析构时机。")

    add_heading(doc, "4. 汇编 / 微机系统", 2)
    add_para(doc, "汇编要像调试器一样学习。每一行指令都要跟踪状态变化。")
    add_simple_table(
        doc,
        ["指令维度", "必须追踪的问题"],
        [
            ("寄存器", "AX、BX、CX、DX、SP、BP 等是否改变？"),
            ("内存", "访问的是立即数、寄存器、直接地址还是间接地址？"),
            ("标志位", "ZF、CF、SF、OF 是否变化，后续跳转是否依赖它？"),
            ("控制流", "JZ/JNZ/LOOP/CALL/RET 让程序去了哪里？"),
            ("栈", "PUSH/POP/CALL/RET 后栈顶和返回地址如何变化？"),
        ],
        [1800, 7560],
    )

    add_heading(doc, "5. 概率统计", 2)
    add_para(doc, "概率统计最重要的是先识别题型条件，再选择公式。不要看到公式就套。")
    for item in [
        "总体方差已知还是未知？",
        "单样本还是双样本？",
        "独立样本还是配对样本？",
        "样本量大还是小？",
        "要求估计、检验、区间还是无偏性？",
        "自由度从哪里来？",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "七、AI 的正确角色：助教，而不是替代大脑", 1)
    add_para(doc, "AI 最有价值的地方不是直接给答案，而是快速提供解释、问题、反馈、变式题和错因定位。你要让 AI 成为训练系统，而不是答案机器。")
    add_simple_table(
        doc,
        ["正确用法", "避免用法"],
        [
            ("让 AI 基于 PPT/截图/代码解释具体材料。", "让 AI 脱离材料泛泛总结。"),
            ("先写出自己的理解，再让 AI 纠错。", "直接复制 AI 的答案或报告。"),
            ("让 AI 出题、追问、检查推导过程。", "看完 AI 回答就以为自己会了。"),
            ("让 AI 把概念对应到代码、实验、考试题型。", "只让 AI 改写成漂亮笔记。"),
            ("让 AI 生成复习卡和变式题。", "只在考前临时让 AI 押题。"),
        ],
        [4680, 4680],
    )
    add_heading(doc, "可以直接使用的 AI 提示词", 2)
    for item in [
        "先不要告诉我答案，先问我 3 个问题判断我哪里不懂。",
        "我先写出我的理解，你帮我指出错误、遗漏和更准确的表述。",
        "请基于这页 PPT 出 5 道从简单到困难的题，并等我回答后再反馈。",
        "请把这个概念对应到代码、实验现象和考试题型。",
        "请检查我是否能口头解释这道题；如果不能，请追问我。",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "八、笔记系统：不要做 PPT 复刻版", 1)
    add_para(doc, "好笔记不是把老师 PPT 全部抄一遍，而是帮助你下次快速恢复思路、定位误区、继续做题。建议每节笔记固定使用下面结构。")
    add_simple_table(
        doc,
        ["模块", "写什么"],
        [
            ("本节解决的问题", "用一句话说明这一节为什么存在。"),
            ("核心模型/公式/机制", "写定义、递推式、状态图、系统机制或关键代码。"),
            ("最小例子", "手推一个小样例，越小越好。"),
            ("易错点", "记录自己或同学容易误解的位置。"),
            ("典型题", "至少放一道基础题和一道变式题。"),
            ("代码/实验对应", "指出材料中的函数、变量、输出或截图。"),
            ("复习问题", "写 3 到 5 个闭卷也能尝试回答的问题。"),
        ],
        [1900, 7460],
    )
    add_callout(
        doc,
        "动态规划笔记例子",
        "不要只写“dp[i][j] 是最优值”。要写：状态含义、边界、为什么枚举最后一步、手推样例、开区间/闭区间误区、代码循环顺序。",
    )

    add_heading(doc, "九、每日学习节奏", 1)
    add_simple_table(
        doc,
        ["时间块", "建议时长", "任务"],
        [
            ("预习", "20 分钟", "扫标题、标陌生概念、找重要图表、写 3 个问题。"),
            ("深学", "60-90 分钟", "知识地图、前置诊断、四层理解、例题推导、代码/实验连接、小测验。"),
            ("复盘", "15 分钟", "写 5 条核心结论、3 个易错点、3 张复习卡、2 道明天再做的题。"),
        ],
        [1800, 1400, 6160],
    )
    add_para(doc, "这套节奏的重点不是每天学很多章，而是每天把少量内容学到可验证。对专业课来说，慢一点但能推导、能做题、能解释，最后反而更快。")

    add_heading(doc, "十、考试前复习策略", 1)
    add_para(doc, "考前不要重新从第一页 PPT 看起。优先级应该是：错题、老师强调的题型、知识地图、公式定义、完整 PPT。")
    for item in [
        "每章先问：这章 3 个核心概念是什么？",
        "老师最可能考哪 3 种题？",
        "我最容易错在哪里？",
        "我能不能不看资料讲 3 分钟？",
        "我能不能做一道综合题并解释每一步？",
    ]:
        add_bullet(doc, item)
    add_callout(
        doc,
        "考前判断标准",
        "如果你不能不看资料把一道题讲给别人听，说明它还没有真正掌握。考前复习的核心不是重新阅读，而是主动回忆和错题迁移。",
    )

    add_heading(doc, "十一、7 天间隔复习安排", 1)
    add_simple_table(
        doc,
        ["时间点", "复习动作", "完成标准"],
        [
            ("学习后 10 分钟", "闭眼回忆本章结构，再看知识地图补漏。", "能说出 5 个核心点。"),
            ("第 1 天", "做 5 道小题，不看答案先写过程。", "能定位错因。"),
            ("第 3 天", "做 2 道变式题或代码/实验跟踪题。", "能迁移到新场景。"),
            ("第 7 天", "不看资料讲给自己听，并重做错题。", "能完整解释主要模型。"),
            ("考前", "只看错题、知识地图、题型模板。", "能快速进入解题入口。"),
        ],
        [1800, 5100, 2460],
    )

    add_heading(doc, "十二、长期能力训练目标", 1)
    add_para(doc, "从大二开始，你要有意识地训练下面这些能力。它们比某一次作业分数更长期，也会影响后续的编译原理、计网、数据库、机器学习、科研阅读和实习面试。")
    for item in [
        "抽象能力：从具体题目中提炼模型。",
        "推导能力：不是背结论，而是能推出结论。",
        "代码阅读能力：看懂别人代码的结构和意图。",
        "实验验证能力：用运行结果证明理解。",
        "表达能力：能讲给老师、同学、未来面试官听。",
        "复盘能力：知道自己错在哪里，并能设计下一次训练。",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "十三、下一次学习就照着做的清单", 1)
    add_simple_table(
        doc,
        ["阶段", "检查项"],
        [
            ("学习前", "明确今天学哪一章；准备 PPT/PDF/代码/作业题；写下 3 个想搞懂的问题。"),
            ("学习中", "先看知识地图；每 20 分钟做一次小题；每个概念都连接代码或实验；先说自己的理解再让 AI 纠正。"),
            ("学习后", "写 5 条核心结论；写 3 个易错点；做 3 张复习卡；留 2 道明天再做的题。"),
        ],
        [1600, 7760],
    )
    add_callout(
        doc,
        "一句话总结",
        "你真正要培养的不是“更会问 ChatGPT”，而是建立一个强学习系统：先理解结构，再主动输出，用题目和代码检验，用错误和复习巩固。",
        fill="FFF8E5",
    )

    add_heading(doc, "附录：推荐保存到 ChatGPT Project 的课程协议", 1)
    add_para(doc, "每门课可以建立一个单独 Project，例如“操作系统”“数据结构”“算法分析”“微机系统”“OOP”。把课程 PPT、实验要求、代码、作业截图、错题笔记放在同一个空间，并使用下面的简化协议。")
    add_callout(
        doc,
        "课程 AI 助教协议",
        "请基于我上传的课程材料教学。每次先给知识地图，再诊断前置知识；每个概念按直觉层、形式层、代码/实验层、考试层讲解；讲完一小节就出题检查；最后输出易错点、复习卡、变式题和下次学习提示词。不要脱离材料编造内容。",
    )

    add_heading(doc, "参考依据", 1)
    sources = [
        ("Active learning increases student performance in science, engineering, and mathematics", "https://www.pnas.org/doi/10.1073/pnas.1319030111"),
        ("Strengthening the Student Toolbox: effective learning techniques", "https://www.aft.org/ae/fall2013/dunlosky"),
        ("MIT Teaching + Learning Lab: Metacognition", "https://tll.mit.edu/teaching-resources/how-people-learn/metacognition/"),
        ("MIT TEAL + MITx blended classroom", "https://openlearning.mit.edu/mit-faculty/residential-digital-innovations/teal-mitx"),
        ("MIT 6.006 Introduction to Algorithms syllabus", "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-fall-2011/pages/syllabus/"),
        ("Stanford Teaching Commons: Problem sets", "https://teachingcommons.stanford.edu/news/problem-sets"),
        ("OpenAI Help: ChatGPT Study Mode", "https://help.openai.com/en/articles/11780217-chatgpt-study-mode-faq"),
    ]
    for label, url in sources:
        p = doc.add_paragraph(style="List Bullet")
        set_paragraph_spacing(p, before=0, after=4, line=1.2)
        add_hyperlink(p, label, url)

    doc.save(DOCX_PATH)
    return DOCX_PATH


if __name__ == "__main__":
    path = build_document()
    print(path)
