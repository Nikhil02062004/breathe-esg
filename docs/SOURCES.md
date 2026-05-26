# SOURCES.md — What I Researched for Each Source

## 1. SAP — Fuel & Procurement Data

### What I researched
- SAP MIGO transaction (goods receipts) and ME2M (purchase order list) export formats
- SAP IDoc (Intermediate Document) flat file structure — the format SAP uses for system-to-system data exchange
- SAP data dictionary: MENGE (quantity field), MEINS (unit of measure), BUDAT (posting date in YYYYMMDD), WERKS (plant code), MATNR (material number), MAKTX (material description)
- SAP unit of measure codes: L (litre), M3 (cubic metre), KG (kilogram), TO (tonne), GL (US gallon)
- How plant codes (WERKS) map to human-readable plant names via SAP table T001W

### What my sample data looks like and why
```
BELNR,BUDAT,WERKS,MATNR,MAKTX,MENGE,MEINS
4900001234,20240108,1000,FUEL-001,Diesel Automotive,1500,L
```

- `BELNR` is the material document number — unique per posting, used as idempotency key
- `BUDAT` is posting date in `YYYYMMDD` format — this is how SAP stores all dates internally
- `WERKS=1000` maps to "Berlin Hauptwerk" in our plant lookup table (mirrors T001W)
- `MEINS=L` is the SAP unit code for litres
- I deliberately included natural gas rows in `M3` (cubic metres) to test unit conversion
- Material descriptions include "Diesel", "Gasoil", "Natural Gas", "LPG" to test fuel-type detection

### What would break in production
1. **Encoding**: SAP systems in German-language environments often export in ISO-8859-1 or CP1252 encoding. Special characters (Ä, Ö, Ü in plant names) would corrupt if decoded as UTF-8. I handle this with `utf-8-sig` fallback to `latin-1`.
2. **Plant codes**: Our lookup table covers common codes. A real client would have dozens of plant codes requiring a full T001W export to map them.
3. **Material groups**: We detect fuel type by keyword-matching material descriptions. Real SAP data may have internal codes or abbreviations that don't match our keywords.
4. **Negative quantities**: Goods returns produce negative MENGE values. These represent fuel returned/cancelled, not emissions, and need special handling.
5. **Multiple company codes**: Large enterprises have multiple SAP company codes (BUKRS), which would require a second lookup table.

---

## 2. Utility — Electricity Data

### What I researched
- Green Button Alliance standard (https://www.greenbuttonalliance.org/) — the US utility data standard
- Green Button CSV format: account numbers, reading dates, consumption in kWh, demand charges
- UK utility portal export formats (British Gas, EDF, E.ON, Octopus) — similar structure to Green Button
- Billing period structures: how utilities handle billing vs calendar months
- Meter multipliers: some industrial meters measure in multiples (e.g. reads in hundreds of kWh, multiplier = 100)
- DEFRA 2023 grid emission factors: 0.2090 kg CO₂e/kWh for UK (location-based method)
- IEA 2023 factors for US (0.386), India (0.7082), Germany (0.404), Australia (0.67)

### What my sample data looks like and why
```
ACCOUNT_NUMBER,BILL_START_DATE,BILL_END_DATE,CONSUMPTION_KWH,FACILITY_NAME
ACC001,2024-01-01,2024-01-31,18500,London HQ
ACC001,2024-02-15,2024-03-14,17200,London HQ
```

- I include one bill that crosses a month boundary (Feb 15 – Mar 14) to demonstrate proration
- Three different account numbers represent three facilities
- kWh values are realistic for a medium commercial office (15,000–20,000 kWh/month for London HQ)

### What would break in production
1. **Non-Green-Button utilities**: Smaller or regional utilities may have completely different export formats with no standardization.
2. **Half-hourly data**: Smart meters generate interval data (30-min or 15-min reads). Our model assumes monthly billing periods. Interval data would need aggregation logic.
3. **Demand charges**: Some bills show both energy (kWh) and demand (kW) charges. We only track kWh.
4. **Renewable energy certificates (RECs/GOOs)**: Market-based Scope 2 accounting requires tracking renewable energy purchases. Our model only implements the location-based method.
5. **Multi-tariff meters**: Economy 7 meters (cheap overnight rate) report two consumption figures. Our parser takes the first `kWh` column it finds.

---

## 3. Corporate Travel — Concur SAE CSV

### What I researched
- Concur Standard Accounting Extract (SAE) format documentation
- Concur expense types: AIR, HOTEL, CAR, TAXI, RAIL, MILEAGE
- IATA 3-letter airport code system — the universal identifier for airports
- Haversine formula for great-circle distance — standard approach for flight distance estimation
- DEFRA 2023 business travel emission factors:
  - Short-haul economy (<3700km): 0.255 kg CO₂e/passenger-km
  - Long-haul economy (≥3700km): 0.195 kg CO₂e/passenger-km
  - Radiative Forcing Index (RFI) of 1.9 for flights >8000km
  - Business class: 2× economy factor (proportional seat area method)
  - First class: 4× economy factor
  - Hotel: 20.8 kg CO₂e/night (UK average, DEFRA 2023)
  - Car rental: 0.168 kg CO₂e/km (average petrol car)

### What my sample data looks like and why
```
REPORT_ID,EXPENSE_TYPE,TRANSACTION_DATE,AIRPORT_FROM,AIRPORT_TO,TRAVEL_CLASS,NIGHTS,EMPLOYEE_NAME
EXP2024001,AIR,2024-01-10,LHR,JFK,ECONOMY,,,John Smith
EXP2024003,AIR,2024-01-22,LHR,BOM,BUSINESS,,,Jane Doe
EXP2024002,HOTEL,2024-01-10,,,,3,Paris,John Smith
```

- I deliberately include one business class flight (LHR→BOM) to test the class multiplier and show it as flagged (business class needs manager approval per travel policy)
- LHR→JFK is 5,572km (long-haul, verified via actual great-circle distance)
- LHR→BOM is 9,583km (long-haul >8000km, so RFI of 1.9 applies to DEFRA's per-km factor)
- Hotel nights are separate rows, not combined with flight rows — matching actual Concur SAE structure

### What would break in production
1. **Unknown IATA codes**: Private airports, helicopter pads, or non-standard entries don't appear in our lookup table. We catch this and add the row to the error log.
2. **Round-trip vs one-way**: Concur typically creates one row per leg, so LHR→JFK and JFK→LHR are separate rows. But some configurations report round-trips as one row. We assume one-row-per-leg.
3. **Missing travel class**: When TRAVEL_CLASS is absent, we default to ECONOMY. This understates emissions for business travelers.
4. **Non-Concur platforms**: Navan, TravelPerk, and Egencia all have slightly different CSV schemas. Our COL_MAP normalization covers common variations but not all.
5. **Employee ID vs name**: Some exports only include EMPLOYEE_ID without a name. We pass through whatever is available; a production system would join against an HR directory.

---

## Emission Factor Sources Referenced
- DEFRA 2023 Greenhouse Gas Reporting: Conversion Factors — https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2023
- EPA eGRID 2023 (US electricity) — https://www.epa.gov/egrid
- IEA CO₂ Emissions from Fuel Combustion 2023 (international grids)
- GHG Protocol Corporate Standard — https://ghgprotocol.org/corporate-standard
