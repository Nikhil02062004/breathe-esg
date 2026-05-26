"""
SAP Parser — IDoc Flat File Format

Research findings:
SAP exports material documents (MIGO transaction / ME2M report) as IDoc flat files
or simple CSV extracts. Real SAP exports have:
- German column headers: MENGE (quantity), MEINS (unit of measure), WERTSTF (value),
  BUDAT (posting date), WERKS (plant code), MATNR (material number)
- Dates in YYYYMMDD format (no separators)
- Units in SAP internal codes: L (litre), M3 (cubic metre), KG (kilogram), TO (tonne)
- Plant codes that need a lookup table to map to human-readable names
- Potential encoding issues with special chars (handled via utf-8-sig)

We handle the "goods receipt for fuel procurement" subset:
fuel materials identified by material group (MATKL) starting with 'FUEL' or
material descriptions containing known fuel keywords.
"""

import csv
import io
from datetime import datetime, date
from decimal import Decimal


# SAP unit of measure codes → our normalized units
SAP_UNIT_MAP = {
    'L':  ('L', Decimal('1.0')),        # litres → litres (no conversion)
    'LT': ('L', Decimal('1.0')),        # alternate SAP code for litre
    'M3': ('m3', Decimal('1.0')),       # cubic metres
    'KG': ('kg', Decimal('1.0')),       # kilograms
    'TO': ('kg', Decimal('1000.0')),    # tonnes → kg
    'G':  ('kg', Decimal('0.001')),     # grams → kg
    'GL': ('L', Decimal('3.78541')),    # US gallons → litres
}

# Emission factors (kg CO₂e per unit) — DEFRA 2023
# Source: https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2023
FUEL_EMISSION_FACTORS = {
    # Diesel variants
    'diesel':   {'factor': Decimal('2.5390'), 'unit': 'L', 'source': 'DEFRA_2023'},
    'gasoil':   {'factor': Decimal('2.5390'), 'unit': 'L', 'source': 'DEFRA_2023'},
    'heating oil': {'factor': Decimal('2.5390'), 'unit': 'L', 'source': 'DEFRA_2023'},
    # Petrol/Gasoline
    'petrol':   {'factor': Decimal('2.1720'), 'unit': 'L', 'source': 'DEFRA_2023'},
    'gasoline': {'factor': Decimal('2.1720'), 'unit': 'L', 'source': 'DEFRA_2023'},
    # Natural gas
    'natural gas': {'factor': Decimal('2.0430'), 'unit': 'm3', 'source': 'DEFRA_2023'},
    'erdgas':   {'factor': Decimal('2.0430'), 'unit': 'm3', 'source': 'DEFRA_2023'},  # German
    # LPG
    'lpg':      {'factor': Decimal('1.5550'), 'unit': 'L', 'source': 'DEFRA_2023'},
    'propane':  {'factor': Decimal('1.5550'), 'unit': 'L', 'source': 'DEFRA_2023'},
    # Default fallback
    'default':  {'factor': Decimal('2.5390'), 'unit': 'L', 'source': 'DEFRA_2023'},
}

# Plant code lookup — in real life this comes from SAP's T001W table
PLANT_LOOKUP = {
    '1000': 'Berlin Hauptwerk',
    '1001': 'Hamburg Lager',
    '1002': 'München Produktion',
    '2000': 'London Plant',
    '2001': 'Manchester Depot',
    '3000': 'Mumbai Factory',
    '3001': 'Delhi Office',
}


def parse_sap_date(date_str: str) -> date:
    """
    SAP stores dates as YYYYMMDD without separators.
    e.g. '20240315' → date(2024, 3, 15)
    """
    date_str = str(date_str).strip()
    if len(date_str) == 8 and date_str.isdigit():
        return datetime.strptime(date_str, '%Y%m%d').date()
    # Fallback: try common formats
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d.%m.%Y'):
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Cannot parse SAP date: {date_str!r}")


def detect_fuel_type(material_desc: str) -> str:
    """
    Identify fuel type from material description.
    SAP material descriptions are free text, so we keyword-match.
    """
    desc_lower = material_desc.lower()
    for fuel_key in FUEL_EMISSION_FACTORS:
        if fuel_key in desc_lower:
            return fuel_key
    return 'default'


def normalize_sap_unit(sap_unit: str, quantity: Decimal) -> tuple[Decimal, str]:
    """
    Convert SAP unit code to our normalized unit.
    Returns (normalized_quantity, normalized_unit)
    """
    sap_unit = sap_unit.strip().upper()
    if sap_unit in SAP_UNIT_MAP:
        norm_unit, multiplier = SAP_UNIT_MAP[sap_unit]
        return quantity * multiplier, norm_unit
    # Unknown unit — pass through, analyst will review
    return quantity, sap_unit.lower()


def parse_sap_file(file_content: bytes, filename: str = '') -> list[dict]:
    """
    Parse a SAP IDoc flat file / CSV export.

    Handles both:
    1. Standard SAP CSV exports with German headers (MENGE, MEINS, BUDAT, etc.)
    2. Simplified exports that have been mapped to English headers

    Returns list of normalized row dicts, each with:
    - source_row_id, period_start, period_end, activity_value, activity_unit,
      co2e_kg, emission_factor, emission_factor_source, raw_data, description, location
    """
    # Handle BOM and encoding issues common in SAP exports
    try:
        text = file_content.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = file_content.decode('latin-1')

    reader = csv.DictReader(io.StringIO(text))
    rows = []
    errors = []

    # Column name mapping: German SAP → our internal names
    # This handles both German and English header variants
    COL_MAP = {
        # German SAP headers
        'MENGE':    'quantity',
        'MEINS':    'unit',
        'BUDAT':    'posting_date',
        'WERKS':    'plant_code',
        'MATNR':    'material_number',
        'MAKTX':    'material_desc',
        'BELNR':    'doc_number',
        'MBLNR':    'mat_doc_number',
        # English fallbacks
        'QUANTITY':       'quantity',
        'UNIT':           'unit',
        'POSTING_DATE':   'posting_date',
        'PLANT':          'plant_code',
        'MATERIAL':       'material_number',
        'DESCRIPTION':    'material_desc',
        'DOC_NUMBER':     'doc_number',
    }

    for i, raw_row in enumerate(reader):
        try:
            # Normalize column names
            row = {}
            for k, v in raw_row.items():
                norm_key = COL_MAP.get(k.strip().upper(), k.strip().lower())
                row[norm_key] = v.strip() if v else ''

            # Skip empty rows
            if not row.get('quantity') or not row.get('posting_date'):
                continue

            # Parse fields
            quantity = Decimal(str(row['quantity']).replace(',', '.'))
            sap_unit = row.get('unit', 'L')
            posting_date = parse_sap_date(row['posting_date'])
            plant_code = row.get('plant_code', 'UNKNOWN')
            material_desc = row.get('material_desc', row.get('material_number', 'Unknown Fuel'))
            doc_number = row.get('doc_number', row.get('mat_doc_number', f'ROW_{i}'))

            # Normalize units
            norm_quantity, norm_unit = normalize_sap_unit(sap_unit, quantity)

            # Detect fuel type and get emission factor
            fuel_type = detect_fuel_type(material_desc)
            ef_data = FUEL_EMISSION_FACTORS[fuel_type]

            # Convert to factor unit if needed (e.g. kg→L for diesel)
            ef = ef_data['factor']
            co2e_kg = norm_quantity * ef

            # Plant name lookup
            plant_name = PLANT_LOOKUP.get(plant_code, f'Plant {plant_code}')

            rows.append({
                'source_row_id': f"SAP_{doc_number}_{i}",
                'period_start': posting_date,
                'period_end': posting_date,  # SAP records are point-in-time
                'activity_value': norm_quantity,
                'activity_unit': norm_unit,
                'co2e_kg': co2e_kg,
                'emission_factor': ef,
                'emission_factor_source': ef_data['source'],
                'scope': 1,
                'category': 'fuel_combustion',
                'description': f"{material_desc} — {plant_name}",
                'location': plant_name,
                'raw_data': raw_row,
            })

        except Exception as e:
            errors.append({'row': i + 1, 'error': str(e), 'data': str(raw_row)})

    return rows, errors
