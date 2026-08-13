-- Stage 16 Payment Core
-- Provider-neutral seller subscription orders and payment transactions.
-- Additive only: legacy subscription_payments / nevo_apply_subscription_payment stay intact.

create table if not exists public.seller_subscription_orders (
    id uuid primary key default gen_random_uuid(),
    seller_id bigint not null references public.sellers(id) on delete cascade,
    telegram_id text not null,
    plan text not null check (plan in ('basic', 'pro')),
    billing_period text not null check (billing_period in ('monthly', 'yearly')),
    provider text not null check (provider in ('telegram_stars', 'platega')),
    price_amount numeric(18,2) not null check (price_amount > 0),
    price_currency text not null check (char_length(price_currency) between 3 and 8),
    access_days integer not null check (access_days > 0 and access_days <= 3660),
    terms_version text not null,
    status text not null default 'created' check (
        status in ('created', 'pending', 'paid', 'applied', 'canceled', 'failed', 'refunded', 'chargeback')
    ),
    provider_subscription_id text,
    paid_at timestamptz,
    applied_at timestamptz,
    applied_expires_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
