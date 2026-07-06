import express from 'express';
const router = express.Router();
import { signup, login, getMe, getApiKey, generateApiKey } from '../controllers/authController';
import authMiddleware from '../middleware/auth';
import { authLimiter } from '../middleware/rateLimit';

// Auth routes with brute force protection
router.post('/signup', authLimiter, signup);
router.post('/login', authLimiter, login);
router.get('/me', authMiddleware, getMe);

// API Key Management routes
router.get('/api-key', authMiddleware, getApiKey);
router.post('/api-key', authMiddleware, generateApiKey);

export default router;