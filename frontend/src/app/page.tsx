import Link from 'next/link';
import ChatInterface from '@/components/ChatInterface';

export default function Home() {
  return (
    <main>
      <header className="header">
        <div className="header-inner">
          <div className="header-content">
            <div className="header-brand">
              <div className="header-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 2L15.09 8.26L22 9.27L17 14.14L18.18 21.02L12 17.77L5.82 21.02L7 14.14L2 9.27L8.91 8.26L12 2Z" />
                </svg>
              </div>
              <div className="header-text">
                <h1>Qur'an AI Assistant</h1>
                <p>Multi-Agent Islamic Knowledge System</p>
              </div>
            </div>

            <div className="header-stats">
              <span className="stat-badge">
                <svg className="stat-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 19.5A2.5 2.5 0 016.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/></svg>
                6,236 Ayat
              </span>
              <span className="stat-badge">
                <svg className="stat-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><path d="M14 2v6h6"/><path d="M16 13H8"/><path d="M16 17H8"/><path d="M10 9H8"/></svg>
                15K+ Hadith
              </span>
              <span className="stat-badge">
                <svg className="stat-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z"/><path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z"/></svg>
                770 Tafseer
              </span>
              <span className="stat-badge">
                <svg className="stat-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>
                9 AI Scholars
              </span>
            </div>

            <nav className="header-nav">
              <Link href="/" className="nav-link active">Chat</Link>
              <Link href="/admin" className="nav-link admin">Admin</Link>
            </nav>
          </div>
        </div>
      </header>

      <div className="container">
        <ChatInterface />

        <div className="disclaimer">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
          <span>
            <strong>Tawajjah:</strong> Yeh platform sirf taleemi maqsad ke liye hai.
            Shar'i faislay ke liye qualified Islamic scholar se mashwara karein.
          </span>
        </div>
      </div>
    </main>
  );
}
