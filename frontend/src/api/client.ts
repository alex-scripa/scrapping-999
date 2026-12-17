import type {
  AttributesResponse,
  ListingReviewPage,
  ReviewDecision,
  DashboardSummary,
  DiscoveryObservationPage,
  AssociationOverview,
  DataIntelligenceRebuild,
  DatasetProfile,
  CollectionMetrics,
  EdaOverview,
  FacetsResponse,
  JobRef,
  IntelligenceOverview,
  LifecycleEvent,
  ListingDetail,
  ListingMapOverview,
  MarketOverview,
  BargainPage,
  EstimateOptions,
  WatchedListing,
  EstimateResult,
  ModelOverview,
  ModelRun,
  ModelSettings,
  MapPointsPage,
  MapCellListingsPage,
  ListingSnapshot,
  PriceHistoryPoint,
  ScrapingJob,
  ScrapingOverview,
  ScrapingRunRecord,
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

function query(params: Record<string, string | number | boolean | readonly string[] | null | undefined>) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (Array.isArray(value)) value.forEach((item) => search.append(key, item))
    else if (value !== null && value !== undefined && value !== '') search.set(key, String(value))
  })
  const result = search.toString()
  return result ? `?${result}` : ''
}

export const api = {
  listingReviews: (token: string, page = 0, sort = 'observedAt', direction = 'desc') =>
    request<ListingReviewPage>(`/admin/listing-reviews${query({ page, size: 20, sort, direction })}`, {
      headers: { Authorization: `Bearer ${token}` }, cache: 'no-store',
    }),
  decideListingReview: (token: string, listingId: number, versionId: number, decision: ReviewDecision) =>
    request<void>(`/admin/listing-reviews/${listingId}/decision`, {
      method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ versionId, decision }), cache: 'no-store',
    }),
  dashboard: () => request<DashboardSummary>('/listings/dashboard/summary'),
  estimateByUrl: (url: string) => request<EstimateResult>(`/estimate/by-url?url=${encodeURIComponent(url)}`),
  estimateManual: (body: { segment: string; features: Record<string, string | number | null>; askingPriceEur: number | null }) =>
    request<EstimateResult>('/estimate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  bargains: (params: { segment: string; level: string; sort: string; direction: string; page: number; size: number }) =>
    request<BargainPage>(`/estimate/bargains?${new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])).toString()}`),
  watchlist: () => request<WatchedListing[]>('/watchlist'),
  watch: (body: { listingId?: number; url?: string }) =>
    request<WatchedListing>('/watchlist', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  unwatch: (listingId: number) => request<void>(`/watchlist/${listingId}`, { method: 'DELETE' }),
  estimateOptions: (segment: string) => request<EstimateOptions>(`/estimate/options?segment=${encodeURIComponent(segment)}`),
  modelOverview: (model?: string) => request<ModelOverview>(`/model/overview${model ? `?model=${encodeURIComponent(model)}` : ''}`),
  modelRun: (id: number) => request<ModelRun>(`/model/runs/${id}`),
  requestModelRun: (kind: 'TRAIN' | 'EVALUATE', modelKey?: string) =>
    request<ModelRun>('/model/runs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind, modelKey }) }),
  cancelModelRun: (id: number) => request<ModelRun>(`/model/runs/${id}/cancel`, { method: 'POST' }),
  promoteModelRun: (id: number) => request<ModelRun>(`/model/runs/${id}/promote`, { method: 'POST' }),
  updateModelSettings: (settings: Partial<Omit<ModelSettings, 'updatedAt'>>) =>
    request<ModelSettings>('/model/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(settings) }),
  marketOverview: (params: { propertyType: string; offerType: string; currency: string }) =>
    request<MarketOverview>(`/market/overview${query(params)}`),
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
  listings: (params: Record<string, string | number | boolean | readonly string[] | undefined>) =>
    request<SearchPage>(`/listings${query(params)}`),
  listingMap: (params: Record<string, string | number | boolean | undefined>) =>
    request<ListingMapOverview>(`/listings/map${query(params)}`),
  listingMapCell: (params: Record<string, string | number | boolean | undefined>) =>
    request<MapCellListingsPage>(`/listings/map/cell${query(params)}`),
  listingMapPoints: (params: Record<string, string | number | boolean | undefined>) =>
    request<MapPointsPage>(`/listings/map/points${query(params)}`),
  listing: (id: string | number) => request<ListingDetail>(`/listings/${id}`),
  priceHistory: (id: string | number) => request<PriceHistoryPoint[]>(`/listings/${id}/price-history`),
  listingSnapshots: (id: string | number) => request<ListingSnapshot[]>(`/listings/${id}/snapshots`),
  listingLifecycle: (id: string | number) => request<LifecycleEvent[]>(`/listings/${id}/lifecycle`),
  listingPhysicalObject: (id: string | number) => request<Record<string, unknown>>(`/listings/${id}/physical-object`),
  attributes: (id: string | number, includeRaw = false) =>
    request<AttributesResponse>(`/listings/${id}/attributes${query({ includeRaw })}`),
  dataQuality: (issueLimit = 100) =>
    request<ValidationReport>(`/data-quality/summary${query({ issueLimit })}`),
  collectionMetrics: (days = 30) =>
    request<CollectionMetrics>(`/data-quality/collection-metrics${query({ days })}`),
  backfillFields: (issueLimit = 100) =>
    request<ValidationReport>(`/property-listings/field-validation/backfill${query({ issueLimit })}`, {
      method: 'POST',
    }),
  scrapingOverview: () => request<ScrapingOverview>('/scraping-jobs/overview'),
  scrapingJobs: (limit = 50, runType?: 'DISCOVERY' | 'DETAIL') =>
    request<ScrapingJob[]>(`/scraping-jobs${query({ limit, runType })}`),
  scrapingRuns: (limit = 50, runType?: 'DISCOVERY' | 'DETAIL', jobId?: string) =>
    request<ScrapingRunRecord[]>(`/scraping-runs${query({ limit, runType, jobId })}`),
  discoveryObservations: (runId: string, page = 0, size = 50, sort = 'pageAsc') =>
    request<DiscoveryObservationPage>(`/scraping-runs/${runId}/observations${query({ page, size, sort })}`),
  scrapingJob: (id: string) => request<ScrapingJob>(`/scraping-jobs/${id}`),
  startDiscovery: () => request<JobRef>('/discovery-runs', { method: 'POST' }),
  startDetail: (limit: number) => request<JobRef>(`/detail-runs${query({ limit })}`, { method: 'POST' }),
  startAllDetail: () => request<JobRef>('/detail-runs/all', { method: 'POST' }),
  cancelJob: (id: string) => request<ScrapingJob>(`/scraping-jobs/${id}/cancel`, { method: 'POST' }),
}
