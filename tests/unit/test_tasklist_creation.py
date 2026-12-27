from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PLUGIN_SOURCE_PATH = ROOT / "addon" / "globalPlugins" / "TaskList" / "__init__.py"


def load_plugin_source():
	return PLUGIN_SOURCE_PATH.read_text(encoding="utf-8")
