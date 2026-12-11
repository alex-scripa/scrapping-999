import assert from 'node:assert/strict'
import test from 'node:test'
import { useSortableRows } from '../src/utils/sortableTable.ts'

test('default direction is visible in data and the first click reverses it', () => {
  const { rows, sortBy, directionFor } = useSortableRows(
    () => [{ value: 1 }, { value: 3 }, { value: null }, { value: 2 }],
    { value: row => row.value },
    'value',
    'desc',
  )

  assert.equal(directionFor('value'), 'desc')
  assert.deepEqual(rows.value.map(row => row.value), [3, 2, 1, null])
  sortBy('value')
  assert.equal(directionFor('value'), 'asc')
  assert.deepEqual(rows.value.map(row => row.value), [1, 2, 3, null])
})

test('a new column starts ascending and nulls stay last in both directions', () => {
  const { rows, sortBy, directionFor } = useSortableRows(
    () => [{ value: 2, label: 'b' }, { value: null, label: 'a' }, { value: 1, label: null }],
    { value: row => row.value, label: row => row.label },
    'value',
    'desc',
  )

  sortBy('label')
  assert.equal(directionFor('label'), 'asc')
  assert.deepEqual(rows.value.map(row => row.label), ['a', 'b', null])
  sortBy('label')
  assert.equal(directionFor('label'), 'desc')
  assert.deepEqual(rows.value.map(row => row.label), ['b', 'a', null])
})

test('equal values keep their source order and unknown sort keys are ignored', () => {
  const { rows, sortBy, directionFor } = useSortableRows(
    () => [{ key: 'first', value: 5 }, { key: 'second', value: 5 }],
    { value: row => row.value },
    'value',
  )

  sortBy('missing')
  assert.equal(directionFor('value'), 'asc')
  assert.deepEqual(rows.value.map(row => row.key), ['first', 'second'])
})
