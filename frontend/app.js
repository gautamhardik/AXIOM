// frontend/app.js
// PISTA — Premium AI Business Analytics Copilot
// Google Stitch Design Approved Implementation

const chartRegistry = new Map();
const syncChannel = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('pista_sync_bus') : null;

if (syncChannel) {
    syncChannel.onmessage = (event) => {
        if (event.data && event.data.type === 'DASHBOARD_UPDATED') {
            loadPinnedDashboard();
        } else if (event.data && event.data.type === 'SESSION_RESET') {
            renderWelcomeScreen();
        }
    };
}

// Global Online/Offline Network Listener
window.addEventListener('offline', () => {
    const statusText = document.querySelector('.status-text');
    const statusDot = document.querySelector('.status-indicator-dot');
    if (statusText) statusText.textContent = 'Offline (Reconnecting…)';
    if (statusDot) statusDot.style.background = '#DC2626';
});

window.addEventListener('online', () => {
    const statusText = document.querySelector('.status-text');
    const statusDot = document.querySelector('.status-indicator-dot');
    if (statusText) statusText.textContent = 'Olist Connected';
    if (statusDot) statusDot.style.background = 'var(--semantic-green)';
});

// Editorial & Precise Chart.js Standards (Warm Editorial Theme)
Chart.defaults.color = '#8C877D';
Chart.defaults.font.family = "'Inter', -apple-system, sans-serif";
Chart.defaults.font.size = 11;

const STITCH_CHART_DEFAULTS = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
        legend: { display: false },
        tooltip: {
            backgroundColor: '#FFFFFF',
            titleColor: '#1C1917',
            bodyColor: '#57534E',
            borderColor: '#E5E3DA',
            borderWidth: 1,
            padding: 10,
            cornerRadius: 6,
            titleFont: { family: "'Inter', sans-serif", size: 12, weight: '600' },
            bodyFont: { family: "'Roboto Mono', monospace", size: 11 },
            displayColors: false,
            boxPadding: 4,
            animation: { duration: 150 }
        }
    },
    scales: {
        x: {
            grid: { color: '#ECEAE2', drawBorder: false },
            ticks: { color: '#8C877D', font: { size: 11 } }
        },
        y: {
            grid: { color: '#ECEAE2', drawBorder: false },
            ticks: { color: '#8C877D', font: { size: 11 } }
        }
    },
    animation: {
        duration: 250,
        easing: 'easeOutQuart'
    }
};

const STITCH_COLORS = {
    primary: '#C96442',
    green: '#16A34A',
    red: '#DC2626',
    amber: '#D97706',
    slate: '#8C877D'
};

function getSessionId() {
    let sid = localStorage.getItem('pista_stitch_sid');
    if (!sid) {
        sid = 'pista_' + Math.random().toString(36).substring(2, 11);
        localStorage.setItem('pista_stitch_sid', sid);
    }
    return sid;
}

function resetSession() {
    const sid = 'pista_' + Math.random().toString(36).substring(2, 11);
    localStorage.setItem('pista_stitch_sid', sid);
    return sid;
}

function startNewChat() {
    resetSession();
    closeHistoryDrawer();
    renderWelcomeScreen();
}

function toggleHistoryDrawer() {
    const drawer = document.getElementById('history-drawer');
    if (drawer) drawer.classList.toggle('open');
}

function closeHistoryDrawer() {
    const drawer = document.getElementById('history-drawer');
    if (drawer) drawer.classList.remove('open');
}

function submitUserQuery(queryText) {
    const input = document.getElementById('query-input');
    input.value = queryText;
    closeHistoryDrawer();
    handleSend();
}

// Auto-expand input & keydown handling
const queryInput = document.getElementById('query-input');
if (queryInput) {
    queryInput.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    });

    queryInput.addEventListener('input', function() {
        this.style.height = 'auto';
        this.style.height = Math.min(this.scrollHeight, 120) + 'px';
    });
}

// Global Theme Switcher (Obsidian Dark vs Warm Light)
function initTheme() {
    const saved = localStorage.getItem('axiom_theme') || 'light';
    document.documentElement.setAttribute('data-theme', saved);
    updateThemeIcon(saved);
}

function toggleTheme() {
    const current = document.documentElement.getAttribute('data-theme') || 'light';
    const next = current === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('axiom_theme', next);
    updateThemeIcon(next);
}

function updateThemeIcon(theme) {
    const btn = document.getElementById('theme-toggle-btn');
    if (!btn) return;
    btn.innerHTML = theme === 'dark' 
        ? '<i data-lucide="sun" size="17"></i>' 
        : '<i data-lucide="moon" size="17"></i>';
    btn.title = theme === 'dark' ? 'Switch to Warm Light Theme' : 'Switch to Obsidian Dark Theme';
    lucide.createIcons();
}

// Global Accessibility & Power Shortcuts: Ctrl+K, Ctrl+/, Ctrl+N, Escape
window.addEventListener('keydown', (e) => {
    // Escape: Close all drawers
    if (e.key === 'Escape') {
        closeHistoryDrawer();
        const pinnedDrawer = document.getElementById('pinned-dashboard-drawer');
        if (pinnedDrawer && pinnedDrawer.classList.contains('open')) {
            pinnedDrawer.classList.remove('open');
        }
        if (queryInput) queryInput.focus();
    }
    
    // Ctrl+K / Cmd+K: Focus Query Composer
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (queryInput) {
            queryInput.focus();
            queryInput.select();
        }
    }

    // Ctrl+/ / Cmd+/: Toggle Pinned Dashboard Drawer
    if ((e.ctrlKey || e.metaKey) && e.key === '/') {
        e.preventDefault();
        togglePinnedDashboardDrawer();
    }

    // Ctrl+N / Cmd+N: New Chat
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'n') {
        e.preventDefault();
        startNewChat();
    }
});

document.addEventListener('click', (e) => {
    const pinnedDrawer = document.getElementById('pinned-dashboard-drawer');
    const historyDrawer = document.getElementById('history-drawer');
    
    // Check if clicked outside pinned drawer and not on toggle button
    if (pinnedDrawer && pinnedDrawer.classList.contains('open')) {
        const isClickInside = pinnedDrawer.contains(e.target);
        const isTrigger = e.target.closest && e.target.closest('[onclick*="togglePinnedDashboardDrawer"]');
        if (!isClickInside && !isTrigger) {
            pinnedDrawer.classList.remove('open');
        }
    }

    // Check if clicked outside history drawer and not on toggle button
    if (historyDrawer && historyDrawer.classList.contains('open')) {
        const isClickInside = historyDrawer.contains(e.target);
        const isTrigger = e.target.closest && e.target.closest('[onclick*="toggleHistoryDrawer"]');
        if (!isClickInside && !isTrigger) {
            historyDrawer.classList.remove('open');
        }
    }

    // Dismiss any open chart context popover if clicked outside
    const activePopover = document.querySelector('.chart-context-popover');
    if (activePopover && !activePopover.contains(e.target) && !e.target.closest('canvas')) {
        activePopover.remove();
    }
});

document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeAllChartPopovers();
    }
});

// AXIOM Screen 1: Empty Chat / Welcome State
function renderWelcomeScreen() {
    const scroll = document.getElementById('conversation-scroll');
    scroll.innerHTML = `
        <div class="welcome-stage">
            <div class="welcome-sparkle-hero">✦</div>
            <h1 class="welcome-heading">AXIOM</h1>
            <p class="welcome-subtext" style="font-weight: 500; letter-spacing: -0.01em; color: var(--accent-primary); margin-bottom: 4px;">
                Ask. Analyze. Understand.
            </p>
            <p class="welcome-subtext" style="font-size: 13px; max-width: 580px; margin-bottom: 24px;">
                An AI-powered analytical copilot for exploring, reasoning over, and understanding business data.
            </p>

            <div class="welcome-suggestions-grid">
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">REVENUE & GROWTH</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('Show monthly revenue trends across 2017 and 2018')">
                        <div class="pill-header">
                            <i data-lucide="trending-up" size="14"></i>
                            <span class="pill-title">Monthly revenue trends</span>
                        </div>
                        <span class="pill-sub">Full multi-year sales trajectory</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Which product categories generate the most revenue?')">
                        <div class="pill-header">
                            <i data-lucide="bar-chart-3" size="14"></i>
                            <span class="pill-title">Top grossing product categories</span>
                        </div>
                        <span class="pill-sub">Ranked revenue contributors</span>
                    </button>
                </div>
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">LOGISTICS & SLAS</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('How slow are deliveries in Rio compared to Sao Paulo?')">
                        <div class="pill-header">
                            <i data-lucide="truck" size="14"></i>
                            <span class="pill-title">Regional delivery speeds</span>
                        </div>
                        <span class="pill-sub">Compare RJ vs SP delay rates</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Which regions are lagging behind in on-time delivery?')">
                        <div class="pill-header">
                            <i data-lucide="alert-triangle" size="14"></i>
                            <span class="pill-title">Carrier delay bottlenecks</span>
                        </div>
                        <span class="pill-sub">States with lowest SLA adherence</span>
                    </button>
                </div>
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">MERCHANTS & CSAT</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('Who are the rockstar merchants driving the most sales?')">
                        <div class="pill-header">
                            <i data-lucide="users" size="14"></i>
                            <span class="pill-title">Top performing sellers</span>
                        </div>
                        <span class="pill-sub">Revenue volume and speed ratings</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Do sellers with faster delivery get better reviews?')">
                        <div class="pill-header">
                            <i data-lucide="star" size="14"></i>
                            <span class="pill-title">Delivery speed vs CSAT</span>
                        </div>
                        <span class="pill-sub">Spearman statistical correlation</span>
                    </button>
                </div>
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">FINANCIALS</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('Give me a quick rundown of our payment methods breakdown please')">
                        <div class="pill-header">
                            <i data-lucide="credit-card" size="14"></i>
                            <span class="pill-title">Payment method breakdown</span>
                        </div>
                        <span class="pill-sub">Credit card, boleto, voucher shares</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Show monthly orders and average review score together for 2017')">
                        <div class="pill-header">
                            <i data-lucide="layers" size="14"></i>
                            <span class="pill-title">Dual-axis volume & score</span>
                        </div>
                        <span class="pill-sub">Surge impact on customer satisfaction</span>
                    </button>
                </div>
            </div>
        </div>
    `;
    lucide.createIcons();
}

async function handleSend() {
    const input = document.getElementById('query-input');
    const query = input.value.trim();
    if (!query) return;

    input.value = '';
    input.style.height = 'auto';
    const sendBtn = document.getElementById('send-btn');
    sendBtn.disabled = true;

    // Remove welcome screen if active
    const welcome = document.querySelector('.welcome-stage');
    if (welcome) welcome.remove();

    // 1. Render User Message Bubble
    appendUserTurn(query);

    // 2. Render Loading/Thinking Turn
    const indicatorId = appendAnalyzingTurn();

    try {
        // Automatic retry wrapper with exponential backoff
        async function fetchWithRetry(url, options, maxRetries = 2) {
            let attempt = 0;
            while (attempt <= maxRetries) {
                try {
                    const res = await fetch(url, options);
                    if (res.ok) return res;
                    // If 5xx server error, retry
                    if (res.status >= 500 && attempt < maxRetries) {
                        attempt++;
                        await new Promise(r => setTimeout(r, attempt * 600));
                        continue;
                    }
                    return res;
                } catch (e) {
                    if (attempt < maxRetries) {
                        attempt++;
                        await new Promise(r => setTimeout(r, attempt * 600));
                        continue;
                    }
                    throw e;
                }
            }
        }

        // Use Streaming SSE Endpoint with backoff and a 35-second abort timeout for complex LLM plans
        let response = null;
        const abortCtrl = new AbortController();
        const streamTimeout = setTimeout(() => abortCtrl.abort(), 35000);

        try {
            response = await fetchWithRetry('/api/chat/stream', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query, session_id: getSessionId() }),
                signal: abortCtrl.signal
            });
        } catch (streamErr) {
            console.warn('Stream connection failed or timed out, falling back to direct query:', streamErr);
            response = null;
        } finally {
            clearTimeout(streamTimeout);
        }

        if (!response || !response.ok || !response.body) {
            // Fallback to standard /api/chat/query if streaming is unavailable
            const fbResp = await fetchWithRetry('/api/chat/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query, session_id: getSessionId() })
            });
            removeElement(indicatorId);
            const data = await fbResp.json();
            renderAITurn(query, data);
            updateHistoryDrawer(query);
            return;
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let artifactData = null;
        let currentEvent = 'message';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop(); // keep trailing partial line

            for (const line of lines) {
                if (line.startsWith('event:')) {
                    currentEvent = line.substring(6).trim();
                } else if (line.startsWith('data:')) {
                    const rawData = line.substring(5).trim();
                    if (!rawData) continue;
                    try {
                        const parsed = JSON.parse(rawData);
                        if (currentEvent === 'thinking') {
                            const indicator = document.getElementById(indicatorId);
                            if (indicator) {
                                const txt = indicator.querySelector('.analyzing-bubble span:last-child');
                                if (txt) txt.textContent = parsed.stage || 'Analyzing…';
                            }
                        } else if (currentEvent === 'token_start') {
                            const indicator = document.getElementById(indicatorId);
                            if (indicator && !indicator.querySelector('.streaming-insight-text')) {
                                indicator.innerHTML = `
                                    <div class="ai-turn-row">
                                        <div class="ai-sparkle-badge" aria-hidden="true">✦</div>
                                        <div class="ai-message-body">
                                            <div class="streaming-insight-text" style="color: var(--text-primary); font-size: 14px; line-height: 1.6; margin-bottom: 8px;"></div>
                                        </div>
                                    </div>
                                `;
                            }
                        } else if (currentEvent === 'token') {
                            const indicator = document.getElementById(indicatorId);
                            if (indicator) {
                                const stEl = indicator.querySelector('.streaming-insight-text');
                                if (stEl && parsed.text) {
                                    stEl._rawBuffer = (stEl._rawBuffer || '') + parsed.text;
                                    // Strip <think>...</think> and unclosed <think> during live stream
                                    let display = stEl._rawBuffer;
                                    display = display.replace(/<think>[\s\S]*?<\/think>/gi, '');
                                    display = display.replace(/<think>[\s\S]*/gi, 'Analyzing analytical drivers…');
                                    // If text starts with un-tagged thinking monologue before **1. Executive Finding
                                    const headerMatch = display.match(/(?:\*\*1\.\s*Executive Finding|\*\*Executive Finding|1\.\s*Executive Finding)/i);
                                    if (headerMatch) {
                                        const hIdx = display.indexOf(headerMatch[0]);
                                        if (hIdx > 0 && !display.includes('<think>')) {
                                            display = display.substring(hIdx);
                                        }
                                    } else if (!display.includes('**1.') && display.length > 50 && (display.toLowerCase().includes('we need to') || display.toLowerCase().includes('let\'s craft') || display.toLowerCase().includes('provide executive'))) {
                                        display = 'Synthesizing verified analytical findings…';
                                    }
                                    display = display.replace(/^[*\s]*Analyze the User's Request[\s\S]*?(?=(\*\*1\.|\*\*Executive Finding|\bExecutive Finding))/i, '');
                                    stEl.innerHTML = `${escapeHtml(display.trim())}<span class="streaming-cursor"></span>`;
                                    scrollToBottom();
                                }
                            }
                        } else if (currentEvent === 'artifact') {
                            artifactData = parsed;
                        }
                    } catch (e) {
                        // ignore unparseable partial chunk
                    }
                }
            }
        }

        removeElement(indicatorId);
        if (artifactData) {
            renderAITurn(query, artifactData);
            updateHistoryDrawer(query);
        } else {
            // If artifact event wasn't captured, fallback to direct query with retry
            const fallbackResp = await fetchWithRetry('/api/chat/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query, session_id: getSessionId() })
            });
            const fbData = await fallbackResp.json();
            renderAITurn(query, fbData);
            updateHistoryDrawer(query);
        }

    } catch (err) {
        console.error('Chat stream error:', err);
        removeElement(indicatorId);
        appendRefusalTurn(
            query,
            "I couldn't complete that analysis.",
            "A network or service connection failure occurred while contacting the analytics backend."
        );
    } finally {
        sendBtn.disabled = false;
        input.focus();
    }
}

function appendUserTurn(query) {
    const scroll = document.getElementById('conversation-scroll');
    const turn = document.createElement('div');
    turn.className = 'chat-turn';
    const encodedText = encodeURIComponent(query);
    turn.innerHTML = `
        <div class="user-turn-row">
            <div class="user-message-bubble">${escapeHtml(query)}</div>
        </div>
        <div class="turn-action-row user-align">
            <button class="turn-copy-btn" data-copy-text="${encodedText}" onclick="copyTurnTextToClipboard(this)" title="Copy message">
                <i data-lucide="copy" size="12"></i>
                <span class="copy-btn-text">Copy</span>
            </button>
        </div>
    `;
    scroll.appendChild(turn);
    lucide.createIcons();
    scrollToBottom();
}

function appendAnalyzingTurn() {
    const id = 'analyzing-' + Date.now();
    const scroll = document.getElementById('conversation-scroll');
    const turn = document.createElement('div');
    turn.id = id;
    turn.className = 'chat-turn';
    turn.setAttribute('role', 'status');
    turn.setAttribute('aria-live', 'polite');
    turn.innerHTML = `
        <div class="ai-turn-row">
            <div class="ai-sparkle-badge" aria-hidden="true">✦</div>
            <div class="analyzing-bubble">
                <div class="analyzing-spinner-ring" aria-hidden="true">
                    <div class="analyzing-ring-outer"></div>
                    <div class="analyzing-ring-dot"></div>
                </div>
                <span class="analyzing-stage-label">Formulating analytical execution plan…</span>
            </div>
        </div>
    `;
    scroll.appendChild(turn);
    scrollToBottom();
    return id;
}

function removeElement(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

// Global registry for raw tabular data
window._turnDataRegistry = window._turnDataRegistry || new Map();

// Master Render: AI Turn matching Stitch Screens + Tables + Drilldown + SQL
function renderAITurn(query, responseData) {
    const scroll = document.getElementById('conversation-scroll');
    const turn = document.createElement('div');
    turn.className = 'chat-turn';

    // Conversational Greeting, Clarification Card, or Pure Conversational Response
    const isConversational = (responseData.query_context && (
        responseData.query_context.agent === 'GreetingHandler' || 
        responseData.query_context.agent === 'ClarificationEngine' ||
        (responseData.query_context.agent === 'LLMAgent' && (!responseData.data || responseData.data.length === 0) && !responseData.chart)
    )) || ((!responseData.data || responseData.data.length === 0) && !responseData.chart && responseData.insight);

    if (isConversational) {
        const showOptions = Boolean(responseData.query_context && responseData.query_context.options && responseData.query_context.options.length > 0);
        const options = showOptions ? responseData.query_context.options : [];
        const encodedInsight = encodeURIComponent(responseData.insight || '');
        turn.innerHTML = `
            <div class="ai-turn-row">
                <div class="ai-sparkle-badge">✦</div>
                <div class="ai-message-body">
                    <div class="conversational-refusal-card" style="border-left: 3px solid var(--accent-primary);">
                        <div class="refusal-explanation-text" style="color: var(--text-primary); line-height: 1.65;">${formatRichMarkdown(responseData.insight || '')}</div>
                        ${showOptions ? `
                        <div class="conversational-next-steps">
                            <span class="next-steps-intro">Explore analytics:</span>
                            <div class="next-steps-button-row">
                                ${options.map(opt => `
                                    <button class="next-step-button" onclick="submitUserQuery('${escapeHtml(opt.replace(/'/g, "\\'"))}')">
                                        <span>${escapeHtml(opt)}</span>
                                        <i data-lucide="arrow-right" size="12"></i>
                                    </button>
                                `).join('')}
                            </div>
                        </div>
                        ` : ''}
                    </div>
                    <div class="turn-action-row ai-align">
                        <button class="turn-copy-btn" data-copy-text="${encodedInsight}" onclick="copyTurnTextToClipboard(this)" title="Copy response">
                            <i data-lucide="copy" size="12"></i>
                            <span class="copy-btn-text">Copy</span>
                        </button>
                    </div>
                </div>
            </div>
        `;
        scroll.appendChild(turn);
        lucide.createIcons();
        scrollToBottom();
        return;
    }

    // Stitch Screen 6: Conversational CatalogGuard Refusal
    const isRefusal = responseData.status === 'REFUSAL' || 
                      responseData.status === 'ERROR' || 
                      (responseData.query_context && responseData.query_context.agent === 'CatalogGuard');

    if (isRefusal) {
        let explanation = "I can’t calculate profit margins from this dataset because supplier acquisition costs and net profit are not recorded.\n\nI can analyze:\nRevenue · Orders · Products · Sellers · Reviews · Payments · Delivery";
        if (!query.toLowerCase().includes('profit') && !query.toLowerCase().includes('margin')) {
            explanation = responseData.insight || responseData.message || "This query falls outside the observable fields of the Olist dataset.";
        }
        const encodedExplanation = encodeURIComponent(explanation);

        turn.innerHTML = `
            <div class="ai-turn-row">
                <div class="ai-sparkle-badge">✦</div>
                <div class="ai-message-body">
                    <div class="conversational-refusal-card">
                        <div class="refusal-explanation-text">${formatRichMarkdown(explanation)}</div>
                        <div class="conversational-next-steps">
                            <span class="next-steps-intro">You could ask instead:</span>
                            <div class="next-steps-button-row">
                                <button class="next-step-button" onclick="submitUserQuery('What is total revenue?')">
                                    <span>What is total revenue?</span>
                                    <i data-lucide="arrow-right" size="12"></i>
                                </button>
                                <button class="next-step-button" onclick="submitUserQuery('What are the top 5 product categories by revenue in 2017?')">
                                    <span>Top categories by revenue</span>
                                    <i data-lucide="arrow-right" size="12"></i>
                                </button>
                            </div>
                        </div>
                    </div>
                    <div class="turn-action-row ai-align">
                        <button class="turn-copy-btn" data-copy-text="${encodedExplanation}" onclick="copyTurnTextToClipboard(this)" title="Copy response">
                            <i data-lucide="copy" size="12"></i>
                            <span class="copy-btn-text">Copy</span>
                        </button>
                    </div>
                </div>
            </div>
        `;
        scroll.appendChild(turn);
        lucide.createIcons();
        scrollToBottom();
        return;
    }

    const canvasId = 'chart-' + Date.now();
    const tableId = 'table-' + Date.now();
    const parsed = parseInsightData(responseData.insight, responseData.data);

    // Resolve chart configuration (backend returns {"spec": ..., "chart_js": {...}} or direct Chart.js config)
    let chartConfig = (responseData.chart && responseData.chart.chart_js) ? 
                      responseData.chart.chart_js : 
                      (responseData.chart || null);
    const chartSpec = (responseData.chart && responseData.chart.spec) ? 
                      responseData.chart.spec : 
                      (chartConfig || {});

    // Fallback Client-Side Auto-Chart Synthesis:
    // If user asked or received multi-row data (> 1 record) without a backend chart, synthesize one
    if (!chartConfig && responseData.data && responseData.data.length > 1) {
        const rows = responseData.data;
        const first = rows[0];
        const keys = Object.keys(first);
        const labelKey = keys.find(k => typeof first[k] === 'string') || keys[0];
        const numericKey = keys.find(k => typeof first[k] === 'number' && k !== labelKey) || keys[1] || keys[0];

        if (labelKey && numericKey) {
            chartConfig = {
                type: 'bar',
                data: {
                    labels: rows.map(r => String(r[labelKey] ?? '')),
                    datasets: [{
                        label: numericKey.replace(/_/g, ' ').toUpperCase(),
                        data: rows.map(r => Number(r[numericKey] ?? 0)),
                        backgroundColor: '#C96442',
                        borderRadius: 4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false
                }
            };
        }
    }

    // Save for pinned charts (matches backend SaveChartRequest schema)
    if (!window._lastResponses) window._lastResponses = {};
    window._lastResponses[canvasId] = {
        title: cleanChartTitle(query),
        query: query,
        chart_spec: chartConfig || chartSpec || {},
        raw_data: responseData.data || [],
        insight: responseData.insight || '',
        chart_type: responseData.chart_type || (chartConfig ? chartConfig.type : 'bar'),
        data: responseData.data,
        config: chartConfig || {}
    };

    // Store raw data for interactive table
    if (responseData.data && responseData.data.length > 0) {
        window._turnDataRegistry.set(tableId, responseData.data);
    }

    // Adaptive Cardinality Engine: Suppress chart if <= 1 data point
    const labelsCount = chartConfig && chartConfig.data && chartConfig.data.labels ? 
                        chartConfig.data.labels.length : 
                        (responseData.data ? responseData.data.length : 0);
    const shouldRenderChart = Boolean(chartConfig && labelsCount > 1);

    let html = `
        <div class="ai-turn-row">
            <div class="ai-sparkle-badge">✦</div>
            <div class="ai-message-body">
    `;

    // 1. Context Token Pill
    const contextTag = getContextPill(query);
    if (contextTag) {
        html += `
            <div class="active-context-pill">
                <span>${escapeHtml(contextTag)}</span>
            </div>
        `;
    }

    // 2. Open Natural Conversational Prose with Executive vs Deep Analyst Toggle
    const statsDetail = getStatisticalProfileDetails(responseData);
    html += `
        <div class="ai-prose-container">
            <div class="prose-mode-strip">
                <button class="mode-tab active" id="tab-exec-${canvasId}" onclick="switchInsightMode('${canvasId}', 'exec')">Executive</button>
                <button class="mode-tab" id="tab-analyst-${canvasId}" onclick="switchInsightMode('${canvasId}', 'analyst')">Deep Analyst</button>
            </div>
            <div id="prose-exec-${canvasId}" class="ai-natural-answer">
                ${parsed.reasoning ? `
                    <div class="thinking-accordion" id="think-acc-${canvasId}">
                        <div class="thinking-header" onclick="toggleThinkingProcess('${canvasId}')">
                            <span class="thinking-title">
                                <span class="thinking-sparkle">✦</span>
                                <span>Analytical Thought Process</span>
                            </span>
                            <span id="think-icon-${canvasId}" style="font-size: 10px; color: var(--text-muted);">Expand ▾</span>
                        </div>
                        <div class="thinking-body" id="think-body-${canvasId}" style="display: none;">
                            ${escapeHtml(parsed.reasoning)}
                        </div>
                    </div>
                ` : ''}
                ${formatRichMarkdown(parsed.answerText)}
            </div>
            <div id="prose-analyst-${canvasId}" class="ai-natural-answer deep-analyst-box" style="display: none;">
                <div class="analyst-badge">✦ Mathematical & Statistical Diagnostics</div>
                <div class="analyst-metric-grid">
                    ${statsDetail}
                </div>
                <div class="analyst-footer">Computed via deterministic SQLite AST Sandbox · Verified deduplicated review grains.</div>
            </div>
            <div class="turn-action-row ai-align" style="margin-top: 6px;">
                <button class="turn-copy-btn" data-copy-target="prose-exec-${canvasId}" onclick="copyTurnTextToClipboard(this)" title="Copy analysis">
                    <i data-lucide="copy" size="12"></i>
                    <span class="copy-btn-text">Copy</span>
                </button>
            </div>
        </div>
    `;

    // 3. Inline Analytical Artifact (Chart or Hero Metric)
    if (shouldRenderChart) {
        const heightClass = determineChartHeightClass(chartConfig);
        html += `
            <div class="chart-artifact-card">
                <div class="artifact-card-header">
                    <span class="artifact-title-tag">${escapeHtml(cleanChartTitle(query))}</span>
                    <div class="artifact-actions-row">
                        <button class="chart-reset-zoom-btn" id="btn-reset-zoom-${canvasId}" onclick="resetChartZoom('${canvasId}')" style="display: none;" title="Reset Zoom">
                            <i data-lucide="rotate-ccw" size="10"></i>
                            <span>Reset Zoom</span>
                        </button>
                        <button class="artifact-action-btn" id="btn-toggle-${canvasId}" onclick="toggleChartView('${canvasId}', '${tableId}')" title="Toggle Chart or Table View">
                            <i data-lucide="table" size="11"></i>
                            <span id="lbl-toggle-${canvasId}">Table</span>
                        </button>
                        <button class="artifact-action-btn" onclick="exportChartPNG('${canvasId}')" title="Export as PNG">
                            <i data-lucide="download" size="11"></i>
                            <span>PNG</span>
                        </button>
                        <button class="artifact-action-btn" onclick="exportTableToCsv('${tableId}')" title="Export as CSV">
                            <i data-lucide="file-spreadsheet" size="11"></i>
                            <span>CSV</span>
                        </button>
                        <button class="artifact-pin-btn" onclick="savePinnedArtifact('${canvasId}')" title="Save analysis">
                            <i data-lucide="pin" size="11"></i>
                            <span>Save</span>
                        </button>
                    </div>
                </div>
                ${parsed.heroMetric ? `
                    <div class="artifact-metric-row">
                        <div class="artifact-metric-lead">${escapeHtml(parsed.heroMetric.value)}</div>
                        ${parsed.heroMetric.delta ? `<span class="infographic-delta ${parsed.heroMetric.delta.includes('-') ? 'neg' : 'pos'}">${escapeHtml(parsed.heroMetric.delta)}</span>` : ''}
                    </div>
                ` : ''}
                ${parsed.quickStats && parsed.quickStats.length > 0 ? `
                    <div class="infographic-stat-strip">
                        ${parsed.quickStats.map(s => `
                            <div class="infographic-stat-item">
                                <span class="infographic-stat-label">${escapeHtml(s.label)}</span>
                                <span class="infographic-stat-val">${escapeHtml(s.value)}</span>
                            </div>
                        `).join('')}
                    </div>
                ` : ''}
                <div id="chart-wrap-${canvasId}" class="chart-stage-wrapper ${heightClass}">
                    <canvas id="${canvasId}" role="img" aria-label="${escapeHtml(cleanChartTitle(query))} - Data visualization chart"></canvas>
                </div>
                <div id="table-wrap-${canvasId}" class="table-stage-wrapper" style="display: none; max-height: 260px; overflow-y: auto;">
                    ${renderDataTableHTML(responseData.data, tableId)}
                </div>
                <div class="artifact-source-tag">Source: 99,441 Delivered Olist Orders · BRL (R$) · Click bar/point to drill down</div>
            </div>
        `;
    } else if (parsed.heroMetric) {
        // Stitch Screen 2: Simple Analytical Answer (Unboxed Metric Callout)
        html += `
            <div class="metric-callout-panel">
                <span class="metric-callout-label">${escapeHtml(parsed.heroMetric.label)}</span>
                <div class="metric-callout-value-row">
                    <span class="metric-callout-value">${escapeHtml(parsed.heroMetric.value)}</span>
                    ${parsed.heroMetric.delta ? `
                        <span class="metric-callout-delta ${parsed.heroMetric.delta.startsWith('-') ? 'neg' : 'pos'}">
                            ${escapeHtml(parsed.heroMetric.delta)}
                        </span>
                    ` : ''}
                </div>
                <span class="metric-callout-sub">${escapeHtml(parsed.heroMetric.sub || 'Delivered Orders · Excludes Freight')}</span>
                ${parsed.quickStats && parsed.quickStats.length > 0 ? `
                    <div class="infographic-stat-strip" style="margin-top: 8px;">
                        ${parsed.quickStats.map(s => `
                            <div class="infographic-stat-item">
                                <span class="infographic-stat-label">${escapeHtml(s.label)}</span>
                                <span class="infographic-stat-val">${escapeHtml(s.value)}</span>
                            </div>
                        `).join('')}
                    </div>
                ` : ''}
            </div>
        `;
    }

    // 4. Interactive Data Table Toggle (if multi-row data exists)
    if (responseData.data && responseData.data.length > 1) {
        html += `
            <div>
                <button class="table-toggle-btn" onclick="toggleDataTable('${tableId}')">
                    <i data-lucide="table" size="12"></i>
                    <span>View Data Table (${responseData.data.length} records)</span>
                </button>
                <div id="${tableId}" class="data-table-container" style="display: none;">
                    ${buildInteractiveTableHtml(tableId, responseData.data)}
                </div>
            </div>
        `;
    }

    // 5. Key Finding Narrative (if distinct)
    if (parsed.keyFinding) {
        html += `
            <div class="key-finding-row">
                <span class="key-finding-heading">Key Finding</span>
                <span class="key-finding-text">${escapeHtml(parsed.keyFinding)}</span>
            </div>
        `;
    }

    // 6. Evidence & Methodology (Progressive Disclosure with Copyable SQL)
    const executedSql = extractSqlFromContext(responseData);
    html += `
        <div class="methodology-disclosure">
            <details>
                <summary class="methodology-toggle-btn">
                    <span>Methodology & assumptions ▸</span>
                </summary>
                <div class="methodology-panel-content">
                    ${responseData.assumptions && responseData.assumptions.length > 0 ? `
                        <ul>
                            ${responseData.assumptions.map(a => `<li>${escapeHtml(a)}</li>`).join('')}
                        </ul>
                    ` : ''}
                    ${executedSql ? `
                        <div style="margin-top: 8px;">
                            <div style="font-weight: 600; color: var(--text-secondary); margin-bottom: 4px;">Executed SQL:</div>
                            <div class="sql-box-container">
                                <button class="sql-copy-btn" onclick="copySqlToClipboard(this)">
                                    <i data-lucide="copy" size="10"></i>
                                    <span>Copy SQL</span>
                                </button>
                                <code>${escapeHtml(executedSql)}</code>
                            </div>
                        </div>
                    ` : ''}
                </div>
            </details>
        </div>
    `;

    // 7. Conversational Next Actions
    const nextActions = generateConversationalNextSteps(query, responseData);
    if (nextActions.length > 0) {
        html += `
            <div class="conversational-next-steps">
                <span class="next-steps-intro">You could investigate next:</span>
                <div class="next-steps-button-row">
                    ${nextActions.map(action => `
                        <button class="next-step-button" onclick="submitUserQuery('${escapeHtml(action.query.replace(/'/g, "\\'"))}')">
                            <span>${escapeHtml(action.label)}</span>
                            <i data-lucide="arrow-right" size="12"></i>
                        </button>
                    `).join('')}
                </div>
            </div>
        `;
    }

    html += `</div></div>`; // Close ai-message-body & ai-turn-row
    turn.innerHTML = html;
    scroll.appendChild(turn);
    lucide.createIcons();
    scrollToBottom();

    // Render Inline Chart if applicable with Click-to-Drill-Down
    if (canvasId && shouldRenderChart && chartConfig) {
        setTimeout(() => {
            const config = configureStitchChart(chartConfig);
            renderChart(canvasId, config);
        }, 60);
    }
}

function appendRefusalTurn(query, title, message) {
    const scroll = document.getElementById('conversation-scroll');
    const turn = document.createElement('div');
    turn.className = 'chat-turn';
    const encodedMessage = encodeURIComponent(message || '');
    turn.innerHTML = `
        <div class="ai-turn-row">
            <div class="ai-sparkle-badge">✦</div>
            <div class="ai-message-body">
                <div class="conversational-refusal-card">
                    <div class="refusal-explanation-text">${escapeHtml(message)}</div>
                </div>
                <div class="turn-action-row ai-align">
                    <button class="turn-copy-btn" data-copy-text="${encodedMessage}" onclick="copyTurnTextToClipboard(this)" title="Copy message">
                        <i data-lucide="copy" size="12"></i>
                        <span class="copy-btn-text">Copy</span>
                    </button>
                </div>
            </div>
        </div>
    `;
    scroll.appendChild(turn);
    lucide.createIcons();
    scrollToBottom();
}

function getContextPill(query) {
    const q = query.toLowerCase();
    if (q.includes('only electronics') || q.includes('electronics')) return '2017 · Electronics · Revenue';
    if (q.includes('seller') || q.includes('merchant') || q.includes('vendor')) return 'Delivered Orders · Seller Performance';
    if (q.includes('delivery') || q.includes('delay') || q.includes('shipping') || q.includes('transit')) return 'Logistics · Delivery Timelines';
    if (q.includes('review') || q.includes('rating') || q.includes('sentiment')) return 'Customer Satisfaction · Reviews';
    if (q.includes('payment') || q.includes('credit card') || q.includes('boleto')) return 'Financials · Payment Methods';
    return null;
}

function cleanChartTitle(query) {
    let clean = query.replace(/^show\s+/i, '').replace(/^what are the\s+/i, '').replace(/^analyze\s+/i, '');
    return clean.toUpperCase();
}

function determineChartHeightClass(chartConfig) {
    if (!chartConfig || !chartConfig.data || !chartConfig.data.labels) return 'compact';
    const len = chartConfig.data.labels.length;
    if (len <= 4) return 'compact';
    if (len <= 14) return 'trend';
    return 'ranking';
}

function parseInsightData(insightText, rawData) {
    if (!insightText) {
        return {
            answerText: rawData ? `Retrieved ${rawData.length} records from verified sales database.` : 'Analysis completed.',
            heroMetric: null,
            keyFinding: null
        };
    }

    let reasoning = null;
    let cleanInsight = insightText;

    // 1. Extract <think>...</think> or unclosed <think>...
    if (cleanInsight.includes('<think>')) {
        if (cleanInsight.includes('</think>')) {
            const match = cleanInsight.match(/<think>([\s\S]*?)<\/think>/i);
            if (match) {
                reasoning = match[1].trim();
                cleanInsight = cleanInsight.replace(/<think>[\s\S]*?<\/think>/gi, '').trim();
            }
        } else {
            // If <think> was opened but not closed
            const parts = cleanInsight.split(/<think>/i);
            // If there's an explicit bold header inside the unclosed think block (e.g. **1. Executive Finding**), extract it
            const afterThink = parts.slice(1).join(' ');
            const headerMatch = afterThink.match(/(?:\*\*1\.|\*\*Executive Finding|\bExecutive Finding:)/i);
            if (headerMatch) {
                const headerIndex = afterThink.indexOf(headerMatch[0]);
                reasoning = (parts[0] + ' ' + afterThink.substring(0, headerIndex)).trim();
                cleanInsight = afterThink.substring(headerIndex).trim();
            } else {
                reasoning = afterThink.trim();
                cleanInsight = parts[0].trim();
            }
        }
    }

    // 2. Fallback: If model emitted internal monologue/scratchpad without <think> tags before the answer headers
    const sectionOneRegex = /(?:\*\*1\.\s*Executive Finding|\*\*Executive Finding:?|1\.\s*Executive Finding)/i;
    const sectionOneMatch = cleanInsight.match(sectionOneRegex);
    if (sectionOneMatch && sectionOneMatch.index > 0) {
        const leadingText = cleanInsight.substring(0, sectionOneMatch.index).trim();
        // If leading text looks like internal monologue (mentions "we need to", "let's craft", "provide", etc.)
        if (leadingText.length > 20 && !reasoning) {
            reasoning = leadingText;
            cleanInsight = cleanInsight.substring(sectionOneMatch.index).trim();
        }
    }

    // 3. Clean any stray markdown thoughts or artifacts if present
    cleanInsight = cleanInsight.replace(/^[*\s]*Analyze the User's Request[\s\S]*?(?=(\*\*1\.|\*\*Executive Finding|\bExecutive Finding))/i, '').trim();
    cleanInsight = cleanInsight.replace(/^[\s.*\-•]*Executive Finding\*\*/i, '**1. Executive Finding**');
    cleanInsight = cleanInsight.replace(/^\.\s*(Executive Finding|\*\*)/i, '$1');

    // Use the full rich markdown cleanInsight as the answer narrative
    const answerText = cleanInsight || 'Analysis completed.';
    
    // Extract a focused, clean Key Finding snippet for the artifact card footer
    let keyFinding = null;
    const execFindingMatch = cleanInsight.match(/(?:Executive Finding[:\s*]*)([^\n*#]+)/i);
    if (execFindingMatch && execFindingMatch[1].trim().length > 10) {
        keyFinding = execFindingMatch[1].replace(/[*_#]/g, '').trim();
    } else {
        const sentences = cleanInsight.split(/(?<=[.?!])\s+/).filter(s => s.trim().length > 0);
        if (sentences.length > 1) {
            // Take the first or second informative sentence, stripped of all markdown formatting
            const candidate = (sentences[0].length > 30 ? sentences[0] : sentences[1]) || sentences[0];
            keyFinding = candidate.replace(/[*_#]/g, '').replace(/^(?:\d+\.|\s*[-•])\s*/, '').trim();
        }
    }
    if (keyFinding) {
        // Strip any remaining unwanted asterisks or markdown syntax
        keyFinding = keyFinding.replace(/[*_#]/g, '').replace(/\s{2,}/g, ' ').trim();
    }

    // Extract rich hero metric & infographic highlights
    let heroMetric = null;
    const speedMatch = insightText.match(/(\d+(?:\.\d+)?)\s*days/i);
    const revMatch = insightText.match(/(?:R\$|₹|\$)\s*([\d,]+(?:\.\d+)?(?:\s*[MBK])?)/i);
    const pctMatch = insightText.match(/(\d+(?:\.\d+)?%)/);
    const ratingMatch = insightText.match(/(\d+(?:\.\d+)?)\s*(?:\/|out of)\s*5/i);
    const ordersMatch = insightText.match(/([\d,]+)\s*(?:orders|transactions)/i);

    // If fastest delivery / transit is the leading topic of the takeaway
    if (speedMatch && (insightText.toLowerCase().includes('fastest delivery') || insightText.toLowerCase().includes('transit'))) {
        heroMetric = {
            label: 'AVG TRANSIT SPEED',
            value: speedMatch[0].trim(),
            delta: null,
            sub: 'Lead Merchant Fulfillment Window'
        };
    } else if (revMatch) {
        heroMetric = {
            label: 'REVENUE',
            value: revMatch[0].trim(),
            delta: pctMatch ? (pctMatch[0].includes('-') ? pctMatch[0] : '+' + pctMatch[0]) : null,
            sub: 'Delivered Orders · Excludes Freight'
        };
    } else if (ratingMatch) {
        heroMetric = {
            label: 'CSAT RATING',
            value: ratingMatch[1] + ' / 5.0',
            delta: null,
            sub: 'Verified Customer Feedback'
        };
    } else if (pctMatch) {
        heroMetric = {
            label: 'SHARE / RATE',
            value: pctMatch[0],
            delta: null,
            sub: 'Segment Contribution'
        };
    } else if (ordersMatch) {
        heroMetric = {
            label: 'VOLUME',
            value: ordersMatch[1],
            delta: null,
            sub: 'Fulfilled Transactions'
        };
    }

    // Build secondary infographic stat pills from raw data
    let quickStats = [];
    if (rawData && rawData.length > 0) {
        const first = rawData[0];
        if ('revenue' in first) {
            const totalRev = rawData.reduce((acc, r) => acc + (r.revenue || 0), 0);
            quickStats.push({ label: 'TOTAL POOL', value: '$' + (totalRev >= 1e6 ? (totalRev/1e6).toFixed(2) + 'M' : totalRev.toLocaleString('en-US', {maximumFractionDigits: 0})) });
        }
        if ('orders' in first || 'fulfilled_orders' in first) {
            const totalOrd = rawData.reduce((acc, r) => acc + (r.orders || r.fulfilled_orders || 0), 0);
            quickStats.push({ label: 'TOTAL ORDERS', value: totalOrd.toLocaleString('en-US') });
        }
        if ('on_time_rate' in first) {
            const avgOnTime = rawData.reduce((acc, r) => acc + (r.on_time_rate || 0), 0) / rawData.length;
            quickStats.push({ label: 'AVG ON-TIME', value: avgOnTime.toFixed(1) + '%' });
        }
        if ('delivery_speed' in first || 'avg_delivery_days' in first) {
            const daysKey = 'delivery_speed' in first ? 'delivery_speed' : 'avg_delivery_days';
            const avgDays = rawData.reduce((acc, r) => acc + (r[daysKey] || 0), 0) / rawData.length;
            quickStats.push({ label: 'AVG TRANSIT', value: avgDays.toFixed(1) + ' days' });
        }
    }

    return { answerText, heroMetric, keyFinding, quickStats, reasoning };
}

function generateConversationalNextSteps(query, responseData) {
    // 1. Prefer dynamic LLM-generated follow-up suggestions from backend
    if (responseData && responseData.follow_up_suggestions && Array.isArray(responseData.follow_up_suggestions) && responseData.follow_up_suggestions.length > 0) {
        if (!window._shownSuggestions) window._shownSuggestions = new Set();
        const valid = responseData.follow_up_suggestions.filter(s => s && s.query && s.label && !window._shownSuggestions.has(s.query.trim().toLowerCase()));
        if (valid.length >= 2) {
            valid.forEach(v => window._shownSuggestions.add(v.query.trim().toLowerCase()));
            return valid;
        }
    }

    const q = query.toLowerCase();
    const suggestions = [];

    if (!window._shownSuggestions) window._shownSuggestions = new Set();
    window._shownSuggestions.add(query.trim().toLowerCase());

    if (q.includes('delivery') || q.includes('delay') || q.includes('review') || q.includes('logistics')) {
        suggestions.push({
            label: 'Which states experience the longest delivery delays?',
            query: 'Show delivery delays by state'
        });
        suggestions.push({
            label: 'Which sellers have delivery problems?',
            query: 'Which sellers have delivery problems?'
        });
    } else if (q.includes('top') && (q.includes('category') || q.includes('product'))) {
        suggestions.push({
            label: 'Show seller performance for top categories',
            query: 'Identify top performing sellers by delivered revenue'
        });
        suggestions.push({
            label: 'How do customer review ratings break down?',
            query: 'Show customer review scores for top product categories'
        });
    } else if (q.includes('month') || q.includes('trend')) {
        suggestions.push({
            label: 'Which categories drove peak revenue?',
            query: 'What are the top 5 product categories by revenue in 2017?'
        });
        suggestions.push({
            label: 'How did delivery speed impact customer reviews?',
            query: 'Investigate delivery delays vs review scores'
        });
    } else if (q.includes('revenue') || q.includes('sales')) {
        suggestions.push({
            label: 'Break down revenue by month',
            query: 'Show monthly revenue for 2017'
        });
        suggestions.push({
            label: 'Which product categories generated the most sales?',
            query: 'What are the top 5 product categories by revenue in 2017?'
        });
    } else {
        suggestions.push({
            label: 'Analyze monthly sales trajectory',
            query: 'Show monthly revenue for 2017'
        });
        suggestions.push({
            label: 'Inspect delivery speed vs ratings',
            query: 'Investigate delivery delays vs review scores'
        });
    }

    const filtered = suggestions.filter(s => !window._shownSuggestions.has(s.query.trim().toLowerCase()));
    const finalSet = filtered.length >= 2 ? filtered : suggestions;
    finalSet.forEach(s => window._shownSuggestions.add(s.query.trim().toLowerCase()));
    return finalSet.slice(0, 3);
}

function configureStitchChart(backendConfig) {
    const config = JSON.parse(JSON.stringify(backendConfig));
    const backendScales = (config.options && config.options.scales) ? config.options.scales : {};
    config.options = Object.assign({}, config.options, STITCH_CHART_DEFAULTS);
    // Deep merge scales so custom axes (e.g., dual-axis y1) are not overwritten
    config.options.scales = Object.assign({}, STITCH_CHART_DEFAULTS.scales, backendScales);
    if (backendScales.x) {
        config.options.scales.x = Object.assign({}, STITCH_CHART_DEFAULTS.scales.x, backendScales.x);
    }
    if (backendScales.y) {
        config.options.scales.y = Object.assign({}, STITCH_CHART_DEFAULTS.scales.y, backendScales.y);
    }

    const labelsCount = config.data && config.data.labels ? config.data.labels.length : 0;

    // Mixed-unit & Dual-axis Visual Clarity (Color-coded titles & baseline zero)
    if (config.options.scales.y) {
        config.options.scales.y.beginAtZero = true;
        if (config.options.scales.y1) {
            config.options.scales.y.title = {
                display: true,
                text: 'Revenue (R$)',
                color: STITCH_COLORS.primary,
                font: { family: "'Inter', sans-serif", size: 10, weight: '600' }
            };
            config.options.scales.y1.title = {
                display: true,
                text: 'Volume / Orders',
                color: STITCH_COLORS.green,
                font: { family: "'Inter', sans-serif", size: 10, weight: '600' }
            };
            config.options.scales.y1.ticks = Object.assign({}, STITCH_CHART_DEFAULTS.scales.y.ticks, { color: STITCH_COLORS.green });
        }
    }

    // Hover cursor indicator
    config.options.onHover = (event, elements) => {
        if (event && event.native && event.native.target) {
            event.native.target.style.cursor = elements && elements.length > 0 ? 'pointer' : 'default';
        }
    };

    // Attach Contextual Click Popover (Investigation Menu)
    config.options.onClick = (event, elements, chart) => {
        if (!elements || elements.length === 0) {
            closeAllChartPopovers();
            return;
        }
        const index = elements[0].index;
        const datasetIndex = elements[0].datasetIndex || 0;
        const label = chart.data.labels[index];
        if (!label) return;

        const val = chart.data.datasets[datasetIndex]?.data[index];
        const canvas = chart.canvas;
        const canvasId = canvas ? canvas.id : null;

        showChartContextPopover(event, label, val, chart, canvasId);
    };

    // Selective Zoom & Pan for Dense Time Series (>= 10 points)
    const isDenseTimeline = config.type === 'line' && labelsCount >= 10;
    if (isDenseTimeline && typeof Chart.registry !== 'undefined' && window.ChartZoom) {
        config.options.plugins = config.options.plugins || {};
        config.options.plugins.zoom = {
            pan: {
                enabled: true,
                mode: 'x',
                onPan: ({ chart }) => {
                    const canvasId = chart.canvas ? chart.canvas.id : null;
                    if (canvasId) {
                        const resetBtn = document.getElementById(`btn-reset-zoom-${canvasId}`);
                        if (resetBtn) resetBtn.style.display = 'inline-flex';
                    }
                }
            },
            zoom: {
                wheel: { enabled: true, speed: 0.08 },
                pinch: { enabled: true },
                mode: 'x',
                onZoom: ({ chart }) => {
                    const canvasId = chart.canvas ? chart.canvas.id : null;
                    if (canvasId) {
                        const resetBtn = document.getElementById(`btn-reset-zoom-${canvasId}`);
                        if (resetBtn) resetBtn.style.display = 'inline-flex';
                    }
                }
            }
        };
    }

    if (config.data && config.data.datasets) {
        config.data.datasets.forEach((ds, i) => {
            const baseColor = STITCH_COLORS.primary;

            ds.borderColor = baseColor;
            ds.borderWidth = 2;

            if (config.type === 'bar' || ds.type === 'bar') {
                ds.backgroundColor = baseColor + 'D9'; // ~85% opacity
                ds.borderRadius = 4;
                ds.maxBarThickness = labelsCount > 8 ? 20 : 32;

                if (labelsCount > 10) {
                    config.options.indexAxis = 'y';
                }
            }

            if (config.type === 'line' || config.type === 'scatter') {
                ds.tension = 0.35;
                if (Array.isArray(ds.data) && ds.data.length > 2 && typeof ds.data[0] === 'number') {
                    const maxVal = Math.max(...ds.data);
                    ds.pointRadius = ds.data.map(val => val === maxVal ? 6 : 3.5);
                    ds.pointHoverRadius = ds.data.map(val => val === maxVal ? 8 : 5.5);
                    ds.pointBackgroundColor = ds.data.map(val => val === maxVal ? '#D97706' : baseColor);
                } else {
                    ds.pointRadius = 4;
                    ds.pointHoverRadius = 6;
                    ds.pointBackgroundColor = baseColor;
                }
                ds.pointBorderColor = '#FFFFFF';
                ds.pointBorderWidth = 1.5;
                if (ds.fill) {
                    ds.backgroundColor = baseColor + '18'; // subtle warm area fill
                }
            }
        });
    }

    return config;
}

function resetChartZoom(canvasId) {
    if (chartRegistry.has(canvasId)) {
        const chart = chartRegistry.get(canvasId);
        if (chart && typeof chart.resetZoom === 'function') {
            chart.resetZoom();
            const resetBtn = document.getElementById(`btn-reset-zoom-${canvasId}`);
            if (resetBtn) resetBtn.style.display = 'none';
        }
    }
}

function closeAllChartPopovers() {
    const popovers = document.querySelectorAll('.chart-context-popover');
    popovers.forEach(p => p.remove());
}

function showChartContextPopover(event, label, val, chart, canvasId) {
    closeAllChartPopovers();
    if (!label) return;

    const cleanLabel = String(label).trim();
    const formattedVal = typeof val === 'number' 
        ? (val > 1000 ? 'R$ ' + val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : val.toLocaleString('en-US'))
        : (val ? String(val) : '');

    // Semantic Context Evaluation
    let title = cleanLabel;
    let subtitle = formattedVal;
    let actions = [];

    // 1. Temporal Month (e.g. 2017-11)
    if (/^\d{4}-\d{2}$/.test(cleanLabel)) {
        title = `Month: ${cleanLabel}`;
        actions = [
            { label: 'Top product categories', query: `What were the top product categories in ${cleanLabel}?` },
            { label: 'Top contributing sellers', query: `Who were the top sellers by revenue in ${cleanLabel}?` },
            { label: 'Delivery delay performance', query: `How did delivery performance change in ${cleanLabel}?` },
            { label: 'Payment method breakdown', query: `What was the payment method breakdown in ${cleanLabel}?` }
        ];
    }
    // 2. Regional State (e.g. SP, RJ, MG)
    else if (/^[A-Z]{2}$/i.test(cleanLabel)) {
        const stateCode = cleanLabel.toUpperCase();
        title = `State: ${stateCode}`;
        actions = [
            { label: 'Top categories in ' + stateCode, query: `Show top 5 product categories by revenue in ${stateCode}` },
            { label: 'Top merchants in ' + stateCode, query: `Show top sellers by revenue in state ${stateCode}` },
            { label: 'Delivery delay performance', query: `What is the delivery delay performance in state ${stateCode}?` }
        ];
    }
    // 3. Payment Method
    else if (['credit_card', 'boleto', 'voucher', 'debit_card'].includes(cleanLabel.toLowerCase())) {
        const methodNice = cleanLabel.replace(/_/g, ' ').toUpperCase();
        title = `Payment: ${methodNice}`;
        actions = [
            { label: 'Monthly transaction trend', query: `Show monthly transaction trend for ${cleanLabel}` },
            { label: 'Installment breakdown', query: `Show installment distribution for credit card payments` },
            { label: 'Compare all payment types', query: `Show payment method breakdown across orders` }
        ];
    }
    // 4. Specific Category or Seller
    else if (cleanLabel.length > 20 && !cleanLabel.includes(' ')) {
        // Likely a seller UUID
        const shortSeller = cleanLabel.substring(0, 8) + '…';
        title = `Seller: ${shortSeller}`;
        actions = [
            { label: 'Monthly revenue trajectory', query: `Show monthly revenue trend for seller ${cleanLabel}` },
            { label: 'Customer satisfaction rating', query: `What is customer review score for seller ${cleanLabel}` },
            { label: 'Fulfillment & transit speed', query: `What is the delivery speed for seller ${cleanLabel}` }
        ];
    }
    else {
        // Category or general entity
        const catNice = cleanLabel.replace(/_/g, ' ');
        title = `Category: ${catNice}`;
        actions = [
            { label: 'Monthly sales trajectory', query: `Show monthly revenue trend for ${cleanLabel}` },
            { label: 'Top sellers in this category', query: `Which sellers lead sales in ${cleanLabel}?` },
            { label: 'Customer review rating distribution', query: `Show customer review scores for ${cleanLabel}` }
        ];
    }

    const canvas = chart.canvas;
    const rect = canvas.getBoundingClientRect();
    const stageWrapper = canvas.closest('.chart-stage-wrapper') || canvas.parentElement;

    const popover = document.createElement('div');
    popover.className = 'chart-context-popover';

    popover.innerHTML = `
        <div class="popover-header">
            <span class="popover-entity-title">${escapeHtml(title)}</span>
            ${subtitle ? `<span class="popover-entity-value">${escapeHtml(subtitle)}</span>` : ''}
            <span class="popover-prompt-tag">Investigate this point</span>
        </div>
        <div class="popover-actions-list">
            ${actions.map(act => `
                <button class="popover-action-btn" onclick="submitContextualDrillDown('${escapeHtml(act.query.replace(/'/g, "\\'"))}')">
                    <span>${escapeHtml(act.label)}</span>
                    <i data-lucide="arrow-right" size="12"></i>
                </button>
            `).join('')}
        </div>
    `;

    stageWrapper.style.position = 'relative';
    stageWrapper.appendChild(popover);
    lucide.createIcons();

    // Position popover intelligently relative to click coordinates
    const clickX = event.x || event.clientX - rect.left;
    const clickY = event.y || event.clientY - rect.top;

    const popoverWidth = 270;
    const popoverHeight = 170;

    let left = clickX + 12;
    let top = clickY - 10;

    if (left + popoverWidth > rect.width) {
        left = Math.max(10, clickX - popoverWidth - 12);
    }
    if (top + popoverHeight > rect.height) {
        top = Math.max(10, rect.height - popoverHeight - 10);
    }

    popover.style.left = `${left}px`;
    popover.style.top = `${top}px`;
}

function submitContextualDrillDown(query) {
    closeAllChartPopovers();
    submitUserQuery(query);
}

// ── 10/10 Interactive Analytics UI Extensions ─────────────────
function switchInsightMode(canvasId, mode) {
    const execBox = document.getElementById(`prose-exec-${canvasId}`);
    const analystBox = document.getElementById(`prose-analyst-${canvasId}`);
    const tabExec = document.getElementById(`tab-exec-${canvasId}`);
    const tabAnalyst = document.getElementById(`tab-analyst-${canvasId}`);

    if (mode === 'analyst') {
        if (execBox) execBox.style.display = 'none';
        if (analystBox) analystBox.style.display = 'block';
        if (tabExec) tabExec.classList.remove('active');
        if (tabAnalyst) tabAnalyst.classList.add('active');
    } else {
        if (execBox) execBox.style.display = 'block';
        if (analystBox) analystBox.style.display = 'none';
        if (tabExec) tabExec.classList.add('active');
        if (tabAnalyst) tabAnalyst.classList.remove('active');
    }
}



function getStatisticalProfileDetails(responseData) {
    const data = responseData.data || [];
    if (!data || data.length === 0) {
        return `<div class="analyst-metric-item"><span class="analyst-metric-label">Status</span><span class="analyst-metric-val">Zero records matching filters</span></div>`;
    }

    const items = [];
    items.push(`
        <div class="analyst-metric-item">
            <span class="analyst-metric-label">Sample Records</span>
            <span class="analyst-metric-val">${data.length.toLocaleString('en-US')}</span>
        </div>
    `);

    const first = data[0];
    if ('revenue' in first || 'price' in first) {
        const revKey = 'revenue' in first ? 'revenue' : 'price';
        const vals = data.map(r => r[revKey] || 0);
        const total = vals.reduce((a, b) => a + b, 0);
        const mean = total / vals.length;
        const max = Math.max(...vals);
        items.push(`
            <div class="analyst-metric-item">
                <span class="analyst-metric-label">Cumulative Total</span>
                <span class="analyst-metric-val">R$ ${total >= 1e6 ? (total/1e6).toFixed(2) + 'M' : total.toLocaleString('en-US', {maximumFractionDigits: 0})}</span>
            </div>
        `);
        items.push(`
            <div class="analyst-metric-item">
                <span class="analyst-metric-label">Mean Metric</span>
                <span class="analyst-metric-val">R$ ${mean.toLocaleString('en-US', {maximumFractionDigits: 2})}</span>
            </div>
        `);
        items.push(`
            <div class="analyst-metric-item">
                <span class="analyst-metric-label">Peak Concentration</span>
                <span class="analyst-metric-val">R$ ${max.toLocaleString('en-US', {maximumFractionDigits: 2})}</span>
            </div>
        `);
    } else if ('orders' in first || 'fulfilled_orders' in first) {
        const ordKey = 'orders' in first ? 'orders' : 'fulfilled_orders';
        const vals = data.map(r => r[ordKey] || 0);
        const total = vals.reduce((a, b) => a + b, 0);
        items.push(`
            <div class="analyst-metric-item">
                <span class="analyst-metric-label">Total Volume</span>
                <span class="analyst-metric-val">${total.toLocaleString('en-US')}</span>
            </div>
        `);
    }

    if (responseData.query_context && responseData.query_context.confidence) {
        items.push(`
            <div class="analyst-metric-item">
                <span class="analyst-metric-label">Confidence Score</span>
                <span class="analyst-metric-val">${(responseData.query_context.confidence * 100).toFixed(0)}%</span>
            </div>
        `);
    }

    return items.join('');
}

function renderDataTableHTML(data, tableId = null) {
    if (!data || data.length === 0) return '<p style="color: var(--text-muted); font-size: 11px;">No records available.</p>';
    const headers = Object.keys(data[0]);
    const ths = headers.map(h => `<th>${escapeHtml(h.replace(/_/g, ' ').toUpperCase())}</th>`).join('');
    const trs = data.slice(0, 100).map(row => {
        const tds = headers.map(h => {
            let val = row[h];
            if (typeof val === 'number') {
                if (h.includes('rev') || h.includes('price') || h.includes('freight')) {
                    val = 'R$ ' + val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
                } else if (h.includes('rate') || h.includes('share') || h.includes('pct')) {
                    val = val.toFixed(1) + '%';
                } else if (Number.isInteger(val)) {
                    val = val.toLocaleString('en-US');
                } else {
                    val = val.toFixed(2);
                }
            }
            return `<td>${escapeHtml(String(val ?? ''))}</td>`;
        }).join('');
        return `<tr>${tds}</tr>`;
    }).join('');

    const exportBtn = tableId ? `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid var(--border);">
            <span style="font-size: 11px; font-weight: 600; color: var(--text-secondary);">${data.length} Records</span>
            <button class="artifact-action-btn" onclick="exportTableToCsv('${tableId}')" title="Download CSV">
                <i data-lucide="download" size="11"></i>
                <span>Download CSV</span>
            </button>
        </div>
    ` : '';

    return `
        ${exportBtn}
        <table class="data-table-simple">
            <thead><tr>${ths}</tr></thead>
            <tbody>${trs}</tbody>
        </table>
    `;
}

// ── Thinking Process Helper ──────────────────────────────────
function toggleThinkingProcess(canvasId) {
    const body = document.getElementById(`think-body-${canvasId}`);
    const icon = document.getElementById(`think-icon-${canvasId}`);
    if (!body) return;
    const isHidden = body.style.display === 'none';
    body.style.display = isHidden ? 'block' : 'none';
    if (icon) {
        icon.textContent = isHidden ? 'Collapse ▴' : 'Expand ▾';
    }
}

// ── Interactive Data Table Helpers ──────────────────────────
function toggleDataTable(tableId) {
    const el = document.getElementById(tableId);
    if (!el) return;
    const isHidden = el.style.display === 'none';
    el.style.display = isHidden ? 'block' : 'none';
}

function toggleChartView(canvasId, tableId) {
    const chartWrap = document.getElementById(`chart-wrap-${canvasId}`);
    const tableWrap = document.getElementById(`table-wrap-${canvasId}`);
    const btn = document.getElementById(`btn-toggle-${canvasId}`);
    const lbl = document.getElementById(`lbl-toggle-${canvasId}`);
    if (!chartWrap || !tableWrap) return;

    const isChartVisible = chartWrap.style.display !== 'none';
    if (isChartVisible) {
        chartWrap.style.display = 'none';
        tableWrap.style.display = 'block';
        if (lbl) lbl.textContent = 'Chart';
        if (btn) btn.title = 'Switch to Chart View';
    } else {
        chartWrap.style.display = 'block';
        tableWrap.style.display = 'none';
        if (lbl) lbl.textContent = 'Table';
        if (btn) btn.title = 'Switch to Table View';
    }
}

function exportChartPNG(canvasId) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    try {
        const link = document.createElement('a');
        link.download = `axiom_chart_${Date.now()}.png`;
        link.href = canvas.toDataURL('image/png');
        link.click();
    } catch (e) {
        console.warn('Canvas export error:', e);
    }
}

function buildInteractiveTableHtml(tableId, data) {
    if (!data || data.length === 0) return '';
    const headers = Object.keys(data[0]);

    let ths = headers.map(h => `<th>${escapeHtml(h.replace(/_/g, ' '))}</th>`).join('');
    let trs = data.map(row => {
        let tds = headers.map(h => {
            let val = row[h];
            if (typeof val === 'number') {
                if (h.includes('rev') || h.includes('price') || h.includes('freight')) {
                    val = 'R$ ' + val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
                } else if (h.includes('rate') || h.includes('share') || h.includes('pct')) {
                    val = val.toFixed(1) + '%';
                } else if (Number.isInteger(val)) {
                    val = val.toLocaleString('en-US');
                } else {
                    val = val.toFixed(2);
                }
            }
            return `<td>${escapeHtml(String(val ?? ''))}</td>`;
        }).join('');
        return `<tr>${tds}</tr>`;
    }).join('');

    return `
        <div class="data-table-header">
            <span class="data-table-title">${data.length} Records</span>
            <button class="data-table-export-btn" onclick="exportTableToCsv('${tableId}')" title="Download CSV">
                <i data-lucide="download" size="11"></i>
                <span>Export CSV</span>
            </button>
        </div>
        <div class="data-table-scroll">
            <table class="interactive-data-table">
                <thead><tr>${ths}</tr></thead>
                <tbody>${trs}</tbody>
            </table>
        </div>
    `;
}

function exportTableToCsv(tableId) {
    const raw = window._turnDataRegistry ? window._turnDataRegistry.get(tableId) : null;
    if (!raw || raw.length === 0) return;

    const headers = Object.keys(raw[0]);
    const csvRows = [];
    csvRows.push(headers.join(','));

    for (const row of raw) {
        const values = headers.map(h => {
            const escape = ('' + (row[h] ?? '')).replace(/"/g, '\\"');
            return `"${escape}"`;
        });
        csvRows.push(values.join(','));
    }

    const blob = new Blob([csvRows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `axiom_export_${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
}

// ── Copyable SQL Helpers ────────────────────────────────────
function extractSqlFromContext(responseData) {
    if (!responseData.query_context) return null;
    const ctx = responseData.query_context;
    if (ctx.sql) return ctx.sql;
    if (ctx.plans && ctx.plans.length > 0) {
        const p = ctx.plans[0];
        return `-- Tool Plan: ${p.tool_name}\n-- Parameters: ${JSON.stringify(p.arguments, null, 2)}`;
    }
    return null;
}

function copyTextToClipboard(text, btn) {
    if (!text && text !== "") return;
    const onSuccess = () => {
        if (!btn) return;
        const span = btn.querySelector('.copy-btn-text') || btn.querySelector('span');
        const icon = btn.querySelector('i, svg');
        const prevText = span ? span.textContent : '';
        btn.classList.add('copied');
        if (span) span.textContent = 'Copied!';
        if (icon) {
            icon.setAttribute('data-lucide', 'check');
            lucide.createIcons();
        }
        setTimeout(() => {
            btn.classList.remove('copied');
            if (span) span.textContent = prevText;
            if (icon) {
                icon.setAttribute('data-lucide', 'copy');
                lucide.createIcons();
            }
        }, 1800);
    };

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(onSuccess).catch(() => {
            fallbackCopyText(text, onSuccess);
        });
    } else {
        fallbackCopyText(text, onSuccess);
    }
}

function fallbackCopyText(text, cb) {
    const textArea = document.createElement('textarea');
    textArea.value = text;
    textArea.style.position = 'fixed';
    textArea.style.left = '-9999px';
    textArea.style.top = '0';
    document.body.appendChild(textArea);
    textArea.focus();
    textArea.select();
    try {
        document.execCommand('copy');
        if (cb) cb();
    } catch (e) {
        console.error('Copy fallback failed', e);
    }
    document.body.removeChild(textArea);
}

function copyTurnTextToClipboard(btn) {
    let textToCopy = '';
    // Check if target text is encoded on dataset
    if (btn.dataset.copyText) {
        try {
            textToCopy = decodeURIComponent(btn.dataset.copyText);
        } catch(e) {
            textToCopy = btn.dataset.copyText;
        }
    } else if (btn.dataset.copyTarget) {
        const targetEl = document.getElementById(btn.dataset.copyTarget);
        if (targetEl) {
            textToCopy = targetEl.innerText || targetEl.textContent;
        }
    }
    copyTextToClipboard(textToCopy, btn);
}

function copySqlToClipboard(btn) {
    const code = btn.parentElement.querySelector('code');
    if (!code) return;
    copyTextToClipboard(code.textContent, btn);
}

function renderChart(canvasId, config) {
    if (!config) return null;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    if (chartRegistry.has(canvasId)) {
        try {
            chartRegistry.get(canvasId).destroy();
        } catch (e) {}
        chartRegistry.delete(canvasId);
    }

    try {
        const ctx = canvas.getContext('2d');
        const chart = new Chart(ctx, config);
        chartRegistry.set(canvasId, chart);
        return chart;
    } catch (err) {
        console.error(`Chart render failed for canvas ${canvasId}:`, err);
        return null;
    }
}

function scrollToBottom() {
    const scroll = document.getElementById('conversation-scroll');
    if (scroll) scroll.scrollTop = scroll.scrollHeight;
}

function escapeHtml(unsafe) {
    if (typeof unsafe !== 'string') return unsafe;
    return unsafe
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}

function formatRichMarkdown(text) {
    if (!text || typeof text !== 'string') return '';
    // Normalize and clean stray unmatched asterisks or leading bullet artifacts
    let cleanText = text.replace(/^[*\s]*Analyze the User's Request[\s\S]*?(?=(\*\*1\.|\*\*Executive Finding|\bExecutive Finding))/i, '').trim();
    // Fix unclosed bold tags at ends of lines or text e.g. "**something" without closing "**"
    const starCount = (cleanText.match(/\*\*/g) || []).length;
    if (starCount % 2 !== 0) {
        cleanText += '**';
    }

    // If marked.js is loaded from CDN, use it for complete typography & formatting
    if (typeof marked !== 'undefined' && typeof marked.parse === 'function') {
        try {
            let parsedHtml = marked.parse(cleanText, { breaks: true, gfm: true });
            // Strip any accidental leftover raw asterisks that weren't parsed
            return parsedHtml.replace(/(?<!<[^>]*)\*(?![^<]*>)/g, '');
        } catch (e) {
            console.warn("Marked parse error:", e);
        }
    }
    // High-fidelity fallback parser if offline:
    let formatted = escapeHtml(cleanText);
    // Bold: **word**
    formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    // Italic: *word*
    formatted = formatted.replace(/\*(.*?)\*/g, '<em>$1</em>');
    // Bullet points: • or - at start of line
    formatted = formatted.replace(/^[•\-\*]\s+(.*)$/gm, '<li style="margin-left: 18px; margin-bottom: 4px;">$1</li>');
    // Wrap consecutive <li> into <ul>
    formatted = formatted.replace(/(<li.*<\/li>(\n|.)*?)(?!<li)/g, '<ul style="margin: 6px 0; padding-left: 6px;">$1</ul>');
    // Remove any remaining raw asterisks that didn't match pairs
    formatted = formatted.replace(/\*/g, '');
    // Line breaks
    formatted = formatted.replace(/\n/g, '<br>');
    return formatted;
}

function updateHistoryDrawer(query) {
    const list = document.getElementById('drawer-recent-list');
    if (!list) return;

    // Check if query is already the top item in the drawer
    const firstItem = list.querySelector('.drawer-item');
    if (firstItem && firstItem.dataset.fullQuery === query) {
        return; // Don't prepend identical consecutive query
    }

    // Remove existing item with identical query if present
    const existing = Array.from(list.querySelectorAll('.drawer-item')).find(
        el => el.dataset.fullQuery === query
    );
    if (existing) {
        existing.remove();
    }

    let shortQuery = query.length > 28 ? query.substring(0, 28) + '...' : query;
    const btn = document.createElement('button');
    btn.className = 'drawer-item';
    btn.dataset.fullQuery = query;
    btn.onclick = () => submitUserQuery(query);
    btn.innerHTML = `
        <span class="item-title">${escapeHtml(shortQuery)}</span>
        <span class="item-meta">Just now</span>
    `;
    list.prepend(btn);

    // Limit list length to 15 items
    while (list.children.length > 15) {
        list.lastElementChild.remove();
    }
}

function showToast(message, type = 'info') {
    let container = document.querySelector('.pista-toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'pista-toast-container';
        document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = `pista-toast ${type}`;
    const iconName = type === 'success' ? 'check-circle' : type === 'warning' ? 'alert-circle' : 'info';
    toast.innerHTML = `
        <i data-lucide="${iconName}" size="16"></i>
        <span>${escapeHtml(message)}</span>
    `;
    container.appendChild(toast);
    lucide.createIcons();
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(12px)';
        setTimeout(() => toast.remove(), 250);
    }, 3200);
}

async function savePinnedArtifact(canvasId) {
    if (!window._lastResponses || !window._lastResponses[canvasId]) return;
    const item = window._lastResponses[canvasId];
    const pinBtn = document.querySelector(`button[onclick*="savePinnedArtifact('${canvasId}')"]`);

    // 1. Client-Side Deduplication Guard: Check if chart query or title is already pinned
    if (window._pinnedDeck && window._pinnedDeck.some(p => p.query.trim().toLowerCase() === (item.query || item.title).trim().toLowerCase() || p.title.trim().toLowerCase() === item.title.trim().toLowerCase())) {
        showToast(`"${item.title}" is already pinned to your dashboard.`, 'warning');
        if (pinBtn) {
            pinBtn.classList.add('pinned');
            pinBtn.innerHTML = '<i data-lucide="check" size="11"></i><span>Pinned</span>';
            lucide.createIcons();
        }
        togglePinnedDashboardDrawer(true);
        return;
    }

    const payload = {
        title: item.title,
        query: item.query || item.title,
        chart_spec: item.chart_spec || item.config || {},
        raw_data: item.raw_data || item.data || [],
        insight: item.insight || ''
    };

    try {
        const response = await fetch('/api/dashboard/charts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (response.ok) {
            updateHistoryDrawer(payload.title);
            if (pinBtn) {
                pinBtn.classList.add('pinned');
                pinBtn.innerHTML = '<i data-lucide="check" size="11"></i><span>Pinned</span>';
                lucide.createIcons();
            }
            showToast(`Pinned "${item.title}" to dashboard!`, 'success');
            await loadPinnedDashboard();
            togglePinnedDashboardDrawer(true);
            if (syncChannel) syncChannel.postMessage({ type: 'DASHBOARD_UPDATED' });
        }
    } catch (e) {
        console.error("Save artifact error:", e);
        showToast('Failed to pin chart to dashboard.', 'warning');
    }
}

async function loadPinnedDashboard() {
    try {
        const response = await fetch('/api/dashboard/charts');
        if (response.ok) {
            const res = await response.json();
            if (res.status === 'SUCCESS' && Array.isArray(res.data)) {
                window._pinnedDeck = res.data.map(item => ({
                    id: item.id,
                    title: item.title,
                    query: item.query,
                    insight: item.insight,
                    data: item.raw_data,
                    config: item.chart_spec
                }));
            }
        }
    } catch (e) {
        console.error("Failed to load pinned dashboard from backend:", e);
    }
    renderPinnedDashboard();
}

async function togglePinnedDashboardDrawer(forceOpen = false) {
    const el = document.getElementById('pinned-dashboard-drawer');
    if (!el) return;
    if (forceOpen) {
        el.classList.add('open');
    } else {
        el.classList.toggle('open');
    }
    if (el.classList.contains('open')) {
        await loadPinnedDashboard();
    }
}

function renderPinnedDashboard() {
    const grid = document.getElementById('pinned-dashboard-grid');
    if (!grid) return;
    const deck = window._pinnedDeck || [];
    
    if (deck.length === 0) {
        grid.innerHTML = `
            <div style="padding: 30px 10px; text-align: center; color: var(--text-muted); font-size: 13px;">
                <i data-lucide="pin" size="24" style="margin-bottom: 8px; opacity: 0.5;"></i>
                <p>No pinned charts yet.</p>
                <p style="font-size: 11px; margin-top: 4px;">Click the "Save" pin icon on any analytical artifact to dock it here.</p>
            </div>
        `;
        lucide.createIcons();
        return;
    }

    // Update header title with total pinned counter badge
    const drawerTitle = document.querySelector('.pinned-dashboard-drawer .drawer-title');
    if (drawerTitle) {
        drawerTitle.innerHTML = `Pinned Dashboard <span class="pinned-badge-counter">${deck.length}</span>`;
    }

    grid.innerHTML = deck.map((item) => `
        <div class="pinned-widget-card" id="card-${item.id}">
            <div class="pinned-widget-header">
                <span class="pinned-widget-title" title="${escapeHtml(item.query || item.title)}">${escapeHtml(item.title)}</span>
                <div class="pinned-widget-actions">
                    <button class="pinned-btn-mini" onclick="submitUserQuery('${escapeHtml((item.query || item.title).replace(/'/g, "\\'"))}')" title="Re-ask in conversation">
                        <i data-lucide="message-square" size="12"></i>
                    </button>
                    <button class="pinned-btn-mini" onclick="exportChartPNG('canvas-${item.id}')" title="Export PNG">
                        <i data-lucide="download" size="12"></i>
                    </button>
                    <button class="pinned-btn-mini" onclick="refreshSinglePinnedChart(${item.id})" title="Refresh & Diff">
                        <i data-lucide="refresh-cw" size="12"></i>
                    </button>
                    <button class="pinned-btn-mini" onclick="removePinnedItem(${item.id})" title="Remove">
                        <i data-lucide="trash-2" size="12"></i>
                    </button>
                </div>
            </div>
            ${item.diffBanner ? `<div class="pinned-diff-banner" style="font-size: 11px; padding: 4px 8px; margin: 4px 8px; background: #FEF3C7; color: #92400E; border-radius: 4px; font-weight: 500;">${escapeHtml(item.diffBanner)}</div>` : ''}
            <div class="pinned-canvas-container">
                <canvas id="canvas-${item.id}"></canvas>
            </div>
        </div>
    `).join('');
    lucide.createIcons();

    // Render Chart.js in each pinned card
    window._pinnedChartInstances = window._pinnedChartInstances || new Map();
    setTimeout(() => {
        deck.forEach(item => {
            const canvas = document.getElementById(`canvas-${item.id}`);
            const rawConfig = item.config;
            const itemChartConfig = (rawConfig && rawConfig.chart_js) ? rawConfig.chart_js : rawConfig;
            if (canvas && itemChartConfig) {
                // Destroy previous instance for this canvas if already exists
                if (window._pinnedChartInstances.has(item.id)) {
                    try {
                        window._pinnedChartInstances.get(item.id).destroy();
                    } catch (e) {}
                    window._pinnedChartInstances.delete(item.id);
                }

                const cfg = JSON.parse(JSON.stringify(itemChartConfig));
                cfg.options = cfg.options || {};
                cfg.options.maintainAspectRatio = false;
                cfg.options.responsive = true;
                
                // Ensure legend does not display 'undefined' or clutter the compact pinned card
                cfg.options.plugins = cfg.options.plugins || {};
                cfg.options.plugins.legend = { display: false };

                // Ensure datasets don't show undefined labels in tooltips
                if (cfg.data && Array.isArray(cfg.data.datasets)) {
                    cfg.data.datasets.forEach(ds => {
                        if (!ds.label || ds.label === 'undefined') {
                            ds.label = item.title || 'Value';
                        }
                    });
                }

                try {
                    const chartInst = new Chart(canvas.getContext('2d'), cfg);
                    window._pinnedChartInstances.set(item.id, chartInst);
                } catch (e) {
                    console.warn(`Chart render error for pinned item ${item.id}:`, e);
                }
            }
        });
    }, 60);
}

async function removePinnedItem(chartId) {
    try {
        await fetch(`/api/dashboard/charts/${chartId}`, { method: 'DELETE' });
        if (syncChannel) syncChannel.postMessage({ type: 'DASHBOARD_UPDATED' });
        showToast('Chart removed from dashboard.', 'info');
    } catch (e) {
        console.error("Failed to delete pinned chart on backend:", e);
    }
    if (window._pinnedDeck) {
        window._pinnedDeck = window._pinnedDeck.filter(item => item.id !== chartId);
    }
    renderPinnedDashboard();
}

async function clearAllPinnedCharts() {
    if (!window._pinnedDeck || window._pinnedDeck.length === 0) {
        showToast('Dashboard is already empty.', 'info');
        return;
    }
    if (!confirm('Are you sure you want to clear all pinned charts from your dashboard?')) {
        return;
    }
    try {
        const res = await fetch('/api/dashboard/charts', { method: 'DELETE' });
        if (res.ok) {
            window._pinnedDeck = [];
            renderPinnedDashboard();
            if (syncChannel) syncChannel.postMessage({ type: 'DASHBOARD_UPDATED' });
            showToast('All pinned charts have been cleared.', 'success');
        }
    } catch (e) {
        console.error('Failed to clear all pinned charts:', e);
        showToast('Error clearing pinned charts.', 'warning');
    }
}

async function refreshSinglePinnedChart(chartId) {
    try {
        const response = await fetch(`/api/dashboard/charts/${chartId}/refresh`, { method: 'POST' });
        if (response.ok) {
            const res = await response.json();
            if (res.status === 'SUCCESS' && window._pinnedDeck) {
                const target = window._pinnedDeck.find(item => item.id === chartId);
                if (target) {
                    target.config = res.chart || target.config;
                    target.data = res.data || target.data;
                    target.insight = res.insight || target.insight;
                    if (res.significant && res.diff && res.diff.changes) {
                        target.diffBanner = `Significant delta: ${res.diff.changes.length} entities shifted >= 5%`;
                    } else {
                        target.diffBanner = 'Refreshed · Up to date';
                    }
                }
                renderPinnedDashboard();
            }
        }
    } catch (e) {
        console.error(`Failed to refresh chart ${chartId}:`, e);
    }
}

async function refreshPinnedDashboard() {
    if (!window._pinnedDeck || window._pinnedDeck.length === 0) return;
    for (const item of window._pinnedDeck) {
        await refreshSinglePinnedChart(item.id);
    }
}

function exportBoardroomReport() {
    // Generate clean, printable executive boardroom briefing document
    const turns = Array.from(document.querySelectorAll('.ai-turn-row'));
    let briefingBody = '';
    
    turns.forEach((turn, idx) => {
        const text = turn.querySelector('.ai-natural-answer')?.textContent?.trim() || '';
        const tag = turn.querySelector('.artifact-title-tag')?.textContent?.trim() || `ANALYSIS #${idx + 1}`;
        const metric = turn.querySelector('.artifact-metric-lead')?.textContent?.trim() || '';
        
        briefingBody += `
            <div style="margin-bottom: 24px; padding: 18px; border: 1px solid #E5E1D8; border-radius: 8px; background: #FFFFFF;">
                <div style="font-size: 11px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #C96442; margin-bottom: 6px;">${escapeHtml(tag)}</div>
                ${metric ? `<div style="font-size: 24px; font-weight: 700; color: #2C2825; margin-bottom: 8px;">${escapeHtml(metric)}</div>` : ''}
                <div style="font-size: 14px; line-height: 1.6; color: #4A443E;">${escapeHtml(text)}</div>
            </div>
        `;
    });

    if (!briefingBody) {
        briefingBody = '<p style="color: #8C877D;">No completed investigations in current session.</p>';
    }

    const printWindow = window.open('', '_blank');
    if (!printWindow) {
        window.print();
        return;
    }
    printWindow.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>AXIOM Executive Boardroom Briefing</title>
            <style>
                body { font-family: 'Inter', -apple-system, sans-serif; background: #FAF7F2; color: #2C2825; padding: 40px; max-width: 900px; margin: 0 auto; }
                .header { border-bottom: 2px solid #2C2825; padding-bottom: 16px; margin-bottom: 28px; display: flex; justify-content: space-between; align-items: flex-end; }
                .brand { font-size: 26px; font-weight: 800; letter-spacing: -0.02em; }
                .date { font-size: 12px; color: #8C877D; }
                @media print { body { background: #FFFFFF; padding: 0; } }
            </style>
        </head>
        <body>
            <div class="header">
                <div>
                    <div class="brand">AXIOM</div>
                    <div style="font-size: 13px; color: #8C877D;">Ask. Analyze. Understand. · Executive Analytics Briefing</div>
                </div>
                <div class="date">${new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}</div>
            </div>
            ${briefingBody}
            <div style="font-size: 11px; color: #8C877D; margin-top: 40px; text-align: center; border-top: 1px solid #E5E1D8; padding-top: 16px;">
                Verified Database Query Engine · Olist E-Commerce Dataset · Generated by AXIOM Analytical Copilot
            </div>
        </body>
        </html>
    `);
    printWindow.document.close();
    printWindow.focus();
    setTimeout(() => {
        try { printWindow.print(); } catch (e) { console.warn("Print error:", e); }
    }, 400);
}

document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    renderWelcomeScreen();
});

