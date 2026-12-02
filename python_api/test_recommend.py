import unittest
import recommend


class RecommendTest(unittest.TestCase):
    def test_compute_weights_strong_and_weak(self):
        power_rows = [(3001, 3002, None, None, None, None), (3003, None, 3004, None, None, None)]
        w_strong, c_strong = recommend.compute_weights((8, 3, 5, 2, 7, 4), power_rows, "strong")
        self.assertEqual(w_strong, [8.0, 0.0, 5.0, 0.0, 7.0, 0.0])
        self.assertEqual(set(c_strong), {"3001", "3003", "3004"})

        w_weak, c_weak = recommend.compute_weights((8, 3, 5, 2, 7, 4), power_rows, "weak")
        self.assertEqual(w_weak, [0.0, 8.0, 6.0, 9.0, 0.0, 7.0])
        self.assertEqual(set(c_weak), {"3002", "3004"})

    def test_rank_courses_normalizes_and_sorts(self):
        rows = [
            (3001, "人文", "課A", "A", "師A", "2", "一/1,2", "大綱", "http://a", 1, 0, 0, 0, 0, 0),
            (3003, "自然", "課B", "B", "師B", "2", "二/1,2", "大綱", "http://b", 2, 0, 1, 0, 0, 0),
        ]
        ranked = recommend.rank_courses(rows, [8.0, 0.0, 5.0, 0.0, 7.0, 0.0])
        self.assertEqual(len(ranked), 2)
        self.assertEqual(ranked[0]["class_id"], "3003")
        self.assertEqual(ranked[0]["match_score"], 100.0)
        self.assertEqual(ranked[1]["class_id"], "3001")
        self.assertEqual(ranked[1]["match_score"], 20.0)


if __name__ == "__main__":
    unittest.main()
