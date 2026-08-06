import { Link } from "react-router-dom";
import ParticleBackground from "../components/ParticleBackground";

export default function LandingPage() {
  return (
    <div className="landing-page">
      {/* Hero Section */}
      <section className="hero" style={{ position: "relative" }}>
        <ParticleBackground />
        <div className="hero-content" style={{ position: "relative", zIndex: 1, display: "flex", flexDirection: "column", alignItems: "center" }}>
          <h1 className="hero-title">T.R.A.C.E.D</h1>
          <h2 className="hero-subtitle">Tamper Recognition And Camera Event Detection.</h2>
          <p className="hero-description" style={{ marginBottom: "40px" }}>
            The next-generation, AI-driven surveillance command center. Securing visual streams with zero-latency edge compute and cryptographic verification.
          </p>
          <Link to="/dashboard" className="cta-button">
            Deploy TRACED Today
          </Link>
        </div>
      </section>
    </div>
  );
}

