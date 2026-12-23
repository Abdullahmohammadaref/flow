import { useState, type DragEvent, type ChangeEvent, type FormEvent } from 'react'
import Graph from './Graph.tsx'
import type { RawGraph } from './types.ts'

export default function App() {
  const [graph, setGraph] = useState<RawGraph | null>(null)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [githubUrl, setGithubUrl] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [activeAction, setActiveAction] = useState<'zip' | 'github' | 'sample' | null>(null)
  const [error, setError] = useState<string | null>(null)

  const isLoading = activeAction !== null

  function handleFileChoice(file: File | null) {
    setError(null)
    if (!file) {
      setSelectedFile(null)
      return
    }
    if (!file.name.toLowerCase().endsWith('.zip')) {
      setSelectedFile(null)
      setError('Please select a valid .zip file containing your Python project.')
      return
    }
    setSelectedFile(file)
  }

  function handleInputChange(e: ChangeEvent<HTMLInputElement>) {
    handleFileChoice(e.target.files?.[0] ?? null)
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setIsDragging(false)
    handleFileChoice(e.dataTransfer.files?.[0] ?? null)
  }

  async function handleAnalyzeZip() {
    if (!selectedFile) {
      setError('Please choose a .zip file first.')
      return
    }

    setActiveAction('zip')
    setError(null)

    try {
      const formData = new FormData()
      formData.append('file', selectedFile)

      const res = await fetch('/analyze', {
        method: 'POST',
        body: formData,
      })

      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.error || `Analysis failed (HTTP ${res.status}).`)
      }

      setGraph(data as RawGraph)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong while analyzing the project.')
    } finally {
      setActiveAction(null)
    }
  }

  async function handleAnalyzeGithub(e: FormEvent) {
    e.preventDefault()
    const trimmed = githubUrl.trim()
    if (!trimmed) {
      setError('Please enter a GitHub repository URL.')
      return
    }

    setActiveAction('github')
    setError(null)

    try {
      const res = await fetch('/analyze-github', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: trimmed }),
      })

      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.error || `GitHub analysis failed (HTTP ${res.status}).`)
      }

      setGraph(data as RawGraph)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong while analyzing the GitHub repository.')
    } finally {
      setActiveAction(null)
    }
  }

  async function handleTrySample() {
    setActiveAction('sample')
    setError(null)

    try {
      const res = await fetch('/analyze/sample', { method: 'POST' })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.error || `Sample analysis failed (HTTP ${res.status}).`)
      }
      setGraph(data as RawGraph)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sample project.')
    } finally {
      setActiveAction(null)
    }
  }

  function handleReset() {
    setGraph(null)
    setSelectedFile(null)
    setGithubUrl('')
    setActiveAction(null)
    setError(null)
  }

  if (graph) {
    return <Graph raw={graph} onReset={handleReset} />
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#f8fafc',
        fontFamily: 'system-ui, -apple-system, sans-serif',
        padding: 24,
        boxSizing: 'border-box',
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: 480,
          background: '#ffffff',
          border: '1px solid #e2e8f0',
          borderRadius: 12,
          padding: 28,
          boxShadow: '0 4px 20px rgba(15, 23, 42, 0.06)',
        }}
      >
        <h1 style={{ margin: '0 0 6px', fontSize: 24, color: '#0f172a' }}>Flow</h1>
        <p style={{ margin: '0 0 20px', fontSize: 14, color: '#475569' }}>
          Analyze a Python project to visualize its dependency graph and predicted file roles.
        </p>

        <div
          onDragOver={e => {
            e.preventDefault()
            setIsDragging(true)
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          style={{
            border: `2px dashed ${isDragging ? '#334155' : '#cbd5e1'}`,
            borderRadius: 8,
            padding: 20,
            textAlign: 'center',
            background: isDragging ? '#f1f5f9' : '#f8fafc',
            marginBottom: 12,
            transition: 'all 0.15s ease',
          }}
        >
          <input
            id="zip-upload"
            type="file"
            accept=".zip,application/zip"
            onChange={handleInputChange}
            disabled={isLoading}
            style={{ display: 'none' }}
          />
          <label
            htmlFor="zip-upload"
            style={{
              cursor: isLoading ? 'not-allowed' : 'pointer',
              color: '#0f172a',
              fontSize: 14,
              fontWeight: 500,
              display: 'block',
            }}
          >
            {selectedFile ? selectedFile.name : 'Click to choose a .zip file or drag it here'}
          </label>
          <div style={{ marginTop: 6, fontSize: 12, color: '#64748b' }}>Max 25 MB · Python (.py) files only</div>
        </div>

        <button
          type="button"
          onClick={handleAnalyzeZip}
          disabled={!selectedFile || isLoading}
          style={{
            width: '100%',
            padding: '10px 16px',
            borderRadius: 8,
            border: 'none',
            background: !selectedFile || isLoading ? '#94a3b8' : '#0f172a',
            color: '#ffffff',
            fontSize: 14,
            fontWeight: 600,
            cursor: !selectedFile || isLoading ? 'not-allowed' : 'pointer',
          }}
        >
          {activeAction === 'zip' ? 'Analyzing project...' : 'Analyze .zip'}
        </button>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            margin: '18px 0',
            color: '#94a3b8',
            fontSize: 12,
          }}
        >
          <div style={{ flex: 1, height: 1, background: '#e2e8f0' }} />
          <span>OR</span>
          <div style={{ flex: 1, height: 1, background: '#e2e8f0' }} />
        </div>

        <form onSubmit={handleAnalyzeGithub} style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
          <input
            type="url"
            placeholder="https://github.com/owner/repo"
            value={githubUrl}
            onChange={e => setGithubUrl(e.target.value)}
            disabled={isLoading}
            style={{
              flex: 1,
              padding: '9px 12px',
              borderRadius: 8,
              border: '1px solid #cbd5e1',
              fontSize: 13,
              color: '#0f172a',
              outline: 'none',
            }}
          />
          <button
            type="submit"
            disabled={!githubUrl.trim() || isLoading}
            style={{
              padding: '9px 14px',
              borderRadius: 8,
              border: 'none',
              background: !githubUrl.trim() || isLoading ? '#94a3b8' : '#334155',
              color: '#ffffff',
              fontSize: 13,
              fontWeight: 600,
              cursor: !githubUrl.trim() || isLoading ? 'not-allowed' : 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            {activeAction === 'github' ? 'Analyzing...' : 'Analyze repo'}
          </button>
        </form>

        <button
          type="button"
          onClick={handleTrySample}
          disabled={isLoading}
          style={{
            width: '100%',
            padding: '9px 16px',
            borderRadius: 8,
            border: '1px solid #cbd5e1',
            background: '#ffffff',
            color: '#0f172a',
            fontSize: 13,
            fontWeight: 600,
            cursor: isLoading ? 'not-allowed' : 'pointer',
          }}
        >
          {activeAction === 'sample' ? 'Loading sample project...' : 'Try a sample project'}
        </button>

        {error && (
          <div
            role="alert"
            style={{
              marginTop: 14,
              padding: '10px 12px',
              borderRadius: 6,
              background: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#991b1b',
              fontSize: 13,
            }}
          >
            {error}
          </div>
        )}
      </div>
    </div>
  )
}
