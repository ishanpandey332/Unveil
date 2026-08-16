import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { motion, Variants } from 'framer-motion'
import { Eye, EyeOff, Mail, Lock, AlertCircle, FileText, Image as ImageIcon, Video, Globe, Check, Zap, Layers, Cpu } from 'lucide-react'

const CSS = `
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600&display=swap');

.lgn-root *, .lgn-root *::before, .lgn-root *::after { box-sizing: border-box; margin: 0; padding: 0; }
.lgn-root {
  font-family: 'Outfit', sans-serif;
  background: #07090f;
  color: #f8faff;
  min-height: 100vh;
  display: flex;
  overflow: hidden;
  position: relative;
}

/* Background Effects */
.lgn-bg { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
.lgn-orb1 {
  position: absolute; width: 600px; height: 600px; border-radius: 50%;
  top: -200px; left: -150px; filter: blur(100px); opacity: 0.5;
  background: radial-gradient(circle, rgba(59,130,246,0.2) 0%, rgba(99,102,241,0.12) 40%, transparent 70%);
}
.lgn-orb2 {
  position: absolute; width: 500px; height: 500px; border-radius: 50%;
  bottom: -150px; right: -100px; filter: blur(90px); opacity: 0.4;
  background: radial-gradient(circle, rgba(99,102,241,0.18) 0%, rgba(59,130,246,0.08) 40%, transparent 70%);
}
.lgn-grid {
  position: absolute; inset: 0;
  background-image: radial-gradient(rgba(255,255,255,0.04) 1px, transparent 1px);
  background-size: 28px 28px;
  mask-image: radial-gradient(ellipse 80% 80% at 50% 50%, black 40%, transparent 100%);
}
.lgn-glow {
  position: absolute; top: 50%; left: 25%; transform: translate(-50%, -50%);
  width: 800px; height: 800px; border-radius: 50%; filter: blur(120px); opacity: 0.15;
  background: radial-gradient(circle, rgba(59,130,246,0.4) 0%, transparent 70%);
  pointer-events: none; z-index: 0;
}

/* Layout */
.lgn-left {
  position: relative; z-index: 1;
  flex: 1; display: flex; flex-direction: column; justify-content: center;
  padding: 60px 10%; max-width: 600px; margin: 0 auto;
}
.lgn-right {
  position: relative; z-index: 1;
  width: 500px; flex-shrink: 0;
  display: flex; flex-direction: column; justify-content: center;
  padding: 60px 48px;
  background: linear-gradient(160deg, rgba(255,255,255,0.02) 0%, rgba(59,130,246,0.02) 50%, transparent 100%);
  backdrop-filter: blur(20px);
}
.lgn-divider {
  position: absolute; left: 0; top: 15%; bottom: 15%; width: 1px;
  background: linear-gradient(180deg, transparent, rgba(59,130,246,0.3), rgba(99,102,241,0.3), transparent);
  box-shadow: 0 0 12px rgba(59,130,246,0.5);
}

/* Logo */
.lgn-logo-wrap {
  display: flex; align-items: center; gap: 12px; margin-bottom: 64px; cursor: pointer; width: fit-content;
}
.lgn-logo-img { height: 28px; }
.lgn-logo-text {
  font-size: 19px; font-weight: 900; letter-spacing: 4px;
  background: linear-gradient(135deg, #ffffff 40%, #93c5fd 100%);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}

/* Headings */
.lgn-title {
  font-size: 40px; font-weight: 800; letter-spacing: -1.5px; margin-bottom: 12px; color: #f8faff;
}
.lgn-sub { font-size: 16px; color: rgba(248,250,255,0.6); margin-bottom: 40px; line-height: 1.6; }

/* Fields */
.lgn-field { margin-bottom: 24px; }
.lgn-label {
  display: block; font-size: 12.5px; font-weight: 700; letter-spacing: 1px;
  text-transform: uppercase; color: rgba(248,250,255,0.65); margin-bottom: 10px;
}
.lgn-input-wrap { position: relative; display: flex; align-items: center; }
.lgn-input-icon {
  position: absolute; left: 18px; color: rgba(248,250,255,0.4); pointer-events: none; transition: color 0.25s;
}
.lgn-input {
  width: 100%; padding: 16px 20px 16px 48px; border-radius: 16px;
  background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1);
  color: #f8faff; font-size: 15px; font-family: 'Outfit', sans-serif;
  outline: none; transition: all 0.25s cubic-bezier(0.2, 0.8, 0.2, 1);
}
.lgn-input:focus {
  border-color: rgba(99,102,241,0.5);
  background: rgba(59,130,246,0.05);
  box-shadow: 0 0 0 4px rgba(59,130,246,0.12), inset 0 1px 1px rgba(255,255,255,0.05);
}
.lgn-input:focus ~ .lgn-input-icon, .lgn-input:not(:placeholder-shown) ~ .lgn-input-icon {
  color: #93c5fd;
}
.lgn-input::placeholder { color: rgba(248,250,255,0.3); font-weight: 400; }

.lgn-eye {
  position: absolute; right: 16px; background: none; border: none; cursor: pointer;
  color: rgba(248,250,255,0.4); padding: 4px; transition: color .2s; display: flex;
}
.lgn-eye:hover { color: rgba(248,250,255,0.8); }

/* Forgot */
.lgn-forgot {
  display: block; text-align: right; font-size: 13px; font-weight: 500;
  color: rgba(248,250,255,0.5); cursor: pointer; margin-top: -12px;
  margin-bottom: 32px; transition: color .2s; width: fit-content; margin-left: auto;
}
.lgn-forgot:hover { color: #93c5fd; }

/* Submit */
.lgn-submit {
  width: 100%; padding: 16px; border-radius: 16px; font-size: 15.5px; font-weight: 700;
  font-family: 'Outfit', sans-serif; cursor: pointer; border: none; transition: all .3s cubic-bezier(0.2, 0.8, 0.2, 1);
  background: linear-gradient(135deg, #3b82f6 0%, #6366f1 100%);
  color: white; margin-bottom: 32px;
  box-shadow: 0 8px 24px rgba(59,130,246,0.25), inset 0 1px 0 rgba(255,255,255,0.2);
  display: flex; justify-content: center; align-items: center; gap: 8px;
}
.lgn-submit:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 12px 32px rgba(59,130,246,0.4), inset 0 1px 0 rgba(255,255,255,0.3);
}
.lgn-submit:disabled { opacity: 0.6; cursor: not-allowed; filter: saturate(50%); transform: none; box-shadow: none; }

/* Toggle */
.lgn-toggle { text-align: center; font-size: 14.5px; color: rgba(248,250,255,0.5); }
.lgn-toggle-link { color: #818cf8; font-weight: 600; cursor: pointer; transition: color .2s; }
.lgn-toggle-link:hover { color: #a5b4fc; }

/* Error */
.lgn-error {
  display: flex; align-items: center; gap: 12px; padding: 14px 20px;
  background: linear-gradient(135deg, rgba(244,63,94,0.1), rgba(244,63,94,0.02)); 
  border: 1px solid rgba(244,63,94,0.25); border-radius: 14px; 
  color: #fca5a5; font-size: 14px; font-weight: 500; margin-bottom: 28px;
  box-shadow: 0 4px 16px rgba(244,63,94,0.1);
}

/* Right Panel Elements */
.lgn-feat-list { display: flex; flex-direction: column; gap: 14px; margin-bottom: 40px; }
.lgn-feat-card {
  display: flex; align-items: center; gap: 16px; padding: 18px 24px; border-radius: 18px;
  background: linear-gradient(135deg, rgba(255,255,255,0.06), rgba(255,255,255,0.01));
  border: 1px solid rgba(255,255,255,0.08); backdrop-filter: blur(12px);
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.1), 0 4px 16px rgba(0,0,0,0.2);
  transition: all .25s; cursor: default;
}
.lgn-feat-card:hover {
  transform: translateX(4px); border-color: rgba(99,102,241,0.25);
  background: linear-gradient(135deg, rgba(255,255,255,0.08), rgba(59,130,246,0.04));
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.15), 0 8px 24px rgba(59,130,246,0.15);
}
.lgn-feat-icon {
  width: 36px; height: 36px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
  background: rgba(59,130,246,0.15); color: #93c5fd; border: 1px solid rgba(59,130,246,0.2);
}
.lgn-feat-name { font-size: 15px; font-weight: 600; color: #f8faff; flex: 1; }
.lgn-feat-tick { color: #86efac; }

/* Mini Stats */
.lgn-mini-stats { display: flex; gap: 16px; }
.lgn-mini-stat {
  flex: 1; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08);
  border-radius: 16px; padding: 16px; text-align: center;
}
.lgn-stat-val {
  font-size: 24px; font-weight: 800; font-family: 'JetBrains Mono', monospace; margin-bottom: 4px;
  background: linear-gradient(135deg, #fff, #93c5fd); -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.lgn-stat-lbl { font-size: 11px; color: rgba(248,250,255,0.4); text-transform: uppercase; font-weight: 700; letter-spacing: 0.5px; }

/* Loader */
@keyframes lgn-spin { to { transform: rotate(360deg); } }
.lgn-spin {
  display: inline-block; width: 18px; height: 18px;
  border: 2px solid rgba(255,255,255,0.25); border-top-color: white;
  border-radius: 50%; animation: lgn-spin .7s linear infinite;
}

@media (max-width: 900px) {
  .lgn-root { flex-direction: column; }
  .lgn-right { width: 100%; border-left: none; border-top: 1px solid rgba(255,255,255,0.09); padding: 40px 24px; }
  .lgn-left { padding: 40px 24px; }
  .lgn-divider { display: none; }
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

export default function Login() {
  const navigate = useNavigate()
  const { login } = useAuth()
  const [form, setForm] = useState({ email: '', password: '' })
  const [showPw, setShowPw] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const id = 'lgn-css'
    if (!document.getElementById(id)) {
      const el = document.createElement('style'); el.id = id; el.textContent = CSS
      document.head.appendChild(el)
    }
  }, [])

  const handle = async () => {
    if (!form.email || !form.password) return setError('Please fill in all fields.')
    setLoading(true); setError('')
    try {
      await login(form.email, form.password)
      navigate('/dashboard')
    } catch (e: any) {
      if (!e.response) {
        setError('Cannot connect to server. Is the backend running?');
      } else {
        setError(e.response?.data?.error || 'Invalid email or password.')
      }
    } finally { setLoading(false) }
  }

  const feats = [
    { icon: <FileText size={18} />, name: 'AI Text Detection' },
    { icon: <ImageIcon size={18} />, name: 'AI Image Analysis' },
    { icon: <Video size={18} />, name: 'Video Detection' },
    { icon: <Globe size={18} />, name: 'Fake News Verification' },
  ]

  return (
    <div className="lgn-root">
      {/* BG */}
      <div className="lgn-bg">
        <div className="lgn-orb1" /><div className="lgn-orb2" /><div className="lgn-grid" />
      </div>

      {/* LEFT — FORM */}
      <div className="lgn-left">
        <div className="lgn-glow" />

        <motion.div initial="hidden" animate="visible" variants={staggerContainer} style={{ position: 'relative', zIndex: 10 }}>
          <motion.div className="lgn-logo-wrap" variants={fadeUp} onClick={() => navigate('/')}>
            <img src="/logo2.png" alt="Shield" className="lgn-logo-img" />
            <span className="lgn-logo-text">UNVEIL</span>
          </motion.div>

          <motion.div className="lgn-title" variants={fadeUp}>
            Welcome Back
          </motion.div>
          <motion.div className="lgn-sub" variants={fadeUp}>
            Sign in to continue using Unveil.
          </motion.div>

          {error && (
            <motion.div className="lgn-error" initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }}>
              <AlertCircle size={18} /> {error}
            </motion.div>
          )}

          <motion.div className="lgn-field" variants={fadeUp}>
            <label className="lgn-label">Email Address</label>
            <div className="lgn-input-wrap">
              <input className="lgn-input" type="email" placeholder="you@example.com"
                value={form.email} onChange={e => setForm({ ...form, email: e.target.value })}
                onKeyDown={e => e.key === 'Enter' && handle()} />
              <Mail className="lgn-input-icon" size={18} />
            </div>
          </motion.div>

          <motion.div className="lgn-field" variants={fadeUp}>
            <label className="lgn-label">Password</label>
            <div className="lgn-input-wrap">
              <input className="lgn-input" type={showPw ? 'text' : 'password'} placeholder="••••••••"
                value={form.password} onChange={e => setForm({ ...form, password: e.target.value })}
                onKeyDown={e => e.key === 'Enter' && handle()}
                style={{ paddingRight: 48 }} />
              <Lock className="lgn-input-icon" size={18} />
              <button className="lgn-eye" onClick={() => setShowPw(p => !p)}>
                {showPw ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </motion.div>

          <motion.span className="lgn-forgot" variants={fadeUp}>Forgot password?</motion.span>

          <motion.div variants={fadeUp}>
            <button className="lgn-submit" disabled={loading} onClick={handle}>
              {loading ? <span className="lgn-spin" /> : 'Sign In'}
            </button>
          </motion.div>

          <motion.div className="lgn-toggle" variants={fadeUp}>
            Don't have an account?{' '}
            <span className="lgn-toggle-link" onClick={() => navigate('/signup')}>Create one</span>
          </motion.div>
        </motion.div>
      </div>

      {/* RIGHT — PANEL */}
      <div className="lgn-right">
        <div className="lgn-divider" />

        <motion.div initial="hidden" animate="visible" variants={staggerContainer} style={{ width: '100%' }}>
          <div className="lgn-feat-list">
            {feats.map((f, i) => (
              <motion.div key={i} className="lgn-feat-card" variants={fadeUp}>
                <div className="lgn-feat-icon">{f.icon}</div>
                <div className="lgn-feat-name">{f.name}</div>
                <Check className="lgn-feat-tick" size={18} strokeWidth={3} />
              </motion.div>
            ))}
          </div>

          <div className="lgn-mini-stats">
            {[{ v: '<3s', l: 'Avg Scan' }, { v: '4', l: 'Modalities' }, { v: '6+', l: 'AI Models' }].map((s, i) => (
              <motion.div key={i} className="lgn-mini-stat" variants={fadeUp}>
                <div className="lgn-stat-val">{s.v}</div>
                <div className="lgn-stat-lbl">{s.l}</div>
              </motion.div>
            ))}
          </div>
        </motion.div>
      </div>
    </div>
  )
}