from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import httpx
import os
import asyncio

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MODAL_CHAT_URL = os.environ.get(
    "MODAL_CHAT_URL",
    "https://yjcha--steered-chat-api-chat-endpoint.modal.run"
)

MODAL_WARMUP_URL = os.environ.get(
    "MODAL_WARMUP_URL",
    "https://yjcha--steered-chat-api-warmup-endpoint.modal.run"
)


@app.get("/", response_class=HTMLResponse)
async def home():
    return """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Steered Chat Test</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, sans-serif;
            max-width: 700px;
            margin: 20px auto;
            padding: 20px;
            background: #f5f5f5;
        }
        h1 { color: #333; }
        .controls {
            background: white;
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 15px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        select, input { padding: 8px; font-size: 14px; }
        #messages {
            background: white;
            height: 450px;
            overflow-y: auto;
            padding: 15px;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            margin-bottom: 15px;
        }
        .msg {
            padding: 10px 14px;
            margin: 8px 0;
            border-radius: 12px;
            max-width: 75%;
            line-height: 1.5;
        }
        .user {
            background: #007bff;
            color: white;
            margin-left: auto;
        }
        .ai {
            background: #f1f1f1;
            color: #333;
        }
        .meta { font-size: 11px; color: #999; margin-bottom: 4px; }
        #input-area {
            display: flex;
            gap: 10px;
            background: white;
            padding: 15px;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        #input {
            flex: 1;
            padding: 10px;
            font-size: 14px;
            border: 1px solid #ddd;
            border-radius: 6px;
        }
        button {
            padding: 10px 20px;
            background: #007bff;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
        }
        button:disabled {
            background: #ccc;
            cursor: not-allowed;
        }
        .loading {
            color: #999;
            font-style: italic;
        }
        #status {
            font-size: 12px;
            color: #666;
            margin-bottom: 10px;
        }
    </style>
</head>
<body>
    <h1>🧠 Steered LLM Chat</h1>
    
    <div id="status">⚪ Initializing...</div>
    
    <div class="controls">
        <label>Condition:
            <select id="condition">
                <option value="baseline">Baseline</option>
                <option value="happiness">Happiness +</option>
                <option value="meaning">Meaning +</option>
                <option value="richness" selected>Richness +</option>
            </select>
        </label>
        <label style="margin-left: 15px;">Coeff:
            <input type="number" id="coeff" value="2.0" step="0.5" min="0" max="5" style="width: 60px;">
        </label>
        <button onclick="resetChat()" style="margin-left: 15px; background: #6c757d;">New Chat</button>
    </div>
    
    <div id="messages"></div>
    
    <div id="input-area">
        <input id="input" placeholder="Type your message..." onkeypress="if(event.key==='Enter') sendMessage();" />
        <button id="send" onclick="sendMessage()">Send</button>
    </div>
    
    <script>
        let history = [];
        let isWarm = false;
        
        // 페이지 로드 시 즉시 warmup 호출
        async function warmup() {
            document.getElementById('status').textContent = '🔄 Warming up Modal (cold start ~60s)...';
            try {
                const response = await fetch('/api/warmup', { method: 'POST' });
                if (response.ok) {
                    isWarm = true;
                    document.getElementById('status').textContent = '🟢 Ready';
                } else {
                    document.getElementById('status').textContent = '🟡 Warmup failed, but you can try';
                }
            } catch (e) {
                document.getElementById('status').textContent = '🟡 Warmup error: ' + e.message;
            }
        }
        warmup();
        
        function addMessage(role, text, meta = '') {
            const div = document.createElement('div');
            div.className = 'msg ' + role;
            if (meta) {
                div.innerHTML = '<div class="meta">' + meta + '</div>' + text;
            } else {
                div.textContent = text;
            }
            document.getElementById('messages').appendChild(div);
            div.scrollIntoView();
            return div;
        }
        
        function resetChat() {
            history = [];
            document.getElementById('messages').innerHTML = '';
        }
        
        async function sendMessage() {
            const input = document.getElementById('input');
            const msg = input.value.trim();
            if (!msg) return;
            
            const condition = document.getElementById('condition').value;
            const coeff = parseFloat(document.getElementById('coeff').value);
            
            addMessage('user', msg);
            history.push({role: 'user', content: msg});
            
            input.value = '';
            input.disabled = true;
            document.getElementById('send').disabled = true;
            
            const startTime = Date.now();
            const loadingDiv = addMessage('ai', isWarm ? 'Thinking...' : 'Thinking (may take 60s if cold)...', condition + ' (coeff=' + coeff + ')');
            loadingDiv.classList.add('loading');
            
            try {
                const response = await fetch('/api/chat', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        messages: history,
                        condition: condition,
                        coeff: coeff
                    })
                });
                
                const data = await response.json();
                const elapsed = ((Date.now() - startTime) / 1000).toFixed(1);
                
                loadingDiv.remove();
                
                if (data.error) {
                    addMessage('ai', 'Error: ' + data.error + ' (took ' + elapsed + 's)');
                } else {
                    addMessage('ai', data.response, condition + ' (coeff=' + coeff + ', ' + elapsed + 's)');
                    history.push({role: 'assistant', content: data.response});
                    isWarm = true;
                    document.getElementById('status').textContent = '🟢 Warm';
                }
            } catch (e) {
                loadingDiv.remove();
                addMessage('ai', 'Connection error: ' + e.message);
            }
            
            input.disabled = false;
            document.getElementById('send').disabled = false;
            input.focus();
        }
    </script>
</body>
</html>
"""


@app.post("/api/chat")
async def chat(request: Request):
    """Modal chat endpoint 호출 (timeout 5분)"""
    data = await request.json()
    
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            response = await client.post(
                MODAL_CHAT_URL,
                json={
                    "messages": data.get("messages", []),
                    "condition": data.get("condition", "baseline"),
                    "coeff": data.get("coeff", 2.0),
                    "max_new_tokens": 200,
                }
            )
            return response.json()
        except httpx.TimeoutException:
            return {"error": "Modal timeout (>5min). Try again."}
        except Exception as e:
            return {"error": str(e)}


@app.post("/api/warmup")
async def warmup():
    """Modal container를 미리 깨워놓기"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            response = await client.post(MODAL_WARMUP_URL)
            return response.json()
        except Exception as e:
            return {"error": str(e)}


@app.get("/health")
async def health():
    return {"status": "ok", "modal_url": MODAL_CHAT_URL}
