-- DZ Product Color Media / Variant Gallery
-- Schema-first additive rollout. Reviewed against live Supabase on 2026-09-02.
-- This migration intentionally patches the current live checkout function definition
-- only when the expected legacy photo expression occurs exactly once.

begin;

alter table public.products
    add column color_media jsonb not null default '{}'::jsonb;

alter table public.products
    add constraint products_color_media_object_check
    check (jsonb_typeof(color_media) = 'object');

do $migration$
declare
    function_signature regprocedure :=
        'public.nevo_create_checkout_reservation(text,text,text,text,text,text,text,jsonb,integer)'::regprocedure;
    current_definition text;
    expected_photo_expression text :=
        $needle$'photo', nullif(product_snapshot->>'photo', ''),$needle$;
    color_photo_expression text :=
        $replacement$'photo', coalesce(
                    case
                        when color_value <> ''
                         and jsonb_typeof(product_snapshot->'color_media'->color_value) = 'array'
                         and jsonb_array_length(product_snapshot->'color_media'->color_value) > 0
                        then nullif(product_snapshot->'color_media'->color_value->>0, '')
                        else null
                    end,
                    nullif(product_snapshot->>'photo', '')
                ),$replacement$;
    occurrence_count integer;
begin
    select pg_get_functiondef(function_signature)
      into current_definition;

    if current_definition is null then
        raise exception 'DZ_ERROR:CHECKOUT_FUNCTION_NOT_FOUND';
    end if;

    occurrence_count :=
        (length(current_definition) - length(replace(current_definition, expected_photo_expression, '')))
        / length(expected_photo_expression);

    if occurrence_count <> 1 then
        raise exception 'DZ_ERROR:CHECKOUT_FUNCTION_DRIFT:%', occurrence_count;
    end if;

    current_definition := replace(
        current_definition,
        expected_photo_expression,
        color_photo_expression
    );

    execute current_definition;
end;
$migration$;

commit;
