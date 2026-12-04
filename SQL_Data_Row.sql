-- =====================================================
-- Sanai'i Network - Seed Data (SQL Server / T-SQL)
-- Egypt cities, Egyptian trade categories, SYNTHETIC people.
-- Run AFTER sanaii_schema_sqlserver.sql, on EMPTY tables (IDENTITY starts at 1).
-- All names, phones, emails and national IDs are fake (testing only).
-- If you need to re-run, uncomment the cleanup block below first.
-- =====================================================
SET NOCOUNT ON;
GO

/* ---- OPTIONAL CLEANUP (uncomment to reset) ----
DELETE FROM craftsman.information_craftsmen;
DELETE FROM craftsman.craftsmen;
DELETE FROM companies.companies;
DELETE FROM [admin].sub_admin;
DELETE FROM [admin].sub_admin_type;
DELETE FROM [catalog].sub_category;
DELETE FROM [catalog].category_type;
DELETE FROM geo.city;
DELETE FROM [admin].admi
DBCC CHECKIDENT ('craftsman.information_craftsmen', RESEED, 0);
DBCC CHECKIDENT ('craftsman.craftsmen', RESEED, 0);
DBCC CHECKIDENT ('companies.companies', RESEED, 0);
DBCC CHECKIDENT ('[admin].sub_admin', RESEED, 0);
DBCC CHECKIDENT ('[admin].sub_admin_type', RESEED, 0);
DBCC CHECKIDENT ('[catalog].sub_category', RESEED, 0);
DBCC CHECKIDENT ('[catalog].category_type', RESEED, 0);
DBCC CHECKIDENT ('geo.city', RESEED, 0);
DBCC CHECKIDENT ('[admin].admin', RESEED, 0);
*/

-- 1) administration.admin
INSERT INTO [admin].[admin] (full_name, email, password_hash, phone) VALUES
(N'أحمد سمير', 'admin1@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000001'),
(N'منى عادل', 'admin2@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000002');
GO

-- 2) geo.city  (governorate_code = national-ID governorate code)
INSERT INTO geo.city (city_name_ar, city_name_en, governorate, governorate_code, latitude, longitude) VALUES
(N'مدينة نصر', 'Nasr City', N'Cairo', '01', 30.0561, 31.33),
(N'مصر الجديدة', 'Heliopolis', N'Cairo', '01', 30.09, 31.3225),
(N'المعادي', 'Maadi', N'Cairo', '01', 29.9602, 31.2569),
(N'شبرا', 'Shubra', N'Cairo', '01', 30.1128, 31.2447),
(N'الإسكندرية', 'Alexandria', N'Alexandria', '02', 31.2001, 29.9187),
(N'برج العرب', 'Borg El Arab', N'Alexandria', '02', 30.85, 29.58),
(N'بورسعيد', 'Port Said', N'Port Said', '03', 31.2653, 32.3019),
(N'السويس', 'Suez', N'Suez', '04', 29.9668, 32.5498),
(N'دمياط', 'Damietta', N'Damietta', '11', 31.4165, 31.8133),
(N'المنصورة', 'Mansoura', N'Dakahlia', '12', 31.0409, 31.3785),
(N'الزقازيق', 'Zagazig', N'Sharqia', '13', 30.5877, 31.502),
(N'العاشر من رمضان', '10th of Ramadan', N'Sharqia', '13', 30.2915, 31.742),
(N'بنها', 'Banha', N'Qalyubia', '14', 30.466, 31.185),
(N'العبور', 'Obour', N'Qalyubia', '14', 30.227, 31.477),
(N'كفر الشيخ', 'Kafr El Sheikh', N'Kafr El Sheikh', '15', 31.1107, 30.9388),
(N'طنطا', 'Tanta', N'Gharbia', '16', 30.7865, 31.0004),
(N'شبين الكوم', 'Shibin El Kom', N'Monufia', '17', 30.553, 31.01),
(N'مدينة السادات', 'Sadat City', N'Monufia', '17', 30.364, 30.54),
(N'دمنهور', 'Damanhour', N'Beheira', '18', 31.0341, 30.4682),
(N'الإسماعيلية', 'Ismailia', N'Ismailia', '19', 30.5965, 32.2715),
(N'الجيزة', 'Giza', N'Giza', '21', 30.0131, 31.2089),
(N'السادس من أكتوبر', '6th of October', N'Giza', '21', 29.9285, 30.9188),
(N'الشيخ زايد', 'Sheikh Zayed', N'Giza', '21', 30.04, 30.98),
(N'بني سويف', 'Beni Suef', N'Beni Suef', '22', 29.0661, 31.0994),
(N'الفيوم', 'Fayoum', N'Fayoum', '23', 29.3084, 30.8428),
(N'المنيا', 'Minya', N'Minya', '24', 28.1099, 30.7503),
(N'أسيوط', 'Assiut', N'Assiut', '25', 27.1809, 31.1837),
(N'سوهاج', 'Sohag', N'Sohag', '26', 26.5569, 31.6948),
(N'قنا', 'Qena', N'Qena', '27', 26.1551, 32.716),
(N'أسوان', 'Aswan', N'Aswan', '28', 24.0889, 32.8998),
(N'الأقصر', 'Luxor', N'Luxor', '29', 25.6872, 32.6396),
(N'الغردقة', 'Hurghada', N'Red Sea', '31', 27.2579, 33.8116);
GO

-- 3) catalog.category_type  (created_by = admin 1)
INSERT INTO [catalog ].category_type (name_ar, name_en, description, created_by) VALUES
(N'ميكانيكا', 'Mechanics', N'صيانة وإصلاح السيارات والمعدات', 1),
(N'كهرباء', 'Electricity', N'التأسيس والصيانة الكهربائية', 1),
(N'سباكة', 'Plumbing', N'مواسير وصرف وأدوات صحية', 1),
(N'نجارة', 'Carpentry', N'أعمال الأخشاب والأثاث', 1),
(N'حدادة', 'Blacksmithing', N'أعمال الحديد والمعادن', 1),
(N'نقاشة', 'Painting', N'دهانات وتشطيبات الحوائط', 1),
(N'عمالة مصانع', 'Factory Work', N'تشغيل وصيانة خطوط الإنتاج', 1),
(N'بناء وتشطيب', 'Construction', N'بناء وتشطيب وترميم', 1),
(N'تكييف وتبريد', 'HVAC', N'تركيب وصيانة التكييف والتبريد', 1);
GO

-- 4) catalog.sub_category
INSERT INTO [catalog ].sub_category (category_id, name_ar, name_en) VALUES
(1, N'ميكانيكي سيارات', 'Car Mechanic'),
(1, N'صيانة دراجات نارية', 'Motorcycle Repair'),
(1, N'معدات ثقيلة', 'Heavy Equipment'),
(1, N'سمكرة سيارات', 'Auto Body Repair'),
(2, N'تأسيس كهرباء منزلية', 'Home Wiring'),
(2, N'صيانة كهرباء', 'Electrical Maintenance'),
(2, N'تركيب ألواح شمسية', 'Solar Panels Installation'),
(2, N'كهرباء سيارات', 'Car Electrician'),
(3, N'تركيب مواسير مياه', 'Water Pipes'),
(3, N'صرف صحي', 'Drainage & Sewage'),
(3, N'تركيب أدوات صحية', 'Bathroom Fixtures'),
(3, N'سخانات مياه', 'Water Heaters'),
(4, N'نجارة أثاث', 'Furniture Making'),
(4, N'أبواب وشبابيك خشب', 'Doors & Windows'),
(4, N'مطابخ', 'Kitchen Cabinets'),
(4, N'ترميم أخشاب', 'Wood Restoration'),
(5, N'أبواب وبوابات حديد', 'Iron Doors & Gates'),
(5, N'هياكل معدنية', 'Metal Structures'),
(5, N'ألوميتال', 'Aluminum Works'),
(5, N'لحام', 'Welding'),
(6, N'دهانات داخلية', 'Interior Painting'),
(6, N'دهانات خارجية', 'Exterior Painting'),
(6, N'ديكورات ونقوش', 'Decorative Finishes'),
(6, N'جبس بورد', 'Gypsum Board'),
(7, N'مشغل ماكينات', 'Machine Operator'),
(7, N'عامل خط إنتاج', 'Production Line Worker'),
(7, N'خراطة', 'CNC & Lathe Work'),
(7, N'صيانة صناعية', 'Industrial Maintenance'),
(8, N'مباني', 'Masonry'),
(8, N'سيراميك وبلاط', 'Tiling & Flooring'),
(8, N'محارة', 'Plastering'),
(8, N'تشطيب وترميم', 'Renovation'),
(9, N'تركيب تكييف', 'AC Installation'),
(9, N'صيانة تكييف', 'AC Repair'),
(9, N'صيانة ثلاجات', 'Refrigerator Repair'),
(9, N'تكييف مركزي', 'Central Cooling');
GO

-- 5) administration.sub_admin_type  (one per category)
INSERT INTO [admin].sub_admin_type (type_name, category_id, description) VALUES
(N'مسؤول ميكانيكا', 1, N'يدير حرفيي وطلبات قسم ميكانيكا'),
(N'مسؤول كهرباء', 2, N'يدير حرفيي وطلبات قسم كهرباء'),
(N'مسؤول سباكة', 3, N'يدير حرفيي وطلبات قسم سباكة'),
(N'مسؤول نجارة', 4, N'يدير حرفيي وطلبات قسم نجارة'),
(N'مسؤول حدادة', 5, N'يدير حرفيي وطلبات قسم حدادة'),
(N'مسؤول نقاشة', 6, N'يدير حرفيي وطلبات قسم نقاشة'),
(N'مسؤول عمالة مصانع', 7, N'يدير حرفيي وطلبات قسم عمالة مصانع'),
(N'مسؤول بناء وتشطيب', 8, N'يدير حرفيي وطلبات قسم بناء وتشطيب'),
(N'مسؤول تكييف وتبريد', 9, N'يدير حرفيي وطلبات قسم تكييف وتبريد');
GO

-- 6) administration.sub_admin
INSERT INTO [admin].sub_admin (type_id, created_by, full_name, email, password_hash, phone) VALUES
(1, 1, N'كريم حسين', 'subadmin1@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000001'),
(2, 1, N'هبة محمود', 'subadmin2@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000002'),
(3, 1, N'طارق فؤاد', 'subadmin3@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000003'),
(4, 1, N'نادية رضا', 'subadmin4@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000004'),
(5, 1, N'وليد صبري', 'subadmin5@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000005'),
(6, 1, N'سلمى إبراهيم', 'subadmin6@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000006'),
(7, 1, N'ماجد عبدالعزيز', 'subadmin7@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000007'),
(8, 1, N'ريهام نبيل', 'subadmin8@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000008'),
(9, 1, N'أيمن شوقي', 'subadmin9@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01010000009');
GO

-- 7) craftsman.craftsmen  (45 craftsmen: 5 per trade)
INSERT INTO craftsman.craftsmen (city_id, category_id, sub_category_id, reviewed_by, full_name, email, password_hash, phone, application_status, is_verified, reviewed_at) VALUES
(7, 1, 2, 1, N'مصطفى سعيد السيد', 'craftsman1@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000001', 'approved', 1, '2026-11-20'),
(26, 1, 3, 1, N'كمال سعيد إبراهيم', 'craftsman2@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000002', 'approved', 1, '2026-10-12'),
(24, 1, 3, 1, N'خالد محمد جمال', 'craftsman3@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000003', 'approved', 1, '2026-10-14'),
(2, 1, 2, NULL, N'ممدوح رمضان السيد', 'craftsman4@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000004', 'pending', 0, NULL),
(30, 1, 4, 1, N'مصطفى إسلام جمال', 'craftsman5@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000005', 'rejected', 0, '2026-11-18'),
(30, 2, 8, 2, N'محمد أحمد علي', 'craftsman6@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000006', 'approved', 1, '2026-10-07'),
(17, 2, 8, 2, N'ياسر جمال جمال', 'craftsman7@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000007', 'approved', 1, '2026-09-14'),
(6, 2, 6, 2, N'محمد ياسر ممدوح', 'craftsman8@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000008', 'approved', 1, '2026-09-04'),
(15, 2, 8, NULL, N'جمال فتحي علي', 'craftsman9@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000009', 'pending', 0, NULL),
(1, 2, 5, NULL, N'السيد إبراهيم طارق', 'craftsman10@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000010', 'pending', 0, NULL),
(32, 3, 12, 3, N'ياسر سعيد مصطفى', 'craftsman11@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000011', 'approved', 1, '2026-11-20'),
(12, 3, 9, 3, N'طارق أحمد إبراهيم', 'craftsman12@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000012', 'approved', 1, '2026-11-18'),
(25, 3, 11, 3, N'حسن كمال حسن', 'craftsman13@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000013', 'approved', 1, '2026-10-18'),
(31, 3, 12, NULL, N'ياسر حسن سعيد', 'craftsman14@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000014', 'pending', 0, NULL),
(23, 3, 10, 3, N'كمال حسن محمد', 'craftsman15@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000015', 'rejected', 0, '2026-10-18'),
(7, 4, 15, 4, N'كمال عادل علي', 'craftsman16@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000016', 'approved', 1, '2026-09-14'),
(17, 4, 15, 4, N'خالد سعيد حسن', 'craftsman17@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000017', 'approved', 1, '2026-09-01'),
(3, 4, 16, 4, N'سعيد عصام ياسر', 'craftsman18@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000018', 'approved', 1, '2026-10-20'),
(2, 4, 15, NULL, N'فتحي جمال هاني', 'craftsman19@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000019', 'pending', 0, NULL),
(4, 4, 13, NULL, N'سعيد إبراهيم عادل', 'craftsman20@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000020', 'pending', 0, NULL),
(25, 5, 18, 5, N'عبدالله هاني طارق', 'craftsman21@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000021', 'approved', 1, '2026-10-22'),
(17, 5, 19, 5, N'عادل رمضان هاني', 'craftsman22@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000022', 'approved', 1, '2026-09-21'),
(4, 5, 18, 5, N'إسلام عمر رمضان', 'craftsman23@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000023', 'approved', 1, '2026-11-17'),
(20, 5, 18, NULL, N'ياسر عادل رمضان', 'craftsman24@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000024', 'pending', 0, NULL),
(17, 5, 18, 5, N'محمود خالد عبدالله', 'craftsman25@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000025', 'rejected', 0, '2026-11-24'),
(11, 6, 21, 6, N'السيد إسلام كمال', 'craftsman26@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000026', 'approved', 1, '2026-09-05'),
(13, 6, 21, 6, N'عبدالله علي طارق', 'craftsman27@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000027', 'approved', 1, '2026-11-21'),
(1, 6, 23, 6, N'محمد مصطفى السيد', 'craftsman28@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000028', 'approved', 1, '2026-09-12'),
(20, 6, 21, NULL, N'طارق يوسف صلاح', 'craftsman29@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000029', 'pending', 0, NULL),
(17, 6, 22, NULL, N'رمضان عصام خالد', 'craftsman30@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000030', 'pending', 0, NULL),
(23, 7, 27, 7, N'ياسر عمر جمال', 'craftsman31@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000031', 'approved', 1, '2026-10-27'),
(18, 7, 26, 7, N'يوسف علي عادل', 'craftsman32@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000032', 'approved', 1, '2026-10-05'),
(14, 7, 28, 7, N'كمال إسلام كمال', 'craftsman33@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000033', 'approved', 1, '2026-10-21'),
(31, 7, 27, NULL, N'هاني عصام رمضان', 'craftsman34@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000034', 'pending', 0, NULL),
(13, 7, 25, 7, N'إسلام عبدالله محمود', 'craftsman35@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000035', 'rejected', 0, '2026-09-05'),
(2, 8, 31, 8, N'عادل علي مصطفى', 'craftsman36@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000036', 'approved', 1, '2026-10-02'),
(32, 8, 30, 8, N'يوسف أحمد إسلام', 'craftsman37@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000037', 'approved', 1, '2026-09-16'),
(20, 8, 32, 8, N'محمود فتحي فتحي', 'craftsman38@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000038', 'approved', 1, '2026-11-03'),
(7, 8, 30, NULL, N'السيد طارق إسلام', 'craftsman39@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01000000039', 'pending', 0, NULL),
(9, 8, 31, NULL, N'عصام جمال رمضان', 'craftsman40@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000040', 'pending', 0, NULL),
(4, 9, 33, 9, N'فتحي علي علي', 'craftsman41@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000041', 'approved', 1, '2026-10-26'),
(32, 9, 33, 9, N'هاني إسلام صلاح', 'craftsman42@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000042', 'approved', 1, '2026-10-08'),
(17, 9, 35, 9, N'ممدوح جمال جمال', 'craftsman43@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01100000043', 'approved', 1, '2026-09-06'),
(24, 9, 34, NULL, N'فتحي هاني ياسر', 'craftsman44@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01200000044', 'pending', 0, NULL),
(11, 9, 33, 9, N'جمال كمال صلاح', 'craftsman45@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01500000045', 'rejected', 0, '2026-09-07');
GO

-- 8) craftsman.information_craftsmen
-- NOTE: national_id_encrypted holds a plain SYNTHETIC 14-digit ID cast to bytes for testing.
--       In the real app, encrypt it (e.g. ENCRYPTBYKEY or app-level AES) before saving.
INSERT INTO craftsman.information_craftsmen (craftsman_id, national_id_encrypted, national_id_image_path, proof_of_experience_path, date_of_birth, gender, profile_photo_path, bio, skills, years_of_experience, certificates, service_area, min_price, max_price, availability, avg_rating, avg_response_minutes, trust_score, id_check_passed, is_duplicate_flag) VALUES
(1, CAST('30310150334519' AS VARBINARY(MAX)), 'uploads/ids/synthetic_001.jpg', 'uploads/proof/synthetic_001.pdf', '2003-10-15', 'Male', 'uploads/photos/synthetic_001.jpg', N'ميكانيكا محترف بخبرة 4 سنة في مجال صيانة دراجات نارية، أعمل في بورسعيد والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'صيانة دراجات نارية، فحص كمبيوتر وصيانة دورية', 4, N'شهادة خبرة من ورشة ميكانيكا', N'بورسعيد', 250.00, 1200.00, 'Full-time', 4.7, 135, 85.34, 1, 0),
(2, CAST('27612112419198' AS VARBINARY(MAX)), 'uploads/ids/synthetic_002.jpg', 'uploads/proof/synthetic_002.pdf', '1976-12-11', 'Male', 'uploads/photos/synthetic_002.jpg', N'ميكانيكا محترف بخبرة 11 سنة في مجال معدات ثقيلة، أعمل في المنيا والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'معدات ثقيلة، فحص كمبيوتر وصيانة دورية', 11, N'شهادة تدريب مهني', N'المنيا', 400.00, 1450.00, 'Weekends only', 3.7, 157, 89.83, 1, 0),
(3, CAST('29710182261016' AS VARBINARY(MAX)), 'uploads/ids/synthetic_003.jpg', 'uploads/proof/synthetic_003.pdf', '1997-10-18', 'Male', 'uploads/photos/synthetic_003.jpg', N'ميكانيكا محترف بخبرة 11 سنة في مجال معدات ثقيلة، أعمل في بني سويف والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'معدات ثقيلة، فحص كمبيوتر وصيانة دورية', 11, N'شهادة خبرة من ورشة ميكانيكا', N'بني سويف', 550.00, 1350.00, 'Evenings only', 4.9, 117, 80.95, 1, 0),
(4, CAST('27512170178619' AS VARBINARY(MAX)), 'uploads/ids/synthetic_004.jpg', 'uploads/proof/synthetic_004.pdf', '1975-12-17', 'Male', 'uploads/photos/synthetic_004.jpg', N'ميكانيكا محترف بخبرة 15 سنة في مجال صيانة دراجات نارية، أعمل في مصر الجديدة والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'صيانة دراجات نارية، فحص كمبيوتر وصيانة دورية', 15, N'شهادة تدريب مهني', N'مصر الجديدة', 550.00, 950.00, 'Full-time', 0, 68, 67.05, 1, 0),
(5, CAST('29711102866197' AS VARBINARY(MAX)), 'uploads/ids/synthetic_005.jpg', 'uploads/proof/synthetic_005.pdf', '1997-11-10', 'Male', 'uploads/photos/synthetic_005.jpg', N'ميكانيكا محترف بخبرة 11 سنة في مجال سمكرة سيارات، أعمل في أسوان والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'سمكرة سيارات، فحص كمبيوتر وصيانة دورية', 11, N'شهادة خبرة من ورشة ميكانيكا', N'أسوان', 500.00, 1050.00, 'Full-time', 0, 78, 27.36, 0, 1),
(6, CAST('30308172888576' AS VARBINARY(MAX)), 'uploads/ids/synthetic_006.jpg', 'uploads/proof/synthetic_006.pdf', '2003-08-17', 'Male', 'uploads/photos/synthetic_006.jpg', N'كهرباء محترف بخبرة 5 سنة في مجال كهرباء سيارات، أعمل في أسوان والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'كهرباء سيارات، قراءة المخططات الكهربائية', 5, N'شهادة خبرة من ورشة كهرباء', N'أسوان', 400.00, 600.00, 'Full-time', 4.7, 35, 82.28, 1, 0),
(7, CAST('27611091761051' AS VARBINARY(MAX)), 'uploads/ids/synthetic_007.jpg', 'uploads/proof/synthetic_007.pdf', '1976-11-09', 'Male', 'uploads/photos/synthetic_007.jpg', N'كهرباء محترف بخبرة 8 سنة في مجال كهرباء سيارات، أعمل في شبين الكوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'كهرباء سيارات، قراءة المخططات الكهربائية', 8, N'شهادة تدريب مهني', N'شبين الكوم', 400.00, 900.00, 'Weekends only', 3.7, 33, 96.08, 1, 0),
(8, CAST('28911250275052' AS VARBINARY(MAX)), 'uploads/ids/synthetic_008.jpg', 'uploads/proof/synthetic_008.pdf', '1989-11-25', 'Male', 'uploads/photos/synthetic_008.jpg', N'كهرباء محترف بخبرة 2 سنة في مجال صيانة كهرباء، أعمل في برج العرب والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'صيانة كهرباء، قراءة المخططات الكهربائية', 2, N'شهادة خبرة من ورشة كهرباء', N'برج العرب', 250.00, 1100.00, 'Evenings only', 4.4, 135, 92.7, 1, 0),
(9, CAST('29002141578432' AS VARBINARY(MAX)), 'uploads/ids/synthetic_009.jpg', 'uploads/proof/synthetic_009.pdf', '1990-02-14', 'Male', 'uploads/photos/synthetic_009.jpg', N'كهرباء محترف بخبرة 18 سنة في مجال كهرباء سيارات، أعمل في كفر الشيخ والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'كهرباء سيارات، قراءة المخططات الكهربائية', 18, N'شهادة تدريب مهني', N'كفر الشيخ', 250.00, 1000.00, 'Full-time', 0, 48, 65.3, 1, 0),
(10, CAST('27601270145550' AS VARBINARY(MAX)), 'uploads/ids/synthetic_010.jpg', 'uploads/proof/synthetic_010.pdf', '1976-01-27', 'Male', 'uploads/photos/synthetic_010.jpg', N'كهرباء محترف بخبرة 2 سنة في مجال تأسيس كهرباء منزلية، أعمل في مدينة نصر والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'تأسيس كهرباء منزلية، قراءة المخططات الكهربائية', 2, N'شهادة خبرة من ورشة كهرباء', N'مدينة نصر', 350.00, 950.00, 'Full-time', 0, 87, 63.19, 1, 0),
(11, CAST('28110173131179' AS VARBINARY(MAX)), 'uploads/ids/synthetic_011.jpg', 'uploads/proof/synthetic_011.pdf', '1981-10-17', 'Male', 'uploads/photos/synthetic_011.jpg', N'سباكة محترف بخبرة 12 سنة في مجال سخانات مياه، أعمل في الغردقة والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'سخانات مياه، كشف تسريبات المياه', 12, N'شهادة خبرة من ورشة سباكة', N'الغردقة', 300.00, 950.00, 'Full-time', 3.8, 150, 91.35, 1, 0),
(12, CAST('30011071359512' AS VARBINARY(MAX)), 'uploads/ids/synthetic_012.jpg', 'uploads/proof/synthetic_012.pdf', '2000-11-07', 'Male', 'uploads/photos/synthetic_012.jpg', N'سباكة محترف بخبرة 8 سنة في مجال تركيب مواسير مياه، أعمل في العاشر من رمضان والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'تركيب مواسير مياه، كشف تسريبات المياه', 8, N'شهادة تدريب مهني', N'العاشر من رمضان', 350.00, 650.00, 'Weekends only', 4.7, 45, 86.89, 1, 0),
(13, CAST('27707102329152' AS VARBINARY(MAX)), 'uploads/ids/synthetic_013.jpg', 'uploads/proof/synthetic_013.pdf', '1977-07-10', 'Male', 'uploads/photos/synthetic_013.jpg', N'سباكة محترف بخبرة 10 سنة في مجال تركيب أدوات صحية، أعمل في الفيوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'تركيب أدوات صحية، كشف تسريبات المياه', 10, N'شهادة خبرة من ورشة سباكة', N'الفيوم', 300.00, 850.00, 'Evenings only', 5.0, 83, 93.74, 1, 0),
(14, CAST('28902282931930' AS VARBINARY(MAX)), 'uploads/ids/synthetic_014.jpg', 'uploads/proof/synthetic_014.pdf', '1989-02-28', 'Male', 'uploads/photos/synthetic_014.jpg', N'سباكة محترف بخبرة 4 سنة في مجال سخانات مياه، أعمل في الأقصر والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'سخانات مياه، كشف تسريبات المياه', 4, N'شهادة تدريب مهني', N'الأقصر', 300.00, 1000.00, 'Full-time', 0, 149, 63.26, 1, 0),
(15, CAST('27910232138799' AS VARBINARY(MAX)), 'uploads/ids/synthetic_015.jpg', 'uploads/proof/synthetic_015.pdf', '1979-10-23', 'Male', 'uploads/photos/synthetic_015.jpg', N'سباكة محترف بخبرة 25 سنة في مجال صرف صحي، أعمل في الشيخ زايد والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'صرف صحي، كشف تسريبات المياه', 25, N'شهادة خبرة من ورشة سباكة', N'الشيخ زايد', 200.00, 950.00, 'Full-time', 0, 78, 27.37, 0, 1),
(16, CAST('27811020387752' AS VARBINARY(MAX)), 'uploads/ids/synthetic_016.jpg', 'uploads/proof/synthetic_016.pdf', '1978-11-02', 'Male', 'uploads/photos/synthetic_016.jpg', N'نجارة محترف بخبرة 22 سنة في مجال مطابخ، أعمل في بورسعيد والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'مطابخ، تصميم وتنفيذ حسب الطلب', 22, N'شهادة خبرة من ورشة نجارة', N'بورسعيد', 450.00, 2300.00, 'Full-time', 4.0, 26, 88.53, 1, 0),
(17, CAST('28807011715813' AS VARBINARY(MAX)), 'uploads/ids/synthetic_017.jpg', 'uploads/proof/synthetic_017.pdf', '1988-07-01', 'Male', 'uploads/photos/synthetic_017.jpg', N'نجارة محترف بخبرة 2 سنة في مجال مطابخ، أعمل في شبين الكوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'مطابخ، تصميم وتنفيذ حسب الطلب', 2, N'شهادة تدريب مهني', N'شبين الكوم', 750.00, 1650.00, 'Weekends only', 3.6, 99, 87.91, 1, 0),
(18, CAST('30107220199915' AS VARBINARY(MAX)), 'uploads/ids/synthetic_018.jpg', 'uploads/proof/synthetic_018.pdf', '2001-07-22', 'Male', 'uploads/photos/synthetic_018.jpg', N'نجارة محترف بخبرة 7 سنة في مجال ترميم أخشاب، أعمل في المعادي والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'ترميم أخشاب، تصميم وتنفيذ حسب الطلب', 7, N'شهادة خبرة من ورشة نجارة', N'المعادي', 700.00, 2100.00, 'Evenings only', 3.9, 24, 93.79, 1, 0),
(19, CAST('29012250191914' AS VARBINARY(MAX)), 'uploads/ids/synthetic_019.jpg', 'uploads/proof/synthetic_019.pdf', '1990-12-25', 'Male', 'uploads/photos/synthetic_019.jpg', N'نجارة محترف بخبرة 15 سنة في مجال مطابخ، أعمل في مصر الجديدة والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'مطابخ، تصميم وتنفيذ حسب الطلب', 15, N'شهادة تدريب مهني', N'مصر الجديدة', 800.00, 2400.00, 'Full-time', 0, 148, 77.57, 1, 0),
(20, CAST('27902020122895' AS VARBINARY(MAX)), 'uploads/ids/synthetic_020.jpg', 'uploads/proof/synthetic_020.pdf', '1979-02-02', 'Male', 'uploads/photos/synthetic_020.jpg', N'نجارة محترف بخبرة 21 سنة في مجال نجارة أثاث، أعمل في شبرا والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'نجارة أثاث، تصميم وتنفيذ حسب الطلب', 21, N'شهادة خبرة من ورشة نجارة', N'شبرا', 750.00, 1500.00, 'Full-time', 0, 42, 65.62, 1, 0),
(21, CAST('28003182312998' AS VARBINARY(MAX)), 'uploads/ids/synthetic_021.jpg', 'uploads/proof/synthetic_021.pdf', '1980-03-18', 'Male', 'uploads/photos/synthetic_021.jpg', N'حدادة محترف بخبرة 14 سنة في مجال هياكل معدنية، أعمل في الفيوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'هياكل معدنية، قراءة الرسومات الفنية', 14, N'شهادة خبرة من ورشة حدادة', N'الفيوم', 700.00, 2750.00, 'Full-time', 3.7, 80, 75.54, 1, 0),
(22, CAST('28309021776594' AS VARBINARY(MAX)), 'uploads/ids/synthetic_022.jpg', 'uploads/proof/synthetic_022.pdf', '1983-09-02', 'Male', 'uploads/photos/synthetic_022.jpg', N'حدادة محترف بخبرة 12 سنة في مجال ألوميتال، أعمل في شبين الكوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'ألوميتال، قراءة الرسومات الفنية', 12, N'شهادة تدريب مهني', N'شبين الكوم', 1100.00, 2700.00, 'Weekends only', 4.6, 12, 76.29, 1, 0),
(23, CAST('29712120190938' AS VARBINARY(MAX)), 'uploads/ids/synthetic_023.jpg', 'uploads/proof/synthetic_023.pdf', '1997-12-12', 'Male', 'uploads/photos/synthetic_023.jpg', N'حدادة محترف بخبرة 10 سنة في مجال هياكل معدنية، أعمل في شبرا والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'هياكل معدنية، قراءة الرسومات الفنية', 10, N'شهادة خبرة من ورشة حدادة', N'شبرا', 800.00, 2850.00, 'Evenings only', 3.8, 173, 83.26, 1, 0),
(24, CAST('29803161910558' AS VARBINARY(MAX)), 'uploads/ids/synthetic_024.jpg', 'uploads/proof/synthetic_024.pdf', '1998-03-16', 'Male', 'uploads/photos/synthetic_024.jpg', N'حدادة محترف بخبرة 10 سنة في مجال هياكل معدنية، أعمل في الإسماعيلية والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'هياكل معدنية، قراءة الرسومات الفنية', 10, N'شهادة تدريب مهني', N'الإسماعيلية', 950.00, 2750.00, 'Full-time', 0, 54, 55.94, 1, 0),
(25, CAST('27309071797094' AS VARBINARY(MAX)), 'uploads/ids/synthetic_025.jpg', 'uploads/proof/synthetic_025.pdf', '1973-09-07', 'Male', 'uploads/photos/synthetic_025.jpg', N'حدادة محترف بخبرة 20 سنة في مجال هياكل معدنية، أعمل في شبين الكوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'هياكل معدنية، قراءة الرسومات الفنية', 20, N'شهادة خبرة من ورشة حدادة', N'شبين الكوم', 350.00, 3000.00, 'Full-time', 0, 147, 29.83, 0, 1),
(26, CAST('29309091341719' AS VARBINARY(MAX)), 'uploads/ids/synthetic_026.jpg', 'uploads/proof/synthetic_026.pdf', '1993-09-09', 'Male', 'uploads/photos/synthetic_026.jpg', N'نقاشة محترف بخبرة 15 سنة في مجال دهانات داخلية، أعمل في الزقازيق والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'دهانات داخلية، تجهيز الأسطح وتنفيذ الألوان', 15, N'شهادة خبرة من ورشة نقاشة', N'الزقازيق', 350.00, 1000.00, 'Full-time', 4.8, 83, 81.79, 1, 0),
(27, CAST('29906261489092' AS VARBINARY(MAX)), 'uploads/ids/synthetic_027.jpg', 'uploads/proof/synthetic_027.pdf', '1999-06-26', 'Male', 'uploads/photos/synthetic_027.jpg', N'نقاشة محترف بخبرة 9 سنة في مجال دهانات داخلية، أعمل في بنها والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'دهانات داخلية، تجهيز الأسطح وتنفيذ الألوان', 9, N'شهادة تدريب مهني', N'بنها', 600.00, 750.00, 'Weekends only', 3.8, 51, 87.4, 1, 0),
(28, CAST('28509050171393' AS VARBINARY(MAX)), 'uploads/ids/synthetic_028.jpg', 'uploads/proof/synthetic_028.pdf', '1985-09-05', 'Male', 'uploads/photos/synthetic_028.jpg', N'نقاشة محترف بخبرة 6 سنة في مجال ديكورات ونقوش، أعمل في مدينة نصر والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'ديكورات ونقوش، تجهيز الأسطح وتنفيذ الألوان', 6, N'شهادة خبرة من ورشة نقاشة', N'مدينة نصر', 250.00, 1250.00, 'Evenings only', 4.2, 28, 95.1, 1, 0),
(29, CAST('30208041966893' AS VARBINARY(MAX)), 'uploads/ids/synthetic_029.jpg', 'uploads/proof/synthetic_029.pdf', '2002-08-04', 'Male', 'uploads/photos/synthetic_029.jpg', N'نقاشة محترف بخبرة 6 سنة في مجال دهانات داخلية، أعمل في الإسماعيلية والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'دهانات داخلية، تجهيز الأسطح وتنفيذ الألوان', 6, N'شهادة تدريب مهني', N'الإسماعيلية', 550.00, 1300.00, 'Full-time', 0, 32, 57.06, 1, 0),
(30, CAST('29207171767555' AS VARBINARY(MAX)), 'uploads/ids/synthetic_030.jpg', 'uploads/proof/synthetic_030.pdf', '1992-07-17', 'Male', 'uploads/photos/synthetic_030.jpg', N'نقاشة محترف بخبرة 16 سنة في مجال دهانات خارجية، أعمل في شبين الكوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'دهانات خارجية، تجهيز الأسطح وتنفيذ الألوان', 16, N'شهادة خبرة من ورشة نقاشة', N'شبين الكوم', 550.00, 1350.00, 'Full-time', 0, 60, 62.84, 1, 0),
(31, CAST('28503152186092' AS VARBINARY(MAX)), 'uploads/ids/synthetic_031.jpg', 'uploads/proof/synthetic_031.pdf', '1985-03-15', 'Male', 'uploads/photos/synthetic_031.jpg', N'عمالة مصانع محترف بخبرة 15 سنة في مجال خراطة، أعمل في الشيخ زايد والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'خراطة، السلامة المهنية وتشغيل الماكينات', 15, N'شهادة خبرة من ورشة عمالة مصانع', N'الشيخ زايد', 300.00, 500.00, 'Full-time', 4.8, 123, 82.36, 1, 0),
(32, CAST('28905191756976' AS VARBINARY(MAX)), 'uploads/ids/synthetic_032.jpg', 'uploads/proof/synthetic_032.pdf', '1989-05-19', 'Male', 'uploads/photos/synthetic_032.jpg', N'عمالة مصانع محترف بخبرة 2 سنة في مجال عامل خط إنتاج، أعمل في مدينة السادات والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'عامل خط إنتاج، السلامة المهنية وتشغيل الماكينات', 2, N'شهادة تدريب مهني', N'مدينة السادات', 350.00, 550.00, 'Weekends only', 4.5, 136, 82.75, 1, 0),
(33, CAST('27507241427714' AS VARBINARY(MAX)), 'uploads/ids/synthetic_033.jpg', 'uploads/proof/synthetic_033.pdf', '1975-07-24', 'Male', 'uploads/photos/synthetic_033.jpg', N'عمالة مصانع محترف بخبرة 19 سنة في مجال صيانة صناعية، أعمل في العبور والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'صيانة صناعية، السلامة المهنية وتشغيل الماكينات', 19, N'شهادة خبرة من ورشة عمالة مصانع', N'العبور', 350.00, 550.00, 'Evenings only', 3.7, 166, 88.32, 1, 0),
(34, CAST('27404212922355' AS VARBINARY(MAX)), 'uploads/ids/synthetic_034.jpg', 'uploads/proof/synthetic_034.pdf', '1974-04-21', 'Male', 'uploads/photos/synthetic_034.jpg', N'عمالة مصانع محترف بخبرة 2 سنة في مجال خراطة، أعمل في الأقصر والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'خراطة، السلامة المهنية وتشغيل الماكينات', 2, N'شهادة تدريب مهني', N'الأقصر', 250.00, 500.00, 'Full-time', 0, 169, 67.87, 1, 0),
(35, CAST('28608071472034' AS VARBINARY(MAX)), 'uploads/ids/synthetic_035.jpg', 'uploads/proof/synthetic_035.pdf', '1986-08-07', 'Male', 'uploads/photos/synthetic_035.jpg', N'عمالة مصانع محترف بخبرة 4 سنة في مجال مشغل ماكينات، أعمل في بنها والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'مشغل ماكينات، السلامة المهنية وتشغيل الماكينات', 4, N'شهادة خبرة من ورشة عمالة مصانع', N'بنها', 350.00, 600.00, 'Full-time', 0, 160, 37.8, 0, 1),
(36, CAST('28608220177855' AS VARBINARY(MAX)), 'uploads/ids/synthetic_036.jpg', 'uploads/proof/synthetic_036.pdf', '1986-08-22', 'Male', 'uploads/photos/synthetic_036.jpg', N'بناء وتشطيب محترف بخبرة 13 سنة في مجال محارة، أعمل في مصر الجديدة والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'محارة، قراءة الرسومات والمقايسات', 13, N'شهادة خبرة من ورشة بناء وتشطيب', N'مصر الجديدة', 550.00, 2200.00, 'Full-time', 4.2, 93, 86.23, 1, 0),
(37, CAST('28808073147658' AS VARBINARY(MAX)), 'uploads/ids/synthetic_037.jpg', 'uploads/proof/synthetic_037.pdf', '1988-08-07', 'Male', 'uploads/photos/synthetic_037.jpg', N'بناء وتشطيب محترف بخبرة 20 سنة في مجال سيراميك وبلاط، أعمل في الغردقة والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'سيراميك وبلاط، قراءة الرسومات والمقايسات', 20, N'شهادة تدريب مهني', N'الغردقة', 600.00, 1700.00, 'Weekends only', 3.8, 115, 76.25, 1, 0),
(38, CAST('30306221944752' AS VARBINARY(MAX)), 'uploads/ids/synthetic_038.jpg', 'uploads/proof/synthetic_038.pdf', '2003-06-22', 'Male', 'uploads/photos/synthetic_038.jpg', N'بناء وتشطيب محترف بخبرة 4 سنة في مجال تشطيب وترميم، أعمل في الإسماعيلية والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'تشطيب وترميم، قراءة الرسومات والمقايسات', 4, N'شهادة خبرة من ورشة بناء وتشطيب', N'الإسماعيلية', 700.00, 2500.00, 'Evenings only', 3.8, 145, 80.92, 1, 0),
(39, CAST('30104070353998' AS VARBINARY(MAX)), 'uploads/ids/synthetic_039.jpg', 'uploads/proof/synthetic_039.pdf', '2001-04-07', 'Male', 'uploads/photos/synthetic_039.jpg', N'بناء وتشطيب محترف بخبرة 6 سنة في مجال سيراميك وبلاط، أعمل في بورسعيد والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'سيراميك وبلاط، قراءة الرسومات والمقايسات', 6, N'شهادة تدريب مهني', N'بورسعيد', 700.00, 1550.00, 'Full-time', 0, 79, 74.79, 1, 0),
(40, CAST('29709201184393' AS VARBINARY(MAX)), 'uploads/ids/synthetic_040.jpg', 'uploads/proof/synthetic_040.pdf', '1997-09-20', 'Male', 'uploads/photos/synthetic_040.jpg', N'بناء وتشطيب محترف بخبرة 6 سنة في مجال محارة، أعمل في دمياط والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'محارة، قراءة الرسومات والمقايسات', 6, N'شهادة خبرة من ورشة بناء وتشطيب', N'دمياط', 750.00, 2100.00, 'Full-time', 0, 49, 72.62, 1, 0),
(41, CAST('28303090165352' AS VARBINARY(MAX)), 'uploads/ids/synthetic_041.jpg', 'uploads/proof/synthetic_041.pdf', '1983-03-09', 'Male', 'uploads/photos/synthetic_041.jpg', N'تكييف وتبريد محترف بخبرة 16 سنة في مجال تركيب تكييف، أعمل في شبرا والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'تركيب تكييف، شحن الفريون وكشف الأعطال', 16, N'شهادة خبرة من ورشة تكييف وتبريد', N'شبرا', 350.00, 1000.00, 'Full-time', 4.5, 49, 92.28, 1, 0),
(42, CAST('27708223186572' AS VARBINARY(MAX)), 'uploads/ids/synthetic_042.jpg', 'uploads/proof/synthetic_042.pdf', '1977-08-22', 'Male', 'uploads/photos/synthetic_042.jpg', N'تكييف وتبريد محترف بخبرة 12 سنة في مجال تركيب تكييف، أعمل في الغردقة والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'تركيب تكييف، شحن الفريون وكشف الأعطال', 12, N'شهادة تدريب مهني', N'الغردقة', 350.00, 800.00, 'Weekends only', 4.2, 100, 76.34, 1, 0),
(43, CAST('27707221754332' AS VARBINARY(MAX)), 'uploads/ids/synthetic_043.jpg', 'uploads/proof/synthetic_043.pdf', '1977-07-22', 'Male', 'uploads/photos/synthetic_043.jpg', N'تكييف وتبريد محترف بخبرة 9 سنة في مجال صيانة ثلاجات، أعمل في شبين الكوم والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'صيانة ثلاجات، شحن الفريون وكشف الأعطال', 9, N'شهادة خبرة من ورشة تكييف وتبريد', N'شبين الكوم', 400.00, 1500.00, 'Evenings only', 3.8, 118, 78.65, 1, 0),
(44, CAST('30009202259313' AS VARBINARY(MAX)), 'uploads/ids/synthetic_044.jpg', 'uploads/proof/synthetic_044.pdf', '2000-09-20', 'Male', 'uploads/photos/synthetic_044.jpg', N'تكييف وتبريد محترف بخبرة 8 سنة في مجال صيانة تكييف، أعمل في بني سويف والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'صيانة تكييف، شحن الفريون وكشف الأعطال', 8, N'شهادة تدريب مهني', N'بني سويف', 400.00, 900.00, 'Full-time', 0, 100, 73.9, 1, 0),
(45, CAST('28407011366034' AS VARBINARY(MAX)), 'uploads/ids/synthetic_045.jpg', 'uploads/proof/synthetic_045.pdf', '1984-07-01', 'Male', 'uploads/photos/synthetic_045.jpg', N'تكييف وتبريد محترف بخبرة 11 سنة في مجال تركيب تكييف، أعمل في الزقازيق والمناطق المحيطة وأهتم بالجودة والالتزام بالمواعيد.', N'تركيب تكييف، شحن الفريون وكشف الأعطال', 11, N'شهادة خبرة من ورشة تكييف وتبريد', N'الزقازيق', 500.00, 1350.00, 'Full-time', 0, 143, 20.24, 0, 1);
GO

-- 9) company.companies  (verified_by = main Admin 1)
INSERT INTO companies.companies (city_id, verified_by, company_name, email, password_hash, phone, commercial_register_no, company_type, address, status, verified_at) VALUES
(12, 1, N'مصنع النيل للأثاث', 'company1@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000001', 'CR-2026-0001', 'factory', N'المنطقة الصناعية الثالثة', 'verified', '2026-10-15'),
(10, 1, N'شركة الدلتا للمقاولات', 'company2@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000002', 'CR-2026-0002', 'contractor', N'شارع الجمهورية', 'verified', '2026-10-15'),
(8, 1, N'مصنع السويس للصلب', 'company3@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000003', 'CR-2026-0003', 'factory', N'المنطقة الصناعية بالأدبية', 'verified', '2026-10-15'),
(22, 1, N'شركة المعمار للإنشاءات', 'company4@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000004', 'CR-2026-0004', 'contractor', N'الحي المتميز', 'verified', '2026-10-15'),
(9, 1, N'مصنع دمياط للأخشاب والأثاث', 'company5@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000005', 'CR-2026-0005', 'factory', N'مدينة دمياط للأثاث', 'verified', '2026-10-15'),
(27, 1, N'شركة الصعيد للتشطيبات', 'company6@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000006', 'CR-2026-0006', 'contractor', N'شارع الجمهورية', 'verified', '2026-10-15'),
(6, NULL, N'مصنع برج العرب للبلاستيك', 'company7@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000007', 'CR-2026-0007', 'factory', N'المنطقة الصناعية الأولى', 'pending', NULL),
(14, 1, N'شركة العبور للصناعات الغذائية', 'company8@sanaii.example', 'HASH_PLACEHOLDER_REPLACE_WITH_BCRYPT', '01550000008', 'CR-2026-0008', 'factory', N'المنطقة الصناعية بالعبور', 'rejected', '2026-10-15');
GO

-- ---------- Quick checks ----------
SELECT 'admin' AS tbl, COUNT(*) AS n FROM [admin].[admin]
UNION ALL SELECT 'city', COUNT(*) FROM geo.city
UNION ALL SELECT 'category_type', COUNT(*) FROM [catalog ].category_type
UNION ALL SELECT 'sub_category', COUNT(*) FROM [catalog ].sub_category
UNION ALL SELECT 'sub_admin_type', COUNT(*) FROM [admin].sub_admin_type
UNION ALL SELECT 'sub_admin', COUNT(*) FROM [admin].sub_admin
UNION ALL SELECT 'craftsmen', COUNT(*) FROM craftsman.craftsmen
UNION ALL SELECT 'information_craftsmen', COUNT(*) FROM craftsman.information_craftsmen
UNION ALL SELECT 'companies', COUNT(*) FROM companies.companies;
GO