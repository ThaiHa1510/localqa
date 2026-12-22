SELECT l.source,l.owner,
 CASE WHEN l.status='lost' AND d.lost_at IS NULL THEN 'unknown'
      WHEN l.won_at <= :asof THEN 'won'
      WHEN d.lost_at <= :asof THEN 'lost'
      WHEN l.qualified_at <= :asof THEN 'qualified'
      ELSE 'new' END AS state,
 count(*) AS n
FROM leads l LEFT JOIN loss_dates d USING(lead_id)
WHERE l.created_at BETWEEN :start AND :cut
GROUP BY l.source,l.owner,state;
