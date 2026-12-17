import { createApp, defineComponent, h } from 'vue'
import SortableHeader from '../../src/components/SortableHeader.vue'
import { useSortableRows } from '../../src/utils/sortableTable'
import '../../src/style.css'

const Harness = defineComponent({
  setup() {
    const { rows, sortBy, directionFor } = useSortableRows(
      () => [
        { id: 'gamma', label: 'Гамма', score: 7 },
        { id: 'alpha', label: 'Альфа', score: 7 },
        { id: 'missing', label: null, score: null },
        { id: 'beta', label: 'Бета', score: 3 },
      ],
      { label: row => row.label, score: row => row.score },
      'score',
      'desc',
    )

    return () => h('main', [
      h('p', { id: 'default-sort' }, 'Порядок по умолчанию: оценка ↓'),
      h('table', { 'data-testid': 'sort-harness' }, [
        h('caption', 'Синтетическая таблица для проверки клавиатуры и сортировки'),
        h('thead', [h('tr', [
          h(SortableHeader, { label: 'Оценка', direction: directionFor('score'), onSort: () => sortBy('score') }),
          h(SortableHeader, { label: 'Название', direction: directionFor('label'), onSort: () => sortBy('label') }),
        ])]),
        h('tbody', rows.value.map(row => h('tr', { key: row.id, 'data-row-id': row.id }, [
          h('td', row.score === null ? '—' : String(row.score)),
          h('td', row.label || '—'),
        ]))),
      ]),
    ])
  },
})

createApp(Harness).mount('#app')
