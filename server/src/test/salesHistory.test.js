import test from 'node:test'
import assert from 'node:assert/strict'

import { buildForecastItems } from '../services/salesHistory.js'

test('forecast history preserves all rows and fills missing calendar dates with zero', () => {
  const records = [
    { itemId: 'A1', itemName: 'Milk', category: 'Dairy', currentStock: 8, isPerishable: true, date: new Date('2026-11-01T00:00:00Z'), unitsSold: 4 },
    { itemId: 'A1', itemName: 'Milk', category: 'Dairy', currentStock: 6, isPerishable: true, date: new Date('2026-11-03T00:00:00Z'), unitsSold: 3 },
  ]

  const [item] = buildForecastItems(records)

  assert.deepEqual(item.history, [
    { date: '2026-11-01', units_sold: 4 },
    { date: '2026-11-02', units_sold: 0, zero_type: 'unlogged' },
    { date: '2026-11-03', units_sold: 3 },
  ])
  assert.equal(item.current_stock, 6)
})
