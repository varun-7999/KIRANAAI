import mongoose from 'mongoose'

const productSchema = new mongoose.Schema({
  storeId: { type: String, required: true, index: true },
  itemId: { type: String, required: true, trim: true },
  itemName: { type: String, required: true, trim: true },
  category: { type: String, required: true, trim: true },
  currentStock: { type: Number, required: true, min: 0, default: 0 },
  isPerishable: { type: Boolean, default: false },
  regularPrice: { type: Number, min: 0 },
  discountPercent: { type: Number, min: 0, max: 100, default: 0 },
  discountStartsAt: Date,
  discountEndsAt: Date,
  lastAutoOfferAt: Date,
}, { timestamps: true })

productSchema.index({ storeId: 1, itemId: 1 }, { unique: true })

export default mongoose.models.Product || mongoose.model('Product', productSchema)
