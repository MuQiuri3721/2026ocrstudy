"""Build the anonymous preliminary plan. Word is the layout source for its PDF."""
from pathlib import Path
import json, shutil
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/preliminary';OUT.mkdir(parents=True,exist_ok=True)
CACHE=ROOT/'.cache/preliminary-plan';CACHE.mkdir(parents=True,exist_ok=True)
NAME='知阅启思-初赛项目计划书'
doc=Document()
for sec in doc.sections:
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.top_margin=sec.bottom_margin=Cm(2.5)
    sec.left_margin=sec.right_margin=Cm(3)
    sec.header_distance=Cm(1.4);sec.footer_distance=Cm(1.2)
for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','Caption','TOC 1','TOC 2']:
    if name not in doc.styles:continue
    s=doc.styles[name];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0)
    s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')
    s.font.size=Pt(12)
    pf=s.paragraph_format;pf.line_spacing=1.3;pf.space_after=Pt(4)
    if name=='Normal':pf.first_line_indent=Pt(24)
    if name.startswith('Heading'):
        level=int(name[-1]);s.font.size=Pt({1:16,2:14,3:12}[level]);s.font.bold=True
        pf.first_line_indent=Pt(0);pf.keep_with_next=True;pf.space_before=Pt(14 if level==1 else 9)
        pf.space_after=Pt(7)
        if level==1:s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'黑体')
doc.core_properties.title='知阅启思 初赛项目计划书'
doc.core_properties.author='';doc.core_properties.last_modified_by='';doc.core_properties.subject='第二十届全国大学生软件创新大赛 区域赛初赛'
sec=doc.sections[0]
hp=sec.header.paragraphs[0];hp.alignment=WD_ALIGN_PARAGRAPH.RIGHT
rr=hp.add_run('第二十届全国大学生软件创新大赛');rr.font.size=Pt(9)
pb=OxmlElement('w:pBdr');bottom=OxmlElement('w:bottom')
for k,v in {'val':'single','sz':'4','color':'777777','space':'5'}.items():bottom.set(qn('w:'+k),v)
pb.append(bottom);hp._p.get_or_add_pPr().append(pb)

def coverline(text,size,space=12,bold=False):
    p=doc.add_paragraph();p.alignment=1;p.paragraph_format.first_line_indent=Pt(0)
    p.paragraph_format.space_after=Pt(space)
    r=p.add_run(text);r.bold=bold;r.font.size=Pt(size)
    return p
coverline('',12,55)
coverline('第二十届全国大学生',24,5,True)
coverline('软件创新大赛',24,25,True)
coverline('区域赛初赛',16,10)
coverline('项目计划书',20,42,True)
coverline('知阅启思',22,10,True)
coverline('多模态课程文档智能研学助手',14,34)
coverline('参赛方向：AI赋能学习生产力',14,10)
coverline('版本：V1.0',14,65)
coverline('2026年12月',14,0)

tocsec=doc.add_section(WD_SECTION_START.NEW_PAGE)
tocsec.footer.is_linked_to_previous=False
fp=tocsec.footer.paragraphs[0];fp.alignment=1
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');fp._p.append(field)
pn=OxmlElement('w:pgNumType');pn.set(qn('w:start'),'1');tocsec._sectPr.append(pn)
p=doc.add_paragraph();p.alignment=1;p.paragraph_format.first_line_indent=Pt(0)
r=p.add_run('目  录');r.bold=True;r.font.size=Pt(22)
p=doc.add_paragraph();p.paragraph_format.first_line_indent=Pt(0)
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'TOC \\o "1-2" \\h \\z \\u');p._p.append(fld)
doc.add_page_break()
content=[]
def h(text,level=1):
    doc.add_heading(text,level);content.append({'type':'heading','level':level,'text':text})
def p(text):
    doc.add_paragraph(text);content.append({'type':'paragraph','text':text})
def table(headers,rows,widths):
    t=doc.add_table(rows=1, cols=len(headers));t.autofit=False
    for i,x in enumerate(headers):t.rows[0].cells[i].text=x
    for row in rows:
        cells=t.add_row().cells
        for i,x in enumerate(row):cells[i].text=x
    for i,w in enumerate(widths):t.columns[i].width=Cm(w)
    for ri,row in enumerate(t.rows):
        pr=row._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
        if ri==0:pr.append(OxmlElement('w:tblHeader'))
        for ci,c in enumerate(row.cells):
            c.width=Cm(widths[ci])
            for para in c.paragraphs:
                para.paragraph_format.first_line_indent=Pt(0);para.paragraph_format.line_spacing=1.15
                para.paragraph_format.space_after=Pt(4);para.paragraph_format.space_before=Pt(4)
                if ri==0:para.paragraph_format.keep_with_next=True
                for run in para.runs:run.font.size=Pt(10.5);run.bold=ri==0
    borders=OxmlElement('w:tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        e=OxmlElement('w:'+side)
        for key,value in {'val':'single','sz':'4','color':'777777'}.items():e.set(qn('w:'+key),value)
        borders.append(e)
    t._tbl.tblPr.append(borders)
    content.append({'type':'table','headers':headers,'rows':rows})
def caption(text):
    pa=doc.add_paragraph(text,'Caption');pa.alignment=1;pa.paragraph_format.first_line_indent=Pt(0)
    pa.paragraph_format.keep_with_next=True

h('作品简介')
p('知阅启思面向大学生课程复盘，将拍摄的纸质试卷、作业和手写笔记整理为可检索、可核对依据、可持续复习的学习档案。系统连接材料上传、图像处理、题目结构化、知识点关联、引用校验、人工校对、学情记录及复习导出，重点解决“材料拍下来了，但后续整理和复习仍然分散”的问题。')
p('项目以大学课程复盘为首批应用场景，演示聚焦高等数学、线性代数、大学物理、数字电子技术、模拟电子技术、计算机专业基础408及程序设计。当前知识库登记30个学科包；知识包的覆盖规模与各学科的实际识别效果分别评价，不把包已导入视为全部学科教学效果已验证。')
p('现阶段已形成网页工作台、移动浏览器界面和服务端处理链路，并具有可运行版本。下一阶段重点是多字迹真实材料、Android真机适配和独立用户试用。项目希望降低整理材料与定位复习依据的操作成本，不以自动化测试通过或单份样卷运行成功推断真实学习收益。')

h('一、项目概述')
h('（一）项目背景与问题',2)
p('大学课程中的纸质材料同时保留题目、学生作答与教师批改。一次拍摄可以保存页面，却不会自然形成可追踪的题目、知识点和复习记录。学生在查找同类错误、核对解析依据以及安排下一次练习时，仍需要在相册、笔记和问答工具之间反复切换。')
p('普通文字识别能够提供文本和坐标，但公式、双栏排版、手写作答与红笔批改往往交织在一起；若结构还原错误，后续归因就可能建立在错误题干上。具备视觉能力的问答模型可以辅助解释材料，但若缺少原卷定位、引用核查和校对记录，学习者难以确认结论来自哪里，也不便把历次结果继续用于复习。')
p('本项目据此将核心问题限定为：如何把照片中的题目与作答转化为可校对的数据，再以知识卡片约束归因输出，保留证据与人工修订，并把确认后的学习记录用于后续复习。以上是团队对课程材料整理流程的分析，尚未作为已完成的大规模用户调研结论。')
h('（二）目标用户与应用场景',2)
p('首批目标用户为需要整理课程试卷与手写笔记的大学生，尤其是同时面对公式、推导与概念辨析的理工科课程学习者。教师与班级协作属于后续扩展方向，当前先围绕个人学习档案建立完整流程。')
caption('表1  典型使用场景与交付结果')
table(['场景','用户操作','系统提供的结果'],[
['课后整理试卷','上传照片或PDF，选择学科与解析档位','按题展示文本、作答、批改标记及原卷定位，低置信内容进入校对'],
['复盘错误原因','核对题干和批改，打开知识卡片','查看关联考点、归因依据和先修关系；证据不足时保留拒答提示'],
['保存课堂笔记','导入笔记图片，修改识别内容并保存','生成可编辑笔记，进入知识库；支持Markdown与双链资产导出'],
['考前连续复习','查看到期队列，练习变式并核对结果','形成复习记录、薄弱点概览和可带走的纸质复习材料']],[2.5,4.2,8.3])
h('（三）项目目的与价值',2)
p('项目首先要减少材料整理环节的重复录入，让试卷中的题目、作答、知识点与引用依据保持关联。其次要提供可纠错的操作路径，使识别错误和模型不确定性能够被发现、修正和留档，而不是通过看似完整的回答掩盖。最后要让学生把已经确认的内容继续用于检索、复习和导出，避免每次问答都从零开始。')
p('对学习者，预期价值是缩短查找材料、核对依据与组织复习的时间；对后续教学试用，原卷坐标与知识卡片可提供复核线索。整理耗时、校对工作量、复习完成率以及长期学习表现，需要通过对照试用分别验证，目前不宣称已经实现提分或显著提高学习效率。')
h('（四）项目创新点',2)
h('1. 以可核对的学习档案连接识别与复习',3)
p('系统以任务、题目、知识点和笔记之间的关联组织结果。学习者可以从归因回到原卷位置，也可以从引用编号打开知识卡片。人工修改保留在同一档案中，后续查询和复习继续使用确认后的数据。创新重点是各环节之间的信息衔接与证据保留，而非声称发明OCR、向量检索或间隔复习算法。')
h('2. 把识别不确定性放进交互流程',3)
p('快档采用轻量OCR与版面启发式处理，精档增加视觉复核并支持可选版面解析器。系统标注识别来源、置信信息和需复核区域，允许修改题干、作答及批改状态。不同档位共享下游数据结构，用户可按材料特点选择，并对复杂手写结果进行人工核对。')
h('3. 用知识卡片约束归因并开放原文复核',3)
p('归因输出经过检索相关性、引用编号闭合和语义支撑检查。校验不足时执行受控重试或拒答；通过规则检查的结论仍可由用户打开原文复核。该机制用于减少无依据的输出，引用闭合不等于推理必然正确，也不能保证任意题目都无幻觉。')
h('4. 以数据分片支持多学科扩展',3)
p('学科内容由知识点、知识卡片、先修关系和索引共同描述，通用内核承担检索、归因、复习与导出。新增课程优先增补并验证数据包，而非复制一套业务程序。当前30包共登记4,556个知识点、40,448张卡片、6,531条先修边；这些数字说明资源规模，不代表全部条目已被独立教师审核。')

h('二、技术方案')
h('（一）总体架构',2)
p('系统采用前后端分离与跨语言服务协作。Vue工作台负责材料采集、状态展示、校对与可视化；Java服务负责认证、文件、任务、学习记录和导出；Python服务负责图像处理、检索与模型编排。Redis承载队列及短期状态，MySQL保存业务档案，学科索引按需加载。')
# Architecture diagram is authored only from this project's implementation.
im=Image.new('RGB',(1800,850),'white');dr=ImageDraw.Draw(im)
font=ImageFont.truetype('C:/Windows/Fonts/simsun.ttc',36)
small=ImageFont.truetype('C:/Windows/Fonts/simsun.ttc',29)
boxes=[(150,35,1650,155,'浏览器工作台  Vue 3 / TypeScript','材料上传、任务进度、原卷校对、学情与知识库'),(150,235,1650,355,'业务服务  Spring Boot / MyBatis-Plus','认证与用户隔离、任务轮次、学习记录、PDF与卡包导出'),(150,435,1650,555,'AI服务  FastAPI / Celery','矫正脱敏、OCR与视觉复核、混合检索、引用校验'),(150,665,1650,805,'数据与任务基础设施','MySQL / Redis / 学科知识包 / FAISS索引')]
for x0,y0,x1,y1,title,sub in boxes:
    dr.rectangle((x0,y0,x1,y1),outline='black',width=3)
    dr.text((900,(y0+y1)/2-26),title,font=font,fill='black',anchor='mm')
    dr.text((900,(y0+y1)/2+29),sub,font=small,fill='black',anchor='mm')
for y1,y2 in [(155,235),(355,435),(555,665)]:
    dr.line((900,y1,900,y2-14),fill='black',width=3);dr.polygon([(888,y2-20),(912,y2-20),(900,y2-3)],fill='black')
img=CACHE/'architecture.png';im.save(img)
pa=doc.add_paragraph();pa.alignment=1;pa.paragraph_format.first_line_indent=Pt(0)
pa.paragraph_format.keep_with_next=True;pa.add_run().add_picture(str(img),width=Cm(14.7))
caption('图1  知阅启思总体架构')
p('解析采用异步任务，页面查询阶段进度，避免把整卷模型调用放在单次页面请求中等待。创建、重试、状态查询和回调按执行轮次校验，防止旧结果覆盖新任务；结果持久化替换本轮派生数据，并通过事务与并发控制维护一致性。')
h('（二）功能概述与数据流转',2)
p('处理从上传校验开始：服务端检查格式和页数，图像重编码剥离EXIF；视觉管线进行矫正、光照处理和固定区域遮挡，再识别并按题组织。结构化结果进入学科检索与归因，最终形成题目、知识点、引用、变式和学习记录。学生在工作台核对后，可进入复习队列或知识库。')
caption('表2  核心功能及当前边界')
table(['模块','主要功能','当前边界'],[
['采集与任务','图片/PDF上传、学科选择、快精档解析、异步进度','移动端目前以浏览器/PWA体验为主，Android原生能力单独验证'],
['原卷校对','坐标定位、题干与作答修正、批改状态留档','复杂手写、版面错切和模型冲突需要人工核对'],
['归因与检索','考点关联、知识卡片引用、先修链回溯','先修关系提供复习线索，不替代教师诊断'],
['练习与复习','到期队列、变式服务端批改、学习记录','无可靠标准答案的原卷题保存为人工复核，不自动评分'],
['知识资产','笔记、Markdown/Vault、中文PDF和Anki卡包','Anki导出新卡，不迁移本站FSRS学习状态；客户端导入需专项验收']],[2.5,5.3,7.2])
h('（三）关键技术',2)
h('1. 图像结构化与分级识别',3)
p('图像预处理采用OpenCV进行透视矫正和光照归一。OCR适配层允许在真实引擎之间选择或回退，精档增加视觉复核；可选MinerU独立部署，未启用时采用OCR与视觉模型精读。引擎缺失或配置错误应明确失败，不用演示答案代替真实识别结果。')
p('双栏、题号和红笔痕迹以版面与颜色规则辅助结构化。题干与学生作答分开保存，低置信或候选冲突交人工校对。固定区域遮罩适合部分卷面，无法保证任意照片中的姓名、学号都被识别和遮盖；使用云端模型前仍需复核材料，禁止以“已脱敏”推断所有隐私风险已消除。')
h('2. 学科分片混合检索',3)
p('每个学科维护独立知识点、卡片与先修边。检索结合BM25词项匹配和bge-small-zh向量编码，通过FAISS索引召回候选。运行时最多缓存3个学科分片，控制常驻资源。知识卡片可回到来源，数据更新后重建相应索引，避免代码与知识内容耦合。')
p('既有90条同义改写查询覆盖9个学科，历史Recall@5为78.89%（71/90），说明检索在部分改写表达上仍会遗漏；该样本不能代表当前全部30包或全部大学课程。后续将保留失败查询，分学科补充术语、例题和人工标注，再使用独立测试集评估。[2]')
h('3. 引用与支撑校验',3)
p('检索不足时不强行生成归因；生成后检查引用编号是否属于本次候选集，并以语义相似度筛查论断与所引卡片。失败时重试或显式拒答。既有44条可控输出校验实验的引用违规率从4.55%降至0，拒答率为9.09%；该实验验证拦截机制，不代表真实解题正确率或长期教学效果。[3]')
h('4. 学情建模与间隔复习',3)
p('系统根据题目记录及人工批改更新知识点掌握度，提供章节分布、错因结构和先修回溯。FSRS间隔复习根据用户复习评级调整后续安排。掌握度、置信区间和先修补习推演均为基于现有记录的模型或规则结果，应随新增作答校准，不能把推演值直接表述为真实提分。')
p('变式题通过服务端批改形成反馈；原卷缺少可靠标准答案时，只保存复做内容待人工复核。两种路径明确区分，避免根据文本长度或关键词命中直接产生貌似精确的成绩。')
h('（四）工程、安全与其他技术',2)
p('前端使用Vue 3、TypeScript、Pinia及Element Plus组织页面，ECharts和Vue Flow用于学情与关系图展示，KaTeX用于公式。后端使用Spring Boot和MyBatis-Plus，用户业务表按user_id隔离，文件访问与任务查询共同检查归属。跨服务接口采用既有签名验证与链路追踪，密钥通过环境配置提供。')
p('文件导出以PDFBox生成中文纸质复习材料，Markdown/Vault保留笔记和双链，Anki卡包供后续客户端导入。PWA支持静态工作台缓存，但在线解析与业务同步依赖网络，当前不把静态离线可打开等同于完整离线学习闭环。通知式复习提醒和完整离线队列同步列为后续扩展。')
p('云端模型与本地组件的责任边界需要明确：本地保存用户档案并执行规则校验，必要的页面区域或文本可能发送至配置的模型服务。模型配置、数据保留期和外发授权应在试用前确认。真实短信收码、麦克风正常转写和Anki客户端导入尚缺完整新证据，不能仅由适配器或接口存在推断已可用。')

h('三、项目计划')
h('（一）技术可行性与阶段基础',2)
p('项目已具备前端、Java业务服务与Python AI服务的模块化实现，解析、学习记录与导出能够形成可运行流程。现有技术均可采用成熟开源组件组合实现，主要研发难点集中在复杂卷面结构还原、模型输出核验、多轮任务一致性和真实设备上的交互可靠性，而非单纯搭建界面。')
caption('表3  既有验证与解释范围（截至2026年12月22日）')
table(['范围','既有结果','说明'],[
['前端','60项测试通过，生产构建通过','覆盖组件逻辑、适配器和部分交互故障，不代表全部设备兼容'],
['后端','162项：161通过、1项真实短信探针跳过','覆盖率门禁与构建通过；短信通道实际收码仍需单独验收'],
['AI服务','259项测试通过，覆盖率86.88%','验证管线与异常分支，不等于模型对任意输入都正确'],
['线上流程','9类页面及1份手写样卷完成运行验证','该样卷约47秒完成，2题；只说明有限样本链路可运行']],[2.5,5.3,7.2])
p('表3取自项目既有测试与部署记录，本计划书修订没有重新执行整套软件验收。已完成的测试为继续开发提供基础，但正式用户样本、复杂多字迹、Android真机、模型慢响应和故障演练仍需补齐。对“接口返回成功”“引用编号闭合”“题目识别准确”和“学生学会了”采用不同验收口径。[4]')
h('（二）资源可行性',2)
p('开发资源以现有计算机、开源软件栈和可配置模型接口为基础。轻量服务可按Docker Compose或本地进程部署，Redis任务队列将视觉处理与后续生成分开。8GB内存环境可作为轻量部署验证目标，实际占用须在明确模型、并发与材料页数的条件下测量，不能将资源规划直接写成所有环境下的保证。')
p('实施按前端交互、业务与数据、AI管线、测试与材料四类职责划分，可由现有成员兼任，具体负责人在团队内部确定。支出主要来自模型调用、服务器、备份和真机测试；现阶段不编造固定单页成本或校方采购预算。试用前记录页数、Token、调用次数与费用，设置并发和重试上限，再按任务成本调整方案。')
h('（三）应用与推广可行性',2)
p('先从大学生个人课程材料整理切入，以是否减少重复整理、是否容易核对依据、是否能够持续复习作为试用重点。相比一次性问答，项目提供持续档案和证据关联；相比单纯OCR，项目增加考点组织、校对和复习衔接。这是产品设计差异，不据此声称优于所有同类产品。')
p('推广先采用小范围自愿试用，收集可用性反馈及真实失败材料，再决定是否扩展到课程或班级场景。部分课程数据使用CC BY-NC 4.0授权，商用前须逐项取得授权或替换为自建内容；代码依赖的许可证与课程语料授权分别审查。')
h('（四）排期规划与交付物',2)
p('初赛阶段以提交计划书为主，现有可运行版本作为支撑。2027年1月15日18:00为报名及区域初赛作品提交截止时间；后续区域赛的具体安排以赛区通知为准。[1] 下面为团队拟执行的工作计划，不把未来任务写成已经完成。')
caption('表4  后续排期与阶段交付')
table(['阶段','拟安排时间','重点工作与交付'],[
['初赛材料定稿','2026.12.22—2027.01.05','按三部分完善计划书；复核匿名性、数据来源、功能边界和Word/PDF一致性'],
['初赛提交核查','2027.01.06—01.15','冻结提交版本、校验附件与可选演示材料；在官方截止前完成上传'],
['复杂输入与真机补测','初赛提交后至2027年2月','增加多字迹和复杂版面，完成Android真机浏览器/PWA适配；如需原生展示则补Android交付方案'],
['独立用户试用','2027年2—3月，随赛区安排调整','采集整理耗时、校对工作量和复习完成情况；保存失败样本、反馈及修订记录'],
['后续阶段准备','区域复赛/决赛通知发布后','补齐设计创新、技术、开发、测试文档，以及可运行程序、源码和实际运行视频']],[2.7,4,8.3])
h('（五）质量目标与验收方法',2)
p('下一轮验收以真实任务完成为单位，分别记录采集质量、题号检出、文本与公式还原、原卷定位、知识点关联、引用支撑和人工修正情况。测试材料分为印刷体、清晰手写、复杂手写及多页版式，避免用单类合成样本代表全部场景。性能同时记录排队、视觉、检索与生成耗时，区分冷启动和稳态。')
p('用户试用计划比较相同材料的人工整理与辅助整理过程，记录完成时间、错误修正次数、找回依据所需步骤及用户反馈。样本规模、课程类型、设备和评分方法在试用前确定，取得授权后再采集；结果不足时保留原始问题，不用补造问卷或未执行的对照实验支持结论。')
h('（六）主要风险与应对',2)
caption('表5  风险、应对与验证重点')
table(['风险','应对措施','验证重点'],[
['手写与版式错误','低置信提示、人工校对、保留原始材料与候选','核对题干/作答串段和漏题，记录修正前后结果'],
['模型无依据输出','检索约束、引用与支撑校验、拒答和原文入口','使用错引、弱支撑与跨学科输入测试拦截行为'],
['异步重试与数据不一致','执行轮次检查、状态版本控制、事务更新','迟到回调、重复回调、重新归因和服务故障恢复'],
['移动端能力不足','先验证Android真机体验，必要时补原生承载','采集权限、弱网、键盘遮挡、文件上传与返回流程'],
['隐私与授权风险','最小采集、遮挡复核、访问隔离和数据清理机制','明确外发内容、服务提供方、保留期及撤回方式'],
['语料授权与成本','逐项标记来源、限制用途；统计真实调用成本','商用授权边界、单位任务成本与并发上限']],[2.7,6.1,6.2])

h('四、总结与展望')
p('知阅启思将课程材料识别与长期学习档案连接起来，强调原卷可回查、归因有依据、内容可校对、资产可带走。当前已经形成可运行版本和工程验证基础；下一阶段围绕真实输入、Android设备及独立试用完善证据，以可复核的过程和结果判断项目价值。')
p('初赛交付以本项目计划书为核心，后续按阶段要求补充软件和验证材料。对于尚未完成的通知提醒、原生能力、复杂字迹与长期学习收益，按实施计划逐步验证，不以设计意图代替已经实现的结果。')
h('参考资料')
for text in [
'[1] 示范性软件学院联盟. 关于举办第二十届全国大学生软件创新大赛的参赛通知，2026-10-30，第6—7页；附件六《流程安排》及附件七《项目计划书模板》。官网：www.swcontest.com.cn。',
'[2] 项目既有《多学科语义改写检索评测》，2026-12-10。90条查询、9学科，Recall@5为71/90；为历史样本结果。',
'[3] 项目既有《基准评测记录》及《技术研究报告》，截至2026-12-22。引用校验可控输出实验44条；合成卷视觉基准与线上任务耗时分别统计。',
'[4] 项目既有《代码修复与公网部署验证记录》，2026-12-22。前端60项、后端161项通过及1项跳过、AI259项；线上页面与单份样卷验证。以上为既有工程记录，非本次排版修订重新执行。']:
    pa=doc.add_paragraph(text);pa.paragraph_format.first_line_indent=Pt(0)
    for run in pa.runs:run.font.size=Pt(10.5)
settings=doc.settings.element
u=OxmlElement('w:updateFields');u.set(qn('w:val'),'true');settings.append(u)
doc.save(OUT/f'{NAME}.docx')
(OUT/'content.json').write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding='utf-8')
md='# 知阅启思 初赛项目计划书\n\n'
for item in content:
    if item['type']=='heading':md+='\n'+'#'*(item['level']+1)+' '+item['text']+'\n\n'
    elif item['type']=='paragraph':md+=item['text']+'\n\n'
    else:md+='| '+' | '.join(item['headers'])+' |\n| '+' | '.join(['---']*len(item['headers']))+' |\n'+''.join('| '+' | '.join(row)+' |\n' for row in item['rows'])+'\n'
(OUT/f'{NAME}.md').write_text(md,encoding='utf-8')
print(OUT/f'{NAME}.docx')
