-- 知阅启思 演示种子数据（MySQL 8 / H2 MySQL 模式通用，需空库执行）
-- 演示账号：demo / demo1234

INSERT INTO sys_user(id, username, password, email, nickname, status) VALUES
(1, 'demo', '$2b$10$95xmwbHeDOXR3X6NSHbEL.ACsR6UUyrTFAK40jiY8GjmX5tf0EaOe', 'demo@example.com', '演示学生', 1);

INSERT INTO subject_config(id, subject_code, subject_name, index_path, prompt_version, question_regex, enabled)
VALUES (1, 'math_high', '高中数学', '/app/data/knowledge/index/faiss.index', 'v1', '^[0-9]{1,2}[.、．]', 1);

INSERT INTO knowledge_point(code, subject, stage, name, chapter, exam_weight) VALUES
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

INSERT INTO kp_dependency(prerequisite_id, topic_id, edge_type) VALUES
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

INSERT INTO kp_chunk(chunk_code, kp_code, content, chunk_type) VALUES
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

INSERT INTO file_record(id, user_id, original_name, storage_path, ext, mime, size, page_count, sha256) VALUES
(1, 1, 'demo-paper-1.png', 'demo/paper-1.png', 'png', 'image/png', 102400, 1, 'demo-sha-1'),
(2, 1, 'demo-paper-2.png', 'demo/paper-2.png', 'png', 'image/png', 112640, 1, 'demo-sha-2');

INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage, progress, retry_count, idempotent_key, pipeline_version, deleted, finished_at) VALUES
(1, 'T-DEMO-001', 'tr-demo-1', 1, 1, 'math_high', '1-1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'demo-key-1', 'v1', 0, '2026-12-08 10:00:00'),
(2, 'T-DEMO-002', 'tr-demo-2', 1, 2, 'math_high', '1-1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'demo-key-2', 'v1', 0, '2026-12-09 10:00:00');

INSERT INTO doc_page(user_id, task_id, page_no, raw_image_path, processed_image_path, layout_type, raw_width, raw_height, processed_width, processed_height, avg_confidence) VALUES
(1, 1, 1, 'demo/paper-1.png', 'demo/paper-1-processed.png', 'single_column', 1000, 1400, 1000, 1400, 0.93),
(1, 2, 1, 'demo/paper-2.png', 'demo/paper-2-processed.png', 'double_column', 1000, 1400, 1000, 1400, 0.90);

INSERT INTO question(id, user_id, task_id, page_id, qid, bbox, bbox_coord, stem, original_stem, answer_text, original_answer, mark_type, score, full_score, difficulty, ocr_confidence, needs_review, is_reviewed, source) VALUES
(1, 1, 1, 1, 'Q1', '[80,120,900,200]', 'processed', '已知函数 $f(x)=x^2$，求 $f(2)$。', '已知函数 $f(x)=x^2$，求 $f(2)$。', '4', '4', 'correct', 6, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(2, 1, 1, 1, 'Q2', '[80,120,900,200]', 'processed', '求函数 $f(x)=x^2-4x+3$ 的单调递减区间。', '求函数 $f(x)=x^2-4x+3$ 的单调递减区间。', '$x<2$', '$x<2$', 'wrong', 0, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(3, 1, 1, 1, 'Q3', '[80,120,900,200]', 'processed', '解方程 $2^{x-1}=8$。', '解方程 $2^{x-1}=8$。', 'x=4', 'x=4', 'wrong', 0, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(4, 1, 2, 2, 'Q4', '[80,120,900,200]', 'processed', '已知等差数列 $a_n$ 中 $a_1=1$，公差 $d=2$，求 $a_5$。', '已知等差数列 $a_n$ 中 $a_1=1$，公差 $d=2$，求 $a_5$。', '9', '9', 'correct', 6, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(5, 1, 2, 2, 'Q5', '[80,120,900,200]', 'processed', '求 sin30° 的值。', '求 sin30° 的值。', '1/2', '1/2', 'correct', 6, 6, 1.0, 0.93, 0, 0, 'ocr_paper_api'),
(6, 1, 2, 2, 'Q6', '[80,120,900,200]', 'processed', '求函数 $y=x^3-3x$ 的极值点。', '求函数 $y=x^3-3x$ 的极值点。', 'x=±1', 'x=±1', 'wrong', 0, 8, 1.0, 0.93, 0, 0, 'ocr_paper_api');

INSERT INTO question_kp(user_id, question_id, kp_code, confidence) VALUES
(1, 1, 'HS-M-FUNC-001', 0.92),
(1, 2, 'HS-M-FUNC-002', 0.92),
(1, 3, 'HS-M-FUNC-003', 0.92),
(1, 4, 'HS-M-SEQ-002', 0.92),
(1, 5, 'HS-M-TRI-001', 0.92),
(1, 6, 'HS-M-DER-003', 0.92);

INSERT INTO question_analysis(id, user_id, task_id, question_id, error_type, claims_json, citations_json, root_cause_chain, min_support_sim, is_refused) VALUES
(1, 1, 1, 2, '概念混淆', '[{"claim_id":"c1","text":"开口向上的二次函数在对称轴左侧递减"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0002"]}]', '[{"code":"HS-M-FUNC-002"},{"code":"HS-M-FUNC-001"}]', 0.78, 0),
(2, 1, 1, 3, '计算失误', '[{"claim_id":"c1","text":"指数方程化同底后指数相等"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0003"]}]', '[{"code":"HS-M-FUNC-003"}]', 0.72, 0),
(3, 1, 2, 6, '方法缺失', '[{"claim_id":"c1","text":"先求导再令导数为零判断极值"}]', '[{"claim_id":"c1","chunk_codes":["CHK-0006"]}]', '[{"code":"HS-M-DER-003"},{"code":"HS-M-DER-002"}]', 0.81, 0);

INSERT INTO variant_question(id, user_id, task_id, question_id, kp_code, difficulty, stem, answer, explanation) VALUES
(1, 1, 1, 2, 'HS-M-FUNC-002', 1.0, '变式题 1：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(2, 1, 1, 2, 'HS-M-FUNC-002', 1.0, '变式题 2：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(3, 1, 1, 2, 'HS-M-FUNC-002', 1.0, '变式题 3：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(4, 1, 1, 3, 'HS-M-FUNC-002', 1.0, '变式题 1：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(5, 1, 1, 3, 'HS-M-FUNC-002', 1.0, '变式题 2：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(6, 1, 1, 3, 'HS-M-FUNC-002', 1.0, '变式题 3：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(7, 1, 2, 6, 'HS-M-FUNC-002', 1.0, '变式题 1：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(8, 1, 2, 6, 'HS-M-FUNC-002', 1.0, '变式题 2：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。'),
(9, 1, 2, 6, 'HS-M-FUNC-002', 1.0, '变式题 3：围绕该错题更换条件后重新求解。', '答案见解析', '先定位知识点，再按通法分步求解。');

INSERT INTO analysis_result(user_id, task_id, summary, weak_points, vlm_trigger_rate, citation_violation_rate, refusal_rate, model, prompt_ver, token_in, token_out) VALUES
(1, 1, '本次试卷共 3 题，错 2 题，薄弱点在函数单调性与指数方程。', '["HS-M-FUNC-002","HS-M-FUNC-003"]', 0.05, 0, 0, 'deepseek-chat', 'v1', 4200, 1200),
(1, 2, '本次试卷共 3 题，错 1 题，薄弱点在导数极值判定。', '["HS-M-DER-003"]', 0.03, 0, 0, 'deepseek-chat', 'v1', 3800, 1100);

INSERT INTO mastery(user_id, kp_code, score, evidence, evidence_status) VALUES
(1, 'HS-M-FUNC-001', 0.82, 3.0, 'sufficient'),
(1, 'HS-M-FUNC-002', 0.45, 3.0, 'sufficient'),
(1, 'HS-M-FUNC-003', 0.38, 3.0, 'sufficient'),
(1, 'HS-M-SEQ-002', 0.76, 3.0, 'sufficient'),
(1, 'HS-M-TRI-001', 0.88, 3.0, 'sufficient'),
(1, 'HS-M-DER-003', 0.42, 3.0, 'sufficient');

INSERT INTO mastery_snapshot(user_id, task_id, kp_code, exam_score, mastery_before, mastery_after, created_at) VALUES
(1, 1, 'HS-M-FUNC-001', 0.72, 0.5, 0.77, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-FUNC-001', 0.82, 0.77, 0.82, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-FUNC-002', 0.35, 0.5, 0.4, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-FUNC-002', 0.45, 0.4, 0.45, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-FUNC-003', 0.28, 0.5, 0.33, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-FUNC-003', 0.38, 0.33, 0.38, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-SEQ-002', 0.66, 0.5, 0.71, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-SEQ-002', 0.76, 0.71, 0.76, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-TRI-001', 0.78, 0.5, 0.83, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-TRI-001', 0.88, 0.83, 0.88, '2026-12-09 10:00:00'),
(1, 1, 'HS-M-DER-003', 0.32, 0.5, 0.37, '2026-12-01 10:00:00'),
(1, 2, 'HS-M-DER-003', 0.42, 0.37, 0.42, '2026-12-09 10:00:00');

INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses) VALUES
(1, 2, 'REVIEW', 4, 5, '2026-12-09 08:00:00', 1, 0),
(1, 6, 'REVIEW', 2, 6, '2026-12-09 09:00:00', 1, 1);
