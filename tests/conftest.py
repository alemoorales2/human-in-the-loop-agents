"""The tests cover the deterministic part of each project and never call Azure."""
import importlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

os.environ.setdefault("FOUNDRY_ENDPOINT", "https://example.services.ai.azure.com")
os.environ.setdefault("FOUNDRY_PROJECT", "example")
os.environ.setdefault("MODEL_DEPLOYMENT", "gpt-4.1-mini")


@pytest.fixture
def load(monkeypatch):
    """Import a module from one project. Module names repeat across projects, so the cache is isolated."""
    names = {p.stem for p in ROOT.glob("*/*.py") if p.parent.name != "tests"}

    def _load(project: str, module: str):
        for name in names:
            sys.modules.pop(name, None)
        monkeypatch.syspath_prepend(str(ROOT / project))
        return importlib.import_module(module)

    yield _load
    for name in names:
        sys.modules.pop(name, None)


class FakeOpenAI:
    """Replays a list of prepared responses and records what the application sends."""

    def __init__(self, responses):
        self._responses = iter(responses)
        self.sent = []
        self.conversations = self
        self.responses = _Responses(self)

    def create(self, **kwargs):
        return type("Conversation", (), {"id": "conv-test"})()


class _Responses:
    def __init__(self, parent):
        self.parent = parent

    def create(self, **kwargs):
        self.parent.sent.append(kwargs)
        return next(self.parent._responses)


def item(**fields):
    return type("Item", (), fields)()


def response(output=(), text=""):
    return item(output=list(output), output_text=text, usage=item(total_tokens=10))


def call(name, arguments):
    return item(type="function_call", name=name, arguments=arguments, call_id="call-1")
