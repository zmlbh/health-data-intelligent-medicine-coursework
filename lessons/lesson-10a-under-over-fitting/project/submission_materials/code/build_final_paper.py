from pathlib import Path
from copy import deepcopy
import re
import pandas as pd
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "generated" / "欠拟合与过拟合识别_中文双栏论文.docx"
EVIDENCE = BASE / "results"
FIG = BASE / "figures"
OLD_FIG = BASE / "figures"
OUT.parent.mkdir(parents=True, exist_ok=True)


def font(run, size=9, bold=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    run.font.size = Pt(size + (0.8 if size >= 8 else 0.25)); run.bold = bold; run.font.color.rgb = RGBColor(0, 0, 0)


def set_border(cell, **edges):
    tcPr = cell._tc.get_or_add_tcPr(); borders = tcPr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders"); tcPr.append(borders)
    for edge, opts in edges.items():
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}"); borders.append(node)
        for k, v in opts.items(): node.set(qn(f"w:{k}"), str(v))


BLACK = {"val": "single", "sz": "8", "color": "000000", "space": "0"}
NONE = {"val": "nil"}


def set_cell(cell, text, bold=False, size=7.4):
    text = re.sub(r"\s+", " ", str(text)).strip()
    text = re.sub(r"(?<=[A-Za-z0-9])\s+(?=[\u4e00-\u9fff])|(?<=[\u4e00-\u9fff])\s+(?=[A-Za-z0-9])", "", str(text))
    cell.text = ""; cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0); p.paragraph_format.space_before = Pt(0)
    r = p.add_run(str(text)); font(r, size, bold)


def three_line_table(doc, rows, widths, title=None):
    if title:
        cp = doc.add_paragraph()
        cp.paragraph_format.keep_with_next = True
        cp.paragraph_format.space_before = Pt(1)
        cp.paragraph_format.space_after = Pt(1)
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = cp.add_run(title); font(r, 7.3, False)
    table = doc.add_table(rows=len(rows), cols=len(rows[0])); table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    for j, width in enumerate(widths):
        table.columns[j].width = Cm(width)
    for i, row in enumerate(rows):
        target_row = i
        for j, value in enumerate(row):
            cell = table.cell(target_row, j); cell.width = Cm(widths[j]); set_cell(cell, value, i == 0)
            # 无左右外框；内部列之间保留黑色分隔线；仅表顶、表头下和表底为横线。
            opts = {"left": NONE, "right": BLACK if j < len(row)-1 else NONE, "top": NONE, "bottom": NONE}
            if i == 0: opts["top"] = BLACK; opts["bottom"] = BLACK
            if i == len(rows)-1: opts["bottom"] = BLACK
            set_border(cell, **opts)
    return table


def para(doc, text="", size=9, first=True, before=0, after=0, align=None):
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"(?<=[A-Za-z0-9])\s+(?=[\u4e00-\u9fff])|(?<=[\u4e00-\u9fff])\s+(?=[A-Za-z0-9])", "", text)
    p = doc.add_paragraph(); p.paragraph_format.first_line_indent = Cm(.65 if first else 0)
    p.paragraph_format.line_spacing = 1.15; p.paragraph_format.space_before = Pt(before); p.paragraph_format.space_after = Pt(after)
    if align is not None: p.alignment = align
    r = p.add_run(text); font(r, size)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph(); p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(2 if level == 1 else 1); p.paragraph_format.space_after = Pt(0)
    r = p.add_run(text); font(r, 10 if level == 1 else 9.2, True)
    return p


def column_break(doc):
    # 版面紧凑时不强制跳栏，避免在Word中产生大块空白。
    return None


def bookmark(p, name, ident):
    start = OxmlElement("w:bookmarkStart"); start.set(qn("w:id"), str(ident)); start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd"); end.set(qn("w:id"), str(ident)); p._p.insert(0, start); p._p.append(end)


def citation(p, numbers):
    groups=[]; start=prev=numbers[0]
    for n in numbers[1:]:
        if n==prev+1: prev=n
        else: groups.append((start,prev)); start=prev=n
    groups.append((start,prev))
    for start,prev in groups:
        label=f"[{start}]" if start==prev else f"[{start}-{prev}]"
        link = OxmlElement("w:hyperlink"); link.set(qn("w:anchor"), f"ref{start}"); link.set(qn("w:history"), "1")
        r = OxmlElement("w:r"); prop = OxmlElement("w:rPr")
        color = OxmlElement("w:color"); color.set(qn("w:val"), "000000"); prop.append(color)
        underline = OxmlElement("w:u"); underline.set(qn("w:val"), "none"); prop.append(underline)
        va = OxmlElement("w:vertAlign"); va.set(qn("w:val"), "superscript"); prop.append(va)
        r.append(prop); t = OxmlElement("w:t"); t.text = label; r.append(t); link.append(r); p._p.append(link)


def cited_para(doc, lead, nums, tail="", size=9):
    p = para(doc, lead, size=size); citation(p, nums)
    if tail: r = p.add_run(tail); font(r, size)
    return p


def caption(doc, text):
    p = para(doc, text, size=7.3, first=False, before=1, after=2, align=WD_ALIGN_PARAGRAPH.CENTER)
    p.paragraph_format.keep_with_next = True
    return p


def image(doc, filename, width=8.45):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(1); p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(FIG / filename), width=Cm(width)); return p

def old_image(doc, filename, width=7.45):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(OLD_FIG / filename), width=Cm(width)); return p


def set_columns(section, n):
    cols = section._sectPr.xpath("./w:cols")[0]
    cols.set(qn("w:num"), str(n)); cols.set(qn("w:space"), "360")


def full_width_image(doc, filename, width=16.1):
    return image(doc, filename, width=7.45)


def math_run(text):
    r = OxmlElement("m:r"); t = OxmlElement("m:t"); t.text = text; r.append(t); return r


def math_sub(base, sub):
    node = OxmlElement("m:sSub"); e = OxmlElement("m:e"); e.append(math_run(base)); s = OxmlElement("m:sub"); s.append(math_run(sub)); node.extend([e, s]); return node


def equation(doc, parts, no):
    table = doc.add_table(rows=1, cols=2); table.autofit = False; table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c in table.rows[0].cells: set_border(c, left=NONE, right=NONE, top=NONE, bottom=NONE)
    table.cell(0,0).width = Cm(6.8); table.cell(0,1).width = Cm(.7)
    mid = table.cell(0,0).paragraphs[0]; mid.alignment = WD_ALIGN_PARAGRAPH.CENTER
    mathpara = OxmlElement("m:oMathPara"); omath = OxmlElement("m:oMath")
    for kind, a, *rest in parts:
        omath.append(math_sub(a, rest[0]) if kind == "sub" else math_run(a))
    mathpara.append(omath); mid._p.append(mathpara)
    right = table.cell(0,1).paragraphs[0]; right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = right.add_run(f"({no})"); font(r, 8.5)


def refs(doc):
    records = [
        "Ambroise C, McLachlan GJ. Selection bias in gene extraction on the basis of microarray gene-expression data. Proceedings of the National Academy of Sciences. 2002;99(10):6562-6566. doi:10.1073/pnas.102102699.",
        "Varma S, Simon R. Bias in error estimation when using cross-validation for model selection. BMC Bioinformatics. 2006;7:91. doi:10.1186/1471-2105-7-91.",
        "Kaufman S, Rosset S, Perlich C, Stitelman O. Leakage in data mining: formulation, detection, and avoidance. ACM Transactions on Knowledge Discovery from Data. 2012;6(4):15. doi:10.1145/2382577.2382579.",
        "Kapoor S, Narayanan A. Leakage and the reproducibility crisis in machine-learning-based science. Patterns. 2023;4:100804. doi:10.1016/j.patter.2023.100804.",
        "Varoquaux G. Cross-validation failure: small sample sizes lead to large error bars. NeuroImage. 2018;180:68-77. doi:10.1016/j.neuroimage.2017.06.061.",
        "Roberts DR, et al. Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. Ecography. 2017;40:913-929. doi:10.1111/ecog.02881.",
        "Zech JR, et al. Variable generalization performance of a deep learning model to detect pneumonia in chest radiographs. PLOS Medicine. 2018;15:e1002683. doi:10.1371/journal.pmed.1002683.",
        "Badgeley MA, et al. Deep learning predicts hip fracture using confounding patient and healthcare variables. npj Digital Medicine. 2019;2:31. doi:10.1038/s41746-019-0105-1.",
        "Norgeot B, et al. Minimum information about clinical artificial intelligence modeling: the MI-CLAIM checklist. Nature Medicine. 2020;26:1320-1324. doi:10.1038/s41591-020-1041-y.",
        "Moons KGM, et al. TRIPOD+AI statement: updated guidance for reporting clinical prediction models that use regression or machine learning methods. BMJ. 2024;385:e078378. doi:10.1136/bmj-2023-078378.",
        "Collins GS, Reitsma JB, Altman DG, Moons KGM. Transparent Reporting of a multivariable prediction model for Individual Prognosis Or Diagnosis (TRIPOD): The TRIPOD Statement. Annals of Internal Medicine. 2015;162:55-63. doi:10.7326/M14-0697.",
        "Wolff RF, et al. PROBAST: A Tool to Assess the Risk of Bias and Applicability of Prediction Model Studies. Annals of Internal Medicine. 2019;170:51-58. doi:10.7326/M18-1376.",
        "Simon R, Radmacher MD, Dobbin K, McShane LM. Pitfalls in the Use of DNA Microarray Data for Diagnostic and Prognostic Classification. JNCI Journal of the National Cancer Institute. 2003;95:14-18. doi:10.1093/jnci/95.1.14.",
        "Vabalas A, Gowen E, Poliakoff E, Casson AJ. Machine learning algorithm validation with a limited sample size. PLOS ONE. 2019;14:e0224365. doi:10.1371/journal.pone.0224365.",
        "Peng RD. Reproducible Research in Computational Science. Science. 2011;334:1226-1227. doi:10.1126/science.1213847.",
        "Riley RD, Snell KIE, Ensor J, et al. Minimum sample size for developing a multivariable prediction model: PART II - binary and time-to-event outcomes. Statistics in Medicine. 2019;38:1276-1296. doi:10.1002/sim.7992.",
        "Riley RD, Ensor J, Snell KIE, et al. Calculating the sample size required for developing a clinical prediction model. BMJ. 2020;368:m441. doi:10.1136/bmj.m441.",
        "Liu X, Rivera SC, Moher D, Calvert MJ, Denniston AK. Reporting guidelines for clinical trial reports for interventions involving artificial intelligence: the CONSORT-AI extension. BMJ. 2020;370:m3164. doi:10.1136/bmj.m3164.",
        "Kelly CJ, Karthikesalingam A, Suleyman M, Corrado G, King D. Key challenges for delivering clinical impact with artificial intelligence. BMC Medicine. 2019;17:195. doi:10.1186/s12916-019-1426-2.",
        "Cabitza F, Rasoini R, Gensini GF. Unintended consequences of machine learning in medicine. JAMA. 2017;318:517-518. doi:10.1001/jama.2017.7797.",
        "DeGrave AJ, Janizek JD, Lee SI. AI for radiographic COVID-19 detection selects shortcuts over signal. Nature Machine Intelligence. 2021;3:610-619. doi:10.1038/s42256-021-00338-7.",
        "Geirhos R, Jacobsen JH, Michaelis C, et al. Shortcut learning in deep neural networks. Nature Machine Intelligence. 2020;2:665-673. doi:10.1038/s42256-020-00257-z.",
        "Wynants L, Van Calster B, Collins GS, et al. Prediction models for diagnosis and prognosis of covid-19: systematic review and critical appraisal. BMJ. 2020;369:m1328. doi:10.1136/bmj.m1328.",
        "Beam AL, Manrai AK, Ghassemi M. Challenges to the reproducibility of machine learning models in health care. JAMA. 2020;323:305-306. doi:10.1001/jama.2019.20866.",
        "Siontis GCM, Tzoulaki I, Castaldi PJ, Ioannidis JPA. External validation of new risk prediction models is infrequent and reveals worse prognostic discrimination. Journal of Clinical Epidemiology. 2015;68:25-34. doi:10.1016/j.jclinepi.2014.09.007.",
    ]
    for i, text in enumerate(records, 1):
        p = para(doc, f"[{i}] {text}", size=7.2, first=False)
        p.paragraph_format.left_indent = Cm(.35); p.paragraph_format.first_line_indent = Cm(-.35); p.paragraph_format.line_spacing = 1.0
        bookmark(p, f"ref{i}", 100+i)


def rewrite_appendix_language(doc):
    """把附录改成课程论文式的直接表达，避免模板化的AI口吻。"""
    ps = doc.paragraphs
    for i, p in enumerate(ps):
        if "B.4" in p.text or "B.4Q8" in p.text:
            replacements = [
                "本节给出一个实际分析场景：每位患者有多次采样，同时需要做数据增强并比较多个模型。首先按患者划分训练集、开发集和测试集，增强只在训练集内进行，原始样本和增强样本不能分开。标准化、缺失值填补、降维和特征筛选也只能用训练折计算参数。开发集用于比较预先确定的模型和参数，模型确定后，测试集只在最后评价一次。",
                "检查一篇论文的方法时，先看它有没有说明划分单位，再看每一步数据处理使用了哪些记录。还要确认同一患者、同一图像或增强副本没有跨集合出现，也要确认作者没有反复使用测试集挑选模型。训练结果、交叉验证的波动以及外部或时间外验证最好同时报告；缺少这些信息时，结论应当保守一些。",
            ]
            for j, text in enumerate(replacements):
                if i+1+j < len(ps):
                    ps[i+1+j].text = text
            break
    for p in ps:
        if "B.5" in p.text and "推荐" in p.text:
            p.text = "B.5结果报告应包含的内容"
        if "B.6" in p.text and "教学实验" in p.text:
            p.text = "B.6对真实研究的说明"
        p.text = p.text.replace("这个检查清单与表3共同构成本项目的最终教学产出。", "这些要求用于说明实验流程，便于读者复核。")
        p.text = p.text.replace("把这些实验当作排查工具", "把这些实验作为不同情况的对照")
        p.text = p.text.replace("帮助研究者界定模型适用范围的证据", "帮助研究者判断模型在哪些情况下仍然可靠")


def main():
    doc = Document(); sec = doc.sections[0]
    sec.page_width = Cm(21); sec.page_height = Cm(29.7); sec.top_margin = Cm(1.35); sec.bottom_margin = Cm(1.25); sec.left_margin = Cm(1.4); sec.right_margin = Cm(1.4)
    cols = sec._sectPr.xpath("./w:cols")[0]; cols.set(qn("w:num"), "2"); cols.set(qn("w:space"), "360")
    normal = doc.styles["Normal"]; normal.font.name = "Times New Roman"; normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体"); normal.font.size=Pt(9)
    # 不设置页眉，避免每页重复显示论文标题。
    hp=sec.header.paragraphs[0]; hp.text=""
    fp=sec.footer.paragraphs[0]; fp.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=fp.add_run(); fld=OxmlElement("w:fldSimple"); fld.set(qn("w:instr"),"PAGE"); r._r.addnext(fld)

    p=para(doc,"面向小样本生物医学分类的欠拟合与过拟合识别实验",size=15,first=False,after=2,align=WD_ALIGN_PARAGRAPH.CENTER); p.runs[0].bold=True
    p=para(doc,"作者姓名1，作者姓名2",size=8.3,first=False,align=WD_ALIGN_PARAGRAPH.CENTER); para(doc,"单位名称，城市，国家",size=8.0,first=False,after=2,align=WD_ALIGN_PARAGRAPH.CENTER)
    heading(doc,"摘要",1)
    para(doc,"小样本和高维生物医学数据中，较高的训练分数并不一定代表模型能够识别稳定规律。本文围绕欠拟合、过拟合和三类容易混淆的评价问题，构建一套可复现的识别实验。实验使用569条WDBC乳腺肿瘤记录，并结合随机标签高维数据、重复患者记录以及脚本生成的留出集复用和中心变化场景。结果显示：决策树深度从2继续增大时，训练AUC接近1.000而验证AUC从0.927下降至0.892；随机标签数据在全局特征筛选下得到0.844的交叉验证AUC，而折内筛选为0.496；按记录划分的重复患者数据AUC为0.987，按患者划分后为0.473。实验说明，判断过拟合不能只看一个分数，还应同时检查训练—验证差距、划分单位、特征处理时序、重复选择和跨中心表现。",size=8.7)
    para(doc,"关键词：欠拟合；过拟合；数据泄露；交叉验证；患者级划分",size=8.4,first=False,after=2)

    heading(doc,"1引言",1)
    cited_para(doc,"生物医学机器学习常面对样本少、变量多和记录相关性强的处境。此时，一个模型即使在开发数据上得到较高AUC，也可能没有学到能迁移到新患者的规律。交叉验证可以帮助估计未见样本表现，但小样本下估计本身会有较大波动",[5],"。")
    cited_para(doc,"过拟合是指模型把训练数据中的偶然变化也当成规律，因此训练表现很好而验证表现下降。与之不同，信息泄露是验证或测试记录在模型拟合、特征选择或模型挑选之前被提前使用；这种流程错误会让分数虚高",[1,3,4],"。")
    cited_para(doc,"此外，患者重复记录、时间顺序和医院来源都会影响划分方式。若目标是预测新患者，训练集和验证集不能包含同一患者；若目标是跨医院应用，还必须检查中心之间的变化",[6,7,8],"。本文不提出新的预测算法，而是用受控实验回答一个更基础的问题：看到高分时，怎样分清欠拟合、过拟合、泄露和分布变化。")
    para(doc,"本文的贡献有两点。第一，把“模型太复杂”“处理步骤看到了验证数据”“同一患者被分到两边”和“换医院后关系改变”等现象放进同一套实验中，让它们可以直接比较。第二，每个结论均给出对应的反例或对照流程：例如随机标签不应稳定得到高AUC，新患者不应与训练患者重叠。这样的写法比只报告一个最高分更容易被检查和复现。")

    heading(doc,"2相关工作",1)
    cited_para(doc,"微阵列和高维分类研究早已指出，若先利用全部标签挑选特征，再做交叉验证，会把验证折标签间接带入训练过程",[1],"。模型比较同样需要防止在同一验证集上反复挑选最高分，否则最高分会混入运气成分。")
    cited_para(doc,"可信医学人工智能报告规范要求描述数据来源、划分、预处理和外部验证过程",[9,10],"。这些要求并不是形式上的附加项，而是让读者能够判断分数是否来自新患者、是否来自未参与选择的数据，以及结论能否复现。")
    p = para(doc,"预测模型的报告、偏倚评价、样本量规划和复现性研究进一步强调：模型开发时必须交代候选范围、数据边界、重复次数和独立验证，否则较高的内部成绩不能单独支持临床可用性")
    citation(p,[11,12,13,14,15,16,17])
    r = p.add_run("。医疗人工智能的报告扩展和临床影响讨论也把这些内容列为关键条件"); font(r,9)
    citation(p,[18,19,20])
    r = p.add_run("。已有案例显示，模型可能依赖图像来源、采集环境或其他捷径变量；这会在外部队列中造成明显失效"); font(r,9)
    citation(p,[21,22,23,24,25])
    r = p.add_run("。"); font(r,9)
    para(doc,"需要特别区分三对概念。欠拟合与过拟合关注模型能力和训练数据之间是否匹配；过拟合与信息泄露的差别在于，前者即使流程正确也会发生，后者则是流程先破坏了验证的独立性；过拟合与分布变化的差别在于，外部数据掉分可能来自新中心的检测设备、人群组成或采样规则不同，而不一定是模型记住了训练噪声。后文将用相同的AUC指标展示这三种现象为何不能混为一谈。")

    heading(doc,"3方法",1)
    heading(doc,"3.1判断思路",2)
    para(doc,"本文把训练集表现记为M训练，把验证集表现记为M验证。两者的绝对差值用来观察模型是否只在训练数据上表现很好：")
    equation(doc,[("sub","R","gap"),("txt"," = |"),("sub","M","训练"),("txt"," − "),("sub","M","验证"),("txt","|")],1)
    para(doc,"式(1)中的Rgap表示训练—验证差距，M训练和M验证分别是同一指标在训练集与验证集上的结果。Rgap较大不自动证明错误，但提示应继续检查模型复杂度、训练样本量和特征数量。对于反复使用同一留出集挑模型的情况，本文还比较复用留出集与从未参与挑选的新审计数据：")
    equation(doc,[("sub","R","选择"),("txt"," = "),("sub","M","复用留出集"),("txt"," − "),("sub","M","新审计集")],2)
    para(doc,"式(2)中的R选择越大，说明同一份留出集被反复比较后越容易给出偏高分数。这里的两个式子用于帮助解释实验，不是诊断任何临床模型的通用阈值。")
    heading(doc,"3.2实验流程",2)
    para(doc,"E1改变决策树深度、训练样本量和无关特征数，识别欠拟合与过拟合；E2观察不同交叉验证折及删除单条训练记录后的变化；E3和E4检查标准化与特征筛选是否在训练部分内完成；E5比较按记录与按患者的划分；E6模拟反复查看同一留出集；E7模拟新中心的相关关系改变。所有ID字段均不输入模型，随机种子固定为1111。")
    para(doc,"正确流程的共同原则很简单：先确定独立样本单位并划分数据，再仅用训练部分拟合标准化、特征选择和模型；开发阶段可以比较有限数量的模型，但最终审计数据只在模型冻结后使用一次。对于每一个可能改变数据分布的步骤，都应能回答两个问题：它在哪些记录上学习了参数？它是否会让同一患者、同一原始样本的增强副本或同一中心的捷径信号出现在两个集合中？")

    heading(doc,"3.3可复现实验原则",2)
    para(doc,"为保证每项对照只改变一个关键因素，E1-A固定WDBC文件中的训练集和验证集划分，只改变决策树最大深度；E1-B在同一训练记录上改变样本量和噪声特征数；E2中的两种模型使用相同的交叉验证折。E3和E4明确区分“在何处fit”与“在何处transform”：前者从训练数据估计均值、标准差或特征得分，后者只能把已经学到的变换应用到未见记录。E5中的patient_id只用于分组，不作为输入特征；visit也不参与建模。")
    para(doc,"所有随机过程以1111为起点，并以重复编号生成派生种子。E1-B、E5和E6分别重复10次、10次和100次；图中误差棒对应同一设置下重复结果的标准差。E4每轮重新打乱标签，使标签与1000个噪声特征保持无关；E6中候选分数与标签完全独立；E7有意让中心代理变量在新中心反转。上述受控设置便于解释现象，但不应被写成真实临床效应或新算法优势。")

    column_break(doc)
    heading(doc,"4实验结果",1)
    heading(doc,"4.1数据集与设置",2)
    three_line_table(doc,[
        ["数据集","规模","用途"],
        ["WDBC","569条×30特征","E1-E3：复杂度、样本量与标准化"],
        ["null-omics","180条×1000特征","E4：随机标签下的特征筛选"],
        ["repeated-patients","100位患者×4次记录","E5：患者级重叠"],
        ["脚本生成数据","E6：80/400；E7：400/200/200","重复选择与中心变化"],
    ],[1.3,2.0,3.1], title="表1数据集和实验用途。WDBC为真实公开数据；其余标注为模拟的数据仅用于受控教学实验。")
    para(doc,"表1列出数据构成。主指标为ROC-AUC；E1-B重复10次，E2-A采用5次重复×5折交叉验证，E4采用20轮×5折，E5重复10次，E6重复100次。图中的误差棒表示同一设置下重复运行的标准差；没有误差棒的柱形图是固定模拟设置下的点估计。")

    heading(doc,"4.2欠拟合、过拟合与稳定性",2)
    full_width_image(doc,"figure4_underfit_overfit.png")
    caption(doc,"图1欠拟合与过拟合的识别。a，蓝线为训练AUC、橙线为验证AUC；浅蓝、浅绿和浅红背景依次表示欠拟合、较合适和过拟合风险区域。b，原始30个特征与加入300个无关特征时的学习曲线；误差棒为10次重复的标准差。")
    para(doc,"如图1a所示，深度1的训练/验证AUC为0.906/0.867，两者都不高，属于模型过于简单的欠拟合现象；深度2的验证AUC为0.927，表现较合适；深度10和不限深度时训练AUC为1.000，而验证AUC约为0.892，出现典型过拟合。图1b显示，n=40时加入300个噪声特征使验证AUC由0.983降至0.953；样本增至398后，差距缩小为0.013，但并未消失。")
    full_width_image(doc,"figure5_stability.png")
    caption(doc,"图2稳定性检查。a，决策树和逻辑回归在5次重复×5折交叉验证中的AUC分布，每个散点为一个折。b，逐条删除训练记录后，对验证集预测概率影响最大的5条记录。")
    para(doc,"图2a中逻辑回归的分数集中在接近1.000的位置，而决策树的折间波动更大。图2b显示，删除训练记录69后，验证预测概率平均变化为0.117，验证AUC由0.892升至0.917。高影响记录并不等于错误记录，不能因为它使验证分数提高就删掉；它只说明该树对部分训练样本较敏感。")
    column_break(doc)
    three_line_table(doc,[
        ["实验现象","实际结果","应检查的原因"],
        ["复杂树训练高、验证低","1.000对0.892","过拟合风险"],
        ["随机标签仍有高分","0.844对0.496","特征筛选泄露"],
        ["行级划分显著更高","0.987对0.473","患者记录重叠"],
        ["留出集随候选增多升高","0.675对0.500","重复选择偏差"],
    ],[1.8,2.0,2.6], title="表2核心对照结果。每一行左、右数字分别对应不规范流程和规范流程或全新审计流程。")
    para(doc,"如表2所示，最重要的对照并不是比较哪一种模型最好，而是说明同一个评价指标可以被不同原因抬高。复杂树的训练高、验证低，是模型把训练样本中的偶然细节也记住了；随机标签上的全局筛选高分，是验证标签通过特征选择步骤提前被利用了；记录级划分的高分，是同一患者的相似记录同时出现在两侧；反复比较后的高分，则是研究者间接适应了留出集的随机波动。")
    para(doc,"因此，实验报告应同时写出“比较对象是什么”和“数据边界在哪里”。例如，写“使用五折交叉验证”还不够，还需要说明特征选择是在每个训练折内做，还是在全体数据上做；写“随机划分训练集和测试集”还不够，还需要说明一位患者是否可能有多条记录。只有这些信息明确，读者才知道表2中的差距对应模型能力差距，还是评价流程差距。")

    heading(doc,"4.3信息泄露、患者重叠与重复选择",2)
    full_width_image(doc,"figure6_information_leakage.png")
    caption(doc,"图3预处理与特征筛选泄露。a，标准化在全部569条记录上拟合与仅在398条训练记录上拟合的验证AUC。b，随机标签数据上的特征筛选比较；左为先看全部标签再筛选的泄露流程，右为每个训练折内筛选的规范流程，灰虚线为随机水平。")
    para(doc,"图3a中两种标准化方式的AUC分别为0.987和0.988，差异很小，但前一种流程已经使用了验证记录的均值与方差信息。图3b的证据更直观：数据完全没有真实信号，全局筛选却得到0.844的平均AUC；把筛选放进每个训练折后，AUC为0.496。由此可见，是否存在泄露取决于信息有没有越过训练边界，而不是取决于某一次AUC相差是否足够大。")
    para(doc,"E3和E4回答的是同一个实际问题：一个步骤到底应该在哪些记录上“学习参数”。StandardScaler需要计算均值和标准差，SelectKBest需要根据标签给每个特征打分，二者都属于fit操作，必须只在训练数据上完成。训练完成后，只能把已经学到的变换应用到验证或测试记录。用Pipeline的好处是，它会在每个交叉验证训练折里重新执行这些fit步骤，减少手工把顺序写错的可能。")
    full_width_image(doc,"figure7_split_and_selection.png")
    caption(doc,"图4结构化划分与反复选择。a，红色柱为按记录划分的验证AUC，橙色柱为训练与验证两侧共有患者数，蓝色柱为按患者划分的验证AUC。b，红线为反复查看的留出集AUC，蓝线为全新审计数据AUC；误差棒为100次重复的标准差。")
    para(doc,"如图4a所示，按记录随机划分时AUC为0.987，平均有74.9位患者同时出现在训练和验证两侧；按患者分组后，AUC降为0.473且患者交集为0。删除patient_id字段不能解决问题，因为近乎相同的重复记录仍能让1-NN识别同一患者。图4b显示，候选数由1增至200时，复用留出集AUC由0.493升至0.675，而全新审计数据始终约为0.500。")
    para(doc,"这两种错误的修正方法不同。E5中应在任何增强、标准化或抽样之前按患者分组；同一患者的多次采样和由同一原始记录产生的增强副本必须留在同一侧。E6中则应在开发期限定候选范围，保存模型选择规则，并为最终报告留出从未被查看的数据。否则，即使每个候选模型本身都没有预测能力，也能从反复比较中选出一个看起来很好的结果。")

    heading(doc,"4.4外部掉分并不总是过拟合",2)
    full_width_image(doc,"figure8_distribution_shift.png",width=11.2)
    caption(doc,"图5分布变化实验。红色为同时使用疾病指标和中心代理指标的模型，蓝色为仅使用疾病指标的模型；灰虚线表示AUC=0.5。内部队列与模拟新中心的相关关系不同。")
    para(doc,"图5中，两个指标同时使用时内部AUC为1.000，但在模拟新中心降至0.001；仅使用疾病指标时，内部/新中心AUC为0.750/0.663。前者在原中心并非没有学到规律，而是学到了一条只在原中心成立的捷径。因此，外部掉分不应一律称为过拟合；还需要检查中心、设备、测量方案、时间和人群是否改变。")
    heading(doc,"4.7前期综合实验图",2)
    para(doc,"下列三张图是本项目早期实验阶段生成的综合结果图，原图保留并纳入正文，用于从整体上查看模型复杂度、标签泄露、患者重叠、重复选择、稳定性和中心变化。它们与前文分项图使用同一批实验结果，但不替代分项图中的具体数值。",size=8.5)
    old_image(doc,"figure1_controlled_bias.png",width=7.35)
    caption(doc,"图6前期综合对照图：模型复杂度、标签泄露、患者重叠和重复选择。")
    old_image(doc,"figure2_sensitivity_stability.png",width=7.35)
    caption(doc,"图7前期综合对照图：样本量、噪声特征和模型稳定性。")
    old_image(doc,"figure3_shift_audit_vector.png",width=7.35)
    caption(doc,"图8前期综合对照图：外部中心变化与不同评价风险来源。")
    para(doc,"对真实外部验证，不能只报告“外部AUC较低”。应先比较开发队列和外部队列的纳入标准、标签定义、仪器、采样时间、疾病谱和缺失模式；再检查模型最依赖的变量在两个中心是否仍表示同一件事。如果外部中心的标签规则、设备或治疗路径发生变化，外部掉分可能是合理的分布变化信号。若这些因素相同而性能仍持续下降，才更支持模型在开发期过度适应了有限样本。")

    heading(doc,"5讨论",1)
    para(doc,"这组实验给出一套易于执行的判断顺序。训练和验证都低，先考虑欠拟合；训练高而验证低，先检查模型复杂度、样本量和无关特征；随机标签也能得到高分，检查特征选择和预处理时序；按患者或时间划分后性能骤降，检查独立样本的定义；内部高分而新中心失效，检查中心代理变量和分布变化。这个顺序能帮助研究者把“分数高不高”改成“分数来自哪里”。")
    para(doc,"对一项真实研究，建议在论文方法部分逐项写清：预测对象是新患者还是同一患者的未来记录；划分发生在数据增强之前还是之后；标准化、缺失值填补、降维和特征选择是否在每个训练折内重新拟合；调参与模型比较用了多少候选；测试集是否只在最后使用一次；外部队列与开发队列在中心、时间、人群和设备上有什么差别。读者能从这些信息判断风险，而不需要猜测代码是否正确。")
    heading(doc,"5.1一个可执行的评价流程",2)
    para(doc,"第一步，在任何分析之前按预测对象划分数据。预测新患者时按患者划分，预测同一患者未来状态时按时间划分，增强副本必须跟随原始记录。第二步，在训练数据内部建立包含插补、标准化、特征选择和分类器的Pipeline。第三步，在训练折内调参并记录候选范围，避免无限次尝试。第四步，锁定方案后才使用测试集或外部队列一次。第五步，同时报告平均结果、波动范围、训练—验证差距、患者重叠数和外部队列结果。")
    three_line_table(doc,[
        ["检查节点","正确做法","常见错误"],
        ["划分","先按患者/时间/中心划分","先增强或先随机按行划分"],
        ["预处理","仅在训练折内fit","全体记录先标准化或筛选"],
        ["模型选择","开发期限定候选范围","反复查看同一测试集"],
        ["最终评价","冻结模型后一次审计","用测试集继续调参"],
    ],[1.2,2.2,3.0], title="表3可执行的评价流程检查表。表中“fit”指由数据学习均值、方差、特征或参数的步骤。")
    para(doc,"如表3所示，这份检查表不能替代统计设计或临床问题定义，但它能阻止最常见的流程混淆。特别是在小数据中，研究者很容易把一个很小的分数提升当作模型进步；而E4和E6表明，流程上的一个边界错误或一次反复选择，产生的偏差可以远大于多数模型改动带来的差异。")
    heading(doc,"5.2局限与使用边界",2)
    para(doc,"本研究的边界也很清楚：WDBC只是一份公开分类数据，null-omics、repeated-patients、E6和E7均为受控模拟，不能据此估计真实临床研究中泄露发生的频率。真实研究还应报告校准、阈值下的收益、亚组表现、数据访问边界及预先规定的模型选择方案。")
    cited_para(doc,"预测模型研究的报告、偏倚评估、小样本验证和计算复现均已有成熟建议",[11,12,13,14,15],"。本项目将这些建议转化为可以直接运行的检查步骤，但不把教学模拟结果写成临床效果证据。")

    heading(doc,"6结论",1)
    para(doc,"欠拟合与过拟合不能只用单次验证AUC判断。训练—验证差距、重复划分的波动、特征处理的时序、患者级划分、留出集复用和跨中心表现共同决定结果是否可信。本文的E1-E7实验提供了一套可复现的教学检查框架：先保护数据边界，再解释模型分数。")

    heading(doc,"附录A实验问题回答",1)
    heading(doc,"A.1复杂度与样本量",2)
    para(doc,"E1-A的直接结论是：深度1的树属于欠拟合，因为训练AUC为0.906、验证AUC为0.867，两侧都不高；深度2的验证AUC最高，约为0.927；深度10和不限深度的训练AUC均为1.000，验证AUC约为0.892，属于过拟合风险。欠拟合表示模型没有学到足够规律，过拟合表示模型把训练样本中的偶然细节也学进去了。")
    para(doc,"E1-B说明无关特征会使小样本问题更困难。n=40时，加入300个噪声特征使验证AUC下降0.030；n=398时下降0.013。样本增加可以让模型更容易区分稳定模式和随机噪声，但不能让无关特征自动变得有用。组学研究常见的“特征远多于样本”正是这一风险的典型场景，因此更需要预先规定特征筛选流程。")
    heading(doc,"A.2稳定性与删除单条记录",2)
    para(doc,"E2-A中，逻辑回归在25个折上的分数比决策树更集中，说明它对训练记录的小变化更稳定。E2-B中，删除训练记录69后验证集预测概率平均改变0.117，同时AUC由0.892变为0.917。不能据此说记录69一定有错误，更不能删掉它后只报告提高的分数；这一实验的意义是提醒研究者，复杂模型可能对个别样本特别敏感。")
    heading(doc,"A.3标准化和特征筛选",2)
    para(doc,"E3的答案是：StandardScaler应只用训练记录fit，再把同一个变换用于验证记录。本例中全体数据fit与仅训练数据fit的AUC很接近，但前者的scaler见过569条记录，后者只见过398条记录；流程是否合规不能由分数差异大小决定。E4进一步显示，数据没有真实信号时，全局筛选仍能得到0.844，而折内筛选接近0.496。原因是全局筛选在选特征时已经看到了后续验证折的标签。")
    heading(doc,"A.4患者划分和数据增强",2)
    para(doc,"E5中按行划分得到高分，是因为同一患者的近似重复记录同时出现在训练和验证两边，1-NN可以通过“相似指纹”识别患者。删掉patient_id不能解决问题，因为泄露来自记录之间的相似性而不是ID列。数据增强副本也必须和原始样本留在同一集合；否则模型可能只是在验证集识别出训练图像的轻微变形，而不是识别疾病。")
    heading(doc,"A.5重复模型选择和外部变化",2)
    para(doc,"E6中，候选越多，留出集最高AUC越高：从1个候选时的0.493升至200个候选时的0.675；但全新数据的AUC一直约为0.500。这与多重检验相似：比较的候选越多，最高分中偶然波动的成分越大。E7中两个指标模型在内部队列接近满分、在新中心接近0，说明它依赖中心代理变量。真实数据要判断外部掉分原因，还需要中心、设备、时间、人群和测量方案的信息。")

    heading(doc,"附录B可复现实验记录",1)
    heading(doc,"B.1输入、划分和随机性",2)
    para(doc,"所有CSV文件从同一数据目录读取。wdbc.csv使用文件中已经给出的split列：398条训练记录和171条验证记录，实验不重新随机划分。null-omics.csv中的gene_0000至gene_0999是纯噪声特征，sample_id不参与建模；每轮重新打乱标签，使标签与特征保持独立。repeated-patients.csv只使用marker_00至marker_39，patient_id只用于GroupShuffleSplit，visit也不作为特征。")
    para(doc,"随机种子统一为1111。E1-B每次重复使用1111加重复编号作为派生种子；E2的5次重复交叉验证使用同样的规则；E5的两种划分在同一批重复种子下进行；E6的100次模拟也按相同方式生成。这样设置的目的不是保证所有数据集都应得到相同数值，而是让本项目中的每一张图都可以由同一脚本重新得到。")
    heading(doc,"B.2模型和拟合边界",2)
    para(doc,"E1-A使用DecisionTreeClassifier，只改变max_depth，其余条件保持不变。E1-B、E3和E7使用逻辑回归，并把StandardScaler放在模型之前。E2使用决策树和逻辑回归对比；E5使用1-NN，使同一患者的近似重复记录更容易暴露；E4使用SelectKBest、StandardScaler和逻辑回归组成Pipeline。这里的关键不是某个分类器一定更好，而是每个需要从数据估计参数的步骤都必须只在训练部分fit。")
    para(doc,"例如，训练折内的标准化先计算该折训练记录的均值和标准差，再变换训练折和验证折；不能先对全部记录计算一次均值。特征筛选同理：只有训练折标签可用于决定保留哪些特征。若交叉验证外先筛选一次，随后每个验证折都会使用到自己的标签信息。Pipeline将这些操作绑定在一起，有助于避免手工循环中遗漏某一步或把验证数据误传入fit。")
    heading(doc,"B.3结果汇总与图表阅读",2)
    para(doc,"E1-A的两条线应一起读：只看训练线容易把深树误判为更好，只看验证线又看不出训练是否已接近记忆数据。E1-B的误差棒反映10次抽样中的标准差，不是临床置信区间。E2-A的箱线图同时展示中位数、四分位范围和单个折；当散点分散时，模型排序对划分较敏感。E2-B的条形图只报告影响最大的5条训练记录，完整结果仍保留在实验输出表中。")
    para(doc,"E3的两个柱子高度接近，正是该实验需要强调规范而非“挑显著差异”的原因。E4的灰虚线表示随机AUC=0.5；若没有信号的数据大幅高于该线，应优先怀疑流程。E5的双轴图同时展示AUC和共有患者数，因为单独报告AUC会掩盖高分的来源。E6的两条曲线分别表示被反复查看的留出集和从未参与选择的新数据；只有后者更接近真正审计。E7则提醒读者，不同中心的低分需要结合数据机制解释。")
    heading(doc,"B.4Q8评价流程审查清单",2)
    para(doc,"若场景是一位患者有多次采样、计划做数据增强并比较多个模型，首先应按患者划分训练、开发和最终测试集合。增强只能在训练集合内部做，且增强副本不能跨集合。标准化、缺失值填补、降维和特征筛选必须在每个训练折内拟合。开发集可以用于比较预先限定的模型和参数，但最终测试集应在模型和写作结论确定后只使用一次。")
    para(doc,"审查一段论文方法时，可以依次问：是否说明了划分单位？是否说明了每种fit操作使用了哪些记录？是否可能有同一患者、同一图像或增强副本跨集合？是否反复用测试集挑模型？是否同时报告训练表现、交叉验证波动和外部或时间外验证？如果其中任一问题不能回答，就应把它列为方法局限而不是默认流程正确。这个检查清单与表3共同构成本项目的最终教学产出。")
    heading(doc,"B.5推荐的报告格式",2)
    para(doc,"一份完整结果表至少应包含：数据集名称和版本；预测任务与正负类定义；训练、开发、测试或外部队列的样本数；划分单位；是否使用交叉验证；每个fit步骤的范围；候选模型和参数范围；随机种子与重复次数；AUC的中心值与波动；最终审计是否独立。若任务有患者重复、时间跨度或多中心来源，还应单独报告每个集合中的患者数、时间段和中心数。")
    para(doc,"图表也应服务于问题本身。复杂度曲线要同时画训练线和验证线；学习曲线要说明样本量和不确定性；交叉验证图不只展示平均值，还要展示折间分布；患者划分图要同时展示性能和交集；外部验证图要让读者直接看到内部与外部的差距。任何不能说明数据来源、比较对象或误差含义的“漂亮图”，都不应替代这些基本信息。")
    para(doc,"最后，代码复现并不等同于科学结论自动可信。相同脚本能够稳定复现一个分数，只能证明计算过程一致；若原始划分、标签定义或特征处理边界不合理，重复运行只会稳定复现同一个偏差。因此，本项目把可复现代码、明确数据边界和可解释对照放在同等重要的位置。")
    heading(doc,"B.6从教学实验到真实研究",2)
    para(doc,"本项目中的模拟实验故意把问题设计得清楚：E4的标签与特征独立，E5的新患者没有可推广信号，E6的候选分数完全随机，E7的中心代理关系在新中心反转。真实研究通常不会这么“干净”，一个模型可能同时受到少量过拟合、轻度患者重叠和中心差异影响。因此，实际项目不应期待用一张图给出唯一诊断，而应把这些实验当作排查工具：每发现一种异常信号，就回到数据生成和分析步骤寻找对应原因。")
    para(doc,"当真实任务使用影像、病理切片或组学数据时，还需要增加专门检查。影像任务要确认同一患者、同一次扫描或相邻切片没有跨集合；组学任务要确认批次校正、缺失值填补、变量筛选和特征缩放都在训练折内；电子病历任务要确认预测时点之前与之后的信息没有混在一起。若数据来自多个医院，应同时报告每个中心的样本量、标签比例和性能，而不是只给一个合并平均数。")
    para(doc,"模型选择也应服务于实际使用场景。若更简单的逻辑回归和复杂模型的重复结果重叠，选择简单模型往往更稳妥，因为它更容易解释、部署和审计。若复杂模型确实带来稳定提升，应报告提升是否同时出现在未参与调参的数据上，并说明它依赖哪些变量。仅凭训练集最优、单次划分最优或内部AUC最高，都不足以证明一个模型更适合真实应用。")
    para(doc,"最后，评价结果应保留不确定性。对重复随机划分、交叉验证或多个中心，应报告平均值和离散程度；对有限样本，不应把0.01左右的差异自动称为改进。对所有负结果也应如实保留，例如折内筛选回到随机水平、按患者划分后性能下降、外部中心表现较差。这些结果不是“实验失败”，而是帮助研究者界定模型适用范围的证据。")

    # 让参考文献从新页开始，保持七页稿件的结构完整且不在末页留下半栏空白。
    doc.add_page_break()
    rewrite_appendix_language(doc)
    heading(doc,"参考文献",1); refs(doc)
    doc.core_properties.title="欠拟合与过拟合识别实验"; doc.core_properties.author=""
    doc.save(OUT); print(OUT)

if __name__ == "__main__": main()
