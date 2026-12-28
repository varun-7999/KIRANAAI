import express from 'express'

import Customer from '../models/Customer.js'
import { authenticate } from '../middleware/authenticate.js'

const router = express.Router()

router.get('/push-config', (_request, response) => {
  response.json({
    enabled: Boolean(process.env.VAPID_PUBLIC_KEY && process.env.VAPID_PRIVATE_KEY && process.env.VAPID_SUBJECT),
    publicKey: process.env.VAPID_PUBLIC_KEY || null,
  })
})

router.post('/subscribe', async (request, response) => {
  const { storeId, itemId, name, email, optedInEmail, pushSubscription } = request.body
  const normalizedEmail = email?.trim().toLowerCase() || undefined
  const emailOptIn = Boolean(optedInEmail && normalizedEmail)
  const pushOptIn = Boolean(
    pushSubscription?.endpoint
    && pushSubscription?.keys?.p256dh
    && pushSubscription?.keys?.auth
  )

  if (!storeId || !itemId) {
    return response.status(400).json({ error: 'Store and product are required' })
  }
  if (optedInEmail && !normalizedEmail) {
    return response.status(400).json({ error: 'A valid email address is required for email alerts' })
  }
  if (!emailOptIn && !pushOptIn) {
    return response.status(400).json({ error: 'Choose email alerts or allow browser push notifications' })
  }

  try {
    const identifiers = []
    if (pushOptIn) identifiers.push({ 'pushSubscriptions.endpoint': pushSubscription.endpoint })
    if (normalizedEmail) identifiers.push({ email: normalizedEmail })

    const update = {
      $set: {
        name: name?.trim(),
        email: normalizedEmail,
        optedInEmail: emailOptIn,
      },
      $addToSet: {
        followedItemIds: itemId.trim(),
      },
    }
    if (pushOptIn) {
      update.$set.optedInPush = true
      update.$addToSet.pushSubscriptions = pushSubscription
    }

    const customer = await Customer.findOneAndUpdate(
      { storeId, $or: identifiers },
      update,
      { upsert: true, new: true, setDefaultsOnInsert: true },
    )
    return response.status(201).json({ subscribed: true, optedInEmail: customer.optedInEmail, optedInPush: customer.optedInPush })
  } catch {
    return response.status(503).json({ error: 'Could not save notification preferences' })
  }
})

router.use(authenticate)

router.post('/register', async (request, response) => {
  const storeId = request.auth.storeId
  if (!request.body.email && !request.body.phone) {
    return response.status(400).json({ error: 'Email or phone is required' })
  }

  try {
    const customer = await Customer.findOneAndUpdate(
      { storeId, $or: [
        ...(request.body.email ? [{ email: request.body.email.toLowerCase() }] : []),
        ...(request.body.phone ? [{ phone: request.body.phone }] : []),
      ] },
      { $set: {
        name: request.body.name,
        email: request.body.email?.toLowerCase(),
        phone: request.body.phone,
        optedInEmail: Boolean(request.body.optedInEmail),
        optedInPush: Boolean(request.body.optedInPush),
      }, $addToSet: { followedItemIds: { $each: request.body.followedItemIds || [] } } },
      { upsert: true, new: true, setDefaultsOnInsert: true },
    )
    return response.status(201).json(customer)
  } catch (error) {
    return response.status(503).json({ error: 'Database unavailable', details: error.message })
  }
})

export default router
