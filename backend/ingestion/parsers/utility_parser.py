"""
Utility Parser — Green Button / Portal CSV Export

Research findings:
The Green Button standard (https://www.greenbuttonalliance.org/) is the universal
format for utility data export. Every major US utility (PG&E, National Grid, Con Edison,
etc.) supports it. UK utilities use similar portal CSV exports.

Key challenges we handle:
1. BILLING PERIODS DON'T ALIGN TO CALENDAR MONTHS
   A bill might run Feb 15 – Mar 14. Naively assigning all 1200 kWh to "February"
   would overstate Feb and understate March.
   Solution: Prorate by days across the months the billing period spans.
   Feb gets: (14/28) × 1200 = 600 kWh
   Mar gets: (14/31) × 1200 = 543 kWh

2. METER MULTIPLIERS
   Some meters record in units that need a multiplier (e.g. a gas meter reading in
   hundreds of cubic feet). The multiplier is in a separate column.

3. LOCATION/ACCOUNT MAPPING
   Each account number maps to a facility. We store the account number and let
   analysts map it to a facility name.

Emission factors:
We use IEA 2023 grid emission factors by country/region.
For UK: 0.2090 kg CO₂e/kWh (DEFRA 2023)
For US average: 0.3860 kg CO₂e/kWh (EPA eGRID 2023)
"""

import csv
import io
from datetime import date, timedelta
from decimal import Decimal
from collections import defaultdict


# Grid emission factors (kg CO₂e per kWh) — location-based method
# Source: DEFRA 2023, IEA 2023, EPA eGRID 2023
GRID_FACTORS = {
    'UK':   {'factor': Decimal('0.2090'), 'source': 'DEFRA_2023'},
    'US':   {'factor': Decimal('0.3860'), 'source': 'IEA_2023'},
    'IN':   {'factor': Decimal('0.7082'), 'source': 'IEA_2023'},  # India
    'DE':   {'factor': Decimal('0.4040'), 'source': 'IEA_2023'},  # Germany
    'AU':   {'factor': Decimal('0.6700'), 'source': 'IEA_2023'},  # Australia
    'DEFAULT': {'factor': Decimal('0.4330'), 'source': 'IEA_2023'},  # World average
}


def parse_utility_date(date_str: str) -> date:
    """Parse various date formats found in utility exports."""
    date_str = str(date_str).strip()
    for fmt in ('%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y%m%d', '%d-%m-%Y', '%m-%d-%Y'):
        try:
            from datetime import datetime
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Cannot parse utility date: {date_str!r}")


def prorate_across_months(
    total_kwh: Decimal,
    period_start: date,
    period_end: date
) -> list[tuple[date, date, Decimal]]:
    """
    Split a billing period's energy across the calendar months it spans.

    This is the critical normalization step. A billing period that crosses
    a month boundary must be split proportionally by days.

    Returns list of (month_start, month_end, prorated_kwh) tuples.

    Example:
        total_kwh=1200, period_start=Feb 15, period_end=Mar 14
        Total days = 28 days

        Feb 15–Feb 28 = 14 days → (14/28) × 1200 = 600 kWh
        Mar 1–Mar 14  = 14 days → (14/28) × 1200 = 600 kWh
    """
    total_days = (period_end - period_start).days + 1
    if total_days <= 0:
        return []

    # Group days by month
    month_days = defaultdict(list)
    current = period_start
    while current <= period_end:
        month_key = date(current.year, current.month, 1)
        month_days[month_key].append(current)
        current += timedelta(days=1)

    result = []
    for month_start, days in sorted(month_days.items()):
        days_in_this_month = len(days)
        prorated_kwh = total_kwh * Decimal(days_in_this_month) / Decimal(total_days)
        segment_start = min(days)
        segment_end = max(days)
        result.append((segment_start, segment_end, prorated_kwh))

    return result


def parse_utility_file(file_content: bytes, filename: str = '', country: str = 'UK') -> tuple[list, list]:
    """
    Parse a Green Button / utility portal CSV export.

    Expected columns (with fallbacks):
    - ACCOUNT_NUMBER or METER_ID
    - BILL_START_DATE or START_DATE or FROM_DATE
    - BILL_END_DATE or END_DATE or TO_DATE
    - CONSUMPTION_KWH or USAGE or ENERGY_KWH
    - MULTIPLIER (optional, defaults to 1.0)
    - FACILITY_NAME or LOCATION (optional)

    Returns (rows, errors) where each row is a normalized dict.
    """
    try:
        text = file_content.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = file_content.decode('latin-1')

    reader = csv.DictReader(io.StringIO(text))
    rows = []
    errors = []

    # Column name normalization
    COL_MAP = {
        'ACCOUNT_NUMBER': 'account_id',
        'ACCOUNT_NO':     'account_id',
        'METER_ID':       'account_id',
        'METER_NUMBER':   'account_id',
        'BILL_START_DATE': 'period_start',
        'START_DATE':     'period_start',
        'FROM_DATE':      'period_start',
        'READ_FROM':      'period_start',
        'BILL_END_DATE':  'period_end',
        'END_DATE':       'period_end',
        'TO_DATE':        'period_end',
        'READ_TO':        'period_end',
        'CONSUMPTION_KWH': 'kwh',
        'USAGE_KWH':      'kwh',
        'ENERGY_KWH':     'kwh',
        'KWH':            'kwh',
        'USAGE':          'kwh',
        'CONSUMPTION':    'kwh',
        'MULTIPLIER':     'multiplier',
        'FACILITY_NAME':  'facility',
        'LOCATION':       'facility',
        'SITE':           'facility',
        'TARIFF':         'tariff',
        'TARIFF_CODE':    'tariff',
    }

    ef_data = GRID_FACTORS.get(country.upper(), GRID_FACTORS['DEFAULT'])

    for i, raw_row in enumerate(reader):
        try:
            # Normalize column names
            row = {}
            for k, v in raw_row.items():
                norm_key = COL_MAP.get(k.strip().upper(), k.strip().lower())
                row[norm_key] = v.strip() if v else ''

            if not row.get('kwh') or not row.get('period_start'):
                continue

            # Parse values
            total_kwh = Decimal(str(row['kwh']).replace(',', ''))
            multiplier = Decimal(str(row.get('multiplier', '1') or '1'))
            total_kwh = total_kwh * multiplier

            period_start = parse_utility_date(row['period_start'])
            period_end_str = row.get('period_end', '')
            if period_end_str:
                period_end = parse_utility_date(period_end_str)
            else:
                # Default: assume monthly billing
                from calendar import monthrange
                last_day = monthrange(period_start.year, period_start.month)[1]
                period_end = date(period_start.year, period_start.month, last_day)

            account_id = row.get('account_id', f'METER_{i}')
            facility = row.get('facility', f'Account {account_id}')

            # KEY STEP: prorate across calendar months
            prorated_segments = prorate_across_months(total_kwh, period_start, period_end)

            for seg_start, seg_end, seg_kwh in prorated_segments:
                co2e_kg = seg_kwh * ef_data['factor']

                rows.append({
                    'source_row_id': f"UTIL_{account_id}_{period_start}_{seg_start}",
                    'period_start': seg_start,
                    'period_end': seg_end,
                    'activity_value': seg_kwh,
                    'activity_unit': 'kWh',
                    'co2e_kg': co2e_kg,
                    'emission_factor': ef_data['factor'],
                    'emission_factor_source': ef_data['source'],
                    'scope': 2,
                    'category': 'purchased_electricity',
                    'description': f"Electricity — {facility} (prorated from {period_start} to {period_end})",
                    'location': facility,
                    'raw_data': raw_row,
                })

        except Exception as e:
            errors.append({'row': i + 1, 'error': str(e), 'data': str(raw_row)})

    return rows, errors
