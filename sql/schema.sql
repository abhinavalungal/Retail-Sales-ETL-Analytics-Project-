-- Star schema: one row per order in fact_orders, described by product, location and date.
IF OBJECT_ID('dim_date') IS NULL
CREATE TABLE dim_date (
    order_date  DATE     NOT NULL PRIMARY KEY,
    year        SMALLINT NOT NULL,
    month       TINYINT  NOT NULL,
    month_start DATE     NOT NULL
);

IF OBJECT_ID('dim_product') IS NULL
CREATE TABLE dim_product (
    product_id   VARCHAR(20) NOT NULL PRIMARY KEY,
    category     VARCHAR(30) NOT NULL,
    sub_category VARCHAR(30) NOT NULL
);

-- Postal code alone is not unique: 92024 covers both San Diego and Encinitas.
IF OBJECT_ID('dim_location') IS NULL
CREATE TABLE dim_location (
    location_key INT IDENTITY NOT NULL PRIMARY KEY,
    postal_code  VARCHAR(5)   NOT NULL,
    city         NVARCHAR(60) NOT NULL,
    state        NVARCHAR(40) NOT NULL,
    region       VARCHAR(10)  NOT NULL,
    UNIQUE (postal_code, city)
);

IF OBJECT_ID('fact_orders') IS NULL
CREATE TABLE fact_orders (
    order_id        INT           NOT NULL PRIMARY KEY,
    order_date      DATE          NOT NULL REFERENCES dim_date,
    product_id      VARCHAR(20)   NOT NULL REFERENCES dim_product,
    location_key    INT           NOT NULL REFERENCES dim_location,
    segment         VARCHAR(20)   NOT NULL,
    ship_mode       VARCHAR(20)   NULL,
    quantity        INT           NOT NULL CHECK (quantity > 0),
    list_price      DECIMAL(10,2) NOT NULL CHECK (list_price > 0),
    discount_amount DECIMAL(10,2) NOT NULL,
    sale_amount     DECIMAL(10,2) NOT NULL,
    cost_price      DECIMAL(10,2) NOT NULL,
    profit          DECIMAL(10,2) NOT NULL
);

IF OBJECT_ID('rejected_orders') IS NULL
CREATE TABLE rejected_orders (
    source_file NVARCHAR(200) NOT NULL,
    order_id    FLOAT         NULL,  -- as received: it may be missing or not a whole number
    product_id  NVARCHAR(100) NULL,
    reasons     VARCHAR(1000) NOT NULL,
    rejected_at DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);

IF OBJECT_ID('etl_runs') IS NULL
CREATE TABLE etl_runs (
    run_id      INT IDENTITY  NOT NULL PRIMARY KEY,
    source_file NVARCHAR(200) NOT NULL,
    rows_read   INT           NOT NULL,
    inserted    INT           NOT NULL,
    updated     INT           NOT NULL,
    unchanged   INT           NOT NULL,
    rejected    INT           NOT NULL,
    finished_at DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);
