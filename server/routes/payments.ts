import express from 'express';
const router = express.Router();
import {
  createCheckout,
  verifyPayment,
  cancelSubscription,
  getSubscription
} from '../controllers/paymentsController';
import authMiddleware from '../middleware/auth';

// All payments routes are authenticated
router.post('/checkout', authMiddleware, createCheckout);
router.post('/verify', authMiddleware, verifyPayment);
router.post('/cancel', authMiddleware, cancelSubscription);
router.get('/subscription', authMiddleware, getSubscription);

export default router;
