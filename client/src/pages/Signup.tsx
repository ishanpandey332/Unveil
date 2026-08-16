import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { motion, Variants } from 'framer-motion'
import { Eye, EyeOff, Mail, Lock, User, AlertCircle, FileText, Image as ImageIcon, Video, Globe, Check, Zap, Shield, Sparkles } from 'lucide-react'

const CSS = `
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600&display=swap');

.sgn-root *, .sgn-root *::before, .sgn-root *::after { box-sizing: border-box; margin: 0; padding: 0; }
.sgn-root {
  font-family: 'Outfit', sans-serif;
  background: #07090f;
  color: #f8faff;
  min-height: 100vh;
  display: flex;
  overflow: hidden;
  position: relative;
}

/* Background Effects */
.sgn-bg { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
.sgn-orb1 {
  position: absolute; width: 600px; height: 600px; border-radius: 50%;
  top: -200px; right: -150px; filter: blur(100px); opacity: 0.5;
  background: radial-gradient(circle, rgba(99,102,241,0.2) 0%, rgba(59,130,246,0.12) 40%, transparent 70%);
}
.sgn-orb2 {
  position: absolute; width: 500px; height: 500px; border-radius: 50%;
  bottom: -150px; left: -100px; filter: blur(90px); opacity: 0.4;
  background: radial-gradient(circle, rgba(59,130,246,0.18) 0%, rgba(99,102,241,0.08) 40%, transparent 70%);
}
.sgn-grid {
  position: absolute; inset: 0;
  background-image: radial-gradient(rgba(255,255,255,0.04) 1px, transparent 1px);
  background-size: 28px 28px;
  mask-image: radial-gradient(ellipse 80% 80% at 50% 50%, black 40%, transparent 100%);
}
.sgn-glow {
  position: absolute; top: 50%; right: 25%; transform: translate(50%, -50%);
  width: 800px; height: 800px; border-radius: 50%; filter: blur(120px); opacity: 0.15;
  background: radial-gradient(circle, rgba(99,102,241,0.3) 0%, transparent 70%);
  pointer-events: none; z-index: 0;
}

/* Layout */
.sgn-left {
  position: relative; z-index: 1;
  width: 500px; flex-shrink: 0;
  display: flex; flex-direction: column; justify-content: center;
  padding: 60px 48px;
  background: linear-gradient(160deg, rgba(255,255,255,0.02) 0%, rgba(99,102,241,0.02) 50%, transparent 100%);
  backdrop-filter: blur(20px);
}
.sgn-divider {
  position: absolute; right: 0; top: 15%; bottom: 15%; width: 1px;
  background: linear-gradient(180deg, transparent, rgba(99,102,241,0.3), rgba(59,130,246,0.3), transparent);
  box-shadow: 0 0 12px rgba(99,102,241,0.5);
}
.sgn-right {
  position: relative; z-index: 1;
  flex: 1; display: flex; flex-direction: column; justify-content: center;
  padding: 60px 10%; max-width: 650px; margin: 0 auto;
}

/* Logo */
.sgn-logo-wrap {
  display: flex; align-items: center; gap: 12px; margin-bottom: 56px; cursor: pointer; width: fit-content;
}
.sgn-logo-img { height: 28px; }
.sgn-logo-text {
  font-size: 19px; font-weight: 900; letter-spacing: 4px;
  background: linear-gradient(135deg, #ffffff 40%, #93c5fd 100%);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}

/* Headings */
.sgn-title {
  font-size: 40px; font-weight: 800; letter-spacing: -1.5px; margin-bottom: 12px; color: #f8faff;
}
.sgn-sub { font-size: 16px; color: rgba(248,250,255,0.6); margin-bottom: 40px; line-height: 1.6; }

/* Fields */
.sgn-field { margin-bottom: 22px; }
.sgn-label {
  display: block; font-size: 12.5px; font-weight: 700; letter-spacing: 1px;
  text-transform: uppercase; color: rgba(248,250,255,0.65); margin-bottom: 10px;
}
.sgn-input-wrap { position: relative; display: flex; align-items: center; }
.sgn-input-icon {
  position: absolute; left: 18px; color: rgba(248,250,255,0.4); pointer-events: none; transition: color 0.25s;
}
.sgn-input {
  width: 100%; padding: 16px 20px 16px 48px; border-radius: 16px;
  background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1);
  color: #f8faff; font-size: 15px; font-family: 'Outfit', sans-serif;
  outline: none; transition: all 0.25s cubic-bezier(0.2, 0.8, 0.2, 1);
}
.sgn-input:focus {
  border-color: rgba(99,102,241,0.5);
  background: rgba(99,102,241,0.05);
  box-shadow: 0 0 0 4px rgba(99,102,241,0.12), inset 0 1px 1px rgba(255,255,255,0.05);
}
.sgn-input:focus ~ .sgn-input-icon, .sgn-input:not(:placeholder-shown) ~ .sgn-input-icon {
  color: #a5b4fc;
}
.sgn-input::placeholder { color: rgba(248,250,255,0.3); font-weight: 400; }

.sgn-eye {
  position: absolute; right: 16px; background: none; border: none; cursor: pointer;
  color: rgba(248,250,255,0.4); padding: 4px; transition: color .2s; display: flex;
}
.sgn-eye:hover { color: rgba(248,250,255,0.8); }

/* Password segmented bar */
.sgn-pw-bar { display: flex; gap: 4px; margin-top: 14px; }
.sgn-pw-seg { height: 4px; flex: 1; background: rgba(255,255,255,0.08); border-radius: 4px; overflow: hidden; }
.sgn-pw-seg-fill { height: 100%; width: 100%; transition: background 0.3s; }
.sgn-pw-label { font-size: 12.5px; margin-top: 8px; font-weight: 600; text-align: right; transition: color 0.3s; letter-spacing: 0.5px; }

/* Terms Checkbox */
.sgn-terms { display: flex; align-items: flex-start; gap: 14px; margin-bottom: 32px; cursor: pointer; margin-top: 8px; }
.sgn-checkbox {
  width: 22px; height: 22px; border-radius: 6px; flex-shrink: 0; margin-top: 2px;
  border: 1px solid rgba(255,255,255,0.15); background: rgba(255,255,255,0.05);
  display: flex; align-items: center; justify-content: center;
  transition: all .2s;
}
.sgn-checkbox.on { background: linear-gradient(135deg, #3b82f6, #6366f1); border-color: transparent; box-shadow: 0 2px 10px rgba(99,102,241,0.3); }
.sgn-checkbox.on::after { content: '✓'; color: white; font-size: 13px; font-weight: 800; }
.sgn-terms-text { font-size: 13.5px; color: rgba(248,250,255,0.55); line-height: 1.6; }
.sgn-terms-link { color: #818cf8; transition: color 0.2s; }
.sgn-terms-link:hover { color: #a5b4fc; }

/* Submit */
.sgn-submit {
  width: 100%; padding: 16px; border-radius: 16px; font-size: 15.5px; font-weight: 700;
  font-family: 'Outfit', sans-serif; cursor: pointer; border: none; transition: all .3s cubic-bezier(0.2, 0.8, 0.2, 1);
  background: linear-gradient(135deg, #3b82f6 0%, #6366f1 100%);
  color: white; margin-bottom: 32px;
  box-shadow: 0 8px 24px rgba(99,102,241,0.25), inset 0 1px 0 rgba(255,255,255,0.2);
  display: flex; justify-content: center; align-items: center; gap: 8px;
}
.sgn-submit:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 12px 32px rgba(99,102,241,0.4), inset 0 1px 0 rgba(255,255,255,0.3);
}
.sgn-submit:disabled { opacity: 0.6; cursor: not-allowed; filter: saturate(50%); transform: none; box-shadow: none; }

/* Toggle */
.sgn-toggle { text-align: center; font-size: 14.5px; color: rgba(248,250,255,0.5); }
.sgn-toggle-link { color: #818cf8; font-weight: 600; cursor: pointer; transition: color .2s; }
.sgn-toggle-link:hover { color: #a5b4fc; }

/* Error */
.sgn-error {
  display: flex; align-items: center; gap: 12px; padding: 14px 20px;
  background: linear-gradient(135deg, rgba(244,63,94,0.1), rgba(244,63,94,0.02)); 
  border: 1px solid rgba(244,63,94,0.25); border-radius: 14px; 
  color: #fca5a5; font-size: 14px; font-weight: 500; margin-bottom: 28px;
  box-shadow: 0 4px 16px rgba(244,63,94,0.1);
}

/* Left Panel Elements */
.sgn-feat-list { display: flex; flex-direction: column; gap: 14px; margin-bottom: 40px; }
.sgn-feat-card {
  display: flex; align-items: center; gap: 16px; padding: 18px 24px; border-radius: 18px;
  background: linear-gradient(135deg, rgba(255,255,255,0.06), rgba(255,255,255,0.01));
  border: 1px solid rgba(255,255,255,0.08); backdrop-filter: blur(12px);
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.1), 0 4px 16px rgba(0,0,0,0.2);
  transition: all .25s; cursor: default;
}
.sgn-feat-card:hover {
  transform: translateX(4px); border-color: rgba(99,102,241,0.25);
  background: linear-gradient(135deg, rgba(255,255,255,0.08), rgba(99,102,241,0.04));
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.15), 0 8px 24px rgba(99,102,241,0.15);
}
.sgn-feat-icon {
  width: 36px; height: 36px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
  background: rgba(99,102,241,0.15); color: #a5b4fc; border: 1px solid rgba(99,102,241,0.2);
}
.sgn-feat-name { font-size: 15px; font-weight: 600; color: #f8faff; flex: 1; }
.sgn-feat-tick { color: #86efac; }

/* Compact Trust Section */
.sgn-trust-list { display: flex; flex-direction: column; gap: 16px; }
.sgn-trust-item { display: flex; align-items: center; gap: 12px; color: rgba(248,250,255,0.5); font-size: 13.5px; font-weight: 500; }
.sgn-trust-icon { color: #a5b4fc; }

/* Loader */
@keyframes sgn-spin { to { transform: rotate(360deg); } }
.sgn-spin {
  display: inline-block; width: 18px; height: 18px;
  border: 2px solid rgba(255,255,255,0.25); border-top-color: white;
  border-radius: 50%; animation: sgn-spin .7s linear infinite;
}

@media (max-width: 900px) {
  .sgn-root { flex-direction: column; }
  .sgn-left { width: 100%; border-right: none; border-bottom: 1px solid rgba(255,255,255,0.09); padding: 40px 24px; order: 2; }
  .sgn-right { padding: 40px 24px; order: 1; }
  .sgn-divider { display: none; }
}
`

const fadeUp: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: "easeOut" } }
}
const staggerContainer: Variants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { staggerChildren: 0.08 } }
}

export default function Signup() {
  const navigate = useNavigate()
  const { signup } = useAuth()
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [showPw, setShowPw] = useState(false)
  const [agreed, setAgreed] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const id = 'sgn-css'
    if (!document.getElementById(id)) {
      const el = document.createElement('style'); el.id = id; el.textContent = CSS
      document.head.appendChild(el)
    }
  }, [])

  const pwStrength = (pw: string) => {
    if (!pw) return { level: 0, color: 'rgba(255,255,255,0.3)', label: 'Strength' }
    if (pw.length < 6) return { level: 1, color: '#f43f5e', label: 'Weak' }
    if (pw.length < 8) return { level: 2, color: '#f59e0b', label: 'Fair' }
    if (!/[A-Z]/.test(pw) || !/[0-9]/.test(pw)) return { level: 3, color: '#60a5fa', label: 'Strong' }
    return { level: 4, color: '#10b981', label: 'Very Strong' }
  }
  const strength = pwStrength(form.password)

  const handle = async () => {
    if (!form.name || !form.email || !form.password) return setError('Please fill in all fields.')
    if (form.password.length < 6) return setError('Password must be at least 6 characters.')
    if (!agreed) return setError('Please accept the terms to continue.')
    setLoading(true); setError('')
    try {
      await signup(form.name, form.email, form.password)
      navigate('/dashboard')
    } catch (e: any) {
      if (!e.response) {
        setError('Cannot connect to server. Is the backend running?');
      } else {
        setError(e.response?.data?.error || 'Failed to create account.')
      }
    } finally { setLoading(false) }
  }

  const feats = [
    { icon: <Sparkles size={18} />, name: 'Free Forever Plan' },
    { icon: <FileText size={18} />, name: 'AI Text Detection' },
    { icon: <ImageIcon size={18} />, name: 'AI Image Analysis' },
    { icon: <Video size={18} />, name: 'Deepfake Video Detection' },
    { icon: <Globe size={18} />, name: 'Fake News Verification' },
  ]

  const trust = [
    { icon: <Shield size={16} />, text: 'Secure Authentication' },
    { icon: <Zap size={16} />, text: 'Less than 30 seconds to get started' },
    { icon: <Globe size={16} />, text: 'Trusted by developers, students and researchers' },
  ]

  return (
    <div className="sgn-root">
      {/* BG */}
      <div className="sgn-bg">
        <div className="sgn-orb1" /><div className="sgn-orb2" /><div className="sgn-grid" />
      </div>

      {/* LEFT — PANEL */}
      <div className="sgn-left">
        <div className="sgn-divider" />
        
        <motion.div initial="hidden" animate="visible" variants={staggerContainer} style={{ width: '100%' }}>
          <div className="sgn-feat-list">
            {feats.map((f, i) => (
              <motion.div key={i} className="sgn-feat-card" variants={fadeUp}>
                <div className="sgn-feat-icon">{f.icon}</div>
                <div className="sgn-feat-name">{f.name}</div>
                <Check className="sgn-feat-tick" size={18} strokeWidth={3} />
              </motion.div>
            ))}
          </div>
          
          <div className="sgn-trust-list">
            {trust.map((t, i) => (
              <motion.div key={i} className="sgn-trust-item" variants={fadeUp}>
                <span className="sgn-trust-icon">{t.icon}</span>
                <span>{t.text}</span>
              </motion.div>
            ))}
          </div>
        </motion.div>
      </div>

      {/* RIGHT — FORM */}
      <div className="sgn-right">
        <div className="sgn-glow" />
        
        <motion.div initial="hidden" animate="visible" variants={staggerContainer} style={{ position: 'relative', zIndex: 10 }}>
          <motion.div className="sgn-logo-wrap" variants={fadeUp} onClick={() => navigate('/')}>
            <img src="/logo2.png" alt="Shield" className="sgn-logo-img" />
            <span className="sgn-logo-text">UNVEIL</span>
          </motion.div>

          <motion.div className="sgn-title" variants={fadeUp}>
            Create Your Account
          </motion.div>
          <motion.div className="sgn-sub" variants={fadeUp}>
            Start detecting AI-generated content in seconds. No credit card required.
          </motion.div>

          {error && (
            <motion.div className="sgn-error" initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }}>
              <AlertCircle size={18} /> {error}
            </motion.div>
          )}

          <motion.div className="sgn-field" variants={fadeUp}>
            <label className="sgn-label">Full Name</label>
            <div className="sgn-input-wrap">
              <input className="sgn-input" type="text" placeholder="Ishan Pandey"
                value={form.name} onChange={e => setForm({ ...form, name: e.target.value })}
                onKeyDown={e => e.key === 'Enter' && handle()} />
              <User className="sgn-input-icon" size={18} />
            </div>
          </motion.div>

          <motion.div className="sgn-field" variants={fadeUp}>
            <label className="sgn-label">Email Address</label>
            <div className="sgn-input-wrap">
              <input className="sgn-input" type="email" placeholder="you@example.com"
                value={form.email} onChange={e => setForm({ ...form, email: e.target.value })}
                onKeyDown={e => e.key === 'Enter' && handle()} />
              <Mail className="sgn-input-icon" size={18} />
            </div>
          </motion.div>

          <motion.div className="sgn-field" variants={fadeUp}>
            <label className="sgn-label">Password</label>
            <div className="sgn-input-wrap">
              <input className="sgn-input" type={showPw ? 'text' : 'password'} placeholder="Min. 6 characters"
                value={form.password} onChange={e => setForm({ ...form, password: e.target.value })}
                onKeyDown={e => e.key === 'Enter' && handle()}
                style={{ paddingRight: 48 }} />
              <Lock className="sgn-input-icon" size={18} />
              <button className="sgn-eye" onClick={() => setShowPw(p => !p)}>
                {showPw ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {form.password.length > 0 && (
              <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }}>
                <div className="sgn-pw-bar">
                  {[1, 2, 3, 4].map(level => (
                    <div key={level} className="sgn-pw-seg">
                      <div 
                        className="sgn-pw-seg-fill" 
                        style={{ background: strength.level >= level ? strength.color : 'transparent' }} 
                      />
                    </div>
                  ))}
                </div>
                <div className="sgn-pw-label" style={{ color: strength.color }}>{strength.label}</div>
              </motion.div>
            )}
          </motion.div>

          <motion.div variants={fadeUp}>
            <div className="sgn-terms" onClick={() => setAgreed(a => !a)}>
              <div className={`sgn-checkbox ${agreed ? 'on' : ''}`} />
              <span className="sgn-terms-text">
                I agree to the <span className="sgn-terms-link">Terms of Service</span> and <span className="sgn-terms-link">Privacy Policy</span>
              </span>
            </div>
          </motion.div>

          <motion.div variants={fadeUp}>
            <button className="sgn-submit" disabled={loading} onClick={handle}>
              {loading ? <span className="sgn-spin" /> : 'Create Account'}
            </button>
          </motion.div>

          <motion.div className="sgn-toggle" variants={fadeUp}>
            Already have an account?{' '}
            <span className="sgn-toggle-link" onClick={() => navigate('/login')}>Sign in</span>
          </motion.div>
        </motion.div>
      </div>
    </div>
  )
}