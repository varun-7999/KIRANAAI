import axios from 'axios'
import express from 'express'

import Customer from '../models/Customer.js'
import ForecastLog from '../models/ForecastLog.js'
import Product from '../models/Product.js'
import SalesRecord from '../models/SalesRecord.js'
import { buildAlert } from '../services/alertEngine.js'
import { notifyRegularCustomers } from '../services/notificationService.js'
import { notifyPushCustomers } from '../services/pushService.js'
import { buildForecastItems } from '../services/salesHistory.js'

const router = express.Router()

router.post('/generate', async (request, response) => {
  const storeId = request.auth.storeId
  const horizonDays = [7, 14, 30].includes(Number(request.body.horizonDays)) ? Number(request.body.horizonDays) : 7

  let records
  try {
    records = await SalesRecord.find({ storeId })
      .sort({ date: 1, itemId: 1 })
      .lean()
  } catch (error) {
    return response.status(503).json({ error: 'Database unavailable', details: error.message })
  }

  if (records.length === 0) {
    return response.status(400).json({ error: 'No sales records found. Upload a CSV or add manual sales first.' })
  }

  const items = buildForecastItems(records)

  try {
    const mlResponse = await axios.post(
      `${process.env.ML_SERVICE_URL || 'http://127.0.0.1:8000'}/predict`,
      { store_id: storeId, location: request.body.location || 'Bhopal, IN', horizon_days: horizonDays, items },
      { timeout: 10000 },
    )

    const alerts = mlResponse.data.predictions.map((prediction) => {
      const item = items.find((candidate) => candidate.item_id === prediction.item_id)
      const historyValues = item.history.map((point) => Number(point.units_sold) || 0)
      const averageDailyDemand = historyValues.length
        ? historyValues.reduce((total, value) => total + value, 0) / historyValues.length
        : prediction.predicted_horizon_demand / horizonDays
      const demandMean = averageDailyDemand
      const dailyDemandStd = historyValues.length
        ? Math.sqrt(historyValues.reduce((total, value) => total + ((value - demandMean) ** 2), 0) / historyValues.length)
        : 0
      const monthlyDemand = prediction.weekly_forecast
        ? Object.values(prediction.weekly_forecast).reduce((total, value) => total + value, 0)
        : prediction.predicted_horizon_demand * (30 / horizonDays)
      const alert = buildAlert({
        predictedDemand: prediction.predicted_horizon_demand ?? prediction.predicted_7d_demand,
        currentStock: item.current_stock,
        isPerishable: item.is_perishable,
        itemName: records.find((record) => record.itemId === prediction.item_id)?.itemName || prediction.item_id,
        category: item.category,
        leadTimeDays: prediction.lead_time_days,
        dailyDemandStd,
        averageDailyDemand,
        monthlyDemand,
        rainRisk: prediction.weather_rain_risk,
        contextReasons: prediction.context_reasons || [],
        categoryTier: prediction.category_tier,
      })
      return { ...alert, itemId: item.item_id }
    })

    const dataQuality = {
      genuineZeroDays: 0,
      stockoutCensoredDays: 0,
      missingUnloggedDays: 0,
    }
    for (const item of items) {
      for (const point of item.history) {
        if (point.zero_type === 'stockout-censored') dataQuality.stockoutCensoredDays += 1
        else if (point.zero_type === 'unlogged') dataQuality.missingUnloggedDays += 1
        else if (point.zero_type === 'genuine') dataQuality.genuineZeroDays += 1
      }
    }

    await ForecastLog.create({
      storeId,
      horizonDays,
      modelUsed: mlResponse.data.predictions.map((prediction) => prediction.model_used).join(', '),
      predictions: mlResponse.data.predictions.map((prediction, index) => ({ ...prediction, alert: alerts[index] })),
    })

    const automaticOffers = []
    for (let index = 0; index < alerts.length; index += 1) {
      const alert = alerts[index]
      if (alert.severity !== 'YELLOW') continue

      const prediction = mlResponse.data.predictions[index]
      const item = items.find((candidate) => candidate.item_id === prediction.item_id)
      const now = new Date()
      const discountEndsAt = new Date(now.getTime() + 24 * 60 * 60 * 1000)

      const existingProduct = await Product.findOne({ storeId, itemId: item.item_id }).lean()
      if (existingProduct?.discountEndsAt && new Date(existingProduct.discountEndsAt) > now && existingProduct.lastAutoOfferAt) {
        continue
      }

      const product = await Product.findOneAndUpdate(
        { storeId, itemId: item.item_id },
        { $set: {
          itemName: alert.itemName,
          category: item.category,
          currentStock: item.current_stock,
          isPerishable: item.is_perishable,
          discountPercent: alert.recommendedDiscountPct || 10,
          discountStartsAt: now,
          discountEndsAt,
          lastAutoOfferAt: now,
        } },
        { new: true, upsert: true, setDefaultsOnInsert: true },
      )

      const customers = await Customer.find({ storeId, followedItemIds: item.item_id }).lean()
      const discountPercent = alert.recommendedDiscountPct || 10
      automaticOffers.push({
        itemId: item.item_id,
        discountPercent,
        discountEndsAt,
        email: await notifyRegularCustomers(customers, product, discountPercent),
        push: await notifyPushCustomers(customers, {
          title: alert.title === 'Overstock promo' ? 'Overstock promotion' : 'Perishable item discount',
          body: `${alert.itemName} is now ${discountPercent}% off for a limited time.`,
          itemId: item.item_id,
          discountPercent,
          url: `${process.env.CLIENT_ORIGIN || 'http://127.0.0.1:5173'}/subscribe?storeId=${encodeURIComponent(storeId)}&itemId=${encodeURIComponent(item.item_id)}`,
        }),
      })
    }

    return response.json({ ...mlResponse.data, alerts, automaticOffers, dataQuality })
  } catch (error) {
    return response.status(502).json({
      error: 'ML forecasting service unavailable',
      details: error.response?.data || error.message,
    })
  }
})

export default router
