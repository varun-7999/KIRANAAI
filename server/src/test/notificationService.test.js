import test from 'node:test'
import assert from 'node:assert/strict'

import { notifyRegularCustomers } from '../services/notificationService.js'

test('notification fallback reports no eligible customer as skipped', async () => {
  const result = await notifyRegularCustomers([], { itemId: 'ITM01', itemName: 'Milk' }, 10)
  assert.equal(result.notified, 0)
  assert.equal(result.skipped, 'no eligible opted-in customers')
})

test('notification fallback reports SMTP not configured for eligible customer', async () => {
  delete process.env.SMTP_HOST
  const result = await notifyRegularCustomers([
    { optedInEmail: true, email: 'customer@example.com', followedItemIds: ['ITM01'] },
  ], { itemId: 'ITM01', itemName: 'Milk' }, 10)
  assert.equal(result.notified, 0)
  assert.equal(result.skipped, 'SMTP is not configured')
})
