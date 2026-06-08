/**
 * Upgraded CloudGuard AI — Responsive Real-Time UI Script
 * ────────────────────────────────────────────────────────
 * Handles:
 * - Direct WebSockets client connection to FastAPI backend.
 * - Auto-reconnecting socket retry logic.
 * - Dynamic SVG Ring and Gauge animations.
 * - Chart.js drawing & on-the-fly live metric updates.
 * - Real-time DOM risk card inserts and fade-in transitions.
 * - UI-triggered pipeline executions with interactive spinners.
 */

let severityChartObj = null;
let topRisksChartObj = null;
let socket = null;

document.addEventListener("DOMContentLoaded", () => {
    // 1. Initialize static visual animations (fade-ins, counts, page load)
    initializeStaticAnimations();

    // 2. Initialize Premium Chart.js (only on analytics page)
    initializeCharts();

    // 3. Establish Live WebSocket Connection
    connectWebSocket();

    // 4. Hook up "Run Compliance Scan" UI CTA trigger
    setupScanButton();
});

// ─── Establish Real-Time WebSocket Channel ─────────────────────────────────────
function connectWebSocket() {
    const body = document.body;
    const wsUrl = body.getAttribute("data-ws-url");
    const s3Dot = document.getElementById("s3-badge-dot");
    const s3Text = document.getElementById("s3-badge-text");

    if (!wsUrl || wsUrl.includes("None")) {
        console.warn("[SOCKET] No WebSocket URL provided. Skipping socket connection.");
        return;
    }

    console.log(`[SOCKET] Establishing WebSocket connection to ${wsUrl}...`);
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        console.log("[SOCKET] WebSocket Connection Successful.");
        if (s3Dot) s3Dot.classList.add("online");
    };

    socket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            console.log("[SOCKET] Message Received:", data);
            
            // Handle specific broadcast events
            if (data.event === "connection_established") {
                if (s3Dot && s3Text) {
                    if (data.storage_mode === "AWS_S3") {
                        s3Dot.style.background = "#10b981"; // Vibrant Emerald
                        s3Text.textContent = `S3 Store: ${data.bucket || "Connected"}`;
                    } else {
                        s3Dot.style.background = "#6366f1"; // Sleek Indigo
                        s3Text.textContent = "Local SQLite DB";
                    }
                }
            } else if (data.event === "s3_updated") {
                console.log("[SOCKET] S3 updated! Commencing dynamic live update...");
                playSyncPulse();
                updateDashboardUI(data);
            } else if (data.event === "pipeline_status") {
                updatePipelineStatusUI(data.status);
            }
        } catch (e) {
            console.error("[SOCKET] Error parsing WebSocket message:", e);
        }
    };

    socket.onerror = (err) => {
        console.error("[SOCKET] WebSocket Error:", err);
    };

    socket.onclose = () => {
        console.warn("[SOCKET] WebSocket closed. Attempting auto-reconnect in 5 seconds...");
        if (s3Dot) {
            s3Dot.classList.remove("online");
            s3Dot.style.background = "#f43f5e"; // Reset red
            if (s3Text) s3Text.textContent = "Reconnecting...";
        }
        setTimeout(connectWebSocket, 5000);
    };
}

// ─── Trigger Background Compliance Scans ──────────────────────────────────────
function setupScanButton() {
    const scanBtn = document.getElementById("run-scan-btn");
    if (!scanBtn) return;

    scanBtn.addEventListener("click", () => {
        // Prevent double triggers
        if (scanBtn.disabled) return;
        
        console.log("[PIPELINE] Launching live cloud compliance scan...");
        setScanButtonState(true);

        // Call FastAPI through Django proxy view
        fetch("/api/run-pipeline/", {
            method: "POST",
            headers: {
                "X-CSRFToken": getCookie("csrftoken"),
                "Content-Type": "application/json"
            }
        })
        .then(response => {
            if (!response.ok) {
                throw new Error("HTTP error " + response.status);
            }
            return response.json();
        })
        .then(data => {
            console.log("[PIPELINE] Subprocess run triggered:", data);
        })
        .catch(err => {
            console.error("[PIPELINE] Trigger failed:", err);
            setScanButtonState(false);
            showBannerNotification("Scan initialization failed. Check backend console.", "error");
        });
    });
}

function setScanButtonState(running) {
    const btn = document.getElementById("run-scan-btn");
    if (!btn) return;
    
    const textEl = btn.querySelector(".scan-text");
    const iconEl = btn.querySelector(".scan-icon");
    
    if (running) {
        btn.disabled = true;
        btn.style.opacity = "0.7";
        btn.style.cursor = "not-allowed";
        if (textEl) textEl.textContent = "Scanning Cloud...";
        if (iconEl) {
            iconEl.textContent = "⚙️";
            iconEl.style.display = "inline-block";
            iconEl.style.animation = "spin 1.5s linear infinite";
        }
    } else {
        btn.disabled = false;
        btn.style.opacity = "1";
        btn.style.cursor = "pointer";
        if (textEl) textEl.textContent = "Run Compliance Scan";
        if (iconEl) {
            iconEl.textContent = "⚡";
            iconEl.style.animation = "none";
        }
    }
}

function updatePipelineStatusUI(status) {
    if (status === "running") {
        setScanButtonState(true);
        showBannerNotification("Compliance scan actively running in background...", "info");
    } else if (status === "success") {
        setScanButtonState(false);
        showBannerNotification("Scan completed successfully! Syncing live dashboard...", "success");
        // Reload page if not in S3 WebSocket broadcast mode to fetch fresh Django templates
        setTimeout(() => { location.reload(); }, 1500);
    } else if (status === "failed") {
        setScanButtonState(false);
        showBannerNotification("Compliance scan failed. See logs.", "error");
    }
}

// ─── Real-Time UI Updater ──────────────────────────────────────────────────────
function updateDashboardUI(payload) {
    const scoreData = payload.compliance_score;
    const risksData = payload.risks;
    const statsData = payload.stats;

    // 1. Update Compliance Score Circle
    const scoreValEl = document.querySelector(".score-number");
    const scoreGradeEl = document.querySelector(".score-grade");
    const ringEl = document.querySelector(".ring-fill");
    
    if (scoreValEl && scoreData.score !== undefined) {
        animateCount(scoreValEl, parseInt(scoreValEl.textContent) || 0, scoreData.score, 1000, String(scoreData.score));
        
        // Update SVG circle stroke
        if (ringEl) {
            const finalOffset = 326.7 - (scoreData.score / 100) * 326.7;
            ringEl.style.transition = "stroke-dashoffset 1s cubic-bezier(0.4, 0, 0.2, 1)";
            ringEl.style.strokeDashoffset = String(finalOffset);
            
            // Adjust ring color according to score
            const color = scoreData.score >= 80 ? "#10b981" : scoreData.score >= 60 ? "#f59e0b" : "#f43f5e";
            ringEl.style.stroke = color;
            if (scoreGradeEl) {
                scoreGradeEl.textContent = scoreData.grade || "--";
                scoreGradeEl.style.color = color;
            }
        }
    }

    // 2. Update Total Logs and Risks Counter Cards
    const totalLogsEl = document.querySelector(".score-meta-item:nth-child(1) .meta-value") || document.querySelector(".stats-grid .stat-card:nth-child(2) .stat-value");
    const totalRisksEl = document.querySelector(".score-meta-item:nth-child(2) .meta-value") || document.querySelector(".stats-grid .stat-card:nth-child(1) .stat-value");
    
    if (totalLogsEl && scoreData.total_logs) {
        totalLogsEl.textContent = scoreData.total_logs.toLocaleString();
    }
    if (totalRisksEl && scoreData.total_risks !== undefined) {
        totalRisksEl.textContent = String(scoreData.total_risks);
    }

    // 3. Update Severity Counts Pills
    const critEl = document.querySelector(".sev-pill.critical .sev-count") || document.querySelector(".stats-grid .stat-card:nth-child(1) .stat-value");
    const highEl = document.querySelector(".sev-pill.high .sev-count");
    const medEl = document.querySelector(".sev-pill.medium .sev-count");
    
    if (critEl && scoreData.critical !== undefined) critEl.textContent = String(scoreData.critical);
    if (highEl && scoreData.high !== undefined) highEl.textContent = String(scoreData.high);
    if (medEl && scoreData.medium !== undefined) medEl.textContent = String(scoreData.medium);

    // 4. Smoothly Re-populate Risk Feeds
    const riskFeed = document.querySelector(".risk-feed");
    if (riskFeed && risksData) {
        riskFeed.innerHTML = ""; // Clear
        
        if (risksData.length === 0) {
            riskFeed.innerHTML = '<div class="empty-state"><p>No risks detected — your cloud is clean! ✅</p></div>';
        } else {
            risksData.forEach((risk, i) => {
                const card = document.createElement("div");
                card.className = `risk-card ${risk.severity.toLowerCase()}`;
                card.style.opacity = "0";
                card.style.transform = "translateY(12px)";
                card.style.animation = "fadeInCard 0.4s forwards";
                card.style.animationDelay = `${i * 60}ms`;

                let samplesHTML = "";
                if (risk.samples && risk.samples.length > 0) {
                    const keys = Object.keys(risk.samples[0]);
                    samplesHTML = `
                        <details class="risk-samples">
                            <summary>View sample record(s) ▾</summary>
                            <table class="sample-table">
                                <thead>
                                    <tr>${keys.map(k => `<th>${k}</th>`).join("")}</tr>
                                </thead>
                                <tbody>
                                    ${risk.samples.map(s => `
                                        <tr>${keys.map(k => `<td title="${s[k]}">${String(s[k]).substring(0, 30)}</td>`).join("")}</tr>
                                    `).join("")}
                                </tbody>
                            </table>
                        </details>
                    `;
                }

                card.innerHTML = `
                    <span class="risk-sev-badge ${risk.severity.toLowerCase()}">${risk.severity}</span>
                    <div class="risk-body">
                        <div class="risk-title">${risk.risk_type}</div>
                        <div class="risk-desc">${risk.description}</div>
                        <div class="risk-meta-row">
                            <span class="risk-count-chip">Affected Events: <span class="count-num">${risk.count}</span></span>
                        </div>
                        ${samplesHTML}
                    </div>
                `;
                riskFeed.appendChild(card);
            });
        }
    }

    // 5. Dynamic Chart.js Redraw
    if (statsData) {
        updateChartObjects(statsData);
    }
}

// ─── Initialize Premium Canvas Charts ──────────────────────────────────────────
function initializeCharts() {
    const sevCanvas = document.getElementById("severityChart");
    const risksCanvas = document.getElementById("topRisksChart");
    
    if (!sevCanvas || !risksCanvas) return; // Only run on analytics page
    
    // Retrieve context data from JSON tags injected by Django
    const sevRaw = document.getElementById("initial-severity-data").textContent;
    const risksRaw = document.getElementById("initial-top-risks-data").textContent;
    
    const sevData = JSON.parse(sevRaw || "[]");
    const risksData = JSON.parse(risksRaw || "[]");

    console.log("[CHARTS] Building dashboard canvas graphics...", { sevData, risksData });

    // Chart.js Theme Configuration
    Chart.defaults.color = '#94a3b8'; // Slate 400
    Chart.defaults.font.family = 'Inter, system-ui, sans-serif';

    // 1. Severity Distribution Bar Chart
    const sevLabels = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
    const sevValues = sevLabels.map(label => {
        const item = sevData.find(d => d.severity.toUpperCase() === label);
        return item ? item.count : 0;
    });

    severityChartObj = new Chart(sevCanvas, {
        type: 'bar',
        data: {
            labels: sevLabels,
            datasets: [{
                data: sevValues,
                backgroundColor: [
                    'rgba(244, 63, 94, 0.85)',  // CRITICAL: Red-500
                    'rgba(249, 115, 22, 0.85)',  // HIGH: Orange-500
                    'rgba(245, 158, 11, 0.85)',  // MEDIUM: Amber-500
                    'rgba(16, 185, 129, 0.85)'   // LOW: Emerald-500
                ],
                borderColor: ['#f43f5e', '#f97316', '#f59e0b', '#10b981'],
                borderWidth: 1.5,
                borderRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { grid: { color: 'rgba(255,255,255,0.06)' }, ticks: { precision: 0 } },
                x: { grid: { display: false } }
            }
        }
    });

    // 2. Top Risk Categories Horizontal Bar Chart
    const sortedRisks = risksData.sort((a, b) => b.count - a.count).slice(0, 6);
    const riskLabels = sortedRisks.map(r => r.risk_type);
    const riskValues = sortedRisks.map(r => r.count);

    topRisksChartObj = new Chart(risksCanvas, {
        type: 'bar',
        data: {
            labels: riskLabels,
            datasets: [{
                data: riskValues,
                backgroundColor: 'rgba(99, 102, 241, 0.25)', // Indigo transparent
                borderColor: '#6366f1',
                borderWidth: 2,
                borderRadius: 4
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { grid: { color: 'rgba(255,255,255,0.06)' }, ticks: { precision: 0 } },
                y: { grid: { display: false } }
            }
        }
    });
}

function updateChartObjects(stats) {
    if (!severityChartObj || !topRisksChartObj) return;

    // Update Severity Chart
    const sevLabels = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
    const sevValues = sevLabels.map(label => {
        const item = stats.severity_breakdown.find(d => d.severity.toUpperCase() === label);
        return item ? item.count : 0;
    });
    severityChartObj.data.datasets[0].data = sevValues;
    severityChartObj.update();

    // Update Top Risks Chart
    const sortedRisks = stats.top_risks.sort((a, b) => b.count - a.count).slice(0, 6);
    topRisksChartObj.data.labels = sortedRisks.map(r => r.risk_type);
    topRisksChartObj.data.datasets[0].data = sortedRisks.map(r => r.count);
    topRisksChartObj.update();
    
    console.log("[CHARTS] Redraw complete.");
}

// ─── Play Visual Sync Pulse ──────────────────────────────────────────────────
function playSyncPulse() {
    const mainEl = document.querySelector(".main-content");
    if (!mainEl) return;
    
    // Quick flashing overlay indicating real-time sync completed
    mainEl.style.transition = "box-shadow 0.3s ease";
    mainEl.style.boxShadow = "inset 0 0 40px rgba(16, 185, 129, 0.15)";
    setTimeout(() => {
        mainEl.style.boxShadow = "none";
    }, 400);
}

// ─── Static Visual Animations (Standard on load) ──────────────────────────────
function initializeStaticAnimations() {
    // Score ring fill on load
    const ring = document.querySelector(".ring-fill");
    if (ring) {
        const finalOffset = ring.getAttribute("stroke-dashoffset");
        ring.style.strokeDashoffset = "326.7";
        requestAnimationFrame(() => {
            ring.style.transition = "stroke-dashoffset 1.5s cubic-bezier(0.4, 0, 0.2, 1)";
            ring.style.strokeDashoffset = finalOffset;
        });
    }

    // Number counters count-up animation
    document.querySelectorAll(".stat-value, .sev-count").forEach(el => {
        const text = el.textContent.trim();
        const num = parseInt(text.replace(/[^0-9]/g, ""), 10);
        if (!isNaN(num) && num > 0 && !text.includes("/")) {
            animateCount(el, 0, num, 1200, text);
        }
    });

    // Stagger animation delays for risk feeds
    document.querySelectorAll(".risk-card").forEach((card, i) => {
        card.style.animationDelay = `${Math.min(i * 50, 300)}ms`;
    });
}

function animateCount(el, from, to, duration, original) {
    const start = performance.now();
    const update = ts => {
        const progress = Math.min((ts - start) / duration, 1);
        const val = Math.round(from + (to - from) * easeOut(progress));
        el.textContent = original.includes(",") ? val.toLocaleString() : String(val);
        if (progress < 1) requestAnimationFrame(update);
        else el.textContent = original; // Restore exact original string
    };
    requestAnimationFrame(update);
}
function easeOut(t) { return 1 - Math.pow(1 - t, 3); }

// ─── Global Banner Notifications ──────────────────────────────────────────────
function showBannerNotification(message, type = "success") {
    // Delete any existing banners
    const existing = document.querySelector(".live-banner-toast");
    if (existing) existing.remove();

    const banner = document.createElement("div");
    banner.className = "live-banner-toast";
    
    // Choose colors according to type
    let bg = "linear-gradient(135deg, #10b981 0%, #059669 100%)"; // Success Green
    if (type === "error") bg = "linear-gradient(135deg, #ef4444 0%, #dc2626 100%)"; // Error Red
    if (type === "info") bg = "linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)";  // Info Blue

    banner.style.cssText = `
        position: fixed;
        bottom: 24px;
        right: 24px;
        background: ${bg};
        color: white;
        padding: 12px 24px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 14px;
        box-shadow: 0 10px 25px rgba(0,0,0,0.3);
        z-index: 1000;
        opacity: 0;
        transform: translateY(20px);
        transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
    `;
    banner.textContent = message;
    
    document.body.appendChild(banner);
    
    // Slide-in
    setTimeout(() => {
        banner.style.opacity = "1";
        banner.style.transform = "translateY(0)";
    }, 50);

    // Fade-out
    setTimeout(() => {
        banner.style.opacity = "0";
        banner.style.transform = "translateY(20px)";
        setTimeout(() => banner.remove(), 400);
    }, 4500);
}

// ─── Utility Helpers ───────────────────────────────────────────────────────────
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== "") {
        const cookies = document.cookie.split(";");
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + "=")) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}
