"""Offline regression tests for project ID/status accounting; no product startup."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "update_progress_artifacts.py"
spec = importlib.util.spec_from_file_location("project_progress", SCRIPT)
progress = importlib.util.module_from_spec(spec)
spec.loader.exec_module(progress)


class InventoryTests(unittest.TestCase):
    def fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "docs").mkdir()
        ids = ["REQ-001", "NFR-004", "OWN-023", "TECH-01"]
        (root / "requirements.md").write_text(
            "\n".join("### " + ident + " — fixture" for ident in ids), encoding="utf-8")
        (root / "CHANGELOG.md").write_text("# Changelog\n\n## Unreleased\n", encoding="utf-8")
        text = "## Сводная таблица\n\n| ID | Item | Status | Gap | Evidence |\n|---|---|---|---|---|\n"
        text += "".join("| " + ident + " | fixture | Неподтверждено | missing run | — |\n" for ident in ids)
        text += "\n## Полный список требований\n\n"
        text += "".join("### " + ident + " — fixture\n**Статус:** Неподтверждено\n\n" for ident in ids)
        text += "## Риски / блокеры\nkeep this section\n"
        (root / "docs" / "acceptance.md").write_text(text, encoding="utf-8")
        return root

    def mutate(self, root, transform):
        path = root / "docs" / "acceptance.md"
        path.write_text(transform(path.read_text(encoding="utf-8")), encoding="utf-8")

    def test_all_namespaces_roundtrip_idempotent(self):
        root = self.fixture()
        self.assertTrue(progress.check(root, False)[0])
        self.assertEqual(progress.check(root, True)[0], [])
        original = (root / "docs" / "acceptance.md").read_bytes()
        self.assertEqual(progress.check(root, False)[0], [])
        self.assertEqual(progress.check(root, True)[0], [])
        self.assertEqual(original, (root / "docs" / "acceptance.md").read_bytes())
        text = original.decode("utf-8")
        self.assertIn("Всего: 4", text)
        self.assertIn("не вычисляется", text)
        self.assertIn("keep this section", text)

    def test_missing_owner_is_not_silently_ignored(self):
        root = self.fixture()
        self.mutate(root, lambda t: t.replace("### OWN-023 — fixture", "### ignored — fixture"))
        self.assertTrue(any("OWN-023" in e for e in progress.check(root, True)[0]))

    def test_tech_table_detail_disagreement(self):
        root = self.fixture()
        self.mutate(root, lambda t: t.replace("| TECH-01 | fixture | Неподтверждено", "| TECH-01 | fixture | Частично"))
        self.assertTrue(any("TECH-01" in e and "disagrees" in e for e in progress.check(root, True)[0]))

    def test_duplicate_requirement_rejected(self):
        root = self.fixture()
        with (root / "requirements.md").open("a", encoding="utf-8") as f:
            f.write("\n### OWN-023 — duplicate\n")
        self.assertTrue(any("duplicate requirement" in e for e in progress.check(root, True)[0]))

    def test_duplicate_detail_rejected(self):
        root = self.fixture()
        self.mutate(root, lambda t: t.replace("## Риски / блокеры", "### TECH-01 — duplicate\n**Статус:** Неподтверждено\n\n## Риски / блокеры"))
        self.assertTrue(any("duplicate acceptance detail" in e for e in progress.check(root, True)[0]))

    def test_duplicate_table_rejected(self):
        root = self.fixture()
        self.mutate(root, lambda t: t.replace("## Полный список требований", "| OWN-023 | duplicate | Неподтверждено | — | — |\n\n## Полный список требований"))
        self.assertTrue(any("duplicate acceptance table" in e for e in progress.check(root, True)[0]))

    def test_unknown_status_does_not_write(self):
        root = self.fixture()
        self.mutate(root, lambda t: t.replace("**Статус:** Неподтверждено", "**Статус:** PASS", 1))
        path = root / "docs" / "acceptance.md"
        original = path.read_bytes()
        self.assertTrue(progress.check(root, True)[0])
        self.assertEqual(original, path.read_bytes())

    def test_completed_without_evidence_rejected(self):
        root = self.fixture()
        self.mutate(root, lambda t: t.replace("Неподтверждено", "Выполнено"))
        self.assertTrue(any("completed without" in e for e in progress.check(root, True)[0]))

    def test_extra_tech_rejected(self):
        root = self.fixture()
        self.mutate(root, lambda t: t.replace("## Риски / блокеры", "### TECH-99 — unknown\n**Статус:** Неподтверждено\n\n## Риски / блокеры"))
        self.assertTrue(any("TECH-99" in e for e in progress.check(root, True)[0]))

    def test_op_decisions_not_requirement_denominator(self):
        root = self.fixture()
        with (root / "requirements.md").open("a", encoding="utf-8") as f:
            f.write("\n### OP-01 — unresolved decision\n")
        self.assertEqual(progress.check(root, True)[0], [])
        self.assertIn("Всего: 4", (root / "docs" / "acceptance.md").read_text(encoding="utf-8"))

    def test_docs_preferred_and_legacy_supported(self):
        root = self.fixture()
        (root / "acceptance.md").write_text("legacy stale", encoding="utf-8")
        self.assertEqual(progress.check(root, True)[0], [])
        (root / "acceptance.md").unlink()
        (root / "docs" / "acceptance.md").rename(root / "acceptance.md")
        self.assertEqual(progress.check(root, False)[0], [])


if __name__ == "__main__":
    unittest.main()
