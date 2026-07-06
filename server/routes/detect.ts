import express from 'express';
const router = express.Router();
import multer from 'multer';
import { detectText, detectImage, detectImageUrl, detectVideo, detectFakeNews, getHistory, detectUrl } from '../controllers/detectController';
import authMiddleware from '../middleware/auth';
import { detectLimiter, videoLimiter } from '../middleware/rateLimit';

const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 100 * 1024 * 1024 }
});

// Text, image, news - standard rate limit (20/hour free)
router.post('/text', authMiddleware, detectLimiter, detectText);
router.post('/image', authMiddleware, detectLimiter, upload.single('image'), detectImage);
router.post('/image-url', authMiddleware, detectLimiter, detectImageUrl);
router.post('/fakenews', authMiddleware, detectLimiter, detectFakeNews);
router.post('/url', authMiddleware, detectLimiter, detectUrl);

// Video - stricter limit (5/hour free) - expensive to process
router.post('/video', authMiddleware, videoLimiter, upload.single('video'), detectVideo);

// History - no rate limit needed (just reading)
router.get('/history', authMiddleware, getHistory);

export default router;