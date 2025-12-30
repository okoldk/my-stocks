-- Add market cap and year stats to stocks_daily
ALTER TABLE stocks_daily ADD COLUMN IF NOT EXISTS total_mktcap numeric;
ALTER TABLE stocks_daily ADD COLUMN IF NOT EXISTS circ_mktcap numeric;
ALTER TABLE stocks_daily ADD COLUMN IF NOT EXISTS ytd_pct_chg numeric;
ALTER TABLE stocks_daily ADD COLUMN IF NOT EXISTS year_low_pct_chg numeric;

-- Add alert fields to stocks_monitoring
ALTER TABLE stocks_monitoring ADD COLUMN IF NOT EXISTS alert_price numeric;
ALTER TABLE stocks_monitoring ADD COLUMN IF NOT EXISTS alert_condition text; -- 'gte' (>=) or 'lte' (<=)
ALTER TABLE stocks_monitoring ADD COLUMN IF NOT EXISTS alert_triggered boolean DEFAULT false;
