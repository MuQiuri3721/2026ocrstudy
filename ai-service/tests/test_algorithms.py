import unittest

from app.llm.citation_guard import Claim, validate_citations
from app.pipelines.structure import TextLine, detect_columns, group_into_questions
from app.rag.mastery import bfs_root_causes, exam_score, update_mastery, weakness_priority


def line(text: str, y1: float, y2: float, x1: float, x2: float) -> TextLine:
    return TextLine(text=text, x1=x1, y1=y1, x2=x2, y2=y2, confidence=0.9)


class StructureTest(unittest.TestCase):
    def test_single_column_two_questions_with_steps(self):
        lines = [
            line("1. 已知函数 f(x)=x^2-4x+3，求单调区间", 10, 20, 50, 600),
            line("1. 当 x>0 时，f'(x)>0", 25, 35, 60, 500),
            line("所以函数在 (2,+∞) 递增", 40, 50, 60, 520),
            line("2. 求函数 g(x)=sin x 的最大值", 100, 110, 50, 600),
        ]
        questions = group_into_questions(lines, page_width=800)
        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0]["qid"], "Q1")
        self.assertIn("当 x>0 时", questions[0]["text"])
        self.assertEqual(questions[1]["qid"], "Q2")

    def test_double_column_six_questions(self):
        lines = []
        for i, num in enumerate([1, 2, 3]):
            lines.append(line(f"{num}. 题目内容", 10 + i * 60, 20 + i * 60, 50, 450))
        for i, num in enumerate([4, 5, 6]):
            lines.append(line(f"{num}. 题目内容", 10 + i * 60, 20 + i * 60, 540, 940))
        columns = detect_columns(lines, page_width=1000)
        self.assertEqual(len(columns), 2)
        questions = group_into_questions(lines, page_width=1000)
        self.assertEqual(len(questions), 6)
        self.assertEqual([q["qid"] for q in questions], ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"])

    def test_number_regression_counts_as_continuation(self):
        lines = [
            line("3. 解方程 x^2=4", 10, 20, 50, 600),
            line("3. 由题意可知 x=2", 60, 70, 50, 600),
        ]
        questions = group_into_questions(lines, page_width=800)
        self.assertEqual(len(questions), 1)


class CitationGuardTest(unittest.TestCase):
    def test_valid_citations(self):
        claims = [Claim("c1", "函数在 x=2 处取得最小值")]
        citations = [{"claim_id": "c1", "chunk_codes": ["CHK-0001"]}]
        self.assertEqual(validate_citations(claims, citations, {"CHK-0001", "CHK-0002"}), [])

    def test_missing_citation(self):
        claims = [Claim("c1", "结论 A"), Claim("c2", "结论 B")]
        citations = [{"claim_id": "c1", "chunk_codes": ["CHK-0001"]}]
        errors = validate_citations(claims, citations, {"CHK-0001"})
        self.assertTrue(any("c2" in e and "缺少引用" in e for e in errors))

    def test_out_of_recall_set(self):
        claims = [Claim("c1", "结论 A")]
        citations = [{"claim_id": "c1", "chunk_codes": ["CHK-9999"]}]
        errors = validate_citations(claims, citations, {"CHK-0001"})
        self.assertTrue(any("CHK-9999" in e for e in errors))

    def test_unknown_claim(self):
        claims = [Claim("c1", "结论 A")]
        citations = [
            {"claim_id": "c1", "chunk_codes": ["CHK-0001"]},
            {"claim_id": "c9", "chunk_codes": ["CHK-0001"]},
        ]
        errors = validate_citations(claims, citations, {"CHK-0001"})
        self.assertTrue(any("c9" in e for e in errors))


class MasteryTest(unittest.TestCase):
    def test_exam_score_weighted(self):
        score = exam_score([(1.0, 1.0), (1.2, 0.0)])
        self.assertAlmostEqual(score, 1.0 / 2.2, places=4)

    def test_first_observation_smoothed(self):
        value = update_mastery(None, 1.0, 1.0)
        self.assertAlmostEqual(value, 0.75, places=4)

    def test_incremental_update(self):
        value = update_mastery(0.5, 1.0, 1.0, alpha=0.3)
        self.assertAlmostEqual(value, 0.65, places=4)

    def test_weakness_priority(self):
        self.assertAlmostEqual(weakness_priority(0.4, 1.2), 0.72, places=4)

    def test_bfs_returns_deepest_root_cause(self):
        mastery = {"A": 0.4, "B": 0.5, "C": 0.3}
        prerequisites = {"A": ["B"], "B": ["C"], "C": []}
        found = bfs_root_causes("A", mastery, prerequisites)
        self.assertEqual([item["code"] for item in found], ["C", "B"])
        self.assertEqual(found[0]["depth"], 2)

    def test_bfs_handles_cycle(self):
        mastery = {"A": 0.4, "B": 0.5}
        prerequisites = {"A": ["B"], "B": ["A"]}
        found = bfs_root_causes("A", mastery, prerequisites)
        self.assertEqual([item["code"] for item in found], ["B"])


if __name__ == "__main__":
    unittest.main()
