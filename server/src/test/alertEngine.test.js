import test from 'node:test'
import assert from 'node:assert/strict'

import { buildAlert } from '../services/alertEngine.js'

test('forecast above stock produces RED restock alert', () => {
  const alert = buildAlert({ predictedDemand: 30, currentStock: 10, isPerishable: false, itemName: 'Milk' })
  assert.equal(alert.severity, 'RED')
  assert.equal(alert.orderQuantity, 20)
})

test('excess perishable stock produces YELLOW risk alert', () => {
  const alert = buildAlert({ predictedDemand: 10, currentStock: 13, isPerishable: true, itemName: 'Milk' })
  assert.equal(alert.severity, 'YELLOW')
})

test('matching stock produces GREEN alert', () => {
  const alert = buildAlert({ predictedDemand: 10, currentStock: 11, isPerishable: false, itemName: 'Tea' })
  assert.equal(alert.severity, 'GREEN')
})
