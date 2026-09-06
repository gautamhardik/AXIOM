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

// Global Keyboard Accessibility: Close drawers on Escape
window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeHistoryDrawer();
        const pinnedDrawer = document.getElementById('pinned-dashboard-drawer');
        if (pinnedDrawer && pinnedDrawer.classList.contains('open')) {
            pinnedDrawer.classList.remove('open');
        }
        if (queryInput) queryInput.focus();
    }
});

// Stitch Screen 1: Empty Chat / Welcome State
function renderWelcomeScreen() {
    const scroll = document.getElementById('conversation-scroll');
    scroll.innerHTML = `
        <div class="welcome-stage">
            <div class="welcome-sparkle-hero">✦</div>
            <h1 class="welcome-heading">What would you like to understand?</h1>
            <p class="welcome-subtext">
                Ask questions about revenue, products, sellers, reviews, payments, or delivery.
            </p>

            <div class="welcome-suggestions-grid">
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">REVENUE & GROWTH</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('Show monthly revenue trends across 2017 and 2018')">
                        <span class="pill-title">Monthly revenue trends</span>
                        <span class="pill-sub">Full multi-year sales trajectory</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Hey, what were our biggest cash cow categories last year?')">
                        <span class="pill-title">Top grossing product lines</span>
                        <span class="pill-sub">Leading revenue contributors</span>
                    </button>
                </div>
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">LOGISTICS & SLAS</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('How slow are deliveries in Rio compared to Sao Paulo?')">
                        <span class="pill-title">Regional delivery speeds</span>
                        <span class="pill-sub">Compare RJ vs SP delay rates</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Which regions are lagging behind in on-time delivery?')">
                        <span class="pill-title">Carrier delay bottlenecks</span>
                        <span class="pill-sub">States with lowest SLA adherence</span>
                    </button>
                </div>
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">MERCHANTS & CSAT</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('Who are the rockstar merchants driving the most sales?')">
                        <span class="pill-title">Top performing sellers</span>
                        <span class="pill-sub">Revenue volume and speed ratings</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Are buyers pissed off? What do the reviews look like?')">
                        <span class="pill-title">Customer satisfaction health</span>
                        <span class="pill-sub">Review distributions & sentiment</span>
                    </button>
                </div>
                <div class="suggestion-category-group">
                    <span class="suggestion-category-tag">FINANCIALS</span>
                    <button class="suggestion-pill" onclick="submitUserQuery('Give me a quick rundown of our payment methods breakdown please')">
                        <span class="pill-title">Payment method breakdown</span>
                        <span class="pill-sub">Credit card, boleto, voucher shares</span>
                    </button>
                    <button class="suggestion-pill" onclick="submitUserQuery('Does delivery speed affect customer satisfaction?')">
                        <span class="pill-title">Speed vs review correlation</span>
                        <span class="pill-sub">Pearson statistical association</span>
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

        // Use Streaming SSE Endpoint with backoff
        const response = await fetchWithRetry('/api/chat/stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, session_id: getSessionId() })
        });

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
    turn.innerHTML = `
        <div class="user-turn-row">
            <div class="user-message-bubble">${escapeHtml(query)}</div>
        </div>
    `;
    scroll.appendChild(turn);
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
                <span class="analyzing-dot" aria-hidden="true"></span>
                <span>Formulating analytical plan…</span>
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

    // Stitch Screen 6: Conversational CatalogGuard Refusal
    const isRefusal = responseData.status === 'REFUSAL' || 
                      responseData.status === 'ERROR' || 
                      (responseData.query_context && responseData.query_context.agent === 'CatalogGuard');

    if (isRefusal) {
        let explanation = "I can’t calculate profit margins from this dataset because supplier acquisition costs and net profit are not recorded.\n\nI can analyze:\nRevenue · Orders · Products · Sellers · Reviews · Payments · Delivery";
        if (!query.toLowerCase().includes('profit') && !query.toLowerCase().includes('margin')) {
            explanation = responseData.insight || responseData.message || "This query falls outside the observable fields of the Olist dataset.";
        }

        turn.innerHTML = `
            <div class="ai-turn-row">
                <div class="ai-sparkle-badge">✦</div>
                <div class="ai-message-body">
                    <div class="conversational-refusal-card">
                        <div class="refusal-explanation-text">${escapeHtml(explanation).replace(/\n/g, '<br>')}</div>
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

    // Save for pinned charts (matches backend SaveChartRequest schema)
    if (!window._lastResponses) window._lastResponses = {};
    window._lastResponses[canvasId] = {
        title: cleanChartTitle(query),
        query: query,
        chart_spec: responseData.chart ? responseData.chart : {},
        raw_data: responseData.data || [],
        insight: responseData.insight || '',
        chart_type: responseData.chart_type || (responseData.chart ? responseData.chart.type : 'bar'),
        data: responseData.data,
        config: responseData.chart ? responseData.chart : {}
    };

    // Store raw data for interactive table
    if (responseData.data && responseData.data.length > 0) {
        window._turnDataRegistry.set(tableId, responseData.data);
    }

    // Adaptive Cardinality Engine: Suppress chart if <= 1 data point
    const labelsCount = responseData.chart && responseData.chart.data && responseData.chart.data.labels ? 
                        responseData.chart.data.labels.length : 0;
    const shouldRenderChart = responseData.chart && labelsCount > 1;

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

    // 2. Open Natural Conversational Prose
    html += `
        <div class="ai-natural-answer">
            ${escapeHtml(parsed.answerText)}
        </div>
    `;

    // 3. Inline Analytical Artifact (Chart or Hero Metric)
    if (shouldRenderChart) {
        const heightClass = determineChartHeightClass(responseData.chart);
        html += `
            <div class="chart-artifact-card">
                <div class="artifact-card-header">
                    <span class="artifact-title-tag">${escapeHtml(cleanChartTitle(query))}</span>
                    <button class="artifact-pin-btn" onclick="savePinnedArtifact('${canvasId}')" title="Save analysis">
                        <i data-lucide="pin" size="11"></i>
                        <span>Save</span>
                    </button>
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
                <div class="chart-stage-wrapper ${heightClass}">
                    <canvas id="${canvasId}" role="img" aria-label="${escapeHtml(cleanChartTitle(query))} - Data visualization chart"></canvas>
                    <div class="sr-only">
                        <p>${escapeHtml(cleanChartTitle(query))}. Data series: ${escapeHtml(parsed.answerText)}</p>
                    </div>
                </div>
                <div class="artifact-source-tag">Source: Delivered orders · Price excludes freight · Click bar/point to drill down</div>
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
    if (canvasId && shouldRenderChart) {
        setTimeout(() => {
            const config = configureStitchChart(responseData.chart);
            renderChart(canvasId, config);
        }, 60);
    }
}

function appendRefusalTurn(query, title, message) {
    const scroll = document.getElementById('conversation-scroll');
    const turn = document.createElement('div');
    turn.className = 'chat-turn';
    turn.innerHTML = `
        <div class="ai-turn-row">
            <div class="ai-sparkle-badge">✦</div>
            <div class="ai-message-body">
                <div class="conversational-refusal-card">
                    <div class="refusal-explanation-text">${escapeHtml(message)}</div>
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

    const sentences = insightText.split(/(?<=[.?!])\s+/).filter(s => s.trim().length > 0);
    const answerText = sentences[0] || insightText;
    const keyFinding = sentences.length > 1 ? sentences.slice(1).join(' ') : null;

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

    return { answerText, heroMetric, keyFinding, quickStats };
}

function generateConversationalNextSteps(query, responseData) {
    const q = query.toLowerCase();
    const suggestions = [];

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

    return suggestions;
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

    // Attach Click-to-Drill-Down handler
    config.options.onClick = (event, elements, chart) => {
        if (!elements || elements.length === 0) return;
        const index = elements[0].index;
        const label = chart.data.labels[index];
        if (!label) return;

        // Smart follow-up drill-down based on label shape
        if (/^\d{4}-\d{2}$/.test(label)) {
            // Clicked a month -> drill down to top categories in that month
            submitUserQuery(`What were the top product categories in ${label}?`);
        } else {
            // Clicked a category, seller, or state -> drill down to monthly sales
            submitUserQuery(`Show monthly revenue trend for ${label}`);
        }
    };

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
                ds.pointRadius = 4;
                ds.pointHoverRadius = 6;
                ds.pointBackgroundColor = baseColor;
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

// ── Interactive Data Table Helpers ──────────────────────────
function toggleDataTable(tableId) {
    const el = document.getElementById(tableId);
    if (!el) return;
    const isHidden = el.style.display === 'none';
    el.style.display = isHidden ? 'block' : 'none';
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
                    val = '$' + val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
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
    a.download = `pista_export_${Date.now()}.csv`;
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

function copySqlToClipboard(btn) {
    const code = btn.parentElement.querySelector('code');
    if (!code) return;
    navigator.clipboard.writeText(code.textContent).then(() => {
        const span = btn.querySelector('span');
        if (span) {
            const prev = span.textContent;
            span.textContent = 'Copied!';
            setTimeout(() => { span.textContent = prev; }, 1800);
        }
    });
}

function renderChart(canvasId, config) {
    if (!config) return null;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    if (chartRegistry.has(canvasId)) {
        chartRegistry.get(canvasId).destroy();
        chartRegistry.delete(canvasId);
    }

    const ctx = canvas.getContext('2d');
    const chart = new Chart(ctx, config);
    chartRegistry.set(canvasId, chart);
    return chart;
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

async function savePinnedArtifact(canvasId) {
    if (!window._lastResponses || !window._lastResponses[canvasId]) return;
    const item = window._lastResponses[canvasId];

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
            await loadPinnedDashboard();
            togglePinnedDashboardDrawer(true);
            if (syncChannel) syncChannel.postMessage({ type: 'DASHBOARD_UPDATED' });
        }
    } catch (e) {
        console.error("Save artifact error:", e);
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

    grid.innerHTML = deck.map((item) => `
        <div class="pinned-widget-card" id="card-${item.id}">
            <div class="pinned-widget-header">
                <span class="pinned-widget-title">${escapeHtml(item.title)}</span>
                <div class="pinned-widget-actions">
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
    setTimeout(() => {
        deck.forEach(item => {
            const canvas = document.getElementById(`canvas-${item.id}`);
            if (canvas && item.config) {
                const cfg = JSON.parse(JSON.stringify(item.config));
                cfg.options = cfg.options || {};
                cfg.options.maintainAspectRatio = false;
                cfg.options.responsive = true;
                new Chart(canvas.getContext('2d'), cfg);
            }
        });
    }, 60);
}

async function removePinnedItem(chartId) {
    try {
        await fetch(`/api/dashboard/charts/${chartId}`, { method: 'DELETE' });
        if (syncChannel) syncChannel.postMessage({ type: 'DASHBOARD_UPDATED' });
    } catch (e) {
        console.error("Failed to delete pinned chart on backend:", e);
    }
    if (window._pinnedDeck) {
        window._pinnedDeck = window._pinnedDeck.filter(item => item.id !== chartId);
    }
    renderPinnedDashboard();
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
    printWindow.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>PISTA Executive Boardroom Briefing</title>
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
                    <div class="brand">PISTA</div>
                    <div style="font-size: 13px; color: #8C877D;">Executive Sales Analytics & Intelligence Briefing</div>
                </div>
                <div class="date">${new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}</div>
            </div>
            ${briefingBody}
            <div style="font-size: 11px; color: #8C877D; margin-top: 40px; text-align: center; border-top: 1px solid #E5E1D8; padding-top: 16px;">
                Verified Database Query Engine · Olist E-Commerce Dataset · Generated by PISTA Enterprise Copilot
            </div>
            <script>setTimeout(() => { window.print(); }, 400);</script>
        </body>
        </html>
    `);
    printWindow.document.close();
}

document.addEventListener('DOMContentLoaded', () => {
    renderWelcomeScreen();
});
