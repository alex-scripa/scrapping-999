import type {
  AttributesResponse,
  DashboardSummary,
  AssociationOverview,
  DataIntelligenceRebuild,
  DatasetProfile,
  EdaOverview,
  FacetsResponse,
  JobRef,
  IntelligenceOverview,
  LifecycleEvent,
  ListingDetail,
  ListingSnapshot,
  PriceHistoryPoint,
  ScrapingJob,
  ScrapingOverview,
  SearchPage,
  ValidationReport,
} from './types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')

export class ApiRequestError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: 'application/json', ...init?.headers },
    ...init,
  })
  if (!response.ok) {
    let message = `Ошибка API: ${response.status}`
    try {
      const body = (await response.json()) as { message?: string; detail?: string }
      message = body.message || body.detail || message
    } catch {
      // The status text is enough when the server did not return JSON.
    }
    throw new ApiRequestError(message, response.status)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function query(params: Record<string, string | number | boolean | null | undefined>) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== '') search.set(key, String(value))
  })
  const result = search.toString()
  return result ? `?${result}` : ''
}

export const api = {
  dashboard: () => request<DashboardSummary>('/listings/dashboard/summary'),
  eda: (params: Record<string, string | number | boolean | undefined> = {}) =>
    request<EdaOverview>(`/eda/overview${query(params)}`),
  edaAssociations: (params: Record<string, string | number | boolean | undefined> = {}) =>
    request<AssociationOverview>(`/eda/associations${query(params)}`),
  dataIntelligence: () => request<IntelligenceOverview>('/data-intelligence/overview'),
  rebuildDataIntelligence: () => request<DataIntelligenceRebuild>('/data-intelligence/rebuild', { method: 'POST' }),
  datasetProfiles: (limit = 20) => request<DatasetProfile[]>(`/data-intelligence/dataset-profiles${query({ limit })}`),
  generateDatasetProfile: () => request<DatasetProfile>('/data-intelligence/dataset-profiles', { method: 'POST' }),
  facets: (params: Record<string, string | boolean | undefined> = {}) =>
    request<FacetsResponse>(`/listings/facets${query(params)}`),
  listings: (params: Record<string, string | number | boolean | undefined>) =>
    request<SearchPage>(`/listings${query(params)}`),
  listing: (id: string | number) => request<ListingDetail>(`/listings/${id}`),
  priceHistory: (id: string | number) => request<PriceHistoryPoint[]>(`/listings/${id}/price-history`),
  listingSnapshots: (id: string | number) => request<ListingSnapshot[]>(`/listings/${id}/snapshots`),
  listingLifecycle: (id: string | number) => request<LifecycleEvent[]>(`/listings/${id}/lifecycle`),
  listingPhysicalObject: (id: string | number) => request<Record<string, unknown>>(`/listings/${id}/physical-object`),
  attributes: (id: string | number, includeRaw = false) =>
    request<AttributesResponse>(`/listings/${id}/attributes${query({ includeRaw })}`),
  dataQuality: (issueLimit = 100) =>
    request<ValidationReport>(`/data-quality/summary${query({ issueLimit })}`),
  backfillFields: (issueLimit = 100) =>
    request<ValidationReport>(`/property-listings/field-validation/backfill${query({ issueLimit })}`, {
      method: 'POST',
    }),
  scrapingOverview: () => request<ScrapingOverview>('/scraping-jobs/overview'),
  scrapingJobs: (limit = 50) => request<ScrapingJob[]>(`/scraping-jobs${query({ limit })}`),
  scrapingJob: (id: string) => request<ScrapingJob>(`/scraping-jobs/${id}`),
  startDiscovery: () => request<JobRef>('/discovery-runs', { method: 'POST' }),
  startDetail: (limit: number) => request<JobRef>(`/detail-runs${query({ limit })}`, { method: 'POST' }),
  startAllDetail: () => request<JobRef>('/detail-runs/all', { method: 'POST' }),
  cancelJob: (id: string) => request<ScrapingJob>(`/scraping-jobs/${id}/cancel`, { method: 'POST' }),
}
