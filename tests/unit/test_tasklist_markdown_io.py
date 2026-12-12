import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "addon" / "globalPlugins" / "TaskList" / "markdownIO.py"
SPEC = importlib.util.spec_from_file_location("tasklist_markdown_io", MODULE_PATH)
markdownIO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(markdownIO)


class TestTaskListMarkdownIO(unittest.TestCase):
	def test_extracts_links_in_source_order_and_normalizes_www_urls(self):
		task = {
			"text": "Veja [documentação](https://example.com/docs) e https://example.com/other.",
			"notes": "Referência: www.example.org/guide",
		}

		self.assertEqual(
			markdownIO.extractTaskLinks(task),
			[
				{
					"url": "https://example.com/docs",
					"label": "documentação",
					"source": "Título",
				},
				{
					"url": "https://example.com/other",
					"label": "",
					"source": "Título",
				},
				{
					"url": "https://www.example.org/guide",
					"label": "",
					"source": "Notas",
				},
			],
		)

	def test_deduplicates_normalized_urls_and_preserves_balanced_parentheses(self):
		task = {
			"text": "https://example.com/a_(b).",
			"notes": "[mesmo link](https://example.com/a_(b)) https://example.com/a_(b))",
		}

		self.assertEqual(
			markdownIO.extractTaskLinks(task),
			[{"url": "https://example.com/a_(b)", "label": "", "source": "Título"}],
		)

	def test_extracts_markdown_and_direct_links_from_notes(self):
		task = {"notes": "[Portal](http://example.com) e https://example.net."}

		self.assertEqual(
			markdownIO.extractTaskLinks(task),
			[
				{"url": "http://example.com", "label": "Portal", "source": "Notas"},
				{"url": "https://example.net", "label": "", "source": "Notas"},
			],
		)

	def test_formatting_uses_markdown_for_tasks_lists_and_all_lists(self):
		pendingList = {
			"name": "Principal",
			"tasks": [
				markdownIO.makeTask("Tarefa 1", priority=3, notes="nota da tarefa"),
				markdownIO.makeTask("Tarefa 2"),
			],
		}
		completedList = {
			"name": "Concluídas",
			"tasks": [markdownIO.makeTask("Tarefa concluída", completed=True)],
		}
		expected = (
			"# Principal\n\n"
			"- [ ] Tarefa 1 [Alta]\n"
			"> nota da tarefa\n"
			"- [ ] Tarefa 2\n\n"
			"# Concluídas\n\n"
			"- [x] Tarefa concluída"
		)

		self.assertEqual(
			markdownIO.formatTaskToMarkdown(pendingList["tasks"][0]),
			"- [ ] Tarefa 1 [Alta]\n> nota da tarefa",
		)
		self.assertEqual(markdownIO.formatListToMarkdown(pendingList), expected.split("\n\n# Concluídas")[0])
		self.assertEqual(markdownIO.formatAllListsToMarkdown([pendingList, completedList]), expected)

	def test_parser_reads_headers_status_priority_and_multiple_note_lines(self):
		parsed = markdownIO.parseMarkdown(
			"# principal\n\n- [ ] Tarefa [mÉDIA]\n> primeira nota\n> segunda nota\n"
			"- [X] Concluída [Baixa]\n\n# Concluidas\n- [x] Outra",
		)

		self.assertEqual([item["name"] for item in parsed], ["principal", "Concluidas"])
		self.assertEqual(parsed[0]["tasks"][0]["priority"], 2)
		self.assertEqual(parsed[0]["tasks"][0]["notes"], "primeira nota\nsegunda nota")
		self.assertFalse(parsed[0]["tasks"][0]["completed"])
		self.assertTrue(parsed[0]["tasks"][1]["completed"])
		self.assertEqual(parsed[0]["tasks"][1]["priority"], 1)
		self.assertTrue(parsed[1]["tasks"][0]["completed"])

	def test_parser_accepts_isolated_tasks_and_plain_text_fallback(self):
		parsed = markdownIO.parseMarkdown("- [ ] Item [ALTA]\n> detalhe\n- [x] Feita\nTexto simples")

		self.assertEqual(
			[(task["text"], task["priority"], task["completed"]) for task in parsed],
			[("Item", 3, False), ("Feita", 0, True), ("Texto simples", 0, False)],
		)
		self.assertEqual(parsed[0]["notes"], "detalhe")

	def test_parser_preserves_empty_lines_in_quoted_notes(self):
		parsed = markdownIO.parseMarkdown("- [ ] Item\n> primeira\n> \n> terceira")

		self.assertEqual(parsed[0]["notes"], "primeira\n\nterceira")
		self.assertEqual(
			markdownIO.formatTaskToMarkdown(parsed[0]),
			"- [ ] Item\n> primeira\n> \n> terceira",
		)

	def test_make_task_includes_optional_recurrence_fields(self):
		task = markdownIO.makeTask("Tarefa", recurrence_source_id=123)

		self.assertIsNone(task["recurrence"])
		self.assertEqual(task["recurrence_source_id"], "123")


if __name__ == "__main__":
	unittest.main()
