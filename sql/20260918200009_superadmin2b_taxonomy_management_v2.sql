-- DZ SUPERADMIN-2B — Taxonomy Management V2.
-- Adds no-deploy category types and canonical subcategory authority.
-- Existing product category/subcategory values are preserved.

begin;

alter table public.marketplace_categories
    add column if not exists product_type text not null default 'generic';

alter table public.marketplace_categories
    drop constraint if exists marketplace_categories_product_type_check;
alter table public.marketplace_categories
    add constraint marketplace_categories_product_type_check
    check (product_type in ('generic','clothes','shoes','accessories','beauty','perfume'));

update public.marketplace_categories
set product_type = case code
    when 'clothes' then 'clothes'
    when 'shoes' then 'shoes'
    when 'accessories' then 'accessories'
    when 'beauty' then 'beauty'
    when 'perfume' then 'perfume'
    else coalesce(nullif(product_type, ''), 'generic')
end
where archived_at is null;

create table if not exists public.marketplace_subcategories (
    category_code text not null
        references public.marketplace_categories(code)
        on update cascade
        on delete restrict,
    title text not null,
    position integer not null default 1000,
    is_visible boolean not null default true,
    version integer not null default 1,
    created_by_telegram_id text not null,
    updated_by_telegram_id text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    archived_at timestamptz,
    primary key (category_code, title),
    constraint marketplace_subcategories_title_check
        check (char_length(title) between 1 and 50 and title = btrim(title)),
    constraint marketplace_subcategories_position_check
        check (position between 0 and 10000),
    constraint marketplace_subcategories_version_check
        check (version > 0),
    constraint marketplace_subcategories_created_by_check
        check (created_by_telegram_id ~ '^[0-9]{1,32}$'),
    constraint marketplace_subcategories_updated_by_check
        check (updated_by_telegram_id ~ '^[0-9]{1,32}$')
);

create unique index if not exists marketplace_subcategories_title_ci_uidx
    on public.marketplace_subcategories(category_code, lower(title));

create index if not exists marketplace_subcategories_control_order_idx
    on public.marketplace_subcategories(category_code, position, title)
    where archived_at is null;

create index if not exists marketplace_subcategories_public_order_idx
    on public.marketplace_subcategories(category_code, position, title)
    where archived_at is null and is_visible = true;

alter table public.marketplace_subcategories enable row level security;
drop policy if exists marketplace_subcategories_deny_all on public.marketplace_subcategories;
create policy marketplace_subcategories_deny_all
    on public.marketplace_subcategories
    for all to public
    using (false)
    with check (false);
revoke all on table public.marketplace_subcategories from public, anon, authenticated;
grant select, insert, update, delete on table public.marketplace_subcategories to service_role;

insert into public.marketplace_subcategories (
    category_code, title, position, is_visible,
    created_by_telegram_id, updated_by_telegram_id
)
values
    ('clothes', 'Платья', 10, true, '0', '0'),
    ('clothes', 'Рубашки', 20, true, '0', '0'),
    ('clothes', 'Футболки', 30, true, '0', '0'),
    ('clothes', 'Брюки', 40, true, '0', '0'),
    ('clothes', 'Юбки', 50, true, '0', '0'),
    ('clothes', 'Куртки', 60, true, '0', '0'),
    ('clothes', 'Пальто', 70, true, '0', '0'),
    ('clothes', 'Пуховики', 80, true, '0', '0'),
    ('clothes', 'Свитеры', 90, true, '0', '0'),
    ('clothes', 'Худи', 100, true, '0', '0'),
    ('clothes', 'Костюмы', 110, true, '0', '0'),
    ('clothes', 'Бельё', 120, true, '0', '0'),
    ('clothes', 'Спортивная', 130, true, '0', '0'),
    ('clothes', 'Домашняя одежда', 140, true, '0', '0'),
    ('clothes', 'Пижамы', 150, true, '0', '0'),
    ('clothes', 'Халаты', 160, true, '0', '0'),
    ('clothes', 'Хиджабы', 170, true, '0', '0'),
    ('clothes', 'Абайи', 180, true, '0', '0'),
    ('clothes', 'Платки', 190, true, '0', '0'),
    ('clothes', 'Никабы', 200, true, '0', '0'),
    ('clothes', 'Туники', 210, true, '0', '0'),
    ('shoes', 'Кроссовки', 10, true, '0', '0'),
    ('shoes', 'Ботинки', 20, true, '0', '0'),
    ('shoes', 'Туфли', 30, true, '0', '0'),
    ('shoes', 'Сандалии', 40, true, '0', '0'),
    ('shoes', 'Босоножки', 50, true, '0', '0'),
    ('shoes', 'Сланцы', 60, true, '0', '0'),
    ('shoes', 'Сапоги', 70, true, '0', '0'),
    ('shoes', 'Тапочки', 80, true, '0', '0'),
    ('shoes', 'Домашняя обувь', 90, true, '0', '0'),
    ('shoes', 'Балетки', 100, true, '0', '0'),
    ('accessories', 'Сумки', 10, true, '0', '0'),
    ('accessories', 'Кошельки', 20, true, '0', '0'),
    ('accessories', 'Рюкзаки', 30, true, '0', '0'),
    ('accessories', 'Ремни', 40, true, '0', '0'),
    ('accessories', 'Шапки', 50, true, '0', '0'),
    ('accessories', 'Шарфы', 60, true, '0', '0'),
    ('accessories', 'Перчатки', 70, true, '0', '0'),
    ('accessories', 'Украшения', 80, true, '0', '0'),
    ('accessories', 'Часы', 90, true, '0', '0'),
    ('accessories', 'Очки', 100, true, '0', '0'),
    ('beauty', 'Уход за лицом', 10, true, '0', '0'),
    ('beauty', 'Уход за телом', 20, true, '0', '0'),
    ('beauty', 'Макияж', 30, true, '0', '0'),
    ('beauty', 'Уход за волосами', 40, true, '0', '0'),
    ('beauty', 'Маникюр', 50, true, '0', '0'),
    ('beauty', 'Парфюм для тела', 60, true, '0', '0'),
    ('perfume', 'Женский', 10, true, '0', '0'),
    ('perfume', 'Мужской', 20, true, '0', '0'),
    ('perfume', 'Унисекс', 30, true, '0', '0'),
    ('perfume', 'Селективная', 40, true, '0', '0'),
    ('perfume', 'Арабская', 50, true, '0', '0')
on conflict (category_code, title) do nothing;

alter table public.products
    drop constraint if exists products_marketplace_subcategory_fkey;
alter table public.products
    add constraint products_marketplace_subcategory_fkey
    foreign key (category, subcategory)
    references public.marketplace_subcategories(category_code, title)
    on update cascade
    on delete restrict
    not valid;

alter table public.products
    validate constraint products_marketplace_subcategory_fkey;

create index if not exists products_category_subcategory_idx
    on public.products(category, subcategory);

comment on column public.marketplace_categories.product_type is
    'Behavior family for seller size/spec UI. Stable category code remains presentation/routing identity.';
comment on table public.marketplace_subcategories is
    'Trusted DZ subcategory authority. Seller assignment is server-validated; buyer visibility is availability-aware.';
comment on constraint products_marketplace_subcategory_fkey on public.products is
    'Non-null product subcategories must belong to their canonical marketplace category.';

commit;
