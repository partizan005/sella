begin;

create or replace function public.nevo_register_media_asset(
    p_seller_id text,
    p_bucket text,
    p_object_path text,
    p_kind text,
    p_mime_type text,
    p_size_bytes bigint,
    p_sha256 text,
    p_width integer,
    p_height integer,
    p_duration_seconds numeric,
    p_daily_limit_bytes bigint,
    p_total_limit_bytes bigint
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_total_bytes bigint;
    v_daily_bytes bigint;
    v_asset_id uuid;
begin
    if coalesce(trim(p_seller_id), '') = ''
       or p_size_bytes is null
       or p_size_bytes <= 0
       or p_daily_limit_bytes is null
       or p_daily_limit_bytes <= 0
       or p_total_limit_bytes is null
       or p_total_limit_bytes <= 0
       or p_daily_limit_bytes > p_total_limit_bytes then
        return jsonb_build_object('ok', false, 'code', 'INVALID_MEDIA_QUOTA_INPUT');
    end if;

    if not exists (
        select 1
        from public.sellers s
        where s.id::text = p_seller_id
    ) then
        return jsonb_build_object('ok', false, 'code', 'SELLER_NOT_FOUND');
    end if;

    perform pg_advisory_xact_lock(
        hashtextextended('nevo-media-quota:' || p_seller_id, 0)
    );

    select
        coalesce(sum(m.size_bytes), 0)::bigint,
        coalesce(sum(m.size_bytes) filter (
            where m.created_at >= (
                date_trunc('day', timezone('UTC', now())) at time zone 'UTC'
            )
        ), 0)::bigint
    into v_total_bytes, v_daily_bytes
    from public.media_assets m
    where m.seller_id = p_seller_id
      and m.deleted_at is null;

    if v_daily_bytes + p_size_bytes > p_daily_limit_bytes then
        return jsonb_build_object(
            'ok', false,
            'code', 'MEDIA_DAILY_LIMIT',
            'daily_bytes', v_daily_bytes
        );
    end if;
    if v_total_bytes + p_size_bytes > p_total_limit_bytes then
        return jsonb_build_object(
            'ok', false,
            'code', 'MEDIA_TOTAL_LIMIT',
            'total_bytes', v_total_bytes
        );
    end if;

    insert into public.media_assets (
        seller_id,
        bucket,
        object_path,
        kind,
        mime_type,
        size_bytes,
        sha256,
        width,
        height,
        duration_seconds
    ) values (
        p_seller_id,
        p_bucket,
        p_object_path,
        p_kind,
        p_mime_type,
        p_size_bytes,
        p_sha256,
        p_width,
        p_height,
        p_duration_seconds
    )
    returning id into v_asset_id;

    return jsonb_build_object(
        'ok', true,
        'asset_id', v_asset_id,
        'daily_bytes', v_daily_bytes + p_size_bytes,
        'total_bytes', v_total_bytes + p_size_bytes
    );
end;
$$;

revoke all on function public.nevo_register_media_asset(
    text, text, text, text, text, bigint, text, integer, integer, numeric,
    bigint, bigint
) from public;
revoke all on function public.nevo_register_media_asset(
    text, text, text, text, text, bigint, text, integer, integer, numeric,
    bigint, bigint
) from anon;
revoke all on function public.nevo_register_media_asset(
    text, text, text, text, text, bigint, text, integer, integer, numeric,
    bigint, bigint
) from authenticated;
grant execute on function public.nevo_register_media_asset(
    text, text, text, text, text, bigint, text, integer, integer, numeric,
    bigint, bigint
) to service_role;

comment on function public.nevo_register_media_asset(
    text, text, text, text, text, bigint, text, integer, integer, numeric,
    bigint, bigint
) is
'Stage P2.4: atomically checks per-seller media quotas and registers an uploaded asset.';

commit;
