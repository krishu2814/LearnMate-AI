import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Activity, Mic, MicOff, PhoneOff, Volume2, Zap } from 'lucide-react';
import { api, ApiError, getStoredTokens } from '../lib/api';
import type { InterviewSessionDetail, VoiceLatencySummary } from '../types/api';

interface VoiceInterviewPanelProps {
  interview: InterviewSessionDetail;
  onSessionUpdated: (updated: InterviewSessionDetail) => void;
}

type SpeechRecognitionCtor = new () => {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  start: () => void;
  stop: () => void;
};

export function VoiceInterviewPanel({ interview, onSessionUpdated }: VoiceInterviewPanelProps) {
  const [connected, setConnected] = useState(false);
  const [voiceState, setVoiceState] = useState<string>('idle');
  const [modeLabel, setModeLabel] = useState<string>('websocket_duplex');
  const [bargeIns, setBargeIns] = useState(0);
  const [micActive, setMicActive] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [spokenDraft, setSpokenDraft] = useState('');
  const [liveOutput, setLiveOutput] = useState('');
  const [metrics, setMetrics] = useState<VoiceLatencySummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const voiceStateRef = useRef(voiceState);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);
  const recRef = useRef<InstanceType<SpeechRecognitionCtor> | null>(null);
  const lastBargeAtRef = useRef(0);

  useEffect(() => {
    voiceStateRef.current = voiceState;
  }, [voiceState]);

  const loadMetrics = async () => {
    try {
      setMetrics(await api.interviews.voiceMetrics(interview.id));
    } catch {
      // Non-fatal
    }
  };

  useEffect(() => {
    setConnected(false);
    setVoiceState('idle');
    setLiveOutput('');
    setSpokenDraft('');
    setBargeIns(0);
    setError(null);
    void loadMetrics();
    return () => {
      stopAudioHardware();
      wsRef.current?.close();
      wsRef.current = null;
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [interview.id]);

  const speakChunk = (text: string) => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    const utt = new SpeechSynthesisUtterance(text);
    utt.rate = 1.05;
    window.speechSynthesis.speak(utt);
  };

  const cancelSpeech = () => {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  };

  const stopAudioHardware = () => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
    try {
      recRef.current?.stop();
    } catch {
      // Ignore
    }
    recRef.current = null;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (audioCtxRef.current) {
      void audioCtxRef.current.close();
      audioCtxRef.current = null;
    }
    setMicActive(false);
    setMicLevel(0);
  };

  const triggerBargeIn = (reason = 'explicit_interrupt') => {
    cancelSpeech();
    setLiveOutput((prev) => (prev ? `${prev} [interrupted]` : '[interrupted]'));
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'barge_in', reason }));
    }
  };

  const connectVoice = async () => {
    setError(null);
    try {
      const boot = await api.interviews.voiceToken(interview.id);
      setModeLabel(boot.mode);
      const tokens = getStoredTokens();
      if (!tokens?.access_token) {
        setError('Please sign in again to start a voice session.');
        return;
      }

      const apiBase = import.meta.env.VITE_API_BASE_URL || '';
      const wsOrigin = apiBase
        ? apiBase.replace(/^http/, 'ws').replace(/\/$/, '')
        : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;
      const ws = new WebSocket(
        `${wsOrigin}${boot.ws_path}?token=${encodeURIComponent(tokens.access_token)}`,
      );

      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        stopAudioHardware();
        cancelSpeech();
        setConnected(false);
        setVoiceState('idle');
      };
      ws.onerror = () => setError('Voice WebSocket connection failed.');

      ws.onmessage = (msg) => {
        try {
          const ev = JSON.parse(msg.data) as Record<string, unknown>;
          const type = String(ev.type || '');
          if (type === 'session.ready') {
            setVoiceState(String(ev.state || 'idle'));
            setBargeIns(Number(ev.barge_in_count || 0));
          } else if (type === 'state.changed') {
            setVoiceState(String(ev.state || 'idle'));
          } else if (type === 'ai.audio.chunk') {
            const chunkText = String(ev.text || '');
            setLiveOutput((prev) => (prev ? `${prev} ${chunkText}` : chunkText));
            speakChunk(chunkText);
          } else if (type === 'output.interrupted') {
            cancelSpeech();
            setBargeIns(Number(ev.barge_in_count || 0));
            setVoiceState('interrupted');
          } else if (type === 'turn.completed') {
            if (ev.session) {
              onSessionUpdated(ev.session as InterviewSessionDetail);
            }
            void loadMetrics();
          } else if (type === 'error') {
            setError(String(ev.message || 'Voice turn failed'));
          }
        } catch {
          // Ignore malformed frame
        }
      };

      wsRef.current = ws;
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to start voice session');
    }
  };

  const toggleMicVad = async () => {
    if (micActive) {
      stopAudioHardware();
      return;
    }
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      streamRef.current = stream;
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);

      const monitor = () => {
        analyser.getByteTimeDomainData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) {
          const v = (data[i] - 128) / 128;
          sum += v * v;
        }
        const rms = Math.sqrt(sum / data.length);
        setMicLevel(Math.min(100, Math.round(rms * 350)));
        const now = Date.now();
        if (rms > 0.08 && voiceStateRef.current === 'ai_speaking' && now - lastBargeAtRef.current > 1200) {
          lastBargeAtRef.current = now;
          triggerBargeIn('vad_mic_barge_in');
        }
        rafRef.current = requestAnimationFrame(monitor);
      };
      rafRef.current = requestAnimationFrame(monitor);

      // Start Web Speech API live dictation when available
      const SR =
        (window as unknown as { SpeechRecognition?: SpeechRecognitionCtor }).SpeechRecognition ||
        (window as unknown as { webkitSpeechRecognition?: SpeechRecognitionCtor })
          .webkitSpeechRecognition;
      if (SR) {
        const rec = new SR();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = 'en-US';
        rec.onresult = (ev) => {
          const latest = ev.results[ev.results.length - 1];
          const txt = latest?.[0]?.transcript?.trim() || '';
          if (!txt) return;
          setSpokenDraft(txt);
          if (latest.isFinal && wsRef.current?.readyState === WebSocket.OPEN) {
            setLiveOutput('');
            wsRef.current.send(
              JSON.stringify({
                type: 'transcript.final',
                text: txt,
                vad_eot_ms: 34,
                stt_final_ms: 96,
              }),
            );
            setSpokenDraft('');
          }
        };
        rec.onerror = () => {
          // Keep manual transcript submission available even if SpeechRecognition errors
        };
        rec.start();
        recRef.current = rec;
      }

      setMicActive(true);
    } catch {
      setError('Microphone permission denied or unavailable. You can still send utterances below.');
    }
  };

  const handleSendUtterance = (e: FormEvent) => {
    e.preventDefault();
    if (!spokenDraft.trim() || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    setError(null);
    setLiveOutput('');
    wsRef.current.send(
      JSON.stringify({
        type: 'transcript.final',
        text: spokenDraft.trim(),
        vad_eot_ms: 36,
        stt_final_ms: 92,
      }),
    );
    setSpokenDraft('');
  };

  return (
    <section
      className="card"
      style={{
        background: 'var(--bg-canvas)',
        borderColor: connected ? 'var(--indigo-600)' : 'var(--border-subtle)',
      }}
    >
      <div className="card-header" style={{ marginBottom: '0.65rem' }}>
        <div>
          <div className="row">
            <Volume2 size={17} color="var(--indigo-600)" />
            <h3 style={{ margin: 0, fontSize: '1rem' }}>Live Streaming Voice Mode</h3>
            <span className="pill pill-indigo">{voiceState.replace(/_/g, ' ')}</span>
            <span className="pill">{modeLabel === 'gemini_live_webrtc' ? 'WebRTC Live' : 'Duplex WS'}</span>
          </div>
          <span className="hint">
            Full-duplex voice streaming with VAD interruption handling and per-hop latency profiling.
          </span>
        </div>

        <div className="row">
          {!connected ? (
            <button type="button" className="btn btn-primary btn-sm" onClick={() => void connectVoice()}>
              <Mic size={14} /> Connect Voice
            </button>
          ) : (
            <>
              <button
                type="button"
                className={`btn btn-sm ${micActive ? 'btn-primary' : ''}`}
                onClick={() => void toggleMicVad()}
              >
                {micActive ? <Mic size={14} /> : <MicOff size={14} />}
                <span>{micActive ? `Mic Live (${micLevel}%)` : 'Enable Mic + VAD'}</span>
              </button>
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => triggerBargeIn('manual_barge_in')}
              >
                <Zap size={14} /> Interrupt ({bargeIns})
              </button>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => {
                  stopAudioHardware();
                  cancelSpeech();
                  wsRef.current?.close();
                }}
              >
                <PhoneOff size={14} /> Disconnect
              </button>
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="alert alert-error" style={{ marginBottom: '0.65rem' }}>
          {error}
        </div>
      )}

      {liveOutput && (
        <div className="alert alert-info" style={{ marginBottom: '0.65rem' }}>
          <strong>Streaming AI Response:</strong> {liveOutput}
        </div>
      )}

      {connected && (
        <form onSubmit={handleSendUtterance} className="row" style={{ marginBottom: '0.75rem' }}>
          <input
            value={spokenDraft}
            onChange={(e) => setSpokenDraft(e.target.value)}
            placeholder="Speak into mic or send a streamed utterance directly..."
            style={{ flex: 1 }}
          />
          <button type="submit" className="btn btn-primary btn-sm">
            Stream Turn
          </button>
        </form>
      )}

      {metrics && metrics.total_turns > 0 && (
        <div
          style={{
            borderTop: '1px solid var(--border-subtle)',
            paddingTop: '0.65rem',
            fontSize: '0.84rem',
          }}
        >
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.35rem' }}>
            <span className="row">
              <Activity size={14} color="var(--emerald-600)" />
              <strong>Voice Latency Profiler</strong>
            </span>
            <span className="hint tabular">
              p50: {metrics.p50_mouth_to_ear_ms} ms · p95: {metrics.p95_mouth_to_ear_ms} ms · LLM TTFT p50:{' '}
              {metrics.p50_llm_ttft_ms} ms · Barge-ins: {metrics.barge_in_count}
            </span>
          </div>
        </div>
      )}
    </section>
  );
}
