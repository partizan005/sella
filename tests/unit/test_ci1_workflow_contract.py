import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "ci1_workflow_contract.py"


class CI1WorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ci1_workflow_contract", MODULE_PATH)
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def test_manual_trigger_is_recognized(self):
        text = "name: X\non:\n  workflow_dispatch:\n"
        self.assertEqual(self.module.automatic_triggers(text), {"workflow_dispatch"})

    def test_push_and_pull_request_are_recognized(self):
        text = "name: X\non:\n  push:\n    branches: [main]\n  pull_request:\n    branches: [main]\n"
        self.assertEqual(self.module.automatic_triggers(text), {"push", "pull_request"})

    def test_canonical_rejects_missing_manual_trigger(self):
        text = """name: DZ CI Required
on:
  pull_request:
    branches: [main]
jobs:
  required:
    name: DZ CI Required
    runs-on: ubuntu-latest
"""
        failures = self.module.validate_canonical(text)
        self.assertTrue(any("workflow_dispatch" in item for item in failures))

    def test_canonical_rejects_push(self):
        text = """name: DZ CI Required
on:
  push:
  pull_request:
    branches: [main]
  workflow_dispatch:
jobs:
  required:
    name: DZ CI Required
    runs-on: ubuntu-latest
"""
        failures = self.module.validate_canonical(text)
        self.assertTrue(any("push" in item for item in failures))

    def test_canonical_rejects_duplicate_browser_install(self):
        text = """name: DZ CI Required
on:
  pull_request:
    branches: [main]
  workflow_dispatch:
concurrency:
  cancel-in-progress: true
jobs:
  required:
    name: DZ CI Required
    runs-on: ubuntu-latest
    steps:
      - id: scope
        run: python scripts/ci1_scope.py changed.txt
      - if: steps.scope.outputs.backend == 'true'
        run: echo backend
      - if: steps.scope.outputs.frontend == 'true'
        run: npx playwright install --with-deps chromium webkit
      - if: steps.scope.outputs.frontend == 'true'
        run: npx playwright install --with-deps chromium webkit
      - run: echo chromium-mobile webkit-iphone
      - run: python scripts/ci1_workflow_contract.py
"""
        failures = self.module.validate_canonical(text)
        self.assertTrue(any("browser install" in item.lower() for item in failures))

    def test_historical_rejects_automatic_triggers(self):
        text = """name: Historical
on:
  push:
  pull_request:
  workflow_dispatch:
jobs:
  test:
    runs-on: ubuntu-latest
"""
        failures = self.module.validate_historical(text)
        self.assertTrue(any("automatic" in item.lower() for item in failures))

    def test_historical_rejects_job_event_guard_that_skips_manual_execution(self):
        text = """name: Historical
on:
  workflow_dispatch:
jobs:
  browser:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
"""
        failures = self.module.validate_historical(text)
        self.assertTrue(any("manual execution" in item.lower() for item in failures))

    def test_historical_allows_step_failure_guard(self):
        text = """name: Historical
on:
  workflow_dispatch:
jobs:
  browser:
    runs-on: ubuntu-latest
    steps:
      - if: failure()
        run: echo diagnostics
"""
        self.assertEqual(self.module.validate_historical(text), [])

    def test_inventory_accepts_exact_workflow_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            workflows = root / ".github" / "workflows"
            workflows.mkdir(parents=True)
            (workflows / "dz-regression.yml").write_text("x", encoding="utf-8")
            (workflows / "old.yml").write_text("x", encoding="utf-8")
            ownership = {
                "canonical_workflow": ".github/workflows/dz-regression.yml",
                "historical_workflows": {".github/workflows/old.yml": "frontend"},
            }
            self.assertEqual(self.module.validate_inventory(root, ownership), [])


if __name__ == "__main__":
    unittest.main()
