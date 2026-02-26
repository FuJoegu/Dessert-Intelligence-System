from __future__ import annotations

from uuid import uuid4

from flask import Blueprint, jsonify, request
from langchain_core.messages import AIMessage, HumanMessage

from ..agents.graph import get_graph
from ..services.chat_store import chat_store


chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/api/chat", methods=["POST"])
def chat_api():
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()
    if not message:
        return jsonify({"error": "message required"}), 400

    session_id = payload.get("session_id") or str(uuid4())
    history = chat_store.get(session_id)
    history.append(HumanMessage(content=message))

    if _needs_human_support(message):
        reply = "您好，我是人工客服小美，请问您有需要帮助的吗！"
        history.append(AIMessage(content=reply))
        chat_store.set(session_id, history)
        return jsonify({"session_id": session_id, "reply": reply}), 200

    try:
        graph = get_graph()
        state = graph.invoke({"messages": history, "intent": "", "active_agent": ""})
        chat_store.set(session_id, state["messages"])

        reply = ""
        for msg in reversed(state["messages"]):
            if isinstance(msg, AIMessage):
                reply = msg.content
                break
    except Exception as exc:
        message = str(exc)
        if "does not support tools" in message:
            reply = "当前模型不支持工具调用，请配置支持工具的模型到 OLLAMA_TOOL_MODEL。"
        elif "model" in message and "not found" in message:
            reply = "模型未找到，请检查 OLLAMA_MODEL 或 OLLAMA_TOOL_MODEL 是否已拉取。"
        else:
            reply = "客服系统暂时不可用，请稍后再试。"
        return jsonify({"session_id": session_id, "reply": reply}), 200

    return jsonify({"session_id": session_id, "reply": reply})


def _needs_human_support(text: str) -> bool:
    keywords = [
        "人工客服",
        "转人工",
        "人工服务",
        "真人客服",
        "人工坐席",
        "客服人工",
        "人工",
    ]
    return any(key in text for key in keywords)
