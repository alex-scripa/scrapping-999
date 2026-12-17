export type ListingSummary = {
  id: number
  source: string
  sourceListingId: string
  canonicalUrl: string
  propertyType: 'APARTMENT' | 'HOUSE'
  propertySubtype: string
  offerType: string
  title: string | null
  sourcePriceAmount: number | null
  sourceCurrency: string | null
  currentPriceMdl: number | null
  region: string | null
  city: string | null
  district: string | null
  rooms: number | null
  totalAreaM2: number | null
  floor: number | null
  floorsTotal: number | null
  renovationLevel: string | null
  conditionNormalized: string | null
  active: boolean
  firstSeenAt: string | null
  lastSeenAt: string | null
  lastScrapedAt: string | null
}

export type SearchPage = {
  items: ListingSummary[]
  page: number
  size: number
  totalElements: number
  totalPages: number
  sort: string
}

export type FacetValue = { value: string; count: number }

export type FacetsResponse = {
  totalElements: number
  values: Record<'propertyType' | 'offerType' | 'region' | 'city' | 'district', FacetValue[]>
  ranges: Record<string, number | null>
}

export type DashboardSummary = {
  totalListings: number
  activeListings: number
  inactiveListings: number
  priceHistoryPoints: number
  lastSeenAt: string | null
  propertyTypes: Record<string, number>
  offerTypes: Record<string, number>
}

export type ListingDetail = Record<string, unknown> & {
  id: number
  source_listing_id: string
  canonical_url: string
  property_type: string
  property_subtype: string
  offer_type: string
  title: string | null
  description_sanitized: string | null
  source_price_amount: number | null
  source_currency: string | null
  current_price_mdl: number | null
  latitude: number | null
  longitude: number | null
  location_precision: string | null
  total_area_m2: number | null
  rooms: number | null
  city: string | null
  district: string | null
  is_active: boolean
}

export type PriceHistoryPoint = {
  id: number
  amount: number
  currency: string
  amountMdl: number
  amountEur: number | null
  priceBasis: string
  exchangeRate: number
  exchangeRateDate: string
  validFrom: string
  validTo: string
  observedAt: string
}

export type RawAttribute = {
  attributeCode: string
  rawLabel: string
  rawValue: string
  normalizedText: string | null
  normalizedNumber: number | null
  normalizedBoolean: boolean | null
  normalizedDate: string | null
  unit: string | null
  valueType: string
}

export type RawAmenity = {
  amenityCode: string
  rawLabel: string
  rawValue: string | null
  normalizedBoolean: boolean | null
}

export type AttributesResponse = {
  attributes: RawAttribute[]
  amenities: RawAmenity[]
  rawAttributes: unknown[] | null
  rawAmenities: unknown[] | null
}

export type FieldValidation = {
  rawPresent: number
  dbPresent: number
  equal: number
  missing: number
  mismatches: number
  backfilled: number
}

export type ValidationReport = {
  applied: boolean
  listingsScanned: number
  listingsWithMissingFields: number
  missingFieldValues: number
  mismatchedFieldValues: number
  fields: Record<string, FieldValidation>
  issues: Array<{
    sourceListingId: string
    missing: Record<string, string>
    mismatches: Record<string, string>
  }>
}

export type ScrapingJob = {
  id: string
  run_type: 'DISCOVERY' | 'DETAIL'
  status: string
  started_at: string | null
  finished_at: string | null
  last_heartbeat_at: string | null
  current_segment: string | null
  current_page: number | null
  pages_processed: number
  items_observed: number
  items_inserted: number
  items_rediscovered: number
  unique_ids_observed: number
  duplicate_id_count: number
  discovery_segment_count: number
  discovery_final_segments: number
  discovery_partial_segments: number
  discovery_failed_segments: number
  items_attempted: number
  completed_count: number
  skipped_count: number
  not_found_count: number
  retry_count: number
  failed_count: number
  error_message: string | null
  created_at: string
}

export type ScrapingRunRecord = {
  id: string
  job_id: string | null
  run_type: 'DISCOVERY' | 'DETAIL'
  source: string
  catalog_segment: string
  pass_number: number
  discovery_mode: 'FULL' | 'INCREMENTAL' | null
  status: string
  started_at: string
  finished_at: string | null
  discovered_count: number
  listing_cards_observed: number
  unique_ids_observed: number
  duplicate_id_count: number
  inserted_count: number
  rediscovered_count: number
  updated_count: number
  unchanged_count: number
  failed_count: number
  http_failure_count: number
  parsing_failure_count: number
  graphql_error_count: number
  pages_processed: number
  batch_size: number | null
  final_page_reached: boolean
  error_information: string | null
}

export type DiscoveryObservationRecord = {
  source: string
  source_listing_id: string
  canonical_url: string
  catalog_segment: string
  first_page_number: number
  last_page_number: number
  first_position_in_page: number
  last_position_in_page: number
  occurrence_count: number
  preview_title: string | null
  first_observed_at: string
  last_observed_at: string
}

export type DiscoveryObservationPage = {
  items: DiscoveryObservationRecord[]
  page: number
  size: number
  totalElements: number
  totalPages: number
  sort: string
}

export type ScrapingOverview = {
  queueTotal: number
  queueActionable: number
  queueStatuses: Record<string, number>
  activeJobs: ScrapingJob[]
  scheduledWork: ScheduledWorkRequest[]
  recentJobs: ScrapingJob[]
}

export type CollectionDailyMetric = {
  date: string
  discoveryRuns: number
  catalogCardsObserved: number
  newUniqueListings: number
  rediscoveredListings: number
  incompleteDiscoveryRuns: number
  detailRuns: number
  detailAttempts: number
  parsedListings: number
  skippedListings: number
  http404Responses: number
  http404Observations: number
  retries: number
  failures: number
  normalizedPayloadChanges: number
  sellerPriceChanges: number
  confirmedDeactivations: number
  http404RatePercent: number
  qualityFlags: string[]
}

export type CollectionMetrics = {
  days: number
  timezone: string
  aggregationDateBasis: string
  availabilityStatusCounts: Record<string, number>
  suspected404AwaitingConfirmation: number
  sevenDay404ResponseMedian: number | null
  daily: CollectionDailyMetric[]
}

export type ScheduledWorkRequest = {
  task_type: 'DISCOVERY' | 'DETAIL_REFRESH'
  pending_since: string | null
  pending_tick_count: number
  last_requested_at: string | null
  last_dispatched_at: string | null
  last_dispatched_job_id: string | null
}

export type JobRef = { runId: string; status: string; phase: 'DISCOVERY' | 'DETAIL' }

export type ApiError = { code?: string; message?: string }

export type EdaSummary = {
  totalListings: number
  pricedListings: number
  listingsWithArea: number
  averagePriceMdl: number | null
  medianPriceMdl: number | null
  priceQ1Mdl: number | null
  priceQ3Mdl: number | null
  priceP99Mdl: number | null
  minimumPriceMdl: number | null
  maximumPriceMdl: number | null
  averageAreaM2: number | null
  medianAreaM2: number | null
  areaP99M2: number | null
  minimumAreaM2: number | null
  averagePricePerM2Mdl: number | null
  medianPricePerM2Mdl: number | null
}

export type HistogramBin = { index: number; from: number; to: number; count: number }

export type GroupStatistics = {
  key: string
  count: number
  averagePriceMdl: number | null
  medianPriceMdl: number | null
  averageAreaM2: number | null
  medianPricePerM2Mdl: number | null
}

export type FieldCompleteness = { field: string; present: number; coveragePercent: number }

export type ScatterPoint = {
  id: number
  sourceListingId: string
  propertyType: string
  offerType: string
  region: string | null
  city: string | null
  rooms: number | null
  areaM2: number
  priceMdl: number
  pricePerM2Mdl: number
}

export type OutlierPoint = {
  id: number
  sourceListingId: string
  title: string | null
  propertyType: string
  offerType: string
  region: string | null
  city: string | null
  areaM2: number
  priceMdl: number
  pricePerM2Mdl: number
  deviationMdl: number
}

export type DataCleaningSummary = {
  applied: boolean
  sourceListings: number
  includedListings: number
  excludedListings: number
  minimumAreaM2: number
  maximumAreaM2: number
  reasons: Array<{ code: string; label: string; count: number }>
}

export type TimeSeriesPoint = {
  date: string
  newListings: number
  cumulativeListings: number
  medianPriceMdl: number | null
  medianPricePerM2Mdl: number | null
}

export type PriceChangeSummary = {
  listingsWithHistory: number
  changedListings: number
  decreasedListings: number
  increasedListings: number
  unchangedListings: number
  medianChangePercent: number | null
  largestDecreasePercent: number | null
  largestIncreasePercent: number | null
}

export type BoxPlotStatistics = {
  key: string
  count: number
  lowerWhisker: number
  q1: number
  median: number
  q3: number
  upperWhisker: number
}

export type CorrelationFeature = { code: string; label: string; present: number }
export type CorrelationCell = { x: string; y: string; value: number | null; sampleSize: number }
export type CorrelationMatrix = {
  features: CorrelationFeature[]
  cells: CorrelationCell[]
  minimumSampleSize: number
  method?: string
}

export type TargetAssociation = {
  code: string
  label: string
  featureType: 'NUMERIC' | 'CATEGORICAL'
  pearson: number | null
  spearman: number | null
  mutualInformation: number | null
  sampleSize: number
}

export type AssociationOverview = {
  sampleSize: number
  pearson: CorrelationMatrix
  spearman: CorrelationMatrix
  categorical: CorrelationMatrix
  targetAssociations: TargetAssociation[]
}

export type DatasetProfile = {
  id: number
  datasetVersion: string
  generatedAt: string
  criteria: Record<string, unknown>
  cleaningRules: Record<string, unknown>
  sourceListings: number
  includedListings: number
  excludedListings: number
  temporalFrom: string | null
  temporalTo: string | null
  parserVersions: Record<string, number>
  completeness: Record<string, { present: number; coveragePercent: number }>
  distributions: Record<string, unknown>
  summary: Record<string, number | null>
  drift: Record<string, unknown>
  driftStatus: 'BASELINE' | 'STABLE' | 'WARNING' | 'DRIFT'
}

export type IntelligenceOverview = {
  snapshots: number
  lifecycleEvents: number
  physicalObjects: number
  duplicateGroups: number
  listingsInDuplicateGroups: number
  featureRows: number
  averageQualityScore: number | null
  geoRows: number
  clusteredGeoRows: number
  latestDatasetProfile: DatasetProfile | null
}

export type DataIntelligenceRebuild = {
  durationMs: number
  featureRows: number
  overview: IntelligenceOverview
}

export type ListingSnapshot = {
  id: number
  contentFingerprint: string
  capturedAt: string
  lastObservedAt: string
  changeTypes: string[]
  title: string | null
  offerType: string
  currentPriceMdl: number | null
  active: boolean
  typedFeatures: Record<string, unknown>
  rawAttributes: unknown[]
  rawAmenities: unknown[]
  rawLocation: Record<string, unknown>
  parserVersion: string | null
  normalizationVersion: string | null
}

export type LifecycleEvent = {
  id: number
  eventType: string
  occurredAt: string
  previousState: Record<string, unknown> | null
  newState: Record<string, unknown> | null
  details: Record<string, unknown>
}

export type GeoPoint = {
  id: number
  sourceListingId: string
  propertyType: string
  region: string | null
  city: string | null
  latitude: number
  longitude: number
  priceMdl: number
  pricePerM2Mdl: number
}

export type ListingMapCell = {
    latitude: number
    longitude: number
    listingCount: number
    gridX: number
    gridY: number
  }

export type MapCellListing = {
  id: number
  sourceListingId: string
  canonicalUrl: string
  title: string | null
  propertyType: string
  offerType: string
  sourcePriceAmount: number | null
  sourceCurrency: string | null
  currentPriceMdl: number | null
  city: string | null
  district: string | null
  rooms: number | null
  totalAreaM2: number | null
  active: boolean
}

export type MapCellListingsPage = {
  gridX: number
  gridY: number
  zoom: number
  gridDegrees: number
  page: number
  size: number
  totalElements: number
  totalPages: number
  items: MapCellListing[]
}

export type ListingMapMarker = {
  latitude: number
  longitude: number
  title: string
  subtitle: string
  precision: string
}

export type MapPoint = {
  id: number
  sourceListingId: string
  canonicalUrl: string
  title: string | null
  propertyType: string
  offerType: string
  sourcePriceAmount: number | null
  sourceCurrency: string | null
  currentPriceMdl: number | null
  city: string | null
  district: string | null
  street: string | null
  streetNumber: string | null
  addressRaw: string | null
  latitude: number
  longitude: number
  locationPrecision: string | null
  locationSource: string | null
  active: boolean
}

export type MapPointsPage = {
  totalElements: number
  limit: number
  truncated: boolean
  items: MapPoint[]
}

export type ListingMapOverview = {
  totalListings: number
  mappedListings: number
  missingCoordinates: number
  coordinatesOutsideMoldovaBounds: number
  zoom: number
  gridDegrees: number
  cells: ListingMapCell[]
}

export type EdaOverview = {
  cleaning: DataCleaningSummary
  summary: EdaSummary
  priceHistogram: HistogramBin[]
  areaHistogram: HistogramBin[]
  byOfferType: GroupStatistics[]
  byPropertyType: GroupStatistics[]
  byRegion: GroupStatistics[]
  byRooms: GroupStatistics[]
  completeness: FieldCompleteness[]
  scatter: ScatterPoint[]
  outliers: OutlierPoint[]
  timeSeries: TimeSeriesPoint[]
  priceChanges: PriceChangeSummary
  pricePerM2ByRooms: BoxPlotStatistics[]
  pricePerM2ByRegion: BoxPlotStatistics[]
  correlations: CorrelationMatrix
  geoPoints: GeoPoint[]
}

export type ReviewDecision = 'SAME' | 'DIFFERENT' | 'UNSURE'
export interface ListingReview {
  version_id: number
  listing_id: number
  source_listing_id: string
  title: string | null
  observed_at: string
  previous: Record<string, unknown> | null
  current: Record<string, unknown>
}
export interface ListingReviewPage {
  items: ListingReview[]
  page: number
  size: number
  totalElements: number
}

export type MarketLocationKind = 'ALL' | 'MUNICIPALITY' | 'CITY' | 'DISTRICT'

export interface MarketLocationStat {
  kind: MarketLocationKind
  key: string
  label: string
  listings: number
  medianPrice: number | null
  medianPricePerM2: number | null
}

export interface MarketPoint {
  week: string
  listings: number
  medianPrice: number | null
  medianPricePerM2: number | null
  partial: boolean
}

export interface MarketSeries {
  kind: MarketLocationKind
  key: string
  label: string
  newListings: MarketPoint[]
  activeListings: MarketPoint[]
  qualityIndex: MarketIndexPoint[]
}

export interface MarketIndexPoint {
  week: string
  listings: number
  index: number
  low90: number
  high90: number
  partial: boolean
}

export interface MarketOverview {
  propertyType: string
  offerType: string
  currency: 'EUR' | 'MDL'
  dataUntil: string
  seriesStart: string
  minimumPointListings: number
  minimumLocationListings: number
  locations: MarketLocationStat[]
  series: MarketSeries[]
}

export interface ModelMetrics {
  rows: number
  mae_eur: number
  median_ape_pct: number
  wape_pct: number
  mean_error_eur: number
  within_5_pct: number
  within_10_pct: number
  within_20_pct: number
  interval_coverage_pct?: number
  median_interval_width_pct?: number
  by_price_band?: Record<string, ModelMetrics>
}

export interface ModelRunMetrics {
  summary?: {
    winner: string
    test: ModelMetrics
    baseline_test?: ModelMetrics
    interval_90: { coverage_pct: number; median_width_pct_of_price: number; multiplier: number }
    by_price_band: Record<string, ModelMetrics>
    feature_importance_top15?: { feature: string; importance: number }[]
  }
  rows?: Record<string, number>
  windows?: Record<string, string>
  elapsed_seconds?: number
  comparison?: { rows: number; champion_run_id: number; champion: ModelMetrics; challenger: ModelMetrics } | null
  fresh_rows?: number
  fresh?: ModelMetrics
}

export interface ModelRun {
  id: number
  modelKey: string
  hasModelFiles: boolean
  kind: 'TRAIN' | 'EVALUATE' | 'IMPORT'
  status: 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED'
  trigger: 'MANUAL' | 'THRESHOLD' | 'BOOTSTRAP'
  requestedAt: string
  startedAt: string | null
  heartbeatAt: string | null
  finishedAt: string | null
  worker: string | null
  newListingsAtRequest: number | null
  dataCutoff: string | null
  datasetRows: number | null
  championRunId: number | null
  metrics: ModelRunMetrics | null
  decision: 'PROMOTED' | 'KEPT_CHAMPION' | 'MANUAL_PROMOTION' | 'NOT_APPLICABLE' | null
  decisionReason: string | null
  promoted: boolean
  promotedAt: string | null
  error: string | null
  logTail: string | null
}

export interface ModelSettings {
  autoRetrain: boolean
  newListingsThreshold: number
  maxMaeRegressionPct: number
  minIntervalCoveragePct: number
  updatedAt: string
}

export interface ModelSegmentInfo {
  key: string
  label: string
  priceUnit: string
  championRunId: number | null
  testMaeEur: number | null
  busy: boolean
}

export interface ModelOverview {
  modelKey: string
  label: string
  priceUnit: string
  segments: ModelSegmentInfo[]
  settings: ModelSettings
  champion: ModelRun | null
  activeJob: ModelRun | null
  latestEvaluation: ModelRun | null
  workers: { name: string; state: string; seenAt: string; online: boolean }[]
  newData: { since: string | null; listings: number; threshold: number; progressPct: number; weekly: { week: string; listings: number }[] }
  runs: ModelRun[]
}

export interface EstimateSegment {
  key: string
  label: string
  priceUnit: string
}

export interface EstimateListing {
  id: number
  sourceListingId: string
  url: string
  title: string
  active: boolean
  firstSeenAt: string | null
  lastSeenAt: string | null
  totalAreaM2: number | null
  rooms: number | null
  floor: number | null
  floorsTotal: number | null
  landAreaM2: number | null
  region: string | null
  city: string | null
  district: string | null
  condition: string | null
  housingStock: string | null
  buildingType: string | null
  askingPriceEur: number | null
  askingPrice: number | null
  currency: string | null
}

export interface EstimateComparable {
  listingId: number
  url: string | null
  title: string | null
  district: string | null
  priceEur: number
  totalAreaM2: number
  pricePerM2Eur: number
  rooms: number | null
  floor: number | null
  floorsTotal: number | null
  landAreaM2: number | null
  condition: string | null
  distanceKm: number
  unitListings: number
  firstSeenAt: string
}

export type VerdictLevel = 'MUCH_BELOW' | 'BELOW' | 'FAIR' | 'ABOVE' | 'MUCH_ABOVE' | 'CONFLICT'

export interface EstimateResult {
  segment: EstimateSegment
  listing: EstimateListing | null
  estimate: {
    runId: number
    estimateEur: number
    lowEur: number
    highEur: number
    estimatePerM2Eur: number
    confidence: 'HIGH' | 'MEDIUM' | 'LOW'
    typicalErrorPct: number | null
    neighbourSupport: number
    hasCoordinates: boolean
    aboveTopBand: boolean
  }
  verdict: { level: VerdictLevel; title: string; diffPct: number; signalsAgree: boolean; explanation: string } | null
  shareCheaperPct: number | null
  comparablesMedianEurM2: number | null
  comparablesWidened: boolean
  comparables: EstimateComparable[]
  objectHistory: { id: number; url: string; firstSeenAt: string; lastSeenAt: string; active: boolean; priceEur: number | null; current: boolean }[]
  priceHistory: { at: string; priceEur: number }[]
}

export interface EstimateOptions {
  segments: EstimateSegment[]
  locations: { region: string | null; city: string; district: string | null; listings: number; latitude: number; longitude: number }[]
  conditions: string[]
  buildingTypes: string[]
  housingStocks: string[]
}

export interface Bargain {
  listingId: number
  url: string
  title: string
  city: string | null
  district: string | null
  totalAreaM2: number | null
  rooms: number | null
  condition: string | null
  askingEur: number
  estimateEur: number
  diffPct: number
  shareCheaperPct: number | null
  comparables: number
  confidence: 'HIGH' | 'MEDIUM' | 'LOW'
  verdict: VerdictLevel
  firstSeenAt: string
  assessedAt: string
}

export interface BargainPage {
  segment: string
  sort: string
  direction: 'asc' | 'desc'
  page: number
  size: number
  total: number
  coverage: { active: number; assessed: number }
  items: Bargain[]
}

export interface WatchedListing {
  listingId: number
  sourceListingId: string
  url: string
  title: string
  city: string | null
  district: string | null
  totalAreaM2: number | null
  rooms: number | null
  active: boolean
  priceAtAdd: number | null
  priceEur: number | null
  changePct: number | null
  addedAt: string
  lastChangeAt: string | null
  verdict: VerdictLevel | null
  diffPct: number | null
  estimateEur: number | null
}
