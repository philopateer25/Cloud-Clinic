-- Run as postgres superuser on the Ubuntu VM
CREATE USER clinic_user WITH PASSWORD 'clinic_demo_pass';
CREATE DATABASE clinic_db OWNER clinic_user;
GRANT ALL PRIVILEGES ON DATABASE clinic_db TO clinic_user;
