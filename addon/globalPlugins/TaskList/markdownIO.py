import re
import unicodedata
from datetime import datetime
from urllib.parse import urlsplit


PRIORITY_SUFFIXES = {
	0: "",
	1: " [Baixa]",
	2: " [Média]",
	3: " [Alta]",
}

_TASK_PATTERN = re.compile(r"^\s*-\s+\[([ xX])\]\s*(.*?)\s*$")
_HEADER_PATTERN = re.compile(r"^\s*#\s+(.+?)\s*$")
_QUOTE_PATTERN = re.compile(r"^\s*>\s?(.*)$")
_PRIORITY_PATTERN = re.compile(r"\s+\[(baixa|m[eé]dia|alta)\]\s*$", re.IGNORECASE)
_MARKDOWN_LINK_START_PATTERN = re.compile(r"\[([^\]]*)\]\(")
_DIRECT_URL_PATTERN = re.compile(r"(?<![\w])(?:https?://|www\.)[^\s<>]+", re.IGNORECASE)
_URL_PREFIX_PATTERN = re.compile(r"^(?:https?://|www\.)", re.IGNORECASE)
_TRAILING_URL_PUNCTUATION = ".,;:]\"'!?"


def makeTask(
	text,
	priority=0,
	notes="",
	created_at=None,
	completed_at=None,
	origin_list=None,
	completed=False,
	recurrence=None,
	recurrence_source_id=None,
):
	if created_at is None:
		created_at = datetime.now().strftime("%d/%m/%Y %H:%M")
	return {
		"text": text,
		"priority": priority,
		"notes": notes,
		"created_at": created_at,
		"completed_at": completed_at,
		"origin_list": origin_list,
		"completed": completed,
		"recurrence": recurrence,
		"recurrence_source_id": (str(recurrence_source_id) if recurrence_source_id is not None else None),
	}


def _cleanTaskUrl(url):
	url = url.strip()
	while url and url[-1] in _TRAILING_URL_PUNCTUATION:
		url = url[:-1]
	while url.endswith(")") and url.count(")") > url.count("("):
		url = url[:-1]
	while url.endswith("]"):
		url = url[:-1]

	if not _URL_PREFIX_PATTERN.match(url):
		return ""
	if url.casefold().startswith("www."):
		url = f"https://{url}"

	try:
		if not urlsplit(url).hostname:
			return ""
	except ValueError:
		return ""
	return url


def _getMarkdownLinkEnd(text, urlStart):
	parenthesisDepth = 0
	for index in range(urlStart, len(text)):
		char = text[index]
		if char.isspace() or char in "<>":
			return None
		if char == "(":
			parenthesisDepth += 1
		elif char == ")":
			if parenthesisDepth == 0:
				return index
			parenthesisDepth -= 1
	return None


def _normalizedTaskUrl(url):
	parts = urlsplit(url)
	return f"{parts.scheme.casefold()}://{parts.netloc.casefold()}{parts.path}{'?' + parts.query if parts.query else ''}{'#' + parts.fragment if parts.fragment else ''}"


def extractTaskLinks(task):
	"""Extrai links da tarefa, mantendo a ordem entre título e notas."""
	links = []
	seenUrls = set()

	for source, value in (("Título", task.get("text", "")), ("Notas", task.get("notes", ""))):
		text = str(value or "")
		markdownLinks = []
		markdownRanges = []

		for match in _MARKDOWN_LINK_START_PATTERN.finditer(text):
			urlStart = match.end()
			urlEnd = _getMarkdownLinkEnd(text, urlStart)
			if urlEnd is None:
				continue
			url = _cleanTaskUrl(text[urlStart:urlEnd])
			if not url:
				continue
			markdownLinks.append((match.start(), urlEnd + 1, match.group(1).strip(), url))
			markdownRanges.append((match.start(), urlEnd + 1))

		matches = list(markdownLinks)
		for match in _DIRECT_URL_PATTERN.finditer(text):
			if any(start <= match.start() < end for start, end in markdownRanges):
				continue
			url = _cleanTaskUrl(match.group())
			if url:
				matches.append((match.start(), match.end(), "", url))

		for _, _, label, url in sorted(matches, key=lambda item: item[0]):
			normalizedUrl = _normalizedTaskUrl(url)
			if normalizedUrl in seenUrls:
				continue
			seenUrls.add(normalizedUrl)
			links.append({"url": url, "label": label, "source": source})

	return links


def _normalizedListName(name):
	return "".join(
		char for char in unicodedata.normalize("NFD", name).casefold() if unicodedata.category(char) != "Mn"
	)


def formatTaskToMarkdown(task, isCompleted=False):
	status = "x" if isCompleted else " "
	text = str(task.get("text", ""))
	text += PRIORITY_SUFFIXES.get(task.get("priority", 0), "")
	lines = [f"- [{status}] {text}"]
	notes = task.get("notes", "")
	if notes:
		lines.extend(f"> {line}" for line in str(notes).splitlines())
	return "\n".join(lines)


def formatListToMarkdown(listObj):
	isCompletedList = _normalizedListName(listObj["name"]) == "concluidas"
	taskLines = [
		formatTaskToMarkdown(task, isCompletedList or task.get("completed", False))
		for task in listObj.get("tasks", [])
	]
	return f"# {listObj['name']}\n\n" + "\n".join(taskLines)


def formatAllListsToMarkdown(lists):
	return "\n\n".join(formatListToMarkdown(listObj) for listObj in lists)


def _makeTaskFromLine(line):
	match = _TASK_PATTERN.match(line)
	if match:
		completed = match.group(1).casefold() == "x"
		text = match.group(2).strip()
	else:
		text = line.strip()
		text = re.sub(r"^(?:[-*+]\s+|\d+[.)]\s+)", "", text)
		completed = False

	if not text:
		return None

	priority = 0
	priorityMatch = _PRIORITY_PATTERN.search(text)
	if priorityMatch:
		priorityName = priorityMatch.group(1).casefold()
		priority = {"baixa": 1, "média": 2, "media": 2, "alta": 3}[priorityName]
		text = text[: priorityMatch.start()].rstrip()

	return makeTask(text, priority=priority, completed=completed)


def parseMarkdown(rawText):
	rawText = str(rawText or "").replace("\r\n", "\n").replace("\r", "\n")
	lines = rawText.split("\n")
	hasHeaders = any(_HEADER_PATTERN.match(line) for line in lines)

	if hasHeaders:
		lists = []
		currentList = None
		currentTask = None
		currentTaskNotes = None
		for line in lines:
			headerMatch = _HEADER_PATTERN.match(line)
			if headerMatch:
				name = headerMatch.group(1).strip()
				if name:
					currentList = {"name": name, "tasks": []}
					lists.append(currentList)
				currentTask = None
				currentTaskNotes = None
				continue
			if currentList is None:
				continue
			if not line.strip():
				currentTask = None
				currentTaskNotes = None
				continue
			quoteMatch = _QUOTE_PATTERN.match(line)
			if quoteMatch:
				if currentTask is not None:
					currentTaskNotes.append(quoteMatch.group(1))
					currentTask["notes"] = "\n".join(currentTaskNotes)
				continue
			task = _makeTaskFromLine(line)
			if task is not None:
				currentList["tasks"].append(task)
				currentTask = task
				currentTaskNotes = []
		return lists

	tasks = []
	currentTask = None
	currentTaskNotes = None
	for line in lines:
		if not line.strip():
			currentTask = None
			currentTaskNotes = None
			continue
		quoteMatch = _QUOTE_PATTERN.match(line)
		if quoteMatch:
			if currentTask is not None:
				currentTaskNotes.append(quoteMatch.group(1))
				currentTask["notes"] = "\n".join(currentTaskNotes)
			continue
		task = _makeTaskFromLine(line)
		if task is not None:
			tasks.append(task)
			currentTask = task
			currentTaskNotes = []
	return tasks
