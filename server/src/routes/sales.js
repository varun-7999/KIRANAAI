import { Readable } from 'node:stream'
import csvParser from 'csv-parser'
import express from 'express'
import multer from 'multer'

import Product from '../models/Product.js'
import SalesRecord from '../models/SalesRecord.js'

const router = express.Router()
const upload = multer({ storage: multer.memoryStorage(), limits: { fileSize: 5 * 1024 * 1024 } })

router.post('/upload', upload.single('file'), async (request, response) => {
  if (!request.file) {
    return response.status(400).json({ error: 'CSV file is required' })
  }

  const storeId = request.auth.storeId
  const rows = []

  await new Promise((resolve, reject) => {
    Readable.from(request.file.buffer)
      .pipe(csvParser({ mapHeaders: ({ header }) => header.trim().replace(/^\ufeff/, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '') }))
      .on('data', (row) => rows.push(row))
      .on('end', resolve)
      .on('error', reject)
  }).catch((error) => {
    response.status(400).json({ error: 'Could not parse CSV', details: error.message })
  })

  if (response.headersSent) return

  const headers = rows[0] ? Object.keys(rows[0]) : []
  const alias = (row, names) => names.map((name) => row[name]).find((value) => value !== undefined && value !== null && String(value).trim() !== '')
  const normalized = rows.map((row) => {
    const dateValue = alias(row, ['date', 'sales_date', 'invoice_date'])
    const itemId = alias(row, ['item_id', 'sku', 'product_id', 'stockcode', 'stock_code', 'product', 'item', 'id'])
    const itemName = alias(row, ['item_name', 'product_name', 'name', 'product', 'item'])
    const category = alias(row, ['category', 'product_category', 'type', 'department'])
    const unitsSold = alias(row, ['units_sold', 'quantity', 'qty', 'sales', 'units', 'units_sold_qty', 'sold'])
    const currentStock = alias(row, ['current_stock', 'stock', 'stock_quantity', 'opening_stock', 'inventory', 'closing_stock'])
    const isPerishable = alias(row, ['is_perishable', 'perishable'])

    let date = new Date(String(dateValue || ''))
    if (Number.isNaN(date.getTime()) && /^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$/.test(String(dateValue || '').trim())) {
      const [day, month, year] = String(dateValue).trim().split(/[/-]/)
      date = new Date(`${year.length === 2 ? `20${year}` : year}-${month.padStart(2, '0')}-${day.padStart(2, '0')}T00:00:00Z`)
    }

    return {
    storeId,
    date,
    itemId: String(itemId || '').trim(),
    itemName: String(itemName || '').trim(),
    category: String(category || '').trim(),
    unitsSold: Math.max(0, Number(unitsSold) || 0),
    currentStock: Math.max(0, Number(currentStock) || 0),
    isPerishable: ['true', '1', 'yes', 'y'].includes(String(isPerishable ?? '').toLowerCase()),
    zeroType: Number(unitsSold) === 0
      ? (Number(currentStock) === 0 ? 'stockout-censored' : 'genuine')
      : undefined,
    }
  }).filter((row) => !Number.isNaN(row.date.getTime()) && row.itemId)

  if (rows.length > 0 && normalized.length === 0) {
    return response.status(400).json({
      error: 'CSV contains no valid sales rows',
      details: `Detected headers: ${headers.join(', ') || 'none'}. Required data: date, item_id/SKU, item_name/product name, category, units_sold/quantity, and current_stock/stock.`,
    })
  }

  try {
    await SalesRecord.bulkWrite(normalized.map((row) => ({
      updateOne: {
        filter: { storeId, itemId: row.itemId, date: row.date },
        update: { $set: row },
        upsert: true,
      },
    })))

    for (const row of normalized) {
      await Product.findOneAndUpdate(
        { storeId, itemId: row.itemId },
        { $set: {
          itemName: row.itemName,
          category: row.category,
          currentStock: row.currentStock,
          isPerishable: row.isPerishable,
        } },
        { upsert: true, setDefaultsOnInsert: true },
      )
    }

    return response.status(201).json({ imported: normalized.length, rejected: rows.length - normalized.length, storeId })
  } catch (error) {
    return response.status(503).json({ error: 'Database unavailable', details: error.message })
  }
})

router.post('/manual', async (request, response) => {
  const storeId = request.auth.storeId
  const row = {
    storeId,
    date: new Date(request.body.date),
    itemId: String(request.body.itemId || '').trim(),
    itemName: String(request.body.itemName || '').trim(),
    category: String(request.body.category || '').trim(),
    unitsSold: Math.max(0, Number(request.body.unitsSold) || 0),
    currentStock: Math.max(0, Number(request.body.currentStock) || 0),
    isPerishable: Boolean(request.body.isPerishable),
    zeroType: Number(request.body.unitsSold) === 0
      ? (Number(request.body.currentStock) === 0 ? 'stockout-censored' : 'genuine')
      : undefined,
  }

  if (!row.itemId || !row.itemName || !row.category || Number.isNaN(row.date.getTime())) {
    return response.status(400).json({ error: 'itemId, itemName, category, and date are required' })
  }

  try {
    await SalesRecord.findOneAndUpdate(
      { storeId, itemId: row.itemId, date: row.date },
      { $set: row },
      { upsert: true, setDefaultsOnInsert: true },
    )
    await Product.findOneAndUpdate(
      { storeId, itemId: row.itemId },
      { $set: { itemName: row.itemName, category: row.category, currentStock: row.currentStock, isPerishable: row.isPerishable } },
      { upsert: true, setDefaultsOnInsert: true },
    )
    return response.status(201).json(row)
  } catch (error) {
    return response.status(503).json({ error: 'Database unavailable', details: error.message })
  }
})

export default router
