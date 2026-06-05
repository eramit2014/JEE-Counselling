document.addEventListener('DOMContentLoaded', () => {
    console.log("JoSAA Analytics Dashboard JS initialized. v1.0.3");

    // Tab Logic
    const tabs = {
        predictor: { btn: document.getElementById('tab-predictor'), view: document.getElementById('predictor-view') },
        score:     { btn: document.getElementById('tab-score'),     view: document.getElementById('score-view') },
        trends:    { btn: document.getElementById('tab-trends'),    view: document.getElementById('trends-view') },
        nirf:      { btn: document.getElementById('tab-nirf'),      view: document.getElementById('nirf-view') },
        seats:     { btn: document.getElementById('tab-seats'),     view: document.getElementById('seats-view') },
        mp_dte:    { btn: document.getElementById('tab-mp-dte'),    view: document.getElementById('mp-dte-view') }
    };

    // Verify all tab elements exist in DOM (helps catch cache issues)
    Object.entries(tabs).forEach(([key, val]) => {
        if (!val.btn) console.warn(`Tab button for '${key}' is missing in DOM.`);
        if (!val.view) console.warn(`Tab view for '${key}' is missing in DOM.`);
    });

    function switchTab(activeKey) {
        console.log(`Switching to tab: ${activeKey}`);
        Object.entries(tabs).forEach(([key, { btn, view }]) => {
            if (!btn || !view) return;
            if (key === activeKey) {
                btn.classList.add('active');
                view.style.display = 'flex';
            } else {
                btn.classList.remove('active');
                view.style.display = 'none';
            }
        });
    }

    if (tabs.predictor.btn) tabs.predictor.btn.addEventListener('click', () => switchTab('predictor'));
    if (tabs.score.btn) tabs.score.btn.addEventListener('click', () => switchTab('score'));
    if (tabs.trends.btn) tabs.trends.btn.addEventListener('click', () => switchTab('trends'));
    if (tabs.nirf.btn) tabs.nirf.btn.addEventListener('click', () => { switchTab('nirf'); initNirfRankings(); });
    if (tabs.seats.btn) tabs.seats.btn.addEventListener('click', () => { switchTab('seats'); initSeatMatrix(); });
    if (tabs.mp_dte.btn) tabs.mp_dte.btn.addEventListener('click', () => { switchTab('mp_dte'); initMpDteDashboard(); });

    // ========================================
    // PREDICTOR ENGINE (existing rank-based)
    // ========================================
    const predictBtn = document.getElementById('predict-btn');
    const rankInput = document.getElementById('rank');
    const categorySelect = document.getElementById('category');
    const yearSelect = document.getElementById('year');
    const roundSelect = document.getElementById('round');
    const resultsBody = document.getElementById('results-body');
    const statsText = document.getElementById('result-stats');

    predictBtn.addEventListener('click', async () => {
        const rank = parseInt(rankInput.value);
        if (!rank || rank <= 0) { alert("Please enter a valid rank."); return; }

        const category = categorySelect.value;
        const year = yearSelect.value;
        const round = roundSelect.value;
        const gender = document.getElementById('gender').value;

        predictBtn.disabled = true;
        predictBtn.textContent = 'Predicting...';
        statsText.textContent = 'Querying historical data...';
        resultsBody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:40px;"><div style="opacity:0.5">Loading possibilities...</div></td></tr>`;

        try {
            const response = await fetch(`api.php?rank=${rank}&category=${encodeURIComponent(category)}&gender=${encodeURIComponent(gender)}&year=${year}&round=${round}`);
            const result = await response.json();
            if (result.status === 'success') {
                renderResults(result.data, rank);
                statsText.textContent = `Found ${result.count} matching programs in ${year} Round ${round}`;
            } else { showError("API Error: " + result.message); }
        } catch (error) { showError("Failed to fetch data. Is the PHP server running? " + error.message); }
        finally { predictBtn.disabled = false; predictBtn.textContent = 'Find Colleges'; }
    });

    const quotaMap = { 'AI':'All India','HS':'Home State','OS':'Other State','GO':'Goa','JK':'Jammu & Kashmir','LA':'Ladakh','AP':'Andhra Pradesh' };
    const categoryMap = { 'OPEN':'General','OPEN (PwD)':'General (PwD)','OBC-NCL':'OBC-NCL','OBC-NCL (PwD)':'OBC-NCL (PwD)','SC':'Scheduled Caste','SC (PwD)':'SC (PwD)','ST':'Scheduled Tribe','ST (PwD)':'ST (PwD)','EWS':'EWS','EWS (PwD)':'EWS (PwD)' };

    function formatPlacementInfo(item) {
        if (!item) return '';
        const ugPct = item.ug_placement_pct || item.ug_placement_percentage;
        const ugSal = item.ug_median_salary;
        const pgPct = item.pg_placement_pct || item.pg_placement_percentage;
        const pgSal = item.pg_median_salary;

        if (!ugPct && !ugSal && !pgPct && !pgSal) {
            return '';
        }
        
        let parts = [];
        if (ugPct || ugSal) {
            let ugText = '<span class="placement-ug-label">UG:</span>';
            if (ugPct) {
                ugText += ` <span class="placement-val">${parseFloat(ugPct).toFixed(1)}%</span>`;
            }
            if (ugSal) {
                const lpa = (parseFloat(ugSal) / 100000).toFixed(1);
                ugText += ` <span class="salary-val">💰 ${lpa} LPA</span>`;
            }
            parts.push(ugText);
        }
        
        if (pgPct || pgSal) {
            let pgText = '<span class="placement-pg-label">PG:</span>';
            if (pgPct) {
                pgText += ` <span class="placement-val">${parseFloat(pgPct).toFixed(1)}%</span>`;
            }
            if (pgSal) {
                const lpa = (parseFloat(pgSal) / 100000).toFixed(1);
                pgText += ` <span class="salary-val">💰 ${lpa} LPA</span>`;
            }
            parts.push(pgText);
        }
        
        if (parts.length === 0) return '';
        
        return `<div class="placement-inline-stats">💼 ${parts.join(' &nbsp;|&nbsp; ')}</div>`;
    }

    function renderResults(data, userRank) {
        if (data.length === 0) {
            resultsBody.innerHTML = `<tr class="empty-state"><td colspan="7"><div class="empty-icon">😢</div><h3>No Matches Found</h3><p>Try a different round, year, or category.</p></td></tr>`;
            return;
        }
        let html = '';
        data.forEach(item => {
            const closingRank = parseInt(item.ClosingRank);
            const margin = closingRank - userRank;
            let marginHtml = '';
            if (margin > 2000) marginHtml = `<span class="badge-safe" style="color:#10b981;background:rgba(16,185,129,0.1);">Very Safe (+${margin})</span>`;
            else if (margin > 500) marginHtml = `<span class="badge-safe" style="color:#3b82f6;background:rgba(59,130,246,0.1);">Safe (+${margin})</span>`;
            else marginHtml = `<span class="badge-safe" style="color:#f59e0b;background:rgba(245,158,11,0.1);">Borderline (+${margin})</span>`;
            const fullQuota = quotaMap[item.Quota] ? `<abbr title="${quotaMap[item.Quota]}">${item.Quota}</abbr> <span style="font-size:0.75rem;color:#64748b;display:block;">${quotaMap[item.Quota]}</span>` : item.Quota;
            const fullCategory = categoryMap[item.Category] ? `<abbr title="${categoryMap[item.Category]}">${item.Category}</abbr>` : item.Category;
            const genderText = item.Gender ? `<span style="font-size:0.75rem;color:#64748b;display:block;">${item.Gender.replace(' (including Supernumerary)','')}</span>` : '';
            const nirfDisplay = item.NirfRank ? `<span class="badge-nirf">#${item.NirfRank}</span>` : '<span style="color:var(--text-muted);opacity:0.4;">--</span>';
            const placementHtml = formatPlacementInfo(item);
            html += `<tr>
                <td style="font-weight:600">
                    <div>${item.Institute}</div>
                    ${placementHtml}
                </td>
                <td>${nirfDisplay}</td>
                <td style="color:#cbd5e1;font-size:0.85rem">${item.Program} ${genderText}</td>
                <td>${fullQuota}</td>
                <td>${fullCategory}</td>
                <td style="font-family:monospace;font-size:1.1rem">${item.ClosingRank}</td>
                <td>${marginHtml}</td>
            </tr>`;
        });
        resultsBody.innerHTML = html;
    }

    function showError(msg) {
        statsText.textContent = 'Error occurred';
        resultsBody.innerHTML = `<tr class="empty-state"><td colspan="6"><div class="empty-icon" style="color:#ef4444">⚠️</div><h3 style="color:#ef4444">Error</h3><p>${msg}</p></td></tr>`;
    }

    // ========================================
    // 2026 SCORE-BASED PREDICTOR
    // ========================================
    let trendData = null; // will be loaded once

    // Parse score-rank lookup table from the JSON.
    // Each entry has "score": "201 - 210", "percentile": "99.795 - 99.845", "rank": "1888 - 1375"
    // We build a sorted array of { scoreLow, scoreHigh, percLow, percHigh, rankLow, rankHigh }
    function buildLookupTable(scorePercentileArr) {
        const table = [];
        scorePercentileArr.forEach(row => {
            const scores = row.score.split(/[-–]/).map(s => parseFloat(s.trim())).filter(n => !isNaN(n));
            const percs  = row.percentile.split(/[-–]/).map(s => parseFloat(s.trim())).filter(n => !isNaN(n));
            const ranks  = row.rank.split(/[-–]/).map(s => parseFloat(s.trim())).filter(n => !isNaN(n));
            if (scores.length >= 2 && percs.length >= 2 && ranks.length >= 2) {
                table.push({
                    scoreLow: Math.min(...scores), scoreHigh: Math.max(...scores),
                    percLow: Math.min(...percs),   percHigh: Math.max(...percs),
                    rankLow: Math.min(...ranks),   rankHigh: Math.max(...ranks)
                });
            }
        });
        // Sort descending by scoreHigh so that we can search top-down
        table.sort((a, b) => b.scoreHigh - a.scoreHigh);
        return table;
    }

    function estimateRankFromScore(score, lookupTable) {
        // Find the bracket this score falls into
        for (const row of lookupTable) {
            if (score >= row.scoreLow && score <= row.scoreHigh) {
                // Linear interpolation within the bracket
                const fraction = (row.scoreHigh - score) / Math.max(1, row.scoreHigh - row.scoreLow);
                const estRank = Math.round(row.rankLow + fraction * (row.rankHigh - row.rankLow));
                const estPerc = row.percHigh - fraction * (row.percHigh - row.percLow);
                return { rank: estRank, percentile: estPerc.toFixed(4) };
            }
        }
        // If above highest bracket
        if (lookupTable.length > 0 && score > lookupTable[0].scoreHigh) {
            return { rank: 1, percentile: '100.0000' };
        }
        // If below lowest bracket
        if (lookupTable.length > 0) {
            const last = lookupTable[lookupTable.length - 1];
            return { rank: last.rankHigh + 50000, percentile: '< ' + last.percLow.toFixed(2) };
        }
        return null;
    }

    const scorePredictBtn = document.getElementById('score-predict-btn');
    const scoreResultsBody = document.getElementById('score-results-body');
    const scoreStats = document.getElementById('score-stats');

    scorePredictBtn.addEventListener('click', async () => {
        const score = parseInt(document.getElementById('nta-score').value);
        if (!score || score < 1 || score > 300) { alert("Please enter a valid NTA score (1-300)."); return; }

        const category = document.getElementById('score-category').value;
        const gender = document.getElementById('score-gender').value;

        // Ensure trend data is loaded
        if (!trendData) {
            try {
                const res = await fetch('trend_data.json?v=1.0.3');
                trendData = await res.json();
            } catch(e) { alert("Could not load trend data: " + e.message); return; }
        }

        // Build lookup from 2025 data (closest proxy for 2026)
        const rawTable = trendData.score_percentile?.['2025'];
        if (!rawTable) { alert("Score-Percentile reference data for 2025 not found."); return; }
        const lookup = buildLookupTable(rawTable);
        const estimate = estimateRankFromScore(score, lookup);
        if (!estimate) { alert("Could not estimate rank for that score."); return; }

        // Show conversion card
        const convCard = document.getElementById('score-conversion-card');
        convCard.style.display = 'flex';
        document.getElementById('conv-score').textContent = score + ' / 300';
        document.getElementById('conv-percentile').textContent = estimate.percentile;
        document.getElementById('conv-rank').textContent = '~' + estimate.rank.toLocaleString();

        // Query multiple years to build probability
        scorePredictBtn.disabled = true;
        scorePredictBtn.textContent = 'Analyzing...';
        scoreStats.textContent = 'Querying across 2023, 2024, 2025 for probability analysis...';
        scoreResultsBody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:40px"><div style="opacity:0.5">Running multi-year analysis...</div></td></tr>`;

        const yearsToQuery = [2023, 2024, 2025];
        const allResults = {};

        try {
            for (const yr of yearsToQuery) {
                const url = `api.php?rank=${estimate.rank}&category=${encodeURIComponent(category)}&gender=${encodeURIComponent(gender)}&year=${yr}&round=6`;
                const resp = await fetch(url);
                if (!resp.ok) {
                    throw new Error(`HTTP error! status: ${resp.status}`);
                }
                const json = await resp.json();
                if (json.status === 'success') {
                    json.data.forEach(item => {
                        const key = `${item.Institute}|||${item.Program}|||${item.Quota}|||${item.Category}`;
                        if (!allResults[key]) {
                            allResults[key] = {
                                institute: item.Institute,
                                program: item.Program,
                                quota: item.Quota,
                                category: item.Category,
                                closingRanks: [],
                                yearsFound: [],
                                nirfRank: item.NirfRank,
                                ug_placement_pct: item.ug_placement_pct,
                                ug_median_salary: item.ug_median_salary,
                                pg_placement_pct: item.pg_placement_pct,
                                pg_median_salary: item.pg_median_salary
                            };
                        }
                        allResults[key].closingRanks.push(parseInt(item.ClosingRank));
                        allResults[key].yearsFound.push(yr);
                    });
                } else {
                    throw new Error(`API Error (${yr}): ${json.message}`);
                }
            }

            // Convert to array and calculate probability
            const resultArr = Object.values(allResults).map(item => {
                const avgRank = Math.round(item.closingRanks.reduce((a,b)=>a+b,0) / item.closingRanks.length);
                const yearCount = item.yearsFound.length;
                // Probability logic:
                //   Appeared in 3/3 years AND rank has margin > 500 => High (85-95%)
                //   Appeared in 2/3 years OR margin 0-500 => Medium (50-75%)
                //   Appeared in 1/3 years => Low (20-40%)
                const margin = avgRank - estimate.rank;
                let probPercent, probLabel, probClass;

                if (yearCount === 3 && margin > 1000) {
                    probPercent = 90 + Math.min(5, Math.floor(margin / 2000));
                    probLabel = 'High'; probClass = 'prob-high';
                } else if (yearCount === 3 && margin > 0) {
                    probPercent = 70 + Math.min(15, Math.floor(margin / 200));
                    probLabel = 'High'; probClass = 'prob-high';
                } else if (yearCount === 2 && margin > 500) {
                    probPercent = 60 + Math.min(15, Math.floor(margin / 500));
                    probLabel = 'Medium'; probClass = 'prob-medium';
                } else if (yearCount === 2) {
                    probPercent = 45 + Math.min(15, Math.floor(margin / 300));
                    probLabel = 'Medium'; probClass = 'prob-medium';
                } else {
                    probPercent = 20 + Math.min(15, Math.floor(margin / 500));
                    probLabel = 'Low'; probClass = 'prob-low';
                }
                probPercent = Math.max(5, Math.min(95, probPercent));

                return { ...item, avgRank, probPercent, probLabel, probClass };
            });

            // Sort: High probability first, then by avg rank ascending
            resultArr.sort((a, b) => {
                if (a.probPercent !== b.probPercent) return b.probPercent - a.probPercent;
                return a.avgRank - b.avgRank;
            });

            // Render
            if (resultArr.length === 0) {
                scoreResultsBody.innerHTML = `<tr class="empty-state"><td colspan="7"><div class="empty-icon">😢</div><h3>No Matches Found</h3><p>Your estimated rank (~${estimate.rank.toLocaleString()}) didn't match any programs across 2023-2025. Try a higher score.</p></td></tr>`;
                scoreStats.textContent = `Estimated Rank: ~${estimate.rank.toLocaleString()} | No matches found.`;
            } else {
                let html = '';
                resultArr.forEach(item => {
                    const barColor = item.probClass === 'prob-high' ? '#10b981' : item.probClass === 'prob-medium' ? '#3b82f6' : '#f59e0b';
                    const fullQuota = quotaMap[item.quota] ? `<abbr title="${quotaMap[item.quota]}">${item.quota}</abbr><span style="font-size:0.75rem;color:#64748b;display:block">${quotaMap[item.quota]}</span>` : item.quota;
                    const nirfDisplay = item.nirfRank ? `<span class="badge-nirf">#${item.nirfRank}</span>` : '<span style="color:var(--text-muted);opacity:0.4;">--</span>';
                    const placementHtml = formatPlacementInfo(item);
                    html += `<tr>
                        <td style="font-weight:600">
                            <div>${item.institute}</div>
                            ${placementHtml}
                        </td>
                        <td>${nirfDisplay}</td>
                        <td style="color:#cbd5e1;font-size:0.85rem">${item.program}</td>
                        <td>${fullQuota}</td>
                        <td>${item.category}</td>
                        <td style="font-family:monospace;font-size:1.1rem">${item.avgRank.toLocaleString()}</td>
                        <td>
                            <span class="prob-badge ${item.probClass}">
                                ${item.probLabel} ${item.probPercent}%
                            </span>
                            <div class="prob-bar" style="margin-top:4px">
                                <div class="prob-bar-fill" style="width:${item.probPercent}%;background:${barColor}"></div>
                            </div>
                            <div style="font-size:0.7rem;color:#64748b;margin-top:2px">${item.yearsFound.length}/3 yrs</div>
                        </td>
                    </tr>`;
                });
                scoreResultsBody.innerHTML = html;
                scoreStats.textContent = `Est. Rank: ~${estimate.rank.toLocaleString()} | Found ${resultArr.length} programs | ${resultArr.filter(r=>r.probLabel==='High').length} High, ${resultArr.filter(r=>r.probLabel==='Medium').length} Medium, ${resultArr.filter(r=>r.probLabel==='Low').length} Low probability`;
            }
        } catch(e) {
            scoreResultsBody.innerHTML = `<tr class="empty-state"><td colspan="7"><div class="empty-icon" style="color:#ef4444">⚠️</div><h3 style="color:#ef4444">Error</h3><p>${e.message}</p></td></tr>`;
        } finally {
            scorePredictBtn.disabled = false;
            scorePredictBtn.textContent = 'Predict Colleges';
        }
    });

    // ========================================
    // TREND ANALYTICS
    // ========================================
    async function initTrends() {
        try {
            if (!trendData) {
                const res = await fetch('trend_data.json?v=1.0.3');
                trendData = await res.json();
            }
            const data = trendData;

            // 1. Attendance Chart (Bar)
            const ctxAtt = document.getElementById('attendanceChart').getContext('2d');
            new Chart(ctxAtt, {
                type: 'bar',
                data: {
                    labels: data.yearly_attendance.map(d => `${d.year} (${d.session})`),
                    datasets: [
                        { label: 'Registered', data: data.yearly_attendance.map(d => d.registered), backgroundColor: 'rgba(59, 130, 246, 0.7)', borderRadius: 4 },
                        { label: 'Appeared', data: data.yearly_attendance.map(d => d.appeared), backgroundColor: 'rgba(16, 185, 129, 0.7)', borderRadius: 4 }
                    ]
                },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    plugins: { legend: { labels: { color: '#f8fafc' } } },
                    scales: {
                        y: { ticks: { color: '#94a3b8' }, grid: { color: '#334155' } },
                        x: { ticks: { color: '#94a3b8' }, grid: { display: false } }
                    }
                }
            });

            // 2. Cutoff Chart (Doughnut)
            const ctxCut = document.getElementById('cutoffChart').getContext('2d');
            new Chart(ctxCut, {
                type: 'doughnut',
                data: {
                    labels: data.cutoff_2026.map(c => c.category),
                    datasets: [{ data: data.cutoff_2026.map(c => c.qualified), backgroundColor: ['#3b82f6','#8b5cf6','#ec4899','#f59e0b','#10b981','#64748b'], borderWidth: 0 }]
                },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    plugins: { legend: { position: 'right', labels: { color: '#f8fafc' } } }
                }
            });

            // 3. Line Chart (Cutoff Trends 2021-2026)
            if (data.yearly_cutoffs) {
                const ctxLine = document.getElementById('trendChart').getContext('2d');
                new Chart(ctxLine, {
                    type: 'line',
                    data: {
                        labels: data.yearly_cutoffs.map(d => d.year),
                        datasets: [
                            { label: 'General', data: data.yearly_cutoffs.map(d => d.General), borderColor: '#3b82f6', tension: 0.3, fill: false },
                            { label: 'EWS', data: data.yearly_cutoffs.map(d => d.EWS), borderColor: '#8b5cf6', tension: 0.3, fill: false },
                            { label: 'OBC-NCL', data: data.yearly_cutoffs.map(d => d.OBC_NCL), borderColor: '#ec4899', tension: 0.3, fill: false },
                            { label: 'SC', data: data.yearly_cutoffs.map(d => d.SC), borderColor: '#f59e0b', tension: 0.3, fill: false },
                            { label: 'ST', data: data.yearly_cutoffs.map(d => d.ST), borderColor: '#10b981', tension: 0.3, fill: false }
                        ]
                    },
                    options: {
                        responsive: true, maintainAspectRatio: false,
                        plugins: { legend: { labels: { color: '#f8fafc' } } },
                        scales: {
                            y: { ticks: { color: '#94a3b8' }, grid: { color: '#334155' }, min: 20 },
                            x: { ticks: { color: '#94a3b8' }, grid: { display: false } }
                        }
                    }
                });
            }

            // 4. Populate KPIs
            document.getElementById('kpi-qualified').textContent = data.advanced_2026.total_qualified.toLocaleString();
            document.getElementById('kpi-gender').innerHTML = `Male: <b>${data.advanced_2026.male_qualified.toLocaleString()}</b> &nbsp;|&nbsp; Female: <b>${data.advanced_2026.female_qualified.toLocaleString()}</b>`;
            const toppersList = document.getElementById('kpi-toppers');
            data.advanced_2026.top_performers.forEach(p => {
                const li = document.createElement('li');
                li.innerHTML = `<b style="color:#fff">${p.rank}:</b> ${p.name} <span style="float:right;color:#10b981">${p.score}</span>`;
                li.style.cssText = 'padding-bottom:8px;border-bottom:1px solid #334155;margin-bottom:8px';
                toppersList.appendChild(li);
            });
            if (toppersList.lastChild) toppersList.lastChild.style.border = 'none';

            // 5. Score vs Rank Table
            const scoreYearSelect = document.getElementById('score-year-select');
            const scoreRankBody = document.getElementById('score-rank-body');
            function renderScoreTable(year) {
                scoreRankBody.innerHTML = '';
                if (!data.score_percentile || !data.score_percentile[year]) return;
                data.score_percentile[year].forEach(row => {
                    const tr = document.createElement('tr');
                    tr.innerHTML = `<td>${row.score}</td><td>${row.percentile}</td><td>${row.rank}</td>`;
                    scoreRankBody.appendChild(tr);
                });
            }
            renderScoreTable(scoreYearSelect.value);
            scoreYearSelect.addEventListener('change', e => renderScoreTable(e.target.value));

        } catch(e) { console.error("Error loading trend data:", e); }
    }

    initTrends();

    // ========================================
    // NIRF 2025 RANKINGS BROWSER
    // ========================================
    let nirfStateFilter = document.getElementById('nirf-state-filter');
    let nirfSearch = document.getElementById('nirf-search');
    let nirfBody = document.getElementById('nirf-body');
    let nirfStats = document.getElementById('nirf-stats');
    let nirfStatesLoaded = false;

    async function initNirfRankings() {
        await loadNirfData();
    }

    async function loadNirfData() {
        const searchVal = nirfSearch.value.trim();
        const stateVal = nirfStateFilter.value;
        
        nirfStats.textContent = 'Fetching rankings...';
        
        try {
            const url = `api.php?action=nirf&search=${encodeURIComponent(searchVal)}&state=${encodeURIComponent(stateVal)}`;
            const resp = await fetch(url);
            const res = await resp.json();
            
            if (res.status === 'success') {
                // Populate states dropdown once
                if (!nirfStatesLoaded && res.states) {
                    res.states.forEach(st => {
                        const opt = document.createElement('option');
                        opt.value = st;
                        opt.textContent = st;
                        nirfStateFilter.appendChild(opt);
                    });
                    nirfStatesLoaded = true;
                }
                
                // Render table rows
                if (res.data.length === 0) {
                    nirfBody.innerHTML = `<tr><td colspan="5" style="text-align:center;padding:40px;color:var(--text-muted);">No colleges found matching search criteria.</td></tr>`;
                } else {
                    let html = '';
                    res.data.forEach(item => {
                        const scoreDisplay = item.score ? parseFloat(item.score).toFixed(2) : '--';
                        // Add rank styling
                        let rankText = item.rank;
                        let rankStyle = '';
                        if (parseInt(item.rank) <= 10) {
                            rankStyle = 'background: rgba(245,158,11,0.15); color: #f59e0b; border: 1px solid rgba(245,158,11,0.3);';
                        } else if (parseInt(item.rank) <= 50) {
                            rankStyle = 'background: rgba(59,130,246,0.15); color: #3b82f6; border: 1px solid rgba(59,130,246,0.3);';
                        } else {
                            rankStyle = 'background: rgba(255,255,255,0.05); color: var(--text-muted); border: 1px solid var(--border);';
                        }
                        
                        const placementHtml = formatPlacementInfo(item);
                        html += `<tr>
                            <td><span style="display:inline-block;padding:3px 10px;border-radius:20px;font-size:0.85rem;font-weight:600;min-width:60px;text-align:center;${rankStyle}">${rankText}</span></td>
                            <td style="font-weight:600; color:#fff;">
                                <div>${item.name}</div>
                                ${placementHtml}
                            </td>
                            <td>${item.city}</td>
                            <td>${item.state}</td>
                            <td style="font-family:monospace;font-size:1rem;color:var(--primary);font-weight:600;">${scoreDisplay}</td>
                        </tr>`;
                    });
                    nirfBody.innerHTML = html;
                }
                
                nirfStats.textContent = `Showing ${res.count} colleges`;
            } else {
                nirfBody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:#ef4444;padding:40px;">API Error: ${res.message}</td></tr>`;
            }
        } catch (e) {
            nirfBody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:#ef4444;padding:40px;">Connection failed: ${e.message}</td></tr>`;
        }
    }

    // De-bounce search for typing
    let searchTimeout = null;
    nirfSearch.addEventListener('input', () => {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(loadNirfData, 300);
    });

    nirfStateFilter.addEventListener('change', loadNirfData);

    // ========================================
    // JoSAA SEAT MATRIX BROWSER
    // ========================================
    let seatsTypeFilter = document.getElementById('seats-type-filter');
    let seatsInstSearch = document.getElementById('seats-inst-search');
    let seatsProgSearch = document.getElementById('seats-prog-search');
    let seatsBody = document.getElementById('seats-body');
    let seatsStats = document.getElementById('seats-stats');

    async function initSeatMatrix() {
        await loadSeatMatrixData();
    }

    async function loadSeatMatrixData() {
        const typeVal = seatsTypeFilter.value;
        const instSearchVal = seatsInstSearch.value.trim();
        const progSearchVal = seatsProgSearch.value.trim();
        
        seatsStats.textContent = 'Querying seat matrix...';
        
        try {
            const url = `api.php?action=seat_matrix&inst_type=${encodeURIComponent(typeVal)}&institute=${encodeURIComponent(instSearchVal)}&program=${encodeURIComponent(progSearchVal)}`;
            const resp = await fetch(url);
            const res = await resp.json();
            
            if (res.status === 'success') {
                if (res.data.length === 0) {
                    seatsBody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:40px;color:var(--text-muted);">No programs found matching search criteria.</td></tr>`;
                } else {
                    let html = '';
                    res.data.forEach((item, idx) => {
                        const nirfBadge = item.NirfRank ? `<span class="badge-nirf">#${item.NirfRank}</span>` : '';
                        
                        html += `
                            <tr style="border-bottom: 1px solid var(--border);">
                                <td style="font-weight:600; color:#fff;">${item.institute} ${nirfBadge}</td>
                                <td style="color:#cbd5e1;font-size:0.85rem">${item.program}</td>
                                <td>${item.quota}</td>
                                <td style="text-align:center;font-weight:600;">${item.total_gn}</td>
                                <td style="text-align:center;font-weight:600;color:#ec4899;">${item.total_f}</td>
                                <td style="text-align:center;font-family:monospace;font-size:1.1rem;color:var(--primary);font-weight:700;">${item.grand_total}</td>
                                <td style="text-align:center;">
                                    <button class="btn-primary" style="margin:0;padding:4px 10px;font-size:0.75rem;border-radius:4px;" onclick="toggleSeatsBreakdown(${idx})">
                                        Details
                                    </button>
                                </td>
                            </tr>
                            <tr id="seats-breakdown-${idx}" class="breakdown-row" style="background: rgba(30,41,59,0.5); display: none;">
                                <td colspan="7" style="padding: 20px; border-bottom: 1px solid var(--border);">
                                    <div class="charts-grid" style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 0;">
                                        <!-- Gender-Neutral breakdown card -->
                                        <div class="chart-card" style="padding: 16px;">
                                            <h4 style="color: var(--primary); font-size: 0.95rem; margin-bottom: 12px; border-bottom: 1px solid var(--border); padding-bottom: 6px; font-weight:700;">Gender-Neutral Pool (Total: ${item.total_gn})</h4>
                                            <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; font-size: 0.85rem; color:#cbd5e1;">
                                                <div>OPEN: <b style="color:#fff">${item.open_gn}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.open_pwd_gn})</span></div>
                                                <div>OBC-NCL: <b style="color:#fff">${item.obc_gn}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.obc_pwd_gn})</span></div>
                                                <div>SC: <b style="color:#fff">${item.sc_gn}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.sc_pwd_gn})</span></div>
                                                <div>ST: <b style="color:#fff">${item.st_gn}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.st_pwd_gn})</span></div>
                                                <div style="grid-column: span 2;">GEN-EWS: <b style="color:#fff">${item.ews_gn}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.ews_pwd_gn})</span></div>
                                            </div>
                                        </div>
                                        <!-- Female-Only breakdown card -->
                                        <div class="chart-card" style="padding: 16px;">
                                            <h4 style="color: #ec4899; font-size: 0.95rem; margin-bottom: 12px; border-bottom: 1px solid var(--border); padding-bottom: 6px; font-weight:700;">Female-Only Pool (Total: ${item.total_f})</h4>
                                            <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; font-size: 0.85rem; color:#cbd5e1;">
                                                <div>OPEN: <b style="color:#fff">${item.open_f}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.open_pwd_f})</span></div>
                                                <div>OBC-NCL: <b style="color:#fff">${item.obc_f}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.obc_pwd_f})</span></div>
                                                <div>SC: <b style="color:#fff">${item.sc_f}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.sc_pwd_f})</span></div>
                                                <div>ST: <b style="color:#fff">${item.st_f}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.st_pwd_f})</span></div>
                                                <div style="grid-column: span 2;">GEN-EWS: <b style="color:#fff">${item.ews_f}</b> <span style="font-size:0.75rem;color:var(--text-muted)">(PwD: ${item.ews_pwd_f})</span></div>
                                            </div>
                                        </div>
                                    </div>
                                </td>
                            </tr>
                        `;
                    });
                    seatsBody.innerHTML = html;
                }
                
                seatsStats.textContent = `Showing ${res.count} programs`;
            } else {
                seatsBody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:#ef4444;padding:40px;">API Error: ${res.message}</td></tr>`;
            }
        } catch (e) {
            seatsBody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:#ef4444;padding:40px;">Connection failed: ${e.message}</td></tr>`;
        }
    }

    // Global toggle function
    window.toggleSeatsBreakdown = function(idx) {
        const el = document.getElementById(`seats-breakdown-${idx}`);
        if (el) {
            el.style.display = (el.style.display === 'none') ? 'table-row' : 'none';
        }
    };

    // De-bounce search for typing
    let seatsInstTimeout = null;
    seatsInstSearch.addEventListener('input', () => {
        clearTimeout(seatsInstTimeout);
        seatsInstTimeout = setTimeout(loadSeatMatrixData, 300);
    });

    let seatsProgTimeout = null;
    seatsProgSearch.addEventListener('input', () => {
        clearTimeout(seatsProgTimeout);
        seatsProgTimeout = setTimeout(loadSeatMatrixData, 300);
    });

    seatsTypeFilter.addEventListener('change', loadSeatMatrixData);

    // ========================================
    // STATE B.TECH COUNSELLING (DTE - MP/CG)
    // ========================================
    const mpIntakeStateSelect = document.getElementById('mp-intake-state-select');
    const mpSearch = document.getElementById('mp-search');
    const mpDistrictFilter = document.getElementById('mp-district-filter');
    const mpTypeFilter = document.getElementById('mp-type-filter');
    const mpUnivFilter = document.getElementById('mp-univ-filter');
    const mpBody = document.getElementById('mp-body');
    const mpStats = document.getElementById('mp-stats');
    let mpFiltersLoaded = false;

    async function initMpDteDashboard() {
        if (activeSubTab === 'intake') {
            await loadMpDteData();
        } else {
            await loadMpCutoffData();
        }
    }

    async function loadMpDteData() {
        const stateVal = mpIntakeStateSelect.value;
        const searchVal = mpSearch.value.trim();
        const districtVal = mpDistrictFilter.value;
        const typeVal = mpTypeFilter.value;
        const univVal = mpUnivFilter.value;
        
        if (stateVal === 'CG' || stateVal === 'MH' || stateVal === 'UP' || stateVal === 'KA' || stateVal === 'COMEDK' || stateVal === 'TN' || stateVal === 'KL' || stateVal === 'OD') {
            let stateFullName = '';
            if (stateVal === 'CG') stateFullName = 'Chhattisgarh';
            else if (stateVal === 'MH') stateFullName = 'Maharashtra';
            else if (stateVal === 'UP') stateFullName = 'Uttar Pradesh (UPTAC)';
            else if (stateVal === 'KA') stateFullName = 'Karnataka (KCET)';
            else if (stateVal === 'COMEDK') stateFullName = 'Karnataka (COMEDK)';
            else if (stateVal === 'TN') stateFullName = 'Tamil Nadu (TNEA)';
            else if (stateVal === 'KL') stateFullName = 'Kerala (KEAM)';
            else if (stateVal === 'OD') stateFullName = 'Odisha (OJEE)';
            
            mpTitle.textContent = `${stateVal} B.Tech Seat Intake (DTE)`;
            mpDistrictFilter.disabled = true;
            mpTypeFilter.disabled = true;
            mpUnivFilter.disabled = true;
            
            mpBody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:60px;">
                <div style="font-size:2.5rem;margin-bottom:15px;opacity:0.6;">📋</div>
                <h3 style="color:#fff;margin-bottom:8px;font-size:1.15rem;font-weight:600;">${stateFullName} Intake Data Unavailable</h3>
                <p style="color:var(--text-muted);font-size:0.9rem;max-width:400px;margin:0 auto;line-height:1.5;">
                    Official seat intake data is only available for Madhya Pradesh (MP) DTE counselling. ${stateFullName} (${stateVal}) counselling is currently supported for Cutoff Ranks only.
                </p>
            </td></tr>`;
            mpStats.textContent = `Intake data unavailable for ${stateVal}`;
            return;
        }
        
        mpDistrictFilter.disabled = false;
        mpTypeFilter.disabled = false;
        mpUnivFilter.disabled = false;
        mpTitle.textContent = "MP B.Tech Seat Intake 2026 (DTE)";
        
        mpStats.textContent = 'Querying MP DTE database...';
        
        try {
            const url = `api.php?action=mp_dte&search=${encodeURIComponent(searchVal)}&district=${encodeURIComponent(districtVal)}&type=${encodeURIComponent(typeVal)}&university=${encodeURIComponent(univVal)}`;
            const resp = await fetch(url);
            const res = await resp.json();
            
            if (res.status === 'success') {
                // Populate filters once
                if (!mpFiltersLoaded) {
                    if (res.districts) {
                        res.districts.forEach(d => {
                            const opt = document.createElement('option');
                            opt.value = d;
                            opt.textContent = d;
                            mpDistrictFilter.appendChild(opt);
                        });
                    }
                    if (res.types) {
                        res.types.forEach(t => {
                            const opt = document.createElement('option');
                            opt.value = t;
                            opt.textContent = t;
                            mpTypeFilter.appendChild(opt);
                        });
                    }
                    if (res.universities) {
                        res.universities.forEach(u => {
                            const opt = document.createElement('option');
                            opt.value = u;
                            opt.textContent = u;
                            mpUnivFilter.appendChild(opt);
                        });
                    }
                    mpFiltersLoaded = true;
                }
                
                // Render rows
                if (res.data.length === 0) {
                    mpBody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:40px;color:var(--text-muted);">No colleges found matching search criteria.</td></tr>`;
                } else {
                    let html = '';
                    res.data.forEach(item => {
                        const tfwText = item.tfw_seats > 0 ? `<span style="color:#34d399;font-weight:600;">Yes (${item.tfw_seats})</span>` : '<span style="color:var(--text-muted);opacity:0.5;">No</span>';
                        const ewsText = item.ews_seats === 'YES' ? `<span style="color:#60a5fa;font-weight:600;">Yes</span>` : '<span style="color:var(--text-muted);opacity:0.5;">No</span>';
                        
                        let typeStyle = '';
                        if (item.institute_type.includes('GOVT')) {
                            typeStyle = 'background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.3);';
                        } else if (item.institute_type.includes('AIDED')) {
                            typeStyle = 'background: rgba(59,130,246,0.15); color: #3b82f6; border: 1px solid rgba(59,130,246,0.3);';
                        } else {
                            typeStyle = 'background: rgba(255,255,255,0.05); color: var(--text-muted); border: 1px solid var(--border);';
                        }
                        
                        html += `<tr>
                            <td><span style="font-family:monospace;font-size:0.9rem;color:var(--text-muted);">${item.college_id}</span></td>
                            <td style="font-weight:600; color:#fff;">${item.institute_name}</td>
                            <td style="color:#cbd5e1;font-size:0.85rem">${item.branch}</td>
                            <td style="text-align:center;font-family:monospace;font-weight:700;font-size:1.05rem;color:var(--primary);">${item.total_intake}</td>
                            <td style="text-align:center;">${tfwText}</td>
                            <td style="text-align:center;">${ewsText}</td>
                            <td><span style="display:inline-block;padding:2px 8px;border-radius:4px;font-size:0.75rem;font-weight:600;${typeStyle}">${item.institute_type}</span></td>
                            <td style="font-size:0.8rem;color:var(--text-muted);">
                                <div>🏫 ${item.university}</div>
                                <div style="margin-top:2px;">📍 ${item.district}</div>
                            </td>
                        </tr>`;
                    });
                    mpBody.innerHTML = html;
                }
                mpStats.textContent = `Showing ${res.count} college branch combinations`;
            } else {
                mpBody.innerHTML = `<tr><td colspan="8" style="text-align:center;color:#ef4444;padding:40px;">API Error: ${res.message}</td></tr>`;
            }
        } catch (e) {
            mpBody.innerHTML = `<tr><td colspan="8" style="text-align:center;color:#ef4444;padding:40px;">Connection failed: ${e.message}</td></tr>`;
        }
    }

    // ========================================
    // STATE B.TECH CUTOFFS (DTE)
    // ========================================
    const subTabIntake = document.getElementById('subtab-intake');
    const subTabCutoff = document.getElementById('subtab-cutoff');
    const mpIntakeSection = document.getElementById('mp-intake-section');
    const mpCutoffSection = document.getElementById('mp-cutoff-section');
    const mpTitle = document.getElementById('mp-title');
    
    const mpCutoffStateSelect = document.getElementById('mp-cutoff-state-select');
    const mpCutoffRoundFilter = document.getElementById('mp-cutoff-round-filter');
    const mpCutoffSearch = document.getElementById('mp-cutoff-search');
    const mpCutoffCategoryFilter = document.getElementById('mp-cutoff-category-filter');
    const mpCutoffDomicileFilter = document.getElementById('mp-cutoff-domicile-filter');
    const mpCutoffTypeFilter = document.getElementById('mp-cutoff-type-filter');
    const mpCutoffClassFilter = document.getElementById('mp-cutoff-class-filter');
    const mpCutoffBody = document.getElementById('mp-cutoff-body');
    const mpCutoffNote = document.getElementById('mp-cutoff-note');
    
    let mpCutoffFiltersLoaded = false;
    let activeSubTab = 'intake'; // 'intake' or 'cutoff'

    function resetCutoffFilters() {
        mpCutoffCategoryFilter.innerHTML = '<option value="ALL">All Categories</option>';
        mpCutoffDomicileFilter.innerHTML = '<option value="ALL">All Domiciles</option>';
        mpCutoffTypeFilter.innerHTML = '<option value="ALL">All Types</option>';
        mpCutoffClassFilter.innerHTML = '<option value="ALL">All Classes</option>';
        mpCutoffRoundFilter.innerHTML = '<option value="ALL">All Rounds</option>';
        mpCutoffFiltersLoaded = false;
    }

    async function loadMpCutoffData() {
        const stateVal = mpCutoffStateSelect.value;
        const roundVal = mpCutoffRoundFilter.value;
        const searchVal = mpCutoffSearch.value.trim();
        const categoryVal = mpCutoffCategoryFilter.value;
        const domicileVal = mpCutoffDomicileFilter.value;
        const typeVal = mpCutoffTypeFilter.value;
        const classVal = mpCutoffClassFilter.value;
        
        mpTitle.textContent = `${stateVal} B.Tech Category-wise Cutoffs (DTE)`;
        mpStats.textContent = `Querying ${stateVal} DTE Cutoff database...`;
        
        let noteText = '';
        if (stateVal === 'MP') {
            noteText = 'Note: Madhya Pradesh (MP DTE) B.Tech admission and cutoff ranks are based on <strong>JEE Main</strong> ranks.';
        } else if (stateVal === 'CG') {
            noteText = 'Note: Chhattisgarh (CG DTE) B.Tech admission and cutoff ranks are based on <strong>CGPET</strong> (for State Quota seats) or <strong>JEE Main</strong> (for All India Quota seats) ranks.';
        } else if (stateVal === 'MH') {
            noteText = 'Note: Maharashtra (MHT CET) B.Tech admission and cutoff ranks are based on <strong>MHT CET</strong> percentile/ranks (for Maharashtra State seats) or <strong>JEE Main</strong> ranks (for All India seats).';
        } else if (stateVal === 'UP') {
            noteText = 'Note: Uttar Pradesh (UPTAC) B.Tech admission and cutoff ranks are based on <strong>JEE Main</strong> CRL ranks.';
        } else if (stateVal === 'KA') {
            noteText = 'Note: Karnataka (KEA KCET) B.Tech admission and cutoff ranks are based on <strong>KCET</strong> exam ranks.';
        } else if (stateVal === 'COMEDK') {
            noteText = 'Note: Karnataka (COMEDK UGET) B.Tech admission and cutoff ranks are based on <strong>COMEDK</strong> exam ranks.';
        } else if (stateVal === 'TN') {
            noteText = 'Note: Tamil Nadu (TNEA) B.Tech admission and cutoff marks are based on <strong>TNEA Cutoff Marks (out of 200)</strong> calculated from Class 12 board marks.';
        } else if (stateVal === 'KL') {
            noteText = 'Note: Kerala (KEAM) B.Tech admission and cutoff ranks are based on <strong>KEAM</strong> exam ranks.';
        } else if (stateVal === 'OD') {
            noteText = 'Note: Odisha (OJEE) B.Tech admission and cutoff ranks are based on <strong>JEE Main</strong> ranks.';
        }
        if (mpCutoffNote) {
            mpCutoffNote.innerHTML = noteText;
        }
        
        // Dynamic table headers for Tamil Nadu (Cutoff Marks instead of Ranks)
        const opHeader = document.querySelector('#mp-cutoff-table th:nth-child(7)');
        const clHeader = document.querySelector('#mp-cutoff-table th:nth-child(8)');
        if (stateVal === 'TN') {
            if (opHeader) opHeader.textContent = 'Opening Mark';
            if (clHeader) clHeader.textContent = 'Cutoff Mark';
        } else {
            if (opHeader) opHeader.textContent = 'Opening Rank';
            if (clHeader) clHeader.textContent = 'Closing Rank';
        }
        
        try {
            const url = `api.php?action=mp_dte_cutoff&state=${encodeURIComponent(stateVal)}&round=${encodeURIComponent(roundVal)}&search=${encodeURIComponent(searchVal)}&category=${encodeURIComponent(categoryVal)}&domicile=${encodeURIComponent(domicileVal)}&type=${encodeURIComponent(typeVal)}&class=${encodeURIComponent(classVal)}`;
            const resp = await fetch(url);
            const res = await resp.json();
            
            if (res.status === 'success') {
                // Populate filters once for the selected state
                if (!mpCutoffFiltersLoaded) {
                    if (res.categories) {
                        res.categories.forEach(c => {
                            const opt = document.createElement('option');
                            opt.value = c;
                            opt.textContent = c;
                            mpCutoffCategoryFilter.appendChild(opt);
                        });
                    }
                    if (res.domiciles) {
                        res.domiciles.forEach(d => {
                            const opt = document.createElement('option');
                            opt.value = d;
                            if (stateVal === 'CG') {
                                opt.textContent = d === 'Y' ? 'State Quota (CG Domicile)' : d === 'AI' ? 'All India Quota (AI)' : d;
                            } else if (stateVal === 'MH') {
                                opt.textContent = d === 'Y' ? 'Maharashtra State Seats (MH)' : d === 'AI' ? 'All India Seats (AI)' : d;
                            } else if (stateVal === 'UP') {
                                opt.textContent = d === 'Y' ? 'Home State (UP Domicile)' : d === 'AI' ? 'All India Quota (AI)' : d;
                            } else if (stateVal === 'KA') {
                                opt.textContent = d === 'Y' ? 'Karnataka State Quota' : d === 'AI' ? 'All India Quota (AI)' : d;
                            } else if (stateVal === 'COMEDK') {
                                opt.textContent = d === 'Y' ? 'Karnataka Domicile (KKR)' : d === 'AI' ? 'All India (Open Quota)' : d;
                            } else if (stateVal === 'TN') {
                                opt.textContent = d === 'Y' ? 'Tamil Nadu State Quota (TNEA)' : d === 'AI' ? 'All India Quota (AI)' : d;
                            } else if (stateVal === 'KL') {
                                opt.textContent = d === 'Y' ? 'Kerala State Quota (KEAM)' : d === 'AI' ? 'All India Quota (AI)' : d;
                            } else if (stateVal === 'OD') {
                                opt.textContent = d === 'Y' ? 'Odisha State Quota (OJEE)' : d === 'AI' ? 'All India Quota (AI)' : d;
                            } else {
                                opt.textContent = d === 'Y' ? 'Yes (MP Domicile)' : d === 'AI' ? 'No (All India / AI)' : d;
                            }
                            mpCutoffDomicileFilter.appendChild(opt);
                        });
                    }
                    if (res.types) {
                        res.types.forEach(t => {
                            const opt = document.createElement('option');
                            opt.value = t;
                            opt.textContent = t;
                            mpCutoffTypeFilter.appendChild(opt);
                        });
                    }
                    if (res.classes) {
                        res.classes.forEach(c => {
                            const opt = document.createElement('option');
                            opt.value = c;
                            let label = c;
                            if (stateVal === 'CG') {
                                if (c === 'NO') label = 'Nil (General)';
                                else if (c === 'EX') label = 'Ex-Serviceman';
                                else if (c === 'FF') label = 'Freedom Fighter';
                                else if (c === 'PH') label = 'Physically Handicapped';
                            } else if (stateVal === 'MH') {
                                if (c === 'HU' || c === 'Home University') label = 'Home University';
                                else if (c === 'Other than HU' || c === 'Other than Home University') label = 'Other than Home University';
                                else if (c === 'State Level') label = 'State Level / MH';
                                else if (c === 'PWD') label = 'Persons with Disability (PWD)';
                                else if (c === 'DEF') label = 'Defense Candidates (DEF)';
                                else if (c === 'Minority') label = 'Minority Quota';
                            } else if (stateVal === 'KA') {
                                if (c === 'General') label = 'General / None';
                                else if (c === 'Rural') label = 'Rural Candidate';
                                else if (c === 'Kannada Medium') label = 'Kannada Medium Candidate';
                            } else if (stateVal === 'UP' || stateVal === 'COMEDK' || stateVal === 'TN' || stateVal === 'KL' || stateVal === 'OD') {
                                if (c === 'State Level') label = 'State Level / Open';
                            } else {
                                if (c === 'X') label = 'Nil (General)';
                                else if (c === 'FF') label = 'Freedom Fighter';
                                else if (c === 'S') label = 'Sainik';
                                else if (c === 'H') label = 'Handicapped';
                                else if (c === 'NCC') label = 'NCC Candidates';
                            }
                            opt.textContent = label;
                            mpCutoffClassFilter.appendChild(opt);
                        });
                    }
                    if (res.rounds) {
                        res.rounds.forEach(r => {
                            const opt = document.createElement('option');
                            opt.value = r;
                            opt.textContent = r;
                            mpCutoffRoundFilter.appendChild(opt);
                        });
                    }
                    mpCutoffFiltersLoaded = true;
                }
                
                // Render rows
                if (res.data.length === 0) {
                    mpCutoffBody.innerHTML = `<tr><td colspan="9" style="text-align:center;padding:40px;color:var(--text-muted);">No cutoff ranks found matching search criteria.</td></tr>`;
                } else {
                    let html = '';
                    res.data.forEach(item => {
                        let domicileText = item.mp_domicile;
                        if (stateVal === 'CG') {
                            domicileText = item.mp_domicile === 'Y' ? 'State Quota' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else if (stateVal === 'MH') {
                            domicileText = item.mp_domicile === 'Y' ? 'MH Seats' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else if (stateVal === 'UP') {
                            domicileText = item.mp_domicile === 'Y' ? 'Home State' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else if (stateVal === 'KA') {
                            domicileText = item.mp_domicile === 'Y' ? 'State Quota' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else if (stateVal === 'COMEDK') {
                            domicileText = item.mp_domicile === 'Y' ? 'KKR Seats' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else if (stateVal === 'TN') {
                            domicileText = item.mp_domicile === 'Y' ? 'State Quota' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else if (stateVal === 'KL') {
                            domicileText = item.mp_domicile === 'Y' ? 'State Quota' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else if (stateVal === 'OD') {
                            domicileText = item.mp_domicile === 'Y' ? 'State Quota' : item.mp_domicile === 'AI' ? 'All India' : item.mp_domicile;
                        } else {
                            domicileText = item.mp_domicile === 'Y' ? 'Yes' : 'No';
                        }
                        
                        let typeStyle = '';
                        const typeUpper = item.institute_type.toUpperCase();
                        if (typeUpper.includes('GOVT') || typeUpper.includes('AUTONOMOUS') || typeUpper.includes('UNIVERSITY')) {
                            typeStyle = 'background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.3);';
                        } else if (typeUpper.includes('AIDED')) {
                            typeStyle = 'background: rgba(59,130,246,0.15); color: #3b82f6; border: 1px solid rgba(59,130,246,0.3);';
                        } else {
                            typeStyle = 'background: rgba(255,255,255,0.05); color: var(--text-muted); border: 1px solid var(--border);';
                        }
                        
                        let catStyle = 'background:rgba(255,255,255,0.07); color:#cbd5e1;';
                        const catUpper = item.category.toUpperCase();
                        if (catUpper === 'UR' || catUpper === 'OPEN' || catUpper.includes('OPEN') || catUpper.startsWith('GM') || catUpper === 'OC' || catUpper === 'SM' || catUpper === 'GENERAL') {
                            catStyle = 'background:rgba(59,130,246,0.15); color:#60a5fa;';
                        } else if (catUpper === 'OBC' || catUpper === 'BC' || catUpper.startsWith('BC') || catUpper === 'MBC' || catUpper.startsWith('MBC') || catUpper === '1G' || catUpper === '1R' || catUpper === '1K' || catUpper === '1' || catUpper.includes('2A') || catUpper.includes('2B') || catUpper.includes('3A') || catUpper.includes('3B') || ['EZ', 'MU', 'BH', 'LA', 'DV', 'VK', 'BX', 'KU', 'KN'].includes(catUpper)) {
                            catStyle = 'background:rgba(139,92,246,0.15); color:#a78bfa;';
                        } else if (catUpper === 'EWS' || catUpper.startsWith('EW') || catUpper.includes('EWS')) {
                            catStyle = 'background:rgba(16,185,129,0.15); color:#34d399;';
                        } else if (catUpper === 'SC' || catUpper.startsWith('SC') || catUpper.includes('SC')) {
                            catStyle = 'background:rgba(245,158,11,0.15); color:#fbbf24;';
                        } else if (catUpper === 'ST' || catUpper.startsWith('ST') || catUpper.includes('ST')) {
                            catStyle = 'background:rgba(236,72,153,0.15); color:#f472b6;';
                        } else if (catUpper === 'SP') {
                            catStyle = 'background:rgba(107,114,128,0.15); color:#9ca3af;';
                        } else if (catUpper === 'TFWS' || catUpper === 'KKR') {
                            catStyle = 'background:rgba(6,182,212,0.15); color:#22d3ee;';
                        } else if (catUpper.includes('NT') || catUpper === 'VJ/DT' || catUpper === 'SBC') {
                            catStyle = 'background:rgba(139,92,246,0.15); color:#a78bfa;';
                        }

                        const opRankText = item.opening_rank !== null ? item.opening_rank.toLocaleString() : '--';
                        const clRankText = item.closing_rank !== null ? item.closing_rank.toLocaleString() : '--';
                        
                        html += `<tr>
                            <td style="font-weight:600; color:#fff;">${item.institute_name}</td>
                            <td style="color:#cbd5e1;font-size:0.85rem">${item.branch}</td>
                            <td style="text-align:center;"><span style="display:inline-block;padding:2px 8px;border-radius:4px;font-size:0.75rem;font-weight:700;${catStyle}">${item.category}</span></td>
                            <td style="text-align:center;font-size:0.85rem;color:#cbd5e1;">${item.class}</td>
                            <td style="text-align:center;font-size:0.85rem;color:#cbd5e1;">${item.gender}</td>
                            <td style="text-align:center;font-size:0.85rem;color:#cbd5e1;">${domicileText}</td>
                            <td style="text-align:center;font-family:monospace;font-weight:600;font-size:1rem;color:#cbd5e1;">${opRankText}</td>
                            <td style="text-align:center;font-family:monospace;font-weight:700;font-size:1.05rem;color:var(--primary);">${clRankText}</td>
                            <td><span style="display:inline-block;padding:2px 8px;border-radius:4px;font-size:0.75rem;font-weight:600;${typeStyle}">${item.institute_type}</span></td>
                        </tr>`;
                    });
                    mpCutoffBody.innerHTML = html;
                }
                mpStats.textContent = `Showing ${res.count} cutoff records`;
            } else {
                mpCutoffBody.innerHTML = `<tr><td colspan="9" style="text-align:center;color:#ef4444;padding:40px;">API Error: ${res.message}</td></tr>`;
            }
        } catch (e) {
            mpCutoffBody.innerHTML = `<tr><td colspan="9" style="text-align:center;color:#ef4444;padding:40px;">Connection failed: ${e.message}</td></tr>`;
        }
    }

    if (subTabIntake && subTabCutoff) {
        subTabIntake.addEventListener('click', () => {
            activeSubTab = 'intake';
            subTabIntake.classList.add('active');
            subTabCutoff.classList.remove('active');
            mpIntakeSection.style.display = 'block';
            mpCutoffSection.style.display = 'none';
            loadMpDteData();
        });
        
        subTabCutoff.addEventListener('click', () => {
            activeSubTab = 'cutoff';
            subTabCutoff.classList.add('active');
            subTabIntake.classList.remove('active');
            mpIntakeSection.style.display = 'none';
            mpCutoffSection.style.display = 'flex';
            loadMpCutoffData();
        });
    }

    // De-bounce search for typing
    let mpSearchTimeout = null;
    mpSearch.addEventListener('input', () => {
        clearTimeout(mpSearchTimeout);
        mpSearchTimeout = setTimeout(loadMpDteData, 300);
    });

    mpIntakeStateSelect.addEventListener('change', loadMpDteData);
    mpDistrictFilter.addEventListener('change', loadMpDteData);
    mpTypeFilter.addEventListener('change', loadMpDteData);
    mpUnivFilter.addEventListener('change', loadMpDteData);

    let mpCutoffSearchTimeout = null;
    mpCutoffSearch.addEventListener('input', () => {
        clearTimeout(mpCutoffSearchTimeout);
        mpCutoffSearchTimeout = setTimeout(loadMpCutoffData, 300);
    });
    
    mpCutoffStateSelect.addEventListener('change', () => {
        resetCutoffFilters();
        loadMpCutoffData();
    });
    mpCutoffRoundFilter.addEventListener('change', loadMpCutoffData);
    mpCutoffCategoryFilter.addEventListener('change', loadMpCutoffData);
    mpCutoffDomicileFilter.addEventListener('change', loadMpCutoffData);
    mpCutoffTypeFilter.addEventListener('change', loadMpCutoffData);
    mpCutoffClassFilter.addEventListener('change', loadMpCutoffData);
});
