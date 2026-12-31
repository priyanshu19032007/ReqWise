export function canonicalizeSnapshot(analysis, timestamp) {
  if (!analysis) throw new Error('Analysis response is required.')
  return {
    project_type: analysis.project_type ?? null,
    readiness_score: analysis.readiness_score ?? null,
    confirmed_items: analysis.confirmed_items ?? [],
    unclear_items: analysis.unclear_items ?? [],
    missing_items: analysis.missing_items ?? [],
    deliverables_checklist: analysis.deliverables_checklist ?? [],
    quick_questions: analysis.quick_questions ?? [],
    draft_brief: analysis.draft_brief ?? null,
    processed_at_utc: timestamp ?? analysis.meta?.processed_at_utc ?? null,
  }
}

function sortKeys(value) {
  if (Array.isArray(value)) return value.map(sortKeys)
  if (value && typeof value === 'object') {
    return Object.keys(value).sort().reduce((out, key) => {
      out[key] = sortKeys(value[key])
      return out
    }, {})
  }
  return value
}

export function canonicalJsonString(analysis, timestamp) {
  return JSON.stringify(sortKeys(canonicalizeSnapshot(analysis, timestamp)))
}

export async function auditHash(analysis, timestamp) {
  if (!globalThis.crypto?.subtle) {
    throw new Error('SHA-256 is unavailable. Open this preview over HTTPS or localhost, then retry.')
  }
  const canonical = canonicalJsonString(analysis, timestamp)
  const bytes = new TextEncoder().encode(canonical)
  const digest = await globalThis.crypto.subtle.digest('SHA-256', bytes)
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('')
}

export async function verifySnapshotHash(jsonStringOrObject, expectedHash) {
  try {
    const parsed = typeof jsonStringOrObject === 'string'
      ? JSON.parse(jsonStringOrObject)
      : jsonStringOrObject
    const normalized = parsed.canonical_snapshot
      ? parsed.canonical_snapshot
      : parsed
    if (!normalized || typeof normalized !== 'object') {
      throw new Error('Snapshot must contain a JSON object.')
    }
    const bytes = new TextEncoder().encode(JSON.stringify(sortKeys(normalized)))
    if (!globalThis.crypto?.subtle) throw new Error('SHA-256 is unavailable. Open over HTTPS or localhost.')
    const digest = await globalThis.crypto.subtle.digest('SHA-256', bytes)
    const computedHash = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('')
    return { valid: computedHash.toLowerCase() === String(expectedHash).toLowerCase(), computedHash, error: null }
  } catch (error) {
    return { valid: false, computedHash: null, error: error?.message || 'Invalid snapshot JSON.' }
  }
}

export function sanitizeFilenamePart(value) {
  return String(value || 'scope')
    .normalize('NFKC')
    .replace(/[^\w-]/g, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^[-_.]+|[-_.]+$/g, '')
    .slice(0, 80) || 'scope'
}

export function normalizePdfText(value) {
  return String(value ?? '')
    .replace(/₹/g, 'INR ')
    .replace(/[ﬁﬂ]/g, char => char === 'ﬁ' ? 'fi' : 'fl')
    .replace(/[“”"]/g, '"')
    .replace(/[‘’]/g, "'")
    .replace(/[—–]/g, '-')
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '')
    .replace(/\r\n?/g, '\n')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/[^\S\r\n]+/g, ' ')
    .trim()
}

export function auditFilename(analysis, timestamp) {
  const date = new Date(timestamp || analysis?.meta?.processed_at_utc || Date.now())
  const stamp = Number.isNaN(date.getTime())
    ? 'unknown'
    : date.toISOString().replace(/[-:]/g, '').replace(/T/, '-').replace(/\.000Z$/, 'Z').replace(/Z$/, 'UTC')
  return `reqwise-audit-${sanitizeFilenamePart(analysis?.project_type)}-${stamp}.pdf`
}
