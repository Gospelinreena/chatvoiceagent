
const API_URL = 'http://localhost:8000/api';
const WS_URL = 'ws://localhost:8000/api/voice';

let token = localStorage.getItem('token');
if (!token) {
    window.location.href = '/templates/index.html';
}

let ws = null;
let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;
let isSending = false;  
let reconnectAttempts = 0;
let maxReconnectAttempts = 5;

function connectWebSocket() {
    if (ws && ws.readyState === WebSocket.OPEN) {
        console.log('WebSocket already connected');
        return;
    }
    
    console.log('Connecting WebSocket...');
    ws = new WebSocket(`${WS_URL}/${token}`);
    
    ws.onopen = () => {
        console.log('WebSocket connected successfully');
        reconnectAttempts = 0;
        const statusEl = document.getElementById('connectionStatus');
        if (statusEl) {
            statusEl.innerHTML = '<span class="status-dot"></span>Connected';
            statusEl.className = 'status connected';
        }
    };
    
    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleMessage(data);
        } catch (e) {
            console.error('Error parsing message:', e);
        }
    };
    
    ws.onclose = (event) => {
        console.log(`WebSocket closed: ${event.code} - ${event.reason}`);
        const statusEl = document.getElementById('connectionStatus');
        if (statusEl) {
            statusEl.innerHTML = '<span class="status-dot"></span>Disconnected';
            statusEl.className = 'status disconnected';
        }
        
        if (reconnectAttempts < maxReconnectAttempts) {
            reconnectAttempts++;
            console.log(`Reconnecting in 3 seconds... (Attempt ${reconnectAttempts}/${maxReconnectAttempts})`);
            setTimeout(connectWebSocket, 3000);
        }
    };
    
    ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        const statusEl = document.getElementById('connectionStatus');
        if (statusEl) {
            statusEl.innerHTML = '<span class="status-dot"></span>Connection Error';
            statusEl.className = 'status disconnected';
        }
    };
}


function handleMessage(data) {
    console.log('Received message type:', data.type);
    
    if (data.type === 'text') {
        addMessage(data.content, data.sender);
    } else if (data.type === 'audio') {
        playAudio(data.audio);
    } else if (data.type === 'info') {
        addMessage(data.message, 'assistant');
    } else if (data.type === 'error') {
        console.error('Server error:', data.message);
        addMessage(`Error: ${data.message}`, 'assistant');
    } else if (data.type === 'pong') {
        console.log('Heartbeat received');
    }
}


function addMessage(text, sender) {
    const container = document.getElementById('chatMessages');
    if (!container) return;
    
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;
    
    const avatar = sender === 'user' ? 'You' : 'AI';
    
    messageDiv.innerHTML = `
        <div class="message-content">
            <div class="message-avatar">${avatar}</div>
            <div class="message-bubble">${escapeHtml(text)}</div>
        </div>
    `;
    
    container.appendChild(messageDiv);
    container.scrollTop = container.scrollHeight;
}


function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}


function playAudio(base64Audio) {
    try {
        let mimeType = 'audio/wav';
        const audioBlob = base64ToBlob(base64Audio, mimeType);
        const audioUrl = URL.createObjectURL(audioBlob);
        const audio = new Audio(audioUrl);
        
        audio.onplay = () => console.log('Audio playing...');
        audio.onended = () => URL.revokeObjectURL(audioUrl);
        audio.onerror = (e) => console.error('Audio playback error:', e);
        
        audio.play().catch(e => console.error('Audio play failed:', e));
    } catch (error) {
        console.error('playAudio error:', error);
    }
}

function base64ToBlob(base64, mimeType) {
    const byteCharacters = atob(base64);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++) {
        byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    return new Blob([byteArray], { type: mimeType });
}

async function toggleRecording() {
    if (isRecording) {
        stopRecording();
    } else {
        await startRecording();
    }
}

async function startRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream);
        audioChunks = [];
        
        mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                audioChunks.push(event.data);
            }
        };
        
        mediaRecorder.onstop = () => {
            const audioBlob = new Blob(audioChunks, { type: 'audio/wav' });
            const reader = new FileReader();
            reader.onloadend = () => {
                const base64Audio = reader.result.split(',')[1];
                if (ws && ws.readyState === WebSocket.OPEN) {
                    ws.send(JSON.stringify({ type: 'audio', audio: base64Audio }));
                    addMessage('🎤 Voice message sent...', 'user');
                }
            };
            reader.readAsDataURL(audioBlob);
            stream.getTracks().forEach(track => track.stop());
        };
        
        mediaRecorder.start(100);
        isRecording = true;
        
        const recordBtn = document.getElementById('recordBtn');
        if (recordBtn) {
            recordBtn.classList.add('recording');
            const btnText = recordBtn.querySelector('.btn-text');
            if (btnText) btnText.textContent = 'Recording...';
        }
        
        setTimeout(() => {
            if (isRecording) stopRecording();
        }, 15000);
        
    } catch (error) {
        console.error('Microphone error:', error);
        alert('Microphone access required. Please check your permissions.');
    }
}

function stopRecording() {
    if (mediaRecorder && isRecording) {
        mediaRecorder.stop();
        isRecording = false;
        
        const recordBtn = document.getElementById('recordBtn');
        if (recordBtn) {
            recordBtn.classList.remove('recording');
            const btnText = recordBtn.querySelector('.btn-text');
            if (btnText) btnText.textContent = 'Start Recording';
        }
    }
}

function sendTextMessage() {
    if (isSending) return;
    
    const input = document.getElementById('textInput');
    if (!input) return;
    
    const text = input.value.trim();
    if (!text) return;
    
    isSending = true;
    
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'text', content: text }));
        console.log('Text message sent:', text);
    } else {
        addMessage('Connection lost. Please wait...', 'assistant');
    }
    
    input.value = '';
    
    setTimeout(() => {
        isSending = false;
    }, 500);
}

function sendSuggestion(question) {
    console.log('Suggestion clicked:', question);
    const input = document.getElementById('textInput');
    if (input) {
        input.value = question;
        sendTextMessage();
    }
}

function logout() {
    console.log('Logging out...');
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.close();
    }
    localStorage.removeItem('token');
    window.location.href = '/templates/index.html';
}

function startHeartbeat() {
    setInterval(() => {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'ping' }));
        }
    }, 30000);
}


let isInitialized = false;

function initialize() {
    if (isInitialized) return;
    isInitialized = true;
    
    console.log('Initializing chat...');
    connectWebSocket();
    startHeartbeat();
    
    const sendBtn = document.getElementById('sendTextBtn');
    const textInput = document.getElementById('textInput');
    const recordBtn = document.getElementById('recordBtn');
    const logoutBtn = document.getElementById('logoutBtn');
    
    if (sendBtn) {
        const newSendBtn = sendBtn.cloneNode(true);
        sendBtn.parentNode.replaceChild(newSendBtn, sendBtn);
        newSendBtn.addEventListener('click', sendTextMessage);
    }
    
    if (textInput) {
        const newTextInput = textInput.cloneNode(true);
        textInput.parentNode.replaceChild(newTextInput, textInput);
        newTextInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                sendTextMessage();
            }
        });
    }
    
    if (recordBtn) {
        const newRecordBtn = recordBtn.cloneNode(true);
        recordBtn.parentNode.replaceChild(newRecordBtn, recordBtn);
        newRecordBtn.addEventListener('click', toggleRecording);
    }
    
    if (logoutBtn) {
        const newLogoutBtn = logoutBtn.cloneNode(true);
        logoutBtn.parentNode.replaceChild(newLogoutBtn, logoutBtn);
        newLogoutBtn.addEventListener('click', logout);
    }
    
    window.sendSuggestion = sendSuggestion;
    window.logout = logout;
    window.toggleRecording = toggleRecording;
    window.sendTextMessage = sendTextMessage;
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initialize);
} else {
    initialize();
}