import test from 'node:test'
import assert from 'node:assert/strict'

import { configuredJwtSecret } from '../middleware/authenticate.js'

test('authentication rejects a missing or placeholder JWT secret', () => {
  const original = process.env.JWT_SECRET
  delete process.env.JWT_SECRET
  assert.equal(configuredJwtSecret(), null)
  process.env.JWT_SECRET = 'replace-with-a-long-random-secret'
  assert.equal(configuredJwtSecret(), null)
  process.env.JWT_SECRET = 'short-secret'
  assert.equal(configuredJwtSecret(), null)
  if (original === undefined) delete process.env.JWT_SECRET
  else process.env.JWT_SECRET = original
})

test('authentication accepts a sufficiently long configured secret', () => {
  const original = process.env.JWT_SECRET
  process.env.JWT_SECRET = 'a'.repeat(64)
  assert.equal(configuredJwtSecret(), process.env.JWT_SECRET)
  if (original === undefined) delete process.env.JWT_SECRET
  else process.env.JWT_SECRET = original
})
