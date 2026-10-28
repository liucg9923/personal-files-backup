-- 04 综合查询练习：Chinook 音乐商店示例库（11 张表、3503 首曲目）
--
-- 常用表：
--   Artist(ArtistId, Name)                  -- 艺人
--   Album(AlbumId, Title, ArtistId)         -- 专辑
--   Track(TrackId, Name, AlbumId, GenreId, Milliseconds, UnitPrice, ...)  -- 曲目
--   Genre(GenreId, Name)                    -- 流派
--   Customer(CustomerId, FirstName, LastName, Country, ...)
--   Invoice(InvoiceId, CustomerId, InvoiceDate, BillingCountry, Total)    -- 发票
--   InvoiceLine(InvoiceLineId, InvoiceId, TrackId, UnitPrice, Quantity)   -- 发票明细

USE Chinook;

-- 题目 1：曲目最多的 10 个流派
SELECT g.Name AS 流派, COUNT(*) AS 曲目数
FROM Track AS t
JOIN Genre AS g ON g.GenreId = t.GenreId
GROUP BY g.GenreId, g.Name
ORDER BY 曲目数 DESC
LIMIT 10;

-- 题目 2：客户数最多的 10 个国家
SELECT Country AS 国家, COUNT(*) AS 客户数
FROM Customer
GROUP BY Country
ORDER BY 客户数 DESC, Country
LIMIT 10;

-- 题目 3：总消费额最高的 5 个国家（按发票汇总）
SELECT BillingCountry AS 国家, ROUND(SUM(Total), 2) AS 总消费额
FROM Invoice
GROUP BY BillingCountry
ORDER BY 总消费额 DESC
LIMIT 5;

-- 题目 4：消费最多的 5 位客户
SELECT CONCAT(c.FirstName, ' ', c.LastName) AS 客户,
       ROUND(SUM(i.Total), 2) AS 总消费
FROM Customer AS c
JOIN Invoice AS i ON i.CustomerId = c.CustomerId
GROUP BY c.CustomerId, c.FirstName, c.LastName
ORDER BY 总消费 DESC
LIMIT 5;

-- 题目 5：明细行数最多的 5 张发票
SELECT i.InvoiceId, COUNT(*) AS 明细行数
FROM Invoice AS i
JOIN InvoiceLine AS il ON il.InvoiceId = i.InvoiceId
GROUP BY i.InvoiceId
ORDER BY 明细行数 DESC
LIMIT 5;

-- 题目 6：时长超过平均时长的曲目（子查询，毫秒换算成分钟）
SELECT Name AS 曲目, ROUND(Milliseconds / 60000, 2) AS 分钟
FROM Track
WHERE Milliseconds > (SELECT AVG(Milliseconds) FROM Track)
ORDER BY Milliseconds DESC
LIMIT 10;

-- 题目 7：AC/DC 的曲目（按专辑名、曲目号排序）
SELECT a.Title AS 专辑, t.TrackId, t.Name AS 曲目
FROM Artist AS ar
JOIN Album AS a ON a.ArtistId = ar.ArtistId
JOIN Track AS t ON t.AlbumId = a.AlbumId
WHERE ar.Name = 'AC/DC'
ORDER BY a.Title, t.TrackId
LIMIT 20;

-- 题目 8：销售额最高的 10 首曲目（按销售明细汇总）
SELECT t.Name AS 曲目,
       ROUND(SUM(il.UnitPrice * il.Quantity), 2) AS 销售额
FROM InvoiceLine AS il
JOIN Track AS t ON t.TrackId = il.TrackId
GROUP BY t.TrackId, t.Name
ORDER BY 销售额 DESC
LIMIT 10;
