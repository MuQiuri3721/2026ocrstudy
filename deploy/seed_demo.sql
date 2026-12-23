-- 知阅启思 演示种子数据（MySQL 8 / H2 MySQL 模式通用，需空库执行）
-- 演示账号：demo / demo1234
-- 注意：T-DEMO-001~004 的 doc_page 指向 demo/paper-1.png、demo/paper-2.png、demo/physics.png、demo/cs408.png，
--       这四个文件不入库，首次部署后需执行 `python tools/gen_demo_pages.py` 生成到 backend/data/uploads/demo/，
--       否则任务详情页的「原卷页图」接口会返回 404（题目、归因、变式等数据不受影响）。

SET NAMES utf8mb4;

INSERT IGNORE INTO sys_user(id, username, password, email, nickname, status) VALUES
(1, 'demo', '$2b$10$95xmwbHeDOXR3X6NSHbEL.ACsR6UUyrTFAK40jiY8GjmX5tf0EaOe', 'demo@example.com', '演示学生', 1);

INSERT IGNORE INTO subject_config(id, subject_code, subject_name, stage, category, kp_count, chunk_count,
                           edge_count, has_math_formula, description, source_license, index_path,
                           prompt_version, question_regex, enabled)
VALUES
(1,'analog_circuit','模拟电子技术','university','University',45,289,51,1,'模拟电子技术 · 全量知识包（45 知识点 / 289 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/analog_circuit/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(2,'biology_high','高中生物','high','K12',135,1218,222,0,'高中生物 · 全量知识包（135 知识点 / 1218 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/biology_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(3,'biology_junior','初中生物','junior','K12',66,595,89,0,'初中生物 · 全量知识包（66 知识点 / 595 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/biology_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(4,'chemistry_high','高中化学','high','K12',102,966,180,1,'高中化学 · 全量知识包（102 知识点 / 966 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chemistry_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(5,'chemistry_junior','初中化学','junior','K12',45,408,80,1,'初中化学 · 全量知识包（45 知识点 / 408 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chemistry_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(6,'chinese_high','高中语文','high','K12',144,1296,183,0,'高中语文 · 全量知识包（144 知识点 / 1296 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(7,'chinese_junior','初中语文','junior','K12',189,1701,224,0,'初中语文 · 全量知识包（189 知识点 / 1701 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(8,'chinese_primary','小学语文','primary','K12',494,4446,656,0,'小学语文 · 全量知识包（494 知识点 / 4446 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(9,'college_math','高等数学','university','University',33,225,36,1,'高等数学 · 全量知识包（33 知识点 / 225 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/college_math/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(10,'college_physics','大学物理','university','University',45,310,38,1,'大学物理 · 全量知识包（45 知识点 / 310 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/college_physics/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(11,'cs_408','计算机专业基础 408','university','University',96,576,114,1,'计算机专业基础 408 · 全量知识包（96 知识点 / 576 卡片）','Apache-2.0（自建原创）','/app/data/knowledge/subjects/cs_408/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(12,'database_systems','数据库系统原理','university','University',17,102,17,1,'数据库系统原理 · 全量知识包（17 知识点 / 102 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/database_systems/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(13,'digital_circuit','数字电子技术','university','University',45,283,62,1,'数字电子技术 · 全量知识包（45 知识点 / 283 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/digital_circuit/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(14,'discrete_math','离散数学','university','University',27,175,30,1,'离散数学 · 全量知识包（27 知识点 / 175 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/discrete_math/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(15,'english_high','高中英语','high','K12',259,2331,277,0,'高中英语 · 全量知识包（259 知识点 / 2331 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(16,'english_junior','初中英语','junior','K12',257,2313,332,0,'初中英语 · 全量知识包（257 知识点 / 2313 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(17,'english_primary','小学英语','primary','K12',275,2475,368,0,'小学英语 · 全量知识包（275 知识点 / 2475 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(18,'geography_high','高中地理','high','K12',119,1071,190,0,'高中地理 · 全量知识包（119 知识点 / 1071 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/geography_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(19,'geography_junior','初中地理','junior','K12',59,531,76,0,'初中地理 · 全量知识包（59 知识点 / 531 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/geography_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(20,'history_high','高中历史','high','K12',120,1080,204,0,'高中历史 · 全量知识包（120 知识点 / 1080 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/history_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(21,'history_junior','初中历史','junior','K12',134,1206,213,0,'初中历史 · 全量知识包（134 知识点 / 1206 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/history_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(22,'linear_algebra','线性代数','university','University',23,157,29,1,'线性代数 · 全量知识包（23 知识点 / 157 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/linear_algebra/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(23,'math_high','高中数学','high','K12',271,2439,389,1,'高中数学 · 全量知识包（271 知识点 / 2439 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(24,'math_junior','初中数学','junior','K12',315,2897,563,1,'初中数学 · 全量知识包（315 知识点 / 2897 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(25,'math_primary','小学数学','primary','K12',294,2708,478,1,'小学数学 · 全量知识包（294 知识点 / 2708 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(26,'morality_junior','初中道德与法治','junior','K12',110,990,101,0,'初中道德与法治 · 全量知识包（110 知识点 / 990 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/morality_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(27,'morality_primary','小学道德与法治','primary','K12',159,1431,227,0,'小学道德与法治 · 全量知识包（159 知识点 / 1431 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/morality_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(28,'physics_high','高中物理','high','K12',177,1651,409,1,'高中物理 · 全量知识包（177 知识点 / 1651 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/physics_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(29,'physics_junior','初中物理','junior','K12',92,890,123,1,'初中物理 · 全量知识包（92 知识点 / 890 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/physics_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(30,'politics_high','高中思想政治','high','K12',153,1377,242,0,'高中思想政治 · 全量知识包（153 知识点 / 1377 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/politics_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(31,'probability_stats','概率论与数理统计','university','University',32,220,39,1,'概率论与数理统计 · 全量知识包（32 知识点 / 220 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/probability_stats/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(32,'programming','程序设计基础（C 语言）','university','University',38,230,46,0,'程序设计基础（C 语言） · 全量知识包（38 知识点 / 230 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/programming/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(33,'science_primary','小学科学','primary','K12',262,2358,329,0,'小学科学 · 全量知识包（262 知识点 / 2358 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/science_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
(34,'software_engineering','软件工程','university','University',17,103,17,0,'软件工程 · 全量知识包（17 知识点 / 103 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/software_engineering/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1);

INSERT IGNORE INTO knowledge_point(code, subject, stage, name, chapter, exam_weight) VALUES
('HS-M-FUNC-001', 'math_high', '必修', '函数的概念与表示', '函数', 1.2),
('HS-M-FUNC-002', 'math_high', '必修', '函数的单调性', '函数', 1.4),
('HS-M-FUNC-003', 'math_high', '必修', '二次函数的图象与性质', '函数', 1.3),
('HS-M-DER-001', 'math_high', '选择性必修', '导数的概念', '导数', 1.3),
('HS-M-DER-002', 'math_high', '选择性必修', '导数的运算', '导数', 1.3),
('HS-M-DER-003', 'math_high', '选择性必修', '导数与函数单调性', '导数', 1.5),
('HS-M-TRI-001', 'math_high', '必修', '三角函数的定义与图象', '三角函数', 1.3),
('HS-M-TRI-002', 'math_high', '必修', '三角恒等变换', '三角函数', 1.3),
('HS-M-TRI-003', 'math_high', '必修', '解三角形', '三角函数', 1.2),
('HS-M-SEQ-001', 'math_high', '选择性必修', '数列的概念', '数列', 1.1),
('HS-M-SEQ-002', 'math_high', '选择性必修', '等差数列', '数列', 1.3),
('HS-M-SEQ-003', 'math_high', '选择性必修', '等比数列', '数列', 1.3),
('HS-M-SOL-001', 'math_high', '必修', '空间几何体与三视图', '立体几何', 1.1),
('HS-M-SOL-002', 'math_high', '必修', '线面平行与垂直', '立体几何', 1.3),
('HS-M-SOL-003', 'math_high', '选择性必修', '空间向量与立体几何', '立体几何', 1.4),
('HS-M-ANA-001', 'math_high', '选择性必修', '直线的方程', '解析几何', 1.1),
('HS-M-ANA-002', 'math_high', '选择性必修', '圆的方程', '解析几何', 1.2),
('HS-M-ANA-003', 'math_high', '选择性必修', '圆锥曲线', '解析几何', 1.5),
('HS-M-PRO-001', 'math_high', '选择性必修', '计数原理', '概率统计', 1.1),
('HS-M-PRO-002', 'math_high', '必修', '概率的基本性质', '概率统计', 1.2),
('HS-M-PRO-003', 'math_high', '必修', '统计与抽样', '概率统计', 1.0),
('HS-M-VEC-001', 'math_high', '必修', '平面向量的概念', '向量', 1.0),
('HS-M-VEC-002', 'math_high', '必修', '向量的线性运算', '向量', 1.2),
('HS-M-VEC-003', 'math_high', '必修', '向量的数量积与应用', '向量', 1.3),
('HS-M-INE-001', 'math_high', '必修', '不等式的性质', '不等式', 1.0),
('HS-M-INE-002', 'math_high', '必修', '一元二次不等式', '不等式', 1.2),
('HS-M-INE-003', 'math_high', '必修', '基本不等式', '不等式', 1.2);

INSERT IGNORE INTO kp_dependency(prerequisite_id, topic_id, edge_type) VALUES
('HS-M-FUNC-001', 'HS-M-FUNC-002', 'hard'),
('HS-M-FUNC-002', 'HS-M-FUNC-003', 'hard'),
('HS-M-FUNC-002', 'HS-M-DER-001', 'hard'),
('HS-M-DER-001', 'HS-M-DER-002', 'hard'),
('HS-M-DER-002', 'HS-M-DER-003', 'hard'),
('HS-M-FUNC-001', 'HS-M-TRI-001', 'hard'),
('HS-M-TRI-001', 'HS-M-TRI-002', 'hard'),
('HS-M-TRI-002', 'HS-M-TRI-003', 'hard'),
('HS-M-FUNC-001', 'HS-M-SEQ-001', 'hard'),
('HS-M-SEQ-001', 'HS-M-SEQ-002', 'hard'),
('HS-M-SEQ-002', 'HS-M-SEQ-003', 'hard'),
('HS-M-SOL-001', 'HS-M-SOL-002', 'hard'),
('HS-M-SOL-002', 'HS-M-SOL-003', 'hard'),
('HS-M-VEC-003', 'HS-M-SOL-003', 'hard'),
('HS-M-ANA-001', 'HS-M-ANA-002', 'hard'),
('HS-M-ANA-002', 'HS-M-ANA-003', 'hard'),
('HS-M-PRO-001', 'HS-M-PRO-002', 'hard'),
('HS-M-PRO-002', 'HS-M-PRO-003', 'hard'),
('HS-M-VEC-001', 'HS-M-VEC-002', 'hard'),
('HS-M-VEC-002', 'HS-M-VEC-003', 'hard'),
('HS-M-INE-001', 'HS-M-INE-002', 'hard'),
('HS-M-FUNC-003', 'HS-M-INE-002', 'hard'),
('HS-M-INE-002', 'HS-M-INE-003', 'hard');

INSERT IGNORE INTO kp_chunk(chunk_code, kp_code, content, chunk_type) VALUES
('CHK-0001', 'HS-M-FUNC-001', '函数是定义域到值域的对应关系，每个自变量有唯一确定的函数值。判断两个函数相同需要定义域与对应关系都相同。', 'definition'),
('CHK-0002', 'HS-M-FUNC-002', '判断单调性可用定义法或导数法：任取 x1<x2 比较 f(x1) 与 f(x2)；或求导后判断导函数在区间上的符号。', 'method'),
('CHK-0003', 'HS-M-FUNC-003', '二次函数 f(x)=ax^2+bx+c 的对称轴为 x=-b/(2a)，最值与开口方向有关，配方时注意 a 的符号。', 'pitfall'),
('CHK-0004', 'HS-M-DER-001', '导数刻画函数在一点处的瞬时变化率，几何意义是曲线在该点切线的斜率。', 'definition'),
('CHK-0005', 'HS-M-DER-002', '常见求导公式：幂函数、指数函数、对数函数与三角函数，配合和差积商法则与复合函数链式法则。', 'method'),
('CHK-0006', 'HS-M-DER-003', '导数大于零的区间函数递增，小于零的区间函数递减；极值点处导数为零但导数为零不一定是极值点。', 'method'),
('CHK-0007', 'HS-M-TRI-001', '三角函数以单位圆定义，正弦、余弦、正切随角变化呈周期性，图象的周期与振幅由解析式参数决定。', 'definition'),
('CHK-0008', 'HS-M-TRI-002', '两角和差公式与二倍角公式是恒等变换的核心，化简时优先统一角与函数名。', 'method'),
('CHK-0009', 'HS-M-TRI-003', '解三角形使用正弦定理与余弦定理，注意解的个数讨论，尤其是已知两边及其中一边对角的情形。', 'pitfall'),
('CHK-0010', 'HS-M-SEQ-001', '数列是按顺序排列的一列数，通项公式与递推公式是描述数列的两种基本方式。', 'definition'),
('CHK-0011', 'HS-M-SEQ-002', '等差数列通项 an=a1+(n-1)d，前 n 项和 Sn=n(a1+an)/2，注意公差为零的退化情形。', 'method'),
('CHK-0012', 'HS-M-SEQ-003', '等比数列通项 an=a1*q^(n-1)，求和需分 q=1 与 q≠1 讨论，q 的绝对值影响收敛性。', 'method'),
('CHK-0013', 'HS-M-SOL-001', '空间几何体包括棱柱、棱锥、球等，三视图与直观图互相转化时要注意长对正、高平齐、宽相等。', 'definition'),
('CHK-0014', 'HS-M-SOL-002', '证明线面平行常用线线平行或面面平行转化；证明线面垂直需找到平面内两条相交直线。', 'method'),
('CHK-0015', 'HS-M-SOL-003', '建立空间直角坐标系后用向量法求线面角与二面角，注意法向量方向与角的范围。', 'method'),
('CHK-0016', 'HS-M-ANA-001', '直线方程有斜截式、点斜式与一般式，斜率不存在时对应垂直于 x 轴的直线。', 'definition'),
('CHK-0017', 'HS-M-ANA-002', '圆的标准方程与一般方程可互化，判断直线与圆的位置关系用圆心到直线距离与半径比较。', 'method'),
('CHK-0018', 'HS-M-ANA-003', '圆锥曲线联立消元后要讨论二次项系数是否为零，弦长与中点问题常用韦达定理。', 'pitfall'),
('CHK-0019', 'HS-M-PRO-001', '分类加法与分步乘法是计数基础，排列组合要区分是否有序、是否允许重复。', 'method'),
('CHK-0020', 'HS-M-PRO-002', '概率取值在 0 到 1 之间，互斥事件概率可加，对立事件概率之和为 1。', 'definition'),
('CHK-0021', 'HS-M-PRO-003', '抽样方法包括简单随机抽样、分层抽样与系统抽样，用样本估计总体时注意样本代表性。', 'method'),
('CHK-0022', 'HS-M-VEC-001', '向量既有大小又有方向，零向量方向任意，相等向量要求方向相同且模相等。', 'definition'),
('CHK-0023', 'HS-M-VEC-002', '向量加减法遵循三角形法则与平行四边形法则，共线定理用于证明三点共线。', 'method'),
('CHK-0024', 'HS-M-VEC-003', '数量积 a·b=|a||b|cosθ，可用于求夹角、判断垂直与计算投影。', 'method'),
('CHK-0025', 'HS-M-INE-001', '不等式两边同乘或同除以负数时不等号方向要改变，这是变形中最常见的错误。', 'definition'),
('CHK-0026', 'HS-M-INE-002', '一元二次不等式结合对应二次函数图象与判别式求解，注意端点取舍。', 'method'),
('CHK-0027', 'HS-M-INE-003', '基本不等式使用前提是一正二定三相等，等号成立条件不满足时不能直接取最小值。', 'pitfall'),
('CHK-0028', 'HS-M-TRI-002', '化简 sin2x 时使用二倍角公式，注意角的范围与符号。', 'example'),
('CHK-0029', 'HS-M-SEQ-002', '等差数列求和可用首末项公式，也可用倒序相加法推导。', 'method'),
('CHK-0030', 'HS-M-ANA-003', '圆锥曲线弦长问题联立后注意判别式与斜率不存在的情况。', 'pitfall');

INSERT IGNORE INTO file_record(id, user_id, original_name, storage_path, ext, mime, size, page_count, sha256) VALUES
(1, 1, 'demo-paper-1.png', 'demo/paper-1.png', 'png', 'image/png', 102400, 1, 'demo-sha-1'),
(2, 1, 'demo-paper-2.png', 'demo/paper-2.png', 'png', 'image/png', 112640, 1, 'demo-sha-2');

INSERT IGNORE INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage, progress, retry_count, idempotent_key, pipeline_version, deleted, finished_at) VALUES
(1, 'T-DEMO-001', 'tr-demo-1', 1, 1, 'math_high', '1-1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'demo-key-1', 'v1', 0, '2026-12-08 10:00:00'),
(2, 'T-DEMO-002', 'tr-demo-2', 1, 2, 'math_high', '1-1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'demo-key-2', 'v1', 0, '2026-12-09 10:00:00');

INSERT IGNORE INTO doc_page(user_id, task_id, page_no, raw_image_path, processed_image_path, layout_type, raw_width, raw_height, processed_width, processed_height, avg_confidence) VALUES
(1, 1, 1, 'demo/paper-1.png', 'demo/paper-1-processed.png', 'single_column', 1000, 1400, 1000, 1400, 0.93),
(1, 2, 1, 'demo/paper-2.png', 'demo/paper-2-processed.png', 'double_column', 1000, 1400, 1000, 1400, 0.90);

INSERT IGNORE INTO question(id, user_id, task_id, page_id, qid, bbox, bbox_coord, stem, original_stem, answer_text, original_answer, mark_type, score, full_score, difficulty, ocr_confidence, needs_review, is_reviewed, source) VALUES
(1, 1, 1, 1, 'Q1', '[80,120,900,200]', 'processed', '已知函数 $f(x)=x^2$，求 $f(2)$。', '已知函数 $f(x)=x^2$，求 $f(2)$。', '4', '4', 'correct', 6, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(2, 1, 1, 1, 'Q2', '[80,120,900,200]', 'processed', '求函数 $f(x)=x^2-4x+3$ 的单调递减区间。', '求函数 $f(x)=x^2-4x+3$ 的单调递减区间。', '$x<2$', '$x<2$', 'wrong', 0, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(3, 1, 1, 1, 'Q3', '[80,120,900,200]', 'processed', '解方程 $2^{x-1}=8$。', '解方程 $2^{x-1}=8$。', 'x=4', 'x=4', 'wrong', 0, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(4, 1, 2, 2, 'Q4', '[80,120,900,200]', 'processed', '已知等差数列 $a_n$ 中 $a_1=1$，公差 $d=2$，求 $a_5$。', '已知等差数列 $a_n$ 中 $a_1=1$，公差 $d=2$，求 $a_5$。', '9', '9', 'correct', 6, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(5, 1, 2, 2, 'Q5', '[80,120,900,200]', 'processed', '求 sin30° 的值。', '求 sin30° 的值。', '1/2', '1/2', 'correct', 6, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(6, 1, 2, 2, 'Q6', '[80,120,900,200]', 'processed', '求函数 $y=x^3-3x$ 的极值点。', '求函数 $y=x^3-3x$ 的极值点。', 'x=±1', 'x=±1', 'wrong', 0, 8, 1.0, 0.93, 0, 0, 'ocr_paper_api');

-- 为演示任务 1 的 Q3 预置一条 OCR/VLM 冲突待校对样例，便于直观体验双候选人机协同校对
UPDATE question
SET stem='解方程 2^(x-l)=8。',
    original_stem='解方程 2^(x-l)=8。',
    answer_text='x-l=3, x=4',
    original_answer='x-l=3, x=4',
    ocr_confidence=0.580,
    needs_review=1,
    review_reason='vlm_conflict',
    vlm_candidate_stem='解方程 $2^{x-1}=8$。',
    vlm_candidate_answer='$x - 1 = 3 \\Rightarrow x = 4$',
    vlm_edit_ratio=0.615
WHERE id=3 AND task_id=1 AND is_reviewed=0;

INSERT IGNORE INTO question_kp(user_id, question_id, kp_code, confidence) VALUES
(1, 1, 'HS-M-FUNC-001', 0.92),
(1, 2, 'HS-M-FUNC-002', 0.92),
(1, 2, 'HS-M-DER-003', 0.70),
(1, 3, 'HS-M-FUNC-003', 0.92),
(1, 4, 'HS-M-SEQ-002', 0.92),
(1, 5, 'HS-M-TRI-001', 0.92),
(1, 6, 'HS-M-DER-003', 0.92);

INSERT IGNORE INTO question_analysis(id, user_id, task_id, question_id, error_type, claims_json, citations_json, root_cause_chain, min_support_sim, is_refused) VALUES
(1, 1, 1, 2, '概念混淆', '[{"claim_id":"c1","text":"开口向上的二次函数在对称轴左侧递减"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0002"]}]', '[{"code":"HS-M-FUNC-002"},{"code":"HS-M-FUNC-001"}]', 0.78, 0),
(2, 1, 1, 3, '计算失误', '[{"claim_id":"c1","text":"指数方程化同底后指数相等"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0003"]}]', '[{"code":"HS-M-FUNC-003"}]', 0.72, 0),
(3, 1, 2, 6, '方法缺失', '[{"claim_id":"c1","text":"先求导再令导数为零判断极值"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0006"]}]', '[{"code":"HS-M-DER-003"},{"code":"HS-M-DER-002"}]', 0.81, 0);

INSERT IGNORE INTO variant_question(id, user_id, task_id, question_id, kp_code, difficulty, stem, answer, explanation) VALUES
(1, 1, 1, 2, 'HS-M-FUNC-002', 1.0, '变式题 1：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(2, 1, 1, 2, 'HS-M-FUNC-002', 1.0, '变式题 2：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(3, 1, 1, 2, 'HS-M-FUNC-002', 1.0, '变式题 3：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(4, 1, 1, 3, 'HS-M-FUNC-002', 1.0, '变式题 1：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(5, 1, 1, 3, 'HS-M-FUNC-002', 1.0, '变式题 2：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(6, 1, 1, 3, 'HS-M-FUNC-002', 1.0, '变式题 3：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(7, 1, 2, 6, 'HS-M-FUNC-002', 1.0, '变式题 1：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(8, 1, 2, 6, 'HS-M-FUNC-002', 1.0, '变式题 2：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(9, 1, 2, 6, 'HS-M-FUNC-002', 1.0, '变式题 3：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。');

INSERT IGNORE INTO analysis_result(user_id, task_id, summary, weak_points, vlm_trigger_rate, citation_violation_rate, refusal_rate, model, prompt_ver, token_in, token_out) VALUES
(1, 1, '本次试卷共 3 题，错 2 题，薄弱点在函数单调性与指数方程。', '["HS-M-FUNC-002","HS-M-FUNC-003"]', 0.05, 0, 0, 'deepseek-chat', 'v1', 4200, 1200),
(1, 2, '本次试卷共 3 题，错 1 题，薄弱点在导数极值判定。', '["HS-M-DER-003"]', 0.03, 0, 0, 'deepseek-chat', 'v1', 3800, 1100);

INSERT IGNORE INTO mastery(user_id, kp_code, score, evidence, evidence_status) VALUES
(1, 'HS-M-FUNC-001', 0.82, 3.0, 'sufficient'),
(1, 'HS-M-FUNC-002', 0.78, 3.0, 'sufficient'),
(1, 'HS-M-FUNC-003', 0.38, 3.0, 'sufficient'),
(1, 'HS-M-SEQ-002', 0.76, 3.0, 'sufficient'),
(1, 'HS-M-TRI-001', 0.88, 3.0, 'sufficient'),
(1, 'HS-M-DER-003', 0.42, 3.0, 'sufficient');

INSERT IGNORE INTO mastery_snapshot(user_id, task_id, kp_code, exam_score, mastery_before, mastery_after, created_at) VALUES
(1, 1, 'HS-M-FUNC-001', 0.72, 0.5, 0.77, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-FUNC-001', 0.82, 0.77, 0.82, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-FUNC-002', 0.35, 0.5, 0.4, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-FUNC-002', 0.75, 0.4, 0.75, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-FUNC-003', 0.28, 0.5, 0.33, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-FUNC-003', 0.38, 0.33, 0.38, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-SEQ-002', 0.66, 0.5, 0.71, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-SEQ-002', 0.76, 0.71, 0.76, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-TRI-001', 0.78, 0.5, 0.83, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-TRI-001', 0.88, 0.83, 0.88, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-DER-003', 0.32, 0.5, 0.37, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-DER-003', 0.42, 0.37, 0.42, '2026-12-09 10:00:00');

INSERT IGNORE INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses) VALUES
(1, 2, 'REVIEW', 4, 5, '2026-12-09 08:00:00', 1, 0),
(1, 6, 'REVIEW', 2, 6, '2026-12-09 09:00:00', 1, 1);

-- ===== 跨学科学科包种子：physics_high / cs_408（任务 3/4）=====
INSERT IGNORE INTO file_record(id, user_id, original_name, storage_path, ext, mime, size, page_count, sha256) VALUES
(3, 1, 'demo-physics.png', 'demo/physics.png', 'png', 'image/png', 118000, 1, 'demo-sha-3'),
(4, 1, 'demo-cs408.png', 'demo/cs408.png', 'png', 'image/png', 126000, 1, 'demo-sha-4');

INSERT IGNORE INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage, progress, retry_count, idempotent_key, pipeline_version, deleted, finished_at) VALUES
(3, 'T-DEMO-003', 'tr-demo-3', 1, 3, 'physics_high', '1-1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'demo-key-3', 'v1', 0, '2026-12-09 15:00:00'),
(4, 'T-DEMO-004', 'tr-demo-4', 1, 4, 'cs_408', '1-1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'demo-key-4', 'v1', 0, '2026-12-09 16:00:00');

INSERT IGNORE INTO doc_page(user_id, task_id, page_no, raw_image_path, processed_image_path, layout_type, raw_width, raw_height, processed_width, processed_height, avg_confidence) VALUES
(1, 3, 1, 'demo/physics.png', 'demo/physics-processed.png', 'single_column', 1000, 1400, 1000, 1400, 0.92),
(1, 4, 1, 'demo/cs408.png', 'demo/cs408-processed.png', 'single_column', 1000, 1400, 1000, 1400, 0.94);

INSERT IGNORE INTO knowledge_point(code, subject, stage, name, chapter, exam_weight) VALUES
('PHY-H-MECH-001', 'physics_high', '必修', '牛顿第二定律', '力学', 1.5),
('PHY-H-MECH-002', 'physics_high', '必修', '圆周运动', '力学', 1.4),
('PHY-H-ELEC-001', 'physics_high', '选择性必修', '电磁感应', '电磁学', 1.4),
('CS408-OS-011', 'cs_408', '大学', '虚拟内存', '操作系统', 1.5),
('CS408-CO-014', 'cs_408', '大学', '页表', '计算机组成原理', 1.4),
('CS408-DS-012', 'cs_408', '大学', '堆', '数据结构', 1.3),
('CS408-NET-012', 'cs_408', '大学', '可靠传输', '计算机网络', 1.5);

INSERT IGNORE INTO kp_dependency(prerequisite_id, topic_id, edge_type) VALUES
('PHY-H-MECH-001', 'PHY-H-MECH-002', 'hard'),
('PHY-H-MECH-001', 'PHY-H-ELEC-001', 'soft'),
('CS408-CO-014', 'CS408-OS-011', 'hard');

INSERT IGNORE INTO kp_chunk(chunk_code, kp_code, content, chunk_type) VALUES
('CHK-0031', 'PHY-H-MECH-001', '牛顿第二定律：物体加速度与所受合外力成正比、与质量成反比，方向与合外力相同。', 'definition'),
('CHK-0032', 'PHY-H-MECH-001', '应用牛顿第二定律先选研究对象，再受力分析、建立坐标、列方程并检验单位。', 'method'),
('CHK-0033', 'PHY-H-MECH-002', '匀速圆周运动的向心加速度始终指向圆心，只改变速度方向不改变速率。', 'definition'),
('CHK-0034', 'PHY-H-MECH-002', '圆周运动易错点：向心力是效果力，不能重复计入受力分析。', 'pitfall'),
('CHK-0035', 'PHY-H-ELEC-001', '电磁感应中感应电流的磁场总是阻碍引起感应电流的磁通量变化。', 'definition'),
('CHK-0036', 'PHY-H-ELEC-001', '判断感应电动势方向用楞次定律或右手定则，先明确磁通量增减再判断。', 'method'),
('CHK-0037', 'CS408-OS-011', '虚拟内存通过页表把虚拟地址映射到物理页框，使进程获得连续地址空间。', 'definition'),
('CHK-0038', 'CS408-OS-011', '缺页时触发缺页中断，由操作系统选择页面置换算法并更新页表。', 'method'),
('CHK-0039', 'CS408-CO-014', '页表记录虚拟页号到物理页框号的映射，页表项包含有效位、访问位与脏位。', 'definition'),
('CHK-0040', 'CS408-CO-014', '多级页表可减少页表占用，但会增加地址转换次数，需用 TLB 加速。', 'pitfall'),
('CHK-0041', 'CS408-DS-012', '堆是完全二叉树，通常用数组存储，根结点为最值，插入与删除需向上/向下调整。', 'definition'),
('CHK-0042', 'CS408-DS-012', '建堆可自底向上调整，时间复杂度 O(n)；单次插入或删除堆顶为 O(log n)。', 'method'),
('CHK-0043', 'CS408-NET-012', 'TCP 通过序号、确认号、超时重传与滑动窗口实现可靠传输。', 'definition'),
('CHK-0044', 'CS408-NET-012', 'TCP 可靠传输易错点：确认号表示期望收到的下一个字节序号。', 'pitfall');

INSERT IGNORE INTO question(id, user_id, task_id, page_id, qid, bbox, bbox_coord, stem, original_stem, answer_text, original_answer, mark_type, score, full_score, difficulty, ocr_confidence, needs_review, is_reviewed, source) VALUES
(7, 1, 3, 3, 'Q1', '[80,120,900,200]', 'processed', '质量为 2kg 的物体在水平恒力 6N 作用下运动，求加速度。', '质量为 2kg 的物体在水平恒力 6N 作用下运动，求加速度。', '3m/s^2', '3m/s^2', 'wrong', 0, 6, 1.0, 0.92, 0, 0, 'ocr_paper_api'),
(8, 1, 3, 3, 'Q2', '[80,320,900,400]', 'processed', '闭合回路磁通量均匀增加时，感应电动势方向如何判断？', '闭合回路磁通量均匀增加时，感应电动势方向如何判断？', '楞次定律', '楞次定律', 'correct', 6, 6, 1.0, 0.92, 0, 0, 'ocr_paper_api'),
(9, 1, 3, 3, 'Q3', '[80,520,900,600]', 'processed', '细绳系小球做匀速圆周运动，向心加速度方向如何？', '细绳系小球做匀速圆周运动，向心加速度方向如何？', '指向圆心', '指向圆心', 'wrong', 0, 6, 1.0, 0.92, 0, 0, 'ocr_paper_api'),
(10, 1, 4, 4, 'Q1', '[80,120,900,200]', 'processed', '虚拟内存页表项中的有效位与访问位分别起什么作用？', '虚拟内存页表项中的有效位与访问位分别起什么作用？', '有效位标识映射是否有效，访问位用于页面置换', '有效位标识映射是否有效，访问位用于页面置换', 'wrong', 0, 6, 1.0, 0.94, 0, 0, 'ocr_paper_api'),
(11, 1, 4, 4, 'Q2', '[80,320,900,400]', 'processed', '堆的插入与删除堆顶操作的时间复杂度是多少？', '堆的插入与删除堆顶操作的时间复杂度是多少？', 'O(log n)', 'O(log n)', 'correct', 6, 6, 1.0, 0.94, 0, 0, 'ocr_paper_api'),
(12, 1, 4, 4, 'Q3', '[80,520,900,600]', 'processed', 'TCP 如何通过序号、确认与重传实现可靠传输？', 'TCP 如何通过序号、确认与重传实现可靠传输？', '序号标识字节流，确认号表示期望的下一个字节，超时重传丢失报文', '序号标识字节流，确认号表示期望的下一个字节，超时重传丢失报文', 'half', 3, 6, 1.0, 0.94, 0, 0, 'ocr_paper_api');

INSERT IGNORE INTO question_kp(user_id, question_id, kp_code, confidence) VALUES
(1, 7, 'PHY-H-MECH-001', 0.93),
(1, 8, 'PHY-H-ELEC-001', 0.93),
(1, 9, 'PHY-H-MECH-002', 0.93),
(1, 10, 'CS408-OS-011', 0.95),
(1, 11, 'CS408-DS-012', 0.95),
(1, 12, 'CS408-NET-012', 0.95);

INSERT IGNORE INTO question_analysis(id, user_id, task_id, question_id, error_type, claims_json, citations_json, root_cause_chain, min_support_sim, is_refused) VALUES
(4, 1, 3, 7, '概念混淆', '[{"claim_id":"c1","text":"先求合外力再用 F=ma 求加速度"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0031","CHK-0032"]}]', '[{"code":"PHY-H-MECH-001"}]', 0.79, 0),
(5, 1, 3, 9, '概念混淆', '[{"claim_id":"c1","text":"向心加速度方向始终指向圆心"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0033","CHK-0034"]}]', '[{"code":"PHY-H-MECH-002"},{"code":"PHY-H-MECH-001"}]', 0.76, 0),
(6, 1, 4, 10, '概念混淆', '[{"claim_id":"c1","text":"有效位判断页是否在内存，访问位供置换算法参考"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0037","CHK-0039"]}]', '[{"code":"CS408-OS-011"},{"code":"CS408-CO-014"}]', 0.84, 0),
(7, 1, 4, 12, '方法缺失', '[{"claim_id":"c1","text":"TCP 用序号、确认号与超时重传保证可靠"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0043","CHK-0044"]}]', '[{"code":"CS408-NET-012"}]', 0.81, 0);

INSERT IGNORE INTO variant_question(id, user_id, task_id, question_id, kp_code, difficulty, stem, answer, explanation) VALUES
(10, 1, 4, 10, 'CS408-OS-011', 1.0, '变式：说明多级页表如何减少页表占用。', '答案见解析', '按页表分级与 TLB 命中过程作答。'),
(11, 1, 4, 10, 'CS408-OS-011', 1.2, '变式：缺页中断处理流程包含哪些步骤？', '答案见解析', '按中断、置换、页表更新、恢复执行作答。'),
(12, 1, 4, 12, 'CS408-NET-012', 1.0, '变式：TCP 超时重传时间如何估算？', '答案见解析', '结合 RTT 与 RTO 自适应计算作答。');

INSERT IGNORE INTO analysis_result(user_id, task_id, summary, weak_points, vlm_trigger_rate, citation_violation_rate, refusal_rate, model, prompt_ver, token_in, token_out) VALUES
(1, 3, '本次物理阶段测共 3 题，错 2 题，薄弱点在牛顿第二定律与圆周运动。', '["PHY-H-MECH-001","PHY-H-MECH-002"]', 0.02, 0, 0, 'deepseek-chat', 'v1', 2600, 900),
(1, 4, '本次 408 真题卷共 3 题，错 1 题半对 1 题，薄弱点在虚拟内存与 TCP 可靠传输。', '["CS408-OS-011","CS408-NET-012"]', 0.04, 0, 0, 'deepseek-chat', 'v1', 3100, 1000);

INSERT IGNORE INTO mastery(user_id, kp_code, score, evidence, evidence_status) VALUES
(1, 'PHY-H-MECH-001', 0.52, 3.0, 'sufficient'),
(1, 'PHY-H-MECH-002', 0.44, 3.0, 'sufficient'),
(1, 'PHY-H-ELEC-001', 0.88, 3.0, 'sufficient'),
(1, 'CS408-OS-011', 0.41, 3.0, 'sufficient'),
(1, 'CS408-CO-014', 0.63, 3.0, 'sufficient'),
(1, 'CS408-DS-012', 0.86, 3.0, 'sufficient'),
(1, 'CS408-NET-012', 0.58, 3.0, 'sufficient');

INSERT IGNORE INTO mastery_snapshot(user_id, task_id, kp_code, exam_score, mastery_before, mastery_after, created_at) VALUES
(1, 3, 'PHY-H-MECH-001', 0.30, 0.50, 0.52, '2026-12-09 15:00:00'),
(1, 3, 'PHY-H-MECH-002', 0.28, 0.50, 0.44, '2026-12-09 15:00:00'),
(1, 4, 'CS408-OS-011', 0.32, 0.50, 0.41, '2026-12-09 16:00:00'),
(1, 4, 'CS408-NET-012', 0.50, 0.50, 0.58, '2026-12-09 16:00:00');

INSERT IGNORE INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses) VALUES
(1, 7, 'REVIEW', 2, 5, '2026-12-09 18:00:00', 1, 0),
(1, 9, 'REVIEW', 2, 6, '2026-12-09 18:30:00', 1, 1),
(1, 10, 'REVIEW', 3, 5, '2026-12-09 19:00:00', 1, 1),
(1, 12, 'NEW', 1, 5, '2026-12-09 19:30:00', 0, 0);
