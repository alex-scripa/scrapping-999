"""Self-contained installer tests; no dependencies beyond stdlib."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
import tomllib

FILE = Path(__file__).resolve().parents[1]/'scripts'/'install_agents.py'
spec=importlib.util.spec_from_file_location('codex_install_agents',FILE)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
KIT=FILE.parents[1]


class AgentInstallerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.repo=Path(self.tmp.name)
        (self.repo/'.git').mkdir()
    def tearDown(self):self.tmp.cleanup()
    def test_agent_toml_is_valid(self):
        for p in (KIT/'agents').glob('*.toml'):
            a=tomllib.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(a['name'],p.stem)
            self.assertTrue(a['developer_instructions'])
    def test_dry_run_does_not_write(self):
        self.assertEqual(module.install(self.repo,KIT,False),0)
        self.assertFalse((self.repo/'.codex').exists())
    def test_apply_idempotent(self):
        self.assertEqual(module.install(self.repo,KIT,True),0)
        self.assertEqual(module.install(self.repo,KIT,True),0)
        self.assertEqual(len(list((self.repo/'.codex'/'agents').glob('*.toml'))),len(list((KIT/'agents').glob('*.toml'))))
    def test_atomic_on_conflict(self):
        d=self.repo/'.codex'/'agents';d.mkdir(parents=True)
        (d/'governance_assessor.toml').write_text('custom',encoding='utf-8')
        self.assertEqual(module.install(self.repo,KIT,True),1)
        self.assertEqual(len(list(d.glob('*.toml'))),1)
        self.assertEqual((d/'governance_assessor.toml').read_text(),'custom')
    def test_existing_config_is_preserved(self):
        p=self.repo/'.codex'/'config.toml';p.parent.mkdir(parents=True)
        p.write_text('[mcp_servers.custom]\nurl="https://example.org"\n',encoding='utf-8')
        self.assertEqual(module.install(self.repo,KIT,True),0)
        self.assertIn('example.org',p.read_text())


if __name__=='__main__':unittest.main()
