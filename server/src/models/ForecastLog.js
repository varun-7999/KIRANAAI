import mongoose from 'mongoose'

const forecastLogSchema = new mongoose.Schema({
  storeId: { type: String, required: true, index: true },
  generatedAt: { type: Date, required: true, default: Date.now },
  horizonDays: { type: Number, enum: [7, 14, 30], default: 7 },
  modelUsed: { type: String, trim: true },
  predictions: { type: Array, default: [] },
}, { timestamps: true })

export default mongoose.models.ForecastLog || mongoose.model('ForecastLog', forecastLogSchema)
