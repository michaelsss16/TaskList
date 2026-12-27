import unittest

from tests.unit.test_tasklist_creation import load_plugin_source


class TestTaskListClipboard(unittest.TestCase):
	def test_quick_add_has_no_paste_button(self):
		source = load_plugin_source()
		quick_add = source.split("class QuickAddTaskDialog(wx.Dialog):", 1)[1].split(
			"class TaskListDialog(wx.Dialog):",
			1,
		)[0]
		self.assertNotIn("self.pasteButton", quick_add)
		self.assertNotIn("Colar da área de transferência", quick_add)

	def test_ctrl_v_on_title_routes_to_existing_clipboard_handler(self):
		source = load_plugin_source()
		self.assertIn("keyCode == ord(\"V\")", source)
		self.assertIn("modifiers == wx.MOD_CONTROL", source)
		self.assertIn("self.onPasteFromClipboard(event)", source)
		self.assertIn("def onPasteFromClipboard(self, event):", source)
		self.assertIn("api.getClipData()", source)

	def test_failed_link_fetch_restores_the_original_title(self):
		source = load_plugin_source()
		self.assertIn("originalTitle = self.taskTextCtrl.GetValue()", source)
		self.assertIn("args=(url, originalTitle)", source)
		self.assertIn("def _fetchPageTitleAsync(self, url, originalTitle):", source)
		self.assertIn("def _updateFetchedPageTitle(self, url, pageTitle, originalTitle):", source)
		self.assertIn(
			'if not pageTitle:\n\t\t\tif self.taskTextCtrl.GetValue() == url:\n\t\t\t\tself.taskTextCtrl.SetValue(originalTitle)',
			source,
		)
