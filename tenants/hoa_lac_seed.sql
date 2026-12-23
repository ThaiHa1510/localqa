-- Tenant giả lập thứ hai (R11): Hòa Lạc. Số liệu cố ý khác An Phú để thử chéo tenant.
-- Nạp bằng: python3 crm_tenants.py setup (CSDL V1 rỗng từ db_v1.initialize(seed=False), rồi chèn).
INSERT INTO customers VALUES
('HL-C01','Công ty Thành Đạt','Retail','2026-03-01'),
('HL-C02','Công ty Sông Hồng','Logistics','2026-05-12'),
('HL-C03','Công ty Tân Việt','Services','2026-09-20'),
('HL-C04','Công ty Phúc Lộc','Manufacturing','2026-10-02');

INSERT INTO leads VALUES
('HL-L01','HL-C01','Referral','won','Hà','2026-10-06','2026-10-08','2026-10-28'),
('HL-L02','HL-C02','Event','lost','Tuấn','2026-10-15','2026-10-17',NULL),
('HL-L03','HL-C03','Website','won','Hà','2026-11-03','2026-11-04','2026-12-10'),
('HL-L04','HL-C04','Referral','qualified','Tuấn','2026-11-12','2026-11-14',NULL),
('HL-L05','HL-C02','Event','new','Hà','2026-11-21',NULL,NULL),
('HL-L06','HL-C01','Website','won','Tuấn','2026-12-04','2026-12-05','2026-12-22'),
('HL-L07','HL-C03','Facebook','lost','Hà','2026-12-11','2026-12-12',NULL),
('HL-L08','HL-C04','Referral','new','Tuấn','2027-01-07',NULL,NULL);

INSERT INTO loss_dates VALUES
('HL-L02','2026-11-05'),
('HL-L07','2026-12-29');

INSERT INTO invoices VALUES
('HL-I01','HL-C01','2026-10-28','2026-11-27',40000000,1000,'issued'),
('HL-I02','HL-C03','2026-12-10','2027-01-09',75000000,1000,'issued'),
('HL-I03','HL-C01','2026-12-22','2027-01-21',60000000,1000,'issued'),
('HL-I04','HL-C02','2026-12-23','2027-01-22',20000000,1000,'void');

INSERT INTO payments VALUES
('HL-P01','HL-I01','2026-11-20',44000000),
('HL-P02','HL-I02','2026-12-30',50000000),
('HL-P03','HL-I03','2027-01-15',66000000);
