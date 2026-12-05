create schema if not exists olist;
create table if not exists olist.orders (
    order_id text primary key, state text not null, status text not null,
    purchased timestamp not null, promised date not null, delivered timestamp,
    score int check(score between 1 and 5)
);
create table if not exists olist.runs (
    run_id bigserial primary key, loaded_at timestamptz default now(),
    inserted bigint, updated bigint, total bigint
);
do $$
begin
    if exists (select from orders o left join customers c using(customer_id)
               where c.customer_id is null or delivered < purchased) then
        raise exception 'Missing customer or delivery before purchase';
    end if;
end $$;

-- Resolve repeated reviews before joining to preserve one row per order.
create temp table delta on commit drop as
with latest as (
    select distinct on (order_id) order_id, score from order_reviews
    order by order_id, answered desc nulls last, review_id desc, score desc
), incoming as (
    select o.order_id, c.state, o.status, o.purchased, o.promised::date, o.delivered, r.score
    from orders o join customers c using(customer_id) left join latest r using(order_id)
)
select i.*, t.order_id is null as is_new
from incoming i left join olist.orders t using(order_id)
where (i.state,i.status,i.purchased,i.promised,i.delivered,i.score)
is distinct from (t.state,t.status,t.purchased,t.promised,t.delivered,t.score);

insert into olist.orders
select order_id,state,status,purchased,promised,delivered,score from delta
on conflict(order_id) do update set
(state,status,purchased,promised,delivered,score) =
(excluded.state,excluded.status,excluded.purchased,excluded.promised,excluded.delivered,excluded.score);

insert into olist.runs(inserted,updated,total)
select count(*) filter(where is_new), count(*) filter(where not is_new),
       (select count(*) from olist.orders) from delta;
