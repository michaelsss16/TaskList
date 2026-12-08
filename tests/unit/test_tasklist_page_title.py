import email.message
import importlib.util
import urllib.error
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "addon" / "globalPlugins" / "TaskList" / "pageTitle.py"
SPEC = importlib.util.spec_from_file_location("tasklist_page_title", MODULE_PATH)
pageTitle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pageTitle)


class FakeResponse:
	def __init__(self, content, contentType):
		self.content = content
		self.readSize = None
		self.headers = email.message.Message()
		self.headers["Content-Type"] = contentType

	def __enter__(self):
		return self

	def __exit__(self, excType, excValue, traceback):
		return False

	def read(self, size):
		self.readSize = size
		return self.content[:size]


class TestTaskListPageTitle(unittest.TestCase):
	def test_fetches_and_normalizes_page_title_with_declared_charset(self):
		response = FakeResponse(
			"<html><TITLE>  Café &amp;   Tarefas\n Ativas </TITLE></html>".encode("iso-8859-1"),
			"text/html; charset=iso-8859-1",
		)
		url = "https://example.com/tasks"

		with patch.object(pageTitle.urllib.request, "urlopen", return_value=response) as urlopen:
			result = pageTitle.fetchPageTitle(url)

		self.assertEqual(result, "Café & Tarefas Ativas")
		self.assertEqual(response.readSize, 65536)
		request = urlopen.call_args.args[0]
		self.assertEqual(request.full_url, url)
		self.assertEqual(
			request.get_header("User-agent"),
			"Mozilla/5.0 (Windows NT 10.0; Win64; x64) NVDA-TaskList/1.0",
		)
		self.assertEqual(urlopen.call_args.kwargs["timeout"], 4)

	def test_returns_no_title_for_http_errors_or_missing_title(self):
		url = "https://example.com/private"
		httpError = urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
		with patch.object(pageTitle.urllib.request, "urlopen", side_effect=httpError):
			self.assertEqual(pageTitle.fetchPageTitle(url), "")

		response = FakeResponse(b"<html><body>No title</body></html>", "text/html; charset=utf-8")
		with patch.object(pageTitle.urllib.request, "urlopen", return_value=response):
			self.assertEqual(pageTitle.fetchPageTitle(url), "")

	def test_falls_back_to_utf8_for_unknown_charset(self):
		response = FakeResponse("<title>Página inicial</title>".encode(), "text/html; charset=unknown")
		with patch.object(pageTitle.urllib.request, "urlopen", return_value=response):
			self.assertEqual(pageTitle.fetchPageTitle("https://example.com"), "Página inicial")


if __name__ == "__main__":
	unittest.main()
