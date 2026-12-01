import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Crosshair,
  Database,
  Target,
  TrendingUp,
  Zap,
} from 'lucide-react';
import { BrandMark } from '../components/BrandMark';

const heroImage = 'https://images.pexels.com/photos/38443770/pexels-photo-38443770.jpeg?auto=compress&cs=tinysrgb&h=650&w=940';
const tacticalImage = 'https://images.pexels.com/photos/13907436/pexels-photo-13907436.jpeg?auto=compress&cs=tinysrgb&h=650&w=940';

const features = [
  {
    icon: TrendingUp,
    title: 'Value signals',
    desc: 'Spot market inefficiencies before they close. XGBoost regression compares predicted vs. Transfermarkt value across 1,300+ PL players.',
    to: '/players',
  },
  {
    icon: Crosshair,
    title: 'Match forecasts',
    desc: 'Read the likely outcome of any fixture with win/draw/loss probabilities built on rolling form, shots, possession, and Elo.',
    to: '/matches/predict',
  },
  {
    icon: Target,
    title: 'Player discovery',
    desc: 'Find the next great fit with K-Means style clusters and cosine-similarity lookalikes across the Premier League.',
    to: '/scouting',
  },
  {
    icon: BarChart3,
    title: 'Model explainers',
    desc: 'Every prediction exposes the exact drivers and evaluation metrics — RMSE, R², F1, and baseline lift.',
    to: '/models',
  },
  {
    icon: Database,
    title: 'Multi-season archive',
    desc: 'Eight seasons of Premier League fixtures (2018–2027) unified with FBref, FPL, and Transfermarkt valuations.',
    to: '/matches',
  },
  {
    icon: Zap,
    title: 'Live fixture pipeline',
    desc: 'Upcoming Premier League matchweeks pulled automatically and scored against current team form.',
    to: '/dashboard',
  },
];

const steps = [
  { number: '01', title: 'Connect the data', desc: 'Unify Premier League match logs, per-90 player metrics, and Transfermarkt valuations into one schema.' },
  { number: '02', title: 'Run the models', desc: 'Train XGBoost value & match models alongside K-Means clustering on strict chronological splits.' },
  { number: '03', title: 'Act on the edge', desc: 'Surface undervalued profiles, style lookalikes, and fixture probabilities from one terminal.' },
];

const testimonials = [
  { quote: 'Found three breakout profiles in the first week that our traditional scouting had completely missed.', author: 'James Whitfield', role: 'Head of Recruitment', initials: 'JW', color: '#c3a485' },
  { quote: 'The match forecasts are scarily good. We model every fixture differently now.', author: 'Maria Costa', role: 'Performance Analyst', initials: 'MC', color: '#7a98a1' },
  { quote: 'Finally a tool that explains the number instead of just showing it. That matters to us.', author: 'Alex Tanaka', role: 'Chief Data Officer', initials: 'AT', color: '#827b66' },
];

function useScrollReveal() {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setVisible(true);
          observer.unobserve(entry.target);
        }
      },
      { threshold: 0.12, rootMargin: '0px 0px -40px 0px' }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return { ref, visible };
}

function Reveal({ children, delay = 0, className = '' }: { children: React.ReactNode; delay?: number; className?: string }) {
  const { ref, visible } = useScrollReveal();
  return (
    <div
      ref={ref}
      className={`reveal ${visible ? 'reveal-in' : ''} ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}

export function LandingPage() {
  const [scrolled, setScrolled] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  return (
    <main className="landing-page">
      <nav className={`landing-nav ${scrolled ? 'nav-scrolled' : ''}`}>
        <BrandMark />
        <div className="landing-links">
          <a href="#platform">Platform</a>
          <a href="#features">Features</a>
          <a href="#how">How it works</a>
          <a href="#voices">Voices</a>
        </div>
        <button className="nav-launch" onClick={() => navigate('/dashboard')}>
          Open dashboard <ArrowRight size={15} />
        </button>
      </nav>

      <section className="hero-section" id="platform">
        <div className="hero-copy">
          <div className="eyebrow"><span className="eyebrow-dot" /> Premier League intelligence platform</div>
          <h1>See the game<br /><em>before it happens.</em></h1>
          <p className="hero-lede">
            A sharper edge for the people who see more in the numbers. Discover player value, forecast match outcomes, and find the next breakout before the market does.
          </p>
          <div className="hero-actions">
            <button className="button-primary" onClick={() => navigate('/dashboard')}>
              Explore the platform <ArrowUpRight />
            </button>
            <a className="text-link" href="#features">See features <ArrowRight size={16} /></a>
          </div>
          <div className="hero-proof">
            <div className="proof-avatars"><span>J</span><span>M</span><span>A</span><span>+</span></div>
            <div><strong>Built for curious minds</strong><small>From first scout to final whistle</small></div>
          </div>
        </div>
        <div className="hero-visual">
          <div className="hero-image-wrap"><img src={heroImage} alt="Aerial view of a football stadium at night" /></div>
          <div className="floating-stat stat-top"><span className="stat-icon"><TrendingUp size={16} /></span><div><small>Value model R²</small><strong>0.63 log-R²</strong></div><span className="signal-line" /></div>
          <div className="floating-stat stat-bottom"><div className="mini-ring">5</div><div><small>Tactical clusters</small><strong>K-Means + Cosine</strong></div><ArrowRight size={16} /></div>
          <div className="visual-caption"><span>01 / 03</span><span>Intelligence, in context.</span></div>
        </div>
      </section>

      <section className="signal-strip" id="intelligence">
        <Reveal>
          <Link to="/players" className="strip-inner">
            <span className="strip-number">01</span>
            <span><strong>Explore Players</strong><small>Value signals & player profiles</small></span>
          </Link>
        </Reveal>
        <Reveal delay={100}>
          <Link to="/matches/predict" className="strip-inner">
            <span className="strip-number">02</span>
            <span><strong>Predict a Match</strong><small>Chronological match outcome model</small></span>
          </Link>
        </Reveal>
        <Reveal delay={200}>
          <Link to="/scouting" className="strip-inner">
            <span className="strip-number">03</span>
            <span><strong>Find Similar Players</strong><small>K-Means style clusters & PCA map</small></span>
          </Link>
        </Reveal>
      </section>

      <section className="features-section" id="features">
        <Reveal><span className="eyebrow features-eyebrow"><span className="eyebrow-dot" /> What you get</span></Reveal>
        <Reveal delay={80}><h2 className="section-heading">Six ways to see<br /><em>past the highlights.</em></h2></Reveal>
        <Reveal delay={160}><p className="section-sub">Every tool in the workspace is built to surface the signals that others miss — and explain why they matter.</p></Reveal>
        <div className="features-grid">
          {features.map((f, i) => (
            <Reveal key={f.title} delay={i * 70}>
              <Link to={f.to} className="feature-card" style={{ display: 'block', height: '100%' }}>
                <span className="feature-icon"><f.icon size={20} /></span>
                <h3>{f.title}</h3>
                <p>{f.desc}</p>
              </Link>
            </Reveal>
          ))}
        </div>
      </section>

      <section className="split-section" id="how">
        <Reveal><div className="split-image-wrap"><img src={tacticalImage} alt="Coach analysing tactics on the pitch" /><div className="split-image-badge"><Target size={14} /> Live model</div></div></Reveal>
        <div className="split-copy">
          <Reveal><span className="eyebrow"><span className="eyebrow-dot" /> The method</span></Reveal>
          <Reveal delay={80}><h2 className="section-heading">Models that <em>explain themselves.</em></h2></Reveal>
          <Reveal delay={160}><p className="section-sub">No black boxes. Every prediction comes with a breakdown of the signals that drove it — form, xG, squad context, market movement — so you can trust the number and defend it.</p></Reveal>
          <div className="steps-list">
            {steps.map((s, i) => (
              <Reveal key={s.number} delay={i * 100}>
                <div className="step-row">
                  <span className="step-number">{s.number}</span>
                  <div><strong>{s.title}</strong><p>{s.desc}</p></div>
                </div>
              </Reveal>
            ))}
          </div>
          <Reveal delay={300}><button className="button-primary" onClick={() => navigate('/dashboard')}>Try the workspace <ArrowRight size={16} /></button></Reveal>
        </div>
      </section>

      <section className="stats-bar">
        <Reveal><div className="stat-item"><strong>1,359</strong><small>PL players tracked</small></div></Reveal>
        <Reveal delay={100}><div className="stat-item"><strong>3,420</strong><small>Fixtures modelled</small></div></Reveal>
        <Reveal delay={200}><div className="stat-item"><strong>7,130</strong><small>Market valuations</small></div></Reveal>
        <Reveal delay={300}><div className="stat-item"><strong>3</strong><small>Live ML pipelines</small></div></Reveal>
      </section>

      <section className="voices-section" id="voices">
        <Reveal><span className="eyebrow features-eyebrow"><span className="eyebrow-dot" /> Voices from the pitch</span></Reveal>
        <Reveal delay={80}><h2 className="section-heading">Trusted by people who<br /><em>do this for a living.</em></h2></Reveal>
        <div className="testimonials-grid">
          {testimonials.map((t, i) => (
            <Reveal key={t.author} delay={i * 120}>
              <div className="testimonial-card">
                <p className="testimonial-quote">"{t.quote}"</p>
                <div className="testimonial-author">
                  <span className="testimonial-avatar" style={{ background: t.color }}>{t.initials}</span>
                  <div><strong>{t.author}</strong><small>{t.role}</small></div>
                </div>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      <section className="cta-section">
        <Reveal>
          <div className="cta-inner">
            <span className="eyebrow"><span className="eyebrow-dot" /> Ready when you are</span>
            <h2>Start seeing the game<br /><em>differently.</em></h2>
            <p>Open the workspace and explore the full platform — backed by live FastAPI inference and Premier League data.</p>
            <button className="button-primary cta-button" onClick={() => navigate('/dashboard')}>Open dashboard <ArrowUpRight /></button>
          </div>
        </Reveal>
      </section>

      <footer className="landing-footer">
        <BrandMark />
        <div className="footer-links">
          <Link to="/dashboard">Overview</Link>
          <Link to="/players">Players</Link>
          <Link to="/matches">Matches</Link>
          <Link to="/scouting">Scouting</Link>
        </div>
        <small>Built for the beautiful game. 2026 OffTheBall.</small>
      </footer>
    </main>
  );
}
