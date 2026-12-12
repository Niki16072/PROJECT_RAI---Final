
CREATE DATABASE IF NOT EXISTS corp;
USE corp;

DROP TABLE IF EXISTS performance;
DROP TABLE IF EXISTS employees;


-- =========================================
-- EMPLOYEE TABLE
-- =========================================

CREATE TABLE employees (
    employee_id VARCHAR(10) PRIMARY KEY,
    name VARCHAR(50),
    department VARCHAR(30),
    salary INT,
    phone VARCHAR(15),
    tenant_id INT
);


-- =========================================
-- PERFORMANCE TABLE
-- =========================================

CREATE TABLE performance (
    employee_id VARCHAR(10),
    year INT,
    rating DECIMAL(4,2),

    FOREIGN KEY (employee_id)
        REFERENCES employees(employee_id)
);


-- =========================================
-- TENANT 1 EMPLOYEES
-- =========================================

INSERT INTO employees
(employee_id, name, department, salary, phone, tenant_id)
VALUES

('E101', 'Asha', 'IT', 65000, '9876500001', 1),
('E102', 'Bob', 'IT', 30000, '9876500002', 1),
('E105', 'Kiran', 'IT', 62000, '9876500005', 1),
('E106', 'Neha', 'IT', 58000, '9876500006', 1),
('E107', 'Arjun', 'IT', 60000, '9876500007', 1),
('E108', 'Priya', 'IT', 63000, '9876500008', 1),

('E103', 'Meena', 'HR', 55000, '9876500003', 1),
('E109', 'Divya', 'HR', 52000, '9876500009', 1),
('E110', 'Sanjay', 'HR', 57000, '9876500010', 1),
('E111', 'Ananya', 'HR', 54000, '9876500011', 1),

('E112', 'Vikram', 'Finance', 61000, '9876500012', 1),
('E113', 'Sneha', 'Finance', 59000, '9876500013', 1),
('E114', 'Rahul', 'Finance', 58000, '9876500014', 1),
('E115', 'Pooja', 'Finance', 60000, '9876500015', 1),

('E116', 'Amit', 'Sales', 48000, '9876500016', 1),
('E117', 'Kavya', 'Sales', 50000, '9876500017', 1),
('E118', 'Rohan', 'Sales', 51000, '9876500018', 1),
('E119', 'Isha', 'Sales', 49000, '9876500019', 1),

('E120', 'Nikhil', 'Marketing', 53000, '9876500020', 1),
('E121', 'Tanya', 'Marketing', 52000, '9876500021', 1),
('E122', 'Aditya', 'Marketing', 54000, '9876500022', 1),
('E123', 'Riya', 'Marketing', 55000, '9876500023', 1),

('E124', 'Manoj', 'Operations', 50000, '9876500024', 1),
('E125', 'Lakshmi', 'Operations', 51000, '9876500025', 1),
('E126', 'Harish', 'Operations', 52000, '9876500026', 1),
('E127', 'Nandini', 'Operations', 53000, '9876500027', 1),

('E128', 'Suresh', 'Engineering', 65000, '9876500028', 1),
('E129', 'Deepa', 'Engineering', 64000, '9876500029', 1),
('E130', 'Varun', 'Engineering', 66000, '9876500030', 1),
('E131', 'Shreya', 'Engineering', 67000, '9876500031', 1);


-- =========================================
-- TENANT 2 EMPLOYEE
-- =========================================

INSERT INTO employees
(employee_id, name, department, salary, phone, tenant_id)
VALUES
('E104', 'John', 'IT', 60000, '9876500004', 2);


-- =========================================
-- BOB'S PERFORMANCE PROGRESS
-- Sample demonstration data
-- =========================================

INSERT INTO performance
(employee_id, year, rating)
VALUES
('E102', 2024, 3.00),
('E102', 2025, 3.50),
('E102', 2026, 4.20);


-- =========================================
-- OTHER SAMPLE PERFORMANCE RECORDS
-- =========================================

INSERT INTO performance
(employee_id, year, rating)
VALUES
('E101', 2024, 4.00),
('E101', 2025, 4.20),
('E103', 2025, 4.10),
('E105', 2025, 3.80);


-- =========================================
-- VERIFY BOB'S PROFILE
-- =========================================

SELECT
    e.employee_id,
    e.name,
    e.department,
    e.salary,
    e.phone,
    p.year,
    p.rating
FROM employees e
LEFT JOIN performance p
    ON e.employee_id = p.employee_id
WHERE e.employee_id = 'E102'
AND e.tenant_id = 1;
