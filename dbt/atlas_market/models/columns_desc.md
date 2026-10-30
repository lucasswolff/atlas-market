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
