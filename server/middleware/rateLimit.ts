import rateLimit from 'express-rate-limit';
import prisma from '../config/prisma';
import { getTierLimits } from '../config/pricing';
import { Request } from 'express';

interface CacheEntry {
  tier: string;
  timestamp: number;
}

// Cache for user subscription status (5 min TTL)
const subscriptionCache = new Map<string, CacheEntry>();
const CACHE_TTL = 5 * 60 * 1000;

export async function getUserTier(userId?: string): Promise<string> {
  if (!userId) return 'free';

  // Check cache first
  const cached = subscriptionCache.get(userId);
  if (cached && Date.now() - cached.timestamp < CACHE_TTL) {
    return cached.tier;
  }

  try {
    const data = await prisma.profile.findUnique({
      where: { id: userId },
      select: { subscription_tier: true, subscription_status: true }
    });

    const tier = data?.subscription_status === 'active' ? (data.subscription_tier || 'free') : 'free';

    // Update cache
    subscriptionCache.set(userId, { tier, timestamp: Date.now() });

    return tier;
  } catch (err: any) {
    console.log('Error fetching user tier:', err.message);
    return 'free';
  }
}

// Global rate limit - prevents DDoS
export const globalLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 100, // 100 requests per 15 min per IP
  message: { error: 'Too many requests, please try again later' },
  standardHeaders: true,
  legacyHeaders: false,
});

// Detection endpoints - tier-based limits (keyed by user ID only)
export const detectLimiter = rateLimit({
  windowMs: 60 * 60 * 1000, // 1 hour
  max: async (req: Request) => {
    const tier = await getUserTier(req.user?.id);
    const limits = getTierLimits(tier);
    return limits.scansPerHour === -1 ? 10000 : limits.scansPerHour;
  },
  message: { error: 'Scan limit reached. Upgrade to Pro for more scans.' },
  standardHeaders: true,
  legacyHeaders: false,
  keyGenerator: (req: Request) => req.user?.id || 'anonymous',
});

// Video detection - extra strict (expensive to process)
export const videoLimiter = rateLimit({
  windowMs: 60 * 60 * 1000, // 1 hour
  max: async (req: Request) => {
    const tier = await getUserTier(req.user?.id);
    const limits = getTierLimits(tier);
    return limits.videoScansPerHour === -1 ? 1000 : limits.videoScansPerHour;
  },
  message: { error: 'Video scan limit reached. Upgrade to Pro for more scans.' },
  standardHeaders: true,
  legacyHeaders: false,
  keyGenerator: (req: Request) => req.user?.id || 'anonymous',
});

// Auth endpoints - prevent brute force
export const authLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 10, // 10 login attempts per 15 min
  message: { error: 'Too many login attempts, please try again later' },
  standardHeaders: true,
  legacyHeaders: false,
});
