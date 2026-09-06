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
  values: Record<'propertyType' | 'offerType' | 'region' | 'city', FacetValue[]>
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
  items_attempted: number
  completed_count: number
  skipped_count: number
  not_found_count: number
  retry_count: number
  error_message: string | null
  created_at: string
}

export type ScrapingOverview = {
  queueTotal: number
  queueActionable: number
  queueStatuses: Record<string, number>
  activeJobs: ScrapingJob[]
  recentJobs: ScrapingJob[]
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
