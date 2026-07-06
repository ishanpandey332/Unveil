import { Request, Response, NextFunction } from 'express';
import jwt from 'jsonwebtoken';
import prisma from '../config/prisma';

const authMiddleware = async (req: Request, res: Response, next: NextFunction): Promise<any> => {
  // 1. Check for API key in headers first
  const apiKey = req.headers['x-api-key'] as string | undefined;
  
  if (apiKey) {
    try {
      const profile = await prisma.profile.findFirst({
        where: { api_key: apiKey },
        select: { id: true, email: true, subscription_tier: true }
      });

      if (!profile) {
        return res.status(401).json({ error: 'Invalid API Key' });
      }

      req.user = {
        id: profile.id,
        email: profile.email,
        subscription_tier: profile.subscription_tier
      };
      return next();
    } catch (dbErr: any) {
      console.error('API key auth database error:', dbErr.message);
      return res.status(500).json({ error: 'Authentication service error' });
    }
  }

  // 2. Fall back to standard JWT token
  const token = req.headers.authorization?.split(' ')[1];
  if (!token) return res.status(401).json({ error: 'No token or API Key provided' });

  try {
    const decoded = jwt.verify(token, process.env.JWT_SECRET as string);
    req.user = decoded;
    return next();
  } catch (err) {
    return res.status(401).json({ error: 'Invalid token' });
  }
};

export default authMiddleware;
