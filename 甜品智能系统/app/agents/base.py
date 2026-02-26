import os
from dataclasses import dataclass
from typing import Sequence

from flask import current_app, has_app_context
from langchain_core.messages import SystemMessage
from langchain_ollama import ChatOllama


@dataclass
class BaseAgent:
    name: str
    system_prompt: str
    tools: Sequence | None = None

    def _get_config(self, key: str, default: str) -> str:
        if has_app_context():
            value = current_app.config.get(key)
            if value:
                return value
        return os.environ.get(key, default)

    def _build_model(self):
        model_key = "OLLAMA_TOOL_MODEL" if self.tools else "OLLAMA_MODEL"
        default_model = "qwen2.5:3b" if self.tools else "deepseek-r1:1.5b"
        model = ChatOllama(
            model=self._get_config(model_key, default_model),
            base_url=self._get_config("OLLAMA_BASE_URL", "http://localhost:11434"),
            temperature=0.2,
        )
        if self.tools:
            model = model.bind_tools(list(self.tools))
        return model

    def invoke(self, state):
        model = self._build_model()
        messages = [SystemMessage(content=self.system_prompt)] + state["messages"]
        return {"messages": [model.invoke(messages)]}
