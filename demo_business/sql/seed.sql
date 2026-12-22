INSERT INTO customers VALUES
('CUS-001','Công ty An Phú','Retail','2026-01-08'),
('CUS-002','Công ty Bình Minh','Logistics','2026-02-10'),
('CUS-003','Công ty Cửu Long','Manufacturing','2026-03-04'),
('CUS-004','Công ty Đại Nam','Retail','2026-08-02'),
('CUS-005','Công ty Đông Á','Services','2026-10-12'),
('CUS-006','Công ty Gia Hưng','Manufacturing','2026-11-05');

INSERT INTO leads VALUES
('LED-001','CUS-001','Website','won','Lan','2026-10-03','2026-10-05','2026-11-02'),
('LED-002','CUS-002','Facebook','won','Minh','2026-10-11','2026-10-12','2026-11-09'),
('LED-003','CUS-003','Referral','lost','Lan','2026-10-18','2026-10-20',NULL),
('LED-004','CUS-004','Website','won','Minh','2026-11-02','2026-11-03','2026-11-20'),
('LED-005','CUS-005','Facebook','qualified','Lan','2026-11-08','2026-11-09',NULL),
('LED-006','CUS-006','Event','lost','Minh','2026-11-14','2026-11-16',NULL),
('LED-007','CUS-002','Website','new','Lan','2026-11-26',NULL,NULL),
('LED-008','CUS-003','Facebook','won','Minh','2026-11-27','2026-11-28','2026-12-06'),
('LED-009','CUS-005','Referral','qualified','Lan','2026-12-02','2026-12-03',NULL),
('LED-010','CUS-006','Website','won','Minh','2026-12-09','2026-12-10','2026-12-18');

INSERT INTO invoices VALUES
('INV-001','CUS-001','2026-11-02','2026-12-02',120000000,1000,'issued'),
('INV-002','CUS-002','2026-11-09','2026-12-09',80000000,1000,'issued'),
('INV-003','CUS-004','2026-11-20','2026-12-20',150000000,1000,'issued'),
('INV-004','CUS-003','2026-12-06','2027-01-05',90000000,1000,'issued'),
('INV-005','CUS-006','2026-12-18','2027-01-17',110000000,1000,'issued'),
('INV-006','CUS-005','2026-12-20','2027-01-19',50000000,1000,'void');

INSERT INTO payments VALUES
('PAY-001','INV-001','2026-11-25',132000000),
('PAY-002','INV-002','2026-12-09',88000000),
('PAY-003','INV-003','2026-12-28',50000000),
('PAY-004','INV-004','2026-12-20',99000000);
