import express from 'express'

import Customer from '../models/Customer.js'
import Product from '../models/Product.js'
import { notifyRegularCustomers } from '../services/notificationService.js'
import { notifyPushCustomers } from '../services/pushService.js'

const router = express.Router()

router.post('/products/:itemId', async (request, response) => {
  const storeId = request.auth.storeId
  const itemId = request.params.itemId
  const discountPercent = Number(request.body.discountPercent)

  if (!Number.isFinite(discountPercent) || discountPercent < 0 || discountPercent > 100) {
    return response.status(400).json({ error: 'discountPercent must be between 0 and 100' })
  }

  try {
    const product = await Product.findOneAndUpdate(
      { storeId, itemId },
      { $set: {
        discountPercent,
        discountStartsAt: request.body.startsAt ? new Date(request.body.startsAt) : new Date(),
        discountEndsAt: request.body.endsAt ? new Date(request.body.endsAt) : null,
      } },
      { new: true, upsert: true, setDefaultsOnInsert: true },
    )

    let email = { notified: 0, skipped: 'discount notification disabled' }
    let push = { notified: 0, skipped: 'discount notification disabled' }
    if (discountPercent > 0) {
      const customers = await Customer.find({ storeId, followedItemIds: itemId }).lean()
      email = await notifyRegularCustomers(customers, product, discountPercent)
      push = await notifyPushCustomers(customers, {
        title: 'Limited-time discount',
        body: `${product.itemName} is now ${discountPercent}% off.`,
        itemId,
        discountPercent,
        url: `${process.env.CLIENT_ORIGIN || 'http://127.0.0.1:5173'}/subscribe?storeId=${encodeURIComponent(storeId)}&itemId=${encodeURIComponent(itemId)}`,
      })
    }

    return response.json({ product, notifications: { email, push } })
  } catch (error) {
    return response.status(503).json({ error: 'Database unavailable', details: error.message })
  }
})

export default router
