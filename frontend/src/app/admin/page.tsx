'use client';

import { useState, useEffect, useRef } from 'react';
import Link from 'next/link';
import '@/styles/admin.css';
import {
  getStats,
  getSystemStatus,
  uploadData,
  downloadFromUrl,
  deleteSource,
  refreshIndex,
  StatsResponse,
  SystemStatus,
  DataSourceStats,
} from '@/lib/api';

export default function AdminPage() {
  const [activeTab, setActiveTab] = useState<'overview' | 'upload' | 'sources'>('overview');
  const [uploadType, setUploadType] = useState<'file' | 'url'>('file');
  const [isLoading, setIsLoading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [uploadStatusType, setUploadStatusType] = useState<'success' | 'error'>('success');

  // Data state
  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [dataSources, setDataSources] = useState<DataSourceStats[]>([]);
  const [statsLoading, setStatsLoading] = useState(true);

  // Form state
  const [selectedDataType, setSelectedDataType] = useState('quran');
  const [selectedFormat, setSelectedFormat] = useState('json');
  const [sourceUrl, setSourceUrl] = useState('');
  const [sourceName, setSourceName] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Fetch data on mount
  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    setStatsLoading(true);
    try {
      const [statsData, statusData] = await Promise.all([
        getStats(),
        getSystemStatus(),
      ]);
      setStats(statsData);
      setDataSources(statsData.data_sources);
      setSystemStatus(statusData);
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setStatsLoading(false);
    }
  };

  const handleFileUpload = async (e: React.FormEvent) => {
    e.preventDefault();

    const file = fileInputRef.current?.files?.[0];
    if (!file) {
      setUploadStatus('Please select a file first');
      setUploadStatusType('error');
      return;
    }

    setIsLoading(true);
    setUploadStatus('Uploading and processing...');
    setUploadStatusType('success');

    try {
      const response = await uploadData(file, selectedDataType, sourceName || undefined);
      setUploadStatus(response.message);
      setUploadStatusType('success');
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      setSourceName('');
      // Refresh stats after upload
      setTimeout(fetchData, 2000);
    } catch (error) {
      setUploadStatus(`Upload failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
      setUploadStatusType('error');
    } finally {
      setIsLoading(false);
    }
  };

  const handleUrlDownload = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!sourceUrl.trim()) {
      setUploadStatus('Please enter a URL');
      setUploadStatusType('error');
      return;
    }

    setIsLoading(true);
    setUploadStatus('Downloading from URL...');
    setUploadStatusType('success');

    try {
      const response = await downloadFromUrl(sourceUrl, selectedDataType, sourceName || undefined);
      setUploadStatus(response.message);
      setUploadStatusType('success');
      setSourceUrl('');
      setSourceName('');
      // Refresh stats after download
      setTimeout(fetchData, 2000);
    } catch (error) {
      setUploadStatus(`Download failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
      setUploadStatusType('error');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRefreshIndex = async () => {
    try {
      const response = await refreshIndex();
      setUploadStatus(`Index refreshed. Total vectors: ${response.total_vectors}`);
      setUploadStatusType('success');
      fetchData();
    } catch (error) {
      setUploadStatus('Failed to refresh index');
      setUploadStatusType('error');
    }
  };

  const handleDeleteSource = async (sourceId: string) => {
    if (!confirm('Are you sure you want to delete this data source?')) {
      return;
    }

    try {
      await deleteSource(sourceId);
      fetchData();
    } catch (error) {
      console.error('Delete failed:', error);
    }
  };

  const getStatusBadgeClass = (status: string) => {
    if (status === 'online' || status === 'connected' || status === 'active' || status === 'loaded') {
      return 'success';
    }
    if (status === 'pending') {
      return 'pending';
    }
    return 'error';
  };

  return (
    <main>
      <header className="header">
        <div className="header-inner">
          <div className="header-content">
            <div className="header-brand">
              <div className="header-icon">⚙️</div>
              <div className="header-text">
                <h1>Admin Dashboard</h1>
                <p>Manage data sources and settings</p>
              </div>
            </div>

            <nav className="header-nav">
              <Link href="/" className="nav-link">← Back to Chat</Link>
            </nav>
          </div>
        </div>
      </header>

      <div className="container">
        <div className="admin-layout">
          {/* Sidebar */}
          <aside className="admin-sidebar">
            <nav className="admin-nav">
              <button
                className={`admin-nav-item ${activeTab === 'overview' ? 'active' : ''}`}
                onClick={() => setActiveTab('overview')}
              >
                <span className="nav-icon">📊</span>
                Overview
              </button>
              <button
                className={`admin-nav-item ${activeTab === 'upload' ? 'active' : ''}`}
                onClick={() => setActiveTab('upload')}
              >
                <span className="nav-icon">📤</span>
                Upload Data
              </button>
              <button
                className={`admin-nav-item ${activeTab === 'sources' ? 'active' : ''}`}
                onClick={() => setActiveTab('sources')}
              >
                <span className="nav-icon">📚</span>
                Data Sources
              </button>
            </nav>

            <div className="admin-stats-card">
              <h4>System Status</h4>
              {statsLoading ? (
                <div className="stat-row">
                  <span>Loading...</span>
                </div>
              ) : (
                <>
                  <div className="stat-row">
                    <span>API Status</span>
                    <span className={`status-badge ${getStatusBadgeClass(systemStatus?.api_status || 'unknown')}`}>
                      {systemStatus?.api_status || 'Unknown'}
                    </span>
                  </div>
                  <div className="stat-row">
                    <span>Pinecone</span>
                    <span className={`status-badge ${getStatusBadgeClass(systemStatus?.pinecone_status || 'unknown')}`}>
                      {systemStatus?.pinecone_status || 'Unknown'}
                    </span>
                  </div>
                  <div className="stat-row">
                    <span>OpenAI</span>
                    <span className={`status-badge ${getStatusBadgeClass(systemStatus?.openai_status || 'unknown')}`}>
                      {systemStatus?.openai_status || 'Unknown'}
                    </span>
                  </div>
                </>
              )}
            </div>
          </aside>

          {/* Main Content */}
          <div className="admin-content">
            {activeTab === 'overview' && (
              <div className="admin-section">
                <h2>📊 Dashboard Overview</h2>

                <div className="stats-grid">
                  <div className="stat-card">
                    <div className="stat-icon quran">📖</div>
                    <div className="stat-info">
                      <h3>{statsLoading ? '...' : (stats?.quran_count || 0).toLocaleString()}</h3>
                      <p>Qur'an Ayat</p>
                    </div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-icon hadith">📜</div>
                    <div className="stat-info">
                      <h3>{statsLoading ? '...' : (stats?.hadith_count || 0).toLocaleString()}</h3>
                      <p>Hadith</p>
                    </div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-icon tafseer">📚</div>
                    <div className="stat-info">
                      <h3>{statsLoading ? '...' : (stats?.tafseer_count || 0).toLocaleString()}</h3>
                      <p>Tafseer Entries</p>
                    </div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-icon agents">🤖</div>
                    <div className="stat-info">
                      <h3>6</h3>
                      <p>AI Agents</p>
                    </div>
                  </div>
                </div>

                <div className="info-card">
                  <h3>🚀 Quick Actions</h3>
                  <div className="action-buttons">
                    <button className="action-btn" onClick={() => setActiveTab('upload')}>
                      📤 Upload New Data
                    </button>
                    <button className="action-btn secondary" onClick={handleRefreshIndex}>
                      🔄 Refresh Index
                    </button>
                    <button className="action-btn secondary" onClick={fetchData}>
                      📊 Refresh Stats
                    </button>
                  </div>
                </div>

                {uploadStatus && (
                  <div className={`status-message ${uploadStatusType === 'error' ? 'error' : ''}`}>
                    {uploadStatus}
                  </div>
                )}
              </div>
            )}

            {activeTab === 'upload' && (
              <div className="admin-section">
                <h2>📤 Upload Data</h2>

                <div className="upload-tabs">
                  <button
                    className={`upload-tab ${uploadType === 'file' ? 'active' : ''}`}
                    onClick={() => setUploadType('file')}
                  >
                    📁 Upload File
                  </button>
                  <button
                    className={`upload-tab ${uploadType === 'url' ? 'active' : ''}`}
                    onClick={() => setUploadType('url')}
                  >
                    🔗 From URL
                  </button>
                </div>

                {uploadType === 'file' ? (
                  <form onSubmit={handleFileUpload} className="upload-form">
                    <div className="form-group">
                      <label>Data Type</label>
                      <select
                        className="form-select"
                        value={selectedDataType}
                        onChange={(e) => setSelectedDataType(e.target.value)}
                      >
                        <option value="quran">Qur'an Text</option>
                        <option value="hadith">Hadith Collection</option>
                        <option value="tafseer">Tafseer</option>
                      </select>
                    </div>

                    <div className="form-group">
                      <label>Source Name (Optional)</label>
                      <input
                        type="text"
                        className="form-input"
                        placeholder="e.g., Sahih Bukhari"
                        value={sourceName}
                        onChange={(e) => setSourceName(e.target.value)}
                      />
                    </div>

                    <div className="form-group">
                      <label>File Format</label>
                      <select
                        className="form-select"
                        value={selectedFormat}
                        onChange={(e) => setSelectedFormat(e.target.value)}
                      >
                        <option value="json">JSON</option>
                        <option value="csv">CSV</option>
                        <option value="xml">XML</option>
                      </select>
                    </div>

                    <div className="upload-zone">
                      <div className="upload-icon">📁</div>
                      <p>Drag and drop your file here, or click to browse</p>
                      <input
                        type="file"
                        accept=".json,.csv,.xml"
                        ref={fileInputRef}
                      />
                      <span className="upload-hint">Supports JSON, CSV, XML (max 100MB)</span>
                    </div>

                    <button type="submit" className="submit-btn" disabled={isLoading}>
                      {isLoading ? 'Processing...' : '📤 Upload & Process'}
                    </button>
                  </form>
                ) : (
                  <form onSubmit={handleUrlDownload} className="upload-form">
                    <div className="form-group">
                      <label>Data Type</label>
                      <select
                        className="form-select"
                        value={selectedDataType}
                        onChange={(e) => setSelectedDataType(e.target.value)}
                      >
                        <option value="quran">Qur'an Text</option>
                        <option value="hadith">Hadith Collection</option>
                        <option value="tafseer">Tafseer</option>
                      </select>
                    </div>

                    <div className="form-group">
                      <label>Source Name (Optional)</label>
                      <input
                        type="text"
                        className="form-input"
                        placeholder="e.g., Ibn Kathir Tafseer"
                        value={sourceName}
                        onChange={(e) => setSourceName(e.target.value)}
                      />
                    </div>

                    <div className="form-group">
                      <label>Source URL</label>
                      <input
                        type="url"
                        className="form-input"
                        placeholder="https://api.example.com/quran-data.json"
                        value={sourceUrl}
                        onChange={(e) => setSourceUrl(e.target.value)}
                      />
                      <span className="form-hint">Enter direct link to JSON/CSV file or API endpoint</span>
                    </div>

                    <div className="info-card small">
                      <h4>📚 Suggested Sources</h4>
                      <ul className="source-list">
                        <li>
                          <strong>Qur'an API:</strong>
                          <code>api.alquran.cloud/v1/quran/ur.jalandhry</code>
                        </li>
                        <li>
                          <strong>Hadith API:</strong>
                          <code>cdn.jsdelivr.net/gh/fawazahmed0/hadith-api</code>
                        </li>
                        <li>
                          <strong>Tafseer:</strong>
                          <code>api.quran.com/api/v4/tafsirs</code>
                        </li>
                      </ul>
                    </div>

                    <button type="submit" className="submit-btn" disabled={isLoading}>
                      {isLoading ? 'Downloading...' : '🔗 Download & Process'}
                    </button>
                  </form>
                )}

                {uploadStatus && (
                  <div className={`status-message ${uploadStatusType === 'error' ? 'error' : ''}`}>
                    {uploadStatus}
                  </div>
                )}
              </div>
            )}

            {activeTab === 'sources' && (
              <div className="admin-section">
                <h2>📚 Data Sources</h2>

                <div className="data-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Source Name</th>
                        <th>Type</th>
                        <th>Records</th>
                        <th>Status</th>
                        <th>Last Updated</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {statsLoading ? (
                        <tr>
                          <td colSpan={6} style={{ textAlign: 'center' }}>Loading...</td>
                        </tr>
                      ) : (
                        dataSources.map((source) => (
                          <tr key={source.id}>
                            <td className="source-name">
                              {source.type === 'quran' && '📖'}
                              {source.type === 'hadith' && '📜'}
                              {source.type === 'tafseer' && '📚'}
                              {' '}{source.name}
                            </td>
                            <td>
                              <span className={`type-badge ${source.type}`}>
                                {source.type}
                              </span>
                            </td>
                            <td>{source.count.toLocaleString()}</td>
                            <td>
                              <span className={`status-badge ${source.status}`}>
                                {source.status}
                              </span>
                            </td>
                            <td>{source.last_updated}</td>
                            <td>
                              <div className="action-btns">
                                <button
                                  className="icon-btn"
                                  title="Refresh"
                                  onClick={fetchData}
                                >
                                  🔄
                                </button>
                                <button
                                  className="icon-btn"
                                  title="Delete"
                                  onClick={() => handleDeleteSource(source.id)}
                                >
                                  🗑️
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>

                <div className="info-card">
                  <h3>💡 Adding New Sources</h3>
                  <p>
                    To add new data sources, go to the <strong>Upload Data</strong> tab.
                    You can either upload a file directly or provide a URL to download from.
                    Supported formats: JSON, CSV, XML.
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
