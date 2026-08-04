import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
dotenv.config();
console.log("DATABASE_URL =", process.env.DATABASE_URL);
import authRoutes from './routes/auth';
import detectRoutes from './routes/detect';
import stripeRoutes from './routes/stripe';
import paymentsRoutes from './routes/payments';
import { globalLimiter } from './middleware/rateLimit';
import prisma from './config/prisma';



const app = express();

// Trust proxy headers for accurate rate limiting
app.set('trust proxy', 1);

// Stripe webhook needs raw body - must come before other middleware
app.use('/api/stripe/webhook', express.raw({ type: 'application/json' }));

// Security middleware
app.use(cors());
app.use(globalLimiter); // Apply global rate limit to all routes
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true, limit: '10mb' }));

app.use('/api/auth', authRoutes);
app.use('/api/detect', detectRoutes);
app.use('/api/stripe', stripeRoutes);
app.use('/api/payments', paymentsRoutes);

app.get('/', (req, res) => {
  res.json({ message: 'Unveil API is running 🚀' });
});

const PORT = process.env.PORT || 5000;
app.listen(PORT, () => {
  console.log(`✅ Server running on port ${PORT}`);
});

// Add this temporarily after app is created
prisma.profile.count().then(() => {
  console.log('✅ Prisma connected!');
}).catch((error: any) => {
  console.log('❌ Prisma error:', error.message);
});