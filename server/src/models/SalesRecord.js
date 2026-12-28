import mongoose from 'mongoose'

const salesRecordSchema = new mongoose.Schema({
  storeId: { type: String, required: true, index: true },
  date: { type: Date, required: true, index: true },
  itemId: { type: String, required: true, trim: true },
  itemName: { type: String, required: true, trim: true },
  category: { type: String, required: true, trim: true },
  unitsSold: { type: Number, required: true, min: 0 },
  currentStock: { type: Number, required: true, min: 0, default: 0 },
  isPerishable: { type: Boolean, default: false },
  zeroType: { type: String, enum: ['genuine', 'stockout-censored', 'unlogged'], default: 'genuine' },
}, { timestamps: true })

salesRecordSchema.index({ storeId: 1, itemId: 1, date: 1 }, { unique: true })

export default mongoose.models.SalesRecord || mongoose.model('SalesRecord', salesRecordSchema)
