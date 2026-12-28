with source as (
    select * from {{ source('shop', 'customers') }}
),

renamed as (
    select
        customer_id,
        first_name,
        last_name,
        first_name || ' ' || last_name   as full_name,
        lower(trim(email))               as email,
        country,
        cast(signup_date as date)        as signup_date,
        lower(segment)                   as segment
    from source
)

select * from renamed
