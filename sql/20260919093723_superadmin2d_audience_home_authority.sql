-- DZ SUPERADMIN-2D — Audience Home Authority.
-- Converts Home hero + promo control from category/singleton ownership to
-- fixed server-owned audiences: men / women / all.

begin;

-- Hero audience identity -----------------------------------------------------
alter table public.home_banners
    add column if not exists audience text;

update public.home_banners
set audience = case position
    when 10 then 'men'
    when 20 then 'women'
    when 30 then 'all'
    else audience
end
where archived_at is null
  and audience is null;

-- The historical position=30 perfume asset still contains legacy branding.
-- Preserve current buyer "All" behavior safely by cloning the known-good
-- clothing hero presentation from the men slot into the all slot.
with source as (
    select
        kicker,
        title,
        subtitle,
        image_url,
        media_asset_id,
        cta_label,
        target_type,
        target_value
    from public.home_banners
    where archived_at is null
      and audience = 'men'
    order by position, created_at, id
    limit 1
)
update public.home_banners target
set
    kicker = source.kicker,
    title = source.title,
    subtitle = source.subtitle,
    image_url = source.image_url,
    media_asset_id = source.media_asset_id,
    cta_label = source.cta_label,
    target_type = source.target_type,
    target_value = source.target_value,
    version = target.version + 1,
    updated_by_telegram_id = '0',
    updated_at = now()
from source
where target.archived_at is null
  and target.audience = 'all';

alter table public.home_banners
    alter column audience set not null;

alter table public.home_banners
    drop constraint if exists home_banners_audience_check;

alter table public.home_banners
    add constraint home_banners_audience_check
    check (audience in ('men', 'women', 'all'));

create unique index if not exists home_banners_active_audience_uq
    on public.home_banners (audience)
    where archived_at is null;

-- Promo audience identity ----------------------------------------------------
alter table public.home_promo_settings
    add column if not exists audience text;

alter table public.home_promo_settings
    drop constraint if exists home_promo_settings_singleton_check;

update public.home_promo_settings
set
    id = 'discounts:all',
    audience = 'all'
where id = 'discounts';

update public.home_promo_settings
set audience = split_part(id, ':', 2)
where audience is null
  and id in ('discounts:men', 'discounts:women', 'discounts:all');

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
    'discounts:men',
    'men',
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
    1,
    created_by_telegram_id,
    updated_by_telegram_id,
    now(),
    now()
from public.home_promo_settings
where id = 'discounts:all'
on conflict (id) do nothing;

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
    'discounts:women',
    'women',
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
    1,
    created_by_telegram_id,
    updated_by_telegram_id,
    now(),
    now()
from public.home_promo_settings
where id = 'discounts:all'
on conflict (id) do nothing;

alter table public.home_promo_settings
    alter column audience set not null;

alter table public.home_promo_settings
    drop constraint if exists home_promo_settings_audience_check;

alter table public.home_promo_settings
    add constraint home_promo_settings_audience_check
    check (audience in ('men', 'women', 'all'));

alter table public.home_promo_settings
    drop constraint if exists home_promo_settings_id_audience_check;

alter table public.home_promo_settings
    add constraint home_promo_settings_id_audience_check
    check (id = 'discounts:' || audience);

create unique index if not exists home_promo_settings_audience_uq
    on public.home_promo_settings (audience);

commit;
