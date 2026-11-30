"""Flask API 端到端测试（使用测试客户端，无需起服务）。"""

import unittest

from app import create_app


def empty_tieup():
    return [[0] * 4 for _ in range(4)]


class TestApi(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()

    def post(self, payload):
        return self.client.post("/api/solve", json=payload)

    def test_index_renders(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("配绳".encode(), resp.data)

    def test_index_uses_ordered_submission_queue(self):
        # 前端必须按点击顺序核对提交；旧的“全局请求序号直接丢弃”方式
        # 会让先点的提交结果被后点的请求挤掉。
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("processQueue", html)
        self.assertIn("核对中", html)
        self.assertNotIn("requestSeq", html)
        self.assertNotIn("isStale", html)

    def test_index_keeps_apply_buttons_enabled_while_pending(self):
        # 等待求解时仍可继续提交：应用/取消按钮不得按在途请求数禁用。
        html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn('btn.disabled = pendingCount', html)
        self.assertNotIn('drop.disabled = pendingCount', html)

    def test_valid_request_two_treadle_combo(self):
        current = [
            [1, 0, 0, 0],
            [0, 1, 0, 0],
            [0, 0, 0, 0],
            [0, 0, 0, 0],
        ]
        resp = self.post({"tieup": current, "picks": [[1, 2]], "specs": []})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["result"]["feasible"])
        self.assertEqual(data["result"]["cost"], 0)
        self.assertEqual(data["result"]["treadling"], [[1, 2]])

    def test_spec_conflict_returns_feasible_false_not_400(self):
        # 输入格式合法但物理上无解：200 + feasible=false（语义上的“无解”）
        current = empty_tieup()
        resp = self.post({
            "tieup": current,
            "picks": [[1], [1, 2]],
            "specs": [
                {"pick": 1, "treadles": [1]},
                {"pick": 2, "treadles": [1]},
            ],
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertFalse(data["result"]["feasible"])

    def test_bad_tieup_shape_400(self):
        resp = self.post({"tieup": [[0] * 3] * 4, "picks": [[1]]})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("tieup", resp.get_json()["errors"][0])

    def test_empty_picks_400(self):
        resp = self.post({"tieup": empty_tieup(), "picks": []})
        self.assertEqual(resp.status_code, 400)

    def test_too_many_picks_400(self):
        resp = self.post({"tieup": empty_tieup(), "picks": [[1]] * 17})
        self.assertEqual(resp.status_code, 400)

    def test_pick_with_all_four_shafts_400(self):
        resp = self.post({"tieup": empty_tieup(), "picks": [[1, 2, 3, 4]]})
        self.assertEqual(resp.status_code, 400)

    def test_boolean_in_picks_400(self):
        # Python 的 bool 是 int 子类，必须显式挡掉，防止 true/false 混入编号
        resp = self.post({"tieup": empty_tieup(), "picks": [[True, 2]]})
        self.assertEqual(resp.status_code, 400)

    def test_boolean_in_spec_400(self):
        resp = self.post({
            "tieup": empty_tieup(),
            "picks": [[1]],
            "specs": [{"pick": 1, "treadles": [True]}],
        })
        self.assertEqual(resp.status_code, 400)

    def test_three_treadles_spec_400(self):
        resp = self.post({
            "tieup": empty_tieup(),
            "picks": [[1]],
            "specs": [{"pick": 1, "treadles": [1, 2, 3]}],
        })
        self.assertEqual(resp.status_code, 400)

    def test_duplicate_pick_spec_400(self):
        resp = self.post({
            "tieup": empty_tieup(),
            "picks": [[1], [2]],
            "specs": [
                {"pick": 1, "treadles": [1]},
                {"pick": 1, "treadles": [2]},
            ],
        })
        self.assertEqual(resp.status_code, 400)

    def test_spec_pick_out_of_range_400(self):
        resp = self.post({
            "tieup": empty_tieup(),
            "picks": [[1]],
            "specs": [{"pick": 2, "treadles": [1]}],
        })
        self.assertEqual(resp.status_code, 400)

    def test_non_json_body_400(self):
        resp = self.client.post("/api/solve", data="not json")
        self.assertEqual(resp.status_code, 400)

    def test_specs_optional(self):
        resp = self.post({"tieup": empty_tieup(), "picks": [[1, 2, 3]]})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["result"]["feasible"])


if __name__ == "__main__":
    unittest.main()
