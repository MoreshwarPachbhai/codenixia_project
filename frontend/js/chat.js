let sessionId =
    sessionStorage.getItem('codenixia_session_id') ||
    (() => {
        const id = 'session_' + Math.random().toString(36).substring(2, 10);
        sessionStorage.setItem('codenixia_session_id', id);
        return id;
    })();

const chatBox = document.getElementById('chat-box');
const userInput = document.getElementById('user-input');
const sendBtn = document.getElementById('send-btn');
const clearChatBtn = document.getElementById('clear-chat-btn');
const agentTelemetryTitle = document.getElementById('agent-telemetry-title');
const agentTelemetryStep = document.getElementById('agent-telemetry-step');

let isSending = false;
let stepTimer = null;

function setAgentTelemetry(statusLabel, detailLabel, isThinking = false) {
    if (agentTelemetryTitle) agentTelemetryTitle.textContent = statusLabel;
    if (agentTelemetryStep) agentTelemetryStep.textContent = detailLabel;
    if (typeof window.setAssistantOrbState === 'function') {
        window.setAssistantOrbState(isThinking ? 'thinking' : 'idle');
    }
}

function startAgentThinkingSteps() {
    const steps = [
        'Searching course catalog & tuition rules...',
        'Verifying certification & refund policy...',
        'Synthesizing grounded response...',
    ];
    let idx = 0;
    setAgentTelemetry('Agent Active', steps[0], true);
    stepTimer = setInterval(() => {
        idx = (idx + 1) % steps.length;
        setAgentTelemetry('Agent Active', steps[idx], true);
    }, 950);
}

function stopAgentThinkingSteps(summaryText = 'Ready · Grounded in Codenixia catalog') {
    if (stepTimer) {
        clearInterval(stepTimer);
        stepTimer = null;
    }
    setAgentTelemetry('Agent Ready', summaryText, false);
}

function appendMessage(text, senderClass, options = {}) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${senderClass}`;

    if (options.isTyping) {
        const dots = document.createElement('div');
        dots.className = 'typing-dots';
        dots.innerHTML = '<span></span><span></span><span></span>';
        msgDiv.appendChild(dots);
    } else {
        const textNode = document.createElement('div');
        textNode.textContent = text;
        msgDiv.appendChild(textNode);

        if (senderClass === 'bot' && options.showApplyAction) {
            const actionRow = document.createElement('div');
            actionRow.className = 'message-action-row';

            const applyBtn = document.createElement('button');
            applyBtn.type = 'button';
            applyBtn.className = 'msg-mini-btn';
            applyBtn.textContent = 'Open Lead Form →';
            applyBtn.addEventListener('click', () => {
                const drawer = document.getElementById('rufus-drawer');
                if (drawer) drawer.classList.remove('active');
                const applySection = document.getElementById('apply');
                if (applySection) applySection.scrollIntoView({ behavior: 'smooth' });
                setTimeout(() => document.getElementById('lead-name')?.focus(), 350);
            });

            actionRow.appendChild(applyBtn);
            msgDiv.appendChild(actionRow);
        }
    }

    chatBox.appendChild(msgDiv);
    chatBox.scrollTop = chatBox.scrollHeight;
    return msgDiv;
}

async function sendChatMessage() {
    if (isSending) return;
    const message = userInput.value.trim();
    if (!message) return;

    isSending = true;
    sendBtn.disabled = true;
    userInput.disabled = true;

    appendMessage(message, 'user');
    userInput.value = '';

    startAgentThinkingSteps();
    const loadingEl = appendMessage('', 'bot loading', { isTyping: true });

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: sessionId, message }),
        });

        let data = {};
        try {
            data = await response.json();
        } catch {
            data = {};
        }

        loadingEl.remove();

        if (response.ok) {
            const replyText = data.bot_reply || 'No response returned.';
            const mentionsApply = /lead\s*(capture\s*)?form|apply|enroll|counselor|inquiry/i.test(replyText);
            appendMessage(replyText, 'bot', { showApplyAction: mentionsApply });
            stopAgentThinkingSteps('Answered · Grounded in business_info.md');
        } else {
            appendMessage(data.detail || 'Unable to reach Codenixia Assistant right now.', 'bot');
            stopAgentThinkingSteps('Ready · Waiting for your next question');
        }
    } catch {
        loadingEl.remove();
        appendMessage('Network error. Please check your connection and try again.', 'bot');
        stopAgentThinkingSteps('Connection issue · Retry when ready');
    } finally {
        isSending = false;
        sendBtn.disabled = false;
        userInput.disabled = false;
        userInput.focus();
    }
}

if (clearChatBtn) {
    clearChatBtn.addEventListener('click', () => {
        sessionId = 'session_' + Math.random().toString(36).substring(2, 10);
        sessionStorage.setItem('codenixia_session_id', sessionId);
        chatBox.innerHTML = '';
        appendMessage(
            'New session started. Ask me about Codenixia courses, curriculum, fees, certification, career support, or our 7-day refund policy.',
            'bot'
        );
        stopAgentThinkingSteps('New session · Grounded in Codenixia catalog');
    });
}

if (sendBtn && userInput) {
    sendBtn.addEventListener('click', sendChatMessage);
    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendChatMessage();
        }
    });
}
