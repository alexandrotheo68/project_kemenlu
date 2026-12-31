CREATE DATABASE IF NOT EXISTS trade_kemlu CHARACTER SET utf8mb4;
USE trade_kemlu;

CREATE TABLE IF NOT EXISTS trade_data (
  id           BIGINT AUTO_INCREMENT PRIMARY KEY,
  reporter     VARCHAR(60)   NOT NULL,
  partner      VARCHAR(60)   NOT NULL,
  hs_code      CHAR(4)       NOT NULL,
  produk       TEXT          NOT NULL,
  year         SMALLINT      NOT NULL,
  trade_flow   VARCHAR(6)    NOT NULL,
  trade_value  DECIMAL(20,2) NOT NULL,
  source       VARCHAR(30)   NOT NULL,
  retrieved_at DATETIME      NOT NULL,
  UNIQUE KEY uq_trade (reporter, partner, hs_code, year, trade_flow, source)
);

CREATE TABLE IF NOT EXISTS acquisition_log (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  run_id     CHAR(36)    NOT NULL,
  logged_at  DATETIME    NOT NULL,
  partner    VARCHAR(60) NOT NULL,
  year       SMALLINT    NOT NULL,
  trade_flow VARCHAR(6)  NOT NULL,
  status     VARCHAR(10) NOT NULL,  -- SUCCESS, PARTIAL, EMPTY, FAILED
  row_count  INT         NOT NULL DEFAULT 0,
  message    TEXT
);

CREATE TABLE IF NOT EXISTS export_summary (
  partner VARCHAR(60), hs_code CHAR(4), produk TEXT,
  y2020 DECIMAL(20,2), y2021 DECIMAL(20,2), y2022 DECIMAL(20,2),
  y2023 DECIMAL(20,2), y2024 DECIMAL(20,2), y2025 DECIMAL(20,2),
  tahun_tersedia TINYINT, PRIMARY KEY (partner, hs_code)
);
