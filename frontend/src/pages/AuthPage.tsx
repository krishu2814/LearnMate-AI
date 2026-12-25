import { useState, type FormEvent } from 'react';
import { Eye, EyeOff, Sparkles } from 'lucide-react';
import { ThemeToggle } from '../components/ThemeToggle';
import { useAuth } from '../context/AuthContext';
import { ApiError } from '../lib/api';
import type { SkillLevel } from '../types/api';

export function AuthPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [skillLevel, setSkillLevel] = useState<SkillLevel>('intermediate');
  const [dailyMinutes, setDailyMinutes] = useState(60);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email.trim(), password);
      } else {
        await register({
          email: email.trim(),
          password,
          full_name: fullName.trim() || undefined,
          skill_level: skillLevel,
          daily_study_minutes: dailyMinutes,
        });
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("We couldn't connect to LearnMate right now. Please try again in a moment.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoAccount = async () => {
    setError(null);
    setSubmitting(true);
    const demoEmail = `learner_${Math.random().toString(36).slice(2, 8)}@learnmate.ai`;
    const demoPass = 'LearnMate123!';
    try {
      await register({
        email: demoEmail,
        password: demoPass,
        full_name: 'Alex Rivera',
        skill_level: 'intermediate',
        daily_study_minutes: 60,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Demo account creation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <section className="auth-card" aria-labelledby="auth-heading">
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.25rem' }}>
          <div className="brand" style={{ padding: 0 }}>
            <span className="brand-mark">
              <Sparkles size={17} />
            </span>
            <span>LearnMate AI</span>
          </div>
          <ThemeToggle />
        </div>

        <h1 id="auth-heading" className="page-title" style={{ marginBottom: '0.25rem' }}>
          {mode === 'login' ? 'Welcome back to LearnMate AI' : 'Start your personalized learning path'}
        </h1>
        <p className="page-subtitle" style={{ marginBottom: '1.25rem' }}>
          {mode === 'login'
            ? 'Master software engineering and computer science with guided lessons, Socratic mentoring, and adaptive practice.'
            : 'Build lasting mastery with tailored study roadmaps, active recall flashcards, and AI mock interviews.'}
        </p>

        {error && (
          <div className="alert alert-error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="stack">
          {mode === 'register' && (
            <div className="field">
              <label htmlFor="full-name">Full name</label>
              <input
                id="full-name"
                name="full_name"
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
              />
            </div>
          )}

          <div className="field">
            <label htmlFor="email">Email</label>
            <span id="email-hint" className="hint">
              Format: you@example.com
            </span>
            <input
              id="email"
              name="email"
              type="email"
              required
              autoComplete="username"
              spellCheck={false}
              aria-describedby="email-hint"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              enterKeyHint="next"
            />
            <span className="error-msg">Enter an email address like you@example.com.</span>
          </div>

          <div className="field">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <label htmlFor="password">Password</label>
              <button
                type="button"
                className="btn btn-sm"
                aria-pressed={showPassword}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                onClick={() => setShowPassword((v) => !v)}
              >
                {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
                <span>{showPassword ? 'Hide' : 'Show'}</span>
              </button>
            </div>
            {mode === 'register' && (
              <span id="pw-hint" className="hint">
                Minimum 8 characters.
              </span>
            )}
            <input
              id="password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              required
              minLength={8}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              aria-describedby={mode === 'register' ? 'pw-hint' : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              enterKeyHint="done"
            />
            <span className="error-msg">Password must be at least 8 characters.</span>
          </div>

          {mode === 'register' && (
            <div className="grid-2">
              <div className="field">
                <label htmlFor="skill-level">Skill level</label>
                <select
                  id="skill-level"
                  name="skill_level"
                  value={skillLevel}
                  onChange={(e) => setSkillLevel(e.target.value as SkillLevel)}
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="daily-minutes">Daily minutes</label>
                <input
                  id="daily-minutes"
                  name="daily_study_minutes"
                  type="number"
                  min={15}
                  max={480}
                  value={dailyMinutes}
                  onChange={(e) => setDailyMinutes(Number(e.target.value) || 60)}
                />
              </div>
            </div>
          )}

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div className="stack" style={{ marginTop: '1rem', gap: '0.625rem' }}>
          <button
            type="button"
            className="btn"
            disabled={submitting}
            onClick={() => void handleDemoAccount()}
          >
            <Sparkles size={15} />
            <span>Try Demo Student Account</span>
          </button>

          <button
            type="button"
            className="btn"
            onClick={() => {
              setError(null);
              setMode(mode === 'login' ? 'register' : 'login');
            }}
          >
            {mode === 'login' ? 'Need an account? Sign up' : 'Already have an account? Sign in'}
          </button>
        </div>
      </section>
    </div>
  );
}
