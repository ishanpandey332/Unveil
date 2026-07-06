import express from 'express';
const router = express.Router();
import { createCheckout, createPortal, getSubscription, handleWebhook } from '../controllers/stripeController';
import authMiddleware from '../middleware/auth';

// Webhook needs raw body (before JSON parsing)
router.post('/webhook', express.raw({ type: 'application/json' }), handleWebhook);

// Protected routes
router.post('/checkout', authMiddleware, createCheckout);
router.post('/portal', authMiddleware, createPortal);
router.get('/subscription', authMiddleware, getSubscription);

export default router;
