/** Browse the state knowledge API without starting a case. */

const guideState = document.getElementById('guideState');
const guideTopic = document.getElementById('guideTopic');
const guideStatus = document.getElementById('guideStatus');
const guideResults = document.getElementById('guideResults');
const guideRetry = document.getElementById('guideRetry');
const guideCache = new Map();
let guideCoverage;
let guidePending = false;
let guideRequestId = 0;

function guideElement(tag, text, className) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    if (className) element.className = className;
    return element;
}

async function loadStateGuides() {
    if (guidePending) return;
    if (guideCoverage) {
        await loadGuideLocation();
        return;
    }
    guidePending = true;
    guideStatus.textContent = 'Loading available locations…';
    guideRetry.hidden = true;
    try {
        const response = await fetch(`${API_BASE}/knowledge/stats`);
        if (!response.ok) throw new Error('Coverage unavailable');
        const { state_coverage: coverage } = await response.json();
        guideCoverage = Object.entries(coverage ?? {}).sort(([a], [b]) => a.localeCompare(b));
        for (const [state] of guideCoverage) guideState.add(new Option(state, state));
        guideState.disabled = guideCoverage.length === 0;
        await loadGuideLocation();
    } catch {
        guideStatus.textContent = 'State guides are unavailable right now.';
        guideRetry.hidden = false;
    } finally {
        guidePending = false;
    }
}

async function loadGuideLocation() {
    const requestId = ++guideRequestId;
    const state = guideState.value;
    guideResults.replaceChildren();
    guideResults.classList.toggle('coverage-list', !state);
    guideRetry.hidden = true;
    guideTopic.disabled = !state;
    guideResults.setAttribute('aria-busy', 'false');
    if (!state) {
        guideTopic.value = '';
        guideStatus.textContent = guideCoverage.length
            ? `${guideCoverage.length} locations have guides. Choose a location to get started.`
            : 'There are no state guides available yet.';
        for (const [name, count] of guideCoverage) {
            const button = guideElement('button', '', 'guide-location');
            button.type = 'button';
            button.append(guideElement('strong', name), guideElement('span', `${count} ${count === 1 ? 'guide' : 'guides'}`));
            button.addEventListener('click', () => {
                guideState.value = name;
                guideState.focus();
                loadGuideLocation();
            });
            guideResults.append(button);
        }
        return;
    }

    guideStatus.textContent = `Loading guides for ${state}…`;
    guideResults.setAttribute('aria-busy', 'true');
    try {
        if (!guideCache.has(state)) {
            const response = await fetch(`${API_BASE}/knowledge/states/${encodeURIComponent(state)}`);
            if (!response.ok) throw new Error('State unavailable');
            const { items } = await response.json();
            guideCache.set(state, items);
        }
        if (requestId === guideRequestId) renderStateGuides();
    } catch {
        if (requestId !== guideRequestId) return;
        guideStatus.textContent = `Couldn’t load guides for ${state}.`;
        guideRetry.hidden = false;
    } finally {
        if (requestId === guideRequestId) guideResults.setAttribute('aria-busy', 'false');
    }
}

function renderStateGuides() {
    const state = guideState.value;
    const records = guideCache.get(state);
    if (!records) return;
    const topic = guideTopic.value;
    const filtered = records.filter(record => !topic || record.issue_categories.includes(topic));
    guideStatus.textContent = filtered.length
        ? `${filtered.length} ${filtered.length === 1 ? 'guide' : 'guides'} for ${state}`
        : `No guides for this topic in ${state}. Try another topic.`;
    guideResults.replaceChildren(...filtered.map(record => {
        const card = guideElement('article', '', 'guide-card');
        const status = {
            status_unconfirmed: 'Commencement unconfirmed',
            announced: 'Government announcement',
        }[record.legal_status];
        if (status) card.append(guideElement('div', status, 'guide-source-status'));
        card.append(guideElement('h3', record.title), guideElement('p', record.content));
        const metadata = guideElement('div', '', 'guide-card-source');
        if (record.url?.startsWith('https://')) {
            const link = guideElement('a', 'Read source');
            link.href = record.url;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            link.setAttribute('aria-label', `Read source for ${record.title}`);
            metadata.append(link);
        }
        if (record.section) metadata.append(guideElement('span', record.section));
        if (record.last_verified) metadata.append(guideElement('span', `Checked ${record.last_verified}`));
        card.append(metadata);
        return card;
    }));
}

guideState.addEventListener('change', loadGuideLocation);
guideTopic.addEventListener('change', renderStateGuides);
guideRetry.addEventListener('click', loadStateGuides);
