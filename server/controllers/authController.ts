import { Request, Response } from 'express';
import prisma from '../config/prisma';
import bcrypt from 'bcrypt';
import jwt from 'jsonwebtoken';
import crypto from 'crypto';

export const signup = async (req: Request, res: Response): Promise<any> => {
  const { name, email, password } = req.body;
  try {
    const existingUser = await prisma.profile.findUnique({ where: { email } });
    if (existingUser) {
      return res.status(400).json({ error: 'User already exists' });
    }

    const hashedPassword = await bcrypt.hash(password, 10);

    const user = await prisma.profile.create({
      data: {
        name,
        email,
        password: hashedPassword
      }
    });

    const token = jwt.sign(
      { id: user.id, email: user.email },
      process.env.JWT_SECRET as string,
      { expiresIn: '7d' }
    );

    // Don't send password in response
    const { password: _, ...userWithoutPassword } = user;
    return res.json({ token, user: userWithoutPassword });
  } catch (err: any) {
    console.error("========== SIGNUP ERROR ==========");
    console.error(err);
    console.error("==================================");

    return res.status(500).json({
      error: err.message,
    });
  }
};

export const login = async (req: Request, res: Response): Promise<any> => {
  const { email, password } = req.body;
  try {
    const user = await prisma.profile.findUnique({ where: { email } });

    if (!user || !user.password) {
      return res.status(400).json({ error: 'Invalid credentials' });
    }

    const isMatch = await bcrypt.compare(password, user.password);
    if (!isMatch) {
      return res.status(400).json({ error: 'Invalid credentials' });
    }

    const token = jwt.sign(
      { id: user.id, email: user.email },
      process.env.JWT_SECRET as string,
      { expiresIn: '7d' }
    );

    const { password: _, ...userWithoutPassword } = user;
    return res.json({ token, user: userWithoutPassword });
  } catch (err) {
    console.error('Login error:', err);
    return res.status(500).json({ error: 'Server error' });
  }
};

export const getMe = async (req: Request, res: Response): Promise<any> => {
  try {
    const user = await prisma.profile.findUnique({
      where: { id: req.user?.id }
    });
    if (!user) {
      return res.status(404).json({ error: 'User not found' });
    }
    const { password: _, ...userWithoutPassword } = user;
    return res.json(userWithoutPassword);
  } catch (err) {
    console.error('getMe error:', err);
    return res.status(500).json({ error: 'Server error' });
  }
};

export const getApiKey = async (req: Request, res: Response): Promise<any> => {
  try {
    const user = await prisma.profile.findUnique({
      where: { id: req.user?.id },
      select: { api_key: true }
    });
    return res.json({ apiKey: user?.api_key || null });
  } catch (err) {
    console.error('getApiKey error:', err);
    return res.status(500).json({ error: 'Server error' });
  }
};

export const generateApiKey = async (req: Request, res: Response): Promise<any> => {
  try {
    const newApiKey = 'uv_live_' + crypto.randomBytes(24).toString('hex');
    await prisma.profile.update({
      where: { id: req.user?.id },
      data: { api_key: newApiKey }
    });
    return res.json({ apiKey: newApiKey });
  } catch (err) {
    console.error('generateApiKey error:', err);
    return res.status(500).json({ error: 'Server error' });
  }
};
