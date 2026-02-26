(() => {
    const messagesEl = document.getElementById("chat-messages");
    const formEl = document.getElementById("chat-form");
    const inputEl = document.getElementById("chat-input");

    if (!messagesEl || !formEl || !inputEl) {
        return;
    }

    const API_URL = "/api/chat";
    let sessionId = localStorage.getItem("chatSessionId") || "";

    const normalizeText = (value) => {
        return (value || "")
            .replace(/\r\n/g, "\n")
            .replace(/\n{2,}/g, "\n")
            .replace(/[ \t]+\n/g, "\n")
            .replace(/\n[ \t]+/g, "\n")
            .trim();
    };

    const appendMessage = (role, text) => {
        const bubble = document.createElement("div");
        bubble.className = `chat-message ${role}`;
        bubble.textContent = normalizeText(text);
        messagesEl.appendChild(bubble);
        messagesEl.scrollTop = messagesEl.scrollHeight;
    };

    const initWelcome = () => {
        if (messagesEl.children.length === 0) {
            appendMessage("bot", "你好，我是甜品智能客服，请问需要查询订单还是推荐甜品？");
        }
    };

    const sendMessage = async (text) => {
        appendMessage("user", text);

        try {
            const response = await fetch(API_URL, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: text, session_id: sessionId }),
            });
            const data = await response.json();
            if (data.session_id) {
                sessionId = data.session_id;
                localStorage.setItem("chatSessionId", sessionId);
            }
            appendMessage("bot", data.reply || "抱歉，我暂时无法回答，请稍后再试。");
        } catch (err) {
            appendMessage("bot", "网络异常，请稍后再试。");
        }
    };

    formEl.addEventListener("submit", async (event) => {
        event.preventDefault();
        const text = inputEl.value.trim();
        if (!text) return;

        inputEl.value = "";
        await sendMessage(text);
    });

    document.querySelectorAll("[data-quick]").forEach((button) => {
        button.addEventListener("click", () => {
            const text = button.getAttribute("data-quick");
            if (!text) return;
            sendMessage(text);
        });
    });

    initWelcome();
})();
