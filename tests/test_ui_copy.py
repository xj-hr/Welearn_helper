import re
import unittest
from pathlib import Path

from tests.qt_support import HAS_QT, ensure_app

ROOT = Path(__file__).resolve().parents[1]

if HAS_QT:
    from app.pages.settings_page import APP_VERSION as UI_VERSION
    from core import cli
    from core.events import SummaryEvent
    from core.version import APP_VERSION


@unittest.skipUnless(HAS_QT, "PySide6 未安装")
class UiCopyAndVersionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def test_no_hardcoded_hex_colors_outside_theme(self):
        offenders = []
        for path in (ROOT / "ui" / "app").rglob("*.py"):
            if path.name == "theme.py":
                continue
            text = path.read_text(encoding="utf-8")
            matches = re.findall(r"#[0-9A-Fa-f]{6}\b", text)
            if matches:
                offenders.append((str(path.relative_to(ROOT)), matches))
        self.assertEqual(offenders, [])

    def test_stale_copy_removed_from_ui_and_cli(self):
        files = list((ROOT / "ui" / "app").rglob("*.py")) + [
            ROOT / "main.py",
            ROOT / "core" / "cli.py",
            ROOT / "welearn_time.py",
            ROOT / "welearn_accuracy.py",
        ]
        forbidden = ("骨架阶段", "本地适配进程", "YZBRH", "Press any key to exit", "0.4dev", "0.3.0")
        for path in files:
            text = path.read_text(encoding="utf-8")
            for phrase in forbidden:
                with self.subTest(path=str(path.relative_to(ROOT)), phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_version_single_source_and_cli_banner(self):
        self.assertEqual(UI_VERSION, APP_VERSION)
        self.assertEqual(cli.APP_VERSION, APP_VERSION)
        out = []
        cli._print_errors(out.append, SummaryEvent())
        self.assertIn("Version : %s" % APP_VERSION, "\n".join(out))
        main_text = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn("from core.version import APP_VERSION", main_text)

    def test_cli_shell_prompts_return_to_menu(self):
        for name in ("welearn_time.py", "welearn_accuracy.py"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("按任意键返回主菜单", text)


if __name__ == "__main__":
    unittest.main()
