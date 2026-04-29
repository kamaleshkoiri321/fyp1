const API = '/api/v1';

let audioBlob = null;
let audioFile = null;
let mediaRecorder = null;
let recordedChunks = [];
let currentTranscript = '';
let currentFeedback = null;
let ws = null;

const $ = (id) => document.getElementById(id);

const uploadZone = $('uploadZone');
const audioFileInput = $('audioFile');
const fileNameEl = $('fileName');
const startRecBtn = $('startRec');
const stopRecBtn = $('stopRec');
const recStatus = $('recStatus');
const transcribeBtn = $('transcribeBtn');
const transcribeLoader = $('transcribeLoader');
const transcriptCard = $('transcriptCard');
const transcriptText = $('transcriptText');
const feedbackBtn = $('feedbackBtn');
const editTranscriptBtn = $('editTranscriptBtn');
const feedbackLoader = $('feedbackLoader');
const feedbackCard = $('feedbackCard');
const downloadPdfBtn = $('downloadPdfBtn');
const startOverBtn = $('startOverBtn');
const pdfLoader = $('pdfLoader');

// ── File Upload ──
audioFileInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) {
        audioFile = file;
        audioBlob = null;
        fileNameEl.textContent = file.name;
        transcribeBtn.disabled = false;
    }
});

// ── Drag & Drop ──
uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('drag-over');
});
uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('drag-over'));
uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('audio')) {
        audioFile = file;
        audioBlob = null;
        fileNameEl.textContent = file.name;
        transcribeBtn.disabled = false;
    }
});

// ── Audio Recording ──
startRecBtn.addEventListener('click', async () => {
    try {
        // Connect to WebSocket
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}${API}/ws/transcribe`;
        console.log('Connecting to WebSocket:', wsUrl);
        
        currentTranscript = ''; // Reset transcript
        ws = new WebSocket(wsUrl);

        ws.onopen = () => {
            console.log('WebSocket connected');
            recStatus.textContent = '● Recording... (Live transcription active)';
        };

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'transcription') {
                    const newText = data.segments
                        .map(s => s.text.trim())
                        .filter(t => t)
                        .join(' ');
                    if (newText) {
                        currentTranscript += (currentTranscript ? ' ' : '') + newText;
                        transcriptText.textContent = currentTranscript;
                        // Show transcript card
                        if (transcriptCard.classList.contains('hidden')) {
                            $('inputCard').classList.add('hidden');
                            transcriptCard.classList.remove('hidden');
                        }
                    }
                } else if (data.type === 'feedback') {
                    currentFeedback = data.feedback;
                    renderFeedback(currentFeedback);
                    // Show feedback card
                    if ($('feedbackCard').classList.contains('hidden')) {
                        $('feedbackCard').classList.remove('hidden');
                    }
                }
            } catch (err) {
                console.error('Error parsing WebSocket message:', err, event.data);
            }
        };

        ws.onerror = (error) => {
            console.error('WebSocket error:', error);
            recStatus.textContent = '❌ WebSocket connection failed';
        };

        ws.onclose = () => {
            console.log('WebSocket closed');
        };

        // Get microphone stream
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        recordedChunks = [];
        
        // Detect supported MIME type
        let mimeType = 'audio/webm';
        const supportedTypes = [
            'audio/webm',
            'audio/webm;codecs=opus',
            'audio/mp4',
            'audio/ogg'
        ];
        
        for (const type of supportedTypes) {
            if (MediaRecorder.isTypeSupported(type)) {
                mimeType = type;
                console.log(`Using MIME type: ${mimeType}`);
                break;
            }
        }

        mediaRecorder = new MediaRecorder(stream, { 
            mimeType: mimeType,
            audioBitsPerSecond: 128000 
        });

        mediaRecorder.ondataavailable = (e) => {
            if (e.data.size > 0) {
                // Save chunk for fallback blob
                recordedChunks.push(e.data);
                
                // Send to WebSocket for live transcription
                if (ws && ws.readyState === WebSocket.OPEN) {
                    try {
                        ws.send(e.data);
                        console.log(`Sent ${e.data.size} bytes (${mimeType})`);
                    } catch (err) {
                        console.error('Error sending audio chunk:', err);
                    }
                }
            }
        };

        mediaRecorder.onstop = () => {
            console.log('Media recorder stopped');
            recStatus.textContent = '⏳ Recording stopped — processing remaining audio...';
            recStatus.classList.remove('active');
            startRecBtn.classList.remove('recording');
            stream.getTracks().forEach((t) => t.stop());
            
            // Save recording as blob for fallback
            const blob = new Blob(recordedChunks, { type: mimeType });
            audioBlob = blob;
            console.log(`Recording saved: ${blob.size} bytes`);
            
            // Close WebSocket after giving server time to process remaining buffer
            // The server processes remaining audio when the WS disconnects
            setTimeout(() => {
                if (ws && ws.readyState === WebSocket.OPEN) {
                    ws.close();
                }
                
                // Check if live transcription produced any results
                if (currentTranscript.trim()) {
                    recStatus.textContent = '✅ Done! Transcript and feedback are shown above.';
                    // Make sure transcript card is visible
                    if (transcriptCard.classList.contains('hidden')) {
                        transcriptCard.classList.remove('hidden');
                        transcriptText.textContent = currentTranscript;
                    }
                } else {
                    // No live transcript — enable manual transcribe button as fallback
                    recStatus.textContent = '⚠️ Recording saved! Click "Transcribe Audio" to process it.';
                    transcribeBtn.disabled = false;
                }
            }, 3000);
        };

        mediaRecorder.onerror = (err) => {
            console.error('Media recorder error:', err);
            recStatus.textContent = '❌ Recording error: ' + err.error;
        };

        mediaRecorder.start(1000); // Send chunks every 1 second
        startRecBtn.classList.add('recording');
        startRecBtn.disabled = true;
        stopRecBtn.disabled = false;
        recStatus.textContent = '● Recording...';
        recStatus.classList.add('active');
        console.log(`Media recorder started with ${mimeType}`);
    } catch (err) {
        console.error('Recording error:', err);
        recStatus.textContent = '❌ ' + err.message;
        if (ws) {
            ws.close();
        }
        startRecBtn.disabled = false;
    }
});

stopRecBtn.addEventListener('click', () => {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
        startRecBtn.disabled = false;
        stopRecBtn.disabled = true;
    }
});

// ── Transcribe ──
transcribeBtn.addEventListener('click', async () => {
    const formData = new FormData();
    if (audioFile) {
        formData.append('file', audioFile);
    } else if (audioBlob) {
        formData.append('file', audioBlob, 'recording.webm');
    } else {
        return;
    }

    $('inputCard').classList.add('hidden');
    transcribeLoader.classList.add('active');

    try {
        const res = await fetch(`${API}/transcribe`, { method: 'POST', body: formData });
        if (!res.ok) throw new Error(await res.text());
        const data = await res.json();
        currentTranscript = data.transcript;
        transcriptText.textContent = currentTranscript;
        transcribeLoader.classList.remove('active');
        transcriptCard.classList.remove('hidden');
    } catch (err) {
        transcribeLoader.classList.remove('active');
        $('inputCard').classList.remove('hidden');
        alert('Transcription failed: ' + err.message);
    }
});

// ── Edit Transcript ──
editTranscriptBtn.addEventListener('click', () => {
    const isEditing = transcriptText.contentEditable === 'true';
    if (isEditing) {
        transcriptText.contentEditable = 'false';
        transcriptText.style.border = '';
        currentTranscript = transcriptText.textContent;
        editTranscriptBtn.textContent = '✏️ Edit';
    } else {
        transcriptText.contentEditable = 'true';
        transcriptText.style.border = '1px solid var(--accent)';
        transcriptText.focus();
        editTranscriptBtn.textContent = '✅ Save';
    }
});

// ── Generate Feedback ──
feedbackBtn.addEventListener('click', async () => {
    transcriptCard.classList.add('hidden');
    feedbackLoader.classList.add('active');

    try {
        const res = await fetch(`${API}/feedback`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ transcript: currentTranscript }),
        });
        if (!res.ok) throw new Error(await res.text());
        currentFeedback = await res.json();
        renderFeedback(currentFeedback);
        feedbackLoader.classList.remove('active');
        feedbackCard.classList.remove('hidden');
    } catch (err) {
        feedbackLoader.classList.remove('active');
        transcriptCard.classList.remove('hidden');
        alert('Feedback generation failed: ' + err.message);
    }
});

// ── Render Feedback ──
function renderFeedback(fb) {
    const recBadge = $('recBadge');
    const rec = fb.final_recommendation.toLowerCase().trim();
    recBadge.className = 'recommendation-badge';
    if (rec === 'hire') {
        recBadge.classList.add('rec-hire');
        recBadge.innerHTML = '✅ ' + fb.final_recommendation;
    } else if (rec === 'reject') {
        recBadge.classList.add('rec-reject');
        recBadge.innerHTML = '❌ ' + fb.final_recommendation;
    } else {
        recBadge.classList.add('rec-maybe');
        recBadge.innerHTML = '🤔 ' + fb.final_recommendation;
    }

    const scores = [
        { label: 'Technical', value: fb.technical_score, color: '#3b82f6' },
        { label: 'Communication', value: fb.communication_score, color: '#8b5cf6' },
        { label: 'Confidence', value: fb.confidence_score, color: '#10b981' },
    ];
    $('scoresGrid').innerHTML = scores
        .map(
            (s) => `
        <div class="score-card">
            <div class="score-label">${s.label}</div>
            <div class="score-value" style="color:${s.color}">${s.value}</div>
            <div class="score-bar">
                <div class="score-bar-fill" style="width:${s.value * 10}%;background:${s.color}"></div>
            </div>
        </div>`
        )
        .join('');

    $('strengthsList').innerHTML = fb.strengths.map((s) => `<li class="strength-item">${s}</li>`).join('');
    $('weaknessesList').innerHTML = fb.weaknesses.map((w) => `<li class="weakness-item">${w}</li>`).join('');
    $('suggestionsList').innerHTML = fb.improvement_suggestions.map((s) => `<li class="suggestion-item">${s}</li>`).join('');
}

// ── Download PDF ──
downloadPdfBtn.addEventListener('click', async () => {
    if (!currentFeedback) return;
    feedbackCard.classList.add('hidden');
    pdfLoader.classList.add('active');

    try {
        const res = await fetch(`${API}/report`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                feedback: currentFeedback,
                transcript: currentTranscript,
                candidate_name: 'Candidate',
            }),
        });
        if (!res.ok) throw new Error(await res.text());

        const blob = await res.blob();
        const pdfBlob = new Blob([blob], { type: 'application/pdf' });
        const url = URL.createObjectURL(pdfBlob);
        const link = document.createElement('a');
        link.href = url;
        link.download = 'interview_feedback.pdf';
        link.style.display = 'none';
        document.body.appendChild(link);
        link.click();
        setTimeout(() => {
            document.body.removeChild(link);
            URL.revokeObjectURL(url);
        }, 1000);
    } catch (err) {
        alert('PDF generation failed: ' + err.message);
    }

    pdfLoader.classList.remove('active');
    feedbackCard.classList.remove('hidden');
});

// ── Start Over ──
startOverBtn.addEventListener('click', () => {
    feedbackCard.classList.add('hidden');
    transcriptCard.classList.add('hidden');
    $('inputCard').classList.remove('hidden');
    audioBlob = null;
    audioFile = null;
    currentTranscript = '';
    currentFeedback = null;
    fileNameEl.textContent = '';
    transcribeBtn.disabled = true;
    audioFileInput.value = '';
    recStatus.textContent = 'Click the microphone to start recording';
});
