"""codeteam v2 unit tests: Team's role templates, and that Team.render_roles adds no rule to an owner's role."""
import unittest
from pathlib import Path



class RoleRewriteTests(unittest.TestCase):
    """The role templates must carry no v1 watcher instruction (mail is delivered as [codeteam] prompts)."""

    def templates(self):
        roles = Path(__file__).resolve().parent.parent.parent / "roles"
        out = {}
        for f in sorted(roles.rglob("*.md")):
            text = f.read_text()
            for k, v in {"{{watch}}": "/x/codeteam2 watch /m.toml", "{{launch}}": "/x/codeteam2 launch /m.toml",
                         "{{lane}}": "alpha", "{{name}}": "Kong"}.items():
                text = text.replace(k, v)
            out[f.relative_to(roles).as_posix()] = text
        return out

    def test_templates_are_v2_native(self):
        """Since 2026-11-01 the templates say how mail arrives on v2 themselves; nothing is left for a rewrite."""
        from codeteam2.team import Team
        self.assertEqual(Team.REWRITES, [])
        for name, text in self.templates().items():
            self.assertIn("[codeteam]", text, name)

    def test_no_watcher_instruction_left(self):
        from codeteam2.team import Team
        for name, text in self.templates().items():
            new = Team.rewrite_role(text)
            for line in new.splitlines():
                if "codeteam watch` processes" in line:
                    continue            # the orchestrator's note on other teams' processes, not an instruction
                self.assertNotRegex(line, r"watch\b.*--now|[Rr]e-arm|start your watch|Your watch", f"{name}: {line[:120]}")


def test_render_roles_preserves_owner_role(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from codeteam2.team import Team
    from codeteam2.team.team_render_roles import v1

    team = Team.__new__(Team)
    team.t = SimpleNamespace(home=tmp_path)
    team.product = "codeteam-jj"
    team.team_json = lambda: {}
    monkeypatch.setattr(v1, "render_roles", lambda *_: None)
    roles = tmp_path / "roles"
    roles.mkdir()
    role = roles / "x.md"
    text = "# Owner role\n\nOwner process rules.\n"
    role.write_text(text)

    team.render_roles()

    assert role.read_text() == text
