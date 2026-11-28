{% docs col_asset %}Symbol of the asset{% enddocs %}

{% docs col_asset_type %}If the asset is an index, commodity, stock or forex rate{% enddocs %}

{% docs col_currency %}ISO-4217 currency the asset is negotiated{% enddocs %}

{% docs col_market %}From which market is the assets (e.g. US){% enddocs %}

{% docs col_provider %}Source of the data{% enddocs %}

{% docs col_market_date %}Trading Date{% enddocs %}

{% docs col_open %}The price of the asset at the beginning of the trading period{% enddocs %}

{% docs col_low %}The lowest price reached during the trading period{% enddocs %}

{% docs col_high %}The highest price reached during the trading period{% enddocs %}

{% docs col_close %}The price of the asset at the end of the trading period{% enddocs %}

{% docs col_volume %}The total number of shares/contracts traded during the period{% enddocs %}

{% docs col_ingestion_datetime %}Datetime of the data ingestion to S3 (raw){% enddocs %}

{% docs col_series_id %}ID of the series{% enddocs %}

{% docs col_series_name %}Name of the series{% enddocs %}

{% docs col_series_type %}Type of the series{% enddocs %}

{% docs col_series_date %}Date of the Macroeconomic observation{% enddocs %}

{% docs col_series_value %}Observed value of the Macroeconomic indicator{% enddocs %}

{% docs col_currency_from %}ISO-4217 currency being converted from{% enddocs %}

{% docs col_currency_to %}ISO-4217 currency being converted to{% enddocs %}

{% docs col_currency_index %}ISO-4217 currency whose purchasing power the index measures{% enddocs %}

{% docs col_exchange %}Code of the exchange where the asset is traded{% enddocs %}

{% docs col_exchange_name %}Name of the exchange where the asset is traded{% enddocs %}

{% docs col_asset_short_name %}Short name of the asset{% enddocs %}

{% docs col_asset_long_name %}Long name of the asset{% enddocs %}

{% docs col_country %}Country where the company is headquartered - filled for EQUITY{% enddocs %}

{% docs col_sector %}Asset sector - filled for EQUITY{% enddocs %}

{% docs col_industry %}Industry sector - filled for EQUITY{% enddocs %}

{% docs col_financial_currency %}ISO-4217 currency the company reports its financial statements in. Can differ from the trading currency (e.g. SHEL.L trades in GBp, reports in USD){% enddocs %}

{% docs col_shares_outstanding %}All the shares of a company's stock currently held by all shareholders, including regular investors, institutions, and company insiders{% enddocs %}

{% docs col_last_split_factor %}Ratio of the most recent stock split, as new:old shares (e.g. 2:1) - null if the asset never split{% enddocs %}

{% docs col_last_split_date %}Date of the most recent stock split - null if the asset never split{% enddocs %}

{% docs col_business_summary %}Provider's description of the company's business and operations - filled for EQUITY{% enddocs %}

{% docs col_valid_from %}Timestamp from which this version of the asset's attributes is current. For an asset's first version, it's when tracking started, not when the attributes became true{% enddocs %}

{% docs col_date_day %}Calendar date - one row per day, from Jan 1st of the first year with market data to Dec 31st of the current year{% enddocs %}

{% docs col_is_trading_day %}True if at least one asset has market data on that date (global calendar, not per exchange){% enddocs %}

{% docs col_weekday_number %}ISO day of the week, from 1 (Monday) to 7 (Sunday){% enddocs %}

{% docs col_weekday_short_name %}Abbreviated day of the week name (e.g. Mon){% enddocs %}

{% docs col_weekday_long_name %}Full day of the week name (e.g. Monday){% enddocs %}

{% docs col_month_number %}Month of the year, from 1 to 12{% enddocs %}

{% docs col_month_short_name %}Abbreviated month name (e.g. Jan){% enddocs %}

{% docs col_month_long_name %}Full month name (e.g. January){% enddocs %}

{% docs col_quarter_number %}Quarter of the year, from 1 to 4{% enddocs %}

{% docs col_year_number %}Calendar year{% enddocs %}

{% docs col_year_month %}Year and month in YYYY-MM format{% enddocs %}

{% docs col_iso_year %}ISO 8601 week-numbering year. Can differ from the calendar year in the first and last days of the year (e.g. 2024-12-30 belongs to ISO year 2025) - always use it together with iso_week_of_year{% enddocs %}

{% docs col_iso_week_of_year %}ISO 8601 week number, from 1 to 53. Weeks start on Monday and week 1 is the one containing the year's first Thursday{% enddocs %}

{% docs col_is_weekend %}True if the date is a Saturday or Sunday{% enddocs %}

{% docs col_is_month_end %}True if the date is the last calendar day of the month{% enddocs %}

{% docs col_is_quarter_end %}True if the date is the last calendar day of the quarter{% enddocs %}

{% docs col_is_year_end %}True if the date is the last calendar day of the year{% enddocs %}

{% docs col_is_current_month %}True if the date falls in the current month (relative to the last build, UTC){% enddocs %}

{% docs col_is_ytd %}True if the date is between Jan 1st of the current year and today (relative to the last build, UTC){% enddocs %}

{% docs col_days_ago %}Number of days between the date and today (relative to the last build, UTC) - negative for future dates{% enddocs %}

{% docs col_is_last_trading_day_of_month %}True if the date is the last trading day of its month. For the current month it's the latest trading day so far. Null for months with no trading days yet{% enddocs %}

{% docs col_is_last_trading_day_of_quarter %}True if the date is the last trading day of its quarter. For the current quarter it's the latest trading day so far. Null for quarters with no trading days yet{% enddocs %}

{% docs col_is_last_trading_day_of_year %}True if the date is the last trading day of its year. For the current year it's the latest trading day so far{% enddocs %}

{% docs col_is_price_filled %}If the asset had no market data on that trading day. Prices are carried forward from the last available close for up to 5 trading days - after that they stay null (gap too long to fill){% enddocs %}
