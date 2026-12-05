create or replace view olist.delivery as
select order_id, state, date_trunc('month',purchased)::date as purchase_month,
       delivered::date > promised as late, score, delivered::date - promised as days_vs_promise
from olist.orders where status='delivered' and delivered is not null;

create or replace view olist.by_state as
select state, count(*) as deliveries, count(*) filter(where late) as late_orders,
       round(avg(late::int)*100,2) as late_pct,
       count(score) filter(where late) as late_reviews,
       count(score) filter(where not late) as on_time_reviews,
       round(avg(score) filter(where late),2) as late_score,
       round(avg(score) filter(where not late),2) as on_time_score
from olist.delivery group by state;
 
-- A state-month mart with additive components for weighted rollups.
create or replace view olist.monthly as
select purchase_month, state, count(*) as orders, sum(late::int) as delays,
       count(score) filter(where late) as late_n,
       coalesce(sum(score) filter(where late),0) as late_points,
       count(score) filter(where not late) as timely_n,
       coalesce(sum(score) filter(where not late),0) as timely_points,
       sum(greatest(days_vs_promise,0)) as overdue_days
from olist.delivery group by 1,2;

create or replace view olist.health as
select run_id, loaded_at, now()-loaded_at as age, inserted, updated, total,
       now()-loaded_at > interval '26 hours' as stale,
       (select count(*) from olist.orders where status='delivered' and delivered is null) as missing_dates
from olist.runs order by run_id desc limit 1;
