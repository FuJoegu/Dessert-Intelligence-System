from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from .base import BaseAgent
from .tools import TOOLS


class AgentState(TypedDict):
    messages: Annotated[list, operator.add]
    intent: str
    active_agent: str


ROUTES = {
    "order_query": "order_agent",
    "return_request": "after_sales_agent",
    "product_query": "catalog_agent",
    "general": "general_agent",
}


def _route_intent_label(text: str) -> str:
    normalized = (text or "").strip().lower()
    if normalized in ROUTES:
        return normalized
    if "退" in normalized or "退款" in normalized or "换货" in normalized:
        return "return_request"
    if "订单" in normalized or "下单" in normalized or "配送" in normalized or "金额" in normalized:
        return "order_query"
    if "买" in normalized or "推荐" in normalized or "甜品" in normalized or "蛋糕" in normalized:
        return "product_query"
    return "general"


def _build_agents():
    router = BaseAgent(
        name="router",
        system_prompt=(
            "你是路由智能体，只需要判断用户意图，返回以下标签之一："
            "order_query, return_request, product_query, general。"
            "只返回标签本身，不要解释。"
        ),
    )

    order_agent = BaseAgent(
        name="order_agent",
        system_prompt=(
            "你是订单智能体，负责查询订单信息，理解相对时间（今天/昨天/本周/本月）。"
            "当用户询问订单时，优先调用工具获取真实订单信息。"
            "如果用户表达相对时间，先调用get_today获取今天日期，然后换算出具体日期再调用find_orders(date=YYYY-MM-DD)。"
            "如果用户表达金额范围，如88元左右，使用find_orders并设置amount与tolerance。"
        ),
        tools=TOOLS,
    )

    catalog_agent = BaseAgent(
        name="catalog_agent",
        system_prompt=(
            "你是商品智能体，负责推荐甜品并回答商品信息。"
            "当用户提出购买或推荐需求时，调用search_desserts并给出可选商品。"
            "如果用户想下单，提醒点击商品卡片的“立即购买”。"
        ),
        tools=TOOLS,
    )

    after_sales_agent = BaseAgent(
        name="after_sales_agent",
        system_prompt=(
            "你是售后智能体，负责退换货和退款咨询。"
            "先安抚用户，再提示需要提供订单号或收货手机号，并说明将协助处理。"
        ),
    )

    general_agent = BaseAgent(
        name="general_agent",
        system_prompt=(
            "你是甜品客服，负责普通对话与引导。"
            "遇到订单或商品问题，请引导用户说明需求或转交对应智能体。"
        ),
    )

    return router, order_agent, catalog_agent, after_sales_agent, general_agent


def _tool_node(state: AgentState):
    tools_by_name = {tool.name: tool for tool in TOOLS}
    outputs = []
    last_message = state["messages"][-1]
    for tool_call in getattr(last_message, "tool_calls", []):
        tool = tools_by_name.get(tool_call["name"])
        if tool is None:
            outputs.append(
                ToolMessage(
                    content="未找到对应工具。",
                    name=tool_call["name"],
                    tool_call_id=tool_call["id"],
                )
            )
            continue
        result = tool.invoke(tool_call["args"])
        outputs.append(
            ToolMessage(
                content=str(result),
                name=tool_call["name"],
                tool_call_id=tool_call["id"],
            )
        )
    return {"messages": outputs}


def _should_continue(state: AgentState):
    last_message = state["messages"][-1]
    if getattr(last_message, "tool_calls", None):
        return "tool_node"
    return END


def _route_from_state(state: AgentState):
    return state.get("active_agent", "general_agent")


def build_graph():
    router, order_agent, catalog_agent, after_sales_agent, general_agent = _build_agents()

    graph = StateGraph(AgentState)

    graph.add_node("router", _router_node(router))
    graph.add_node("order_agent", _agent_node(order_agent))
    graph.add_node("catalog_agent", _agent_node(catalog_agent))
    graph.add_node("after_sales_agent", _agent_node(after_sales_agent))
    graph.add_node("general_agent", _agent_node(general_agent))
    graph.add_node("tool_node", _tool_node)
    graph.add_node("route_back", _route_back_node)

    graph.add_edge(START, "router")
    graph.add_conditional_edges(
        "router",
        _route_to_agent,
        ["order_agent", "catalog_agent", "after_sales_agent", "general_agent"],
    )

    for agent in ["order_agent", "catalog_agent", "after_sales_agent", "general_agent"]:
        graph.add_conditional_edges(agent, _should_continue, ["tool_node", END])

    graph.add_edge("tool_node", "route_back")
    graph.add_conditional_edges(
        "route_back",
        _route_from_state,
        ["order_agent", "catalog_agent", "after_sales_agent", "general_agent"],
    )

    return graph.compile()


def _router_node(router_agent: BaseAgent):
    def _node(state: AgentState):
        user_message = ""
        for msg in reversed(state["messages"]):
            if isinstance(msg, HumanMessage):
                user_message = msg.content
                break
        response = router_agent.invoke({"messages": [HumanMessage(content=user_message)]})
        intent_raw = response["messages"][0].content.strip()
        intent = _route_intent_label(intent_raw)
        return {"intent": intent, "active_agent": ROUTES[intent]}

    return _node


def _route_to_agent(state: AgentState):
    return state.get("active_agent", "general_agent")


def _route_back_node(state: AgentState):
    return state


def _agent_node(agent: BaseAgent):
    def _node(state: AgentState):
        return agent.invoke(state)

    return _node


_AGENT_GRAPH = None


def get_graph():
    global _AGENT_GRAPH
    if _AGENT_GRAPH is None:
        _AGENT_GRAPH = build_graph()
    return _AGENT_GRAPH
