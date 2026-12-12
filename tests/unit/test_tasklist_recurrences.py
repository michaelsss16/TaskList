import importlib.util
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "addon" / "globalPlugins" / "TaskList" / "recurrence.py"
SPEC = importlib.util.spec_from_file_location("tasklist_recurrence", MODULE_PATH)
recurrence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recurrence)


def make_recurrence(
	frequency="daily",
	interval=1,
	days_of_week=None,
	day_of_month=12,
	target_list="Principal",
	next_due="2026-12-12",
	paused=False,
):
	return {
		"id": "recurrence-1",
		"frequency": frequency,
		"interval": interval,
		"days_of_week": days_of_week or [],
		"day_of_month": day_of_month,
		"target_list": target_list,
		"next_due": next_due,
		"paused": paused,
	}


def make_task(text, **values):
	task = {
		"text": text,
		"priority": 0,
		"notes": "",
		"created_at": "12/12/2026 10:00",
		"completed_at": None,
		"origin_list": None,
		"completed": False,
		"recurrence": None,
		"recurrence_source_id": None,
	}
	task.update(values)
	return task


class TestTaskListRecurrences(unittest.TestCase):
	def test_recurring_sort_uses_pause_due_date_then_priority(self):
		tasks = [
			make_task(
				"Pausada alta", priority=3, recurrence=make_recurrence(paused=True, next_due="2026-12-01"),
			),
			make_task("Data ausente", priority=3, recurrence=make_recurrence(next_due=None)),
			make_task("Data posterior", priority=3, recurrence=make_recurrence(next_due="2026-12-14")),
			make_task("Prioridade maior", priority=3, recurrence=make_recurrence(next_due="2026-12-13")),
			make_task("Prioridade menor", priority=1, recurrence=make_recurrence(next_due="2026-12-13")),
		]

		recurrence.sortRecurringTasks(tasks)

		self.assertEqual(
			[task["text"] for task in tasks],
			[
				"Prioridade maior",
				"Prioridade menor",
				"Data posterior",
				"Data ausente",
				"Pausada alta",
			],
		)

	def test_calculate_next_due_supports_all_frequency_intervals(self):
		self.assertEqual(
			recurrence.calculateNextDue(make_recurrence(interval=3), date(2026, 12, 12)),
			date(2026, 12, 15),
		)
		self.assertEqual(
			recurrence.calculateNextDue(
				make_recurrence(frequency="weekdays"),
				date(2026, 12, 11),
			),
			date(2026, 12, 14),
		)
		self.assertEqual(
			recurrence.calculateNextDue(
				make_recurrence(frequency="weekly", interval=2, days_of_week=[0, 2]),
				date(2026, 12, 9),
			),
			date(2026, 12, 21),
		)
		self.assertEqual(
			recurrence.calculateNextDue(
				make_recurrence(frequency="weekly_single", interval=3, days_of_week=[2]),
				date(2026, 12, 9),
			),
			date(2026, 12, 30),
		)
		self.assertEqual(
			recurrence.calculateNextDue(
				make_recurrence(frequency="monthly", interval=2, day_of_month=10),
				date(2026, 12, 12),
			),
			date(2027, 2, 10),
		)

	def test_recurrence_summary_includes_interval_and_selected_days(self):
		self.assertEqual(
			recurrence.formatRecurrenceSummary(make_recurrence(interval=3)),
			"a cada 3 dias",
		)
		self.assertEqual(
			recurrence.formatRecurrenceSummary(make_recurrence(frequency="weekdays")),
			"dias úteis",
		)
		self.assertEqual(
			recurrence.formatRecurrenceSummary(
				make_recurrence(frequency="weekly", interval=2, days_of_week=[0, 2]),
			),
			"a cada 2 semanas (Seg, Qua)",
		)
		self.assertEqual(
			recurrence.formatRecurrenceSummary(
				make_recurrence(frequency="weekly_single", interval=1, days_of_week=[2]),
			),
			"a cada 1 semana (Qua)",
		)
		self.assertEqual(
			recurrence.formatRecurrenceSummary(
				make_recurrence(frequency="monthly", interval=2, day_of_month=10),
			),
			"a cada 2 meses, dia 10",
		)

	def test_processing_resorts_templates_after_advancing_next_due(self):
		laterTemplate = make_task("Later")
		laterTemplate["recurrence"] = make_recurrence(
			interval=10,
			next_due="2026-12-10",
		)
		laterTemplate["recurrence"]["id"] = "later"
		earlierTemplate = make_task("Earlier")
		earlierTemplate["recurrence"] = make_recurrence(
			next_due="2026-12-12",
		)
		earlierTemplate["recurrence"]["id"] = "earlier"
		data = {
			"lists": [
				{"name": "Principal", "tasks": []},
				{"name": "Concluídas", "tasks": []},
				{"name": "Recorrentes", "tasks": [laterTemplate, earlierTemplate]},
			],
		}

		recurrence.processRecurrences(data, date(2026, 12, 12))

		self.assertEqual(
			[task["text"] for task in data["lists"][2]["tasks"]],
			["Earlier", "Later"],
		)
		self.assertEqual(earlierTemplate["recurrence"]["next_due"], "2026-12-13")
		self.assertEqual(laterTemplate["recurrence"]["next_due"], "2026-12-20")

	def test_normalize_recurrence_fills_the_persisted_shape(self):
		rule = recurrence.normalizeRecurrence(
			{
				"id": "rule-1",
				"frequency": "weekly",
				"interval": 0,
				"days_of_week": [0, 0, 7, True, 2],
				"day_of_month": 99,
				"target_list": "Projetos",
				"next_due": "2026-12-12",
				"paused": True,
			},
		)

		self.assertEqual(
			rule,
			{
				"id": "rule-1",
				"frequency": "weekly",
				"interval": 1,
				"days_of_week": [0, 2],
				"day_of_month": 31,
				"target_list": "Projetos",
				"next_due": "2026-12-12",
				"paused": True,
			},
		)

	def test_next_due_handles_business_days_weekly_intervals_and_short_months(self):
		self.assertEqual(
			recurrence.getNextDueDate(make_recurrence(interval=3), date(2026, 12, 12)),
			date(2026, 12, 15),
		)
		self.assertEqual(
			recurrence.getNextDueDate(
				make_recurrence(frequency="weekdays"),
				date(2026, 12, 11),
			),
			date(2026, 12, 14),
		)
		self.assertEqual(
			recurrence.getNextDueDate(
				make_recurrence(frequency="weekly", interval=2, days_of_week=[0, 2]),
				date(2026, 12, 9),
			),
			date(2026, 12, 21),
		)
		self.assertEqual(
			recurrence.getNextDueDate(
				make_recurrence(frequency="monthly", day_of_month=31),
				date(2027, 1, 31),
			),
			date(2027, 2, 28),
		)

	def test_processing_skips_missed_cycles_without_duplicating_active_task(self):
		template = make_task("Modelo novo", priority=3)
		template["recurrence"] = make_recurrence(
			frequency="daily",
			next_due="2026-12-09",
		)
		active = make_task(
			"Modelo antigo",
			priority=1,
			notes="nota antiga",
			recurrence_source_id="recurrence-1",
		)
		data = {
			"lists": [
				{"name": "Principal", "tasks": [active]},
				{"name": "Concluídas", "tasks": []},
				{"name": "Recorrentes", "tasks": [template]},
			],
		}

		changed = recurrence.processRecurrences(data, date(2026, 12, 12))

		self.assertEqual(changed, {"Principal", "Recorrentes"})
		self.assertEqual(len(data["lists"][0]["tasks"]), 1)
		self.assertEqual(active["priority"], 2)
		self.assertEqual(active["text"], "Modelo novo")
		self.assertEqual(active["notes"], "")
		self.assertEqual(template["recurrence"]["next_due"], "2026-12-13")

	def test_processing_uses_principal_fallback_and_skips_paused_templates(self):
		template = make_task("Tarefa recorrente", priority=2, notes="detalhes")
		template["recurrence"] = make_recurrence(
			target_list="Lista removida",
			next_due="2026-12-12",
		)
		paused_template = make_task("Pausada")
		paused_template["recurrence"] = make_recurrence(
			next_due="2026-12-01",
			paused=True,
		)
		data = {
			"lists": [
				{"name": "Principal", "tasks": []},
				{"name": "Concluídas", "tasks": []},
				{"name": "Recorrentes", "tasks": [template, paused_template]},
			],
		}

		changed = recurrence.processRecurrences(data, date(2026, 12, 12))

		self.assertEqual(changed, {"Principal", "Recorrentes"})
		self.assertEqual(len(data["lists"][0]["tasks"]), 1)
		generated = data["lists"][0]["tasks"][0]
		self.assertEqual(generated["text"], "Tarefa recorrente")
		self.assertEqual(generated["priority"], 2)
		self.assertEqual(generated["notes"], "detalhes")
		self.assertEqual(generated["recurrence_source_id"], "recurrence-1")
		self.assertEqual(paused_template["recurrence"]["next_due"], "2026-12-01")

	def test_completed_instance_does_not_prevent_generation(self):
		template = make_task("Tarefa")
		template["recurrence"] = make_recurrence(next_due="2026-12-12")
		completed = make_task(
			"Concluída",
			priority=3,
			completed=True,
			recurrence_source_id="recurrence-1",
		)
		data = {
			"lists": [
				{"name": "Principal", "tasks": [completed]},
				{"name": "Concluídas", "tasks": []},
				{"name": "Recorrentes", "tasks": [template]},
			],
		}

		recurrence.processRecurrences(data, date(2026, 12, 12))

		self.assertEqual(len(data["lists"][0]["tasks"]), 2)
		self.assertEqual(completed["priority"], 3)
		self.assertTrue(
			any(task.get("recurrence_source_id") == "recurrence-1" for task in data["lists"][0]["tasks"]),
		)

	def test_repeated_due_cycle_caps_existing_task_priority(self):
		template = make_task("Tarefa")
		template["recurrence"] = make_recurrence(next_due="2026-12-12")
		active = make_task("Tarefa", priority=3, recurrence_source_id="recurrence-1")
		data = {
			"lists": [
				{"name": "Principal", "tasks": [active]},
				{"name": "Concluídas", "tasks": []},
				{"name": "Recorrentes", "tasks": [template]},
			],
		}

		recurrence.processRecurrences(data, date(2026, 12, 12))

		self.assertEqual(active["priority"], 3)
		self.assertEqual(len(data["lists"][0]["tasks"]), 1)


if __name__ == "__main__":
	unittest.main()
