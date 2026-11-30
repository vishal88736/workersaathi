/** Push-to-talk voice input and text conversations. */

// ── Main toggle ──────────────────────────────────────────────────

async function toggleSession() {
    if (isProcessing || micBtn.disabled) return;

    if (isRecording) {
        // Stop recording and send it for transcription
        await finishRecordingAndConverse();
    } else if (!isRunning) {
        // First press → create session + start
        await startVoiceSession();
    } else {
        // Session active, not recording → start recording
        await startVoiceRecording();
    }
}

// ── Session lifecycle ────────────────────────────────────────────

async function startVoiceSession() {
    setStatus('connecting', 'Starting...');
    micHint.textContent = 'Creating session...';

    // Create session via REST
    if (!(await createSession())) return;

    isRunning = true;
    addMsg('agent', 'Tell me what happened at work.');
    await startVoiceRecording();
}

async function startGuidedPay(sample) {
    if (isProcessing || isRecording) return;
    isProcessing = true;
    if (!(await createSession(true))) {
        isProcessing = false;
        return;
    }
    isRunning = true;
    chatEl.querySelectorAll('.msg').forEach(message => message.remove());
    if (sample) addMsg('system', 'Sample case · Try ₹15,000, then “last week”, then correct it to ₹1,500.');
    addMsg('agent', 'How much pay is missing? Speak or type the amount in rupees.');
    isProcessing = false;
    resetMicButton();
    if (sample) {
        textInput.value = '₹15,000';
        textInput.focus();
    } else if (!document.getElementById('welcomeSpeakBtn').hidden) {
        micBtn.focus();
    } else {
        textInput.focus();
    }
}

async function startVoiceRecording() {
    if (isProcessing) return;
    flushAudio();

    setStatus('listening', '🎤 Recording...');
    micBtn.className = 'mic-btn recording';
    micBtn.setAttribute('aria-label', 'Stop and send recording');
    micBtn.innerHTML = '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>';
    micHint.textContent = 'Speaking... tap to send';

    // Add pulse animation
    micArea.classList.add('is-recording');
    muteBtn.classList.add('visible');

    const started = await startRecording();
    if (!started) {
        resetMicButton();
        micArea.classList.remove('is-recording');
        addMsg('system', 'The microphone is unavailable. You can type below.');
        return;
    }
}

async function finishRecordingAndConverse() {
    // Stop recording and get audio blob
    setStatus('connected', '⏳ Processing...');
    micHint.textContent = 'Processing your speech...';
    micBtn.className = 'mic-btn processing';
    micBtn.innerHTML = '<div class="mic-spinner"></div>';
    micArea.classList.remove('is-recording');
    isProcessing = true;

    const audioBlob = await stopRecording();
    releaseRecording();

    if (!audioBlob || audioBlob.size < 1000) {
        addMsg('system', '⚠️ Recording too short. Please speak longer.');
        isProcessing = false;
        resetMicButton();
        return;
    }

    // Convert blob to base64
    try {
        const base64Audio = await blobToBase64(audioBlob);
        const response = await fetch(VOICE_API.CONVERSE, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                audio_base64: base64Audio,
                session_id: sessionId,
                language_code: selectedLanguage,
                stt_mode: 'transcribe',


            }),
        });

        // Keep an expired turn from being sent to a different case.
        if (response.status === 404 && sessionId) {
            sessionId = null;
            isRunning = false;
            addMsg('system', 'This session expired. Start a new case or tap the mic to begin again.');
            isProcessing = false;
            resetMicButton();
            return;
        }

        if (!response.ok) {
            const err = await response.json().catch(() => ({}));
            throw new Error(err.detail || `Server error ${response.status}`);
        }

        const data = await response.json();

        // Handle STT error
        if (data.stt_error) {
            addMsg('system', `⚠️ Speech recognition error: ${data.stt_error}`);
            isProcessing = false;
            resetMicButton();
            return;
        }

        // Show user transcript
        if (data.user_transcript) {
            addMsg('user', data.user_transcript);
        }

        // Show tool calls
        if (data.tool_calls_made && data.tool_calls_made.length > 0) {
            data.tool_calls_made.forEach(tool => {
                addToolEntry(tool, '✅ completed');
            });
        }

        // Show agent text response
        if (data.agent_text) {
            addMsg('agent', data.agent_text, { audioBase64: data.audio_base64, language: data.reply_language });
        }
        if (data.draft_text) showPayDraft(data.draft_text);

        // Update case status
        if (data.case_status) {
            pollCase();
        }

        if (data.audio_base64) {
            void playAudioBase64(data.audio_base64);
        } else if (data.agent_text) {
            speakText(data.agent_text, data.reply_language);
        }

    } catch (e) {
        addMsg('system', `⚠️ Error: ${e.message}`);
        console.error('[voice] Converse error:', e);
    }

    isProcessing = false;
    resetMicButton();
}

function resetMicButton() {
    micBtn.setAttribute('aria-label', 'Start recording');
    if (!isRunning) {
        micBtn.className = 'mic-btn start';
        micBtn.innerHTML = '<svg viewBox="0 0 24 24"><path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3zm-1-9c0-.55.45-1 1-1s1 .45 1 1v6c0 .55-.45 1-1 1s-1-.45-1-1V5z"/><path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/></svg>';
        micHint.textContent = micBtn.disabled ? 'Type your answer below' : 'Tap to speak';
        setStatus('disconnected', 'Ready to start');
        return;
    }

    micBtn.className = 'mic-btn start recording-ready';
    micBtn.innerHTML = '<svg viewBox="0 0 24 24"><path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3zm-1-9c0-.55.45-1 1-1s1 .45 1 1v6c0 .55-.45 1-1 1s-1-.45-1-1V5z"/><path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z"/></svg>';
    micHint.textContent = micBtn.disabled ? 'Type your answer below' : 'Tap to speak';
    setStatus('connected', 'Ready');
}

function stopSession() {
    isRunning = false;
    isRecording = false;
    isProcessing = false;
    releaseRecording();
    flushAudio();
    resetMicButton();
    muteBtn.classList.remove('visible', 'muted');
    muteIndicator.classList.remove('visible');
    micArea.classList.remove('is-muted', 'is-recording');
    addMsg('system', 'Session ended.');

    // Trigger action plan generation if available
    if (sessionId) {
        fetchActionPlan(sessionId);
    }
}

// ── Text input support ───────────────────────────────────────────

async function sendTextMessage() {
    if (isProcessing || isRecording) return;
    const input = textInput || document.getElementById('textInput');
    if (!input || !input.value.trim()) return;
    if (!isRunning) {
        // Auto-start a session
        setStatus('connecting', 'Starting...');
        if (!(await createSession())) return;
        isRunning = true;
    }

    const text = input.value.trim();
    input.value = '';
    addMsg('user', text);

    isProcessing = true;
    setStatus('connected', '⏳ Thinking...');

    try {
        const resp = await apiFetch(
            () => `${API_BASE}/voice/chat`,
            {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    session_id: sessionId,
                    message: text,



                }),
            }
        );

        if (!resp.ok) {
            const err = await resp.json().catch(() => ({}));
            throw new Error(err.detail || `Server error ${resp.status}`);
        }

        const data = await resp.json();

        // Show tool calls
        if (data.tool_calls_made && data.tool_calls_made.length > 0) {
            data.tool_calls_made.forEach(tool => {
                addToolEntry(tool, '✅ completed');
            });
        }

        // Show agent text response formatted
        if (data.agent_text) {
            addMsg('agent', data.agent_text, { audioBase64: data.audio_base64, language: data.reply_language });
        }
        if (data.draft_text) showPayDraft(data.draft_text);

        // Update case state
        if (typeof pollCase === 'function') {
            void pollCase();
        }

    } catch (e) {
        addMsg('system', `⚠️ Error: ${e.message}`);
    }

    isProcessing = false;
    resetMicButton();
}

function showPayDraft(text) {
    const card = document.createElement('div');
    card.className = 'msg agent pay-draft';
    const label = document.createElement('label');
    const draft = document.createElement('textarea');
    draft.id = 'payDraft';
    draft.rows = 6;
    draft.value = text;
    label.htmlFor = draft.id;
    label.textContent = 'Your message draft';
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.textContent = 'Copy message';
    copy.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(draft.value);
            copy.textContent = 'Copied';
        } catch {
            draft.select();
            copy.textContent = 'Selected for copying';
        }
    });
    card.append(label, draft, copy);
    chatEl.appendChild(card);
    chatEl.scrollTop = chatEl.scrollHeight;
}

// ── Utilities ────────────────────────────────────────────────────

function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onloadend = () => {
            const base64 = reader.result.split(',')[1];
            resolve(base64);
        };
        reader.onerror = reject;
        reader.readAsDataURL(blob);
    });
}

// ── Language change handler ──────────────────────────────────────

function onLanguageChange(event) {
    selectedLanguage = event.target.value;
}

// ── Mute / unmute ────────────────────────────────────────────────

function toggleMute() {
    if (!isRunning) return;
    isMuted = !isMuted;
    updateMuteUI();
    addMsg('system', isMuted ? '🔇 Microphone muted' : '🎙️ Microphone unmuted');
}

function updateMuteUI() {
    if (isMuted) {
        muteBtn.classList.add('muted');
        muteBtn.title = 'Unmute mic';
        muteBtn.setAttribute('aria-label', 'Unmute microphone');
        if (muteIconUnmuted) muteIconUnmuted.style.display = 'none';
        if (muteIconMuted) muteIconMuted.style.display = 'block';
        muteIndicator.classList.add('visible');
        micArea.classList.add('is-muted');
        if (isRunning) {
            micHint.textContent = 'Muted — click 🔇 to unmute';
            setStatus('connected', '🔇 Muted');
        }
    } else {
        muteBtn.classList.remove('muted');
        muteBtn.title = 'Mute mic';
        muteBtn.setAttribute('aria-label', 'Mute microphone');
        if (muteIconUnmuted) muteIconUnmuted.style.display = 'block';
        if (muteIconMuted) muteIconMuted.style.display = 'none';
        muteIndicator.classList.remove('visible');
        micArea.classList.remove('is-muted');
        if (isRunning) {
            micHint.textContent = 'Tap to speak';
            setStatus('connected', '✅ Ready');
        }
    }
}
