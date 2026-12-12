import calendar
from datetime import date, datetime, timedelta
import uuid


RECURRENCE_FREQUENCIES = {
	"daily",
	"weekdays",
	"weekly",
	"weekly_single",
	"monthly",
	"custom",
}
FREQUENCY_LABELS = {
	"daily": "diária",
	"weekdays": "dias úteis",
	"weekly": "dias da semana",
	"weekly_single": "semanal",
	"monthly": "mensal",
	"custom": "personalizada",
}
WEEKDAY_SHORT_NAMES = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def normalizeRecurrence(value):
	if not isinstance(value, dict):
		return None

	frequency = value.get("frequency", "daily")
	if not isinstance(frequency, str) or frequency not in RECURRENCE_FREQUENCIES:
		frequency = "daily"

	try:
		interval = max(1, int(value.get("interval", 1)))
	except (TypeError, ValueError):
		interval = 1

	days = value.get("days_of_week", [])
	if not isinstance(days, list):
		days = []
	daysOfWeek = sorted(
		{day for day in days if isinstance(day, int) and not isinstance(day, bool) and 0 <= day <= 6},
	)
	if frequency in {"weekly", "weekly_single"} and not daysOfWeek:
		daysOfWeek = [date.today().weekday()]

	try:
		dayOfMonth = max(1, min(31, int(value.get("day_of_month", 1))))
	except (TypeError, ValueError):
		dayOfMonth = 1

	nextDue = value.get("next_due")
	try:
		date.fromisoformat(nextDue)
	except (TypeError, ValueError):
		nextDue = date.today().isoformat()

	return {
		"id": str(value.get("id") or uuid.uuid4()),
		"frequency": frequency,
		"interval": interval,
		"days_of_week": daysOfWeek,
		"day_of_month": dayOfMonth,
		"target_list": str(value.get("target_list") or "Principal"),
		"next_due": nextDue,
		"paused": bool(value.get("paused", False)),
	}


def calculateNextDue(recurrence, afterDate):
	if isinstance(afterDate, str):
		afterDate = date.fromisoformat(afterDate)

	frequency = recurrence["frequency"]
	interval = max(1, int(recurrence["interval"]))

	if frequency in {"daily", "custom"}:
		return afterDate + timedelta(days=interval)

	if frequency == "weekdays":
		candidate = afterDate
		remaining = 1
		while remaining:
			candidate += timedelta(days=1)
			if candidate.weekday() < 5:
				remaining -= 1
		return candidate

	if frequency in {"weekly", "weekly_single"}:
		daysOfWeek = recurrence.get("days_of_week") or [afterDate.weekday()]
		if frequency == "weekly_single":
			daysOfWeek = daysOfWeek[:1]
		afterWeek = afterDate - timedelta(days=afterDate.weekday())
		for offset in range(1, (interval + 1) * 7 + 1):
			candidate = afterDate + timedelta(days=offset)
			candidateWeek = candidate - timedelta(days=candidate.weekday())
			weekOffset = (candidateWeek - afterWeek).days // 7
			if weekOffset % interval == 0 and candidate.weekday() in daysOfWeek:
				return candidate
		raise ValueError("A recorrência semanal não possui uma próxima data válida.")

	if frequency == "monthly":
		monthOffset = 0
		dayOfMonth = max(1, min(31, int(recurrence["day_of_month"])))
		while True:
			monthIndex = afterDate.year * 12 + afterDate.month - 1 + monthOffset
			year, month = divmod(monthIndex, 12)
			month += 1
			lastDay = calendar.monthrange(year, month)[1]
			candidate = date(year, month, min(dayOfMonth, lastDay))
			if candidate > afterDate:
				return candidate
			monthOffset += interval

	raise ValueError(f"Frequência de recorrência inválida: {frequency}")


def getNextDueDate(recurrence, afterDate):
	return calculateNextDue(recurrence, afterDate)


def sortRecurringTasks(tasks):
	originalOrder = tasks[:]

	def sortKey(task):
		rule = task.get("recurrence")
		rule = rule if isinstance(rule, dict) else {}
		nextDue = rule.get("next_due")
		try:
			nextDue = date.fromisoformat(nextDue).isoformat()
		except (TypeError, ValueError):
			nextDue = "9999-12-31"
		try:
			priority = int(task.get("priority", 0))
		except (TypeError, ValueError):
			priority = 0
		return (bool(rule.get("paused", False)), nextDue, -priority)

	tasks.sort(key=sortKey)
	return any(original is not sortedTask for original, sortedTask in zip(originalOrder, tasks))


def formatRecurrenceSummary(recurrence):
	frequency = recurrence.get("frequency")
	try:
		interval = max(1, int(recurrence.get("interval", 1)))
	except (TypeError, ValueError):
		interval = 1

	if frequency in {"daily", "custom"}:
		unit = "dia" if interval == 1 else "dias"
		return f"a cada {interval} {unit}"
	if frequency == "weekdays":
		return "dias úteis"
	if frequency in {"weekly", "weekly_single"}:
		days = recurrence.get("days_of_week") or []
		if frequency == "weekly_single":
			days = days[:1]
		dayNames = [WEEKDAY_SHORT_NAMES[day] for day in days if isinstance(day, int) and 0 <= day < 7]
		unit = "semana" if interval == 1 else "semanas"
		daySummary = f" ({', '.join(dayNames)})" if dayNames else ""
		return f"a cada {interval} {unit}{daySummary}"
	if frequency == "monthly":
		unit = "mês" if interval == 1 else "meses"
		try:
			dayOfMonth = max(1, min(31, int(recurrence.get("day_of_month", 1))))
		except (TypeError, ValueError):
			dayOfMonth = 1
		return f"a cada {interval} {unit}, dia {dayOfMonth}"
	return FREQUENCY_LABELS.get(frequency, "recorrência")


def processRecurrences(data, today=None):
	today = today or datetime.now().date()
	lists = data.get("lists", [])
	recurringList = next((item for item in lists if item.get("name") == "Recorrentes"), None)
	if recurringList is None:
		return set()

	changedLists = set()
	availableLists = [item for item in lists if item.get("name") not in {"Concluídas", "Recorrentes"}]
	principalList = next((item for item in availableLists if item.get("name") == "Principal"), None)

	for template in recurringList.get("tasks", []):
		rule = template.get("recurrence")
		if not isinstance(rule, dict) or rule.get("paused", False):
			continue

		dueDate = date.fromisoformat(rule["next_due"])
		if today < dueDate:
			continue

		recurrenceId = rule["id"]
		activeTask = next(
			(
				task
				for taskList in availableLists
				for task in taskList.get("tasks", [])
				if task.get("recurrence_source_id") == recurrenceId and not task.get("completed", False)
			),
			None,
		)

		if activeTask is None:
			targetList = next(
				(item for item in availableLists if item.get("name") == rule.get("target_list")),
				principalList,
			)
			if targetList is None:
				raise ValueError("Não foi possível gerar uma recorrência: lista Principal ausente.")
			activeTask = {
				"text": template.get("text", ""),
				"priority": template.get("priority", 0),
				"notes": template.get("notes", ""),
				"created_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
				"completed_at": None,
				"origin_list": None,
				"completed": False,
				"recurrence": None,
				"recurrence_source_id": recurrenceId,
			}
			targetList.setdefault("tasks", []).append(activeTask)
			changedLists.add(targetList["name"])
		else:
			activeTask["priority"] = min(3, activeTask.get("priority", 0) + 1)
			if activeTask.get("text") != template.get("text", ""):
				activeTask["text"] = template.get("text", "")
			if activeTask.get("notes") != template.get("notes", ""):
				activeTask["notes"] = template.get("notes", "")
			targetList = next(
				item for item in availableLists if any(task is activeTask for task in item.get("tasks", []))
			)
			changedLists.add(targetList["name"])

		targetList["tasks"].sort(key=lambda task: task.get("priority", 0), reverse=True)

		while dueDate <= today:
			dueDate = calculateNextDue(rule, dueDate)
		rule["next_due"] = dueDate.isoformat()
		changedLists.add("Recorrentes")

	if sortRecurringTasks(recurringList.get("tasks", [])):
		changedLists.add("Recorrentes")

	return changedLists
