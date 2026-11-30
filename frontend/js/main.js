/**
 * main.js — Frontend entry point.
 *
 * Loaded last: binds the header/mic controls to the voice session,
 * language selector, text input, and end-session button.
 */

// ── Mic button ───────────────────────────────────────────────────
micBtn.addEventListener('click', toggleSession);
muteBtn.addEventListener('click', toggleMute);
const welcomeSpeakBtn = document.getElementById('welcomeSpeakBtn');
welcomeSpeakBtn.addEventListener('click', () => {
    micBtn.scrollIntoView({ block: 'nearest' });
    micBtn.focus({ preventScroll: true });
    toggleSession();
});

// ── Language selector ────────────────────────────────────────────
if (langSelect) {
    langSelect.addEventListener('change', onLanguageChange);
    fetch(VOICE_API.LANGUAGES).then(async response => {
        if (!response.ok) throw new Error('Voice configuration unavailable');
        const data = await response.json();
        welcomeSpeakBtn.hidden = !data.configured;
        micBtn.disabled = !data.configured;
        micArea.hidden = !data.configured;
        document.getElementById('voiceLanguageOptions').hidden = !data.configured;
        if (!data.configured && !isRunning) micHint.textContent = 'Type your answer below';
        if (data.configured && !isRunning) micHint.textContent = 'Tap to speak';
        for (const language of data.languages) {
            if (!language.stt_supported) continue;
            langSelect.add(new Option(`${language.native_name} · ${language.name}`, language.code));
        }
        document.getElementById('voiceProvider').textContent = !data.configured
            ? 'Try the sample case without a voice key'
            : 'Speech recognition by Wispr Flow';
    }).catch(() => {
        document.getElementById('voiceProvider').textContent = 'Voice connection unavailable';
        micHint.textContent = 'Type your answer below';
    });
}

document.getElementById('guidedPayBtn').addEventListener('click', () => startGuidedPay(false));
document.getElementById('samplePayBtn').addEventListener('click', () => startGuidedPay(true));

// ── Text input (send on Enter) ───────────────────────────────────
const textInputEl = document.getElementById('textInput');
const sendTextBtnEl = document.getElementById('sendTextBtn');

if (textInputEl) {
    textInputEl.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendTextMessage();
        }
    });
}
if (sendTextBtnEl) {
    sendTextBtnEl.addEventListener('click', sendTextMessage);
}

// ── End session button ───────────────────────────────────────────
const endSessionBtn = document.getElementById('endSessionBtn');
if (endSessionBtn) {
    endSessionBtn.addEventListener('click', () => {
        stopSession();
    });
}

// ── Keyboard shortcuts ──────────────────────────────────────────
document.addEventListener('keydown', (e) => {
    // Space bar to toggle recording (when not typing)
    if (e.code === 'Space' && !micBtn.disabled && document.getElementById('page-voice').classList.contains('active') &&
        !e.target.closest('button, input, textarea, select, a, [contenteditable]')) {
        e.preventDefault();
        toggleSession();
    }
    // Escape to end session
    if (e.code === 'Escape' && isRecording) {
        stopSession();
    }
});

