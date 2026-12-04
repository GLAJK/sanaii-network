-- =====================================================
-- Sanai'i Network - SQL Server (T-SQL) Schema
-- ===================================================

-- ---------- 0) CREATE SCHEMAS ----------
-- (CREATE SCHEMA must be alone in its batch, so we use GO after each)
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'administration')
    EXEC('CREATE SCHEMA Admin');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'geo')
    EXEC('CREATE SCHEMA geo');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'catalog')
    EXEC('CREATE SCHEMA catalog');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'craftsman')
    EXEC('CREATE SCHEMA craftsman');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'company')
    EXEC('CREATE SCHEMA companies');
GO

-- ---------- 1) administration.admin ----------
CREATE TABLE [Admin].[admin] (
    admin_id        INT IDENTITY(1,1) PRIMARY KEY,
    full_name       NVARCHAR(100) NOT NULL,
    email           VARCHAR(150)  NOT NULL UNIQUE,
    password_hash   VARCHAR(255)  NOT NULL,
    phone           VARCHAR(20)   NULL,
    is_active       BIT           NOT NULL DEFAULT 1,
    created_at      DATETIME2     NOT NULL DEFAULT SYSDATETIME()
);
go
-- ---------- 2) geo.city ----------
CREATE TABLE geo.city (
    city_id          INT IDENTITY(1,1) PRIMARY KEY,
    city_name_ar     NVARCHAR(100) NOT NULL,
    city_name_en     VARCHAR(100)  NOT NULL,
    governorate      NVARCHAR(100) NOT NULL,
    governorate_code CHAR(2)       NULL,      -- code used in the national ID
    latitude         DECIMAL(9,6)  NULL,
    longitude        DECIMAL(9,6)  NULL,
    CONSTRAINT uq_city UNIQUE (city_name_en, governorate)
);
go
-- ---------- 3) catalog.category_type ----------
CREATE TABLE [catalog].category_type (
    category_id     INT IDENTITY(1,1) PRIMARY KEY,
    name_ar         NVARCHAR(100) NOT NULL,
    name_en         VARCHAR(100)  NOT NULL UNIQUE,
    description     NVARCHAR(MAX) NULL,
    created_by      INT           NOT NULL,
    created_at      DATETIME2     NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT fk_category_admin FOREIGN KEY (created_by)
        REFERENCES [Admin].[admin](admin_id)
);
go
-- ---------- 4) catalog.sub_category ----------
CREATE TABLE [catalog].sub_category (
    sub_category_id INT IDENTITY(1,1) PRIMARY KEY,
    category_id     INT           NOT NULL,
    name_ar         NVARCHAR(100) NOT NULL,
    name_en         VARCHAR(100)  NOT NULL,
    description     NVARCHAR(MAX) NULL,
    CONSTRAINT fk_subcat_category FOREIGN KEY (category_id)
        REFERENCES [catalog].category_type(category_id) ON DELETE CASCADE,
    CONSTRAINT uq_subcat UNIQUE (category_id, name_en)
);
GO

-- ---------- 5) administration.sub_admin_type ----------
CREATE TABLE [Admin].sub_admin_type (
    type_id         INT IDENTITY(1,1) PRIMARY KEY,
    type_name       NVARCHAR(100) NOT NULL UNIQUE,
    category_id     INT           NOT NULL UNIQUE,  -- one type per trade category
    description     NVARCHAR(MAX) NULL,
    CONSTRAINT fk_satype_category FOREIGN KEY (category_id)
        REFERENCES [catalog].category_type(category_id) ON DELETE CASCADE
);
GO

-- ---------- 6) administration.sub_admin ----------
CREATE TABLE [admin].sub_admin (
    sub_admin_id    INT IDENTITY(1,1) PRIMARY KEY,
    type_id         INT           NOT NULL,
    created_by      INT           NOT NULL,
    full_name       NVARCHAR(100) NOT NULL,
    email           VARCHAR(150)  NOT NULL UNIQUE,
    password_hash   VARCHAR(255)  NOT NULL,
    phone           VARCHAR(20)   NULL,
    is_active       BIT           NOT NULL DEFAULT 1,
    created_at      DATETIME2     NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT fk_subadmin_type FOREIGN KEY (type_id)
        REFERENCES [admin].sub_admin_type(type_id),
    CONSTRAINT fk_subadmin_admin FOREIGN KEY (created_by)
        REFERENCES [admin].[admin](admin_id)
);
GO

-- ---------- 7) craftsman.craftsmen ----------
CREATE TABLE craftsman.craftsmen (
    craftsman_id    INT IDENTITY(1,1) PRIMARY KEY,
    city_id         INT           NOT NULL,
    category_id     INT           NOT NULL,
    sub_category_id INT           NULL,
    reviewed_by     INT           NULL,         -- Sub-Admin who approved/rejected
    full_name       NVARCHAR(100) NOT NULL,
    email           VARCHAR(150)  NOT NULL UNIQUE,
    password_hash   VARCHAR(255)  NOT NULL,
    phone           VARCHAR(20)   NOT NULL,
    application_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (application_status IN ('pending','approved','rejected')),
    is_verified     BIT           NOT NULL DEFAULT 0,   -- "Verified" badge
    reviewed_at     DATETIME2     NULL,
    created_at      DATETIME2     NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT fk_craftsmen_city FOREIGN KEY (city_id)
        REFERENCES geo.city(city_id),
    CONSTRAINT fk_craftsmen_category FOREIGN KEY (category_id)
        REFERENCES [catalog].category_type(category_id),
    CONSTRAINT fk_craftsmen_subcat FOREIGN KEY (sub_category_id)
        REFERENCES [catalog].sub_category(sub_category_id) ON DELETE SET NULL,
    CONSTRAINT fk_craftsmen_reviewer FOREIGN KEY (reviewed_by)
        REFERENCES [admin].sub_admin(sub_admin_id) ON DELETE SET NULL
);
GO

-- ---------- 8) craftsman.information_craftsmen ----------
CREATE TABLE craftsman.information_craftsmen (
    info_id                 INT IDENTITY(1,1) PRIMARY KEY,
    craftsman_id            INT           NOT NULL UNIQUE,
    national_id_encrypted   VARBINARY(MAX) NOT NULL,   -- store encrypted bytes
    national_id_image_path  NVARCHAR(500) NOT NULL,
    proof_of_experience_path NVARCHAR(500) NULL,
    date_of_birth           DATE          NULL,
    gender                  VARCHAR(10)   NULL,
    profile_photo_path      NVARCHAR(500) NULL,
    bio                     NVARCHAR(MAX) NULL,
    skills                  NVARCHAR(MAX) NULL,
    years_of_experience     INT           NULL CHECK (years_of_experience >= 0),
    certificates            NVARCHAR(MAX) NULL,
    service_area            NVARCHAR(255) NULL,
    min_price               DECIMAL(10,2) NULL,
    max_price               DECIMAL(10,2) NULL,
    availability            NVARCHAR(50)  NULL,
    avg_rating              DECIMAL(2,1)  NOT NULL DEFAULT 0 CHECK (avg_rating BETWEEN 0 AND 5),
    avg_response_minutes    INT           NULL,
    trust_score             DECIMAL(5,2)  NULL,        -- AI-generated for Sub-Admin review
    id_check_passed         BIT           NULL,
    is_duplicate_flag       BIT           NOT NULL DEFAULT 0,
    updated_at              DATETIME2     NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT fk_info_craftsman FOREIGN KEY (craftsman_id)
        REFERENCES craftsman.craftsmen(craftsman_id) ON DELETE CASCADE,
    CONSTRAINT chk_price CHECK (max_price IS NULL OR min_price IS NULL OR max_price >= min_price)
);
GO

-- ---------- 9) company.companies ----------
CREATE TABLE companies.companies (
    company_id      INT IDENTITY(1,1) PRIMARY KEY,
    city_id         INT           NOT NULL,
    verified_by     INT           NULL,          -- main Admin
    company_name    NVARCHAR(150) NOT NULL,
    email           VARCHAR(150)  NOT NULL UNIQUE,
    password_hash   VARCHAR(255)  NOT NULL,
    phone           VARCHAR(20)   NOT NULL,
    commercial_register_no VARCHAR(50) NULL,
    company_type    VARCHAR(30)   NOT NULL DEFAULT 'factory'
        CHECK (company_type IN ('factory','contractor','other')),
    address         NVARCHAR(MAX) NULL,
    status          VARCHAR(20)   NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','verified','rejected')),
    verified_at     DATETIME2     NULL,
    created_at      DATETIME2     NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT fk_company_city FOREIGN KEY (city_id)
        REFERENCES geo.city(city_id),
    CONSTRAINT fk_company_admin FOREIGN KEY (verified_by)
        REFERENCES [admin].[admin](admin_id) ON DELETE SET NULL
);
GO

-- SQL Server allows only ONE NULL in a UNIQUE column,
-- so use a filtered unique index for the optional commercial register number
CREATE UNIQUE INDEX uq_companies_cr
    ON companies.companies(commercial_register_no)
    WHERE commercial_register_no IS NOT NULL;
GO

-- ----------  ( we ca switch index to order by in this case becasue i face errors when i use index) ----------
--CREATE INDEX idx_craftsmen_category ON craftsman.craftsmen(category_id);
--CREATE INDEX idx_craftsmen_city     ON craftsman.craftsmen(city_id);
--CREATE INDEX idx_craftsmen_status   ON craftsman.craftsmen(application_status);
--CREATE INDEX idx_subcat_category    ON [catalog].sub_category(category_id);
--CREATE INDEX idx_companies_city     ON [companies].companies(city_id);
--GO




IF NOT EXISTS
(
    SELECT 1
    FROM sys.indexes
    WHERE name = N'idx_craftsmen_category'
      AND object_id = OBJECT_ID(N'craftsman.craftsmen')
)
    CREATE INDEX idx_craftsmen_category
    ON craftsman.craftsmen (category_id);

IF NOT EXISTS
(
    SELECT 1
    FROM sys.indexes
    WHERE name = N'idx_craftsmen_city'
      AND object_id = OBJECT_ID(N'craftsman.craftsmen')
)
    CREATE INDEX idx_craftsmen_city
    ON craftsman.craftsmen (city_id);

IF NOT EXISTS
(
    SELECT 1
    FROM sys.indexes
    WHERE name = N'idx_craftsmen_status'
      AND object_id = OBJECT_ID(N'craftsman.craftsmen')
)
    CREATE INDEX idx_craftsmen_status
    ON craftsman.craftsmen (application_status);

IF NOT EXISTS
(
    SELECT 1
    FROM sys.indexes
    WHERE name = N'idx_subcat_category'
      AND object_id = OBJECT_ID(N'catalog.sub_category')
)
    CREATE INDEX idx_subcat_category
    ON [catalog].[sub_category] (category_id);
GO
 SELECT
    i.name AS index_name,
    i.type_desc,
    c.name AS column_name,
    ic.key_ordinal,
    ic.is_descending_key
FROM sys.indexes AS i
JOIN sys.index_columns AS ic
    ON i.object_id = ic.object_id
   AND i.index_id = ic.index_id
JOIN sys.columns AS c
    ON ic.object_id = c.object_id
   AND ic.column_id = c.column_id
WHERE i.object_id = OBJECT_ID(N'craftsman.craftsmen')
ORDER BY
    i.name,
    ic.key_ordinal;