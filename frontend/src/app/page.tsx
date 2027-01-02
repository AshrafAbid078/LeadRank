import Brand from "@/components/brand";
import DemoStart from "@/components/demo-start";
import SystemStatus from "@/components/system-status";
import Link from "next/link";

const steps = [
  ["Rank the list", "Upload a CSV of anonymous leads and see who comes first."],
  [
    "Understand a score",
    "See which inputs moved the estimated subscription chance.",
  ],
  [
    "Compare two plans",
    "Find out whether budget or available call slots limit reach.",
  ],
];

export default function Home() {
  return (
    <div className="public-home">
      <a className="skip-link" href="#home-content">
        Skip to content
      </a>
      <div className="marketing">
        <header className="market-nav marketing-width">
          <Brand />
          <nav aria-label="Account">
            <a href="#workflow">How it works</a>
            <Link href="/sign-in" className="secondary">
              Sign in
            </Link>
          </nav>
        </header>
        <main id="home-content" tabIndex={-1} className="hero marketing-width">
          <div>
            <p className="eyebrow">Bank campaign planning</p>
            <h1>
              Who should we <em>call first?</em>
            </h1>
            <p className="hero-lede">
              Rank a contact list, understand each score and plan the calls your
              team can afford.
            </p>
            <div className="actions">
              <DemoStart />
              <a href="#workflow" className="secondary">
                See how it works
              </a>
            </div>
            <p className="hero-footnote">
              Explore a synthetic campaign without creating an account.
            </p>
          </div>
          <figure
            className="product-frame"
            aria-label="Illustration of a scored sample campaign"
          >
            <div className="product-window">
              <div className="product-chrome">
                <span className="window-dots" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </span>
                Workspace / Sample campaign
              </div>
              <div className="product-inner">
                <div className="page-heading">
                  <h2>Lead ranking</h2>
                  <span className="badge">Synthetic example</span>
                </div>
                <p className="muted">
                  Estimated subscription chance · leadrank-v1
                </p>
                <ol className="preview-ranks">
                  {["SAMPLE_0002", "SAMPLE_0005", "SAMPLE_0008"].map(
                    (id, index) => (
                      <li key={id}>
                        <span className="preview-rank">
                          {String(index + 1).padStart(2, "0")}
                        </span>
                        <code>{id}</code>
                        <strong>34.97%</strong>
                      </li>
                    ),
                  )}
                </ol>
                <figcaption className="product-plan">
                  <span>Example plan · 2 calls/day over 2 days</span>
                  <strong>Up to 4 people reached</strong>
                </figcaption>
              </div>
            </div>
          </figure>
        </main>
      </div>
      <section id="workflow" className="marketing-width market-workflow">
        <h2>From a contact list to a call plan</h2>
        <div className="workflow-grid">
          {steps.map(([title, description]) => (
            <article key={title} className="panel">
              <h3>{title}</h3>
              <p className="muted">{description}</p>
            </article>
          ))}
        </div>
        <div className="market-close">
          <div>
            <h2>Ready to plan a campaign?</h2>
            <p className="muted">
              An account lets you import leads, track outcomes and save your
              scenarios.
            </p>
          </div>
          <Link href="/sign-up" className="primary">
            Create account
          </Link>
        </div>
        <SystemStatus />
      </section>
      <footer className="marketing-width market-footer">
        <Brand />
        <p className="muted">Prioritization and planning for bank campaigns.</p>
      </footer>
    </div>
  );
}
