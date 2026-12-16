import random
import unittest

from core.config import RangeParam, TaskConfig, TaskMode


def make_config(**overrides):
    values = {
        "username": "u123",
        "password": "p123",
        "mode": TaskMode.TIME,
        "course_id": "295",
        "unit_index": 1,
    }
    values.update(overrides)
    return TaskConfig(**values)


class TaskConfigTest(unittest.TestCase):
    def test_valid_config(self):
        self.assertEqual(make_config().validate(), [])

    def test_empty_username_and_password(self):
        errors = make_config(username="  ", password="").validate()
        self.assertIn("请输入用户名", errors)
        self.assertIn("请输入密码", errors)

    def test_length_limits(self):
        self.assertIn("用户名不超过 64 个字符", make_config(username="a" * 65).validate())
        self.assertIn("密码不超过 128 个字符", make_config(password="b" * 129).validate())

    def test_missing_course(self):
        self.assertIn("未选择课程", make_config(course_id=" ").validate())

    def test_negative_unit(self):
        self.assertIn("单元序号非法", make_config(unit_index=-1).validate())

    def test_accuracy_bounds(self):
        self.assertEqual(make_config(accuracy=RangeParam(fixed=0)).validate(), [])
        self.assertEqual(make_config(accuracy=RangeParam(fixed=100)).validate(), [])
        self.assertTrue(make_config(accuracy=RangeParam(fixed=101)).validate())

    def test_duration_bounds(self):
        self.assertEqual(make_config(duration=RangeParam(fixed=1)).validate(), [])
        self.assertEqual(make_config(duration=RangeParam(fixed=86400)).validate(), [])
        self.assertTrue(make_config(duration=RangeParam(fixed=0)).validate())

    def test_random_range_order(self):
        errors = make_config(
            duration=RangeParam(mode="random", minimum=30, maximum=10)
        ).validate()
        self.assertIn("时长下限不能大于上限", errors)

    def test_sample(self):
        rng = random.Random(7)
        self.assertEqual(RangeParam(mode="fixed", fixed=42).sample(rng), 42)
        param = RangeParam(mode="random", fixed=50, minimum=95, maximum=100)
        values = [param.sample(rng) for _ in range(20)]
        self.assertTrue(all(95 <= value <= 100 for value in values))
        self.assertGreater(len(set(values)), 1)


if __name__ == "__main__":
    unittest.main()
