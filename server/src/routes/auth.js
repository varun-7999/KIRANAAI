import bcrypt from 'bcryptjs'
import express from 'express'
import jwt from 'jsonwebtoken'

import User from '../models/User.js'
import { configuredJwtSecret } from '../middleware/authenticate.js'

const router = express.Router()

function issueSession(user) {
  const secret = configuredJwtSecret()
  if (!secret) return null
  const storeId = user._id.toString()
  return {
    token: jwt.sign({ storeId }, secret, { subject: storeId, expiresIn: '7d' }),
    user: {
      id: storeId,
      name: user.name,
      email: user.email,
      storeName: user.storeName || '',
      location: user.location || '',
    },
  }
}

router.post('/register', async (request, response) => {
  const { name, email, password, storeName, location } = request.body
  if (!name?.trim() || !email?.trim() || typeof password !== 'string' || password.length < 12) {
    return response.status(400).json({ error: 'Name, email, and a password of at least 12 characters are required' })
  }

  const secret = configuredJwtSecret()
  if (!secret) return response.status(503).json({ error: 'Authentication is not configured. Set a strong JWT_SECRET.' })

  try {
    const normalizedEmail = email.trim().toLowerCase()
    const passwordHash = await bcrypt.hash(password, 12)
    const user = await User.create({
      name: name.trim(),
      email: normalizedEmail,
      passwordHash,
      storeName: storeName?.trim(),
      location: location?.trim(),
    })
    return response.status(201).json(issueSession(user))
  } catch (error) {
    if (error.code === 11000) return response.status(409).json({ error: 'An account with this email already exists' })
    return response.status(503).json({ error: 'Could not create retailer account' })
  }
})

router.post('/login', async (request, response) => {
  const { email, password } = request.body
  if (!email?.trim() || typeof password !== 'string') {
    return response.status(400).json({ error: 'Email and password are required' })
  }

  if (!configuredJwtSecret()) {
    return response.status(503).json({ error: 'Authentication is not configured. Set a strong JWT_SECRET.' })
  }

  try {
    const user = await User.findOne({ email: email.trim().toLowerCase() })
    if (!user || !(await bcrypt.compare(password, user.passwordHash))) {
      return response.status(401).json({ error: 'Invalid email or password' })
    }
    return response.json(issueSession(user))
  } catch {
    return response.status(503).json({ error: 'Could not sign in at this time' })
  }
})

export default router
