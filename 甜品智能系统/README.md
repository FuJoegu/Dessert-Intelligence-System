# 甜品智能系统（阶段一）

## 启动

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

访问 `http://127.0.0.1:5000/`

## 当前功能
- 甜品糕点：新增甜品信息、上传图片、下单并填写收货信息
- 订单中心：查看下单时间、配送地址、购买金额
- 奶茶饮料模块：预留入口（未实现）
- 超级智能客服：LangGraph 多智能体客服（订单查询、商品推荐、售后咨询）

## 智能客服依赖
1. 安装并启动 Ollama
2. 拉取模型 `qwen2.5vl:3b`

可选环境变量：
- `OLLAMA_BASE_URL`（默认 `http://localhost:11434`）
- `OLLAMA_MODEL`（默认 `deepseek-r1:1.5b`）
- `OLLAMA_TOOL_MODEL`（默认 `qwen2.5:3b`，用于订单/商品工具调用）
- `TIMEZONE`（默认 `Asia/Shanghai`）
