import dotenv from 'dotenv'
import mongoose from 'mongoose'
import dns from 'node:dns'

import SalesRecord from './models/SalesRecord.js'

dotenv.config()
dns.setServers((process.env.DNS_SERVERS || '8.8.8.8,1.1.1.1').split(',').map((server) => server.trim()).filter(Boolean))

try {
  await mongoose.connect(process.env.MONGODB_URI, { serverSelectionTimeoutMS: 10000 })
  const [summary] = await SalesRecord.aggregate([
    {
      $group: {
        _id: null,
        rows: { $sum: 1 },
        products: { $addToSet: '$itemId' },
        firstDate: { $min: '$date' },
        lastDate: { $max: '$date' },
        stores: { $addToSet: '$storeId' },
      },
    },
    {
      $project: {
        _id: 0,
        rows: 1,
        productCount: { $size: '$products' },
        storeCount: { $size: '$stores' },
        firstDate: 1,
        lastDate: 1,
      },
    },
  ])

  console.log(JSON.stringify(summary || { rows: 0, productCount: 0, storeCount: 0, firstDate: null, lastDate: null }))
} catch (error) {
  console.error(`Sales data audit failed: ${error.name}`)
  process.exitCode = 1
} finally {
  await mongoose.disconnect()
}
