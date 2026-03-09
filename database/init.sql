-- Initial database setup script
-- This creates the database if it doesn't exist

-- Create database
CREATE DATABASE IF NOT EXISTS context_db;

-- Connect to the database
\c context_db;

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create schema (tables will be created by Alembic migrations)
-- This file is just for initial database setup
