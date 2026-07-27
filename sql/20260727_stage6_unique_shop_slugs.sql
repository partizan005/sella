begin;

-- Stage 6: every public shop slug is canonical and unique.
--
-- Security/integrity goals:
--   1. Repair empty, malformed, mixed-case, and duplicate legacy slugs.
--   2. Enforce case-insensitive uniqueness at the database layer.
--   3. Resolve concurrent insert/update collisions inside one transaction.
--   4. Keep all callers (bot, admin API, future integrations) behind the same rule.
--
-- No seller, product, order, review, or media rows are deleted. Only malformed or
-- duplicate seller slugs can be renamed. The first stable row keeps the clean base;
-- later collisions receive a deterministic suffix.

create or replace function public.nevo_slugify(p_value text)
returns text
language plpgsql
immutable
set search_path = public, pg_temp
as $$
declare
    source_value text := lower(coalesce(p_value, ''));
    output_value text := '';
    current_char text;
    i integer;
begin
    if source_value = '' then
        return '';
    end if;

    for i in 1..char_length(source_value) loop
        current_char := substr(source_value, i, 1);
        output_value := output_value || case current_char
            when 'а' then 'a'
            when 'б' then 'b'
            when 'в' then 'v'
            when 'г' then 'g'
            when 'д' then 'd'
            when 'е' then 'e'
            when 'ё' then 'yo'
            when 'ж' then 'zh'
            when 'з' then 'z'
            when 'и' then 'i'
            when 'й' then 'y'
            when 'к' then 'k'
            when 'л' then 'l'
            when 'м' then 'm'
            when 'н' then 'n'
            when 'о' then 'o'
            when 'п' then 'p'
            when 'р' then 'r'
            when 'с' then 's'
            when 'т' then 't'
            when 'у' then 'u'
            when 'ф' then 'f'
            when 'х' then 'kh'
            when 'ц' then 'ts'
            when 'ч' then 'ch'
            when 'ш' then 'sh'
            when 'щ' then 'sch'
            when 'ъ' then ''
            when 'ы' then 'y'
            when 'ь' then ''
            when 'э' then 'e'
            when 'ю' then 'yu'
            when 'я' then 'ya'
            else case
                when current_char ~ '^[a-z0-9]$' then current_char
                else '-'
            end
        end;
    end loop;

    output_value := regexp_replace(output_value, '-+', '-', 'g');
    output_value := btrim(output_value, '-');
    return output_value;
end;
$$;

-- Repair legacy rows before adding the unique index. A temporary registry makes
-- the result deterministic even when several old rows share the same slug.
create temporary table nevo_stage6_used_slugs (
    slug_key text primary key
) on commit drop;

do $$
declare
    seller_row record;
    base_slug text;
    candidate_slug text;
    suffix_slug text;
    counter_value integer;
    max_base_length integer;
begin
    perform pg_advisory_xact_lock(
        hashtextextended('nevo:sellers:slug-allocation', 0)
    );

    for seller_row in
        select id, telegram_id, shop_name, slug
        from public.sellers
        order by id
    loop
        base_slug := public.nevo_slugify(
            coalesce(
                nullif(btrim(seller_row.slug::text), ''),
                nullif(btrim(seller_row.shop_name::text), ''),
                'shop-' || seller_row.id::text
            )
        );
        base_slug := left(coalesce(nullif(base_slug, ''), 'shop'), 72);
        candidate_slug := base_slug;

        suffix_slug := public.nevo_slugify(
            coalesce(
                nullif(btrim(seller_row.telegram_id::text), ''),
                seller_row.id::text
            )
        );
        suffix_slug := coalesce(nullif(suffix_slug, ''), seller_row.id::text);

        if exists (
            select 1
            from nevo_stage6_used_slugs u
            where u.slug_key = lower(candidate_slug)
        ) then
            max_base_length := greatest(1, 80 - 1 - char_length(suffix_slug));
            candidate_slug := left(base_slug, max_base_length) || '-' || suffix_slug;
        end if;

        counter_value := 2;
        while exists (
            select 1
            from nevo_stage6_used_slugs u
            where u.slug_key = lower(candidate_slug)
        ) loop
            max_base_length := greatest(
                1,
                80 - char_length(suffix_slug) - char_length(counter_value::text) - 2
            );
            candidate_slug := left(base_slug, max_base_length)
                || '-' || suffix_slug || '-' || counter_value::text;
            counter_value := counter_value + 1;
        end loop;

        update public.sellers
        set slug = candidate_slug
        where id = seller_row.id;

        insert into nevo_stage6_used_slugs(slug_key)
        values (lower(candidate_slug));
    end loop;
end;
$$;

alter table public.sellers
    alter column slug set not null;

do $$
begin
    if not exists (
        select 1
        from pg_constraint
        where conrelid = 'public.sellers'::regclass
          and conname = 'sellers_slug_canonical_chk'
    ) then
        alter table public.sellers
            add constraint sellers_slug_canonical_chk
            check (
                char_length(slug) between 1 and 80
                and slug = lower(slug)
                and slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'
            );
    end if;
end;
$$;

create unique index if not exists sellers_slug_lower_uidx
    on public.sellers (lower(slug));

create or replace function public.nevo_enforce_unique_seller_slug()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
set row_security = off
as $$
declare
    requested_slug text;
    base_slug text;
    candidate_slug text;
    suffix_slug text;
    counter_value integer := 2;
    max_base_length integer;
begin
    perform pg_advisory_xact_lock(
        hashtextextended('nevo:sellers:slug-allocation', 0)
    );

    -- When only shop_name changes, derive a fresh public slug from the new name.
    -- An explicitly supplied slug still wins and is canonicalized below.
    if tg_op = 'UPDATE'
       and new.shop_name is distinct from old.shop_name
       and new.slug is not distinct from old.slug then
        requested_slug := new.shop_name;
    else
        requested_slug := coalesce(
            nullif(btrim(new.slug::text), ''),
            nullif(btrim(new.shop_name::text), ''),
            'shop'
        );
    end if;

    base_slug := public.nevo_slugify(requested_slug);
    base_slug := left(coalesce(nullif(base_slug, ''), 'shop'), 72);
    candidate_slug := base_slug;

    suffix_slug := public.nevo_slugify(
        coalesce(
            nullif(btrim(new.telegram_id::text), ''),
            nullif(btrim(new.id::text), ''),
            'seller'
        )
    );
    suffix_slug := coalesce(nullif(suffix_slug, ''), 'seller');

    if exists (
        select 1
        from public.sellers s
        where lower(s.slug) = lower(candidate_slug)
          and (new.id is null or s.id::text <> new.id::text)
    ) then
        max_base_length := greatest(1, 80 - 1 - char_length(suffix_slug));
        candidate_slug := left(base_slug, max_base_length) || '-' || suffix_slug;
    end if;

    while exists (
        select 1
        from public.sellers s
        where lower(s.slug) = lower(candidate_slug)
          and (new.id is null or s.id::text <> new.id::text)
    ) loop
        max_base_length := greatest(
            1,
            80 - char_length(suffix_slug) - char_length(counter_value::text) - 2
        );
        candidate_slug := left(base_slug, max_base_length)
            || '-' || suffix_slug || '-' || counter_value::text;
        counter_value := counter_value + 1;
    end loop;

    new.slug := candidate_slug;
    return new;
end;
$$;

drop trigger if exists nevo_unique_seller_slug_trigger on public.sellers;
create trigger nevo_unique_seller_slug_trigger
before insert or update of shop_name, slug, telegram_id
on public.sellers
for each row
execute function public.nevo_enforce_unique_seller_slug();

revoke all on function public.nevo_slugify(text)
    from public, anon, authenticated;
revoke all on function public.nevo_enforce_unique_seller_slug()
    from public, anon, authenticated;
grant execute on function public.nevo_slugify(text) to service_role;

comment on index public.sellers_slug_lower_uidx is
    'Stage 6: case-insensitive unique public shop slugs.';
comment on trigger nevo_unique_seller_slug_trigger on public.sellers is
    'Stage 6: canonicalizes and atomically allocates a unique seller slug.';

commit;
