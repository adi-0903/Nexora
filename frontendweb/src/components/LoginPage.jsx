import React, { useState } from 'react';
import {
    Sparkles,
    Play,
    BarChart3,
    Trophy,
    Eye,
    EyeOff,
    Mail,
    Lock,
    User as UserIcon,
    ArrowRight,
    CheckCircle2,
    GraduationCap,
    Star,
} from 'lucide-react';
import './LoginPage.css';
import { NexoraWordmark } from './NexoraWordmark';
import api from '../api.js';
import { extractApiError } from '../utils/helpers';

const HIGHLIGHTS = [
    {
        icon: <Play size={16} />,
        title: 'Expert-Led Courses',
        accent: 'teal',
    },
    {
        icon: <BarChart3 size={16} />,
        title: 'Track Your Progress',
        accent: 'amber',
    },
    {
        icon: <Trophy size={16} />,
        title: 'Achieve Your Goals',
        accent: 'coral',
    },
];

export function LoginPage({ onBack }) {
    const [authMode, setAuthMode] = useState('login'); // 'login' | 'register'
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [rememberMe, setRememberMe] = useState(false);

    const [fullName, setFullName] = useState('');
    const [regEmail, setRegEmail] = useState('');
    const [regPassword, setRegPassword] = useState('');
    const [regConfirmPassword, setRegConfirmPassword] = useState('');
    const [showRegPassword, setShowRegPassword] = useState(false);
    const [showRegConfirm, setShowRegConfirm] = useState(false);

    const [loading, setLoading] = useState(false);
    const [errorMsg, setErrorMsg] = useState('');
    const [msg, setMsg] = useState('');
    const [forgotStep, setForgotStep] = useState(null); // 'identifier' | 'otp'
    const [forgotId, setForgotId] = useState('');
    const [otpCode, setOtpCode] = useState('');
    const [newPass, setNewPass] = useState('');
    const [showPassword, setShowPassword] = useState(false);
    const [showNewPass, setShowNewPass] = useState(false);

    const switchMode = (mode) => {
        setErrorMsg('');
        setMsg('');
        setForgotStep(null);
        setAuthMode(mode);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        setErrorMsg('');
        setMsg('');
        try {
            const response = await api.post('auth/login/', {
                email,
                password,
                remember_me: rememberMe,
            });
            const userData = response.data;
            if (userData?.user && userData?.access) {
                localStorage.setItem('accessToken', userData.access);
                if (userData.refresh) {
                    localStorage.setItem('refreshToken', userData.refresh);
                }
                onBack(userData.user);
            } else {
                setErrorMsg('Unexpected login response from server. Please try again.');
            }
        } catch (error) {
            if (error.response && error.response.data) {
                setErrorMsg(extractApiError(error, 'Invalid email or password. Please try again.'));
            } else if (error.code === 'ECONNABORTED') {
                setErrorMsg('Login timed out. Please check your connection and try again.');
            } else {
                setErrorMsg('Network error. Is the backend running?');
            }
        } finally {
            setLoading(false);
        }
    };

    const handleRegister = async (e) => {
        e.preventDefault();
        setErrorMsg('');
        setMsg('');

        if (fullName.trim().length < 2) {
            setErrorMsg('Please enter your full name (at least 2 characters).');
            return;
        }
        if (regPassword !== regConfirmPassword) {
            setErrorMsg('Passwords do not match.');
            return;
        }

        setLoading(true);
        try {
            const response = await api.post('auth/register/', {
                name: fullName.trim(),
                email: regEmail.trim(),
                password: regPassword,
                password_confirm: regConfirmPassword,
                role: 'student',
            });
            const payload = response.data?.data || response.data;
            if (payload?.user && payload?.tokens?.access) {
                localStorage.setItem('accessToken', payload.tokens.access);
                if (payload.tokens.refresh) {
                    localStorage.setItem('refreshToken', payload.tokens.refresh);
                }
                onBack(payload.user);
            } else {
                setMsg('Account created! Please sign in with your credentials.');
                setAuthMode('login');
            }
        } catch (error) {
            if (error.response && error.response.data) {
                setErrorMsg(extractApiError(error, 'Account creation failed. Please try again.'));
            } else {
                setErrorMsg('Network error. Is the backend running?');
            }
        } finally {
            setLoading(false);
        }
    };

    const handleForgotRequest = async (e) => {
        e.preventDefault();
        setLoading(true);
        setErrorMsg('');
        setMsg('');
        try {
            const res = await api.post('auth/forgot-password/request/', { identifier: forgotId });
            if (res.data && res.data.success) {
                setMsg(res.data.message);
                setForgotStep('otp');
            }
        } catch (error) {
            setErrorMsg(error.response?.data?.message || 'Failed to send OTP.');
        } finally {
            setLoading(false);
        }
    };

    const handleForgotVerify = async (e) => {
        e.preventDefault();
        setLoading(true);
        setErrorMsg('');
        setMsg('');
        try {
            const res = await api.post('auth/forgot-password/verify/', {
                identifier: forgotId,
                otp_code: otpCode,
                new_password: newPass,
            });
            if (res.data && res.data.success) {
                setMsg(res.data.message);
                setTimeout(() => {
                    setForgotStep(null);
                    setMsg('');
                }, 3000);
            }
        } catch (error) {
            setErrorMsg(error.response?.data?.message || 'Verification failed.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="abyssal-auth">
            {/* Atmospheric Background Layers */}
            <div className="abyssal-bg-media" aria-hidden="true" />
            <div className="abyssal-dot-grid" aria-hidden="true" />
            <div className="abyssal-orb orb-teal" aria-hidden="true" />
            <div className="abyssal-orb orb-amber" aria-hidden="true" />
            <div className="abyssal-orb orb-coral" aria-hidden="true" />

            {/* Top Navigation Bar */}
            <header className="abyssal-topbar">
                <div className="abyssal-brand">
                    <img src="/nexora-emblem.png" alt="NEXORA" className="abyssal-logo-img" />
                    <NexoraWordmark />
                </div>

                <div className="abyssal-status-pill" role="status">
                    <span className="abyssal-status-dot" aria-hidden="true" />
                    <span>AI-Powered Learning &bull; 2026</span>
                </div>
            </header>

            {/* Split Content Stage */}
            <main className="abyssal-stage">
                {/* Left Editorial Hero */}
                <section className="abyssal-hero">
                    <div className="abyssal-eyebrow">
                        <Sparkles size={14} aria-hidden="true" />
                        <span>Next-Gen AI Learning</span>
                    </div>

                    <h1 className="abyssal-headline">
                        Master Skills
                        <br />
                        Beyond{' '}
                        <span className="abyssal-headline-accent">
                            Limits.
                            <svg className="abyssal-swoosh" viewBox="0 0 180 14" fill="none" aria-hidden="true">
                                <defs>
                                    <linearGradient id="abyssalSwooshGrad" x1="0" y1="0" x2="180" y2="0" gradientUnits="userSpaceOnUse">
                                        <stop offset="0%" stopColor="#10E8C6" />
                                        <stop offset="100%" stopColor="#F6B73C" />
                                    </linearGradient>
                                </defs>
                                <path
                                    d="M2 10.5C52 3 126 2 178 8"
                                    stroke="url(#abyssalSwooshGrad)"
                                    strokeWidth="3.5"
                                    strokeLinecap="round"
                                />
                            </svg>
                        </span>
                    </h1>

                    <p className="abyssal-lead">
                        Adaptive AI tutoring, live interactive classrooms, and real-time mastery tracking built for ambitious learners.
                    </p>

                    <ul className="abyssal-features">
                        {HIGHLIGHTS.map((item) => (
                            <li className="abyssal-feature-chip" key={item.title}>
                                <span className={`abyssal-feature-icon ${item.accent}`} aria-hidden="true">
                                    {item.icon}
                                </span>
                                <span>{item.title}</span>
                            </li>
                        ))}
                    </ul>

                    <div className="abyssal-trust-pill">
                        <div className="abyssal-avatars" aria-hidden="true">
                            <span className="av-teal">A</span>
                            <span className="av-amber">R</span>
                            <span className="av-coral">K</span>
                            <span className="av-ivory">S</span>
                        </div>
                        <div className="abyssal-trust-copy">
                            <strong>Built for Learners Everywhere</strong>
                            <span className="abyssal-trust-stars" aria-label="5 out of 5 stars">
                                <Star size={12} fill="#F6B73C" color="#F6B73C" />
                                <Star size={12} fill="#F6B73C" color="#F6B73C" />
                                <Star size={12} fill="#F6B73C" color="#F6B73C" />
                                <Star size={12} fill="#F6B73C" color="#F6B73C" />
                                <Star size={12} fill="#F6B73C" color="#F6B73C" />
                                <span>Worldwide</span>
                            </span>
                        </div>
                    </div>
                </section>

                {/* Right Frosted Obsidian Glass Card */}
                <section className="abyssal-card-wrap">
                    <article className="abyssal-glass-card">
                        {!forgotStep && (
                            <div className="abyssal-mode-switch" role="tablist" aria-label="Authentication mode">
                                <button
                                    type="button"
                                    role="tab"
                                    aria-selected={authMode === 'login'}
                                    className={`abyssal-mode-tab ${authMode === 'login' ? 'active' : ''}`}
                                    onClick={() => switchMode('login')}
                                >
                                    Sign In
                                </button>
                                <button
                                    type="button"
                                    role="tab"
                                    aria-selected={authMode === 'register'}
                                    className={`abyssal-mode-tab ${authMode === 'register' ? 'active' : ''}`}
                                    onClick={() => switchMode('register')}
                                >
                                    Create Account
                                </button>
                            </div>
                        )}

                        {!forgotStep && authMode === 'login' ? (
                            <div className="abyssal-card-inner" key="login">
                                <div className="abyssal-card-header">
                                    <h2>Welcome Back</h2>
                                    <p>Continue your learning journey</p>
                                </div>

                                <form className="abyssal-form" onSubmit={handleSubmit}>
                                    {errorMsg && <div className="abyssal-alert abyssal-alert-error">{errorMsg}</div>}
                                    {msg && <div className="abyssal-alert abyssal-alert-success">{msg}</div>}

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Email Address or ID</span>
                                        <div className="abyssal-input-wrap">
                                            <Mail size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type="text"
                                                placeholder="Email address or ID"
                                                autoComplete="username"
                                                required
                                                value={email}
                                                onChange={(e) => setEmail(e.target.value)}
                                            />
                                        </div>
                                    </label>

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Password</span>
                                        <div className="abyssal-input-wrap">
                                            <Lock size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type={showPassword ? 'text' : 'password'}
                                                placeholder="Password"
                                                autoComplete="current-password"
                                                required
                                                value={password}
                                                onChange={(e) => setPassword(e.target.value)}
                                            />
                                            <button
                                                type="button"
                                                className="abyssal-eye-btn"
                                                aria-label={showPassword ? 'Hide password' : 'Show password'}
                                                onClick={() => setShowPassword(!showPassword)}
                                            >
                                                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                                            </button>
                                        </div>
                                    </label>

                                    <div className="abyssal-row-between">
                                        <label className="abyssal-checkbox">
                                            <input
                                                type="checkbox"
                                                checked={rememberMe}
                                                onChange={(e) => setRememberMe(e.target.checked)}
                                            />
                                            <span className="abyssal-checkbox-box" />
                                            <span>Remember Me</span>
                                        </label>
                                        <a
                                            href="#forgot"
                                            className="abyssal-link"
                                            onClick={(e) => {
                                                e.preventDefault();
                                                setErrorMsg('');
                                                setMsg('');
                                                setForgotStep('identifier');
                                            }}
                                        >
                                            Forgot Password?
                                        </a>
                                    </div>

                                    <button type="submit" className="abyssal-cta-btn" disabled={loading}>
                                        <span>{loading ? 'Signing in...' : 'Sign In'}</span>
                                        <ArrowRight size={18} aria-hidden="true" />
                                    </button>

                                    <div className="abyssal-divider">
                                        <span>New to NEXORA?</span>
                                    </div>

                                    <div className="abyssal-footer">
                                        Don&apos;t have an account?{' '}
                                        <a
                                            href="#register"
                                            className="abyssal-link bold"
                                            onClick={(e) => {
                                                e.preventDefault();
                                                switchMode('register');
                                            }}
                                        >
                                            Create Student Account
                                        </a>
                                    </div>
                                </form>
                            </div>
                        ) : !forgotStep && authMode === 'register' ? (
                            <div className="abyssal-card-inner" key="register">
                                <div className="abyssal-card-header">
                                    <div className="abyssal-role-pill">
                                        <GraduationCap size={14} aria-hidden="true" />
                                        <span>Students only</span>
                                    </div>
                                    <h2>Join NEXORA</h2>
                                    <p>Create your free student account to start learning</p>
                                </div>

                                <form className="abyssal-form abyssal-form-compact" onSubmit={handleRegister}>
                                    {errorMsg && <div className="abyssal-alert abyssal-alert-error">{errorMsg}</div>}
                                    {msg && <div className="abyssal-alert abyssal-alert-success">{msg}</div>}

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Full Name</span>
                                        <div className="abyssal-input-wrap">
                                            <UserIcon size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type="text"
                                                placeholder="Full Name"
                                                autoComplete="name"
                                                required
                                                value={fullName}
                                                onChange={(e) => setFullName(e.target.value)}
                                            />
                                        </div>
                                    </label>

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Student Email</span>
                                        <div className="abyssal-input-wrap">
                                            <Mail size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type="email"
                                                placeholder="Student Email Address"
                                                autoComplete="email"
                                                required
                                                value={regEmail}
                                                onChange={(e) => setRegEmail(e.target.value)}
                                            />
                                        </div>
                                    </label>

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Password</span>
                                        <div className="abyssal-input-wrap">
                                            <Lock size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type={showRegPassword ? 'text' : 'password'}
                                                placeholder="Password"
                                                autoComplete="new-password"
                                                required
                                                value={regPassword}
                                                onChange={(e) => setRegPassword(e.target.value)}
                                            />
                                            <button
                                                type="button"
                                                className="abyssal-eye-btn"
                                                aria-label={showRegPassword ? 'Hide password' : 'Show password'}
                                                onClick={() => setShowRegPassword(!showRegPassword)}
                                            >
                                                {showRegPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                                            </button>
                                        </div>
                                    </label>

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Confirm Password</span>
                                        <div className="abyssal-input-wrap">
                                            <CheckCircle2 size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type={showRegConfirm ? 'text' : 'password'}
                                                placeholder="Confirm Password"
                                                autoComplete="new-password"
                                                required
                                                value={regConfirmPassword}
                                                onChange={(e) => setRegConfirmPassword(e.target.value)}
                                            />
                                            <button
                                                type="button"
                                                className="abyssal-eye-btn"
                                                aria-label={showRegConfirm ? 'Hide password' : 'Show password'}
                                                onClick={() => setShowRegConfirm(!showRegConfirm)}
                                            >
                                                {showRegConfirm ? <EyeOff size={17} /> : <Eye size={17} />}
                                            </button>
                                        </div>
                                    </label>

                                    <button type="submit" className="abyssal-cta-btn" disabled={loading}>
                                        <span>{loading ? 'Creating Account...' : 'Create Student Account'}</span>
                                        <ArrowRight size={18} aria-hidden="true" />
                                    </button>

                                    <div className="abyssal-footer">
                                        Already have an account?{' '}
                                        <a
                                            href="#login"
                                            className="abyssal-link bold"
                                            onClick={(e) => {
                                                e.preventDefault();
                                                switchMode('login');
                                            }}
                                        >
                                            Sign In
                                        </a>
                                    </div>
                                </form>
                            </div>
                        ) : forgotStep === 'identifier' ? (
                            <div className="abyssal-card-inner" key="forgot-id">
                                <div className="abyssal-card-header">
                                    <h2>Reset Password</h2>
                                    <p>Enter your email, phone, or ID to receive a 4-digit code</p>
                                </div>

                                <form className="abyssal-form" onSubmit={handleForgotRequest}>
                                    {errorMsg && <div className="abyssal-alert abyssal-alert-error">{errorMsg}</div>}

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Email, Phone, or ID</span>
                                        <div className="abyssal-input-wrap">
                                            <Mail size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type="text"
                                                placeholder="Email, Phone, or ID"
                                                required
                                                value={forgotId}
                                                onChange={(e) => setForgotId(e.target.value)}
                                            />
                                        </div>
                                    </label>

                                    <button type="submit" className="abyssal-cta-btn" disabled={loading}>
                                        <span>{loading ? 'Sending...' : 'Send Code'}</span>
                                        <ArrowRight size={18} aria-hidden="true" />
                                    </button>

                                    <div className="abyssal-footer">
                                        <a
                                            href="#login"
                                            className="abyssal-link bold"
                                            onClick={(e) => {
                                                e.preventDefault();
                                                switchMode('login');
                                            }}
                                        >
                                            Back to Sign In
                                        </a>
                                    </div>
                                </form>
                            </div>
                        ) : (
                            <div className="abyssal-card-inner" key="forgot-otp">
                                <div className="abyssal-card-header">
                                    <h2>Verify Code</h2>
                                    <p>Enter the 4-digit code sent to you and set a new password</p>
                                </div>

                                <form className="abyssal-form" onSubmit={handleForgotVerify}>
                                    {errorMsg && <div className="abyssal-alert abyssal-alert-error">{errorMsg}</div>}
                                    {msg && <div className="abyssal-alert abyssal-alert-success">{msg}</div>}

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">Verification Code</span>
                                        <div className="abyssal-input-wrap">
                                            <CheckCircle2 size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type="text"
                                                placeholder="4-digit Code"
                                                required
                                                maxLength={4}
                                                value={otpCode}
                                                onChange={(e) => setOtpCode(e.target.value)}
                                            />
                                        </div>
                                    </label>

                                    <label className="abyssal-field">
                                        <span className="abyssal-label">New Password</span>
                                        <div className="abyssal-input-wrap">
                                            <Lock size={17} className="abyssal-input-icon" aria-hidden="true" />
                                            <input
                                                type={showNewPass ? 'text' : 'password'}
                                                placeholder="New Password"
                                                required
                                                value={newPass}
                                                onChange={(e) => setNewPass(e.target.value)}
                                            />
                                            <button
                                                type="button"
                                                className="abyssal-eye-btn"
                                                aria-label={showNewPass ? 'Hide password' : 'Show password'}
                                                onClick={() => setShowNewPass(!showNewPass)}
                                            >
                                                {showNewPass ? <EyeOff size={17} /> : <Eye size={17} />}
                                            </button>
                                        </div>
                                    </label>

                                    <button type="submit" className="abyssal-cta-btn" disabled={loading}>
                                        <span>{loading ? 'Verifying...' : 'Reset Password'}</span>
                                        <ArrowRight size={18} aria-hidden="true" />
                                    </button>

                                    <div className="abyssal-footer">
                                        <a
                                            href="#identifier"
                                            className="abyssal-link bold"
                                            onClick={(e) => {
                                                e.preventDefault();
                                                setErrorMsg('');
                                                setMsg('');
                                                setForgotStep('identifier');
                                            }}
                                        >
                                            Change Identifier
                                        </a>
                                    </div>
                                </form>
                            </div>
                        )}
                    </article>
                </section>
            </main>
        </div>
    );
}
