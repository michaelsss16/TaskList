import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class TestTaskListIdentity(unittest.TestCase):
	def test_plugin_identity_and_window_are_tasklist(self):
		source = (ROOT / "addon" / "globalPlugins" / "TaskList" / "__init__.py").read_text(encoding="utf-8")
		self.assertIn('scriptCategory = "TaskList"', source)
		self.assertIn('title="TaskList"', source)
		self.assertIn('gesture="kb:NVDA+j"', source)
		self.assertIn('gesture="kb:NVDA+shift+j"', source)
		self.assertIn('gesture="kb:NVDA+alt+j"', source)
		self.assertNotIn('gesture="kb:NVDA+alt+shift+j"', source)
		self.assertNotIn("def script_contextualAddTask", source)
		self.assertIn("from .contextCapture import captureActiveContext", source)
		self.assertNotIn("def _captureActiveContext(self):", source)
		self.assertIn("class QuickAddTaskDialog(wx.Dialog):", source)
		self.assertIn("def _openQuickAddDialog(self, context=None):", source)
		self.assertIn(
			"• NVDA + Alt + J: Criar nova tarefa na Principal (se houver texto selecionado, captura também o link e a janela ativa)",
			source,
		)
		context_source = (ROOT / "addon" / "globalPlugins" / "TaskList" / "contextCapture.py").read_text(
			encoding="utf-8",
		)
		self.assertIn("def captureActiveContext(taskListDialogClass):", context_source)
		self.assertIn("textInfos.POSITION_SELECTION", context_source)

	def test_global_shortcuts_are_inverted(self):
		source = (ROOT / "addon" / "globalPlugins" / "TaskList" / "__init__.py").read_text(encoding="utf-8")
		open_task_list = source.split("def script_openTaskList(self, gesture):", 1)[0][-250:]
		read_recent = source.split("def script_readRecentTasks(self, gesture):", 1)[0][-250:]
		self.assertIn('gesture="kb:NVDA+j"', open_task_list)
		self.assertIn('gesture="kb:NVDA+shift+j"', read_recent)
		self.assertIn("• NVDA + J: Abrir o TaskList", source)
		self.assertIn("• NVDA + Shift + J: Ouvir tarefas mais recentes da Principal", source)

	def test_window_does_not_display_automatic_shortcut_tip(self):
		source = (ROOT / "addon" / "globalPlugins" / "TaskList" / "__init__.py").read_text(encoding="utf-8")
		self.assertNotIn("Ctrl+1..9: Abas", source)
		self.assertNotIn("Ctrl+N: Nova", source)

	def test_build_metadata_matches_tasklist(self):
		build_vars = (ROOT / "buildVars.py").read_text(encoding="utf-8")
		self.assertIn('addon_name="TaskList"', build_vars)
		self.assertIn('addon_version="1.5.1"', build_vars)
		self.assertIn("addon/globalPlugins/TaskList/*.py", build_vars)
		self.assertNotIn("addon/globalPlugins/ClipBoardEditor", build_vars)
