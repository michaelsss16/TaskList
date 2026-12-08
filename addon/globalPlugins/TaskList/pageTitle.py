import html
import http.client
import re
import urllib.error
import urllib.request


def fetchPageTitle(url):
	try:
		request = urllib.request.Request(
			url,
			headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NVDA-TaskList/1.0"},
		)
		with urllib.request.urlopen(request, timeout=4) as response:
			htmlBytes = response.read(65536)
			charset = response.headers.get_content_charset() or "utf-8"
	except (http.client.HTTPException, urllib.error.URLError, TimeoutError, OSError, ValueError):
		return ""

	try:
		htmlText = htmlBytes.decode(charset, errors="replace")
	except LookupError:
		htmlText = htmlBytes.decode("utf-8", errors="replace")

	match = re.search(r"<title\b[^>]*>(.*?)</title\s*>", htmlText, re.IGNORECASE | re.DOTALL)
	if not match:
		return ""
	return " ".join(html.unescape(match.group(1)).split())
