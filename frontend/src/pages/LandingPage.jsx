import { useState, useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import ParticleBackground from "../components/ParticleBackground";

const FadeInSection = ({ children, delay = 0 }) => {
  const [isVisible, setVisible] = useState(false);
  const domRef = useRef();

  useEffect(() => {
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          setVisible(true);
        }
      });
    }, { threshold: 0.15 });
    
    const { current } = domRef;
    if (current) observer.observe(current);
    
    return () => {
      if (current) observer.unobserve(current);
    };
  }, []);

  return (
    <div
      className={`fade-in-section ${isVisible ? 'is-visible' : ''}`}
      style={{ transitionDelay: `${delay}ms` }}
      ref={domRef}
    >
      {children}
    </div>
  );
};

const ScrollIndicator = ({ onClick }) => (
  <div className="scroll-indicator" onClick={onClick}>
    <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="6 9 12 15 18 9"></polyline>
    </svg>
  </div>
);

export default function LandingPage() {
  const [scrollProgress, setScrollProgress] = useState(0);

  useEffect(() => {
    const handleScroll = () => {
      const totalScroll = document.documentElement.scrollTop;
      const windowHeight = document.documentElement.scrollHeight - document.documentElement.clientHeight;
      const scroll = `${totalScroll / windowHeight * 100}`;
      setScrollProgress(scroll);
    }
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  return (
    <div className="landing-page">
      {/* Scroll Progress Bar */}
      <div 
        style={{
          position: "fixed",
          top: 0,
          left: 0,
          height: "3px",
          background: "var(--signal-amber, #ff6b00)",
          width: `${scrollProgress}%`,
          zIndex: 9999,
          transition: "width 0.1s ease-out"
        }}
      />

      {/* 1. Hero Section */}
      <section className="hero" style={{ position: "relative" }}>
        <ParticleBackground />
        <div className="hero-content" style={{ position: "relative", zIndex: 1, pointerEvents: "none" }}>
          <h1 className="hero-title">T.R.A.C.E.D</h1>
          <h2 className="hero-subtitle">Tamper Recognition And Camera Event Detection.</h2>
          <p className="hero-description">
            The next-generation, AI-driven surveillance command center. Securing visual streams with zero-latency edge compute and cryptographic verification.
          </p>
        </div>
        <ScrollIndicator onClick={() => window.scrollTo({ top: window.innerHeight, behavior: 'smooth' })} />
      </section>

      {/* 2. Performance Metrics Banner */}
      <section className="metrics-banner">
        <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center', flexWrap: 'wrap', gap: '20px', width: '100%' }}>
          <FadeInSection delay={0}>
            <div className="metric">
              <span className="metric-value">99.9% Accuracy</span>
              <span className="metric-label">Anomaly Detection</span>
            </div>
          </FadeInSection>
          <FadeInSection delay={200}>
            <div className="metric">
              <span className="metric-value">&lt;50ms Latency</span>
              <span className="metric-label">Edge-to-Screen</span>
            </div>
          </FadeInSection>
          <FadeInSection delay={400}>
            <div className="metric">
              <span className="metric-value">Tamper-Proof</span>
              <span className="metric-label">SHA-256 Verified Data</span>
            </div>
          </FadeInSection>
        </div>
        <ScrollIndicator onClick={() => window.scrollTo({ top: window.innerHeight * 2, behavior: 'smooth' })} />
      </section>

      {/* 3. Use Cases */}
      <section className="use-cases">
        <div className="section-content">
          <FadeInSection>
            <h3 className="section-title">Ideal Deployments</h3>
          </FadeInSection>
          <div className="use-case-grid">
            <FadeInSection delay={100}>
              <div className="use-case-card">
                <div className="use-case-icon">🏧</div>
                <h4>Unmanned ATMs & Financial Kiosks</h4>
              </div>
            </FadeInSection>
            <FadeInSection delay={200}>
              <div className="use-case-card">
                <div className="use-case-icon">🏦</div>
                <h4>High-Security Vaults & Data Centers</h4>
              </div>
            </FadeInSection>
            <FadeInSection delay={300}>
              <div className="use-case-card">
                <div className="use-case-icon">🚧</div>
                <h4>Border Surveillance & Perimeter Defense</h4>
              </div>
            </FadeInSection>
            <FadeInSection delay={400}>
              <div className="use-case-card">
                <div className="use-case-icon">🏭</div>
                <h4>Industrial Warehouses & Logistics Hubs</h4>
              </div>
            </FadeInSection>
          </div>
        </div>
        <ScrollIndicator onClick={() => window.scrollTo({ top: window.innerHeight * 3, behavior: 'smooth' })} />
      </section>

      {/* 4. The Processing Pipeline */}
      <section className="pipeline">
        <div className="section-content">
          <FadeInSection>
            <h3 className="section-title">The Processing Pipeline</h3>
          </FadeInSection>
          <div className="pipeline-container">
            <FadeInSection delay={100}>
              <div className="pipeline-step group">
                <div className="step-number">Phase 1</div>
                <h4>Pre-processing</h4>
                <p>Bilinear Downscaling & Temporal Decimation for high-efficiency edge processing. Zero-DCE++ Quadratic Curve Enhancement for extreme low-light visibility.</p>
                <div className="hover-cue">Hover for details <span>→</span></div>
                <div className="pipeline-hover-details">
                  <strong>Technical Breakdown:</strong>
                  <ul>
                    <li>Frame scaling to 640x640</li>
                    <li>Dynamic histogram equalization</li>
                    <li>Noise reduction filters applied</li>
                  </ul>
                </div>
              </div>
            </FadeInSection>
            <div className="pipeline-connector"></div>
            <FadeInSection delay={300}>
              <div className="pipeline-step group">
                <div className="step-number">Phase 2</div>
                <h4>Feature Extraction</h4>
                <p>MOG2 Gaussian Mixture Modeling & Masking for background subtraction. Sobel EDR Edge Extraction & Laplacian Focus Variance to detect lens tampering and blurring.</p>
                <div className="hover-cue">Hover for details <span>→</span></div>
                <div className="pipeline-hover-details">
                  <strong>Technical Breakdown:</strong>
                  <ul>
                    <li>Background subtraction masks</li>
                    <li>Laplacian variance calc (blur)</li>
                    <li>Structural similarity index</li>
                  </ul>
                </div>
              </div>
            </FadeInSection>
            <div className="pipeline-connector"></div>
            <FadeInSection delay={500}>
              <div className="pipeline-step group">
                <div className="step-number">Phase 3</div>
                <h4>Inference</h4>
                <p>Low-Order Moment FSSM Settings Signatures, combined with EMA Reference Tracking & Histogram Similarity. Powered by Softmax CNN Inference for intelligent anomaly classification.</p>
                <div className="hover-cue">Hover for details <span>→</span></div>
                <div className="pipeline-hover-details">
                  <strong>Technical Breakdown:</strong>
                  <ul>
                    <li>Model: MobileNetV3 / ResNet</li>
                    <li>Quantized ONNX execution</li>
                    <li>Temporal coherence checking</li>
                  </ul>
                </div>
              </div>
            </FadeInSection>
            <div className="pipeline-connector"></div>
            <FadeInSection delay={700}>
              <div className="pipeline-step group">
                <div className="step-number">Phase 4</div>
                <h4>Secure Alerting</h4>
                <p>SHA-256 Hash Chaining to guarantee tamper-proof evidence logs, triggering instant SMS/Email Message Alerts to the command center.</p>
                <div className="hover-cue">Hover for details <span>→</span></div>
                <div className="pipeline-hover-details">
                  <strong>Technical Breakdown:</strong>
                  <ul>
                    <li>Frame hashing via SHA-256</li>
                    <li>End-to-end TLS telemetry</li>
                    <li>WebSockets instant push</li>
                  </ul>
                </div>
              </div>
            </FadeInSection>
          </div>
        </div>
        <ScrollIndicator onClick={() => window.scrollTo({ top: window.innerHeight * 4, behavior: 'smooth' })} />
      </section>

      {/* 6. Final Call to Action & Footer */}
      <section className="cta-section">
        <div className="section-content">
          <FadeInSection>
            <h2>Ready to secure your perimeter?</h2>
            <Link to="/dashboard" className="cta-button">Deploy TRACED Today</Link>
          </FadeInSection>
        </div>
      </section>

      <footer className="footer">
        Powered by TRACED Engine
      </footer>
    </div>
  );
}
