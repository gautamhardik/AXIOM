// frontend/app.js

// Global chart registry for strict lifecycle management (Spec Section 8)
const chartRegistry = new Map();

function getSessionId() {
    let sid = localStorage.getItem('analytics_session_id');
    if (!sid) {
        sid = 'sess_' + Math.random().toString(36).substring(2, 11);
        localStorage.setItem('analytics_session_id', sid);
    }
    return sid;
}

function resetSession() {
    const sid = 'sess_' + Math.random().toString(36).substring(2, 11);
    localStorage.setItem('analytics_session_id', sid);
    return sid;
}

function attachDrillDown(config) {
    if (!config || !config.options) return config;
    if (!config.options.onClick) {
        config.options.onClick = (event, elements, chart) => {
            if (elements && elements.length > 0) {
                const idx = elements[0].index;
                const label = chart.data.labels ? chart.data.labels[idx] : null;
                if (label) {
                    if (/^[A-Z]{2}$/.test(label)) {
                        submitSampleQuery(`Show seller performance in ${label}`);
                    } else if (/^[a-z_]+$/.test(label)) {
                        submitSampleQuery(`Show review scores for category ${label}`);
                    } else if (/^\d{4}-\d{2}$/.test(label)) {
                        submitSampleQuery(`Show revenue in ${label}`);
                    }
                }
            }
        };
    }
    return config;
}

function renderChart(canvasId, config) {
    if (!config) return null;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    if (chartRegistry.has(canvasId)) {
        chartRegistry.get(canvasId).destroy();
        chartRegistry.delete(canvasId);
    }

    const enhancedConfig = attachDrillDown(config);
    const ctx = canvas.getContext('2d');
    const chart = new Chart(ctx, enhancedConfig);
    chartRegistry.set(canvasId, chart);
    return chart;
}

// Global state for toggling alternative charts in chat
const chatQueryState = new Map();

document.addEventListener('DOMContentLoaded', () => {
    loadPinnedDashboard();

    const clearBtn = document.getElementById('quick-clear-btn');
    if (clearBtn) {
        clearBtn.addEventListener('click', () => {
            resetSession();
            const history = document.getElementById('chat-history');
            history.innerHTML = `
                <div class="message-row bot">
                    <div class="avatar bot-avatar">🤖</div>
                    <div class="message-bubble bot-bubble">
                        <p class="bot-text">Chat cleared & session reset. What else would you like to analyze?</p>
                    </div>
                </div>
            `;
        });
    }
});

function submitSampleQuery(queryText) {
    const input = document.getElementById('query-input');
    input.value = queryText;
    document.getElementById('chat-form').dispatchEvent(new Event('submit'));
}

async function handleSend(event) {
    if (event) event.preventDefault();
    const input = document.getElementById('query-input');
    const query = input.value.trim();
    if (!query) return;

    input.value = '';
    const sendBtn = document.getElementById('send-btn');
    sendBtn.disabled = true;

    appendUserMessage(query);
    const typingId = appendTypingIndicator();

    try {
        const response = await fetch('/api/chat/query', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                query,
                session_id: getSessionId()
            })
        });

        removeTypingIndicator(typingId);

        if (!response.ok) {
            appendErrorMessage(`Server returned error status ${response.status}`);
            return;
        }

        const data = await response.json();
        appendBotResponse(query, data);
    } catch (err) {
        console.error('Chat error:', err);
        removeTypingIndicator(typingId);
        appendErrorMessage('Network error while contacting the analytics backend.');
    } finally {
        sendBtn.disabled = false;
        input.focus();
    }
}

function appendUserMessage(text) {
    const history = document.getElementById('chat-history');
    const row = document.createElement('div');
    row.className = 'message-row user';
    row.innerHTML = `
        <div class="avatar user-avatar">U</div>
        <div class="message-bubble user-bubble">
            <p>${escapeHtml(text)}</p>
        </div>
    `;
    history.appendChild(row);
    scrollToBottom();
}

function appendTypingIndicator() {
    const id = 'typing-' + Date.now();
    const history = document.getElementById('chat-history');
    const row = document.createElement('div');
    row.id = id;
    row.className = 'message-row bot';
    row.innerHTML = `
        <div class="avatar bot-avatar">🤖</div>
        <div class="message-bubble bot-bubble">
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        </div>
    `;
    history.appendChild(row);
    scrollToBottom();
    return id;
}

function removeTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

function appendErrorMessage(msg) {
    const history = document.getElementById('chat-history');
    const row = document.createElement('div');
    row.className = 'message-row bot';
    row.innerHTML = `
        <div class="avatar bot-avatar">⚠️</div>
        <div class="message-bubble bot-bubble" style="border-color: #fca5a5; background: #fff5f5;">
            <p style="color: #b91c1c; font-size: 0.9rem;">${escapeHtml(msg)}</p>
        </div>
    `;
    history.appendChild(row);
    scrollToBottom();
}

function appendBotResponse(query, res) {
    const history = document.getElementById('chat-history');
    const row = document.createElement('div');
    row.className = 'message-row bot';

    const uniqueId = 'chart-' + Date.now() + '-' + Math.floor(Math.random() * 1000);

    // Save query state for alternative chart toggle and pinning
    chatQueryState.set(uniqueId, {
        query: query,
        data: res.data || [],
        primarySpec: res.chart,
        altSpec: res.alternative_chart,
        currentView: 'primary',
        insight: res.insight || '',
        chartType: res.chart_type || ''
    });

    let chartHtml = '';
    if (res.chart) {
        chartHtml = `
            <div class="chart-card-main">
                <div class="chart-header-row">
                    <div class="chart-title-group">
                        <h4>Visualization</h4>
                        <span class="chart-badge">${res.chart_type ? res.chart_type.toUpperCase() : 'CHART'}</span>
                    </div>
                    <div class="chart-toolbar">
                        ${res.alternative_chart ? `
                            <button class="btn-sm btn-toggle" onclick="toggleAlternativeChart('${uniqueId}')">
                                ⇄ Alt View
                            </button>
                        ` : ''}
                        <button class="btn-sm btn-pin" onclick="pinChartFromChat('${uniqueId}')">
                            📌 Pin to Dashboard
                        </button>
                    </div>
                </div>
                <div class="chart-canvas-container">
                    <canvas id="${uniqueId}"></canvas>
                </div>
                ${res.chart_justification ? `<p class="chart-justification">${escapeHtml(res.chart_justification)}</p>` : ''}
            </div>
        `;
    }

    let insightHtml = '';
    if (res.insight) {
        insightHtml = `
            <div class="insight-box">
                <span class="insight-icon">💡</span>
                <span>${escapeHtml(res.insight)}</span>
            </div>
        `;
    }

    row.innerHTML = `
        <div class="avatar bot-avatar">🤖</div>
        <div class="message-bubble bot-bubble">
            ${chartHtml}
            ${insightHtml}
        </div>
    `;

    history.appendChild(row);

    if (res.chart) {
        renderChart(uniqueId, res.chart);
    }

    scrollToBottom();
}

function toggleAlternativeChart(uniqueId) {
    const state = chatQueryState.get(uniqueId);
    if (!state || !state.altSpec) return;

    if (state.currentView === 'primary') {
        renderChart(uniqueId, state.altSpec);
        state.currentView = 'alt';
    } else {
        renderChart(uniqueId, state.primarySpec);
        state.currentView = 'primary';
    }
}

async function pinChartFromChat(uniqueId) {
    const state = chatQueryState.get(uniqueId);
    if (!state || !state.primarySpec) return;

    const payload = {
        title: state.query,
        query: state.query,
        chart_spec: state.currentView === 'primary' ? state.primarySpec : state.altSpec,
        raw_data: state.data,
        insight: state.insight
    };

    try {
        const res = await fetch('/api/dashboard/charts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            loadPinnedDashboard();
        }
    } catch (e) {
        console.error('Failed to pin chart:', e);
    }
}

// Pinned Dashboard Lifecycle
async function loadPinnedDashboard() {
    const container = document.getElementById('pinned-charts-container');
    try {
        const response = await fetch('/api/dashboard/charts');
        const json = await response.json();
        const charts = json.data || [];

        if (charts.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"></path>
                    </svg>
                    <p>No charts pinned yet</p>
                    <span>Click "📌 Pin to Dashboard" on any query result to track it here.</span>
                </div>
            `;
            return;
        }

        container.innerHTML = '';
        charts.forEach(item => {
            const card = document.createElement('div');
            card.className = 'pinned-card';
            card.id = `pinned-card-${item.id}`;

            card.innerHTML = `
                <div class="pinned-card-header">
                    <div class="pinned-card-title">${escapeHtml(item.title || item.query)}</div>
                    <div class="card-actions">
                        <button class="icon-btn" onclick="refreshPinnedChart(${item.id})" title="Refresh & Diff Check">
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-1.19"></path>
                            </svg>
                        </button>
                        <button class="icon-btn delete" onclick="deletePinnedChart(${item.id})" title="Unpin Chart">
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <polyline points="3 6 5 6 21 6"></polyline>
                                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                            </svg>
                        </button>
                    </div>
                </div>
                <div id="diff-badge-${item.id}"></div>
                <p class="pinned-insight">${escapeHtml(item.insight || '')}</p>
                <div class="pinned-canvas-wrapper">
                    <canvas id="pinned-canvas-${item.id}"></canvas>
                </div>
                <div class="pinned-meta">Pinned: ${new Date(item.created_at).toLocaleDateString()}</div>
            `;

            container.appendChild(card);

            if (item.chart_spec) {
                renderChart(`pinned-canvas-${item.id}`, item.chart_spec);
            }
        });
    } catch (e) {
        console.error('Failed to load dashboard:', e);
    }
}

async function refreshPinnedChart(id) {
    const card = document.getElementById(`pinned-card-${id}`);
    if (card) card.style.opacity = '0.6';

    try {
        const res = await fetch(`/api/dashboard/charts/${id}/refresh`, { method: 'POST' });
        const data = await res.json();
        if (data.status === 'SUCCESS') {
            const badgeContainer = document.getElementById(`diff-badge-${id}`);
            if (data.significant) {
                badgeContainer.innerHTML = `<span class="diff-badge">⚡ Significant Shift Detected</span>`;
            } else {
                badgeContainer.innerHTML = '';
            }

            if (data.chart) {
                renderChart(`pinned-canvas-${id}`, data.chart);
            }

            const p = card.querySelector('.pinned-insight');
            if (p) p.innerText = data.insight || '';
        }
    } catch (e) {
        console.error('Error refreshing chart:', e);
    } finally {
        if (card) card.style.opacity = '1';
    }
}

async function deletePinnedChart(id) {
    try {
        const res = await fetch(`/api/dashboard/charts/${id}`, { method: 'DELETE' });
        if (res.ok) {
            const canvasId = `pinned-canvas-${id}`;
            if (chartRegistry.has(canvasId)) {
                chartRegistry.get(canvasId).destroy();
                chartRegistry.delete(canvasId);
            }
            loadPinnedDashboard();
        }
    } catch (e) {
        console.error('Error deleting pinned chart:', e);
    }
}

function scrollToBottom() {
    const history = document.getElementById('chat-history');
    if (history) {
        history.scrollTop = history.scrollHeight;
    }
}

function escapeHtml(str) {
    if (!str) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}
