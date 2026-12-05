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
