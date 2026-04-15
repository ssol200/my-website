# 🎵 Chinook Analytics Dashboard

> **SQLite 기반 음악 스토어 경영분석 대시보드**  
> Chinook 샘플 데이터베이스를 활용하여 매출, 고객, 장르, 영업 성과를 인터랙티브하게 분석합니다.

🔗 **[라이브 데모 바로가기](https://my-website-chinook-dm.streamlit.app/)**

-----

## 📌 프로젝트 개요

**Chinook Analytics**는 음악 디지털 스토어의 운영 데이터를 시각화하고 경영 인사이트를 도출하는 분석 대시보드입니다.  
Python + Streamlit + Plotly 조합으로 제작되었으며, SQLite DB(`chinook.db`)에 직접 연결하여 실시간 데이터를 조회합니다.  
고객 정보 조회 및 수정/추가 기능도 포함되어 있어 간단한 CRM 기능까지 수행할 수 있습니다.

-----

## 🛠 기술 스택

|분류     |기술                                   |
|-------|-------------------------------------|
|언어     |Python                               |
|웹 프레임워크|Streamlit                            |
|시각화    |Plotly Express / Plotly Graph Objects|
|데이터 처리 |Pandas                               |
|데이터베이스 |SQLite (Chinook DB)                  |

-----

## 📂 페이지 구성

|페이지          |내용                      |
|-------------|------------------------|
|📊 매출 Overview|연도별 매출 추이, 월별 히트맵       |
|🌍 고객 & 지역 분석 |국가별 매출 Top 10, 고객별 구매 순위|
|🎵 장르 & 상품 분석 |장르별 판매량, 인기 아티스트 Top 15 |
|👤 영업사원 성과    |담당자별 매출·주문수·고객수 비교      |
|💡 비즈니스 인사이트  |시각화 기반 핵심 인사이트 5가지      |
|🔎 고객 정보 조회   |고객 검색 및 구매 이력 확인        |
|🛠 고객 정보 수정/추가|기존 고객 업데이트 및 신규 고객 등록   |

-----

## 💡 비즈니스 인사이트

### 1️⃣ 국가별 매출 집중도 — 핵심 시장 의존 리스크

상위 5개 국가가 전체 매출의 대부분을 차지하는 집중 구조를 보입니다.  
특정 국가에 매출 의존도가 높을수록 시장 리스크가 커지므로, **핵심 국가 유지 전략**과 **신규 국가 확장 전략**을 병행하는 포트폴리오 접근이 필요합니다.

> 📊 시각화: 국가별 수평 막대 차트 (상위 10개국)

-----

### 2️⃣ 고객 세그먼트별 매출 기여 — VIP 고객의 높은 매출 비중

전체 고객을 구매액 기준으로 **VIP / Core / Growth** 3개 세그먼트로 분류한 결과, VIP 고객군이 전체 매출의 상당 부분을 차지하는 구조가 확인됩니다.  
소수의 고가치 고객이 매출을 견인하는 만큼, **VIP 고객 유지 프로그램**과 Core/Growth 고객의 **VIP 전환 전략**이 수익성 개선의 핵심 레버입니다.

> 📊 시각화: 세그먼트별 누적 매출 막대 차트 (상위 80% = VIP, 50~80% = Core, 하위 50% = Growth)

-----

### 3️⃣ 장르별 판매량 대비 수익성 — 고수익 장르의 전략적 육성 필요

장르별로 판매량(Quantity)과 평균 라인매출(Avg Line Revenue)의 관계를 분석한 결과, 판매량이 적어도 평균 수익이 높은 **프리미엄 장르**가 존재합니다.  
단순 판매량 중심 전략보다 수익성 높은 장르를 중심으로 **상품 포트폴리오를 최적화**하는 것이 효과적입니다.

> 📊 시각화: 장르별 판매량 vs 평균 라인매출 버블 산점도 (총 매출 = 버블 크기)

-----

### 4️⃣ 국가별 고객당 매출 — 고객 수보다 고객 가치가 중요한 시장

국가별로 고객 1인당 매출(Revenue per Customer)을 분석하면, 고객 수는 적지만 1인당 구매액이 높은 국가가 두드러집니다.  
이런 시장에서는 고객 수 확대보다 **고가치 고객 확보 및 유지 전략**이 투자 대비 효과가 더 높습니다.

> 📊 시각화: 국가별 고객당 매출 수평 막대 차트 (Top 10)

-----

### 5️⃣ 영업사원별 생산성 — 우수 사례의 내재화 필요

영업사원별로 고객당 매출 생산성에 차이가 있음이 확인됩니다.  
단순 총매출 비교를 넘어 **고객 1인당 창출 매출**을 기준으로 평가하면 실질적인 영업 효율을 파악할 수 있으며, 상위 담당자의 운영 방식을 우수 사례로 **표준화·내재화**하는 것이 조직 전체의 생산성을 높이는 데 유효합니다.

> 📊 시각화: 담당자별 고객당 매출 수평 막대 차트

-----

## 🗄 주요 SQL 구문 설명

### 1. 인보이스 + 고객 + 영업사원 통합 조회

```sql
SELECT
    i.InvoiceId,
    i.CustomerId,
    i.InvoiceDate,
    i.BillingCountry AS Country,
    i.Total,
    c.FirstName || ' ' || c.LastName AS CustomerName,
    c.SupportRepId,
    e.FirstName || ' ' || e.LastName AS SalesRep
FROM invoices i
LEFT JOIN customers c ON i.CustomerId = c.CustomerId
LEFT JOIN employees e ON c.SupportRepId = e.EmployeeId
```

`invoices`, `customers`, `employees` 3개 테이블을 LEFT JOIN으로 연결하여,  
인보이스별로 고객명과 담당 영업사원 이름을 함께 조회합니다.  
매출 Overview, 영업사원 성과 분석의 기반 데이터로 사용됩니다.

-----

### 2. 판매 아이템 + 트랙 + 장르 + 아티스트 통합 조회

```sql
SELECT
    ii.InvoiceLineId,
    ii.UnitPrice,
    ii.Quantity,
    (ii.UnitPrice * ii.Quantity) AS LineTotal,
    t.Name AS TrackName,
    g.Name AS Genre,
    al.Title AS Album,
    ar.Name AS Artist,
    i.BillingCountry AS Country
FROM invoice_items ii
LEFT JOIN tracks t ON ii.TrackId = t.TrackId
LEFT JOIN genres g ON t.GenreId = g.GenreId
LEFT JOIN albums al ON t.AlbumId = al.AlbumId
LEFT JOIN artists ar ON al.ArtistId = ar.ArtistId
LEFT JOIN invoices i ON ii.InvoiceId = i.InvoiceId
```

5개 테이블을 연쇄 JOIN하여 판매 아이템 단위로 장르·아티스트·국가 정보를 통합합니다.  
`UnitPrice * Quantity`로 라인 매출(LineTotal)을 계산하며, 장르/아티스트별 분석의 핵심 쿼리입니다.

-----

### 3. 고객 정보 업데이트 (UPDATE)

```sql
UPDATE customers
SET FirstName = ?, LastName = ?, Company = ?, Address = ?, City = ?,
    State = ?, Country = ?, PostalCode = ?, Phone = ?, Fax = ?,
    Email = ?, SupportRepId = ?
WHERE CustomerId = ?
```

기존 고객 정보를 수정하는 쿼리입니다. 파라미터 바인딩(`?`)을 사용하여 SQL Injection을 방지합니다.

-----

### 4. 신규 고객 등록 (INSERT)

```sql
INSERT INTO customers (
    CustomerId, FirstName, LastName, Company, Address, City, State,
    Country, PostalCode, Phone, Fax, Email, SupportRepId
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
```

신규 고객을 추가하는 쿼리입니다. CustomerId는 `SELECT COALESCE(MAX(CustomerId), 0) + 1 FROM customers`로 자동 생성됩니다.

-----

## 🚀 로컬 실행 방법

```bash
# 1. 저장소 클론
git clone https://github.com/ssol200/my-website.git
cd my-website

# 2. 패키지 설치
pip install streamlit pandas plotly

# 3. chinook.db 파일을 같은 폴더에 위치시키기

# 4. 앱 실행
streamlit run app_updated.py
```

> ⚠️ `chinook.db` 파일이 `app_updated.py`와 같은 디렉토리에 있어야 합니다.

-----

## 📁 파일 구조

```
my-website/
├── app_updated.py   # 메인 Streamlit 앱
├── chinook.db       # SQLite 데이터베이스 (별도 준비 필요)
└── README.md
```

-----

## 📊 데이터 출처

[Chinook Database](https://github.com/lerocha/chinook-database) — 음악 디지털 스토어를 모델링한 오픈소스 샘플 SQLite 데이터베이스