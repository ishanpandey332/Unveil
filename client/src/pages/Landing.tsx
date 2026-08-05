import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence, Variants } from 'framer-motion'
import SEO from "../components/SEO"
import { Shield, FileText, Image as ImageIcon, Video, CheckCircle, ArrowRight, Activity, Database, Lock, Globe, Zap, Check, ChevronDown, Plus, Minus, User, Play, LayoutDashboard, ShieldCheck, Search, Users, ShieldAlert, Cpu } from 'lucide-react'

const CSS = `
  @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600&display=swap');

  * { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --bg: #07090f;
    --text: #f8faff;
    --text2: rgba(248,250,255,0.65);
    --text3: rgba(248,250,255,0.35);
    --border: rgba(255,255,255,0.12);
    --border-b: rgba(255,255,255,0.22);
    --glass: rgba(255,255,255,0.08);
    --glass2: rgba(255,255,255,0.15);
  }
  html, body, #root { height: 100%; min-height: 100%; }
  body { font-family: 'Outfit', sans-serif; background: var(--bg); color: var(--text); overflow-x: hidden; }
  ::-webkit-scrollbar { width: 4px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: rgba(59,130,246,0.25); border-radius: 100px; }

  /* background orbs */
  .lp-bg { position: fixed; inset: 0; z-index: 0; pointer-events: none; overflow: hidden; }
  .lp-orb { position: absolute; border-radius: 50%; filter: blur(80px); opacity: 0.55; }
  .lp-o1 { width: 650px; height: 650px; top: -250px; left: -180px;
    background: radial-gradient(circle, rgba(59,130,246,0.18) 0%, rgba(99,102,241,0.1) 40%, transparent 70%); }
  .lp-o2 { width: 450px; height: 450px; bottom: -150px; right: -100px;
    background: radial-gradient(circle, rgba(99,102,241,0.12) 0%, rgba(59,130,246,0.07) 40%, transparent 70%); }
  .lp-o3 { width: 300px; height: 300px; top: 45%; left: 42%;
    background: radial-gradient(circle, rgba(59,130,246,0.06) 0%, transparent 70%); }
  .lp-grid {
    position: absolute; inset: 0;
    background-image: radial-gradient(rgba(255,255,255,0.045) 1px, transparent 1px);
    background-size: 28px 28px;
    mask-image: radial-gradient(ellipse 80% 80% at 50% 50%, black 40%, transparent 100%);
  }

  /* nav */
  .lp-nav {
    position: sticky; top: 0; z-index: 100; padding: 0 40px; height: 72px;
    display: flex; justify-content: space-between; align-items: center;
    background: rgba(7,9,15,0.75); backdrop-filter: blur(24px);
    border-bottom: 1px solid var(--border);
  }
  .lp-nav-links { display: flex; gap: 8px; }
  .lp-nav-link { 
    padding: 8px 16px; border-radius: 100px; font-size: 13.5px; font-weight: 500;
    color: var(--text2); cursor: pointer; transition: all .2s; background: transparent; border: none; font-family: 'Outfit', sans-serif;
  }
  .lp-nav-link:hover { color: var(--text); background: var(--glass); }
  .lp-nav-right { display: flex; align-items: center; gap: 12px; }
  
  /* buttons */
  .lp-btn-ghost {
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    padding: 10px 22px; border-radius: 100px; font-size: 13.5px; font-weight: 600;
    background: var(--glass); border: 1px solid var(--border); color: var(--text2);
    cursor: pointer; transition: all .2s; font-family: 'Outfit', sans-serif;
  }
  .lp-btn-ghost:hover { background: var(--glass2); color: var(--text); border-color: var(--border-b); }
  
  .lp-btn-primary {
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    padding: 10px 24px; border-radius: 100px; font-size: 13.5px; font-weight: 700;
    background: linear-gradient(135deg, #3b82f6, #6366f1); color: white; border: none;
    cursor: pointer; transition: all .22s; font-family: 'Outfit', sans-serif;
    box-shadow: 0 0 22px rgba(59,130,246,0.38), inset 0 1px 0 rgba(255,255,255,0.22);
  }
  .lp-btn-primary:hover { transform: translateY(-1px); box-shadow: 0 0 32px rgba(59,130,246,0.52), inset 0 1px 0 rgba(255,255,255,0.25); }

  /* layout */
  .lp-wrap { position: relative; z-index: 1; max-width: 1200px; margin: 0 auto; padding: 0 24px; }
  
  /* hero */
  .lp-hero { padding: 120px 0 80px; text-align: center; }
  .lp-badge {
    display: inline-flex; align-items: center; gap: 8px; padding: 6px 18px; border-radius: 100px;
    background: linear-gradient(135deg, rgba(59,130,246,0.12), rgba(99,102,241,0.12));
    border: 1px solid rgba(59,130,246,0.22);
    font-size: 11px; font-weight: 700; letter-spacing: 1.5px; color: #93c5fd; text-transform: uppercase;
    margin-bottom: 32px;
  }
  .lp-h1 { font-size: clamp(48px, 6vw, 84px); font-weight: 900; letter-spacing: -2px; line-height: 1.05; margin-bottom: 24px; }
  .lp-h1 span { background: linear-gradient(90deg, #60a5fa, #818cf8, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .lp-sub { font-size: 18px; color: var(--text2); line-height: 1.7; max-width: 600px; margin: 0 auto 40px; }
  .lp-hero-btns { display: flex; gap: 16px; justify-content: center; margin-bottom: 40px; }
  
  .lp-trust-row { display: flex; gap: 24px; justify-content: center; flex-wrap: wrap; }
  .lp-trust-item { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; color: var(--text3); }
  .lp-trust-item svg { color: #818cf8; width: 16px; height: 16px; }

  /* section defaults */
  .lp-section { padding: 100px 0; }
  .lp-section-header { text-align: center; margin-bottom: 60px; }
  .lp-section-tag { font-size: 11px; font-weight: 700; letter-spacing: 2px; color: #93c5fd; text-transform: uppercase; margin-bottom: 16px; display: block; }
  .lp-section-title { font-size: clamp(32px, 4vw, 48px); font-weight: 800; letter-spacing: -1px; margin-bottom: 16px; }
  .lp-section-title span { background: linear-gradient(90deg, #60a5fa, #818cf8); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .lp-section-sub { font-size: 16px; color: var(--text2); max-width: 600px; margin: 0 auto; line-height: 1.7; }

  /* cards */
  .lp-card {
    background: linear-gradient(135deg, rgba(255,255,255,0.07), rgba(59,130,246,0.03), rgba(255,255,255,0.02));
    border: 1px solid var(--border); border-radius: 24px; padding: 32px;
    backdrop-filter: blur(36px) saturate(130%); position: relative; overflow: hidden;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12), 0 8px 32px rgba(0, 0, 0, 0.35);
  }
  .lp-card::before {
    content: ''; position: absolute; top: 0; left: 10%; right: 10%; height: 1.5px;
    background: linear-gradient(90deg, transparent, rgba(255,255,255,0.25), transparent);
    z-index: 1;
  }
  .lp-card::after {
    content: ''; position: absolute; bottom: 0; left: 15%; right: 15%; height: 1px;
    background: linear-gradient(90deg, transparent, rgba(59,130,246,0.18), transparent);
    z-index: 1;
  }

  /* stats grid */
  .lp-stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 60px; max-width: 1000px; margin-left: auto; margin-right: auto; }
  .lp-stat-box { display: flex; flex-direction: column; gap: 8px; text-align: center; padding: 32px 24px; border-radius: 20px; }
  .lp-stat-val { font-size: 40px; font-weight: 800; font-family: 'JetBrains Mono', monospace; background: linear-gradient(135deg, #fff, #93c5fd); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .lp-stat-lbl { font-size: 13px; color: var(--text3); font-weight: 600; text-transform: uppercase; letter-spacing: 1px; }

  /* features grid */
  .lp-feat-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 24px; }
  .lp-feat-icon {
    width: 48px; height: 48px; border-radius: 14px;
    display: flex; align-items: center; justify-content: center; margin-bottom: 24px;
    background: linear-gradient(135deg, rgba(59,130,246,0.15), rgba(99,102,241,0.12));
    border: 1px solid rgba(59,130,246,0.2); color: #818cf8;
  }
  .lp-feat-title { font-size: 20px; font-weight: 700; margin-bottom: 12px; }
  .lp-feat-desc { font-size: 15px; color: var(--text2); line-height: 1.7; }
  
  /* timeline */
  .lp-timeline { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; position: relative; }
  .lp-timeline::before {
    content: ''; position: absolute; top: 48px; left: 10%; right: 10%; height: 2px;
    background: linear-gradient(90deg, transparent, rgba(59,130,246,0.3), transparent);
    z-index: 0;
  }
  .lp-step-card { padding: 32px 24px; text-align: center; height: 100%; display: flex; flex-direction: column; align-items: center; }
  .lp-step-num {
    width: 32px; height: 32px; border-radius: 50%;
    background: #07090f; border: 2px solid #3b82f6; color: #93c5fd;
    display: flex; align-items: center; justify-content: center;
    font-size: 13px; font-weight: 800; font-family: 'JetBrains Mono', monospace;
    margin: 0 auto 24px; position: relative; z-index: 1;
    box-shadow: 0 0 16px rgba(59,130,246,0.3);
  }
  .lp-step-icon { color: #818cf8; margin-bottom: 16px; width: 32px; height: 32px; }
  
  /* browser mockup */
  .lp-browser {
    border-radius: 20px; overflow: hidden; background: rgba(0,0,0,0.3); border: 1px solid var(--border);
    box-shadow: 0 24px 64px rgba(0,0,0,0.5); margin-top: 40px;
    backdrop-filter: blur(12px);
  }
  .lp-browser-top {
    height: 40px; background: rgba(255,255,255,0.05); border-bottom: 1px solid var(--border);
    display: flex; align-items: center; padding: 0 16px; gap: 8px;
  }
  .lp-browser-dot { width: 12px; height: 12px; border-radius: 50%; }
  .lp-browser-dot.r { background: #f87171; }
  .lp-browser-dot.y { background: #facc15; }
  .lp-browser-dot.g { background: #4ade80; }
  .lp-browser-body { padding: 32px; display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
  
  .lp-demo-textarea {
    width: 100%; background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1); border-radius: 12px;
    padding: 16px 20px; color: var(--text); font-size: 14px; font-family: 'Outfit', sans-serif;
    min-height: 240px; outline: none; line-height: 1.7; resize: none;
  }
  .lp-demo-result {
    background: linear-gradient(135deg, rgba(255,255,255,0.07), rgba(244,63,94,0.03)); 
    border: 1px solid rgba(255,255,255,0.12); border-radius: 16px; padding: 24px;
    box-shadow: inset 0 1.5px 0 0 rgba(255,255,255,0.22), 0 8px 24px rgba(0,0,0,0.3), 0 0 20px rgba(244,63,94,0.08);
  }

  /* comparison */
  .lp-comp-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
  .lp-comp-bad { border-color: rgba(244,63,94,0.2); }
  .lp-comp-good { border-color: rgba(34,197,94,0.2); background: linear-gradient(135deg, rgba(255,255,255,0.07), rgba(34,197,94,0.03), rgba(255,255,255,0.02)); }
  .lp-comp-item { display: flex; gap: 12px; margin-top: 16px; font-size: 14px; color: var(--text2); align-items: flex-start; }
  .lp-comp-item svg { flex-shrink: 0; margin-top: 2px; }

  /* trust section */
  .lp-avatars { display: flex; justify-content: center; margin-bottom: 24px; }
  .lp-avatar {
    width: 56px; height: 56px; border-radius: 50%; border: 3px solid #07090f;
    margin-left: -16px; background: linear-gradient(135deg, #3b82f6, #6366f1);
    display: flex; align-items: center; justify-content: center; font-size: 20px; color: white;
    box-shadow: 0 4px 12px rgba(0,0,0,0.3);
  }
  .lp-avatar:first-child { margin-left: 0; }
  .lp-trust-grid { display: flex; justify-content: center; flex-wrap: wrap; gap: 12px; margin-top: 32px; }
  .lp-trust-badge { padding: 8px 20px; border-radius: 100px; background: rgba(255,255,255,0.04); border: 1px solid var(--border); font-size: 14px; font-weight: 500; color: var(--text2); }

  /* pricing preview */
  .lp-pricing-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; align-items: center; }
  .lp-price-card { padding: 40px 32px; }
  .lp-price-rec { transform: scale(1.05); border-color: rgba(99,102,241,0.5); box-shadow: inset 0 1px 0 rgba(255,255,255,0.2), 0 24px 64px rgba(99,102,241,0.15); background: linear-gradient(135deg, rgba(255,255,255,0.08), rgba(99,102,241,0.05), rgba(255,255,255,0.03)); z-index: 2; }
  .lp-price-tag { position: absolute; top: 0; left: 50%; transform: translate(-50%, -50%); background: linear-gradient(135deg, #3b82f6, #6366f1); padding: 4px 16px; border-radius: 100px; font-size: 11px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; }

  /* faq */
  .lp-faq-item {
    background: rgba(255,255,255,0.03); border: 1px solid var(--border);
    border-radius: 16px; margin-bottom: 12px; overflow: hidden;
  }
  .lp-faq-q { padding: 20px 24px; font-size: 16px; font-weight: 600; cursor: pointer; display: flex; justify-content: space-between; align-items: center; }
  .lp-faq-a { padding: 0 24px 24px; font-size: 15px; color: var(--text2); line-height: 1.7; }

  /* final cta */
  .lp-final {
    background: linear-gradient(145deg, rgba(59,130,246,0.12), rgba(99,102,241,0.08), rgba(255,255,255,0.03));
    border: 1px solid rgba(59,130,246,0.2); border-radius: 32px; padding: 80px 40px; text-align: center;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.1), 0 0 80px rgba(59,130,246,0.08); position: relative; overflow: hidden;
  }

  /* footer */
  .lp-footer { border-top: 1px solid var(--border); padding: 80px 40px 40px; margin-top: 40px; background: rgba(0,0,0,0.2); }
  .lp-footer-grid { display: grid; grid-template-columns: 2fr 1fr 1fr 1fr; gap: 40px; max-width: 1200px; margin: 0 auto; }
  .lp-footer-title { font-size: 13px; font-weight: 700; color: var(--text); text-transform: uppercase; letter-spacing: 1px; margin-bottom: 24px; }
  .lp-footer-link { display: block; font-size: 14px; color: var(--text3); margin-bottom: 14px; cursor: pointer; transition: color .2s; }
  .lp-footer-link:hover { color: var(--text2); }
  .lp-footer-bot { display: flex; justify-content: space-between; align-items: center; border-top: 1px solid var(--border); padding-top: 32px; margin-top: 60px; font-size: 13px; color: var(--text3); max-width: 1200px; margin-left: auto; margin-right: auto; }

  @media(max-width: 768px) {
    .lp-stats-grid { grid-template-columns: repeat(2, 1fr); }
    .lp-feat-grid, .lp-timeline, .lp-browser-body, .lp-comp-grid, .lp-pricing-grid, .lp-footer-grid { grid-template-columns: 1fr; }
    .lp-timeline::before { display: none; }
    .lp-nav { padding: 0 20px; }
    .lp-nav-links { display: none; }
    .lp-h1 { font-size: 42px; }
    .lp-price-rec { transform: scale(1); }
  }
`

const fadeUp: Variants = {
  hidden: { opacity: 0, y: 30 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.6, ease: "easeOut" } }
}
const staggerContainer: Variants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { staggerChildren: 0.1 } }
}

export default function Landing() {
  const navigate = useNavigate()
  const [openFaq, setOpenFaq] = useState<number | null>(null)

  useEffect(() => {
    const id = 'lp-styles'
    if (!document.getElementById(id)) {
      const el = document.createElement('style'); el.id = id; el.textContent = CSS
      document.head.appendChild(el)
    }
  }, [])

  return (
    <>
      <SEO title="Unveil | AI Content Detector" description="Detect AI-generated text, images, videos, and fake news with Unveil." />
      
      <div className="lp-bg">
        <div className="lp-orb lp-o1" /><div className="lp-orb lp-o2" /><div className="lp-orb lp-o3" />
        <div className="lp-grid" />
      </div>

      <nav className="lp-nav">
        <div style={{ display: 'flex', alignItems: 'center', cursor: 'pointer' }} onClick={() => navigate('/')}>
          <img src="/logo.png" alt="Unveil" style={{ height: "48px" }} />
        </div>
        <div className="lp-nav-links">
          {['Features', 'How it Works', 'Pricing', 'FAQ'].map(l => (
            <button key={l} className="lp-nav-link" onClick={() => {
              if (l === 'Pricing') navigate('/pricing')
              else document.getElementById(l.toLowerCase().replace(/ /g, '-'))?.scrollIntoView({ behavior: 'smooth' })
            }}>{l}</button>
          ))}
        </div>
        <div className="lp-nav-right">
          <button className="lp-btn-ghost" onClick={() => navigate('/login')}>Login</button>
          <button className="lp-btn-primary" onClick={() => navigate('/signup')}>Get Started</button>
        </div>
      </nav>

      <div className="lp-wrap">
        
        {/* HERO */}
        <motion.section className="lp-hero" initial="hidden" animate="visible" variants={staggerContainer}>
          <motion.div variants={fadeUp}>
            <div className="lp-badge">
              <ShieldCheck size={14} /> Advanced AI Content Detection
            </div>
          </motion.div>
          <motion.h1 className="lp-h1" variants={fadeUp}>
            Reveal the Truth Behind <br/><span>Digital Content</span>
          </motion.h1>
          <motion.p className="lp-sub" variants={fadeUp}>
            The premium AI-powered detection platform for identifying synthetic text, fake images, deepfake videos, and misinformation.
          </motion.p>
          <motion.div className="lp-hero-btns" variants={fadeUp}>
            <button className="lp-btn-primary" style={{ padding: '14px 32px', fontSize: '15px' }} onClick={() => navigate('/signup')}>Start Detecting Free <ArrowRight size={16}/></button>
            <button className="lp-btn-ghost" style={{ padding: '14px 32px', fontSize: '15px' }} onClick={() => navigate('/login')}>Sign In</button>
          </motion.div>
          <motion.div className="lp-trust-row" variants={fadeUp}>
            {[ 'Free Forever', 'No Credit Card Required', 'Multi-Modal Detection', 'Enterprise Security'].map((item, i) => (
              <div key={i} className="lp-trust-item"><CheckCircle /> {item}</div>
            ))}
          </motion.div>
        </motion.section>

        {/* STATS */}
        <motion.div className="lp-stats-grid" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          {[
            { v: '4-in-1', l: 'Detection Types' },
            { v: '6+', l: 'AI Models Used' },
            { v: '<3s', l: 'Avg Analysis Time' },
            { v: '99%', l: 'Accuracy Rate' }
          ].map((s, i) => (
            <motion.div key={i} className="lp-card lp-stat-box" variants={fadeUp} whileHover={{ y: -4 }}>
              <div className="lp-stat-val">{s.v}</div>
              <div className="lp-stat-lbl">{s.l}</div>
            </motion.div>
          ))}
        </motion.div>

        {/* FEATURES / SUPPORTED DETECTION */}
        <motion.section id="features" className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <div className="lp-section-header">
            <motion.span className="lp-section-tag" variants={fadeUp}>Platform Capabilities</motion.span>
            <motion.h2 className="lp-section-title" variants={fadeUp}>One platform for <span>all AI content</span></motion.h2>
            <motion.p className="lp-section-sub" variants={fadeUp}>From text to video, Unveil has every type of AI-generated content covered with specialized, state-of-the-art detection models.</motion.p>
          </div>
          <div className="lp-feat-grid">
            {[
              { icon: <FileText />, title: 'Deep Text Analysis', desc: 'Detect GPT-4, Claude, Gemini and other LLMs with phrase-level highlighting and robust stylometric analysis.', tag: 'Groq LLaMA 3.3 70B' },
              { icon: <ImageIcon />, title: 'Image Forensics', desc: 'Spot Midjourney, DALL-E, and Stable Diffusion fakes using frequency domain analysis and artifact detection.', tag: 'Sightengine Vision' },
              { icon: <Video />, title: 'Frame-by-Frame Video', desc: 'Analyze videos for deepfakes, face-swaps, and lip-sync anomalies in real-time. Supports direct URLs.', tag: 'AI Vision Pipeline' },
              { icon: <Globe />, title: 'Fake News Verification', desc: 'Cross-reference claims against global fact-checking databases to combat misinformation instantly.', tag: 'Google Fact Check' },
            ].map((f, i) => (
              <motion.div key={i} className="lp-card" variants={fadeUp} whileHover={{ y: -6 }}>
                <div className="lp-feat-icon">{f.icon}</div>
                <h3 className="lp-feat-title">{f.title}</h3>
                <p className="lp-feat-desc">{f.desc}</p>
                <div style={{ marginTop: '20px', display: 'inline-block', fontSize: '11px', fontWeight: 700, padding: '4px 12px', background: 'rgba(59,130,246,0.1)', color: '#93c5fd', borderRadius: '100px', border: '1px solid rgba(59,130,246,0.2)' }}>
                  {f.tag}
                </div>
              </motion.div>
            ))}
          </div>
        </motion.section>

        {/* HOW IT WORKS */}
        <motion.section id="how-it-works" className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <div className="lp-section-header">
            <motion.span className="lp-section-tag" variants={fadeUp}>Workflow</motion.span>
            <motion.h2 className="lp-section-title" variants={fadeUp}>Three steps to <span>truth</span></motion.h2>
          </div>
          <div className="lp-timeline">
            {[
              { icon: <Zap />, title: 'Upload Content', desc: 'Paste text, upload media files, or enter a claim. We support all major formats instantly.' },
              { icon: <Cpu />, title: 'AI Analysis', desc: 'Our proprietary multi-model pipeline analyzes artifacts, statistical patterns, and signatures.' },
              { icon: <CheckCircle />, title: 'Actionable Results', desc: 'Get clear confidence scores, detailed breakdowns, and save results securely to your history.' },
            ].map((s, i) => (
              <motion.div key={i} className="lp-card lp-step-card" variants={fadeUp} whileHover={{ y: -4 }}>
                <div className="lp-step-num">0{i+1}</div>
                <div className="lp-step-icon">{s.icon}</div>
                <h3 className="lp-feat-title">{s.title}</h3>
                <p className="lp-feat-desc">{s.desc}</p>
              </motion.div>
            ))}
          </div>
        </motion.section>

        {/* LIVE DEMO */}
        <motion.section className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <div className="lp-section-header">
            <motion.span className="lp-section-tag" variants={fadeUp}>Live Preview</motion.span>
            <motion.h2 className="lp-section-title" variants={fadeUp}>See it in <span>action</span></motion.h2>
          </div>
          <motion.div className="lp-browser" variants={fadeUp}>
            <div className="lp-browser-top">
              <div className="lp-browser-dot r" /><div className="lp-browser-dot y" /><div className="lp-browser-dot g" />
              <div style={{ margin: '0 auto', fontSize: '12px', color: 'var(--text3)', fontFamily: 'JetBrains Mono', background: 'rgba(0,0,0,0.5)', padding: '4px 16px', borderRadius: '100px' }}>app.unveil.com/detect</div>
            </div>
            <div className="lp-browser-body">
              <div>
                <textarea className="lp-demo-textarea" readOnly value="The integration of artificial intelligence into modern healthcare systems represents a paradigm shift in diagnostic methodologies. Machine learning algorithms demonstrate exceptional capability in pattern recognition across medical imaging datasets, often identifying anomalies imperceptible to human specialists..." />
                <button className="lp-btn-primary" style={{ width: '100%', marginTop: '16px' }}><Search size={16}/> Analyze Text</button>
              </div>
              <div className="lp-demo-result">
                <div style={{ textAlign: 'center', marginBottom: '24px' }}>
                  <div style={{ fontSize: '48px', marginBottom: '12px' }}>🤖</div>
                  <h3 style={{ fontSize: '24px', fontWeight: 900, color: '#fca5a5', marginBottom: '4px' }}>AI Generated</h3>
                  <div style={{ fontSize: '14px', color: 'var(--text3)' }}>Confidence: 94%</div>
                </div>
                <div style={{ background: 'rgba(0,0,0,0.2)', border: '1px solid var(--border)', borderRadius: '14px', padding: '16px' }}>
                  <div style={{ fontSize: '12px', color: 'var(--text3)', marginBottom: '8px' }}>AI Score</div>
                  <div style={{ fontSize: '24px', fontWeight: 800, color: '#fca5a5', fontFamily: 'JetBrains Mono', marginBottom: '8px' }}>94%</div>
                  <div style={{ height: '6px', background: 'rgba(255,255,255,0.06)', borderRadius: '100px' }}>
                    <div style={{ width: '94%', height: '100%', background: 'linear-gradient(90deg,#f43f5e,#ef4444)', borderRadius: '100px' }} />
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </motion.section>

        {/* WHY CHOOSE UNVEIL */}
        <motion.section className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <div className="lp-section-header">
            <motion.span className="lp-section-tag" variants={fadeUp}>Comparison</motion.span>
            <motion.h2 className="lp-section-title" variants={fadeUp}>Why Choose <span>Unveil</span></motion.h2>
          </div>
          <div className="lp-comp-grid">
            <motion.div className="lp-card lp-comp-bad" variants={fadeUp}>
              <h3 className="lp-feat-title" style={{ color: '#fca5a5' }}>Generic Detectors</h3>
              {[
                'Only supports basic text detection',
                'High false positive rate on human writing',
                'No source citations or explanations',
                'Slow processing times',
                'Basic UI with poor user experience'
              ].map((item, i) => <div key={i} className="lp-comp-item"><Minus color="#fca5a5" /> {item}</div>)}
            </motion.div>
            <motion.div className="lp-card lp-comp-good" variants={fadeUp}>
              <h3 className="lp-feat-title" style={{ color: '#86efac' }}>Unveil Platform</h3>
              {[
                'Multi-modal: Text, Image, Video, and News',
                'State-of-the-art accuracy with ensemble models',
                'Detailed methodological breakdowns and scoring',
                'Lightning fast results (<3 seconds)',
                'Premium enterprise-grade interface'
              ].map((item, i) => <div key={i} className="lp-comp-item"><Check color="#86efac" /> {item}</div>)}
            </motion.div>
          </div>
        </motion.section>

        {/* TRUST SECTION */}
        <motion.section className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <motion.div className="lp-avatars" variants={fadeUp}>
            {['S','D','R','J','P'].map((l,i) => <div key={i} className="lp-avatar">{l}</div>)}
          </motion.div>
          <motion.div className="lp-section-header" style={{ marginBottom: '32px' }} variants={fadeUp}>
            <h2 className="lp-section-title" style={{ fontSize: '32px' }}>Trusted by professionals everywhere</h2>
          </motion.div>
          <motion.div className="lp-trust-grid" variants={fadeUp}>
            {['Developers', 'Students', 'Researchers', 'Journalists', 'Security Professionals', 'Educators'].map((t, i) => (
              <div key={i} className="lp-trust-badge">{t}</div>
            ))}
          </motion.div>
        </motion.section>

        {/* PRICING */}
        <motion.section id="pricing" className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <div className="lp-section-header">
            <motion.span className="lp-section-tag" variants={fadeUp}>Pricing</motion.span>
            <motion.h2 className="lp-section-title" variants={fadeUp}>Simple, transparent <span>pricing</span></motion.h2>
          </div>
          <div className="lp-pricing-grid">
            <motion.div className="lp-card lp-price-card" variants={fadeUp}>
              <h3 className="lp-feat-title">Free</h3>
              <div className="lp-stat-val" style={{ fontSize: '32px', marginBottom: '16px' }}>$0<span style={{ fontSize: '14px', color: 'var(--text3)'}}>/mo</span></div>
              <p className="lp-feat-desc" style={{ marginBottom: '24px' }}>Perfect for individuals needing occasional detection.</p>
              <button className="lp-btn-ghost" style={{ width: '100%' }} onClick={() => navigate('/signup')}>Get Started</button>
            </motion.div>
            <motion.div className="lp-card lp-price-card lp-price-rec" variants={fadeUp}>
              <div className="lp-price-tag">Recommended</div>
              <h3 className="lp-feat-title">Pro</h3>
              <div className="lp-stat-val" style={{ fontSize: '32px', marginBottom: '16px' }}>$19<span style={{ fontSize: '14px', color: 'var(--text3)'}}>/mo</span></div>
              <p className="lp-feat-desc" style={{ marginBottom: '24px' }}>For professionals requiring high volume analysis.</p>
              <button className="lp-btn-primary" style={{ width: '100%' }} onClick={() => navigate('/signup')}>Start Free Trial</button>
            </motion.div>
            <motion.div className="lp-card lp-price-card" variants={fadeUp}>
              <h3 className="lp-feat-title">Enterprise</h3>
              <div className="lp-stat-val" style={{ fontSize: '32px', marginBottom: '16px' }}>Custom</div>
              <p className="lp-feat-desc" style={{ marginBottom: '24px' }}>For teams needing API access and custom limits.</p>
              <button className="lp-btn-ghost" style={{ width: '100%' }} onClick={() => navigate('/pricing')}>Contact Sales</button>
            </motion.div>
          </div>
        </motion.section>

        {/* FAQ */}
        <motion.section id="faq" className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <div className="lp-section-header">
            <motion.span className="lp-section-tag" variants={fadeUp}>FAQ</motion.span>
            <motion.h2 className="lp-section-title" variants={fadeUp}>Frequently asked <span>questions</span></motion.h2>
          </div>
          <div style={{ maxWidth: '700px', margin: '0 auto' }}>
            {[
              { q: 'How accurate is Unveil?', a: 'Unveil utilizes state-of-the-art ensemble models, achieving over 99% accuracy in text detection and industry-leading performance in visual forensics.' },
              { q: 'Can it detect deepfake videos?', a: 'Yes. Our video detection pipeline analyzes footage frame-by-frame using computer vision to detect face-swapping, lip-sync anomalies, and generative artifacts.' },
              { q: 'Do you offer an API?', a: 'Yes, API access is available on our Enterprise plans for seamless integration into your existing workflows and applications.' },
              { q: 'Is there a free tier?', a: 'Absolutely. You can start using Unveil for free without a credit card to perform basic text and image detections.' },
            ].map((faq, i) => (
              <motion.div key={i} className="lp-faq-item" variants={fadeUp}>
                <div className="lp-faq-q" onClick={() => setOpenFaq(openFaq === i ? null : i)}>
                  {faq.q}
                  <ChevronDown size={18} style={{ transform: openFaq === i ? 'rotate(180deg)' : 'none', transition: 'transform .2s' }} />
                </div>
                <AnimatePresence>
                  {openFaq === i && (
                    <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.2 }}>
                      <div className="lp-faq-a">{faq.a}</div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.div>
            ))}
          </div>
        </motion.section>

        {/* FINAL CTA */}
        <motion.section className="lp-section" initial="hidden" whileInView="visible" viewport={{ once: true, margin: "-100px" }} variants={staggerContainer}>
          <motion.div className="lp-final" variants={fadeUp}>
            <h2 className="lp-section-title" style={{ marginBottom: '24px' }}>Ready to <span>Reveal the Truth?</span></h2>
            <p className="lp-section-sub" style={{ marginBottom: '40px' }}>Join thousands of professionals securing their digital environments with Unveil's advanced detection platform.</p>
            <div className="lp-hero-btns">
              <button className="lp-btn-primary" style={{ padding: '14px 32px', fontSize: '15px' }} onClick={() => navigate('/signup')}>Start Detecting Free</button>
              <button className="lp-btn-ghost" style={{ padding: '14px 32px', fontSize: '15px' }} onClick={() => navigate('/pricing')}>View Pricing</button>
            </div>
          </motion.div>
        </motion.section>

      </div>

      {/* FOOTER */}
      <footer className="lp-footer">
        <div className="lp-footer-grid">
          <div>
            <img src="/logo.png" alt="Unveil" style={{ height: '32px', marginBottom: '20px' }} />
            <p style={{ color: 'var(--text2)', fontSize: '14px', lineHeight: 1.7, maxWidth: '300px' }}>
              The premium AI-powered detection platform for identifying synthetic text, fake images, deepfake videos, and misinformation.
            </p>
          </div>
          <div>
            <div className="lp-footer-title">Product</div>
            {['Features', 'Pricing', 'API Docs', 'Changelog'].map(l => <a key={l} className="lp-footer-link">{l}</a>)}
          </div>
          <div>
            <div className="lp-footer-title">Company</div>
            {['About Us', 'Careers', 'Blog', 'Contact'].map(l => <a key={l} className="lp-footer-link">{l}</a>)}
          </div>
          <div>
            <div className="lp-footer-title">Legal</div>
            {['Privacy Policy', 'Terms of Service', 'Security'].map(l => <a key={l} className="lp-footer-link">{l}</a>)}
          </div>
        </div>
        <div className="lp-footer-bot">
          <div>© 2026 Unveil Inc. All rights reserved.</div>
          <div style={{ display: 'flex', gap: '16px' }}>
            {['Twitter', 'GitHub', 'LinkedIn'].map(s => <span key={s} style={{ cursor: 'pointer', transition: 'color .2s' }} className="lp-footer-link">{s}</span>)}
          </div>
        </div>
      </footer>
    </>
  )
}