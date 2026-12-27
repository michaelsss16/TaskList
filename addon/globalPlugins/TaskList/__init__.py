import os
import shutil
import json
import threading
import unicodedata
import uuid
from datetime import datetime
import wx
import globalPluginHandler
from scriptHandler import script
import globalVars
import api
import gui
import ui
import logHandler
import tones
from .contextCapture import captureActiveContext
from .markdownIO import (
	PRIORITY_SUFFIXES,
	formatAllListsToMarkdown,
	formatListToMarkdown,
	formatTaskToMarkdown,
	extractTaskLinks,
	makeTask,
	parseMarkdown,
)
from .pageTitle import fetchPageTitle
from .recurrence import (
	calculateNextDue,
	formatRecurrenceSummary,
	normalizeRecurrence,
	processRecurrences,
	sortRecurringTasks,
)

# ============================================================
# CONSTANTES E CONFIGURAÇÕES
# ============================================================

DATA_FILE_NAME = "taskListData.json"
BACKUP_FILE_NAME = "taskListData.json.bak"

# ============================================================
# PERSISTÊNCIA, BACKUP E MODELAGEM DE DADOS
# ============================================================


def getDataFilePath(fileName=DATA_FILE_NAME):
	return os.path.join(globalVars.appArgs.configPath, fileName)


def normalizeTask(item):
	if isinstance(item, str):
		return makeTask(item)
	if isinstance(item, dict):
		recurrenceSourceId = item.get("recurrence_source_id")
		return {
			"text": item.get("text", ""),
			"priority": item.get("priority", 0),
			"notes": item.get("notes", ""),
			"created_at": item.get("created_at", datetime.now().strftime("%d/%m/%Y %H:%M")),
			"completed_at": item.get("completed_at", None),
			"origin_list": item.get("origin_list", None),
			"completed": item.get("completed", False),
			"recurrence": normalizeRecurrence(item.get("recurrence")),
			"recurrence_source_id": (str(recurrenceSourceId) if recurrenceSourceId is not None else None),
		}
	return makeTask(str(item))


def formatTaskDisplay(task):
	text = task.get("text", "")
	priorityTag = PRIORITY_SUFFIXES.get(task.get("priority", 0), "")
	notesTag = " [com notas]" if task.get("notes", "").strip() else ""
	links = extractTaskLinks(task)
	linksTag = f" [{len(links)} links]" if len(links) > 1 else " [link]" if links else ""
	completedAt = task.get("completed_at")
	completedTag = f" (concluído em {completedAt})" if completedAt else ""
	recurrence = task.get("recurrence")
	if recurrence:
		summary = formatRecurrenceSummary(recurrence)
		if recurrence.get("paused"):
			recurrenceTag = f" [pausada - {summary}]"
		else:
			try:
				nextDue = datetime.fromisoformat(recurrence["next_due"]).strftime("%d/%m/%Y")
			except (KeyError, TypeError, ValueError):
				nextDue = recurrence.get("next_due") or "data não definida"
			recurrenceTag = (
				f" [{summary}, próx: {nextDue} - destino: {recurrence.get('target_list', 'Principal')}]"
			)
	elif task.get("recurrence_source_id"):
		recurrenceTag = " [recorrente]"
	else:
		recurrenceTag = ""
	return f"{text}{priorityTag}{notesTag}{linksTag}{recurrenceTag}{completedTag}"


def openUrlInBrowser(url, soundEnabled=True):
	try:
		opened = wx.LaunchDefaultBrowser(url)
	except Exception:
		opened = False

	if not opened:
		try:
			os.startfile(url)
		except Exception:
			logHandler.log.error(f"Erro ao abrir link: {url}", exc_info=True)
			ui.message(f"Não foi possível abrir o link: {url}")
			return False

	ui.message(f"Abrindo link: {url}")
	playAudioFeedback("move", soundEnabled)
	return True


def sortTasksByPriority(tasks):
	"""Ordena de forma estável: Alta (3) -> Média (2) -> Baixa (1) -> Normal (0)."""
	tasks.sort(key=lambda t: t.get("priority", 0), reverse=True)


def sortTasksForList(taskList):
	tasks = taskList.get("tasks", [])
	if taskList.get("name") == "Recorrentes":
		return sortRecurringTasks(tasks)
	originalOrder = tasks[:]
	sortTasksByPriority(tasks)
	return any(original is not sortedTask for original, sortedTask in zip(originalOrder, tasks))


def getDefaultData():
	return {
		"settings": {
			"soundEnabled": True,
			"recentReadCount": 3,
		},
		"lists": [
			{"name": "Principal", "tasks": []},
			{"name": "Acompanhamento", "tasks": []},
			{"name": "Concluídas", "tasks": []},
			{"name": "Recorrentes", "tasks": []},
		],
	}


def ensureProtectedLists(data):
	names = {taskList.get("name") for taskList in data.get("lists", [])}
	changed = False
	if "Principal" not in names:
		data["lists"].insert(0, {"name": "Principal", "tasks": []})
		changed = True
	if "Concluídas" not in names:
		data["lists"].append({"name": "Concluídas", "tasks": []})
		changed = True
	if "Recorrentes" not in names:
		data["lists"].append({"name": "Recorrentes", "tasks": []})
		changed = True
	return changed


def loadData():
	path = getDataFilePath()
	if not os.path.exists(path):
		data = getDefaultData()
		processRecurrences(data)
		for taskList in data["lists"]:
			sortTasksForList(taskList)
		return data

	try:
		with open(path, "r", encoding="utf-8") as f:
			raw = json.load(f)

		data = getDefaultData()

		# Suporte a formatos legados
		if isinstance(raw, dict) and "principal" in raw:
			data["lists"] = [
				{"name": "Principal", "tasks": [normalizeTask(t) for t in raw.get("principal", [])]},
				{
					"name": "Acompanhamento",
					"tasks": [normalizeTask(t) for t in raw.get("acompanhamento", [])],
				},
				{"name": "Concluídas", "tasks": [normalizeTask(t) for t in raw.get("completas", [])]},
			]
		elif isinstance(raw, list):
			data["lists"] = [
				{
					"name": item.get("name", "Lista"),
					"tasks": [normalizeTask(t) for t in item.get("tasks", [])],
				}
				for item in raw
			]
		elif isinstance(raw, dict):
			data["settings"].update(raw.get("settings", {}))
			rawLists = raw.get("lists", [])
			data["lists"] = [
				{
					"name": item.get("name", "Lista"),
					"tasks": [normalizeTask(t) for t in item.get("tasks", [])],
				}
				for item in rawLists
			]

		dataChanged = ensureProtectedLists(data)
	except Exception:
		logHandler.log.error("Erro ao carregar dados do TaskList", exc_info=True)
		return getDefaultData()

	recurrenceChanges = processRecurrences(data)
	dataChanged = dataChanged or bool(recurrenceChanges)
	for taskList in data["lists"]:
		dataChanged = sortTasksForList(taskList) or dataChanged
	if dataChanged:
		saveData(data)
	return data


def saveData(data):
	"""Gravação atômica para evitar corrupção em caso de fechamento abrupto."""
	path = getDataFilePath()
	tempPath = path + ".tmp"
	try:
		# Cria backup antes de gravar
		if os.path.exists(path):
			try:
				shutil.copy2(path, getDataFilePath(BACKUP_FILE_NAME))
			except Exception:
				pass

		with open(tempPath, "w", encoding="utf-8") as f:
			json.dump(data, f, ensure_ascii=False, indent=2)
		os.replace(tempPath, path)
	except Exception:
		logHandler.log.error("Erro ao salvar dados do TaskList", exc_info=True)
		if os.path.exists(tempPath):
			try:
				os.remove(tempPath)
			except Exception:
				pass


# ============================================================
# FEEDBACK SONORO (EARCONS)
# ============================================================


def playAudioFeedback(action, enabled=True, priority=None):
	if not enabled:
		return
	try:
		if action == "complete":
			tones.beep(523, 40)
			tones.beep(784, 60)
		elif action == "reopen":
			tones.beep(784, 40)
			tones.beep(523, 60)
		elif action == "delete":
			tones.beep(400, 40)
			tones.beep(250, 60)
		elif action == "undo":
			tones.beep(300, 40)
			tones.beep(600, 60)
		elif action == "move":
			tones.beep(650, 35)
		elif action == "pause":
			tones.beep(350, 60)
		elif action == "resume":
			tones.beep(784, 60)
		elif action == "priority":
			if priority == 0:
				tones.beep(440, 45)
			elif priority == 1:
				tones.beep(587, 45)
			elif priority == 2:
				tones.beep(784, 45)
			elif priority == 3:
				tones.beep(988, 35)
				tones.beep(1175, 50)
			else:
				tones.beep(880, 45)
	except Exception:
		pass


# ============================================================
# DIÁLOGOS AUXILIARES
# ============================================================


class TaskNotesDialog(wx.Dialog):
	"""Editor de notas adicionais para a tarefa."""

	def __init__(self, parent, taskText, currentNotes):
		super().__init__(
			parent,
			title=f"Notas da Tarefa: {taskText[:40]}",
			size=(600, 400),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		sizer = wx.BoxSizer(wx.VERTICAL)

		lbl = wx.StaticText(self, label="Edite as notas (pressione Tab até OK ou Esc para cancelar):")
		sizer.Add(lbl, 0, wx.ALL, 8)

		self.textCtrl = wx.TextCtrl(self, value=currentNotes, style=wx.TE_MULTILINE | wx.HSCROLL)
		sizer.Add(self.textCtrl, 1, wx.EXPAND | wx.ALL, 8)

		btnSizer = self.CreateButtonSizer(wx.OK | wx.CANCEL)
		sizer.Add(btnSizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

		self.SetSizer(sizer)
		self.textCtrl.SetFocus()

	def getNotes(self):
		return self.textCtrl.GetValue().strip()


class LinkSelectorDialog(wx.Dialog):
	"""Permite escolher um link da tarefa usando teclado ou leitor de tela."""

	def __init__(self, parent, links):
		super().__init__(parent, title="Links da tarefa", style=wx.DEFAULT_DIALOG_STYLE)
		sizer = wx.BoxSizer(wx.VERTICAL)

		instruction = wx.StaticText(self, label="Escolha um link para abrir:")
		sizer.Add(instruction, 0, wx.ALL, 8)

		items = []
		for item in links:
			label = item["label"]
			if label and label != item["url"]:
				items.append(f"{label} ({item['source']}) — {item['url']}")
			else:
				items.append(f"[{item['source']}] {item['url']}")
		self.linkList = wx.ListBox(self, choices=items, style=wx.LB_SINGLE)
		self.linkList.SetName("Links da tarefa")
		self.linkList.SetSelection(0)
		sizer.Add(self.linkList, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)

		buttonSizer = wx.BoxSizer(wx.HORIZONTAL)
		openButton = wx.Button(self, wx.ID_OK, "Abrir (Enter)")
		openButton.SetDefault()
		cancelButton = wx.Button(self, wx.ID_CANCEL, "Cancelar (Esc)")
		buttonSizer.Add(openButton, 0, wx.RIGHT, 5)
		buttonSizer.Add(cancelButton, 0)
		sizer.Add(buttonSizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

		self.SetSizerAndFit(sizer)
		self.SetSize((700, 300))
		self.linkList.Bind(wx.EVT_LISTBOX_DCLICK, self.onListDoubleClick)
		self.Bind(wx.EVT_CHAR_HOOK, self.onCharHook)
		self.linkList.SetFocus()
		wx.CallAfter(self.linkList.SetFocus)

	def onListDoubleClick(self, event):
		self.EndModal(wx.ID_OK)

	def onCharHook(self, event):
		if wx.Window.FindFocus() == self.linkList and event.GetKeyCode() in (
			wx.WXK_RETURN,
			wx.WXK_NUMPAD_ENTER,
		):
			self.EndModal(wx.ID_OK)
			return
		event.Skip()


class HelpDialog(wx.Dialog):
	"""Exibição de todos os atalhos disponíveis."""

	def __init__(self, parent):
		super().__init__(
			parent,
			title="Ajuda - Atalhos do TaskList",
			size=(650, 450),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		sizer = wx.BoxSizer(wx.VERTICAL)

		helpInfo = (
			"ATALHOS DAS TAREFAS:\n"
			"• Ctrl + N: Criar nova tarefa\n"
			"• Enter: Editar o texto da tarefa\n"
			"• Shift + Enter: Editar notas/detalhes da tarefa\n"
			"• Ctrl + P: Alternar prioridade (reordena automaticamente por urgência)\n"
			"• Ctrl + K: Abrir link da tarefa (ou escolher em uma lista se houver vários)\n"
			"• Espaço: Concluir (move para Concluídas) ou Reabrir\n"
			"• Ctrl + R: Configurar ou editar a recorrência da tarefa\n"
			"• Na lista Recorrentes, Espaço pausa/ativa a recorrência\n"
			"• Na lista Recorrentes, Ctrl + N e Ctrl + V são bloqueados; crie em outra lista e use Ctrl + R\n"
			"• Delete: Excluir tarefa\n"
			"• Ctrl + Z: Desfazer última exclusão\n"
			"• Ctrl + C: Copiar tarefa e notas para a área de transferência\n"
			"• Ctrl + Shift + C: Copiar toda a lista atual formatada em Markdown\n"
			"• Ctrl + V: Colar tarefa(s) da área de transferência na lista atual\n"
			"• Ctrl + Setas Cima / Baixo: Reordenar tarefa verticalmente\n"
			"• Na lista Recorrentes, a ordem é automática por status e próxima data\n"
			"• Ctrl + Setas Esquerda / Direita: Mover tarefa entre as listas\n"
			"• Na lista Recorrentes, use Ctrl + R para alterar a lista de destino\n"
			"• Ctrl + F: Localizar tarefa na lista atual\n\n"
			"ATALHOS DAS LISTAS/ABAS:\n"
			"• Ctrl + 1 a 9: Ir diretamente para a lista correspondente\n"
			"• Ctrl + Tab / Ctrl + Shift + Tab: Alternar sequencialmente entre as abas\n"
			"• Ctrl + Shift + N: Criar nova lista à direita\n"
			"• F2: Renomear a lista atual\n"
			"• Ctrl + Shift + Delete: Limpar tarefas ou excluir lista\n"
			"• Ctrl + Alt + Setas Esquerda / Direita: Mover a posição da lista/aba\n"
			"• Ctrl + E: Exportar tarefas para arquivo Markdown (.md) ou texto (.txt)\n"
			"• Ctrl + I: Importar tarefas de arquivo Markdown (.md) ou texto (.txt)\n\n"
			"ATALHOS GLOBAIS (FORA DA JANELA):\n"
			"• NVDA + J: Abrir o TaskList\n"
			"• NVDA + Shift + J: Ouvir tarefas mais recentes da Principal\n"
			"• NVDA + Alt + J: Criar nova tarefa na Principal (se houver texto selecionado, captura também o link e a janela ativa)"
		)

		textCtrl = wx.TextCtrl(self, value=helpInfo, style=wx.TE_MULTILINE | wx.TE_READONLY)
		sizer.Add(textCtrl, 1, wx.EXPAND | wx.ALL, 10)

		okBtn = wx.Button(self, wx.ID_OK, "Fechar")
		sizer.Add(okBtn, 0, wx.ALIGN_CENTER | wx.BOTTOM, 10)

		self.SetSizer(sizer)
		okBtn.SetFocus()


class RecurrenceDialog(wx.Dialog):
	FREQUENCIES = ["daily", "weekdays", "weekly", "weekly_single", "monthly"]
	FREQUENCY_NAMES = ["Diária", "Dias úteis", "Dias da semana", "Semanal", "Mensal"]
	WEEKDAY_NAMES = [
		"Segunda-feira",
		"Terça-feira",
		"Quarta-feira",
		"Quinta-feira",
		"Sexta-feira",
		"Sábado",
		"Domingo",
	]

	def __init__(self, parent, lists, task, sourceListName):
		super().__init__(
			parent,
			title="Configurar recorrência",
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		self.task = task
		self.existingRecurrence = task.get("recurrence")
		self.removeRequested = False
		rule = self.existingRecurrence or {}
		today = datetime.now().date()
		existingDays = rule.get("days_of_week") or []
		self.referenceWeekday = (
			existingDays[0] if self.existingRecurrence and existingDays else today.weekday()
		)
		sizer = wx.BoxSizer(wx.VERTICAL)

		frequencySizer = wx.BoxSizer(wx.HORIZONTAL)
		frequencySizer.Add(
			wx.StaticText(self, label="Frequência:"),
			0,
			wx.ALIGN_CENTER_VERTICAL | wx.RIGHT,
			8,
		)
		self.frequencyChoice = wx.Choice(self, choices=self.FREQUENCY_NAMES)
		self.frequencyChoice.SetName("Frequência da recorrência")
		existingFrequency = rule.get("frequency", "daily")
		if existingFrequency == "custom" or existingFrequency not in self.FREQUENCIES:
			existingFrequency = "daily"
		self.frequencyChoice.SetSelection(
			self.FREQUENCIES.index(existingFrequency),
		)
		frequencySizer.Add(self.frequencyChoice, 1)
		sizer.Add(frequencySizer, 0, wx.EXPAND | wx.ALL, 8)

		self.intervalPanel = wx.Panel(self)
		intervalSizer = wx.BoxSizer(wx.HORIZONTAL)
		self.intervalLabel = wx.StaticText(self.intervalPanel, label="Repetir a cada (dias):")
		self.intervalLabel.SetName("Unidade do intervalo da recorrência")
		intervalSizer.Add(self.intervalLabel, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
		self.intervalSpin = wx.SpinCtrl(
			self.intervalPanel,
			min=1,
			max=9999,
			initial=max(1, int(rule.get("interval", 1))),
		)
		self.intervalSpin.SetName("Intervalo da recorrência")
		intervalSizer.Add(self.intervalSpin, 0)
		self.intervalPanel.SetSizer(intervalSizer)
		sizer.Add(self.intervalPanel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

		self.weekdayPanel = wx.Panel(self)
		weekdaySizer = wx.BoxSizer(wx.VERTICAL)
		weekdaySizer.Add(
			wx.StaticText(self.weekdayPanel, label="Dias da semana:"),
			0,
			wx.LEFT | wx.RIGHT | wx.TOP,
			8,
		)
		self.weekdayList = wx.CheckListBox(self.weekdayPanel, choices=self.WEEKDAY_NAMES)
		self.weekdayList.SetName("Dias da semana da recorrência")
		selectedDays = existingDays or [today.weekday()]
		for index in selectedDays:
			if 0 <= index < len(self.WEEKDAY_NAMES):
				self.weekdayList.Check(index, True)
		weekdaySizer.Add(self.weekdayList, 0, wx.EXPAND | wx.ALL, 8)
		self.weekdayPanel.SetSizer(weekdaySizer)
		sizer.Add(self.weekdayPanel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

		self.monthPanel = wx.Panel(self)
		monthSizer = wx.BoxSizer(wx.HORIZONTAL)
		monthSizer.Add(
			wx.StaticText(self.monthPanel, label="Dia do mês:"),
			0,
			wx.ALIGN_CENTER_VERTICAL | wx.RIGHT,
			8,
		)
		self.dayOfMonthSpin = wx.SpinCtrl(
			self.monthPanel,
			min=1,
			max=31,
			initial=max(1, min(31, int(rule.get("day_of_month", today.day)))),
		)
		self.dayOfMonthSpin.SetName("Dia do mês da recorrência")
		monthSizer.Add(self.dayOfMonthSpin, 0)
		self.monthPanel.SetSizer(monthSizer)
		sizer.Add(self.monthPanel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

		sizer.Add(wx.StaticText(self, label="Lista de destino:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
		destinations = [
			item["name"] for item in lists if item.get("name") not in {"Concluídas", "Recorrentes"}
		]
		if not destinations:
			destinations = ["Principal"]
		self.destinationChoice = wx.Choice(self, choices=destinations)
		self.destinationChoice.SetName("Lista de destino da recorrência")
		preferredTarget = rule.get("target_list", sourceListName)
		self.destinationChoice.SetSelection(
			destinations.index(preferredTarget) if preferredTarget in destinations else 0,
		)
		sizer.Add(self.destinationChoice, 0, wx.EXPAND | wx.ALL, 8)

		self.keepActiveCheck = wx.CheckBox(
			self,
			label="Manter também uma ocorrência ativa agora na lista de destino",
		)
		self.keepActiveCheck.SetName("Manter uma ocorrência ativa agora")
		self.keepActiveCheck.SetValue(self.existingRecurrence is None)
		self.keepActiveCheck.Enable(self.existingRecurrence is None)
		sizer.Add(self.keepActiveCheck, 0, wx.EXPAND | wx.ALL, 8)

		buttonSizer = wx.BoxSizer(wx.HORIZONTAL)
		self.saveButton = wx.Button(self, wx.ID_OK, "Salvar")
		self.saveButton.SetDefault()
		buttonSizer.Add(self.saveButton, 0, wx.RIGHT, 6)
		if self.existingRecurrence:
			self.removeButton = wx.Button(self, wx.ID_ANY, "Remover recorrência")
			buttonSizer.Add(self.removeButton, 0, wx.RIGHT, 6)
		cancelButton = wx.Button(self, wx.ID_CANCEL, "Cancelar")
		buttonSizer.Add(cancelButton, 0)
		sizer.Add(buttonSizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

		self.SetSizerAndFit(sizer)
		self.frequencyChoice.Bind(wx.EVT_CHOICE, self.onFrequencyChanged)
		self.saveButton.Bind(wx.EVT_BUTTON, self.onSave)
		if self.existingRecurrence:
			self.removeButton.Bind(wx.EVT_BUTTON, self.onRemove)
		self.updateVisibleFields()
		self.frequencyChoice.SetFocus()

	def onFrequencyChanged(self, event):
		self.updateVisibleFields()
		if event is not None:
			event.Skip()

	def updateVisibleFields(self):
		frequency = self.FREQUENCIES[self.frequencyChoice.GetSelection()]
		intervalSettings = {
			"daily": (True, "Repetir a cada (dias):"),
			"weekdays": (False, ""),
			"weekly": (True, "Repetir a cada (semanas):"),
			"weekly_single": (True, "Repetir a cada (semanas):"),
			"monthly": (True, "Repetir a cada (meses):"),
		}
		showInterval, intervalLabel = intervalSettings[frequency]
		self.intervalPanel.Show(showInterval)
		self.intervalLabel.SetLabel(intervalLabel)
		self.weekdayPanel.Show(frequency == "weekly")
		self.monthPanel.Show(frequency == "monthly")
		self.Layout()
		self.Fit()
		self.frequencyChoice.SetFocus()

	def onSave(self, event):
		if self.FREQUENCIES[self.frequencyChoice.GetSelection()] == "weekly" and not any(
			self.weekdayList.IsChecked(index) for index in range(len(self.WEEKDAY_NAMES))
		):
			ui.message("Selecione ao menos um dia da semana.")
			self.weekdayList.SetFocus()
			return
		self.EndModal(wx.ID_OK)

	def onRemove(self, event):
		self.removeRequested = True
		self.EndModal(wx.ID_OK)

	def getRecurrence(self):
		frequency = self.FREQUENCIES[self.frequencyChoice.GetSelection()]
		today = datetime.now().date()
		if frequency == "weekdays":
			interval = 1
			daysOfWeek = []
		elif frequency == "weekly":
			interval = self.intervalSpin.GetValue()
			daysOfWeek = [
				index for index in range(len(self.WEEKDAY_NAMES)) if self.weekdayList.IsChecked(index)
			]
		elif frequency == "weekly_single":
			interval = self.intervalSpin.GetValue()
			daysOfWeek = [self.referenceWeekday]
		else:
			interval = self.intervalSpin.GetValue()
			daysOfWeek = []
		rule = {
			"id": (self.existingRecurrence or {}).get("id") or str(uuid.uuid4()),
			"frequency": frequency,
			"interval": interval,
			"days_of_week": daysOfWeek,
			"day_of_month": self.dayOfMonthSpin.GetValue(),
			"target_list": self.destinationChoice.GetStringSelection(),
			"next_due": "",
			"paused": (self.existingRecurrence or {}).get("paused", False),
		}
		rule["next_due"] = calculateNextDue(rule, today).isoformat()
		return rule


class QuickAddTaskDialog(wx.Dialog):
	def __init__(
		self,
		parent,
		initialText="",
		initialNotes="",
		dialogTitle="Tarefa Rápida",
		okLabel="Adicionar",
	):
		super().__init__(
			parent,
			title=dialogTitle,
			size=(500, 350),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		sizer = wx.BoxSizer(wx.VERTICAL)

		sizer.Add(wx.StaticText(self, label="Título da Tarefa:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
		self.taskTextCtrl = wx.TextCtrl(self, value=initialText, style=wx.TE_PROCESS_ENTER)
		self.taskTextCtrl.SetName("Título da Tarefa")
		sizer.Add(self.taskTextCtrl, 0, wx.EXPAND | wx.ALL, 10)

		sizer.Add(wx.StaticText(self, label="Notas / Contexto:"), 0, wx.LEFT | wx.RIGHT, 10)
		self.notesTextCtrl = wx.TextCtrl(self, value=initialNotes, style=wx.TE_MULTILINE)
		self.notesTextCtrl.SetName("Notas / Contexto")
		sizer.Add(self.notesTextCtrl, 1, wx.EXPAND | wx.ALL, 10)

		buttonSizer = self.CreateButtonSizer(wx.OK | wx.CANCEL)
		self.FindWindow(wx.ID_OK).SetLabel(okLabel)
		self.FindWindow(wx.ID_OK).SetDefault()
		self.FindWindow(wx.ID_CANCEL).SetLabel("Cancelar")
		sizer.Add(buttonSizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
		self.SetSizer(sizer)
		self.SetSize((500, 350))

		self.taskTextCtrl.SetFocus()
		if initialText:
			self.taskTextCtrl.SetSelection(-1, -1)
		self.taskTextCtrl.Bind(wx.EVT_KEY_DOWN, self.onTaskTextKeyDown)
		self.taskTextCtrl.Bind(wx.EVT_TEXT_ENTER, self.onTaskTextEnter)

	def onTaskTextKeyDown(self, event):
		keyCode = event.GetKeyCode()
		modifiers = event.GetModifiers()
		if keyCode == wx.WXK_TAB and modifiers == wx.MOD_NONE:
			self.notesTextCtrl.SetFocus()
			event.Skip(False)
			return
		if keyCode == ord("V") and modifiers == wx.MOD_CONTROL:
			self.onPasteFromClipboard(event)
			event.Skip(False)
			return
		event.Skip()

	def onPasteFromClipboard(self, event):
		try:
			clipText = api.getClipData()
		except Exception:
			clipText = ""

		if not isinstance(clipText, str):
			clipText = ""
		clipText = clipText.strip()
		if not clipText:
			ui.message("Área de transferência vazia.")
			self.taskTextCtrl.SetFocus()
			return

		isDirectUrl = clipText.casefold().startswith(("http://", "https://", "www.")) and not any(
			character.isspace() for character in clipText
		)
		if not isDirectUrl:
			self.taskTextCtrl.SetValue(clipText)
			self.taskTextCtrl.SetFocus()
			ui.message(f"Colado: {clipText}")
			return

		url = f"https://{clipText}" if clipText.casefold().startswith("www.") else clipText
		originalTitle = self.taskTextCtrl.GetValue()
		self.taskTextCtrl.SetValue(url)
		urlNote = f"URL: {url}"
		notesText = self.notesTextCtrl.GetValue()
		if urlNote not in {line.strip() for line in notesText.splitlines()}:
			if notesText and not notesText.endswith(("\n", "\r")):
				notesText += "\n"
			self.notesTextCtrl.SetValue(f"{notesText}{urlNote}")

		self.taskTextCtrl.SetFocus()
		ui.message("Link colado. Buscando título da página...")
		threading.Thread(target=self._fetchPageTitleAsync, args=(url, originalTitle), daemon=True).start()

	def _fetchPageTitleAsync(self, url, originalTitle):
		pageTitle = fetchPageTitle(url)
		wx.CallAfter(self._updateFetchedPageTitle, url, pageTitle, originalTitle)

	def _updateFetchedPageTitle(self, url, pageTitle, originalTitle):
		if not self or self.IsBeingDeleted():
			return
		if not pageTitle:
			if self.taskTextCtrl.GetValue() == url:
				self.taskTextCtrl.SetValue(originalTitle)
			ui.message("Não foi possível obter o título da página; título original mantido.")
			return

		if self.taskTextCtrl.GetValue() == url:
			self.taskTextCtrl.SetValue(pageTitle)
			self.taskTextCtrl.SetSelection(-1, -1)
		ui.message(f"Título obtido: {pageTitle}")

	def onTaskTextEnter(self, event):
		self.EndModal(wx.ID_OK)


# ============================================================
# JANELA PRINCIPAL DE GERENCIAMENTO
# ============================================================


class TaskListDialog(wx.Dialog):
	PROTECTED_LISTS = ["Principal", "Concluídas", "Recorrentes"]

	def __init__(self, parent, data):
		super().__init__(
			parent,
			title="TaskList",
			size=(800, 560),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)

		self.data = data
		self.settings = self.data.setdefault("settings", {"soundEnabled": True, "recentReadCount": 3})
		self.undoStack = []
		self.lastSearchTerm = ""
		self._pendingPageChangeTask = None
		self._saveTimer = None
		self._savePending = False
		listsChanged = ensureProtectedLists(self.data)
		recurrenceChanges = processRecurrences(self.data)
		if listsChanged or recurrenceChanges:
			saveData(self.data)

		# Garante que todas as listas iniciem ordenadas por prioridade
		for item in self.data["lists"]:
			sortTasksForList(item)

		mainSizer = wx.BoxSizer(wx.VERTICAL)

		self.notebook = wx.Notebook(self)
		self.listControls = []
		mainSizer.Add(self.notebook, 1, wx.EXPAND | wx.ALL, 5)

		# Botões inferiores
		bottomSizer = wx.BoxSizer(wx.HORIZONTAL)
		helpBtn = wx.Button(self, label="Ajuda (F1)")
		exportBtn = wx.Button(self, label="Exportar (Ctrl+E)")
		importBtn = wx.Button(self, label="Importar (Ctrl+I)")
		closeBtn = wx.Button(self, wx.ID_CLOSE, "Fechar (Esc)")

		bottomSizer.Add(helpBtn, 0, wx.RIGHT, 5)
		bottomSizer.Add(exportBtn, 0, wx.RIGHT, 5)
		bottomSizer.Add(importBtn, 0, wx.RIGHT, 5)
		bottomSizer.AddStretchSpacer()
		bottomSizer.Add(closeBtn, 0)

		mainSizer.Add(bottomSizer, 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizer(mainSizer)

		self.rebuildAllPages()

		# Eventos de botões
		helpBtn.Bind(wx.EVT_BUTTON, lambda evt: self.showHelp())
		exportBtn.Bind(wx.EVT_BUTTON, lambda evt: self.exportTasks())
		importBtn.Bind(wx.EVT_BUTTON, lambda evt: self.importTasks())
		closeBtn.Bind(wx.EVT_BUTTON, lambda evt: self.Close())

		self.Bind(wx.EVT_CHAR_HOOK, self.onCharHook)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		self.Bind(wx.EVT_ACTIVATE, self.onActivate)
		self.notebook.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self.onPageChanged)
		self._recurrenceTimer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self.onRecurrenceTimer, self._recurrenceTimer)
		self._recurrenceTimer.Start(60000)

		if self.listControls:
			self.setListSelection(0, 0)

	def scheduleSave(self, delayMs=500):
		if self._saveTimer and self._saveTimer.IsRunning():
			self._saveTimer.Stop()
		self._savePending = True
		self._saveTimer = wx.CallLater(delayMs, self._saveScheduled)

	def _saveScheduled(self):
		self._saveTimer = None
		saveData(self.data)
		self._savePending = False

	def flushSave(self):
		if self._saveTimer and self._saveTimer.IsRunning():
			self._saveTimer.Stop()
		self._saveTimer = None
		if self._savePending:
			saveData(self.data)
			self._savePending = False

	def onClose(self, event):
		if self._recurrenceTimer.IsRunning():
			self._recurrenceTimer.Stop()
		self.flushSave()
		event.Skip()

	def onRecurrenceTimer(self, event):
		self.runRecurrenceProcessing()

	def runRecurrenceProcessing(self):
		currentIdx = self.getCurrentListIndex()
		currentTasks = self.data["lists"][currentIdx].get("tasks", []) if currentIdx >= 0 else []
		currentBox = self.getCurrentListBox()
		selection = currentBox.GetSelection() if currentBox else wx.NOT_FOUND
		selectedTask = currentTasks[selection] if 0 <= selection < len(currentTasks) else None
		changedLists = processRecurrences(self.data)
		if changedLists:
			self.refreshLists(changedLists, selectedTask=selectedTask)
			self.scheduleSave()
		return changedLists

	def refreshLists(self, listNames, selectedTask=None):
		currentIdx = self.getCurrentListIndex()
		if selectedTask is None and 0 <= currentIdx < len(self.data["lists"]):
			currentTasks = self.data["lists"][currentIdx].get("tasks", [])
			currentBox = self.getCurrentListBox()
			if currentBox:
				selection = currentBox.GetSelection()
				if 0 <= selection < len(currentTasks):
					selectedTask = currentTasks[selection]

		for index, listObj in enumerate(self.data["lists"]):
			if listObj.get("name") not in listNames:
				continue
			tasks = listObj.get("tasks", [])
			sortTasksForList(listObj)
			self.listControls[index].Set([formatTaskDisplay(task) for task in tasks])

		if selectedTask is not None and 0 <= currentIdx < len(self.data["lists"]):
			currentTasks = self.data["lists"][currentIdx].get("tasks", [])
			if selectedTask in currentTasks:
				self.setListSelection(currentIdx, currentTasks.index(selectedTask))

	def onActivate(self, event):
		if event.GetActive() and not any(
			isinstance(window, wx.Dialog) and window.IsShown() for window in self.GetChildren()
		):
			lb = self.getCurrentListBox()
			if lb:
				wx.CallAfter(lb.SetFocus)
		event.Skip()

	# --------------------------------------------------------
	# RENDERIZAÇÃO DAS ABAS E ITENS
	# --------------------------------------------------------

	def rebuildAllPages(self, selectIndex=0):
		self.notebook.DeleteAllPages()
		self.listControls.clear()

		for item in self.data["lists"]:
			name = item["name"]
			tasks = item.get("tasks", [])
			sortTasksForList(item)

			panel = wx.Panel(self.notebook)
			panelSizer = wx.BoxSizer(wx.VERTICAL)

			listBox = wx.ListBox(panel, style=wx.LB_SINGLE)
			listBox.SetName(f"Lista de {name}")
			if tasks:
				listBox.Set([formatTaskDisplay(t) for t in tasks])

			panelSizer.Add(listBox, 1, wx.EXPAND | wx.ALL, 5)
			panel.SetSizer(panelSizer)

			self.notebook.AddPage(panel, name)
			self.listControls.append(listBox)

		target = max(0, min(selectIndex, self.notebook.GetPageCount() - 1))
		self.notebook.SetSelection(target)

	def getCurrentListIndex(self):
		return self.notebook.GetSelection()

	def getCurrentListBox(self):
		idx = self.getCurrentListIndex()
		if 0 <= idx < len(self.listControls):
			return self.listControls[idx]
		return None

	def getCurrentTasks(self):
		idx = self.getCurrentListIndex()
		if 0 <= idx < len(self.data["lists"]):
			return self.data["lists"][idx]["tasks"]
		return []

	def setListSelection(self, listIdx, itemIdx):
		if 0 <= listIdx < len(self.listControls):
			lb = self.listControls[listIdx]
			count = lb.GetCount()
			if count > 0:
				target = max(0, min(itemIdx, count - 1))
				lb.SetSelection(target)

	def onPageChanged(self, event):
		idx = self.getCurrentListIndex()
		if 0 <= idx < len(self.data["lists"]):
			listObj = self.data["lists"][idx]
			tasks = listObj.get("tasks", [])

			sortTasksForList(listObj)

			lb = self.getCurrentListBox()
			if lb:
				lb.Set([formatTaskDisplay(t) for t in tasks])

			pendingTask = None
			if self._pendingPageChangeTask is not None:
				pendingIdx, pendingTask = self._pendingPageChangeTask
				self._pendingPageChangeTask = None
				if pendingIdx != idx:
					pendingTask = None

			name = listObj["name"]
			total = len(tasks)
			if pendingTask is None:
				ui.message(f"{name}, {total} tarefas")

			if lb:
				lb.SetFocus()
				if pendingTask is not None:
					pendingIndex = next(i for i, task in enumerate(tasks) if task is pendingTask)
					self.setListSelection(idx, pendingIndex)
				elif total > 0 and lb.GetSelection() == wx.NOT_FOUND:
					lb.SetSelection(0)
		event.Skip()

	# --------------------------------------------------------
	# INTERCEPTAÇÃO GLOBAL DE TECLADO
	# --------------------------------------------------------

	def onCharHook(self, event):
		focusedWindow = wx.Window.FindFocus()
		if focusedWindow and focusedWindow.GetTopLevelParent() is not self:
			event.StopPropagation()
			return

		keyCode = event.GetKeyCode()
		modifiers = event.GetModifiers()
		curLb = self.getCurrentListBox()
		isListFocused = curLb is not None and self.FindFocus() == curLb

		# ----------------------------------------------------
		# NAVEGAÇÃO ENTRE ABAS: Ctrl + 1 a Ctrl + 9
		# ----------------------------------------------------
		if modifiers == wx.MOD_CONTROL:
			targetIdx = None
			if ord("1") <= keyCode <= ord("9"):
				targetIdx = keyCode - ord("1")
			elif wx.WXK_NUMPAD1 <= keyCode <= wx.WXK_NUMPAD9:
				targetIdx = keyCode - wx.WXK_NUMPAD1

			if targetIdx is not None:
				event.StopPropagation()
				if targetIdx < self.notebook.GetPageCount():
					self.notebook.SetSelection(targetIdx)
					lb = self.getCurrentListBox()
					if lb:
						lb.SetFocus()
				else:
					ui.message(f"Aba {targetIdx + 1} não existe.")
				return

		# F1: Ajuda
		if keyCode == wx.WXK_F1:
			event.StopPropagation()
			self.showHelp()
			return

		# ESC: Fechar
		if keyCode == wx.WXK_ESCAPE:
			event.StopPropagation()
			self.Close()
			return

		# F2: Renomear lista atual
		if keyCode == wx.WXK_F2:
			event.StopPropagation()
			self.renameCurrentList()
			return

		# Ctrl + Shift + N: Nova Lista
		if modifiers == (wx.MOD_CONTROL | wx.MOD_SHIFT) and keyCode in (ord("N"), ord("n")):
			event.StopPropagation()
			self.addNewList()
			return

		# Ctrl + Shift + Delete: Excluir/Limpar Lista
		if modifiers == (wx.MOD_CONTROL | wx.MOD_SHIFT) and keyCode == wx.WXK_DELETE:
			event.StopPropagation()
			self.deleteOrClearList()
			return

		# Ctrl + Alt + Esquerda / Direita: Reordenar abas
		if (modifiers == (wx.MOD_CONTROL | wx.MOD_ALT)) and keyCode in (wx.WXK_LEFT, wx.WXK_RIGHT):
			event.StopPropagation()
			self.moveTab(direction=-1 if keyCode == wx.WXK_LEFT else 1)
			return

		# Ctrl + E: Exportar
		if modifiers == wx.MOD_CONTROL and keyCode in (ord("E"), ord("e")):
			event.StopPropagation()
			self.exportTasks()
			return

		# Ctrl + I: Importar
		if modifiers == wx.MOD_CONTROL and keyCode in (ord("I"), ord("i")):
			event.StopPropagation()
			self.importTasks()
			return

		# Ctrl + Shift + C: Copiar lista inteira em Markdown
		if modifiers == (wx.MOD_CONTROL | wx.MOD_SHIFT) and keyCode in (ord("C"), ord("c")):
			event.StopPropagation()
			self.copyEntireList()
			return

		# Ações exclusivas com foco na lista de itens
		if isListFocused:
			curIdx = self.getCurrentListIndex()
			sel = curLb.GetSelection()
			tasks = self.getCurrentTasks()

			if modifiers == 0 and keyCode in (wx.WXK_UP, wx.WXK_DOWN):
				count = curLb.GetCount()
				if count == 0:
					event.StopPropagation()
					ui.message("Sem nenhuma tarefa")
					return
				if (
					count == 1
					or (keyCode == wx.WXK_UP and sel == 0)
					or (keyCode == wx.WXK_DOWN and sel == count - 1)
				):
					event.StopPropagation()
					itemIndex = sel if 0 <= sel < count else 0
					ui.message(curLb.GetString(itemIndex))
					return
				event.Skip()
				return

			# Shift + Enter: Editar Notas da Tarefa
			if modifiers == wx.MOD_SHIFT and keyCode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.editTaskNotes(curIdx, sel)
				return

			# Enter: Editar Texto da Tarefa
			if modifiers == 0 and keyCode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.editTask(curIdx, sel)
				return

			# Ctrl + N: Nova Tarefa
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("N"), ord("n")):
				event.StopPropagation()
				if self.data["lists"][curIdx]["name"] == "Recorrentes":
					ui.message(
						"Não é possível criar ou colar tarefas diretamente na lista Recorrentes. "
						"Crie em outra lista e pressione Ctrl+R.",
					)
					return
				self.addTask(curIdx, sel)
				return

			# Ctrl + R: Configurar recorrência
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("R"), ord("r")):
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.configureRecurrence(curIdx, sel)
				return

			# Espaço: Concluir ou Reabrir
			if modifiers == 0 and keyCode == wx.WXK_SPACE:
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					if self.data["lists"][curIdx]["name"] == "Recorrentes":
						self.toggleRecurringPause(curIdx, sel)
					else:
						self.toggleComplete(curIdx, sel)
				return

			# Ctrl + P: Alternar Prioridade
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("P"), ord("p")):
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.cyclePriority(curIdx, sel)
				return

			# Ctrl + K: Abrir link da tarefa
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("K"), ord("k")):
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.openTaskLink(curIdx, sel)
				return

			# Delete: Excluir Tarefa
			if modifiers == 0 and keyCode == wx.WXK_DELETE:
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.deleteTask(curIdx, sel)
				return

			# Ctrl + Z: Desfazer
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("Z"), ord("z")):
				event.StopPropagation()
				self.undoDelete()
				return

			# Ctrl + C: Copiar tarefa selecionada
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("C"), ord("c")):
				event.StopPropagation()
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.copyCurrentTask(curIdx, sel)
				return

			# Ctrl + V: Colar tarefa(s)
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("V"), ord("v")):
				event.StopPropagation()
				self.pasteTasks()
				return

			# Ctrl + F: Buscar tarefa
			if modifiers == wx.MOD_CONTROL and keyCode in (ord("F"), ord("f")):
				event.StopPropagation()
				self.searchTask()
				return

			# Ctrl + Cima / Baixo: Mover manualmente na lista
			if modifiers == wx.MOD_CONTROL and keyCode in (wx.WXK_UP, wx.WXK_DOWN):
				event.StopPropagation()
				if self.data["lists"][curIdx]["name"] == "Recorrentes":
					ui.message("A lista Recorrentes é ordenada automaticamente por status e próxima data.")
					return
				if sel != wx.NOT_FOUND:
					self.moveTaskVertical(curIdx, sel, -1 if keyCode == wx.WXK_UP else 1)
				return

			# Ctrl + Esquerda / Direita: Mover entre listas
			if modifiers == wx.MOD_CONTROL and keyCode in (wx.WXK_LEFT, wx.WXK_RIGHT):
				event.StopPropagation()
				if self.data["lists"][curIdx]["name"] == "Recorrentes":
					ui.message("Use Ctrl+R para alterar a lista de destino da recorrência.")
					return
				if sel != wx.NOT_FOUND and sel < len(tasks):
					self.moveTaskHorizontal(curIdx, sel, -1 if keyCode == wx.WXK_LEFT else 1)
				return

		event.Skip()

	# --------------------------------------------------------
	# AÇÕES DE TAREFAS
	# --------------------------------------------------------

	def configureRecurrence(self, curIdx, index):
		sourceList = self.data["lists"][curIdx]
		if sourceList["name"] == "Concluídas":
			ui.message("Não é possível configurar recorrência em tarefas concluídas.")
			return

		task = sourceList["tasks"][index]
		dialog = RecurrenceDialog(self, self.data["lists"], task, sourceList["name"])
		try:
			if dialog.ShowModal() != wx.ID_OK:
				return
			if dialog.removeRequested:
				self.removeRecurrence(curIdx, index, task)
				return

			rule = dialog.getRecurrence()
			if sourceList["name"] == "Recorrentes":
				task["recurrence"] = rule
				self.refreshLists({"Recorrentes"})
				ui.message(f"Recorrência atualizada: {task['text']}")
			else:
				sourceList["tasks"].pop(index)
				task["recurrence"] = rule
				task["recurrence_source_id"] = None
				recurringIndex = next(
					i for i, item in enumerate(self.data["lists"]) if item["name"] == "Recorrentes"
				)
				self.data["lists"][recurringIndex]["tasks"].append(task)
				changedLists = {sourceList["name"], "Recorrentes"}
				if dialog.keepActiveCheck.GetValue():
					targetList = next(
						item for item in self.data["lists"] if item["name"] == rule["target_list"]
					)
					activeTask = makeTask(
						task["text"],
						priority=task.get("priority", 0),
						notes=task.get("notes", ""),
						recurrence_source_id=rule["id"],
					)
					targetList["tasks"].append(activeTask)
					sortTasksForList(targetList)
					changedLists.add(targetList["name"])
				self.refreshLists(changedLists)
				ui.message(f"Recorrência criada: {task['text']}")
			self.scheduleSave()
		finally:
			dialog.Destroy()
			if curIdx < len(self.listControls):
				self.listControls[curIdx].SetFocus()

	def removeRecurrence(self, curIdx, index, task):
		rule = task.get("recurrence") or {}
		recurrenceId = rule.get("id")
		destinationName = rule.get("target_list", "Principal")
		destination = next(
			(
				item
				for item in self.data["lists"]
				if item["name"] == destinationName and item["name"] not in {"Concluídas", "Recorrentes"}
			),
			next((item for item in self.data["lists"] if item["name"] == "Principal"), None),
		)
		if destination is None:
			logHandler.log.error("Lista Principal ausente ao remover uma recorrência.")
			ui.message("Não foi possível remover a recorrência: lista Principal ausente.")
			return

		sourceList = self.data["lists"][curIdx]
		sourceList["tasks"].pop(index)
		task["recurrence"] = None
		task["recurrence_source_id"] = None
		task["completed_at"] = None
		task["completed"] = False
		destination["tasks"].append(task)
		changedLists = {sourceList["name"], destination["name"]}

		if recurrenceId:
			for taskList in self.data["lists"]:
				if taskList["name"] in {"Concluídas", "Recorrentes"}:
					continue
				for activeTask in taskList.get("tasks", []):
					if activeTask.get("recurrence_source_id") == recurrenceId:
						activeTask["recurrence_source_id"] = None
						changedLists.add(taskList["name"])

		sortTasksForList(destination)
		self.refreshLists(changedLists)
		ui.message(f"Recorrência removida. Tarefa movida para {destination['name']}: {task['text']}")
		self.scheduleSave()

	def toggleRecurringPause(self, curIdx, index):
		task = self.data["lists"][curIdx]["tasks"][index]
		rule = task.get("recurrence")
		if not isinstance(rule, dict):
			return
		rule["paused"] = not rule.get("paused", False)
		paused = rule["paused"]
		listObj = self.data["lists"][curIdx]
		sortTasksForList(listObj)
		self.listControls[curIdx].Set([formatTaskDisplay(item) for item in listObj["tasks"]])
		newIndex = next(i for i, item in enumerate(listObj["tasks"]) if item is task)
		self.setListSelection(curIdx, newIndex)
		playAudioFeedback(
			"pause" if paused else "resume",
			self.settings.get("soundEnabled", True),
		)
		ui.message("Recorrência pausada" if paused else "Recorrência ativada")
		self.scheduleSave()

	def openTaskLink(self, curIdx, index):
		listBox = self.listControls[curIdx]
		try:
			tasks = self.data["lists"][curIdx].get("tasks", [])
			if not 0 <= index < len(tasks):
				return
			links = extractTaskLinks(tasks[index])
			if not links:
				ui.message("Nenhum link encontrado nesta tarefa.")
				return
			if len(links) == 1:
				openUrlInBrowser(links[0]["url"], self.settings.get("soundEnabled", True))
				return

			dialog = LinkSelectorDialog(self, links)
			try:
				if dialog.ShowModal() == wx.ID_OK:
					selectedIndex = dialog.linkList.GetSelection()
					if 0 <= selectedIndex < len(links):
						openUrlInBrowser(links[selectedIndex]["url"], self.settings.get("soundEnabled", True))
			finally:
				dialog.Destroy()
		finally:
			listBox.SetFocus()
			wx.CallAfter(listBox.SetFocus)

	def addTask(self, curIdx, currentIndex):
		if self.data["lists"][curIdx]["name"] == "Recorrentes":
			ui.message(
				"Não é possível criar ou colar tarefas diretamente na lista Recorrentes. "
				"Crie em outra lista e pressione Ctrl+R.",
			)
			return
		lb = self.listControls[curIdx]
		dlg = QuickAddTaskDialog(self, dialogTitle="Nova Tarefa", okLabel="OK")
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return

			text = dlg.taskTextCtrl.GetValue().strip()
			notesText = dlg.notesTextCtrl.GetValue().strip()
			if text:
				tasks = self.getCurrentTasks()
				newTask = makeTask(text)
				newTask["notes"] = notesText
				insertPos = currentIndex if 0 <= currentIndex < len(tasks) else 0
				tasks.insert(insertPos, newTask)
				sortTasksForList(self.data["lists"][curIdx])

				newIndex = next(i for i, t in enumerate(tasks) if t is newTask)
				lb.Set([formatTaskDisplay(t) for t in tasks])
				self.setListSelection(curIdx, newIndex)

				playAudioFeedback("move", self.settings.get("soundEnabled", True))
				ui.message(f"Adicionada: {text}")
				self.scheduleSave()
		finally:
			dlg.Destroy()
			lb.SetFocus()
			wx.CallAfter(lb.SetFocus)

	def editTask(self, curIdx, index):
		task = self.getCurrentTasks()[index]
		lb = self.listControls[curIdx]
		entryDlg = wx.TextEntryDialog(self, "Editar tarefa:", "Editar Tarefa", value=task["text"])
		if entryDlg.ShowModal() == wx.ID_OK:
			newText = entryDlg.GetValue().strip()
			if newText and newText != task["text"]:
				task["text"] = newText
				lb.SetString(index, formatTaskDisplay(task))
				lb.SetSelection(index)
				ui.message(f"Atualizada: {newText}")
				self.scheduleSave()
		entryDlg.Destroy()
		lb.SetFocus()
		wx.CallAfter(lb.SetFocus)

	def editTaskNotes(self, curIdx, index):
		task = self.getCurrentTasks()[index]
		lb = self.listControls[curIdx]
		dlg = TaskNotesDialog(self, task["text"], task.get("notes", ""))
		if dlg.ShowModal() == wx.ID_OK:
			task["notes"] = dlg.getNotes()
			lb.SetString(index, formatTaskDisplay(task))
			lb.SetSelection(index)
			ui.message("Notas atualizadas.")
			self.scheduleSave()
		dlg.Destroy()
		lb.SetFocus()
		wx.CallAfter(lb.SetFocus)

	def cyclePriority(self, curIdx, index):
		tasks = self.getCurrentTasks()
		task = tasks[index]
		currentP = task.get("priority", 0)
		nextP = (currentP + 1) % 4
		task["priority"] = nextP

		# Reordena por prioridade mantendo estabilidade
		sortTasksForList(self.data["lists"][curIdx])
		newIndex = next(i for i, t in enumerate(tasks) if t is task)

		lb = self.listControls[curIdx]
		lb.Set([formatTaskDisplay(t) for t in tasks])
		lb.SetSelection(newIndex)

		playAudioFeedback("priority", self.settings.get("soundEnabled", True), priority=nextP)
		pNames = {0: "Normal", 1: "Baixa", 2: "Média", 3: "Alta"}
		ui.message(f"Prioridade: {pNames[nextP]}, posição {newIndex + 1} de {len(tasks)}")
		self.scheduleSave()

	def toggleComplete(self, curIdx, index):
		task = self.getCurrentTasks().pop(index)
		lbCur = self.listControls[curIdx]
		lbCur.Delete(index)

		curName = self.data["lists"][curIdx]["name"]

		if curName == "Concluídas":
			targetName = task.get("origin_list") or "Principal"
			task["completed_at"] = None
			task["completed"] = False
			actionSound = "reopen"
		else:
			task["origin_list"] = curName
			targetName = "Concluídas"
			task["completed_at"] = datetime.now().strftime("%d/%m/%Y %H:%M")
			task["completed"] = True
			actionSound = "complete"

		targetIdx = next((i for i, item in enumerate(self.data["lists"]) if item["name"] == targetName), None)
		if targetIdx is None:
			targetIdx = 0

		targetTasks = self.data["lists"][targetIdx]["tasks"]
		targetTasks.append(task)
		sortTasksForList(self.data["lists"][targetIdx])

		self.listControls[targetIdx].Set([formatTaskDisplay(t) for t in targetTasks])

		playAudioFeedback(actionSound, self.settings.get("soundEnabled", True))
		if targetName == "Concluídas":
			ui.message(f"Concluída: {task['text']}")
		else:
			ui.message(f"Reaberta para {self.data['lists'][targetIdx]['name']}: {task['text']}")

		self.setListSelection(curIdx, index)
		self.scheduleSave()

	def deleteTask(self, curIdx, index):
		listName = self.data["lists"][curIdx]["name"]
		task = self.getCurrentTasks().pop(index)
		self.undoStack.append((listName, index, task))
		self.listControls[curIdx].Delete(index)
		self.setListSelection(curIdx, index)

		playAudioFeedback("delete", self.settings.get("soundEnabled", True))
		ui.message("Excluída. Pressione Ctrl+Z para desfazer.")
		self.scheduleSave()

	def undoDelete(self):
		if not self.undoStack:
			ui.message("Nada para desfazer.")
			return

		targetListName, targetIndex, task = self.undoStack.pop()
		targetIdx = next(
			(i for i, item in enumerate(self.data["lists"]) if item["name"] == targetListName),
			None,
		)
		if targetIdx is None:
			targetIdx = self.getCurrentListIndex()

		tasks = self.data["lists"][targetIdx]["tasks"]
		insertPos = min(targetIndex, len(tasks))
		tasks.insert(insertPos, task)
		sortTasksForList(self.data["lists"][targetIdx])

		newIndex = next(i for i, t in enumerate(tasks) if t is task)

		lb = self.listControls[targetIdx]
		lb.Set([formatTaskDisplay(t) for t in tasks])

		self.notebook.SetSelection(targetIdx)
		self.setListSelection(targetIdx, newIndex)
		lb.SetFocus()

		playAudioFeedback("undo", self.settings.get("soundEnabled", True))
		ui.message(f"Restaurada em {self.data['lists'][targetIdx]['name']}: {task['text']}")
		self.scheduleSave()

	def copyCurrentTask(self, curIdx, index):
		task = self.getCurrentTasks()[index]
		isCompleted = self._listNameKey(self.data["lists"][curIdx]["name"]) == "concluidas"
		text = formatTaskToMarkdown(task, isCompleted=isCompleted)
		api.copyToClip(text)
		ui.message("Tarefa copiada para a área de transferência.")

	def copyEntireList(self):
		curIdx = self.getCurrentListIndex()
		listName = self.data["lists"][curIdx]["name"]
		api.copyToClip(formatListToMarkdown(self.data["lists"][curIdx]))
		ui.message(f"Todas as tarefas de {listName} copiadas.")

	def searchTask(self):
		entryDlg = wx.TextEntryDialog(
			self,
			"Digite o termo para buscar:",
			"Buscar Tarefa",
			value=self.lastSearchTerm,
		)
		if entryDlg.ShowModal() == wx.ID_OK:
			term = entryDlg.GetValue().strip().lower()
			if term:
				self.lastSearchTerm = term
				tasks = self.getCurrentTasks()
				curLb = self.getCurrentListBox()
				startPos = (curLb.GetSelection() + 1) if curLb.GetSelection() != wx.NOT_FOUND else 0

				indices = list(range(startPos, len(tasks))) + list(range(0, startPos))
				for i in indices:
					t = tasks[i]
					if term in t["text"].lower() or term in t.get("notes", "").lower():
						curLb.SetSelection(i)
						playAudioFeedback("move", self.settings.get("soundEnabled", True))
						ui.message(f"Encontrada ({i + 1} de {len(tasks)}): {formatTaskDisplay(t)}")
						entryDlg.Destroy()
						return
				ui.message("Nenhuma tarefa correspondente encontrada.")
		entryDlg.Destroy()

	def moveTaskVertical(self, curIdx, index, direction):
		if self.data["lists"][curIdx]["name"] == "Recorrentes":
			ui.message("A lista Recorrentes é ordenada automaticamente por status e próxima data.")
			return
		tasks = self.getCurrentTasks()
		newIndex = index + direction
		if newIndex < 0 or newIndex >= len(tasks):
			return

		task = tasks.pop(index)
		tasks.insert(newIndex, task)

		lb = self.listControls[curIdx]
		lb.Delete(index)
		lb.Insert(formatTaskDisplay(task), newIndex)
		lb.SetSelection(newIndex)

		playAudioFeedback("move", self.settings.get("soundEnabled", True))
		ui.message(f"Posição {newIndex + 1} de {len(tasks)}")
		self.scheduleSave()

	def moveTaskHorizontal(self, curIdx, index, direction):
		targetIdx = curIdx + direction
		if self.data["lists"][curIdx]["name"] == "Recorrentes" or (
			0 <= targetIdx < len(self.data["lists"])
			and self.data["lists"][targetIdx]["name"] == "Recorrentes"
		):
			ui.message("Use Ctrl+R para alterar a lista de destino da recorrência.")
			return
		if 0 <= targetIdx < len(self.data["lists"]):
			task = self.getCurrentTasks().pop(index)
			self.listControls[curIdx].Delete(index)

			targetTasks = self.data["lists"][targetIdx]["tasks"]
			targetTasks.append(task)
			sortTasksForList(self.data["lists"][targetIdx])
			newIndex = next(i for i, t in enumerate(targetTasks) if t is task)

			targetListBox = self.listControls[targetIdx]
			targetListBox.Set([formatTaskDisplay(t) for t in targetTasks])

			self._pendingPageChangeTask = (targetIdx, task)
			self.notebook.SetSelection(targetIdx)
			self.setListSelection(targetIdx, newIndex)
			targetListBox.SetFocus()
			playAudioFeedback("move", self.settings.get("soundEnabled", True))
			ui.message(f"Movida para {self.data['lists'][targetIdx]['name']}: {task['text']}")
			self.scheduleSave()

	# --------------------------------------------------------
	# GERENCIAMENTO DE ABAS/LISTAS
	# --------------------------------------------------------

	def addNewList(self):
		curIdx = self.getCurrentListIndex()
		entryDlg = wx.TextEntryDialog(self, "Nome da nova lista:", "Nova Lista")
		if entryDlg.ShowModal() == wx.ID_OK:
			name = entryDlg.GetValue().strip()
			if name:
				if name == "Recorrentes":
					ui.message("O nome 'Recorrentes' é reservado para uma lista protegida.")
				else:
					insertIdx = curIdx + 1
					self.data["lists"].insert(insertIdx, {"name": name, "tasks": []})
					self.rebuildAllPages(selectIndex=insertIdx)
					self.listControls[insertIdx].SetFocus()
					ui.message(f"Lista criada: {name}")
					self.scheduleSave()
		entryDlg.Destroy()

	def renameCurrentList(self):
		curIdx = self.getCurrentListIndex()
		listObj = self.data["lists"][curIdx]
		oldName = listObj["name"]

		if oldName in self.PROTECTED_LISTS:
			ui.message(f"A lista '{oldName}' não pode ser renomeada.")
			return

		entryDlg = wx.TextEntryDialog(self, "Novo nome para a lista:", "Renomear Lista", value=oldName)
		if entryDlg.ShowModal() == wx.ID_OK:
			newName = entryDlg.GetValue().strip()
			if newName and newName != oldName:
				if newName == "Recorrentes":
					ui.message("O nome 'Recorrentes' é reservado para uma lista protegida.")
				else:
					listObj["name"] = newName
					self.notebook.SetPageText(curIdx, newName)
					self.listControls[curIdx].SetName(f"Lista de {newName}")
					ui.message(f"Lista renomeada para: {newName}")
					self.scheduleSave()
		entryDlg.Destroy()

	def moveTab(self, direction):
		curIdx = self.getCurrentListIndex()
		newIdx = curIdx + direction
		if 0 <= newIdx < len(self.data["lists"]):
			listObj = self.data["lists"].pop(curIdx)
			self.data["lists"].insert(newIdx, listObj)
			self.rebuildAllPages(selectIndex=newIdx)
			self.listControls[newIdx].SetFocus()
			playAudioFeedback("move", self.settings.get("soundEnabled", True))
			ui.message(f"Aba {listObj['name']} movida para posição {newIdx + 1}")
			self.scheduleSave()

	def deleteOrClearList(self):
		curIdx = self.getCurrentListIndex()
		listObj = self.data["lists"][curIdx]
		listName = listObj["name"]

		if listName in self.PROTECTED_LISTS:
			confirm = wx.MessageBox(
				f"A lista '{listName}' não pode ser excluída.\nDeseja apagar todas as tarefas dela?",
				"Limpar tarefas",
				wx.YES_NO | wx.ICON_QUESTION | wx.NO_DEFAULT,
				self,
			)
			if confirm == wx.YES:
				listObj["tasks"].clear()
				self.listControls[curIdx].Clear()
				playAudioFeedback("delete", self.settings.get("soundEnabled", True))
				ui.message(f"Todas as tarefas de {listName} foram apagadas.")
				self.scheduleSave()
			return

		confirm = wx.MessageBox(
			f"Deseja realmente excluir a lista '{listName}' e todas as suas tarefas?",
			"Excluir lista",
			wx.YES_NO | wx.ICON_WARNING | wx.NO_DEFAULT,
			self,
		)
		if confirm == wx.YES:
			self.data["lists"].pop(curIdx)
			newIndex = max(0, curIdx - 1)
			self.rebuildAllPages(selectIndex=newIndex)
			if self.listControls:
				self.listControls[newIndex].SetFocus()
			playAudioFeedback("delete", self.settings.get("soundEnabled", True))
			ui.message(f"Lista '{listName}' excluída.")
			self.scheduleSave()

	# --------------------------------------------------------
	# IMPORTAÇÃO E EXPORTAÇÃO
	# --------------------------------------------------------

	def _listNameKey(self, name):
		return "".join(
			char
			for char in unicodedata.normalize("NFD", name).casefold()
			if unicodedata.category(char) != "Mn"
		)

	def _getOrCreateListIndex(self, name):
		nameKey = self._listNameKey(name)
		for index, listObj in enumerate(self.data["lists"]):
			if self._listNameKey(listObj["name"]) == nameKey:
				return index

		if nameKey == "principal":
			name = "Principal"
		elif nameKey == "concluidas":
			name = "Concluídas"
		self.data["lists"].append({"name": name, "tasks": []})
		return len(self.data["lists"]) - 1

	def _addParsedTasks(self, parsed, defaultListIndex):
		addedTasks = []
		changedLists = set()
		hasHeaders = bool(parsed and isinstance(parsed[0], dict) and "tasks" in parsed[0])

		if hasHeaders:
			for parsedList in parsed:
				sourceIndex = self._getOrCreateListIndex(parsedList["name"])
				sourceName = self.data["lists"][sourceIndex]["name"]
				for task in parsedList["tasks"]:
					targetIndex = sourceIndex
					if task.get("completed") and self._listNameKey(sourceName) != "concluidas":
						task["origin_list"] = task.get("origin_list") or sourceName
						targetIndex = self._getOrCreateListIndex("Concluídas")
					self.data["lists"][targetIndex]["tasks"].append(task)
					changedLists.add(targetIndex)
					addedTasks.append((targetIndex, task))
		else:
			for task in parsed:
				self.data["lists"][defaultListIndex]["tasks"].append(task)
				changedLists.add(defaultListIndex)
				addedTasks.append((defaultListIndex, task))

		for listIndex in changedLists:
			sortTasksForList(self.data["lists"][listIndex])
		return addedTasks

	def pasteTasks(self):
		if self.data["lists"][self.getCurrentListIndex()]["name"] == "Recorrentes":
			ui.message(
				"Não é possível criar ou colar tarefas diretamente na lista Recorrentes. "
				"Crie em outra lista e pressione Ctrl+R.",
			)
			return
		parsed = parseMarkdown(api.getClipData())
		curIdx = self.getCurrentListIndex()
		try:
			addedTasks = self._addParsedTasks(parsed, curIdx)
		finally:
			self.scheduleSave()
		if not addedTasks:
			ui.message("Nenhuma tarefa encontrada na área de transferência.")
			return

		targetIdx, selectedTask = addedTasks[0]
		self.rebuildAllPages(selectIndex=targetIdx)
		taskIndex = next(
			index for index, task in enumerate(self.data["lists"][targetIdx]["tasks"]) if task is selectedTask
		)
		self.setListSelection(targetIdx, taskIndex)
		self.listControls[targetIdx].SetFocus()

		playAudioFeedback("move", self.settings.get("soundEnabled", True))
		if len(addedTasks) == 1:
			ui.message(f"Tarefa colada: {selectedTask['text']}")
		else:
			ui.message(f"{len(addedTasks)} tarefas coladas.")

	def exportTasks(self):
		fileDlg = wx.FileDialog(
			self,
			message="Exportar tarefas",
			wildcard="Markdown (*.md)|*.md|Arquivo de Texto (*.txt)|*.txt",
			style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
		)
		if fileDlg.ShowModal() == wx.ID_OK:
			filePath = fileDlg.GetPath()
			try:
				with open(filePath, "w", encoding="utf-8") as f:
					f.write(formatAllListsToMarkdown(self.data["lists"]))
				ui.message("Tarefas exportadas com sucesso!")
			except Exception:
				logHandler.log.error("Erro ao exportar tarefas", exc_info=True)
				ui.message("Erro ao exportar tarefas.")
		fileDlg.Destroy()

	def importTasks(self):
		fileDlg = wx.FileDialog(
			self,
			message="Importar tarefas para a lista atual",
			wildcard="Markdown (*.md)|*.md|Arquivo de Texto (*.txt)|*.txt",
			style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
		)
		if fileDlg.ShowModal() == wx.ID_OK:
			filePath = fileDlg.GetPath()
			try:
				with open(filePath, "r", encoding="utf-8") as f:
					parsed = parseMarkdown(f.read())
				curIdx = self.getCurrentListIndex()
				try:
					addedTasks = self._addParsedTasks(parsed, curIdx)
				finally:
					self.scheduleSave()
				self.rebuildAllPages(selectIndex=curIdx)
				ui.message(f"{len(addedTasks)} tarefas importadas.")
			except Exception:
				logHandler.log.error("Erro ao importar tarefas", exc_info=True)
				ui.message("Erro ao importar arquivo.")
		fileDlg.Destroy()

	def showHelp(self):
		dlg = HelpDialog(self)
		dlg.ShowModal()
		dlg.Destroy()


# ============================================================
# PLUGIN GLOBAL
# ============================================================


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	scriptCategory = "TaskList"

	def __init__(self):
		super().__init__()
		self.activeDialog = None

	# --------------------------------------------------------
	# ATALHOS GLOBAIS
	# --------------------------------------------------------

	@script(
		description="Abre a janela principal do gerenciador de tarefas",
		gesture="kb:NVDA+j",
	)
	def script_openTaskList(self, gesture):
		wx.CallAfter(self.openDialog)

	@script(
		description="Lê em voz alta as tarefas mais recentes da lista principal",
		gesture="kb:NVDA+shift+j",
	)
	def script_readRecentTasks(self, gesture):
		# Se a janela estiver aberta, usa os dados em memória; senão, carrega do disco
		if self.activeDialog is not None:
			data = self.activeDialog.data
			self.activeDialog.runRecurrenceProcessing()
		else:
			data = loadData()
			if processRecurrences(data):
				saveData(data)

		pList = next((taskList for taskList in data["lists"] if taskList["name"] == "Principal"), None)
		tasks = pList["tasks"] if pList else []

		if not tasks:
			ui.message("Lista principal vazia.")
			return

		sortTasksByPriority(tasks)
		count = data.get("settings", {}).get("recentReadCount", 3)
		top = tasks[:count]
		parts = [f"{i}: {formatTaskDisplay(t)}" for i, t in enumerate(top, 1)]
		ui.message(" | ".join(parts))

	@script(
		description="Adiciona uma tarefa na lista Principal, capturando automaticamente o texto selecionado e o contexto da janela ou página ativa",
		gesture="kb:NVDA+alt+j",
	)
	def script_quickAddTask(self, gesture):
		context = captureActiveContext(TaskListDialog)
		wx.CallAfter(self._openQuickAddDialog, context)

	def _openQuickAddDialog(self, context=None):
		context = context or {}
		initialText = context.get("selectedText", "")
		if not initialText.strip():
			initialText = ""
			initialNotes = ""
		else:
			initialNotes = "\n".join(
				note
				for note in (
					f"URL: {context['activeUrl']}" if context.get("activeUrl") else "",
					f"Janela: {context['windowTitle']}" if context.get("windowTitle") else "",
				)
				if note
			)
		activeDialog = self.activeDialog
		parent = activeDialog if activeDialog is not None else gui.mainFrame
		dlg = QuickAddTaskDialog(parent, initialText=initialText, initialNotes=initialNotes)
		popupPrepared = False
		try:
			if activeDialog is None:
				gui.mainFrame.prePopup()
				popupPrepared = True
			dlg.Raise()
			dlg.RequestUserAttention()
			wx.CallAfter(dlg.Raise)
			wx.CallAfter(dlg.taskTextCtrl.SetFocus)

			if dlg.ShowModal() != wx.ID_OK:
				return

			text = dlg.taskTextCtrl.GetValue().strip()
			if not text:
				return
			notesText = dlg.notesTextCtrl.GetValue().strip()

			data = activeDialog.data if activeDialog is not None else loadData()
			pIdx = next(
				(i for i, taskList in enumerate(data["lists"]) if taskList["name"] == "Principal"),
				None,
			)
			if pIdx is None:
				logHandler.log.error("Lista Principal não encontrada ao adicionar tarefa.")
				ui.message("Erro ao adicionar tarefa: lista Principal não encontrada.")
				return

			pList = data["lists"][pIdx]
			newTask = makeTask(text)
			newTask["notes"] = notesText
			pList["tasks"].insert(0, newTask)
			sortTasksByPriority(pList["tasks"])
			if activeDialog is not None:
				activeDialog.listControls[pIdx].Set([formatTaskDisplay(t) for t in pList["tasks"]])
				activeDialog.setListSelection(pIdx, 0)
				if activeDialog.getCurrentListIndex() == pIdx:
					activeDialog.listControls[pIdx].SetFocus()
			saveData(data)

			soundEnabled = data.get("settings", {}).get("soundEnabled", True)
			playAudioFeedback("move", soundEnabled)
			ui.message(f"Adicionada na Principal: {text}")
		finally:
			try:
				dlg.Destroy()
			finally:
				if popupPrepared:
					gui.mainFrame.postPopup()

	# --------------------------------------------------------
	# ABERTURA DA JANELA
	# --------------------------------------------------------

	def openDialog(self):
		if self.activeDialog is not None:
			self.activeDialog.Iconize(False)
			self.activeDialog.Raise()
			self.activeDialog.SetFocus()
			lb = self.activeDialog.getCurrentListBox()
			if lb:
				lb.SetFocus()
			return

		data = loadData()
		dialog = None
		popupPrepared = False
		try:
			dialog = TaskListDialog(gui.mainFrame, data)
			self.activeDialog = dialog
			gui.mainFrame.prePopup()
			popupPrepared = True
			dialog.Raise()
			dialog.RequestUserAttention()
			wx.CallAfter(dialog.Raise)
			lb = dialog.getCurrentListBox()
			if lb:
				wx.CallAfter(lb.SetFocus)
			dialog.ShowModal()
		except Exception:
			logHandler.log.error("Erro no TaskListDialog", exc_info=True)
			ui.message("Erro ao abrir lista de tarefas.")
		finally:
			try:
				if dialog is not None:
					try:
						dialog.flushSave()
					finally:
						if self.activeDialog is dialog:
							self.activeDialog = None
						dialog.Destroy()
			finally:
				if popupPrepared:
					gui.mainFrame.postPopup()

	def terminate(self):
		dialog = self.activeDialog
		try:
			if dialog is not None:
				try:
					dialog.EndModal(wx.ID_CANCEL)
				except Exception:
					logHandler.log.error("Erro ao fechar TaskListDialog durante encerramento", exc_info=True)
				finally:
					dialog.flushSave()
		finally:
			super().terminate()
