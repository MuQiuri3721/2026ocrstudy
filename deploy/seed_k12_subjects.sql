-- 可选：启用全部 24 个学科包（默认演示库仅 7 科，执行本文件后前端学科选择器可见全量）
SET NAMES utf8mb4;

INSERT INTO subject_config(subject_code, subject_name, stage, category, kp_count, chunk_count, edge_count, has_math_formula, description, source_license, index_path, prompt_version, question_regex, enabled) VALUES
('biology_high','高中生物','high','K12',135,810,222,0,'高中生物全量知识包（135 知识点 / 810 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/biology_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('biology_junior','初中生物','high','K12',66,396,89,0,'初中生物全量知识包（66 知识点 / 396 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/biology_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chemistry_high','高中化学','high','K12',102,612,180,1,'高中化学全量知识包（102 知识点 / 612 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chemistry_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chemistry_junior','初中化学','high','K12',45,270,80,1,'初中化学全量知识包（45 知识点 / 270 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chemistry_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chinese_high','高中语文','high','K12',144,864,183,0,'高中语文全量知识包（144 知识点 / 864 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chinese_junior','初中语文','high','K12',189,1134,224,0,'初中语文全量知识包（189 知识点 / 1134 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chinese_primary','小学语文','high','K12',494,2964,656,0,'小学语文全量知识包（494 知识点 / 2964 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('cs_408','计算机专业基础 408','university','University',96,576,114,1,'计算机专业基础 408全量知识包（96 知识点 / 576 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/cs_408/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('english_high','高中英语','high','K12',259,1554,277,0,'高中英语全量知识包（259 知识点 / 1554 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('english_junior','初中英语','high','K12',257,1542,332,0,'初中英语全量知识包（257 知识点 / 1542 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('english_primary','小学英语','high','K12',275,1650,368,0,'小学英语全量知识包（275 知识点 / 1650 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('geography_high','高中地理','high','K12',119,714,190,0,'高中地理全量知识包（119 知识点 / 714 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/geography_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('geography_junior','初中地理','high','K12',59,354,76,0,'初中地理全量知识包（59 知识点 / 354 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/geography_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('history_high','高中历史','high','K12',120,720,204,0,'高中历史全量知识包（120 知识点 / 720 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/history_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('history_junior','初中历史','high','K12',134,804,213,0,'初中历史全量知识包（134 知识点 / 804 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/history_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('math_high','高中数学','high','K12',271,1626,389,1,'高中数学全量知识包（271 知识点 / 1626 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('math_junior','初中数学','high','K12',315,1890,563,1,'初中数学全量知识包（315 知识点 / 1890 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('math_primary','小学数学','high','K12',294,1764,478,1,'小学数学全量知识包（294 知识点 / 1764 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('morality_junior','初中道德与法治','high','K12',110,660,101,0,'初中道德与法治全量知识包（110 知识点 / 660 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/morality_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('morality_primary','小学道德与法治','high','K12',159,954,227,0,'小学道德与法治全量知识包（159 知识点 / 954 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/morality_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('physics_high','高中物理','high','K12',177,1062,409,1,'高中物理全量知识包（177 知识点 / 1062 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/physics_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('physics_junior','初中物理','high','K12',92,552,123,1,'初中物理全量知识包（92 知识点 / 552 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/physics_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('politics_high','高中思想政治','high','K12',153,918,242,0,'高中思想政治全量知识包（153 知识点 / 918 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/politics_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('science_primary','小学科学','high','K12',262,1572,329,0,'小学科学全量知识包（262 知识点 / 1572 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/science_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1)
ON DUPLICATE KEY UPDATE subject_name=VALUES(subject_name), kp_count=VALUES(kp_count), chunk_count=VALUES(chunk_count), edge_count=VALUES(edge_count), has_math_formula=VALUES(has_math_formula), description=VALUES(description), index_path=VALUES(index_path), enabled=1;
