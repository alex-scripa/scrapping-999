import { createServer } from '../../frontend/node_modules/vite/dist/node/index.js'

const state = { mode: 'normal' }
const server = await createServer({
  root: new URL('../../frontend/', import.meta.url).pathname.replace(/^\/(\w:)/, '$1'),
  server: { host: '127.0.0.1', port: 41749, strictPort: true },
  plugins: [{
    name: 'synthetic-research-fixture',
    configureServer(vite) {
      vite.middlewares.use((req, res, next) => {
        if (req.url.startsWith('/fixture-mode?')) {
          state.mode = new URL(req.url, 'http://127.0.0.1').searchParams.get('state')
          res.end(state.mode)
          return
        }
        if (!req.url.startsWith('/api/')) return next()
        res.setHeader('Content-Type', 'application/json')
        if (state.mode === 'error') {
          res.statusCode = 500
          res.end(JSON.stringify({ message: 'Synthetic research failure' }))
          return
        }
        const count = state.mode === 'empty' ? 0 : 2
        let value = {}
        if (req.url.includes('/facets')) value = { totalElements: count, values: {} }
        else if (req.url.includes('/data-quality/')) value = {
          applied: false, listingsScanned: count, listingsWithMissingFields: 0, missingFieldValues: 0,
          mismatchedFieldValues: 0,
          fields: count ? { current_price_mdl: { rawPresent: count, dbPresent: count, equal: count,
            missing: 0, mismatches: 0, backfilled: 0 } } : {},
          issues: [],
        }
        else if (req.url.includes('/eda/associations')) value = {
          sampleSize: count, targetAssociations: [], pearson: null, spearman: null, categorical: null,
        }
        else if (req.url.includes('/eda/overview')) value = {
          cleaning: { applied: true, sourceListings: count, includedListings: count, excludedListings: 0,
            minimumAreaM2: 5, maximumAreaM2: 5000, reasons: [] },
          summary: { totalListings: count, medianPriceMdl: count ? 1000000 : null,
            averagePriceMdl: count ? 1000000 : null, priceQ1Mdl: null, priceQ3Mdl: null,
            medianAreaM2: count ? 50 : null, medianPricePerM2Mdl: count ? 20000 : null },
          completeness: [], outliers: [], scatter: [], timeSeries: [], geoPoints: [],
          priceHistogram: [], areaHistogram: [], byRegion: [], byRooms: [], byOfferType: [], byPropertyType: [],
          pricePerM2ByRooms: [], pricePerM2ByRegion: [],
          correlations: { minimumSampleSize: 5, fields: [], cells: [] },
          priceChanges: { listingsWithHistory: count, changedListings: 0, decreasedListings: 0,
            increasedListings: 0, largestDecreasePercent: null, largestIncreasePercent: null, medianChangePercent: null },
        }
        else if (req.url.includes('/data-intelligence/overview')) value = {
          snapshots: count, lifecycleEvents: count, physicalObjects: count, duplicateGroups: 0,
          featureRows: count, geoRows: count, latestDatasetProfile: null,
        }
        else {
          res.statusCode = 404
          value = { message: 'Synthetic fixture route absent' }
        }
        res.end(JSON.stringify(value))
      })
    },
  }],
})
await server.listen()
console.log('SYNTHETIC_RESEARCH_UI http://127.0.0.1:41749 mode normal; all API requests intercepted')
setTimeout(async () => { await server.close(); process.exit(0) }, 300000)
