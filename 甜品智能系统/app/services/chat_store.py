from __future__ import annotations

from threading import Lock
from typing import List

from langchain_core.messages import BaseMessage


class ChatStore:
    def __init__(self):
        self._lock = Lock()
        self._store: dict[str, List[BaseMessage]] = {}

    def get(self, session_id: str) -> List[BaseMessage]:
        with self._lock:
            return list(self._store.get(session_id, []))

    def set(self, session_id: str, messages: List[BaseMessage]) -> None:
        with self._lock:
            self._store[session_id] = list(messages)


chat_store = ChatStore()
