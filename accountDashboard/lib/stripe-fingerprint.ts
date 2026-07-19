import type Stripe from "stripe";

function cardFingerprint(
  paymentMethod: Stripe.PaymentMethod | string | null | undefined,
): string | null {
  if (!paymentMethod || typeof paymentMethod === "string") {
    return null;
  }
  const fingerprint = paymentMethod.card?.fingerprint;
  return typeof fingerprint === "string" && fingerprint.length > 0
    ? fingerprint
    : null;
}

async function fingerprintFromReference(
  stripe: Stripe,
  reference: Stripe.PaymentMethod | string | null | undefined,
): Promise<string | null> {
  if (!reference) {
    return null;
  }
  if (typeof reference !== "string") {
    return cardFingerprint(reference);
  }
  try {
    const paymentMethod = await stripe.paymentMethods.retrieve(reference);
    return cardFingerprint(paymentMethod);
  } catch {
    return null;
  }
}

function chargeFingerprint(
  charge: Stripe.Charge | null | undefined,
): string | null {
  const fingerprint = charge?.payment_method_details?.card?.fingerprint;
  return typeof fingerprint === "string" && fingerprint.length > 0
    ? fingerprint
    : null;
}

async function fingerprintFromInvoice(
  stripe: Stripe,
  invoice: Stripe.Invoice,
): Promise<string | null> {
  const paymentIntentRef = (
    invoice as unknown as {
      payment_intent?: string | Stripe.PaymentIntent | null;
    }
  ).payment_intent;

  if (!paymentIntentRef) {
    return null;
  }

  try {
    const paymentIntent =
      typeof paymentIntentRef === "string"
        ? await stripe.paymentIntents.retrieve(paymentIntentRef, {
            expand: ["latest_charge"],
          })
        : paymentIntentRef;

    const fromPaymentMethod = await fingerprintFromReference(
      stripe,
      paymentIntent.payment_method,
    );
    if (fromPaymentMethod) {
      return fromPaymentMethod;
    }

    const latestCharge = paymentIntent.latest_charge;
    if (latestCharge && typeof latestCharge !== "string") {
      return chargeFingerprint(latestCharge);
    }
  } catch {
    return null;
  }

  return null;
}

export async function resolveCardFingerprint(params: {
  stripe: Stripe;
  subscription: Stripe.Subscription;
  invoice: Stripe.Invoice;
  customerId: string;
}): Promise<string | null> {
  const { stripe, subscription, invoice, customerId } = params;

  const fromSubscription = await fingerprintFromReference(
    stripe,
    subscription.default_payment_method,
  );
  if (fromSubscription) {
    return fromSubscription;
  }

  const fromInvoice = await fingerprintFromInvoice(stripe, invoice);
  if (fromInvoice) {
    return fromInvoice;
  }

  try {
    const customer = await stripe.customers.retrieve(customerId);
    if (!customer.deleted) {
      const fromCustomerDefault = await fingerprintFromReference(
        stripe,
        customer.invoice_settings?.default_payment_method,
      );
      if (fromCustomerDefault) {
        return fromCustomerDefault;
      }
    }
  } catch {
    return null;
  }

  try {
    const methods = await stripe.paymentMethods.list({
      customer: customerId,
      type: "card",
      limit: 1,
    });
    return cardFingerprint(methods.data[0]);
  } catch {
    return null;
  }
}
