"""Build the two-page Chinese course report from pipeline outputs.

This auxiliary script is not part of the analysis dependency set. It requires
python-docx and Pillow, then uses Microsoft Word for PDF export.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "tables"
FIGURES = ROOT / "results" / "figures"
DOCS = ROOT / "docs"


def _set_font(run, name: str, size: float, *, bold: bool = False, color: str = "000000") -> None:
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def _set_cell_margins(cell, top: int = 35, bottom: int = 35, left: int = 65, right: int = 65) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for name, value in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = tc_mar.find(qn(f"w:{name}"))
        if node is None:
            node = OxmlElement(f"w:{name}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def _add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("SciBiblio  |  v1.0  |  第 ")
    _set_font(run, "宋体", 7, color="667085")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)
    run = paragraph.add_run(" 页")
    _set_font(run, "宋体", 7, color="667085")


def _make_figure_montage() -> Path:
    """Combine the four pipeline figures into one compact report figure."""

    panels = [
        ("(a) 年度样本与篇均引用", FIGURES / "publications_by_year.png"),
        ("(b) 高频研究概念", FIGURES / "top_keywords.png"),
        ("(c) 主要概念年度变化", FIGURES / "keyword_trends.png"),
        ("(d) 概念共现网络", FIGURES / "keyword_cooccurrence_network.png"),
    ]
    cell_width, cell_height = 1050, 690
    margin = 26
    canvas = Image.new("RGB", (cell_width * 2 + margin * 3, cell_height * 2 + margin * 3), "white")
    draw = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 22)
    for index, (label, path) in enumerate(panels):
        image = Image.open(path).convert("RGB")
        image.thumbnail((cell_width - 20, cell_height - 45), Image.Resampling.LANCZOS)
        column, row = index % 2, index // 2
        x0 = margin + column * (cell_width + margin)
        y0 = margin + row * (cell_height + margin)
        draw.rectangle((x0, y0, x0 + cell_width, y0 + cell_height), outline="#D5DAE1", width=2)
        draw.text((x0 + 12, y0 + 9), label, fill="#1F2937", font=label_font)
        x = x0 + (cell_width - image.width) // 2
        y = y0 + 40 + (cell_height - 45 - image.height) // 2
        canvas.paste(image, (x, y))
    output = DOCS / "report_figures.png"
    canvas.save(output, quality=95)
    return output


def _add_body(document: Document, text: str, *, size: float = 9.2, first_indent: bool = True) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.line_spacing = 1.03
    if first_indent:
        paragraph.paragraph_format.first_line_indent = Pt(size * 2)
    run = paragraph.add_run(text)
    _set_font(run, "宋体", size)


def _add_heading(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(1)
    run = paragraph.add_run(text)
    _set_font(run, "黑体", 10.3, bold=True, color="17365D")


def build_docx() -> Path:
    """Create the Word report with current pipeline statistics."""

    DOCS.mkdir(parents=True, exist_ok=True)
    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    yearly = pd.read_csv(RESULTS / "yearly_trends.csv")
    montage = _make_figure_montage()

    document = Document()
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.25)
    section.bottom_margin = Cm(1.2)
    section.left_margin = Cm(1.55)
    section.right_margin = Cm(1.55)
    section.header_distance = Cm(0.5)
    section.footer_distance = Cm(0.45)

    normal = document.styles["Normal"]
    normal.font.name = "宋体"
    normal.font.size = Pt(9.2)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.paragraph_format.space_after = Pt(0)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(1)
    run = title.add_run("新能源汽车供应链研究的文献题录分析")
    _set_font(run, "黑体", 16, bold=True, color="17365D")

    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(3)
    run = subtitle.add_run("——基于 OpenAlex 与 Python 的可复现分析流水线")
    _set_font(run, "楷体", 10.5, bold=True, color="374151")

    meta = document.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.paragraph_format.space_after = Pt(4)
    run = meta.add_run("姓名：____________    学号：____________    方向 B：科研题录分析    2026-12-23")
    _set_font(run, "宋体", 8.2, color="4B5563")

    abstract = document.add_table(rows=1, cols=1)
    abstract.alignment = WD_TABLE_ALIGNMENT.CENTER
    abstract.autofit = True
    cell = abstract.cell(0, 0)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    _set_cell_margins(cell, top=55, bottom=55, left=90, right=90)
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), "EAF2F8")
    cell._tc.get_or_add_tcPr().append(shading)
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(1)
    paragraph.paragraph_format.line_spacing = 1.02
    run = paragraph.add_run("摘  要：")
    _set_font(run, "黑体", 8.7, bold=True)
    run = paragraph.add_run(
        "面向新能源汽车供应链研究，构建“题录读取—字段校验—清洗去重—统计分析—可视化—日志审计”的 Python 流水线。"
        "数据来自 OpenAlex 2020—2025 年 article 元数据，经 Electric vehicle 与供应链相关概念交叉过滤、本地主题筛选和年度分层抽样，保留 150 条记录。"
        "结果显示：electric vehicle、supply chain、battery (electricity) 和 circular economy 分别出现于 143、81、72、45 篇文献；"
        "electric vehicle 与 supply chain 的文档共现权重为 78，与 battery 为 70。研究主题由整车供应链协调延伸至动力电池、闭环回收、循环经济与政策激励。"
        "项目通过 YAML 配置、CLI、固定随机种子、12 个 pytest 测试和运行日志保证可复现性。"
    )
    _set_font(run, "宋体", 8.5)
    paragraph = cell.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run("关键词：")
    _set_font(run, "黑体", 8.4, bold=True)
    run = paragraph.add_run("新能源汽车；供应链；文献计量；OpenAlex；Python")
    _set_font(run, "宋体", 8.4)

    _add_heading(document, "1  研究背景与目标")
    _add_body(
        document,
        "新能源汽车供应链覆盖关键矿产、电池、整车、销售、充换电和退役电池回收等环节，兼具运营协调、技术创新、环境治理与政策依赖等特征。"
        "附件《我国新能源汽车供应链的研究现状、热点与发展趋势》以 CNKI/CiteSpace 分析了国内文献，为本课题提供领域背景，但其 608 条记录不是本项目的计算数据。"
        "本项目选择方向 B，目标是构造一份可审计、可重跑的英文题录样本，识别主要研究概念与共现结构，并用工程化代码完整展示 Python 数据处理能力。",
    )

    _add_heading(document, "2  数据来源与预处理")
    _add_body(
        document,
        "数据来自 OpenAlex works 端点，检索日期为 2026-12-23。API 过滤限定为 2020-01-01 至 2025-12-31、article，并要求命中概念 Electric vehicle（C2776422217）及 Supply chain、Circular economy、Waste management、Automotive industry 之一。"
        "未使用会检索全文的 search 字段，以避免仅在参考文献中出现相关词的论文造成主题漂移。每年下载按引用数降序的 200 条候选，六年合并 1200 条；本地题名/概念二次筛选后为 219 条，最终按年度配额并补充全局高引用候选保留 150 条。",
    )
    _add_body(
        document,
        "清洗时统一 DOI 大小写和 resolver 前缀；无 DOI 记录以“规范化题名+年份”回退；剔除空题名、非法年份和范围外年份；引用数转整数并将负值截断为 0；同一键保留引用数最高记录；概念字段拆分为去重关键词集，并移除泛学科及明显错配标签。"
        "本次样本清洗后仍为 150 条，删除重复和范围外记录均为 0。该样本是透明规则下的高引用策展样本，不是领域完整普查。",
    )

    _add_heading(document, "3  方法与程序设计")
    _add_body(
        document,
        "程序按 config、io、processing、analysis、visualization、pipeline 和 cli 分层。入口 python -m scibiblio run --config configs/default.yaml 读取 YAML 后依次执行 CSV 字段校验、数据清洗、年度趋势、文档级关键词频次、关键词年度计数和 Top 15 概念共现，输出 CSV、JSON、日志和 4 张 PNG。"
        "相对路径以项目根目录解析，不硬编码账户或机器路径；网络图使用固定随机种子。预期异常被转换为 ConfigError、DataValidationError 或 AnalysisError，并由 CLI 返回可读错误。",
    )

    _add_heading(document, "4  主要结果")
    table = document.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    headers = ["年份", "样本量", "总引用", "篇均引用"]
    for index, text in enumerate(headers):
        cell = table.rows[0].cells[index]
        _set_cell_margins(cell)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(text)
        _set_font(run, "黑体", 8.1, bold=True)
        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), "DCE6F1")
        cell._tc.get_or_add_tcPr().append(shading)
    for row in yearly.itertuples(index=False):
        cells = table.add_row().cells
        values = [
            int(row.publication_year),
            int(row.publications),
            int(row.total_citations),
            f"{row.mean_citations:.2f}",
        ]
        for cell, value in zip(cells, values, strict=True):
            _set_cell_margins(cell)
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run(str(value))
            _set_font(run, "Times New Roman", 8.0)
    caption = document.add_paragraph()
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_after = Pt(2)
    run = caption.add_run("表 1  年度样本与引用概况（总引用 9853 次，篇均 65.69 次）")
    _set_font(run, "宋体", 7.8, bold=True, color="4B5563")

    _add_body(
        document,
        "Top 15 概念中，electric vehicle、supply chain、battery (electricity)、circular economy 为四个核心节点；sustainability、reuse、automotive industry、remanufacturing、subsidy、life-cycle assessment、waste management、greenhouse gas 和 reverse logistics 构成外围主题。"
        "共现网络中 electric vehicle–supply chain（78）、battery (electricity)–electric vehicle（70）、circular economy–electric vehicle（42）、battery (electricity)–supply chain（36）最强，说明样本主干集中在整车链条、动力电池以及循环/回收治理三条交叉路径。",
    )
    figure = document.add_paragraph()
    figure.alignment = WD_ALIGN_PARAGRAPH.CENTER
    figure.paragraph_format.space_after = Pt(1)
    figure.add_run().add_picture(str(montage), width=Cm(17.6))
    caption = document.add_paragraph()
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_after = Pt(1)
    run = caption.add_run("图 1  年度趋势、高频概念、概念演化与共现网络")
    _set_font(run, "宋体", 7.8, bold=True, color="4B5563")

    _add_heading(document, "5  验证、讨论与局限")
    _add_body(
        document,
        "验证采用三层机制：使用已知权重的小样本测试关键词频次和共现阈值；pytest 共 12 项测试覆盖 DOI/标题边界、年份、去重、缺列、配置、汇总表与异常路径，结果为 12 passed；从命令行重跑后得到 150 条清洗记录、7 个表格/JSON 文件和 4 张图，结果与日志一致。"
        "与附件的中文 CiteSpace 研究对照，二者都显示动力电池、回收与政策治理的重要性；本项目英文高引用样本更突出 circular economy、life-cycle assessment 和 reverse logistics。差异来自数据库、语言、年份、筛选和抽样规则，不能据此比较国内外研究规模。",
    )
    _add_body(
        document,
        "主要局限包括：单一数据库；高引用排序对早期文献更有利；OpenAlex 概念粒度与作者关键词并不等同；年度样本量受 25 条基础配额和补齐策略影响；共现只反映标签共同出现，不证明因果关系。后续可接入 CNKI、Scopus 或 Web of Science 多库样本，按全文编码、作者机构消歧和突现词方法扩展。",
    )

    _add_heading(document, "6  结论")
    _add_body(
        document,
        "项目完成了从公开题录到可复核结论的完整 Python 流程。样本表明，新能源汽车供应链研究以整车供应链和动力电池为核心，并向循环经济、回收再制造、生命周期评价及政策激励延伸。"
        "代码、配置、测试、样例数据、结果和 AI 使用记录共同构成可克隆、可运行、可审计的课程作业。AI 辅助了框架、排错和文字组织，检索设计、参数选择与结果核验由作者完成，详见 AI_USAGE.md。",
    )

    references = document.add_paragraph()
    references.paragraph_format.space_before = Pt(3)
    references.paragraph_format.space_after = Pt(0)
    run = references.add_run(
        "参考文献：[1] PRIEM J, PIWOWAR H, ORR R. OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts[EB/OL]. arXiv:2205.01833, 2022. "
        "[2] DONTHU N, KUMAR S, MUKHERJEE D, et al. How to conduct a bibliometric analysis: An overview and guidelines[J]. Journal of Business Research, 2021, 133: 285-296. "
        "[3] 李兴渝, 付佳, 曾豪. 我国新能源汽车供应链的研究现状、热点与发展趋势——基于CiteSpace的文献计量可视化分析[Z]. 2026. "
        "[4] OpenAlex API Documentation[EB/OL]. https://docs.openalex.org/."
    )
    _set_font(run, "宋体", 6.7, color="374151")

    footer = section.footer.paragraphs[0]
    _add_page_number(footer)

    output = DOCS / "report.docx"
    document.save(output)
    return output


def build_pdf() -> Path:
    """Create a directly laid out two-page PDF without Office automation."""

    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    top = summary["keyword_statistics"]["top_keywords"]
    montage = DOCS / "report_figures.png"
    output = DOCS / "report.pdf"

    pdfmetrics.registerFont(
        TTFont("SimSunReport", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0)
    )
    pdfmetrics.registerFont(TTFont("SimHeiReport", "C:/Windows/Fonts/simhei.ttf"))

    styles = {
        "title": ParagraphStyle(
            "Title",
            fontName="SimHeiReport",
            fontSize=17,
            leading=21,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#17365D"),
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            fontName="SimHeiReport",
            fontSize=10.2,
            leading=13,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#374151"),
            spaceAfter=3,
        ),
        "meta": ParagraphStyle(
            "Meta",
            fontName="SimSunReport",
            fontSize=7.8,
            leading=10,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#4B5563"),
            spaceAfter=5,
        ),
        "abstract": ParagraphStyle(
            "Abstract",
            fontName="SimSunReport",
            fontSize=8.1,
            leading=10.4,
            alignment=TA_JUSTIFY,
            wordWrap="CJK",
            spaceAfter=0,
        ),
        "heading": ParagraphStyle(
            "Heading",
            fontName="SimHeiReport",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#17365D"),
            spaceBefore=5,
            spaceAfter=1,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "Body",
            fontName="SimSunReport",
            fontSize=8.45,
            leading=10.75,
            alignment=TA_JUSTIFY,
            firstLineIndent=17,
            wordWrap="CJK",
            spaceAfter=1.5,
        ),
        "caption": ParagraphStyle(
            "Caption",
            fontName="SimSunReport",
            fontSize=7.3,
            leading=9,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#4B5563"),
            spaceAfter=2,
        ),
        "table": ParagraphStyle(
            "Table",
            fontName="SimSunReport",
            fontSize=7.5,
            leading=9.3,
            alignment=TA_LEFT,
            wordWrap="CJK",
        ),
        "table_head": ParagraphStyle(
            "TableHead",
            fontName="SimHeiReport",
            fontSize=7.5,
            leading=9.3,
            alignment=TA_CENTER,
        ),
        "reference": ParagraphStyle(
            "Reference",
            fontName="SimSunReport",
            fontSize=6.4,
            leading=8.1,
            alignment=TA_JUSTIFY,
            wordWrap="CJK",
        ),
    }

    def heading(text: str) -> Paragraph:
        return Paragraph(text, styles["heading"])

    def body(text: str) -> Paragraph:
        return Paragraph(text, styles["body"])

    def footer(canvas, document) -> None:
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#D5DAE1"))
        canvas.setLineWidth(0.5)
        canvas.line(1.35 * cm, 0.82 * cm, A4[0] - 1.35 * cm, 0.82 * cm)
        canvas.setFont("SimSunReport", 6.5)
        canvas.setFillColor(colors.HexColor("#667085"))
        canvas.drawString(1.35 * cm, 0.55 * cm, "SciBiblio | v1.0 | 新能源汽车供应链文献题录分析")
        canvas.drawRightString(A4[0] - 1.35 * cm, 0.55 * cm, f"第 {document.page} 页 / 共 2 页")
        canvas.restoreState()

    story = []
    story.append(Paragraph("新能源汽车供应链研究的文献题录分析", styles["title"]))
    story.append(Paragraph("——基于 OpenAlex 与 Python 的可复现分析流水线", styles["subtitle"]))
    story.append(
        Paragraph(
            "姓名：____________    学号：____________    方向 B：科研题录分析    2026-12-23",
            styles["meta"],
        )
    )

    abstract_text = (
        "<b>摘  要：</b>面向新能源汽车供应链研究，构建“题录读取—字段校验—清洗去重—统计分析—可视化—日志审计”的 Python 流水线。"
        "数据来自 OpenAlex 2020—2025 年 article 元数据，经 Electric vehicle 与供应链相关概念交叉过滤、本地主题筛选和年度分层抽样，保留 150 条记录。"
        "结果显示：electric vehicle、supply chain、battery (electricity) 和 circular economy 分别出现于 143、81、72、45 篇文献；"
        "electric vehicle 与 supply chain 的文档共现权重为 78，与 battery 为 70。研究主题由整车供应链协调延伸至动力电池、闭环回收、循环经济与政策激励。"
        "项目通过 YAML 配置、CLI、固定随机种子、12 个 pytest 测试和运行日志保证可复现性。<br/>"
        "<b>关键词：</b>新能源汽车；供应链；文献计量；OpenAlex；Python"
    )
    abstract = Table(
        [[Paragraph(abstract_text, styles["abstract"])]],
        colWidths=[18.1 * cm],
    )
    abstract.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EAF2F8")),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#C7D6E5")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([abstract, Spacer(1, 2)])

    story.append(heading("1  研究背景与目标"))
    story.append(
        body(
            "新能源汽车供应链覆盖关键矿产、电池、整车、销售、充换电和退役电池回收等环节，兼具运营协调、技术创新、环境治理与政策依赖等特征。"
            "附件《我国新能源汽车供应链的研究现状、热点与发展趋势》以 CNKI/CiteSpace 分析了国内文献，为本课题提供领域背景，但其 608 条记录不是本项目的计算数据。"
            "本项目选择方向 B，目标是构造一份可审计、可重跑的英文题录样本，识别主要研究概念与共现结构，并用工程化代码完整展示 Python 数据处理能力。"
        )
    )

    story.append(heading("2  数据来源与预处理"))
    story.append(
        body(
            "数据来自 OpenAlex works 端点，检索日期为 2026-12-23。API 过滤限定为 2020-01-01 至 2025-12-31、article，并要求命中概念 Electric vehicle（C2776422217）及 Supply chain、Circular economy、Waste management、Automotive industry 之一。"
            "未使用会检索全文的 search 字段，以避免仅在参考文献中出现相关词的论文造成主题漂移。每年下载按引用数降序的 200 条候选，六年合并 1200 条；本地题名/概念二次筛选后为 219 条，最终按每年 25 条基础配额并补充全局高引用候选保留 150 条。"
        )
    )
    story.append(
        body(
            "清洗时统一 DOI 大小写和 resolver 前缀；无 DOI 记录以“规范化题名+年份”回退；剔除空题名、非法年份和范围外年份；引用数转整数并将负值截断为 0；同一键保留引用数最高记录；概念字段拆分为去重关键词集，并移除泛学科及明显错配标签。"
            "本次样本清洗后仍为 150 条，删除重复和范围外记录均为 0。该样本是透明规则下的高引用策展样本，不是领域完整普查。"
        )
    )

    story.append(heading("3  方法与程序设计"))
    story.append(
        body(
            "程序按 config、io、processing、analysis、visualization、pipeline 和 cli 分层。入口 python -m scibiblio run --config configs/default.yaml 读取 YAML 后依次执行 CSV 字段校验、数据清洗、年度趋势、文档级关键词频次、关键词年度计数和 Top 15 概念共现，输出 CSV、JSON、日志和 4 张 PNG。"
            "相对路径以项目根目录解析，不硬编码账户或机器路径；网络图使用固定随机种子。预期异常被转换为 ConfigError、DataValidationError 或 AnalysisError，并由 CLI 返回可读错误。"
        )
    )

    overview_rows = [
        [
            Paragraph("数据快照", styles["table_head"]),
            Paragraph("1200 条候选 → 219 条主题筛选 → 150 条最终样本", styles["table"]),
        ],
        [
            Paragraph("时间与类型", styles["table_head"]),
            Paragraph("2020—2025 年；OpenAlex article；检索日 2026-12-23", styles["table"]),
        ],
        [
            Paragraph("引用概况", styles["table_head"]),
            Paragraph("总引用 9853；篇均 65.69；中位数 38；最高 800", styles["table"]),
        ],
        [
            Paragraph("核心概念", styles["table_head"]),
            Paragraph(
                f"{top[0]['keyword']} {top[0]['document_count']}；"
                f"{top[1]['keyword']} {top[1]['document_count']}；"
                f"{top[2]['keyword']} {top[2]['document_count']}；"
                f"{top[3]['keyword']} {top[3]['document_count']}",
                styles["table"],
            ),
        ],
        [
            Paragraph("共现与去噪", styles["table_head"]),
            Paragraph("Top 15 概念形成 76 条边；electric vehicle–supply chain 权重 78；259 个去噪后概念", styles["table"]),
        ],
        [
            Paragraph("运行验证", styles["table_head"]),
            Paragraph("pytest 12 passed；输出 7 个表格/JSON、4 张图和 1 份日志", styles["table"]),
        ],
    ]
    overview = Table(overview_rows, colWidths=[2.7 * cm, 15.4 * cm], repeatRows=0)
    overview.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B8C7D9")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#DCE6F1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ]
        )
    )
    story.extend(
        [
            Spacer(1, 3),
            Paragraph("表 1  数据、分析与验证概况", styles["caption"]),
            overview,
            PageBreak(),
        ]
    )

    story.append(heading("4  主要结果"))
    story.append(
        body(
            "Top 15 概念中，electric vehicle、supply chain、battery (electricity)、circular economy 为四个核心节点；sustainability、reuse、automotive industry、remanufacturing、subsidy、life-cycle assessment、waste management、greenhouse gas 和 reverse logistics 构成外围主题。"
            "共现网络中 electric vehicle–supply chain（78）、battery (electricity)–electric vehicle（70）、circular economy–electric vehicle（42）、battery (electricity)–supply chain（36）最强。"
            "2020—2025 年样本量依次为 21、18、24、25、36、26 篇；篇均引用从 106.86 降至 32.88，主要反映引用积累时间，不应解释为研究质量下降。"
        )
    )

    with Image.open(montage) as image:
        image_ratio = image.width / image.height
    image_width = 17.8 * cm
    story.append(RLImage(str(montage), width=image_width, height=image_width / image_ratio))
    story.append(Paragraph("图 1  年度趋势、高频概念、概念演化与共现网络", styles["caption"]))
    story.append(
        body(
            "从主题结构看，样本主干集中在整车链条、动力电池以及循环/回收治理三条交叉路径：供应链研究连接采购、定价与协同；电池研究连接材料、梯次利用与再制造；循环经济研究连接逆向物流、生命周期评价和温室气体。"
        )
    )

    story.append(heading("5  验证、讨论与局限"))
    story.append(
        body(
            "验证采用三层机制：使用已知权重的小样本测试关键词频次和共现阈值；pytest 共 12 项测试覆盖 DOI/标题边界、年份、去重、缺列、配置、汇总表与异常路径，结果为 12 passed；从命令行重跑后得到 150 条清洗记录、7 个表格/JSON 文件和 4 张图，结果与日志一致。"
            "与附件的中文 CiteSpace 研究对照，二者都显示动力电池、回收与政策治理的重要性；本项目英文高引用样本更突出 circular economy、life-cycle assessment 和 reverse logistics。差异来自数据库、语言、年份、筛选和抽样规则。"
        )
    )
    story.append(
        body(
            "主要局限包括：单一数据库；高引用排序对早期文献更有利；OpenAlex 概念粒度与作者关键词并不等同；年度样本量受配额和补齐策略影响；共现只反映标签共同出现，不证明因果关系。后续可接入 CNKI、Scopus 或 Web of Science 多库样本，结合全文编码、作者机构消歧和突现词方法。"
        )
    )

    story.append(heading("6  结论"))
    story.append(
        body(
            "项目完成了从公开题录到可复核结论的完整 Python 流程。样本表明，新能源汽车供应链研究以整车供应链和动力电池为核心，并向循环经济、回收再制造、生命周期评价及政策激励延伸。"
            "代码、配置、测试、样例数据、结果和 AI 使用记录共同构成可克隆、可运行、可审计的课程作业。AI 辅助了框架、排错和文字组织，检索设计、参数选择与结果核验由作者完成，详见 AI_USAGE.md。"
        )
    )
    story.append(
        Paragraph(
            "参考文献：[1] PRIEM J, PIWOWAR H, ORR R. OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts[EB/OL]. arXiv:2205.01833, 2022. "
            "[2] DONTHU N, KUMAR S, MUKHERJEE D, et al. How to conduct a bibliometric analysis: An overview and guidelines[J]. Journal of Business Research, 2021, 133: 285-296. "
            "[3] 李兴渝, 付佳, 曾豪. 我国新能源汽车供应链的研究现状、热点与发展趋势——基于CiteSpace的文献计量可视化分析[Z]. 2026. "
            "[4] OpenAlex API Documentation[EB/OL]. https://docs.openalex.org/.",
            styles["reference"],
        )
    )

    document = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=1.35 * cm,
        rightMargin=1.35 * cm,
        topMargin=1.15 * cm,
        bottomMargin=1.05 * cm,
        title="新能源汽车供应链研究的文献题录分析",
        author="研究生 Python 期末大作业",
        subject="方向 B：科研题录或科研文本分析",
    )
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output


if __name__ == "__main__":
    print(build_docx())
    print(build_pdf())
