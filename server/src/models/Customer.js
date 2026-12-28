import mongoose from 'mongoose'

const customerSchema = new mongoose.Schema({
  storeId: { type: String, required: true, index: true },
  name: { type: String, trim: true },
  email: { type: String, lowercase: true, trim: true },
  phone: { type: String, trim: true },
  optedInEmail: { type: Boolean, default: false },
  optedInPush: { type: Boolean, default: false },
  followedItemIds: [{ type: String, trim: true }],
  pushSubscriptions: [{
    endpoint: { type: String, trim: true },
    expirationTime: { type: Number, default: null },
    keys: {
      p256dh: { type: String, trim: true },
      auth: { type: String, trim: true },
    },
  }],
}, { timestamps: true })

export default mongoose.models.Customer || mongoose.model('Customer', customerSchema)
