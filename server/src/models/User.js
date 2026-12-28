import mongoose from 'mongoose'

const userSchema = new mongoose.Schema({
  name: { type: String, required: true, trim: true },
  email: { type: String, required: true, unique: true, lowercase: true, trim: true },
  passwordHash: { type: String, required: true },
  storeName: { type: String, trim: true },
  location: { type: String, trim: true },
  role: { type: String, enum: ['retailer', 'admin'], default: 'retailer' },
}, { timestamps: true })

export default mongoose.models.User || mongoose.model('User', userSchema)
