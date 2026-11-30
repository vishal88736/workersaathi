/** Capture microphone input and play reply audio. */

let replyAudio = null;

function flushAudio() {
    replyAudio?.pause();
    replyAudio = null;
    window.speechSynthesis?.cancel();
}

function playAudioBase64(base64) {
    flushAudio();
    replyAudio = new Audio(`data:audio/wav;base64,${base64}`);
    return replyAudio.play().then(() => true, () => false);
}

function speakText(text, language = '') {
    const synthesis = window.speechSynthesis;
    if (!synthesis || !text) return false;
    const code = language || (/[\u0900-\u097f]/.test(text) ? 'hi-IN' : 'en-IN');
    const family = code.split('-')[0];
    const voices = synthesis.getVoices().filter(voice => voice.localService);
    const voice = voices.find(item => item.lang.toLowerCase() === code.toLowerCase())
        || voices.find(item => item.lang.split('-')[0] === family);
    if (!voice) return false;
    flushAudio();
    const utterance = new SpeechSynthesisUtterance(text.replace(/https?:\/\/\S+|[*_#`]/g, ''));
    utterance.voice = voice;
    utterance.lang = voice.lang;
    synthesis.speak(utterance);
    return true;
}

// ── MediaRecorder-based recording ────────────────────────────────

async function startRecording() {
    try {
        micStream = await navigator.mediaDevices.getUserMedia({
            audio: {
                sampleRate: RECORDING_SAMPLE_RATE,
                channelCount: RECORDING_CHANNELS,
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true,
            }
        });
    } catch (e) {
        addMsg('system', '🎙️ Microphone access denied. Please allow microphone access.');
        return false;
    }

    audioChunks = [];

    try {
        const mimeType = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/webm']
            .find(type => MediaRecorder.isTypeSupported(type));
        mediaRecorder = new MediaRecorder(micStream, mimeType ? { mimeType } : {});
    } catch {
        releaseRecording();
        addMsg('system', 'Recording is unavailable in this browser. You can type your answer.');
        return false;
    }

    mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunks.push(e.data);
    };

    mediaRecorder.start();
    isRecording = true;

    // Start visualizer
    startVisualizer();

    return true;
}

function stopRecording() {
    return new Promise((resolve) => {
        if (!mediaRecorder || mediaRecorder.state === 'inactive') {
            resolve(null);
            return;
        }

        mediaRecorder.onstop = () => {
            const blob = new Blob(audioChunks, { type: mediaRecorder.mimeType });
            audioChunks = [];
            isRecording = false;
            resolve(blob);
        };

        mediaRecorder.stop();
    });
}

function releaseRecording() {
    if (micStream) {
        micStream.getTracks().forEach(t => t.stop());
        micStream = null;
    }
    if (mediaRecorder) {
        mediaRecorder = null;
    }
    isRecording = false;
    stopVisualizer();
}

// ── Visualizer ──────────────────────────────────────────────────

let analyserNode = null;
let analyserCtx = null;
let animationId = null;

function startVisualizer() {
    if (!micStream) return;

    analyserCtx = new AudioContext({ sampleRate: RECORDING_SAMPLE_RATE });
    const source = analyserCtx.createMediaStreamSource(micStream);
    analyserNode = analyserCtx.createAnalyser();
    analyserNode.fftSize = 256;
    source.connect(analyserNode);

    const canvas = document.getElementById('audioVisualizer');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    canvas.width = 140;
    canvas.height = 140;

    const bufferLength = analyserNode.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    function draw() {
        if (!isRecording && !isRunning) {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            return;
        }
        animationId = requestAnimationFrame(draw);

        analyserNode.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < bufferLength; i++) sum += dataArray[i];
        let average = sum / bufferLength;

        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Outer glow
        let radius = 35 + (average / 255) * 30;
        ctx.beginPath();
        ctx.arc(canvas.width / 2, canvas.height / 2, radius, 0, 2 * Math.PI);
        ctx.fillStyle = isRecording
            ? 'rgba(239, 68, 68, 0.4)'   // Red pulse while recording
            : 'rgba(224, 122, 47, 0.5)';  // Saffron while idle
        ctx.fill();

        // Inner circle
        ctx.beginPath();
        ctx.arc(canvas.width / 2, canvas.height / 2, radius * 0.7, 0, 2 * Math.PI);
        ctx.fillStyle = isRecording
            ? 'rgba(239, 68, 68, 0.7)'
            : 'rgba(224, 122, 47, 0.8)';
        ctx.fill();
    }

    draw();
}

function stopVisualizer() {
    if (animationId) {
        cancelAnimationFrame(animationId);
        animationId = null;
    }
    if (analyserCtx) {
        analyserCtx.close().catch(() => {});
        analyserCtx = null;
        analyserNode = null;
    }
    const canvas = document.getElementById('audioVisualizer');
    if (canvas) {
        const ctx = canvas.getContext('2d');
        ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
}
