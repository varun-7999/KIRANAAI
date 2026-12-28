import cors from 'cors'
import dotenv from 'dotenv'
import dns from 'node:dns'
import express from 'express'
import helmet from 'helmet'
import mongoose from 'mongoose'
import rateLimit from 'express-rate-limit'

import salesRoutes from './routes/sales.js'
import forecastRoutes from './routes/forecasts.js'
import customerRoutes from './routes/customers.js'
import discountRoutes from './routes/discounts.js'
import authRoutes from './routes/auth.js'
import { authenticate } from './middleware/authenticate.js'

dotenv.config()

const dnsServers = (process.env.DNS_SERVERS || '8.8.8.8,1.1.1.1')
  .split(',')
  .map((server) => server.trim())
  .filter(Boolean)

if (dnsServers.length > 0) {
  dns.setServers(dnsServers)
}

const app = express()
const port = Number(process.env.PORT || 5000)

app.use(helmet())
app.use(cors())
app.use(express.json({ limit: '2mb' }))
app.use(rateLimit({ windowMs: 15 * 60 * 1000, limit: 300 }))

app.get('/api/health', (_request, response) => {
  response.json({
    status: 'ok',
    service: 'server',
    database: mongoose.connection.readyState === 1 ? 'connected' : 'disconnected',
  })
})

app.use('/api/auth', authRoutes)
app.use('/api/sales', authenticate, salesRoutes)
app.use('/api/forecasts', authenticate, forecastRoutes)
app.use('/api/customers', customerRoutes)
app.use('/api/discounts', authenticate, discountRoutes)

app.use((_request, response) => {
  response.status(404).json({ error: 'API route not found' })
})

const mongoUri = process.env.MONGODB_URI || 'mongodb://127.0.0.1:27017/kirana_ai'
mongoose.connect(mongoUri, { serverSelectionTimeoutMS: 3000 }).catch((error) => {
  console.warn(`MongoDB unavailable: ${error.message}`)
})

if (process.env.NODE_ENV !== 'test') {
  app.listen(port, () => {
    console.log(`KiranaAI server listening on port ${port}`)
  })
}

export default app
