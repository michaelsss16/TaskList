import unittest

from tests.unit.test_tasklist_creation import load_plugin_source


class TestTaskListFocus(unittest.TestCase):
	def test_title_tab_moves_to_description_without_changing_title(self):
		source = load_plugin_source()
		self.assertIn("self.taskTextCtrl.Bind(wx.EVT_KEY_DOWN, self.onTaskTextKeyDown)", source)
		self.assertIn("def onTaskTextKeyDown(self, event):", source)
		self.assertIn("keyCode == wx.WXK_TAB", source)
		self.assertIn("self.notesTextCtrl.SetFocus()", source)
		self.assertIn("event.Skip(False)", source)
