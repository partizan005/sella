import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "ci1_scope.py"


class CI1ScopeContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ci1_scope", MODULE_PATH)
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def assert_scope(self, paths, *, backend, frontend):
        self.assertEqual(
            self.module.classify_paths(paths),
            {"backend": backend, "frontend": frontend},
        )

    def test_docs_only_is_core_only(self):
        self.assert_scope(["README.md", "docs/notes.md"], backend=False, frontend=False)

    def test_frontend_scope(self):
        self.assert_scope(
            ["webapp/js/marketplace-app.js", "package-lock.json"],
            backend=False,
            frontend=True,
        )

    def test_backend_scope(self):
        self.assert_scope(
            ["bot/fastapi_server.py", "tests/backend/test_fastapi_foundation.py"],
            backend=True,
            frontend=False,
        )

    def test_sql_and_requirements_are_backend(self):
        self.assert_scope(
            ["sql/20260902_stage_product_color_media.sql", "requirements-dev.txt"],
            backend=True,
            frontend=False,
        )

    def test_ui_contract_scripts_are_frontend(self):
        self.assert_scope(
            ["scripts/ui7_tap_feedback_integrity_contract.js", "scripts/stage_ui8_buyer_notification_preference_regression_check.py"],
            backend=False,
            frontend=True,
        )

    def test_security_and_payment_scripts_are_backend(self):
        self.assert_scope(
            ["scripts/stage17_3_permanent_security_gate_regression_check.py", "scripts/stage_p3_3_platega_callback_entitlement_regression_check.py"],
            backend=True,
            frontend=False,
        )

    def test_workflow_change_self_tests_both_heavy_phases(self):
        self.assert_scope(
            [".github/workflows/dz-regression.yml"],
            backend=True,
            frontend=True,
        )

    def test_mixed_scope(self):
        self.assert_scope(
            ["webapp/index.html", "bot/api_server.py"],
            backend=True,
            frontend=True,
        )


if __name__ == "__main__":
    unittest.main()
