import api
import textInfos


def captureActiveContext(taskListDialogClass):
	focusObject = api.getFocusObject()
	treeInterceptor = getattr(focusObject, "treeInterceptor", None)
	selectedText = ""

	for textInfoObject in (focusObject, treeInterceptor):
		if textInfoObject is None:
			continue
		try:
			textInfo = textInfoObject.makeTextInfo(textInfos.POSITION_SELECTION)
			selectedText = " ".join(textInfo.text.split())
		except (AttributeError, NotImplementedError, RuntimeError, ValueError):
			continue
		if selectedText:
			break

	if not selectedText.strip():
		return {"selectedText": "", "windowTitle": "", "activeUrl": ""}

	foreground = api.getForegroundObject()
	windowTitle = (getattr(foreground, "name", "") or "").strip()
	if isinstance(foreground, taskListDialogClass):
		windowTitle = ""

	activeUrl = ""
	documentIdentifier = getattr(treeInterceptor, "documentConstantIdentifier", "")
	if isinstance(documentIdentifier, str) and documentIdentifier.startswith(("http://", "https://")):
		activeUrl = documentIdentifier

	if not activeUrl:
		currentObject = focusObject
		for _ in range(6):
			if currentObject is None:
				break
			try:
				accessibleObject = getattr(currentObject, "IAccessibleObject", None)
				accValue = getattr(accessibleObject, "accValue", None)
				value = accValue(0) if callable(accValue) else ""
				if isinstance(value, str) and value.startswith(("http://", "https://")):
					activeUrl = value
					break
			except Exception:
				pass
			try:
				currentObject = getattr(currentObject, "parent", None)
			except Exception:
				break

	return {
		"selectedText": selectedText,
		"windowTitle": windowTitle,
		"activeUrl": activeUrl,
	}
