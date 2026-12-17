const integerFormatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 })
const decimalFormatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 })
const compactFormatter = new Intl.NumberFormat('ru-RU', { notation: 'compact', maximumFractionDigits: 1 })
const mdlFormatter = new Intl.NumberFormat('ru-RU', {
  style: 'currency',
  currency: 'MDL',
  maximumFractionDigits: 0,
})

export const formatInteger = (value: number | null | undefined) =>
  value === null || value === undefined ? '—' : integerFormatter.format(value)

export const formatDecimal = (value: number | null | undefined) =>
  value === null || value === undefined ? '—' : decimalFormatter.format(value)

export const formatMdl = (value: number | null | undefined) =>
  value === null || value === undefined ? '—' : mdlFormatter.format(value)

export const formatSourcePrice = (amount: number | null | undefined, currency: string | null | undefined) =>
  amount === null || amount === undefined ? '—' : `${decimalFormatter.format(amount)} ${currency || ''}`.trim()

export const formatCompact = (value: number | null | undefined) =>
  value === null || value === undefined ? '—' : compactFormatter.format(value)

export const formatPercent = (value: number | null | undefined) =>
  value === null || value === undefined ? '—' : `${decimalFormatter.format(value)}%`

export const formatDate = (value: string | null | undefined, withTime = true) => {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  }).format(date)
}

export const offerLabel = (value: string) =>
  ({
    SALE: 'Продажа',
    RENT_MONTHLY: 'Аренда помесячно',
    RENT_DAILY: 'Аренда посуточно',
    RENT_WEEKLY: 'Аренда понедельно',
    RENT_LONG_TERM: 'Долгосрочная аренда',
    RENT_OTHER: 'Другая аренда',
    UNKNOWN: 'Не определено',
  })[value] || value

export const propertyLabel = (value: string) =>
  ({ APARTMENT: 'Квартира', HOUSE: 'Дом' })[value] || value

export const statusLabel = (value: string) =>
  ({
    QUEUED: 'В очереди',
    RUNNING: 'Выполняется',
    CANCELLING: 'Останавливается',
    CANCELLED: 'Остановлено',
    SUCCESS: 'Завершено',
    SUCCEEDED: 'Готово',
    PARTIAL_SUCCESS: 'Частично',
    FAILED: 'Ошибка',
    PENDING: 'Ожидает',
    RETRY: 'Повтор',
    COMPLETED: 'Обработано',
    NOT_FOUND: 'Не найдено',
    SKIPPED_UNSUPPORTED_OFFER_TYPE: 'Пропущено',
    PROCESSING: 'Обрабатывается',
  })[value] || value
