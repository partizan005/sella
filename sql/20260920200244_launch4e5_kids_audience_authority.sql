-- DZ LAUNCH-4E.5 — Kids Audience Authority.
-- Extends server-owned Home hero + promo identities with kids while keeping
-- "all" as a technical fallback. Existing men/women/all content is preserved.

begin;

-- Hero authority -------------------------------------------------------------
alter table public.home_banners
    drop constraint if exists home_banners_audience_check;

alter table public.home_banners
    add constraint home_banners_audience_check
    check (audience in ('men', 'women', 'kids', 'all'));

insert into public.home_banners (
    kicker,
    title,
    subtitle,
    image_url,
    media_asset_id,
    cta_label,
    target_type,
    target_value,
    position,
    is_active,
    starts_at,
    ends_at,
    version,
    created_by_telegram_id,
    updated_by_telegram_id,
    created_at,
    updated_at,
    archived_at,
    audience
)
select
    source.kicker,
    source.title,
    source.subtitle,
    source.image_url,
    source.media_asset_id,
    source.cta_label,
    source.target_type,
    source.target_value,
    25,
    source.is_active,
    source.starts_at,
    source.ends_at,
    1,
    source.created_by_telegram_id,
    source.updated_by_telegram_id,
    now(),
    now(),
    null,
    'kids'
from public.home_banners source
where source.archived_at is null
  and source.audience = 'all'
  and not exists (
      select 1
      from public.home_banners existing
      where existing.archived_at is null
        and existing.audience = 'kids'
  )
order by source.position, source.created_at, source.id
limit 1;

-- Promo authority ------------------------------------------------------------
alter table public.home_promo_settings
    drop constraint if exists home_promo_settings_audience_check;

alter table public.home_promo_settings
    add constraint home_promo_settings_audience_check
    check (audience in ('men', 'women', 'kids', 'all'));

insert into public.home_promo_settings (
    id,
    audience,
    is_enabled,
    eyebrow,
    headline_prefix,
    subtitle,
    cta_label,
    min_discount_percent,
    min_product_count,
    product_limit,
    starts_at,
    ends_at,
    version,
    created_by_telegram_id,
    updated_by_telegram_id,
    created_at,
    updated_at
)
select
    'discounts:kids',
    'kids',
    source.is_enabled,
    source.eyebrow,
    source.headline_prefix,
    source.subtitle,
    source.cta_label,
    source.min_discount_percent,
    source.min_product_count,
    source.product_limit,
    source.starts_at,
    source.ends_at,
    1,
    source.created_by_telegram_id,
    source.updated_by_telegram_id,
    now(),
    now()
from public.home_promo_settings source
where source.id = 'discounts:all'
  and not exists (
      select 1
      from public.home_promo_settings existing
      where existing.audience = 'kids'
  )
limit 1;

commit;
