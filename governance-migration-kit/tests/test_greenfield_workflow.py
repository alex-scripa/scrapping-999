"""Greenfield kit structural checks; no external credentials required."""
from pathlib import Path
import unittest
import tomllib

KIT = Path(__file__).resolve().parents[1]

class GreenfieldWorkflowTests(unittest.TestCase):
    def test_goal_is_first_gate(self):
        flow=(KIT/'GREENFIELD_WORKFLOW.md').read_text(encoding='utf-8')
        self.assertIn('`01_GOALS_WRITER.md`', flow)
        self.assertIn('owner approval', flow)
        self.assertIn('`03_PLAN_WRITER.md`', flow)
        self.assertLess(flow.index('`01_GOALS_WRITER.md`'), flow.index('`03_PLAN_WRITER.md`'))
    def test_new_project_prompts_are_present(self):
        for step in range(1,9):
            matches=list((KIT/'prompts/GREENFIELD').glob(f'{step:02d}_*.md'))
            self.assertEqual(len(matches),1,step)
            self.assertGreater(matches[0].stat().st_size,200)
    def test_new_agents_valid(self):
        for name in ('project_planner','planning_reviewer','project_bootstrapper','milestone_executor'):
            path=KIT/'agents'/f'{name}.toml'
            values=tomllib.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(name, values['name'])
            self.assertTrue(values['developer_instructions'].strip())
    def test_approval_not_fabricated(self):
        self.assertIn('No actual user approval', (KIT/'templates/docs/approvals/approval-template.md').read_text(encoding='utf-8'))
        self.assertFalse((KIT/'templates/docs/approvals/goal-approval.md').exists())
        self.assertFalse((KIT/'templates/docs/approvals/plan-approval.md').exists())
    def test_existing_brownfield_prompts_preserved(self):
        for step in range(1,7):
            self.assertEqual(len(list((KIT/'prompts/SESSIONS').glob(f'{step:02d}_*.md'))),1)
    def test_goal_discovery_skill(self):
        text=(KIT/'skills/project-goal-discovery/SKILL.md').read_text(encoding='utf-8')
        self.assertIn('name: project-goal-discovery',text)

if __name__=='__main__': unittest.main()
