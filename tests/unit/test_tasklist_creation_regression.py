import unittest

from tests.unit.test_tasklist_creation import load_plugin_source


class TestTaskListCreationRegression(unittest.TestCase):
	def test_main_window_creation_reuses_description_dialog_and_preserves_task_fields(self):
		source = load_plugin_source()
		add_task = source.split("\tdef addTask(self, curIdx, currentIndex):", 1)[1].split(
			"\tdef editTask(self, curIdx, index):",
			1,
		)[0]
		self.assertIn('QuickAddTaskDialog(self, dialogTitle="Nova Tarefa", okLabel="OK")', add_task)
		self.assertIn('newTask["notes"] = notesText', add_task)
		self.assertIn("tasks.insert(insertPos, newTask)", add_task)
		self.assertIn("self.scheduleSave()", add_task)
		self.assertIn("lb.SetFocus()", add_task)

	def test_quick_add_completion_and_cancellation_are_preserved(self):
		source = load_plugin_source()
		self.assertIn("def onTaskTextEnter(self, event):", source)
		self.assertIn("self.EndModal(wx.ID_OK)", source)
		self.assertIn("def _openQuickAddDialog(self, context=None):", source)
		self.assertIn("if dlg.ShowModal() != wx.ID_OK:", source)
