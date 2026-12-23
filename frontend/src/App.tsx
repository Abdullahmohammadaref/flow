import { useState, type DragEvent, type ChangeEvent } from 'react'
import Graph from './Graph.tsx'
import type { RawGraph } from './types.ts'

export default function App() {
  const [graph, setGraph] = useState<RawGraph | null>(null)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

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

  async function handleAnalyze() {
    if (!selectedFile) {
      setError('Please choose a .zip file first.')
      return
    }

    setIsLoading(true)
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
      setIsLoading(false)
    }
  }

  function handleReset() {
    setGraph(null)
    setSelectedFile(null)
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
          maxWidth: 460,
          background: '#ffffff',
          border: '1px solid #e2e8f0',
          borderRadius: 12,
          padding: 28,
          boxShadow: '0 4px 20px rgba(15, 23, 42, 0.06)',
        }}
      >
        <h1 style={{ margin: '0 0 6px', fontSize: 24, color: '#0f172a' }}>Flow</h1>
        <p style={{ margin: '0 0 20px', fontSize: 14, color: '#475569' }}>
          Upload a Python project (.zip) to visualize its dependency graph and predicted file roles.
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
            padding: 24,
            textAlign: 'center',
            background: isDragging ? '#f1f5f9' : '#f8fafc',
            marginBottom: 16,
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

        {error && (
          <div
            role="alert"
            style={{
              marginBottom: 16,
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

        <button
          type="button"
          onClick={handleAnalyze}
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
          {isLoading ? 'Analyzing project...' : 'Analyze'}
        </button>
      </div>
    </div>
  )
}
