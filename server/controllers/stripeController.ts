import { Request, Response } from 'express';
import prisma from '../config/prisma';
import { TIERS, getTierByPriceId } from '../config/pricing';
import Stripe from 'stripe';

// Initialize Stripe only if API key is provided
const stripe = process.env.STRIPE_SECRET_KEY
  ? new Stripe(process.env.STRIPE_SECRET_KEY, {
      apiVersion: '2025-02-24.acacia' as any // Or use appropriate version
    })
  : null;

const FRONTEND_URL = process.env.FRONTEND_URL || 'https://unveil-drab-chi.vercel.app';

// Helper to check if Stripe is configured
const requireStripe = (res: Response): boolean => {
  if (!stripe) {
    res.status(503).json({ error: 'Payments not configured. Add STRIPE_SECRET_KEY to enable.' });
    return false;
  }
  return true;
};

/**
 * Create a Stripe Checkout session for subscription
 */
export const createCheckout = async (req: Request, res: Response): Promise<any> => {
  if (!requireStripe(res)) return;

  try {
    const { priceId } = req.body;
    const userId = req.user?.id;
    const userEmail = req.user?.email;

    if (!priceId) {
      return res.status(400).json({ error: 'Price ID is required' });
    }

    // Check if user already has an active subscription
    const profile = await prisma.profile.findUnique({
      where: { id: userId },
      select: { stripe_customer_id: true, subscription_status: true }
    });

    if (profile?.subscription_status === 'active') {
      return res.status(400).json({ error: 'You already have an active subscription' });
    }

    // Create or retrieve Stripe customer
    let customerId = profile?.stripe_customer_id;

    if (!customerId && stripe) {
      const customer = await stripe.customers.create({
        email: userEmail,
        metadata: { userId }
      });
      customerId = customer.id;

      // Save customer ID to profile
      await prisma.profile.update({
        where: { id: userId },
        data: { stripe_customer_id: customerId }
      });
    }

    // Create checkout session
    if (stripe && customerId) {
      const session = await stripe.checkout.sessions.create({
        customer: customerId,
        payment_method_types: ['card'],
        mode: 'subscription',
        line_items: [{
          price: priceId,
          quantity: 1
        }],
        success_url: `${FRONTEND_URL}/dashboard?checkout=success`,
        cancel_url: `${FRONTEND_URL}/pricing?checkout=cancelled`,
        metadata: { userId },
        subscription_data: {
          metadata: { userId }
        }
      });

      return res.json({ url: session.url, sessionId: session.id });
    }
  } catch (err: any) {
    console.error('Checkout error:', err.message);
    return res.status(500).json({ error: 'Failed to create checkout session' });
  }
};

/**
 * Create a Stripe Customer Portal session for managing subscription
 */
export const createPortal = async (req: Request, res: Response): Promise<any> => {
  if (!requireStripe(res)) return;

  try {
    const userId = req.user?.id;

    const profile = await prisma.profile.findUnique({
      where: { id: userId },
      select: { stripe_customer_id: true }
    });

    if (!profile?.stripe_customer_id) {
      return res.status(400).json({ error: 'No subscription found' });
    }

    if (stripe) {
      const session = await stripe.billingPortal.sessions.create({
        customer: profile.stripe_customer_id,
        return_url: `${FRONTEND_URL}/dashboard`
      });

      return res.json({ url: session.url });
    }
  } catch (err: any) {
    console.error('Portal error:', err.message);
    return res.status(500).json({ error: 'Failed to create portal session' });
  }
};

/**
 * Get current subscription status
 */
export const getSubscription = async (req: Request, res: Response): Promise<any> => {
  try {
    const userId = req.user?.id;

    const profile = await prisma.profile.findUnique({
      where: { id: userId },
      select: { subscription_status: true, subscription_tier: true, subscription_ends_at: true }
    });

    return res.json({
      status: profile?.subscription_status || 'free',
      tier: profile?.subscription_tier || 'free',
      endsAt: profile?.subscription_ends_at,
      limits: TIERS[profile?.subscription_tier || 'free']?.limits || TIERS.free.limits
    });
  } catch (err: any) {
    console.error('Subscription fetch error:', err.message);
    return res.status(500).json({ error: 'Failed to fetch subscription' });
  }
};

/**
 * Stripe webhook handler
 * Handles subscription lifecycle events
 */
export const handleWebhook = async (req: Request, res: Response): Promise<any> => {
  if (!requireStripe(res)) return;

  const sig = req.headers['stripe-signature'];
  const webhookSecret = process.env.STRIPE_WEBHOOK_SECRET;

  if (!sig || !webhookSecret || !stripe) {
    return res.status(400).json({ error: 'Invalid signature or secret' });
  }

  let event;

  try {
    event = stripe.webhooks.constructEvent(req.body, sig, webhookSecret);
  } catch (err: any) {
    console.error('Webhook signature verification failed:', err.message);
    return res.status(400).json({ error: 'Invalid signature' });
  }

  console.log('Stripe webhook:', event.type);

  try {
    switch (event.type) {
      case 'checkout.session.completed': {
        const session = event.data.object as Stripe.Checkout.Session;
        const userId = session.metadata?.userId;
        const subscriptionId = session.subscription as string;

        if (!userId || !subscriptionId) break;

        // Get subscription details
        const subscription = await stripe.subscriptions.retrieve(subscriptionId);
        const priceId = subscription.items.data[0].price.id;
        const tier = getTierByPriceId(priceId);

        // Update user profile
        await prisma.profile.update({
          where: { id: userId },
          data: {
            subscription_status: 'active',
            subscription_tier: tier,
            stripe_subscription_id: subscriptionId,
            subscription_ends_at: new Date((subscription as any).current_period_end * 1000)
          }
        });

        console.log(`User ${userId} subscribed to ${tier}`);
        break;
      }

      case 'customer.subscription.updated': {
        const subscription = event.data.object as Stripe.Subscription;
        const userId = subscription.metadata?.userId;

        if (!userId) break;

        const priceId = subscription.items.data[0].price.id;
        const tier = getTierByPriceId(priceId);

        await prisma.profile.update({
          where: { id: userId },
          data: {
            subscription_status: subscription.status,
            subscription_tier: subscription.status === 'active' ? tier : 'free',
            subscription_ends_at: new Date((subscription as any).current_period_end * 1000)
          }
        });

        console.log(`User ${userId} subscription updated: ${subscription.status}`);
        break;
      }

      case 'customer.subscription.deleted': {
        const subscription = event.data.object as Stripe.Subscription;
        const userId = subscription.metadata?.userId;

        if (!userId) break;

        await prisma.profile.update({
          where: { id: userId },
          data: {
            subscription_status: 'cancelled',
            subscription_tier: 'free',
            subscription_ends_at: null
          }
        });

        console.log(`User ${userId} subscription cancelled`);
        break;
      }

      case 'invoice.payment_failed': {
        const invoice = event.data.object as Stripe.Invoice;
        const customerId = invoice.customer as string;

        if (!customerId) break;

        // Find user by customer ID
        const profile = await prisma.profile.findFirst({
          where: { stripe_customer_id: customerId },
          select: { id: true, email: true }
        });

        if (profile) {
          console.log(`Payment failed for user ${profile.id}`);
          // TODO: Send email notification
        }
        break;
      }
    }

    return res.json({ received: true });
  } catch (err: any) {
    console.error('Webhook processing error:', err.message);
    return res.status(500).json({ error: 'Webhook processing failed' });
  }
};
