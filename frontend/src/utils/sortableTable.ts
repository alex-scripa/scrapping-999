import { computed, ref } from 'vue'

export type SortDirection = 'asc' | 'desc'
type SortValue = string | number | boolean | Date | null | undefined

const collator = new Intl.Collator('ru', { numeric: true, sensitivity: 'base' })

function compareValues(left: SortValue, right: SortValue): number {
  if (left === null || left === undefined) return right === null || right === undefined ? 0 : 1
  if (right === null || right === undefined) return -1
  if (left instanceof Date) left = left.getTime()
  if (right instanceof Date) right = right.getTime()
  if (typeof left === 'number' && typeof right === 'number') return left - right
  if (typeof left === 'boolean' && typeof right === 'boolean') return Number(left) - Number(right)
  return collator.compare(String(left), String(right))
}

export function useSortableRows<T>(
  sourceRows: () => readonly T[],
  columns: Record<string, (row: T) => SortValue>,
  defaultKey: string,
  defaultDirection: SortDirection = 'asc',
) {
  const sortKey = ref(defaultKey)
  const sortDirection = ref<SortDirection>(defaultDirection)

  const rows = computed(() => {
    const getValue = columns[sortKey.value]
    if (!getValue) return [...sourceRows()]
    const direction = sortDirection.value === 'asc' ? 1 : -1
    return [...sourceRows()].sort((left, right) => {
      const leftValue = getValue(left)
      const rightValue = getValue(right)
      const leftMissing = leftValue === null || leftValue === undefined
      const rightMissing = rightValue === null || rightValue === undefined
      if (leftMissing || rightMissing) return compareValues(leftValue, rightValue)
      return compareValues(leftValue, rightValue) * direction
    })
  })

  function sortBy(key: string) {
    if (!columns[key]) return
    if (sortKey.value === key) sortDirection.value = sortDirection.value === 'asc' ? 'desc' : 'asc'
    else {
      sortKey.value = key
      sortDirection.value = 'asc'
    }
  }

  function directionFor(key: string): SortDirection | null {
    return sortKey.value === key ? sortDirection.value : null
  }

  return { rows, sortKey, sortDirection, sortBy, directionFor }
}
