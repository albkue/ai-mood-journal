"""External LLM topic modeling must be opt-in (journal text leaves the system)."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import topic_modeler as tm


def _build(monkeypatch, **env):
    for key in ("TOPIC_MODELER_TYPE", "ALLOW_EXTERNAL_LLM"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    tm.reset_topic_modeler()
    try:
        return tm.get_topic_modeler()
    finally:
        tm.reset_topic_modeler()


def test_default_is_gensim(monkeypatch):
    assert isinstance(_build(monkeypatch), tm.GensimLDATopicModeler)


def test_llm_without_opt_in_falls_back_to_gensim(monkeypatch):
    modeler = _build(monkeypatch, TOPIC_MODELER_TYPE="llm")
    assert isinstance(modeler, tm.GensimLDATopicModeler)


def test_llm_with_opt_in_false_falls_back_to_gensim(monkeypatch):
    modeler = _build(monkeypatch, TOPIC_MODELER_TYPE="llm", ALLOW_EXTERNAL_LLM="false")
    assert isinstance(modeler, tm.GensimLDATopicModeler)


def test_llm_with_opt_in_uses_llm(monkeypatch):
    modeler = _build(monkeypatch, TOPIC_MODELER_TYPE="llm", ALLOW_EXTERNAL_LLM="true")
    assert isinstance(modeler, tm.LLMTopicModeler)
